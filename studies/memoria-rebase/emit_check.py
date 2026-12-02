"""Patch-file round trip for the re-cut stack: emit each commit of <base>..<tip> as a patch FILE, apply the files in order
to a pristine <base> index, and require the resulting tree to equal <tip>'s. Proves the stack survives as files, not only
as commits. Works on the index alone (blobs), so the working tree's line endings play no part.

usage: python emit_check.py <base> <tip> <out-dir>
"""
import os
import subprocess
import sys
from pathlib import Path

SPIKE = Path("C:/gd/FFIX/Memoria-spike")
BASE, TIP, OUT = sys.argv[1], sys.argv[2], Path(sys.argv[3])
OUT.mkdir(parents=True, exist_ok=True)
for f in OUT.glob("*.patch"):
    f.unlink()
env = dict(os.environ, GIT_INDEX_FILE=str(OUT / "index.tmp"))


def git(*a, check=True, input=None, e=None):
    r = subprocess.run(["git", "-c", "core.autocrlf=false", *a], cwd=str(SPIKE), capture_output=True, input=input, env=e)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(a)}: {r.stderr.decode('utf-8', 'replace')[:600]}")
    return r


commits = [l.split(" ", 1) for l in git("log", "--reverse", "--format=%H %s", f"{BASE}..{TIP}").stdout.decode().splitlines()]
git("read-tree", BASE, e=env)
total, empty = 0, []
for i, (sha, subj) in enumerate(commits):
    raw = git("diff", "--binary", "--full-index", f"{sha}^", sha).stdout
    name = subj if subj.endswith(".patch") else subj + ".patch"
    (OUT / f"{i:03d}-{name}").write_bytes(raw)
    total += len(raw)
    if not raw:
        empty.append(subj)
        continue
    git("apply", "--cached", "--binary", "--whitespace=nowarn", "-", input=raw, e=env)
tree = git("write-tree", e=env).stdout.decode().strip()
want = git("rev-parse", f"{TIP}^{{tree}}").stdout.decode().strip()
print(f"{len(commits)} patch files, {total / 1e6:.1f} MB; empty: {empty}")
print("ROUND TRIP", "OK" if tree == want else "MISMATCH", tree[:12], want[:12])
(OUT / "index.tmp").unlink(missing_ok=True)
sys.exit(0 if tree == want else 2)
