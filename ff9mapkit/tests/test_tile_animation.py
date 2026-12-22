"""[[tile_animation]] -- a painted patch that moves (a flag, a fire): pictures flipped by the engine's tile animation.

Layers under test:
  * content.tile_animation -- the three stock ops, the closed key set, the row checks, the scene kinds it is for;
  * build.tile_animation_layout / gauge_layout -- one index authority: [[layers]], then the pictures, then the gauges;
  * validate -- the pictures exist, two files never ship under one name, and a novel scene stays inside 256 overlays;
  * build_field -- the .bgx and the .eb of a built room TOGETHER, played through ``_Engine``: a transcription of the
    engine's load, tile ops and animation service. It says what the game shows on every tick, which neither file says
    alone;
  * a DOOR -- the same pictures named by a ``[[mechanism]]``, played once when it is pulled -- through the same model.

The build half needs a field script to inject into, and the kit's own comes from the user's game. ``_blank`` is a
stand-in written here (no game bytes) with just the anchors the builder looks for, so these run on any checkout; the last
test asks the same of the real template, and is skipped where there is none.
"""
from __future__ import annotations

import struct

import pytest
from PIL import Image

from ff9mapkit import build
from ff9mapkit.content import mechanism as M
from ff9mapkit.content import npc as N
from ff9mapkit.content import tile_animation as T
from ff9mapkit.eb import EbScript, opcodes
from ff9mapkit.eb.model import pack_entry
from ff9mapkit.scene import bgx

ROOM = """
[field]
id = 30997
name = "TILEANIM"
area = 11

[camera]
pitch = 45

[walkmesh]
quad = [[-1200, -50], [1200, -50], [1200, -1000], [-1200, -1000]]

[player]
spawn = [-800, -300]

[[layers]]
image = "art/base.png"
z = 4000

[[layers]]
image = "art/front.png"
position = [10, 20]
size = [8, 8]
z = 900
"""

FLAG = """
[[tile_animation]]
name = "flag"
images = ["art/f0.png", "art/f1.png", "art/f2.png", "art/f3.png"]
position = [100, 60]
size = [16, 8]
z = 3990
"""

ENCOUNTER = """
[encounter]
scene = 67
freq = 40
"""


def _png(path, size, box=None):
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    im.paste((200, 30, 30, 255), box or (4, 4, size[0] - 4, size[1] - 4))      # a clear game pixel all round
    im.save(path)


def _project(tmp_path, extra="", room=ROOM):
    art = tmp_path / "art"
    art.mkdir(exist_ok=True)
    _png(art / "base.png", (1536, 1792), (0, 0, 1536, 1792))
    _png(art / "front.png", (32, 32))
    for i in range(4):
        _png(art / f"f{i}.png", (64, 32))
    t = tmp_path / "t.field.toml"
    t.write_text(room + extra, encoding="utf-8")
    return build.FieldProject.load(t)


# ============================================================================ the row

def test_the_ops_are_the_games_three_in_its_order():
    """Memoria's own restoration of field 2925's loop: EBG_animAnimate(1, 0), EBG_animSetFlags(1, 16),
    EBG_animSetFrameRate(1, 128) -- opcodes 0x5F, 0x64, 0x61. Calibrated by hand, and nothing else is sent. 239 of the
    482 loops in the stock game send exactly these (studies/drawn-motion/census.py)."""
    t = T.TileAnimation("f", ("a", "b"), (0, 1), (0, 0), (8, 8), 1)
    assert t.ops(1).hex(" ") == "5f 00 01 00 64 00 01 10 61 00 01 80 00"


def _row(**kw):
    row = dict(name="flag", images=["a.png", "b.png"], position=[1, 2], size=[16, 8], z=3990)
    row.update(kw)
    return {k: v for k, v in row.items() if v is not ...}


@pytest.mark.parametrize("change, says", [
    (dict(name=...), "needs a `name`"),
    (dict(images=...), "two or more PNG paths"),
    (dict(images=["a.png"]), "two or more PNG paths"),
    (dict(position=...), "position = [x, y]"),
    (dict(position=[1.5, 2]), "position = [x, y]"),
    (dict(size=...), "size = [w, h]"),
    (dict(size=[0, 8]), "size = [w, h]"),
    (dict(z=...), "z = its depth"),
    (dict(rate=0), "1 to 256"),
    (dict(rate=300), "1 to 256"),
    (dict(rate=True), "1 to 256"),
    (dict(start=2), "0 to 1"),
    (dict(start=-1), "0 to 1"),
    (dict(shader=3), "a shader name"),
    (dict(camera=-1), "camera ="),
    (dict(ticks=3), "unknown key(s) ticks"),
])
def test_a_bad_row_is_refused_in_words(change, says):
    (p,) = T.problems({"tile_animation": [_row(**change)]})
    assert says in p
    with pytest.raises(ValueError):
        T.resolve({"tile_animation": [_row(**change)]})


def test_a_good_row_and_no_rows_are_silent():
    assert T.problems({"tile_animation": [_row(rate=256, start=1, camera=1, shader="PSX/FieldMap_Abr_1")]}) == []
    assert T.problems({}) == [] and T.resolve({}) == []
    assert "share the name" in T.problems({"tile_animation": [_row(), _row()]})[0]
    assert "array of tables" in T.problems({"tile_animation": {"name": "x"}})[0]


@pytest.mark.parametrize("raw, host", [
    ({"field": {"bgs": "scene.bgs"}}, "--native"), ({"field": {"borrow_bg": "ALXT_MAP001"}}, "BG-borrow"),
    ({"field": {}, "verbatim_eb": {"bin": "x"}}, "verbatim")])
def test_a_room_drawn_by_the_games_own_scene_is_refused(raw, host):
    (p,) = T.problems({**raw, "tile_animation": [_row()]})
    assert host in p


# ============================================================================ the indices

def test_a_picture_named_twice_is_one_overlay_shown_twice():
    (t,) = T.resolve({"tile_animation": [_row(images=["a.png", "b.png", "c.png", "b.png"])]})
    assert t.art == ("a.png", "b.png", "c.png") and t.targets(7) == [7, 8, 9, 8]


def test_layers_then_pictures_then_gauges(tmp_path):
    gauge = '\n[[gauge]]\nname = "g"\nsource = "gil"\nmax = 100\nsegments = 4\n'
    second = FLAG.replace('"flag"', '"flag2"').replace('"art/f2.png", "art/f3.png"', '"art/f0.png"')
    p = _project(tmp_path, FLAG + second + gauge)
    assert [(t.name, a, b) for t, a, b in build.tile_animation_layout(p)] == [("flag", 0, 2), ("flag2", 1, 6)]
    ((_g, anim, base),), _donor = build.gauge_layout(p)
    assert (anim, base) == (2, 8)
    bare = _project(tmp_path, gauge)
    ((_g, anim, base),), _donor = build.gauge_layout(bare)
    assert (anim, base) == (0, 2)                                          # as before there were tile animations


# ============================================================================ validation

def _problems(p):
    return [x for x in build.validate(p) if "tile_animation" in x or "overlay budget" in x]


def test_the_pictures_must_exist_and_keep_their_own_names(tmp_path):
    p = _project(tmp_path, FLAG)
    assert _problems(p) == []
    (tmp_path / "art" / "f3.png").unlink()
    assert "image not found: art/f3.png" in _problems(p)[0]
    _png(tmp_path / "front.png", (64, 32))
    clash = _project(tmp_path, FLAG.replace("art/f1.png", "front.png"))
    assert any("have one file name" in x and "front.png" in x for x in _problems(clash))


@pytest.mark.parametrize("layers, fits", [(252, True), (253, False)])
def test_a_scene_holds_256_overlays(tmp_path, layers, fits):
    more = "".join('\n[[layers]]\nimage = "art/front.png"\nsize = [8, 8]\nz = 900\n' for _ in range(layers - 2))
    got = _problems(_project(tmp_path, more + FLAG))
    assert got == [] if fits else ("253 [[layers]] + 4 [[tile_animation]] pictures = 257" in got[0])


def test_a_plain_room_over_the_limit_is_refused_too(tmp_path):
    more = "".join('\n[[layers]]\nimage = "art/front.png"\nsize = [8, 8]\nz = 900\n' for _ in range(255))
    assert "257 [[layers]] = 257" in _problems(_project(tmp_path, more))[0]


def test_a_picture_is_checked_as_layer_art(tmp_path):
    p = _project(tmp_path, FLAG)
    _png(tmp_path / "art" / "f2.png", (64, 32), (0, 4, 40, 28))            # opaque on its left edge only
    _png(tmp_path / "art" / "f3.png", (32, 32))                            # the wrong shape
    warnings = []
    build._validate_layer_art(p, (384, 448), warnings)
    assert any("'f2.png' will draw a 1-px line" in w for w in warnings)
    assert any("'f3.png' is 32x32px" in w for w in warnings)
    p.raw["tile_animation"][0]["rate"] = 0                                 # a bad row: validate's to report, no crash
    build._validate_layer_art(p, (384, 448), [])


# ============================================================================ the built room, played

def _blank(lang="us") -> bytes:
    """A stand-in for the blank field script: entry 0's Main_Init and a player, with the anchors the builder patches."""
    def var(i):
        return bytes([0x05, 0xD9, i, 0x7D, 0, 0, 0x2C, 0x7F])              # SetVar D9(i) = 0
    main = pack_entry(0, [(0, opcodes.encode(0x67, 0, 0) + opcodes.init_object(1, 0)
                           + opcodes.fade_filter(2, 16, 0, 0, 0, 0) + opcodes.ENABLE_MOVE + opcodes.RETURN)])
    player = pack_entry(2, [(0, var(0) + var(2) + var(4) + var(6) + opcodes.encode(0x2F, 98, 93)
                             + opcodes.encode(0x1D, 0, 0) + opcodes.encode(0x2C)
                             + opcodes.encode(N.SET_HEAD_FOCUS_MASK, 0, 0) + opcodes.RETURN),
                            (1, opcodes.wait(1) + opcodes.RETURN)])
    return _script([main, player] + [b""] * 10)


def _script(entries) -> bytes:
    head = bytearray(0x80)
    head[0:2], head[3] = b"EV", len(entries)
    table, blob = bytearray(), bytearray()
    for e in entries:
        table += struct.pack("<HHBBH", 8 * len(entries) + len(blob), len(e), 0, 0, 0) if e else bytes(8)
        blob += e
    return bytes(head + table + blob)


@pytest.fixture
def standin(monkeypatch):
    monkeypatch.setattr(build._data, "blank_field_bytes", _blank)
    monkeypatch.setattr(build._ambient, "restore_clear", bytes)


class _Engine:
    """Memoria's tile animations, transcribed: ``BGSCENE_DEF``'s overlay numbering, ``FieldMap.BG_init``, the tile ops
    and ``FieldMap.BgAnimationService`` (at normal speed)."""

    SINGLE, ANIMATE, UNFINISHED, LOOP, PALINDROME = 1, 2, 4, 16, 32

    def __init__(self, bgx_text):
        scene = bgx.BgxScene.parse(bgx_text)
        self.overlays = []
        for o in scene.overlays:
            i = len(self.overlays) & 0xFF                                  # indnum = (Byte)overlayList.Count
            if i == len(self.overlays):
                self.overlays.append(o)
            else:
                self.overlays[i] = o
        self.visible = {i: True for i in range(len(self.overlays))}        # a .bgx overlay loads Active
        self.anims = [dict(targets=a.overlays, hold=[0] * len(a.overlays), cam=a.camera_id, cur=0, rate=256, counter=0,
                           flags=self.SINGLE) for a in scene.animations]  # BG_init: whatever the file said is gone

    def op(self, op, a):
        if op == 0x5F:
            self.anims[a[0]].update(flags=self.anims[a[0]]["flags"] | self.ANIMATE, cur=a[1] << 8, counter=0)
        elif op == 0x64:
            self.anims[a[0]]["flags"] |= a[1] & (self.LOOP | self.PALINDROME)
        elif op == 0x61:
            self.anims[a[0]]["rate"] = a[1]
        elif op in (0x5B, 0x60, 0x63, 0x65, 0xE7):
            raise AssertionError(f"tile op {op:#x}: not one of the three")

    def tick(self):
        for an in self.anims:
            if not an["flags"] & self.ANIMATE or not an["flags"] & (self.UNFINISHED | self.LOOP) or an["cam"] != 0:
                continue
            for t in an["targets"]:
                self.visible[t] = False
            shown = an["cur"] >> 8
            self.visible[an["targets"][shown]] = True
            if an["hold"][shown] < 0:                                      # the stop marker of a play-once range
                an["hold"][shown] = an["counter"] = 0
                an["flags"] &= ~self.UNFINISHED
                break                                                      # ``return 1``: the later ones miss this tick
            an["counter"] += 1
            if an["counter"] >= an["hold"][shown]:
                an["counter"] = 0
                an["cur"] += an["rate"]
                if an["cur"] >> 8 >= len(an["targets"]):
                    an["cur"] = 0
                    an["flags"] &= ~self.UNFINISHED
                elif an["cur"] < 0:
                    an["cur"] = len(an["targets"]) - 1 << 8
                    an["flags"] &= ~self.UNFINISHED
        return [self.overlays[i].image for i, on in self.visible.items() if on]     # what is on screen, by file name


def _build(p, tmp_path, langs=("us",)):
    layout = build.ModLayout(tmp_path / "mod")
    build.build_field(p, layout, langs=langs)
    out = tmp_path / "mod"
    (scene,) = out.rglob("*.bgx")
    return scene, sorted(out.rglob("*.eb.bytes"))


def _ops(eb_bytes, tag):
    s = EbScript.from_bytes(eb_bytes)
    f = s.entry(0).func_by_tag(tag)
    return [] if f is None else [(i.op, list(i.args)) for i in s.instrs(f)]


def _play(scene, eb_bytes, ticks, tag=0):
    e = _Engine(scene.read_text(encoding="utf-8"))
    for op, args in _ops(eb_bytes, tag):
        e.op(op, args)
    return e, [e.tick() for _ in range(ticks)]


def test_the_built_flag_flips_one_picture_every_second_tick_and_never_stops(tmp_path, standin):
    p = _project(tmp_path, FLAG)
    scene, ebs = _build(p, tmp_path)
    e, seen = _play(scene, ebs[0].read_bytes(), 20)
    assert len(e.overlays) == 6
    # the plate and the front piece never blink; one picture of the flag each tick, two ticks each, for ever
    assert seen == [["base.png", "front.png", f"f{t // 2 % 4}.png"] for t in range(20)]
    assert {f.name for f in scene.parent.glob("*.png")} == {"base.png", "front.png", "f0.png", "f1.png", "f2.png",
                                                            "f3.png"}


def test_the_model_can_fail_without_the_loop_flag_nothing_steps(tmp_path, standin):
    p = _project(tmp_path, FLAG)
    scene, ebs = _build(p, tmp_path)
    e = _Engine(scene.read_text(encoding="utf-8"))
    for op, args in _ops(ebs[0].read_bytes(), 0):
        if op != 0x64:
            e.op(op, args)
    everything = ["base.png", "front.png", "f0.png", "f1.png", "f2.png", "f3.png"]
    assert e.tick() == e.tick() == everything                              # all four pictures at once, for good


def test_two_flags_keep_their_own_start_and_rate(tmp_path, standin):
    second = FLAG.replace('"flag"', '"second"').replace("art/f", "art/g") + "start = 2\nrate = 256\n"
    for i in range(4):
        (tmp_path / "art").mkdir(exist_ok=True)
        _png(tmp_path / "art" / f"g{i}.png", (64, 32))
    p = _project(tmp_path, FLAG + second)
    scene, ebs = _build(p, tmp_path)
    _e, seen = _play(scene, ebs[0].read_bytes(), 8)
    assert [s[2:] for s in seen] == [[f"f{t // 2 % 4}.png", f"g{(2 + t) % 4}.png"] for t in range(8)]


def test_it_starts_again_after_a_battle(tmp_path, standin):
    p = _project(tmp_path, FLAG + ENCOUNTER)
    scene, ebs = _build(p, tmp_path)
    raw = ebs[0].read_bytes()
    ops = [op for op, _a in _ops(raw, 10)]
    at = ops.index(0x5F)
    assert ops[at:at + 3] == [0x5F, 0x64, 0x61] and ops[at - 1] == 0x22    # behind the Wait(2) stock's own handler has
    assert ops.index(0xEC) > at                                            # and before the picture fades back in
    _e, seen = _play(scene, raw, 8, tag=10)
    assert [s[2:] for s in seen] == [[f"f{t // 2 % 4}.png"] for t in range(8)]


def test_every_language_starts_it(tmp_path, standin):
    p = _project(tmp_path, FLAG)
    _scene, ebs = _build(p, tmp_path, langs=build.LANGS)
    assert len(ebs) == len(build.LANGS) > 1
    want = T.resolve(p.raw)[0].ops(0)
    assert all(b.read_bytes().count(want) == 1 for b in ebs)


def test_a_room_without_one_is_untouched(tmp_path, standin):
    p = _project(tmp_path)
    scene, ebs = _build(p, tmp_path)
    assert "ANIMATION" not in scene.read_text(encoding="utf-8")
    assert not {op for op, _a in _ops(ebs[0].read_bytes(), 0)} & {0x5F, 0x61, 0x64}


def test_the_real_template_starts_it_first_in_main_init(tmp_path):
    """The same room on the game's own blank script (needs the user's extracted templates)."""
    p = _project(tmp_path, FLAG)
    scene, ebs = _build(p, tmp_path)
    raw = ebs[0].read_bytes()
    f = EbScript.from_bytes(raw).entry(0).func_by_tag(0)
    assert T.resolve(p.raw)[0].ops(0) in raw[f.abs_start:f.abs_end]
    ops = [op for op, _a in _ops(raw, 0)]
    assert ops.index(0x5F) < ops.index(0xEC)                               # before the first fade


# ============================================================================ a door: the same pictures, played once

DOOR = FLAG.replace('"flag"', '"gate"').replace("[100, 60]", "[40, 60]").replace("art/f", "art/d")
PULL = """
[[mechanism]]
name = "gate"
flag = 8800
mode = "toggle"
zone = [[-900, -600], [-700, -600], [-700, -800], [-900, -800]]
anim = [{ name = "gate", speed = 128, settle = "hidden" }]
show = ["front.png"]
open = { zone = [[0, -50], [1200, -50], [1200, -1000], [0, -1000]] }
"""


def _door_room(tmp_path, extra="", pull=PULL):
    (tmp_path / "art").mkdir(exist_ok=True)
    for i in range(4):
        _png(tmp_path / "art" / f"d{i}.png", (64, 32))
    return _project(tmp_path, DOOR + extra + pull)


class _Stage(_Engine):
    """The model with the ops a mechanism uses as well (``FieldMap.EBG_*``), run from its bytes: a Wait is that many
    ticks, and ``seen`` is the screen on each of them."""

    def op(self, op, a):
        a = [v - 65536 if v >= 32768 else v for v in a]
        if op == 0x5B:                                                     # ShowTile
            self.visible[a[0]] = bool(a[1])
        elif op == 0x63:                                                   # SetTileAnimationPause
            self.anims[a[0]]["hold"][a[1]] = a[2]
        elif op == 0x65:                                                   # RunTileAnimationEx
            an = self.anims[a[0]]
            an.update(flags=an["flags"] | self.ANIMATE | self.UNFINISHED, cur=a[1] << 8, counter=0)
            an["hold"][a[2]] = -1
            if (an["rate"] > 0 and a[2] < a[1]) or (an["rate"] < 0 and a[2] > a[1]):
                an["rate"] = -an["rate"]
        elif op in (0xE7, 0xCA):                                           # SetTileAnimationFrame, ResetTileAnimation
            an, shown = self.anims[a[0]], (a[1] if op == 0xE7 else 0 if a[1] else -1)
            an["flags"] = self.SINGLE
            if op == 0xCA:
                an.update(cur=0, rate=256, counter=0)
            for i, target in enumerate(an["targets"]):
                self.visible[target] = i == shown
        elif op != 0x9A:                                                   # EnablePathTriangle: the floor, not the screen
            super().op(op, a)

    def run(self, code) -> list:
        s = EbScript.from_bytes(_script([pack_entry(0, [(0, code + opcodes.RETURN)])]))
        seen = []
        for i in s.instrs(s.entry(0).func_by_tag(0)):
            if i.op == 0x22:
                seen += [self.tick() for _ in range(i.args[0])]
            elif i.op != 0x04:
                self.op(i.op, list(i.args))
        return seen


def _staged(p, tmp_path):
    scene, ebs = _build(p, tmp_path)
    (m,) = build.resolve_mechanisms(p)
    return m, _Stage(scene.read_text(encoding="utf-8")), ebs[0].read_bytes()


def _on(e) -> list:
    return [e.overlays[i].image for i, on in e.visible.items() if on]


def test_a_door_is_shut_on_entry_and_the_open_one_is_hidden(tmp_path, standin):
    p = _door_room(tmp_path)
    m, e, raw = _staged(p, tmp_path)
    assert len(_on(e)) == 6                                                # a .bgx loads all of it visible at once
    f = EbScript.from_bytes(raw).entry(0).func_by_tag(0)
    assert M.replay_block(m) in raw[f.abs_start:f.abs_end]                 # and the entry draws one state or the other
    e.run(M.settle(m, False))
    assert _on(e) == ["base.png", "d0.png"] == e.tick()
    e = _staged(p, tmp_path)[1]                                            # a later entry, the flag set
    e.run(M.settle(m, True))
    assert _on(e) == ["base.png", "front.png"] == e.tick()


def test_a_door_opens_once_picture_by_picture_and_ends_as_a_later_entry_finds_it(tmp_path, standin):
    p = _door_room(tmp_path)
    m, e, _raw = _staged(p, tmp_path)
    e.run(M.settle(m, False))
    seen = e.run(M.transition(m, True))
    assert seen == [["base.png", f"d{min(t // 2, 3)}.png"] for t in range(7)]     # two ticks each, never none, never two
    after = _on(e)
    assert after == ["base.png", "front.png"] == e.tick()
    fresh = _staged(p, tmp_path)[1]
    fresh.run(M.settle(m, True))
    assert _on(fresh) == after


def test_a_toggled_door_shuts_backwards_with_the_open_one_already_gone(tmp_path, standin):
    p = _door_room(tmp_path)
    m, e, _raw = _staged(p, tmp_path)
    e.run(M.settle(m, True))
    seen = e.run(M.transition(m, False))
    # the engine's own arithmetic, stock's doors too: half a picture back from 3.0 is 2.5, which shows picture 2
    assert seen == [["base.png", f"d{max(3 - (t + 1) // 2, 0)}.png"] for t in range(7)]
    assert _on(e) == ["base.png", "d0.png"] == e.tick()
    assert e.run(M.transition(m, True)) == [["base.png", f"d{min(t // 2, 3)}.png"] for t in range(7)]     # and again


def test_a_door_gets_the_highest_number_and_costs_a_flag_nothing(tmp_path, standin):
    """The service returns early on the tick a play-once animation ends, so every later one would miss it: a door the
    author wrote BEFORE a flag still comes after it."""
    p = _door_room(tmp_path, FLAG)
    assert [(t.name, i, t.once) for t, i, _b in build.tile_animation_layout(p)] == [("flag", 0, False), ("gate", 1, True)]
    m, e, raw = _staged(p, tmp_path)
    assert m.anims[0].index == 1
    f = EbScript.from_bytes(raw).entry(0).func_by_tag(0)
    starts = T.resolve(p.raw)[0].ops(0)
    assert raw[f.abs_start:f.abs_end].count(starts) == 1 and T.resolve(p.raw)[1].ops(1) == b""
    e.run(starts + M.settle(m, False))
    flag = [s[1] for s in e.run(M.transition(m, True)) + [e.tick() for _ in range(5)]
            for s in [[x for x in s if x == "base.png" or x.startswith("f") and x != "front.png"]]]
    assert flag == [f"f{t // 2 % 4}.png" for t in range(12)]


def _mech_problems(p):
    out = []
    build._validate_mechanisms(p, out)
    return out


@pytest.mark.parametrize("anim, says", [
    ('{ name = "gat" }', "names no [[tile_animation]]"),
    ('{ name = "" }', "the `name` of one of"),
    ('{ name = "gate", index = 0 }', "a name OR an index"),
    ('{ name = "gate", range = [0, 4] }', "picture 4 -- it has 4, 0 to 3"),
    ('{ name = "gate", range = [0] }', "range = [first, last]"),
    ('{ name = "gate", settle = 9 }', "picture 9"),
    ('{ name = "gate", rate = 128 }', "anim key(s) 'rate'"),
    ('{ name = "gate" }, { name = "gate" }', "listed twice"),
    ('{ index = 0, range = [0, 3] }', "a room with its own art names one"),
])
def test_a_door_row_is_checked(tmp_path, anim, says):
    p = _door_room(tmp_path, pull=PULL.replace('{ name = "gate", speed = 128, settle = "hidden" }', anim))
    assert any(says in x for x in _mech_problems(p)), _mech_problems(p)


def test_a_good_door_is_silent_and_a_donor_scene_has_none(tmp_path):
    p = _door_room(tmp_path)
    assert _mech_problems(p) == [] == T.problems(p.raw)
    p.raw["field"]["borrow_bg"] = "alxt_map016_at_mrs_0"
    assert any("the game's own scene" in x for x in _mech_problems(p))


def test_a_doors_speed_is_the_mechanisms(tmp_path):
    p = _door_room(tmp_path)
    p.raw["tile_animation"][0].update(rate=64, start=1)
    (why,) = T.problems(p.raw)
    assert "rate and start" in why and "[[mechanism]] 'gate' plays it once" in why


def test_two_mechanisms_cannot_share_a_door(tmp_path):
    p = _door_room(tmp_path, pull=PULL + PULL.replace('name = "gate"\nflag = 8800', 'name = "other"\nflag = 8801'))
    assert any("all play anim 'gate'" in x for x in _mech_problems(p)), _mech_problems(p)
