"""The run's own temp folder (``ff9mapkit/_run_temp.py``, installed by the conftest beside it): what a run leaves in the
temp folder is what its failures made, and nothing else.

Each fence runs a small suite of its own in a child pytest whose temp folder is a tmp dir, so what is left there is the
answer and the developer's own Temp is never read."""
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

import _run_temp as RT

KIT = Path(RT.__file__).resolve().parent

_CONFTEST = "import _run_temp\n\ndef pytest_configure(config):\n    _run_temp.install(config)\n"

# Every way the suite makes a folder: in a test, in a module fixture, in a child process, by a fixed name; and a
# read-only file, which Windows will not delete as it is.
_PASSES = '''
import os, pathlib, stat, subprocess, sys, tempfile
import pytest

@pytest.fixture(scope="module")
def game():
    d = pathlib.Path(tempfile.mkdtemp(prefix="pass_fixture_"))
    (d / "x64").mkdir()
    (d / "x64" / "FF9.exe").write_bytes(b"MZ")
    return d

def test_makes_some(game, tmp_path):
    d = pathlib.Path(tempfile.mkdtemp(prefix="pass_test_"))
    (d / "locked.txt").write_text("x")
    os.chmod(d / "locked.txt", stat.S_IREAD)
    (pathlib.Path(tempfile.gettempdir()) / "pass_fixed.glb").write_bytes(b"x")
    (tmp_path / "pytest_keeps_this.txt").write_text("x")

def test_a_child_makes_one(game):
    subprocess.run([sys.executable, "-c", "import tempfile; tempfile.mkdtemp(prefix='pass_child_')"], check=True)

def test_the_fixture_is_still_there(game):
    assert (game / "x64" / "FF9.exe").exists()
'''
_FAILS = '''
import pathlib, subprocess, sys, tempfile
import pytest

@pytest.fixture(scope="module")
def game():
    d = pathlib.Path(tempfile.mkdtemp(prefix="fail_fixture_"))
    (d / "Memoria.log").write_text("the evidence")
    return d

def test_first_and_fine(game):
    pass

def test_fails(game):
    subprocess.run([sys.executable, "-c", "import tempfile; tempfile.mkdtemp(prefix='fail_child_')"], check=True)
    assert False
'''
_CRASHES = '''
import os, tempfile

def test_dies():
    tempfile.mkdtemp(prefix="crash_")
    os._exit(3)
'''


def _suite(tmp_path, args=(), **files):
    """Run a suite of ``files`` in a child pytest; -> (its return code, what it said, its temp folder)."""
    suite, temp = tmp_path / "suite", tmp_path / "temp"
    suite.mkdir()
    temp.mkdir(exist_ok=True)
    (suite / "conftest.py").write_text(_CONFTEST, encoding="utf-8")
    (suite / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    for name, src in files.items():
        (suite / f"test_{name}.py").write_text(src, encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}
    env.update(TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp), PYTHONPATH=str(KIT))
    p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *args], cwd=suite, env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    return p.returncode, p.stdout + p.stderr, temp


def _left(temp: Path) -> set:
    """What the run left, every folder's random tail cut: ``fail_child_``, ``ff9t-``, ``gw-`` for any worker's ...
    (pytest's own ``pytest-of-<user>`` apart)."""
    return {re.sub(r"^gw\d+-$", "gw-", re.sub(r"(?<=[_-]).{8}$", "", p.name)) if p.is_dir() else p.name
            for p in temp.rglob("*") if "pytest-of-" not in str(p.relative_to(temp))}


MODES = [pytest.param((), id="serial"), pytest.param(("-n", "2"), id="xdist")]


@pytest.fixture(autouse=True)
def _xdist_or_skip(request):
    if "xdist" in request.node.name:
        pytest.importorskip("xdist")


@pytest.mark.parametrize("args", MODES)
def test_a_run_that_passes_leaves_nothing(tmp_path, args):
    rc, said, temp = _suite(tmp_path, args, passes=_PASSES)
    assert rc == 0 and "3 passed" in said, said
    assert _left(temp) == set(), said
    assert "temp:" not in said
    assert list(temp.rglob("pytest_keeps_this.txt")), "tmp_path lives in pytest's own folder, which keeps its runs"


@pytest.mark.parametrize("args", MODES)
def test_a_failed_file_keeps_its_folders_and_only_its(tmp_path, args):
    rc, said, temp = _suite(tmp_path, args, passes=_PASSES, fails=_FAILS)
    assert rc == 1 and "1 failed, 4 passed" in said, said
    left = _left(temp) - {"gw-"}
    # the module fixture's folder was made during the file's FIRST test, which passed: the file is the unit
    assert left == {"ff9t-", "fail_fixture_", "fail_child_", "Memoria.log", RT.NOTE}, said
    notes = "".join(n.read_text(encoding="utf-8") for n in temp.rglob(RT.NOTE))
    assert re.search(r"fail_child_\S+  test_fails\.py", notes) and "test_passes.py" not in notes
    (run,) = temp.glob("ff9t-*")
    assert str(run) in said.replace("\n", ""), "the run's last lines say where they are"


def test_an_xdist_worker_that_dies_leaves_its_whole_folder(tmp_path):
    rc, said, temp = _suite(tmp_path, ("-n", "2"), crashes=_CRASHES, passes=_PASSES)
    assert rc == 1 and "crashed" in said, said
    (dead,) = [p for p in temp.glob("ff9t-*/*")]
    assert list(dead.glob("crash_*")), said


def test_old_run_folders_go_and_nothing_else_does(tmp_path):
    temp = tmp_path / "temp"
    old = time.time() - (RT.KEEP_DAYS + 1) * 86400
    for name, age in (("ff9t-aaaaaaaa", old), ("ff9t-bbbbbbbb", time.time() - 86400), ("ff9t-notes", old), ("tmpcccccccc", old)):
        (temp / name / "inside").mkdir(parents=True)
        os.utime(temp / name, (age, age))
    rc, said, temp = _suite(tmp_path, (), passes=_PASSES)
    assert rc == 0, said
    assert {p.name for p in temp.iterdir() if not p.name.startswith("pytest-of-")} == {"ff9t-bbbbbbbb", "ff9t-notes", "tmpcccccccc"}


def test_this_suite_runs_in_one(tmp_path):
    """The call site: the kit's own conftest installs it, for this process and for the ones it starts."""
    mine = Path(tempfile.gettempdir())
    assert any(RT._RUN_DIR.fullmatch(p) for p in mine.parts), mine
    child = subprocess.run([sys.executable, "-c", "import tempfile; print(tempfile.gettempdir())"],
                           capture_output=True, text=True, check=True).stdout.strip()
    assert os.path.samefile(child, mine)
    assert mine not in tmp_path.parents, "tmp_path is pytest's to keep"
