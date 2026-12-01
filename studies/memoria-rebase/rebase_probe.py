"""Rebase-cost probe: replay the live memoria-patches stack as one commit per patch on the pinned
base, then trial-merge it against an upstream ref and attribute each conflict to the patches whose
lines sit inside it. Everything is LF-normalised so EOL storage cannot fake a conflict.

usage: python rebase_probe.py <kit-worktree> <probe-clone> <upstream-ref> <out-dir>
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

KIT, CLONE, UP, OUT = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4])
LIVE = Path("C:/gd/FFIX/Memoria")
sys.path.insert(0, str(KIT / "tools"))
import memoria_stack_replay as R  # noqa: E402

assert Path(R.__file__).resolve().is_relative_to(KIT.resolve()), R.__file__
BASE = R.base_commit()
BOM = b"\xef\xbb\xbf"


def git(*a, cwd, check=True, input=None):
    r = subprocess.run(["git", *a], cwd=str(cwd), capture_output=True, input=input)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(a)}: {r.stderr.decode('utf-8', 'replace')}")
    return r


def lf(b):
    return b.replace(b"\r\n", b"\n")


def blob(ref, path):
    r = git("show", f"{ref}:{path}", cwd=CLONE, check=False)
    return lf(r.stdout) if r.returncode == 0 else None


order = [n for n in R.stack() if n not in R.DEAD]
secs_by_patch = {}
files = []
for n in order:
    secs = [(p, lf(s)) for p, s in R.sections((R.PATCHES / n).read_bytes()) if p]
    secs_by_patch[n] = secs
    for p, _ in secs:
        if p not in files:
            files.append(p)

repo = OUT / "stackrepo"
if repo.exists():
    shutil.rmtree(repo, onerror=lambda f, p, e: (Path(p).chmod(0o666), f(p)))
repo.mkdir(parents=True)
git("init", "-q", cwd=repo)
for k, v in (("core.autocrlf", "false"), ("core.safecrlf", "false"), ("user.name", "probe"),
             ("user.email", "probe@localhost"), ("merge.conflictstyle", "diff3"), ("core.longpaths", "true")):
    git("config", k, v, cwd=repo)


def write_ref(ref):
    n = 0
    for f in files:
        b = blob(ref, f)
        p = repo / f
        if b is None:
            if p.exists():
                p.unlink()
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b)
        n += 1
    return n


present = write_ref(BASE)
git("add", "-A", cwd=repo)
git("commit", "-q", "-m", "BASE", cwd=repo)
git("branch", "base", cwd=repo)
print(f"base {BASE}: {present}/{len(files)} patched files exist at base; {len(order)} live patches")

replay = {}
for n in order:
    data = b"".join(s for _, s in secs_by_patch[n])
    r = git("apply", "--binary", "--whitespace=nowarn", "-p1", "-", cwd=repo, check=False, input=data)
    status = "ok"
    if r.returncode != 0:
        pf = OUT / "current.patch"
        pf.write_bytes(data)
        r2 = subprocess.run(["patch", "-p1", "--binary", "-F3", "-s", "-f", "--no-backup-if-mismatch", "-i", str(pf)],
                            cwd=str(repo), capture_output=True)
        status = "FUZZ" if r2.returncode == 0 else "FAIL"
        if status == "FAIL":
            print(f"REPLAY FAIL {n}: {r.stderr.decode('utf-8', 'replace').strip()[:400]}")
    replay[n] = status
    git("add", "-A", cwd=repo)
    git("commit", "-q", "--allow-empty", "-m", n, cwd=repo)
git("branch", "stack", cwd=repo)
print("replay on base:", {s: list(replay.values()).count(s) for s in set(replay.values())})

# --- calibration: does the replayed tip equal the live clone's working tree? ---
same, diff, missing = 0, [], []
for f in files:
    t = repo / f
    lv = LIVE / f
    if not t.exists() or not lv.exists():
        missing.append(f)
        continue
    a, b = t.read_bytes(), lf(lv.read_bytes())
    if a.startswith(BOM) != b.startswith(BOM):
        a, b = a.removeprefix(BOM), b.removeprefix(BOM)
    if a == b:
        same += 1
    else:
        diff.append(f)
print(f"calibration vs live clone: {same}/{len(files)} equal; differ={diff}; missing={missing}")

# --- the upstream lane ---
git("checkout", "-q", "-b", "upstream", "base", cwd=repo)
write_ref(UP)
git("add", "-A", cwd=repo)
git("commit", "-q", "--allow-empty", "-m", f"UPSTREAM {UP}", cwd=repo)
up_changed = git("diff", "--name-status", "base", "upstream", cwd=repo).stdout.decode().splitlines()
print(f"upstream {UP}: changed {len(up_changed)} of the {present} patched stock files")

# --- trial merge ---
git("checkout", "-q", "-b", "trial", "stack", cwd=repo)
m = git("merge", "--no-commit", "--no-ff", "upstream", cwd=repo, check=False)
conf_files = [l for l in git("diff", "--name-only", "--diff-filter=U", cwd=repo).stdout.decode().splitlines() if l]
status = git("status", "--porcelain", cwd=repo).stdout.decode().splitlines()

# blame the stack tip, per file
def blame(f):
    out = git("blame", "-s", "--line-porcelain", "stack", "--", f, cwd=repo).stdout.decode("utf-8", "replace")
    commits, summ, cur = [], {}, None
    for line in out.split("\n"):
        mm = re.match(r"^([0-9a-f]{40}) \d+ \d+", line)
        if mm:
            cur = mm.group(1)
        elif line.startswith("summary ") and cur:
            summ[cur] = line[8:]
        elif line.startswith("\t"):
            commits.append(cur)
    return [summ.get(c, "?") for c in commits]


report = {"upstream": UP, "base": BASE, "files": len(files), "conflict_files": {}, "replay": replay,
          "calibration": {"same": same, "diff": diff, "missing": missing}, "up_changed": up_changed}
per_patch = {}
total = 0
for f in conf_files:
    p = repo / f
    if not p.exists():
        report["conflict_files"][f] = {"kind": "modify/delete", "regions": []}
        continue
    text = p.read_bytes().decode("utf-8", "replace").split("\n")
    tip = (git("show", f"stack:{f}", cwd=repo).stdout.decode("utf-8", "replace")).split("\n")
    owners = blame(f)
    regions, i, cursor = [], 0, 0
    while i < len(text):
        if text[i].startswith("<<<<<<< "):
            ours, basel, theirs, mode = [], [], [], "o"
            i += 1
            while not text[i].startswith(">>>>>>> "):
                if text[i].startswith("||||||| "):
                    mode = "b"
                elif text[i] == "=======":
                    mode = "t"
                else:
                    {"o": ours, "b": basel, "t": theirs}[mode].append(text[i])
                i += 1
            # locate the ours block in the tip file, from the cursor on
            pats = set()
            if ours:
                for j in range(cursor, len(tip) - len(ours) + 1):
                    if tip[j:j + len(ours)] == ours:
                        pats = {owners[k] for k in range(j, j + len(ours)) if k < len(owners)} - {"BASE"}
                        cursor = j + len(ours)
                        break
            regions.append({"ours": len(ours), "base": len(basel), "theirs": len(theirs),
                            "patches": sorted(pats)})
            for q in pats:
                per_patch.setdefault(q, []).append(f)
            total += 1
        i += 1
    report["conflict_files"][f] = {"kind": "content", "regions": regions}
report["per_patch"] = {k: sorted(set(v)) for k, v in per_patch.items()}
report["status"] = status
(OUT / f"report-{UP.replace('/', '_')}.json").write_text(json.dumps(report, indent=1), encoding="utf-8")

print(f"\nTRIAL MERGE vs {UP}: {len(conf_files)} conflicted files, {total} conflict regions")
for f, d in report["conflict_files"].items():
    if d["kind"] != "content":
        print(f"  {d['kind']:14} {f}")
        continue
    for r in d["regions"]:
        print(f"  {Path(f).name:42} ours={r['ours']:4} base={r['base']:4} theirs={r['theirs']:4}  "
              f"{','.join(x.split('-')[0] for x in r['patches']) or '(deletion/unattributed)'}")
print(f"\npatches implicated: {len(per_patch)} of {len(order)}")
for k in sorted(per_patch, key=lambda n: int(re.match(r's(\d+)', n).group(1))):
    print(f"  {k}: {', '.join(Path(x).name for x in sorted(set(per_patch[k])))}")
