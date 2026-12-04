"""Prefabs on a blank world (editor rung C34): ``world-prefab --target-disc 9`` places a catalog prefab in a blank
world's namespace, held to the same identity (every site of a blank world is clean: the full fingerprint), its clear
window read on that disc only, with no disc-4 copy; the World tab's Add a prefab card writes it in one call, and Save
the draft as a prefab saves from a blank world's draft. Found on the way and fenced here: a blank world's recipe
replayed a Carry a coast row into Disc1 (the fuse runner dropped the target disc), and a sink or morph row would have.

Hermetic but the last test: the runners and the card are scripted. The last runs ``place`` on real bytes into a scratch
folder's Disc9 (install-gated): an island prefab and a carried-coast prefab at turn 0, and a turned one."""
from __future__ import annotations

import os
import warnings
from pathlib import Path

import numpy as np
import pytest

from ff9mapkit import cli
from ff9mapkit.world import blankworld as BW
from ff9mapkit.world import draft as D
from ff9mapkit.world import fuse as FU
from ff9mapkit.world import mesh as M
from ff9mapkit.world import prefab as PF
from ff9mapkit.world import prefabedit as PE

from .test_world_interior import GRASS, _MAIN_U, _bm
from .test_worldcoast import REAL_GAME, _pin  # noqa: F401  (the autouse install guard; the install resolved first)
from .test_worldprefab import CATALOG, FOOT

WORLD = "FF9CustomMap-world"
INI = '[Mod]\nFolderNames = "FF9CustomMap", "FF9CustomMap-world"\n'


@pytest.fixture(autouse=True)
def _template(monkeypatch):
    monkeypatch.setattr(BW, "_template", lambda game, dispatchers=None: {"us": b"WORLD11 us", "jp": b"WORLD11 jp"})


@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6", reason="GUI extra not installed")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture
def catalog(tmp_path):
    p = tmp_path / "prefabs.toml"
    p.write_text(CATALOG, encoding="utf-8")
    return p


def _game(tmp_path) -> Path:
    g = tmp_path / "game"
    g.mkdir(parents=True, exist_ok=True)
    (g / "Memoria.ini").write_text(INI, encoding="utf-8")
    for f in ("FF9CustomMap", WORLD):
        (g / f).mkdir(exist_ok=True)
    return g


def _ground(game, folder, disc, bx=0, by=0):
    M.deploy_override(_bm([(((0, 3.0, 0), (4, 3.0, 0), (0, 3.0, -4)), GRASS, _MAIN_U)],
                          name=f"Block[{bx}][{by}] Terrain", x=bx, y=by),
                      mod_folder=folder, game=game, part="Terrain", disc=disc)


# ---------------------------------------------------------------- a blank world's recipe stays in its world
def test_a_blank_world_s_recipe_carries_a_coast_into_its_own_namespace(monkeypatch, tmp_path):
    """The [[transplant]] row (the Carry a coast card's) replays with --target-disc 9 --all-sea-target: it had dropped
    both, so the recipe bar's replay of a blank world's carry wrote Disc1, the game's own world."""
    seen = []
    monkeypatch.setattr(cli, "_cmd_world_transplant", lambda ns: seen.append(ns) or 0)
    game = _game(tmp_path)
    row = {"cell": [16, 10], "donor": [7, 17], "rot": 0}
    out = FU.compose_layout(WORLD, {"transplant": [row]}, game=game, target_disc=9, all_sea_target=True,
                            dry_run=True)
    assert out["clean"], out["gates"]
    (ns,) = seen
    assert ns.target_disc == 9 and ns.all_sea_target and ns.cell == "16,10"
    FU.compose_layout(WORLD, {"transplant": [row]}, game=game, dry_run=True)    # the game's own world: unchanged
    assert seen[1].target_disc is None and not seen[1].all_sea_target


@pytest.mark.parametrize("table,row", [("sink", {"at": [100.0, -100.0]}),
                                       ("morph", {"cell": [3, 8], "verb": "cliff-bump",
                                                  "window": [[0, 0], [10, -10]], "depth": 1.0})])
def test_a_blank_world_s_recipe_refuses_what_acts_on_the_game_s_own_world(monkeypatch, tmp_path, table, row):
    called = []
    monkeypatch.setattr(cli, "_cmd_world_transplant", lambda ns: called.append(ns) or 0)
    from ff9mapkit.world import transplant as TR
    monkeypatch.setattr(TR, "sink", lambda *a, **k: called.append(k) or {"clean": True})
    out = FU.compose_layout(WORLD, {table: [row]}, game=_game(tmp_path), target_disc=9, all_sea_target=True,
                            dry_run=True)
    assert not out["clean"] and not called
    assert "the game's own" in str(out["gates"])


def test_a_blank_world_s_prefab_row_places_into_its_namespace(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(PF, "place", lambda name, cell, folder, **kw: seen.append((name, cell, kw)) or {})
    game = _game(tmp_path)
    row = {"name": "isle", "cell": [12, 10]}
    assert FU.compose_layout(WORLD, {"prefab": [row]}, game=game, target_disc=9, all_sea_target=True)["clean"]
    assert FU.compose_layout(WORLD, {"prefab": [row]}, game=game)["clean"]
    assert [kw["target_disc"] for _n, _c, kw in seen] == [9, None]
    out = FU.compose_layout(WORLD, {"prefab": [row]}, game=game, target_disc=4)
    assert not out["clean"] and len(seen) == 2 and "blank world" in str(out["gates"])


# ---------------------------------------------------------------- the clear window, per world
def test_a_blank_world_s_window_reads_its_own_disc(tmp_path, catalog):
    game = _game(tmp_path)
    p = PF.get("isle", catalog)
    _ground(game, WORLD, 1, 12, 10)                          # the game's own world's edit under the footprint
    assert PF.window_blockers(p, (12, 10), game / WORLD)["target"] == {(12, 10)}
    assert PF.window_blockers(p, (12, 10), game / WORLD, discs=(9,))["target"] == set()
    _ground(game, WORLD, 9, 13, 11)                          # the blank world's own land beside it
    _ground(game, "FF9CustomMap", 9, 11, 9)                  # and another folder's, in the stack
    _ground(game, "FF9CustomMap", 1, 13, 9)                  # (its edit of the game's own world: not this world)
    got = PF.window_blockers(p, (12, 10), game / WORLD, stack=[game / "FF9CustomMap"], discs=(9,))
    assert got["target"] == {(13, 11)} and got["stack"] == {"FF9CustomMap": {(11, 9)}}


# ---------------------------------------------------------------- the card and Save, on a blank world
def test_the_prefab_card_places_on_a_blank_world_s_open_sea_in_one_call(app, tmp_path, catalog):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worldprefab import PrefabTool
    from ff9mapkit.workspace.worldview3d import WorldView3DPanel
    from .test_worldforest import Scripted

    def answer(kind, argv):
        cell = [int(v) for v in argv[argv.index("--cell") + 1].split(",")]
        return {"ok": True, "dry_run": kind == "check", "refused": None, "disc": 9,
                "identity": "clean site: the full fingerprint (blank world, disc 9: no stock land near any site)",
                "blocks": [[cell[0] + dx, cell[1] + dy] for dx, dy in FOOT], "center": [672.0, -608.0],
                "written_fingerprint": "f" * 64, "written_disc4": "none: a blank world (disc 9)"}
    run = Scripted(answer)
    game = _game(tmp_path)
    _ground(game, WORLD, 1, 0, 0)
    _ground(game, "FF9CustomMap", 9, 14, 9)                  # the stack's land in a blank world
    _ground(game, "FF9CustomMap", 1, 9, 9)                   # the stack's edit of the game's own world
    land = np.array([[[10.0, 3.2, -10.0], [20.0, 3.2, -10.0], [10.0, 3.2, -20.0]]])
    state = {"disc": 9}
    tool = PrefabTool(pick_palette("dark"), WorldView3DPanel(pick_palette("dark")), game_fn=lambda: game,
                      source_fn=lambda: game / WORLD, runner=run, drafts_root=tmp_path / "drafts", sync=True,
                      stack_fn=lambda: [game / "FF9CustomMap"], ghost_fn=lambda p: land,
                      ocean_fn=lambda: {(10, 9)}, catalog=catalog, disc_fn=lambda: state["disc"])
    tool.open_tool()
    tool.place(64 * 10 + 40.0, -64 * 9 - 20.0)               # (10,9): the game's own land, a blank world's sea
    assert tool.cell() == (10, 9) and "real land" not in tool.verdict_lbl.text()
    tool._timer.stop()
    tool._check()
    (argv,) = run.argvs
    assert tool.draft().name == f"{WORLD}.disc9.draft"
    assert argv[-2:] == ["--target-disc", "9"]
    assert argv[5:-2] == PE.command(tool.draft(), "isle", (10, 9), dry_run=True, report=argv[argv.index("--report-json")
                                                                                             + 1])
    assert "Passes" in tool.verdict_lbl.text()
    tool.accept_btn.click()
    assert len(run.argvs) == 2 and run.argvs[1][-2:] == ["--target-disc", "9"]
    assert D.recipe_rows(tool.draft()) == [{"table": "prefab", "name": "isle", "cell": [10, 9]}]
    tool.place(64 * 13 + 40.0, -64 * 9 - 20.0)               # (13,9): the stack's blank-world land in its ring
    assert "already holds an edit in FF9CustomMap." in tool.verdict_lbl.text() and len(run.argvs) == 2
    state["disc"] = 1                                        # the game's own world: its land refuses again
    tool.world_changed()
    tool.place(64 * 10 + 40.0, -64 * 9 - 20.0)
    assert "real land" in tool.verdict_lbl.text()


def test_save_as_prefab_is_offered_on_a_blank_world_and_reads_its_draft(app, monkeypatch, tmp_path):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worlddoc import WorldDoc
    from .test_world_prefab_save import ISLE, PEAK
    from .test_worldforest import Scripted
    game = _game(tmp_path)
    _ground(game, WORLD, 1)
    BW.make(game, WORLD)
    doc = WorldDoc(pick_palette("dark"), game_path_fn=lambda: game, drafts_root=tmp_path / "drafts")
    doc.refresh(sync=True, folder=(game / WORLD, 9))
    doc.set_view_mode("3d", sync=True)
    act = doc.tool_actions["save_prefab"]
    assert act.isEnabled() and doc.tool_actions["prefab"].isEnabled()
    d = D.ensure_draft(game / WORLD, game=game, root=tmp_path / "drafts", disc=9)
    for r in ({k: v for k, v in ISLE.items() if k not in ("step", "prefab_frame")},
              {k: v for k, v in PEAK.items() if k != "step"}):
        D.begin_step(d, [(0, 0)])
        D.commit_step(d, r, r["table"])
    doc._recipe.refresh()
    doc._prefab_save_ask = lambda parent, steps, taken: {"name": "blank-isle", "picked": [0, 1], "note": "",
                                                        "turns": False}
    run = Scripted(lambda kind, argv: {"ok": True, "refused": None, "name": "blank-isle", "footprint": FOOT,
                                       "turns": [0]})
    doc._prefab_save_runner = run
    doc._prefab_save_tell = lambda ok, title, text: None
    argv = doc.open_save_prefab()
    assert argv[argv.index("--from") + 1] == str(d) and d.name == f"{WORLD}.disc9.draft"
    assert act.isEnabled()                                   # (re-enabled on a blank world once the save ends)


# ---------------------------------------------------------------- place, on real bytes
def test_place_puts_the_catalog_s_land_into_a_blank_world_on_real_bytes(tmp_path):
    """An island prefab and a carried-coast prefab at turn 0, and a turned one, placed into a scratch folder's Disc9:
    the identity is the full fingerprint, the written land is the staged land, and nothing lands outside Disc9."""
    if REAL_GAME is None:
        warnings.warn("prefabs on a blank world went unchecked on real bytes: no FF9 install + UnityPy.", UserWarning)
        pytest.skip("needs the FF9 install + UnityPy")
    cases = (("desert-scrub-isle", (12, 10), 0), ("terminus-pair", (3, 2), 0), ("terminus-pair", (8, 3), 90))
    for k, (name, cell, turn) in enumerate(cases):
        folder = tmp_path / f"blank{k}"
        folder.mkdir()
        rep = PF.place(name, cell, str(folder), game=REAL_GAME, stack=(), turn=turn, target_disc=9,
                       log=lambda *a: None)
        assert rep["disc"] == 9 and rep["identity"].startswith("clean site") and "blank world" in rep["identity"]
        assert rep["written_fingerprint"] == rep["staged"] and rep["written_disc4"].startswith("none")
        files = [p for p in folder.rglob("*") if p.is_file() and p.suffix in (".ff9mesh", ".txt")]
        assert files and all("Disc9" in p.parts for p in files), (name, [str(p) for p in files][:4])
        if not turn:
            assert rep["staged"] == PF.get(name)["fingerprint"]
