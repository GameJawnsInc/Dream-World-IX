r"""TIER W / the author's pass -- the committed Ramuh specs still build the container that was cast,
by BOTH routes into one container.

    py author_pass_gates.py                 # A1..A7, exit 0 only if every gate passes
    py author_pass_gates.py --root <dir>    # where the fresh export and its stamped art go

`AUTHOR-PASS.md` cast one container, `00d82c089d7a...`: five recoloured palettes, three repainted
pages and two camera keyframes of Ramuh (ef186).  It was built the only way there was, by hand:
`summon-rescore --from` the reskin's staged container, with the camera spec pinned to that build's
hash (`ramuh_author_rescore_riding.toml`).  `[rescore.orthogonality] compose = true` replaced the pin
(`ramuh_author_rescore_composed.toml`).  This board holds the two routes to the same bytes, and both
to the bytes that were cast, so "no new cast is owed" is a measurement and not a memory.

A7 holds the art guard of 2026-11-30 to the same bytes: the two-step run the way the author first
ran it, exporting the paint art from a build that still had the two scenery rows on.  That refused
ART DRIFT then.  It has to build the same reskin now, and say it accepted the art on the page's own
evidence -- and the container it exported from has to be neither stock nor the recolour alone, or the
gate would be passing on the rule it replaced.

It regenerates everything from the install: a fresh `export-art`, the stamps of `author_pass_art.py`,
the recolour built alone, the re-export from it, the creature stamp.  The committed specs name their
art under `C:\gd\SCRATCH\summon-format\author-pass\ef186`; here they are copied into `--root` with that
one prefix re-aimed, so the author's own SCRATCH files are never written.  Nothing is staged, nothing
is deployed, the install is only read.  No stock byte is written outside `--root`, which has to be a
local-only folder (the kit's own export guard refuses a checkout).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import os
import sys
import tempfile
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parents[2] / "ff9mapkit"))

from ff9mapkit.summons import repaint as RP   # noqa: E402
from ff9mapkit.summons import rescore as R    # noqa: E402
from ff9mapkit.summons import reskin as RS    # noqa: E402

EFFECT = 186
#: the stock container the specs were derived against, and the three hashes of the record
STOCK_SHA = "5f84b8adbe8b220c5103a44072f53c131c9b05d1a55b7c25427126162c36eeb2"
RECOLOUR_SHA = "af3d48eb04f93f310fc2da386a39714747a7f72d2af2d3d9b04a2dc432b1eb00"
RESKIN_SHA = "caca82805c319ac0aa4ceb4382cdefb2e01851943795463b3c90c295aadc52fe"
CAMERA_ALONE_SHA = "a1b234d2fd698596df3cd76777281546e3a691b550f98869907e70bbd3ce10ea"
CAST_SHA = "00d82c089d7adf3d575d249d4088776ae9899c04d3ad30d28205d92ae55b1dc6"
#: the art prefix the committed specs name; re-aimed at ``--root`` in the copies this board builds
ART_PREFIX = "C:/gd/SCRATCH/summon-format/author-pass/ef186"
SPECS = ("ramuh_author_reskin.toml", "ramuh_author_rescore.toml",
         "ramuh_author_rescore_riding.toml", "ramuh_author_rescore_composed.toml")


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _art_module():
    spec = importlib.util.spec_from_file_location("author_pass_art", _HERE / "author_pass_art.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def rebuild(root: Path) -> dict:
    """The whole author's path on a fresh export under ``root``.  Returns every hash it measured."""
    root = Path(root)
    work = root / "ef186"
    specs = root / "specs"
    specs.mkdir(parents=True, exist_ok=True)
    for name in SPECS:
        text = (_HERE / name).read_text(encoding="utf-8")
        (specs / name).write_text(text.replace(ART_PREFIX, work.as_posix()), encoding="utf-8",
                                  newline="\n")
    stock, src = R.read_stock_effect(EFFECT)
    art = _art_module()

    # the author's steps, in order (the header of ramuh_author_reskin.toml)
    RP.export_art(stock, EFFECT, work / "art", source=src, lane="paint")
    art.scenery(work)
    reskin_path = specs / "ramuh_author_reskin.toml"
    # the recolour ALONE: the CLUT lane builds the [[reskin.target]] rows and no texel row
    recolour = RS.build(RP.load_spec(reskin_path), str(reskin_path), blob=stock)
    RP.export_art(recolour.patched, EFFECT, work / "art-recoloured", source="(the recolour alone)",
                  lane="paint")
    art.creature(work)

    reskin = RP.build_spec(RP.load_spec(reskin_path), str(reskin_path), blob=stock)
    alone_path = specs / "ramuh_author_rescore.toml"
    alone = R.build_patched(R.load_spec(alone_path), str(alone_path), blob=stock)
    riding_path = specs / "ramuh_author_rescore_riding.toml"
    riding = R.build_patched(R.load_spec(riding_path), str(riding_path), blob=reskin.patched)
    composed_path = specs / "ramuh_author_rescore_composed.toml"
    composed = R.build_patched(R.load_spec(composed_path), str(composed_path), blob=stock)
    # the falsifier: the same spec with the composition declined is the camera edit on stock
    declined = R.build_patched(R.load_spec(composed_path), str(composed_path), blob=stock,
                               compose=False)

    # A7 -- THE TWO-STEP AS THE AUTHOR FIRST RAN IT.  The build the paint art is exported from is the
    # recolour with the two SCENERY rows still on: only the paint row is left out.
    full = RP.load_spec(reskin_path)
    as_run_work = root / "as-run" / "ef186"
    staged = RP.build_spec(
        dict(full, reskin=dict(full["reskin"], texel=[r for r in full["reskin"]["texel"]
                                                      if "source_paint" not in r])),
        str(reskin_path), blob=stock)
    RP.export_art(staged.patched, EFFECT, as_run_work / "art-recoloured",
                  source="(the recolour plus the scenery rows)", lane="paint")
    art.creature(as_run_work)
    as_run_path = specs / "ramuh_author_as_run.toml"
    as_run_path.write_text(
        reskin_path.read_text(encoding="utf-8").replace(
            (work / "art-recoloured").as_posix(), (as_run_work / "art-recoloured").as_posix()),
        encoding="utf-8", newline="\n")
    as_run = RP.build_spec(RP.load_spec(as_run_path), str(as_run_path), blob=stock)
    paint_row = next(t for t in as_run.texel.enabled if t.quantized)
    return {
        "as_run": _sha(as_run.patched), "as_run_ok": as_run.ok,
        "as_run_from": _sha(staged.patched), "as_run_note": paint_row.manifest_note,
        "stock": _sha(stock), "recolour": _sha(recolour.patched), "reskin": _sha(reskin.patched),
        "reskin_ok": reskin.ok, "reskin_failing": reskin.failing,
        "alone": alone.sha_out, "riding": riding.sha_out, "composed": composed.sha_out,
        "declined": declined.sha_out,
        "composed_flag": composed.composed, "riding_flag": riding.composed,
        "composed_guard_sha": composed.sha_in,
        "composed_pin": R.load_spec(composed_path)["rescore"]["expect_sha256"],
        "riding_pin": R.load_spec(riding_path)["rescore"]["expect_sha256"],
        "base_changed": len(composed.base_changed),
        "camera_changed": len(composed.check.changed_offsets),
        "differ_from_stock": sum(1 for a, b in zip(stock, composed.patched) if a != b),
        "same_bytes": composed.patched == riding.patched,
    }


def _cast_pin() -> str:
    """The sha prefix `author_pass_cast.py` casts as the edit -- read, not imported (it loads the
    harness's cast helpers at import)."""
    text = (_HERE / "author_pass_cast.py").read_text(encoding="utf-8")
    at = text.index("EDITS = {") + len("EDITS = {")
    return text[at:].split('"')[1]


def gates(m: dict) -> list:
    """``[(id, title, ok, detail)]`` over one :func:`rebuild`."""
    return [
        ("A1", "the install is the container the specs were derived against",
         m["stock"] == STOCK_SHA, "stock sha %s" % m["stock"][:16]),
        ("A2", "the reskin builds what it built for the cast, on a fresh export",
         m["reskin"] == RESKIN_SHA and m["recolour"] == RECOLOUR_SHA and m["reskin_ok"],
         "recolour alone %s, recolour + repaint %s, self-check %s"
         % (m["recolour"][:12], m["reskin"][:12], "ok" if m["reskin_ok"] else m["reskin_failing"])),
        ("A3", "THE HAND-PINNED ROUTE still builds the container that was cast",
         m["riding"] == CAST_SHA and not m["riding_flag"] and m["riding_pin"] == RESKIN_SHA,
         "--from the reskin, pinned to %s -> %s" % (m["riding_pin"][:12], m["riding"][:12])),
        ("A4", "THE COMPOSED ROUTE builds the same container, pinned to STOCK and nothing else",
         m["composed"] == CAST_SHA and m["composed_flag"] and m["same_bytes"]
         and m["composed_pin"] == STOCK_SHA == m["composed_guard_sha"],
         "compose = true, pinned to %s -> %s; byte-identical to the hand-pinned build: %s"
         % (m["composed_pin"][:12], m["composed"][:12], m["same_bytes"])),
        ("A5", "the composition is the reskin's bytes plus the camera's, and no more",
         m["base_changed"] == 18357 and m["camera_changed"] == 3 and m["differ_from_stock"] == 18360,
         "%d reskin + %d camera = %d bytes from stock"
         % (m["base_changed"], m["camera_changed"], m["differ_from_stock"])),
        ("A6", "the falsifier: with the composition declined the same spec is the camera on stock",
         m["declined"] == m["alone"] == CAMERA_ALONE_SHA and m["declined"] != CAST_SHA
         and CAST_SHA.startswith(_cast_pin()),
         "declined %s == camera alone %s; the cast scenario pins %s"
         % (m["declined"][:12], m["alone"][:12], _cast_pin())),
        ("A7", "THE TWO-STEP WITH THE OTHER TEXEL ROWS LEFT ON builds the same reskin, on the page's "
               "own evidence",
         m["as_run"] == RESKIN_SHA and m["as_run_ok"]
         and m["as_run_from"] not in (STOCK_SHA, RECOLOUR_SHA)
         and "ACCEPTED ON THE PAGE'S OWN EVIDENCE" in m["as_run_note"]
         and m["as_run_from"][:16] in m["as_run_note"],
         "paint art exported from %s (not stock, not the recolour alone) -> %s; the art guard %s"
         % (m["as_run_from"][:12], m["as_run"][:12],
            "names that container and says why it accepted"
            if "ACCEPTED ON THE PAGE'S OWN EVIDENCE" in m["as_run_note"]
            else "did NOT accept on the page's evidence")),
    ]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=None,
                    help="a local-only folder for the fresh export (default: a new temp folder)")
    a = ap.parse_args(argv)
    root = Path(a.root) if a.root else Path(tempfile.mkdtemp(prefix="author-pass-gates-"))
    rows = gates(rebuild(root))
    for gid, title, ok, detail in rows:
        print("%s  %s %s" % ("PASS" if ok else "FAIL", gid, title))
        print("      %s" % detail)
    print("=" * 72)
    print("%d/%d gates pass   (art under %s)" % (sum(1 for r in rows if r[2]), len(rows), root))
    return 0 if all(r[2] for r in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
