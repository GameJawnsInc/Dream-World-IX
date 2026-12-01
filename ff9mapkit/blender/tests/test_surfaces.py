"""Walkmesh SURFACES in the Blender add-on (bpy-free side): the ``ff9_tri_flags`` face attribute's rules, the
``usemtl ff9_tri_<hex4>`` runs Export writes, and the kit build reading them back.

The bpy half (the import filling the attribute, the Surfaces panel's mark operator, the colour preview, Export
reading the marks through ``loop_triangles[i].polygon_index``, from Edit Mode too) is proven headless in Blender by
``studies/walkmesh-attrs/blender_surfaces.py``; here the pure rules and the kit interop.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

BLENDER = Path(__file__).resolve().parents[1]
KIT_ROOT = BLENDER.parent
sys.path.insert(0, str(BLENDER))
sys.path.insert(0, str(KIT_ROOT))

from ff9mapkit_blender import bridge                  # noqa: E402
from ff9mapkit_blender.vendor import bgi as B         # noqa: E402
from ff9mapkit import build                           # noqa: E402
from ff9mapkit.extract import _world_walkmesh_obj_text   # noqa: E402

ALL_ACTIONS = [a[0] for a in bridge.SURFACE_ACTIONS]


# ------------------------------------------------------------------ the rules mirror the kit's own
def test_the_bits_and_the_surface_vocabulary_are_the_kits():
    """The add-on cannot import the kit inside Blender, so it restates the attribute bits and the [[surface]]
    tables; a drift here would make a Blender mark mean something else than the same toml row."""
    assert (bridge.TRI_ATTR_CPC, bridge.TRI_ATTR_NPC, bridge.TRI_ATTR_STEP1, bridge.TRI_ATTR_STEP2,
            bridge.TRI_LOW_ACTIVE) == (build.TRI_ATTR_CPC, build.TRI_ATTR_NPC, build.TRI_ATTR_STEP1,
                                       build.TRI_ATTR_STEP2, build.TRI_LOW_ACTIVE)
    assert bridge.SURFACE_FOOTSTEP == build.SURFACE_FOOTSTEP
    assert bridge.SURFACE_BLOCKS == build.SURFACE_BLOCKS
    # every panel action but CLEAR is one [[surface]] key/value
    for a in bridge.SURFACE_ACTIONS:
        if a[3] is not None:
            table, key = a[3]
            assert table in (bridge.SURFACE_FOOTSTEP, bridge.SURFACE_BLOCKS) and key in table


@pytest.mark.parametrize("start", [0, 0x0001, 0x2001, 0x1001, 0xA001, 0x9001, 0xD001, 0x0101, 0x2003])
@pytest.mark.parametrize("action", ALL_ACTIONS)
def test_an_action_does_what_a_surface_row_does(start, action):
    got = bridge.apply_surface(start, action)
    if action == "CLEAR":
        assert got == 0
        return
    assert got & 0xFF == 0x01                                  # the engine's state byte, always active
    assert got != 0                                            # a mark never reads as "unset"
    _, _, _, (table, key) = next(a for a in bridge.SURFACE_ACTIONS if a[0] == action)
    set_bits, clear_bits = table[key]
    base = (start >> 8) if start else 0x00                     # an unset face starts from plain 0x0001
    assert got >> 8 == (base & ~clear_bits | set_bits) & 0xFF  # build._apply_surfaces' own formula


def test_marks_compose_like_stock_values():
    v = bridge.apply_surface(0, "FOOT_ALT")
    assert v == 0x1001
    assert bridge.apply_surface(v, "BLOCK_PLAYER") == 0x9001             # stock's door strip on an alt floor
    assert bridge.apply_surface(0x2001, "BLOCK_PLAYER") == 0xA001        # stock's Dali doorway
    assert bridge.apply_surface(0x9001, "BLOCK_BOTH") == 0xD001
    assert bridge.apply_surface(0xA001, "BLOCK_NONE") == 0x2001          # open a strip, keep the footstep
    assert bridge.apply_surface(0x9001, "FOOT_NORMAL") == 0xA001
    with pytest.raises(ValueError):
        bridge.apply_surface(0x2001, "NOPE")


def test_the_stored_value_is_never_zero_for_a_real_triangle():
    assert bridge.tri_flags_value(0) == 0 and bridge.tri_flags_value(-5) == 0 and bridge.tri_flags_value(None) == 0
    assert bridge.tri_flags_value(0x2003) == 0x2001            # a walkmesh-animation frame's state byte -> 01
    assert bridge.tri_flags_value(0x0000 + 0x02) == 0x0001
    assert bridge.tri_flags_value(0xA001) == 0xA001


def test_labels_and_preview_colours_tell_the_classes_apart():
    vals = [0, 0x2001, 0x1001, 0xA001, 0x4001, 0xC001, 0x9001]
    assert bridge.surface_label(0) == "unset (kit default)"
    assert bridge.surface_label(0x9001) == "alternate footstep, closed to the player"
    assert bridge.surface_label(0xC001) == "normal footstep, closed to the player and NPCs"
    cols = [bridge.surface_preview_color(v) for v in vals]
    assert len(set(cols)) == len(vals)
    assert all(len(c) == 4 and all(0.0 <= x <= 1.0 for x in c) for c in cols)
    assert bridge.surface_preview_color(0x0001) == bridge.surface_preview_color(0x2001)   # 0x20 has no reader


def test_every_panel_line_fits_the_sidebar():
    """Blender middle-truncates a label wider than the sidebar; the first real screenshot of the panel showed the
    verbatim warning as "the field.toml shi...gi byte for byte". Every line the Surfaces section draws stays short."""
    lines = (list(bridge.SURFACE_LEGEND) + list(bridge.SURFACE_VERBATIM_WARNING) + list(bridge.SURFACE_BORROW_WARNING)
             + [bridge.SURFACE_HINT] + [a[1] for a in bridge.SURFACE_ACTIONS])
    too_long = [s for s in lines if len(s) > bridge.SURFACE_LINE_MAX]
    assert not too_long, too_long
    assert any("[walkmesh] bgi" in s for s in bridge.SURFACE_VERBATIM_WARNING)
    assert any("--editable" in s for s in bridge.SURFACE_BORROW_WARNING)


# ------------------------------------------------------------------ import: faces in wm.tris order
def _donor():
    """Stock-shaped: floor 0 alternate footstep (0x1001), floor 1 a door strip (0xA001) beside plain (0x2001),
    floor 2 stacked under floor 0 and closed to the player (0x8001); each floor has its own vertices. One triangle
    carries a walkmesh-animation state byte (0x2003) the kit never ships."""
    v = [(0, 0, 0), (400, 0, 0), (400, 0, 400), (0, 0, 400),
         (400, 0, 0), (800, 0, 0), (1200, 0, 0), (1200, 0, 400), (800, 0, 400), (400, 0, 400),
         (0, -600, 0), (400, -600, 0), (400, -600, 400), (0, -600, 400)]
    f = [(0, 1, 2), (0, 2, 3), (4, 5, 8), (4, 8, 9), (5, 6, 7), (5, 7, 8), (10, 11, 12), (10, 12, 13)]
    m = B.build(v, f, floor_ids=[0, 0, 1, 1, 1, 1, 2, 2])
    for t, fl in zip(m.tris, (0x1001, 0x1001, 0xA001, 0xA001, 0x2001, 0x2003, 0x8001, 0x8001)):
        t.tri_flags = fl
    return m


def test_import_flags_follow_the_blender_face_order():
    d = _donor().to_bytes()
    verts, faces = bridge.bgi_walkmesh_to_blender(d, world=True)
    flags = bridge.walkmesh_tri_flags(d)
    assert len(flags) == len(faces) == len(bridge.walkmesh_floor_ids(d))
    assert flags == [0x1001, 0x1001, 0xA001, 0xA001, 0x2001, 0x2001, 0x8001, 0x8001]
    assert 0 not in flags


# ------------------------------------------------------------------ export: the usemtl runs
_V = [(0, 0, 0), (100, 0, 0), (100, 100, 0), (0, 100, 0), (0, 200, 50), (100, 200, 50), (100, 300, 50), (0, 300, 50)]
_F = [(0, 1, 2), (4, 5, 6), (0, 2, 3), (4, 6, 7)]
_FL = [0, 1, 0, 1]                                          # Blender interleaves material slots freely


@pytest.mark.parametrize("floor_ids", [None, [0, 0, 0, 0], _FL])
def test_an_unmarked_mesh_writes_the_old_obj_byte_for_byte(floor_ids):
    old = bridge.mesh_to_ff9_obj(_V, _F, floor_ids)
    assert bridge.mesh_to_ff9_obj(_V, _F, floor_ids, None) == old
    assert bridge.mesh_to_ff9_obj(_V, _F, floor_ids, [0, 0, 0, 0]) == old
    assert "usemtl" not in old
    assert bridge.mesh_to_bgi_bytes(_V, _F, floor_ids, [0] * 4) == bridge.mesh_to_bgi_bytes(_V, _F, floor_ids)


def _parse(text, tmp_path):
    p = tmp_path / "w.obj"
    p.write_text(text, encoding="utf-8", newline="\n")
    return B._parse_obj(str(p))


def test_tags_repeat_at_each_floor_and_a_run_ends_before_untagged_faces(tmp_path):
    flags = [0xA001, 0, 0xA001, 0x1001]                     # face 1 (floor 1) untagged after a floor-0 tag
    text = bridge.mesh_to_ff9_obj(_V, _F, _FL, flags)
    lines = [ln for ln in text.splitlines() if ln[:2] in ("o ", "us", "f ")]
    assert lines == ["o floor_0", "usemtl ff9_tri_a001", "f 1 2 3", "f 1 3 4",
                     "o floor_1", f"usemtl {bridge.SURFACE_UNTAGGED_MTL}", "f 5 6 7", "usemtl ff9_tri_1001", "f 5 7 8"]
    _v, faces, floor_ids, _n, face_flags = _parse(text, tmp_path)
    # the OBJ lists faces floor-grouped: floor 0 = input faces 0, 2; floor 1 = input faces 1, 3
    assert face_flags == [0xA001, 0xA001, None, 0x1001]
    # a tag that equals the run before it is still repeated at the next `o` (a reader that resets per group)
    text = bridge.mesh_to_ff9_obj(_V, _F, _FL, [0x2001] * 4)
    assert text.count("usemtl ff9_tri_2001") == 2


def test_a_flat_mesh_tags_by_runs(tmp_path):
    text = bridge.mesh_to_ff9_obj(_V, _F, None, [0, 0x8001, 0x8001, 0])
    assert text.count("usemtl ") == 2
    assert _parse(text, tmp_path)[4] == [None, 0x8001, 0x8001, None]


def test_a_stored_state_byte_ships_as_01_not_as_a_refused_tag(tmp_path):
    text = bridge.mesh_to_ff9_obj(_V, _F, None, [0x2003, 0, 0, 0])
    assert "usemtl ff9_tri_2001" in text
    assert _parse(text, tmp_path)[4][0] == 0x2001          # bgi.parse_tri_tag would refuse ff9_tri_2003


def test_the_obj_route_and_the_direct_bgi_agree_with_tags(tmp_path):
    flags = [0x9001, 0, 0x1001, 0xC001]
    for floor_ids in (None, _FL):
        data = bridge.mesh_to_bgi_bytes(_V, _F, floor_ids, flags)
        obj = tmp_path / "w.obj"
        obj.write_text(bridge.mesh_to_ff9_obj(_V, _F, floor_ids, flags), encoding="utf-8")
        assert B.obj_to_bgi(str(obj)) == data
    wm = B.BgiWalkmesh.from_bytes(bridge.mesh_to_bgi_bytes(_V, _F, _FL, flags))
    # floor-major regroup: built tris = input faces 0, 2 (floor 0) then 1, 3 (floor 1)
    assert [t.tri_flags for t in wm.tris] == [0x9001, 0x1001, 0x0001, 0xC001]


def test_a_length_mismatch_is_refused():
    with pytest.raises(ValueError):
        bridge.mesh_to_ff9_obj(_V, _F, None, [0x2001])


# ------------------------------------------------------------------ the kit build reads them (fork carry + tags)
_TOML = """
[field]
id = 30998
name = "TSURF"
area = 11

[camera]
pitch = 45

[walkmesh]
obj = "walk.obj"

[player]
spawn = [200, 200]
"""


def _built(tmp_path, obj_text, donor=True):
    if donor:
        (tmp_path / "walkmesh.bgi").write_bytes(_donor().to_bytes())
    (tmp_path / "walk.obj").write_text(obj_text, encoding="utf-8", newline="\n")
    t = tmp_path / "t.field.toml"
    t.write_text(_TOML, encoding="utf-8")
    return build.resolve_walkmesh(build.FieldProject.load(t), None, [])


def _blender_round_trip(marks):
    """Import the donor as the add-on does, apply ``marks`` {face: action}, return Export's OBJ text."""
    d = _donor().to_bytes()
    verts, faces = bridge.bgi_walkmesh_to_blender(d, world=True)
    floor_ids = bridge.walkmesh_floor_ids(d)
    flags = bridge.walkmesh_tri_flags(d)
    for i, action in marks.items():
        flags[i] = bridge.apply_surface(flags[i], action)
    return bridge.mesh_to_ff9_obj(verts, faces, floor_ids, flags)


def test_an_unmarked_fork_builds_exactly_what_the_carry_builds(tmp_path):
    """Every imported face ships its own donor value as a tag (a tag beats the carry), and the result is the
    carry's, byte for byte -- the same proof as the headless Dali round trip, on a stock-shaped donor."""
    (tmp_path / "cli").mkdir()
    (tmp_path / "bl").mkdir()
    carried = _built(tmp_path / "cli", _world_walkmesh_obj_text(_donor()))
    tagged = _built(tmp_path / "bl", _blender_round_trip({}))
    assert "usemtl ff9_tri_" in (tmp_path / "bl" / "walk.obj").read_text(encoding="utf-8")
    assert tagged == carried
    assert [t.tri_flags for t in B.BgiWalkmesh.from_bytes(tagged).tris] == \
        [0x1001, 0x1001, 0xA001, 0xA001, 0x2001, 0x2001, 0x8001, 0x8001]


def test_marks_reach_the_built_bgi_and_a_cleared_face_takes_the_carry(tmp_path):
    text = _blender_round_trip({0: "BLOCK_NPC", 2: "BLOCK_NONE", 3: "CLEAR", 6: "FOOT_ALT", 4: "BLOCK_PLAYER"})
    got = [t.tri_flags for t in B.BgiWalkmesh.from_bytes(_built(tmp_path, text)).tris]
    assert got == [0x5001,            # alt floor closed to NPCs
                   0x1001,
                   0x2001,            # the door strip opened
                   0xA001,            # cleared -> untagged -> the carry gives the donor's strip back
                   0xA001,            # plain floor closed to the player
                   0x2001,
                   0x9001,            # the stacked floor: alternate footstep, still closed to the player
                   0x8001]


def test_a_novel_field_ships_only_what_was_marked(tmp_path):
    text = bridge.mesh_to_ff9_obj(_V, _F, None, [0, 0x8001, 0, 0])
    got = [t.tri_flags for t in B.BgiWalkmesh.from_bytes(_built(tmp_path, text, donor=False)).tris]
    assert got == [0x0001, 0x8001, 0x0001, 0x0001]
