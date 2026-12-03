"""``tools/deploy_memoria_full.py`` -- moving a WHOLE install onto a built Memoria.

It is the one tool that overwrites an install wholesale, so every law it states is pinned here against a fake clone
and a fake install under tmp_path: the list comes from the clone's own DeploymentFileSet.cs, everything is backed up
before the first write, a blocked or junctioned destination refuses the whole run, a failure midway rolls back, the
live install needs saying so, and ``restore`` puts the install back byte for byte.
"""

import importlib.util
import os
import pathlib
import shutil
import stat
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("deploy_memoria_full", REPO / "tools" / "deploy_memoria_full.py")
dm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dm)

SET = r'''
namespace Memoria.MSBuild
{
    internal static class DeploymentFileSet
    {
        public static readonly DeploymentFileDefinition SpecialEffectPlugin = new DeploymentFileDefinition(DeploymentItemKind.File, @"Global\Sfx\x64\Sfx.dll", @"x64\FF9_Data\Plugins\Sfx.dll");

        public static readonly DeploymentFileDefinition[] Files =
        {
            new DeploymentFileDefinition(DeploymentItemKind.Folder, @"StreamingAssets", @"StreamingAssets"),
            new DeploymentFileDefinition(DeploymentItemKind.ManagedDll, @"Assembly-CSharp.dll", @"{PLATFORM}\FF9_Data\Managed\Assembly-CSharp.dll"),
            new DeploymentFileDefinition(DeploymentItemKind.File, @"Launcher\Memoria.Launcher.exe", @"FF9_Launcher.exe"),
            new DeploymentFileDefinition(DeploymentItemKind.InitialFile, @"Launcher\Memoria.ini", @"Memoria.ini"),
            new DeploymentFileDefinition(DeploymentItemKind.File, @"Global\Sound\SaXAudio.dll", @"x64\FF9_Data\Plugins\SaXAudio.dll"),
        };
    }
}
'''
OUT = {"StreamingAssets/Data/Items.csv": b"new items", "StreamingAssets/Shaders/a.shader": b"shader",
       "Assembly-CSharp.dll": b"NEW ENGINE", "Assembly-CSharp.dll.mdb": b"NEW MDB",
       "Launcher/Memoria.Launcher.exe": b"NEW LAUNCHER", "Launcher/Memoria.ini": b"default ini",
       "Global/Sound/SaXAudio.dll": b"NEW AUDIO"}
LIVE = {"x64/FF9.exe": b"exe", "x64/FF9_Data/Managed/Assembly-CSharp.dll": b"OLD ENGINE",
        "x86/FF9_Data/Managed/Assembly-CSharp.dll": b"OLD ENGINE", "x64/FF9_Data/Plugins/SaXAudio.dll": b"OLD AUDIO",
        "StreamingAssets/Data/Items.csv": b"old items", "StreamingAssets/Data/Gone.csv": b"only the old base had this",
        "StreamingAssets/Shaders/a.shader": b"shader", "FF9_Launcher.exe": b"OLD LAUNCHER", "Memoria.ini": b"THE USER'S ini",
        "FF9CustomMap/mod.txt": b"a mod, not ours to touch"}


def _tree(root, files):
    for rel, data in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)


def _snap(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


@pytest.fixture()
def world(tmp_path):
    clone, game = tmp_path / "Memoria", tmp_path / "game"
    (clone / "Memoria.MSBuild").mkdir(parents=True)
    (clone / "Memoria.MSBuild" / "DeploymentFileSet.cs").write_text(SET, encoding="utf-8")
    _tree(clone / "Output", OUT)
    _tree(game, LIVE)
    return clone, game, tmp_path / "bkp"


def _run(*args):
    return dm.main(["deploy_memoria_full.py", *map(str, args)])


def test_the_list_is_read_from_the_clone_and_only_its_files_array(world):
    clone, _, _ = world
    kinds = [k for k, _s, _d in dm.deploy_set(str(clone))]
    assert kinds == ["Folder", "ManagedDll", "File", "InitialFile", "File"]          # not the opt-in SFX plugin
    (clone / "Memoria.MSBuild" / "DeploymentFileSet.cs").write_text("class X { Files = {\n }; }", encoding="utf-8")
    with pytest.raises(SystemExit):                                                   # an empty list is not a deploy
        dm.deploy_set(str(clone))


def test_plan_is_read_only_and_says_what_would_change(world, capsys):
    clone, game, bkp = world
    before = _snap(game)
    assert _run("plan", "--game", game, "--clone", clone, "--backup-dir", bkp) == 0
    out = capsys.readouterr().out
    assert _snap(game) == before and not bkp.exists()
    # Items.csv, both arches' engine DLL, the launcher, the audio plugin changed; two .mdb are new; the shader is the
    # same; Memoria.ini is the user's (an InitialFile is not even planned where one exists)
    assert "2 new, 5 changed, 1 already identical" in out
    assert "stale  StreamingAssets/Data/Gone.csv" in out and "plan only: nothing was written." in out


def test_apply_backs_up_copies_verifies_and_restore_puts_it_all_back(world, capsys):
    clone, game, bkp = world
    before = _snap(game)
    assert _run("apply", "--game", game, "--clone", clone, "--backup-dir", bkp) == 0
    after = _snap(game)
    assert after["x86/FF9_Data/Managed/Assembly-CSharp.dll"] == b"NEW ENGINE"
    assert after["x64/FF9_Data/Managed/Assembly-CSharp.dll.mdb"] == b"NEW MDB"
    assert after["StreamingAssets/Data/Items.csv"] == b"new items" and after["FF9_Launcher.exe"] == b"NEW LAUNCHER"
    assert after["Memoria.ini"] == b"THE USER'S ini"                                  # an InitialFile never overwrites
    assert after["StreamingAssets/Data/Gone.csv"] == before["StreamingAssets/Data/Gone.csv"]   # stale: left, as upstream leaves it
    assert after["FF9CustomMap/mod.txt"] == before["FF9CustomMap/mod.txt"]
    (backup,) = bkp.iterdir()
    assert (backup / "files" / "FF9_Launcher.exe").read_bytes() == b"OLD LAUNCHER"
    assert "restore" in capsys.readouterr().out
    assert _run("restore", backup) == 0
    assert _snap(game) == before                                                      # byte for byte, created files gone


def test_a_blocked_destination_refuses_before_anything_is_written(world, capsys):
    clone, game, bkp = world
    locked = game / "x64" / "FF9_Data" / "Plugins" / "SaXAudio.dll"
    before = _snap(game)
    locked.chmod(stat.S_IREAD)
    try:
        rc = _run("apply", "--game", game, "--clone", clone, "--backup-dir", bkp)
    finally:
        locked.chmod(stat.S_IWRITE | stat.S_IREAD)
    assert rc == 2 and "cannot be written" in capsys.readouterr().out
    assert _snap(game) == before and not bkp.exists()


def test_a_listed_source_the_build_lacks_refuses_unless_it_is_named(world, capsys):
    clone, game, bkp = world
    (clone / "Output" / "Global" / "Sound" / "SaXAudio.dll").unlink()
    assert _run("apply", "--game", game, "--clone", clone, "--backup-dir", bkp) == 2
    assert "Output lacks Global/Sound/SaXAudio.dll" in capsys.readouterr().out and not bkp.exists()
    assert _run("apply", "--game", game, "--clone", clone, "--backup-dir", bkp, "--allow-missing", "SaXAudio.dll") == 0
    assert (game / "x64" / "FF9_Data" / "Plugins" / "SaXAudio.dll").read_bytes() == b"OLD AUDIO"


def test_a_modern_dotnet_assembly_bound_for_managed_refuses_the_run(world, capsys):
    """Output is also the self-contained patcher's output folder: its build copies the .NET runtime's System.*.dll
    over the engine's same-named references (seen 2026-12-02 on System.Runtime.Serialization.dll). Mono cannot load
    one, so it must never reach Managed. Elsewhere such a file is fine: the launcher's own folder is not Mono's."""
    clone, game, bkp = world
    before = _snap(game)
    stub = b"MZ a runtime stub .NETCoreApp,Version=v8.0"
    (clone / "Output" / "Launcher" / "Memoria.Launcher.exe").write_bytes(stub)        # not Managed: allowed
    assert _run("plan", "--game", game, "--clone", clone, "--backup-dir", bkp) == 0
    (clone / "Output" / "Assembly-CSharp.dll").write_bytes(stub)
    assert _run("plan", "--game", game, "--clone", clone, "--backup-dir", bkp) == 2
    assert _run("apply", "--game", game, "--clone", clone, "--backup-dir", bkp) == 2
    out = capsys.readouterr().out
    assert out.count("modern-.NET Assembly-CSharp.dll bound for Managed") == 2          # once per run, not per arch
    assert _snap(game) == before and not bkp.exists()


@pytest.mark.skipif(sys.platform != "win32", reason="junctions are a Windows thing")
def test_a_destination_under_a_junction_refuses_the_whole_run(world, capsys):
    """An instance root links folders to the REAL install: a copy into one would land there."""
    import _winapi
    clone, game, bkp = world
    real = game.parent / "the-real-install-streamingassets"
    shutil.move(str(game / "StreamingAssets"), str(real))
    _winapi.CreateJunction(str(real), str(game / "StreamingAssets"))
    before = _snap(real)
    try:
        rc = _run("apply", "--game", game, "--clone", clone, "--backup-dir", bkp)
        out = capsys.readouterr().out
    finally:
        os.rmdir(game / "StreamingAssets")
    assert rc == 2 and "is a junction" in out
    assert _snap(real) == before and not bkp.exists()


def test_the_live_install_needs_saying_so(world, capsys, monkeypatch):
    clone, game, bkp = world
    monkeypatch.setattr(dm, "LIVE_GAME", str(game))
    before = _snap(game)
    assert _run("apply", "--game", game, "--clone", clone, "--backup-dir", bkp) == 2
    assert "live Steam install" in capsys.readouterr().out and _snap(game) == before
    assert _run("plan", "--game", game, "--clone", clone, "--backup-dir", bkp) == 0   # looking is always allowed
    assert _run("apply", "--game", game, "--clone", clone, "--backup-dir", bkp, "--i-mean-the-live-install") == 0


def test_a_failure_midway_rolls_the_install_back(world, capsys, monkeypatch):
    clone, game, bkp = world
    before = _snap(game)
    real_copy, seen = shutil.copy2, []

    def flaky(src, dst, *a, **k):
        if str(dst).startswith(str(game)):                    # the DEPLOY copies (the backup's go elsewhere)
            seen.append(dst)
            if len(seen) == 4:
                raise PermissionError("the game started")
        return real_copy(src, dst, *a, **k)

    monkeypatch.setattr(dm.shutil, "copy2", flaky)
    with pytest.raises(SystemExit) as stop:
        _run("apply", "--game", game, "--clone", clone, "--backup-dir", bkp)
    monkeypatch.setattr(dm.shutil, "copy2", real_copy)
    assert stop.value.code == 3 and "rolling back" in capsys.readouterr().out
    assert _snap(game) == before
