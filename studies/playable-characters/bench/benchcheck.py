"""Does a custom character stay on the bench through a stock story reset? The in-game test for engine patch s171.

    py studies/playable-characters/bench/benchcheck_run.py on     # the s171 engine
    py studies/playable-characters/bench/benchcheck_run.py off    # the control: restore the pre-s171 DLL set first

Run it through benchcheck_run.py, not tools/play.py: an install with [Hacks] AllCharactersAvailable = 1 lists every
character in the Party menu whatever its bench flag, so the menu half proves nothing there. The runner uses an
instance root with the hack off; under play.py only the log checks (3a, 5) mean anything.

Needs bench 30990 (the Odd Jobs Guild: recruits Pell 26, Grumbol 40, Kestrel 63) and bench 30991 (this room: takes
Kestrel out of the active four and opens the Party menu from its save moogle). `on` runs on the s171 engine, `off`
on the engine just before it (the negative control: restore the pre-s171 DLL set first).

  1  New Game -> 30990: the three join (Zidane, Pell, Grumbol, Kestrel).
  2  30991: Kestrel leaves the active four; the Party menu shows him on the bench (shot 1-before-reset).
  3  Stock field 359 (Dali) runs SetPartyReserve(15) at load -- Zidane, Vivi, Garnet, Steiner -- then fills the free
     slot with Steiner. On s171 the engine logs that it kept the three custom members; the old engine says nothing.
  4  30991 again: the Party menu (shot 2-after-reset). s171: Kestrel is still on the bench beside Vivi and Garnet.
     Old engine: only Vivi and Garnet -- the reset cleared his flag and nothing can set it back.
  5  359 again: on s171 the second reset counts the same three custom members, read from the flags the FIRST reset
     left -- the data-level proof that they survived it.
  6  no engine exception in either log.
"""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path

_spec = importlib.util.spec_from_file_location("bench_cells", Path(__file__).with_name("bench_cells.py"))
bench_cells = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bench_cells)

GUILD, CHECK, RESET = 30990, 30991, 359
VARIANT = os.environ.get("S171_VARIANT", "on")
assert VARIANT in ("on", "off"), VARIANT
TAG = "[ff9mapkit s171]"
MOOGLE_APPROACH = (0, -760)      # the save moogle stands at the zone's centre, (0, -570); walk north into it
# Memoria's [Hacks] AllCharactersAvailable >= 1 makes the Party menu list EVERY character whatever its bench flag
# (PartySettingUI.TryHackPartyInfo), which blinds the menu half of this test. benchcheck_run.py runs it from an
# instance root with the hack off and sets this.
HACK_OFF = os.environ.get("S171_HACK_OFF") == "1"


def _s171_lines(g, mark) -> list[str]:
    """The s171 log lines written since `mark` (Memoria.log only)."""
    out = []
    for _name, (path, offset) in mark.items():
        if path.name != "Memoria.log":
            continue
        with open(path, "rb") as f:
            f.seek(offset)
            text = f.read().decode("utf-8", errors="replace")
        out += [ln.strip() for ln in text.splitlines() if TAG in ln]
    return out


def _arrive(g, field: int) -> None:
    g.warp(field)
    g.wait_control(timeout=60)
    g.wait_frames(45)


def _reset_room(g, label: str) -> list[str]:
    """Warp into stock 359 so its Main_Loop runs SetPartyReserve(15); return the s171 lines that load wrote."""
    mark = g.log_mark()
    g.send(f"warp {RESET} -1 -1")
    g.wait_for(lambda s: s.field_id == RESET, timeout=60, what=f"stock field {RESET} to load")
    g.wait_frames(150)
    g.shot(label)
    return _s171_lines(g, mark)


def _party_menu(g, label: str) -> dict:
    """Talk to 30991's save moogle, open "Switch party members", shoot the Party menu, read its bench grid from the
    shot, and back out. Returns bench_cells.read's dict ({} if the menu never opened)."""
    g.settle()
    g.walk_to(*MOOGLE_APPROACH, tolerance=40, strict=False)
    g.settle()
    box = g.interact(timeout=6.0)
    g.check(box is not None, f"{label}: talking to the save moogle opens its window")
    if box is None:
        return {}
    opts = g.options()
    i = next((k for k, o in enumerate(opts) if "party" in o.lower()), None)
    g.check(i is not None, f"{label}: the moogle offers 'Switch party members'", str(opts))
    if i is None:
        g.close_ui()
        return {}
    g.select(i)
    g.press("confirm", 4)
    st = g.wait_for(lambda s: not s.dialog_open and s.ui_state not in ("FieldHUD",), timeout=20,
                    what="the Party menu to open")
    g.wait_frames(60)
    shot = g.shot(label)
    party = []
    try:
        party = g.menu_labels(direction="down", max_steps=8)    # the four party slots (labels are name tokens)
    except Exception as err:                                   # noqa: BLE001 -- a screen with no published label
        g.note(f"{label}: the Party menu publishes no cursor label ({err.__class__.__name__})")
    # the bench grid publishes no cursor label at all: read its 8 cells from the shot (bench_cells.py, calibrated)
    bench = bench_cells.read(shot, "kestrel")
    print(f"[s171-{VARIANT}] {label}: ui_state {st.ui_state!r}, party {party}, bench cells {bench}")
    g.close_ui()
    g.wait_control(timeout=60)
    return bench


def run(g) -> None:
    start = g.log_mark()
    g.note(f"s171 bench check -- variant {VARIANT}")
    g.newgame()

    _arrive(g, GUILD)
    g.shot("0-guild")

    _arrive(g, CHECK)
    g.calibrate_axes()
    before = _party_menu(g, "1-before-reset")

    first = _reset_room(g, "1b-reset-room")
    print(f"[s171-{VARIANT}] first reset: {first}")
    if VARIANT == "on":
        g.check(len(first) == 1 and "kept 3 custom member(s)" in first[0],
                "3a: the stock reset (359, mask 0xF) ran the s171 branch and kept the three custom members", str(first))
    else:
        g.check(not first, "3a: the old engine writes no s171 line (the control is on the pre-s171 DLL)", str(first))

    _arrive(g, CHECK)
    after = _party_menu(g, "2-after-reset")
    print(f"[s171-{VARIANT}] bench before {before} / after {after}")
    if HACK_OFF:
        g.check(before.get("occupied") == [0] and before.get("match") == 0,
                "2: before any reset the bench holds exactly one character, Kestrel (the instrument sees a benched "
                "custom member)", str(before))
        canon = [i for i in after.get("occupied", []) if i != after.get("match")]
        g.check(len(canon) == 2, "4a: after the reset the bench holds the two canon characters mask 0xF left there "
                                 "(Vivi and Garnet; Steiner took the free party slot)", str(after))
        if VARIANT == "on":
            g.check(after.get("match") is not None, "4: Kestrel is still on the bench after the stock reset",
                    str(after))
        else:
            g.check(after.get("match") is None, "4: on the old engine the stock reset took Kestrel off the bench",
                    str(after))
    else:
        g.note("AllCharactersAvailable is on: the Party menu lists everyone whatever the bench flag, so the menu "
               "half proves nothing here -- run through benchcheck_run.py (an instance root with the hack off)")

    second = _reset_room(g, "3-second-reset")
    print(f"[s171-{VARIANT}] second reset: {second}")
    if VARIANT == "on":
        g.check(len(second) == 1 and "kept 3 custom member(s)" in second[0],
                "5: the second reset reads the same three custom flags the first one left", str(second))

    _arrive(g, CHECK)
    ex = g.exceptions_since(start)
    g.check(not ex, "6: no engine exception in either log", "; ".join(f"{e.type}: {e.message}" for e in ex)[:2000])
