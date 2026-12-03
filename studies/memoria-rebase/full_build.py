"""Build the WHOLE rebased solution (native projects included) without touching the game install.

    py full_build.py [--clone <dir>] [--game <dir>] [--snapshot-only]

``--clone`` is the Memoria clone to build (default: the spike clone, which must sit clean on its ``rebased``
branch). Any OTHER clone carries the stack the way the shared one does, as uncommitted changes on the base commit,
so it is accepted only when ``move_clone.py``'s check holds: HEAD is the base and the working tree hashes to
``rebased``'s tree.

On this base the deploy moved: Memoria.Launcher's AfterBuild and Memoria.Patcher's MemoriaPatcherDeployOutput copy
the entire Output tree over the install (StreamingAssets, FF9_Data, Managed, the launcher, the plugins) unless the
build property CI is "true". That property is the ONLY off switch, so this wrapper always passes it, and then proves
it held: the install's engine surface is recorded before and after, and any difference exits 4.

Second trap: Build Tools' MSBuild needs its own ".NET SDK" component (Microsoft.NetCore.Component.SDK) to find
an SDK that winget installed. Without it, restore loads an SDK-style project (Memoria.Patcher, the SFX plugin) with
its SDK imports MISSING, ProjectDir comes out empty, and the patcher's glob under $(ProjectDir) walks the whole drive
(measured: minutes, 1.7 GB, no output). The wrapper therefore refuses to start without the resolver, and makes a
whole-drive glob an error instead of a hang. Pointing MSBuildSDKsPath at the SDK by hand is NOT a way round: it
evaluates, then fails inside the SDK's own tasks.

The first step rewrites the tracked References/Memoria.MSBuild.dll (upstream's workflow does the same), so that one
file may be dirty; any other tracked change refuses the build.

The build follows upstream's own workflow (.github/workflows/build.yml): Memoria.MSBuild first, then Memoria.sln.

Third trap, and the reason for a third step: ``Output`` is ALSO the output folder of the self-contained patcher,
whose build copies the .NET runtime's own ``System.Core.dll`` and ``System.Runtime.Serialization.dll`` over the
engine's references of the same names. The second is on upstream's deploy list (it goes to the game's Managed
folder, beside Newtonsoft.Json), and the game's Mono cannot load a modern-.NET file. So the wrapper builds the
engine project once more, alone, which copies its references back, and exits 5 if any such file is still there.
"""
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

SPIKE = Path("C:/gd/FFIX/Memoria-spike")
GAME = Path("C:/Program Files (x86)/Steam/steamapps/common/FINAL FANTASY IX")
VSWHERE = Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Microsoft Visual Studio/Installer/vswhere.exe"
DOTNET = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "dotnet"
NATIVE_REFS = ("FF9SpecialEffectPlugin\\FF9SpecialEffectPlugin.csproj", "SaXAudio\\SaXAudio.vcxproj")
# Everything upstream's deploy set writes (Memoria.MSBuild/DeploymentFileSet.cs). HASHED: what is small and decisive.
# STAT only (size + mtime): the big content trees.
HASHED = ("x64/FF9_Data/Managed", "x86/FF9_Data/Managed", "x64/FF9_Data/Plugins", "x86/FF9_Data/Plugins", "Licenses")
STATTED = ("StreamingAssets", "FF9_Data", "Debugger")
ARTIFACTS = ("Assembly-CSharp.dll", "Memoria.Prime.dll", "UnityEngine.UI.dll", "Global/Sound/SaXAudio/x64/SaXAudio.dll",
             "Global/SpecialEffectPlugin/x64/FF9SpecialEffectPlugin.dll", "Debugger/x64/Memoria.Injection.dll",
             "Launcher/Memoria.Launcher.exe", "Launcher/Memoria.SteamFix.exe", "Launcher/net48/Memoria.SteamFix.exe",
             "Memoria.Patcher.exe")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def surface(game):
    """{relative path: fingerprint} for every file a deploy could write."""
    out = {}
    for d in (game, game / "x64", game / "x86"):                       # loose files beside the folders
        for p in sorted(d.iterdir()) if d.is_dir() else ():
            if p.is_file():
                out[p.relative_to(game).as_posix()] = sha(p)
    for rel in HASHED:
        for p in sorted((game / rel).rglob("*")) if (game / rel).is_dir() else ():
            if p.is_file():
                out[p.relative_to(game).as_posix()] = sha(p)
    for rel in STATTED:
        for p in sorted((game / rel).rglob("*")) if (game / rel).is_dir() else ():
            if p.is_file():
                st = p.stat()
                out[p.relative_to(game).as_posix()] = f"{st.st_size}:{st.st_mtime_ns}"
    return out


def drift(a, b):
    return sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))


def git(*args, clone=SPIKE):
    return subprocess.run(["git", "-C", str(clone), *args], capture_output=True, text=True, check=True).stdout.strip()


def refusal(clone):
    """Why this clone must not be built, or None. The spike: clean on ``rebased``. Any other: the base + the stack."""
    csproj = (clone / "Assembly-CSharp/Assembly-CSharp.csproj").read_text(encoding="utf-8-sig")
    missing = [r for r in NATIVE_REFS if r not in csproj]
    if missing:
        return f"the engine project lacks its native references {missing}"
    if clone.resolve() == SPIKE.resolve():
        branch = git("rev-parse", "--abbrev-ref", "HEAD")
        dirty = [l for l in git("status", "--porcelain", "--untracked-files=no").splitlines()
                 if l.split(None, 1)[1] != "References/Memoria.MSBuild.dll"]     # git() strips, so no fixed columns
        return None if branch == "rebased" and not dirty else f"want a clean 'rebased'; branch={branch!r} dirty={bool(dirty)}"
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import move_clone
    head, base = git("rev-parse", "HEAD", clone=clone), git("rev-parse", "rel-hotfix^{commit}")
    have, want = move_clone.work_tree(clone, build_file_from_head=True), git("rev-parse", "rebased^{tree}")
    if head != base or have != want:
        return (f"want HEAD {base[:12]} with the stack on it (tree {want[:12]}); HEAD is {head[:12]}, the working "
                f"tree hashes to {have[:12]}")
    return None


def stubs(clone):
    """Deploy-list sources bound for the game's Managed folder that are modern-.NET files, by the install-move
    tool's own list reader and test (tools/deploy_memoria_full.py). The patcher's other runtime files in Output
    (mscorlib.dll, System.dll, ...) are its own and go nowhere."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
    import deploy_memoria_full as D
    return [src for _kind, src, dst in D.deploy_set(str(clone))
            if "/FF9_Data/Managed/" in dst and (clone / "Output" / src).is_file()
            and D.foreign_runtime(clone / "Output" / src)]


def msbuild_exe():
    r = subprocess.run([str(VSWHERE), "-latest", "-products", "*", "-requires", "Microsoft.Component.MSBuild",
                        "-find", "MSBuild/**/Bin/MSBuild.exe"], capture_output=True, text=True, check=True)
    return r.stdout.splitlines()[0]


def main():
    argv = sys.argv[1:]
    game = Path(argv[argv.index("--game") + 1]) if "--game" in argv else GAME
    clone = Path(argv[argv.index("--clone") + 1]) if "--clone" in argv else SPIKE
    logs = Path(argv[argv.index("--logs") + 1]) if "--logs" in argv else clone / "build-logs"
    logs.mkdir(parents=True, exist_ok=True)
    assert game.is_dir(), game

    before = surface(game)
    (logs / "surface-before.json").write_text(json.dumps(before, indent=0), encoding="utf-8")
    print(f"install surface: {len(before)} files recorded")
    if "--snapshot-only" in argv:
        return 0

    why = refusal(clone)
    if why:
        print(f"REFUSED ({clone}): {why}")
        return 2
    resolver = Path(msbuild_exe()).parent / "SdkResolvers" / "Microsoft.DotNet.MSBuildSdkResolver"
    if not resolver.is_dir():
        print(f"REFUSED: MSBuild has no .NET SDK resolver ({resolver}); add Microsoft.NetCore.Component.SDK to the "
              "Visual Studio install")
        return 2
    print("building", clone, "at", git("log", "--oneline", "-1", clone=clone))
    started = time.time()

    env = dict(os.environ)
    env["CI"] = "true"                                                # belt: msbuild also reads it from the environment
    # a just-installed SDK is not on this PATH yet; the NativeAOT link step runs a bare "vswhere.exe"
    env["PATH"] = os.pathsep.join([str(DOTNET), str(VSWHERE.parent), env["PATH"]])
    env["DOTNET_CLI_TELEMETRY_OPTOUT"] = "1"
    env["DOTNET_NOLOGO"] = "1"
    env["MSBUILDFAILONDRIVEENUMERATINGWILDCARD"] = "1"                # a whole-drive glob is an error, not a silent hang
    common = ["-p:Configuration=Release", "-p:CI=true", "-p:IncludeSpecialEffectPlugin=false", "-nologo", "-v:minimal",
              "-nr:false", "-p:UseSharedCompilation=false"]           # leave no idle workers: they block the VS installer
    steps = (("msbuild-task", ["Memoria.MSBuild/Memoria.MSBuild.csproj", "-restore", "-t:Build"]),
             ("solution", ["Memoria.sln", "-restore", "-p:RestorePackagesConfig=true", "-t:Build", "-m:4"]),
             # the engine project alone, LAST: its copy-local puts back the references the patcher's build overwrote
             ("engine-refs", ["Assembly-CSharp/Assembly-CSharp.csproj", "-t:Build", f"-p:SolutionDir={clone.resolve()}\\"]))
    code = 0
    for name, extra in steps:
        cmd = [msbuild_exe(), *extra, *common, f"-flp:logfile={logs / (name + '.log')};verbosity=normal",
               f"-flp1:logfile={logs / (name + '.err')};errorsonly", f"-flp2:logfile={logs / (name + '.wrn')};warningsonly"]
        print(">", " ".join(cmd[1:]))
        code = subprocess.run(cmd, cwd=clone, env=env).returncode
        print(f"{name}: msbuild exit {code}")
        if code:
            break
        if name == "solution":
            print("Managed-bound files the patcher's build overwrote in Output:", stubs(clone) or "none")

    after = surface(game)
    (logs / "surface-after.json").write_text(json.dumps(after, indent=0), encoding="utf-8")
    changed = drift(before, after)
    if changed:
        print(f"TRIPWIRE: {len(changed)} install files differ after the build (another session may also be writing):")
        for k in changed[:40]:
            print("  ", k)
        return 4
    print(f"tripwire OK: all {len(after)} install files unchanged")

    for rel in ARTIFACTS:
        p = clone / "Output" / rel
        state = "   MISSING" if not p.is_file() else "%10d" % p.stat().st_size
        stale = "  (up to date, not rebuilt this run)" if p.is_file() and p.stat().st_mtime < started else ""
        print(f"  {state}  Output/{rel}{stale}")
    left = [] if code else stubs(clone)
    if left:
        print(f"STUBS: Output still holds modern-.NET files bound for the game's Managed folder: {left}. Do not deploy.")
        return 5
    if clone.resolve() == SPIKE.resolve():
        print("tracked files the build rewrote:", git("status", "--porcelain", "--untracked-files=no") or "none")
    else:
        print("after the build:", refusal(clone) or "the clone still holds exactly the base + the stack")
    return 1 if code else 0


if __name__ == "__main__":
    sys.exit(main())
