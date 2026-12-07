"""Fences for the Cutscene lane of GUI audit batch 6: the typing Apply has not committed, and the
protected-field banner.

* A1 -- the scene-settings card had no dirty guard: another scene, Edit, + Step or a scene added, copied
  or removed rebuilt (or closed) the form and the typed values were gone.
* A2 -- a field switch, a project switch, a close and an undo the step editor could not follow all closed
  a dirty step editor (or settings card) without asking: the shell never asked the doc. It asks now
  (``CutsceneDoc.has_unsaved`` / ``drops_unsaved``), and an ADD-mode editor falls back to its own scene.
* A3 -- the Cutscene and Behavior tabs edited a bundled example with no word until Save refused it. Both
  now show a read-only banner the moment such a field is shown.

Offscreen, behaviour and data only -- no width or font claim (the banner's pixels are the
``cutscene:protected`` / ``behavior:protected`` snaps). Every field is written under ``tmp_path``; the
prefs store is pinned per test; the one bundled example is only READ, and its bytes are checked after.
"""
from __future__ import annotations

import copy
import os
import tomllib
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import Qt                                            # noqa: E402
from PySide6.QtWidgets import QApplication                               # noqa: E402

from ff9mapkit.editor.model import protected_reason                     # noqa: E402
from ff9mapkit.editor.theme import pick_palette                          # noqa: E402
from ff9mapkit.workspace import anim, shell                              # noqa: E402
from ff9mapkit.workspace.behaviordoc import BehaviorDoc                  # noqa: E402
from ff9mapkit.workspace.cutscenedoc import CutsceneDoc                  # noqa: E402

_REPO = Path(__file__).resolve().parents[2]

_SCENES = """
[[cutscene]]
actors = ["Cid"]
requires_scenario = 100
steps = [
  { say = "First line.", speaker = "Cid" },
  { wait = 30 },
]

[[cutscene]]
requires_scenario = 300
steps = [
  { say = "Dusk falls over the glen." },
  { wait = 30 },
]
"""


def _toml(name, fid):
    return (f'[field]\nid = {fid}\nname = "{name}"\narea = 11\n\n[camera]\nborrow = "c.bgx"\n\n'
            '[player]\nspawn = [0, 0]\n\n[[npc]]\nname = "Cid"\nmodel = "GEO_SUB_F0_CID"\n'
            'pos = [0, 400]\n' + _SCENES)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    """Widgets die parked, not under a forced GC pass (test_cutscenedoc's own teardown)."""
    yield
    for w in QApplication.topLevelWidgets():
        try:
            t = getattr(w, "_restage_timer", None)
            if t is not None:
                t.stop()
        except RuntimeError:
            pass
    qt_drain()


@pytest.fixture
def doc(app):
    d = CutsceneDoc(pick_palette("dark"))
    yield d
    d.hide()
    d.instruments.setParent(None)


def _fed(doc, tmp_path):
    p = tmp_path / "GLEN.field.toml"
    p.write_text(_toml("GLEN", 30998), encoding="utf-8")
    raw = tomllib.loads(p.read_text(encoding="utf-8"))
    doc.show_field("GLEN", raw, p)
    return raw, p


def _gate_box(doc):
    return doc._settings_getters["requires_scenario"].__self__


def _rowtool(doc, tip, i):
    from PySide6.QtWidgets import QPushButton
    name = f"{tip} — step {i}"
    hits = [b for b in doc.ladder.findChildren(QPushButton) if b.accessibleName() == name]
    assert len(hits) == 1, name
    return hits[0]


# ================================================================== A1: the scene-settings card
_SETTINGS_GESTURES = {
    "another scene": lambda doc: doc.rail.setCurrentRow(0),
    "Edit on a row": lambda doc: _rowtool(doc, "Edit this step (click again to fold)", 0).click(),
    "+ Step": lambda doc: doc.add_step_btn.click(),
    "add a scene": lambda doc: doc.add_scene_btn.click(),
    "duplicate the scene": lambda doc: doc.dup_scene_btn.click(),
    "delete the scene": lambda doc: doc.del_scene_btn.click(),
}


@pytest.mark.parametrize("gesture", list(_SETTINGS_GESTURES))
def test_typed_scene_settings_survive_every_gesture_that_rebuilds_the_card(doc, tmp_path, gesture):
    """A1: type a gate in Settings, then click another scene (or Edit, + Step, a scene button): the card
    was rebuilt from the document and the gate was gone. A dirty card now refuses and says how to go on."""
    _fed(doc, tmp_path)
    doc.rail.setCurrentRow(1)
    doc.settings_btn.setChecked(True)
    _gate_box(doc).setText("444")
    assert doc.has_unsaved() and doc.unsaved_what() == "the scene settings"
    before = copy.deepcopy(doc._raw)
    _SETTINGS_GESTURES[gesture](doc)
    assert doc._raw == before, f"{gesture} changed the document under a dirty settings card"
    assert doc._scene == 1 and doc.rail.currentRow() == 1
    assert doc.settings_btn.isChecked() and doc.editor.scene is None, f"{gesture} closed the card"
    assert _gate_box(doc).text() == "444", f"{gesture} threw the typed gate away"
    note = doc.settings_note.text()
    assert "Apply" in note and "Settings" in note, note
    doc._apply_settings()                              # the gate was kept for this
    assert doc._raw["cutscene"][1]["requires_scenario"] == 444


def test_a_clean_or_applied_card_lets_the_gestures_through_and_its_close_drops_typing(doc, tmp_path):
    """The guard must not cry wolf: an untouched card, an applied one, and one the author closed (the
    Settings toggle is the card's Close) all let another scene be shown."""
    _fed(doc, tmp_path)
    doc.settings_btn.setChecked(True)
    assert not doc.has_unsaved(), "a freshly built card reads as typing"
    doc.rail.setCurrentRow(1)
    assert doc._scene == 1 and _gate_box(doc).text() == "300"
    _gate_box(doc).setText("350")
    doc._apply_settings()
    assert not doc.has_unsaved(), "an applied card still reads as typing"
    doc.rail.setCurrentRow(0)
    assert doc._scene == 0 and _gate_box(doc).text() == "100"
    _gate_box(doc).setText("150")
    doc.settings_btn.setChecked(False)                 # the card's Close: the typing goes, as asked
    assert not doc.has_unsaved()
    doc.rail.setCurrentRow(1)
    assert doc._scene == 1


# ================================================================== A2: the doc's questions
def test_the_step_editor_answers_has_unsaved(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._edit_step(0)
    assert not doc.has_unsaved(), "an editor opened and left alone is not typing"
    doc.editor.value_text.setPlainText("First line, rewritten")
    assert doc.has_unsaved() and doc.unsaved_what() == "the open step"
    doc._apply_step()
    assert not doc.has_unsaved()


def test_an_add_editor_follows_an_undo_of_its_last_line(doc, tmp_path):
    """A2: ADD mode, Apply a line, then an undo (a new buffer without that line): the scene no longer
    equalled the one the editor was bound to, nothing else did, and the editor closed -- with the next
    line half-typed. It falls back to its own scene while the dispatch keeps its scene count."""
    raw, p = _fed(doc, tmp_path)
    doc.rail.setCurrentRow(1)
    doc._add_step()
    before = copy.deepcopy(doc._raw)
    doc.editor.value_text.setPlainText("Night comes.")
    doc._apply_step()
    assert len(doc._steps()) == 3
    doc.editor.value_text.setPlainText("The wind rises.")   # the next line, half-typed
    doc.show_field("GLEN", before, p)                   # the undo: a NEW buffer, the line gone
    assert doc.editor.scene == 1 and doc.editor.insert_at is not None, "the add editor was closed"
    assert doc.editor.insert_at == 2, "the next line must land where the rows now end"
    assert doc.editor.value_text.toPlainText() == "The wind rises."
    doc._apply_step()
    assert [s.get("say") for s in doc._raw["cutscene"][1]["steps"]] == [
        "Dusk falls over the glen.", None, "The wind rises."]


def test_an_add_editor_never_falls_back_when_scenes_moved(doc, tmp_path):
    """The fallback's guard: with a scene added or removed, the index names another scene."""
    raw, p = _fed(doc, tmp_path)
    doc.rail.setCurrentRow(1)
    doc._add_step()
    doc.editor.value_text.setPlainText("Night comes.")
    doc._apply_step()
    moved = copy.deepcopy(doc._raw)
    moved["cutscene"].insert(0, {"steps": [{"say": "an earlier scene"}]})
    moved["cutscene"][2]["steps"].pop()                # and the line undone: nothing equal anywhere
    assert doc._rebind_find(moved) is None, "an add editor fell back into a scene that moved"


# ================================================================== A2: the shell asks
@pytest.fixture
def campaign(app, tmp_path, monkeypatch):
    """GLADE and TRAIL, each with the two-scene dispatch; GLADE's Cutscene door row selected and the
    Cutscene tab shown (the route an author takes: the tree's Cutscene row, then its door)."""
    from ff9mapkit import campaign as C
    from ff9mapkit import prefs
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    anim.set_enabled(False)
    root = tmp_path / "demo"
    root.mkdir()
    mem = [C.Member(100, 30100, "GLADE", "borrow", 11, "", "GLADE/GLADE.field.toml", False),
           C.Member(101, 30101, "TRAIL", "borrow", 11, "", "TRAIL/TRAIL.field.toml", False)]
    plan = C.CampaignPlan(name="Demo", mod_folder="M", id_base=30100, flag_base=C.FIRST_SAFE_FLAG,
                          flags_per_field=64, entry_name="GLADE", entry_entrance=0,
                          members=mem, edges=[], seams=[])
    (root / "campaign.toml").write_text(C.render_campaign_toml(plan), encoding="utf-8")
    for nm, fid in (("GLADE", 30100), ("TRAIL", 30101)):
        (root / nm).mkdir()
        (root / nm / f"{nm}.field.toml").write_text(_toml(nm, fid), encoding="utf-8")
    w = shell.Workspace(pick_palette("dark"))
    assert w.open_campaign(root / "campaign.toml")
    w._member_items["GLADE"].setExpanded(True)          # the lazy object rows
    w.tree.setCurrentItem(w._object_item("GLADE", "cutscene"))
    w.tabs.setCurrentWidget(w.cutscene_doc)
    assert w.cutscene_doc.shown_field()[0] == "GLADE"
    yield w
    w.hide()


def _type_a_line(w):
    doc = w.cutscene_doc
    doc._edit_step(0)
    doc.editor.value_text.setPlainText("First line, half-typed")
    assert doc.has_unsaved()
    return doc


def _type_a_gate(w):
    doc = w.cutscene_doc
    doc.settings_btn.setChecked(True)
    _gate_box(doc).setText("444")
    assert doc.has_unsaved()
    return doc


def _settle(app):
    for _ in range(3):
        app.processEvents()


@pytest.mark.parametrize("on_tab", ["cutscene", "editor"])
@pytest.mark.parametrize("typing", ["line", "gate"])
def test_another_field_waits_for_the_unapplied_typing(campaign, app, on_tab, typing):
    """A2: type a line, then click another field -- the Cutscene tab was fed it and the line was gone. From
    the Editor tab too: the hidden tab is fed the new field the moment it shows. The switch now waits, the
    highlight goes back to the row it came from (the Cutscene door row mounts no form, so the old
    put-back cleared the selection, and the tab was then fed NO field), and the status bar says why."""
    w = campaign
    door = w.tree.currentItem()
    doc = (_type_a_line if typing == "line" else _type_a_gate)(w)
    if on_tab == "editor":
        w.tabs.setCurrentWidget(w.editor_page)
    w.tree.setCurrentItem(w._member_items["TRAIL"])
    _settle(app)
    msg = w.statusBar().currentMessage()
    assert "Switching fields" in msg and "GLADE" in msg, msg
    assert w.tree.currentItem() is door, "the highlight did not return to the row the field was shown from"
    assert w._behavior_target() == "GLADE"
    w.tabs.setCurrentWidget(doc)
    assert doc.shown_field()[0] == "GLADE", "the Cutscene tab was fed the other field"
    assert doc.has_unsaved(), "the typing was thrown away"
    if typing == "line":
        assert doc.editor.value_text.toPlainText() == "First line, half-typed"
        doc._apply_step()
    else:
        assert _gate_box(doc).text() == "444"
        doc._apply_settings()
    w.tree.setCurrentItem(w._member_items["TRAIL"])    # applied: nothing is held any more
    _settle(app)
    assert w._behavior_target() == "TRAIL" and doc.shown_field()[0] == "TRAIL"


def test_the_field_switcher_waits_too(campaign, app):
    w = campaign
    doc = _type_a_line(w)
    w._refresh_switcher()
    it = next(w.switcher.item(i) for i in range(w.switcher.count())
              if w.switcher.item(i).data(Qt.ItemDataRole.UserRole) == "TRAIL")
    w.switcher.setCurrentItem(it)
    _settle(app)
    assert doc.shown_field()[0] == "GLADE" and doc.has_unsaved()


def test_an_undo_that_would_drop_the_typing_waits(campaign, app):
    """A2: an undo the editor cannot follow (it restores the step the editor is on) closed the editor
    and the line went with it. It waits now; an undo the typing survives still goes ahead (the
    harmless one is test_cutscenedoc's test_an_undo_that_leaves_the_edited_step_alone_keeps_the_editor)."""
    w = campaign
    doc = w.cutscene_doc
    doc._edit_step(0)
    doc.editor.value_text.setPlainText("First line, applied")
    doc._apply_step()                                  # one undo step, the editor stays on the row
    doc.editor.value_text.setPlainText("First line, applied, then more")
    n = len(w._undo_stack)
    w._undo()
    assert len(w._undo_stack) == n, "the undo ran"
    assert w._doc("GLADE").data["cutscene"][0]["steps"][0]["say"] == "First line, applied"
    assert doc.editor.scene == 0 and doc.editor.value_text.toPlainText() == "First line, applied, then more"
    assert "Undo waits" in w.statusBar().currentMessage()
    assert "Apply" in doc.editor.note.text()
    doc._close_editor()                                # the author drops it: the undo goes
    w._undo()
    assert w._doc("GLADE").data["cutscene"][0]["steps"][0]["say"] == "First line."


def test_a_redo_that_would_drop_the_typing_waits(campaign, app):
    """A2, the other direction: Redo restores a buffer too, through the same question."""
    w = campaign
    doc = w.cutscene_doc
    doc._edit_step(0)
    doc.editor.value_text.setPlainText("First line, applied")
    doc._apply_step()
    doc._close_editor()
    w._undo()                                          # "First line." again; the redo holds the apply
    doc._edit_step(0)
    doc.editor.value_text.setPlainText("First line, typed over")
    n = len(w._redo_stack)
    w._redo()
    assert len(w._redo_stack) == n, "the redo ran"
    assert w._doc("GLADE").data["cutscene"][0]["steps"][0]["say"] == "First line."
    assert doc.editor.value_text.toPlainText() == "First line, typed over"
    assert "Redo waits" in w.statusBar().currentMessage()


def test_an_undo_of_another_field_waits(campaign, app):
    """Undo lands on the field it restores (the shell selects it): a switch, so it waits as one."""
    w = campaign
    w.tree.setCurrentItem(w._member_items["TRAIL"])
    _settle(app)
    w.cutscene_doc.add_scene_btn.click()              # TRAIL's undo record
    w.tree.setCurrentItem(w._member_items["GLADE"])
    _settle(app)
    assert w.cutscene_doc.shown_field()[0] == "GLADE"
    doc = _type_a_line(w)
    n_trail = len(w._doc("TRAIL").data["cutscene"])
    w._undo()
    assert len(w._doc("TRAIL").data["cutscene"]) == n_trail, "the other field's undo ran"
    assert doc.shown_field()[0] == "GLADE" and doc.has_unsaved()


@pytest.mark.parametrize("closing", [False, True])
@pytest.mark.parametrize("answer", [False, True])
def test_a_project_switch_or_close_asks_about_the_typing(campaign, monkeypatch, closing, answer):
    """A2: Open / Close project and closing the window replaced the doc with no question about it."""
    w = campaign
    _type_a_line(w)
    monkeypatch.delenv("QT_QPA_PLATFORM")               # past the headless early-out (the platform is up)
    asked = []
    w._confirm = lambda title, text: (asked.append((title, text)), answer)[1]
    assert w._maybe_prompt_unsaved(closing=closing) is answer
    assert len(asked) == 1 and "GLADE" in asked[0][1] and "the open step" in asked[0][1], asked


def test_no_typing_no_question(campaign, monkeypatch):
    w = campaign
    w.cutscene_doc._edit_step(0)                        # open, untouched
    monkeypatch.delenv("QT_QPA_PLATFORM")
    w._confirm = lambda *a: pytest.fail("asked about a cutscene nobody typed into")
    assert w._maybe_prompt_unsaved(closing=True) is True


# ================================================================== A3: the read-only banner
_PROTECTED = "that is a bundled example -- edit a copy, or scaffold one with `ff9mapkit new`"


def test_the_banner_words(app):
    from ff9mapkit.workspace import widgets
    text = widgets.protected_words(_PROTECTED)
    assert text.startswith("Read-only: that is a bundled example,") and "cannot be saved" in text
    assert "ff9mapkit new" not in text and "New Field" in text


@pytest.fixture
def loose(app, tmp_path, monkeypatch):
    from ff9mapkit import prefs
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    w = shell.Workspace(pick_palette("dark"))
    p = tmp_path / "GLEN.field.toml"
    p.write_text(_toml("GLEN", 30998), encoding="utf-8")
    assert w.open_field(p)
    w.toml = p
    yield w
    w.hide()


@pytest.mark.parametrize("tab", ["cutscene_doc", "behavior_doc"])
def test_a_protected_field_shows_the_banner_on_the_tab(loose, monkeypatch, tab):
    """A3: the shell passes the protected reason with the field; the tab says it before any edit -- on
    the content page and (Behavior here: no [behavior] block) on the guide alike."""
    w = loose
    monkeypatch.setattr(shell, "protected_reason", lambda p: _PROTECTED if Path(p) == w.toml else None)
    doc = getattr(w, tab)
    w.tabs.setCurrentWidget(doc)
    assert doc.ro_banner.isVisibleTo(doc), f"{tab}: no banner over a protected field"
    assert "bundled example" in doc.ro_banner.text() and "cannot be saved" in doc.ro_banner.text()
    assert doc.ro_banner.accessibleName() == doc.ro_banner.text()


@pytest.mark.parametrize("tab", ["cutscene_doc", "behavior_doc"])
def test_a_writable_field_shows_no_banner_and_show_none_clears_it(loose, monkeypatch, tab):
    w = loose
    doc = getattr(w, tab)
    w.tabs.setCurrentWidget(doc)
    assert not doc.ro_banner.isVisibleTo(doc), f"{tab}: a banner over a writable field"
    doc.show_field("GLEN", w._doc("GLEN").data, w.toml, readonly_reason=_PROTECTED)
    assert doc.ro_banner.isVisibleTo(doc)
    doc.show_none()
    assert not doc.ro_banner.isVisibleTo(doc) and doc.ro_banner.text() == ""


def test_the_real_bundled_example_wears_the_banner_on_both_tabs(app, tmp_path, monkeypatch):
    """End to end over the REAL protected_reason: the shipped SHOWCASE example (read, never written)."""
    from ff9mapkit import prefs
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    showcase = _REPO / "ff9mapkit" / "examples" / "SHOWCASE" / "showcase.field.toml"
    assert protected_reason(showcase), "the bundled example is not protected any more"
    before = showcase.read_bytes()
    w = shell.Workspace(pick_palette("dark"))
    try:
        assert w.open_field(showcase)
        for tab in (w.cutscene_doc, w.behavior_doc):
            w.tabs.setCurrentWidget(tab)
            assert tab.ro_banner.isVisibleTo(tab) and "bundled example" in tab.ro_banner.text()
    finally:
        w.hide()
    assert showcase.read_bytes() == before


def test_the_docs_banner_is_a_warn_notice_above_the_page_stack(app):
    """A notice (the body rung, state-coloured), outside the stack -- so a guide page shows it too."""
    for d in (CutsceneDoc(pick_palette("dark")), BehaviorDoc(pick_palette("dark"))):
        b = d.ro_banner
        assert b.property("role") == "notice" and b.property("state") == "warn"
        assert d._stack.parentWidget() is not d and b.parentWidget() is d
        assert d.layout().indexOf(b) == 0
        d.instruments.setParent(None)
