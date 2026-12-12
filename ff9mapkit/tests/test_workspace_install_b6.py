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
import re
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
def _game(tmp_path, name="FF9CustomMap"):
    """A fake game root holding a populated mod folder; returns (game, mod)."""
    game = tmp_path / "game"
    mod = game / name
    (mod / "StreamingAssets" / "a").mkdir(parents=True)
    (mod / "DictionaryPatch.txt").write_text("FieldScene 4100 11 0 X extra\n", encoding="utf-8")
    for i in range(6):
        (mod / "StreamingAssets" / "a" / f"f{i}.bytes").write_bytes(bytes([i]) * 64)
    return game, mod


def _stub_revert(p: Path, live: Path, age: float = 0.0, snap=None) -> Path:
    """A revert script that names its folder the way a generated one does (``LIVE = '...'``) and does
    nothing else; ``age`` seconds old."""
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f"LIVE = {str(live)!r}\nSNAP = {snap!r}\nprint('x')\n", encoding="utf-8")
    os.utime(p, (time.time() - age, time.time() - age))
    return p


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


def _doc(app, tmp_path, monkeypatch, *, run, name="FF9CustomMap"):
    """A real BuildDoc aimed at a fake install under tmp_path, Install to game selected."""
    from ff9mapkit import config
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace import builddoc
    game, mod = _game(tmp_path, name)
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


def _ledger_install_item(doc):
    """The Deployed-here ledger's 'Install to game' row (asserts there is exactly one)."""
    from PySide6.QtCore import Qt
    items = [doc.dep_list.item(i) for i in range(doc.dep_list.count())]
    rows = [it for it in items if (it.data(Qt.ItemDataRole.UserRole) or {}).get("kind") == "install"]
    assert len(rows) == 1, [it.text() for it in items]
    return rows[0]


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
    assert "disk is full" in out and "Free some space" in out, out    # the cause, and the fix for THAT cause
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
    doc, _field, mod = _doc(app, tmp_path, monkeypatch, run=lambda argv, **kw: True)
    reverts = tmp_path / "reverts"
    reverts.mkdir()
    old = reverts / f"{jobs.INSTALL_REVERT_PREFIX}20261207-110000.py"
    new = reverts / f"{jobs.INSTALL_REVERT_PREFIX}20261207-120000.py"
    for p, age in ((old, 120), (new, 10)):
        _stub_revert(p, mod, age)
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


def test_a_legacy_revert_is_upgraded_on_the_run_path_and_never_by_a_lookup(app, tmp_path, monkeypatch,
                                                                            qt_drain):
    """G1(d) for scripts already on disk: a pre-stamp revert_install.py (rmtree-then-copy, no lock) is
    re-emitted in the copy-then-swap form right before Revert RUNS it -- same folders, same mtime (so the
    newest-pick order cannot move) -- and it still restores the snapshot. A LOOKUP never rewrites it: the
    ledger scan (every Build tab construction), latest_install_revert, the shell's revert_available predicate
    and _revert_plan are read-only, so a test that builds a Build tab against a real checkout cannot rewrite
    that checkout's revert cache."""
    seen = {}

    def run(argv, **kw):
        seen["text"] = Path(argv[-1]).read_text(encoding="utf-8")       # what is on disk when it RUNS
        seen["argv"] = argv
        return True

    doc, _field, mod = _doc(app, tmp_path, monkeypatch, run=run)
    before = _tree(mod)
    snap = tmp_path / "backups" / "20260101-000000" / mod.name
    shutil.copytree(mod, snap)
    reverts = tmp_path / "reverts"
    reverts.mkdir()
    legacy = reverts / "revert_install.py"
    legacy.write_text(_LEGACY.format(live=str(mod), snap=str(snap)), encoding="utf-8")
    stamp = time.time() - 300
    os.utime(legacy, (stamp, stamp))
    raw = legacy.read_bytes()
    # every lookup: read-only
    assert jobs.latest_install_revert(reverts) == legacy
    assert jobs.latest_install_revert(reverts, live=mod) == legacy
    assert [r for r in jobs.scan_deployed_reverts(None, reverts, install_live=mod) if r["kind"] == "install"]
    doc._refresh_deployed()
    assert doc.revert_available()
    assert Path(doc._revert_plan()[0][-1]) == legacy
    assert legacy.read_bytes() == raw, "a lookup rewrote the legacy revert script"
    # the run path: upgraded before it runs
    doc.on_revert()
    assert Path(seen["argv"][-1]) == legacy
    assert "locked_mod_folder" in seen["text"] and "shutil.rmtree(LIVE)" not in seen["text"], \
        "Revert ran the legacy rmtree-then-copy script"
    assert abs(legacy.stat().st_mtime - stamp) < 2
    # ...and the ledger's Revert selected, the other run path
    legacy.write_bytes(raw)
    os.utime(legacy, (stamp, stamp))
    doc._refresh_deployed()
    doc.dep_list.setCurrentItem(_ledger_install_item(doc))
    seen.clear()
    doc.on_deployed_revert()
    assert Path(seen["argv"][-1]) == legacy
    assert "locked_mod_folder" in seen["text"], "the ledger ran the legacy rmtree-then-copy script"
    (mod / "DictionaryPatch.txt").write_text("INSTALLED\n", encoding="utf-8")
    r = subprocess.run([sys.executable, str(legacy)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    assert _tree(mod) == before
    qt_drain()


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


# ============================================================ review round: the findings against this lane
# ---- (c) the ledger never runs an undo it painted earlier
def test_the_ledger_resolves_the_install_undo_when_clicked_not_when_painted(app, tmp_path, monkeypatch,
                                                                            qt_drain):
    """G1(c), medium: the ledger painted install M's undo; install N then backed up and its BUILD failed, so
    nothing repainted the ledger (or another Workspace installed). Revert selected ran M's undo -- restoring an
    older state and dropping N. The row is now resolved when it is clicked, and its confirm names the folder."""
    calls, asked = [], []
    doc, _field, mod = _doc(app, tmp_path, monkeypatch, run=lambda argv, **kw: calls.append(argv) or True)
    doc._confirm = lambda title, text, *a, **k: asked.append(text) or True
    backups, reverts = tmp_path / "backups", tmp_path / "reverts"
    monkeypatch.setattr(jobs, "_stamp", lambda: "20261207-100000")
    m = jobs.snapshot_mod_folder(mod, backups, reverts)
    os.utime(m, (time.time() - 60, time.time() - 60))
    doc._refresh_deployed()                                      # the ledger paints M
    monkeypatch.setattr(jobs, "_stamp", lambda: "20261207-110000")
    n = jobs.snapshot_mod_folder(mod, backups, reverts)          # N's backup landed; its build failed: no repaint
    from PySide6.QtCore import Qt
    item = _ledger_install_item(doc)
    assert Path(item.data(Qt.ItemDataRole.UserRole)["script"]) == m       # precondition: painted before N
    doc.dep_list.setCurrentItem(item)
    doc.on_deployed_revert()
    assert calls and Path(calls[-1][-1]) == n, "Revert selected ran the undo the ledger painted, not the newest"
    assert str(mod) in asked[-1], "the confirm must name the folder the undo restores"
    qt_drain()


def test_an_install_that_fails_after_its_backup_still_repaints_the_ledger(app, tmp_path, monkeypatch,
                                                                        qt_drain):
    """G1(c): the install job can back up (arming a new undo) and then fail in the build. The ledger used to
    repaint only on exit 0, so it went on showing the previous install's undo."""
    calls = []
    doc, field, mod = _doc(app, tmp_path, monkeypatch, run=lambda argv, **kw: calls.append(kw) or True)
    doc._go_field(str(field))
    rv = jobs.snapshot_mod_folder(mod, tmp_path / "backups", tmp_path / "reverts")   # the job's backup landed
    calls[-1]["on_finished"](1)                                                       # ...then the build failed
    from PySide6.QtCore import Qt
    assert Path(_ledger_install_item(doc).data(Qt.ItemDataRole.UserRole)["script"]) == rv
    qt_drain()


# ---- (c) only THIS tab's folder's undo; newest by snapshot order on a tie; the installed-copy branch
def test_revert_resolves_only_the_undo_for_this_tabs_install_folder(app, tmp_path, monkeypatch, qt_drain):
    """G1(c): every checkout's pinned folder shares the main repo's revert cache. A Build tab aimed at
    FF9CustomMap resolved another checkout's newer FF9CustomMap-lab undo, and Revert restored THAT folder."""
    asked = []
    doc, _field, mod = _doc(app, tmp_path, monkeypatch, run=lambda argv, **kw: True)
    doc._confirm = lambda title, text, *a, **k: asked.append(text) or False
    reverts = tmp_path / "reverts"
    mine = _stub_revert(reverts / f"{jobs.INSTALL_REVERT_PREFIX}20261207-100000.py", mod, age=120)
    _stub_revert(reverts / f"{jobs.INSTALL_REVERT_PREFIX}20261207-110000.py", mod.parent / "FF9CustomMap-lab",
                 age=10)                                                             # newer, another folder
    assert Path(doc._revert_plan()[0][-1]) == mine
    doc._refresh_deployed()
    from PySide6.QtCore import Qt
    assert Path(_ledger_install_item(doc).data(Qt.ItemDataRole.UserRole)["script"]) == mine
    doc.on_revert()
    assert asked and str(mod) in asked[-1], "the Revert confirm must name the folder it restores"
    qt_drain()


def test_a_timestamp_tie_picks_the_newest_snapshot_not_the_lexically_last_name(tmp_path):
    """G1(c): with equal mtimes (one clock tick, a coarse filesystem) the raw name decided -- '<stamp>.py'
    sorts after '<stamp>-2.py' and '-9' after '-10', so the OLDEST undo of the second won."""
    reverts, live = tmp_path / "reverts", tmp_path / "game" / "FF9CustomMap"
    names = ["20261207-120000"] + [f"20261207-120000-{n}" for n in range(2, 11)]
    ps = [_stub_revert(reverts / f"{jobs.INSTALL_REVERT_PREFIX}{t}.py", live) for t in names]
    t0 = time.time() - 30
    for p in ps:
        os.utime(p, (t0, t0))
    assert jobs.latest_install_revert(reverts) == ps[-1], "a tie picked an older snapshot's undo"
    assert jobs.latest_install_revert(reverts, live=live) == ps[-1]


def test_the_installed_copy_revert_resolves_the_newest_per_snapshot_undo(app, tmp_path, monkeypatch,
                                                                         qt_drain):
    """G1(c), medium: the installed copy (no dev tools -- what shipped users run) resolves its undo from the
    per-user cache. It was moved to per-snapshot names with no test, so a regression to the fixed
    revert_install.py would answer 'Nothing to revert' after every Install to game."""
    from ff9mapkit import provision
    cache = tmp_path / "cache_reverts"
    monkeypatch.setattr(provision, "deploy_reverts_dir", lambda: cache)
    doc, _field, mod = _doc(app, tmp_path, monkeypatch, run=lambda argv, **kw: True)
    older = _stub_revert(cache / f"{jobs.INSTALL_REVERT_PREFIX}20261207-100000.py", mod, age=120)
    newer = _stub_revert(cache / f"{jobs.INSTALL_REVERT_PREFIX}20261207-110000.py", mod, age=10)
    assert older.is_file()
    a = jobs.revert_install_pkg_argv(live=mod)
    assert a and Path(a[-1]) == newer
    doc.has_tools = False                                       # the installed copy's branch of _revert_plan
    argv, what, needs_tools = doc._revert_plan()
    assert (what, needs_tools) == ("install", False) and argv and Path(argv[-1]) == newer
    assert doc.revert_available()
    qt_drain()


# ---- (a) the pinned folder's real name reaches the build
def test_install_builds_under_the_pinned_folders_own_name(app, tmp_path, monkeypatch, qt_drain):
    """G1 (out-of-row, same call site): the install passed --mod-name FF9CustomMap whatever the pinned folder
    was called, so its ModDescription.xml and Scripts DLL described another folder."""
    calls = []
    doc, field, mod = _doc(app, tmp_path, monkeypatch, run=lambda argv, **kw: calls.append(argv) or True,
                           name="FF9CustomMap-lab")
    doc._go_field(str(field))
    s = [str(a) for a in calls[-1]]
    assert s[s.index("--mod-name") + 1] == "FF9CustomMap-lab", s
    qt_drain()


# ---- (a) the snapshot waits for the folder lock, and says so; a lock timeout is not a disk problem
def test_the_install_snapshot_waits_for_the_folder_lock_and_says_so(tmp_path):
    """G1(a): the snapshot is taken under the kit's mod-folder lock, so a concurrent deploy cannot tear it --
    and the job says it is waiting instead of sitting silent for up to two minutes."""
    _game_root, mod = _game(tmp_path)
    backups = tmp_path / "backups"
    argv = jobs.install_argv(tmp_path / "missing.field.toml", mod, backups, tmp_path / "reverts")
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    lines = []
    import threading
    with fsutil.locked_mod_folder(mod):
        p = subprocess.Popen(argv, cwd=str(_KIT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             encoding="utf-8", env=env)
        reader = threading.Thread(target=lambda: lines.extend(p.stdout), daemon=True)
        reader.start()
        try:
            deadline = time.time() + 60
            while (time.time() < deadline and p.poll() is None and not backups.exists()
                   and not any("Waiting for another deploy" in ln for ln in lines)):
                time.sleep(0.05)
            time.sleep(0.5)
            assert not backups.exists() or not any(backups.iterdir()), \
                "the backup was taken while another process held the mod-folder lock"
            assert any("Waiting for another deploy" in ln for ln in lines), lines
            assert p.poll() is None
        except BaseException:
            p.kill()
            raise
    p.wait(timeout=300)
    reader.join(timeout=10)
    assert any("Backed up to" in ln for ln in lines), lines
    assert len(list(backups.glob("*/FF9CustomMap"))) == 1


def test_a_lock_timeout_says_another_deploy_holds_the_folder(tmp_path, monkeypatch, capsys):
    """G1(a): a FileLockTimeout (another deploy held the folder past the deadline) was reported as a backup
    that 'could not be written ... Free some space' -- the wrong fix, pointing the user at their backups."""
    _game_root, mod = _game(tmp_path)
    monkeypatch.setattr(fsutil, "FOLDER_LOCK_TIMEOUT", 0.3)
    import ff9mapkit.cli
    monkeypatch.setattr(ff9mapkit.cli, "main", lambda argv: pytest.fail("the build ran without a backup"))
    with fsutil.locked_mod_folder(mod):
        code = installjob.main(["--mod", str(mod), "--backups", str(tmp_path / "backups"),
                                "--reverts", str(tmp_path / "reverts"), "--", "build", "F.toml"])
    out = capsys.readouterr().out
    assert code == 3
    assert "Waiting for another deploy" in out, out
    assert "another deploy or revert" in out and "locked" in out and "nothing was installed" in out, out
    assert "Free some space" not in out and "disk is full" not in out, out


def test_a_permission_failure_names_the_path_not_the_disk(tmp_path, monkeypatch, capsys):
    """G1(a): a file the backup may not read or write is not fixed by freeing space; the refusal names it."""
    _game_root, mod = _game(tmp_path)
    real = shutil.copytree

    def denied(src, dst, *a, **k):
        def cp(s, d, *aa, **kk):
            raise PermissionError(13, "Permission denied", str(s))
        if not a and "copy_function" not in k:
            k["copy_function"] = cp
        return real(src, dst, *a, **k)

    monkeypatch.setattr(shutil, "copytree", denied)
    import ff9mapkit.cli
    monkeypatch.setattr(ff9mapkit.cli, "main", lambda argv: pytest.fail("the build ran without a backup"))
    code = installjob.main(["--mod", str(mod), "--backups", str(tmp_path / "backups"),
                            "--reverts", str(tmp_path / "reverts"), "--", "build", "F.toml"])
    out = capsys.readouterr().out
    assert code == 3
    # names a failing file: the first one copytree met, in the filesystem's own listing order (alphabetical on NTFS,
    # hash order on ext4 -- the b24 CI run named f3.bytes), so any of the folder's seven files
    named = re.search(r"Permission denied: '([^']+)'", out)
    assert "permission denied" in out and named, out
    assert Path(named.group(1)).name in {"DictionaryPatch.txt"} | {f"f{i}.bytes" for i in range(6)}, out
    assert "Free some space" not in out, out


# ---- (a)/(c) a STOP mid-copy: never a full-named torn snapshot, never an armed undo -- and it is reported
_KILL_MID_COPY = r'''
import os, shutil, sys
from ff9mapkit.editor import jobs
real, n = shutil.copytree, {"files": 0}
def cp(s, d, *a, **k):
    n["files"] += 1
    if n["files"] > 3:
        os._exit(9)                      # the Output panel's Stop: a hard kill, no clean-up runs
    return shutil.copy2(s, d, *a, **k)
def ct(s, d, *a, **k):
    if not a and "copy_function" not in k:
        k["copy_function"] = cp
    return real(s, d, *a, **k)
shutil.copytree = ct
jobs.install_snapshot(sys.argv[1], sys.argv[2], sys.argv[3])
'''


def test_a_stop_mid_backup_leaves_no_backup_shaped_copy_and_arms_nothing(tmp_path, monkeypatch, capsys):
    """G1(a)+(c)+(b): Stop kills the job mid-copy, so no clean-up runs. The copy is made under
    `<tag>/<name>.partial` and renamed only once complete, so a kill never leaves a full-named torn snapshot
    (counted as a backup) and never an armed undo. The leftover can be up to a whole folder; the next install
    names it beside the kept backups instead of under-reporting the disk the installs have taken."""
    _game_root, mod = _game(tmp_path)
    backups, reverts = tmp_path / "backups", tmp_path / "reverts"
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, "-c", _KILL_MID_COPY, str(mod), str(backups), str(reverts)],
                       cwd=str(_KIT), capture_output=True, text=True, env=env, timeout=120)
    assert r.returncode == 9, r.stdout + r.stderr
    assert not list(backups.glob("*/FF9CustomMap")), "a killed copy left a full-named (backup-shaped) snapshot"
    assert jobs.latest_install_revert(reverts) is None, "a killed copy armed an undo"
    assert jobs.install_snapshot_usage(backups, mod.name) == (0, 0)
    partials, size = jobs.interrupted_install_snapshots(backups, mod.name)
    assert len(partials) == 1 and size > 0
    import ff9mapkit.cli
    monkeypatch.setattr(ff9mapkit.cli, "main", lambda argv: 0)
    assert installjob.main(["--mod", str(mod), "--backups", str(backups), "--reverts", str(reverts),
                            "--", "build", "F.toml"]) == 0
    out = capsys.readouterr().out
    assert "Interrupted backup copies for FF9CustomMap: 1" in out and str(partials[0]) in out, out
    assert partials[0].is_dir(), "the interrupted copy was deleted -- that is the owner's call"


def test_a_revert_script_that_fails_to_write_is_never_left_armed(tmp_path, monkeypatch):
    """G1(c): the undo script is written atomically. A plain write that dies part-way leaves a torn script
    under its final name, which Revert would then pick as the newest undo and run."""
    _game_root, mod = _game(tmp_path)
    backups, reverts = tmp_path / "backups", tmp_path / "reverts"
    monkeypatch.setattr(jobs, "_install_revert_text", lambda *a, **k: "# " + "x" * 200_000 + "\ud800\n")
    with pytest.raises(UnicodeEncodeError):
        jobs.install_snapshot(mod, backups, reverts)
    assert not list(reverts.glob(f"{jobs.INSTALL_REVERT_PREFIX}*.py")), "a torn undo script was left armed"
    assert jobs.latest_install_revert(reverts) is None
    assert jobs.install_snapshot_usage(backups, mod.name) == (0, 0), "an unarmed snapshot was kept"


# ---- (d) the swap never deletes the only copy of the live folder
def _flaky_rename(monkeypatch, on_call, action):
    """Patch ``os.rename`` (the generated revert shares the module under runpy) so call ``on_call`` runs
    ``action(src, dst)`` first; ``action`` may raise."""
    real, n = os.rename, {"calls": 0}

    def rename(src, dst):
        n["calls"] += 1
        if n["calls"] == on_call:
            action(src, dst)
        return real(src, dst)

    monkeypatch.setattr(os, "rename", rename)


def test_a_failed_swap_rolls_the_live_folder_back(tmp_path, monkeypatch):
    """G1(d): the copy is in and the live folder renamed aside, then NEW -> LIVE fails. The roll-back renames
    the live folder back: it is never left missing, and no staging folder is left."""
    mod, _before, after, rv = _installed(tmp_path)

    def deny(src, dst):
        raise PermissionError(13, "Access is denied", dst)

    _flaky_rename(monkeypatch, 2, deny)
    monkeypatch.setattr(sys, "path", list(sys.path))
    code = _run_in_process(rv)
    assert isinstance(code, str) and "left as it was" in code, code
    assert mod.is_dir() and _tree(mod) == after, "the live folder was not rolled back"
    assert not (mod.parent / (mod.name + ".ff9revert")).exists()


def test_a_live_folder_recreated_mid_swap_never_costs_the_moved_aside_content(tmp_path, monkeypatch):
    """G1(d): another writer (one that takes no folder lock) re-creates LIVE between the two renames. The
    roll-back cannot run (LIVE exists) -- and the clean-up then deleted the staging folder, OLD included: the
    moved-aside live content, gone, under a message saying the folder 'was left as it was'."""
    mod, _before, after, rv = _installed(tmp_path)

    def recreate(src, dst):
        os.makedirs(dst)
        Path(dst, "DictionaryPatch.txt").write_bytes(b"CONCURRENT")

    _flaky_rename(monkeypatch, 2, recreate)
    monkeypatch.setattr(sys, "path", list(sys.path))
    code = _run_in_process(rv)
    old = mod.parent / (mod.name + ".ff9revert") / "old"
    assert isinstance(code, str) and str(old) in code and "left as it was" not in code, code
    assert old.is_dir() and _tree(old) == after, "the moved-aside live content was deleted"
    assert _tree(mod) == {"DictionaryPatch.txt": b"CONCURRENT"}


@pytest.mark.parametrize("live_present", [False, True])
def test_a_revert_finding_an_earlier_moved_aside_folder_refuses(tmp_path, live_present):
    """G1(d): after a double failure the revert says 'its content is at <STAGE>/old -- move it back by hand';
    clicking Revert again then cleared the staging folder first and deleted that old/ without a word. A
    revert that finds an old/ now changes nothing and names it."""
    mod, _before, after, rv = _installed(tmp_path)
    old = mod.parent / (mod.name + ".ff9revert") / "old"
    old.parent.mkdir()
    if live_present:                   # the success path could not delete it (the game held a file open)
        shutil.copytree(mod, old)
    else:                              # the double failure: the live folder is only at old/
        os.rename(mod, old)
    r = subprocess.run([sys.executable, str(rv)], capture_output=True, text=True, timeout=120)
    assert r.returncode != 0 and str(old) in (r.stdout + r.stderr), r.stdout + r.stderr
    assert old.is_dir() and _tree(old) == after, "the earlier revert's moved-aside folder was deleted"
    assert mod.is_dir() == live_present
