"""A blank world as an option of the World tab (editor rung C31, Path D): ``world.blankworld`` and ``world-blank``
register one (its ``WorldScene`` line and dispatcher copies), its draft is ``<folder>.disc9.draft`` and carries
``Disc9`` only (never mirrored to disc 4), a recipe made on it names its target, a door into it is the body Path D's
rung 6 walked, and the World tab offers it beside the folder's edits of the game's own world.

Hermetic: the WORLD11 template is a seam (``blankworld._template``), every install fall-through is closed, and the
cards' jobs are scripted runners."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from ff9mapkit import cli
from ff9mapkit.world import blankworld as BW
from ff9mapkit.world import draft as D
from ff9mapkit.world import mesh as M
from ff9mapkit.world import recipe as RC

from .test_world_forestedit import _game, _mod, _no_real_install  # noqa: F401
from .test_world_interior import GRASS, _MAIN_U, _bm

TPL = {"us": b"the game's WORLD11, us", "jp": b"the game's WORLD11, jp"}
WORLD = "FF9CustomMap-world"
INI = '[Mod]\nFolderNames = "FF9CustomMap", "FF9CustomMap-world"\n'
T9 = "FF9_Data/WorldMap/Disc9/0_1/r0/Block[0][0] Terrain.ff9mesh"


@pytest.fixture(autouse=True)
def _template(monkeypatch):
    """The dispatcher a blank world copies, without the install: two languages of known bytes."""
    monkeypatch.setattr(BW, "_template", lambda game, dispatchers=None: dict(TPL))


def _install(tmp_path, folders=("FF9CustomMap", WORLD)) -> Path:
    game = _game(tmp_path)
    (game / "Memoria.ini").write_text(INI, encoding="utf-8")
    for f in folders:
        (game / f).mkdir(exist_ok=True)
    return game


def _land(game, folder, disc, bx=0, by=0):
    M.deploy_override(_bm([(((0, 3.0, 0), (4, 3.0, 0), (0, 3.0, -4)), GRASS, _MAIN_U)],
                          name=f"Block[{bx}][{by}] Terrain", x=bx, y=by),
                      mod_folder=folder, game=game, part="Terrain", disc=disc)


# ---------------------------------------------------------------- registering one
def test_make_writes_the_dispatcher_then_the_line_and_is_idempotent(tmp_path):
    game = _install(tmp_path)
    (game / WORLD / "DictionaryPatch.txt").write_text("FieldScene 4003 1 X X 4003", encoding="utf-8")
    out = BW.make(game, WORLD)
    assert out["line"] == "WorldScene 9013 WORLD13" and out["relaunch"] and not out["already"]
    for lang, data in TPL.items():
        assert BW.script_path(game, WORLD, "WORLD13", lang).read_bytes() == data
    text = (game / WORLD / "DictionaryPatch.txt").read_text(encoding="utf-8")
    assert text == "FieldScene 4003 1 X X 4003\nWorldScene 9013 WORLD13\n"     # (a line with no newline kept whole)
    st = BW.status(game, WORLD)
    assert (st["registered"], st["id"], st["name"], st["scripts"], st["loaded"], st["blocks"]) == \
        (True, 9013, "WORLD13", ["jp", "us"], True, 0)
    BW.script_path(game, WORLD, "WORLD13", "jp").unlink()
    again = BW.make(game, WORLD)                             # a language gone comes back, and nothing else moves
    assert again["already"] and not again["relaunch"] and len(again["written"]) == 1
    assert (game / WORLD / "DictionaryPatch.txt").read_text(encoding="utf-8") == text


def test_make_refuses_what_is_not_a_blank_world_of_its_own(tmp_path):
    game = _install(tmp_path)
    for kw, why in (({"world_id": 9012}, "9013-9099"), ({"world_id": 9100}, "9013-9099"),
                    ({"name": "bad name"}, "letters, digits")):
        with pytest.raises(ValueError, match=why):
            BW.make(game, WORLD, **kw)
    with pytest.raises(ValueError, match="not a mod folder"):
        BW.make(game, "NoSuchFolder")
    (game / "FF9CustomMap" / "DictionaryPatch.txt").write_text("WorldScene 9013 WORLD13\nFieldScene 9014 1 A B 9014\n",
                                                                encoding="utf-8")
    with pytest.raises(ValueError, match="registered by FF9CustomMap"):
        BW.make(game, WORLD)                                 # world ids are global across folders
    with pytest.raises(ValueError, match="FF9CustomMap's FieldScene"):
        BW.make(game, WORLD, world_id=9014)                  # ...and so are field ids
    BW.make(game, WORLD, world_id=9015, name="WORLD15")
    with pytest.raises(ValueError, match="one per folder"):
        BW.make(game, WORLD, world_id=9016, name="WORLD16")
    assert not BW.script_path(game, WORLD, "WORLD16", "us").exists()


def test_make_leaves_a_dispatcher_it_did_not_write(tmp_path):
    game = _install(tmp_path)
    p = BW.script_path(game, WORLD, "WORLD13", "us")
    p.parent.mkdir(parents=True)
    p.write_bytes(b"someone's own world script")
    with pytest.raises(ValueError, match="not a copy this command wrote"):
        BW.make(game, WORLD)
    assert p.read_bytes() == b"someone's own world script"
    assert not (game / WORLD / "DictionaryPatch.txt").exists()   # nothing half-made


def test_a_dry_run_writes_nothing(tmp_path):
    game = _install(tmp_path)
    out = BW.make(game, WORLD, dry_run=True)
    assert out["dry_run"] and len(out["written"]) == 2
    assert not (game / WORLD / "DictionaryPatch.txt").exists() and not list((game / WORLD).rglob("*.bytes"))


def test_remove_takes_back_the_line_and_its_own_copies_and_keeps_the_land(tmp_path):
    game = _install(tmp_path)
    (game / WORLD / "DictionaryPatch.txt").write_text("FieldScene 4003 1 X X 4003\n", encoding="utf-8")
    BW.make(game, WORLD)
    _land(game, WORLD, 9)
    BW.script_path(game, WORLD, "WORLD13", "jp").write_bytes(b"edited by hand")
    out = BW.remove(game, WORLD)
    assert [Path(p).parent.name for p in out["removed"]] == ["us"]
    assert [Path(p).parent.name for p in out["kept"]] == ["jp"]          # an edited copy is named and stays
    assert (game / WORLD / "DictionaryPatch.txt").read_text(encoding="utf-8") == "FieldScene 4003 1 X X 4003\n"
    assert (game / WORLD / T9).is_file()                                  # the land is the folder's content
    st = BW.status(game, WORLD)
    assert not st["registered"] and st["blocks"] == 1
    with pytest.raises(ValueError, match="registers no blank world"):
        BW.remove(game, WORLD)


def test_status_names_a_folder_the_game_does_not_load_and_the_worlds_elsewhere(tmp_path):
    game = _install(tmp_path, folders=("FF9CustomMap", WORLD, "Other"))
    BW.make(game, "FF9CustomMap", world_id=9020, name="WORLD20")
    BW.make(game, "Other")
    st = BW.status(game, "Other")
    assert st["registered"] and not st["loaded"]
    assert st["elsewhere"] == [{"folder": "FF9CustomMap", "id": 9020, "name": "WORLD20"}]


def test_the_command_registers_reports_and_takes_back(tmp_path, capsys):
    game = _install(tmp_path)
    rep = tmp_path / "r.json"
    assert cli.main(["--game", str(game), "world-blank", "--status"]) == 0
    assert "FF9CustomMap-world registers no blank world" in capsys.readouterr().out
    assert cli.main(["--game", str(game), "world-blank", "--dry-run"]) == 0
    assert "would register blank world 9013" in capsys.readouterr().out
    assert not (game / WORLD / "DictionaryPatch.txt").exists()
    assert cli.main(["--game", str(game), "world-blank", "--report-json", str(rep)]) == 0
    said = capsys.readouterr().out
    assert "registered blank world 9013 (WORLD13)" in said and "RELAUNCH the game once" in said
    v = json.loads(rep.read_text(encoding="utf-8"))
    assert v["ok"] and v["status"]["id"] == 9013 and v["made"]["relaunch"]
    assert cli.main(["--game", str(game), "world-blank", "--id", "9014", "--name", "WORLD14",
                     "--report-json", str(rep)]) == 2
    v = json.loads(rep.read_text(encoding="utf-8"))
    assert not v["ok"] and "one per folder" in v["refused"]["message"]
    assert cli.main(["--game", str(game), "world-blank", "--remove"]) == 0
    assert "took blank world 9013 (WORLD13) back" in capsys.readouterr().out
    assert BW.world_scenes(game, WORLD) == []


# ---------------------------------------------------------------- its draft
def test_a_blank_world_s_draft_is_its_own_and_carries_disc_9_only(tmp_path):
    game = _game(tmp_path)
    src = _mod(game, "Src")                                  # the folder's edits of the game's own world (Disc1)
    d9 = D.ensure_draft(src, game=game, root=tmp_path / "drafts", disc=9)
    assert d9.name == "Src.disc9.draft" and D.draft_discs(d9) == (9,)
    assert (d9 / "FF9_Data/WorldMap/Disc9").is_dir() and not (d9 / "FF9_Data/WorldMap/Disc1").exists()
    assert D.ensure_draft(src, game=game, root=tmp_path / "drafts", disc=9) == d9
    d1 = D.ensure_draft(src, game=game, root=tmp_path / "drafts")
    assert d1.name == "Src.draft" and D.draft_discs(d1) == (1, 4)     # the other world's draft stands apart
    assert D.edits(d9) == [] and D.stale(d9) == []
    (d9 / T9).parent.mkdir(parents=True)
    (d9 / T9).write_bytes(b"an island in the blank world")
    assert D.edits(d9) == [T9] and D.edits(d1) == []


def test_a_blank_folder_with_no_world_tree_still_drafts(tmp_path):
    game = _game(tmp_path)
    (game / "Empty").mkdir()
    with pytest.raises(ValueError, match="no FF9_Data/WorldMap disc tree"):
        D.ensure_draft(game / "Empty", game=game, root=tmp_path / "drafts")
    d9 = D.ensure_draft(game / "Empty", game=game, root=tmp_path / "drafts", disc=9)
    assert D.draft_discs(d9) == (9,)


def test_promote_writes_disc_9_and_never_mirrors_it(monkeypatch, tmp_path):
    from ff9mapkit.world import discmirror as DM
    handed = []
    monkeypatch.setattr(DM, "auto_mirror", lambda written, **_k: handed.append(written))
    game = _game(tmp_path)
    src = _mod(game, "Src")
    d9 = D.ensure_draft(src, game=game, root=tmp_path / "drafts", disc=9)
    (d9 / T9).parent.mkdir(parents=True)
    (d9 / T9).write_bytes(b"an island in the blank world")
    import hashlib
    with open(d9 / D.LEDGER, "a", encoding="utf-8") as f:
        f.write(json.dumps({"cell": [0, 0], "part": "Terrain", "write_disc": 9, "read_disc": 9,
                            "sha256": hashlib.sha256(b"an island in the blank world").hexdigest(),
                            "argv": ["world-island", "--mod-folder", str(d9), "--target-disc", "9"]}) + "\n")
    disc1 = (src / "FF9_Data/WorldMap/Disc1/0_1/r0/Block[0][0] Terrain.ff9mesh").read_bytes()
    rec = D.promote(d9, game=game, log=lambda *a: None)
    assert handed == [] and rec["promoted"] == [T9]
    assert (src / T9).read_bytes() == b"an island in the blank world"
    assert not (src / "FF9_Data/WorldMap/Disc4").exists()                # no disc 4 to mirror to
    assert (src / "FF9_Data/WorldMap/Disc1/0_1/r0/Block[0][0] Terrain.ff9mesh").read_bytes() == disc1
    D.revert(d9, game=game, log=lambda *a: None)
    assert not (src / T9).exists() and (d9 / T9).is_file()


# ---------------------------------------------------------------- its recipe
def test_a_blank_world_s_recipe_names_its_target(tmp_path):
    rows = [{"table": "island", "center": [96.0, -160.0], "seed": 5.0}]
    own = RC.dumps(rows, base="Src")
    blank = RC.dumps(rows, base="Src", target_disc=9)
    assert RC.recipe_target(own) is None and RC.recipe_target(blank) == 9
    assert RC.loads(blank) == RC.loads(own) == rows                      # the rows stay disc-neutral
    assert RC.recipe_target(RC.dumps_one(rows[0], target_disc=9)) == 9


def test_world_fuse_composes_a_blank_world_s_recipe_into_its_namespace(monkeypatch, tmp_path):
    from ff9mapkit.world import fuse as FU
    seen = []

    class Composed(Exception):
        pass

    def compose(folder, doc, **kw):
        seen.append(kw)
        raise Composed                                       # (what it was asked is all this test reads)
    monkeypatch.setattr(FU, "compose_layout", compose)
    game = _game(tmp_path)
    recipe = tmp_path / "blank.toml"
    recipe.write_text(RC.dumps([{"table": "island", "center": [96.0, -160.0], "seed": 5.0}], target_disc=9),
                      encoding="utf-8")
    with pytest.raises(Composed):
        cli.main(["--game", str(game), "world-fuse", str(recipe), "--mod-folder", "M"])
    assert seen and seen[0]["target_disc"] == 9 and seen[0]["all_sea_target"] is True
    assert cli.main(["--game", str(game), "world-fuse", str(recipe), "--mod-folder", "M", "--target-disc", "4"]) == 2
    assert len(seen) == 1                                    # a mismatch composes nothing


# ---------------------------------------------------------------- the door into it
def test_a_door_into_a_chosen_world_is_rung_6_s_body():
    from ff9mapkit.content import region as R
    from ff9mapkit.content import worldexit as WX
    from ff9mapkit.eb import opcodes as O
    body = WX.worldmap_exit_body(arrive=(800.0, -672.0), world=9013)
    assert body == (R.MOVEMENT_GATE + WX.exit_fade() + WX.arrive_writes(800.0, -672.0)
                    + R.set_field_entrance(WX.POSITION_PRESET_KEY) + O.world_map(9013) + O.terminate_entry(255))
    assert b"\xb6\x00\x35\x23" in body                       # WorldMap(9013), the literal rung 6 searched for
    with pytest.raises(ValueError, match="needs arrive"):
        WX.worldmap_exit_body(world=9013)


FIELD = """
[field]
id = 30999
name = "BLANKDOOR"
area = 11

[camera]
pitch = 45

[walkmesh]
quad = [[-1200, -100], [1200, -100], [1200, -1400], [-1200, -1400]]

[player]
spawn = [0, -300]

[[gateway]]
to = "worldmap"
zone = [[900, -1200], [1100, -1200], [1100, -1350], [900, -1350]]
"""


def _project(tmp_path, gateway_lines: str):
    from ff9mapkit.build import FieldProject
    p = tmp_path / "door.field.toml"
    p.write_text(FIELD + gateway_lines, encoding="utf-8")
    return FieldProject.load(p)


def test_the_gateway_s_world_is_validated(tmp_path):
    from ff9mapkit.build import validate

    def problems(lines):
        return [s for s in validate(_project(tmp_path, lines)) if "[[gateway]] world" in s]
    assert problems("world = 9013\narrive = [800, -672]\n") == []
    assert any("must be a world id" in s for s in problems("world = 8000\narrive = [1, 2]\n"))
    assert any("must be a world id" in s for s in problems("world = true\narrive = [1, 2]\n"))
    assert any("needs arrive" in s for s in problems("world = 9013\n"))
    assert any("region_key" in s for s in problems("world = 9013\narrive = [1, 2]\nregion_key = 3\n"))


def test_a_door_into_the_blank_world_builds_to_world_9013(tmp_path):
    from ff9mapkit.build import build_mod, validate
    from ff9mapkit.config import ModLayout
    from ff9mapkit.eb import EbScript
    from ff9mapkit.eb.disasm import iter_code
    proj = _project(tmp_path, "world = 9013\narrive = [800, -672]\n")
    assert validate(proj) == []
    out = tmp_path / "mod"
    build_mod([proj], out, mod_name="FF9CustomMap")
    eb = EbScript.from_bytes(ModLayout(out).eb_path("us", "EVT_BLANKDOOR.eb.bytes").read_bytes())
    worlds = [i.imm(0) for e in eb.entries if not e.empty for f in e.funcs
              for i in iter_code(eb.data, f.abs_start, f.abs_end) if i.op == 0xB6]
    assert worlds == [9013]                                  # one literal WorldMap: no recorded state, no cascade


# ---------------------------------------------------------------- the World tab
def test_the_world_list_offers_each_folder_s_blank_world_or_a_start(tmp_path):
    from ff9mapkit.workspace import worldscan as WS
    game = _install(tmp_path, folders=("FF9CustomMap", WORLD, "Third"))
    for f in (WORLD, "Third", "FF9CustomMap"):
        _land(game, f, 1)
    BW.make(game, WORLD)
    _land(game, "Third", 9)                                  # land waiting for a registration
    entries = WS.world_entries(game, [game / WORLD, game / "Third", game / "FF9CustomMap"])
    assert [(p.name, d) for p, d, _l in entries] == [
        (WORLD, 1), (WORLD, 9), ("Third", 1), ("Third", 9), ("FF9CustomMap", 1), ("FF9CustomMap", "new")]
    labels = [lab for _p, _d, lab in entries]
    assert labels[1] == f"{WORLD} · blank world 9013" and labels[3] == "Third · blank world (not registered)"
    assert labels[-1] == "Start a blank world in FF9CustomMap…"


def test_a_blank_world_s_census_is_its_own_disc(tmp_path):
    from ff9mapkit.workspace import worldscan as WS
    game = _install(tmp_path)
    _land(game, WORLD, 1, 0, 0)
    _land(game, WORLD, 9, 3, 2)
    one, nine = WS.scan_tree(game / WORLD), WS.scan_tree(game / WORLD, 9)
    assert set(one.cells) == {(0, 0)} and set(nine.cells) == {(3, 2)}
    assert nine.disc == 9 and not nine.has_disc4 and nine.names == {}


@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6", reason="GUI extra not installed")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class InProcess:
    """What the subprocess runs, run here (the same argv, cli.main in this process)."""

    def __init__(self):
        self.argvs = []

    def start(self, argv, cwd, done):
        self.argvs.append([str(a) for a in argv])
        done(cli.main([str(a) for a in argv[3:]]), "")

    def kill(self):
        pass

    def busy(self):
        return False


def _doc(app, game, tmp_path, *, ask=lambda t, x: True, reload=None):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worlddoc import WorldDoc
    run = InProcess()
    doc = WorldDoc(pick_palette("dark"), game_path_fn=lambda: game, drafts_root=tmp_path / "drafts",
                   blank_runner=run, blank_ask=ask, on_reload=reload)
    return doc, run


def test_the_tab_starts_a_blank_world_and_shows_it_as_open_sea(app, tmp_path):
    game = _install(tmp_path)
    _land(game, WORLD, 1)
    doc, run = _doc(app, game, tmp_path)
    doc.refresh(sync=True)
    assert doc._disc == 1
    assert doc.folder_box.currentData() == (game / WORLD, 1)    # (the list keeps its pick: tuples, walked)
    new = doc.world_index((game / WORLD, "new"))
    assert new >= 0 and doc.folder_box.itemText(new) == f"Start a blank world in {WORLD}…"
    doc.start_blank(game / WORLD, sync=True)
    (argv,) = run.argvs
    assert argv[3:] == ["--game", str(game), "world-blank", "--mod-folder", WORLD, "--report-json", argv[-1]]
    assert BW.status(game, WORLD)["id"] == 9013
    assert doc._disc == 9 and doc.folder_box.currentData() == (game / WORLD, 9)
    assert doc._census.disc == 9 and doc._census.cells == {}
    assert "Blank world 9013 registered" in doc.summary_lbl.text() and "RELAUNCH" in doc.summary_lbl.text()
    doc.set_view_mode("3d", sync=True)                     # (the recipe bar comes with the 3D page)
    assert doc._draft() is None and doc._recipe.disc() == 9
    d9 = D.ensure_draft(game / WORLD, game=game, root=tmp_path / "drafts", disc=9)
    assert doc._draft() == d9 == doc._recipe.draft()        # the tab and its recipe bar read the blank world's


def test_declining_the_start_changes_nothing(app, tmp_path):
    game = _install(tmp_path)
    _land(game, WORLD, 1)
    doc, run = _doc(app, game, tmp_path, ask=lambda t, x: False)
    doc.refresh(sync=True)
    doc.start_blank(game / WORLD, sync=True)
    assert run.argvs == [] and BW.world_scenes(game, WORLD) == [] and doc._disc == 1


def test_on_a_blank_world_the_menu_offers_the_cards_that_work_there(app, tmp_path):
    from ff9mapkit.workspace.worlddoc import BLANK_TOOLS
    game = _install(tmp_path)
    _land(game, WORLD, 1)
    BW.make(game, WORLD)
    doc, _run = _doc(app, game, tmp_path)
    doc.refresh(sync=True, folder=(game / WORLD, 9))
    assert doc._disc == 9
    assert doc.summary_lbl.text() == "Blank world 9013: open sea. Add an island in the 3D view."
    doc.set_view_mode("3d", sync=True)
    assert doc.story_box.isHidden()                          # no story forms in a blank world
    for key, act in doc.tool_actions.items():
        assert act.isEnabled() == (key in BLANK_TOOLS), key
        if key not in BLANK_TOOLS:
            assert act.toolTip().startswith("Not on a blank world yet")
    doc.refresh(sync=True, folder=(game / WORLD, 1))         # back on the game's own world: all of them again
    assert all(act.isEnabled() for act in doc.tool_actions.values()) and not doc.story_box.isHidden()
    assert not any(act.toolTip().startswith("Not on a blank world") for act in doc.tool_actions.values())


def test_show_in_game_on_a_blank_world_names_the_world(app, tmp_path):
    game = _install(tmp_path)
    _land(game, WORLD, 1)
    BW.make(game, WORLD)
    calls = []
    doc, _run = _doc(app, game, tmp_path, reload=lambda x, z, **kw: calls.append((x, z, kw)))
    doc.refresh(sync=True, folder=(game / WORLD, 9))
    doc._card_reload(1.0, 2.0)
    doc.refresh(sync=True, folder=(game / WORLD, 1))
    doc._card_reload(3.0, 4.0, flag=(8712, True))
    assert calls == [(1.0, 2.0, {"world": 9013}), (3.0, 4.0, {"flag": (8712, True)})]


# ---------------------------------------------------------------- the cards on a blank world
def _island(app, tmp_path, runner):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worldisland import IslandTool
    from ff9mapkit.workspace.worldview3d import WorldView3DPanel
    game = _game(tmp_path)
    src = _mod(game, WORLD, ((1, 2),))                       # the game's own world has land where the island goes
    panel = WorldView3DPanel(pick_palette("dark"))
    tool = IslandTool(pick_palette("dark"), panel, game_fn=lambda: game, source_fn=lambda: src, runner=runner,
                      drafts_root=tmp_path / "drafts", sync=True, stack_fn=lambda: [], disc_fn=lambda: 9)
    tool.open_tool()
    return tool, game


def test_the_island_card_mints_into_the_blank_world_in_one_call(app, tmp_path):
    from ff9mapkit.world import islandedit as IE
    from .test_worldforest import Scripted

    def answer(kind, argv):
        return {"ok": True, "dry_run": kind == "check", "center": [96.0, -160.0], "seed": 5.0, "blocks": [[1, 2]],
                "written": [], "report": {"clean": True}, "refused": None}
    run = Scripted(answer)
    tool, _game_ = _island(app, tmp_path, run)
    tool.seed.setValue(5)
    tool.place(96.0, -160.0, 0.0)
    tool._timer.stop()
    tool._check()
    (argv,) = run.argvs
    assert tool.draft().name == f"{WORLD}.disc9.draft"
    assert argv[-3:] == ["--target-disc", "9", "--all-sea-target"]
    i = argv.index("--report-json")
    assert argv[5:-3] == IE.command(tool.draft(), (96.0, -160.0), seed=5, dry_run=True, report=argv[i + 1])
    assert "Passes every gate" in tool.verdict_lbl.text()   # the game's own land at (1,2) is not in this world
    tool.accept_btn.click()
    assert len(run.argvs) == 2                               # ONE call: a blank world has no disc 4
    assert run.argvs[1][-3:] == ["--target-disc", "9", "--all-sea-target"] and "--disc" not in run.argvs[1]


def _terrain(app, tmp_path, runner):
    import numpy as np
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worldterrain import TerrainTool
    from ff9mapkit.workspace.worldview3d import WorldView3DPanel
    from ff9mapkit.world.forestedit import SoupIndex
    game = _game(tmp_path)
    src = _mod(game, WORLD, ((0, 0),))                       # land in the game's own world only
    panel = WorldView3DPanel(pick_palette("dark"))
    empty = SoupIndex({"pos": np.zeros((0, 3)), "tris": np.zeros((0, 3), dtype=np.int64), "meta": [], "coast": [],
                       "blocks": []})
    tool = TerrainTool(pick_palette("dark"), panel, game_fn=lambda: game, source_fn=lambda: src, runner=runner,
                       drafts_root=tmp_path / "drafts", sync=True, soup_fn=lambda folder: empty, disc_fn=lambda: 9)
    tool.open_tool()
    return tool, game


def test_the_reshape_card_refuses_open_sea_in_the_blank_world(app, tmp_path):
    from .test_worldforest import Scripted

    def answer(kind, argv):
        return {"ok": True, "dry_run": kind == "check", "center": [32.0, -32.0], "blocks": [[0, 0]], "written": [],
                "refused": None, "report": {"op": "raise", "radius": 8.0, "moved": 9, "pinned": 0,
                                            "max_slope_deg": 10.0, "flank_warn": False, "flatten_height": None,
                                            "stacked_on": 0, "skipped_sea": 0, "entrances": []}}
    run = Scripted(answer)
    tool, game = _terrain(app, tmp_path, run)
    tool.radius.setValue(8.0)
    tool.place(32.0, -32.0, 3.0)
    tool._timer.stop()
    tool._check()
    assert not run.argvs and "open sea under the disc (block (0,0)): a blank world has only the land you made" in tool.verdict_lbl.text()
    _land(game, WORLD, 9)                                    # land made in the blank world, in the folder
    tool.world_changed()
    tool.place(32.0, -32.0, 3.0)
    tool._timer.stop()
    tool._check()
    (argv,) = run.argvs
    assert argv[-2:] == ["--target-disc", "9"] and "--all-sea-target" not in argv
    tool.accept_btn.click()
    assert len(run.argvs) == 2 and "--skip-mirror" not in run.argvs[1]   # one call, no disc-4 pass


def test_the_recipe_bar_fuses_and_saves_a_blank_world_s_recipe(app, tmp_path):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worldrecipe import RecipeBar
    game = _game(tmp_path)
    src = _mod(game, WORLD)
    bar = RecipeBar(pick_palette("dark"), game_fn=lambda: game, source_fn=lambda: src, drafts_root=tmp_path / "d",
                    disc_fn=lambda: 9)
    argv = bar._fuse_argv(tmp_path / "r.toml", tmp_path / "d" / "x")
    assert argv[-3:] == ["--target-disc", "9", "--all-sea-target"]
    own = RecipeBar(pick_palette("dark"), game_fn=lambda: game, source_fn=lambda: src, drafts_root=tmp_path / "d")
    assert "--target-disc" not in own._fuse_argv(tmp_path / "r.toml", tmp_path / "d" / "x")
