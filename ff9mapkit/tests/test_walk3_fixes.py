"""Fixes from the third walk (the reference pages run for real), one fence each."""
from __future__ import annotations

from ff9mapkit import cli


def _parse(argv):
    args = cli.build_parser().parse_args(argv)
    cli._carry_global_mod_folder(args, argv)
    return args


def test_a_global_mod_folder_reaches_verbs_that_define_their_own():
    """CLI.md documents global flags before the verb, but `deploy` (and ~40 verbs) define their own
    --mod-folder, whose default overwrote the root value: `--mod-folder MINE deploy f.toml` planned into
    FF9CustomMap, the shared folder the user had just tried to avoid."""
    assert _parse(["--mod-folder", "MINE", "deploy", "f.toml", "--id", "30987"]).mod_folder == "MINE"
    assert _parse(["--mod-folder=MINE", "deploy", "f.toml"]).mod_folder == "MINE"
    assert _parse(["--mod-folder", "MINE", "battle-deploy", "b.toml"]).mod_folder == "MINE"
    # the verb's own flag still wins, and no flag keeps the verb's resolver default (None)
    assert _parse(["--mod-folder", "MINE", "deploy", "f.toml", "--mod-folder", "THEIRS"]).mod_folder == "THEIRS"
    assert _parse(["deploy", "f.toml"]).mod_folder is None


def test_a_campaign_deploys_to_its_own_folder_unless_one_is_typed(tmp_path):
    """`deploy-campaign` ignored the manifest's mod_folder and always took the root default FF9CustomMap --
    and build-all's printed "Next: deploy-campaign ... --apply" then wholesale-replaced the shared folder.
    The Workspace already deployed to plan.mod_folder; the CLI now does too, unless a folder is typed."""
    from ff9mapkit import deploy
    args = _parse(["deploy-campaign", "c.toml"])
    assert args._mod_folder_typed is False
    assert _parse(["deploy-campaign", "c.toml", "--mod-folder", "X"])._mod_folder_typed is True
    assert _parse(["--mod-folder", "X", "deploy-campaign", "c.toml"])._mod_folder_typed is True
    import inspect
    assert inspect.signature(deploy.deploy_campaign).parameters["mod_folder"].default is None


def test_an_unknown_campaign_entry_is_said_not_a_traceback():
    import pytest
    from types import SimpleNamespace as NS
    from ff9mapkit import deploy
    plan = NS(members=[NS(name="IC_ENT", new_id=4200)], entry_name=None)
    assert deploy.resolve_entry(plan, "IC_ENT") == 4200
    with pytest.raises(deploy.DeployError, match="IC_ENT"):
        deploy.resolve_entry(plan, "IC_ENTRANCE")


def test_an_fbg_prefixed_borrow_bg_is_refused(tmp_path):
    """The build and the engine both compose FBG_N<area>_<borrow_bg>, so FORMAT.md's own example
    `borrow_bg = "FBG_N15_..."` named a doubled folder (FBG_N15_FBG_N15_...) the game never finds."""
    from ff9mapkit import build, pack
    proj_dir = pack.new_project("ROOM", tmp_path, area=11)
    t = proj_dir / "room.field.toml"
    t.write_text(t.read_text(encoding="utf-8").replace("area = 11", 'area = 11\nborrow_bg = "FBG_N15_KUIN_MAP310_KM_ENT_0"'),
                 encoding="utf-8")
    problems = build.validate(build.FieldProject.load(t))
    assert any("starts with FBG_" in p and "'KUIN_MAP310_KM_ENT_0'" in p for p in problems), problems


def test_lint_says_a_missing_field_block_instead_of_crashing(tmp_path, capsys):
    """BATTLE_DESIGN's ledger snippet pasted alone made `lint` traceback `KeyError: 'id'`."""
    t = tmp_path / "snip.field.toml"
    t.write_text('[[npc]]\nname = "elder"\npos = [0, 0]\n', encoding="utf-8")
    assert cli.main(["lint", str(t)]) == 1
    out = capsys.readouterr().out
    assert "ERROR" in out and "[field]" in out


def test_walkmesh_verify_takes_an_obj_and_refuses_other_files_cleanly(tmp_path, capsys):
    """`walkmesh verify` on an .obj (what --editable and Blender write) tracebacked "not a .bgi"."""
    obj = tmp_path / "w.obj"
    obj.write_text("o ground\nv 0 0 0\nv 100 0 0\nv 0 0 100\nf 1 2 3\n", encoding="utf-8")
    cli.main(["walkmesh", "verify", str(obj)])
    assert "1 tris" in capsys.readouterr().out
    bad = tmp_path / "notes.txt"
    bad.write_text("hello", encoding="utf-8")
    assert cli.main(["walkmesh", "verify", str(bad)]) == 2
    assert "give a .field.toml" in capsys.readouterr().err


def test_a_misspelled_battle_sim_retune_stat_is_named():
    """A typo'd retune stat (phys_defense) was a raw dataclass TypeError traceback."""
    import inspect
    from ff9mapkit.battle.sim import data
    assert "unknown stat" in inspect.getsource(data)


_DRIFT_TREE = '''
[[npc]]
name = "sim"
preset = "vivi"
pos = [-300, -500]

[behavior]
counters = ["hunger"]

[[behavior.drift]]
counter = "hunger"
by = -1
clamp = [0, 100]
every = 0

[[behavior.unit]]
npc = "sim"
  [[behavior.unit.branch]]
  do = { hold_post = true }
'''


def test_behavior_lint_compiles_the_tree(tmp_path, capsys):
    """`behavior lint` ran the validator and the route sweeps but never compiled, so it printed "clean" on
    trees `behavior compile` and the build refuse -- here a drift with every = 0."""
    from ff9mapkit import pack
    t = pack.new_project("ROOM", tmp_path, area=11) / "room.field.toml"
    t.write_text(t.read_text(encoding="utf-8") + _DRIFT_TREE, encoding="utf-8")
    rc = cli.main(["behavior", "lint", str(t)])
    out = capsys.readouterr().out
    assert rc == 1 and "every" in out, out


def test_campaign_dialogue_review_hands_members_the_shared_flags():
    """`ff9mapkit dialogue campaign.toml` loaded each member bare, so a member gating on a campaign [[flag]]
    was skipped ("unknown flag name") and the stolen-ember review read 0 lines."""
    import inspect
    src = inspect.getsource(cli)
    assert "FieldProject.load(p, flag_names=shared)" in src
