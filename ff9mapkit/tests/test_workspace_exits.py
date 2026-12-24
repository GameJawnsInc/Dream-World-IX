"""An exit may lead to a place without a field id: "hub", "end", the world map. The app can write them, and says them
in words wherever it shows where an exit leads.

Before, a number box stood there: a door with to = "worldmap" could not be saved from its form ("expected a whole number,
got 'worldmap'"), and the Inspector called it a "field worldmap" that is not in this campaign.

Offscreen is sound here: every fence reads a value, a text or a row, never a width.
"""
from __future__ import annotations

import os
import tomllib
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import QEvent, Qt                                              # noqa: E402
from PySide6.QtTest import QTest                                                   # noqa: E402
from PySide6.QtWidgets import QApplication, QListWidget, QPushButton               # noqa: E402

from ff9mapkit.editor import forms                                                 # noqa: E402
from ff9mapkit.editor.theme import pick_palette                                    # noqa: E402
from ff9mapkit.workspace import anim, forms_qt                                     # noqa: E402

from .test_journeystart import _campaign                                           # noqa: E402

ZONE = "zone = [[0, 0], [90, 0], [90, 90], [0, 90]]\n"
GATE = (f'[[gateway]]\nname = "in"\nto = 6001\n{ZONE}\n[[gateway]]\nname = "out"\nto = "hub"\n{ZONE}'
        f'\n[[gateway]]\nname = "road"\nto = "worldmap"\n{ZONE}')
HALL = ('[[npc]]\nname = "Keeper"\npreset = "moogle"\npos = [100, 100]\n\n[[choice]]\nnpc = "Keeper"\nprompt = "Where to?"\n'
        'options = [{ text = "Home", warp = "hub", party_add = ["vivi"] }, { text = "The gate", warp = 6000 },'
        ' { text = "Out", worldmap = { arrive = [10, 20] } }, { journey = "town" }, { text = "Stay" }]\n\n'
        '[cutscene]\nsteps = [{ say = "Done." }]\nthen_warp = "end"\n')


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def pal():
    return pick_palette("dark")


@pytest.fixture
def win(app, pal, tmp_path):
    from ff9mapkit.workspace.shell import Workspace, _apply_app_theme
    anim.set_enabled(False)
    _apply_app_theme(app, pal)
    w = Workspace(pal)
    w.resize(1500, 800)
    w.show()
    cdir = _campaign(tmp_path, "town", 6000, ["GATE", "HALL"], extra={"GATE": GATE, "HALL": HALL})
    assert w.open_campaign(cdir / "campaign.toml")
    w.tabs.setCurrentWidget(w.editor_page)
    for m in ("GATE", "HALL"):
        w._member_items[m].setExpanded(True)
    _pump(app)
    yield w
    w._maybe_prompt_unsaved = lambda **_kw: True
    w.close()


def _pump(app, n=6):
    for _ in range(n):
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)       # as a running event loop buries a replaced form
        app.processEvents()


def _open(win, app, member, key):
    win._select_object(member, key)
    _pump(app)
    return win.insp_body.text()


def _box(win, label):
    return next(b for b in win.doc_host.findChildren(forms_qt._WordBox) if b.accessibleName() == label)


def _file(win, member, key):
    raw = tomllib.loads((Path(win.campaign_path).parent / member / f"{member}.field.toml").read_text(encoding="utf-8"))
    return raw[key]


def _exit_field(spec, key):
    return next(f for f in spec if f.key == key)


# ------------------------------------------------------------------ the box
def test_the_box_takes_a_number_or_one_of_its_words(app):
    box = forms_qt._WordBox(_exit_field(forms.GATEWAY_SPEC, "to"), "4201")
    heard = []
    box.currentTextChanged.connect(heard.append)
    assert box.text() == "4201" and [box.itemText(i) for i in range(box.count())] == ["hub", "end", "worldmap"]
    shown = [box.model().index(i, 0).data(Qt.ItemDataRole.DisplayRole) for i in range(box.count())]
    assert shown == [forms.EXIT_LABELS[w] for w in ("hub", "end", "worldmap")], "the list says what each word does"
    box.setCurrentIndex(1)                                  # a row picked: the box holds the bare word
    assert box.text() == "end" and heard == ["end"]
    box.lineEdit().selectAll()
    QTest.keyClicks(box.lineEdit(), "4300")
    QTest.keyClick(box.lineEdit(), Qt.Key.Key_Return)
    assert box.text() == "4300" and box.count() == 3, "Enter must not add the number to the list"
    empty = forms_qt._WordBox(_exit_field(forms.CUTSCENE_SPEC, "then_warp"), "")
    assert empty.text() == "" and empty.count() == 2
    assert empty.currentIndex() == -1, "a new list marks its first row as the one picked"


def test_typing_in_the_box_does_not_finish_a_word_of_its_own(app):
    """An editable combo box completes what is typed: "h" would have become "hub"."""
    box = forms_qt._WordBox(_exit_field(forms.GATEWAY_SPEC, "to"), "")
    box.show()
    box.activateWindow()
    box.lineEdit().setFocus()
    _pump(app)
    assert box.lineEdit().hasFocus(), "premise: it completes only in the box that has the focus"
    QTest.keyClicks(box.lineEdit(), "h")
    assert box.text() == "h"


def test_browse_puts_an_id_in_place_of_the_word(app, pal):
    asked = []

    def pick(catalog, current, **kw):
        asked.append((catalog, current, kw["want_id"]))
        return "4005"
    form, getters = forms_qt.build_form(forms.CHOICE_OPTION_SPEC, forms.entity_to_values(
        forms.CHOICE_OPTION_SPEC, {"text": "Go", "warp": "hub"}), pal, pick=pick)
    next(b for b in form.findChildren(QPushButton) if b.accessibleName() == "Browse Go to field").click()
    assert asked == [("field", "", True)], "the word is no search"
    assert forms.build_entity(forms.CHOICE_OPTION_SPEC, forms_qt.read(getters))["warp"] == 4005


def test_a_wrong_word_is_said_under_the_box(app, pal):
    form, getters = forms_qt.build_form(forms.GATEWAY_SPEC, forms.entity_to_values(
        forms.GATEWAY_SPEC, {"name": "d", "to": "hub"}), pal, short_numbers=True)
    assert form.validate() == 0
    getters["to"].__self__.setText("the docks")
    assert form.validate() == 1
    getters["to"].__self__.setText("")
    assert form.validate() == 1, "a door must lead somewhere"
    getters["to"].__self__.setText("End")
    assert form.validate() == 0 and forms.build_entity(forms.GATEWAY_SPEC, forms_qt.read(getters))["to"] == "End"


# ------------------------------------------------------------------ the forms, in the window
def test_a_door_to_the_world_map_is_saved_from_its_form(win, app):
    _open(win, app, "GATE", "gateway:2")
    assert _box(win, "To field id").text() == "worldmap"
    _box(win, "To field id").setText("hub")
    assert win._save_all() is True, win.banner.text()
    assert [g["to"] for g in _file(win, "GATE", "gateway")] == [6001, "hub", "hub"]


def test_a_menu_row_can_be_led_home(win, app):
    _open(win, app, "HALL", "choice:0")
    rows = next(w for w in win.doc_host.findChildren(QListWidget) if w.count() == 5)
    assert [rows.item(i).text() for i in range(5)] == [
        "Home  [to the hub]", "The gate  [to field 6000]", "Out  [to the world map]", "the story 'town'", "Stay"]
    rows.setCurrentRow(4)
    _pump(app)
    _box(win, "Go to field").setText("end")
    rows.setCurrentRow(0)
    _pump(app)
    assert rows.item(4).text() == "Stay  [to the hub, with the story finished]"
    assert win._save_all() is True, win.banner.text()
    options = _file(win, "HALL", "choice")[0]["options"]
    assert options[4] == {"text": "Stay", "warp": "end"}
    assert options[0]["party_add"] == ["vivi"] and options[2]["worldmap"] == {"arrive": [10, 20]}, "the rest stays"


def test_the_row_of_a_story_needs_no_text(win, app):
    """`journey = "town"` shows the story's own name; the form asked for a text and would not let go of the row."""
    _open(win, app, "HALL", "choice:0")
    rows = next(w for w in win.doc_host.findChildren(QListWidget) if w.count() == 5)
    rows.setCurrentRow(3)
    _pump(app)
    next(w for w in win.doc_host.findChildren(forms_qt.QLineEdit) if w.accessibleName() == "Show if flag set").setText("9000")
    rows.setCurrentRow(0)
    _pump(app)
    assert rows.currentRow() == 0 and rows.item(3).text() == "the story 'town'"
    assert win._doc("HALL").data["choice"][0]["options"][3] == {"journey": "town", "requires_flag": 9000}


# ------------------------------------------------------------------ what the Inspector and the pictures say
def test_the_inspector_says_the_place(win, app):
    out = _open(win, app, "GATE", "gateway:1")
    assert "gateway → the hub" in out and "shut while the story is played without its hub" in out
    assert "not in this campaign" not in out and "field hub" not in out
    road = _open(win, app, "GATE", "gateway:2")
    assert "gateway → the world map" in road and "without its hub" not in road
    menu = _open(win, app, "HALL", "choice:0")
    assert "“Home” → the hub" in menu and "“Out” → the world map" in menu and "“Stay”" not in menu
    assert "“The gate” → " in menu and 'href="goto:GATE"' in menu, "a row to a room of the campaign is a link"
    assert "then → the hub, with the story finished" in _open(win, app, "HALL", "cutscene")


def test_a_room_that_leads_home_is_no_dead_end(win, app):
    win._select_member("HALL")
    _pump(app)
    out = win.insp_body.text()
    assert "⇢ menu: the hub" in out and "⇢ scene: the hub, with the story finished" in out and "⇢ menu: the world map" in out
    assert "dead end" not in out
    labels = {s.label for s in win.map._layout.seams if s.frm == "HALL"}
    assert "scene -> the hub, with the story finished" in labels, "and the Map's chip lists it"


def test_the_room_picture_names_the_place_too():
    from ff9mapkit.workspace import placedoc
    zone = [[0, 0], [90, 0], [90, 90], [0, 90]]
    rows = placedoc.region_rows({"gateway": [{"name": "out", "to": "hub", "zone": zone}, {"to": "worldmap", "zone": zone},
                                             {"name": "in", "to": 6001, "zone": zone}, {"name": "new", "zone": zone}]})
    assert [r["label"] for r in rows] == ["out → the hub", "gateway → the world map", "in → 6001", "new → ?"]
