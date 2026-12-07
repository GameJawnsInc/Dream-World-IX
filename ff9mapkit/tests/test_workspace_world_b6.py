"""World-tab GUI fixes, batch 6 (``world/draft.py``, ``workspace/worldforest.py``, ``worldrecipe.py``, ``worldscan.py``,
``worlddoc.py`` and the shell's undo routing): a discard never drops a standing promote's undo unsaid, a discard the
disk refuses is said in the card, the recipe's Save is atomic and says a refusal, naming a landmass never wipes the
other names, and Ctrl+Z / Ctrl+Shift+Z on the World tab walk the recipe, never another tab's field edit.

Hermetic: every install and draft is a tmp tree (``_pin`` and ``_no_real_install`` close the real-install
fall-through), the disc-4 mirror is the fake one, every job is a scripted or in-process runner, the stock context is a
seam, and the Workspace's prefs are a tmp file. Offscreen: behaviour and data only, no geometry claim."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6", reason="GUI extra not installed")

from ff9mapkit.editor.theme import pick_palette                         # noqa: E402
from ff9mapkit.world import draft as D                                  # noqa: E402
from ff9mapkit.world import recipe as RC                                # noqa: E402

from .test_world_forestedit import _fake_mirror, _no_real_install  # noqa: E402,F401  (autouse: no real install)
from .test_worldcoast import _pin  # noqa: E402,F401  (autouse: the install guard)
from .test_worldforest import PromoteToo, _settle, _tool                # noqa: E402
from .test_worldrecipe import T00, T10, InProcess, _draft, _step        # noqa: E402

PAL = pick_palette("dark")


@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _bar(game, src, tmp_path, **kw):
    from ff9mapkit.workspace.worldrecipe import RecipeBar
    return RecipeBar(PAL, game_fn=lambda: game, source_fn=lambda: src, runner=InProcess(),
                     drafts_root=tmp_path / "drafts", **kw)


def _promoted_draft(monkeypatch, tmp_path):
    """A draft of Src whose one step is in the game: its promote stands, its undo (the snapshot) in the draft."""
    _fake_mirror(monkeypatch)
    game, src, d = _draft(tmp_path)
    _step(d, [(0, 0)], {T00: b"forest"}, "forest one")
    D.promote(d, game=game, log=lambda *a: None)
    rec = D.last_promote(d)
    assert rec is not None and (Path(rec["record"]) / "before").is_dir()
    return game, src, d


# ---------------------------------------------------------------- F1: a standing promote's undo is never dropped unsaid
def test_a_draft_whose_promote_stands_is_discarded_only_with_force(monkeypatch, tmp_path):
    """The draft holds promotes/<stamp>/before, the only copy of the live files the promote replaced: Revert promote
    reads it. A discard that is not told so refuses, whole: no caller can drop it silently."""
    game, _src, d = _promoted_draft(monkeypatch, tmp_path)
    with pytest.raises(ValueError, match="undo of its promote"):
        D.discard(d, root=tmp_path / "drafts")
    assert D.is_draft(d) and D.last_promote(d) is not None             # untouched, its undo with it
    D.revert(d, game=game, log=lambda *a: None)                         # reverted: nothing left to lose
    D.discard(d, root=tmp_path / "drafts")
    assert not d.exists()
    _g2, _s2, d2 = _promoted_draft(monkeypatch, tmp_path / "again")
    D.discard(d2, root=tmp_path / "again" / "drafts", force=True)       # told: it goes
    assert not d2.exists()


def test_the_card_s_discard_names_the_promote_s_undo_and_only_then_forces_it(app, monkeypatch, tmp_path):
    """Accept, Promote, then Discard draft: the prompt said "The install is not touched" and deleted Revert promote's
    snapshot with the draft."""
    _fake_mirror(monkeypatch)
    asked, answer = [], {"v": True}
    tool, _p, changed = _tool(app, tmp_path, PromoteToo(), ask=lambda t, text: asked.append((t, text)) or answer["v"])
    tool.place(26.0, -26.0, 3.2)
    _settle(tool)
    tool.accept_btn.click()
    draft = tool.draft()
    (draft / "FF9_Data/WorldMap/Disc1/0_1/r0/Block[0][0] Terrain.ff9mesh").write_bytes(b"the forest")
    tool._refresh_draft_label()
    tool.promote_btn.click()
    assert D.last_promote(draft) is not None and not tool.revert_btn.isHidden()
    answer["v"] = False
    tool.discard_btn.click()
    title, text = asked[-1]
    assert title == "Discard the draft?"
    assert "Revert promote will no longer be possible" in text and "keeps what was promoted" in text, text
    assert "install is not touched" not in text, "the prompt still says nothing is lost"
    assert D.is_draft(draft) and D.last_promote(draft) is not None      # No: nothing moved
    answer["v"] = True
    tool.discard_btn.click()
    assert not draft.exists() and changed[-1] is None


def test_without_a_promote_the_card_s_prompt_is_as_it_was(app, tmp_path):
    asked = []
    tool, _p, _c = _tool(app, tmp_path, ask=lambda t, text: asked.append(text) or True)
    tool.place(26.0, -26.0, 3.2)
    _settle(tool)
    draft = tool.draft()
    tool.discard_btn.click()
    assert asked[-1].endswith("The install is not touched.") and not draft.exists()


def test_opening_a_recipe_over_a_promoted_draft_names_the_promote_s_undo(app, monkeypatch, tmp_path):
    """RecipeBar's Open... replaces the draft (D.discard on its worker): over a standing promote it asked "the
    install is not touched" and took Revert promote's snapshot with it."""
    game, src, d = _promoted_draft(monkeypatch, tmp_path)
    saved = tmp_path / "one.toml"
    saved.write_text(RC.dumps([{"table": "forest", "center": [26.0, -26.0], "donor": "15,15"}]), encoding="utf-8")
    asked, answer = [], {"v": False}
    bar = _bar(game, src, tmp_path, open_path_fn=lambda: str(saved),
               ask=lambda t, text: asked.append(text) or answer["v"])
    bar.open_btn.click()
    assert asked and "Revert promote will no longer be possible" in asked[-1], asked
    assert "install is not touched" not in asked[-1]
    assert D.is_draft(d) and D.last_promote(d) is not None and not bar.holding()
    calls, real = [], D.discard
    monkeypatch.setattr(D, "discard", lambda dd, **k: calls.append(k) or real(dd, **k))
    monkeypatch.setattr(D, "ensure_draft", lambda *a, **k: (_ for _ in ()).throw(ValueError("stopped here")))
    answer["v"] = True
    bar.open_btn.click()                                                 # yes: the draft goes, its undo with it
    assert calls and calls[-1].get("force") is True and not d.exists()


def test_a_held_draft_s_discard_names_a_standing_promote_s_undo(app, monkeypatch, tmp_path):
    """Discard draft on a held edit (its cancel refused): an earlier promote still stands, so its undo goes with the
    draft -- said, then forced. Unforced, the discard refused and the held bar could never be let go."""
    game, src, d = _promoted_draft(monkeypatch, tmp_path)
    _step(d, [(1, 0)], {T10: b"mountain"}, "mountain two")              # after the game's step
    asked = []
    bar = _bar(game, src, tmp_path, ask=lambda t, text: asked.append(text) or True)
    D.begin_edit(d, 1)                                                   # its edit, open ...
    bar._hold_stuck(d, ValueError("a file of the draft changed"))        # ... and its cancel refused: held
    assert bar.holding() and not bar.discard_btn.isHidden()
    bar.discard_btn.click()
    assert "Revert promote will no longer be possible" in asked[-1] and "install is not touched" not in asked[-1]
    assert not d.exists() and not bar.holding()
    assert "undo of its promote" in bar.status_lbl.text(), bar.status_lbl.text()


# ---------------------------------------------------------------- F2: a discard the disk refuses is said
def test_a_discard_the_disk_refuses_is_said_in_the_card(app, monkeypatch, tmp_path):
    """A file of the draft held open past _retry's wait: the PermissionError left the slot, unseen under pythonw."""
    tool, _p, changed = _tool(app, tmp_path, ask=lambda *a: True)
    tool.place(26.0, -26.0, 3.2)
    _settle(tool)
    draft = tool.draft()
    seen = len(changed)

    def held(fn, **_k):
        raise PermissionError(13, "The process cannot access the file", str(draft))
    monkeypatch.setattr(D, "_retry", held)
    tool.discard_btn.click()
    text = tool.verdict_lbl.text()
    assert tool.verdict_lbl.property("state") == "error" and "Not discarded" in text, text
    assert "open in another program" in text and "as it was" in text
    assert D.is_draft(draft) and len(changed) == seen                    # nothing moved, no one told it did


# ---------------------------------------------------------------- F3: Save is whole or nothing, and says a refusal
def test_a_recipe_save_the_disk_refuses_is_said_and_writes_nothing(app, monkeypatch, tmp_path):
    game, src, d = _draft(tmp_path)
    _step(d, [(0, 0)], {T00: b"forest"}, "forest one")
    target = tmp_path / "out.toml"
    target.write_text("the recipe saved before\n", encoding="utf-8")
    bar = _bar(game, src, tmp_path, save_path_fn=lambda default: str(target))

    def refused(*_a, **_k):                                              # the file held by another program
        raise PermissionError(13, "Access is denied", str(target))
    monkeypatch.setattr(os, "replace", refused)
    bar.save_btn.click()
    assert bar.status_lbl.property("state") == "error" and "Not saved" in bar.status_lbl.text()
    assert target.read_text(encoding="utf-8") == "the recipe saved before\n", "a half-written recipe"
    assert [p.name for p in tmp_path.glob("out.toml*")] == ["out.toml"]  # no .tmp left behind
    monkeypatch.undo()
    bar.save_btn.click()
    assert "Saved the recipe" in bar.status_lbl.text() and RC.loads(target.read_text(encoding="utf-8"))


def test_a_recipe_save_into_a_missing_folder_is_said(app, tmp_path):
    game, src, d = _draft(tmp_path)
    _step(d, [(0, 0)], {T00: b"forest"}, "forest one")
    target = tmp_path / "no such folder" / "r.toml"
    bar = _bar(game, src, tmp_path, save_path_fn=lambda default: str(target))
    bar.save_btn.click()
    assert bar.status_lbl.property("state") == "error" and "Not saved" in bar.status_lbl.text()
    assert not target.exists()


# ---------------------------------------------------------------- F4: naming a landmass never wipes the other names
def _named_tree(tmp_path, names):
    from .test_worldscan import _mesh_bytes, _put
    for bx, by in ((3, 17), (4, 17), (11, 19)):
        _put(tmp_path, bx, by, "Terrain.ff9mesh", _mesh_bytes())
    p = tmp_path / "atlas-names.json"
    p.write_text(json.dumps({"version": 1, "names": names}, indent=1), encoding="utf-8")
    return p


def test_naming_over_a_bad_entry_refuses_and_rewrites_nothing(tmp_path):
    """_load_names returned {} for one bad key, so the rewrite kept only the new name: every other name wiped."""
    from ff9mapkit.workspace import worldscan
    p = _named_tree(tmp_path, {"11,19": "Far Isle", "nonsense": "x", "3,17": "Twin Isles"})
    before = p.read_bytes()
    census = worldscan.scan_tree(tmp_path)
    assert census.names == {(11, 19): "Far Isle", (3, 17): "Twin Isles"}   # a scan skips only the bad entry
    with pytest.raises(ValueError, match="'nonsense'.*not changed"):
        worldscan.set_landmass_name(census, (4, 17), "Renamed")
    assert p.read_bytes() == before                                     # the file as it was, every name in it
    assert census.names == {(11, 19): "Far Isle", (3, 17): "Twin Isles"}


def test_a_name_the_disk_refuses_leaves_the_census_as_it_was(tmp_path, monkeypatch):
    """The census was mutated before the write: a refused write left a plate the file never held."""
    from ff9mapkit import fsutil
    from ff9mapkit.workspace import worldscan
    p = _named_tree(tmp_path, {"3,17": "Twin Isles"})
    census = worldscan.scan_tree(tmp_path)

    def refused(*_a, **_k):
        raise PermissionError(13, "Access is denied", str(p))
    monkeypatch.setattr(fsutil, "atomic_write_text", refused)
    with pytest.raises(OSError):
        worldscan.set_landmass_name(census, (4, 17), "Renamed")
    assert census.names == {(3, 17): "Twin Isles"}


def test_the_world_tab_says_a_name_it_could_not_save(app, tmp_path, monkeypatch):
    from ff9mapkit.workspace import worldscan
    from ff9mapkit.workspace.worlddoc import WorldDoc
    from .test_worlddoc import _fake_game
    monkeypatch.setattr(worldscan, "stock_context", lambda game, **_k: None)   # (no stock read, no cache written)
    game = _fake_game(tmp_path)
    names = game / "FF9CustomMap-world" / worldscan.NAMES_FILE
    names.write_text(json.dumps({"version": 1, "names": {"3,17": "Twin Isles", "1,2,3": "bad"}}), encoding="utf-8")
    before = names.read_bytes()
    doc = WorldDoc(PAL, game_path_fn=lambda explicit=None: game)
    doc.refresh(sync=True)
    doc._ask_name = lambda current: ("Renamed", True)                   # the modal seam
    doc._name_landmass((4, 17))                                          # (it raised out of the slot, unseen)
    assert doc.sel_parts.property("state") == "error"
    assert "The name was not saved" in doc.sel_parts.text() and "'1,2,3'" in doc.sel_parts.text()
    assert names.read_bytes() == before and doc._census.name_for((3, 17)) == "Twin Isles"
    doc.canvas.select((3, 17))                                           # the next selection: the red ends
    assert doc.sel_parts.property("state") == ""


# ---------------------------------------------------------------- F5: Ctrl+Z on the World tab walks the recipe
_M = "X"
_TOML = '[field]\nid = 30999\nname = "X"\narea = 11\n\n[camera]\nborrow = "c.bgx"\n'


@pytest.fixture
def win(app, tmp_path, monkeypatch):
    from ff9mapkit import prefs
    from ff9mapkit.workspace import shell
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    w = shell.Workspace(PAL)
    p = tmp_path / "X.field.toml"
    p.write_text(_TOML, encoding="utf-8")
    assert w.open_field(p)
    yield w
    w.hide()


def _world_over_a_field_edit(win, app, tmp_path, monkeypatch):
    """A committed field edit on the shell's stack, then the World tab -- scanned, in its 3D view -- on a draft of
    two recipe steps."""
    from ff9mapkit.workspace import worldscan
    monkeypatch.setattr(worldscan, "stock_context", lambda game, **_k: None)   # (no stock read, no cache written)
    win._checkpoint(_M, "seed", None)
    win._docs[_M].data["field"]["area"] = 12
    win._checkpoint(_M, "edit area", None)
    assert win._undo_stack
    game, src, d = _draft(tmp_path)
    _step(d, [(0, 0)], {T00: b"forest"}, "forest one")
    _step(d, [(1, 0)], {T10: b"mountain"}, "mountain two")
    doc = win.world_doc
    doc._game_path_fn = lambda explicit=None: game                       # the ctor seams, pinned on the shell's doc
    doc._drafts_root, doc._recipe_runner = tmp_path / "drafts", InProcess()
    win.show()
    win.tabs.setCurrentWidget(doc)
    doc.refresh(sync=True, folder=(src, 1))
    doc.set_view_mode("3d", sync=True)
    win.activateWindow()                                                 # (the GL panel's creation took it)
    bar = doc._recipe
    assert bar is not None and bar.isVisible() and bar.undo_btn.isEnabled()
    bar.undo_btn.setFocus()
    app.processEvents()
    assert win.isActiveWindow()
    return doc, bar, d


def _key(app, w, shift=False):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    mods = Qt.KeyboardModifier.ControlModifier | (Qt.KeyboardModifier.ShiftModifier if shift
                                                   else Qt.KeyboardModifier.NoModifier)
    QTest.keyClick(w, Qt.Key.Key_Z, mods)
    app.processEvents()


def test_ctrl_z_on_the_world_tab_undoes_the_recipe_not_another_tabs_edit(win, app, tmp_path, monkeypatch):
    """A REAL Ctrl+Z (through the window's shortcut map) on the World tab reverted the open field's last edit and
    jumped to the Editor, leaving the recipe's step in place (finding T26's class)."""
    doc, bar, d = _world_over_a_field_edit(win, app, tmp_path, monkeypatch)
    stack, redo = list(win._undo_stack), list(win._redo_stack)
    _key(app, bar.undo_btn)
    assert D.history(d)["cursor"] == 1, "the recipe's last step was not undone"
    assert win.tabs.currentWidget() is doc                               # on the tab the author is looking at
    assert win._undo_stack == stack and win._redo_stack == redo
    assert win._docs[_M].data["field"]["area"] == 12                    # the field edit is untouched
    _key(app, bar.undo_btn, shift=True)                                  # Ctrl+Shift+Z: the recipe's redo
    assert D.history(d)["cursor"] == 2 and win._undo_stack == stack and win._redo_stack == redo
    assert win.tabs.currentWidget() is doc


def test_with_nothing_to_undo_the_world_tab_does_nothing_and_says_why(win, app, tmp_path, monkeypatch):
    doc, bar, d = _world_over_a_field_edit(win, app, tmp_path, monkeypatch)
    stack = list(win._undo_stack)
    assert "recipe" in win.act_undo.toolTip().lower() and win.act_undo.isEnabled()
    assert "recipe" in win.act_redo.toolTip().lower()
    win.act_undo.trigger()
    win.act_undo.trigger()
    assert D.history(d)["cursor"] == 0
    win.act_undo.trigger()                                               # nothing left: never the field stack
    assert win._undo_stack == stack and win._docs[_M].data["field"]["area"] == 12
    assert win.tabs.currentWidget() is doc and win.statusBar().currentMessage() == "Nothing to undo."
    doc.set_view_mode("chart", sync=True)                                # the chart edits no draft: nothing
    win.act_redo.trigger()
    assert D.history(d)["cursor"] == 0 and win._undo_stack == stack and win.tabs.currentWidget() is doc
    win.tabs.setCurrentWidget(win.editor_page)                           # off World, the app-level labels
    assert win.act_undo.toolTip().startswith("Undo edit area")
