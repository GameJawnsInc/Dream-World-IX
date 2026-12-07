"""Install-to-game fences, batch 6 (GUI audit row G1): the pre-install snapshot and its revert.

(a) the whole-folder snapshot is the JOB's first step -- a refused start copies nothing, the copy is off the
    UI thread, and it is complete before the build writes a byte; a backup that fails stops the install.
(c) revert scripts are per snapshot, a failed snapshot arms nothing, and Revert / the ledger resolve the
    newest successful one.
(d) the revert copies to a staging folder and swaps under the mod-folder lock -- a failure mid-copy leaves
    the live folder, a missing snapshot changes nothing, and a concurrent lock holder is waited for.
(b) pruning is an owner decision (declined); the job REPORTS the kept snapshots instead -- fenced too.

Nothing here touches the developer's machine: the game dir, the mod folder, ``backups/`` and the revert
cache are all under ``tmp_path``, pinned through the seams (``jobs.detect_game_mod``, ``doc._revert_dirs``,
``jobs.scroll_out_dir``, ``config.find_game_path``); the build the job runs is stubbed or fails on a
missing file before it writes anything.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")

from ff9mapkit import fsutil                                              # noqa: E402
from ff9mapkit.editor import installjob, jobs                             # noqa: E402

_KIT = Path(__file__).resolve().parents[1]           # the ff9mapkit project dir (the `-m ff9mapkit` cwd)


# ------------------------------------------------------------------------------------------------ helpers
def _game(tmp_path):
    """A fake game root holding a populated mod folder; returns (game, mod)."""
    game = tmp_path / "game"
    mod = game / "FF9CustomMap"
    (mod / "StreamingAssets" / "a").mkdir(parents=True)
    (mod / "DictionaryPatch.txt").write_text("FieldScene 4100 11 0 X extra\n", encoding="utf-8")
    for i in range(6):
        (mod / "StreamingAssets" / "a" / f"f{i}.bytes").write_bytes(bytes([i]) * 64)
    return game, mod


def _tree(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def _looks_like_a_mod(d: Path) -> bool:
    """Memoria.Launcher Mod.LooksLikeAModFolder -- a folder it would ACTIVATE on its next run."""
    return any((d / f).is_file() for f in ("ModDescription.xml", "Memoria.ini", "DictionaryPatch.txt")) \
        or any((d / s).is_dir() for s in ("FF9_Data", "StreamingAssets"))


def _disk_fills_after(monkeypatch, n_files):
    """Every ``shutil.copytree`` (the snapshot's and the generated revert's -- runpy shares the module) copies
    ``n_files`` files and then hits a full disk. copytree's ``copy_function`` default is bound at definition,
    so the failure is injected through the call, not by patching ``shutil.copy2``."""
    real = shutil.copytree
    n = {"files": 0}

    def cp(src, dst, *a, **k):
        n["files"] += 1
        if n["files"] > n_files:
            raise OSError(28, "No space left on device")
        return shutil.copy2(src, dst, *a, **k)

    def dying(src, dst, *a, **k):
        if not a and "copy_function" not in k:        # the top-level call; copytree's recursion passes it on
            k["copy_function"] = cp
        return real(src, dst, *a, **k)

    monkeypatch.setattr(shutil, "copytree", dying)


@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _doc(app, tmp_path, monkeypatch, *, run):
    """A real BuildDoc aimed at a fake install under tmp_path, Install to game selected."""
    from ff9mapkit import config
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace import builddoc
    game, mod = _game(tmp_path)
    monkeypatch.setattr(builddoc.jobs, "detect_game_mod", lambda repo_root=None: mod)
    monkeypatch.setattr(builddoc.jobs, "scroll_out_dir", lambda repo_root: tmp_path / "reverts")
    monkeypatch.setattr(config, "find_game_path", lambda *a, **k: game)
    doc = builddoc.BuildDoc(pick_palette("dark"), _KIT.parent, run=run, problems=lambda *a, **k: None)
    doc._confirm = lambda *a, **k: True
    doc._revert_dirs = lambda: (tmp_path / "backups", tmp_path / "reverts")   # never the MAIN repo's backups/
    field = tmp_path / "F.field.toml"
    field.write_text('[field]\nid = 4100\nname = "X"\narea = 11\n', encoding="utf-8")
    doc.path.setText(str(field))
    doc.rb_game.setChecked(True)
    return doc, field, mod


# ======================================================================================= (a) job-first
def test_a_refused_install_start_copies_nothing(app, tmp_path, monkeypatch, qt_drain):
    """G1(a): the shell REFUSES a start while a job runs (F9 mid-install). The click used to copy the whole
    live folder first -- a torn picture of a folder the running install was writing -- and arm it as the
    revert. Now the click copies nothing; the snapshot is the started job's own first step."""
    doc, field, _mod = _doc(app, tmp_path, monkeypatch, run=lambda argv, **kw: False)
    doc._go_field(str(field))
    assert not (tmp_path / "backups").exists(), "a refused start still copied the live mod folder"
    assert not (tmp_path / "reverts").exists(), "and armed a revert for an install that never ran"
    qt_drain()


def test_the_install_job_carries_the_snapshot_as_its_first_step(app, tmp_path, monkeypatch, qt_drain):
    """G1(a), the call site: Install to game streams ONE job -- installjob (snapshot, then build) with the
    pinned backup + revert dirs -- and the click itself does no copy (it is off the UI thread)."""
    calls = []
    doc, field, mod = _doc(app, tmp_path, monkeypatch, run=lambda argv, **kw: calls.append((argv, kw)) or True)
    monkeypatch.setattr(jobs, "install_snapshot", lambda *a: pytest.fail("the UI thread took the snapshot"))
    doc._go_field(str(field))
    argv, kw = calls[-1]
    s = [str(a) for a in argv]
    assert s[1:3] == ["-m", "ff9mapkit.editor.installjob"], s
    assert s[s.index("--mod") + 1] == str(mod)
    assert s[s.index("--backups") + 1] == str(tmp_path / "backups")
    assert s[s.index("--reverts") + 1] == str(tmp_path / "reverts")
    build = s[s.index("--") + 1:]
    assert build[:2] == ["build", str(field)] and "--preserve-existing" in build
    assert build[build.index("--out") + 1] == str(mod)
    assert kw["subject"] == "Install to game"
    assert not (tmp_path / "backups").exists(), "the click copied the folder on the UI thread"
    qt_drain()


def test_the_snapshot_is_complete_before_the_build_writes(tmp_path, monkeypatch):
    """G1(a), the backup law: by the time the build runs, the snapshot holds every byte of the pre-install
    folder and its revert is armed."""
    _game_root, mod = _game(tmp_path)
    before = _tree(mod)
    seen = {}

    def fake_build(argv):
        snaps = [d for d in (tmp_path / "backups").glob("*/FF9CustomMap") if d.is_dir()]
        seen["snap"] = _tree(snaps[0]) if len(snaps) == 1 else None
        seen["revert"] = jobs.latest_install_revert(tmp_path / "reverts")
        seen["argv"] = argv
        (mod / "DictionaryPatch.txt").write_text("BUILT\n", encoding="utf-8")   # the build's first write
        return 0

    import ff9mapkit.cli
    monkeypatch.setattr(ff9mapkit.cli, "main", fake_build)
    code = installjob.main(["--mod", str(mod), "--backups", str(tmp_path / "backups"),
                            "--reverts", str(tmp_path / "reverts"), "--", "build", "F.toml", "--out", str(mod)])
    assert code == 0
    assert seen["snap"] == before, "the build ran before the snapshot was complete"
    assert seen["revert"] is not None, "the build ran before the revert was armed"
    assert seen["argv"] == ["build", "F.toml", "--out", str(mod)]


def test_a_failed_backup_installs_nothing_and_arms_nothing(tmp_path, monkeypatch, capsys):
    """G1(a)+(c): a copy that dies part-way (a full disk) stops the job BEFORE the build -- nothing is
    installed -- leaves no torn copy, and arms no new revert, so the previous install's revert (which still
    describes the folder) stays the newest. The old flow built anyway, under an older install's revert."""
    _game_root, mod = _game(tmp_path)
    backups, reverts = tmp_path / "backups", tmp_path / "reverts"
    prev = jobs.snapshot_mod_folder(mod, backups, reverts)
    assert prev is not None
    _disk_fills_after(monkeypatch, 3)
    monkeypatch.setattr(jobs, "_stamp", lambda: "29990101-000000")          # a fresh tag, not prev's
    import ff9mapkit.cli
    monkeypatch.setattr(ff9mapkit.cli, "main", lambda argv: pytest.fail("the build ran without a backup"))
    code = installjob.main(["--mod", str(mod), "--backups", str(backups), "--reverts", str(reverts),
                            "--", "build", "F.toml", "--out", str(mod)])
    out = capsys.readouterr().out
    assert code != 0
    assert "error:" in out and "nothing was installed" in out, out   # the failure anchor + the consequence
    torn = backups / "29990101-000000"
    assert not torn.exists() or not any(torn.iterdir()), "the torn copy was left behind"
    assert jobs.latest_install_revert(reverts) == prev, "a failed backup armed (or replaced) a revert"


def test_the_install_job_runs_as_a_module_from_the_kit(tmp_path):
    """The argv the Build tab streams is runnable: `-m ff9mapkit.editor.installjob` from the kit cwd takes
    the snapshot and hands over to the build (here a missing field, so the build refuses before writing)."""
    _game_root, mod = _game(tmp_path)
    before = _tree(mod)
    argv = jobs.install_argv(tmp_path / "missing.field.toml", mod, tmp_path / "backups", tmp_path / "reverts")
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    r = subprocess.run(argv, cwd=str(_KIT), capture_output=True, text=True, encoding="utf-8", env=env,
                       timeout=300)
    assert "Backed up to" in r.stdout, r.stdout + r.stderr
    assert jobs.latest_install_revert(tmp_path / "reverts") is not None
    assert _tree(mod) == before


# ============================================================================== (c) per-snapshot reverts
def test_revert_scripts_are_per_snapshot_even_inside_one_second(tmp_path, monkeypatch):
    """G1(c): two installs inside one second used to share ONE revert_install.py (the second overwrote the
    first); now each snapshot owns its own script and folder, and the newest is the one Revert runs."""
    _game_root, mod = _game(tmp_path)
    monkeypatch.setattr(jobs, "_stamp", lambda: "20261207-120000")
    backups, reverts = tmp_path / "backups", tmp_path / "reverts"
    s1 = jobs.snapshot_mod_folder(mod, backups, reverts)
    (mod / "DictionaryPatch.txt").write_text("SECOND\n", encoding="utf-8")
    s2 = jobs.snapshot_mod_folder(mod, backups, reverts)
    assert s1 and s2 and s1 != s2 and s1.is_file() and s2.is_file()
    assert s1.name.startswith(jobs.INSTALL_REVERT_PREFIX) and s2.name.startswith(jobs.INSTALL_REVERT_PREFIX)
    os.utime(s1, (time.time() - 60, time.time() - 60))
    assert jobs.latest_install_revert(reverts) == s2
    snaps = sorted(p.parent.name for p in backups.glob("*/FF9CustomMap"))
    assert snaps == ["20261207-120000", "20261207-120000-2"], snaps


def test_build_tab_revert_and_ledger_resolve_the_newest_install_revert(app, tmp_path, monkeypatch, qt_drain):
    """G1(c), the call sites: the Build tab's Revert (and the spine Undo through it) and the Deployed-here
    ledger both run the NEWEST per-snapshot script -- not a fixed name an older install left behind."""
    doc, _field, _mod = _doc(app, tmp_path, monkeypatch, run=lambda argv, **kw: True)
    reverts = tmp_path / "reverts"
    reverts.mkdir()
    old = reverts / f"{jobs.INSTALL_REVERT_PREFIX}20261207-110000.py"
    new = reverts / f"{jobs.INSTALL_REVERT_PREFIX}20261207-120000.py"
    for p, age in ((old, 120), (new, 10)):
        p.write_text("print('x')\n", encoding="utf-8")
        os.utime(p, (time.time() - age, time.time() - age))
    argv, what, _needs = doc._revert_plan()
    assert what == "install" and argv and Path(argv[-1]) == new
    assert doc.revert_available()
    rows = [r for r in jobs.scan_deployed_reverts(None, reverts) if r["kind"] == "install"]
    assert len(rows) == 1 and Path(rows[0]["script"]) == new
    qt_drain()


# ================================================================================== (d) copy-then-swap
def _installed(tmp_path):
    """Snapshot a populated folder, then 'install' over it; returns (mod, before, after, revert)."""
    _game_root, mod = _game(tmp_path)
    before = _tree(mod)
    rv = jobs.snapshot_mod_folder(mod, tmp_path / "backups", tmp_path / "reverts")
    assert rv is not None
    (mod / "DictionaryPatch.txt").write_text("INSTALLED\n", encoding="utf-8")
    (mod / "StreamingAssets" / "a" / "f0.bytes").unlink()
    (mod / "StreamingAssets" / "new.bytes").write_bytes(b"new")
    return mod, before, _tree(mod), rv


def _run_in_process(script: Path):
    import runpy
    code = 0
    try:
        runpy.run_path(str(script), run_name="__main__")
    except SystemExit as e:
        code = e.code
    return code


def test_the_revert_restores_the_snapshot_exactly(tmp_path):
    mod, before, _after, rv = _installed(tmp_path)
    r = subprocess.run([sys.executable, str(rv)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    assert _tree(mod) == before
    assert not (mod.parent / (mod.name + ".ff9revert")).exists(), "the staging folder was left behind"


def test_a_revert_that_fails_mid_copy_leaves_the_live_folder(tmp_path, monkeypatch):
    """G1(d): the old revert rmtree'd the live folder and THEN copied -- a failure mid-copy left no mod
    folder. Now a failed copy leaves the live folder exactly as it was, and no stray mod-shaped folder in
    the game dir (the launcher would activate one on its next run)."""
    mod, _before, after, rv = _installed(tmp_path)
    _disk_fills_after(monkeypatch, 2)
    monkeypatch.setattr(sys, "path", list(sys.path))      # the script prepends its kit; keep ours as it was
    code = _run_in_process(rv)
    assert code not in (0, None), "a failed revert reported success"
    assert mod.is_dir() and _tree(mod) == after, "the failed revert damaged the live folder"
    strays = [d for d in mod.parent.iterdir() if d.is_dir() and d != mod and _looks_like_a_mod(d)]
    assert not strays, f"a mod-shaped folder was left in the game dir: {strays}"


def test_a_revert_whose_snapshot_is_gone_changes_nothing(tmp_path):
    """G1(d): with its snapshot deleted, the old revert fell through to rmtree(LIVE) -- the whole mod folder
    gone. Now it refuses and leaves the live folder alone."""
    mod, _before, after, rv = _installed(tmp_path)
    for d in (tmp_path / "backups").glob("*/FF9CustomMap"):
        shutil.rmtree(d)
    r = subprocess.run([sys.executable, str(rv)], capture_output=True, text=True, timeout=120)
    assert r.returncode != 0
    assert "error:" in (r.stdout + r.stderr)
    assert _tree(mod) == after


def test_the_revert_waits_for_the_mod_folder_lock(tmp_path):
    """G1(d): the revert takes the kit's mod-folder lock (the one every deploy holds), so it cannot swap a
    folder a concurrent deploy is writing. While this test holds the lock the revert must not touch the
    folder; once released, it completes."""
    mod, before, after, rv = _installed(tmp_path)
    with fsutil.locked_mod_folder(mod):
        p = subprocess.Popen([sys.executable, str(rv)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True)
        try:
            deadline = time.time() + 4.0
            while time.time() < deadline and p.poll() is None:
                time.sleep(0.1)
            assert p.poll() is None, "the revert ran without waiting for the mod-folder lock"
            assert _tree(mod) == after, "the revert touched the folder while another process held the lock"
        except BaseException:
            p.kill()
            raise
    out, _ = p.communicate(timeout=120)
    assert p.returncode == 0, out
    assert _tree(mod) == before


_LEGACY = '\n'.join([
    '"""Revert an Install-to-game: restore the mod-folder snapshot taken before the install."""',
    "import os, shutil",
    "LIVE = {live!r}",
    "SNAP = {snap!r}",
    "if SNAP and os.path.isdir(SNAP):",
    "    if os.path.isdir(LIVE): shutil.rmtree(LIVE)",
    "    shutil.copytree(SNAP, LIVE); print('restored', LIVE)",
    "elif os.path.isdir(LIVE):",
    "    shutil.rmtree(LIVE); print('removed', LIVE)",
    "else:",
    "    print('nothing to revert:', LIVE)",
    ""])


def test_a_legacy_revert_is_upgraded_before_it_is_run(tmp_path):
    """G1(d) for scripts already on disk: a pre-stamp revert_install.py (rmtree-then-copy, no lock) is
    re-emitted in the copy-then-swap form when Revert resolves it -- same folders, same mtime (so the
    newest-pick order cannot move) -- and it still restores the snapshot."""
    _game_root, mod = _game(tmp_path)
    before = _tree(mod)
    snap = tmp_path / "backups" / "20260101-000000" / mod.name
    shutil.copytree(mod, snap)
    reverts = tmp_path / "reverts"
    reverts.mkdir()
    legacy = reverts / "revert_install.py"
    legacy.write_text(_LEGACY.format(live=str(mod), snap=str(snap)), encoding="utf-8")
    stamp = time.time() - 300
    os.utime(legacy, (stamp, stamp))
    assert jobs.latest_install_revert(reverts) == legacy
    text = legacy.read_text(encoding="utf-8")
    assert "locked_mod_folder" in text and "shutil.rmtree(LIVE)" not in text
    assert abs(legacy.stat().st_mtime - stamp) < 2
    (mod / "DictionaryPatch.txt").write_text("INSTALLED\n", encoding="utf-8")
    r = subprocess.run([sys.executable, str(legacy)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    assert _tree(mod) == before


# ==================================================================== (b) declined: report, never prune
def test_the_job_reports_kept_snapshots_and_never_prunes_them(tmp_path, monkeypatch, capsys):
    """G1(b) is an owner decision (deleting backups), so nothing is pruned -- each install's snapshot is
    kept -- and the job says how many are kept, how big, and where."""
    _game_root, mod = _game(tmp_path)
    backups, reverts = tmp_path / "backups", tmp_path / "reverts"
    import ff9mapkit.cli
    monkeypatch.setattr(ff9mapkit.cli, "main", lambda argv: 0)
    for i in range(3):
        monkeypatch.setattr(jobs, "_stamp", lambda i=i: f"2026120{i + 1}-120000")
        assert installjob.main(["--mod", str(mod), "--backups", str(backups), "--reverts", str(reverts),
                                "--", "build", "F.toml"]) == 0
    count, total = jobs.install_snapshot_usage(backups, mod.name)
    size = sum(len(b) for b in _tree(mod).values())
    assert (count, total) == (3, 3 * size), "an install pruned (or miscounted) an earlier snapshot"
    out = capsys.readouterr().out
    assert f"Pre-install backups kept for {mod.name}: 3" in out and str(backups) in out
    assert "never deleted automatically" in out
