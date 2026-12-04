"""Engine patch s172 with a co-op GUEST: two real games paired, the bench flags and the guest's main menu (s168).

    py tools/harness/duo.py studies/playable-characters/bench/benchcoop_duo.py --root-ini Hacks.AllCharactersAvailable=0

What a guest has to do with s172 (engine source, read before this was written):
  * The story mirror (NetSyncState.ApplyStory) copies the host's whole gEventGlobal onto the guest at each field load, all but
    the co-op cells 2032-2041. The bench flags live far below that (14000/14001 = byte 1750), so the guest's OWN s172 sync reads
    the HOST's flags: the guest's bench should follow the host's story.
  * The party mirror and the guest menu's section 12 carry the host's ACTIVE four only, never the bench. The guest's main menu
    seats a copy of those four and puts the guest's own state back at the close; its fingerprint (fp_before at the seat, fp_after
    at the restore) covers EVERY character's info.party. s172 must therefore never write the guest's bench between the two: a
    forced close on the host's warp must restore before the guest's field load runs s172.
  * Custom characters cross the wire as a u8 CharacterId and a u8 preset (PresetWireMax 255): Pell (26, preset 34) must seat.

The rows (room 30994 = the shop check's room, AWAY 30992 = the bench-flag room; both take Grumbol and Kestrel out of the
active four, so the host's party is Zidane and Pell, the bench Kestrel and whoever's flag is set):
  CB-D0      paired and mirroring on 30994; the guest's engine has the s168 guest menu.
  CB-BASE    both flags clear, the host warps to 30992, the guest follows: in each game Grumbol's last bench change is 'left'.
  CB-MIRROR  the host sets Grumbol's flag (14000) and warps back; the guest follows: the GUEST's own s172 logs 'character 40
             joined the bench (story flag 14000 set)' -- the guest's flag is the host's, through the story mirror.
  CB-SEAT    the guest's Menu press seats the host's party (Pell, a custom character with preset 34, among it): seated, no door
             refusal; a shot of the seated root -- READ it.
  CB-RESTORE the guest's own Cancel closes it: fp_after == fp_before, nothing seated.
  CB-LEAVE   the host clears the flag; the guest sits in Equip; the host warps to 30992: the forced close (closes.leave +1, fp
             equal, the guest lands) -- the 'leave' leg's own judge (coop_guest_menu_duo.judge_close).
  CB-ORDER   the guest's 'guest menu: restored at' line comes BEFORE its s172 'character 40 left the bench' line: the restore
             finished before s172 touched the guest's bench.
  CB-CLEAN   no guest-menu alarm line (a faulted restore or door, 'should never happen') and no engine exception in either game.
"""
from __future__ import annotations

import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCENARIOS = HERE.parents[1] / "test-harness" / "scenarios"
sys.path.insert(0, str(SCENARIOS))
import coop_guest_menu_duo as gmd                         # noqa: E402 - the s168 duo's readers, moves and judges (imported)

cb = gmd.cb
GUILD, HOME, AWAY = 30990, 30994, 30992
GRUMBOL_FLAG = 14000
TAG = "[ff9mapkit s172]"
CHANGE = re.compile(r"\[ff9mapkit s172\] (?P<where>[^:]+): character (?P<id>\d+) (?P<what>joined|left) the bench")
RESTORED = "[NetSync] guest menu: restored at"
ALARMS = ("[NetSync] guest menu: the restore at", "(should never happen)", "[NetSync] guest menu: the door faulted",
          "[NetSync] guest menu: a restore point faulted", "[NetSync] guest menu: the menu fingerprint")
SETTLE_S = 3.0


def _recruit(g) -> str:
    """After New Game: the Odd Jobs Guild recruits Pell, Grumbol and Kestrel; then the pairing room."""
    g.warp(GUILD)
    g.wait_control(timeout=60)
    g.wait_frames(45)
    g.warp(HOME)
    g.wait_control(timeout=60)
    return f"recruited at {GUILD}, on {HOME}"


PAIR = {"field": HOME, "host_setup": _recruit, "guest_setup": _recruit}


def _lines_since(g, mark) -> list[str]:
    """Every Memoria.log line ``g`` wrote since ``mark``, in order."""
    out = []
    for _name, (path, offset) in mark.items():
        if Path(path).name != "Memoria.log":
            continue
        with open(path, "rb") as f:
            f.seek(offset)
            out += f.read().decode("utf-8", errors="replace").splitlines()
    return out


def _changes(lines) -> list[tuple[str, int, str]]:
    return [(m["where"], int(m["id"]), m["what"]) for m in (CHANGE.search(ln) for ln in lines) if m]


def _last_for(changes, char_id: int):
    hits = [x for _w, i, x in changes if i == char_id]
    return hits[-1] if hits else None


def _follow(d, dest: int) -> bool:
    """The host warps to ``dest`` and waits for control; True when the guest landed there too."""
    d.host.warp(dest)
    landed = gmd.wait_field(d.guest, dest) is not None
    time.sleep(SETTLE_S)
    return landed


def _from_launch(g) -> dict:
    """A mark at the START of ``g``'s logs: each launch writes a fresh Memoria.log, and the pairing's own field reloads (before
    run_duo is called) are where the first s172 changes land -- a mark taken here would miss them (the first run's CB-BASE red)."""
    return {name: (path, 0) for name, (path, _off) in g.log_mark().items()}


def run_duo(d) -> None:
    host, guest = d.host, d.guest
    strict, d.strict = d.strict, False
    start = {"host": _from_launch(host), "guest": _from_launch(guest)}
    try:
        _run(d, host, guest, start)
    finally:
        d.strict = strict


def _run(d, host, guest, start) -> None:
    gs = gmd.poll(guest, lambda s: s.ui_state == "FieldHUD" and s.field_id == HOME
                  and cb.path(s, "netsync.session.mirroring") is True, 20.0, "the guest mirroring on the pairing room") or guest.state
    new = gmd.stage_new(gs)
    d.check(gs.field_id == HOME and new, "CB-D0: paired and mirroring on the room; the guest's engine has the s168 guest menu",
            f"guest field {gs.field_id}, ui {gs.ui_state}, guest menu {'s168' if new else 'absent'}", cid="CB-D0")
    fade = cb.ini_value(guest, "Interface", "FadeDuration")
    gmd.LAUNCH_FADE["ms"] = int(fade) if fade is not None and str(fade).strip().isdigit() else None

    # CB-BASE: both flags clear, one field load each: Grumbol (benched by 30994's [party] remove) leaves both benches
    landed = _follow(d, AWAY)
    hc, gc = (_changes(_lines_since(g, start[r])) for r, g in (("host", host), ("guest", guest)))
    d.check(landed and _last_for(hc, 40) == "left" and _last_for(gc, 40) == "left",
            "CB-BASE: flags clear, a field load each -- Grumbol off the bench in both games",
            f"guest landed {landed}; host changes {hc}; guest changes {gc}", cid="CB-BASE")

    # CB-MIRROR: the HOST sets the flag; the guest's own s172 reads it through the story mirror
    host.flag(GRUMBOL_FLAG, True)
    host.wait_frames(10)
    mark = {"host": host.log_mark(), "guest": guest.log_mark()}
    landed = _follow(d, HOME)
    hc = _changes(_lines_since(host, mark["host"]))
    gc = _changes(_lines_since(guest, mark["guest"]))
    d.note(f"after the host's flag: host {hc}, guest {gc}")
    d.check(landed and any(i == 40 and x == "joined" for _w, i, x in gc),
            "CB-MIRROR: the host sets Grumbol's flag -- the GUEST's own s172 puts him on the guest's bench (the mirrored flag)",
            f"guest landed {landed}; guest changes {gc}; host changes {hc}", cid="CB-MIRROR")

    # CB-SEAT / CB-RESTORE: the guest's menu over the host's party (Pell, custom, preset 34)
    out, pre, s = gmd.open_seated(guest)
    seated = out == "seated"
    shot = gmd.shot_note(d, guest, "s172-coop-seated-root") if seated else None
    d.check(seated and gmd._n(s, "seated", default=False) is True,
            "CB-SEAT: the guest's Menu press seats the host's party, a custom character among it",
            f"press {out}, ui {s.get('ui')!r}, why {gmd._n(s, 'why', default=None)!r}, seat {gmd._n(s, 'seat', default=None)!r}; "
            f"shot {shot}", cid="CB-SEAT")
    if seated:
        after = gmd.close_out(guest)
        fp = gmd._n(after, "fp", default={}) or {}
        d.check(bool(fp.get("equal")) and not gmd._n(after, "seated", default=True),
                "CB-RESTORE: the guest's own Cancel restores its state -- fp_after == fp_before",
                f"fp {fp}, seated {gmd._n(after, 'seated', default=None)!r}, ui {after.get('ui')!r}", cid="CB-RESTORE")
        gmd.wait_field(guest, HOME)
    else:
        d.check(False, "CB-RESTORE: the guest's own Cancel restores its state -- fp_after == fp_before", "not reached: no seat",
                cid="CB-RESTORE")

    # CB-LEAVE / CB-ORDER: the flag cleared on the host, the guest seated in Equip, the host's warp forces the close; the guest's
    # field load then runs s172, which takes Grumbol off the guest's bench -- after the restore, never inside the seat
    host.flag(GRUMBOL_FLAG, False)
    host.wait_frames(10)
    ok, base, why = gmd._seat_at(guest, "Equip")
    if not ok:
        d.check(False, "CB-LEAVE: the host's warp closes the guest's seated Equip -- fp equal, the guest lands",
                f"not reached: {why}", cid="CB-LEAVE")
        d.check(False, "CB-ORDER: the restore comes before s172's change on the guest", "not reached", cid="CB-ORDER")
    else:
        gmark = guest.log_mark()
        t0 = time.time()
        host.send(f"warp {AWAY} -1 -1", wait=False)
        wch = gmd.close_watch(guest, base, "leave", gmd.FOLLOW_S)
        shot = None
        while time.time() < t0 + gmd.SHOT_S:
            if gmd._d(base, gmd.snap(guest.state), "closes", "leave") >= 1 and shot is None:
                shot = gmd.shot_note(d, guest, "s172-coop-leave-close")
            time.sleep(0.1)
        landed = gmd.wait_field(guest, AWAY) is not None
        gmd.wait_field(host, AWAY)
        s = gmd.wait_settled(guest)
        words = wch.stop()
        time.sleep(SETTLE_S)
        okc, whyc = gmd.judge_close("leave", base, s, words=words, want_from=base.get("ui"), landed=landed)
        d.check(okc, "CB-LEAVE: the host's warp closes the guest's seated Equip -- fp equal, the guest lands", f"{whyc}; shot {shot}",
                cid="CB-LEAVE")
        lines = _lines_since(guest, gmark)
        r_at = [k for k, ln in enumerate(lines) if RESTORED in ln]
        c_at = [k for k, ln in enumerate(lines) if (m := CHANGE.search(ln)) and int(m["id"]) == 40 and m["what"] == "left"]
        d.check(bool(r_at) and bool(c_at) and r_at[0] < c_at[0],
                "CB-ORDER: the guest's restore comes before its s172 change -- s172 never wrote the guest's bench while seated",
                f"restored at line {r_at[:2]}, s172 'left' at line {c_at[:2]}: "
                + " | ".join(ln.split('| ', 1)[-1] for ln in lines if RESTORED in ln or TAG in ln)[:900], cid="CB-ORDER")

    # CB-CLEAN
    alarms = [ln for ln in _lines_since(guest, start["guest"]) if any(a in ln for a in ALARMS)]
    ex = [(r, e) for r, g in (("host", host), ("guest", guest)) for e in g.exceptions_since(start[r])]
    d.check(not alarms and not ex, "CB-CLEAN: no guest-menu alarm line and no engine exception in either game",
            f"alarms {alarms[:3]}; exceptions " + "; ".join(f"{r}: {e.type}: {e.message}" for r, e in ex)[:1200], cid="CB-CLEAN")
