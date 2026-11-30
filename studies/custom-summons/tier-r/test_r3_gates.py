r"""The R3 gate runner READS the committed report; it writes it only when told to.

    py -m pytest test_r3_gates.py -q

`r3_gates.py` used to regenerate `EF227-CHOREOGRAPHY.md` on every run, and the report carries one
row per archived capture log on the machine that ran it.  `w1_gates` .. `w4_gates` all run it as
their no-regression step, so running any of five boards rewrote a committed file from machine-local
state.  These tests need no corpus and no install.
"""
from __future__ import annotations

import ast
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r3_gates as G                                             # noqa: E402

COMMITTED = "# a report\n\n| log | frames |\n|---|---|\n| one.log | f57 |\n"
FRESH = COMMITTED + "| two.log | f57 |\n"


def test_a_plain_run_leaves_the_committed_report_alone_and_says_it_differs(tmp_path):
    report = tmp_path / "REPORT.md"
    report.write_bytes(COMMITTED.encode("utf-8"))
    state, note = G.settle_report(FRESH, write=False, path=str(report))
    assert state == "differs" and "--write-report" in note
    assert "1 line(s)" in note, "say how far apart they are"
    assert report.read_bytes() == COMMITTED.encode("utf-8"), "a gate run wrote a committed file"


def test_a_plain_run_on_an_up_to_date_report_says_so_whatever_its_line_endings(tmp_path):
    """A checkout on Windows holds the file with CRLF; that is not a difference."""
    report = tmp_path / "REPORT.md"
    report.write_bytes(FRESH.replace("\n", "\r\n").encode("utf-8"))
    before = report.read_bytes()
    state, _note = G.settle_report(FRESH, write=False, path=str(report))
    assert state == "same" and report.read_bytes() == before


def test_the_flag_writes_it_and_a_missing_report_is_not_created_without_the_flag(tmp_path):
    report = tmp_path / "REPORT.md"
    state, note = G.settle_report(FRESH, write=False, path=str(report))
    assert state == "differs" and not report.exists() and "not been written" in note
    state, _note = G.settle_report(FRESH, write=True, path=str(report))
    assert state == "written"
    assert report.read_text(encoding="utf-8") == FRESH
    assert G.settle_report(FRESH, write=False, path=str(report))[0] == "same"


def test_the_runner_opens_a_file_for_writing_in_exactly_one_place():
    """The law at the call site: a write-mode `open` anywhere but `settle_report` is the old defect
    coming back, whatever a docstring says."""
    src = open(G.__file__, "r", encoding="utf-8").read()
    tree = ast.parse(src)
    owner = {}
    for fn in ast.walk(tree):
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for node in ast.walk(fn):
                owner.setdefault(id(node), fn.name)
    writers = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "open":
            mode = node.args[1] if len(node.args) > 1 else next(
                (k.value for k in node.keywords if k.arg == "mode"), None)
            text = mode.value if isinstance(mode, ast.Constant) else None
            if mode is not None and (text is None or set(str(text)) & set("wax+")):
                writers.append(owner.get(id(node), "<module>"))
    assert writers == ["settle_report"], writers
