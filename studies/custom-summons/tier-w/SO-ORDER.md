# The order of the `so` record's arrays, measured (2026-11-29)

**Status: measured. Nothing in the kit is changed: `ORDER_UNMEASURED` and every default verdict ship
as they were. What the owner is asked to decide is section 10.**

A container's `so` record carries two arrays of P entries: P `(tpage, CLUT)` pairs, then P second
pairs (a texel displacement, u then v). The format note says both are "selected by the primitive's
part byte". The kit has measured the arity of that clause twice and its order never
(`ff9mapkit.summons.depth_attribution.ORDER_UNMEASURED`), so `parts` is a set everywhere,
`Binding.mover` answers `None` on a record with `P >= 2`, and no multi-part model is a reader of any
cell.

**The order is identity.** A face whose part byte is k is drawn with entry k of the first array and
takes second pair k.

| | |
|---|---|
| Asked of the plugin, by intervention | 117 of the 126 multi-part records, 287 of the 309 slots: **286 slots identity, 0 any other order**, 1 slot reached by no part byte (section 5.4) |
| The second array | pair k on all 286: both halves on 280, the v half alone on 6 (one model, section 5.5) |
| The shipped part bytes | 654,534 primitives tied to their model's faces: identity explains all of them, the reversed reading 48,534, the best other reading per record 181,371 in sum |
| A wrong world on purpose | the same check fails on 117 of 117 records |
| In game | 999 rows from 6 casts of 3 containers (ef424 four times, ef179, ef226): **the faces of the entry's own part fit all 999, the faces of any other part fit 0** (section 6) |
| Not measured | 9 records (22 slots) whose model the plugin does not draw (section 8) |

Tools (all read and write `C:\gd\SCRATCH\summon-format` only; nothing is deployed):

| | |
|---|---|
| `so_order.py records` | the multi-part records and their classes |
| `so_order.py run [--roll N] [--caster enemy]` | the measurement: the plugin, headless, on edited SCRATCH copies |
| `so_order_logs.py` | the archived in-game probe logs, held to the model's own faces |
| `so_order_dryrun.py` | what a promotion would move in the kit, without promoting |
| `so_order_gates.py` | re-derives every figure here from the run's tables; O0 to O9 |
| `test_so_order.py` | the instrument on cases it could get wrong (no plugin, no corpus) |

## 1. Why this could be measured now

The earlier attempt (`W6b3-ARCHIVE.md` section 1.3) was static: does a part's UV box fit entry k's
page better than another entry's. Over the 50 records whose entries mix depths it scored identity
63.3%, reversed 56.0%, random permutations 59.4%, about 0.9 sigma above chance. The Odin cast's rider
(`W6B3II-ODIN-CAST.md` section 7.2) then read identity twice on one cell of ef424, by a band count,
and was written down and not promoted: one screen read on one container.

Two things exist now that did not then. The headless host (`headless/sfx_host.py`, with the request
fix of 2026-11-28) runs the user's own effect plugin on any container bytes, and the plugin is what
picks the entry. And the s77 probe's UVR rows record, per mesh key and frame, the tpage, the CLUT and
the u,v bound the game drew with. So the order is asked of the plugin directly, and the answer is
then held to the game.

## 2. The method: an intervention, not a correlation

Every step runs the plugin on a SCRATCH copy of the container, one process per run
(`raster.run(..., keep_prims=True)`, a player's cast, roll 0 of the dice).

1. **Sentinels.** Every entry of every multi-part record gets a CLUT word of its own that nothing
   else in the container uses (the bottom rows of VRAM, where no container declares a palette). A
   primitive the plugin emits then says which entry it was drawn with.
2. **Forced part bytes.** For j = 0 .. P-1, every textured face of the record's model has its part
   byte set to j. If the part byte selects the entry, every primitive of that model then carries one
   entry's sentinel, and which one is the order.
3. **The second array.** The same forced run twice: once with the record's second array zeroed, once
   with pair k set to a mark of its own, `(k + 1, 16 * (k + 1))`. Both streams hold the same
   primitives in the same places, so the difference of their UV bytes, primitive by primitive, is the
   pair the plugin applied.
4. **The shipped part bytes.** With sentinels only, every primitive carrying entry k's sentinel is
   tied to the model's own faces by its UV corners (less entry k's stock second pair). Under a reading
   "part p draws with entry pi(p)" it must be a face whose part byte is `pi^-1(k)`. Scored for
   identity, reversed and every other permutation of P.
5. **A wrong world.** The forced runs again on a copy whose sentinel labels are written mirrored
   (entry k's label at file slot P-1-k). The identity check must fail there.

Controls, on every container:

| Control | Result |
|---|---|
| No stock primitive carries a sentinel | 28 of 28 containers |
| With the sentinels mapped back, the whole primitive stream is byte-identical to stock's | 28 of 28 |
| With UV, CLUT and tpage masked, every edited stream is byte-identical to stock's | 259 of 259 edited runs |
| No run faulted or changed length | 287 of 287 runs |

So a sentinel moved nothing but the word it replaced, and forcing a part byte moved the binding and
nothing else: not a vertex, not a colour, not a depth, not the count of primitives.

Bytes the comparison must not read, each found by a control failing first. A packet has bytes nothing
reads, and the plugin leaves in them whatever its buffer held, which on a few packets is an earlier
primitive's CLUT word, so a sentinel shows through where it means nothing. Three kinds are masked
before any stream is compared: the high halfword of the UV words that carry neither CLUT nor tpage,
the top byte of a gouraud packet's later colour words, and the fifth word of a `DR_MOVE`. The plugin
also has three textured quad codes of its own beside the four model buckets (the two blur quads and
the point-filtered quad, `raster.py` `FrameBuilder._add`), with the same unused halfwords;
`so_order.POLY_LAYOUT` names the seven layouts.

## 3. The population

Re-read from the corpus through the kit's own reader (`reskin.so_record`), gate O1.

| | Records | Slots | Drawn by the plugin | Not drawn |
|---|---:|---:|---:|---:|
| All multi-part records | 126 | 309 | 117 (287 slots) | 9 (22 slots) |
| P = 2 | 98 | 196 | 93 | 5 |
| P = 3 | 12 | 36 | 8 | 4 |
| P = 4 | 6 | 24 | 6 | 0 |
| P = 5 | 8 | 40 | 8 | 0 |
| P = 6 | 1 | 6 | 1 | 0 |
| P = 7 | 1 | 7 | 1 | 0 |
| in an id-2 resource | 61 | | 57 | 4 |
| in an id-3 resource | 12 | | 12 | 0 |
| in an id-6 resource | 53 | | 48 | 5 |
| naming more than one tpage | 82 | | 75 | 7 |

28 containers hold one. 142 of the 309 second pairs are non-zero, the number the kit's own
`novel_displacement_reach` reports as what it cannot model. Every part byte in the corpus is below
its record's arity.

The intervention does not need a record to name two tpages: every entry has its own sentinel, so all
117 drawn records decide, the 42 that share one tpage included.

## 4. The first array

With every part byte of a model forced to j, its primitives carry entry j's sentinel, all of them,
on every drawn record and every j below six.

| | |
|---|---|
| Forced runs (record, j) | 287 |
| Slots where every primitive carries entry j | **286** |
| Slots where they carry another entry | **0** |
| Slots where they carry no entry of the record | 1 (section 5.4) |
| Labelled primitives in those runs | 1,804,932 |
| ... carrying entry j's sentinel | 1,804,932 |

The emitted tpage follows the same index: on every one of the 654,534 primitives of step 4 the tpage
word is entry k's under the mask `0x19F`. (The two blend bits are not the entry's: they ride the
face's own flag byte, so one entry is drawn under up to two tpage words.)

## 5. The second array, the shipped bytes, and two things beside the answer

### 5.1 The second array

The marked run against the zeroed run, corner by corner:

| | |
|---|---|
| UV corners compared | 5,816,772 |
| Moved by pair j's mark on both axes (u from position 0, v from position 1) | 5,667,876 on 280 slots |
| Moved by pair j's v mark and by nothing in u | 148,896 on 6 slots (section 5.5) |
| Moved by another pair's mark | **0** |

So the two arrays are indexed alike, by the part byte, and position 0 is u and position 1 is v. That
is the U1 / U2 reading (`U1-SECOND-ARRAY-CAST.md`), now seen on 286 slots of multi-part records
instead of single-part ones.

### 5.2 The shipped part bytes

Nothing forced. Every primitive carrying a sentinel is looked up among its model's faces.

| | |
|---|---|
| Records with a labelled primitive | 117 |
| Labelled primitives | 654,534 |
| Tied to a face of their model under identity | **654,534** |
| Tied under the reversed reading | 48,534 |
| Tied under the best other reading, summed per record | 181,371 |
| Tied to no face under any reading | 0 |
| Records where identity is strictly the best of the P! readings | 117 of 117 |

The reversed reading is not zero because faces of two parts can share their UV corners; it never
reaches identity's count on any record.

### 5.3 What the falsifier shows

Gate O6 runs the checks of sections 4 and 5.2 unchanged on things that should fail them.

| | |
|---|---|
| The wrong world (labels mirrored): records passing the identity check | **0 of 117** |
| ... slots passing it | 17 of 286: the middle entry of the 17 drawn records of odd arity, the mirror's fixed point |
| ... slots failing it | 269 |
| ... slots that read as the mirror | 286 of 286 |
| The stock tie with the labels read backwards: records it explains in full | **0 of 117** |
| ... primitives it explains | 48,534 of the 654,534 identity explains |

`py so_order_gates.py --wrong-world` is the board itself shown failing: O3 is handed the mirrored runs
as if they were the measurement and O5 the labels read backwards, and it exits 1 with both red (O3
finds 17 identity slots where it wants 286).

### 5.4 The plugin's table ends at six entries

One record in the corpus has seven entries: ef130 record `0x29cf8`. Its model has 8 faces with part
byte 6. Forced to 0 through 5, the model's 3,915 primitives carry that entry. Forced to 6, they carry
**no** entry of the record: every one is emitted with tpage `0x01` (`0x21` under the other blend bit)
and CLUT word 0, whatever entry 6 holds. Rewriting entry 6's bytes changes nothing in the stream, and
neither does the second array. In the stock run the same thing shows without forcing: 103 primitives
of the model (its part-6 faces) carry no entry of the record.

So part bytes 0 to 5 index the array and part byte 6 reads past the plugin's table. The creature
package's own header agrees with a table of six: `partCount <= 6`, and its TPAGE, CLUT and V-offset
arrays are six halfwords each (`container.ModelPackage`).

What it means for the kit, as shipped: `so_record` reads entry 6 of that record as a binding (it
accepts up to `MAX_SO_PARTS` = 15), so `pal.s0.x112_y244.e16` reads `DERIVED PRIVATE: exactly one GEOM
model (0x29d38) binds this cell`, and that model never draws through it. No textured primitive of the
stock run, polygon or sprite, carries that CLUT word at all. An author who recolours that palette
would see nothing move: an inert edit, not a wrong picture. The eight part-6 faces sample page (64, 0)
at 4bpp through CLUT (0, 0), which is framebuffer space and no scenery cell. One slot of 309.

### 5.5 One model's draw applies no u half

On three records the marked run moved v by pair j's mark and u by nothing: ef094 `0x1ba58`, ef154
`0x1b704`, ef237 `0x1b008`. They are one model in three containers, the 19-bone, 3-mesh skinned model
(every other multi-part model there and elsewhere has both halves applied). Probed on ef094, the u
half is not applied at any size (1, 2, 8, 16, 64 and 128 all read back 0) while the same container's
other multi-part model reads each of them back, and the v half is applied exactly.

These are the three containers the headless census found holding a live summon slot without a
creature package (`headless/README.md`, *Findings*). The creature header has a V-offset array and no
U-offset array, which is the same shape. That the model is drawn through the summon slot is a reading
of those two facts, not something this run isolated.

What it means for the kit: nothing moves on stock bytes. Both records' stock pairs are `(0, 0x80)`
and `(0, 0)`, so there is no u half to apply, and these containers hold no single-part record, so no
reader the kit models today takes that path here. It is a limit on `linear-add-v1` (which adds both
halves) for any model drawn that way with a non-zero u half; none is known.

## 6. In game

`so_order_logs.py` reads the archived probe logs (`repaint-w6b\capture-logs\`): the s77 UVR rows,
one per textured mesh key per frame, each with the key's tpage and CLUT, the number of primitives, and
the min and max of their u and v bytes. No cast was made for this record. Of 21 archived logs, 5 hold
a live cast of a container with a multi-part record: ef424 four times (the U2 session, the cast
battery, the palette-release stock and mark casts) and ef179 and ef226 once each (the channel-D
casts). Three of the six were casts of an edited container; the edits were palette and texel bytes,
which move no binding.

A row whose (tpage, CLUT) is entry k's pair is a draw made with entry k. Under a reading "part p draws
with entry pi(p)" the faces that made it are the model's faces with part byte `pi^-1(k)`, moved by a
second pair. **The box test**: take the pair off the row's bound; the faces of the predicted part that
lie wholly inside that box must reach all four of its edges. A reading whose part has no such faces
did not draw the row. Only **isolated** pairs are scored: a pair nothing else in the container draws
with, which the headless sentinel run settles (every stock primitive with the pair is that entry's).

| Log | Effect, record | Isolated entries | Rows | Own part's faces fit | Another part's faces fit | Bound = headless | ... and count |
|---|---|---|---:|---:|---:|---:|---:|
| `08012026sfxprobe` | ef424 `0x2f9a4` P=2 | 0, 1 | 96 | 96 | 0 | 96 | 96 |
| `cast-battery-set3` | ef424 `0x2f9a4` | 0, 1 | 96 | 96 | 0 | 96 | 96 |
| `palette-release-stock` | ef424 `0x2f9a4` | 0, 1 | 88 | 88 | 0 | 88 | 88 |
| `palette-release-mark` | ef424 `0x2f9a4` | 0, 1 | 90 | 90 | 0 | 90 | 90 |
| `channel-d-casts` | ef179 `0x9cb8c` P=2 | 0 | 14 | 14 | 0 | 14 | 14 |
| `channel-d-casts` | ef179 `0xa0810` P=3 | 1, 2 | 530 | 530 | 0 | 530 | 523 |
| `channel-d-casts` | ef226 `0x9c398` P=2 | 1 | 85 | 85 | 0 | 85 | 85 |
| **all** | 3 containers, 4 records, 6 casts | | **999** | **999** | **0** | 999 | 992 |

Row by row: the faces whose part byte is the row's own entry index fit all 999 rows, and the faces of
any other part fit none, whichever second pair they are given. Scored as whole readings instead (each
permutation of the entries, the second pair taken from the entry or from the part), nothing but
identity fits a single row of the two-entry records; on the three-entry record the reversal fits 265
of the 530, which are entry 1's rows, the middle entry a reversal leaves in place. A reading can only
fit a row by giving that row's entry its own part.

ef424's record is the probe `U2-GENERALISATION-CAST.md` section 5.3 named and never read: slot 0
`(0x80, 0)`, slot 1 `(0, 0)`, two keys that both draw. In all four casts the rows of entry 0's key
span u 192..222 and v 1..255 (the part-0 faces' stored u 64..94 plus 128, and their own v), and the
rows of entry 1's key span u 2..126 and v 5..255, which is the part-1 faces' stored span exactly.

**The frame check.** The headless stock run labels every primitive with its entry. On all 999
key-frames the game's bound for an entry's pair is the headless run's bound for that entry on that
frame, and on 992 the primitive count is too (the 7 are frames of ef179's three-entry record). So the
game drew what the plugin emitted headless, at frame offset 0, on the records the logs hold.

Not scored: ef179 `0xae1ac` (its two entries are the same pair), ef226 `0x97b7c` and `0x98bc8` (both
entries' pairs are drawn by other things too), ef226 `0x96d00` (not drawn).

## 7. Other rolls, another caster

The main run is one cast per container: a player's, from a fresh process (roll 0 of the effect
programs' dice, `RECENSUS.md` *The dice*). Two more runs of the whole method, on subsets:

| Run | Containers | Records drawn | First array | Second array | Controls |
|---|---|---|---|---|---|
| as an enemy casts, roll 0 | the 7 that hold an undrawn record (57 records) | 48 | 108 of 108 slots identity | 108 of 108, both halves | 7 of 7 clean |
| a player's cast from roll 3 | 9 (ef058, 094, 130, 210, 226, 261, 296, 300, 424; 48 records) | 42 | 91 identity, 1 unreached | 89 both halves, 2 v only | 9 of 9 clean |

Nothing differs from the main run on any record both runs drew: the same order, the same unreached
entry on ef130, the same model with no u half on ef094. The casts themselves are not the same casts
(ef058 emits 23,311 primitives over 133 frames from roll 0, 23,524 from roll 3, and 23,272 over 124
frames as an enemy's), so the answer does not ride on the dice or the timeline.
These are subsets, chosen for the undrawn records and for the three containers with something beside
the answer; the other 19 containers were run once.

## 8. The records the plugin does not draw

Nine records emit no primitive in any run, forced or not: ef058 `0xbf50`, ef210 `0x88538`, ef226
`0x96d00`, ef261 `0x32704`, ef296 `0x31d6c`, ef300 `0xbf08`, ef381 `0x83cc4`, `0x8677c`, `0x879c4`
(22 slots, 11 of them with a non-zero second pair). Their models are in the container and the program
does not draw them: not in a player's cast, not in an enemy's, not from roll 3 (section 7; ef381's
three were run as a player's and an enemy's cast only).

For these the order is not measured. What can be said: the kit reads them with the same reader, and
on every one of the 117 records the plugin does draw, in every resource class and at every arity, the
index is the part byte. Whether that carries to a model nobody has seen drawn is the owner's call
(section 10), and it matters little either way: a model that is never drawn reads no cell, and the
dry run finds no page that hangs on these nine.

## 9. Limits

- **Primitives, not pixels.** The measurement is which entry a face is submitted with, which is the
  whole of the order clause. What the screen then reads from those bytes is the draw census's
  question and unchanged by this.
- **One plugin build.** The pinned x64 build (`5e01f899...`), the one every headless result rests on.
- **One cast per container**: a player's, from roll 0. Section 7 is the check that the dice and the
  caster do not enter; it is a sample of containers, not the corpus.
- **Nine records are not drawn** (section 8).
- **The game check is three containers** (section 6): the rest is the plugin, headless.
- **Forcing a part byte is an edit no stock container makes.** The stock tie (section 5.2) is the
  half that touches no part byte, and it agrees.

## 10. What a promotion would move (a dry run), and what the owner is asked

`so_order_dryrun.py` builds the promoted reading beside the kit and asks the kit's own
`scenery_surface` with one name swapped for the length of the call (`repaint.bound_models`), in its
own process, restored and asserted restored. `Binding.mover` is never patched. Its shipped side
reproduces the three surface totals `u1_gates` pins, so it is measuring the kit (gate O9).

**A. `Binding.mover`.** It answers on none of the 309 multi-part slots today. Promoted it would answer
on 308 slots of the 126 records (the 309th is ef130's entry 6, which no part byte reaches). 142 of
those pairs are non-zero: 131 in a record the plugin run measured, 11 in a record it does not draw.

**B. The models.** One reader per record and entry: the faces whose part byte is k, on entry k's page,
moved by second pair k, rasterised by the kit's own functions. All 142 displaced slots have a cover,
and all 142 keep the kit's intra-page law (`repaint.assert_intra_page`: a displaced read stays inside
its own tpage), so no container would refuse outright. 134 of the 142 sample other cells than the
ones they bind. **So all 142 of the slots the kit says nothing models become modelled, 131 of them on
a record the plugin run measured.**

**C. The surfaces.** Pages / refusals over the 372 containers:

| Scope | Shipped | All 126 records joined | Only the 117 measured | Cells whose verdict changes (all / measured) |
|---|---:|---:|---:|---:|
| census | 249 / 2,487 | 304 / 2,443 | 304 / 2,442 | 58 / 58 |
| licensed | 300 / 2,499 | 347 / 2,453 | 347 / 2,453 | 54 / 54 |
| edit (what an author walks) | 289 / 2,453 | 374 / 2,375 | 374 / 2,375 | 90 / 90 |

At the edit scope, the 90 cells (in 24 of the 28 containers):

| Today | With the multi-part models joined | Cells |
|---|---|---:|
| refused `depth-unknown` | a page (59 at 8bpp, 7 at 4bpp, 5 at 15bpp) | 71 |
| refused `displaced-readerless` (its single-part reader samples elsewhere) | an 8bpp page: a multi-part reader samples it | 7 |
| refused `depth-unknown` | a page with a refusal still beside it (5 `program-vram-write`, 2 `same-bytes-two-depths`) | 7 |
| refused `depth-unknown` | refused `displaced-readerless`: an entry binds it and its faces sample elsewhere | 4 |
| refused `displaced-readerless` | refused `displaced-readership-substituted` | 1 |

**What this scenario is, and is not.** It is the widest one: the multi-part readers joined at every
scope and nothing else changed (channel A's own refusals and disclosures as shipped). The kit's
design freezes the census and licensed scopes, and the second array was adopted at the edit scope
only; a promotion on that precedent is the edit row alone. It is one way to spend the result, built
to count what moves, not a design for the change.

The pages it would hand out are `so-uv` pages, which the kit licenses with no acknowledgement. The
order says which bytes a face is SUBMITTED with. BINDING-IS-NOT-A-DRAW still applies to every one of
them, as it does to every `so-uv` page today: whether a pixel of that face reaches the screen is the
draw census's question (channel D), not this record's.

**Pins that would move.**

| Where | What it holds today |
|---|---|
| `reskin.Binding.mover` | `None` on every binding of a `P >= 2` record |
| `repaint.bound_models` | the single-part records only (`witness=WITNESS_INCUMBENT`, asserted 1:1 with GEOM blocks) |
| `depth_attribution.ORDER_UNMEASURED` | the sentence itself, quoted by `ARRAY_ACK_WARNING`, the `so-array` disclosure, the acknowledgement-without-`expect_bpp` refusal and the report block, and named in `repaint._reach_line` |
| `repaint.novel_displacement_reach` | (126, 142) as "what this kit cannot model" |
| `test_summon_reskin.py::test_Binding_mover_REFUSES_TO_INDEX_a_multi_part_second_array` | inverts |
| `test_summon_repaint.py::test_bound_models_is_incumbent_only` | inverts |
| `test_summon_repaint.py::test_ORDER_UNMEASURED_a_multipart_record_is_NEVER_displaced` | inverts |
| `test_summon_repaint.py::test_so_array_needs_ack_and_expect_bpp` | quotes the constant in a refusal |
| `w6b3i_gates` I8, I8b | "the order clause is not shipped", and permutation invariance with no carve-outs: once a verdict rests on the order, I8b fails by design and has to be re-cut |
| `u1_gates` U7a, U7e, U7g | the reach (340 single-part readers, 151 movers, 142 unmodelled slots), the surface totals in the table above, the containment |
| `w6b_gates`, `w6b2i_gates`, `w6q_gates` | only if the census or licensed scope is touched |

### What the owner is asked

Nothing below is done. The kit licenses exactly what it licensed this morning.

1. **Promote the order, or leave it measured and unspent.** Promoting means `Binding.mover` answers on
   a multi-part record and a multi-part model becomes a reader, face by face. The plugin measurement
   is condition (i) of the licence bar `W6b-3i` left standing ("the order measured"); the game logs
   hold it on three containers.
2. **If promoted, at which scope.** The edit surface alone (85 more pages, 78 fewer refusals, the
   precedent the second array set), or the frozen census and licensed surfaces too.
3. **The nine records the plugin does not draw.** Carry the rule to them unmeasured, or leave them
   out. The dry run says the choice moves no page: with or without them every scope's page total is
   the same, and one census refusal differs.
4. **ef130's seventh entry.** Independent of the rest, and a correction of a verdict the kit ships
   today: `pal.s0.x112_y244.e16` reads `DERIVED PRIVATE` on a binding no draw goes through. The fix
   would be to stop reading an entry at index 6 or above as a binding.
5. **`ORDER_UNMEASURED`'s wording.** The constant an author is shown says the order "is corroborated
   by nothing". Whatever is decided on 1, that sentence is out of date; it is pinned by tests and
   quoted at four call sites, so changing it is a kit change and was not made here.

The session's own recommendation, for what it is worth: take 4 and 5 whatever else is decided (one is
a false verdict, the other a stale sentence); promote at the edit scope only, where the draw census
already stands between a page and a claim about the screen; and leave the nine undrawn records out,
since leaving them out costs no page and keeps every modelled slot on measured ground.

## 11. Reproduce

```
py -I ../headless/sfx_host.py stage          # once: the install's plugin into the SCRATCH cache
py so_order.py run --jobs 6                  # about 25 minutes; 287 plugin runs
py so_order_logs.py                          # the archived logs
py so_order_dryrun.py                        # about 12 minutes: every container at three scopes
py so_order_gates.py                         # O0..O9
py -m pytest test_so_order.py -q
```

Output: `C:\gd\SCRATCH\summon-format\repaint-w6b\so-order\` (`roll0\ef###\` holds each run's
primitive table and summary and the container's `report.json`; `summary.json`, `logs.json`,
`dryrun.json` beside them). Edited containers are deleted as each run ends.
