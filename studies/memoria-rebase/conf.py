"""Conflict helper for the spike clone.

  python conf.py dump <relpath> [idx[,idx..]] [--ctx N] [--no-base] [--width W]
  python conf.py apply <resolutions.py>     # RES = {relpath: {idx: str | callable(ours, base, theirs) -> str}}
  python conf.py left                       # remaining conflict markers per file

Resolution strings are LF; they are written back in the file's own EOL.
"""
import subprocess
import sys
from pathlib import Path

SPIKE = Path("C:/gd/FFIX/Memoria-spike")


def parse(text):
    """-> list of ('text', [lines]) | ('conf', ours, base, theirs)"""
    out, buf, i, lines = [], [], 0, text.split("\n")
    while i < len(lines):
        if lines[i].startswith("<<<<<<< "):
            out.append(("text", buf))
            buf = []
            ours, base, theirs, mode = [], [], [], "o"
            i += 1
            while not lines[i].startswith(">>>>>>> "):
                if lines[i].startswith("||||||| "):
                    mode = "b"
                elif lines[i] == "=======":
                    mode = "t"
                else:
                    {"o": ours, "b": base, "t": theirs}[mode].append(lines[i])
                i += 1
            out.append(("conf", ours, base, theirs))
        else:
            buf.append(lines[i])
        i += 1
    out.append(("text", buf))
    return out


def load(rel):
    raw = (SPIKE / rel).read_bytes()
    crlf = b"\r\n" in raw
    return raw.replace(b"\r\n", b"\n").decode("utf-8"), crlf


def dump(rel, want, ctx, show_base, width):
    text, _ = load(rel)
    parts, k = parse(text), 0
    for j, p in enumerate(parts):
        if p[0] != "conf":
            continue
        if want is None or k in want:
            print(f"=================== {rel} [{k}]")
            for l in parts[j - 1][1][-ctx:] if ctx else []:
                print("   | " + l[:width])
            for l in p[1]:
                print(" O | " + l[:width])
            if show_base:
                for l in p[2]:
                    print(" B | " + l[:width])
            for l in p[3]:
                print(" T | " + l[:width])
            for l in parts[j + 1][1][:ctx] if ctx else []:
                print("   | " + l[:width])
        k += 1


def apply(resfile):
    ns = {}
    exec(Path(resfile).read_text(encoding="utf-8"), ns)
    for rel, table in ns["RES"].items():
        text, crlf = load(rel)
        parts, k, out, done = parse(text), 0, [], 0
        for p in parts:
            if p[0] == "text":
                out.extend(p[1])
                continue
            r = table.get(k)
            if r is None:
                out.append("<<<<<<< HEAD")
                out.extend(p[1])
                out.append("||||||| base")
                out.extend(p[2])
                out.append("=======")
                out.extend(p[3])
                out.append(">>>>>>> upstream")
            else:
                if callable(r):
                    r = r("\n".join(p[1]), "\n".join(p[2]), "\n".join(p[3]))
                if r != "":
                    out.extend(r.split("\n"))
                done += 1
            k += 1
        res = "\n".join(out)
        if crlf:
            res = res.replace("\n", "\r\n")
        (SPIKE / rel).write_bytes(res.encode("utf-8"))
        print(f"{rel}: resolved {done} of {k}")
    for rel, old, new in ns.get("EDITS", []):
        text, crlf = load(rel)
        if text.count(old) != 1:
            print(f"EDIT SKIPPED {rel}: anchor occurs {text.count(old)}x: {old[:90]!r}")
            continue
        text = text.replace(old, new)
        (SPIKE / rel).write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print(f"{rel}: edit applied")


def left():
    r = subprocess.run(["git", "diff", "--name-only", "--diff-filter=U"], cwd=SPIKE, capture_output=True, text=True)
    tot = 0
    for rel in [l for l in r.stdout.splitlines() if l]:
        p = SPIKE / rel
        n = len([1 for x in parse(load(rel)[0]) if x[0] == "conf"]) if p.exists() else -1
        tot += max(n, 0)
        print(f"{n:3} {rel}")
    print("total regions left:", tot)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "dump":
        args = sys.argv[2:]
        ctx = int(args[args.index("--ctx") + 1]) if "--ctx" in args else 0
        width = int(args[args.index("--width") + 1]) if "--width" in args else 200
        pos = [a for i, a in enumerate(args) if not a.startswith("--") and (i == 0 or args[i - 1] not in ("--ctx", "--width"))]
        want = {int(x) for x in pos[1].split(",")} if len(pos) > 1 else None
        dump(pos[0], want, ctx, "--no-base" not in args, width)
    elif cmd == "apply":
        apply(sys.argv[2])
    else:
        left()
