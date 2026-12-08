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
  the module, or the one test that stubs), and so does the Behavior route-menu fence, which answers a REAL
  popup from a polling timer with a deadline.
* G2 -- the fences on that fix. (a) A child pytest, run in a SUBPROCESS with a timeout (so a broken watchdog
  cannot hang this run), deliberately execs a real QInputDialog, a real QMenu and a static QMessageBox under
  the fixture: each test FAILS within seconds, naming the widget, and a quiet test under the same fixture
  passes. Two in-process calibrations pin the watchdog's restraint: a real exec answered from the event loop
  inside the grace is left to answer, and a modal a test shows and pumps itself (no exec loop, nothing that
  can hang) is left alone. (b) A call-site census: an AST scan of ``tests/*.py`` fails on any test that assigns or stubs one of
  the seam names -- itself, through a helper or a fixture of its module -- without requesting the watchdog
  (directly, by ``usefixtures``, or through an autouse fixture or ``pytestmark`` of its module). The census is
  calibrated on sources with known answers, must find the known seam fences (a blind scan passes everything),
  and every real seam file with its watchdog request cut out must fail it.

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
WATCHDOG = "seam_watchdog"
#: the files that stubbed a seam when this census was written -- a scan that stops finding them is blind
KNOWN_SEAM_FENCES = {
    "test_workspace_dialogs_b7.py", "test_workspace_dialogs_b9.py", "test_workspace_shell_docs_b8.py",
    "test_workspace_floorplan.py", "test_workspace_place_import_b8.py", "test_workspace_shell_recent_b9.py",
    "test_workspace_trace_menus_b9.py",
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
_SETTERS = {"setattr", "object", "patch"}          # setattr(x, "_run_dialog", f), monkeypatch.setattr, patch.object


def _stubs(node):
    """``(line, seam)`` for every place under ``node`` that assigns or stubs one of :data:`SEAMS`."""
    out = []
    for n in ast.walk(node):
        if isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
            for t in (n.targets if isinstance(n, ast.Assign) else [n.target]):
                out += [(n.lineno, a.attr) for a in ast.walk(t) if isinstance(a, ast.Attribute) and a.attr in SEAMS]
        elif isinstance(n, ast.Call):
            f = n.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", None)
            if name in _SETTERS:
                for a in n.args:
                    if isinstance(a, ast.Constant) and isinstance(a.value, str) \
                            and a.value.rsplit(".", 1)[-1] in SEAMS:
                        out.append((n.lineno, a.value.rsplit(".", 1)[-1]))
        elif isinstance(n, ast.ClassDef):                   # a stand-in class overriding the seam
            for b in n.body:
                if isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef)) and b.name in SEAMS:
                    out.append((b.lineno, b.name))
                elif isinstance(b, ast.Assign):
                    out += [(b.lineno, t.id) for t in b.targets if isinstance(t, ast.Name) and t.id in SEAMS]
    return out


def _uses_watchdog(decorators):
    """True when a decorator list carries ``usefixtures("seam_watchdog")``."""
    for d in decorators:
        for n in ast.walk(d):
            if isinstance(n, ast.Call) and getattr(n.func, "attr", None) == "usefixtures" \
                    and any(isinstance(a, ast.Constant) and a.value == WATCHDOG for a in n.args):
                return True
    return False


def _fixture_kind(fn):
    """None for a plain function; else ``"autouse"`` or ``"fixture"``."""
    for d in fn.decorator_list:
        call = d if isinstance(d, ast.Call) else None
        target = call.func if call else d
        if getattr(target, "attr", getattr(target, "id", None)) == "fixture":
            auto = call is not None and any(k.arg == "autouse" and getattr(k.value, "value", False) is True
                                            for k in call.keywords)
            return "autouse" if auto else "fixture"
    return None


def _params(fn):
    a = fn.args
    return {x.arg for x in (*a.posonlyargs, *a.args, *a.kwonlyargs)}


def census(src, fname="<module>"):
    """The census of one test module's source: a list of plain sentences, one per test (or orphan stub) that
    stubs a seam without the watchdog. Empty == clean."""
    tree = ast.parse(src)
    funcs = {}                                          # module function or Test-class method -> its node
    owner = {}                                          # a method -> its Test class node
    classes = {}
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs[n.name] = n
        elif isinstance(n, ast.ClassDef):
            classes[n.name] = n
            if n.name.startswith("Test"):
                for b in n.body:
                    if isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef)) and b.name.startswith("test"):
                        key = f"{n.name}::{b.name}"
                        funcs[key], owner[key] = b, n
    named = {**{k: v for k, v in funcs.items() if "::" not in k}, **classes}   # what a Name can reach
    fixtures = {k: _fixture_kind(v) for k, v in funcs.items() if "::" not in k and _fixture_kind(v)}

    def deps(node):
        ds = {x.id for x in ast.walk(node) if isinstance(x, ast.Name) and x.id in named}
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            ds |= _params(node) & set(fixtures)
        return ds

    nodes = {**named, **{k: v for k, v in funcs.items() if "::" in k}}
    graph = {k: deps(v) - {k} for k, v in nodes.items()}
    # a Test class's stubs belong to its methods (each its own node), never to the class as a whole
    direct = {k: [] if k in classes and k.startswith("Test") else _stubs(v) for k, v in nodes.items()}

    def reach(k, seen=None):
        seen = set() if seen is None else seen
        if k in seen:
            return seen
        seen.add(k)
        for d in graph.get(k, ()):
            reach(d, seen)
        return seen

    covering = set()                                    # the fixtures that bring the watchdog up
    changed = True
    while changed:
        changed = False
        for k, node in funcs.items():
            if k in fixtures and k not in covering and (WATCHDOG in _params(node) or _params(node) & covering):
                covering.add(k)
                changed = True
    module_wide = any(fixtures[k] == "autouse" for k in covering)
    for n in tree.body:
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "pytestmark" for t in n.targets):
            module_wide = module_wide or _uses_watchdog([n.value])

    problems, reached = [], set()
    tests = [k for k in funcs if k.split("::")[-1].startswith("test") and k not in fixtures]
    for t in tests:
        node = funcs[t]
        r = reach(t)
        reached |= r
        found = sorted({s for k in r for s in direct.get(k, ())})
        if not found:
            continue
        cls = owner.get(t)
        covered = (module_wide or WATCHDOG in _params(node) or bool(_params(node) & covering)
                   or _uses_watchdog(node.decorator_list) or (cls is not None and _uses_watchdog(cls.decorator_list)))
        if not covered:
            seams = ", ".join(sorted({s for _, s in found}))
            lines = ", ".join(str(ln) for ln in sorted({ln for ln, _ in found}))
            problems.append(f"{fname}::{t} stubs {seams} (line {lines}) and does not request the {WATCHDOG} -- "
                            "a bypassed seam there would hang the run instead of failing it")
    orphans = sorted({s for k, ss in direct.items() if k not in reached for s in ss})
    orphans += sorted(s for n in tree.body if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef,
                                                                 ast.ClassDef)) for s in _stubs(n))
    if orphans and not module_wide:
        problems.append(f"{fname} stubs {', '.join(sorted({s for _, s in orphans}))} (line "
                        f"{', '.join(str(ln) for ln in sorted({ln for ln, _ in orphans}))}) where the census cannot "
                        f"follow it to a test, and has no module-wide {WATCHDOG} (an autouse fixture or pytestmark)")
    return problems


def _seam_sources():
    """``{file name: source}`` for every module under tests/ whose text names a seam at all (the AST decides)."""
    out = {}
    for p in sorted(TESTS.glob("*.py")):
        src = p.read_text(encoding="utf-8")
        if any(s in src for s in SEAMS):
            out[p.name] = src
    return out


def _stubbing(srcs):
    return {name for name, src in srcs.items() if _stubs(ast.parse(src))}


_CAL_HEAD = "import pytest\n\n"
_CALIBRATION = [
    # (case, source, the tests the census must name -- "<orphan>" for a module-level verdict)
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
        """, {"<orphan>"}),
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
]


@pytest.mark.parametrize("case, src, want", _CALIBRATION, ids=[c[0] for c in _CALIBRATION])
def test_the_census_is_calibrated_on_sources_with_known_answers(case, src, want):
    """Calibrate the instrument before it judges: each source's verdict is known."""
    said = census(_CAL_HEAD + textwrap.dedent(src), "cal.py")
    got = set()
    for s in said:
        head = s.split(" ", 1)[0]
        got.add(head.split("::", 1)[1] if "::" in head else "<orphan>")
    assert got == want, f"{case}: the census said {said}"


def test_every_test_that_stubs_a_seam_requests_the_watchdog():
    """THE CALL-SITE CENSUS: a test under tests/ that stubs ``_exec_dialog``, ``_exec_menu`` or ``_run_dialog``
    without the shared watchdog would HANG the run, with no output, the day its call site stops spending the
    seam. Request ``seam_watchdog`` (tests/conftest.py) in that test, or in an autouse fixture of its module."""
    srcs = _seam_sources()
    problems = [p for name, src in srcs.items() for p in census(src, name)]
    assert not problems, "\n".join(problems)


def test_the_census_sees_the_known_seam_fences():
    """A blind scan passes everything: it must find the fences that stub a seam today."""
    missing = KNOWN_SEAM_FENCES - _stubbing(_seam_sources())
    assert not missing, f"the census no longer sees a seam stub in {sorted(missing)} -- the scanner went blind " \
                        "(or the fence moved: update KNOWN_SEAM_FENCES)"


@pytest.mark.parametrize("name", sorted(KNOWN_SEAM_FENCES))
def test_each_seam_fence_fails_the_census_with_its_watchdog_cut_out(name):
    """Teeth, on the real files: cut every request for the watchdog out of a seam fence and the census names its
    tests. (So each file's request is the one the census reads -- not a passing scan of nothing.)"""
    src = (TESTS / name).read_text(encoding="utf-8")
    assert WATCHDOG in src, f"premise: {name} requests the {WATCHDOG}"
    assert census(src, name) == [], f"premise: {name} is clean as it stands"
    cut = census(src.replace(WATCHDOG, "_no_watchdog_"), name)
    assert cut and all(name in p for p in cut), f"{name} with its watchdog cut out still passed the census"


# ================================================================== G2a: a bypass FAILS, in seconds
_CHILD = '''
import json
import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication, QInputDialog, QMenu, QMessageBox

OUT = os.environ["SEAM_WATCHDOG_CHILD_OUT"]


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _took(what, t0):
    rec = json.loads(open(OUT, encoding="utf-8").read()) if os.path.exists(OUT) else {}
    rec[what] = time.monotonic() - t0
    open(OUT, "w", encoding="utf-8").write(json.dumps(rec))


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


def test_a_quiet_test_under_the_watchdog_passes(app, seam_watchdog):
    assert seam_watchdog.seen == []
'''

CHILD_TIMEOUT_S = 120                    # a broken watchdog hangs the CHILD, and this run kills it here


def test_a_real_dialog_and_menu_past_their_seams_fail_in_seconds_never_hang(tmp_path):
    """The child execs a REAL QInputDialog, a REAL QMenu and a static QMessageBox (built and exec'd in C++, the
    call a regression past an instance seam most often makes) under the watchdog, with nothing to answer them:
    each test FAILS (call phase), naming the widget's class and words, and each exec returned within seconds;
    the quiet test beside them passes. Run in a subprocess with a timeout, so a broken watchdog fails THIS test
    instead of hanging the run."""
    child = tmp_path / "test_child_bypass.py"
    child.write_text(_CHILD, encoding="utf-8")
    (tmp_path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    out = tmp_path / "took.json"
    env = {k: v for k, v in os.environ.items()
           if k not in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS") and not k.startswith(("PYTEST_XDIST", "PYTEST_CURRENT"))}
    env.update(QT_QPA_PLATFORM="offscreen", SEAM_WATCHDOG_CHILD_OUT=str(out),
               PYTHONPATH=os.pathsep.join([str(KIT), env.get("PYTHONPATH", "")]).rstrip(os.pathsep))
    cmd = [sys.executable, "-m", "pytest", str(child), "-q", "-p", "no:cacheprovider", "-p", "tests.conftest",
           "-c", str(tmp_path / "pytest.ini"), "--rootdir", str(tmp_path)]
    t0 = time.monotonic()
    try:
        done = subprocess.run(cmd, cwd=tmp_path, env=env, capture_output=True, timeout=CHILD_TIMEOUT_S)
    except subprocess.TimeoutExpired as e:
        said = (e.stdout or b"").decode("utf-8", "replace")[-2000:]
        pytest.fail(f"the child HUNG past {CHILD_TIMEOUT_S}s: the watchdog let a real exec wait forever\n{said}")
    said = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
    assert done.returncode == 1, f"the child should FAIL (rc 1), it said rc={done.returncode}:\n{said}"
    summary = [ln for ln in said.splitlines() if re.search(r"\d+ (failed|passed)", ln)]
    assert summary and "3 failed, 1 passed" in summary[-1] and "error" not in summary[-1], \
        f"each bypass must FAIL its test (call phase), the quiet one pass -- no teardown ERROR:\n{said}"
    for name in ("test_a_real_prompt_past_its_seam", "test_a_real_menu_past_its_seam",
                 "test_a_static_box_past_its_seam"):
        assert f"FAILED test_child_bypass.py::{name}" in said, said
    assert "QInputDialog titled 'Gateway target' saying 'Destination field id:'" in said, said
    assert "QMenu offering 'Delete door0', 'Set gateway target'" in said, said
    assert "QMessageBox titled 'Delete door0?' saying 'The door and its target go.'" in said, said
    took = json.loads(out.read_text(encoding="utf-8"))
    assert set(took) == {"dialog", "menu", "static"}, took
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
