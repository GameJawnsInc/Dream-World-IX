"""The rename screen for custom characters -- what it shows and whom it renames. The in-game look for `rename`.

    py studies/playable-characters/bench/benchcheck_run.py on rename

Needs bench 30993 (renamer.field.toml): its Renamer NPC offers Pell (26), Kestrel (63) and Zidane (0), each through
stock's rename sequence, Menu(1, 12 + id). The screen starts on the target's CURRENT name, so its shot shows whom it
renames; two Confirms keep that name and return to the field. The harness cannot type, so the shots are the verdict on
the screen's look (background art, profile text), and the checks cover opening, returning and the engine log.
"""
from __future__ import annotations

ROOM = 30993
APPROACH = (0, -760)              # the Renamer stands at (0, -570); walk north into it
TARGETS = ("Pell", "Kestrel", "Zidane")


def _log_lines(mark, needle: str) -> list[str]:
    out = []
    for _name, (path, offset) in mark.items():
        if path.name != "Memoria.log":
            continue
        with open(path, "rb") as f:
            f.seek(offset)
            text = f.read().decode("utf-8", errors="replace")
        out += [ln.strip() for ln in text.splitlines() if needle in ln]
    return out


def _rename(g, who: str) -> None:
    mark = g.log_mark()
    g.settle()
    g.walk_to(*APPROACH, tolerance=40, strict=False)
    g.settle()
    box = g.interact(timeout=6.0)
    g.check(box is not None, f"{who}: talking to the Renamer opens its window")
    if box is None:
        return
    opts = g.options()
    i = next((k for k, o in enumerate(opts) if who.lower() in o.lower()), None)
    g.check(i is not None, f"{who}: the Renamer offers the row", str(opts))
    if i is None:
        g.close_ui()
        return
    took = g.choose_landed(i)                             # a single Confirm can drop in the window's opening
    g.check(bool(took.get("landed")), f"{who}: the Renamer takes the answer", str(took))
    try:
        g.wait_for(lambda s: s.ui_state == "NameSetting", timeout=20, what="the rename screen to open")
        opened = True
    except Exception:                                     # noqa: BLE001 -- a failed check, not a crash
        opened = False
    g.check(opened, f"{who}: the rename screen opens", f"ui {g.state.ui_state}")
    g.wait_frames(60)
    g.shot(f"rename-{who.lower()}")
    if opened:
        for _ in range(6):                                # two Confirms keep the name (focus out, then OK)
            if g.state.ui_state != "NameSetting":
                break
            g.press("confirm", 4)
            g.wait_frames(30)
        g.check(g.state.ui_state != "NameSetting", f"{who}: two Confirms keep the name and leave the screen",
                f"ui {g.state.ui_state}")
        g.wait_control(timeout=60)
    errors = _log_lines(mark, "NameSettingUI") + _log_lines(mark, "|E|")
    g.check(not errors, f"{who}: the engine logs no error for this rename", "; ".join(errors)[:1500])


def run(g) -> None:
    start = g.log_mark()
    g.note("rename screen look")
    g.newgame()
    g.warp(ROOM)
    g.wait_control(timeout=60)
    g.wait_frames(45)
    g.calibrate_axes()
    for who in TARGETS:
        _rename(g, who)
    ex = g.exceptions_since(start)
    g.check(not ex, "no engine exception in either log", "; ".join(f"{e.type}: {e.message}" for e in ex)[:2000])
