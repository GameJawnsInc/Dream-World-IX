"""THE PROVENANCE TRIPWIRE -- the enforcement call site for docs/PROVENANCE.md's zero-SE-bytes gate.

The gate ("ff9mapkit contains no Final Fantasy IX game data") was a claim in a document with no check
that could fail: .gitignore fences the known extraction paths, but gitignore does not stop an explicit
add in a NEW location -- which is exactly how the Lane F audit (2026-08-23) found ``release/FF9CustomMap``:
a committed, distributable mod folder whose BUILT ``.eb`` files embed the SE-derived blank-field template
verbatim (39 of 55 sampled 64-byte windows of ``data/blank_field/us.eb.bytes`` appear inside the tracked
``EVT_HUT_EXT.eb.bytes``). The author reasonably believed the bundle clean ("hand-built rooms") because
the subtlety -- every kit BUILD bakes the game-derived blank into its output, the very reason the build
goldens are SHA-256 hashes rather than bytes -- was articulated in PROVENANCE.md only for goldens.

These tests are the law's call site: the tracked tree and any locally built dists are scanned for the
game-derived byte CLASSES, against a justified allowlist. Repo-layout only (an installed package has no
tree to scan); skipped cleanly when git is absent. (The audit's one finding was subsequently GRANTED a
frozen one-off exception by the project owner -- see _RELEASE_DEMO_EXCEPTION below.)
"""
from __future__ import annotations

import glob
import re
import shutil
import subprocess
import tarfile
import tomllib
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

# Byte classes that are game-derived BY FORMAT (an .eb/.mes/.bgx/... in the tree is either extracted
# from p0data or built ON the extracted templates -- both SE-derived unless proven kit-authored):
_ONE = {".eb", ".mes", ".bgx", ".bgi", ".raw16", ".raw17", ".akb", ".inb", ".ff9mesh", ".strings",
        # the headless effect host (ff9mapkit/sfxhost): the user's own plugin and its C runtime are staged
        # into a per-user cache, never the tree; a capture of what the plugin emitted is stock-derived
        ".dll", ".ff9cast"}
_TWO = {".eb.bytes", ".bgi.bytes", ".raw16.bytes", ".raw17.bytes"}
_NAME_FRAGS = ("p0data", "ff9specialeffectplugin", "msvcr120", "msvcp120")
#: a stock effect container extracted from the install (``ef227.bytes``, ``ef227_edit.bytes``, ...)
_EFFECT_CONTAINER = re.compile(r"(^|/)ef\d{3}[^/]*\.bytes$")

# Tracked files of a flagged CLASS that are provably the KIT'S OWN bytes (each with its provenance):
_ALLOWED = {
    # the from-scratch hut's walkmesh, BUILT by the kit from authored geometry -- deliberately
    # un-ignored in ff9mapkit/.gitignore (`!tests/fixtures/hut_ext.bgi.bytes`)
    "ff9mapkit/tests/fixtures/hut_ext.bgi.bytes",
    # the same hut's camera, SYNTHESIZED by the kit for a novel scene (no borrow); moved out of the
    # release bundle by the Lane F audit because the bundle's .eb files are NOT clean
    "art/hut/FBG_N11_HUT_INT.bgx",
}

# THE RELEASE-DEMO EXCEPTION -- granted by the project owner (2026-08-24), closing the Lane F audit's
# one finding. The committed "Vivi's Return" demo mod stays: its art/.mes/.bgx/.bgi are kit-authored,
# and its built .eb files embed the SE-derived blank-field skeleton every kit build starts from
# (measured -- see the module docstring), which the owner ruled acceptable as a deliberate one-off --
# the same brief-derived-material rationale as the FLAG_LORE excerpts (docs/PROVENANCE.md,
# "The release-demo exception"). The grant is FROZEN to the exact files present at grant time: a
# prefix would quietly extend it to anything later added under the folder, so any NEW flagged file
# there (or any other built mod folder anywhere) fails this tripwire like any other violation.
_RELEASE_DEMO_EXCEPTION = frozenset({
    "release/FF9CustomMap/FF9_Data/embeddedasset/text/es/field/1073.mes",
    "release/FF9CustomMap/FF9_Data/embeddedasset/text/fr/field/1073.mes",
    "release/FF9CustomMap/FF9_Data/embeddedasset/text/gr/field/1073.mes",
    "release/FF9CustomMap/FF9_Data/embeddedasset/text/it/field/1073.mes",
    "release/FF9CustomMap/FF9_Data/embeddedasset/text/jp/field/1073.mes",
    "release/FF9CustomMap/FF9_Data/embeddedasset/text/uk/field/1073.mes",
    "release/FF9CustomMap/FF9_Data/embeddedasset/text/us/field/1073.mes",
    "release/FF9CustomMap/StreamingAssets/assets/resources/FieldMaps/FBG_N11_HUT_EXT/FBG_N11_HUT_EXT.bgi.bytes",
    "release/FF9CustomMap/StreamingAssets/assets/resources/FieldMaps/FBG_N11_HUT_EXT/FBG_N11_HUT_EXT.bgx",
    "release/FF9CustomMap/StreamingAssets/assets/resources/FieldMaps/FBG_N11_HUT_INT/FBG_N11_HUT_INT.bgi.bytes",
    "release/FF9CustomMap/StreamingAssets/assets/resources/commonasset/eventengine/eventbinary/field/es/EVT_HUT_EXT.eb.bytes",
    "release/FF9CustomMap/StreamingAssets/assets/resources/commonasset/eventengine/eventbinary/field/es/EVT_HUT_INT.eb.bytes",
    "release/FF9CustomMap/StreamingAssets/assets/resources/commonasset/eventengine/eventbinary/field/fr/EVT_HUT_EXT.eb.bytes",
    "release/FF9CustomMap/StreamingAssets/assets/resources/commonasset/eventengine/eventbinary/field/fr/EVT_HUT_INT.eb.bytes",
    "release/FF9CustomMap/StreamingAssets/assets/resources/commonasset/eventengine/eventbinary/field/gr/EVT_HUT_EXT.eb.bytes",
    "release/FF9CustomMap/StreamingAssets/assets/resources/commonasset/eventengine/eventbinary/field/gr/EVT_HUT_INT.eb.bytes",
    "release/FF9CustomMap/StreamingAssets/assets/resources/commonasset/eventengine/eventbinary/field/it/EVT_HUT_EXT.eb.bytes",
    "release/FF9CustomMap/StreamingAssets/assets/resources/commonasset/eventengine/eventbinary/field/it/EVT_HUT_INT.eb.bytes",
    "release/FF9CustomMap/StreamingAssets/assets/resources/commonasset/eventengine/eventbinary/field/jp/EVT_HUT_EXT.eb.bytes",
    "release/FF9CustomMap/StreamingAssets/assets/resources/commonasset/eventengine/eventbinary/field/jp/EVT_HUT_INT.eb.bytes",
    "release/FF9CustomMap/StreamingAssets/assets/resources/commonasset/eventengine/eventbinary/field/uk/EVT_HUT_EXT.eb.bytes",
    "release/FF9CustomMap/StreamingAssets/assets/resources/commonasset/eventengine/eventbinary/field/uk/EVT_HUT_INT.eb.bytes",
    "release/FF9CustomMap/StreamingAssets/assets/resources/commonasset/eventengine/eventbinary/field/us/EVT_HUT_EXT.eb.bytes",
    "release/FF9CustomMap/StreamingAssets/assets/resources/commonasset/eventengine/eventbinary/field/us/EVT_HUT_INT.eb.bytes",
})


_SOURCE_SUFFIXES = {".py", ".md", ".toml", ".txt", ".json", ".rst", ".ps1", ".yml", ".yaml", ".cfg", ".in"}


def _flagged(name: str) -> bool:
    n = name.lower()
    p = Path(n)
    if p.suffix in _ONE:
        return True
    if "".join(p.suffixes[-2:]) in _TWO:
        return True
    if _EFFECT_CONTAINER.search(n.replace("\\", "/")):
        return True
    # name fragments flag DATA files only -- a source file ABOUT p0data (tools/spike_p0data.py) is code
    return p.suffix not in _SOURCE_SUFFIXES and any(f in n for f in _NAME_FRAGS)


def _tracked_files() -> list:
    git = shutil.which("git")
    if git is None:
        pytest.skip("git not on PATH")
    r = subprocess.run([git, "-C", str(REPO), "ls-files"], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        pytest.skip("not a git checkout (installed-package layout)")
    return r.stdout.splitlines()


def test_tracked_tree_carries_no_new_game_derived_bytes():
    hits = {f for f in _tracked_files() if _flagged(f)}
    fresh = sorted(hits - _ALLOWED - _RELEASE_DEMO_EXCEPTION)
    assert not fresh, (
        "PROVENANCE: tracked file(s) of a game-derived byte class are not in the allowlist. Either the "
        "file carries Square-Enix-derived bytes (remove it -- the repo is PUBLIC and the gate is ZERO, "
        "docs/PROVENANCE.md) or it is provably kit-authored (add it to _ALLOWED here WITH its provenance "
        "story, like the hut walkmesh):\n  " + "\n  ".join(fresh))


def test_the_allowlist_is_live_not_stale():
    # a stale allowlist/exception row outlives its file and quietly widens the gate; every entry must exist
    tracked = set(_tracked_files())
    dead = sorted(f for f in (_ALLOWED | _RELEASE_DEMO_EXCEPTION) if f not in tracked)
    assert not dead, f"allowlisted/excepted file(s) no longer tracked -- delete the row(s): {dead}"


def test_wheel_package_data_stays_pinned_to_provenance_clean_files():
    """PROVENANCE.md's boldest claim -- 'a build can never bundle FF9 bytes, even on a machine where
    extract-templates has been run' -- rests on the package-data allowlist naming ONLY kit-authored
    files. Verified empirically in the Lane F audit (wheel AND sdist built on a fully-provisioned
    machine: zero flagged entries); this pin keeps the allowlist from drifting."""
    py = (REPO / "ff9mapkit" / "pyproject.toml").read_text(encoding="utf-8")
    assert "data/provenance/*.patch" in py
    section = py.split("[tool.setuptools.package-data]", 1)[1].split("[", 1)[0]
    code = "\n".join(ln for ln in section.splitlines() if not ln.lstrip().startswith("#"))
    for banned in ("blank_field", "region_template.bin", "data/*.bin", "fixtures", ".dll", ".ff9cast"):
        assert banned not in code, \
            f"package-data must never glob {banned!r} -- that is how a wheel bundles FF9 bytes"


#: kit modules that PORT Memoria code (not merely transcribe a table of ids) -> the Memoria sources each names: each
#: must carry Memoria's MIT notice (the R5c review: fbx_validate.py, a port since before R5c, had none, and
#: PROVENANCE.md called look.py the one port)
_MEMORIA_PORTS = {"ff9mapkit/summons/view/look.py": ("SFXRender.cs", "SFX.cs"),
                  "ff9mapkit/models/fbx_validate.py": ("FbxAsciiReader.cs",)}
#: how a kit module says it ports Memoria code (the registry above must name every module that says so)
_PORT_SAYS = re.compile(r"faithful (?:Python )?port of Memoria|ported from Memoria", re.I)


def test_a_memoria_port_ships_memorias_licence():
    """The owner's R5c ruling 1 ("Port with MIT notice"): a module ported from Memoria's C# names its sources and
    carries Memoria's MIT notice, and the notice ships beside the kit's own licence (pyproject ``license-files``)."""
    kit = REPO / "ff9mapkit"
    lic = (kit / "LICENSES" / "Memoria.txt").read_text(encoding="utf-8")
    assert lic.startswith("The MIT License") and "Copyright (c) 2017 Albeoris" in lic
    files = tomllib.loads((kit / "pyproject.toml").read_text(encoding="utf-8"))["project"]["license-files"]
    assert "LICENSE" in files and "LICENSES/Memoria.txt" in files, files
    grant = "Permission is hereby granted, free of charge"
    for mod, sources in _MEMORIA_PORTS.items():
        src = (kit / mod).read_text(encoding="utf-8")
        assert "Copyright (c) 2017 Albeoris" in src and grant in src, mod
        assert all(name in src for name in sources), f"{mod} names its Memoria sources"
    says = {p.relative_to(kit).as_posix() for p in (kit / "ff9mapkit").rglob("*.py")
            if _PORT_SAYS.search(p.read_text(encoding="utf-8", errors="replace"))}
    assert says <= set(_MEMORIA_PORTS), f"modules that call themselves Memoria ports without the notice: {says}"
    prov = (kit / "docs" / "PROVENANCE.md").read_text(encoding="utf-8")
    assert all(Path(mod).name in prov for mod in _MEMORIA_PORTS), "PROVENANCE.md names every port"


@pytest.mark.parametrize("name, flagged", [
    ("x/FF9SpecialEffectPlugin.dll", True), ("cache/5e01f899e909/msvcr120.dll", True),
    ("captures/ef227_r0_player.ff9cast", True), ("SCRATCH/ef227.bytes", True), ("ef381_reskin.bytes", True),
    ("notes/msvcp120-notes.bin", True),
    # each name fragment on its own (no .dll suffix to flag it first)
    ("backup/FF9SpecialEffectPlugin.dll.bak", True), ("cache/msvcr120.bin", True),
    # code and docs ABOUT the plugin stay committable
    ("ff9mapkit/ff9mapkit/sfxplugin.py", False), ("ff9mapkit/ff9mapkit/sfxhost/stage.py", False),
    ("docs/ef227.md", False), ("tests/fixtures/chef227.bytes", False),
])
def test_the_effect_host_byte_classes(name, flagged):
    assert _flagged(name) is flagged


def _leaked_test_packages(where: Path) -> list:
    """The test packages a wheel built from the pyproject root ``where`` would ship.

    What ships is MODULES: a discovered test package leaks only when its directory holds .py files. A
    directory left behind holding just an ignored __pycache__ (every checkout older than the tree's move
    keeps one -- git deletes the tracked files, never the ignored bytecode) ships nothing, and counting it
    turned the nightly gate red on a checkout, not on the code. Measured, not assumed: a wheel built with
    the real 33 stale .pyc files in place carried zero tests/ entries and zero .pyc; the same build plus
    one tests/test_leak.py shipped it (package-data names fixed paths only -- no glob reaches tests/)."""
    find = pytest.importorskip("setuptools").find_namespace_packages
    found = find(where=str(where), include=["ff9mapkit*"])
    return sorted(p for p in found if (p.endswith(".tests") or ".tests." in p)
                  and any((where / p.replace(".", "/")).glob("*.py")))


def test_no_test_tree_is_discovered_as_a_package():
    """A tests/ directory INSIDE the package is a namespace package to setuptools' default finder and
    ships in the wheel (1.0.0b19 carried 32 test modules this way, from ff9mapkit/ff9mapkit/tests/).
    Test trees live BESIDE the package (ff9mapkit/tests/, ff9mapkit/blender/tests/) where the finder's
    ``include = ["ff9mapkit*"]`` cannot see them."""
    leaked = _leaked_test_packages(REPO / "ff9mapkit")
    assert not leaked, \
        f"test tree discovered as a shippable package -- move it beside the package: {leaked}"


@pytest.mark.parametrize("files, leaked", [
    # the residue the gate tripped on: the finder DOES report it, the rule must not
    (["tests/__pycache__/test_old.cpython-314-pytest-9.0.3.pyc"], []),
    # a real test module in the package still goes red -- the tripwire's purpose, intact
    (["tests/__pycache__/test_old.cpython-314-pytest-9.0.3.pyc", "tests/test_leak.py"],
     ["ff9mapkit.tests"]),
    # a module one level down under a residue-only parent is caught at its own package
    (["tests/__pycache__/test_old.cpython-314-pytest-9.0.3.pyc", "tests/sub/test_deep.py"],
     ["ff9mapkit.tests.sub"]),
])
def test_the_test_tree_rule_exempts_residue_not_modules(tmp_path, files, leaked):
    """The exemption has teeth: built on a synthetic tree (never the real package dir -- a stray file
    there would race the real-tree check on another xdist worker)."""
    (tmp_path / "ff9mapkit").mkdir()
    (tmp_path / "ff9mapkit" / "__init__.py").write_text("", encoding="utf-8")
    for rel in files:
        f = tmp_path / "ff9mapkit" / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"")
    found = pytest.importorskip("setuptools").find_namespace_packages(
        where=str(tmp_path), include=["ff9mapkit*"])
    assert "ff9mapkit.tests" in found   # the finder sees the dir either way; the RULE decides
    assert _leaked_test_packages(tmp_path) == leaked


def test_built_dists_carry_no_game_derived_entries():
    """Scan any locally built dist archives (ff9mapkit/dist/*). data/provenance/ entries are the CLEAN
    mechanism (copy/insert patches + hashes) and are exempt by path."""
    arcs = glob.glob(str(REPO / "ff9mapkit" / "dist" / "*.whl")) + \
        glob.glob(str(REPO / "ff9mapkit" / "dist" / "*.tar.gz"))
    if not arcs:
        pytest.skip("no built dists present (ff9mapkit/dist/)")
    for a in arcs:
        if a.endswith(".tar.gz"):
            with tarfile.open(a) as t:
                names = t.getnames()
        else:
            with zipfile.ZipFile(a) as z:
                names = z.namelist()
        bad = sorted(n for n in names
                     if "data/provenance/" not in n.replace("\\", "/")
                     and (_flagged(n) or "blank_field" in n or "region_template.bin" in n))
        assert not bad, f"{Path(a).name} packages game-derived entries:\n  " + "\n  ".join(bad)
