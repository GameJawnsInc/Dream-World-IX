"""``tools/build_memoria.py`` -- the enforcement call site for the engine build's laws.

Written for Memoria v2026.11.09: the engine project's build copies NOTHING into the game any more (upstream removed
the per-project AfterBuild Deploy), and what upstream kept is a solution-level deploy of the whole Output tree that
only ``CI=true`` switches off. So these tests pin that the wrapper (a) refuses to build without the full pre-build
backup, (b) assembles the exact mandated msbuild invocation as a LIST, always with ``-p:CI=true`` (no shell => no
MSYS class), (c) refuses to build AT ALL when any project in the reference closure carries a Deploy that CI does not
switch off, in either mode, (d) does the deploy ITSELF, all or nothing, and never across engine generations, (e)
under --no-deploy sha-compares every live DLL + .mdb around the build and exits 4 on any drift, and (f) verifies the
deploy landed on BOTH arches.

Every fixture install is built under tmp_path; the fake runner never touches msbuild or the game.
"""

import importlib.util
import os
import pathlib
import stat
import types

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("build_memoria", REPO / "tools" / "build_memoria.py")
bm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bm)


# ---------------------------------------------------------------- fixtures

_GATE = "Condition=\"'$(CI)' != 'true'\""
_SIBLINGS = ["Memoria.Prime", "Memoria.XInputDotNetPure", "UnityEngine.UI"]


def _csproj(path, *, gated, refs=(), deploy=True):
    """A csproj shaped like the clone's: BOM, the msbuild/2003 namespace, backslash ProjectReferences,
    and an AfterBuild Deploy (XInput's is commented out upstream -- `deploy=False`)."""
    target = (f'<Target Name="AfterBuild" {_GATE if gated else ""}><Deploy TargetName="$(TargetName)" /></Target>'
              if deploy else '<!-- <Target Name="AfterBuild"><Deploy /></Target> -->')
    items = "".join(f'<ProjectReference Include="{r}"><Name>n</Name></ProjectReference>' for r in refs)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\xef\xbb\xbf" + (
        '<?xml version="1.0" encoding="utf-8"?>\r\n<Project ToolsVersion="15.0" '
        'xmlns="http://schemas.microsoft.com/developer/msbuild/2003">'
        f"<ItemGroup>{items}</ItemGroup>{target}</Project>").encode())


def _clone(tmp_path, *, dwix=True, siblings=True, deploy=True):
    """A fake Memoria clone: Assembly-CSharp.csproj referencing the sibling projects the real build compiles first,
    + Output DLLs. ``deploy=False`` is the v2026.11.09 shape (no Deploy task anywhere in the closure); with a Deploy,
    ``dwix`` / ``siblings`` say whether the root's / the siblings' is gated on CI."""
    clone = tmp_path / "Memoria"
    _csproj(clone / "Assembly-CSharp" / "Assembly-CSharp.csproj", gated=dwix, deploy=deploy,
            refs=[f"..\\{s}\\{s}.csproj" for s in _SIBLINGS])
    for s in _SIBLINGS:
        _csproj(clone / s / f"{s}.csproj", gated=siblings, deploy=(deploy and s != "Memoria.XInputDotNetPure"))
    out = clone / "Output"
    out.mkdir()
    for dll in bm.DLLS:
        (out / dll).write_bytes(b"BUILT-" + dll.encode())
    return clone


def _install(tmp_path, *, live=True):
    """A fake game install (Managed dirs per arch, optionally holding live DLLs) + empty backups/."""
    managed = {}
    for arch in bm.ARCHES:
        d = tmp_path / "game" / arch / "FF9_Data" / "Managed"
        d.mkdir(parents=True)
        if live:
            for dll in bm.DLLS:
                (d / dll).write_bytes(b"LIVE-" + dll.encode())
        managed[arch] = str(d)
    bkp = tmp_path / "backups"
    bkp.mkdir()
    return str(bkp), managed


class _Runner:
    """Records every subprocess call; returns rc 0 with empty output (git calls included).
    `on_msbuild` runs INSIDE the msbuild call -- a sibling Deploy writing the live install."""

    def __init__(self, rc=0, on_msbuild=None):
        self.calls, self.rc, self.on_msbuild = [], rc, on_msbuild

    def __call__(self, args, **kw):
        self.calls.append(list(args))
        is_msbuild = os.path.basename(str(args[0])).lower().startswith("msbuild")
        if is_msbuild and self.on_msbuild:
            self.on_msbuild()
        return types.SimpleNamespace(returncode=self.rc if is_msbuild else 0, stdout="", stderr="")

    def msbuild_calls(self):
        return [c for c in self.calls if os.path.basename(c[0]).lower().startswith("msbuild")]


def _wire(monkeypatch, tmp_path, runner, *, live=True):
    """Point the module's seams at the fake install; returns (clone, bkp, managed)."""
    clone = _clone(tmp_path)
    bkp, managed = _install(tmp_path, live=live)
    if live:                                                   # the .mdb pdb2mdb writes beside each
        for mgd in managed.values():
            for dll in bm.DLLS:
                (pathlib.Path(mgd) / (dll + ".mdb")).write_bytes(b"MDB-" + dll.encode())
    msbuild = tmp_path / "MSBuild.exe"
    msbuild.write_bytes(b"")
    monkeypatch.setattr(bm, "BKP", bkp)
    monkeypatch.setattr(bm, "MANAGED", managed)
    monkeypatch.setattr(bm, "DEFAULT_MSBUILD", str(msbuild))
    monkeypatch.setattr(bm, "RUN", runner)
    return clone, bkp, managed


# ---------------------------------------------------------------- the invocation itself

def test_msbuild_args_are_the_mandated_recipe_as_a_list():
    args = bm.msbuild_args(r"C:\mb\MSBuild.exe", r"C:\c\A.csproj", r"C:\gd\FFIX\Memoria")
    assert args == [r"C:\mb\MSBuild.exe", r"C:\c\A.csproj", "-restore", "-t:Build",
                    "-p:Configuration=Release", "-p:SolutionDir=C:\\gd\\FFIX\\Memoria\\", "-p:CI=true", "-m",
                    "-nr:false", "-p:UseSharedCompilation=false"]
    # dash-style throughout -- a list-args subprocess also sidesteps MSYS /t: mangling entirely
    assert not any(a.startswith("/") for a in args[2:])
    # the trailing backslash is load-bearing and normalized whatever the caller passed
    assert bm.msbuild_args("m", "c", "C:\\clone\\")[5] == "-p:SolutionDir=C:\\clone\\"
    # the deploy off-switch is not optional: there is no way to ask for an invocation without it
    assert "-p:CI=true" in bm.msbuild_args("m", "c", "C:\\clone")
    env = bm.build_env({"PATH": "X"})
    assert env["CI"] == "true" and env["MSBUILDFAILONDRIVEENUMERATINGWILDCARD"] == "1"
    assert env["PATH"].endswith("X") and bm.DOTNET_DIR in env["PATH"] and bm.VS_INSTALLER_DIR in env["PATH"]


def test_the_engine_stamp_rides_the_invocation_last():
    # [s173] the stamp becomes -p:DwixEngineStamp=..., one list element (spaces and parentheses need no quoting)
    args = bm.msbuild_args("m", "c", "C:\\clone", "DWIX dev (s173) on Memoria 2026.11.09")
    assert args[-1] == "-p:DwixEngineStamp=DWIX dev (s173) on Memoria 2026.11.09"
    assert args[:-1] == bm.msbuild_args("m", "c", "C:\\clone")
    for bad in ("DWIX a;b", "DWIX a,b", "DWIX $(x)", "DWIX @(x)", "DWIX %(x)"):   # msbuild would split or expand
        with pytest.raises(ValueError):
            bm.msbuild_args("m", "c", "C:\\clone", bad)


def test_top_patch_is_the_newest_live_patch(tmp_path):
    for n in ("s9-a.patch", "s172-b.patch", "s23-c.PR.md", "s99-d.patch", "README.md", "BASE_COMMIT"):
        (tmp_path / n).write_text("")
    assert bm.top_patch(str(tmp_path), dead=set()) == "s172"
    assert bm.top_patch(str(tmp_path), dead={"s172-b.patch"}) == "s99"      # a DEAD patch never names the stack
    assert bm.top_patch(str(tmp_path / "missing"), dead=set()) is None
    assert bm.top_patch(dead=set()).startswith("s")                         # the real folder reads too


def test_engine_stamp_names_the_base_only_while_the_pins_agree(tmp_path):
    (tmp_path / "s173-x.patch").write_text("")
    pinned = tmp_path / "BASE_COMMIT"
    pinned.write_text("# comment\n" + bm.kit_memoria.BASE_COMMIT + "aaeee8c856cc10921234d017f1187b45b\n")
    assert bm.engine_stamp("dev", str(tmp_path), str(pinned)) == "DWIX dev (s173) on Memoria 2026.11.09"
    assert bm.engine_stamp("1.0.0b23", str(tmp_path), str(pinned)) == "DWIX 1.0.0b23 (s173) on Memoria 2026.11.09"
    pinned.write_text("6b8bb2d5\n")                           # memoria-patches moved, the kit did not
    assert bm.engine_stamp("dev", str(tmp_path), str(pinned)) == "DWIX dev (s173)"
    with pytest.raises(ValueError):
        bm.engine_stamp("1.0;b23", str(tmp_path), str(pinned))
    # and the real pins agree today, so a real build names its base
    assert bm.engine_stamp("dev").endswith(" on Memoria 2026.11.09")


def test_no_deploy_supported_reads_the_csproj_condition(tmp_path):
    assert bm.no_deploy_supported(str(_clone(tmp_path / "a") / "Assembly-CSharp" / "Assembly-CSharp.csproj"))
    assert not bm.no_deploy_supported(
        str(_clone(tmp_path / "b", dwix=False) / "Assembly-CSharp" / "Assembly-CSharp.csproj"))
    assert not bm.no_deploy_supported(str(tmp_path / "missing.csproj"))


# ---------------------------------------------------------------- the backup law

def test_build_refuses_without_a_full_backup(tmp_path, capsys, monkeypatch):
    """No live DLLs to snapshot => backup incomplete => the build must NOT run (the snapshot is
    the only revert point once the AfterBuild deploy fires)."""
    runner = _Runner()
    clone, bkp, _ = _wire(monkeypatch, tmp_path, runner, live=False)
    rc = bm.main(["build_memoria.py", "--clone", str(clone)])
    assert rc == 2
    assert "backup INCOMPLETE" in capsys.readouterr().out
    assert runner.msbuild_calls() == []                        # msbuild never invoked


def test_skip_backup_only_honors_a_fresh_full_set(tmp_path, capsys, monkeypatch):
    runner = _Runner()
    clone, bkp, managed = _wire(monkeypatch, tmp_path, runner)
    rc = bm.main(["build_memoria.py", "--clone", str(clone), "--skip-backup"])
    assert rc == 2 and runner.msbuild_calls() == []            # empty backups/ -> refused
    assert "--skip-backup REFUSED" in capsys.readouterr().out
    for dll in bm.DLLS:                                        # fabricate a fresh full set
        stem, ext = os.path.splitext(dll)
        for arch in bm.ARCHES:
            (pathlib.Path(bkp) / f"{stem}.{arch}{ext}.20260824-000000").write_bytes(b"x")
    # make the live copies match Output so the verification passes
    for arch, mgd in managed.items():
        for dll in bm.DLLS:
            (pathlib.Path(mgd) / dll).write_bytes(b"BUILT-" + dll.encode())
    rc = bm.main(["build_memoria.py", "--clone", str(clone), "--skip-backup"])
    assert rc == 0 and len(runner.msbuild_calls()) == 1


def test_full_backup_set_age_requires_every_target(tmp_path):
    bkp, _ = _install(tmp_path, live=False)
    assert bm.full_backup_set_age_s(bkp) is None               # empty
    now = 1_700_000_000
    for i, dll in enumerate(bm.DLLS):
        stem, ext = os.path.splitext(dll)
        for arch in bm.ARCHES:
            p = pathlib.Path(bkp) / f"{stem}.{arch}{ext}.20260824-000000"
            p.write_bytes(b"x")
            os.utime(p, (now - 100 - i, now - 100 - i))
    age = bm.full_backup_set_age_s(bkp, now=now)
    assert age == 100 + len(bm.DLLS) - 1                       # the OLDEST member defines the set's age
    (pathlib.Path(bkp) / "Memoria.Prime.x86.dll.20260824-000000").unlink()
    assert bm.full_backup_set_age_s(bkp, now=now) is None      # one gap -> no full set


# ---------------------------------------------------------------- --no-deploy honesty

def test_an_argv_without_the_program_name_is_refused(tmp_path, capsys, monkeypatch):
    """The 2026-10-29 incident: a tee wrapper called main(["--no-deploy", "--clone", ...]). main()
    slices argv[1:] like sys.argv, so --no-deploy was eaten as the program name and the
    'compile-check' took a backup and DEPLOYED an unreviewed build over the live install."""
    runner = _Runner()
    clone, bkp, _ = _wire(monkeypatch, tmp_path, runner)
    for argv in (["--no-deploy", "--clone", str(clone)], []):
        rc = bm.main(argv)
        assert rc == 2
        assert "REFUSED" in capsys.readouterr().out
    assert runner.msbuild_calls() == []                        # nothing built, so nothing deployed
    assert list(pathlib.Path(bkp).iterdir()) == []             # and no deploy-path backup taken


def test_a_build_that_would_deploy_by_itself_is_refused_in_both_modes(tmp_path, capsys, monkeypatch):
    """On this base a Deploy the CI switch does not reach copies the WHOLE Output tree over the install, so the
    refusal no longer belongs to --no-deploy alone: nothing is built, and no backup is spent on it."""
    runner = _Runner()
    _, bkp, _ = _wire(monkeypatch, tmp_path, runner)
    plain = _clone(tmp_path / "plain", dwix=False)             # csproj WITHOUT the condition
    for extra in (["--no-deploy"], []):
        rc = bm.main(["build_memoria.py", "--clone", str(plain), *extra])
        assert rc == 2
        assert "REFUSED: the build reaches a Deploy task" in capsys.readouterr().out
    assert runner.msbuild_calls() == []
    assert list(pathlib.Path(bkp).iterdir()) == []


def test_no_deploy_refused_when_a_sibling_deploy_is_ungated(tmp_path, capsys, monkeypatch):
    """The pre-s91 clone: s45 gated Assembly-CSharp's AfterBuild, but msbuild builds the
    ProjectReferences first and Memoria.Prime + UnityEngine.UI each deploy from their OWN
    unconditional AfterBuild -- every 'compile-check' rewrote their live .dll + .mdb, unbacked.
    Reading only the root csproj passed that clone; the wrapper must read the closure."""
    runner = _Runner()
    _wire(monkeypatch, tmp_path, runner)
    pre_s91 = _clone(tmp_path / "pre-s91", dwix=True, siblings=False)
    rc = bm.main(["build_memoria.py", "--clone", str(pre_s91), "--no-deploy"])
    out = capsys.readouterr().out
    assert rc == 2 and runner.msbuild_calls() == []
    assert "REFUSED: the build reaches a Deploy task" in out
    assert "ungated  Memoria.Prime/Memoria.Prime.csproj: AfterBuild" in out
    assert "ungated  UnityEngine.UI/UnityEngine.UI.csproj: AfterBuild" in out
    assert "Assembly-CSharp.csproj" not in out.split("REFUSED", 1)[1].split("Nothing built", 1)[0]  # the root's is gated


def test_gate_audit_walks_the_reference_closure(tmp_path):
    csproj = _clone(tmp_path / "ok") / "Assembly-CSharp" / "Assembly-CSharp.csproj"
    gated, ungated, problems = bm.deploy_gate_audit(str(csproj))
    assert gated == ["Assembly-CSharp/Assembly-CSharp.csproj: AfterBuild",
                     "Memoria.Prime/Memoria.Prime.csproj: AfterBuild",
                     "UnityEngine.UI/UnityEngine.UI.csproj: AfterBuild"]   # XInput's is a comment
    assert ungated == [] and problems == []
    # a referenced project that cannot be read is unverifiable -> refused, never assumed gated
    (tmp_path / "ok" / "Memoria" / "UnityEngine.UI" / "UnityEngine.UI.csproj").unlink()
    _, _, problems = bm.deploy_gate_audit(str(csproj))
    assert [p for p in problems if p.startswith("UnityEngine.UI/UnityEngine.UI.csproj: unreadable")]
    assert not bm.no_deploy_supported(str(csproj))
    # NO Deploy anywhere is the v2026.11.09 engine project's real shape: the build copies nothing, which is fine
    # (the wrapper does the copying). The check can still fail: the ungated and unreadable cases above and below.
    bare = tmp_path / "bare" / "A" / "A.csproj"
    _csproj(bare, gated=True, deploy=False)
    assert bm.deploy_gate_audit(str(bare)) == ([], [], []) and bm.no_deploy_supported(str(bare))
    loose = tmp_path / "loose" / "A" / "A.csproj"
    _csproj(loose, gated=False)
    assert bm.deploy_gate_audit(str(loose))[1] == ["A/A.csproj: AfterBuild"] and not bm.no_deploy_supported(str(loose))
    # the gate may sit on the Deploy element itself instead of its Target
    own = tmp_path / "own" / "A" / "A.csproj"
    own.parent.mkdir(parents=True)
    own.write_text(f'<Project><Target Name="AfterBuild"><Deploy {_GATE} /></Target></Project>', encoding="utf-8")
    assert bm.no_deploy_supported(str(own))


def test_no_deploy_builds_without_backup_and_passes_the_property(tmp_path, capsys, monkeypatch):
    runner = _Runner()
    clone, bkp, _ = _wire(monkeypatch, tmp_path, runner)
    rc = bm.main(["build_memoria.py", "--clone", str(clone), "--no-deploy"])
    assert rc == 0
    (call,) = runner.msbuild_calls()
    assert "-p:CI=true" in call and "-p:DWIXNoDeploy=true" not in call
    out = capsys.readouterr().out
    n = len(bm.DLLS) * 2 * len(bm.ARCHES)                      # each DLL + its .mdb, every arch
    assert f"NOTHING deployed -- verified: all {n} live engine files" in out
    assert "byte-identical before and after the build." in out
    assert list(pathlib.Path(bkp).iterdir()) == []             # no snapshot taken (nothing at risk)


def test_no_deploy_tripwire_catches_a_leaked_mdb(tmp_path, capsys, monkeypatch):
    """The OBSERVED leak (2026-09-26): identical DLL bytes, a freshly generated .mdb every run.
    The .mdb is what shows a deploy of unchanged DLLs -- so the tripwire must fingerprint it."""
    runner = _Runner()
    clone, bkp, managed = _wire(monkeypatch, tmp_path, runner)
    mdb = pathlib.Path(managed["x86"]) / "UnityEngine.UI.dll.mdb"
    runner.on_msbuild = lambda: mdb.write_bytes(b"FRESH-PDB2MDB-OUTPUT")
    rc = bm.main(["build_memoria.py", "--clone", str(clone), "--no-deploy"])
    out = capsys.readouterr().out
    assert rc == 4
    assert "--no-deploy DEPLOYED ANYWAY" in out and "NOTHING deployed" not in out
    assert "CHANGED  UnityEngine.UI.dll.mdb [x86]" in out
    assert out.count("CHANGED  ") == 1
    assert "only .mdb debug symbols" in out
    assert list(pathlib.Path(bkp).iterdir()) == []             # an .mdb is not a restorable backup


def test_no_deploy_tripwire_keeps_the_drifted_dll_so_it_can_be_restored(tmp_path, capsys, monkeypatch):
    runner = _Runner()
    clone, bkp, managed = _wire(monkeypatch, tmp_path, runner)
    live = pathlib.Path(managed["x64"]) / "Memoria.Prime.dll"
    original = live.read_bytes()
    runner.on_msbuild = lambda: live.write_bytes(b"IN-FLIGHT-LOG.CS-EDIT")    # the s56 file, pushed live
    rc = bm.main(["build_memoria.py", "--clone", str(clone), "--no-deploy"])
    out = capsys.readouterr().out
    assert rc == 4 and "CHANGED  Memoria.Prime.dll [x64]" in out
    (kept,) = pathlib.Path(bkp).iterdir()
    assert kept.read_bytes() == original
    ts = out.split("restore_memoria_dll.py ", 1)[1].split()[0]
    # the printed selector finds exactly that file, routed to the arch it came from
    assert bm.find_backups("Memoria.Prime.dll", ts, bkp) == {"x64": str(kept)}
    assert bm.find_backups("Assembly-CSharp.dll", ts, bkp) == {}


def test_no_deploy_tripwire_also_runs_when_the_build_fails(tmp_path, capsys, monkeypatch):
    """msbuild builds (and deploys) the siblings BEFORE Assembly-CSharp compiles, so a compile
    error does not mean nothing landed."""
    runner = _Runner(rc=1)
    clone, _, managed = _wire(monkeypatch, tmp_path, runner)
    runner.on_msbuild = lambda: (pathlib.Path(managed["x64"]) / "Memoria.Prime.dll.mdb").write_bytes(b"NEW")
    rc = bm.main(["build_memoria.py", "--clone", str(clone), "--no-deploy"])
    out = capsys.readouterr().out
    assert rc == 4
    assert "DEPLOYED ANYWAY" in out and "build FAILED" in out


def test_the_stack_no_longer_carries_a_per_project_deploy_gate():
    """Memoria v2026.11.09 removed the per-project AfterBuild Deploy that s45 and s91 gated. s91 is retired (it is
    empty on that base) and no patch mentions the old lever: a wrapper or a doc that still asks for it is stale."""
    patches = REPO / "memoria-patches"
    assert not list(patches.glob("s91-*.patch"))
    assert [p.name for p in patches.glob("s*.patch") if b"DWIXNoDeploy" in p.read_bytes()] == []


def test_the_shared_clone_cannot_deploy_by_itself():
    """The real clone (when present, and once it is on this base) must hold no Deploy that CI=true leaves on."""
    csproj = pathlib.Path(bm.DEFAULT_CLONE) / "Assembly-CSharp" / "Assembly-CSharp.csproj"
    if not csproj.is_file():
        pytest.skip(f"no Memoria clone at {bm.DEFAULT_CLONE}")
    if "DWIXNoDeploy" in csproj.read_text(encoding="utf-8-sig", errors="replace"):
        pytest.skip(f"the clone at {bm.DEFAULT_CLONE} is still on the old base (it carries the s45 lever)")
    _gated, ungated, problems = bm.deploy_gate_audit(str(csproj))
    assert ungated == [] and problems == []


def test_a_missing_sdk_resolver_refuses_before_msbuild_runs(tmp_path, capsys, monkeypatch):
    """Build Tools without Microsoft.NetCore.Component.SDK: an SDK-style project half-loads and the build hangs."""
    runner = _Runner()
    clone, _, _ = _wire(monkeypatch, tmp_path, runner)
    resolvers = pathlib.Path(bm.DEFAULT_MSBUILD).parent / "SdkResolvers"
    (resolvers / "Microsoft.Build.NuGetSdkResolver").mkdir(parents=True)
    assert bm.sdk_resolver_missing(bm.DEFAULT_MSBUILD) == str(resolvers)
    rc = bm.main(["build_memoria.py", "--clone", str(clone), "--no-deploy"])
    assert rc == 2 and runner.msbuild_calls() == []
    assert "no .NET SDK resolver" in capsys.readouterr().out
    (resolvers / "Microsoft.DotNet.MSBuildSdkResolver").mkdir()
    assert bm.sdk_resolver_missing(bm.DEFAULT_MSBUILD) is None


# ---------------------------------------------------------------- deploy verification

def test_verify_deploy_classifies_ok_mismatch_absent(tmp_path):
    clone = _clone(tmp_path)
    _, managed = _install(tmp_path, live=False)
    a = pathlib.Path(managed["x64"])
    (a / bm.DLLS[0]).write_bytes(b"BUILT-" + bm.DLLS[0].encode())      # matches Output
    (a / bm.DLLS[1]).write_bytes(b"STALE")                             # differs
    ok, mism, absent = bm.verify_deploy(str(clone / "Output"), managed)
    assert f"{bm.DLLS[0]} [x64]" in ok
    assert f"{bm.DLLS[1]} [x64]" in mism
    assert any(lbl.startswith(f"{bm.DLLS[2]} [x64]") for lbl in absent)
    assert all("[x86]" in lbl for lbl in absent if "[x86]" in lbl)     # empty x86 arch all absent


def test_a_blocked_destination_copies_nothing_at_all(tmp_path, capsys, monkeypatch):
    """FF9 running maps the DLLs of the arch it runs. The deploy is the wrapper's own step now, and it is ALL OR
    NOTHING: every destination is probed before the first copy, so one locked file leaves the install untouched
    instead of mixed."""
    runner = _Runner()
    clone, _, managed = _wire(monkeypatch, tmp_path, runner)
    locked = pathlib.Path(managed["x64"]) / bm.DLLS[1]
    before = {(arch, dll): (pathlib.Path(mgd) / dll).read_bytes() for arch, mgd in managed.items() for dll in bm.DLLS}
    locked.chmod(stat.S_IREAD)
    try:
        rc = bm.main(["build_memoria.py", "--clone", str(clone)])
    finally:
        locked.chmod(stat.S_IWRITE | stat.S_IREAD)
    out = capsys.readouterr().out
    assert rc == 3
    assert "NOTHING was copied" in out and f"BLOCKED  {bm.DLLS[1]} [x64]" in out
    assert {(arch, dll): (pathlib.Path(mgd) / dll).read_bytes()
            for arch, mgd in managed.items() for dll in bm.DLLS} == before
    assert "restore_memoria_dll.py" in out                     # the snapshot it took is named


def test_a_dll_only_deploy_never_crosses_engine_generations(tmp_path, capsys, monkeypatch):
    """This tool copies three DLLs. Over an install still on the OLD base that leaves old tables, scripts and
    plugins behind a new engine: refused, nothing copied."""
    runner = _Runner()
    clone, _, managed = _wire(monkeypatch, tmp_path, runner)
    (clone / "Output" / bm.DLLS[0]).write_bytes(b"BUILT-" + bm.GENERATION_MARK)     # a v2026.11.09 build
    assert bm.generation(str(clone / "Output" / bm.DLLS[0])) == "new"
    assert bm.generation(str(pathlib.Path(managed["x64"]) / bm.DLLS[0])) == "old"
    rc = bm.main(["build_memoria.py", "--clone", str(clone)])
    out = capsys.readouterr().out
    assert rc == 3 and "GENERATION" in out and "NOTHING was copied" in out
    assert all((pathlib.Path(mgd) / dll).read_bytes() == b"LIVE-" + dll.encode()
               for mgd in managed.values() for dll in bm.DLLS)


def test_the_green_path_backs_up_builds_deploys_verifies_and_prints_the_restore_line(tmp_path, capsys, monkeypatch):
    runner = _Runner()
    clone, bkp, managed = _wire(monkeypatch, tmp_path, runner)
    rc = bm.main(["build_memoria.py", "--clone", str(clone), "--label", "pre-s81"])
    out = capsys.readouterr().out
    assert rc == 0
    snaps = list(pathlib.Path(bkp).iterdir())
    assert len(snaps) == len(bm.DLLS) * len(bm.ARCHES)         # the full 3x2 snapshot exists
    assert all(".pre-s81." in p.name for p in snaps)
    assert all(p.read_bytes().startswith(b"LIVE-") for p in snaps)     # ...and it holds the PRE-build bytes
    assert len(runner.msbuild_calls()) == 1
    for mgd in managed.values():                               # the wrapper itself copied the build in
        for dll in bm.DLLS:
            assert (pathlib.Path(mgd) / dll).read_bytes() == b"BUILT-" + dll.encode()
    assert "built + deployed + verified" in out and "RELAUNCH" in out
    assert "restore_memoria_dll.py" in out


def test_the_new_base_shape_with_no_deploy_task_anywhere_builds_and_deploys(tmp_path, capsys, monkeypatch):
    runner = _Runner()
    _, _, managed = _wire(monkeypatch, tmp_path, runner)
    clone = _clone(tmp_path / "v2026", deploy=False)
    assert bm.deploy_gate_audit(str(clone / "Assembly-CSharp" / "Assembly-CSharp.csproj")) == ([], [], [])
    rc = bm.main(["build_memoria.py", "--clone", str(clone)])
    assert rc == 0 and "built + deployed + verified" in capsys.readouterr().out
    assert (pathlib.Path(managed["x86"]) / bm.DLLS[2]).read_bytes() == b"BUILT-" + bm.DLLS[2].encode()
