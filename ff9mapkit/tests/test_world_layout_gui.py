"""The World tab's two folder-wide verbs that tutorial 16 sent to the command line:

* **Deploy a world layout…** -- ``world-fuse`` of a ``[[placement]]`` layout: from the empty state (no world folder
  yet, the tab could only say "deploy one, then rescan") and from the recipe bar's Open… (which refused a layout).
  A dry run first, the deploy only when it passes and the author says yes; cells already holding overrides are
  asked about and passed ``--allow-overwrite``.
* **Redraw world map** -- ``world-minimap`` of the shown folder, the Edit the map menu's last item.

The jobs are a scripted runner (the verbs' own behaviour is fenced in their own tests); the deploy step lands a
real block, so the scan that follows finds a world.
"""
from __future__ import annotations

import os

import pytest

from tests.test_world_blank import WORLD, _install, _land

_LAYOUT = '[[placement]]\ncell = [19, 18]\ndonor = [5, 15]\nsize = [1, 1]\n'
_RECIPE = '[[island]]\nstep = 1\nat = [344, -1152]\nradius = 46\n'


@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6", reason="GUI extra not installed")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class Scripted:
    """A job runner answering each start with the next scripted ``(code, text)``; a passing non-dry-run world-fuse
    lands a block (what the deploy writes), so the scan after it finds a world."""

    def __init__(self, replies, game=None):
        self.replies, self.game, self.argvs = list(replies), game, []

    def start(self, argv, cwd, done):
        argv = [str(a) for a in argv]
        self.argvs.append(argv)
        code, text = self.replies.pop(0)
        if code == 0 and "world-fuse" in argv and "--dry-run" not in argv and self.game is not None:
            _land(self.game, WORLD, 1)
        done(code, text)

    def kill(self):
        pass

    def busy(self):
        return False


def _doc(app, game, tmp_path, runner, *, ask=lambda t, x: True, minimap=None):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worlddoc import WorldDoc
    told, asked = [], []

    def _ask(title, text):
        asked.append(title)
        return ask(title, text)
    doc = WorldDoc(pick_palette("dark"), game_path_fn=lambda: game, drafts_root=tmp_path / "drafts",
                   layout_runner=runner, layout_ask=_ask, layout_tell=lambda ok, t, x: told.append((ok, t, x)),
                   minimap_runner=minimap)
    doc.t_told, doc.t_asked = told, asked
    return doc


def _layout(tmp_path, text=_LAYOUT, name="continent.toml"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def _tail(argv):
    return argv[argv.index("world-fuse"):]


def test_the_empty_state_offers_the_layout_deploy(app, tmp_path):
    from PySide6.QtWidgets import QPushButton
    game = _install(tmp_path)
    doc = _doc(app, game, tmp_path, Scripted([]))
    doc.refresh(sync=True)
    assert doc._guide_state[0] == "notrees"
    labels = [b.text() for b in doc._guide_page.findChildren(QPushButton)]
    assert "Deploy a world layout…" in labels and "Rescan" in labels


def test_a_layout_deploys_from_nothing_after_its_dry_run(app, tmp_path):
    """Tutorial 16 step 1, in the tab: no world folder yet -> check -> yes -> written -> the tab shows it."""
    game = _install(tmp_path)
    run = Scripted([(0, "placement #1: ok\nall gates pass"), (0, "deployed")], game=game)
    doc = _doc(app, game, tmp_path, run)
    doc.refresh(sync=True)
    lay = _layout(tmp_path)
    doc.deploy_layout(lay, sync=True)
    assert [_tail(a) for a in run.argvs] == [
        ["world-fuse", str(lay), "--mod-folder", WORLD, "--dry-run"],
        ["world-fuse", str(lay), "--mod-folder", WORLD]]
    assert run.argvs[0][3:5] == ["--game", str(game)]
    assert doc.t_asked == ["Deploy the world layout?"] and doc.t_told == []
    assert doc._census is not None and doc._census.root == game / WORLD and doc._census.cells
    assert doc.summary_lbl.text().startswith(f"Deployed continent.toml into {WORLD}")
    assert "Redraw world map" in doc.summary_lbl.text()
    assert not doc._layout_running


def test_cells_already_overridden_are_asked_about_then_allowed(app, tmp_path):
    game = _install(tmp_path)
    run = Scripted([(2, "placement #1: target cells hold overrides; pass --allow-overwrite to redeploy"),
                    (0, "all gates pass"), (0, "deployed")], game=game)
    doc = _doc(app, game, tmp_path, run)
    doc.refresh(sync=True)
    lay = _layout(tmp_path)
    doc.deploy_layout(lay, sync=True)
    flags = [{f for f in ("--dry-run", "--allow-overwrite") if f in a} for a in run.argvs]
    assert flags == [{"--dry-run"}, {"--dry-run", "--allow-overwrite"}, {"--allow-overwrite"}]
    assert doc.t_asked == ["Deploy over the existing overrides?", "Deploy the world layout?"]


@pytest.mark.parametrize("answer_at", [0, 1], ids=["overwrite-declined", "deploy-declined"])
def test_a_declined_deploy_writes_nothing_and_the_guide_comes_back(app, tmp_path, answer_at):
    game = _install(tmp_path)
    replies = ([(2, "pass --allow-overwrite to redeploy")] if answer_at == 0 else [(0, "all gates pass")])
    run = Scripted(replies, game=game)
    doc = _doc(app, game, tmp_path, run, ask=lambda t, x: False)
    doc.refresh(sync=True)
    doc.deploy_layout(_layout(tmp_path), sync=True)
    assert all("--dry-run" in a for a in run.argvs), "nothing but checks ran"
    assert doc._census is None and doc._guide_state[0] == "notrees"
    assert not doc._layout_running


def test_a_failed_check_is_said_with_its_verdicts(app, tmp_path):
    game = _install(tmp_path)
    run = Scripted([(2, "placement #1: REFUSED -- the donor block is not land")], game=game)
    doc = _doc(app, game, tmp_path, run)
    doc.refresh(sync=True)
    doc.deploy_layout(_layout(tmp_path), sync=True)
    assert len(run.argvs) == 1 and doc.t_asked == []
    ((ok, title, text),) = doc.t_told
    assert not ok and title == "The layout failed its check" and "REFUSED" in text
    assert doc._guide_state[0] == "notrees"


def test_an_editor_recipe_is_not_a_layout(app, tmp_path):
    game = _install(tmp_path)
    run = Scripted([])
    doc = _doc(app, game, tmp_path, run)
    doc.refresh(sync=True)
    doc.deploy_layout(_layout(tmp_path, _RECIPE, "recipe.toml"), sync=True)
    assert run.argvs == []
    ((ok, title, text),) = doc.t_told
    assert not ok and title == "Not a world layout" and "recipe bar's Open" in text


def test_the_recipe_bar_open_hands_a_layout_to_the_deploy(app, tmp_path):
    """The bar refused a [[placement]] layout ("compose it with world-fuse") -- a dead end in the GUI. It now
    deploys it into the shown folder, the draft untouched."""
    from ff9mapkit.world import recipe as RC
    game = _install(tmp_path)
    _land(game, WORLD, 1)
    run = Scripted([(0, "all gates pass"), (0, "deployed")], game=game)
    doc = _doc(app, game, tmp_path, run)
    doc.refresh(sync=True)
    doc.set_view_mode("3d", sync=True)
    lay = _layout(tmp_path)
    doc._recipe._open_path_fn = lambda: str(lay)
    doc._recipe.open_recipe()
    assert [_tail(a)[-1] for a in run.argvs] == ["--dry-run", WORLD]
    assert RC.is_layout(_LAYOUT) and not RC.is_layout(_RECIPE) and not RC.is_layout("= broken")


def test_redraw_world_map_runs_world_minimap_on_the_shown_folder(app, tmp_path):
    game = _install(tmp_path)
    _land(game, WORLD, 1)
    mm = Scripted([(0, "world map composited")])
    doc = _doc(app, game, tmp_path, Scripted([]), minimap=mm)
    doc.refresh(sync=True)
    doc.set_view_mode("3d", sync=True)
    # the Edit the map menu's last item, NOT a bar button: as one it raised the window floor 1225 -> 1439px at 150%
    acts = [a for a in doc.tools_btn.menu().actions() if not a.isSeparator()]
    assert acts[-1] is doc.minimap_act and doc.minimap_act.text() == "Redraw world map"
    assert doc.minimap_act not in doc.tool_actions.values(), "not a card: the blank-world gating reads tool_actions"
    assert not doc.tools_btn.isHidden() and doc.minimap_act.isEnabled()
    doc.minimap_act.trigger()
    (argv,) = mm.argvs
    assert argv[3:] == ["--game", str(game), "world-minimap", "--mod-folder", WORLD]
    assert doc.summary_lbl.text().startswith(f"Redrew the in-game world map from {WORLD}")
    assert doc.minimap_act.isEnabled()


def test_redraw_world_map_refuses_a_blank_world(app, tmp_path, monkeypatch):
    from ff9mapkit.world import blankworld as BW
    monkeypatch.setattr(BW, "_template", lambda game, dispatchers=None: {"us": b"x", "jp": b"y"})
    game = _install(tmp_path)
    _land(game, WORLD, 1)
    BW.make(game, WORLD)
    mm = Scripted([])
    doc = _doc(app, game, tmp_path, Scripted([]), minimap=mm)
    doc.refresh(sync=True, folder=(game / WORLD, 9))
    doc.redraw_minimap()
    assert mm.argvs == [] and doc.summary_lbl.text().startswith("Not redrawn")
