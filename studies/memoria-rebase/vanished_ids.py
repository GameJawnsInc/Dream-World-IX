"""Compile-break proxy: identifiers our stack's ADDED lines use that existed in upstream C# at the
base and exist NOWHERE in upstream C# at the target. Catches removals/renames, not signature changes.

usage: python vanished_ids.py <probe-clone> <stackrepo> <base> <target>
"""
import io
import re
import subprocess
import sys
import tarfile
from collections import defaultdict

CLONE, REPO, BASE, UP = sys.argv[1:5]
TOK = re.compile(rb"[A-Za-z_][A-Za-z0-9_]{2,}")


def tokens(ref):
    data = subprocess.run(["git", "archive", "--format=tar", ref, "Assembly-CSharp", "Memoria.Prime"],
                          cwd=CLONE, capture_output=True, check=True).stdout
    out = set()
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        for m in t:
            if m.isfile() and m.name.endswith(".cs"):
                out.update(TOK.findall(t.extractfile(m).read()))
    return out


a, b = tokens(BASE), tokens(UP)
gone = a - b
print(f"identifiers in upstream C# at base: {len(a)}; at target: {len(b)}; vanished: {len(gone)}")

diff = subprocess.run(["git", "diff", "-U0", "base", "stack"], cwd=REPO, capture_output=True, check=True).stdout
uses = defaultdict(lambda: defaultdict(int))
cur = None
for line in diff.split(b"\n"):
    if line.startswith(b"+++ b/"):
        cur = line[6:].decode()
    elif line.startswith(b"+") and not line.startswith(b"+++"):
        code = line[1:].split(b"//")[0]
        for t in TOK.findall(code):
            if t in gone:
                uses[t.decode()][cur] += 1
print(f"vanished identifiers referenced by our added code (comments stripped): {len(uses)}")
for t in sorted(uses, key=lambda k: -sum(uses[k].values())):
    fs = uses[t]
    print(f"  {t:40} {sum(fs.values()):4} uses in {len(fs):2} files: "
          + ", ".join(f.rsplit('/', 1)[-1] for f in sorted(fs, key=lambda k: -fs[k])[:6]))
