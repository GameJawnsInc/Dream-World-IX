"""s180 ROUND EQ -- the runners' Python half (studies/field-coop/s180/round_eq_lib.sh): s179's guard (studies/field-coop/s179/
round_sa_guard.py, itself s168's round_gm_guard.py: the window, the ports, the ini read, the proof block) IMPORTED, plus THE s180 STAGE: the
live DLL's stage read off its own string heap, the s180 / s179 / s168 sources (S180-DESIGN 10.3), the proof diff against s179's block, and
K2's lock-1 ini wrapper. Pinned offline by ff9mapkit/tests/test_coop_guest_menu_eq_runners.py. Nothing here launches by itself, deploys or
listens; `lockini` edits the install's Memoria.ini ONLY around the command it is given (backed up first, restored byte-exact).

    py round_eq_guard.py dllstage <Assembly-CSharp.dll>              '<stage> <sha16>': 180 / 179 / 168 / 167 by the string heap, or 'unreadable'
    py round_eq_guard.py sources                                     the s180 tallies and the s179 / s168 sources; 1 = FF9_S179_CLONE names an
                                                                     s180 source, or FF9_S168_CLONE an s179 / s180 one (10.3: the shared clone
                                                                     carries s180 now -- never default either)
    py round_eq_guard.py proofdiff <reference> <got> <old|new>       the block against s179's: only the guest menu line may move
    py round_eq_guard.py lockini <game root | -> -- <command...>     K2: [Battle] LockEquippedAbilities = 1 written BEFORE the command, the
                                                                     original bytes put back after it whatever happens
    (window / ports / ini / proofs: round_gm_guard.py's own, unchanged)
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
WT = HERE.parents[2]
sys.path.insert(0, str(WT / "studies" / "field-coop" / "s179"))
import round_sa_guard as SG                                 # noqa: E402 - s179's guard (and through it s168's)

G = SG.G

#: THE STAGE OFF THE DLL (read-only), as the managed string heap stores it (UTF-16LE). s180: the host's kind-2 decision line's head
#: ("[NetSync] guest menu: applied equipment for ", the s180 clone's NetSyncGuestMenu.cs HostEqDecide -- absent from every s179 build)
MARK_S180 = "[NetSync] guest menu: applied equipment for "
MARK_S179, MARK_S168 = SG.MARK_S179, SG.MARK_S168
S180_TAG = "[ff9mapkit netsync s180]"
S179_TAG = SG.S179_TAG
#: the heads s180 must leave IDENTICAL to s179's: s179's own MUST_EQUAL (s168's plus the world walk and seat bracket lines: GM2-PROOF)
MUST_EQUAL = SG.MUST_EQUAL
LOCK_SECTION, LOCK_KEY = "Battle", "LockEquippedAbilities"
DEFAULT_GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX")


def game_root(arg: str, env=None) -> Path:
    """`lockini`'s root: '-' = $FF9_GAME, else the Steam install (the runner never word-splits a path with spaces)."""
    env = os.environ if env is None else env
    if arg != "-":
        return Path(arg)
    raw = str(env.get("FF9_GAME") or "").strip()
    return Path(raw) if raw else DEFAULT_GAME


def dll_stage(data: bytes) -> int:
    """(PURE) 180 / 179 / 168 / 167 by the markers in a DLL's bytes."""
    if MARK_S180.encode("utf-16-le") in data:
        return 180
    return SG.dll_stage(data)


def movers(kind: str, gm=None) -> dict:
    """(PURE) old: none (s179's block IS the reference); new: the guest menu line alone, at the s180 source's (rows, mutants)."""
    if kind == "old":
        return {}
    if kind != "new":
        raise ValueError(f"no proof kind {kind!r} (old, new)")
    return {G.HEAD_GUEST_MENU: f"OK ({gm[0]} rows, {gm[1]} mutants caught)"}


def proof_diff(ref, got: dict, moving: dict) -> tuple:
    """(PURE) s179's proof_diff (the world walk and seat bracket lines must equal s179's), worded for s180."""
    ok, lines = SG.proof_diff(ref, got, moving)
    return ok, [ln.replace("s178", "s179").replace("the s179 source's", "the s180 source's") for ln in lines]


def s180_wants() -> tuple:
    sys.path.insert(0, str(WT / "tools"))
    from harness import fakegame as FG
    return tuple(FG.guest_menu_proof_tallies_s180())


def _tagged(raw: str, tags) -> str | None:
    hits = sorted(Path(raw).rglob("NetSyncGuestMenu.cs")) if raw else []
    if not hits:
        return None
    text = hits[0].read_text(encoding="utf-8-sig", errors="replace")
    return str(hits[0]) if any(t in text for t in tags) else None


def bad_sources(env=None) -> list:
    """(10.3) [why] for every stage source that names a LATER stage's source: FF9_S179_CLONE carrying the s180 tag, FF9_S168_CLONE carrying
    the s179 or s180 tag. Empty = clean (an unset variable is clean: the s179 / s168 judges fall back to their patch post-images)."""
    env = os.environ if env is None else env
    out = []
    raw179 = str(env.get("FF9_S179_CLONE", "") or "").strip()
    hit = _tagged(raw179, (S180_TAG,))
    if hit:
        out.append(f"FF9_S179_CLONE names an s180 source ({hit}): every s179 judge would derive s180's tallies -- name an s179 source")
    raw168 = str(env.get("FF9_S168_CLONE", "") or "").strip()
    hit = _tagged(raw168, (S179_TAG, S180_TAG))
    if hit:
        out.append(f"FF9_S168_CLONE names an s179 / s180 source ({hit}): every s168 judge would read a later stage's -- name an s168 source")
    return out


def lock_edit(text: str, value: int = 1) -> tuple:
    """(PURE) ``text`` with [Battle] LockEquippedAbilities = ``value`` (every occurrence; appended when absent) -> (new text, notes), and the
    engine's view of the key read back."""
    sys.path.insert(0, str(WT / "studies" / "test-harness" / "scenarios"))
    import _coop_peer_bench as pb
    new, notes = pb.ini_edit(text, {LOCK_KEY: value}, LOCK_SECTION)
    return new, notes, pb.ini_read(new).get((LOCK_SECTION, LOCK_KEY))


def lockini(game: Path, cmd: list, *, backup_root: Path | None = None) -> int:
    """K2's wrapper: back the install's Memoria.ini up (the MAIN repo's backups/), write the lock, run ``cmd``, put the original bytes back
    (and its mtime) whatever happens. 98 = the restore failed (the backup's path printed)."""
    sys.path.insert(0, str(WT / "studies" / "test-harness" / "scenarios"))
    import _coop_peer_bench as pb
    ini = Path(game) / "Memoria.ini"
    original = ini.read_bytes()
    st = ini.stat()
    root = Path(backup_root) if backup_root else pb.backup_dir()
    root.mkdir(parents=True, exist_ok=True)
    bak = root / f"Memoria.ini.pre-s180-k2-lock.{time.strftime('%Y%m%d-%H%M%S')}"
    bak.write_bytes(original)
    if bak.read_bytes() != original:
        print(f"[lockini] the backup {bak} does not read back byte-exact: nothing edited", flush=True)
        return 97
    bom = b"\xef\xbb\xbf" if original.startswith(b"\xef\xbb\xbf") else b""
    new, notes, view = lock_edit(original[len(bom):].decode("utf-8", "surrogateescape"))
    if view != "1":
        print(f"[lockini] the edit would read back {view!r}, not 1: nothing edited", flush=True)
        return 97
    rc = 99
    try:
        pb._write_atomic(ini, bom + new.encode("utf-8", "surrogateescape"))
        print(f"[lockini] {ini} [{LOCK_SECTION}] {LOCK_KEY} = 1 ({'; '.join(notes) or 'already so'}); backup {bak}", flush=True)
        rc = subprocess.call(cmd, cwd=str(WT), env=os.environ.copy())
    finally:
        try:
            pb._write_atomic(ini, original)
            os.utime(ini, ns=(st.st_atime_ns, st.st_mtime_ns))
            ok = ini.read_bytes() == original
        except OSError as err:
            ok = False
            print(f"[lockini] restore raised {err!r}", flush=True)
        print(f"[lockini] restore {'OK' if ok else 'FAILED -- copy back by hand: ' + str(bak)}", flush=True)
        if not ok:
            rc = rc or 98
    return rc


def main(argv) -> int:
    if not argv:
        print(__doc__)
        return 2
    cmd, args = argv[0], argv[1:]
    if cmd == "dllstage":
        p = Path(args[0])
        try:
            data = p.read_bytes()
        except OSError:
            print("unreadable")
            return 1
        print(f"{dll_stage(data)} {hashlib.sha256(data).hexdigest()[:16]}")
        return 0
    if cmd == "sources":
        print(f"   the s180 source's guest menu tallies (FF9_S180_CLONE={os.environ.get('FF9_S180_CLONE') or 'unset'}): {s180_wants()}")
        print(f"   the s179 source: FF9_S179_CLONE={os.environ.get('FF9_S179_CLONE') or 'unset (the s179 patch post-image)'}")
        print(f"   the s168 source: FF9_S168_CLONE={os.environ.get('FF9_S168_CLONE') or 'unset (the s168 patch post-image)'}")
        bad = bad_sources()
        for b in bad:
            print(b)
        return 1 if bad else 0
    if cmd == "proofdiff":
        ref, got, kind = G.read_block(args[0]), G.read_block(args[1]) or {}, args[2]
        ok, lines = proof_diff(ref, got, movers(kind, s180_wants() if kind == "new" else None))
        for ln in lines:
            print("     " + ln)
        print(f"   proof block {Path(args[1]).name} ({kind}): " + ("OK -- only the guest menu line moved" if ok else "RED"))
        return 0 if ok else 1
    if cmd == "lockini":
        if len(args) < 3 or args[1] != "--":
            print("usage: round_eq_guard.py lockini <game root> -- <command...>")
            return 2
        return lockini(game_root(args[0]), args[2:])
    if cmd in ("window", "ports", "ini", "proofs"):
        return G.main(argv)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
