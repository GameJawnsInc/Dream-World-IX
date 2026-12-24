"""Build & Deploy tab, the Build/deploy-safety wave: the one-key reversible loop (no modal by default),
and what a campaign deploy says about New Game.

Headless (offscreen). Drives the real BuildDoc; `run` is a stub that records the argv + kwargs (and never
starts a subprocess), so `on_finished` can be fired by hand.
"""
from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication          # noqa: E402

from ff9mapkit.editor.theme import pick_palette     # noqa: E402
from ff9mapkit.workspace import builddoc as BD      # noqa: E402
from ff9mapkit.workspace.builddoc import BuildDoc   # noqa: E402

_REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _doc(app):
    calls = []
    doc = BuildDoc(pick_palette("dark"), _REPO,
                   run=lambda argv, **kw: calls.append((argv, kw)) or True,
                   problems=lambda *a, **k: None)
    doc._calls = calls
    return doc


# --------------------------------------------------------------------------- item 2: one-key F9 loop
def test_reversible_deploy_skips_the_confirm_by_default(app, tmp_path, monkeypatch):
    """A reversible test-slot deploy must NOT pop the modal by default (F9 = one keystroke); the confirm
    opts back IN via prefs.confirm_reversible_deploys."""
    from ff9mapkit import prefs
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")     # isolate prefs from the dev's
    doc = _doc(app)
    if not doc.has_tools:
        pytest.skip("no dev deploy tools in this checkout")
    p = tmp_path / "F.field.toml"
    p.write_text('[field]\nid = 4003\nname = "X"\narea = 11\n', encoding="utf-8")
    doc.path.setText(str(p))
    doc.rb_test.setChecked(True)
    confirmed = []
    doc._confirm = lambda *a, **k: confirmed.append(1) or True
    doc._go_field(str(p))
    assert not confirmed, "a reversible test deploy popped the modal on the default (skip) setting"
    assert doc._calls, "the deploy still ran without the modal"
    prefs.set_confirm_reversible_deploys(True)                              # opt the modal back in
    doc._go_field(str(p))
    assert confirmed, "with the pref ON the reversible confirm must fire again"


def test_point_new_game_stops_before_asking_when_the_field_is_not_deployed(app, tmp_path):
    """The button took any number, asked "Point New Game straight at field N?" and wrote it: a black screen on New
    Game. It now says why not, and the job never starts."""
    game = tmp_path / "FF9"
    mod = game / "FF9CustomMap"
    mod.mkdir(parents=True)
    (mod / "DictionaryPatch.txt").write_text("FieldScene 4100 11 GRGR ROOM 4100\n", encoding="utf-8")
    doc = _doc(app)
    doc.game_mod = mod
    asked, warned = [], []
    doc._confirm = lambda title, text: asked.append(text) or True
    doc._warn = lambda title, text: warned.append(text)
    for typed, why in (("4101", "Field 4101 is not deployed"), ("16000", "the game's ending")):
        doc.newgame_id.setText(typed)
        doc.on_set_newgame()
        assert why in warned[-1] and not asked and not doc._calls
    doc.newgame_id.setText("4100")
    doc.on_set_newgame()
    assert asked and doc._calls and "4100" in doc._calls[-1][0]


def test_install_to_game_keeps_its_confirm(app, tmp_path, monkeypatch):
    """The one-key skip is for REVERSIBLE deploys only -- Install-to-game (a real write into the shipping
    folder) keeps its unconditional confirm regardless of the pref."""
    from ff9mapkit import config, prefs
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    # the install is a FAKE one under tmp_path (never the developer's game, scroll_out or backups/), and the
    # click must never take the snapshot itself -- that is the install job's first step (test_workspace_install_b6)
    mod = tmp_path / "game" / "FF9CustomMap"
    mod.mkdir(parents=True)
    monkeypatch.setattr(BD.jobs, "detect_game_mod", lambda repo_root=None: mod)
    monkeypatch.setattr(BD.jobs, "scroll_out_dir", lambda repo_root: tmp_path / "reverts")
    monkeypatch.setattr(config, "find_game_path", lambda *a, **k: mod.parent)
    monkeypatch.setattr(BD.jobs, "install_snapshot", lambda *a, **k: pytest.fail("the click took the snapshot"))
    doc = _doc(app)
    doc._revert_dirs = lambda: (tmp_path / "backups", tmp_path / "reverts")
    assert doc.game_mod == mod
    p = tmp_path / "F.field.toml"
    p.write_text('[field]\nid = 4100\nname = "X"\narea = 11\n', encoding="utf-8")
    doc.path.setText(str(p))
    doc.rb_game.setChecked(True)
    confirmed = []
    doc._confirm = lambda *a, **k: confirmed.append(1) or False              # decline -> nothing deploys
    doc._go_field(str(p))
    assert confirmed, "Install-to-game must always confirm (even with the reversible-skip pref default)"
    assert not doc._calls, "a declined install must not deploy"


# --------------------------------------------------------------------------- item 4: a campaign deploy and New Game
def _campaign_doc(app):
    doc = _doc(app)
    doc.kind = "campaign"
    doc.plan = SimpleNamespace(name="Demo",
                               members=[SimpleNamespace(new_id=4100), SimpleNamespace(new_id=4101)],
                               mod_folder="FF9CustomMap")
    doc.rb_camp_deploy.setChecked(True)
    return doc


@pytest.mark.parametrize("tools", [True, False])
@pytest.mark.parametrize("wire", [False, True])
def test_a_campaign_deploy_asks_once_and_says_what_becomes_of_new_game(app, tmp_path, monkeypatch, wire, tools):
    """Without the tick the deploy leaves New Game's entry where it is, so there is nothing to warn about and nothing to
    put back afterwards. It used to lose the entry: a dialog of its own offered a second job to restore it."""
    from ff9mapkit import newgame

    from .test_newgame import _opening
    doc = _campaign_doc(app)
    doc.has_tools = tools
    doc.game_mod = tmp_path / "FF9CustomMap"
    p = newgame.override_paths(doc.game_mod)[0]
    p.parent.mkdir(parents=True)
    p.write_bytes(_opening(4100))                                                  # New Game goes to the campaign now
    doc.wire_newgame.setChecked(wire)
    asked, answer = [], []
    monkeypatch.setattr(doc, "_confirm", lambda title, text: asked.append(text) or answer[-1])
    answer.append(False)
    doc._go_campaign("c.toml")
    assert len(asked) == 1 and not doc._calls, "a declined deploy must not run"
    assert ("New Game stays as it is." in asked[0]) is not wire and ("wires New Game" in asked[0]) is wire
    answer.append(True)
    doc._go_campaign("c.toml")
    assert len(asked) == 2 and len(doc._calls) == 1
    argv, kw = doc._calls[0]
    assert ("--no-warp" in argv) is not wire
    kw["on_finished"](0)
    assert len(doc._calls) == 1, "one job does it all"
    assert doc.newgame_status.text() == "New Game currently points at field 4100."


# --------------------------------------------------------------------------- item 4: status line
def test_newgame_status_line_reads_the_current_target(app, monkeypatch):
    doc = _doc(app)
    doc.game_mod = Path("X")                                   # force the reader to run offline
    monkeypatch.setattr(BD.jobs, "newgame_entries", lambda game: [("FF9CustomMap", 4100, True)])
    doc._refresh_newgame_status()
    assert doc.newgame_status.text() == "New Game currently points at field 4100."     # docsite harvests this line
    monkeypatch.setattr(BD.jobs, "newgame_entries", lambda game: [])
    doc._refresh_newgame_status()
    assert "stock opening" in doc.newgame_status.text().lower()


# --------------------------------------------------------------------------- a journey: preview = the deploy set up here
def _journey_doc(app, *, stories=2):
    doc = _doc(app)
    doc.kind = "journey"
    doc.manifest = SimpleNamespace(hub={"name": "home"}, journeys=[object()] * stories)
    doc._update_journey_hint()
    return doc


def test_the_preview_is_of_the_deploy_that_is_set_up(app):
    """It printed the steps of a folder per campaign whatever was ticked: for two campaigns that share a mod folder,
    commands that each replace it."""
    doc = _journey_doc(app)
    assert doc.rb_jour_preview.isChecked() and doc.cb_single_folder.isEnabled() and doc.ng_group.isEnabled()
    doc.cb_single_folder.setChecked(True)
    doc.rb_ng_hub.setChecked(True)
    doc._go_journey("j.toml")
    argv = doc._calls[0][0]
    assert argv[-4:] == ["j.toml", "--single-folder", "--newgame", "hub"] and "--apply" not in argv
    doc.rb_jour_links.setChecked(True)                        # neither says anything about the links alone
    assert not doc.cb_single_folder.isEnabled() and not doc.ng_group.isEnabled()


def test_a_journey_deploy_names_the_top_of_the_list_and_nothing_to_remove(app, monkeypatch):
    doc = _journey_doc(app)
    doc.rb_jour_apply.setChecked(True)
    doc.cb_single_folder.setChecked(True)
    asked = []
    monkeypatch.setattr(doc, "_confirm", lambda title, text: asked.append(text) or True)
    doc._go_journey("j.toml")
    assert "New Game stays as it is. Reach the hub via ~ → Warp." in asked[0]
    assert "put that folder at the top of the game's mod list, leave the rest of the list as it is" in asked[0]
    argv, kw = doc._calls[0]
    assert argv[-2:] == ["--apply", "--single-folder"] and "that folder at the top" in kw["ok_next"]
    assert "remove" not in (asked[0] + kw["ok_next"]).lower()
