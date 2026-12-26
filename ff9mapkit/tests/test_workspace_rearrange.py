"""Rename, move, take out and put back the rooms of a campaign and the stories of a hub, in the app: the right-click menu, its
keys, the buttons of a story's page, and what stays open around it.

What each change does to the files is in test_rearrange.py and test_rearrange_stories.py. Here: that every way to it leads
there, what its author is asked and told, and that the window shows the campaign as it is afterwards."""
from __future__ import annotations

import json
import os
import tomllib

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6", reason="GUI extra not installed")

from PySide6.QtCore import QPoint, Qt                                                  # noqa: E402
from PySide6.QtGui import QContextMenuEvent                                            # noqa: E402
from PySide6.QtTest import QTest                                                       # noqa: E402
from PySide6.QtWidgets import QAbstractButton                                          # noqa: E402

from .test_rearrange import _files, _names, aerie                                      # noqa: E402, F401
from .test_startcard import _aerie, _village                                           # noqa: E402
from .test_workspace_dialogs_b7 import (_box, _no_modal_past_the_seam, _no_real_install, _ok, _pump, _refused,  # noqa: E402, F401
                                        app, win)
from .test_workspace_storystart import HUB, ROW, STORY, _change, _drive, _hub, _link, _press, _problems, _read, _row  # noqa: E402

#: the imported fixture spends it too, but the census of test_seam_watchdog_b9.py follows no import
pytestmark = pytest.mark.usefixtures("seam_watchdog")

DRAWING = {"entry": "HG_LIFT", "id_base": 6000, "doors": [],
           "rooms": [{"name": n, "id": 6000 + i, "poly": [[0, 0], [900, 0], [900, 900], [0, 900]]}
                     for i, n in enumerate(("HG_LIFT", "HG_YARD", "HG_HALL"))]}


def _offers(win, item) -> list:
    return [text.split("\t")[0] for text, _go in win._context_actions(item)]


def _pick(win, item, label):
    next(go for text, go in win._context_actions(item) if text.split("\t")[0] == label)()
    _pump()


def _tree(win) -> list:
    """The campaign's rooms as the tree lists them."""
    root = win._root_items[-1]
    return [root.child(i).text(0) for i in range(root.childCount())]


def _here(win) -> str:
    return win._payload(win.tree.currentItem())[1]


def _name(new):
    """The steps that type a name and press OK."""
    def steps(dlg):
        steps.title, steps.was = dlg.windowTitle(), _box(dlg, "Name").text()
        _box(dlg, "Name").setText(new)
        _ok(dlg).click()
    return steps


@pytest.fixture
def rooms(win, aerie):                                                                 # noqa: F811
    assert win.open_campaign(aerie)
    return win._member_items


# ---------------------------------------------------------------- a room
def test_a_room_offers_what_can_be_done_with_it(win, rooms):
    assert _offers(win, rooms["HG_LIFT"]) == ["Rename…", "Move down", "Remove from the campaign…"]
    assert _offers(win, rooms["HG_YARD"]) == ["Rename…", "Move up", "Move down", "Make this the first room", "Remove from the campaign…"]
    assert _offers(win, rooms["HG_HALL"]) == ["Rename…", "Move up", "Make this the first room", "Remove from the campaign…"]


def test_a_room_of_no_campaign_offers_none_of_it(win, aerie):                           # noqa: F811
    assert win.open_field(aerie.parent / "HG_YARD" / "HG_YARD.field.toml")
    assert win._context_actions(win._member_items["HG_YARD"]) == []


def test_a_room_gets_another_name(win, rooms, aerie):                                  # noqa: F811
    (aerie.parent / "notes.md").write_text("The drill is in HG_YARD.\n", encoding="utf-8")
    win.tabs.setCurrentWidget(win.editor_page)
    steps = _name("HG_COURT")
    _drive(win, steps)
    _pick(win, rooms["HG_YARD"], "Rename…")
    assert (steps.title, steps.was) == ("Rename HG_YARD", "HG_YARD")
    assert _names(aerie) == ["HG_LIFT", "HG_COURT", "HG_HALL"] == [t.split(" ")[0] for t in _tree(win)]
    assert (aerie.parent / "HG_COURT" / "HG_COURT.field.toml").is_file() and not (aerie.parent / "HG_YARD").exists()
    # the window stands where it stood, with the room under its new name
    assert _here(win) == "HG_COURT" and win.tabs.currentWidget() is win.editor_page
    assert win.statusBar().currentMessage() == "HG_YARD is called HG_COURT now"
    assert win._save_ctx["member"] == "HG_COURT" and win.member_paths["HG_COURT"].is_file()
    assert _problems(win) == ("2 files still say HG_YARD. Comments, spoken lines, notes and scripts are yours to change: "
                              "HG_COURT/HG_COURT.field.toml, notes.md")


@pytest.mark.parametrize("new, says", [
    ("", "Name is empty"), ("THE YARD", "a space in its name"), ("a/b", "Windows does not allow /"),
    ("hg_hall", "The campaign has a room called HG_HALL already."),
])
def test_a_name_that_cannot_be_keeps_the_dialog_open(win, rooms, aerie, new, says):    # noqa: F811
    was = _files(aerie.parent)

    def steps(dlg):
        _box(dlg, "Name").setText(new)
        _refused(dlg, "Name", says)
        dlg.reject()
    _drive(win, steps)
    _pick(win, rooms["HG_YARD"], "Rename…")
    assert _files(aerie.parent) == was and _here(win) != "HG_COURT"


@pytest.mark.parametrize("end", ["OK on the name it has", "Cancel"])
def test_a_rename_that_is_none_changes_nothing(win, rooms, aerie, end):                # noqa: F811
    was, doc = _files(aerie.parent), win._doc("HG_HALL")
    _drive(win, _name("HG_YARD") if end.startswith("OK") else lambda dlg: dlg.reject())
    _pick(win, rooms["HG_YARD"], "Rename…")
    assert _files(aerie.parent) == was and win._docs["HG_HALL"] is doc, "the campaign was not even opened again"


def test_rooms_move_in_the_list_and_what_is_typed_in_them_stays(win, rooms, aerie):    # noqa: F811
    win.tree.setCurrentItem(rooms["HG_LIFT"])
    win._doc("HG_LIFT").data["field"]["title"] = "The lift"
    win._doc("HG_HALL").data["field"]["title"] = "The hall"
    _pick(win, rooms["HG_LIFT"], "Move down")
    assert [t.split(" ")[0] for t in _tree(win)] == ["HG_YARD", "HG_LIFT", "HG_HALL"] == _names(aerie)
    assert [n["name"] for n in _read(aerie)["field"]] == ["HG_LIFT", "HG_YARD", "HG_HALL"], "the rows stay where they are"
    assert _here(win) == "HG_LIFT" and win.statusBar().currentMessage() == "Moved HG_LIFT down"
    assert win._dirty_members() == ["HG_LIFT", "HG_HALL"] and win._doc("HG_HALL").data["field"]["title"] == "The hall"
    assert win._graph.entry == "HG_LIFT" and [n.name for n in win._graph.nodes] == _names(aerie)

    _pick(win, win._member_items["HG_LIFT"], "Move up")
    assert "order" not in _read(aerie)["campaign"] and _names(aerie) == ["HG_LIFT", "HG_YARD", "HG_HALL"]


def test_another_room_becomes_the_first(win, rooms, aerie):                            # noqa: F811
    _pick(win, rooms["HG_YARD"], "Make this the first room")
    assert _read(aerie)["campaign"]["entry_field"] == "HG_YARD" == win.plan.entry_name == win._graph.entry
    assert win.statusBar().currentMessage() == "The campaign starts in HG_YARD now. It was HG_LIFT before"
    assert "Make this the first room" not in _offers(win, win._member_items["HG_YARD"])


def test_a_room_is_removed_and_put_back(win, rooms, aerie):                            # noqa: F811
    was, asked = _files(aerie.parent), []
    win._confirm = lambda title, text, **kw: asked.append(text) or False               # read it, and say no
    _pick(win, rooms["HG_YARD"], "Remove from the campaign…")
    assert asked[0].startswith("Remove HG_YARD from the campaign?\n\nHG_LIFT's door and HG_HALL's door still lead there.")
    assert _files(aerie.parent) == was

    win._confirm = lambda *a, **kw: True
    _pick(win, rooms["HG_YARD"], "Remove from the campaign…")
    root = win._root_items[-1]
    assert [t.split(" ")[0] for t in _tree(win)] == ["HG_LIFT", "HG_HALL"] and win.tree.currentItem() is root
    assert win.statusBar().currentMessage() == "Removed HG_YARD from the campaign. Right-click the campaign to put it back"
    assert "HG_YARD" not in win.member_paths and "removed: HG_YARD" in win.insp_body.text()
    assert [p.split(":")[0] for p in _problems(win).splitlines()] == ["member HG_LIFT", "member HG_HALL"]
    assert _problems(win).count("leads to HG_YARD, which was taken out of the campaign") == 2

    assert _offers(win, root)[-1] == "Put back HG_YARD"
    _link(win, "putback:HG_YARD")
    assert _files(aerie.parent) == was and _here(win) == "HG_YARD"
    assert win.statusBar().currentMessage() == "HG_YARD is back in the campaign" and _problems(win) == ""
    assert "Put back HG_YARD" not in _offers(win, win._root_items[-1])


def test_the_first_room_is_not_removed(win, rooms, aerie):                             # noqa: F811
    was = _files(aerie.parent)
    win._confirm = lambda *a, **kw: pytest.fail("nothing to ask")
    _pick(win, rooms["HG_LIFT"], "Remove from the campaign…")
    assert _problems(win) == "HG_LIFT is the campaign's first room. Make another room the first one, and then remove this one."
    assert _files(aerie.parent) == was


def test_the_keys_of_the_tree(win, rooms, aerie):                                      # noqa: F811
    win.show()
    win.activateWindow()                                                               # a key goes to the active window only
    win.tree.setCurrentItem(rooms["HG_HALL"])
    win.tree.setFocus()
    _pump()
    for _ in range(3):                                                                 # the third has nowhere to go
        QTest.keyClick(win.tree, Qt.Key.Key_Up, Qt.KeyboardModifier.AltModifier)
        _pump()
    assert _names(aerie) == ["HG_HALL", "HG_LIFT", "HG_YARD"] and _here(win) == "HG_HALL"
    QTest.keyClick(win.tree, Qt.Key.Key_Down, Qt.KeyboardModifier.AltModifier)
    assert _names(aerie) == ["HG_LIFT", "HG_HALL", "HG_YARD"]
    _drive(win, _name("HG_BARN"))
    QTest.keyClick(win.tree, Qt.Key.Key_F2)
    assert _names(aerie) == ["HG_LIFT", "HG_BARN", "HG_YARD"]
    win._confirm = lambda *a, **kw: True
    QTest.keyClick(win.tree, Qt.Key.Key_Delete)
    assert _names(aerie, "removed") == ["HG_BARN"]


def test_a_right_click_on_the_map_is_one_on_the_rooms_row(win, rooms, aerie):          # noqa: F811
    seen = []

    def choose(menu, pos):
        seen.append([a.text().split("\t")[0] for a in menu.actions()])
        return next(a for a in menu.actions() if a.text().startswith("Move up"))
    win._exec_menu = choose
    node = next(n for n in win.map._layout.nodes if n.name == "HG_HALL")
    at = win.map.mapFromScene(node.x + node.w / 2, node.y + node.h / 2)
    win.map.contextMenuEvent(QContextMenuEvent(QContextMenuEvent.Reason.Mouse, at, win.map.mapToGlobal(at)))
    assert seen == [["Rename…", "Move up", "Make this the first room", "Remove from the campaign…"]]
    assert _names(aerie) == ["HG_LIFT", "HG_HALL", "HG_YARD"] and win.tabs.currentWidget() is win.map
    win.map.contextMenuEvent(QContextMenuEvent(QContextMenuEvent.Reason.Mouse, QPoint(-5000, 0), QPoint()))    # beside the rooms
    assert len(seen) == 1


@pytest.mark.parametrize("what", ["Rename…", "Remove from the campaign…"])
def test_what_is_typed_is_asked_about_before_the_rooms_are_read_again(win, rooms, aerie, monkeypatch, what):    # noqa: F811
    was, asked = _files(aerie.parent), []
    win._doc("HG_HALL").data["field"]["title"] = "The hall"
    monkeypatch.setenv("QT_QPA_PLATFORM", "windows")                                   # offscreen asks nothing
    win._ask_unsaved_fields = lambda dirty: asked.append(dirty) or "cancel"
    win._confirm = lambda *a, **kw: pytest.fail("they said no")
    _drive(win, lambda dlg: pytest.fail("they said no"))
    _pick(win, rooms["HG_YARD"], what)
    assert asked == [["HG_HALL"]] and _files(aerie.parent) == was and win._dirty_members() == ["HG_HALL"]

    win._ask_unsaved_fields = lambda dirty: "save"
    win._confirm = lambda *a, **kw: True
    _drive(win, _name("HG_COURT"))
    _pick(win, rooms["HG_YARD"], what)
    assert "HG_YARD" not in _names(aerie) and win._doc("HG_HALL").data["field"]["title"] == "The hall" and not win._dirty_members()


@pytest.mark.parametrize("label", ["Rename…", "Move down", "Make this the first room", "Remove from the campaign…"])
def test_a_file_that_is_not_yours_is_refused_before_anything_is_asked(win, rooms, aerie, monkeypatch, label):    # noqa: F811
    from ff9mapkit.editor import model
    monkeypatch.setattr(model, "_PROTECTED_DIRS", [(aerie.parent.resolve(), "a bundled example -- copy it")], raising=False)
    monkeypatch.setattr(win, "_protected_campaign_words", lambda path=None: "This is a bundled example. Copy it first.")
    was = _files(aerie.parent)
    win._confirm = lambda *a, **kw: pytest.fail("nothing to ask")
    _drive(win, lambda dlg: pytest.fail("no dialog"))
    _pick(win, rooms["HG_YARD"], label)
    assert _problems(win) == "This is a bundled example. Copy it first." and _files(aerie.parent) == was


# ---------------------------------------------------------------- the tabs that have a file of the campaign open
def test_the_open_drawing_follows(win, aerie):                                         # noqa: F811
    drawing = aerie.parent / "floorplan.json"
    drawing.write_text(json.dumps(DRAWING), encoding="utf-8")
    assert win.open_campaign(aerie)
    plan = win.floorplan_doc
    plan.load_plan(drawing)
    _drive(win, _name("HG_COURT"))
    _pick(win, win._member_items["HG_YARD"], "Rename…")
    _pick(win, win._member_items["HG_COURT"], "Make this the first room")
    assert [r["name"] for r in plan._session["rooms"]] == ["HG_LIFT", "HG_COURT", "HG_HALL"] and plan._session["entry"] == "HG_COURT"
    assert not plan.has_unsaved()

    # the dialog that starts the story in another room says it to the drawing too
    _drive(win, _change(room="HG_HALL"))
    win.on_story_start()
    assert json.loads(drawing.read_text(encoding="utf-8"))["entry"] == "HG_HALL" == plan._session["entry"]


def test_a_drawing_that_is_not_composed_yet_is_not_written_over(win, aerie):           # noqa: F811
    drawing = aerie.parent / "floorplan.json"
    drawing.write_text(json.dumps(DRAWING), encoding="utf-8")
    assert win.open_campaign(aerie)
    win.floorplan_doc.load_plan(drawing)
    win.floorplan_doc._stamped = False                                                 # something was drawn since
    was = _files(aerie.parent)
    _pick(win, win._member_items["HG_YARD"], "Make this the first room")
    assert _problems(win) == ("The Floorplan tab has this campaign's drawing open, with changes that are not composed yet. Press "
                              "Compose there first, or open it there again.")
    _drive(win, lambda dlg: (_box(dlg, "Name").setText("HG_COURT"), _refused(dlg, "Name", "Press Compose there first"), dlg.reject()))
    _pick(win, win._member_items["HG_YARD"], "Rename…")
    assert _files(aerie.parent) == was
    _pick(win, win._member_items["HG_YARD"], "Move down")                               # the drawing has no order
    assert _names(aerie) == ["HG_LIFT", "HG_HALL", "HG_YARD"]


def test_the_trace_tab_follows_a_room_to_its_new_folder(win, rooms, aerie, monkeypatch):    # noqa: F811
    """Its next Regenerate goes to the folder it knows, and made the old one again."""
    trace, opened = win.trace_doc, []
    trace._project = {"out": str(aerie.parent / "HG_YARD"), "name": "HG_YARD", "fid": 6001}
    monkeypatch.setattr(trace, "load_project", opened.append)
    monkeypatch.setattr(trace, "has_unsaved", lambda: True)
    _drive(win, lambda dlg: (_box(dlg, "Name").setText("HG_COURT"), _refused(dlg, "Name", "The Trace tab has this room open"), dlg.reject()))
    _pick(win, rooms["HG_YARD"], "Rename…")
    assert _names(aerie) == ["HG_LIFT", "HG_YARD", "HG_HALL"] and opened == []
    monkeypatch.setattr(trace, "has_unsaved", lambda: False)
    _drive(win, _name("HG_COURT"))
    _pick(win, rooms["HG_YARD"], "Rename…")
    assert opened == [aerie.parent.resolve() / "HG_COURT" / "HG_COURT.field.toml"]


# ---------------------------------------------------------------- inside a hub
def test_a_hub_that_names_the_room_knows_its_new_name(win, aerie):                     # noqa: F811
    hub = aerie.parent.parent / "journeys.toml"
    hub.write_text(HUB + '\n[[journey]]\nid = "a"\ncampaigns = ["aerie"]\nentry = { campaign = "aerie", field = "HG_LIFT" }\n', encoding="utf-8")
    assert win.open_journey(hub)
    win._open_member_campaign("aerie")
    _drive(win, _name("HG_DOCK"))
    _pick(win, win._member_items["HG_LIFT"], "Rename…")
    assert _read(hub)["journey"][0]["entry"]["field"] == "HG_DOCK" and win.manifest.journeys[0].entry.field == "HG_DOCK"
    assert win.campaign_path == aerie and win.journey_root == hub, "the way back to the hub is still there"


# ---------------------------------------------------------------- a story
@pytest.fixture
def stories(win, tmp_path):
    """A hub with three rows: Highgale Heights and village, which are campaigns, and Dali, which is a field."""
    _aerie(tmp_path)
    _village(tmp_path)
    return _hub(win, tmp_path, STORY + '\n[[journey]]\ncampaigns = ["village"]\n' + ROW)


def _menu(win) -> list:
    return [j.name for j in win.manifest.journeys]


def test_a_story_offers_what_can_be_done_with_it(win, stories):
    ends = ["Set tuning (player stats)…", "Move up", "Remove story 'dali'"]
    assert _offers(win, _row(win, 2))[-4:] == ["Rename…"] + ends
    assert [o for o in _offers(win, _row(win, 0)) if o.startswith("Move")] == ["Move down"]
    buttons = {b.text(): b.isEnabled() for b in win.doc_host.findChildren(QAbstractButton) if b.text().startswith(("Move", "Rename"))}
    assert buttons == {"Rename…": True, "Move up": False, "Move down": True}


@pytest.mark.parametrize("opens", ["the page", "a right click"])
@pytest.mark.parametrize("k, was, file, stays", [(0, "Highgale Heights", "aerie/campaign.toml", "journeys.toml"),
                                                 (2, "Dali", "journeys.toml", "aerie/campaign.toml")])
def test_a_story_gets_another_name(win, stories, tmp_path, opens, k, was, file, stays):
    before = (tmp_path / stays).read_bytes()
    row, steps = _row(win, k), _name("Up {in} the hills")
    jid = win.manifest.journeys[k].id
    _drive(win, steps)
    {"the page": lambda: _press(win.doc_host, "Rename…"), "a right click": lambda: _pick(win, row, "Rename…")}[opens]()
    assert (steps.title, steps.was) == (f"Rename {was}", was) and _menu(win)[k] == "Up {in} the hills"
    assert "Up {in} the hills" in (tmp_path / file).read_text(encoding="utf-8") and (tmp_path / stays).read_bytes() == before
    assert win._payload(win.tree.currentItem())[2] == f"@journey:{jid}"
    assert win.statusBar().currentMessage() == f"{was} is called Up {{in}} the hills now"


def test_a_story_without_a_name_keeps_the_dialog_open(win, stories):
    was = stories.read_bytes()
    _drive(win, lambda dlg: (_box(dlg, "Name").setText(" "), _refused(dlg, "Name", "A story needs a name."), dlg.reject()))
    _pick(win, _row(win, 2), "Rename…")
    assert stories.read_bytes() == was


@pytest.mark.parametrize("opens", ["the page", "a right click"])
def test_stories_move_in_the_menu(win, stories, opens):
    row, numbers = _row(win, 2), {j.id: j.number for j in win.manifest.rows}
    {"the page": lambda: _press(win.doc_host, "Move up"), "a right click": lambda: _pick(win, row, "Move up")}[opens]()
    assert _menu(win) == ["Highgale Heights", "Dali", "village"] and win.statusBar().currentMessage() == "Moved Dali up"
    assert {j.id: j.number for j in win.manifest.rows} == numbers and "campaigns" in _read(stories)["journey"][1]
    assert win._payload(win.tree.currentItem())[2] == "@journey:dali"


@pytest.mark.parametrize("opens", ["the page", "a right click"])
def test_a_story_that_was_removed_is_put_back(win, stories, opens):
    was = stories.read_bytes()
    win._confirm = lambda *a, **kw: True
    _pick(win, _row(win, 0), "Remove story 'aerie'")
    assert _menu(win) == ["village", "Dali"]
    root = win._root_items[0]
    win.tree.setCurrentItem(root)
    _pump()
    {"the page": lambda: _press(win.doc_host, "Put back Highgale Heights"),
     "a right click": lambda: _pick(win, root, "Put back Highgale Heights")}[opens]()
    assert stories.read_bytes() == was and _menu(win) == ["Highgale Heights", "village", "Dali"]
    assert win.statusBar().currentMessage() == "Highgale Heights is back in the hub"
    assert win._payload(win.tree.currentItem())[2] == "@journey:aerie"


def test_a_file_without_a_hub_has_no_menu_to_move_a_story_in(win, tmp_path):
    p = tmp_path / "journeys.toml"
    p.write_text(ROW + ROW.replace("dali", "two"), encoding="utf-8")
    assert win.open_journey(p)
    assert not [o for o in _offers(win, _row(win, 0)) if o.startswith("Move")]
    assert tomllib.loads(p.read_text(encoding="utf-8"))["journey"][0]["id"] == "dali"


# ---------------------------------------------------------------- the numbers that a save knows them by
WRITE = "Write the save numbers down…"


def _flags(root, folder) -> list:
    return [f.get("flags") for f in _read(root / folder / "campaign.toml")["field"]]


def test_a_hub_writes_its_numbers_down(win, stories, tmp_path):
    was, asked = _files(tmp_path), []
    root = win._root_items[0]
    win._confirm = lambda title, text, **kw: asked.append((title, text)) or False      # read it, and say no
    _pick(win, root, WRITE)
    assert asked[0][0] == "Change the hub" and "by into their files (3 files)? After that they can be moved" in asked[0][1]
    assert "journeys.toml, aerie/campaign.toml and village/campaign.toml need this kit or a newer one" in asked[0][1]
    assert _files(tmp_path) == was

    win._confirm = lambda *a, **kw: True
    _pick(win, root, WRITE)
    assert [j.save for j in win.manifest.rows] == [1, 2, None] and _flags(tmp_path, "aerie") == [8712, 8776, 8840]
    assert _flags(tmp_path, "village") == [9736, 9800] and win.statusBar().currentMessage() == "The save numbers are in the files now"
    assert WRITE not in _offers(win, win._root_items[0]) and "Shared flags…" in _offers(win, win._root_items[0])


@pytest.mark.parametrize("listed", [False, True])
def test_a_campaign_writes_its_numbers_down(win, aerie, listed):                       # noqa: F811
    """With the hub that lists it: from there, or opened by itself."""
    hub = aerie.parent.parent / "journeys.toml"
    if listed:
        hub.write_text(HUB + STORY.replace("aerie", aerie.parent.name), encoding="utf-8")
        assert win.open_journey(hub)
    assert win.open_campaign(aerie, keep_journey=listed)
    win._doc("HG_HALL").data["field"]["title"] = "The hall"                            # typed, and saved on the way
    win._confirm = lambda *a, **kw: True
    win.tabs.setCurrentWidget(win.editor_page)
    _pick(win, win._root_items[-1], WRITE)
    assert [m.flags for m in win.plan.rows] == [(8712,), (8776,), (8840,)] == [(n,) for n in _flags(aerie.parent.parent, aerie.parent.name)]
    assert WRITE not in _offers(win, win._root_items[-1]) and win.tabs.currentWidget() is win.editor_page
    assert (win.manifest.rows[0].save == 1 == _read(hub)["journey"][0]["save"]) if listed else win.manifest is None


@pytest.mark.parametrize("yes", [True, False])
def test_the_game_has_other_numbers(win, stories, tmp_path, yes):
    """The hub was deployed, and its first two stories changed places since. Today's would not fit what was played."""
    from ff9mapkit import config, stamp
    game = config.find_game_path()
    (game / "Memoria.ini").write_text('[Mod]\nFolderNames = "FF9CustomMap-home"\n', encoding="utf-8")
    stamp.write(game / "FF9CustomMap-home", {"stamp_version": 1, "members": [
        {"name": n, "id": i, "flag_lo": lo, "flag_hi": lo + 63, "story": 1 if i < 6100 else 2} for n, i, lo in (
            ("LIFT", 6000, 8712), ("YARD", 6001, 8776), ("HALL", 6002, 8840), ("GATE", 6100, 9736), ("WELL", 6101, 9800))]})
    head, a, b, dali = stories.read_text(encoding="utf-8").split("[[journey]]")
    stories.write_text("[[journey]]".join([head, b, a, dali]), encoding="utf-8")
    assert win.open_journey(stories)
    asked = []
    win._confirm = lambda title, text, **kw: asked.append((title, text)) or (yes or title == "Change the hub")
    _pick(win, win._root_items[0], WRITE)
    assert [title for title, _text in asked] == ["Write the save numbers down", "Change the hub"]
    assert "have other numbers in the game than the files give today. Saves were made with those." in asked[0][1]
    assert _flags(tmp_path, "aerie")[0] == (8712 if yes else 9736) and _flags(tmp_path, "village")[0] == (9736 if yes else 8712)
    assert [j.save for j in win.manifest.rows] == ([2, 1, None] if yes else [1, 2, None])


def test_numbers_that_can_not_be_written_down_are_said(win, stories, tmp_path):
    """Two rooms that share their story flags would share them for good."""
    p = tmp_path / "village" / "campaign.toml"
    was = p.read_text(encoding="utf-8")
    p.write_text(was.replace('toml = "GATE/GATE.field.toml"', 'toml = "GATE/GATE.field.toml"\nflags = 8776', 1).replace(
        'toml = "WELL/WELL.field.toml"', 'toml = "WELL/WELL.field.toml"\nflags = 9000', 1), encoding="utf-8")
    before = _files(tmp_path)
    win._confirm = lambda *a, **kw: pytest.fail("nothing to ask")
    _pick(win, win._root_items[0], WRITE)
    assert "have some of the same story flags today (8776-8839)" in _problems(win) and "--new-flags" in _problems(win)
    assert _files(tmp_path) == before
    p.write_text("[campaign\n", encoding="utf-8")
    assert WRITE in _offers(win, win._root_items[0])                                   # the other campaign says none
    stories.write_text("[hub\n", encoding="utf-8")
    assert WRITE not in _offers(win, win._root_items[0])                               # nothing here can be read any more


# ---------------------------------------------------------------- things of its own for each story
def test_the_hub_gives_each_story_its_own_things(win, tmp_path):  # noqa: F811
    _aerie(tmp_path)
    _village(tmp_path)
    hub, asked = _hub(win, tmp_path, '\n[[journey]]\ncampaigns = ["aerie"]\n\n[[journey]]\ncampaigns = ["village"]\n'), []
    win._confirm = lambda title, text, **kw: asked.append(text) or len(asked) > 1            # no, and then yes
    win.tree.setCurrentItem(win._root_items[0])
    _pump()
    assert "one set for all stories" in win.insp_body.text()
    _link(win, "ownthings")
    assert "own_things" not in _read(hub)["hub"] and "Nobody has tried this with a save from late in the game yet." in asked[0]
    _pick(win, win._root_items[0], "Own things for each story…")
    assert _read(hub)["hub"]["own_things"] is True and win.manifest.hub["own_things"] is True
    win.tree.setCurrentItem(win._root_items[0])
    _pump()
    assert "each story has its own" in win.insp_body.text()
    _pick(win, win._root_items[0], "One set of things for all stories…")
    assert "own_things" not in _read(hub)["hub"]
