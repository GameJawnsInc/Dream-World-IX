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
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _card(app, tmp_path, run, on_reload=None):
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
                     drafts_root=tmp_path / "drafts", sync=True, soup_fn=lambda folder: empty, on_reload=on_reload)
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
