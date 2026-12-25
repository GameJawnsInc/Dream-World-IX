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
  The review round: the freer no longer RAISES over the answer of a dialog that ``exec`` already deleted
  (``WA_DeleteOnClose``); the seven sites that spelled it out as a try/finally ``deleteLater`` (the anim
  pickers, the Behavior wizards and unit picker, the model card grid, the Info Hub) spend it; and
  ``Workspace._exec_and_free`` lost an ``always`` no call site passed.
* D2 -- the call-site census: an AST scan of ``workspace/*.py`` finds every dialog construction (the four Qt
  dialogs, every class deriving from one, and every function that returns one it built to a caller) and
  fails on one that is not freed on EVERY path out of the function that built it (the helper,
  ``deleteLater``, ``WA_DeleteOnClose``, or a finally round it): a return or raise before the free, a free
  on one branch only, a name re-bound over an unfreed dialog, a free only a lambda runs and a factory wired
  only as a slot all fail -- unless the commented allow-list keeps that many of that KIND in that function.
  The scanner is calibrated on a source with known leaks before its verdict on the package counts, a stale
  allow-list count fails, a hand-rolled ``deleteLater`` where the helper belongs fails, and so does a freer
  option no call site passes. The behavioural fences drive heavy dialogs through their real call sites (the
  shell's dialogs with services wired in, the battle and build pickers, the tuning dialog and its nested
  picker, the Behavior wizards, message boxes whose clicked button -- a NAMED custom one, not only the
  default -- must be read before the free, the form Browse… picker) and check that, once the dialog has
  closed and DeferredDelete has run, no dialog of that class is left under the window.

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
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6", reason="GUI extra not installed")

import shiboken6                                                              # noqa: E402
from PySide6.QtCore import QCoreApplication, QEvent, Qt, QTimer               # noqa: E402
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
def _no_modal_past_the_seam(seam_watchdog):
    """A dialog that runs MODALLY hangs a test. Every dialog here is answered through a seam or a double; the
    shared watchdog (tests/conftest.py) closes a dialog or menu an exec loop holds and the test FAILS, naming
    it -- so a free undone back to a bare ``exec()`` fails instead of hanging. (A real exec this file answers
    from the event loop, ``QTimer.singleShot(0, d.accept)``, answers inside the watchdog's grace.)"""
    yield seam_watchdog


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
_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
_LOOPS = (ast.For, ast.AsyncFor, ast.While)
_TRIES = (ast.Try, ast.TryStar) if hasattr(ast, "TryStar") else (ast.Try,)
_LEAK = "leak"      # _scan: some path leaves (return / raise / break / continue) or re-binds the name before a free

# Dialogs built WITHOUT a free, ON PURPOSE -- (file, function, constructor): (how many, why). Keyed by the DIALOG,
# with a count, not by the function: a new dialog inside an allow-listed function is not on the list, and a
# second one of a kept kind outgrows its count -- either fails. Keep it short: every entry is a dialog the census
# cannot see die. A count that no longer matches the package fails test_the_allow_list_is_not_stale, so this
# list cannot rot into a hole.
_KEPT = {
    ("shell.py", "_open_setup", "SetupHealthDialog"): (
        1, "Setup & Health is ONE reused instance (self._setup_dlg): re-shown on every open, and it owns a setup "
           "process that may run on after a close"),
    ("shell.py", "_smoke", "CommandPalette"): (
        1, "the --smoke self-test builds the palette to probe its model and never execs it; it runs once, in a "
           "process that exits"),
    ("shell.py", "_smoke", "CatalogPicker"): (
        2, "the --smoke self-test builds pickers to probe their lists and never execs them (as above)"),
    ("shell.py", "_smoke", "CatalogLibrary"): (
        2, "the --smoke self-test builds the Info Hub to probe its sections and never execs it (as above)"),
}


def _callee(call):
    f = call.func
    return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None


def _base_name(node):
    return node.id if isinstance(node, ast.Name) else node.attr if isinstance(node, ast.Attribute) else None


def _own_nodes(fn):
    """``fn``'s nodes, never descending into a nested def or class -- at any depth, its own body's first level
    included (those are judged as functions of their own); a lambda is part of the function that holds it."""
    stack = [c for c in ast.iter_child_nodes(fn) if not isinstance(c, _SCOPES)]
    while stack:
        n = stack.pop()
        yield n
        stack.extend(c for c in ast.iter_child_nodes(n) if not isinstance(c, _SCOPES))


def _eager(expr):
    """The nodes of ``expr`` that run whenever it does: not a lambda's body, an ``x if c else y``'s arms, an
    ``and``/``or``'s later operands or a comprehension's element -- a free there may never run."""
    stack = [expr]
    while stack:
        n = stack.pop()
        yield n
        if isinstance(n, (ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            continue
        if isinstance(n, ast.IfExp):
            stack.append(n.test)
        elif isinstance(n, ast.BoolOp):
            stack.append(n.values[0])
        else:
            stack.extend(ast.iter_child_nodes(n))


def _free_kind(call, var):
    """How ``call`` frees the dialog bound to ``var``: "freer", "deleteLater", "WA_DeleteOnClose", or None."""
    name = _callee(call)
    if name in _FREERS and call.args and isinstance(call.args[0], ast.Name) and call.args[0].id == var:
        return "freer"
    on_var = (isinstance(call.func, ast.Attribute) and isinstance(call.func.value, ast.Name)
              and call.func.value.id == var)
    if on_var and name == "deleteLater":
        return "deleteLater"
    if on_var and name == "setAttribute" and "WA_DeleteOnClose" in ast.unparse(call):
        return "WA_DeleteOnClose"
    return None


def _heads(s):
    """The expressions statement ``s`` always evaluates when it runs: a simple statement's value, a compound
    statement's test, iterable or context -- never its body."""
    if isinstance(s, (ast.If, ast.While, ast.Assert)):
        return [s.test]
    if isinstance(s, (ast.For, ast.AsyncFor)):
        return [s.iter]
    if isinstance(s, (ast.With, ast.AsyncWith)):
        return [i.context_expr for i in s.items]
    if isinstance(s, (ast.Expr, ast.Return, ast.Assign, ast.AugAssign, ast.AnnAssign)) and s.value is not None:
        return [s.value]
    return []


def _frees_here(s, var):
    for e in _heads(s):
        for n in _eager(e):
            if isinstance(n, ast.Call) and (how := _free_kind(n, var)):
                return how
    return None


def _bound_names(target):
    """The names an assignment target BINDS: ``d`` and ``a, d`` do; ``d.body`` and ``d[0]`` only use ``d``."""
    if isinstance(target, ast.Name):
        yield target.id
    elif isinstance(target, (ast.Tuple, ast.List)):
        for e in target.elts:
            yield from _bound_names(e)
    elif isinstance(target, ast.Starred):
        yield from _bound_names(target.value)


def _rebinds(s, var):
    if isinstance(s, ast.Assign):
        targets = s.targets
    elif isinstance(s, (ast.AugAssign, ast.AnnAssign, ast.For, ast.AsyncFor)):
        targets = [s.target]
    elif isinstance(s, (ast.With, ast.AsyncWith)):
        targets = [i.optional_vars for i in s.items if i.optional_vars is not None]
    else:
        return False
    return any(name == var for t in targets for name in _bound_names(t))


def _scan(stmts, var, in_loop=False):
    """How ``stmts``, run in order, free the dialog bound to ``var``: a free kind (or "returned") once EVERY path
    has freed it, :data:`_LEAK` once SOME path leaves the function or re-binds the name first, else None -- no
    free yet on some path, so the statements after decide. ``in_loop``: a loop entered after the dialog was built,
    where a ``break``/``continue`` only ends this pass. Exceptions are not modelled (the freer's own ``finally``
    covers its exec)."""
    for s in stmts:
        how = _frees_here(s, var)
        if how:
            return how
        if isinstance(s, ast.Return) and isinstance(s.value, ast.Name) and s.value.id == var:
            return "returned"
        if isinstance(s, (ast.Return, ast.Raise)) or _rebinds(s, var):
            return _LEAK
        if isinstance(s, (ast.Break, ast.Continue)):
            return None if in_loop else _LEAK
        if isinstance(s, ast.If):
            got = [_scan(s.body, var, in_loop), _scan(s.orelse, var, in_loop)]
            if _LEAK in got:
                return _LEAK
            if None not in got:
                return got[0]                          # freed on both branches
        elif isinstance(s, _TRIES):
            fin = _scan(s.finalbody, var, in_loop)
            if fin is not None:
                return fin                             # a finally runs on every path
            got = [_scan(s.body + s.orelse, var, in_loop)] + [_scan(h.body, var, in_loop) for h in s.handlers]
            if _LEAK in got:
                return _LEAK
            if got[0] is not None:
                return got[0]
        elif isinstance(s, (ast.With, ast.AsyncWith)):
            got = _scan(s.body, var, in_loop)
            if got is not None:
                return got
        elif isinstance(s, _LOOPS):
            if _scan(s.body + s.orelse, var, True) == _LEAK:   # a free inside a loop may never run: go on
                return _LEAK
        elif not isinstance(s, _SCOPES) and any(isinstance(n, (ast.Return, ast.Raise)) for n in _own_nodes(s)):
            return _LEAK                               # a way out this scan does not model (a match, ...)
    return None


def _judge(fn, stmt, var, parents):
    """How the dialog that ``stmt`` (a statement of ``fn``) binds to ``var`` is freed on EVERY path out of
    ``fn``: a free kind, "returned" (a factory: its callers owe the free), or "" -- some path leaks it (a return
    or raise before the free, a free on one branch only, the name re-bound first, the end of the function)."""
    node = stmt
    while node is not fn:                              # inside a try whose finally frees it: every path is covered
        up = parents[node]
        if isinstance(up, _TRIES) and node not in up.finalbody:
            how = _scan(up.finalbody, var)
            if how not in (None, _LEAK):
                return how
        node = up
    node = stmt
    while node is not fn:                              # else read on from the construction, climbing out of blocks
        up = parents[node]
        block = next((b for b in (getattr(up, f, None) for f in ("body", "orelse", "finalbody"))
                      if isinstance(b, list) and any(x is node for x in b)), None)
        if block is not None:
            rest = block[next(i for i, x in enumerate(block) if x is node) + 1:]
            how = _scan(rest, var)
            if how == _LEAK:
                return ""
            if how is not None:
                return how
            if isinstance(up, _LOOPS) and block is up.body:
                return ""                              # the next pass builds another over this one, unfreed
        node = up
    return ""                                          # the function ends with the dialog still alive


def census(sources):
    """Every dialog construction in ``sources`` (``{file name: source text}``):
    ``[(file, line, function, constructor, how it is freed or "")]``. A constructor is one of the four Qt
    dialogs, a class deriving from one (to a fixpoint, across files), or a FACTORY -- a function that returns
    the dialog it built, and that something calls by name -- whose callers then owe the free. A factory nobody
    calls (a slot wired with ``connect``) hands its dialog to no one: that is a leak."""
    trees = {name: ast.parse(src) for name, src in sources.items()}
    parents = {name: {c: p for p in ast.walk(t) for c in ast.iter_child_nodes(p)} for name, t in trees.items()}
    called = {_callee(n) for t in trees.values() for n in ast.walk(t) if isinstance(n, ast.Call)}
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
                        how = _judge(fn, up, up.targets[0].id, parents[name])
                    else:
                        how = ""
                    if how == "returned" and fn.name not in called:
                        how = ""                       # returned to no caller: nobody can free it
                    sites.append((name, n.lineno, fn.name, _callee(n), how))
        factories = {s[2] for s in sites if s[4] == "returned"} - ctors
        if not factories:
            return sites
        ctors |= factories


def _over_allowance(sites, kept):
    """``[(file, function, constructor, unfreed, allowed)]`` for every dialog kind built unfreed more often than
    ``kept`` allows -- a kind not on the list at all is allowed none."""
    unfreed = Counter((f, fn, c) for f, _l, fn, c, how in sites if not how)
    return sorted((*k, n, kept.get(k, (0, ""))[0]) for k, n in unfreed.items() if n > kept.get(k, (0, ""))[0])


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

def freed_in_a_test(self):
    d = QDialog(self)
    if not self._exec_and_free(d):
        return None
    return True

def freed_after_either_branch(self, a):
    if a:
        d = QDialog(self)
    else:
        d = QMessageBox(self)
    return widgets.exec_and_free(d)

def freed_on_both_branches(self, a):
    d = QDialog(self)
    if a:
        return widgets.exec_and_free(d, d.result)
    else:
        return widgets.exec_and_free(d)

def freed_by_a_finally_round_it(self):
    try:
        d = QDialog(self)
        if not d.exec():
            return None
        return d.result
    finally:
        d.deleteLater()

def freed_after_an_attribute_is_set_on_it(self):
    d = QDialog(self)
    d.body = 1
    d.parts[0] = 2
    return widgets.exec_and_free(d)

def freed_after_a_loop_that_skips(self, rows):
    if not rows:
        return None
    d = QDialog(self)
    for r in rows:
        if not r:
            continue
        d.add(r)
    return widgets.exec_and_free(d)

def leaks(self):
    d = CardPicker(self)
    d.exec()
    return d.result

def leaks_unbound(self):
    QInputDialog(self).exec()

def leaks_on_an_early_return(self, rows):
    d = QDialog(self)
    if not rows:
        return None
    return widgets.exec_and_free(d)

def leaks_on_a_raise(self, ok):
    d = QDialog(self)
    if not ok:
        raise ValueError("no")
    widgets.exec_and_free(d)

def leaks_on_one_branch(self, fancy):
    d = QDialog(self)
    if fancy:
        return widgets.exec_and_free(d)
    return d.exec()

def leaks_its_first_when_the_name_is_rebound(self):
    d = QDialog(self)
    d.exec()
    d = QDialog(self)
    widgets.exec_and_free(d)

def leaks_in_a_lambda(self):
    d = QDialog(self)
    self.later(lambda: widgets.exec_and_free(d))

def leaks_each_pass_but_the_last(self, rows):
    for r in rows:
        d = QDialog(self)
        if not r:
            continue
        widgets.exec_and_free(d)

def outer_with_a_nested_def(self):
    def nested_leak():
        d = QDialog(self)
        d.exec()
    nested_leak()

def factory(self):
    f = QFileDialog(self)
    return f

def calls_factory_freed(self):
    widgets.exec_and_free(factory(self))

def calls_factory_leaks(self):
    f = self.factory()
    f.exec()

def slotted_factory(self):
    d = QDialog(self)
    d.exec()
    return d

def wire(self):
    self.button.clicked.connect(self.slotted_factory)
'''


def test_the_census_is_calibrated_on_known_leaks():
    """CALIBRATE THE INSTRUMENT BEFORE YOU JUDGE WITH IT: a scanner that finds nothing passes everything. On a
    source with known leaks it flags exactly those -- a subclass of a subclass, an unbound construction, a leak
    one factory call away, and every PATH that leaves before the free: an early return or raise, a free on one
    branch only, a name re-bound over an unfreed dialog, a free that only a lambda runs, a loop pass skipped
    past its free, and a factory that is only ever wired as a slot -- and passes every free the package uses,
    branches and loops and finallys included. A nested def's dialog is its own, never its outer function's too."""
    sites = census({"cal.py": _CALIBRATION})
    assert sorted((fn, how) for _f, _l, fn, _c, how in sites) == sorted([
        ("freed", "freer"), ("freed_inline", "freer"), ("freed_by_hand", "deleteLater"),
        ("frees_itself", "WA_DeleteOnClose"), ("freed_in_a_test", "freer"),
        ("freed_after_either_branch", "freer"), ("freed_after_either_branch", "freer"),
        ("freed_on_both_branches", "freer"), ("freed_by_a_finally_round_it", "deleteLater"),
        ("freed_after_an_attribute_is_set_on_it", "freer"), ("freed_after_a_loop_that_skips", "freer"),
        ("leaks", ""), ("leaks_unbound", ""), ("leaks_on_an_early_return", ""), ("leaks_on_a_raise", ""),
        ("leaks_on_one_branch", ""), ("leaks_its_first_when_the_name_is_rebound", ""),
        ("leaks_its_first_when_the_name_is_rebound", "freer"), ("leaks_in_a_lambda", ""),
        ("leaks_each_pass_but_the_last", ""), ("nested_leak", ""),
        ("factory", "returned"), ("calls_factory_freed", "freer"), ("calls_factory_leaks", ""),
        ("slotted_factory", ""),
    ]), sites


_KEPT_CALIBRATION = '''
class SetupHealthDialog(QDialog): ...

class Workspace:
    def _open_setup(self):
        dlg = getattr(self, "_setup_dlg", None)
        if dlg is None:
            dlg = SetupHealthDialog(self)
            self._setup_dlg = dlg
        dlg.exec()
'''


def test_the_allow_list_is_keyed_by_the_dialog_and_counted():
    """A kept dialog does not make its FUNCTION a hole: a new dialog of another kind inside an allow-listed
    function is flagged, and so is a second one of the kept kind."""
    kept = {("shell.py", "_open_setup", "SetupHealthDialog"): (1, "the one reused instance")}
    assert _over_allowance(census({"shell.py": _KEPT_CALIBRATION}), kept) == []
    extra = _KEPT_CALIBRATION + "        QMessageBox(self).exec()\n"
    assert _over_allowance(census({"shell.py": extra}), kept) == [
        ("shell.py", "_open_setup", "QMessageBox", 1, 0)]
    second = _KEPT_CALIBRATION + "        SetupHealthDialog(self).exec()\n"
    assert _over_allowance(census({"shell.py": second}), kept) == [
        ("shell.py", "_open_setup", "SetupHealthDialog", 2, 1)]


def test_the_census_sees_the_whole_package():
    """The census reads the real package, not an empty glob: it finds every Qt dialog kind, the package's own
    dialog classes, and the factories whose callers free what they return."""
    sites = _package_census()
    kinds = {c for *_x, c, _h in sites}
    assert _BASES <= kinds, kinds
    assert {"TuningDialog", "CatalogPicker", "FieldCardPicker", "ModelCardPicker", "SavePrefabDialog",
            "CommandPalette", "CatalogLibrary", "AnimPickerDialog", "BranchWizard", "ArchetypeWizard"} <= kinds, kinds
    assert {"_concept_dialog", "_help_dialog", "_field_id_dialog", "show_concept_map"} <= kinds, kinds
    assert len(sites) >= 70, len(sites)
    assert sum(how == "freer" for *_x, how in sites) >= 60, "the one freer is the way the package frees"


def test_every_dialog_the_workspace_builds_is_freed_where_it_is_built():
    """D2: a dialog built with no free on EVERY path out of the function that built it -- not the helper, not
    deleteLater, not WA_DeleteOnClose, not handed back to a caller that frees it -- beyond what the commented
    allow-list keeps of that kind in that function."""
    over = _over_allowance(_package_census(), _KEPT)
    assert not over, ("dialogs built without a free on every path (spend widgets.exec_and_free, reading its "
                      "widgets in `read` first, or add a commented _KEPT entry): "
                      + "; ".join(f"{f} {fn} builds {n} {c} unfreed (kept: {k})" for f, fn, c, n, k in over))


def test_the_allow_list_is_not_stale():
    unfreed = Counter((f, fn, c) for f, _l, fn, c, how in _package_census() if not how)
    for key, (n, why) in _KEPT.items():
        assert why.strip(), key
        assert unfreed.get(key, 0) == n, \
            f"{key} now builds {unfreed.get(key, 0)} unfreed, not {n}: correct its _KEPT count (or drop it)"


def test_the_package_frees_through_the_one_freer():
    """ONE freer, not a second hand-rolled one: a try/finally ``deleteLater`` round an ``exec()`` is exactly
    what ``widgets.exec_and_free`` is (seven sites spelled it out by hand -- the anim pickers, the behaviour
    wizards and unit picker, the model card grid, the Info Hub). Spend the helper; a dialog that deletes
    itself on close (WA_DeleteOnClose) needs neither."""
    by_hand = [s for s in _package_census() if s[4] == "deleteLater"]
    assert not by_hand, "a hand-rolled deleteLater where widgets.exec_and_free should be spent: " + "; ".join(
        f"{f}:{line} {fn} ({c})" for f, line, fn, c, _h in by_hand)


def _freer_params_and_calls():
    """``{freer: (its optional parameters, [(positional count, keywords) of each call in the package])}`` for
    ``widgets.exec_and_free`` and ``Workspace._exec_and_free``."""
    out = {}
    for fname, freer in (("widgets.py", "exec_and_free"), ("shell.py", "_exec_and_free")):
        fn = next(n for n in ast.walk(ast.parse((_WS / fname).read_text(encoding="utf-8")))
                  if isinstance(n, ast.FunctionDef) and n.name == freer)
        pos = [a.arg for a in fn.args.args if a.arg != "self"]
        optional = pos[len(pos) - len(fn.args.defaults):] + [a.arg for a in fn.args.kwonlyargs]
        out[freer] = (optional, pos, [])
    for p in sorted(_WS.glob("*.py")):
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Call) and _callee(n) in out:
                out[_callee(n)][2].append((len(n.args), {k.arg for k in n.keywords}))
    return out


def test_every_option_of_the_freers_is_spent_by_a_call_site():
    """THE CALL-SITE LAW for the freer itself: an option no call site passes is a mechanism nothing spends
    (``Workspace._exec_and_free`` grew an ``always`` that no caller ever used)."""
    for freer, (optional, pos, calls) in _freer_params_and_calls().items():
        assert calls, f"{freer} has no call site"
        for opt in optional:
            i = pos.index(opt) if opt in pos else None
            assert any(opt in kws or (i is not None and n > i) for n, kws in calls), \
                f"{freer}'s {opt!r} is passed by no call site in workspace/*.py: drop it, or spend it"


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


def test_a_dialog_that_deletes_itself_on_close_goes_through_the_freer(app):
    """``QDialog.exec`` deletes a ``WA_DeleteOnClose`` dialog outright before it returns, so the freer's own
    ``deleteLater`` used to touch a dead wrapper and RAISE over the answer (a later 'spend the helper' at the
    update dialog would have raised on every close). The REAL exec, answered from the event loop: the answer
    comes back and nothing is left."""
    host = QWidget()
    d = QDialog(host)
    d.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    QTimer.singleShot(0, d.accept)
    assert widgets.exec_and_free(d) == int(QDialog.DialogCode.Accepted)
    assert not shiboken6.isValid(d), "exec deleted it (the case this fences)"
    _flush()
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
    jny = SimpleNamespace(id="j1", name="One", tuning={}, is_bare=False, campaigns=[], card=None,
                          seed=SimpleNamespace(party=[], scenario=None))
    monkeypatch.setattr(win, "manifest", SimpleNamespace(journeys=[jny], campaigns=[], flags=[], root=tmp_path), raising=False)
    monkeypatch.setattr(win, "journey_root", str(hub), raising=False)


def _campaign_open(win, tmp_path, monkeypatch):
    from ff9mapkit.campaign import CampaignPlan                                              # noqa: PLC0415
    monkeypatch.setattr(win, "plan", CampaignPlan("Demo", "FF9CustomMap", 6000, 8712, 64, "", 0), raising=False)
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


def test_the_battle_tab_holds_the_windows_one_card_service(win):
    """THE CALL-SITE LAW: the Fork dialog's Cards… pickers draw through the shell's ONE BattleCardService
    (one worker, one loaded p0data2) -- without it the cards list with no art at all."""
    from ff9mapkit.workspace.thumbs import BattleCardService
    assert isinstance(win.battle_cards, BattleCardService)
    assert win.battle.battle_cards is win.battle_cards


def test_the_form_picker_hands_the_card_service_to_every_catalog_pick(win, monkeypatch):
    """THE CALL-SITE LAW: the field forms' Browse… (an [encounter] scene) gets the scene card view only if the
    shell hands its BattleCardService to pick_catalog."""
    from ff9mapkit.workspace import shell as shell_mod
    got = {}
    monkeypatch.setattr(shell_mod, "pick_catalog", lambda *a, **k: got.update(k))
    win._pick("encounter,scene", "", want_id=True)
    assert got.get("battle_cards") is win.battle_cards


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


# ====================================================== D1: the doc wizards that hand-rolled the free
@pytest.mark.parametrize("wizard, asker", [("BranchWizard", "_ask_branch_dialog"),
                                           ("ArchetypeWizard", "_ask_stamp_dialog")])
def test_a_behaviour_wizard_answers_its_pick_then_is_gone(app, monkeypatch, wizard, asker):
    """The Behavior tab's two wizards spelled the freer out by hand (a try/finally ``deleteLater``); now they
    spend it, reading ``picked()`` inside it. The pick still comes back, and no wizard is left under the doc."""
    from ff9mapkit.workspace import behaviordoc
    made = []

    class _Picks(QDialog):
        def __init__(self, *a):
            super().__init__(a[-1])                    # both wizards take their parent last
            made.append(self)

        def exec(self):
            return int(QDialog.DialogCode.Accepted)

        def picked(self):
            return ("blank", None)
    monkeypatch.setattr(behaviordoc, wizard, _Picks)
    doc = behaviordoc.BehaviorDoc(pick_palette("mist"))
    assert getattr(doc, asker)() == ("blank", None)
    _flush()
    assert len(made) == 1 and _all_gone(made), f"{wizard} outlived its answer"
    assert doc.findChildren(QDialog) == []


# ============================================================================ D1: message box instances
class _ClickBox(QMessageBox):
    """A QMessageBox whose exec clicks one of its buttons at once -- the one labelled ``CLICK``, or its DEFAULT
    button (Enter) when ``CLICK`` is None -- and returns what the real ``exec()`` returns for that click: the
    box's ``result()``, a standard button's value or, for a custom button, an opaque code that is never
    Accepted (probed against the real exec). Swapped in by NAME, so no Qt class is ever patched
    (test_workspace_summons_models_b6's double)."""
    CLICK = None
    made = []

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        type(self).made.append(self)

    def exec(self):
        if self.CLICK is None:
            b = self.defaultButton()
            assert b is not None, "the question has no default button: Enter would answer nothing"
        else:
            b = next((b for b in self.buttons() if b.text() == self.CLICK), None)
            assert b is not None, f"no {self.CLICK!r} button: {[x.text() for x in self.buttons()]}"
        b.click()
        return self.result()


def _click_box(click=None):
    return type("_Box", (_ClickBox,), {"CLICK": click, "made": []})


@pytest.fixture
def enter_box(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "native")    # past the seams' headless early answer (the app is built)
    return _click_box()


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


@pytest.mark.parametrize("asker, click, want", [
    ("_ask_disk_conflict", "Overwrite", "overwrite"),
    ("_ask_disk_conflict", "Reload from disk", "reload"),
    ("_ask_job_close", "Stop it and close", "stop"),
    ("_ask_coop_close", "End co-op and close", True),
])
def test_a_named_button_on_a_close_question_is_the_answer(win, monkeypatch, asker, click, want):
    """The author's CHOICE survives the free: a custom button's exec code is never Accepted, so only a
    ``clickedButton()`` read on every answer (``always=True``) -- before the box goes -- can tell Overwrite from
    Reload, or End co-op from Cancel. Answered with the DEFAULT button (Cancel on two of these) the fence above
    cannot tell a read from no read; this one clicks the named button."""
    monkeypatch.setenv("QT_QPA_PLATFORM", "native")    # past the seams' headless early answer (the app is built)
    box = _click_box(click)
    monkeypatch.setattr(shell, "QMessageBox", box)
    ask = getattr(win, asker)
    assert (ask("ROOM") if asker == "_ask_disk_conflict" else ask()) == want
    assert len(box.made) == 1
    _flush()
    assert _all_gone(box.made) and win.findChildren(QMessageBox) == []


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
