"""Regenerate memoria-patches/ from the re-cut stack, and prove the files rebuild it.   py land_patches.py <kit-root> [--verify-only]

RUN THIS ONLY ON THE LANDING BRANCH. It rewrites every live patch in <kit-root>/memoria-patches to its re-cut form
(the matching commit of ``rel-hotfix..rebased`` in the spike clone), deletes a patch the new base made empty, adds the
port commit as the next numbered patch, and moves BASE_COMMIT. Until the shared clone and the install move too, a
kit tree carrying this output cannot build the engine the other sessions run: it must not reach master early.

Then it verifies, twice, that the FILES are the stack:

A. blobs only: the files, in the replay tool's own order, applied to the new base's index give ``rebased``'s tree
   exactly (same tree hash).
B. the way a clone is really patched: a scratch checkout of the new base with autocrlf on, each file applied with
   the replay tool's EOL matching (spike_setup.py's calibrated procedure), every touched file compared with
   ``rebased``'s.
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

KIT = Path(sys.argv[1]).resolve()
SPIKE = Path("C:/gd/FFIX/Memoria-spike")
BASE, TIP, PORT = "rel-hotfix", "rebased", "rebase-port-v2026.11.09"
sys.path.insert(0, str(KIT / "tools"))
import memoria_stack_replay as R  # noqa: E402

assert Path(R.__file__).resolve().is_relative_to(KIT), R.__file__
BOM = b"\xef\xbb\xbf"


def git(*a, cwd=SPIKE, check=True, input=None, env=None, crlf=None):
    cmd = ["git"] + (["-c", f"core.autocrlf={crlf}"] if crlf else []) + list(a)
    r = subprocess.run(cmd, cwd=str(cwd), capture_output=True, input=input, env=env)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(a)}: {r.stderr.decode('utf-8', 'replace')[:600]}")
    return r


def regenerate() -> None:
    branch = git("rev-parse", "--abbrev-ref", "HEAD", cwd=KIT).stdout.decode().strip()
    if "landing" not in branch:
        sys.exit(f"REFUSED: {KIT} is on {branch!r}; regenerate only on a landing branch")
    commits = [l.split(" ", 1) for l in git("log", "--reverse", "--format=%H %s", f"{BASE}..{TIP}").stdout.decode().splitlines()]
    live = [n for n in R.stack() if n not in R.DEAD]
    subjects = [s for _, s in commits]
    if subjects[:-1] != live or subjects[-1] != PORT:
        extra = [n for n in live if n not in subjects]
        sys.exit(f"REFUSED: the re-cut stack is not this tree's live stack (patches here but not re-cut: {extra[:5]}). "
                 f"Re-run recut.py first.")
    nxt = max(int(re.match(r"s(\d+)", n).group(1)) for n in R.stack()) + 1
    port = f"s{nxt}-{PORT}.patch"
    retired, total = [], 0
    for sha, subj in commits:
        raw = git("diff", "--binary", "--full-index", f"{sha}^", sha, crlf="false").stdout
        dst = R.PATCHES / (port if subj == PORT else subj)
        if not raw:
            retired.append(dst.name)
            dst.unlink()
            continue
        dst.write_bytes(raw)
        total += len(raw)
    full = git("rev-parse", BASE).stdout.decode().strip()
    bc = R.PATCHES / "BASE_COMMIT"
    text = bc.read_text(encoding="utf-8")
    new, n = re.subn(r"(?m)^\s*[0-9a-f]{7,40}\s*$", full, text)
    assert n == 1, n
    bc.write_text(new, encoding="utf-8", newline="\n")
    print(f"regenerated {len(commits) - len(retired)} patch files ({total / 1e6:.1f} MB); port patch {port}; "
          f"retired (empty on the new base): {retired}; BASE_COMMIT {full[:12]}")


def verify() -> int:
    order = [n for n in R.stack() if n not in R.DEAD]
    want = git("rev-parse", f"{TIP}^{{tree}}").stdout.decode().strip()
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
        git("read-tree", BASE, env=env)
        for n in order:
            git("apply", "--cached", "--binary", "--whitespace=nowarn", "-", input=(R.PATCHES / n).read_bytes(), env=env, crlf="false")
        tree = git("write-tree", env=env).stdout.decode().strip()
    a_ok = tree == want
    print(f"A  {len(order)} files in the replay tool's order -> tree {tree[:12]}; rebased is {want[:12]}: {'EXACT' if a_ok else 'MISMATCH'}")

    wt = Path(tempfile.mkdtemp(prefix="dwix-land-")) / "wt"
    git("worktree", "add", "-q", "--detach", str(wt), BASE)
    try:
        files, bad = [], []
        for n in order:
            out = b""
            for p, s in R.sections((R.PATCHES / n).read_bytes()):
                if not p:
                    continue
                if p not in files:
                    files.append(p)
                tgt = wt / p
                crlf = (b"\r\n" in tgt.read_bytes()) if tgt.exists() else (b"\r\n" in s)
                out += R.normalise_eol(s, crlf)
            r = git("apply", "--binary", "--whitespace=nowarn", "-p1", "-", cwd=wt, check=False, input=out)
            if r.returncode != 0:
                bad.append((n, r.stderr.decode("utf-8", "replace").strip()[:200]))
        diff = []
        for f in files:
            tip = git("show", f"{TIP}:{f}", check=False, crlf="false")
            have = (wt / f).read_bytes() if (wt / f).exists() else None
            if tip.returncode != 0:                      # the stack deleted it (or never had it): must be gone here too
                if have is not None:
                    diff.append(f)
                continue
            x, y = (have or b"").replace(b"\r\n", b"\n"), tip.stdout.replace(b"\r\n", b"\n")
            if x.removeprefix(BOM) != y.removeprefix(BOM):
                diff.append(f)
    finally:
        git("worktree", "remove", "--force", str(wt), check=False)
    b_ok = not bad and not diff
    print(f"B  working-tree replay with EOL matching: {len(order) - len(bad)} of {len(order)} applied; "
          f"{len(files) - len(diff)} of {len(files)} touched files equal rebased's: {'OK' if b_ok else 'MISMATCH'}")
    for n, e in bad[:6]:
        print(f"     FAIL {n}: {e}")
    for f in diff[:8]:
        print(f"     DIFF {f}")
    return 0 if a_ok and b_ok else 2


if __name__ == "__main__":
    if "--verify-only" not in sys.argv:
        regenerate()
        import importlib
        importlib.reload(R)
    sys.exit(verify())
