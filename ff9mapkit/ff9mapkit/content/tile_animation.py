"""``[[tile_animation]]`` -- a painted patch of the background that moves: a flag in the wind, a turning wheel, a fire.

FF9's own drawn motion is a flip-book. A scene ``ANIMATION`` is a list of overlays; each tick the engine shows one and
hides the others (``FieldMap.BgAnimationService``). Nothing bends: every pose is its own painted patch. This block ships
the author's pictures as overlays with one ANIMATION over them, and starts it with the three ops the game's looping
animations are started with, and nothing else::

    RunTileAnimation(a, start)     0x5F  arm it at a picture (alone it never steps: BgAnimationService wants Loop)
    SetTileAnimationFlags(a, 16)   0x64  16 = loop
    SetTileAnimationSpeed(a, 128)  0x61  256 = a picture a tick (30 a second), 128 = 15 a second

THE OPS ARE THE GAME'S, read from every stock room (``studies/drawn-motion/census.py``): 239 of its 482 loops send exactly
these three in this order, another 108 send 0x60 for 0x5F with the same effect, 443 start in Main_Init, 376 on picture 0,
and none goes back and forth. THE RATE IS ONLY THE COMMONEST ONE: stock's flags run at 64 to 144, four of ten at 128, with
4 to 8 pictures (a windsock has 14). Alexandria's flags change speed as they fly; this block holds one rate.

Engine facts this rests on (Memoria v2026.11.09):

* THE SCRIPT STARTS IT, NOT THE ``.bgx``. ``FieldMap.BG_init`` runs after the ``.bgx`` is read and puts every animation
  back to SingleFrame at rate 256, so a ``Loop`` / ``FrameRate`` written there does nothing.
* EVERY PICTURE LOADS VISIBLE (a ``.bgx`` cannot say otherwise), and the service hides all but one the first time it
  steps the animation. No hide op is needed: Main_Init starts it before the field fades in.
* A BATTLE'S RETURN RELOADS THE SCENE and runs Main_Reinit, not Main_Init, so the same ops go there as well.
* THE INDEX IS A BYTE: overlay 256 would replace overlay 0, the whole picture. The build counts a novel scene's overlays.

A picture named twice in ``images`` is one overlay shown twice, as a stock frame list may name an overlay twice.

A DOOR IS THE SAME PICTURES PLAYED ONCE. A row that a ``[[mechanism]]`` names (``anim = [{ name = "gate" }]``) is not
started here: the mechanism plays it when it is pulled and draws its resting picture on every entry. Those rows get the
highest animation numbers, because the service skips every higher-numbered animation on the tick a play-once one ends.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..eb import opcodes
from . import layer_motion as _layer_motion

RUN_TILE_ANIMATION = 0x5F            # (anim, start picture)
SET_TILE_ANIMATION_SPEED = 0x61      # (anim, rate i16)
SET_TILE_ANIMATION_FLAGS = 0x64      # (anim, flags: only 16 and 32 are taken)
LOOP = 16
STOCK_RATE = 128                     # the rate stock's loops use most; its flags run at 64 to 144
MIN_RATE, MAX_RATE = 1, 256
MAX_OVERLAYS = 256                   # BGOVERLAY_DEF.indnum and BGANIMFRAME_DEF.target are bytes
KEYS = ("name", "images", "position", "size", "z", "rate", "start", "shader", "camera") + _layer_motion.KEYS


@dataclass(frozen=True)
class TileAnimation:
    """One resolved row: ``art`` its distinct pictures in order (one overlay each), ``frames`` the picture shown at each
    step as an index into ``art``."""
    name: str
    art: tuple
    frames: tuple
    position: tuple
    size: tuple
    z: int
    rate: int = STOCK_RATE
    start: int = 0
    shader: str | None = None
    camera: int = 0
    once: bool = False                   # a [[mechanism]] plays it: no loop, nothing started on entry

    def rows(self) -> list:
        """The pictures as ``[[layers]]`` rows: they are ordinary overlays, laid out and checked as any other."""
        out = []
        for image in self.art:
            row = {"image": image, "position": list(self.position), "size": list(self.size), "z": self.z,
                   "camera": self.camera}
            if self.shader:
                row["shader"] = self.shader
            out.append(row)
        return out

    def targets(self, overlay_base: int) -> list:
        """The ANIMATION block's overlay list, its first picture being overlay ``overlay_base``."""
        return [overlay_base + f for f in self.frames]

    def ops(self, anim_id: int) -> bytes:
        """The three ops that start it (Main_Init and the after-battle handler); none for a mechanism's own."""
        if self.once:
            return b""
        return (opcodes.encode(RUN_TILE_ANIMATION, anim_id, self.start)
                + opcodes.encode(SET_TILE_ANIMATION_FLAGS, anim_id, LOOP)
                + opcodes.encode(SET_TILE_ANIMATION_SPEED, anim_id, self.rate))


def _int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _pair(v, low: int) -> bool:
    return isinstance(v, (list, tuple)) and len(v) == 2 and all(_int(n) and n >= low for n in v)


def played_by_mechanism(raw: dict) -> dict:
    """``{animation name: mechanism name}``: the rows a ``[[mechanism]]`` plays. Never raises on a malformed table."""
    out = {}
    rows = raw.get("mechanism")
    for m in rows if isinstance(rows, list) else []:
        anims = m.get("anim") if isinstance(m, dict) else None
        for a in anims if isinstance(anims, list) else []:
            if isinstance(a, dict) and isinstance(a.get("name"), str):
                out.setdefault(a["name"], m.get("name"))
    return out


def row_problems(row, i: int) -> list:
    """What is wrong with one row, from the row alone (the files are the build's to look for)."""
    where = f"[[tile_animation]] #{i + 1}"
    if not isinstance(row, dict):
        return [f"{where}: must be a table"]
    p = []
    if not isinstance(row.get("name"), str) or not row["name"].strip():
        p.append(f"{where}: needs a `name`")
    else:
        where = f"[[tile_animation]] {row['name']!r}"
    extra = sorted(set(row) - set(KEYS))
    if extra:
        p.append(f"{where}: unknown key(s) {', '.join(extra)} (it takes {', '.join(KEYS)})")
    images = row.get("images")
    if not isinstance(images, list) or len(images) < 2 or not all(isinstance(s, str) and s for s in images):
        p.append(f"{where}: images = the pictures in the order they show, two or more PNG paths")
        images = None
    elif len(images) > MAX_OVERLAYS:
        p.append(f"{where}: {len(images)} pictures -- {MAX_OVERLAYS} at most (the start picture is one byte)")
    if not _pair(row.get("position"), -32768):
        p.append(f"{where}: position = [x, y], the patch's top-left corner in canvas px")
    if not _pair(row.get("size"), 1):
        p.append(f"{where}: size = [w, h] in canvas px (each PNG is that size x4); every picture shares it")
    if not _int(row.get("z")):
        p.append(f"{where}: z = its depth, as in [[layers]] (smaller = nearer the camera)")
    rate = row.get("rate", STOCK_RATE)
    if not _int(rate) or not MIN_RATE <= rate <= MAX_RATE:
        p.append(f"{where}: rate = {rate!r} -- {MIN_RATE} to {MAX_RATE} (256 = a new picture every tick, "
                 f"{STOCK_RATE} = every second tick, the rate the game uses most)")
    start = row.get("start", 0)
    if not _int(start) or start < 0 or (images is not None and start >= len(images)):
        p.append(f"{where}: start = {start!r} -- the picture it begins on, 0 to "
                 f"{len(images) - 1 if images else 'the last'} (the engine reads past the list unchecked and throws)")
    if "shader" in row and not (isinstance(row["shader"], str) and row["shader"]):
        p.append(f"{where}: shader = a shader name, as in [[layers]]")
    if not _int(row.get("camera", 0)) or row.get("camera", 0) < 0:
        p.append(f"{where}: camera = the camera that shows it (0 = the first)")
    return p + _layer_motion.row_problems(row, where)


def problems(raw: dict) -> list:
    """Every offline problem with the ``[[tile_animation]]`` rows, and with where they are used."""
    rows = raw.get("tile_animation")
    if rows is None:
        return []
    if not isinstance(rows, list):
        return ["[[tile_animation]] must be an array of tables ([[tile_animation]] rows)"]
    if not rows:
        return []
    out, names, played = [], set(), played_by_mechanism(raw)
    for i, row in enumerate(rows):
        out += row_problems(row, i)
        name = row.get("name") if isinstance(row, dict) else None
        if isinstance(name, str):
            loop_only = [k for k in ("rate", "start") if k in row] if name in played else []
            if loop_only:
                out.append(f"[[tile_animation]] {name!r}: {' and '.join(loop_only)} -- [[mechanism]] {played[name]!r} "
                           f"plays it once, so its speed and its pictures are set there (anim = [{{ name = {name!r}, "
                           f"speed = 128, range = [first, last] }}])")
            if name in names:
                out.append(f"[[tile_animation]] {name!r}: two rows share the name")
            names.add(name)
    field = raw.get("field") if isinstance(raw.get("field"), dict) else {}
    host = ("a verbatim fork" if "verbatim_eb" in raw else "a --native fork" if field.get("bgs")
            else "a BG-borrow field" if field.get("borrow_bg") else None)
    if host:
        out.append(f"[[tile_animation]] is for a field that ships its own [[layers]] art -- {host} draws the game's "
                   f"scene, with the game's animations in it")
    return out


def resolve(raw: dict) -> list:
    """The rows as :class:`TileAnimation`: the loops in order, then the ones a ``[[mechanism]]`` plays (rule: a door's
    last tick costs every higher-numbered animation a tick, so a door comes last). Animation ids are their positions; the
    overlays follow the ``[[layers]]`` (``build.tile_animation_layout``). Raises ValueError on a bad row (a build that
    skipped validate)."""
    bad = problems(raw)
    if bad:
        raise ValueError("; ".join(bad))
    out, played = [], played_by_mechanism(raw)
    for row in sorted(raw.get("tile_animation") or [], key=lambda r: r["name"] in played):       # stable
        art = tuple(dict.fromkeys(row["images"]))
        out.append(TileAnimation(
            name=row["name"], art=art, frames=tuple(art.index(s) for s in row["images"]),
            position=tuple(row["position"]), size=tuple(row["size"]), z=row["z"], rate=row.get("rate", STOCK_RATE),
            start=row.get("start", 0), shader=row.get("shader"), camera=row.get("camera", 0),
            once=row["name"] in played))
    return out
