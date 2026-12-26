"""The app's dialogs for a story of the author's own: "How the story starts" and every place that opens it, "Add journey"
and "New Journey" with the campaigns that lie beside a hub, "Remove journey", and which story "Add region to arc" grows.

Each dialog is driven for real through the window's one seam (``_run_dialog``, as test_workspace_dialogs_b7.py does):
boxes are typed into, OK is pressed, and the file on the disk is read afterwards. What the boxes mean and what the file's
text becomes is in test_storystart.py.
"""
from __future__ import annotations

import os
import tomllib

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6", reason="GUI extra not installed")

from PySide6.QtCore import QSize, Qt                                                  # noqa: E402
from PySide6.QtWidgets import (QAbstractButton, QCheckBox, QComboBox, QDialog, QLabel, QListWidget,  # noqa: E402
                               QPlainTextEdit, QRadioButton, QVBoxLayout)

from ff9mapkit import hub, refarc                                                      # noqa: E402
from ff9mapkit.workspace import widgets                                                # noqa: E402

from .test_startcard import _aerie, _village                                           # noqa: E402
from .test_workspace_dialogs_b7 import (_Driver, _box, _journey_dialog, _kind,        # noqa: E402, F401
                                        _no_modal_past_the_seam, _no_real_install, _ok, _pump, _refused, _said, app, win)

#: the imported fixture spends it too, but the census of test_seam_watchdog_b9.py follows no import
pytestmark = pytest.mark.usefixtures("seam_watchdog")

HUB = '[hub]\nid = 4500\nname = "Home"\n'
STORY = '\n[[journey]]\ncampaigns = ["aerie"]\n'
ROW = '\n[[journey]]\nid = "dali"\nname = "Dali"\nentry = 4100\n'


def _hub(win, root, rows=STORY):
    p = root / "journeys.toml"
    p.write_text(HUB + rows, encoding="utf-8")
    assert win.open_journey(p)
    return p


def _row(win, k=0):
    """Select the journey's row in the tree, and give it back."""
    row = win._root_items[0].child(k)
    win.tree.setCurrentItem(row)
    _pump()
    return row


def _drive(win, steps):
    win._run_dialog = drive = _Driver(steps)
    return drive


def _read(path):
    return tomllib.loads(path.read_text(encoding="utf-8"))


def _card(root, folder="aerie"):
    return _read(root / folder / "campaign.toml").get("journey")


def _change(**now):
    """The steps that give the story dialog these answers and press OK. ``seen`` = the boxes as it opened."""
    def steps(dlg):
        steps.seen, steps.title = dlg.values(), dlg.windowTitle()
        steps.notices = [lb.text() for lb in dlg.findChildren(QLabel) if lb.property("role") == "notice" and lb.isVisible()]
        for key, value in now.items():
            w = dlg.boxes[key]
            {QCheckBox: lambda: w.setChecked(value), QComboBox: lambda: w.setCurrentText(value)}.get(
                type(w), lambda: (w.setPlainText if isinstance(w, QPlainTextEdit) else w.setText)(value))()
        _ok(dlg).click()
    return steps


def _press(where, text):
    next(b for b in where.findChildren(QAbstractButton) if b.text() == text and b.isVisibleTo(where)).click()
    _pump()


# ---------------------------------------------------------------- the dialog, on the open campaign
def test_the_dialog_changes_the_card_and_the_first_room(win, tmp_path):
    path = _aerie(tmp_path) / "campaign.toml"
    was = _read(path)
    assert win.open_campaign(path)
    steps = _change(name="The Aerie", blurb="It rains.\nIt always rains.", room="YARD", entrance="2", party="vivi",
                    beat="Dali", start_over=False)
    _drive(win, steps)
    win.on_story_start()
    assert steps.title == "How the story starts — aerie" and steps.notices == []
    assert steps.seen == {"name": "Highgale Heights", "blurb": "Two knights and a very old lift.", "room": "LIFT",
                          "entrance": "0", "party": "freya, steiner", "beat": "300", "resume": True, "start_over": True}
    now = _read(path)
    assert now["journey"] == {**was["journey"], "name": "The Aerie", "blurb": "It rains.\nIt always rains.", "party": ["vivi"],
                              "scenario": "Dali", "start_over": False}
    assert (now["campaign"]["entry_field"], now["campaign"]["entry_entrance"]) == ("YARD", 2)
    # the open window knows: the plan, the marks on the first room, the Inspector's lines
    assert win.plan.journey == now["journey"] and (win.plan.entry_name, win.plan.entry_entrance) == ("YARD", 2)
    assert win._graph.entry == "YARD" and "entry: YARD" in win.insp_body.text()
    assert "starts with: party vivi" in win.insp_body.text().lower()
    assert win.statusBar().currentMessage() == "Saved how the story of aerie starts to campaign.toml"


def test_a_change_that_leaves_the_first_room_keeps_the_place_in_the_tree(win, tmp_path):
    assert win.open_campaign(_aerie(tmp_path) / "campaign.toml")
    win.tree.setCurrentItem(win._member_items["HALL"])
    _drive(win, _change(party="vivi"))
    win.on_story_start()
    assert win._payload(win.tree.currentItem())[1] == "HALL" and win.plan.journey["party"] == ["vivi"]


@pytest.mark.parametrize("key, bad, label, says", [
    ("party", "Vaan", "Party", "unknown party member 'Vaan'"),
    ("beat", "Dalli", "Story beat", "no place in the game's story"),
    ("entrance", "x", "Entrance", "whole number"),
])
def test_a_wrong_answer_keeps_the_dialog_open_and_the_file_as_it_was(win, tmp_path, key, bad, label, says):
    path = _aerie(tmp_path) / "campaign.toml"
    was = path.read_text(encoding="utf-8")
    assert win.open_campaign(path)

    def steps(dlg):
        dlg.boxes["name"].setText("Kept")
        good = dlg.boxes[key].text()
        dlg.boxes[key].setText(bad)
        _refused(dlg, label, says)
        assert dlg.boxes["name"].text() == "Kept" and path.read_text(encoding="utf-8") == was
        dlg.boxes[key].setText(good)
        assert _said(dlg) == ""                        # the notice goes once its box is edited
        _ok(dlg).click()
    _drive(win, steps)
    win.on_story_start()
    assert path.read_text(encoding="utf-8") == was.replace("Highgale Heights", "Kept")


def test_cancel_changes_nothing(win, tmp_path):
    path = _aerie(tmp_path) / "campaign.toml"
    was = path.read_bytes()
    assert win.open_campaign(path)

    def steps(dlg):
        dlg.boxes["name"].setText("Other")
        dlg.reject()
    _drive(win, steps)
    win.on_story_start()
    assert path.read_bytes() == was and win.plan.journey["name"] == "Highgale Heights"


def test_the_file_keeps_its_line_ends(win, tmp_path):
    path = _aerie(tmp_path) / "campaign.toml"
    path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    assert win.open_campaign(path)
    _drive(win, _change(name="The Aerie"))
    win.on_story_start()
    data = path.read_bytes()
    assert b'name = "The Aerie"' in data and data.count(b"\n") == data.count(b"\r\n")


def test_the_beat_is_named_as_it_is_typed_and_can_be_picked(win, tmp_path, monkeypatch):
    from ff9mapkit.workspace import storydialog
    assert win.open_campaign(_village(tmp_path) / "campaign.toml")

    def said(dlg):
        return [lb.text() for lb in dlg.findChildren(QLabel) if lb.isVisible() and ("2500" in lb.text() or not lb.text())]

    def steps(dlg):
        assert said(dlg) == [], "no row for a sentence that there is not"
        dlg.boxes["beat"].setText("Ice Cavern")
        _pump()
        assert said(dlg) == ["Ice Cavern is beat 2500."]
        monkeypatch.setattr(storydialog, "pick_beat", lambda parent, now, palette: (now, "2600")[1])
        _press(dlg, "Browse…")
        assert dlg.boxes["beat"].text() == "2600"
        monkeypatch.setattr(storydialog, "pick_beat", lambda *a: None)       # cancelled
        _press(dlg, "Browse…")
        assert dlg.boxes["beat"].text() == "2600"
        _ok(dlg).click()
    _drive(win, steps)
    win.on_story_start()
    assert win.plan.journey == {"scenario": 2600}


def test_the_dialog_says_what_the_first_room_sets_by_itself(win, tmp_path):
    path = _aerie(tmp_path, card="", extra={"YARD": '\n[party]\nremove = ["zidane"]\nadd = ["freya"]\n'}) / "campaign.toml"
    assert win.open_campaign(path)

    def said(dlg):
        return [lb.text() for lb in dlg.findChildren(QLabel) if lb.isVisible() and " itself " in lb.text()]

    def steps(dlg):
        assert said(dlg) == []
        dlg.boxes["room"].setCurrentText("YARD")
        _pump()
        assert said(dlg) == ["YARD itself adds Freya, and takes out Zidane, every time somebody walks in."]
        dlg.boxes["room"].setCurrentText("HALL")
        _pump()
        assert said(dlg) == []
        dlg.boxes["room"].setCurrentText("LIFT")
        _ok(dlg).click()
    was = path.read_text(encoding="utf-8")
    _drive(win, steps)
    win.on_story_start()
    assert path.read_text(encoding="utf-8") == was


def test_start_over_is_only_offered_beside_continue(win, tmp_path):
    assert win.open_campaign(_aerie(tmp_path) / "campaign.toml")

    def steps(dlg):
        assert dlg.boxes["start_over"].isEnabled()
        dlg.boxes["resume"].setChecked(False)
        assert not dlg.boxes["start_over"].isEnabled()
        _ok(dlg).click()
    _drive(win, steps)
    win.on_story_start()
    assert win.plan.journey["resume"] is False and "start_over" not in win.plan.journey


@pytest.mark.parametrize("rows, why", [
    ('\n[[journey]]\nid = "s"\ncampaigns = ["aerie"]\nentry = { campaign = "aerie", field = "LIFT" }\n', "has an `entry`"),
    (STORY, ""),
])
def test_the_dialog_says_that_the_hub_beside_it_starts_the_story_another_way(win, tmp_path, rows, why):
    path = _aerie(tmp_path) / "campaign.toml"
    (tmp_path / "journeys.toml").write_text(HUB + rows, encoding="utf-8")
    assert win.open_campaign(path)
    _drive(win, steps := _change())
    win.on_story_start()
    assert len(steps.notices) == bool(why) and all(n.startswith("The hub does not use this yet: ") and why in n
                                                   for n in steps.notices)


def test_a_bundled_example_is_refused_before_anything_is_typed(win, tmp_path, monkeypatch):
    from ff9mapkit.workspace import shell
    assert win.open_campaign(_aerie(tmp_path) / "campaign.toml")
    monkeypatch.setattr(shell, "protected_reason", lambda p: "a bundled example -- the kit's own" if p else None)
    drive = _drive(win, lambda dlg: None)
    win.on_story_start()
    assert drive.dlg is None and "Copy the campaign to a folder of your own first." in _problems(win)


def _problems(win) -> str:
    return "\n".join(win.problems.item(i).text() for i in range(win.problems.count()))


# ---------------------------------------------------------------- where it opens from
def _link(win, href):
    assert f'href="{href}"' in win.insp_body.text(), win.insp_body.text()
    win._inspect_link(href)


def _pick(win, item, label):
    next(cb for text, cb in win._context_actions(item) if text == label)()


@pytest.mark.parametrize("opens", ["the Inspector", "a right click", "Ctrl-K"])
def test_an_open_campaign_leads_to_the_dialog(win, tmp_path, opens):
    assert win.open_campaign(_aerie(tmp_path) / "campaign.toml")
    root = win._root_items[-1]
    win.tree.setCurrentItem(root)
    _drive(win, _change(name="The Aerie"))
    {"the Inspector": lambda: _link(win, "story"), "a right click": lambda: _pick(win, root, "How the story starts…"),
     "Ctrl-K": lambda: next(go for text, _k, go in win._command_index() if text == "How the story starts…")()}[opens]()
    assert _card(tmp_path)["name"] == "The Aerie"


@pytest.mark.parametrize("opens", ["the page", "the Inspector", "a right click"])
def test_the_row_of_a_story_leads_to_the_dialog(win, tmp_path, opens):
    """The card is in the campaign's own file, and the hub stays open with the row selected."""
    _aerie(tmp_path)
    _village(tmp_path)
    hub = _hub(win, tmp_path, STORY + '\n[[journey]]\nid = "town"\ncampaigns = ["village"]\n')
    was, row = hub.read_bytes(), _row(win, 1)
    _drive(win, _change(name="The Town", party="quina"))
    {"the page": lambda: _press(win.doc_host, "How the story starts…"), "the Inspector": lambda: _link(win, "jseed:town"),
     "a right click": lambda: _pick(win, row, "How the story starts…")}[opens]()
    assert _card(tmp_path, "village") == {"name": "The Town", "party": ["quina"]} and hub.read_bytes() == was
    assert win.plan is None and [j.name for j in win.manifest.journeys] == ["Highgale Heights", "The Town"]
    assert win._payload(win.tree.currentItem())[2] == "@journey:town"
    assert "starts with: party quina" in win.insp_body.text().lower()


@pytest.mark.parametrize("opens", ["the page", "the Inspector", "a right click"])
def test_a_row_of_the_old_kind_still_leads_to_its_seed(win, tmp_path, opens):
    hub, title = _hub(win, tmp_path, ROW), []
    row = _row(win)

    def steps(dlg):
        title.append(dlg.windowTitle())
        _box(dlg, "Base party").setText("vivi")
        _ok(dlg).click()
    _drive(win, steps)
    {"the page": lambda: _press(win.doc_host, "Set base party / seed…"), "the Inspector": lambda: _link(win, "jseed:dali"),
     "a right click": lambda: _pick(win, row, "Set base party / seed…")}[opens]()
    assert title == ["Base party / seed — dali"] and _read(hub)["journey"][0]["seed"] == {"party": ["vivi"]}


def test_the_journey_above_an_open_campaign_has_the_storys_name(win, tmp_path):
    """The row of a story has no name of its own, and the tree said "(journey)" there."""
    path = _aerie(tmp_path) / "campaign.toml"
    (tmp_path / "journeys.toml").write_text(HUB + STORY, encoding="utf-8")
    assert win.open_campaign(path)
    assert win.journey_name == "Highgale Heights" and win._journey_label_path == tmp_path / "journeys.toml"


# ---------------------------------------------------------------- Add journey
def test_a_story_of_ones_own_is_added(win, tmp_path):
    _aerie(tmp_path)
    _village(tmp_path)
    hub = _hub(win, tmp_path, ROW)

    def steps(dlg):
        first = dlg.findChild(QComboBox)
        assert [first.itemText(i) for i in range(first.count())] == ["aerie", "village"]
        first.setCurrentText("village")
        _box(dlg, "Goes on in").setText("aerie, cellar")
        _refused(dlg, "Goes on in", "There is no campaign in")
        _box(dlg, "Goes on in").setText(" aerie ,")
        _ok(dlg).click()
    _drive(win, steps)
    win.on_add_journey_row()
    assert _read(hub)["journey"][1] == {"campaigns": ["village", "aerie"], "save": 1} and _read(hub)["format"] == 2
    assert win._payload(win.tree.currentItem())[2] == "@journey:village" and win.manifest.journeys[1].card is not None


def test_a_field_that_is_installed_is_still_added(win, tmp_path):
    _aerie(tmp_path)
    hub = _hub(win, tmp_path, "")

    def steps(dlg):
        _kind(dlg, "A field that is installed already")
        assert not dlg.findChild(QComboBox).isVisible()
        for label, text in (("Story id", "dali"), ("Menu label", "Dali"), ("Entry field id", "4100"), ("Scenario", "2600")):
            _box(dlg, label).setText(text)
        _ok(dlg).click()
    _drive(win, steps)
    win.on_add_journey_row()
    assert _read(hub)["journey"] == [{"id": "dali", "name": "Dali", "entry": 4100, "set_scenario": 2600}]
    assert win._payload(win.tree.currentItem())[2] == "@journey:dali"


@pytest.mark.parametrize("make, rows, says", [
    (lambda root: None, "", "There is no campaign beside this file yet."),
    (_aerie, STORY, "Every campaign beside this file is in the hub already."),
])
def test_a_hub_with_no_campaign_to_add_opens_on_the_other_kind_and_says_why(win, tmp_path, make, rows, says):
    make(tmp_path)
    hub = _hub(win, tmp_path, rows)
    was = hub.read_bytes()

    def steps(dlg):
        on = [rb.text() for rb in dlg.findChildren(QRadioButton) if rb.isChecked()]
        assert on == ["A field that is installed already"]
        _kind(dlg, "A story of my own")
        assert any(lb.isVisible() and lb.text().startswith(says) for lb in dlg.findChildren(QLabel))
        _ok(dlg).click()
        assert dlg.isVisible() and "Choose the campaign that the story begins in." in _said(dlg)
    _drive(win, steps)
    win.on_add_journey_row()
    assert hub.read_bytes() == was


# ---------------------------------------------------------------- Remove journey
@pytest.mark.parametrize("rows, k, says, stays", [
    (STORY + '\n[[journey]]\ncampaigns = ["village"]\n', 0, "Remove Highgale Heights from the hub?", "Its rooms stay in aerie/, and its row"),
    (STORY + '\n[[journey]]\ncampaigns = ["village"]\n', 1, "Remove village from the hub?", "Its rooms stay in village/, and its row"),
    (ROW + STORY, 0, "Remove Dali from the hub?", "Its row"),
    (ROW, 0, "Remove Dali from the hub?", "Its row"),
])
def test_removing_a_row_says_what_stays_and_moves_no_other_row(win, tmp_path, rows, k, says, stays):
    _aerie(tmp_path)
    _village(tmp_path)
    hub, asked = _hub(win, tmp_path, rows), []
    win._confirm = lambda title, text, **kw: asked.append(text) or False           # read it, and say no
    was, left = hub.read_bytes(), [j.id for i, j in enumerate(win.manifest.journeys) if i != k]
    numbers = {j.id: j.number for j in win.manifest.journeys}
    _row(win, k)
    _press(win.doc_host, "Remove story")
    assert asked[0].startswith(says) and f"\n\n{stays} stays in the journeys.toml" in asked[0]
    assert hub.read_bytes() == was

    win._confirm = lambda title, text, **kw: True
    _press(win.doc_host, "Remove story")
    assert [j.id for j in win.manifest.journeys] == left and len(_read(hub)["journey"]) == len(left) + 1
    assert {j.id: j.number for j in win.manifest.rows} == numbers
    assert (tmp_path / "aerie" / "campaign.toml").is_file() and (tmp_path / "village" / "campaign.toml").is_file()


# ---------------------------------------------------------------- New Journey
def _stories(dlg):
    return next(w for w in dlg.findChildren(QListWidget) if w.accessibleName() == "Stories")


def test_new_journey_opens_on_a_hub_and_lists_the_campaigns_in_the_folder(win, tmp_path):
    _aerie(tmp_path)
    _village(tmp_path / "far")

    def steps(dlg):
        assert [rb.text().split(" —")[0] for rb in dlg.findChildren(QRadioButton) if rb.isChecked()] == ["Hub"]
        rows = _stories(dlg)
        assert [rows.item(i).text() for i in range(rows.count())] == ["aerie", "far/village"]
        assert all(rows.item(i).checkState() == Qt.CheckState.Unchecked for i in range(rows.count()))
        rows.item(1).setCheckState(Qt.CheckState.Checked)
        _box(dlg, "Folder").setText(str(tmp_path / "nowhere"))            # ...and of no other folder
        assert not _stories(dlg).isVisible()
        assert any(lb.isVisible() and lb.text().startswith("There is no campaign in that folder yet.")
                   for lb in dlg.findChildren(QLabel))
        _box(dlg, "Folder").setText(str(tmp_path))
        rows.item(1).setCheckState(Qt.CheckState.Checked)
        _kind(dlg, "Bare")
        assert not rows.isVisible()
        _kind(dlg, "Hub")                                           # a look at another kind forgets nothing
        assert [rows.item(i).checkState() == Qt.CheckState.Checked for i in range(2)] == [False, True]
        rows.item(0).setCheckState(Qt.CheckState.Checked)
        _ok(dlg).click()
    _journey_dialog(win, steps)
    now = _read(tmp_path / "journeys.toml")
    assert now["hub"] == {"room": "Highgale_Heights_Hub/highgale_heights_hub.field.toml"}   # a room of the author's
    assert win.manifest.hub["name"] == "Highgale_Heights_Hub" and win.manifest.hub_room.is_file()
    assert [r["campaigns"] for r in now["journey"]] == [["aerie"], ["far/village"]]
    assert [j.card is not None for j in win.manifest.journeys] == [True, True]


def test_a_new_hub_can_be_empty(win, tmp_path):
    _aerie(tmp_path)
    _journey_dialog(win, lambda dlg: _ok(dlg).click())
    assert win.manifest.journeys == [] and win.manifest.hub["id"] == hub.own_id("World Hub")


HUB_ID, ART = "Hub field id", "Hub art (borrow a real field)"


def test_a_new_hubs_boxes_show_what_they_stand_for_while_they_are_empty(win, tmp_path):
    """Its name comes from its first story and its id from its name, so that two people's hubs rarely clash."""
    _aerie(tmp_path)
    _village(tmp_path)

    def shows(dlg):
        return [_box(dlg, label).placeholderText() for label in ("Hub name", HUB_ID)]

    def suggested(name):
        return [f"{name} (suggested)", f"{hub.own_id(name)} (suggested)"]

    def steps(dlg):
        assert shows(dlg) == suggested("World Hub")
        rows = _stories(dlg)
        rows.item(1).setCheckState(Qt.CheckState.Checked)
        assert shows(dlg) == suggested("village Hub")
        rows.item(0).setCheckState(Qt.CheckState.Checked)
        assert shows(dlg) == suggested("Highgale Heights Hub")
        _box(dlg, "Hub name").setText("Sky Lobby")
        _box(dlg, "Hub name").editingFinished.emit()                      # as leaving the box does
        assert shows(dlg)[1] == f"{hub.own_id('Sky Lobby')} (suggested)"
        _kind(dlg, "Bare")                                                # its hub needs a name typed
        assert shows(dlg) == ["My Hub", f"{hub.own_id('Sky Lobby')} (suggested)"]
        _box(dlg, "Hub name").clear()
        _box(dlg, "Hub name").editingFinished.emit()
        assert shows(dlg) == ["My Hub", "auto (suggested)"]
        _refused(dlg, "Hub name", "Hub name is empty.")
        _kind(dlg, "Hub")
        _ok(dlg).click()
    _journey_dialog(win, steps)
    assert (win.manifest.hub["name"], win.manifest.hub["id"]) == ("Highgale_Heights_Hub", hub.own_id("Highgale Heights Hub"))


@pytest.mark.parametrize("typed, art, area", [(None, "MGNT_MAP810_MN_MOG_0", 56), ("", "MGNT_MAP810_MN_MOG_0", 56),
                                              ("grgr_map420_gr_cen_0", "GRGR_MAP420_GR_CEN_0", 21)])
def test_a_new_hub_looks_like_the_picture_that_was_asked_for(win, tmp_path, typed, art, area):
    """The area belongs to the picture, so nobody has to know it. With a wrong one the screen stayed black."""
    def steps(dlg):
        if typed is not None:
            _box(dlg, ART).setText(typed)
        _ok(dlg).click()
    _journey_dialog(win, steps)
    field = _read(win.manifest.hub_room)["field"]
    assert (field["borrow_bg"], field["area"], field["id"]) == (art, area, hub.own_id("World Hub"))


@pytest.mark.parametrize("typed, says", [
    ("GRGR_MAP420_GR_CEN", "Hub art: the game has no picture 'GRGR_MAP420_GR_CEN'. Did you mean GRGR_MAP420_GR_CEN_0?"),
    ("ICCV_MAP085_IC_ENT_0", "Hub art: ICCV_MAP085_IC_ENT_0 is a picture of area 5")])
def test_a_picture_that_a_hub_can_not_have_is_refused_in_the_dialog(win, tmp_path, typed, says):
    def steps(dlg):
        _box(dlg, ART).setText(typed)
        _refused(dlg, ART, says)
    _journey_dialog(win, steps)
    assert not list(tmp_path.iterdir())


def test_a_hub_does_not_move_into_a_campaigns_folder(win, tmp_path):
    _aerie(tmp_path)

    def steps(dlg):
        _box(dlg, "Hub name").setText("aerie")
        _refused(dlg, "Hub name", f"The hub becomes a room in a folder of its name, and {tmp_path / 'aerie' / 'campaign.toml'} "
                                  f"is there already. Give the hub another name.")
        _box(dlg, "Hub name").setText("Sky Lobby")
        _ok(dlg).click()
    _journey_dialog(win, steps)
    assert win.manifest.hub_room == tmp_path / "Sky_Lobby" / "sky_lobby.field.toml"


@pytest.mark.parametrize("jid, name, row, card", [
    ("intro", "Intro", {"campaigns": ["village", "aerie"], "save": 1}, None),
    ("two", "Town and Tower", {"id": "two", "campaigns": ["village", "aerie"], "save": 1}, {"name": "Town and Tower"}),
])
def test_an_arc_of_campaigns_that_are_there_is_one_story(win, tmp_path, jid, name, row, card):
    """Its name goes where the story keeps it, on the first campaign's card."""
    _aerie(tmp_path)
    _village(tmp_path)

    def steps(dlg):
        _kind(dlg, "One story")
        for label, text in (("Hub name", "Home"), ("First story id", jid), ("First story name", name),
                            ("Campaign folders", "village, aerie"), (HUB_ID, "4777"), (ART, "GRGR_MAP420")):
            _box(dlg, label).setText(text)
        _refused(dlg, ART, "Hub art: the game has no picture 'GRGR_MAP420'.")
        _box(dlg, ART).setText("GRGR_MAP420_GR_CEN_0")
        _ok(dlg).click()
    _journey_dialog(win, steps)
    assert _read(tmp_path / "journeys.toml")["journey"] == [row] and _card(tmp_path, "village") == card
    assert win.manifest.journeys[0].name == (card or {"name": "village"})["name"]
    assert win.manifest.hub_room == tmp_path / "Home" / "home.field.toml"
    field = _read(win.manifest.hub_room)["field"]
    assert (field["id"], field["borrow_bg"]) == (4777, "GRGR_MAP420_GR_CEN_0")


def test_an_arc_that_names_a_campaign_twice_is_refused_in_the_dialog(win, tmp_path):
    _aerie(tmp_path)

    def steps(dlg):
        _kind(dlg, "One story")
        _box(dlg, "Hub name").setText("Home")
        _box(dlg, "Campaign folders").setText("aerie, aerie")
        _refused(dlg, "Campaign folders", "'aerie' is named twice.")
    _journey_dialog(win, steps)
    assert not (tmp_path / "journeys.toml").exists()


@pytest.mark.parametrize("folders", [["dali", "outside"], ["alexandria", "evil_forest"]], ids=["his own", "of the game"])
def test_an_arc_of_campaigns_to_come_has_nothing_to_fill_in(win, tmp_path, folders):
    """Nothing is there to be read yet. The story begins where the first campaign will say, so the row needs no entry."""
    p = win._new_journey("Home", str(tmp_path), kind="multi", campaigns=folders, jid="mine", jname="My Story")
    row = _read(p)["journey"][0]
    assert row == {"id": "mine", "campaigns": folders, "save": 1} and win.manifest.hub_room.is_file()
    # the name waits for the card: in the first fork's command, or as a comment for a campaign of the author's own
    text = p.read_text(encoding="utf-8")
    assert ('--story-name "My Story"' if folders[0] == "alexandria" else '[journey]  name = "My Story"') in text


def test_one_story_needs_a_campaign(win, tmp_path):
    with pytest.raises(ValueError, match="Campaign folders is empty"):
        win._new_journey("Home", str(tmp_path), kind="multi", campaigns=[])
    assert not (tmp_path / "journeys.toml").exists()


def test_the_games_first_disc_is_one_story_with_a_hub_of_its_own(win, tmp_path):
    p = win._new_journey("Home", str(tmp_path), kind="refarc")
    (row,) = _read(p)["journey"]
    assert row["id"] == "ff9_disc1" and "entry" not in row and win.manifest.hub_room.is_file()
    assert '--story-name "FF9 -- Disc 1 spine"' in p.read_text(encoding="utf-8")


# ---------------------------------------------------------------- Add region to arc
def _arcs(win, root):
    """A hub with two arcs of forked campaigns after a story of the author's own."""
    _aerie(root)
    rows = "".join(f'\n[[journey]]\nid = "{i}"\nname = "{n}"\ncampaigns = ["{c}"]\nentry = {{ campaign = "{c}", field = "X" }}\n'
                   for i, n, c in (("one", "The One", "dali"), ("two", "The Two", "outside")))
    return _hub(win, root, rows)


@pytest.mark.parametrize("select, name, k", [(None, "The One", 0), (0, "The One", 0), (1, "The Two", 1), ("its campaign", "The Two", 1)])
def test_a_region_is_added_to_the_arc_that_is_selected(win, tmp_path, monkeypatch, select, name, k):
    hub, asked = _arcs(win, tmp_path), []
    if select is not None:
        row = _row(win, 1 if select == "its campaign" else select)
        if select == "its campaign":
            win.tree.setCurrentItem(row.child(0))
    region = refarc.load_region_catalog().arcs[0].key
    monkeypatch.setattr(win, "_pick_regions", lambda **kw: asked.append(kw["title"]) or [region])
    was = [r["campaigns"] for r in _read(hub)["journey"]]
    win.on_add_region_to_arc()
    now = [r["campaigns"] for r in _read(hub)["journey"]]
    assert asked == [f"Add region to {name}"] and now[1 - k] == was[1 - k] and now[k] == was[k] + [region]
    assert win._payload(win.tree.currentItem())[2] == f"@journey:{('one', 'two')[k]}"


# ---------------------------------------------------------------- the size of these dialogs
def test_a_list_that_stands_as_tall_as_its_rows_keeps_that_height(app, qt_drain):  # noqa: F811
    """fit_dialog gives a list the height of its rows, and a few px. One that gives itself that is left alone: with
    another minimum above its own maximum it was no longer a whole number of rows tall."""
    dlg = QDialog()
    dlg.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    rows, plain = widgets.WholeRowList(6, at_most=True), QListWidget()
    lay = QVBoxLayout(dlg)
    for w in (rows, plain):
        lay.addWidget(w)
        for i in range(3):
            widgets.add_row(w, f"row {i}")
    try:
        before = plain.minimumHeight()
        widgets.fit_dialog(dlg, ch=60)
        assert plain.minimumHeight() > before, "premise: an ordinary list is given a height"
        assert rows.minimumHeight() == rows.maximumHeight()
    finally:
        dlg.deleteLater()
        qt_drain()


@pytest.mark.parametrize("opens", ["Add story", "How the story starts"])
def test_a_dialog_opens_exactly_as_tall_as_its_form(win, tmp_path, monkeypatch, opens):
    """Measured at the form's own, narrower width, the captions counted lines they do not wrap to in the dialog: three
    lines of nothing above OK. And a text box three lines tall was measured in a font that was not its own yet."""
    monkeypatch.setattr(widgets, "screen_room", lambda w: QSize(4000, 3000))
    _aerie(tmp_path)
    _village(tmp_path)
    _hub(win, tmp_path)

    def steps(dlg):
        _pump()
        body = dlg.findChild(widgets.ScrollBody)
        form = body.widget()
        need = form.heightForWidth(max(body.viewport().width(), form.minimumSizeHint().width()))
        assert body.viewport().height() == need and body.verticalScrollBar().maximum() == 0
    drive = _drive(win, steps)
    (win.on_add_journey_row if opens == "Add story" else lambda: win.on_journey_start("aerie"))()
    assert drive.dlg.windowTitle().startswith(opens)
