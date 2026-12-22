"""Make the byte-level suite degrade to clean SKIPS when the FF9-derived assets aren't extracted.

ff9mapkit ships NO Square Enix game data (see ff9mapkit/provision.py + docs/PROVENANCE.md): the blank
field, the exit-region template, and several test fixtures are regenerated from the user's own FF9
install by ``ff9mapkit extract-templates``. Until that's run, the tests that read that data can't run.
This top-level conftest (covering BOTH the ``tests/`` and ``blender/tests/`` suites) makes a fresh public
clone get a clean, exit-0 run -- the game-data tests are skipped, not errored -- while the pure-logic
suite (camera math, the editor model/serializer, lint, the campaign/journey graph, the codecs) still
runs and verifies the package offline.

Two complementary mechanisms:

  1. ``pytest_ignore_collect`` -- a handful of modules read game data at MODULE TOP LEVEL (a constant like
     ``CLEAN = data.blank_field_bytes("us")``). Those raise at IMPORT, before any test runs, so a runtime
     skip can't save them -- we don't collect them at all. They're detected from the source (an unguarded
     column-0 data read), NOT a hand-maintained list: the previous hardcoded list silently went stale as
     the suite grew (~13 listed vs ~30+ reading game data) and made the documented ``pytest`` abort at
     collection on a fresh clone.

  2. ``pytest_runtest_setup`` / ``pytest_runtest_call`` (wrappers) -- every OTHER game-data read happens
     inside a fixture or a test body. We let those modules collect (so their pure-logic tests still run)
     and convert a data-absence ``FileNotFoundError`` into a clean skip. A module that mixes logic +
     build/fixture tests thus runs its logic tests and skips only the ones that actually need the install,
     keeping offline coverage maximal rather than dropping whole modules. (Both phases are wrapped because
     some tests do the build in a fixture -> a setup-phase error, not a call-phase one.)

Run ``ff9mapkit extract-templates`` (needs your FF9 install) to enable the full byte-level suite.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

import _run_temp                      # beside this file, whose folder pytest puts on sys.path to import it
from ff9mapkit import provision

_SKIP_REASON = ("FF9 base templates/fixtures not extracted -- run `ff9mapkit extract-templates` "
                "(needs your FF9 install; see docs/PROVENANCE.md).")

# A column-0 assignment that does game-data I/O at import time -> the module can't be imported without the
# extracted assets, so it must be skipped at collection (a runtime skip can't save an import-time error).
# The ``exists()`` / comment checks below exclude lines that already cope with the data being absent.
_MODULE_LEVEL_IO = re.compile(
    r'^[A-Za-z_]\w*\s*=.*(?:blank_field_bytes\(|region_template\(|\.read_bytes\(\))', re.M)


def _imports_game_data(path: Path) -> bool:
    try:
        src = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return False
    for m in _MODULE_LEVEL_IO.finditer(src):
        line = m.group(0)
        if "exists()" not in line and not line.lstrip().startswith("#"):
            return True
    return False


def _is_missing_game_data(exc: BaseException) -> bool:
    """True if a FileNotFoundError signals absent base templates / fixtures / extract cache."""
    msg = str(exc)
    # The base-template accessors raise FileNotFoundError(provision.MISSING_MSG) with NO .filename;
    # that message names the fix, so it's the most reliable marker.
    if "extract-templates" in msg:
        return True
    fn = str(getattr(exc, "filename", "") or "")
    s = (fn if fn else msg).replace("\\", "/").lower()
    if "blank_field" in s or "region_template" in s:
        return True
    if "/fixtures/" in s and s.rsplit(".", 1)[-1] in ("bytes", "bgx", "bgs"):
        return True
    for base in (provision.data_dir(), provision.cache_dir()):
        b = str(base).replace("\\", "/").lower()
        if b and b in s:
            return True
    return False


def _skip_if_missing_data(exc: FileNotFoundError) -> None:
    if not provision.templates_present() and _is_missing_game_data(exc):
        pytest.skip(_SKIP_REASON)


def pytest_ignore_collect(collection_path, config):
    """Skip collecting a module that reads game data at import time when the templates aren't present."""
    if provision.templates_present():
        return None
    p = Path(str(collection_path))
    if p.suffix == ".py" and p.name.startswith("test_") and _imports_game_data(p):
        return True
    return None


@pytest.hookimpl(wrapper=True)
def pytest_runtest_setup(item):
    """A fixture that reads absent game data -> skip the test (setup-phase), not error it."""
    try:
        return (yield)
    except FileNotFoundError as exc:
        _skip_if_missing_data(exc)
        raise


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    """A test body that reads absent game data -> skip the test (call-phase), not fail it."""
    try:
        return (yield)
    except FileNotFoundError as exc:
        _skip_if_missing_data(exc)
        raise


def _pin_user_config(store: Path, mp) -> None:
    # ``logs`` too: the Workspace's session crash log (workspace/crashlog.log_dir) is per-user state like
    # prefs.json, and a test that started one must not leave a file in the developer's real folder.
    real = provision._user_dir
    logs = store.with_name(store.name + "-logs")   # a sibling per store: unique per test AND per module
    mp.setattr(provision, "_user_dir",
               lambda sub: store if sub == "config" else logs if sub == "logs" else real(sub))


@pytest.fixture(autouse=True, scope="module")
def _isolate_user_config_module(tmp_path_factory):
    """The SAME pin, one scope out -- because the function-scoped one below cannot reach a MODULE fixture.
    pytest builds higher-scoped fixtures first and tears them down last, so a module-scoped ``Workspace``
    was constructed BEFORE the per-test pin existed: its ``_restore_layout`` read the developer's REAL
    prefs.json. That turned the nightly gate red on 2026-11-02 with no repo change at all -- the owner had
    collapsed both side panes in a real (maximized) session the evening before, the saved
    ``central_split: [0, 1918, 0]`` was faithfully restored into the a11y fixture's window, and every
    Inspector scroll area measured 0 px wide, so its focus ring "showed nothing". (``test_coop_tab``'s
    ``coop`` fixture had already met this and pinned its own store; ``test_workspace_a11y``'s ``win`` and
    ``themed`` and ``test_workspace_update``'s ``ws`` had not. Guarding the seam covers every one of them.)
    A FRESH dir per module, not one per session: a module fixture's teardown can still write a layout, and
    under xdist which module ran before yours on a worker is not a known state."""
    with pytest.MonkeyPatch.context() as mp:
        _pin_user_config(tmp_path_factory.mktemp("user-config"), mp)
        yield


@pytest.fixture(autouse=True)
def _isolate_user_config(tmp_path, monkeypatch):
    """Every per-user CONFIG file lands in a per-test tmp dir. ``prefs._path`` (prefs.json),
    ``update_check._state_path`` (update_check.json) and the Workspace's upgrade script all resolve through
    the ONE seam ``provision._user_dir("config")``; guarding the seam rather than one caller's name means a
    test that forgets to isolate its own store can neither read the developer's real theme/recent-projects
    file nor write a test path (or an update-check consent) into it -- and, sitting in THIS conftest, it
    covers ``blender/tests/`` as well as ``tests/``. ``logs`` (the Workspace session log) goes to a sibling tmp
    dir the same way. Every OTHER sub passes through untouched: ``data`` and
    ``cache`` are live on an installed-wheel run (``provision.data_dir`` / ``cache_dir``). A test that wants
    its own config store just monkeypatches ``prefs._path`` (or this seam) again on top."""
    _pin_user_config(tmp_path / "user-config", monkeypatch)


def pytest_configure(config):
    # THE RUN'S OWN TEMP FOLDER (_run_temp.py), before anything here makes one: whatever the tests and the processes
    # they start leave in the temp folder goes when the run ends, a failed file's folders excepted.
    _run_temp.install(config)
    # THE STOCK CACHE (world/extract.py) writes a pack of the install's world meshes under the checkout's
    # .ff9mapkit-cache/ the first time a stock read misses: off for the whole suite, and for every job a test
    # spawns (they inherit the environment), so no test writes the developer's cache. Its own tests
    # (test_world_stock_cache.py) turn it back on with a pinned tmp root.
    os.environ["FF9MAPKIT_NO_STOCK_CACHE"] = "1"
    # THE EDITOR'S ROOM loads a field's art ITSELF, off the GUI thread (workspace/placedoc.py autoload):
    # for a forked field that reads the INSTALL. Off for the whole suite, so no test that merely selects a
    # field reads (or extracts into the cache from) the developer's game; its own fences turn it back on
    # with the loader faked (test_workspace_editor_room.py).
    os.environ["FF9MAPKIT_NO_ROOM_AUTOLOAD"] = "1"
    # THE SUMMON FOLDER (summons/export.py DEFAULT_OUT_DIR) is where every summon export, dry-run mirror and
    # staging root lands, resolved ONCE at import: per-user on a player's machine, the developer's SCRATCH
    # tree on theirs. Pinned to a per-process tmp dir for the whole suite (and every job it spawns), set
    # before any test module imports the summon package, so no test writes either real folder. Overrides a
    # value the shell already set: that one is somebody's real folder.
    import tempfile
    _summon_dir = tempfile.mkdtemp(prefix="ff9mapkit-summons-")
    config._ff9_summon_dir = _summon_dir
    os.environ["FF9MAPKIT_SUMMON_DIR"] = _summon_dir
    import sys
    if "ff9mapkit.summons.export" in sys.modules:       # imported before the pin: it resolved the real folder
        raise pytest.UsageError("ff9mapkit.summons.export was imported before the conftest pinned "
                                "FF9MAPKIT_SUMMON_DIR -- its DEFAULT_OUT_DIR names a real folder")
    if not provision.templates_present():
        config.issue_config_time_warning(
            UserWarning("ff9mapkit: base templates not extracted -- byte-level tests are skipped. "
                        "Run `ff9mapkit extract-templates` (needs your FF9 install) to enable them."),
            stacklevel=2,
        )


def pytest_unconfigure(config):
    d = getattr(config, "_ff9_summon_dir", None)
    if d:
        import shutil
        shutil.rmtree(d, ignore_errors=True)
