"""Form fences, batch 6 (GUI audit): the item-and-count box and the file Browse.

* D1 -- a chest's ``item`` is shown in EVERY shape the build accepts (a bare name or id, ``[item]``,
  ``[item, n]``, and a sibling ``count``), so the Chest form never mounts empty; a value no widget can
  show mounts a page that says why; a save of the folded box leaves no stale ``count`` behind.
* D2 -- Browse on an item-and-count box searches for the ITEM and keeps the count, in both pickers
  (the Workspace's ``forms_qt.build_form`` and the tk editor's ``_pick_catalog``).
* D3 -- a file Browse opens beside the field.toml and writes a path relative to it when the file is in
  the project (the build reads every file field there).

Offscreen and behaviour-only (no width claim). Every file lives under ``tmp_path``; the prefs store is
the root conftest's per-test pin plus ``prefs._path`` below; no dialog opens (the file dialog and the
catalog picker are answered through their seams); nothing reads the real install.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import (QApplication, QFormLayout, QLabel, QLineEdit,   # noqa: E402
                               QPushButton)

from ff9mapkit import build, items, prefs                                      # noqa: E402
from ff9mapkit.editor import forms                                             # noqa: E402
from ff9mapkit.editor.theme import pick_palette                                # noqa: E402
from ff9mapkit.workspace import anim, forms_qt, shell                          # noqa: E402

_M = "T"                                              # open_field keys the member by its [field] NAME
_HEAD = '[field]\nname = "T"\nid = 30999\narea = 11\n\n[music]\nsong = 9\n\n'
_ITEM = "Reward item (id/name, count)"               # the chest form's item box (its accessible name)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def pal():
    return pick_palette("dark")


def _field(tmp_path, chest: str) -> Path:
    p = tmp_path / "proj" / "T.field.toml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(_HEAD + "[[chest]]\npos = [0, 80]\nflag = 8712\n" + chest, encoding="utf-8")
    return p


@pytest.fixture
def make_win(app, tmp_path, monkeypatch, qt_drain):
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    anim.set_enabled(False)
    made = []

    def _make(chest='item = ["Potion", 1]\n'):
        w = shell.Workspace(pick_palette("dark"))
        w._songs_warmed = True                        # the Music form's song-manifest warm-up reads the install
        p = _field(tmp_path, chest)
        assert w.open_field(str(p))
        w.tabs.setCurrentWidget(w.editor_page)
        made.append(w)
        return w, p

    yield _make
    for w in made:
        w.close()
    qt_drain()


def _pump(app, n=6):
    for _ in range(n):
        app.processEvents()


def _select(win, app, key):
    """Select a tree row the way the shipped jumps do (group header first, so its children exist)."""
    win._goto_tree_section(_M, key.split(":")[0])
    win._select_object(_M, key)
    _pump(app)


def _mounted_forms(win):
    lay = win.doc_host_lay
    return [lay.itemAt(i).widget() for i in range(lay.count())
            if lay.itemAt(i).widget() is not None and isinstance(lay.itemAt(i).widget().layout(), QFormLayout)]


def _input(host, label) -> QLineEdit:
    return next(w for w in host.findChildren(QLineEdit) if w.accessibleName() == label)


def _button(host, name) -> QPushButton:
    return next(b for b in host.findChildren(QPushButton) if b.accessibleName() == name or b.text() == name)


# ============================================================ D1: every shape the build accepts
@pytest.mark.parametrize("entity, shown", [
    ({"item": "Potion"}, "Potion, 1"),                            # the audit's trigger: a bare name
    ({"item": "Potion", "count": 5}, "Potion, 5"),                # ...with the sibling count the build reads
    ({"item": 236}, "236, 1"),                                    # a bare id
    ({"item": 236, "count": 3}, "236, 3"),
    ({"item": ["Potion"], "count": 4}, "Potion, 4"),              # a one-element list falls back to `count`
    ({"item": ["Potion", 3]}, "Potion, 3"),
    ({"item": ["Potion", 3], "count": 9}, "Potion, 3"),           # the list's own count wins, as in the build
    ({"item": "Potion", "count": 5.0}, "Potion, 5"),              # TOML 5.0: the build's int() takes it
])
def test_the_chest_item_box_shows_what_the_build_reads(entity, shown):
    vals = forms.entity_to_values(forms.CHEST_SPEC, entity)
    assert vals["item"] == shown
    item, count = forms.parse_itemcount(vals["item"])
    it = entity["item"]
    assert items.resolve(item) == items.resolve(it[0] if isinstance(it, list) else it)
    assert count == build._chest_item_count(entity), "the box says a count the chest does not hold"


def test_a_choice_option_has_no_sibling_count_to_fold():
    """Only the chest's build reads a sibling `count`; an option's give_item never did."""
    assert forms.entity_to_values(forms.CHOICE_OPTION_SPEC,
                                  {"text": "Yes", "give_item": "Potion", "count": 5})["give_item"] == "Potion, 1"
    assert "count" in forms.owned_keys(forms.CHEST_SPEC)
    assert "count" not in forms.owned_keys(forms.CHOICE_OPTION_SPEC)


@pytest.mark.parametrize("bad", [{"a": 1}, True, [{"a": 1}, 2], 1.5])
def test_an_item_no_box_can_show_raises_one_error_naming_the_field(bad):
    """The parser takes ANY text as a name, so showing a table verbatim would save garbage back."""
    with pytest.raises(ValueError, match="Reward item"):
        forms.entity_to_values(forms.CHEST_SPEC, {"item": bad})


def test_a_scalar_chest_item_mounts_its_form_with_the_count(make_win, app):
    win, _p = make_win('item = "Potion"\ncount = 5\n')
    _select(win, app, "chest:0")
    found = _mounted_forms(win)
    assert len(found) == 1, "the Chest form did not mount"
    assert _input(found[0], _ITEM).text() == "Potion, 5"


def test_saving_the_folded_box_leaves_no_stale_count(make_win, app):
    win, p = make_win('item = "Potion"\ncount = 5\n')
    _select(win, app, "chest:0")
    _input(_mounted_forms(win)[0], _ITEM).setText("Ether, 2")
    _pump(app)
    win._save()
    row = win._docs[_M].data["chest"][0]
    assert row["item"] == ["Ether", 2]
    assert "count" not in row, "the old sibling count stayed beside the folded list"
    assert "count" not in p.read_text(encoding="utf-8")


def test_leaving_the_form_folds_without_a_stale_count(make_win, app):
    """Most edits land through the fold (navigate away / Check / F9), not Save."""
    win, _p = make_win('item = "Potion"\ncount = 5\n')
    _select(win, app, "chest:0")
    _input(_mounted_forms(win)[0], _ITEM).setText("Ether, 2")
    _pump(app)
    assert win._commit_active()
    row = win._docs[_M].data["chest"][0]
    assert row["item"] == ["Ether", 2] and "count" not in row


def test_an_unviewed_folded_chest_is_not_rewritten(make_win, app):
    """Selecting the chest and leaving it untouched must not rewrite it (or mark the field dirty)."""
    win, _p = make_win('item = "Potion"\ncount = 5\n')
    _select(win, app, "chest:0")
    assert win._commit_active()
    assert win._docs[_M].data["chest"][0] == {"pos": [0, 80], "flag": 8712, "item": "Potion", "count": 5}
    assert _M not in win._dirty_members()


def test_an_unshowable_value_mounts_a_page_that_says_why(make_win, app):
    win, p = make_win("item = { a = 1 }\n")
    _select(win, app, "chest:0")
    assert _mounted_forms(win) == [], "a form was built around a value it cannot show"
    note = win.doc_host.findChild(QLabel, "unshowableForm")
    assert note is not None and not note.isHidden(), "the page said nothing about why there is no form"
    assert "Reward item" in note.text() and p.name in note.text()
    assert win._save_ctx is None and win._active_save is None, "Ctrl-S would write a form that is not there"
    opened = []
    win._open_member_toml = lambda m: opened.append(m)            # the instance seam: no editor launches
    _button(win.doc_host, "Open the .toml").click()
    assert opened == [_M]


# ============================================================ D2: Browse on an item-and-count box
def test_pick_query_and_merge_pick():
    I = forms.ITEMCOUNT
    assert forms.pick_query(I, " Potion, 5 ") == "Potion"
    assert forms.pick_query(I, "") == ""
    assert forms.merge_pick(I, "Potion, 5", "Ether") == "Ether, 5"
    assert forms.merge_pick(I, "Potion", "Ether") == "Ether"
    assert forms.merge_pick(I, "", "Ether") == "Ether"
    assert forms.pick_query(forms.FLAGREF, "boss, dead") == "boss, dead"      # other kinds: whole text
    assert forms.merge_pick(forms.FLAGREF, "boss, dead", "got_sword") == "got_sword"


@pytest.mark.parametrize("spec, key, label", [
    (forms.CHEST_SPEC, "item", _ITEM),
    (forms.CHOICE_OPTION_SPEC, "give_item", "Give item"),
])
def test_the_workspace_browse_searches_the_item_and_keeps_the_count(app, pal, spec, key, label):
    asked = []

    def pick(catalog, current, want_id=False, **kw):
        asked.append((catalog, current))
        return "Ether"

    w, getters = forms_qt.build_form(spec, {key: "Potion, 5"}, pal, pick=pick)
    _button(w, f"Browse {label}").click()
    assert asked == [("item", "Potion")], f"the picker searched for {asked}"
    assert getters[key]() == "Ether, 5", "the pick replaced the count"


def test_the_tk_browse_searches_the_item_and_keeps_the_count(monkeypatch):
    pytest.importorskip("tkinter")
    from ff9mapkit.editor import app as tkapp
    asked = []

    def pick(root, *, kinds, title, initial, campaign_context, want_id):
        asked.append((kinds, initial))
        return "Ether"

    monkeypatch.setattr(tkapp.picker, "pick", pick)

    class _Var:
        def __init__(self, v):
            self.v = v

        def get(self):
            return self.v

        def set(self, v):
            self.v = v

    class _Ed:
        root = None
        campaign_plan = None

    field = next(f for f in forms.CHEST_SPEC if f.key == "item")
    var = _Var("Potion, 5")
    tkapp.EditorApp._pick_catalog(_Ed(), field, var)
    assert asked == [(["item"], "Potion")]
    assert var.get() == "Ether, 5"


# ============================================================ D3: a file Browse
# Verified by reading the build: each of these is read RELATIVE TO THE FIELD.TOML'S FOLDER
# (FieldProject.base_dir) -- content.music.mint_field_theme, content.portrait.load_portrait /
# content.renamescreen.background, and build.py's [[playable]] anim_edits step. A new file field must
# be checked the same way before it joins this list: relative paths only work where the build agrees.
_FILE_FIELDS = {("MUSIC_SPEC", "file"), ("PLAYABLE_SPEC", "anim_edits"), ("PLAYABLE_SPEC", "portrait")}


def test_every_file_field_is_one_the_build_reads_beside_the_toml():
    have = {(name, f.key) for name in dir(forms) if name.endswith("_SPEC")
            and isinstance(getattr(forms, name), list)
            for f in getattr(forms, name) if getattr(f, "file", None)}
    assert have == _FILE_FIELDS


def test_the_build_reads_music_and_portrait_files_beside_the_toml(tmp_path):
    from ff9mapkit.content import music, portrait
    with pytest.raises(FileNotFoundError, match=re.escape(str(tmp_path / "theme.ogg"))):
        music.mint_field_theme({"file": "theme.ogg"}, tmp_path, tmp_path / "mod")
    with pytest.raises(portrait.PortraitError) as e:
        portrait.load_portrait("face.png", base_dir=tmp_path)
    assert str(tmp_path / "face.png") in str(e.value)


def test_file_ref_is_relative_inside_the_project_and_absolute_outside(tmp_path):
    proj = tmp_path / "proj"
    (proj / "music").mkdir(parents=True)
    inside = proj / "music" / "theme.ogg"
    outside = tmp_path / "elsewhere" / "theme.ogg"
    assert forms.file_ref(str(inside), proj) == "music/theme.ogg"
    assert forms.file_ref(str(proj / "t.ogg"), proj) == "t.ogg"
    assert forms.file_ref(str(outside), proj) == str(outside)
    assert forms.file_ref(str(inside), None) == str(inside)        # no file yet: as picked
    assert forms.file_ref("", proj) == ""


def test_file_dialog_start_is_beside_the_toml(tmp_path):
    proj = tmp_path / "proj"
    (proj / "music").mkdir(parents=True)
    (proj / "music" / "theme.ogg").write_bytes(b"x")
    assert forms.file_dialog_start("", proj) == str(proj)
    assert forms.file_dialog_start("music/theme.ogg", proj) == str(proj.absolute() / "music" / "theme.ogg")
    assert forms.file_dialog_start("music/gone.ogg", proj) == str(proj.absolute() / "music")
    assert forms.file_dialog_start("", None) == ""
    assert forms.file_dialog_start("theme.ogg", None) == "", "a relative path with no toml is not a place"


def _answer_file_dialog(monkeypatch, path):
    asked = []
    monkeypatch.setattr(forms_qt, "_ask_open_file",
                        lambda parent, title, start, filt: (asked.append(start), str(path))[1])
    return asked


def test_the_file_browse_starts_beside_the_toml_and_writes_a_relative_path(app, pal, tmp_path, monkeypatch):
    proj = tmp_path / "proj"
    (proj / "music").mkdir(parents=True)
    asked = _answer_file_dialog(monkeypatch, proj / "music" / "theme.ogg")
    w, getters = forms_qt.build_form(forms.MUSIC_SPEC, {}, pal, base_dir=proj)
    _button(w, "Browse File (custom track)").click()
    assert asked == [str(proj)], "the dialog opened somewhere other than the toml's folder"
    assert getters["file"]() == "music/theme.ogg"


def test_a_file_outside_the_project_keeps_its_absolute_path(app, pal, tmp_path, monkeypatch):
    proj = tmp_path / "proj"
    proj.mkdir()
    outside = tmp_path / "elsewhere" / "theme.ogg"
    _answer_file_dialog(monkeypatch, outside)
    w, getters = forms_qt.build_form(forms.MUSIC_SPEC, {}, pal, base_dir=proj)
    _button(w, "Browse File (custom track)").click()
    assert getters["file"]() == str(outside)


def test_the_editor_page_hands_the_toml_folder_to_the_file_browse(make_win, app, monkeypatch):
    """The call site: a mechanism no mounted form is given is not a fix."""
    win, p = make_win()
    asked = _answer_file_dialog(monkeypatch, p.parent / "music" / "theme.ogg")
    _select(win, app, "music")
    form = _mounted_forms(win)
    assert len(form) == 1, "the Music form did not mount"
    _button(form[0], "Browse File (custom track)").click()
    assert asked == [str(p.parent)]
    assert _input(form[0], "File (custom track)").text() == "music/theme.ogg"
