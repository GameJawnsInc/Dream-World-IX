"""ONE CONTAINER, TWO VERBS -- a camera rescore composed onto a named reskin, with no pinned hash.

``summon-reskin`` and ``summon-rescore`` each read the stock container and each deploy to the same
file.  Until this, the only way to ship a recolour (or a repaint) and a camera edit together was to
build the camera spec ``--from`` the reskin's staged container, with the camera spec's
``expect_sha256`` set BY HAND to that build's hash -- and set again after every reskin rebuild
(``studies/custom-summons/tier-w/AUTHOR-PASS.md``, findings 2 and 18).

``[rescore.orthogonality] reskin = "..."`` + ``compose = true`` is the texel lane's own precedent
on the camera lane: the camera build REBUILDS the named reskin from stock and splices onto its
bytes.  The camera spec stays pinned to STOCK, so nothing is re-pinned.

Everything here is synthetic: a container assembled from the three lanes' own test fixtures, carrying
a creature palette, creature texture pages AND a camera block.  No stock byte.
"""
from __future__ import annotations

import hashlib
import struct
from pathlib import Path

import pytest

from ff9mapkit import cli
from ff9mapkit import config
from ff9mapkit.summons import camera as W
from ff9mapkit.summons import repaint as RP
from ff9mapkit.summons import rescore as R
from ff9mapkit.summons import reskin as RS
from tests import test_summon_repaint as TP
from tests import test_summon_rescore as TR
from tests import test_summon_reskin as TK


# ============================================================ the fixture
def build_both_container(nparts: int = 2) -> bytes:
    """A container BOTH verbs can edit: scenery + creature palettes, creature pages, one camera shot.

    The reskin fixtures build no id-2 archive and the camera fixture builds nothing else, so neither
    alone can hold a composition.  This is the texel fixture with the camera fixture's archive added
    as chunk 0's id-2 resource and its sequence stream written at 0x400."""
    blk = TR.camera_block([[TR.ESTABLISH, TR.MOVE, TR.TAIL]])
    subs = [b"\xaa" * 32, blk, b"\xbb" * 48]
    table, body, cur = bytearray(), bytearray(), 4 * len(subs)
    for s in subs:
        table += struct.pack("<i", cur)
        body += s
        cur += len(s)
    geom = TP._creature_geom_payload(nparts)
    id0 = TK._build_scenery_id0(TK.synth_clut16(), TK.synth_clut256(seed=3))
    id4 = TP._texel_id4(nparts, [TK.synth_clut256(seed=5 + i) for i in range(nparts)], len(geom))
    blob = bytearray(TK._assemble([(0, [(0, id0), (2, bytes(table) + bytes(body)),
                                        (3, bytes([0x55]) * TK.SECTOR), (4, id4),
                                        (5, geom + bytes(0x100))])]))
    seq = TR.sequence_stream([(W.OP_WAIT, 0, 10), (W.OP_PLAY_CAMERA, 1, 0), (W.OP_WAIT, 0, 20)])
    blob[0x400:0x400 + len(seq)] = seq
    return bytes(blob)


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


RESKIN, CAMERA = "ef999_reskin.toml", "ef999_rescore.toml"


def _write(tmp_path: Path, blob: bytes, *, texel: bool = True, compose="true",
           reskin_name=RESKIN, back_reference: bool = False, camera_effect: int = 999,
           reskin_effect: int = 999, reskin_sha=None, extra_orth: str = ""):
    """The author's two files, and the stock container as a file.  Returns ``(camera spec, ef file)``.

    The reskin spec carries BOTH tables (one recoloured palette, one repainted page of ANOTHER part),
    so a composition that only rebuilt the recolour would be caught."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    ef = tmp_path / "ef999.bytes"
    ef.write_bytes(blob)
    lines = ["[reskin]", "effect = %d" % reskin_effect, 'label = "both"',
             'expect_sha256 = "%s"' % (reskin_sha or _sha(blob))]
    if back_reference:
        lines += ["[reskin.orthogonality]", 'rescore = "%s"' % CAMERA]
    lines += ["[[reskin.target]]", 'name = "creature.part0"', "hue_rotate = 40.0"]
    if texel:
        art = tmp_path / "art"
        RP.export_art(blob, 999, art)
        page = RP.texel_page(blob, "tex.part1")
        px = bytearray(RP.read_indexed_png(art / "tex.part1.png", page.w, page.h, page.clut_entries))
        for x in range(40, 60):
            px[50 * 128 + x] = 200
        RP.write_indexed_png(bytes(px), RP.palette_words(blob, page), page.w, page.h,
                             art / "tex.part1.png")
        lines += ["[[reskin.texel]]", 'name = "tex.part1"', 'source = "art/tex.part1.png"']
    (tmp_path / RESKIN).write_text("\n".join(lines) + "\n", encoding="utf-8")

    cam = ["[rescore]", "effect = %d" % camera_effect, 'label = "cam"',
           'expect_sha256 = "%s"' % _sha(blob)]            # STOCK: the composition pins nothing else
    if compose is not None or reskin_name is not None or extra_orth:
        cam += ["[rescore.orthogonality]"]
        if reskin_name is not None:
            cam += ['reskin = "%s"' % reskin_name]
        if compose is not None:
            cam += ["compose = %s" % compose]
        if extra_orth:
            cam += [extra_orth]
    cam += ["[[edit]]", 'shot = "A"', "frame = 1", "[edit.camera]", "roll = 200", ""]
    spec = tmp_path / CAMERA
    spec.write_text("\n".join(cam), encoding="utf-8")
    return spec, ef


def _build(spec: Path, blob: bytes, **kw):
    return R.build_patched(R.load_spec(spec), str(spec), blob=blob, **kw)


def _diff(a: bytes, b: bytes):
    return [i for i in range(len(a)) if a[i] != b[i]]


# ============================================================ (1) the composition
def test_the_fixture_is_one_container_both_lanes_can_edit():
    """Sanity first, so a later failure cannot be a fixture bug in a composition bug's clothes."""
    blob = build_both_container()
    cam = R.build_patched({"rescore": {"effect": 999, "expect_sha256": _sha(blob)},
                           "edit": [{"shot": "A", "frame": 1, "camera": {"roll": 200}}]},
                          "t", blob=blob)
    assert len(cam.check.changed_offsets) == 1
    rk = RS.build({"reskin": {"effect": 999, "expect_sha256": _sha(blob),
                              "target": [{"name": "creature.part0", "hue_rotate": 40.0}]}},
                  "?", blob=blob)
    rk.check = RS.self_check(rk)
    assert rk.check.ok and rk.patched != blob
    assert not set(cam.check.changed_offsets) & set(rk.check.changed)


def test_a_camera_spec_composes_onto_the_reskin_it_names_and_pins_only_stock(tmp_path):
    """THE FEATURE.  The camera spec is pinned to STOCK and names the reskin; one build carries the
    recolour, the repaint and the camera edit."""
    blob = build_both_container()
    spec, _ef = _write(tmp_path, blob)
    b = _build(spec, blob)

    reskin = RP.build_spec(RP.load_spec(tmp_path / RESKIN), str(tmp_path / RESKIN), blob=blob)
    assert reskin.clut is not None and reskin.texel is not None, "BOTH levers of the named spec"
    assert reskin.ok
    alone = _build(spec, blob, compose=False)                # the camera's own delta, on stock

    assert b.composed and b.sha_in == _sha(blob), "the drift guard is still the STOCK guard"
    assert b.stock == blob and b.orig == reskin.patched, "spliced onto the reskin's own bytes"
    assert set(b.base_changed) == set(reskin.changed)
    cam_delta, base_delta = _diff(alone.orig, alone.patched), list(reskin.changed)
    assert _diff(blob, b.patched) == sorted(cam_delta + base_delta)
    assert all(b.patched[i] == reskin.patched[i] for i in base_delta), "the reskin half is intact"
    assert all(b.patched[i] == alone.patched[i] for i in cam_delta), "the camera half is intact"
    page = RP.texel_page(blob, "tex.part1")
    assert any(page.page_offset <= i < page.page_offset + page.page_bytes for i in base_delta), \
        "the REPAINT is in the composition, not only the recolour"
    text = "\n".join(R.describe(b))
    assert "composed on %s" % RESKIN in text
    assert "%d byte(s) differ from stock in all" % len(_diff(blob, b.patched)) in text
    assert "THE COMPOSED HALVES ARE DISJOINT" in text


def test_the_composition_is_byte_for_byte_the_hand_pinned_route(tmp_path):
    """THE EXISTING ROUTE STILL WORKS, and the new one builds the same container.  ``--from`` a staged
    reskin with the camera spec's hash set by hand is the fallback; it is held here against the
    composition, so neither can drift from the other."""
    blob = build_both_container()
    spec, _ef = _write(tmp_path, blob)
    composed = _build(spec, blob)

    staged = RP.build_spec(RP.load_spec(tmp_path / RESKIN), str(tmp_path / RESKIN), blob=blob).patched
    pinned = tmp_path / "ef999_camera_riding.toml"
    pinned.write_text("\n".join([
        "[rescore]", "effect = 999", 'expect_sha256 = "%s"' % _sha(staged),
        "[[edit]]", 'shot = "A"', "frame = 1", "[edit.camera]", "roll = 200", ""]), encoding="utf-8")
    ride = _build(pinned, staged)
    assert not ride.composed
    assert ride.patched == composed.patched and ride.sha_out == composed.sha_out


def test_a_reskin_rebuild_needs_no_edit_to_the_camera_spec(tmp_path):
    """FINDING 18, closed: change the reskin and build the camera spec again, untouched."""
    blob = build_both_container()
    spec, _ef = _write(tmp_path, blob)
    before = _build(spec, blob)
    camera_text = spec.read_text(encoding="utf-8")
    rs = tmp_path / RESKIN
    rs.write_text(rs.read_text(encoding="utf-8").replace("hue_rotate = 40.0", "hue_rotate = 20.0"),
                  encoding="utf-8")
    after = _build(spec, blob)
    assert spec.read_text(encoding="utf-8") == camera_text
    assert after.patched != before.patched and after.composed


def test_naming_the_reskin_without_compose_proves_disjointness_and_builds_on_stock(tmp_path):
    """The same two keys mean what they mean on the texel lane: NAMING a sibling proves the two edits
    disjoint, ``compose = true`` builds onto it.  Named alone, the camera is built on stock."""
    blob = build_both_container()
    spec, _ef = _write(tmp_path, blob, compose=None)
    b = _build(spec, blob)
    assert not b.composed and b.orig == blob
    assert len(_diff(blob, b.patched)) == 1
    text = "\n".join(R.describe(b))
    assert "the reskin lane's edits are disjoint from this rescore's" in text
    assert "intersection 0" in text and "NOT composed" in text


def test_a_reskin_and_a_camera_spec_may_name_each_other(tmp_path):
    """The reskin spec's ``rescore = "..."`` gate rebuilds the camera spec, and the camera spec
    composes onto the reskin.  Each rebuild of a sibling asks for the sibling's OWN delta
    (``compose=False``), so neither can recurse into rebuilding itself."""
    blob = build_both_container()
    spec, _ef = _write(tmp_path, blob, back_reference=True)
    b = _build(spec, blob)
    assert b.composed
    reskin = RP.build_spec(RP.load_spec(tmp_path / RESKIN), str(tmp_path / RESKIN), blob=blob)
    gate = [g for g in reskin.clut.check.gates if "rescore" in g.name][0]
    assert gate.ok and "SKIPPED" not in gate.detail and "intersection 0" in gate.detail
    assert "changes 1 bytes" in gate.detail, "the camera's OWN delta, not the composed container's"


# ============================================================ (2) refusals, each by name
def _refusal(spec: Path, blob: bytes) -> str:
    with pytest.raises(R.RescoreError) as e:
        _build(spec, blob)
    return str(e.value)


def test_compose_with_no_reskin_named_refuses(tmp_path):
    blob = build_both_container()
    spec, _ef = _write(tmp_path, blob, reskin_name=None)
    msg = _refusal(spec, blob)
    assert "compose = true" in msg and "names no `reskin`" in msg


def test_compose_refuses_a_reskin_that_is_not_there(tmp_path):
    blob = build_both_container()
    spec, _ef = _write(tmp_path, blob, reskin_name="no_such_reskin.toml")
    msg = _refusal(spec, blob)
    assert "no reskin spec at" in msg and "no_such_reskin.toml" in msg


def test_compose_refuses_a_reskin_of_another_effect(tmp_path):
    blob = build_both_container()
    spec, _ef = _write(tmp_path, blob, reskin_effect=227)
    msg = _refusal(spec, blob)
    assert "targets ef227" in msg and "this rescore targets ef999" in msg


def test_compose_refuses_a_reskin_that_does_not_build_and_quotes_why(tmp_path):
    """The named reskin's own refusal is the reason, so it is quoted, under the reskin spec's name.
    Here its drift guard: the reskin was derived against other bytes."""
    blob = build_both_container()
    spec, _ef = _write(tmp_path, blob, reskin_sha="00" * 32)
    msg = _refusal(spec, blob)
    assert "does not build" in msg and RESKIN in msg
    assert "does not match the bytes this reskin was derived against" in msg


def test_compose_refuses_a_reskin_whose_art_is_gone(tmp_path):
    blob = build_both_container()
    spec, _ef = _write(tmp_path, blob)
    (tmp_path / "art" / "tex.part1.png").unlink()
    msg = _refusal(spec, blob)
    assert "does not build" in msg and RESKIN in msg and "tex.part1.png" in msg


def test_compose_refuses_a_reskin_whose_own_self_check_fails(tmp_path, monkeypatch):
    """A reskin its own verb would refuse to stage is not a base to build on."""
    blob = build_both_container()
    spec, _ef = _write(tmp_path, blob)
    real = RS.self_check

    def failing(b):
        chk = real(b)
        chk.quality.append(RS.Gate(False, "a gate that says no", "because the test said so"))
        return chk

    monkeypatch.setattr(RS, "self_check", failing)
    msg = _refusal(spec, blob)
    assert "fails its own self-check" in msg and "a gate that says no" in msg and RESKIN in msg


def test_compose_refuses_a_reskin_that_reaches_into_the_camera_block(tmp_path, monkeypatch):
    """The two halves must be disjoint, and the camera's WHOLE re-serialised block must be stock in
    the base: this edit was read out of stock.  No real reskin can do this (its own gates hold every
    camera block byte-identical), so the base is forged."""
    blob = build_both_container()
    spec, _ef = _write(tmp_path, blob)
    shot = W.extract_shots(blob, "ef999").shots[0]
    real = RP.build_spec

    def forged(*a, **kw):
        sb = real(*a, **kw)
        bad = bytearray(sb.patched)
        bad[shot.hi - 1] ^= 0xFF                      # the last byte of the camera block
        sb.patched = bytes(bad)
        return sb

    monkeypatch.setattr(RP, "build_spec", forged)
    msg = _refusal(spec, blob)
    assert "OVERLAP" in msg and "camera block" in msg and RESKIN in msg
    assert "%#x" % (shot.hi - 1) in msg


def test_compose_must_be_a_literal_boolean(tmp_path):
    blob = build_both_container()
    spec, _ef = _write(tmp_path, blob, compose='"true"')
    with pytest.raises(R.RescoreError, match="BOOLEAN"):
        R.load_spec(spec)
    with pytest.raises(R.RescoreError, match="BOOLEAN"):      # and on the in-memory entry path
        R.build_patched({"rescore": {"effect": 999, "expect_sha256": _sha(blob),
                                     "orthogonality": {"reskin": RESKIN, "compose": "true"}},
                         "edit": [{"shot": "A", "frame": 1, "camera": {"roll": 200}}]},
                        str(spec), blob=blob)


def test_an_unknown_orthogonality_key_refuses(tmp_path):
    blob = build_both_container()
    spec, _ef = _write(tmp_path, blob, extra_orth='repaint = "x.toml"')
    with pytest.raises(R.RescoreError, match="unknown key"):
        R.load_spec(spec)


def test_compose_on_bytes_that_are_already_a_staged_reskin_refuses(tmp_path):
    """The two routes do not stack.  ``compose = true`` rebuilds the reskin from STOCK; handed a
    staged reskin (the hand-pinned route's ``--from``, with the pin moved to match) it would recolour
    a recolour.  The reskin's own drift guard says no, and the refusal says which route to keep."""
    blob = build_both_container()
    spec, _ef = _write(tmp_path, blob)
    staged = RP.build_spec(RP.load_spec(tmp_path / RESKIN), str(tmp_path / RESKIN), blob=blob).patched
    spec.write_text(spec.read_text(encoding="utf-8").replace(_sha(blob), _sha(staged)),
                    encoding="utf-8")
    msg = _refusal(spec, staged)
    assert "does not build" in msg and "compose = true" in msg
    assert "rebuilds the reskin from the STOCK container" in msg


def test_the_from_drift_refusal_names_the_route_that_needs_no_pin():
    """A camera spec handed a staged reskin through ``--from`` used to be told one way on: pin the
    hash by hand.  There are two now, and the one that needs no pin is named first."""
    with pytest.raises(R.StockDriftError) as e:
        R.drift_guard(999, b"abc", "00" * 32, supplied="C:/stage/ef999")
    msg = str(e.value)
    assert "[rescore.orthogonality]" in msg and "compose = true" in msg
    assert msg.index("compose = true") < msg.index("set expect_sha256 to the supplied hash")
    assert "plan, build, verify and deploy" in msg, "the hand-pinned route is still described"
    with pytest.raises(R.StockDriftError) as e:               # a reskin spec has no such route
        R.drift_guard(999, b"abc", "00" * 32, lane="reskin", supplied="C:/stage/ef999")
    assert "compose = true" not in str(e.value) and "expect_sha256" in str(e.value)


def test_a_composing_spec_handed_a_staged_reskin_through_from_is_told_to_hand_it_stock(
        tmp_path, capsys):
    """The first thing an author moving from the hand-pinned route will do: keep ``--from <staged
    reskin>`` and add ``compose = true``.  The refusal must not send them to re-pin the hash."""
    blob = build_both_container()
    spec, _ef = _write(tmp_path, blob)
    staged = tmp_path / "staged" / "ef999"
    staged.parent.mkdir()
    staged.write_bytes(RP.build_spec(RP.load_spec(tmp_path / RESKIN), str(tmp_path / RESKIN),
                                     blob=blob).patched)
    assert cli.main(["summon-rescore", "plan", str(spec), "--from", str(staged)]) == 2
    err = capsys.readouterr().err
    assert "--from" in err and "compose = true" in err
    assert "has to be the stock container" in err
    assert "pass the same --from to plan, build, verify and deploy" not in err


# ============================================================ (3) the CLI: one container, one revert
def _game(tmp_path, monkeypatch):
    game = tmp_path / "GAME"                          # a temp install -- never the machine's own
    game.mkdir()
    monkeypatch.setattr(config, "find_game_path", lambda explicit=None: game)
    return game


def test_the_cli_builds_verifies_and_deploys_one_composed_container(tmp_path, capsys, monkeypatch):
    """The whole ladder through ``summon-rescore``.  ``--from`` here is the STOCK container, as on
    every verb; nothing is pinned to a build."""
    _game(tmp_path, monkeypatch)
    blob = build_both_container()
    spec, ef = _write(tmp_path / "specs", blob)
    stage, mod = tmp_path / "stage", tmp_path / "MOD"
    live = mod / "FF9_Data" / "SpecialEffects" / "ef999"
    want = _build(spec, blob).patched

    assert cli.main(["summon-rescore", "plan", str(spec), "--from", str(ef)]) == 0
    out = capsys.readouterr().out
    assert "composed on %s" % RESKIN in out and "plan only" in out

    assert cli.main(["summon-rescore", "build", str(spec), "--from", str(ef), "--out", str(stage)]) == 0
    capsys.readouterr()
    assert (stage / "mod" / "FF9_Data" / "SpecialEffects" / "ef999").read_bytes() == want
    assert cli.main(["summon-rescore", "verify", str(spec), "--from", str(ef), "--out", str(stage)]) == 0
    capsys.readouterr()

    assert cli.main(["summon-rescore", "deploy", str(spec), "--from", str(ef), "--out", str(stage),
                     "--root", str(mod)]) == 0
    out = capsys.readouterr().out
    assert live.read_bytes() == want
    assert "composed_on" in out and RESKIN in out

    # ONE revert owns the file.  The reskin was rebuilt in memory and staged nothing: no reskin or
    # repaint script, manifest or container anywhere under the staging root.
    scripts = sorted(p.name for p in stage.rglob("revert_*.py"))
    assert scripts == ["revert_summon_camera_999.py", "revert_summon_camera_staged_999.py"]
    assert not list(stage.rglob("*reskin*")) and not list(stage.rglob("*repaint*"))
    assert not list(stage.rglob("build_manifest.json"))

    assert cli.main(["summon-rescore", "revert", str(spec), "--out", str(stage)]) == 0
    assert not live.exists(), "the override is still live after a revert that reported success"


def test_a_composed_dry_run_and_build_leave_the_live_revert_alone(tmp_path, capsys, monkeypatch):
    """THE REHEARSAL LAW holds on the composed path: a dry run stages under ``<stage>/dry-run``, a
    build writes the STAGED revert name, and neither rewrites the script that undoes a live deploy."""
    _game(tmp_path, monkeypatch)
    blob = build_both_container()
    spec, ef = _write(tmp_path / "specs", blob)
    stage, mod = tmp_path / "stage", tmp_path / "MOD"
    live = mod / "FF9_Data" / "SpecialEffects" / "ef999"
    base = ["summon-rescore", "deploy", str(spec), "--from", str(ef), "--out", str(stage)]
    assert cli.main(base + ["--root", str(mod)]) == 0
    script = stage / "revert_summon_camera_999.py"
    was = script.read_bytes()

    assert cli.main(base + ["--dry-run"]) == 0
    assert script.read_bytes() == was, "a dry run rewrote the revert script of a LIVE deploy"
    assert (stage / "dry-run" / "mod" / "FF9_Data" / "SpecialEffects" / "ef999").is_file()
    assert (stage / "dry-run" / "revert_summon_camera_999.py").is_file()
    assert cli.main(["summon-rescore", "build", str(spec), "--from", str(ef), "--out", str(stage)]) == 0
    assert script.read_bytes() == was, "a build rewrote the revert script of a LIVE deploy"
    capsys.readouterr()

    assert cli.main(["summon-rescore", "revert", str(spec), "--out", str(stage)]) == 0
    assert not live.exists()


def test_a_composed_deploy_over_a_live_reskin_unwinds_in_order(tmp_path, capsys, monkeypatch):
    """An author who deployed the reskin first and then the composed camera has two deploys of one
    file, each with its own staging root and its own revert.  The camera's revert puts back the
    reskin-only container it found; the reskin's revert then removes that.  Neither script restores
    the other's bytes, and no backup is written over another."""
    _game(tmp_path, monkeypatch)
    blob = build_both_container()
    spec, ef = _write(tmp_path / "specs", blob)
    rs = tmp_path / "specs" / RESKIN
    rs_stage, cam_stage, mod = tmp_path / "stage-reskin", tmp_path / "stage-camera", tmp_path / "MOD"
    live = mod / "FF9_Data" / "SpecialEffects" / "ef999"
    reskin_only = RP.build_spec(RP.load_spec(rs), str(rs), blob=blob).patched
    composed = _build(spec, blob).patched

    assert cli.main(["summon-reskin", "deploy", str(rs), "--from", str(ef), "--out", str(rs_stage),
                     "--root", str(mod), "--no-previews"]) == 0
    assert live.read_bytes() == reskin_only
    assert cli.main(["summon-rescore", "deploy", str(spec), "--from", str(ef), "--out", str(cam_stage),
                     "--root", str(mod)]) == 0
    assert live.read_bytes() == composed
    capsys.readouterr()

    backups = [p for p in cam_stage.rglob("backups/*") if p.is_file()]
    assert len(backups) == 1 and backups[0].read_bytes() == reskin_only
    assert not [p for p in rs_stage.rglob("backups/*") if p.is_file()], "the first deploy found no file"

    assert cli.main(["summon-rescore", "revert", str(spec), "--out", str(cam_stage)]) == 0
    assert live.read_bytes() == reskin_only, "the camera's revert put back what it found"
    assert cli.main(["summon-reskin", "revert", str(rs), "--out", str(rs_stage)]) == 0
    assert not live.exists()


def _reskin_then_composed(tmp_path, monkeypatch):
    """Both deploys of one file, the reskin first: ``(live file, the reskin's ledger revert, the
    camera's, the reskin-only bytes, the composed bytes)``."""
    _game(tmp_path, monkeypatch)
    blob = build_both_container()
    spec, ef = _write(tmp_path / "specs", blob)
    rs = tmp_path / "specs" / RESKIN
    rs_stage, cam_stage, mod = tmp_path / "stage-reskin", tmp_path / "stage-camera", tmp_path / "MOD"
    assert cli.main(["summon-reskin", "deploy", str(rs), "--from", str(ef), "--out", str(rs_stage),
                     "--root", str(mod), "--no-previews"]) == 0
    assert cli.main(["summon-rescore", "deploy", str(spec), "--from", str(ef), "--out", str(cam_stage),
                     "--root", str(mod)]) == 0
    return (mod / "FF9_Data" / "SpecialEffects" / "ef999",
            rs_stage / "revert_summon_repaint_ledger_999.py", cam_stage / "revert_summon_camera_999.py",
            RP.build_spec(RP.load_spec(rs), str(rs), blob=blob).patched, _build(spec, blob).patched)


def _revert(script: Path, *argv):
    import subprocess
    import sys
    assert script.is_file(), script
    return subprocess.run([sys.executable, str(script)] + list(argv), capture_output=True, text=True)


def test_the_reskins_revert_leaves_a_container_another_deploy_laid_over_it(tmp_path, capsys,
                                                                             monkeypatch):
    """OUT OF ORDER.  With the composed container live over the reskin, the reskin's revert used to
    DELETE it -- a file it never wrote -- and exit 0.  The camera's revert then put the reskin back,
    and both scripts were spent with an override still live.  Run on Phoenix's real bytes in a scratch
    mod folder on 2026-11-30 (AUTHOR-PASS.md 13).  A revert acts on a file only when it is the file
    its own deploy wrote; here it says whose it is not, changes nothing and fails."""
    live, rs_revert, cam_revert, reskin_only, composed = _reskin_then_composed(tmp_path, monkeypatch)
    capsys.readouterr()

    for dry in ((), ("--dry-run",)):
        p = _revert(rs_revert, *dry)
        assert p.returncode == 1, p.stdout + p.stderr
        assert "NOT REVERTED" in p.stdout and "not the file this deploy wrote" in p.stdout
        assert _sha(composed)[:12] in p.stdout and _sha(reskin_only)[:12] in p.stdout
        assert "--force" in p.stdout and "complete" not in p.stdout
        assert live.read_bytes() == composed, "nothing was deleted"

    # in order it unwinds as before, and the reskin's revert is good for the file once it is its own
    assert _revert(cam_revert).returncode == 0 and live.read_bytes() == reskin_only
    p = _revert(rs_revert)
    assert p.returncode == 0 and "deleted" in p.stdout and not live.exists()


def test_a_spent_revert_run_again_puts_nothing_back(tmp_path, capsys, monkeypatch):
    """A revert script stays on disc after it has run.  Run a SECOND time after the whole stack was
    unwound, the camera's revert used to copy its backup -- the reskin-only container -- back into the
    mod folder: an override nobody deployed, with no revert left for it.  Now a file that is already
    what it was before the deploy is reported as reverted, and one that is neither is left alone."""
    live, rs_revert, cam_revert, reskin_only, _composed = _reskin_then_composed(tmp_path, monkeypatch)
    capsys.readouterr()

    assert _revert(cam_revert).returncode == 0 and live.read_bytes() == reskin_only
    p = _revert(cam_revert)                                  # at once: the file IS what was there before
    assert p.returncode == 0 and "already reverted" in p.stdout, p.stdout
    assert live.read_bytes() == reskin_only

    assert _revert(rs_revert).returncode == 0 and not live.exists()
    p = _revert(rs_revert)                                   # absent, as before that deploy
    assert p.returncode == 0 and "already reverted" in p.stdout and not live.exists()

    p = _revert(cam_revert)                                  # the whole stack is gone: put nothing back
    assert p.returncode == 1 and "NOT REVERTED" in p.stdout and "absent" in p.stdout, p.stdout
    assert not live.exists(), "a spent revert resurrected the reskin-only container"

    # --force is the old behaviour, asked for by name
    p = _revert(cam_revert, "--force")
    assert p.returncode == 0 and live.read_bytes() == reskin_only


def test_the_camera_scaffold_names_the_two_keys(tmp_path):
    """An author meets the composition where they start: the scaffold says how the camera edit ships
    in one container with a recolour or a repaint."""
    blob = build_both_container()
    sc = R.scaffold(999, blob, "t")
    assert "[rescore.orthogonality]" in sc.text and "compose = true" in sc.text
    assert all(ln.startswith("#") for ln in sc.text.splitlines()
               if "orthogonality" in ln or "compose" in ln), "a HINT: the scaffold builds as before"


# ============================================================ (4) what the report calls the bytes
def test_bytes_a_caller_supplied_are_not_called_stock(tmp_path, monkeypatch):
    """`--from` hands a build a FILE.  On the hand-pinned route that file is a staged reskin, and the
    camera report printed its hash under "stock sha256".  Supplied bytes are labelled "source" on all
    three levers; bytes read out of the install keep the label they had."""
    blob = build_both_container()
    spec, _ef = _write(tmp_path, blob, compose=None, reskin_name=None)
    rs = RP.load_spec(tmp_path / RESKIN)

    cam = "\n".join(R.describe(_build(spec, blob)))
    assert "source sha256" in cam and "stock sha256" not in cam and "stock source" not in cam
    sb = RP.build_spec(rs, str(tmp_path / RESKIN), blob=blob)
    for text in ("\n".join(RS.describe(sb.clut)), "\n".join(RP.describe(sb.texel))):
        assert "source sha256" in text and "stock sha256" not in text and "stock source" not in text

    # ...and from the install, unchanged
    monkeypatch.setattr(R, "read_stock_effect", lambda ef, game=None: (blob, "X:/resources.assets"))
    cam = "\n".join(R.describe(R.build_patched(R.load_spec(spec), str(spec))))
    assert "  stock source : X:/resources.assets" in cam and "  stock sha256 : " in cam
    sb = RP.build_spec(rs, str(tmp_path / RESKIN))
    assert "  stock source   : X:/resources.assets" in "\n".join(RS.describe(sb.clut))
    assert "  stock sha256   : " in "\n".join(RP.describe(sb.texel))
