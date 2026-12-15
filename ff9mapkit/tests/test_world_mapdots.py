"""Dots on the world map for a mod's own places (``world/mapdots.py``, engine patch s175, editor rung C39): the pixel
math, the "visited" condition a landmark's case names, the MapLocations.txt line as the engine splits it, keeping
other lines when one is put or dropped, and the landmark verb writing, re-writing and taking out its dot."""
from __future__ import annotations

import json
import re

import pytest

from ff9mapkit import cli
from ff9mapkit.world import entrance as EN
from ff9mapkit.world import landmark as LM
from ff9mapkit.world import mapdots as MD
from ff9mapkit.world import navimap

from .test_world_landmark import _fake_author, _game
from .test_worldcoast import REAL_GAME, _pin  # noqa: F401  (the autouse install guard)

#: the engine's own token split (WorldConfiguration.LoadMapLocationFile, the same regex as Environment.txt's)
ENGINE_ARGS = re.compile(r"\s*(\[[^\]]*\]|[^\]][^\s]*)")


# ---------------------------------------------------------------- the pixels
def test_the_full_map_pixel_is_the_stock_scale():
    assert MD.full_map_pixel(106, -106) == (17, 17)                  # the Waystation, as the game drew it (C39 lab)
    assert MD.full_map_pixel(1100, -800) == (172, 125)               # ...and lab dot 61
    assert MD.full_map_pixel(1200, -600) == (188, 94)                # ...and lab dot 100
    assert MD.full_map_pixel(0, 0) == (0, 0)
    assert MD.full_map_pixel(1536, -1280) == (240, 200)              # the image's far corner
    assert MD.FULL_MAP_SCALE == (240 / 1536, 200 / 1280)


def test_the_mist_chart_pixel_is_the_fit_inside_its_window_and_none_outside():
    assert MD.mist_chart_pixel(1100, -800) == (123, 82)              # the lab's dot 61 (drawn there in game)
    assert MD.mist_chart_pixel(1200, -600) == (150, 28)
    assert MD.mist_chart_pixel(106, -106) is None                    # the far north-west: not on the Mist chart
    assert MD.mist_chart_pixel(645.0, -800) is None                  # west of its window
    assert MD.mist_chart_pixel(645.12, -800) is not None
    assert MD.mist_chart_pixel(1100, -428.0) is None                 # north of it
    assert MD.mist_chart_pixel(1100, -428.8) is not None


# ---------------------------------------------------------------- when a landmark counts as visited
def test_a_case_s_condition_is_the_bit_its_nameplate_reads():
    for case in range(61, 65):                                       # the stock range: the dot's own discovery bit
        bit = navimap.marker_bit(case - 1)
        assert MD.condition_for_case(case) == f"(GetEventGlobalByte({bit >> 3}) & {1 << (bit & 7)}) != 0"
        word, b = EN.explored_word_bit(case)
        assert word * 8 + b == bit == MD.discovery_bit(case - 1)
    assert MD.condition_for_case(61) == "(GetEventGlobalByte(99) & 16) != 0"   # bit 796, the lab's poke
    assert MD.condition_for_case(65) == "(GetEventGlobalByte(2006) & 1) != 0"  # the kit's extended words
    assert MD.condition_for_case(80) == "(GetEventGlobalByte(2007) & 128) != 0"
    assert MD.condition_for_case(81) == "(GetEventGlobalByte(2008) & 1) != 0"
    assert MD.condition_for_case(155) == f"(GetEventGlobalByte({2016 + (155 - 142) // 8}) & {1 << ((155 - 142) % 8)}) != 0"
    with pytest.raises(ValueError, match="vehicle"):
        MD.condition_for_case(92)
    with pytest.raises(ValueError):
        MD.discovery_bit(64)


# ---------------------------------------------------------------- the line, as the engine reads it
def test_a_line_splits_into_the_tokens_the_engine_reads():
    line = MD.dot_line(60, 106, -106, condition=MD.condition_for_case(61))
    assert line == ("Location 60 [Position=106.00,-106.00] [Map1=17,17] "
                    "[Condition=(GetEventGlobalByte(99) & 16) != 0]")              # no Mist-chart dot out there
    args = [m.group(1) for m in ENGINE_ARGS.finditer(line[len("Location "):].strip())]
    assert args == ["60", "[Position=106.00,-106.00]", "[Map1=17,17]",
                    "[Condition=(GetEventGlobalByte(99) & 16) != 0]"]               # the condition stays ONE token
    mist = MD.dot_line(100, 1200, -600, condition=MD.ALWAYS)
    assert "[Map0=150,28]" in mist and mist.endswith("[Condition=1 == 1]")
    assert MD.parse([mist])[100]["map0"] == (150, 28) and MD.parse([mist])[100]["position"] == (1200.0, -600.0)
    with pytest.raises(MD.MapDotRefused, match="off the world"):
        MD.dot_line(60, 1600, -10)
    with pytest.raises(MD.MapDotRefused, match="outside 0-254"):
        MD.dot_line(255, 10, -10)
    with pytest.raises(MD.MapDotRefused, match=r"cannot hold '\]'"):
        MD.dot_line(60, 10, -10, condition="a[0] == 1]")


def test_a_landmark_s_dot_by_mode():
    d = MD.landmark_dot(61, (106, -106))
    assert d["id"] == 60 and d["show"] == "visited" and d["full"] == (17, 17) and d["mist"] is None
    assert d["line"].endswith("[Condition=(GetEventGlobalByte(99) & 16) != 0]")
    a = MD.landmark_dot(70, (1100, -800), show="always")
    assert a["id"] == 69 and a["line"].endswith("[Condition=1 == 1]") and a["mist"] == (123, 82)
    assert MD.landmark_dot(61, (106, -106), show="off") is None
    with pytest.raises(MD.MapDotRefused, match="visited, always, off"):
        MD.landmark_dot(61, (106, -106), show="sometimes")
    assert "not on the disc-1 Mist chart" in MD.describe(d) and "once the party has entered it" in MD.describe(d)
    assert "patch s175" in MD.describe(a) and "always" in MD.describe(a)


# ---------------------------------------------------------------- the file: put and drop keep everything else
def test_put_replaces_one_id_s_line_and_keeps_the_rest(tmp_path):
    g = _game(tmp_path)
    path = MD.path_for("FF9CustomMap-world", g)
    assert not path.exists()
    r = MD.put("FF9CustomMap-world", MD.landmark_dot(61, (106, -106)), game=g)
    assert r["done"] == "written" and r["replaced"] is None
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("# Dots on the world map") and lines[1].startswith("Location 60 ")
    # a hand-written line and a comment, beside the kit's
    path.write_text(path.read_text(encoding="utf-8") + "# mine\nLocation 5 [Position=10,-10]\n", encoding="utf-8")
    again = MD.put("FF9CustomMap-world", MD.landmark_dot(61, (106, -106)), game=g)
    assert again["done"] == "unchanged"
    moved = MD.put("FF9CustomMap-world", MD.landmark_dot(61, (110, -120), show="always"), game=g)
    assert moved["done"] == "written" and moved["replaced"].startswith("Location 60 [Position=106.00")
    text = path.read_text(encoding="utf-8")
    assert text.count("Location 60 ") == 1 and "[Position=110.00,-120.00]" in text and "1 == 1" in text
    assert "# mine\nLocation 5 [Position=10,-10]" in text and text.index("Location 60") < text.index("Location 5")
    assert set(MD.dots("FF9CustomMap-world", g)) == {5, 60}
    plan = MD.drop("FF9CustomMap-world", 60, game=g, dry_run=True)
    assert plan["removed"] and "Location 60" in path.read_text(encoding="utf-8")     # a dry run writes nothing
    gone = MD.drop("FF9CustomMap-world", 60, game=g)
    assert gone["done"] == "written" and "Location 60" not in path.read_text(encoding="utf-8")
    assert "Location 5 " in path.read_text(encoding="utf-8")
    last = MD.drop("FF9CustomMap-world", 5, game=g)
    assert last["done"] == "deleted" and not path.exists()           # no Location line left: no file
    assert MD.drop("FF9CustomMap-world", 5, game=g)["done"] == "none"


# ---------------------------------------------------------------- the landmark verb
@pytest.fixture
def world(tmp_path, monkeypatch):
    g = _game(tmp_path, fields={"FF9CustomMap": (6500,)})

    def resolve(*, field=None, case=None, game=None):
        if field == 300:
            return {"case": 4, "field": 300, "note": "field 300 <- case 4"}
        raise ValueError(f"no overworld dispatch case leads to field {field}")
    monkeypatch.setattr(EN, "resolve_destination", resolve)
    monkeypatch.setattr(LM, "name_table", lambda mod, game=None: ["x"] * 61)
    monkeypatch.setattr(LM, "deployed", lambda mod, game=None, **k: [])
    monkeypatch.setattr(LM, "_donor_backed", lambda block, mod, **k: None)
    monkeypatch.setattr(EN, "author_entrance", _fake_author({}))
    return g


def test_a_named_place_plans_its_dot_and_a_nameless_or_stock_one_none(world):
    p = LM.plan((106.0, -106.0), 6500, mod_folder="FF9CustomMap-world", name="Waystation", game=world)
    assert p["dot"]["id"] == 60 and any("a dot on the world map's full map" in w for w in p["words"])
    off = LM.plan((106.0, -106.0), 6500, mod_folder="FF9CustomMap-world", name="Waystation", map_dot="off",
                  game=world)
    assert off["dot"] is None and any("no dot on the world map" in w for w in off["words"])
    bare = LM.plan((106.0, -106.0), 6500, mod_folder="FF9CustomMap-world", game=world)
    assert bare["dot"] is None and any("a dot on the world map, which shows the name" in w for w in bare["words"])
    assert LM.plan((400.0, -464.0), 300, mod_folder="FF9CustomMap-world", game=world)["dot"] is None   # stock's own
    with pytest.raises(LM.LandmarkRefused, match="map_dot is one of"):
        LM.plan((106.0, -106.0), 6500, mod_folder="FF9CustomMap-world", name="W", map_dot="maybe", game=world)


def test_placing_writes_the_dot_and_off_takes_it_back_out(world):
    path = MD.path_for("FF9CustomMap-world", world)
    dry = LM.place((106.0, -106.0), 6500, mod_folder="FF9CustomMap-world", name="Waystation", game=world,
                   dry_run=True)
    assert dry["dot"]["line"].startswith("Location 60 ") and not path.exists()     # a dry run writes nothing
    out = LM.place((106.0, -106.0), 6500, mod_folder="FF9CustomMap-world", name="Waystation", game=world)
    assert out["dot"]["done"] == "written" and MD.dots("FF9CustomMap-world", world)[60]["map1"] == (17, 17)
    out = LM.place((106.0, -106.0), 6500, mod_folder="FF9CustomMap-world", name="Waystation", map_dot="off",
                   game=world)
    assert out["dot"]["removed"] and not path.exists()
    nameless = LM.place((106.0, -106.0), 6500, mod_folder="FF9CustomMap-world", game=world)
    assert nameless["dot"] is None


def test_removing_a_landmark_takes_its_dot_out(world, monkeypatch):
    from ff9mapkit.world import mesh as M
    LM.place((106.0, -106.0), 6500, mod_folder="FF9CustomMap-world", name="Waystation", game=world)
    LM.place((400.0, -464.0), 6500, mod_folder="FF9CustomMap-world", name="Quay", case=70, game=world)
    assert set(MD.dots("FF9CustomMap-world", world)) == {60, 69}
    row = {"cell": (3, 3), "event": 1, "block": (1, 1), "route": "direct", "case": 61, "name": "Waystation",
           "enters": 6500, "world": None}
    monkeypatch.setattr(LM, "_find", lambda *a, **k: row)
    monkeypatch.setattr(LM, "_free_name", lambda *a, **k: [])
    monkeypatch.setattr(EN, "load_all_dispatchers", lambda game=None: {})
    monkeypatch.setattr(M, "deployed_override", lambda *a, **k: None)
    out = LM.remove(mod_folder="FF9CustomMap-world", name="Waystation", game=world)
    assert out["dot"]["removed"] and any("its dot off the world map (location 60)" in w for w in out["words"])
    assert set(MD.dots("FF9CustomMap-world", world)) == {69}         # the other landmark's dot stays


def test_the_command_says_and_reports_the_dot(world, capsys, tmp_path):
    rep = tmp_path / "v.json"
    base = ["--game", str(world), "world-landmark", "--mod-folder", "FF9CustomMap-world", "--at", "106,-106",
            "--enters", "6500", "--name", "Waystation"]
    assert cli.main(base + ["--dry-run", "--report-json", str(rep)]) == 0
    out = capsys.readouterr().out
    assert "would write its dot on the world map into" in out and "Location 60 [Position=106.00,-106.00]" in out
    v = json.loads(rep.read_text())
    assert v["dot"]["id"] == 60 and v["dot"]["show"] == "visited"
    assert cli.main(base + ["--map-dot", "always"]) == 0
    assert "wrote its dot on the world map" in capsys.readouterr().out
    assert MD.dots("FF9CustomMap-world", world)[60]["condition"] == "1 == 1"
    assert cli.main(base + ["--map-dot", "off"]) == 0
    assert "took its old dot off the world map" in capsys.readouterr().out
    assert MD.dots("FF9CustomMap-world", world) == {}


def test_the_listing_names_a_landmark_s_dot(world, monkeypatch, capsys):
    rows = [{"cell": (3, 3), "event": 1, "at": (112, -112), "block": (1, 1), "worlds": ["world00"],
             "enters": 30980, "case": 61, "route": "direct", "name": "Waystation", "dot": 60},
            {"cell": (12, 14), "event": 1, "at": (400, -464), "block": (6, 7), "worlds": ["world00"],
             "enters": 6500, "case": 62, "route": "direct", "name": "Quay", "dot": None}]
    monkeypatch.setattr(LM, "deployed", lambda mod, game=None, **k: rows)
    assert cli.main(["--game", str(world), "world-landmark", "--mod-folder", "FF9CustomMap-world", "--list"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert any('"Waystation"' in ln and "a dot on the world map (location 60)" in ln for ln in out)
    assert any('"Quay"' in ln and "dot" not in ln for ln in out)


def test_dots_for_landmarks_placed_before_dots_existed(world, monkeypatch, capsys):
    """``world-landmark --dots``: a named landmark the folder already holds gets its dot at its cell's middle; one
    that has a dot keeps it; a nameless or stock one gets none; ``--map-dot off`` takes them out."""
    rows = [{"cell": (3, 3), "event": 1, "at": (112, -112), "block": (1, 1), "worlds": ["world00"], "enters": 30980,
             "case": 61, "route": "direct", "name": "Waystation", "dot": None, "disc": 1, "world": None},
            {"cell": (12, 14), "event": 1, "at": (400, -464), "block": (6, 7), "worlds": ["world00"], "enters": 6500,
             "case": 70, "route": "direct", "name": "Quay", "dot": None, "disc": 1, "world": None},
            {"cell": (30, 20), "event": 1, "at": (976, -656), "block": (15, 10), "worlds": ["world00"],
             "enters": 4010, "case": None, "route": "direct", "name": None, "dot": None, "disc": 1, "world": None},
            {"cell": (5, 6), "event": 1, "at": (176, -208), "block": (2, 3), "worlds": ["world00"], "enters": 300,
             "case": 4, "route": "stock", "name": "Ice Cavern", "dot": None, "disc": 1, "world": None}]
    monkeypatch.setattr(LM, "deployed", lambda mod, game=None, **k: rows)
    MD.put("FF9CustomMap-world", MD.landmark_dot(70, (401.5, -470.25)), game=world)      # Quay: placed with its dot
    base = ["--game", str(world), "world-landmark", "--mod-folder", "FF9CustomMap-world", "--dots"]
    assert cli.main(base + ["--dry-run"]) == 0
    out = capsys.readouterr().out
    assert '"Waystation": would write Location 60 [Position=112.00,-112.00] [Map1=18,18]' in out
    assert '"Quay": already has its dot, kept' in out and "Ice Cavern" not in out
    assert set(MD.dots("FF9CustomMap-world", world)) == {69}                            # a dry run writes nothing
    assert cli.main(base) == 0
    capsys.readouterr()
    have = MD.dots("FF9CustomMap-world", world)
    assert set(have) == {60, 69} and have[69]["position"] == (401.5, -470.25)            # the exact one kept
    assert have[60]["condition"] == "(GetEventGlobalByte(99) & 16) != 0"
    assert cli.main(base + ["--map-dot", "off"]) == 0
    assert '"Waystation": dot taken out' in capsys.readouterr().out
    assert MD.dots("FF9CustomMap-world", world) == {}
