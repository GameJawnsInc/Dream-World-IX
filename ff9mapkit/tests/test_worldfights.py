"""The World tab's fights card (``workspace/worldfights.py`` over ``world/fightsedit.py``, rung C40): the commands it
builds, the land as its ghost, the Fights list that follows the land's ground, a Set that writes the folder itself
only after a yes, and Take them out as its undo -- with no draft anywhere."""
from __future__ import annotations

import os
from collections import Counter

import numpy as np
import pytest

from ff9mapkit import cli
from ff9mapkit.world import fightsedit as FE

from .test_world_forestedit import _game, _mod
from .test_worldcoast import _pin  # noqa: F401  (the autouse install guard)

AT = (106.0, -106.0)
GRASS_CELLS = [(3, 2), (4, 2), (2, 3), (3, 3), (4, 3), (5, 3)]
STOCK = [{"zone": 0, "areas": [0, 1], "place": "Gunitas Basin / Melda Plains", "topograph": 0, "ground": "grass",
          "scenes": [360, 360, 360, 360], "pattern": 1, "friendly": 364, "index": 0},
         {"zone": 3, "areas": [8, 9], "place": "Eleanor Coast", "topograph": 0, "ground": "grass",
          "scenes": [206, 206, 206, 206], "pattern": 1, "friendly": None, "index": 30},
         {"zone": 11, "areas": [27, 28], "place": "Desert", "topograph": 17, "ground": "desert",
          "scenes": [290, 680, 218, 70], "pattern": 0, "friendly": None, "index": 90}]
SCENES = [{"scene": 67, "monsters": "Goblin, Fang", "where": "a field"},
          {"scene": 206, "monsters": "Lizard Man, Axe Beak", "where": "Eleanor Coast"}]
WHO = {360: "Python, Goblin", 364: "Mu", 206: "Lizard Man, Axe Beak", 290: "Cactuar", 680: "Goblin Mage",
       218: "Griffin", 70: "Zaghnol", 67: "Goblin, Fang"}


def _facts(sets=None, disc=1):
    return {"folder": "FF9CustomMap-world", "grounds": {c: Counter({0: 10}) for c in GRASS_CELLS}, "stock": STOCK,
            "scenes": SCENES, "sets": sets or {}, "who": WHO, "disc": disc}


HELD = {"land-3-2": {"line": "Encounter land-3-2 ...", "cells": set(GRASS_CELLS), "scenes": [206, 206, 206, 206],
                     "pattern": 1, "topographs": [0], "rate": 36, "world": "main", "clear": False}}


# ---------------------------------------------------------------- the commands and the edit module
def test_the_commands_are_world_fights_own():
    argv = FE.command("FF9CustomMap-world", (106.04, -106.0), fight="like:0", rate="often", report="r.json")
    assert argv == ["world-fights", "--mod-folder", "FF9CustomMap-world", "--at", "106,-106", "--like", "0",
                    "--rate", "often", "--dry-run", "--report-json", "r.json"]
    a = cli.build_parser().parse_args(argv)
    assert (a.at, a.like, a.scenes, a.rate, a.dry_run, a.remove) == ([106.0, -106.0], "0", None, "often", True, False)
    own = FE.command("W", AT, fight="scene:67", dry_run=False, disc=9)
    assert own == ["world-fights", "--mod-folder", "W", "--at", "106,-106", "--scenes", "67", "--disc", "9"]
    assert cli.build_parser().parse_args(own).disc == 9
    rm = FE.remove_command("W", AT, report="r.json")
    assert rm == ["world-fights", "--mod-folder", "W", "--remove", "--at", "106,-106", "--report-json", "r.json"]
    with pytest.raises(ValueError):
        FE.command("W", AT, fight="nonsense")


def test_the_fights_list_follows_the_land_s_ground_and_says_back_what_it_holds():
    land, why = FE.land_at(_facts(), AT)
    assert why is None and land["cells"] == sorted(GRASS_CELLS, key=lambda c: (c[1], c[0]))
    opts = FE.options(_facts(), land)
    assert opts == [("Like Gunitas Basin / Melda Plains: Python, Goblin", "like:0"),
                    ("Like Eleanor Coast: Lizard Man, Axe Beak", "like:8"),
                    ("Only Goblin, Fang (a field, scene 67)", "scene:67"),
                    ("Only Lizard Man, Axe Beak (Eleanor Coast, scene 206)", "scene:206")]   # no desert row
    assert FE.land_at(_facts(), (700.0, -700.0))[0] is None
    name, held = FE.here(_facts(HELD), (130.0, -70.0))
    assert name == "land-3-2" and FE.value_for(_facts(HELD), land, held) == "like:8"
    assert FE.here(_facts(HELD, disc=9), AT) is None    # a main-world set is not the blank world's
    assert FE.value_for(_facts(), land, dict(HELD["land-3-2"], scenes=[67] * 4)) == "scene:67"
    assert FE.value_for(_facts(), land, dict(HELD["land-3-2"], scenes=[67, 68])) is None


def test_the_ghost_is_the_land_s_cells_and_one_ring_round_them():
    tris, rim = FE.ghost(GRASS_CELLS, 3.0)
    assert tris.shape == (12, 3, 3) and np.allclose(tris[..., 1], 3.0)
    assert rim.shape == (12 * 4, 3)                      # the 12 outside edges, 4 points each, one closed ring
    steps = np.hypot(*(np.roll(rim, -1, axis=0) - rim)[:, [0, 2]].T)
    assert np.allclose(steps, 8.0)                       # consecutive points: no jump across the land
    assert rim[:, 0].min() == 64.0 and rim[:, 0].max() == 192.0 and rim[:, 2].max() == -64.0 \
        and rim[:, 2].min() == -128.0


# ---------------------------------------------------------------- the card
@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6", reason="GUI extra not installed")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class _Card:
    def __init__(self, app, tmp_path, answer, *, sets=None, yes=True):
        from ff9mapkit.editor.theme import pick_palette
        from ff9mapkit.workspace.worldfights import FightsTool
        from ff9mapkit.workspace.worldview3d import WorldView3DPanel
        from ff9mapkit.world.forestedit import SoupIndex
        from .test_worldforest import Scripted
        self.game = _game(tmp_path)
        self.src = _mod(self.game, "FF9CustomMap-world", ((0, 0),))
        self.sets, self.reads, self.asked = dict(sets or {}), 0, []
        self.run = Scripted(answer)
        self.panel = WorldView3DPanel(pick_palette("dark"))
        empty = SoupIndex({"pos": np.zeros((0, 3)), "tris": np.zeros((0, 3), dtype=np.int64), "meta": [], "coast": [],
                           "blocks": []})

        def facts(_key):
            self.reads += 1
            return _facts(dict(self.sets))

        def ask(title, text):
            self.asked.append((title, text))
            return yes
        self.tool = FightsTool(pick_palette("dark"), self.panel, game_fn=lambda: self.game,
                               source_fn=lambda: self.src, runner=self.run, drafts_root=tmp_path / "drafts",
                               sync=True, soup_fn=lambda folder: empty, outline_fn=facts, ask=ask)
        self.tool.open_tool()


def _plan(kind, argv):
    if "--remove" in argv:
        return {"ok": True, "dry_run": False, "removed": {"removed": ["Encounter land-3-2 ..."], "done": "written"}}
    return {"ok": True, "dry_run": kind == "check",
            "plan": {"name": "land-3-2", "scenes": [360] * 4, "pattern": 1, "rate": 36, "friendly": 364,
                     "line": "Encounter land-3-2 [Cells=...]",
                     "words": ["the land at world (106, -106): 6 cells of grass",
                               "fights like the grass of Gunitas Basin / Melda Plains (area 0, zone 0, topograph 0): "
                               "Python, Goblin",
                               "the region's Friendly Monster (Mu) is left out: it belongs to its sidequest",
                               "how often: half again as often as usual"]},
            "land": {"cells": [list(c) for c in GRASS_CELLS], "topographs": [0], "ground": 0},
            "written": {"done": "written" if kind != "check" else "written"}}


def test_the_card_plans_fights_and_sets_them_only_after_a_yes(app, tmp_path):
    c = _Card(app, tmp_path, _plan)
    tool = c.tool
    assert tool.accept_btn.text() == "Set the fights" and tool.remove_btn.isHidden()
    assert tool.promote_btn.isHidden() and tool.discard_btn.isHidden()   # no draft: none of its buttons
    assert "Written into FF9CustomMap-world itself, not a draft" in tool.draft_lbl.text()
    tool.place(*AT, 3.0)
    assert [tool.fight_box.itemData(k) for k in range(tool.fight_box.count())] == ["like:0", "like:8", "scene:67",
                                                                                   "scene:206"]
    ghost, rim = FE.ghost(GRASS_CELLS, 3.0)
    assert np.allclose(c.panel._overlays[0][0], ghost.reshape(-1, 3))
    tool.rate_box.setCurrentIndex(tool.rate_box.findData("often"))
    tool._timer.stop()
    tool._check()
    argv = c.run.argvs[-1]
    assert argv[5:] == FE.command("FF9CustomMap-world", AT, fight="like:0", rate="often", dry_run=True,
                                  report=argv[-1])
    text = tool.verdict_lbl.text()
    assert text.startswith("Ready: 6 cells get fights like the grass of Gunitas Basin / Melda Plains: Python, Goblin")
    assert "zone 0" not in text and "zone 0" in tool.verdict_lbl.toolTip()   # the detail is the tooltip's
    assert "(the region's Friendly Monster left to its sidequest); half again as often as usual." in text
    assert "how often: half again as often as usual" in tool.verdict_lbl.toolTip()
    n = len(c.run.argvs)
    tool.accept_btn.click()
    (title, said), = c.asked
    assert title == "Set the fights?" and "not a draft" in said and "Encounters.txt" in said
    assert len(c.run.argvs) == n + 1 and "--dry-run" not in c.run.argvs[-1]
    assert c.run.argvs[-1][5:-2] == FE.command("FF9CustomMap-world", AT, fight="like:0", rate="often",
                                               dry_run=False)
    assert tool.verdict_lbl.text().startswith("Set the fights on 6 cells in FF9CustomMap-world. In the game, enter "
                                              "the world map again to pick it up: no relaunch.")
    assert tool.draft() is None and c.reads == 2 and tool.center is None and c.panel._ghost is None


def test_a_no_sets_nothing_and_off_the_land_nothing_is_checked(app, tmp_path):
    c = _Card(app, tmp_path, _plan, yes=False)
    tool = c.tool
    tool.place(*AT, 3.0)
    tool._timer.stop()
    tool._check()
    tool.accept_btn.click()
    assert len(c.asked) == 1 and len(c.run.argvs) == 1   # asked, answered no: only the check ran
    tool.place(700.0, -700.0, 0.0)
    assert "Not here: no land of FF9CustomMap-world's at world (700, -700)" in tool.verdict_lbl.text()
    assert tool.fight_box.count() == 0 and not tool.fight_box.isEnabled() and tool.handles() is None
    tool._timer.stop()
    tool._check()
    assert len(c.run.argvs) == 1


def test_land_with_fights_says_them_back_and_offers_to_take_them_out(app, tmp_path):
    c = _Card(app, tmp_path, _plan, sets=HELD)
    tool = c.tool
    tool.place(130.0, -70.0, 3.0)                        # anywhere on the land
    assert not tool.remove_btn.isHidden()
    assert tool.fight_box.currentData() == "like:8" and tool.rate_box.currentData() == "often"   # what it has
    tool._timer.stop()
    tool._check()
    assert "It replaces the fights this land has (set 'land-3-2')." in tool.verdict_lbl.text()
    c.sets.clear()                                       # (what the folder holds once the remove has run)
    tool.remove_btn.click()
    (title, said), = c.asked
    assert title == "Take the fights out?" and "set 'land-3-2'" in said
    argv = c.run.argvs[-1]
    assert argv[5:-2] == FE.remove_command("FF9CustomMap-world", (130.0, -70.0))
    assert tool.verdict_lbl.text().startswith("Took the fights out of FF9CustomMap-world: the land is the safe road")
    tool.place(130.0, -70.0, 3.0)
    assert tool.remove_btn.isHidden()


def test_a_refusal_is_said_and_nothing_is_set(app, tmp_path):
    def refuse(kind, argv):
        return {"ok": False, "dry_run": kind == "check", "refused": {
            "gate": "fights", "detail": "", "where": [],
            "message": "set 'other' already holds 6 of this land's cells: take it out first"}}
    c = _Card(app, tmp_path, refuse)
    tool = c.tool
    tool.place(*AT, 3.0)
    tool._timer.stop()
    tool._check()
    assert "Refused by the fights' laws: set 'other' already holds 6" in tool.verdict_lbl.text()
    assert not tool.accept_btn.isEnabled()


def test_the_world_tab_offers_the_card_on_both_worlds():
    from ff9mapkit.workspace.worlddoc import BLANK_TOOLS
    assert "fights" in BLANK_TOOLS
