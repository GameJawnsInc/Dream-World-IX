"""TIER W / the kit retime -- cast Bahamut (ef227) through the in-game harness, stock or retimed.

One cast of bench-30301 row "Stock Bahamut", captured the way `author_pass_cast.py` captures: a frame
from inside the engine several times a second from the commit to the end of the cast, and the SFX
probe's log copied out before the game closes.

    py tools/play.py studies/custom-summons/tier-w/retime_kit_cast.py --label retime-kit-stock
    py tools/play.py studies/custom-summons/tier-w/retime_kit_cast.py --label retime-kit-edit

It deploys nothing and edits nothing.  The bench has to be live first (`rung8.field.toml`,
`--id 30301`) and is reverted after.  WHICH cast it is comes from what the install holds:

    no override of ef227 and no text override   -> the STOCK CONTROL   (frames `bahamut-retime-stock-NNN.png`)
    a container AND its text Sequence.seq       -> the RETIMED CAST    (frames `bahamut-retime-edit-NNN.png`)
    one of the two without the other            -> it refuses: a retime is both files or neither

A retime ships two files (`ff9mapkit summon-retime deploy`): the container under
`FF9_Data/SpecialEffects/ef227` and one line of the text sequence under
`StreamingAssets/Data/SpecialEffects/ef227/Sequence.seq`.  The sha-256 of each is written into the
run's notes, and `retime_kit_cast_score.py` holds the probe log to the build that hash names.  What
the longer or shorter entrance LOOKS like is the owner's to judge; this only records it.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("channel_d_cast", _HERE / "channel_d_cast.py")
CD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CD)

FIELD = CD.FIELD
ABILITY, EFFECT = "Stock Bahamut", 227


def _text(g) -> Path:
    return (Path(g.game_path) / "FF9CustomMap" / "StreamingAssets" / "Data" / "SpecialEffects"
            / f"ef{EFFECT:03d}" / "Sequence.seq")


def which_cast(g) -> tuple[str, str]:
    """``(label, what is live)``.  A retime is the container AND the text line, or it is neither."""
    con, txt = CD._container(g, EFFECT), _text(g)
    if not con.exists() and not txt.exists():
        return "bahamut-retime-stock", "no override of the container, no override of Sequence.seq"
    if con.exists() and txt.exists():
        return "bahamut-retime-edit", f"container sha256 {CD._sha(con)}, Sequence.seq sha256 {CD._sha(txt)}"
    raise RuntimeError(
        f"ef{EFFECT:03d}: the container override is {'live' if con.exists() else 'absent'} and the text "
        f"override is {'live' if txt.exists() else 'absent'}; a retime is both or neither, so nothing was cast")


def run(g, field: int = FIELD):
    label, live = which_cast(g)
    g.note(f"kit retime: one cast of Bahamut's entrance -- {label}")
    g.check(True, f"ef{EFFECT:03d} in the install is "
                  f"{'stock (no override)' if label.endswith('-stock') else 'a deployed retime'}", live)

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
