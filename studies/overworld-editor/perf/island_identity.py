"""Lane island: the island mint's speedups (world/island.py) held to the code before them, on real data.

OLD = the package at git BASE (``git archive`` into out/perf/island/oldpkg), NEW = this worktree's package. Each side
runs in its OWN process (one package per process, asserted), digests the same cases, and the digests are compared:

  mint     every case below through ``landmass(dry_run=True)`` (the card's Check): the ``build_landmass`` result as it
           left the builder (every BlockMesh field, the soup, the outline, the mains field ...), the full
           ``verify_landmass`` report (with the install's own sea plane), and the summary or the refusal;
           plus ``build_landmass`` + ``verify_landmass`` called directly for the cases ``landmass`` cannot reach
           (``cell_lip=False``) and ``verify_landmass`` without a sea plane.
  accept   a few cases through ``landmass(dry_run=False)`` into a fresh draft each (one per side): every written file
           byte-equal, the ledger equal but for its ``utc``/``argv``, and the summary equal.

Digests are bit-exact: a float is its ``float.hex()`` (so -0.0 and every ulp count), dicts keep insertion order, lists
keep order, sets are sorted. Nothing is written under the install: drafts and outputs live under out/perf/island/.

    py studies/overworld-editor/perf/island_identity.py mint [--shards 3] [--only SUBSTR] [--base REV]
    py studies/overworld-editor/perf/island_identity.py accept [--only SUBSTR] [--base REV]
    py studies/overworld-editor/perf/island_identity.py break [--only SUBSTR] [--base REV]   (each BREAKS entry applied
        to a copy of this worktree's package: the cases it reaches must DIFFER, or the harness proves nothing)
    py studies/overworld-editor/perf/island_identity.py worker <old|new> <kitdir> <out.json> <mode> <shard> <n> <only>

``--base REV`` names the OLD package's commit (default: this lane's own base below; rung C38 ran it at 6f88c45b).
``break`` runs ``mint`` with the NEW package swapped for a copy carrying one deliberate one-token break (BREAKS): the
run must DIFFER, or the harness proves nothing.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import math
import os
import random
import shutil
import subprocess
import sys
import time
from pathlib import Path

WT = Path(__file__).resolve().parents[3]
BASE = "ae42dd7e"
GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX")
SOURCE = GAME / "FF9CustomMap-world"
OUT = WT / "studies" / "overworld-editor" / "out" / "perf" / "island"
NEW_KIT = WT / "ff9mapkit"
REAL_KIT = NEW_KIT                                   # break mode reassigns NEW_KIT; copies come from here
OLD_ROOT = OUT / "oldpkg"
OLD_KIT = OLD_ROOT / "ff9mapkit"


# ----------------------------------------------------------------------------------------------------- the cases

def big_c(width, cx=800.0, cz=-640.0, n=14):
    """jobs_profile.big_c's drawn C, scaled to ``width`` u across (its outer x span is 1.866 r)."""
    r = width / (1.0 + math.cos(math.radians(30)))
    m = n // 2
    out = [(cx + r * math.cos(math.radians(30 + 300 * k / (m - 1))),
            cz + 0.8 * r * math.sin(math.radians(30 + 300 * k / (m - 1)))) for k in range(m)]
    inner = [(cx + 0.5 * r * math.cos(math.radians(330 - 300 * k / (m - 1))),
              cz + 0.4 * r * math.sin(math.radians(330 - 300 * k / (m - 1)))) for k in range(m)]
    return [(round(x * 2) / 2, round(z * 2) / 2) for x, z in out + inner]


def crescent(cx, cz, r):
    return big_c(1.866 * r, cx, cz, n=10)


def hook(cx, cz, s):
    """A J: a bar down, a foot, a short return."""
    pts = [(0, 0), (1.0, 0), (1.0, 2.6), (2.2, 2.6), (2.2, 1.9), (3.0, 1.9), (3.0, 3.5), (0, 3.5)]
    return [(round((cx + s * (x - 1.5)) * 2) / 2, round((cz - s * (y - 1.75)) * 2) / 2) for x, y in pts]


def ell(cx, cz, s):
    pts = [(0, 0), (1.2, 0), (1.2, 2.4), (3.2, 2.4), (3.2, 3.6), (0, 3.6)]
    return [(round((cx + s * (x - 1.6)) * 2) / 2, round((cz - s * (y - 1.8)) * 2) / 2) for x, y in pts]


def cases():
    """[(name, kind, kwargs)] -- kind "landmass" (the card's call) or "direct" (build + verify only)."""
    out = []
    rng = random.Random(20261204)
    for k in range(100):                                 # seeded blobs, r 16-90, lobes 1-3, some across the seam
        r = round(rng.uniform(16.0, 90.0), 1)
        lobes = rng.choice((1, 1, 2, 3))
        seed = float(rng.randrange(997))
        span = 1.7 * r * (1.4 if lobes > 1 else 1.0) + 16.0
        cz = -round(rng.uniform(span, max(span, 1280.0 - span)), 1)
        if k % 10 == 0:
            cx = round(rng.choice((rng.uniform(0.0, r), rng.uniform(1536.0 - r, 1536.0))), 1)
        else:
            cx = round(rng.uniform(0.0, 1536.0), 1)
        out.append((f"blob{k:03d}-r{r:g}-l{lobes}-s{seed:g}", "landmass",
                    dict(center=(cx, cz), base_radius=r, seed=seed, lobes=lobes)))
    shapes = [("crescent", crescent, 70.0), ("hook", hook, 30.0), ("ell", ell, 34.0)]
    spots = [(300.0, -400.0), (900.0, -700.0), (1500.0, -560.0), (40.0, -900.0), (700.0, -300.0), (1200.0, -1000.0)]
    for si, seed in enumerate((1.0, 5.0, 17.0, 42.0, 99.0, 311.0)):  # drawn shapes over six seeds (two across x 0)
        for name, fn, size in shapes:
            cx, cz = spots[(si + len(name)) % len(spots)]
            out.append((f"sketch-{name}-s{seed:g}-at{cx:g}", "landmass", dict(sketch=fn(cx, cz, size), seed=seed)))
    out.append(("sketch-crescent-fold+", "landmass", dict(sketch=crescent(1560.0, -500.0, 60.0), seed=3.0)))
    out.append(("sketch-ell-fold-", "landmass", dict(sketch=ell(-30.0, -700.0, 30.0), seed=8.0)))
    for w in (300.0, 380.0, 600.0, 880.0):               # drawn Cs (past 400u the grass order is C35's sorted one)
        out.append((f"bigC-{w:g}", "landmass", dict(sketch=big_c(w), seed=5.0)))
    out.append(("beach", "landmass", dict(center=(672.0, -608.0), base_radius=18.0, seed=9.0,
                                          beach={"bearing": (110.0, 160.0)})))
    out.append(("beach-s3", "landmass", dict(center=(672.0, -608.0), base_radius=18.0, seed=3.0,
                                             beach={"bearing": (20.0, 70.0)})))
    out.append(("prefab-frame", "landmass", dict(center=(800.0, -672.0), base_radius=40.0, seed=17.0,
                                                 prefab_frame=True)))
    out.append(("desert", "landmass", dict(center=(500.0, -500.0), base_radius=36.0, seed=12.0, ground="desert")))
    out.append(("relief", "landmass", dict(center=(900.0, -500.0), base_radius=44.0, seed=6.0, relief_amp=1.0)))
    out.append(("cell-lip-off", "direct", dict(center=(672.0, -608.0), base_radius=40.0, seed=7.0, n_patches=0,
                                               cell_lip=False)))
    out.append(("cell-lip-off-r60", "direct", dict(center=(300.0, -800.0), base_radius=60.0, seed=22.0,
                                                   cell_lip=False)))
    out.append(("direct-r72", "direct", dict(center=(800.0, -672.0), base_radius=72.0, seed=17.0)))
    return out


ACCEPTS = [
    ("acc-r72", dict(center=(800.0, -672.0), base_radius=72.0, seed=17.0)),            # the island card's case
    ("acc-seam", dict(center=(10.0, -420.0), base_radius=40.0, seed=3.0)),
    ("acc-beach", dict(center=(672.0, -608.0), base_radius=18.0, seed=9.0, beach={"bearing": (110.0, 160.0)})),
    ("acc-crescent", dict(sketch=crescent(900.0, -700.0, 70.0), seed=5.0)),
    ("acc-prefab", dict(center=(800.0, -672.0), base_radius=40.0, seed=17.0, prefab_frame=True)),
    ("acc-desert", dict(center=(500.0, -500.0), base_radius=36.0, seed=12.0, ground="desert")),
    ("acc-bigC-380", dict(sketch=big_c(380.0), seed=5.0)),
]


# ----------------------------------------------------------------------------------------------------- digests

def canon(o, out):
    """Append a bit-exact, order-keeping serialization of ``o`` to the list ``out``."""
    if o is None:
        out.append("N")
    elif isinstance(o, bool):
        out.append("T" if o else "F")
    elif isinstance(o, int):
        out.append(f"i{o}")
    elif isinstance(o, float):
        out.append("f" + o.hex())
    elif isinstance(o, str):
        out.append("s" + json.dumps(o))
    elif isinstance(o, (bytes, bytearray)):
        out.append("y" + hashlib.sha256(bytes(o)).hexdigest())
    elif isinstance(o, dict):
        out.append("{")
        for k, v in o.items():
            canon(k, out)
            out.append(":")
            canon(v, out)
            out.append(",")
        out.append("}")
    elif isinstance(o, (list, tuple)):
        out.append(("L" if isinstance(o, list) else "U") + type(o).__name__ + "[")
        for v in o:
            canon(v, out)
            out.append(",")
        out.append("]")
    elif isinstance(o, (set, frozenset)):
        parts = []
        for v in o:
            sub = []
            canon(v, sub)
            parts.append("".join(sub))
        out.append("S{" + ",".join(sorted(parts)) + "}")
    elif dataclasses.is_dataclass(o) and not isinstance(o, type):
        out.append(type(o).__name__ + "(")
        for f in dataclasses.fields(o):
            out.append(f.name + "=")
            canon(getattr(o, f.name), out)
            out.append(",")
        out.append(")")
    elif callable(o):
        out.append("callable")
    elif type(o).__module__ == "numpy":
        canon(o.tolist(), out)
    elif hasattr(o, "__dict__"):
        out.append(type(o).__name__ + "<")
        canon(vars(o), out)
        out.append(">")
    else:
        out.append("?" + type(o).__name__ + ":" + repr(o))


def digest(o) -> str:
    parts = []
    canon(o, parts)
    return hashlib.sha256("".join(parts).encode("utf-8")).hexdigest()


def digest_in(o, draft) -> str:
    """:func:`digest` with this run's own draft folder named ``<draft>`` (each side writes its own draft)."""
    parts = []
    canon(o, parts)
    text = "".join(parts)
    for form in sorted({str(draft), Path(draft).as_posix(), json.dumps(str(draft))[1:-1]}, key=len, reverse=True):
        text = text.replace(form, "<draft>")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def exc_digest(e) -> dict:
    return {"type": type(e).__name__, "msg": digest(str(e)), "reasons": digest(getattr(e, "reasons", None)),
            "where": digest(getattr(e, "where", None)), "head": str(e)[:160]}


def built_digest(built) -> dict:
    """Every mesh the builder returned, one digest each, and the rest of the dict (the callable was_land aside)."""
    meshes = {f"{k[0]},{k[1]}": digest(bm) for k, bm in built["blocks"].items()}
    rest = digest({k: v for k, v in built.items() if k not in ("blocks", "was_land")})
    return {"meshes": meshes, "block_order": [list(k) for k in built["blocks"]], "rest": rest}


# ----------------------------------------------------------------------------------------------------- the worker

def _load(kit):
    sys.path.insert(0, str(kit))
    import ff9mapkit
    assert Path(ff9mapkit.__file__).resolve().is_relative_to(Path(kit).resolve()), ff9mapkit.__file__
    from ff9mapkit.world import island as I
    assert Path(I.__file__).resolve().is_relative_to(Path(kit).resolve()), I.__file__
    return I


def _capture(I):
    """Wrap the module's build_landmass / verify_landmass (landmass reaches them as module globals) so a case's
    built dict and verify report are digested the moment they are made (an Accept stamps tangents afterwards)."""
    cap = {}
    real_build, real_verify = I.build_landmass, I.verify_landmass

    def build(*a, **k):
        t = time.perf_counter()
        b = real_build(*a, **k)
        cap["build_s"] = time.perf_counter() - t
        cap["built"] = built_digest(b)
        cap["n_blocks"] = len(b["blocks"])
        cap["n_tris"] = len(b["world"]["tris"])
        return b

    def verify(*a, **k):
        t = time.perf_counter()
        r = real_verify(*a, **k)
        cap["verify_s"] = time.perf_counter() - t
        cap["verify"] = digest(r)
        cap["clean"] = r.get("clean")
        return r
    I.build_landmass, I.verify_landmass = build, verify
    return cap


def worker_mint(I, shard, n, only, out_path):
    real_build, real_verify = I.build_landmass, I.verify_landmass
    cap = _capture(I)
    plane = I._sea_plane(1, GAME)
    empty = OUT / "emptymod"
    empty.mkdir(parents=True, exist_ok=True)
    res = {}
    for idx, (name, kind, kw) in enumerate(cases()):
        if idx % n != shard or (only and only not in name):
            continue
        cap.clear()
        t = time.perf_counter()
        row = {}
        if kind == "landmass":
            try:
                summ = I.landmass(str(empty), game=GAME, dry_run=True, target_disc=9, all_sea_target=True, **kw)
                row["result"] = digest(summ)
            except Exception as e:                       # noqa: BLE001 -- a refusal is an outcome to compare
                row["result"] = exc_digest(e)
        else:
            try:
                b = real_build(game=GAME, stamps="auto", **kw)
                row["built"] = built_digest(b)
                row["n_blocks"] = len(b["blocks"])
                row["verify_sea"] = digest(real_verify(b, sea_plane=plane))
                row["verify_nosea"] = digest(real_verify(b))
                row["clean"] = None
            except Exception as e:                       # noqa: BLE001
                row["result"] = exc_digest(e)
        row.update(cap)
        row["wall_s"] = time.perf_counter() - t
        res[name] = row
        print(f"{name:40s} {row['wall_s']:7.1f}s blocks={row.get('n_blocks')} clean={row.get('clean')}", flush=True)
    Path(out_path).write_text(json.dumps(res, indent=1), encoding="utf-8")


def _tree(root: Path) -> dict:
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            data = p.read_bytes()
            if p.name == "draft.json" and p.parent == root:  # the draft's own record: the time it was made
                rec = json.loads(data.decode("utf-8"))
                rec.pop("made", None)
                data = json.dumps(rec, sort_keys=True).encode("utf-8")
            if p.name == ".ff9world.jsonl":                # the ledger: its time and argv differ run to run
                lines = []
                for ln in data.decode("utf-8").splitlines():
                    rec = json.loads(ln)
                    rec.pop("utc", None)
                    rec.pop("argv", None)
                    lines.append(json.dumps(rec, sort_keys=True))
                data = "\n".join(lines).encode("utf-8")
            out[rel] = hashlib.sha256(data).hexdigest()
    return out


def worker_accept(I, side, only, out_path):
    from ff9mapkit.world import draft as D
    cap = _capture(I)
    res = {}
    for name, kw in ACCEPTS:
        if only and only not in name:
            continue
        root = OUT / "acc" / side / name
        if root.exists():
            shutil.rmtree(root)
        draft = D.ensure_draft(SOURCE, game=GAME, root=root, disc=9)
        assert Path(draft).resolve().is_relative_to(OUT.resolve()), draft
        before = _tree(Path(draft))
        cap.clear()
        t = time.perf_counter()
        try:
            summ = I.landmass(str(draft), game=GAME, dry_run=False, target_disc=9, all_sea_target=True, **kw)
            row = {"result": digest_in(summ, draft), "head": str(summ.get("blocks"))[:120]}
        except Exception as e:                           # noqa: BLE001
            row = {"result": exc_digest(e)}
            row["result"]["msg"] = digest_in(str(e), draft)
        row.update(cap)
        row["wall_s"] = time.perf_counter() - t
        after = _tree(Path(draft))
        row["files"] = after
        row["changed"] = sorted(k for k in after if before.get(k) != after[k])
        res[name] = row
        print(f"{name:20s} {row['wall_s']:7.1f}s changed={len(row['changed'])}", flush=True)
    Path(out_path).write_text(json.dumps(res, indent=1), encoding="utf-8")


def worker(side, kit, out_path, mode, shard, n, only):
    I = _load(kit)
    print(f"[{side}] {I.__file__}", flush=True)
    if mode == "mint":
        worker_mint(I, int(shard), int(n), only, out_path)
    else:
        worker_accept(I, side, only, out_path)


# ----------------------------------------------------------------------------------------------------- the driver

#: one-token breaks a real edit could make (``break`` mode): each must make the run DIFFER
BREAKS = {"lip-mains-seed": ("world/island.py", "LIP_MAINS_SEED = 0x11F", "LIP_MAINS_SEED = 0x120"),
          # the wall's texel density along the shore (the hardening lane's slip)
          "rock-density": ("world/island.py", "ROCK_DENSITY = 0.0125 ", "ROCK_DENSITY = 0.0126 ")}


def broken_kit(name: str) -> Path:
    rel, old, new = BREAKS[name]
    root = OUT / "broken" / name
    if root.exists():
        shutil.rmtree(root)
    shutil.copytree(REAL_KIT / "ff9mapkit", root / "ff9mapkit", ignore=shutil.ignore_patterns("__pycache__"))
    f = root / "ff9mapkit" / rel
    src = f.read_text(encoding="utf-8")
    assert src.count(old) == 1, (name, src.count(old))
    f.write_text(src.replace(old, new), encoding="utf-8")
    return root


def ensure_old():
    stamp = OLD_ROOT / "BASE"
    if stamp.is_file() and stamp.read_text().strip() == BASE:
        return
    if OLD_ROOT.exists():
        shutil.rmtree(OLD_ROOT)
    OLD_ROOT.mkdir(parents=True)
    tar = OUT / "oldpkg.tar"
    with open(tar, "wb") as f:
        subprocess.run(["git", "-C", str(WT), "archive", BASE, "ff9mapkit/ff9mapkit"], stdout=f, check=True)
    subprocess.run(["tar", "-xf", str(tar), "-C", str(OLD_ROOT)], check=True)
    tar.unlink()
    stamp.write_text(BASE)


def spawn(side, kit, out, mode, shard, n, only):
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    env["PYTHONPYCACHEPREFIX"] = str(OUT / "pycache" / side)
    log = open(str(out) + ".log", "w", encoding="utf-8")
    return subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "worker", side, str(kit), str(out), mode,
                             str(shard), str(n), only or ""], cwd=str(OUT), env=env, stdout=log,
                            stderr=subprocess.STDOUT), log


def compare(old: dict, new: dict, label: str) -> int:
    bad = 0
    if set(old) != set(new):
        print(f"[{label}] case sets differ: {sorted(set(old) ^ set(new))}")
        bad += 1
    skip = {"build_s", "verify_s", "wall_s"}
    for name in sorted(set(old) & set(new)):
        a = {k: v for k, v in old[name].items() if k not in skip}
        b = {k: v for k, v in new[name].items() if k not in skip}
        if a != b:
            bad += 1
            diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
            print(f"[{label}] DIFFER {name}: {diff}")
    return bad


def main_run(mode, shards, only):
    ensure_old()
    OUT.mkdir(parents=True, exist_ok=True)
    procs = []
    outs = {"old": [], "new": []}
    n = shards if mode == "mint" else 1
    for side, kit in (("old", OLD_KIT), ("new", NEW_KIT)):
        for s in range(n):
            o = OUT / f"{mode}-{side}-{s}.json"
            if o.exists():
                o.unlink()
            outs[side].append(o)
            procs.append(spawn(side, kit, o, mode, s, n, only))
    t = time.perf_counter()
    rcs = []
    for p, log in procs:
        rcs.append(p.wait())
        log.close()
    print(f"workers done in {time.perf_counter() - t:.0f}s, rc {rcs}")
    merged = {}
    for side in ("old", "new"):
        merged[side] = {}
        for o in outs[side]:
            if not o.exists():
                print(f"MISSING {o} (see {o}.log)")
                return 2
            merged[side].update(json.loads(o.read_text(encoding="utf-8")))
    bad = compare(merged["old"], merged["new"], mode)
    tot = len(merged["new"])
    clean = sum(1 for r in merged["new"].values() if r.get("clean") is True)
    refused = sum(1 for r in merged["new"].values() if isinstance(r.get("result"), dict))
    blocks = sum(r.get("n_blocks") or 0 for r in merged["new"].values())
    t_old = sum(r.get("wall_s", 0) for r in merged["old"].values())
    t_new = sum(r.get("wall_s", 0) for r in merged["new"].values())
    summary = {"mode": mode, "base": BASE, "only": only, "cases": tot,
               "identical": tot - bad, "differ": bad, "clean": clean,
               "refused_or_raised": refused, "blocks": blocks, "old_case_s": round(t_old, 1),
               "new_case_s": round(t_new, 1)}
    (OUT / f"{mode}-summary{('-' + only) if only else ''}.json").write_text(
        json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps(summary))
    return 1 if bad else 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "worker":
        worker(*a[1:8])
        sys.exit(0)
    if "--base" in a:                                    # the commit the old side is cut from (default BASE above)
        BASE = a[a.index("--base") + 1]
    mode = a[0] if a and not a[0].startswith("--") else "mint"
    shards = int(a[a.index("--shards") + 1]) if "--shards" in a else 3
    only = a[a.index("--only") + 1] if "--only" in a else ""
    if mode == "break":                                  # the NEW side swapped for each broken copy: must DIFFER
        got = {}
        for name in BREAKS:
            NEW_KIT = broken_kit(name)
            rc = main_run("mint", shards, only)
            got[name] = "CAUGHT" if rc else "MISSED"
            print(f"BREAK {name}: {got[name]}")
            shutil.rmtree(NEW_KIT, ignore_errors=True)
        (OUT / "breaks.json").write_text(json.dumps({"base": BASE, "only": only, "breaks": got}, indent=1),
                                         encoding="utf-8")
        sys.exit(0 if all(v == "CAUGHT" for v in got.values()) else 1)
    sys.exit(main_run(mode, shards, only))
