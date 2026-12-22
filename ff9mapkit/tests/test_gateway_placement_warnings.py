"""Two gateway mistakes Check used to pass in silence, both made by following the tutorials (played 2026-12-21).

* A gateway put "at the doorway" of a verbatim fork sat under the donor's own door: that door fired first and the
  player landed in the real game. Nothing in the file shows a donor door, so nothing compared the two.
* A sample exit covered the sample's own NPC: walking up to talk could leave the room.
"""
from __future__ import annotations

import pytest

from ff9mapkit import build as B
from ff9mapkit import data
from ff9mapkit.content import gateway as G

BASE = ('[field]\nid = 4003\nname = "R"\n\n[camera]\npitch = 48\ndistance = 4500\nfov = 42.2\n\n'
        '[walkmesh]\nquad = [[-2000,-2000],[2000,-2000],[2000,2000],[-2000,2000]]\n\n'
        '[player]\nspawn = [1900, -1900]\n\n')
DOOR = [(1000, 0), (1400, 0), (1400, 300), (1000, 300)]           # the donor's door to 1907


def _project(tmp_path, body, *, verbatim=True, extra=""):
    if verbatim:
        eb = G.inject_gateway(data.blank_field_bytes("us"), 1907, zone=G.quad_zone(DOOR))
        (tmp_path / "d.bin").write_bytes(eb)
        body = f'[verbatim_eb]\nbin = "d.bin"\ndonor = 1911\n{extra}\n' + body
    p = tmp_path / "z.field.toml"
    p.write_text(BASE + body, encoding="utf-8")
    return B.FieldProject.load(p)


def _gw(x1, z1, x2, z2, to=4201, more=""):
    return f"[[gateway]]\nto = {to}\nzone = [[{x1},{z1}],[{x2},{z1}],[{x2},{z2}],[{x1},{z2}]]\n{more}\n"


# ----------------------------------------------------------------------------------------- the donor's doors
def test_a_gateway_under_the_donors_door_is_reported_by_check(tmp_path):
    proj = _project(tmp_path, _gw(1100, 100, 1300, 200))
    msgs = B.lint_donor_door_overlaps(proj)
    assert len(msgs) == 1 and "gateway -> 4201" in msgs[0] and "field 1907" in msgs[0]
    assert msgs[0] in B.lint_all(proj).logic                           # wired, not only written


def test_clear_of_the_door_or_only_touching_it_is_quiet(tmp_path):
    assert B.lint_donor_door_overlaps(_project(tmp_path, _gw(-500, 0, -100, 300))) == []
    assert B.lint_donor_door_overlaps(_project(tmp_path, _gw(600, 0, 1000, 300))) == []


def test_a_door_retargeted_to_the_same_room_is_no_loss(tmp_path):
    same = _project(tmp_path, _gw(1100, 100, 1300, 200), extra="retarget = { 1907 = 4201 }")
    assert B.lint_donor_door_overlaps(same) == []
    other = _project(tmp_path, _gw(1100, 100, 1300, 200), extra="retarget = { 1907 = 4205 }")
    assert "field 4205 (retargeted from 1907)" in B.lint_donor_door_overlaps(other)[0]


def test_a_walk_on_event_is_starved_the_same_way(tmp_path):
    ev = '[[event]]\nname = "msg"\nmessage = "hi"\nzone = [[1100,100],[1300,100],[1300,200],[1100,200]]\n'
    msgs = B.lint_donor_door_overlaps(_project(tmp_path, ev))
    assert len(msgs) == 1 and "event 'msg'" in msgs[0] and "retarget" not in msgs[0]


def test_a_door_the_author_edited_is_not_judged(tmp_path):
    from ff9mapkit import eventscan
    proj = _project(tmp_path, _gw(1100, 100, 1300, 200))
    entry = eventscan.scan_gateways((tmp_path / "d.bin").read_bytes())[0]["entry"]
    proj.raw["logic_edit"] = [{"entry": entry}]
    assert B.lint_donor_door_overlaps(proj) == []


def test_a_carried_story_door_on_a_re_authorable_fork_counts_too(tmp_path):
    from ff9mapkit import eventscan
    eb = G.inject_gateway(data.blank_field_bytes("us"), 1907, zone=G.quad_zone(DOOR))
    blob = eventscan.scan_gateway_entries(eb)[0]["entry_bytes"]
    (tmp_path / "g.bin").write_bytes(blob)
    proj = _project(tmp_path, '[[gateway_carry]]\nbin = "g.bin"\n\n' + _gw(1100, 100, 1300, 200), verbatim=False)
    assert "field 1907" in B.lint_donor_door_overlaps(proj)[0]


@pytest.mark.parametrize("body", ["", '[[gateway]]\nto = 4201\nzone = [["x",0],[1,1],[2,2],[3,3]]\n'])
def test_a_missing_script_or_a_broken_zone_never_crashes_the_lint(tmp_path, body):
    proj = _project(tmp_path, body or _gw(1100, 100, 1300, 200))
    if not body:
        (tmp_path / "d.bin").unlink()
    assert B.lint_donor_door_overlaps(proj) == []
    assert B.lint_standing_in_gateways(proj) == []


# ----------------------------------------------------------------------------------------- standing in the exit
NPC = '[[npc]]\nname = "Guide"\npreset = "vivi"\npos = [600, -450]\ndialogue = "Hi"\n'


def _standing(tmp_path, body):
    return B.lint_standing_in_gateways(_project(tmp_path, body, verbatim=False))


def test_an_npc_or_chest_inside_an_exit_is_reported_by_check(tmp_path):
    proj = _project(tmp_path, NPC + _gw(300, -400, 700, -800)
                    + "[[chest]]\npos = [400, -700]\ngil = 5\nflag = 8720\n", verbatim=False)
    msgs = B.lint_standing_in_gateways(proj)
    assert len(msgs) == 2 and "NPC 'Guide'" in msgs[0] and "chest #0" in msgs[1]
    assert set(msgs) <= set(B.lint_all(proj).logic)


def test_beside_the_exit_is_quiet(tmp_path):
    assert _standing(tmp_path, NPC + _gw(1000, -400, 1400, -800)) == []


def test_never_there_together_is_quiet(tmp_path):
    guard = NPC + "requires_flag_clear = 8720\n"
    assert _standing(tmp_path, guard + _gw(300, -400, 700, -800, more="requires_flag = 8720")) == []
    assert len(_standing(tmp_path, guard + _gw(300, -400, 700, -800))) == 1


def test_a_guard_in_an_exit_that_is_always_closed_is_quiet(tmp_path):
    assert _standing(tmp_path, NPC + _gw(300, -400, 700, -800, more="blocked = true")) == []
