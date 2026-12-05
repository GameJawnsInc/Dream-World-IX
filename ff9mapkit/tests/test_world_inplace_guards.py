"""Two guards the coast research (rung C38's map) tripped over, each fenced here without the install.

1. ``world-transplant --in-place`` reads and writes ONE disc of the game's own map (disc 1, or disc 4 for its replay).
   It has no separate target, so a ``--target-disc`` used to be silently ignored: asked to morph into a blank world's
   draft (disc 9), it read the game's own disc-1 coast, passed every gate and would have written ``Disc1`` into the
   blank world's draft. It now refuses that, and any ``--disc`` outside 1 and 4, in plain words before anything is
   read (every reader here explodes if it is called).
2. The wall-cycle harvest (``coastmorph._harvest_wall_cycles``) takes a window's own 4-phase wall U cycle only when
   its 4 phases are ONE TILE (0.0625) apart round the 0.25 strip, the +0.25 wrap fold included: each within half a
   tile of its own slot of one common one-tile lattice (stock's own cycles drift that far). A minted wall's U runs by
   along-shore length, and on minted bytes the harvest took the fake cycle 0.7421/0.7615/0.8057/0.8265, which the
   ramp check let through. Every stock window is unchanged: ``studies/overworld-editor/perf/harvest_identity.py``
   scans every block of discs 1 and 4 old vs new.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from ff9mapkit import cli, config
from ff9mapkit.world import coastmorph as CM, extract as X, transplant as TR

BUMP = ["--cliff-bump", "1,2:3,4:2.5"]
#: the fake cycle the harvest took on a minted island's wall (research map, sketch B on disc 1)
MINTED = (0.7421, 0.7615, 0.8057, 0.8265)
#: a stock non-grass wall's own ramp (the comma's and the crescent's desert walls)
CRESCENT = (0.4277, 0.4902, 0.5527, 0.6152)
#: the grass wall's phases (coastmorph's CYC)
GRASS = (0.8242, 0.7617, 0.6992, 0.8867)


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


# ------------------------------------------------------------------------------- 2. the one-tile wall-cycle harvest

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


def test_the_minted_fake_cycle_does_not_harvest(monkeypatch):
    # the minted wall, two columns per phase: four clean clusters, so the old rule took them as a cycle
    us = list(MINTED) * 2
    assert _harvest(us) == []
    assert not CM._one_tile_cycle(MINTED)
    # THE CHECK CAN FAIL: without the one-tile rule the same specimen harvests the fake cycle again
    monkeypatch.setattr(CM, "_one_tile_cycle", lambda us_: True)
    got = _harvest(us)
    assert len(got) == 6 and sorted(got[0]) == list(MINTED)


def test_a_stock_one_tile_cycle_still_harvests():
    got = _harvest(list(CRESCENT) * 2)
    assert len(got) == 6                                       # every cyclic order of the 4 phases, as before
    assert sorted(got[0]) == list(CRESCENT)
    assert all(sorted(c) == list(CRESCENT) and c[0] == CRESCENT[0] for c in got)


def test_the_wrap_fold_still_yields_the_one_tile_cycle():
    # two wrap gaps carry the seam form 0.6777 (= 0.4277 + 0.25): unfolded, the heavier seam cluster pushes 0.6152
    # out of the top 4 and the set comes out wrong; folded onto 0.4277 it is the crescent's cycle
    got = _harvest(list(CRESCENT) + [0.6777, 0.6777])
    assert got and sorted(got[0]) == list(CRESCENT)


#: the loosest cycle any stock window builds with (block (5,14), discs 1 and 4): two phases 8 texels apart, each
#: still within half a tile of its own slot -- the rule must keep it (harvest_identity.py measured every one)
STOCK_LOOSEST = (0.6992, 0.7773, 0.7852, 0.8711)


@pytest.mark.parametrize("us", [CRESCENT, GRASS, (0.9277, 0.4902, 0.5527, 0.6152),       # a +0.25 form folds
                                (0.7617, 0.8242, 0.8867, 0.9473),                         # stock (7,17)
                                (0.2588, 0.3115, 0.3818, 0.4443),                         # stock (9,0)
                                STOCK_LOOSEST])
def test_one_tile_cycles(us):
    assert CM._one_tile_cycle(us)


@pytest.mark.parametrize("us", [MINTED,
                                # the two fake cycles the old harvest handed the builder on a fresh mint of the
                                # same sketch (harvest_identity.py minted: both ramp-consistent, both accepted)
                                (0.7415, 0.7743, 0.8076, 0.8409), (0.774, 0.7921, 0.8378, 0.8598),
                                (0.70, 0.71, 0.72, 0.73),                                 # four phases in one tile
                                (0.4277, 0.4902, 0.5527),                                 # not four
                                (0.4277, 0.4902, 0.5527, 0.6152, 0.6777),
                                # stock (8,12)'s and (8,8)'s non-cycles: a phase exactly halfway between two slots,
                                # refused whatever the float noise (no stock window builds with either)
                                (0.4824, 0.4902, 0.6152, 0.6758), (0.4805, 0.4883, 0.5566, 0.6758)])
def test_not_one_tile_cycles(us):
    assert not CM._one_tile_cycle(us)
