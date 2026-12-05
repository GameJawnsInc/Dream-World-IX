"""Two guards the coast research (rung C38's map) tripped over, each fenced here without the install.

1. ``world-transplant --in-place`` reads and writes ONE disc of the game's own map (disc 1, or disc 4 for its replay).
   It has no separate target, so a ``--target-disc`` used to be silently ignored: asked to morph into a blank world's
   draft (disc 9), it read the game's own disc-1 coast, passed every gate and would have written ``Disc1`` into the
   blank world's draft. It now refuses that, and any ``--disc`` outside 1 and 4, in plain words before anything is
   read (every reader here explodes if it is called).
2. The wall-cycle harvest (``coastmorph._harvest_wall_cycles``) reads a window's own 4-phase wall U cycle only from
   a wall the game authored: every left-column U on the atlas's texel grid (x/1024). Every stock wall vertex of discs
   1 and 4 is; a minted wall's U runs by along-shore length and falls between texels, and on minted bytes the harvest
   took the fake cycle 0.7421/0.7615/0.8057/0.8265, which the ramp check let through. The cycle's SPACING is not the
   test: stock windows build with cycles that are not one tile apart ((21,9), (6,15)), looser than the fakes, and a
   spacing rule refused them. ``studies/overworld-editor/perf/harvest_identity.py`` holds it old vs new (every stock
   wall vertex, every sub-window of every stock cliff run, the scanner, the minted sketch).
"""
from __future__ import annotations

import json
import struct
from types import SimpleNamespace

import pytest

from ff9mapkit import cli, config
from ff9mapkit.world import coastmorph as CM, extract as X, transplant as TR

BUMP = ["--cliff-bump", "1,2:3,4:2.5"]


def _texels(*ks):
    """Stock wall U values are whole texels of the 1024-wide atlas."""
    return tuple(k / 1024.0 for k in ks)


#: the fake cycle the harvest took on a minted island's wall (research map, sketch B on disc 1)
MINTED = (0.7421, 0.7615, 0.8057, 0.8265)
#: more of the same mint's wall clusters: the two fakes the old harvest handed the builder on a fresh mint of the
#: sketch (both accepted), and a near-lattice one only the ramp check stopped
MINTED_MORE = [(0.7415, 0.7743, 0.8076, 0.8409), (0.774, 0.7921, 0.8378, 0.8598), (0.7403, 0.8033, 0.8653, 0.947)]
#: a stock non-grass wall's own ramp (the comma's and the crescent's desert walls): 0.4277/0.4902/0.5527/0.6152
CRESCENT = _texels(438, 502, 566, 630)
#: stock walls whose cycle is NOT one tile apart, and the builder takes it (the review's census): (21,9)
#: 0.752/0.7598/0.8164/0.8242 and (6,15) 0.6992/0.8242/0.8379/0.8906
STOCK_21_9 = _texels(770, 778, 836, 844)
STOCK_6_15 = _texels(716, 844, 858, 912)


def _args(*extra):
    return cli.build_parser().parse_args(["world-transplant", "--mod-folder", "MOD", "--cell", "2,7", "--donor", "2,7",
                                          *extra])


@pytest.fixture
def no_reads(monkeypatch):
    """Every reader, builder and writer the command could reach explodes when called: a refusal must come first."""
    called = []

    def boom(name):
        def f(*a, **k):
            called.append(name)
            raise AssertionError(f"{name} was called -- the refusal must come before anything is read")
        return f
    for mod, names in ((TR, ("world_tris", "world_tris_stacked", "build_grow_tweaks", "excise_plan", "morph_in_place",
                             "transplant", "transplant_region")),
                       (CM, ("CliffWindow", "cliff_bump", "cliff_headland", "cliff_bay", "cliff_lobes", "beach_bump",
                             "beach_reshape", "beach_slide", "beach_rebuild", "beach_mint", "build_shore_tweaks")),
                       (X, ("read_block",)),
                       (config, ("find_game_path",))):
        for n in names:
            monkeypatch.setattr(mod, n, boom(f"{mod.__name__.rsplit('.', 1)[-1]}.{n}"))
    return called


# ------------------------------------------------------------------------------------- 1. the in-place disc guard

@pytest.mark.parametrize("td", [9, 1, 4])
def test_in_place_refuses_a_target_disc_before_any_read(no_reads, capsys, td):
    assert cli._cmd_world_transplant(_args("--in-place", *BUMP, "--target-disc", str(td))) == 2
    err = capsys.readouterr().err
    assert f"--target-disc {td} is not allowed" in err, err
    assert "game's own map" in err
    assert no_reads == []


@pytest.mark.parametrize("disc", [9, 2, 3, 0])
def test_in_place_refuses_a_disc_outside_1_and_4_before_any_read(no_reads, capsys, disc):
    assert cli._cmd_world_transplant(_args("--in-place", *BUMP, "--disc", str(disc))) == 2
    err = capsys.readouterr().err
    assert f"Pass --disc 1 or --disc 4, not --disc {disc}." in err, err
    assert no_reads == []


def test_the_refusal_lands_in_the_report_json(no_reads, tmp_path):
    rep = tmp_path / "rep.json"
    assert cli._cmd_world_transplant(_args("--in-place", *BUMP, "--target-disc", "9", "--dry-run",
                                           "--report-json", str(rep))) == 2
    got = json.loads(rep.read_text(encoding="utf-8"))
    assert got["ok"] is False and got["written"] == []
    assert "--target-disc 9 is not allowed" in got["refused"]["message"]
    assert no_reads == []


@pytest.mark.parametrize("disc", [1, 4])
def test_disc_1_and_4_still_reach_the_morph(monkeypatch, capsys, disc):
    seen = []
    monkeypatch.setattr(TR, "build_grow_tweaks", lambda *a, **k: ([], []))

    def bump(cell, p0, p1, d, **kw):
        seen.append(kw["disc"])
        raise ValueError("reached the builder")
    monkeypatch.setattr(CM, "cliff_bump", bump)
    assert cli._cmd_world_transplant(_args("--in-place", *BUMP, "--disc", str(disc))) == 2
    assert seen == [disc]
    assert "reached the builder" in capsys.readouterr().err


def test_a_carry_still_takes_its_target_disc(monkeypatch):
    got = {}
    monkeypatch.setattr(TR, "build_grow_tweaks", lambda *a, **k: ([], []))

    def carry(mod, **kw):
        got.update(kw)
        raise ValueError("captured")
    monkeypatch.setattr(TR, "transplant", carry)
    args = cli.build_parser().parse_args(["world-transplant", "--mod-folder", "MOD", "--cell", "16,10",
                                          "--donor", "7,17", "--target-disc", "9", "--all-sea-target"])
    assert cli._cmd_world_transplant(args) == 2
    assert got["target_disc"] == 9 and got["disc"] == 1


# ------------------------------------------------------------------------- 2. the wall-cycle harvest reads stock walls

def _window(left_us):
    """A synthetic wall: one clean 2-tri gap per value, its left column (base + crease) carrying that U."""
    base = [(4.0 * i, 0.0, 0.0) for i in range(len(left_us) + 1)]
    crease = [(4.0 * i, 2.0, -2.0) for i in range(len(left_us) + 1)]
    quads = []
    for i, u in enumerate(left_us):
        bl, cl, br, cr = base[i], crease[i], base[i + 1], crease[i + 1]
        t1 = [(bl, (0, 1, 0), (u, 0.92), (0,)), (cl, (0, 1, 0), (u, 0.89), (0,)),
              (br, (0, 1, 0), (u + 0.0625, 0.92), (0,))]
        t2 = [(cl, (0, 1, 0), (u, 0.89), (0,)), (cr, (0, 1, 0), (u + 0.0625, 0.89), (0,)),
              (br, (0, 1, 0), (u + 0.0625, 0.92), (0,))]
        quads.append([t1, t2])
    win = SimpleNamespace(quads=quads)
    return win, [CM._pk(p) for p in base], [CM._pk(p) for p in crease]


def _harvest(left_us):
    win, bk, ck = _window(left_us)
    return CM._harvest_wall_cycles(win, bk, ck, len(left_us))


def _cycle(got):
    return sorted(got[0]) if got else None


@pytest.mark.parametrize("us", [STOCK_21_9, STOCK_6_15])
def test_a_stock_cycle_that_is_not_one_tile_apart_still_harvests(us):
    # THE REVIEW'S FINDING: a rule on the cycle's spacing refused these, and stock windows built on them went from
    # gates-clean to refused. Two columns per phase, as the 6- and 8-gap windows on them give.
    got = _harvest(list(us) * 2)
    assert len(got) == 6                                       # every cyclic order of the 4 phases, as before
    assert _cycle(got) == [round(u, 4) for u in us]


def test_the_minted_fake_cycle_does_not_harvest(monkeypatch):
    # the minted wall, two columns per phase: four clean clusters, so the old harvest took them as a cycle
    us = list(MINTED) * 2
    assert _harvest(us) == []
    # THE CHECK CAN FAIL: without the texel rule the same specimen harvests the fake cycle again
    monkeypatch.setattr(CM, "_texel_exact", lambda us_: True)
    got = _harvest(us)
    assert len(got) == 6 and _cycle(got) == list(MINTED)


@pytest.mark.parametrize("us", MINTED_MORE)
def test_the_other_minted_clusters_do_not_harvest(us):
    assert _harvest(list(us) * 2) == []


def test_a_near_coincident_pair_does_not_harvest():
    # the review's shape for the old spacing rule: phases 0 / 0.01 / 0.125 / 0.1875 round the strip (a pair almost on
    # top of each other) passed it as "one tile apart". A wall that clusters so is not one the game authored
    assert _harvest([0.75, 0.76, 0.875, 0.9375] * 2) == []


def test_one_column_between_texels_spoils_the_window():
    us = list(CRESCENT) * 2
    assert _harvest(us)
    us[5] += 0.0004                                            # 0.4 texel: not a wall the game authored
    assert _harvest(us) == []


def test_a_stock_one_tile_cycle_still_harvests():
    got = _harvest(list(CRESCENT) * 2)
    assert len(got) == 6
    assert _cycle(got) == [0.4277, 0.4902, 0.5527, 0.6152]
    assert all(c[0] == 0.4277 for c in got)


def test_the_wrap_fold_still_yields_the_stock_cycle():
    # two wrap gaps carry the seam form 0.6777 (= 0.4277 + 0.25, a whole texel too): unfolded, the heavier seam
    # cluster pushes 0.6152 out of the top 4; folded onto 0.4277 it is the crescent's cycle
    seam = CRESCENT[0] + 0.25
    got = _harvest(list(CRESCENT) + [seam, seam])
    assert _cycle(got) == [0.4277, 0.4902, 0.5527, 0.6152]


def _f32_next(x):
    """The float32 one step above ``x`` (a whole-texel U that went through float32 arithmetic)."""
    return struct.unpack("<f", struct.pack("<I", struct.unpack("<I", struct.pack("<f", x))[0] + 1))[0]


@pytest.mark.parametrize("us", [CRESCENT, STOCK_21_9, STOCK_6_15, _texels(716, 780, 844, 908),   # the grass CYC
                                _texels(0, 4, 970), (), (_f32_next(872 / 1024.0),)])              # 0.9473 the seam
def test_texel_exact(us):
    assert CM._texel_exact(us)


@pytest.mark.parametrize("us", [MINTED, *MINTED_MORE, (0.4277,), _texels(438, 502) + (0.5 / 1024 + 0.5,),
                                # the minted sketch's nearest miss: 0.001 texel off, inside a looser tolerance
                                (0.8515615463256836,)])
def test_not_texel_exact(us):
    assert not CM._texel_exact(us)
