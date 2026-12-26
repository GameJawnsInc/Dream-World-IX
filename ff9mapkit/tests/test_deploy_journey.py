"""Offline tests for journey deploy (ff9mapkit.deploy.deploy_journey, extracted from tools/deploy_journey.py
-- now a thin shim). The revert renderers + name/capture helpers need no game; a dry-run uses the bundled
example manifest. The actual --apply install + in-game playtest are verified by a human (Hard Constraint §2)."""
from __future__ import annotations

import ast
import runpy
from pathlib import Path

import pytest

from ff9mapkit import deploy

REPO = Path(__file__).resolve().parents[2]
EXAMPLE = REPO / "ff9mapkit" / "examples" / "world_hub" / "journeys.toml"


def test_the_repo_tool_can_accept_moved_flag_numbers(monkeypatch):
    """The app runs tools/deploy_journey.py in a checkout. A deploy that moves saved numbers stops with "re-run with
    --reflow-flags", and the tool answered that with "unrecognized arguments"."""
    import importlib.util
    path = REPO / "tools" / "deploy_journey.py"
    if not path.is_file():
        pytest.skip("an installed copy has no tools/")
    spec = importlib.util.spec_from_file_location("deploy_journey_tool", path)
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    seen = []
    monkeypatch.setattr(tool.deploy, "deploy_journey", lambda path, **kw: seen.append(kw["allow_reflow"]) or {"rc": 0})
    assert tool.main(["j.toml", "--apply", "--reflow-flags"]) == 0 and tool.main(["j.toml", "--apply"]) == 0
    assert seen == [True, False]


def test_render_unified_revert_runs_in_reverse_order():
    txt = deploy._render_unified_revert(["a.py", "b.py", None], "x")
    ast.parse(txt)
    assert "runpy.run_path" in txt
    assert txt.index("'b.py'") < txt.index("'a.py'")          # reverse deploy order (undo last first)
    assert "None" not in txt.split("REVERTS = [")[1].split("]")[0]   # the None step is dropped


def test_render_folder_revert_restores_snapshot(tmp_path):
    live, snap = tmp_path / "live", tmp_path / "snap"
    snap.mkdir(); (snap / "m.txt").write_text("snap", encoding="utf-8")
    live.mkdir(); (live / "stale.txt").write_text("stale", encoding="utf-8")
    txt = deploy._render_folder_revert(live, snap, "x")
    ast.parse(txt)
    exec(compile(txt, "<r>", "exec"), {})
    assert (live / "m.txt").exists() and not (live / "stale.txt").exists()


def test_render_link_revert_restores_backups(tmp_path):
    live = tmp_path / "a.eb"; live.write_bytes(b"NEW")
    bkp = tmp_path / "a.eb.bk"; bkp.write_bytes(b"OLD")
    txt = deploy._render_link_revert([{"backups": [(str(live), str(bkp))]}], "x")
    ast.parse(txt)
    exec(compile(txt, "<r>", "exec"), {})
    assert live.read_bytes() == b"OLD"


def test_capture_path_copies_and_skips_none(tmp_path):
    src = tmp_path / "revert_campaign.py"; src.write_text("print('x')", encoding="utf-8")
    dst = deploy._capture_path(str(src), tmp_path / "rv", "revert_journey_campaign_foo.py")
    assert dst and Path(dst).name == "revert_journey_campaign_foo.py"
    assert Path(dst).read_text(encoding="utf-8") == "print('x')"
    assert deploy._capture_path(None, tmp_path / "rv", "x.py") is None        # nothing to capture


@pytest.mark.skipif(not EXAMPLE.is_file(), reason="no bundled example journeys.toml")
def test_single_folder_name():
    from ff9mapkit import journey
    m = journey.load_journeys(EXAMPLE)
    assert deploy._single_folder_name(m, "X") == "FF9CustomMap-X"             # bare name -> prefixed
    assert deploy._single_folder_name(m, "FF9CustomMap-Y") == "FF9CustomMap-Y"  # already prefixed -> as-is
    assert deploy._single_folder_name(m, None).startswith("FF9CustomMap-")    # derived from the hub name


@pytest.mark.skipif(not EXAMPLE.is_file(), reason="no bundled example journeys.toml")
def test_deploy_journey_dry_run_touches_nothing(tmp_path):
    report = deploy.deploy_journey(EXAMPLE, apply=False, backups_dir=tmp_path / "bk", reverts_dir=tmp_path / "rv",
                                   verbose=False)
    assert report["ok"] is True and report["rc"] == 0 and report["revert"] is None
    assert not (tmp_path / "rv").exists() and not (tmp_path / "bk").exists()   # dry-run writes nothing


def test_cli_registers_both_deploy_commands(tmp_path, monkeypatch):
    """`ff9mapkit deploy-campaign` / `deploy-journey` are wired (the installed-copy multi-field deploy), and a
    dry-run via cli.main returns 0 + the per-user cache (FF9MAPKIT_DATA here) stays clean."""
    from ff9mapkit import cli
    p = cli.build_parser()
    assert p.parse_args(["deploy-campaign", "x"]).func.__name__ == "_cmd_deploy_campaign"
    assert p.parse_args(["deploy-journey", "y"]).func.__name__ == "_cmd_deploy_journey"
    if EXAMPLE.is_file():
        monkeypatch.setenv("FF9MAPKIT_DATA", str(tmp_path))      # route the cache to tmp (dry-run writes nothing)
        assert cli.main(["deploy-journey", str(EXAMPLE)]) == 0
        assert not (tmp_path / "deploy").exists()


def _fake_apply(tmp_path, monkeypatch, *, entry_start=None):
    """Run ``_apply_journey`` with every builder and installer faked; returns the kwargs each step was given."""
    from types import SimpleNamespace as NS
    from ff9mapkit import build, campaign, journey, newgame
    seen = {"campaigns": [], "order": [], "built": []}
    monkeypatch.setattr(campaign, "build_campaign", lambda *a, **k: (seen["built"].append(k), {"warnings": []})[1])
    monkeypatch.setattr(journey, "manifest_flag_names", lambda m: {})
    monkeypatch.setattr(journey, "generate_hub", lambda *a, **k: {
        "spec": NS(camera="c.bgx"), "path": tmp_path / "hub.field.toml", "home": None, "flag_names": {}, "sets": frozenset(), "said": []})
    monkeypatch.setattr(journey, "preflight_collisions", lambda *a, **k: NS(has_blockers=False))
    monkeypatch.setattr(journey, "render_collision_report", lambda c: "")
    monkeypatch.setattr(build.FieldProject, "load", classmethod(lambda cls, p, **k: NS()))
    monkeypatch.setattr(build, "build_mod", lambda *a, **k: {"warnings": []})

    def fake_deploy(dist, **k):
        seen["campaigns"].append(k)
        seen["order"].append("campaign")
        return {"rc": 0, "revert": None}
    monkeypatch.setattr(deploy, "deploy_campaign", fake_deploy)
    monkeypatch.setattr(deploy, "_run_links", lambda *a, **k: (seen["order"].append("links"), (None, True))[1])
    monkeypatch.setattr(deploy, "_install_hub", lambda *a, **k: None)
    monkeypatch.setattr(deploy, "_capture_path", lambda *a, **k: None)

    def fake_wire(game, target, **k):
        seen["wire"] = (target, k)
        return {"ok": True, "revert": None}
    monkeypatch.setattr(newgame, "wire_from_stock", fake_wire)
    steps = [journey.CampaignDeployStep(folder=f, campaign_path=tmp_path / f / "campaign.toml", flag_base=8712,
                                        mod_folder=f"FF9CustomMap-{f}", id_lo=lo, id_hi=lo + 1, members=2,
                                        is_entry=f == "one", start=entry_start if f == "one" else None)
             for f, lo in (("one", 6000), ("two", 6010))]
    plan = journey.JourneyDeployPlan(hub_field_id=4600, hub_folder="FF9CustomMap-hub", campaign_steps=steps, links=[],
                                     bare_entries=[], folder_conflicts=[], entry_field_id=6000)
    manifest = NS(hub={"name": "H"}, hub_room=None, path=tmp_path / "journeys.toml", removed=[], rows=[])
    said = []
    rc, _rev = deploy._apply_journey(manifest, plan, game=tmp_path, newgame="entry", hub_out=None,
                                     backups_dir=tmp_path / "b", reverts_dir=tmp_path / "r", out=said.append,
                                     err=said.append)
    assert rc == 0, said
    return seen


def test_a_journey_can_be_deployed_again(tmp_path, monkeypatch):
    """The second deploy of any journey was refused (tutorial 07, played 2026-12-22): each folder still carried the
    first deploy's door links, the guard against losing them stopped the install, and the journey deploy -- which
    writes them again in its next step -- never said so."""
    seen = _fake_apply(tmp_path, monkeypatch)
    assert [k["allow_link_wipe"] for k in seen["campaigns"]] == [True, True]
    assert seen["order"] == ["campaign", "campaign", "links"]          # the links go back on after every install


@pytest.mark.parametrize("single", [None, ""])
def test_two_campaigns_with_one_mod_folder_need_a_folder_each_or_one_for_all(tmp_path, monkeypatch, single):
    """The second would replace the first, whole. The refusal names both ways out, and one folder for all is not refused."""
    from ff9mapkit import campaign
    from .test_journey_doors import BODY
    from .test_journeystart import _campaign, _write

    def built(*_a, **_k):
        raise RuntimeError("it got to the build")
    monkeypatch.setattr(campaign, "build_campaign", built)
    for name, ids in (("one", 6000), ("two", 6100)):
        _campaign(tmp_path, name, ids, [name.upper()], extra={name.upper(): BODY})
        p = tmp_path / name / "campaign.toml"
        p.write_text(p.read_text(encoding="utf-8").replace(f'"FF9CustomMap-{name}"', '"FF9CustomMap"'), encoding="utf-8")
    p = _write(tmp_path, '[[journey]]\ncampaigns = ["one"]\n\n[[journey]]\ncampaigns = ["two"]\n')
    game = tmp_path / "game"
    game.mkdir()
    said = []
    monkeypatch.setattr(deploy, "_emit", lambda verbose: (lambda *a: said.append(" ".join(map(str, a))),) * 2)

    assert deploy.deploy_journey(p, game=game, apply=True, single_folder=single, backups_dir=tmp_path / "b",
                                 reverts_dir=tmp_path / "r")["rc"] == 2
    if single is None:
        assert "  'one' and 'two' both -> 'FF9CustomMap'" in said and "leave out --separate-folders" in said[-1]
    else:
        assert "it got to the build" in said[-1] and not any("mod_folder" in line for line in said)
    assert not list(game.iterdir())


def test_new_game_can_read_the_rooms_this_deploy_installed(tmp_path, monkeypatch):
    """On a first deploy the folders are not in FolderNames yet, so the opening room's script read as unknown and its
    background sound was cut instead of carried over."""
    target, k = _fake_apply(tmp_path, monkeypatch)["wire"]
    assert target == 6000 and k["mod_folder"] == "FF9CustomMap-hub"
    assert k["also"] == ["FF9CustomMap-hub", "FF9CustomMap-one", "FF9CustomMap-two"]


def test_the_first_room_is_built_with_the_start_new_game_skips(tmp_path, monkeypatch):
    from ff9mapkit.journeystart import Start
    start = Start(scenario=2600)
    assert [k["journey_start"] for k in _fake_apply(tmp_path, monkeypatch, entry_start=start)["built"]] == [start, None]


@pytest.mark.parametrize("single", [None, ""])
def test_new_game_into_the_opening_of_two_journeys_is_refused_first(tmp_path, monkeypatch, single):
    """It was refused in step 4 of 4: after every campaign, the links and the hub were installed."""
    from ff9mapkit import campaign, journey

    def built(*_a, **_k):
        raise AssertionError("something was built")
    monkeypatch.setattr(campaign, "build_campaign", built)
    monkeypatch.setattr(journey, "generate_hub", built)
    p = tmp_path / "journeys.toml"
    p.write_text('[hub]\nname = "H"\nid = 4500\narea = 21\nborrow_bg = "X"\ncamera = "c.bgx"\n\n'
                 '[[journey]]\nid = "a"\nentry = 4100\n\n[[journey]]\nid = "b"\nentry = 4200\n', encoding="utf-8")
    game = tmp_path / "game"
    game.mkdir()
    for apply in (True, False):
        report = deploy.deploy_journey(p, game=game, apply=apply, newgame="entry", single_folder=single,
                                       backups_dir=tmp_path / "b", reverts_dir=tmp_path / "r", verbose=False)
        assert report["rc"] == 2 and not report["ok"], apply
    assert not list(game.iterdir()) and not (tmp_path / "b").exists() and not (tmp_path / "r").exists()


# ---------------------------------------------------------------- the undo
@pytest.mark.parametrize("single", [None, ""])
def test_each_hub_keeps_its_own_undo(tmp_path, monkeypatch, capsys, single):
    """The scripts that take a hub out again had one name for all hubs, so the deploy of a second hub wrote over the first one's:
    its undo then took out the second. ``revert_journey.py`` in the shared place undoes whichever came last."""
    from ff9mapkit import coop
    from .test_home_hub import KEEPER, MENU, _own_hub
    from ._playthrough import stand_in
    from .test_journey_doors import BODY, _install
    from .test_journeystart import _campaign
    stand_in(monkeypatch)
    monkeypatch.setattr(deploy, "_stamp", lambda n=iter(range(99)): f"2026-{next(n):04d}")
    hubs = {}
    for name, fid, first in (("one", 4500, 6000), ("two", 4700, 6400)):
        root = tmp_path / name
        root.mkdir()
        _campaign(root, f"tale_{name}", first, [f"{name.upper()}_A"], extra={f"{name.upper()}_A": BODY})
        hubs[name] = _own_hub(root, f'[[journey]]\ncampaigns = ["tale_{name}"]\n', KEEPER.format("keeper", 400) + MENU)
        room = root / "HOME" / "HOME.field.toml"
        room.write_text(room.read_text(encoding="utf-8").replace("id = 4500", f"id = {fid}")
                        .replace('name = "HOME"', f'name = "HOME_{name.upper()}"'), encoding="utf-8")
    game, there = tmp_path / "game", {}
    for path in hubs.values():
        listed = (game / "Memoria.ini").read_bytes() if there else None
        rc, _all = _install(path, tmp_path, monkeypatch, single, list_as_it_is=listed)
        assert rc == 0
        there[path] = {d.name for d in game.glob("FF9CustomMap-*") if d.is_dir()}

    def on() -> list:
        return [f for f in coop.read_folder_names((game / "Memoria.ini").read_text(encoding="utf-8")) if "FF9Custom" in f]
    first, both = there.values()
    said = [ln for ln in capsys.readouterr().out.splitlines() if ln.startswith("Revert EVERYTHING")]
    undo = [Path(ln.split(" py ", 1)[1]) for ln in said]
    assert [p.parent.name for p in undo] == ["journey-4500", "journey-4700"] and set(on()) == both
    assert (tmp_path / "r" / "revert_journey.py").read_bytes() == undo[1].read_bytes()                   # the last one
    runpy.run_path(str(undo[0]), run_name="__main__")
    assert set(on()) == both - first
    assert {d.name for d in game.glob("FF9CustomMap-*") if any(d.rglob("EVT_*"))} == both - first
    runpy.run_path(str(tmp_path / "r" / "revert_journey.py"), run_name="__main__")
    assert on() == [] and not [d for d in game.glob("FF9CustomMap-*") if any(d.rglob("EVT_*"))]


# ---------------------------------------------------------------- one mod folder for all of it
@pytest.fixture
def two(tmp_path, monkeypatch):
    """A hub with the stories aerie and village. ``put(...)`` deploys it into a made-up game, ``campaign(...)`` one of them alone."""
    from types import SimpleNamespace as NS

    from ._playthrough import stand_in
    from .test_home_hub import KEEPER, MENU, _own_hub
    from .test_journey_doors import _install
    from .test_startcard import ROWS, _aerie, _village
    stand_in(monkeypatch)
    monkeypatch.setattr(deploy, "_stamp", lambda n=iter(range(99)): f"2026-{next(n):04d}")
    _aerie(tmp_path)
    _village(tmp_path)
    path = _own_hub(tmp_path, ROWS, KEEPER.format("keeper", 400) + MENU)
    assert _install(path, tmp_path, monkeypatch, None)[0] == 0                   # as every deploy did it: a folder for each
    n = iter(range(99))

    def put(**kw):
        k = next(n)
        return deploy.deploy_journey(path, **{"game": tmp_path / "game", "apply": True, "backups_dir": tmp_path / f"b{k}",
                                              "reverts_dir": tmp_path / f"r{k}", **kw})["rc"]

    def campaign(folder, **kw):
        k = next(n)
        return deploy.deploy_campaign(tmp_path / folder / "campaign.toml", game=tmp_path / "game", backups_dir=tmp_path / f"b{k}",
                                      reverts_dir=tmp_path / f"r{k}", no_warp=True, **kw)["rc"]
    return NS(path=path, put=put, campaign=campaign, game=tmp_path / "game", root=tmp_path)


def test_a_hub_goes_into_one_folder_by_itself(two, capsys):
    """And whoever has it in several from before is told which ones to switch off."""
    from ff9mapkit.deploystack import dictionary_ids_at
    capsys.readouterr()
    assert two.put() == 0
    assert set(dictionary_ids_at(two.game / "FF9CustomMap-home")) == {4500, 6000, 6001, 6002, 6100, 6101}
    said = capsys.readouterr().out
    for name in ("aerie", "village"):
        assert f"Untick FF9CustomMap-{name} in the launcher (MODS > Installed Mods). All that it has is in FF9CustomMap-home now." in said
    # ... but not of a folder with something else in it
    extra = two.game / "FF9CustomMap-aerie" / "DictionaryPatch.txt"
    extra.write_text(extra.read_text(encoding="utf-8") + "FieldScene 7777 11 ELSE ELSE 7777\n", encoding="utf-8")
    assert two.put() == 0
    said = capsys.readouterr().out
    assert "Untick FF9CustomMap-aerie" not in said and "Untick FF9CustomMap-village" in said


@pytest.mark.parametrize("apply", [False, True])
def test_one_story_alone_does_not_go_into_the_folder_of_all(two, capsys, apply):
    """It would replace the whole of it, or land below it, where nobody sees it."""
    assert two.put() == 0

    def files() -> dict:
        return {p: p.read_bytes() for p in two.game.rglob("*") if p.is_file() and p.suffix != ".ff9lock"}
    was = files()
    capsys.readouterr()
    assert two.campaign("aerie", mod_folder="FF9CustomMap-home", apply=apply) == 2
    said = capsys.readouterr().err
    assert "FF9CustomMap-home has a hub and all of its stories in it, and this would replace them with this one campaign." in said
    assert f"Deploy the hub: ff9mapkit deploy-journey {two.path} --apply." in said
    assert two.campaign("aerie", apply=apply) == 2
    assert "and the game goes on showing the copy there." in capsys.readouterr().err
    assert files() == was
    assert two.campaign("aerie", mod_folder="FF9CustomMap-home", apply=False, allow_name_collision=True) == 0


def test_the_doors_between_forks_are_written_where_the_rooms_are(two, monkeypatch):
    """``--apply-links`` looked into each campaign's own folder, also when the game has all of it in one."""
    into = []
    monkeypatch.setattr(deploy, "_run_links", lambda *a, mod_folder_override=None, **kw: (into.append(mod_folder_override), (None, True))[1])
    two.put(apply=False, apply_links=True)
    assert two.put() == 0
    two.put(apply=False, apply_links=True)
    assert into == [None, "FF9CustomMap-home", "FF9CustomMap-home"]


def test_the_commands_know_both_ways(tmp_path, monkeypatch):
    from ff9mapkit import cli
    seen = []
    monkeypatch.setattr(deploy, "deploy_journey", lambda path, **kw: seen.append(kw["single_folder"]) or {"rc": 0})
    for more in ([], ["--separate-folders"], ["--single-folder", "FF9CustomMap-x"], ["--single-folder"]):
        assert cli.main(["deploy-journey", "j.toml", *more]) == 0
    assert seen == ["", None, "FF9CustomMap-x", ""]
