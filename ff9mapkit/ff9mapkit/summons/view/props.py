r"""THE PROPS -- every GEOM a cast draws besides the creature (rings, discs, shards, Shiva's ice), placed draw
by draw. R5b of ``studies/summon-viewing-export/PLAN.md``; the module grows step by step with that build.

WHAT A PROP DRAW IS
-------------------
An effect slot draws a GEOM block (:mod:`ff9mapkit.summons.container`: bones, and meshes of POLY_* buckets) by
writing its bone MATRIX block into the tick's packet arena, then the packets its faces project to. The
capture (``sfxhost.capture`` minor 2) keeps every packet with its arena offset, the arena bytes no packet
covers (the GAPS, where the matrices live), each active slot's last-draw matrix, and each distinct GEOM a slot
drew AS IT SAT IN MEMORY (``cap.geoms``: header, vertex pool, vertices per mesh). Placing a prop is naming,
draw by draw, which container GEOM it is, with which matrix, and which packets it emitted.

THE JOIN LAW (:func:`join_records`, once per capture)
-----------------------------------------------------
Every in-memory record joins exactly ONE container GEOM, by the first tier that decides:

(a) ``pool``   -- the header signature (:func:`geom_signature`: bone and mesh counts, the BoneLink rows, each
    mesh descriptor's first 0x14 bytes -- never a pointer, which the loader relocates) plus the EXACT vertex
    pool, matched by one container GEOM.
(b) ``delta``  -- the address delta ``(enc & 0x3FFFFF) - base``, keyed by ``(enc >> 24, the container resource
    holding the GEOM)`` and LEARNED ONLY FROM (a) joins. One delta per REGION is not enough: Ark's region 0
    learns 5 (one per resource) and region 1 learns 2, and its most common delta per region leaves 35 of its
    71 records wrong or unresolved (ef227 2 of 14).
(c) ``faces``  -- each candidate's faces, through the record's own pool and its slots' linked matrices, matched
    against those draws' packets (:class:`_FaceScore`); the most informative faces matched wins. A lone
    candidate wins outright. ONE-BONE exploded twins always tie here -- their corners are their corner count
    alone, the positions the record's own, every corner on bone 0 -- so only the delta parts them (every
    exploded GEOM on the nine is one-bone). Multi-bone exploded twins can part here, through their corners'
    bones, which are the kit's unmeasured reading (THE EXPLODED LAW).
(d) ``lowest`` -- a tie keeps the lowest base, flagged ``twin_unresolved``.

The CANDIDATES are the record's header class narrowed to the members its bytes fit: the exact-pool members
when there are any (twins down to the pool: ef211 2, Ark 4, Shiva 14 -- the pool cannot part them, the
delta does), else every member the record's vertex counts fit, as is or EXPLODED. A delta that names a
member outside the candidates, or a key that learns two deltas, is a CONFLICT, noted. Measured on the
nine minor-2 captures: 409 of 409 records join with 0 conflicts -- 175 by the pool, 234 by the delta (ef211 2,
Shiva 228, Ark 4), none left to (c) or (d); one delta on every one of the 22 keys learned.

THE EXPLODED LAW
----------------
Shiva's animated pools (214 of its 242 records match no container pool) are runtime-EXPLODED meshes: the
record's vertex count EQUALS the GEOM's corner total and DIFFERS from its vertex count (43 -> 216, 91 -> 420).
The plugin re-targets only the positions pointer: the primitive, uv, colour and vertices-per-bone POINTERS
keep the GEOM's own offsets, and the vertices-per-bone WORDS there now sum to the corner total (the record's
vertex count is that sum) -- measured on all 214 exploded records, the positions pointer moved on 214 and the
other four on none. So each face indexes one vertex per corner, corner by corner in ``iter_primitives``
order: face k's corner j is ``3k + j`` in an all-triangle mesh, ``4k + j`` in an all-quad one, the running
corner count in a mixed one (meshes concatenated). Measured: the FIRST record of each of Shiva's 7 exploded
addresses equals its container GEOM's corner expansion (7 of 7, :func:`family_positions`); the 207 snapshots
after them are animated (0% of their positions occur in the container); the re-indexed container faces
explain 143 of the 145 exploded links. A plugin that also rewrote faces would need capture minor 3 (the
in-memory primitive arrays).

OPEN -- which bone a MULTI-bone exploded record's corners are drawn on is UNMEASURED: every exploded GEOM on
the nine is one-bone, and the capture keeps each mesh's rewritten vertex TOTAL, not its runs. The kit's
reading gives each corner its face vertex's bone; a run-length skin over corners in emission order could not
express that in general, so the reading may be wrong. :func:`join_records` notes every multi-bone exploded
join.

FAMILIES (:func:`families`)
---------------------------
One family per ``(GEOM, exploded)``: its faces, each face's corners in the family's vertex space (the record
pool's order: meshes concatenated), and each vertex's bone (the run-length rigid skin; exploded, each corner
its vertex's bone -- the OPEN reading above). A family's twins are kept for the node extras: the bytes that
cannot part them leave the texture choice to R5c.

THE SPLIT LAW (:func:`heads`, :func:`pre_packets`, per row)
-----------------------------------------------------------
A row's arena is its returned packets (each spanning its 4-byte tag and body, sorted by offset; one exactly
at the arena start is as legal as any) and its GAPS -- the bytes no packet covers, where every draw's matrix
block lies. A HEAD is a draw start: a block in a gap. The heads, in this order, each taking its bytes:

1. THE CREATURE, by reference only: ``[summon arena_off, +32 NB)`` wholly inside one of THIS row's gaps.
   Measured on the eight creatures of the nine: the test holds on all 2,165 rows the drawn gate
   (:func:`creature.drawn_at`) draws, and on one it does not draw (Ark row 1377, frame 1378: the same-address
   redraw its counter misses; 49 of the creature's bone matrices would be scan heads there). A block whose
   gap is shorter than it is the other arena half's (236 rows, none drawn) and is not the creature's. The
   creature's window is its own and no prop claims it; its 49-97 well-formed bone matrices are never heads.
2. LINK heads: a slot's last-draw matrix offset ``m_off`` whose 32 bytes lie inside one of this row's gaps (a
   matrix elsewhere in the arena is the other half's: R5a measured 8-71% of in-arena matrices overlapping a
   packet this row returned) and whose translation is under ``T_MAX`` (integer words are always finite).
   The translation test is the stale pointer's: 51 in-gap links on the nine (ef211 10, ef227 16, ef179 11,
   ef038 4, ef261 4, ef381 3, ef251 2, ef186 1) read UNRETURNED PACKET words there (``E1000220`` draw modes,
   ``3E`` polygon heads), and the packets after them are not the draw before's either (it matches 0 of the
   647 such polygons on ef227, 2 of 144 on ef186) -- they split nothing. Several slots on one offset are ONE head: at most one
   of them is real (a second-GEOM pass over the others found 0 extra draws in 365 tries). A link overlapping
   a block already taken is no head -- OPEN: Madeen's slots 8-10 point exactly at the creature's bone 20 and
   bone 0 matrices on 54 rows each, so whatever they draw lies in the creature's window.
3. SCAN heads: every 4-aligned 32-byte window inside a gap that is STRICTLY a draw matrix (:func:`strict`:
   translation under ``T_MAX``, largest column norm in ``[NORM_MIN, NORM_MAX]``, at least two live columns,
   live columns orthogonal within ``ORTHO`` -- identification-first's 19,672 identified draws, every one a
   head here, are at most 0.0111 off), outside every block taken. A link's own gap is scanned past its block:
   a second draw's matrix can follow it there (ef251 rows 377-383, 40 bytes after a link, each draw 105 faces
   matched; Ark 1) -- suppressing the link's "tail" would lose those 8 draws and no junk. Each gap is scanned
   from its END back, so of two OVERLAPPING strict windows the later is taken: a draw's matrix ends its gap,
   and the bytes before it can read as a strict window 4-12 bytes early. Measured on the 133 such pairs with
   packets after them (Ark 121), through identification-first's tiers: the later window identifies its draw
   on 115 (every one of them ending its gap), the earlier on none, neither on 18 -- the prototype's forward
   scan took the earlier one and lost those 115 draws.
4. MULTI-BONE candidates (``alts``): a ``bc``-bone draw's block is the ``bc`` matrices ENDING at its head's
   matrix (a scan head finds a block's last matrix: the one its packets follow; a block whose LAST bone fails
   the strict test is found only through a link), each only RELAXED-valid (:func:`relaxed`: a sheared or
   junk-scaled bone is still a bone). Its inner scan heads are swallowed -- a block lies in one gap, so their
   windows are empty. A linked multi-bone draw tries both anchorings: the slot's offset may name the block's
   first matrix or its last. ``bc`` comes from the joined records (a link: its slots' records; a scan head:
   every joined record of more than one bone). None on the nine: this rule is CI-proven only.

A head's WINDOW is the returned packets from its block's end to the next head, crossing every gap between:
a window cut at the next GAP shatters a draw whose semi-transparent faces each follow an unreturned 8-byte
``E1`` packet (identification-first: 0x3370c claimed 2 of its 1,591 faces that way). Packets before the
first head are ``pre`` (matrix-free runs, left to R7: 40,846 polygons on ef211, 71,353 on ef251, 71,715 on
Ark). The windows and ``pre`` partition each row's returned packets. Measured on the nine against
identification-first's split, every difference is a rule above: the 51 stale links, Ark's one creature
row, and one ef251 scan head a stale link had covered. Each of its 19,672 identified draws is a head here,
with the same window but for 13 that grew past a stale link that no longer splits them. On Ark (1,747 rows) the :class:`Arena` index takes
0.9 s and every row's heads 0.7 s.

Pure Python, stdlib only (the kit's base install has no numpy). Reads a capture; writes nothing.
"""
from __future__ import annotations

import bisect
import struct
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, FrozenSet, List, Optional, Sequence, Set, Tuple

from .. import container as EC
from . import gte

__all__ = [
    "E_MIN", "FRONT_MIN", "TOL", "INFORMATIVE_CROSS", "ORTHO", "T_MAX", "NORM_MIN", "NORM_MAX", "LIVE_NORM",
    "CLAMP", "PACKET_XY", "JOIN_TIERS", "FACE_SCORE_DRAWS",
    "Join", "Family", "Head", "Draw", "Placement", "Arena",
    "geom_signature", "corner_total", "packet_corners", "informative", "record_positions",
    "join_records", "families", "family_index", "family_positions",
    "relaxed", "strict", "heads", "pre_packets",
]

# ---------------------------------------------------------------- the constants (the design's, measured there)
#: a draw is accepted on at least this many INFORMATIVE faces matched (a wrong GEOM scored 0 of 15,232 on
#: ef227 and 0.05% on ef186 at this bar) ...
E_MIN = 3
#: ... and at least this share of its in-view informative front-class (or no-cull) faces matched (ID_MIN 0.8
#: would drop 629 verified Madeen draws, matched at 0.5-0.9)
FRONT_MIN = 0.5
#: a face matches a packet when every corner, in order, is within this many pixels
TOL = 1
#: a face carries evidence when its first three corners span at least this cross (px^2, twice the area):
#: clamped or collapsed faces match anything -- 14-47 chance matches per window for a wrong GEOM without it
INFORMATIVE_CROSS = 2
#: a scanned matrix's live columns are orthogonal within this cosine (the placed draws' worst is 0.0111)
ORTHO = 0.02
#: a matrix translation at or beyond this is not a draw's (Leviathan's junk 40-byte gaps)
T_MAX = 1 << 24
#: a scanned matrix's largest column norm lies in this range (1.0 = 4096 words)
NORM_MIN, NORM_MAX = 0.01, 16.0
#: a column at or below this norm is dead (a flattened axis: ef227 draws its rings at scale 0 along one): only
#: the live columns must be orthogonal, and a scanned matrix has at least two
LIVE_NORM = 0.02
#: the GTE's screen clamp: a corner on it says nothing about where the face was
CLAMP = (-1024, 1023)
#: polygon code (``body[3] & 0xFC``) -> the body words holding its screen corners, in corner order (word 0 is
#: the colour and code): the PSX polygons 0x20-0x3C, plus 0x44, 0x48 and 0x4C (the design's table)
PACKET_XY: Dict[int, Tuple[int, ...]] = {
    0x20: (1, 2, 3), 0x24: (1, 3, 5), 0x28: (1, 2, 3, 4), 0x2C: (1, 3, 5, 7),
    0x30: (1, 3, 5), 0x34: (1, 4, 7), 0x38: (1, 3, 5, 7), 0x3C: (1, 4, 7, 10),
    0x44: (1, 3, 5, 7), 0x48: (1, 4, 7, 10), 0x4C: (1, 3, 5, 7)}
#: the join tiers, in the order they decide
JOIN_TIERS = ("pool", "delta", "faces", "lowest")
#: the join's face score reads at most this many linked draws per lag, spread evenly over the record's links:
#: Ark's FIRST 32 links emit nothing on 21 of its 64 linked records (far links); spread, all 64 score >= E_MIN
FACE_SCORE_DRAWS = 32

_MATRIX = struct.Struct("<9h2x3i")          # one 32-byte MATRIX: 9 fp12 rotation words, pad, 3 translations

Block = Tuple[Tuple[int, ...], ...]          # per bone: 12 words (9 rotation, 3 translation)


# ---------------------------------------------------------------- the shapes
@dataclass(frozen=True)
class Join:
    """One in-memory record's container GEOM: its ``base``; the ``twins`` its bytes could also be (the other
    candidates, lowest first); the tier that decided (``JOIN_TIERS``); and whether the record is EXPLODED."""
    geom: int
    twins: Tuple[int, ...]
    how: str
    exploded: bool

    @property
    def twin_unresolved(self) -> bool:
        """Tier (d): nothing parted the twins; the lowest base was kept."""
        return self.how == "lowest"


@dataclass(frozen=True)
class Family:
    """One drawable shape: a container GEOM as is, or EXPLODED. ``faces`` are ``iter_primitives`` dicts (plus
    ``mesh``, the mesh index); ``corners[i]`` is face i's vertex indices in the family's vertex space (the
    record pool's order); ``bone_of[v]`` is vertex v's bone; ``twins`` the bases any of its joins could also be."""
    geom: int
    exploded: bool
    bones: int
    faces: Tuple[dict, ...]
    corners: Tuple[Tuple[int, ...], ...]
    bone_of: Tuple[int, ...]
    twins: Tuple[int, ...] = ()

    @property
    def key(self) -> Tuple[int, bool]:
        return self.geom, self.exploded

    @property
    def n_vert(self) -> int:
        return len(self.bone_of)


@dataclass(frozen=True)
class Head:
    """A draw start in one row's arena (THE SPLIT LAW): its own block ``[off, end)`` -- one matrix for a link
    or scan head, the creature's whole bone block -- its ``kind`` (creature | link | scan), that block's
    matrices (each 12 words: 9 rotation, 3 translation), the ``cap.effslots`` indices linked at it, its window
    (the ``cap.prims`` indices from its block's end to the next head, in arena order), and ``alts``: its
    multi-bone candidate blocks (each ``bc`` matrices; a link's at both anchorings), ``bc`` = ``len(block)``."""
    row: int
    off: int
    end: int
    kind: str
    block: Block
    slots: Tuple[int, ...]
    window: Tuple[int, ...]
    alts: Tuple[Block, ...] = ()

    def blocks(self, bc: int) -> Tuple[Block, ...]:
        """The blocks a ``bc``-bone candidate is read through at this head."""
        if bc == len(self.block):
            return (self.block,)
        return tuple(b for b in self.alts if len(b) == bc)


@dataclass(frozen=True)
class Draw:
    """One identified prop draw (identification, a later step): the family and record it drew, the slot
    behind it (None: found without one), the candidate tier, the record lag (1: an exploded record drawn one
    tick late), its matrices, and ``ties`` -- face index -> the ``cap.prims`` index it matched: R5c's binding
    truth."""
    row: int
    frame: int
    off: int
    family: int
    record: int
    slot: Optional[int]
    tier: str
    lag: int
    block: Block
    ties: Dict[int, int]
    evidence: int
    front: float


@dataclass
class Placement:
    """A capture's props, placed (a later step fills it)."""
    families: List[Family]
    joins: List[Optional[Join]]
    draws: List[Draw] = field(default_factory=list)
    misses: List[dict] = field(default_factory=list)
    creature_window: Dict[int, FrozenSet[int]] = field(default_factory=dict)
    pre: Dict[int, FrozenSet[int]] = field(default_factory=dict)
    counts: dict = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)


# ---------------------------------------------------------------- small readers
def geom_signature(head: bytes) -> Optional[Tuple[int, int, bytes, bytes]]:
    """A GEOM header's CLASS key: bone count, mesh count, the BoneLink rows, and each mesh descriptor's first
    0x14 bytes (the opaque word, the eight bucket counts, the zero byte, the OT bias). Every pointer is left
    out: the loader relocates them in memory. None for a header too short to hold its own tables."""
    if len(head) < 4:
        return None
    bc, mc = head[2], head[3]
    if bc == 0 or mc == 0:
        return None
    d0 = 0x18 + 4 * (bc - 1)
    if len(head) < d0 + 0x28 * mc:
        return None
    return (bc, mc, bytes(head[0x18:d0]),
            b"".join(bytes(head[d0 + 0x28 * i:d0 + 0x28 * i + 0x14]) for i in range(mc)))


def corner_total(mesh: EC.Mesh) -> int:
    """How many face corners a mesh has: an EXPLODED copy of it has exactly this many vertices."""
    return sum(mesh.counts[i] * EC.PRIM_TYPES[i][4] for i in range(8))


def packet_corners(body: bytes) -> Optional[Tuple[Tuple[int, int], ...]]:
    """A returned packet's screen corners, in order (signed 16-bit x, y), or None for a code the table does
    not hold or a body too short for it."""
    if len(body) < 4:
        return None
    words = PACKET_XY.get(body[3] & 0xFC)
    if not words or 4 * words[-1] + 4 > len(body):
        return None
    out = []
    for w in words:
        x, y = struct.unpack_from("<hh", body, 4 * w)
        out.append((x, y))
    return tuple(out)


def _cross(p: Sequence[Tuple[int, int]]) -> int:
    """The y-down screen cross of the first three corners (twice the signed area; > 0 is the front class)."""
    return (p[1][0] - p[0][0]) * (p[2][1] - p[0][1]) - (p[1][1] - p[0][1]) * (p[2][0] - p[0][0])


def informative(pts: Sequence[Tuple[int, int]]) -> bool:
    """A face whose screen corners carry evidence: none on the GTE clamp, and a cross of at least
    ``INFORMATIVE_CROSS`` over its first three corners."""
    if any(x in CLAMP or y in CLAMP for x, y in pts):
        return False
    return abs(_cross(pts)) >= INFORMATIVE_CROSS


def record_positions(rec: dict) -> Tuple[Tuple[int, int, int], ...]:
    """An in-memory record's vertex positions (x, y, z), meshes concatenated; the pool's fourth word is
    loaded into the GTE but never read."""
    return tuple(v[:3] for v in struct.iter_unpack("<4h", rec["pool"]))


def _pool(blob: bytes, g: EC.Geom) -> bytes:
    return b"".join(blob[g.base + m.p_positions:g.base + m.p_positions + 8 * m.n_vert] for m in g.meshes)


def _fit(rec: dict, g: EC.Geom) -> Optional[bool]:
    """THE EXPLODED LAW, per record and GEOM: False -- the record's vertex counts are the GEOM's (as is); True
    -- they are its corner totals and not its vertex counts (exploded); None -- the record is not this GEOM."""
    nv = [int(n) for n in rec["nv"]]
    if nv == [m.n_vert for m in g.meshes]:
        return False
    if nv == [corner_total(m) for m in g.meshes]:
        return True
    return None


def _faces_in_range(blob: bytes, g: EC.Geom) -> bool:
    """Every face indexes its own mesh's vertices (0 container faces past their mesh on the nine)."""
    return all(max(f["v"]) < m.n_vert for m in g.meshes for f in EC.iter_primitives(blob, g, m))


def _resources(blob: bytes) -> List[Tuple[int, int]]:
    """``[(offset, end)]`` of every resource payload, from the container's own table."""
    cont = EC.parse_header(blob, strict=False)
    return [(r.offset, r.offset + r.nbytes) for ch in cont.chunks for r in ch.resources]


def _resource_of(spans: List[Tuple[int, int]], base: int) -> Optional[int]:
    for lo, hi in spans:
        if lo <= base < hi:
            return lo
    return None


# ---------------------------------------------------------------- the face score (join tier c)
class _FaceScore:
    """The join's tier (c): a candidate's faces through the record's pool and each linked draw's matrix block,
    matched corner-ordered within ``TOL`` against that draw's packets -- from the block on, up to the row's
    next linked matrix. A LINK is a slot matrix inside one of its row's gaps (a matrix elsewhere in the arena
    is not proof of a draw this tick). An exploded record is drawn one tick LATE, so a record's draws are read
    at lag 0 (the slot names it on the row) and lag 1 (it named it on the row before); its score is the better
    lag's total of informative faces matched (Shiva's exploded records: lag 1 the better on 200 of 214, equal
    on 14). Measured as a control on the nine, where no record needs this tier: against every other family of
    its vertex count (its twins aside), a record's own family never scores lower -- above all of them on 77
    of 124 records, tied on 47 (Ark: 39 above, 10 tied, of 49), every tie with a family whose faces index the same
    vertices: the score projects the record's own positions, so it is pool-blind and such siblings are
    tier (d)'s. Blinded to its delta, every twin the delta parts ties here (ef038 140, ef211 2, Ark 4).
    Built once per capture, lazily."""

    def __init__(self, cap):
        self.cap = cap
        self.gaps: Dict[int, List[Tuple[int, bytes]]] = defaultdict(list)
        for row, off, data in cap.gaps or ():
            self.gaps[row].append((off, data))
        self.packets: Dict[int, List[Tuple[int, int]]] = defaultdict(list)
        for i, ((row, _otz, _body), off) in enumerate(zip(cap.prims or (), cap.prim_off or ())):
            if off >= 0:
                self.packets[row].append((off, i))
        for v in self.packets.values():
            v.sort()
        named: Dict[Tuple[int, int], int] = {}
        for s in cap.effslots or ():
            named[(s["row"], s["slot"])] = s["geom"]
        self.links: Dict[int, List[List[Tuple[int, int]]]] = defaultdict(lambda: [[], []])
        self.link_offs: Dict[int, List[int]] = defaultdict(list)
        for s in cap.effslots or ():
            row, m_off = s["row"], s["m_off"]
            if m_off < 0 or self._gap_at(row, m_off, 32) is None:
                continue
            self.link_offs[row].append(m_off)
            for lag, rec in ((0, s["geom"]), (1, named.get((row - 1, s["slot"]), -1))):
                if rec >= 0:
                    self.links[rec][lag].append((row, m_off))
        for v in self.link_offs.values():
            v.sort()
        self._windows: Dict[Tuple[int, int], Dict[Tuple[int, int], List[Tuple[int, tuple]]]] = {}

    def _gap_at(self, row: int, lo: int, n: int) -> Optional[Tuple[int, bytes]]:
        for off, data in self.gaps.get(row, ()):
            if off <= lo and lo + n <= off + len(data):
                return off, data
        return None

    def _blocks(self, row: int, m_off: int, bc: int) -> List[Block]:
        """The draw's bone block, read from the gap: ``bc`` matrices starting at the linked matrix, or ending
        with it (a multi-bone draw's anchoring is not known here: both are tried)."""
        out = []
        for start in sorted({m_off, m_off + 32 - 32 * bc}):
            gap = self._gap_at(row, start, 32 * bc)
            if gap is None:
                continue
            off, data = gap
            out.append(tuple(_MATRIX.unpack_from(data, start - off + 32 * b) for b in range(bc)))
        return out

    def _window(self, row: int, m_off: int) -> Dict[Tuple[int, int], List[Tuple[int, tuple]]]:
        """The draw's packets by first corner: from the linked block on, up to the row's next linked matrix."""
        got = self._windows.get((row, m_off))
        if got is not None:
            return got
        offs = self.link_offs[row]
        nxt = next((o for o in offs if o > m_off), None)
        idx: Dict[Tuple[int, int], List[Tuple[int, tuple]]] = defaultdict(list)
        self._windows[(row, m_off)] = idx
        for off, i in self.packets.get(row, ()):
            if off < m_off + 32 or (nxt is not None and off >= nxt):
                continue
            c = packet_corners(self.cap.prims[i][2])
            if c:
                idx[c[0]].append((i, c))
        return idx

    def score(self, k: int, fam: Family, positions: Sequence[Tuple[int, int, int]]) -> int:
        """Record ``k`` drawn as ``fam`` with ``positions``: informative faces matched over its linked draws,
        the better lag's total (each draw's better anchoring)."""
        best = 0
        for lag in (0, 1):
            total = 0
            for row, m_off in _spread(self.links[k][lag], FACE_SCORE_DRAWS):
                blocks = self._blocks(row, m_off, fam.bones)
                if not blocks:
                    continue
                window = self._window(row, m_off)
                total += max(_evidence(self.cap.camera[row], b, fam, positions, window) for b in blocks)
            best = max(best, total)
        return best


def _spread(items: Sequence, n: int) -> list:
    """At most ``n`` of ``items``, evenly spaced, first and last included."""
    if len(items) <= n:
        return list(items)
    if n <= 1:
        return list(items[:n])
    return [items[round(i * (len(items) - 1) / (n - 1))] for i in range(n)]


def _project(cam: dict, block: Block, fam: Family, positions: Sequence[Tuple[int, int, int]]):
    """Every family vertex through the plugin's integer GTE: ``(sx, sy, z)``, each on its own bone's matrix."""
    mr, mt = gte.matrix_from_words(cam["M"])
    lrt = {}
    out = []
    for v, p in enumerate(positions):
        b = fam.bone_of[v]
        if b not in lrt:
            br, bt = gte.matrix_from_words(block[b])
            lrt[b] = gte.compose(mr, mt, br, bt)
        lr, lt = lrt[b]
        out.append(gte.rtps(lr, lt, p, cam["H"], cam["OFX"], cam["OFY"]))
    return out


def _evidence(cam: dict, block: Block, fam: Family, positions, window, *, tol: int = TOL) -> int:
    """Informative faces matched, each packet claimed once."""
    if len(positions) != fam.n_vert:
        return 0
    scr = _project(cam, block, fam, positions)
    claimed: Set[int] = set()
    ev = 0
    for cs in fam.corners:
        if max(cs) >= len(scr) or all(scr[c][2] <= 0 for c in cs):
            continue
        pts = [(scr[c][0], scr[c][1]) for c in cs]
        if not informative(pts):
            continue
        x0, y0 = pts[0]
        hit = None
        for ex in range(-tol, tol + 1):
            for ey in range(-tol, tol + 1):
                for pi, xy in window.get((x0 + ex, y0 + ey), ()):
                    if pi in claimed or len(xy) != len(pts):
                        continue
                    if all(abs(xy[j][0] - pts[j][0]) <= tol and abs(xy[j][1] - pts[j][1]) <= tol
                           for j in range(len(pts))):
                        hit = pi
                        break
                if hit is not None:
                    break
            if hit is not None:
                break
        if hit is not None:
            claimed.add(hit)
            ev += 1
    return ev


# ---------------------------------------------------------------- the join
def join_records(cap, *, notes: Optional[List[str]] = None) -> List[Optional[Join]]:
    """THE JOIN LAW (module docstring): each ``cap.geoms`` record -> its container GEOM, or None where its
    header class is empty or none of its members fits the record (noted). Conflicts are noted in ``notes``
    (a key that learns two deltas; a delta naming a member outside the candidates)."""
    if cap.container is None or cap.geoms is None:
        raise ValueError("a capture without its container and in-memory GEOMs (a props run, minor 2) "
                         "has no records to join")
    say = notes.append if notes is not None else (lambda _m: None)
    blob = cap.container
    spans = _resources(blob)
    members: Dict[tuple, List[Tuple[EC.Geom, bytes]]] = defaultdict(list)
    for g in EC.scan_geom(blob):
        sig = geom_signature(blob[g.base:g.base + g.p_mesh_table + 0x28 * g.mesh_count])
        if sig is None:
            continue
        if not _faces_in_range(blob, g):         # never a candidate: no draw of it could be placed
            say("container GEOM %#x has a face past its mesh's vertices: not a join candidate" % g.base)
            continue
        members[sig].append((g, _pool(blob, g)))
    joins: List[Optional[Join]] = [None] * len(cap.geoms)
    learned: Dict[Tuple[int, Optional[int]], Set[int]] = defaultdict(set)
    pending = []
    for k, rec in enumerate(cap.geoms):
        sig = geom_signature(rec["head"])
        cls = members.get(sig, []) if sig is not None else []
        exact = [g for g, pool in cls if pool == rec["pool"] and _fit(rec, g) is False]
        if len(exact) == 1:
            g = exact[0]
            joins[k] = Join(g.base, (), "pool", False)
            learned[(rec["enc"] >> 24, _resource_of(spans, g.base))].add((rec["enc"] & 0x3FFFFF) - g.base)
            continue
        if exact:
            cands = [(g, False) for g in exact]
        else:
            cands = [(g, x) for g, _p in cls for x in [_fit(rec, g)] if x is not None]
        pending.append((k, cls, cands))
    for (hi, res), ds in sorted(learned.items(), key=lambda kv: (kv[0][0], kv[0][1] or -1)):
        if len(ds) > 1:
            say("join conflict: region %d, resource %s learned %d deltas (%s)"
                % (hi, "?" if res is None else hex(res), len(ds), ", ".join(hex(d) for d in sorted(ds))))
    faces: Optional[_FaceScore] = None
    fams: Dict[Tuple[int, bool], Family] = {}
    for k, cls, cands in pending:
        rec = cap.geoms[k]
        if not cands:
            say("record %d (enc %#x) fits none of the %d container GEOMs of its header class"
                % (k, rec["enc"], len(cls)))
            continue
        hi, lo = rec["enc"] >> 24, rec["enc"] & 0x3FFFFF
        named = {g.base for g, _p in cls if lo - g.base in learned.get((hi, _resource_of(spans, g.base)), ())}
        bases = {g.base for g, _x in cands}
        if named - bases:
            say("join conflict: record %d (enc %#x) -- the delta names %s, which its bytes do not fit"
                % (k, rec["enc"], ", ".join(hex(b) for b in sorted(named - bases))))
        hits = [(g, x) for g, x in cands if g.base in named]
        if len(hits) == 1:
            g, x = hits[0]
            joins[k] = Join(g.base, tuple(sorted(bases - {g.base})), "delta", x)
            continue
        contest = sorted(hits or cands, key=lambda c: c[0].base)
        if len(contest) == 1:
            g, x = contest[0]
            joins[k] = Join(g.base, tuple(sorted(bases - {g.base})), "faces", x)
            continue
        if faces is None:
            faces = _FaceScore(cap)
        pos = record_positions(rec)
        scores = []
        for g, x in contest:
            fam = fams.get((g.base, x))
            if fam is None:
                fam = fams[(g.base, x)] = _family(blob, g, x, ())
            scores.append(faces.score(k, fam, pos))
        top = max(scores)
        tied = [c for c, s in zip(contest, scores) if s == top]
        g, x = tied[0]
        how = "faces" if len(tied) == 1 else "lowest"
        joins[k] = Join(g.base, tuple(sorted(bases - {g.base})), how, x)
    # THE EXPLODED LAW's OPEN half, said where it is spent: a multi-bone exploded join rests on an unmeasured
    # reading of its corners' bones (and so may its tier (c) pick)
    bone_count = {g.base: g.bone_count for cls in members.values() for g, _p in cls}
    for base in sorted({j.geom for j in joins if j is not None and j.exploded and bone_count[j.geom] > 1}):
        say("GEOM %#x joins EXPLODED on %d bones: its corners' bones are the kit's unmeasured reading "
            "(each corner its face vertex's bone)" % (base, bone_count[base]))
    return joins


# ---------------------------------------------------------------- families
def _family(blob: bytes, g: EC.Geom, exploded: bool, twins: Tuple[int, ...]) -> Family:
    faces: List[dict] = []
    corners: List[Tuple[int, ...]] = []
    bone_of: List[int] = []
    for mi, m in enumerate(g.meshes):
        bones = EC.bone_of_vertex(m)
        at = len(bone_of)                        # this mesh's first vertex in the family's space
        for f in EC.iter_primitives(blob, g, m):
            v = f["v"]
            if max(v) >= m.n_vert:
                raise EC.ContainerError("GEOM %#x mesh %d: a face indexes vertex %d of %d"
                                        % (g.base, mi, max(v), m.n_vert))
            if exploded:                         # THE EXPLODED LAW: one vertex per corner, in emission order
                n0 = len(bone_of)
                corners.append(tuple(range(n0, n0 + len(v))))
                bone_of.extend(bones[i] for i in v)  # each corner its vertex's bone: the OPEN reading
            else:
                corners.append(tuple(at + i for i in v))
            faces.append(dict(f, mesh=mi))
        if not exploded:
            bone_of.extend(bones)
    return Family(g.base, exploded, g.bone_count, tuple(faces), tuple(corners), tuple(bone_of), tuple(twins))


def families(container: bytes, joins: Sequence[Optional[Join]]) -> List[Family]:
    """One :class:`Family` per ``(GEOM, exploded)`` the joins name, ordered by that key; each carries the
    union of its joins' twins."""
    twins: Dict[Tuple[int, bool], Set[int]] = defaultdict(set)
    for j in joins:
        if j is not None:
            twins[(j.geom, j.exploded)].update(j.twins)
    out = []
    for base, exploded in sorted(twins):
        g = EC.parse_geom(container, base)
        out.append(_family(container, g, exploded, tuple(sorted(twins[(base, exploded)] - {base}))))
    return out


def family_index(fams: Sequence[Family]) -> Dict[Tuple[int, bool], int]:
    """``(GEOM base, exploded)`` -> the family's index."""
    return {f.key: i for i, f in enumerate(fams)}


def family_positions(container: bytes, fam: Family) -> Tuple[Tuple[int, int, int], ...]:
    """The family's vertex positions as the CONTAINER holds them: the GEOM's pool as is, or -- exploded -- its
    corner expansion (each face's corners in emission order), which is what the first record of an exploded
    address holds (7 of 7 on Shiva)."""
    g = EC.parse_geom(container, fam.geom)
    pool: List[Tuple[int, int, int]] = []
    for m in g.meshes:
        pool.extend(v[:3] for v in EC.vertices(container, g, m))
    if not fam.exploded:
        return tuple(pool)
    flat: List[Tuple[int, int, int]] = []
    at = 0
    for m in g.meshes:
        for f in EC.iter_primitives(container, g, m):
            flat.extend(pool[at + i] for i in f["v"])
        at += m.n_vert
    return tuple(flat)


# ---------------------------------------------------------------- the arena split (THE SPLIT LAW)
def relaxed(m: Sequence[int]) -> bool:
    """A MATRIX (12 words: 9 rotation, 3 translation) a draw could hold at all: every translation under
    ``T_MAX``. Integer words are always finite; a multi-bone block's inner bones need no more (a sheared or
    junk-scaled bone is still the block's)."""
    return abs(m[9]) < T_MAX and abs(m[10]) < T_MAX and abs(m[11]) < T_MAX


def strict(m: Sequence[int]) -> bool:
    """A MATRIX a scan may take for a draw's (THE SPLIT LAW 3): :func:`relaxed`, its largest column norm in
    ``[NORM_MIN, NORM_MAX]``, at least two live columns (norm above ``LIVE_NORM``), and every two live
    columns orthogonal within ``ORTHO`` (their cosine). Compared squared: the words decide it, no root."""
    if not relaxed(m):
        return False
    one2 = 4096.0 * 4096.0
    cols = ((m[0], m[3], m[6]), (m[1], m[4], m[7]), (m[2], m[5], m[8]))
    n2 = [c[0] * c[0] + c[1] * c[1] + c[2] * c[2] for c in cols]
    if not NORM_MIN * NORM_MIN * one2 <= max(n2) <= NORM_MAX * NORM_MAX * one2:
        return False
    live = [j for j in range(3) if n2[j] > LIVE_NORM * LIVE_NORM * one2]
    if len(live) < 2:
        return False
    o2 = ORTHO * ORTHO
    for a in range(len(live)):
        for b in range(a + 1, len(live)):
            i, j = live[a], live[b]
            d = cols[i][0] * cols[j][0] + cols[i][1] * cols[j][1] + cols[i][2] * cols[j][2]
            if d * d > o2 * n2[i] * n2[j]:
                return False
    return True


class Arena:
    """One capture's packet arenas, indexed by row ONCE (:func:`heads` reads one row at a time): per row its
    returned packets ``(offset, end, prims index)`` sorted by offset -- a packet spans its 4-byte tag and its
    body -- its gaps ``(offset, bytes)`` sorted by offset, and its ``cap.effslots`` indices. A packet whose
    offset was not read (-1) lies in no window; ``unread`` counts them."""

    def __init__(self, cap):
        if cap.prims is None or cap.prim_off is None or cap.gaps is None or cap.effslots is None:
            raise ValueError("a capture without its prop tables (a props run, minor 2) has no arena to split")
        self.packets: Dict[int, List[Tuple[int, int, int]]] = defaultdict(list)
        self.unread = 0
        for i, ((row, _otz, body), off) in enumerate(zip(cap.prims, cap.prim_off)):
            if off < 0:
                self.unread += 1
                continue
            self.packets[row].append((off, off + 4 + len(body), i))
        for v in self.packets.values():
            v.sort()
        self._starts = {row: [p[0] for p in v] for row, v in self.packets.items()}
        self.gaps: Dict[int, List[Tuple[int, bytes]]] = defaultdict(list)
        for row, off, data in cap.gaps:
            self.gaps[row].append((off, data))
        for v in self.gaps.values():
            v.sort(key=lambda g: g[0])
        self._gap_offs = {row: [g[0] for g in v] for row, v in self.gaps.items()}
        self.slots: Dict[int, List[int]] = defaultdict(list)
        for k, s in enumerate(cap.effslots):
            self.slots[s["row"]].append(k)

    def gap_at(self, row: int, lo: int, hi: int) -> Optional[Tuple[int, bytes]]:
        """The gap of ``row`` wholly holding ``[lo, hi)``, or None (gaps never overlap: the one starting last
        at or before ``lo`` is the only one that can)."""
        offs = self._gap_offs.get(row)
        if not offs:
            return None
        i = bisect.bisect_right(offs, lo) - 1
        if i < 0:
            return None
        off, data = self.gaps[row][i]
        return (off, data) if hi <= off + len(data) else None

    def window(self, row: int, lo: int, hi: Optional[int]) -> Tuple[int, ...]:
        """The ``cap.prims`` indices of ``row``'s packets starting in ``[lo, hi)`` (``hi`` None: to the arena's
        end), in arena order."""
        starts = self._starts.get(row)
        if not starts:
            return ()
        a = bisect.bisect_left(starts, lo)
        b = len(starts) if hi is None else bisect.bisect_left(starts, hi)
        return tuple(p[2] for p in self.packets[row][a:b])


def _block(gap: Tuple[int, bytes], lo: int, n: int) -> Block:
    off, data = gap
    return tuple(_MATRIX.unpack_from(data, lo - off + 32 * b) for b in range(n))


def _overlaps(lo: int, hi: int, ranges: Sequence[Tuple[int, int]]) -> bool:
    return any(lo < b and a < hi for a, b in ranges)


def _bone_counts(cap, joins: Sequence[Optional[Join]]) -> Dict[int, int]:
    """Each JOINED record's bone count (its header's byte 2): the only records a head is a candidate for."""
    return {k: cap.geoms[k]["head"][2] for k, j in enumerate(joins) if j is not None}


def heads(cap, row: int, joins: Sequence[Optional[Join]], nb: Optional[int], *,
          arena: Optional[Arena] = None) -> List[Head]:
    """THE SPLIT LAW for capture row ``row``: its heads in arena order, each with its window. ``joins``
    (:func:`join_records`) name the records a head can draw, whose bone counts make the multi-bone
    candidates; ``nb`` is the creature's bone count (None or 0: no creature block is excluded). ``arena`` is
    the capture's :class:`Arena`, built once by a caller that splits many rows."""
    ar = arena if arena is not None else Arena(cap)
    bones = _bone_counts(cap, joins)
    found: List[list] = []                      # [off, end, kind, block, slots, alts, gap]
    taken: List[Tuple[int, int]] = []           # the creature's, the links' and their alts' bytes

    # 1. THE CREATURE, by reference: its whole block inside one of this row's gaps
    if nb and cap.summon is not None and 0 <= row < len(cap.summon):
        ao = cap.summon[row].get("arena_off")
        gap = ar.gap_at(row, ao, ao + 32 * nb) if ao is not None and ao >= 0 else None
        if gap is not None:
            found.append([ao, ao + 32 * nb, "creature", _block(gap, ao, nb), (), (), gap])
            taken.append((ao, ao + 32 * nb))

    # 2. LINK heads: a slot matrix inside one of this row's gaps; one head per offset
    linked: Dict[int, List[int]] = defaultdict(list)
    for k in ar.slots.get(row, ()):
        m_off = cap.effslots[k]["m_off"]
        if m_off >= 0 and ar.gap_at(row, m_off, m_off + 32) is not None:
            linked[m_off].append(k)
    links: List[list] = []
    for m_off in sorted(linked):
        gap = ar.gap_at(row, m_off, m_off + 32)
        m = _block(gap, m_off, 1)
        if not relaxed(m[0]) or _overlaps(m_off, m_off + 32, taken):
            continue
        taken.append((m_off, m_off + 32))
        links.append([m_off, m_off + 32, "link", m, tuple(linked[m_off]), (), gap])
    for h in links:
        m_off, gap = h[0], h[6]
        others = [r for r in taken if r != (m_off, m_off + 32)]     # every other head's bytes
        recs = [cap.effslots[k]["geom"] for k in h[4]]
        alts, spans = [], []
        for bc in sorted({bones[k] for k in recs if k in bones} - {0, 1}):
            for lo in sorted({m_off + 32 - 32 * bc, m_off}):     # the offset names the last matrix, or the first
                if ar.gap_at(row, lo, lo + 32 * bc) != gap or _overlaps(lo, lo + 32 * bc, others):
                    continue
                blk = _block(gap, lo, bc)
                if all(relaxed(b) for b in blk):
                    alts.append(blk)            # one head's readings share its matrix: they may overlap
                    spans.append((lo, lo + 32 * bc))
        h[5] = tuple(alts)
        taken.extend(spans)

    # 3. SCAN heads: strictly valid matrices at 4-byte steps, outside every block taken -- a link's own gap
    # included (THE SPLIT LAW 3: a second draw's matrix can follow a link's in one gap) -- from each gap's END
    # back, so of two overlapping strict windows the LATER one is taken (the draw's: it ends the gap)
    fixed = list(taken)
    scans: List[list] = []
    for go, data in ar.gaps.get(row, ()):
        end = go + len(data)
        blocked = [r for r in fixed if r[0] < end and go < r[1]]
        a = (end - 32) & ~3
        while a >= go:
            if blocked and _overlaps(a, a + 32, blocked):
                a -= 4
                continue
            m = _MATRIX.unpack_from(data, a - go)
            if strict(m):
                scans.append([a, a + 32, "scan", (m,), (), (), (go, data)])
                a -= 32                         # every window overlapping it is its own bytes
            else:
                a -= 4

    # 4. MULTI-BONE candidates at scan heads: the bc matrices ENDING at the head's, the inner heads swallowed
    multi = sorted(set(bones.values()) - {0, 1})
    if multi and scans:
        gone: Set[int] = set()
        for h in sorted(scans, key=lambda x: -x[0]):
            if h[0] in gone:
                continue
            gap, alts = h[6], []
            for bc in multi:
                lo = h[0] + 32 - 32 * bc
                if ar.gap_at(row, lo, h[1]) != gap or _overlaps(lo, h[1], fixed):
                    continue
                blk = _block(gap, lo, bc)
                if all(relaxed(b) for b in blk):
                    alts.append(blk)
                    gone.update(s[0] for s in scans if lo <= s[0] < h[0])
            h[5] = tuple(alts)
        scans = [h for h in scans if h[0] not in gone]

    found.extend(links)
    found.extend(scans)
    found.sort(key=lambda x: x[0])
    out: List[Head] = []
    for i, (off, end, kind, block, slots, alts, _gap) in enumerate(found):
        nxt = found[i + 1][0] if i + 1 < len(found) else None
        out.append(Head(row, off, end, kind, block, slots, ar.window(row, end, nxt), alts))
    return out


def pre_packets(cap, row: int, hs: Sequence[Head], *, arena: Optional[Arena] = None) -> Tuple[int, ...]:
    """The ``cap.prims`` indices of ``row``'s packets before its first head (``hs``, :func:`heads`): no draw's
    block precedes them (every packet of a row with no head)."""
    ar = arena if arena is not None else Arena(cap)
    return ar.window(row, -1, hs[0].off if hs else None)
