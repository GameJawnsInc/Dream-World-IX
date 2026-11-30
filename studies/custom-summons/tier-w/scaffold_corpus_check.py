r"""TIER W -- every stock effect's scaffold, held to the corpus and not to a synthetic fixture.

    py scaffold_corpus_check.py                  # the recolour scaffold of all 372 effects
    py scaffold_corpus_check.py --texel          # ...and export-art's rows appended with --spec
    py scaffold_corpus_check.py --ef 186 --ef 38 # only these
    py scaffold_corpus_check.py --jobs 6

A scaffold is what an author starts from, on ANY stock summon.  A key or a comment that is right on
the test fixture and wrong on real data was shipped once (an `acknowledge_spill` key the build never
asks for, 2026-11-29) and caught only by somebody using it.  So a change to what a scaffold emits is
run over every container here before it merges.

For each effect, on its stock container out of the SCRATCH corpus:

  R1  the recolour scaffold PARSES and carries only keys the loader knows
  R2  as emitted it builds ZERO changed bytes
  R3  every palette row carries exactly one commented `hue_to`, and it is the row's own mean hue
  R4  with every commented `hue_to` switched on in place of its `hue_rotate` line, the spec still
      parses and still builds zero changed bytes
  R5  that `hue_to` is the IDENTITY on every palette, the rows a gate keeps switched off included
      (R4 cannot see those: a row that is off applies no transform)

and with `--texel` (it exports every page of every effect, about an hour):

  T1  `export-art --spec` appends its rows to the recolour scaffold; the result parses and carries
      only known keys
  T2  as appended it builds zero changed bytes, and the rows are the export's own
  T3  every appended `source` is a path RELATIVE to the spec that resolves to a file the export wrote

An effect with no page the texel lane can repaint is refused by `export-art` BY NAME; it is counted
apart, and its spec is checked to be byte for byte what it was.

Exit 0 only if every effect passes every check it was given.  Nothing is staged or deployed; decoded
art is written under `--root` (default: a fresh folder beside the SCRATCH corpus), never into the
checkout, and a passing effect's folder is removed as it finishes.
"""
from __future__ import annotations

import argparse
import glob
import os
import re
import shutil
import sys
import tempfile
import tomllib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_KIT = _HERE.parents[2] / "ff9mapkit"
sys.path.insert(0, str(_KIT))

CORPUS = "C:/gd/SCRATCH/summon-format"
HUE_TO = re.compile(r"^# hue_to = (\S+)")


def _effects(only=None):
    out = []
    for p in sorted(glob.glob(os.path.join(CORPUS, "ef*.bytes"))):
        m = re.fullmatch(r"ef(\d+)\.bytes", os.path.basename(p))
        if m and (not only or int(m.group(1)) in only):
            out.append((int(m.group(1)), p))
    return out


def check_one(job):
    """One effect.  Returns ``(effect, [failure lines], {counts})``."""
    ef, path, texel, root = job
    from ff9mapkit.summons import repaint as RP
    from ff9mapkit.summons import reskin as RS
    from tests.test_summon_reskin import swap_in_hue_to
    fails, n = [], {"palettes": 0, "rows_on": 0, "texel_rows": 0, "texel_pages": 0, "no_palette": 0,
                    "no_texel": 0}
    blob = Path(path).read_bytes()
    work = Path(root) / ("ef%03d" % ef)
    work.mkdir(parents=True, exist_ok=True)
    try:
        text, pmap = RS.scaffold(ef, blob=blob, source="(corpus)")
    except RS.ReskinError as e:
        if "declares NO CLUT palettes at all" in str(e):
            # a refusal BY NAME, and the right one: three stock effects (ef252, ef253, ef302) hold no
            # palette, so there is no recolour scaffold to hold to anything
            n["no_palette"] = 1
            shutil.rmtree(work, ignore_errors=True)
            return ef, [], n
        return ef, ["R1 scaffold refused: %s" % str(e)[:200]], n
    except Exception as e:                                        # the scaffold itself broke
        return ef, ["R1 scaffold raised %s: %s" % (type(e).__name__, str(e)[:200])], n
    n["palettes"] = len(pmap.palettes)
    spec_path = work / ("ef%03d_reskin.toml" % ef)

    def build(t, tag):
        spec_path.write_text(t, encoding="utf-8", newline="\n")
        try:
            spec = RS.load_spec(spec_path)                       # the fail-closed key check
        except Exception as e:
            fails.append("%s does not load: %s" % (tag, str(e)[:200]))
            return None
        if not spec["reskin"].get("target"):                     # a container with no palette at all
            return spec
        try:
            b = RS.build(spec, str(spec_path), blob=blob)
        except Exception as e:
            fails.append("%s does not build: %s: %s" % (tag, type(e).__name__, str(e)[:200]))
            return None
        if b.patched != blob:
            fails.append("%s changes %d byte(s) as emitted"
                         % (tag, sum(1 for x, y in zip(blob, b.patched) if x != y)))
        n["rows_on"] = sum(1 for t_ in b.targets if t_.enabled)
        return spec

    spec = build(text, "R1/R2 the scaffold")
    lines = text.splitlines()
    at = [i for i, ln in enumerate(lines) if ln == "hue_rotate = 0.0"]
    hinted = [i for i in at if i + 1 < len(lines) and HUE_TO.match(lines[i + 1])]
    if len(hinted) != len(pmap.palettes) or len(at) != len(hinted) + 1:
        fails.append("R3 %d palette row(s), %d `hue_rotate` line(s), %d with a commented hue_to"
                     % (len(pmap.palettes), len(at), len(hinted)))
    for pal, i in zip(pmap.palettes, hinted):
        mean = RS.palette_mean_hue(blob, pal)
        if float(HUE_TO.match(lines[i + 1]).group(1)) != mean:
            fails.append("R3 %s: the commented hue_to is not the row's mean hue" % pal.name)
        t = RS._transform_of({"hue_to": mean}, {}, pal.name, mean_hue=mean)
        if RS.apply_palette(blob, pal, t).changed:
            fails.append("R5 %s: hue_to at its own mean hue is not the identity" % pal.name)
    if spec is not None:
        build(swap_in_hue_to(text), "R4 the scaffold with hue_to switched on")
        spec_path.write_text(text, encoding="utf-8", newline="\n")     # back to the scaffold as emitted

    if texel and spec is not None:
        try:
            man = RP.export_art(blob, ef, work / "art", source="(corpus)", overlays=False,
                                append_to=spec_path)
        except RP.RepaintError as e:
            if "exports no texel art" in str(e):
                # a refusal BY NAME, and the right one: this container holds no page the texel lane
                # can repaint, so there is no row to append -- and the spec must be left as it was
                n["no_texel"] = 1
                if spec_path.read_text(encoding="utf-8") != text:
                    fails.append("T1 a REFUSED export-art --spec wrote the spec")
                if not fails:
                    shutil.rmtree(work, ignore_errors=True)
                return ef, fails, n
            fails.append("T1 export-art --spec refused: %s" % str(e)[:300])
            return ef, fails, n
        except Exception as e:
            fails.append("T1 export-art --spec raised %s: %s" % (type(e).__name__, str(e)[:300]))
            return ef, fails, n
        try:
            both = RP.load_spec(spec_path)
        except Exception as e:
            fails.append("T1 the appended spec does not load: %s" % str(e)[:300])
            return ef, fails, n
        rows = both["reskin"].get("texel") or []
        n["texel_rows"] += len(rows)
        # the export's own rows are the ones its scaffold beside the art carries LIVE: a page the
        # scaffold leaves as a commented block (it names why) arrives in the spec as that block
        scaf = tomllib.loads((work / "art" / RP.SCAFFOLD_NAME).read_text(encoding="utf-8"))
        want = [r["name"] for r in (scaf["reskin"].get("texel") or [])]
        exported = {e_["name"] for e_ in man["parts"]} | {e_["name"] for e_ in man["scenery"]}
        n["texel_pages"] += len(exported)
        if [r["name"] for r in rows] != want or man["appended"]["rows"] != len(want):
            fails.append("T2 the appended rows are not the export's: %d row(s) in the spec, %d in "
                         "the scaffold beside the art, %d reported"
                         % (len(rows), len(want), man["appended"]["rows"]))
        if set(want) - exported:
            fails.append("T2 %d row(s) name a page the export did not write" % len(set(want) - exported))
        if any(r.get("enabled", True) is not False for r in rows):
            fails.append("T2 an appended row is not `enabled = false`")
        for r in rows:
            for key in ("source", "source_paint"):
                if key in r:
                    src = Path(r[key])
                    if src.is_absolute() or not (spec_path.parent / src).is_file():
                        fails.append("T3 %s: `%s = %s` is not a relative path to an exported file"
                                     % (r["name"], key, r[key]))
        try:
            sb = RP.build_spec(both, str(spec_path), blob=blob)
            if sb.patched != blob:
                fails.append("T2 the appended spec changes %d byte(s) as emitted"
                             % sum(1 for x, y in zip(blob, sb.patched) if x != y))
        except Exception as e:
            fails.append("T2 the appended spec does not build: %s: %s"
                         % (type(e).__name__, str(e)[:300]))
    if not fails:
        shutil.rmtree(work, ignore_errors=True)                  # decoded art does not pile up
    return ef, fails, n


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--texel", action="store_true", help="also append export-art's rows (slow)")
    ap.add_argument("--ef", type=int, action="append", help="only this effect (repeatable)")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--root", default=None, help="a local-only folder for the specs and decoded art")
    a = ap.parse_args(argv)
    os.chdir(_KIT)                                                # `tests` resolves from the kit root
    # decoded stock art is local-only data: it goes beside the corpus it was read from, never into
    # the checkout, and a passing effect's folder is removed as it finishes
    if a.root:
        root = a.root
    else:
        os.makedirs(os.path.join(CORPUS, "scaffold-corpus"), exist_ok=True)
        root = tempfile.mkdtemp(prefix="run-", dir=os.path.join(CORPUS, "scaffold-corpus"))
    jobs = [(ef, p, a.texel, root) for ef, p in _effects(set(a.ef) if a.ef else None)]
    if not jobs:
        print("no corpus at %s" % CORPUS)
        return 2
    bad, tot = 0, {"palettes": 0, "rows_on": 0, "texel_rows": 0, "texel_pages": 0, "no_palette": 0,
                    "no_texel": 0}
    with ProcessPoolExecutor(max_workers=max(1, a.jobs)) as ex:
        for ef, fails, n in ex.map(check_one, jobs, chunksize=4):
            for k in tot:
                tot[k] += n[k]
            if fails:
                bad += 1
                for f in fails[:6]:
                    print("FAIL ef%03d  %s" % (ef, f))
    print("=" * 72)
    print("%d effect(s): %d pass, %d fail   | %d palette rows (%d live as emitted), %d effect(s) "
          "with no palette (the scaffold refuses them by name)%s   (root %s)"
          % (len(jobs), len(jobs) - bad, bad, tot["palettes"], tot["rows_on"], tot["no_palette"],
             ", %d texel rows appended for %d exported page(s), %d effect(s) with no texel "
             "art (export-art refuses them by name, the spec untouched)"
             % (tot["texel_rows"], tot["texel_pages"], tot["no_texel"]) if a.texel else "", root))
    if not bad and not a.root:
        try:
            os.rmdir(root)                                        # every effect passed: nothing is kept
        except OSError:
            pass
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
