"""Wave-2 GUI wiring fences: that wave-1's shared widgets are actually SPENT at every call site.

The study's recurring defect is "a correct mechanism unspent by the call site" -- a good widget that a
caller reimplements or ignores. Wave 1 built widgets.id_field / pack.check_custom_id / widgets.
region_catalog_list / widgets.empty_state; this wave wires them in. So these fence the WIRING, not the
widgets (their own tests live in test_workspace_widgets.py):

  * the empty-stage navigator: no project -> the tree stack shows the teaching empty-state, not a void;
  * the Co-op cross-links + the Home Co-op row (Co-op is a play session, filed under Ship);
  * the FieldIdField call sites: one band lesson, one shared validator, at every id input;
  * the shared region-catalog picker in BOTH dialogs (Import gains Select all/none; shell gains counts).

Headless (offscreen). Every fixture PINS prefs._path to a scratch file for its whole (function-scoped)
life -- the recurring disease is a test that reads or writes the developer's real prefs.json. No
width-to-constant assertions (the offscreen font DB stubs absolute advances); every fence asserts a LAW
a no-op would fail, not a pixel or a row string.
"""
from __future__ import annotations

import os
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from pathlib import Path                                              # noqa: E402

from PySide6.QtCore import Qt                                        # noqa: E402
from PySide6.QtWidgets import (QApplication, QDialog, QLabel,        # noqa: E402
                               QListWidget, QPushButton, QTreeWidgetItem)

from ff9mapkit import pack                                           # noqa: E402
from ff9mapkit.editor.theme import pick_palette                     # noqa: E402
from ff9mapkit.workspace import shell, widgets                      # noqa: E402
from ff9mapkit.workspace.builddoc import BuildDoc                   # noqa: E402
from ff9mapkit.workspace.coopdoc import CoopDoc                     # noqa: E402
from ff9mapkit.workspace.importdoc import ImportDoc                 # noqa: E402

_REPO = Path(__file__).resolve().parents[2]
_KIT = _REPO / "ff9mapkit"


@pytest.fixture(scope="module")
def app():
    # QApplication is a process singleton and touches no prefs -- module scope is safe (it is not a
    # prefs-bearing fixture, so it can't leak the developer's prefs across the function-scoped pin below).
    return QApplication.instance() or QApplication([])


@pytest.fixture
def pin_prefs(tmp_path, monkeypatch):
    """THE RECURRING DISEASE, fenced: never read or write the developer's real prefs.json. Pinned for the
    whole life of this function-scoped fixture, so Workspace/doc construction + any handler stays isolated."""
    from ff9mapkit import prefs
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    return tmp_path


def _stub_run(*a, **k):
    return True


def _win(app, pin_prefs):
    return shell.Workspace(pick_palette("dark"))


def _find_link(doc, href):
    for lb in doc.findChildren(QLabel):
        if f'href="{href}"' in lb.text():
            return lb
    return None


# ------------------------------------------------------------------ item 1: the empty-stage navigator
def test_navigator_shows_the_empty_state_until_a_project_loads(app, pin_prefs):
    w = _win(app, pin_prefs)
    # fresh window, nothing open -> the void speaks: the stack shows the empty-state, a filter over a void
    # is misleading so it hides too.
    assert w.tree.topLevelItemCount() == 0
    assert w._nav_stack.currentWidget() is w._nav_empty
    assert w.tree_filter.isHidden(), "no filter box over an empty navigator"
    # a project loads (any top-level row) -> the tree returns and the filter comes back. The tree model's
    # row signals drive the swap, so this must flip with no explicit call.
    w.tree.addTopLevelItem(QTreeWidgetItem(["a field"]))
    assert w._nav_stack.currentWidget() is w.tree
    assert not w.tree_filter.isHidden()
    # ...and closing back to empty returns the empty-state (the open/close path is symmetric)
    w.tree.clear()
    assert w._nav_stack.currentWidget() is w._nav_empty
    assert w.tree_filter.isHidden()


def test_navigator_empty_state_uses_the_shared_teaching_grammar(app, pin_prefs):
    w = _win(app, pin_prefs)
    labels = {lb.property("role"): lb for lb in w._nav_empty.findChildren(QLabel)}
    assert labels["empty_title"].text() == "Nothing open yet"
    assert labels["empty_glyph"].accessibleName() == "", "the glyph is decorative -- not announced"
    assert "caption" in labels, "the teach line rides as a measured caption (inside the measure)"


# ------------------------------------------------------------------ item 2: Co-op wayfinding
def test_build_and_coop_cross_link_each_other(app, pin_prefs):
    fired = []
    b = BuildDoc(pick_palette("dark"), _REPO, run=_stub_run, problems=lambda *a, **k: None,
                 on_coop=lambda: fired.append("coop"))
    link = _find_link(b, "coop")
    assert link is not None and link.property("role") == "muted", "the cross-link is quiet-tier (no accent)"
    assert link.textInteractionFlags() & Qt.TextInteractionFlag.LinksAccessibleByKeyboard, \
        "the cross-link is a keyboard Tab stop, not mouse-only (a11y)"
    link.linkActivated.emit("coop")
    assert fired == ["coop"], "the Build & Deploy header link navigates to Co-op"

    c = CoopDoc(pick_palette("dark"), _KIT, run=_stub_run, on_build=lambda: fired.append("build"))
    c._poll.stop()                                    # don't leave the 2s status poll running past the test
    clink = _find_link(c, "build")
    assert clink is not None and clink.property("role") == "muted"
    assert clink.textInteractionFlags() & Qt.TextInteractionFlag.LinksAccessibleByKeyboard, \
        "the cross-link is a keyboard Tab stop, not mouse-only (a11y)"
    clink.linkActivated.emit("build")
    assert fired == ["coop", "build"], "the Co-op header link navigates to Build & Deploy"


def test_no_cross_link_without_a_nav_callback(app, pin_prefs):
    # the guard: a doc built without the shell's nav lambda renders NO dangling link (it can't navigate).
    b = BuildDoc(pick_palette("dark"), _REPO, run=_stub_run, problems=lambda *a, **k: None)
    assert _find_link(b, "coop") is None


def test_home_carries_a_coop_nav_row(app, pin_prefs):
    w = _win(app, pin_prefs)
    btns = [b for b in w._welcome_tab.findChildren(QPushButton) if b.text() == "Go to Co-op"]
    assert btns, "Home has a Co-op entry row (it was conspicuously absent from the object index)"
    btns[0].click()
    assert w.tabs.currentWidget() is w.coop_doc, "the Home Co-op row navigates to the Co-op tab"


# ------------------------------------------------------------------ item 3: one band lesson, one validator
def test_new_field_rejects_an_out_of_band_id_in_the_shared_voice(app, pin_prefs, tmp_path):
    w = _win(app, pin_prefs)
    with pytest.raises(ValueError) as ei:
        w._new_field("TESTROOM", str(tmp_path), field_id=3999)
    msg = str(ei.value).lower()                         # the New dialogs say it as a sentence (audit N1)
    # the shared check_custom_id voice, not a hand-copied string -- names the input + teaches the band
    assert "field id" in msg and "custom band" in msg


def test_new_journey_hub_and_entry_ids_use_the_shared_validator(app, pin_prefs, tmp_path):
    w = _win(app, pin_prefs)
    with pytest.raises(ValueError) as ei:
        w._new_journey("Hub", str(tmp_path), hub_id=99999)
    assert "hub field id" in str(ei.value).lower() and "custom band" in str(ei.value)
    with pytest.raises(ValueError) as ei2:
        w._new_journey("Hub", str(tmp_path), kind="bare", hub_id=4600, entry=1)
    assert "entry field id" in str(ei2.value).lower()


def test_add_region_journey_row_speaks_the_band_voice(app, pin_prefs):
    w = _win(app, pin_prefs)
    w.manifest = SimpleNamespace(journeys=[], rows=[])   # dialog-free core; no open hub file needed to reach the id check
    problems = []
    w._show_problems = lambda verdict, probs: problems.append((verdict, probs))
    ok = w._append_journey_row("dali", "Dali", "1", "")
    assert ok is False
    joined = " ".join(p.message for _v, probs in problems for p in probs).lower()
    assert "entry field id" in joined and "custom band" in joined


def test_import_fork_id_gets_the_band_caption_and_validator(app, pin_prefs, tmp_path):
    doc = ImportDoc(pick_palette("dark"), _KIT, run=_stub_run, problems=lambda *a, **k: None)
    # the previously caption-less fork-id box now carries the same band lesson the New pickers stamp
    caps = [lb for lb in doc.findChildren(widgets.Prose) if lb.text() == widgets.BAND_HINT]
    assert caps, "the Import fork-id box now teaches the custom band"
    # ...and validates at Import-time in the shared voice (it had NO band check before -- any number passed)
    doc.field.setText("100")
    doc.out.setText(str(tmp_path))
    doc.fid.setText("99999")
    warned = []
    doc._warn = lambda title, text: warned.append((title, text))
    doc.on_import()
    assert warned and "custom band" in warned[-1][1], "an out-of-band fork id is caught with the band lesson"


# ------------------------------------------------------------------ item 4: one region picker, both dialogs
def _fake_catalog(monkeypatch):
    from ff9mapkit import refarc
    arcs = [SimpleNamespace(key="evil_forest", name="Evil Forest", seed=250, members=[250, 251, 252], note="disc 1"),
            SimpleNamespace(key="ice_cavern", name="Ice Cavern", seed=300, members=[300, 301], note="")]
    monkeypatch.setattr(refarc, "load_region_catalog",
                        lambda: SimpleNamespace(title="FF9 Disc 1", arcs=arcs))


def _capture_dialog(monkeypatch):
    """Intercept the modal: capture the built QDialog and reject it instead of blocking on .exec().
    The intercept is a QDialog SUBCLASS swapped in for the two constructing modules' `QDialog` name
    (importdoc.open_region_catalog and shell._pick_regions both build `QDialog(self)` from their own
    module globals) -- built before any instance exists, never a patch of the live QDialog class (the
    shiboken override-cache poison, studies/pyside-gc-crash)."""
    from ff9mapkit.workspace import importdoc as importdoc_module
    captured = []

    class _CaptureReject(QDialog):
        def exec(self):
            captured.append(self)
            return QDialog.DialogCode.Rejected

    monkeypatch.setattr(importdoc_module, "QDialog", _CaptureReject)
    monkeypatch.setattr(shell, "QDialog", _CaptureReject)
    return captured


def test_import_region_catalog_uses_the_shared_builder_and_gains_select_all(app, pin_prefs, monkeypatch):
    _fake_catalog(monkeypatch)
    captured = _capture_dialog(monkeypatch)
    doc = ImportDoc(pick_palette("dark"), _KIT, run=_stub_run, problems=lambda *a, **k: None)
    doc.open_region_catalog()
    dlg = captured[0]
    lst = dlg.findChildren(QListWidget)[0]
    assert any("fields" in lst.item(i).text() for i in range(lst.count())), "Import shows the member count"
    names = {b.text() for b in dlg.findChildren(QPushButton)}
    assert {"Select all", "Select none"} <= names, "Import GAINED Select all/none from its twin"
    # assert the LAW (a click checks the rows), not the button label
    [b for b in dlg.findChildren(QPushButton) if b.text() == "Select all"][0].click()
    assert all(lst.item(i).checkState() == Qt.CheckState.Checked for i in range(lst.count()))
    [b for b in dlg.findChildren(QPushButton) if b.text() == "Select none"][0].click()
    assert all(lst.item(i).checkState() == Qt.CheckState.Unchecked for i in range(lst.count()))


def test_shell_region_picker_gains_field_counts(app, pin_prefs, monkeypatch):
    _fake_catalog(monkeypatch)
    captured = _capture_dialog(monkeypatch)
    w = _win(app, pin_prefs)
    w._pick_regions()
    dlg = captured[0]
    lst = dlg.findChildren(QListWidget)[0]
    # the shell picker was count-less before; the shared builder gives it Import's field counts
    assert any("fields" in lst.item(i).text() for i in range(lst.count())), "the shell picker now shows counts"


def test_new_campaign_first_id_uses_the_shared_validator(app, pin_prefs, tmp_path):
    # the UX-pass catch: New Campaign's 'First field id' was the LONE id box still outside id_field /
    # check_custom_id -- a real-band 100 sailed through to campaign.new_campaign with no band lesson
    w = _win(app, pin_prefs)
    with pytest.raises(ValueError) as ei:
        w._new_campaign("Camp", str(tmp_path), id_base=100)
    msg = str(ei.value).lower()
    assert "first field id" in msg and "custom band" in msg


def test_the_toolbar_overflow_door_is_a_visible_themed_button(app, pin_prefs):
    # Squeezed (narrow window / CALIBRE 150), Qt folds the toolbar tail -- Refresh/Lint/Info Hub/
    # Search/Settings -- into the extension button, whose default arrow painted INVISIBLY: the app's
    # discoverability features vanished with no door. It must carry the themed icon + an a11y name.
    from PySide6.QtWidgets import QStyle, QToolButton
    shell._apply_app_theme(app, pick_palette("dark"))  # the production style (Fusion + the extent fix)
    w = _win(app, pin_prefs)
    ext = w.findChild(QToolButton, "qt_toolbar_ext_button")
    assert ext is not None, "Qt's toolbar extension button exists from construction"
    assert not ext.icon().isNull(), "the overflow door carries the themed icon (the default was invisible)"
    assert ext.accessibleName() == "More toolbar items"
    # the layout SIZES AND PLACES the door from this metric -- a widget minimum cannot fix it (probed:
    # the widened button hung 9px off the window edge). Fusion's 12px cannot hold a glyph.
    assert app.style().pixelMetric(QStyle.PixelMetric.PM_ToolBarExtensionExtent, None, w) >= 24


# ------------------------------------------------------------------ the paint-template handoff
def test_paint_template_row_is_gated_on_a_camera_and_runs_the_verb(app, pin_prefs, tmp_path):
    """`ff9mapkit paint-template` had ZERO Workspace call sites (click-authoring PLAN.md rung 7's
    standing note) -- the 'how do I paint art for this room' answer nobody could discover. The
    Ctrl-K row is the Editor-side call site: gated on the open field carrying a [camera] (the
    verb's own refusal condition, checked here so a doomed job is never offered), and it hands
    run_job the exact one-path argv with the paint-over workflow in ok_next."""
    import sys as _sys

    w = _win(app, pin_prefs)
    def _rows():
        return [(lbl, cb) for lbl, _k, cb in w._command_index() if lbl.startswith("Paint template")]
    assert not _rows(), "nothing open -> no row"
    nocam = tmp_path / "nocam" / "nocam.field.toml"
    nocam.parent.mkdir(parents=True)
    nocam.write_text('[field]\nid = 30990\nname = "NOCAM"\narea = 11\n', encoding="utf-8")
    assert w.open_field(nocam)
    assert not _rows(), "no [camera] -> the verb would refuse -> no row offered"
    cam = tmp_path / "cam" / "cam.field.toml"
    cam.parent.mkdir(parents=True)
    cam.write_text('[field]\nid = 30991\nname = "CAM"\narea = 11\n\n[camera]\npitch = 48.0\n',
                   encoding="utf-8")
    assert w.open_field(cam)
    rows = _rows()
    assert len(rows) == 1 and "CAM" in rows[0][0]
    calls = []
    w.run_job = lambda argv, **kw: (calls.append((list(argv), kw)), True)[1]
    rows[0][1]()
    argv, kw = calls[0]
    assert argv == [_sys.executable, "-m", "ff9mapkit", "paint-template", str(cam.resolve())]
    # the ok_next carries the paint-over workflow: the composer's two art files, by name
    assert "art/back.png" in kw["ok_next"] and "art/floor.png" in kw["ok_next"]


@pytest.mark.parametrize("theme", ["light", "dark", "mist", "dracula"])
def test_a_disabled_tool_segment_looks_disabled(app, theme):
    """T28: ToolStrip segments are ``#railSeg``, whose id-scoped rule OUT-RANKS the generic
    ``QToolButton:disabled`` (and that rule's ``$muted`` is the resting segment's colour anyway),
    so a disabled tool was pixel-identical to a clickable one. Proven from pixels: the SAME label
    in the same unchecked state, enabled vs disabled, under the real sheet on an ancestor (the
    app's structure -- a bare widget would measure Fusion), must render differently, and the
    disabled ink must sit closer to its ground than the enabled ink does."""
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    from ff9mapkit.editor.theme import _contrast as contrast
    from ff9mapkit.workspace.shell import _apply_app_theme
    from ff9mapkit.workspace.style import qss

    pal = pick_palette(theme)
    _apply_app_theme(app, pal)
    host = QWidget()
    host.setStyleSheet(qss(pal))
    lay = QVBoxLayout(host)
    strips = []
    for _ in range(2):
        s = widgets.ToolStrip([("a", "Floor", ""), ("b", "Regions", "")], initial="a")
        lay.addWidget(s)
        strips.append(s)
    strips[1].button("b").setEnabled(False)
    host.show()
    app.processEvents()
    on, off = (s.button("b") for s in strips)
    assert on.size() == off.size()
    from PySide6.QtCore import QPoint, QRect

    def shot(btn):                       # through the HOST: a segment's ground is transparent,
        return host.grab(QRect(btn.mapTo(host, QPoint(0, 0)), btn.size())).toImage()  # its own
    a, b = shot(on), shot(off)           # grab would read that as black
    diff = sum(a.pixelColor(x, y) != b.pixelColor(x, y)
               for y in range(a.height()) for x in range(a.width()))
    assert diff > 20, f"{theme}: a disabled segment renders like an enabled one ({diff} px)"

    def ink_contrast(img):
        ground = img.pixelColor(2, img.height() // 2)
        best = 1.0
        for y in range(img.height()):
            for x in range(img.width()):
                best = max(best, contrast(img.pixelColor(x, y).name(), ground.name()))
        return best

    assert ink_contrast(b) < ink_contrast(a), theme
    host.hide()


# --------------------------------------------------------------- batch 3, the final review
@pytest.mark.parametrize("theme", ["light", "dark", "mist", "dracula"])
@pytest.mark.parametrize("kind", ["radio", "check"])
def test_a_disabled_radio_or_checkbox_in_a_tool_row_looks_disabled(app, theme, kind):
    """Beside a dimmed tool segment (T28), a disabled NPC / Prop radio kept its label at full
    contrast: only the indicator dimmed, so the row read 'Place is off' and 'NPC is ready' at
    once. Measured on the LABEL alone (the indicator already differed).

    Scoped to the tool rows (widgets.SpillRow), NOT app-wide: on the Build tab an app-wide rule
    left a disabled option's title fainter than the caption under it, and elsewhere a disabled
    checkbox's label is a sentence the author still has to read."""
    from PySide6.QtCore import QPoint, QRect
    from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QRadioButton, QVBoxLayout, QWidget

    from ff9mapkit.editor.theme import _contrast as contrast
    from ff9mapkit.workspace.shell import _apply_app_theme
    from ff9mapkit.workspace.style import qss

    pal = pick_palette(theme)
    _apply_app_theme(app, pal)
    host = QWidget()
    host.setStyleSheet(qss(pal))
    lay = QVBoxLayout(host)
    cls = QRadioButton if kind == "radio" else QCheckBox
    lead = QWidget()
    row = QHBoxLayout(lead)
    on, off = cls("Arrival"), cls("Arrival")
    off.setEnabled(False)
    row.addWidget(on)
    row.addWidget(off)
    lay.addWidget(widgets.SpillRow(lead, QWidget()))
    plain = cls("Arrival")                             # the same control OUTSIDE a tool row
    plain.setEnabled(False)
    lay.addWidget(plain)
    host.show()
    app.processEvents()

    def label_ink(w):
        left = w.height() + 8                          # past the indicator and its spacing
        img = host.grab(QRect(w.mapTo(host, QPoint(left, 0)),
                              w.size() - type(w.size())(left, 0))).toImage()
        ground = img.pixelColor(img.width() - 2, img.height() // 2)
        return max(contrast(img.pixelColor(x, y).name(), ground.name())
                   for y in range(img.height()) for x in range(img.width()))

    assert label_ink(off) < label_ink(on) - 1.0, (theme, kind, label_ink(on), label_ink(off))
    assert label_ink(plain) > label_ink(off) + 1.0, (theme, kind, label_ink(plain), label_ink(off))
    host.hide()


# --------------------------------------------------------------- batch 5, the Cutscene ladder
@pytest.mark.parametrize("theme", ["light", "dark", "mist", "dracula"])
def test_the_selected_cutscene_step_and_a_disabled_row_tool_read_from_pixels(app, theme, tmp_path):
    """C24: the selected step row showed only a glyph the storyboard replaced. Its card is now the
    rail's selected idiom (an id + property rule that must OUT-RANK the generic card rule) -- the
    same card, selected vs not, must render a different ground, also while the storyboard marks a
    beat. C37: a disabled row tool (up on row 0) must read fainter than the same enabled tool."""
    import tomllib

    from PySide6.QtCore import QPoint, QRect
    from PySide6.QtWidgets import QPushButton

    from ff9mapkit.editor.theme import _contrast as contrast
    from ff9mapkit.workspace.cutscenedoc import CutsceneDoc
    from ff9mapkit.workspace.shell import _apply_app_theme
    from ff9mapkit.workspace.style import qss

    pal = pick_palette(theme)
    _apply_app_theme(app, pal)
    doc = CutsceneDoc(pal)
    doc.setStyleSheet(qss(pal))
    doc.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    doc.resize(1500, 700)                              # (wide: a narrow step list folds Move up into a menu)
    doc.show()
    toml = ('[field]\nname = "S"\n\n[[cutscene]]\nsteps = [ { say = "a" }, { say = "b" }, '
            '{ say = "c" } ]\n')
    doc.show_field("S", tomllib.loads(toml), tmp_path / "S.field.toml")
    doc._on_step_select(1)
    app.processEvents()

    def ground(row):                                   # a pixel of the card's own fill, inside
        img = doc.grab(QRect(row.mapTo(doc, QPoint(0, 0)), row.size())).toImage()   # its border
        return img.pixelColor(img.width() - 6, img.height() // 2).name()

    for board in (False, True):
        doc.board_btn.setChecked(board)
        app.processEvents()
        rows = doc.ladder._rows
        assert ground(rows[1]) != ground(rows[0]), (theme, board, "the selection is invisible")
        assert ground(rows[0]) == ground(rows[2])

    def ink(btn):
        img = doc.grab(QRect(btn.mapTo(doc, QPoint(0, 0)), btn.size())).toImage()
        g = img.pixelColor(1, img.height() // 2).name()
        return max(contrast(img.pixelColor(x, y).name(), g)
                   for y in range(img.height()) for x in range(img.width()))

    ups = [next(b for b in r.findChildren(QPushButton) if b.property("tool") == "↑")
           for r in (doc.ladder._rows[0], doc.ladder._rows[2])]
    assert not ups[0].isEnabled() and ups[1].isEnabled()
    assert ink(ups[0]) < ink(ups[1]) - 1.0, (theme, ink(ups[0]), ink(ups[1]))
    doc.hide()
    doc.instruments.setParent(None)


# ------------------------------------------- each fork gets its own folder; an overwrite asks (audit H5)
def test_import_writes_each_source_to_its_own_folder_and_asks_before_overwriting(app, pin_prefs, tmp_path):
    """One shared default "imported" folder meant a second fork overwrote the first fork's art and files."""
    doc = ImportDoc(pick_palette("dark"), _KIT, run=_stub_run, problems=lambda *a, **k: None)
    doc.proj_base = tmp_path                           # never the checkout's own parent
    doc.field.setText("100")
    first = doc.out.text()
    doc.field.setText("300")
    assert doc.out.text() != first and doc.out.text().endswith("300"), "the default follows the source"
    doc.out.setText(str(tmp_path / "mine"))
    doc._out_typed(doc.out.text())                     # what textEdited delivers for a typed path
    doc.field.setText("400")
    assert doc.out.text() == str(tmp_path / "mine"), "a path the user chose is never re-derived"

    (tmp_path / "mine").mkdir()
    (tmp_path / "mine" / "FIRST.field.toml").write_text("[field]\nid = 4003\n", encoding="utf-8")
    doc.fid.setText("4003")
    asked, runs = [], []
    doc._run = lambda argv, **kw: runs.append(argv) or True
    doc._confirm = lambda title, text: asked.append(text) or False
    doc.on_import()
    assert asked and "FIRST.field.toml" in asked[-1], "importing over an existing fork asks first"
    assert not runs, "No starts nothing"
    doc._confirm = lambda title, text: True
    doc.on_import()
    assert runs, "Yes imports"


# ------------------------------------------- "Close every exit" rides a re-authorable fork, never a verbatim one
def test_import_close_every_exit_box(app, pin_prefs, tmp_path):
    """The Import tab's Close-every-exit box adds --close-exits to a re-authorable fork; on a verbatim fork
    (which the CLI refuses it for) the box hides with the carry box and its tick is dropped from the argv."""
    doc = ImportDoc(pick_palette("dark"), _KIT, run=_stub_run, problems=lambda *a, **k: None)
    doc.proj_base = tmp_path
    doc.field.setText("350")
    doc.out.setText(str(tmp_path / "f"))
    doc.fid.setText("4003")
    runs = []
    doc._run = lambda argv, **kw: runs.append(list(argv)) or True
    doc._confirm = lambda title, text: True
    doc.show()
    assert not doc.close_exits.isChecked(), "off by default: an import keeps its exits open"
    doc.mode_authorable.setChecked(True)
    doc.close_exits.setChecked(True)
    assert doc.close_exits.isVisibleTo(doc), "shown for a re-authorable fork"
    doc.on_import()
    assert runs and "--close-exits" in runs[-1], runs
    doc.mode_verbatim.setChecked(True)
    assert not doc.close_exits.isVisibleTo(doc), "hidden for a verbatim fork, with the rest of the carry box"
    doc.on_import()
    assert "--verbatim" in runs[-1] and "--close-exits" not in runs[-1], runs[-1]
    doc.hide()
