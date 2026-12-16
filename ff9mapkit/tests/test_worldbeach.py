"""A new beach on a real coast (overworld editor rung C42): the sites and the site under a click, the command and the
draft's disc-4 step, the ``[[beach]]`` recipe row and its world-fuse runner, the Graft.txt sidecar, the beach card --
and on real bytes (install-gated): the scan finds the beach the boat landed on in game, the wash before it is landable
only with ``:landable``, a grafted part is written beside its sidecar, and a wall tri refuses in words."""
from __future__ import annotations

import json
import os
import warnings

import pytest

from ff9mapkit import cli
from ff9mapkit.world import beachedit as BE
from ff9mapkit.world import coastmorph as CM
from ff9mapkit.world import draft as D
from ff9mapkit.world import fuse as FU
from ff9mapkit.world import mesh as M
from ff9mapkit.world import recipe as RC
from ff9mapkit.world import transplant as TR

from .test_world_forestedit import _game, _mod

GRAFTED = ["Beach1", "Sea1", "Sea2"]
LONG = {"block": [10, 18], "L": 16.0, "s": 1.5, "ok": True, "shape": "B", "ground": "grass", "pins": [7, 17],
        "start": [666.872, -1168.471], "end": [681.065, -1167.088],
        "run": [[666.872, -1168.471], [674.0, -1168.0], [681.065, -1167.088]],
        "mint": "666.872,-1168.471:681.065,-1167.088:3.6:4.4:pins=7,17:landable",
        "bank": "673.9685,-1167.7795:7:0.75:3.6:along=666.872,-1168.471/681.065,-1167.088",
        "grafted": GRAFTED, "notes": ["beach_front: 52 tris to 53 (landable), 7 standoff tris to 54 (sailable)"]}
SHORT = {**LONG, "L": 8.0, "s": 4.5, "start": [670.0, -1168.3], "end": [678.0, -1167.6],
         "run": [[670.0, -1168.3], [674.0, -1168.0], [678.0, -1167.6]],
         "mint": "670,-1168.3:678,-1167.6:3.6:4.4:pins=7,17:landable",
         "bank": "674,-1167.95:7:0.75:3.6:along=670,-1168.3/678,-1167.6"}
DIRECT = {"block": [10, 18], "L": 12.0, "s": 20.0, "ok": True, "shape": "A", "ground": "grass", "pins": None,
          "start": [690.0, -1180.0], "end": [690.0, -1192.0], "run": [[690.0, -1180.0], [690.0, -1192.0]],
          "mint": "690,-1180:690,-1192:2.4:4.6:landable", "bank": None, "grafted": [], "notes": []}
SITES = [LONG, SHORT, DIRECT]


def _real_install():
    """The install, resolved ONCE here, before any test closes the fall-through: the real-bytes tests pass it
    explicitly, so no call in this module ever auto-detects the game."""
    from ff9mapkit import config
    try:
        import UnityPy  # noqa: F401
        g = config.find_game_path(None)
        return g if (g / "StreamingAssets").is_dir() else None
    except Exception:
        return None


REAL_GAME = _real_install()


@pytest.fixture(autouse=True)
def _pin(monkeypatch):
    """NEVER THE REAL INSTALL by accident: a missing path raises instead of falling through to the game."""
    from ff9mapkit import config
    monkeypatch.delenv("FF9_GAME_PATH", raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for name in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, name, lambda: [])


# ---------------------------------------------------------------- the sites
def test_the_site_under_a_click_centres_the_beach_on_it():
    assert BE.lengths_at(SITES, 674.0, -1168.0) == [8.0, 16.0]
    assert BE.nearest(SITES, 674.0, -1168.0) is SHORT              # the nearer middle
    assert BE.nearest(SITES, 674.0, -1168.0, length=16.0) is LONG
    assert BE.nearest(SITES, 690.0, -1186.0) is DIRECT
    assert BE.nearest(SITES, 500.0, -500.0) is None and BE.lengths_at(SITES, 500.0, -500.0) == []
    held = json.loads(json.dumps(SHORT))                           # a fresh read's equal site is the held one
    assert BE.nearest(SITES, 674.0, -1168.0, prefer=held) == SHORT
    assert BE.nearest(SITES, 674.1, -1168.0, length=16.0, prefer=dict(LONG)) is LONG


def test_a_site_s_verdict_ghost_marks_and_words():
    assert BE.verdict(LONG)["ok"]
    assert BE.verdict(None)["why"] == "no beach fits this stretch of coast"
    v = BE.verdict(LONG, edited_by=["FF9CustomMap-world"])
    assert not v["ok"] and "already edited in FF9CustomMap-world" in v["why"]
    tris, rim = BE.ghost(LONG)
    assert tris.shape == (4, 3, 3) and rim.shape == (3, 3) and set(rim[:, 1]) == {BE.RIBBON_Y}
    assert [len(r) for r in BE.runs(SITES)] == [3, 2, 3]           # every passing site, the longest first
    assert BE.words(LONG) == ("a 16 u beach on grass ground, the bank lowered first; grafts Beach1, Sea1, Sea2 "
                              "(engine patch s178)")
    assert BE.words(DIRECT) == "a 12 u beach on grass ground; the block's own parts"


def test_the_sites_are_scanned_once_per_block(monkeypatch, tmp_path):
    from ff9mapkit import provision
    monkeypatch.setattr(provision, "cache_dir", lambda: tmp_path / "cache")
    scans = []
    game = _game(tmp_path)
    ss = BE.sites(game, (10, 18), scan=lambda bx, by, **k: scans.append((bx, by)) or [dict(LONG)])
    assert ss == [LONG] and BE.sites(game, (10, 18), scan=lambda *a, **k: 1 / 0) == [LONG]
    BE.sites(game, (3, 13), scan=lambda bx, by, **k: scans.append((bx, by)) or [])
    assert scans == [(10, 18), (3, 13)]


# ---------------------------------------------------------------- the command, the row
def test_the_command_its_disc4_step_and_its_row():
    one, four = BE.commands("M", LONG, report="a.json", report4="b.json")
    assert one == ["world-transplant", "--mod-folder", "M", "--cell", "10,18", "--donor", "10,18", "--in-place",
                   "--bank-lower", LONG["bank"], "--virgin-mint", LONG["mint"], "--graft-parts",
                   "--report-json", "a.json"]
    assert four == one[:-2] + ["--disc", "4", "--skip-mirror", "--report-json", "b.json"]
    a = cli.build_parser().parse_args(four)
    assert (a.disc, a.skip_mirror, a.in_place, a.virgin_mint, a.bank_lower, a.graft_parts) == (
        4, True, True, LONG["mint"], LONG["bank"], True)
    row = RC.row_for(BE.site_command("-", LONG, dry_run=False))
    assert row == {"table": "beach", "cell": [10, 18], "virgin_mint": LONG["mint"], "bank_lower": LONG["bank"],
                   "graft_parts": True}
    assert RC.label(row) == "new beach at 673.968, -1167.78 on block (10, 18), grafted"
    assert RC.anchor(row) == (673.9685, -1167.7795)
    assert RC.replay_window({"row": row, "cells": [[10, 18]]}) == {(10, 18)}      # its own block, no ring
    assert BE.row_site(SITES, row) is LONG
    plain = RC.row_for(BE.site_command("-", DIRECT, dry_run=False))
    assert plain == {"table": "beach", "cell": [10, 18], "virgin_mint": DIRECT["mint"]}
    assert BE.row_site(SITES, plain) is DIRECT and BE.row_site(SITES, {**plain, "graft_parts": True}) is None
    with pytest.raises(ValueError, match=r"not --disc, --skip-mirror"):
        RC.row_for(four[:-2])
    for extra in (["--fresh"], ["--band-convert", "1,1:sea1"], ["--allow-entrances"]):
        with pytest.raises(ValueError, match=r"a \[\[beach\]\] row is one new beach in place"):
            RC.row_for(BE.site_command("-", LONG, dry_run=False) + extra)


# ---------------------------------------------------------------- the CLI's verdict and the [[beach]] row
def _stub_beach(monkeypatch):
    calls = []

    def shore(donor, size=(1, 1), *, bank=None, mint=None, disc=1, **k):
        calls.append(("build", tuple(donor), json.dumps(bank, sort_keys=True), json.dumps(mint, sort_keys=True),
                      disc))
        return ["a tweak"], ["beach_front: 52 tris to 53 (landable), 7 standoff tris to 54 (sailable)"]

    def morph(mod, **k):
        calls.append(("morph", str(mod), k["disc"], k["skip_mirror"], k["dry_run"], k["graft"]))
        return {"op": "morph-in-place", "cell": list(k["cell"]), "touched": ["terrain", "beach1"], "clean": True,
                "dry_run": k["dry_run"], "deployed": [], "grafted": list(GRAFTED) if k["graft"] else [],
                "gates": [{"gate": "frame", "ok": True}]}
    monkeypatch.setattr(CM, "build_shore_tweaks", shore)
    monkeypatch.setattr(TR, "morph_in_place", morph)
    return calls


def test_report_json_carries_the_beach_s_grafts(monkeypatch, tmp_path):
    _stub_beach(monkeypatch)
    game = _game(tmp_path)
    rep = tmp_path / "v.json"
    assert cli.main(["--game", str(game)] + BE.site_command("M", LONG, report=rep)) == 0
    v = json.loads(rep.read_text())
    assert v["ok"] and v["dry_run"] and v["cell"] == [10, 18] and v["grafted"] == GRAFTED


def test_the_beach_row_is_the_command(monkeypatch, tmp_path):
    """A [[beach]] row runs world-transplant --in-place --virgin-mint itself: the same builder call and the same morph
    call as the command typed by hand; composed into a draft it adds the disc-4 call, onto a live folder it does not."""
    calls = _stub_beach(monkeypatch)
    game = _game(tmp_path)
    src = _mod(game, "Src", ((0, 0),))
    assert cli.main(["--game", str(game)] + BE.site_command("Src", LONG, dry_run=False)) == 0
    by_hand = list(calls)
    assert by_hand[0][0] == "build" and by_hand[-1][-1] is True              # the specs, and the graft
    calls.clear()
    row = RC.row_for(BE.site_command("-", LONG, dry_run=False))
    body = {k: v for k, v in row.items() if k != "table"}
    out = FU.compose_layout("Src", {"beach": [dict(body)]}, game=game)
    assert out["clean"] and calls == by_hand
    calls.clear()
    d = D.ensure_draft(src, game=game, root=tmp_path / "drafts")
    FU.compose_layout(str(d), {"beach": [dict(body)]}, game=game)
    assert [c[2:4] for c in calls if c[0] == "morph"] == [(1, False), (4, True)]
    odd = FU.compose_layout("Src", {"beach": [{**body, "side": "sea"}]}, game=game, dry_run=True)
    assert not odd["clean"] and "unknown key(s) ['side']" in odd["gates"][-1]["error"]
    with pytest.raises(ValueError, match=r"\[\[beach\]\] reshapes a coast of the game's own map"):
        FU.compose_layout("Src", {"beach": [dict(body)]}, game=game, disc=2, dry_run=True)


# ---------------------------------------------------------------- the Graft.txt sidecar
def test_the_graft_sidecar_merges_in_the_engine_s_order(tmp_path):
    game = _game(tmp_path)
    rel = M.graft_sidecar_relpath(1, 10, 18)
    assert rel == "FF9_Data/WorldMap/Disc1/0_1/r18/Block[10][18] Graft.txt"
    p = M.deploy_graft_sidecar(["Sea2", "Beach1"], mod_folder="Mod", disc=1, x=10, y=18, game=game)
    assert p == game / "Mod" / rel and p.read_text(encoding="utf-8") == "Beach1, Sea2"
    M.deploy_graft_sidecar(["Sea1"], mod_folder="Mod", disc=1, x=10, y=18, game=game)
    assert p.read_text(encoding="utf-8") == "Beach1, Sea1, Sea2"                 # a second edit keeps the first's
    p.write_text("sea2,  beach1\nSEA1 bogus Sea2", encoding="utf-8")
    assert M.read_graft_sidecar(p) == ["Sea2", "Beach1", "Sea1"]                 # the engine's reading
    assert M.read_graft_sidecar(tmp_path / "none.txt") == []
    with pytest.raises(ValueError, match=r"cannot graft \['Object'\]"):
        M.deploy_graft_sidecar(["Object"], mod_folder="Mod", disc=1, x=10, y=18, game=game)
    led = [json.loads(line) for line in (game / "Mod" / ".ff9world.jsonl").read_text().splitlines()]
    assert led and all(r.get("part") == "Graft" for r in led)                   # ledgered: the mirror and revert see it


def test_the_virgin_mint_spec_reads_landable():
    m = CM.parse_virgin_mint_spec("1,2:3,4:3.6:4.4:pins=7,17:landable")
    assert m == {"start": [1.0, 2.0], "end": [3.0, 4.0], "width": 3.6, "swash": 4.4, "pins_from": [7, 17],
                 "landable": True}
    assert "landable" not in CM.parse_virgin_mint_spec("1,2:3,4")


# ---------------------------------------------------------------- the beach card
@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6", reason="GUI extra not installed")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _card(app, tmp_path, runner, stack=(), sites=SITES):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worldbeach import BeachTool
    from ff9mapkit.workspace.worldview3d import WorldView3DPanel
    game = _game(tmp_path)
    src = _mod(game, "FF9CustomMap-world", ((0, 0),))
    panel = WorldView3DPanel(pick_palette("dark"))
    tool = BeachTool(pick_palette("dark"), panel, game_fn=lambda: game, source_fn=lambda: src, runner=runner,
                     drafts_root=tmp_path / "drafts", sync=True, stack_fn=lambda: list(stack),
                     outline_fn=lambda cell: [] if cell == "-" else [dict(s) for s in sites])
    tool.open_tool()
    return tool, panel, game, src


def _ok(kind, argv):
    return {"ok": True, "dry_run": kind == "check", "cell": [10, 18], "blocks": [[10, 18]], "written": [],
            "grafted": list(GRAFTED) if "--graft-parts" in argv else [],
            "gates": [{"gate": "frame", "ok": True}, {"gate": "stitch", "ok": True}], "refused": None}


def test_the_card_offers_the_lengths_that_fit_and_accepts_on_both_discs(app, tmp_path):
    from .test_worldforest import Scripted
    run = Scripted(_ok)
    tool, panel, _g, _s = _card(app, tmp_path, run)
    tool.place(674.0, -1168.0, 2.0)
    assert [tool.length_box.itemData(i) for i in range(tool.length_box.count())] == [8.0, 16.0]
    assert tool.length() == 16.0 and tool._site == LONG                  # the longest, by default
    assert tool.site_lbl.text().startswith("A 16 u beach on grass ground")
    assert len(panel._overlays) == 2 + 3                                 # the ghost (fill, ribbon) + every site's mark
    tool.length_box.setCurrentIndex(tool.length_box.findData(8.0))
    assert tool._site == SHORT
    tool.length_box.setCurrentIndex(tool.length_box.findData(16.0))
    tool._timer.stop()
    tool._check()
    text = tool.verdict_lbl.text()
    assert "Passes every gate (2)" in text and "grafts Beach1, Sea1, Sea2" in text and "Dream World IX engine only" in text
    assert tool.accept_btn.isEnabled()
    tool.accept_btn.click()
    calls = run.argvs[1:]
    assert len(calls) == 2 and "--disc" not in calls[0] and calls[1][calls[1].index("--disc") + 1] == "4"
    assert all("--graft-parts" in c and LONG["mint"] in c for c in calls)
    assert D.recipe_rows(tool.draft())[0] == {"table": "beach", "cell": [10, 18], "virgin_mint": LONG["mint"],
                                               "bank_lower": LONG["bank"], "graft_parts": True}


def test_the_card_says_where_no_beach_fits(app, tmp_path):
    from .test_worldforest import Scripted
    run = Scripted(_ok)
    tool, _p, _g, _s = _card(app, tmp_path, run)
    tool.place(650.0, -1150.0)                           # the same block, no site by the click
    tool._timer.stop()
    tool._check()
    assert not run.argvs and tool._site is None and not tool.length_box.isEnabled()
    assert "click by one of the marked stretches" in tool.verdict_lbl.text()
    tool2, _p2, _g2, _s2 = _card(app, tmp_path / "b", run, sites=[])
    tool2.place(674.0, -1168.0)
    assert "No beach fits block (10, 18)'s coast" in tool2.site_lbl.text()


def test_the_card_offers_no_site_on_a_block_already_edited(app, tmp_path):
    from .test_world_interior import _bm, GRASS, _MAIN_U
    from .test_worldforest import Scripted
    game = _game(tmp_path)
    M.deploy_override(_bm([(((0, 3.0, 0), (4, 3.0, 0), (0, 3.0, -4)), GRASS, _MAIN_U)], name="Block[10][18] Terrain",
                          x=10, y=18), mod_folder="Other", game=game, part="Terrain", disc=1)
    run = Scripted(_ok)
    tool, _p, _g, _s = _card(app, tmp_path, run, stack=[str(game / "Other")])
    tool.place(674.0, -1168.0)
    tool._timer.stop()
    tool._check()
    assert not run.argvs and "already edited in Other" in tool.verdict_lbl.text()


def test_the_card_opens_on_a_placed_beach_and_says_it_back(app, tmp_path):
    from .test_worldforest import Scripted
    run = Scripted(_ok)
    tool, _p, _g, _s = _card(app, tmp_path, run)
    row = RC.row_for(BE.site_command("-", SHORT, dry_run=False))
    notes = []
    tool.edit_row(row, label="beach", on_accepted=lambda: None, on_cancel=lambda note=None: notes.append(note))
    assert tool._site == SHORT and tool.length() == 8.0 and tool.row() == row and not notes
    tool.close_tool()
    gone = {**row, "virgin_mint": "1,1:2,2:3.6:4.4:landable"}
    with pytest.raises(ValueError, match=r"is not one of block \(10, 18\)'s sites"):
        tool.edit_row(gone, label="beach", on_accepted=lambda: None, on_cancel=lambda note=None: notes.append(note))


# ---------------------------------------------------------------- on real bytes (install-gated)
# The in-game proof (2026-12-16, studies/overworld-editor/C42.md): this spec, deployed in place on stock block (10,18)
# with --graft-parts, drew its foam and shallows on the s178 engine, and the Blue Narciss sailed up to it and put the
# party ashore; the same beach without :landable kept them aboard.
PROVEN = ("666.9,-1168.6:681.1,-1168.2:3.6:4.4:pins=7,17:landable",
          "674.0,-1168.4:7:0.75:3.6:along=666.9,-1168.6/681.1,-1168.2")


def _install():
    if REAL_GAME is not None:
        return REAL_GAME
    warnings.warn("the beach's real-bytes proofs went unchecked: no FF9 install + UnityPy. Re-run in the MAIN repo "
                  "(C:/gd/Dream-World-IX/ff9mapkit).", UserWarning)
    pytest.skip("needs the FF9 install + UnityPy")


def test_the_scan_finds_the_beach_the_boat_landed_on():
    from ff9mapkit.world import beachscan as BS
    real = _install()
    ss = BS.scan_block(10, 18, game=real)
    assert len(ss) == 1
    s = ss[0]
    assert s["shape"] == "B" and s["grafted"] == GRAFTED and s["mint"].endswith(":landable")
    assert max(abs(a - b) for a, b in zip(s["start"] + s["end"], (666.9, -1168.6, 681.1, -1168.2))) < 1.6
    assert s["notes"] and "tris to 53 (landable)" in s["notes"][0]


def _wash_topos(real, mint):
    """The water topographs under the wash, 5-11u out from the chord's middle (where the hull stops), after the
    beach's tweaks applied to stock (10,18)."""
    from ff9mapkit.world import beachscan as BS
    tw, _notes = BS.build((10, 18), mint, PROVEN[1], game=real)
    out = set()
    pts = [(674.0, -1168.4 - d) for d in (5.0, 7.0, 9.0, 11.0)] + [(668.0, -1174.0), (680.0, -1174.0)]
    for p in ("sea2", "sea1", "sea3", "sea5", "sea4"):
        polys = []
        for tri in TR.world_tris(10, 18, p, disc=1, game=real):
            poly = tri
            for t in tw:
                poly = t.apply(p, poly)
                if poly is None:
                    break
            if poly is not None:
                polys.append(poly)
        polys += [list(e) for t in tw if getattr(t, "part", None) == p for e in (t.emit() or ())]
        for poly in polys:
            for x, z in pts:
                if _pip(x, z, poly):
                    out.add(CM.decode_id(int(round(poly[0][3][0])))["topograph"])
    return out


def _pip(x, z, poly):
    (ax, _ay, az), (bx, _by, bz), (cx, _cy, cz) = (v[0] for v in poly[:3])
    d = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz)
    if abs(d) < 1e-12:
        return False
    l1 = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / d
    l2 = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / d
    return min(l1, l2, 1 - l1 - l2) >= -1e-9


def test_the_wash_is_landable_only_with_landable():
    """THE A/B the in-game control ran: the same beach, the same water parts; only :landable retags the wash 53."""
    real = _install()
    landable = _wash_topos(real, PROVEN[0])
    plain = _wash_topos(real, PROVEN[0].replace(":landable", ""))
    assert landable == {53}, landable
    assert 53 not in plain and plain <= {54, 55, 57}, plain


def test_a_grafted_part_is_written_beside_its_sidecar(tmp_path):
    real = _install()
    mod = tmp_path / "Mod"                               # outside the install: an absolute mod folder
    from ff9mapkit.world import beachscan as BS
    tw, _notes = BS.build((10, 18), PROVEN[0], PROVEN[1], game=real)
    with pytest.raises(ValueError, match=r"carries no 'beach1' part.*--graft-parts"):
        TR.morph_in_place(str(mod), cell=(10, 18), tweaks=list(tw), game=real, dry_run=True)
    tw, _notes = BS.build((10, 18), PROVEN[0], PROVEN[1], game=real)    # (a tweak counts what it applied: fresh ones)
    s = TR.morph_in_place(str(mod), cell=(10, 18), tweaks=list(tw), game=real, skip_mirror=True, graft=True)
    assert s["clean"] and s["grafted"] == GRAFTED
    side = mod / M.graft_sidecar_relpath(1, 10, 18)
    assert side.read_text(encoding="utf-8") == "Beach1, Sea1, Sea2"
    names = {p.name for p in side.parent.glob("Block[[]10[]][[]18[]] *.ff9mesh")}
    assert {"Block[10][18] Beach1.ff9mesh", "Block[10][18] Sea1.ff9mesh", "Block[10][18] Sea2.ff9mesh"} <= names
    gates = {g["gate"]: g["ok"] for g in s["gates"]}
    assert gates["in-place-frame[beach1]"] and gates["stitch"]          # a grafted part keeps off the block border


def test_a_wall_tri_refuses_in_words():
    """It raised ZeroDivisionError, which took the scan of the whole block (4,14) and (8,15) down with it."""
    from ff9mapkit.world import beachscan as BS
    real = _install()
    tris = BS.read_block((8, 15), game=real)
    row = BS.try_span((8, 15), (566.116, -992.446), (564.55, -984.642), tris=tris, game=real)
    assert not row["ok"] and not row.get("error") and "vertical (wall) tri" in row["why"]
