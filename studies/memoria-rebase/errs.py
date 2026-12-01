"""Count and classify msbuild errors: python errs.py <errfile> [--list]"""
import collections
import re
import sys

L = [l for l in open(sys.argv[1], encoding="utf-8", errors="replace") if ": error " in l]
seen, E = set(), []
for l in L:
    m = re.match(r"\s*(?:\d+>)?(.*?)\((\d+),(\d+)\): error (\w+): (.*?) \[", l)
    if not m:
        print("UNPARSED", l[:220].rstrip())
        continue
    k = (m.group(1), m.group(2), m.group(3), m.group(4))
    if k in seen:
        continue
    seen.add(k)
    f = m.group(1).replace("\\", "/").split("Memoria-spike/")[-1]
    E.append((f, int(m.group(2)), m.group(4), m.group(5)))
print("unique errors:", len(E), " (raw lines", len(L), ")")
for f, n in collections.Counter(e[0] for e in E).most_common():
    print(f"{n:4} {f}")
print()


def norm(msg):
    return re.sub(r"\s+", " ", msg)[:170]


for (c, m), n in collections.Counter((e[2], norm(e[3])) for e in E).most_common(70):
    print(f"{n:4} {c} {m}")
if "--list" in sys.argv:
    print()
    for e in sorted(E):
        print(f"{e[0].rsplit('/', 1)[-1]}:{e[1]}: {e[2]} {e[3][:150]}")
