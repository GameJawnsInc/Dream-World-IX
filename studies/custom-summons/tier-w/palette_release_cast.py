"""TIER W / W6b-3i OPEN DECISION (1) -- cast Odin's short cut through the in-game harness, stock or marked.

One cast of bench 30301's "Stock Odin Short" (ef424, Steiniv's Rune), captured the way `channel_d_cast.py`
captures: a frame from inside the engine several times a second from the commit to the end of the cast, and
the SFX probe's log copied out BEFORE the game closes (the probe truncates its log on the next launch).

    py tools/play.py studies/custom-summons/tier-w/palette_release_cast.py --label palette-release-stock
    py tools/play.py studies/custom-summons/tier-w/palette_release_cast.py --label palette-release-mark

It deploys nothing and edits nothing, so the bench has to be live first: the 2026-11-28 casts rode the
bench the channel-D staging had left deployed, and that staging has since been reverted.  Deploy
`rung8-epic/bench/rung8.field.toml` with `--id 30301` and relaunch before running this; without it the warp
refuses (an unregistered field) and nothing is cast.

WHICH cast it is comes from what the install holds, and it says so:

    no ef424 override in FF9CustomMap   -> the STOCK CONTROL  (frames `odin-stock-NNN.png`)
    the staged green build (sha pinned)  -> the MARK CAST      (frames `odin-mark-NNN.png`)
    any other ef424 override             -> it refuses: that is somebody else's container

Run the control first, then `summon-reskin deploy` the spec (`odin_palette_release.toml`), then the mark.
The verdict is not judged here: `palette_release_verdict.py` reads the probe log (which page each draw read
through CLUT (48,244)) and counts the mark's hue class in the frames of both casts.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("channel_d_cast", _HERE / "channel_d_cast.py")
CD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CD)

FIELD = CD.FIELD
EFFECT = 424
ABILITY = "Stock Odin Short"
#: sha-256 of the container `odin_palette_release.toml` builds (`palette_release_prerun.py` prints it).
MARK_SHA = "7936aa7dd1e0"


def which_cast(g) -> str:
    path = CD._container(g, EFFECT)
    if not path.exists():
        return "odin-stock"
    have = CD._sha(path)
    if have.startswith(MARK_SHA):
        return "odin-mark"
    raise RuntimeError(f"ef{EFFECT:03d} in the install is neither stock nor the staged mark ({have[:12]}); nothing was cast")


def run(g, field: int = FIELD):
    label = which_cast(g)
    g.note(f"W6b-3i decision (1): the palette-release cast -- {label}")
    g.check(True, f"ef{EFFECT:03d} in the install is {'stock (no override)' if label == 'odin-stock' else 'the staged green build'}",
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
