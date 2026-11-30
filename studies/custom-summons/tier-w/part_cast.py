"""TIER W / `so-part` -- cast Leviathan through the in-game harness, stock or marked.

One cast of bench 30301's "Stock Leviathan" (ef179, Steiniv's Rune), captured the way `channel_d_cast.py`
captures: a frame from inside the engine several times a second from the commit to the end of the cast, and
the SFX probe's log copied out BEFORE the game closes (the probe truncates its log on the next launch).

    py tools/play.py studies/custom-summons/tier-w/part_cast.py --label so-part-stock
    py tools/play.py studies/custom-summons/tier-w/part_cast.py --label so-part-mark

It deploys nothing and edits nothing, so the bench has to be live first: deploy
`rung8-epic/bench/rung8.field.toml` with `--id 30301` before running this, and revert it after.  Without it
the warp refuses (an unregistered field) and nothing is cast.

WHICH cast it is comes from what the install holds, and it says so:

    no ef179 override in FF9CustomMap     -> the STOCK CONTROL  (frames `leviathan-stock-NNN.png`)
    the staged zebra build (sha pinned)   -> the MARK CAST      (frames `leviathan-part-NNN.png`)
    any other ef179 override              -> it refuses: that is somebody else's container

Run the control first, then `summon-reskin deploy` the spec (`leviathan_part.toml`, with the `--out` its
build used), then the mark.  The verdict is not judged here: `channel_d_verdict.py` reads the probe log for
each of the four cells (8bpp through CLUT (0,245), and no other depth), and the frames are read by eye
against the offline pre-run sheet (`part_cast_prerun.py`).
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("channel_d_cast", _HERE / "channel_d_cast.py")
CD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CD)

FIELD = CD.FIELD
EFFECT = 179
ABILITY = "Stock Leviathan"
#: sha-256 of the container `leviathan_part.toml` builds (`part_cast_prerun.py` prints the same one).
MARK_SHA = "d202e0b9368a"


def which_cast(g) -> str:
    path = CD._container(g, EFFECT)
    if not path.exists():
        return "leviathan-stock"
    have = CD._sha(path)
    if have.startswith(MARK_SHA):
        return "leviathan-part"
    raise RuntimeError(f"ef{EFFECT:03d} in the install is neither stock nor the staged mark ({have[:12]}); nothing was cast")


def run(g, field: int = FIELD):
    label = which_cast(g)
    g.note(f"so-part: the multi-part page cast -- {label}")
    g.check(True, f"ef{EFFECT:03d} in the install is {'stock (no override)' if label == 'leviathan-stock' else 'the staged zebra build'}",
            label)

    g.newgame()
    g.warp(field)
    g.wait_frames(90)
    g.wait_for(lambda s: s.ui_state == "FieldHUD", timeout=90.0, what="the field HUD, to start a battle from")
    g.wait_frames(45)
    done = CD._cast(g, label, ABILITY, EFFECT)

    log = CD._copy_probe_log(g, "sfxmeshprobe.log")
    g.check(log is not None, "the probe log is archived in the run folder before the game closes",
            str(log) if log else "no sfxmeshprobe.log in the game root")
    print(f"[cast] done: {done}")
