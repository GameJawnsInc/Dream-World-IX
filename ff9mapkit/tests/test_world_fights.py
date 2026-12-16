"""A mod's own fights on the world map (``world/fights.py``, engine patch s176, editor rung C40): the cell a point
falls in (wrapped as the engine wraps it), a landmass found from the folder's own ground, the Encounters.txt line as
the engine splits it, the game's own fights copied without their Friendly Monster, and the verb writing, listing and
taking out a set while keeping every other line."""
from __future__ import annotations

import json
import re
import struct
from types import SimpleNamespace

import pytest

from ff9mapkit import cli
from ff9mapkit.world import fights as F
from ff9mapkit.world.extract import encode_id
from ff9mapkit.world.mesh import MAGIC

from .test_world_landmark import _game
from .test_worldcoast import _pin  # noqa: F401  (the autouse install guard)

#: the engine's own token split (WorldConfiguration.LoadEncounterFile, the same regex as Environment.txt's)
ENGINE_ARGS = re.compile(r"\s*(\[[^\]]*\]|[^\]][^\s]*)")
GRASS = encode_id(0, 14, 0, 0)
CLIFF = encode_id(0, 14, 58, 0)
WALK_SKIP = 4078


@pytest.fixture(autouse=True)
def _words(monkeypatch):
    """Monster names come from the battle-location census of a real install: a test names them itself."""
    monkeypatch.setattr(F, "monsters", lambda scene, game=None: f"monsters of {scene}")


def _mesh(path, tris):
    """A minimal .ff9mesh (positions + tangents, unindexed): ``tris`` = ``[((x, z) * 3, idall)]`` block-local."""
    verts, tans = [], []
    for corners, idall in tris:
        for x, z in corners:
            verts += [float(x), 0.0, float(z)]
            tans += [float(idall), 0.0, 0.0, 1.0]
    n = len(verts) // 3
    data = MAGIC + struct.pack("<iiii", 1, n, n, 4) + struct.pack(f"<{len(verts)}f", *verts) \
        + struct.pack(f"<{len(tans)}f", *tans) + struct.pack(f"<{n}i", *range(n))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _square(cx, cz, idall=GRASS):
    """Two triangles filling block-local cell (cx, cz) (0-1 each: a block holds 2 x 2 cells)."""
    x0, z0 = cx * 32 + 4, -(cz * 32 + 4)
    x1, z1 = x0 + 24, z0 - 24
    return [(((x0, z0), (x1, z0), (x0, z1)), idall), (((x1, z0), (x1, z1), (x0, z1)), idall)]


def _block(game, folder, bx, by, cells, *, disc=1, idall=GRASS):
    tris = [t for c in cells for t in _square(*c, idall=idall)]
    _mesh(game / folder / "FF9_Data" / "WorldMap" / f"Disc{disc}" / "0_1" / f"r{by}" / f"Block[{bx}][{by}] Terrain.ff9mesh",
          tris)


@pytest.fixture
def world(tmp_path):
    g = _game(tmp_path)
    w = "FF9CustomMap-world"
    _block(g, w, 1, 1, [(0, 0), (1, 0), (1, 1)])           # an island over cells (2,2) (3,2) (3,3) ...
    _block(g, w, 2, 1, [(0, 0)])                            # ... and (4,2)
    _block(g, w, 5, 5, [(0, 0), (1, 1)])                    # a second island: (10,10) and (11,11) (diagonal)
    _block(g, w, 8, 8, [(0, 0)], idall=CLIFF)               # cliff only: no walkable ground
    _block(g, w, 9, 9, [(0, 0)], idall=WALK_SKIP)           # a walk-skip id (a building's render tiles)
    _block(g, w, 23, 3, [(1, 0)])                           # land across the x seam: (47,6) ...
    _block(g, w, 0, 3, [(0, 0)])                            # ... and (0,6)
    _block(g, w, 1, 1, [(0, 0), (1, 0), (1, 1)], disc=9)    # the blank world's own copy
    return g


# ---------------------------------------------------------------- cells
def test_a_point_names_its_cell_wrapped_as_the_engine_wraps_it():
    assert F.cell_of(106, -106) == (3, 3)                   # the Waystation (C40 lab's island)
    assert F.cell_of(0, 0) == (0, 0)
    assert F.cell_of(-10, -5) == (47, 0)                    # west of the seam -> the last column
    assert F.cell_of(1540, -1285) == (0, 0)                 # past both edges
    assert F.cell_of(1535.9, -1279.9) == (47, 39)


def test_cells_ride_the_line_as_runs_per_row_and_read_back():
    cells = [(3, 2), (4, 2), (2, 3), (3, 3), (4, 3), (5, 3), (9, 3), (2, 5)]
    tok = F.cells_token(cells)
    assert tok == "2:3-4;3:2-5,9;5:2"
    assert F.parse_cells(tok) == set(cells)


def test_the_line_splits_as_the_engine_splits_it_and_refuses_what_it_would():
    line = F.fight_line("land-3-2", [(3, 2), (4, 2)], [360, 361], topographs=[0, 37], rate=36)
    assert line == "Encounter land-3-2 [Cells=2:3-4] [Scenes=360,361] [Topographs=0,37] [Rate=36]"
    args = [m.group(1) for m in ENGINE_ARGS.finditer(line[len("Encounter "):].strip())]
    assert args == ["land-3-2", "[Cells=2:3-4]", "[Scenes=360,361]", "[Topographs=0,37]", "[Rate=36]"]
    assert "[Pattern=2]" in F.fight_line("a", [(0, 0)], [1, 2, 3, 4], pattern=2)
    assert "[World=blank]" in F.fight_line("a", [(0, 0)], [1], world="blank")
    for bad in (dict(name="two words"), dict(scenes=[]), dict(scenes=[1, 2, 3, 4, 5]), dict(scenes=[0]),
                dict(pattern=1), dict(cells=[]), dict(cells=[(48, 0)]), dict(rate=256), dict(world="disc4"),
                dict(condition="a ] b")):
        kw = dict(name="a", cells=[(0, 0)], scenes=[1])
        kw.update(bad)
        with pytest.raises(F.FightsRefused):
            F.fight_line(kw.pop("name"), kw.pop("cells"), kw.pop("scenes"), **kw)


def test_how_often_is_a_named_pace_or_a_ratio():
    assert F.rate_value("normal")[0] == 16 and F.rate_value("very-often")[0] == 64
    assert F.rate_value("rarely") == (4, "half as often as usual")
    assert F.rate_value(0)[1] == "never"
    assert F.rate_value("100")[0] == 100
    for bad in ("sometimes", -1, 256):
        with pytest.raises(F.FightsRefused):
            F.rate_value(bad)


# ---------------------------------------------------------------- the land
def test_the_land_is_every_cell_of_the_folder_s_ground_joined_to_the_click(world):
    the_land = F.land("FF9CustomMap-world", (106, -106), game=world)
    assert the_land["cells"] == [(2, 2), (3, 2), (4, 2), (3, 3)]
    assert the_land["topographs"] == [0] and the_land["ground"] == 0 and the_land["name"] == "land-2-2"
    diag = F.land("FF9CustomMap-world", (330, -330), game=world)        # 8-way: a diagonal neighbour joins
    assert diag["cells"] == [(10, 10), (11, 11)]
    seam = F.land("FF9CustomMap-world", (10, -200), game=world)         # across x = 0 / 1536
    assert sorted(seam["cells"]) == [(0, 6), (47, 6)]
    near = F.land("FF9CustomMap-world", (130, -98), game=world)         # a click a cell off the land snaps on
    assert near["cells"] == the_land["cells"]
    blank = F.land("FF9CustomMap-world", (106, -106), game=world, disc=9)
    assert blank["cells"] == [(2, 2), (3, 2), (3, 3)]                   # the blank world's own ground


def test_no_land_no_fights(world):
    for at in ((700, -700), (530, -530), (594, -594)):                  # open sea; cliff only; walk-skip tiles only
        with pytest.raises(F.FightsRefused, match="no land of FF9CustomMap-world's"):
            F.land("FF9CustomMap-world", at, game=world)


def test_land_running_on_past_the_cap_is_stock_land_and_refused(world, monkeypatch):
    monkeypatch.setattr(F, "MAX_CELLS", 2)
    with pytest.raises(F.FightsRefused, match="runs on past 2 cells"):
        F.land("FF9CustomMap-world", (106, -106), game=world)


# ---------------------------------------------------------------- the game's own fights
def _fake_table(monkeypatch):
    from ff9mapkit.world import worldpack as WP
    recs = [SimpleNamespace(scene=[1, 1, 1, 1], pattern=0, pad=1, topograph=63, fog=1)    # mist twins: not listed
            for _ in range(WP.ENCOUNT_COUNT)]
    z0 = WP.zone_slice(0)
    recs[z0.start] = SimpleNamespace(scene=[360, 360, 360, 364], pattern=1, pad=0, topograph=0, fog=0)
    recs[z0.start + 1] = SimpleNamespace(scene=[361, 361, 361, 364], pattern=1, pad=1, topograph=0, fog=1)
    z11 = WP.zone_slice(11)
    recs[z11.start] = SimpleNamespace(scene=[290, 680, 218, 70], pattern=0, pad=0, topograph=17, fog=0)
    specials = [[z0.start + 2] + [WP.SPECIAL_EMPTY] * 11] + [[WP.SPECIAL_EMPTY] * 12] * 8   # zone 0's fog twin
    monkeypatch.setattr(WP, "load_discmr", lambda disc=1, game=None: SimpleNamespace(encounters=recs,
                                                                                       specials=specials))
    monkeypatch.setattr(F, "place_names", lambda game=None, lang="us": {0: "Gunitas Basin", 1: "Melda Plains",
                                                                          27: "Desert"})


def test_a_copied_record_leaves_its_friendly_monster_to_its_sidequest(monkeypatch):
    _fake_table(monkeypatch)
    rows = {(s["zone"], s["topograph"]): s for s in F.stock_sets()}
    mist = rows[(0, 0)]
    assert mist["scenes"] == [360, 360, 360, 360] and mist["friendly"] == 364
    assert mist["place"] == "Gunitas Basin / Melda Plains" and mist["ground"] == "grass" and mist["areas"] == [0, 1]
    desert = rows[(11, 17)]
    assert desert["scenes"] == [290, 680, 218, 70] and desert["friendly"] is None and desert["pattern"] == 0
    assert set(rows) == {(0, 0), (11, 17)}                              # one row per zone and ground, clear sky
    with pytest.raises(F.FightsRefused, match="has no fights on snow"):
        F.stock_set_for(0, 27)


def test_plan_like_a_region_copies_its_record_on_the_land_s_own_ground(world, monkeypatch):
    _fake_table(monkeypatch)
    p = F.plan("FF9CustomMap-world", (106, -106), like=1, rate="often", game=world)
    assert p["line"] == ("Encounter land-2-2 [Cells=2:2-4;3:3] [Scenes=360,360,360,360] [Pattern=1] [Topographs=0] "
                         "[Rate=36]")
    assert "like the grass of Gunitas Basin / Melda Plains (area 1, zone 0, topograph 0)" in p["words"][1]
    assert any("Friendly Monster (monsters of 364) is left out" in w for w in p["words"])
    assert p["words"][-1] == "how often: half again as often as usual"
    with pytest.raises(F.FightsRefused, match="--like takes an area 0-63"):
        F.plan("FF9CustomMap-world", (106, -106), like=64, game=world)
    with pytest.raises(F.FightsRefused, match="one of them"):
        F.plan("FF9CustomMap-world", (106, -106), game=world)


def test_plan_your_own_scenes_knows_the_game_s_battles_and_a_folder_s(world):
    p = F.plan("FF9CustomMap-world", (106, -106), scenes=[67, 360], game=world)
    assert p["line"].endswith("[Scenes=67,360] [Topographs=0] [Rate=16]") and p["pattern"] is None
    with pytest.raises(F.FightsRefused, match="battle scene 9999: not one the game or a loaded folder knows"):
        F.plan("FF9CustomMap-world", (106, -106), scenes=[9999], game=world)
    (world / "FF9CustomMap" / "DictionaryPatch.txt").write_text("BattleScene 9999 MY_FIGHT 1\n", encoding="utf-8")
    assert "9999" in F.plan("FF9CustomMap-world", (106, -106), scenes=[9999], game=world)["line"]
    blank = F.plan("FF9CustomMap-world", (106, -106), scenes=[67], disc=9, game=world)
    assert blank["line"].endswith("[World=blank]")


# ---------------------------------------------------------------- the file
def test_put_replaces_its_own_line_keeps_others_and_refuses_an_overlap(world):
    path = F.path_for("FF9CustomMap-world", world)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# hand made\nEncounter far-away [Cells=30:1] [Scenes=5]\nEnvironment line\n", encoding="utf-8")
    p = F.plan("FF9CustomMap-world", (106, -106), scenes=[67], game=world)
    assert F.put("FF9CustomMap-world", p, game=world, dry_run=True)["done"] == "written"
    assert "land-2-2" not in path.read_text(encoding="utf-8")           # a dry run writes nothing
    out = F.put("FF9CustomMap-world", p, game=world)
    text = path.read_text(encoding="utf-8").splitlines()
    assert text == ["# hand made", "Encounter far-away [Cells=30:1] [Scenes=5]", "Environment line", p["line"]]
    assert out["replaced"] is None
    p2 = F.plan("FF9CustomMap-world", (106, -106), scenes=[68], rate="rarely", game=world)
    out2 = F.put("FF9CustomMap-world", p2, game=world)
    assert out2["replaced"] == p["line"] and path.read_text(encoding="utf-8").splitlines()[-1] == p2["line"]
    assert F.put("FF9CustomMap-world", p2, game=world)["done"] == "unchanged"
    p3 = F.plan("FF9CustomMap-world", (106, -106), scenes=[69], name="other", game=world)
    with pytest.raises(F.FightsRefused, match="set 'land-2-2' already holds 4 of this land's cells"):
        F.put("FF9CustomMap-world", p3, game=world)
    assert F.set_at("FF9CustomMap-world", (106, -106), game=world) == "land-2-2"
    assert F.set_at("FF9CustomMap-world", (106, -106), game=world, world="blank") is None
    gone = F.drop("FF9CustomMap-world", "land-2-2", game=world)
    assert gone["removed"] == [p2["line"]] and path.is_file()           # the hand-made lines stay
    F.drop("FF9CustomMap-world", "far-away", game=world)
    assert not path.is_file()                                           # no Encounter line left: the file goes


def test_the_verb_writes_lists_and_takes_out_a_set(world, capsys, tmp_path):
    base = ["--game", str(world), "world-fights", "--mod-folder", "FF9CustomMap-world"]
    rj = tmp_path / "r.json"
    assert cli.main(base + ["--at", "106,-106", "--scenes", "67", "--rate", "very-often", "--dry-run",
                            "--report-json", str(rj)]) == 0
    out = capsys.readouterr().out
    assert "PLAN (dry run -- nothing written): 'land-2-2'" in out and "twice as often as usual" in out
    assert "[Scenes=67] [Topographs=0] [Rate=64]" in out
    doc = json.loads(rj.read_text(encoding="utf-8"))
    assert doc["ok"] and doc["plan"]["rate"] == 64 and doc["land"]["cells"] == [[2, 2], [3, 2], [4, 2], [3, 3]]
    assert not F.path_for("FF9CustomMap-world", world).exists()
    assert cli.main(base + ["--at", "106,-106", "--scenes", "67"]) == 0
    assert "re-enter the world map" in capsys.readouterr().out
    assert cli.main(base + ["--list"]) == 0
    assert "land-2-2: 4 cells, rate 16: monsters of 67" in capsys.readouterr().out
    assert cli.main(base + ["--at", "700,-700", "--scenes", "67", "--report-json", str(rj)]) == 2
    assert json.loads(rj.read_text(encoding="utf-8"))["refused"]["gate"] == "fights"
    assert "no land of" in capsys.readouterr().err
    assert cli.main(base + ["--remove", "--at", "100,-70"]) == 0
    assert "took fight set 'land-2-2' out" in capsys.readouterr().out
    assert not F.path_for("FF9CustomMap-world", world).exists()
    assert cli.main(base + ["--remove", "--at", "100,-70"]) == 2
