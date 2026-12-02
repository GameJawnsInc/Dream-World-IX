"""The kit must read the SAME facts out of Memoria's stock tables whichever release wrote them.

Extracts `Memoria.Patcher/StreamingAssets/Data` at two revisions of the Memoria repo into two fake game roots, then
reads both through the kit's own readers and compares what comes out:

  1. every reshaped table's legend, through `csvlegend.fields`, names the same columns in the same cells;
  2. the item catalog (`itemstats`) decodes every item identically;
  3. the action catalog (`battlecsv`) decodes every action identically;
  4. one override of each element / status column, emitted against both, decodes back to the same mask.

A difference is either a reader the reshape broke or a real data change upstream made; the script prints which rows.
The tables are the engine's own files, read from the local clone: nothing here is committed data.

usage: python table_oracle.py <old-ref> <new-ref> <scratch-dir> [--break]
"""
import dataclasses
import shutil
import subprocess
import sys
import tarfile
import io
from pathlib import Path

KIT = Path(__file__).resolve().parents[2] / "ff9mapkit"
sys.path.insert(0, str(KIT))
import ff9mapkit  # noqa: E402

assert Path(ff9mapkit.__file__).resolve().is_relative_to(KIT), ff9mapkit.__file__
from ff9mapkit import csvlegend, itemstats  # noqa: E402
from ff9mapkit.battle import actiondelta, battlecsv  # noqa: E402
from ff9mapkit.content import itemdata  # noqa: E402

CLONE = "C:/gd/FFIX/Memoria-spike"
SRC = "Memoria.Patcher/StreamingAssets"
OLD, NEW, OUT = sys.argv[1], sys.argv[2], Path(sys.argv[3])
bad = 0


def root(ref, tag):
    d = OUT / tag
    if d.exists():
        shutil.rmtree(d)
    data = subprocess.run(["git", "archive", "--format=tar", ref, f"{SRC}/Data"], cwd=CLONE, capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        for m in t:
            if m.isfile():
                p = d / m.name[len("Memoria.Patcher/"):]
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(t.extractfile(m).read())
    return d


def legend(path):
    lines = path.read_text(encoding="cp1252", errors="replace").splitlines()
    opts = [l for l in lines if l.strip().startswith("#!")]
    for l in lines:
        s = l.strip()
        if s.startswith("#") and not s.startswith("#!") and ";" in s:
            return s, opts
    return "", opts


def norm(name):
    return name.split("(")[0].strip().lower()


if "--break" in sys.argv:       # prove the oracle CAN fail: read the new tables the way the kit did before csvlegend
    csvlegend.ALIASES = {}
    csvlegend.OPTION_GATED = {}
    csvlegend._as_list = lambda where, option: False


def report(title, problems, total):
    global bad
    print(f"{'OK  ' if not problems else 'DIFF'} {title}: {total - len(problems)} of {total} agree")
    for p in problems[:8]:
        print("       " + str(p)[:230])
    bad += bool(problems)


old, new = root(OLD, "old"), root(NEW, "new")

# 1. legends -------------------------------------------------------------------------------------------------------
problems, n = [], 0
for p in sorted((new / "StreamingAssets/Data").rglob("*.csv")):
    q = old / p.relative_to(new)
    if not q.exists():
        continue
    (ln, on), (lo, oo) = legend(p), legend(q)
    if ln == lo and on == oo:
        continue
    n += 1
    a = csvlegend.fields(p.name, lo, oo)
    b = csvlegend.fields(p.name, ln, on)
    a, b = [norm(x) for x in a], [norm(x) for x in b]       # as every kit reader keys: text before "(", lower-cased
    if a != b:
        problems.append((p.name, [(x, y) for x, y in zip(a, b) if x != y][:6], len(a), len(b)))
report("reshaped legends name the same columns", problems, n)

# 2. the item catalog ----------------------------------------------------------------------------------------------
cat = {}
for tag, r in (("old", old), ("new", new)):
    itemstats._CACHE = None
    cat[tag] = {k: dataclasses.asdict(v) for k, v in (itemstats._load(r) or {}).items()}
itemstats._CACHE = None
problems = [(i, {f: (cat["old"][i][f], cat["new"].get(i, {}).get(f)) for f in cat["old"][i] if cat["old"][i][f] != cat["new"].get(i, {}).get(f)})
            for i in cat["old"] if cat["old"][i] != cat["new"].get(i)]
report("item catalog (itemstats)", problems, len(cat["old"]))

# 3. the action catalog --------------------------------------------------------------------------------------------
acts = {}
for tag, r in (("old", old), ("new", new)):
    cols, rows = battlecsv._read_csv(r / "StreamingAssets/Data/Battle/Actions.csv")
    acts[tag] = {}
    for row in rows:
        i = battlecsv._int(row, cols, "id")
        if i is None:
            continue
        acts[tag][i] = {k: (csvlegend.decode_elements(battlecsv._cell(row, cols, k), cols) if k == "elements" else battlecsv._cell(row, cols, k))
                        for k in ("power", "elements", "rate", "category", "statusindex", "mp", "type", "scriptid",
                                  "menuwindow", "targets", "defaultondead", "animationid1", "animationid2", "commandtitle")}
problems = [(i, {k: (acts["old"][i][k], acts["new"].get(i, {}).get(k)) for k in acts["old"][i] if acts["old"][i][k] != acts["new"].get(i, {}).get(k)})
            for i in acts["old"] if acts["old"][i] != acts["new"].get(i)]
report("action catalog (battlecsv, by the kit's column names)", problems, len(acts["old"]))

# 4. what the emitters write ---------------------------------------------------------------------------------------
problems, n = [], 0
for tag, r in (("old", old), ("new", new)):
    items_d = r / "StreamingAssets/Data/Items"
    for table, col, mask in (("Weapons.csv", "Elements", 3), ("Stats.csv", "WeakElement", 0x81), ("Stats.csv", "AttackElement", 0),
                             ("ItemEffects.csv", "Element", 0x10)):
        n += 1
        _h, cols, _i, _rows = itemdata.read_base_csv((items_d / table).read_text(encoding="utf-8-sig", errors="replace"), table)
        if col not in cols:
            problems.append((tag, table, f"no column {col}"))
            continue
        cell = csvlegend.encode_elements(mask, cols)
        back = csvlegend.decode_elements(cell, cols)
        print(f"       {tag} {table:16} {col:14} mask {mask:#04x} -> cell {cell!r}")
        if back != mask:
            problems.append((tag, table, col, mask, cell, back))
    n += 1
    _o, _l, cols, _rows = actiondelta._read_raw(r / "StreamingAssets/Data/Battle/Actions.csv")
    cell = actiondelta._cell_text(actiondelta._encode_value("element", ["Fire", "Ice"], actiondelta.ACTION_FIELDS["element"]),
                                  actiondelta.ACTION_FIELDS["element"], cols)
    print(f"       {tag} Actions.csv      elements       [Fire, Ice] -> cell {cell!r}")
    if csvlegend.decode_elements(cell, cols) != 3:
        problems.append((tag, "Actions.csv", cell))
report("element cells round-trip in each file's own form", problems, n)

sys.exit(1 if bad else 0)
