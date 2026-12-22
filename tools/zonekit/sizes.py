"""How tall and wide the people of a zone are, read off the game's own models.

Highgale's rooms are built for a person 530 tall: Freya and Steiner, measured in walk frames of twelve rooms
(studies/aerie-campaign/artpass/people.py). Another cast has another size (Vivi is under 400, Quina wider than a door
of 300), and doors, rails, seats, eaves and the width of a way all come from it. So ask before the first ground plan.

A model stands here in the first frame of its own standing pose. That reads too large: Freya and Steiner come out 586 and
579 tall where walk frames show 530 and 514 in the middle, and about 310 wide, arms held out, where a cloak shows 230. So
the height for ``person`` in zone.toml, the measure Highgale's rooms are built to, is the model's less a tenth.
"""
from __future__ import annotations

import sys

from . import registry as R

# who leads -> the end of the model's name (GEO_MAIN_F0_...)
LEADERS = {"zidane": "ZDN", "vivi": "VIV", "garnet": "GRN", "dagger": "GRN", "steiner": "STN", "freya": "FRJ", "quina": "KUI",
           "eiko": "EIK", "amarant": "SLM"}
SEEN = {"GEO_MAIN_F0_FRJ": "510 to 552 in the game's frames", "GEO_MAIN_F0_STN": "498 to 530 in the game's frames"}
SHOWN = 0.9                                     # a person's height in the game's frames, over the model's (those two: 0.91, 0.89)


def model(name):
    """The model a name means: a leader, one of the kit's stand-ins (``ff9mapkit archetypes``), or a GEO_ name."""
    key = str(name).strip().lower()
    if key.upper().startswith("GEO_"):
        return key.upper()
    if key in LEADERS:
        return f"GEO_MAIN_F0_{LEADERS[key]}"
    if str(R.KIT) not in sys.path:
        sys.path.insert(0, str(R.KIT))
    from ff9mapkit import archetypes
    spec = archetypes.ARCHETYPES.get(key) or archetypes.CREATURES.get(key)
    if not spec:
        raise R.ZoneError(f"nobody is called {name}: a party member, a name from `py -m ff9mapkit archetypes`, or a model (GEO_NPC_F0_BUC)")
    return spec["model"]


def measure(tokens):
    """(height, width) of each model standing, in world units. The game's two model files are opened once for all of them."""
    if str(R.KIT) not in sys.path:
        sys.path.insert(0, str(R.KIT))
    token, out, clips, bundle = "", [], None, None
    try:
        from ff9mapkit.models import anim, extract, preview
        for token in tokens:
            clips = clips or anim._load_env5(None)
            read = extract._collect(token, None, bundle=bundle)
            bundle = read["bundle"]
            points = [v for tri in preview._gather_triangles(preview._skinned_struct(token, bundle=bundle, env5=clips, collected=read)) for v in tri[:3]]
            across, up = [v[0] for v in points], [v[1] for v in points]
            out.append((max(up) - min(up), max(across) - min(across)))
    except Exception as e:                                      # noqa: BLE001 -- no install, no UnityPy, or no such model
        raise R.ZoneError(f"{token} cannot be read from the game: {type(e).__name__}: {e}") from None
    return out


def table(names):
    out, tokens = [], [model(n) for n in names]
    for name, token, (tall, wide) in zip(names, tokens, measure(tokens)):
        out.append(f"{name:<14} {token:<18} model {tall:4.0f} tall, {wide:4.0f} wide;  person about {SHOWN * tall:3.0f}" + (f"   ({SEEN[token]})" if token in SEEN else ""))
    return "\n".join([*out, "The model stands with arms and hat; in the game's pictures a person reads a tenth shorter: that number is for `person` in zone.toml, the size",
                      "table and people.py --tall. Doors: 90 more than the tallest `person` who walks through, and 70 more than the widest person",
                      "(Freya and Steiner, 311 and 305 here with their arms out, show 230 in the game, so theirs start at 300; for anybody else take the width above)."])
