"""``parallax``, ``tint`` and ``drift`` on a painted layer (content.layer_motion).

Layers under test:
  * the bytes of the three ops, by hand, and that nothing else is ever sent;
  * the row checks, on ``[[layers]]`` and ``[[tile_animation]]`` rows alike;
  * the predictor (``tint_at`` / ``place_at``) against the daemon's own bytes, run by the kit's expression interpreter;
  * build_field -- the ``.bgx`` and the ``.eb`` of a built room TOGETHER, played through ``_Scene``: a transcription of the
    engine's overlay ops and its scroll service, which says where every layer stands and what its colours are multiplied by;
  * a room without the keys, which must build exactly as before.

The build half uses the stand-in field script of ``test_tile_animation`` (no game bytes), so it runs on any checkout.
"""
from __future__ import annotations

import math
import re

import pytest

from ff9mapkit import build, fieldschema
from ff9mapkit.content import layer_motion as LM
from ff9mapkit.content import tile_animation as T
from ff9mapkit.eb import EbScript, disasm as D, exprsem
from ff9mapkit.scene import bgx

from ._ebengine import MotionEngine
from .test_tile_animation import ENCOUNTER, FLAG, _build, _ops, _png, _project, standin  # noqa: F401

ROW = {"image": "art/sky.png", "position": [10, 20], "size": [8, 8], "z": 3990}


def _row(**kw):
    return {**ROW, **kw}


def _says(**kw) -> list:
    return LM.problems({"layers": [_row(**kw)]})


# ============================================================================ the ops

def test_the_ops_are_the_games_by_hand():
    """0x5D (flags, overlay, on, dx i16, dy i16), 0x59 (flags, overlay, r, g, b): written out from Memoria's operand
    table. 154/256 is 0.6 of the camera's way, -90/256 is -0.35."""
    m = LM.resolve(_row(parallax=0.6), "x", (3,))
    assert LM.start_ops([m]).hex(" ") == "5d 00 03 01 9a 00 9a 00"
    m = LM.resolve(_row(parallax=[-0.35, 0]), "x", (3,))
    assert LM.start_ops([m]).hex(" ") == "5d 00 03 01 a6 ff 00 00"
    m = LM.resolve(_row(tint=[128, 64, 200]), "x", (3,))
    assert LM.start_ops([m]).hex(" ") == "59 00 03 80 40 c8" and LM.entry_bytes([m]) == (b"", 0)


def test_a_layer_that_follows_nothing_sends_nothing():
    assert LM.resolve(_row(), "x", (3,)) is None
    assert LM.start_ops([LM.resolve(_row(parallax=0), "x", (3,))]) == b""


def test_parallax_is_never_switched_off():
    """``EBG_overlaySetParallax(.., 0, ..)`` does ``flags &= Parallax``: it would clear every OTHER flag of the overlay."""
    for f in (1, 0.004, -8, [0, 2.5]):
        raw = LM.start_ops([LM.resolve(_row(parallax=f), "x", (7,))])
        (i,) = list(D.iter_code(raw, 0, len(raw)))
        assert (i.op, i.args[:2]) == (0x5D, [7, 1])


# ============================================================================ the rows

@pytest.mark.parametrize("key, value, says", [
    ("parallax", "far", "parallax ="),
    ("parallax", [1], "parallax ="),
    ("parallax", True, "parallax ="),
    ("parallax", 9, "parallax ="),
    ("tint", "red", "tint ="),
    ("tint", [1, 2], "tint ="),
    ("tint", 300, "leaves 0..255"),
    ("tint", {"swing": 130, "period": 60}, "leaves 0..255"),
    ("tint", {"base": [128, 20, 128], "swing": 30, "period": 60}, "leaves 0..255"),
    ("tint", {"swing": 1.5, "period": 60}, "whole numbers"),
    ("tint", {"swing": 20}, "needs period"),
    ("tint", {"swing": 20, "period": 1}, "needs period"),
    ("tint", {"swing": 20, "period": 9000}, "needs period"),
    ("tint", {"base": 100, "period": 60}, "no swing"),
    ("tint", {"swing": 20, "period": 60, "phase": 1}, "phase ="),
    ("tint", {"swing": 20, "period": 60, "center": 128}, "unknown key(s) center"),
    ("drift", [0, 5], "drift ="),
    ("drift", {"period": 60}, "drift to ="),
    ("drift", {"to": [0, 0], "period": 60}, "drift to ="),
    ("drift", {"to": [0, 4.5], "period": 60}, "drift to ="),
    ("drift", {"to": [0, 5000], "period": 60}, "drift to ="),
    ("drift", {"to": [0, 5]}, "needs period"),
    ("drift", {"to": [0, 5], "period": 60, "phase": -0.1}, "drift phase ="),
    ("drift", {"to": [0, 5], "period": 60, "shape": "jump"}, "drift shape ="),
    ("drift", {"to": [0, 5], "period": 60, "amp": 3}, "unknown key(s) amp"),
])
def test_a_bad_key_is_refused_in_words_on_both_kinds_of_row(key, value, says):
    (p,) = _says(**{key: value})
    assert says in p and p.startswith("[[layers]] 'sky.png'")
    with pytest.raises(ValueError):
        LM.resolve(_row(**{key: value}), "x", (0,))
    film = {"name": "flag", "images": ["a.png", "b.png"], "position": [1, 2], "size": [16, 8], "z": 3990, key: value}
    (p,) = T.problems({"tile_animation": [film]})
    assert says in p and p.startswith("[[tile_animation]] 'flag'")


def test_a_drift_stays_on_the_numbers_the_engine_takes():
    assert "outside the canvas numbers" in _says(position=[32000, 0], drift={"to": [900, 0], "period": 60})[0]


def test_good_rows_are_silent():
    assert _says(parallax=1, tint={"base": [128, 100, 90], "swing": [0, 40, -20], "period": 60, "phase": [0, .5, .25]},
                 drift={"to": [0, -6], "period": 90, "phase": .5, "shape": "run"}) == []
    assert LM.problems({}) == LM.problems({"layers": [ROW]}) == []


@pytest.mark.parametrize("raw, host", [
    ({"field": {"bgs": "scene.bgs"}}, "--native"), ({"field": {"borrow_bg": "ALXT_MAP001"}}, "BG-borrow"),
    ({"verbatim_eb": {"eb": "x"}}, "verbatim"),
])
def test_a_room_drawn_by_the_games_own_scene_is_refused(raw, host):
    (p,) = LM.problems({**raw, "layers": [_row(parallax=1)]})
    assert host in p


def test_no_more_periods_than_there_are_clocks():
    rows = [_row(tint={"swing": 5, "period": 60 + i}) for i in range(LM.CLOCKS_MAX)]
    assert LM.problems({"layers": rows}) == []
    (p,) = LM.problems({"layers": rows + [_row(drift={"to": [1, 0], "period": 500})]})
    assert f"{LM.CLOCKS_MAX + 1} different periods" in p


def test_lint_says_when_the_camera_never_moves():
    raw = {"layers": [_row(parallax=0.5)], "camera": {"pitch": 45}}
    (n,) = LM.lint_notes(raw)
    assert "does nothing here" in n and "sky.png" in n
    assert LM.lint_notes({**raw, "camera": {"scroll": {"enabled": True}}}) == []
    assert LM.lint_notes({"layers": [_row(tint=90)], "camera": {}}) == []


# ============================================================================ the daemon's own bytes

def _operands(body, i) -> list:
    """The operands of one 0x59 / 0x5E: a number, or the text of its expression."""
    flags, off, out = body[i.off + 1], i.off + 2, []
    for k, size in enumerate((1, 1, 1, 1) if i.op == 0x59 else (1, 2, 2)):
        if flags >> k & 1:
            txt, off = D.pretty_expr(body, off)
            out.append(txt)
        else:
            out.append(int.from_bytes(body[off:off + size], "little", signed=size == 2))
            off += size
    assert off == i.end
    return out


class _Daemon(MotionEngine):
    """The kit's expression interpreter, taking the two layer ops: per tick, ``{(op, overlay): operands}``."""

    def ticks(self, body, n):
        ins_at = {i.off: i for i in D.iter_code(body, 0, len(body))}
        out, cur, pc, steps = [], {}, 0, 0
        while len(out) < n:
            steps += 1
            assert steps < 1_000_000, "runaway daemon"
            i = ins_at[pc]
            pc = i.end
            if i.op == 0x05:
                self.eval(D.pretty_expr(body, i.off + 1)[0])
            elif i.op in (0x59, 0x5E):
                vals = [self.eval(v) if isinstance(v, str) else v for v in _operands(body, i)]
                assert (i.op, vals[0]) not in cur
                cur[i.op, vals[0]] = tuple(vals[1:])
            elif i.op == 0x22:
                assert body[i.off + 2] == 1
                out.append(cur)
                cur = {}
            elif i.op == 0x01:
                pc = D.jump_target(i)
            else:
                raise AssertionError(f"op 0x{i.op:02X} does not belong in the layers' daemon")
        return out


ROWS = [
    LM.resolve(_row(tint={"swing": 127, "period": 240, "phase": 1 / 3}), "a", (3,)),
    LM.resolve(_row(tint={"base": [128, 100, 90], "swing": [0, 40, -20], "period": 45, "phase": [0, .5, .25]}), "b", (4, 5)),
    LM.resolve(_row(drift={"to": [30, -7], "period": 90, "phase": .2}), "c", (6,)),
    LM.resolve(_row(drift={"to": [0, 301], "period": 240, "phase": .9, "shape": "run"}, parallax=.5), "d", (7,)),
    LM.resolve(_row(position=[-40, 900], drift={"to": [-4095, 0], "period": 8192}, tint={"swing": 9, "period": 7}), "e", (8,)),
]


def test_every_tick_writes_what_the_predictor_says():
    raw, loc = LM.entry_bytes(ROWS)
    assert raw[:6] == bytes([0, 1, 0, 0, 4, 0]) and loc == 2 * 5                  # clocks 240, 45, 90, 8192 and 7
    seen = _Daemon(loc).ticks(raw[6:], 1000)
    for n, tick in enumerate(seen):
        want = {}
        for m in ROWS:
            for o in m.overlays:
                if m.tint and m.tint.period:
                    want[0x59, o] = LM.tint_at(m.tint, n)
                if m.drift:
                    want[0x5E, o] = LM.place_at(m, n)
        assert tick == want, n


def test_no_value_ever_leaves_what_its_operand_holds():
    for m in ROWS:
        for n in range(max(m.periods)):
            if m.tint:
                assert all(0 <= v <= 255 for v in LM.tint_at(m.tint, n))
            if m.drift:
                assert all(-32768 <= v <= 32767 for v in LM.place_at(m, n))


def test_every_expression_leaves_one_value_and_touches_only_the_clocks():
    raw, loc = LM.entry_bytes(ROWS)
    body, seen = raw[6:], set()
    for i in D.iter_code(body, 0, len(body)):
        texts = []
        if i.op == 0x05:
            texts = [D.pretty_expr(body, i.off + 1)[0]]
        elif i.op in (0x59, 0x5E):
            texts = [a for a in _operands(body, i) if isinstance(a, str)]
            assert not any("B_LET" in t for t in texts)
        for t in texts:
            inner = t.strip().strip("{}").strip()
            exprsem.analyze(inner if inner.endswith("B_EXPR_END") else inner + " B_EXPR_END")
            for tok in inner.split():
                clock = re.fullmatch(r"Instance\.Int16\[(\d+)\]", tok)
                if clock:
                    seen.add(int(clock.group(1)))
                else:
                    assert tok.startswith("const(") or tok in {"B_LET", "B_PLUS", "B_MINUS", "B_MULT", "B_DIV", "B_REM",
                                                               "B_AND", "B_COS2", "B_EXPR_END"}, tok
    assert seen == set(range(0, loc, 2))


def test_the_shapes_are_what_they_are_called():
    sway = LM.resolve(_row(drift={"to": [0, 10], "period": 60}), "s", (0,))
    ys = [LM.place_at(sway, n)[1] - 20 for n in range(61)]
    assert ys[0] == 0 == ys[60] and ys[30] == 10 and ys[:31] == sorted(ys[:31]) and ys[30:] == sorted(ys[30:], reverse=True)
    run = LM.resolve(_row(drift={"to": [60, 0], "period": 60, "shape": "run"}), "r", (0,))
    assert [LM.place_at(run, n)[0] - 10 for n in range(62)] == [*range(60), 0, 1]
    assert LM.tint_at(LM.resolve(_row(tint={"swing": 100, "period": 60}), "t", (0,)).tint, 0) == (228, 228, 228)
    assert LM.tint_at(LM.resolve(_row(tint={"swing": 100, "period": 60, "phase": .5}), "t", (0,)).tint, 0) == (28, 28, 28)


def test_three_pictures_make_a_wave_that_travels():
    """The recipe of the module's docstring and FORMAT.md: three stills, no film, and the light runs along any phase."""
    third = 2 * math.pi / 3
    tints = [LM.resolve(_row(tint={"swing": 127, "period": 240, "phase": (3 - k) % 3 / 3}), "w", (k,)).tint for k in range(3)]
    for p in (0.0, 1.0, 4.0):
        for n in (0, 37, 160, 239):
            light = sum((1 + math.cos(p - k * third)) / 3 * LM.tint_at(t, n)[0] / 128 for k, t in enumerate(tints))
            assert light == pytest.approx(1 + math.cos(p - 2 * math.pi * n / 240) / 2, abs=.012)
        assert sum((1 + math.cos(p - k * third)) / 3 for k in range(3)) == pytest.approx(1)     # at rest: the light itself


# ============================================================================ the built room, played

class _Scene:
    """Memoria's overlays, as far as these ops reach: ``EBG_overlaySetParallax`` / ``SetOrigin`` / ``SetShadeColor`` and the
    parallax part of ``FieldMap.SceneServiceScroll``. ``travel``: the camera, in px from the middle of its scroll."""

    def __init__(self, text):
        self.o = [dict(image=o.image, org=list(o.position[:2]), scroll=(0, 0), on=False, color=(1, 1, 1))
                  for o in bgx.BgxScene.parse(text).overlays]

    def op(self, op, a):
        o = self.o[a[0]]
        if op != 0x59:                                                             # the engine sign-extends these operands
            a = [*a[:-2], *((v + 0x8000 & 0xFFFF) - 0x8000 for v in a[-2:])]
        if op == 0x5D:
            assert a[1] == 1
            o.update(on=True, scroll=(a[2], a[3]))
        elif op == 0x5E:
            o["org"] = list(a[1:])
        elif op == 0x59:
            o["color"] = tuple(v / 128 for v in a[1:])

    def at(self, image, travel):
        o = next(o for o in self.o if o["image"] == image)
        return tuple(g + (t * s / 256 if o["on"] else 0) for g, t, s in zip(o["org"], travel, o["scroll"]))

    def color(self, image):
        return next(o["color"] for o in self.o if o["image"] == image)


LIVING = """
[[layers]]
image = "art/sky.png"
position = [40, 30]
size = [8, 8]
z = 3990
parallax = 0.5

[[layers]]
image = "art/glow.png"
position = [100, 50]
size = [8, 8]
z = 3980
shader = "PSX/FieldMap_Abr_1"
tint = { base = 100, swing = 60, period = 30 }
drift = { to = [0, 12], period = 60 }

[[layers]]
image = "art/dim.png"
position = [0, 0]
size = [8, 8]
z = 3970
tint = [128, 64, 32]
"""


def _living(tmp_path, extra=""):
    (tmp_path / "art").mkdir(exist_ok=True)
    for n in ("sky", "glow", "dim"):
        _png(tmp_path / "art" / f"{n}.png", (32, 32))
    return _project(tmp_path, LIVING + extra)


def _daemons(raw) -> list:
    """The code entries Main_Init starts whose script sends the layer ops: ``[(slot, body, local bytes)]``."""
    s, out = EbScript.from_bytes(raw), []
    for op, a in _ops(raw, 0):
        if op != 0x07:
            continue
        e = s.entry(a[0])
        f = e.func_by_tag(0)
        body = raw[f.abs_start:f.abs_end]
        if {i.op for i in D.iter_code(body, 0, len(body))} & {0x59, 0x5E}:
            out.append((a[0], body, e.loc))
    return out


def test_the_built_layers_slide_glow_and_drift(tmp_path, standin):  # noqa: F811
    p = _living(tmp_path, FLAG.replace("z = 3990", "z = 3960\nparallax = -0.25"))
    scene, ebs = _build(p, tmp_path)
    raw = ebs[0].read_bytes()
    s = _Scene(scene.read_text(encoding="utf-8"))
    for op, args in _ops(raw, 0):
        if op in (0x5D, 0x59, 0x5E):
            s.op(op, args)
    for travel in ((0, 0), (300, 40), (-953, -112)):
        assert s.at("base.png", travel) == (0, 0)                                  # the picture itself never moves
        assert s.at("sky.png", travel) == (40 + travel[0] / 2, 30 + travel[1] / 2)
        assert {s.at(f"f{i}.png", travel) for i in range(4)} == {(100 - travel[0] / 4, 60 - travel[1] / 4)}
    assert s.color("dim.png") == (1, .5, .25) and s.color("base.png") == (1, 1, 1)
    ((_slot, body, loc),) = _daemons(raw)                                          # one entry, started once
    (m,) = [m for m in build.layer_motion_layout(p) if m.drift]
    for n, tick in enumerate(_Daemon(loc).ticks(body, 200)):
        assert set(tick) == {(0x59, 3), (0x5E, 3)}                                 # glow.png is the fourth overlay
        for (op, o), v in tick.items():
            s.op(op, [o, *v])
        assert s.at("glow.png", (300, 40)) == LM.place_at(m, n)
        assert s.color("glow.png") == tuple(c / 128 for c in LM.tint_at(m.tint, n))


def test_it_is_set_again_after_a_battle(tmp_path, standin):  # noqa: F811
    p = _living(tmp_path, ENCOUNTER)
    _scene, ebs = _build(p, tmp_path)
    raw = ebs[0].read_bytes()
    first, again = ([(op, a) for op, a in _ops(raw, tag) if op in (0x5D, 0x59)] for tag in (0, 10))
    assert first == again == [(0x5D, [2, 1, 128, 128]), (0x59, [4, 128, 64, 32])]


def test_every_language_has_it(tmp_path, standin):  # noqa: F811
    _scene, ebs = _build(_living(tmp_path), tmp_path, langs=build.LANGS)
    assert len(ebs) == len(build.LANGS) > 1
    assert len({b.read_bytes() for b in ebs}) == 1 and len(_daemons(ebs[0].read_bytes())) == 1


def test_a_room_without_the_keys_is_untouched(tmp_path, standin, monkeypatch):  # noqa: F811
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    scene, ebs = _build(_project(tmp_path / "a", FLAG), tmp_path / "a")
    monkeypatch.setattr(build._layer_motion, "start_ops", lambda rows: b"")
    monkeypatch.setattr(build._layer_motion, "entry_bytes", lambda rows: (b"", 0))
    scene2, ebs2 = _build(_project(tmp_path / "b", FLAG), tmp_path / "b")
    assert ebs[0].read_bytes() == ebs2[0].read_bytes() and scene.read_bytes() == scene2.read_bytes()


def test_validate_and_lint_reach_the_rows(tmp_path):
    p = _living(tmp_path)
    assert not [x for x in build.validate(p) if "tint" in x or "drift" in x or "parallax" in x]
    assert any("does nothing here" in x for x in build.lint_all(p).logic)          # this room's camera stands still
    assert not build.lint_unknown_keys(p)
    p.raw["layers"][3]["tint"]["swing"] = 200
    assert any("'glow.png'" in x and "leaves 0..255" in x for x in build.validate(p))


def test_the_schema_knows_the_keys():
    """The unknown-key lint reads a generated table; a key the build reads and the table lacks would be called a typo."""
    vocab, enforced = fieldschema.load_schema()
    assert set(LM.KEYS) <= vocab["layers"] and "layers" in enforced
    assert vocab["layers.tint"] == set(LM.TINT_KEYS) and vocab["layers.drift"] == set(LM.DRIFT_KEYS)


def test_the_loop_waits_once_a_tick():
    raw, _loc = LM.entry_bytes(ROWS)
    ops = [i.op for i in D.iter_code(raw[6:], 0, len(raw) - 6)]
    assert ops.count(0x22) == ops.count(0x01) == 1 and ops[-3:] == [0x22, 0x01, 0x04]
