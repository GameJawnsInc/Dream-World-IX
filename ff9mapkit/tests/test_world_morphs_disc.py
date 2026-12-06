"""Coast morphs on the disc they name (rung C38's hardening lane). Two old call sites ran disc 1 whatever disc they
were given, each fenced here without the install:

1. A ``[[morph]]`` recipe row (``world-fuse``'s compose) ran ``world-transplant --in-place`` with no ``--disc``, so a
   compose on disc 4 morphed disc 1 (with ``--skip-mirror``, disc 4 was never touched), and a compose on disc 2, 3 or 9
   morphed disc 1 instead of reaching the in-place refusal. The row now morphs the compose disc, as ``[[sink]]`` sinks
   it, and a disc with no map of its own is refused in words before any step runs. A disc-1 compose runs the same
   argv it always did.
2. ``world-morphs --disc 4`` found its windows on disc 4 but probed every depth on disc 1 (the builders and the
   in-place dry run were handed no disc), and printed deploy lines with no ``--disc``, which morph disc 1. The probes
   now read the scanned disc and a disc-4 line carries ``--disc 4``; a disc-1 catalog is the text it always was.
   ``studies/overworld-editor/perf/harvest_identity.py`` patched the disc in for its own disc-4 scan
   (``_thread_disc``); the product now does what that patch did.
"""
from __future__ import annotations

import shlex

import pytest

from ff9mapkit import cli
from ff9mapkit.world import coastedit as CE
from ff9mapkit.world import coastmorph as CM
from ff9mapkit.world import coastscan as CS
from ff9mapkit.world import draft as D
from ff9mapkit.world import fuse as FU
from ff9mapkit.world import transplant as TR

from .test_world_forestedit import _game, _mod
from .test_worldcoast import CLIFF, _pin  # noqa: F401  (the autouse install guard)

SP = "211.6758,-512.0000:192.0000,-547.8594:2.5"
ROW = {"cell": [3, 8], "verb": "cliff-bump", "window": [[211.6758, -512.0], [192.0, -547.8594]], "depth": 2.5}


def _stub_morphs(monkeypatch):
    """The builder and the in-place morph record the disc they were asked for; nothing reads or writes."""
    calls = []

    def bump(donor, p0, p1, depth, **k):
        calls.append(("build", k.get("disc", 1)))
        return ["a tweak"]

    def morph(mod, **k):
        calls.append(("morph", k.get("disc", 1), k.get("skip_mirror"), k.get("dry_run")))
        return {"op": "morph-in-place", "cell": list(k["cell"]), "touched": ["terrain"], "clean": True,
                "dry_run": k["dry_run"], "deployed": [], "gates": [{"gate": "frame", "ok": True}]}
    monkeypatch.setattr(CM, "cliff_bump", bump)
    monkeypatch.setattr(TR, "morph_in_place", morph)
    return calls


def _argvs(monkeypatch):
    """Every world-transplant argv a [[morph]] row hands the CLI parser (the row's own command, as typed)."""
    seen = []
    real = CE.command

    def command(*a, **k):
        argv = real(*a, **k)
        seen.append(argv)
        return argv
    monkeypatch.setattr(CE, "command", command)
    return seen


def _recipe(tmp_path):
    p = tmp_path / "recipe.toml"
    p.write_text('[[morph]]\ncell = [3, 8]\nverb = "cliff-bump"\nwindow = [[211.6758, -512.0], [192.0, -547.8594]]\n'
                 'depth = 2.5\n', encoding="utf-8")
    return p


# ---------------------------------------------------------------- 1. the [[morph]] row runs on the compose disc
def test_a_morph_row_composed_on_disc_4_morphs_disc_4(monkeypatch, tmp_path):
    calls = _stub_morphs(monkeypatch)
    game = _game(tmp_path)
    _mod(game, "Src", ((0, 0),))
    out = FU.compose_layout("Src", {"morph": [dict(ROW)]}, game=game, disc=4, dry_run=True, skip_mirror=True)
    assert out["clean"], out["gates"]
    assert calls == [("build", 4), ("morph", 4, True, True)]
    calls.clear()
    out = FU.compose_layout("Src", {"morph": [dict(ROW)]}, game=game, disc=4)        # a real run onto a live folder
    assert out["clean"] and calls == [("build", 4), ("morph", 4, False, False)]


def test_a_morph_row_composed_on_disc_4_into_a_draft_runs_once(monkeypatch, tmp_path):
    """A draft's extra disc-4 call is disc 1's other half; a disc-4 compose IS disc 4, so it runs once."""
    calls = _stub_morphs(monkeypatch)
    game = _game(tmp_path)
    src = _mod(game, "Src", ((0, 0),))
    d = D.ensure_draft(src, game=game, root=tmp_path / "drafts")
    assert FU.compose_layout(str(d), {"morph": [dict(ROW)]}, game=game, disc=4)["clean"]
    assert [c[1] for c in calls if c[0] == "morph"] == [4]
    calls.clear()
    assert FU.compose_layout(str(d), {"morph": [dict(ROW)]}, game=game)["clean"]    # disc 1: both halves, as before
    assert [c[1:3] for c in calls if c[0] == "morph"] == [(1, False), (4, True)]


@pytest.mark.parametrize("disc", [2, 3, 9])
def test_a_morph_row_on_a_disc_with_no_map_of_its_own_is_refused_before_any_step(monkeypatch, tmp_path, disc):
    calls = _stub_morphs(monkeypatch)
    monkeypatch.setattr(TR, "sink", lambda *a, **k: calls.append(("sink", k.get("disc"))) or {"clean": True})
    game = _game(tmp_path)
    _mod(game, "Src", ((0, 0),))
    doc = {"sink": [{"at": [100.0, -100.0]}], "morph": [dict(ROW)]}        # the sink runs first in the tier
    for dry in (True, False):
        with pytest.raises(ValueError, match=rf"Compose with --disc 1 or --disc 4, not --disc {disc}\."):
            FU.compose_layout("Src", doc, game=game, disc=disc, dry_run=dry)
    assert calls == []
    code = cli.main(["--game", str(game), "world-fuse", str(_recipe(tmp_path)), "--mod-folder", "Src",
                     "--disc", str(disc), "--dry-run"])
    assert code == 2 and calls == []


def test_world_fuse_on_disc_4_morphs_disc_4(monkeypatch, tmp_path):
    calls = _stub_morphs(monkeypatch)
    game = _game(tmp_path)
    _mod(game, "Src", ((0, 0),))
    assert cli.main(["--game", str(game), "world-fuse", str(_recipe(tmp_path)), "--mod-folder", "Src", "--disc", "4",
                     "--dry-run", "--skip-mirror"]) == 0
    assert calls == [("build", 4), ("morph", 4, True, True)]


@pytest.mark.parametrize("dry,skip,ent", [(True, False, False), (False, False, False), (True, True, False),
                                          (False, True, True), (False, False, True)])
def test_a_disc_1_morph_row_runs_the_argv_it_always_ran(monkeypatch, tmp_path, dry, skip, ent):
    """Disc 1 is unchanged: the row's argv is the command typed by hand, with no --disc, on a live folder and into a
    draft (where the disc-4 half is the second call)."""
    _stub_morphs(monkeypatch)
    seen = _argvs(monkeypatch)
    game = _game(tmp_path)
    src = _mod(game, "Src", ((0, 0),))
    row = {**ROW, "allow_entrances": True} if ent else dict(ROW)
    flags = (["--allow-entrances"] if ent else []) + (["--skip-mirror"] if skip else []) + (["--dry-run"] if dry else [])
    for folder in ("Src", str(D.ensure_draft(src, game=game, root=tmp_path / "drafts"))):
        seen.clear()
        assert FU.compose_layout(folder, {"morph": [row]}, game=game, dry_run=dry, skip_mirror=skip)["clean"]
        head = ["world-transplant", "--mod-folder", folder, "--cell", "3,8", "--donor", "3,8", "--in-place",
                "--cliff-bump", SP]
        want = [head + flags]
        if folder != "Src" and not dry and not skip:
            want.append(head + ["--disc", "4"] + (["--allow-entrances"] if ent else []) + ["--skip-mirror"])
        assert seen == want


# ---------------------------------------------------------------- 2. world-morphs probes and deploys its own disc
#: the deploy spec of the scanned window below (test_worldcoast's CLIFF run, ends as scanned)
SCAN_SP = "211.6800,-512.0000:192.0000,-547.8600:2.5"


def _stub_scan(monkeypatch, *, ceiling=2.5):
    """One scanned cliff window (whatever the disc); the builders and the in-place dry run record their disc."""
    calls = []
    monkeypatch.setattr(CS, "beach_windows", lambda bx, by, **k: [])
    monkeypatch.setattr(CS, "cliff_windows", lambda bx, by, **k: [
        {"kind": "cliff", "cell": (bx, by), "run": [tuple(p) for p in CLIFF["run"]], "start": tuple(CLIFF["start"]),
         "end": tuple(CLIFF["end"]), "L": CLIFF["L"], "n": CLIFF["n"]}])

    def builder(name):
        def f(cell, p0, p1, depth, **k):
            calls.append((name, k.get("disc", 1)))
            if depth > ceiling:
                raise ValueError("the reach envelope is exceeded")
            return ["a tweak"]
        return f
    for name in ("cliff_bump", "cliff_headland", "cliff_bay"):
        monkeypatch.setattr(CM, name, builder(name))

    def morph(mod, **k):
        calls.append(("morph", k.get("disc", 1)))
        return {"op": "morph-in-place", "clean": True, "gates": []}
    monkeypatch.setattr(TR, "morph_in_place", morph)
    return calls


@pytest.mark.parametrize("disc", [1, 4])
def test_world_morphs_probes_every_depth_on_the_disc_it_scanned(monkeypatch, disc):
    calls = _stub_scan(monkeypatch)
    wins = CS.scan_block(3, 8, disc=disc)
    assert wins[0]["probes"]["cliff-bump"]["depth"] == 2.5
    assert calls and {d for _n, d in calls} == {disc}, calls


def test_a_disc_4_catalog_deploys_on_disc_4_and_a_disc_1_catalog_is_unchanged(monkeypatch):
    _stub_scan(monkeypatch)
    wins = CS.scan_block(3, 8, verbs=("cliff-bump",), disc=4)
    four = [ln.strip() for ln in CS.format_catalog(wins, "M", disc=4).splitlines() if "deploy:" in ln]
    one = [ln.strip() for ln in CS.format_catalog(wins, "M").splitlines() if "deploy:" in ln]
    assert one == ['deploy: ff9mapkit world-transplant --mod-folder "M" --cell 3,8 --donor 3,8 --in-place '
                   f'--cliff-bump "{SCAN_SP}"']
    assert four == [one[0] + " --disc 4"]
    a = cli.build_parser().parse_args(shlex.split(four[0])[2:])      # the line runs as printed
    assert (a.disc, a.in_place, a.cliff_bump, a.cell) == (4, True, SCAN_SP, "3,8")


def test_world_morphs_prints_the_disc_it_scanned(monkeypatch, capsys):
    _stub_scan(monkeypatch)
    assert cli.main(["world-morphs", "--block", "3,8", "--verbs", "cliff-bump", "--disc", "4",
                     "--mod-folder", "M"]) == 0
    out = capsys.readouterr().out
    assert f'--cliff-bump "{SCAN_SP}" --disc 4' in out


@pytest.mark.parametrize("disc", [2, 3, 9])
def test_world_morphs_refuses_a_disc_with_no_map_of_its_own(monkeypatch, capsys, disc):
    calls = _stub_scan(monkeypatch)
    assert cli.main(["world-morphs", "--block", "3,8", "--disc", str(disc)]) == 2
    assert f"Pass --disc 1 or --disc 4, not --disc {disc}." in capsys.readouterr().err
    assert calls == []
