"""[[mechanism]] (board #2) -- switch-driven world state: a lever / lamp / bell that changes the room VISIBLY (tile
overlays shown / hidden, a donor tile animation played) and PHYSICALLY (walkmesh triangles opened / closed), sets a save
flag, and keeps the end state on every later entry.

Layers under test:
  * content.mechanism -- the pure emitters: the re-entry replay (drawn against the scene's LOAD state: a novel .bgx
    loads every overlay visible, a .bgs its own Active bits + every animation's frame 0, a borrow is unknown -> both
    ways), the fire (stock 704's order: close first, animate + wait, settle, swap tiles, open last, then the flag),
    the animation's direction sign, the chunked Wait, once vs toggle, a once zone that retires;
  * scene.bgs.parse_anim_frames / overlays_visible_at_load -- the donor scene's frame lists and load state;
  * build._mechanism_problems / _validate_mechanisms -- the closed key set, the offline shape check and the option
    cross-reference ([[choice]] and [ate], with or without [[mechanism]] rows);
  * build.resolve_mechanisms -- layer images -> overlay indices, pickers -> triangle ids, every index range-checked
    (no tile or triangle op bounds-checks its index, nor the animation ops their FRAME: a bad one THROWS in-game);
  * build.build_script / build_mod -- the replay in Main_Init AFTER [startup]'s presets, in the after-battle handler
    behind a Wait(2), the press zone, a [[choice]] / [ate] option that pulls a lever;
  * build._lint_mechanisms / lint_logic / lint_flag_bands / lint_all -- stranded content (and only mechanism-closed
    triangles blamed), a refused index surfacing as a lint error, the flag lints.
The stock grounding (704 Ice Cavern's door, 302, 2214, Fossil Roo's 1418 toggles) is studies/mechanism/PLAN.md.
"""
from __future__ import annotations

import struct

import pytest

from ff9mapkit import build
from ff9mapkit.content import event as E
from ff9mapkit.content import mechanism as M
from ff9mapkit.content import region as R
from ff9mapkit.eb import EbScript, opcodes
from ff9mapkit.scene import bgs as BGS

FLAG = 8800


def _enc(op, *args):
    return opcodes.encode(op, *args)


def _mech(**kw):
    base = dict(name="m", flag=FLAG)
    base.update(kw)
    return M.Mechanism(**base)


# ============================================================================ the emitters

def test_the_replay_bytes_are_pinned():
    """Calibrated by hand: IF(GLOB_BOOL 8800) { } ELSE { ShowTile(1, off); EnablePathTriangle(0, off) } -- a bridge
    that shows overlay 1 and opens triangle 0 when ON hides / closes both while OFF."""
    m = _mech(show=[1], open_tris=[0])
    assert M.replay_block(m).hex() == "05e460227f0203000109005b0001009a00000000"


def test_a_novel_scene_replay_only_hides_and_closes():
    """A novel .bgx loads every overlay visible and every triangle open, so neither state SHOWS or OPENS."""
    m = _mech(show=[3], hide=[4], open_tris=[10, 11], close_tris=[20])
    on, off = M.settle(m, True), M.settle(m, False)
    assert on == _enc(M.SHOW_TILE, 4, 0) + _enc(M.ENABLE_PATH_TRIANGLE, 20, 0)
    assert off == _enc(M.SHOW_TILE, 3, 0) + _enc(M.ENABLE_PATH_TRIANGLE, 10, 0) + _enc(M.ENABLE_PATH_TRIANGLE, 11, 0)
    assert M.replay_block(m) == R.if_else(R.cond_truthy(M.FLAG_CLASS, FLAG), on, off)


def test_a_donor_scene_replay_shows_what_loads_hidden():
    """A .bgs loads some overlays hidden (2214's solved branch shows its shipped-hidden 20-22): a state SHOWS the
    overlays it wants that load hidden, and skips hiding the ones already hidden. Unknown load state: both ways."""
    m = _mech(show=[3, 5], hide=[4, 6], load_hidden=frozenset({5, 6}))
    assert M.state_tiles(m, True) == _enc(M.SHOW_TILE, 4, 0) + _enc(M.SHOW_TILE, 5, 1)
    assert M.state_tiles(m, False) == _enc(M.SHOW_TILE, 3, 0) + _enc(M.SHOW_TILE, 6, 1)
    u = _mech(show=[3], hide=[4], load_hidden=None)
    assert M.state_tiles(u, True) == _enc(M.SHOW_TILE, 4, 0) + _enc(M.SHOW_TILE, 3, 1)
    assert M.state_tiles(u, False) == _enc(M.SHOW_TILE, 3, 0) + _enc(M.SHOW_TILE, 4, 1)


@pytest.mark.parametrize("settle,expect", [
    ("last", (M.SET_TILE_ANIMATION_FRAME, 2, 4)),
    ("hidden", (M.RESET_TILE_ANIMATION, 2, 0)),          # 704's door: the last frame is the open doorway
    (3, (M.SET_TILE_ANIMATION_FRAME, 2, 3)),
])
def test_an_animation_rests_on_its_frame_and_is_never_replayed(settle, expect):
    a = M.Anim(2, 0, 4, settle=settle)
    assert a.rest(True) == _enc(*expect)
    assert _enc(M.RUN_TILE_ANIMATION_EX, 2, 0, 4) not in M.replay_block(_mech(anims=[a]))


def test_the_off_rest_leaves_the_load_state_alone():
    """Stock 704's shut branch has no animation op: frame 0 at rest IS the load state, and which frames show then is the
    donor .bgs's own Active bits (2214 ships all four frames visible -- SetTileAnimationFrame(a, 0) would hide three)."""
    assert M.Anim(2, 0, 4).rest(False) == b""
    assert M.Anim(2, 4, 0).rest(False) == _enc(M.SET_TILE_ANIMATION_FRAME, 2, 4)      # a reversed range rests on 4
    assert M.settle(_mech(anims=[M.Anim(0, 0, 4)], open_tris=[212]), False) == _enc(M.ENABLE_PATH_TRIANGLE, 212, 0)


def test_the_rate_sign_is_the_direction():
    """SetTileAnimationSpeed runs after RunTileAnimationEx and overwrites the direction the range op chose, so its sign
    must follow end - start (stock: (0,4) at +80, (4,0) at -80) -- else a reversed range runs off the end and never
    stops."""
    a = M.Anim(1, 0, 4, speed=128)
    assert a.play(True).endswith(_enc(M.RUN_TILE_ANIMATION_EX, 1, 0, 4) + _enc(M.SET_TILE_ANIMATION_SPEED, 1, 128))
    assert a.play(False).endswith(_enc(M.RUN_TILE_ANIMATION_EX, 1, 4, 0) + _enc(M.SET_TILE_ANIMATION_SPEED, 1, -128))
    r = M.Anim(1, 4, 0, speed=80)                           # a reversed range: forward plays 4 -> 0 at -80
    assert r.play(True).endswith(_enc(M.RUN_TILE_ANIMATION_EX, 1, 4, 0) + _enc(M.SET_TILE_ANIMATION_SPEED, 1, -80))
    assert r.play(False).endswith(_enc(M.RUN_TILE_ANIMATION_EX, 1, 0, 4) + _enc(M.SET_TILE_ANIMATION_SPEED, 1, 80))


def test_every_play_first_restores_both_endpoint_holds():
    """RunTileAnimationEx writes -1 into its end frame's hold; a play the Wait cuts short (the booster, another camera,
    a settle op) leaves it, and the next play through that frame stops at once. Each play rewrites both endpoints'
    holds with the donor's own values first, so a stale marker never outlives the next pull."""
    a = M.Anim(3, 0, 4, first_hold=1, last_hold=2)
    reset = _enc(M.SET_TILE_ANIMATION_PAUSE, 3, 0, 1) + _enc(M.SET_TILE_ANIMATION_PAUSE, 3, 4, 2)
    assert a.play(True) == reset + _enc(M.RUN_TILE_ANIMATION_EX, 3, 0, 4) + _enc(M.SET_TILE_ANIMATION_SPEED, 3, 256)
    assert a.play(False).startswith(reset)
    assert M.Anim(3, 2, 2).play(True).count(bytes([M.SET_TILE_ANIMATION_PAUSE])) == 1    # one endpoint, one reset


def test_ticks_count_advances_holds_and_the_stop_read():
    assert M.Anim(0, 0, 4).ticks() == 5                      # 4 advances + the tick that reads the stop marker
    assert M.Anim(0, 0, 4, speed=128).ticks() == 9           # two advances a frame
    assert M.Anim(0, 0, 4, speed=96).ticks() == 12           # ceil(4 * 256 / 96) = 11 advances
    assert M.Anim(0, 0, 4, hold=3).ticks() == 13             # each advance holds 3 ticks
    assert M.Anim(0, 4, 0).ticks() == 5


def test_a_long_wait_is_chunked_to_the_one_byte_operand():
    """Wait's operand is one byte and EBin.wait clamps 255 to 254 (Wait(255) == Wait(254)): 254 is the largest EXACT
    chunk -- a 255 chunk waits one tick short, and the settle op then beats the stop marker."""
    assert M.wait(600) == opcodes.wait(254) + opcodes.wait(254) + opcodes.wait(92)
    assert M.wait(254) == opcodes.wait(254) and M.wait(255) == opcodes.wait(254) + opcodes.wait(1)
    assert M.wait(0) == b""
    slow = _mech(anims=[M.Anim(0, 0, 255, speed=1)], show=[1])         # ~65k ticks: the build used to raise
    assert opcodes.wait(254) in M.transition(slow, True) and opcodes.wait(255) not in M.transition(slow, True)


def test_the_fire_runs_in_stock_704s_order():
    """Sound, close what closes FIRST, play the animation and wait it out, swap the tiles, open what opens LAST."""
    a = M.Anim(0, 0, 4)
    m = _mech(show=[1], hide=[2], anims=[a], open_tris=[212], close_tris=[7], sfx=1312)
    t = M.transition(m, True)
    from ff9mapkit.content.savepoint import act_sfx
    pieces = [act_sfx(1312), _enc(M.ENABLE_PATH_TRIANGLE, 7, 0), a.play(True), opcodes.wait(5),
              _enc(M.SHOW_TILE, 1, 1), _enc(M.SHOW_TILE, 2, 0), _enc(M.ENABLE_PATH_TRIANGLE, 212, 1)]
    assert t == b"".join(pieces)
    back = M.transition(m, False)                          # the toggle's way back: mirrored, animation reversed
    assert back == b"".join([act_sfx(1312), _enc(M.ENABLE_PATH_TRIANGLE, 212, 0), a.play(False), opcodes.wait(5),
                             _enc(M.SHOW_TILE, 1, 0), _enc(M.SHOW_TILE, 2, 1), _enc(M.ENABLE_PATH_TRIANGLE, 7, 1)])


def test_the_pull_ends_where_the_replay_draws():
    """A `settle` other than the last frame is applied after the wait (302: Wait(6); ResetTileAnimation(0,0)), so the
    moment after the pull looks like every later entry. Two animations wait one extra tick (a stop marker ends that
    tick's service early for the ones after it)."""
    a, b = M.Anim(0, 0, 4, settle="hidden"), M.Anim(1, 0, 2, settle=1)
    t = M.transition(_mech(anims=[a, b]), True)
    assert t == a.play(True) + b.play(True) + opcodes.wait(6) + a.rest(True) + b.rest(True)
    assert M.transition(_mech(anims=[M.Anim(0, 0, 4)]), True).endswith(opcodes.wait(5))     # "last": nothing to settle


def test_a_once_lever_fires_once_and_a_toggle_flips():
    m = _mech(show=[1])
    on = M.transition(m, True) + E.set_flag(FLAG, 1, flag_class=M.FLAG_CLASS)
    assert M.fire_body(m) == R.if_block(R.cond_not(M.FLAG_CLASS, FLAG), on)
    t = _mech(show=[1], mode="toggle")
    off = M.transition(t, False) + E.set_flag(FLAG, 0, flag_class=M.FLAG_CLASS)
    assert M.fire_body(t) == R.if_else(R.cond_not(M.FLAG_CLASS, FLAG), on, off)


def test_the_press_zone_retires_a_once_lever_and_keeps_a_toggle():
    z = [[0, 0], [100, 0], [100, -100], [0, -100]]
    assert M.trigger_spec(_mech(show=[1])) is None                 # no zone: only a [[choice]] option pulls it
    once = M.trigger_spec(_mech(show=[1], zone=z, bubble=True))
    assert once["requires_flag"] == FLAG and once["requires_set"] is False and once["retire_flag"] == FLAG
    assert once["action"] and once["lock"] and once["bubble"] and once["once_flag"] is None
    toggle = M.trigger_spec(_mech(show=[1], zone=z, mode="toggle"))
    assert toggle["requires_flag"] is None and toggle["retire_flag"] is None


def test_a_retired_region_defines_no_quad_and_drops_its_bubble():
    """Stock stops creating a solved puzzle's trigger (InitRegion inside `if !flag`): the quad is defined only while the
    flag is clear, and the "!" companion returns before the Bubble once the flag is set (the pull drops it at once)."""
    z = [(0, 0), (100, 0), (100, -100), (0, -100)]
    entry = R.build_region_entry(z, b"\x04", tag=R.INTERACT_TAG, init_body=R.gated_set_region(z, M.FLAG_CLASS, FLAG),
                                 bubble=True,
                                 bubble_gate=R.if_block(R.cond_truthy(M.FLAG_CLASS, FLAG), opcodes.RETURN))
    gate = R.if_block(R.cond_truthy(M.FLAG_CLASS, FLAG), opcodes.RETURN)
    assert R.gated_set_region(z, M.FLAG_CLASS, FLAG) in entry
    assert gate + opcodes.bubble(1) in entry
    plain = R.build_region_entry(z, b"\x04", tag=R.INTERACT_TAG, bubble=True)
    assert gate not in plain and R.set_region(z) in plain


# ============================================================================ the donor scene (.bgs)

def _bgs_bytes(overlay_flags, anims, cameras=1) -> bytes:
    """A minimal .bgs: the 52-byte header, 56-byte overlays (only their flags byte set), 16-byte animations, their
    (target, hold) frames, ``cameras`` 52-byte camera blocks."""
    n_ov, n_an = len(overlay_flags), len(anims)
    ov_off = 52
    an_off = ov_off + n_ov * 56
    fr_off = an_off + n_an * 16
    anim_blob, frames_blob = b"", b""
    for frames in anims:
        anim_blob += struct.pack("<IIhHI", len(frames) << 8, 0, 256, 0, fr_off + len(frames_blob))
        frames_blob += b"".join(struct.pack("<Bb", t, h) for t, h in frames)
    cam_off = fr_off + len(frames_blob)
    header = struct.pack("<6H4I12h", 0, 0, n_an, n_ov, 0, cameras, an_off, ov_off, 0, cam_off, *([0] * 12))
    overlays = b"".join(struct.pack("<I", f) + bytes(52) for f in overlay_flags)
    return header + overlays + anim_blob + frames_blob + bytes(52 * cameras)


#: overlays 0 and 3 ship Active; anim 0 runs over overlays 1, 2 (frame 0 -> overlay 1, forced on at load) with a 3-tick
#: hold on its second frame; anim 1 over 4 alone. Loads hidden: 2 (anim 0's frame 1) -- and 4? anim 1's frame 0: shown.
_SCENE = _bgs_bytes([2, 0, 0, 2, 0, 0], [[(1, 1), (2, 3)], [(4, 1)]])


def test_the_scene_parsers_read_frames_and_the_load_state():
    assert BGS.parse_anim_frames(_SCENE) == [[(1, 1), (2, 3)], [(4, 1)]]
    assert BGS.overlays_visible_at_load(_SCENE) == {0, 1, 3, 4}          # Active bits + each animation's frame 0


# ============================================================================ validation

_ROOM = """
[field]
id = 30996
name = "MECH"
area = 11

[camera]
pitch = 45

[walkmesh]
quad = [[-1200, -50], [1200, -50], [1200, -1000], [-1200, -1000]]

[player]
spawn = [{spawn}]

[[layers]]
image = "art/base.png"
z = 4000

[[layers]]
image = "art/bridge.png"
z = 3000

[[flag]]
name = "lever"
index = {flag}
{extra}
"""

_BRIDGE = """
[[mechanism]]
name = "bridge"
flag = "lever"
zone = [[-900, -600], [-700, -600], [-700, -800], [-900, -800]]
show = ["bridge.png"]
open = {{ zone = [[0, -50], [1200, -50], [1200, -1000], [0, -1000]] }}
{more}
"""


def _project(tmp_path, extra="", *, spawn="-800, -300"):
    t = tmp_path / "m.field.toml"
    t.write_text(_ROOM.format(spawn=spawn, flag=FLAG, extra=extra), encoding="utf-8")
    return build.FieldProject.load(t)


def _native(tmp_path, extra="", scene=_SCENE):
    """The room as a --native fork: `[field] bgs` = a synthetic donor scene (its [[layers]] are then not overlays)."""
    (tmp_path / "scene.bgs").write_bytes(scene)
    p = _project(tmp_path, extra)
    p.raw["field"]["bgs"] = "scene.bgs"
    return p


def _bridge(more=""):
    return _BRIDGE.format(more=more)


def _problems(project):
    out = []
    build._validate_mechanisms(project, out)
    return out


@pytest.mark.parametrize("row,msg", [
    ('flag = "lever"\nshow = [0]', "needs a `name`"),
    ('name = "x"\nshow = [0]', "needs a `flag`"),
    ('name = "x"\nflag = 99999\nshow = [0]', "is not a gEventGlobal bit"),
    ('name = "x"\nflag = "lever"\nmode = "latch"\nshow = [0]', 'mode = \'latch\''),
    ('name = "x"\nflag = "lever"\nzone = [[0, 0], [1, 1]]\nshow = [0]', "zone must be 4"),
    ('name = "x"\nflag = "lever"\nzone = [[0, 0], [1, 1], [2], [3, 3]]\nshow = [0]', "zone must be 4"),
    ('name = "x"\nflag = "lever"\nshow = "bridge.png"', "show must be a list"),
    ('name = "x"\nflag = "lever"\nshow = [-1]', "show must be a list"),
    ('name = "x"\nflag = "lever"', "changes nothing"),
    ('name = "x"\nflag = "lever"\nshow = [0]\nsfx = -4', "sfx = -4"),
    ('name = "x"\nflag = "lever"\nopen = { floor = 0, wall = 1 }', "open = { floor"),
    ('name = "x"\nflag = "lever"\nclose = { tris = [] }', "close.tris must be a list"),
    ('name = "x"\nflag = "lever"\nclose = { tris = [0], floor = 0 }', "`tris` OR a floor / zone"),
    ('name = "x"\nflag = "lever"\nopen = { floor = true }', "open.floor = True"),
    ('name = "x"\nflag = "lever"\nopen = { zone = [[0, 0], [1, 1]] }', "open.zone must be 3"),
    ('name = "x"\nflag = "lever"\nopen = { zone = [[0, 0], [1], [2, 2]] }', "open.zone must be 3"),
    ('name = "x"\nflag = "lever"\nopen = { zone = [[0, 0], ["a", 1], [2, 2]] }', "open.zone must be 3"),
    ('name = "x"\nflag = "lever"\nopen = { zone = [[0, 0, 0], [1, 1, 1], [2, 2, 2]] }', "open.zone must be 3"),
    ('name = "x"\nflag = "lever"\nanim = [{ index = 0, range = [0, 4] }]', "only a --native fork's scene"),
    ('name = "x"\nflag = "lever"\nanim = [{ index = 0 }]', "anim rows are"),
    ('name = "x"\nflag = "lever"\nshow = [0]\nbubble = true', "bubble needs a zone"),
    ('name = "x"\nflag = "lever"\nshow = [0]\nrequires_flag = "lever"', "'requires_flag' is not a key"),
    ('name = "x"\nflag = "lever"\nshow = [0]\nshwo = [1]\nset_flag = ["lever", 1]', "'set_flag', 'shwo' are not keys"),
])
def test_validate_reports_a_bad_row(tmp_path, row, msg):
    p = _project(tmp_path, "\n[[mechanism]]\n" + row + "\n")
    probs = _problems(p)
    assert any(msg in s for s in probs), probs
    assert any(msg in s for s in build.validate(p)), "validate() must carry the mechanism check"


@pytest.mark.parametrize("anim,msg", [
    ("{ index = 0, range = [0, 1], speed = 0 }", "anim speed = 0"),
    ("{ index = 0, range = [0, 1], speed = 257 }", "anim speed = 257"),
    ("{ index = 0, range = [0, 1], speed = -256 }", "anim speed = -256"),
    ('{ index = 0, range = [0, 1], settle = "gone" }', "anim settle = 'gone'"),
    ("{ index = 0, range = [0, 1], loop = true }", "anim key(s) 'loop'"),
])
def test_anim_rows_are_checked_on_a_native_fork(tmp_path, anim, msg):
    probs = _problems(_native(tmp_path, f'\n[[mechanism]]\nname = "x"\nflag = "lever"\nanim = [{anim}]\n'))
    assert any(msg in s for s in probs), probs
    assert not any("only a --native" in s for s in probs)


def test_a_verbatim_fork_and_a_donor_scene_named_by_image_are_refused(tmp_path):
    p = _project(tmp_path, _bridge())
    p.raw["verbatim_eb"] = {"us": "x.eb"}
    assert any("verbatim fork" in s for s in _problems(p))
    p = _project(tmp_path, _bridge())
    p.raw["field"]["borrow_bg"] = "FBG_N00_TEST"
    assert any("a BG-borrow field runs the donor's scene" in s for s in _problems(p))
    assert any("a --native field runs the donor's scene" in s for s in _problems(_native(tmp_path, _bridge())))


def test_a_borrow_overlay_index_needs_whole_donor_counts_at_validate(tmp_path):
    p = _project(tmp_path, '\n[[mechanism]]\nname = "x"\nflag = "lever"\nhide = [5]\n')
    p.raw["field"]["borrow_bg"] = "FBG_N00_TEST"
    assert any("needs [field] borrow_scene_counts" in s for s in _problems(p))
    p.raw["field"]["borrow_scene_counts"] = ["6", 0]
    assert any("needs [field] borrow_scene_counts" in s for s in _problems(p))
    p.raw["field"]["borrow_scene_counts"] = [6, 0]
    assert _problems(p) == []


def test_names_are_unique_and_an_option_must_name_a_mechanism(tmp_path):
    p = _project(tmp_path, _bridge() + _bridge() + '\n[[choice]]\nzone = [[0,0],[100,0],[100,-100],[0,-100]]\n'
                                                   'prompt = "?"\noptions = [{ text = "Pull", mechanism = "brige" }]\n')
    probs = _problems(p)
    assert any("two mechanisms share the name" in s for s in probs), probs
    assert any("mechanism = 'brige' names no [[mechanism]]" in s for s in probs), probs


def test_an_option_naming_a_mechanism_is_checked_with_no_mechanism_rows(tmp_path):
    """The build raises on an option that names no mechanism, so validate must catch it even with no rows at all --
    in a [[choice]] and in an [ate] menu."""
    p = _project(tmp_path, '\n[[choice]]\nzone = [[0,0],[100,0],[100,-100],[0,-100]]\nprompt = "?"\n'
                           'options = [{ text = "Pull", mechanism = "bridge" }]\n'
                           '\n[ate]\noptions = [{ text = "Pull", mechanism = "gate" }]\n')
    probs = _problems(p)
    assert any("[[choice]] #0 option 0: mechanism = 'bridge' names no" in s for s in probs), probs
    assert any("[ate] option 0: mechanism = 'gate' names no" in s for s in probs), probs


def test_a_good_room_validates_clean(tmp_path):
    p = _project(tmp_path, _bridge())
    assert _problems(p) == []


# ============================================================================ resolution (every index range-checked)

def test_layer_images_resolve_to_their_overlay_position(tmp_path):
    p = _project(tmp_path, _bridge('hide = ["art/base.png", 0]'))
    (m,) = build.resolve_mechanisms(p)
    assert m.show == [1] and m.hide == [0, 0]                      # by basename, by full path, by index
    assert m.open_tris == [0] and m.close_tris == []                # the quad's +x triangle, picked by centre
    assert m.flag == FLAG and m.zone and m.sfx is None and m.load_hidden == frozenset()


@pytest.mark.parametrize("more,msg", [
    ('hide = ["nope.png"]', "names no [[layers]] image"),
    ("hide = [2]", "overlay 2 is out of range (the scene has 2)"),
    ("close = { tris = [2] }", "are not triangles of the walkmesh (it has 2)"),
    ('close = { floor = "deck" }', "names no floor"),
    ("close = { floor = 3 }", "the walkmesh has 1 floor"),
])
def test_an_index_the_engine_would_throw_on_is_a_build_error(tmp_path, more, msg):
    p = _project(tmp_path, _bridge(more))
    with pytest.raises(build.BuildError, match=msg.replace("[", r"\[").replace("(", r"\(").replace(")", r"\)")):
        build.resolve_mechanisms(p)


def test_an_image_two_layers_share_is_ambiguous(tmp_path):
    p = _project(tmp_path, _bridge())
    p.raw["layers"].append({"image": "other/bridge.png", "z": 10})
    with pytest.raises(build.BuildError, match="names more than one"):
        build.resolve_mechanisms(p)


def test_a_borrow_overlay_needs_the_donor_counts(tmp_path):
    p = _project(tmp_path, '\n[[mechanism]]\nname = "x"\nflag = "lever"\nhide = [5]\n')
    p.raw["field"]["borrow_bg"] = "FBG_N00_TEST"
    with pytest.raises(build.BuildError, match="borrow_scene_counts"):
        build._mechanism_overlay(p, 5, "w")
    p.raw["field"]["borrow_scene_counts"] = [6, 0]
    assert build._mechanism_overlay(p, 5, "w") == 5
    with pytest.raises(build.BuildError, match="out of range"):
        build._mechanism_overlay(p, 6, "w")


_NATIVE_ROW = '\n[[mechanism]]\nname = "door"\nflag = "lever"\n{body}\n'


def test_a_native_fork_resolves_against_its_donor_scene(tmp_path):
    p = _native(tmp_path, _NATIVE_ROW.format(body='show = [5]\nhide = [3]\nanim = [{ index = 0, range = [0, 1] }]'))
    (m,) = build.resolve_mechanisms(p)
    assert m.load_hidden == frozenset({2, 5})
    assert m.anims[0].hold == 3                                    # the donor's 3-tick frame
    assert (m.anims[0].first_hold, m.anims[0].last_hold) == (1, 3)  # the donor's own endpoint holds, restored each play
    assert M.state_tiles(m, True) == _enc(M.SHOW_TILE, 3, 0) + _enc(M.SHOW_TILE, 5, 1)
    assert M.state_tiles(m, False) == b""                          # the OFF state IS the donor's load look
    p = _native(tmp_path, _NATIVE_ROW.format(body='mode = "toggle"\nanim = [{ index = 0, range = [1, 0] }]'))
    (m,) = build.resolve_mechanisms(p)
    assert (m.anims[0].first_hold, m.anims[0].last_hold) == (3, 1)
    assert m.anims[0].play(True).startswith(_enc(M.SET_TILE_ANIMATION_PAUSE, 0, 1, 3) + _enc(M.SET_TILE_ANIMATION_PAUSE, 0, 0, 1))


@pytest.mark.parametrize("body,msg", [
    ("anim = [{ index = 2, range = [0, 0] }]", "anim 2 is out of range (the scene has 2)"),
    ("anim = [{ index = 0, range = [0, 2] }]", "anim 0 range frame 2 is past its 2 frame"),
    ("anim = [{ index = 0, range = [5, 0] }]", "anim 0 range frame 5 is past its 2 frame"),
    ("anim = [{ index = 1, range = [0, 0], settle = 1 }]", "anim 1 settle frame 1 is past its 1 frame"),
    ("show = [6]", "overlay 6 is out of range (the scene has 6)"),
])
def test_a_donor_index_or_frame_the_engine_would_throw_on_is_a_build_error(tmp_path, body, msg):
    p = _native(tmp_path, _NATIVE_ROW.format(body=body))
    with pytest.raises(build.BuildError, match=msg.replace("[", r"\[").replace("(", r"\(").replace(")", r"\)")):
        build.resolve_mechanisms(p)


# ============================================================================ through the build

def _eb(p):
    (_mes, txids, ev, cs, ch, oe, ate, chest, gw, coop, sp, bh, ni) = build.collect_text(p)
    return build.build_script(p, "us", txids, event_txids=ev, cutscene_txids=cs, choice_txids=ch,
                              on_entry_txids=oe, ate_txids=ate, chest_txids=chest, gateway_txids=gw,
                              coop_txids=coop, savepoint_txids=sp, behavior_txids=bh, numinput_txids=ni)


def _func(out, tag, entry=0):
    f = EbScript.from_bytes(out).entry(entry).func_by_tag(tag)
    return None if f is None else out[f.abs_start:f.abs_end]


def test_the_replay_opens_main_init_and_the_press_zone_carries_the_fire(tmp_path):
    p = _project(tmp_path, _bridge())
    out = _eb(p)
    (m,) = build.resolve_mechanisms(p)
    assert _func(out, 0).startswith(M.replay_block(m))
    assert M.fire_body(m) in out
    assert R.gated_set_region(m.zone, M.FLAG_CLASS, FLAG) in out          # the once lever's quad retires
    assert _func(out, 10) is None                       # no battles -> no after-battle handler to replay in


def test_the_replay_reads_the_flag_after_startup_presets_it(tmp_path):
    """[startup] is a later offset-0 prepend (it runs FIRST); the replay must see the asserted beat."""
    p = _project(tmp_path, _bridge() + '\n[startup]\nflags = [{ flag = "lever", value = 1 }]\n')
    init = _func(_eb(p), 0)
    (m,) = build.resolve_mechanisms(p)
    preset = E.set_flag(FLAG, 1, flag_class=M.FLAG_CLASS)
    assert 0 <= init.find(preset) < init.find(M.replay_block(m)), init[:96].hex()


def test_a_battle_field_replays_after_the_fight_behind_a_wait(tmp_path):
    """Everything resets on the return from a battle; stock 704 / 302 replay in Main_Reinit after a Wait(2)."""
    p = _project(tmp_path, _bridge() + "\n[encounter]\nscene = 67\n")
    out = _eb(p)
    (m,) = build.resolve_mechanisms(p)
    assert opcodes.wait(2) + M.replay_block(m) in _func(out, 10)
    assert _func(out, 0).startswith(M.replay_block(m))


def test_a_choice_option_pulls_the_lever(tmp_path):
    p = _project(tmp_path, '\n[[mechanism]]\nname = "gate"\nflag = "lever"\nmode = "toggle"\nclose = { tris = [1] }\n'
                           '\n[[npc]]\nname = "Lever"\npreset = "vivi"\npos = [600, -500]\n'
                           '\n[[choice]]\nnpc = "Lever"\nprompt = "Pull it?"\n'
                           'options = [{ text = "Pull", mechanism = "gate" }, { text = "Leave it" }]\n')
    assert [s for s in build.validate(p) if "image not found" not in s] == []     # the art is not part of this
    out = _eb(p)
    (m,) = build.resolve_mechanisms(p)
    assert m.mode == "toggle" and m.zone is None and m.close_tris == [1]
    assert out.count(M.fire_body(m)) == 1                # in the option body only (no press zone of its own)
    assert _func(out, 0).startswith(M.replay_block(m))


def test_an_ate_option_pulls_the_lever(tmp_path):
    p = _project(tmp_path, '\n[[mechanism]]\nname = "gate"\nflag = "lever"\nclose = { tris = [1] }\n'
                           '\n[ate]\noptions = [{ text = "Pull", mechanism = "gate" }, { text = "No" }]\n')
    assert _problems(p) == []
    out = _eb(p)
    (m,) = build.resolve_mechanisms(p)
    assert out.count(M.fire_body(m)) == 1


GATE = '\n[[mechanism]]\nname = "gate"\nflag = "lever"\nclose = { tris = [1] }\n'
GUARD = '\n[[npc]]\nname = "Guard"\npreset = "vivi"\npos = [600, -500]\n'


def _scene(head, steps):
    return GATE + GUARD + f'\n[[cutscene]]\n{head}once = false\nrequires_flag_clear = "lever"\nsteps = [{steps}]\n'


@pytest.mark.parametrize("head", ["", 'actors = ["Guard"]\n'])           # voices only, and with a cast
def test_a_scene_step_works_the_door_between_its_neighbours(tmp_path, head):
    p = _project(tmp_path, _scene(head, '{ wait = 41 }, { mechanism = "gate" }, { wait = 43 }'))
    assert [s for s in build.validate(p) if "image not found" not in s] == []
    out = _eb(p)
    (m,) = build.resolve_mechanisms(p)
    body = M.fire_body(m)
    assert out.count(body) == 1                          # in the scene only
    at = out.index(body)
    assert out.rfind(opcodes.wait(41), 0, at) >= 0 and out.find(opcodes.wait(43), at + len(body)) >= 0
    assert not [s for s in build._lint_mechanism_flags(p.raw)]


def test_the_scene_and_the_door_can_share_one_flag(tmp_path):
    """``requires_flag_clear`` on the scene and the pull that sets it: the flag counts as set by this field, and naming it
    in the scene's set_flags as well is no second writer. Without the step it is one, and the note says so."""
    p = _project(tmp_path, _scene("set_flags = [{ flag = \"lever\", value = 1 }]\n", '{ mechanism = "gate" }'))
    assert not build._lint_mechanism_flags(p.raw)
    p = _project(tmp_path, _scene("set_flags = [{ flag = \"lever\", value = 1 }]\n", '{ wait = 4 }'))
    assert any("cutscene set_flags" in s for s in build._lint_mechanism_flags(p.raw))


@pytest.mark.parametrize("steps,msg", [
    ('{ mechanism = "door" }', "[[cutscene]] #0 step 0: mechanism = 'door' names no [[mechanism]]"),
    ('{ mechanism = 3 }', "the name of one [[mechanism]] (a string)"),
    ('{ wait = 1 }, { set_flag = [8800, 1] }, { mechanism = "gate" }', "step 2: pulls [[mechanism]] 'gate', but an earlier"),
])
def test_a_scene_step_is_checked(tmp_path, steps, msg):
    bad = _problems(_project(tmp_path, _scene("", steps)))
    assert any(msg in s for s in bad), bad


def test_a_scene_may_set_other_flags_or_this_one_afterwards(tmp_path):
    assert _problems(_project(tmp_path, _scene("", '{ set_flag = [8801, 1] }, { mechanism = "gate" }, { set_flag = [8800, 1] }'))) == []


def test_the_whole_build_ships_the_mechanism(tmp_path):
    """build_mod end to end (the art present): the .eb it writes carries the replay and the pull, and the walkmesh
    its mechanism indexes is the one it ships."""
    from ff9mapkit.scene import placeholder as PH
    from ff9mapkit.scene import bgi
    p = _project(tmp_path, _bridge() + "\n[encounter]\nscene = 67\n")
    cam = build.resolve_camera(p)
    W, H = int(cam.range[0] * 4), int(cam.range[1] * 4)
    (tmp_path / "art").mkdir()
    for name in ("base.png", "bridge.png"):
        (tmp_path / "art" / name).write_bytes(PH._png_rgba(W, H, bytearray(W * H * 4)))
    p = build.FieldProject.load(tmp_path / "m.field.toml")
    res = build.build_mod([p], tmp_path / "mod")
    name = res["dictionary"][0].split()[4]
    data = next((tmp_path / "mod").rglob(f"EVT_{name}.eb.bytes")).read_bytes()
    (m,) = build.resolve_mechanisms(p)
    assert M.replay_block(m) in _func(data, 0) and opcodes.wait(2) + M.replay_block(m) in _func(data, 10)
    assert M.fire_body(m) in data
    shipped = bgi.BgiWalkmesh.from_bytes(next((tmp_path / "mod").rglob("*.bgi.bytes")).read_bytes())
    assert len(shipped.tris) == 2 and m.open_tris == [0]


# ============================================================================ lints

def _warns(project):
    return build.verify_walkmesh(project)["warnings"]


def test_lint_content_stranded_on_a_closed_triangle(tmp_path):
    rows = (_bridge() + '\n[[npc]]\nname = "Guard"\npreset = "vivi"\npos = [800, -300]\n'
            '\n[[player.arrival]]\nentrance = 1\npos = [900, -400]\n')
    w = _warns(_project(tmp_path, rows, spawn="800, -200"))
    assert any(s.startswith("player spawn (800, -200) is on a triangle a [[mechanism]] closes") for s in w), w
    assert any("[[player.arrival]] entrance 1: pos (900, -400)" in s for s in w), w
    assert any("NPC 'Guard' at (800, -300) stands on a triangle a [[mechanism]] closes" in s for s in w), w
    assert not _warns(_project(tmp_path, _bridge()))      # the spawn on the always-open half: clean


def test_lint_blames_only_the_triangles_a_mechanism_closes(tmp_path):
    """A door strip ([[surface]] blocks = "player") on triangle 1 is not the mechanism's -- content on it is the strip
    lint's business, never "a triangle a [[mechanism]] closes"."""
    rows = (_bridge() + '\n[[surface]]\nzone = [[-1200, -50], [1200, -1000], [-1200, -1000]]\nblocks = "player"\n'
            '\n[[npc]]\nname = "Guard"\npreset = "vivi"\npos = [-800, -800]\n')
    w = _warns(_project(tmp_path, rows, spawn="-800, -700"))
    assert not any("a [[mechanism]] closes" in s for s in w), w


def test_lint_a_press_zone_on_closed_triangles(tmp_path):
    rows = _bridge().replace("[[-900, -600], [-700, -600], [-700, -800], [-900, -800]]",
                             "[[900, -600], [1100, -600], [1100, -800], [900, -800]]")
    w = _warns(_project(tmp_path, rows))
    assert any("'bridge': its press zone lies on triangles closed while it can be pulled" in s for s in w), w


def test_a_once_lever_on_what_it_closes_is_reachable(tmp_path):
    """A once lever is pulled from the OFF state; its own `close` triangles are open then."""
    rows = _bridge().replace("open = { zone", "close = { zone").replace(
        "[[-900, -600], [-700, -600], [-700, -800], [-900, -800]]",
        "[[900, -600], [1100, -600], [1100, -800], [900, -800]]")
    assert not any("press zone" in s for s in _warns(_project(tmp_path, rows)))


def test_lint_a_stock_save_bit_and_a_dead_picker(tmp_path):
    rows = _bridge().replace("[[0, -50], [1200, -50], [1200, -1000], [0, -1000]]",
                             "[[5000, -50], [6000, -50], [6000, -1000], [5000, -1000]]")
    w = _warns(_project(tmp_path, rows.replace('flag = "lever"', "flag = 3827")))     # a [[flag]] refuses it
    assert any("flag 3827 is a stock save bit" in s for s in w), w
    assert any("'bridge': its open picks no triangle" in s for s in w), w


@pytest.mark.parametrize("more", ["close = { tris = [99] }", "hide = [7]", 'close = { floor = "deck" }'])
def test_an_index_the_build_refuses_is_a_lint_error(tmp_path, more):
    """`walkmesh verify` / lint must not read clean on a toml the build rejects."""
    p = _project(tmp_path, _bridge(more))
    wm = build.verify_walkmesh(p)
    assert wm["refused"] and "(the build refuses this)" in wm["refused"][0], wm
    assert any("the build refuses this" in s for s in build.lint_all(p).errors)


def test_lint_a_donor_hide_overlay_that_loads_hidden(tmp_path):
    w = _warns(_native(tmp_path, _NATIVE_ROW.format(body="hide = [2, 3]")))
    assert any("hide overlay 2 loads HIDDEN" in s for s in w) and not any("hide overlay 3" in s for s in w), w


def test_lint_a_toggle_animation_whose_donor_shows_more_than_its_first_frame(tmp_path):
    scene = _bgs_bytes([2, 0, 2], [[(1, 1), (2, 1)]])           # overlay 2 (frame 1) ships Active
    w = _warns(_native(tmp_path, _NATIVE_ROW.format(body='mode = "toggle"\nanim = [{ index = 0, range = [0, 1] }]'),
                       scene=scene))
    assert any("anim 0 shows overlays [1, 2] at load" in s for s in w), w


def test_lint_multi_camera_reads_the_donor_scene(tmp_path):
    w = _warns(_native(tmp_path, _NATIVE_ROW.format(body="close = { tris = [1] }"),
                       scene=_bgs_bytes([2, 0, 0, 2, 0, 0], [[(1, 1), (2, 3)], [(4, 1)]], cameras=2)))
    assert any("multi-camera field" in s for s in w), w


def test_lint_logic_counts_a_pulled_mechanism_as_setting_its_flag(tmp_path):
    gate = '\n[[gateway]]\nto = 4000\nrequires_flag = "lever"\nzone = [[-100, -900], [100, -900], [100, -990], [-100, -990]]\n'
    assert not any("nothing here sets it" in s for s in build.lint_logic(_project(tmp_path, _bridge() + gate)))
    unpulled = _bridge().replace("zone = [[-900, -600], [-700, -600], [-700, -800], [-900, -800]]\n", "")
    assert any("nothing here sets it" in s for s in build.lint_logic(_project(tmp_path, unpulled + gate)))


def test_lint_flags_shared_or_written_elsewhere(tmp_path):
    two = _bridge() + _bridge().replace('name = "bridge"', 'name = "bridge2"')
    notes = build.lint_logic(_project(tmp_path, two))
    assert any("'bridge', 'bridge2' share flag 8800" in s for s in notes), notes
    ev = '\n[[event]]\nname = "sw"\nzone = [[0,0],[100,0],[100,-100],[0,-100]]\nset_flag = ["lever", 1]\n'
    notes = build.lint_logic(_project(tmp_path, _bridge() + ev))
    assert any("[[event]] 'sw' writes flag 8800, the state of [[mechanism]] 'bridge'" in s for s in notes), notes


def test_lint_flag_bands_sees_a_mechanism_flag(tmp_path):
    out = build.lint_flag_bands(_project(tmp_path, _bridge().replace('flag = "lever"', "flag = 16260")))
    assert any("[[mechanism]] 'bridge' writes story flag 16260" in s for s in out), out


# ============================================================================ round 2 (the fix-verify workflow)

def test_settle_rests_then_draws_tiles_as_the_pull_does():
    """An overlay that is both in `show` and one of the animation's frames ends the same way after the pull and after a
    reload: both apply the rest first and the tiles after it."""
    a = M.Anim(0, 0, 4, settle="hidden")
    m = _mech(anims=[a], show=[4], load_hidden=frozenset({4}))
    assert M.settle(m, True) == a.rest(True) + _enc(M.SHOW_TILE, 4, 1)
    t = M.transition(m, True)
    assert t.index(a.rest(True)) < t.index(_enc(M.SHOW_TILE, 4, 1))


def test_a_triangle_the_walkmesh_ships_closed_is_opened_where_wanted():
    m = _mech(open_tris=[5, 7], close_tris=[6], load_closed=frozenset({5, 6}))
    assert M.state_tris(m, True) == _enc(M.ENABLE_PATH_TRIANGLE, 5, 1)                    # 6 already shut; 7 loads open
    assert M.state_tris(m, False) == _enc(M.ENABLE_PATH_TRIANGLE, 7, 0) + _enc(M.ENABLE_PATH_TRIANGLE, 6, 1)


def _quad_mesh(tmp_path, inactive=()):
    from ff9mapkit.scene import bgi
    p = _project(tmp_path)
    mesh = bgi.BgiWalkmesh.from_bytes(build.resolve_walkmesh(p, build.resolve_camera(p), []))
    for t in inactive:
        mesh.tris[t].tri_flags &= ~1
    return mesh


def test_resolve_reads_which_triangles_load_closed(tmp_path):
    mesh = _quad_mesh(tmp_path, inactive=(1,))
    p = _project(tmp_path, '\n[[mechanism]]\nname = "x"\nflag = "lever"\nclose = { tris = [1] }\n')
    (m,) = build.resolve_mechanisms(p, mesh)
    assert m.load_closed == frozenset({1})
    w = []
    build._lint_mechanisms(p, mesh, w)
    assert any("close triangle(s) [1] ship CLOSED" in s for s in w), w


def test_a_once_zone_ends_its_region_after_the_pull(tmp_path):
    """The spent zone TerminateEntry(255)s after EnableMove (the zone-[[choice]] lever's shape): its quad and talkable
    tag 3 go, so no "!" -- ours or the engine's own Steam one -- stays over a solved lever. A toggle keeps its zone."""
    end = R.if_block(R.cond_truthy(M.FLAG_CLASS, FLAG), opcodes.terminate_entry(255))
    out = _eb(_project(tmp_path, _bridge()))
    assert opcodes.ENABLE_MOVE + end in out
    out = _eb(_project(tmp_path, _bridge('mode = "toggle"')))
    assert end not in out


@pytest.mark.parametrize("row,msg", [
    ('show = [0]\nzone = [[-900, -600], [40000, -600], [-700, -800], [-900, -800]]', "zone must be 4"),
    ('show = [0]\nzone = [[-900, -600], [nan, -600], [-700, -800], [-900, -800]]', "zone must be 4"),
    ('show = [0]\nzone = [[-900, -600], [inf, -600], [-700, -800], [-900, -800]]', "zone must be 4"),
    ('open = { zone = [[nan, -50], [1200, -50], [1200, -1000]] }', "open.zone must be 3 or more finite"),
])
def test_zone_values_are_finite_and_fit_a_region(tmp_path, row, msg):
    probs = _problems(_project(tmp_path, f'\n[[mechanism]]\nname = "x"\nflag = "lever"\n{row}\n'))
    assert any(msg in s for s in probs), probs


def test_an_animation_listed_twice_is_refused(tmp_path):
    probs = _problems(_native(tmp_path, _NATIVE_ROW.format(
        body="anim = [{ index = 0, range = [0, 1] }, { index = 0, range = [1, 0] }]")))
    assert any("anim [0] listed twice" in s for s in probs), probs


@pytest.mark.parametrize("opt,msg", [
    ('{ text = "Pull", mechanism = ["bridge"] }', "the name of one [[mechanism]] (a string)"),
    ('{ text = "Pull", mechanism = "bridge", set_flag = ["lever", 1] }', "writes flag 8800 AND pulls [[mechanism]] 'bridge'"),
    ('{ text = "Pull", mechanism = "bridge", set_flags = [{ flag = "lever" }] }', "writes flag 8800 AND pulls"),
])
def test_an_option_that_cannot_pull_is_refused(tmp_path, opt, msg):
    p = _project(tmp_path, _bridge() + '\n[[choice]]\nzone = [[0,0],[100,0],[100,-100],[0,-100]]\nprompt = "?"\n'
                                       f'options = [{opt}, {{ text = "No" }}]\n')
    probs = _problems(p)
    assert any(msg in s for s in probs), probs
    build.lint_logic(p)                                   # and lint survives the same toml


def test_lint_survives_malformed_tables(tmp_path):
    for extra in ('\n[ate]\noptions = 5\n', '\n[[mechanism]]\nname = ["gate"]\nflag = "lever"\nshow = [1]\n'):
        p = _project(tmp_path, extra)
        build.lint_logic(p)
        build.lint_all(p)


def test_a_spawn_on_a_shared_edge_is_not_stranded(tmp_path):
    """(0, -525) is on the quad's diagonal: triangle 0 (closed while OFF) AND triangle 1 (always open). He can walk."""
    w = _warns(_project(tmp_path, _bridge(), spawn="0, -525"))
    assert not any("player spawn" in s for s in w), w


_STACKED = """o ground
v -1200 0 -50
v 1200 0 -50
v 1200 0 -1000
v -1200 0 -1000
f 1 2 3
f 1 3 4
o deck
v 0 -300 -50
v 1200 -300 -50
v 1200 -300 -1000
v 0 -300 -1000
f 5 6 7
f 5 7 8
"""


def test_a_stacked_floor_is_judged_on_its_own(tmp_path):
    (tmp_path / "w.obj").write_text(_STACKED, encoding="utf-8", newline="\n")
    rows = ('\n[[mechanism]]\nname = "deck"\nflag = "lever"\nzone = [[-900, -600], [-700, -600], [-700, -800], '
            '[-900, -800]]\nopen = { floor = "deck" }\n\n[[npc]]\nname = "Up"\npreset = "vivi"\npos = [600, -500]\n')
    p = _project(tmp_path, rows)
    p.raw["walkmesh"] = {"obj": "w.obj", "frame": "world"}
    w = _warns(p)
    assert any("NPC 'Up' at (600, -500) stands on a triangle a [[mechanism]] closes" in s for s in w), w


def test_a_press_zone_partly_on_open_floor_is_reachable(tmp_path):
    """The zone straddles the diagonal onto always-open triangle 1 -- a 5-point sample landed only on triangle 0."""
    rows = _bridge().replace("[[-900, -600], [-700, -600], [-700, -800], [-900, -800]]",
                             "[[-400, -100], [400, -100], [400, -520], [-400, -520]]")
    w = _warns(_project(tmp_path, rows))
    assert not any("press zone" in s for s in w), w


def test_a_chained_lever_on_what_another_opens_is_not_flagged(tmp_path):
    b = ('\n[[mechanism]]\nname = "b"\nflag = "lever2"\nshow = [0]\n'
         'zone = [[900, -600], [1100, -600], [1100, -800], [900, -800]]\n'
         '\n[[flag]]\nname = "lever2"\nindex = 8801\n')
    w = _warns(_project(tmp_path, _bridge() + b))
    assert not any("'b': its press zone" in s for s in w), w


def test_lint_a_press_zone_off_the_mesh_or_on_a_door_strip(tmp_path):
    off = _bridge().replace("[[-900, -600], [-700, -600], [-700, -800], [-900, -800]]",
                            "[[5000, -600], [5200, -600], [5200, -800], [5000, -800]]")
    assert any("'bridge': its press zone is off the walkmesh" in s for s in _warns(_project(tmp_path, off)))
    strip = '\n[[surface]]\nzone = [[-1200, -50], [1200, -1000], [-1200, -1000]]\nblocks = "player"\n'
    w = _warns(_project(tmp_path, _bridge() + strip))
    assert any("'bridge': its press zone lies on triangles closed while it can be pulled" in s for s in w), w


def test_lint_a_toggle_zone_its_own_on_state_shuts(tmp_path):
    rows = ('\n[[mechanism]]\nname = "t"\nflag = "lever"\nmode = "toggle"\nshow = [0]\n'
            'zone = [[900, -600], [1100, -600], [1100, -800], [900, -800]]\n'
            'close = { zone = [[0, -50], [1200, -50], [1200, -1000], [0, -1000]] }\n')
    w = _warns(_project(tmp_path, rows))
    assert any("'t': its press zone lies on triangles closed while it can be pulled (ON)" in s for s in w), w


def test_a_borrow_without_a_walkmesh_still_reports_a_refused_overlay(tmp_path):
    t = tmp_path / "b.field.toml"
    t.write_text('[field]\nid = 30995\nname = "BRW"\narea = 11\nborrow_bg = "FBG_N00_TEST"\n'
                 'borrow_scene_counts = [3, 0]\n\n[[flag]]\nname = "lever"\nindex = 8800\n'
                 '\n[[mechanism]]\nname = "x"\nflag = "lever"\nhide = [5]\n', encoding="utf-8")
    wm = build.verify_walkmesh(build.FieldProject.load(t))
    assert any("overlay 5 is out of range" in s for s in wm["refused"]), wm


def test_a_shape_problem_is_one_lint_error_not_two(tmp_path):
    p = _project(tmp_path, '\n[[mechanism]]\nname = "x"\nflag = "lever"\nhide = [-1]\n')
    errs = build.lint_all(p).errors
    assert sum("hide must be a list" in s for s in errs) == 1, errs


def test_a_never_pulled_mechanism_produces_no_flag_for_a_campaign():
    from ff9mapkit import campaign
    row = {"name": "door", "flag": 8800, "show": [0]}
    assert 8800 not in campaign._member_flags_from_toml({"mechanism": [row]})[0]
    assert 8800 in campaign._member_flags_from_toml({"mechanism": [dict(row, zone=[[0, 0]] * 4)]})[0]
    pulled = {"mechanism": [row], "choice": [{"options": [{"text": "Pull", "mechanism": "door"}]}]}
    assert 8800 in campaign._member_flags_from_toml(pulled)[0]


def test_lint_more_writers_of_a_mechanism_flag(tmp_path):
    oe = '\n[[on_entry]]\nset_flags = [{ flag = "lever" }]\n'
    notes = build.lint_logic(_project(tmp_path, _bridge() + oe))
    assert any("[[on_entry]] #0 set_flags writes flag 8800" in s for s in notes), notes


# ============================================================================ round 3 (the second fix-verify workflow)

@pytest.mark.parametrize("body,msg", [
    ("show = [2]\nanim = [{ index = 0, range = [0, 1] }]", "overlay 2 is a frame of anim 0, which this mechanism plays"),
    ("hide = [1]\nanim = [{ index = 0, range = [0, 1] }]", "overlay 1 is a frame of anim 0"),
    ("show = [3]\nhide = [3]", "3 is in both show and hide"),
])
def test_an_overlay_drawn_two_ways_is_refused(tmp_path, body, msg):
    p = _native(tmp_path, _NATIVE_ROW.format(body=body))
    probs = _problems(p)
    if probs:
        assert any(msg in s for s in probs), probs
    else:
        with pytest.raises(build.BuildError, match=msg.replace("(", r"\(").replace(")", r"\)")):
            build.resolve_mechanisms(p)


def test_a_layer_named_and_numbered_in_both_lists_is_refused(tmp_path):
    with pytest.raises(build.BuildError, match="in both show and hide"):
        build.resolve_mechanisms(_project(tmp_path, _bridge("hide = [1]")))     # show = ["bridge.png"] is overlay 1


def test_two_mechanisms_on_one_animation_are_refused(tmp_path):
    two = (_NATIVE_ROW.format(body="anim = [{ index = 0, range = [0, 1] }]")
           + _NATIVE_ROW.replace('"door"', '"door2"').format(body="anim = [{ index = 0, range = [1, 0] }]"))
    assert any("'door', 'door2' all play anim 0" in s for s in _problems(_native(tmp_path, two)))


@pytest.mark.parametrize("speed", [1, 15])
def test_a_speed_the_booster_can_stall_is_refused(tmp_path, speed):
    probs = _problems(_native(tmp_path, _NATIVE_ROW.format(
        body=f"anim = [{{ index = 0, range = [0, 1], speed = {speed} }}]")))
    assert any(f"anim speed = {speed}" in s for s in probs), probs


def test_the_toggle_load_frames_note_only_fires_when_off_is_the_load_state(tmp_path):
    scene = _bgs_bytes([2, 0, 2], [[(1, 1), (2, 1)]])           # overlay 2 (frame 1) ships Active
    w = _warns(_native(tmp_path, _NATIVE_ROW.format(body='mode = "toggle"\nanim = [{ index = 0, range = [1, 0] }]'),
                       scene=scene))
    assert not any("shows overlays" in s for s in w), w             # first = 1: rest(False) draws frame 1 itself


def test_a_walk_choice_whose_once_flag_is_the_mechanism_flag_is_refused(tmp_path):
    p = _project(tmp_path, _bridge() + '\n[[choice]]\ntrigger = "walk"\nflag = "lever"\n'
                                       'zone = [[0,0],[100,0],[100,-100],[0,-100]]\nprompt = "?"\n'
                                       'options = [{ text = "Pull", mechanism = "bridge" }, { text = "No" }]\n')
    assert any("its once flag 8800 is the state of [[mechanism]] 'bridge'" in s for s in _problems(p))


def test_an_option_that_clears_the_flag_gets_its_own_reason(tmp_path):
    p = _project(tmp_path, _bridge() + '\n[[choice]]\nzone = [[0,0],[100,0],[100,-100],[0,-100]]\nprompt = "?"\n'
                                       'options = [{ text = "Pull", mechanism = "bridge", set_flag = ["lever", 0] }, '
                                       '{ text = "No" }]\n')
    probs = _problems(p)
    assert any("clears flag 8800 AND pulls" in s for s in probs) and not any("writes flag" in s for s in probs), probs


def test_lint_survives_a_scalar_mechanism_key(tmp_path):
    p = _project(tmp_path)
    p.raw["mechanism"] = 5                                # top level (appended text would land in the [[flag]] table)
    assert any("must be an array of tables" in s for s in build.validate(p))
    build.lint_logic(p)
    build.lint_flag_bands(p)
    build.lint_all(p)


def test_lint_a_strip_triangle_in_open_or_close(tmp_path):
    mesh = _quad_mesh(tmp_path)
    mesh.tris[1].tri_flags |= 0x8000                                 # a player door strip on triangle 1
    p = _project(tmp_path, '\n[[mechanism]]\nname = "x"\nflag = "lever"\nopen = { tris = [1] }\n')
    w = []
    build._lint_mechanisms(p, mesh, w)
    assert any("triangle(s) [1] are a door strip closed to the player" in s for s in w), w


def test_a_stacked_point_over_an_open_floor_too_says_so(tmp_path):
    (tmp_path / "w.obj").write_text(_STACKED, encoding="utf-8", newline="\n")
    p = _project(tmp_path, '\n[[mechanism]]\nname = "deck"\nflag = "lever"\nopen = { floor = "deck" }\n'
                           '\n[[npc]]\nname = "Up"\npreset = "vivi"\npos = [600, -500]\n')
    p.raw["walkmesh"] = {"obj": "w.obj", "frame": "world"}
    w = _warns(p)
    assert any("(on floor 1; the point is also over open floor(s) [0]" in s for s in w), w


def test_a_dead_lever_is_noted(tmp_path):
    dead = _bridge().replace("zone = [[-900, -600], [-700, -600], [-700, -800], [-900, -800]]\n", "")
    assert any("'bridge': nothing pulls it" in s for s in build.lint_logic(_project(tmp_path, dead)))
    assert not any("nothing pulls it" in s for s in build.lint_logic(_project(tmp_path, _bridge())))
    preset = dead + '\n[startup]\nflags = [{ flag = "lever", value = 1 }]\n'
    assert not any("nothing pulls it" in s for s in build.lint_logic(_project(tmp_path, preset)))


def test_a_press_zone_corners_cannot_see_is_judged_by_its_area(tmp_path):
    """Two corners on closed triangle 0, two off the mesh -- the zone's middle crosses open triangle 1. A corner +
    centre sampler sees only closed floor; the polygon overlap sees the open part."""
    rows = _bridge().replace("[[-900, -600], [-700, -600], [-700, -800], [-900, -800]]",
                             "[[1000, -700], [1150, -750], [1150, -1100], [1000, -1100]]")
    w = _warns(_project(tmp_path, rows))
    assert not any("press zone" in s for s in w), w


def test_a_spent_zone_found_already_pulled_ends_itself(tmp_path):
    """Another option set the flag first: the press must END the region (TerminateEntry), not just return -- else the
    talkable quad and the engine's "!" stay over a dead lever for the rest of the visit."""
    gate = R.if_block(R.cond_truthy(M.FLAG_CLASS, FLAG), opcodes.terminate_entry(255) + opcodes.RETURN)
    assert gate in _eb(_project(tmp_path, _bridge()))
