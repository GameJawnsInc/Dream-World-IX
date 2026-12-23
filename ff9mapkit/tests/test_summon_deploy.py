"""``summons.deploy`` -- the productized [[summon]] transplant DEPLOY engine (M2).

Two lanes (the suite's game-gated pattern):
  * PURE-LOGIC (always runs) -- the host-.seq splice (hybrid + overlay + calibrate), the HideMeshes clause
    format, the private-ef absent-set + validators, the [[summon]] normalize refusals (DESIGN section 1),
    the [SfxHybrid] rendering, and the _Ledger revert round-trip. No install, no stock bytes.
  * INSTALL-GATED -- the donor .seq drift verify, the DLL string-probe gate, and THE M1b BYTE-IDENTITY
    ACCEPTANCE (DESIGN section 4): the hybrid lane regenerates the LIVE proven deployment byte-for-byte.
    Skips cleanly when the FF9 install / the user's model FBX / the live M1b deployment are absent (the
    fresh-worktree trap -- these tests SKIP, they do not silently pass).
"""
from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

from ff9mapkit import config, sfxplugin
from ff9mapkit.summons import deploy as D

# --- local input paths (the user's own retargeted model + the offline donor state) ---
_MODEL_FBX = Path(r"C:/gd/SCRATCH/summon-transplant/thomas_skinned.fbx")
_TEXTURE = Path(r"C:/gd/SCRATCH/thomas/Thomas_d.png")


def _game():
    try:
        return config.find_game_path()
    except config.ConfigError:
        return None


def _live_m1b(game):
    """The live M1b deployment paths (the byte-identity acceptance target), or None if not deployed."""
    if game is None:
        return None
    live = Path(game) / "FF9CustomMap"
    fbx = live / "StreamingAssets/Assets/Resources/Models/3/6201/6201.fbx"
    seq = live / "StreamingAssets/Data/SpecialEffects/ef084/PlayerSequence.seq"
    return live if (fbx.is_file() and seq.is_file()) else None


def _sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# A realistic synthetic donor .seq (CRLF, one anchor line, surrounded by other ops).
_DONOR_SEQ = (
    "Message: Casting\r\n"
    "LoadSFX: SFX=Foo__Full ; Reflect=True ; UseCamera=True\r\n"
    "WaitSFXLoaded: SFX=Foo__Full\r\n"
    "PlaySFX: SFX=Foo__Full ; Reflect=True\r\n"
    "WaitSFXDone: SFX=Foo__Full\r\n"
    "Turn: back\r\n"
)


# =========================================================================== PURE LOGIC (always runs)

def test_splice_hybrid_patches_only_the_anchor():
    out = D.splice_host_seq(_DONOR_SEQ, ["0033B990", "0x0034BA50"], overlay=False)
    assert "PlaySFX: SFX=Foo__Full ; Reflect=True ; HideMeshes=0x0033B990,0x0034BA50\r\n" in out
    # every OTHER line is untouched (the LoadSFX ; Reflect line, which is NOT the anchor, is preserved)
    assert "LoadSFX: SFX=Foo__Full ; Reflect=True ; UseCamera=True\r\n" in out
    assert out.count("PlaySFX:") == 1
    assert out.count("HideMeshes") == 1


def test_splice_calibrate_is_byte_identical_to_donor():
    assert D.splice_host_seq(_DONOR_SEQ, None, overlay=False) == _DONOR_SEQ
    assert D.splice_host_seq(_DONOR_SEQ, [], overlay=False) == _DONOR_SEQ


def test_splice_overlay_inserts_startthread_before_anchor():
    out = D.splice_host_seq(_DONOR_SEQ, ["0033B990"], private_ef=84, overlay=True)
    lines = out.splitlines()
    st = lines.index("StartThread: Condition=1 == 1 ; Sync=False")
    anchor = next(i for i, l in enumerate(lines) if l.startswith("PlaySFX: SFX=Foo__Full ; Reflect=True ; HideMeshes"))
    assert st < anchor                                            # the thread is BEFORE the anchor
    assert "\tLoadSFX: SFX=84 ; Char=Caster ; UseCamera=False" in lines
    assert "\tPlaySFX: SFX=84 ; SkipSequence=True" in lines
    assert "EndThread" in lines


def test_splice_preserves_line_ending_lf():
    lf = _DONOR_SEQ.replace("\r\n", "\n")
    out = D.splice_host_seq(lf, ["0033B990"], overlay=False)
    assert "PlaySFX: SFX=Foo__Full ; Reflect=True ; HideMeshes=0x0033B990\n" in out
    assert "\r\n" not in out


def test_find_anchor_missing_and_ambiguous():
    with pytest.raises(D.DonorDriftError):
        D.find_anchor("no anchor here\r\nMessage: x\r\n")
    two = ("PlaySFX: SFX=A__Full ; Reflect=True\r\n"
           "PlaySFX: SFX=B__Full ; Reflect=True\r\n")
    with pytest.raises(D.DonorDriftError):
        D.find_anchor(two)                                       # ambiguous -> refuse
    idx, sfx, nl = D.find_anchor(two, sfx_name="B__Full")        # disambiguated
    assert idx == 1 and sfx == "B__Full" and nl == "\r\n"


def test_hide_meshes_arg_format():
    assert D._hide_meshes_arg(None) == ""
    assert D._hide_meshes_arg([]) == ""
    assert D._hide_meshes_arg(["0033B990"]) == " ; HideMeshes=0x0033B990"
    # a 0x prefix on input is stripped, then re-added once
    assert D._hide_meshes_arg(["0x0033B990", "0034BA50"]) == " ; HideMeshes=0x0033B990,0x0034BA50"


def test_derive_summon_name_matches_bench():
    assert D.derive_summon_name(6201, "MON", "B0") == "GEO_MON_B0_M201"
    assert D.derive_summon_name(6000, "MON", "B0") == "GEO_MON_B0_M000"


def test_absent_set_is_the_24_id_census():
    assert len(D.ABSENT_EF_IDS) == 24
    assert 84 in D.ABSENT_EF_IDS and 18 in D.ABSENT_EF_IDS and 488 in D.ABSENT_EF_IDS
    assert 227 not in D.ABSENT_EF_IDS                            # a real donor is never in the pool


@pytest.mark.parametrize("block,needle", [
    ({"lane": "bogus"}, "lane must be one of"),
    ({"donor": 227, "private_ef": 227}, "equals donor"),
    ({"donor": 227, "private_ef": 100}, "not a stock-absent"),
    ({"id": 5999}, "below the mint band"),
    ({"donor": "Bahamut__Full"}, "NUMERIC effect id"),
    ({"hide_meshes": ["zznothex"]}, "not a hex mesh key"),
    ({"staging": "weird"}, "staging must be"),
])
def test_normalize_refusals(block, needle):
    with pytest.raises(D.SummonDeployError) as ei:
        D.normalize_spec(block)
    assert needle in str(ei.value)


def test_validate_private_ef_static_half():
    D.validate_private_ef(84, 227)                               # ok, install-independent
    with pytest.raises(D.SummonDeployError):
        D.validate_private_ef(227, 227)                          # == donor
    with pytest.raises(D.SummonDeployError):
        D.validate_private_ef(999, 227)                          # not absent


def test_normalize_defaults_and_textures_carry():
    spec = D.normalize_spec({"donor": 227, "model": "x.fbx", "textures": ["a.png", "b.png"],
                             "id": 6201, "group": "MON"})
    assert spec["lane"] == "hybrid" and spec["name"] == "GEO_MON_B0_M201"
    assert spec["node_count"] == 93 and spec["hide_mask"] == "0x3"
    assert spec["textures"] == ["a.png", "b.png"]


@pytest.mark.parametrize("given,want", [
    (3, "0x3"), (0, "0x0"), (12, "0xc"), (255, "0xff"),
    ("0x3", "0x3"), ("0Xc", "0Xc"), ("0xFF", "0xFF"),
])
def test_hide_mask_accepts_int_and_hex_string(given, want):
    """REGRESSION (Finding 2): a TOML int must render to the '0x...' form the engine's LoadHex parser
    expects (str()-ing the int alone would arm e.g. HideMask=12 which LoadHex reads AS HEX = 18); a
    '0x...' string is kept as given."""
    spec = D.normalize_spec({"donor": 227, "hide_mask": given})
    assert spec["hide_mask"] == want


@pytest.mark.parametrize("bad", ["12", "3", "not-hex", "0xZZ", "", "0x"])
def test_hide_mask_bare_or_non_hex_string_is_refused(bad):
    """A bare decimal-looking string (no '0x') is exactly the shape that silently mis-arms the mask
    (LoadHex would parse "12" as hex 0x12 = 18) -- refuse it with a clear message instead of guessing."""
    with pytest.raises(D.SummonDeployError) as ei:
        D.normalize_spec({"donor": 227, "hide_mask": bad})
    assert "hide_mask" in str(ei.value)


def test_hide_mask_rejects_bool():
    with pytest.raises(D.SummonDeployError):
        D.normalize_spec({"donor": 227, "hide_mask": True})


def test_sfxhybrid_block_matches_the_acceptance():
    spec = D.normalize_spec({"donor": 227, "id": 6201, "name": "GEO_MON_B0_M201",
                             "private_ef": 84, "node_count": 93, "hide_mask": "0x3"})
    up = D.sfxhybrid_updates(spec, log=True)
    assert up == {"Enabled": "1", "EffectId": "227", "ModelPath": "GEO_MON_B0_M201",
                  "HideNative": "1", "HideMask": "0x3", "NodeCount": "93",
                  "ApplyColumnScale": "0", "Log": "1"}
    block = D.render_sfxhybrid_block(spec, log=True)
    assert block.startswith("[SfxHybrid]\n")
    for line in ("Enabled = 1", "EffectId = 227", "ModelPath = GEO_MON_B0_M201", "HideMask = 0x3"):
        assert line in block


def test_arm_updates_apply_via_coop_writer():
    """The arm step's section text (pure): applying sfxhybrid_updates to a fresh ini via the coop writer
    yields the exact [SfxHybrid] block -- no install, no DLL (that half is the gate, tested game-side)."""
    from ff9mapkit import coop
    spec = D.normalize_spec({"donor": 227, "id": 6201, "name": "GEO_MON_B0_M201", "private_ef": 84})
    text = "[SfxProbe]\nEnabled = 0\n"
    new = coop.update_ini_section(text, "SfxHybrid", D.sfxhybrid_updates(spec, log=False))
    assert "[SfxHybrid]" in new and "EffectId = 227" in new and "ModelPath = GEO_MON_B0_M201" in new
    assert "[SfxProbe]" in new                                   # the other section survives


def test_lint_emits_model_and_vfx1_reminder():
    probs = D.lint_spec({"donor": 227, "private_ef": 84})
    assert any("needs a" in p and "model" in p for p in probs)
    assert any("vfx1 = 84 and vfx2 = 84" in p for p in probs)
    short = D.cast_reminder({"private_ef": 84, "short_sequence": "b.seq"})
    assert "vfx1 = 84" in short and "vfx2" not in short          # the short cast owns vfx2


def test_ledger_revert_round_trip(tmp_path):
    """The _Ledger writes files + a DictionaryPatch line and renders a stdlib-only revert script that
    removes newly-created files + drops the line (the tools/deploy_field.py revert convention)."""
    ledger = D._Ledger(tmp_path / ".bak")
    f = tmp_path / "sub" / "a.txt"
    ledger.write_bytes(f, b"hello")
    dp = tmp_path / "DictionaryPatch.txt"
    assert ledger.append_dict_line(dp, "3DModel 6201 GEO_MON_B0_M201") is True
    assert ledger.append_dict_line(dp, "3DModel 6201 GEO_MON_B0_M201") is False   # idempotent
    rev = ledger.write_revert_script(tmp_path / ".rev", "6201")
    assert f.exists() and "3DModel 6201 GEO_MON_B0_M201" in dp.read_text()
    rc = subprocess.run([sys.executable, str(rev)], capture_output=True, text=True)
    assert rc.returncode == 0, rc.stderr
    assert not f.exists()                                        # newly-created file removed
    assert "3DModel 6201 GEO_MON_B0_M201" not in dp.read_text() # line dropped


def test_one_deploy_backs_up_the_full_and_the_short_cast_sequence_apart(tmp_path):
    """A BACKUP IS NEVER OVERWRITTEN.  A summon with a short cast writes ``PlayerSequence.seq`` into
    TWO effect folders through one ledger.  Backups were named by base name and a one-second stamp,
    so on a REDEPLOY (both files already there) the second backup replaced the first, and the revert
    then put the short cast's old sequence into the full cast's folder.  No clock is involved: the
    two writes share the ledger's one stamp by construction."""
    full = tmp_path / "mod" / "ef900" / D.HOST_SEQ_NAME
    short = tmp_path / "mod" / "ef901" / D.HOST_SEQ_NAME
    for p, old in ((full, b"FULL-OLD"), (short, b"SHORT-OLD")):
        p.parent.mkdir(parents=True)
        p.write_bytes(old)
    ledger = D._Ledger(tmp_path / ".bak")
    ledger.write_bytes(full, b"FULL-NEW")
    ledger.write_bytes(short, b"SHORT-NEW")
    (_d1, b1), (_d2, b2) = ledger.files
    assert b1 != b2, "two backups, one file name"
    assert Path(b1).read_bytes() == b"FULL-OLD" and Path(b2).read_bytes() == b"SHORT-OLD"

    rev = ledger.write_revert_script(tmp_path / ".rev", "6201")
    rc = subprocess.run([sys.executable, str(rev)], capture_output=True, text=True)
    assert rc.returncode == 0, rc.stderr
    assert (full.read_bytes(), short.read_bytes()) == (b"FULL-OLD", b"SHORT-OLD")


def test_a_second_deploy_in_the_same_second_keeps_the_first_deploys_backup(tmp_path):
    """...and the clock's way to the same name: two ledgers on one backup dir inside a second.  The
    stamp is set equal rather than patching the clock, which would be process-wide."""
    f = tmp_path / "mod" / "ef900" / D.HOST_SEQ_NAME
    f.parent.mkdir(parents=True)
    f.write_bytes(b"ORIGINAL")
    first = D._Ledger(tmp_path / ".bak")
    first.write_bytes(f, b"FIRST DEPLOY")
    second = D._Ledger(tmp_path / ".bak")
    second.stamp = first.stamp
    second.write_bytes(f, b"SECOND DEPLOY")
    assert first.files[0][1] != second.files[0][1]
    assert Path(first.files[0][1]).read_bytes() == b"ORIGINAL"
    assert Path(second.files[0][1]).read_bytes() == b"FIRST DEPLOY"


def _fake_install(tmp_path, plugins, *, engine=True) -> Path:
    """A synthetic offline 'install': the s58 engine marker (unless ``engine=False``), the given
    ``{arch: bytes}`` stand-ins for FF9SpecialEffectPlugin.dll, and a throwaway Memoria.ini. Never the
    real install -- the pinned hashes are swapped onto these stubs via :func:`_pin`, never matched for real."""
    game = tmp_path / "game"
    game.mkdir()
    if engine:
        dll = game / "x64" / "FF9_Data" / "Managed" / "Assembly-CSharp.dll"
        dll.parent.mkdir(parents=True)
        dll.write_bytes(b"...SfxHybridDrive...")
    for arch, data in plugins.items():
        p = game / arch / "FF9_Data" / "Plugins" / sfxplugin.PLUGIN_NAME
        p.parent.mkdir(parents=True)
        p.write_bytes(data)
    (game / "Memoria.ini").write_text("[Other]\nFoo = 1\n", encoding="utf-8")
    return game


def _pin(monkeypatch, **arch_bytes):
    """THE SEAM: add the given stub bytes to the one pin table as builds of their arch. monkeypatch swaps
    the kit module's own NAME (deploy reads ``sfxplugin.PINNED_BUILDS`` at call time), undone after the test."""
    builds = dict(sfxplugin.PINNED_BUILDS)
    for arch, data in arch_bytes.items():
        builds[hashlib.sha256(data).hexdigest()] = {"arch": arch}
    monkeypatch.setattr(sfxplugin, "PINNED_BUILDS", builds)


_ARM_SPEC = {"donor": 227, "id": 6201, "name": "GEO_MON_B0_M201", "private_ef": 84}


def _tree(game) -> dict:
    return {p.relative_to(game).as_posix(): p.read_bytes() for p in sorted(game.rglob("*")) if p.is_file()}


def test_arm_refuses_an_unknown_plugin_build_before_touching_the_ini(tmp_path):
    """THE PLUGIN IDENTITY GATE: the s58 drive reads FF9SpecialEffectPlugin.dll's memory at hard-coded RVAs
    and WRITES the hide mask through a pointer read there, so on any build but the one the RVAs came from
    it writes to an arbitrary address. The arm step must refuse such an install -- before the ini is read,
    backed up or written -- and the message must say WHY and WHAT it found."""
    stub = b"SOME-OTHER-PLUGIN-BUILD"
    game = _fake_install(tmp_path, {"x64": stub})
    before = _tree(game)
    with pytest.raises(D.SummonDeployError) as ei:
        D.arm_sfxhybrid(game, D.normalize_spec(_ARM_SPEC), out=lambda *a, **k: None)
    msg = str(ei.value)
    assert "FF9SpecialEffectPlugin.dll" in msg and "fixed offsets" in msg       # why
    assert f"x64 sha256 {hashlib.sha256(stub).hexdigest()}" in msg              # what it found
    assert next(iter(sfxplugin.pinned_for("x64")))[:16] in msg                  # what it wanted
    assert "GOG" in msg and 'lane = "overlay"' in msg                           # what to do instead
    assert _tree(game) == before                                                # no ini write, no backup


def test_refused_arm_deploy_stages_nothing(tmp_path):
    """``deploy(arm=True)`` stages the mint + host .seq BEFORE the arm step, so a refusal raised only at the
    ini write would leave a half-deploy with no revert script. The preflight refuses first: the mod folder
    stays empty and the install is untouched."""
    game = _fake_install(tmp_path, {"x64": b"SOME-OTHER-PLUGIN-BUILD"})
    donor = 501                                                    # NOT in EXPECTED_DONOR_SEQ_SHA
    seq_dir = game / "StreamingAssets" / "Data" / "SpecialEffects" / f"ef{donor:03d}"
    seq_dir.mkdir(parents=True)
    (seq_dir / "PlayerSequence.seq").write_text(_DONOR_SEQ, encoding="utf-8")
    before = _tree(game)
    mod = tmp_path / "mod"
    fbx = tmp_path / "m.fbx"
    fbx.write_bytes(b"FAKE-FBX-BYTES")
    block = {"donor": donor, "model": str(fbx), "id": 6202, "private_ef": 84, "lane": "hybrid"}
    with pytest.raises(D.SummonDeployError, match="different build"):
        D.deploy(block, game=str(game), mod_root=str(mod), arm=True, out=lambda *a, **k: None)
    assert not mod.exists() or not any(mod.rglob("*"))
    assert _tree(game) == before


def test_arm_refuses_when_any_present_arch_is_unknown(tmp_path, monkeypatch):
    """The launcher picks the arch, not the kit -- a pinned x64 beside an unknown x86 is still refused,
    and the refusal names only the arch that is wrong."""
    good, bad = b"PINNED-X64", b"UNKNOWN-X86"
    game = _fake_install(tmp_path, {"x64": good, "x86": bad})
    _pin(monkeypatch, x64=good)
    with pytest.raises(D.SummonDeployError) as ei:
        D.arm_sfxhybrid(game, D.normalize_spec(_ARM_SPEC), out=lambda *a, **k: None)
    assert "x86 sha256" in str(ei.value) and "x64 sha256" not in str(ei.value)


def test_arm_refuses_a_pinned_build_under_the_wrong_arch(tmp_path, monkeypatch):
    """A hash in the table is not enough: its offsets are for ONE arch, so a pinned x86 build sitting in
    the x64 folder is refused like any unknown build."""
    x86 = b"PINNED-X86"
    game = _fake_install(tmp_path, {"x64": x86})
    _pin(monkeypatch, x86=x86)
    with pytest.raises(D.SummonDeployError, match="x64 sha256"):
        D.arm_sfxhybrid(game, D.normalize_spec(_ARM_SPEC), out=lambda *a, **k: None)


def test_arm_refuses_an_install_with_no_plugin(tmp_path):
    """No plugin under either arch = nothing to verify the offsets against -> refused, not waved through."""
    game = _fake_install(tmp_path, {})
    with pytest.raises(D.SummonDeployError, match="no FF9SpecialEffectPlugin.dll"):
        D.arm_sfxhybrid(game, D.normalize_spec(_ARM_SPEC), out=lambda *a, **k: None)


def test_arm_accepts_the_pinned_build(tmp_path, monkeypatch):
    """The positive half of the seam (so the refusals above are not a gate that cannot pass): with the
    stubs pinned, both arches present, the same call arms [SfxHybrid] and backs the ini up."""
    x64, x86 = b"PINNED-X64", b"PINNED-X86"
    game = _fake_install(tmp_path, {"x64": x64, "x86": x86})
    _pin(monkeypatch, x64=x64, x86=x86)
    assert D.sfx_plugin_refusal(game) is None
    backup = D.arm_sfxhybrid(game, D.normalize_spec(_ARM_SPEC), out=lambda *a, **k: None)
    assert "[SfxHybrid]" in (game / "Memoria.ini").read_text(encoding="utf-8")
    assert Path(backup).is_file()


def test_plugin_pins_match_the_engine_patches():
    """ONE pin table (``ff9mapkit/sfxplugin.py``, which the headless host also loads) and the engine's C#
    constants describe the same build and the same layout: the s152 PE pins (Machine/TimeDateStamp/
    SizeOfImage + the sha256 its header cites), the s58 drive's four offsets, and the s53 probe's summon
    and GTE-camera RVAs. A re-pin or re-measure of any one side alone fails here. Reads the patch stack,
    never the install."""
    import re
    stack = Path(__file__).resolve().parents[2] / "memoria-patches"
    if not stack.is_dir():
        pytest.skip("memoria-patches/ not beside this checkout")
    s152 = (stack / "s152-sfx-plugin-identity-gate.patch").read_text(encoding="utf-8")
    s58 = (stack / "s58-sfx-hybrid-drive.patch").read_text(encoding="utf-8")
    s53 = (stack / "s53-sfx-model-census.patch").read_text(encoding="utf-8")

    def pe(name):
        m = re.search(rf"^\+\s*private const UInt\d+ {name} = (0x[0-9A-Fa-f]+)u?;", s152, re.M)
        assert m, f"{name} not found in s152"
        return int(m.group(1), 16)

    def split(text, name, arch):
        m = re.search(rf"^\+.*\b{name} = Arch64 \? (0x[0-9A-Fa-f]+)L? : (0x[0-9A-Fa-f]+)L?;", text, re.M)
        assert m, f"{name} not found"
        return int(m.group(1 if arch == "x64" else 2), 16)

    def const64(name):
        m = re.search(rf"^\+.*\bconst Int64 {name} = (0x[0-9A-Fa-f]+)L;", s53, re.M)
        assert m, f"{name} not found in s53"
        return int(m.group(1), 16)

    for arch in ("x64", "x86"):
        pins = sfxplugin.pinned_for(arch)
        assert len(pins) == 1, f"one {arch} build -- s152 pins exactly one per arch; extend both together"
        (sha, pin), = pins.items()
        tag = arch.upper()
        assert (pe(f"{tag}Machine"), pe(f"{tag}TimeDateStamp"), pe(f"{tag}SizeOfImage")) == \
            (pin["machine"], pin["stamp"], pin["size_of_image"]), arch
        assert sha[:16] in s152, f"s152's header cites a different {arch} sha256"
        for name, key in (("SummonRecRva", "summon_rec"), ("SummonActiveOff", "summon_active"),
                          ("DataBonesOff", "data_bones"), ("DataHideMaskOff", "data_hide_mask")):
            assert split(s58, name, arch) == pin[key], (arch, "s58", name)
        for name, key in (("SummonRecRva", "summon_rec"), ("SummonActiveOff", "summon_active"),
                          ("DataBonesOff", "data_bones")):
            assert split(s53, name, arch) == pin[key], (arch, "s53", name)
    x64 = next(iter(sfxplugin.pinned_for("x64").values()))
    for name, key in (("CamMatrixRva", "view_matrix"), ("OfxRva", "gte_ofx"), ("OfyRva", "gte_ofy"),
                      ("HRva", "gte_h")):
        assert const64(name) == x64[key], ("s53", name)
    # the headless host's prop reads (viewing plan R5) walk the same eff-slot array the in-game census does
    host = x64["host"]
    for name, key in (("EffArrRva", "effarr"), ("EffStride", "eff_stride"), ("EffActiveOff", "eff_active"),
                      ("EffShadeOff", "eff_shade"), ("EffDrawOffOff", "eff_drawoff"),
                      ("EffSliceOff", "eff_slice")):
        assert split(s53, name, "x64") == host[key], ("s53", name)
    assert host["effarr"] + host["eff_count"] * host["eff_stride"] == x64["summon_rec"], \
        "the eff-slot array ends where the summon record starts"
    m = re.search(r"^\+.*\bPsxCtxPtrRva = (0x[0-9A-Fa-f]+)L;.*PsxCtx\[\+0x14\]", s53, re.M)
    assert m and int(m.group(1), 16) == host["psxctx"] and host["psxctx_view"] == 0x14


def test_hybrid_deploy_revert_restores_the_armed_ini(tmp_path, monkeypatch):
    """REGRESSION (arm/revert wiring): a hybrid ``deploy(..., arm=True)`` must produce a revert script that
    actually undoes the ``[SfxHybrid]`` Memoria.ini arm, not just the mint + host .seq -- previously
    ``_Ledger.record_ini`` was dead code (defined, never called anywhere), so an armed deploy's revert
    script's ini-restore/neutralize branch never ran and the arm silently survived a 'revert'. Exercises
    the real ``deploy()`` + ``arm_sfxhybrid()`` + revert-script path against a synthetic offline 'install'
    (a stub Assembly-CSharp.dll carrying the SfxHybridDrive marker so ``probe_hybrid_engine`` passes, a
    fake donor .seq, and a throwaway Memoria.ini) -- no real FF9 install needed, so this ALWAYS runs."""
    game = tmp_path / "game"
    dll = game / "x64" / "FF9_Data" / "Managed" / "Assembly-CSharp.dll"
    dll.parent.mkdir(parents=True)
    dll.write_bytes(b"...SfxHybridDrive...")                       # satisfies probe_hybrid_engine
    plugin = game / "x64" / "FF9_Data" / "Plugins" / sfxplugin.PLUGIN_NAME
    plugin.parent.mkdir(parents=True)
    plugin.write_bytes(b"STUB-PLUGIN")
    _pin(monkeypatch, x64=b"STUB-PLUGIN")                          # satisfies sfx_plugin_refusal
    ini = game / "Memoria.ini"
    original = "[Other]\nFoo = 1\n"
    ini.write_text(original, encoding="utf-8")
    donor = 500                                                    # NOT in EXPECTED_DONOR_SEQ_SHA -> no drift guard
    seq_dir = game / "StreamingAssets" / "Data" / "SpecialEffects" / f"ef{donor:03d}"
    seq_dir.mkdir(parents=True)
    (seq_dir / "PlayerSequence.seq").write_text(_DONOR_SEQ, encoding="utf-8")

    mod = tmp_path / "mod"
    fbx = tmp_path / "m.fbx"
    fbx.write_bytes(b"FAKE-FBX-BYTES")
    block = {"donor": donor, "model": str(fbx), "id": 6201, "private_ef": 84, "lane": "hybrid"}
    res = D.deploy(block, game=str(game), mod_root=str(mod), arm=True, out=lambda *a, **k: None)

    assert res["armed"] is True
    armed_text = ini.read_text(encoding="utf-8")
    assert armed_text != original and "[SfxHybrid]" in armed_text     # the ini really was mutated

    rc = subprocess.run([sys.executable, res["revert_script"]], capture_output=True, text=True)
    assert rc.returncode == 0, rc.stderr
    assert ini.read_text(encoding="utf-8") == original                # THE FIX: the arm is actually undone


def test_no_short_hybrid_deploy_byte_identity_over_every_artifact(tmp_path):
    """MUST-FIX 4 (hybrid lane, review 2026-07-24): the earlier regression guard covered ONE file on the
    overlay lane only. Hash EVERY artifact this no-short HYBRID emit's own ledger reports -- the mint FBX
    and the donor-splice output -- against a synthetic offline 'install' (donor 502, unregistered in
    EXPECTED_DONOR_SEQ_SHA so no drift guard fires; no real FF9 install needed, so this ALWAYS runs)."""
    game = tmp_path / "game"
    donor = 502
    seq_dir = game / "StreamingAssets" / "Data" / "SpecialEffects" / f"ef{donor:03d}"
    seq_dir.mkdir(parents=True)
    (seq_dir / "PlayerSequence.seq").write_bytes(_DONOR_SEQ.encode("utf-8"))

    mod = tmp_path / "mod"
    fbx = tmp_path / "m.fbx"
    fbx.write_bytes(b"FAKE-FBX-BYTES-HYBRID-REGRESSION")
    block = {"donor": donor, "model": str(fbx), "id": 6203, "private_ef": 84, "lane": "hybrid"}
    res = D.emit_hybrid(block, mod, str(game))

    assert "short" not in res
    assert res["artifacts"]
    for artifact in res["artifacts"]:
        assert Path(artifact).is_file(), artifact

    fbx_p = Path(res["mint"]["fbx_dest"])
    assert fbx_p.read_bytes() == b"FAKE-FBX-BYTES-HYBRID-REGRESSION"
    assert hashlib.sha256(fbx_p.read_bytes()).hexdigest() == res["mint"]["fbx_sha256"]

    seq_p = Path(res["seq"]["seq_dest"])
    assert seq_p.read_bytes() == _DONOR_SEQ.encode("utf-8")            # unmodified: no hide_meshes given
    assert hashlib.sha256(seq_p.read_bytes()).hexdigest() == res["seq"]["seq_sha256"]

    assert not (mod / "StreamingAssets" / "Data" / "Characters" / "Abilities" /
               "AbilityFeatures.txt").exists()
    assert not (mod / "StreamingAssets" / "Data" / "SpecialEffects" / "ef085").exists()


def test_overlay_manifest_shape():
    spec = D.normalize_spec({"donor": 227, "id": 6201, "name": "GEO_MON_B0_M201", "private_ef": 84})
    man = D._sfxmodel_manifest(spec, [0, 1])
    assert man["FBX"][0]["Path"] == "GEO_MON_B0_M201"           # bare GEO name (Hop 4/5)
    assert man["FBX"][0]["Animations"] == [{"Path": "Animations/6201/0"}, {"Path": "Animations/6201/1"}]
    assert D._sfxmodel_manifest(spec, [])["FBX"][0].get("Animations") is None
    # the default hold keeps the (0,180,180) baseline: the engine writes eulerAngles raw every frame, so a
    # zero rotation shows the model upside down
    (rot,) = man["FBX"][0]["Rotation"]
    assert [rot[k + a] for k in ("Origin", "Destination") for a in "XYZ"] == ["0", "180", "180"] * 2


def test_cli_block_builder_resolves_a_name_donor(tmp_path):
    """REGRESSION (Finding 1): summon-deploy/-import are the ONLY deploy path, and deploy.normalize_spec
    takes a NUMERIC donor -- so the shared CLI block builder must resolve a DOCUMENTED name donor
    (`donor = "Bahamut__Full"`, which build/lint accept) to its id before handing the block to
    deploy.deploy()/stage_import(); otherwise a lint-clean block dies at deploy. _summon_block_from_args
    (shared by both verbs, covering the --from-toml path a name arrives through) resolves it."""
    import argparse

    from ff9mapkit import cli
    toml = tmp_path / "s.toml"
    toml.write_text('[[summon]]\ndonor = "Bahamut__Full"\nmodel = "x.fbx"\n', encoding="utf-8")
    block = cli._summon_block_from_args(argparse.Namespace(from_toml=str(toml)))
    assert block["donor"] == 227                                 # name -> numeric id
    D.normalize_spec(block)                                      # the deploy engine now ACCEPTS it (no raise)


def test_cli_block_builder_unknown_name_is_a_clean_exit(tmp_path):
    """An unknown donor name surfaces as a clean SystemExit (CLI-style), not an uncaught traceback."""
    import argparse

    from ff9mapkit import cli
    toml = tmp_path / "s.toml"
    toml.write_text('[[summon]]\ndonor = "NotASummon"\nmodel = "x.fbx"\n', encoding="utf-8")
    with pytest.raises(SystemExit):
        cli._summon_block_from_args(argparse.Namespace(from_toml=str(toml)))


# =========================================================================== INSTALL-GATED

@pytest.mark.skipif(_game() is None, reason="no FF9 install resolvable")
def test_fetch_donor_seq_drift_verify():
    game = _game()
    if not D.donor_seq_path(game, 227).is_file():
        pytest.skip("donor ef227/PlayerSequence.seq not loose in this install")
    text = D.fetch_donor_seq(game, 227)                         # passes the drift guard
    idx, sfx, nl = D.find_anchor(text)
    assert sfx == "Bahamut__Full" and nl == "\r\n"


@pytest.mark.skipif(_game() is None, reason="no FF9 install resolvable")
def test_probe_hybrid_engine_gate():
    game = _game()
    dll = Path(game) / "x64/FF9_Data/Managed/Assembly-CSharp.dll"
    if not dll.is_file():
        pytest.skip("no deployed Assembly-CSharp.dll")
    # the result is a real fact about THIS install's engine; assert the probe agrees with the raw bytes
    assert D.probe_hybrid_engine(game) == (b"SfxHybridDrive" in dll.read_bytes())


@pytest.mark.skipif(
    _game() is None or _live_m1b(_game()) is None or not _MODEL_FBX.is_file() or not _TEXTURE.is_file(),
    reason="needs the FF9 install, the live M1b deployment, and the user's model FBX + texture")
def test_m1b_byte_identity_acceptance(tmp_path):
    """DESIGN section 4: the productized HYBRID lane regenerates the 5 live M1b artifacts byte-for-byte,
    and emits NONE of the overlay residue."""
    game = _game()
    live = _live_m1b(game)
    mod = tmp_path / "FF9CustomMap"
    block = {
        "donor": 227, "model": str(_MODEL_FBX), "textures": [str(_TEXTURE)],
        "lane": "hybrid", "id": 6201, "name": "GEO_MON_B0_M201", "group": "MON",
        "private_ef": 84, "node_count": 93, "hide_mask": "0x3",
        "hide_meshes": ["0033B990", "0033B9D0", "0035BAD0", "0035BA90",
                        "0034BA10", "0034BA50", "0097BD02"],
    }
    res = D.emit_hybrid(D.normalize_spec(block), mod, game, work_dir=tmp_path)

    m = mod / "StreamingAssets/Assets/Resources/Models/3/6201"
    lm = live / "StreamingAssets/Assets/Resources/Models/3/6201"
    # 1 + 2: the user's own model + texture, byte-identical to the live deploy
    assert _sha(m / "6201.fbx") == _sha(lm / "6201.fbx")
    assert _sha(m / "Thomas_d.png") == _sha(lm / "Thomas_d.png")
    # 3: the DictionaryPatch line
    assert "3DModel 6201 GEO_MON_B0_M201" in (mod / "DictionaryPatch.txt").read_text().splitlines()
    # 4: the host .seq, BYTE-IDENTICAL to the live proven ef084/PlayerSequence.seq
    staged_seq = (mod / "StreamingAssets/Data/SpecialEffects/ef084/PlayerSequence.seq").read_bytes()
    live_seq = (live / "StreamingAssets/Data/SpecialEffects/ef084/PlayerSequence.seq").read_bytes()
    assert staged_seq == live_seq
    # 5: the staged [SfxHybrid] arm block matches the live section (modulo Log)
    for line in ("EffectId = 227", "ModelPath = GEO_MON_B0_M201", "HideMask = 0x3", "NodeCount = 93"):
        assert line in res["arm_manifest"]

    # EXCLUSIONS (DESIGN section 4): the clean hybrid lane emits NO overlay residue
    ef084 = mod / "StreamingAssets/Data/SpecialEffects/ef084"
    assert not (ef084 / "FileList.txt").exists()
    assert not list(ef084.glob("*.sfxmodel"))
    assert not (mod / "StreamingAssets/Assets/Resources/Models/3/6200").exists()


def test_revert_script_survives_hostile_plan_values(tmp_path):
    """The reverttmpl hardening class (44fcf794): a plan value containing triple quotes or
    backslash-quote soup must not break out of the generated revert script's code. (Windows
    can't create such paths, so the hostile value is injected at the plan seam directly --
    the TEMPLATE's codegen is what's under test.)"""
    import json as _json
    from ff9mapkit.summons.deploy import _Ledger

    led = _Ledger(tmp_path / "bk")
    hostile = r'C:\evil """ dir \" x\victim.txt'
    led.files.append((hostile, None))
    script_path = led.write_revert_script(tmp_path, "hostile")
    src = script_path.read_text(encoding="utf-8")
    compile(src, str(script_path), "exec")  # must be valid Python despite the hostile value
    # the injected literal is a single-line repr'd str; eval just that literal and round-trip it
    line = src.split("PLAN = json.loads(", 1)[1].splitlines()[0]
    plan = _json.loads(eval(line[: line.rindex(")")]))
    assert hostile in [f for f, _ in plan["files"]]


def test_a_glb_model_in_a_summon_block_is_converted_not_shipped_as_fbx(tmp_path, monkeypatch):
    """summon-deploy copied `model` byte for byte to <id>.fbx, so tutorial 11's `model = "x.glb"` shipped glTF
    bytes under an .fbx name. deploy() now hands a glTF to stage_import (the conversion summon-import runs),
    arm included, and the byte-copy step refuses one that slips past."""
    import pytest
    from ff9mapkit.summons import deploy as SD
    seen = {}

    def _stage_import(model, block, **k):
        seen.update(model=model, arm=k.get("arm"))
        return {"armed": True}
    monkeypatch.setattr(SD, "stage_import", _stage_import)
    SD.deploy({"donor": 227, "model": "thomas_skinned.glb"}, arm=True, out=lambda *_: None)
    assert seen == {"model": "thomas_skinned.glb", "arm": True}
    glb = tmp_path / "m.glb"
    glb.write_bytes(b"glTF")
    with pytest.raises(SD.SummonDeployError, match="glTF"):
        SD._stage_model({"model": str(glb), "id": 6000, "name": None}, tmp_path, None)


def test_an_effect_number_is_read_from_the_install_into_the_local_folder(tmp_path, monkeypatch):
    """Tutorial 11 step 1 told the user to copy ef227.bytes out of the install, but it is a TextAsset inside
    resources.assets -- there is no file. A bare number now reads it, once, into the local-only folder (where
    the overlay lane looks for its donor too)."""
    import pytest
    from ff9mapkit.summons import export as SX
    monkeypatch.setattr(SX, "DEFAULT_OUT_DIR", tmp_path / "local")
    calls = []

    def _reader(ef, game=None):
        calls.append(ef)
        return b"EFBYTES", "resources.assets"
    p = SX.resolve_ef("227", reader=_reader)
    assert p == tmp_path / "local" / "ef227.bytes" and p.read_bytes() == b"EFBYTES"
    assert SX.resolve_ef("ef227", reader=_reader) == p and calls == [227], "read once, then the local copy"
    own = tmp_path / "mine.bytes"
    own.write_bytes(b"x")
    assert SX.resolve_ef(str(own), reader=_reader) == own, "a real file is taken as given"
    with pytest.raises(FileNotFoundError):
        SX.resolve_ef(str(tmp_path / "nope" / "ef227.bytes"), reader=_reader)


def test_the_summon_folder_is_per_user_unless_named_or_already_there(tmp_path):
    """The summon folder was hard-coded to the developer's C:/gd/SCRATCH/summon-transplant, so every user's
    export, dry-run mirror and staging root created C:\\gd at their drive root. Now: the env var wins; the
    old folder is honoured only when it already EXISTS (its staged revert chains live there); otherwise the
    per-user folder. All three arms through seams -- nothing real is read, nothing is created."""
    from ff9mapkit.summons import export as SX
    legacy = tmp_path / "old-scratch"
    user = lambda sub: tmp_path / "user" / sub                                  # noqa: E731
    assert SX.resolve_out_dir({}, legacy=legacy, user_dir=user) == tmp_path / "user" / "summons"
    assert not legacy.exists() and not (tmp_path / "user").exists(), "resolving must create nothing"
    legacy.mkdir()
    assert SX.resolve_out_dir({}, legacy=legacy, user_dir=user) == legacy, "an existing old folder keeps working"
    named = tmp_path / "mine"
    assert SX.resolve_out_dir({SX.SUMMON_DIR_ENV: str(named)}, legacy=legacy, user_dir=user) == named
    assert SX.resolve_out_dir({SX.SUMMON_DIR_ENV: "  "}, legacy=legacy, user_dir=user) == legacy, "blank = unset"
    # the per-user default is a location the local-only guard accepts
    SX.assert_local_only(tmp_path / "user" / "summons" / "x.glb", game=tmp_path / "game")


def test_the_suite_pins_the_summon_folder():
    """THE SEAM: the root conftest pins FF9MAPKIT_SUMMON_DIR before the summon package imports, so the
    folder every summon test writes through is a tmp dir -- never the per-user folder, never the developer's
    SCRATCH tree. Breaks loudly if the pin stops landing (a test then writes somebody's real folder)."""
    import os
    from ff9mapkit import provision
    from ff9mapkit.summons import export as SX, rescore, reskin
    pinned = Path(os.environ[SX.SUMMON_DIR_ENV])
    assert SX.DEFAULT_OUT_DIR == pinned
    assert rescore.STAGING_BASE.parent == pinned and reskin.STAGING_BASE.parent == pinned
    assert pinned not in (SX.LEGACY_OUT_DIR, provision._user_dir("summons"))


# ------------------------------------------------- the ini goes back by section, and undo reaches the start

_INI_CASES = {
    "no section": "[Other]\nFoo = 1\n",
    "at the end": "[Other]\nFoo = 1\n\n[SfxHybrid]\nEnabled = 0\n",
    "in the middle, few keys": "[SfxHybrid]\n; mine\nEnabled = 0\n\n; about Other\n[Other]\nFoo = 1\n",
    "twice": "[SfxHybrid]\nEnabled = 0\n[Other]\nFoo = 1\n[SfxHybrid]\nLog = 0\n",
}


@pytest.mark.parametrize("nl", ["\n", "\r\n"], ids=["LF", "CRLF"])
@pytest.mark.parametrize("case", list(_INI_CASES))
def test_only_the_sfxhybrid_section_goes_back(case, nl):
    from ff9mapkit import coop
    sec = D.SFXHYBRID_SECTION
    before = _INI_CASES[case].replace("\n", nl)
    armed = coop.update_ini_section(before, sec, D.sfxhybrid_updates(D.normalize_spec(_ARM_SPEC)))
    assert armed != before
    blocks = D.ini_section_blocks(before, sec)
    assert D.restore_ini_section(armed, sec, blocks) == before
    edited = armed.replace("Foo = 1", "Foo = 2")
    assert D.restore_ini_section(edited, sec, blocks) == before.replace("Foo = 1", "Foo = 2")


def test_the_ini_restore_keeps_what_was_added_after_the_section():
    from ff9mapkit import coop
    sec, before = D.SFXHYBRID_SECTION, "[Other]\nFoo = 1\n"
    armed = coop.update_ini_section(before, sec, D.sfxhybrid_updates(D.normalize_spec(_ARM_SPEC)))
    back = D.restore_ini_section(armed + "\n\n; a new one\n[New]\nA = 1\n", sec, [])
    assert sec not in back and back.startswith(before) and back.endswith("; a new one\n[New]\nA = 1\n")
    # the section deleted by hand after arming: nothing to remove, and an older one comes back
    assert D.restore_ini_section(before, sec, []) == before
    assert D.restore_ini_section(before, sec, [["[SfxHybrid]", "Enabled = 0"]]) == \
        before + "\n[SfxHybrid]\nEnabled = 0"


def _hybrid_install(tmp_path, monkeypatch, ini: bytes) -> Path:
    game = _fake_install(tmp_path, {"x64": b"STUB-PLUGIN"})
    _pin(monkeypatch, x64=b"STUB-PLUGIN")
    (game / "Memoria.ini").write_bytes(ini)
    seq = game / "StreamingAssets" / "Data" / "SpecialEffects" / "ef500" / "PlayerSequence.seq"
    seq.parent.mkdir(parents=True)
    seq.write_text(_DONOR_SEQ, encoding="utf-8")
    return game


def _deploy_hybrid(tmp_path, game, model: bytes, **k) -> str:
    fbx = tmp_path / "m.fbx"
    fbx.write_bytes(model)
    arm = k.pop("arm", False)
    block = {"donor": 500, "model": str(fbx), "id": 6201, "private_ef": 84, "lane": "hybrid", **k}
    return D.deploy(block, game=str(game), mod_root=str(tmp_path / "mod"), arm=arm,
                    out=lambda *a, **kw: None)["revert_script"]


def _run(script):
    rc = subprocess.run([sys.executable, str(script)], capture_output=True, text=True)
    assert rc.returncode == 0, rc.stderr


def _mod_files(tmp_path) -> dict:
    mod = tmp_path / "mod"
    return {p.relative_to(mod).as_posix(): p.read_bytes() for p in mod.rglob("*")
            if p.is_file() and not p.relative_to(mod).parts[0].startswith(".") and p.suffix != ".lock"}


def test_a_revert_keeps_the_other_ini_settings_changed_since_arming(tmp_path, monkeypatch):
    """The whole ini used to be copied back, so any setting changed after arming was lost. CRLF and a byte
    that is not UTF-8 survive the arm and the revert."""
    game = _hybrid_install(tmp_path, monkeypatch, b"[Graphics]\r\nDiorama = 1\r\n; caf\xe9\r\n")
    ini = game / "Memoria.ini"
    script = _deploy_hybrid(tmp_path, game, b"ONE", arm=True)
    assert b"[SfxHybrid]\r\nEnabled = 1\r\n" in ini.read_bytes() and b"\xe9" in ini.read_bytes()
    ini.write_bytes(ini.read_bytes().replace(b"Diorama = 1", b"Diorama = 0"))
    _run(script)
    assert ini.read_bytes() == b"[Graphics]\r\nDiorama = 0\r\n; caf\xe9\r\n"


def test_three_deploys_of_one_id_revert_to_before_the_first(tmp_path, monkeypatch):
    """Each deploy used to overwrite the script with one that only knew itself: the model, the host .seq and
    the 3DModel line stayed, and a re-import after arming forgot the ini. The arm is in the MIDDLE here, and
    the last deploy uses another name and another private effect."""
    game = _hybrid_install(tmp_path, monkeypatch, b"[Other]\nFoo = 1\n")
    mod = tmp_path / "mod"
    mod.mkdir()
    (mod / "DictionaryPatch.txt").write_bytes(b"3DModel 6100 GEO_MON_B0_M100\n")
    old_seq = mod / "StreamingAssets" / "Data" / "SpecialEffects" / "ef084" / "PlayerSequence.seq"
    old_seq.parent.mkdir(parents=True)
    old_seq.write_bytes(b"THE USER'S OWN")
    before = _mod_files(tmp_path)
    _deploy_hybrid(tmp_path, game, b"ONE")
    _deploy_hybrid(tmp_path, game, b"TWO", arm=True)
    script = _deploy_hybrid(tmp_path, game, b"THREE", name="GEO_MON_B0_M777", private_ef=91)
    assert _mod_files(tmp_path) != before and b"SfxHybrid" in (game / "Memoria.ini").read_bytes()
    _run(script)
    assert _mod_files(tmp_path) == before
    assert (game / "Memoria.ini").read_bytes() == b"[Other]\nFoo = 1\n"


def test_two_arms_in_one_second_still_revert_to_before_the_first(tmp_path, monkeypatch):
    """The ini backup's name has a one-second stamp, so the second arm overwrites the first backup. The old
    section travels in the plan instead."""
    from ff9mapkit import coop
    ini = b"[SfxHybrid]\nEnabled = 0\nEffectId = 1\n"
    game = _hybrid_install(tmp_path, monkeypatch, ini)

    def one_backup(path):
        b = path.with_name("Memoria.ini.coop-bak-same")
        b.write_bytes(path.read_bytes())
        return b
    monkeypatch.setattr(coop, "_backup_ini", one_backup)
    _deploy_hybrid(tmp_path, game, b"ONE", arm=True)
    _run(_deploy_hybrid(tmp_path, game, b"TWO", arm=True))
    assert (game / "Memoria.ini").read_bytes() == ini


def test_a_revert_that_was_run_is_not_carried_into_the_next_deploy(tmp_path, monkeypatch):
    game = _hybrid_install(tmp_path, monkeypatch, b"[Other]\nFoo = 1\n")
    _run(_deploy_hybrid(tmp_path, game, b"ONE", arm=True))
    # after the undo, somebody else puts a model at that path and sets the section up by hand
    fbx = tmp_path / "mod" / "StreamingAssets/Assets/Resources/Models/3/6201/6201.fbx"
    fbx.parent.mkdir(parents=True)
    fbx.write_bytes(b"SOMEBODY ELSE'S")
    (game / "Memoria.ini").write_bytes(b"[SfxHybrid]\nEnabled = 1\n")
    script = _deploy_hybrid(tmp_path, game, b"TWO")
    assert fbx.read_bytes() == b"TWO"
    _run(script)
    assert fbx.read_bytes() == b"SOMEBODY ELSE'S"
    assert (game / "Memoria.ini").read_bytes() == b"[SfxHybrid]\nEnabled = 1\n"


def _as_old_script(script):
    """Rewrite a generated script's plan the way the kit wrote it before the token existed."""
    import json
    p = Path(script)
    plan = D._read_revert_plan(p)
    old = {"files": plan["files"], "dict_line": (plan["dict_lines"] or [None])[0],
           "dict_path": plan["dict_path"], "ini_path": plan["ini_path"], "ini_backup": plan["ini_backup"],
           "sfxhybrid_section": "SfxHybrid", "kit": plan["kit"], "mod_root": plan["mod_root"]}
    p.write_text(f"PLAN = json.loads({json.dumps(old)!r})\n", encoding="utf-8")


def test_an_older_kits_revert_script_is_carried_too(tmp_path, monkeypatch):
    game = _hybrid_install(tmp_path, monkeypatch, b"[Other]\nFoo = 1\n")
    first = _deploy_hybrid(tmp_path, game, b"ONE", arm=True)
    _as_old_script(first)
    _run(_deploy_hybrid(tmp_path, game, b"TWO"))
    assert not [k for k, v in _mod_files(tmp_path).items() if v]        # an empty DictionaryPatch may stay
    assert (game / "Memoria.ini").read_bytes() == b"[Other]\nFoo = 1\n"
    # ...and one whose files are already back in place counts as run
    files = [["gone.fbx", None]]
    assert D._was_reverted({"files": files}, [("gone.fbx", None)]) is True
    assert D._was_reverted({"files": files}, [("gone.fbx", __file__)]) is False
    # ...the ini too, when that script had armed it
    ini, bak = tmp_path / "Memoria.ini", tmp_path / "Memoria.ini.bak"
    bak.write_bytes(b"[SfxHybrid]\nEnabled = 0\n")
    old = {"files": files, "ini_path": str(ini), "ini_backup": str(bak)}
    ini.write_bytes(b"[A]\nB = 1\n[SfxHybrid]\nEnabled = 0\n\n; more\n")
    assert D._was_reverted(old, [("gone.fbx", None)]) is True
    ini.write_bytes(b"[SfxHybrid]\nEnabled = 1\n")
    assert D._was_reverted(old, [("gone.fbx", None)]) is False
    assert D._was_reverted({**old, "ini_backup": None}, [("gone.fbx", None)]) is False
    ini.write_bytes(b"[SfxHybrid]\nEnabled = 0\n")
    assert D._was_reverted({**old, "ini_backup": None}, [("gone.fbx", None)]) is True


def test_a_revert_script_of_another_mod_folder_is_not_carried(tmp_path):
    """A copied install brings the scripts along, and their paths point at the original."""
    a, b = tmp_path / "a", tmp_path / "b"
    for m in (a, b):
        m.mkdir()
    led = D._Ledger(tmp_path / ".bak", mod_root=a)
    led.write_bytes(a / "x.txt", b"1")
    led.write_revert_script(tmp_path / "rev", "6201")
    led2 = D._Ledger(tmp_path / ".bak", mod_root=b)
    led2.write_bytes(b / "x.txt", b"1")
    plan = D._read_revert_plan(led2.write_revert_script(tmp_path / "rev", "6201"))
    assert plan["files"] == [[str(b / "x.txt"), None]]


def _ledger_deploy(tmp_path, mod, files) -> Path:
    led = D._Ledger(tmp_path / ".bak", mod_root=mod)
    for name, data in files.items():
        led.write_bytes(mod / name, data)
    return led.write_revert_script(tmp_path / "rev", "6201")


def test_a_file_the_user_put_there_between_two_deploys_comes_back(tmp_path):
    """The undo used to delete it (or restore what was there before the first deploy)."""
    mod = tmp_path / "mod"
    mod.mkdir()
    (mod / "old.seq").write_bytes(b"BEFORE")
    _ledger_deploy(tmp_path, mod, {"m.fbx": b"v1", "old.seq": b"v1", "same.png": b"v1"})
    (mod / "m.fbx").write_bytes(b"USER")
    (mod / "old.seq").write_bytes(b"USER TOO")
    _run(_ledger_deploy(tmp_path, mod, {"m.fbx": b"v2", "old.seq": b"v2", "same.png": b"v2"}))
    assert {p.name: p.read_bytes() for p in mod.iterdir()} == {"m.fbx": b"USER", "old.seq": b"USER TOO"}


def test_a_file_only_the_first_deploy_wrote_is_left_alone_once_somebody_replaced_it(tmp_path):
    mod = tmp_path / "mod"
    mod.mkdir()
    _ledger_deploy(tmp_path, mod, {"m.fbx": b"v1", "gone.png": b"v1", "stale.png": b"v1"})
    (mod / "gone.png").write_bytes(b"USER")
    _run(_ledger_deploy(tmp_path, mod, {"m.fbx": b"v2"}))
    assert {p.name: p.read_bytes() for p in mod.iterdir()} == {"gone.png": b"USER"}


@pytest.mark.parametrize("arm_again", [False, True])
def test_an_older_kits_armed_script_is_carried_when_only_the_ini_differs(tmp_path, monkeypatch, arm_again):
    """summon-import, then summon-deploy --arm of the same model: every file the second script restores already
    equals its copy, so it looked as if it had been run, and undoing left the hybrid lane switched on."""
    game = _hybrid_install(tmp_path, monkeypatch, b"[Other]\nFoo = 1\n")
    ini = game / "Memoria.ini"
    from ff9mapkit import coop
    count = iter(range(9))

    def own_backup(path):               # the real names have a one-second stamp, and an old script needs its file
        b = path.with_name(f"Memoria.ini.bak-{next(count)}")
        b.write_bytes(path.read_bytes())
        return b
    monkeypatch.setattr(coop, "_backup_ini", own_backup)
    Path(_deploy_hybrid(tmp_path, game, b"ONE")).unlink()        # an older kit forgot the first deploy
    _as_old_script(_deploy_hybrid(tmp_path, game, b"ONE", arm=True))
    assert b"Enabled = 1" in ini.read_bytes()
    _run(_deploy_hybrid(tmp_path, game, b"TWO", arm=arm_again))
    assert ini.read_bytes() == b"[Other]\nFoo = 1\n"


@pytest.mark.parametrize("foreign", [False, True])
def test_the_shared_ability_file_never_goes_back_over_somebody_elses_edit(tmp_path, foreign):
    mod = tmp_path / "mod"
    f = mod / "AbilityFeatures.txt"
    mod.mkdir()
    f.write_bytes(b"base")
    one = D._Ledger(tmp_path / ".bak", mod_root=mod)
    one.write_bytes(f, b"base+roll")
    one.write_revert_script(tmp_path / "rev", "6201")
    if foreign:
        f.write_bytes(b"base+roll+field")
    two = D._Ledger(tmp_path / ".bak", mod_root=mod)
    two.write_bytes(f, b"base+roll2")
    _run(two.write_revert_script(tmp_path / "rev", "6201"))
    assert f.read_bytes() == (b"base+roll+field" if foreign else b"base")
