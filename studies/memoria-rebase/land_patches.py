"""Regenerate memoria-patches/ from the re-cut stack, and prove the files rebuild it.   py land_patches.py <kit-root> [--verify-only]

RUN THIS ONLY ON THE LANDING BRANCH. It rewrites every live patch in <kit-root>/memoria-patches to its re-cut form
(the matching commit of ``rel-hotfix..rebased`` in the spike clone), deletes a patch the new base made empty, adds the
port commit as the next numbered patch, and moves BASE_COMMIT. Until the shared clone and the install move too, a
kit tree carrying this output cannot build the engine the other sessions run: it must not reach master early.

Then it verifies, twice, that the FILES are the stack:

A. content: the files, in the replay tool's own order, each section brought to its blob's line endings, applied to
   the new base's index give ``rebased``'s tree exactly (same tree hash).
B. the forward gate: a Windows checkout of the new base (autocrlf on), each file applied AS STORED with plain
   ``git apply --binary``, every touched file byte-equal to ``rebased``'s checkout.

The files are written in the folder's HOUSE FORM by the replay tool's own emitter (content lines carry the checkout's
CRLF; see .gitattributes), not as raw blob diffs.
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


def worktree_bytes(rev, f):
    """``f`` at ``rev`` as a Windows checkout holds it (autocrlf on, the clone's attributes): what the patch describes."""
    r = git("cat-file", "--filters", f"--path={f}", f"{rev}:{f}", check=False, crlf="true")
    return r.stdout if r.returncode == 0 else None


def house_patch(sha, scratch, prior=()) -> bytes:
    """One commit as a patch in THE HOUSE FORM: the replay tool's own emitter (git diff of the two working-tree
    copies, canonical a/ b/ headers), so content lines carry the checkout's CRLF and the pre-marker rule holds."""
    out = b""
    names = git("diff", "--no-renames", "--name-status", f"{sha}^", sha).stdout.decode().splitlines()
    rank = {f: i for i, f in enumerate(prior)}             # keep the patch's ORIGINAL file order (tests read it)
    names.sort(key=lambda line: rank.get(line.split(chr(9), 1)[1], len(rank)))
    for line in names:
        status, f = line.split("\t", 1)
        if status == "D":
            sys.exit(f"REFUSED: {sha[:10]} deletes {f}; the house emitter has no deletion form")
        old, new = worktree_bytes(f"{sha}^", f), worktree_bytes(sha, f)
        created = old is None
        if f in R.WHOLE_FILES and not created:
            sec = R.whole_section(f, old, new)
        else:
            sec = R.emit_section(scratch, scratch / "lhs", scratch / "rhs", f, old or b"", new, created)
        out += sec
    return out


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
    scratch = Path(tempfile.mkdtemp(prefix="dwix-emit-"))
    for sha, subj in commits:
        dst = R.PATCHES / (port if subj == PORT else subj)
        prior = [f for f, _ in R.sections(dst.read_bytes()) if f] if dst.is_file() else []
        raw = house_patch(sha, scratch, prior)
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
    # A. content: every section brought to its blob's own line endings, applied to the base INDEX -> rebased's tree.
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
        git("read-tree", BASE, env=env)
        for n in order:
            out = b""
            for f, sec in R.sections((R.PATCHES / n).read_bytes()):
                if not f:
                    continue
                blob = git("cat-file", "blob", f":{f}", check=False, env=env, crlf="false")
                crlf = (b"\r\n" in blob.stdout) if blob.returncode == 0 else False
                out += R.normalise_eol(sec, crlf)
            git("apply", "--cached", "--binary", "--whitespace=nowarn", "-", input=out, env=env, crlf="false")
        tree = git("write-tree", env=env).stdout.decode().strip()
    a_ok = tree == want
    print(f"A  {len(order)} files in the replay tool's order -> tree {tree[:12]}; rebased is {want[:12]}: {'EXACT' if a_ok else 'MISMATCH'}")

    # B. the forward gate: a Windows checkout of the base, each file applied AS STORED with plain git apply.
    wt = Path(tempfile.mkdtemp(prefix="dwix-land-")) / "wt"
    git("worktree", "add", "-q", "--detach", str(wt), BASE)
    try:
        files, bad = [], []
        for n in order:
            raw = (R.PATCHES / n).read_bytes()
            files += [f for f, _ in R.sections(raw) if f and f not in files]
            r = git("apply", "--binary", "--whitespace=nowarn", "-p1", "-", cwd=wt, check=False, input=raw)
            if r.returncode != 0:
                bad.append((n, r.stderr.decode("utf-8", "replace").strip()[:200]))
        diff = [f for f in files if ((wt / f).read_bytes() if (wt / f).exists() else None) != worktree_bytes(TIP, f)]
    finally:
        git("worktree", "remove", "--force", str(wt), check=False)
    b_ok = not bad and not diff
    print(f"B  plain git apply on a Windows checkout of the base: {len(order) - len(bad)} of {len(order)} applied; "
          f"{len(files) - len(diff)} of {len(files)} touched files BYTE-equal to rebased's checkout: {'OK' if b_ok else 'MISMATCH'}")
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
