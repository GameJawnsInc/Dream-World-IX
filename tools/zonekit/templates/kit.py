"""@TITLE@'s shared art builders: the pieces more than one room draws, and the zone's colours, sun and wind.

Every art scene of this zone (artpass/<key>.py) imports this file as ``kit``. Never call it ``lib``: that is the name of
Black Lantern Village's library, and its tools import it.

    H    Highgale Heights' kit, whole         A = H.A    Black Lantern Village's library         B = H.B    the mesh batch

Look for a builder before making one: ``py tools/zone.py builders cliff``. Highgale's builders carry Highgale's sun and
wind as defaults: pass ``sun=SUN`` and ``wind=WIND`` (this zone's) wherever a builder has the argument, and use this
file's ``sunlight``, not H's. When a builder of theirs needs changing for this zone, wrap it or copy it here.
"""
import importlib.util
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("highgale_kit", HERE.parents[1] / "aerie-campaign" / "artpass" / "kit.py")
H = importlib.util.module_from_spec(_spec)
sys.modules["highgale_kit"] = H
_spec.loader.exec_module(H)
A, B = H.A, H.B
globals().update({n: getattr(H, n) for n in dir(H) if n.startswith("mat_")})       # K.mat_limestone(...), as in Highgale's scenes

sys.path.append(str(HERE.parents[2] / "tools"))
from zonekit import registry as _registry  # noqa: E402

ZONE = _registry.load(HERE.parent)              # the plan, zone.toml: change these there
PERSON = ZONE.person                            # a person to the hat's tip (py tools/zone.py sizes <who leads>)
SUN = ZONE.sun or @SUN@        # the way sunlight travels, one for the whole zone (Highgale's, until the plan has one)


def _lit(turn):
    """How much sun falls on the side of a flag streaming along ``turn`` that a camera looking north sees."""
    e, n = math.cos(turn), math.sin(turn)
    return -(n * SUN[0] - e * SUN[1]) * (1 if e > 0 else -1)


# the wind blows 45 degrees off the way the sunlight travels (along it every flag is edge-on to the sun; Highgale's Signal Tower turned
# it 22, and its flags were still a quarter as bright as the ground), to the side that shows the camera a flag's lit face
_way = math.atan2(SUN[1], SUN[0])
_turn = max((_way - math.radians(45.0), _way + math.radians(45.0)), key=_lit)
WIND = np.array([math.cos(_turn), math.sin(_turn), 0.0])
PAL = {}                                        # the style guide's colours as data: name -> "#rrggbb"
H.PAL.update(PAL)                               # Highgale's builders look their colours up by name in H.PAL: a name of theirs in PAL
                                                # (print(H.PAL)) gives them this zone's colour; every other they draw in Highgale's


def materials(**kw):
    """Every material a scene may name: the shared ones, then this zone's own."""
    return H.materials(**kw)


def interior_materials():
    return H.interior_materials()


def build(MBS, MATS):
    """Make every batch of a scene an object: ``MBS`` is {(material, front piece): B.MB}."""
    H.build(MBS, MATS)


def sunlight(S, energy=5.8, sky="#9db0f0", sky_strength=0.7, colour=(1.0, 0.94, 0.85)):
    """The zone's one sun, and the sky that fills its shade. ``S`` is the scene's Stage."""
    S.sun(direction=tuple(SUN), energy=energy, colour=colour, sky=sky, sky_strength=sky_strength)
    return np.array(SUN)
