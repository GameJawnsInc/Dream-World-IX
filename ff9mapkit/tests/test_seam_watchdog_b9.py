"""Fences for the watchdog lane of GUI audit batch 9's tail: a seam fence that is bypassed FAILS, it never hangs.

* G1 -- a fence that answers a dialog or a menu through an instance seam (``_exec_dialog``, ``_exec_menu``,
  ``_run_dialog``, a canvas's exec seam: the real widget is built, the stub answers it, no exec runs) HUNG the
  run with no output the day a call site stopped spending that seam: the real ``QInputDialog.exec`` /
  ``QMenu.exec`` then waits for a key forever under offscreen, and pytest-timeout is not installed. Batch 9's
  cross-lane review reproduced it by bypassing tracedoc's ``_ask_field_id``, backdrop's vertex menu, placedoc's
  ``_choose_hit`` and ``_ask_message``, and (under batch 8's fences) backdrop's region menu. Three files carried
  their own copy of a modal-only watchdog (a bypassed MENU still hung them) and two fences their own popup-only
  one. There is now ONE watchdog, ``seam_watchdog`` in ``tests/conftest.py``, opt-in by name: while an exec
  loop holds a modal dialog or a popup menu past a short grace, it closes it and the test FAILS naming the
  widget's class and words. Every fence file that stubs one of those seams spends it (an autouse fixture in
  the module, or the one test that stubs), and so does every fence that answers a REAL exec from a polling
  timer with a deadline (the route menu, the Add-unit picker, the card pickers): a poll that gives up leaves
  the exec waiting forever.
* G2 -- the fences on that fix. (a) A child pytest, run in a SUBPROCESS with a timeout (so a broken watchdog
  cannot hang this run), deliberately execs real dialogs and menus under the fixture -- a QInputDialog, a QMenu,
  a static QMessageBox, a dialog whose own close path asks "Stop it?" (setupdialog's shape), one that refuses to
  close or hide, one whose words cannot be read, and a prompt a fixture's TEARDOWN runs: each FAILS (or ERRORS,
  at teardown) within seconds, naming the widget, and a quiet test under the same fixture passes. In-process
  calibrations pin the watchdog's restraint (a real exec answered inside the grace is left to answer; a modal a
  test shows and pumps itself is left alone) and that its close runs from the event loop, never inside its own
  look. (b) A call-site census: an AST scan of ``tests/*.py`` fails on any test that stubs a seam, or answers a
  real exec from the event loop (a QTimer), without the watchdog; a module that spends the watchdog anywhere is
  held to it for its prompt-level seams too (``_ask_*``, ``_confirm*``, ``_choose*``, ``_pick*``, ``_prompt*``,
  ``_tell*``, ``*_menu``). The census follows a test through module helpers, fixtures (``name=`` aliases,
  ``usefixtures`` and its aliases, autouse, ``pytestmark``), stand-in classes, and a Test class's helpers, hooks
  and fixtures; it reads a seam name held in a variable, a dict or an instance ``__dict__``, and
  ``patch.multiple`` / ``patch.dict``; and it flags a module that shadows the shared watchdog with its own. It is
  calibrated on sources with known answers, must find the known fences (a blind scan passes everything), and
  every real fence file with its watchdog request cut out must fail it.

Offscreen; nothing here measures a width. Nothing reaches the developer's machine: the child runs from a tmp
folder with its own ini and no cache, the dialogs are parentless and drained (THE GC-CHILD LAW).
"""
from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6", reason="GUI extra not installed")

from PySide6.QtCore import Qt, QTimer                                        # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog                          # noqa: E402

TESTS = Path(__file__).resolve().parent                     # ff9mapkit/tests
KIT = TESTS.parent                                          # ff9mapkit/ (where ``tests`` imports as a package)

#: the instance seams a fence answers a real dialog or menu through
SEAMS = ("_exec_dialog", "_exec_menu", "_run_dialog")
#: the prompt-level seams (a prompt or a menu answered one level up): held to the same rule in every module that
#: spends the watchdog at all. (The 39 Qt test files -- 390 tests -- that stub one and spend no watchdog are
#: deferred: widening the rule to them is its own row -- it is not this lane's letter, each file needs its own run
#: under the watchdog, and it would turn every concurrent lane's new prompt fence red at integration.)
PROMPT_SEAM = re.compile(r"_(?:ask|confirm|choose|prompt|pick|tell)(?:_\w+)?|_\w+_menu")
WATCHDOG = "seam_watchdog"
ANSWER = "<a QTimer answer>"                     # a real exec answered from the event loop
#: the files that stubbed a seam when this census was written -- a scan that stops finding them is blind
KNOWN_SEAM_FENCES = {
    "test_workspace_dialogs_b7.py", "test_workspace_dialogs_b9.py", "test_workspace_shell_docs_b8.py",
    "test_workspace_floorplan.py", "test_workspace_place_import_b8.py", "test_workspace_shell_recent_b9.py",
    "test_workspace_trace_menus_b9.py",
}
#: the files that answered a REAL exec from the event loop when this census was written
KNOWN_ANSWER_FENCES = {
    "test_workspace_behavior_cutscene_b7.py", "test_workspace_forms_b7.py", "test_workspace_dialogs_b9.py",
}


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _teardown(qt_drain):
    """THE GC-CHILD LAW: the dialogs a test built die parked, never under a forced GC pass."""
    yield
    qt_drain()


# ================================================================== G2b: the call-site census
_SETTERS = {"setattr": None, "object": 1, "patch": 0}   # where the NAME sits (setattr: 1 with three args, else 0)
_DICT_SETTERS = {"update", "dict"}                       # x.__dict__.update({...}), patch.dict(x.__dict__, {...})
_HOOKS = {"setup_method", "teardown_method", "setup", "teardown", "setup_class", "teardown_class"}
_WD = "<the watchdog>"


def _strs(node):
    """Every str constant under ``node`` -- docstrings excepted (prose is not code)."""
    docs = set()
    for n in ast.walk(node):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body:
            first = n.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                docs.add(id(first.value))
    return {n.value for n in ast.walk(node)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs}


def _instance_dict(v):
    """``x.__dict__`` or ``vars(x)``: a subscript write into one sets an attribute."""
    return (isinstance(v, ast.Attribute) and v.attr == "__dict__") or \
        (isinstance(v, ast.Call) and getattr(v.func, "id", None) == "vars")


def _stubs(node, is_seam, consts=()):
    """``(line, what)`` for every place under ``node`` that assigns or stubs a seam (``is_seam(name)``) -- or
    answers a real exec from the event loop (``what`` is :data:`ANSWER`)."""
    out, spelled = [], None

    def named(arg, line):
        nonlocal spelled
        if isinstance(arg, ast.Constant):
            s = arg.value.rsplit(".", 1)[-1] if isinstance(arg.value, str) else ""
            return [(line, s)] if is_seam(s) else []
        if spelled is None:          # a name held in a variable, a loop or a dict: any seam this code spells out
            spelled = sorted({s.rsplit(".", 1)[-1] for s in _strs(node) | set(consts)
                              if is_seam(s.rsplit(".", 1)[-1])})
        return [(line, s) for s in spelled]

    for n in ast.walk(node):
        if isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
            for t in (n.targets if isinstance(n, ast.Assign) else [n.target]):
                for a in ast.walk(t):
                    if isinstance(a, ast.Attribute) and is_seam(a.attr):
                        out.append((n.lineno, a.attr))
                    elif isinstance(a, ast.Subscript) and _instance_dict(a.value):
                        out += named(a.slice, n.lineno)
        elif isinstance(n, ast.Call):
            f = n.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", None)
            if name in _SETTERS:          # setattr(x, "_run_dialog", f), monkeypatch.setattr, patch.object, patch
                for a in n.args:
                    if isinstance(a, ast.Constant):
                        out += named(a, n.lineno)
                at = _SETTERS[name] if _SETTERS[name] is not None else (1 if len(n.args) >= 3 else 0)
                if len(n.args) > at and not isinstance(n.args[at], ast.Constant):
                    out += named(n.args[at], n.lineno)
            elif name in _DICT_SETTERS:
                for a in n.args:
                    if isinstance(a, ast.Dict):
                        for k in a.keys:
                            if isinstance(k, ast.Constant):
                                out += named(k, n.lineno)
            out += [(n.lineno, k.arg) for k in n.keywords if k.arg and is_seam(k.arg)]   # patch.multiple(x, _seam=f)
            if name == "singleShot" or (name == "connect" and isinstance(f, ast.Attribute)
                                        and isinstance(f.value, ast.Attribute) and f.value.attr == "timeout"):
                out.append((n.lineno, ANSWER))
        elif isinstance(n, ast.ClassDef):                   # a stand-in class overriding the seam
            for b in n.body:
                if isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef)) and is_seam(b.name):
                    out.append((b.lineno, b.name))
                elif isinstance(b, ast.Assign):
                    out += [(b.lineno, t.id) for t in b.targets if isinstance(t, ast.Name) and is_seam(t.id)]
    return out


def _marked(expr, alias=None):
    """The fixture names an expression carries through ``usefixtures`` (or a module-level alias of one)."""
    alias = alias or {}
    out = set()
    for n in ast.walk(expr):
        if isinstance(n, ast.Call) and getattr(n.func, "attr", None) == "usefixtures":
            out |= {a.value for a in n.args if isinstance(a, ast.Constant) and isinstance(a.value, str)}
        elif isinstance(n, ast.Name) and n.id in alias:
            out |= alias[n.id]
    return out


def _marked_all(decorators, alias):
    return set().union(*(_marked(d, alias) for d in decorators))


def _fixture_info(fn):
    """None for a plain function; else ``(the name pytest registers it under, autouse)``."""
    for d in fn.decorator_list:
        call = d if isinstance(d, ast.Call) else None
        target = call.func if call else d
        if getattr(target, "attr", getattr(target, "id", None)) == "fixture":
            kw = {k.arg: k.value for k in call.keywords} if call else {}
            auto = isinstance(kw.get("autouse"), ast.Constant) and bool(kw["autouse"].value)
            name = kw["name"].value if isinstance(kw.get("name"), ast.Constant) else fn.name
            return name, auto
    return None


def _params(fn):
    a = fn.args
    return {x.arg for x in (*a.posonlyargs, *a.args, *a.kwonlyargs)}


def _closure(start, *edges):
    seen, todo = set(), [start]
    while todo:
        k = todo.pop()
        if k not in seen:
            seen.add(k)
            for e in edges:
                todo += e.get(k, ())
    return seen


def census(src, fname="<module>", *, home=False):
    """The census of one test module's source: a list of plain sentences, one per test (or module-level verdict)
    that stubs a seam or answers a real exec from the event loop without the watchdog. Empty == clean.
    ``home`` is tests/conftest.py, where the fixture named ``seam_watchdog`` IS the watchdog."""
    tree = ast.parse(src)
    family = home or WATCHDOG in _marked(tree) or any(isinstance(n, ast.arg) and n.arg == WATCHDOG
                                                      for n in ast.walk(tree))

    def is_seam(s):
        return s in SEAMS or (family and PROMPT_SEAM.fullmatch(s) is not None)

    consts, alias, module_marks = set(), {}, set()
    for n in tree.body:
        if isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value is not None:
            consts |= _strs(n.value)
            carried = _marked(n.value, alias)
            for t in (n.targets if isinstance(n, ast.Assign) else [n.target]):
                if isinstance(t, ast.Name) and carried:
                    alias[t.id] = carried
                    if t.id == "pytestmark":
                        module_marks |= carried

    nodes, named = {}, {}                 # key -> its code; a module-level Name -> key
    fixtures = {None: {}}                 # scope (None: the module, else a Test class) -> {its name: (key, auto)}
    tests, hooks, class_marks = [], {}, {}
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            nodes[n.name] = named[n.name] = n
            fx = _fixture_info(n)
            if fx:
                fixtures[None][fx[0]] = (n.name, fx[1])
            elif n.name.startswith("test"):
                tests.append((n.name, None))
        elif isinstance(n, ast.ClassDef) and n.name.startswith("Test"):
            fixtures[n.name], hooks[n.name] = {}, []
            class_marks[n.name] = _marked_all(n.decorator_list, alias)
            for b in n.body:
                if isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    key = f"{n.name}::{b.name}"
                    nodes[key] = b                          # EVERY method is a node: a helper, a hook, a fixture
                    fx = _fixture_info(b)
                    if fx:
                        fixtures[n.name][fx[0]] = (key, fx[1])
                    elif b.name.startswith("test"):
                        tests.append((key, n.name))
                    elif b.name in _HOOKS:
                        hooks[n.name].append(key)
                elif isinstance(b, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "pytestmark"
                                                       for t in b.targets):
                    class_marks[n.name] |= _marked(b.value, alias)
        elif isinstance(n, ast.ClassDef):
            nodes[n.name] = named[n.name] = n
    named = {k: k for k in named}

    problems = []
    if not home:                          # a local fixture of that name shadows the shared one: it arms nothing
        shadows = sorted({nodes[k].lineno for scope in fixtures.values() for reg, (k, _a) in scope.items()
                          if reg == WATCHDOG})
        shadows += [n.lineno for n in tree.body if isinstance(n, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == WATCHDOG for t in n.targets)]
        if shadows:
            problems.append(f"{fname} defines its own {WATCHDOG} (line {', '.join(map(str, shadows))}) -- it shadows "
                            "the shared one in tests/conftest.py, so a request for it there arms nothing")
    wd_keys = {_WD}
    if home and WATCHDOG in fixtures[None]:
        wd_keys.add(fixtures[None][WATCHDOG][0])

    def fixture_key(name, cls):
        if cls is not None and name in fixtures[cls]:
            return fixtures[cls][name][0]
        if name in fixtures[None]:
            return fixtures[None][name][0]
        return _WD if name == WATCHDOG else None

    fix_edges, code_edges = {}, {}
    for key, node in nodes.items():
        cls = key.split("::")[0] if "::" in key else None
        asked = set()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            asked = _params(node) | _marked_all(node.decorator_list, alias)
        fix_edges[key] = {k for k in (fixture_key(p, cls) for p in asked) if k and k != key}
        reach = {named[x.id] for x in ast.walk(node) if isinstance(x, ast.Name) and x.id in named}
        if cls is not None:                               # self._answer(...), cls._stub
            reach |= {f"{cls}::{x.attr}" for x in ast.walk(node) if isinstance(x, ast.Attribute)
                      and isinstance(x.value, ast.Name) and x.value.id in ("self", "cls")
                      and f"{cls}::{x.attr}" in nodes}
        code_edges[key] = reach - {key}
    for key, cls in tests:                                # what pytest brings up around a test, unasked
        unasked = set(module_marks) | {reg for reg, (_k, auto) in fixtures[None].items() if auto}
        if cls is not None:
            unasked |= class_marks[cls] | {reg for reg, (_k, auto) in fixtures[cls].items() if auto}
            code_edges[key] |= set(hooks[cls])
        fix_edges[key] |= {k for k in (fixture_key(p, cls) for p in unasked) if k and k != key}

    def watched(key):
        return bool(_closure(key, fix_edges) & wd_keys)

    direct = {k: _stubs(v, is_seam, consts) for k, v in nodes.items()}
    reached = set()
    for key, _cls in tests:
        r = _closure(key, fix_edges, code_edges)
        reached |= r
        found = {s for k in r for s in direct.get(k, ())}
        if not found or watched(key):
            continue
        seams = sorted({s for _, s in found if s != ANSWER})
        what = " and ".join(([f"stubs {', '.join(seams)}"] if seams else [])
                            + (["answers a real exec from the event loop (a QTimer)"]
                               if any(s == ANSWER for _, s in found) else []))
        lines = ", ".join(str(ln) for ln in sorted({ln for ln, _ in found}))
        problems.append(f"{fname}::{key} {what} (line {lines}) and does not request the {WATCHDOG} -- a bypassed "
                        "seam or a missed answer there would hang the run instead of failing it")
    covering = [k for scope in fixtures.values() for (k, _a) in scope.values() if watched(k)]
    for k in covering:                    # wherever a fixture that brings the watchdog up runs, it is up
        reached |= _closure(k, fix_edges, code_edges)
    module_wide = any(watched(k) for (k, auto) in fixtures[None].values() if auto) or any(
        (fixture_key(p, None) in wd_keys) or (fixture_key(p, None) and watched(fixture_key(p, None)))
        for p in module_marks)
    orphans = sorted({s for k, ss in direct.items() if k not in reached for s in ss})
    orphans += sorted(s for n in tree.body if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef,
                                                                 ast.ClassDef)) for s in _stubs(n, is_seam, consts))
    if orphans and not module_wide:
        problems.append(f"{fname} stubs {', '.join(sorted({s for _, s in orphans}))} (line "
                        f"{', '.join(str(ln) for ln in sorted({ln for ln, _ in orphans}))}) where the census cannot "
                        f"follow it to a test, and has no module-wide {WATCHDOG} (an autouse fixture or pytestmark)")
    return problems


def _census_sources():
    """``{file name: source}`` for every module under tests/ the census reads (its text names a seam, the watchdog
    or a QTimer answer at all; the AST decides)."""
    out = {}
    for p in sorted(TESTS.glob("*.py")):
        src = p.read_text(encoding="utf-8")
        if any(s in src for s in (*SEAMS, WATCHDOG, "singleShot", ".timeout.connect")):
            out[p.name] = src
    return out


def _stubbing(srcs, what):
    """The files whose code stubs an exec seam (``what="seam"``) or answers from the event loop (``"answer"``)."""
    def hit(src):
        return [s for _, s in _stubs(ast.parse(src), lambda s: s in SEAMS)
                if (s == ANSWER) == (what == "answer")]
    return {name for name, src in srcs.items() if name != "conftest.py" and hit(src)}


_CAL_HEAD = "import pytest\n\n"
_CALIBRATION = [
    # (case, source, the tests the census must name -- "<module>" for a module-level verdict)
    ("a direct assign, no watchdog", """
        def test_a(win):
            win._exec_menu = lambda m, p: None
        """, {"test_a"}),
    ("a direct assign, the watchdog requested", """
        def test_a(win, seam_watchdog):
            win._exec_menu = lambda m, p: None
        """, set()),
    ("through a helper the test calls", """
        def _answer(doc):
            doc.canvas._exec_menu = lambda m, p: None

        def test_a(doc):
            _answer(doc)

        def test_b(doc):
            assert doc
        """, {"test_a"}),
    ("a helper, an autouse fixture brings the watchdog", """
        @pytest.fixture(autouse=True)
        def _dog(seam_watchdog):
            yield

        def _answer(doc):
            doc._exec_dialog = lambda d: 1

        def test_a(doc):
            _answer(doc)
        """, set()),
    ("monkeypatch.setattr with the seam's name", """
        def test_a(win, monkeypatch):
            monkeypatch.setattr(win, "_run_dialog", lambda d: True)
        """, {"test_a"}),
    ("usefixtures on the test", """
        @pytest.mark.usefixtures("seam_watchdog")
        def test_a(win, monkeypatch):
            monkeypatch.setattr(win, "_run_dialog", lambda d: True)
        """, set()),
    ("a fixture stubs, the test requests it", """
        @pytest.fixture
        def doc(app):
            d = make()
            d._exec_dialog = lambda dlg: 1
            return d

        def test_a(doc):
            assert doc
        """, {"test_a"}),
    ("a fixture that stubs, reached through usefixtures", """
        @pytest.fixture
        def quiet(win):
            win._run_dialog = lambda d: True

        @pytest.mark.usefixtures("quiet")
        def test_a(win):
            win.new_field()
        """, {"test_a"}),
    ("pytestmark carries the watchdog", """
        pytestmark = [pytest.mark.gui, pytest.mark.usefixtures("seam_watchdog")]

        @pytest.fixture
        def doc(app):
            d = make()
            d._exec_dialog = lambda dlg: 1
            return d

        def test_a(doc):
            assert doc
        """, set()),
    ("a stand-in class overriding the seam", """
        class _Quiet(PlanCanvas):
            def _exec_menu(self, menu, pos):
                return None

        def test_a(app):
            _Quiet()
        """, {"test_a"}),
    ("patch.object with a dotted target", """
        from unittest import mock

        def test_a(app):
            with mock.patch("ff9mapkit.workspace.shell.Workspace._run_dialog", lambda s, d: True):
                pass
        """, {"test_a"}),
    ("calling or deleting the seam is not a stub", """
        def test_a(win):
            win._exec_menu(None, None)
            del win._exec_menu
        """, set()),
    ("a stub no test reaches, no module-wide watchdog", """
        def _answer(doc):
            doc._exec_menu = lambda m, p: None
        """, {"<module>"}),
    ("a stub no test reaches, pytestmark covers it", """
        pytestmark = pytest.mark.usefixtures("seam_watchdog")

        def _answer(doc):
            doc._exec_menu = lambda m, p: None
        """, set()),
    ("a covering fixture reached through another autouse fixture", """
        @pytest.fixture
        def guard(seam_watchdog):
            return seam_watchdog

        @pytest.fixture(autouse=True)
        def _auto(guard):
            yield

        def test_a(win):
            win._run_dialog = lambda d: True
        """, set()),
    ("an autouse fixture that does NOT request the watchdog covers nothing", """
        @pytest.fixture(autouse=True)
        def _teardown(qt_drain):
            yield

        def test_a(win):
            win._run_dialog = lambda d: True
        """, {"test_a"}),
    ("a seam named inside a string is not code", """
        SRC = "win._run_dialog = drive"

        def test_a():
            assert "_exec_menu" in SRC + "doc._exec_menu = f"
        """, set()),
    ("a Test-class method, the class carries usefixtures", """
        @pytest.mark.usefixtures("seam_watchdog")
        class TestMenus:
            def test_a(self, doc):
                doc._exec_menu = lambda m, p: None

        class TestBare:
            def test_b(self, doc):
                doc._exec_menu = lambda m, p: None
        """, {"TestBare::test_b"}),
    # ---- the review round's shapes
    ("a Test-class helper method the test calls through self", """
        class TestMenus:
            def _answer(self, doc):
                doc._exec_menu = lambda m, p: None

            def test_a(self, doc):
                self._answer(doc)

            def test_b(self, doc):
                assert doc
        """, {"TestMenus::test_a"}),
    ("a Test-class setup_method that stubs", """
        class TestMenus:
            def setup_method(self):
                self.doc = make()
                self.doc._exec_dialog = lambda d: 1

            def test_a(self):
                assert self.doc
        """, {"TestMenus::test_a"}),
    ("a Test-class fixture that stubs", """
        class TestMenus:
            @pytest.fixture
            def doc(self):
                d = make()
                d._run_dialog = lambda dlg: True
                return d

            def test_a(self, doc):
                assert doc
        """, {"TestMenus::test_a"}),
    ("a Test-class autouse fixture that stubs", """
        class TestMenus:
            @pytest.fixture(autouse=True)
            def _stub(self, doc):
                doc._exec_menu = lambda m, p: None

            def test_a(self, doc):
                doc.canvas._region_menu(0, None)
        """, {"TestMenus::test_a"}),
    ("a Test-class fixture that stubs and requests the watchdog itself", """
        class TestMenus:
            @pytest.fixture(autouse=True)
            def _stub(self, doc, seam_watchdog):
                doc._exec_menu = lambda m, p: None

            def test_a(self, doc):
                doc.canvas._region_menu(0, None)
        """, set()),
    ("setattr with the name held in a module constant", """
        SEAM = "_exec_menu"

        def test_a(win):
            setattr(win, SEAM, lambda m, p: None)
        """, {"test_a"}),
    ("monkeypatch.setattr with the name held in a variable", """
        def test_a(doc, monkeypatch):
            seam = "_exec_dialog"
            monkeypatch.setattr(doc, seam, lambda d: 1)
        """, {"test_a"}),
    ("a dict of stubs set in a loop", """
        def test_a(doc):
            stub = {"_exec_menu": lambda m, p: None}
            for k, v in stub.items():
                setattr(doc, k, v)
        """, {"test_a"}),
    ("an instance __dict__ write", """
        def test_a(win):
            win.__dict__["_exec_menu"] = lambda m, p: None
        """, {"test_a"}),
    ("a vars() write with the name in a variable", """
        def test_a(win):
            name = "_run_dialog"
            vars(win)[name] = lambda d: True
        """, {"test_a"}),
    ("an ordinary subscript write is not a stub", """
        def test_a(win):
            names = {"_exec_menu": 0}
            names["_exec_menu"] = 1
            rows = [0]
            rows[0] = "_exec_menu"
        """, set()),
    ("mock.patch.multiple with the seam as a keyword", """
        from unittest import mock

        def test_a(win):
            with mock.patch.multiple(win, _run_dialog=lambda d: True):
                pass
        """, {"test_a"}),
    ("mock.patch.dict over an instance __dict__", """
        from unittest import mock

        def test_a(win):
            with mock.patch.dict(win.__dict__, {"_exec_dialog": lambda d: 1}):
                pass
        """, {"test_a"}),
    ("a module that shadows the shared watchdog with a no-op", """
        @pytest.fixture
        def seam_watchdog():
            yield None

        def test_a(win, seam_watchdog):
            win._run_dialog = lambda d: True
        """, {"<module>", "test_a"}),
    ("a shared fixture that stubs and requests the watchdog itself, no tests here", """
        @pytest.fixture
        def quiet_menus(doc, seam_watchdog):
            doc.canvas._exec_menu = lambda m, p: None
            return doc
        """, set()),
    ("autouse=1 is autouse", """
        @pytest.fixture(autouse=1)
        def _dog(seam_watchdog):
            yield

        def test_a(win):
            win._run_dialog = lambda d: True
        """, set()),
    ("usefixtures through a module-level alias", """
        WATCHED = pytest.mark.usefixtures("seam_watchdog")

        @WATCHED
        def test_a(win):
            win._run_dialog = lambda d: True
        """, set()),
    ("an autouse fixture registered under a name= alias", """
        @pytest.fixture(autouse=True, name="_dog")
        def _dog_impl(seam_watchdog):
            yield

        def test_a(win):
            win._run_dialog = lambda d: True
        """, set()),
    ("a fixture registered under a name= alias, requested by that name", """
        @pytest.fixture(name="guard")
        def _guard_impl(seam_watchdog):
            return seam_watchdog

        def test_a(win, guard):
            win._run_dialog = lambda d: True
        """, set()),
    ("a covering fixture the test does not use", """
        @pytest.fixture
        def guard(seam_watchdog):
            return seam_watchdog

        def test_a(win):
            win._run_dialog = lambda d: True
        """, {"test_a"}),
    ("a real exec answered from a polling timer", """
        def test_a(doc):
            def answer():
                up = QApplication.activeModalWidget()
                if up is None:
                    QTimer.singleShot(10, answer)
                else:
                    up.accept()
            QTimer.singleShot(0, answer)
            doc._ask_unit_dialog(["porter"])
        """, {"test_a"}),
    ("a polling timer, the watchdog requested", """
        def test_a(doc, seam_watchdog):
            QTimer.singleShot(0, lambda: QApplication.activeModalWidget().accept())
            doc._ask_unit_dialog(["porter"])
        """, set()),
    ("a repeating timer answers", """
        def test_a(doc):
            poll = QTimer()
            poll.timeout.connect(lambda: None)
            poll.start()
        """, {"test_a"}),
    ("a prompt-level seam where the module spends the watchdog", """
        def test_a(doc, seam_watchdog):
            doc._exec_menu = lambda m, p: None

        def test_b(doc, monkeypatch):
            monkeypatch.setattr(doc, "_ask_room_name", lambda cur: "HALL")
            doc._ask_out = lambda: "out"
            doc.canvas._region_menu = lambda i, p: None
        """, {"test_b"}),
    ("a prompt-level seam where the module spends no watchdog (deferred scope)", """
        def test_b(doc, monkeypatch):
            monkeypatch.setattr(doc, "_ask_room_name", lambda cur: "HALL")
        """, set()),
]


@pytest.mark.parametrize("case, src, want", _CALIBRATION, ids=[c[0] for c in _CALIBRATION])
def test_the_census_is_calibrated_on_sources_with_known_answers(case, src, want):
    """Calibrate the instrument before it judges: each source's verdict is known."""
    said = census(_CAL_HEAD + textwrap.dedent(src), "cal.py")
    got = set()
    for s in said:
        head = s.split(" ", 1)[0]
        got.add(head.split("::", 1)[1] if "::" in head else "<module>")
    assert got == want, f"{case}: the census said {said}"


def test_the_home_of_the_watchdog_is_not_its_own_shadow():
    """tests/conftest.py DEFINES the watchdog: read as its home, its fixture is the watchdog itself (its own
    QTimer is not an unwatched answer), and read as any other module it would be a shadow -- so the census
    distinguishes the two."""
    src = (TESTS / "conftest.py").read_text(encoding="utf-8")
    assert census(src, "conftest.py", home=True) == []
    assert any("shadows" in p for p in census(src, "conftest.py")), "premise: conftest defines the fixture"


def test_every_test_that_stubs_a_seam_requests_the_watchdog():
    """THE CALL-SITE CENSUS: a test under tests/ that stubs ``_exec_dialog``, ``_exec_menu`` or ``_run_dialog`` --
    or answers a real exec from a QTimer -- without the shared watchdog would HANG the run, with no output, the day
    its call site stops spending the seam (or its poll gives up). Request ``seam_watchdog`` (tests/conftest.py) in
    that test, or in an autouse fixture of its module; a module that spends it anywhere covers its prompt-level
    seams too."""
    srcs = _census_sources()
    problems = [p for name, src in srcs.items() for p in census(src, name, home=(name == "conftest.py"))]
    assert not problems, "\n".join(problems)


def test_the_census_sees_the_known_fences():
    """A blind scan passes everything: it must find the fences that stub a seam, and the ones that answer a real
    exec from the event loop, today."""
    srcs = _census_sources()
    missing = (KNOWN_SEAM_FENCES - _stubbing(srcs, "seam")) | (KNOWN_ANSWER_FENCES - _stubbing(srcs, "answer"))
    assert not missing, f"the census no longer sees a seam stub or a QTimer answer in {sorted(missing)} -- the " \
                        "scanner went blind (or the fence moved: update KNOWN_SEAM_FENCES / KNOWN_ANSWER_FENCES)"


@pytest.mark.parametrize("name", sorted(KNOWN_SEAM_FENCES | KNOWN_ANSWER_FENCES))
def test_each_fence_fails_the_census_with_its_watchdog_cut_out(name):
    """Teeth, on the real files: cut every request for the watchdog out of a fence file and the census names its
    tests. (So each file's request is the one the census reads -- not a passing scan of nothing.)"""
    src = (TESTS / name).read_text(encoding="utf-8")
    assert WATCHDOG in src, f"premise: {name} requests the {WATCHDOG}"
    assert census(src, name) == [], f"premise: {name} is clean as it stands"
    cut = census(src.replace(WATCHDOG, "_no_watchdog_"), name)
    assert cut and all(name in p for p in cut), f"{name} with its watchdog cut out still passed the census"


def test_the_floorplan_fences_cover_their_prompt_seams_module_wide():
    """The floorplan fences answer most of their prompts one level up (``_ask_room_name``, ``_ask_out``,
    ``_ask_open``, ``_ask_paint_room``, ``_ask_import``, ``_ask_room_camera``, ``_ask_discard``): a call site
    that inlined one as a static ``QInputDialog.getText`` hung ``test_the_door_menu_and_room_menu_are_seams_not_
    popups`` with no output. The file arms the watchdog module-wide; point that autouse fixture at anything else
    (the K1 menu fence still asks for it by name) and the census names the prompt fences it left bare."""
    name = "test_workspace_floorplan.py"
    src = (TESTS / name).read_text(encoding="utf-8")
    arm = "def _no_modal_past_the_seam(seam_watchdog):"
    assert src.count(arm) == 1, f"premise: {name} arms the watchdog in one autouse fixture"
    assert census(src, name) == []
    said = census(src.replace(arm, "def _no_modal_past_the_seam(qt_drain):"), name)
    bare = " ".join(said)
    assert "test_the_door_menu_and_room_menu_are_seams_not_popups" in bare and "_ask_room_name" in bare \
        and "_ask_out" in bare, f"the census did not hold the floorplan's prompt seams to the watchdog: {said}"
    assert "test_answered_room_and_door_menus_leave_no_menu_under_the_chart" not in bare, \
        "premise: the K1 fence asks for the watchdog itself"


# ================================================================== G2a: a bypass FAILS, in seconds
_CHILD = '''
import json
import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication, QDialog, QInputDialog, QLabel, QMenu, QMessageBox, QVBoxLayout

OUT = os.environ["SEAM_WATCHDOG_CHILD_OUT"]


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _took(what, t0):
    rec = json.loads(open(OUT, encoding="utf-8").read()) if os.path.exists(OUT) else {}
    rec[what] = time.monotonic() - t0
    open(OUT, "w", encoding="utf-8").write(json.dumps(rec))


class _AsksOnClose(QDialog):
    """setupdialog.SetupHealthDialog's shape while a step runs: reject() -> close() -> closeEvent asks "Stop it?"
    through a static QMessageBox (an exec of its own) and stays open unless the answer is Yes."""

    def reject(self):
        self.close()

    def closeEvent(self, ev):
        if QMessageBox.question(self, "Setup is still running", "Stop it?") != QMessageBox.StandardButton.Yes:
            ev.ignore()
            return
        ev.accept()


class _RefusesEverything(QDialog):
    """Will not reject, will not close, and its own setVisible will not hide it."""

    def reject(self):
        pass

    def closeEvent(self, ev):
        ev.ignore()

    def setVisible(self, visible):
        if visible:
            super().setVisible(visible)


class _UnreadableLabel(QLabel):
    def text(self):
        raise RuntimeError("its model is not loaded")


class _Card(QDialog):
    pass


def test_a_real_prompt_past_its_seam(app, seam_watchdog):
    dlg = QInputDialog()
    dlg.setWindowTitle("Gateway target")
    dlg.setLabelText("Destination field id:")
    t0 = time.monotonic()
    dlg.exec()                         # what a call site that stopped spending _exec_dialog does
    _took("dialog", t0)


def test_a_real_menu_past_its_seam(app, seam_watchdog):
    menu = QMenu()
    menu.addAction("Delete door0")
    menu.addSeparator()
    menu.addAction("Set gateway target")
    t0 = time.monotonic()
    menu.exec(QPoint(0, 0))            # what a canvas that stopped spending _exec_menu does
    _took("menu", t0)


def test_a_static_box_past_its_seam(app, seam_watchdog):
    t0 = time.monotonic()
    QMessageBox.question(None, "Delete door0?", "The door and its target go.")   # built and exec'd in C++
    _took("static", t0)


def test_a_dialog_that_asks_on_close_past_its_seam(app, seam_watchdog):
    dlg = _AsksOnClose()
    dlg.setWindowTitle("Setup & Health")
    t0 = time.monotonic()
    dlg.exec()                         # the close the watchdog makes opens a prompt of its own
    _took("asks_on_close", t0)


def test_a_dialog_that_refuses_to_close_or_hide_past_its_seam(app, seam_watchdog):
    dlg = _RefusesEverything()
    dlg.setWindowTitle("Stubborn")
    t0 = time.monotonic()
    dlg.exec()
    _took("refuses", t0)


def test_a_dialog_whose_words_cannot_be_read_past_its_seam(app, seam_watchdog):
    dlg = _Card()
    lay = QVBoxLayout(dlg)
    lab = _UnreadableLabel("x")
    lay.addWidget(lab)
    t0 = time.monotonic()
    dlg.exec()
    _took("unreadable", t0)


@pytest.fixture
def asks_at_teardown(app, seam_watchdog):
    yield
    dlg = QInputDialog()
    dlg.setWindowTitle("Save before closing?")
    dlg.setLabelText("Room name:")
    t0 = time.monotonic()
    dlg.exec()                         # a fixture's teardown that runs a prompt past its seam
    _took("teardown", t0)


def test_a_prompt_past_its_seam_at_teardown(asks_at_teardown):
    pass


def test_a_quiet_test_under_the_watchdog_passes(app, seam_watchdog):
    assert seam_watchdog.seen == []
'''

CHILD_TIMEOUT_S = 120                    # a broken watchdog hangs the CHILD, and this run kills it here
#: test -> what its failure must name (a teardown prompt is an ERROR of its test, at teardown)
_CHILD_WANTS = {
    "test_a_real_prompt_past_its_seam": ["QInputDialog titled 'Gateway target' saying 'Destination field id:'"],
    "test_a_real_menu_past_its_seam": ["QMenu offering 'Delete door0', 'Set gateway target'"],
    "test_a_static_box_past_its_seam": ["QMessageBox titled 'Delete door0?' saying 'The door and its target go.'"],
    "test_a_dialog_that_asks_on_close_past_its_seam": [
        "_AsksOnClose titled 'Setup & Health'", "QMessageBox titled 'Setup is still running' saying 'Stop it?'"],
    "test_a_dialog_that_refuses_to_close_or_hide_past_its_seam": ["_RefusesEverything titled 'Stubborn'"],
    "test_a_dialog_whose_words_cannot_be_read_past_its_seam": ["_Card (its words could not be read: RuntimeError)"],
    "teardown:test_a_prompt_past_its_seam_at_teardown": [
        "QInputDialog titled 'Save before closing?' saying 'Room name:'"],
}


def _sections(said):
    """``{test name: its failure section}`` (``teardown:<name>`` for an error at teardown) of a pytest report."""
    heads = list(re.finditer(r"^_{3,} (ERROR at teardown of )?(test_\w+) _{3,}\s*$", said, re.M))
    out = {}
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(said)
        out[("teardown:" if m.group(1) else "") + m.group(2)] = said[m.end():end]
    return out


def test_a_real_dialog_and_menu_past_their_seams_fail_in_seconds_never_hang(tmp_path):
    """The child execs REAL dialogs and menus under the watchdog with nothing to answer them -- a QInputDialog, a
    QMenu, a static QMessageBox (built and exec'd in C++, the call a regression past an instance seam most often
    makes), a dialog whose own close path asks "Stop it?" (the watchdog's close must not run inside its own look,
    or that prompt waits forever), one that refuses to close or hide, one whose words cannot be read, and a prompt a
    fixture runs at TEARDOWN: each test FAILS (the teardown one ERRORS at teardown), naming every widget closed,
    and each exec returned within seconds; the quiet test beside them passes. Run in a subprocess with a timeout,
    so a broken watchdog fails THIS test instead of hanging the run."""
    child = tmp_path / "test_child_bypass.py"
    child.write_text(_CHILD, encoding="utf-8")
    (tmp_path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    out = tmp_path / "took.json"
    env = {k: v for k, v in os.environ.items()
           if k not in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS") and not k.startswith(("PYTEST_XDIST", "PYTEST_CURRENT"))}
    env.update(QT_QPA_PLATFORM="offscreen", SEAM_WATCHDOG_CHILD_OUT=str(out), PYTHONUNBUFFERED="1",
               PYTHONPATH=os.pathsep.join([str(KIT), env.get("PYTHONPATH", "")]).rstrip(os.pathsep))
    cmd = [sys.executable, "-m", "pytest", str(child), "-v", "-p", "no:cacheprovider", "-p", "tests.conftest",
           "-c", str(tmp_path / "pytest.ini"), "--rootdir", str(tmp_path)]
    t0 = time.monotonic()
    try:
        done = subprocess.run(cmd, cwd=tmp_path, env=env, capture_output=True, timeout=CHILD_TIMEOUT_S)
    except subprocess.TimeoutExpired as e:
        said = (e.stdout or b"").decode("utf-8", "replace")[-2000:]
        pytest.fail(f"the child HUNG past {CHILD_TIMEOUT_S}s: the watchdog let a real exec wait forever (the last "
                    f"test named below is the one that hung)\n{said}")
    said = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
    assert done.returncode == 1, f"the child should FAIL (rc 1), it said rc={done.returncode}:\n{said}"
    summary = [ln for ln in said.splitlines() if re.search(r"\d+ (failed|passed)", ln)]
    assert summary and re.search(r"\b6 failed, 2 passed, 1 error\b", summary[-1]), \
        f"each bypass must FAIL its test in the call phase, the teardown prompt ERROR at teardown, the quiet " \
        f"test pass:\n{said}"
    for name in _CHILD_WANTS:
        kind, _, test = name.rpartition(":")
        assert f"{'ERROR' if kind else 'FAILED'} test_child_bypass.py::{test}" in said, said
    sections = _sections(said)
    for name, words in _CHILD_WANTS.items():
        assert name in sections, f"no failure section for {name}:\n{said}"
        for w in words:
            assert w in sections[name], f"{name} did not name {w!r}:\n{sections[name][-1500:]}"
    took = json.loads(out.read_text(encoding="utf-8"))
    assert set(took) == {"dialog", "menu", "static", "asks_on_close", "refuses", "unreadable", "teardown"}, took
    assert all(t < 5.0 for t in took.values()), f"an exec past its seam took {took}s to be closed"
    assert time.monotonic() - t0 < CHILD_TIMEOUT_S


# ================================================================== the watchdog's restraint, in process
def _watchdog_module(dog):
    return sys.modules[type(dog).__module__]          # tests/conftest.py, as pytest imported it


def test_the_watchdog_is_opt_in(request):
    """Requested by name only: a test that does not ask for it never has it (it is not autouse anywhere)."""
    assert WATCHDOG not in request.fixturenames


def test_a_real_exec_answered_inside_the_grace_is_left_to_answer(app, seam_watchdog):
    """A test that execs a REAL dialog and answers it from the event loop is not a bypass. The answer is held
    back until the watchdog has LOOKED at the dialog in its exec loop (so the grace is what spares it, not luck
    of timing), then lands: the dialog is accepted, and nothing is closed or reported. (A deadline answers it
    anyway, so a watchdog that never looks fails this test instead of hanging it.)"""
    cf = _watchdog_module(seam_watchdog)
    assert cf.SEAM_WATCHDOG_TICKS >= 2 and cf.SEAM_WATCHDOG_GRACE_MS > cf.SEAM_WATCHDOG_TICK_MS, \
        "premise: the grace spans more than one look"
    d = QDialog()
    d.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    answered, deadline = [], time.monotonic() + 3.0

    def answer():
        if answered or not d.isVisible():
            return
        if seam_watchdog.looks(d) >= 1 or time.monotonic() > deadline:
            answered.append(seam_watchdog.looks(d))
            d.accept()
    poll = QTimer()
    poll.setInterval(5)
    poll.timeout.connect(answer)
    poll.start()
    try:
        result = d.exec()
    finally:
        poll.stop()
    assert result == QDialog.DialogCode.Accepted, "the watchdog closed a dialog the test was answering"
    assert answered and answered[0] >= 1, "the watchdog never looked at a dialog an exec loop held"
    assert seam_watchdog.seen == []


def test_the_close_runs_from_the_event_loop_not_inside_the_look(app, seam_watchdog):
    """The look must run none of the widget's own code: a close path that opens a prompt of its own runs that
    prompt's exec loop inside whichever slot started it, and Qt never re-enters a timer whose slot is still
    running -- a close made inside the look blinds the watchdog to the one prompt that then waits forever (the
    child proves the hang-free outcome; this proves the mechanism, fast). A dialog left to the watchdog records
    who called its reject(): the watchdog's deferred close, with no look on the stack. The watchdog's verdict on
    it is read here and then cleared, so this calibration passes."""
    called_from = []

    class _Probe(QDialog):
        def reject(self):
            called_from.append([f.f_code.co_name for f in _frames()])
            super().reject()

    def _frames():
        f = sys._getframe(1)
        while f is not None:
            yield f
            f = f.f_back
    d = _Probe()
    d.setWindowTitle("In-process probe")
    d.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    t0 = time.monotonic()
    result = d.exec()
    assert time.monotonic() - t0 < 5.0 and result == QDialog.DialogCode.Rejected
    assert seam_watchdog.seen == ["_Probe titled 'In-process probe'"], seam_watchdog.seen
    assert len(called_from) == 1 and "_close" in called_from[0], called_from
    assert "tick" not in called_from[0], \
        f"the watchdog closed the dialog INSIDE its look (the stack: {called_from[0][:8]})"
    seam_watchdog.seen.clear()                     # the expected verdict, read: this calibration passes


def test_a_modal_the_test_shows_and_pumps_itself_is_left_alone(app, seam_watchdog):
    """No exec loop, nothing that can hang: a modal a test put up on purpose (``show()`` and its own pumping)
    stays up past the grace, untouched."""
    cf = _watchdog_module(seam_watchdog)
    d = QDialog()
    d.setModal(True)
    d.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    d.show()
    assert QApplication.activeModalWidget() is d, "premise: a modal dialog is up"
    end = time.monotonic() + (max(cf.SEAM_WATCHDOG_TICKS * cf.SEAM_WATCHDOG_TICK_MS, cf.SEAM_WATCHDOG_GRACE_MS)
                              + 3 * cf.SEAM_WATCHDOG_TICK_MS) / 1000
    while time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.01)
    assert d.isVisible() and seam_watchdog.seen == [], "the watchdog closed a modal no exec loop was holding"
    d.close()
