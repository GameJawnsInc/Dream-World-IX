"""Does a custom character's bench place follow its story flag? The in-game test for engine patch s172.

    py studies/playable-characters/bench/benchcheck_run.py on s172     # the s172 engine
    py studies/playable-characters/bench/benchcheck_run.py off s172    # the control: the s171 engine just before it

Run it through benchcheck_run.py: it uses an instance root with [Hacks] AllCharactersAvailable = 0 (at 1 the Party
menu lists every character whatever its bench flag).

Needs bench 30990 (the Odd Jobs Guild: recruits Pell 26, Grumbol 40, Kestrel 63; gives Grumbol the flag 14000 and
Iviv 12, never recruited, the flag 14001) and bench 30992 (this room: takes Grumbol and Kestrel out of the active
four and opens the Party menu from its save moogle). The flags are flipped from the harness; nothing in the game
sets them.

  1  New Game -> 30990: the three join. 30992: Grumbol and Kestrel leave the active four.
  2  Party menu, both flags clear. s172: Kestrel (no flag) on the bench, Grumbol off it (his flag is clear), Iviv off.
     Control: Grumbol still on the bench -- nothing clears a custom character's bench place.
  3  Set both flags, reopen the menu without leaving the room. s172: Grumbol and Iviv on the bench -- Iviv without
     ever being recruited. Control: Iviv absent (no engine path benches an unrecruited character).
  4  Stock field 359 resets the roster (SetPartyReserve 15); back in 30992 all three are still on the bench.
  5  Clear Grumbol's flag, reopen the menu: s172 takes him off the bench again. Control: he stays.
  6  The s172 log names every change it made, and no engine exception in either log.
"""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path

_spec = importlib.util.spec_from_file_location("bench_cells", Path(__file__).with_name("bench_cells.py"))
bench_cells = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bench_cells)

GUILD, CHECK, RESET = 30990, 30992, 359
GRUMBOL_FLAG, IVIV_FLAG = 14000, 14001
VARIANT = os.environ.get("BENCH_VARIANT", "on")
assert VARIANT in ("on", "off"), VARIANT
ON = VARIANT == "on"
TAG = "[ff9mapkit s172]"
MOOGLE_APPROACH = (0, -760)      # the save moogle stands at the zone's centre, (0, -570); walk north into it
PORTRAITS = {"Grumbol": "grumbol", "Iviv": "iviv_portrait", "Kestrel": "kestrel"}


def _s172_lines(mark) -> list[str]:
    """The s172 log lines written since `mark` (Memoria.log only)."""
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


def _bench(g, label: str) -> dict:
    """Talk to 30992's save moogle, open "Switch party members", shoot the Party menu and read which of the three
    portraits its bench grid holds. Returns {name: True/False} plus "_raw" (bench_cells.read per portrait); {} if
    the menu never opened."""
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
    raw = {who: bench_cells.read(shot, art) for who, art in PORTRAITS.items()}
    out = {who: r["match"] is not None for who, r in raw.items()}
    out["_raw"] = raw
    cells = [r["match"] for r in raw.values() if r["match"] is not None]
    g.check(len(cells) == len(set(cells)), f"{label}: each portrait the reader finds is in its own cell", str(raw))
    print(f"[s172-{VARIANT}] {label}: ui_state {st.ui_state!r}, bench {{{', '.join(f'{k}: {v}' for k, v in out.items() if k != '_raw')}}}")
    print(f"[s172-{VARIANT}]   scores {raw}")
    g.close_ui()
    g.wait_control(timeout=60)
    return out


def _expect(g, seen: dict, label: str, want: dict) -> None:
    for who, present in want.items():
        g.check(seen.get(who) is present, f"{label}: {who} {'is' if present else 'is not'} on the bench",
                str(seen.get("_raw", {}).get(who)))


def run(g) -> None:
    start = g.log_mark()
    g.note(f"s172 bench-flag check -- variant {VARIANT}")
    g.newgame()

    _arrive(g, GUILD)
    g.shot("0-guild")
    _arrive(g, CHECK)
    g.calibrate_axes()

    mark = g.log_mark()
    seen = _bench(g, "1-flags-clear")
    _expect(g, seen, "2", {"Kestrel": True, "Grumbol": not ON, "Iviv": False})
    lines = _s172_lines(mark)
    if ON:
        g.check(any("Party menu: character 40 left the bench (story flag 14000 clear)" in ln for ln in lines),
                "2: s172 logs that the Party menu took Grumbol off the bench", str(lines))

    g.flag(GRUMBOL_FLAG, True)
    g.flag(IVIV_FLAG, True)
    g.wait_frames(10)
    mark = g.log_mark()
    seen = _bench(g, "2-flags-set")
    _expect(g, seen, "3", {"Kestrel": True, "Grumbol": True, "Iviv": ON})
    lines = _s172_lines(mark)
    if ON:
        g.check(any("character 40 joined the bench (story flag 14000 set)" in ln for ln in lines)
                and any("character 12 joined the bench (story flag 14001 set)" in ln for ln in lines),
                "3: s172 logs that Grumbol and Iviv joined the bench", str(lines))

    mark = g.log_mark()
    g.send(f"warp {RESET} -1 -1")
    g.wait_for(lambda s: s.field_id == RESET, timeout=60, what=f"stock field {RESET} to load")
    g.wait_frames(150)
    g.shot("3a-reset-room")
    _arrive(g, CHECK)
    seen = _bench(g, "3-after-reset")
    _expect(g, seen, "4", {"Kestrel": True, "Grumbol": True, "Iviv": ON})
    lines = _s172_lines(mark)
    g.check(not any(" left the bench" in ln for ln in lines),
            "4: the stock reset and the field loads took nobody off the bench", str(lines))

    g.flag(GRUMBOL_FLAG, False)
    g.wait_frames(10)
    mark = g.log_mark()
    seen = _bench(g, "4-grumbol-flag-cleared")
    _expect(g, seen, "5", {"Kestrel": True, "Grumbol": not ON, "Iviv": ON})
    lines = _s172_lines(mark)
    if ON:
        g.check(any("character 40 left the bench (story flag 14000 clear)" in ln for ln in lines),
                "5: s172 logs that Grumbol left the bench again", str(lines))

    every = _s172_lines(start)
    if ON:
        g.check(any("BenchFlags.txt: 2 custom character(s)" in ln and "12->14001" in ln and "40->14000" in ln
                    for ln in every), "6: the engine read both rules from BenchFlags.txt", str(every[:3]))
    else:
        g.check(not every, "6: the control engine writes no s172 line (it is the s171 DLL)", str(every[:3]))
    ex = g.exceptions_since(start)
    g.check(not ex, "6: no engine exception in either log", "; ".join(f"{e.type}: {e.message}" for e in ex)[:2000])
