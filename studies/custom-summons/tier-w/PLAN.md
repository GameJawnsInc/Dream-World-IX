# TIER W — EDIT A STOCK SUMMON IN PLACE

> **The strategy line this executes** (custom-summons memory): *"the cheap half of TIER W
> (writer/script/reskin + camera, makes stock summons editable in place)"*. TIER R made the cinematics
> **readable**; this tier makes them **editable** — Bahamut rescored, not replaced.

**WHAT TIER R HANDED US** (`../tier-r/`, all three rungs ★):

- **The camera is NOT in the program.** It is played by the SEQUENCE — op `0x29 PLAY_CAMERA` (ef227:
  shots 6/16/47), reading camera sub-files out of the id-2 archive. The effect program cannot reach
  them (id-2/id-5 are never mapped into the id-3 address space). **So a rescore is `.seq` + camera-data
  work, in a layer whose codec we already own** (`ff9mapkit/ff9mapkit/battle/camera_codec.py` — parse /
  serialize / splice / author, shipped for battle cameras).
- **THE TWO-CLOCKS LAW.** Camera cuts land 1–2 frames after program phase boundaries (H → 256 @f58 vs
  phase @f57; → 415 @f153 vs @f152; → 512 @f302 vs @f300). The shots and the phases are **two clocks the
  original author kept aligned by construction.** Change one clock's TIMING and the cut drifts off the
  beat. → this splits the tier's rungs (content vs timing, below).
- **The phase spine is recovered and validated** — `summon-inspect` gives frame→phase→code for ef227 and
  33 other switch-driven effects, with 15/15 capture agreement.
- **One deliberately unsettled question**, R3 §4a: does `op 146` **write** the projection registers or
  only **read** them? (`hle_ops.json`'s `touches` does not distinguish.) Non-gating while READING;
  **gating before the first camera WRITE** — settle it with the named s53 probe row at W2, not before.

---

## The ladder

| Rung | Deliverable | Gate (falsifiable) |
|---|---|---|
| **W1** | **THE READ-OUT** — `summon-camera read <ef>`: which shots the sequence plays, each shot decoded to human terms (keyframes, pose, projection distance, durations), on ONE timeline against R3's program phases | **BYTE-EXACT ROUND-TRIP on every stock summon camera in the corpus** (decode → re-encode == original bytes). **This gate IS the camera recon**: it either proves FORMAT's "same format as the battle camera" claim with an artifact, or names exactly how the summon camera differs |
| **W2** | **THE CONTENT RESCORE** — reframe a real summon's shot (pose / aim / projection distance) with **durations UNCHANGED**, so the two clocks stay aligned and no program byte moves | the op-146 read-vs-write probe row settled FIRST; then a deployed, **cast** proof: the camera looks different, the beats land where they always did, stock data reverts clean |
| **W3** | **THE TIMING RESCORE** — durations change, so the program's phase thresholds must move WITH them (R3 recovered exactly where those constants live) | the retimed cast holds phase↔cut alignment; a deliberate mis-retime is shown to drift (the law demonstrated, not just asserted) |
| **W4** | **THE RESKIN** — retexture a stock creature in place | a cast showing our texture on the stock cinematic, stock bytes untouched |
| **W5** | **THE GENERALISATION** — the W tools take ANY stock summon (scaffold verbs, derivation-first, named refusals: texanim / multi-writer / dual-depth / dynamic-op / half-patch / headroom) | offline: 372/372 corpus sweeps + ef227 byte-compat pinned in gates; in-game: a SECOND summon's cast on each lever — Phoenix ef211 (scenery + camera) and Madeen ef251 (creature) |
| **W6a** | **THE TEXEL REPAINT** — lever #2: rewrite a stock creature page's **indices**, so shape / edge / silhouette become editable at all (a recolour is a colour function and structurally cannot). `summon-reskin export-art` + `[[reskin.texel]]`, indexed lane, creature pages only; every other texel class REFUSES by name (W6b) | offline: the indexed round trip byte-identical **93/93** stock pages, the composed artifact's changed-byte set proven = the CLUT set ∪ the texel set with the two **disjoint**, the three cast-proven CLUT shas unmoved; in-game: a hard-edged brand on ef227's wing membrane that no palette map could produce |
| **W6b-1** | **THE SCENERY TEXEL LANE** — the other 2,572 page-cells: a per-VRAM-cell page map keyed `(writer, x, y)` (the rect key cannot name the lower half of an `h=256` rect at all), the 4bpp nibble pack and the 15bpp direct codec beside the 8bpp one, and four remedies where W6a had four flat refusals — co-transform (name every writer), name-every-column (name every cell a spilling model reads), the display-palette rule, and the program-VRAM DIRECTION law. 93 % of the surface still refuses, BY NAME | offline: 8bpp **and** 4bpp byte-identical on all 2,648 cell-writer records, 15bpp identical over all **65,536** halfwords exhaustively, the nibble order re-proved with a within-row-invariant control (**36/36 with signal**, 8bpp control 93/93), the id-0 rect-table gate proven non-vacuous by a synthetic perturbation, and the kit's program-VRAM lists **re-walked from 385 id-3 images** and compared; in-game: a hard-edged ring with three radial spokes on ef211's full-screen fire field, with the fire bird itself UNCHANGED as the control |
| **W7** | **THE TEXANIM READ** — read the id-5 model image's texture-animation table, the one hazard W5 could only refuse, and replace the refusal with whatever the bytes actually license. New kit module `summons/texanim.py` (a READER; no writer, R2), both lanes' gates rewritten, one new hard rule minted | offline: `encode(parse(region))` byte-identical on every armed region + `parse` never raises across all 372 containers; the §4.1 lift matrix executed on the five REAL packages (build or refuse, each with its stated message class); the co-transform refusal naming the untouched sibling rects; and **THE REGION INVARIANT** — `firstBlock`, `min(motionOffsets)` and every region byte unchanged after a real reskin AND repaint on all five, with the check proven non-vacuous; in-game: ★ THE ONE-FRAME VERDICT — cast Shiva (ef038, the only effect that arms op 12), one captured frame, magenta creature ⇒ the lift is correct |

**Done = "editable in place":** a stock summon can be re-framed, re-timed, and re-skinned from our own
declarative surface, with the stock install revertible at every step. **W6a adds the second reskin
lever**: not only *what colour* a texel is, but *which texel it is* — the first lever in this tier that
can change a silhouette.

---

## Hard rules for this tier

- **Never modify stock game data in place.** Everything ships as mod-folder overrides through the
  existing deploy lanes, with a revert script — the summons deploy engine's `_Ledger` posture.
- **READ rungs touch nothing.** W1 is offline and read-only: no deploy, no install writes.
- **Provenance unchanged** (the FORMAT/TIER-R posture): tools, tests, reports, and *our own* authored
  camera data are committable; **decoded stock camera dumps and listings are SCRATCH-only**
  (`C:\gd\SCRATCH\summon-format\`). Zero SE bytes in the repo.
- **The two-clocks law is a gate, not a note** — any rung that changes timing must show both clocks.

## ★ THE EFFECT-OWNED SCENERY LAW — what W2's cast actually minted (2026-07-25)

> ⚠ **A FIRST READING OF THIS CAST WAS WRONG AND IS RETRACTED.** It called the folding surface the
> *battle background* and concluded the envelope was per-battle-location. **The owner falsified it with
> a one-cast experiment: he cast the same summon in ICE CAVERN and the ground was NOT SNOWY — it was the
> same satellite-view terrain.** The surface is not the arena. Kept visible because the wrong version
> pointed the tier at the wrong ceiling.

**What the cast really showed.** Bahamut's cinematic **ships its own scenery** — an authored ground
plane that travels with the effect and displaces the arena during the aerial beats. (The real battle
background *does* show at other points in the same cutscene; the two alternate.) Widening the entrance
shot revealed that ground's edges and seams, because it is finite geometry modelled to look right from
the shot it was authored for.

**Confirmed in the container, offline:** ef227's chunk 0 carries, beyond `SUMMON_MODEL` (Bahamut
himself, 156 KB), a `MARK_6` (26 KB) and two `MARK_7` (70 KB) geometry resources plus two VRAM texture
pages — the FORMAT round's "32 eff slots = the effect's beams and props." R3's phase table shows the
entrance phase we rescored (`c0` state 0, f57–126) **draws effect models**, and other phases do not.
So: effect-owned geometry, drawn on a schedule we can already read.

> ⚠ **CORRECTION 2026-07-26 (W4 recon, `w4-recon/A2-ATTRIBUTION.md` §8) — the resource attribution above
> is WRONG about `MARK_7`.** Both `MARK_7` payloads (`0x090800` and `0x099800`) open with the ASCII tag
> `AKAO` and contain **zero** `GEOM` blocks; the corpus-wide `GEOM` census (FORMAT §2.3) also lists no
> id-7 blocks anywhere. `MARK_7` is **AKAO audio, not geometry.** The effect's own scenery actually lives
> in **`MARK_6` (6 models: sky gradient shell + cloud sheet + cloud bands A/B, 26 KB) and the two id-2
> sub-file archives** (2 models in chunk 0's archive — the aerial ground plane + the water/ice sheet —
> plus 7 in chunk 1's, including the fire column and the impact/energy rings; 11 textured effect models
> total, per A2 §3.2). **The law itself stands** — the scenery is still effect-owned, self-contained, and
> drawn on the schedule R3's phase table already read — **only the byte-level resource attribution was
> wrong.** Left visible rather than silently fixed, per this tier's own house rule: a wrong reading stays
> on the record so a later reader does not re-cite it. (Note: `W2-RESCORE.md`'s own retracted-finding
> section at the bottom of that report repeats the same `MARK_7`-is-geometry mistake, inherited from this
> paragraph before it was corrected — not re-edited there, since W2-RESCORE.md is a closed, cast-verified
> report and this correction lives at its source.)

**THE LAW:** *a summon's cinematic is a self-contained set — creature, props, AND scenery — authored to
look right from its own camera. Rescoring the camera without regard for that set will show the set's
edges.* The constraint is **per-SUMMON and lives INSIDE the container**, not per-battle-location.

**Why this expands the tier rather than capping it.** The folding surface is not the game's; it is
**ef227's, in a container we can now read, patch, and ship**. The scenery is in scope — the same
override path that carried four camera bytes can carry a re-authored ground. So the ceiling on
"rescore stock summons" is not FF9's arenas at all: it is only that the camera and the effect's own
scenery must be re-authored *together*.

**Practical rules (unchanged in substance, re-derived on the right cause):**
1. **Focal distance (H) is the safest lever** — it reframes without moving the eye, so it exposes less
   of the effect's own set than a pose change does.
2. **Back-and-up is the riskiest direction** — it grows the visible footprint, which is exactly what
   finds the scenery's edge. Lateral/inward stays inside the authored set.
3. **Judge each shot against the phase table** (`summon-inspect`): a phase that draws effect models is a
   phase where the set is on screen and the reframe budget is tight; a phase that draws only the
   creature is far more forgiving.
4. **W4's scope grows:** "reskin" should be read as the effect's whole set — creature *and* scenery.

## Status

- **The author's pass (2026-11-29)** — `AUTHOR-PASS.md`. One whole edit of Ramuh (ef186) made from
  the user docs alone: five palettes, three texture pages and two camera keyframes in one container,
  cast beside a stock control and reverted. 19 findings: 2 stops, 12 misleads, 5 frictions. 9 fixed
  in the kit and docs, 2 in the docs only, 1 fixed on master meanwhile, 7 left with a proposal each
  (its section 6). No kit verb retimes a summon. The owner has not looked at the frames.
  One of the seven was built on 2026-11-30 (its section 11): a camera spec composes onto the
  reskin it names (`[rescore.orthogonality] compose = true`), so a recolour, a repaint and a
  camera edit ship in one container with no hash pinned by hand. Both routes build the cast
  container (`author_pass_gates.py`); no new cast was needed.
  The rest, all but the retime, was built as one batch the same day (its section 12):
  `build --clut-only`, an art guard that accepts a painting on its own page and palette row,
  `export-art --spec`, `--brief`, a commented `hue_to` in the scaffold, `[--]` for a gate that did
  not run, `blit-fed` counted apart, recolour previews on a composed build, and "source sha256"
  on `--from` bytes. Both scaffold changes are held to all 372 stock effects
  (`scaffold_corpus_check.py`). `author_pass_gates.py` is 7/7. No cast was needed and none was made.
  The last item, a retime, was built on 2026-11-30: `ff9mapkit summon-retime` (`RETIME-KIT.md`).
- **The kit retime (2026-11-30)** — `RETIME-KIT.md`. `summon-retime` makes one phase of a stock
  cinematic longer or shorter, moving the program, the sequence, the camera's frame words and the
  text `Sequence.seq` in one build, from a spec that names a phase and a length. The kit now reads
  effect programs (the tier-R reader and W5's derivation, carried unchanged, held to the study by
  `retime_kit_parity.py`, 4/4). It is narrow: 12 of 372 effects have a readable state machine, 3
  of their 88 phases pass every byte-level check, and run on the effect engine
  (`retime_kit_headless.py`) one of those three breaks anyway. So the kit carries an engine record
  per phase: Bahamut's entrance is clean at every length run, Ark's `c3` state 4 at multiples of 8
  (a prediction, registered and then held), Bahamut's `c0` state 2 at none. The kit rebuilds the
  W3 cast container byte for byte. One new cast, the entrance at -12 from a kit build: camera and
  creature on the predicted frames, and the owner judged it good in motion (sound not judged).
- **W1 — ★ DONE** (`W1-READOUT.md`, `summon_camera.py`, `test_summon_camera.py`, `w1_gates.py`;
  5/5 gates). **THE RECON ANSWER: outcome 1 — 798/798 stock summon camera blocks across 372/372
  effects round-trip BYTE-IDENTICAL through the unmodified battle `camera_codec.py`.** The FORMAT
  claim is proven with an artifact. Three corrections fell out (`0x23 SETUP_CAMERA` names 713 of
  the 798 blocks; the id-2 directory sits AFTER the extra-sector region; the Code `frame` word
  carries flags in its top 3 bits), and the two-clocks law is now a number: the authored cut LEADS
  the beat by 1/1/0 ticks and the runtime install lags by a constant 2.
- **W2 — ★★ CAST-PROVEN 2026-07-25 ("yeah it pulled back" — the reframe landed in-game and snapped
  back to stock at the shot's own next keyframe; cast record = the CAST VERDICT section at the foot
  of `W2-RESCORE.md`, whose first finding was RETRACTED and re-owned by THE EFFECT-OWNED SCENERY LAW
  above — the folding surface is the effect's own scenery, not the arena)** (`W2-RESCORE.md`,
  `rescore.py`, `bahamut_rescore.toml`,
  `test_rescore.py`, `w2_gates.py`; 6/6 gates, 34 tests). **ef227 shot A's opening keyframe reframed
  in 4 BYTES of an 823,296-byte container** — yaw, roll and the projection distance, all in place.
  Every duration byte, every frame word, all 83 other sub-files and the whole id-2 directory are
  byte-identical, and the patched container still round-trips byte-exact through the unmodified W1
  path. The op-146 probe row is settled ahead of it (op 146 WRITES `gteOFX`/`gteOFY` but restores
  them before its single `ret`, and only READS `gteH`; 121/122 have no corpus call site) — so no
  effect program sets zoom and a rescore is a sequence/camera-data edit, as W1 assumed. Staged
  under `C:\gd\SCRATCH\summon-format\rescore-w2\`; the cast protocol was `W2-RESCORE.md` §6.
- **W3 — ★★ CAST-PROVEN 2026-07-26 ("worked as described"; both casts + revert run; live install
  verified back at W2's resting state)** (`W3-RETIME.md`, `retime.py`, `w3_program_edits.py`,
  `w3_clock_emu.py`, `bahamut_retime.toml`, `test_retime.py`, `w3_gates.py`; X0-X7 all PASS, 256
  tests, two independent from-bytes re-derivations (V1/V2) could not refute the offline proof).
  `ef227:c0` state 0 stretched 70→118 ticks (N=+48, exactly two loops of the creature's 24-frame
  float clip) and all four clocks it touches moved with it in one build: the effect program (7
  splices, 12 differing bytes — the threshold plus the two magic reciprocals that normalise the
  arrival/progress ramps to the new length), the sequence stream (1 byte, a `WAIT` delta), the
  camera's shot-A frame words (10 writes, 11 bytes, zero duration bytes touched), and the outer
  text `Sequence.seq` clock (1 `Wait:` line) that SFXRework silently substitutes for the binary's
  own sounds/fades/damage cue. A twin MIS-RETIME artifact ships the same three edits with the
  program edit omitted, byte-identical to the ALIGNED build outside those 12 bytes — the offline
  lock table (12 pairs, recovered from stock and re-timed by identity) shows ALIGNED keeping every
  authored camera-vs-phase lead and MIS-RETIME drifting by exactly N on every post-cut `c0` pair
  while all six `c1` pairs stay put, which is the two-clocks law made falsifiable rather than
  asserted. Residual risk is small and disclosed (the light column reads 38% through its ramp
  instead of 65% at the cut, by the locked policy's own design — the one place a discrete-beat
  constraint stops a ramp from being retuned in full); nothing else moves that shouldn't.
  Staged under `C:\gd\SCRATCH\summon-format\retime-w3\`; **the ALIGNED artifact + text co-retime
  are LIVE in FF9CustomMap** (deployed during verification by an errant sandbox harness, then
  byte-verified and adopted — `W3-RETIME.md` §6.1's LIVE-STATE NOTE; snapshot + revert chain
  verified intact). Cast 1 needs no deploy step; `deploy_misretime.py` swaps to the falsifier;
  `revert_summon_retime_227.py` restores W2's resting state. The cast protocol is `W3-RETIME.md`
  §6, and the rung does not close until both casts are judged.
- **W4 — ★★ CAST-PROVEN 2026-07-26 ("all good", after cast 1 minted THE HYBRID MASK law and the
  recast ran with `[SfxHybrid]` disarmed). THE TIER IS COMPLETE — 4/4: re-framed, re-timed,
  re-skinned, all in place, all revertible. Resting: the reskin LIVE, SfxHybrid disarmed.**
  (`W4-RESKIN.md`, `reskin.py`,
  `bahamut_reskin.toml`, `test_reskin.py`, `w4_gates.py`; X0–X6 + 7/7 negative refusals, 38 new tests
  / 294 tier-wide). **THE WHOLE-SET CLUT RECOLOUR of ef227 — creature AND the effect's own scenery,
  lever #1 (CLUT recolour) only, no texel moved.** 4,832 of 823,296 bytes changed (0.587 %, a 2×
  margin under A2's 8,192-byte whole-set ceiling), all inside four header-derived spans, all palette
  data — 0 geometry/UV/program/sequence/camera bytes touched, proven by rebuilding W2's rescore and
  W3's retime from their own specs and intersecting the changed-offset sets (both empty). One hue for
  the creature's six pages (+182°, settled by sweep so the shared hide material does not fracture
  across pages) turns Bahamut spectral-mist-green with cold silver-blue plating; the scenery (sky
  dome, aerial ground, fire column, energy rings) recolours independently into a matching deep-teal /
  ghost-blue key, licensed by A2's proof the creature and scenery share no page, no CLUT, not one VRAM
  halfword. `scenery.cloud_bands` is measured pure greyscale (S=0.00) and reports 0 changed bytes,
  declared ON anyway so the gap is stated rather than hidden. STP population, the 234 transparent
  entries and every `0x0000` cutout held identical stock-vs-patched on all 13 palettes; a B3 finding
  (a channel-clamp counter that could never fire) was fixed into a real HSV blow-out gate, worst
  target 4.7 % against its 10 % refusal ceiling, artifact bit-identical before/after the fix. Lever #2
  (texel repaint) is explicitly DEFERRED — A2's dual-depth VRAM pack and time-shared upload columns are
  named repaint hazards a palette edit is structurally immune to — and the texanim generalisation gate
  (A1: `ef038`/`ef177`/`ef493-495` carry a nonzero texanim region ef227 does not) does not gate this
  rung but must gate any future one past ef227. Staged under `C:\gd\SCRATCH\summon-format\reskin-w4\`
  (13 previews reviewed offline); the cast protocol is `W4-RESKIN.md` §6, and the rung does not close
  until the cast is judged.
- **W5 — ★★ CAST-PROVEN AND CLOSED, 3/3 levers on SECOND summons** (creature = Madeen ef251, scenery
  = Phoenix ef211 v2, camera = Phoenix H-pull; the closing record is this bullet's own ⛳ block below,
  which this header contradicted until 2026-08-01) (`W5-GENERALIZE.md`, `retime_derive.py`, `w_survey.py`,
  `w5_gates.py`, `phoenix_reskin.toml`/`phoenix_rescore.toml`/`madeen_reskin.toml`; commit
  `b3ebdbf8`; suite 358/0/1 single-process, gates 5/5·8/8·8/8·8/8·9/9; every headline claim
  adversarially re-derived from bytes). The three levers generalise with named refusals: reskin
  refuses texanim (ef038/177/493-495 creature scope, unconditionally), multi-writer-unless-all-named
  (ef381), dual-depth (ef447), zero-headroom blow-outs; camera refuses undisclosed dynamic ops
  (324/372 effects carry one — ef227 was the outlier); retime's writer refuses unresolved peer-lui
  (THE HALF-PATCH TRAP), non-derivable dividends, and anything failing the N=0 stock-identity gate —
  its READER (`report --corpus`: lock tables + pairing quality + per-boundary derivability, 45/88)
  ships; its writer deliberately stays uncast. NEW LAWS: THE SATURATED-RAMP / TWO-LOBE LAW (hue
  headroom shrinks with creature saturation; the refusal trough sits on the stock hue's complement —
  Phoenix/Rebirth-Flame alone can reach NO cold hue, so ef211 ships GLACIAL FRONTIER scenery-only and
  **Madeen ef251 carries the creature-lever proof**, GLACIAL MADEEN +160°, rho 0.9156). Bench rows
  Stock Phoenix **198** / Stock Madeen **199** on STEINIV's Rune menu (Spark would renumber the live
  Iron Edge 197). Cast protocol = `W5-GENERALIZE.md` §5 (one relaunch, three judgments); the rung
  does not close until the casts are judged.
  **CAST RESULTS so far (2026-07-26): Madeen ★ PROVEN ("madeen looked glacial") — the CREATURE
  lever generalises in-game, second witness after ef227. Phoenix cast A read STOCK — the scenery
  recolor did not visibly land, the first-ever cast of a PURE id-0-palette recolor (W4's ef227 cast
  bundled creature+scenery, so the scenery half was never proven in isolation and is now also in
  question). Offline discriminators run: the 5 so-bound cells were exactly the recolored ones; ef211's
  program does NO VRAM re-upload (one StoreImage = a read; 0 LoadImage/MoveImage; ef227/ef251 have
  none); one bound model has neutral (128,128,128) prim colors. THE MAGENTA PROBE is LIVE on ef211
  (sha f625ea32…, all 315 live entries of the five bound palettes → pure magenta, STP/cutouts
  preserved; `reskin-w5/ef211/probe-magenta/`): any magenta in the next Stock Phoenix cast ⇒ upload
  path works, the glacial key was perceptually swamped (prim modulation — L17 was only ever proven
  for the CREATURE path); still stock ⇒ the id-0 scenery-palette path is DEAD at runtime — a
  structural finding that re-opens W4's scenery attribution. Cast B (camera) deliberately held
  until this resolves.**
  **PROBE VERDICT ("magenta showed up in the flames") — THE UPLOAD PATH IS LIVE.** The id-0
  scenery-palette path works at runtime (W4's ef227 scenery mechanism re-grounded); cast A's miss
  was COMPOSITIONAL — the v1 key was blue-leaning AND desaturated (×0.85) into additive compositing
  where stock flame cores wash to white. **THE ADDITIVE-COMPOSITING COROLLARY: for VFX textures the
  in-game read keeps the channel the blend favours — pick hues that keep R on warm effects, and
  never LOWER saturation on an already-max-sat ramp (v2's ×1.25 attempt clipped 100% of entries and
  the blow-out gate refused — stock fire IS max-sat; the lawful punch is hue at sat 1.0).**
  GLACIAL v2 deployed (hue_to 280, saturation 1.00 on the two vivid bound cells; container sha
  4daab8ad…); combined-v2 (reskin+rescore, 17b6dcb6…) staged for cast B.
  **v2 RECAST ★ PROVEN ("stock phoenix has magenta/violet") — THE SCENERY LEVER IS CAST-PROVEN on
  a second summon.** Two of three levers now have their second witness (creature = Madeen, scenery
  = Phoenix v2); the calibrated key reads exactly as designed (violet with magenta-hot cores).
  Combined-v2 (17b6dcb6…) swapped live for CAST B — the camera lever, the last judgment: same
  violet, H 384→288 from f87 (~33% wider from ~t 5.7 s through the rest of the cast).
  **CAST B ★ PROVEN ("the pull back works, set edges look fine - no custom fit viewport stuff this
  time") — ⛳ W5 IS CLOSED, 3/3 levers cast-proven on SECOND summons: creature (Madeen ef251),
  scenery (Phoenix ef211 v2), camera (Phoenix H-pull). The W2 failure mode (the widened ef227
  frame exposing the effect's own set edges) did NOT recur — the SCENERY LAW's modest-pull +
  phase-budget rules held on a persistent 33% widening, which is the law validated as a design
  rule, not just a post-mortem. RESTING STATE: combined-v2 (17b6dcb6…) LIVE on ef211 (violet
  scenery + wide camera, owner-approved as cast), GLACIAL MADEEN (78b395f8…) LIVE on ef251,
  ef227's spectral-mist untouched; reverts in reskin-w5/ef{211,251}/artifacts/ (delete-vs-restore
  aware; the artifacts' v1-pinned deploy variants are superseded by the *-v2 files + the committed
  tomls, which regenerate v2).**
  ⚠ **THAT RESTING STATE NO LONGER EXISTS ON THE INSTALL** — see `W6-TEXEL.md` §7:
  `FF9CustomMap/FF9_Data/` was wholesale-replaced by another concurrent session on 2026-07-27 08:55
  and now holds only `embeddedasset/text`, so the ef211 / ef227 / ef251 overrides are all gone. The
  staged artifacts and their revert kits are intact under SCRATCH; only the live folder was wiped.
- **W6a — ★★ CAST-PROVEN (posture (b); the brand read hard-edged on both wings in the spectral
  key, owner-confirmed; cast record → `W6-TEXEL.md` §7)** (`W6-TEXEL.md`,
  `ff9mapkit/ff9mapkit/summons/repaint.py`, `ff9mapkit/tests/test_summon_repaint.py`,
  `bahamut_emblem.toml`, `emblem_stamp.py`, `w6_gates.py`; gates 7/7, kit summon tests 250, tier-w
  suite 358/1 single-process, w4_gates 8/8, w5_gates 9/9). **LEVER #2: THE TEXEL REPAINT.** `summon-reskin` grows
  `export-art` (every creature page → a P-mode indexed PNG + a UV `<name>.coverage.png` overlay +
  `art.manifest.json` + a pre-seeded-OFF scaffold, under the local-only guard) and `[[reskin.texel]]`
  alongside `[[reskin.target]]` in ONE spec — two levers, one container, one ledger, one revert.
  **THE FORMAT OF RECORD IS AN INDEXED PNG**: `decode → P-mode PNG (palette = the CLUT row, tRNS =
  the transparent entry) → reload → indices` is byte-identical **93/93** stock creature pages, while
  an identity **RGBA** round trip already moves 1,844 of 16,384 texels on ef251 part 0 (8.31 % of the
  corpus's palette entries are duplicates of the full 16-bit word) — so the RGBA / quantize /
  mint-CLUT lanes REFUSE by name carrying that measurement rather than half-working. **THE PROOF
  ARTIFACT**: W4's spectral-mist recolour rebuilt (`7fef205f…`, 4,832 CLUT bytes) with a procedurally
  stamped **emblem** composed on top — a stroked ring + three radial bars on ef227 part 0's wing
  membrane, ink idx 255 / edge idx 1 (both already-live entries ⇒ **0 CLUT bytes**), r = 26 at the
  sampled-island centroid (63.8, 59.8), 1,037 texels stamped / **1,032 bytes moved**, **0 dead-pad
  bytes, 0 cutout flips** — composed sha **`813a7ea4…`**, verified INDEPENDENTLY of the kit's own
  self-report (changed-vs-stock = the CLUT set ∪ the emblem set, the two DISJOINT, all 817,432 other
  bytes identical to stock). The art is SCRATCH-only Square-Enix content, so what ships is the
  GENERATOR (`emblem_stamp.py`, every parameter re-derived from the user's own container); the
  byte-literal scan over all five new committable files finds 1 literal, an ASCII fixture word,
  appearing in 0 of 372 corpus containers. **NEW / CORRECTED LAWS**: CO-TRANSFORM == MULTI-CHUNK (34
  multi-writer page cells in exactly the 5 multi-chunk containers; **0 of 156 writer pairs
  byte-identical** — there is no "repaint once, copy twice" case anywhere in the corpus);
  SAME-BYTES-TWO-BINDINGS supersedes "dual-depth" as the general gate (ef211 col 640 shares 1,659
  halfwords between two **4bpp** bindings with different palettes — a depth-only test misses it); THE
  U-SPILL LAW (41/316 so-bound models sample past their own column, sometimes into another resource,
  so a template must be keyed on the MODEL); **A2's "100 % of its own page block" was a BBOX claim —
  polygon coverage is 64.00 %** (975,202 / 1,523,712), so ~1/3 of every summon's texture budget is
  never sampled by any face; and **THE MARGIN LAW is CORRECTED DOWN** — R2's ">99.6 %" held on its
  two-effect sample (ef227 99.68 %, ef211 99.91 %) but this rung's 93-page sweep measures **98.767 %**
  (worst effect ef381 95.65 %, worst page ef261 part 1 87.06 %), which is exactly why the overlay
  hatches outer pad green and interior hole red. `reskin.py` gains exactly ONE load-bearing seam —
  `_regions(partition="clut"|"texel")`, proven to partition the id-4 resource with no overlap and no
  gap — and all three cast-proven CLUT artifacts still build their exact shas (ef227 `7fef205f…`,
  ef211 `4daab8ad…`, ef251 `78b395f8…`). **W6b DEFERRED with reasons**: the scenery texel lane
  (co-transform / same-bytes-two-bindings / u-spill / 15bpp), the RGBA + mint-CLUT lanes, and the
  program-VRAM refusal list. Staged under `C:\gd\SCRATCH\summon-format\repaint-w6\ef227\`; the cast
  protocol is `W6-TEXEL.md` §6 (`[SfxHybrid]` disarmed preflight, bench 30301 row 196 → Iviv → Spark
  → Stock Bahamut, hot — a PAGE upload is itself the cache-invalidating event, so no `~` reload and
  no relaunch), with §7 naming the two honest cast postures now that the live baseline was wiped, and
  the rung does not close until the cast is judged.
- **W7 — ★★ CAST-PROVEN, both verdicts (magenta Shiva on screen; her eye never changes — nothing
  blits, the fourth independent confirmation; cast record → `W7-TEXANIM.md` §6)** (`W7-TEXANIM.md`,
  `ff9mapkit/ff9mapkit/summons/texanim.py`, `ff9mapkit/tests/test_summon_texanim.py`, `w7_gates.py`;
  w7_gates 5/5, w5_gates 9/9, w6_gates 7/7, tier-w suite 360/1 single-process, the three kit summon
  reskin/repaint/texanim test files 195).
  **THE TEXANIM READ — the rung that turned a refusal into a lift.** W5 minted a gate whose own words
  were *"this is not a knob: read the table first"*; W7 read it, from three parallel recon lanes (a
  static disassembly of the user's own `FF9SpecialEffectPlugin.dll` in x64 AND x86, a measurement
  sweep over the 372-container corpus, and a `file:line` census of this repo). **THE FORMAT**: `u32
  clipCount` + one 20-byte CLIP record per clip + one 12-byte destination WINDOW per clip + packed
  4-byte frame lists — three sub-arrays that tile the region EXACTLY, which is why the only two sizes
  corpus-wide are `4+60+36+16 = 116` (ef038, 3 clips) and `4+180+108+72 = 364` (the ef177 family, 9
  clips), and why neither ever divided by `partCount * 0x18` (`0x18` is the **x64 runtime** row —
  `nodeOff` widens to a pointer — the FILE record is `0x14`, and the count counts **clips**, not
  parts). **WHAT IT DESCRIBES**: a texel BLIT — a `w×h` rect of 8-bit palette INDICES copied inside
  ONE creature part's own 128×128 page. It binds no CLUT word (no `u16` in any of the five tables is a
  TPAGE or CLUT word), writes no CLUT contents (the rects cannot reach a 3–5-row strip), and touches
  no UV (0 UV entries inside every frame rect on 39/39 clips, vs 16–272 inside every window rect).
  **AND NOTHING RUNS IT**: by exhaustion over both builds, the only code that dereferences
  `SummonData+0x70` is `Hi_Start/StopSummonTexAnim`, which write three state fields and return — no
  ticker, no draw-path read, no VRAM write; op 11 is never called by any of the 372 containers and op
  12 by exactly two sites in one effect. **THE FALSIFIABLE COROLLARY**: Shiva's eyes never close
  during her cast on the PC port, and Carbuncle's nine eye/mouth clips are dormant content the
  shipping game never plays. **THE LIFT**: creature recolour, scenery recolour and whole-page texel
  repaint all build with NO key on all five armed packages; a LOCALISED texel repaint builds once the
  protected rect set is co-transformed and otherwise refuses **naming the clip and the exact rects
  left stock** (`acknowledge_texanim_frames = true` is the escape hatch for a deliberately asymmetric
  strip); `acknowledge_texanim` becomes a deprecated no-op and the scaffold stops emitting it; and
  every readout now prints the DECODED table instead of "TEXANIM ARMED (N bytes)" — the opaque line
  that made the old refusal unanswerable. **THE LIFT IS CONDITIONAL ON A SUCCESSFUL PARSE**, never on
  the absence of an exception, so an unknown future shape degrades to the pre-W7 refusal verbatim.
  **★ THE ONE NEW HARD RULE — THE REGION INVARIANT (R1)**: never resize, relocate or zero
  `[firstBlock, min(motionOffsets))` and never edit `firstBlock` — `firstBlock == motionOffsets[0]` is
  a LIVE engine predicate that `cmove`s `Hi_RegisterSummonModel`'s second argument and so changes what
  `summonRecord+0x20..0x51` holds; enforced at BOTH lanes' build call sites
  (`reskin.assert_region_invariant`), proven non-vacuous by tampering. **STILL REFUSED**: authoring
  the table itself (W7 ships a READER — there is no consumer, so no edit could be verified, and on
  x64 the arming op already writes PAST the record it means to arm and corrupts it). Gate pins moved
  in lockstep: `w5_gates` G3 `THE FIVE TEXANIM REFUSALS` → **G3′ THE FIVE TEXANIM LIFTS**,
  `w6_gates` G4's texanim row → **the L3/L4 matrix**; the W5 corpus sweep, `w4_gates` X7 and
  `w_survey.self_check` KEPT UNCHANGED. **The cast**: ef038 = Shiva, the maximal-risk member of the
  class, magenta/violet creature recolour shipped WITH a frame-strip marker in one build — verdict 1
  is ONE captured frame (magenta ⇒ the lift is correct), verdict 2 needs video (does the eye window
  ever show the marker? ⇒ whether L4's co-transform is mandatory or merely prudential). The bench row
  is an `Actions.csv`/BattlePatch change ⇒ RELAUNCH. The rung does not close until the cast is judged.
- **W6b-1 — ⛳ CAST LADDER CLOSED (7 owner casts, 2026-07-28; the full record is `W6b-SCENERY.md`'s
  cast block). In-game proven: the scenery byte→screen chain (the striped cell census banded the
  fire owner-visibly; the kit-built bold wheel measured +11.6pp near-black at burst-peak-aligned
  cast-time), THE PER-CELL MAP (the confirmed vortex cell is an h=256 LOWER half) and the 4bpp
  nibble codec (casts 2/2b were 4bpp kit builds). Two laws minted in-game: BINDING-IS-NOT-A-DRAW
  (the wheel on (704,256) was invisible twice — an `so` reader is not a draw; the dome actually
  reads the READERLESS (704,384)) and THE UV-SHREDDING BOUND (sheared mirrored panel UVs turn
  figures into diffuse erosion; stripes read because translation-invariant). Casts 1e/1f: the
  pool = (640,256) ⛳ CONFIRMED and ⛳ THE SHAPE VERDICT IS YES — the punched wheel legible on
  the pool and repeated across every draw instance of the strip (texture art, not placard art);
  the offline UV-flatness screen (rotation agreement / overlap vs the shredder baseline) picked
  the surface correctly and is now the instrument for shape-bearing surfaces. The 15bpp vehicle
  ef429 is REFUSED with proof (3 probes + a 60fps video sweep; both lawful covers
  bound-never-drawn; the closing full-cover zero read stock-identical). The ef446 ladder then
  proved ITS vehicle drawn and minted THE DEPTH COROLLARY: a census depth is a BINDING fact, not
  a DRAW fact — the drawn surface read the authored 15bpp cyan bands at 8bpp (jittery salmon
  checker = the diagnostic signature; CLUT (0,247) e224/e127 match), while the bands ran seamless
  across the cell seam ⇒ THE SPILL MECHANISM IS CAST-PROVEN and the 15bpp WRITE path is proven.
  The ef251/Madeen ladder then REFUTED the PROGRAM channel's depth in-game: x512 IS drawn (the
  psychedelic ground; the polarity-free family probe) but the solid-0x7FFF bands read as a
  4-cycle "bumper strip", not flat white — REGISTRATION-IS-NOT-A-DRAW confirmed with teeth,
  channel P's LICENSE upgrade failed its first trigger, the DISCLOSE posture vindicated by its
  own test. THE 15bpp LANE RESTS: WRITE path cast-proven + codec offline-exhaustive; the READ
  proof is PARKED with the three-vehicle evidence table (the ghost-layer observation).**
  ⛳ **EXPLAINED by `headless/raster.py` (README "Pixels"):** once a cast draws into Memoria's DR_AREA render
  target, every 15bpp page at x ≥ 384 samples that target, never VRAM, and the target holds what the program
  rendered there with INDEXED prims. ef429's covers, ef446's 8bpp salmon and ef251's indexed read all follow,
  and the port reproduces all three. Over 372 containers, only Stop (448,256) and Carbuncle ×4 (576,256),
  f181–211, read a 15bpp page from VRAM. A READ proof on any other 15bpp cell cannot succeed.
  `ff9mapkit/ff9mapkit/summons/{repaint,reskin,texture}.py`,
  `ff9mapkit/tests/test_summon_{repaint,reskin}.py`; w6b_gates 7/7, w6_gates 7/7, w7_gates 5/5,
  w5_gates 9/9, tier-w suite 360/1 single-process, the four kit summon test files 382).
  **THE SCENERY TEXEL LANE — the other 2,572 page-cells, and an honestly asymmetric rung: the codec
  never fails and the gate refuses 93 % of the surface.** The wall is not the format, it is
  ATTRIBUTION: **2,385 of 2,572 scenery cells (92.7 %) declare no `so` reader**, so their bit depth is
  not a fact the container states, and the coherence probe built to guess it was **FALSIFIED at 54.5 %
  on a 3-way choice** — refused outright, not even shipped as a disclosure. **THE ADDRESSABLE UNIT IS
  THE VRAM PAGE-CELL** (`reskin.page_cells`, keyed `(writer tag, x, y)`): 1,214 of 1,317 stock page
  rects are `h=256` and cover TWO stacked cells, so the old `(tag, x)` rect key could not name **1,179
  cells** at all — on ef211 column 576 the top half is a two-palette refusal and the bottom half is
  clean 4bpp, and only the hazardous half had a name. **LAWFUL 56 = 50 page-scope-safe + 6
  model-scope** (a spilling reader hands the author half a picture: 58/58 spilling pictures are wider
  than a page, **0/58** spill by ≤ 2 %), **+ 20 class-B2 lower halves the map unlocks = 76**. **THREE
  CODECS, ONE DISPATCH ON THE DERIVED DEPTH**: 8bpp and 4bpp byte-identical on **2,648/2,648**
  cell-writer records (the 4bpp PNG carries one byte per texel 0..15, never Pillow's `bits=4`, so no
  PNG bit-order convention can reach the container), and 15bpp direct as **RGBA + an explicit STP
  sidecar** — identical over all **65,536** halfwords exhaustively, by SHIFT rather than
  `bgr555_rgba`'s scale, which is lossless only under a rounding inverse and fails 30 of 32 channels
  under a flooring one (*a rounding rule is a place for the no-op to stop being a no-op*). **★ THE
  NIBBLE ORDER HAD NO SURVIVING PROOF** — W6a's "empirically confirmed" left no artifact, so it was
  re-proved at corpus scale with a within-row-invariant vertical control, calibrated first on the
  cast-proven 8bpp answer (**93/93 unanimous**) and then answering the 4bpp question **44/48, and
  36/36 above a signal floor with no dissent**. **FOUR REFUSALS BECAME REMEDIES**: co-transform (name
  every writer, art for each, `acknowledge_cotransform` a literal boolean — **16 of 34 expressible**,
  and NO "same art for all writers" shorthand, because 0 of 156 corpus writer pairs is byte-identical);
  NAME-EVERY-COLUMN for spilling models on the **UV-exact 70**, not a rect-conservative superset;
  the class-C display-palette rule (**25 cells**: editable in the lowest-addressed binding's key,
  every other key a NAMED read-only alternate view of the same index bytes) and the class-E3
  shared-read disclosure (**93 cells / 38 effects**). **★ THE DIRECTION LAW is what makes a cast
  possible**: `LoadImage`/`MoveImage` are WRITES but **`StoreImage` is a READ**, so **113 cells over 12
  containers move from REFUSE to DISCLOSE** — and ef435 comes OFF the write list as a false positive
  (a switch dispatch through the image's own pointer table read as HLE op 0), six containers go ON as
  READ-only, and the old 15-vs-22 count flag is settled arithmetically (both were right about
  different sets; the corrected 15 is a DIFFERENT 15). **★ THE ONE REAL GATE GAP CLOSED**: `_regions`
  never listed the id-0 resource under either partition, so a scenery splice would have run with the
  page-block header and rect table UNGATED — `pixelDataRel` now inverts a second split, with
  `assert_page_cells_identical` RE-DERIVING the map beside it, and `w6b_gates` G3 proves the fail-safe
  catches a synthetically perturbed rect table. **THE CAST VEHICLE IS ef211 `(704,256)`, the Phoenix
  fire field** — single writer, single reader, zero hazards, 8,128 of 8,192 halfwords live art, and
  the ONLY candidate whose upload path is already cast-proven live (W5's magenta probe: *"magenta
  showed up in the flames"*). Bench 30301 row 198 already exists ⇒ **no relaunch, no `~` reload, no
  `Actions.csv` edit**, and cast 2 (the 4bpp lower half `(576,384)`) is the same container, row and
  deploy script. Staged posture only — nothing deployed. The rung does not close until the cast is
  judged; the ladder and the verdict statement are `W6b-SCENERY.md` §5.
- **W6b-2 — ★ RECON ROUND DONE (offline; record `W6b2-ATTRIBUTION.md`, gates `w6b2_gates.py`
  17/17, w6b_gates 7/7 unchanged; dossiers `C:\gd\SCRATCH\summon-format\texel-w6b\w6b2\`).**
  THE DEPTH-ATTRIBUTION ROUND on the 2,385 depth-unknown scenery cells — three channels, every
  headline adversarially verified: **P** — op-22 `Hi_RegisterTexEffModel` constant tpages found by
  a blind 216-op sweep (233 values / 77 containers; two independently written disassemblers agree
  238/238 sites, 233/233 values; calibration 10/10) → 189 cells; **G** — the same `so` records at
  PAGE granularity (a tpage's draw mode governs its whole 256-line page, so a bound cell's depth
  extends to its stacked sibling; 57 cells incl. **THE DOME (704,384) = 8bpp** on three
  instruments) — CONFIRMED as measurement, DEFLATED as reach (122/140 calibration rows are
  identities; 16/18 informative); **H** — the container's own CLUT-arity `bpp_hint`, a NARROWING
  not an attribution (351 cells, 12/12 on knowns, 0 conflicts — found by the completeness critic;
  no primary lane had opened it). **246 attributed / 79 clear every other gate / 2,139 residue**;
  22 multi-valued cells refused by name. **THE POSTURE (record §5): CHANNEL G LICENSES (56 build /
  1 refuses behind the new spill-conflict guard); CHANNEL P DISCLOSES, edits only behind an
  explicit acknowledgement, with the upgrade path named (a cast promotes it).** **THE STRUCTURAL
  CEILING:** the 222 GEOM-blind containers (1,278 cells = 53.6 %) never call the model-draw API —
  unreachable by this lever class; the dark textured-registration path is costed at ≤ 119 cells
  (ops 19/171). **Q2: the program-VRAM WRITE list is exactly right — delta 0 in both directions on
  two instruments** (V2 re-adjudicated 77/77 sites). Kit integration → the next bullet.
- **W6b-2i — ★ KIT INTEGRATION SHIPPED (record §10; gates `w6b2i_gates.py` 11/11; siblings
  byte-untouched and green w6b2 17/17 / w6b 7/7 / w6q 20/20 / w4 8/8).** The refusal matrix consumes
  the attribution table: **`depth_attribution.py`** ships the cached channel-P table (221 rows =
  199 unanimous + 22 dual, import-pinned, I2 re-derives it from `tpage_sweep.json` and asserts
  EQUALITY); channels G / H / spill derive LIVE. **THE CHANNEL SET:** `CENSUS_CHANNELS` (`so-uv`)
  keeps `scenery_surface` byte-for-byte W6b-1 including reason text; `LICENSED_CHANNELS`
  (`so-uv, so-page, program`) is every author-facing path's default — `program` means CONSULTED,
  never adopted without the ack. New refusals: program-dual (22) / channel-G-dual (8) /
  spill-vs-own-page (2, protects zero by counterfactual proof) / **`program-depth-no-palette`
  (minted in REVIEW)**. The ack ladder (`acknowledge_program_derived_depth` + matching
  `expect_bpp`) fails by name on every rung, and the in-game caveats ride as call-sited constants
  (ef251's REGISTRATION_CAVEAT, ef446's DEPTH_COROLLARY, INHERITED_LINE gated on the COLUMN, not
  the writer rect). **THE REVIEW'S TWO CORRECTIONS to the record's own numbers:** row 8's
  "56 build / 1 refuses" was class-C-blind — honest split **49 clean + 7 class-C (2–3 CLUTs per
  column, alternates now named + exported) + 1 program-write**; and **the ack's real surface is the
  55 direct 15bpp cells (43 hazard-free)** — the 134 indexed P cells have no CLUT key and no ack
  combination reaches them, said plainly in the disclosure and docs. Census re-stamped
  (`w6b2_census_restamp.py`: 93 / 83 / 83+55=138, idempotent, backup kept). **★★ THE DOME CAST
  RAN SAME-DAY AND PASSED (record §10.1):** `phoenix_dome.toml` + `dome_band_stamp.py`, four
  max-luminance bands into the readerless (704,384) through the licensed lane with ZERO ack keys
  (`expect_bpp = 8` checked against the channel-G derivation; the cutout law fired on draft 1 and
  the fix skipped the 24 hole texels, no ack) — owner verdict: clean bright yellow bands, no 4bpp
  pin-striping, no 15bpp wrong-solid ⇒ **REGISTRATION-IS-A-DRAW-ENOUGH is TRUE of channel G's
  flagship** (the existence proof, one cell one cast — P's counterpart was refuted at ef251; the
  DEPTH COROLLARY's two branches are both photographed now). Resting: ef211 back on the pool
  wheel (cbcc9fde); the dome artifact (b0af62a0) regenerates from the committed spec.
- **W6q — ★★ THE `paint` (QUANTIZE) LANE, CAST-PROVEN AND CLOSED (record `w6q_QUANTIZE.md`; gates
  `w6q_gates.py` 20/20; casts §7 of the record).** W6q-0..4: `source_paint` +
  `acknowledge_quantize` on `[[reskin.texel]]`, THE INCUMBENT LOCK (the no-op re-quantize moves
  **0 bytes on 240/240 surfaces** — the naive rule moves 767,531), integer-only nearest-entry
  codec, the alternate-split (R7) and recoloured-palette refusals, quantize error as DISCLOSURE
  never refusal (G16b), fail-closed unknown keys on all three spec tables. **W6q-5 ★ the ratified
  cast pair on `ef227 tex.part0` (bench row 196, composed on W4's `7fef205f`), both judged PASS
  against their `after` panels:** cast A (`bahamut_quantize.toml`, inks sampled from the row —
  census 100.00 % exact, 0 approximated) proved the CODEC; cast B (`bahamut_quantize_b.toml`,
  authored foreign magenta/orange — 981/981 approximated, worst d² 557, census loud, nothing
  refused) proved the DISCLOSURE posture on screen. Generator `w6q5_paint_stamp.py` (refuses on
  base drift; independently re-derived W6a's island). Owner call on approximation-at-speed:
  provisionally acceptable pending real authoring; the `acknowledge_alternate_split` follow-on
  stays untriggered (a creature page runs 0 R7 checks — the trigger is the first real CLASS-C
  paint cast). Resting: ef227 REVERTED TO STOCK, artifacts regenerate from the committed specs.
- **W6b-3 — ★ RECON DONE (offline; record `W6b3-ARCHIVE.md`, gates `w6b3_gates.py` 10/10;
  siblings unchanged; dossiers `C:\gd\SCRATCH\summon-format\texel-w6b\w6b3\`).** THE ARCHIVE
  HYPOTHESIS FALSIFIED AND REPLACED: the census walker already descends into every sub-file id —
  the real blindness is that the `so` record is a MULTI-PART BINDING ARRAY and `reskin.so_record`
  hard-probes two lengths only, dropping **126 records / 309 binding slots** (split id-2 61 /
  id-6 53 / id-3 12 — **THE RECORD-LENGTH CHANNEL**, not an id-2 one; the id-2 framing would cost
  52% of the reach). Reading it properly: **73 new depth cells (65 unanimous + 8 dual), honest
  hazard split 26 clean + 34 class-C + 7 program-write**, ALL from the 861 covered class — the
  1,278-cell structural wall gains ZERO and holds harder (502/502 shape-valid records target a
  GEOM block). **THE GHOST-LAYER PREDICTION FAILED 0-for-6** — ef446/ef429 now have every model
  enumerated; ef446's 8bpp nucleus reader is NOT a GEOM model in that container (W6b-SCENERY §5's
  id-2 sentence corrected). **★ THE SAFETY FINDING outranks the gain: shipped `summon-reskin`
  publishes FIVE FALSE "DERIVED PRIVATE" palette verdicts** (ef381: 1 binder claimed, 7 real) —
  the dropped records defeat the very guard-rail the docstring promises. **POSTURE (record §8):
  fix `so_record`'s multi-part read UNCONDITIONALLY as safety; DISCLOSE the 65 depths at channel
  P's tier (agreement 17/21 = 81% is indistinguishable from the 78.5% column-homogeneity base
  rate — no licence); refuse the 12 archive-dual + 2 ef184 G-contradicting cells.** OPEN: the
  submission-time-GPU-state ceiling hypothesis (refuter 2's — now the arc's biggest question);
  4 dome-shaped cast vehicles named (ef424/ef130/ef179 preferred; avoid ef184). Kit integration
  → the next bullet.
- **W6b-3i — THE KIT INTEGRATION ★ SHIPPED (offline; record `W6b3-ARCHIVE.md` §11; moved pins
  `W6B3I-PIN-DELTA.md`; gates `w6b3i_gates.py` 13/13 NEW, `w6b3_gates` 10/10 amended, `w6b2i` 11/11
  via a declared channel-set freeze, `w6b2` 17/17, `w6b` 7/7 control untouched, `w6q` 19/20 with
  both exceptions named).** The reader fix landed UNCONDITIONALLY: `so_record` reads the multi-part
  array (acceptance on `arrayB`; ORDER clause ships unmeasured — SET semantics, value tie-breaks,
  permutation-invariance proven with no carve-outs), the 5 FALSE `DERIVED PRIVATE` verdicts repair
  to 0 (the newly-armed guard set IS those five, an asserted identity), the verdict now counts GEOM
  MODELS never slots (3 flip + 2 count-only), and 46 palettes gained a lawful private verdict while
  **the 122-palette coverage-flip release was MEASURED AND NOT TAKEN** — `UNBOUND at COMPLETE
  (NOVEL-DEPENDENT)` keeps `acknowledge_shared` ARMED (§8.2's "only the len(binders)==1 branch"
  clause corrected in the record: measurably false). The depths DISCLOSE as **CHANNEL A
  (`so-array`)** — 65 cells behind `acknowledge_array_derived_depth` + matching `expect_bpp` (26
  clean / 34 class-C / 7 program-write); **all 12 archive-dual + 2 ef184 cells REFUSE (literal §8.2
  item 3)**, cost −6 licensed / 0 census, withdrawing one W6q paint vehicle (`ef179 x448_y256`,
  pinned by name in the amended G6b). Containment = THE WITNESS PARTITION (incumbent ≡ pre-fix,
  340/340 / 376/376 / 0 of 372 differing); census and channel G byte-identical. ⚠ OPEN, owner
  decisions: (1) ~~ratify-or-cast the 122-palette release~~ **CAST 2026-11-28 and then RELEASED the
  same day at the owner's word -- the sub-record below**;
  (2) optionally soften the 4 covered
  archive-dual cells back to advisory (−2 variant, documented); (3) ~~`w6q_gates` G16's stale
  creature-cover pin~~ RESOLVED: the QUAD-ORDER Z fan (kit `6ed66133`) rode the `a3c16bcd` merge past
  the recon-lane pin; re-pinned **0.6443** (`QUAD-ORDER-DELTA.md` §6, `w6q_QUANTIZE.md` §4). The order
  clause + the 4-cell cast shortlist stay study-side; LICENSE still needs (i) the order measured
  and (ii) a cast.
  **★ (i) THE ORDER, MEASURED 2026-11-29 -- IDENTITY. NOTHING PROMOTED.** Record `SO-ORDER.md`; tools
  `so_order.py` / `so_order_logs.py` / `so_order_dryrun.py`; gates `so_order_gates.py` O0-O9 (10/10, and
  `--wrong-world` exits 1). Asked of the plugin by intervention, headless: a sentinel CLUT word on every
  entry of every multi-part record, then every part byte of a model forced to j. On 117 of the 126
  records (287 of 309 slots) part byte j draws with entry j and takes second pair j: 286 slots identity,
  0 any other order, 1 reached by no part byte. The shipped part bytes agree (654,534 primitives tied to
  their model's faces, all under identity), a mirrored-label world fails the same check on 117 of 117
  records, and the archived in-game logs hold it on ef424, ef179 and ef226 (999 rows; the entry's own
  part fits all, any other part none). Two things beside the answer: the plugin's table ends at six
  entries, so ef130's seventh is never drawn with and `pal.s0.x112_y244.e16` reads `DERIVED PRIVATE` on
  a binding no draw goes through; and one model (ef094 / ef154 / ef237) takes the second pair's v half
  and no u half. Nine records are never drawn and are not measured. A dry run of a promotion: all 142
  displaced multi-part slots become modelled, none breaks the intra-page law, and the edit surface would
  read 374 / 2,375 for 289 / 2,453. At that point nothing was promoted.
  **★★ PROMOTED AT THE EDIT SCOPE ONLY, the same day, on the owner's word (`SO-ORDER.md` section 11).**
  A new channel `"so-part"` on `EDIT_CHANNELS`: a multi-part record's faces are readers, one per array
  entry, routed by their part byte (`repaint.part_models`), behind the table of the 117 records the
  measurement drew (`summons/part_order.py`; the nine undrawn records, `effect is None` and any entry
  at index 6 or above contribute nothing). Census 249 / 2,487 and licensed 300 / 2,499 are unmoved, and
  the edit surface as it was is the named, frozen `DISPLACED_CHANNELS` (289 / 2,453; `u1_gates` U7 and
  the W6b-3 (iv) kit tests read it by name). The shipped edit surface is **374 / 2,375**: 90 cells in 24
  containers, 85 more pages, 78 fewer refusals; 131 of the 142 displaced multi-part pairs modelled.
  Readers are identified by (GEOM, entry), and single-part readers keep the lead in a cell's reader
  list, so no page a single-part reader led changes depth or key (2 readerless pages are re-keyed:
  ef261 and ef438 `cell.s0.x448_y384`). `ORDER_UNMEASURED` is renamed `ORDER_CLAUSE` and rewritten.
  Held to a second join built in the study, cell for cell (`so_order_gates` O9, 0 differ).
  A third reading, `readership = "single-part"`, is the default with `so-part` declined
  (`READINGS["single-part"] == DISPLACED_CHANNELS`): `leviathan_drawn.toml` states it, because its cell
  gained a multi-part reader whose picture spans four cells, and rebuilds its staged container on it.
  Held to the draw census (`screen_gates` C3): of the 85 new pages the draws read 69 at their own
  depth only, 8 at that depth and another (the drawn-conflict gate holds them), 0 only at another,
  8 never. Boards that pin the default surface re-pinned with the old values beside the new
  (`SO-ORDER.md` section 11 has the table); `render_target.SURFACE_15BPP` 22 -> 27,
  `scroll_blit.EDIT_SURFACE_CELLS` 208 -> 237, channel D's reach 1,668 -> 1,602.
  **ef130's false `DERIVED PRIVATE`, FIXED the same day on a second yes:** `reskin.attribution` no
  longer hands out an entry at index 6 or above (`SO_TABLE_ENTRIES`; it goes to
  `Attribution.past_table`), at every scope. One verdict moved in the corpus -- ef130
  `pal.s0.x112_y244.e16` reads `SHARED-UNKNOWN` and names the entry -- and no texel surface. Bindings
  649 -> 648; `w6b3_gates` G7 and `so_order_gates` O8 re-cut.
  **★ ONE `so-part` PICTURE CAST THROUGH THE HARNESS, AS PREDICTED (2026-11-29, `SO-ORDER.md` section
  13; the owner has not looked):** ef179 GEOM 0xa0830 entry 1, the sky dome, four of the 85 new pages,
  zebra, built at the default reading with `acknowledge_spill` and no depth or readership key
  (`leviathan_part.toml`, build d202e0b9; `part_cast_prerun.py` DIRECT 263 of 279 frames;
  `part_cast.py` stock control then mark). Mark cast: the whole dome banded, everything else stock;
  probe log 8bpp CLUT (0,245) on all four cells f131-410, no other depth, both casts. Install
  reverted and verified against a pre-deploy manifest (2,537 files, none moved). Gate
  `so_order_gates` O10; O7 and `screen_gates` C10 re-pinned for the two new logs.
  **★ THREE MORE `so-part` VEHICLES CAST THROUGH THE HARNESS (2026-11-29, `SO-ORDER.md` section 14;
  the owner has not looked), each predicted offline before its launch (`777a7fbe`), a stock control
  then the mark:** ef424 Odin Short, the spear's head (`odin_part.toml`, 47b33e20): banded, the shaft
  stock; log 8bpp CLUT (0,247) on both cells, own part fits 84 of 84 rows. ef186 Ramuh, a reader that
  takes second pair (0,128) (`ramuh_part.toml`, bbf48a7d): the wall of light banded; log 8bpp CLUT
  (0,244) inside the displaced cell on f232-255. ef290 Tent, two of the eight never-read pages and the
  only two no gate holds (`tent_part.toml`, 24f86823): nothing shows, as the draw census said, because
  the model's 11,520 primitives all start above the top of the frame in this cast. Not cast, with
  reasons: a page read at two depths (the build refuses it by name; three archived casts show both
  reads) and the six other never-read pages (each held by a gate that names the reason). One miss of
  the instrument: on Ramuh's record both parts fill the same u,v rectangle, so the box test cannot
  tell them apart; the primitive count does (72 a row, the part-0 faces). Install reverted and verified
  against a pre-deploy manifest (2,536 files, none moved). Gate `so_order_gates` O11; O7 and
  `screen_gates` C10 re-pinned for the new logs. Bench rows added: Stock Ramuh (209), Stock Tent (210).
  **⚠ STILL OPEN: 76 of the 85 new pages are uncast (9 cast: 7 show as predicted, 2 show nothing as
  predicted). Of the 24 containers the bench has cast 4; five more summons need only a row. Nobody has
  cast the Tent where its model is in frame.**
  **★★ DECISION (1), CAST THROUGH THE IN-GAME HARNESS — ONE SURFACE MOVED, THE SPEAR DID NOT.** Not an
  owner cast. One of the 122 palettes was recoloured through the kit and cast on the bench, beside a stock
  control cast of the same effect. The verdict is read off the game twice (the frames, and the s77 probe's
  record of which page each draw read through which CLUT) and off the plugin once more, headless, for all
  122. **The cast supports the release.** The record first closed with it NOT taken (`acknowledge_shared`
  armed on all 122 until the owner said); **the owner said, and it was TAKEN the same day -- the last
  bullets below say what changed.**
  - **The vehicle.** ef424 (Odin, the short cut) `pal.s0.x48_y244.e16`, spec `odin_palette_release.toml`.
    ef424 is complete at 11/11 through ONE multi-part record (GEOM `0x2f9bc`, record `0x2f9a4`, two
    entries): the spear. Four of its palettes are guarded. Chosen because a bench row already casts it
    ("Stock Odin Short": no deploy to 30301, no new row), because ef179's channel-D staging is still waiting
    for the owner, and because W6b-3ii already cast this same record's page at its depth.
  - **Written before the cast** (the spec's header, commit `2a20b1a4`). RIGHT: the closing puff cloud turns
    green and nothing else does; the log pairs CLUT (48,244) with the 4bpp column at x=640 only, and the
    spear's two record pairs are drawn. WRONG: green on the spear or any other set piece, or the CLUT paired
    with another page. NOTHING: no green at all.
  - **Offline first** (`palette_release_prerun.py`, verdict `ONE-SURFACE`). The only draws through CLUT
    (48,244) are 2,293 POLY_FT4 on the 4bpp column at x=640, headless f89–116. The build (sha `7936aa7d`,
    29 bytes, self-check 18/18) changes those 28 frames and no other. **The falsifier is a wrong world on
    purpose:** a SCRATCH copy with the multi-part record's two entries re-aimed at (48,244). The spear's
    678 + 1,450 POLY_FT3 (f61–108) then carry that CLUT word — the record IS what gives the model its CLUT —
    and the same 29 bytes change 52 frames, 24 of them outside the cloud's window. So the diff can show a
    model moving, and on the stock container it does not.
  - **The frames.** Two launches of `palette_release_cast.py`, 57 s and 52 s, 4/4 checks each, both battles
    won, the game closed by the harness. Marked cast: the puff cloud is green with a white core from its
    first frame to its fade (capture frames 019–023 of 40). The spear stands in it, the stock dark red, on
    019 and 020. The fire, the flash, the violet streak, the red sparks and the debris are stock. Stock
    control: the same cloud, pink-white (024–028 of 45). Counted: the bench's cave is partly green on every
    frame of both casts (control 704–29,725 px a frame), so the control's own peak is the floor; the marked
    cast reads 88,966 / 167,895 / 113,907 px on frames 020–022 (5.6 times that peak) and 791–29,848 on the
    19 frames before the cloud.
  - **The log** (`palette_release_verdict.py`, calibrated first on the archived stock cast of 2026-08-01,
    where a wrong page reads REFUTED). Marked cast: **HOLDS**. CLUT (48,244) is carried by one mesh key, on
    page (640,256) at 4bpp, on 26 frames f70–97, and by no sprite row. The record's two pairs are drawn as
    named, (448,256) at 8bpp through (0,248) and (704,256) at 8bpp through (0,247), 45 frames f42–89 each.
    The stock control reads the same (25 frames), and so does the August cast (28). Against the pre-run as
    it was run then, the cloud is 19 frames early in game (f70–97 against f89–116). That lead was the
    headless host's own, and is gone under the fixed request (the re-run bullet below).
  - **All 122, headless: THE SENTINEL SWEEP** (`palette_release_prerun.py --sweep`, verdict `UNMOVED`). In
    each of the 18 containers that hold the 122, every indexed record entry (212; 177 of them multi-part) is
    re-aimed at a CLUT cell of its own that nothing else uses, and the prim stream is tabulated beside
    stock's. 486,475 primitives leave the record cells and 486,475 land on sentinels; none lands on any other
    CLUT. 205 of the 212 entries are drawn (173 of 177 multi-part). All 122 guarded palettes keep the same
    primitives on the same frames in both runs: 90 are read by some draw, 32 by none. So in the plugin a
    model's CLUT word is its record's and nothing else, and what reads the 122 is not driven by a record.
  - **What this is and is not.** In game: one palette, one container, one cast and its control. The other
    121 rest on the sweep, which is headless (no battle camera, the live cast path only) and counts CLUT
    words, not pixels. The 32 palettes no headless draw reads were not shown to be read by anything; the
    release only says no model reads them. The frame count locates nothing: that the green is on the cloud
    and not on the spear is read by eye from the sheets.
  - **★ RE-RUN 2026-11-29 UNDER THE FIXED HEADLESS REQUEST — BOTH OFFLINE VERDICTS HOLD, AND THE FRAMES NOW
    AGREE WITH THE GAME.** The host fix (`78741c49`: the host sends the SFXRework request, as the game
    does) reached master after the cast, and both offline halves were run again on it before this branch
    merged (`repaint-w6b\palette-release\skip-channel\`; the pre-cast `prerun.json` and `sweep.json` are left
    as they were). Pre-run: `ONE-SURFACE` again. The readers are 2,296 POLY_FT4 on the same page on
    **f70–97, the frames the cast's log shows**; the build changes those 28 frames and no other; in the
    wrong world the spear carries the CLUT on 679 + 1,450 POLY_FT3 (f41–89) and the same bytes change 52
    frames, 24 of them outside the cloud's. Sweep: `UNMOVED` again. 122 of 122 unmoved, 90 read and 32
    unread as before, 205 of 212 entries drawn (173 of 177 multi-part); 486,024 primitives leave the record
    cells and 486,024 land on sentinels, none elsewhere. So the figures f89–116, f61–108, 2,293 and 486,475
    in the bullets above are the old request's. Nothing the release rests on moved, and the "32" the kit's
    reason quotes is the same number on either request.
  - **★ RELEASED 2026-11-28, AT THE OWNER'S WORD — the plan in the next bullet, done as written.**
    `_apply_attribution`'s NOVEL-DEPENDENT branch sets `shared = False`; the branch, its predicate and its
    reason prefix stay, so the 122 are still their own class. `_NOVEL_DEPENDENT_CAVEAT` is now this
    record and its limits, carried in every such palette's reason (so `scaffold` and `plan` print it). The
    kit test is inverted and renamed `test_a_NOVEL_DEPENDENT_completeness_is_RELEASED_and_says_what_it_rests_on`,
    and goes red with the flag put back (broken on purpose once to see it). `w6b3i_gates` I2 pins 122
    released on the branch, none still armed, and the whole obligation surface as exactly the 46 private
    flips plus the 122, by name. The PIN key `n_unbound_complete_novel_guarded` is renamed
    `..._novel_dependent` in both boards (value 122, unmoved). `ff9mapkit/docs/SUMMONS.md` and the
    changelog say it in user terms; `W6B3I-PIN-DELTA.md` §7 is the moved-pin table; `W6b3-ARCHIVE.md` §11's
    OPEN is closed with its original left visible. No emitted byte moves: `odin_palette_release.toml`
    builds `7936aa7d` with the key or without it, and a test holds that. The scaffold header's "COMPLETE:
    an unbound palette is genuinely bound by no GEOM model" (below) now agrees with its rows.
  - **EXACTLY WHAT WOULD TAKE THE RELEASE (written before it was taken).** (1) `ff9mapkit/ff9mapkit/summons/reskin.py`,
    `_apply_attribution`, the `elif attrib.complete_is_novel_dependent:` branch: `shared=True` becomes
    `shared=False`. Keep the branch and its reason prefix, so the 122 stay countable as a class, and replace
    `_NOVEL_DEPENDENT_CAVEAT` with this cast's record and its limits (its opening sentence, "NOTHING ABOUT
    THE MULTI-PART READING IS IN-GAME", has been out of date since W6b-3ii). The docstrings of
    `Attribution.complete_is_novel_dependent` and `_apply_attribution` follow. (2) The pins that move:
    `ff9mapkit/tests/test_summon_reskin.py::test_a_NOVEL_DEPENDENT_completeness_keeps_the_shared_guard_ARMED`
    inverts (the palette builds without the key); `w6b3i_gates.py` `n_released` 0 → 122 and
    `guard_released` 46 → 168, with I2's identity "the release IS the private flip" becoming 46 + 122 and
    A1's two "still ARMED" rows re-worded; `w6b3_gates.py` G7's "guard still ARMED" row re-worded at the
    same 122; a row in `W6B3I-PIN-DELTA.md`; `W6b3-ARCHIVE.md` §11's OPEN paragraph closes. (3) What an
    author sees: the scaffold's 122 rows lose `enabled = false  # SHARED -- needs acknowledge_shared`. No
    emitted byte moves; the change is read-side.
  - **Found on the way, not fixed.** The scaffold header of a NOVEL-DEPENDENT container prints "COMPLETE:
    an unbound palette is genuinely bound by no GEOM model" above rows that keep the guard armed for the
    opposite reason; one of the two should yield. `summon-reskin build --root X` accepts `--root` (the MOD
    FOLDER) and stages at the default root without a word; the staging root is `--out`.
  - **Evidence** (SCRATCH, not committed): `repaint-w6b\palette-release\` holds the pre-run (`prerun.json`,
    `sheet.png`, `sheet.wrong.png`), `sweep.json`, and `casts\2026-11-28\{stock,mark}\` (85 frames, the
    per-frame records, both verdict JSONs, the sheets, `compare-spear.png`); the logs are
    `repaint-w6b\capture-logs\sfxmeshprobe.palette-release-{stock,mark}.2026-11-28.log` (sha `0e6b1505…` /
    `82f23336…`).
  - **Resting: REVERTED.** The ef424 override is deleted through its own ledger. This cast touched nothing
    else: the channel-D pair (`8db2eefe…` / `467c370d…`) and bench 30301 were as it found them when it
    finished. The channel-D staging, bench included, was reverted separately the same evening, at the
    owner's word, by the session that staged it -- so do not assume bench 30301 or a "Stock ..." row is
    live: read the mod folder's `DictionaryPatch.txt`, and if 30301 is not registered deploy
    `rung8.field.toml` with `--id 30301` and relaunch before casting this again.
- **W6b-3ii — THE ODIN CHANNEL-A CAST LADDER ★★ CAST-PROVEN AND ADJUDICATED (record
  `W6B3II-ODIN-CAST.md` §9; verdict `…\repaint-w6b\ef424-channel-a\castC-read\REPORT-CASTC.md`,
  audited v1 preserved).** ef424 `(704,384)` — readerless, named by NO channel except A — is the
  **first channel-A cell to come back DRAWN** (cast A: k=10 zero-probe grating counted on screen
  against a hostile 0-for-6 ghost-table prior), and cast C settles the depth POSITIVELY: **BPP8 at
  0.96, ink = palette index 240 rgb(222,115,115), band count 5** — the 10:5 cell identity held
  across casts, the hue closure tracks the backdrop trend r=+0.977 under 8bpp with BOTH rivals
  anti-correlated, and base-240 (the honest hue twin) is excluded hue-free. Cast B's own three-way
  key was VOID (ink 0xFF is depth-invariant — §8.1's lesson) and the fix was ONE variable, ink
  0xF0. The order rider read IDENTITY on both counting casts (blade = slot 1) — **written, NOT
  promoted; `ORDER_UNMEASURED` ships as-is, I8 passing**; the licence bar's cast leg now has its
  first vehicle, ratification a separate gated decision. §7.3's second-array V-offset worry:
  examined offline, **REFUTED 0.85** (the 0x0080 is slot 0/448's, not the verdict cell's;
  best-supported reading = a depth-keyed render-state bit; `…\second-array-lead\REPORT.md`).
  Resting: ef424 REVERTED TO STOCK (two-step ladder, shas verified), rows 203/204 stay. ~~OPEN:
  U1~~ → **U1 ANSWERED ★★ (record `U1-SECOND-ARRAY-CAST.md`): the engine APPLIES the second array**
  — cast 1 on ef038 returned VISIBLE_UNBANDED, the s76 engine round (DR_MOVE rects + DR_TPAGE code
  word, `memoria-patches/s76-sfx-state-payload.patch`) proved the null an INSTRUMENT DEFECT and
  minted **G1 THE PAGE-SPAN GATE** (an 8bpp tpage spans TWO declared columns = four cells; the
  whole 8bpp+A=0x80+P=1 vehicle class fails it, 76→0; repair = mark all four), and cast 2 (the
  four-cell instrument, orientation answers u / pitch answers v) measured **`B_ANSWERED_A_NOT`
  0.84: a +128-texel U displacement, one 8bpp column, 640→704**, with the SWAPPED labelling (the
  "A" halfword moves u) at 0.68 and the v axis unresolved. Confound-limited wording stands
  ("something in the second array moves the sampled cell"); no constant moved. **→ ★★★ CLOSED AT
  THE MECHANISM by the s77 UVR read (record §12): the second array = a per-slot texel DISPLACEMENT
  baked into the primitive stream — pair position 0 moves u, position 1 moves v, +0x80 = +128
  texels — 0.97 on ef038, all four (A,B) cells on independent populations, byte order MEASURED,
  critic ok=true zero gaps. Screen inferences retired; pitch resolved (no cast 3); cast-1's null
  fully mechanical; Option-3 gate MET.** **★ THE §12 STALE-TEXT LEDGER IS APPLIED** — the caveat and
  ack warning now carry the 0.97 two-axis read across 6 files, no number/derivation/emitted byte
  moved, 4 frozen boards byte-identical, pins strengthened with absence-assertions. ~~OPEN: the
  second-container log-only cast, then Option-3 adoption~~ → **BOTH SETTLED BY U2 — the next
  bullet.** The cast ran on the chosen vehicle (**ef227**, bench row 196, zero relaunch/deploy) and
  three others in the same launch.
- **U2 — ★★★ THE GENERALISATION CAST: ANSWERED AND CLOSED** (record `U2-GENERALISATION-CAST.md`;
  scorer + report `C:\gd\SCRATCH\summon-format\repaint-w6b\second-container-cast\score_uvr.py` /
  `score-out\score.08012026sfxprobe.json`, log `…\capture-logs\08012026sfxprobe.log`). ONE owner
  launch, FOUR log-only casts, 29,663 UVR rows / 33,942 MESH rows, 0 orphan / 0 malformed, exactly
  one cast per effect with no frame-index decrease anywhere, PRIMCAP 39.63 % and no truncation
  marker.
  **Q1 — DOES THE MECHANISM GENERALISE? ★ YES.** Displacement is confirmed on TWO containers never
  measured before, each behind its own control-gate PASS: **ef227** (answer key ISOLATED, tri ratio
  1.00, scored under EQUALITY) and **ef446** (whose draw had never been proven offline at all — it
  appears in NO archived log; it drew), with ef038 reproducing in the same file. The **SELFTEST
  PASSED** — the fourth cast reproduced all three known ef038 results IN THIS LOG — so the session is
  valid against a session-level instrument fault; and the **15bpp path emitted for the first time
  ever** (tp histogram 4bpp 11,667 / 8bpp 16,601 / **15bpp 1,395**), settling the round-3 "the 15bpp
  path has never emitted" worry EMPIRICALLY rather than by argument.
  **Q2 — MAGNITUDE OR FLAG? ★ MAGNITUDE.** FLAG predicts u [128,239]; observed [16,127]; DISJOINT ⇒
  REFUTED, independently on BOTH ef227 and ef446.
  **★ THE OPERATION IS ADDITION** — the round-2 question, answered. ef227's answer slot carries
  A=16, one of the 14 corpus slots outside {0,0x80}: pool u {0,25,55,85,111} reads back
  {16,41,101,127}, uMin histogram {16:284, 41:4, 101:4} over 292 rows. **41 and 101 are
  ADD-EXCLUSIVE** — OR would read 25 and 85 (both already carry bit 4), XOR 9 and 69, FLAG 128-up —
  so `['ADD','ADD_MOD256']` survive and `['NONE','OR','XOR','FLAG']` are excluded, hand-verified
  against all four candidate value sets. ef446 is the second FLAG-refuting witness but does not
  separate ADD from OR: its ADD-only values {43,71,99} never became a per-frame extreme.
  **★ AND THE HAZARD IS WHAT ANSWERED IT — record the inversion.** The SPAN [16,127] is shared by
  ADD and OR and could never have separated them; only the PER-FRAME VALUE HISTOGRAM did, and
  interior pool values surface ONLY on frames where part of the mesh did not draw. **PARTIAL DRAW —
  carried through this entire protocol as a HAZARD requiring a qualifier — is the mechanism that
  resolved the question, on 8 ROWS of 292 — and those 8 rows are 4 identical rows on each of exactly
  TWO frames (504 and 505, the last two the surface ever drew), so the evidence is TWO independent
  observations, not eight.** (The "per-frame span VARIES (3 distinct)" texanim qualifier fires on
  exactly those two frames and is NOT texanim: all three distinct values are ADD-set members, the v
  axis never moved, and prims collapsed to 24 and 8 on precisely those frames.)
  **ef424 IS NOT A WITNESS — REFUSED, and the gate was right.** Control key 37BCC0 is
  EXACT-MULTISLOT (four bound slots, all A=0/B=0, pool u/v [0,111]): 64 rows at prims=144 — the full
  bound face count — match the pool EXACTLY, while 36 rows at prims 2..10 read v to 255, i.e. FOREIGN
  GEOMETRY sharing the key on other frames. The isolation ratio uses the per-frame MAX, so it read
  1.00, held the key to EQUALITY, and failed on the union of the two populations. Conservative and
  correct; ef424's u arm is lost as a witness.
  **★ CLOSED-UNANSWERABLE, not an open rider — ADD vs ADD_MOD256** (and the wrap-vs-clamp rider dies
  the same way). The two are degenerate wherever nothing reaches the byte boundary, and the corpus
  census already measured displacement anti-correlated with high raw UV with **ZERO exceptions among
  the 468 of 649 slots whose UV pool resolves offline** — of the 150 slots with pos0=0x80 (104
  resolvable) the maximum raw uMax is 127, and of the 216 with pos1=0x80 (160 resolvable) the maximum
  raw vMax is 127 — so no stock cast of any container is known to push a displaced span past that
  boundary. ⚠ **The closure is STRONG and it is NOT TOTAL: 181 slots (28%) never resolved, so write
  it as measured, not as proven.**
  **★ THE DEFECT THE REAL CAST FOUND THAT 15 SYNTHETIC NULLS DID NOT.** ef424's control failure
  produced a REFUSAL ("nothing in this cast may be scored") that never reached the ladder — **no
  `L6p-CONTROL-FAIL` rung fired** — while a RESULT rung still printed for that same refused cast. The
  synthetic battery covered an ABSENT control (L6q) but not a control that **DREW AND FAILED** beside
  a scorable answer. The repair, this session: the refusal publishes its own ladder rung, a refused
  cast publishes NO result rung, and the battery gains that case.
  Option-3 adoption was sequenced BEHIND this cast because the arithmetic decided what the kit would
  ship; it came back ADDITION, and the adoption followed immediately — the next bullet.
  **★ DONE — OPTION 3 IS SHIPPED (W6b-3 (iv), THE SECOND ARRAY ADOPTED).** The kit computes an
  EFFECTIVE cover beside the BOUND one and takes the reader join on the cell the hardware SAMPLES, at
  `EDIT_CHANNELS` scope only: `CENSUS_CHANNELS` and `LICENSED_CHANNELS` are byte-identical over
  372/372 containers (0 moved pages, cells, classes or bytes; the 55 `second-array-mover` reason
  STRINGS are deliberately rewritten). Loss half — 45 `displaced-readerless` + 7 cells
  `displaced-readership-substituted`, both liftable by `acknowledge_second_array_displacement`, and
  the ledger is measured: of the 55 names, 39 come back identical, 6 as a DIFFERENT picture, 10 with
  nothing at all. Gain half — 70 cells gain a reader, 29 of them previously `depth-unknown`, 27 of
  the 30 names deliverable as PNGs (21 indexed + 6 `--art-lane direct15`, 3 program-VRAM refused).
  REACH: incumbent single-part records only — `ORDER_UNMEASURED` is untouched and 142 novel slots
  carry a pair nothing models. THE HONEST LIMIT, and the one thing an owner may want to change: the
  loss half fails LOUDLY (refusal + key) and the gain half fails SILENTLY (licensed on the derivation
  alone, no key; DECLINABLE since owner item (2) below, `readership = "bound"`). Gates: `u1_gates` U1-U7 (U7 is the only instrument
  aimed at `EDIT_CHANNELS`), `w6b_gates` 7/7, `w6q_gates` 20/20, `tests/test_summon_repaint.py`
  231/231. The two W6b-3 (ii) Odin cast specs are FROZEN AS HISTORY — they no longer build under the
  adoption and their notes say why.
  **NEXT AFTER THIS — two owner items, neither blocking anything:**
  **(1) CAST A GAINED CELL. The vehicle is `ef407 cell.s0.x704_y256`, painted so the mark lands in
  the scrolling band at (704,384)** — corrected from `cell.s0.x704_y384`, which this plan named until
  the DR_MOVE check: **`x704_y384` is an op-144 scroll-blit DESTINATION** (`dst (704,384) 64x128 <-
  src (704,256)`, tier-r `CALLBACK-OPS.md` addendum 10), so a repaint there is rewritten from
  `x704_y256` every frame the blit runs and could never show, whatever the readers do. Independently,
  the plugin run headless on ef407 executed 252 DR_MOVE blits into (704,384) from (704,256) over
  native frames 85–211 (`headless/README.md` HX5). Had the cast run on `x704_y384` and shown nothing, the null would have been
  charged to `linear-add-v1`: a second mechanism producing the exact silent failure this cast exists
  to rule out. The kit now refuses that row by name (`acknowledge_scroll_blit_destination`).
  **Paint the SOURCE.** `x704_y256` is editable and gains one arriving reader of its own; op 144 copies
  it into (704,384), where the 20 arriving readers sample. **The prediction, and how to read it:** a
  mark that SCROLLS vertically with wraparound is the 20 readers sampling the blitted band, the gain
  half working; a static mark alone is the one reader arriving on (704,256) itself; nothing at all
  would refute the derivation on this container. ef407 is ef038's structural twin and reproduces the derivation cell for
  cell (27 bound readers on `cell.s0.x640_y256` down to 7, one arriving on `x704_y256` and twenty on
  `x704_y384`); ef038 itself CANNOT be the vehicle because it is a program-VRAM writer and
  `export-art --ef 38` writes none of them. (`cell.s0.x640_y256` is also a destination, fed from
  (640,384), which ef407 does not make editable.) This cast is the ONLY thing that closes the gain
  half's silent-failure mode.
  **★ PRE-RUN OFFLINE — THE MARK REACHES THE SCREEN AND SCROLLS** (`ef407_gain_prerun.py`, headless
  `raster.py`; SCRATCH `headless/raster/ef407-gain/`). Four 8-row bars stamped full-width into
  `x704_y256` and built through the kit's own `repaint.build` (self-check 21/21) change 110 of 146 drawn
  frames, f75–192, strongest f85–125 (~4,900 px a frame off by more than 48 levels). Every changed pixel
  is charged to the cell its fragments read: 99.9 % to (704,384), none to neither. On the ice spire, whose
  (704,384) footprint holds still over f92–105 (IoU 0.98–1.00), the bars climb about 2 px a frame; the
  replayed DR_MOVEs put source row 2k at (704,384) row 0 on f85+k, wrapping every 64 frames. The one
  reader arriving on (704,256) draws on f75 and f80 only (~230 px each), so **the three-way reading is
  really two: scrolling bars on the spire and shards during the crystal burst = the gain half working;
  nothing = refuted.** A dependency this plan did not name: the readers' decode is the 8bpp page keyed at
  x640, and Memoria refreshes a decode only for a write whose origin is in its own 64-wide column, so the
  (704,384) blit alone would leave the old decode on screen. The mark shows because ef407's OTHER op-144
  roll, (640,256) ← (640,384), writes column 640 on f68–210 and clears that decode every frame. Bright
  bars (index 254) and dark (index 0) read about equally; bright is the default
  (`ef407_gain_ink.toml` in SCRATCH). Still the owner's: the cast itself (a new `Actions.csv` row with
  animation 407, a relaunch, a fresh battle), and the timing, since the headless opening is not aligned
  against any ef407 capture.
  **STAGED FOR THE OWNER CAST.** Bench row **205 "Stock Shiva Short"** (vfx 407/407, the only 6 MP row
  on Steiniv's `Rune`) appended last in `rung8.field.toml`, bench 85/85, deployed to field 30301; the
  cast spec `ef407_gain.toml` (art stamped into `export-art`'s own PNG by `ef407_gain_prerun.py --art`)
  deployed as `FF9CustomMap/FF9_Data/SpecialEffects/ef407`. **THE MARK IS ZEBRA, sha `71d04a12…`**,
  byte-identical to the zebra pre-run: the first staging's bars (`f7599f99…`) were measurable but the
  owner could not see them in the offline side-by-side (pale grey on bright additive ice), so the whole
  cell became 16-row brightest/darkest bands — ~3.3× the strongly changed pixels, the burst, the shard
  arms and the spire visibly striped. ⚠ THE LEDGER TRAP, MET AGAIN: redeploying zebra over bars made the
  CLI ledger record the BARS as the pre-state, so its revert would have restored bars, not stock. Fixed
  by unwinding (ledger revert → our bars removed by sha → zebra deployed onto an absent ef407; its
  ledger revert now dry-runs `would delete`), and the wrapper below re-checks by sha. One revert, newest first:
  `C:\gd\SCRATCH\summon-format\repaint-w6b\ef407-gain\revert_ef407_gain_cast.py` (container deleted,
  then 30301's own revert restores the CSVs, registrations and scripts DLL). Found at staging: the
  install had NEITHER bench's rows 196-204 live — a field-30300 (rung 3) deploy at 15:42 the same day
  had written rows 192-195 fresh — so the 30301 deploy sits on top of it and its revert returns there.
  **★★ CAST-CONFIRMED — THE GAIN HALF'S SILENT-FAILURE MODE IS CLOSED ON ef407.** Owner, cast of row 205
  with the zebra mark: **"bands are in."** That alone is the verdict, because the only other route to
  the screen — the one reader arriving on (704,256) itself — draws on two isolated frames offline, so
  bands through the burst can only arrive through the copy at (704,384), i.e. through readers the kit
  credits to this cell by `linear-add-v1` alone. The archived probe log
  (`…\repaint-w6b\capture-logs\sfxmeshprobe.ef407-gain-zebra.2026-10-23.log`) agrees mechanically: the
  in-game timeline runs **19 frames ahead** of the headless one (Odin's offset again), and at that offset
  **121 of 121** in-game frames' DR_MOVE commands equal the headless ones move for move (0 at any other
  offset; **the lead was the host's own** -- its request lacked the SFXRework flag, fixed 2026-11-28, and
  this log now aligns at offset 0: `CAST-BATTERY.md`); the (704,384) copy ran in-game f66–172 (headless
  f85–191 in the run of the day) and the band's readers
  (`00BABDC0`) drew after it on 104 of those frames. `raster.py calibrate --offset 19`: RX2 12/12 on the
  input-matched frames — 108 frames differ in their INPUT, the real battle's camera and targets not being
  the headless stage's. Still open on this item: nothing.
  **Resting: REVERTED** by the wrapper, and checked against the backups rather than its own report: ef407
  ABSENT (no `SpecialEffects` folder, as before staging), the 27 files 30301's revert restores each
  byte-identical to its pre-deploy backup (CSVs, learn lists, scripts DLL, Battle/JournalPatch, the name
  text), `Actions.csv` = `a6bc2de3…` rows 192–195, 30301 unregistered and 30300 kept; `DictionaryPatch`
  holds the same 242 lines, reordered (30300's lines re-appended by the surgical revert). The minted
  Models/Animations trees stay on disk unregistered — inert, as `deploy_field` documents.
  **★ FOLLOW-UP — THE REFRESH LAW, FOLDED INTO THE KIT.** The cast's hidden dependency generalised:
  `headless/stale_census.py` (raster's write-order tracker, all 372 containers, falsifier fired) found
  103 of the 115 op-144 rect pairs read fresh, 9 MIXED (frozen after one decode) and 3 READ_STALE, every
  bad one a band in the later column of the page that reads it. On today's edit surface no stale pair
  has an editable SOURCE, so no "ALSO appears" disclosure was false; the one editable cell on a stale
  pair is ef499's DESTINATION `x512_y256`, and its refusal's premise inverts — repainted offline with
  the key it shows on 23 frames, because the stale decode keeps it. `scroll_blit.REFRESH` carries the
  table, `repaint` says it in the refusal, the acknowledged note, the source disclosure and the
  scaffold, and `scroll_blit_gates.py` S8 re-derives it. The refusal keeps its key: headless is not a cast.
  **★ FOLLOW-UP — THE RENDER-TARGET GUARD, FOLDED INTO THE KIT.** The 15bpp lane's parked READ proof,
  turned into a call-site refusal. Memoria's `SFXMesh.GetTexture` hands a 15bpp key VRAM only as its
  last resort: left of x 384 it is the blur texture, and once an effect has rendered into its DR_AREA
  target (`isCreateGenTexture`, cleared only at the next cast) it is that target. `raster.py routes`
  measured it over all 372 containers, and **all 22 default-surface `direct15` cells (9 containers)
  read NEVER_VRAM** (79 of 87 with every acknowledgement; 6 unread, 2 unported). `summons/render_target.py`
  carries the census, `repaint._gate_render_target` refuses a 15bpp edit there by name, says whether the
  cell's own bytes reach the screen another way (the target's draw reading them at 4/8 bpp,
  as indices: 8 of the 22) and names the cells that draw the target; `acknowledge_render_target = true`
  lifts it. It retrodicts the three 15bpp casts (ef429 never showed, no road; ef446 salmon, fed at
  4/8; ef251 bumper strip, fed at 8/4), and with the key ef429's cast spec rebuilds the cast's exact
  bytes (`2ec7c474…`). Falsifier: `routes --control` holds the flag down on ef429 and the same 58
  reads (f53–110) come back from VRAM. Gates `render_target_gates.py` R1–R6 6/6. The honest limit: 20
  of the 22 refusals name no cell the author can paint, because the kit's static derivation refuses
  most of the target's feeders -- the census measures the depth each is drawn at, which is the
  evidence a draw-side depth channel would need. At Battle Speed ≥ 3 `SFXData.cs:403` sets the flag
  after every pre-recorded frame, so NEVER_VRAM holds on both cast paths and READS_VRAM only below 3.
  **★ FOLLOW-UP — CHANNEL D, THE DEPTH A CELL IS DRAWN AT.** The honest limit above, closed as far as
  the census reaches.
  - **The census.** `raster.py` now records each indexed fragment's CLUT. A second `routes` run over the
    66 target containers (`--no-draw`, under 2 min, SCRATCH `headless/raster/feeds`) reproduces
    `_FEED_ROWS` exactly and splits each feed by CLUT, 371 rows in `render_target._FEED_CLUT_ROWS`. A
    page-level join of mesh keys could not do this: 140 of the 280 feeds sit on a multi-CLUT page.
  - **Calibrated before it was trusted.** Where the static derivation also speaks, depths agree on 13
    cells and differ on 6. Five are 15bpp readers that never read VRAM, over bytes the target's draw
    reads at 8 (the own feed). The sixth is ef499 `x704_y384`, a channel-G column bound at 4 that the
    draw reads at 8; disclosed, not vetoed.
  - **In the kit.** `"drawn"` is a depth source, consulted on the edit surface (not on `bound`).
    Consulting it moves no page and no refusal class: it adds the drawn depth to `depth-unknown`
    reasons and a "a draw this kit cannot attribute samples it" line to displaced ones. Behind
    `acknowledge_drawn_depth` + `expect_bpp` it hands out 187 page names in 52 containers, keyed by
    the draw's lowest-addressed CLUT; a cell drawn at two depths never emits.
    `export-art --acknowledge-drawn-depth` writes them, as commented scaffold blocks, so the first
    build stays a no-op.
  - **The remedy.** 14 of the 22 refusals now name a paintable feeder: 2 outright, 12 behind stated
    keys, all 26 keyed claims resolved through `texel_page`. The other 8: ef381 is a program-VRAM
    writer (5), ef429's feeder is drawn at 4 and 8 (2), and ef447 is a veto (1).
  - **The pre-run** (`drawn_feed_prerun.py`). ef150 `x448_y256` zebra'd with the key changes 549,208
    screen px over 40 of 92 frames, while the feeder drew only into the target. The unedited build
    moves nothing.
  - **Gates.** `drawn_gates.py` D1-D6.
  - **Open.** Screen draws are not censused (`routes` runs `--no-draw`), and no cast has tested a
    drawn page. (The first is closed below.)
  **★★ FOLLOW-UP — THE UPLOAD WALK: A THIRD OF THE SCENERY PAGES WERE READ AND WRITTEN AT THE WRONG
  PLACE.** Found by the screen census's source tracker, which books the container offset every
  LoadImage takes its bytes from. **943 of the corpus's 2,531 id-0 page cells (236 containers; 136 of
  the 272 id-0 pages the default surface hands out) sat 380 to 1,984 bytes too early in the kit.**
  - **The mechanism.** The page pixel stream starts in the id-0 resource and continues in the id-1
    resource behind it. The engine uploads 64×128 units and never splits one across the two: a unit
    that will not fit before id-0's sector-padded end (0x55 fill) starts at id-1's first byte. The kit
    ran one cursor `w*h*2` straight through the pad. `reskin.scenery_pages` now walks units with that
    hop (`PageRect.unit_offs`), `page_cells` takes each cell's unit offset, `id0_splits.hi` is the
    last unit's end.
  - **Measured, not argued.** The walk names the source of all 2,648 measured 64×128 uploads into a
    page cell (2,448 by offset, 200 pages of one repeated byte by identical bytes); the old cursor
    misses 914 (`screen_gates.py` C1, its falsifier). Unit test on a synthetic split container.
  - **What it did.** An export showed those pictures shifted 3 to 15 lines with pad rows on top; a
    repaint landed shifted and overwrote the last lines of the unit before it, in another VRAM cell.
  - **The casts.** No verdict moves: each cast's read was by mark type, orientation, pitch or band
    texture, all of which survive a translation, and U1's 0.97 is the s77 read of logged u,v. But
    these were written at pre-walk offsets: ef407 `x704_y256` (the gain cast, +916 B), ef038's four
    U1 cells (+916), ef211 cast 2 `x576_y384`, cast 3 `x640_y256` and the dome `x704_y384` (+392),
    ef424 `x704_y384` (+408). The specs are re-derived on the walk (re-exported, re-stamped, new
    `*-walk` art; each header says so) except the ef424 pair, frozen since U2 (it no longer builds
    under the adoption either way) and noted; the cast art stays as history, and `u1_cell_probe.py` still
    regenerates cast 1 byte for byte by writing at the offsets the casts used (`CAST_OFFSETS`). The
    gain cast's spec now rebuilds `53d93424…` (was `71d04a12…`).
  **★ FOLLOW-UP — CHANNEL D READS EVERY DRAW, PER PAGE.** The open line above, closed.
  - **The census.** `raster.py routes --draw` renders every frame of all 372 containers (0 errors,
    about 38 min) with the source tracker armed, and books every fragment that samples a texel —
    before the cutout test, changed pixel or not, screen or target — against the upload whose bytes it
    read and the 128-row band of it. `screen_gates.py` charges each to the kit page holding the bytes;
    the kit carries 2,598 (page, cell, depth) rows (`summons/draw_census.py`), and
    `render_target.drawn_depth(effect, cell, page)` answers from a page's own reads.
  - **Why per page.** A per-cell census (the first cut) called 113 of the default pages read at two
    depths; almost all were co-transform cells, two writers' bytes read at two depths. Per page, and on
    the fixed map: 89 of 289 default pages are read at another depth (11 are 15bpp own-feeds the
    render-target gate already states).
  - **In the kit.** Channel D hands out 1,665 pages in 329 containers behind its key (was 187 in 52);
    41 of the old 187 are read on the screen at a second depth and no longer emit. A page read only at
    15bpp emits as direct colour. The other 78 indexed pages refuse an edit at build time, THE
    DRAWN-CONFLICT GATE, lifted by `acknowledge_drawn_conflict` (headless is not a cast); consulting
    the channel still moves no page and no refusal class.
  - **Pre-run.** ef383 `cell.s0.x448_y256`, a page only the screen's draws give a depth to, zebra'd
    with the key: 36 of 36 frames change (1,312,817 px) through its own screen draws, none into a
    target; the unedited build moves nothing (`drawn_feed_prerun.py --screen`).
  - **Gates.** `screen_gates.py` C1-C7 (C1 the page map). `drawn_gates` D3 now reads 335 pages in
    its 62 containers. The render-target remedy is unchanged (2 outright, 12 keyed, 8 no route).
  - **Open.** No cast has tested a drawn page or the conflict gate's premise. (Staged below.)
  **★ FOLLOW-UP — STAGED FOR THE OWNER: THE TWO CHANNEL-D CASTS.** The open line above, one cast each.
  - **The drawn page.** ef179 (Leviathan's full cut) `cell.s0.x576_y384`, the sky-and-sea panel behind
    the creature: no `so` record gives it a depth; the draws read it at 8bpp through CLUT (0,245) on 265
    of the cast's 555 frames. Zebra (`leviathan_drawn.toml`, `8db2eefe…`), offline DIRECT: 263 of 279
    frames change (3,294,148 px), bold horizontal bands behind Leviathan. Bands = the census charged the
    reads to the right bytes; nothing = it did not.
  - **The conflict premise.** ef226 (Fenrir) `cell.s0.x576_y384`: an 8bpp page (`so-page`) every draw
    reads at 4bpp (CLUT 0,244, 57 frames). A plain zebra cannot test it: rows and columns survive a depth
    change, so both readings draw bands. The mark has to differ INSIDE a byte. PARITY ZEBRA: 16-row bands
    of 0xF1 and 0x1F, each other's nibbles swapped. At 8bpp (the export PNG) they are warm grey and
    near-black bands; at 4bpp both are one lit texel beside one clear one, so the element shows a fine
    VERTICAL HATCH and the bands vanish. (`fenrir_conflict.toml`, `467c370d…`), offline SECOND-PICTURE:
    55 frames change (1,061,239 px), every read at 4bpp. At band scale (a 5-px box) the two inks are one
    picture (residual 0.19) and the plain zebra's two are not (1.88); pixel for pixel the two inks are
    complementary combs (1.33), which is why the measure is band scale. Hatch without bands = the
    premise holds; bands = some draw reads the bytes at 8bpp; nothing = the attribution is wrong.
  - **Found on the way.** The kit's static coverage calls both edits 100 % "never-sampled pad, inert at
    run time" (no GEOM model samples either page), while the draw census and both pre-runs have the
    screen's own draws reading them, so the casts test that disagreement too. The first drawn
    candidate, ef406 `x448_y384`, refused by name as a program-scroll DESTINATION.
  - **Staged.** Bench 30301 rows 206 "Stock Leviathan" (vfx 179/179, 7 MP) and 207 "Stock Fenrir"
    (226/226, 5 MP) on Steiniv's Rune, one relaunch for both; both containers deployed into
    FF9CustomMap. The SFX probe is armed (prims), so each cast logs its draws' depths: archive
    `sfxmeshprobe.log` before any relaunch. One revert, newest first:
    `C:\gd\SCRATCH\summon-format\repaint-w6b\revert_channel_d_casts.py`.
  - **Gates.** `screen_gates.py` C8 (each spec rebuilds its pin, carries the pre-run's own mark, refuses
    without its key, and is cast by one bench row; a wrong pin, a stock PNG and a missing row each fail
    it) and C9 (both pre-runs on the staged bytes). `drawn_feed_prerun.py --conflict` is the new mode.
  **★★ BOTH CAST, THROUGH THE IN-GAME HARNESS — BANDS ON LEVIATHAN, HATCH WITHOUT BANDS ON FENRIR.** Not an
  owner cast. The harness took the turns: `channel_d_cast.py` boots one battle per summon on bench 30301,
  commits the row by name (`Session.act`), captures a frame from inside the engine about four times a
  second and copies the probe log out before the game closes. One launch, 162 s, 7/7 checks, both battles
  won, the game closed by the harness. Both verdicts are read off the game twice: the frames, and the s77
  probe's own record of which page, depth and CLUT each draw read.
  - **The drawn page: BANDS.** ef179 `x576_y384`. Bold light and dark horizontal bands lie across the
    sky-and-sea panel behind Leviathan from the first sea shot to the wave (capture frames 032–092 of 152),
    which is the offline sheet's picture. In the log one mesh key reaches the cell, `00B9BD40` (tpage 185:
    x576, y256, 8bpp), through CLUT (0,245), on **265 frames**, f131–410. The census said 265 frames at 8bpp
    through that CLUT, and the pre-run f131–409. No mesh at another depth has a bound that reaches the cell.
  - **The conflict premise: HATCH, NO BANDS.** ef226 `x576_y384`. The dust around the rising rock carries a
    fine vertical hatch whose phase steps at the 16-row band edges, and no light or dark band anywhere
    (capture frames 033–041 of 156): the pre-run's parity row, not its plain-zebra row. In the log the only
    mesh whose bound reaches the cell is `0099BD00` (tpage 57: 4bpp), through CLUT (0,244), on 52 frames,
    f94–460 (census 57; the real battle's camera is not the headless stage's), ten of them wholly inside
    the cell. The two 8bpp meshes on the same page word read u 128–255, which is column 640. Asked for the
    page's own depth, the reader answers REFUTED. So an edit painted at the page's depth did reach the
    screen as a second picture, and THE DRAWN-CONFLICT GATE refuses the right thing.
  - **The static cover was wrong about both, and the kit said so in a build line.** Both builds printed
    "100 % of the edit in the never-sampled pad -- inert at run time". Both edits were on screen. The cover
    is rasterised from GEOM models and cannot see the program's own draws. Fixed: on a scenery row the
    dead-pad line now asks the draw census about the page's own bytes and says "inert" only where no draw
    reads them (`repaint._dead_pad_line`); a creature row keeps the W6a sentence. No emitted byte moves:
    both specs still build their pins.
  - **The cast record rides in the kit.** `render_target.DRAWN_CASTS` is quoted by both key warnings and by
    the conflict refusal, beside `DRAWN_CAVEAT`. The caveat's own limit is what these casts covered: they
    ran at Battle Speed 5 (the pre-recorded path) in a real battle, under a camera and targets the headless
    stage does not have. It is two pages, one cast each, not a licence for the rest of channel D's surface.
  - **Alignment: offset 0, both.** `raster.py calibrate` against the log: ef179 has 103 input-matched frames
    at offset 0 and 1–2 at ±1; ef226 has 214 at 0 and 57 at ±1. On those frames the port reproduces the
    in-game command buffer, 103 of 103 and 199 of 199 scored. The 19-frame lead (Odin's short cut, Shiva's
    short cut) is not a property of every cast. (It was the host's own: `CAST-BATTERY.md`, *The cause of
    the offset*.)
  - **The reader** is `channel_d_verdict.py`, calibrated first on the ef407 gain log, where the answer was
    known: `00BABDC0` at 8bpp HOLDS, 4bpp REFUTED. A UVR row is one mesh's u,v bound, and a mesh is a whole
    page and CLUT, so a page drawn across four cells is inside none of them (Leviathan's reads u 0–255,
    v 0–189). What a log can settle is the other direction: no mesh at another depth reaches the cell.
  - **Evidence** (SCRATCH, not committed): 310 frames, two contact sheets and the per-frame record under
    `repaint-w6b\channel-d-casts\2026-11-28\`; the log is
    `repaint-w6b\capture-logs\sfxmeshprobe.channel-d-casts.2026-11-28.log` (sha `7681a9d6…`). The log the
    install held before the launch (another session's effect 353, 989 lines) is archived beside it.
  - **Not judged.** The owner has not looked. A still frame says the hatch is there and the bands are not;
    it does not say how either reads in motion.
  - **Resting: REVERTED, on the owner's word, the same evening.** `revert_channel_d_casts.py` ran clean and
    was then checked against the backups, not its own report: `FF9_Data\SpecialEffects` is gone again (it
    held only ef179 and ef226), the 27 files 30301's revert restores are each byte-identical to their
    `20261025-005304` pre-deploy backup, and `Actions.csv` is `a6bc2de3...`, rows 192-195. Against a
    snapshot taken just before, `DictionaryPatch` lost exactly the two 30301 lines (`FieldScene`,
    `MessageFile`) and `BattlePatch` exactly the 30301 block; 30300 stays registered. Checked first: every
    file the bench revert overwrites whole still carried the staging deploy's own timestamp, so nothing
    another session wrote was in its way (`JournalPatch` had a later one and identical bytes). Both specs
    rebuild their pins from the repo, and bench rows 206/207 come back with a deploy of the bench. The SFX
    probe is still armed in `Memoria.ini`, as it was before this staging.
  **★★ FOLLOW-UP — THE CAST BATTERY: THE CENSUS AND THE HOST AGAINST THE GAME ON NINE EFFECTS, NOT TWO PAGES**
  (record `CAST-BATTERY.md`; `cast_battery.py`, `cast_battery_score.py`). Log-only: stock casts through the
  harness, no container edited, the s77 probe's log compared with the headless run and the census. 14 live
  casts of nine summon effects: **324 of 324 census rows confirmed (222 distinct), none absent**, no textured
  draw on the scenery surface without a row, the command buffer reproduced on 732 of 732 scored frames, one
  one-frame key on Madeen the only key the game drew that headless did not. The frame offset is a constant
  of the effect: 0 on seven, +19 on four (the three short cuts and Magic Hammer), +28 on Goblin Punch. A
  split on `FixedCameraEffects` was predicted before two of the three sets were cast and Octopus refuted it;
  the mechanism first written for it is retracted in the record. The cause is open, with four host
  differences tried and none moving it. The bench was deployed for it and reverted after.
  **★★ FOLLOW-UP — THE RE-CENSUS UNDER THE FIXED REQUEST, AND THE DICE** (record `RECENSUS.md`;
  `census_dirs.py`, `recensus_diff.py`, `regen_census_tables.py`, `headless/seed_probe.py`). The offset's
  cause was the host's request (`CAST-BATTERY.md`, *The cause of the offset*). All five censuses are re-run
  under the fixed one, 372 containers each, 0 errors, in `-skip-channel` folders beside the old ones. The
  burst's 356 reads were no kit row; 264 containers end 1 to 21 frames sooner; no route, target, feed or
  refresh row appears or goes. Fourteen reads on nine containers moved for another reason: an effect draws
  its random numbers from one generator, a fresh process starts it at 0 (where its first value is 0), and
  each of the fourteen is present under some seeds and absent under others. **A census is one roll.** A
  one-roll regeneration would have turned ef294 `cell.s0.x512_y384`'s drawn-conflict refusal into a licence
  on a read five of six seeds have, so the owner chose a union: every census under four rolls
  (`raster.py routes --roll N`), the draw census under sixteen on the 15 containers a row differed on
  (`deep_rolls.py`), and a row kept if any roll read it, with a mask of the rolls. **The kit tables are
  regenerated from it** (2,603 read rows and 3,432 CLUT rows; no old row lost; no route, target, feed, tile
  or refresh key depends on the roll) and the gates read the new generation (`census_dirs.CURRENT`).
  Nothing moves on the default edit surface; with the drawn-depth key four pages are newly handed out, one
  is newly refused at two depths and seven export in another palette. Every read the 16 archived probe
  logs show is in the tables (`cast_log_check.py`, gate C10: 559 reads, 0 missing), though none of the nine
  logged effects is one of the 15. The rolls are a sample: one read still rests on one roll of sixteen.
  **An open container has since been cast and logged** (`open_container_cast.py`, `RECENSUS.md` section
  11a): nine casts of ef294 in two launches, no read missing against the union (gate C10: 18 logs, 43
  casts, 620 reads). The read ef294's refusal rests on is made by every cast but the first effect of a
  launch, and that one cast shows roll 0's rows. A roll-0-only table would have missed a read on eight
  of the nine.
  **★ FOLLOW-UP — THE SCROLL-BLIT OPEN GAP, CLOSED.** The four cells the headless census saw rewritten with
  no op-144 site (ef226 / ef509 `x448_y384` + `x512_y384`, licensed until now) are rewritten by the
  containers' OWN horizontal-scroll routine: six containers carry it, it takes op 144's arguments and
  issues the two copies through HLE op 7 (tier-r `CALLBACK-OPS.md` addendum 11). Its 11 call sites are
  kit rows (`scroll_blit._HSCROLL_ROWS`, `axis = "h"`), so both cells refuse by name and their bottom
  halves build as the band's source; the 8 new pairs read fresh. Folding them exposed a delay-slot bug in
  the site folder (a stale source y of (480,4) on ef179 / ef406; no op-144 row moved). `raster.py routes`
  now records every executed copy, and gate S7 checks the table against it halfword for halfword: over
  63 containers the executed destinations EQUAL the table's bands. The sources do not -- on 8 op-144
  containers the copies read from elsewhere -- so `SOURCE_UNCERTAIN` names no remedy cell there and calls
  the source a fold. Surface pins 208 cells, 22 / 94 destinations, 21 / 88 sources; S1-S8 8/8.
  **★ FOLLOW-UP — THE FLIPBOOKS MEASURED.** The 8 wrong sources are not misfolds of one band: each of those
  bands scrolls a different band-sized TILE on different frames. Attributing every executed copy to the band
  whose scroll shape it has (115 bands read exactly their fold, which validates the method), the 8 carry
  107 measured tiles (`scroll_blit.TILES`), and with them the executed sources equal the table's halfword
  for halfword on every container. Remedies and source disclosures there name the tiles' cells again. No
  default-surface cell is touched -- the affected cells sit behind the acknowledgements -- so the pins hold.
  **(2) SHOULD THE GAIN HALF BE DECLINABLE?** ~~Today `texel_page` / `export_art` / `build` hard-code
  `EDIT_CHANNELS` and the one new CLI flag only WIDENS the surface.~~ **★ DONE — DECLINABLE, AS A
  PARAMETER.** `repaint.READINGS` names the two readings: `effective` (`EDIT_CHANNELS`, the default,
  unchanged) and `bound` (`LICENSED_CHANNELS`, the cell each record BINDS). `channels=` is threaded
  through `texel_page` / `export_art` / `build`. The spec is the source of truth (`[reskin] readership =
  "bound"`, written live by `export-art --readership bound`). `--readership` on plan/build/verify/deploy
  is a CHECK that refuses a mismatch, and art exported under one reading refuses to build under the
  other (READING DRIFT). On `bound` a gained cell refuses with its pre-adoption reason plus a line saying
  the default would license it. 54 of the loss half's 55 names are pages again, behind the W6b-3 (iii)
  second-array gate. Gate `readership_gates.py` D1-D6:
  - D1: identity-forced effective == bound, pages and export-blocking refusals, **372/372**; unforced
    the two differ on 36.
  - D2: `texel_page` on both readings, every name, 372/372.
  - D3: `export_art` on both readings, 372/372.
  - D4: ef407's cast spec still rebuilds `71d04a12…` by default and refuses `x704_y256` on `bound`. Its
    loss cell `x640_y384` splices the same bytes on both readings once acknowledged.
  - D5: the CLI.
  - D6: 29 containers resolve different names (72 bound-only, 52 effective-only, 43 GAINED). Of the
    55 loss-half names, 54 are pages on `bound`; ef227 `x448_y256` refuses there
    `same-bytes-two-depths`, because its bound readers state two depths.
  The walk takes ~17 min. D2 memoises `scenery_surface` on its exact arguments, since each
  `texel_page` call re-derives it.
  Found on the way: monkeypatching `RP.EDIT_CHANNELS` no longer re-aims an entry point, because the
  defaults bind at definition time. The two tests that did it now ask for the reading by name.
