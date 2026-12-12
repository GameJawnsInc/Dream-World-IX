"""The World tab's story card (``workspace/worldstory.py``, editor rung C28): ground that changes when the story does.

The Reshape card's stamp made in the ground the blocks switch TO, one ``world-terrain --form 2 --when`` call; the
condition's three spellings; the map-edge and stock-story-block laws; the one-call Accept and its recipe row; a
placed story change opened again; Show before / Show after for a flag; the World tab's menu entry, the Edit routing
of a form-2 row, and the Story switch that draws the After ground; ``world_reload.py --flag``."""
from __future__ import annotations

import os

import numpy as np
import pytest

from ff9mapkit import cli
from ff9mapkit.world import draft as D
from ff9mapkit.world import forms as F
from ff9mapkit.world import recipe as RC
from ff9mapkit.world import terrainedit as TE

from .test_world_forestedit import _game, _mod
from .test_worldcoast import REAL_GAME, _pin  # noqa: F401  (the autouse install guard; the install resolved first)

COND = "(GetEventGlobalByte(1089) & 1) != 0"                 # story flag 8712


# ---------------------------------------------------------------- the command and its row
def test_a_story_stamp_is_the_reshape_with_form_2_and_when():
    argv = TE.command("M", (396.0, -478.0), op="raise", radius=12, amount=2, dry_run=False, when=f" {COND} ")
    assert argv == ["world-terrain", "--mod-folder", "M", "--at", "396,-478", "--radius", "12", "--raise", "2",
                    "--form", "2", "--when", COND]
    a = cli.build_parser().parse_args(argv)
    assert (a.form, a.when) == (2, COND)
    assert RC.row_for(argv) == {"table": "terrain", "at": [396.0, -478.0], "radius": 12.0, "op": "raise",
                                "amount": 2.0, "form": 2, "when": COND}
    with pytest.raises(ValueError, match="do not balance"):
        TE.command("M", (396.0, -478.0), op="raise", radius=12, amount=2, when="(1 == 1")
    assert F.describe_condition(COND) == "story flag 8712 is set"
    assert F.describe_condition("ScenarioCounter >= 6000") == "the story reaches ScenarioCounter 6000"
    assert F.describe_condition("WorldDisc == 4") == "WorldDisc == 4 holds"


def test_report_json_carries_the_story_change(monkeypatch, tmp_path):
    from ff9mapkit.world import terrain as T
    summary = {"op": "raise", "radius": 12.0, "dry_run": False, "disc": 1, "blocks": [{"block": [6, 7], "moved": 9}],
               "skipped_sea": [], "off_grid": [], "stacked_on": [], "pinned": 0, "walkability": {},
               "form": 2, "place": "custom cell(s)", "when": COND, "arms": [[6, 7]],
               "mirror": {"replay": {"disc": 4, "arms": True}}}
    monkeypatch.setattr(T, "reshape", lambda mod, **kw: summary)
    out = tmp_path / "v.json"
    ns = cli.build_parser().parse_args(["world-terrain", "--mod-folder", "M", "--at", "396,-478", "--radius", "12",
                                        "--raise", "2", "--form", "2", "--when", COND, "--report-json", str(out)])
    assert cli._cmd_world_terrain(ns) == 0
    import json
    r = json.loads(out.read_text(encoding="utf-8"))["report"]
    assert (r["when"], r["arms"], r["disc4"]) == (COND, [[6, 7]], True)
    summary["mirror"] = {"replay": {"refused": "the walk gate"}}
    assert cli._cmd_world_terrain(ns) == 0 and json.loads(out.read_text(encoding="utf-8"))["report"]["disc4"] is False


# ---------------------------------------------------------------- the card
@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6", reason="GUI extra not installed")   # the card half only: the kit half runs anyway
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _card(app, tmp_path, run, on_reload=None, **kw):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worldstory import StoryTool
    from ff9mapkit.workspace.worldview3d import WorldView3DPanel
    from ff9mapkit.world.forestedit import SoupIndex
    game = _game(tmp_path)
    src = _mod(game, "FF9CustomMap-world", ((0, 0),))
    panel = WorldView3DPanel(pick_palette("dark"))
    empty = SoupIndex({"pos": np.zeros((0, 3)), "tris": np.zeros((0, 3), dtype=np.int64), "meta": [], "coast": [],
                       "blocks": []})
    tool = StoryTool(pick_palette("dark"), panel, game_fn=lambda: game, source_fn=lambda: src, runner=run,
                     drafts_root=tmp_path / "drafts", sync=True, soup_fn=lambda folder: empty, on_reload=on_reload,
                     **kw)
    tool.open_tool()
    return tool, panel


def _answer(kind, argv):
    return {"ok": True, "dry_run": kind == "check", "center": [396.0, -478.0], "blocks": [[6, 7]],
            "written": [], "refused": None,
            "report": {"op": "raise", "radius": 12.0, "moved": 80, "pinned": 0, "max_slope_deg": 20.0,
                       "flank_warn": False, "flatten_height": None, "stacked_on": 0, "skipped_sea": 0,
                       "entrances": [], "when": argv[argv.index("--when") + 1], "arms": [[6, 7]],
                       "disc4": None if kind == "check" else True}}


def _check(tool):
    tool._timer.stop()
    tool._check()


def test_the_card_stamps_a_story_change_in_one_call(app, tmp_path):
    from .test_worldforest import Scripted
    run = Scripted(_answer)
    tool, panel = _card(app, tmp_path, run)
    assert tool.title_lbl.text() == "Change with the story" and tool.when_kind() == "flag"
    assert tool.flag_spin.value() == 8712 and COND in tool.flag_spin.toolTip()   # the condition as written
    tool.place(396.0, -478.0, 5.0)
    _check(tool)
    (argv,) = run.argvs
    assert argv[5:] == TE.command(tool.draft(), (396.0, -478.0), op="raise", radius=12.0, amount=2.0, dry_run=True,
                                  report=argv[-1], when=COND)
    said = "Block (6,7) switches to it once story flag 8712 is set. Accept writes it, disc 4 too."
    assert said in tool.verdict_lbl.text()
    tool.accept_btn.click()
    assert len(run.argvs) == 2                            # ONE call: the verb's own replay does disc 4
    one = run.argvs[1]
    assert "--disc" not in one and "--skip-mirror" not in one and "--dry-run" not in one
    assert D.recipe_rows(tool.draft()) == [{"table": "terrain", "at": [396.0, -478.0], "radius": 12.0, "op": "raise",
                                            "amount": 2.0, "form": 2, "when": COND}]
    assert tool._disc4 is True


def test_the_condition_s_three_spellings(app, tmp_path):
    from .test_worldforest import Scripted
    run = Scripted(_answer)
    tool, _p = _card(app, tmp_path, run)
    tool.flag_spin.setValue(9001)
    assert tool.when() == F.flag_condition(9001) and tool.flag() == 9001
    tool.when_box.setCurrentIndex(tool.when_box.findData("scenario"))
    tool.scenario_spin.setValue(7000)
    assert tool.when() == "ScenarioCounter >= 7000" and tool.flag() is None
    assert tool.scenario_spin.isVisibleTo(tool) and not tool.flag_spin.isVisibleTo(tool)
    tool.when_box.setCurrentIndex(tool.when_box.findData("custom"))
    assert tool.cond_edit.isVisibleTo(tool) and not tool.flag_spin.isVisibleTo(tool)
    tool.cond_edit.setText("WorldDisc == 1 && ScenarioCounter >= 5000")
    assert tool.when() == "WorldDisc == 1 && ScenarioCounter >= 5000"
    tool.cond_edit.setText("(GetEventGlobalByte(1090) & 4 != 0")            # unbalanced: unreadable, so no check
    assert tool.when() is None
    tool.place(396.0, -478.0, 5.0)
    _check(tool)
    assert not run.argvs and "condition cannot be read" in tool.verdict_lbl.text()
    assert tool.handles() is None


def test_the_card_refuses_a_stock_story_block_and_the_map_s_edge(app, tmp_path):
    from .test_worldforest import Scripted
    run = Scripted(_answer)
    tool, _p = _card(app, tmp_path, run)
    tool.place(19 * 64.0 + 32.0, -(10 * 64.0 + 32.0), 5.0)                     # Alexandria's block (19,10)
    _check(tool)
    assert not run.argvs and "already changes with Alexandria" in tool.verdict_lbl.text()
    tool.place(6.0, -478.0, 3.0)
    _check(tool)
    assert not run.argvs and "world's seam" in tool.verdict_lbl.text()


def test_the_card_opens_a_placed_story_change_again(app, tmp_path):
    from .test_worldforest import Scripted
    tool, _p = _card(app, tmp_path, Scripted(_answer))
    for row, kind in (({"table": "terrain", "at": [396.0, -478.0], "radius": 9.0, "op": "lower", "amount": 1.5,
                        "form": 2, "when": F.flag_condition(9123)}, "flag"),
                      ({"table": "terrain", "at": [396.0, -478.0], "radius": 9.0, "op": "raise", "amount": 3.0,
                        "form": 2, "when": "ScenarioCounter >= 8800"}, "scenario"),
                      ({"table": "terrain", "at": [396.0, -478.0], "radius": 9.0, "op": "raise", "amount": 3.0,
                        "form": 2, "when": "WorldDisc == 1 && ScenarioCounter >= 1"}, "custom")):
        tool.edit_row(row, label="story change", on_accepted=lambda *a: None, on_cancel=lambda *a: None)
        assert tool.when_kind() == kind and RC.canon(tool.row()) == RC.canon(row)
        tool._end_edit()


def test_show_before_and_after_set_the_flag_then_reload(app, tmp_path):
    from .test_worldforest import Scripted
    calls = []
    tool, _p = _card(app, tmp_path, Scripted(_answer), on_reload=lambda *a, **k: calls.append((a, k)))
    tool.place(396.0, -478.0, 5.0)
    _check(tool)
    tool.accept_btn.click()
    assert tool.show_after_btn.isVisibleTo(tool) and tool.show_before_btn.isVisibleTo(tool)
    assert not tool.show_btn.isVisibleTo(tool)            # a flag: the two buttons stand in for Show in game
    assert "Set story flag 8712 in the running game" in tool.show_after_btn.toolTip()
    tool.show_after_btn.click()
    tool.show_before_btn.click()
    assert calls == [((396.0, -478.0), {"flag": (8712, True)}), ((396.0, -478.0), {"flag": (8712, False)})]
    tool.when_box.setCurrentIndex(tool.when_box.findData("scenario"))   # no flag to set: Show in game as it stands
    assert tool.show_btn.isVisibleTo(tool) and not tool.show_after_btn.isVisibleTo(tool)


# ---------------------------------------------------------------- the World tab
def test_the_menu_the_edit_routing_and_the_story_switch(app, tmp_path):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worlddoc import WorldDoc
    doc = WorldDoc(pick_palette("dark"))
    act = doc.tool_actions["story"]
    assert act.text() == "Change with the story" and "--form 2 --when" in act.toolTip()
    assert hasattr(doc, "open_story") and set(doc.EDIT_CARDS) == set(RC.EDITABLE_TABLES)   # no new table
    assert [doc.story_box.itemData(i) for i in range(doc.story_box.count())] == [1, 2]
    assert doc.story_box.accessibleName() == "3D view story"

    class Census:
        root = _mod(_game(tmp_path), "FF9CustomMap-world", ((0, 0),))
    doc._census, doc._game = Census(), _game(tmp_path)
    site, cap = doc._render_site()
    assert site.form == 1 and "After the story changes" not in cap
    doc.story_box.setCurrentIndex(doc.story_box.findData(2))
    site, cap = doc._render_site()
    assert site.form == 2 and "After the story changes" in cap


def test_a_form_2_row_opens_the_story_card(app, tmp_path, monkeypatch):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worlddoc import WorldDoc
    doc = WorldDoc(pick_palette("dark"))
    opened = []
    monkeypatch.setattr(doc, "_open_carry", lambda which, **k: opened.append(which) or None)
    monkeypatch.setattr(doc, "_load_view3d", lambda **k: None)

    class Bar:
        def cancel_edit(self, *a):
            pass
    doc._recipe = Bar()
    doc._edit_step({"table": "terrain", "at": [1.0, -2.0], "radius": 8.0, "op": "raise", "amount": 1.0}, "reshape")
    doc._edit_step({"table": "terrain", "at": [1.0, -2.0], "radius": 8.0, "op": "raise", "amount": 1.0, "form": 2,
                    "when": COND}, "story change")
    assert opened == ["terrain", "story"] and doc.story_box.currentData() == 2


# ---------------------------------------------------------------- the building and the entrance (rung C29)
def _answer_forms(kind, argv):
    """world-forms --building2/--entrance2 --report-json, as the verb writes it (cli._forms_report_json)."""
    b2 = "--building2" in argv
    i = argv.index("--building2" if b2 else "--entrance2")
    x, y, what = argv[i + 1], argv[i + 2], argv[i + 3]
    rep = {"when": argv[argv.index("--when") + 1], "arms": [1, 4], "disc4": True, "disc4_note": None}
    if b2:
        rep.update(kind="remove" if what == "none" else "add", fill_tris=26 if what == "none" else 0, hole_u2=117.0,
                   footprint_blocked=0 if what == "none" else 12, entrances=[])
    else:
        rep.update(kind=what, tags={"form1": [[37, 24, 1]], "form2": []}, tags_before={}, changed={})
        if what == "only":                             # disc 4's own ground lacks the entrance
            rep.update(arms=[1], disc4=False, disc4_note="refused on disc 4, which keeps this block as it is: "
                                                         "Block[18][12] has no entrance tiles in either form")
    return {"ok": True, "dry_run": kind == "check", "center": [64.0 * int(x) + 32.0, -(64.0 * int(y) + 32.0)],
            "blocks": [[int(x), int(y)]], "written": [], "refused": None, "report": rep}


def _cell_centre(cell):
    return 64.0 * cell[0] + 32.0, -(64.0 * cell[1] + 32.0)


def test_the_building_removed_on_a_block_in_one_call(app, tmp_path):
    from ff9mapkit.world import storyedit as SE
    from .test_worldforest import Scripted
    run = Scripted(_answer_forms)
    tool, panel = _card(app, tmp_path, run)
    tool.change_box.setCurrentIndex(tool.change_box.findData("building"))
    assert tool.op_box.isHidden() and tool.radius.isHidden() and tool.falloff_box.isHidden()
    assert not tool.building_box.isHidden() and tool.obj_btn.isHidden() and tool.entrance_box.isHidden()
    tool.place(*_cell_centre((6, 12)), 3.0)
    _check(tool)
    (argv,) = run.argvs
    assert argv[5:] == SE.command(tool.draft(), _cell_centre((6, 12)), change="building", when=COND,
                                  building="none", dry_run=True, report=argv[-1])
    assert argv[5:9] == ["world-forms", "--mod-folder", str(tool.draft()), "--building2"]
    said = ("Passes every gate on block (6,12): the building is removed once story flag 8712 is set, and the hole "
            "under it filled with 26 tiles from the ground round it. Accept writes it, disc 4 too.")
    assert tool.verdict_lbl.text() == said
    tri, rim = SE.ghost((6, 12), 3.0)
    assert np.allclose(panel._ghost["poly"], rim[:, [0, 2]])       # the ghost is the block, inset
    tool.accept_btn.click()
    assert len(run.argvs) == 2 and "--dry-run" not in run.argvs[1]
    assert D.recipe_rows(tool.draft()) == [{"table": "building2", "cell": [6, 12], "building": "none", "when": COND}]


def test_another_building_needs_its_obj_and_stands_where_you_click(app, tmp_path):
    from .test_worldforest import Scripted
    run = Scripted(_answer_forms)
    obj = tmp_path / "beacon.obj"
    obj.write_text("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n")
    tool, _p = _card(app, tmp_path, run)
    tool._pick_file = lambda: str(obj)
    tool.change_box.setCurrentIndex(tool.change_box.findData("building"))
    tool.building_box.setCurrentIndex(tool.building_box.findData("obj"))
    assert not tool.obj_btn.isHidden() and tool.obj_lbl.text() == "No OBJ picked"
    tool.place(468.0, -796.0, 3.0)
    _check(tool)
    assert not run.argvs and "pick the building's OBJ first" in tool.verdict_lbl.text() and tool.handles() is None
    tool.obj_btn.click()
    assert tool.obj_lbl.text() == "beacon.obj"
    _check(tool)
    (argv,) = run.argvs
    assert argv[8:15] == ["--building2", "7", "12", str(obj), "--at", "468", "-796"]
    assert "beacon.obj stands there once story flag 8712 is set (render only" in tool.verdict_lbl.text()
    assert tool.row() == {"table": "building2", "cell": [7, 12], "building": str(obj), "at": [468.0, -796.0],
                          "when": COND}


def test_the_entrance_closes_or_opens_and_disc_4_s_refusal_is_said(app, tmp_path):
    from .test_worldforest import Scripted
    run = Scripted(_answer_forms)
    tool, _p = _card(app, tmp_path, run)
    tool.change_box.setCurrentIndex(tool.change_box.findData("entrance"))
    assert not tool.entrance_box.isHidden() and tool.building_box.isHidden() and tool.op_box.isHidden()
    tool.place(*_cell_centre((18, 12)), 3.0)
    _check(tool)
    assert run.argvs[0][8:12] == ["--entrance2", "18", "12", "off"]
    assert "its entrance closes once story flag 8712 is set. Accept writes it, disc 4 too." in tool.verdict_lbl.text()
    tool.entrance_box.setCurrentIndex(tool.entrance_box.findData("only"))
    _check(tool)
    assert run.argvs[1][8:12] == ["--entrance2", "18", "12", "only"]
    assert ("its entrance opens only once story flag 8712 is set. Accept writes it; disc 4 keeps this block as it is "
            "(Block[18][12] has no entrance tiles in either form).") in tool.verdict_lbl.text()
    tool.accept_btn.click()
    assert tool._disc4 is False
    assert D.recipe_rows(tool.draft())[-1] == {"table": "entrance2", "cell": [18, 12], "mode": "only", "when": COND}


def test_a_stock_story_block_is_refused_for_a_building_too(app, tmp_path):
    from .test_worldforest import Scripted
    run = Scripted(_answer_forms)
    tool, _p = _card(app, tmp_path, run)
    tool.change_box.setCurrentIndex(tool.change_box.findData("building"))
    tool.place(*_cell_centre((19, 10)), 3.0)
    _check(tool)
    assert not run.argvs and "block (19,10) already changes with Alexandria" in tool.verdict_lbl.text()


def test_placed_building_and_entrance_changes_open_again(app, tmp_path):
    from .test_worldforest import Scripted
    tool, _p = _card(app, tmp_path, Scripted(_answer_forms))
    for row, kind in (({"table": "building2", "cell": [6, 12], "building": "none", "when": COND}, "building"),
                      ({"table": "building2", "cell": [7, 12], "building": r"C:\art\beacon.obj", "at": [468.0, -796.0],
                        "when": "ScenarioCounter >= 8800"}, "building"),
                      ({"table": "entrance2", "cell": [18, 12], "mode": "only", "when": COND}, "entrance"),
                      ({"table": "terrain", "at": [396.0, -478.0], "radius": 9.0, "op": "raise", "amount": 3.0,
                        "form": 2, "when": COND}, "ground")):
        tool.edit_row(row, label="story change", on_accepted=lambda *a: None, on_cancel=lambda *a: None)
        assert tool.change() == kind and RC.canon(tool.row()) == RC.canon(row)
        tool._end_edit()


def test_a_building2_or_entrance2_row_opens_the_story_card(app, tmp_path, monkeypatch):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worlddoc import WorldDoc
    doc = WorldDoc(pick_palette("dark"))
    opened = []
    monkeypatch.setattr(doc, "_open_carry", lambda which, **k: opened.append(which) or None)
    monkeypatch.setattr(doc, "_load_view3d", lambda **k: None)

    class Bar:
        def cancel_edit(self, *a):
            pass
    doc._recipe = Bar()
    for row in ({"table": "building2", "cell": [6, 12], "building": "none", "when": COND},
                {"table": "entrance2", "cell": [18, 12], "mode": "off", "when": COND}):
        doc._edit_step(row, "story change")
    assert opened == ["story", "story"] and doc.story_box.currentData() == 2
    assert doc.EDIT_CARDS["building2"] == doc.EDIT_CARDS["entrance2"] == "story"
    assert "remove a block's building" in doc.tool_actions["story"].toolTip()


# ---------------------------------------------------------------- who sets the flag (rung C30)
def test_every_verdict_says_who_sets_the_flag_or_that_nothing_does(app, tmp_path):
    from .test_worldforest import Scripted
    said = {"text": "Story flag 8712 is set by field 30911 (BGI1).", "short": "Set by field 30911 (BGI1).",
            "state": "ok"}

    def answer(kind, argv):
        v = _answer(kind, argv)
        v["report"]["set_by"] = dict(said, flag=8712, writers=[], scripts=3)
        return v
    tool, _p = _card(app, tmp_path, Scripted(answer))
    tool.place(396.0, -478.0, 3.0)
    _check(tool)
    text = tool.verdict_lbl.text()                        # the short form: the verdict has three lines at 150%
    assert text.startswith("Passes every gate: 80 ground corners") and text.endswith(
        "Accept writes it, disc 4 too. Set by field 30911 (BGI1).")
    assert tool.verdict_lbl.property("state") == "ok"
    said.update(text="Nothing the game loads sets story flag 8712, so this never happens in play: ...", state="warn",
                short="Nothing the game loads sets it, so this never happens in play.")
    tool.radius.setValue(10.0)
    _check(tool)
    assert "so this never happens in play" in tool.verdict_lbl.text() and tool.verdict_lbl.property("state") == "warn"
    assert tool.accept_btn.isEnabled()                   # a warning, not a refusal: Show after can still try it


def test_the_flags_button_lists_the_flags_the_game_sets_by_script(app, tmp_path):
    from .test_worldforest import Scripted
    rows = [{"folder": "FF9CustomMap", "kind": "field", "name": "BGI1", "field": 30911, "path": "a", "error": None,
             "writes": [{"bit": 9531, "value": 1, "entry": 0, "tag": 0}, {"bit": 9532, "value": 0, "entry": 0,
                                                                          "tag": 0}]},
            {"folder": "FF9CustomMap", "kind": "world", "name": "WORLD11", "field": None, "path": "b", "error": None,
             "writes": [{"bit": 9531, "value": None, "entry": 0, "tag": 0}, {"bit": 9540, "value": None,
                                                                             "entry": 0, "tag": 0},
                        {"bit": 8000, "value": 1, "entry": 0, "tag": 0}]}]           # 8000: not a story flag
    scans = []
    tool, _p = _card(app, tmp_path, Scripted(_answer), flag_scan=lambda game: scans.append(game) or rows)
    assert not tool.flags_btn.isHidden()
    tool.flags_btn.click()
    menu = tool.flag_menu
    head, *subs = menu.actions()
    assert head.text() == "Story flags, by the script that sets them (2 scripts read from the mod folders):"
    assert not head.isEnabled()
    assert [a.text() for a in subs] == ["field 30911 (BGI1)", "world script WORLD11"]
    assert list(tool.flag_submenus) == ["field 30911 (BGI1)", "world script WORLD11"]
    bgi, world = tool.flag_submenus.values()
    assert [a.text() for a in bgi.actions()] == ["9531 (also 1 more)"]                    # 9532 is only cleared
    assert [a.text() for a in world.actions()] == ["9531 (computed) (also 1 more)", "9540 (computed)"]
    world.actions()[1].trigger()
    assert tool.flag_spin.value() == 9540 and tool.flag() == 9540
    tool.flags_btn.click()                               # read again: a field deployed since shows (GUI audit)
    assert len(scans) == 2 and tool.flags_btn.text() == "Flags…" and tool.flags_btn.isEnabled()
    tool.when_box.setCurrentIndex(tool.when_box.findData("scenario"))
    assert tool.flags_btn.isHidden()


def test_a_failed_flag_read_says_why_and_frees_the_button(app, tmp_path):
    from .test_worldforest import Scripted

    def broken(game):
        raise OSError("the mod folder went away")
    tool, _p = _card(app, tmp_path, Scripted(_answer), flag_scan=broken)
    tool.flags_btn.click()
    assert "could not be read: the mod folder went away" in tool.verdict_lbl.text()
    assert tool.flags_btn.isEnabled() and tool.flag_menu is None


def test_no_script_setting_a_flag_says_so_in_the_menu(app, tmp_path):
    from .test_worldforest import Scripted
    rows = [{"folder": "M", "kind": "field", "name": "QUIET", "field": 30001, "path": "q", "error": None,
             "writes": [{"bit": 9600, "value": 0, "entry": 0, "tag": 0}]}]
    tool, _p = _card(app, tmp_path, Scripted(_answer), flag_scan=lambda game: rows)
    tool.flags_btn.click()
    (head,) = tool.flag_menu.actions()
    assert head.text() == "None of the 1 script the game loads from its mod folders sets a story flag"


def test_the_flags_menu_names_flags_from_the_open_project(app, tmp_path):
    from .test_worldforest import Scripted
    rows = [{"folder": "M", "kind": "field", "name": "CAVE", "field": 4011, "path": "c", "error": None,
             "writes": [{"bit": 9531, "value": 1, "entry": 0, "tag": 0}]}]
    names = {9531: "cave_sealed", 9600: "bridge_out", 8000: "not_a_story_flag"}
    tool, _p = _card(app, tmp_path, Scripted(_answer), flag_scan=lambda game: rows, flag_names=lambda: names)
    tool.flags_btn.click()
    assert [a.text() for a in tool.flag_submenus["field 4011 (CAVE)"].actions()] == ["9531 cave_sealed"]
    mine = tool.flag_submenus["In your project, not set yet"]
    assert [a.text() for a in mine.actions()] == ["9600 bridge_out"]      # 8000 is outside the card's range
    mine.actions()[0].trigger()
    assert tool.flag_spin.value() == 9600


def test_a_flags_click_leaves_no_menu_behind_under_the_card(app, tmp_path):
    """Every Flags… click reads the flags again and builds a fresh menu (a submenu per script, an action per flag)
    as the card's child -- and the card lives for the World tab's session. The menu it replaces is freed: five
    clicks, then the deferred deletes run (what the event loop does next), leave ONE menu under the card, the one
    ``flag_menu`` names, and its submenus are its own (GUI audit batch 9's K1 class: a menu per use outlived its
    use). Before, five clicks left five, fifteen QMenus in all."""
    import shiboken6
    from PySide6.QtCore import QCoreApplication, QEvent, Qt
    from PySide6.QtWidgets import QMenu
    from .test_worldforest import Scripted
    rows = [{"folder": "M", "kind": "field", "name": "CAVE", "field": 4011, "path": "c", "error": None,
             "writes": [{"bit": 9531, "value": 1, "entry": 0, "tag": 0}]},
            {"folder": "M", "kind": "world", "name": "WORLD11", "field": None, "path": "w", "error": None,
             "writes": [{"bit": 9540, "value": None, "entry": 0, "tag": 0}]}]
    tool, _p = _card(app, tmp_path, Scripted(_answer), flag_scan=lambda game: rows)
    built = []
    for _ in range(5):
        tool.flags_btn.click()
        built.append(tool.flag_menu)
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()
    direct = tool.findChildren(QMenu, options=Qt.FindChildOption.FindDirectChildrenOnly)
    assert direct == [tool.flag_menu], f"{len(direct)} menus are left under the card after five clicks"
    assert [shiboken6.isValid(m) for m in built] == [False] * 4 + [True], "an earlier click's menu is still alive"
    assert len(tool.findChildren(QMenu)) == 1 + len(tool.flag_submenus) == 3, "a stale submenu is still alive"
    tool.flag_submenus["field 4011 (CAVE)"].actions()[0].trigger()          # the menu left still answers
    assert tool.flag_spin.value() == 9531


def test_the_shell_hands_the_open_projects_flag_names_to_the_story_card(monkeypatch):
    pytest.importorskip("PySide6", reason="GUI extra not installed")
    from types import SimpleNamespace
    from ff9mapkit.workspace.shell import Workspace
    ctx = SimpleNamespace(flags=[{"name": "cave_sealed", "index": 9531}, {"name": "dup", "index": 9531},
                                 {"name": "no_index"}, {"name": "flag_b", "index": True}])
    fake = SimpleNamespace(_flag_pick_context=lambda: ctx)
    assert Workspace._story_flag_names(fake) == {9531: "cave_sealed"}


def test_the_workspace_spends_its_flag_names_on_the_story_card(monkeypatch, app):
    """THE CALL SITE (rung C30): the shell builds the World tab with its own flag-name context as the story seam."""
    from ff9mapkit import config as cfg
    from ff9mapkit.workspace import shell as S
    monkeypatch.setattr(cfg, "find_game_path",
                        lambda *_a, **_k: (_ for _ in ()).throw(cfg.ConfigError("pinned: no game")))
    win = S.Workspace(S.pick_palette("dark"))
    try:
        fn = win.world_doc._story_seams["flag_names"]
        assert fn.__func__ is S.Workspace._story_flag_names and fn.__self__ is win and fn() == {}
    finally:
        monkeypatch.setattr(win.world_doc, "shutdown", lambda: None)
        win.close()
        win.deleteLater()
