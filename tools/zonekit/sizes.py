"""How tall and wide the people of a zone are, read off the game's own models.

Highgale's rooms are built for a person 530 tall: Freya and Steiner, measured in walk frames of twelve rooms
(studies/aerie-campaign/artpass/people.py). Another cast has another size (Vivi is under 400, Quina wider than a door
of 300), and doors, rails, seats, eaves and the width of a way all come from it. So ask before the first ground plan.

A model stands here in the first frame of its own standing pose. Against the game's frames that is good to about a tenth.
"""
from __future__ import annotations

import sys

from . import registry as R

# who leads -> the end of the model's name (GEO_MAIN_F0_...)
LEADERS = {"zidane": "ZDN", "vivi": "VIV", "garnet": "GRN", "dagger": "GRN", "steiner": "STN", "freya": "FRJ", "quina": "KUI",
           "eiko": "EIK", "amarant": "SLM"}
SEEN = {"GEO_MAIN_F0_FRJ": "510 to 552 in the game's frames", "GEO_MAIN_F0_STN": "498 to 530 in the game's frames"}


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
        out.append(f"{name:<14} {token:<18} {tall:4.0f} tall  {wide:4.0f} wide" + (f"   ({SEEN[token]})" if token in SEEN else ""))
    return "\n".join([*out, "Read off the models as they stand, arms and hats included; good to about a tenth. Doors want 90 more than the tallest and 70 more than",
                      "the widest who walk through them. people.py --tall T --wide W stands a person of that size in the picture."])
