#!/usr/bin/env python3
"""Make the RUNNING game re-read the world map's files, then put the party at a point (dev checkout only).

    py tools/world_reload.py X Z                # e.g. after `ff9mapkit world-promote <draft>`
    py tools/world_reload.py X Z --shot NAME    # ... and an in-engine still once he has settled
    py tools/world_reload.py X Z --flag 8712 1  # set (1) or clear (0) a story flag first: the story card's
                                                # Show after / Show before (rung C28)

The World tab's "Show in game" runs this after a Promote (editor rung C4, ``studies/overworld-editor/PLAN.md``): the
game follows an edit with no relaunch. The engine reads every block override when the world LOADS, so this reloads
the world where the game stands -- the ~ menu's "Reload overworld on state" onto the dispatcher it is on now, through
the harness's ``worldreload`` (memoria-patch s170, rung C27) -- then the engine's overworld teleport puts the party at
X, Z. No field visit, no bench field, and the story (ScenarioCounter, the world state) is left as it was.

Until C27 the reload was a round trip through bench field 6603; the 2026-11-08 world reset took that field with it,
and every "Show in game" since then refused or depended on whoever had re-deployed 6603. An engine before s170 is
refused with the way out (rebuild and relaunch, or the ~ menu's button by hand).

It ATTACHES to the game already running (never launches or quits it) and refuses, with the reason, when no game is
running, when it is not on the world map, aboard a vehicle, while a world transition is in flight, or when another
harness run holds this install. The last line of output is one JSON object: ``{"ok", "x", "z", "world_x",
"world_y", "world_z", "world", "scenario", "flag", "seconds": {"reload", "teleport", "total"}, "shot", "run_dir",
"error"}``.

``--world N`` (a blank world's edit, editor rung C31): the reload stays on the world the game is on, so it refuses
unless the game is on world N, and says how to get there (a door into it, or the ~ menu's World tab).
``--flag BIT 0|1`` sets or clears a story flag in the running game BEFORE the reload, so the engine decides each
story block's form with it (it decides once per world load: a flag set after the reload would show nothing until
the next). Memory only, as the ~ menu's Flags tab: the flag is saved only if the game is saved.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))                                 # tools/harness


def blank(x: float, z: float) -> dict:
    """The output record before anything ran."""
    return {"ok": False, "x": x, "z": z, "world_x": None, "world_y": None, "world_z": None, "world": None,
            "scenario": None, "flag": None, "seconds": {}, "shot": None, "run_dir": None, "error": None}


def reload_and_teleport(s, x: float, z: float, shot: str | None = None, out: dict | None = None,
                        flag: tuple | None = None, world: int | None = None) -> dict:
    """On an open harness Session ``s``: (``flag`` = ``(bit, on)``: set or clear that story flag first) reload the
    world where the game stands, teleport to X, Z, settle.

    Fills and returns ``out`` (``blank`` when None). Raises on any refusal; the caller turns it into the error line."""
    out = blank(x, z) if out is None else out
    t0 = time.time()
    st = s.state
    if not st.on_world:
        raise RuntimeError("the game is not on the world map: the reload starts from it")
    out["scenario"], out["world"] = st.scenario, st.world_id
    if world is not None and st.world_id != int(world):
        raise RuntimeError(f"the game is on world {st.world_id}, not the blank world {int(world)}: go into it first "
                           f"(a door into it, or the ~ menu's World tab: world state {int(world)}, Reload overworld on "
                           "state), then Show in game again")
    if flag is not None:
        s.flag(int(flag[0]), bool(flag[1]))
        out["flag"] = [int(flag[0]), 1 if flag[1] else 0]
    s.world_reload()
    out["seconds"]["reload"] = round(time.time() - t0, 2)
    t1 = time.time()
    s.teleport(x, z)
    st = s.world_settle()
    out["seconds"]["teleport"] = round(time.time() - t1, 2)
    out.update(ok=True, world_x=st.world_x, world_y=st.world_y, world_z=st.world_z)
    y = "?" if st.world_y is None else f"{st.world_y:.3f}"
    print(f"reloaded the world and teleported to x {st.world_x:.2f}, z {st.world_z:.2f}, standing at y {y}")
    if shot:
        out["shot"] = str(s.shot(shot))
    return out


def main(argv) -> int:
    shot, flag, world = None, None, None
    argv = list(argv)
    try:
        if "--world" in argv:
            i = argv.index("--world")
            world, argv = int(argv[i + 1]), argv[:i] + argv[i + 2:]
        if "--flag" in argv:
            i = argv.index("--flag")
            bit, on = int(argv[i + 1]), argv[i + 2]
            if on not in ("0", "1"):
                raise ValueError(on)
            flag, argv = (bit, on == "1"), argv[:i] + argv[i + 3:]
        if "--shot" in argv:
            i = argv.index("--shot")
            shot, argv = argv[i + 1], argv[:i] + argv[i + 2:]
        if len(argv) != 2:
            raise ValueError(argv)
        x, z = float(argv[0]), float(argv[1])
    except (ValueError, IndexError):
        print(__doc__)
        return 2
    out = blank(x, z)
    t0 = time.time()
    try:
        from harness.session import Session
        with Session(label="world-reload", attach=True, verbose=False) as s:
            out["run_dir"] = str(s.run_dir)
            reload_and_teleport(s, x, z, shot, out, flag=flag, world=world)
    except Exception as e:                                    # noqa: BLE001 -- the reason IS the output
        out["error"] = f"{type(e).__name__}: {e}"
        print(f"reload refused: {out['error']}")
    out["seconds"]["total"] = round(time.time() - t0, 2)
    print(json.dumps(out))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
