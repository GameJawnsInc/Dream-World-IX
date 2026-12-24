"""Behavioural tests for the per-id field deploy into a SHARED mod folder (``ff9mapkit.deployfield``).

What ``tools/deploy_field.py`` did inline for years now lives in the package, so an INSTALLED copy (no repo
``tools/``) reaches the same reversible, surgical deploy through ``ff9mapkit deploy --id N`` and the Workspace.
The source-structure pins live in ``test_deploy_field_script.py``; these run the real thing end to end against
a FAKE game dir under tmp_path -- never the real install: deploy into a folder other fields share, redeploy
(the prelude revert runs as a subprocess, exactly as in the dev loop), and run the generated revert.
"""
import math
import shutil
import struct
import subprocess
import sys
import wave
from pathlib import Path

import pytest

from ff9mapkit import cli, deployfield, provision, reverttmpl, sound
from ff9mapkit.battle import battlepatch as BP

FOLDER = "FF9CustomMap-shared"
FOREIGN = "FieldScene 30999 11 10 FOREIGN 30999"


def _field(tmp_path, name="ROOM", fid=4009, donor=None, text_block=1073, extra=""):
    """A minimal buildable field.toml; ``donor`` makes it a fork (``[field] source_field``)."""
    p = tmp_path / f"{name}.field.toml"
    src = f"source_field = {donor}\n" if donor is not None else ""
    tb = f"text_block = {text_block}\n" if text_block is not None else ""   # None: the field's OWN block
    p.write_text(
        f'[field]\nid = {fid}\nname = "{name}"\narea = 11\n{tb}{src}\n'
        '[camera]\npitch = 45\nfov = 42.2\n\n'
        '[walkmesh]\nquad = [[-100,-100],[100,-100],[100,100],[-100,100]]\n' + extra,
        encoding="utf-8")
    return p


@pytest.fixture
def world(tmp_path, monkeypatch):
    """A fake game whose shared folder already holds ANOTHER field's registration + battle block."""
    game = tmp_path / "game"
    live = game / FOLDER
    live.mkdir(parents=True)
    (live / "DictionaryPatch.txt").write_text(FOREIGN + "\n", encoding="utf-8", newline="\n")
    (live / "BattlePatch.txt").write_text(BP.merge_battle_patch("", ["Battle: 30055", "BackAttack 1"], 30998),
                                          encoding="utf-8", newline="\n")
    monkeypatch.setenv("FF9_GAME_PATH", str(game))           # the generated revert resolves the game itself
    monkeypatch.delenv("FF9_MOD_FOLDER", raising=False)
    return {"game": game, "live": live, "bk": tmp_path / "bk", "rv": tmp_path / "rv"}


def _deploy(world, toml, fid, **kw):
    return deployfield.deploy_field_at_id(toml, field_id=fid, mod_folder=FOLDER, game=world["game"],
                                          backups_dir=world["bk"], reverts_dir=world["rv"], **kw)


def _run_revert(path):
    # the deploy prelude runs it exactly like this (a fresh interpreter, the game from the environment)
    return subprocess.run([sys.executable, str(path)], capture_output=True, text=True)


def test_sandbox_name():
    assert deployfield.sandbox_name(4003) == "TESTROOM"                # the New-Game auto-warp + old reverts
    assert deployfield.sandbox_name("30500") == "TEST30500"


def test_deploy_merges_into_a_shared_folder_and_reverts_surgically(tmp_path, world):
    rep = _deploy(world, _field(tmp_path), 30500)
    assert rep["rc"] == 0 and rep["ok"]
    assert rep["name"] == "TEST30500" and rep["field_id"] == 30500     # forced into the slot's identity
    dp = (world["live"] / "DictionaryPatch.txt").read_text(encoding="utf-8")
    assert FOREIGN in dp, "the other field in the shared folder must keep its registration"
    assert any(ln.startswith("FieldScene 30500 ") and " TEST30500 " in ln for ln in dp.splitlines())
    assert BP.has_block((world["live"] / "BattlePatch.txt").read_text(encoding="utf-8"), 30998)
    rev = Path(rep["revert"])
    assert rev == world["rv"] / "revert_deploy_30500.py" and (world["rv"] / "revert_deploy.py").is_file()
    assert any(world["bk"].glob("DictionaryPatch.txt.preDEPLOY.*")), "the claimed-stamp backup"

    r = _run_revert(rev)
    assert r.returncode == 0, r.stderr
    dp = (world["live"] / "DictionaryPatch.txt").read_text(encoding="utf-8")
    assert FOREIGN in dp and "FieldScene 30500" not in dp
    assert not list(world["live"].rglob("EVT_TEST30500.eb.bytes")), "the revert removes the field's .eb"


def test_a_redeploy_runs_the_prior_revert_first(tmp_path, world):
    toml = _field(tmp_path)
    assert _deploy(world, toml, 30500)["rc"] == 0
    toml.write_text(toml.read_text(encoding="utf-8").replace('name = "ROOM"', 'name = "ROOM2"'), encoding="utf-8")
    rep = _deploy(world, toml, 30500, name="ROOM2")
    assert rep["rc"] == 0
    live_ebs = {p.name for p in world["live"].rglob("EVT_*.eb.bytes")}
    assert live_ebs == {"EVT_ROOM2.eb.bytes"}, "the prelude revert must have removed the slot's previous deploy"
    lines = (world["live"] / "DictionaryPatch.txt").read_text(encoding="utf-8").splitlines()
    assert [ln for ln in lines if ln.startswith("FieldScene 30500 ")] and FOREIGN in lines
    assert len([ln for ln in lines if ln.startswith("FieldScene 30500 ")]) == 1


def test_a_relaunch_note_is_owed_only_for_a_registration_the_deploy_changes(tmp_path, world, capsys):
    """The first deploy of an own-block field adds its `MessageFile` line: a RELAUNCH registers it. A redeploy
    re-adds the SAME line after its prelude revert stripped it -- judged after the prelude it read as new and
    told the owner to relaunch for a text edit the ~ reload picks up (seen in game on 31850). The verdict is
    taken against the folder as it stood before the deploy; a different block is a real change again."""
    note = "RELAUNCH to register the custom text block"
    assert _deploy(world, _field(tmp_path, text_block=None), 30500)["rc"] == 0
    first = capsys.readouterr().out
    assert "MessageFile 30500 " in first and note in first, "a NEW registration still asks for the relaunch"

    assert _deploy(world, _field(tmp_path, text_block=None), 30500)["rc"] == 0
    again = capsys.readouterr().out
    assert note not in again, "a redeploy that re-adds its own unchanged line owes no relaunch"
    assert "= MessageFile 30500 " in again and "unchanged since the last deploy" in again
    assert "MessageFile 30500 " in (world["live"] / "DictionaryPatch.txt").read_text(encoding="utf-8"), \
        "the line itself must still be written"

    assert _deploy(world, _field(tmp_path), 30500, text_block=30501)["rc"] == 0
    moved = capsys.readouterr().out
    assert "MessageFile 30501 " in moved and note in moved, "a CHANGED block is a new registration"


def test_a_failed_build_leaves_the_slot_alone(tmp_path, world):
    """Build FIRST, prelude revert second: an author error must not tear down the live deploy."""
    assert _deploy(world, _field(tmp_path), 30500)["rc"] == 0
    before = (world["live"] / "DictionaryPatch.txt").read_text(encoding="utf-8")
    bad = _field(tmp_path, name="BAD", extra='\n[[npc]]\nname = "x"\npos = "not a position"\n')
    with pytest.raises(Exception):
        _deploy(world, bad, 30500)
    assert (world["live"] / "DictionaryPatch.txt").read_text(encoding="utf-8") == before


def test_a_fork_merges_its_donor_row_and_deploys_in_place_on_its_own_donor(tmp_path, world):
    fork = _field(tmp_path, name="FORK", fid=30600, donor=351, text_block=47)
    rep = _deploy(world, fork, 30600, name="FORK")
    assert rep["rc"] == 0
    rows = (world["live"] / "ForkDonorPatch.txt").read_text(encoding="utf-8").splitlines()
    assert "30600 351" in rows
    # IN PLACE: the fork on its own donor's (real-band) id -- refused for months by the band check
    rep = _deploy(world, fork, 351, name="FORK", text_block=47)
    assert rep["rc"] == 0, "a fork deployed in place on its own donor id must not be refused"
    dp = (world["live"] / "DictionaryPatch.txt").read_text(encoding="utf-8")
    assert any(ln.startswith("FieldScene 351 ") for ln in dp.splitlines())
    rows = (world["live"] / "ForkDonorPatch.txt").read_text(encoding="utf-8").splitlines()
    assert "351 351" not in rows, "an in-place deploy maps nothing (donor == id)"


def test_an_in_place_deploy_of_a_fork_with_a_startup_beat_says_what_it_does_to_saves(tmp_path, world, capsys):
    # [startup] sets the story on every load: the point at the fork's own id, a rewrite of every entering save's
    # story in place on the real field. Both deploy (the Build tab's in-place route is this one), only one warns.
    from ff9mapkit import build as B
    fork = _field(tmp_path, name="FORK", fid=30600, donor=351, text_block=47, extra="\n[startup]\nscenario = 2610\n")
    assert _deploy(world, fork, 30600, name="FORK")["rc"] == 0
    out = capsys.readouterr().out
    assert "!! WARNING: this fork's Startup beat" not in out
    assert "keep it for a deploy at this fork's own id" in out          # lint's advisory, said on every deploy
    assert _deploy(world, fork, 351, name="FORK", text_block=47)["rc"] == 0
    out = capsys.readouterr().out
    assert "!! WARNING: " + B.startup_in_place_warning(351) in out
    assert "field 351" in out and "story progress rewritten" in out


def test_startup_rewrites_story_reads_only_a_real_donor_with_a_startup():
    from ff9mapkit import build as B
    assert B.startup_rewrites_story({"field": {"source_field": 351}, "startup": {"scenario": 0}}) == 351  # 0 is a beat
    assert B.startup_rewrites_story({"verbatim_eb": {"donor": 552}, "startup": {"flags": [{"flag": 9000, "value": 1}]}}) == 552
    assert B.startup_rewrites_story({"verbatim_eb": {"donor": 552}, "startup": {}}) is None        # sets nothing
    assert B.startup_rewrites_story({"verbatim_eb": {"donor": 552}}) is None
    assert B.startup_rewrites_story({"field": {"source_field": 4300}, "startup": {"scenario": 5}}) is None   # custom
    assert B.startup_rewrites_story({"field": {"id": 4300}, "startup": {"scenario": 5}}) is None           # novel


def test_a_novel_field_never_takes_a_real_id(tmp_path, world, capsys):
    rep = _deploy(world, _field(tmp_path), 351)
    assert rep["rc"] == 2
    assert "real ids are locked" in capsys.readouterr().err
    assert (world["live"] / "DictionaryPatch.txt").read_text(encoding="utf-8") == FOREIGN + "\n"


# ---- the CLI route: ff9mapkit deploy <field> --id N ----------------------------------------------------------
def test_cli_dry_run_prints_the_plan_and_touches_nothing(tmp_path, world, monkeypatch, capsys):
    monkeypatch.setattr(provision, "deploy_dirs", lambda: (world["bk"], world["rv"], None))
    rc = cli.main(["deploy", str(_field(tmp_path)), "--id", "30500", "--mod-folder", FOLDER])
    assert rc == 0
    out = capsys.readouterr().out
    assert "field 30500 as TEST30500" in out and FOLDER in out and "DRY-RUN" in out
    assert (world["live"] / "DictionaryPatch.txt").read_text(encoding="utf-8") == FOREIGN + "\n"
    assert not world["rv"].exists() and not world["bk"].exists()


def test_cli_apply_deploys_into_the_dirs_provision_names(tmp_path, world, monkeypatch):
    monkeypatch.setattr(provision, "deploy_dirs", lambda: (world["bk"], world["rv"], None))
    rc = cli.main(["deploy", str(_field(tmp_path)), "--id", "30500", "--name", "ROOM", "--mod-folder", FOLDER,
                   "--apply"])
    assert rc == 0
    assert (world["rv"] / "revert_deploy_30500.py").is_file()
    dp = (world["live"] / "DictionaryPatch.txt").read_text(encoding="utf-8")
    assert FOREIGN in dp and any(ln.startswith("FieldScene 30500 ") and " ROOM " in ln for ln in dp.splitlines())


def test_cli_default_folder_follows_the_documented_order(tmp_path, world, monkeypatch, capsys):
    monkeypatch.setattr(provision, "deploy_dirs", lambda: (world["bk"], world["rv"], None))
    monkeypatch.setenv("FF9_MOD_FOLDER", FOLDER)
    assert cli.main(["deploy", str(_field(tmp_path)), "--id", "30500"]) == 0
    assert f"'{FOLDER}'" in capsys.readouterr().out


@pytest.mark.parametrize("argv, why", [
    (["--name", "X"], "--name needs --id"),
    (["--text-block", "47"], "--text-block needs --id"),
    (["--id", "30500", "--allow-drop"], "dedicated-folder install"),
    (["--id", "30500", "--out-dist", "x"], "dedicated-folder install"),
])
def test_cli_refuses_flags_that_belong_to_the_other_install(tmp_path, world, capsys, argv, why):
    assert cli.main(["deploy", str(_field(tmp_path)), *argv]) == 2
    assert why in capsys.readouterr().err


# ---- where the undo lives ------------------------------------------------------------------------------------
def test_deploy_dirs_root_at_the_main_repo_on_a_checkout_and_the_cache_when_installed(monkeypatch):
    repo = provision._PKG_DATA.parent.parent.parent
    if not (repo / "tools" / "deploy_field.py").is_file():
        pytest.skip("installed-package layout: no checkout to resolve")
    bk, rv, checkout = provision.deploy_dirs()
    assert checkout == repo
    assert rv.parts[-2:] == ("tools", "scroll_out") and bk.name == "backups" and bk.parent == rv.parent.parent
    # the MAIN repo, never an ephemeral worktree (project-ff9-worktree-parked-backups)
    from ff9mapkit.editor import jobs
    assert bk.parent == jobs.main_repo_root(repo)
    monkeypatch.setattr(provision, "_is_installed_pkg", lambda: True)
    assert provision.deploy_dirs() == (provision.deploy_backups_dir(), provision.deploy_reverts_dir(), None)


def test_a_second_id_under_a_name_the_folder_already_has_is_refused(tmp_path, world, capsys):
    """Two forks from one area got one default name (TRNO_NATIVE): the second own-id deploy overwrote the
    first room's script and scene, and both ids loaded the second room. Now it stops, live folder untouched."""
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(), b.mkdir()
    assert _deploy(world, _field(a, name="TRNO_NATIVE", fid=4200), 4200, name="TRNO_NATIVE")["rc"] == 0
    before = (world["live"] / "DictionaryPatch.txt").read_text(encoding="utf-8")
    rep = _deploy(world, _field(b, name="TRNO_NATIVE", fid=4202), 4202, name="TRNO_NATIVE")
    assert rep["rc"] == 2 and not rep["ok"]
    err = capsys.readouterr().err
    assert "already has a field named TRNO_NATIVE (id 4200)" in err and "own name" in err
    assert (world["live"] / "DictionaryPatch.txt").read_text(encoding="utf-8") == before
    assert _deploy(world, _field(a, name="TRNO_NATIVE", fid=4200), 4200, name="TRNO_NATIVE")["rc"] == 0, \
        "a redeploy of the SAME id under its own name still goes through"


# ---- a revert acts on the game folder its deploy wrote to ---------------------------------------------------
def _tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


@pytest.fixture
def two_games(tmp_path, world):
    """``world``'s game is the machine's DEFAULT install ($FF9_GAME_PATH, here and in every subprocess);
    ``other`` is a second game folder, reached only by naming it (``--game``)."""
    other = tmp_path / "other_game"
    live = other / FOLDER
    live.mkdir(parents=True)
    (live / "DictionaryPatch.txt").write_text(FOREIGN + "\n", encoding="utf-8", newline="\n")
    return world, {**world, "game": other, "live": live}


def test_the_revert_of_a_game_x_deploy_undoes_game_x_not_the_default_install(tmp_path, two_games):
    """The generated revert called find_game_path() with no argument, so undoing a deploy into another game
    folder edited the DEFAULT install (2026-12: it wrote into the owner's live game)."""
    default, other = two_games
    toml = _field(tmp_path)
    assert _deploy(default, toml, 30500)["rc"] == 0                   # the default install has its own copy
    (default["rv"] / "revert_deploy_30500.py").unlink()               # (its undo is not what is tested here)
    before = _tree(default["game"])
    rep = _deploy(other, toml, 30500)
    r = _run_revert(rep["revert"])
    assert r.returncode == 0, r.stderr
    assert _tree(default["game"]) == before, "the undo edited the default install"
    assert "FieldScene 30500" not in (other["live"] / "DictionaryPatch.txt").read_text(encoding="utf-8")
    assert not list(other["live"].rglob("EVT_TEST30500.eb.bytes"))


def test_a_redeploy_into_game_x_leaves_the_default_install_alone(tmp_path, two_games):
    """The incident's path: the second deploy of the slot ran the first one's revert as its prelude."""
    default, other = two_games
    toml = _field(tmp_path)
    assert _deploy(default, toml, 30500)["rc"] == 0
    (default["rv"] / "revert_deploy_30500.py").unlink()
    before = _tree(default["game"])
    assert _deploy(other, toml, 30500)["rc"] == 0
    assert _deploy(other, toml, 30500, name="ROOM2")["rc"] == 0
    assert _tree(default["game"]) == before
    assert {p.name for p in other["live"].rglob("EVT_*.eb.bytes")} == {"EVT_ROOM2.eb.bytes"}, \
        "the prelude still undoes the slot's previous deploy in ITS folder"


def test_a_deploy_into_game_x_neither_runs_nor_loses_the_default_installs_undo(tmp_path, two_games, capsys):
    default, other = two_games
    toml = _field(tmp_path)
    assert _deploy(default, toml, 30500)["rc"] == 0
    main = default["rv"] / "revert_deploy_30500.py"
    undo, before = main.read_bytes(), _tree(default["game"])
    assert _deploy(other, toml, 30500)["rc"] == 0
    assert _tree(default["game"]) == before, "the default install's deploy was reverted by a deploy elsewhere"
    kept = list(default["rv"].glob("kept_revert_30500_*.py"))
    assert len(kept) == 1 and kept[0].read_bytes() == undo and kept[0].name in capsys.readouterr().out

    assert _deploy(default, toml, 30500, name="ROOM2")["rc"] == 0     # back home: its own undo runs again
    assert {p.name for p in default["live"].rglob("EVT_*.eb.bytes")} == {"EVT_ROOM2.eb.bytes"}
    assert "FieldScene 30500 " in (other["live"] / "DictionaryPatch.txt").read_text(encoding="utf-8")


def test_an_older_revert_with_no_recorded_folder_never_runs_for_another_game(tmp_path, two_games, monkeypatch):
    """The scripts already on disk look the default install up when they run."""
    default, other = two_games
    monkeypatch.setattr(reverttmpl, "_default_install", lambda: default["game"])
    default["rv"].mkdir()
    ran = tmp_path / "ran"
    main = default["rv"] / "revert_deploy_30500.py"
    old = f"from pathlib import Path\nBK=1; _GAME=find_game_path()\n"
    main.write_text(f"open({str(ran)!r}, 'w').close()\n#" + old.replace("\n", "\n#"), encoding="utf-8")
    assert _deploy(other, _field(tmp_path), 30500)["rc"] == 0
    assert not ran.exists() and (default["rv"] / "kept_revert_30500_unrecorded.py").is_file()

    main.write_text(f"open({str(ran)!r}, 'w').close()\n", encoding="utf-8")
    assert _deploy(default, _field(tmp_path), 30500)["rc"] == 0
    assert ran.exists(), "for the default install it is still the slot's undo"


def _old_revert(world, ran):
    """A slot's undo from before the game folder was recorded; it notes which install it would act on."""
    world["rv"].mkdir(exist_ok=True)
    main = world["rv"] / "revert_deploy_30500.py"
    main.write_text("import os\nopen({!r}, 'w').write(os.environ['FF9_GAME_PATH'])\n".format(str(ran)),
                    encoding="utf-8")
    return main


def test_an_env_var_deploy_elsewhere_keeps_the_default_installs_old_undo(tmp_path, two_games, monkeypatch, capsys):
    """$FF9_GAME_PATH aimed at a test install made every unrecorded undo look like that install's: the real one's
    was run against it and then overwritten."""
    default, other = two_games
    monkeypatch.setattr(reverttmpl, "_default_install", lambda: default["game"])
    monkeypatch.setenv("FF9_GAME_PATH", str(other["game"]))
    main = _old_revert(default, tmp_path / "ran")
    undo, toml = main.read_bytes(), _field(tmp_path)
    assert _deploy({**other, "game": None}, toml, 30500)["rc"] == 0            # the variable alone names the target
    assert "FieldScene 30500 " in (other["live"] / "DictionaryPatch.txt").read_text(encoding="utf-8")
    kept = default["rv"] / "kept_revert_30500_unrecorded.py"
    assert not (tmp_path / "ran").exists() and kept.read_bytes() == undo and kept.name in capsys.readouterr().out


def test_an_old_undo_runs_against_the_install_it_was_claimed_for(tmp_path, two_games, monkeypatch):
    """--game names the default install while $FF9_GAME_PATH names another: the undo runs, on the default one."""
    default, other = two_games
    monkeypatch.setattr(reverttmpl, "_default_install", lambda: default["game"])
    monkeypatch.setenv("FF9_GAME_PATH", str(other["game"]))
    _old_revert(default, tmp_path / "ran")
    assert _deploy(default, _field(tmp_path), 30500)["rc"] == 0
    assert (tmp_path / "ran").read_text() == str(default["game"].resolve())


def test_where_only_the_variable_names_an_install_an_old_undo_is_still_the_slots(tmp_path, world, monkeypatch):
    monkeypatch.setattr(reverttmpl, "_default_install", lambda: None)
    _old_revert(world, tmp_path / "ran")
    assert _deploy(world, _field(tmp_path), 30500)["rc"] == 0
    assert (tmp_path / "ran").exists() and not list(world["rv"].glob("kept_revert_*"))


def test_the_default_install_is_looked_up_without_the_variable(tmp_path, monkeypatch):
    from ff9mapkit import config
    saved, found, env = (tmp_path / n for n in ("saved", "found", "env"))
    for d in (saved, env, found / "StreamingAssets", found / "x64" / "FF9_Data" / "Managed"):
        d.mkdir(parents=True)
    (found / "FF9_Launcher.exe").write_bytes(b"")
    monkeypatch.setenv("FF9_GAME_PATH", str(env))
    monkeypatch.setattr(config, "_registry_candidates", lambda: [])
    monkeypatch.setattr(config, "_steam_library_candidates", lambda: [tmp_path / "gone", found])
    monkeypatch.setattr(config, "_fallback_candidates", lambda: [])
    monkeypatch.setattr(config, "_read_user_config", lambda: {"game_path": str(saved)})
    assert reverttmpl._default_install() == saved.resolve()                     # the same order as find_game_path
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    assert reverttmpl._default_install() == found.resolve()
    monkeypatch.setattr(config, "_steam_library_candidates", lambda: [])
    assert reverttmpl._default_install() is None


def test_a_revert_whose_game_folder_is_gone_says_so_and_writes_nothing(tmp_path, two_games):
    import shutil
    default, other = two_games
    rep = _deploy(other, _field(tmp_path), 30500)
    shutil.rmtree(other["game"])
    before = _tree(default["game"])
    r = _run_revert(rep["revert"])
    assert r.returncode != 0 and "is gone" in r.stderr
    assert not other["game"].exists() and _tree(default["game"]) == before


# ---- [music] file: each field's own track in a shared folder ------------------------------------------------
needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not on PATH")


@pytest.fixture
def stock_songs(monkeypatch):
    rows = [{"id": 0, "resource_id": "Sounds01/BGM_/music006", "type": "Music"},
            {"id": 9, "resource_id": "Sounds01/BGM_/music013", "type": "Music"}]
    monkeypatch.setattr(sound, "read_manifest", lambda kind="music", game=None: [dict(r) for r in rows])


def _music_field(tmp_path, name, hz):
    """A field in its own folder with its own ``theme.wav``: ``hz`` is what tells the tracks apart."""
    d = tmp_path / name
    d.mkdir(exist_ok=True)
    with wave.open(str(d / "theme.wav"), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(22050)
        w.writeframes(b"".join(struct.pack("<h", int(9000 * math.sin(2 * math.pi * hz * i / 22050)))
                               for i in range(11025)))
    return _field(d, name=name, extra='\n[music]\nfile = "theme.wav"\n')


def _songs(world):
    """{song id: audio bytes} of every song the live manifest adds."""
    rows = sound.parse_manifest(sound.manifest_override_path(world["live"]).read_text(encoding="utf-8"))
    assert {0, 9} <= {r["id"] for r in rows}, "the override REPLACES the stock table, so it must carry it"
    assert len({r["id"] for r in rows}) == len(rows) == len({r["resource_id"] for r in rows})
    return {r["id"]: (world["live"] / sound.override_rel_path(r["resource_id"])).read_bytes()
            for r in rows if r["id"] >= 1000}


def _played(world, fid):
    """The song id field ``fid``'s live script plays on entry."""
    from ff9mapkit import eventscan
    from ff9mapkit.config import ModLayout
    eb = ModLayout(world["live"]).eb_path("us", f"EVT_TEST{fid}.eb.bytes").read_bytes()
    return eventscan.scan_music(eb)


@needs_ffmpeg
def test_two_fields_tracks_share_a_folder_and_a_redeploy_keeps_its_song(tmp_path, world, stock_songs, capsys):
    """Each deploy builds in a fresh folder, where the first free song id was always 1000: the second field's
    track overwrote the first's, and both fields played it."""
    a, b = _music_field(tmp_path, "AAA", 220), _music_field(tmp_path, "BBB", 880)
    assert _deploy(world, a, 31800)["rc"] == 0
    first = _songs(world)
    assert _deploy(world, b, 30510)["rc"] == 0
    both = _songs(world)
    ida, idb = _played(world, 31800), _played(world, 30510)
    assert ida != idb and set(both) == {ida, idb}
    assert both[ida] == first[ida], "the second deploy replaced the first field's track"
    assert both[idb] != both[ida]

    capsys.readouterr()
    _music_field(tmp_path, "AAA", 440)                                  # a new take of the first field's track
    assert _deploy(world, a, 31800)["rc"] == 0
    again = _songs(world)
    assert set(again) == {ida, idb} and _played(world, 31800) == ida, "a moved id is silent until a relaunch"
    assert again[ida] != both[ida] and again[idb] == both[idb]
    assert f"= [music] song id {ida} " in capsys.readouterr().out


@needs_ffmpeg
def test_an_undone_field_keeps_its_song_id_for_its_next_deploy(tmp_path, world, stock_songs):
    a, b = _music_field(tmp_path, "AAA", 220), _music_field(tmp_path, "BBB", 880)
    rep = _deploy(world, a, 31800)
    ida = _played(world, 31800)
    r = _run_revert(rep["revert"])
    assert r.returncode == 0, r.stderr
    assert ida in _songs(world), "the undo leaves the song: its row is what reserves the id"
    assert _deploy(world, b, 30510)["rc"] == 0
    assert _played(world, 30510) != ida
    assert _deploy(world, a, 31800)["rc"] == 0
    assert _played(world, 31800) == ida


@needs_ffmpeg
def test_a_song_id_taken_while_the_field_was_building_stops_the_deploy(tmp_path, world, stock_songs, monkeypatch,
                                                                      capsys):
    real = deployfield.B.build_mod

    def build_then_lose_the_id(*a, **kw):
        info = real(*a, **kw)
        sound.mint_song(tmp_path / "AAA" / "theme.wav", world["live"], resource_id="Sounds01/BGM_/field30999",
                        set_priority=False, game=world["game"])
        return info

    a = _music_field(tmp_path, "AAA", 220)
    monkeypatch.setattr(deployfield.B, "build_mod", build_then_lose_the_id)
    assert _deploy(world, a, 31800)["rc"] == 2
    assert "took song id 1000" in capsys.readouterr().err
    assert set(_songs(world)) == {1000} and not list(world["live"].rglob("field31800.ogg"))
    monkeypatch.setattr(deployfield.B, "build_mod", real)
    assert _deploy(world, a, 31800)["rc"] == 0 and _played(world, 31800) == 1001


@needs_ffmpeg
def test_one_build_of_two_fields_gives_each_its_own_song(tmp_path, world, stock_songs):
    """The campaign path: both fields mint into ONE output folder, and a rebuild into it keeps both ids."""
    from ff9mapkit import build as B
    out = tmp_path / "dist"
    want = {1000: "Sounds01/BGM_/field4100", 1001: "Sounds01/BGM_/field4101"}
    for _ in range(2):
        projs = [B.FieldProject.load(_music_field(tmp_path, n, hz)) for n, hz in (("AAA", 220), ("BBB", 880))]
        for p, fid in zip(projs, (4100, 4101)):
            p.raw["field"]["id"] = fid
        B.build_mod(projs, out)
        rows = sound.parse_manifest(sound.manifest_override_path(out).read_text(encoding="utf-8"))
        assert {r["id"]: r["resource_id"] for r in rows if r["id"] >= 1000} == want
        assert [p.raw["music"]["song"] for p in projs] == [1000, 1001]
