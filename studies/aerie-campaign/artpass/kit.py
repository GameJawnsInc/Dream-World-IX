"""Highgale Heights' shared art-pass builders: the pieces more than one room draws.

Imported by every art scene of this campaign (artpass/<key>.py), inside Blender:

    import kit as K
    A, B = K.A, K.B        # Black Lantern Village's art library (lib.py there) and the Vivi study's bl_lib

Named ``kit``, never ``lib``: the village's library is the module ``lib`` and its tools import it by that name.
Nothing in the village's folder is changed from here; a builder of theirs that needs a new option is wrapped or
copied into this file.

THE PALETTE below is brief/STYLE.md's *Colour* table as data, so fourteen rooms made one at a time take the same
colours. A room adds its own variations round these; it does not invent a new red or a new stone.

Builders are added by the rooms that first need them (the Cloister Terraces for the Bells' kit, the Drill Yard for the
Spur's). Each builder says in its docstring which rooms use it and what its arguments are, and takes its Stage, its
materials and its random generator from the caller, as the village's builders do.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VILLAGE_ART = HERE.parents[1] / "village-cave-campaign" / "artpass"
if str(VILLAGE_ART) not in sys.path:
    sys.path.append(str(VILLAGE_ART))          # after our own folder: a name of ours wins a clash
import lib as A  # noqa: E402  -- Black Lantern Village's art-pass library

B = A.load_vivi("bl_lib")

# --------------------------------------------------------------------------- the palette (brief/STYLE.md, *Colour*)
PAL = {
    # the rock: limestone, lit to shade to crack; rain streaks dark, drip stains pale
    "rock_lit": "#cfc6b4", "rock_mid": "#a59c8e", "rock_shade": "#6f7388", "rock_crack": "#3c3f52",
    # the Mist: sunlit top, body, in gorges and under overhangs
    "mist_top": "#e9e6ee", "mist": "#c9c6d8", "mist_deep": "#8e90ad",
    "sky_high": "#5f8fc4", "sky_horizon": "#c6d8e6",
    # the Bells (Burmecian)
    "bur_stone": "#9fb0b8", "bur_stone_shade": "#62727f",
    "bur_blue": "#2f5f8f", "bur_tile": "#3f6f7c",
    "verdigris": "#5f9a86", "bronze": "#6b4a2a",
    "flag_blue": "#2f6fb0", "flag_white": "#efe9dc", "flag_saffron": "#e0a83a", "flag_sage": "#7fa06a",
    "rope_pale": "#cdb98a", "pine_wood": "#7a6a58", "pine": "#2f5a44",
    # the Spur (Alexandrian)
    "alx_red": "#b3262a", "alx_pink": "#d9958c", "alx_bleached": "#e8c4b8", "cream": "#e9dcc0",
    "ship_timber": "#8c7a66", "ship_silver": "#a9a39a", "whitewash": "#f0ede4",
    "iron": "#3b3d44", "brass": "#b08a3a", "rope_tar": "#4a3f35",
    # plants
    "cushion": "#8fa35a", "moss": "#5f7f3a", "thistle": "#8a5fa8", "thistle_stem": "#7f927a",
    "lichen_ochre": "#c59a3a", "lichen_grey": "#9fae98",
    # light
    "lamp": "#ffb45a", "shaft": "#fff2d8",
}
FLAGS = ("flag_blue", "flag_white", "flag_saffron", "flag_sage")     # the red law: no red in a prayer flag
SUN = (0.55, 0.30, -0.78)        # the way sunlight travels in every outdoor room; a room may change its height only
PERSON = 560.0                   # a standing person, in the art


def col(name):
    """A palette colour as the linear RGB tuple the village's builders take."""
    return B.hexc(PAL[name])
