"""The front door for an enterable place on the world map (``world-landmark``, ``world/landmark.py``): where the
trigger tiles go, which lane a destination takes, which nameplate case a name gets, when a building is stamped
render-only, the refusals that stop a landmark that would not work, the command, and (install-gated) the read-back
of what a folder holds."""
from __future__ import annotations

import json
import warnings
from pathlib import Path

import pytest

from ff9mapkit import cli
from ff9mapkit.world import entrance as EN
from ff9mapkit.world import landmark as LM

from .test_worldcoast import REAL_GAME, _pin  # noqa: F401  (the autouse install guard; the install resolved first)


def _game(tmp_path, folders=("FF9CustomMap", "FF9CustomMap-world"), fields=None) -> Path:
    """A scratch game folder: a Memoria.ini naming ``folders``, each with its DictionaryPatch."""
    g = tmp_path / "game"
    (g / "StreamingAssets").mkdir(parents=True, exist_ok=True)
    (g / "Memoria.ini").write_text("[Mod]\nFolderNames = " + ", ".join(f'"{f}"' for f in folders) + "\n",
                                   encoding="utf-8")
    for f in folders:
        (g / f).mkdir(exist_ok=True)
        lines = [f"FieldScene {i} 11 57 NAME {i}" for i in (fields or {}).get(f, ())]
        (g / f / "DictionaryPatch.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return g


# ---------------------------------------------------------------- where: the cell and the trigger tiles
def test_a_world_point_names_its_cell():
    assert LM.cell_for((400.0, -464.0)) == (12, 14)
    assert LM.cell_for((0.0, 0.0)) == (0, 0)
    assert LM.cell_for((1536.0 + 40.0, -40.0)) == (1, 1)             # a point past the seam is the point it folds to
    assert EN.cell_world_center(12, 14) == (400, -464)               # (the verb's own frame agrees)


def test_the_trigger_cluster_stays_inside_the_cell():
    assert LM.trigger_for((400.0, -464.0)) == ((400.0, -464.0), 14.0, 0.0)        # the cell's middle: the full cluster
    centre, radius, moved = LM.trigger_for((392.0, -456.0))                        # off-centre: as wide as fits
    assert centre == (392.0, -456.0) and radius == 8.0 and moved == 0.0
    centre, radius, moved = LM.trigger_for((385.0, -449.0))                        # at the corner: pulled in
    assert centre == (392.0, -456.0) and radius == 8.0 and round(moved, 2) == 9.9
    for at in ((385.0, -449.0), (415.5, -479.0), (400.0, -449.5), (399.0, -470.0)):
        (tx, tz), r, _m = LM.trigger_for(at)
        assert 384.0 <= tx - r and tx + r <= 416.0 and -480.0 <= tz - r and tz + r <= -448.0, at
        assert r >= LM.TRIGGER_LEAST


# ---------------------------------------------------------------- the name's case
def test_a_name_takes_the_lowest_free_case_and_keeps_the_one_it_has():
    stock = ["Dummy"] + [f"Place {k}" for k in range(1, 61)]         # 61 entries: cases 0-60, as stock ships
    assert LM.free_case(stock, "Lamplight") == (61, False)
    table = stock + ["Lamplight", "  ?  ", "Quay"]                    # 61 = Lamplight, 62 = a gap, 63 = Quay
    assert LM.free_case(table, "Lamplight") == (61, True)             # the same landmark again
    assert LM.free_case(table, "Quay") == (63, True)
    assert LM.free_case(table, "Farthing") == (62, False)             # the gap is free
    assert LM.free_case(table, "Farthing", taken={62}) == (64, False) # ...unless a deployed trigger summons it
    cases = LM.virgin_cases()
    assert cases[0] == 61 and cases[-1] == 155 and not {91, 92, 93} & set(cases) and len(cases) == 92
    full = stock + [f"N{c}" for c in range(61, 156)]
    with pytest.raises(LM.LandmarkRefused, match="every nameplate case is given out"):
        LM.free_case(full, "One more")


# ---------------------------------------------------------------- what the stack registers, and who owns the scripts
def test_registered_fields_reads_every_folder_the_game_loads(tmp_path):
    g = _game(tmp_path, fields={"FF9CustomMap": (6500, 4010), "FF9CustomMap-world": (6500, 30003)})
    (g / "Stray").mkdir()
    (g / "Stray" / "DictionaryPatch.txt").write_text("FieldScene 9999 1 1 X 1\n", encoding="utf-8")
    reg = LM.registered_fields(g)
    assert reg == {6500: "FF9CustomMap", 4010: "FF9CustomMap", 30003: "FF9CustomMap-world"}   # first folder wins
    assert 9999 not in reg                               # a folder the game does not load registers nothing


def test_one_folder_owns_the_world_s_scripts(tmp_path, monkeypatch):
    g = _game(tmp_path, fields={"FF9CustomMap": (6500,)})
    monkeypatch.setattr(LM, "name_table", lambda mod, game=None: ["x"] * 61)
    monkeypatch.setattr(LM, "deployed", lambda mod, game=None: [])
    kw = dict(mod_folder="FF9CustomMap", name="Lamplight", game=g, route="direct")
    assert LM.plan((400.0, -464.0), 6500, **kw)["case"] == 61        # nobody else ships them: fine
    eb = g / "FF9CustomMap-world" / LM._EB_WORLD / "us"
    eb.mkdir(parents=True)
    (eb / "EVT_WORLD_WORLD09.eb.bytes").write_bytes(b"x")
    with pytest.raises(LM.LandmarkRefused, match="FF9CustomMap-world already ships world scripts") as exc:
        LM.plan((400.0, -464.0), 6500, **kw)
    assert "--mod-folder FF9CustomMap-world" in str(exc.value)
    assert LM.plan((400.0, -464.0), 6500, allow_shadow=True, **kw)["case"] == 61
    assert LM.plan((400.0, -464.0), 6500, **{**kw, "mod_folder": "FF9CustomMap-world"})["case"] == 61   # the owner


# ---------------------------------------------------------------- the lanes
@pytest.fixture
def world(tmp_path, monkeypatch):
    g = _game(tmp_path, fields={"FF9CustomMap": (6500,)})

    def resolve(*, field=None, case=None, game=None):
        if field == 300:
            return {"case": 4, "field": 300, "note": "field 300 <- case 4"}
        raise ValueError(f"no overworld dispatch case leads to field {field}")
    monkeypatch.setattr(EN, "resolve_destination", resolve)
    monkeypatch.setattr(LM, "name_table", lambda mod, game=None: ["x"] * 61)
    monkeypatch.setattr(LM, "deployed", lambda mod, game=None: [])
    monkeypatch.setattr(LM, "_donor_backed", lambda block, mod, **k: None)
    return g


def test_a_stock_place_rides_the_game_s_own_entrance(world):
    p = LM.plan((400.0, -464.0), 300, mod_folder="FF9CustomMap-world", game=world)
    assert p["route"] == "stock" and p["case"] == 4
    assert p["kwargs"]["field"] == 300 and "direct_field" not in p["kwargs"] and "nameplate_name" not in p["kwargs"]
    assert p["kwargs"]["cell"] == (12, 14) and p["kwargs"]["trigger_radius"] == 14.0
    with pytest.raises(LM.LandmarkRefused, match="is a stock place: it shows the game's own name"):
        LM.plan((400.0, -464.0), 300, mod_folder="FF9CustomMap-world", name="Mine", game=world)
    with pytest.raises(LM.LandmarkRefused, match="--walk-on is for a custom field"):
        LM.plan((400.0, -464.0), 300, mod_folder="FF9CustomMap-world", walk_on=True, game=world)


def test_a_named_custom_place_gets_the_native_nameplate_on_a_free_case(world):
    p = LM.plan((400.0, -464.0), 6500, mod_folder="FF9CustomMap-world", name="  The   Waystation ", game=world)
    k = p["kwargs"]
    assert p["route"] == "direct" and p["case"] == 61 and p["name"] == "The Waystation"
    assert k["direct_field"] == 6500 and k["nameplate_name"] == "The Waystation" and k["nameplate_case"] == 61
    assert "prompt" not in k and "field" not in k        # the nameplate lane owns its own Confirm gate
    assert any("the lowest free one" in w and "Confirm to enter" in w for w in p["words"])
    with pytest.raises(LM.LandmarkRefused, match="not a nameplate case"):
        LM.plan((400.0, -464.0), 6500, mod_folder="FF9CustomMap-world", name="X", case=92, game=world)
    assert LM.plan((400.0, -464.0), 6500, mod_folder="FF9CustomMap-world", name="X", case=70, game=world)["case"] == 70


def test_a_nameless_custom_place_waits_for_confirm_and_walk_on_warns(world):
    p = LM.plan((400.0, -464.0), 6500, mod_folder="FF9CustomMap-world", game=world)
    assert p["kwargs"]["prompt"] is True and "nameplate_name" not in p["kwargs"] and not p["warnings"]
    w = LM.plan((400.0, -464.0), 6500, mod_folder="FF9CustomMap-world", walk_on=True, game=world)
    assert "prompt" not in w["kwargs"] and any("co-op" in x for x in w["warnings"])


def test_an_unregistered_field_is_refused_before_anything_is_written(world):
    with pytest.raises(LM.LandmarkRefused, match="field 31999 is not registered in any folder the game loads") as exc:
        LM.plan((400.0, -464.0), 31999, mod_folder="FF9CustomMap-world", game=world)
    assert "black screen" in str(exc.value) and "--id 31999" in str(exc.value)
    with pytest.raises(LM.LandmarkRefused, match="not a place the stock world map enters"):
        LM.plan((400.0, -464.0), 6500, mod_folder="FF9CustomMap-world", route="stock", game=world)


def test_a_building_is_seated_and_stamped_render_only_where_the_block_needs_it(world, tmp_path, monkeypatch):
    obj = tmp_path / "tower.obj"
    obj.write_text("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n", encoding="utf-8")
    p = LM.plan((400.0, -464.0), 6500, mod_folder="FF9CustomMap-world", building=str(obj), game=world)
    b = p["kwargs"]["building"]
    assert b["obj"] == str(obj) and b["at"] == (400.0, -464.0) and b["seat"] and b["keep_block"]
    assert b["idall"] is None and b["texture"] is True   # a bare block; no UVs in the OBJ -> stock tiles stamped
    obj.write_text("v 0 0 0\nvt 0 0\nf 1/1 1/1 1/1\n", encoding="utf-8")
    monkeypatch.setattr(LM, "_donor_backed", lambda block, mod, **k: "the block rides a donor prefab")
    p = LM.plan((400.0, -464.0), 6500, mod_folder="FF9CustomMap-world", building=str(obj),
                building_at=(404.0, -460.0), game=world)
    b = p["kwargs"]["building"]
    assert b["idall"] == LM.RENDER_ONLY_IDALL == 4078 and b["texture"] is False and b["at"] == (404.0, -460.0)
    assert any("render-only" in w for w in p["words"])
    with pytest.raises(LM.LandmarkRefused, match="is not a file"):
        LM.plan((400.0, -464.0), 6500, mod_folder="FF9CustomMap-world", building=str(tmp_path / "no.obj"), game=world)
    with pytest.raises(LM.LandmarkRefused, match="give the OBJ too"):
        LM.plan((400.0, -464.0), 6500, mod_folder="FF9CustomMap-world", building_at=(1.0, 2.0), game=world)


def test_a_donor_backed_block_is_one_with_a_sidecar_in_the_stack(tmp_path, monkeypatch):
    from ff9mapkit.world import extract as W
    from ff9mapkit.world import mesh as M
    g = _game(tmp_path)

    def no_stock(*a, **k):
        raise FileNotFoundError("open ocean")
    monkeypatch.setattr(W, "read_block", no_stock)
    assert LM._donor_backed((6, 7), "FF9CustomMap-world", disc=1, game=g) is None
    side = g / "FF9CustomMap" / M.donor_sidecar_relpath(1, 6, 7)
    side.parent.mkdir(parents=True)
    side.write_text("0,0", encoding="utf-8")
    assert "FF9CustomMap's Donor.txt" in LM._donor_backed((6, 7), "FF9CustomMap-world", disc=1, game=g)
    monkeypatch.setattr(W, "read_block", lambda *a, **k: object())
    assert "stock Object" in LM._donor_backed((1, 1), "FF9CustomMap-world", disc=1, game=g)


# ---------------------------------------------------------------- the command
def _fake_author(captured):
    def fake(**kw):
        captured.update(kw)
        return {"cell": list(kw["cell"]), "tag_hex": "0x8E31", "block": [6, 7], "case": kw.get("nameplate_case"),
                "field": kw.get("direct_field") or kw.get("field"), "dest_note": "", "event": 1,
                "dispatchers_written": [{"name": f"evt_world_world0{k}"} for k in range(9)],
                "dispatchers_skipped": [], "langs": list(EN.LANGS), "tiles_set": 40, "backups": [],
                "dry_run": kw["dry_run"], "notes": ["POOR SPOT: half of it is river"],
                "terrain_override": None if kw["dry_run"] else "T.ff9mesh"}
    return fake


def test_the_command_says_its_plan_in_words(world, monkeypatch, capsys, tmp_path):
    captured = {}
    monkeypatch.setattr(EN, "author_entrance", _fake_author(captured))
    rep = tmp_path / "v.json"
    argv = ["--game", str(world), "world-landmark", "--mod-folder", "FF9CustomMap-world", "--at", "400", "-464",
            "--enters", "6500", "--name", "Waystation", "--dry-run", "--report-json", str(rep)]
    assert cli.main(argv) == 0
    out = capsys.readouterr().out
    assert 'PLAN (dry run -- nothing written): a landmark "Waystation"' in out
    assert "at world (400, -464): cell (12, 14)" in out and 'under the nameplate "Waystation": case 61' in out
    assert "9 world states x 7 languages" in out and "40 ground triangles would become its trigger tiles" in out
    assert "!! POOR SPOT" in out and "RELAUNCH" not in out
    assert captured["dry_run"] is True and captured["nameplate_case"] == 61 and captured["cell"] == (12, 14)
    v = json.loads(rep.read_text())
    assert v["ok"] and v["dry_run"] and v["case"] == 61 and v["route"] == "direct" and v["name"] == "Waystation"
    assert v["cell"] == [12, 14] and v["warnings"] == ["POOR SPOT: half of it is river"]
    assert cli.main(argv[:-3] + ["--report-json", str(rep)]) == 0    # for real: the apply note
    out = capsys.readouterr().out
    assert 'placed a landmark "Waystation"' in out and "RELAUNCH the game to apply" in out
    assert captured["dry_run"] is False


def test_the_command_refuses_in_words_and_reports_it(world, capsys, tmp_path):
    rep = tmp_path / "v.json"
    argv = ["--game", str(world), "world-landmark", "--mod-folder", "FF9CustomMap-world", "--at", "400,-464",
            "--enters", "31999", "--report-json", str(rep)]
    assert cli.main(argv) == 2
    assert "is not registered in any folder the game loads" in capsys.readouterr().err
    v = json.loads(rep.read_text())
    assert not v["ok"] and v["refused"]["gate"] == "landmark" and "black screen" in v["refused"]["message"]
    assert cli.main(["--game", str(world), "world-landmark", "--mod-folder", "FF9CustomMap-world"]) == 2
    assert "--at WX,WZ --enters FIELD (or --list)" in capsys.readouterr().err


def test_the_listing_says_what_a_folder_holds(world, monkeypatch, capsys):
    rows = [{"cell": (12, 14), "event": 1, "at": (400, -464), "block": (6, 7), "worlds": ["world00", "world09"],
             "enters": 6500, "case": 61, "route": "direct", "name": "Waystation"},
            {"cell": (20, 9), "event": 1, "at": (656, -304), "block": (10, 4), "worlds": ["world09"],
             "enters": 300, "case": 4, "route": "stock", "name": "Ice Cavern"}]
    monkeypatch.setattr(LM, "deployed", lambda mod, game=None: rows)
    assert cli.main(["--game", str(world), "world-landmark", "--mod-folder", "FF9CustomMap-world", "--list"]) == 0
    out = capsys.readouterr().out
    assert "2 landmarks in FF9CustomMap-world" in out
    assert 'cell (12, 14) about world (400, -464), block (6, 7): "Waystation" -> field 6500 (custom, nameplate ' \
           'case 61; in 2 world states)' in out
    assert "Ice Cavern -> field 300 (the game's own entrance; in 1 world state)" in out
    monkeypatch.setattr(LM, "deployed", lambda mod, game=None: [])
    assert cli.main(["--game", str(world), "world-landmark", "--mod-folder", "FF9CustomMap-world", "--list"]) == 0
    assert "holds no landmarks" in capsys.readouterr().out


# ---------------------------------------------------------------- the read-back, on the install's own dispatchers
def test_deployed_reads_a_folder_s_landmarks_back_out_of_its_dispatchers(tmp_path, monkeypatch):
    if REAL_GAME is None:
        warnings.warn("the landmark read-back went unchecked on real dispatchers: no FF9 install + UnityPy. Re-run "
                      "in the MAIN repo (C:/gd/Dream-World-IX/ff9mapkit).", UserWarning)
        pytest.skip("needs the FF9 install + UnityPy")
    from ff9mapkit.eb import edit as E
    real = EN.load_all_dispatchers(REAL_GAME)
    us = {n: L["us"] for n, L in real.items() if "us" in L}
    g = _game(tmp_path)                                  # the scratch game: nothing is written into the install
    eb = g / "W" / LM._EB_WORLD / "us"
    eb.mkdir(parents=True)
    named = EN.entrance_func_body_direct(6500, world_state=9009, prompt=True, nameplate=True, nameplate_case=61,
                                         explored_case=61, dispatchers=us)
    plain = EN.entrance_func_body_direct(4010, world_state=9009, prompt=True, dispatchers=us)
    stock = EN.entrance_func_body(4, dispatchers=us)
    out = us["evt_world_world09"]
    for cell, body in (((12, 14), named), ((30, 20), plain), ((5, 6), stock)):
        out = E.add_function(out, 0, EN.pack_cell_tag(*cell, 1), body)
    (eb / "EVT_WORLD_WORLD09.eb.bytes").write_bytes(out)
    (eb / "EVT_WORLD_WORLD00.eb.bytes").write_bytes(E.add_function(us["evt_world_world00"], 0,
                                                                   EN.pack_cell_tag(12, 14, 1), named))
    monkeypatch.setattr(EN, "load_all_dispatchers", lambda game=None: real)
    monkeypatch.setattr(LM, "name_table", lambda mod, game=None: ["x"] * 61 + ["Waystation"])
    from ff9mapkit.world import locate
    a2f = locate.case_to_fields(game=REAL_GAME)
    monkeypatch.setattr(locate, "case_to_fields", lambda game=None: a2f)
    rows = {r["cell"]: r for r in LM.deployed("W", game=g)}
    assert set(rows) == {(12, 14), (30, 20), (5, 6)}     # stock's own entrances are not listed: only the folder's
    a = rows[(12, 14)]
    assert (a["enters"], a["case"], a["route"], a["name"]) == (6500, 61, "direct", "Waystation")
    assert a["at"] == (400, -464) and a["block"] == (6, 7) and sorted(a["worlds"]) == ["world00", "world09"]
    b = rows[(30, 20)]
    assert (b["enters"], b["case"], b["route"], b["name"]) == (4010, None, "direct", None)
    c = rows[(5, 6)]
    assert (c["enters"], c["case"], c["route"]) == (300, 4, "stock")
