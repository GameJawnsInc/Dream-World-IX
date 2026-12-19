"""s179 offline proof: build and run the three netsync selftests (and the GM1 bench) OFF the live game.

  py build.py BUILDDIR            stage + extract to a fixpoint + compile + check the stubs + run the three proof lines
  py build.py BUILDDIR gm1        ... and the GM1 bench (decision 27's apply on a bench PLAYER)
  py build.py BUILDDIR gm1 gm2    ... and the s180 GM2 bench (the kind-2 gates and apply on bench PLAYERs)
  py build.py BUILDDIR rows       ... and list every failing row of each proof
  py build.py BUILDDIR --no-run   stage + compile only

BUILDDIR is scratch (it is wiped of generated files, never of anything else): put it under a temp folder, never in the repo.
This folder holds SOURCES AND SCRIPTS ONLY. No clone source is stored here: src/ and real/ are copied from the clone at build
time (the names are in src.txt and real.txt), and stubs/gen_*.cs are re-extracted from the clone by gen_stubs.py. The proof
never constructs the netsync HOST role (NetSyncSocket(true, ...)) and never opens a listener.
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CLONE = "C:/gd/FFIX/Memoria/Assembly-CSharp/"
SCRIPTS = ["gen_stubs.py", "csmembers.py", "check_stubs.py", "main.cs", "gm1bench.cs", "gm2bench.cs",   # s180 W1e + gm2bench.cs
           "wanted.json", "shell.json", "types.json", "placeholders.json", "manual.json"]   # s180 W1c + manual.json


def clone_index():
    index = {}
    for root, _, files in os.walk(CLONE):
        for f in files:
            if f.endswith(".cs"):
                index.setdefault(f, []).append(os.path.join(root, f))
    return index


def stage(bd):
    os.makedirs(bd, exist_ok=True)
    for d in ("src", "real", "stubs"):
        p = os.path.join(bd, d)
        if os.path.isdir(p):
            shutil.rmtree(p)
        os.makedirs(p)
    for f in SCRIPTS:
        shutil.copyfile(os.path.join(HERE, f), os.path.join(bd, f))
    for f in os.listdir(os.path.join(HERE, "stubs")):
        shutil.copyfile(os.path.join(HERE, "stubs", f), os.path.join(bd, "stubs", f))
    index = clone_index()
    for d in ("src", "real"):
        for name in open(os.path.join(HERE, d + ".txt")).read().split():
            cands = index.get(name, [])
            if len(cands) != 1:
                sys.exit("build.py: %s/%s has %d clone files of that name" % (d, name, len(cands)))
            shutil.copyfile(cands[0], os.path.join(bd, d, name))
    prime = None
    for p in (r"C:\gd\FFIX\Memoria\Output\Memoria.Prime.dll", r"C:\gd\FFIX\Memoria\Memoria.Prime\obj\Release\Memoria.Prime.dll",
              r"C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX\x64\FF9_Data\Managed\Memoria.Prime.dll"):
        if os.path.exists(p):
            prime = p
            break
    shutil.copyfile(prime, os.path.join(bd, "Memoria.Prime.dll"))   # the exe loads it from beside itself


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    bd = os.path.abspath(sys.argv[1])
    if os.path.commonpath([bd, HERE]) == HERE:
        sys.exit("build.py: BUILDDIR must be outside the repo folder")
    rest = sys.argv[2:]
    stage(bd)
    r = subprocess.run([sys.executable, "gen_stubs.py"], cwd=bd, capture_output=True, text=True)
    tail = (r.stdout + r.stderr).strip().splitlines()
    print("gen_stubs: " + (tail[-2] if len(tail) >= 2 else "") + " | " + (tail[-1] if tail else "(no output)"))
    if not os.path.exists(os.path.join(bd, "proof.exe")) or "errors=0" not in (r.stdout or ""):
        print(open(os.path.join(bd, "build.log"), encoding="utf-8", errors="replace").read()[-4000:])
        sys.exit("build.py: the proof did not compile")
    c = subprocess.run([sys.executable, "check_stubs.py"], cwd=bd, capture_output=True, text=True)
    print((c.stdout + c.stderr).strip())
    if c.returncode != 0:
        sys.exit("build.py: the stubs drifted from the clone")
    if "--no-run" in rest:
        return 0
    args = [a for a in rest if a in ("gm1", "gm2", "rows")]   # s180 W1e + gm2
    p = subprocess.run([os.path.join(bd, "proof.exe")] + args, cwd=bd)
    return p.returncode


if __name__ == "__main__":
    sys.exit(main())
