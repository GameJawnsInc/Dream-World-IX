"""The FORMATION of a battle -- where each enemy stands, read as the build will write it. Qt-free.

The Battle tab's formation view draws a forked battle from above: its own map as a floor plan, the party's
four spots, and the four enemy slots of the pattern being tuned, which the author drags to set
``[[scene.enemy]] pos``. Everything here is the model under that view:

* :func:`layout` -- the four slots of the shown pattern AS THE BUILD WILL WRITE THEM. It runs the build's own
  ``scene_data.apply_scene_edits`` over the fork's ``scene/dbfile0000.raw16.bytes`` and reads the result back,
  so ``monster_count`` composition, a slot's new ``type`` (grounded at slot 0's height), ``pos`` as ``[x, z]``
  or ``[x, y, z]``, ``y`` and ``rot`` all mean exactly what they mean in a build -- never a second copy of
  those rules. (Re-skins resolve against the install at build time; the view shows the donor's model.)
* the SPACE: one battle space, Memoria's own. ``btl_init`` stands an enemy at ``(Xpos, -Ypos, Zpos)`` and
  ``HonoluluBattleMain`` places the background at the origin unrotated, so a map vertex and an enemy share
  x and z. The party stands at z = -1560 (front row) / -1960 (back row), 632 apart in x
  (``btl_init.SetupBattlePlayer``); enemies typically at z 400 to 1000.
* :func:`stage_box` -- the square of that space the view shows, derived from the DOCUMENT (the stage, the
  party, the fork's own donor positions), never from where a drag currently is: a frame that followed the
  enemies would move under the author's cursor.
* :func:`build_map` -- the floor plan: the project's own geometry (``fbx.parse_fbx``) and PNGs from straight
  above, sky dropped, ceilings culled, framed exactly on the box, cached beside a JSON naming that box.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import NamedTuple

from . import cardart

PARTY_Z_FRONT, PARTY_Z_BACK = -1560, -1960       # btl_init.PLAYER_ORIGINAL_Z, and the back row's -400
PARTY_GAP = 632                                  # btl_init.SetupBattlePlayer: the x spacing of the party
STAGE = (-2400, 2400, -2400, 2400)               # x0, x1, z0, z1: the party's back row, the usual enemy band
_PAD = 600                                       # around a donor enemy placed outside the stage
MAP_SIZE = 480                                   # the floor plan PNG (square)
SNAP = 10                                        # a drag lands on a multiple of this many units
_RESKIN_KEYS = ("model", "model_scene", "model_type")


class Slot(NamedTuple):
    """One formation slot of the shown pattern, as built: ``active`` = it spawns (slot < monster_count)."""
    slot: int
    type_no: int
    x: int
    y: int
    z: int
    rot: int
    active: bool
    geo: "str | None"
    name: "str | None"


def party_spots(count: int = 4) -> list:
    """The party's x positions for ``count`` members (left to right as ``btl_init`` lays them out)."""
    left = (count - 1) * PARTY_GAP // 2
    return [left - i * PARTY_GAP for i in range(count)]


_STRT_RE = re.compile(r"^\[STRT=[^\]]*\]")


def mes_strings(mes_bytes: bytes) -> list:
    """The battle ``.mes`` strings in order (index = the AA_DATA name id: the enemy TYPE names first, then the
    attack names), the ``[STRT=..]`` prefix stripped."""
    out = []
    for chunk in mes_bytes.decode("utf-8", "replace").split("[ENDN]"):
        if chunk.strip():
            out.append(_STRT_RE.sub("", chunk).strip())
    return out


def _names(mes_bytes) -> list:
    return mes_strings(mes_bytes) if mes_bytes else []


def layout(raw16: bytes, scene_cfg: "dict | None", mes_bytes: bytes = b"") -> tuple:
    """``(slots, pattern, problem)``: the four :class:`Slot` of the pattern the view shows, the pattern's index,
    and why the edits could not be applied (then the slots are the fork's own, unedited) or None.

    The pattern: every pattern is the same once ``monster_count`` composes the fight (the build writes it to
    all), so 0; otherwise ``[scene] pattern`` -- the one the [[scene.enemy]] rows tune."""
    from .. import catalog
    from . import scene_codec, scene_data
    cfg = dict(scene_cfg or {})
    enemies = [{k: v for k, v in e.items() if k not in _RESKIN_KEYS}
               for e in (cfg.get("enemy") or []) if isinstance(e, dict)]
    cfg["enemy"] = enemies
    pattern = 0 if "monster_count" in cfg else int(cfg.get("pattern", 0) or 0)
    problem = None
    built = raw16
    try:
        built, _warns = scene_data.apply_scene_edits(raw16, cfg)
    except Exception as e:                           # noqa: BLE001 -- SceneEditError, or a bad value in a row
        problem = str(e)
    try:
        scene = scene_codec.parse_scene(built)
    except Exception as e:                           # noqa: BLE001 -- a truncated / foreign raw16
        return [], 0, f"the forked scene could not be read ({e})"
    if not scene.patterns:
        return [], 0, problem or "the scene has no formation patterns"
    pattern = min(max(pattern, 0), len(scene.patterns) - 1)
    pat = scene.patterns[pattern]
    names = _names(mes_bytes)
    out = []
    for s, put in enumerate(pat.puts[:4]):
        t = put.type_no
        geo = name = None
        if 0 <= t < len(scene.monsters):
            m = catalog.model(scene.monsters[t].geo)
            geo = m.name if m is not None else None
            name = names[t] if t < len(names) and names[t] else None
        out.append(Slot(s, t, put.x, put.y, put.z, put.rot, s < pat.monster_count, geo, name))
    return out, pattern, problem


def stage_box(raw16: "bytes | None") -> tuple:
    """The SQUARE ``(x0, x1, z0, z1)`` of battle space the view shows: :data:`STAGE`, grown to hold every enemy
    the fork's own scene places (any pattern) with room around it, then squared about its centre. From the
    document only -- see the module doc."""
    x0, x1, z0, z1 = STAGE
    if raw16:
        from . import scene_codec
        try:
            scene = scene_codec.parse_scene(raw16)
            for pat in scene.patterns:
                for put in pat.puts[:max(0, min(4, pat.monster_count))]:
                    x0, x1 = min(x0, put.x - _PAD), max(x1, put.x + _PAD)
                    z0, z1 = min(z0, put.z - _PAD), max(z1, put.z + _PAD)
        except Exception:                            # noqa: BLE001 -- an unparsable raw16: the stage alone
            pass
    w, h = x1 - x0, z1 - z0
    side = max(w, h)
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    return (round(cx - side / 2), round(cx + side / 2), round(cz - side / 2), round(cz + side / 2))


def to_unit(box, x, z) -> tuple:
    """Battle ``(x, z)`` -> ``(u, v)`` in 0..1 across the box, ``v`` DOWN (screen rows): +z is up the plan --
    toward the enemies, away from the party."""
    x0, x1, z0, z1 = box
    return (x - x0) / (x1 - x0), (z1 - z) / (z1 - z0)


def from_unit(box, u, v, snap: int = SNAP) -> tuple:
    """The inverse of :func:`to_unit`, clamped inside the box and snapped to ``snap`` units (an int pair)."""
    x0, x1, z0, z1 = box
    u, v = min(max(u, 0.0), 1.0), min(max(v, 0.0), 1.0)
    x = x0 + u * (x1 - x0)
    z = z1 - v * (z1 - z0)
    return int(round(x / snap) * snap), int(round(z / snap) * snap)


def with_pos(enemies: list, slot: int, x: int, z: int) -> tuple:
    """``(enemies, created)``: the [[scene.enemy]] list with slot ``slot`` moved to ``(x, z)`` -- its row's
    ``pos`` set (an ``[x, y, z]`` keeps its y), or a new ``{slot, pos}`` row when the slot had none. Mutates
    and returns the SAME list (the document's own), so the caller's dirty check sees it."""
    for e in enemies:
        if isinstance(e, dict) and e.get("slot") == slot:
            pos = e.get("pos")
            e["pos"] = [x, pos[1], z] if isinstance(pos, list) and len(pos) == 3 else [x, z]
            return enemies, False
    enemies.append({"slot": slot, "pos": [x, z]})
    return enemies, True


# --------------------------------------------------------------------------------------- the floor plan ---
def map_paths(toml) -> "tuple | None":
    """``(png, json)`` cache paths of a project's floor plan as its inputs stand now, or None (no geometry)."""
    card = cardart.project_card_path(toml)
    if card is None:
        return None
    stem = card.name.replace("proj_", "plan_", 1).rsplit(".", 1)[0]
    return card.parent / f"{stem}.png", card.parent / f"{stem}.json"


def cached_map(toml) -> "tuple | None":
    """``(png path, box)`` if the floor plan for the project's CURRENT inputs is cached, else None."""
    try:
        paths = map_paths(toml)
    except OSError:
        return None
    if paths is None or not paths[0].is_file() or not paths[1].is_file():
        return None
    try:
        box = tuple(json.loads(paths[1].read_text(encoding="utf-8"))["box"])
    except (OSError, ValueError, KeyError):
        return None
    return str(paths[0]), box


def render_map(groups, textures, box, size: int = MAP_SIZE):
    """The floor plan image: ``groups`` from straight above, the sky dropped and back faces culled (a ceiling
    seen from above is its back), framed EXACTLY on ``box`` -- pixel (u*size, v*size) is :func:`to_unit`."""
    from ..models import preview
    x0, x1, z0, z1 = box
    struct = cardart.bbg_struct([g for g in groups if g["name"] != cardart._SKY] or groups, textures)
    # pitch 90 maps struct (x, y, z) to screen (x, -z): the fit box is in that rotated space
    return preview.render_model(struct, size=size, yaw=0.0, pitch=90.0, shade=False, margin=0.0,
                                cull_back=True, fit=(x0, x1, -z1, -z0))


def build_map(toml, ctx: "dict | None" = None) -> "str | None":
    """The cached floor plan PNG of a battle project (rendered on a miss), or None (no geometry). Its JSON
    sidecar names the box, so the view maps it without re-reading anything."""
    from PIL import Image
    from . import fbx as _fbx
    hit = cached_map(toml)
    if hit:
        return hit[0]
    got = cardart._project_inputs(toml)
    paths = map_paths(toml)
    if got is None or paths is None:
        return None
    _bm, fbx, pngs, raw16 = got
    groups = _fbx.parse_fbx(fbx.read_text(encoding="utf-8", errors="replace"))
    if not groups:
        return None
    by_stem = {p.stem: p for p in pngs}
    textures = {}
    for stem in {s["texture"] for g in groups for s in g["submeshes"] if s["texture"]}:
        if stem in by_stem:
            try:
                textures[stem] = Image.open(by_stem[stem]).convert("RGBA")
            except OSError:
                pass
    box = stage_box(raw16.read_bytes() if raw16 is not None else None)
    img = render_map(groups, textures, box)
    png, side = paths
    prefix = png.name.rsplit("_", 2)[0] + "_"         # plan_<path hash>_: this project's older plans
    for old in list(png.parent.glob(prefix + "*.png")) + list(png.parent.glob(prefix + "*.json")):
        if old not in (png, side):
            try:
                old.unlink()
            except OSError:
                pass
    side.parent.mkdir(parents=True, exist_ok=True)
    side.write_text(json.dumps({"box": list(box)}), encoding="utf-8")
    return cardart._save(img, png)
