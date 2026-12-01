# The order of the `so` record's arrays, measured (2026-11-29)

**Status: measured, and PROMOTED AT THE EDIT SCOPE ONLY on the owner's word the same day (section
11). ef130's seventh entry was fixed on a second yes (section 11, the last part), and one of the new
pictures was cast in game on a third (section 13). Three more vehicles were cast the same day and
two kinds of page were examined and not cast (section 14): 9 of the 85 new pages are cast, 76 are
not. Sections 1 to 10 are the measurement and the dry run as they were written, before anything in
the kit moved; section 11 is what was then done.**

A container's `so` record carries two arrays of P entries: P `(tpage, CLUT)` pairs, then P second
pairs (a texel displacement, u then v). The format note says both are "selected by the primitive's
part byte". The kit has measured the arity of that clause twice and its order never
(`ff9mapkit.summons.depth_attribution.ORDER_UNMEASURED`, as the constant was then called), so
`parts` was a set everywhere, `Binding.mover` answered `None` on a record with `P >= 2`, and no
multi-part model was a reader of any cell.

**The order is identity.** A face whose part byte is k is drawn with entry k of the first array and
takes second pair k.

| | |
|---|---|
| Asked of the plugin, by intervention | 117 of the 126 multi-part records, 287 of the 309 slots: **286 slots identity, 0 any other order**, 1 slot reached by no part byte (section 5.4) |
| The second array | pair k on all 286: both halves on 280, the v half alone on 6 (one model, section 5.5) |
| The shipped part bytes | 654,534 primitives tied to their model's faces: identity explains all of them, the reversed reading 48,534, the best other reading per record 181,371 in sum |
| A wrong world on purpose | the same check fails on 117 of 117 records |
| In game | 999 rows from 6 casts of 3 containers (ef424 four times, ef179, ef226): **the faces of the entry's own part fit all 999, the faces of any other part fit 0** (section 6). With section 13's two casts in the archive: 2,108 rows from 8 casts, all 2,108 and 0. With section 14's: 2,838 rows from 12 casts of 4 containers; the own part fits all 2,838, and another part also fits 46, all of them in the one record whose two parts fill the same u,v rectangle, where a box cannot tell them apart (section 14.4) |
| Not measured | 9 records (22 slots) whose model the plugin does not draw (section 8) |

Tools (all read and write `C:\gd\SCRATCH\summon-format` only; nothing is deployed):

| | |
|---|---|
| `so_order.py records` | the multi-part records and their classes |
| `so_order.py run [--roll N] [--caster enemy]` | the measurement: the plugin, headless, on edited SCRATCH copies |
| `so_order_logs.py` | the archived in-game probe logs, held to the model's own faces |
| `so_order_dryrun.py` | first the dry run of section 10; since the promotion, the second join the kit's is held to (section 11) |
| `so_order_gates.py` | re-derives every figure here from the run's tables; O0 to O11 |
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
(Fixed the same day; section 11, "ef130's seventh entry".)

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

## 11. Promoted at the edit scope (2026-11-29)

The owner answered the one question put to them ("Promote the measured order in the kit, at the edit
scope only?") with yes. This is what that became.

**What the kit does now.**

- **A new channel, `"so-part"`, on the edit surface and on no other scope.**
  `repaint.EDIT_CHANNELS` is `LICENSED_CHANNELS + ("so-displaced", "so-part", "drawn")`. On a scope
  that names it, a multi-part record's model joins the readers as one reader per array entry: the
  faces whose part byte is k, on entry k's page and CLUT, moved by second pair k
  (`repaint.part_models`).
- **It is spent only where it was measured.** `summons/part_order.py` is the table of the 117 records
  the plugin run drew (effect, record offset, entries, which halves of the pair the draw applies).
  A record that is not in it contributes no reader: the nine no cast draws, any record of a
  container the caller did not name (`effect is None`), and any entry at index 6 or above. The three
  records of section 5.5 hand back the v half alone. `so_order.py table` prints the rows and gate O8
  holds the kit's table to them row for row.
- **The frozen scopes cannot see it, by construction.** `bound_models` is unchanged and still holds no
  multi-part model; `Binding.mover` still answers `None` on a multi-part binding (it has no container
  to ask the table about, and every frozen scope reads it). The one place a record's array is read by
  entry index is `part_order.pair`, and `w6b3i_gates` I8, which scans the kit for exactly that
  subscript, now adjudicates it by name.
- **The edit surface as it was is a named scope, and a reading an author can state.**
  `repaint.DISPLACED_CHANNELS` is the edit set less `"so-part"`, frozen. Every count W6b-3 (iv) minted
  was measured on it, and the tests and `u1_gates` U7 that pin those counts read it by name, so what
  moved is a diff between two named sets. It is also `READINGS["single-part"]`: `readership =
  "single-part"` in a spec, `--readership single-part` on the CLI. That was not asked for. It was added
  because the promotion needed a way to be declined that is not `bound` (which also declines the
  displacement), and because a cast of record needed it to keep building (below).
- **Readers are identified by (GEOM, entry).** One GEOM can now be several readers, so every identity
  test in the hazard predicates and the name-every-column gate is taken on that pair.
- **The constant is renamed and rewritten.** `ORDER_UNMEASURED` is `ORDER_CLAUSE` and says the order
  is measured and that channel A, which quotes it, still reads the array as a set. The other
  sentences that called the order unmeasured are reworded the same way (they sit in lanes that do
  not spend it, and their behaviour did not change).

**What it moved**, re-derived twice (gate O9: the kit's join, and a join built in the study from the
corpus bytes and the run's reports, compared cell for cell over the 28 containers; 0 cells differ):

| Scope | Before | After |
|---|---:|---:|
| census | 249 / 2,487 | 249 / 2,487 |
| licensed | 300 / 2,499 | 300 / 2,499 |
| the edit surface before (`DISPLACED_CHANNELS`) | 289 / 2,453 | 289 / 2,453 |
| the edit surface (`EDIT_CHANNELS`) | 289 / 2,453 | **374 / 2,375** |

90 cells in 24 containers, the kinds section 10's table lists: 78 refused cells become pages, 7 more
become pages that keep a refusal beside them, 5 change the refusal they carry. 131 of the 142
displaced multi-part pairs are modelled; the 11 that are not sit in the nine undrawn records.

**One thing the dry run did not show, found while promoting.** The dry run compared depth and refusal
classes, not the palette a page is exported in. A cell's display key is its first reader's, and with
readers sorted by address alone a multi-part reader took the lead on 14 pages a single-part reader
already led, and re-keyed them. The join now puts the single-part readers first
(`BoundModel.rank`), so **a page that already had a single-part reader keeps its depth and its key**
and gains readers behind it (47 pages gain or lose a reader this way). Two pages are still re-keyed,
and should be: ef261 `cell.s0.x448_y384` and ef438 `cell.s0.x448_y384` had no reader at all and were
keyed by their column's own record; they now take the key of the faces that sample them. Art exported
for those two before today will be refused by the manifest gate rather than built in the old key.

**Three more things the dry run did not show, found on the other boards.**

1. **A new reader brings its obligations.** `leviathan_drawn.toml`, the committed spec of an owner
   cast, stopped building. Its one cell, ef179 `cell.s0.x576_y384`, has a multi-part reader now (GEOM
   `0xa0830` entry 1, 8bpp through CLUT (0,245): the depth and palette the cast read in game), and
   that reader's picture spans four cells, so the name-every-column gate asked a one-cell mark to
   name all four. The gate is right about the default surface. The spec is a record of a cast made on
   the surface before, so it now states `readership = "single-part"` (one inserted line and a
   comment; nothing else in the file moved) and rebuilds the staged container `8db2eefe...` byte for
   byte. `fenrir_conflict.toml` builds unchanged on the default.
2. **A reading's name is a label over a channel set, and one label moved.** The art manifest beside
   an export records the reading by name and the channel set itself. `"effective"` named
   `DISPLACED_CHANNELS` until today. The drift guard compared names, so the Leviathan art (exported
   under the old `effective`) refused under `single-part` although it is the same surface. The guard
   now lets the recorded channel set decide where the names differ. It widens in that direction only.
3. **A refusal on `single-part` says whose choice it was.** A cell only a multi-part record reads
   refuses there as `depth-unknown`, which alone reads as "nothing licenses this". The refusal now
   adds that the default reading licenses it and that the caller's reading declined the multi-part
   readers, the same line `bound` already carried for the displacement.

**The promotion, held to the draws.** `so-part` licenses a page on which bytes a face is SUBMITTED
with. The draw census (every frame of every container, every sampling fragment charged to the page
whose bytes it read) is the other witness. `screen_gates` C3 now puts each page the default has and
`single-part` lacks to it, with the split registered before the run from the class counts:

| The 85 new pages, by what the draws read of their bytes | |
|---|---:|
| read at the page's own depth, and no other | 69 |
| read at its own depth and at a second | 8 |
| read only at another depth | 0 |
| read by no draw of any roll | 8 |

The 8 read at two depths are held by the drawn-conflict gate like any other such page (C3's
existing check, that the gate fires on exactly the indexed pages read at another depth, passes with
them in the list). Two more pages changed source without changing depth: a reader states the depth
the column used to. The 8 unread pages are the plain case of BINDING-IS-NOT-A-DRAW.

**The boards that pin the default surface.** Each was re-run. Where a pin moved, every moved name
was first held to the 28 containers the order was measured on (none lay outside), and the old value
is kept beside the new one in the board.

| Board | What moved | Why |
|---|---|---|
| `screen_gates` C3 | `so-uv` pages 266 -> 353; `so-page` 23 -> 21; refused `depth-unknown` 2,265 -> 2,183 | the 85 pages, and 2 a reader re-sourced |
| `screen_gates` C4, `drawn_gates` D3 | pages behind `acknowledge_drawn_depth`: 1,668 -> 1,602 (335 -> 320 in the 66 target containers) | 66 of them are pages without the key now |
| `screen_gates` C5 | old per-cell channel 187 -> 186 pages | ef276 `cell.id9.s0.x320_y256` is a 4bpp `so-uv` page |
| `render_target_gates` R2, `drawn_gates` D4, `screen_gates` C5 | default 15bpp cells 22 -> 27 in 9 -> 12 containers, all still NEVER_VRAM; wide 87 -> 90; remedies paintable outright 2 -> 4 | ef210 (2, paintable), ef226 (2) and ef508 (1), which read the battle-ground capture |
| `scroll_blit_gates` S2, S7 | editable cells in scroll-blit containers 208 -> 237; destinations 94 in 22 -> 100 in 24; sources 88 in 21 -> 92 in 24 | new pages in those containers; the blit gates apply to them unchanged |
| `readership_gates` D1, D6 | D1 forces the movers on `single-part` (the multi-part readers do not go through `Binding.mover`); D6 pins `effective` against `bound` (45 / 65 / 128 / 78, loss 52 / 47) and `single-part` against `bound` (29 / 72 / 52 / 43, loss 55 / 54, unmoved) | the default is two rungs from `bound` now |
| `w6b3i_gates` I7, I8 | the acknowledgement ladder is driven on `bound`; I8 adjudicates `part_order.pair` by name | on the default some of the ladder's cells are plain pages |
| `u1_gates` U6, U7 | U7 reads `DISPLACED_CHANNELS` by name; U6's reach sentence | the W6b-3 (iv) counts are that scope's |
| `screen_gates` C8, C9 | the Leviathan cast is rebuilt and pre-run on `single-part` | item 1 above |

The render-target and scroll-blit counts are constants in the kit (`render_target.SURFACE_15BPP*`,
`scroll_blit.EDIT_SURFACE_CELLS` and its neighbours); they describe the default surface and were
re-derived with it. `w6b_gates`, `w6b2_gates`, `w6b2i_gates`, `w6b3_gates` and `w6q_gates` did not
move.

**What was decided, and what was not.**

| Section 10's question | Outcome |
|---|---|
| 1. Promote the order | Yes (the owner). |
| 2. At which scope | The edit scope only (the owner). Census and licensed are unmoved. |
| 3. The nine undrawn records | Left out. Not asked separately; this follows the recommendation, costs no page, and is how the table works: a record is a reader only if it was measured. |
| 4. ef130's seventh entry | Not covered by the first yes, so left open then. **Done on a second yes** ("Fix ef130's false DERIVED PRIVATE palette verdict as well?"), below. |
| 5. The constant's wording | Done, as part of 1: the sentence was false once the kit spent the order. |
| (not asked) A way to decline | Added: the `single-part` reading. It changes no default. Without it the only way back to the surface before was `bound`, which gives up the displacement too. |

**ef130's seventh entry, fixed (2026-11-29, the owner's second yes).**

- **The cut is where a binding is minted.** `reskin.attribution` no longer hands out an entry at
  index 6 or above (`reskin.SO_TABLE_ENTRIES`, whose value is `part_order.TABLE_ENTRIES`). It files it
  in `Attribution.past_table`, in the same shape, so a verdict can still name it. `so_record` is
  unchanged and returns what the record stores, which the instrument here needs. The record still
  counts toward coverage: the model's other faces draw through its other entries.
- **Every scope gets it, on purpose.** The promotion was confined to the edit scope because it spends
  the ORDER, which a reading can decline. The table's end is not a reading: an entry no part byte
  reaches is not a member of the set channel A reads either.
- **What moved in the corpus: one palette verdict.** ef130 `pal.s0.x112_y244.e16` reads
  `SHARED-UNKNOWN` (one of the container's two GEOM blocks carries no record, so nothing can be ruled
  out) where it read `DERIVED PRIVATE`. The reason says a record names the cell and binds nothing
  with it. A spec that enables that palette now has to acknowledge it. The six palettes the record's
  live entries name are still `DERIVED PRIVATE`.
- **What did not move: every texel surface.** Census, licensed, `single-part` and edit, with and
  without every acknowledgement, read the same names and verdicts on ef130. That is a fact about this
  record, not a property of the cut: entry 6 names page (576, 256) at 4bpp, and entries 0, 2 and 3
  name the same page at the same depth. A synthetic record whose seventh entry is alone on its page
  does move channel A (kit test `test_a_seven_entry_record_reads_on_every_texel_scope_as_its_first_six_entries`).
- **The other witness agrees.** The draw census (four rolls of ef130) holds a read through every
  palette the six live entries name, and none through CLUT (112, 244).
- **Pins that moved, each by one:** bindings 649 -> 648 (580 -> 579 without the direct binders) in
  `test_summon_reskin.py`; multi-part bindings 309 -> 308 in `so_order_gates` O8, which now also holds
  the entry the kit files apart to the one O3 found unreached; `w6b3_gates` G7's verdict census
  (`DERIVED PRIVATE` 148 -> 147, `SHARED-UNKNOWN` 2,395 -> 2,396, the 83's split 46 + 37 -> 45 + 37).
  G7's own walker reads what the record stores, so it now books an entry past the table apart and
  pins the palette by name. `w6b3i_gates` I2 carries the same census and its consequences (palettes
  that gained a named binder 83 -> 82, the `acknowledge_shared` release 168 -> 167, previews
  appearing 43 -> 42).
- **`w6b3i_gates` I8b, the permutation gate, is re-cut.** It shuffled every entry of every record and
  asserted no verdict moved. With the cut that is false on the one seven-entry record, and rightly:
  the table's end is an index. I8b now shuffles the six entries inside the table and asserts
  invariance there (which of the six a face takes is still not spent at that scope), and it asserts
  the other half on ef130: swap entries 5 and 6 and exactly the two palettes they name trade
  verdicts.
- **Not cast.** The verdict was wrong on the plugin's own behaviour, measured offline. Nobody has
  recoloured that palette in game to watch nothing happen.

**Still true after the promotion.** BINDING-IS-NOT-A-DRAW: the pages `so-part` hands out are `so-uv`
pages, licensed with no acknowledgement, on the evidence that a face is SUBMITTED with those bytes.
When the promotion was made nothing had been cast for it: the measurement was held to archived
logs on three containers (section 6), and no page among the 85 had been painted and looked at. One
picture has been since (section 13), and three more vehicles after it (section 14): 9 pages cast, 76
not.

## 12. Reproduce

```
py -I ../headless/sfx_host.py stage          # once: the install's plugin into the SCRATCH cache
py so_order.py run --jobs 6                  # about 25 minutes; 287 plugin runs
py so_order_logs.py                          # the archived logs
py so_order_dryrun.py                        # about 20 minutes: every container at four scopes, two joins
py so_order_gates.py                         # O0..O11
py -m pytest test_so_order.py -q
py part_cast_prerun.py --vehicles            # the cast vehicles of sections 13 and 14, and their cells
py part_cast_prerun.py --vehicle odin        # one vehicle's offline prediction (also ramuh-448, tent)
py part_cast_prerun.py --vehicle fenrir --unkeyed    # what the build says, key by key (no render)
```

A change to what the default edit surface reads moves every board and kit constant that describes
that surface, not only this rung's. After one, run them all (each is `py <board>.py`, corpus on
SCRATCH, between 2 and 30 minutes): `screen_gates`, `drawn_gates`, `render_target_gates`,
`scroll_blit_gates`, `readership_gates`, `u1_gates`, `w6b3i_gates`, `w6b3_gates`, `w6q_gates`,
`w6b_gates`, `w6b2_gates`, `w6b2i_gates`, `w4_gates` to `w7_gates`, `cast_log_check`.

Output: `C:\gd\SCRATCH\summon-format\repaint-w6b\so-order\` (`roll0\ef###\` holds each run's
primitive table and summary and the container's `report.json`; `summary.json`, `logs.json`,
`dryrun.json` beside them). Edited containers are deleted as each run ends.

## 13. The cast (2026-11-29)

The owner's third yes ("Stage an in-game cast of one new multi-part page through the harness?").
The harness made the casts and this session read the frames. The owner has not looked.

**The vehicle.** ef179 (Leviathan), GEOM `0xa0830`, entry 1 of its three-entry record `0xa0810`:
8bpp through CLUT (0,245). The picture is 256 texels wide and covers four cells, (576,256),
(576,384), (640,256) and (640,384). It is the sky dome behind Leviathan. All four are among the 85
new pages and each refuses `depth-unknown` on `single-part`. It was chosen because the bench can
cast it, the draw census reads each cell at its own depth only (2.2 to 3.3 M shown fragments a cell,
on 265 frames), and it is large on screen. `cell.s0.x576_y384` had been cast once before as a
channel-D page (`leviathan_drawn.toml`, bands); the other three had never been painted.

**The mark and the build.** `summon-reskin export-art --ef 179`, no flag, so the default reading.
Zebra on all four cells: 16-row bands of the palette's brightest and darkest opaque entries.
`leviathan_part.toml` names the four cells, as the name-every-column gate requires of a picture
that crosses a page boundary, and each row says `acknowledge_spill`. That key licenses nothing; it
is the author saying a multi-cell edit is meant. No depth key and no readership key is stated.
Build `d202e0b9...`, 63,660 bytes moved, self-check 21/21.

**Offline first** (`part_cast_prerun.py`): DIRECT. 263 of 279 frames change, 10.9 M pixels, and
every marked cell's own fragments draw the screen on both sides.

**In game.** Bench 30301, row "Stock Leviathan", two launches through the harness (`part_cast.py`):
a stock control, then the mark. 141 and 133 frames captured.

| | Stock control | Mark |
|---|---|---|
| The sky dome behind Leviathan | cloudy blue | light and dark bands from edge to edge, in every frame looked at where the dome is in view |
| Leviathan, the sea, the bubbles, the rings, the HUD | stock | stock |
| Probe log, each of the four cells | 8bpp through CLUT (0,245), frames 131 to 410, no other depth | the same |
| Probe log, the mesh | one key, whose bound covers all four cells | the same key |
| Probe log held to the model's own faces (`so_order_logs.py`) | 556 rows: the entry's own part fits 556, another part 0 | 553 rows: 553 and 0 |

The frames looked at are a sheet of 24 spread over the mark cast (the dome is in view in 21 of them,
banded in all 21), eight pairs matched by time against the control, and two pairs at larger size. The
two band colours are the ones the offline pre-run renders, and none of those frames shows a patch of
stock sky left on the dome. The other captured frames were not read one by one.

**What each witness can and cannot say.**

- The frames say the repainted bytes reach the screen, over the whole picture. They do not test the
  depth: rows survive a depth change, so a page read at another depth would still show bands (in
  other colours). The depth and the palette are the probe log's.
- The log's rows are bounds of a mesh, and one mesh covers all four cells, so no row lies inside
  one cell. What it settles is the other direction: nothing the game drew reaches any of the four
  cells at another depth.
- All four cells carry the same mark, so the frames do not show which band came from which cell.
  `part_cast_prerun.py --only <cell>` gives that offline; it was not cast.
- The bands were read by eye, from the sheets. No gate holds the picture.

**The install.** A hash manifest of `FF9CustomMap` and `Memoria.ini` was taken before the bench was
deployed (2,537 files). After the casts the container override was reverted through its ledger
(deleted: there was none before) and the bench through `revert_deploy_30301.py`: 0 files gone, 0
new, 0 changed. The harness closed the game both times and no arm file is left. The game-root
`sfxmeshprobe.log` it replaced had already been archived.

**Evidence** (SCRATCH): `repaint-w6b\leviathan-part\` holds the export, the pre-run, the staging
roots and `casts\2026-11-29\{stock,mark}\` (frames, three contact sheets, the verdict JSONs). Logs:
`repaint-w6b\capture-logs\sfxmeshprobe.so-part-{stock,mark}.2026-11-29.log`.

**Gates.** `so_order_gates` O10 re-derives the cast offline: the spec builds the cast container on
the default reading with no key but the spill statement, on four cells that refuse on
`single-part`; the pre-run says DIRECT; both logs hold. Two pins moved because two logs joined the
archive, and both are counts of the same thing: O7 (6 casts and 999 rows to 8 and 2,108) and
`screen_gates` C10 (18 logs, 43 casts, 620 reads to 20, 45, 662; 0 missing before and after).

**Limits.** One picture of one effect. 81 of the 85 new pages are uncast, and the 8 the draw census
never reads would be the ones to distrust first. (Section 14 takes both up.)

**Noticed while staging, not fixed.**

- `summon-reskin deploy --dry-run` writes a ledger revert script into the staging root that points
  at the dry-run folder. I did not test whether a real deploy from the same root replaces it; I
  deployed from a fresh root (`stage-live`) and read the ledger back before casting.
- The export scaffold's reader line says `GEOM 0xa0830` without the entry, and it does not write
  an `acknowledge_spill` line on the rows of a picture that spills; the build's refusal names it.

## 14. Three more casts, and two that were not made (2026-11-29)

Section 13 was one picture of one effect. This section widens it: which of the 24 containers the bench
can reach, three more vehicles chosen for what they could get wrong, and what the kit says about the
two kinds of page section 11 flagged (read at two depths; never read). The harness made the casts and
this session read the frames. **The owner has not looked.** Every prediction below was committed
(`777a7fbe`) before the first launch.

### 14.1 The 24 containers, and what bench 30301 can cast

The effect names are the stock sequences' own (`LoadSFX: SFX=...`). "Live" means the effect's stock
player sequence asks for the camera, so the game plays it on the path the probe logs meshes on; any
other effect is pre-recorded at this install's Battle Speed 5, and its frames show but its log holds
`PRIM` rows only (no page, no CLUT).

| | Containers | New pages |
|---|---|---:|
| A bench row existed, live | ef179 Leviathan (6), ef226 Fenrir, wind (2), ef424 Odin, short (2) | 10 |
| A bench row existed, pre-recorded | ef130 Magic Hammer (5) | 5 |
| Row added here, live | ef186 Ramuh (8) | 8 |
| Row added here, pre-recorded | ef290 Tent (2) | 2 |
| A row would cast it, live (summons; not added) | ef184 Atomos (2), ef210 Fenrir, earth (10), ef276 Ifrit (3), ef415 Ramuh, short (6), ef508 Fenrir, earth, short (3) | 24 |
| A row would play it, pre-recorded (not added, not tried) | ef058 Earthquake (1), ef094 Death (2), ef154 LV5 Death (2), ef155 Lava Gun (3), ef237 Roulette (2), ef296 Dragon Breath (2), ef300 Earthquake, strong (1), ef387 Cherry Blossom (2), ef490 Dragon's Crest (2) | 17 |
| Not from this bench | ef431, ef432, ef438, ef439: the death scenes of Valia Pira, Ozma, the Silver Dragon and the Nova Dragon (6, 4, 3, 6) | 19 |

The last row is a judgement, not a measurement: those four effects are a boss dying, and the bench
has a Goblin or a Fang and a cloned caster. A row would start the effect; whether it then draws what
the boss's own death draws was not tried. The nine pre-recorded effects in the row above could be given
mesh rows the way ef294 was (`open_container_cast.py`: a private folder holding the stock sequence with
the camera asked for); several are enemy attacks and none was tried. Two rows were added to
`rung8.field.toml`, "Stock Ramuh" (id 209) and "Stock Tent" (id 210), after the last row so no id
moved.

### 14.2 What was picked, and why

| Vehicle | What it could get wrong |
|---|---|
| ef424 GEOM `0x2f9bc` entry 1, cells (704,256) + (704,384) | A second container, a two-entry record (Leviathan's has three). Entry 1's faces are the spear's head and entry 0's its shaft, so the frames can show the mark on one part and not the other. |
| ef186 GEOM `0x2cdb4` entry 0, cell (448,384) | The first cast of a reader that takes a NON-ZERO second pair. Both entries name tpage (448,256); entry 0's pair is (0,128), so the cell the kit hands out is the one below the tpage's own. With the other entry's pair the faces would read (448,256) and the mark would show nothing. |
| ef290 GEOM `0x11044` entries 0 and 1, cells (448,256) + (448,384) | Two of the eight pages no draw reads, and the only two of the eight that no gate holds (14.6). The two headless witnesses disagree about them (14.5). |

### 14.3 Odin's spear (ef424): as predicted

**Predicted** (`part_cast_prerun.py --vehicle odin`, build `47b33e20`): DIRECT, 44 of 47 frames change
(f43-89, 33,640 pixels); the spear's head banded, its shaft stock. The build asks for no key at all:
the two cells are one above the other in one column, and the spill statement is about columns.

**In game**, row "Stock Odin Short": stock control (37 frames over 11.0 s), then the mark (43 over
12.3 s); 4 of 4 harness checks each.

| | Stock control | Mark |
|---|---|---|
| The spear's head (blade, hub, crossguard) | dark red | black and white bands |
| Its shaft | red, with chevrons | the same |
| The burst, the rocks, the smoke, the HUD | stock | stock |
| Probe log, cell (704,256) | 8bpp through CLUT (0,247), f44-89, no other depth | the same |
| Probe log, cell (704,384) | the same, f43-89 | the same, f42-89 |
| Rows held to the model's faces (`so_order_logs.py`) | 84: the entry's own part fits 84, the other part 0 | 84: 84 and 0 |
| Game bound = the headless run's, per key and frame | 84 of 84, count too | 84 of 84, count too |

The spear is in view on eight mark frames (016 to 023, 4.9 to 6.9 s) and its head is banded on all
eight; each was read at larger size, four of them beside a stock frame of the same moment. One thing
off the prediction by a frame: the mark cast's log has a row on f42, and the census window starts at
f43.

### 14.4 Ramuh (ef186): the mark shows, and the box test is blind on its record

**Predicted** (`--vehicle ramuh-448`, build `bbf48a7d`): DIRECT, 23 of 23 frames change (f233-255,
790,456 pixels): the wall of light round the staff banded. No key.

**In game**, row "Stock Ramuh": stock (104 frames over 28.6 s), then the mark (104 over 27.8 s); 4 of 4
checks each.

| | Stock control | Mark |
|---|---|---|
| The wall of light round the staff | blue, flame-edged | light and dark bands, on the four frames it is in view (067 to 070, 17.8 to 18.6 s) |
| The staff, the green dome, the bolts, Ramuh, the HUD | stock | stock |
| Probe log, cell (448,384) | 8bpp through CLUT (0,244), bound INSIDE the cell on f232-255, no other depth | the same |
| Probe log, cell (448,256), the other entry's | 8bpp through CLUT (0,245), inside on f233-255 | the same |

So the draws made with entry 0's CLUT read the cell entry 0's pair points at, and the draws made with
entry 1's CLUT read the tpage's own cell. The census has (448,384) read on 23 frames, f233-255; the game
has 24, from f232, in both casts.

**A miss of the instrument, on the vehicle's own record.** `so_order_logs.py` scores a row only where
the entry's page and CLUT are drawn with by nothing else, and holds it to the faces of each part. On
record `0x2cd9c`:

- entry 0's pair is NOT isolated (other models draw with tpage (448,256) and CLUT (0,244) too), so the
  painted entry's rows are not scored at all;
- entry 1's rows are scored, 23 in each cast, and the faces of BOTH parts fit all 23. The two parts'
  faces fill the same stored rectangle (u 0-127, v 1-127), so a box cannot tell them apart.

I picked this record for its two CLUTs and had not checked either point before the cast. What the log
can still say about it is a count. 72 faces carry part byte 0 and 64 carry part byte 1:

| Rows drawn with | whose bound lies inside | Stock cast | Mark cast | Primitives a row | v bound |
|---|---|---:|---:|---|---|
| entry 0's pair | (448,384) | 81 | 81 | 72, every row | 129-255: the stored 1-127, plus 128 |
| entry 1's pair | (448,256) | 76 | 77 | 62 to 64 | 1-127 |

No row inside (448,384) holds 64 primitives. That is the part-0 faces drawn with entry 0 and moved by
pair 0, read off the game's own rows; it is a count, on one record, and it is the only thing here that
separates the parts. On the two other records of this container that the box test can score
(`0x2b838`, `0x8d6f8`) the entry's own part fits every row and the other part none (256 rows in the
stock cast, 260 in the mark).

With these logs in the archive the folder-wide box test reads 2,838 rows over 12 casts of 4 containers:
the entry's own part fits all 2,838, another part fits 46, and all 46 belong to that one record.

### 14.5 The Tent (ef290): nothing, as the draw census said, and why

**Predicted.** The two headless witnesses disagree. The draw census (the raster port, which is what
section 11 quotes and what the kit's tables hold) reads neither cell on any of four rolls, and draws no
fragment of this container at all: every headless frame of ef290 is black. The primitive census (the
plugin's own stream) holds 11,520 primitives of this model on f43-122 sampling exactly these two cells,
flagged on screen. The registered prediction is the draw census's: NOTHING
(`--vehicle tent`, build `24f86823`: 0 of 141 frames change). No key.

**In game**, row "Stock Tent": stock (40 frames over 11.0 s), then the mark (39 over 10.5 s); 4 of 4
each. The effect's own sequence plays it pre-recorded, so the log holds `PRIM` rows and no mesh row.

| | Stock control | Mark |
|---|---|---|
| A tent, or any banded surface | none, on any frame | none, on any frame |
| The effect otherwise | the scene dims, the camera moves in, the hit lands | the same |
| Probe log, the model's primitives | 11,520 on f43-122 | 11,520 on f43-122 |
| ...first vertex inside the 320x240 frame | 0 | 0 |
| ...first vertex above its top edge | 11,520 (y from -282 to -58) | 11,520 (y from -250 to -38) |

The frame test was held to casts whose effect is on screen: the same test finds 89.3% of the
primitives of Odin's mark cast inside the frame and 66.3% of Ramuh's. Of the Tent's whole effect,
model and particles together, it finds 0 of 15,963 (stock) and 4 of 16,829 (mark). A `PRIM` row
carries a primitive's first vertex only, so "above the frame" is said of that vertex.

**A hit, and what it does not mean.** Both witnesses were right about what they measure. The plugin
does draw the model, with the primitives and on the frames the primitive census holds; in this cast
every one of them starts above the top of the frame, so no fragment reaches the screen and the paint
shows nothing. That is a fact about where this cast puts the tent (a command row aimed at one enemy,
under this battle's camera), not about the bytes. A cast that puts the tent in frame would read these
two pages, and nothing here tried one: the item used on the party, as the game uses it, was not cast.
"No draw reads it" in the kit's tables means no draw on the headless stage; here the stage and the
bench agree.

### 14.6 The eight pages no draw reads: what the kit does with each

Re-derived by building a zebra on each through the kit and stating a key only after the build refused
naming it (`part_cast_prerun.py --unkeyed`; ef508 by a hand-built spec, below).

| Page | Depth | What an edit meets |
|---|---|---|
| ef186 `cell.s0.x640_y384` | 8bpp | refused: SCROLL-BLIT DESTINATION. Its reader's faces sample only rows the program's own blit rewrites every frame from (640,256); the refusal names that source as the cell to paint. Builds with that one key. |
| ef210 `cell.id9.s0.x768_y256`, `cell.s0.x704_y256` | 15bpp | the spill statement, then refused: RENDER TARGET (the 15bpp read samples the captured battle scene, never VRAM). Builds with that key. |
| ef226 `cell.id9.s0.x768_y384`, `cell.id9.s0.x832_y384` | 15bpp | the spill statement, then SCROLL-BLIT DESTINATION, then RENDER TARGET: three keys. Also not exported on the default art lane (`direct15` only). |
| ef508 `cell.s0.x640_y256` | 15bpp | cannot be built: its reader's picture also covers `cell.s0.x576_y256`, which the kit refuses as array-dual-depth, so the name-every-column gate cannot be satisfied. |
| ef290 `cell.s0.x448_y256`, `cell.s0.x448_y384` | 8bpp | **nothing.** The build asks for no key. The plan does say it, in two of its 104 lines: "CHANNEL D here: 0 page(s) whose bytes the effect's draws read", and the dead-pad line's "the headless draw census saw no draw read this page". |

Six of the eight are held by a gate that names the reason. The two that are not are the two cast in
14.5. Fenrir's pair (ef226) was on the bench and was not cast: with three keys stated, a cast would
have tested those gates, which have their own cast records, and not this licence.

### 14.7 A page read at two depths: what the kit does, and why it was not cast

ef179 `cell.id9.s0.x832_y384`, 8bpp, read by GEOM `0xae1c4` entries 0 and 1 through second pair
(0,128). A zebra on it is refused at build, by name:

> DRAWN AT ANOTHER DEPTH ... this page is 8bpp (so-uv) and the headless draw census saw this cell READ
> at 4bpp (10558597 fragment(s) on the screen over 43 frame(s) ... through CLUT x128_y244) AND 8bpp
> (3479 fragment(s) on the screen over 4 frame(s) ... through CLUT x0_y249).

It builds with `acknowledge_drawn_conflict`. It was not cast, for three reasons. The new reader's own
read is four frames long, about an eighth of a second, and the harness captures a frame about every
quarter second. What a paint would put on screen is overwhelmingly the 4bpp picture, which is the
drawn-conflict gate's premise and was cast on Fenrir (`fenrir_conflict.toml`). And the game has
already answered the part that is this licence's: in all three archived casts of ef179 (the channel-D
cast, and section 13's stock and mark) the probe log has a mesh inside that cell at 4bpp through CLUT
(128,244) on f196-238 and another at 8bpp through CLUT (0,249) on f382-385. Both reads are there, on
the census's frames, and the 8bpp one is the reader's.

Of the other seven pages read at two depths, two refuse outright as same-bytes-two-depths (ef179
`cell.s0.x512_y256`, ef415 `cell.id9.s0.x832_y256`) and five carry the drawn-conflict flag (ef184
`cell.s0.x576_y256`, ef210 `cell.id9.s0.x320_y256` and `x320_y384`, ef276 `cell.id9.s0.x320_y256`,
ef300 `cell.s0.x704_y256`). Only the one above was put through a build.

### 14.8 Where the 85 stand

| What the draws read of the page | Pages | Cast | Outcome |
|---|---:|---:|---|
| at its own depth, and no other | 69 | 7 | the paint shows where predicted (Leviathan 4, Odin 2, Ramuh 1) |
| at its own depth and a second | 8 | 0 | 2 refuse outright, 6 are held by the drawn-conflict gate; one checked against archived logs |
| never | 8 | 2 | the paint shows nothing (the Tent); the other 6 are held by a gate, one of them unbuildable |
| **all** | **85** | **9** | **76 uncast** |

### 14.9 What I looked at, and what I did not

- **Frames, by eye.** Odin: a sheet of the 17 mark frames from 3.2 to 7.8 s over their stock partners,
  four pairs at full size, and four more mark frames at half size. Ramuh: all 104 mark frames at small size on one sheet, the eight from
  17.3 to 19.2 s over their stock partners, three pairs at larger size. Tent: sixteen stock frames
  (every other one of 004 to 034), stock 019 to 034 and mark 016 to 034 at half size, and both casts
  from 2.1 to 9.6 s at quarter size. Nothing else was read frame by frame. No gate holds a picture.
- **Stock and mark are separate launches.** They are paired by seconds since the command, and the two
  casts of a pair run up to 1.3 s apart (who acts first is the battle's), so a pair is the same moment
  only roughly. The Tent's two casts met different enemies.
- **Bands do not test depth.** As in section 13, the depth and the CLUT are the log's.
- **Entry 1 of Ramuh's model was not painted**, so no frame shows the two entries apart; the count in
  14.4 is the only per-part evidence on that record.
- **Whether a repaint looks right is the owner's.** The frames are listed below.

### 14.10 The install, and the evidence

A hash manifest of `FF9CustomMap` and `Memoria.ini` was taken before the bench deploy
(`install_manifest.py take`: 2,536 files). Each mark was deployed from a fresh staging root with no dry
run in it, its ledger's destination read back, and reverted through that ledger before the next
vehicle; the bench was reverted through `revert_deploy_30301.py`. `install_manifest.py check`: 0 gone,
0 new, 0 changed. The harness closed the game after each of the six launches; no arm file and no
`SpecialEffects` override are left, and 30301 is unregistered. The game-root `sfxmeshprobe.log` is the
Tent mark cast's, archived.

Evidence (SCRATCH `repaint-w6b\so-part-casts\`):

| | |
|---|---|
| `<vehicle>\prerun-all\` | the offline prediction: `prerun.json`, `sheet.png` (`odin`, `ramuh-448`, `tent`) |
| `<vehicle>\prerun-all-unkeyed\unkeyed.json` | what the build said, key by key (also `fenrir`, `fenrir-earth`, `ramuh-640`, `leviathan-id9`) |
| `<vehicle>\casts\2026-11-29\stock\`, `mark\` | the frames, their times, the run's report and probe log |
| `odin\casts\2026-11-29\` | `sheet-stock-over-mark-effect.png`, `pairs-stock-left-mark-right.png`, `mark-016-020-022-023.png` |
| `ramuh-448\casts\2026-11-29\` | `sheet-mark.png`, `sheet-stock-over-mark-window.png`, `pairs-stock-left-mark-right.png` |
| `tent\casts\2026-11-29\` | `sheet-stock-16.png`, `sheet-stock-019-034.png`, `sheet-mark-effect-large.png`, `sheet-stock-over-mark-effect.png` |
| `install-before.json` | the manifest |
| `..\capture-logs\sfxmeshprobe.so-part-{odin,ramuh-448,tent}-{stock,mark}.2026-11-29.log` | the six logs |

**Gates.** `so_order_gates` O11 re-derives all of this offline: the three specs build the containers
that were cast with no key, on cells that refuse on `single-part`; the pre-runs say what was
registered; the logs hold (14.3 to 14.5, the count of 14.4 and the Tent's off-frame primitives
included); the two-depth page refuses and the archived logs show both reads; the eight never-read
pages and the keys each asked for. Pins that moved because six logs joined the archive: O7 (8 casts and
2,108 rows to 12 and 2,838; it now pins the 46 rows another part also fits and requires every one of
them to be in a record whose parts fill the same rectangle) and `screen_gates` C10 (20 logs, 45 casts,
662 reads to 24, 49, 712; 0 missing before and after; the Tent's two logs hold no mesh row and are not
in those counts).

**Tools.** `part_cast_prerun.py` takes a vehicle and states a key only after the build refused naming
it. `part_cast.py` takes its vehicle from `PART_CAST`. New: `install_manifest.py`,
`part_cast_sheets.py`, and the specs `odin_part.toml`, `ramuh_part.toml`, `tent_part.toml`.

**Noticed, not fixed.**

- `summon-reskin export-art` prints "0 page(s) exported" for a container with no creature package
  (ef424, ef290) although it wrote every scenery cell: the line counts creature parts only.
- The primitive census's `on_screen` figure counts all 11,520 of the Tent's primitives. In the game
  every one starts above the frame. It is not a visibility test and should not be read as one.
