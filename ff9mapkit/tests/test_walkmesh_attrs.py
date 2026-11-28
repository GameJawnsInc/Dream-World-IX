"""WALKMESH TRIANGLE ATTRIBUTES (board #3) -- the high byte of a triangle's triFlags: STEP2 0x10 (the alternate footstep),
CPC 0x80 (closed to the player), NPC 0x40 (closed to every other actor). bgi.build stamps 0x0001 on every triangle, so
before this a reshaped fork lost every footstep surface and door strip its donor had and a novel field could not
author one.

Layers under test:
  * build._carry_tri_attributes -- the donor carry onto a [walkmesh] obj rebuild (floor / face / position rules);
  * bgi's OBJ tag ``usemtl ff9_tri_<hex4>`` (parse, regroup-aware stamp, obj_to_bgi);
  * [[surface]] rows (build._apply_surfaces + validate);
  * [player] footstep / footstep_alt (content.npc.set_player_footsteps) and the after-battle restore
    (content.reinit.add_footstep_restore + the mask in add_reinit);
  * pathfind.npc_view, build._lint_tri_attributes, the walkmesh verify counts.
The stock-wide gate (674/674 fields carried exactly, unedited / renumbered / nudged / unnamed; 24/674 with the carry
off) is the install-gated study script studies/walkmesh-attrs/carry_gate.py; these tests pin the same rules on
synthetic meshes.
"""
from __future__ import annotations

import random
from pathlib import Path
from types import SimpleNamespace

import pytest

from ff9mapkit import build, data
from ff9mapkit.content import npc as N
from ff9mapkit.content import pathfind, reinit
from ff9mapkit.eb import EbScript, opcodes
from ff9mapkit.extract import _world_walkmesh_obj_text
from ff9mapkit.scene import bgi

STEP2, STEP1, CPC, NPC = 0x10, 0x20, 0x80, 0x40


# ============================================================================ fixtures

def _donor():
    """A stock-shaped donor: floor 0 is a uniform alternate-footstep square (0x1001); floor 1 is MIXED -- a door
    strip quad (0xA001) and a plain quad (0x2001); floor 2 sits STACKED over floor 0's XZ at y=-600, uniform 0x8001
    (closed to the player). Each floor has its own vertices, as in a real .bgi."""
    v = [(0, 0, 0), (400, 0, 0), (400, 0, 400), (0, 0, 400),                                   # floor 0
         (400, 0, 0), (800, 0, 0), (1200, 0, 0), (1200, 0, 400), (800, 0, 400), (400, 0, 400),  # floor 1
         (0, -600, 0), (400, -600, 0), (400, -600, 400), (0, -600, 400)]                       # floor 2
    f = [(0, 1, 2), (0, 2, 3), (4, 5, 8), (4, 8, 9), (5, 6, 7), (5, 7, 8), (10, 11, 12), (10, 12, 13)]
    m = bgi.build(v, f, floor_ids=[0, 0, 1, 1, 1, 1, 2, 2])
    for t, fl in zip(m.tris, (0x1001, 0x1001, 0xA001, 0xA001, 0x2001, 0x2001, 0x8001, 0x8001)):
        t.tri_flags = fl
    return m


def _rebuild(text: str, tmp_path: Path, name="r.obj", *, carry_from=None):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8", newline="\n")
    v, f, fl = bgi.load_obj_floors(str(p))
    m = bgi.build(v, f, floor_ids=fl)
    st = None
    if carry_from is not None:
        st = build._carry_tri_attributes(m, carry_from, bgi.obj_built_floor_donors(str(p)))
    return m, st


def _by_position(m) -> dict:
    """attribute byte keyed by the triangle's set of WORLD vertex positions (fair across renumbering)."""
    wv = m.world_verts()
    return {frozenset(tuple(wv[i]) for i in t.vtx): build.tri_attr(t.tri_flags) for t in m.tris}


def _renumber(text: str, seed=7) -> str:
    lines = text.splitlines()
    vs = [ln for ln in lines if ln.startswith("v ")]
    rest = [ln for ln in lines if not ln.startswith(("v ", "#"))]
    perm = list(range(len(vs)))
    random.Random(seed).shuffle(perm)
    newv = [None] * len(vs)
    for i, p in enumerate(perm):
        newv[p] = vs[i]
    out = list(newv)
    for ln in rest:
        out.append("f " + " ".join(str(perm[int(t) - 1] + 1) for t in ln.split()[1:]) if ln.startswith("f ") else ln)
    return "\n".join(out) + "\n"


# ============================================================================ the carry

def test_the_rebuild_alone_loses_every_attribute(tmp_path):
    """The defect, measured: bgi.build stamps 0x0001 -- the donor's footstep floor and door strip are gone."""
    d = _donor()
    m, _ = _rebuild(_world_walkmesh_obj_text(d), tmp_path)
    assert {build.tri_attr(t.tri_flags) for t in m.tris} == {0}
    assert [build.tri_attr(t.tri_flags) for t in d.tris] == [STEP2, STEP2, CPC | STEP1, CPC | STEP1, STEP1, STEP1,
                                                             CPC, CPC]


def test_an_unedited_rebuild_carries_every_triangle_exactly(tmp_path):
    d = _donor()
    m, st = _rebuild(_world_walkmesh_obj_text(d), tmp_path, carry_from=d)
    assert [t.tri_flags for t in m.tris] == [t.tri_flags for t in d.tris]
    assert st["unresolved"] == 0 and st["floor"] == 4 and st["face"] == 4      # uniform floors by floor, mixed by face


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_a_renumbered_mesh_carries_by_position_not_by_coincidence(tmp_path, seed):
    """A tool that re-indexes the vertices: a same-index-set match is now a coincidence and must not carry (the
    overlap guard refuses it); the mixed floor resolves by position, the stacked floor by its level."""
    d = _donor()
    m, st = _rebuild(_renumber(_world_walkmesh_obj_text(d), seed), tmp_path, carry_from=d)
    assert _by_position(m) == _by_position(d)
    assert st["unresolved"] == 0


def test_an_obj_that_lost_its_floor_names_still_carries(tmp_path):
    """One unnamed floor reads as donor floor 0 -- uncorroborated, it must not paint floor 0's alt footstep over the
    door strip and the stacked floor."""
    d = _donor()
    text = "\n".join(ln for ln in _world_walkmesh_obj_text(d).splitlines() if not ln.startswith("o ")) + "\n"
    m, st = _rebuild(text, tmp_path, carry_from=d)
    assert _by_position(m) == _by_position(d)
    assert st["unresolved"] == 0


def test_a_vertex_move_keeps_the_face(tmp_path):
    d = _donor()
    text = _world_walkmesh_obj_text(d).replace("v 1200 0 400", "v 1260 0 450")
    m, _ = _rebuild(text, tmp_path, carry_from=d)
    assert [t.tri_flags for t in m.tris] == [t.tri_flags for t in d.tris]


def test_a_face_added_to_a_uniform_floor_takes_the_floor(tmp_path):
    d = _donor()
    text = _world_walkmesh_obj_text(d)
    text = text.replace("o floor_1", "v -400 0 0\nv -400 0 400\nf 15 1 4\nf 15 4 16\no floor_1")
    m, st = _rebuild(text, tmp_path, carry_from=d)
    added = [t for t in m.tris if 14 in t.vtx]
    assert len(added) == 2 and all(t.tri_flags == 0x1001 for t in added)
    assert st["unresolved"] == 0


def test_a_face_off_the_donor_on_a_mixed_floor_is_unresolved(tmp_path):
    d = _donor()
    text = _world_walkmesh_obj_text(d).replace(
        "o floor_2", "v 2000 0 0\nv 2400 0 0\nv 2400 0 400\nf 15 16 17\no floor_2")
    m, st = _rebuild(text, tmp_path, carry_from=d)
    assert st["unresolved"] == 1
    assert [t.tri_flags for t in m.tris if 14 in t.vtx] == [0x0001]          # left at the default


def test_the_low_byte_is_always_active(tmp_path):
    """A donor's inactive walkmesh-animation frame (0x1002, fields 404 / 2930) loads ACTIVE after a rebuild, as every
    rebuilt triangle did before: the carry moves only the attribute byte."""
    d = _donor()
    d.tris[0].tri_flags = 0x1002
    d.tris[1].tri_flags = 0x1002
    m, _ = _rebuild(_world_walkmesh_obj_text(d), tmp_path, carry_from=d)
    assert m.tris[0].tri_flags == m.tris[1].tri_flags == 0x1001


def test_a_kit_built_donor_carries_nothing_and_indexes_nothing(tmp_path, monkeypatch):
    d = _donor()
    for t in d.tris:
        t.tri_flags = 0x0001

    def boom(*_a, **_k):
        raise AssertionError("indexed the geometry of a donor with nothing to carry")
    monkeypatch.setattr(build, "_WalkIndex", boom)
    m, st = _rebuild(_world_walkmesh_obj_text(d), tmp_path, carry_from=d)
    assert st["unresolved"] == 0 and {t.tri_flags for t in m.tris} == {0x0001}


# ============================================================================ through the build (resolve_walkmesh)

_TOML = """
[field]
id = 30998
name = "TATTR"
area = 11

[camera]
pitch = 45

[walkmesh]
{walk}

[player]
spawn = [{spawn}]
{extra}
"""


def _project(tmp_path, *, walk='obj = "walk.obj"', obj=None, donor=True, spawn="200, 200", extra=""):
    if donor:
        (tmp_path / "walkmesh.bgi").write_bytes(_donor().to_bytes())
    if obj is not None:
        (tmp_path / "walk.obj").write_text(obj, encoding="utf-8", newline="\n")
    t = tmp_path / "t.field.toml"
    t.write_text(_TOML.format(walk=walk, spawn=spawn, extra=extra), encoding="utf-8")
    return build.FieldProject.load(t)


def _resolved(project, warnings=None):
    return bgi.BgiWalkmesh.from_bytes(build.resolve_walkmesh(project, None, warnings))


def test_the_build_carries_the_sibling_donor(tmp_path):
    d = _donor()
    m = _resolved(_project(tmp_path, obj=_world_walkmesh_obj_text(d)))
    assert [t.tri_flags for t in m.tris] == [t.tri_flags for t in d.tris]


def test_an_unresolved_triangle_warns_when_the_donor_has_attributes(tmp_path):
    text = _world_walkmesh_obj_text(_donor()).replace(
        "o floor_2", "v 2000 0 0\nv 2400 0 0\nv 2400 0 400\nf 15 16 17\no floor_2")
    w: list = []
    _resolved(_project(tmp_path, obj=text), w)
    assert any("1 of 9 rebuilt triangle(s) match no donor triangle" in s for s in w), w


def test_an_obj_tag_beats_the_carry_and_a_surface_row_beats_both(tmp_path):
    d = _donor()
    text = _world_walkmesh_obj_text(d).replace("o floor_1", "o floor_1\nusemtl ff9_tri_2001")   # open the door strip
    m = _resolved(_project(tmp_path, obj=text))
    assert [t.tri_flags for t in m.tris][2:6] == [0x2001] * 4
    assert m.tris[0].tri_flags == 0x1001                                                         # untagged: carried
    rows = '\n[[surface]]\nfloor = "floor_0"\nfootstep = "normal"\n'
    m = _resolved(_project(tmp_path, obj=text, extra=rows))
    assert m.tris[0].tri_flags == m.tris[1].tri_flags == 0x2001


def test_a_novel_field_without_a_donor_keeps_the_default(tmp_path):
    m = _resolved(_project(tmp_path, obj=_world_walkmesh_obj_text(_donor()), donor=False))
    assert {t.tri_flags for t in m.tris} == {0x0001}


# ============================================================================ the OBJ tag

def test_tri_tag_round_trips_and_refuses_the_state_byte():
    assert bgi.tri_tag(0xA001) == "ff9_tri_a001"
    assert bgi.parse_tri_tag("ff9_tri_A001") == 0xA001
    assert bgi.parse_tri_tag("FF9_Floor_00") is None and bgi.parse_tri_tag("wood") is None
    with pytest.raises(ValueError, match="4 hex digits"):
        bgi.parse_tri_tag("ff9_tri_10")
    with pytest.raises(ValueError, match="low byte must be 01"):
        bgi.parse_tri_tag("ff9_tri_1002")
    with pytest.raises(ValueError, match="low byte must be 01"):
        bgi.parse_tri_tag("ff9_tri_1081")                                    # 0x80 = the engine's visited mark


def test_usemtl_holds_across_objects_until_the_next_usemtl(tmp_path):
    p = tmp_path / "t.obj"
    p.write_text("v 0 0 0\nv 400 0 0\nv 400 0 400\nv 0 0 400\n"
                 "usemtl ff9_tri_1001\no a\nf 1 2 3\no b\nf 1 3 4\nusemtl Wood\nf 1 2 4\n", encoding="utf-8")
    assert bgi.load_obj_face_flags(str(p)) == [0x1001, 0x1001, None]


def test_a_bad_tag_names_its_line(tmp_path):
    p = tmp_path / "t.obj"
    p.write_text("v 0 0 0\nv 1 0 0\nv 1 0 1\nusemtl ff9_tri_1002\nf 1 2 3\n", encoding="utf-8")
    with pytest.raises(ValueError, match=r"t\.obj:4: "):
        bgi.load_obj_floors(str(p))


def test_tags_follow_the_floor_major_regroup(tmp_path):
    """A reopened floor (`o a / o b / o a`) is regrouped floor by floor; each tag must stay on ITS face."""
    p = tmp_path / "t.obj"
    p.write_text("v 0 0 0\nv 400 0 0\nv 400 0 400\nv 0 0 400\nv 800 0 0\nv 800 0 400\n"
                 "o a\nf 1 2 3\no b\nf 2 5 6\no a\nusemtl ff9_tri_8001\nf 1 3 4\n", encoding="utf-8")
    v, f, fl = bgi.load_obj_floors(str(p))
    m = bgi.build(v, f, floor_ids=fl)
    assert m.regrouped
    assert bgi.apply_face_flags(m, bgi.load_obj_face_flags(str(p))) == 1
    tagged = [t for t in m.tris if t.tri_flags == 0x8001]
    assert len(tagged) == 1 and set(tagged[0].vtx) == {0, 2, 3}


def test_obj_to_bgi_honours_tags_single_and_multi_floor(tmp_path):
    p = tmp_path / "one.obj"
    p.write_text("v 0 0 0\nv 400 0 0\nv 400 0 400\nv 0 0 400\nusemtl ff9_tri_1001\nf 1 2 3\nf 1 3 4\n", encoding="utf-8")
    assert {t.tri_flags for t in bgi.BgiWalkmesh.from_bytes(bgi.obj_to_bgi(str(p))).tris} == {0x1001}
    q = tmp_path / "two.obj"
    q.write_text("v 0 0 0\nv 400 0 0\nv 400 0 400\nv 0 0 400\no a\nf 1 2 3\no b\nusemtl ff9_tri_a001\nf 1 3 4\n",
                 encoding="utf-8")
    assert [t.tri_flags for t in bgi.BgiWalkmesh.from_bytes(bgi.obj_to_bgi(str(q))).tris] == [0x0001, 0xA001]


# ============================================================================ [[surface]]

_QUAD = [(-1200, 0, -50), (1200, 0, -50), (1200, 0, -1000), (-1200, 0, -1000)]   # tri 0 centre (400,-367), tri 1 (-400,-683)


def _quad():
    return bgi.build(_QUAD, [(0, 1, 2), (0, 2, 3)])


def _surf(rows, mesh=None, names=None):
    m = mesh or _quad()
    w: list = []
    build._apply_surfaces(SimpleNamespace(raw={"surface": rows}), m, names, w)
    return m, w


def test_a_zone_picks_whole_triangles_by_centre_and_says_it_cut_them():
    m, w = _surf([{"zone": [[0, 0], [1200, 0], [1200, -600], [0, -600]], "footstep": "alt"}])
    assert [t.tri_flags for t in m.tris] == [0x1001, 0x0001]
    assert any("cuts through 1 triangle" in s for s in w), w


def test_floor_and_bits_set_and_clear():
    m, _ = _surf([{"floor": 0, "footstep": "alt", "blocks": "both"}])
    assert {t.tri_flags for t in m.tris} == {0xD001}
    m, _ = _surf([{"blocks": "player"}, {"footstep": "normal"}], mesh=m)          # npc cleared, step2 -> step1
    assert {t.tri_flags for t in m.tris} == {0xA001}
    m, _ = _surf([{"blocks": "none"}], mesh=m)
    assert {t.tri_flags for t in m.tris} == {0x2001}


def test_a_floor_by_name_and_the_errors():
    m, _ = _surf([{"floor": "deck", "blocks": "npc"}], names=["deck"])
    assert {t.tri_flags for t in m.tris} == {0x4001}
    with pytest.raises(build.BuildError, match="names no floor"):
        _surf([{"floor": "attic", "footstep": "alt"}], names=["deck"])
    with pytest.raises(build.BuildError, match="has 1 floor"):
        _surf([{"floor": 3, "footstep": "alt"}])


def test_a_row_that_picks_nothing_warns():
    _m, w = _surf([{"zone": [[5000, 5000], [5100, 5000], [5100, 5100]], "footstep": "alt"}])
    assert any("picks no triangle" in s for s in w), w


@pytest.mark.parametrize("row, msg", [
    ({"zone": [[0, 0], [1, 0], [1, 1]]}, "sets nothing"),
    ({"footstep": "loud"}, 'footstep = \'loud\''),
    ({"blocks": "zidane"}, "blocks = 'zidane'"),
    ({"floor": -1, "footstep": "alt"}, "floor = -1"),
    ({"zone": [[0, 0], [1, 0]], "footstep": "alt"}, "3 or more"),
])
def test_validate_reports_a_bad_row(row, msg):
    assert any(msg in p for p in build._surface_problems(row, 0)), build._surface_problems(row, 0)


def test_validate_refuses_rows_on_a_verbatim_bgi_and_a_borrow(tmp_path):
    p = _project(tmp_path, walk='bgi = "walkmesh.bgi"', extra='\n[[surface]]\nfootstep = "alt"\n')
    problems: list = []
    build._validate_surfaces(p, problems)
    assert any("cannot change a `[walkmesh] bgi`" in s for s in problems), problems
    with pytest.raises(build.BuildError, match="cannot change a `\\[walkmesh\\] bgi`"):
        build.resolve_walkmesh(p, None, [])
    p.raw["field"]["borrow_bg"] = "fbg_x"
    problems = []
    build._validate_surfaces(p, problems)
    assert any("BG-borrow" in s for s in problems), problems


def test_the_quad_walkmesh_takes_surface_rows(tmp_path):
    p = _project(tmp_path, walk="quad = [[-1200, -50], [1200, -50], [1200, -1000], [-1200, -1000]]", donor=False,
                 extra='\n[[surface]]\nfootstep = "alt"\n')
    assert {t.tri_flags for t in _resolved(p).tris} == {0x1001}


# ============================================================================ footsteps + the after-battle restore

def test_the_template_registers_912_for_both_kinds():
    fs = N.player_footsteps(data.blank_field_bytes("us"))
    assert {(c, s) for c, _clip, _fr, s in fs if c in (16, 17)} == {(16, 912), (17, 912)}
    assert sorted({(clip, fr) for _c, clip, fr, _s in fs}) == [(25, 4), (25, 13), (38, 0), (38, 8)]


def test_set_player_footsteps_patches_only_its_code_in_place():
    src = data.blank_field_bytes("us")
    out = N.set_player_footsteps(src, alt=907)
    assert len(out) == len(src)
    fs = N.player_footsteps(out)
    assert {s for c, *_r, s in fs if c == 17} == {907} and {s for c, *_r, s in fs if c == 16} == {912}
    out = N.set_player_footsteps(src, normal=914, alt=923)
    assert {(c, s) for c, *_r, s in N.player_footsteps(out) if c in (16, 17)} == {(16, 914), (17, 923)}
    with pytest.raises(ValueError, match="0-65535"):
        N.set_player_footsteps(src, alt=70000)


def test_the_footstep_restore_copies_the_rows_to_player_tag_11():
    src = N.set_player_footsteps(data.blank_field_bytes("us"), alt=907)
    out, call = reinit.add_footstep_restore(src)
    assert call == opcodes.run_script_async(0, 250, 11)
    eb = EbScript.from_bytes(out)
    pe = N._find_player_entry(eb)
    f11 = eb.entry(pe).func_by_tag(11)
    body = out[f11.abs_start:f11.abs_end]
    rows = [tuple(i.args) for i in eb.instrs(f11) if i.op == 0x88]
    assert rows == N.player_footsteps(out) and len(rows) == 12 and body.endswith(opcodes.RETURN)
    assert reinit.add_footstep_restore(out) == (out, b"")                      # tag taken: unchanged


_FIELD = ('[field]\nid = 30997\nname = "STEPS"\narea = 11\n\n[camera]\npitch = 45\n'
          "\n[walkmesh]\nquad = [[-1200, -50], [1200, -50], [1200, -1000], [-1200, -1000]]\n"
          "\n[player]\nspawn = [0, -300]\nfootstep_alt = 907\n")


def test_a_battle_field_restores_footsteps_and_the_mask_after_a_fight(tmp_path):
    p = tmp_path / "s.field.toml"
    p.write_text(_FIELD + "\n[encounter]\nscene = 67\n", encoding="utf-8")
    proj = build.FieldProject.load(p)
    assert build.validate(proj) == []
    out = build.build_script(proj, "us", {})
    eb = EbScript.from_bytes(out)
    f10 = eb.entry(0).func_by_tag(10)
    body = out[f10.abs_start:f10.abs_end]
    assert body.startswith(opcodes.run_script_async(0, 250, 11) + opcodes.set_triangle_flag_mask(127))
    assert body.endswith(opcodes.ENABLE_MOVE + opcodes.set_triangle_flag_mask(255) + opcodes.RETURN)
    f11 = eb.entry(N._find_player_entry(eb)).func_by_tag(11)
    assert {tuple(i.args)[3] for i in eb.instrs(f11) if i.op == 0x88 and i.args[0] == 17} == {907}


def test_footstep_ids_are_validated(tmp_path):
    p = tmp_path / "s.field.toml"
    p.write_text(_FIELD.replace("footstep_alt = 907", "footstep_alt = -1"), encoding="utf-8")
    assert any("footstep_alt = -1" in s for s in build.validate(build.FieldProject.load(p)))


# ============================================================================ the NPC view, the lints, verify

def test_npc_view_is_the_identity_without_an_npc_strip_and_a_wall_with_one():
    m = _quad()
    assert pathfind.npc_view(m) is m
    m.tris[0].tri_flags = 0x4001
    v = pathfind.npc_view(m)
    assert v is not m
    assert m.point_on_walkmesh(400, -367) is not None and v.point_on_walkmesh(400, -367) is None
    assert pathfind.PlayerWalkmesh(m).point_on_walkmesh(400, -367) is not None     # the player's bar is 0x80
    m.tris[0].tri_flags = 0x8001
    assert pathfind.PlayerWalkmesh(m).point_on_walkmesh(400, -367) is None


def _novel(tmp_path, extra, spawn="0, -300"):
    return _project(tmp_path, walk="quad = [[-1200, -50], [1200, -50], [1200, -1000], [-1200, -1000]]",
                    donor=False, spawn=spawn, extra=extra)


def _warns(project):
    return build.verify_walkmesh(project)["warnings"]


def test_lint_an_inaudible_alternate_footstep_on_a_novel_field(tmp_path):
    rows = '\n[[surface]]\nfloor = 0\nfootstep = "alt"\n'
    w = _warns(_novel(tmp_path, rows))
    assert any("the surface is inaudible" in s for s in w), w
    p = _novel(tmp_path, rows)
    p.raw["player"]["footstep_alt"] = 907
    assert not any("inaudible" in s for s in _warns(p))


def test_lint_door_strips_against_spawn_gateway_and_npc(tmp_path):
    rows = ('\n[[surface]]\nzone = [[0, 0], [1200, 0], [1200, -600], [0, -600]]\nblocks = "both"\n'
            '\n[[gateway]]\nto = 4000\nzone = [[300, -300], [500, -300], [500, -450], [300, -450]]\n'
            '\n[[npc]]\nname = "Guard"\npreset = "vivi"\npos = [400, -367]\n')
    w = _warns(_novel(tmp_path, rows, spawn="400, -360"))
    assert any(s.startswith("player spawn (400, -360) is on a triangle closed to the player") for s in w), w
    assert any("its zone lies only on triangles closed to the player" in s for s in w), w
    assert any("NPC 'Guard' at (400, -367) stands on a triangle closed to NPCs" in s for s in w), w


def test_verify_counts_the_attributes(tmp_path):
    d = _donor()
    rep = build.verify_walkmesh(_project(tmp_path, obj=_world_walkmesh_obj_text(d)))
    assert rep["attributes"] == {"alt_footstep": 2, "closed_to_player": 4, "closed_to_npcs": 0}
