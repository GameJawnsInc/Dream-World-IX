"""Rows that stand too close: two solid things on one floor whose collision reaches overlap.

THE ENGINE RULE. A moving actor is stopped by another object when their centres are closer than the
sum of their reaches, ``4 * collRad`` each (EventCollision.cs; ``collRad`` is the second argument of
``SetObjectLogicalSize``). Closer than that, a walk that reaches either one stops dead, and nothing
passes between them.

THE REACHES, read off a built script (each object's ``SetObjectLogicalSize``), not assumed:

* the player -- 96 (the field template's player sets ``collRad`` 24; ``scene.cam.OBJECT_COLLISION_W``);
* an ``[[npc]]`` or a solid ``[[prop]]`` -- its MODEL's own size, from the same per-model table the
  injector uses (``content.npc._npc_object_params``): 56 for the common ``(14, 14, 22)`` -- Vivi,
  the moogles, a bare NPC, most props -- and more for a bigger rig (``GEO_NPC_F0_BAR`` 80). A kit NPC
  is built from scratch, NOT as a player clone, so it does NOT reach 96: two of them jam under 112,
  an NPC and the player under 152 (the "two characters jam under 192" figure is the player's twice);
* a ``[[chest]]`` -- 160 (``SetObjectLogicalSize(1, 40, 45)``, the real chest's box).

ONE OWNER. ``build.lint_logic`` (the Check button) and the Workspace's Inspector -- each row's card
and the room map's rings -- all read :func:`crowded`, so a pair is never flagged in one place and
clean in another.

NEVER TOGETHER. A pair is not reported when the two can never be on the floor at the same time:

* opposite appearance gates on ONE flag (``requires_flag = F`` on one, ``requires_flag_clear = F`` on
  the other) -- the before/after pair that stands on one spot;
* NPC beat windows (``scenario_min`` inclusive, ``scenario_max`` exclusive) that do not overlap;
* two placements of the player (the spawn and the arrivals -- the player is at ONE of them);
* an ``[[npc]]`` with ``hidden = true`` and a placement of the player: the row starts out of view and stops nobody
  (``SetObjectFlags(14)``), and the player stands on the spawn only while the room loads, before a scene can show it;
* two windowed NPCs on the SAME spot: that is a rotating cast, whose overlaps
  ``build._lint_rotating_cast`` already reports in its own words.

A ``[[behavior.unit]]`` with ``pooled = true`` is not on the floor until it is spawned, so its NPC row's
``pos`` is no place at all and it is left out. Anything else -- two different flags, a gate and no
gate, a window that cannot be read -- may be together, so it is reported (a false alarm costs a look;
a missed jam costs a playtest).

THE DONOR'S OWN. A fork's ``[[object]]`` rows are the donor field's NPCs and props carried as their own
script (``content.object``): they stand where that script puts them, which the import records under
``[[object.instances]]`` (``x``/``z``, when it could read them), and they take the room THAT script's
``SetObjectLogicalSize`` gives them -- read from the carried ``bin`` when the caller names the folder
(``base``), else the common size. They count against everything the author places; two of them are
never reported against each other -- that is the donor's own layout, and nothing here can move it.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

from . import blockmodel as _blockmodel
from . import flags as _flags
from .content import npc as _npc
from .content.chest import CHEST_LOGICAL_SIZE, SET_OBJECT_LOGICAL_SIZE
from .scene import cam as _cam

PLAYER_REACH = float(_cam.OBJECT_COLLISION_W)               # 96: the template player's collRad 24
CHEST_REACH = 4.0 * float(CHEST_LOGICAL_SIZE[1])             # 160: collRad 40
SOLID_SECTIONS = ("npc", "prop", "chest")


@dataclass(frozen=True)
class Stander:
    """One solid thing on the floor."""
    key: str                         # the tree row that owns it ("npc:0"; "player" for the spawn and arrivals)
    label: str                       # how a sentence names it
    xz: tuple
    reach: float                     # its collision reach, world units
    gate: tuple = None               # (flag, must_be_set) or None
    window: object = None            # (lo, hi) beat window, half-open; None = always; "?" = unreadable
    player: bool = False             # the spawn or an arrival
    hidden: bool = False             # an [[npc]] that starts out of view (``hidden = true``)
    row: object = field(default=None, compare=False, repr=False)   # the row dict it came from
    stock: bool = False              # the donor's own: a carried [[object]], which nothing here moves


@dataclass(frozen=True)
class Crowd:
    """Two standers closer than their reaches allow."""
    a: Stander
    b: Stander
    apart: float                     # centre to centre
    need: float                      # a.reach + b.reach

    def other(self, row):
        """The stander on the far side from ``row`` (a row dict, by identity), or None."""
        if self.a.row is row:
            return self.b
        if self.b.row is row:
            return self.a
        return None


def _pt(v):
    if isinstance(v, (list, tuple)) and len(v) >= 2:
        try:
            x, z = float(v[0]), float(v[1])
        except (TypeError, ValueError):
            return None
        if math.isfinite(x) and math.isfinite(z):
            return (x, z)
    return None


#: the keys blockmodel._resolve reads for a row's model, per kind -- and no other: the field schema's harvest
#: counts every key a lint stage reads, so a key read off the wrong kind of row would enter its vocabulary
_REACH_KEYS = {"npc": ("archetype", "preset", "model"), "prop": ("prop", "model")}
_reach_memo: dict = {}


def reach(section: str, row: dict) -> float:
    """The collision reach, world units, of one ``[[npc]]`` / ``[[prop]]`` / ``[[chest]]`` row -- what its
    built ``SetObjectLogicalSize`` will say. A model that cannot be resolved (a half-typed name, a
    composite prop) takes the injector's own fallback, the common ``(14, 14, 22)``.

    Remembered per distinct model: the build's resolver also looks up a named model's gestures, about
    20 ms each, and the Inspector asks for every row of a field on every card."""
    if section == "chest":
        return CHEST_REACH
    key = (section,) + tuple(repr(row.get(k)) for k in _REACH_KEYS[section])
    hit = _reach_memo.get(key)
    if hit is None:
        if len(_reach_memo) > 512:                     # a name typed a letter at a time leaves a trail
            _reach_memo.clear()
        hit = _reach_memo[key] = _reach(section, row)
    return hit


def _reach(section: str, row: dict) -> float:
    try:
        model = _blockmodel.resolve_block_model(row, kind=section, strict=False).model
    except Exception:                                  # noqa: BLE001 -- an unreadable row takes the fallback
        model = None
    try:
        size = _npc._npc_object_params(model, None)[2] if model is not None else _npc.DEFAULT_LOGICAL_SIZE
    except (TypeError, ValueError):
        size = _npc.DEFAULT_LOGICAL_SIZE
    return 4.0 * float(size[1])


def _flag_names(raw) -> dict:
    """``{name: index}`` from the field's own ``[[flag]]`` rows -- so a gate written as a name and one
    written as its number compare equal, as they do once the build has resolved them. Names are keyed
    the way the build matches them (``flags._norm``: case and spacing do not count)."""
    out = {}
    for r in raw.get("flag", []) or []:
        if isinstance(r, dict) and isinstance(r.get("name"), str):
            idx = r.get("index")
            if isinstance(idx, int) and not isinstance(idx, bool):
                out[_flags._norm(r["name"])] = idx
            elif isinstance(idx, str) and idx.strip().isdigit():
                out[_flags._norm(r["name"])] = int(idx)
    return out


def _flag(v, names):
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, str):
        s = v.strip()
        if s.isdigit():
            return int(s)
        key = _flags._norm(s)
        return names.get(key, key or None)
    return None


def _gate(row, names):
    """``(flag, must_be_set)`` -- the same precedence as ``build._gate_of`` (requires_flag first)."""
    for key, need in (("requires_flag", True), ("requires_flag_clear", False)):
        if key in row:
            f = _flag(row[key], names)
            return (f, need) if f is not None else None
    return None


def _window(row):
    """``(lo, hi)`` of an NPC's beat window (either end may be open), None when it has none, and
    ``"?"`` when a bound cannot be read (treated as "may be together")."""
    lo, hi = row.get("scenario_min"), row.get("scenario_max")
    if lo is None and hi is None:
        return None
    try:
        def res(v):
            if v is None:
                return None
            return _flags.resolve_scenario(v) if isinstance(v, str) else int(v)
        return (res(lo), res(hi))
    except (ValueError, KeyError, TypeError):
        return "?"


def _pooled(raw) -> set:
    """NPC names a ``[[behavior.unit]]`` spawns on request (``pooled = true``): not on the floor at load."""
    beh = raw.get("behavior")
    units = beh.get("unit") if isinstance(beh, dict) else None
    return {u.get("npc") for u in (units if isinstance(units, list) else [])
            if isinstance(u, dict) and u.get("pooled") and isinstance(u.get("npc"), str)}


def _label(section, i, row):
    name = row.get("name") if isinstance(row.get("name"), str) and row.get("name").strip() else None
    if section == "npc":
        return f"NPC '{name}'" if name else f"NPC #{i}"
    if section == "prop":
        return f"prop '{name}'" if name else f"prop #{i}"
    return f"chest #{i}"


def _solid_rows(raw, scene_pos):
    """``(section, i, row, xz)`` of every ``[[npc]]`` / ``[[prop]]`` / ``[[chest]]`` that takes room on the
    floor at load -- THE one place that decides which rows are solid (:func:`standers`, :func:`placed_solids`)."""
    pooled = _pooled(raw)
    for section in SOLID_SECTIONS:
        for i, row in enumerate(raw.get(section, []) or []):
            if not isinstance(row, dict):
                continue
            if section == "prop" and (row.get("attach_to") is not None or row.get("collision") is False):
                continue                     # a held prop rides its carrier; a walk-through prop takes no room
            if section == "npc" and row.get("name") in pooled:
                continue                     # spawned on request: its pos is not a place it stands at load
            pos = row.get("pos")
            if section == "npc" and row.get("name") and ("npc", row["name"]) in scene_pos:
                pos = scene_pos[("npc", row["name"])]
            xz = _pt(pos)
            if xz is not None:
                yield section, i, row, xz


CARRIED_KINDS = ("npc", "prop")
_carried_memo: dict = {}


def carried_rows(raw):
    """``(i, row, instance, (x, z))`` for every placed instance of a carried ``[[object]]`` (the donor's NPCs and
    props) whose spot the import could read -- THE one place that decides which carried objects stand where."""
    rows = raw.get("object") if isinstance(raw, dict) else None
    for i, row in enumerate(rows if isinstance(rows, list) else []):
        if not isinstance(row, dict) or row.get("kind") not in CARRIED_KINDS:
            continue
        insts = row.get("instances")
        for inst in (insts if isinstance(insts, list) else []):
            xz = _pt((inst.get("x"), inst.get("z"))) if isinstance(inst, dict) else None
            if xz is not None:
                yield i, row, inst, xz


def carried_label(row) -> str:
    """How a sentence names a carried object: the donor's NPC or prop, by its entry in the donor's script."""
    word = "NPC" if row.get("kind") == "npc" else "prop"
    idx = row.get("donor_idx")
    return f"the donor's {word} (entry {idx})" if idx is not None else f"the donor's {word}"


def carried_reach(row, base=None) -> float:
    """The collision reach of a carried object: what its OWN script's last ``SetObjectLogicalSize`` in its init
    (tag 0) gives it, read from the ``bin`` under ``base`` (the field's folder -- the build's containment rule:
    a ref that resolves outside it is not read). The common ``(14, 14, 22)`` when it cannot be read."""
    fallback = 4.0 * float(_npc.DEFAULT_LOGICAL_SIZE[1])
    ref = row.get("bin")
    if base is None or not isinstance(ref, str) or not ref:
        return fallback
    try:
        root = Path(base).resolve()
        p = (root / ref).resolve()
        if not p.is_relative_to(root):
            return fallback
        key = (str(p), p.stat().st_mtime)
    except (OSError, ValueError):
        return fallback
    hit = _carried_memo.get(key)
    if hit is None:
        if len(_carried_memo) > 256:
            _carried_memo.clear()
        hit = _carried_memo[key] = _read_reach(p) or fallback
    return hit


def _read_reach(path):
    from .content.object import entry_blob_funcs            # lazy: the .eb reader, only for a carried field
    from .eb.disasm import iter_code
    try:
        blob = path.read_bytes()
        size = None
        for tag, start, end in entry_blob_funcs(blob):
            if tag != 0:
                continue
            for ins in iter_code(blob, start, end):
                if (ins.op == SET_OBJECT_LOGICAL_SIZE and len(ins.args) >= 2
                        and not any(ins.arg_is_expr[:2]) and isinstance(ins.args[1], int)):
                    size = ins.args[1]
        return 4.0 * float(size) if size else None
    except Exception:                                  # noqa: BLE001 -- an unreadable script takes the fallback
        return None


def placed_solids(raw, sections=("prop", "chest")) -> list:
    """``[(key, label, (x, z))]`` of the solid rows of ``sections`` -- where they stand, WITHOUT resolving a
    model (the Cutscene stage's cheap per-keystroke lane marks the props and chests a walk must clear)."""
    if not isinstance(raw, dict):
        return []
    return [(f"{s}:{i}", _label(s, i, row), xz) for s, i, row, xz in _solid_rows(raw, {}) if s in sections]


def standers(raw, scene_pos=None, base=None) -> list:
    """Every solid thing a field places on its floor. ``scene_pos`` is the Workspace's
    ``{(section, name): spatial}`` overlay of the Blender scene beside the field (``build._merge_scene``
    already folded it into ``raw`` at build time); it moves an NPC by name and the player's keys, as
    ``editor.fieldrefs.sketch`` draws them. ``base``: the field's folder, where a carried object's script is
    read for its size (:func:`carried_reach`)."""
    if not isinstance(raw, dict):
        return []
    scene_pos = scene_pos or {}
    names = _flag_names(raw)
    out = []
    for section, i, row, xz in _solid_rows(raw, scene_pos):
        out.append(Stander(f"{section}:{i}", _label(section, i, row), xz, reach(section, row),
                           gate=_gate(row, names), window=_window(row) if section == "npc" else None,
                           hidden=section == "npc" and bool(row.get("hidden")), row=row))
    for i, row, inst, xz in carried_rows(raw):          # the donor's own, carried as their script
        out.append(Stander(f"object:{i}", carried_label(row), xz, carried_reach(row, base), row=inst,
                           stock=True))
    player = raw.get("player") if isinstance(raw.get("player"), dict) else {}
    scene_player = scene_pos.get(("player", None))
    merged = {**player, **scene_player} if isinstance(scene_player, dict) else player
    sp = _pt(merged.get("spawn"))
    if sp is not None:
        out.append(Stander("player", "the player's spawn", sp, PLAYER_REACH, player=True, row=player))
    arrivals = merged.get("arrival")
    for r in (arrivals if isinstance(arrivals, list) else []):
        xz = _pt(r.get("pos")) if isinstance(r, dict) else None
        if xz is not None:
            out.append(Stander("player", f"the player's arrival from entrance {r.get('entrance', 0)}", xz,
                               PLAYER_REACH, player=True, row=r))
    return out


def never_together(a: Stander, b: Stander) -> bool:
    """Whether ``a`` and ``b`` can never be on the floor at the same time (see the module note)."""
    if a.player and (b.player or b.hidden) or b.player and a.hidden:
        return True
    if a.gate and b.gate and a.gate[0] == b.gate[0] and a.gate[1] != b.gate[1]:
        return True
    wa, wb = a.window, b.window
    if isinstance(wa, tuple) and isinstance(wb, tuple):
        lo_a = wa[0] if wa[0] is not None else -math.inf
        hi_a = wa[1] if wa[1] is not None else math.inf
        lo_b = wb[0] if wb[0] is not None else -math.inf
        hi_b = wb[1] if wb[1] is not None else math.inf
        if not (lo_b < hi_a and lo_a < hi_b):             # half-open windows that never meet
            return True
    return False


def _rotating_cast(a: Stander, b: Stander) -> bool:
    """Two windowed NPCs on one spot: ``build._lint_rotating_cast`` owns that pair (same rounding)."""
    return (a.window is not None and b.window is not None
            and (round(a.xz[0]), round(a.xz[1])) == (round(b.xz[0]), round(b.xz[1])))


def crowded(raw, scene_pos=None, base=None) -> list:
    """Every pair of :func:`standers` closer than their reaches allow and able to be there together,
    tightest first -- never two of the donor's own (that layout is the donor's, and nothing here moves it)."""
    st = standers(raw, scene_pos, base)
    out = []
    for i in range(len(st)):
        for j in range(i + 1, len(st)):
            a, b = st[i], st[j]
            if a.stock and b.stock:
                continue
            need = a.reach + b.reach
            apart = math.hypot(a.xz[0] - b.xz[0], a.xz[1] - b.xz[1])
            if apart >= need or never_together(a, b) or _rotating_cast(a, b):
                continue
            out.append(Crowd(a, b, apart, need))
    out.sort(key=lambda c: (c.apart / c.need, c.a.key, c.b.key))
    return out


def guide(raw, key, scene_pos=None, base=None):
    """What a drag guide needs for the row ``key`` -- a :class:`Stander` key (``"npc:3"``), or ``"player"``
    for the spawn: ``(reach, others)``, the room the row takes up and every OTHER stander it can be on the
    floor with, as ``[(label, x, z, reach)]``. A pair the guide rings is a pair :func:`crowded` reports once
    the row is dropped there (two windowed NPCs dropped on ONE spot aside: ``build._lint_rotating_cast``
    reports that pair, in its own words). A pooled behavior unit stands nowhere at load, so it is checked
    against nothing. None when ``key`` names no solid row."""
    st = standers(raw, scene_pos, base)
    if key == "player":
        own = next((s for s in st if s.player and s.label == "the player's spawn"), None)
    else:
        own = next((s for s in st if s.key == key), None)
    if own is None:
        section, _, idx = str(key).partition(":")
        rows = raw.get(section) if isinstance(raw, dict) and section == "npc" else None
        try:
            row = rows[int(idx)]
        except (TypeError, ValueError, IndexError):
            return None
        if not isinstance(row, dict) or row.get("name") not in _pooled(raw):
            return None
        return reach(section, row), []
    return own.reach, [(s.label, s.xz[0], s.xz[1], s.reach) for s in st
                       if s is not own and s.key != own.key and not never_together(own, s)]


def lint_words(c: Crowd) -> str:
    """The Check row for one pair."""
    return (f"{c.a.label} and {c.b.label} stand {c.apart:.0f} apart where they need {c.need:.0f} -- they "
            f"jam: a walk that reaches either one stops there, and nothing passes between them. Move one "
            f"away, or gate them on opposite flags (requires_flag / requires_flag_clear) if they are never "
            f"there at the same time. (advisory)")


def row_words(c: Crowd, other: Stander) -> str:
    """The Inspector line on one row of the pair, naming the other."""
    return f"too close to {other.label}: {c.apart:.0f} apart, they need {c.need:.0f} — they jam"
