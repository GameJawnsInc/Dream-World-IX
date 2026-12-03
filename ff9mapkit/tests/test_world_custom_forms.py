"""CUSTOM FORM CELLS: story terrain on ANY cell (terrain study P1; engine patch s92).

The custom engine arms a cell stock never switches when it has a loose `Terrain2`, keeps its form-1 Object in form 2
(unless a loose `Object2` replaces it), and switches it once per world load when its `Block[x][y] Form.txt` NCalc
condition holds. The kit side: `world-forms --arm X Y --when COND` writes the Form.txt, `--form 2` edits the cell's
alternate ground starting from its own form-1 ground (there is no stock form 2), the form check warns about a form-1
edit there, and cells switch -- and may be edited -- together only when their conditions are the same.
"""
from __future__ import annotations

import argparse
import copy

import pytest

from ff9mapkit import cli, config
from ff9mapkit.world import discmirror as DM, extract as X, forms as F, mesh as M, terrain as T

CELL, CELL2, STOCK = (23, 14), (23, 15), (22, 14)          # (23,14),(23,15) plain cells; (22,14) Black Mage Village
COND, COND2 = "(GetEventGlobalByte(1089) & 1) != 0", "ScenarioCounter >= 6000"


def _mesh(tris, name, x, y, disc=1):
    from ff9mapkit.world.extract import BlockMesh, CH_POS, CH_NRM, CH_UV, CH_TAN
    pos = [list(c) for t in tris for c in t]
    n = len(pos)
    return BlockMesh(name=name, disc=disc, x=x, y=y, lod="0_1", vcount=n, stride=48,
                     channels={CH_POS: (0, 3), CH_NRM: (12, 3), CH_UV: (24, 2), CH_TAN: (32, 4)},
                     chan_arrays={CH_POS: pos, CH_NRM: [[0.0, 1.0, 0.0]] * n, CH_UV: [[0.5, 0.5]] * n,
                                  CH_TAN: [[0.0, 0.0, 0.0, 1.0]] * n},
                     flat_index=list(range(n)), tris=[[i, i + 1, i + 2] for i in range(0, n, 3)],
                     raw_vbuf=b"", raw_ibuf=b"", use32=True, submeshes=[])


def _terrain(x, y, h=3.0, part="Terrain", disc=1):
    tris = []
    for i in range(16):
        for j in range(16):
            x0, x1, z0, z1 = i * 4.0, (i + 1) * 4.0, -j * 4.0, -(j + 1) * 4.0
            for corners in ([(x0, z0), (x0, z1), (x1, z0)], [(x1, z0), (x0, z1), (x1, z1)]):
                tris.append([(px, h, pz) for px, pz in corners])
    return _mesh(tris, f"Block[{x}][{y}] {part}", x, y, disc)


@pytest.fixture
def world(tmp_path, monkeypatch):
    """Plain cells around (23,14); its form-1 Object touches the ground at local (36,-32). No stock 0_2 anywhere but
    the stock cell (22,14)."""
    monkeypatch.setattr(config, "find_game_path", lambda game=None: tmp_path)

    def stock(bx, by, disc=1, lod="0_1", part="terrain", **k):
        if lod == "0_2" and (bx, by) != STOCK:
            raise ValueError("mesh not found")
        if part == "terrain" and 20 <= bx <= 24 and 12 <= by <= 17:
            return _terrain(bx, by, disc=disc)
        if (bx, by) == CELL and part == "object":
            return _mesh([[(36.0, 3.0, -32.0), (37.0, 5.0, -32.0), (36.0, 5.0, -33.0)]], "Block[23][14] Object", 23, 14)
        raise ValueError("mesh not found")
    monkeypatch.setattr(X, "read_block", stock)
    written = []
    monkeypatch.setattr(M, "deploy_override", lambda bm, **k: written.append((copy.deepcopy(bm), k))
                        or tmp_path / f"{bm.name}.ff9mesh")
    monkeypatch.setattr(DM, "auto_mirror", lambda *a, **k: (_ for _ in ()).throw(AssertionError("copy path")))
    return tmp_path / "MOD", written


def _y(bm, lx, lz):
    return sorted({round(v[1], 4) for v in bm.verts if abs(v[0] - lx) < 1e-9 and abs(v[2] - lz) < 1e-9})


def _at(cell, lx=32.0, lz=-32.0):
    return (cell[0] * 64.0 + lx, -cell[1] * 64.0 + lz)


# ---- the Form.txt


def test_write_and_read_a_condition(tmp_path):
    p = F.write_condition(tmp_path, 1, *CELL, f"  {COND}  ")
    assert p == tmp_path / F.form_sidecar_relpath(1, *CELL)
    assert p.read_text(encoding="utf-8").startswith("# ff9mapkit:") and F.read_condition(p) == COND
    assert F.custom_condition(tmp_path, 1, *CELL) == COND and F.custom_condition(tmp_path, 4, *CELL) is None
    with pytest.raises(ValueError, match="already switches with BlackMageVillage"):
        F.write_condition(tmp_path, 1, *STOCK, COND)
    with pytest.raises(ValueError, match="one line"):
        F.write_condition(tmp_path, 1, *CELL, "true\nfalse")
    with pytest.raises(ValueError, match="off the"):
        F.write_condition(tmp_path, 1, 24, 0, COND)
    F.write_condition(tmp_path, 1, *CELL, None)
    assert not p.exists()


def test_custom_cells_and_the_form_check(tmp_path):
    F.write_condition(tmp_path, 1, *CELL, COND)
    d = tmp_path / "FF9_Data/WorldMap/Disc1/0_1/r14"
    ter = d / "Block[23][14] Terrain.ff9mesh"
    ter.write_bytes(b"x")
    (d / "Block[23][14] Object.ff9mesh").write_bytes(b"x")
    assert F.custom_cells(tmp_path) == [{"disc": 1, "cell": CELL, "condition": COND, "armed": False, "object2": None}]
    hits = F.form_hits(sorted(d.glob("*.ff9mesh")))
    assert [(h["part"], h["form"], h["place"]) for h in hits] == [("Terrain", 1, None)]   # the Object is in both forms
    (line,) = F.note_lines(hits)
    assert "replaces FORM 1 ONLY" in line and f"when its Form.txt holds ({COND}" in line and "--form 2" in line
    (d / "Block[23][14] Terrain2.ff9mesh").write_bytes(b"x")
    assert F.custom_cells(tmp_path)[0]["armed"] is True
    assert {h["part"]: h["form"] for h in F.form_hits(sorted(d.glob("*.ff9mesh")))} == {"Terrain": 1, "Terrain2": 2}
    other = tmp_path / "FF9_Data/WorldMap/Disc1/0_1/r10/Block[5][10] Terrain.ff9mesh"
    other.parent.mkdir(parents=True)
    other.write_bytes(b"x")
    assert F.form_hits([other]) == []                                   # a plain cell, not armed: nothing


def test_world_forms_arm_disarm_and_list(world, capsys):
    mod, _w = world
    ns = cli.build_parser().parse_args(["world-forms", "--mod-folder", "MOD", "--arm", "23", "14", "--when", COND])
    assert cli._cmd_world_forms(ns) == 0 and "armed Block[23][14] (Disc1)" in capsys.readouterr().out
    assert F.custom_condition(mod, 1, *CELL) == COND
    assert cli._cmd_world_forms(cli.build_parser().parse_args(["world-forms", "--mod-folder", "MOD"])) == 0
    assert f"custom cell Block[23][14] (Disc1, engine s92): switches when {COND} -- NOT ARMED" in capsys.readouterr().out
    bad = cli.build_parser().parse_args(["world-forms", "--mod-folder", "MOD", "--arm", "22", "14", "--when", COND])
    assert cli._cmd_world_forms(bad) == 2 and "already switches" in capsys.readouterr().err
    nowhen = cli.build_parser().parse_args(["world-forms", "--mod-folder", "MOD", "--arm", "23", "14"])
    assert cli._cmd_world_forms(nowhen) == 2 and "--arm needs --when" in capsys.readouterr().err
    dis = cli.build_parser().parse_args(["world-forms", "--mod-folder", "MOD", "--disarm", "23", "14"])
    assert cli._cmd_world_forms(dis) == 0 and F.custom_condition(mod, 1, *CELL) is None


# ---- --form 2 on a custom cell


def test_form2_on_a_custom_cell_starts_from_its_form1_ground_and_keeps_its_object(world):
    mod, written = world
    F.write_condition(mod, 1, *CELL, COND)
    s = T.reshape("MOD", at=_at(CELL), radius=12.0, amount=3.0, form=2, seam_taper=0.0, skip_mirror=True)
    assert s["custom"] and s["place"].startswith("custom cell(s) [(23, 14)]") and COND in s["place"]
    (bm, k), = written
    assert k["part"] == "Terrain2" and bm.name.endswith("Terrain2")
    assert _y(bm, 32.0, -32.0) == [6.0]                          # its form-1 ground (3.0) + 3: no stock form 2
    assert _y(bm, 36.0, -32.0) == [3.0]                          # held: the form-1 Object stays in form 2 here


def test_a_deployed_object2_replaces_the_object_as_partner(world, monkeypatch, tmp_path):
    mod, written = world
    F.write_condition(mod, 1, *CELL, COND)
    dep = tmp_path / "Block[23][14] Object2.ff9mesh"
    monkeypatch.setattr(M, "deployed_override", lambda m, x, y, *, part="Terrain", **k:
                        dep if ((x, y), part) == (CELL, "Object2") else None)
    monkeypatch.setattr(M, "blockmesh_from_ff9mesh", lambda p, **k: _mesh(
        [[(28.0, 3.0, -32.0), (29.0, 5.0, -32.0), (28.0, 5.0, -33.0)]], "Block[23][14] Object2", 23, 14))
    T.reshape("MOD", at=_at(CELL), radius=12.0, amount=3.0, form=2, seam_taper=0.0, skip_mirror=True)
    (bm, _k), = written
    assert _y(bm, 28.0, -32.0) == [3.0] and _y(bm, 36.0, -32.0)[0] > 4.0


def test_custom_groups_switch_together_or_refuse(world):
    mod, written = world
    border = (CELL[0] * 64.0 + 32.0, -15 * 64.0)                  # on the (23,14)|(23,15) border
    with pytest.raises(ValueError, match="world-forms --arm X Y"):                 # nothing armed yet
        T.reshape("MOD", at=border, radius=12.0, amount=1.0, form=2)
    F.write_condition(mod, 1, *CELL, COND)
    F.write_condition(mod, 1, *CELL2, COND2)
    with pytest.raises(ValueError, match="switch independently"):                  # different conditions
        T.reshape("MOD", at=border, radius=12.0, amount=1.0, form=2)
    F.write_condition(mod, 1, *CELL2, COND)
    s = T.reshape("MOD", at=border, radius=12.0, amount=1.0, form=2, skip_mirror=True)
    assert sorted(tuple(b["block"]) for b in s["blocks"]) == [CELL, CELL2] and s["stitch"]["torn"] == 0
    with pytest.raises(ValueError, match="switch independently"):                  # a custom cell beside a place
        T.reshape("MOD", at=(23 * 64.0, -14 * 64.0 - 32.0), radius=12.0, amount=1.0, form=2)
    assert all(k["part"] == "Terrain2" for _bm, k in written)


def test_disc4_replays_a_custom_cell_only_where_it_is_armed(world, capsys):
    mod, written = world
    F.write_condition(mod, 1, *CELL, COND)
    T.reshape("MOD", at=_at(CELL), radius=12.0, amount=1.0, form=2)
    assert [k["disc"] for _bm, k in written] == [1] and "not armed on disc 4" in capsys.readouterr().out
    written.clear()
    F.write_condition(mod, 4, *CELL, COND)
    T.reshape("MOD", at=_at(CELL), radius=12.0, amount=1.0, form=2)
    assert [k["disc"] for _bm, k in written] == [1, 4] and "REPLAYING" in capsys.readouterr().out


# ---- story terrain in one call (`--when`, editor rung C28)


def test_when_arms_the_cells_it_edits_in_the_same_call(world):
    mod, written = world
    s = T.reshape("MOD", at=_at(CELL), radius=12.0, amount=3.0, form=2, when=f"  {COND} ", seam_taper=0.0,
                  skip_mirror=True)
    assert s["when"] == COND and s["arms"] == [list(CELL)] and s["custom"]
    (bm, k), = written
    assert k["part"] == "Terrain2" and _y(bm, 32.0, -32.0) == [6.0]
    assert F.custom_condition(mod, 1, *CELL) == COND
    written.clear()                                              # again: armed already with it, nothing new to arm
    s = T.reshape("MOD", at=_at(CELL), radius=12.0, amount=1.0, form=2, when=COND, seam_taper=0.0, skip_mirror=True)
    assert s["arms"] == [] and len(written) == 1


def test_a_dry_run_with_when_names_the_cells_and_writes_nothing(world):
    mod, written = world
    s = T.reshape("MOD", at=_at(CELL), radius=12.0, amount=3.0, form=2, when=COND, dry_run=True, skip_mirror=True)
    assert s["arms"] == [list(CELL)] and not written
    assert F.custom_condition(mod, 1, *CELL) is None and not (mod / F.form_sidecar_relpath(1, *CELL)).exists()


def test_when_refuses_another_condition_a_stock_place_and_form1(world):
    mod, written = world
    with pytest.raises(ValueError, match="give --form 2 too"):
        T.reshape("MOD", at=_at(CELL), radius=12.0, amount=1.0, when=COND)
    with pytest.raises(ValueError, match="stock place's cells switch with that place"):
        T.reshape("MOD", at=_at(STOCK), radius=12.0, amount=1.0, form=2, when=COND)
    F.write_condition(mod, 1, *CELL, COND2)
    with pytest.raises(ValueError, match="give the condition they hold"):
        T.reshape("MOD", at=_at(CELL), radius=12.0, amount=1.0, form=2, when=COND)
    with pytest.raises(ValueError, match="do not balance"):
        T.reshape("MOD", at=_at(CELL2), radius=12.0, amount=1.0, form=2, when="(GetEventGlobalByte(1089) & 1 != 0")
    assert not written and F.custom_condition(mod, 1, *CELL2) is None


def test_when_reaching_a_new_cell_beside_an_armed_one_arms_it_too(world):
    """The disc straddles an armed cell and a plain one: both switch on the one condition, and their border holds."""
    mod, written = world
    F.write_condition(mod, 1, *CELL, COND)
    border = (CELL[0] * 64.0 + 32.0, -15 * 64.0)
    s = T.reshape("MOD", at=border, radius=12.0, amount=1.0, form=2, when=COND, skip_mirror=True)
    assert sorted(tuple(b["block"]) for b in s["blocks"]) == [CELL, CELL2] and s["stitch"]["torn"] == 0
    assert s["arms"] == [list(CELL2)] and F.custom_condition(mod, 1, *CELL2) == COND


def test_when_arms_and_replays_on_disc4_too(world, capsys):
    mod, written = world
    s = T.reshape("MOD", at=_at(CELL), radius=12.0, amount=1.0, form=2, when=COND)
    assert [k["disc"] for _bm, k in written] == [1, 4] and all(k["part"] == "Terrain2" for _bm, k in written)
    assert F.custom_condition(mod, 4, *CELL) == COND and s["mirror"] == {"replay": {"disc": 4, "arms": True}}
    assert "ARMING and REPLAYING" in capsys.readouterr().out


def test_world_terrain_cli_takes_when(world, capsys):
    mod, written = world
    ns = cli.build_parser().parse_args(["world-terrain", "--mod-folder", "MOD", "--at", "1504,-928", "--radius", "12",
                                        "--raise", "2", "--form", "2", "--when", COND, "--skip-mirror"])
    assert cli._cmd_world_terrain(ns) == 0
    out = capsys.readouterr().out
    assert "armed 1 cell(s) to switch when" in out and "(23, 14)" in out and F.custom_condition(mod, 1, *CELL) == COND
    assert "Nothing the game loads sets story flag 8712, so this never happens in play" in out     # rung C30


# ---- the conditions


def test_flag_and_scenario_conditions_spell_and_read_back():
    assert F.flag_condition(8712) == COND                       # the spelling the terrain study walked
    for bit in (8712, 8719, 9000, 16143):
        assert F.condition_flag(F.flag_condition(bit)) == bit
    for bad in (8711, 16144, 0):
        with pytest.raises(ValueError, match="outside 8712-16143"):
            F.flag_condition(bad)
    assert F.condition_flag("(GetEventGlobalByte(1089) & 3) != 0") is None and F.condition_flag(COND2) is None
    assert F.scenario_condition(6000) == COND2 and F.condition_scenario(COND2) == 6000
    assert F.condition_scenario(COND) is None
    assert F.check_condition("  ScenarioCounter >= 1  ") == "ScenarioCounter >= 1"
    for bad in ("", "  ", "a\nb", "(1 == 1", "1 == 1)", "'a == 1"):
        with pytest.raises(ValueError):
            F.check_condition(bad)


# ---- the recipe row and the fuse runner


def test_a_story_terrain_row_round_trips_through_the_recipe(world, monkeypatch):
    from ff9mapkit.world import fuse as FU, recipe as RC
    mod, _w = world
    argv = ["world-terrain", "--mod-folder", "MOD", "--at", "1504,-928", "--radius", "12", "--raise", "2",
            "--form", "2", "--when", COND]
    row = RC.row_for(argv)
    assert row == {"table": "terrain", "at": [1504.0, -928.0], "radius": 12.0, "op": "raise", "amount": 2.0,
                   "form": 2, "when": COND}
    with pytest.raises(ValueError, match="go together"):
        RC.row_for(argv[:-4] + ["--form", "2"])
    with pytest.raises(ValueError, match="go together"):
        RC.row_for(argv[:-4] + ["--when", COND])
    mod.mkdir(parents=True, exist_ok=True)
    seen = []
    monkeypatch.setattr(T, "reshape", lambda mod_folder, **kw: seen.append(kw) or {"blocks": [{"block": [23, 14]}]})
    monkeypatch.setattr("ff9mapkit.world.sinkedit.is_draft", lambda *a, **k: True)   # a draft: no extra disc-4 call
    spec = {k: v for k, v in row.items() if k != "table"}
    out = FU.compose_layout("MOD", {"terrain": [spec]}, dry_run=False)
    assert all(g["ok"] for g in out["gates"]), out["gates"]
    assert len(seen) == 1 and seen[0]["form"] == 2 and seen[0]["when"] == COND and seen[0]["disc"] == 1


def test_a_refused_story_edit_arms_nothing(world):
    """The arm comes after every gate: a reshape the walk gate refuses leaves no Form.txt (C26's law: judge, then write)."""
    mod, written = world
    with pytest.raises(ValueError):
        T.reshape("MOD", at=_at(CELL), radius=4.0, amount=40.0, form=2, when=COND, skip_mirror=True)
    assert not written and F.custom_condition(mod, 1, *CELL) is None


# ---- the 3D view's After (RenderSite.form = 2)


def test_the_after_view_draws_a_custom_story_cells_terrain2(tmp_path):
    from ff9mapkit.world import render as R
    root = tmp_path / "MOD"
    for cell in (CELL, STOCK):
        for part, h in (("Terrain", 3.0), ("Terrain2", 7.0)):
            rel = f"FF9_Data/WorldMap/Disc1/0_1/r{cell[1]}/Block[{cell[0]}][{cell[1]}] {part}.ff9mesh"
            M.write_ff9mesh(_terrain(*cell, h=h, part=part), root / rel)
        F_rel = root / F.form_sidecar_relpath(1, *cell)
        F_rel.parent.mkdir(parents=True, exist_ok=True)
        F_rel.write_text(COND + "\n", encoding="utf-8")

    def ground(cell, form, **kw):
        site = R.RenderSite(cells=(cell,), disc=1, game=tmp_path, stack=(root,), parts=("Terrain",), form=form, **kw)
        src = {}
        (part, bm), = R.cell_meshes(site, *cell, sources=src)
        return part, round(bm.verts[0][1], 3), src["Terrain"].name

    assert ground(CELL, 1) == ("Terrain", 3.0, "Block[23][14] Terrain.ff9mesh")
    assert ground(CELL, 2) == ("Terrain", 7.0, "Block[23][14] Terrain2.ff9mesh")
    assert ground(STOCK, 2)[1:] == (3.0, "Block[22][14] Terrain.ff9mesh")    # a stock place's cell: form 1 here
    (root / F.form_sidecar_relpath(1, *CELL)).unlink()                         # not armed: the engine never switches
    assert ground(CELL, 2)[1] == 3.0
    (root / F.form_sidecar_relpath(1, *CELL)).write_text(COND + "\n", encoding="utf-8")
    import os
    import time as _time
    old = _time.time() - 3600                       # past the memo's racy-clean window, so it really reuses a cell
    for p in root.rglob("*"):
        if p.is_file():
            os.utime(p, (old, old))
    memo = R.CellMemo()                                                         # the long-lived view's memo keys form

    def drawn(form):
        site = R.RenderSite(cells=(CELL,), disc=1, game=tmp_path, stack=(root,), parts=("Terrain",), form=form)
        (_p, verts, _uv, _tris), = R.load_batches(site, memo=memo)
        return round(float(verts[0][1]), 3)
    assert (drawn(1), drawn(2), drawn(1)) == (3.0, 7.0, 3.0)


def test_the_after_view_draws_a_story_cells_object2_and_keeps_the_object_without_one(tmp_path):
    """Rung C29: a story building's Object2 (the blank that removes one, or another building) stands in for the cell's
    Object in the After view; without an Object2 the form-1 building stays (the engine's own rule, s92 + s93)."""
    from ff9mapkit.world import render as R
    root = tmp_path / "MOD"

    def put(part, h):
        rel = f"FF9_Data/WorldMap/Disc1/0_1/r{CELL[1]}/Block[{CELL[0]}][{CELL[1]}] {part}.ff9mesh"
        M.write_ff9mesh(_terrain(*CELL, h=h, part=part), root / rel)
        return root / rel
    for part, h in (("Terrain", 3.0), ("Terrain2", 3.5), ("Object", 9.0)):
        put(part, h)
    (root / F.form_sidecar_relpath(1, *CELL)).parent.mkdir(parents=True, exist_ok=True)
    (root / F.form_sidecar_relpath(1, *CELL)).write_text(COND + "\n", encoding="utf-8")

    def drawn(form):
        site = R.RenderSite(cells=(CELL,), disc=1, game=tmp_path, stack=(root,), parts=("Terrain", "Object"), form=form)
        src = {}
        got = {part: round(bm.verts[0][1], 3) for part, bm in R.cell_meshes(site, *CELL, sources=src)}
        return got, {k: v.name for k, v in src.items()}
    assert drawn(2) == ({"Terrain": 3.5, "Object": 9.0}, {"Terrain": "Block[23][14] Terrain2.ff9mesh",
                                                           "Object": "Block[23][14] Object.ff9mesh"})
    blank = M.hidden_block_mesh(name=f"Block[{CELL[0]}][{CELL[1]}] Object2", disc=1, x=CELL[0], y=CELL[1])
    o2 = root / f"FF9_Data/WorldMap/Disc1/0_1/r{CELL[1]}/Block[{CELL[0]}][{CELL[1]}] Object2.ff9mesh"
    M.write_ff9mesh(blank, o2)
    got, src = drawn(2)
    assert got["Terrain"] == 3.5 and got["Object"] < M.STUB_Y_FLOOR and src["Object"] == o2.name   # the building gone
    assert drawn(1)[0] == {"Terrain": 3.0, "Object": 9.0}                       # form 1: as stock, Object2 unread
    (root / f"FF9_Data/WorldMap/Disc1/0_1/r{CELL[1]}/Block[{CELL[0]}][{CELL[1]}] Terrain2.ff9mesh").unlink()
    assert drawn(2)[0] == {"Terrain": 3.0, "Object": 9.0}                       # no Terrain2: the engine never arms it
