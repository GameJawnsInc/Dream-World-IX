"""Does the ENGINE read what the kit writes, the way the kit means it?   py engine_parser_oracle.py [--managed DIR] [--break]

The kit's v2026.11.09 fix writes two new shapes: a name list for the set-typed BattlePatch.txt fields, and
``Label(index)`` list cells in the reshaped tables. table_oracle.py proves the kit READS the new tables; this proves
the other direction with the engine's own code. It loads a built Assembly-CSharp.dll (no game is launched; only
managed parsers are called) and, for every one of the 255 non-empty masks, feeds it

* the kit's BattlePatch element list  -> ``ElementSet.TryParse``           -> ``ToEffectElement()``
* the kit's BattlePatch category list -> ``EnemyCategorySet.TryParse``     -> ``ToEnemyCategory()``
* the kit's table element cell        -> ``BattleStatusEntry.ParseElementList`` -> ``ToEffectElement()``

and requires the engine's answer, in the engine's own bit values, to be the mask the kit started from.

WHY A REBASED BUILD COUNTS AS STOCK HERE. Unmodified Memoria cannot be driven (no harness agent) and an FF9 started
outside Steam without our armed patch asks Steam to relaunch the REAL install. But our patch stack does not touch
this code: ``git log rel-hotfix..rebased`` is empty for the table readers, the two set types and the string parser,
and its DataPatchers.cs hunks sit nowhere near the field parse. So these are stock v2026.11.09's parsers.

``--break`` writes the OLDER dialect (the bare number) at the same parser, which is what the kit did before the fix:
it must come back wrong, or this oracle cannot fail.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "ff9mapkit"))

from ff9mapkit import csvlegend  # noqa: E402
from ff9mapkit.battle import battlepatch as bp  # noqa: E402

MANAGED = Path("C:/gd/ff9-inst/rebased/x64/FF9_Data/Managed")


def vectors(broken: bool) -> list:
    cols = csvlegend.Cols()
    cols.options = frozenset({"UseElementList"})
    out = []
    for mask in range(1, 256):
        if broken:
            out.append({"kind": "bp-element-number", "mask": mask, "text": bp._set_text("weak", mask, bp._ELEMENT_TOKENS, "mask")})
            continue
        out.append({"kind": "bp-element", "mask": mask, "text": bp._set_text("weak", mask, bp._ELEMENT_TOKENS, "list")})
        out.append({"kind": "bp-category", "mask": mask, "text": bp._set_text("category", mask, bp._CATEGORY_TOKENS, "list")})
        out.append({"kind": "csv-element", "mask": mask, "text": str(csvlegend.encode_elements(mask, cols))})
    return out


def main() -> int:
    argv = sys.argv[1:]
    managed = Path(argv[argv.index("--managed") + 1]) if "--managed" in argv else MANAGED
    broken = "--break" in argv
    with tempfile.TemporaryDirectory() as tmp:            # cwd too: the engine's logger writes beside the process
        vec, res = Path(tmp) / "vectors.json", Path(tmp) / "results.json"
        vec.write_text(json.dumps(vectors(broken)), encoding="utf-8")
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(HERE / "engine_parser_oracle.ps1"),
                            "-Managed", str(managed), "-Vectors", str(vec), "-Out", str(res)],
                           cwd=tmp, capture_output=True, text=True)
        print((r.stdout + r.stderr).strip()[:600])
        if r.returncode or not res.is_file():
            return 2
        doc = json.loads(res.read_text(encoding="utf-8-sig"))
    rows = doc["rows"]
    bad = 0
    for kind in sorted({x["kind"] for x in rows}):
        mine = [x for x in rows if x["kind"] == kind]
        wrong = [x for x in mine if x["got"] != x["mask"]]
        bad += len(wrong)
        print(f"{kind:18} {len(mine) - len(wrong):3} of {len(mine)} read back as the mask the kit meant")
        for x in wrong[:4]:
            print(f"     mask {x['mask']:3} written {x['text']!r:28} engine read {x['got']} {x['err'] or ''}")
    for x in rows[:1] + rows[len(rows) // 2: len(rows) // 2 + 1]:
        print(f"   e.g. {x['kind']}: mask {x['mask']} -> {x['text']!r} -> engine {x['got']}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
