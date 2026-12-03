r"""THE PROP GATES -- R5a's capture gates (G5a, G5b) and R5b's placement gates (G5c, G5e), on real casts.

Run through ``view_gates.py g5`` (it owns the install path, the plugin cache and the exit codes). Each
capture is made by the kit's own ``cast.capture_effect(props=True)`` -- the CLI's path -- through the
user's own plugin, and kept under ``OUT`` (local only: a capture holds a stock container). The R5b gates
REUSE that capture and never make one: a gate run that finds none (or a stale one) is an input missing,
exit 2, until ``--recapture`` makes it.

G5a -- every primitive the plugin returned lies WHOLE in its own tick's packet arena: its head and body,
``0 <= offset`` and ``offset + 4 + body <= cursor``, on every frame, and no tick's arena start went unread. CONTROL: the same packets measured against the OTHER
arena half (the half the neighbouring tick drew into) must almost never land inside it (at most
``G5A_CTL_MAX``) -- otherwise "inside this tick's arena" could not tell the halves apart.

G5b -- replaying the capture's VRAM log from its fill (``summons.view.vram.replay``) reaches the run's VRAM
sha on EVERY frame. CONTROL: dropping the moves (MOVE_IMAGE requests and the walk's executed DR_MOVEs) must
diverge on some frame after the first move. An effect with no move cannot fail that control: it is reported
as such, never counted as a pass of the control.

Also measured (no verdict, the R5b inputs): the capture's size and time, the effect slots, the in-memory
GEOMs and how many join a container GEOM by header AND vertex pool (a twin shares the header; the pool
tells it apart), the VRAM log by kind and phase, the view words.

THE R5b GATES (G5c, G5e) -- the props of the cast the kit WROTE
-----------------------------------------------------------------
THE GATE LESSON (R3): a gate must not rebuild the native side from the written file. G5c and G5e read only
the WRITTEN glb (:class:`PropsWritten`: each prop node evaluated at each key from its OWN channels, STEP,
its morph weights applied), the written camera (``gate_creature.Written``) and the RAW capture -- packets,
gaps, slot records, in-memory GEOM records and the container, read here by the gate's own readers
(:class:`Geom`, :class:`Packets`, :class:`Windows`), never by ``props.py``. Only G5e-x and G5e-c read the
export's ``Placement`` (its claims), and only to audit them. A node-key is SHOWN where its scale is not
(0, 0, 0); a FACE is a container face of the GEOM the written mesh is (G5c-map), its corners the written
vertices that stand for its corners, projected through the written camera and floored as the GTE floors.

G5c-map  every written prop mesh is a container GEOM, by the gate's own read. THE VERTEX MAP: a plain mesh's
         every vertex sits on one of its GEOM's pool vertices (glTF 1e-4: an integer native position; on its
         own bone when skinned); an EXPLODED mesh (vertex count = the GEOM's corner total != its vertex count,
         decided by :func:`mesh_reading` against the container -- THE EVIDENCE READING, R5c S1: a plain mesh's
         copies reach that count too -- an undecidable one REFUSED: exit 2) is the GEOM's corner expansion vertex
         for vertex, and base + each morph target
         equals one capture record exactly (a plain mesh's pool part; THE TWIN LAW's copies moving with the
         vertex each copies). CONNECTIVITY: the written triangles equal the GEOM's faces as position-class sets
         (a Z-order quad = its two triangles), each on a primitive whose ``doubleSided`` is the face's no-cull
         flag. EVERY container triangle is named by a written triangle of its own (:class:`MeshMap`): by its position
         set, or -- on a set faces share, THE TWIN LAW's two-sided pairs (Ark 438) -- by its ORIENTED cycle under the
         mesh's winding rule; an exploded one by its corners' INDICES. A triangle wound otherwise on a shared set, an
         exploded one on no face's corners, or a container triangle left unnamed is a failure (the R5b review: Ark's
         pairs written one-sided, Shiva's shards on each other's corners, passed every gate). The node's
         ``ff9_geom`` names that GEOM (or a twin: a GEOM with the same faces), and the node is shown on exactly its
         ``ff9_draws`` keys. 0 failures (on the nine: every written triangle named, Ark's 13,830 included).
         R5c S9, THE FOLD READING (``MeshMap._fold_candidates`` / ``_fold_verify``): on a mesh whose EVERY morph target
         moves exactly one vertex, a copy past the pool, from a culled quad's c3 rest position onto the same face's c1,
         used by that face's second triangle alone, each target is a FOLD target -- CONNECTIVITY counts that triangle
         with the face's own cull flag (THE FOLD WEIGHT LAW writes it double-sided), the target is exempt from the
         snapshot reading (``target_unmatched`` / ``twin_copy_target``), Shot and :func:`candidacy` read the second
         triangle on its written c3' -- and it fails ``fold_unmatched`` (elsewhere), ``fold_single_sided`` or
         ``fold_repeated``; any other target that moves a copy reads as a snapshot and fails as ever.
G5c-v    CLAIM-FREE: each shown node-key's written world vertices equal ``R p + t`` for some raw 32-byte window
         of that row's gaps (4-aligned, outside the creature's block) within ``G5C_V_TOL`` of the posed span --
         ``p`` the written local vertex (its snapshot, exploded). 100%. CONTROL: the node's TRS 6 keys earlier
         on its current vertices (G5c-v reads the TRS; a morph under a still matrix is no test) finds a window on
         at most ``G5C_V_STALE_MAX`` of the node-keys where it moves a vertex beyond the tolerance.
G5c-p    the CANDIDATES (:func:`candidacy`) -- faces a viewer shows: no-cull by the gate's own container read, or a
         written triangle of it FRONT by its WRITTEN winding (the triangle G5c-map names it by) under glTF's
         determinant rule (counter-clockwise toward the written camera, clockwise where the MESH node's world
         determinant is negative -- a skinned node's own, never a joint's: its mirror is in the joints, and no
         viewer turns its faces round for it) -- the first, or a quad's
         second (a culled quad's, which a viewer culls apart; a NO-CULL quad's whose first triangle is collapsed on
         screen, drawn whole by the game and shown double-sided by the viewer: scored since S8, Ark 7,708); every
         corner in front, the box meeting the screen, that triangle's ``|cross| >= INFORMATIVE`` -- matched
         corner-ordered within 1 / 2 px against ALL of the row's packets (never a
         window, never a claim). THE FOLD SPLIT (:func:`fold_split`): a culled quad the viewer shows by its SECOND
         triangle ALONE -- the first BACK (a fold: ef261's 75, up to 3,293 px^2, none drawn) or COLLAPSED on screen
         (ef251's 2,991, a third of them drawn: the plugin's integer cross > 0 draws one, 0 culls it) -- is one the
         plugin decides on a triangle the viewer hides: no static export follows it (double-sided would show every
         culled fold whole). GEOMETRY-CHECKED (the float classes of ``c0 c1 c2`` / ``c1 c3 c2`` must agree with
         what the viewer shows), so a wrongly wound half stays a candidate and misses (``second_reversed``: the
         split never grows, G5c-o falls, and G5c-p where a culled quad's back half comes into view). Scored
         apart, disclosed, its share at most ``G5C_FOLD_MAX``. R5c S9: a FOLD quad (THE FOLD READING) is never set
         aside -- its written second triangle collapses where the game did not draw it, so the viewer shows it where
         the game drew it; one the game drew with the kit's first triangle back or edge-on is a candidate by its
         second triangle alone (``fold_second``: R1's leftover). THE DIVERGENCE SPLIT: a face whose floored float corners
         depart beyond the tolerance scored from the gate's integer GTE of the same written pose (its TRS
         re-quantised to fp12 words, the captured camera words) is one the float camera cannot reproduce
         (saturation, truncation) -- and so is THE FLIP SPLIT's culled SLIVER: a face at most
         ``FLIP_HEIGHT_MAX`` px tall whose integer screen class differs from the FLOAT camera's at the same
         corners (a pixel tips it over: the plugin culls what the viewer shows, Ark's 0x203cd0 / 0x207f80 beside
         0x20105c's no-cull twin). WINDING-FREE: never judged against the viewer's front, so a node written with
         the wrong winding stays a candidate and misses (THE MIRROR LAW undone fails G5c-k). Scored apart, its
         share at most ``G5C_DIVERGENT_MAX``. Thresholds:
         ``G5C_P_PINS`` at 1 px; every effect ``G5C_P_MIN_1PX`` at 1 px and ``G5C_P_MIN_2PX`` at 2 px.
G5c-k    per node-key with at least ``G5C_K_CAND`` candidates, its 2 px rate: the minimum at least ``G5C_K_MIN``.
G5c-o    every WRITTEN triangle (its index-buffer winding, glTF's determinant rule; G5c-map names each one's face,
         or fails) of a face matched at 1 px
         agrees with the matched packet's own screen class OF THAT TRIANGLE (y-down cross > 0 = front:
         ``c0 c1 c2``, or a quad's ``c1 c3 c2``) where its ``|cross| >= G5C_O_CROSS``: at least ``G5C_O_MIN``. A
         face scores only a packet it OWNS (:func:`nearest_owned`: no other written face lies nearer it), so a face
         in a cluster of tiny faces never scores its neighbour's packet. THE MIRROR LAW's bar (``o_m``): the
         triangles of MIRRORED node-keys (a negative world determinant) -- counted in G5c-o too -- at least
         ``G5C_O_MIN`` on their own (ef186 74 of 74, Ark 226 of 226; wound the plain way, S5's file, 0 of 74 and 0
         of 226). THE FOLD's drawn half is reported here: a quad drawn (first triangle front) whose second triangle
         faces away -- the GPU draws it unculled, a culling viewer hides it (its culled half is G5c-p's fold split).
         Scored on the face's first triangle alone, ef261's 90 such quads put G5c-o at 0.9591. R5c S9: the drawn half
         counts only a second triangle on a SINGLE-SIDED primitive; a fold quad's (doubleSided) is shown, counted apart
         (``o_fold_ds``), and its winding is read AT REST (c3' on c3) whatever its weight collapses -- G5c-o judges
         windings, G5h the collapse (a collapsed triangle has none: scored as one, it read co-located faces' packets
         -- Shiva's crystals on their no-cull twins, ef038 -- as disagreeing: ef038 129, ef251 61, Ark 236).
CONTROLS (each must FAIL), each ALIAS-EXCLUDED (``PropGates._hits``): a perturbed face that hits only packets
         the key's written faces already hit is no test (Leviathan's periodic surface, Ark's repeated copies, a
         far node whose faces all lie within a pixel or two); the rate is hits on other packets over the faces
         left. NUDGE -- the candidates of the split moved ``NUDGE_PX`` px in x: at most ``NUDGE_MAX``, and an
         aliased share over ``ALIAS_MAX`` makes it n/a (exit 2), never a pass; STALE-6 -- each node's own TRS and
         weights from ``STALE_KEYS`` keys earlier, on node-keys whose vertices moved more than ``STALE_MOVED_PX``
         px (median): at most ``STALE_MAX``; RETIRED LINK -- a slot pointer in the arena but in no gap, admitted
         as a draw of its record AS READ (packet words now) and AS LAST DRAWN in a gap: at most ``RETIRED_MAX``
         each; WRONG GEOM -- each node-key with another GEOM shown beside it, worn with that sibling's mesh, aliased
         against the node's OWN packets only (a sibling that overlaps the GEOM it replaces is INDISTINCT from the
         written side: Madeen's families -- counted apart, as is a swap left with under ``G5C_K_CAND`` faces),
         never another node's (Shiva's co-located shards: what G5e-p catches), must score under ``WRONG_P`` at 1
         px or push its key's G5e-p deficit past ``G5E_P_KEY``. Past both, adding no G5e-p deficit, a swap is
         DOUBLED when every hit beyond the node's own packets lands on ANOTHER node's packets -- a doubled face
         the cast writes once, which no reading of the written side can tell from a wrong GEOM -- or CLUSTERED
         when no face of it lands ALONE on packets no written face hits (each such face also lands on packets the
         written faces hit: tiny faces with 4-9 packets within 1 px, Ark f229-231): both counted apart and
         disclosed, as INDISTINCT is. Anything else is a SURVIVOR -- a face of it explains packets the written
         cast leaves, alone: at most ``WRONG_SURVIVE_MAX``, the design's 0. CALIBRATED: the S6 cast of Ark (before
         THE WHOLE CHALLENGE) leaves survivors -- its subset and link draws -- and the fixed cast none. Then THE
         MUTATIONS (:func:`mutate`) of the written file, each failing a named gate.
A RUN must exercise every control (and, when any mutation runs, every mutation) on some effect: one effect may
leave a control n/a (ef429 draws one prop: no sibling to swap, no retired link), a run never -- exit 2.
G5e-x    (construction) ``props.claim_audit`` of the export's own placement: no packet tied twice, none outside
         its head's window, none in the creature's window or ``pre``. CONTROL: ``place(tick_wide=True)`` --
         claims without the split -- double-claims on ef038, ef186 and ef381.
G5e-p    (written) every matched candidate face (``|cross| >= 4``, not divergent at 1 px), the creature's
         written faces included, is grouped by its CANDIDATE PACKET SET S (every row packet within 1 px of every corner); the deficit
         ``sum max(0, n_S - |S|)`` less what each contributor alone owes -- the creature's own part (the
         design's) and each node's own (a GEOM's faces that coincide at a distance alias: 5 on Leviathan) -- at
         most ``G5E_P_SHARE`` of the matched prop faces and ``G5E_P_KEY`` on any key. CONTROL: one node
         duplicated on 10 keys.
G5e-c    (claims support) each packet a draw claims is re-found -- its face's corners within 1 px, in order --
         by the written node of that draw's GEOM at that key, through the gate's integer GTE of the
         re-quantised written pose: at least ``G5E_C_MIN``, and no written draw with claims left with none.
S7       BLENDER-P (``view_gates g5``, ``--no-blender`` to skip): :func:`blender_payload` says what the written props
         are -- read by :class:`PropsWritten`, in Blender's coordinates and THE IMPORTER'S ORDER
         (:func:`importer_order`) -- and ``blender_cast_check.py`` checks the add-on's import against it inside
         Blender 5.1 (``blender_props``: the objects, vertices, winding, keys, every key frame's state and shape keys,
         the world vertices at sampled keys), on the same file as G3's creature and G2's camera checks. CONTROL (S8,
         once per run with Blender: ``view_gates.BLENDER_CONTROL``): the first such effect's cast with every prop
         triangle wound the other way, imported the same way and judged against the FAITHFUL payload, must fail the
         polygons -- passing fails the run, never running it is n/a (exit 2).
THE MUTATION FILL (``view_gates._schedule``): the run's mutation effects are gated first, so a mutation each left
n/a runs on the first other effect where it applies, whatever the order ``--ef`` gives.
"""
from __future__ import annotations

import contextlib
import copy
import math
import struct
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO / "ff9mapkit"))
import ff9mapkit  # noqa: E402

assert Path(ff9mapkit.__file__).resolve().is_relative_to(_REPO), ff9mapkit.__file__

from ff9mapkit.models import _gltf_io
from ff9mapkit.models import gltf as _G
from ff9mapkit.summons import container as EC  # noqa: E402
from ff9mapkit.summons.view import cast, vram as V  # noqa: E402
from ff9mapkit.summons.view import creature as CR
from ff9mapkit.summons.view import frame as F
from ff9mapkit.summons.view import props as P

sys.path.insert(0, str(Path(__file__).resolve().parent))
import blender_props as BP
import gate_creature as GC

OUT = Path(r"C:\gd\SCRATCH\summon-transplant\viewing-probe\g5")
#: the other arena half may hold at most this share of a tick's packets
G5A_CTL_MAX = 0.01
#: the kit's own default: the longest cast (Ark ef381) captured with props in 25 s (32.6 MB)
TIMEOUT = 300.0


class NoCapture(RuntimeError):
    """A gate run found no capture it may reuse and was not asked to make one (``--recapture``)."""


@contextlib.contextmanager
def _reuse_only():
    """THE NO-RECAPTURE FENCE: while open, the kit's plugin child refuses to run -- a capture that cannot be
    reused is an input missing, never a new run of the plugin."""
    from ff9mapkit.sfxhost import child

    def refuse(*_a, **_k):
        raise NoCapture("no reusable capture: view_gates g5 --recapture makes one")
    run = child.run
    child.run = refuse
    try:
        yield
    finally:
        child.run = run


def capture(ef: int, game: Path, cache: Path, recapture: bool = False):
    t0 = time.time()
    with contextlib.nullcontext() if recapture else _reuse_only():
        path, cap, reused = cast.capture_effect(ef, game=game, out=OUT / ("ef%03d" % ef), cache=cache, props=True,
                                                reuse=not recapture, timeout=TIMEOUT)
    return path, cap, reused, time.time() - t0


def g5a(cap) -> dict:
    starts = sorted({a["start"] for a in cap.arena if a["start"] is not None})
    n = inside = unknown = ctl_n = ctl_in = 0
    for (row, _otz, body), off in zip(cap.prims, cap.prim_off):
        a = cap.arena[row]
        if off < 0 or a["start"] is None or a["cursor"] is None:
            unknown += 1
            continue
        n += 1
        span = 4 + len(body)                                     # the packet's head word, then its body
        inside += 0 <= off and off + span <= a["cursor"]
        for other in starts:
            if other != a["start"]:
                ctl_n += 1
                there = a["start"] + off - other
                ctl_in += 0 <= there and there + span <= a["cursor"]
    no_start = sum(1 for a in cap.arena if a["start"] is None or a["cursor"] is None)
    return {"n": n, "inside": inside, "unknown": unknown, "no_start_rows": no_start, "halves": len(starts),
            "ctl_n": ctl_n, "ctl_in": ctl_in}


def g5b(cap) -> dict:
    got = V.replay(cap)
    equal = sum(a == b for a, b in zip(got, cap.vram_sha))
    moves = [op for op in cap.vram_ops if op[3] in ("move", "dr_move") and op[4][2] > 0 and op[4][3] > 0]
    first = min((op[1] for op in moves), default=None)
    ctl = V.replay(cap, drop=("move", "dr_move"))
    differs = sum(a != b for a, b in zip(ctl, cap.vram_sha))
    return {"rows": len(got), "equal": equal, "moves": len(moves), "first_move_row": first, "ctl_differs": differs}


def _geom_sig(head: bytes) -> tuple:
    bc, mc = head[2], head[3]
    d0 = 0x18 + 4 * (bc - 1)
    return (bc, mc, head[0x18:d0], b"".join(head[d0 + 0x28 * i:d0 + 0x28 * i + 0x14] for i in range(mc)))


def geom_join(cap) -> dict:
    """Each in-memory GEOM against the container's: by header signature, then by vertex pool."""
    by_sig = {}
    for g in EC.scan_geom(cap.container):
        head = cap.container[g.base:g.base + g.p_mesh_table + 0x28 * g.mesh_count]
        pool = b"".join(cap.container[g.base + m.p_positions:g.base + m.p_positions + 8 * m.n_vert] for m in g.meshes)
        by_sig.setdefault(_geom_sig(head), []).append((g.base, pool))
    out = Counter()
    for rec in cap.geoms:
        cands = by_sig.get(_geom_sig(rec["head"]), [])
        exact = [b for b, pool in cands if pool == rec["pool"]]
        out["records"] += 1
        out["sig_none" if not cands else "sig_one" if len(cands) == 1 else "sig_twins"] += 1
        out["pool_one" if len(exact) == 1 else "pool_none" if not exact else "pool_many"] += 1
    return dict(out)


def measure(cap, path: Path, seconds: float) -> dict:
    per_row = Counter(s["row"] for s in cap.effslots)
    kinds = Counter((op[2], op[3]) for op in cap.vram_ops)
    views = Counter(a["view"] for a in cap.arena)
    return {"bytes": path.stat().st_size, "seconds": round(seconds, 1), "rows": len(cap.camera),
            "prims": len(cap.prims), "gap_bytes": sum(len(d) for _r, _o, d in cap.gaps),
            "effslot_rows": len(cap.effslots), "max_active": max(per_row.values(), default=0),
            "slots_with_geom": sum(1 for s in cap.effslots if s["geom"] >= 0),
            "m_in_arena": sum(1 for s in cap.effslots if s["m_off"] >= 0),
            "geoms": len(cap.geoms), "vram_ops": dict(sorted(kinds.items())), "uploads": len(cap.uploads),
            "upload_bytes": sum(len(u) for u in cap.uploads), "views": len(views),
            "view_moved_in_tick": sum(1 for a in cap.arena if a["view_pre"] != a["view"])}


def one(ef: int, game: Path, cache: Path, recapture: bool = False) -> dict:
    path, cap, reused, seconds = capture(ef, game, cache, recapture)
    return {"ef": ef, "reused": reused, "g5a": g5a(cap), "g5b": g5b(cap), "geom_join": geom_join(cap),
            "measure": measure(cap, path, seconds), "path": path, "cap": cap}


# ================================================================ R5b: G5c / G5e on the WRITTEN cast
#: R5b's STORED grey casts (local SCRATCH: a cast is derived from a stock container) -- the ``--no-look`` byte baseline
#: and ``view_gates g5look``'s default casts: READ, never written (:func:`baseline_guard`)
R5B_OUT = Path(r"C:\gd\SCRATCH\summon-transplant\viewing-probe\r5b")
#: where ``view_gates g5`` writes each cast it gates, its Blender reports and JSON (``--out`` moves it). The R5c review:
#: it was R5B_OUT, so a default g5 -- the export's look ON since S6 -- would have overwritten R5b's baseline with look
#: casts and turned g5look's grey check into a look run
G5_OUT = Path(r"C:\gd\SCRATCH\summon-transplant\viewing-probe\r5c")


def baseline_guard(out) -> str | None:
    """Why ``out`` may not take a g5 run's writes -- it is R5b's stored baseline (:data:`R5B_OUT`) or inside it -- or
    None."""
    o, b = Path(out).resolve(), Path(R5B_OUT).resolve()
    if o == b or b in o.parents:
        return (f"{out} is R5b's stored grey casts (the --no-look byte baseline, g5look's default casts): a g5 run "
                f"writes look casts -- pass --out elsewhere")
    return None
#: the view frame's axis signs (``frame.view_point``: native ``(x, y, z) -> (x, -y, -z) * s``), both ways
RX = np.array([1.0, -1.0, -1.0])
SCREEN_W, SCREEN_H = 320, 240
#: polygon code (``body[3] & 0xFC``) -> the body words of its screen corners, in corner order: the GATE's own
#: copy of the PSX GPU table -- 0x20-0x3C plus 0x44, 0x48 and 0x4C (the design's table) -- never props.py's
XY = {0x20: (1, 2, 3), 0x24: (1, 3, 5), 0x28: (1, 2, 3, 4), 0x2C: (1, 3, 5, 7), 0x30: (1, 3, 5),
      0x34: (1, 4, 7), 0x38: (1, 3, 5, 7), 0x3C: (1, 4, 7, 10), 0x44: (1, 3, 5, 7), 0x48: (1, 4, 7, 10),
      0x4C: (1, 3, 5, 7)}
#: a face is a CANDIDATE with at least this screen cross (px^2): a collapsed face matches anything
INFORMATIVE = 2
#: G5c-v: a node-key's written vertices sit within this share of its posed span of a raw window's R p + t
#: (gate-first: max 0.103% on ef038, 0.046% on ef227)
G5C_V_TOL = 0.003
#: G5c-v's control: the node's world STALE_KEYS keys earlier finds a window on at most this share of the
#: node-keys it moved on (gate-first: 0/1329, 0/163, 1/122, 1/61, 0/430)
G5C_V_STALE_MAX = 0.03
#: G5c-p at 1 px, per effect (the plan's), then every effect at 1 and 2 px (identification-first's float dry
#: run WITHOUT the split -- a lower bound -- 96.79-100% at 1 px and 97.33-100% at 2 px, thinnest ef251)
G5C_P_PINS = {227: 0.99, 186: 0.97}
G5C_P_MIN_1PX, G5C_P_MIN_2PX = 0.96, 0.97
#: the divergence split may set aside at most this share of the candidates
G5C_DIVERGENT_MAX = 0.10
#: G5c-k: per node-key with at least G5C_K_CAND candidates, the 2 px rate (gate-first's min 0.533 under ID_MIN
#: 0.8; set under the 0.5 acceptance)
G5C_K_MIN, G5C_K_CAND = 0.30, 8
#: G5c-o: written triangles agreeing with the matched packet's screen class where |cross| >= G5C_O_CROSS
#: (gate-first: culled 1.0000 / 0.9927 / 0.9997 on ef227 / 186 / 179, no-cull >= 0.9955; unreversed <= 0.0073)
G5C_O_MIN, G5C_O_CROSS = 0.98, 4
#: ... and the index buffer reversed must agree on at most this share (a mutation)
G5C_O_REVERSED_MAX = 0.05
#: THE FLIP SPLIT sets aside only SLIVERS: a culled face whose integer and float classes differ at the same corners,
#: at most this HEIGHT (px: |cross| over its longest edge). Measured, every flipped candidate with each corner within
#: 1 px is at most 1.047 px tall on the nine (ef186 0.894, ef251 0.948, Ark 1.047); 0 taller
FLIP_HEIGHT_MAX = 2.0
#: THE FOLD SPLIT may set aside at most this share of the candidates (culled quads the viewer shows by their SECOND
#: triangle alone, the plugin deciding them on the first). Measured on the nine (the faces set aside over the
#: candidates plus them): ef261 5.99% (75, all folds, none drawn), ef251 2.53% (3,005: 14 folds, 2,991 collapsed;
#: 1,036 drawn), ef186 0.59%, ef038 0.39%, Ark 0.17%, ef227 0.01%, ef179 0.01%, ef211 / ef429 0
G5C_FOLD_MAX = 0.10
#: R5c review: THE FOLD SPLIT's set-aside count and G5c-o's drawn half culled (``o_folded``) pinned per REAL effect at
#: R5c S9's measured counts (``build/S9/g5/g5_props.json``) -- a REGRESSION PIN, never an oracle: a writer that drops a
#: fold, or part of one, raises them (S8's ef261 cast, the fold gone: 75 and 90) where R5b's 10% share bar alone held,
#: and ``o_folded`` had none. ``view_gates g5`` holds the run to them (:func:`fold_pins_ok`); synthetic casts are free
G5C_FOLD_PINS = {211: 0, 227: 0, 429: 0, 186: 4, 179: 2, 38: 2, 251: 50, 261: 0, 381: 72}
G5C_O_FOLDED_PINS = {211: 0, 227: 0, 429: 0, 186: 0, 179: 0, 38: 0, 251: 0, 261: 0, 381: 2}


def fold_pins_ok(r: dict, ef: int) -> bool:
    """The R5c review's fold pins on one effect's gate result (``gate_cast``): its fold split count and its drawn
    half culled at most :data:`G5C_FOLD_PINS` / :data:`G5C_O_FOLDED_PINS` (True for an effect without a pin)."""
    return (r["fold_n"] <= G5C_FOLD_PINS.get(ef, math.inf)
            and r["o_folded"][0] <= G5C_O_FOLDED_PINS.get(ef, math.inf))
#: the nudge control: +NUDGE_PX px in x matches at most NUDGE_MAX of the non-aliased faces (gate-first <=
#: 0.0064, ef179); more than ALIAS_MAX of the faces aliased makes it n/a (gate-first <= 0.0828)
NUDGE_PX, NUDGE_MAX, ALIAS_MAX = 4, 0.01, 0.20
#: STALE-6: the node's pose STALE_KEYS keys earlier, on node-keys whose vertices moved more than
#: STALE_MOVED_PX px (median), alias-excluded: at most STALE_MAX (gate-first 0.0000-0.0045, Shiva 0.0216
#: WITHOUT its exploded draws)
STALE_KEYS, STALE_MOVED_PX, STALE_MAX = 6, 1, 0.03
#: the retired link: at most this share of its faces on packets (gate-first 0/1568 ... 0/17222)
RETIRED_MAX = 0.01
#: the wrong-GEOM swap is caught under this 1 px rate, or by G5e-p (gate-first: 0 survivors of 1420 / 189 / 298)
WRONG_P = 0.5
#: ... and at most this many swaps may SURVIVE both (explaining packets no written face hits): the design's 0. S6
#: held it to 1% because Ark had 30 of 6,813 -- they were the export's: 0x85e78 / 0x870c0 links and 0x132d50
#: subset draws written where a whole superset explains the window (THE WHOLE CHALLENGE, props.py)
WRONG_SURVIVE_MAX = 0
#: G5e-p: the prop-caused deficit, at most this share of the matched prop faces and this many on any key
#: (gate-first: 0-6, Madeen 6, Ark 4)
G5E_P_SHARE, G5E_P_KEY, G5E_P_CROSS = 1e-3, 3, 4
#: G5e-c: claimed packets re-found by their written node, through the gate's integer GTE (unmeasured before S6)
G5E_C_MIN = 0.99
#: G5e-x's control must double-claim on these
G5E_X_CONTROL = (38, 186, 381)
#: the effects the mutations run on by default (Bahamut; Shiva, whose exploded weights one mutation shifts;
#: Odin, ef186, whose mirrored draws ``mirror_unwound`` winds back)
MUTATION_EFFECTS = (227, 38, 186)

_DT = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1", 5122: "<i2", 5120: "i1"}
_NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
_NORM = {5121: 255.0, 5123: 65535.0, 5120: 127.0, 5122: 32767.0}


def accessor(g: dict, blob: bytes, i: int) -> np.ndarray:
    """A glTF accessor as a float array ``(count, components)`` (numpy; ``_gltf_io.decode_accessor`` for a
    strided or sparse one)."""
    a = g["accessors"][i]
    nc = _NC[a["type"]]
    bv = g["bufferViews"][a["bufferView"]] if "bufferView" in a else None
    dt = np.dtype(_DT[a["componentType"]])
    if bv is None or "sparse" in a or (bv.get("byteStride") or nc * dt.itemsize) != nc * dt.itemsize:
        return np.array(_gltf_io.decode_accessor(g, blob, i), float).reshape(-1, nc)
    off = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    out = np.frombuffer(blob, dt, count=a["count"] * nc, offset=off).reshape(-1, nc).astype(float)
    return out / _NORM[a["componentType"]] if a.get("normalized") and a["componentType"] in _NORM else out


def _base_name(nd: dict) -> str:
    return str(nd.get("name") or "").replace(_G.VIEW_NAME_MARK, "")


# ---------------------------------------------------------------- the written side
class PropMesh:
    """One written prop mesh: its base POSITION, morph targets, JOINTS_0 (skinned) and every primitive's
    triangles (index-buffer order) with its material's ``doubleSided``. ``shared`` is False when the
    primitives do not share one vertex buffer (the export writes one per mesh)."""

    def __init__(self, g: dict, blob: bytes, index: int):
        mesh = g["meshes"][index]
        prims = mesh["primitives"]
        self.index, self.name = index, _base_name(mesh)
        a0 = prims[0]["attributes"]
        # ONE vertex buffer: EVERY attribute (TEXCOORD_0 and COLOR_0 too -- the look gates read primitive 0's for every
        # face, so a primitive carrying its own would be judged on values no viewer shows it with: the R5c review) and
        # every morph target, accessor for accessor
        self.shared = all(p["attributes"] == a0 and list(p.get("targets", ())) == list(prims[0].get("targets", ()))
                          for p in prims)
        self.base = accessor(g, blob, a0["POSITION"])
        self.targets = [accessor(g, blob, t["POSITION"]) for t in prims[0].get("targets", ())]
        self.joints = accessor(g, blob, a0["JOINTS_0"])[:, 0].astype(np.int64) if "JOINTS_0" in a0 else None
        self.default_weights = tuple(mesh.get("weights") or [0.0] * len(self.targets))
        tris, ds, mt = [], [], []
        for p in prims:
            if p.get("mode", 4) != 4:
                continue
            ix = accessor(g, blob, p["indices"]).astype(np.int64).reshape(-1, 3)
            mat = g["materials"][p["material"]] if "material" in p else {}
            tris.append(ix)
            ds.append(np.full(len(ix), bool(mat.get("doubleSided", False))))
            mt.append(np.full(len(ix), int(p.get("material", -1)), np.int64))
        self.tris = np.concatenate(tris) if tris else np.zeros((0, 3), np.int64)
        self.double_sided = np.concatenate(ds) if ds else np.zeros(0, bool)
        #: each triangle's material index (-1: none) -- the look gates read a face's material off its first triangle
        self.tri_material = np.concatenate(mt) if mt else np.zeros(0, np.int64)

    @property
    def n_vert(self) -> int:
        return len(self.base)


class PropNode:
    """One written prop track node: its index, name (the view-only mark off), mesh, skin (joint nodes and
    inverse binds, multi-bone) and its extras' ``ff9_geom`` / ``ff9_draws``."""

    def __init__(self, g: dict, blob: bytes, index: int):
        nd = g["nodes"][index]
        ex = nd.get("extras") or {}
        self.index, self.name, self.mesh = index, _base_name(nd), nd["mesh"]
        self.geom = int(ex["ff9_geom"], 16) if isinstance(ex.get("ff9_geom"), str) else None
        self.draws = ex.get("ff9_draws")
        self.joints, self.ibm = None, None
        if "skin" in nd:
            sk = g["skins"][nd["skin"]]
            self.joints = list(sk["joints"])
            self.ibm = (accessor(g, blob, sk["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
                        if "inverseBindMatrices" in sk else np.tile(np.eye(4), (len(self.joints), 1, 1)))


class PropsWritten:
    """The WRITTEN cast's prop nodes, as a viewer evaluates them: every channel through its OWN sampler input,
    held STEP (``gate_creature.Written``: resampled onto the camera's keys), each node's world composed down
    the written hierarchy, a mesh posed as ``base + sum(w_j target_j)`` with the node's weights at that key.
    The prop nodes are the mesh-carrying children of the node named ``props.ROOT_NODE``."""

    def __init__(self, glb_path, W=None):
        self.W = W if W is not None else GC.Written(glb_path)
        g, blob = _gltf_io.read_glb(glb_path)
        self.g, self.blob = g, blob
        roots = [i for i, nd in enumerate(g["nodes"]) if _base_name(nd) == P.ROOT_NODE]
        self.root = roots[0] if roots else None
        kids = g["nodes"][self.root].get("children", []) if self.root is not None else []
        self.nodes = [PropNode(g, blob, k) for k in kids if "mesh" in g["nodes"][k]]
        self.meshes = {m: PropMesh(g, blob, m) for m in sorted({n.mesh for n in self.nodes})}
        self.frames = self.W.frames

    def _value(self, node: int, path: str, i: int, default):
        got = self.W.anim.get((node, path))
        if got is not None:
            return got[i]
        return self.g["nodes"][node].get(path, default)

    def shown(self, n: PropNode, i: int) -> bool:
        """THE HIDE LAW: a node-key is shown where its scale is not (0, 0, 0)."""
        return any(v != 0.0 for v in self._value(n.index, "scale", i, [1.0, 1.0, 1.0]))

    def weights(self, n: PropNode, i: int) -> tuple:
        got = self.W.anim.get((n.index, "weights"))
        return tuple(got[i]) if got is not None else self.meshes[n.mesh].default_weights

    def local(self, n: PropNode, i: int, mesh: PropMesh = None, weights=None) -> np.ndarray:
        """The mesh posed by its morph weights at key ``i`` (glTF, node-local)."""
        m = mesh if mesh is not None else self.meshes[n.mesh]
        w = weights if weights is not None else self.weights(n, i)
        out = m.base.copy()
        for wj, t in zip(w, m.targets):
            if wj:
                out = out + wj * t
        return out

    def mats(self, n: PropNode, i: int) -> np.ndarray:
        """The node's world matrices at key ``i``: one (the node's own), or one per joint (its world times its
        inverse bind) for a skinned node."""
        if n.joints is None:
            return self.W.world(n.index, i, {})[None]
        cache = {}
        return np.array([self.W.world(j, i, cache) @ n.ibm[k] for k, j in enumerate(n.joints)])

    @staticmethod
    def bone_of(n: PropNode, mesh: PropMesh) -> np.ndarray:
        if n.joints is None or mesh.joints is None:
            return np.zeros(mesh.n_vert, np.int64)
        return mesh.joints

    @staticmethod
    def pose(mats: np.ndarray, bone: np.ndarray, local: np.ndarray) -> np.ndarray:
        """``local`` through each vertex's world matrix -> world (glTF)."""
        return np.einsum("nij,nj->ni", mats[bone][:, :3, :3], local) + mats[bone][:, :3, 3]

    @staticmethod
    def requantise(mats: np.ndarray, s: float = F.SCALE) -> list:
        """THE WRITTEN POSE AS NATIVE WORDS: each world matrix ``A, T`` (glTF) -> its plugin block ``(9 fp12
        rotation words, 3 translation integers)``: ``M = RX A RX``, ``t = RX T / s``, rounded."""
        out = []
        for m in mats:
            M = RX[:, None] * m[:3, :3] * RX[None, :]
            words = np.clip(np.rint(M * 4096.0), -32768, 32767).astype(np.int64).ravel().tolist()
            out.append((words, np.rint(RX * m[:3, 3] / s).astype(np.int64).tolist()))
        return out


def native(local: np.ndarray, s: float = F.SCALE) -> np.ndarray:
    """glTF node-local positions -> native positions (float; the written vertices are integers there)."""
    return local * RX / s


# ---------------------------------------------------------------- the container, read by the gate
class Geom:
    """One container GEOM as the GATE reads it (``summons.container``): its pool (meshes concatenated), each
    vertex's bone, its faces in ``iter_primitives`` order (corner tuples in pool indices, no-cull flags) and
    the CORNER EXPANSION (face k's corner j is corner ``running count``: an exploded copy's vertex order)."""

    def __init__(self, blob: bytes, g):
        verts, bone, faces, nc, off = [], [], [], [], 0
        for m in g.meshes:
            verts += [q[:3] for q in EC.vertices(blob, g, m)]
            bone += EC.bone_of_vertex(m)
            for p in EC.iter_primitives(blob, g, m):
                faces.append(tuple(off + v for v in p["v"]))
                nc.append(bool(p["no_cull"]))
            off += m.n_vert
        self.base, self.bones = g.base, g.bone_count
        self.sig = _geom_sig(blob[g.base:g.base + g.p_mesh_table + 0x28 * g.mesh_count])
        self.v = np.array(verts, np.int64).reshape(-1, 3)
        self.bone = np.array(bone, np.int64)
        self.faces = faces
        self.nc = np.array(nc, bool)
        self.corner_pool = np.array([v for f in faces for v in f], np.int64)
        self.n_corners = len(self.corner_pool)
        self.corner_face = np.repeat(np.arange(len(faces)), [len(f) for f in faces])
        starts = np.cumsum([0] + [len(f) for f in faces])
        self.corners = [tuple(range(starts[k], starts[k] + len(f))) for k, f in enumerate(faces)]
        #: two of its Z-order triangles on ONE pool vertex set (a two-sided pair of single-sided faces, a repeat):
        #: only then can a PLAIN written mesh carry THE TWIN LAW's copies (:func:`mesh_reading`)
        sets = Counter(frozenset(t) for f in faces for t in _ztris(f) if len(set(t)) == 3)
        self.repeats = any(n > 1 for n in sets.values())

    @property
    def n_vert(self) -> int:
        return len(self.v)

    def key(self, v: int, skinned: bool) -> tuple:
        p = tuple(int(x) for x in self.v[v])
        return (*p, int(self.bone[v])) if skinned else p

    def signature(self, skinned: bool) -> frozenset:
        """THE CONNECTIVITY CLASS: the multiset of the faces' Z-order triangles (a quad ``c0 c1 c2 c3`` is
        ``{c0 c1 c2}`` and ``{c1 c2 c3}``) as position-class sets, each with its no-cull flag."""
        c = Counter()
        for f, nc in zip(self.faces, self.nc):
            for t in _ztris(f):
                c[(frozenset(self.key(v, skinned) for v in t), bool(nc))] += 1
        return frozenset(c.items())


def _ztris(f: tuple) -> list:
    """A face's triangles in its own corner order: ``(c0 c1 c2)``, and a Z-order quad's ``(c1 c3 c2)``."""
    return [(f[0], f[1], f[2])] + ([(f[1], f[3], f[2])] if len(f) == 4 else [])


def read_geoms(container: bytes) -> dict:
    out = {}
    for g in EC.scan_geom(container):
        try:
            out[g.base] = Geom(container, g)
        except (ValueError, IndexError, KeyError, struct.error, EC.ContainerError):
            continue
    return out


def record_positions(rec: dict) -> np.ndarray:
    return np.frombuffer(rec["pool"], "<i2").reshape(-1, 4)[:, :3].astype(np.int64)


def _corner_tris(tris: np.ndarray, g) -> bool:
    """Every written triangle is, BY INDEX, a Z-order triangle of one face's corner run (an exploded copy's layout)."""
    cf = g.corner_face
    for a, b, c in tris.tolist():
        if max(a, b, c) >= len(cf) or not cf[a] == cf[b] == cf[c]:
            return False
        if not any(set(t) == {a, b, c} for t in _ztris(g.corners[cf[a]])):
            return False
    return True


def mesh_reading(ints: np.ndarray, tris: np.ndarray, g) -> str:
    """THE READING of a written prop mesh (``ints``: its base at integer native positions; ``tris``: its triangles) as
    container GEOM ``g`` (the gate's own read) -> ``"exploded"`` (vertex ``c`` is corner ``c`` of the corner
    expansion), ``"plain"`` (the pool, then copies: THE TWIN LAW's, and R5c's FIRST-KEY copies) or ``"ambiguous"``.

    THE EVIDENCE READING (R5c S1): a mesh holding any count but the GEOM's corner total is plain. AT the corner total
    the written mesh decides, against the CONTAINER, never by the export's own word (its ``ff9_exploded`` extras: THE
    GATE LESSON) and never by the count alone -- R5b read every such mesh exploded unless the GEOM repeated a vertex set
    (``Geom.repeats``), but a plain mesh's copies reach the corner total whenever every corner carries a key of its own
    (a FULLY SPLIT plain mesh: the pool, then one copy per further corner use -- R5c's FIRST-KEY LAW writes exactly
    that once uv and colour differ per corner), and the count's shortcut read it exploded and failed it. EXPLODED
    evidence -- every vertex at its corner's pool position, vertex for vertex, and every triangle one face's corner
    triangle by index; PLAIN evidence -- the first pool-count vertices the pool, vertex for vertex. One holds: that
    reading. Both: ``"ambiguous"``, refused (``view_gates`` exits 2 naming the mesh). Neither: exploded, the count's
    reading, whose failures the map counts. Measured on R5b's nine casts: every reading equals the count's (ef038's 7
    exploded), none refused."""
    n = len(ints)
    if not n == g.n_corners != g.n_vert:
        return "plain"
    exp = bool((ints == g.v[g.corner_pool]).all()) and _corner_tris(tris, g)
    plain = n >= g.n_vert and bool((ints[:g.n_vert] == g.v).all())       # fewer corners than pool vertices: no pool
    if exp and plain:
        return "ambiguous"
    return "plain" if plain else "exploded"


class MeshMap:
    """G5c-map for one written prop mesh, as node ``named`` names it: which container GEOM it is, by the gate's
    own read (THE VERTEX MAP, CONNECTIVITY, the doubleSided flags, the morph targets), and -- for the gates --
    each face's written vertex per corner, which face each written triangle draws, and each face's written
    winding (its first triangle). A triangle names its face by its position set where no other face has that set;
    on a set faces share (THE SHARED SETS), by its oriented cycle; an exploded one by its corners' INDICES. Every
    container triangle must be named by a written one of its own -- one left unnamed (``face_unnamed``), a written
    triangle wound otherwise on a shared set (``shared_winding``) or an exploded one on no face's corners
    (``tri_off_corners``) is a failure, so G5c-p and G5c-o read the written winding of every face (R5b review: Ark's
    438 twin pairs were named by no triangle, a one-sided rewrite passed every gate). ``fail`` counts every failure
    by kind; ``refused_geom`` is the GEOM a REFUSED mesh read as (:func:`mesh_reading`)."""

    def __init__(self, mesh: PropMesh, named, geoms: dict, sigs: dict, records: dict, s: float = F.SCALE):
        self.mesh, self.named = mesh, named
        self.fail = Counter()
        self.geom, self.exploded, self.reading, self.refused, self.refused_geom = None, False, None, None, None
        self.twins, self.target_record, self.unnamed_faces, self.rule_share, self.by_k = [], [], 0, 0.0, {}
        #: R5c (S1): each face corner's WRITTEN vertex (faces x 4, -1 where none: :meth:`_corner_vertices`), each face's
        #: first / second named triangle (indices into ``mesh.tris``, -1 unnamed) and the faces whose corners repeat a
        #: position (set apart: no position tells their corners' copies apart)
        self.corner_vertex, self.rep_tri, self.rep2_tri = None, None, None
        self.corner_vertex2 = None
        self.corner_ambiguous, self.ambiguous_faces = 0, np.zeros(0, bool)
        #: R5c S9, THE FOLD READING: target index -> its fold (``_fold_candidates``); per face its fold target
        #: (``fold_face``), its c3' copy (``fold_c3``, faces; -1 none), the fold triangles (``fold_tri_mask``, triangles)
        self.fold, self.fold_face, self.fold_c3, self.fold_tri_mask = {}, {}, None, None
        skinned = mesh.joints is not None
        nat = native(mesh.base, s)
        ints = np.rint(nat).astype(np.int64)
        self.fail["vertex_not_integer"] += int((np.abs(nat - ints) > 0.01).any(axis=1).sum())
        if not mesh.shared:
            self.fail["primitives_not_one_vertex_buffer"] += 1
        bones = mesh.joints if skinned else np.zeros(mesh.n_vert, np.int64)

        def key(w: int) -> tuple:
            p = tuple(int(x) for x in ints[w])
            return (*p, int(bones[w])) if skinned else p
        # R5c S9, THE FOLD READING (:meth:`_fold_candidates`): the morph targets that each move ONE vertex onto another
        # vertex of the one triangle using it -- read before the connectivity, which counts each such triangle with
        # its face's own cull flag (a fold quad's second triangle is written double-sided); held to a culled quad's
        # c3 -> c1 once the GEOM is known (:meth:`_fold_verify`)
        self.fold = self._fold_candidates(mesh, nat, ints, s)
        fold_tri = {f["tri"] for f in self.fold.values()}
        wsig = Counter((frozenset(key(w) for w in t), bool(d) and ti not in fold_tri)
                       for ti, (t, d) in enumerate(zip(mesh.tris.tolist(), mesh.double_sided)))
        matched = sigs.get((frozenset(wsig.items()), skinned), [])
        self.twins = matched
        if named in matched:
            self.geom = geoms[named]
        else:
            if matched:
                self.geom = geoms[matched[0]]
                self.fail["geom_named"] += 1                     # its faces are another GEOM's
            else:
                g = geoms.get(named)
                self.fail["geom_named" if g is None else "connectivity"] += 1
                if g is not None:
                    nsig = Counter(dict(g.signature(skinned)))
                    flags = Counter(t for t, _d in wsig.elements()) == Counter(t for t, _d in nsig.elements())
                    self.fail["double_sided" if flags else "tri_written_only"] += sum((wsig - nsig).values())
                    self.fail["tri_native_only"] += sum((nsig - wsig).values())
                return
        g = self.geom
        self.reading = mesh_reading(ints, mesh.tris, g)
        if self.reading == "ambiguous":
            self.refused = (f"{mesh.name or f'mesh {mesh.index}'}: {mesh.n_vert} vertices, the corner total of GEOM "
                            f"{g.base:#x} ({g.n_vert} pool vertices, twin faces), read both as its corner expansion and "
                            f"as its pool with twin copies")
            self.refused_geom = g.base                           # its draws are no gate's (G5e-c sets them apart)
            self.geom = None                                     # refused: no gate reads it (view_gates: exit 2)
            return
        self.exploded = self.reading == "exploded"
        if self.exploded:
            want = g.v[g.corner_pool]
            self.fail["exploded_base"] += int((ints != want).any(axis=1).sum())
            self.vert = [np.array(c, np.int64) for c in g.corners]    # corner c IS written vertex c
        else:
            gkeys = {g.key(v, skinned) for v in range(g.n_vert)}
            first = {}
            for w in range(mesh.n_vert):
                k = key(w)
                first.setdefault(k, w)
                self.fail["vertex_unmatched"] += k not in gkeys
            vert = []
            for f in g.faces:
                ws = [first.get(g.key(v, skinned), -1) for v in f]
                self.fail["corner_uncovered"] += sum(1 for w in ws if w < 0)
                vert.append(np.array(ws, np.int64))
            self.vert = vert
        # each morph target: base + target equals ONE capture record exactly, vertex for vertex -- a PLAIN mesh's pool
        # part (its first pool-count vertices), THE TWIN LAW's copies after it each where an original of its rest
        # position stands in that target (a copy moves with the vertex it copies)
        self.target_record = []
        n_rec = g.n_vert if not self.exploded and mesh.n_vert > g.n_vert else mesh.n_vert
        for j, t in enumerate(mesh.targets):
            if j in self.fold:                                  # THE FOLD READING: no snapshot, exempt (verified below)
                self.target_record.append(None)
                continue
            tn = native(mesh.base + t, s)
            ti = np.rint(tn).astype(np.int64)
            got = records.get(ti[:n_rec].tobytes()) if (np.abs(tn - ti) <= 0.01).all() else None
            self.fail["target_unmatched"] += got is None
            self.target_record.append(got)
            if got is not None and n_rec < mesh.n_vert:
                posed = defaultdict(set)
                for w in range(n_rec):
                    posed[tuple(ints[w].tolist())].add(tuple(ti[w].tolist()))
                self.fail["twin_copy_target"] += sum(1 for w in range(n_rec, mesh.n_vert)
                                                     if tuple(ti[w].tolist()) not in posed[tuple(ints[w].tolist())])
        # which face each written triangle draws, and how it is wound against the face's own corner order
        self.tri_face = np.full(len(mesh.tris), -1, np.int64)
        self.tri_part = np.zeros(len(mesh.tris), np.int64)     # which of its face's Z-order triangles it draws
        rel = np.zeros(len(mesh.tris), np.int8)                 # +1 the face's order, -1 reversed, 0 neither
        shared = {}                                             # a position set faces share -> their Z-order triangles
        if self.exploded:
            cf = g.corner_face
            for ti, (a, b, c) in enumerate(mesh.tris.tolist()):
                if max(a, b, c) < len(cf) and cf[a] == cf[b] == cf[c]:
                    zt = _ztris(g.corners[cf[a]])
                    part = next((j for j, t in enumerate(zt) if set(t) == {a, b, c}), None)
                    if part is not None:
                        self.tri_face[ti], self.tri_part[ti] = cf[a], part
                        rel[ti] = _winding(zt[part], (a, b, c))
            # an exploded triangle is ONE face's corner triangle BY INDEX: one on other corners at the same rest
            # positions (another shard's) passes every position test and tears as the shards' targets play
            self.fail["tri_off_corners"] += int((self.tri_face < 0).sum())
        else:
            sets = defaultdict(list)
            for fi, f in enumerate(g.faces):
                for part, t in enumerate(_ztris(f)):
                    sets[frozenset(g.key(v, skinned) for v in t)].append((fi, t, part))
            owner = {ks: e[0] for ks, e in sets.items() if len(e) == 1}
            shared = {ks: e for ks, e in sets.items() if len(e) > 1}   # a set two faces share: no owner by itself
            for ti, (a, b, c) in enumerate(mesh.tris.tolist()):
                got = owner.get(frozenset((key(a), key(b), key(c))))
                if got is not None:
                    self.tri_face[ti], self.tri_part[ti] = got[0], got[2]
                    rel[ti] = _winding(tuple(g.key(v, skinned) for v in got[1]), (key(a), key(b), key(c)))
        votes = Counter(int(r) for r in rel if r)
        self.rule = -1 if votes[-1] >= votes[1] else 1          # the mesh's winding rule (THE WINDING RULE: -1)
        self.rule_share = max(votes.values()) / sum(votes.values()) if votes else 0.0

        def by_rule(t: tuple) -> tuple:
            return (t[0], t[2], t[1]) if self.rule < 0 else t
        # THE SHARED SETS (a plain mesh): a position set several container triangles share -- THE TWIN LAW's two-sided
        # pairs (Ark's 438), a repeat -- names no face by itself. Its written triangles name those faces by ORIENTED
        # cycle (position keys), each face's triangle wound by the mesh's rule: the two multisets must be equal. A
        # written triangle wound otherwise fails ``shared_winding`` (a twin pair written one way round is one-sided,
        # drawn twice), and the face it leaves fails as unnamed below
        if shared:
            on = defaultdict(list)
            for ti, (a, b, c) in enumerate(mesh.tris.tolist()):
                ks = frozenset((key(a), key(b), key(c)))
                if self.tri_face[ti] < 0 and ks in shared:
                    on[ks].append((ti, (key(a), key(b), key(c))))
            for ks, entries in shared.items():
                want = defaultdict(list)
                for fi, t, part in entries:
                    want[_cycle(by_rule(tuple(g.key(v, skinned) for v in t)))].append((fi, part))
                for ti, kt in on.get(ks, ()):
                    got = want.get(_cycle(kt))
                    if got:
                        self.tri_face[ti], self.tri_part[ti] = got.pop(0)
                    else:
                        self.fail["shared_winding"] += 1
        # each face's written winding per Z-order triangle: the written triangle drawing its c0 c1 c2 (``rep``) and,
        # a quad's, its c1 c3 c2 (``rep2``), first by index order -- else the mesh's rule on the face's corners
        rep, rep2 = [None] * len(g.faces), [None] * len(g.faces)
        rep_t, rep2_t = np.full(len(g.faces), -1, np.int64), np.full(len(g.faces), -1, np.int64)
        for ti in range(len(mesh.tris)):
            f = self.tri_face[ti]
            if f >= 0:
                slot, at = (rep, rep_t) if self.tri_part[ti] == 0 else (rep2, rep2_t)
                if slot[f] is None:
                    slot[f] = tuple(int(x) for x in mesh.tris[ti])
                    at[f] = ti
        self.rep_tri, self.rep2_tri = rep_t, rep2_t
        # EVERY container triangle is named by a written triangle of its own (G5c-p reads its winding, G5c-o scores
        # it): one no written triangle names -- left to the rule on the gate's own corners -- is a failure
        self.unnamed_faces = sum((a is None) + (len(f) == 4 and b is None) for a, b, f in zip(rep, rep2, g.faces))
        self.fail["face_unnamed"] += self.unnamed_faces
        zts = [_ztris(tuple(int(x) for x in ws)) for ws in self.vert]
        self.rep = np.array([r if r is not None else by_rule(zt[0]) for r, zt in zip(rep, zts)],
                            np.int64).reshape(-1, 3)
        self.rep2 = np.array([r if r is not None else by_rule(zt[-1]) for r, zt in zip(rep2, zts)],
                             np.int64).reshape(-1, 3)
        self.by_k = {}                                          # corner count -> (face ids, corner vertices)
        for k in (3, 4):
            fids = np.array([fi for fi, f in enumerate(g.faces) if len(f) == k], np.int64)
            if len(fids):
                self.by_k[k] = (fids, np.array([self.vert[fi] for fi in fids], np.int64))
        self.face_k = np.array([len(f) for f in g.faces], np.int64)
        self.vert_pad = np.full((len(g.faces), 4), 0, np.int64)  # each face's written vertices, padded to 4
        for fi, ws in enumerate(self.vert):
            self.vert_pad[fi, :len(ws)] = ws
        self.corner_vertex = self._corner_vertices(g, rep, rep2, key, skinned)
        self._fold_verify(g, key, skinned)

    @staticmethod
    def _fold_candidates(mesh: PropMesh, nat: np.ndarray, ints: np.ndarray, s: float) -> dict:
        """THE FOLD READING's first half, on the written mesh alone: target index -> ``{"vertex", "tri", "onto", "ds"}``
        for a mesh EVERY one of whose morph targets moves exactly ONE vertex (each its own), used by exactly ONE written
        triangle, onto the integer native position of another vertex of that triangle on its bone (``onto``); ``ds``
        that triangle's primitive's doubleSided. Any other target -- a snapshot, one moving two vertices, one landing
        nowhere -- and the mesh holds no fold: every target is read as a snapshot (THE FOLD WEIGHT LAW writes no fold
        beside snapshot targets), so a copy moved any other way still fails ``target_unmatched`` / ``twin_copy_target``."""
        if not mesh.targets:
            return {}
        uses = defaultdict(list)
        for ti, t in enumerate(mesh.tris.tolist()):
            for w in set(t):
                uses[w].append(ti)
        bones = mesh.joints if mesh.joints is not None else np.zeros(mesh.n_vert, np.int64)
        out, moved_seen = {}, set()
        for j, t in enumerate(mesh.targets):
            moved = np.nonzero(np.abs(t).max(1) > 0.0)[0]
            if len(moved) != 1 or int(moved[0]) in moved_seen:
                return {}
            w = int(moved[0])
            moved_seen.add(w)
            tis = uses.get(w, [])
            if len(tis) != 1:
                return {}
            ti = tis[0]
            dest = native(mesh.base[w] + t[w], s)
            di = np.rint(dest).astype(np.int64)
            if np.abs(dest - di).max() > 0.01:
                return {}
            onto = [int(v) for v in mesh.tris[ti] if int(v) != w and (ints[v] == di).all() and bones[v] == bones[w]]
            if not onto:
                return {}
            out[j] = {"vertex": w, "tri": ti, "onto": onto[0], "ds": bool(mesh.double_sided[ti])}
        return out

    def _fold_verify(self, g, key, skinned) -> None:
        """THE FOLD READING's second half, once the GEOM is read: each fold target's copy is a COPY (past the pool) at
        a CULLED quad's c3 rest position, landing on that face's c1, and its one triangle names that face's SECOND
        Z-order triangle -- else ``fold_unmatched`` (an exploded mesh holds no fold: THE FOLD WEIGHT LAW plans none).
        A fold triangle on a single-sided primitive is a failure of its own (``fold_single_sided``), still read as a
        fold (G5h's single-sided control judges it); one face folded twice fails ``fold_repeated``."""
        mesh = self.mesh
        self.fold_c3 = np.full(len(g.faces), -1, np.int64)
        self.fold_tri_mask = np.zeros(len(mesh.tris), bool)
        for j, f in sorted(self.fold.items()):
            ti, w, onto = f["tri"], f["vertex"], f["onto"]
            fi, part = int(self.tri_face[ti]), int(self.tri_part[ti])
            ok = (not self.exploded and fi >= 0 and part == 1 and len(g.faces[fi]) == 4 and not g.nc[fi]
                  and w >= g.n_vert and key(w) == g.key(g.faces[fi][3], skinned)
                  and key(onto) == g.key(g.faces[fi][1], skinned))
            if not ok:
                self.fail["fold_unmatched"] += 1
                continue
            if fi in self.fold_face:
                self.fail["fold_repeated"] += 1
                continue
            self.fail["fold_single_sided"] += not f["ds"]
            self.fold_face[fi] = j
            self.fold_c3[fi] = w
            self.fold_tri_mask[ti] = True

    def _corner_vertices(self, g, rep, rep2, key, skinned) -> np.ndarray:
        """``corner_vertex`` (faces x 4; -1 where none): each face corner's WRITTEN vertex, as the face's OWN named
        triangles use it -- the copy that corner wears (THE TWIN LAW's, R5c's FIRST-KEY copies), never merely the first
        written vertex at its position (``vert``, which stands for positions). An exploded face's corner ``c`` is written
        vertex ``c``. A plain face's corners 0-2 come from its first Z-order triangle (``rep``: ``c0 c1 c2``), corner 3
        from its second (``rep2``: ``c1 c3 c2``), each matched BY POSITION inside that triangle. A face whose corners
        repeat a position (a degenerate face) cannot be matched so: it is counted ``corner_ambiguous`` and set apart
        (its row stays -1), as is a corner whose triangle no written triangle names (``face_unnamed``: a failure).
        ``corner_vertex2`` (faces x 2; -1 where none): a quad's c1 and c2 as its SECOND triangle uses them (the R5c review:
        the look gates read both triangles, so a second triangle on other copies of c1 / c2 is seen)."""
        cv = np.full((len(g.faces), 4), -1, np.int64)
        cv2 = np.full((len(g.faces), 2), -1, np.int64)
        self.corner_vertex2 = cv2
        amb = np.zeros(len(g.faces), bool)
        for fi, f in enumerate(g.faces):
            if self.exploded:
                cv[fi, :len(f)] = g.corners[fi]
                if len(f) == 4:
                    cv2[fi] = g.corners[fi][1], g.corners[fi][2]
                continue
            keys = [g.key(v, skinned) for v in f]
            if len(set(keys)) < len(keys):
                amb[fi] = True
                continue
            for tri, corners in ((rep[fi], (0, 1, 2)), (rep2[fi] if len(f) == 4 else None, (3,))):
                if tri is None:
                    continue
                at = {key(w): w for w in tri}
                for j in corners:
                    cv[fi, j] = at.get(keys[j], -1)
                if corners == (3,):
                    cv2[fi] = at.get(keys[1], -1), at.get(keys[2], -1)
        self.ambiguous_faces = amb
        self.corner_ambiguous = int(amb.sum())
        return cv

    @property
    def failures(self) -> int:
        return sum(self.fail.values())


def _cycle(t: tuple) -> tuple:
    """A triangle's ORIENTED cycle: its rotation that starts at its least corner (``(b, c, a)`` is ``(a, b, c)``'s,
    ``(a, c, b)`` is not)."""
    return min((t[0], t[1], t[2]), (t[1], t[2], t[0]), (t[2], t[0], t[1]))


def _winding(face_tri, tri) -> int:
    """+1 when ``tri`` runs round the same way as ``face_tri`` (a rotation of it), -1 when the other way, 0
    when neither (a collapsed triangle)."""
    if face_tri is None:
        return 0
    a, b, c = face_tri
    if tuple(tri) in ((a, b, c), (b, c, a), (c, a, b)):
        return 1
    if tuple(tri) in ((a, c, b), (c, b, a), (b, a, c)):
        return -1
    return 0


def fold_mesh(mesh: PropMesh, s: float = F.SCALE) -> bool:
    """A written mesh whose morph targets THE FOLD READING's first half reads as folds (no GEOM needed): the mutations
    leave its weights to G5h (``weights_late`` shifts snapshot weights, which G5c reads; a fold's are G5h's)."""
    nat = native(mesh.base, s)
    return bool(MeshMap._fold_candidates(mesh, nat, np.rint(nat).astype(np.int64), s))


def map_meshes(pw: PropsWritten, geoms: dict, cap) -> dict:
    """{(mesh, named GEOM): MeshMap} for every written prop node."""
    sigs = defaultdict(list)
    for base, g in sorted(geoms.items()):
        for skinned in ((False, True) if g.bones > 1 else (False,)):
            sigs[(g.signature(skinned), skinned)].append(base)
    records = {}
    for ri, rec in enumerate(cap.geoms or ()):
        records.setdefault(record_positions(rec).tobytes(), ri)
    out = {}
    for n in pw.nodes:
        k = (n.mesh, n.geom)
        if k not in out:
            out[k] = MeshMap(pw.meshes[n.mesh], n.geom, geoms, sigs, records)
    return out


# ---------------------------------------------------------------- the raw capture, read by the gate
def _xy_struct(words: tuple) -> struct.Struct:
    fmt, at = "<", 0
    for w in words:
        fmt += f"{4 * w - at}xhh" if 4 * w > at else "hh"
        at = 4 * w + 4
    return struct.Struct(fmt)


_XY = {code: _xy_struct(words) for code, words in XY.items()}
_ENC = 1 << 18


def _xcross(p: np.ndarray, a: int, b: int, c: int) -> np.ndarray:
    """The y-down screen cross of corners ``a b c`` of every face (> 0: the front class)."""
    return ((p[:, b, 0] - p[:, a, 0]) * (p[:, c, 1] - p[:, a, 1]) -
            (p[:, b, 1] - p[:, a, 1]) * (p[:, c, 0] - p[:, a, 0]))


def flip_split(ipts: np.ndarray, fpts: np.ndarray, nc: np.ndarray) -> tuple:
    """THE FLIP SPLIT over faces' screen corners -- the plugin's integer ``ipts`` and the float camera's unfloored
    ``fpts``, the same corners in the same order -> ``(turned, flip, height)``: TURNED, a culled face whose screen
    class (y-down cross of ``c0 c1 c2`` > 0) the two cameras disagree on; FLIP, a turned SLIVER -- its HEIGHT
    (|cross| over the longest edge, px, the integer screen's) at most ``FLIP_HEIGHT_MAX``: corners moved a pixel
    or two turn round no taller face, and a taller one that turns stays a candidate. WINDING-FREE by its
    arguments: the viewer's front (the written winding) is never read, so a node written with the wrong winding
    (a mirror wound plain) stays in G5c-p and G5c-k, where its back faces miss."""
    icross = _xcross(ipts, 0, 1, 2)
    e = np.stack([ipts[:, 1] - ipts[:, 0], ipts[:, 2] - ipts[:, 1], ipts[:, 0] - ipts[:, 2]], 1).astype(float)
    height = np.abs(icross) / np.maximum(np.sqrt((e ** 2).sum(2)).max(1), 1.0)
    turned = ~nc & ((icross > 0) != (_xcross(fpts, 0, 1, 2) > 0))
    return turned, turned & (height <= FLIP_HEIGHT_MAX), height


def fold_split(fpts: np.ndarray, shown1: np.ndarray, big1: np.ndarray, shown2: np.ndarray) -> np.ndarray:
    """THE FOLD SPLIT over culled QUADS' screen corners -- the float camera's unfloored ``fpts`` (corner order) and
    what the viewer shows: ``shown1`` its first written triangle (informative, ``big1``: floored ``|cross| >=
    INFORMATIVE``), ``shown2`` its second -> the faces set aside: shown by the SECOND triangle ALONE, where the plugin
    decides the whole quad on a first triangle the viewer does not show. The plugin culls a quad on ``c0 c1 c2``
    and the GPU then draws ``c1 c3 c2`` unculled; a viewer culls each triangle. So a quad whose first triangle is
    BACK and second FRONT (a FOLD: ef261's 75, up to 3,293 px^2) or whose first is COLLAPSED on screen (edge-on or
    far: ef251's 2,991; the plugin's integer cross 0 culls it, > 0 draws it) shows a triangle the game decides by
    one the viewer hides. No static winding or sidedness follows that: double-sided would show every culled fold
    WHOLE. GEOMETRY-CHECKED, so a wrong winding never hides here: the float class of ``c1 c3 c2`` must be front
    (a second triangle wound wrong is shown where it is back) and an informative first triangle must be back (a
    first triangle wound wrong is hidden where it is front) -- either stays a candidate."""
    g1 = _xcross(fpts, 0, 1, 2) > 0
    g2 = _xcross(fpts, 1, 3, 2) > 0
    return shown2 & ~shown1 & g2 & (~big1 | ~g1)


def candidacy(k: int, seen: np.ndarray, cross: np.ndarray, cross2: np.ndarray, nc: np.ndarray, front1: np.ndarray,
              front2: np.ndarray, fpts: np.ndarray, folded: np.ndarray | None = None,
              ds2: np.ndarray | None = None) -> dict:
    """G5c-p's CANDIDATES among one corner count's faces at one node-key -- what a viewer shows, in view (``seen``):
    a face whose FIRST written triangle it shows (informative: floored ``|cross| >= INFORMATIVE``; no-cull, or front by
    the written winding ``front1``) or whose SECOND it shows (a quad's ``c1 c3 c2``: ``|cross2| >= INFORMATIVE``;
    no-cull, or ``front2``) -> ``{"cand", "fold", "big", "shown", "shown2", "nc_second", "fold_second"}``.

    THE FOLD SPLIT (:func:`fold_split`) takes the CULLED quads shown by the second triangle alone out of the
    candidates; a NO-CULL quad is drawn whole whatever its first triangle, so one whose first triangle is COLLAPSED on
    screen and whose second the viewer shows (doubleSided) is a candidate, earned by its second triangle (``nc_second``:
    the S6 verifier's count, measured Ark 7,708 faces, 7,679 on a packet at 1 px; ef038 191 / 191; ef251 139 / 139;
    ef186 74 / 74; ef227 35 / 35; ef429 15 / 15; ef179 14 / 14 -- never scored before S8).

    R5c S9, THE FOLD READING: a ``folded`` quad's second triangle is its WRITTEN one -- ``cross2`` on its c3' copy as
    posed (collapsed onto c1 where its weight is 1) and shown either side where its primitive is doubleSided
    (``ds2``) -- so the fold split never takes it: the viewer shows it exactly where the written weights do, and a
    fold quad shown by its second triangle alone (``fold_second``: the game drew it, the kit's first triangle back or
    edge-on -- R1'S LEFTOVER) is a candidate like any other. Non-fold culled quads keep the split."""
    big = np.abs(cross) >= INFORMATIVE
    shown = big & (nc | front1)                  # the viewer shows the face's first triangle (a no-cull face whole)
    folded = np.zeros(len(seen), bool) if folded is None else folded
    if k == 4:                                   # ... or a quad's second: a culled one's the viewer culls apart
        shown2 = ((nc if ds2 is None else ds2) | front2) & (np.abs(cross2) >= INFORMATIVE)
        fold = seen & ~nc & ~folded & fold_split(fpts, shown, big, shown2)
    else:
        shown2, fold = np.zeros(len(seen), bool), np.zeros(len(seen), bool)
    cand = seen & (shown | shown2) & ~fold
    return {"cand": cand, "fold": fold, "big": big, "shown": shown, "shown2": shown2, "nc_second": cand & ~shown & nc,
            "fold_second": cand & ~shown & folded}


#: a pair rank no face within 1 px reaches
_FAR = 1 << 30


def pair_rank(face_pts: np.ndarray, packet_pts: np.ndarray, d: np.ndarray) -> np.ndarray:
    """How near a face lies to a packet, corner for corner in order: the Chebyshev distance ``d`` first, then the
    L1 sum over the corners (at most 8 per corner count within 1 px, so ``64 d`` keeps the order)."""
    return d * 64 + np.abs(face_pts - packet_pts).sum(axis=(1, 2))


def nearest_owned(fi: np.ndarray, pi: np.ndarray, rank: np.ndarray, near: np.ndarray) -> tuple:
    """THE PACKET'S OWN FACE, for G5c-o: of the (face, packet) pairs within 1 px (their :func:`pair_rank`), those
    where the face is the packet's NEAREST written face at this key (``near``: each packet's least rank over every
    in-view written face, every node's) -> per face its nearest such packet, ``(faces, packets)``. A face in a
    cluster of tiny faces whose own packet the game never drew never scores a NEIGHBOUR's drawn packet: ef186
    f285's culled face, 1 px off on five corner words of its neighbour's packet (the neighbour 1 px off on one),
    read as THE MIRROR LAW's one disagreement of 75."""
    mine = rank == near[pi]
    fi, pi, rank = fi[mine], pi[mine], rank[mine]
    if not len(fi):
        return fi, pi
    o = np.lexsort((rank, fi))
    fs, ps = fi[o], pi[o]
    first = np.r_[True, fs[1:] != fs[:-1]]
    return fs[first], ps[first]


def packet_nearest(pk, shots, pers) -> dict:
    """Per corner count, each row packet's least :func:`pair_rank` (within 1 px) over the in-view written faces of
    ``shots`` (their ``_match`` results ``pers``); ``_FAR`` where none."""
    near = {k: np.full(len(ix.ids), _FAR, np.int64) for k, ix in pk.k.items()}
    for s, per in zip(shots, pers):
        for k, fk in s.f.items():
            if k not in near:
                continue
            _dmin, fi, pi, d = per[k]
            w = (d <= 1) & fk["seen"][fi]
            np.minimum.at(near[k], pi[w], pair_rank(fk["pts"][fi[w]], pk.k[k].pts[pi[w]], d[w]))
    return near


def wrong_class(fresh: int, lone: int, added: int) -> str:
    """A wrong-GEOM swap past G5c-p and G5e-p, by where its hits land: ``doubled`` -- no hit beyond the node's own
    packets lands on a packet no written face hits (``fresh`` 0), adding no G5e-p deficit: a doubled face the cast
    writes once; ``clustered`` -- some do, but no face lands on such packets ALONE (``lone`` 0), adding no deficit:
    tiny faces with 4-9 packets within 1 px; else a ``survivor`` -- a face of it explains packets the written cast
    leaves, alone, or it pushes the deficit up."""
    if added > 0:
        return "survivor"
    if fresh == 0:
        return "doubled"
    return "clustered" if lone == 0 else "survivor"


def _enc(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    return (np.clip(x, -100000, 100000) + _ENC) * (_ENC * 4) + (np.clip(y, -100000, 100000) + _ENC)


class Index:
    """Screen faces of one corner count, filed by their first corner: ``pairs(query, tol)`` -> every
    (query face, indexed face, Chebyshev distance over the corners in order) within ``tol``."""

    def __init__(self, pts: np.ndarray, ids: np.ndarray):
        self.pts, self.ids = pts, ids
        # each face's own screen class per Z-order triangle: (c0 c1 c2), and a quad's (c1 c3 c2) -- the GPU
        # draws a quad's c1 c2 c3 unculled, so on a FOLDED quad the two disagree
        self.cross = _xcross(pts, 0, 1, 2) if len(pts) else np.zeros(0, np.int64)
        self.cross2 = _xcross(pts, 1, 3, 2) if len(pts) and pts.shape[1] == 4 else self.cross
        keys = _enc(pts[:, 0, 0], pts[:, 0, 1]) if len(pts) else np.zeros(0, np.int64)
        self.order = np.argsort(keys, kind="stable")
        self.keys = keys[self.order]

    def pairs(self, q: np.ndarray, tol: int):
        if not len(q) or not len(self.keys):
            z = np.zeros(0, np.int64)
            return z, z, z
        fis, pos = [], []
        for dx in range(-tol, tol + 1):
            for dy in range(-tol, tol + 1):
                k = _enc(q[:, 0, 0] + dx, q[:, 0, 1] + dy)
                lo = np.searchsorted(self.keys, k, "left")
                hi = np.searchsorted(self.keys, k, "right")
                cnt = hi - lo
                if not cnt.any():
                    continue
                fi = np.repeat(np.arange(len(q)), cnt)
                within = np.arange(cnt.sum()) - np.repeat(np.cumsum(cnt) - cnt, cnt)
                fis.append(fi)
                pos.append(self.order[np.repeat(lo, cnt) + within])
        if not fis:
            z = np.zeros(0, np.int64)
            return z, z, z
        fi, pi = np.concatenate(fis), np.concatenate(pos)
        d = np.abs(self.pts[pi] - q[fi]).max(axis=(1, 2))
        keep = d <= tol
        return fi[keep], pi[keep], d[keep]


class Packets:
    """One camera row's returned polygon packets (the gate's XY table), by corner count: an :class:`Index`
    over their screen corners, its ids the ``cap.prims`` indices."""

    def __init__(self, cap, idxs):
        by = {3: ([], []), 4: ([], [])}
        for p in idxs:
            body = cap.prims[p][2]
            if len(body) < 4:
                continue
            st = _XY.get(body[3] & 0xFC)
            if st is None or len(body) < st.size:
                continue
            c = st.unpack_from(body)
            by[len(c) // 2][0].append(p)
            by[len(c) // 2][1].append(c)
        self.k = {k: Index(np.array(cs, np.int64).reshape(-1, k, 2), np.array(ids, np.int64))
                  for k, (ids, cs) in by.items()}
        #: cap.prims index -> (corner count, its position in that Index)
        self.where = {pid: (k, pos) for k, ix in self.k.items() for pos, pid in enumerate(ix.ids.tolist())}


class Windows:
    """One row's raw 32-byte gap windows -- 4-aligned, outside the creature's block when that block lies whole
    inside one of the row's gaps: R (fp12 words / 4096) and t, as the plugin would read a MATRIX there."""

    def __init__(self, gaps, ao, nb):
        cre = None
        if ao is not None and ao >= 0 and nb and any(off <= ao and ao + 32 * nb <= off + len(d) for off, d in gaps):
            cre = (ao, ao + 32 * nb)
        Rs, ts, offs = [], [], []
        for off, d in gaps:
            n = (len(d) - 32) // 4 + 1
            if n <= 0:
                continue
            raw = np.frombuffer(bytes(d[:4 * (n - 1) + 32]), np.uint8)
            i16 = raw.view("<i2")
            i32 = raw[:4 * ((len(raw)) // 4)].view("<i4")
            k = np.arange(n)
            o = off + 4 * k
            keep = np.ones(n, bool) if cre is None else ~((o >= cre[0]) & (o < cre[1]))
            if not keep.any():
                continue
            k = k[keep]
            Rs.append(i16[(2 * k)[:, None] + np.arange(9)[None, :]].reshape(-1, 3, 3) / 4096.0)
            ts.append(i32[(k + 5)[:, None] + np.arange(3)[None, :]].astype(float))
            offs.append(o[keep])
        self.R = np.concatenate(Rs) if Rs else np.zeros((0, 3, 3))
        self.t = np.concatenate(ts) if ts else np.zeros((0, 3))
        self.off = np.concatenate(offs) if offs else np.zeros(0, np.int64)

    def search(self, p: np.ndarray, w: np.ndarray) -> tuple:
        """The window whose ``R p + t`` lies nearest ``w`` (max abs over vertices and axes) -> (error, offset)."""
        if not len(self.off) or not len(p):
            return math.inf, None
        pred = np.einsum("wij,mj->wmi", self.R, p) + self.t[:, None, :]
        err = np.abs(pred - w[None]).max(axis=(1, 2))
        b = int(err.argmin())
        return float(err[b]), int(self.off[b])


# ---------------------------------------------------------------- one node at one key
class Shot:
    """One written node at one key, as the viewer and the gate see it: world vertices (glTF), the floored
    float screen through the written camera, the gate's integer GTE screen of the re-quantised pose (when
    asked), and per corner count its faces' corners, classes and candidacy."""

    def __init__(self, pw, n, i, mm, cam, eye, crow=None, *, mesh=None, weights=None, mats=None):
        self.n, self.i, self.mm, self.eye = n, i, mm, eye
        mesh = mesh if mesh is not None else pw.meshes[n.mesh]
        self.mesh = mesh
        self.local = pw.local(n, i, mesh, weights)
        self.mats = mats if mats is not None else pw.mats(n, i)
        bone = self.bone = pw.bone_of(n, mesh)
        self.V = pw.pose(self.mats, bone, self.local)
        x, y, front = GC.project(self.V, cam)
        x, y = np.clip(np.nan_to_num(x), -1e6, 1e6), np.clip(np.nan_to_num(y), -1e6, 1e6)
        self.fscr = np.stack([x, y], 1)
        self.scr = np.floor(self.fscr).astype(np.int64)
        self.front = front
        det = np.linalg.det(self.mats[:, :3, :3])
        self.mirrored = bool((det < 0).any())
        # the viewer turns a node's faces round where THE MESH NODE's world determinant is negative (glTF's rule): a
        # one-bone node IS its matrix; a SKINNED node's mirror is in its joints while the mesh node keeps its own
        # (Blender 5.1: the skinned mesh object's det +1.0 on a bone-mirrored key) -- never a joint's
        self.flip = (det < 0) if n.joints is None else np.full(
            len(det), bool(np.linalg.det(pw.W.world(n.index, i, {})[:3, :3]) < 0))
        flip = self.flip
        self.iscr = self.iz = None
        if crow is not None:
            blocks = PropsWritten.requantise(self.mats)
            pn = np.rint(native(self.local)).astype(np.int64)
            self.iscr, self.iz = GC.gte(crow, blocks, pn, bone)
        # the viewer's front, per face and Z-order triangle: its written triangle counter-clockwise toward the eye,
        # clockwise where the node's world determinant is negative (glTF's rule; ``flip``)
        V = self.V

        def front_of(rep: np.ndarray) -> np.ndarray:
            a, b, c = V[rep[:, 0]], V[rep[:, 1]], V[rep[:, 2]]
            ccw = (np.cross(b - a, c - a) * (eye[None] - a)).sum(1) > 0
            return ccw ^ flip[bone[rep[:, 0]]]
        self.face_front, self.face_front2 = front_of(mm.rep), front_of(mm.rep2)
        self.f = {}
        for k, (fids, cw) in mm.by_k.items():
            pts = self.scr[cw]
            ok = front[cw].all(1)
            box = ((pts[..., 0].max(1) >= 0) & (pts[..., 0].min(1) < SCREEN_W) &
                   (pts[..., 1].max(1) >= 0) & (pts[..., 1].min(1) < SCREEN_H))
            cross = ((pts[:, 1, 0] - pts[:, 0, 0]) * (pts[:, 2, 1] - pts[:, 0, 1]) -
                     (pts[:, 1, 1] - pts[:, 0, 1]) * (pts[:, 2, 0] - pts[:, 0, 0]))
            nc = mm.geom.nc[fids]
            fr = self.face_front[fids]
            seen = ok & box
            cross2 = _xcross(pts, 1, 3, 2) if k == 4 else cross
            folded = ds2 = None
            if k == 4 and mm.fold_c3 is not None and (mm.fold_c3[fids] >= 0).any():
                # THE FOLD READING: a fold quad's second triangle on its WRITTEN c3' (as posed: collapsed onto c1 at
                # weight 1), shown either side where its primitive is doubleSided
                fc = mm.fold_c3[fids]
                folded = fc >= 0
                p2 = pts.copy()
                p2[folded, 3] = self.scr[fc[folded]]
                cross2 = _xcross(p2, 1, 3, 2)
                ds2 = nc.copy()
                ds2[folded] = mm.mesh.double_sided[mm.rep2_tri[fids[folded]]]
            cd = candidacy(k, seen, cross, cross2, nc, fr, self.face_front2[fids], self.fscr[cw], folded, ds2)
            cand, fold, big = cd["cand"], cd["fold"], cd["big"]
            div = flip = flip_height = tall = None
            if self.iscr is not None:
                ipts = self.iscr[cw]
                div = np.abs(pts - ipts).max(axis=(1, 2)).astype(float)
                div[(self.iz[cw] <= 0).any(1)] = math.inf
                turned, flip, height = flip_split(ipts, self.fscr[cw], nc)
                # reported: the heights of the slivers set aside that the position split alone would have kept
                # (every corner within 1 px), and the taller faces that turned and stay candidates
                flip_height = height[cand & flip & (div <= 1)]
                tall = cand & turned & ~flip & (div <= 1)
                div[flip] = math.inf
            self.f[k] = {"fids": fids, "cw": cw, "pts": pts, "seen": seen, "cross": cross, "nc": nc,
                         "cand": cand, "div": div, "flip": flip, "flip_height": flip_height, "tall": tall,
                         # what the viewer shows of the face: its first triangle, a quad's second (R5c S9: G5h's alias
                         # count reads which written faces show a packet's spot)
                         "shown": cd["shown"], "shown2": cd["shown2"],
                         "fold": fold, "big": big, "cross2": cross2, "nc_second": cd["nc_second"],
                         "folded": folded if folded is not None else np.zeros(len(fids), bool),
                         "fold_second": cd["fold_second"],
                         # the viewer's front against the float camera's class at the face's corners: a culled
                         # candidate the viewer shows whose float class is back is WOUND the wrong way round
                         "wound_off": ~nc & fr & (cross < 0)}

    def tri_front(self, fold_rest: bool = False) -> np.ndarray:
        """Every WRITTEN triangle's viewer front (index-buffer winding, glTF's determinant rule: ``flip``).
        ``fold_rest``: a fold triangle's (R5c S9) on its c3' AT REST -- its winding, whatever its weight collapses
        (G5c-o judges windings; the collapse is G5h's)."""
        t = self.mm.mesh.tris
        V = self.V
        fc = self.mm.fold_c3
        if fold_rest and fc is not None and (fc >= 0).any():
            V = V.copy()
            for fid in np.nonzero(fc >= 0)[0].tolist():
                V[fc[fid]] = V[self.mm.vert[fid][3]]
        a, b, c = V[t[:, 0]], V[t[:, 1]], V[t[:, 2]]
        return ((np.cross(b - a, c - a) * (self.eye[None] - a)).sum(1) > 0) ^ self.flip[self.bone[t[:, 0]]]


def _match(pk: Packets, s: Shot, tol: int) -> dict:
    """A shot's faces against a row's packets -> per corner count: (dmin per face (99: none within ``tol``),
    face, packet position in ``pk.k[k]``, distance) for every pair within ``tol``."""
    per = {}
    z = np.zeros(0, np.int64)
    for k, fk in s.f.items():
        dmin = np.full(len(fk["pts"]), 99, np.int64)
        ix = pk.k.get(k)
        if ix is None or not len(fk["pts"]):
            per[k] = (dmin, z, z, z)
            continue
        fi, pi, d = ix.pairs(fk["pts"], tol)
        np.minimum.at(dmin, fi, d)
        per[k] = (dmin, fi, pi, d)
    return per


def _rate(hit: int, of: int) -> float:
    return hit / of if of else math.nan


class _Stat(Counter):
    def rate(self, hit: str, of: str) -> float:
        return self[hit] / self[of] if self[of] else math.nan


class CreatureFaces:
    """The creature's WRITTEN faces (``gate_creature``: skinned through the written skin, mapped to container
    faces by the vertex map) at a key, for G5e-p's grouping."""

    def __init__(self, W, cap):
        self.ok = False
        if W.skin is None or cap.container is None or not cap.bone_count:
            return
        try:
            self.nat = GC.Native(cap.container)
            model = CR.creature_model(cap.container, cap.effect)[0]
            self.vmap = GC.VertexMap(W, self.nat, model)
        except (ValueError, IndexError, KeyError, struct.error, EC.ContainerError):
            return
        self.W, self.cap = W, cap
        self.by_mesh = []
        for v, _b, faces in self.nat.meshes:
            by = {}
            for k in (3, 4):
                fl = [f for f in faces if len(f) == k]
                if fl:
                    by[k] = np.array(fl, np.int64)
            self.by_mesh.append((len(v), by))
        self.ok = True

    def faces(self, i: int, row: int) -> dict:
        """{k: screen corners (n, k, 2)} of the creature's in-view informative faces at key ``i`` (|cross| >= 4)."""
        out = defaultdict(list)
        if not self.ok or not self.W.shown(i):
            return {}
        hide = CR.hide_in_force(self.cap, row)
        sk = self.W.skinned(i)
        cam = self.W.camera(i)
        for mi, (nv, by) in enumerate(self.by_mesh):
            if (hide >> mi) & 1 or mi >= len(sk):
                continue
            pos = self.vmap.pool(mi, sk[mi], nv)
            good = ~np.isnan(pos).any(1)
            x, y, fr = GC.project(np.nan_to_num(pos), cam)
            fr &= good
            scr = np.stack([np.floor(np.clip(np.nan_to_num(x), -1e6, 1e6)),
                            np.floor(np.clip(np.nan_to_num(y), -1e6, 1e6))], 1).astype(np.int64)
            for k, fa in by.items():
                pts = scr[fa]
                ok = fr[fa].all(1)
                cross = ((pts[:, 1, 0] - pts[:, 0, 0]) * (pts[:, 2, 1] - pts[:, 0, 1]) -
                         (pts[:, 1, 1] - pts[:, 0, 1]) * (pts[:, 2, 0] - pts[:, 0, 0]))
                out[k].append(pts[ok & (np.abs(cross) >= G5E_P_CROSS)])
        return {k: np.concatenate(v) for k, v in out.items() if v}


def deficit(groups) -> int:
    """THE G5e-p DEFICIT of one key: ``groups`` -- one Counter (candidate packet set S -> faces) per written
    contributor: each shown prop node, and the creature. Sum over S of ``max(0, n_S - |S|)``, less what each
    contributor ALONE would owe there: the creature's own faces (the design's creature-only part) and a node's
    own faces (a GEOM's faces that coincide on screen at a distance -- Leviathan's far grid, 5 faces on ef179)
    alias, they do not double a draw. A node written twice, or two nodes on one draw's packets, owe the rest."""
    total = Counter()
    for g in groups:
        total.update(g)
    d = 0
    for S, n in total.items():
        alone = sum(max(0, g.get(S, 0) - len(S)) for g in groups)
        d += max(0, max(0, n - len(S)) - alone)
    return d


# ---------------------------------------------------------------- the gates on one written cast
class PropGates:
    """G5c and G5e (all but G5e-x) on one written cast: ``run()`` -> the numbers, controls included."""

    def __init__(self, cap, glb_path, *, controls: bool = True, pl=None):
        self.cap, self.glb = cap, Path(glb_path)
        self.W = GC.Written(glb_path)
        self.pw = PropsWritten(glb_path, self.W)
        self.geoms = read_geoms(cap.container)
        self.maps = map_meshes(self.pw, self.geoms, cap)
        #: the GEOMs a REFUSED mesh read as: their draws are no gate's (G5e-c counts them apart, never unsupported)
        self.refused_geoms = {m.refused_geom for m in self.maps.values() if m.refused}
        self.controls, self.pl = controls, pl
        self.row_of = GC._rows(cap)
        self.prims_of = defaultdict(list)
        for pi, (row, _o, _b) in enumerate(cap.prims):
            self.prims_of[row].append(pi)
        self.gaps_of = defaultdict(list)
        for row, off, d in cap.gaps or ():
            self.gaps_of[row].append((off, d))
        self.nb = cap.bone_count or 0
        self.retired = retired_instances(cap) if controls else {}
        self.by_sig = defaultdict(list)
        for g in self.geoms.values():
            self.by_sig[g.sig].append(g)
        #: the wrong-GEOM swaps past G5c-p and G5e-p: (frame, node, sibling, hit, fresh, lone, candidates, deficit
        #: added)
        self.survivors = []

    def mm(self, n) -> MeshMap:
        return self.maps[(n.mesh, n.geom)]

    # -------------------------------------------------- G5c-map
    def g5c_map(self) -> dict:
        fail = Counter()
        for mm in self.maps.values():
            fail.update(mm.fail)
        shown_off = []
        for n in self.pw.nodes:
            shown = sum(self.pw.shown(n, i) for i in range(len(self.pw.frames)))
            if n.draws is not None and shown != n.draws:
                shown_off.append((n.name, shown, n.draws))
        fail["shown_not_ff9_draws"] += len(shown_off)
        meshes = len(self.maps)
        return {"meshes": meshes, "nodes": len(self.pw.nodes), "failures": sum(fail.values()), "by_kind": dict(fail),
                # an AMBIGUOUS mesh (:func:`mesh_reading`): no gate reads it, and view_gates exits 2 naming it
                "refused": sorted({m.refused for m in self.maps.values() if m.refused}),
                "readings": dict(Counter(m.reading for m in self.maps.values() if m.reading)),
                "exploded": sum(1 for m in self.maps.values() if m.exploded),
                "targets": sum(len(m.target_record) for m in self.maps.values()),
                "unnamed_faces": sum(getattr(m, "unnamed_faces", 0) for m in self.maps.values()),
                "rule_share_min": min((m.rule_share for m in self.maps.values() if m.geom is not None), default=1.0),
                "shown_off": shown_off[:4]}

    # -------------------------------------------------- the key pass: G5c-p/k/o/v, G5e-p/c, the controls
    def run(self, progress=None) -> dict:
        t0 = time.time()
        pw, W, cap, pl = self.pw, self.W, self.cap, self.pl
        st = _Stat()
        k_rates, v_errs, e_def = [], [], []
        cre = CreatureFaces(W, cap)
        draws_of = defaultdict(list)
        key_rows = {self.row_of[f] for f in pw.frames}
        ec = {"claims": 0, "found": 0, "off_keys": 0, "unsupported": [], "refused": 0}
        if pl is not None:
            for d in pl.draws:
                if d.row in key_rows:
                    draws_of[d.row].append(d)
                else:
                    ec["off_keys"] += 1
        n_keys = len(pw.frames)
        for i, f in enumerate(pw.frames):
            row = self.row_of[f]
            cam = W.camera(i)
            eye = np.asarray(cam[0], float)
            crow = cap.camera[row]
            shots = []
            for n in pw.nodes:
                mm = self.mm(n)
                if mm.geom is not None and pw.shown(n, i):
                    shots.append(Shot(pw, n, i, mm, cam, eye, crow))
            busy = shots or draws_of.get(row) or self.retired.get(row)
            pk = Packets(cap, self.prims_of.get(row, ())) if busy else None
            self._claims(ec, draws_of.get(row, ()), shots, pk, pl)
            if not shots:
                if self.controls:
                    self._retired(st, row, pk, set())
                continue
            groups = []                                     # per shot: candidate packet set S -> faces
            explained = []                                  # per shot: the packets its in-view faces hit at 1 px
            pers = [_match(pk, s, 2) for s in shots]
            near = packet_nearest(pk, shots, pers)          # G5c-o scores a face against packets it OWNS
            for s, per in zip(shots, pers):
                nk = _Stat()
                own = set()
                best = {}                                   # matched face -> (corner count, nearest packet pos)
                sets = Counter()
                for k, fk in s.f.items():
                    dmin, fi, pi, d = per[k]
                    cand, div, ix = fk["cand"], fk["div"], pk.k[k]
                    nsec = fk["nc_second"]
                    for tol in (1, 2):
                        sel = cand & (div <= tol)
                        hit = sel & (dmin <= tol)
                        st[f"cand{tol}"] += int(sel.sum())
                        st[f"hit{tol}"] += int(hit.sum())
                        st[f"div{tol}"] += int((cand & (div > tol)).sum())
                        st[f"nc_cand{tol}"] += int((sel & fk["nc"]).sum())
                        st[f"nc_hit{tol}"] += int((hit & fk["nc"]).sum())
                        # the no-cull quads a candidate by their SECOND triangle alone (the first collapsed): S8's new
                        # candidates, counted apart so the change is measured
                        st[f"nc_second_cand{tol}"] += int((sel & nsec).sum())
                        st[f"nc_second_hit{tol}"] += int((hit & nsec).sum())
                        nk[f"cand{tol}"] += int(sel.sum())
                        nk[f"hit{tol}"] += int(hit.sum())
                    if nsec.any():
                        st["nc_second"] += int(nsec.sum())
                        st["nc_second_area2_max"] = max(st["nc_second_area2_max"], int(np.abs(fk["cross2"][nsec]).max()))
                    # R5c S9, THE FOLD READING: fold quads in view, and those a candidate by their second triangle alone
                    # (the game drew them with the kit's first triangle back or edge-on: R1'S LEFTOVER)
                    fsec = fk["fold_second"]
                    st["fold_quads_seen"] += int((fk["folded"] & fk["seen"]).sum())
                    st["fold_quads_cand"] += int((fk["folded"] & cand).sum())
                    st["fold_quads_hit1"] += int((fk["folded"] & cand & (div <= 1) & (dmin <= 1)).sum())
                    st["fold_second"] += int(fsec.sum())
                    st["fold_second_hit1"] += int((fsec & (div <= 1) & (dmin <= 1)).sum())
                    for tol in (1, 2):
                        st[f"fold_second_cand{tol}"] += int((fsec & (div <= tol)).sum())
                        st[f"fold_second_hit{tol}x"] += int((fsec & (div <= tol) & (dmin <= tol)).sum())
                    st["cand"] += int(cand.sum())
                    st["flip"] += int((cand & fk["flip"]).sum())
                    fh = fk["flip_height"]
                    st["flip_kept"] += len(fh)
                    st["flip_height_max_milli"] = max(st["flip_height_max_milli"],
                                                      int(fh.max() * 1000) if len(fh) else 0)
                    st["flip_tall"] += int(fk["tall"].sum())
                    st["wound_off"] += int((cand & fk["wound_off"]).sum())
                    # THE FOLD SPLIT, scored apart: how many, of which kind, and how many the game drew anyway
                    fold = fk["fold"]
                    if fold.any():
                        st["fold"] += int(fold.sum())
                        st["fold_collapsed"] += int((fold & ~fk["big"]).sum())
                        st["fold_hit1"] += int((fold & (dmin <= 1)).sum())
                        st["fold_area2_max"] = max(st["fold_area2_max"], int(np.abs(fk["cross2"][fold]).max()))
                        st["fold_area2_200"] += int((np.abs(fk["cross2"][fold]) >= 400).sum())
                    w1 = d <= 1
                    fi1, pi1, d1 = fi[w1], pi[w1], d[w1]
                    own.update(ix.ids[pi1[fk["seen"][fi1]]].tolist())
                    if not len(fi1):
                        continue
                    # G5c-o: each face in view matched at 1 px, and the nearest packet it OWNS
                    use = fk["seen"][fi1]
                    fu, pu = fi1[use], pi1[use]
                    bf, bp = nearest_owned(fu, pu, pair_rank(fk["pts"][fu], ix.pts[pu], d1[use]), near[k])
                    best.update((int(a), (k, int(b))) for a, b in zip(fk["fids"][bf].tolist(), bp.tolist()))
                    # G5e-p: the candidate packet set S of each matched candidate face, |cross| >= 4
                    good = cand[fi1] & (div[fi1] <= 1) & (np.abs(fk["cross"][fi1]) >= G5E_P_CROSS)
                    S = defaultdict(set)
                    for a, b in zip(fi1[good].tolist(), ix.ids[pi1[good]].tolist()):
                        S[a].add(b)
                    sets.update(frozenset(v) for v in S.values())
                if best:
                    self._orientation(st, s, best, pk)
                if nk["cand2"] >= G5C_K_CAND:
                    k_rates.append((nk["hit2"] / nk["cand2"], s.n.name, f))
                st["node_keys"] += 1
                st["mir_node_keys"] += s.mirrored
                groups.append(sets)
                explained.append(own)
            # ---- G5e-p: the key's deficit, the creature's written faces included
            touched = set().union(*(S for g in groups for S in g))
            cre_sets = self._creature_sets(cre, i, row, pk, touched) if touched else Counter()
            dk = deficit(groups + [cre_sets])
            st["e_matched"] += sum(sum(g.values()) for g in groups)
            if dk:
                e_def.append((f, dk))
            # ---- G5c-v (claim-free)
            win = Windows(self.gaps_of.get(row, ()), cap.summon[row]["arena_off"] if cap.summon is not None else None,
                          self.nb)
            for s in shots:
                v_errs.append((self._g5cv(win, s.local, s.V, s.n, s.mesh), s.n.name, f))
            if self.controls:
                every = set().union(*explained)
                self._retired(st, row, pk, every)
                self._controls(st, i, cam, eye, shots, pk, every, explained, win, groups, cre_sets)
            if progress is not None:
                progress(i + 1, n_keys)
        found = sum(1 for e, _n, _f in v_errs if e <= G5C_V_TOL)
        worst_v = max(v_errs, default=(0.0, None, None))
        k_min = min(k_rates, default=(math.nan, None, None))
        out = {"keys": n_keys, "node_keys": st["node_keys"], "stat": dict(st),
               "p1": st.rate("hit1", "cand1"), "p2": st.rate("hit2", "cand2"),
               "nc_p1": st.rate("nc_hit1", "nc_cand1"), "nc_p2": st.rate("nc_hit2", "nc_cand2"),
               "front_p1": _rate(st["hit1"] - st["nc_hit1"], st["cand1"] - st["nc_cand1"]),
               "front_p2": _rate(st["hit2"] - st["nc_hit2"], st["cand2"] - st["nc_cand2"]),
               "div1": st["div1"] / st["cand"] if st["cand"] else math.nan,
               "div2": st["div2"] / st["cand"] if st["cand"] else math.nan,
               "flip": st["flip"], "flip_kept": st["flip_kept"], "flip_tall": st["flip_tall"],
               "flip_height_max": st["flip_height_max_milli"] / 1000.0, "wound_off": st["wound_off"],
               "fold": st["fold"] / (st["cand"] + st["fold"]) if st["cand"] + st["fold"] else math.nan,
               "fold_n": st["fold"], "fold_collapsed": st["fold_collapsed"], "fold_hit1": st["fold_hit1"],
               "fold_area_max": st["fold_area2_max"] / 2, "fold_200": st["fold_area2_200"],
               "nc_second": st["nc_second"], "nc_second_area_max": st["nc_second_area2_max"] / 2,
               "nc_second_n": (st["nc_second_hit1"], st["nc_second_cand1"], st["nc_second_hit2"],
                               st["nc_second_cand2"]),
               # G5c-p as it read before S8 scored them: the same counts less the new candidates
               "p1_before": _rate(st["hit1"] - st["nc_second_hit1"], st["cand1"] - st["nc_second_cand1"]),
               "p2_before": _rate(st["hit2"] - st["nc_second_hit2"], st["cand2"] - st["nc_second_cand2"]),
               # R5c S9: G5c-p without the fold quads scored by their second triangle alone (S8's population: the fold
               # split set them aside), and those quads' own hits at 1 / 2 px
               "p1_before_fold": _rate(st["hit1"] - st["fold_second_hit1x"], st["cand1"] - st["fold_second_cand1"]),
               "p2_before_fold": _rate(st["hit2"] - st["fold_second_hit2x"], st["cand2"] - st["fold_second_cand2"]),
               "fold_second_n": (st["fold_second_hit1x"], st["fold_second_cand1"], st["fold_second_hit2x"],
                                 st["fold_second_cand2"]),
               "k_min": k_min[0], "k_min_at": k_min[1:], "k_n": len(k_rates),
               "k_below_half": sum(1 for r, _n, _f in k_rates if r < 0.5),
               "o": (st["o_cull_agree"] + st["o_nc_agree"]) / max(st["o_cull"] + st["o_nc"], 1),
               "o_cull": st.rate("o_cull_agree", "o_cull"), "o_nc": st.rate("o_nc_agree", "o_nc"),
               "o_n": st["o_cull"] + st["o_nc"],
               "o_mirrored": (st["mir_o_cull_agree"] + st["mir_o_nc_agree"], st["mir_o_cull"] + st["mir_o_nc"]),
               "o_mir": _rate(st["mir_o_cull_agree"] + st["mir_o_nc_agree"], st["mir_o_cull"] + st["mir_o_nc"]),
               "mir_node_keys": st["mir_node_keys"],
               "o_folded": (st["o_folded"], st["o_drawn_quads"]),
               # R5c S9: the fold quads (THE FOLD READING) -- in view, candidates, hit at 1 px; those a candidate by their
               # second triangle alone (R1's leftover) and hit; their drawn-half triangles shown either side (G5c-o)
               "fold_quads": {k: st["fold_quads_" + k] for k in ("seen", "cand", "hit1")},
               "fold_second": (st["fold_second_hit1"], st["fold_second"]),
               "o_fold_ds": (st["o_fold_ds_back"], st["o_fold_ds"]),
               "v_n": len(v_errs), "v_found": found, "v_worst": worst_v[0], "v_worst_at": worst_v[1:],
               "e_deficit": sum(d for _f, d in e_def), "e_key_max": max((d for _f, d in e_def), default=0),
               "e_keys": e_def[:6], "e_matched": st["e_matched"], "creature_in_e": cre.ok,
               "e_c": {"claims": ec["claims"], "found": ec["found"],
                       "rate": ec["found"] / ec["claims"] if ec["claims"] else math.nan,
                       "unsupported": len(ec["unsupported"]), "unsupported_at": ec["unsupported"][:4],
                       "off_keys": ec["off_keys"], "refused": ec["refused"]},
               "seconds": round(time.time() - t0, 1)}
        if self.controls:
            out["ctl"] = {
                "nudge": st.rate("nudge_ha", "nudge_ca"), "nudge_all": st.rate("nudge_h", "nudge_c"),
                "nudge_aliased": 1 - st["nudge_ca"] / st["nudge_c"] if st["nudge_c"] else math.nan,
                "nudge_n": st["nudge_ca"],
                "stale": st.rate("stale_ha", "stale_ca"), "stale_all": st.rate("stale_h", "stale_c"),
                "stale_aliased": 1 - st["stale_ca"] / st["stale_c"] if st["stale_c"] else math.nan,
                "stale_n": st["stale_ca"], "stale_moved": st["stale_moved"], "stale_still": st["stale_still"],
                "v_stale": (st["vstale_found"], st["vstale_n"]),
                "wrong": (st["wrong_survive"], st["wrong_n"]), "wrong_by_p": st["wrong_by_p"],
                "wrong_by_e": st["wrong_by_e"], "wrong_p_max": st["wrong_p_max_milli"] / 1000.0,
                "wrong_indistinct": st["wrong_indistinct"], "wrong_doubled": st["wrong_doubled"],
                "wrong_clustered": st["wrong_clustered"],
                "wrong_past": [list(x) for x in self.survivors[:16]],
                "retired": {k: st[t + "_" + k] for t in ("ret",) for k in ("draws", "hit", "faces", "aliased")},
                "retired_last": {k: st["retl_" + k] for k in ("draws", "hit", "faces", "aliased")},
                "wrong_aliased": st["wrong_faces_aliased"] / st["wrong_faces"] if st["wrong_faces"] else math.nan}
        return out

    def _claims(self, ec: dict, draws, shots, pk, pl) -> None:
        """G5e-c on one key: each draw's claimed packets, re-found by the written node of its GEOM there whose
        integer-GTE faces (the re-quantised written pose, the captured camera) re-find the most of them --
        every corner within 1 px, in order."""
        for d in draws:
            fam = pl.families[d.family]
            if fam.geom in self.refused_geoms:            # a refused mesh's draw: its own consequence, n/a
                ec["refused"] += 1
                continue
            fids = np.array(list(d.ties.keys()), np.int64)
            pids = list(d.ties.values())
            ec["claims"] += len(pids)
            best = 0
            cands = [s for s in shots if s.mm.geom.base == fam.geom and s.mm.exploded == fam.exploded]
            if cands and len(fids):
                where = [pk.where.get(p) for p in pids]
                okp = np.array([w is not None for w in where])
                pts = np.zeros((len(pids), 4, 2), np.int64)
                kk = np.zeros(len(pids), np.int64)
                for j, w in enumerate(where):
                    if w is not None:
                        kk[j] = w[0]
                        pts[j, :w[0]] = pk.k[w[0]].pts[w[1]]
                for s in cands:
                    vp = s.mm.vert_pad[fids]
                    fk = s.mm.face_k[fids]
                    got = s.iscr[vp]
                    diff = np.abs(got - pts).max(axis=2)
                    diff[np.arange(4)[None, :] >= fk[:, None]] = 0
                    ok = okp & (fk == kk) & (diff.max(1) <= 1)
                    best = max(best, int(ok.sum()))
            ec["found"] += best
            if len(pids) and not best:
                ec["unsupported"].append((d.row, d.off, hex(fam.geom)))

    # -------------------------------------------------- pieces of the key pass
    @staticmethod
    def _hits(pk, pts_by_k: dict, explained: set) -> dict:
        """THE ALIAS RULE, per corner count: ``(hit, aliased)`` -- a face HITS when a row packet lies within 1 px
        of every corner, in order; it is ALIASED when every packet it hits is one the key's written faces already
        hit (a perturbed face on a packet the written cast explains is no test: Leviathan's periodic surface,
        Ark's repeated copies, a far node whose faces all lie within a pixel or two)."""
        out = {}
        for k, pts in pts_by_k.items():
            hit = np.zeros(len(pts), bool)
            fresh = np.zeros(len(pts), bool)
            ix = pk.k.get(k)
            if ix is not None and len(pts):
                fi, pi, _d = ix.pairs(pts, 1)
                hit[fi] = True
                new = np.array([x not in explained for x in ix.ids[pi].tolist()], bool)
                fresh[fi[new]] = True
            out[k] = (hit, hit & ~fresh)
        return out

    @staticmethod
    def _lone(pk, pts_by_k: dict, explained: set) -> int:
        """How many faces hit (a row packet within 1 px of every corner, in order) ONLY packets outside
        ``explained`` -- none the key's written faces hit."""
        n = 0
        for k, pts in pts_by_k.items():
            ix = pk.k.get(k)
            if ix is None or not len(pts):
                continue
            fi, pi, _d = ix.pairs(pts, 1)
            new = np.array([x not in explained for x in ix.ids[pi].tolist()], bool)
            hit = np.zeros(len(pts), bool)
            known = np.zeros(len(pts), bool)
            hit[fi] = True
            known[fi[~new]] = True
            n += int((hit & ~known).sum())
        return n

    @staticmethod
    def _orientation(st, s, best: dict, pk) -> None:
        """G5c-o on one shot: each WRITTEN triangle of a face matched at 1 px against the matched packet's own
        screen class OF THAT TRIANGLE -- ``c0 c1 c2``, or a quad's ``c1 c3 c2`` (the GPU draws a quad's second
        triangle unculled, so on a FOLDED quad the two triangles' classes differ) -- where that triangle's
        packet cross is at least ``G5C_O_CROSS``. Also counted: FOLDED culled quads, drawn (first triangle front)
        with the second triangle facing away -- the plugin shows it, a viewer that culls hides it."""
        mm = s.mm
        tface, tpart = mm.tri_face, mm.tri_part
        tf = s.tri_front(fold_rest=True)
        tags = ("", "mir_") if s.mirrored else ("",)
        for ti in np.nonzero(tface >= 0)[0].tolist():
            got = best.get(int(tface[ti]))
            if got is None:
                continue
            k, pos = got
            ix = pk.k[k]
            cr = int(ix.cross2[pos] if tpart[ti] == 1 else ix.cross[pos])
            if abs(cr) < G5C_O_CROSS:
                continue
            nc = bool(mm.geom.nc[tface[ti]])
            cls = "nc" if nc else "cull"
            agree = bool(tf[ti]) == (cr > 0)
            for tag in tags:                               # a mirrored node-key counts in G5c-o AND in its own bar
                st[tag + "o_" + cls] += 1
                st[tag + "o_" + cls + "_agree"] += agree
            # THE FOLD's drawn half: a culled quad drawn whole (first triangle front) whose second triangle faces away --
            # hidden by a viewer where it sits on a SINGLE-SIDED primitive; a fold quad's (R5c S9: doubleSided) is shown
            ds = bool(mm.mesh.double_sided[ti])
            if k == 4 and tpart[ti] == 1 and not nc and ix.cross[pos] > 0 and cr < 0:
                if ds:
                    st["o_fold_ds_back"] += 1
                else:
                    st["o_folded"] += 1                    # drawn whole by the game, half culled by a viewer
            if k == 4 and tpart[ti] == 1 and not nc and ix.cross[pos] > 0:
                st["o_drawn_quads"] += 1
                st["o_fold_ds"] += ds

    def _creature_sets(self, cre, i, row, pk, touched: set) -> Counter:
        """The creature's written faces' candidate packet sets, where they can meet a prop face's set."""
        if not cre.ok:
            return Counter()
        faces = cre.faces(i, row)
        out = Counter()
        for k, pts in faces.items():
            ix = pk.k.get(k)
            if ix is None or not len(pts):
                continue
            fi, pi, _d = ix.pairs(pts, 1)
            ids = ix.ids[pi]
            near = defaultdict(set)
            for a, b in zip(fi.tolist(), ids.tolist()):
                near[a].add(b)
            for a, ps in near.items():
                if ps & touched:
                    out[frozenset(ps)] += 1
        return out

    def _g5cv(self, win, local, V, n, mesh, bone=None) -> float:
        """G5c-v of one node-key: the worst bone's best window error over its posed span."""
        p = native(local)
        w = V * RX / F.SCALE
        span = max(float(np.linalg.norm(w.max(0) - w.min(0))), 1.0)
        bone = self.pw.bone_of(n, mesh) if bone is None else bone
        worst = 0.0
        for b in np.unique(bone):
            sel = np.nonzero(bone == b)[0]
            pu, iu = np.unique(p[sel], axis=0, return_index=True)
            wu = w[sel][iu]
            pick = np.linspace(0, len(pu) - 1, min(10, len(pu))).astype(int)
            err, off = win.search(pu[pick], wu[pick])
            if off is not None:
                k = int(np.nonzero(win.off == off)[0][0])
                err = float(np.abs(pu @ win.R[k].T + win.t[k] - wu).max())
            worst = max(worst, err / span)
        return worst

    def _controls(self, st, i, cam, eye, shots, pk, every, explained, win, groups, cre_sets):
        pw = self.pw
        # ---- the nudge: candidates of the split, +NUDGE_PX in x, alias-excluded
        for s in shots:
            q = {}
            for k, fk in s.f.items():
                sel = fk["cand"] & (fk["div"] <= 1)
                q[k] = (fk["pts"][sel] + np.array([NUDGE_PX, 0]))
            for k, (hit, al) in self._hits(pk, q, every).items():
                st["nudge_c"] += len(hit)
                st["nudge_h"] += int(hit.sum())
                st["nudge_ca"] += int((~al).sum())
                st["nudge_ha"] += int((hit & ~al).sum())
        # ---- STALE-6: the node's own TRS and weights STALE_KEYS keys earlier, through this key's camera
        j = i - STALE_KEYS
        if j >= 0:
            for s in shots:
                n = s.n
                if not pw.shown(n, j):
                    continue
                o = Shot(pw, n, i, s.mm, cam, eye, None, weights=pw.weights(n, j), mats=pw.mats(n, j))
                both = s.front & o.front
                if not both.any():
                    continue
                move = np.abs(o.scr - s.scr)[both].max(1)
                if np.median(move) <= STALE_MOVED_PX:
                    st["stale_still"] += 1
                else:
                    st["stale_moved"] += 1
                    q = {k: fk["pts"][fk["cand"]] for k, fk in o.f.items()}
                    for k, (hit, al) in self._hits(pk, q, every).items():
                        st["stale_c"] += len(hit)
                        st["stale_h"] += int(hit.sum())
                        st["stale_ca"] += int((~al).sum())
                        st["stale_ha"] += int((hit & ~al).sum())
                # G5c-v stale: the node's TRS 6 keys earlier on its CURRENT vertices (G5c-v reads the TRS, never
                # the weights: an exploded node whose snapshot moved under a still matrix is no test), on node-keys
                # where that moves a vertex beyond the tolerance
                ws = PropsWritten.pose(pw.mats(n, j), s.bone, s.local)
                wn, wo = s.V * RX / F.SCALE, ws * RX / F.SCALE
                span = max(float(np.linalg.norm(wn.max(0) - wn.min(0))), 1.0)
                if np.abs(wn - wo).max() > G5C_V_TOL * span:
                    st["vstale_n"] += 1
                    st["vstale_found"] += self._g5cv(win, s.local, ws, n, s.mesh) <= G5C_V_TOL
        # ---- WRONG GEOM: each node-key worn with a sibling GEOM's mesh shown at the same key, its faces
        # alias-excluded against the node's OWN packets (a sibling that overlaps the GEOM it replaces is no test:
        # Madeen's overlapping families); landing on ANOTHER node's packets is what G5e-p catches (Shiva's
        # co-located shards). A swap left with fewer than G5C_K_CAND non-aliased candidates is INDISTINCT
        if len(shots) > 1:
            for a, s in enumerate(shots):
                # another GEOM, never a twin (the same faces at the same positions: no swap to see)
                sib = next((shots[(a + b) % len(shots)] for b in range(1, len(shots))
                            if shots[(a + b) % len(shots)].mm.geom.base not in [s.mm.geom.base, *s.mm.twins]),
                           None)
                if sib is None:
                    continue
                w = Shot(pw, s.n, i, sib.mm, cam, eye, None, mesh=sib.mesh, weights=pw.weights(sib.n, i),
                         mats=s.mats)
                q = {k: fk["pts"][fk["cand"]] for k, fk in w.f.items()}
                hits = self._hits(pk, q, explained[a])
                cand = sum(int((~al).sum()) for _h, al in hits.values())
                hit = sum(int((h & ~al).sum()) for h, al in hits.values())
                st["wrong_faces"] += sum(len(x) for x in q.values())
                st["wrong_faces_aliased"] += sum(int(al.sum()) for _h, al in hits.values())
                if cand < G5C_K_CAND:
                    st["wrong_indistinct"] += 1
                    continue
                st["wrong_n"] += 1
                rate = hit / cand
                if rate < WRONG_P:
                    st["wrong_by_p"] += 1
                    continue
                st["wrong_p_max_milli"] = max(st["wrong_p_max_milli"], int(rate * 1000))
                swapped = list(groups)
                swapped[a] = self._shot_sets(w, pk)
                d_sw = deficit(swapped + [cre_sets])
                if d_sw > G5E_P_KEY:
                    st["wrong_by_e"] += 1
                    continue
                added = d_sw - deficit(groups + [cre_sets])
                # past both: where does it land? Every hit beyond the node's own packets on packets ANOTHER
                # written node's faces hit, with room (G5e-p within its allowance) -- a DOUBLED face the cast
                # writes once (a stacked draw it does not hold): no gate reading the written side can tell a
                # wrong GEOM there from the copy the cast left out; counted apart, disclosed. Any hit on packets
                # NO written face hits is a SURVIVOR: the swap explains what the written cast does not
                fresh = sum(int((h & ~al).sum()) for h, al in self._hits(pk, q, every).values())
                # ... and a face whose every hit is such a packet is a LONE hit: a face that also lands on packets
                # the written faces hit sits in a CLUSTER of coincident packets (Ark f229-231: tiny faces with 4-9
                # packets within 1 px) and says nothing alone
                lone = self._lone(pk, q, every)
                kind = wrong_class(fresh, lone, added)
                st[{"doubled": "wrong_doubled", "clustered": "wrong_clustered"}.get(kind, "wrong_survive")] += 1
                if kind == "survivor":
                    st["wrong_survive_rate_milli"] = max(st["wrong_survive_rate_milli"], int(rate * 1000))
                self.survivors.append((self.pw.frames[i], s.n.name, sib.n.name, hit, fresh, lone, cand, added))

    def _retired(self, st, row, pk, every: set) -> None:
        """THE RETIRED LINK control on one key (``retired_instances``, ``retired_faces``)."""
        # ---- THE RETIRED LINK: each slot pointer in this tick's arena but in no gap, admitted as a draw -- as read
        # and as last drawn -- alias-excluded against the key's written faces (Leviathan's flipbook shares a pose
        # and faces: a retired slot's last matrix lands on a sibling frame's packets), the harshest GEOM kept
        for gi, m_now, m_last in self.retired.get(row, ()):
            rec = self.cap.geoms[gi]
            for tag, m, info in (("ret", m_now, False), ("retl", m_last, True)):
                if m is None:
                    continue
                best = None
                for got in retired_faces(self.cap, row, m, rec, self.by_sig, info):
                    hits = self._hits(pk, got, every)
                    h = sum(int((x & ~al).sum()) for x, al in hits.values())
                    c = sum(int((~al).sum()) for _x, al in hits.values())
                    a_n = sum(int(al.sum()) for _x, al in hits.values())
                    if best is None or h > best[0]:
                        best = (h, c, a_n)
                st[tag + "_draws"] += 1
                if best is not None:
                    st[tag + "_hit"] += best[0]
                    st[tag + "_faces"] += best[1]
                    st[tag + "_aliased"] += best[2]

    @staticmethod
    def _shot_sets(s, pk) -> Counter:
        out = Counter()
        for k, fk in s.f.items():
            ix = pk.k.get(k)
            if ix is None:
                continue
            rows = np.nonzero(fk["cand"])[0]
            fi, pi, _d = ix.pairs(fk["pts"][rows], 1)
            near = defaultdict(set)
            for x, y in zip(rows[fi].tolist(), ix.ids[pi].tolist()):
                near[x].add(y)
            for x, ps in near.items():
                if abs(int(fk["cross"][x])) >= G5E_P_CROSS:
                    out[frozenset(ps)] += 1
        return out


# ---------------------------------------------------------------- the retired-link control (raw capture only)
def retired_instances(cap) -> dict:
    """THE RETIRED LINKS of a capture: per camera row, every slot whose matrix pointer lies IN that tick's arena
    but in NO gap of it (a pointer that never moved: on the nine its 32 bytes are packet words now, never a
    strict matrix) -> ``[(record, the matrix as read there, the matrix the slot last held inside a gap or None)]``,
    once per (row, offset, record)."""
    gaps = defaultdict(list)
    for row, off, d in cap.gaps or ():
        gaps[row].append((off, len(d)))
    last: dict = {}
    seen = set()
    out = defaultdict(list)
    for s in sorted(cap.effslots or (), key=lambda x: (x["row"], x["slot"])):
        row, m_off, gi = s["row"], s["m_off"], s["geom"]
        if m_off < 0 or gi < 0 or s["m"] is None:
            continue
        if any(off <= m_off and m_off + 32 <= off + n for off, n in gaps.get(row, ())):
            last[s["slot"]] = s["m"]
            continue
        if (row, m_off, gi) not in seen:
            seen.add((row, m_off, gi))
            out[row].append((gi, s["m"], last.get(s["slot"])))
    return out


def retired_faces(cap, row: int, m, rec: dict, by_sig: dict, informative_only: bool) -> list:
    """A retired link admitted as a draw: its record's faces through the integer GTE of ``m`` and the captured
    camera -> one ``{k: candidate corners}`` per container GEOM the record fits (header signature and exact
    pool, or EXPLODED: the corner total). Candidates: every corner in front, the box meeting the screen, front
    class or no-cull -- and, ``informative_only``, no corner on the clamp and ``|cross| >= INFORMATIVE``."""
    pos = record_positions(rec)
    out = []
    for g in by_sig.get(_geom_sig(rec["head"]), ()):
        fl = g.faces if len(pos) == g.n_vert else g.corners if len(pos) == g.n_corners else None
        if fl is None:
            continue
        scr, z = GC.gte(cap.camera[row], [(list(m[0]), list(m[1]))], pos, np.zeros(len(pos), np.int64))
        got = {}
        for k in (3, 4):
            sel = [fi for fi, f in enumerate(fl) if len(f) == k]
            if not sel:
                continue
            fa = np.array([fl[fi] for fi in sel], np.int64).reshape(-1, k)
            nc = g.nc[sel]
            pts = scr[fa]
            cr = _xcross(pts, 0, 1, 2)
            cand = ((z[fa] > 0).all(1) & (pts[..., 0].max(1) >= 0) & (pts[..., 0].min(1) < SCREEN_W) &
                    (pts[..., 1].max(1) >= 0) & (pts[..., 1].min(1) < SCREEN_H) & (nc | (cr > 0)))
            if informative_only:
                cand &= ~((pts == -1024) | (pts == 1023)).any(axis=(1, 2)) & (np.abs(cr) >= INFORMATIVE)
            got[k] = pts[cand]
        out.append(got)
    return out


# ---------------------------------------------------------------- the mutations of the written file
def _add_accessor(gltf: dict, blob: bytearray, arr: np.ndarray, comp: int, typ: str) -> int:
    """Append ``arr`` to the binary as a new accessor -> its index (4-aligned, a view of its own)."""
    dt = {5126: "<f4", 5125: "<u4", 5123: "<u2"}[comp]
    data = np.ascontiguousarray(arr, dtype=dt).tobytes()
    blob.extend(b"\x00" * (-len(blob) % 4))
    gltf["bufferViews"].append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)})
    blob.extend(data)
    acc = {"bufferView": len(gltf["bufferViews"]) - 1, "componentType": comp, "count": len(arr), "type": typ}
    if comp == 5126 and typ == "SCALAR":
        acc["min"], acc["max"] = [float(np.min(arr))], [float(np.max(arr))]
    gltf["accessors"].append(acc)
    return len(gltf["accessors"]) - 1


MUTATIONS = ("reversed_indices", "negated_scale", "position_shifted", "sibling_mesh", "triangles_dropped",
             "keys_late", "forced_hidden", "weights_late", "duplicated_node", "mirror_unwound", "second_reversed")


def mutate(glb_path, kind: str, out_path, cap=None) -> Path:
    """One MUTATION of a written cast (each must fail a gate) -> the mutated copy, or None where it has no
    target (``weights_late`` on a cast without morph weights):

    * ``reversed_indices``  -- every prop triangle wound the other way (G5c-o must fall under the reversed bar);
    * ``negated_scale``     -- the most-shown node's x scale negated on every key;
    * ``position_shifted``  -- that node's mesh moved 5 native units in x;
    * ``sibling_mesh``      -- that node wears another GEOM's mesh;
    * ``triangles_dropped`` -- 30% of every prop primitive's triangles dropped;
    * ``keys_late``         -- every prop channel keyed one frame late;
    * ``forced_hidden``     -- one shown key of that node forced to scale 0;
    * ``weights_late``      -- every SNAPSHOT morph-weight track one key late (Shiva; a FOLD's weights, R5c S9, are
      G5h's, whose own weights-late control reads them: :func:`fold_mesh`);
    * ``duplicated_node``   -- G5e-p's control: that node duplicated on 10 of its shown keys;
    * ``mirror_unwound``    -- THE MIRROR LAW undone: every mesh a MIRRORED node wears (a shown key with a negative
      world determinant, by the gate's own read) wound back the plain way -- the file S5 wrote (ef186, Ark);
    * ``second_reversed``   -- every culled quad's SECOND written triangle (``c1 c3 c2``, by the gate's own map of
      ``cap``'s container) wound the other way: G5c-o must fall (each drawn quad's second triangle against its own
      class), and G5c-p wherever the viewer then shows a culled quad's back half; THE FOLD SPLIT never grows (it
      sets no wrongly wound half aside) -- or None where no written mesh has a culled quad."""
    g, b = _gltf_io.read_glb(glb_path)
    g = copy.deepcopy(g)
    blob = bytearray(b)
    W = GC.Written(glb_path)
    pw = PropsWritten(glb_path, W)
    an = g["animations"][0]
    nkeys = len(pw.frames)
    times = np.array([F.frame_time(f) for f in pw.frames], float)
    shown = {n.index: [i for i in range(nkeys) if pw.shown(n, i)] for n in pw.nodes}
    top = max(pw.nodes, key=lambda n: len(shown[n.index]))
    prop_nodes = {n.index for n in pw.nodes} | {j for n in pw.nodes for j in (n.joints or ())}

    def channel(node, path):
        return next((c for c in an["channels"] if c["target"].get("node") == node and c["target"].get("path") == path),
                    None)

    def dense(node, path, values, typ):
        """Rewrite one channel densely on the camera's keys."""
        c = channel(node, path)
        flat = np.array([v for row in values for v in row], float)
        an["samplers"].append({"input": _add_accessor(g, blob, times, 5126, "SCALAR"),
                               "output": _add_accessor(g, blob, flat.reshape(-1, 1) if typ == "SCALAR" else
                                                       flat.reshape(len(values), -1), 5126, typ),
                               "interpolation": "STEP"})
        if c is None:
            an["channels"].append({"sampler": len(an["samplers"]) - 1, "target": {"node": node, "path": path}})
        else:
            c["sampler"] = len(an["samplers"]) - 1

    if kind == "reversed_indices":
        for m in pw.meshes.values():
            for p in g["meshes"][m.index]["primitives"]:
                ix = accessor(g, bytes(blob), p["indices"]).astype(np.int64).reshape(-1, 3)[:, [0, 2, 1]]
                p["indices"] = _add_accessor(g, blob, ix.ravel(), g["accessors"][p["indices"]]["componentType"],
                                             "SCALAR")
    elif kind == "negated_scale":
        vals = [list(W.anim[(top.index, "scale")][i]) for i in range(nkeys)]
        dense(top.index, "scale", [[-v[0], v[1], v[2]] for v in vals], "VEC3")
    elif kind == "position_shifted":
        m = pw.meshes[top.mesh]
        acc = _add_accessor(g, blob, m.base + np.array([5 * F.SCALE, 0.0, 0.0]), 5126, "VEC3")
        for p in g["meshes"][m.index]["primitives"]:
            p["attributes"]["POSITION"] = acc
    elif kind == "sibling_mesh":
        other = next((n.mesh for n in pw.nodes if n.geom != top.geom and n.mesh != top.mesh), None)
        if other is None:
            return None
        g["nodes"][top.index]["mesh"] = other
    elif kind == "triangles_dropped":
        for m in pw.meshes.values():
            for p in g["meshes"][m.index]["primitives"]:
                ix = accessor(g, bytes(blob), p["indices"]).astype(np.int64).reshape(-1, 3)
                keep = ix[np.arange(len(ix)) % 10 >= 3]
                p["indices"] = _add_accessor(g, blob, keep.ravel(), g["accessors"][p["indices"]]["componentType"],
                                             "SCALAR")
    elif kind == "keys_late":
        done = {}
        for c in an["channels"]:
            if c["target"].get("node") not in prop_nodes:
                continue
            s = an["samplers"][c["sampler"]]
            if s["input"] not in done:
                t = accessor(g, bytes(blob), s["input"])[:, 0] + 1.0 / F.FPS
                done[s["input"]] = _add_accessor(g, blob, t, 5126, "SCALAR")
            s["input"] = done[s["input"]]
    elif kind == "forced_hidden":
        i0 = shown[top.index][len(shown[top.index]) // 2]
        vals = [list(W.anim[(top.index, "scale")][i]) for i in range(nkeys)]
        vals[i0] = [0.0, 0.0, 0.0]
        dense(top.index, "scale", vals, "VEC3")
    elif kind == "weights_late":
        hit = False
        for n in pw.nodes:
            if (n.index, "weights") not in W.anim or fold_mesh(pw.meshes[n.mesh]):
                continue                                # a FOLD's weights are G5h's (its own weights-late control)
            vals = [list(W.anim[(n.index, "weights")][i]) for i in range(nkeys)]
            dense(n.index, "weights", [vals[max(i - 1, 0)] for i in range(nkeys)], "SCALAR")
            hit = True
        if not hit:
            return None
    elif kind == "duplicated_node":
        keys = shown[top.index]
        pick = {keys[int(k * (len(keys) - 1) / 9)] for k in range(10)} if len(keys) >= 10 else set(keys)
        src = g["nodes"][top.index]
        dup = copy.deepcopy(src)
        dup["name"] = top.name + "_dup" + _G.VIEW_NAME_MARK
        dup.setdefault("extras", {})["ff9_draws"] = len(pick)
        g["nodes"].append(dup)
        di = len(g["nodes"]) - 1
        g["nodes"][pw.root]["children"].append(di)
        for path, typ in (("translation", "VEC3"), ("rotation", "VEC4"), ("scale", "VEC3")):
            vals = [list(W.anim[(top.index, path)][i]) for i in range(nkeys)]
            if path == "scale":
                vals = [v if i in pick else [0.0, 0.0, 0.0] for i, v in enumerate(vals)]
            dense(di, path, vals, typ)
        if (top.index, "weights") in W.anim:
            dense(di, "weights", [list(W.anim[(top.index, "weights")][i]) for i in range(nkeys)], "SCALAR")
    elif kind == "mirror_unwound":
        mir = {n.mesh for n in pw.nodes
               if any(pw.shown(n, i) and (np.linalg.det(pw.mats(n, i)[:, :3, :3]) < 0).any() for i in range(nkeys))}
        if not mir:
            return None
        for mi in sorted(mir):
            for p in g["meshes"][mi]["primitives"]:
                ix = accessor(g, bytes(blob), p["indices"]).astype(np.int64).reshape(-1, 3)[:, [0, 2, 1]]
                p["indices"] = _add_accessor(g, blob, ix.ravel(), g["accessors"][p["indices"]]["componentType"],
                                             "SCALAR")
    elif kind == "second_reversed":
        if cap is None:
            raise ValueError("second_reversed reads the container: pass cap")
        done = set()
        for (mi, _named), mm in map_meshes(pw, read_geoms(cap.container), cap).items():
            second = (mm.tri_face >= 0) & (mm.tri_part == 1) & ~mm.geom.nc[np.maximum(mm.tri_face, 0)] \
                if mm.geom is not None else None
            if mi in done or second is None or not second.any():
                continue
            done.add(mi)
            at = 0                                      # PropMesh's triangles: its mode-4 primitives', in order
            for p in g["meshes"][mi]["primitives"]:
                if p.get("mode", 4) != 4:
                    continue
                ix = accessor(g, bytes(blob), p["indices"]).astype(np.int64).reshape(-1, 3)
                flip = second[at:at + len(ix)]
                ix[flip] = ix[flip][:, [0, 2, 1]]
                at += len(ix)
                p["indices"] = _add_accessor(g, blob, ix.ravel(), g["accessors"][p["indices"]]["componentType"],
                                             "SCALAR")
        if not done:
            return None
    else:
        raise ValueError(f"no mutation {kind!r}")
    g["buffers"] = [{"byteLength": len(blob)}]
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    _gltf_io.write_glb(g, bytes(blob), out_path)
    return out_path


# ================================================================ S7: BLENDER-P -- what Blender must make of the props
#: per node, the keys THE WORLD samples: shown keys spread over its run, its distinct morph targets (exploded), and
#: the hidden keys around and inside its run (``blender_props``)
BLENDER_SHOWN, BLENDER_MORPHS = 3, 4


def importer_order(g: dict, blob: bytes, mesh_index: int) -> tuple:
    """THE IMPORTER'S ORDER -- Blender 5.1's glTF importer (``io_scene_gltf2/blender/imp/mesh.py``, ``merge_vertices``
    off: its default, and Import Cast passes nothing) builds a mesh primitive by primitive, appending the vertices its
    indices USE, ascending (``np.unique``): a vertex two primitives share becomes two Blender vertices, one no index uses
    none. -> (the written vertex of each Blender vertex, the triangles in Blender's vertex indices, in primitive
    order). Only triangle lists: a prop mesh is nothing else."""
    order, tris, base = [], [], 0
    for p in g["meshes"][mesh_index]["primitives"]:
        if "POSITION" not in p["attributes"]:
            continue
        if p.get("mode", 4) != 4:
            raise ValueError(f"mesh {mesh_index}: a primitive of mode {p.get('mode')} (props are triangle lists)")
        n = g["accessors"][p["attributes"]["POSITION"]]["count"]
        ix = accessor(g, blob, p["indices"]).astype(np.int64).ravel() if "indices" in p else np.arange(n)
        used, inv = np.unique(ix, return_inverse=True)
        order.append(used)
        tris.append(inv.reshape(-1, 3) + base)
        base += len(used)
    return (np.concatenate(order) if order else np.zeros(0, np.int64),
            np.concatenate(tris) if tris else np.zeros((0, 3), np.int64))


def _state(pw: PropsWritten, n: PropNode, i: int) -> int:
    """A node-key's state as written (``blender_props``): HIDDEN, FLAT (an axis at scale 0), MIRROR or FRONT by the
    sign of its world determinant."""
    s = pw._value(n.index, "scale", i, [1.0, 1.0, 1.0])
    if not any(v != 0.0 for v in s):
        return BP.HIDDEN
    if any(v == 0.0 for v in s):
        return BP.FLAT
    return BP.MIRROR if np.linalg.det(pw.mats(n, i)[0][:3, :3]) < 0 else BP.FRONT


def _target(w: tuple) -> int:
    """A key's written morph weights -> the target drawn (one-hot), -1 the base (all 0), -2 neither (never written)."""
    ones = [j for j, x in enumerate(w) if x == 1.0]
    if all(x in (0.0, 1.0) for x in w) and len(ones) <= 1:
        return ones[0] if ones else -1
    return -2


def _kind(code: int, target: int | None) -> str:
    return ("hidden" if code == BP.HIDDEN else "flattened" if code == BP.FLAT else "mirrored" if code == BP.MIRROR
            else "morph" if target is not None and target >= 0 else "plain")


def _spread(xs: list, k: int) -> list:
    return sorted({xs[round(j * (len(xs) - 1) / max(k - 1, 1))] for j in range(k)}) if xs else []


def blender_samples(codes: list, targets: list | None) -> list:
    """THE WORLD's keys of one node -> [(key, kind)]: ``BLENDER_SHOWN`` shown keys spread over its run, the first key
    of each of up to ``BLENDER_MORPHS`` distinct morph targets (spread), its first FLATTENED key, and the HIDDEN keys
    around its run (before its first shown key, after its last) and the first inside it."""
    shown = [i for i, c in enumerate(codes) if c != BP.HIDDEN]
    pick = set(_spread(shown, BLENDER_SHOWN))
    if targets is not None:
        first = {}
        for i in shown:
            first.setdefault(targets[i], i)
        pick |= set(_spread(sorted(first.values()), BLENDER_MORPHS))
    flat = next((i for i in shown if codes[i] == BP.FLAT), None)
    if flat is not None:
        pick.add(flat)
    if shown:
        lo, hi = shown[0], shown[-1]
        pick |= {i for i in (lo - 1, hi + 1) if 0 <= i < len(codes)}
        gap = next((i for i in range(lo, hi + 1) if codes[i] == BP.HIDDEN), None)
        if gap is not None:
            pick.add(gap)
    return [(i, _kind(codes[i], None if targets is None else targets[i])) for i in sorted(pick)]


def blender_payload(pw: PropsWritten, digits: int = 7) -> dict:
    """S7's payload for ``blender_cast_check.py`` (``blender_props``): what the WRITTEN props are, read as a viewer
    reads them (:class:`PropsWritten`), in Blender's coordinates and vertex order.

    ``meshes``: per written prop mesh, its rest positions and triangles in THE IMPORTER'S ORDER (:func:`importer_order`)
    and its rest span. ``nodes``: per prop node (its view-only stamped name: what Blender names the object), its mesh,
    its STATE on every key (``blender_props`` HIDDEN / FRONT / MIRROR / FLAT), its morph TARGET on every key (exploded:
    -1 the base), each channel's own key count (Blender's data paths), and its SAMPLES (:func:`blender_samples`) --
    the written world vertices (morph weights applied) at those keys, with the node's posed span (a hidden key: the
    node's largest shown one). ``expect``: the counts Blender's report must reach. A MULTI-bone node (a skin: none on
    the nine) is listed and counted, not sampled."""
    g, blob, W = pw.g, pw.blob, pw.W
    K = len(pw.frames)
    meshes, orders = {}, {}
    expect = Counter()
    for mi, m in pw.meshes.items():
        order, tris = importer_order(g, blob, mi)
        rest = m.base[order] @ BP.TO_BLENDER.T
        span = float(np.linalg.norm(rest.max(0) - rest.min(0))) if len(rest) else 0.0
        orders[mi] = order
        meshes[str(mi)] = {"name": g["meshes"][mi].get("name"), "written": m.n_vert, "importer": len(order),
                           "rest": np.round(rest, digits).tolist(), "tris": tris.tolist(),
                           "span": max(span, BP.SPAN_MIN),
                           "targets": list((g["meshes"][mi].get("extras") or {}).get("targetNames") or [])}
    nodes = {}
    for n in pw.nodes:
        nd = g["nodes"][n.index]
        name = str(nd.get("name"))
        m = pw.meshes[n.mesh]
        expect["nodes"] += 1
        expect["importer_vertices"] += len(orders[n.mesh])
        expect["written_vertices"] += m.n_vert
        expect["triangles"] += len(meshes[str(n.mesh)]["tris"])
        if n.joints is not None:
            expect["multi_bone"] += 1
            nodes[name] = {"mesh": str(n.mesh), "multi_bone": True}
            continue
        codes = [_state(pw, n, i) for i in range(K)]
        fold = bool(m.targets) and fold_mesh(m)
        # a snapshot mesh's weights are one-hot (its target per key); a FOLD mesh's (R5c S9) a vector per key, sent as
        # change-only runs [[key, weights]]
        targets = [_target(pw.weights(n, i)) for i in range(K)] if m.targets and not fold else None
        fold_runs = None
        if fold:
            fold_runs = []
            for i in range(K):
                w = [float(x) for x in pw.weights(n, i)]
                if not fold_runs or fold_runs[-1][1] != w:
                    fold_runs.append([i, w])
        keys = {BP.CURVES[path][0]: len(W.tracks[(n.index, path)][0])
                for path in ("translation", "rotation", "scale") if (n.index, path) in W.tracks}
        samples, spans = [], []
        for i, kind in blender_samples(codes, targets):
            world = pw.pose(pw.mats(n, i), pw.bone_of(n, m), pw.local(n, i)) @ BP.TO_BLENDER.T
            world = world[orders[n.mesh]]
            span = float(np.linalg.norm(world.max(0) - world.min(0))) if len(world) else 0.0
            samples.append({"key": i, "frame": pw.frames[i], "kind": kind, "span": span,
                            "world": np.round(world, digits).tolist()})
            if kind != "hidden":
                spans.append(span)
        for s in samples:
            s["span"] = max(max(spans, default=0.0) if s["kind"] == "hidden" else s["span"], BP.SPAN_MIN)
        nodes[name] = {"mesh": str(n.mesh), "multi_bone": False, "state": codes, "target": targets, "keys": keys,
                       "weight_keys": len(W.tracks[(n.index, "weights")][0]) if (n.index, "weights") in W.tracks else 0,
                       "n_targets": len(m.targets), "mirrored": bool((nd.get("extras") or {}).get("ff9_mirrored")),
                       "samples": samples, "fold_runs": fold_runs}
        expect["samples"] += len(samples)
        expect["hidden"] += sum(c == BP.HIDDEN for c in codes)
        expect["shown"] += sum(c != BP.HIDDEN for c in codes)
        expect["mirrored"] += sum(c == BP.MIRROR for c in codes)
        expect["flattened"] += sum(c == BP.FLAT for c in codes)
        if targets is not None:
            expect["morph_nodes"] += 1
            expect["weight_keys"] += K
            expect["one_hot_keys"] += K
            expect["not_one_hot"] += sum(t == -2 for t in targets)
        elif fold_runs is not None:                    # R5c S9: a fold node's weights, every key, never one-hot
            expect["morph_nodes"] += 1
            expect["weight_keys"] += K
            expect["fold_nodes"] += 1
        for s in samples:
            expect["samples_" + s["kind"]] += 1
    return {"version": 1, "tol": BP.TOL, "frames": list(pw.frames), "meshes": meshes, "nodes": nodes,
            "expect": {k: expect.get(k, 0) for k in ("nodes", "importer_vertices", "written_vertices", "triangles",
                                                     "multi_bone", "samples", "hidden", "shown", "mirrored",
                                                     "flattened", "morph_nodes", "weight_keys", "one_hot_keys",
                                                     "fold_nodes", "not_one_hot")}
            | {"samples_" + k: expect.get("samples_" + k, 0) for k in BP.KINDS}}


def verdicts(r: dict, ef: int) -> dict:
    """Each G5c/G5e part's pass on one gate result (``PropGates.run`` + ``g5c_map`` + ``g5e_c``). Where a written mesh
    was REFUSED (:func:`mesh_reading`), a part left with NOTHING to score -- every node refused, say -- is that refusal's
    own consequence, not a failure: it passes VACUOUSLY, and ``view_gates`` calls the effect n/a (exit 2). A part that
    scored anything is judged as ever, so a failure beside a refused mesh still fails the run (exit 1)."""
    pin = G5C_P_PINS.get(ef)
    empty = bool(r["map"].get("refused"))                 # nothing to score is the refusal's, never a failure
    return {
        "map": r["map"]["failures"] == 0 and r["map"]["nodes"] > 0,
        "v": (r["v_n"] > 0 or empty) and r["v_found"] == r["v_n"],
        "p": (empty and r["stat"].get("cand1", 0) == 0) or (
            r["p1"] >= max(G5C_P_MIN_1PX, pin or 0) and r["p2"] >= G5C_P_MIN_2PX
            and r["div1"] <= G5C_DIVERGENT_MAX and r["div2"] <= G5C_DIVERGENT_MAX
            and not r["fold"] > G5C_FOLD_MAX),
        "k": not (r["k_min"] < G5C_K_MIN),
        "o": (empty and r["o_n"] == 0) or (r["o_n"] > 0 and r["o"] >= G5C_O_MIN),
        # THE MIRROR LAW's own bar: G5c-o on the mirrored node-keys alone (vacuous where none is scored)
        "o_m": r["o_mirrored"][1] == 0 or r["o_mir"] >= G5C_O_MIN,
        "e_p": r["e_deficit"] <= G5E_P_SHARE * max(r["e_matched"], 1) and r["e_key_max"] <= G5E_P_KEY,
        "e_c": ((empty and r["e_c"]["claims"] == 0) or (r["e_c"]["claims"] > 0 and r["e_c"]["rate"] >= G5E_C_MIN))
               and r["e_c"]["unsupported"] == 0,
    }


def gate_cast(cap, glb_path, pl, *, controls: bool = True) -> dict:
    """G5c + G5e-p/c on one written cast -> the numbers and the verdicts."""
    gates = PropGates(cap, glb_path, controls=controls, pl=pl)
    r = gates.run()
    r["map"] = gates.g5c_map()
    r["verdict"] = verdicts(r, cap.effect)
    return r


@contextlib.contextmanager
def _recording_place():
    """The placement ``cast.export_cast`` makes, kept for G5e-x and G5e-c (the very object the export wrote)."""
    got = []
    place = P.place

    def rec(*a, **k):
        pl = place(*a, **k)
        got.append(pl)
        return pl
    P.place = rec
    try:
        yield got
    finally:
        P.place = place


def props_one(ef: int, path: Path, cap, *, mutations=False, out: Path | None = None) -> dict:
    """R5b's gates on one effect: export the cast WITH props (the kit's own ``export_cast``, the CLI's path) to
    ``out``, then G5e-x (and its tick-wide control), G5c, G5e-p/c with their controls, the retired-link control
    and -- ``mutations`` -- the mutations of the written file: True every one, or the kinds named (``view_gates``'
    MUTATION FILL)."""
    t0 = time.time()
    out = G5_OUT if out is None else out                         # read at call time: ``view_gates g5 --out`` moves it
    why = baseline_guard(out)
    if why is not None:
        raise ValueError(why)
    with _recording_place() as got:
        res = cast.export_cast(path, out=out / f"ef{ef:03d}")
    t_export = time.time() - t0
    if not got:
        return {"ef": ef, "missing": "the export placed no props ({})".format("; ".join(res["notes"][-2:]))}
    pl = got[-1]
    glb = res["glb"]
    r = {"ef": ef, "glb": str(glb), "view": str(res["view"]), "export_s": round(t_export, 1)}
    r["e_x"] = P.claim_audit(pl)
    t1 = time.time()
    r["e_x_ctl"] = P.claim_audit(P.place(cap, tick_wide=True))
    r["e_x_ctl_s"] = round(time.time() - t1, 1)
    r.update(gate_cast(cap, glb, pl))
    if mutations:
        r["mutations"] = {}
        for kind in (MUTATIONS if mutations is True else tuple(mutations)):
            mp = mutate(glb, kind, out / f"ef{ef:03d}" / "mutations" / f"{kind}.glb", cap=cap)
            if mp is None:
                r["mutations"][kind] = None
                continue
            mr = gate_cast(cap, mp, pl, controls=False)
            r["mutations"][kind] = {"failed": sorted(k for k, ok in mr["verdict"].items() if not ok),
                                    "o": mr["o"], "e_deficit": mr["e_deficit"], "e_key_max": mr["e_key_max"],
                                    "p1": mr["p1"], "v": (mr["v_found"], mr["v_n"]), "map": mr["map"]["failures"],
                                    "e_c": (mr["e_c"]["rate"], mr["e_c"]["unsupported"]),
                                    "o_mirrored": mr["o_mirrored"], "k_min": mr["k_min"], "k_min_at": mr["k_min_at"],
                                    "wound_off": mr["wound_off"], "flip": mr["flip"], "fold": mr["fold"],
                                    "p2": mr["p2"]}
    r["seconds"] = round(time.time() - t0, 1)
    return r


__all__ = ["G5A_CTL_MAX", "MUTATIONS", "OUT", "Geom", "Index", "MeshMap", "NoCapture", "Packets", "PropGates",
           "PropsWritten", "Windows", "blender_payload", "blender_samples", "candidacy", "deficit", "flip_split",
           "baseline_guard", "fold_pins_ok", "fold_split", "g5a", "g5b", "gate_cast", "geom_join", "importer_order", "measure", "mesh_reading", "mutate",
           "nearest_owned", "one", "packet_nearest", "props_one", "retired_faces", "retired_instances", "verdicts",
           "wrong_class"]
