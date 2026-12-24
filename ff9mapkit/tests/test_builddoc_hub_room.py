"""The Build & Deploy tab with the room open that is the hub of a journeys.toml.

A journey's deploy gives the hub a mod folder of its own, above the one that single rooms go into. Every route of this
tab but one put the room somewhere else: Install to game and the room's own id into the shared folder below it, where the
game never looked. Its own id now means the folder the game has the hub in (jobs.hub_room_target).

Headless (offscreen); drives the real BuildDoc against a made-up game."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication          # noqa: E402

from ff9mapkit import config, prefs                 # noqa: E402
from ff9mapkit.editor import jobs                   # noqa: E402
from ff9mapkit.editor.theme import pick_palette     # noqa: E402
from ff9mapkit.workspace import builddoc            # noqa: E402

from .test_home_hub import _own_hub, _room          # noqa: E402
from .test_startcard import HUB_ID, ROWS, _aerie, _village                 # noqa: E402

_REPO = Path(__file__).resolve().parents[2]
HUB = "FF9CustomMap-home"


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _drain(qt_drain):
    yield


@pytest.fixture
def game(tmp_path, monkeypatch):
    """A game that loads the hub's folder above the shared one, with nothing in either."""
    monkeypatch.delenv("FF9_MOD_FOLDER", raising=False)
    root = tmp_path / "game"
    for f in (HUB, "FF9CustomMap"):
        (root / f).mkdir(parents=True)
    (root / "Memoria.ini").write_text(f'[Mod]\nFolderNames = "{HUB}", "FF9CustomMap"\n', encoding="utf-8")
    monkeypatch.setattr(config, "find_game_path", lambda *a, **k: root)
    monkeypatch.setattr(builddoc.jobs, "detect_game_mod", lambda repo_root=None: root / "FF9CustomMap")
    monkeypatch.setattr(builddoc.jobs, "detect_deploy_target", lambda repo_root=None: ("FF9CustomMap", None))
    return root


def _installed(game, name="HOME"):
    (game / HUB / "DictionaryPatch.txt").write_text(f"FieldScene {HUB_ID} 11 {name} {name} {HUB_ID}\n", encoding="utf-8")


@pytest.fixture
def room(tmp_path):
    _aerie(tmp_path)
    _village(tmp_path)
    _own_hub(tmp_path, ROWS)
    return tmp_path / "HOME" / "HOME.field.toml"


def _doc(tmp_path, monkeypatch, *, dev):
    """The tab of a checkout, or of an installed copy."""
    repo = _REPO
    if not dev:
        repo = tmp_path / "venv"
        repo.mkdir(exist_ok=True)
        monkeypatch.chdir(tmp_path)
        monkeypatch.delenv("FF9_REPO", raising=False)
    calls = []
    doc = builddoc.BuildDoc(pick_palette("dark"), repo, run=lambda argv, **kw: calls.append((argv, kw)) or True,
                            problems=lambda *a, **k: None)
    if dev and not doc.has_tools:
        pytest.skip("an installed copy has no tools/")
    assert doc.has_tools is dev
    doc._confirm = lambda *a, **k: True
    doc._calls = calls
    return doc


def _go(doc, path):
    """What the Deploy button runs, and the line that says it went well."""
    doc._go_field(str(path))
    argv, kw = doc._calls.pop()
    return [str(a) for a in argv], kw


@pytest.mark.parametrize("dev", [True, False])
def test_the_hubs_room_goes_where_the_game_has_the_hub(app, tmp_path, monkeypatch, game, room, dev):
    _installed(game)
    doc = _doc(tmp_path, monkeypatch, dev=dev)
    doc.path.setText(str(room))
    assert doc.rb_own.isChecked() and doc.dest.text().startswith(f"→ field {HUB_ID} in {HUB} · reversible")
    argv, kw = _go(doc, room)
    assert (argv[argv.index("--mod-folder") + 1], argv[argv.index("--id") + 1], argv[argv.index("--name") + 1]) == \
        (HUB, str(HUB_ID), "HOME")
    assert kw["ok_headline"] == f"Deployed field {HUB_ID} ({HUB})"
    assert not doc.rb_game.isEnabled()                                     # below the hub's folder it would never show
    for said in (doc.rb_game.description_label.text(), doc.rb_game.accessibleDescription()):
        assert said == f"Not for this room: the game has it in {HUB}. Deploy it at its own id."


@pytest.mark.parametrize("dev", [True, False])
def test_the_next_room_is_deployed_as_ever(app, tmp_path, monkeypatch, game, room, dev):
    """The kit picked "its own id" for the hub's room, not the user: the next file starts at the usual destination."""
    _installed(game)
    other = _room(tmp_path, "", fid=4600, name="ELSE", folder="ELSE")
    doc = _doc(tmp_path, monkeypatch, dev=dev)
    doc.path.setText(str(other))
    usual = doc.deploy_dest_key()[0]
    assert usual == ("test" if dev else "install")
    doc.path.setText(str(room))
    doc.path.setText(str(other))
    assert doc.deploy_dest_key()[0] == usual and prefs.deploy_dest() is None and prefs.deploy_dest_for(room) is None
    assert doc.rb_game.isEnabled() and doc.rb_game.description_label.text() == builddoc.INSTALL_CAPTION
    doc.rb_own.setChecked(True)
    assert "FF9CustomMap ·" in doc.dest.text()
    argv, kw = _go(doc, other)
    assert ("--mod-folder" in argv) is not dev                             # a checkout's own target needs no naming
    assert HUB not in argv and kw["ok_headline"] == "Deployed field 4600 (FF9CustomMap)"


def test_the_users_own_pick_for_the_hubs_room_stands(app, tmp_path, monkeypatch, game, room):
    _installed(game)
    doc = _doc(tmp_path, monkeypatch, dev=False)
    doc.path.setText(str(room))
    doc.rb_test.setChecked(True)
    doc.refresh()
    assert doc.rb_test.isChecked() and prefs.deploy_dest_for(room) == "test"
    later = _doc(tmp_path, monkeypatch, dev=False)
    later.path.setText(str(room))
    assert later.rb_test.isChecked()


def test_a_pick_of_the_route_that_is_shut_now_is_not_followed(app, tmp_path, monkeypatch, game, room):
    """Install to game, picked before the hub was in the game."""
    doc = _doc(tmp_path, monkeypatch, dev=False)
    doc.path.setText(str(room))
    doc.rb_own.setChecked(True)
    doc.rb_game.setChecked(True)
    assert prefs.deploy_dest_for(room) == "game" and doc.rb_game.isEnabled()
    _installed(game)
    doc.refresh()
    assert doc.rb_own.isChecked() and not doc.rb_game.isEnabled()
    assert prefs.deploy_dest_for(room) == "game"                           # kept for the day it is open again


@pytest.mark.parametrize("dev", [True, False])
def test_a_hub_that_is_not_in_the_game_yet_is_deployed_with_its_stories(app, tmp_path, monkeypatch, game, room, dev):
    """Alone it is a menu whose every row leads to a black screen."""
    doc = _doc(tmp_path, monkeypatch, dev=dev)
    doc.path.setText(str(room))
    later = "this hub is not in your game yet: open the hub and deploy that, its stories come with it"
    for rb, says in ((doc.rb_own, True), (doc.rb_game, True), (doc.rb_test, False), (doc.rb_other, False)):
        rb.setChecked(True)
        assert (later in doc.dest.text()) is says, rb.text()
    doc.rb_own.setChecked(True)
    assert doc.dest.property("state") == "warn" and "FF9CustomMap ·" in doc.dest.text()
    argv, _kw = _go(doc, room)
    assert HUB not in argv


@pytest.mark.parametrize("dev", [True, False])
def test_the_room_of_a_story_goes_where_the_game_has_it(app, tmp_path, monkeypatch, game, room, dev):
    """The journey was installed in the hub's folder. Below it the change never showed, at the room's own id and on
    Install to game."""
    (game / HUB / "DictionaryPatch.txt").write_text("FieldScene 6000 11 LIFT LIFT 20000\n", encoding="utf-8")
    lift = tmp_path / "aerie" / "LIFT" / "LIFT.field.toml"
    other = _room(tmp_path, "", fid=4600, name="ELSE", folder="ELSE")
    doc = _doc(tmp_path, monkeypatch, dev=dev)
    doc.path.setText(str(lift))
    assert doc.deploy_dest_key()[0] == ("test" if dev else "own")          # the usual one is shut in an installed copy
    assert doc.rb_game.description_label.text() == f"Not for this room: the game has it in {HUB}. Deploy it at its own id."
    doc.rb_own.setChecked(True)
    assert doc.dest.text().startswith(f"→ field 6000 in {HUB} · reversible")
    argv, kw = _go(doc, lift)
    assert (argv[argv.index("--mod-folder") + 1], argv[argv.index("--id") + 1], argv[argv.index("--name") + 1]) == \
        (HUB, "6000", "LIFT")
    assert kw["ok_headline"] == f"Deployed field 6000 ({HUB})"
    (game / "Memoria.ini").write_text(f'[Mod]\nFolderNames = "FF9CustomMap", "{HUB}"\n', encoding="utf-8")
    doc.refresh()                                                          # the shared folder stands above now
    assert doc.rb_game.isEnabled() and "FF9CustomMap ·" in doc.dest.text() and HUB not in doc.dest.text()
    (game / "Memoria.ini").write_text(f'[Mod]\nFolderNames = "{HUB}", "FF9CustomMap"\n', encoding="utf-8")
    fresh = _doc(tmp_path, monkeypatch, dev=dev)
    fresh.path.setText(str(other))
    usual = fresh.deploy_dest_key()[0]
    fresh.path.setText(str(tmp_path / "aerie" / "YARD" / "YARD.field.toml"))
    fresh.path.setText(str(other))
    assert fresh.deploy_dest_key()[0] == usual and fresh.rb_game.isEnabled()


def test_the_room_of_a_story_is_no_hub(app, tmp_path, monkeypatch, game, room):
    _installed(game)
    assert jobs.hub_room_target(room) == {"folder": HUB}
    assert jobs.hub_room_target(tmp_path / "aerie" / "LIFT" / "LIFT.field.toml") is None
    assert jobs.hub_room_target(tmp_path / "missing.field.toml") is None


def test_no_install_and_a_broken_file_raise_nothing(app, tmp_path, monkeypatch, room):
    def none(*_a, **_k):
        raise config.ConfigError("no install")
    monkeypatch.setattr(config, "find_game_path", none)
    assert jobs.hub_room_target(room) == {"folder": None}
    (tmp_path / "journeys.toml").write_text("[hub\n", encoding="utf-8")
    assert jobs.hub_room_target(room) is None
