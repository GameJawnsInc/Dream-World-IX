r"""THE ORDER CLAUSE, MEASURED -- does part byte k draw with entry k of the `so` record's arrays?

    py so_order.py records                 # the 126 multi-part records and their classes (reads the corpus only)
    py so_order.py run [--jobs 6]          # THE MEASUREMENT: the plugin, headless, on edited SCRATCH copies
    py so_order.py run --only 424,381      # ... some containers
    py so_order.py run --roll 3            # ... from another roll of the effect programs' dice (its own folder)
    py so_order.py run --caster enemy      # ... as an enemy casts (its own folder)
    py so_order.py show [--ef 424]         # print the report a run left
    py so_order.py table                   # the kit's table of measured records, as the run derives it

THE QUESTION
------------
A container's ``so`` record carries two arrays of P entries: P ``(tpage, clut)`` pairs, then P second pairs
(a texel displacement, u then v).  The format note says both are "selected by the primitive's part byte".
When this was written the kit had measured the ARITY of that twice and the ORDER never, so ``parts``
was a set everywhere in it.  The static attempt could only correlate: does a part's UV box fit entry
k's page better than another's.  It scored identity 63.3%, reversed 56.0%, random 59.4%.  (The kit has
since spent this measurement, at the edit scope: ``ff9mapkit.summons.part_order``, whose table
``so_order.py table`` prints and ``so_order_gates.py`` O8 holds to the run row for row.)

THE METHOD: AN INTERVENTION, NOT A CORRELATION
---------------------------------------------
The headless host runs the user's own effect plugin on any container bytes, and the plugin is what picks
the entry.  So the order is asked of the plugin directly, on SCRATCH copies of each container:

1. SENTINELS.  Every entry of every multi-part record gets a CLUT word of its own that nothing else in the
   container uses.  A primitive the plugin emits then says which ENTRY it was drawn with, by itself.
   CONTROL: with the sentinels mapped back, the whole primitive stream is byte-identical to stock's, so
   the sentinels moved nothing but the word they replaced.
2. FORCED PART BYTES.  For j = 0 .. P-1, every textured face of the record's model has its part byte set
   to j.  If the part byte selects the entry, every primitive of that model now carries ONE entry's
   sentinel, and which one is the order: identity says entry j.  CONTROL: with UVs, CLUT and tpage masked
   the stream is byte-identical to stock's, so forcing moved the binding and nothing else.
3. THE SECOND ARRAY.  The same forced run twice: once with the record's second array zeroed, once with pair
   k set to a mark of its own, ``(k + 1, 16 * (k + 1))``.  The two streams hold the same primitives in the
   same places, so the difference of their UV bytes, primitive by primitive, is the pair the plugin
   applied: identity says pair j, u from position 0 and v from position 1.
4. THE STOCK BYTES.  With sentinels only (stock part bytes), every primitive carrying entry k's sentinel is
   tied back to the model's own faces by its UV corners (less entry k's stock second pair): under a reading
   "part p draws with entry pi(p)" it must be one of the model's faces whose part byte is ``pi^-1(k)``.
   Scored for identity, reversed and every other permutation of P.
5. THE FALSIFIER -- A WRONG WORLD ON PURPOSE.  The same forced runs on a copy whose sentinel labels are
   written MIRRORED (entry k's label at file slot P-1-k).  The identity check must fail there, or step 2
   could not have failed and proves nothing.

WHAT THE VERDICTS ARE.  Per slot (record, j), for the first array: ``identity`` (every primitive of the
model carries entry j), ``unreached`` (the model draws and carries no entry of the record: the part byte
reads past the plugin's table), or ``other``.  For the second array: ``identity`` (pair j moved u and v),
``identity, v only`` (pair j moved v and nothing moved u: the draw applies no u half), or ``other``.

WHAT THE COMPARISON DOES NOT READ.  A packet has bytes nothing reads, and the plugin leaves in them
whatever its buffer held, which can be an earlier primitive's CLUT word -- so a sentinel shows through
where it means nothing.  They are masked before any stream is compared: the high halfword of the UV
words that carry neither CLUT nor tpage, the top byte of a gouraud packet's later colour words, and a
``DR_MOVE``'s fifth word.  Each was found by a control failing first.

WHAT IT DOES NOT REACH.  A record whose model emits no primitive in the run is not measured (a run is
one cast from one roll of the dice; ``--roll`` and ``--caster`` are the other casts).  Primitives, not
pixels: which entry a face is SUBMITTED with, which is the whole of the order clause; what the screen
then reads is the draw census's.

Everything this writes goes to ``C:\gd\SCRATCH\summon-format\repaint-w6b\so-order`` (edited containers,
primitive tables, the report).  Nothing is deployed and no kit file is touched.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import os
import struct
import subprocess
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.normpath(os.path.join(_HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(_REPO, "ff9mapkit"))

from ff9mapkit.summons import container as EC                    # noqa: E402
from ff9mapkit.summons import reskin as RSK                      # noqa: E402

assert os.path.normcase(os.path.abspath(RSK.__file__)).startswith(
    os.path.normcase(os.path.join(_REPO, "ff9mapkit"))), RSK.__file__

CORPUS = Path(r"C:\gd\SCRATCH\summon-format")
OUT = CORPUS / "repaint-w6b" / "so-order"
HEADLESS = os.path.join(_REPO, "studies", "custom-summons", "headless")

#: sentinel CLUT cells: the bottom rows of VRAM, 60 a row -- no container declares a palette there, and
#: a run asserts that no stock primitive carries one (``palette_release_prerun.py`` uses the same rows).
SENTINEL_Y0, SENTINEL_PER_ROW = 496, 60

#: the textured buckets a MODEL's faces are emitted in: packet code -> (name, corners)
TEXTURED = {0x2C: ("FT4", 4), 0x24: ("FT3", 3), 0x3C: ("GT4", 4), 0x34: ("GT3", 3)}

#: every textured polygon packet Memoria's renderer reads (``SFXRender.Add``; ``headless/raster.py``
#: ``FrameBuilder._add``): code -> (UV word indices, CLUT word, tpage word).  The last three are the
#: plugin's own codes -- the two blur quads and the point-filtered quad -- which no model face uses and
#: which still carry a CLUT word, a tpage word and two unused halfwords the comparison must not read.
POLY_LAYOUT = {
    0x24: ((2, 4, 6), 2, 4), 0x2C: ((2, 4, 6, 8), 2, 4),
    0x34: ((2, 5, 8), 2, 5), 0x3C: ((2, 5, 8, 11), 2, 5),
    0x44: ((2, 4, 6, 8), 2, 4), 0x48: ((2, 5, 8, 11), 2, 5), 0x4C: ((2, 4, 6, 8), 2, 4),
}

#: the colour words of a gouraud packet AFTER its first (``FrameBuilder._add``'s ``col`` indices): three
#: bytes of colour and a top byte nothing reads -- the first word's top byte is the packet code, these
#: are buffer leftovers like the unused UV halfwords
LATER_COLOUR_WORDS = {
    0x30: (2, 4), 0x38: (2, 4, 6),                              # G3, G4
    0x34: (3, 6), 0x3C: (3, 6, 9), 0x48: (3, 6, 9),             # GT3, GT4, the blur GT4
    0x50: (2,),                                                 # LINE_G2
}

#: bumped whenever the child's reading of a run changes, so ``--reuse`` never serves a table an older
#: reader wrote
INSTRUMENT = 4

#: a tpage word's ABR bits ride the FACE's flag byte, not the record's entry, so two faces drawn with one
#: entry can carry two tpage words.  Every tpage comparison here is under this mask.
TPAGE_MASK = 0x19F


def sentinel_word(n: int) -> int:
    x, y = 16 * (n % SENTINEL_PER_ROW), SENTINEL_Y0 + n // SENTINEL_PER_ROW
    assert y < 512, "out of sentinel rows"
    return (x // 16) | (y << 6)


def clut_y(word: int) -> int:
    """The VRAM line a CLUT word names."""
    return (word >> 6) & 0x1FF


def mark_pair(k: int) -> Tuple[int, int]:
    """The second-array mark of entry ``k``: a u and a v displacement no other entry of the record has."""
    return k + 1, 16 * (k + 1)


# =========================================================================== the records
@dataclass
class Face:
    part_off: int                 # absolute file offset of this face's part byte
    code: int                     # packet code of its bucket (0x2C / 0x24 / 0x3C / 0x34)
    part: int
    uv: Tuple[int, ...]           # (u0, v0, u1, v1, ...) as stored -- UNDISPLACED


@dataclass
class Rec:
    ef: int
    geom: int
    at: int
    res_id: int
    P: int
    parts: List[Tuple[int, int]]
    second: List[Tuple[int, int]]
    faces: List[Face] = field(default_factory=list)

    @property
    def hist(self) -> Dict[int, int]:
        return dict(sorted(Counter(f.part for f in self.faces).items()))

    @property
    def name(self) -> str:
        return "ef%03d record %#x" % (self.ef, self.at)

    def by_part(self) -> Dict[int, set]:
        out: Dict[int, set] = defaultdict(set)
        for f in self.faces:
            out[f.part].add((f.code, f.uv))
        return out


def _faces(blob: bytes, g) -> List[Face]:
    """Every TEXTURED face of a GEOM block, with the file offset of its part byte and its stored UVs."""
    out: List[Face] = []
    for mesh in g.meshes:
        pool = g.base + mesh.p_uv
        off = g.base + mesh.p_primitives
        for k, (name, code, stride, _c, _nv, nuv, _ncol, _rgb) in enumerate(EC.PRIM_TYPES):
            f = EC.PRIM_FIELDS[name]
            for _ in range(mesh.counts[k]):
                if "part" in f:
                    uv: List[int] = []
                    for o in f["uv"]:
                        w = struct.unpack_from("<H", blob, pool + 2 * struct.unpack_from("<H", blob, off + o)[0])[0]
                        uv += [w & 0xFF, w >> 8]
                    out.append(Face(off + f["part"], code, blob[off + f["part"]], tuple(uv)))
                off += stride
    return out


def records(blob: bytes, ef: int) -> List[Rec]:
    """The container's MULTI-PART ``so`` records (``P >= 2``), through the kit's own reader."""
    mp = EC.creature_package(blob)
    creature = mp.geom_offset if mp is not None else None
    owners = []
    for ch in EC.parse_header(blob, strict=False).chunks:
        for r in ch.resources:
            owners.append((r.offset, r.offset + r.nbytes + ((r.extra_sectors or 0) << 11), r.id))
    out: List[Rec] = []
    for g in EC.scan_geom(blob):
        if creature is not None and g.base == creature:
            continue
        rec = RSK.so_record(blob, g.base)
        if rec is None or rec["nparts"] < 2:
            continue
        rid = next((i for lo, hi, i in owners if lo <= g.base < hi), -1)
        out.append(Rec(ef, g.base, rec["at"], rid, rec["nparts"], list(rec["parts"]), list(rec["second"]),
                       _faces(blob, g)))
    return out


def corpus() -> Dict[int, Path]:
    out = {}
    for p in sorted(CORPUS.glob("ef[0-9][0-9][0-9].bytes")):
        out[int(p.name[2:5])] = p
    return out


def all_records() -> Dict[int, List[Rec]]:
    out = {}
    for ef, p in corpus().items():
        rs = records(p.read_bytes(), ef)
        if rs:
            out[ef] = rs
    return out


# =========================================================================== the edits
def edit(blob: bytes, recs: Sequence[Rec], *, force: Optional[int] = None, second: Optional[str] = None,
         mirror: bool = False) -> Tuple[bytes, Dict[int, Tuple[int, int]], Dict[int, int]]:
    """A SCRATCH copy of the container: sentinels on every entry of every multi-part record.

    ``force``  -- set the part byte of every textured face of each record with ``P > force`` to it.
    ``second`` -- ``"zero"`` zeroes each record's second array; ``"mark"`` writes :func:`mark_pair`.
    ``mirror`` -- THE WRONG WORLD: entry k's sentinel (and mark) is written at file slot ``P - 1 - k``.

    Returns ``(bytes, {sentinel word: (record index, entry)}, {sentinel word: the stock word it replaced})``.
    The entry in that map is the LABEL the measurement believes; under ``mirror`` it is deliberately not
    the file slot.
    """
    out = bytearray(blob)
    sent: Dict[int, Tuple[int, int]] = {}
    back: Dict[int, int] = {}
    n = 0
    for i, r in enumerate(recs):
        for k in range(r.P):
            slot = r.P - 1 - k if mirror else k
            w = sentinel_word(n)
            n += 1
            back[w] = struct.unpack_from("<H", blob, r.at + 10 + 4 * slot)[0]
            struct.pack_into("<H", out, r.at + 10 + 4 * slot, w)
            sent[w] = (i, k)
            if second is not None:
                a, b = (0, 0) if second == "zero" else mark_pair(k)
                struct.pack_into("<HH", out, r.at + 8 + 4 * r.P + 4 * slot, a, b)
        if force is not None and force < r.P:
            for f in r.faces:
                out[f.part_off] = force
    return bytes(out), sent, back


# =========================================================================== one plugin run (child process)
def _child(job_path: str) -> int:
    """Run the plugin on one container and write what the parent needs.  One process per run: the plugin
    keeps state, and an assert or a hang must be this run's verdict and nobody else's."""
    import numpy as np
    job = json.loads(Path(job_path).read_text(encoding="utf-8"))
    sys.path.insert(0, HEADLESS)
    import raster as R                                           # noqa: E402
    import sfx_host as H                                         # noqa: E402
    assert hasattr(H, "REQ_SKIP_CHANNEL"), "this host predates the request fix: its frames are not a cast's"
    blob = Path(job["container"]).read_bytes()
    back = {int(k): v for k, v in job["back"].items()}
    bin_dir, sha = H.resolve_bin(None)
    res = R.run(bin_dir, blob, job["ef"], frames=set(), keep_prims=True, roll=job.get("roll", 0),
                caster=job.get("caster", "player"))
    h_all, h_geo = hashlib.sha256(), hashlib.sha256()
    rows: List[tuple] = []
    cluts: set = set()
    pairs: Counter = Counter()
    n = 0
    for f in sorted(res["prim_log"]):
        for code, body, otz in res["prim_log"][f]:
            n += 1
            head = struct.pack("<iBi", f, code, otz)
            base = code & 0xFC
            if code == H.DR_MOVE:
                body = body[:16]                                # its fifth word is unused: buffer leftovers
            elif base in LATER_COLOUR_WORDS:
                ws = list(struct.unpack_from("<%dI" % (len(body) // 4), body))
                for i in LATER_COLOUR_WORDS[base]:
                    if i < len(ws):
                        ws[i] &= 0x00FFFFFF
                body = struct.pack("<%dI" % len(ws), *ws)
            if base in POLY_LAYOUT:                             # every base in it is textured
                uvw, ci, ti = POLY_LAYOUT[base]
                words = list(struct.unpack_from("<%dI" % (len(body) // 4), body))
                if max(uvw) < len(words):
                    tp, cw = words[ti] >> 16, words[ci] >> 16
                    cluts.add(cw)
                    pairs["%d,%d" % (tp & TPAGE_MASK, cw)] += 1
                    if cw in back:
                        uv = []
                        for i in uvw:
                            uv += [words[i] & 0xFF, (words[i] >> 8) & 0xFF]
                        rows.append((f, base, tp, cw) + tuple(uv) + (0,) * (8 - len(uv)))
                    mapped = list(words)
                    mapped[ci] = (words[ci] & 0xFFFF) | (back.get(cw, cw) << 16)
                    # the UV words of corners 2 and 3 carry an unused high halfword, and the plugin leaves
                    # whatever the packet buffer held there -- on a few packets an earlier primitive's CLUT
                    # word, so a sentinel shows through in bytes no reader of the packet uses.  Not compared.
                    for i in uvw:
                        if i not in (ci, ti):
                            mapped[i] &= 0xFFFF
                    h_all.update(head + struct.pack("<%dI" % len(mapped), *mapped))
                    for i in uvw:
                        words[i] = 0
                    h_geo.update(head + struct.pack("<%dI" % len(words), *words))
                    continue
            elif base in (H.SPRT, H.SPRT_8, H.SPRT_16) and code & 0x04 and len(body) >= 12:
                cluts.add(struct.unpack_from("<I", body, 8)[0] >> 16)
            h_all.update(head + body)
            h_geo.update(head + body)
    arr = np.asarray(rows, np.int32).reshape(-1, 12)
    np.save(job["out"] + ".npy", arr)
    Path(job["out"] + ".json").write_text(json.dumps({
        "ef": job["ef"], "tag": job["tag"], "frames": res["frames"], "faults": len(res["faults"]), "prims": n,
        "rows": int(arr.shape[0]), "h_all": h_all.hexdigest(), "h_geo": h_geo.hexdigest(),
        "cluts": sorted(cluts), "pairs": dict(pairs), "plugin_sha": sha, "roll": job.get("roll", 0),
        "instrument": INSTRUMENT,
        "caster": job.get("caster", "player"),
        "request_flgs": H.REQ_SKIP_CHANNEL}), encoding="utf-8")
    return 0


def _run_one(ef: int, tag: str, blob: bytes, back: Dict[int, int], d: Path, roll: int, timeout: float,
             reuse: bool, caster: str = "player") -> dict:
    """Write the edited container, run the plugin on it in a child, and return the child's summary."""
    d.mkdir(parents=True, exist_ok=True)
    base = d / tag
    meta = Path(str(base) + ".json")
    sha = hashlib.sha256(blob).hexdigest()
    if reuse and meta.exists() and Path(str(base) + ".npy").exists():
        m = json.loads(meta.read_text(encoding="utf-8"))
        if m.get("container_sha") == sha and m.get("instrument") == INSTRUMENT:
            return m
    cont = Path(str(base) + ".bytes")
    cont.write_bytes(blob)
    job = Path(str(base) + ".job.json")
    job.write_text(json.dumps({"ef": ef, "tag": tag, "container": str(cont), "out": str(base), "roll": roll,
                               "caster": caster, "back": {str(k): v for k, v in back.items()}}), encoding="utf-8")
    cp = subprocess.run([sys.executable, os.path.abspath(__file__), "--child", str(job)],
                        capture_output=True, text=True, timeout=timeout)
    if cp.returncode != 0:
        raise RuntimeError("the headless run %s of ef%03d failed:\n%s" % (tag, ef, (cp.stdout + cp.stderr)[-3000:]))
    m = json.loads(meta.read_text(encoding="utf-8"))
    m["container_sha"] = sha
    meta.write_text(json.dumps(m), encoding="utf-8")
    cont.unlink()                                               # an edited stock container: not kept
    return m


# =========================================================================== the analysis
def _load(d: Path, tag: str):
    import numpy as np
    return np.load(str(d / tag) + ".npy")


def _entry_counts(arr, sent: Dict[int, Tuple[int, int]], n_recs: int) -> List[Counter]:
    """Per record: how many emitted primitives carry each entry's sentinel."""
    import numpy as np
    out = [Counter() for _ in range(n_recs)]
    if arr.shape[0]:
        words, counts = np.unique(arr[:, 3], return_counts=True)
        for w, c in zip(words.tolist(), counts.tolist()):
            i, k = sent[w]
            out[i][k] += c
    return out


def _unsub(uv: Sequence[int], pair: Tuple[int, int], corners: int) -> Tuple[int, ...]:
    a, b = pair
    out: List[int] = []
    for c in range(corners):
        out += [(uv[2 * c] - a) & 0xFF, (uv[2 * c + 1] - b) & 0xFF]
    return tuple(out)


def stock_tie(rec: Rec, arr, sent_of: Dict[int, int]) -> dict:
    """STEP 4: tie the stock-part-byte stream to the model's own faces, and score every reading.

    ``sent_of`` is ``{sentinel word: entry}`` for this record.  A primitive carrying entry k's sentinel has
    k's stock second pair taken off its UV corners and is looked up among the model's faces: ``compat`` is
    the set of part bytes owning a face with those corners in that bucket.  A reading ``pi`` (part p draws
    with entry ``pi[p]``) EXPLAINS the primitive when ``pi^-1(k)`` is in ``compat``.
    """
    import numpy as np
    faces = rec.by_part()
    groups: List[Tuple[int, frozenset, int]] = []               # (entry, compat parts, primitives)
    tpage_bad = 0
    total = 0
    for w, k in sent_of.items():
        sub = arr[arr[:, 3] == w]
        if not sub.shape[0]:
            continue
        total += int(sub.shape[0])
        tpage_bad += int(((sub[:, 2] & TPAGE_MASK) != (rec.parts[k][0] & TPAGE_MASK)).sum())
        uniq, counts = np.unique(sub[:, [1] + list(range(4, 12))], axis=0, return_counts=True)
        for row, c in zip(uniq.tolist(), counts.tolist()):
            code = row[0]
            key = (code, _unsub(row[1:], rec.second[k], len(POLY_LAYOUT[code][0])))
            compat = frozenset(p for p, s in faces.items() if key in s)
            groups.append((k, compat, c))
    P = rec.P

    def score(pi: Sequence[int]) -> int:
        inv = {e: p for p, e in enumerate(pi)}
        return sum(c for k, compat, c in groups if inv[k] in compat)

    ident = tuple(range(P))
    perms = list(itertools.permutations(range(P)))
    scores = {pi: score(pi) for pi in perms}
    others = [s for pi, s in scores.items() if pi != ident]
    unmatched = sum(c for _k, compat, c in groups if not compat)
    # a primitive DECIDES when some reading explains it and some does not: its corners belong to faces of
    # some parts and not others
    present = set(faces)
    deciding = sum(c for _k, compat, c in groups if compat and compat != present)
    return {"prims": total, "tpage_mismatch": tpage_bad, "unmatched": unmatched, "deciding": deciding,
            "identity": scores[ident], "reversed": scores[tuple(reversed(ident))],
            "best_other": max(others), "mean_other": sum(others) / len(others),
            "n_readings": len(perms),
            "readings_tying_identity": sum(1 for s in others if s >= scores[ident])}


def second_verdict(applied: set, j: int, P: int) -> str:
    """What the marked run says the plugin did with the second array, for faces forced to part ``j``.

    ``identity`` -- every corner moved by pair j's mark, u and v; ``identity, v only`` -- every corner
    moved by pair j's v mark and by NOTHING in u (the pair's u half is not applied on this draw path);
    ``mirror`` -- by the mirrored pair's mark; ``other`` -- anything else.
    """
    a, b = mark_pair(j)
    if applied == {(a, b)}:
        return "identity"
    if applied == {(0, b)}:
        return "identity, v only"
    if P - 1 - j != j and applied == {mark_pair(P - 1 - j)}:
        return "mirror"
    return "other"


def _gained(meta: dict, stock: dict, sentinels) -> Dict[str, int]:
    """The ``(tpage, clut)`` pairs a run's stream holds MORE of than stock's, sentinels aside: what a
    forced face was drawn with when it took no entry of its record."""
    out = {}
    for k, n in meta["pairs"].items():
        if int(k.split(",")[1]) in sentinels:
            continue
        d = n - stock["pairs"].get(k, 0)
        if d > 0:
            tp, cw = (int(x) for x in k.split(","))
            out["%#x,%#x" % (tp, cw)] = d
    return out


def analyse(ef: int, recs: List[Rec], d: Path, metas: Dict[str, dict], sents: Dict[str, dict]) -> dict:
    """Everything the runs of one container say, per record and per slot."""
    import numpy as np
    maxP = max(r.P for r in recs)
    stock, sent = metas["stock"], metas["sent"]
    controls = {
        # the sentinels are words no stock primitive carries
        "sentinels_unused_by_stock": not (set(stock["cluts"]) & set(sents["sent"])),
        # ... and replacing them moved nothing else: mapped back, the stream is stock's
        "sentinel_stream_is_stock": sent["h_all"] == stock["h_all"],
        "frames_equal": all(m["frames"] == stock["frames"] for m in metas.values()),
        "faults": sum(m["faults"] for m in metas.values()),
        # forcing moved the binding and nothing else: UV, CLUT and tpage masked, the stream is stock's
        "forced_streams_are_stock": all(metas[t]["h_geo"] == stock["h_geo"] for t in metas if t != "stock"),
    }
    a_sent = _load(d, "sent")
    by_rec_sent = _entry_counts(a_sent, sents["sent"], len(recs))
    loaded = {}

    def arr(tag):
        if tag not in loaded:
            loaded[tag] = _load(d, tag)
        return loaded[tag]

    rows = []
    for i, r in enumerate(recs):
        stock_drawn = sum(by_rec_sent[i].values())
        row = {"ef": ef, "record": "%#x" % r.at, "geom": "%#x" % r.geom, "res_id": r.res_id, "P": r.P,
               "parts": ["%#x,%#x" % p for p in r.parts], "second": ["%#x,%#x" % p for p in r.second],
               "distinct_tpages": len({p[0] for p in r.parts}), "distinct_pairs": len(set(r.parts)),
               "distinct_second": len(set(r.second)), "part_hist": {str(k): v for k, v in r.hist.items()},
               "faces": len(r.faces),
               "by_entry_stock_parts": {str(k): v for k, v in sorted(by_rec_sent[i].items())}}
        # the model's primitives, counted where they are all labelled: a forced run.  Forcing moves no
        # primitive (the control above), so this is the model's own draw count in the stock cast too.
        forced_counts = [_entry_counts(arr("z%d" % j), sents["z%d" % j], len(recs))[i] for j in range(r.P)]
        drawn = max(sum(c.values()) for c in forced_counts)
        row["prims"] = drawn
        if not drawn:
            row["class"] = "not drawn"
            row["slots"] = []
            rows.append(row)
            continue
        # primitives of this model that carry NO entry of the record under the stock part bytes
        row["prims_outside_the_record"] = drawn - stock_drawn
        sent_of = {w: k for w, (ri, k) in sents["sent"].items() if ri == i}
        row["stock_tie"] = stock_tie(r, a_sent, sent_of)
        slots = []
        for j in range(r.P):
            z = arr("z%d" % j)
            c = forced_counts[j]
            s = {"entry": j, "stock_faces": r.hist.get(j, 0), "second_stock": "%#x,%#x" % r.second[j],
                 "forced": {str(k): v for k, v in sorted(c.items())}}
            words = [w for w, (ri, _k) in sents["z%d" % j].items() if ri == i]
            if not c:
                # the model draws (other forced runs show it), and with part byte j it takes NO entry
                s["first"] = s["second"] = "unreached"
                s["applied"] = {}
                s["drawn_with_instead"] = _gained(metas["z%d" % j], stock, set(sents["z%d" % j]))
            else:
                s["first"] = ("identity" if set(c) == {j} and c[j] == drawn else
                              "mirror" if set(c) == {r.P - 1 - j} and r.P - 1 - j != j else "other")
                # the second array: the same primitives in the same places, marked against zeroed
                zz = z[np.isin(z[:, 3], words)]
                m = arr("m%d" % j)
                mm = m[np.isin(m[:, 3], words)]
                if zz.shape == mm.shape and (zz[:, :4] == mm[:, :4]).all():
                    dd = (mm[:, 4:] - zz[:, 4:]) & 0xFF
                    tri = np.isin(zz[:, 1], [0x24, 0x34])
                    du = np.concatenate([dd[:, 0], dd[:, 2], dd[:, 4], dd[~tri, 6]])
                    dv = np.concatenate([dd[:, 1], dd[:, 3], dd[:, 5], dd[~tri, 7]])
                    pairs = Counter(zip(du.tolist(), dv.tolist()))
                    s["applied"] = {"%d,%d" % k: v for k, v in sorted(pairs.items())}
                    s["second"] = second_verdict(set(pairs), j, r.P)
                else:
                    s["applied"] = {"misaligned": int(zz.shape[0])}
                    s["second"] = "other"
            # THE WRONG WORLD: labels written mirrored.  The identity check is run on it unchanged.
            w = _entry_counts(arr("w%d" % j), sents["w%d" % j], len(recs))[i]
            s["wrong_world"] = {str(k): v for k, v in sorted(w.items())}
            s["wrong_world_passes_identity"] = bool(w) and set(w) == {j}
            s["wrong_world_reads_mirror"] = bool(w) and set(w) == {r.P - 1 - j}
            slots.append(s)
        row["slots"] = slots
        firsts = [s["first"] for s in slots]
        seconds = [s["second"] for s in slots]
        ok2 = ("identity", "identity, v only", "unreached")
        if all(f == "identity" for f in firsts) and all(x == "identity" for x in seconds):
            row["class"] = "identity"
        elif all(f == "identity" for f in firsts) and all(x == "identity, v only" for x in seconds):
            row["class"] = "identity, second pair's u half not applied"
        elif all(f in ("identity", "unreached") for f in firsts) and all(x in ok2 for x in seconds):
            row["class"] = "identity, entry %s unreached" % ",".join(str(s["entry"]) for s in slots
                                                                    if s["first"] == "unreached")
        else:
            row["class"] = "NOT identity"
        rows.append(row)
    return {"effect": ef, "max_P": maxP, "frames": stock["frames"], "controls": controls, "records": rows,
            "plugin_sha": stock["plugin_sha"], "roll": stock["roll"], "request_flgs": stock["request_flgs"],
            "caster": stock.get("caster", "player")}


# =========================================================================== the run
def tags(maxP: int) -> List[str]:
    return ["stock", "sent"] + [t % j for j in range(maxP) for t in ("z%d", "m%d", "w%d")]


def _edit_for(tag: str, blob: bytes, recs: Sequence[Rec]):
    if tag == "stock":
        return blob, {}, {}
    if tag == "sent":
        return edit(blob, recs)
    j = int(tag[1:])
    if tag[0] == "z":
        return edit(blob, recs, force=j, second="zero")
    if tag[0] == "m":
        return edit(blob, recs, force=j, second="mark")
    return edit(blob, recs, force=j, mirror=True)               # "w": the wrong world


def out_dir(roll: int = 0, caster: str = "player") -> Path:
    """One folder per roll of the dice and per caster; the bare ``rollN`` is a PLAYER's cast."""
    return OUT / ("roll%d%s" % (roll, "" if caster == "player" else "-" + caster))


def run(only: Optional[Sequence[int]] = None, jobs: int = 4, roll: int = 0, reuse: bool = False,
        timeout: float = 3600.0, caster: str = "player") -> dict:
    """Every run of every container through one pool (a container's runs are independent of each other)."""
    from concurrent.futures import ThreadPoolExecutor
    root = out_dir(roll, caster)
    work, plan = [], {}
    for ef, p in corpus().items():
        if only and ef not in only:
            continue
        blob = p.read_bytes()
        recs = records(blob, ef)
        if not recs:
            continue
        plan[ef] = (blob, recs)
        for tag in tags(max(r.P for r in recs)):
            work.append((ef, tag))
    # the longest containers first, so the pool's tail is short runs
    work.sort(key=lambda t: -len(plan[t[0]][0]))

    def one(job):
        ef, tag = job
        blob, recs = plan[ef]
        b, s, back = _edit_for(tag, blob, recs)
        return ef, tag, s, _run_one(ef, tag, b, back, root / ("ef%03d" % ef), roll, timeout, reuse, caster)

    metas: Dict[int, Dict[str, dict]] = defaultdict(dict)
    sents: Dict[int, Dict[str, dict]] = defaultdict(dict)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for ef, tag, s, m in pool.map(one, work):
            metas[ef][tag], sents[ef][tag] = m, s
    reps = []
    for ef in sorted(plan):
        d = root / ("ef%03d" % ef)
        rep = analyse(ef, plan[ef][1], d, metas[ef], sents[ef])
        (d / "report.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
        reps.append(rep)
    return summarise(reps, root, write=not only)


def load_reports(roll: int = 0, caster: str = "player") -> List[dict]:
    root = out_dir(roll, caster)
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(root.glob("ef[0-9][0-9][0-9]/report.json"))]


CONTROL_KEYS = ("sentinels_unused_by_stock", "sentinel_stream_is_stock", "frames_equal", "forced_streams_are_stock")


def summarise(reps: List[dict], root: Path, write: bool = True) -> dict:
    rows = [r for rep in reps for r in rep["records"]]
    drawn = [r for r in rows if r["class"] != "not drawn"]
    slots = [s for r in drawn for s in r["slots"]]
    reached = [s for s in slots if s["first"] != "unreached"]
    t = {
        "containers": len(reps), "records": len(rows), "slots": sum(r["P"] for r in rows),
        "P_hist": dict(sorted(Counter(r["P"] for r in rows).items())),
        "by_resource": dict(sorted(Counter(r["res_id"] for r in rows).items())),
        "records_naming_more_than_one_tpage": sum(1 for r in rows if r["distinct_tpages"] > 1),
        "drawn": len(drawn), "not_drawn": len(rows) - len(drawn),
        "drawn_slots": len(slots), "not_drawn_slots": sum(r["P"] for r in rows) - len(slots),
        "drawn_by_resource": dict(sorted(Counter(r["res_id"] for r in drawn).items())),
        "drawn_P_hist": dict(sorted(Counter(r["P"] for r in drawn).items())),
        "drawn_naming_more_than_one_tpage": sum(1 for r in drawn if r["distinct_tpages"] > 1),
        "class": dict(sorted(Counter(r["class"] for r in rows).items())),
        "slot_first": dict(sorted(Counter(s["first"] for s in slots).items())),
        "slot_second": dict(sorted(Counter(s["second"] for s in slots).items())),
        "forced_prims": sum(sum(s["forced"].values()) for s in slots),
        "forced_prims_on_entry_j": sum(s["forced"].get(str(s["entry"]), 0) for s in slots),
        "second_corners": sum(sum(v for k, v in s["applied"].items() if k != "misaligned") for s in slots),
        "second_corners_on_pair_j": sum(s["applied"].get("%d,%d" % mark_pair(s["entry"]), 0) for s in slots),
        "second_corners_on_pair_j_v_only": sum(
            s["applied"].get("0,%d" % mark_pair(s["entry"])[1], 0) for s in slots),
        "prims_outside_the_record": sum(r["prims_outside_the_record"] for r in drawn),
        "wrong_world_slots": len(reached),
        "wrong_world_passes_identity": sum(1 for s in reached if s["wrong_world_passes_identity"]),
        "wrong_world_reads_mirror": sum(1 for s in reached if s["wrong_world_reads_mirror"]),
        "wrong_world_records_passing_identity": sum(
            1 for r in drawn if all(s["wrong_world_passes_identity"] for s in r["slots"] if s["first"] != "unreached")),
        "tie_prims": sum(r["stock_tie"]["prims"] for r in drawn),
        "tie_identity": sum(r["stock_tie"]["identity"] for r in drawn),
        "tie_reversed": sum(r["stock_tie"]["reversed"] for r in drawn),
        "tie_best_other": sum(r["stock_tie"]["best_other"] for r in drawn),
        "tie_unmatched": sum(r["stock_tie"]["unmatched"] for r in drawn),
        "tie_deciding": sum(r["stock_tie"]["deciding"] for r in drawn),
        "tie_tpage_mismatch": sum(r["stock_tie"]["tpage_mismatch"] for r in drawn),
        "tie_records": sum(1 for r in drawn if r["stock_tie"]["prims"]),
        "tie_records_identity_explains_all": sum(
            1 for r in drawn if r["stock_tie"]["prims"] and r["stock_tie"]["identity"] == r["stock_tie"]["prims"]),
        "tie_records_identity_strictly_best": sum(
            1 for r in drawn if r["stock_tie"]["identity"] > r["stock_tie"]["best_other"]),
        "tie_records_with_a_tying_reading": sum(
            1 for r in drawn if r["stock_tie"]["prims"] and r["stock_tie"]["readings_tying_identity"]),
        "controls_ok": sum(1 for rep in reps
                           if all(rep["controls"][k] for k in CONTROL_KEYS) and not rep["controls"]["faults"]),
    }
    out = {"totals": t, "roll": reps[0]["roll"] if reps else None,
           "caster": reps[0].get("caster", "player") if reps else None,
           "plugin_sha": reps[0]["plugin_sha"] if reps else None,
           "request_flgs": reps[0]["request_flgs"] if reps else None}
    if write:
        (root / "summary.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


def kit_rows(roll: int = 0, caster: str = "player") -> List[Tuple[int, int, int, str]]:
    """THE KIT'S TABLE, RE-DERIVED: ``(effect, record offset, entries, halves)`` for every multi-part
    record the run measured -- the rows ``ff9mapkit.summons.part_order`` ships.

    A record is in the table when the plugin drew its model and every entry a part byte reaches read
    ``identity`` on the first array.  ``halves`` is what the second array's marks showed: ``"uv"`` (pair
    k moved u and v) or ``"v"`` (pair k moved v and nothing moved u).  A record the run did not draw is
    NOT in the table, and neither is one that read any other way.
    """
    rows = []
    for rep in load_reports(roll, caster):
        for r in rep["records"]:
            if r["class"] == "not drawn":
                continue
            reached = [s for s in r["slots"] if s["first"] != "unreached"]
            if not reached or any(s["first"] != "identity" for s in reached):
                continue
            kinds = {s["second"] for s in reached}
            if kinds == {"identity"}:
                halves = "uv"
            elif kinds == {"identity, v only"}:
                halves = "v"
            else:
                continue
            rows.append((rep["effect"], int(r["record"], 16), r["P"], halves))
    return sorted(rows)


def _print_table() -> None:
    rows = kit_rows()
    print("# %d rows -- (effect, record offset, entries, halves); `py so_order.py table`" % len(rows))
    line = "   "
    for ef, at, n, h in rows:
        cell = " (%d, %#x, %d, %r)," % (ef, at, n, h)
        if len(line) + len(cell) > 108:
            print(line)
            line = "   "
        line += cell
    print(line)


def _print_records() -> None:
    recs = all_records()
    rows = [r for rs in recs.values() for r in rs]
    print("%d multi-part records in %d containers, %d slots" % (len(rows), len(recs), sum(r.P for r in rows)))
    print("  P histogram        %s" % dict(sorted(Counter(r.P for r in rows).items())))
    print("  by resource id     %s" % dict(sorted(Counter(r.res_id for r in rows).items())))
    print("  >1 distinct tpage  %d" % sum(1 for r in rows if len({p[0] for p in r.parts}) > 1))
    print("  all pairs distinct %d" % sum(1 for r in rows if len(set(r.parts)) == r.P))
    print("  >1 distinct second %d" % sum(1 for r in rows if len(set(r.second)) > 1))
    print("  non-zero second pairs %d of %d slots"
          % (sum(1 for r in rows for s in r.second if s != (0, 0)), sum(r.P for r in rows)))
    print("  every part byte < P  %s" % all(max(r.hist) < r.P for r in rows if r.faces))
    for ef, rs in recs.items():
        print("  ef%03d  %s" % (ef, "  ".join("%#x:P%d" % (r.at, r.P) for r in rs)))


def _slot_word(s: dict) -> str:
    j = s["entry"]
    if s["first"] == "unreached":
        return "%d->NONE(%s)" % (j, " ".join(s["drawn_with_instead"]))
    return "%d->%s/%s" % (j, "+".join(s["forced"]), "+".join(s["applied"]))


def _print_report(rep: dict) -> None:
    c = rep["controls"]
    print("ef%03d  %d frames, roll %d, %s casts  controls: sentinels unused by stock %s | sentinel stream is "
          "stock's %s | forced streams are stock's %s | faults %d"
          % (rep["effect"], rep["frames"], rep["roll"], rep.get("caster", "player"), c["sentinels_unused_by_stock"],
             c["sentinel_stream_is_stock"], c["forced_streams_are_stock"], c["faults"]))
    for r in rep["records"]:
        if r["class"] == "not drawn":
            print("  %s P=%d  NOT DRAWN (%d faces)" % (r["record"], r["P"], r["faces"]))
            continue
        tie = r["stock_tie"]
        print("  %s P=%d  %s | forced part j -> entry/second pair: %s | wrong world reads %s | stock tie "
              "%d/%d identity, %d reversed, %d best other%s"
              % (r["record"], r["P"], r["class"], "  ".join(_slot_word(s) for s in r["slots"]),
                 " ".join("%d->%s" % (s["entry"], "+".join(s["wrong_world"]) or "none") for s in r["slots"]),
                 tie["identity"], tie["prims"], tie["reversed"], tie["best_other"],
                 (" | %d prims carry NO entry of the record" % r["prims_outside_the_record"])
                 if r["prims_outside_the_record"] else ""))


def _print_summary(s: dict) -> None:
    t = s["totals"]
    print("%d containers, %d multi-part records, %d slots (roll %s, %s casts, plugin %s, request flgs %s)"
          % (t["containers"], t["records"], t["slots"], s["roll"], s.get("caster", "player"),
             (s["plugin_sha"] or "")[:12], s["request_flgs"]))
    print("  drawn %d records (%d slots), not drawn %d (%d slots); controls clean on %d of %d containers"
          % (t["drawn"], t["drawn_slots"], t["not_drawn"], t["not_drawn_slots"], t["controls_ok"], t["containers"]))
    print("  FORCED PART BYTES, first array: slots %s; %d primitives, %d on entry j"
          % (t["slot_first"], t["forced_prims"], t["forced_prims_on_entry_j"]))
    print("  THE SECOND ARRAY: slots %s; %d corners, %d moved by pair j on both axes, %d by pair j's v half alone"
          % (t["slot_second"], t["second_corners"], t["second_corners_on_pair_j"],
             t["second_corners_on_pair_j_v_only"]))
    print("  STOCK BYTES: %d primitives on %d records, identity explains %d, reversed %d, the best other reading "
          "%d; %d decide, %d tie to no face; identity explains all on %d records, strictly best on %d, tied on %d; "
          "%d primitives carry no entry of their record"
          % (t["tie_prims"], t["tie_records"], t["tie_identity"], t["tie_reversed"], t["tie_best_other"],
             t["tie_deciding"], t["tie_unmatched"], t["tie_records_identity_explains_all"],
             t["tie_records_identity_strictly_best"], t["tie_records_with_a_tying_reading"],
             t["prims_outside_the_record"]))
    print("  THE WRONG WORLD: the identity check passes on %d of %d slots, %d of %d records; reads as the mirror on %d"
          % (t["wrong_world_passes_identity"], t["wrong_world_slots"], t["wrong_world_records_passing_identity"],
             t["drawn"], t["wrong_world_reads_mirror"]))
    print("  record classes: %s" % t["class"])


def main(argv=None) -> int:
    if len(sys.argv) > 2 and sys.argv[1] == "--child":
        return _child(sys.argv[2])
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("records")
    sub.add_parser("table")
    r = sub.add_parser("run")
    r.add_argument("--only", default="")
    r.add_argument("--jobs", type=int, default=4)
    r.add_argument("--roll", type=int, default=0)
    r.add_argument("--reuse", action="store_true", help="keep runs already on disk for the same edited bytes")
    r.add_argument("--caster", choices=("player", "enemy"), default="player",
                   help="who casts: an enemy's effect runs on its own timeline (its own folder)")
    s = sub.add_parser("show")
    s.add_argument("--ef", type=int, default=None)
    s.add_argument("--roll", type=int, default=0)
    s.add_argument("--caster", choices=("player", "enemy"), default="player")
    a = ap.parse_args(argv)
    if a.cmd == "records":
        _print_records()
        return 0
    if a.cmd == "table":
        _print_table()
        return 0
    if a.cmd == "run":
        only = [int(x) for x in a.only.split(",") if x.strip()]
        summ = run(only or None, jobs=a.jobs, roll=a.roll, reuse=a.reuse, caster=a.caster)
        for rep in load_reports(a.roll, a.caster):
            if not only or rep["effect"] in only:
                _print_report(rep)
        _print_summary(summ)
        return 0
    reps = load_reports(a.roll, a.caster)
    for rep in reps:
        if a.ef is None or rep["effect"] == a.ef:
            _print_report(rep)
    if a.ef is None:
        _print_summary(summarise(reps, out_dir(a.roll, a.caster), write=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
