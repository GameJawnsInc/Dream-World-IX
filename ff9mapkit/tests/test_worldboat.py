"""A boat of your own on the world map (rung C44): world/boat.py and `world-boat`.

The scripts the boat is written into are the game's own world dispatchers, read from the install (no game bytes are
in the repo): those tests skip without one. The in-game proof (board, sail, land, the parked place across reloads) is
``studies/overworld-editor/c44_lab.py``; its numbers are in C44.md.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from ff9mapkit import cli, flags
from ff9mapkit.world import boat as B

FOLDER = "FF9CustomMap-world"
AT = (480.0, -1133.0)
CARRY = {"evt_world_world00", "evt_world_world05", "evt_world_world07", "evt_world_world08",
         "evt_world_world09", "evt_world_world10", "evt_world_world11"}


# ---------------------------------------------------------------------------------------------- no install needed


def test_fixed_point_and_the_placement_stamp():
    assert B.fp(480) == 122880 and B.fp(-1133) == -290048            # signed: the dialect's 26-bit const4
    assert B.stamp(*AT) == B.stamp(480.0, -1133.0) and 1 <= B.stamp(*AT) <= 255
    assert len({B.stamp(480 + i, -1133) for i in range(40)}) > 30      # another point, almost always another stamp


def test_the_parked_place_is_a_registered_band_and_refuses_what_would_land_in_it():
    assert (B.X_BYTE, B.Z_BYTE, B.FACE_BYTE, B.STAMP_BYTE) == (1990, 1993, 1996, 1997)
    assert flags.BOAT_PARK_BYTE == 1990 and flags.BOAT_PARK_END == 1997
    for bit in range(1990 * 8, 1998 * 8):
        r = flags.bit_region(bit)
        assert r is not None and r.name == "boat_parked_place" and r.reserved
    assert flags.bit_region(1989 * 8 + 7).name == "behavior_blackboard_bytes"
    assert flags.bit_region(1998 * 8) is None                         # the result home keeps 1998-2005
    from ff9mapkit.content import qte
    ok = {"name": "q", "result": 2000}
    with pytest.raises(qte.QteError, match="boat_parked_place"):
        qte.from_raw({**ok, "result": 1996}, 0)
    with pytest.raises(qte.QteError, match="boat_parked_place"):
        qte.from_raw({**ok, "result": 1990}, 0)
    try:
        qte.from_raw(ok, 0)                                           # the canonical 2000 still lands
    except qte.QteError as e:
        assert "result" not in str(e), e


def test_the_boats_scripts_assemble_and_read_back():
    init = B._asm(B.init_text(15, 14, AT, 62, 230))
    loop = B._asm(B.loop_text(15, 14, 62, 230))
    from ff9mapkit.eb.cmdasm import disassemble_block
    it, lt = disassemble_block(init, 0, len(init)), disassemble_block(loop, 0, len(loop))
    assert "SetObjectIndex(8)" in it and "SetModel(321, 100)" in it
    assert "Global.Int24[1990]" in it and "Global.Int24[1993]" in it and "Global.Byte[1997] const(230) B_EQ" in it
    assert "const4(122880)" in it and "const4(-290048)" in it
    assert "Map.Byte[39] const(62) B_EQ" in lt and "const(162)" not in lt   # the plate byte is no boarding gate
    assert f"RunScriptAsync(6, 0, {B.RELAY_TAG})" in lt and "RunScriptAsync(6, 1, 11)" not in lt
    board = lt.split("AttachObject(14, 15, 0)")[1].splitlines()[1]       # hidden the moment it is attached...
    assert board == f"RunScriptSync(6, 14, {B.HIDE_TAG})"
    aboard = lt.split("Global.Byte[1997]")[1]                              # ...and every frame aboard (a load aboard
    assert f"RunScriptAsync(6, 14, {B.HIDE_TAG})" in aboard.split("op_22(1)")[0]   # shows it in the anchor's Init)
    relay = B._asm(B.relay_text(62))
    rt = disassemble_block(relay, 0, len(relay))
    assert "Map.Byte[39] const(62) B_LET" in rt and "RunScriptAsync(6, 1, 11)" in rt   # object 0 summons, as stock
    first = rt.splitlines()[0]                                       # ...and on Confirm settles the plate byte FIRST
    assert "B_KEYON" in first and "Map.Byte[39] const(62) B_EQ" in first and rt.splitlines()[2].startswith(
        "SET({Map.Byte[24] const(100) B_LET")
    assert "RunWorldCode(28, 0)" in lt and "Global.Byte[1997] const(230) B_LET" in lt
    entry = B.build_entry([(0, init), (1, loop)])
    assert entry[0] == 2 and entry[1] == 2 and len(entry) % 4 == 0


def test_main_init_lines_strip_by_pattern_whatever_the_labels():
    tail = ["SET({Map.Byte[35] const(0) B_LET B_EXPR_END})", "RET()"]
    plain = tail[:1] + ["InitObject(15, 0)"] + tail[1:]
    gated = tail[:1] + ["SET({Global.Bit[8800] B_EXPR_END})", "JMP_IFNOT(L131)", "InitObject(15, 0)", "L131:"] + tail[1:]
    assert B._strip_init(plain, 15) == tail and B._strip_init(gated, 15) == tail
    assert B._strip_init(plain, 16) == plain                          # another slot's line is never ours
    odd = tail[:1] + ["SET({Global.Bit[8800] B_EXPR_END})", "JMP_IFNOT(L131)", "InitObject(15, 0)", "L99:"] + tail[1:]
    assert B._strip_init(odd, 15) == odd                              # a jump to elsewhere is not the gate


# ---------------------------------------------------------------------------------------------- the game's scripts


@pytest.fixture(scope="module")
def stock():
    from ff9mapkit import config
    from ff9mapkit.world.entrance import load_all_dispatchers
    try:
        config.find_game_path(None)
        d = load_all_dispatchers()
    except Exception as e:                                           # noqa: BLE001 -- no install, no scripts
        import warnings
        warnings.warn(f"no FF9 install: the boat's script tests went unchecked ({e})")
        pytest.skip("no FF9 install")
    return d


def test_which_world_states_carry_the_boat(stock):
    got = {nm: B.fit(nm, L["us"]) for nm, L in stock.items()}
    assert {nm for nm, (a, why) in got.items() if why is None} == CARRY
    assert "cutscene" in got["evt_world_world12"][1] and "cutscene" in got["evt_world_world01"][1]
    assert "game's own boat" in got["evt_world_world03"][1]
    assert "anchor" in got["evt_world_world02"][1]
    assert {nm: a for nm, (a, _w) in got.items() if nm in CARRY} == {
        "evt_world_world00": 11, "evt_world_world05": 15, "evt_world_world07": 12, "evt_world_world08": 12,
        "evt_world_world09": 13, "evt_world_world10": 12, "evt_world_world11": 14}


@pytest.mark.parametrize("nm", sorted(CARRY))
def test_the_boat_writes_reads_back_and_comes_out_to_the_last_byte(stock, nm):
    from ff9mapkit.eb import edit as E
    from ff9mapkit.eb.model import EbScript
    for lang in ("us", "jp"):
        d = stock[nm].get(lang, stock[nm]["us"])
        anchor, _ = B.fit(nm, d)
        slot = EbScript(d).first_free_slot()
        out = B._patch(d, slot=slot, anchor=anchor, at=AT, case=62, gen=230, when=None)
        assert B.ours(out) == {"slot": slot, "anchor": anchor, "at": AT, "case": 62, "stamp": 230, "when": None,
                               "model": B.HULL}
        assert B._patch(out, slot=slot, anchor=anchor, at=AT, case=62, gen=230, when=None) == out
        gated = B._patch(out, slot=slot, anchor=anchor, at=(490, -1140), case=62, gen=7, when=8800)
        assert B.ours(gated)["when"] == 8800 and B.ours(gated)["at"] == (490.0, -1140.0)
        assert B._patch(gated, slot=slot, anchor=anchor, at=AT, case=62, gen=230, when=None) == out
        assert "SetObjectFlags(14)" in B._func_text(EbScript(out), anchor, B.HIDE_TAG)   # the party hidden aboard
        assert B._unpatch(gated, slot=slot, anchor=anchor) == d, \
            f"{nm}/{lang}: taking the boat out did not restore the game's bytes"
        old = E.remove_function(out, anchor, B.HIDE_TAG)                   # a boat from before the hide function
        assert B._unpatch(old, slot=slot, anchor=anchor) == d             # comes out too...
        assert B._patch(old, slot=slot, anchor=anchor, at=AT, case=62, gen=230, when=None) == out   # ...or is mended
        assert B.ours(d) is None
        hulled = B._patch(out, slot=slot, anchor=anchor, at=AT, case=62, gen=230, when=None, model=6321)
        assert B.ours(hulled)["model"] == 6321 and B.ours(hulled)["stamp"] == 230   # a new hull: the same boat
        assert B._patch(hulled, slot=slot, anchor=anchor, at=AT, case=62, gen=230, when=None) == out
        assert B._unpatch(hulled, slot=slot, anchor=anchor) == d


def test_the_game_s_own_boat_is_never_ours(stock):
    for nm in ("evt_world_world03", "evt_world_world06"):
        assert B._index_entries(stock[nm]["us"]).get(8) is not None and B.ours(stock[nm]["us"]) is None


class _GamePath(type(Path())):
    """The temp install's path, carrying the fixture's seams (``names``, ``water``)."""


@pytest.fixture
def game(tmp_path, stock, monkeypatch):
    """A temp install over the real scripts: the dispatchers, the water and the name table are seams."""
    g = _GamePath(tmp_path / "game")
    (g / FOLDER).mkdir(parents=True)
    (g / "Memoria.ini").write_text(f'[Mod]\nFolderNames = "{FOLDER}"\n', encoding="utf-8")
    from ff9mapkit.world import entrance, landmark, navimap
    monkeypatch.setattr(entrance, "load_all_dispatchers", lambda game=None: stock)
    monkeypatch.setattr(landmark, "deployed", lambda mod_folder, game=None, disc=None: [])
    names = {}
    monkeypatch.setattr(landmark, "name_table",
                        lambda mod_folder, game=None: [names.get(c, "") for c in range(160)])

    def renames(cfg, *, mod_folder, game=None, langs=None):
        for c in cfg:
            names[c["locid"] + 1] = c["to"]
        return []
    monkeypatch.setattr(navimap, "deploy_marker_renames", renames)
    monkeypatch.setattr(landmark, "_free_name", lambda mod_folder, case, game=None, dry_run=False:
                        names.pop(case, None) and [])
    water = {"floats": True, "topograph": 53, "part": "Sea1", "land": 10.0, "land_at": (483.4, -1123.6)}
    monkeypatch.setattr(B, "water_at", lambda at, disc=1, game=None, stack=None: dict(water))
    g.names, g.water = names, water
    return g


def eb(game, nm, lang="us") -> Path:
    return game / FOLDER / B._EB_WORLD / lang / f"{nm.upper()}.eb.bytes"


def test_place_writes_every_carrying_state_and_language_and_remove_deletes_them(game, stock, tmp_path):
    out = B.place(AT, mod_folder=FOLDER, name="Kestrel", game=str(game), backup_dir=tmp_path / "bk")
    assert set(out["written"]) == CARRY and out["case"] == 61 and game.names == {61: "Kestrel"}
    for nm in CARRY:
        for lang in B.LANGS:
            assert B.ours(eb(game, nm, lang).read_bytes())["at"] == AT
    assert not eb(game, "evt_world_world03").exists()
    b = B.deployed(FOLDER, game=str(game))
    assert b["at"] == AT and b["stamp"] == B.stamp(*AT) and b["states"] == [9000, 9005, 9007, 9008, 9009, 9010, 9011]
    again = B.place(AT, mod_folder=FOLDER, name="Kestrel", game=str(game), backup_dir=tmp_path / "bk")
    assert again["written"] == [] and set(again["unchanged"]) == CARRY and not again["moved"]
    moved = B.place((490, -1140), mod_folder=FOLDER, name="Kestrel", game=str(game), backup_dir=tmp_path / "bk")
    assert moved["moved"] and moved["stamp"] != b["stamp"] and moved["case"] == 61
    gone = B.remove(mod_folder=FOLDER, game=str(game), backup_dir=tmp_path / "bk")
    assert set(gone["deleted"]) == CARRY and gone["written"] == [] and game.names == {}
    assert not any(eb(game, nm, lang).exists() for nm in CARRY for lang in B.LANGS)
    with pytest.raises(B.BoatRefused, match="no boat of its own"):
        B.remove(mod_folder=FOLDER, game=str(game))


def test_a_folders_own_script_keeps_what_else_it_holds(game, stock, tmp_path):
    from ff9mapkit.eb import edit as E
    nm = "evt_world_world11"
    other = E.add_function(stock[nm]["us"], 0, 0x9999, bytes([0x04]))   # something else of the folder's (a RET)
    for lang in B.LANGS:
        eb(game, nm, lang).parent.mkdir(parents=True, exist_ok=True)
        eb(game, nm, lang).write_bytes(other if lang == "us" else stock[nm].get(lang, stock[nm]["us"]))
    B.place(AT, mod_folder=FOLDER, name="Kestrel", game=str(game), backup_dir=tmp_path / "bk")
    gone = B.remove(mod_folder=FOLDER, game=str(game), backup_dir=tmp_path / "bk")
    assert nm in gone["written"] and eb(game, nm).read_bytes() == other


def test_the_refusals(game):
    with pytest.raises(B.BoatRefused, match="needs a name"):
        B.plan(AT, mod_folder=FOLDER, name=" ", game=str(game))
    with pytest.raises(B.BoatRefused, match="a story flag is a gEventGlobal bit"):
        B.plan(AT, mod_folder=FOLDER, when=99999, game=str(game))
    game.water.update(floats=False, topograph=0, part="Terrain")
    with pytest.raises(B.BoatRefused, match="not water a boat floats on"):
        B.plan(AT, mod_folder=FOLDER, game=str(game))
    game.water.update(floats=True, topograph=57, land=None)
    with pytest.raises(B.BoatRefused, match="nobody could walk up to the boat"):
        B.plan(AT, mod_folder=FOLDER, game=str(game))


def test_a_higher_folder_owning_the_worlds_scripts_is_refused(game, stock):
    (game / "Memoria.ini").write_text(f'[Mod]\nFolderNames = "Other", "{FOLDER}"\n', encoding="utf-8")
    p = game / "Other" / B._EB_WORLD / "us" / "EVT_WORLD_WORLD00.eb.bytes"
    p.parent.mkdir(parents=True)
    p.write_bytes(stock["evt_world_world00"]["us"])
    with pytest.raises(B.BoatRefused, match="Other"):
        B.plan(AT, mod_folder=FOLDER, game=str(game))


def test_the_cli_plans_places_lists_and_removes(game, tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)                                         # the verb's backups land under cwd
    rep = tmp_path / "r.json"
    assert cli.main(["--game", str(game), "world-boat", "--mod-folder", FOLDER, "--at", "480,-1133", "--name",
                     "Kestrel", "--dry-run", "--report-json", str(rep)]) == 0
    out = capsys.readouterr().out
    assert "PLAN (dry run" in out and "in world states 9000, 9005, 9007, 9008, 9009, 9010, 9011" in out
    assert "not in 9003: the game's own boat is here" in out and not eb(game, "evt_world_world00").exists()
    r = json.loads(rep.read_text(encoding="utf-8"))
    assert r["ok"] and r["case"] == 61 and r["stamp"] == B.stamp(*AT)
    assert cli.main(["--game", str(game), "world-boat", "--mod-folder", FOLDER, "--at", "480,-1133", "--name",
                     "Kestrel", "--when", "8800"]) == 0
    assert "only while story flag 8800 is set" in capsys.readouterr().out
    assert cli.main(["--game", str(game), "world-boat", "--mod-folder", FOLDER]) == 0
    assert "Kestrel at (480, -1133) (nameplate case 61, only while story flag 8800 is set)" in capsys.readouterr().out
    game.water.update(floats=False, topograph=0, part="Terrain")
    assert cli.main(["--game", str(game), "world-boat", "--mod-folder", FOLDER, "--at", "100,-100",
                     "--report-json", str(rep)]) == 2
    assert json.loads(rep.read_text(encoding="utf-8"))["refused"]["gate"] == "boat"
    assert cli.main(["--game", str(game), "world-boat", "--mod-folder", FOLDER, "--remove"]) == 0
    assert "took out Kestrel" in capsys.readouterr().out


# ---------------------------------------------------------------- the hull (rung C45)
def _mint(game, folder, mid, name, *, bones=14, fbx=True):
    """A ``3DModel`` line in ``folder``'s DictionaryPatch and (``fbx``) an ASCII FBX with ``bones`` bone models."""
    d = game / folder
    d.mkdir(parents=True, exist_ok=True)
    dp = d / "DictionaryPatch.txt"
    dp.write_text((dp.read_text(encoding="utf-8") if dp.is_file() else "") + f"3DModel {mid} {name}\n",
                  encoding="utf-8")
    if fbx:
        f = d / "StreamingAssets" / "Assets" / "Resources" / "Models" / "5" / str(mid) / f"{mid}.fbx"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("".join(f'\tModel: {900 + i}, "Model::bone{i:03d}", "{"Root" if i == 0 else "LimbNode"}" {{\n'
                             for i in range(bones)) + '\tModel: 1, "Model::mesh0", "Mesh" {\n', encoding="ascii")


def test_the_hulls_are_the_narciss_then_the_stack_s_minted_world_models(game, monkeypatch):
    (game / "Memoria.ini").write_text(f'[Mod]\nFolderNames = "{FOLDER}", "Lower"\n', encoding="utf-8")
    _mint(game, FOLDER, 6321, "GEO_SUB_W0_KST")
    _mint(game, FOLDER, 6400, "GEO_SUB_W0_BIG", bones=25)            # minted from another world actor
    _mint(game, FOLDER, 6500, "GEO_SUB_W0_GON", fbx=False)           # a line whose model went
    _mint(game, FOLDER, 6600, "GEO_NPC_F0_HAT")                      # a field model: never a hull
    _mint(game, "Lower", 6321, "GEO_SUB_W0_OLD", bones=3)            # the first folder's registration is the game's
    _mint(game, "Lower", 6700, "GEO_SUB_W0_LOW")
    hs = {h["id"]: h for h in B.hulls(game=str(game))}
    assert list(hs) == [B.HULL, 6321, 6400, 6500, 6700]
    assert hs[B.HULL]["why"] is None and hs[6321] == {"id": 6321, "name": "GEO_SUB_W0_KST", "folder": FOLDER,
                                                      "why": None}
    assert "skeleton is not the Narciss's (25 bones" in hs[6400]["why"] and "file is missing" in hs[6500]["why"]
    assert hs[6700]["folder"] == "Lower" and hs[6700]["why"] is None
    assert B.hull_check(B.HULL, game=str(game)) == B.HULL and B.hull_check("6321", game=str(game)) == 6321
    for model, why in ((310, "the game's own GEO_SUB_W0_001, not a hull"), (6400, "skeleton is not the Narciss's"),
                       (6500, "file is missing"), (6999, "no folder the game loads registers model 6999"),
                       ("x", "a hull is a model id")):
        with pytest.raises(B.BoatRefused, match=why):
            B.hull_check(model, game=str(game))
    with pytest.raises(B.BoatRefused, match=r"--model 321 puts the Narciss back"):
        B.hull_check(6999, game=str(game), current=True)
    monkeypatch.setattr(B, "stock_engine", lambda game=None: True)  # an engine known to be stock Memoria
    with pytest.raises(B.BoatRefused, match="stock Memoria.*black-screens the world.*s51"):
        B.hull_check(6321, game=str(game))
    assert B.hull_check(B.HULL, game=str(game)) == B.HULL           # the game's own hull is never refused


def test_a_stock_engine_is_only_one_known_to_be(monkeypatch, tmp_path):
    from ff9mapkit import memoria
    for report, stock in (({"memoria_installed": True, "product_version": "1.0", "dwix_evidence": None}, True),
                          ({"memoria_installed": True, "product_version": None, "dwix_evidence": None}, False),
                          ({"memoria_installed": True, "product_version": "x", "dwix_evidence": "stamp"}, False),
                          ({"memoria_installed": False, "product_version": None, "dwix_evidence": None}, False)):
        monkeypatch.setattr(memoria, "engine_report", lambda game, r=report: r)
        assert B.stock_engine(str(tmp_path)) is stock


def test_a_hull_is_worn_kept_changed_and_put_back(game, stock, tmp_path):
    _mint(game, FOLDER, 6321, "GEO_SUB_W0_KST")
    bk = tmp_path / "bk"
    narciss = B.place(AT, mod_folder=FOLDER, name="Kestrel", game=str(game), backup_dir=bk)
    plain = {nm: eb(game, nm).read_bytes() for nm in CARRY}
    assert narciss["model"] == B.HULL and not narciss["rehulled"]
    worn = B.place(AT, mod_folder=FOLDER, name="Kestrel", model=6321, game=str(game), backup_dir=bk)
    assert worn["rehulled"] and not worn["moved"] and set(worn["written"]) == CARRY
    assert worn["stamp"] == narciss["stamp"]                         # a new hull is the same boat: saves keep it
    b = B.deployed(FOLDER, game=str(game))
    assert b["model"] == 6321
    for nm in CARRY:
        for lang in B.LANGS:
            assert B.ours(eb(game, nm, lang).read_bytes())["model"] == 6321
    kept = B.place((490, -1140), mod_folder=FOLDER, name="Kestrel", game=str(game), backup_dir=bk)
    assert kept["moved"] and kept["model"] == 6321 and not kept["rehulled"]   # no --model: the boat keeps its own
    back = B.place(AT, mod_folder=FOLDER, name="Kestrel", model=B.HULL, game=str(game), backup_dir=bk)
    assert back["rehulled"] and {nm: eb(game, nm).read_bytes() for nm in CARRY} == plain   # the Narciss's bytes
    B.place(AT, mod_folder=FOLDER, name="Kestrel", model=6321, game=str(game), backup_dir=bk)
    import shutil
    shutil.rmtree(game / FOLDER / "StreamingAssets" / "Assets" / "Resources" / "Models")   # its model went since
    with pytest.raises(B.BoatRefused, match="--model 321 puts the Narciss back.*file is missing"):
        B.plan(AT, mod_folder=FOLDER, name="Kestrel", game=str(game))
    assert B.plan(AT, mod_folder=FOLDER, name="Kestrel", model=B.HULL, game=str(game))["rehulled"]


def test_the_cli_takes_a_hull_and_says_it(game, tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _mint(game, FOLDER, 6321, "GEO_SUB_W0_KST")
    rep = tmp_path / "r.json"
    assert cli.main(["--game", str(game), "world-boat", "--mod-folder", FOLDER, "--at", "480,-1133", "--name",
                     "Kestrel", "--model", "6321", "--report-json", str(rep)]) == 0
    assert f"its hull: model 6321 (GEO_SUB_W0_KST, in {FOLDER})" in capsys.readouterr().out
    assert json.loads(rep.read_text(encoding="utf-8"))["model"] == 6321
    assert cli.main(["--game", str(game), "world-boat", "--mod-folder", FOLDER]) == 0
    assert "(nameplate case 61, hull model 6321)" in capsys.readouterr().out
    assert cli.main(["--game", str(game), "world-boat", "--mod-folder", FOLDER, "--at", "480,-1133", "--model",
                     "7000", "--report-json", str(rep)]) == 2
    assert "no folder the game loads registers model 7000" in json.loads(rep.read_text(encoding="utf-8"))[
        "refused"]["message"]
