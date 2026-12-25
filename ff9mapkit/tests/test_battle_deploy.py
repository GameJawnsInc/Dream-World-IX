"""ff9mapkit.battle.deploy -- the battle deploy promoted out of tools/deploy_battle.py into the package, so an
INSTALLED copy can deploy a battle map (``ff9mapkit battle-deploy``, and the Workspace's Deploy battle map).

PURE tier: a synthetic battle.toml + a fake game folder (``game=`` is trusted when it exists), so these run on
a fresh clone. Before the promotion the deploy ran at a script's module scope and could only be fenced by
reading its source (test_battlepatch / test_folder_lock / test_patchfile_locks still pin its SHAPE); now its
BEHAVIOUR is exercised end to end, revert included.
"""
from __future__ import annotations

import subprocess
import sys
import textwrap

import pytest

from ff9mapkit.battle import deploy as BD

_FOREIGN = "// field 4100 begin\nBattle: 12\n// field 4100 end\n"


def _project(tmp_path, body='[battlemap]\nbbg = "BBG_B013"\nrepoint_scene = 67\n'):
    src = tmp_path / "proj"
    src.mkdir()
    (src / "BBG_B013.fbx").write_text("; edited fbx\n", encoding="ascii")
    (src / "battle.toml").write_text(textwrap.dedent(body), encoding="utf-8")
    return src / "battle.toml"


def _game(tmp_path, mod="FF9CustomMap"):
    game = tmp_path / "game"
    live = game / mod
    live.mkdir(parents=True)
    (live / "BattlePatch.txt").write_text(_FOREIGN, encoding="utf-8")       # another deploy's block
    return game, live


def _deploy(tmp_path, toml, game, **kw):
    return BD.deploy_battle(toml, mod_folder="FF9CustomMap", game=game, backups_dir=tmp_path / "bk",
                            reverts_dir=tmp_path / "rv", **kw)


def _fbx(live):
    hits = list(live.rglob("BBG_B013.fbx"))
    assert len(hits) == 1, hits
    return hits[0]


def test_deploy_copies_splices_and_writes_a_revert_that_undoes_it(tmp_path):
    toml = _project(tmp_path)
    game, live = _game(tmp_path)
    r = _deploy(tmp_path, toml, game)
    assert _fbx(live).read_text(encoding="ascii") == "; edited fbx\n"
    bp = (live / "BattlePatch.txt").read_text(encoding="utf-8")
    assert "Battle: 67" in bp and "BattleBackground BBG_B013" in bp
    assert "Battle: 12" in bp, "the splice kept the other deploy's block"
    assert r["relaunch"] is True and r["revert"] == tmp_path / "rv" / "revert_battle_BBG_B013.py"
    assert r["revert"].is_file() and (tmp_path / "bk").is_dir(), "backups + revert land where they were told"

    run = subprocess.run([sys.executable, str(r["revert"])], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    assert not list(live.rglob("BBG_B013.fbx")), "a file the deploy CREATED is removed by the revert"
    assert (live / "BattlePatch.txt").read_text(encoding="utf-8") == _FOREIGN, \
        "the revert takes out exactly this battle's block"


def test_a_redeploy_replaces_its_block_and_backs_up_what_it_overwrote(tmp_path):
    toml = _project(tmp_path)
    game, live = _game(tmp_path)
    _deploy(tmp_path, toml, game)
    _fbx(live).write_text("; hand-edited in place\n", encoding="ascii")
    r = _deploy(tmp_path, toml, game)
    bp = (live / "BattlePatch.txt").read_text(encoding="utf-8")
    assert bp.count("Battle: 67") == 1 and bp.count("BattleBackground BBG_B013") == 1, bp
    assert r["overwritten"] and not r["created"]
    subprocess.run([sys.executable, str(r["revert"])], check=True, capture_output=True)
    assert _fbx(live).read_text(encoding="ascii") == "; hand-edited in place\n", \
        "the overwritten file comes back from the backup"


def test_a_trigger_field_that_is_not_deployed_is_said_not_crashed(tmp_path, capsys):
    """--trigger-field on a mint whose field is not registered warns and deploys the rest (the script's
    behaviour); on a plain override (not a mint) it is ignored."""
    toml = _project(tmp_path)
    game, _live = _game(tmp_path)
    _deploy(tmp_path, toml, game, trigger_field=4100)
    assert "not found in DictionaryPatch" not in capsys.readouterr().out, "not a mint: nothing to repoint"


def test_a_held_folder_lock_stops_before_touching_the_folder(tmp_path, monkeypatch):
    from ff9mapkit import fsutil
    toml = _project(tmp_path)
    game, live = _game(tmp_path)

    def _held(_root, *a, **k):
        raise fsutil.FileLockTimeout("someone else holds it")
    monkeypatch.setattr(fsutil, "locked_mod_folder", _held)
    with pytest.raises(BD.BattleDeployError, match="holds the folder lock"):
        _deploy(tmp_path, toml, game)
    assert not list(live.rglob("*.fbx")) and (live / "BattlePatch.txt").read_text(encoding="utf-8") == _FOREIGN
    assert not (tmp_path / "rv" / "revert_battle_BBG_B013.py").exists()


def test_the_cli_verb_deploys_into_the_per_user_cache(tmp_path, monkeypatch):
    """``ff9mapkit battle-deploy`` -- the installed copy's route (the Workspace runs it when there is no repo
    tools/): backups + the revert go to provision's per-user deploy dirs, never a repo path."""
    from ff9mapkit import cli, provision
    monkeypatch.setattr(provision, "deploy_backups_dir", lambda: tmp_path / "cache" / "backups")
    monkeypatch.setattr(provision, "deploy_reverts_dir", lambda: tmp_path / "cache" / "reverts")
    monkeypatch.delenv("FF9_MOD_FOLDER", raising=False)
    toml = _project(tmp_path)
    game, live = _game(tmp_path, mod="MyMod")
    assert cli.main(["battle-deploy", str(toml), "--mod-folder", "MyMod", "--game", str(game)]) == 0
    assert _fbx(live).is_file()
    assert (tmp_path / "cache" / "reverts" / "revert_battle_BBG_B013.py").is_file()


def test_the_workspace_argv_builders_name_the_package_verb(tmp_path, monkeypatch):
    from ff9mapkit import provision
    from ff9mapkit.editor import jobs
    argv = jobs.deploy_battle_pkg_argv("b.toml", "FF9CustomMap", trigger="4100")
    assert argv[1:] == ["-m", "ff9mapkit", "battle-deploy", "b.toml", "--mod-folder", "FF9CustomMap",
                        "--trigger-field", "4100"]
    monkeypatch.setattr(provision, "deploy_reverts_dir", lambda: tmp_path)
    assert jobs.revert_battle_pkg_argv() is None, "no revert written yet -> nothing to undo"
    (tmp_path / "revert_battle_BBG_B013.py").write_text("print('x')\n", encoding="utf-8")
    assert jobs.revert_battle_pkg_argv() == [sys.executable, str(tmp_path / "revert_battle_BBG_B013.py")]


# ---- the Workspace's Build tab on an INSTALLED copy (no repo tools/) -------------------------------------
@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_the_build_tab_deploys_and_reverts_a_battle_without_repo_tools(app, tmp_path, monkeypatch, qt_drain):
    """Tutorial 09's gap: an installed user could not deploy a forked battle background at all -- the
    Build tab's Deploy battle map was "(dev repo only)" and refused with a needs-a-checkout dialog. It now
    runs the package verb, and Revert battle finds its undo in the per-user cache."""
    from ff9mapkit import config, provision
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace import builddoc
    monkeypatch.delenv("FF9_MOD_FOLDER", raising=False)
    toml = _project(tmp_path)
    game, _live = _game(tmp_path)
    monkeypatch.setattr(builddoc.jobs, "detect_game_mod", lambda repo_root=None: game / "FF9CustomMap")
    monkeypatch.setattr(config, "find_game_path", lambda *a, **k: game)
    monkeypatch.setattr(provision, "deploy_reverts_dir", lambda: tmp_path / "cache")
    installed = tmp_path / "installed"                     # a "repo root" with no tools/: the installed copy
    installed.mkdir()
    monkeypatch.delenv("FF9_REPO", raising=False)          # resolve_dev_repo's opt-in and cwd walk would find
    monkeypatch.chdir(installed)                           # this checkout and light dev mode back up
    runs = []
    doc = builddoc.BuildDoc(pick_palette("dark"), installed, run=lambda argv, **kw: runs.append(argv) or True,
                            problems=lambda *a, **k: None)
    assert not doc.has_tools
    assert "dev repo only" not in doc.battle_dest.text() and doc.battle_dest.text().startswith("Mod folder:")
    doc._confirm = lambda *a, **k: True
    doc._warn = lambda *a, **k: pytest.fail(f"no refusal was owed: {a}")
    doc.path.setText(str(toml))
    assert doc.kind == "battle"
    doc.on_go()
    assert runs and runs[-1][1:] == ["-m", "ff9mapkit", "battle-deploy", str(toml), "--mod-folder", "FF9CustomMap"]

    argv, what, needs_tools = doc._revert_plan()
    assert (what, needs_tools, argv) == ("battle", False, None), "no deploy yet -> nothing to undo"
    rv = tmp_path / "cache" / "revert_battle_BBG_B013.py"
    rv.parent.mkdir()
    rv.write_text("print('x')\n", encoding="utf-8")
    argv, what, needs_tools = doc._revert_plan()
    assert needs_tools is False and argv[-1] == str(rv)
    assert doc.revert_available()
    doc.close()
    qt_drain()


def test_the_revert_takes_a_minted_scene_line_back_out_of_the_dictionary_patch(tmp_path):
    """A scene fork registers `BattleScene <id> ...` in DictionaryPatch. The revert used to delete the files and
    un-splice BattlePatch but leave that line registered, printing only "restore the backup by hand" -- while the
    tutorial said Revert battle puts the folder back as it was. It now takes out exactly the lines it added."""
    toml = _project(tmp_path, '[battlemap]\nbbg = "BBG_B013"\nscene_id = 5000\nscene_name = "EF_TEST"\n')
    from ff9mapkit.battle.build import LANGS
    sc = toml.parent / "scene"
    for rel in ["dbfile0000.raw16.bytes", "btlseq.raw17.bytes", *(f"eb/{lg}.eb.bytes" for lg in LANGS),
                *(f"mes/{lg}.mes" for lg in LANGS)]:
        (sc / rel).parent.mkdir(parents=True, exist_ok=True)
        (sc / rel).write_bytes(b"\0" * 8)
    game, live = _game(tmp_path)
    other = "FieldScene 4100 41 OTHER_ROOM 11"
    (live / "DictionaryPatch.txt").write_text(other + "\n", encoding="utf-8")
    r = _deploy(tmp_path, toml, game)
    dp = (live / "DictionaryPatch.txt").read_text(encoding="utf-8")
    assert "BattleScene 5000" in dp and other in dp
    (live / "DictionaryPatch.txt").write_text(dp + "FieldScene 4200 42 LATER_ROOM 11\n", encoding="utf-8")
    run = subprocess.run([sys.executable, str(r["revert"])], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    after = (live / "DictionaryPatch.txt").read_text(encoding="utf-8")
    assert "BattleScene 5000" not in after, after
    assert other in after and "LATER_ROOM" in after, "a line another deploy wrote stays"


def _mint_project(tmp_path):
    toml = _project(tmp_path, '[battlemap]\nbbg = "BBG_B013"\nscene_id = 5000\nscene_name = "EF_TEST"\n')
    from ff9mapkit.config import LANGS
    sc = toml.parent / "scene"
    for rel in ["dbfile0000.raw16.bytes", "btlseq.raw17.bytes", *(f"eb/{lg}.eb.bytes" for lg in LANGS),
                *(f"mes/{lg}.mes" for lg in LANGS)]:
        (sc / rel).parent.mkdir(parents=True, exist_ok=True)
        (sc / rel).write_bytes(b"\0" * 8)
    return toml


def _trigger_room(live, eb_for):
    from ff9mapkit.config import LANGS, ModLayout
    (live / "DictionaryPatch.txt").write_text("FieldScene 4100 41 11 ROOM 4100\n", encoding="utf-8")
    for lang in LANGS:
        p = ModLayout(live).eb_path(lang, "EVT_ROOM.eb.bytes")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(eb_for(lang))


def _tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def test_a_trigger_field_it_cannot_repoint_stops_the_deploy_before_any_live_write(tmp_path):
    """--trigger-field on a field with no uniform SetRandomBattles raised AFTER the assets and the BattleScene
    line were live and BEFORE the revert script was written: a half deploy with no undo. One bad language is
    enough, so the last one is the bad one here."""
    from ff9mapkit.config import LANGS
    from ff9mapkit.eb import opcodes
    good = b"HEAD" + opcodes.set_random_battles(1, 67, 67, 67, 67) + b"TAIL"
    toml = _mint_project(tmp_path)
    game, live = _game(tmp_path)
    _trigger_room(live, lambda lang: b"no encounter here" if lang == LANGS[-1] else good)
    before = _tree(live)
    with pytest.raises(BD.BattleDeployError, match=r"(?s)field 4100 .*Nothing was touched"):
        _deploy(tmp_path, toml, game, trigger_field=4100)
    assert _tree(live) == before
    assert not list((tmp_path / "rv").glob("*.py"))


def test_a_trigger_field_is_repointed_and_the_revert_puts_it_back(tmp_path):
    from ff9mapkit.config import LANGS, ModLayout
    from ff9mapkit.eb import opcodes
    room = b"HEAD" + opcodes.set_random_battles(1, 67, 67, 67, 67) + b"TAIL"
    toml = _mint_project(tmp_path)
    game, live = _game(tmp_path)
    _trigger_room(live, lambda lang: room)
    r = _deploy(tmp_path, toml, game, trigger_field=4100)
    ebs = [ModLayout(live).eb_path(lg, "EVT_ROOM.eb.bytes") for lg in LANGS]
    want = b"HEAD" + opcodes.set_random_battles(1, 5000, 5000, 5000, 5000) + b"TAIL"
    assert [p.read_bytes() for p in ebs] == [want] * len(LANGS)
    subprocess.run([sys.executable, str(r["revert"])], check=True, capture_output=True)
    assert [p.read_bytes() for p in ebs] == [room] * len(LANGS)


def test_battle_import_never_offers_the_scene_id_as_the_trigger_field(tmp_path, monkeypatch, capsys):
    """--trigger-field takes a FIELD id; the printed next step and the toml header filled in 5000, the scene's."""
    from ff9mapkit import cli
    from ff9mapkit.battle import extract
    head = extract._mint_toml("BBG_B013", "FORK", 5000, 8, 3, {"donor": "EF_R007", "donor_id": 67}, new_bbg=False)
    monkeypatch.setattr(extract, "write_battle_project", lambda *a, **k: (
        {"bbg": "BBG_B013", "groups": 1, "geometries": 1, "textures": [],
         "scene": {"donor": "EF_R007", "donor_id": 67, "raw16": 1, "raw17": 1, "langs": 7}},
        tmp_path / "battle.toml"))
    assert cli.main(["battle-import", "BBG_B013", "--fork-scene", "EF_R007", "--out", str(tmp_path)]) == 0
    for text in (head, capsys.readouterr().out):
        assert "--trigger-field <field id>" in text and "--trigger-field 5000" not in text


def test_a_plain_battle_import_points_at_fork_scene_for_a_new_scene():
    """Its comment still said the kit does not author scene assets; battle-import --fork-scene has for months."""
    import tomllib
    from ff9mapkit.battle import extract
    text = extract._battle_toml("BBG_B200", "FORK", 5000, 8, 3, src_bbg="BBG_B013")
    assert "does NOT yet author" not in text and "battle-import BBG_B013 --fork-scene" in text
    assert tomllib.loads(text) == {"battlemap": {"bbg": "BBG_B200", "fbx": "BBG_B200.fbx", "source_map": "BBG_B013"}}
