"""Form fences, batch 6 (GUI audit): the item-and-count box and the file Browse.

* D1 -- a chest's ``item`` is shown in EVERY shape the build accepts (a bare name or id, ``[item]``,
  ``[item, n]``, and a sibling ``count``), so the Chest form never mounts empty; a value no widget can
  show mounts a page that says why; a save of the folded box leaves no stale ``count`` behind.
* D2 -- Browse on an item-and-count box searches for the ITEM and keeps the count, in both pickers
  (the Workspace's ``forms_qt.build_form`` and the tk editor's ``_pick_catalog``).
* D3 -- a file Browse opens beside the field.toml and writes a path relative to it when the file is in
  the project (the build reads every file field there).

Review round (the adversarial pass over the lane's first cut):

* an ``inf`` coordinate (``pos = [inf, 80]``) is a value no box can show too -- it escaped as an
  OverflowError and mounted the empty page D1 set out to remove;
* an ``[[event]]``'s ``give_item`` is an item-and-count box (the build resolves a NAME there), and the
  "cannot show" page no longer calls a value wrong that the build takes;
* a count the build reads with ``int()`` (``5.5``, ``true``) shows as that number, so it never blocks
  an edit to another field of the chest;
* every compare and every mount on the Editor page survives such a value -- the Choice header, each
  option, the resync after another tab's edit, the baseline dot, the navigate-away fold;
* a campaign member's file Browse writes ``../`` for a file the campaign shares.

Merged-batch review: a bare item (``give_item = "Potion"``) is shown only where the build takes one -- the
chest's ``item``. An event's or a choice option's is a value the form cannot show (Check refuses it), never a
``"Potion, 1"`` box that an unrelated edit folds back as a gift.

Offscreen and behaviour-only (no width claim). Every file lives under ``tmp_path``; the prefs store is
the root conftest's per-test pin plus ``prefs._path`` below; no dialog opens (the file dialog and the
catalog picker are answered through their seams); the install lookup answers "no game" for every test
here (``_no_real_install``, fenced by ``test_no_test_here_finds_the_real_install``).

Three tests are PREMISE PINS, not fences: they pin facts about the build that the D3 fix stands on
(``test_every_file_field_is_one_the_build_reads_beside_the_toml``,
``test_the_build_reads_music_and_portrait_files_beside_the_toml`` and
``test_the_build_reads_a_shared_file_above_the_member``) and pass with or without any fix.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import QEvent                                              # noqa: E402
from PySide6.QtWidgets import (QApplication, QFormLayout, QLabel, QLineEdit,   # noqa: E402
                               QPushButton)

from ff9mapkit import build, campaign, config, flags, items, prefs            # noqa: E402
from ff9mapkit.editor import forms                                             # noqa: E402
from ff9mapkit.editor.theme import pick_palette                                # noqa: E402
from ff9mapkit.workspace import anim, forms_qt, shell                          # noqa: E402

_M = "T"                                              # open_field keys the member by its [field] NAME
_HEAD = '[field]\nname = "T"\nid = 30999\narea = 11\n\n[music]\nsong = 9\n\n'
_ITEM = "Reward item (id/name, count)"               # the chest form's item box (its accessible name)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_real_install(monkeypatch):
    """NEVER THE REAL INSTALL: every install lookup a Workspace makes (health, the Build tab's deployed
    list, the mod-folder probe, the Models and Co-op cards -- all through ``config.find_game_path``)
    answers "no game", as on a machine without FF9. The shape of tests/test_worldforest.py's pin."""
    monkeypatch.delenv("FF9_GAME_PATH", raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for name in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, name, lambda: [])


@pytest.fixture
def pal():
    return pick_palette("dark")


def _field(tmp_path, chest: str, pos: str = "[0, 80]", extra: str = "") -> Path:
    p = tmp_path / "proj" / "T.field.toml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(_HEAD + f"[[chest]]\npos = {pos}\nflag = 8712\n" + chest + "\n" + extra, encoding="utf-8")
    return p


@pytest.fixture
def make_win(app, tmp_path, monkeypatch, qt_drain):
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    anim.set_enabled(False)
    made = []

    def _make(chest='item = ["Potion", 1]\n', pos="[0, 80]", extra=""):
        w = shell.Workspace(pick_palette("dark"))
        w._songs_warmed = True                        # the Music form's song-manifest warm-up reads the install
        p = _field(tmp_path, chest, pos, extra)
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


def _select(win, app, key, member=_M):
    """Select a tree row the way the shipped jumps do (group header first, so its children exist)."""
    win._goto_tree_section(member, key.split(":")[0])
    win._select_object(member, key)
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
    ({"item": ["Potion", 5.5]}, "Potion, 5"),                     # ...and int(5.5) is 5 in the game
    ({"item": "Potion", "count": True}, "Potion, 1"),             # ...and int(True) is 1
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
                                  {"text": "Yes", "give_item": ["Potion"], "count": 5})["give_item"] == "Potion, 1"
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
    found = _mounted_forms(win)                     # the box SHOWS the fold -- else this proves nothing
    assert len(found) == 1 and _input(found[0], _ITEM).text() == "Potion, 5"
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
        music.mint_field_theme({"file": "theme.ogg"}, tmp_path, tmp_path / "mod", field_id=4100)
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


# ============================================================ review round
_EVENT = '[[event]]\nzone = [[0, 0], [50, 0], [50, 50], [0, 50]]\nflag = 8713\n'
_CHOICE = ('[[choice]]\nzone = {zone}\nprompt = "Pull it?"\n'
           '[[choice.options]]\ntext = "Yes"\n{opt}\n[[choice.options]]\ntext = "No"\n')
_SQUARE = "[[300, -400], [700, -400], [700, -800], [300, -800]]"


def _note(win):
    note = win.doc_host.findChild(QLabel, "unshowableForm")
    return note if note is not None and not note.isHidden() else None


# --- an inf coordinate is a value no box can show (it escaped as an OverflowError)
@pytest.mark.parametrize("entity, label", [
    ({"pos": [float("inf"), 80]}, "Position"),
    ({"item": "Potion", "count": float("inf")}, "Reward item"),
    ({"box": [float("-inf"), 3]}, "Box size"),
])
def test_an_infinite_number_raises_one_error_naming_the_field(entity, label):
    with pytest.raises(ValueError, match=label):
        forms.entity_to_values(forms.CHEST_SPEC, entity)


def test_an_infinite_coordinate_mounts_the_page_that_says_why(make_win, app):
    win, p = make_win(pos="[inf, 80]")
    _select(win, app, "chest:0")
    assert _mounted_forms(win) == [], "a form was built around a value it cannot show"
    note = _note(win)
    assert note is not None, "the page said nothing about why there is no form"
    assert "Position" in note.text() and p.name in note.text()


# --- an [[event]]'s give_item takes a NAME (the build resolves it), and the page never calls a value wrong
def test_an_event_give_item_is_an_item_and_count_box():
    f = next(f for f in forms.EVENT_SPEC if f.key == "give_item")
    assert f.kind == forms.ITEMCOUNT
    for ev, shown in (({"give_item": ["Potion", 1]}, "Potion, 1"), ({"give_item": [232, 3]}, "232, 3"),
                      ({"give_item": ["Potion"]}, "Potion, 1")):
        assert forms.entity_to_values(forms.EVENT_SPEC, ev)["give_item"] == shown
        item, n = forms.parse_itemcount(shown)
        assert items.resolve(item) == items.resolve(ev["give_item"][0])
        assert n == build._event_item_count(ev), "the box says a count the event does not give"


def test_an_event_that_gives_an_item_by_name_mounts_its_form(make_win, app):
    win, _p = make_win(extra=_EVENT + 'give_item = ["Potion", 2]\n')
    _select(win, app, "event:0")
    found = _mounted_forms(win)
    assert len(found) == 1 and _note(win) is None, "a valid give_item mounted the cannot-show page"
    assert _input(found[0], "Give item (id/name, count)").text() == "Potion, 2"
    assert win._commit_active()
    assert win._docs[_M].data["event"][0]["give_item"] == ["Potion", 2]
    assert _M not in win._dirty_members()


@pytest.mark.parametrize("spec, entity, label", [
    (forms.EVENT_SPEC, {"give_item": "Potion"}, "Give item"),
    (forms.EVENT_SPEC, {"give_item": 236}, "Give item"),
    (forms.CHOICE_OPTION_SPEC, {"text": "Yes", "give_item": "Potion"}, "Give item"),
])
def test_a_bare_give_item_the_build_refuses_is_not_shown_as_a_gift(spec, entity, label):
    """Only a chest's build takes a bare item: an event's or an option's give_item must be a list (Check and the
    build refuse anything else -- content.event.item_pair). Shown as 'Potion, 1', the form disagreed with Check,
    and folding any other edit rewrote the row into a gift the build had refused. It raises the one named
    ValueError."""
    with pytest.raises(ValueError, match=label):
        forms.entity_to_values(spec, entity)


@pytest.mark.parametrize("fld", ["give_item", "remove_item"])
@pytest.mark.parametrize("bare", ["236", "Potion", 236, []])
def test_the_inspector_flags_a_bare_event_item_as_check_does(make_win, fld, bare):
    """The Inspector's per-node lines MIRROR Check (its docstring's promise). It read a bare value as the item
    itself, so ``"236"`` -- which Check now refuses -- showed no warning at all, and ``"Potion"`` showed none
    either (it resolves). It now reads the shape through Check's own reader and says what Check says."""
    win, _p = make_win()
    lines = win._node_problems("event", {"zone": [[0, 0], [50, 0], [50, 50], [0, 50]], fld: bare}, _M)
    assert any(f"{fld} must be a list" in str(x) for x in lines), lines
    assert not win._node_problems("event", {"zone": [[0, 0], [50, 0], [50, 50], [0, 50]],
                                            fld: ["Potion", 1]}, _M), "a list gift is fine"


def test_a_bare_digit_string_gift_is_refused_alike_by_the_form_and_check(tmp_path):
    """``give_item = "236"`` used to pass Check (it resolved the first character) while the build indexed the
    string -- item 2, three of them -- so the form's refusal disagreed with Check. Check and the build now refuse
    a bare value too (``content.event.item_pair``): the form and Check agree, and the form's words say so."""
    with pytest.raises(ValueError, match=r'write it as a list.*Check and the build refuse a bare value here'):
        forms.entity_to_values(forms.EVENT_SPEC, {"give_item": "236"})
    p = tmp_path / "gift.field.toml"
    p.write_text('[field]\nid = 30999\nname = "GIFT"\narea = 11\n\n'
                 '[[event]]\nname = "gift"\nmessage = "here"\ngive_item = "236"\n', encoding="utf-8")
    probs = build.validate(build.FieldProject.load(p))
    assert any(x.startswith("[[event]] give_item: must be a list") for x in probs), probs


def test_an_event_with_a_bare_give_item_mounts_the_page_and_a_fold_never_rewrites_it(make_win, app):
    """The call site: the Event form does not mount around ``give_item = "Potion"`` (Check refuses it), the
    page says why, and leaving the row writes nothing back -- the file keeps what Check reports on."""
    win, p = make_win(extra=_EVENT + 'give_item = "Potion"\n')
    assert any("give_item" in e for e in build.validate(build.FieldProject.load(p))), "premise: Check refuses it"
    _select(win, app, "event:0")
    assert _mounted_forms(win) == [], "a form showed a gift the build refuses"
    note = _note(win)
    assert note is not None and "Give item" in note.text() and p.name in note.text()
    assert win._commit_active()
    assert win._docs[_M].data["event"][0]["give_item"] == "Potion", "the row was rewritten"
    assert _M not in win._dirty_members()


def test_the_cannot_show_page_does_not_ask_to_fix_a_value(make_win, app):
    """The build may take a value this form cannot show, so the page names the value and points at the
    file -- it does not tell the author the value is wrong."""
    win, p = make_win("item = { a = 1 }\n")
    _select(win, app, "chest:0")
    text = _note(win).text()
    assert "cannot show this" in text and p.name in text and "Nothing was changed" in text
    assert "fix" not in text.lower(), text


# --- a count the build reads with int() never blocks an edit to another field
@pytest.mark.parametrize("chest, folded", [
    ('item = ["Potion", 5.5]\n', ["Potion", 5]),
    ('item = "Potion"\ncount = true\n', ["Potion", 1]),
])
def test_a_count_the_build_reads_never_blocks_another_edit(make_win, app, chest, folded):
    win, _p = make_win(chest)
    _select(win, app, "chest:0")
    form = _mounted_forms(win)[0]
    _input(form, "Opened-flag").setText("8714")
    _pump(app)
    assert win._commit_active(), "the item box refused a count the build reads"
    row = win._docs[_M].data["chest"][0]
    assert row["flag"] == 8714 and row["item"] == folded and "count" not in row
    assert build._chest_item_count(row) == folded[1]


# --- every mount and every compare on the Editor page survives a value no box can show
def test_a_choice_header_no_box_can_show_mounts_the_page(make_win, app):
    win, p = make_win(extra=_CHOICE.format(zone="[[1, 2, 3]]", opt=""))
    _select(win, app, "choice:0")
    assert _mounted_forms(win) == [], "a Choice form was built around a zone it cannot show"
    note = _note(win)
    assert note is not None and "Zone" in note.text() and p.name in note.text()
    assert win._save_ctx is None and win._active_save is None


def test_a_choice_option_no_box_can_show_says_so_in_its_slot(make_win, app):
    win, _p = make_win(extra=_CHOICE.format(zone=_SQUARE, opt="give_item = { a = 1 }"))
    _select(win, app, "choice:0")
    forms_on = _mounted_forms(win)
    assert len(forms_on) == 1, "the Choice header form did not mount (or the bad option built one)"
    note = _note(win)
    assert note is not None and "choice option" in note.text() and "Give item" in note.text()
    assert win._commit_active(), "an option with no form has nothing to fold"
    lst = next(w for w in win.doc_host.findChildren(shell.QListWidget))
    lst.setCurrentRow(1)                                 # the other option still opens its form
    _pump(app)
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert _input(win.doc_host, "Option text").text() == "No"
    assert _note(win) is None, "the other option's slot kept the page"


def test_a_resync_over_a_value_no_box_can_show_remounts_the_page(make_win, app):
    """Another tab wrote such a value into the row on screen: the resync used to raise out of its slot."""
    win, _p = make_win('item = "Potion"\ncount = 5\n')
    _select(win, app, "chest:0")
    win._docs[_M].data["chest"][0]["item"] = {"a": 1}
    win._resync_mounted_form(_M)
    _pump(app)
    assert _mounted_forms(win) == [] and _note(win) is not None


def test_the_baseline_dot_survives_a_saved_value_no_box_can_show(make_win, app):
    """The file holds such a value; another tab fixes it in memory; the form mounts; typing in it compares
    against the SAVED row -- which raised out of the on-change slot."""
    win, _p = make_win("item = { a = 1 }\n")
    win._docs[_M].data["chest"][0]["item"] = "Potion"
    _select(win, app, "chest:0")
    form = _mounted_forms(win)
    assert len(form) == 1
    assert win._form_matches_baseline(win._save_ctx) is False
    _input(form[0], _ITEM).setText("Ether, 2")
    _pump(app)
    assert _M in win._unsaved()


def test_the_fold_survives_a_row_no_box_can_show(make_win, app):
    """The form holds a good edit; the row under it took such a value from another tab (no resync yet):
    the navigate-away fold's no-op compare raised instead of writing the form."""
    win, _p = make_win('item = "Potion"\ncount = 5\n')
    _select(win, app, "chest:0")
    _input(_mounted_forms(win)[0], _ITEM).setText("Ether, 2")
    _pump(app)
    win._docs[_M].data["chest"][0]["item"] = {"a": 1}
    assert win._commit_active()
    row = win._docs[_M].data["chest"][0]
    assert row["item"] == ["Ether", 2] and "count" not in row


# --- a campaign member's Browse writes ../ for a file the campaign shares
def test_file_ref_climbs_only_inside_the_project_root(tmp_path):
    camp = tmp_path / "camp"
    member = camp / "HEARTH"
    (camp / "music").mkdir(parents=True)
    member.mkdir()
    shared = camp / "music" / "theme.ogg"
    assert forms.file_ref(str(shared), member, camp) == "../music/theme.ogg"
    assert forms.file_ref(str(member / "own.ogg"), member, camp) == "own.ogg"
    above = tmp_path / "theme.ogg"                         # outside the campaign: never a climb out of it
    assert forms.file_ref(str(above), member, camp) == str(above)
    assert forms.file_ref(str(shared), member) == str(shared), "no campaign: the toml's folder is the project"


def test_the_build_reads_a_shared_file_above_the_member(tmp_path, monkeypatch):
    """PREMISE PIN: the build joins a file field onto the member's folder, ``..`` and all -- it FINDS the
    campaign's shared file through the path the Browse now writes."""
    from PIL import Image
    from ff9mapkit import sound
    from ff9mapkit.content import music, portrait
    camp = tmp_path / "camp"
    member = camp / "HEARTH"
    member.mkdir(parents=True)
    (camp / "music").mkdir()
    (camp / "music" / "theme.ogg").write_bytes(b"x")
    minted = []                                         # mint_song needs the install + ffmpeg: record instead
    monkeypatch.setattr(sound, "mint_song", lambda f, *a, **kw: minted.append(Path(f).resolve()) or {})
    music.mint_field_theme({"file": "../music/theme.ogg"}, member, tmp_path / "mod", field_id=4100)
    assert minted == [(camp / "music" / "theme.ogg").resolve()]
    (camp / "art").mkdir()
    Image.new("RGBA", (132, 190)).save(camp / "art" / "face.png")
    img, _w = portrait.load_portrait("../art/face.png", base_dir=member)
    assert img.size == (132, 190)


def test_file_dialog_start_reads_a_climb_from_the_member(tmp_path):
    camp = tmp_path / "camp"
    member = camp / "HEARTH"
    (camp / "music").mkdir(parents=True)
    member.mkdir()
    (camp / "music" / "theme.ogg").write_bytes(b"x")
    assert forms.file_dialog_start("../music/theme.ogg", member) == str((camp / "music" / "theme.ogg").absolute())


def test_a_campaign_member_file_browse_writes_a_climb_into_the_campaign(app, tmp_path, monkeypatch, qt_drain):
    """The call site: the shell hands an open campaign's folder to the form (``_project_root``)."""
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    anim.set_enabled(False)
    members = [campaign.Member(300, 30100, "A", "borrow", 11, "", "A/A.field.toml", False),
               campaign.Member(301, 30101, "B", "borrow", 11, "", "B/B.field.toml", False)]
    plan = campaign.CampaignPlan(name="C", mod_folder="M", id_base=30100, flag_base=flags.FIRST_SAFE_FLAG,
                                 flags_per_field=64, entry_name="A", entry_entrance=0, members=members,
                                 edges=[], seams=[])
    camp = tmp_path / "camp"
    camp.mkdir()
    (camp / "campaign.toml").write_text(campaign.render_campaign_toml(plan), encoding="utf-8")
    for m in members:
        (camp / m.name).mkdir()
        (camp / m.toml_rel).write_text(f'[field]\nname = "{m.name}"\nid = {m.new_id}\narea = 11\n\n'
                                       '[music]\nsong = 9\n', encoding="utf-8")
    (camp / "music").mkdir()
    w = shell.Workspace(pick_palette("dark"))
    try:
        w._songs_warmed = True
        assert w.open_campaign(camp / "campaign.toml")
        w.tabs.setCurrentWidget(w.editor_page)
        _pump(app)
        asked = _answer_file_dialog(monkeypatch, camp / "music" / "theme.ogg")
        w._open_editor("A", "object", "music")          # a campaign's tree is lazy: mount the row directly
        _pump(app)
        form = _mounted_forms(w)
        assert len(form) == 1, "the Music form did not mount"
        _button(form[0], "Browse File (custom track)").click()
        assert asked == [str((camp / "A").resolve())]
        assert _input(form[0], "File (custom track)").text() == "../music/theme.ogg"
    finally:
        w.close()
        qt_drain()


# --- the install pin itself (a test that reads the real install is a report on the developer)
def test_no_test_here_finds_the_real_install(make_win, monkeypatch):
    with pytest.raises(config.ConfigError):
        config.find_game_path()
    seen = []
    real = config.find_game_path

    def record(*a, **kw):
        try:
            seen.append(real(*a, **kw))
        except config.ConfigError as e:
            seen.append(e)
            raise
    monkeypatch.setattr(config, "find_game_path", record)
    make_win()
    assert seen, "the Workspace never asked for the install -- this fence would prove nothing"
    assert all(isinstance(s, config.ConfigError) for s in seen), f"a Workspace here found an install: {seen}"
