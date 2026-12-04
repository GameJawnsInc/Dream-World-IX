"""The way out of a blank world (editor rung C32): ``world-landmark --disc 9`` places a "!" entrance on the blank
world's own land, into its own script (the WORLD11 copy ``world-blank`` wrote) and nowhere else; the read-back keeps
each world's landmarks apart and reads a blank world's script against its template (the C31 registration had made
every inherited WORLD11 entrance list as the folder's own); remove gives the template's bytes back; the World tab's
landmark card works there without a name or a building.

Hermetic: the stock dispatchers are small valid scripts (a seam on ``entrance.load_all_dispatchers``), the trigger's
body is a stub that records what it was asked, and every install fall-through is closed."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from ff9mapkit import cli
from ff9mapkit.world import blankworld as BW
from ff9mapkit.world import entrance as EN
from ff9mapkit.world import extract as W
from ff9mapkit.world import landmark as LM
from ff9mapkit.world import mesh as M

from .test_world_forestedit import _game, _no_real_install  # noqa: F401
from .test_world_interior import GRASS, _MAIN_U, _bm
from .test_world_landmark import _eb

WORLD = "FF9CustomMap-world"
INI = '[Mod]\nFolderNames = "FF9CustomMap", "FF9CustomMap-world"\n'
DOOR = 30951
AT = (16.0, -16.0)                                   # cell (0, 0), block (0, 0)
INHERITED_AT = (816.0, -688.0)                       # cell (25, 21), block (12, 10): a tag the template has
INHERITED = EN.pack_cell_tag(25, 21, 1)
STOCK_OWN = EN.pack_cell_tag(0, 0, 1)                # the same cell's tag, in the game's own world's script
_US = _eb([(0, bytes([0x04, 0])), (INHERITED, bytes([0x04, 7]))])
TPL = {lang: _US for lang in EN.LANGS}               # every language the game ships, JP with a layout of its own
TPL["jp"] = _eb([(0, bytes([0x04, 1])), (INHERITED, bytes([0x04, 8])), (0x0101, bytes([0x04, 9]))])
STOCK = {"evt_world_world11": TPL, "evt_world_world00": {"us": _eb([(0, bytes([0x04, 2]))])}}


@pytest.fixture(autouse=True)
def _stock(monkeypatch):
    """The game's dispatchers without the install, and a trigger body that says what it was asked for."""
    calls = []

    def body(field_id, *, world_state=None, prompt=False, nameplate=False, dispatchers=None, **kw):
        calls.append({"field": field_id, "world_state": world_state, "prompt": prompt, "nameplate": nameplate})
        return bytes([0x2B, 0x00]) + int(field_id).to_bytes(2, "little") + bytes([0x04])    # Field(id); RET
    monkeypatch.setattr(EN, "load_all_dispatchers", lambda game=None: {k: dict(v) for k, v in STOCK.items()})
    monkeypatch.setattr(EN, "entrance_func_body_direct", body)
    monkeypatch.setattr(LM, "name_table", lambda mod, game=None: [])
    from ff9mapkit.world import locate
    monkeypatch.setattr(locate, "case_to_fields", lambda game=None: {})
    return calls


def _install(tmp_path, *, blank=True, fields=(DOOR,)) -> Path:
    game = _game(tmp_path)
    (game / "Memoria.ini").write_text(INI, encoding="utf-8")
    for f in ("FF9CustomMap", WORLD):
        (game / f).mkdir(exist_ok=True)
    (game / "FF9CustomMap" / "DictionaryPatch.txt").write_text(
        "".join(f"FieldScene {i} 11 57 NAME {i}\n" for i in fields), encoding="utf-8")
    if blank:
        BW.make(game, WORLD)
    return game


def _land(game, bx=0, by=0, disc=9):
    """Walkable grass over the block's first cell (an 8x8 grid of 4u squares), in ``disc``'s tree."""
    tris = []
    for i in range(8):
        for j in range(8):
            x0, z0 = 4.0 * i, -4.0 * j
            a, b, c, d = (x0, 3.0, z0), (x0 + 4, 3.0, z0), (x0, 3.0, z0 - 4), (x0 + 4, 3.0, z0 - 4)
            tris += [((a, b, c), GRASS, _MAIN_U), ((b, d, c), GRASS, _MAIN_U)]
    M.deploy_override(_bm(tris, name=f"Block[{bx}][{by}] Terrain", x=bx, y=by), mod_folder=WORLD, game=game,
                      part="Terrain", disc=disc)


def _script(game, name, lang="us") -> Path:
    return BW.script_path(game, WORLD, name, lang)


def _events(game, bx=0, by=0, disc=9) -> int:
    ter = M.blockmesh_from_ff9mesh(M.deployed_override(WORLD, bx, by, disc=disc, part="Terrain", game=game),
                                   disc=disc, x=bx, y=by, part="terrain")
    return sum(1 for t in ter.tris if W.decode_id(int(round(ter.tangents[t[0]][0])))["event"])


def _own_world_landmark(game):
    """The folder's own copy of the game's WORLD11 with a landmark of the game's own world in the same cell."""
    from ff9mapkit.eb import edit as E
    for lang, data in TPL.items():
        p = _script(game, "WORLD11", lang)
        p.write_bytes(E.add_function(data, 0, STOCK_OWN, bytes([0x2B, 0x00]) + (4010).to_bytes(2, "little")
                                     + bytes([0x04])))
    return {lang: _script(game, "WORLD11", lang).read_bytes() for lang in TPL}


# ---------------------------------------------------------------- the read-back (the C31 regression)
def test_a_blank_world_s_inherited_entrances_are_not_the_folder_s(tmp_path):
    """A registered blank world's script is a WORLD11 copy: its inherited cell tags are the game's, not landmarks
    (the C31 registration made world-landmark --list report 41 of them, and the card offer to remove them)."""
    game = _install(tmp_path)
    assert _script(game, "WORLD13").read_bytes() == TPL["us"]
    assert LM.deployed(WORLD, game=game) == []
    assert LM.deployed(WORLD, game=game, disc=9) == [] and LM.deployed(WORLD, game=game, disc=1) == []


# ---------------------------------------------------------------- placing the way out
def test_the_way_out_writes_the_blank_world_s_own_script_and_ground_only(tmp_path, monkeypatch, _stock):
    from ff9mapkit.world import discmirror as DM
    game = _install(tmp_path)
    _land(game)
    own = _own_world_landmark(game)
    monkeypatch.setattr(DM, "auto_mirror", lambda *a, **k: pytest.fail("a blank world's ground has no disc-4 twin"))
    out = LM.place(AT, DOOR, mod_folder=WORLD, disc=9, game=game)
    p, info = out["plan"], out["info"]
    assert p["world"] == 9013 and p["route"] == "direct" and p["kwargs"]["disc"] == 9 and p["kwargs"]["prompt"]
    assert any("in blank world 9013" in w for w in p["words"])
    assert info["world"] == 9013 and info["dispatchers_all"] == ["evt_world_world13"] and info["tiles_set"] > 0
    assert _stock == [{"field": DOOR, "world_state": 9013, "prompt": True, "nameplate": False}]
    for lang in TPL:                                       # each language's own copy, the trigger added
        got = _script(game, "WORLD13", lang).read_bytes()
        from ff9mapkit.eb.model import EbScript
        assert got != TPL[lang] and EbScript.from_bytes(got).entry(0).func_by_tag(STOCK_OWN) is not None
        assert _script(game, "WORLD11", lang).read_bytes() == own[lang]     # the game's own world: untouched
    scripts = sorted(q.name for q in (game / WORLD).rglob("*.eb.bytes"))
    assert scripts == ["EVT_WORLD_WORLD11.eb.bytes"] * 7 + ["EVT_WORLD_WORLD13.eb.bytes"] * 7
    meshes = sorted(q.relative_to(game / WORLD).as_posix() for q in (game / WORLD).rglob("*.ff9mesh"))
    assert meshes == ["FF9_Data/WorldMap/Disc9/0_1/r0/Block[0][0] Terrain.ff9mesh"]    # no disc 1, no disc 4
    assert _events(game) == info["tiles_set"]
    nine, one = LM.deployed(WORLD, game=game, disc=9), LM.deployed(WORLD, game=game, disc=1)
    assert [(r["cell"], r["enters"], r["route"], r["world"], r["disc"]) for r in nine] == \
        [((0, 0), DOOR, "direct", 9013, 9)]
    assert [(r["cell"], r["enters"], r["world"], r["disc"]) for r in one] == [((0, 0), 4010, None, 1)]
    assert len(LM.deployed(WORLD, game=game)) == 2         # the same cell in two worlds: two landmarks
    again = LM.place(AT, DOOR, mod_folder=WORLD, disc=9, game=game)          # the same way out again: unchanged
    assert again["info"]["dispatchers_skipped"] == ["evt_world_world13"] and not again["info"]["dispatchers_written"]


def test_remove_gives_the_template_back_and_leaves_the_other_world(tmp_path):
    game = _install(tmp_path)
    _land(game)
    own = _own_world_landmark(game)
    LM.place(AT, DOOR, mod_folder=WORLD, disc=9, game=game)
    dry = LM.remove(mod_folder=WORLD, at=AT, disc=9, game=game, dry_run=True)
    assert dry["tiles"] > 0 and len(dry["dispatchers"]) == 7 and _events(game) == dry["tiles"]
    rm = LM.remove(mod_folder=WORLD, at=AT, disc=9, game=game)
    assert rm["deleted"] == [] and len(rm["dispatchers"]) == 7      # the world's script stays: it IS the world
    for lang in TPL:
        assert _script(game, "WORLD13", lang).read_bytes() == TPL[lang]   # byte for byte the copy world-blank wrote
        assert _script(game, "WORLD11", lang).read_bytes() == own[lang]
    assert _events(game) == 0
    assert LM.deployed(WORLD, game=game, disc=9) == [] and len(LM.deployed(WORLD, game=game, disc=1)) == 1
    with pytest.raises(LM.LandmarkRefused, match="holds no landmark in cell"):
        LM.remove(mod_folder=WORLD, at=AT, disc=9, game=game)
    assert BW.remove(game, WORLD)["kept"] == []             # ...so world-blank --remove takes the copies back whole


def test_a_cell_the_template_already_tags_gets_the_template_s_body_back(tmp_path):
    game = _install(tmp_path)
    _land(game, 12, 10)
    LM.place(INHERITED_AT, DOOR, mod_folder=WORLD, disc=9, game=game)
    (row,) = LM.deployed(WORLD, game=game, disc=9)           # a changed body is the folder's, though the tag is not
    assert (row["cell"], row["enters"]) == ((25, 21), DOOR)
    LM.remove(mod_folder=WORLD, at=INHERITED_AT, disc=9, game=game)
    assert all(_script(game, "WORLD13", lang).read_bytes() == TPL[lang] for lang in TPL)


def test_a_way_out_is_refused_before_anything_is_written(tmp_path):
    game = _install(tmp_path, blank=False)
    _land(game)

    def refused(match, *, at=AT, enters=DOOR, **kw):
        before = sorted(q.as_posix() for q in game.rglob("*") if q.is_file())
        with pytest.raises(LM.LandmarkRefused, match=match):
            LM.place(at, enters, mod_folder=WORLD, disc=9, game=game, **kw)
        assert sorted(q.as_posix() for q in game.rglob("*") if q.is_file()) == before
    refused("registers no blank world")
    BW.make(game, WORLD)
    refused("open sea in FF9CustomMap-world", at=(16.0 + 64 * 3, -16.0))   # block (3, 0): no land made there
    refused("nameplate in a blank world is not built yet", name="Exit")
    refused("building in a blank world is not built yet", building=str(tmp_path / "hut.obj"))
    refused("enters a field of your own", route="stock")
    refused("not registered in any folder", enters=4321)
    with pytest.raises(ValueError, match="enters a field of your own directly"):
        EN.author_entrance(cell=(0, 0), mod_folder=WORLD, field=300, disc=9, game=game)
    with pytest.raises(ValueError, match="nameplate in a blank world"):
        EN.author_entrance(cell=(0, 0), mod_folder=WORLD, direct_field=DOOR, nameplate_name="Exit", disc=9,
                           game=game)


def test_the_verb_places_lists_and_removes_a_way_out(tmp_path, capsys):
    game = _install(tmp_path)
    _land(game)
    rep = tmp_path / "rep.json"
    base = ["--game", str(game), "world-landmark", "--mod-folder", WORLD]
    assert cli.main(base + ["--disc", "9", "--at", "16,-16", "--enters", str(DOOR), "--dry-run",
                            "--report-json", str(rep)]) == 0
    v = json.loads(rep.read_text(encoding="utf-8"))
    assert v["ok"] and v["world"] == 9013 and v["enters"] == DOOR and v["tiles"] > 0 and v["dry_run"]
    assert _script(game, "WORLD13").read_bytes() == TPL["us"]                 # a dry run writes nothing
    assert cli.main(base + ["--disc", "9", "--at", "16,-16", "--enters", str(DOOR)]) == 0
    capsys.readouterr()
    assert cli.main(base + ["--list"]) == 0
    assert "the way out of blank world 9013" in capsys.readouterr().out
    assert cli.main(base + ["--disc", "9", "--remove", "--at", "16,-16"]) == 0
    assert _script(game, "WORLD13").read_bytes() == TPL["us"]


# ---------------------------------------------------------------- the World tab's card
@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6", reason="GUI extra not installed")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _card(app, tmp_path, game, disc):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worldlandmark import LandmarkTool
    from ff9mapkit.workspace.worldview3d import WorldView3DPanel
    from ff9mapkit.world.forestedit import SoupIndex
    import numpy as np
    from .test_worldforest import Scripted
    empty = SoupIndex({"pos": np.zeros((0, 3)), "tris": np.zeros((0, 3), dtype=np.int64), "meta": [], "coast": [],
                       "blocks": []})
    run = Scripted(lambda kind, argv: {"ok": True, "dry_run": kind == "check", "world": 9013, "enters": DOOR,
                                       "tiles": 12, "route": "direct", "words": [], "warnings": [], "refused": None})
    state = {"disc": disc}
    tool = LandmarkTool(pick_palette("dark"), WorldView3DPanel(pick_palette("dark")), game_fn=lambda: game,
                        source_fn=lambda: game / WORLD, runner=run, drafts_root=tmp_path / "drafts", sync=True,
                        soup_fn=lambda folder: empty, disc_fn=lambda: state["disc"])
    tool.open_tool()
    return tool, run, state


def test_the_card_is_the_blank_world_s_way_out(app, tmp_path):
    from ff9mapkit.world import landmarkedit as LE
    game = _install(tmp_path)
    tool, run, state = _card(app, tmp_path, game, 9)
    assert tool.name_edit.isHidden() and tool.building_btn.isHidden()      # no name, no building there yet
    assert "the blank world's script" in tool.draft_lbl.text()
    tool.enters_box.setEditText(str(DOOR))
    tool.place(*AT, 3.0)
    tool._timer.stop()
    assert "open sea" in tool.verdict_lbl.text() and not run.argvs         # refused before Check
    _land(game)
    tool.world_changed()
    tool.enters_box.setEditText(str(DOOR))
    tool.place(*AT, 3.0)
    tool._timer.stop()
    tool._check()
    (argv,) = run.argvs
    i = argv.index("--report-json")
    assert argv[argv.index("world-landmark"):i] == LE.command(WORLD, AT, DOOR, dry_run=True, disc=9)
    assert argv[argv.index("--disc") + 1] == "9" and "--name" not in argv and "--building" not in argv
    assert "the way out of blank world 9013 into field 30951" in tool.verdict_lbl.text()
    state["disc"] = 1                                       # back on the game's own world: the row comes back
    tool.world_changed()
    assert not tool.name_edit.isHidden() and not tool.building_btn.isHidden()
    assert LE.remove_command(WORLD, AT, disc=9)[-2:] == ["--disc", "9"]
    assert "--disc" not in LE.command(WORLD, AT, DOOR) + LE.remove_command(WORLD, AT)


def test_the_tab_offers_the_landmark_card_on_a_blank_world(app, tmp_path):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worlddoc import BLANK_TOOLS, WorldDoc
    assert "landmark" in BLANK_TOOLS
    game = _install(tmp_path)                    # (registered, no land yet: the folder is listed all the same)
    doc = WorldDoc(pick_palette("dark"), game_path_fn=lambda: game, drafts_root=tmp_path / "drafts")
    doc.refresh(sync=True, folder=(game / WORLD, 9))
    doc.set_view_mode("3d", sync=True)
    act = doc.tool_actions["landmark"]
    assert act.isEnabled() and act.toolTip().startswith("The way out of this blank world")
    doc.refresh(sync=True, folder=(game / WORLD, 1))
    assert act.isEnabled() and act.toolTip().startswith("An enterable place")


def test_a_blank_world_s_script_does_not_shadow_another_folder_s_landmarks(tmp_path):
    """One folder owns the game's own world's scripts: a landmark is refused where another folder ships them. A
    blank world's script is not one of them -- it hides nothing -- so registering one in FF9CustomMap-world must
    not refuse a landmark of the game's own world in FF9CustomMap; a real WORLD11 copy there still does."""
    game = _install(tmp_path)
    assert LM._owner_conflict("FF9CustomMap", game) == []
    _own_world_landmark(game)
    assert [f for f, _eb_, _names in LM._owner_conflict("FF9CustomMap", game)] == [WORLD]


def test_remove_takes_the_way_out_off_an_island_that_has_an_object_of_its_own(tmp_path):
    """The island card writes an Object part with the island's ground. A way out never carries a building, so that
    Object is the land's own and remove goes ahead (C32's lab: remove refused it as "a building", and the blank
    world's script kept the trigger)."""
    game = _install(tmp_path)
    _land(game)
    obj = game / WORLD / M.override_relpath(9, 0, 0, "0_1", "Object")
    obj.parent.mkdir(parents=True, exist_ok=True)
    obj.write_bytes(b"the island's own object part")
    LM.place(AT, DOOR, mod_folder=WORLD, disc=9, game=game)
    rm = LM.remove(mod_folder=WORLD, at=AT, disc=9, game=game)
    assert rm["tiles"] > 0 and not rm["kept_building"] and obj.read_bytes() == b"the island's own object part"
    assert all(_script(game, "WORLD13", lang).read_bytes() == TPL[lang] for lang in TPL) and _events(game) == 0
