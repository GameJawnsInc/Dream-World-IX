"""TIER W / `so-part` -- cast one multi-part reader's vehicle through the in-game harness, stock or marked.

One cast of a bench-30301 row, captured the way `channel_d_cast.py` captures: a frame from inside the
engine several times a second from the commit to the end of the cast, and the SFX probe's log copied out
BEFORE the game closes (the probe truncates its log on the next launch).

    py tools/play.py studies/custom-summons/tier-w/part_cast.py --label so-part-stock
    py tools/play.py studies/custom-summons/tier-w/part_cast.py --label so-part-mark

WHICH VEHICLE is the environment's: `PART_CAST=<key of VEHICLES>` (default `leviathan`, the first cast,
`SO-ORDER.md` section 13; the others are section 14's).  A scenario takes no argument from `play.py`.

It deploys nothing and edits nothing, so the bench has to be live first: deploy
`rung8-epic/bench/rung8.field.toml` with `--id 30301` before running this, and revert it after.  Without it
the warp refuses (an unregistered field) and nothing is cast.

WHICH cast it is comes from what the install holds, and it says so:

    no override of the effect in FF9CustomMap     -> the STOCK CONTROL  (frames `<vehicle>-stock-NNN.png`)
    a staged build of the vehicle (sha pinned)    -> the MARK CAST      (frames `<its label>-NNN.png`)
    any other override of the effect              -> it refuses: that is somebody else's container

Run the control first, then `summon-reskin deploy` the vehicle's spec (`<vehicle>_part.toml`, from a fresh
staging root), then the mark.  The verdict is not judged here: `channel_d_verdict.py` reads the probe log
for each cell, `so_order_logs.py` holds its rows to the entry's own faces, and the frames are read by eye
against the offline pre-run sheet (`part_cast_prerun.py`).
"""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("channel_d_cast", _HERE / "channel_d_cast.py")
CD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CD)

FIELD = CD.FIELD
#: vehicle -> (the bench row, the effect, {sha-256 prefix of the container a spec builds: that cast's label},
#: the probe rows that say the cast played).  Each sha is the one `part_cast_prerun.py --vehicle <key>` prints
#: and `so_order_gates.py` O10 / O11 rebuild.  Tent's own sequence plays it PRE-RECORDED (one effect a target,
#: `UseCamera=False`), and that path logs PRIM rows and no mesh row.
VEHICLES = {
    "leviathan": ("Stock Leviathan", 179, {"d202e0b9368a": "leviathan-part"}, "MESH"),    # leviathan_part.toml
    "odin": ("Stock Odin Short", 424, {"47b33e20b66a": "odin-part"}, "MESH"),             # odin_part.toml
    "ramuh-448": ("Stock Ramuh", 186, {"bbf48a7d48f2": "ramuh-448-part"}, "MESH"),        # ramuh_part.toml
    "tent": ("Stock Tent", 290, {"24f86823609a": "tent-part"}, "PRIM"),                   # tent_part.toml
}
VEHICLE = os.environ.get("PART_CAST", "leviathan")
if VEHICLE not in VEHICLES:
    raise RuntimeError(f"PART_CAST={VEHICLE!r}: not one of {sorted(VEHICLES)}")
ABILITY, EFFECT, MARKS, PLAYED = VEHICLES[VEHICLE]


def which_cast(g) -> str:
    path = CD._container(g, EFFECT)
    if not path.exists():
        return f"{VEHICLE}-stock"
    have = CD._sha(path)
    for sha, label in MARKS.items():
        if have.startswith(sha):
            return label
    raise RuntimeError(f"ef{EFFECT:03d} in the install is neither stock nor a staged mark of {VEHICLE} "
                       f"({have[:12]}); nothing was cast")


def run(g, field: int = FIELD):
    label = which_cast(g)
    stock = label.endswith("-stock")
    g.note(f"so-part: the multi-part page cast -- {label}")
    g.check(True, f"ef{EFFECT:03d} in the install is {'stock (no override)' if stock else 'the staged zebra build'}",
            label)

    g.newgame()
    g.warp(field)
    g.wait_frames(90)
    g.wait_for(lambda s: s.ui_state == "FieldHUD", timeout=90.0, what="the field HUD, to start a battle from")
    g.wait_frames(45)
    done = CD._cast(g, label, ABILITY, EFFECT, played=PLAYED)

    log = CD._copy_probe_log(g, "sfxmeshprobe.log")
    g.check(log is not None, "the probe log is archived in the run folder before the game closes",
            str(log) if log else "no sfxmeshprobe.log in the game root")
    print(f"[cast] done: {done}")
