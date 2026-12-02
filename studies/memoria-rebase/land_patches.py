"""Regenerate memoria-patches/ from the re-cut stack, and prove the files rebuild it.   py land_patches.py <kit-root> [--verify-only]

RUN THIS ONLY ON THE LANDING BRANCH, from a patch folder that still holds the OLD-base stack. It brings every live
patch in <kit-root>/memoria-patches to the new base (the matching commit of ``rel-hotfix..rebased`` in the spike
clone), deletes a patch the new base made empty, adds the port commit as the next numbered patch, and moves
BASE_COMMIT. Until the shared clone and the install move too, a kit tree carrying this output cannot build the engine
the other sessions run: it must not reach master early.

A PATCH THAT DID NOT NEED TO CHANGE DOES NOT CHANGE. Tests and docs quote these files hunk by hunk, so:

* a whole patch is KEPT byte for byte when, applied as stored to a Windows checkout of the state before it, it gives
  exactly the re-cut commit;
* otherwise each of its file sections is kept the same way where it still says the truth, and only the sections that
  do not are rewritten, by the replay tool's own emitter (the folder's HOUSE FORM: content lines carry the
  checkout's CRLF; see .gitattributes), in the patch's original file order.

Then it verifies, twice, that the FILES are the stack:

A. content: the files, in the replay tool's own order, each section brought to its blob's line endings, applied to
   the new base's index give ``rebased``'s tree exactly (same tree hash).
B. the forward gate: a Windows checkout of the new base (autocrlf on), each file applied AS STORED with plain
   ``git apply --binary``, every touched file byte-equal to ``rebased``'s checkout.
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
TAB = chr(9)
CRLF = bytes([13, 10])
APPLY = ("apply", "--binary", "--whitespace=nowarn", "-p1", "-")


def git(*a, cwd=SPIKE, check=True, input=None, env=None, crlf=None):
    cmd = ["git"] + (["-c", f"core.autocrlf={crlf}"] if crlf else []) + list(a)
    r = subprocess.run(cmd, cwd=str(cwd), capture_output=True, input=input, env=env)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(a)}: {r.stderr.decode('utf-8', 'replace')[:600]}")
    return r


def worktree_bytes(rev, f):
    """``f`` at ``rev`` as a Windows checkout holds it (autocrlf on, the clone's attributes): what a patch describes."""
    r = git("cat-file", "--filters", f"--path={f}", f"{rev}:{f}", check=False, crlf="true")
    return r.stdout if r.returncode == 0 else None


def changed(sha) -> dict:
    """{path: status} for one commit of the re-cut stack."""
    out = {}
    for line in git("diff", "--no-renames", "--name-status", f"{sha}^", sha).stdout.decode().splitlines():
        status, f = line.split(TAB, 1)
        if status == "D":
            sys.exit(f"REFUSED: {sha[:10]} deletes {f}; the house emitter has no deletion form")
        out[f] = status
    return out


def emit(sha, f, scratch) -> bytes:
    """One file of one commit as a section in the house form (the replay tool's own emitter)."""
    old, new = worktree_bytes(f"{sha}^", f), worktree_bytes(sha, f)
    if f in R.WHOLE_FILES and old is not None:
        return R.whole_section(f, old, new)
    return R.emit_section(scratch, scratch / "lhs", scratch / "rhs", f, old or b"", new, old is None)


def reset_to_parent(wt, sha) -> None:
    git("checkout", "-q", "-f", "--detach", f"{sha}^", cwd=wt)
    git("clean", "-q", "-fd", cwd=wt)


def still_true(wt, sha, raw) -> bool:
    """Does the stored patch, applied as it is to a checkout of ``sha``'s parent, produce ``sha``?"""
    reset_to_parent(wt, sha)
    if git(*APPLY, cwd=wt, check=False, input=raw).returncode != 0:
        return False
    git("reset", "-q", sha, cwd=wt)                          # HEAD and index to the commit; the files stay as applied
    return git("status", "--porcelain", "--untracked-files=all", cwd=wt).stdout.strip() == b""


def rebuilt(wt, sha, old, scratch):
    """The patch for ``sha``: each ORIGINAL section kept where it still gives the commit's file, the rest emitted.
    Returns (bytes, sections kept, sections emitted)."""
    names = changed(sha)
    reset_to_parent(wt, sha)
    out, kept, made, done = b"", 0, 0, set()
    # Some older patches are BARE: their sections start at "--- a/..." with no "diff --git" line, and the replay
    # tool's splitter falls back to that only when a file has no "diff --git" at all. One emitted section in the git
    # style would make it split on those alone and fold every kept bare section into its neighbour (s65 lost three
    # files that way, and only the exact-tree check noticed). So an emitted section takes the patch's own style.
    bare = bool(old) and not R.SECTION_RE.search(old)

    def emit_like(f):
        sec = emit(sha, f, scratch)
        if bare and sec:
            cut = 0 if sec.startswith(b"--- ") else sec.index(b"\n--- ") + 1
            sec = sec[cut:]
        return sec
    for f, sec in R.sections(old):
        if not f or f not in names:                          # preamble, or a file the re-cut commit no longer changes
            continue
        done.add(f)
        ok = git(*APPLY, cwd=wt, check=False, input=sec).returncode == 0
        have = (wt / f).read_bytes() if (wt / f).exists() else None
        if ok and have == worktree_bytes(sha, f):
            out, kept = out + sec, kept + 1
        else:
            out, made = out + emit_like(f), made + 1
    for f in names:
        if f not in done:
            out, made = out + emit_like(f), made + 1
    return out, kept, made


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
                 f"Start from the old-base folder, and re-run recut.py first if the stack gained a patch.")
    nxt = max(int(re.match(r"s(\d+)", n).group(1)) for n in R.stack()) + 1
    port = f"s{nxt}-{PORT}.patch"
    retired, whole, partial = [], [], []
    scratch = Path(tempfile.mkdtemp(prefix="dwix-emit-"))
    wt = scratch / "wt"
    git("worktree", "add", "-q", "--detach", str(wt), BASE)
    try:
        for sha, subj in commits:
            dst = R.PATCHES / (port if subj == PORT else subj)
            old = dst.read_bytes() if dst.is_file() else b""
            if old and still_true(wt, sha, old):
                whole.append(dst.name)
                continue
            raw, kept, made = rebuilt(wt, sha, old, scratch)
            if not raw:
                retired.append(dst.name)
                dst.unlink()
                continue
            dst.write_bytes(raw)
            partial.append(f"{dst.name.split('-', 1)[0]}({made}/{kept + made})")
    finally:
        git("worktree", "remove", "--force", str(wt), check=False)
    full = git("rev-parse", BASE).stdout.decode().strip()
    bc = R.PATCHES / "BASE_COMMIT"
    new, n = re.subn(r"(?m)^\s*[0-9a-f]{7,40}\s*$", full, bc.read_text(encoding="utf-8"))
    assert n == 1, n
    bc.write_text(new, encoding="utf-8", newline="\n")
    print(f"{len(whole)} patches kept byte for byte; {len(partial)} touched; port patch {port}; "
          f"retired (empty on the new base): {retired}; BASE_COMMIT {full[:12]}")
    print("touched, as name(sections rewritten/sections):", " ".join(partial))


def verify() -> int:
    order = [n for n in R.stack() if n not in R.DEAD]
    want = git("rev-parse", f"{TIP}^{{tree}}").stdout.decode().strip()
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
        git("read-tree", BASE, env=env)
        for n in order:
            out = b""
            for f, sec in R.sections((R.PATCHES / n).read_bytes()):
                if not f:
                    continue
                blob = git("cat-file", "blob", f":{f}", check=False, env=env, crlf="false")
                out += R.normalise_eol(sec, (CRLF in blob.stdout) if blob.returncode == 0 else False)
            git("apply", "--cached", "--binary", "--whitespace=nowarn", "-", input=out, env=env, crlf="false")
        tree = git("write-tree", env=env).stdout.decode().strip()
    a_ok = tree == want
    print(f"A  {len(order)} files in the replay tool's order -> tree {tree[:12]}; rebased is {want[:12]}: {'EXACT' if a_ok else 'MISMATCH'}")

    wt = Path(tempfile.mkdtemp(prefix="dwix-land-")) / "wt"
    git("worktree", "add", "-q", "--detach", str(wt), BASE)
    try:
        files, bad = [], []
        for n in order:
            raw = (R.PATCHES / n).read_bytes()
            files += [f for f, _ in R.sections(raw) if f and f not in files]
            r = git(*APPLY, cwd=wt, check=False, input=raw)
            if r.returncode != 0:
                bad.append((n, r.stderr.decode("utf-8", "replace").strip()[:200]))
        diff = [f for f in files if ((wt / f).read_bytes() if (wt / f).exists() else None) != worktree_bytes(TIP, f)]
    finally:
        git("worktree", "remove", "--force", str(wt), check=False)
    # C. the splitter sees every file: B only compares the files the patches NAME, so a section the replay tool's
    # splitter cannot see would be applied by nobody and missed by B.
    stack_files = set(git("diff", "--no-renames", "--name-only", BASE, TIP).stdout.decode().split())
    unseen = sorted(stack_files - set(files))
    b_ok = not bad and not diff and not unseen
    print(f"B  plain git apply on a Windows checkout of the base: {len(order) - len(bad)} of {len(order)} applied; "
          f"{len(files) - len(diff)} of {len(files)} touched files BYTE-equal to rebased's checkout: {'OK' if b_ok else 'MISMATCH'}")
    print(f"C  the patches name {len(set(files) & stack_files)} of the {len(stack_files)} files the stack changes"
          + (f"; UNSEEN {unseen}" if unseen else ""))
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
