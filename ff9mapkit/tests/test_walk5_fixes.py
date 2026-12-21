"""Fixes from the fifth docs walk: what `setup` (the installer's engine step) reports and refuses, and what the
Blender add-on scaffolds into a new room's field.toml."""
import argparse
import re
import sys
import zipfile
from pathlib import Path

import pytest

from ff9mapkit import cli, config, memoria

_BLENDER = Path(__file__).resolve().parents[1] / "blender" / "ff9mapkit_blender"


# ---- `setup --install-engine`: say what actually happened, refuse an older Memoria ---------------------------
def _game(tmp_path, *, memoria_installed=True, new_base=True):
    game = tmp_path / "FF9"
    dll = b"MZ...ElementSet\x00..." if new_base else b"MZ...old engine..."
    for arch in ("x64", "x86"):
        mgd = game / arch / "FF9_Data" / "Managed"
        mgd.mkdir(parents=True)
        if memoria_installed:
            for name in memoria.ENGINE_DLLS:
                (mgd / name).write_bytes(dll)
    if memoria_installed:
        (game / "Memoria.ini").write_text('[Mod]\nFolderNames = ""\n', encoding="utf-8")
    return game


def _bundle(tmp_path):
    zp = tmp_path / "dwix-custom-memoria-test.zip"
    with zipfile.ZipFile(zp, "w") as z:
        for name in memoria.ENGINE_DLLS:
            z.writestr(f"bundle/{name}", b"NEW-ENGINE ElementSet\x00")
    return zp


def _run(tmp_path, monkeypatch, game, *, force=False, zp=None):
    result = tmp_path / "setup-result.txt"
    monkeypatch.setenv("FF9MAPKIT_SETUP_RESULT", str(result))
    monkeypatch.setattr(cli, "find_game_path", lambda g: game)
    monkeypatch.setattr(config, "save_game_path", lambda g: tmp_path / ".ff9mapkit.toml")
    monkeypatch.setattr(memoria, "engine_compat",
                        lambda g, z: {"installed": "1.1.9800.1", "bundle": "1.1.9840.1", "already_applied": False})
    args = argparse.Namespace(game=str(game), install_engine=str(zp) if zp else None, no_extract=True,
                              force=force, no_fixtures=True)
    rc = cli._cmd_setup(args)
    return rc, (result.read_text(encoding="utf-8").strip() if result.is_file() else None)


def test_setup_refuses_the_patches_over_an_older_memoria(tmp_path, monkeypatch, capsys):
    game = _game(tmp_path, new_base=False)
    rc, word = _run(tmp_path, monkeypatch, game, zp=_bundle(tmp_path))
    out = capsys.readouterr().out
    assert rc == 1 and word == "old-memoria"
    assert "older than v2026.11.09" in out and "Update Memoria first" in out
    assert not (game / "dwix-engine-backups").exists()          # nothing swapped


def test_setup_force_installs_over_an_older_memoria(tmp_path, monkeypatch):
    game = _game(tmp_path, new_base=False)
    rc, word = _run(tmp_path, monkeypatch, game, zp=_bundle(tmp_path), force=True)
    assert rc == 0 and word == "applied"


def test_setup_installs_on_the_base_memoria_and_says_so(tmp_path, monkeypatch):
    game = _game(tmp_path, new_base=True)
    rc, word = _run(tmp_path, monkeypatch, game, zp=_bundle(tmp_path))
    assert rc == 0 and word == "applied"
    assert (game / "dwix-engine-backups").is_dir()


def test_setup_result_names_each_outcome(tmp_path, monkeypatch):
    rc, word = _run(tmp_path, monkeypatch, _game(tmp_path, memoria_installed=False), zp=_bundle(tmp_path))
    assert (rc, word) == (0, "no-memoria")
    rc, word = _run(tmp_path / "b", monkeypatch, _game(tmp_path / "b"), zp=None)
    assert (rc, word) == (0, "not-requested")


def test_setup_without_a_game_writes_no_game(tmp_path, monkeypatch):
    def nope(g):
        raise cli.ConfigError("no FF9")
    monkeypatch.setenv("FF9MAPKIT_SETUP_RESULT", str(tmp_path / "r.txt"))
    monkeypatch.setattr(cli, "find_game_path", nope)
    args = argparse.Namespace(game=None, install_engine=None, no_extract=True, force=False, no_fixtures=True)
    assert cli._cmd_setup(args) == 2
    assert (tmp_path / "r.txt").read_text(encoding="utf-8").strip() == "no-game"


def test_setup_says_stock_memoria_cannot_play_forks(tmp_path, monkeypatch, capsys):
    game = _game(tmp_path)
    monkeypatch.setattr(memoria, "engine_report", lambda g: {"dwix_bundle_applied": False})
    _run(tmp_path, monkeypatch, game)
    out = capsys.readouterr().out
    assert "forked real fields will work" not in out
    assert "detected (stock)" in out and "Install engine patches" in out


def test_the_installer_reads_the_setup_result():
    root = Path(__file__).resolve().parents[2] / "installer"
    boot = (root / "bootstrap.ps1").read_text(encoding="utf-8")
    iss = (root / "ff9mapkit.iss").read_text(encoding="utf-8")
    assert "FF9MAPKIT_SETUP_RESULT" in boot and "setup-result.txt" in boot
    assert "setup-result.txt" in iss
    # the Finished page only claims the patches when setup said it applied them
    claim = iss.index("with the Memoria engine patches")
    assert "'applied'" in iss[max(0, claim - 600):claim]


# ---- the Blender add-on's scaffold: no real text block, flags in the custom band -----------------------------
def _bridge():
    sys.path.insert(0, str(_BLENDER.parent))
    try:
        from ff9mapkit_blender import bridge
    finally:
        sys.path.pop(0)
    return bridge


def test_blender_scaffold_leaves_text_block_to_the_field():
    bridge = _bridge()
    stub = bridge.field_logic_stub({"field_id": 4011, "field_name": "ROOM", "area": 11, "text_block": 0},
                                   npcs=[{"name": "A"}], gateways=[{"name": "door", "to": 100}])
    assert not re.search(r"^text_block\s*=", stub, re.M)
    chosen = bridge.field_logic_stub({"field_id": 4011, "field_name": "ROOM", "area": 11, "text_block": 4011})
    assert re.search(r"^text_block = 4011$", chosen, re.M)
    ops = (_BLENDER / "ops.py").read_text(encoding="utf-8")
    assert "1073" not in ops


def test_blender_scaffold_suggests_custom_band_flags():
    bridge = _bridge()
    stub = bridge.field_logic_stub({"field_id": 4011, "field_name": "ROOM", "area": 11},
                                   npcs=[{"name": "A"}], gateways=[{"name": "door", "to": 100}])
    nums = [int(n) for n in re.findall(r"(?:requires_flag = |set_flag = \[)(\d+)", stub)]
    assert nums and all(n >= 8712 for n in nums)


@pytest.mark.parametrize("label", ["ff9mapkit model-gltf"])
def test_blender_model_box_leads_with_the_workspace(label):
    ui = (_BLENDER / "ui.py").read_text(encoding="utf-8")
    assert label not in ui and "Assets > Models" in ui


# ---- the installed kit: a launcher that says why, the add-on zip on every release ---------------------------
def test_the_workspace_launcher_says_when_pyside6_is_missing(monkeypatch):
    import builtins
    from ff9mapkit.workspace import launch
    told = []
    monkeypatch.setattr(launch, "_tell", told.append)          # never a real message box in a test
    real_import = builtins.__import__

    def no_qt(name, *a, **k):
        if name == "PySide6" or name.startswith("PySide6."):
            raise ImportError("No module named 'PySide6'")
        return real_import(name, *a, **k)
    monkeypatch.setattr(builtins, "__import__", no_qt)
    assert launch.main() == 1
    assert told and 'pip install "ff9mapkit[gui]"' in told[0]


def test_the_gui_script_points_at_the_launcher():
    py = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    assert 'ff9mapkit-workspace = "ff9mapkit.workspace.launch:main"' in py


def test_the_release_attaches_the_blender_addon_but_never_to_pypi():
    wf = (Path(__file__).resolve().parents[2] / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert "build_addon.py" in wf and "name: blender-addon" in wf and "addon/*.zip" in wf
    pypi = wf[wf.index("\n  pypi:"):]
    assert "blender-addon" not in pypi                 # PyPI refuses a .zip in its upload set


def test_find_field_help_does_not_promise_friendly_names_installed():
    from ff9mapkit.cli import build_parser
    sub = next(a for a in build_parser()._actions if getattr(a, "choices", None) and "find-field" in a.choices)
    text = sub.choices["find-field"].format_help()
    assert "source checkout" in text


def test_archetypes_points_at_a_web_page_not_a_repo_path():
    src = (Path(__file__).resolve().parents[1] / "ff9mapkit" / "cli.py").read_text(encoding="utf-8")
    assert "):  ff9mapkit/docs/ARCHETYPES.md'" not in src
    assert "github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/docs/ARCHETYPES.md" in src


# ---- the Workspace's receipts say where things went ------------------------------------------------------------
def test_the_deploy_receipt_names_the_destination():
    from ff9mapkit.workspace import shell
    fake = type("W", (), {})()
    fake._deployed_dest = ("inplace", 100)
    line = shell.Workspace._deployed_line(fake, 100)
    assert "in place of field 100" in line and "Reload field" in line
    assert "first time, relaunch the game" in line, "a first in-place deploy registers a new script name"
    fake._deployed_dest = ("own", 4300)
    line = shell.Workspace._deployed_line(fake, 4300)
    assert "field 4300" in line and "relaunch" in line and "test slot" not in line


def test_the_open_form_errors_never_raise():
    from ff9mapkit.workspace import shell
    fake = type("W", (), {})()
    fake._save_ctx = {"form": type("F", (), {"validate": staticmethod(lambda: 2)})()}
    assert shell.Workspace._open_form_errors(fake) == 2
    fake._save_ctx = {"form": type("F", (), {"validate": staticmethod(lambda: 1 / 0)})()}
    assert shell.Workspace._open_form_errors(fake) == 0
    fake._save_ctx = None
    assert shell.Workspace._open_form_errors(fake) == 0


def test_home_step_four_names_the_own_id_destination():
    src = (Path(__file__).resolve().parents[1] / "ff9mapkit" / "workspace" / "shell.py").read_text(encoding="utf-8")
    assert "On Build & Deploy, pick Deploy at its own id" in src


# ---- the CLI's own help, for the experts who read nothing else -------------------------------------------------
def _subparsers():
    from ff9mapkit.cli import build_parser
    p = build_parser()
    return p, next(a for a in p._actions if isinstance(a, argparse._SubParsersAction))


def test_every_verb_help_says_what_the_verb_does():
    _p, subs = _subparsers()
    bare = [name for name, sp in subs.choices.items() if not sp.description]
    assert not bare, bare


def test_a_root_mod_folder_reaches_a_verb_that_requires_its_own():
    from ff9mapkit import cli as C
    p, _subs = _subparsers()
    argv = C._hand_root_mod_folder_to_verb(p, ["--mod-folder", "MINE", "world-landmark", "--list"])
    assert p.parse_args(argv).mod_folder == "MINE"
    typed = ["--mod-folder", "MINE", "world-landmark", "--list", "--mod-folder", "THEIRS"]
    assert C._hand_root_mod_folder_to_verb(p, typed) == typed           # the verb's own wins, untouched


def test_a_bare_deploy_name_is_the_folder_in_the_game(tmp_path, monkeypatch):
    from ff9mapkit import cli as C
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(C, "find_game_path", lambda g: tmp_path / "FF9")
    a = argparse.Namespace(deploy="FF9CustomMap", game=None)
    C._resolve_deploy_folder(a)
    assert Path(a.deploy) == tmp_path / "FF9" / "FF9CustomMap"
    (tmp_path / "Local").mkdir()                                          # a folder right here is kept
    b = argparse.Namespace(deploy="Local", game=None)
    C._resolve_deploy_folder(b)
    assert b.deploy == "Local"
    c = argparse.Namespace(deploy=str(tmp_path / "x" / "Mod"), game=None)  # a path is kept
    C._resolve_deploy_folder(c)
    assert c.deploy == str(tmp_path / "x" / "Mod")


def test_a_missing_input_file_is_one_line_not_a_traceback(tmp_path, capsys):
    from ff9mapkit import cli as C
    assert C.main(["disasm", str(tmp_path / "nope.eb")]) == 2
    err = capsys.readouterr().err
    assert "file not found" in err and "Traceback" not in err


def test_world_island_ground_help_names_only_the_grounds_it_mints():
    _p, subs = _subparsers()
    text = subs.choices["world-island"].format_help()
    assert "canyon are island-complete" not in text and "refused" in text


# ---- a newcomer's mistakes: refused before the game sees them ---------------------------------------------------
def _validate_body(tmp_path, body):
    from ff9mapkit.build import FieldProject, validate
    t = tmp_path / "x.field.toml"
    t.write_text('[field]\nid = 30500\nname = "X"\narea = 11\n' + body, encoding="utf-8")
    return validate(FieldProject.load(t))


@pytest.mark.parametrize("body", [
    '[[event]]\nname = "e"\nzone = [0, 0, 10, 10]\nset_flag = [70000, 1]\nmessage = "x"\n',
    '[[event]]\nname = "e"\nzone = [0, 0, 10, 10]\nset_flag = [16384, 1]\nmessage = "x"\n',
    '[[npc]]\nname = "n"\npos = [0, 0]\nrequires_flag = 20000\ndialogue = "x"\n',
])
def test_a_flag_past_the_save_is_refused(tmp_path, body):
    probs = _validate_body(tmp_path, body)
    assert any("past the end of the save" in p for p in probs), probs


def test_a_flag_inside_the_save_is_not_refused_for_its_size(tmp_path):
    probs = _validate_body(tmp_path, '[[event]]\nname = "e"\nzone = [0, 0, 10, 10]\nset_flag = [8712, 1]\n'
                                     'message = "x"\n')
    assert not any("past the end of the save" in p for p in probs), probs


def test_the_script_encoder_never_masks_a_variable_into_another():
    from ff9mapkit.content import region
    with pytest.raises(ValueError):
        region._push_var(next(iter(region.VAR_CLASSES)), 70000)


def test_a_door_to_no_field_is_refused(tmp_path):
    probs = _validate_body(tmp_path, '[[gateway]]\nto = 99999\nzone = [0, 0, 10, 10]\n')
    assert any("above 32767" in p for p in probs), probs


def test_a_song_by_name_says_to_use_its_number(tmp_path):
    probs = _validate_body(tmp_path, "[music]\nsong = \"Vivi's Theme\"\n")
    assert any("NUMBER" in p and "Sounds" in p for p in probs), probs


def test_build_refusals_are_one_error_line_with_the_reason():
    from ff9mapkit.cli import error_line
    line = error_line(Exception("invalid field project x.field.toml:\n  - [music] song is wrong"))
    assert line.splitlines()[0] == "error: invalid field project x.field.toml: [music] song is wrong"
    from ff9mapkit.editor import feedback
    assert feedback.humanize("x writes story flag 8400, inside FF9's reserved 'mognet' region (y) -- writing "
                             "here corrupts real save/engine state.")
