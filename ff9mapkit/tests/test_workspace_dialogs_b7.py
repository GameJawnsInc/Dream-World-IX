"""Fences for GUI-audit batch 7, lane new_dialogs: the New Field / New Campaign / New Journey / Add journey
dialogs (rows N1, N2) and the journey-global flags write (row N3). Each was proven to FAIL on the unfixed
code -- and a dialog that goes back to a bare ``dlg.exec()`` FAILS here too instead of hanging the run
(``_no_modal_past_the_seam``, the watchdog every test arms).

* N1 -- the four dialogs check their values BEFORE they close. A bad value keeps the dialog open with every
  other box still filled, puts the cursor in the box at fault and names it in plain words (never Python's
  own ``int()`` text). Driven through the real openers: the one ``Workspace._run_dialog`` instance seam
  shows the real dialog, types, presses the real OK button and reads what the dialog says -- no Qt class
  is patched. The refusal notice gets every line it wraps to (the dialog grows for it, by what it needs;
  with no room left to grow, the form scrolls above the notice and OK / Cancel), goes away once the
  box it blamed is edited or the kind that showed that box changes, and the checks cover what the disk
  would refuse after closing: a destination under a file, a character or device name Windows will not
  take as a folder.
* N2 -- New Journey is ONE ``widgets.FormLayout``: one label column for every kind's boxes, the regions
  hint shows every wrapped line, the kind shows or hides its own rows, and a short screen scrolls the body
  while OK / Cancel stay on it. The scroll body's hint follows its content (a taller kind grows the
  dialog while the screen has room; at its own hint the dialog never scrolls) and its content keeps a
  gutter before a shown scroll bar. These read real geometry RELATIONS (an x against an x, a label's
  height against its own height-for-width, a scroll range), never a pixel constant -- offscreen font
  metrics are fiction for absolute widths, but a relation holds or fails the same on either platform. The
  native look is checked with ``tools/gui_snap.py dlg:new-journey dlg:new-journey-multi``.
* N3 -- the journey-global ``[[flag]]`` write goes through the shell's ONE guarded hub writer (refuses a
  protected hub, refuses text that no longer parses, writes atomically); a protected hub is said BEFORE the
  flags editor opens, so no edit is thrown away; and the library writer it used to call refuses a protected
  path, refuses a result that no longer parses, and writes atomically too.

Nothing here reaches the developer's machine: every file lives under ``tmp_path``; the prefs store is the
root conftest's pin plus ``prefs._path``; the deploy-target probe is pinned; every install lookup a
Workspace makes lands on an empty tmp game folder (``_no_real_install``, proven by
``test_no_test_here_finds_the_real_install``).
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6", reason="GUI extra not installed")

from PySide6.QtCore import QPoint, QSize, Qt                                      # noqa: E402
from PySide6.QtGui import QFontMetricsF                                       # noqa: E402
from PySide6.QtWidgets import (QApplication, QDialog, QDialogButtonBox,       # noqa: E402
                               QFormLayout, QLabel, QLineEdit, QRadioButton)

from ff9mapkit import prefs                                                   # noqa: E402
from ff9mapkit.editor.theme import pick_palette                               # noqa: E402
from ff9mapkit.workspace import anim, shell, widgets                          # noqa: E402

_HUB = ('[hub]\nname = "TestHub"\nid = 4600\nborrow_bg = "N11_HUT"\n\n'
        '[[journey]]\nid = "intro"\nname = "Intro"\nentry = 4100\n')


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_real_install(tmp_path_factory, monkeypatch):
    """NEVER THE REAL INSTALL: a Workspace looks for the game while it builds (the Build tab's deployed list,
    the Co-op card, the Models card, the health probe -- all through ``config.find_game_path``). Every lookup
    lands on an EMPTY tmp game folder (made first: find_game_path trusts a path only when it exists), the
    fall-through (user config, registry, Steam, the default path) is closed, the mod-folder probe answers
    "no game", the undo cache is a tmp folder, and New Campaign's deploy-target probe (it reads the
    worktree's gitignored ``.ff9deploy.toml``) answers the stock folder."""
    from ff9mapkit import config
    from ff9mapkit.editor import jobs
    game = tmp_path_factory.mktemp("game")
    monkeypatch.setenv("FF9_GAME_PATH", str(game))
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, probe, lambda: [])
    monkeypatch.setattr(jobs, "detect_game_mod", lambda repo_root=None: None)
    monkeypatch.setattr(jobs, "detect_deploy_target", lambda repo_root=None: ("FF9CustomMap", None))
    scroll = tmp_path_factory.mktemp("scroll_out")
    monkeypatch.setattr(jobs, "scroll_out_dir", lambda repo_root: scroll)
    return game, scroll


@pytest.fixture(autouse=True)
def _no_modal_past_the_seam(seam_watchdog):
    """A dialog that runs MODALLY in a test HANGS it: every New dialog here is driven through the
    ``Workspace._run_dialog`` instance seam (shown modeless, never exec'd), so an opener that goes back to a
    bare ``dlg.exec()`` would block the run forever, and with no pytest-timeout the nightly gate would get a
    suite-cap timeout instead of a named failure. Every test arms the shared watchdog (tests/conftest.py): a
    dialog or menu an exec loop holds is closed and the test FAILS, naming it."""
    yield seam_watchdog


@pytest.fixture
def win(app, tmp_path, monkeypatch, qt_drain):
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    anim.set_enabled(False)
    w = shell.Workspace(pick_palette("dark"))
    w._last_new_dir = str(tmp_path)               # the New pickers start here, never in the repo
    yield w
    w.hide()
    qt_drain()


def test_no_test_here_finds_the_real_install(app, _no_real_install):
    """The pin above, proven on the lookups a Workspace spends."""
    from ff9mapkit import config
    from ff9mapkit.editor import jobs
    game, scroll = _no_real_install
    assert config.find_game_path(None) == game.resolve()
    assert jobs.detect_deploy_target(None) == ("FF9CustomMap", None)
    assert jobs.scroll_out_dir(None) == scroll


# ---------------------------------------------------------------- helpers: drive a real dialog
def _pump(n=4):
    for _ in range(n):
        QApplication.processEvents()


def _box(dlg, label):
    """The field widget a form row labels ``label`` (a folder row's line edit, not its row widget)."""
    for form in dlg.findChildren(QFormLayout):
        for r in range(form.rowCount()):
            li = form.itemAt(r, QFormLayout.ItemRole.LabelRole)
            fi = form.itemAt(r, QFormLayout.ItemRole.FieldRole)
            if li is None or fi is None or not isinstance(li.widget(), QLabel):
                continue
            if li.widget().text() == label:
                w = fi.widget()
                return w if isinstance(w, QLineEdit) else w.findChild(QLineEdit)
    raise AssertionError(f"no {label!r} row in {dlg.windowTitle()!r}")


def _ok(dlg):
    return dlg.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok)


def _said(dlg) -> str:
    """The dialog's visible error notice, or '' when it says nothing."""
    for lab in dlg.findChildren(QLabel):
        if lab.property("role") == "notice" and lab.property("state") == "error" and lab.isVisible():
            return lab.text()
    return ""


class _Driver:
    """The ``_run_dialog`` stand-in: shows the REAL dialog (never on the desktop), runs ``steps(dlg)``
    -- which types and presses OK as many times as it likes -- and answers what the dialog's own result
    was. ``self.dlg`` keeps the dialog for the test to read afterwards."""

    def __init__(self, steps):
        self.steps, self.dlg = steps, None

    def __call__(self, dlg):
        self.dlg = dlg
        dlg.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
        dlg.show()
        _pump()
        self.steps(dlg)
        return dlg.result() == QDialog.DialogCode.Accepted


def _refused(dlg, label, *words):
    """Press OK and prove the refusal: still open, the cursor in ``label``'s box, a message that names the
    box in plain words. Returns the message."""
    box = _box(dlg, label)
    _ok(dlg).click()
    _pump()
    assert dlg.isVisible(), f"OK closed the dialog over a bad {label!r} -- every typed value is gone"
    assert dlg.result() != QDialog.DialogCode.Accepted
    said = _said(dlg)
    assert said, "the dialog refused without saying why"
    assert "invalid literal" not in said and "base 10" not in said, f"Python's int() text leaked: {said!r}"
    for w in words:
        assert w.lower() in said.lower(), f"{w!r} not in the refusal {said!r}"
    assert dlg.focusWidget() is box, f"the cursor is not in the {label!r} box ({dlg.focusWidget()!r})"
    return said


# ---------------------------------------------------------------- N1: New Field
@pytest.mark.parametrize("label, bad, words", [
    ("Area (10–99)", "abc", ("Area", "whole number")),
    ("Area (10–99)", "5", ("Area", "black-screen")),
    ("Area (10–99)", "150", ("Area", "two digits")),
    ("Field id", "12x", ("Field id", "whole number")),
    ("Field id", "100", ("Field id", "custom band")),
    ("Camera pitch", "0", ("Camera pitch",)),
    ("Camera pitch", "steep", ("Camera pitch", "number")),
    ("Name", "", ("Name", "empty")),
    ("Name", "a:b", ("Name", "folder name")),
    # Windows keeps these names for devices (with or without an extension), and drops a trailing dot: the
    # scaffold's mkdir failed on them AFTER the dialog closed ("[WinError 3] ... NUL\\art").
    ("Name", "NUL", ("Name", "folder name", "device")),
    ("Name", "com1.txt", ("Name", "folder name", "device")),
    ("Name", "ROOM.", ("Name", "folder name", "dot")),
])
def test_new_field_keeps_its_values_when_one_box_is_wrong(win, tmp_path, label, bad, words):
    def steps(dlg):
        _box(dlg, "Name").setText("ROOM")
        _box(dlg, "Destination").setText(str(tmp_path))
        _box(dlg, label).setText(bad)
        _refused(dlg, label, *words)
        assert _box(dlg, "Destination").text() == str(tmp_path), "the other values must survive a refusal"
        _box(dlg, label).setText({"Area (10–99)": "11", "Field id": "", "Camera pitch": "48",
                                  "Name": "ROOM"}[label])
        _ok(dlg).click()                           # fixed -> the dialog closes and the room is made
    drive = _Driver(steps)
    win._run_dialog = drive
    win.on_new_field()
    assert drive.dlg.result() == QDialog.DialogCode.Accepted
    assert (tmp_path / "ROOM" / "room.field.toml").is_file()


def test_new_field_refuses_an_existing_room_before_it_closes(win, tmp_path):
    (tmp_path / "ROOM").mkdir()
    (tmp_path / "ROOM" / "room.field.toml").write_text("[field]\n", encoding="utf-8")

    def steps(dlg):
        _box(dlg, "Name").setText("ROOM")
        _box(dlg, "Destination").setText(str(tmp_path))
        _refused(dlg, "Name", "already exists")
        _box(dlg, "Name").setText("ROOM2")
        _ok(dlg).click()
    drive = _Driver(steps)
    win._run_dialog = drive
    win.on_new_field()
    assert (tmp_path / "ROOM2" / "room2.field.toml").is_file()
    assert (tmp_path / "ROOM" / "room.field.toml").read_text(encoding="utf-8") == "[field]\n"


def test_the_new_field_check_is_the_create_check(win, tmp_path):
    """The dialog and the create step run the SAME planner: the core still refuses what the dialog does."""
    with pytest.raises(shell._BadInput) as ei:
        win._new_field("ROOM", str(tmp_path), area="abc")
    assert ei.value.box == "area" and "invalid literal" not in str(ei.value)


# ---------------------------------------------------------------- N1: a destination the disk would refuse
# Each New dialog makes its folder only AFTER it closes, so a destination the disk refuses used to throw
# every typed value away and say raw OS text ("[WinError 183] Cannot create a file when that file already
# exists"). The check walks the path the dialog will create, so these are said while the values are on
# screen. A path UNDER a file fails on every OS; the character and device-name rules are Windows'.
_DIALOGS = {   # opener -> (its name box and a good name, its destination box's label, what it creates)
    "on_new_field": (("Name", "ROOM"), "Destination", "ROOM/room.field.toml"),
    "on_new_campaign": (("Name", "Camp"), "Folder", "campaign.toml"),
    "on_new_journey": (("Hub name", "My Hub"), "Folder", "journeys.toml"),
}


def _dest_cases():
    cases = [("under-a-file", lambda t: t / "afile.txt" / "sub", ("afile.txt", "file")),
             ("is-a-file", lambda t: t / "afile.txt", ("afile.txt", "file"))]
    if os.name == "nt":
        cases += [("bad-character", lambda t: t / "a<b" / "sub", ("a<b", "<")),
                  ("device-name", lambda t: t / "NUL" / "sub", ("NUL", "device")),
                  ("trailing-dot", lambda t: t / "dir." / "sub", ("dir.", "dot"))]
    return cases


@pytest.mark.parametrize("opener", sorted(_DIALOGS))
@pytest.mark.parametrize("case, make, words", _dest_cases(), ids=[c[0] for c in _dest_cases()])
def test_a_destination_the_disk_would_refuse_is_said_before_closing(win, tmp_path, opener, case, make, words):
    (tmp_path / "afile.txt").write_text("not a folder\n", encoding="utf-8")
    (name_label, good_name), dest_label, made = _DIALOGS[opener]
    bad, good = make(tmp_path), tmp_path / "ok"

    def steps(dlg):
        _box(dlg, name_label).setText(good_name)
        _box(dlg, dest_label).setText(str(bad))
        _refused(dlg, dest_label, dest_label, *words)
        assert _box(dlg, name_label).text() == good_name, "the other values must survive a refusal"
        _box(dlg, dest_label).setText(str(good))
        _ok(dlg).click()
    drive = _Driver(steps)
    win._run_dialog = drive
    getattr(win, opener)()
    assert drive.dlg.result() == QDialog.DialogCode.Accepted, _said(drive.dlg)
    assert (good / made).is_file()
    assert (tmp_path / "afile.txt").read_text(encoding="utf-8") == "not a folder\n"


@pytest.mark.parametrize("step", [".", ".."])
def test_a_destination_may_step_through_dot_folders(tmp_path, step):
    """``.`` and ``..`` are steps through a path, never folders the dialog makes: the folder-name rules
    must not refuse ``C:\\x\\..\\y``."""
    d = tmp_path / "a" / step / "ok"
    assert shell._dest_folder(str(d), box="dest", what="Folder") == d


# ---------------------------------------------------------------- N1: the refusal notice fits
def _hub_for(win, tmp_path):
    (tmp_path / "hubdir").mkdir()
    _open_hub(win, tmp_path / "hubdir")


_LONG = {   # case -> (opener, prepare(win, tmp_path), fills, the box blamed)
    "field-exists": ("on_new_field", lambda w, t: (t / "ROOM").mkdir() or
                     (t / "ROOM" / "room.field.toml").write_text("[field]\n", encoding="utf-8"),
                     [("Name", "ROOM"), ("Destination", "{tmp}")], "Name"),
    "field-world-hole": ("on_new_field", None, [("Name", "ROOM"), ("Destination", "{tmp}"),
                                                ("Field id", "9005")], "Field id"),
    "campaign-world-hole": ("on_new_campaign", None, [("Name", "Camp"), ("Folder", "{tmp}"),
                                                      ("First field id", "9005")], "First field id"),
    "journey-row-world-hole": ("on_add_journey_row", _hub_for, [("Journey id", "dali"),
                                                                ("Entry field id", "9005")], "Entry field id"),
}


@pytest.mark.parametrize("room", ["room-to-grow", "at-the-screen-edge"])
@pytest.mark.parametrize("case", sorted(_LONG))
def test_a_long_refusal_gets_every_line_and_ok_keeps_its_height(win, tmp_path, monkeypatch, case, room):
    """A refusal that wraps gets the height its own width needs, and OK / Cancel keep theirs. The notice
    appears AFTER the dialog was sized (fit_dialog ran on the form without it), and a top-level window does
    not grow to its layout on its own -- so the notice got one line of three and OK was squeezed. Read from
    the label's own height-for-width and the button's own hint, never a constant.

    Twice: with room to grow (the dialog grows), and with NONE -- the screen's room pinned to the height the
    dialog opened at (``widgets.screen_room``, the clamp the dialogs share), as on a 720px-tall screen at the
    150% text size, where the grown New Field still lost its third line at the screen's edge. There the
    form must scroll and the notice and the buttons below it keep their height."""
    opener, prepare, fills, blamed = _LONG[case]
    if prepare is not None:
        prepare(win, tmp_path)

    def steps(dlg):
        for label, text in fills:
            _box(dlg, label).setText(text.format(tmp=tmp_path))
        bar = dlg.findChild(widgets.ScrollBody).verticalScrollBar()
        if room == "at-the-screen-edge":
            opened = dlg.height()
            monkeypatch.setattr(widgets, "screen_room", lambda w: QSize(4000, opened))
        else:
            assert bar.maximum() == 0, "premise: the form opens unscrolled"
        _refused(dlg, blamed)
        _pump(8)
        notice = next(lb for lb in dlg.findChildren(QLabel)
                      if lb.property("role") == "notice" and lb.isVisible())
        line = QFontMetricsF(notice.font()).height()
        need = notice.heightForWidth(notice.width())
        assert need >= 2 * line - 1, f"premise: the refusal wraps ({need}px, a line is {line:.0f}px)"
        assert notice.height() >= need, \
            f"the refusal is cut: {notice.height()}px of the {need}px its {notice.width()}px width needs"
        for b in dlg.findChild(QDialogButtonBox).buttons():
            assert b.height() >= b.sizeHint().height(), \
                f"{b.text()!r} is squeezed to {b.height()}px of its {b.sizeHint().height()}px"
        cap = widgets.screen_room(dlg).height()
        assert dlg.height() <= max(cap, dlg.minimumSizeHint().height()) + 1, "the dialog outgrew the screen"
        if room == "at-the-screen-edge":
            assert dlg.height() == opened, "premise: the dialog had no room to grow"
            assert bar.maximum() > 0, "premise: the form gave the notice its room by scrolling"
        else:                                      # room to grow: the dialog grows, the form stays whole
            assert bar.maximum() == 0, \
                f"the dialog had room to grow but scrolled its form {bar.maximum()}px to fit the refusal"
            sb = dlg.findChild(widgets.ScrollBody)  # ...and grows by what the refusal needs, no more
            content = sb.widget()
            vp_w = max(sb.viewport().width(), content.minimumSizeHint().width())
            slack = sb.viewport().height() - content.heightForWidth(vp_w)
            assert slack < line, f"the dialog grew {slack}px more than its form needs: a blank band above the refusal"
    win._run_dialog = _Driver(steps)
    getattr(win, opener)()


# ---------------------------------------------------------------- N1: the notice goes when it is stale
def test_the_notice_goes_when_the_box_it_blamed_is_edited(win, tmp_path):
    seen = {}

    def steps(dlg):
        _box(dlg, "Name").setText("ROOM")
        _box(dlg, "Destination").setText(str(tmp_path))
        _box(dlg, "Area (10–99)").setText("abc")
        _refused(dlg, "Area (10–99)", "Area")
        _box(dlg, "Camera pitch").setText("50")    # another box: the notice is still about Area
        _pump()
        seen["other"] = _said(dlg)
        _box(dlg, "Area (10–99)").setText("12")
        _pump()
        seen["edited"] = _said(dlg)
    win._run_dialog = _Driver(steps)
    win.on_new_field()
    assert "Area" in seen["other"], "editing ANOTHER box hid the explanation of the bad one"
    assert seen["edited"] == "", f"the notice still blames a box the author has changed: {seen['edited']!r}"


def test_new_journey_notice_goes_when_the_kind_hides_its_box(win, tmp_path):
    """Bare's Scenario refused, then Multi chosen: Multi hides Scenario, so a notice still naming it is
    about a box the author cannot see."""
    seen = {}

    def steps(dlg):
        _kind(dlg, "Bare")
        _box(dlg, "Hub name").setText("My Hub")
        _box(dlg, "Folder").setText(str(tmp_path / "hub"))
        _box(dlg, "Scenario").setText("x")
        _refused(dlg, "Scenario", "Scenario")
        _kind(dlg, "Multi")
        seen["multi"] = _said(dlg)
    win._run_dialog = _Driver(steps)
    win.on_new_journey()
    assert seen["multi"] == "", f"the notice names a box the Multi kind hides: {seen['multi']!r}"


# ---------------------------------------------------------------- N1: New Campaign
@pytest.mark.parametrize("label, bad, words", [
    ("First field id", "100", ("First field id", "custom band")),
    ("First field id", "9005", ("First field id", "world-map")),
    ("Name", "", ("Name", "empty")),
])
def test_new_campaign_keeps_its_values_when_one_box_is_wrong(win, tmp_path, label, bad, words):
    dest = tmp_path / "camp"

    def steps(dlg):
        _box(dlg, "Name").setText("Camp")
        _box(dlg, "Folder").setText(str(dest))
        _box(dlg, label).setText(bad)
        _refused(dlg, label, *words)
        assert _box(dlg, "Folder").text() == str(dest)
        _box(dlg, label).setText({"First field id": "4000", "Name": "Camp"}[label])
        _ok(dlg).click()
    drive = _Driver(steps)
    win._run_dialog = drive
    win.on_new_campaign()
    assert (dest / "campaign.toml").is_file()


def test_new_campaign_refuses_a_folder_that_holds_one(win, tmp_path):
    (tmp_path / "campaign.toml").write_text("# someone else's\n", encoding="utf-8")

    def steps(dlg):
        _box(dlg, "Name").setText("Camp")
        _box(dlg, "Folder").setText(str(tmp_path))
        _refused(dlg, "Folder", "already exists")
    win._run_dialog = _Driver(steps)
    win.on_new_campaign()
    assert (tmp_path / "campaign.toml").read_text(encoding="utf-8") == "# someone else's\n"


def test_a_second_campaign_left_blank_misses_the_first(win, tmp_path):
    """The boxes said 4000 and FF9CustomMap for every campaign, so the second one claimed the first one's ids
    and replaced it in the game. Empty, they now stand for values nothing else uses, and say which."""
    from ff9mapkit import campaign as C
    first = C.free_id_base("Cave", tmp_path / "cave")[0]
    C.new_campaign("Village", "FF9CustomMap", tmp_path / "village", id_base=first)
    free = C.free_id_base("Cave", tmp_path / "cave")[0]
    assert free != first

    def steps(dlg):
        assert not _box(dlg, "Mod folder").text() and not _box(dlg, "First field id").text()
        _box(dlg, "Name").setText("Cave")
        _box(dlg, "Folder").setText(str(tmp_path / "cave"))
        _box(dlg, "Folder").editingFinished.emit()
        _pump()
        assert _box(dlg, "Mod folder").placeholderText() == "FF9CustomMap-cave (suggested)"
        assert _box(dlg, "First field id").placeholderText() == f"{free} (suggested)"
        assert any("'village' is in FF9CustomMap" in lab.text() for lab in dlg.findChildren(QLabel)
                   if lab.isVisible()), "the folder is not the usual one, and nothing says why"
        _ok(dlg).click()
    win._run_dialog = _Driver(steps)
    win.on_new_campaign()
    assert (win.plan.name, win.plan.mod_folder, win.plan.id_base) == ("Cave", "FF9CustomMap-cave", free)

    def add(dlg):
        assert _box(dlg, "Name").text() == "CAVE_ROOM1", "a ROOM1 would run the other campaign's script"
        _ok(dlg).click()
    win._run_dialog = _Driver(add)
    win.on_add_field()
    assert [m.name for m in win.plan.members] == ["CAVE_ROOM1"]


# ---------------------------------------------------------------- N1: New Journey
@pytest.mark.parametrize("label, bad, words", [
    ("Entry field id", "abc", ("Entry field id", "whole number")),
    ("Scenario", "x", ("Scenario", "whole number")),
    ("Scenario", "40000", ("Scenario", "32767")),
    ("Hub field id", "9005", ("Hub field id", "world-map")),
    ("First journey id", "my intro", ("First journey id", "letters, digits and underscores")),
])
def test_new_journey_keeps_its_values_when_one_box_is_wrong(win, tmp_path, label, bad, words):
    dest = tmp_path / "hub"

    def steps(dlg):
        _kind(dlg, "Bare")
        _box(dlg, "Hub name").setText("My Hub")
        _box(dlg, "Folder").setText(str(dest))
        _box(dlg, label).setText(bad)
        _refused(dlg, label, *words)
        assert _box(dlg, "Hub name").text() == "My Hub"
        _box(dlg, label).setText({"Entry field id": "4100", "Scenario": "", "Hub field id": "4600",
                                  "First journey id": "intro"}[label])
        _ok(dlg).click()
    drive = _Driver(steps)
    win._run_dialog = drive
    win.on_new_journey()
    assert (dest / "journeys.toml").is_file()


def test_new_journey_checks_only_the_boxes_its_kind_shows(win, tmp_path):
    """A World Hub has no entry field: a junk Entry box (hidden for that kind) must not refuse it."""
    dest = tmp_path / "hub"

    def steps(dlg):
        _box(dlg, "Folder").setText(str(dest))
        _box(dlg, "Entry field id").setText("abc")
        next(rb for rb in dlg.findChildren(QRadioButton) if rb.text().startswith("World Hub")).setChecked(True)
        _ok(dlg).click()
    drive = _Driver(steps)
    win._run_dialog = drive
    win.on_new_journey()
    assert drive.dlg.result() == QDialog.DialogCode.Accepted, _said(drive.dlg)
    assert (dest / "journeys.toml").is_file()


# ---------------------------------------------------------------- N1: Add journey (a hub row)
def _open_hub(win, tmp_path):
    hub = tmp_path / "journeys.toml"
    hub.write_text(_HUB, encoding="utf-8")
    assert win.open_journey(hub)
    return hub


@pytest.mark.parametrize("label, bad, words", [
    ("Entry field id", "abc", ("Entry field id", "whole number")),
    ("Entry field id", "", ("Entry field id", "empty")),
    ("Scenario", "soon", ("Scenario", "whole number")),
    ("Journey id", "intro", ("Journey id", "already")),
    ("Journey id", "da li", ("Journey id", "letters, digits and underscores")),
])
def test_add_journey_row_keeps_its_values_when_one_box_is_wrong(win, tmp_path, label, bad, words):
    hub = _open_hub(win, tmp_path)

    def steps(dlg):
        _box(dlg, "Journey id").setText("dali")
        _box(dlg, "Menu label").setText("Dali")
        _box(dlg, "Entry field id").setText("4200")
        _box(dlg, label).setText(bad)
        _refused(dlg, label, *words)
        assert _box(dlg, "Menu label").text() == "Dali"
        _box(dlg, label).setText({"Entry field id": "4200", "Scenario": "", "Journey id": "dali"}[label])
        _ok(dlg).click()
    drive = _Driver(steps)
    win._run_dialog = drive
    win.on_add_journey_row()
    text = hub.read_text(encoding="utf-8")
    assert 'id = "dali"' in text and "entry = 4200" in text


def test_add_journey_row_says_a_protected_hub_before_it_closes(win, tmp_path, monkeypatch):
    hub = _open_hub(win, tmp_path)
    monkeypatch.setattr(shell, "protected_reason", lambda p: "that is a bundled example -- edit a copy")

    def steps(dlg):
        _box(dlg, "Journey id").setText("dali")
        _box(dlg, "Entry field id").setText("4200")
        _ok(dlg).click()
        _pump()
        assert dlg.isVisible(), "OK closed the dialog over a hub nothing can be written to"
        assert "cannot be changed here" in _said(dlg) and "bundled example" in _said(dlg)
    win._run_dialog = _Driver(steps)
    win.on_add_journey_row()
    assert hub.read_text(encoding="utf-8") == _HUB


# ---------------------------------------------------------------- N2: New Journey's layout
def _journey_dialog(win, steps):
    drive = _Driver(steps)
    win._run_dialog = drive
    win.on_new_journey()
    return drive.dlg


def _x(dlg, w) -> int:
    return w.mapTo(dlg, QPoint(0, 0)).x()


def _kind(dlg, start):
    next(rb for rb in dlg.findChildren(QRadioButton) if rb.text().startswith(start)).setChecked(True)
    _pump()


def test_new_journey_is_one_form_with_one_label_column(win):
    """Every kind's boxes share the dialog's ONE field column (the nested Bare/Multi forms started theirs
    at their own x), and each kind shows its own rows and hides the others'."""
    seen = {}

    def steps(dlg):
        top = _x(dlg, _box(dlg, "Hub name"))
        for kind, shown, hidden in (
                ("Bare", ("Entry field id", "Scenario", "First journey id"), ("Campaign folders",)),
                ("Multi", ("Campaign folders", "First journey id"), ("Entry field id", "Scenario")),
                ("World Hub", ("Hub name",), ("Entry field id", "Campaign folders", "First journey id"))):
            _kind(dlg, kind)
            for label in shown:
                b = _box(dlg, label)
                assert b.isVisible(), f"{kind}: {label!r} is hidden"
                assert _x(dlg, b) == top, f"{kind}: {label!r} box starts at x={_x(dlg, b)}, the form's at {top}"
            for label in hidden:
                assert not _box(dlg, label).isVisible(), f"{kind}: {label!r} shows for a kind that ignores it"
        seen["ok"] = True
    _journey_dialog(win, steps)
    assert seen.get("ok")


@pytest.mark.parametrize("kind", ["Bare", "Multi", "World Hub"])
def test_new_journey_wrapped_text_gets_exactly_its_lines(win, kind):
    """Every wrapped line of text on the form gets the height its own width needs -- read from the label,
    not a constant. Too little is the audit's clip (the regions hint lost its second line in the plain
    form). Too MUCH is the bare-QLabel trap the first cut fell into: a wrapped QLabel's sizeHint is a
    ~195px-wide guess the form takes as the row's preferred height, so the hint got 95px for 38px of text
    and a gap that reads as a missing line."""
    def steps(dlg):
        _kind(dlg, kind)
        labels = [lb for lb in dlg.findChildren(QLabel) if lb.wordWrap() and lb.isVisible() and lb.text()]
        hint = next(lb for lb in labels if lb.text().startswith("To fork a whole area"))
        need = hint.heightForWidth(hint.width())
        assert need > QFontMetricsF(hint.font()).height(), "premise: the hint wraps (else this proves nothing)"
        for lb in labels:
            need = lb.heightForWidth(lb.width())
            assert lb.height() >= need, f"{lb.text()[:40]!r} is clipped: {lb.height()}px of the {need}px it needs"
            assert lb.height() <= need + 1, f"{lb.text()[:40]!r} got {lb.height()}px for {need}px of text"
    _journey_dialog(win, steps)


def test_new_journey_scrolls_on_a_short_screen_with_the_buttons_on_it(win):
    """A short screen: the dialog can be shorter than its form (the body scrolls) while OK stays inside
    it. The plain form put the whole form's height into the dialog's MINIMUM, so it could not."""
    def steps(dlg):
        line = QFontMetricsF(dlg.font()).height()
        short = round(line * 18)                   # ~18 text lines: a short laptop screen at a big dial
        assert short < dlg.sizeHint().height(), "premise: the form is taller than the short screen"
        dlg.resize(dlg.width(), short)
        _pump()
        assert dlg.height() <= short, f"the dialog cannot be {short}px tall (it stays {dlg.height()}px)"
        body = dlg.findChild(widgets.ScrollBody)
        assert body is not None and body.verticalScrollBar().maximum() > 0, "the form does not scroll"
        ok = _ok(dlg)
        assert ok.isVisible() and ok.mapTo(dlg, QPoint(0, ok.height())).y() <= dlg.height(), \
            "OK is below the dialog's bottom edge"
    _journey_dialog(win, steps)


def test_a_refused_box_below_the_fold_is_scrolled_into_view(win):
    """On a short screen the box at fault can sit below the fold; setFocus alone never scrolls, so the
    author was told to fix a box they could not see. The refusal brings it into the body's viewport."""
    def steps(dlg):
        _kind(dlg, "Bare")
        line = QFontMetricsF(dlg.font()).height()
        dlg.resize(dlg.width(), round(line * 18))
        _pump()
        body = dlg.findChild(widgets.ScrollBody)
        body.verticalScrollBar().setValue(0)
        _pump()
        _box(dlg, "Hub name").setText("My Hub")
        box = _box(dlg, "Scenario")                # the lowest box Bare shows
        vp = body.viewport()
        top = box.mapTo(vp, QPoint(0, 0)).y()
        assert top + box.height() > vp.height(), "premise: the Scenario box starts below the fold"
        box.setText("soon")
        _refused(dlg, "Scenario", "Scenario", "whole number")
        top = box.mapTo(vp, QPoint(0, 0)).y()
        assert 0 <= top and top + box.height() <= vp.height(), \
            f"the refused box is out of view (top {top}, viewport {vp.height()})"
    _journey_dialog(win, steps)


@pytest.mark.parametrize("kind", ["Bare", "Multi", "World Hub"])
def test_new_journey_at_its_own_size_hint_does_not_scroll(win, kind):
    """ScrollBody hints its WHOLE content (a bare QScrollArea caps its hint at 24 lines), so a dialog given
    the height it asks for shows every row unscrolled -- and fit_dialog gives it that whenever the screen
    has the room. Asked as a RELATION of the dialog to its own hint, not of the hint to a screen: the
    offscreen screen is fiction, and a hint a few px short (a dialog that opens scrolled on a roomy
    monitor) passed the screen-relative form of this fence."""
    def steps(dlg):
        _kind(dlg, kind)
        want = dlg.sizeHint().height()
        dlg.resize(dlg.width(), want)
        _pump()
        assert dlg.height() == want, f"premise: the dialog took its own hint ({dlg.height()} != {want})"
        bar = dlg.findChild(widgets.ScrollBody).verticalScrollBar()
        assert bar.maximum() == 0, f"at its own hint the body still scrolls {bar.maximum()}px"
    _journey_dialog(win, steps)


def test_a_scroll_body_hint_follows_its_content(app, qt_drain):
    """A QScrollArea never re-asks its own size when its widget's layout changes, so the dialog around it
    kept the hint of the content it OPENED with -- New Journey's Multi rows scrolled 30px at the dialog's
    own hint. Rows added to the body must reach the dialog's hint: a relation of the hint to the rows'
    own heights, no constant."""
    from PySide6.QtWidgets import QVBoxLayout, QWidget
    dlg = QDialog()
    dlg.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    outer = QVBoxLayout(dlg)
    content = QWidget()
    rows = QVBoxLayout(content)
    rows.addWidget(QLabel("first row"))
    outer.addWidget(widgets.ScrollBody(content), 1)
    try:
        dlg.show()
        _pump()
        before = dlg.sizeHint().height()
        dlg.resize(dlg.width(), before * 6)        # room to spare: the rows below never bring the bar out (a bar
        _pump()                                    # that appears changes the width, which re-reads the hint anyway)
        bar = dlg.findChild(widgets.ScrollBody).verticalScrollBar()
        added = [QLabel(f"row {i}") for i in range(6)]
        for lb in added:
            rows.addWidget(lb)
        _pump()
        assert not bar.isVisible(), "premise: the rows fit -- only the content's own change can move the hint"
        grown = dlg.sizeHint().height() - before
        need = sum(lb.sizeHint().height() for lb in added) + len(added) * max(0, rows.spacing())
        assert grown >= need, f"six rows added {need}px of content; the dialog's hint grew {grown}px"
    finally:
        dlg.hide()
        dlg.deleteLater()
        qt_drain()


def test_a_taller_kind_grows_the_dialog_while_the_screen_has_room(win, monkeypatch):
    """New Journey is sized for the kind it opens on (a World Hub). Multi shows more rows: on a screen with room
    the dialog grows to show them unscrolled. The screen's room is pinned through ``widgets.screen_room``
    (the one clamp fit_dialog and grow_to_fit share) -- the offscreen screen is too short to have room."""
    monkeypatch.setattr(widgets, "screen_room", lambda w: QSize(4000, 3000))

    def steps(dlg):
        body = dlg.findChild(widgets.ScrollBody)
        assert body.verticalScrollBar().maximum() == 0, "premise: the dialog opens unscrolled with room to spare"
        before = dlg.height()
        _kind(dlg, "Multi")
        _pump()
        bar = body.verticalScrollBar()
        assert dlg.height() > before, "premise: Multi is the taller kind"
        assert bar.maximum() == 0, f"Multi's rows scroll {bar.maximum()}px in a dialog with room to grow"
    _journey_dialog(win, steps)


def test_the_scrolling_body_keeps_a_gutter_before_its_scrollbar(win):
    """When the body scrolls, its content stops short of the scroll bar by the form's own gap -- the gap
    between a label and its box -- instead of running into the bar's track. Read as the viewport's right
    edge against the bar's left (the boxes live in the viewport); the boxes themselves are checked too
    where the content fits its viewport (native -- offscreen's fictional font widths overflow it)."""
    def steps(dlg):
        _kind(dlg, "Bare")
        line = QFontMetricsF(dlg.font()).height()
        dlg.resize(dlg.width(), round(line * 18))
        _pump()
        body = dlg.findChild(widgets.ScrollBody)
        bar, vp = body.verticalScrollBar(), body.viewport()
        assert bar.isVisible(), "premise: the short dialog scrolls"
        gap = max(1, body.widget().layout().horizontalSpacing())
        bar_left = bar.mapTo(dlg, QPoint(0, 0)).x()
        vp_right = vp.mapTo(dlg, QPoint(vp.width(), 0)).x()
        assert bar_left - vp_right >= gap, \
            f"the content ends {bar_left - vp_right}px from the scroll bar (the form's gap is {gap}px)"
        if body.widget().width() <= vp.width():
            rows = [_box(dlg, lb) for lb in ("Hub name", "Hub field id", "Entry field id", "Scenario")]
            rows += [rb for rb in dlg.findChildren(QRadioButton) if rb.isVisible()]
            for w in rows:
                right = w.mapTo(dlg, QPoint(w.width(), 0)).x()
                assert bar_left - right >= gap, \
                    f"{type(w).__name__} ends {bar_left - right}px from the scroll bar (the gap is {gap}px)"
        dlg.resize(dlg.width(), dlg.sizeHint().height())    # room again: the bar goes, and the gutter with it
        _pump()
        assert not bar.isVisible() and body.viewportMargins().right() == 0, \
            "the gutter stayed after the bar went: the boxes stop short of OK / Cancel's edge"
    _journey_dialog(win, steps)


# ---------------------------------------------------------------- N3: the journey-global flags write
def test_journey_flags_go_through_the_guarded_hub_writer(win, tmp_path, monkeypatch):
    """The write itself is guarded, not just the door to it: a hub that is fine when the flags editor
    opens and protected by the time it saves is still refused AT the write."""
    from ff9mapkit import fsutil
    hub = _open_hub(win, tmp_path)
    win._edit_shared_flags = lambda *a, **k: [{"name": "met_quina", "index": 12000}]
    shown = []
    win._show_problems = lambda verdict, probs: shown.append(" ".join(p.message for p in probs))
    answers = iter([None])                     # the pre-check passes; every later ask says protected
    monkeypatch.setattr(shell, "protected_reason",
                        lambda p: next(answers, "that is a bundled example -- edit a copy"))
    win.on_journey_shared_flags()
    assert hub.read_text(encoding="utf-8") == _HUB, "the flags were written over a protected hub"
    assert shown and "protected" in shown[-1]

    monkeypatch.setattr(shell, "protected_reason", lambda p: None)
    wrote = []
    real = fsutil.atomic_write_text
    monkeypatch.setattr(fsutil, "atomic_write_text", lambda p, *a, **k: (wrote.append(Path(p)), real(p, *a, **k)))
    win.on_journey_shared_flags()
    assert 'name = "met_quina"' in hub.read_text(encoding="utf-8")
    assert wrote == [hub], "the flags write was not atomic"
    assert win.manifest.flags == [{"name": "met_quina", "index": 12000}]


def test_the_library_flags_writer_is_atomic_and_parse_checked(tmp_path, monkeypatch):
    from ff9mapkit import fsutil, journey as J
    hub = tmp_path / "journeys.toml"
    hub.write_text(_HUB, encoding="utf-8")
    wrote = []
    real = fsutil.atomic_write_text
    monkeypatch.setattr(fsutil, "atomic_write_text", lambda p, *a, **k: (wrote.append(Path(p)), real(p, *a, **k)))
    J.set_manifest_flags(hub, [{"name": "met_quina", "index": 12000}])
    assert wrote == [hub]
    assert J.load_journeys(hub).flags == [{"name": "met_quina", "index": 12000}]
    assert J.set_manifest_flags_text(_HUB, [{"name": "met_quina", "index": 12000}]) == \
        hub.read_text(encoding="utf-8")

    # the PARSE half: a result that no longer parses is refused and nothing is written
    broken = _HUB + "\n[hub\n"
    hub.write_text(broken, encoding="utf-8")
    wrote.clear()
    with pytest.raises(J.JourneyError, match="would no longer parse"):
        J.set_manifest_flags(hub, [{"name": "met_quina", "index": 12000}])
    assert wrote == [] and hub.read_text(encoding="utf-8") == broken


def test_the_library_flags_writer_refuses_a_protected_path():
    """The library writer refuses what the shell's writer refuses -- a bundled example -- before it reads
    or writes anything. The REAL ``protected_reason`` on a path under the bundled examples folder that does
    not exist: a writer without the guard would reach for the file and raise FileNotFoundError instead."""
    import ff9mapkit
    from ff9mapkit import journey as J
    from ff9mapkit.editor.model import protected_reason
    p = Path(ff9mapkit.__file__).resolve().parent.parent / "examples" / "no_such_hub_b7" / "journeys.toml"
    assert protected_reason(p), "premise: the bundled examples folder is protected"
    with pytest.raises(J.JourneyError, match="protected"):
        J.set_manifest_flags(p, [{"name": "met_quina", "index": 12000}])
    assert not p.parent.exists()


def test_a_protected_hub_is_said_before_the_flags_editor_opens(win, tmp_path, monkeypatch):
    """The shared-flags editor is its own modal: refusing only at the write threw away every flag the
    author had just entered. A hub nothing can be written to is said BEFORE the editor opens."""
    hub = _open_hub(win, tmp_path)
    opened = []
    win._edit_shared_flags = lambda *a, **k: opened.append(a) or [{"name": "met_quina", "index": 12000}]
    shown = []
    win._show_problems = lambda verdict, probs: shown.append(" ".join(p.message for p in probs))
    monkeypatch.setattr(shell, "protected_reason", lambda p: "that is a bundled example -- edit a copy")
    win.on_journey_shared_flags()
    assert not opened, "the flags editor opened on a hub its edits cannot be saved to"
    assert shown and "bundled example" in shown[-1] and "copy" in shown[-1].lower(), shown
    assert hub.read_text(encoding="utf-8") == _HUB
