"""What the rows of ONE field say about each other, and where they stand on its floor.

Two read-only views the Workspace's Inspector draws from. Both take the parsed field dict (and, when
there is one, the Blender scene's positions) and touch no Qt and no game install:

* :func:`connections` -- the rows a row is tied to: an NPC and the choice it opens, a prop and the NPC
  that holds it, a story flag and everything that sets or reads it, a cutscene and its cast and marks.
* :func:`sketch` -- every row with a floor position or a zone, in WORLD ``(x, z)``.

Neither one JUDGES anything. A name that matches no row of this field is simply not a link (a campaign
may declare the flag in another file), so nothing here can contradict Check.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

from . import forms

__all__ = ["Ref", "Mark", "row_label", "split_key", "row_named", "flag_row", "connections", "sketch", "bounds",
           "facing_vector", "facing_word", "floor_triangles"]


# ------------------------------------------------------------------------------------- names
def row_label(section, i, e) -> str:
    """What a list row is CALLED -- in the tree, as its form's title, and in a link to it. ONE owner,
    because there were two: the tree said "Sage" (and the breadcrumb, the tab and the Inspector after
    it) while the form titled itself with the row's storage key, "npc:0"."""
    if section == "surface":                        # no name (the build reads none): what it does
        return forms.surface_summary(e)
    if not isinstance(e, dict):                     # a malformed inline row (npc = ["x"]) still lists
        return f"#{i}"
    if section == "choice":
        return forms.choice_summary(e)
    if section == "sps":                           # effects have no name: label by template/base + id
        base = e.get("template") or (e.get("copy_from") or {}).get("sps") or "custom"
        return f"{base} ({e.get('id', '?')})"
    if section == "chest":                          # no name key: what is inside it
        return forms.chest_summary(e) or f"#{i}"
    if section == "prop":                           # the name is optional: then what it is
        return e.get("name") or e.get("prop") or f"#{i}"
    return e.get("name") or f"#{i}"


def split_key(key) -> tuple:
    """A tree key -> ``(section, index)``; a single section (``"cutscene"``) has index None."""
    section, sep, idx = str(key or "").partition(":")
    if sep and idx.lstrip("-").isdigit():
        return section, int(idx)
    return section, None


def _rows(data, section):
    """``(index, row)`` for every table row of a list section (a malformed inline row is skipped)."""
    lst = data.get(section) if isinstance(data, dict) else None
    if not isinstance(lst, list):
        return []
    return [(i, e) for i, e in enumerate(lst) if isinstance(e, dict)]


def row_named(data, section, name):
    """The index of the FIRST ``section`` row called ``name``, or None."""
    if not (isinstance(name, str) and name.strip()):
        return None
    for i, e in _rows(data, section):
        if e.get("name") == name:
            return i
    return None


def _is_index(ref) -> bool:
    if isinstance(ref, bool):
        return False
    return isinstance(ref, int) or (isinstance(ref, str) and ref.strip().lstrip("-").isdigit())


def flag_row(data, ref):
    """The index of the ``[[flag]]`` row a flag reference names -- by NAME, or by its save bit -- or None.
    None is not an error: a raw bit nobody named in this file, or a name another file declares."""
    if ref is None or isinstance(ref, bool):
        return None
    if _is_index(ref):
        n = int(ref)
        for k, r in _rows(data, "flag"):
            if _is_index(r.get("index")) and int(r["index"]) == n:
                return k
        return None
    if isinstance(ref, str) and ref.strip():
        return row_named(data, "flag", ref.strip())
    return None


# ------------------------------------------------------------------------------------- links
@dataclass(frozen=True)
class Ref:
    """One tie from a row to ANOTHER row of the same field, read from the first row's side."""
    verb: str            # the tie in the reader's words -- it leads the link: "held by", "sets"
    key: str             # the other row's tree key: "npc:2", "flag:0", or a single section ("cutscene")
    label: str           # the other row's name as the tree shows it ("" for a single section: the
    #                      shell owns those words)
    note: str = ""       # which part, when the row has several: "scene #1", "option 2"


_GATE = {"npc": ("appears", "shows", "hides"), "prop": ("appears", "shows", "hides"),
         "chest": ("appears", "shows", "hides"), "gateway": ("opens", "opens", "closes"),
         "event": ("fires", "arms", "disarms")}


def _coord_like(s) -> bool:
    """``"x, z"`` coordinates rather than a row's NAME (the cutscene builder takes either)."""
    parts = [p.strip() for p in str(s).split(",")]
    if len(parts) != 2:
        return False
    try:
        float(parts[0]), float(parts[1])
        return True
    except ValueError:
        return False


def _target_name(tgt):
    """A cutscene movement target that names a ROW (a marker or an NPC), or None for coordinates."""
    if not (isinstance(tgt, str) and tgt.strip()) or _coord_like(tgt):
        return None
    nm = tgt.strip()
    return nm[1:] if nm.startswith("@") else nm


def _edges(data) -> list:
    """Every tie in the field as ``(src, src_verb, dst, dst_verb, note)`` -- each read from both ends."""
    out, seen = [], set()

    def add(src, src_verb, dst, dst_verb, note=""):
        k = (src, src_verb, dst, note)
        if src != dst and k not in seen:
            seen.add(k)
            out.append((src, src_verb, dst, dst_verb, note))

    def flag(src, ref, src_verb, dst_verb, note=""):
        k = flag_row(data, ref)
        if k is not None:
            add(src, src_verb, f"flag:{k}", dst_verb, note)

    def pair_flag(v):
        return v[0] if isinstance(v, (list, tuple)) and v else None

    for section, (when, on, off) in _GATE.items():
        for i, e in _rows(data, section):
            key = f"{section}:{i}"
            flag(key, e.get("requires_flag"), f"{when} when set", f"when set, {on}")
            flag(key, e.get("requires_flag_clear"), f"{when} when clear", f"when set, {off}")
    for i, e in _rows(data, "event"):
        flag(f"event:{i}", pair_flag(e.get("set_flag")), "sets", "set by")
    for i, e in _rows(data, "chest"):
        flag(f"chest:{i}", e.get("flag"), "remembers it was opened in", "remembers the opening of")
    for i, e in _rows(data, "prop"):
        j = row_named(data, "npc", e.get("attach_to"))
        if j is not None:
            add(f"prop:{i}", "held by", f"npc:{j}", "holds")
    for i, ch in _rows(data, "choice"):
        key = f"choice:{i}"
        j = row_named(data, "npc", ch.get("npc"))
        if j is not None:
            add(key, "asked by talking to", f"npc:{j}", "opens the choice")
        opts = ch.get("options")
        for o, opt in enumerate(opts if isinstance(opts, list) else []):
            if not isinstance(opt, dict):
                continue
            n = f"option {o + 1}"
            flag(key, opt.get("requires_flag"), "an option shows when set", "when set, shows an option of", n)
            flag(key, opt.get("requires_flag_clear"), "an option shows when clear",
                 "when set, hides an option of", n)
            flag(key, pair_flag(opt.get("set_flag")), "an option sets", "set by an option of", n)
    blocks = forms.all_blocks(data.get("cutscene"))
    for k, b in enumerate(blocks):
        n = f"scene #{k}" if len(blocks) > 1 else ""        # 0-based, like the build's own messages
        flag("cutscene", b.get("requires_flag"), "plays when set", "when set, plays", n)
        flag("cutscene", b.get("requires_flag_clear"), "plays when clear", "when set, stops", n)
        flag("cutscene", b.get("flag"), "plays once, remembered in", "remembers the playing of", n)
        sets = b.get("set_flags")
        for d in (sets if isinstance(sets, list) else []):
            if isinstance(d, dict):
                flag("cutscene", d.get("flag"), "sets when it ends", "set at the end of", n)
        cast = b.get("actors")
        for a in (cast if isinstance(cast, list) else []):
            j = row_named(data, "npc", a)
            if j is not None:
                add("cutscene", "cast", f"npc:{j}", "in the cast of", n)
        steps = b.get("steps")
        for st in (steps if isinstance(steps, list) else []):
            if not isinstance(st, dict):
                continue
            flag("cutscene", pair_flag(st.get("set_flag")), "a step sets", "set by a step of", n)
            path = st.get("path")
            for tgt in [st.get("walk"), st.get("teleport")] + (path if isinstance(path, list) else []):
                nm = _target_name(tgt)
                if nm is None:
                    continue
                m = row_named(data, "marker", nm)             # the build's registry: a marker, then an NPC
                if m is not None:
                    add("cutscene", "moves someone to", f"marker:{m}", "a step moves someone here in", n)
                    continue
                j = row_named(data, "npc", nm)
                if j is not None:
                    add("cutscene", "moves someone to", f"npc:{j}", "a step moves someone to it in", n)
    startup = data.get("startup")
    sflags = startup.get("flags") if isinstance(startup, dict) else None
    for d in (sflags if isinstance(sflags, list) else []):
        if isinstance(d, dict):
            flag("startup", d.get("flag"), "sets on arrival", "set on arrival by")
    return out


def _label(data, key) -> str:
    section, idx = split_key(key)
    if idx is None:
        return ""
    lst = data.get(section)
    if isinstance(lst, list) and 0 <= idx < len(lst):
        return row_label(section, idx, lst[idx])
    return f"#{idx}"


def connections(data, key) -> list:
    """The rows of this field that ``key`` is tied to, as :class:`Ref` -- what it points at first, then
    what points at it. Empty for a row nothing refers to. Never raises on a hand-edited file."""
    if not isinstance(data, dict):
        return []
    try:
        edges = _edges(data)
    except Exception:                                   # noqa: BLE001 -- a shape nobody planned for
        return []
    out = [Ref(sv, dst, _label(data, dst), note) for (src, sv, dst, _dv, note) in edges if src == key]
    out += [Ref(dv, src, _label(data, src), note) for (src, _sv, dst, dv, note) in edges if dst == key]
    return out


# ------------------------------------------------------------------------------------- the floor
@dataclass(frozen=True)
class Mark:
    """One thing with a place on the floor: a point (``xz``) or a zone outline (``poly``)."""
    key: str             # the tree row that owns it ("npc:0"; "player" for the spawn and the arrivals)
    kind: str            # npc | prop | chest | marker | sps | spawn | arrival | gateway | event | choice | surface
    label: str
    xz: tuple = None
    poly: tuple = ()
    face: int = None     # the facing byte, where the row has one


_POINTS = ("npc", "prop", "chest", "marker", "sps")
_SCENE_POS = ("npc", "marker")                # the sections whose `pos` a Blender scene can own
_SCENE_ZONE = ("gateway", "event")


def _pt(v):
    if isinstance(v, (list, tuple)) and len(v) >= 2:
        try:
            return (float(v[0]), float(v[1]))
        except (TypeError, ValueError):
            return None
    return None


def _poly(v, least=3):
    if not isinstance(v, (list, tuple)):
        return ()
    pts = [_pt(p) for p in v]
    if any(p is None for p in pts):
        return ()
    if len(pts) >= 2 and pts[-1] == pts[-2]:           # the doubled last corner a stored quad carries
        pts = pts[:-1]
    return tuple(pts) if len(pts) >= least else ()


def _face(v):
    return int(v) % 256 if _is_index(v) else None


def sketch(data, scene_pos=None) -> list:
    """Every row with a place on the floor, as :class:`Mark`, in WORLD ``(x, z)`` -- zones first, so a
    caller that draws in order puts the things that stand ON them on top.

    ``scene_pos`` is ``{(section, name): spatial}`` from the Blender scene beside the field (plus
    ``("player", None): {...}``); it wins per key, as it does at build time."""
    if not isinstance(data, dict):
        return []
    scene_pos = scene_pos or {}
    out = []
    for i, e in _rows(data, "surface"):
        poly = _poly(e.get("zone"))
        if poly:
            out.append(Mark(f"surface:{i}", "surface", row_label("surface", i, e), poly=poly))
    for section in ("gateway", "event", "choice"):
        for i, e in _rows(data, section):
            zone = e.get("zone")
            if section in _SCENE_ZONE and e.get("name") and (section, e["name"]) in scene_pos:
                zone = scene_pos[(section, e["name"])]
            poly = _poly(zone, least=4)
            if poly:
                out.append(Mark(f"{section}:{i}", section, row_label(section, i, e), poly=poly))
    player = data.get("player") if isinstance(data.get("player"), dict) else {}
    scene_player = scene_pos.get(("player", None))
    if isinstance(scene_player, dict):
        player = {**player, **scene_player}
    arrivals = player.get("arrival")
    for r in (arrivals if isinstance(arrivals, list) else []):
        p = _pt(r.get("pos")) if isinstance(r, dict) else None
        if p is not None:
            out.append(Mark("player", "arrival", f"arrival {r.get('entrance', 0)}", xz=p,
                            face=_face(r.get("face"))))
    sp = _pt(player.get("spawn"))
    if sp is not None:
        out.append(Mark("player", "spawn", "spawn", xz=sp, face=_face(player.get("face"))))
    for section in _POINTS:
        for i, e in _rows(data, section):
            pos = e.get("pos")
            if section in _SCENE_POS and e.get("name") and (section, e["name"]) in scene_pos:
                pos = scene_pos[(section, e["name"])]
            p = _pt(pos)
            if p is not None:
                out.append(Mark(f"{section}:{i}", section, row_label(section, i, e), xz=p,
                                face=_face(e.get("face"))))
    return out


def bounds(marks, floor=()):
    """``(min_x, min_z, max_x, max_z)`` over every mark and floor triangle, or None when there is
    nothing to place."""
    xs, zs = [], []
    for m in marks:
        for p in (([m.xz] if m.xz is not None else []) + list(m.poly)):
            xs.append(p[0])
            zs.append(p[1])
    for tri in floor:
        for p in tri:
            xs.append(p[0])
            zs.append(p[1])
    if not xs:
        return None
    return (min(xs), min(zs), max(xs), max(zs))


# 0 = south, 64 = west, 128 = north, 192 = east: the game's own compass, clockwise seen from above.
_FACING_WORDS = ("south", "south-west", "west", "north-west", "north", "north-east", "east", "south-east")


def facing_vector(face) -> tuple:
    """A facing byte -> the unit ``(dx, dz)`` it looks along (south is -z, toward the camera)."""
    a = (int(face) % 256) / 256.0 * 2.0 * math.pi
    return (-math.sin(a), -math.cos(a))


def facing_word(face) -> str:
    """A facing byte in words, to the nearest of eight directions. WORLD directions: only on a camera
    that is not turned does south also mean "toward the viewer"."""
    return _FACING_WORDS[int(round((int(face) % 256) / 32.0)) % 8]


def floor_triangles(walkmesh, base_dir, extra_root=None) -> list:
    """The field's floor as world ``(x, z)`` triangles, read from its ``[walkmesh]`` table: an inline
    ``quad``, or the ``obj`` / ``bgi`` file beside the field. ``[]`` when the floor is framed from the
    camera (nothing to read without solving it) or the file cannot be read -- a sketch, never an error.

    A file is read only from under ``base_dir`` (or ``extra_root``, the extract cache), the build's own
    rule for a field file's asset paths."""
    wm = walkmesh if isinstance(walkmesh, dict) else {}
    try:
        if wm.get("bgi") or wm.get("obj"):
            from ..scene import bgi                     # lazy: only a field that ships a mesh pays
            ref = wm.get("bgi") or wm.get("obj")
            base = Path(base_dir).resolve()
            p = (base / str(ref)).resolve()
            roots = [base] + ([Path(extra_root).resolve()] if extra_root else [])
            if not any(p.is_relative_to(r) for r in roots):
                return []
            if wm.get("bgi"):
                mesh = bgi.BgiWalkmesh.from_bytes(p.read_bytes())
                wv = mesh.world_verts()
                return [tuple((float(wv[v][0]), float(wv[v][2])) for v in t.vtx) for t in mesh.tris]
            verts, faces, _floors = bgi.load_obj_floors(str(p))
            return [tuple((float(verts[v][0]), float(verts[v][2])) for v in f) for f in faces]
        quad = wm.get("quad")
        if isinstance(quad, (list, tuple)) and len(quad) == 4:
            c = [(float(q[0]), float(q[-1])) for q in quad]      # [x, z], or [x, y, z]
            return [(c[0], c[1], c[2]), (c[0], c[2], c[3])]
    except Exception:                                   # noqa: BLE001
        return []
    return []
