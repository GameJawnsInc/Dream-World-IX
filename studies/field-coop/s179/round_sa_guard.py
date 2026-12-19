"""s179 ROUND SA -- the runners' Python half (studies/field-coop/s179/round_sa_lib.sh): s168's guard (studies/field-coop/s168/
round_gm_guard.py: the window, the ports, the ini read, the proof block) IMPORTED, plus THE s179 STAGE: the live DLL's stage read off its
own string heap, the s179 / s168 sources, and the proof diff against s178's block. Pinned offline by
ff9mapkit/tests/test_coop_guest_menu_sa_runners.py. Nothing here launches, deploys, writes an ini or listens.

    py round_sa_guard.py dllstage <Assembly-CSharp.dll>              '<stage> <sha16>': 179 / 168 / 167 by the string heap, or 'unreadable'
    py round_sa_guard.py sources                                     the s179 tallies and the s168 source; 1 = FF9_S168_CLONE names an s179
                                                                     source (the shared clone carries s179 now: never the s168 source)
    py round_sa_guard.py proofdiff <reference> <got> <old|new>       the block against s178's: only the guest menu line may move
    (window / ports / ini / proofs: round_gm_guard.py's own, unchanged)
"""
from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
WT = HERE.parents[2]
sys.path.insert(0, str(WT / "studies" / "field-coop" / "s168"))
import round_gm_guard as G                                  # noqa: E402 - s168's guard: window, ports, ini, proofs, the block reader

#: THE STAGE OFF THE DLL (read-only): a literal each stage's C# carries, as the managed string heap stores it (UTF-16LE). s168: the guest
#: menu proof line's head (NetSyncGuestMenu.cs); s179: the support-ability log head ("[NetSync] guest menu: support abilities for ", the
#: s179 clone's NetSyncGuestMenu.cs -- absent from every s168-s178 build)
MARK_S168 = "[NetSync] guest menu selftest: OK ("
MARK_S179 = "[NetSync] guest menu: support abilities for "
S179_TAG = "[ff9mapkit netsync s179]"
#: the heads s179 must leave IDENTICAL to s178's: s168's MUST_EQUAL plus the world walk and seat bracket lines (GM1-PROOF: unchanged)
MUST_EQUAL = G.MUST_EQUAL + (G.HEAD_WORLD_WALK, G.HEAD_SEAT_BRACKET)


def dll_stage(data: bytes) -> int:
    """(PURE) 179 / 168 / 167 by the markers in a DLL's bytes."""
    if MARK_S179.encode("utf-16-le") in data:
        return 179
    if MARK_S168.encode("utf-16-le") in data:
        return 168
    return 167


def movers(kind: str, gm=None) -> dict:
    """(PURE) old: none (s178's block IS the reference); new: the guest menu line alone, at the s179 source's (rows, mutants)."""
    if kind == "old":
        return {}
    if kind != "new":
        raise ValueError(f"no proof kind {kind!r} (old, new)")
    return {G.HEAD_GUEST_MENU: f"OK ({gm[0]} rows, {gm[1]} mutants caught)"}


def proof_diff(ref, got: dict, moving: dict) -> tuple:
    """(PURE) round_gm_guard.proof_diff with s179's MUST_EQUAL (the world walk and seat bracket lines must equal s178's)."""
    saved = G.MUST_EQUAL
    G.MUST_EQUAL = MUST_EQUAL
    try:
        ok, lines = G.proof_diff(ref, got, moving)
    finally:
        G.MUST_EQUAL = saved
    return ok, [ln.replace("s167", "s178").replace("the s168 source's", "the s179 source's") for ln in lines]


def s179_wants() -> tuple:
    sys.path.insert(0, str(WT / "tools"))
    from harness import fakegame as FG
    return tuple(FG.guest_menu_proof_tallies_s179())


def s168_clone_is_s179(env=None) -> str | None:
    """FF9_S168_CLONE naming a NetSyncGuestMenu.cs that carries the s179 tag (the shared clone holds s179 now) -- the path, or None."""
    env = os.environ if env is None else env
    raw = str(env.get("FF9_S168_CLONE", "") or "").strip()
    if not raw:
        return None
    hits = sorted(Path(raw).rglob("NetSyncGuestMenu.cs"))
    if hits and S179_TAG in hits[0].read_text(encoding="utf-8-sig", errors="replace"):
        return str(hits[0])
    return None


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
        print(f"   the s179 source's guest menu tallies (FF9_S179_CLONE={os.environ.get('FF9_S179_CLONE') or 'unset'}): {s179_wants()}")
        print(f"   the s168 source: FF9_S168_CLONE={os.environ.get('FF9_S168_CLONE') or 'unset (the s168 patch post-image)'}")
        moved = s168_clone_is_s179()
        if moved:
            print(f"FF9_S168_CLONE names an s179 source ({moved}): every s168 judge would read s179's -- name an s168 source")
            return 1
        return 0
    if cmd == "proofdiff":
        ref, got, kind = G.read_block(args[0]), G.read_block(args[1]) or {}, args[2]
        ok, lines = proof_diff(ref, got, movers(kind, s179_wants() if kind == "new" else None))
        for ln in lines:
            print("     " + ln)
        print(f"   proof block {Path(args[1]).name} ({kind}): " + ("OK -- only the guest menu line moved" if ok else "RED"))
        return 0 if ok else 1
    if cmd in ("window", "ports", "ini", "proofs"):
        return G.main(argv)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
