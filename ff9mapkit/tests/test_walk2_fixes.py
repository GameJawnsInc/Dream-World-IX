"""Fixes from the second tutorial walk (README/SETUP, 01-03, 09-11, 14, 16, 17), one fence each.

Each test names what a walker hit doing the tutorial for real: a command the installer printed that argparse
refused, a three-digit area the dialog took, a fresh scaffold lint called a failure, a Package dialog that
named a shared zip after the player's own mod folder, a New Field default inside the installed kit's own
environment. Prefs are pinned to a tmp dir by the root conftest; nothing here reads the real install.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from ff9mapkit import build, pack
from ff9mapkit.cli import build_parser, main


def test_setup_takes_game_after_the_verb_as_the_installer_prints_it():
    """bootstrap.ps1 and `setup`'s own hint print `ff9mapkit setup --game "<path>"`; argparse refused it
    (--game was a global flag only). Both spellings now land in the same place."""
    assert build_parser().parse_args(["setup", "--game", "X"]).game == "X"
    assert build_parser().parse_args(["--game", "Y", "setup"]).game == "Y"
    assert build_parser().parse_args(["setup"]).game is None


@pytest.mark.parametrize("area", [9, 100, 150])
def test_an_area_the_game_cannot_read_is_refused_by_new_and_by_lint(tmp_path, area):
    """The game reads exactly two digits of the area from the scene name (AssetManagerUtil
    .GetFieldMapAreaId): 0-9 black-screen, and 150 reads as 15 -- another area's art."""
    with pytest.raises(ValueError, match="10-99"):
        pack.new_project("ROOM", tmp_path, area=area)
    assert not (tmp_path / "ROOM").exists(), "a refusal leaves nothing behind"
    proj_dir = pack.new_project("ROOM", tmp_path, area=11)
    toml = proj_dir / "room.field.toml"
    toml.write_text(toml.read_text(encoding="utf-8").replace("area = 11", f"area = {area}"), encoding="utf-8")
    problems = build.validate(build.FieldProject.load(toml))
    assert any("area must be" in p for p in problems), problems


def test_a_fresh_scaffold_lints_with_exit_code_zero(tmp_path, capsys):
    """Tutorial 03 says the scaffold builds as-is. `lint` printed one `(advisory)` line on it and exited 1, so
    a script read a fresh room as failing. A lint that only reports advisories now exits 0."""
    proj_dir = pack.new_project("ROOM", tmp_path, area=11)
    rc = main(["lint", str(proj_dir / "room.field.toml")])
    out = capsys.readouterr().out
    assert rc == 0, out
    assert "ERROR" not in out


def test_a_deploy_over_another_room_at_the_same_id_says_so():
    """A New Field's auto id is a hash of its name, so two rooms can share an id unasked. Same-NAME clashes
    were refused; a different room at the same id was replaced in silence. It is now said (not refused: a
    room renamed and redeployed at its own id is the ordinary case)."""
    from ff9mapkit import deployfield
    src = Path(deployfield.__file__).read_text(encoding="utf-8")
    assert "this deploy replaces it with" in src


# ------------------------------------------------------------------ the Workspace (Qt)
@pytest.fixture(scope="module")
def app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_new_dialogs_never_default_into_the_installed_kit(app, monkeypatch):
    """An installed kit's "repo root" is its own uv environment (...\\uv\\tools\\ff9mapkit\\Lib): a room made
    there is wiped by the next upgrade. A checkout keeps the repo root."""
    from ff9mapkit.workspace import shell
    assert shell._projects_home(installed=False) == shell.REPO
    home = shell._projects_home(installed=True)
    assert home.name == "Dream World IX" and shell.KIT not in home.parents and home != shell.REPO


def _builddoc():
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.builddoc import BuildDoc
    runs = []
    doc = BuildDoc(pick_palette("dark"), Path(__file__).resolve().parents[2],
                   run=lambda argv, **kw: runs.append(argv) or True, problems=lambda *a, **k: None)
    doc._confirm = lambda *a, **k: True
    return doc, runs


def test_package_prefills_the_build_only_folder_under_its_own_name(app, tmp_path):
    """Package pre-filled `<project>\\dist` and the zip folder name FF9CustomMap: a shared zip that unpacks
    over a player's own FF9CustomMap replaces its DictionaryPatch, and their other fields black-screen."""
    doc, _ = _builddoc()
    proj = tmp_path / "MY_ROOM"
    proj.mkdir()
    doc.path.setText(str(proj / "my_room.field.toml"))
    doc.kind = "field"
    root, name = doc._pack_guess()
    assert (root, name) == (proj / "dist", "MY_ROOM") and name != "FF9CustomMap"
    doc.other.setText(str(tmp_path / "MyFirstMod"))
    assert doc._pack_guess() == (tmp_path / "MyFirstMod", "MyFirstMod")


def test_build_only_names_the_mod_after_its_folder(app, tmp_path):
    """Build only stamped every build's ModDescription as FF9CustomMap; the folder's own name is the mod."""
    from ff9mapkit.editor import jobs
    a = jobs.build_argv("X.field.toml", str(tmp_path / "MyFirstMod"), mod_name="MyFirstMod")
    assert a[a.index("--mod-name") + 1] == "MyFirstMod"
    src = Path(__file__).resolve().parents[1].joinpath("ff9mapkit", "workspace", "builddoc.py").read_text(
        encoding="utf-8")
    assert "jobs.build_argv(field, out, mod_name=Path(out).name" in src
