"""Which stock-bundle reads each World-tab card's jobs make (C37's census for S1, the disk cache of the stock world):
every card's Check and Accept argv (jobs_common, the card's own command() builders) run IN PROCESS through cli.main,
one process per job as the card runs them, with the readers wrapped to record each call and the kit frames that made
it. Recorded per job:

  unitypy      was UnityPy imported at all
  env          world.extract._worldmap_env calls: (disc) and the calling kit frames
  load_env     ff9mapkit.extract._load_env calls (any bundle): the bundle and the callers
  read_block   world.extract.read_block calls: (disc, lod, part), the count, and the callers
  container    who iterated an env's .container / .objects

    py studies/overworld-editor/perf/bundle_census.py      -> out/perf/step/bundle_census.json
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jobs_common as J  # noqa: E402
from jobs_wall import job_env  # noqa: E402

OUT = J.WT / "studies" / "overworld-editor" / "out" / "perf" / "step"

WORKER = r'''
import collections, json, sys, traceback
from pathlib import Path
rec = {"env": collections.Counter(), "load_env": collections.Counter(), "read_block": collections.Counter(),
       "container": collections.Counter()}
def where():
    fr = [f for f in traceback.extract_stack()[:-2] if "ff9mapkit" in f.filename and "\\extract.py" not in f.filename[-11:]]
    return " < ".join(f"{Path(f.filename).stem}.{f.name}:{f.lineno}" for f in fr[-3:][::-1])
from ff9mapkit import extract as FX
from ff9mapkit.world import extract as WX
_le, _we, _rb = FX._load_env, WX._worldmap_env, WX.read_block
def load_env(path, *a, **k):
    env = _le(path, *a, **k)
    rec["load_env"][f"{Path(str(path)).name} | {where()}"] += 1
    return env
def worldmap_env(disc=1, game=None):
    env = _we(disc, game)
    rec["env"][f"disc{disc} | {where()}"] += 1
    return env
def read_block(x, y, *, disc=1, lod="0_1", part="terrain", game=None):
    rec["read_block"][f"disc{disc} {lod} {part} | {where()}"] += 1
    return _rb(x, y, disc=disc, lod=lod, part=part, game=game)
FX._load_env, WX._worldmap_env, WX.read_block = load_env, worldmap_env, read_block
import importlib, pkgutil, ff9mapkit.world as W
for m in pkgutil.iter_modules(W.__path__):                 # rebind every `from .extract import read_block` alias
    try:
        mod = importlib.import_module(f"ff9mapkit.world.{m.name}")
    except Exception:
        continue
    for name, fn in (("read_block", read_block), ("_worldmap_env", worldmap_env)):
        if getattr(mod, name, None) in (_rb, _we):
            setattr(mod, name, fn)
from ff9mapkit import cli
rc = cli.main(sys.argv[2:])
out = {k: dict(v) for k, v in rec.items()}
out["unitypy"] = "UnityPy" in sys.modules
out["rc"] = rc
Path(sys.argv[1]).write_text(json.dumps(out, indent=1), encoding="utf-8")
'''


def main():
    from ff9mapkit.world import draft as D
    OUT.mkdir(parents=True, exist_ok=True)
    spots = json.loads((J.OUT / "spots.json").read_text(encoding="utf-8"))
    res = {}
    for verb in ["forest", "carry", "island", "mountain", "terrain", "sink", "coast"]:
        root = OUT / "census" / verb
        d = D.ensure_draft(J.SOURCE, game=J.GAME, root=root)
        tmp = Path(tempfile.mkdtemp(prefix=f"census_{verb}_"))
        base = J.draft()
        jobs = [("check", J.check_argv(verb, base, tmp / "c.json"))]
        jobs += [(f"accept{k + 1}", [sys.executable, "-m", "ff9mapkit", "--game", str(J.GAME)] + a)
                 for k, a in enumerate(spots.get(verb, {}).get("accept_calls") or [])]
        for kind, argv in jobs:
            argv = [str(a).replace(str(base), str(d)) for a in argv]
            i = argv.index("-m")
            rep = tmp / f"{kind}.census.json"
            r = subprocess.run([sys.executable, "-c", WORKER, str(rep)] + argv[i + 2:], cwd=str(J.kit_cwd()),
                               env=job_env(), capture_output=True, text=True, encoding="utf-8", errors="replace")
            got = json.loads(rep.read_text(encoding="utf-8")) if rep.exists() else {"error": r.stderr[-1500:]}
            res[f"{verb}.{kind}"] = got
            print(f"{verb:9s} {kind:8s} rc={got.get('rc')} unitypy={got.get('unitypy')} "
                  f"env={sum((got.get('env') or {}).values())} load_env={sum((got.get('load_env') or {}).values())} "
                  f"read_block={sum((got.get('read_block') or {}).values())}", flush=True)
    (OUT / "bundle_census.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
