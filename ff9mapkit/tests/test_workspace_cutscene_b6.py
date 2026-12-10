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
def _no_real_install(tmp_path, monkeypatch):
    """A Workspace looks for the game while it builds (Build's deployed list, Co-op's status, the health
    probe): every lookup lands on an EMPTY tmp game folder, never the developer's install. The folder is
    made first (find_game_path trusts a path only when it exists) and the fall-through is closed."""
    from ff9mapkit import config
    game = tmp_path / "game"
    game.mkdir()
    monkeypatch.setenv("FF9_GAME_PATH", str(game))
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, probe, lambda: [])
    return game


def test_the_suite_never_reaches_the_real_install(_no_real_install):
    from ff9mapkit import config
    assert config.find_game_path(None) == _no_real_install.resolve()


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
    assert "Apply" in note and "Close" in note, note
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
def _campaign_root(tmp_path, folder="demo", name="Demo"):
    """A two-member campaign (GLADE the entry, TRAIL) under ``tmp_path/folder``; its campaign.toml."""
    from ff9mapkit import campaign as C
    root = tmp_path / folder
    root.mkdir()
    mem = [C.Member(100, 30100, "GLADE", "borrow", 11, "", "GLADE/GLADE.field.toml", False),
           C.Member(101, 30101, "TRAIL", "borrow", 11, "", "TRAIL/TRAIL.field.toml", False)]
    plan = C.CampaignPlan(name=name, mod_folder="M", id_base=30100, flag_base=C.FIRST_SAFE_FLAG,
                          flags_per_field=64, entry_name="GLADE", entry_entrance=0,
                          members=mem, edges=[], seams=[])
    (root / "campaign.toml").write_text(C.render_campaign_toml(plan), encoding="utf-8")
    for nm, fid in (("GLADE", 30100), ("TRAIL", 30101)):
        (root / nm).mkdir()
        (root / nm / f"{nm}.field.toml").write_text(_toml(nm, fid), encoding="utf-8")
    return root / "campaign.toml"


@pytest.fixture
def campaign(app, tmp_path, monkeypatch):
    """GLADE and TRAIL, each with the two-scene dispatch; GLADE's Cutscene door row selected and the
    Cutscene tab shown (the route an author takes: the tree's Cutscene row, then its door)."""
    from ff9mapkit import prefs
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    anim.set_enabled(False)
    path = _campaign_root(tmp_path)
    w = shell.Workspace(pick_palette("dark"))
    assert w.open_campaign(path)
    w._b6_campaign = path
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


# ================================================================== the adversarial review's findings
# --- 1: a dirty settings card must not outlive its scenes (the 'noscene' wedge)
def test_a_dirty_card_closes_when_its_scenes_are_gone(doc, tmp_path):
    """The card's typing survived into the "no scene" guide with no way to reach it: has_unsaved() stayed
    True, so every field switch, the guide's own "Add a scene" and Undo waited for good. A guide page
    shows no scene, so the card closes (the scene its typing was for is gone)."""
    raw, p = _fed(doc, tmp_path)
    doc.rail.setCurrentRow(1)
    doc.settings_btn.setChecked(True)
    _gate_box(doc).setText("444")
    bare = copy.deepcopy(raw)
    bare.pop("cutscene")
    doc.show_field("GLEN", bare, p)                    # a reload from disk: the file lost its scenes
    assert doc._stack.currentWidget() is doc._guide_page
    assert not doc.settings_btn.isChecked() and not doc.has_unsaved(), "the card's typing wedged the tab"
    doc._add_scene()                                   # the guide's own door goes
    assert len(doc._raw["cutscene"]) == 1


def test_removing_the_last_scene_under_a_dirty_card_frees_the_shell(campaign, app):
    """The review's route: a gate typed, then the Editor's Cutscene door "Remove" twice (consented), then
    back on the Cutscene tab -- a field switch and "Add a scene" must both go through."""
    w = campaign
    doc = w.cutscene_doc
    doc.rail.setCurrentRow(1)
    _type_a_gate(w)
    w.tabs.setCurrentWidget(w.editor_page)
    w._confirm = lambda *a: True
    w._delete_object("GLADE", "cutscene", single=True)
    w._delete_object("GLADE", "cutscene", single=True)
    assert "cutscene" not in w._doc("GLADE").data
    w.tabs.setCurrentWidget(doc)
    assert doc._guide_state == "noscene" and not doc.has_unsaved()
    doc._add_scene()
    assert len(w._doc("GLADE").data["cutscene"]) == 1, "the guide's Add a scene waited"
    w.tree.setCurrentItem(w._member_items["TRAIL"])
    _settle(app)
    assert w._behavior_target() == "TRAIL" and doc.shown_field()[0] == "TRAIL"


# --- 2: a feed of no field (a cleared selection) is a switch too
@pytest.mark.parametrize("typing", ["line", "gate"])
def test_a_cleared_selection_does_not_feed_the_tab_away_from_its_typing(campaign, app, typing):
    """A Ctrl+click on the selected row clears the selection; _on_select returns early on it, and the next
    feed (the tab shown again) had no field and called show_none -- the typing went without a word. The
    guard is spent at the feed: the tab keeps its field and the highlight comes back."""
    w = campaign
    door = w.tree.currentItem()
    doc = (_type_a_line if typing == "line" else _type_a_gate)(w)
    w.tree.clearSelection()                            # what Ctrl+click on the selected row leaves
    _settle(app)
    assert w.tree.selectedItems() == []
    w.tabs.setCurrentWidget(w.editor_page)
    w.tabs.setCurrentWidget(doc)                       # re-fed on show
    _settle(app)
    assert doc.shown_field()[0] == "GLADE" and doc.has_unsaved(), "the cleared selection fed the typing away"
    assert w.tree.selectedItems() == [door], "the highlight did not come back to the row it was shown from"
    assert "waits" in w.statusBar().currentMessage()


# --- 3: a caller that selects, then acts, must stop when the switch was refused
def test_place_content_on_another_field_waits_and_arms_nothing(campaign, app):
    """'Place content on this field' selected TRAIL (refused), then switched to the Editor, armed Place and
    overwrote the refusal with "click TRAIL's art" over GLADE's room -- the next drop landed in GLADE."""
    w = campaign
    doc = _type_a_line(w)
    assert w.editor_room.tools.current() != "place"
    w.open_place_for_member("TRAIL")
    _settle(app)
    assert w._behavior_target() == "GLADE"
    assert w.tabs.currentWidget() is doc, "Place opened on the field still shown"
    assert w.editor_room.tools.current() != "place", "Place was armed on the wrong field"
    assert "Switching fields waits" in w.statusBar().currentMessage(), w.statusBar().currentMessage()


def test_a_palette_jump_to_another_field_opens_nothing(campaign, app):
    w = campaign
    doc = _type_a_line(w)
    w._goto_tree(w._member_items["TRAIL"])             # Ctrl-K: select, then "open" (the Editor tab)
    _settle(app)
    assert w._behavior_target() == "GLADE"
    assert w.tabs.currentWidget() is doc, "the jump opened the Editor on the field still shown"


def test_adding_a_field_while_typing_says_why_it_is_not_open(campaign, app):
    """The new member was made but not selected, and "Added NEWROOM" erased the reason at once."""
    w = campaign
    doc = _type_a_line(w)
    m = w._add_field_to_campaign("NEWROOM")
    assert m is not None and "NEWROOM" in w.member_paths
    assert w._behavior_target() == "GLADE" and doc.has_unsaved()
    msg = w.statusBar().currentMessage()
    assert "Added NEWROOM" in msg and "not open yet" in msg and "Cutscene tab" in msg, msg


# --- 4 / 5: the settings card's refusal is seen, and a clean card carries no stale refusal
def _long_toml(n=40):
    steps = ",\n".join(f'  {{ say = "Line {i}." }}' for i in range(n))
    return ('[field]\nid = 30997\nname = "LONG"\narea = 11\n\n[camera]\nborrow = "c.bgx"\n\n'
            f'[player]\nspawn = [0, 0]\n\n[[cutscene]]\nrequires_scenario = 100\nsteps = [\n{steps},\n]\n\n'
            '[[cutscene]]\nrequires_scenario = 300\nsteps = [ { wait = 30 } ]\n')


def test_the_settings_refusal_scrolls_its_words_into_view(doc, app, tmp_path):
    """In a long scene the card sits far above the ladder's scroll: a refused rail click snapped back and
    nothing visible said why. The refusal reveals its note, as the step editor's does."""
    from PySide6.QtCore import QPoint
    p = tmp_path / "LONG.field.toml"
    p.write_text(_long_toml(), encoding="utf-8")
    doc.resize(900, 560)
    doc.show()
    doc.show_field("LONG", tomllib.loads(p.read_text(encoding="utf-8")), p)
    doc.settings_btn.setChecked(True)
    _settle(app)
    _gate_box(doc).setText("444")
    vp = doc._lscroll.viewport()
    sb = doc._lscroll.verticalScrollBar()
    sb.setValue(sb.maximum())
    _settle(app)

    def note_top():
        return doc.settings_note.mapTo(vp, QPoint(0, 0)).y()

    doc.rail.setCurrentRow(1)
    assert doc._scene == 0, "the rail click went through"
    assert note_top() < 0, "the scenario did not scroll the card away (the probe proves nothing)"
    _settle(app)
    top = note_top()
    assert 0 <= top and top + doc.settings_note.height() <= vp.height(), (top, vp.height())


def test_a_no_op_apply_clears_the_refusal_note(doc, tmp_path):
    """'0100' parses to the gate the card was built from, so Apply keeps the form: the refusal's words
    stayed up, in error, over a clean card."""
    _fed(doc, tmp_path)
    doc.settings_btn.setChecked(True)
    _gate_box(doc).setText("0100")
    doc.rail.setCurrentRow(1)                          # refused: the note says so
    assert doc._scene == 0 and "not applied" in doc.settings_note.text()
    form = doc._settings_getters
    doc._apply_settings()
    assert doc._settings_getters is form, "the form was rebuilt -- this test's premise is gone"
    assert doc.settings_note.text() == "" and doc.settings_note.property("state") == ""


def test_an_apply_that_keeps_the_form_leaves_the_card_clean(doc, tmp_path):
    """The Apply re-snapshot is load-bearing: without it a value that normalises to what the card was
    built from ('0100' over 100) read as typing for good, and every rail click was refused."""
    _fed(doc, tmp_path)
    doc.settings_btn.setChecked(True)
    _gate_box(doc).setText("0100")
    form = doc._settings_getters
    doc._apply_settings()
    assert doc._settings_getters is form, "the form was rebuilt -- this test's premise is gone"
    assert doc._raw["cutscene"][0]["requires_scenario"] == 100
    assert not doc.has_unsaved(), "an applied card still reads as typing"
    doc.rail.setCurrentRow(1)
    assert doc._scene == 1, "the rail is held by a clean card"


# --- 6: an add editor keeps its place when a line ABOVE its landing row is undone
def test_an_undone_line_above_the_landing_row_moves_the_row_with_it(doc, tmp_path):
    """Select row 0, + Step (lands at 1), Apply 'Night comes.' (lands at 2 now), type the next, then undo:
    the landing row stayed 2 and the line went in after the wait, not between the two lines it sat between."""
    raw, p = _fed(doc, tmp_path)
    doc.rail.setCurrentRow(1)
    doc._on_step_select(0)
    doc._add_step()
    assert doc.editor.insert_at == 1
    before = copy.deepcopy(doc._raw)
    doc.editor.value_text.setPlainText("Night comes.")
    doc._apply_step()
    assert doc.editor.insert_at == 2
    doc.editor.value_text.setPlainText("The wind rises.")
    doc.show_field("GLEN", before, p)                  # the undo: the line above the landing row gone
    assert doc.editor.insert_at == 1, "the landing row did not follow its rows"
    assert "lands at row 1" in doc.editor.title.text()
    doc._apply_step()
    assert [s.get("say") for s in doc._raw["cutscene"][1]["steps"]] == [
        "Dusk falls over the glen.", "The wind rises.", None]


@pytest.mark.parametrize("old, new, at, want", [
    (["a", "x", "w"], ["a", "w"], 2, 1),               # a line above the landing row undone
    (["a", "w"], ["a", "x", "w"], 2, 3),               # ...and redone
    (["a", "x", "w"], ["a", "w"], 1, 1),               # undone AT the landing row: it stays
    (["d", "w", "n"], ["d", "w"], 3, 2),               # the last line undone: where the rows end
    (["a", "b", "c"], ["a", "b", "c"], 2, 2),          # nothing moved
    (["a", "b", "c", "d"], ["a", "z", "d"], 2, 2),     # inside a rewritten stretch: clamped to it
    (["a", "b"], [], 2, 0),
])
def test_the_landing_row_rule(old, new, at, want):
    from ff9mapkit.workspace.cutscenedoc import _landing_row
    assert _landing_row(old, new, at) == want


# --- 8 / 12: a project switch drops the typing it asked about -- a REOPEN included
@pytest.mark.parametrize("which", ["the same campaign", "another campaign"])
def test_a_project_switch_drops_the_typing_it_asked_about(campaign, app, tmp_path, monkeypatch, which):
    """Reopening the campaign the tab still showed brought the typing back (a path test could not tell
    the reopen from the project still open): the new entry's selection was refused, and an Apply went into
    a buffer no Save writes. The switch now clears the tab once the question is answered."""
    w = campaign
    w.tree.setCurrentItem(w._member_items["TRAIL"])
    _settle(app)
    doc = _type_a_line(w)                              # on TRAIL, not the entry
    target = w._b6_campaign if which == "the same campaign" else _campaign_root(tmp_path, "other", "Other")
    monkeypatch.delenv("QT_QPA_PLATFORM")              # past the headless early-out: the question is asked
    asked = []
    w._confirm = lambda title, text: (asked.append(title), True)[1]
    assert w.open_campaign(target)
    assert asked == ["Discard the unapplied cutscene changes?"], asked
    assert w._behavior_target() == "GLADE", "the opened campaign's entry was refused"
    assert not doc.has_unsaved(), "the typing the author agreed to lose came back"
    w.tabs.setCurrentWidget(doc)
    assert doc.shown_field()[0] == "GLADE" and doc._raw is w._doc("GLADE").data


def test_a_row_of_the_same_field_still_opens_while_typing(campaign, app):
    """The guard holds only ANOTHER field: a row of the field shown is no switch."""
    w = campaign
    doc = _type_a_line(w)
    w.statusBar().clearMessage()
    npc = w._object_item("GLADE", "npc:0")
    assert npc is not None
    w.tree.setCurrentItem(npc)
    _settle(app)
    assert w.tree.currentItem() is npc, "a row of the same field was refused"
    assert "waits" not in w.statusBar().currentMessage()
    assert doc.shown_field()[0] == "GLADE" and doc.has_unsaved()


# --- 9 / 11 / 13: undo with typing held -- refused when it drops it, run when it does not
def test_an_undo_that_would_rebuild_a_dirty_settings_card_waits(campaign, app):
    """The settings half of drops_unsaved: Apply a gate, type another, Ctrl+Z -- the undo restores the
    gate the card shows, so it would rebuild the card and drop the typing."""
    w = campaign
    doc = _type_a_gate(w)                              # scene 0, gate 444 typed over 100
    _gate_box(doc).setText("120")
    doc._apply_settings()                              # one undo step (the Cutscene tab's)
    _gate_box(doc).setText("444")
    assert doc.has_unsaved()
    n = len(w._undo_stack)
    w._undo()
    assert len(w._undo_stack) == n, "the undo ran"
    assert w._doc("GLADE").data["cutscene"][0]["requires_scenario"] == 120
    assert _gate_box(doc).text() == "444" and doc.has_unsaved()
    assert "Undo waits" in w.statusBar().currentMessage()


def _edit_elsewhere(w):
    """A real checkpointed edit OFF the Cutscene tab (a Behavior-tab marker): an undo the typing survives."""
    w._doc("GLADE").data.setdefault("marker", []).append({"name": "well", "pos": [-100, -100]})
    w._on_behavior_edit("GLADE", "add a marker")


@pytest.mark.parametrize("typing", ["line", "gate"])
def test_a_harmless_undo_runs_and_the_typing_survives_it(campaign, app, typing):
    """The undo must RUN (the marker is gone), not merely leave the typing alone: a guard that refused
    every same-field undo passed the old evidence."""
    w = campaign
    doc = (_type_a_line if typing == "line" else _type_a_gate)(w)
    _edit_elsewhere(w)
    w.tabs.setCurrentWidget(doc)
    w._undo()
    assert "marker" not in w._doc("GLADE").data, "a harmless undo waited"
    w.tabs.setCurrentWidget(doc)
    assert doc._raw is w._doc("GLADE").data and doc.has_unsaved()
    if typing == "line":
        assert doc.editor.value_text.toPlainText() == "First line, half-typed"
    else:
        assert _gate_box(doc).text() == "444"


def test_an_editor_tree_undo_of_another_scene_leaves_a_dirty_card_alone(campaign, app):
    """Only a Cutscene-tab edit's undo moves the tab's scene (follow_history). An Editor-tree edit of
    scene 0, undone while the card on scene 1 holds typing, leaves scene 1 and its card as they are -- it
    was refused because the doc judged it as if it would land on scene 0."""
    w = campaign
    doc = w.cutscene_doc
    doc.rail.setCurrentRow(1)
    _type_a_gate(w)
    w._checkpoint("GLADE", "seed", "cutscene")         # a baseline (no step if there already is one)
    w._doc("GLADE").data["cutscene"][0]["requires_scenario"] = 150
    w._checkpoint("GLADE", "edit cutscene", "cutscene")   # the Editor TREE's token, not the tab's
    n = len(w._undo_stack)
    w._undo()
    assert len(w._undo_stack) == n - 1, "a harmless undo waited"
    assert w._doc("GLADE").data["cutscene"][0]["requires_scenario"] == 100
    w.tabs.setCurrentWidget(doc)
    assert doc._scene == 1 and _gate_box(doc).text() == "444" and doc.has_unsaved()


@pytest.fixture
def unshowable_scene(monkeypatch):
    """Scene #1 holds a value no form box can show (a hand-written ``set_flags`` row with no ``flag``; the build
    refuses it too). Requested BEFORE ``campaign``, so the fields it writes carry it."""
    import sys
    monkeypatch.setattr(sys.modules[__name__], "_SCENES", _SCENES.replace(
        "requires_scenario = 300\n", "requires_scenario = 300\nset_flags = [{ name = \"x\" }]\n"))


def test_an_undo_into_a_scene_no_form_can_show_waits_and_says_why(unshowable_scene, campaign, app):
    """Remove scene #1 (no card open), then type a gate on scene #0 and Ctrl+Z: the undo brings back the scene a
    form cannot show, and asking whether the card survives it raised that form's ValueError out of the Undo slot
    -- under pythonw, Undo then did nothing and said nothing while the card held typing. It waits now, and says
    why, as any undo that would rebuild the card does."""
    w = campaign
    doc = w.cutscene_doc
    doc.rail.setCurrentRow(1)
    doc.del_scene_btn.click()                          # the Cutscene tab's own undo step
    assert len(w._doc("GLADE").data["cutscene"]) == 1
    n = len(w._undo_stack)
    doc = _type_a_gate(w)                              # scene #0, gate 444 typed over 100
    w._undo()
    assert len(w._undo_stack) == n, "the undo ran over the typing"
    assert len(w._doc("GLADE").data["cutscene"]) == 1
    assert _gate_box(doc).text() == "444" and doc.has_unsaved()
    assert "Undo waits" in w.statusBar().currentMessage()
    doc.settings_btn.setChecked(False)                 # the author drops the typing: the undo goes
    w._undo()
    assert len(w._doc("GLADE").data["cutscene"]) == 2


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
    said = "nothing here can change it" if tab == "cutscene_doc" else "cannot be saved"   # (the Cutscene
    assert "bundled example" in doc.ro_banner.text() and said in doc.ro_banner.text()    # tab's tools are off)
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
        top = getattr(d, "ro_bar", b)                  # (the Cutscene tab's sits in a row with its Copy button)
        assert d._stack.parentWidget() is not d and top.parentWidget() is d and top.isAncestorOf(b) | (top is b)
        assert d.layout().indexOf(top) == 0
        d.instruments.setParent(None)
