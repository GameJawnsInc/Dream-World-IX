"""Does a weapon shop show a custom character's bench place as its story flag says? Engine patch s172's shop path.

    py studies/playable-characters/bench/benchcheck_run.py on shop

Run it through benchcheck_run.py (an instance root with [Hacks] AllCharactersAvailable = 0: at 1 every character is
on the bench whatever its flag).

s172 applies the flags at field load, after SetPartyReserve, when the Party menu opens and when a shop opens
(ShopUI.UpdatePartyInfo). A weapon shop draws one avatar per character on the bench when an item is highlighted, so
the avatar row is the readout. Every flip here happens INSIDE room 30994: no field load and no Party menu comes
between the flip and the next shop, and s172 names the site of every change it makes, so a change logged as "shop:"
can only be the shop hook's. The same reader sees Grumbol absent, present and absent again in one run: that is its
own control (an s171 engine would show nothing about this hook -- it has no flags at all).

  1  New Game -> 30990: Pell, Grumbol and Kestrel join. 30994: Grumbol and Kestrel leave the active four.
  2  Shop, both flags clear: Kestrel (no flag) on the bench, Grumbol off it, Iviv (never recruited) off it.
  3  Set both flags from the harness, open the shop again: Grumbol and Iviv on the bench, logged as "shop:".
  4  Clear Grumbol's flag, open the shop again: Grumbol off the bench, logged as "shop:".
  5  The room never reloaded, no other site logged a change, and no engine exception in either log.
"""
from __future__ import annotations

import importlib.util
import re
from pathlib import Path

_spec = importlib.util.spec_from_file_location("shop_cells", Path(__file__).with_name("shop_cells.py"))
shop_cells = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(shop_cells)

GUILD, SHOP = 30990, 30994
GRUMBOL_FLAG, IVIV_FLAG = 14000, 14001
TAG = "[ff9mapkit s172]"
APPROACH = (0, -760)             # the merchant stands at (0, -570); walk north into it
PORTRAITS = {"Grumbol": "grumbol", "Iviv": "iviv_portrait", "Kestrel": "kestrel", "Pell": "pell"}
CHANGE = re.compile(r"\[ff9mapkit s172\] (?P<where>[^:]+): character (?P<id>\d+) (?P<what>joined|left) the bench")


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


def _changes(lines: list[str]) -> list[tuple[str, int, str]]:
    """(where, character id, joined|left) for every bench change s172 logged."""
    return [(m["where"], int(m["id"]), m["what"]) for m in (CHANGE.search(ln) for ln in lines) if m]


def _arrive(g, field: int) -> None:
    g.warp(field)
    g.wait_control(timeout=60)
    g.wait_frames(45)


def _shop(g, label: str) -> dict:
    """Talk to the merchant, let the greeting close into Dali's weapon shop, open Buy (its first item highlighted, the
    avatar row drawn) and read which portraits the row holds, before and after one Right Trigger (the row scrolls
    when it holds more characters than it has slots). Returns {name: True/False} plus "_raw"; {} if no shop."""
    g.check(g.state.field_id == SHOP, f"{label}: still in room {SHOP} (no field load since the last step)",
            f"field {g.state.field_id}")
    g.settle()
    g.walk_to(*APPROACH, tolerance=40, strict=False)
    g.settle()
    box = g.interact(timeout=6.0)
    g.check(box is not None, f"{label}: talking to the merchant opens the greeting")
    if box is None:
        return {}
    for _ in range(6):                                   # Confirm only while the greeting is up: a press that lands
        if not g.state.dialog_open:                      # in the opening shop would pick Buy early
            break
        g.press("confirm", 4)
        g.wait_frames(20)
    try:
        g.wait_for(lambda s: s.ui_state == "Shop", timeout=20, what="the shop to open")
        opened = True
    except Exception:                                    # noqa: BLE001 -- a failed check, not a crash
        opened = False
    g.check(opened, f"{label}: the greeting closes into the shop", f"ui {g.state.ui_state}")
    if not opened:
        g.close_ui()
        g.wait_control(timeout=60)
        return {}
    g.wait_frames(60)
    g.press("confirm", 4)                                # Buy: the weapon list, the avatar row drawn
    g.wait_frames(60)
    shots = [g.shot(label)]
    g.press("righttrigger", 4)
    g.wait_frames(30)
    shots.append(g.shot(f"{label}-scrolled"))
    raw = {who: shop_cells.read_any(shots, art) for who, art in PORTRAITS.items()}
    out = {who: r["match"] is not None for who, r in raw.items()}
    out["_raw"] = raw
    print(f"[shop] {label}: row {{{', '.join(f'{k}: {v}' for k, v in out.items() if k != '_raw')}}}")
    print(f"[shop]   scores {raw}")
    g.close_ui()
    g.wait_control(timeout=60)
    return out


def _expect(g, seen: dict, label: str, want: dict) -> None:
    for who, present in want.items():
        g.check(seen.get(who) is present, f"{label}: {who} {'is' if present else 'is not'} in the shop's row",
                str(seen.get("_raw", {}).get(who)))


def run(g) -> None:
    start = g.log_mark()
    g.note("s172 shop check")
    g.newgame()
    _arrive(g, GUILD)
    mark = g.log_mark()
    _arrive(g, SHOP)
    g.calibrate_axes()

    seen = _shop(g, "1-flags-clear")
    _expect(g, seen, "2", {"Pell": True, "Kestrel": True, "Grumbol": False, "Iviv": False})
    ch = _changes(_s172_lines(mark))                     # the room's own load may be the site here: either counts
    g.check(any(i == 40 and x == "left" for _w, i, x in ch), "2: s172 logs that Grumbol left the bench", str(ch))

    g.flag(GRUMBOL_FLAG, True)
    g.flag(IVIV_FLAG, True)
    g.wait_frames(10)
    mark = g.log_mark()
    seen = _shop(g, "2-flags-set")
    _expect(g, seen, "3", {"Pell": True, "Kestrel": True, "Grumbol": True, "Iviv": True})
    ch = _changes(_s172_lines(mark))
    g.check(("shop", 40, "joined") in ch and ("shop", 12, "joined") in ch,
            "3: s172 logs that the shop put Grumbol and Iviv on the bench", str(ch))
    g.check(all(w == "shop" for w, _i, _x in ch), "3: no other site changed the bench before the shop", str(ch))

    g.flag(GRUMBOL_FLAG, False)
    g.wait_frames(10)
    mark = g.log_mark()
    seen = _shop(g, "3-grumbol-flag-cleared")
    _expect(g, seen, "4", {"Pell": True, "Kestrel": True, "Grumbol": False, "Iviv": True})
    ch = _changes(_s172_lines(mark))
    g.check(("shop", 40, "left") in ch, "4: s172 logs that the shop took Grumbol off the bench again", str(ch))
    g.check(all(w == "shop" for w, _i, _x in ch), "4: no other site changed the bench before the shop", str(ch))

    ex = g.exceptions_since(start)
    g.check(not ex, "5: no engine exception in either log", "; ".join(f"{e.type}: {e.message}" for e in ex)[:2000])
