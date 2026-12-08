"""Dialog lifetime fences, batch 9 (GUI audit, the dialogs lane): every modal dialog the Workspace builds is
freed once it closes.

* D1 -- a dialog built with a parent lives as long as that parent unless something deletes it, so every open
  of one nobody freed left one more behind for the session, holding its widgets and whatever services were
  wired into it: each New Field / Campaign / Journey, journey row / seed / tuning editor, region picker,
  shared-flags table, logic and chocobo editor, every form Browse… catalog picker, the battle and build
  pickers, the floorplan and trace prompts, the import catalogs and the unsaved-changes boxes. Batches 7-8
  freed a handful through ``Workspace._exec_and_free`` and a second helper of the same shape in forms_qt.
  There is now ONE freer, ``widgets.exec_and_free`` (the Workspace method is a thin call through its
  ``_run_dialog`` seam), and every construction site spends it -- reading what it needs from the dialog's
  widgets FIRST, inside the helper, then freeing it. Setup & Health stays, on purpose: it is one reused
  instance that owns a setup process (the shell says why where it is built).
* D2 -- the call-site census: an AST scan of ``workspace/*.py`` finds every dialog construction (the four Qt
  dialogs, every class deriving from one, and every function that returns one it built) and fails on one
  with no free in the same function (the helper, ``deleteLater``, ``WA_DeleteOnClose``) that is not on the
  commented allow-list below -- so a new dialog cannot ship without a free. The scanner is calibrated on a
  source with known leaks before its verdict on the package counts, and a stale allow-list entry fails.
  The behavioural fences drive heavy dialogs through their real call sites (the shell's dialogs with
  services wired in, the battle and build pickers, the tuning dialog and its nested picker, message boxes
  whose clicked button must be read before the free, the form Browse… picker) and check that, once the
  dialog has closed and DeferredDelete has run, no dialog of that class is left under the window.

Offscreen; nothing here measures a width. Nothing reaches the developer's machine: the prefs store is the
root conftest's per-test pin, every install lookup lands on an EMPTY tmp game folder with the fall-through
closed (proven by ``test_no_test_here_finds_the_real_install``), files live under ``tmp_path``, and every
dialog is answered through an instance seam or a double swapped in by the importing module's NAME -- never a
patch of a Qt class. A dialog that runs modally past those seams is rejected by a watchdog and FAILS the
test instead of hanging it. Widgets are drained deterministically (THE GC-CHILD LAW).
"""
from __future__ import annotations

import ast
import functools
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6", reason="GUI extra not installed")

import shiboken6                                                              # noqa: E402
from PySide6.QtCore import QCoreApplication, QEvent, QTimer                   # noqa: E402
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QLineEdit,   # noqa: E402
                               QMessageBox, QPushButton, QWidget)

from ff9mapkit import prefs                                                   # noqa: E402
from ff9mapkit.editor.theme import pick_palette                               # noqa: E402
from ff9mapkit.workspace import anim, shell, widgets                          # noqa: E402

_WS = Path(widgets.__file__).resolve().parent                # ff9mapkit/ff9mapkit/workspace


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_real_install(tmp_path_factory, monkeypatch):
    """NEVER THE REAL INSTALL: a Workspace looks for the game while it builds. Every lookup lands on an EMPTY
    tmp game folder (made first: find_game_path trusts a path only when it exists), the fall-through (user
    config, registry, Steam, the default path) is closed, the mod-folder probe answers "no game", and the undo
    cache and the deploy-target probe answer from tmp / the stock folder (test_workspace_shell_docs_b8's pin)."""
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


def test_no_test_here_finds_the_real_install(app, _no_real_install):
    from ff9mapkit import config
    from ff9mapkit.editor import jobs
    game, scroll = _no_real_install
    assert config.find_game_path(None) == game.resolve()
    assert jobs.detect_game_mod(None) is None
    assert jobs.scroll_out_dir(None) == scroll


@pytest.fixture(autouse=True)
def _no_modal_past_the_seam(app):
    """A dialog that runs MODALLY hangs a test. Every dialog here is answered through a seam or a double; a
    modal widget seen on a tick is rejected (the test goes on) and the test FAILS, naming it -- so a free
    undone back to a bare ``exec()`` fails instead of hanging."""
    seen = []

    def _tick():
        w = QApplication.activeModalWidget()
        if w is None:
            return
        seen.append(w.windowTitle() or type(w).__name__)
        if isinstance(w, QDialog):
            w.reject()
        else:
            w.close()

    timer = QTimer()
    timer.setInterval(1500)
    timer.timeout.connect(_tick)
    timer.start()
    yield
    timer.stop()
    if seen:
        pytest.fail(f"a dialog ran MODALLY past its seam ({', '.join(seen)}) -- the watchdog rejected it; "
                    "without it this test would have hung", pytrace=False)


@pytest.fixture(autouse=True)
def _teardown(qt_drain):
    """THE GC-CHILD LAW: widgets die parked, never under a forced GC pass."""
    yield
    qt_drain()


@pytest.fixture
def win(app, tmp_path, monkeypatch):
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    anim.set_enabled(False)
    w = shell.Workspace(pick_palette("dark"))
    w._last_new_dir = str(tmp_path)                    # the New pickers start here, never in the repo
    yield w
    w.hide()


def _flush():
    """Run what closing a dialog queued: its DeferredDelete (a test calls the opener outside any event loop,
    so only an explicit send delivers it -- the app's own loop does this when the handler returns)."""
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    QApplication.processEvents()


def _all_gone(dialogs):
    return not any(shiboken6.isValid(d) for d in dialogs)


# ===================================================================================== D2: the census
_BASES = frozenset({"QDialog", "QMessageBox", "QInputDialog", "QFileDialog"})
_FREERS = frozenset({"exec_and_free", "_exec_and_free"})       # widgets.exec_and_free / Workspace._exec_and_free

# Dialogs built WITHOUT a free in the same function, ON PURPOSE -- (file, function): why. Keep it short: every
# entry is a dialog the census cannot see die. A stale entry (the function no longer builds an unfreed dialog)
# fails test_the_allow_list_is_not_stale, so this list cannot rot into a hole.
_KEPT = {
    ("shell.py", "_open_setup"): "Setup & Health is ONE reused instance (self._setup_dlg): re-shown on every open, "
                                 "and it owns a setup process that may run on after a close",
    ("shell.py", "_smoke"): "the --smoke self-test builds pickers and libraries to probe their models and never "
                            "execs them; it runs once, in a process that exits",
}


def _callee(call):
    f = call.func
    return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None


def _base_name(node):
    return node.id if isinstance(node, ast.Name) else node.attr if isinstance(node, ast.Attribute) else None


def _own_nodes(fn):
    """``fn``'s nodes, not descending into a nested def or class (those are judged as functions of their own);
    a lambda is part of the function that holds it."""
    stack = list(ast.iter_child_nodes(fn))
    while stack:
        n = stack.pop()
        yield n
        stack.extend(c for c in ast.iter_child_nodes(n)
                     if not isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)))


def _frees(fn, var):
    """How ``fn`` frees the dialog bound to ``var``: "freer", "deleteLater", "WA_DeleteOnClose", "returned"
    (a factory: its callers owe the free), or "" for none."""
    for n in ast.walk(fn):
        if isinstance(n, ast.Return) and isinstance(n.value, ast.Name) and n.value.id == var:
            return "returned"
        if not isinstance(n, ast.Call):
            continue
        name = _callee(n)
        if name in _FREERS and n.args and isinstance(n.args[0], ast.Name) and n.args[0].id == var:
            return "freer"
        on_var = isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) and n.func.value.id == var
        if on_var and name == "deleteLater":
            return "deleteLater"
        if on_var and name == "setAttribute" and "WA_DeleteOnClose" in ast.unparse(n):
            return "WA_DeleteOnClose"
    return ""


def census(sources):
    """Every dialog construction in ``sources`` (``{file name: source text}``):
    ``[(file, line, function, constructor, how it is freed or "")]``. A constructor is one of the four Qt
    dialogs, a class deriving from one (to a fixpoint, across files), or a FACTORY -- a function that returns
    the dialog it built -- whose callers then owe the free."""
    trees = {name: ast.parse(src) for name, src in sources.items()}
    parents = {name: {c: p for p in ast.walk(t) for c in ast.iter_child_nodes(p)} for name, t in trees.items()}
    ctors = set(_BASES)
    grew = True
    while grew:                                        # every class deriving from a dialog class
        grew = False
        for t in trees.values():
            for n in ast.walk(t):
                if isinstance(n, ast.ClassDef) and n.name not in ctors and any(
                        _base_name(b) in ctors for b in n.bases):
                    ctors.add(n.name)
                    grew = True
    while True:                                        # ...and every function that hands one back
        sites = []
        for name, t in trees.items():
            for fn in ast.walk(t):
                if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                for n in _own_nodes(fn):
                    if not (isinstance(n, ast.Call) and _callee(n) in ctors):
                        continue
                    up = parents[name].get(n)
                    if isinstance(up, ast.Call) and _callee(up) in _FREERS and up.args and up.args[0] is n:
                        how = "freer"
                    elif isinstance(up, ast.Return):
                        how = "returned"
                    elif (isinstance(up, ast.Assign) and len(up.targets) == 1
                          and isinstance(up.targets[0], ast.Name)):
                        how = _frees(fn, up.targets[0].id)
                    else:
                        how = ""
                    sites.append((name, n.lineno, fn.name, _callee(n), how))
        factories = {s[2] for s in sites if s[4] == "returned"} - ctors
        if not factories:
            return sites
        ctors |= factories


@functools.cache
def _package_census():
    """The census of the real package (read once per run: parsing ~70k lines is the slow part)."""
    return census({p.name: p.read_text(encoding="utf-8") for p in sorted(_WS.glob("*.py"))})


_CALIBRATION = '''
class Picker(QDialog): ...
class CardPicker(Picker): ...

def freed(self):
    d = QDialog(self)
    return widgets.exec_and_free(d, d.result)

def freed_inline(self):
    return self._exec_and_free(CardPicker(self))

def freed_by_hand(self):
    box = QMessageBox(self)
    try:
        box.exec()
    finally:
        box.deleteLater()

def frees_itself(self):
    d = QDialog(self)
    d.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    d.open()

def leaks(self):
    d = CardPicker(self)
    d.exec()
    return d.result

def leaks_unbound(self):
    QInputDialog(self).exec()

def factory(self):
    f = QFileDialog(self)
    return f

def calls_factory_freed(self):
    widgets.exec_and_free(factory(self))

def calls_factory_leaks(self):
    f = self.factory()
    f.exec()
'''


def test_the_census_is_calibrated_on_known_leaks():
    """CALIBRATE THE INSTRUMENT BEFORE YOU JUDGE WITH IT: a scanner that finds nothing passes everything. On a
    source with known leaks it flags exactly those -- a subclass of a subclass, an unbound construction, and a
    leak one factory call away -- and passes every free the package uses."""
    sites = census({"cal.py": _CALIBRATION})
    leaks = sorted(fn for _f, _l, fn, _c, how in sites if not how)
    assert leaks == ["calls_factory_leaks", "leaks", "leaks_unbound"], sites
    assert {fn: how for _f, _l, fn, _c, how in sites if how} == {
        "freed": "freer", "freed_inline": "freer", "freed_by_hand": "deleteLater",
        "frees_itself": "WA_DeleteOnClose", "factory": "returned", "calls_factory_freed": "freer"}


def test_the_census_sees_the_whole_package():
    """The census reads the real package, not an empty glob: it finds every Qt dialog kind, the package's own
    dialog classes, and the factories whose callers free what they return."""
    sites = _package_census()
    kinds = {c for *_x, c, _h in sites}
    assert _BASES <= kinds, kinds
    assert {"TuningDialog", "CatalogPicker", "FieldCardPicker", "ModelCardPicker", "SavePrefabDialog",
            "CommandPalette", "CatalogLibrary"} <= kinds, kinds
    assert {"_concept_dialog", "_help_dialog", "_field_id_dialog", "show_concept_map"} <= kinds, kinds
    assert len(sites) >= 70, len(sites)
    assert sum(how == "freer" for *_x, how in sites) >= 50, "the one freer is the way the package frees"


def test_every_dialog_the_workspace_builds_is_freed_where_it_is_built():
    """D2: a dialog built with no free in the same function -- not the helper, not deleteLater, not
    WA_DeleteOnClose, not handed back to a caller that frees it -- and not on the commented allow-list."""
    unfreed = [s for s in _package_census() if not s[4] and (s[0], s[2]) not in _KEPT]
    assert not unfreed, ("dialogs built without a free (spend widgets.exec_and_free, reading its widgets in "
                         "`read` first, or add a commented _KEPT entry): "
                         + "; ".join(f"{f}:{line} {fn} builds {c}" for f, line, fn, c, _h in unfreed))


def test_the_allow_list_is_not_stale():
    sites = _package_census()
    for key, why in _KEPT.items():
        assert why.strip(), key
        assert any((f, fn) == key and not how for f, _l, fn, _c, how in sites), \
            f"{key} no longer builds an unfreed dialog: drop it from _KEPT"


# ============================================================================= the one freer itself
def test_the_freer_reads_before_it_frees_and_frees_on_every_exit(app):
    host = QWidget()

    class _Ok(QDialog):
        def exec(self):
            self.findChild(QLineEdit).setText("typed")
            return int(QDialog.DialogCode.Accepted)

    class _Cancel(QDialog):
        def exec(self):
            return int(QDialog.DialogCode.Rejected)

    class _Boom(QDialog):
        def exec(self):
            raise RuntimeError("exec failed")

    made = []

    def _dlg(cls):
        d = cls(host)
        QLineEdit(d)
        made.append(d)
        return d

    alive_in_read = []
    d = _dlg(_Ok)
    got = widgets.exec_and_free(d, lambda: (alive_in_read.append(shiboken6.isValid(d)),
                                            d.findChild(QLineEdit).text())[1])
    assert got == "typed" and alive_in_read == [True], "read runs on the live dialog, before the free"
    assert widgets.exec_and_free(_dlg(_Cancel), lambda: "read") is None, "a cancel reads nothing"
    c = _dlg(_Cancel)
    assert widgets.exec_and_free(c, lambda: c.findChild(QLineEdit).text(), always=True) == ""
    assert widgets.exec_and_free(_dlg(_Ok)) == int(QDialog.DialogCode.Accepted), "no read: the raw answer"
    with pytest.raises(RuntimeError):
        widgets.exec_and_free(_dlg(_Boom), lambda: "read")
    _flush()
    assert _all_gone(made), "a dialog outlived exec_and_free"
    assert host.findChildren(QDialog) == []


def test_the_workspace_freer_is_a_thin_call_through_its_seam(win):
    """``Workspace._exec_and_free`` keeps its callers and its seam: it execs through ``_run_dialog`` (what the
    tests answer) and frees through the one helper."""
    seen = []
    win._run_dialog = lambda dlg: seen.append(dlg) or True
    dlg = QDialog(win)
    QLineEdit("seed", dlg)
    assert win._exec_and_free(dlg, lambda: dlg.findChild(QLineEdit).text()) == "seed"
    assert win._exec_and_free(QDialog(win)) is True
    assert len(seen) == 2
    _flush()
    assert _all_gone(seen)


# ====================================================== D1: the shell's dialogs, services wired in
def _journey_manifest(win, tmp_path, monkeypatch):
    hub = tmp_path / "journeys.toml"
    hub.write_text("", encoding="utf-8")
    jny = SimpleNamespace(id="j1", name="One", tuning={}, is_bare=False, campaigns=None,
                          seed=SimpleNamespace(party=[], scenario=None))
    monkeypatch.setattr(win, "manifest", SimpleNamespace(journeys=[jny], flags=[]), raising=False)
    monkeypatch.setattr(win, "journey_root", str(hub), raising=False)


def _campaign_open(win, tmp_path, monkeypatch):
    monkeypatch.setattr(win, "plan", SimpleNamespace(name="Demo", members=[], flags=[]), raising=False)
    monkeypatch.setattr(win, "campaign_path", tmp_path / "campaign.toml", raising=False)


_ITEM_SITE = SimpleNamespace(label="Chest", value_kind="item", old=1, note="", count_old=1, group="item")

_SHELL_OPENERS = {
    # name: (setup, open) -- every one built QDialog(self) and exec'd it with no free
    "on_new_field": (None, lambda w: w.on_new_field()),
    "on_new_campaign": (None, lambda w: w.on_new_campaign()),
    "on_new_journey": (None, lambda w: w.on_new_journey()),
    "_pick_regions": (None, lambda w: w._pick_regions(exclude=set())),
    "_edit_shared_flags": (None, lambda w: w._edit_shared_flags("Shared flags", [{"name": "a", "index": 8712}])),
    "on_add_journey_row": (_journey_manifest, lambda w: w.on_add_journey_row()),
    "on_set_journey_seed": (_journey_manifest, lambda w: w.on_set_journey_seed("j1")),
    "on_add_field": (_campaign_open, lambda w: w.on_add_field()),
    "_logic_value_dialog": (None, lambda w: w._logic_value_dialog(
        SimpleNamespace(label="Gil", value_kind="int", old=300, note=""))),
    "_logic_item_dialog": (None, lambda w: w._logic_item_dialog(_ITEM_SITE)),
    "_chocobo_prize_dialog": (None, lambda w: w._chocobo_prize_dialog(SimpleNamespace(index=0, value=1, tier=None))),
}


@pytest.mark.parametrize("opener", sorted(_SHELL_OPENERS))
def test_a_cancelled_shell_dialog_is_gone_once_it_closes(win, tmp_path, monkeypatch, opener):
    """D1, the shell: each of these left one more dialog -- its form, its checks, its Browse… and catalog
    services -- parented to the window for the session. Cancelled, it is gone."""
    setup, open_ = _SHELL_OPENERS[opener]
    if setup is not None:
        setup(win, tmp_path, monkeypatch)
    before = len(win.findChildren(QDialog))
    seen = []
    win._run_dialog = lambda dlg: seen.append(dlg) or False
    for _ in range(2):
        open_(win)
    assert len(seen) == 2 and all(isinstance(d, QDialog) for d in seen), (opener, seen)
    _flush()
    assert _all_gone(seen), f"{opener}'s dialog outlived its close"
    assert len(win.findChildren(QDialog)) == before, f"a closed {opener} dialog is still parented to the window"


def test_the_logic_add_and_menu_row_editors_are_gone_once_they_close(win, monkeypatch):
    """The two biggest editors (a stacked form per effect kind, an anchor list over the routine's code)."""
    monkeypatch.setattr(win, "_routine_anchors", lambda *a: [])
    monkeypatch.setattr(win, "_menu_txid_hint", lambda *a: None)
    before = len(win.findChildren(QDialog))
    seen = []
    win._run_dialog = lambda dlg: seen.append(dlg) or False
    assert win._logic_add_dialog("ROOM", 0, 0, None) is None
    assert win._menu_row_dialog("ROOM", 0, 0, None) is None
    assert len(seen) == 2
    _flush()
    assert _all_gone(seen) and len(win.findChildren(QDialog)) == before


def test_an_accepted_dialog_answers_from_what_was_typed_and_is_still_freed(win):
    """READ FIRST, THEN FREE: the shared-flags table's rows -- typed into the dialog, read after OK -- come back
    whole, and the dialog is gone."""
    seen = []

    def _add_a_row_and_ok(dlg):
        seen.append(dlg)
        next(b for b in dlg.findChildren(QPushButton) if b.text() == "Add flag").click()
        return True
    win._run_dialog = _add_a_row_and_ok
    before = len(win.findChildren(QDialog))
    rows = win._edit_shared_flags("Shared flags", [{"name": "bell", "index": 8712}], floor=8712)
    assert rows == [{"name": "bell", "index": "8712"}, {"name": "", "index": "8713"}], rows
    _flush()
    assert _all_gone(seen) and len(win.findChildren(QDialog)) == before


# ============================================================================== D1: the tuning dialog
def test_the_tuning_dialog_is_gone_once_it_closes(win, tmp_path, monkeypatch):
    """The journey tuning editor mounts the battle tab's whole Party & abilities form machinery: cancelled or
    accepted, nothing of it is left under the window -- and an accept still hands its tuning on."""
    from ff9mapkit.workspace.tuningdialog import TuningDialog
    _journey_manifest(win, tmp_path, monkeypatch)
    applied, seen = [], []
    monkeypatch.setattr(win, "_apply_journey_tuning", lambda jid, tuning: applied.append((jid, tuning)))
    win._run_dialog = lambda dlg: seen.append(dlg) or False
    win.on_set_journey_tuning("j1")

    def _ok(dlg):
        seen.append(dlg)
        dlg._accept()                                  # the dialog's own OK: folds the form, sets result_tuning
        return True
    win._run_dialog = _ok
    win.on_set_journey_tuning("j1")
    assert len(seen) == 2 and all(isinstance(d, TuningDialog) for d in seen)
    assert applied == [("j1", {})], "the accepted tuning was read before the free"
    _flush()
    assert _all_gone(seen), "a tuning dialog outlived its close"
    assert win.findChildren(TuningDialog) == []


def test_the_tuning_dialogs_table_picker_is_gone_once_it_answers(app, monkeypatch):
    from ff9mapkit.editor import battle_forms as bf
    from ff9mapkit.workspace import tuningdialog
    host = tuningdialog.TuningDialog(None, pick_palette("dark"), "j1", {})
    made = []

    class _PickSecond(QDialog):
        def __init__(self, parent=None):
            super().__init__(parent)
            made.append(self)

        def exec(self):
            self.findChild(QComboBox).setCurrentIndex(1)
            return int(QDialog.DialogCode.Accepted)
    monkeypatch.setattr(tuningdialog, "QDialog", _PickSecond)
    assert host._pick_table() == bf.PLAYER_TABLES[1][0], "the pick was read before the free"
    _flush()
    assert len(made) == 1 and _all_gone(made)
    assert host.findChildren(QDialog) == []


# ========================================================================= D1: battle and build pickers
class _ClickThen(QDialog):
    """A dialog double swapped in by the doc module's NAME: exec clicks the button labelled ``CLICK`` (when
    set), types ``TYPE`` into the first line box (when set), and answers ``ANSWER``."""
    CLICK = None
    TYPE = None
    ANSWER = int(QDialog.DialogCode.Rejected)
    made = []

    def __init__(self, parent=None):
        super().__init__(parent)
        type(self).made.append(self)

    def exec(self):
        if self.TYPE is not None:
            self.findChild(QLineEdit).setText(self.TYPE)
        if self.CLICK is not None:
            next(b for b in self.findChildren(QPushButton) if b.text() == self.CLICK).click()
        return self.ANSWER


def _double(**kw):
    return type("_Double", (_ClickThen,), dict(kw, made=[]))


def test_the_battle_list_picker_reads_its_pick_then_is_gone(win, monkeypatch):
    from ff9mapkit.workspace import battledoc
    dbl = _double(TYPE="b013", ANSWER=int(QDialog.DialogCode.Accepted))
    monkeypatch.setattr(battledoc, "QDialog", dbl)
    assert win.battle._choose("Battle backgrounds", ["BBG_B001", "BBG_B013", "BBG_B020"]) == "BBG_B013"
    _flush()
    assert len(dbl.made) == 1 and _all_gone(dbl.made)
    assert win.battle.findChildren(QDialog) == []


def test_the_fork_battle_dialog_is_gone_once_it_closes(win, monkeypatch):
    """Fork battle wires both Browse… buttons to the install readers and the output picker."""
    from ff9mapkit.workspace import battledoc
    dbl = _double()
    monkeypatch.setattr(battledoc, "QDialog", dbl)
    monkeypatch.setattr(win.battle, "_run_fork", lambda *a: pytest.fail("a cancelled fork ran"))
    win.battle._fork_dialog()
    _flush()
    assert len(dbl.made) == 1 and _all_gone(dbl.made)
    assert win.battle.findChildren(QDialog) == []


def test_the_campaign_deploy_confirm_answers_then_is_gone(win, monkeypatch):
    from ff9mapkit.workspace import builddoc
    dbl = _double(CLICK="Deploy anyway", ANSWER=int(QDialog.DialogCode.Accepted))
    monkeypatch.setattr(builddoc, "QDialog", dbl)
    bd = win.build_deploy
    monkeypatch.setattr(bd, "plan", SimpleNamespace(name="Demo", members=[0, 1], mod_folder="FF9CustomMap"))
    assert bd._confirm_campaign_deploy(4100, "Warp in with ~.") == "anyway"
    _flush()
    assert len(dbl.made) == 1 and _all_gone(dbl.made)
    assert bd.findChildren(QDialog) == []


# ============================================================================ D1: message box instances
class _EnterBox(QMessageBox):
    """A QMessageBox whose exec answers with its DEFAULT button -- Enter, pressed at once. Swapped in by NAME,
    so no Qt class is ever patched (test_workspace_summons_models_b6's double)."""
    made = []

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        _EnterBox.made.append(self)

    def exec(self):
        b = self.defaultButton()
        assert b is not None, "the question has no default button: Enter would answer nothing"
        b.click()
        return int(self.standardButton(b))      # what QMessageBox.exec returns (NoButton for a custom one)


@pytest.fixture
def enter_box(monkeypatch):
    _EnterBox.made = []
    monkeypatch.setenv("QT_QPA_PLATFORM", "native")    # past the seams' headless early answer (the app is built)
    return _EnterBox


def test_the_unsaved_and_close_questions_answer_then_are_gone(win, monkeypatch, enter_box):
    """Each answer is read from the box -- a standard button, or ``clickedButton()`` for a custom one -- before
    the box is freed; then no message box is left under the window."""
    monkeypatch.setattr(shell, "QMessageBox", enter_box)
    assert win._ask_unsaved_fields(["ROOM"]) == "save"
    assert win._ask_job_close() == "wait", "the custom default button was read before the free"
    assert win._ask_disk_conflict("ROOM") == "cancel"
    assert win._ask_coop_close() is False
    assert len(enter_box.made) == 4
    _flush()
    assert _all_gone(enter_box.made), "a question box outlived its answer"
    assert win.findChildren(QMessageBox) == []


def test_the_model_import_question_reads_its_button_then_is_gone(win, monkeypatch, enter_box):
    from ff9mapkit.workspace import modelsdoc
    monkeypatch.setattr(modelsdoc, "QMessageBox", enter_box)
    assert win.models_doc._ask_import_target("A.glb", "GEO_A", "GEO_B") == "GEO_A"
    assert win.models_doc._ask_unstamped_target("edited.glb", "GEO_B") is True
    _flush()
    assert len(enter_box.made) == 2 and _all_gone(enter_box.made)
    assert win.models_doc.findChildren(QMessageBox) == []


# ===================================================================== D1: a form's Browse… catalog picker
def test_a_form_browse_picker_answers_then_is_gone(win, monkeypatch):
    """``pick_catalog`` is every form's Browse…: each one left a CatalogPicker (its catalog, its list, the card
    service it holds) parented to the window."""
    from ff9mapkit.workspace import forms_qt
    made = []

    class _PickVivi(forms_qt.CatalogPicker):
        def exec(self):
            made.append(self)
            self.result = "vivi"
            return int(QDialog.DialogCode.Accepted)
    monkeypatch.setattr(forms_qt, "CatalogPicker", _PickVivi)
    assert forms_qt.pick_catalog(win, "archetype", "", None, win.pal) == "vivi"
    _flush()
    assert len(made) == 1 and _all_gone(made)
    assert win.findChildren(forms_qt.CatalogPicker) == []
