"""The Build tab's per-id FIELD routes on an INSTALLED copy (pip / uv / the .exe -- no repo ``tools/``).

Until the per-id deploy moved into the package (``ff9mapkit.deployfield``), an installed copy had only Install to
game: the test slot was disabled and labelled "(dev repo only)", Deploy at its own id and In-place hid behind the
same gate, and their Revert refused. Now each route streams ``python -m ff9mapkit deploy <field> --id N --apply``
(``--id`` and ``--mod-folder`` always explicit, the folder the tab names), and each Revert runs that id's own
``revert_deploy_<id>.py`` from the per-user cache. Headless (offscreen); drives the real BuildDoc against a fake
install under tmp_path, never the developer's checkout or game.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication          # noqa: E402

from ff9mapkit import config, provision             # noqa: E402
from ff9mapkit.editor import jobs                   # noqa: E402
from ff9mapkit.editor.theme import pick_palette     # noqa: E402
from ff9mapkit.workspace import builddoc            # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _drain(qt_drain):
    yield


@pytest.fixture
def installed(app, tmp_path, monkeypatch):
    """A BuildDoc as an installed copy sees itself: launched from a venv dir with no tools/, outside any checkout."""
    venv = tmp_path / "venv"
    venv.mkdir()
    monkeypatch.chdir(tmp_path)                        # resolve_dev_repo walks UP from the cwd -- not into the repo
    monkeypatch.delenv("FF9_REPO", raising=False)
    monkeypatch.delenv("FF9_MOD_FOLDER", raising=False)
    game = tmp_path / "game"
    (game / "FF9CustomMap").mkdir(parents=True)
    monkeypatch.setattr(config, "find_game_path", lambda *a, **k: game)
    monkeypatch.setattr(builddoc.jobs, "detect_game_mod", lambda repo_root=None: game / "FF9CustomMap")
    cache = {"bk": tmp_path / "cache" / "backups", "rv": tmp_path / "cache" / "reverts"}
    monkeypatch.setattr(provision, "deploy_dirs", lambda: (cache["bk"], cache["rv"], None))
    calls = []
    doc = builddoc.BuildDoc(pick_palette("dark"), venv, run=lambda argv, **kw: calls.append((argv, kw)) or True,
                            problems=lambda *a, **k: None)
    doc._confirm = lambda *a, **k: True
    doc._calls = calls
    assert not doc.has_tools, "the fixture must look like an installed copy"
    return doc, tmp_path, cache


def _field(tmp, *, fid=4100, name="ROOM", donor=None):
    p = tmp / f"{name}.field.toml"
    vb = f'\n[verbatim_eb]\ndonor = {donor}\nbin = "x.bin"\n' if donor is not None else ""
    p.write_text(f'[field]\nid = {fid}\nname = "{name}"\narea = 11\n{vb}', encoding="utf-8")
    return p


def _argv(doc):
    argv, kw = doc._calls[-1]
    return [str(a) for a in argv], kw


def _flag(argv, f):
    return argv[argv.index(f) + 1]


def test_building_the_installed_tab_raises_nothing_in_a_slot(app, tmp_path, monkeypatch):
    """The installed default (Install to game) is picked while the tab is still being built, and the radio's
    toggled slot painted the destination line through a Revert button that did not exist yet -- an
    AttributeError on every installed launch, which Qt prints and swallows (so nothing else here would fail)."""
    import sys
    seen = []
    monkeypatch.setattr(sys, "excepthook", lambda *exc: seen.append(exc[1]))
    monkeypatch.setattr(sys, "unraisablehook", lambda u: seen.append(u.exc_value))
    venv = tmp_path / "venv"
    venv.mkdir()
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("FF9_REPO", raising=False)
    (tmp_path / "game" / "FF9CustomMap").mkdir(parents=True)
    monkeypatch.setattr(builddoc.jobs, "detect_game_mod", lambda repo_root=None: tmp_path / "game" / "FF9CustomMap")
    doc = builddoc.BuildDoc(pick_palette("dark"), venv, run=lambda *a, **k: True, problems=lambda *a, **k: None)
    assert not doc.has_tools and doc.rb_game.isChecked()
    assert not seen, f"a slot raised while the tab was built: {seen!r}"


def test_every_field_route_is_live_with_no_dev_repo_label(installed):
    doc, tmp, _ = installed
    doc.path.setText(str(_field(tmp)))
    for rb in (doc.rb_test, doc.rb_own):
        assert rb.isEnabled(), rb.text()
        assert "dev repo only" not in rb.text()
    assert "4100" in doc.rb_own.text()
    # the DEFAULT stays Install to game (the test slot is reached through the ~ menu of the engine bundle)
    assert doc.rb_game.isChecked()


def test_test_slot_deploys_through_the_package_at_the_labelled_id(installed):
    doc, tmp, _ = installed
    p = _field(tmp)
    doc.path.setText(str(p))
    doc.rb_test.setChecked(True)
    doc._go_field(str(p))
    argv, kw = _argv(doc)
    assert argv[1:4] == ["-m", "ff9mapkit", "deploy"] and argv[4] == str(p)
    assert _flag(argv, "--id") == str(doc.test_slot_id()) and "--apply" in argv
    assert _flag(argv, "--mod-folder") == doc.mod_folder == "FF9CustomMap"
    assert "--name" not in argv, "the test slot keeps the sandbox name (TEST<id> / TESTROOM)"
    assert "deploy_field.py" not in " ".join(argv)
    assert kw["cwd"] == doc.kit_cwd


def test_own_id_deploys_under_the_fields_own_identity(installed):
    doc, tmp, _ = installed
    p = _field(tmp)
    doc.path.setText(str(p))
    doc.rb_own.setChecked(True)
    doc._go_field(str(p))
    argv, _ = _argv(doc)
    assert _flag(argv, "--id") == "4100" and _flag(argv, "--name") == "ROOM" and "--apply" in argv


def test_in_place_shows_for_a_fork_of_a_real_field_and_deploys_on_the_donor(installed):
    doc, tmp, _ = installed
    p = _field(tmp, fid=30831, name="T0_DL_INN", donor=351)
    doc.path.setText(str(p))
    assert doc._inplace_available and doc.rb_inplace.isChecked(), "in place is the default route for such a fork"
    doc._go_field(str(p))
    argv, _ = _argv(doc)
    t = doc.inplace_target
    assert _flag(argv, "--id") == "351" and _flag(argv, "--name") == "T0_DL_INN"
    assert _flag(argv, "--text-block") == str(t["text_block"]) and "--apply" in argv


@pytest.mark.parametrize("route, fid", [("test", None), ("own", 4100), ("inplace", 351)])
def test_revert_runs_that_ids_own_undo_from_the_per_user_cache(installed, route, fid):
    doc, tmp, cache = installed
    p = _field(tmp, fid=30831 if route == "inplace" else 4100, name="T0_DL_INN" if route == "inplace" else "ROOM",
               donor=351 if route == "inplace" else None)
    doc.path.setText(str(p))
    {"test": doc.rb_test, "own": doc.rb_own, "inplace": doc.rb_inplace}[route].setChecked(True)
    fid = doc.test_slot_id() if fid is None else fid
    argv, what, needs_tools = doc._revert_plan()
    assert not needs_tools, "a field revert must not need the dev repo"
    assert Path(argv[-1]) == cache["rv"] / f"revert_deploy_{fid}.py"
    assert not doc.revert_available(), "no undo on disk yet"
    cache["rv"].mkdir(parents=True, exist_ok=True)
    (cache["rv"] / f"revert_deploy_{fid}.py").write_text("print('reverted')\n", encoding="utf-8")
    (cache["rv"] / "revert_deploy.py").write_text("raise SystemExit('the generic latest script')\n",
                                                  encoding="utf-8")
    assert doc.revert_available()
    doc.on_revert()
    argv, kw = _argv(doc)
    assert Path(argv[-1]) == cache["rv"] / f"revert_deploy_{fid}.py", "never the generic latest-deploy script"
    assert kw["cwd"] == doc.kit_cwd


def test_the_deployed_here_ledger_reads_the_per_user_cache(installed):
    doc, tmp, cache = installed
    live = tmp / "game" / "FF9CustomMap"
    (live / "DictionaryPatch.txt").write_text("FieldScene 4100 11 10 ROOM 4100\n", encoding="utf-8")
    cache["rv"].mkdir(parents=True)
    (cache["rv"] / "revert_deploy_4100.py").write_text("print('x')\n", encoding="utf-8")
    doc._refresh_deployed()
    rows = [doc.dep_list.item(i).text() for i in range(doc.dep_list.count())]
    assert rows == ["field 4100 (ROOM)"], rows
    assert doc.dep_revert.isEnabled()


def test_the_pkg_argv_spells_every_flag_explicitly():
    a = jobs.deploy_field_pkg_argv("f.toml", field_id=351, mod_folder="MF", name="N", text_block=47)
    assert a[1:] == ["-m", "ff9mapkit", "deploy", "f.toml", "--id", "351", "--mod-folder", "MF", "--apply",
                     "--name", "N", "--text-block", "47"]
    assert "--name" not in jobs.deploy_field_pkg_argv("f.toml", field_id=4003, mod_folder="MF")


def test_every_field_deploy_says_the_first_one_needs_a_relaunch(installed):
    """A first deploy registers the id (in place: a new script name on the real id), and the game reads that only
    at launch. The app said ~ -> Warp / Reload and never mentioned it: the warp black-screens."""
    doc, tmp, _ = installed
    said = []
    p = _field(tmp, donor=100)
    doc.path.setText(str(p))
    for rb in (doc.rb_test, doc.rb_own, doc.rb_inplace):
        assert rb.isEnabled(), rb.text()
        rb.setChecked(True)
        doc._go_field(str(p))
        said.append(_argv(doc)[1]["ok_next"])
    assert len(said) == 3 and "100" in said[2]
    for text in said:
        assert "first time, relaunch the game" in text and "After that, ~ → Reload field" in text, text
