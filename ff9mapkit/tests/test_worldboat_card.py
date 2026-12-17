"""The World tab's boat card (``workspace/worldboat.py`` over ``world/boatedit.py``, rung C44): the commands it builds,
the ghost (the boat's spot and the square it boards from), a Place that writes the folder itself only after a yes, the
folder's boat said back and moved, and Remove the boat as its undo -- with no draft anywhere."""
from __future__ import annotations

import os

import numpy as np
import pytest

from ff9mapkit import cli
from ff9mapkit.world import boat as B
from ff9mapkit.world import boatedit as FE

from .test_world_forestedit import _game, _mod
from .test_worldcoast import _pin  # noqa: F401  (the autouse install guard)

AT = (480.0, -1133.0)
STATES = [9000, 9005, 9007, 9008, 9009, 9010, 9011]
RULED_OUT = [{"state": 9001, "why": "a cutscene state (no free roaming)"},
             {"state": 9003, "why": "the game's own boat is here (the engine drives one ship, index 8)"}]
HELD = {"slot": 12, "anchor": 11, "at": [300.0, -900.0], "case": 62, "stamp": 41, "when": 10500,
        "states": STATES, "name": "Kestrel"}


# ---------------------------------------------------------------- the commands and the edit module
def test_the_commands_are_world_boat_own():
    argv = FE.command("FF9CustomMap-world", (480.04, -1133.0), name="  Old   Kestrel ", report="r.json")
    assert argv == ["world-boat", "--mod-folder", "FF9CustomMap-world", "--at", "480,-1133", "--name", "Old Kestrel",
                    "--dry-run", "--report-json", "r.json"]
    a = cli.build_parser().parse_args(argv)
    assert (a.at, a.name, a.when, a.dry_run, a.remove) == ([480.0, -1133.0], "Old Kestrel", None, True, False)
    gated = FE.command("W", AT, name="Kestrel", when=10500, dry_run=False)
    assert gated == ["world-boat", "--mod-folder", "W", "--at", "480,-1133", "--name", "Kestrel", "--when", "10500"]
    assert cli.build_parser().parse_args(gated).when == 10500
    hulled = FE.command("W", AT, name="Kestrel", model=6321, dry_run=False)
    assert hulled[-2:] == ["--model", "6321"] and cli.build_parser().parse_args(hulled).model == 6321
    assert FE.hull_label({"id": B.HULL}) == "Blue Narciss (the game's)"
    assert FE.hull_label({"id": 6321, "name": "GEO_SUB_W0_KST"}) == "GEO_SUB_W0_KST (6321)"
    rm = FE.remove_command("W", report="r.json")
    assert rm == ["world-boat", "--mod-folder", "W", "--remove", "--report-json", "r.json"]
    assert cli.build_parser().parse_args(rm).remove


def test_the_ghost_is_the_boat_s_spot_and_the_square_it_boards_from():
    tris, rim = FE.ghost(AT, 0.5)
    assert tris.shape == (FE.SPOKES, 3, 3) and np.allclose(tris[..., 1], 0.5 + FE.HULL_LIFT)   # above the sea plane
    assert np.allclose(rim[:, 1], 0.5)
    assert np.allclose(np.hypot(tris[:, 1, 0] - AT[0], tris[:, 1, 2] - AT[1]), FE.HULL_R)
    r = B.BOARD_REACH                                    # the boat's own reach test: within it on both axes
    assert rim[:, 0].min() == AT[0] - r and rim[:, 0].max() == AT[0] + r
    assert rim[:, 2].min() == AT[1] - r and rim[:, 2].max() == AT[1] + r
    steps = np.hypot(*(np.roll(rim, -1, axis=0) - rim)[:, [0, 2]].T)
    assert np.allclose(steps, 2 * r / 8)                 # one closed ring, no jump across the square
    assert FE.same_spot((480.04, -1133.0), (480.0, -1133.0)) and not FE.same_spot(AT, (481.0, -1133.0))
    assert not FE.same_spot(None, AT)


# ---------------------------------------------------------------- the card
@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6", reason="GUI extra not installed")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class _Card:
    def __init__(self, app, tmp_path, answer, *, boat=None, yes=True, hulls=None):
        from ff9mapkit.editor.theme import pick_palette
        from ff9mapkit.workspace.worldboat import BoatTool
        from ff9mapkit.workspace.worldview3d import WorldView3DPanel
        from .test_worldforest import Scripted
        self.game = _game(tmp_path)
        self.src = _mod(self.game, "FF9CustomMap-world", ((0, 0),))
        self.boat, self.reads, self.asked = boat, 0, []
        self.run = Scripted(answer)
        self.panel = WorldView3DPanel(pick_palette("dark"))

        def facts(_key):
            self.reads += 1
            return {"boat": self.boat} if hulls is None else {"boat": self.boat, "hulls": hulls}

        def ask(title, text):
            self.asked.append((title, text))
            return yes
        self.tool = BoatTool(pick_palette("dark"), self.panel, game_fn=lambda: self.game,
                             source_fn=lambda: self.src, runner=self.run, drafts_root=tmp_path / "drafts",
                             sync=True, outline_fn=facts, ask=ask)
        self.tool.open_tool()


def _plan(kind, argv, *, had=None, skipped=()):
    if "--remove" in argv:
        return {"ok": True, "dry_run": False, "removed": HELD, "written": ["evt_world_world00"], "deleted": [],
                "backups": []}
    at = argv[argv.index("--at") + 1].split(",")
    name = argv[argv.index("--name") + 1]
    when = int(argv[argv.index("--when") + 1]) if "--when" in argv else None
    moved = bool(had) and [float(at[0]), float(at[1])] != had["at"]
    worn = (had or {}).get("model", B.HULL)
    model = int(argv[argv.index("--model") + 1]) if "--model" in argv else worn
    return {"ok": True, "dry_run": kind == "check", "at": [float(at[0]), float(at[1])], "name": name, "case": 62,
            "stamp": 230, "when": when,
            "water": {"1": {"topograph": 53, "part": "Sea1", "floats": True, "land": 10.0, "land_at": [483.4, -1123.6]},
                      "4": {"topograph": 53, "part": "Sea1", "floats": True, "land": 10.0, "land_at": [483.4, -1123.6]}},
            "disc4": not skipped, "states": [s for s in STATES if s not in {k["state"] for k in skipped}],
            "skipped": RULED_OUT + list(skipped), "written": [] if kind == "check" else ["evt_world_world00"],
            "unchanged": [], "backups": [], "moved": moved, "had": had, "reused": bool(had), "model": model,
            "rehulled": bool(had) and model != worn}


def test_the_card_plans_a_boat_and_places_it_only_after_a_yes(app, tmp_path):
    c = _Card(app, tmp_path, _plan)
    tool = c.tool
    assert tool.accept_btn.text() == "Place it" and tool.remove_btn.isHidden()
    assert tool.promote_btn.isHidden() and tool.discard_btn.isHidden() and tool.show_btn.isHidden()
    assert "Written into FF9CustomMap-world itself, not a draft" in tool.draft_lbl.text()
    assert tool.name_edit.text() == "Boat" and tool.when_edit.text() == ""
    tool.place(*AT, 0.0)
    ghost, _rim = FE.ghost(AT, 0.0)
    assert np.allclose(c.panel._overlays[0][0], ghost.reshape(-1, 3))
    tool._timer.stop()
    tool._check()
    argv = c.run.argvs[-1]
    assert argv[5:] == FE.command("FF9CustomMap-world", AT, name="Boat", dry_run=True, report=argv[-1])
    text = tool.verdict_lbl.text()
    assert text == ("Ready: \"Boat\" floats here and puts the party ashore 10 units away; Confirm boards it in 7 "
                    "world states.")                    # the six states the game rules out are no warning
    assert "world states 9000, 9005, 9007, 9008, 9009, 9010, 9011" in tool.verdict_lbl.toolTip()
    assert "not in 9003: the game's own boat is here" in tool.verdict_lbl.toolTip()
    shore = [o for o in c.panel._overlays if np.allclose(o[0].mean(axis=0)[[0, 2]], (483.4, -1123.6), atol=0.5)]
    assert len(shore) == 1                               # the ground the party is put ashore on, marked
    n = len(c.run.argvs)
    tool.accept_btn.click()
    (title, said), = c.asked
    assert title == "Place the boat?" and "not a draft" in said and "MOVES" not in said and "relaunch" in said
    assert len(c.run.argvs) == n + 1 and "--dry-run" not in c.run.argvs[-1]
    assert c.run.argvs[-1][5:-2] == FE.command("FF9CustomMap-world", AT, name="Boat", dry_run=False)
    assert tool.verdict_lbl.text().startswith("Placed \"Boat\" in FF9CustomMap-world, in world states 9000, 9005, "
                                              "9007, 9008, 9009, 9010, 9011. Relaunch the game to see it")
    assert c.reads == 2 and tool.center is None and c.panel._ghost is None and tool.draft() is None


def test_a_no_places_nothing_and_a_bad_handle_is_never_checked(app, tmp_path):
    c = _Card(app, tmp_path, _plan, yes=False)
    tool = c.tool
    tool.place(*AT, 0.0)
    tool._timer.stop()
    tool._check()
    tool.accept_btn.click()
    assert len(c.asked) == 1 and len(c.run.argvs) == 1   # asked, answered no: only the check ran
    tool.when_edit.setText("ten")
    assert tool.handles() is None and "a story flag is a number" in tool.verdict_lbl.text()
    tool._timer.stop()
    tool._check()
    tool.when_edit.setText("")
    tool.name_edit.setText("  ")
    assert tool.handles() is None and "give it a name for its nameplate" in tool.verdict_lbl.text()
    tool._timer.stop()
    tool._check()
    assert len(c.run.argvs) == 1                         # neither was checked
    tool.name_edit.setText("Kestrel")
    tool.when_edit.setText("10500")
    tool._timer.stop()
    tool._check()
    assert c.run.argvs[-1][5:] == FE.command("FF9CustomMap-world", AT, name="Kestrel", when=10500, dry_run=True,
                                             report=c.run.argvs[-1][-1])
    assert tool.verdict_lbl.text().endswith("in 7 world states, once story flag 10500 is set.")


def test_the_folder_s_boat_is_said_back_moved_and_removed(app, tmp_path):
    c = _Card(app, tmp_path, lambda kind, argv: _plan(kind, argv, had=HELD), boat=HELD)
    tool = c.tool
    assert tool.accept_btn.text() == "Move it" and not tool.remove_btn.isHidden()
    assert (tool.name_edit.text(), tool.when_edit.text()) == ("Kestrel", "10500")   # what the folder holds
    assert tool.verdict_lbl.text().startswith("FF9CustomMap-world's boat: \"Kestrel\" at x 300, z -900, only after "
                                              "story flag 10500. Click the water to move it")
    (pin, colour, _a, _f), = c.panel._overlays          # it stands where it waits
    assert np.allclose(pin.mean(axis=0)[[0, 2]], (300.0, -900.0), atol=0.5)
    tool.name_edit.setText("Old Kestrel")               # typed since: a re-read of the folder keeps it
    tool._load_outline(tool.donor())
    assert tool.name_edit.text() == "Old Kestrel"
    tool.place(*AT, 0.0)
    tool._timer.stop()
    tool._check()
    assert "It moves the folder's boat here." in tool.verdict_lbl.text()
    tool.accept_btn.click()
    (title, said), = c.asked
    assert title == "Move the boat?" and "It MOVES the boat it holds (\"Kestrel\" at x 300, z -900" in said
    assert tool.verdict_lbl.text().startswith("Moved \"Old Kestrel\" in FF9CustomMap-world")
    c.boat = None                                        # (what the folder holds once the remove has run)
    tool._outlines = {"boat": {"boat": HELD}}
    tool.remove_btn.click()
    assert c.asked[-1][0] == "Remove the boat?" and "\"Kestrel\" at x 300, z -900" in c.asked[-1][1]
    assert c.run.argvs[-1][5:-2] == FE.remove_command("FF9CustomMap-world")
    assert tool.verdict_lbl.text().startswith("Removed the boat from FF9CustomMap-world: every world script it was "
                                              "in is put back. Relaunch the game to apply.")
    assert tool.remove_btn.isHidden() and tool.accept_btn.text() == "Place it"


def test_losing_disc_4_warns_and_a_refusal_is_said(app, tmp_path):
    lost = {"state": 9008, "why": "disc 4's ground there is not a boat's water by a shore"}
    c = _Card(app, tmp_path, lambda kind, argv: _plan(kind, argv, skipped=[lost]))
    tool = c.tool
    tool.place(*AT, 0.0)
    tool._timer.stop()
    tool._check()
    assert tool.verdict_lbl.text().endswith("in 6 world states. Not on disc 4 (world state 9008): disc 4's ground "
                                            "there is not a boat's water by a shore.")
    assert tool.verdict_lbl.property("state") == "warn" and tool.accept_btn.isEnabled()

    def refuse(kind, argv):
        return {"ok": False, "dry_run": kind == "check", "refused": {
            "gate": "boat", "detail": "", "where": [],
            "message": "no ground to stand on within 32 units of (900, -900): a boat needs a shore to land at"}}
    c2 = _Card(app, tmp_path / "b", refuse)
    t2 = c2.tool
    t2.place(900.0, -900.0, 0.0)
    t2._timer.stop()
    t2._check()
    assert t2.verdict_lbl.text().startswith("Refused by the boat's laws: no ground to stand on within 32 units")
    assert not t2.accept_btn.isEnabled()


def test_the_world_tab_offers_the_card_on_the_game_s_own_world_only():
    from ff9mapkit.workspace.worlddoc import BLANK_TOOLS, BLANK_WHY
    assert "boat" not in BLANK_TOOLS and "the game's own world states" in BLANK_WHY["boat"]


HULLS = [{"id": B.HULL, "name": "GEO_SUB_W0_008", "folder": None, "why": None},
         {"id": 6321, "name": "GEO_SUB_W0_KST", "folder": "FF9CustomMap-world", "why": None},
         {"id": 6400, "name": "GEO_SUB_W0_BIG", "folder": "FF9CustomMap-world",
          "why": "its skeleton is not the Narciss's (25 bones; the Narciss has 14)"}]


def test_the_hull_list_is_the_stack_s_and_the_boat_s_own_is_picked(app, tmp_path):
    from PySide6.QtCore import Qt
    worn = dict(HELD, model=6321)
    c = _Card(app, tmp_path, lambda kind, argv: _plan(kind, argv, had=worn), boat=worn, hulls=HULLS)
    tool = c.tool
    box = tool.hull_box
    assert [box.itemText(i) for i in range(box.count())] == ["Blue Narciss (the game's)", "GEO_SUB_W0_KST (6321)",
                                                             "GEO_SUB_W0_BIG (6400)"]
    assert tool.model() == 6321                          # the boat's own hull, said back
    assert not box.model().item(2).isEnabled()           # one it cannot wear stays listed, greyed, with the reason
    assert "skeleton is not the Narciss's" in box.itemData(2, Qt.ItemDataRole.ToolTipRole)
    assert "wearing model 6321" in tool.verdict_lbl.text()
    tool.place(*worn["at"], 0.0)                         # the same spot: a new hull is the same boat
    tool._timer.stop()
    tool._check()
    assert c.run.argvs[-1][5:] == FE.command("FF9CustomMap-world", worn["at"], name="Kestrel", when=10500,
                                             model=6321, dry_run=True, report=c.run.argvs[-1][-1])
    assert "It wears model 6321." in tool.verdict_lbl.text() and "moves" not in tool.verdict_lbl.text()
    box.setCurrentIndex(0)                               # back to the Narciss: said, since the boat wears another
    tool._timer.stop()
    tool._check()
    assert c.run.argvs[-1][c.run.argvs[-1].index("--model") + 1] == str(B.HULL)
    assert "It wears the Narciss again." in tool.verdict_lbl.text()
    tool._load_outline(tool.donor())                     # a re-read keeps what was picked since
    assert tool.model() == B.HULL
