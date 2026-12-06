#!/usr/bin/env python3
"""Build the s172 laptop update package: the first on Memoria v2026.11.09 (the README is TWO-PC-CHECKS-S172.md).

Every package before this one (s164-s168) swapped six engine DLLs on a laptop that already ran the same Memoria base. The
desktop moved to Memoria v2026.11.09 on 2026-12-02, and that move replaced the data tables, scripts, shaders and plugins
the engine reads, not only the engine. So this package carries the WHOLE Memoria install set, as the desktop runs it:

  memoria/<path>          every file of upstream's deploy list (Memoria.MSBuild/DeploymentFileSet.cs, read from the clone by
                          tools/deploy_memoria_full.py's own reader), copied from the LIVE install, at its path under the
                          game folder. Upstream's InitialFile entries (Memoria.ini, Settings.ini) are never packed: the
                          user's own stay. The six engine DLLs are in this set (x64 and x86 FF9_Data/Managed).
  mods/<folder>/<path>    FF9CustomMap-world, FF9CustomMap-schema, FF9CustomMap-msgs and FF9Coop (tool backups `*.bak-*`
                          and `*.lock` left out)
  MEMORIA-MANIFEST.txt    "<sha256> *<path under the game folder>" for every memoria/ file
  FOLDERS-MANIFEST.txt    "<sha256> *<folder>/<path>" for every mods/ file
  install-s172.ps1        backs up, installs, verifies; -Restore puts the laptop back (ASCII, CRLF)
  check-s172.ps1          the read-only compare (ASCII, CRLF)
  README.md               the sheet with every <PLACEHOLDER> filled and the packaging comment removed, CRLF

THE REFUSALS: the live Assembly-CSharp.dll must be --engine-sha256 on both arches and equal to the clone's own build
(Output), so the package holds the engine the clone's stack built; a deploy-list source the clone's Output lacks refuses,
except the two launcher files the move itself ran without (KNOWN_MISSING); a file the list names and the install lacks
refuses; an existing package folder or zip refuses. It READS the install and the clone and WRITES only the new package
folder and its .zip. Run it with FF9 closed.

  py studies/field-coop/pkg-s172/build_package_s172.py --date 2026-12-05 --engine-sha256 <sha> --bench-summary "<one line>"
      [--out-dir C:\\Users\\<you>\\Desktop] [--game <FF9 folder>] [--clone C:\\gd\\FFIX\\Memoria]
"""
import argparse
import hashlib
import os
import re
import shutil
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "tools"))
import deploy_memoria_full as dmf  # noqa: E402  (upstream's deploy list, read the one way the kit reads it)

assert Path(dmf.__file__).resolve().parent == REPO / "tools", f"deploy_memoria_full imported from {dmf.__file__}"

SHEET = REPO / "studies" / "field-coop" / "TWO-PC-CHECKS-S172.md"
SCRIPTS = ("check-s172.ps1", "install-s172.ps1")
GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX")
CLONE = Path(r"C:\gd\FFIX\Memoria")
ARCHES = ("x64", "x86")
FOLDERS = ("FF9CustomMap-world", "FF9CustomMap-schema", "FF9CustomMap-msgs", "FF9Coop")
KNOWN_MISSING = ("Launcher/Memoria.SteamFix.exe", "Launcher/ZstdSharp.dll")   # the move ran with --allow-missing for both
PLACEHOLDER = re.compile(r"<[A-Z][A-Z0-9_]*>")
PACKAGING_COMMENT = re.compile(r"<!-- Packaging.*?-->\s*", re.S)


def fsha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def skipped(name: str) -> bool:
    return ".bak-" in name or name.endswith(".lock")


def crlf(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\n", "\r\n")


def fill_readme(text: str, values: dict) -> str:
    text = PACKAGING_COMMENT.sub("", text, count=1)
    for k, v in values.items():
        text = text.replace(f"<{k}>", v)
    left = sorted(set(PLACEHOLDER.findall(text)))
    if left:
        raise SystemExit(f"README: placeholder(s) left unfilled: {', '.join(left)}")
    return crlf(text)


def install_set(clone: Path, game: Path):
    """[(path under the game folder, live file)] for upstream's deploy list, InitialFile entries left out."""
    copies, missing = dmf.build_plan(str(clone), str(game), make_mdb=False)
    unknown = [m for m in missing if m not in KNOWN_MISSING]
    if unknown:
        raise SystemExit(f"the clone's Output lacks {unknown}: a full solution build first (studies/memoria-rebase/full_build.py)")
    out, seen = [], set()
    for _src, rel, kind in copies:
        if kind == "InitialFile" or rel.lower() in seen:
            continue
        seen.add(rel.lower())
        live = game / rel
        if not live.is_file():
            raise SystemExit(f"the install lacks {rel}, which the deploy list names: the install is not on this Memoria")
        out.append((rel, live))
    return sorted(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--date", required=True, help="YYYY-MM-DD (the README title and the folder name)")
    ap.add_argument("--engine-sha256", required=True, help="the deployed Assembly-CSharp.dll sha256 (both arches)")
    ap.add_argument("--bench-summary", required=True, help="one line: the one-PC bench results on this build")
    ap.add_argument("--out-dir", default=str(Path.home() / "Desktop"))
    ap.add_argument("--game", default=str(GAME))
    ap.add_argument("--clone", default=str(CLONE))
    a = ap.parse_args(argv)

    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", a.date):
        raise SystemExit("--date must be YYYY-MM-DD")
    if not re.fullmatch(r"[0-9a-f]{64}", a.engine_sha256):
        raise SystemExit("--engine-sha256 must be 64 lower-case hex digits")
    game, clone = Path(a.game), Path(a.clone)
    stamp = a.date.replace("-", "")
    name = f"FF9Coop-laptop-update-{stamp}-s172"
    out = Path(a.out_dir) / name
    if out.exists() or out.with_suffix(".zip").exists():
        raise SystemExit(f"refused: {out} (or its .zip) already exists")

    # the engine: the pinned build on both arches, and the clone's own build of it
    for arch in ARCHES:
        got = fsha(game / arch / "FF9_Data" / "Managed" / "Assembly-CSharp.dll")
        if got != a.engine_sha256:
            raise SystemExit(f"the live {arch} Assembly-CSharp.dll is {got[:16]}, not {a.engine_sha256[:16]}")
    built = fsha(clone / "Output" / "Assembly-CSharp.dll")
    if built != a.engine_sha256:
        raise SystemExit(f"the clone's Output/Assembly-CSharp.dll is {built[:16]}: the live engine is not the clone's build")

    files = install_set(clone, game)
    out.mkdir(parents=True)
    manifest = []
    for rel, live in files:
        dst = out / "memoria" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(live, dst)
        h = fsha(dst)
        if h != fsha(live):
            raise SystemExit(f"copy drift on {rel}")
        manifest.append(f"{h} *{rel}")
    if not any(line.endswith("*x64/FF9_Data/Managed/Assembly-CSharp.dll") and line.startswith(a.engine_sha256)
               for line in manifest):
        raise SystemExit("the packed set does not hold the pinned x64 Assembly-CSharp.dll")
    (out / "MEMORIA-MANIFEST.txt").write_bytes(("\n".join(manifest) + "\n").encode("utf-8"))

    fmanifest, counts = [], {}
    for f in FOLDERS:
        src = game / f
        if not src.is_dir():
            raise SystemExit(f"missing the mod folder {src}")
        n = 0
        for root, dirs, names in os.walk(src):
            dirs.sort()
            for fn in sorted(names):
                if skipped(fn):
                    continue
                s = Path(root) / fn
                rel = s.relative_to(game).as_posix()
                dst = out / "mods" / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(s, dst)
                h = fsha(dst)
                if h != fsha(s):
                    raise SystemExit(f"copy drift on {rel}")
                fmanifest.append(f"{h} *{rel}")
                n += 1
        counts[f] = n
    (out / "FOLDERS-MANIFEST.txt").write_bytes(("\n".join(fmanifest) + "\n").encode("utf-8"))

    for s in SCRIPTS:
        text = (HERE / s).read_text(encoding="ascii")        # ASCII by law: PS 5.1 reads a BOM-less file as ANSI
        (out / s).write_bytes(crlf(text).encode("ascii"))
    values = {"DATE": a.date, "YYYYMMDD": stamp, "ENGINE_SHA16": a.engine_sha256[:16], "ENGINE_SHA256": a.engine_sha256,
              "BENCH_SUMMARY": a.bench_summary, "MEMORIA_FILES": f"{len(manifest):,}",
              "WORLD_FILES": f"{counts['FF9CustomMap-world']:,}", "MOD_FILES": f"{len(fmanifest):,}"}
    (out / "README.md").write_bytes(fill_readme(SHEET.read_text(encoding="utf-8"), values).encode("utf-8"))

    zp = out.with_suffix(".zip")
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for root, dirs, names in os.walk(out):
            dirs.sort()
            for fn in sorted(names):
                p = Path(root) / fn
                z.write(p, f"{name}/{p.relative_to(out).as_posix()}")
    with zipfile.ZipFile(zp) as z:
        entries = len(z.namelist())
        bad = z.testzip()
    if bad:
        raise SystemExit(f"zip test failed on {bad}")
    print(f"package: {out}")
    print(f"  memoria set {len(manifest)} files; mod folders {counts} ({len(fmanifest)} files)")
    print(f"  zip: {zp} ({entries} entries, {zp.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
