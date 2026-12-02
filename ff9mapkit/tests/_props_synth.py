"""Synthetic prop GEOMs, containers and casts for the R5b placement tests (``summons.view.props``). No game byte.

* :func:`geom_block` -- a GEOM block from the format's own layout rules (``summons.container``): N bones, meshes
  of FT3 / FT4 / G4 faces with a no-cull flag each; :func:`ring` makes ``count`` faces of one kind;
* :func:`container` -- a container (the resource table ``parse_header`` walks) holding blocks in resources;
* :func:`record` -- a block as a slot's in-memory GEOM record: pointers relocated, the pool as drawn, plain or
  EXPLODED (one vertex per corner, in emission order);
* :func:`cast` -- a capture (through ``sfxhost.capture.build``) whose rows draw records: per draw an 8-byte
  separator and the draw's bone block (one 32-byte matrix per bone) in the gaps, then the packets the plugin's
  integer GTE (``gte.py``) puts the draw's faces at, each vertex on its own bone's matrix;
* :func:`arena_cast` -- a capture whose rows lay their arenas out item by item (the split's layouts): gap bytes,
  matrices and bone blocks with the slots linked at them, the creature's block by reference, packets, stale
  slot offsets.

Both list a row's packets (``cap.prims``) in ``emit`` order (:data:`EMITS`): the arena's, or reversed -- a real
capture lists them as the ordering table handed them back, not as the arena holds them, so a reading that
takes ``cap.prims`` order for arena order passes on ``"arena"`` and fails on ``"reversed"``. Each packet keeps
its arena offset (``prim_off``) either way.

The corner law and the skin are written again here, independently of ``props.py``: these helpers make what a
test expects."""
from __future__ import annotations

import hashlib
import math
import struct
from typing import Dict, List, Optional, Sequence, Tuple

from ff9mapkit.sfxhost import capture as CAP
from ff9mapkit.summons import container as EC
from ff9mapkit.summons.view import gte
from tests import _sfxcast_synth as SY

SECTOR = 0x800
ONE = 4096
#: the orders a cast lists each row's packets in (``cap.prims``): the arena's, or last written first
EMITS = ("arena", "reversed")
#: the face kinds the builder writes: kind -> (bucket index, corner count)
KINDS = {"FT4": (0, 4), "FT3": (1, 3), "G4": (4, 4)}
#: where a relocated in-memory pointer starts (the loader's PSX addresses)
RELOC = 0x80100000
#: an identity rotation, words
IDENT = (ONE, 0, 0, 0, ONE, 0, 0, 0, ONE)


def _a4(v: int) -> int:
    return (v + 3) & ~3


# ---------------------------------------------------------------- GEOM blocks
def ring(count: int, *, kind: str = "FT4", r0: float = 600.0, r1: float = 1200.0, z: int = 0,
         no_cull: bool = False, twist: float = 0.0):
    """``count`` faces of ``kind`` around a ring -> ``(verts, faces)``: quads between an inner and an outer
    circle (``FT4`` / ``G4``), or triangles (``FT3``) from the inner to the outer circle. Each face has its own
    vertices' angle range, so faces differ on screen."""
    n = max(count, 1)
    verts: List[Tuple[int, int, int]] = []
    faces = []
    for k in range(count):
        a, b = 2 * math.pi * k / n + twist, 2 * math.pi * (k + 0.8) / n + twist
        p = [(round(r0 * math.cos(a)), round(r0 * math.sin(a)), z),
             (round(r1 * math.cos(a)), round(r1 * math.sin(a)), z + 50),
             (round(r0 * math.cos(b)), round(r0 * math.sin(b)), z),
             (round(r1 * math.cos(b)), round(r1 * math.sin(b)), z + 50)]
        at = len(verts)
        if kind == "FT3":
            verts.extend(p[:3])
            faces.append((kind, (at, at + 1, at + 2), no_cull))
        else:
            verts.extend(p)
            faces.append((kind, (at, at + 1, at + 2, at + 3), no_cull))
    return verts, faces


def geom_block(meshes: Sequence[tuple], *, bones: int = 1, parents: Optional[Sequence[int]] = None,
               lengths: Optional[Sequence[int]] = None) -> bytes:
    """A GEOM block. ``meshes``: ``[(verts, faces)]`` or ``[(verts, faces, verts_per_bone)]``; ``verts`` are
    (x, y, z); ``faces`` are ``(kind, vertex indices, no_cull)`` with ``kind`` in :data:`KINDS`, written in
    BUCKET order (FT4, FT3, ..., G4 -- the order ``iter_primitives`` reads; within a kind, as given). With no
    runs every vertex is bone 0's. Sub-blocks follow the four chain identities ``scan_geom`` checks."""
    mc = len(meshes)
    p_mesh = 0x18 + 4 * (bones - 1)
    head = bytearray(p_mesh + 0x28 * mc)
    head[0:4] = bytes([0, 0, bones, mc])
    struct.pack_into("<IIIII", head, 4, 0x1357, 0x2468, 0x14, p_mesh, 0)
    for b in range(1, bones):
        par = parents[b - 1] if parents else b - 1
        ln = lengths[b - 1] if lengths else 100
        struct.pack_into("<HBB", head, 0x18 + 4 * (b - 1), ln & 0xFFFF, 0, par)
    body = bytearray()
    at = len(head)
    for mi, mesh in enumerate(meshes):
        verts, faces = mesh[0], mesh[1]
        vpb = list(mesh[2]) if len(mesh) > 2 else [len(verts)] + [0] * (bones - 1)
        assert len(vpb) == bones and sum(vpb) == len(verts), "verts_per_bone must cover the vertices"
        ordered = sorted(faces, key=lambda f: KINDS[f[0]][0])
        counts = [0] * 8
        for f in ordered:
            counts[KINDS[f[0]][0]] += 1
        prims, uv, col = bytearray(), [], []
        for kind, v, nc in ordered:
            assert len(v) == KINDS[kind][1]
            flag = 2 if nc else 0
            if kind == "FT4":
                rec = bytearray(0x18)
                struct.pack_into("<4H", rec, 0, *v)
                struct.pack_into("<4H", rec, 8, *range(len(uv), len(uv) + 4))
                rec[0x10:0x13] = bytes((128, 128, 128))
                rec[0x15] = flag
                uv.extend((16 * k) | (16 * k) << 8 for k in range(4))
            elif kind == "FT3":
                rec = bytearray(0x14)
                struct.pack_into("<3H", rec, 0, *v)
                rec[8:11] = bytes((128, 128, 128))
                struct.pack_into("<3H", rec, 0x0C, *range(len(uv), len(uv) + 3))
                rec[0x12] = flag
                uv.extend((16 * k) | (16 * k) << 8 for k in range(3))
            else:                                                   # G4
                rec = bytearray(0x18)
                struct.pack_into("<4H", rec, 0, *v)
                struct.pack_into("<4H", rec, 8, *range(len(col), len(col) + 4))
                rec[0x14] = flag
                col.extend(0x00808080 for _ in range(4))
            prims += rec
        p_vpb = at
        p_pos = _a4(p_vpb + 2 * bones)
        p_prim = _a4(p_pos + 8 * len(verts))
        p_uv = _a4(p_prim + len(prims))
        p_col = _a4(p_uv + 2 * len(uv))
        end = p_col + 4 * len(col)
        blk = bytearray(end - at)
        struct.pack_into("<%dH" % bones, blk, p_vpb - at, *vpb)
        for i, (x, y, z) in enumerate(verts):
            struct.pack_into("<4h", blk, p_pos - at + 8 * i, x, y, z, 0)
        blk[p_prim - at:p_prim - at + len(prims)] = prims
        if uv:
            struct.pack_into("<%dH" % len(uv), blk, p_uv - at, *uv)
        if col:
            struct.pack_into("<%dI" % len(col), blk, p_col - at, *col)
        d = p_mesh + 0x28 * mi
        struct.pack_into("<H", head, d, 0x5A5A)
        struct.pack_into("<8H", head, d + 2, *counts)
        struct.pack_into("<IIIII", head, d + 0x14, p_vpb, p_pos, p_prim, p_uv, p_col)
        body += blk
        at = _a4(end)
        body += bytes(at - (len(head) + len(body)))
    return bytes(head + body)


# ---------------------------------------------------------------- containers
def assemble(chunks) -> bytes:
    """``[(chunk index, [(resource id, payload), ...]), ...]`` -> a whole container, its table included."""
    head = bytearray(struct.pack("<h", len(chunks)))
    body = bytearray()
    for ci, resources in chunks:
        head += struct.pack("<hh", ci, len(resources))
        for rid, p in resources:
            n = max(1, -(-len(p) // SECTOR))
            head += struct.pack("<bbh", rid, 0, n)
            body += p + bytes(n * SECTOR - len(p))
    assert len(head) <= SECTOR
    return bytes(head.ljust(SECTOR, b"\x00") + body)


def container(resources: Sequence[Tuple[int, Sequence[bytes]]]) -> Tuple[bytes, List[int]]:
    """A one-chunk container: ``[(resource id, [GEOM block, ...]), ...]`` -> ``(blob, bases)``, each block at a
    16-byte-aligned offset behind 0x40 filler bytes in its resource, ``bases`` their absolute offsets in order."""
    payloads, rel = [], []
    for rid, blocks in resources:
        p = bytearray(b"\x77" * 0x40)
        for b in blocks:
            p += bytes(-len(p) % 16)
            rel.append((len(payloads), len(p)))
            p += b
        payloads.append((rid, bytes(p)))
    blob = assemble([(0, payloads)])
    starts = [r.offset for r in EC.parse_header(blob).chunks[0].resources]
    return blob, [starts[i] + off for i, off in rel]


def resource_start(blob: bytes, base: int) -> int:
    for r in EC.parse_header(blob).chunks[0].resources:
        if r.offset <= base < r.offset + r.nbytes:
            return r.offset
    raise ValueError("no resource holds %#x" % base)


def enc_of(blob: bytes, base: int, *, region: int = 1, load: int = 0x10000) -> int:
    """The in-memory address of the GEOM at ``base``: its resource loads whole at ``load`` (per resource) in
    ``region``, so the address is ``load + (base - resource start)``."""
    return (region << 24) | ((load + base - resource_start(blob, base)) & 0x3FFFFF)


# ---------------------------------------------------------------- in-memory records
def geom_faces(blob: bytes, base: int, exploded: bool = False) -> List[Tuple[int, Tuple[int, ...]]]:
    """``[(code, vertex indices)]`` in emission order: the container's, or EXPLODED -- one vertex per corner,
    the running corner count (meshes concatenated)."""
    g = EC.parse_geom(blob, base)
    out, at, corner = [], 0, 0
    for m in g.meshes:
        for f in EC.iter_primitives(blob, g, m):
            if exploded:
                out.append((f["code"], tuple(range(corner, corner + len(f["v"])))))
                corner += len(f["v"])
            else:
                out.append((f["code"], tuple(at + v for v in f["v"])))
        at += m.n_vert
    return out


def container_positions(blob: bytes, base: int, exploded: bool = False) -> List[Tuple[int, int, int]]:
    g = EC.parse_geom(blob, base)
    pool = [v[:3] for m in g.meshes for v in EC.vertices(blob, g, m)]
    if not exploded:
        return pool
    out, at = [], 0
    for m in g.meshes:
        for f in EC.iter_primitives(blob, g, m):
            out.extend(pool[at + v] for v in f["v"])
        at += m.n_vert
    return out


def vertex_bones(blob: bytes, base: int, exploded: bool = False) -> List[int]:
    """Each vertex's bone, meshes concatenated: the run-length skin (``verts_per_bone``: the first run on bone
    0, the next on bone 1, ...), or -- EXPLODED -- each corner its face vertex's bone (the kit's reading for a
    multi-bone exploded record, which no capture has measured)."""
    g = EC.parse_geom(blob, base)
    out = []
    for m in g.meshes:
        skin = [b for b, n in enumerate(m.verts_per_bone) for _ in range(n)]
        if exploded:
            for f in EC.iter_primitives(blob, g, m):
                out.extend(skin[v] for v in f["v"])
        else:
            out.extend(skin)
    return out


def record(blob: bytes, base: int, *, enc: int, positions: Optional[Sequence[Tuple[int, int, int]]] = None,
           exploded: bool = False) -> dict:
    """The block at ``base`` as a slot's in-memory record (``cap.geoms``): the header with every mesh pointer
    relocated, and the pool as drawn -- the container's, its corner expansion when ``exploded``, or
    ``positions``."""
    g = EC.parse_geom(blob, base)
    head = bytearray(blob[base:base + g.p_mesh_table + 0x28 * g.mesh_count])
    for mi in range(g.mesh_count):
        d = g.p_mesh_table + 0x28 * mi + 0x14
        ptrs = struct.unpack_from("<5I", head, d)
        struct.pack_into("<5I", head, d, *(RELOC + base + p for p in ptrs))
    struct.pack_into("<I", head, 0x14, RELOC + base)               # list head: relocated too
    if positions is None:
        positions = container_positions(blob, base, exploded)
    if exploded:
        nv = [sum(len(f["v"]) for f in EC.iter_primitives(blob, g, m)) for m in g.meshes]
    else:
        nv = [m.n_vert for m in g.meshes]
    assert sum(nv) == len(positions), "the positions do not fit the record's vertex counts"
    pool = b"".join(struct.pack("<4h", x, y, z, 0) for x, y, z in positions)
    return {"enc": enc, "head": bytes(head), "pool": pool, "nv": nv}


# ---------------------------------------------------------------- casts
def matrix_bytes(r9: Sequence[int], t3: Sequence[int]) -> bytes:
    return struct.pack("<9h2x3i", *r9, *t3)


def packet(code: int, pts: Sequence[Tuple[int, int]]) -> bytes:
    """A returned packet body of polygon ``code`` with its corners at ``pts`` (word 0: grey + code)."""
    xy = {0x24: (1, 3, 5), 0x2C: (1, 3, 5, 7), 0x38: (1, 3, 5, 7)}[code]
    words = [0] * (max(xy) + 1 + (1 if code in (0x24, 0x2C) else 0))
    words[0] = 0x808080 | code << 24
    for w, (x, y) in zip(xy, pts):
        words[w] = (x & 0xFFFF) | (y & 0xFFFF) << 16
    return struct.pack("<%dI" % len(words), *words)


def draw_packets(cam: dict, block: Sequence[tuple], positions, faces, bones: Optional[Sequence[int]] = None,
                 nudge: Sequence[Tuple[int, int]] = ((0, 0),)) -> List[bytes]:
    """Each face through the plugin's integer GTE, each vertex on its own bone's matrix (``block``: per bone
    ``(r9, t3)``; ``bones``: per position, default all bone 0): its packet, corners in face order, corner j
    moved by ``nudge[j % len(nudge)]`` pixels."""
    mr, mt = gte.matrix_from_words(cam["M"])
    lrt = []
    for r9, t3 in block:
        br, bt = gte.matrix_from_words(list(r9) + list(t3))
        lrt.append(gte.compose(mr, mt, br, bt))
    bones = bones if bones is not None else [0] * len(positions)
    scr = [gte.rtps(*lrt[b], p, cam["H"], cam["OFX"], cam["OFY"]) for p, b in zip(positions, bones)]
    return [packet(code, [(scr[c][0] + nudge[j % len(nudge)][0], scr[c][1] + nudge[j % len(nudge)][1])
                          for j, c in enumerate(cs)]) for code, cs in faces]


def _emitted(prims: list, offs: list, emit: str) -> Tuple[list, list]:
    """A row's packets and their arena offsets, listed in ``emit`` order (:data:`EMITS`)."""
    if emit not in EMITS:
        raise ValueError("an emit order the builder does not know: %r" % (emit,))
    return (prims[::-1], offs[::-1]) if emit == "reversed" else (prims, offs)


def cast(blob: bytes, records: Sequence[dict], ticks: Dict[int, Sequence[dict]], *, n: int = 6,
         turn: float = 0.3, effect: int = 999, emit: str = "arena"):
    """A capture of ``n`` orbit rows (``_sfxcast_synth.orbit_rows``, ``turn`` radians of yaw) whose prop columns
    draw ``records``, each row's packets listed in ``emit`` order.

    ``ticks`` maps a row to its draws, in arena order: ``{"slot", "record", "faces", "r9", "t3", "block",
    "packets_block", "bones", "anchor", "link", "m_off", "positions", "nudge"}`` -- ``faces``
    (``[(code, indices)]``, :func:`geom_faces`), ``positions`` (default: the record's pool) and ``bones`` (each
    position's bone, :func:`vertex_bones`; default all bone 0) are what the packets show, corners moved by
    ``nudge`` (:func:`draw_packets`); ``block`` the bone block in the draw's gap, per bone ``(r9, t3)``
    (default one bone: ``r9`` / ``t3``, identity at the origin), and the packets' too unless
    ``packets_block`` names another; ``anchor`` where the slot's matrix offset points in it --
    ``"first"`` (default) or ``"last"`` matrix; ``link`` (default True) puts that offset on the drawn block,
    ``m_off`` puts it anywhere else in the row's arena. Each draw: an 8-byte separator and the block (one
    gap), then its packets."""
    rows = SY.orbit_rows(n, turn=turn, last_repeats=False)
    per_row, extra = {}, []
    for i, r in enumerate(rows):
        cam = {"M": r["M"], "H": r["H"], "OFX": r["OFX"], "OFY": r["OFY"]}
        at, prims, offs, gaps, slots = 0, [], [], b"", []
        for d in ticks.get(i, ()):
            rec = records[d["record"]]
            block = d.get("block") or [(d.get("r9", IDENT), d.get("t3", (0, 0, 0)))]
            gaps += struct.pack("<iI", at, 8 + 32 * len(block)) + bytes(8)
            gaps += b"".join(matrix_bytes(r9, t3) for r9, t3 in block)
            link = len(block) - 1 if d.get("anchor", "first") == "last" else 0
            m_off = at + 8 + 32 * link
            at += 8 + 32 * len(block)
            pos = d.get("positions") or [v[:3] for v in struct.iter_unpack("<4h", rec["pool"])]
            for body in draw_packets(cam, d.get("packets_block") or block, pos, d["faces"], d.get("bones"),
                                     d.get("nudge", ((0, 0),))):
                prims.append((1, body))
                offs.append(at)
                at += 4 + len(body)
            slots.append({"slot": d["slot"], "data": True, "shade": 0, "drawoff": 0, "slice": 0,
                          "enc": rec["enc"], "parent_bone": 0, "geom": d["record"],
                          "m_off": d.get("m_off", m_off if d.get("link", True) else None),
                          "m": (list(block[link][0]), list(block[link][1])),
                          "anchor": None})
        per_row[i], offs = _emitted(prims, offs, emit)
        extra.append((at, offs, gaps, slots))
    SY.prims(rows, per_row)
    for r, (at, offs, gaps, slots) in zip(rows, extra):
        r["arena"] = {"start": SY.HALVES[0], "cursor": at, "view_pre": 1, "view": 1}
        r["prim_offs"] = struct.pack("<%di" % len(offs), *offs)
        r["gaps"] = gaps
        r["effslots"] = slots
        r["vram_sha"] = "00" * 32
    res = SY.result(rows, effect=effect)
    res.update({"geoms": [dict(g) for g in records], "vram_log": []})
    return CAP.build(res, container_sha256=hashlib.sha256(blob).hexdigest(), container_source="synthetic",
                     kit_version="test", container=blob)


def cams(n: int = 4, *, turn: float = 0.3) -> List[dict]:
    """The camera of each row :func:`arena_cast` (and :func:`cast`) builds with the same ``n`` and ``turn``: what
    a test projects its packets through (:func:`draw_packets`)."""
    return [{"M": r["M"], "H": r["H"], "OFX": r["OFX"], "OFY": r["OFY"], "frame": r["frame"]}
            for r in SY.orbit_rows(n, turn=turn, last_repeats=False)]


#: the 8 bytes the plugin leaves between draws: a separator ...
SEPARATOR = bytes(8)
#: ... or an unreturned draw-mode packet (its tag word, then a GP0 E1 texpage command, an invented page)
E1_TAIL = struct.pack("<II", 0x01FFFFFF, 0xE1000105)


def _slot(slot: int, record: int, records: Sequence[dict], m_off: int, m=None) -> dict:
    return {"slot": slot, "data": True, "shade": 0, "drawoff": 0, "slice": 0, "enc": records[record]["enc"],
            "parent_bone": 0, "geom": record, "m_off": m_off, "m": m or (list(IDENT), [0, 0, 0]), "anchor": None}


def arena_cast(blob: bytes, records: Sequence[dict], layout: Dict[int, Sequence[dict]], *, n: int = 4,
               nb: int = 0, turn: float = 0.3, effect: int = 999, emit: str = "arena"):
    """A capture of ``n`` orbit rows whose arenas are laid out item by item, in arena order (``layout``: row ->
    items; other rows' arenas are empty), each row's packets listed in ``emit`` order. Consecutive gap bytes
    form ONE gap; a packet ends it. Items:

    * ``{"gap": bytes}`` -- raw gap bytes (``SEPARATOR``, ``E1_TAIL``, junk);
    * ``{"matrix": (r9, t3), "slots": [(slot, record), ...]}`` -- one 32-byte matrix, the slots linked at it;
    * ``{"block": [(r9, t3), ...], "slots": [...], "at": k}`` -- a bone block, the slots linked at its matrix
      ``k`` (default 0; -1 the last);
    * ``{"creature": True, "drawn": bool, "laid": k}`` -- the creature's block of ``nb`` identity bones at
      ``t = (0, 0, 1000)`` (only ``k`` of them laid in the gap), its summon ``arena_off`` pointing there;
      ``drawn`` False keeps the drawn gate off (the pointer neither moved nor counted);
    * ``{"packets": [body, ...]}`` -- returned packets, each spanning its 4-byte tag and body;
    * ``{"stale": (slot, record, m_off)}`` -- a slot whose matrix offset is ``m_off``, wherever that lies."""
    rows = SY.orbit_rows(n, turn=turn, last_repeats=False)
    per_row, cols, cre = {}, [], {}
    for i in range(n):
        at, prims, offs, gaps, slots = 0, [], [], bytearray(), []
        gap: Optional[list] = None
        for item in layout.get(i, ()):
            if any(k in item for k in ("gap", "matrix", "block", "creature")):
                if gap is None:
                    gap = [at, bytearray()]
                if "gap" in item:
                    chunk = bytes(item["gap"])
                elif "matrix" in item:
                    chunk = matrix_bytes(*item["matrix"])
                    slots.extend(_slot(s, r, records, at, item["matrix"]) for s, r in item.get("slots", ()))
                elif "block" in item:
                    blk = item["block"]
                    k = item.get("at", 0) % len(blk)
                    chunk = b"".join(matrix_bytes(r9, t3) for r9, t3 in blk)
                    slots.extend(_slot(s, r, records, at + 32 * k, blk[k]) for s, r in item.get("slots", ()))
                else:
                    cre[i] = (at, item.get("drawn", True))
                    chunk = matrix_bytes(IDENT, (0, 0, 1000)) * item.get("laid", nb)
                gap[1] += chunk
                at += len(chunk)
                continue
            if gap is not None:
                gaps += struct.pack("<iI", gap[0], len(gap[1])) + gap[1]
                gap = None
            if "packets" in item:
                for body in item["packets"]:
                    prims.append((1, body))
                    offs.append(at)
                    at += 4 + len(body)
            elif "stale" in item:
                s, r, m_off = item["stale"]
                slots.append(_slot(s, r, records, m_off))
            else:
                raise ValueError("an arena item the builder does not know: %r" % sorted(item))
        if gap is not None:
            gaps += struct.pack("<iI", gap[0], len(gap[1])) + gap[1]
        per_row[i], offs = _emitted(prims, offs, emit)
        cols.append((at, offs, bytes(gaps), slots))
    SY.prims(rows, per_row)
    if cre:
        bones = [(list(IDENT), [0, 0, 1000])] * nb
        SY.creature(rows, {i: {"anchor": (list(IDENT), [0, 0, 0]), "bones": bones, "moved": drawn, "drew": drawn}
                           for i, (_off, drawn) in cre.items()})
        for i, (off, _drawn) in cre.items():
            rows[i]["summon"]["arena_off"] = off
    for r, (at, offs, gaps, slots) in zip(rows, cols):
        r["arena"] = {"start": SY.HALVES[0], "cursor": at, "view_pre": 1, "view": 1}
        r["prim_offs"] = struct.pack("<%di" % len(offs), *offs)
        r["gaps"] = gaps
        r["effslots"] = slots
        r["vram_sha"] = "00" * 32
    res = SY.result(rows, effect=effect)
    res.update({"geoms": [dict(g) for g in records], "vram_log": []})
    return CAP.build(res, container_sha256=hashlib.sha256(blob).hexdigest(), container_source="synthetic",
                     kit_version="test", container=blob, bone_count=nb if cre else None)
