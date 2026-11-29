r"""THE DEEP ROLLS -- more rolls of the dice where the draw census is known to be open.

    py deep_rolls.py                 # the plan: the containers with a row some corpus-wide roll lacks
    py deep_rolls.py --run           # render them under the rolls beyond the corpus-wide ones (SCRATCH)

Every container is rendered under ``census_dirs.ROLLS`` rolls of the effect programs' random generator.
A container whose read or CLUT rows are the same under all of them shows no sign of the dice at that
grain.  One with a row some roll lacks is OPEN: it is known to have reads that come and go, so a few
rolls are known not to be enough for it.  Those -- and only those -- are rendered under
``census_dirs.DEEP_ROLLS`` rolls in all, each into its roll's own folder (``screen-skip-channel-rollN``,
which for the deep rolls holds the open containers only).  ``screen_gates.py`` C2 then checks that the
deep rolls hold exactly the open containers and pins the rows only one roll saw, before and after.

Reads `C:\gd\SCRATCH\summon-format` ONLY and writes there; runs the user's own plugin headless
(``headless/raster.py routes --draw --roll N``), pinned build only.
"""
from __future__ import annotations

import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import census_dirs as CD                                          # noqa: E402

RASTER = os.path.normpath(os.path.join(_HERE, "..", "headless", "raster.py"))


def open_containers() -> list:
    """The containers with a read or CLUT row some corpus-wide roll has and another lacks."""
    import screen_gates as SG
    SG.census(folders=CD.NEW["SCREEN"][:CD.ROLLS])
    print("corpus-wide rolls: %s; rows only one of them saw (read, CLUT): %s"
          % (SG.ROLL_DOCS, SG.ONE_ROLL["wide"]))
    return list(SG.OPEN)


def run(ids: list, parallel: int, jobs: int) -> int:
    only = ",".join(str(i) for i in ids)

    def one(roll: int) -> tuple:
        cmd = [sys.executable, "-I", RASTER, "routes", "--draw", "--roll", str(roll), "--only", only,
               "--jobs", str(jobs), "--resume", "--timeout", "5400"]
        cp = subprocess.run(cmd, capture_output=True, text=True, cwd=os.path.dirname(RASTER))
        return roll, cp.returncode, (cp.stdout + cp.stderr).strip().splitlines()[-1:]

    bad = 0
    with ThreadPoolExecutor(max_workers=max(1, parallel)) as ex:
        for roll, rc, tail in ex.map(one, range(CD.ROLLS, CD.DEEP_ROLLS)):
            print("roll %2d: exit %d  %s" % (roll, rc, tail[0] if tail else ""), flush=True)
            bad += int(rc != 0 or not tail or ", 0 errors," not in tail[0])
    return bad


def main(argv=None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    ids = open_containers()
    print("OPEN: %d container(s) -- %s" % (len(ids), ", ".join("ef%03d" % e for e in ids)))
    if "--run" not in args:
        print("(the plan only; --run renders them under rolls %d-%d)" % (CD.ROLLS, CD.DEEP_ROLLS - 1))
        return 0
    if not ids:
        return 0
    parallel = int(args[args.index("--parallel") + 1]) if "--parallel" in args else 4
    jobs = int(args[args.index("--jobs") + 1]) if "--jobs" in args else 3
    return 1 if run(ids, parallel, jobs) else 0


if __name__ == "__main__":
    sys.exit(main())
