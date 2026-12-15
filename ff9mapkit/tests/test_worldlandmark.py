"""The World tab's landmark card (``workspace/worldlandmark.py`` over ``world/landmarkedit.py``): the commands it
builds, the ghost, the plan it shows, a Place that writes the folder itself only after a yes, and Remove as its
undo -- with no draft anywhere."""
from __future__ import annotations

import os

import numpy as np
import pytest

from ff9mapkit import cli
from ff9mapkit.world import landmark as LM
from ff9mapkit.world import landmarkedit as LE

from .test_world_forestedit import _game, _mod
from .test_worldcoast import REAL_GAME, _pin  # noqa: F401  (the autouse install guard; the install resolved first)

AT = (400.0, -464.0)
PLACED = {"cell": (12, 14), "event": 1, "at": (400, -464), "block": (6, 7), "worlds": ["world09"], "enters": 6500,
          "case": 61, "route": "direct", "name": "Waystation"}


# ---------------------------------------------------------------- the commands and the ghost
def test_the_commands_are_world_landmark_s_own():
    argv = LE.command("FF9CustomMap-world", (400.04, -464.0), 6500, name="  The  Waystation ", building="t.obj",
                      report="r.json")
    assert argv == ["world-landmark", "--mod-folder", "FF9CustomMap-world", "--at", "400,-464", "--enters", "6500",
                    "--name", "The Waystation", "--building", "t.obj", "--dry-run", "--report-json", "r.json"]
    a = cli.build_parser().parse_args(argv)
    assert (a.at, a.enters, a.name, a.building, a.dry_run, a.remove) == ([400.0, -464.0], 6500, "The Waystation",
                                                                        "t.obj", True, False)
    assert LE.command("W", AT, 300, name="   ", dry_run=False) == ["world-landmark", "--mod-folder", "W", "--at",
                                                                  "400,-464", "--enters", "300"]
    rm = LE.remove_command("W", AT, keep_building=True, report="r.json")
    assert rm == ["world-landmark", "--mod-folder", "W", "--remove", "--at", "400,-464", "--keep-building",
                  "--report-json", "r.json"]
    a = cli.build_parser().parse_args(rm)
    assert a.remove and a.keep_building and a.at == [400.0, -464.0] and a.enters is None


def test_the_folder_is_named_when_it_is_the_install_s(tmp_path):
    game = _game(tmp_path)
    assert LE.folder_arg(game / "FF9CustomMap-world", game) == "FF9CustomMap-world"
    assert LE.folder_arg(tmp_path / "elsewhere" / "Lab", game) == str(tmp_path / "elsewhere" / "Lab")


def test_the_ghost_is_the_cell_and_its_trigger_disc():
    tris, rim = LE.ghost(AT, 5.0)
    assert np.allclose(tris[..., 1], 5.0) and np.allclose(rim[:, 1], 5.0)
    assert rim[:, 0].min() == 384.0 and rim[:, 0].max() == 416.0 and rim[:, 2].min() == -480.0 \
        and rim[:, 2].max() == -448.0                    # the 32u cell (12, 14)
    assert abs(np.hypot(tris[..., 0] - 400.0, tris[..., 2] + 464.0).max() - 14.0) < 1e-9   # the full cluster
    tris, _rim = LE.ghost((386.0, -450.0), 0.0)          # near the corner: the cluster pulled inside the cell
    (tx, tz), r, _m = LM.trigger_for((386.0, -450.0))
    assert abs(np.hypot(tris[..., 0] - tx, tris[..., 2] - tz).max() - r) < 1e-9
    assert tris[..., 0].min() >= 384.0 - 1e-9 and tris[..., 2].max() <= -448.0 + 1e-9
    assert LE.here([PLACED], (401.0, -470.0)) is PLACED and LE.here([PLACED], (440.0, -470.0)) is None


# ---------------------------------------------------------------- the card
@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6", reason="GUI extra not installed")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class _Card:
    def __init__(self, app, tmp_path, answer, *, placed=(), yes=True):
        from ff9mapkit.editor.theme import pick_palette
        from ff9mapkit.workspace.worldlandmark import LandmarkTool
        from ff9mapkit.workspace.worldview3d import WorldView3DPanel
        from ff9mapkit.world.forestedit import SoupIndex
        from .test_worldforest import Scripted
        self.game = _game(tmp_path)
        self.src = _mod(self.game, "FF9CustomMap-world", ((0, 0),))
        self.placed, self.reads, self.asked, self.changed = list(placed), 0, [], []
        self.run = Scripted(answer)
        self.panel = WorldView3DPanel(pick_palette("dark"))
        empty = SoupIndex({"pos": np.zeros((0, 3)), "tris": np.zeros((0, 3), dtype=np.int64), "meta": [], "coast": [],
                           "blocks": []})

        def facts(_key):
            self.reads += 1
            return {"fields": {6500: "FF9CustomMap", 4010: "FF9CustomMap"}, "placed": list(self.placed)}

        def ask(title, text):
            self.asked.append((title, text))
            return yes
        self.tool = LandmarkTool(pick_palette("dark"), self.panel, game_fn=lambda: self.game,
                                 source_fn=lambda: self.src, runner=self.run, drafts_root=tmp_path / "drafts",
                                 sync=True, soup_fn=lambda folder: empty, outline_fn=facts, ask=ask,
                                 on_changed=self.changed.append)
        self.tool.open_tool()


def _plan(kind, argv):
    if "--remove" in argv:
        return {"ok": True, "dry_run": False, "removed": PLACED, "tiles": 40, "refused": None,
                "words": ["the landmark in cell (12, 14)", "its trigger out of 63 dispatcher files",
                          "the event bits off 40 trigger tiles on block (6, 7)"]}
    return {"ok": True, "dry_run": kind == "check", "at": [400.0, -464.0], "center": [400.0, -464.0],
            "cell": [12, 14], "block": [6, 7], "blocks": [[6, 7]], "enters": 6500, "route": "direct", "case": 61,
            "name": "Waystation", "tiles": 40, "refused": None, "written": [],
            "words": ["at world (400, -464): cell (12, 14), block (6, 7)",
                      'enters custom field 6500 under the nameplate "Waystation": case 61, the lowest free one',
                      "trigger tiles within 14u of (400, -464)"],
            "warnings": ["POOR SPOT: the entrance cell is 39% BLOCKED terrain"]}


def test_the_card_plans_a_landmark_and_places_it_only_after_a_yes(app, tmp_path):
    c = _Card(app, tmp_path, _plan)
    tool = c.tool
    assert [tool.enters_box.itemText(k) for k in range(tool.enters_box.count())] == ["4010  (FF9CustomMap)",
                                                                                      "6500  (FF9CustomMap)"]
    assert tool.accept_btn.text() == "Place it" and tool.remove_btn.isHidden()
    assert tool.promote_btn.isHidden() and tool.discard_btn.isHidden()   # no draft: none of its buttons
    assert "Written into FF9CustomMap-world itself, not a draft" in tool.draft_lbl.text()
    tool.place(*AT, 5.0)
    assert "say which field it enters" in tool.verdict_lbl.text() and not c.run.argvs   # nothing to check yet
    tool.enters_box.setCurrentIndex(1)
    assert tool.enters() == 6500
    tool.name_edit.setText("Waystation")
    ghost, rim = LE.ghost(AT, 5.0)
    assert np.allclose(c.panel._overlays[0][0], ghost.reshape(-1, 3))
    assert np.allclose(c.panel._ghost["poly"], rim[:, [0, 2]])
    tool._timer.stop()
    tool._check()
    (argv,) = c.run.argvs
    assert argv[5:] == LE.command("FF9CustomMap-world", AT, 6500, name="Waystation", dry_run=True, report=argv[-1])
    text = tool.verdict_lbl.text()
    assert text.startswith('Ready: "Waystation" enters field 6500 on nameplate case 61, 40 trigger tiles; Confirm')
    assert "Note: POOR SPOT" in text
    assert 'under the nameplate "Waystation": case 61, the lowest free one' in tool.verdict_lbl.toolTip()
    tool.accept_btn.click()
    (title, said), = c.asked
    assert title == "Place the landmark?" and "not a draft" in said and "Remove it takes it back out" in said
    assert len(c.run.argvs) == 2 and "--dry-run" not in c.run.argvs[1]
    assert c.run.argvs[1][5:-2] == LE.command("FF9CustomMap-world", AT, 6500, name="Waystation", dry_run=False)
    assert 'Placed "Waystation" in FF9CustomMap-world: 40 trigger tiles. Relaunch the game' in tool.verdict_lbl.text()
    assert tool.draft() is None                          # no draft was made
    assert c.reads == 2 and c.changed == [None]          # the folder's landmarks read again; the view told
    assert tool.center is None and c.panel._ghost is None


def test_a_no_places_nothing_and_a_draft_with_edits_blocks_the_place(app, tmp_path):
    c = _Card(app, tmp_path, _plan, yes=False)
    tool = c.tool
    tool.enters_box.setEditText("6500")
    tool.place(*AT, 5.0)
    tool._timer.stop()
    tool._check()
    tool.accept_btn.click()
    assert len(c.asked) == 1 and len(c.run.argvs) == 1   # asked, answered no: only the check ever ran
    tool._blocked_by_draft = lambda: True
    tool.accept_btn.click()
    assert len(c.asked) == 1 and "Promote or discard the draft of FF9CustomMap-world first" in tool.verdict_lbl.text()


def test_a_cell_that_holds_a_landmark_offers_to_remove_it(app, tmp_path):
    c = _Card(app, tmp_path, _plan, placed=[PLACED])
    tool = c.tool
    tool.enters_box.setEditText("4010")
    tool.place(402.0, -470.0, 5.0)                       # anywhere in cell (12, 14)
    assert 'this cell already holds "Waystation" into field 6500' in tool.verdict_lbl.text()
    assert not tool.remove_btn.isHidden() and not tool.accept_btn.isEnabled()
    tool._timer.stop()
    tool._check()
    assert not c.run.argvs                               # nothing to plan: the cell is taken
    c.placed.clear()                                     # (what the folder holds once the remove has run)
    tool.remove_btn.click()
    (title, said), = c.asked
    assert title == "Remove the landmark?" and '"Waystation"' in said
    (argv,) = c.run.argvs
    assert argv[5:-2] == LE.remove_command("FF9CustomMap-world", (402.0, -470.0))
    text = tool.verdict_lbl.text()
    assert text.startswith("Removed from FF9CustomMap-world: its trigger out of 63 dispatcher files")
    assert c.changed == [None] and c.reads == 2
    tool.place(402.0, -470.0, 5.0)                       # the cell is free again
    assert tool.remove_btn.isHidden() and "already holds" not in tool.verdict_lbl.text()


def test_a_refusal_is_said_and_nothing_is_placed(app, tmp_path):
    def refuse(kind, argv):
        return {"ok": False, "dry_run": kind == "check", "refused": {
            "gate": "landmark", "detail": "", "where": [],
            "message": "field 31999 is not registered in any folder the game loads: a warp to it is a black screen"}}
    c = _Card(app, tmp_path, refuse)
    tool = c.tool
    tool.enters_box.setEditText("31999")
    tool.place(*AT, 5.0)
    tool._timer.stop()
    tool._check()
    assert "Refused by the landmark's laws: field 31999 is not registered" in tool.verdict_lbl.text()
    assert not tool.accept_btn.isEnabled()


def test_a_building_rides_the_command(app, tmp_path):
    c = _Card(app, tmp_path, _plan)
    tool = c.tool
    obj = tmp_path / "tower.obj"
    obj.write_text("v 0 0 0\n", encoding="utf-8")
    tool._pick_file = lambda: str(obj)
    tool.building_btn.click()
    assert tool.building_lbl.text() == "tower.obj" and not tool.no_building_btn.isHidden()
    tool.enters_box.setEditText("6500")
    tool.place(*AT, 5.0)
    assert tool._cmd("W", dry_run=False)[-2:] == ["--building", str(obj)]
    tool.no_building_btn.click()
    assert "--building" not in tool._cmd("W", dry_run=False) and tool.no_building_btn.isHidden()


def test_the_dot_picker_rides_the_command_once_the_place_has_a_name(app, tmp_path):
    """Rung C39: a named place's dot on the world map. The picker waits for a name (the dot is labelled with it);
    the default, after a visit, is the verb's own and is not said; the other two ride the command; the plan says
    when the dot shows."""
    def plan_with_dot(kind, argv):
        v = _plan(kind, argv)
        v["dot"] = {"id": 60, "show": "always" if "always" in argv else "visited", "line": "Location 60 ..."}
        return v
    c = _Card(app, tmp_path, plan_with_dot)
    tool = c.tool
    assert [tool.dot_box.itemData(k) for k in range(tool.dot_box.count())] == ["visited", "always", "off"]
    assert not tool.dot_box.isEnabled() and "Give the place a name first" in tool.dot_box.toolTip()
    tool.enters_box.setEditText("6500")
    tool.place(*AT, 5.0)
    assert "--map-dot" not in tool._cmd("W", dry_run=False)
    tool.name_edit.setText("Waystation")
    assert tool.dot_box.isEnabled() and "Give the place a name first" not in tool.dot_box.toolTip()
    assert "--map-dot" not in tool._cmd("W", dry_run=False)             # after a visit: the verb's default
    tool.dot_box.setCurrentIndex(1)
    assert tool._cmd("W", dry_run=False)[-2:] == ["--map-dot", "always"]
    a = cli.build_parser().parse_args(tool._cmd("W", dry_run=False))
    assert a.map_dot == "always"
    tool._timer.stop()
    tool._check()
    assert "Its dot on the world map shows from the start." in tool.verdict_lbl.text()
    tool.dot_box.setCurrentIndex(2)
    assert tool._cmd("W", dry_run=False)[-2:] == ["--map-dot", "off"]
    tool.name_edit.setText("")                                           # no name: no dot to choose
    assert "--map-dot" not in tool._cmd("W", dry_run=False) and not tool.dot_box.isEnabled()


def test_the_menu_opens_the_landmark_card(app):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worlddoc import WorldDoc
    doc = WorldDoc(pick_palette("dark"))
    act = doc.tool_actions["landmark"]
    assert act.text() == "Add a landmark" and "not a draft" in act.toolTip() and hasattr(doc, "open_landmark")
    assert "landmark" not in doc.EDIT_CARDS              # not a recipe step: it is not in the draft
