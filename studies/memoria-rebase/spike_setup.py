"""Rebase spike setup: in a FULL clone, commit the live stack one patch per commit on the pinned
base (branch dwix-stack), calibrate against the live clone, then merge the upstream ref (branch spike).

usage: python spike_setup.py <kit-worktree> <spike-clone> <upstream-ref>
"""
import subprocess
import sys
from pathlib import Path

KIT, SPIKE, UP = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
LIVE = Path("C:/gd/FFIX/Memoria")
sys.path.insert(0, str(KIT / "tools"))
import memoria_stack_replay as R  # noqa: E402

assert Path(R.__file__).resolve().is_relative_to(KIT.resolve()), R.__file__
BASE = R.base_commit()
BOM = b"\xef\xbb\xbf"


def git(*a, check=True, input=None):
    r = subprocess.run(["git", *a], cwd=str(SPIKE), capture_output=True, input=input)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(a)}: {r.stderr.decode('utf-8', 'replace')}")
    return r


def lf(b):
    return b.replace(b"\r\n", b"\n")


for k, v in (("core.autocrlf", "true"), ("core.safecrlf", "false"), ("user.name", "dwix-spike"),
             ("user.email", "spike@localhost"), ("merge.conflictstyle", "diff3"), ("core.longpaths", "true")):
    git("config", k, v)
git("checkout", "-q", "-f", "--detach", BASE)
git("read-tree", "--empty")
git("clean", "-q", "-fdx")
git("checkout", "-q", "-f", "-B", "dwix-stack", BASE)

order = [n for n in R.stack() if n not in R.DEAD]
files, bad = [], []
for n in order:
    out = b""
    for p, s in R.sections((R.PATCHES / n).read_bytes()):
        if not p:
            continue
        if p not in files:
            files.append(p)
        tgt = SPIKE / p
        crlf = (b"\r\n" in tgt.read_bytes()) if tgt.exists() else (b"\r\n" in s)
        out += R.normalise_eol(s, crlf)
    r = git("apply", "--binary", "--whitespace=nowarn", "-p1", "-", check=False, input=out)
    if r.returncode != 0:
        bad.append(n)
        print(f"REPLAY FAIL {n}: {r.stderr.decode('utf-8', 'replace').strip()[:500]}")
    git("add", "-A")
    git("commit", "-q", "--allow-empty", "-m", n)
print(f"replayed {len(order)} patches on {BASE}; failures: {bad}")

same, diff = 0, []
for f in files:
    a, b = lf((SPIKE / f).read_bytes()), lf((LIVE / f).read_bytes())
    if a.startswith(BOM) != b.startswith(BOM):
        a, b = a.removeprefix(BOM), b.removeprefix(BOM)
    if a == b:
        same += 1
    else:
        diff.append(f)
print(f"calibration vs live clone: {same}/{len(files)} equal; differ={diff}")
if bad or diff:
    sys.exit(2)

git("checkout", "-q", "-B", "spike", "dwix-stack")
m = git("merge", "--no-ff", "--no-commit", UP, check=False)
st = git("status", "--porcelain").stdout.decode().splitlines()
conf = [l for l in st if l[:2] in ("UU", "UD", "DU", "AA", "AU", "UA", "DD")]
print(f"merge {UP}: {len(conf)} conflicted paths")
for l in conf:
    p = SPIKE / l[3:]
    n = p.read_bytes().count(b"\n<<<<<<< ") if p.exists() else 0
    print(f"  {l[:2]} {n:3} {l[3:]}")
