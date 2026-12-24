"""``parallax``, ``tint`` and ``drift`` on a painted layer -- a ``[[layers]]`` row, or a ``[[tile_animation]]`` row whose
pictures share them.

A ``[[layers]]`` picture is an overlay, and the game has an op for each of the three::

    MoveTile(ovl, 1, dx, dy)          0x5D  slide with the camera: dx, dy in 1/256 of the camera's travel
    SetTileColor(ovl, r, g, b)        0x59  multiply its colour by rgb / 128 (128 = as painted, 0 = black)
    SetTilePosition(ovl, x, y)        0x5E  put its top-left corner at canvas px (x, y)

``parallax`` and a steady ``tint`` are set once, in Main_Init and again after a battle (whose return rebuilds the scene
without running Main_Init). A ``tint`` that swings and a ``drift`` are computed: ONE daemon entry for the field writes
them every tick from ``B_COS2``, as ``[[prop]] motion`` writes a prop's place (content.motion, whose cosine table and
arithmetic this module reads, so :func:`tint_at` and :func:`place_at` are exact).

WHAT THE ENGINE DOES WITH THEM (Memoria v2026.11.09, read, not measured in the game):

* ``FieldMap.SceneServiceScroll``: ``curX = orgX + (camera x - parallaxOrg.x) * dx / 256``. So 256 stands still on the
  screen, 0 is part of the picture, a negative number is nearer than the picture; and where the camera's scroll is at its
  middle every layer stands where it was painted. 0x5E sets ``orgX``, so a layer may drift and slide at once.
* ``EBG_overlaySetShadeColor``: ``material._Color = rgb / 128``, alpha 1. Every FieldMap shader multiplies by it. The
  stock game cycles it from a script in field 64, the shape ``[[gauge]]`` carries.
* 0x5D's second argument 0 does not switch one flag off, it switches off all the OTHERS (``flags &= Parallax``): never sent.
* The tint operands are cast to a byte, so a value outside 0..255 would wrap: refused here, never clamped there.

THREE PICTURES MAKE A TRAVELLING WAVE. Paint ``(1 + cos(p - k/3 of a turn)) / 3`` of the light for k = 0, 1, 2 with any
picture ``p`` of phases, on the additive shader, and give the three ``swing = 127`` with phases 0, 2/3, 1/3: their sum is
the light times ``1 + cos(p - wt) / 2``, a wave that runs along ``p``. With no script it is the light itself.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import PurePosixPath

from ..eb import opcodes
from ..eb.labelasm import JMP, asm, label
from .motion import CLOCKS_MAX, COS, PERIOD_MAX, PHASE_UNITS, TICKS_PER_SECOND, _clock_ref, _stmt, _x, cdiv

MOVE_TILE = 0x5D                     # (overlay, on, dx i16, dy i16)
SET_TILE_COLOR = 0x59                # (overlay, r, g, b)
SET_TILE_POSITION = 0x5E             # (overlay, x i16, y i16)
UNIT = 256                           # 0x5D's one: a layer that stands still on the screen
NEUTRAL = 128                        # 0x59's one: the picture as painted
PARALLAX_MAX = 8.0
DRIFT_MAX = 4095                     # 8192 * d stays inside the 26-bit expression value
KEYS = ("parallax", "tint", "drift")
TINT_KEYS = ("base", "swing", "period", "phase")
DRIFT_KEYS = ("to", "period", "phase", "shape")
SHAPES = ("sway", "run")


@dataclass(frozen=True)
class Tint:
    base: tuple                      # (r, g, b)
    swing: tuple = (0, 0, 0)
    period: int = 0                  # 0 = steady
    phase_u: tuple = (0, 0, 0)       # of 4096


@dataclass(frozen=True)
class Drift:
    to: tuple                        # (dx, dy) canvas px from the painted place
    period: int
    phase_u: int = 0
    shape: str = "sway"


@dataclass(frozen=True)
class LayerMotion:
    """One row's motion on the overlays it drives (one for a layer, every picture for a tile animation)."""
    where: str
    position: tuple
    overlays: tuple = ()
    parallax: tuple | None = None    # (dx, dy) in 1/256
    tint: Tint | None = None
    drift: Drift | None = None

    @property
    def periods(self) -> list:
        out = [self.tint.period] if self.tint and self.tint.period else []
        return out + ([self.drift.period] if self.drift else [])


# ============================================================== the rows
def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _three(v, ok) -> tuple | None:
    """One number for all three colours, or [r, g, b]."""
    if ok(v):
        return (v, v, v)
    if isinstance(v, (list, tuple)) and len(v) == 3 and all(ok(c) for c in v):
        return tuple(v)
    return None


def _period(v) -> bool:
    return _int(v) and 2 <= v <= PERIOD_MAX


def _phase(v) -> bool:
    return _num(v) and 0 <= v < 1


def _units(v) -> int:
    return int(round(v * PHASE_UNITS)) % PHASE_UNITS


def _parallax_problems(v, where: str) -> list:
    pair = v if isinstance(v, (list, tuple)) else (v, v)
    if len(pair) != 2 or not all(_num(c) and abs(c) <= PARALLAX_MAX for c in pair):
        return [f"{where}: parallax = {v!r} -- one number or [across, down], how much of the camera's travel the layer "
                f"follows: 0 moves with the picture, 1 stands still on the screen (a sky), a negative number is nearer "
                f"than the picture (within +-{PARALLAX_MAX:g})"]
    return []


def _tint_problems(t, where: str) -> list:
    if _three(t, _int) is not None:
        t = {"base": t}
    if not isinstance(t, dict):
        return [f"{where}: tint = {t!r} -- a number, [r, g, b] ({NEUTRAL} = as painted), or a table "
                f"{{ {', '.join(TINT_KEYS)} }}"]
    p = []
    extra = sorted(set(t) - set(TINT_KEYS))
    if extra:
        p.append(f"{where}: tint has unknown key(s) {', '.join(extra)} (it takes {', '.join(TINT_KEYS)})")
    base = _three(t.get("base", NEUTRAL), _int)
    swing = _three(t.get("swing", 0), _int)
    if base is None or swing is None:
        p.append(f"{where}: tint base and swing are whole numbers, one for all or [r, g, b]")
    elif not all(0 <= b - abs(s) and b + abs(s) <= 255 for b, s in zip(base, swing)):
        p.append(f"{where}: tint base {list(base)} with swing {list(swing)} leaves 0..255 -- the engine keeps one byte, so "
                 f"it would jump from bright to dark ({NEUTRAL} = as painted; the widest even swing about it is 127)")
    moving = swing is not None and any(swing)
    if moving and not _period(t.get("period")):
        p.append(f"{where}: a tint that swings needs period = 2..{PERIOD_MAX} ticks ({TICKS_PER_SECOND} = 1 s)")
    if not moving and swing is not None and ("period" in t or "phase" in t):
        p.append(f"{where}: tint has a {'period' if 'period' in t else 'phase'} and no swing -- nothing would move")
    if _three(t.get("phase", 0), _phase) is None:
        p.append(f"{where}: tint phase = the part of the cycle it starts at, 0 up to 1 (0 = brightest), one for all or "
                 f"[r, g, b]")
    return p


def _drift_problems(d, where: str) -> list:
    if not isinstance(d, dict):
        return [f"{where}: drift = {d!r} -- a table {{ {', '.join(DRIFT_KEYS)} }}"]
    p = []
    extra = sorted(set(d) - set(DRIFT_KEYS))
    if extra:
        p.append(f"{where}: drift has unknown key(s) {', '.join(extra)} (it takes {', '.join(DRIFT_KEYS)})")
    to = d.get("to")
    if not (isinstance(to, (list, tuple)) and len(to) == 2 and all(_int(c) and abs(c) <= DRIFT_MAX for c in to)
            and any(to)):
        p.append(f"{where}: drift to = [dx, dy], whole canvas px from its painted place (up to {DRIFT_MAX}, not both 0)")
    if not _period(d.get("period")):
        p.append(f"{where}: drift needs period = 2..{PERIOD_MAX} ticks ({TICKS_PER_SECOND} = 1 s)")
    if not _phase(d.get("phase", 0)):
        p.append(f"{where}: drift phase = the part of the cycle it starts at, 0 up to 1")
    if d.get("shape", "sway") not in SHAPES:
        p.append(f"{where}: drift shape = {d.get('shape')!r} -- \"sway\" (there and back, slowing at both ends) or "
                 f"\"run\" (there at one speed, then again from the start)")
    return p


def row_problems(row: dict, where: str) -> list:
    """What is wrong with the three keys of one row (a layer's or a tile animation's)."""
    p = []
    if "parallax" in row:
        p += _parallax_problems(row["parallax"], where)
    if "tint" in row:
        p += _tint_problems(row["tint"], where)
    if "drift" in row:
        bad = _drift_problems(row["drift"], where)
        pos = row.get("position", [0, 0])
        if not bad and isinstance(pos, (list, tuple)) and len(pos) == 2 and all(_num(c) for c in pos):
            if any(not -32768 <= int(a) + b <= 32767 for a, b in zip(pos, row["drift"]["to"])):
                bad.append(f"{where}: drift ends outside the canvas numbers the engine takes (-32768..32767)")
        p += bad
    return p


def _moves(row) -> bool:
    return isinstance(row, dict) and any(k in row for k in KEYS)


def layer_name(row: dict, i: int) -> str:
    image = row.get("image")
    return f"[[layers]] {PurePosixPath(image.replace(chr(92), '/')).name!r}" if isinstance(image, str) and image \
        else f"[[layers]] #{i + 1}"


def _rows(raw: dict, key: str) -> list:
    rows = raw.get(key)
    return rows if isinstance(rows, list) else []


def problems(raw: dict) -> list:
    """Every offline problem with the three keys on ``[[layers]]`` rows, with where they are used, and with how many
    periods the field runs. (A ``[[tile_animation]]`` row's keys are checked with the row: tile_animation.row_problems.)"""
    layers, films = _rows(raw, "layers"), _rows(raw, "tile_animation")
    if not any(_moves(r) for r in layers + films):
        return []
    out = []
    for i, row in enumerate(layers):
        if _moves(row):
            out += row_problems(row, layer_name(row, i))
    field = raw.get("field") if isinstance(raw.get("field"), dict) else {}
    host = ("a verbatim fork" if "verbatim_eb" in raw else "a --native fork" if field.get("bgs")
            else "a BG-borrow field" if field.get("borrow_bg") else None)
    if host:
        out.append(f"parallax, tint and drift are for a field that ships its own [[layers]] art -- {host} draws the "
                   f"game's scene, whose own script moves it")
    if not out:
        try:
            n = len(clocks(resolve_rows(raw)))
        except (KeyError, TypeError, ValueError):            # a bad tile-animation row: reported by its own check
            return out
        if n > CLOCKS_MAX:
            out.append(f"the layers' tints and drifts run {n} different periods -- {CLOCKS_MAX} at most; let some share one")
    return out


def _resolve(row: dict, where: str, overlays: tuple = ()) -> LayerMotion:
    par = tint = drift = None
    if "parallax" in row:
        v = row["parallax"]
        par = tuple(int(round(c * UNIT)) for c in (v if isinstance(v, (list, tuple)) else (v, v)))
        par = par if any(par) else None
    if "tint" in row:
        t = row["tint"] if isinstance(row["tint"], dict) else {"base": row["tint"]}
        swing = _three(t.get("swing", 0), _int)
        tint = Tint(_three(t.get("base", NEUTRAL), _int), swing, t.get("period", 0) if any(swing) else 0,
                    tuple(_units(c) for c in _three(t.get("phase", 0), _phase)))
    if "drift" in row:
        d = row["drift"]
        drift = Drift(tuple(d["to"]), d["period"], _units(d.get("phase", 0)), d.get("shape", "sway"))
    pos = row.get("position", [0, 0])
    return LayerMotion(where, (int(pos[0]), int(pos[1])), tuple(overlays), par, tint, drift)


def resolve_rows(raw: dict) -> list:
    """The rows that have one of the keys, without overlay numbers (``build.layer_motion_layout`` gives them those)."""
    return ([_resolve(r, layer_name(r, i)) for i, r in enumerate(_rows(raw, "layers")) if _moves(r)]
            + [_resolve(r, f"[[tile_animation]] {r.get('name')!r}") for r in _rows(raw, "tile_animation") if _moves(r)])


def resolve(row: dict, where: str, overlays) -> LayerMotion | None:
    """One row on its overlays, or None when it has none of the keys. Raises ValueError on a bad row (a build that
    skipped validate)."""
    if not _moves(row):
        return None
    bad = row_problems(row, where)
    if bad:
        raise ValueError("; ".join(bad))
    return _resolve(row, where, overlays)


def lint_notes(raw: dict) -> list:
    """A layer that follows the camera on a field whose camera stands still."""
    cam = raw.get("camera")
    cams = cam if isinstance(cam, list) else [cam]
    scrolls = any(isinstance(c, dict) and isinstance(c.get("scroll"), dict) and c["scroll"].get("enabled") for c in cams)
    if scrolls or problems(raw):
        return []
    return [f"{m.where}: parallax does nothing here -- the camera does not scroll ([camera.scroll] enabled = true, and a "
            f"range larger than the window)" for m in resolve_rows(raw) if m.parallax]


# ============================================================== what each tick shows
def _wave(n: int, period: int, phase_u: int) -> int:
    """The cosine, -4096..4096, as :func:`_cos_rpn` has the engine compute it."""
    return COS[(cdiv((n % period) * PHASE_UNITS, period) + phase_u) & 4095]


def tint_at(t: Tint, n: int) -> tuple:
    """The (r, g, b) tick ``n`` writes (tick 0 = the field's first frame); /128 = what the colours are multiplied by."""
    if not t.period:
        return t.base
    return tuple(b + cdiv(_wave(n, t.period, p) * s, 4096) if s else b for b, s, p in zip(t.base, t.swing, t.phase_u))


def place_at(m: LayerMotion, n: int) -> tuple:
    """The layer's top-left corner in canvas px at tick ``n``, before the camera moves it."""
    d = m.drift
    if d is None:
        return m.position
    if d.shape == "run":
        c = (n + cdiv(d.phase_u * d.period, PHASE_UNITS)) % d.period
        return tuple(a + cdiv(c * b, d.period) for a, b in zip(m.position, d.to))
    w = 4096 - _wave(n, d.period, d.phase_u)
    return tuple(a + cdiv(w * b, 8192) for a, b in zip(m.position, d.to))


def shift_at(m: LayerMotion, travel) -> tuple:
    """How far the camera has carried the layer over the picture, for a camera ``travel`` = (x, y) canvas px from the
    middle of its scroll."""
    return tuple(t * d / UNIT for t, d in zip(travel, m.parallax or (0, 0)))


# ============================================================== the script
def start_ops(rows) -> bytes:
    """What is set once: every parallax and every steady tint (Main_Init, and the after-battle handler)."""
    out = b""
    for m in rows:
        for o in m.overlays:
            if m.parallax:
                out += opcodes.encode(MOVE_TILE, o, 1, *m.parallax)
            if m.tint and not m.tint.period:
                out += opcodes.encode(SET_TILE_COLOR, o, *m.tint.base)
    return out


def clocks(rows) -> list:
    """The distinct periods, in the order they are first used: one local counter each."""
    return list(dict.fromkeys(p for m in rows for p in m.periods))


def _cos_rpn(cref: str, period: int, phase_u: int) -> str:
    a = f"{cref} const(4096) B_MULT const({period}) B_DIV"
    if phase_u:
        a += f" const({phase_u}) B_PLUS const(4095) B_AND"
    return a + " B_COS2"


def _tint_ops(m: LayerMotion, clock_of: dict) -> list:
    t = m.tint
    args, flags = [], 0
    for i, (b, s, p) in enumerate(zip(t.base, t.swing, t.phase_u)):
        if not s:
            args.append(b)
            continue
        w = _cos_rpn(_clock_ref(clock_of[t.period]), t.period, p)
        args.append(_x(f"const({b}) {w} const({s}) B_MULT const(4096) B_DIV B_PLUS"))
        flags |= 2 << i
    return [opcodes.encode(SET_TILE_COLOR, o, *args, arg_flags=flags) for o in m.overlays]


def _drift_ops(m: LayerMotion, clock_of: dict) -> list:
    d = m.drift
    c = _clock_ref(clock_of[d.period])
    args, flags = [], 0
    for i, (a, b) in enumerate(zip(m.position, d.to)):
        if not b:
            args.append(a)
            continue
        if d.shape == "run":
            at = cdiv(d.phase_u * d.period, PHASE_UNITS)
            n = f"{c} const({at}) B_PLUS const({d.period}) B_REM" if at else c
            args.append(_x(f"const({a}) {n} const({b}) B_MULT const({d.period}) B_DIV B_PLUS"))
        else:
            args.append(_x(f"const({a}) const(4096) {_cos_rpn(c, d.period, d.phase_u)} B_MINUS const({b}) B_MULT "
                           f"const(8192) B_DIV B_PLUS"))
        flags |= 2 << i
    return [opcodes.encode(SET_TILE_POSITION, o, *args, arg_flags=flags) for o in m.overlays]


def daemon_body(rows) -> bytes:
    """Each tick: every swinging tint, every drift, then the clocks; Wait(1); again. Nothing shared is read or written."""
    ks = clocks(rows)
    clock_of = {p: k for k, p in enumerate(ks)}
    B: list = [_stmt(f"{_clock_ref(k)} const(0) B_LET") for k in range(len(ks))]
    B.append(label("top"))
    for m in rows:
        if m.tint and m.tint.period:
            B += _tint_ops(m, clock_of)
        if m.drift:
            B += _drift_ops(m, clock_of)
    for k, p in enumerate(ks):
        B.append(_stmt(f"{_clock_ref(k)} {_clock_ref(k)} const(1) B_PLUS const({p}) B_REM B_LET"))
    B += [opcodes.wait(1), (JMP, "top"), opcodes.RETURN]
    return asm(B)


def entry_bytes(rows) -> tuple:
    """(the daemon's code entry: type 0, one tag-0 function; its local bytes), or (b"", 0) when nothing is computed."""
    loc = 2 * len(clocks(rows))
    if not loc:
        return b"", 0
    return bytes([0x00, 0x01]) + struct.pack("<HH", 0, 4) + daemon_body(rows), loc
