#!/usr/bin/env python3
# Build the local Memoria engine and deploy it, THROUGH the safety rails.
#
# THE BASE THIS IS WRITTEN FOR: Memoria v2026.11.09 (memoria-patches/BASE_COMMIT). There the per-project
# AfterBuild Deploy is GONE from Assembly-CSharp, Memoria.Prime and UnityEngine.UI: building the engine
# project copies nothing into the game. What remains upstream is a SOLUTION-level deploy (Memoria.Launcher's
# AfterBuild, Memoria.Patcher's MemoriaPatcherDeployOutput) that copies the WHOLE Output tree over the install
# -- StreamingAssets, FF9_Data, the launcher, the plugins -- unless the build property CI is "true". So:
#   * this wrapper builds ONLY Assembly-CSharp.csproj, always with -p:CI=true, and REFUSES to build at all when
#     any project in its reference closure carries a Deploy task that CI=true does not switch off;
#   * the deploy is the wrapper's OWN step: the three engine DLLs (+ a fresh .mdb each) copied to both arches,
#     ALL OR NOTHING (every destination is probed before the first copy), then verified by sha256;
#   * it deploys DLLs only, so it refuses when the install is on the OTHER engine generation (an old-base
#     install's tables, scripts and plugins would be left behind a new-base DLL). The first move of an install
#     onto this base is a full deploy and is not this tool's job.
#
# WHY A WRAPPER AT ALL: the build carried FOUR hand-enforced laws with no call site (adversarial review
# Lane H, 2026-08-24):
#   1. Snapshot the live DLLs FIRST (tools/backup_memoria_dll.py) -- forgotten once historically;
#      without it the only way back is re-running Memoria.Patcher.exe.
#   2. Dash-style switches from any MSYS shell -- bash path-converts `/t:`/`/m` into paths ->
#      MSB1008 (bit the owner's own manual run, s60). A list-args subprocess sidesteps the whole
#      class: no shell, no conversion.
#   3. `-p:SolutionDir=<clone>\` with the TRAILING backslash -- omitted, the machine's .NET 4.0
#      mscorlib leaks in -> CS1703/CS0433 duplicate-type errors.
#   4. Verify the deploy LANDED: Output bytes == both arches' Managed copies -- until now checked
#      by hand in every memoria-patches README row. A build while FF9 runs can fail the Deploy
#      task PARTWAY (locked DLLs), leaving a mixed deploy; the verification names exactly which
#      targets carry the new build.
# It also SURFACES the shared-clone reality before building: C:\gd\FFIX\Memoria is one working
# tree shared by every concurrent session, and a build deploys whatever in-flight edits it holds
# (this has shipped another session's changes before -- see the s50 README row). The report is
# advisory, not a block: sharing the tree is the established workflow.
#
# USAGE:
#   py tools/build_memoria.py [--label L] [--no-deploy] [--skip-backup] [--clone PATH]
#
#   --label L      label for the pre-build backup set (letters/digits/hyphens, e.g. pre-s81)
#   --no-deploy    compile-check only: build, copy nothing. Then a TRIPWIRE: every live DLL + .mdb is
#                  sha-compared before/after the build; any change exits 4, names the files, and keeps
#                  the drifted DLLs' pre-run bytes for restore_memoria_dll.
#   --skip-backup  allowed only when a FULL backup set (all 3 DLLs x both arches) newer than
#                  24h already exists in backups/ -- otherwise refused. Prefer the default.
#   --clone PATH   the Memoria source clone (default $MEMORIA_CLONE or C:\gd\FFIX\Memoria)
#
# A DLL change needs a full game RELAUNCH (~ Reload is not enough) and a human playtest.
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # tools/ -- sibling imports
from backup_memoria_dll import backup as take_backup, canonical_name, check_label
from restore_memoria_dll import ARCHES, BKP, DLLS, MANAGED, find_backups
from memoria_stack_replay import DEAD as DEAD_PATCHES

KIT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ff9mapkit"))
sys.path.insert(0, KIT)                                           # THIS tree's kit, ahead of any installed one
from ff9mapkit import memoria as kit_memoria                      # noqa: E402 - the s173 engine stamp lives there

DEFAULT_CLONE = os.environ.get("MEMORIA_CLONE", r"C:\gd\FFIX\Memoria")
DEFAULT_MSBUILD = os.environ.get(
    "MSBUILD_EXE",
    r"C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools\MSBuild\Current\Bin\amd64\MSBuild.exe")
BASE_COMMIT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                                "memoria-patches", "BASE_COMMIT")
PATCHES_DIR = os.path.dirname(BASE_COMMIT_FILE)
FRESH_BACKUP_MAX_AGE_S = 24 * 3600
NO_DEPLOY_GATE = re.compile(r"'\$\(CI\)'\s*!=\s*'true'")   # upstream's own switch on every Deploy it kept
GENERATION_MARK = b"ElementSet" + bytes(1)        # a type Memoria v2026.11.09 added (ff9mapkit.memoria probes it too)
MDB_TOOL = os.path.join("References", "pdb2mdb.exe")
DOTNET_DIR = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "dotnet")
VS_INSTALLER_DIR = os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                                "Microsoft Visual Studio", "Installer")
LIVE_FILES = [n for dll in DLLS for n in (dll, dll + ".mdb")]         # what a Deploy task writes
RUN = subprocess.run                              # seam: tests monkeypatch this


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def base_commit(path=BASE_COMMIT_FILE):
    """The pinned upstream commit-ish from memoria-patches/BASE_COMMIT (first non-comment token)."""
    try:
        for ln in open(path, encoding="utf-8"):
            ln = ln.strip()
            if ln and not ln.startswith("#"):
                return ln.split()[0]
    except OSError:
        pass
    return None


def msbuild_args(msbuild, csproj, clone, stamp=None):
    """The exact invocation the recipe mandates, as a LIST (no shell => no MSYS mangling).

    The SolutionDir trailing backslash is load-bearing: without it FrameworkPathOverride
    breaks and the machine's .NET 4.0 mscorlib leaks in (CS1703/CS0433). -p:CI=true is upstream's
    deploy off-switch and is ALWAYS passed (the wrapper deploys, never the build). -nr:false and
    UseSharedCompilation=false leave no idle MSBuild / compiler workers: those hold Build Tools files
    and make the Visual Studio Installer refuse (exit 8006).
    ``stamp`` is the s173 engine stamp (:func:`engine_stamp`), passed as DwixEngineStamp.
    """
    soldir = clone.rstrip("\\/") + "\\"
    args = [msbuild, csproj, "-restore", "-t:Build", "-p:Configuration=Release",
            f"-p:SolutionDir={soldir}", "-p:CI=true", "-m", "-nr:false", "-p:UseSharedCompilation=false"]
    if stamp:
        if any(c in stamp for c in ";,%$@"):    # msbuild splits -p on ; and , and expands $( @( %(
            raise ValueError(f"engine stamp {stamp!r} cannot pass through -p:")
        args.append(f"-p:DwixEngineStamp={stamp}")
    return args


def report_stamp(dll, stamp):
    """Say whether the built DLL carries the stamp the build was given. Advisory: an unstamped engine runs exactly
    as a stamped one, the launcher just shows no DWIX marker for it. Returns True / False / None (unreadable)."""
    got = kit_memoria.read_product_version(dll)
    if got is None:
        print("  engine stamp: could not read the built DLL's ProductVersion (off Windows?) -- not verified")
        return None
    if got == stamp:
        print(f"  engine stamp: verified in the built DLL ({got})")
        return True
    print(f"  !!! engine stamp DID NOT LAND: the built DLL's ProductVersion is {got!r}, not {stamp!r}. The engine is\n"
          "      fine, but the launcher will show no DWIX marker: does the clone carry s173's DwixEngineStamp target?")
    return False


PATCH_NUMBER = re.compile(r"^s(\d+)-.*\.patch$")


def top_patch(patches_dir=PATCHES_DIR, dead=None):
    """The newest LIVE patch of the stack, as ``"s<N>"`` (the highest number; the replay tool's DEAD set skipped),
    or None when the folder holds none."""
    dead = DEAD_PATCHES if dead is None else dead
    try:
        names = os.listdir(patches_dir)
    except OSError:
        return None
    nums = [int(m.group(1)) for n in names if n not in dead for m in [PATCH_NUMBER.match(n)] if m]
    return f"s{max(nums)}" if nums else None


def engine_stamp(version, patches_dir=PATCHES_DIR, base_file=BASE_COMMIT_FILE):
    """The s173 engine stamp this build writes into Assembly-CSharp.dll's ProductVersion, which the Memoria launcher
    shows: ``DWIX <version> (<top patch>) on Memoria <base release>``. The base release comes from the kit's
    ``memoria.BASE_COMMIT_DATE``, but only while the kit's ``BASE_COMMIT`` names the same commit as
    memoria-patches/BASE_COMMIT: a pin moved without the kit would stamp the wrong Memoria, so the stamp then
    names none."""
    pinned = base_commit(base_file) or ""
    kit = kit_memoria.BASE_COMMIT
    base = kit_memoria.BASE_COMMIT_DATE if pinned and (pinned.startswith(kit) or kit.startswith(pinned)) else None
    return kit_memoria.format_engine_stamp(version, top_patch(patches_dir), base)


def build_env(base=None):
    """The environment the build runs in: CI=true again (msbuild reads it as a property too), the .NET SDK and
    vswhere on PATH (the SFX plugin's NativeAOT link step runs a bare ``vswhere.exe``), and a whole-drive glob
    made an ERROR -- without the SDK resolver an SDK-style project half-loads and its glob walks the drive."""
    env = dict(os.environ if base is None else base)
    env["CI"] = "true"
    env["MSBUILDFAILONDRIVEENUMERATINGWILDCARD"] = "1"
    env["DOTNET_CLI_TELEMETRY_OPTOUT"] = "1"
    env["PATH"] = os.pathsep.join([DOTNET_DIR, VS_INSTALLER_DIR, env.get("PATH", "")])
    return env


def sdk_resolver_missing(msbuild):
    """The SdkResolvers folder beside ``msbuild`` when it exists WITHOUT the .NET SDK resolver (Build Tools'
    Microsoft.NetCore.Component.SDK): the build would hang or fail inside the SDK's own tasks. None when the
    resolver is there, or when this is not a recognisable MSBuild layout (a test double)."""
    here = os.path.dirname(os.path.abspath(msbuild))
    for d in (os.path.join(here, "SdkResolvers"), os.path.join(os.path.dirname(here), "SdkResolvers")):
        if os.path.isdir(d):
            return None if os.path.isdir(os.path.join(d, "Microsoft.DotNet.MSBuildSdkResolver")) else d
    return None


def _local(tag):
    return tag.rsplit("}", 1)[-1]                  # the msbuild/2003 namespace, or none


def deploy_gate_audit(csproj_path):
    """Every `<Deploy>` task in the ProjectReference closure of `csproj_path`, split by whether
    -p:CI=true switches it off. Returns (gated, ungated, problems), each a list of
    labels like 'Memoria.Prime/Memoria.Prime.csproj: AfterBuild'.

    WHY THE CLOSURE: msbuild BUILDS the ProjectReferences first, so a Deploy in ANY of them runs
    (before the old base's s91, Memoria.Prime + UnityEngine.UI deployed on every "compile-check").
    A property on the command line reaches the referenced builds too, so a Deploy is off when its own
    Condition or its Target's names CI. On Memoria v2026.11.09 the engine project's closure holds NO
    Deploy at all: empty lists are the healthy answer, and the wrapper does the copying itself."""
    gated, ungated, problems = [], [], []
    root = os.path.dirname(os.path.dirname(os.path.abspath(csproj_path)))  # the clone
    todo, seen = [os.path.abspath(csproj_path)], set()
    while todo:
        path = todo.pop(0)
        key = os.path.normcase(path)
        if key in seen:
            continue
        seen.add(key)
        rel = os.path.relpath(path, root).replace("\\", "/")
        try:
            tree = ET.parse(path)
        except (OSError, ET.ParseError) as e:
            problems.append(f"{rel}: unreadable ({e})")
            continue
        for tgt in tree.getroot().iter():
            if _local(tgt.tag) != "Target":
                continue
            for el in tgt.iter():
                if _local(el.tag) != "Deploy":
                    continue
                label = f"{rel}: {tgt.get('Name', '?')}"
                on = any(NO_DEPLOY_GATE.search(c or "") for c in (tgt.get("Condition"), el.get("Condition")))
                (gated if on else ungated).append(label)
        for ref in tree.getroot().iter():
            if _local(ref.tag) == "ProjectReference" and ref.get("Include"):
                todo.append(os.path.normpath(os.path.join(os.path.dirname(path),
                                                          ref.get("Include").replace("\\", os.sep))))
    return gated, ungated, problems


def no_deploy_supported(csproj_path):
    """True when the BUILD cannot deploy by itself: every Deploy it reaches (there may be none) is
    switched off by CI=true, and every project in the closure could be read. Otherwise a build would
    copy upstream's whole deploy set over the install -- so the wrapper refuses to build at all."""
    _gated, ungated, problems = deploy_gate_audit(csproj_path)
    return not ungated and not problems


def live_snapshot(managed=None, names=None):
    """{(name, arch): bytes or None} for every live engine file a Deploy task writes: each DLL and
    the .dll.mdb pdb2mdb regenerates beside it (a fresh one per deploy, so the .mdb is what shows a
    deploy of unchanged DLL bytes). The bytes are kept so a drifted DLL can be put back."""
    managed = MANAGED if managed is None else managed
    names = LIVE_FILES if names is None else names
    snap = {}
    for arch, mgd in managed.items():
        for name in names:
            try:
                with open(os.path.join(mgd, name), "rb") as f:
                    snap[(name, arch)] = f.read()
            except FileNotFoundError:
                snap[(name, arch)] = None
    return snap


def live_drift(before, after):
    """'<name> [<arch>]' for every live file whose bytes changed, appeared or vanished."""
    return [f"{name} [{arch}]" for (name, arch), b in before.items() if after.get((name, arch)) != b]


def keep_preimages(before, after, ts, bkp=None):
    """Write each DRIFTED DLL's pre-run bytes to `bkp` under the canonical backup name (label
    'pre-nodeploy-drift'), so `restore_memoria_dll.py <ts>` puts them back. The .mdb is not kept,
    as the pre-build backup regime never keeps it: it is debug line info, regenerated per deploy.
    Returns the written paths."""
    bkp = BKP if bkp is None else bkp
    written = []
    for (name, arch), b in before.items():
        if b is None or not name.endswith(".dll") or after.get((name, arch)) == b:
            continue
        dst = os.path.join(bkp, canonical_name(name, arch, ts, "pre-nodeploy-drift"))
        if not os.path.exists(dst):
            with open(dst, "wb") as f:
                f.write(b)
            written.append(dst)
    return written


def full_backup_set_age_s(bkp=BKP, now=None):
    """Age (seconds) of the newest FULL backup set: for each DLL x arch, the newest matching
    backup (arch-specific or neutral); the set's age is the OLDEST of those. None when any
    target has no backup at all -- a partial set is partial safety."""
    now = time.time() if now is None else now
    newest = []
    for dll in DLLS:
        by_arch = find_backups(dll, "", bkp)
        for arch in ARCHES:
            p = by_arch.get(arch) or by_arch.get(None)
            if not p:
                return None
            newest.append(os.path.getmtime(p))
    return now - min(newest)


def preflight_report(clone, runner=None):
    """Advisory: what tree is about to be built+deployed. The clone is SHARED across sessions,
    so foreign in-flight edits ride along -- say so, loudly, before the deploy happens."""
    runner = runner or RUN
    try:
        head = runner(["git", "-C", clone, "rev-parse", "--short", "HEAD"],
                      capture_output=True, text=True, timeout=30).stdout.strip()
        dirty = runner(["git", "-C", clone, "status", "--porcelain"],
                       capture_output=True, text=True, timeout=60).stdout.splitlines()
    except (OSError, subprocess.SubprocessError):
        print("  (git unavailable -- cannot report the clone's state)")
        return
    base = base_commit()
    pin = ""
    if base and head and not head.startswith(base[:len(head)]) and not base.startswith(head):
        pin = f"  !! HEAD {head} != the BASE_COMMIT pin {base} -- the patch stack is authored against the pin"
    print(f"  clone: {clone} @ {head or '?'}"
          + (f" ({len(dirty)} modified/untracked file(s) -- the SHARED tree's in-flight edits, "
             "possibly other sessions'; the build deploys them too)" if dirty else " (clean)"))
    if pin:
        print(pin)


def generation(path):
    """"new" for a Memoria v2026.11.09+ engine DLL, "old" for an earlier one, None when it cannot be read."""
    try:
        with open(path, "rb") as f:
            return "new" if GENERATION_MARK in f.read() else "old"
    except OSError:
        return None


def blocked_targets(managed, names):
    """Every destination that cannot be written right now (FF9 maps the arch it runs), probed BEFORE any copy."""
    blocked = []
    for arch, mgd in managed.items():
        if not os.path.isdir(mgd):
            blocked.append(f"{mgd} (no such folder)")
            continue
        for name in names:
            dst = os.path.join(mgd, name)
            if os.path.isfile(dst):
                try:
                    with open(dst, "r+b"):
                        pass
                except OSError as e:
                    blocked.append(f"{name} [{arch}] ({type(e).__name__})")
    return blocked


def deploy_built(output_dir, clone, managed=None, dlls=DLLS, runner=None):
    """Copy the built engine DLLs (and the .mdb regenerated beside each) into every arch's Managed folder, ALL OR
    NOTHING. Returns (copied, blocked): ``blocked`` non-empty means nothing was copied."""
    managed = MANAGED if managed is None else managed
    runner = runner or RUN
    missing = [f"{d} (not in Output)" for d in dlls if not os.path.isfile(os.path.join(output_dir, d))]
    if missing:
        return [], missing
    built = generation(os.path.join(output_dir, dlls[0]))
    for arch, mgd in managed.items():
        have = generation(os.path.join(mgd, dlls[0]))
        if have and built and have != built:
            return [], [f"GENERATION: the install's {dlls[0]} [{arch}] is {have}-base and the build is {built}-base. This "
                        f"tool copies DLLs only; the install's tables, scripts and plugins would stay {have}-base. Move "
                        f"the install with the full deploy set first (studies/memoria-rebase/PLAN.md)."]
    tool = os.path.join(clone, MDB_TOOL)
    for d in dlls:
        src = os.path.join(output_dir, d)
        if os.path.isfile(tool) and os.path.isfile(os.path.splitext(src)[0] + ".pdb"):
            runner([tool, src], capture_output=True, text=True, cwd=output_dir)
    names = [n for d in dlls for n in (d, d + ".mdb") if os.path.isfile(os.path.join(output_dir, n))]
    blocked = blocked_targets(managed, names)
    if blocked:
        return [], blocked
    copied = []
    for arch, mgd in managed.items():
        for n in names:
            shutil.copy2(os.path.join(output_dir, n), os.path.join(mgd, n))
            copied.append(f"{n} [{arch}]")
    return copied, []


def verify_deploy(output_dir, managed=MANAGED, dlls=DLLS):
    """Compare each built DLL in Output against both arches' live Managed copies by sha256.
    Returns (ok, mismatched, absent): lists of '<dll> [<arch>]' labels; absent = the live copy
    or the Output file is missing."""
    ok, mismatched, absent = [], [], []
    for dll in dlls:
        src = os.path.join(output_dir, dll)
        if not os.path.isfile(src):
            absent.extend(f"{dll} [{arch}] (no Output file)" for arch in managed)
            continue
        want = sha256(src)
        for arch, mgd in managed.items():
            dst = os.path.join(mgd, dll)
            label = f"{dll} [{arch}]"
            if not os.path.isfile(dst):
                absent.append(label + " (no live copy)")
            elif sha256(dst) == want:
                ok.append(label)
            else:
                mismatched.append(label)
    return ok, mismatched, absent


def main(argv):
    # argv is sys.argv-SHAPED: argv[0] is the program name and is sliced off below. A caller passing
    # flags only loses its FIRST flag -- and when that flag is --no-deploy, the compile-check becomes
    # a real build that backs up and DEPLOYS (2026-10-29: an unreviewed s163 went live that way).
    if not argv or argv[0].startswith("-"):
        print(f"!!! REFUSED: main() takes sys.argv-shaped args (argv[0] = the program name), got "
              f"{argv!r} -- call main(['build_memoria.py', ...]). Nothing built.")
        return 2
    ap = argparse.ArgumentParser(description="Build the local Memoria engine through the safety "
                                             "rails (pre-build backup, exact msbuild flags, "
                                             "post-deploy verification).")
    ap.add_argument("--label", default="", help="label for the pre-build backup set")
    ap.add_argument("--no-deploy", action="store_true", help="compile-check only: build, copy nothing")
    ap.add_argument("--skip-backup", action="store_true",
                    help="skip the snapshot -- allowed only when a full set <24h old exists")
    ap.add_argument("--clone", default=DEFAULT_CLONE, help="Memoria source clone")
    ap.add_argument("--dwix-version", default=kit_memoria.ENGINE_STAMP_DEV,
                    help="the Dream World IX version the launcher shows for this engine: a release bundle passes "
                         "its kit version (e.g. 1.0.0b23); default 'dev'")
    args = ap.parse_args(argv[1:])

    try:
        stamp = engine_stamp(args.dwix_version)
    except ValueError as e:
        print(f"!!! REFUSED: {e}. Nothing built.")
        return 2

    clone = args.clone
    csproj = os.path.join(clone, "Assembly-CSharp", "Assembly-CSharp.csproj")
    output_dir = os.path.join(clone, "Output")
    if not os.path.isfile(csproj):
        print(f"!!! no csproj at {csproj} -- wrong --clone / $MEMORIA_CLONE?")
        return 2
    if not os.path.isfile(DEFAULT_MSBUILD):
        print(f"!!! MSBuild not found at {DEFAULT_MSBUILD} -- set $MSBUILD_EXE")
        return 2
    err = check_label(args.label)
    if err:
        print(f"!!! REFUSED: {err}. Nothing built.")
        return 2
    _gated, ungated, problems = deploy_gate_audit(csproj)
    if ungated or problems:
        print("!!! REFUSED: the build reaches a Deploy task that -p:CI=true does not switch off (on this base "
              "such a task copies the WHOLE Output tree over the install), or a project it cannot read:")
        for label in ungated:
            print(f"      ungated  {label}")
        for label in problems:
            print(f"      ??       {label}")
        print("    Nothing built. Gate that Deploy on '$(CI)' != 'true' as upstream does.")
        return 2
    resolvers = sdk_resolver_missing(DEFAULT_MSBUILD)
    if resolvers:
        print(f"!!! REFUSED: MSBuild has no .NET SDK resolver in {resolvers} -- add Microsoft.NetCore.Component.SDK "
              "to the Visual Studio install. Without it the SFX plugin project half-loads. Nothing built.")
        return 2

    print("Pre-flight:")
    preflight_report(clone)
    print(f"  engine stamp (the launcher's DWIX marker): {stamp}")

    ts = None
    if not args.no_deploy:
        # THE BACKUP LAW'S CALL SITE: the build deploys over the live install, so it does not
        # start until the full 3x2 snapshot exists. --skip-backup only honors a recent FULL set.
        if args.skip_backup:
            age = full_backup_set_age_s(BKP)
            if age is None or age > FRESH_BACKUP_MAX_AGE_S:
                print("!!! --skip-backup REFUSED: no FULL backup set (3 DLLs x 2 arches) newer "
                      f"than {FRESH_BACKUP_MAX_AGE_S // 3600}h in {os.path.abspath(BKP)}. "
                      "Run without --skip-backup.")
                return 2
            print(f"  backup: skipped (full set {age / 3600:.1f}h old exists)")
        else:
            ts = time.strftime("%Y%m%d-%H%M%S")
            print(f"  backup: snapshotting the live DLLs (set {ts})")
            done, missing, failed = take_backup(ts, args.label, BKP, MANAGED)
            if done != len(DLLS) * len(MANAGED):
                print(f"!!! backup INCOMPLETE ({done} captured, {missing} missing, {failed} "
                      "failed) -- NOT building: a partial backup is partial safety.")
                return 2

    # THE --no-deploy TRIPWIRE: the gate audit above reads the csprojs; this reads the install. Every
    # live DLL + .mdb is fingerprinted before the build and compared after it, on the failure path
    # too (a sibling deploys BEFORE Assembly-CSharp compiles, so a failed build can still deploy).
    before = live_snapshot(MANAGED) if args.no_deploy else None
    print(f"\nBuilding ({'compile-check only' if args.no_deploy else 'the wrapper deploys on success'}):")
    argv_ms = msbuild_args(DEFAULT_MSBUILD, csproj, clone, stamp)
    r = RUN(argv_ms, capture_output=True, text=True, env=build_env())
    tail = "\n".join((r.stdout or "").splitlines()[-12:])
    print(tail)
    if args.no_deploy:
        after = live_snapshot(MANAGED)
        drift = live_drift(before, after)
        if drift:
            ts = time.strftime("%Y%m%d-%H%M%S")
            kept = keep_preimages(before, after, ts, BKP)
            print(f"\n!!! --no-deploy DEPLOYED ANYWAY: {len(drift)} live engine file(s) changed during "
                  "the build (or another session's deploying build landed in the same window -- "
                  "check before restoring):")
            for label in drift:
                print(f"      CHANGED  {label}")
            if kept:
                print(f"!!! the pre-run DLL bytes were kept ({len(kept)} file(s)); put them back with: "
                      f"py tools/restore_memoria_dll.py {ts}")
            else:
                print("!!! no DLL bytes changed -- only .mdb debug symbols (no behavior change); something "
                      "still wrote to the install during a compile-check and must be found.")
            if r.returncode:
                print(f"!!! and the build FAILED (msbuild exit {r.returncode}).")
            return 4
    if r.returncode:
        print(f"\n!!! BUILD FAILED (msbuild exit {r.returncode}). Nothing was copied to the install.")
        return r.returncode or 1
    report_stamp(os.path.join(output_dir, "Assembly-CSharp.dll"), stamp)

    if args.no_deploy:
        absent = sum(b is None for b in before.values())
        print(f"\nDone: compile-check clean; NOTHING deployed -- verified: all {len(before)} live "
              "engine files (each DLL + its .mdb, every arch) are byte-identical before and after "
              "the build" + (f" ({absent} absent both times)." if absent else "."))
        return 0

    copied, blocked = deploy_built(output_dir, clone, MANAGED)   # pass the global so tests can patch it
    if blocked:
        print("\n!!! NOTHING was copied to the install -- the deploy is all or nothing, and it is BLOCKED:")
        for label in blocked:
            print(f"      BLOCKED  {label}")
        print("    Close FF9 (it maps the arch it runs) and re-run"
              + (f"; the pre-build snapshot is set {ts}: py tools/restore_memoria_dll.py {ts}" if ts else "."))
        return 3
    print(f"\nDeployed {len(copied)} file(s) to {len(MANAGED)} arch(es).")
    ok, mism, absent = verify_deploy(output_dir, MANAGED)       # pass the global so tests can patch it
    print("\nDeploy verification (Output sha256 == live Managed):")
    for label in ok:
        print(f"  OK        {label}")
    for label in mism:
        print(f"  MISMATCH  {label}")
    for label in absent:
        print(f"  ABSENT    {label}")
    if mism or absent:
        print("\n!!! the deploy did NOT fully land (a copy failed midway?) -- the live "
              "install may be a MIXED set. Close FF9, rebuild"
              + (f", or restore: py tools/restore_memoria_dll.py {ts}" if ts else "."))
        return 3
    print(f"\nDone: built + deployed + verified ({len(MANAGED)} arch(es)). RELAUNCH the game to load it"
          + (f"; revert with: py tools/restore_memoria_dll.py {ts}" if ts else "."))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
