"""TIER W / the author's pass -- cast Ramuh (ef186) through the in-game harness, stock or edited.

One cast of bench-30301 row "Stock Ramuh", captured the way `part_cast.py` captures: a frame from
inside the engine several times a second from the commit to the end of the cast, and the SFX probe's
log copied out before the game closes.

    py tools/play.py studies/custom-summons/tier-w/author_pass_cast.py --label author-pass-stock
    py tools/play.py studies/custom-summons/tier-w/author_pass_cast.py --label author-pass-mark

It deploys nothing and edits nothing.  The bench has to be live first (`rung8.field.toml`,
`--id 30301`), and is reverted after.  WHICH cast it is comes from what the install holds:

    no override of ef186 in FF9CustomMap        -> the STOCK CONTROL  (frames `ramuh-author-stock-NNN.png`)
    the composed build of `AUTHOR-PASS.md`      -> the EDIT           (frames `ramuh-author-edit-NNN.png`)
    any other override of ef186                 -> it refuses: that is somebody else's container

The composed build is `ramuh_author_reskin.toml` (five palettes, three texel pages) with two focal
keyframes spliced onto it.  `ramuh_author_rescore_composed.toml` builds it in one command, and
`ramuh_author_rescore_riding.toml` builds the same bytes by hand; its sha-256 is pinned below.  The look is the owner's to judge; this only records the frames.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("channel_d_cast", _HERE / "channel_d_cast.py")
CD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CD)

FIELD = CD.FIELD
ABILITY, EFFECT = "Stock Ramuh", 186
#: sha-256 prefix of the composed container `AUTHOR-PASS.md` records -> that cast's label.
EDITS = {"00d82c089d7a": "ramuh-author-edit"}


def which_cast(g) -> str:
    path = CD._container(g, EFFECT)
    if not path.exists():
        return "ramuh-author-stock"
    have = CD._sha(path)
    for sha, label in EDITS.items():
        if have.startswith(sha):
            return label
    raise RuntimeError(f"ef{EFFECT:03d} in the install is neither stock nor the author-pass build "
                       f"({have[:12]}); nothing was cast")


def run(g, field: int = FIELD):
    label = which_cast(g)
    stock = label.endswith("-stock")
    g.note(f"author pass: one whole edit of Ramuh -- {label}")
    g.check(True, f"ef{EFFECT:03d} in the install is {'stock (no override)' if stock else 'the composed author-pass build'}",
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
