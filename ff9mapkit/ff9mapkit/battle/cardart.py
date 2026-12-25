"""Battle card art -- the pictures the Fork-a-battle card pickers show. Pure worker logic, Qt-free.

Two kinds of card, both ``CARD_W`` x ``CARD_H`` RGBA PNGs on a transparent ground:

* a **background card** (``BBG_B013``): the real battle map's own meshes and textures through the model
  software renderer (:func:`ff9mapkit.models.preview.render_model`), looked down into from above with the
  near walls cut away (``cull_back``). A battle map is an ENCLOSURE seen from inside; rendered like a model
  it shows the backs of its walls, upside down -- FF9 model space is Y-down and a BBG's verts are Y-up, so
  the verts are flipped first. Measured on the owner's install: 0.1-0.5 s a map once p0data2 is loaded.
* a **scene card** (``EF_R007``): that scene's background card (Memoria's ``MapModel``, baked as
  :data:`ff9mapkit._scenedb.MAP_MODEL`) with the enemy types it can field drawn along the bottom --
  their ordinary model previews (:func:`ff9mapkit.models.thumbcache.build_model_thumb`, the Models tab's
  own cache). A scene with no background in the table still gets its enemies; one with neither is a miss.

Cards are cached under ``provision.cache_dir()/battlecards`` (per-user, gitignored: rendered from the
user's own install, so SE-derived art that never lands in a project). ``ctx`` is a plain dict the ONE
worker thread keeps between builds -- the loaded p0data2 environment and its indexes -- so a browse pays
the ~1.3 s load once. Every builder returns the PNG path or None (no install / not found / nothing to draw).
"""
from __future__ import annotations

import re
import time
from pathlib import Path
from typing import NamedTuple

from .. import provision

CARD_W, CARD_H = 360, 240             # the cache PNG; the pickers scale it down
VERSION = 3                           # bump when the look changes: old cards are simply never read again
SCENE_VERSION = 4                     # scene + project cards (v4: enemies stand where the formation puts them)
_RENDER = 360                         # the square render the background card is cropped out of
_PITCH = 30.0                         # degrees: looking down into the arena (with the near walls culled)
_ENEMY_MAX = 128                      # the largest an enemy is drawn on a scene card (px)

_RAW16_RX = re.compile(r"battlescene/evt_battle_([^/]+)/dbfile0000\.raw16", re.I)
_TEX_RX = re.compile(r"battlemap_all/(bbg_[a-z]\d+)/", re.I)


# ---------------------------------------------------------------------------------- the baked tables ---
def _scenedb():
    from .. import _scenedb
    return _scenedb


def _bbg_number(name: str) -> int:
    digits = name[5:]
    return int(digits) if digits.isdigit() else 0


def scene_names() -> list:
    """Every battle scene as the name Fork takes (``EF_R007``: the ``BSC_`` table key minus its prefix)."""
    return sorted(k[4:] for k in _scenedb().SCENES)


def forkable_scene_names() -> list:
    """The scenes Fork can take: the ones Memoria's ``MapModel`` names a background for. Measured against the
    owner's install, exactly these 562 of the 856 scene ids ship a scene folder (the other 294 are id-table
    leftovers with nothing on disc), so this is the install's own list without reading it."""
    return sorted(k[4:] for k in _scenedb().MAP_MODEL)


def scene_id(scene: str):
    """The encounter id of a scene name (``EF_R007`` -> 67), or None."""
    return _scenedb().SCENES.get("BSC_" + scene.upper())


def scene_background(scene: str):
    """The ``BBG_B<n>`` the engine loads for a scene (Memoria's ``MapModel``), or None when it names none."""
    return _scenedb().MAP_MODEL.get("BSC_" + scene.upper())


def background_names() -> list:
    """Every battle background some scene loads, in number order (the baked table -- no install read)."""
    return sorted(set(_scenedb().MAP_MODEL.values()), key=_bbg_number)


def scenes_by_background() -> dict:
    """``{BBG_B<n>: [scene name, ...]}`` -- the inverse of :func:`scene_background`."""
    out: dict = {}
    for key, bbg in _scenedb().MAP_MODEL.items():
        out.setdefault(bbg, []).append(key[4:])
    return {k: sorted(v) for k, v in out.items()}


# ---------------------------------------------------------------------------------------- the cache ---
def cache_dir() -> Path:
    return provision.cache_dir() / "battlecards"


def bbg_card_path(bbg: str) -> Path:
    return cache_dir() / f"bbg_{bbg.upper()}_v{VERSION}.png"


def scene_card_path(scene: str) -> Path:
    return cache_dir() / f"scene_{scene.upper()}_v{SCENE_VERSION}.png"


def cached_bbg_card(bbg: str):
    """The cached background card's path if the disk has it (one stat), else None."""
    p = bbg_card_path(bbg)
    return str(p) if p.is_file() else None


def cached_scene_card(scene: str):
    """The cached scene card's path if the disk has it (one stat), else None."""
    p = scene_card_path(scene)
    return str(p) if p.is_file() else None


def _save(img, out: Path) -> str:
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp.png")
    img.save(tmp, "PNG", optimize=True)
    tmp.replace(out)
    return str(out)


# --------------------------------------------------------------------------------- the install side ---
def _env(ctx: dict):
    """The loaded p0data2 environment and its indexes (built once per ``ctx``)."""
    if "env2" not in ctx:
        from . import extract
        ctx["env2"] = extract._unitypy().load(str(extract._p0data2(None)))
        tex: dict = {}
        raw16: dict = {}
        for o in ctx["env2"].objects:
            c = (getattr(o, "container", None) or "")
            if not c:
                continue
            m = _RAW16_RX.search(c)
            if m:
                raw16[m.group(1).upper()] = o
            elif o.type.name == "Texture2D":
                m = _TEX_RX.search(c)
                if m:
                    tex.setdefault(m.group(1).upper(), []).append(o)
        ctx["tex"], ctx["raw16"] = tex, raw16
    return ctx["env2"]


def _bbg_textures(ctx: dict, bbg: str, names) -> dict:
    want = set(names)
    out = {}
    for o in ctx["tex"].get(bbg.upper(), []):
        d = o.read()
        if d.m_Name in want and d.m_Name not in out:
            out[d.m_Name] = d.image
    return out


# ------------------------------------------------------------------------------------- the renders ---
def bbg_struct(groups, textures) -> dict:
    """``read_bbg`` groups -> the model struct :func:`~ff9mapkit.models.preview.render_model` draws, with every
    vert's Y flipped (a BBG is Y-up; the renderer's model space is FF9's Y-down)."""
    stems = sorted({s["texture"] for g in groups for s in g["submeshes"] if s["texture"]})
    meshes = []
    for g in groups:
        subs = [{"material_idx": stems.index(s["texture"]) if s["texture"] else None, "tris": s["tris"]}
                for s in g["submeshes"]]
        meshes.append({"verts": [(v[0], -v[1], v[2]) for v in g["verts"]], "uvs": g["uvs"],
                       "normals": None, "submeshes": subs})
    return {"meshes": meshes, "materials": [{"texture": t} for t in stems], "textures": dict(textures)}


def fit_card(img):
    """Crop ``img`` to what it drew and centre it, aspect kept, in a ``CARD_W`` x ``CARD_H`` transparent card."""
    from PIL import Image
    card = Image.new("RGBA", (CARD_W, CARD_H), (0, 0, 0, 0))
    box = img.getchannel("A").getbbox()
    if box is None:
        return card
    art = img.crop(box)
    k = min(CARD_W / art.width, CARD_H / art.height)
    art = art.resize((max(1, round(art.width * k)), max(1, round(art.height * k))), Image.LANCZOS)
    card.alpha_composite(art, ((CARD_W - art.width) // 2, (CARD_H - art.height) // 2))
    return card


_SKY, _GROUND = "Group_8", "Group_2"          # fbx.GROUP_ATTR: Group_8 is the SKY dome, Group_2 the GROUND


def arena_fit(groups):
    """The framing box for a background card: the ARENA's (every group but the sky), padded a little, so a
    huge sky dome (Alexandria's B005/B006) cannot shrink the arena to a speck -- the sky still draws, as a
    backdrop clipped at the card's edges. None (frame the whole map) when there is no sky, or the arena is
    the bare ground alone: Red Rose's B007 framed on its ground is a featureless pink square."""
    from ..models import preview
    arena = [g for g in groups if g["name"] != _SKY]
    if not arena or len(arena) == len(groups) or all(g["name"] == _GROUND for g in arena):
        return None
    box = preview.projected_bounds(bbg_struct(arena, {}), yaw=0.0, pitch=_PITCH)
    if box is None:
        return None
    minx, maxx, miny, maxy = box
    pad = 0.05 * max(maxx - minx, maxy - miny)
    return (minx - pad, maxx + pad, miny - pad, maxy + pad)


def render_bbg_card(groups, textures):
    """A background card image from ``read_bbg`` groups + their textures (pure: no install, no cache)."""
    from ..models import preview
    img = preview.render_model(bbg_struct(groups, textures), size=_RENDER, yaw=0.0, pitch=_PITCH,
                               shade=False, margin=0.02, cull_back=True, fit=arena_fit(groups))
    return fit_card(img)


_STAGE_RISE = 1500                    # battle units of wall kept above the stage's back edge on a scene card
_ENEMY_TALL = 900                     # battle units an enemy picture stands (a Goblin is about this tall)


def stage_fit(box, pitch: float = _PITCH):
    """The render ``fit`` box (rotated space) for a scene card that looks at the formation ``box``
    ``(x0, x1, z0, z1)`` from the party's side: its floor, and ``_STAGE_RISE`` of wall above its back edge,
    widened to the card's aspect about its centre -- so the square render crops EXACTLY to the card."""
    from ..models import preview
    x0, x1, z0, z1 = box
    R = preview._mat_mul(preview._rot_x(pitch), preview._rot_y(0.0))
    pts = [(x, 0.0, z) for x in (x0, x1) for z in (z0, z1)] + [(x, -_STAGE_RISE, z1) for x in (x0, x1)]
    rp = [preview._mat_vec(R, p) for p in pts]
    minx, maxx = min(p[0] for p in rp), max(p[0] for p in rp)
    miny, maxy = min(p[1] for p in rp), max(p[1] for p in rp)
    w, h = maxx - minx, maxy - miny
    want = CARD_W / CARD_H
    if w / h < want:
        cx, w = (minx + maxx) / 2, h * want
        minx, maxx = cx - w / 2, cx + w / 2
    else:
        cy, h = (miny + maxy) / 2, w / want
        miny, maxy = cy - h / 2, cy + h / 2
    return minx, maxx, miny, maxy


def stage_point(fit, x, y, z, pitch: float = _PITCH):
    """Battle ``(x, y, z)`` (y = the scene's Ypos: 0 on the ground) -> pixel ``(px, py)`` on a card rendered
    with :func:`render_stage_card`'s framing. render_model's own fit arithmetic, then the crop."""
    from ..models import preview
    R = preview._mat_mul(preview._rot_x(pitch), preview._rot_y(0.0))
    rx, ry, _rz = preview._mat_vec(R, (x, y, z))   # bbg_struct flips the mesh to y-down: Ypos is that y
    minx, maxx, miny, maxy = fit
    span = max(maxx - minx, maxy - miny)
    scale = _RENDER / span
    offx = (_RENDER - (maxx - minx) * scale) / 2 - minx * scale
    offy = (_RENDER - (maxy - miny) * scale) / 2 - miny * scale
    return rx * scale + offx, ry * scale + offy - (_RENDER - CARD_H) / 2


def render_stage_card(groups, textures, box, placements):
    """A scene card that shows the FORMATION: the map from the party's side framed on ``box`` (see
    :func:`stage_fit`), each of ``placements`` -- ``(x, y, z, picture)`` -- standing where the scene puts it,
    the farthest drawn first. Pure: no install, no cache. None when there is nothing at all to draw."""
    from PIL import Image
    from ..models import preview
    fit = stage_fit(box)
    card = Image.new("RGBA", (CARD_W, CARD_H), (0, 0, 0, 0))
    if groups:
        img = preview.render_model(bbg_struct(groups, textures), size=_RENDER, yaw=0.0, pitch=_PITCH,
                                   shade=False, margin=0.0, cull_back=True, fit=fit)
        top = (_RENDER - CARD_H) // 2
        card.alpha_composite(img.crop((0, top, CARD_W, top + CARD_H)))
    drew = card.getchannel("A").getbbox() is not None
    k = abs(stage_point(fit, 0, 0, 0)[1] - stage_point(fit, 0, -_ENEMY_TALL, 0)[1])
    side = max(24, min(_ENEMY_MAX, round(k)))
    for x, y, z, pic in sorted(placements, key=lambda p: -p[2]):
        if pic is None:
            continue
        px, py = stage_point(fit, x, y, z)
        card.alpha_composite(fit_square(pic.convert("RGBA"), side),
                             (round(px - side / 2), round(py - side)))
        drew = True
    return card if drew else None


def formation_placements(slots, ctx) -> list:
    """``(x, y, z, picture)`` for each ACTIVE :class:`~ff9mapkit.battle.formation.Slot` with a model."""
    return [(s.x, s.y, s.z, _enemy_preview(s.geo, ctx)) for s in slots if s.active and s.geo]


def largest_pattern(raw16: bytes) -> int:
    """The pattern a stock scene card shows: the one fielding the most enemies (the first, on a tie)."""
    from . import scene_codec
    pats = scene_codec.parse_scene(raw16).patterns
    return max(range(len(pats)), key=lambda i: (pats[i].monster_count, -i)) if pats else 0


def fit_square(img, size):
    """``img`` cropped to what it drew, scaled to fit ``size`` x ``size``, standing on the bottom edge."""
    from PIL import Image
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    box = img.getchannel("A").getbbox()
    if box is None:
        return out
    art = img.crop(box)
    k = min(size / art.width, size / art.height)
    art = art.resize((max(1, round(art.width * k)), max(1, round(art.height * k))), Image.LANCZOS)
    out.alpha_composite(art, ((size - art.width) // 2, size - art.height))
    return out


# ------------------------------------------------------------------------------------ the builders ---
def build_bbg_card(bbg: str, ctx: "dict | None" = None):
    """The cached background card for ``bbg`` (rendered from the install on a miss), or None."""
    bbg = bbg.upper()
    hit = cached_bbg_card(bbg)
    if hit:
        return hit
    ctx = ctx if ctx is not None else {}
    from . import extract
    try:
        groups, _env2, _b = extract.read_bbg(bbg, env=_env(ctx))
    except ValueError:                               # no such map in this install
        return None
    stems = {s["texture"] for g in groups for s in g["submeshes"] if s["texture"]}
    img = render_bbg_card(groups, _bbg_textures(ctx, bbg, stems))
    if img.getchannel("A").getbbox() is None:
        return None
    return _save(img, bbg_card_path(bbg))


def _enemy_preview(geo: str, ctx: dict):
    """A model preview image for ``geo`` through the Models tab's own cache, or None. One retry: the Models
    tab's worker may be writing the same preview this instant (both write via one tmp name)."""
    from PIL import Image
    from ..models.thumbcache import build_model_thumb
    mctx = ctx.setdefault("models", {})
    for attempt in (0, 1):
        try:
            png = build_model_thumb(geo, mctx)
            return Image.open(png).convert("RGBA") if png else None
        except Exception:                            # noqa: BLE001 -- a racing write, or no geometry on disc
            if attempt:
                return None
            time.sleep(0.2)
    return None


def build_scene_card(scene: str, ctx: "dict | None" = None):
    """The cached scene card for ``scene`` (composed from the install on a miss), or None."""
    from PIL import Image  # noqa: F401 -- unused here, kept so a missing Pillow fails up front like its siblings
    scene = scene.upper()
    hit = cached_scene_card(scene)
    if hit:
        return hit
    ctx = ctx if ctx is not None else {}
    _env(ctx)
    from . import extract, formation
    groups, textures = [], {}
    bbg = scene_background(scene)
    if bbg:
        try:
            groups, _env2, _b = extract.read_bbg(bbg, env=_env(ctx))
        except ValueError:                           # no such map in this install: the enemies alone
            groups = []
        stems = {s["texture"] for g in groups for s in g["submeshes"] if s["texture"]}
        textures = _bbg_textures(ctx, bbg, stems) if groups else {}
    raw16, slots = None, []
    obj = ctx["raw16"].get(scene)
    if obj is not None:
        from ..extract import _raw_bytes
        try:
            raw16 = _raw_bytes(obj.read())
            slots, _p, _e = formation.layout(raw16, {"pattern": largest_pattern(raw16)})
        except Exception:                            # noqa: BLE001 -- an unparsable raw16: the map alone
            raw16, slots = None, []
    img = render_stage_card(groups, textures, formation.stage_box(raw16), formation_placements(slots, ctx))
    if img is None:
        return None
    return _save(img, scene_card_path(scene))


# ------------------------------------------------------------------------- the pickers' catalogs ---
# What each card is LISTED UNDER, says and is found by. Places come from the battle-location census
# (``battle.locate``: which real fields fight each scene, joined to the region catalog) -- never guessed
# from a scene's name code (its own docstring's rule). Without the census (no install, or not built yet)
# a card is listed under its name code instead ("EF_…"), which is all a name honestly says.
WORLD_MAP = "World map"
NOT_IN_A_FIELD = "Not fought in a field"
NO_SCENE = "No scene uses it"


class CardEntry(NamedTuple):
    """One card: ``name`` is what Fork takes (``EF_R007`` / ``BBG_B013``); ``places`` the groups it is listed
    under; ``caption`` its second line; ``summary`` the picker's info line; ``search`` the lowercase haystack."""
    name: str
    places: tuple
    caption: str
    summary: str
    search: str


def _code_group(name: str) -> str:
    return name.split("_", 1)[0] + "_…"


def _scene_facts(bm, sid):
    """``(place names in story order, monster names, classification)`` for one scene id from a BattleMap."""
    if bm is None or sid is None:
        return (), (), None
    firsts: dict = {}
    for fid, _kind in bm.scene_sites.get(sid, []):
        arc = bm.field_arc.get(fid)
        place = bm.arcs.get(arc, {}).get("name") if arc else None
        if place:
            firsts[place] = min(firsts.get(place, fid), fid)
    rec = bm.names.get(sid) or {}
    pool = (rec.get("names") or {})
    names = tuple(n for n in (pool.get("us") or next(iter(pool.values()), None) or []) if n)
    return tuple(sorted(firsts, key=firsts.get)), names, bm.classification.get(sid)


def _first_field(bm, sid) -> int:
    sites = bm.scene_sites.get(sid, []) if bm is not None and sid is not None else []
    return min((fid for fid, _k in sites), default=1 << 30)


def _short(names, most=2) -> str:
    names = list(dict.fromkeys(names))
    return ", ".join(names[:most]) + ("…" if len(names) > most else "")


def scene_of(value) -> "str | None":
    """The forkable scene a form box names -- an encounter id (``67`` / ``"67"``) or a scene name (``EF_R007``,
    ``BSC_`` prefix optional, any case) -> ``"EF_R007"``; None for a blank box or a scene this game's table
    lacks."""
    if value is None or isinstance(value, bool):
        return None
    text = str(value).strip()
    if not text:
        return None
    names = forkable_scene_names()
    if text.lstrip("-").isdigit():
        n = int(text)
        return next((s for s in names if scene_id(s) == n), None)
    text = text.upper()
    text = text[4:] if text.startswith("BSC_") else text
    return text if text in set(names) else None


def scene_summary(bm, name: str) -> str:
    """One line for a scene card's caption: who it fields and where it is fought (from the census ``bm``), or
    just its background when the census is not built."""
    sid = scene_id(name)
    places, names, _cls = _scene_facts(bm, sid)
    bits = [name]
    if names:
        bits.append(_short(names, most=3))
    if places:
        bits.append("fought in " + _short(places, most=2))
    elif bm is not None:
        bits.append("not fought in a field")
    if len(bits) == 1:
        bits.append(f"background {scene_background(name) or '?'}")
    return " · ".join(bits)


def type_names(bm, sid) -> list:
    """A scene's enemy display names INDEXED BY TYPE (``None`` for a dead slot, ``[]`` without the census)."""
    rec = (bm.names.get(sid) if bm is not None and sid is not None else None) or {}
    pool = rec.get("names") or {}
    return list(pool.get("us") or next(iter(pool.values()), None) or [])


def scene_types(raw16: bytes, names=()) -> list:
    """``[(type_no, geo name or None, display name or None)]`` for every enemy TYPE a scene carries -- what a
    re-skin's ``model_type`` indexes (pure: parses raw16)."""
    from .. import catalog
    from . import scene_codec
    out = []
    for t, mon in enumerate(scene_codec.parse_scene(raw16).monsters):
        m = catalog.model(mon.geo)
        out.append((t, m.name if m is not None else None, names[t] if t < len(names) and names[t] else None))
    return out


def donor_types(scene: str, ctx: dict) -> list:
    """:func:`scene_types` for a REAL scene in the install (the re-skin donor), its names from the census when
    it is cached. Raises ValueError for a scene the install lacks. Install-gated; loads p0data2 once per
    ``ctx`` -- call off the GUI thread."""
    from ..extract import _raw_bytes
    from . import locate
    _env(ctx)
    obj = ctx["raw16"].get(scene.upper())
    if obj is None:
        raise ValueError(f"no battle scene {scene!r} in this install")
    return scene_types(_raw_bytes(obj.read()), type_names(locate.cached_map(), scene_id(scene)))


def scene_entries(bm=None) -> list:
    """Every forkable battle scene as a :class:`CardEntry`, given the location census ``bm`` (None: name
    codes only)."""
    out = []
    for name in forkable_scene_names():
        sid = scene_id(name)
        bbg = scene_background(name)
        places, names, cls = _scene_facts(bm, sid)
        if bm is None:
            groups = (_code_group(name),)
        elif places:
            groups = places
        else:
            groups = (WORLD_MAP if cls == "overworld" else NOT_IN_A_FIELD,)
        bits = [f"{name}  ·  scene {sid}"]
        if names:
            bits.append(", ".join(dict.fromkeys(names)))
        if places:
            bits.append("fought in " + ", ".join(places))
        bits.append(f"background {bbg}" if bbg else "no background in the table")
        caption = _short(names) if names else (bbg or "")
        hay = " ".join([name, str(sid), bbg or "", *names, *places]).lower()
        out.append(CardEntry(name, groups, caption, "  ·  ".join(bits), hay))
    return out


def bbg_entries(bm=None, extra=()) -> list:
    """Every battle background (the baked table's, plus ``extra`` names -- the install's own list, when it
    was read) as a :class:`CardEntry`, listed under every place a scene using it is fought."""
    users = scenes_by_background()
    out = []
    for bbg in sorted(set(background_names()) | {e.upper() for e in extra}, key=_bbg_number):
        scenes = users.get(bbg, [])
        places: dict = {}
        world = False
        monsters = []
        for sc in scenes:
            sid = scene_id(sc)
            ps, names, cls = _scene_facts(bm, sid)
            for p in ps:
                places.setdefault(p, _first_field(bm, sid))
            world = world or cls == "overworld"
            monsters += names
        ordered = tuple(sorted(places, key=places.get))
        if not scenes:
            groups = (NO_SCENE,)
        elif bm is None:
            groups = tuple(dict.fromkeys(_code_group(s) for s in scenes))
        else:
            groups = ordered + ((WORLD_MAP,) if world else ())
            groups = groups or (NOT_IN_A_FIELD,)
        n = len(scenes)
        if ordered:
            caption = ordered[0] + (f" +{len(ordered) - 1}" if len(ordered) > 1 else "")
        else:
            caption = f"{n} scene{'' if n == 1 else 's'}" if n else "unused"
        bits = [bbg, f"used by {n} scene{'' if n == 1 else 's'}" + (f": {', '.join(scenes[:6])}"
                                                                     + ("…" if n > 6 else "") if n else "")]
        if ordered:
            bits.append("fought in " + ", ".join(ordered))
        if monsters:
            bits.append(_short(monsters, 4))
        hay = " ".join([bbg, *scenes, *ordered, *monsters]).lower()
        out.append(CardEntry(bbg, groups, caption, "  ·  ".join(bits), hay))
    return out


def groups_of(entries, bm=None) -> list:
    """``[(group, count)]`` in a reading order: places in story order (their first field id), then the world
    map, then the leftovers; name codes (no census) alphabetically."""
    counts: dict = {}
    for e in entries:
        for g in e.places:
            counts[g] = counts.get(g, 0) + 1
    tail = {WORLD_MAP: 1, NOT_IN_A_FIELD: 2, NO_SCENE: 3}
    if bm is None:
        order = {g: (tail.get(g, 0), g) for g in counts}
    else:
        first: dict = {}
        for name in forkable_scene_names():
            sid = scene_id(name)
            places, _n, _c = _scene_facts(bm, sid)
            for p in places:
                first[p] = min(first.get(p, 1 << 30), _first_field(bm, sid))
        order = {g: (tail.get(g, 0), first.get(g, 1 << 30), g) for g in counts}
    return [(g, counts[g]) for g in sorted(counts, key=order.get)]


# ------------------------------------------------------------------- a battle.toml project's own card ---
# The Battle tab's preview of the battle being EDITED: the project's own geometry (its <bbg>.fbx, read back
# by fbx.parse_fbx -- so Blender edits show) with its own image#.png textures (so repaints show), and the
# enemies of its forked scene (scene/dbfile0000.raw16.bytes) standing in front. Offline but for the enemy
# previews (the Models tab's cache). Keyed by the project's path AND every input's size + mtime, so a
# re-export or a repaint is simply a new card; the stale ones of the same project are pruned on write.
_DONOR_RX = re.compile(r"donor scene (\S+) \(id (\d+)\)")


def donor_of(project_dir) -> "dict | None":
    """``{"donor": "EF_R007", "donor_id": 67, "src_bbg": "BBG_B013"}`` for a forked battle project, or None.

    Read from ``[battlemap] source_scene`` of ``battle.toml``, else from ``scene/donor.json`` (``battle-import --fork-scene``
    writes both), else from the header comment that ``battle-import`` has always written (``donor scene EF_R007 (id 67)``)
    in ``battle.toml`` or the ``.bak`` copies a Workspace save keeps of its comments -- so forks made before the sidecar
    existed are found too. ``src_bbg`` may be absent on those."""
    import json
    import tomllib
    d = Path(project_dir)
    try:
        said = tomllib.loads((d / "battle.toml").read_text(encoding="utf-8"))["battlemap"]
        if name := scene_of(said.get("source_scene")):
            return {"donor": name, "donor_id": scene_id(name), "src_bbg": str(said.get("source_map") or "")}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    side = d / "scene" / "donor.json"
    if side.is_file():
        try:
            got = json.loads(side.read_text(encoding="utf-8"))
            if isinstance(got, dict) and got.get("donor"):
                return got
        except (OSError, ValueError):
            pass
    for p in [d / "battle.toml", *sorted(d.glob("battle.toml.bak*"))]:
        try:
            m = _DONOR_RX.search(p.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        if m:
            return {"donor": m.group(1).upper(), "donor_id": int(m.group(2))}
    return None


def _project_inputs(toml) -> "tuple | None":
    """``(battlemap dict, fbx path, [png paths], raw16 path or None)`` for a battle.toml, or None when it
    cannot be read or has no geometry file."""
    import tomllib
    toml = Path(toml)
    try:
        with open(toml, "rb") as fh:
            data = tomllib.load(fh)
    except (OSError, ValueError):
        return None
    bm = data.get("battlemap") if isinstance(data.get("battlemap"), dict) else {}
    from ..campaignbattles import files_of
    at = files_of(toml) or toml.parent               # its campaign may keep the map and the scene files elsewhere
    fbx = at / str(bm.get("fbx") or f"{bm.get('bbg', '')}.fbx")
    if not fbx.is_file():
        return None
    raw16 = at / "scene" / "dbfile0000.raw16.bytes"
    return bm, fbx, sorted(at.glob("*.png")), (raw16 if raw16.is_file() else None)


def project_card_path(toml) -> "Path | None":
    """The cache path of a project's card as its inputs stand NOW (a stat per input), or None (no geometry)."""
    import hashlib
    got = _project_inputs(toml)
    if got is None:
        return None
    _bm, fbx, pngs, raw16 = got
    h = hashlib.sha1(str(Path(toml).resolve()).encode("utf-8")).hexdigest()[:12]
    stamp = hashlib.sha1()
    for p in [Path(toml), fbx, *pngs, *([raw16] if raw16 else [])]:
        st = p.stat()
        stamp.update(f"{p.name}:{st.st_size}:{st.st_mtime_ns};".encode("utf-8"))
    return cache_dir() / f"proj_{h}_{stamp.hexdigest()[:12]}_v{SCENE_VERSION}.png"


def cached_project_card(toml):
    """The project's card path if the disk has it for its CURRENT inputs, else None."""
    try:
        p = project_card_path(toml)
    except OSError:
        return None
    return str(p) if p is not None and p.is_file() else None


def _toml_scene(toml) -> dict:
    """The battle.toml's ``[scene]`` table ({} when unreadable: the card then shows the fork's own formation)."""
    import tomllib
    try:
        return tomllib.loads(Path(toml).read_text(encoding="utf-8")).get("scene") or {}
    except (OSError, ValueError):
        return {}


def build_project_card(toml, ctx: "dict | None" = None):
    """The card of the battle a battle.toml builds -- its own map + its forked scene's enemies -- or None."""
    from PIL import Image
    from . import fbx as _fbx
    hit = cached_project_card(toml)
    if hit:
        return hit
    got = _project_inputs(toml)
    if got is None:
        return None
    _bm, fbx, pngs, raw16 = got
    out = project_card_path(toml)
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
    from . import formation
    raw, slots = None, []
    if raw16 is not None:
        ctx = ctx if ctx is not None else {}
        try:
            raw = raw16.read_bytes()
            slots, _p, _e = formation.layout(raw, _toml_scene(toml))      # the formation AS THIS FILE BUILDS IT
        except Exception:                            # noqa: BLE001 -- an unparsable raw16: the map alone
            raw, slots = None, []
    img = render_stage_card(groups, textures, formation.stage_box(raw), formation_placements(slots, ctx or {}))
    if img is None:
        return None
    for old in cache_dir().glob(out.name.rsplit("_", 2)[0] + "_*.png"):   # proj_<path hash>_*: older inputs
        if old != out:
            try:
                old.unlink()
            except OSError:
                pass
    return _save(img, out)
