"""What changed in the stock data tables Memoria ships, between two revisions of its repo.

For every CSV under Memoria.Patcher/StreamingAssets/Data: the `#!` option lines, the column legend, the type row and how
many data rows changed. A kit reader that keys on a legend name, or encodes a column by its old type, breaks exactly here.

usage: python csv_census.py <old-ref> <new-ref> [--rows]
"""
import subprocess
import sys

CLONE = "C:/gd/FFIX/Memoria-spike"
ROOT = "Memoria.Patcher/StreamingAssets/Data"
OLD, NEW = sys.argv[1], sys.argv[2]


def git(*a):
    return subprocess.run(["git", *a], cwd=CLONE, capture_output=True).stdout


def files(ref):
    return {l for l in git("ls-tree", "-r", "--name-only", ref, "--", ROOT).decode().splitlines() if l.lower().endswith(".csv")}


def parts(ref, path):
    text = git("show", f"{ref}:{path}").decode("cp1252", "replace").replace("\r\n", "\n")
    opts, legend, types, rows = [], None, None, []
    for line in text.split("\n"):
        s = line.strip()
        if not s:
            continue
        if s.startswith("#!"):
            opts.append(s[2:].strip())
        elif s.startswith("#"):
            if ";" in s and legend is None:
                legend = [c.strip() for c in s.lstrip("# ").split(";")]
            elif ";" in s and types is None:
                types = [c.strip() for c in s.lstrip("# ").split(";")]
        else:
            rows.append(s)
    return opts, legend or [], types or [], rows


old_f, new_f = files(OLD), files(NEW)
print(f"{len(old_f)} tables at {OLD}, {len(new_f)} at {NEW}; added {sorted(new_f - old_f)}; removed {sorted(old_f - new_f)}")
for path in sorted(old_f & new_f):
    a, b = parts(OLD, path), parts(NEW, path)
    if a[:3] == b[:3] and a[3] == b[3]:
        continue
    name = path[len(ROOT) + 1:]
    changed_rows = sum(1 for x, y in zip(a[3], b[3]) if x != y) + abs(len(a[3]) - len(b[3]))
    head = []
    if a[0] != b[0]:
        head.append(f"options +{sorted(set(b[0]) - set(a[0]))} -{sorted(set(a[0]) - set(b[0]))}")
    ren = [(x, y) for x, y in zip(a[1], b[1]) if x != y]
    if ren or len(a[1]) != len(b[1]):
        head.append(f"legend {len(a[1])}->{len(b[1])} cols; renamed " + ", ".join(f"{x}->{y}" for x, y in ren[:24]))
    ty = [(n, x, y) for n, x, y in zip(b[1], a[2], b[2]) if x != y]
    if ty:
        head.append("types " + ", ".join(f"{n}:{x}->{y}" for n, x, y in ty[:16]))
    print(f"\n## {name}  ({changed_rows} of {len(b[3])} rows differ)")
    for h in head:
        print("   " + h)
    if "--rows" in sys.argv and changed_rows:
        k = next(i for i, (x, y) in enumerate(zip(a[3], b[3])) if x != y) if any(x != y for x, y in zip(a[3], b[3])) else None
        if k is not None:
            print("   e.g. old: " + a[3][k][:200])
            print("        new: " + b[3][k][:200])
