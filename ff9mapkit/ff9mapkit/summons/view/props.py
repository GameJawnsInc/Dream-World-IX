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
   647 such polygons on ef227, 2 of 144 on ef186) -- they split nothing. Several slots on one offset are ONE
   head: at most one of them is real (a second-GEOM pass over the others found 0 extra draws in 365 tries). A
   link overlapping a block already taken is no head -- OPEN: Madeen's slots 8-10 point exactly at the
   creature's bone 20 and bone 0 matrices on 54 rows each, so whatever they draw lies in the creature's
   window.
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
   junk-scaled bone is still a bone). Every scan head on its bytes is swallowed -- inside it, or straddling its
   first matrix (after a non-strict bone the backward scan can fall 4 bytes out of step) -- a block lies in
   one gap, so their windows are empty. A linked multi-bone draw tries both anchorings: the slot's offset may
   name the block's first matrix or its last. ``bc`` comes from the joined records (a link: its slots'
   records; a scan head: every joined record of more than one bone). None on the nine: this rule is CI-proven
   only.

A head's WINDOW is the returned packets from its block's end to the next head, crossing every gap between:
a window cut at the next GAP shatters a draw whose semi-transparent faces each follow an unreturned 8-byte
``E1`` packet (identification-first: 0x3370c claimed 2 of its 1,591 faces that way). Packets before the
first head are ``pre`` (matrix-free runs, left to R7: 40,846 polygons on ef211, 71,353 on ef251, 71,715 on
Ark). The windows and ``pre`` partition each row's returned packets. Measured on the nine against
identification-first's split, every difference is a rule above: the 51 stale links, Ark's one creature
row, and one ef251 scan head a stale link had covered. Each of its 19,672 identified draws is a head here,
with the same window but for 13 that grew past a stale link that no longer splits them. On Ark (1,747 rows)
the :class:`Arena` index takes 0.9 s and every row's heads 0.7 s.

THE IDENTIFICATION LAW (:func:`identify`, per non-creature head; :func:`place` runs every row)
------------------------------------------------------------------------------------------
A head's window is matched against CANDIDATE records, tier by tier (``TIERS``); the FIRST tier holding an
accepted candidate decides, its best by rank winning:

T1  the records of the slots linked at the head;
T2  those of the nearest linked head after it, then before it -- a GEOM drawn several times in a tick is
    linked at its LAST copy, its earlier copies before it (identification-first: 875 of ef227's 878
    unlinked draws, 169 of 169 on ef211);
T3  every active slot's record this row;
T4  each active slot's records one and two rows back (the draw's ``lag``; no draw on the nine: CI-pinned);
T5  every joined record, through THE PREFILTER.

THE EXPLODED LAW's lag: a slot naming an EXPLODED record offers first the record of that family it named a
row before (lag 1), then its own (T1-T3) -- an exploded record is drawn one tick late. Measured: Shiva's 214
exploded draws all place through T1; the 207 after a slot's first exploded tick place the record it named a
row before, the 7 first ticks the record they name (each the container's corner expansion). T2 and T3 offer
the late record too, though no draw on the nine needs it there (CI-pinned).

SCORE (:func:`score`): the record's pool through the kit's integer GTE (:func:`project`, bit for bit
:mod:`gte`: ``compose(view, block[bone])`` then ``rtps``, each vertex on its own bone's matrix; every block
the head offers for the candidate's bone count -- a linked multi-bone draw at both anchorings), its faces
matched (:func:`_match`) CORNER-ORDERED within ``TOL`` against the window's packets of their corner count
(``PACKET_XY``), each packet once (a doubled face takes a doubled packet). EVIDENCE: the INFORMATIVE faces
matched -- no corner on the +-1024 clamp, ``|cross| >= INFORMATIVE_CROSS`` (clamped and collapsed faces match
anything). FRONT share: matched / in-view informative faces of the front class (y-down cross > 0, or
flagged no-cull). ACCEPTED: evidence >= ``E_MIN`` AND front share >= ``FRONT_MIN`` -- both floors, met at
equality (on the nine, 325 placed draws sit at evidence 3 and 73 at front share 0.5). RANK within a tier:
claims (every face matched), then evidence -- a sibling GEOM out-ranks the truth on evidence alone
(identification-first: 613 of 1,876 verified draws' alternatives, 192 on claims first); measured here,
evidence first would change the record of 9 draws on ef251 and 33 on Ark, none elsewhere -- then the FRONT
share: a GEOM whose faces include a sibling's ties it on claims and evidence wherever the window holds only the
sibling's faces, and its own front faces the window lacks say it was not the one drawn (S6: the record of 4
ef251 draws changes, T3 ties, none elsewhere). A lone slot's T1
record accepted at front share ``EARLY_FRONT`` or more is taken outright, before the slot's other record
(result-neutral on the nine).

THE PARTIAL LAW (``PARTIAL_LAW``, S6): the first tier with an accepted candidate decides -- unless its winner
is PARTIAL (front share under 1: an in-view front face of it has no packet) and UNLINKED (past T1: a link
names its draw). Then the later tiers challenge it, and a candidate claiming and evidencing at least as much
with a higher front share takes the draw. Found by S6's G5e-p: Shiva draws GEOM 0x79af8 before the linked
copies of 0x79178 and of itself, so that head's T2 (the nearest linked head after it) offered 0x79178 alone,
which claimed 0x79af8's 13-14 packets at front share 0.50-0.57 -- 62 draws (S5's 'stacked' 63 but one), each
written as a whole 0x79178 over another node's packets (G5e-p: 402 written faces doubled, 36 on one key).
Measured: ef038 62 draws change (T2 0x79178 -> T3 0x79af8, front 1.0; 'stacked' 63 -> 1), ef251 4 and Ark 7
(T2/T3 -> T3/T5, each claiming as much or more at a higher front share), the six others none; identified holds
on all nine, and G5e-x stays clean. Challenging LINKED partial winners the same way would move 77 ef251 and 5
ef179 draws off their own slot's GEOM (Madeen's linked draws are the design's unexplained 0.5-0.9 front
shares): a link yields only to THE WHOLE CHALLENGE.

THE WHOLE CHALLENGE (``WHOLE_CHALLENGE``, the S6 review): ANY winner -- linked or not, partial or whole -- that
leaves a packet of its window unclaimed yields to a later tier's candidate that explains its own in-view faces
WHOLE (front share 1.0) and claims AND evidences strictly more (a lone slot's record taken outright at
``EARLY_FRONT`` excepted: no challenge, result-neutral on the nine). A winner claiming every packet of its window
is never challenged -- each packet is claimed once, so none can claim more: the exact prune that keeps the cost
in the noise (place() back to back on a shared machine: Ark 59-88 s off, 64-78 s on; ef251 13-15 s off, 15-17 s
on). Found by S6's wrong-GEOM control, whose survivors were the export's: a SUBSET sibling
written where its superset was drawn -- Ark's 0x132d50 (whole, T2) on a window of 105 packets of which it
claimed 9, where 0x119b4c (T3) claims 45 at 1.0; Ark's links 0x85e78 and 0x870c0 (front 0.50-0.65) where
0x8679c and 0x879e4 claim 21-30 at 1.0. Measured: Ark 43 draws change (0x132d50 -> 0x119b4c 31 at f1158-1188,
the 11 links, 0x132000 -> 0x1319e4 1), 'stacked' 78 -> 47, claims +1,329 packets; the eight others none;
identified and G5e-x hold. Madeen's 748 partial links are untouched: none has a whole rival claiming more.

THE TIE ORDER (:func:`_match`): of the packets within ``TOL`` of every corner, a face takes one no earlier
face claimed -- a claimed packet is never taken, however near (a packet tied twice fails G5e-x; windows
partition each row, so the only claims a window holds are the match's own) -- then the NEAREST, |dx| + |dy|
summed over its corners (at TOL 1 the summed squared distance), then the lowest arena offset. The ties are
R5c's binding truth, so a face takes the packet its corners name best -- S4 took the first key of a -1..+1
iteration: a packet 1 px left or up before an exact one. Measured against that order on the nine: the ties of
1,818 draws change (ef211 1, ef227 7, ef186 34, ef179 28, ef038 52, ef251 783, Ark 913) and the props claim
2,327 packets more; the record of 17 ef251 and 15 Ark draws changes; identified holds on seven, ef251 gains
1 and Ark 2 -- 6 gained and 4 lost, every one marginal (evidence 3-8 where placed, 7 of the 10 at evidence 3
or front share 0.5 exactly), the 4 lost the prototype's (its matcher read the S4 order). Read ACROSS draws
instead -- a packet another draw claimed taken last -- the rule changes nothing split (draws and ties
identical on ef038, ef186, ef211, ef227) and un-does the control below: ef038's tick-wide double claims fall
from 6,795 to 1,801 (measured at S4b, before THE PARTIAL LAW and THE WHOLE CHALLENGE; the control reads 9,128 now).

The winner CLAIMS its matched packets, uninformative ones too: its ``ties`` (face -> packet) are R5c's
binding truth. Windows partition a row's packets, so no packet is claimed twice -- G5e-x
(:func:`claim_audit`), on the nine: 0 double claims, 0 ties outside their own window, 0 in a creature window
or ``pre``. Its control, ``tick_wide`` -- claims WITHOUT THE SPLIT: every window the whole row, the creature's
window and ``pre`` included -- double-claims: ef038 9,128, ef186 150, Ark 29,139 packets (after THE WHOLE
CHALLENGE; S6's first cut read 6,795 and 27,686). A STALE link -- a slot pointer that never moved, on another
draw's block -- is overruled by content: its record is refused there and a later tier's accepted (Ark 107: 96,
and the 11 links THE WHOLE CHALLENGE moved; ef251 42, ef227 2, ef211 1, ef179 1).

A MISS is an unidentified head, classed (``MISS_CLASSES``): ``no_packets`` -- no polygon in its window (no
coverage lost); ``clamp_only`` -- none of its polygon packets informative (the window is still scored: a
face's own corners decide, and 57 draws are identified in such windows, Ark 55); ``stale_link_only`` -- a link
head, nothing accepted; ``unmatched`` -- a scan head, nothing accepted. Each carries its best candidate that
matched anything, by evidence, then front share, then claims (GEOM, tier, evidence, front share, claims).

THE PREFILTER (``PREFILTER_TIERS``: T5 only): the window's first polygon code is one of the candidate's face
codes, and at least ``PREFILTER_SHARE`` of ``PREFILTER_SAMPLES`` evenly spaced vertices (a floor, met at
equality) land within ``TOL`` of a window corner (so the bounding boxes meet). Run in T2-T5 too, as the design
wrote it, the samples refuse 74 draws identification-first's prototype identified (Ark 64 through T2 and 9
through T3, ef227 1: copies mostly past the screen, few of their faces drawn); in T5 they refuse 9 Ark draws,
7 of them the prototype's -- evidence 3-13 at front 0.50-0.75, every one in a window without an informative
packet, 8 at link heads -- and save about a third of Ark's time (60 s against 39 in one run).

Measured on the nine minor-2 captures (identified / non-creature heads with a polygon packet): ef211 514/518,
ef227 1638/1672, ef429 58/58, ef186 344/385, ef179 501/628, ef038 787/823, ef251 5639/5736, ef261 151/203,
Ark 10155/11120 -- each within 1 point of the prototype's rate on its own head count (Ark +0.9). Every draw
the prototype identified is identified here, at its head, but 11 on Ark (the 7 above, and the 4 THE TIE ORDER
re-tied below the bar); the kit adds 126, 116 of them at heads its forward scan misread (THE SPLIT LAW 3:
ef227 5, ef179 1, ef251 4, Ark 106). Ark places in 34-39 s (stdlib; 3-7% over the S4 order in the same
runs, more under load), the eight others in at most 11 s.

THE CONTINUITY LAW (:func:`tracks`: which NODE shows each draw)
--------------------------------------------------------------
The cast keys on its camera's key frames (``camera.camera_track``: strictly increasing, the plugin's repeated
last row dropped); a key's row is the FIRST row of its frame (:func:`key_rows`), so a draw on a repeated row --
or on a row the camera skipped -- is on no key and is not written. A node is a TRACK of one family (a glTF mesh
each; tracks are keyed by FAMILY, not by slot: STEP keys make a swap between copies invisible, and fewer nodes
are written). Per family, per key, in arena order:

1. a LINKED draw (T1: its slot's matrix pointer names it) continues the track its slot's linked draw held on
   the previous key -- the slot names one copy across ticks however far it moves;
2. the rest go to the previous key's other tracks by NEAREST translation, greedy on the sorted distances
   (ties: arena order, then the lower track);
3. the leftovers take the lowest free track, or a new one -- so STACKED draws (one tick, GEOM and matrix: the
   game draws each, and the binding will sum them) get a node each, and a flipbook (Leviathan's six GEOMs) is
   a family per GEOM, each node shown only on its own ticks.

Not by arena order: one GEOM's copies change places in the arena from tick to tick. Measured on the kit's
draws, the pairing differs from arena order's on 56 of ef227's 179 transitions (both keys with two or more
draws), 102 of 309 on ef251, 124 of 791 on Ark, 30 of 34 on Shiva; the p95 jump between a node's keys is 963
against 1,119 units on ef227, 511 against 1,408 on ef251, 239 against 412 on Ark. Tracks written (S6, after
THE MIRROR LAW, THE PARTIAL LAW and THE WHOLE CHALLENGE): ef211 13, ef227 37, ef429 1, ef186 9, ef179 19, ef038 45,
ef251 103, ef261 7, Ark 167 -- at most 20 per family (Ark 0xdba00; ef251 19) -- shown on 3.6-12% of their keys (ef429 41%). Rule 3 opens a track only when every track
is busy on that key, so a family writes exactly its FLOOR (its most draws on any one key) BY CONSTRUCTION: the
count measures the draw set, never the pairing -- which only the pairing figures above (and CI 8) speak to.

THE PROP NODES (:func:`attach`, :func:`manifest_block`)
-----------------------------------------------------
* ONE MESH per family: POSITION ``view_point(base) * 0.01`` (the kit's frame and scale), the base being the
  container's -- a plain GEOM's pool (every plain record placed on the nine IS it: 0 exceptions), an exploded
  one's corner expansion (the first record of every exploded address); indices by THE WINDING RULE
  (:func:`winding`), UNSIGNED_SHORT; no NORMAL; one primitive per material key (THE LOOK SEAM, :class:`Look`:
  culled faces on ``ff9_prop_cull``, single-sided; no-cull faces on ``ff9_prop_nocull``, double-sided; both a
  grey placeholder, ``extras.ff9_placeholder`` -- R5c's ``look.PropLook`` keys materials, vertex attributes and
  page images through the same seam). THE FIRST-KEY LAW (R5c): a family vertex takes the attribute key of the
  FIRST corner that uses it, in place; a corner of another key goes on a copy at its rest position that moves
  with it in every target (unused vertices keyed None) -- with the default :class:`Look` every key is ``()``, so
  the bytes are R5b's. Without it the pool would be orphaned and an exploded mesh doubled, which the gate's
  reading would then misread. One MORPH TARGET per distinct snapshot the family's draws place
  that is not the base (Shiva: 200 -- 86 on 0x29dcc, 19 on each of six more -- of its 214 exploded draws, 14
  drawing the base), the node's weights one-hot on the snapshot drawn (all 0: the base). Blender's importer
  copies a mesh per node with animated weights, keys STEP weights CONSTANT, and welds no vertex (``merge_vertices``
  is off by default; on, it would weld only where the shape-key positions agree too), so exploded corners stay
  apart -- confirmed in Blender 5.1 by S7's BLENDER-P (``view_gates g5``): each node's vertex count is the
  importer's, its keys its own, its shape keys one-hot at every key frame.
* ONE NODE per track, ``ff9_prop_<GEOM:05x>_<k:02d>`` under the root ``ff9_cast_props`` (identity), appended to
  scene 0 AFTER every node already there: the creature's node, mesh and skin indices hold. Its TRS is the
  draw's matrix (:func:`pose`): ``T = view_point(t)``, ``(Q, S) = polar_decompose(M)``, ``R = view_quat(Q)`` -- a
  MIRROR one negative scale (ef186 2 draws, Ark 13), a FLATTENED axis a zero scale (ef227 93, Ark 1).
* THE DECOMPOSITION LAW (:func:`polar_decompose`, S6): an integer matrix's columns are never quite orthogonal,
  and no TRS holds a shear. Gram-Schmidt (``creature.axis_decompose``, largest column first) leaves the whole of
  it on the smaller columns; the POLAR rotation (``U V^T``, each column weighted by its size) spreads it, and
  halves the worst ``|Q diag(S) - M|`` on every effect (ef251 0.0108 -> 0.0054 of the matrix's scale, Ark 0.0088
  -> 0.0044, ef038 0.0013 -> 0.0007). S6's gates found the difference: G5c-v's worst written vertex off its raw
  window went 0.48% -> 0.24% of the posed span on ef251 (25 of 5,639 node-keys past the 0.3% bar under
  Gram-Schmidt, Ark 1 of 10,155), and G5e-c -- the claims re-found through the gate's integer GTE of the
  re-quantised written pose -- 0.9806 -> 0.9996 on ef211, 0.9924 -> 0.9957 on ef251 (ef227 0.9979 -> 0.9965,
  the one effect it lowers). Pure Python: Jacobi on ``M^T M`` (equal to numpy's SVD polar within 1.4e-14 on
  every distinct matrix of the nine; 0.25-0.47 ms each).
* THE MIRROR LAW (:func:`mirrored`, :func:`tracks`, :func:`attach`, S6): glTF winds a node's front faces
  CLOCKWISE where its world determinant is negative (Blender honours it), while the plugin culls on the screen
  winding alone -- written plain, a mirrored draw shows the culled-class faces the game culls and hides the ones
  it draws (ef186: 115 of the 119 its 2 mirrored draws tie; Ark 289 of 289). A MIRRORED draw (its first
  matrix's determinant negative) therefore goes on a track of its own, family by family, whose mesh is the
  family's WOUND THE OTHER WAY (``_mirrored``; node extras ``ff9_mirrored``): under the determinant rule its
  front faces are the ones the game draws. Every track that held a mirrored draw held plain ones too (ef186 1
  of 1, Ark 3 of 3), so one flipped mesh per track could not. Measured after: G5c-o on mirrored node-keys 74 of
  75 triangles (ef186) and 226 of 226 (Ark) agree, against 1 of 75 before; ef186 writes 9 nodes (+1), Ark 167
  (+3). ONE-bone draws only: a MULTI-bone draw's mirror is in its joints, while the skinned mesh's own node keeps
  a positive determinant (Blender 5.1: the mesh object's det +1.0), so nothing turns its faces round and the plain
  winding already follows the plugin's screen cull; rewound, it showed 0 of 8 of the faces the game drew (the R5b
  review, a two-bone prop with bone 0 mirrored). Such draws are disclosed, never split.
  HIDDEN = scale 0 with T, R and weights held; the node's static scale is 0, so a viewer that does not play the
  animation shows nothing. A MULTI-bone family (CI only: none on the nine) is a skin of flat joints under its
  track node (each joint keyed with its bone's pose, identity inverse binds, bone-local positions, each vertex
  on its run's bone); its track node keys only its scale. THE ARMATURE LAW: that track node's STATIC scale is 1,
  not 0 -- Blender 5.1's importer puts the prop's armature object there and divides each bone's length by the
  object's largest static scale, so a static 0 failed Import Cast for the whole cast (ZeroDivisionError, the R5b
  review); at 1 it imports, each key's skinned vertices where glTF puts them and the hidden keys at world scale
  0. A viewer that does not play the animation shows a multi-bone prop at its first draw's pose.
  The sidecar's ``props`` block (:func:`manifest_block`) is version 1 for R5b's grey props and version 2 with R5c's
  look (``look``: the look's block; its disclosures in place of :data:`PLACEHOLDER_LINE`).
  A placement with NO track (an empty arena, or no head identified) writes the root alone, without ``children``
  (glTF 2.0: ``node.children`` has at least one item), and its sidecar says the cast holds no prop.
* THE TWIN LAW (:func:`_family_mesh`, S7): a GEOM may hold a two-sided surface as PAIRS of single-sided faces on the
  same vertices, one turned each way -- the plugin draws whichever faces the camera (Ark: 434 culled triangles of 16
  GEOMs, 487 over its 167 nodes; none on the other eight). Blender's glTF importer calls ``Mesh.validate``, which
  deletes a polygon whose vertex set another polygon already has: written on shared vertices, every twin was gone in
  Blender 5.1 and its side with it (S7's BLENDER-P: 487 of Ark's 23,509 node triangles, each the reversed twin of one
  kept). So a triangle whose vertices an earlier triangle of its primitive already uses is written on COPIES of them
  (the n-th repeat on the n-th copies: a twin quad's two triangles stay joined) -- each copy its family vertex, morph
  targets and bone included. Measured after: Ark writes 628 copies on those 16 meshes (8,310 -> 8,938 vertices) and
  Blender keeps 23,509 of 23,509.
* Each track keys STEP in the cast's ONE animation on its OWN input: the keys where its T, R, S or weights
  change, plus the first and the last key frame -- Ark writes 7,756 prop keys where dense would be 286,344
  (1,746 keys x 164 tracks). Names are read from the document AFTER ``frame.stamp_view_only`` -- the sidecar
  names what Blender shows.
* THE FOLD (R5c S9, ``look.FoldPlan``; :meth:`Look.fold`). The GPU draws a quad's second triangle (``c1 c2 c3``)
  unculled once the plugin passes its first; where a non-planar culled-class quad folds on screen that triangle
  faces away, and a viewer that culls back faces hides it -- or, the quad culled, shows the half the game did not
  draw. No static winding can follow a fold that depends on the view (measured by S6's G5c-o: 90 of ef261's 1,033
  drawn culled quads, Ark 356 of 74,545, ef251 157 of 38,659, ef186 13, ef038 10, ef179 4). THE FOLD WEIGHT LAW
  (``look.py``) writes such a quad's second triangle on its material's ``|fold`` double-sided twin, on a copy c3'
  of its c3, with one morph target (``fold_q<face>``) collapsing c3' onto c1 where the game did not draw the quad
  (:func:`_family_mesh`; the weights per draw in :func:`attach`); never in an exploded family or one whose mesh
  carries snapshot targets, where R5b's fold split stands.

Measured, the nine exported (``cast.export_cast``): Ark's cast is 4.61 MB, its prop part 0.52 MB (meshes
181 KB, keys 341 KB), in 37.5-45 s at S5, 53 s at S6 (THE PARTIAL LAW's challenges) and 77-91 s after THE WHOLE CHALLENGE on a
loaded machine (ef211, whose draws it leaves alone, took 1.5x its S6 time in the same run); Shiva's prop part 0.85 MB (meshes and their 200 targets 0.78 MB). Read back -- each node
held STEP on its own input at every key frame -- every node is shown on exactly its track's draw keys and
nowhere else (0 mismatches over 19,787 draws), its T, R and S :func:`pose`'s within 1.5e-5 (float32).

Pure Python, stdlib only (the kit's base install has no numpy). Reads a capture; writes nothing.
"""
from __future__ import annotations

import bisect
import dataclasses
import math
import struct
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, FrozenSet, List, Optional, Sequence, Set, Tuple

from ...models import gltf as _gltf
from ...models._gltf_io import (ARRAY_BUFFER, ELEMENT_ARRAY_BUFFER, FLOAT, UNSIGNED_INT, UNSIGNED_SHORT,
                                GltfBuffer)
from .. import container as EC
from . import frame as F
from . import gte
from .camera import quat_from_matrix
from .creature import ROUGH_LIMIT, axis_decompose

__all__ = [
    "E_MIN", "FRONT_MIN", "TOL", "INFORMATIVE_CROSS", "ORTHO", "T_MAX", "NORM_MIN", "NORM_MAX", "LIVE_NORM",
    "CLAMP", "PACKET_XY", "JOIN_TIERS", "FACE_SCORE_DRAWS", "TIERS", "MISS_CLASSES", "EARLY_FRONT",
    "PREFILTER_TIERS", "PREFILTER_SAMPLES", "PREFILTER_SHARE", "PARTIAL_LAW", "WHOLE_CHALLENGE",
    "ROOT_NODE", "NODE_NAME", "GREY", "PROPS_VERSION", "PROPS_VERSION_LOOK", "PLACEHOLDER_LINE", "FOLD_SUFFIX",
    "FOLD_TARGET",
    "Join", "Family", "Head", "Draw", "Placement", "Arena", "WindowIndex", "Score", "Cache",
    "PropTrack", "Look", "LookRefusal", "PropsPart",
    "geom_signature", "corner_total", "packet_corners", "informative", "record_positions",
    "join_records", "families", "family_index", "family_positions",
    "relaxed", "strict", "heads", "pre_packets",
    "project", "score", "prefilter", "identify", "place", "claim_audit",
    "key_rows", "mirrored", "tracks", "winding", "polar_decompose", "pose", "attach", "manifest_block",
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
#: the identification's candidate tiers, in the order tried: the first with an accepted candidate wins
TIERS = ("T1", "T2", "T3", "T4", "T5")
#: an unidentified head's classes, in the order decided
MISS_CLASSES = ("no_packets", "clamp_only", "stale_link_only", "unmatched")
#: a lone slot's T1 record accepted at this front share or more is taken without reading the slot's other
#: record (an exploded slot's: THE EXPLODED LAW tries the one-tick-late record first)
EARLY_FRONT = 0.9
#: the tiers THE PREFILTER runs in (the window's first polygon code among the candidate's face codes, then the
#: vertex samples) ...
PREFILTER_TIERS = ("T5",)
#: ... projecting this many evenly spaced vertices ...
PREFILTER_SAMPLES = 16
#: ... and scores the candidate only when at least this share of them land within TOL of a window corner
PREFILTER_SHARE = 0.5
#: THE PARTIAL LAW (:func:`identify`): a partial winner is challenged by the later tiers
PARTIAL_LAW = True
#: THE WHOLE CHALLENGE (:func:`identify`): ANY winner -- linked or not, partial or whole -- yields to a later
#: tier's candidate explaining the whole of its own faces in view (front share 1.0) that claims AND evidences
#: strictly more of the window
WHOLE_CHALLENGE = True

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
    """One identified prop draw (:func:`identify`): its row, frame and head offset; the family (index) and
    record it drew; the slot linked at it (``cap.effslots`` slot number; None: found through a tier past T1);
    the candidate tier; the record lag (1: the slot's record of the row before -- an exploded record drawn
    one tick late -- or, in T4, how many rows back); the block it was read through; ``ties`` -- face index ->
    the ``cap.prims`` index it matched: R5c's binding truth; and its evidence and front share."""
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
    """A capture's props, placed (:func:`place`): its families and joins, the identified draws, the misses (one
    dict per unidentified non-creature head), per row the creature's window and ``pre`` (``cap.prims``
    indices), each non-creature head's window by ``(row, head offset)``, the counts, and notes -- and what the
    export needs of the capture: each camera row's ``frames`` (the plugin's frameIndex, THE CONTINUITY LAW's
    row -> key map), each family's ``bases`` (:func:`family_positions`: its mesh), and the ``positions`` of
    every record a draw placed (its morph target where it is not the base)."""
    families: List[Family]
    joins: List[Optional[Join]]
    draws: List[Draw] = field(default_factory=list)
    misses: List[dict] = field(default_factory=list)
    creature_window: Dict[int, FrozenSet[int]] = field(default_factory=dict)
    pre: Dict[int, FrozenSet[int]] = field(default_factory=dict)
    counts: dict = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)
    windows: Dict[Tuple[int, int], Tuple[int, ...]] = field(default_factory=dict)
    frames: List[int] = field(default_factory=list)
    bases: List[Tuple[Tuple[int, int, int], ...]] = field(default_factory=list)
    positions: Dict[int, Tuple[Tuple[int, int, int], ...]] = field(default_factory=dict)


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


def _cross(p: Sequence[Sequence[int]]) -> int:
    """The y-down screen cross of the first three corners (twice the signed area; > 0 is the front class)."""
    return (p[1][0] - p[0][0]) * (p[2][1] - p[0][1]) - (p[1][1] - p[0][1]) * (p[2][0] - p[0][0])


def _informative_cross(pts: Sequence[Sequence[int]]) -> Optional[int]:
    """The cross of a face whose screen corners (``(x, y, ...)``) carry evidence, or None: a corner on the
    GTE clamp, or a cross under ``INFORMATIVE_CROSS``."""
    for p in pts:
        if p[0] in CLAMP or p[1] in CLAMP:
            return None
    c = _cross(pts)
    return c if abs(c) >= INFORMATIVE_CROSS else None


def informative(pts: Sequence[Sequence[int]]) -> bool:
    """A face whose screen corners carry evidence: none on the GTE clamp, and a cross of at least
    ``INFORMATIVE_CROSS`` over its first three corners."""
    return _informative_cross(pts) is not None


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
        self._windows: Dict[Tuple[int, int], WindowIndex] = {}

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

    def _window(self, row: int, m_off: int) -> WindowIndex:
        """The draw's packets: from the linked block on, up to the row's next linked matrix."""
        got = self._windows.get((row, m_off))
        if got is None:
            nxt = next((o for o in self.link_offs[row] if o > m_off), None)
            got = self._windows[(row, m_off)] = WindowIndex.read(
                self.cap, [i for off, i in self.packets.get(row, ())
                           if off >= m_off + 32 and (nxt is None or off < nxt)])
        return got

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


# ---------------------------------------------------------------- the face matcher (join tier c, identification)
def project(cam: dict, block: Block, bone_of: Sequence[int], positions: Sequence[Tuple[int, int, int]],
            which: Optional[Sequence[int]] = None) -> List[Tuple[int, int, int]]:
    """Vertices through the plugin's integer GTE (:mod:`gte`, bit for bit: ``compose(view, block[bone])``,
    then ``rtps``), each on its own bone's matrix (``bone_of[v]``): ``(sx, sy, view z)`` per vertex -- every
    one, or the indices ``which``. Inlined: identification projects millions of vertices."""
    mr, mt = gte.matrix_from_words(cam["M"])
    h16 = int(cam["H"]) << 16
    ofx, ofy = int(cam["OFX"]), int(cam["OFY"])
    comp = []
    for words in block:
        br, bt = gte.matrix_from_words(words)
        lr, lt = gte.compose(mr, mt, br, bt)
        comp.append((*lr[0], *lr[1], *lr[2], lt[0] << 12, lt[1] << 12, lt[2] << 12))
    one = comp[0] if len(comp) == 1 else None
    out = []
    for v in (range(len(positions)) if which is None else which):
        x, y, z = positions[v]
        a, b, c, d, e, f, g, h, i, t0, t1, t2 = one or comp[bone_of[v]]
        m0 = (a * x + b * y + c * z + t0) >> 12
        m1 = (d * x + e * y + f * z + t1) >> 12
        m2 = (g * x + h * y + i * z + t2) >> 12
        if m0 < -0x8000:
            m0 = -0x8000
        elif m0 > 0x7FFF:
            m0 = 0x7FFF
        if m1 < -0x8000:
            m1 = -0x8000
        elif m1 > 0x7FFF:
            m1 = 0x7FFF
        if m2 <= 0:
            q = 0x1FFFF
        else:
            q = h16 // (m2 if m2 < 0xFFFF else 0xFFFF)
            if q > 0x1FFFF:
                q = 0x1FFFF
        sx = ((m0 * q) >> 16) + ofx
        sy = ((m1 * q) >> 16) + ofy
        out.append((-1024 if sx < -1024 else 1023 if sx > 1023 else sx,
                    -1024 if sy < -1024 else 1023 if sy > 1023 else sy, m2))
    return out


class WindowIndex:
    """A window's polygon packets, read once for matching: ``polys`` -- ``(cap.prims index, corners)`` of every
    packet the coordinate table holds (:data:`PACKET_XY`), in arena order; ``first_code`` -- the first one's
    polygon code; ``n_informative`` -- how many of them are :func:`informative`; and ``index`` -- each packet
    filed under every key ``(x, y, corner count)`` its first corner lies within ``tol`` of, as ``(cap.prims
    index, corners, |dx| + |dy| of that first corner from the key)``, IN ARENA ORDER (THE TIE ORDER's last key,
    :func:`_match`), so a face's whole candidate list is ONE lookup."""
    __slots__ = ("polys", "tol", "first_code", "n_informative", "_index", "_corners")

    def __init__(self, polys: Sequence[Tuple[int, Tuple[Tuple[int, int], ...]]], *,
                 first_code: Optional[int] = None, tol: int = TOL):
        self.polys = list(polys)
        self.tol = tol
        self.first_code = first_code
        self.n_informative = sum(1 for _i, c in self.polys if informative(c))
        self._index: Optional[Dict[Tuple[int, int, int], list]] = None
        self._corners: Optional[Set[Tuple[int, int]]] = None

    @classmethod
    def read(cls, cap, window: Sequence[int], *, tol: int = TOL) -> "WindowIndex":
        """The polygon packets of ``window`` (``cap.prims`` indices, arena order), kept in the order given --
        never ``cap.prims`` order: a capture lists its packets as the ordering table handed them back (CI:
        ``_props_synth`` ``emit="reversed"``)."""
        polys, first = [], None
        for i in window:
            body = cap.prims[i][2]
            c = packet_corners(body)
            if c is not None:
                if first is None:
                    first = body[3] & 0xFC
                polys.append((i, c))
        return cls(polys, first_code=first, tol=tol)

    @property
    def index(self) -> Dict[Tuple[int, int, int], list]:
        if self._index is None:
            idx: Dict[Tuple[int, int, int], list] = defaultdict(list)
            span = range(-self.tol, self.tol + 1)
            for pi, c in self.polys:                    # arena order outermost: each key's list keeps it
                x, y, n = c[0][0], c[0][1], len(c)
                for ex in span:
                    for ey in span:                     # the first corner's distance from the key, carried
                        idx[(x - ex, y - ey, n)].append((pi, c, abs(ex) + abs(ey)))
            self._index = dict(idx)
        return self._index

    @property
    def corners(self) -> Set[Tuple[int, int]]:
        """Every corner of every polygon packet (the prefilter's targets)."""
        if self._corners is None:
            self._corners = {xy for _i, c in self.polys for xy in c}
        return self._corners

    def lands(self, x: int, y: int) -> bool:
        """Whether ``(x, y)`` lies within ``tol`` of a corner."""
        cs, t = self.corners, self.tol
        return any((x + ex, y + ey) in cs for ex in range(-t, t + 1) for ey in range(-t, t + 1))


def _match(scr: Sequence[Tuple[int, int, int]], fam: Family,
           window: WindowIndex) -> Tuple[Dict[int, int], int, int, int]:
    """The family's faces at the screen points ``scr`` against the window's packets: each face that has a corner
    in front of the camera is matched CORNER-ORDERED, every corner within ``window.tol``, against a packet of
    its corner count no earlier face claimed -- each packet claimed once, so coincident faces take coincident
    packets -- chosen by THE TIE ORDER (module docstring: the nearest, then the lowest arena offset) -> ``(ties,
    evidence, front matched, front faces)``: ``ties`` face index -> ``cap.prims`` index for every face matched
    (uninformative ones too: they are the draw's packets), ``evidence`` the INFORMATIVE faces matched, and the
    front-class informative faces (y-down cross > 0, or flagged no-cull) matched and in all."""
    index, tol = window.index, window.tol
    claimed: Set[int] = set()
    ties: Dict[int, int] = {}
    ev = front_hit = front_n = 0
    faces = fam.faces
    for fi, cs in enumerate(fam.corners):
        pts = [scr[c] for c in cs]
        if all(p[2] <= 0 for p in pts):
            continue
        cross = _informative_cross(pts)
        front = cross is not None and (cross > 0 or bool(faces[fi].get("no_cull")))
        if front:
            front_n += 1
        n = len(pts)
        hit, near = None, 0
        # THE TIE ORDER: an unclaimed packet, the nearest (summed |dx| + |dy| over the corners), then the lowest
        # arena offset -- the index lists a key's packets in arena order, so a strictly nearer one replaces
        for pi, xy, d in index.get((pts[0][0], pts[0][1], n), ()):
            if pi in claimed:
                continue
            for j in range(1, n):
                dx = abs(xy[j][0] - pts[j][0])
                dy = abs(xy[j][1] - pts[j][1])
                if dx > tol or dy > tol:
                    break
                d += dx + dy
            else:
                if hit is None or d < near:
                    hit, near = pi, d
                    if not d:
                        break                           # exact on every corner: nothing nearer follows
        if hit is not None:
            claimed.add(hit)
            ties[fi] = hit
            if cross is not None:
                ev += 1
                if front:
                    front_hit += 1
    return ties, ev, front_hit, front_n


def _evidence(cam: dict, block: Block, fam: Family, positions, window: WindowIndex) -> int:
    """The join's face score of one draw: informative faces matched (:func:`_match`)."""
    if len(positions) != fam.n_vert:
        return 0
    return _match(project(cam, block, fam.bone_of, positions), fam, window)[1]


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
                    gone.update(s[0] for s in scans if lo - 32 < s[0] < h[0])    # every window on its bytes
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


# ---------------------------------------------------------------- identification (THE IDENTIFICATION LAW)
@dataclass(frozen=True)
class Score:
    """One candidate family drawn at a head: the block it was read through; its ``ties`` (face index ->
    ``cap.prims`` index, every face matched, informative or not); its EVIDENCE (informative faces matched);
    its FRONT share (matched / in-view informative faces of the front class -- y-down cross > 0, or flagged
    no-cull -- 0 with none) and that denominator."""
    block: Block
    ties: Dict[int, int]
    evidence: int
    front: float
    front_faces: int

    @property
    def claims(self) -> int:
        return len(self.ties)

    @property
    def rank(self) -> Tuple[int, int, float]:
        """The order within a tier: claims, then evidence, then the FRONT share -- a GEOM whose faces include a
        sibling's ties it on claims and evidence wherever the window holds only the sibling's faces, and its own
        front faces the window lacks say it was not the one drawn (THE IDENTIFICATION LAW's RANK)."""
        return len(self.ties), self.evidence, self.front

    def accepted(self, e_min: int, front_min: float) -> bool:
        return self.evidence >= e_min and self.front >= front_min


def _memo_project(cam_row: dict, block: Block, fam: Family, positions, memo: Optional[dict], key):
    if memo is None or key is None:
        return project(cam_row, block, fam.bone_of, positions)
    mk = (key, fam.key, block)
    scr = memo.get(mk)
    if scr is None:
        scr = memo[mk] = project(cam_row, block, fam.bone_of, positions)
    return scr


def score(cam_row: dict, head: Head, fam: Family, positions, packets: WindowIndex, *,
          memo: Optional[dict] = None, key=None) -> Optional[Score]:
    """``fam`` drawn at ``head`` with ``positions`` (its record's pool), against ``packets`` (the head's window,
    its own tolerance): every block the head offers for the family's bone count (:meth:`Head.blocks` -- a
    linked multi-bone draw's two anchorings) projected (:func:`project`) and matched (:func:`_match`); the
    best by (claims, evidence, front). None when the head offers no such block or the positions do not fit
    the family. ``memo`` (one dict per camera row) keeps each projection under ``(key, family, block)`` --
    ``key`` names the positions (identification passes the record's pool bytes)."""
    if len(positions) != fam.n_vert:
        return None
    best: Optional[Score] = None
    for block in head.blocks(fam.bones):
        ties, ev, fh, fn = _match(_memo_project(cam_row, block, fam, positions, memo, key), fam, packets)
        s = Score(block, ties, ev, fh / fn if fn else 0.0, fn)
        if best is None or (s.claims, s.evidence, s.front) > (best.claims, best.evidence, best.front):
            best = s
    return best


def _samples(n: int) -> List[int]:
    """``PREFILTER_SAMPLES`` evenly spaced vertex indices of ``n`` (every one when fewer), first and last."""
    k = min(PREFILTER_SAMPLES, n)
    if k <= 1:
        return list(range(k))
    return sorted({round(i * (n - 1) / (k - 1)) for i in range(k)})


def prefilter(cam_row: dict, head: Head, fam: Family, positions, packets: WindowIndex, *,
              memo: Optional[dict] = None, key=None) -> bool:
    """THE PREFILTER: whether ``fam`` is worth scoring at ``head`` -- through one of the blocks the head offers,
    at least ``PREFILTER_SHARE`` of ``PREFILTER_SAMPLES`` evenly spaced vertices land within the window's
    tolerance of one of its packet corners (a projection already kept in ``memo`` is read, not redone)."""
    which = _samples(fam.n_vert)
    if not which or len(positions) != fam.n_vert:
        return False
    need = PREFILTER_SHARE * len(which)
    for block in head.blocks(fam.bones):
        full = memo.get((key, fam.key, block)) if memo is not None and key is not None else None
        pts = [full[v] for v in which] if full is not None else project(cam_row, block, fam.bone_of, positions,
                                                                        which)
        if sum(1 for x, y, _z in pts if packets.lands(x, y)) >= need:
            return True
    return False


class Cache:
    """:func:`identify`'s state for one capture, built once (:func:`place` builds it): each record's family
    index (None: unjoined) and positions, each slot's record per row, each family's polygon codes, the
    :class:`Arena` -- and, per camera row (reset when the row changes), the projected-vertex memo keyed by
    (record pool, family, block) and each window's :class:`WindowIndex`."""

    def __init__(self, cap, joins: Sequence[Optional[Join]], fams: Sequence[Family], *,
                 arena: Optional[Arena] = None):
        self.cap = cap
        self.arena = arena if arena is not None else Arena(cap)
        fi = family_index(fams)
        self.fam_of: List[Optional[int]] = [None if j is None else fi.get((j.geom, j.exploded)) for j in joins]
        self.codes: List[FrozenSet[int]] = [frozenset(f["code"] & 0xFC for f in fam.faces) for fam in fams]
        self.slot_rec: Dict[int, Dict[int, int]] = defaultdict(dict)
        for s in cap.effslots or ():
            self.slot_rec[s["slot"]][s["row"]] = s["geom"]
        self._pos: Dict[int, Tuple[Tuple[int, int, int], ...]] = {}
        self.row: Optional[int] = None
        self.memo: dict = {}
        self._windows: Dict[Tuple[int, ...], WindowIndex] = {}

    def at(self, row: int) -> None:
        if row != self.row:
            self.row, self.memo, self._windows = row, {}, {}

    def positions(self, k: int) -> Tuple[Tuple[int, int, int], ...]:
        p = self._pos.get(k)
        if p is None:
            p = self._pos[k] = record_positions(self.cap.geoms[k])
        return p

    def window(self, window: Tuple[int, ...]) -> WindowIndex:
        w = self._windows.get(window)
        if w is None:
            w = self._windows[window] = WindowIndex.read(self.cap, window)
        return w


def _miss(h: Head, frame: int, cls: str, w: WindowIndex, best, linked: List[int], fams) -> dict:
    out = {"row": h.row, "frame": frame, "off": h.off, "kind": h.kind, "class": cls, "packets": len(h.window),
           "polys": len(w.polys), "linked": linked, "geom": None, "exploded": False, "tier": None,
           "evidence": 0, "front": 0.0, "claims": 0}
    if best is not None and best[2].claims:             # a best candidate is one that matched something
        tier, fi, s = best
        out.update(geom=fams[fi].geom, exploded=fams[fi].exploded, tier=tier, evidence=s.evidence,
                   front=s.front, claims=s.claims)
    return out


def identify(cap, row: int, hs: Sequence[Head], joins: Sequence[Optional[Join]], fams: Sequence[Family], *,
             e_min: int = E_MIN, front_min: float = FRONT_MIN,
             cache: Optional[Cache] = None) -> Tuple[List[Draw], List[dict]]:
    """THE IDENTIFICATION LAW for capture row ``row`` (module docstring): each non-creature head of ``hs``
    (:func:`heads`) -> a :class:`Draw` of the first tier's best accepted candidate -- unless a later tier's takes
    it under THE PARTIAL LAW or THE WHOLE CHALLENGE (module docstring) -- or a miss (a dict: the
    head, its class in ``MISS_CLASSES``, its window's packets and polygons, the GEOMs its links name, and the
    best candidate scored -- its GEOM, tier, evidence, front share and claims). ``cache``: the capture's
    :class:`Cache`, built once by a caller that identifies many rows."""
    c = cache if cache is not None else Cache(cap, joins, fams)
    c.at(row)
    cam = cap.camera[row]
    frame = cam["frame"]
    eff = cap.effslots
    row_slots = [k for k in c.arena.slots.get(row, ()) if eff[k]["geom"] >= 0]

    def lagged(e: int) -> List[Tuple[int, Optional[int], int]]:
        """An effslot's candidates: its record -- after the record it named a row BEFORE when both are one
        EXPLODED family (THE EXPLODED LAW: drawn one tick late)."""
        s = eff[e]
        k0 = s["geom"]
        if k0 < 0:
            return []
        k1 = c.slot_rec[s["slot"]].get(row - 1)
        f0 = c.fam_of[k0]
        if k1 is not None and k1 >= 0 and f0 is not None and c.fam_of[k1] == f0 and fams[f0].exploded:
            return [(k1, s["slot"], 1), (k0, s["slot"], 0)]
        return [(k0, s["slot"], 0)]

    nxt: List[Tuple[int, ...]] = [()] * len(hs)
    prv: List[Tuple[int, ...]] = [()] * len(hs)
    last: Tuple[int, ...] = ()
    for i in range(len(hs) - 1, -1, -1):
        nxt[i] = last
        if hs[i].kind == "link":
            last = hs[i].slots
    last = ()
    for i in range(len(hs)):
        prv[i] = last
        if hs[i].kind == "link":
            last = hs[i].slots
    t3 = [x for e in row_slots for x in lagged(e)]
    t4 = [(k, eff[e]["slot"], d) for d in (1, 2) for e in row_slots
          for k in [c.slot_rec[eff[e]["slot"]].get(row - d)] if k is not None and k >= 0]
    t5 = [(k, None, 0) for k in range(len(cap.geoms)) if c.fam_of[k] is not None]

    draws: List[Draw] = []
    misses: List[dict] = []
    for i, h in enumerate(hs):
        if h.kind == "creature":
            continue
        w = c.window(h.window)
        linked = [fams[c.fam_of[eff[e]["geom"]]].geom for e in h.slots
                  if eff[e]["geom"] >= 0 and c.fam_of[eff[e]["geom"]] is not None]
        if not w.polys:
            misses.append(_miss(h, frame, "no_packets", w, None, linked, fams))
            continue
        tiers = (("T1", [x for e in h.slots for x in lagged(e)]),
                 ("T2", [x for e in nxt[i] + prv[i] for x in lagged(e)]),
                 ("T3", t3), ("T4", t4), ("T5", t5))
        lone = len(h.slots) == 1
        seen: Set[Tuple[int, bytes]] = set()
        best = None
        won = None
        partial = whole = outright = False
        for tier, cands in tiers:
            if outright:
                break                                   # a lone slot's record taken outright: no challenge
            if won is not None:
                w0 = won[1]
                # THE PARTIAL LAW: an UNLINKED PARTIAL winner (some in-view front face of it without a packet)
                partial = PARTIAL_LAW and won[0] != "T1" and w0.front < 1.0
                # THE WHOLE CHALLENGE: any winner that leaves a packet of its window unclaimed (a candidate can
                # claim strictly more only then -- each packet is claimed once: the exact prune)
                whole = WHOLE_CHALLENGE and w0.claims < len(w.polys)
                if not (partial or whole):
                    break
            acc = []
            for k, slot, lag in cands:
                fi = c.fam_of[k]
                if fi is None:
                    continue
                pool = cap.geoms[k]["pool"]
                if (fi, pool) in seen:
                    continue
                seen.add((fi, pool))
                fam = fams[fi]
                pos = c.positions(k)
                if tier in PREFILTER_TIERS and (w.first_code not in c.codes[fi]
                                                or not prefilter(cam, h, fam, pos, w, memo=c.memo, key=pool)):
                    continue
                s = score(cam, h, fam, pos, w, memo=c.memo, key=pool)
                if s is None:
                    continue
                if best is None or (s.evidence, s.front, s.claims) > (best[2].evidence, best[2].front,
                                                                      best[2].claims):
                    best = (tier, fi, s)
                if s.accepted(e_min, front_min):
                    acc.append((s, k, slot, lag))
                    if tier == "T1" and lone and s.front >= EARLY_FRONT:
                        outright = True
                        break                       # a lone slot's record, accepted outright
            if won is not None:
                # a later tier's candidate takes the draw: under THE PARTIAL LAW claiming and evidencing at least
                # as much at a higher front share; under THE WHOLE CHALLENGE explaining its own in-view faces whole
                # (front share 1.0) and claiming and evidencing strictly more -- a sibling whose faces are a SUBSET
                # (Ark's 0x132d50 inside 0x119b4c, 0x85e78 inside 0x8679c) is whole or half there, the superset
                # accounts for the packets it leaves
                w0 = won[1]
                acc = [a for a in acc
                       if (partial and a[0].claims >= w0.claims and a[0].evidence >= w0.evidence
                           and a[0].front > w0.front)
                       or (whole and a[0].front >= 1.0 and a[0].claims > w0.claims and a[0].evidence > w0.evidence)]
            if acc:
                s, k, slot, lag = max(acc, key=lambda a: a[0].rank)
                won = (tier, s, k, slot, lag)
        if won is None:
            cls = "clamp_only" if not w.n_informative else "stale_link_only" if h.kind == "link" else "unmatched"
            misses.append(_miss(h, frame, cls, w, best, linked, fams))
            continue
        tier, s, k, slot, lag = won
        draws.append(Draw(row, frame, h.off, c.fam_of[k], k, slot if tier == "T1" else None, tier, lag, s.block,
                          s.ties, s.evidence, s.front))
    return draws, misses


def place(cap, *, e_min: int = E_MIN, front_min: float = FRONT_MIN, tick_wide: bool = False,
          progress=None) -> Placement:
    """Every prop draw of a capture (minor 2, props run): THE JOIN LAW, then per camera row THE SPLIT LAW and
    THE IDENTIFICATION LAW -> a :class:`Placement`: the families and joins, the draws and misses, each row's
    creature window and ``pre``, each head's window (``windows``), ``counts`` and the join's ``notes``.

    ``tick_wide`` is G5e's CONTROL only: every head's window becomes its whole row (claims without the split),
    so copies drawn alike claim each other's packets. ``progress(done, total)`` is called once per row."""
    notes: List[str] = []
    joins = join_records(cap, notes=notes)
    fams = families(cap.container, joins)
    ar = Arena(cap)
    cache = Cache(cap, joins, fams, arena=ar)
    nb = cap.bone_count or None
    pl = Placement(fams, joins, notes=notes, frames=[int(r["frame"]) for r in cap.camera],
                   bases=[family_positions(cap.container, f) for f in fams])
    c: Dict[str, int] = defaultdict(int)
    by_tier: Dict[str, int] = defaultdict(int)
    unclaimed = 0
    n = len(cap.camera)
    for row in range(n):
        hs = heads(cap, row, joins, nb, arena=ar)
        pre = pre_packets(cap, row, hs, arena=ar)
        if pre:
            pl.pre[row] = frozenset(pre)
        cw = frozenset(i for h in hs if h.kind == "creature" for i in h.window)
        if cw:
            pl.creature_window[row] = cw
        if tick_wide:
            whole = ar.window(row, -1, None)
            hs = [h if h.kind == "creature" else dataclasses.replace(h, window=whole) for h in hs]
        kind = {}
        wins: Set[int] = set()
        for h in hs:
            if h.kind == "creature":
                continue
            pl.windows[(row, h.off)] = h.window
            kind[h.off] = h.kind
            wins.update(h.window)
            c["heads"] += 1
            c["with_packets"] += bool(h.window)
        draws, misses = identify(cap, row, hs, joins, fams, e_min=e_min, front_min=front_min, cache=cache)
        claimed: Set[int] = set()
        seen: Dict[Tuple[int, Block], int] = defaultdict(int)
        for d in draws:
            by_tier[d.tier] += 1
            c["link_overruled"] += kind[d.off] == "link" and d.tier != "T1"
            c["lag1"] += d.lag == 1
            c["twin_unresolved"] += joins[d.record].twin_unresolved
            c["stacked"] += seen[(d.family, d.block)] > 0
            seen[(d.family, d.block)] += 1
            claimed.update(d.ties.values())
            c["claims"] += len(d.ties)
            if d.record not in pl.positions:
                pl.positions[d.record] = cache.positions(d.record)
        unclaimed += len(wins - claimed)
        c["with_polys"] += len(draws) + sum(1 for m in misses if m["class"] != "no_packets")
        pl.draws.extend(draws)
        pl.misses.extend(misses)
        if progress is not None:
            progress(row + 1, n)
    by_class: Dict[str, int] = defaultdict(int)
    by_geom: Dict[str, int] = defaultdict(int)
    for m in pl.misses:
        by_class[m["class"]] += 1
        if m["class"] != "no_packets":
            g = m["geom"] if m["geom"] is not None else (m["linked"][0] if m["linked"] else None)
            by_geom["none" if g is None else "%#x" % g] += 1
    pl.counts = {
        "draws": {"heads": c["heads"], "with_packets": c["with_packets"], "with_polys": c["with_polys"],
                  "identified": len(pl.draws), "by_tier": {t: by_tier[t] for t in TIERS if by_tier[t]},
                  "linked": by_tier["T1"], "link_overruled": c["link_overruled"], "lag1": c["lag1"],
                  "stacked": c["stacked"], "twin_unresolved": c["twin_unresolved"]},
        "unidentified": {"heads": len(pl.misses), "window_prims": sum(m["polys"] for m in pl.misses),
                         "by_class": {k: by_class[k] for k in MISS_CLASSES if by_class[k]},
                         "by_geom": dict(sorted(by_geom.items()))},
        "claims": {"props": c["claims"], "creature_window": sum(len(v) for v in pl.creature_window.values()),
                   "window_unclaimed": unclaimed, "pre": sum(len(v) for v in pl.pre.values())},
        # the view word (R5a: one value per cast, never moving inside a tick): how many values it took
        "view_word": {"values": len({v for a in cap.arena or () for v in (a.get("view_pre"), a.get("view"))
                                     if v is not None})},
        "tick_wide": tick_wide}
    return pl


def claim_audit(pl: Placement) -> Dict[str, int]:
    """G5e-x, the construction check, on a :class:`Placement`: how many ties there are, on how many packets;
    ``double`` -- packets tied by more than one draw; ``outside`` -- ties outside their own head's window;
    ``creature`` / ``pre`` -- ties in a creature window or ``pre``. A placement passes with the last four 0."""
    count: Dict[int, int] = defaultdict(int)
    outside = creature = pre = 0
    sets: Dict[int, FrozenSet[int]] = {}
    for d in pl.draws:
        win = pl.windows.get((d.row, d.off), ())
        ws = sets.get(id(win))
        if ws is None:
            ws = sets[id(win)] = frozenset(win)
        cw = pl.creature_window.get(d.row, frozenset())
        pr = pl.pre.get(d.row, frozenset())
        for p in d.ties.values():
            count[p] += 1
            outside += p not in ws
            creature += p in cw
            pre += p in pr
    return {"ties": sum(count.values()), "packets": len(count), "double": sum(1 for v in count.values() if v > 1),
            "outside": outside, "creature": creature, "pre": pre}


# ================================================================ THE EXPORT: tracks, prop nodes, the manifest block
#: the root every prop track node hangs from (identity), appended to scene 0 AFTER the creature and the camera
ROOT_NODE = "ff9_cast_props"
#: a track node's name: its GEOM's base (five hex digits) and its number among that GEOM's tracks
NODE_NAME = "ff9_prop_%05x_%02d"
#: the placeholder every prop wears until its texture is bound: a plain grey (THE LOOK SEAM's default)
GREY = (0.6, 0.6, 0.6, 1.0)
#: the ``.view.json`` ``props`` block's version without a look (R5b's grey props; ``manifest.PROPS_VERSIONS``)
PROPS_VERSION = 1
#: ... and with one (R5c: ``manifest_block(..., look=plan)``)
PROPS_VERSION_LOOK = 2
#: R5b's first disclosure, which a LOOK cast's grey-kinds line replaces (THE DISCLOSURE SWAP)
PLACEHOLDER_LINE = "the props are untextured grey placeholders: their textures are not bound yet"
#: THE FOLD (R5c S9): a fold quad's second triangle wears its material key with this suffix (a double-sided twin) ...
FOLD_SUFFIX = "|fold"
#: ... and its morph target is named by its face (``mesh.extras.targetNames``: what Blender names the shape key)
FOLD_TARGET = "fold_q%d"


@dataclass
class PropTrack:
    """One prop NODE (THE CONTINUITY LAW): family ``family`` (``Placement.families`` index; its GEOM ``geom``)
    drawn on the cast's keys, at most once per key -- ``draws[k]`` the draw it shows on key ``k``, None where it
    is hidden. ``k`` numbers its GEOM's tracks (the name's ``<k>``: a GEOM's plain and exploded families count
    on together, so two nodes never share a name). ``mirrored``: its draws are MIRRORED (THE MIRROR LAW), and
    its mesh is wound the other way."""
    family: int
    geom: int
    k: int
    draws: List[Optional[Draw]]
    mirrored: bool = False

    @property
    def name(self) -> str:
        return NODE_NAME % (self.geom, self.k)

    @property
    def shown(self) -> int:
        """How many keys it is shown on (its draws)."""
        return sum(1 for d in self.draws if d is not None)

    @property
    def slots(self) -> Tuple[int, ...]:
        """The slots linked at its draws (T1), sorted."""
        return tuple(sorted({d.slot for d in self.draws if d is not None and d.slot is not None}))


def key_rows(pl: Placement, key_frames: Sequence[int]) -> Dict[int, int]:
    """THE CONTINUITY LAW's row -> key map: a key frame's row is the FIRST row holding that frame
    (``frame.strict_frames``), so the plugin's repeated last row -- and its draws -- map to no key. Raises when
    the key frames do not strictly increase or name a frame no row holds."""
    first = {f: r for r, f in F.strict_frames(pl.frames)}
    out: Dict[int, int] = {}
    last: Optional[int] = None
    for k, f in enumerate(key_frames):
        if last is not None and f <= last:
            raise ValueError("the key frames must strictly increase (%d after %d)" % (f, last))
        last = f
        r = first.get(f)
        if r is None:
            raise ValueError("key frame %d is no frame of the placement's rows" % f)
        out[r] = k
    return out


def _at(d: Draw) -> Tuple[int, ...]:
    """A draw's translation (its first matrix's): THE CONTINUITY LAW's distance."""
    return tuple(d.block[0][9:12])


def mirrored(d: Draw) -> bool:
    """THE MIRROR LAW's test: a ONE-bone draw whose matrix has a negative determinant. Never a multi-bone draw: its
    mirror is in its JOINTS, the skinned mesh's own node keeps a positive determinant, so no viewer flips its front
    face, and the plain winding already follows the plugin's screen cull under any per-vertex transform (a rewound
    skin would show the back of every culled face the game drew)."""
    return len(d.block) == 1 and _det(d.block[0]) < 0


def tracks(pl: Placement, key_frames: Sequence[int]) -> List[PropTrack]:
    """THE CONTINUITY LAW (module docstring): the placement's draws on the cast's key frames (:func:`key_rows`)
    -> its prop tracks, family by family in ``Placement.families`` order (THE MIRROR LAW: a family's MIRRORED
    draws after its others, on tracks of their own), each family's in index order."""
    rk = key_rows(pl, key_frames)
    n = len(key_frames)
    per: Dict[Tuple[int, bool], Dict[int, List[Draw]]] = defaultdict(lambda: defaultdict(list))
    for d in pl.draws:                                  # place() lists each row's draws in arena order
        k = rk.get(d.row)
        if k is not None:
            per[(d.family, mirrored(d))][k].append(d)
    out: List[PropTrack] = []
    numbered: Dict[int, int] = defaultdict(int)         # GEOM -> its tracks numbered so far
    for fi, mir in sorted(per):
        held: List[List[Optional[Draw]]] = []
        prev: Dict[int, Draw] = {}                      # track -> the draw it showed on the previous key
        for k in range(n):
            got: Dict[int, Draw] = {}
            # 1. a LINKED draw continues the track its slot's linked draw held on the previous key
            by_slot = {d.slot: t for t, d in prev.items() if d.slot is not None}
            rest: List[Draw] = []
            for d in per[(fi, mir)].get(k, ()):
                t = by_slot.get(d.slot) if d.slot is not None else None
                if t is not None and t not in got:
                    got[t] = d
                else:
                    rest.append(d)
            # 2. the rest go to the previous key's other tracks by NEAREST translation, greedy on sorted distances
            # (never by arena order: copies of one GEOM swap places in the arena from tick to tick)
            pairs = sorted((math.dist(_at(d), _at(prev[t])), i, t) for i, d in enumerate(rest)
                           for t in prev if t not in got)
            taken: Set[int] = set()
            for _dist, i, t in pairs:
                if i not in taken and t not in got:
                    taken.add(i)
                    got[t] = rest[i]
            # 3. the leftovers: the lowest free track, or a new one (stacked draws each get their own)
            for i, d in enumerate(rest):
                if i in taken:
                    continue
                t = next((t for t in range(len(held)) if t not in got), len(held))
                if t == len(held):
                    held.append([None] * n)
                got[t] = d
            for t, d in got.items():
                held[t][k] = d
            prev = got
        geom = pl.families[fi].geom
        for draws in held:
            out.append(PropTrack(fi, geom, numbered[geom], draws, mir))
            numbered[geom] += 1
    return out


def winding(corners: Sequence[int]) -> List[Tuple[int, int, int]]:
    """THE WINDING RULE: a face's corners (face order, ``iter_primitives``) -> its glTF triangles, wound so the
    plugin's FRONT class (y-down screen cross > 0, whose right-hand normal points INTO the surface: ``frame``)
    is counter-clockwise from outside in the view frame -- a triangle ``(a, b, c)`` is written ``(a, c, b)``,
    a Z-order quad ``(c0, c1, c2, c3)`` (the GPU draws ``c0 c1 c2`` and ``c1 c2 c3``) as ``(c0, c2, c1)`` and
    ``(c1, c2, c3)``. Measured against each matched packet's own screen class at |cross| >= 4: culled faces
    agree 1.0000 / 0.9927 / 0.9997 (ef227 / 186 / 179), no-cull >= 0.9955; unreversed, <= 0.0073."""
    if len(corners) == 3:
        a, b, c = corners
        return [(a, c, b)]
    if len(corners) == 4:
        c0, c1, c2, c3 = corners
        return [(c0, c2, c1), (c1, c2, c3)]
    raise ValueError("a face of %d corners" % len(corners))


def _jacobi(a: List[List[float]]) -> Tuple[List[float], List[List[float]]]:
    """A symmetric 3x3 -> (eigenvalues, eigenvectors as COLUMNS), by cyclic Jacobi rotations."""
    a = [row[:] for row in a]
    v = [[1.0 if i == j else 0.0 for j in range(3)] for i in range(3)]
    for _sweep in range(50):
        off = a[0][1] ** 2 + a[0][2] ** 2 + a[1][2] ** 2
        if off <= 1e-30 * max(1e-300, sum(a[i][i] ** 2 for i in range(3))):
            break
        for p, q in ((0, 1), (0, 2), (1, 2)):
            if a[p][q] == 0.0:
                continue
            theta = (a[q][q] - a[p][p]) / (2.0 * a[p][q])
            t = (1.0 if theta >= 0 else -1.0) / (abs(theta) + math.sqrt(theta * theta + 1.0))
            c = 1.0 / math.sqrt(t * t + 1.0)
            sn = t * c
            for k in range(3):                              # columns p, q of A, then rows p, q
                akp, akq = a[k][p], a[k][q]
                a[k][p], a[k][q] = c * akp - sn * akq, sn * akp + c * akq
            for k in range(3):
                apk, aqk = a[p][k], a[q][k]
                a[p][k], a[q][k] = c * apk - sn * aqk, sn * apk + c * aqk
            for k in range(3):
                vkp, vkq = v[k][p], v[k][q]
                v[k][p], v[k][q] = c * vkp - sn * vkq, sn * vkp + c * vkq
    return [a[i][i] for i in range(3)], v


def _proper_polar(m: List[List[float]]) -> List[List[float]]:
    """The rotation of ``m``'s POLAR decomposition, ``U V^T`` of its singular value decomposition, for a ``m``
    with ``det >= 0`` -- a dead singular direction (a flattened axis) completed right-handed."""
    mtm = [[sum(m[k][i] * m[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    lam, v = _jacobi(mtm)
    order = sorted(range(3), key=lambda i: -lam[i])
    vs = [[v[r][i] for r in range(3)] for i in order]        # right singular vectors, largest first
    if _det3([[vs[j][i] for j in range(3)] for i in range(3)]) < 0:
        vs[2] = [-x for x in vs[2]]
    sig = [math.sqrt(max(lam[i], 0.0)) for i in order]
    us: List[List[float]] = []
    for i in range(3):
        if sig[i] > 1e-9 * max(sig[0], 1e-300) and i < 2:
            us.append([sum(m[r][k] * vs[i][k] for k in range(3)) / sig[i] for r in range(3)])
        elif i < 2:                                          # two dead directions: any axis across the first
            e = us[0]
            tmp = [1.0, 0.0, 0.0] if abs(e[0]) < 0.9 else [0.0, 1.0, 0.0]
            w = [tmp[r] - sum(tmp[k] * e[k] for k in range(3)) * e[r] for r in range(3)]
            n = math.sqrt(sum(x * x for x in w))
            us.append([x / n for x in w])
        else:
            a, b = us
            us.append([a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]])
    return [[sum(us[k][i] * vs[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _det3(m: Sequence[Sequence[float]]) -> float:
    return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
            + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))


def polar_decompose(m: List[List[float]]) -> Tuple[List[List[float]], List[float]]:
    """THE DECOMPOSITION LAW: ``m`` -> ``(Q, s)``, ``Q`` a proper rotation, ``s[j]`` column ``j`` of ``m`` on
    ``Q``'s axis ``j``, with ``Q`` the POLAR rotation of ``m`` -- the rotation nearest ``m`` with each column
    weighted by its own size. EXACT for orthogonal columns (a rotation times a per-axis scale, a FLATTENED axis
    0). A MIRROR (``det < 0``) is one negative ``s``: the polar factor is then improper, and negating any one of
    its columns makes it a rotation -- the product ``Q diag(s)`` is the same whichever (``s`` takes the sign),
    so the column kept is the one that leaves ``Q`` nearest the identity (largest trace: ``diag(1, 1, -1)`` is no
    rotation and a negative z scale, not a half turn and a negative x). An integer matrix's columns are never
    quite orthogonal, and Gram-Schmidt (``creature.axis_decompose``, largest column first) leaves the whole of
    that on the smaller columns; the polar rotation spreads it."""
    flips = [None] if _det3(m) >= 0 else [0, 1, 2]
    best = None
    for j in flips:
        mm = [[-m[i][k] if k == j else m[i][k] for k in range(3)] for i in range(3)]
        q = _proper_polar(mm)
        trace = q[0][0] + q[1][1] + q[2][2]
        if best is None or trace > best[0] + 1e-12:
            best = (trace, q)
    q = best[1]
    return q, [sum(q[i][k] * m[i][k] for i in range(3)) for k in range(3)]


def pose(words: Sequence[int], s: float = F.SCALE) -> Tuple[List[float], List[float], List[float], float]:
    """A draw MATRIX (9 fp12 rotation words, row-major, then 3 translations) -> its node's ``(T, R, S, err)``
    in the view frame: ``T = view_point(t)``; ``(Q, S) = polar_decompose(M)`` (THE DECOMPOSITION LAW: exact
    for orthogonal columns -- a MIRROR is one negative ``S``, a FLATTENED axis ``S = 0``); ``R = view_quat(Q)``.
    ``err`` is the largest entry of ``|Q diag(S) - M|`` over M's largest column norm (0: exact; 0 for an all-zero
    M)."""
    m = [[words[3 * i + j] / gte.ONE for j in range(3)] for i in range(3)]
    if not any(x for row in m for x in row):
        q, sc = axis_decompose(m)                            # all zero: nothing to decompose
    else:
        q, sc = polar_decompose(m)
    norm = max(math.sqrt(m[0][j] ** 2 + m[1][j] ** 2 + m[2][j] ** 2) for j in range(3))
    err = max(abs(q[i][j] * sc[j] - m[i][j]) for i in range(3) for j in range(3)) / norm if norm > 0 else 0.0
    return F.view_point(words[9:12], s), F.view_quat(quat_from_matrix(q)), list(sc), err


class LookRefusal(ValueError):
    """A refusal from the LOOK's half of :func:`attach` (THE LOOK SEAM: what a :class:`Look` hands back, or a
    ``look.LookError``) -- ``cast.export_cast`` names ``--no-look`` for it, never "export without props"."""


class Look:
    """THE LOOK SEAM: what a written vertex carries besides its position, and which material a face wears. The
    texture binding (R5c's ``look.PropLook``: bindings, texels, colours, blend classes) overrides it; R5b spends
    the default -- every corner keyed ``()`` (a written vertex IS its family vertex, so the vertex count is the
    family's -- but for THE TWIN LAW's copies), no attribute, no image, and the face's cull class, worn as a grey
    placeholder: culled faces single-sided, no-cull faces double-sided. :func:`attach` calls :meth:`begin` once,
    before the families; :func:`_family_mesh` keys each corner (THE FIRST-KEY LAW), names each face's material and
    asks :meth:`attributes` for its vertices'."""

    def begin(self, gltf: dict, buf: GltfBuffer) -> None:
        """Once per document, before any family mesh: what the look appends besides meshes (images, textures,
        samplers). The default appends nothing."""
        return None

    def corner_key(self, fam: Family, face_i: int, corner: int) -> tuple:
        """Face ``face_i``'s corner ``corner``'s attribute key: one family vertex under two keys is written as
        two vertices (THE FIRST-KEY LAW)."""
        return ()

    def material_key(self, fam: Family, face_i: int) -> str:
        return "nocull" if fam.faces[face_i].get("no_cull") else "cull"

    def material(self, key: str) -> dict:
        """The grey placeholder of a cull class -- ``cull`` single-sided, ``nocull`` double-sided -- and a ``|fold``
        twin (THE FOLD, never from this default look) double-sided."""
        fold = key.endswith(FOLD_SUFFIX)
        mat = {"name": "ff9_prop_" + key.replace("|", "_"), "doubleSided": key == "nocull" or fold,
               "pbrMetallicRoughness": {"baseColorFactor": list(GREY), "metallicFactor": 0.0, "roughnessFactor": 1.0},
               "extras": {"ff9_placeholder": True}}
        if fold:
            mat["extras"]["ff9_fold"] = True
        return mat

    def attributes(self, keys: Sequence[Optional[tuple]]) -> Dict[str, Tuple[list, int, str]]:
        """The vertex attributes beside POSITION (and JOINTS_0 / WEIGHTS_0): ``keys`` per WRITTEN vertex, its key
        with THE TWIN LAW's ``("twin", n)`` suffix stripped, None for a vertex no corner uses -> name -> (flat
        values, component type, glTF type), one element per written vertex. The default writes none."""
        return {}

    def fold(self, fam_index: int, mirrored: bool):
        """THE FOLD (R5c S9) of one family mesh -- ``Placement.families`` index ``fam_index``, MIRRORED or not: its fold
        plan (``look.FoldPlan``: ``quads``, the culled quads whose second triangle :func:`_family_mesh` writes on the
        quad's material's ``|fold`` twin, and ``weights(draw)``, a shown draw's weight per quad), or None -- the
        default: no fold, R5b's bytes."""
        return None


#: the written-vertex key suffixes that make a COPY of a family vertex wear its slot's key: THE TWIN LAW's
#: ``("twin", n)`` and THE FOLD's ``("fold", face)`` (an attribute key's own items are ints, never such a pair)
_COPY_TAGS = ("twin", "fold")


def _untwinned(k: Optional[tuple]) -> Optional[tuple]:
    """A written vertex's key with its copy suffixes stripped -- THE TWIN LAW's ``("twin", n)`` and THE FOLD's
    ``("fold", face)``: a copy wears its slot's key."""
    while k and isinstance(k[-1], tuple) and len(k[-1]) == 2 and k[-1][0] in _COPY_TAGS:
        k = k[:-1]
    return k


class PropsPart:
    """The prop half of a cast document (:func:`attach`): the root node, each track's node (in ``trs`` order),
    each family's mesh, the multi-bone tracks' skins, the key frames -- and the cast animation's prop samplers
    and channels, each TRACK on its OWN time input (its change keys)."""

    def __init__(self, root: int, frames: Sequence[int]):
        self.root = root
        self.frames = list(frames)
        self.nodes: List[int] = []
        self.meshes: List[int] = []
        self.skins: List[int] = []
        self._samplers: List[dict] = []
        self._channels: List[dict] = []

    def channels(self) -> Tuple[list, list]:
        """``(samplers, channels)`` for the cast animation -- the samplers carry their own inputs; sampler indices
        start at 0 (the caller offsets them)."""
        return ([dict(x) for x in self._samplers],
                [dict(c, target=dict(c["target"])) for c in self._channels])


class _Mesh:
    """One family's written mesh: its index, and its morph targets -- the snapshots' (record -> target index, None:
    the base), or THE FOLD's (``fold``: its plan, one target per fold quad; a mesh never holds both)."""
    __slots__ = ("index", "target_of", "n_targets", "fold")

    def __init__(self, index: int, target_of: Dict[int, Optional[int]], n_targets: int, fold=None):
        self.index, self.target_of, self.n_targets, self.fold = index, target_of, n_targets, fold


def _family_mesh(gltf: dict, buf: GltfBuffer, pl: Placement, fi: int, records: Sequence[int], s: float,
                 look: Look, material, mirrored: bool = False) -> _Mesh:
    """THE PROP MESH of family ``fi``: its BASE positions (the container's: a plain GEOM's pool, an exploded
    one's corner expansion -- the first record of every exploded address, 7 of 7 on Shiva), one MORPH TARGET
    per distinct snapshot ``records`` place that is not the base, its faces by THE WINDING RULE in one
    primitive per material key -- wound the other way for ``mirrored`` tracks (THE MIRROR LAW), a vertex set a
    primitive repeats on copies of its vertices (THE TWIN LAW) -- and, multi-bone, each vertex on its bone
    (JOINTS_0 / WEIGHTS_0). THE FIRST-KEY LAW: each corner's attribute key (``look.corner_key``) fills its family
    vertex's slot in place when that slot is still unkeyed, reuses the vertex (or the copy) holding its key, or
    appends a COPY of the vertex -- at its rest position, moving with it in every target, on its bone -- so the
    first ``n_vert`` written vertices are the family's own, in order (the pool, or the corner expansion), whatever
    the keys; a vertex no corner uses keeps key None. The look's ``attributes`` come per written vertex.

    THE FOLD (R5c S9, ``look.fold(fi, mirrored)``: a plan, or None): each fold quad's SECOND triangle (``c1 c2 c3``)
    is written on its material's ``|fold`` twin (double-sided) on a COPY ``c3'`` of its ``c3`` (``c3``'s key, at its
    rest position, on its bone), and one POSITION morph target per fold quad (``fold_q<face>``, in the plan's quad
    order) moves ``c3'`` onto ``c1`` -- at weight 1 the triangle collapses, at 0 it is the quad's. ``look.plan`` plans
    no fold in an exploded family nor one whose mesh carries snapshot targets (THE FOLD WEIGHT LAW): a fold handed to
    one here is refused (a named ValueError: an internal assertion no planner path reaches), as is a fold quad that is
    no culled quad of the family, or whose ``c1`` and ``c3`` lie on two bones (no morph collapses them there)."""
    fam = pl.families[fi]
    base = pl.bases[fi]
    if len(base) != fam.n_vert:
        raise ValueError("family %#x has %d base positions for %d vertices" % (fam.geom, len(base), fam.n_vert))
    fold = look.fold(fi, mirrored)
    quads: Tuple[int, ...] = tuple(fold.quads) if fold is not None else ()
    if quads:
        if fam.exploded:
            raise ValueError("THE FOLD handed to the exploded family %#x: look.plan plans no fold there (THE FOLD WEIGHT "
                             "LAW)" % fam.geom)
        for q in quads:
            if not 0 <= q < len(fam.corners) or len(fam.corners[q]) != 4 or fam.faces[q].get("no_cull"):
                raise ValueError("THE FOLD's quad %r is no culled quad of family %#x" % (q, fam.geom))
            v1, v3 = fam.corners[q][1], fam.corners[q][3]
            if fam.bones > 1 and fam.bone_of[v1] != fam.bone_of[v3]:
                raise ValueError("THE FOLD's quad %d of family %#x has c1 and c3 on two bones: no morph collapses it"
                                 % (q, fam.geom))
    fold_set = set(quads)
    # (family vertex, attribute key): THE FIRST-KEY LAW -- slot v is vertex v, keyed by the first corner using it
    verts: List[Tuple[int, Optional[tuple]]] = [(v, None) for v in range(fam.n_vert)]
    where: Dict[Tuple[int, tuple], int] = {}
    tris: Dict[str, List[Tuple[int, int, int]]] = defaultdict(list)
    folds: Dict[int, Tuple[int, int]] = {}             # fold quad -> (its c3' copy, its c1's written vertex)

    def wound(t: Tuple[int, int, int]) -> Tuple[int, int, int]:
        a, b, c = t
        return (a, c, b) if mirrored else (a, b, c)
    for face_i, cs in enumerate(fam.corners):
        ws = []
        for j, v in enumerate(cs):
            k = tuple(look.corner_key(fam, face_i, j))
            if verts[v][1] is None:                     # the first corner using v keys it in place
                verts[v] = (v, k)
                where[(v, k)] = w = v
            else:
                w = where.get((v, k))
                if w is None:                           # another key: a copy of v
                    w = where[(v, k)] = len(verts)
                    verts.append((v, k))
            ws.append(w)
        key = look.material_key(fam, face_i)
        tw = winding(ws)
        if face_i in fold_set:                          # THE FOLD: the second triangle on c3', on the |fold| twin
            v3, k3 = verts[ws[3]]
            c3c = len(verts)
            verts.append((v3, tuple(k3) + (("fold", face_i),)))
            folds[face_i] = (c3c, ws[1])
            tris[key].append(wound(tw[0]))
            tris[key + FOLD_SUFFIX].append(wound((tw[1][0], tw[1][1], c3c)))
        else:
            tris[key].extend(wound(t) for t in tw)
    if not tris:
        raise ValueError("family %#x has no face to write" % fam.geom)

    def twin(w: int, n: int) -> int:
        v, k = verts[w]
        vk = (v, tuple(k) + (("twin", n),))
        got = where.get(vk)
        if got is None:
            got = where[vk] = len(verts)
            verts.append(vk)
        return got
    # THE TWIN LAW: a triangle whose vertices an earlier triangle of its primitive already uses goes on copies of
    # them (the n-th repeat on the n-th copies, so a twin quad's two triangles stay joined)
    for key in tris:
        uses: Dict[FrozenSet[int], int] = defaultdict(int)
        out: List[Tuple[int, int, int]] = []
        for tri in tris[key]:
            vset = frozenset(tri)
            n = uses[vset]
            uses[vset] += 1
            out.append(tuple(twin(w, n) for w in tri) if n and len(vset) == 3 else tri)
        tris[key] = out
    # the snapshots: each distinct record pool the family's draws place, other than the base, lowest record first
    snaps: List[Tuple[int, Tuple[Tuple[int, int, int], ...]]] = []
    index_of: Dict[tuple, Optional[int]] = {tuple(base): None}
    target_of: Dict[int, Optional[int]] = {}
    for rec in sorted(set(records)):
        p = pl.positions[rec]
        if len(p) != fam.n_vert:
            raise ValueError("record %d has %d positions; family %#x has %d vertices"
                             % (rec, len(p), fam.geom, fam.n_vert))
        key = tuple(p)
        if key not in index_of:
            index_of[key] = len(snaps)
            snaps.append((rec, key))
        target_of[rec] = index_of[key]
    if quads and snaps:
        raise ValueError("THE FOLD handed to family %#x, whose mesh carries %d snapshot target(s): look.plan plans no "
                         "fold there (THE FOLD WEIGHT LAW)" % (fam.geom, len(snaps)))
    vb = [F.view_point(base[v], s) for v, _k in verts]
    attrs = {"POSITION": buf.add([c for p in vb for c in p], FLOAT, "VEC3", target=ARRAY_BUFFER, minmax=True)}
    if fam.bones > 1:
        attrs["JOINTS_0"] = buf.add([c for v, _k in verts for c in (fam.bone_of[v], 0, 0, 0)], UNSIGNED_SHORT,
                                    "VEC4", target=ARRAY_BUFFER)
        attrs["WEIGHTS_0"] = buf.add([c for _v in verts for c in (1.0, 0.0, 0.0, 0.0)], FLOAT, "VEC4",
                                     target=ARRAY_BUFFER)
    # the look's attributes, per written vertex (a copy THE TWIN LAW made wears its slot's key), on the mesh's one
    # shared vertex buffer: every primitive of the mesh lists the same accessors
    for name, got in look.attributes([_untwinned(k) for _v, k in verts]).items():
        try:
            values, comp, typ = got
            per = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[typ]
        except (TypeError, ValueError, KeyError) as e:
            raise LookRefusal("the look's attribute %r is not (values, component type, VEC type): %s" % (name, e)) \
                from e
        if name in attrs:
            raise LookRefusal("the look's attribute %r would overwrite the mesh's own" % name)
        if len(values) != per * len(verts):
            raise LookRefusal("the look's attribute %r holds %d values for %d written vertices of %s"
                              % (name, len(values), len(verts), typ))
        try:
            attrs[name] = buf.add(list(values), comp, typ, target=ARRAY_BUFFER)
        except (KeyError, TypeError, struct.error) as e:
            raise LookRefusal("the look's attribute %r cannot be packed: %s" % (name, e)) from e
    targets = []
    for _rec, p in snaps:
        delta: List[float] = []
        for (v, _k), b in zip(verts, vb):
            a = F.view_point(p[v], s)
            delta.extend((a[0] - b[0], a[1] - b[1], a[2] - b[2]))
        targets.append({"POSITION": buf.add(delta, FLOAT, "VEC3", target=ARRAY_BUFFER, minmax=True)})
    for q in quads:                                     # THE FOLD: c3' onto c1, nothing else moves
        c3c, c1w = folds[q]
        delta = [0.0] * (3 * len(verts))
        delta[3 * c3c:3 * c3c + 3] = [vb[c1w][i] - vb[c3c][i] for i in range(3)]
        targets.append({"POSITION": buf.add(delta, FLOAT, "VEC3", target=ARRAY_BUFFER, minmax=True)})
    comp = UNSIGNED_SHORT if len(verts) <= 0xFFFF else UNSIGNED_INT
    prims = []
    for key in sorted(tris):
        prim = {"attributes": dict(attrs), "mode": 4, "material": material(key),
                "indices": buf.add([i for tri in tris[key] for i in tri], comp, "SCALAR",
                                   target=ELEMENT_ARRAY_BUFFER)}
        if targets:
            prim["targets"] = [dict(t) for t in targets]
        prims.append(prim)
    mesh = {"name": "ff9_prop_%05x%s%s" % (fam.geom, "_exploded" if fam.exploded else "", "_mirrored" if mirrored else ""),
            "primitives": prims, "extras": {"ff9_geom": "%#x" % fam.geom, "ff9_exploded": fam.exploded,
                                            "ff9_mirrored": mirrored}}
    if targets:
        mesh["weights"] = [0.0] * len(targets)
        mesh["extras"]["targetNames"] = ["rec%d" % rec for rec, _p in snaps] + [FOLD_TARGET % q for q in quads]
    if quads:
        mesh["extras"]["ff9_fold"] = len(quads)
    meshes = gltf.setdefault("meshes", [])
    meshes.append(mesh)
    return _Mesh(len(meshes) - 1, target_of, len(targets), fold if quads else None)


def attach(gltf: dict, buf: GltfBuffer, pl: Placement, trs: Sequence[PropTrack], key_frames: Sequence[int], *,
           s: float = F.SCALE, look: Optional[Look] = None) -> PropsPart:
    """THE PROP NODES (module docstring), appended to ``gltf`` (its accessors to ``buf``): the root
    ``ff9_cast_props`` in scene 0 AFTER every node already there (the creature's node, mesh and skin indices
    hold), one mesh per family, one node per track (:func:`tracks`, made on ``key_frames``). Each track keys
    STEP on its OWN time input -- the keys where its translation, rotation, scale or morph weights change, plus
    the first and the last key frame; hidden = scale 0 with T, R and weights held; the node's static scale is 0 (a
    multi-bone track's 1: THE ARMATURE LAW). A placement with no track writes the root alone, without ``children``. The
    channels come back through :meth:`PropsPart.channels` for the cast's ONE animation; ``glb.cast_document``
    stamps the document view-only afterwards, so read the names after it (:func:`manifest_block`). ``look`` is THE
    LOOK SEAM (default :class:`Look`: R5b's grey placeholders, byte for byte): it appends its images once
    (:meth:`Look.begin`) before the families, then keys their corners, materials and attributes."""
    look = look if look is not None else Look()
    n = len(key_frames)
    if n == 0:
        raise ValueError("props need at least one key frame")
    if any(len(t.draws) != n for t in trs):
        raise ValueError("a prop track was made on other key frames than these %d" % n)
    times = [F.frame_time(f) for f in key_frames]
    if any(b <= a for a, b in zip(times, times[1:])):
        raise ValueError("the key frames must strictly increase")
    nodes = gltf.setdefault("nodes", [])
    scenes = gltf.setdefault("scenes", [{"nodes": []}])
    part = PropsPart(len(nodes), key_frames)
    # glTF 2.0's node.children has minItems 1: a placement with no track writes the root bare (no ``children``)
    nodes.append({"name": ROOT_NODE, **({"children": []} if trs else {}),
                  "extras": {"ff9_what": "every prop the cast draws, one child per track; scale 0 = not drawn"}})
    scenes[0].setdefault("nodes", []).append(part.root)
    mats: Dict[str, int] = {}

    def material(key: str) -> int:
        if key not in mats:
            ms = gltf.setdefault("materials", [])
            mats[key] = len(ms)
            ms.append(look.material(key))
        return mats[key]

    look.begin(gltf, buf)                              # once, before the families: the look's images (THE LOOK SEAM)
    fams: Dict[Tuple[int, bool], _Mesh] = {}
    for fk in sorted({(t.family, t.mirrored) for t in trs}):
        recs = [d.record for t in trs if (t.family, t.mirrored) == fk for d in t.draws if d is not None]
        fams[fk] = _family_mesh(gltf, buf, pl, fk[0], recs, s, look, material, mirrored=fk[1])
        part.meshes.append(fams[fk].index)
    zero = (0.0, 0.0, 0.0)
    poses: Dict[Tuple[int, ...], tuple] = {}

    def posed(words: Tuple[int, ...]) -> tuple:
        got = poses.get(words)
        if got is None:
            p = pose(words, s)
            got = poses[words] = (tuple(p[0]), tuple(p[1]), tuple(p[2]), p[3])
        return got
    for t in trs:
        fam, mm = pl.families[t.family], fams[(t.family, t.mirrored)]
        bc = fam.bones
        first = next((d for d in t.draws if d is not None), None)
        if first is None:
            raise ValueError("prop track %s is never shown" % t.name)
        worst = 0.0
        held = [posed(first.block[b]) for b in range(bc)]
        # the morph weights: the snapshot drawn (its target index, None: the base) -- or THE FOLD's weight per fold
        # quad (1.0 collapsed where the draw does not tie the quad, 0.0 where it does), held on hidden keys
        weights = mm.fold.weights(first) if mm.fold is not None else mm.target_of.get(first.record)
        rows = []                                      # per key: (per bone (T, R, S), shown, morph weights)
        for d in t.draws:
            if d is not None:
                if len(d.block) != bc:
                    raise ValueError("a draw of %s holds %d matrices; its family has %d bones"
                                     % (t.name, len(d.block), bc))
                held = [posed(d.block[b]) for b in range(bc)]
                worst = max([worst] + [p[3] for p in held])
                weights = mm.fold.weights(d) if mm.fold is not None else mm.target_of.get(d.record)
                rows.append((tuple(p[:3] for p in held), True, weights))
            else:                                      # hidden: scale 0; translation, rotation and weights held
                rows.append((tuple((p[0], p[1], zero if bc == 1 else p[2]) for p in held), False, weights))
        keep = [k for k in range(n) if k == 0 or k == n - 1 or rows[k] != rows[k - 1]]
        ni = len(nodes)
        b0 = rows[0][0]
        # THE ARMATURE LAW: a multi-bone track node is where Blender 5.1's importer puts the prop's ARMATURE object,
        # and it divides each bone's length by that object's largest static scale (``imp/node.py``): a static 0
        # fails Import Cast for the WHOLE cast (ZeroDivisionError). Its static scale is 1 -- its keyed scale hides it
        node = {"name": t.name, "mesh": mm.index, "scale": list(zero) if bc == 1 else [1.0, 1.0, 1.0],
                "extras": {"ff9_geom": "%#x" % fam.geom, "ff9_twins": ["%#x" % b for b in fam.twins],
                           "ff9_exploded": fam.exploded, "ff9_mirrored": t.mirrored, "ff9_slots": list(t.slots),
                           "ff9_draws": t.shown, "ff9_decomp_max": round(worst, 6)}}
        nodes.append(node)
        nodes[part.root]["children"].append(ni)
        part.nodes.append(ni)
        t_in = buf.add([times[k] for k in keep], FLOAT, "SCALAR", minmax=True)

        def add(target: int, path: str, values: list, typ: str) -> None:
            part._samplers.append({"input": t_in, "output": buf.add(values, FLOAT, typ), "interpolation": "STEP"})
            part._channels.append({"sampler": len(part._samplers) - 1, "target": {"node": target, "path": path}})
        if bc == 1:                                    # the track node IS the draw's matrix
            node["translation"], node["rotation"] = list(b0[0][0]), list(b0[0][1])
            add(ni, "translation", [c for k in keep for c in rows[k][0][0][0]], "VEC3")
            add(ni, "rotation", [c for k in keep for c in rows[k][0][0][1]], "VEC4")
            add(ni, "scale", [c for k in keep for c in rows[k][0][0][2]], "VEC3")
        else:                                          # flat joints under the track node, one per bone
            joints = []
            for b in range(bc):
                ji = len(nodes)
                nodes.append({"name": "%s_b%02d" % (t.name, b), "translation": list(b0[b][0]),
                              "rotation": list(b0[b][1]), "scale": list(b0[b][2])})
                joints.append(ji)
                add(ji, "translation", [c for k in keep for c in rows[k][0][b][0]], "VEC3")
                add(ji, "rotation", [c for k in keep for c in rows[k][0][b][1]], "VEC4")
                add(ji, "scale", [c for k in keep for c in rows[k][0][b][2]], "VEC3")
            node["children"] = joints
            add(ni, "scale", [c for k in keep for c in ((1.0, 1.0, 1.0) if rows[k][1] else zero)], "VEC3")
            skins = gltf.setdefault("skins", [])
            ibm = buf.add([1.0 if r == c else 0.0 for _j in joints for c in range(4) for r in range(4)], FLOAT,
                          "MAT4")
            node["skin"] = len(skins)
            part.skins.append(len(skins))
            skins.append({"name": t.name, "joints": joints, "skeleton": ni, "inverseBindMatrices": ibm})
        if mm.fold is not None:                        # THE FOLD: each fold quad's weight, STEP
            ws = [float(x) for k in keep for x in rows[k][2]]
            if len(ws) != len(keep) * mm.n_targets:
                raise LookRefusal("THE FOLD's weights of %s hold %d values for %d keys of %d targets"
                                  % (t.name, len(ws), len(keep), mm.n_targets))
            add(ni, "weights", ws, "SCALAR")
        elif mm.n_targets:                             # one-hot on the snapshot drawn (all 0: the base)
            add(ni, "weights", [1.0 if rows[k][2] == j else 0.0 for k in keep for j in range(mm.n_targets)],
                "SCALAR")
    return part


def _det(words: Sequence[int]) -> int:
    a, b, c, d, e, f, g, h, i = words[:9]
    return a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)


def _flat(words: Sequence[int]) -> bool:
    """A matrix with a dead column: a flattened axis (ef227 draws its rings at scale 0 along one)."""
    return any(not (words[j] or words[3 + j] or words[6 + j]) for j in range(3))


def manifest_block(pl: Placement, trs: Sequence[PropTrack], gltf: dict, look=None) -> dict:
    """The ``.view.json`` ``props`` block (``manifest.validate`` checks it): per written node -- named as the
    document names it AFTER ``frame.stamp_view_only`` (what Blender shows) -- its GEOM, twins, bones, whether it
    is exploded, its morph targets, its draws and linked slots; the placement's counts (``draws`` adds how many
    are ``written`` and how many lie ``off_keys``, on a row that is no key: the plugin's repeated last row, or a
    row the camera skipped); the view word; and the disclosures, each a count this cast has.

    ``look`` (R5c): None writes version 1, R5b's block byte for byte (``--no-look``); the look's plan
    (``look.LookPlan``: its ``block(names=...)`` -- its fade runs keyed by the nodes' stamped names, as ``nodes``
    is -- and ``disclosures``) writes version 2 -- ``look`` holds its block, and THE DISCLOSURE SWAP: the look's disclosures (the grey-kinds line first, each only where its count is > 0) take the
    place of R5b's first line, :data:`PLACEHOLDER_LINE`, which a look cast no longer tells."""
    by_base: Dict[str, Tuple[str, dict]] = {}
    for nd in gltf.get("nodes") or ():
        nm = str(nd.get("name") or "")
        by_base.setdefault(nm.replace(_gltf.VIEW_NAME_MARK, ""), (nm, nd))
    nodes: Dict[str, dict] = {}
    worst: List[float] = []
    for t in trs:
        got = by_base.get(t.name)
        if got is None:
            raise ValueError("the document has no prop node %s" % t.name)
        nm, nd = got
        if _gltf.VIEW_NAME_MARK not in nm:
            raise ValueError("prop node %s is not stamped view-only: read the names after the stamp" % nm)
        fam = pl.families[t.family]
        nodes[nm] = {"geom": "%#x" % fam.geom, "twins": ["%#x" % b for b in fam.twins], "bones": fam.bones,
                     "exploded": fam.exploded, "targets": len(gltf["meshes"][nd["mesh"]].get("weights") or ()),
                     "draws": t.shown, "slots": list(t.slots), "mirrored": t.mirrored}
        worst.append(float((nd.get("extras") or {}).get("ff9_decomp_max", 0.0)))
    counts = pl.counts
    written = sum(t.shown for t in trs)
    draws = dict(counts["draws"], by_tier=dict(counts["draws"]["by_tier"]), written=written,
                 off_keys=len(pl.draws) - written)
    shown = [d for t in trs for d in t.draws if d is not None]
    n_mirrored = sum(1 for d in shown if mirrored(d))
    skin_mirrored = sum(1 for d in shown if len(d.block) > 1 and any(_det(m) < 0 for m in d.block))
    flat = sum(1 for d in shown if any(_flat(m) for m in d.block))
    un = counts["unidentified"]
    blind = un["by_class"].get("no_packets", 0)
    lost = un["heads"] - blind
    if not trs:
        say = ["no prop draw is placed on a key frame: the cast holds no prop"]
    elif look is None:
        say = [PLACEHOLDER_LINE]
    else:                                               # THE DISCLOSURE SWAP: the look tells what each face wears
        say = list(look.disclosures)
    if lost:
        top = sorted(((v, k) for k, v in un["by_geom"].items()), reverse=True)[:3]
        say.append("%d prop draw(s) that emitted polygons were not identified (%d polygons unplaced; most: %s)"
                   % (lost, un["window_prims"], ", ".join("%s x%d" % ("no GEOM named" if k == "none" else k, v)
                                                         for v, k in top)))
    if blind:
        say.append("%d prop matrix(es) emitted no polygon: nothing is shown for them" % blind)
    cl = counts["claims"]
    if cl["pre"] or cl["window_unclaimed"]:
        say.append("%d packet(s) before a tick's first draw and %d unclaimed in identified draws' windows are not "
                   "placed (particles and the like)" % (cl["pre"], cl["window_unclaimed"]))
    if n_mirrored:
        say.append("%d draw(s) are MIRRORED, as the plugin draws them (a negative scale): each on a node of its own "
                   "whose mesh is wound the other way, so the faces it shows are the ones the game draws"
                   % n_mirrored)
    if skin_mirrored:
        say.append("%d multi-bone draw(s) hold a MIRRORED bone, as the plugin draws them: skinned as drawn, on the "
                   "plain winding (a skin's mirror is in its joints, which no viewer turns the faces round for)"
                   % skin_mirrored)
    if flat:
        say.append("%d draw(s) are flattened on an axis, as the plugin draws them (a zero scale)" % flat)
    if draws["stacked"]:
        say.append("%d draw(s) repeat another of the same tick, GEOM and matrix: each has its own node"
                   % draws["stacked"])
    if draws["lag1"]:
        say.append("%d draw(s) place the pool their slot named a tick earlier (an exploded mesh is drawn a tick "
                   "late)" % draws["lag1"])
    t5 = draws["by_tier"].get("T5", 0)
    if t5:
        say.append("%d draw(s) were identified by trying every GEOM (no slot of the tick names them)" % t5)
    if draws["link_overruled"]:
        say.append("%d slot link(s) were overruled by what the draw's packets show" % draws["link_overruled"])
    if draws["twin_unresolved"]:
        say.append("%d draw(s) are of a GEOM whose twins nothing parted: the lowest was kept"
                   % draws["twin_unresolved"])
    if draws["off_keys"]:
        say.append("%d draw(s) on a row that is no key frame (the plugin's repeated last row, or a row the camera "
                   "skipped) are not written" % draws["off_keys"])
    rough = [w for w in worst if w > ROUGH_LIMIT]
    if rough:
        say.append("%d node(s) hold a draw whose matrix is not a rotation and axis scale (off by up to %.3f of its "
                   "size): written as the nearest" % (len(rough), max(rough)))
    block = {"version": PROPS_VERSION, "nodes": nodes, "draws": draws,
             "unidentified": {k: (dict(v) if isinstance(v, dict) else v) for k, v in un.items()},
             "claims": dict(cl), "view_word": dict(counts.get("view_word") or {"values": 0}), "disclosures": say}
    if look is not None:
        block["version"] = PROPS_VERSION_LOOK
        # the look's per-node sections (S8's fade) keyed by the node names the document holds, as ``nodes`` is
        block["look"] = look.block(names={t.name: by_base[t.name][0] for t in trs})
    return block
