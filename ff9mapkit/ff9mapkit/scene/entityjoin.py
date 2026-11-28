"""The two-file split's ONE entity join: a ``field.toml`` content list (the logic) with its ``scene.toml``
twin (the spatial half the Blender add-on writes). Pure stdlib and vendored into the add-on, so the build
and Blender's Import Field pair rows the same way: what Blender re-creates is what the build ships.

A scene row finds its field row by ONE key:

* ``row = <i>`` -- the field row at index ``i`` of the same list. This is how the add-on carries a row the
  field.toml left UNNAMED, such as every ``[[gateway]]`` ``ff9mapkit import`` writes: with no name there
  is nothing else to join by, and the user-owned field.toml is never rewritten to add one.
* ``name`` -- the field row(s) with that name (a scene row without ``row``).
* neither -- a LEGACY scene (an add-on before 0.9.32 wrote imported gateways with no key at all). When the
  scene list carries no ``row`` anywhere and its keyless rows are exactly as many as the field's unnamed
  rows, they pair in order: that is an untouched round trip, whose order the add-on kept. Any other count
  pairs nothing (the rows append, as before), so a Blender-side delete fails loudly rather than shifting
  every later door's destination by one.

The matched scene row's keys win per key (it supplies pos/zone, the field row the logic); ``row`` itself
never reaches the merged row. Field rows keep their order and come first; scene rows that joined nothing
are appended after them (entities placed in Blender that have no logic yet).
"""

from __future__ import annotations

#: the content lists the split joins (logic in the field.toml, position/zone in the scene.toml)
ENTITY_LISTS = ("npc", "gateway", "event", "marker")


def row_key(entity):
    """A scene row's ``row`` join key (an int >= 0), or None when it has none."""
    r = entity.get("row") if isinstance(entity, dict) else None
    return r if isinstance(r, int) and not isinstance(r, bool) and r >= 0 else None


def _strip(entity):
    return {k: v for k, v in entity.items() if k != "row"}


def merge_entities(base_list, scene_list):
    """Join a field.toml entity list with its scene.toml twin (see the module docstring). Returns new
    dicts: each field row updated with its scene row's keys (scene wins per key), then the scene rows that
    joined nothing."""
    base = [b for b in (base_list or []) if isinstance(b, dict)]
    scene = [s for s in (scene_list or []) if isinstance(s, dict)]
    by_row, by_name, keyless = {}, {}, []
    for s in scene:
        r = row_key(s)
        if r is not None:
            by_row[r] = s                       # a repeated key: the last wins (as names always have)
        elif s.get("name") is not None:
            by_name[s["name"]] = s
        else:
            keyless.append(s)
    legacy = {}
    unnamed = [i for i, b in enumerate(base) if b.get("name") is None]
    if keyless and not any("row" in s for s in scene) and len(keyless) == len(unnamed):
        legacy = dict(zip(unnamed, keyless))
    out, used = [], set()
    for i, b in enumerate(base):
        nm = b.get("name")
        if i in by_row:
            s, key = by_row[i], ("row", i)
        elif nm is not None and nm in by_name:
            s, key = by_name[nm], ("name", nm)
        elif i in legacy:
            s, key = legacy[i], ("legacy", i)
        else:
            out.append(dict(b))
            continue
        out.append({**b, **_strip(s)})
        used.add(key)
    for s in scene:                            # entities placed in Blender, no logic yet
        r = row_key(s)
        if r is not None:
            key = ("row", r)
        elif s.get("name") is not None:
            key = ("name", s["name"])
        else:
            key = next((("legacy", i) for i, ls in legacy.items() if ls is s), None)
        if key not in used:
            out.append(_strip(s))
    return out
