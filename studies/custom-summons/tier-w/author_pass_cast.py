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

WHICH SUMMON is the environment's, as `part_cast.py` takes its vehicle: `AUTHOR_CAST=<key of CASTS>`
(default `ramuh`; a scenario takes no argument from `play.py`).  `AUTHOR_CAST=phoenix` casts row
"Stock Phoenix" (ef211), tutorial 14's own example (`AUTHOR-PASS.md` section 13): stock, the reskin
alone (`phoenix_reskin.toml`) or the composition (`phoenix_rescore_composed.toml`), by what is live.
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
#: sha-256 prefix of the composed container `AUTHOR-PASS.md` records -> that cast's label.
EDITS = {"00d82c089d7a": "ramuh-author-edit"}
#: summon -> (the bench row, the effect, the stock control's label, {sha-256 prefix of a container the
#: record names: that cast's label}).  Phoenix's two are the reskin alone and the composition on it.
CASTS = {
    "ramuh": ("Stock Ramuh", 186, "ramuh-author-stock", EDITS),
    "phoenix": ("Stock Phoenix", 211, "phoenix-tutorial-stock",
                {"4daab8ade693": "phoenix-tutorial-reskin", "17b6dcb630bd": "phoenix-tutorial-composed"}),
}
SUMMON = os.environ.get("AUTHOR_CAST", "ramuh")
if SUMMON not in CASTS:
    raise RuntimeError(f"AUTHOR_CAST={SUMMON!r}: not one of {sorted(CASTS)}")
ABILITY, EFFECT, STOCK_LABEL, EDITS_HERE = CASTS[SUMMON]


def which_cast(g) -> str:
    path = CD._container(g, EFFECT)
    if not path.exists():
        return STOCK_LABEL
    have = CD._sha(path)
    for sha, label in EDITS_HERE.items():
        if have.startswith(sha):
            return label
    raise RuntimeError(f"ef{EFFECT:03d} in the install is neither stock nor a build the record names "
                       f"({have[:12]}); nothing was cast")


def run(g, field: int = FIELD):
    label = which_cast(g)
    stock = label.endswith("-stock")
    g.note(f"author pass: one whole edit of {ABILITY.removeprefix('Stock ')} -- {label}")
    g.check(True, f"ef{EFFECT:03d} in the install is {'stock (no override)' if stock else 'a build the record names'}",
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
