"""More cards on a blank world (editor rung C33): Add forest, Add mountain, Add a hill and Carry a coast write into the
blank world's namespace in ONE call (``--target-disc 9``; the carry ``--all-sea-target`` too, all of a blank world
being open ocean), every card reads its ground from the blank world itself, never the game's own world (the C31 read
stood the ghost on the other world's land, and once the blank world had a draft every card said "The island could not
be read"), and the World tab's menu offers them there and says why not the rest.

Hermetic but one: tmp installs and scripted runners, the island soups READ from the tmp folders (the read is what
changed). The last test runs the four verbs on real bytes, install-gated: an island minted into a scratch folder's
Disc9, then each verb's dry run with ``--target-disc 9`` passes every gate."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import warnings
from pathlib import Path

import numpy as np
import pytest

from ff9mapkit.world import blankworld as BW
from ff9mapkit.world import draft as D
from ff9mapkit.world import forestedit as FE
from ff9mapkit.world import hilledit as HE
from ff9mapkit.world import interior as IN
from ff9mapkit.world import mesh as M
from ff9mapkit.world import mountainedit as ME
from ff9mapkit.world import transplantedit as TE

from .test_world_interior import GRASS, ROCK, _MAIN_U, _bm, _patch_donor, _pyramid_donor
from .test_worldcoast import REAL_GAME, _pin  # noqa: F401  (the autouse install guard; the install resolved first)

WORLD = "FF9CustomMap-world"
INI = '[Mod]\nFolderNames = "FF9CustomMap", "FF9CustomMap-world"\n'
B9 = ["--target-disc", "9"]


@pytest.fixture(autouse=True)
def _template(monkeypatch):
    """The dispatcher a blank world copies, without the install."""
    monkeypatch.setattr(BW, "_template", lambda game, dispatchers=None: {"us": b"WORLD11 us", "jp": b"WORLD11 jp"})


@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6", reason="GUI extra not installed")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _game(tmp_path) -> Path:
    g = tmp_path / "game"
    g.mkdir(parents=True, exist_ok=True)
    (g / "Memoria.ini").write_text(INI, encoding="utf-8")
    for f in ("FF9CustomMap", WORLD):
        (g / f).mkdir(exist_ok=True)
    return g


def _grid(bx=0, by=0, y=3.2, coast=False):
    """One block of 13 x 13 cells of mains grass at ``y`` (block-local), at block ``(bx, by)``; ``coast`` adds the
    mountain bench's topo-58 tri in its far corner."""
    tris = []
    for i in range(13):
        for j in range(13):
            x0, x1, z0, z1 = i * 4.0, (i + 1) * 4.0, -j * 4.0, -(j + 1) * 4.0
            tris.append((((x0, y, z0), (x1, y, z0), (x0, y, z1)), GRASS, _MAIN_U))
            tris.append((((x1, y, z0), (x1, y, z1), (x0, y, z1)), GRASS, _MAIN_U))
    if coast:
        tris.append((((54.0, y, -54.0), (58.0, y, -54.0), (54.0, y, -58.0)), ROCK, 0.9))
    return _bm(tris, name=f"Block[{bx}][{by}] Terrain", x=bx, y=by)


def _ground(game, folder, disc, bx=0, by=0, **kw):
    M.deploy_override(_grid(bx, by, **kw), mod_folder=folder, game=game, part="Terrain", disc=disc)


def _card(cls, app, game, tmp_path, run=None, disc=9, **kw):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worldview3d import WorldView3DPanel
    from .test_worldforest import Scripted
    state = {"disc": disc}
    tool = cls(pick_palette("dark"), WorldView3DPanel(pick_palette("dark")), game_fn=lambda: game,
               source_fn=lambda: game / WORLD, runner=run or Scripted(), drafts_root=tmp_path / "drafts", sync=True,
               disc_fn=lambda: state["disc"], **kw)
    return tool, state


def _settle(tool):
    tool._timer.stop()
    tool._check()


# ---------------------------------------------------------------- the ground a card reads
def test_a_card_reads_the_blank_world_s_own_ground(app, tmp_path):
    """The island soup of a blank world is its own disc's: never the game's own world's land in the same folder, its
    draft (which holds Disc9 only) reads, and a blank world with no land yet is open sea, not a failure."""
    from ff9mapkit.workspace.worldhill import HillTool
    game = _game(tmp_path)
    _ground(game, WORLD, 1, 0, 0)                            # an edit of the game's own world
    _ground(game, WORLD, 9, 2, 1)                            # the island made in the blank world
    tool, state = _card(HillTool, app, game, tmp_path)
    assert tool._read_soup(game / WORLD).blocks == {(2, 1)}
    state["disc"] = 1
    assert tool._read_soup(game / WORLD).blocks == {(0, 0)}
    state["disc"] = 9
    d9 = D.ensure_draft(game / WORLD, game=game, root=tmp_path / "drafts", disc=9)
    assert tool.draft() == d9 and tool._read_soup(d9).blocks == {(2, 1)}
    empty = tool._read_soup(game / "FF9CustomMap")          # a blank world with no land yet: open sea
    assert len(empty.tris) == 0 and empty.blocks == set() and empty.ground_y(10.0, -10.0) is None
    state["disc"] = 1
    with pytest.raises(IN.CarveRefused, match="no deployed Terrain overrides"):
        tool._read_soup(game / "FF9CustomMap")              # the game's own world is unchanged
    state["disc"] = 9
    tool.open_tool()                                         # the card's own read, through its draft
    assert tool._ix is not None and tool._ix.blocks == {(2, 1)}
    assert "could not be read" not in tool.verdict_lbl.text()


def test_the_island_card_reads_a_blank_world_s_draft_after_its_first_island(app, tmp_path):
    """C31's latent defect, fenced: the first island makes the blank world's draft (Disc9 only), and the island card's
    next read is that draft's own ground, not a refusal."""
    from ff9mapkit.workspace.worldisland import IslandTool
    game = _game(tmp_path)
    _ground(game, WORLD, 1, 0, 0)
    d9 = D.ensure_draft(game / WORLD, game=game, root=tmp_path / "drafts", disc=9)
    _ground(game, str(d9), 9, 5, 5)                          # the first island, accepted into the draft
    tool, _s = _card(IslandTool, app, game, tmp_path, stack_fn=lambda: [])
    tool.open_tool()
    assert tool._ix.blocks == {(5, 5)} and "could not be read" not in tool.verdict_lbl.text()


# ---------------------------------------------------------------- the cards, one call each
def test_the_hill_card_raises_a_hill_on_the_blank_world_s_island_in_one_call(app, tmp_path):
    from ff9mapkit.workspace.worldhill import HillTool
    from .test_worldforest import Scripted

    def answer(kind, argv):
        return {"ok": True, "dry_run": kind == "check", "center": [24.0, -24.0], "blocks": [[0, 0]],
                "report": {"displaced_tris": 120, "worst_flank": 21.3, "peak_y": 6.7}, "written": [], "refused": None}
    run = Scripted(answer)
    game = _game(tmp_path)
    _ground(game, WORLD, 9, 0, 0)                            # the blank world's island
    _ground(game, WORLD, 1, 2, 0)                            # the game's own world's land: not this world's
    tool, _s = _card(HillTool, app, game, tmp_path, run)
    tool.open_tool()
    tool.height_spin.setValue(3.5)
    tool.radius_spin.setValue(14.0)
    tool.place(152.0, -24.0, 3.2)                            # over the other world's land: open sea here
    assert "runs off the island" in tool.verdict_lbl.text() and not run.argvs
    tool.place(24.0, -24.0, 3.2)
    _settle(tool)
    (argv,) = run.argvs
    assert tool.draft().name == f"{WORLD}.disc9.draft"
    assert argv[-2:] == B9 and argv[5:-2] == HE.command(tool.draft(), (24.0, -24.0), height=3.5, radius=14.0,
                                                        dry_run=True, report=argv[argv.index("--report-json") + 1])
    assert "Passes every gate" in tool.verdict_lbl.text()
    tool.accept_btn.click()
    assert len(run.argvs) == 2 and run.argvs[1][-2:] == B9 and "--dry-run" not in run.argvs[1]


def test_the_forest_card_carries_a_canopy_onto_the_blank_world_s_island_in_one_call(app, tmp_path):
    from ff9mapkit.workspace.worldforest import ForestTool
    from .test_worldforest import Scripted, _outline
    run = Scripted()
    game = _game(tmp_path)
    _ground(game, WORLD, 9, 0, 0)
    tool, _s = _card(ForestTool, app, game, tmp_path, run, outline_fn=lambda donor: _outline())
    tool.open_tool()
    tool.place(26.0, -26.0, 3.2)
    assert "Footprint lawful" in tool.verdict_lbl.text()
    _settle(tool)
    (argv,) = run.argvs
    assert argv[-2:] == B9 and argv[5:-2] == FE.command(tool.draft(), (26.0, -26.0), tool.donor(), dry_run=True,
                                                        report=argv[argv.index("--report-json") + 1])
    tool.accept_btn.click()
    assert len(run.argvs) == 2 and run.argvs[1][-2:] == B9 and "--skip-mirror" not in run.argvs[1]


def test_the_mountain_card_carries_a_massif_onto_the_blank_world_s_island_in_one_call(app, monkeypatch, tmp_path):
    from ff9mapkit.workspace.worldmountain import MountainTool
    from .test_worldforest import Scripted
    from .test_worldmountain import UAHO, _passes
    _patch_donor(monkeypatch, _pyramid_donor())
    run = Scripted(_passes)
    game = _game(tmp_path)
    _ground(game, WORLD, 9, 0, 0, coast=True)
    ol = ME.outline(UAHO, game=game)
    tool, _s = _card(MountainTool, app, game, tmp_path, run, outline_fn=lambda donor: ol)
    tool.open_tool()
    tool.place(26.0, -26.0, 3.2)
    assert "Footprint lawful" in tool.verdict_lbl.text()
    _settle(tool)
    (argv,) = run.argvs
    assert argv[-2:] == B9 and argv[5:-2] == ME.command(tool.draft(), (26.0, -26.0), UAHO, dry_run=True,
                                                        report=argv[argv.index("--report-json") + 1])
    tool.accept_btn.click()
    assert len(run.argvs) == 2 and run.argvs[1][-2:] == B9


def test_carry_a_coast_goes_onto_a_blank_world_s_open_sea_in_one_call(app, tmp_path):
    """The game's own land is not a blank world's: the open-ocean law reads only the edits made there, in its own disc
    (the folder's draft and the stack's Disc9), and the carry is one call with --all-sea-target."""
    from ff9mapkit.workspace.worldtransplant import TransplantTool
    from .test_worldforest import Scripted

    def answer(kind, argv):
        c = [int(v) for v in argv[argv.index("--cell") + 1].split(",")]
        return {"ok": True, "dry_run": kind == "check", "cell": c, "blocks": [c], "shift": [0.0, 0.0],
                "gates": [{"gate": "land-fit", "ok": True}], "written": [], "refused": None}
    run = Scripted(answer)
    game = _game(tmp_path)
    _ground(game, WORLD, 9, 8, 8)                            # an island already made in the blank world
    _ground(game, WORLD, 1, 10, 10)                          # the folder's edit of the game's own world
    _ground(game, "FF9CustomMap", 1, 5, 5)                   # the stack: an edit of the game's own world...
    _ground(game, "FF9CustomMap", 9, 6, 5)                   # ...and land it made in a blank world
    land = np.array([[[64 * 7 + 30.0, 3.0, -64 * 17 - 30.0], [64 * 7 + 34.0, 3.0, -64 * 17 - 30.0],
                      [64 * 7 + 30.0, 3.0, -64 * 17 - 34.0]]])
    tool, state = _card(TransplantTool, app, game, tmp_path, run, stack_fn=lambda: [game / "FF9CustomMap"],
                        land_fn=lambda d, size=(1, 1): land, ocean_fn=lambda: {(3, 5)})
    tool.open_tool()
    tool.place(230.0, -350.0, 0.0)                           # (3,5): the game's own land, a blank world's open sea
    assert "real land" not in tool.verdict_lbl.text()
    _settle(tool)
    (argv,) = run.argvs
    assert argv[-3:] == B9 + ["--all-sea-target"]
    assert argv[5:-3] == TE.command(tool.draft(), (3, 5), (7, 17), dry_run=True,
                                    report=argv[argv.index("--report-json") + 1])
    tool.accept_btn.click()
    assert len(run.argvs) == 2 and run.argvs[1][-3:] == B9 + ["--all-sea-target"]
    tool.place(64 * 5 + 30.0, -(64 * 5 + 30.0))             # (5,5): the stack's edit of the other world
    assert "already" not in tool.verdict_lbl.text()
    tool.place(64 * 6 + 30.0, -(64 * 5 + 30.0))             # (6,5): the stack's land in a blank world
    assert "already holds an edit in FF9CustomMap" in tool.verdict_lbl.text()
    tool.place(64 * 8 + 30.0, -(64 * 8 + 30.0))             # (8,8): the folder's own island (copied into the draft)
    assert "already holds an edit in" in tool.verdict_lbl.text()
    state["disc"] = 1                                        # the game's own world: its land refuses again
    tool.world_changed()
    tool.place(230.0, -350.0, 0.0)
    assert "real land or coast" in tool.verdict_lbl.text()


# ---------------------------------------------------------------- the tab
def test_the_menu_offers_the_relief_and_the_carry_and_says_why_not_the_rest(app, tmp_path):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worlddoc import BLANK_TOOLS, BLANK_WHY, WorldDoc
    assert {"forest", "mountain", "hill", "transplant", "island", "terrain", "landmark"} <= BLANK_TOOLS
    game = _game(tmp_path)
    _ground(game, WORLD, 1)
    BW.make(game, WORLD)
    doc = WorldDoc(pick_palette("dark"), game_path_fn=lambda: game, drafts_root=tmp_path / "drafts")
    doc.refresh(sync=True, folder=(game / WORLD, 9))
    doc.set_view_mode("3d", sync=True)
    assert set(doc.tool_actions) - BLANK_TOOLS == set(BLANK_WHY)   # every other card says why (a new card owes one)
    for key, act in doc.tool_actions.items():
        assert act.isEnabled() == (key in BLANK_TOOLS), key
        if key not in BLANK_TOOLS:
            assert act.toolTip().startswith(f"Not on a blank world: {BLANK_WHY[key]}. "), key
    for key in sorted(set(BLANK_WHY) - {"save_prefab"}):
        assert doc._open_carry(key, sync=True) is None, key  # the menu's gate holds at the call site too
    from ff9mapkit.workspace.worldforest import ForestTool
    from ff9mapkit.workspace.worldhill import HillTool
    from ff9mapkit.workspace.worldmountain import MountainTool
    from ff9mapkit.workspace.worldtransplant import TransplantTool
    for cls in (ForestTool, MountainTool, HillTool, TransplantTool):   # each offered card writes the blank world
        assert cls.BLANK_ARGS is not None and cls.BLANK_ARGS[:2] == ("--target-disc", "{disc}"), cls


# ---------------------------------------------------------------- THE VERBS, on real bytes
def _kit(argv, timeout=900):
    kit = Path(__file__).resolve().parents[1]
    return subprocess.run([sys.executable, "-m", "ff9mapkit"] + [str(a) for a in argv], cwd=kit,
                          capture_output=True, text=True, timeout=timeout)


def test_the_verbs_pass_on_a_blank_world_s_island_on_real_bytes(tmp_path):
    """An island minted into a scratch folder's Disc9 (C31's site, wider), then each card's command at a spot its own
    preview passes: the hill, a canopy, a massif and a coast carried onto open sea all pass every gate with
    --target-disc 9, and nothing outside Disc9 is written."""
    pytest.importorskip("PySide6", reason="GUI extra not installed")
    from ff9mapkit.world import islandedit as IE
    from ff9mapkit.workspace.worldforest import WHOLE_MAP
    if REAL_GAME is None:
        warnings.warn("the blank world's verbs went unchecked on real bytes: no FF9 install + UnityPy.", UserWarning)
        pytest.skip("needs the FF9 install + UnityPy")
    game = ["--game", str(REAL_GAME)]
    s = tmp_path / "blank9"
    s.mkdir()
    r = _kit(game + IE.command(s, (800.0, -672.0), seed=11, radius=56.0, dry_run=False) + B9 + ["--all-sea-target"])
    assert r.returncode == 0, r.stderr[-800:]
    assert {p.parent.parent.parent.name for p in s.rglob("*.ff9mesh")} == {"Disc9"}
    ix = FE.SoupIndex(IN.soup_from_blocks(IN.read_deployed_blocks(str(s), near=WHOLE_MAP[0], reach=WHOLE_MAP[1],
                                                                  game=REAL_GAME, target_disc=9)))
    hill, forest, mountain = (784.0, -672.0), (788.0, -672.0), (776.0, -696.0)
    assert HE.preview(ix, hill, 4.2, 18.0)["ok"]                                # the cards' own previews pass first
    tris, rim = FE.placed(FE.outline((15, 15), game=REAL_GAME), forest, ground_y=3.2)
    assert FE.footprint_preview(ix, rim[:, [0, 2]])["ok"]
    before = sorted(p.relative_to(s).as_posix() for p in s.rglob("*") if p.is_file())
    for name, argv in (("hill", HE.command(s, hill, dry_run=True) + B9),
                       ("forest", FE.command(s, forest, (15, 15), dry_run=True) + B9),
                       ("mountain", ME.command(s, mountain, "0,0", dry_run=True) + B9),
                       ("transplant", TE.command(s, (16, 10), (7, 17), dry_run=True) + B9 + ["--all-sea-target"])):
        rep = tmp_path / f"{name}.json"
        r = _kit(game + argv + ["--report-json", rep])
        v = json.loads(rep.read_text(encoding="utf-8"))
        assert r.returncode == 0 and v["ok"], (name, r.stdout[-600:], r.stderr[-600:])
    assert sorted(p.relative_to(s).as_posix() for p in s.rglob("*") if p.is_file()) == before   # dry runs: nothing
