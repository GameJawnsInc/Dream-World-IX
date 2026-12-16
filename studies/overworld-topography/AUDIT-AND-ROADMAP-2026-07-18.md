# Overworld adversarial audit + exploratory roadmap — 2026-07-18

> **What this is.** Two multi-agent workflow runs (137 Sonnet agents, ~14M subagent tokens) executed 2026-07-18:
> **Phase 1** adversarially audited the entire overworld knowledge base — 260 falsifiable claims extracted from
> five doc layers (the coast-mosaic memory law index, the interior-topography memory + study README, the misc
> overworld memories, the docs/skill layer, and the code's own self-claims), clustered into 14 subsystems, attacked
> by one auditor per cluster, every alleged defect re-derived by two independent skeptics (many re-ran the study
> scripts against the live install). **Phase 2** swept six lenses for next work (pendings ledger, unexplored stock
> data, verb-fidelity gaps, audit repairs, engine candidates, player value), merged 113 raw candidates to 28,
> scored each with four judges (feasibility / player-value / fidelity / leverage-risk), and tiered them.
>
> Status ledger: `[ ]` open · `[x]` done (update in place as items land).

---

## Phase 1 — audit scoreboard

**260 claims: ~205 held outright · 20 defects confirmed 2-2 · 19 split 1-1 · 13 allegations rejected · 3 unverifiable offline.**
The mechanisms, gates, and constants overwhelmingly survived; the recurring defect class is **measured numbers and
status framings that don't reproduce from the scripts that supposedly produced them**. The study-arc corollary of
the GUI study's docstring law: **a number without a rerunnable script is a wish.**

| Cluster | claims | held |
|---|---|---|
| Coast Ladder & Open-Water Mechanics | 24 | 21 |
| Beach Shape, Foam & Beach-Mint | 23 | 17 |
| Ground Families & UV-Translation Laws | 19 | 9 |
| Coastal Cliff-Wall Texture Constants | 9 | 6 |
| Interior Massif & Mountain-Wall Organization/Carry | 29 | 22 |
| Interior Topography Census, Terrace & Canopy | 18 | 13 |
| Transplant Growth-Cuts, Weld/Hairline & Donor-Carry Gates | 28 | 25 |
| Fuse Law, Multi-Cell Census & Continent Composition | 9 | 9 |
| Disc-Mirror/Two-Tree & Cross-Cutting Status/Dead-Ends | 18 | 18 |
| Overworld Entrances, Nameplate & Navimap | 11 | 8 |
| Ground-Query, Movement-Legality & Walk-Trap Engine | 24 | 19 |
| World Dispatchers, Encounter Tables & Minimap Arming | 14 | 11 |
| Vehicles, Boats, Chocobo & F6 Vehicle/Actor-State | 21 | 20 |
| Terrain-Authoring Reshape Law & Engine Guards | 13 | 7 |

**What survived (worth stating):** the whole fuse/continent cluster, the whole disc-mirror/two-tree cluster, 25/28
transplant gates, 20/21 vehicle claims, the full per-family UV-translation offset table (reconfirmed to 5dp by
independent probes), the beach translation law, the ground-query registration-order core, walk-legality, the
ensemble/free-ride mechanism, the MOD-OVERWRITE gate, and every recorded dead-end.

---

## Phase 1 — confirmed defects (20, all 2-2 verified)

### A. The one code bug — FIXED
- [x] **`pack_cell_tag` masked z to 7 bits; the engine masks to 6.** `entrance.py` packed `(cell_z&0x7F)<<8` but
  ff9.cs `WorldEvent` builds `z<<8 & 0x3F00` — entrances at `cell_z ≥ 64` (southern half of the map) could never
  fire. **Fixed on master `2b73900`** (2026-07-18, same day, own task session).

### B. Numbers that don't reproduce (the "748/0" class)
- [x] **Canyon "748 wall tris map-wide, 0 coastal"** — `family_wall_envelope.py`'s tally only sums the **top-8
  specimen blocks per family** despite the census loop scanning all 260. Literal re-run: 231/0. Two independently
  written true full-map sweeps both converge on **~655 tris, ~1–3 borderline-coastal** (negative-y, likely interior
  gorge). Git archaeology: the 748/0 figure was *never* reproducible from this code+data. Frozen into the
  coast-mosaic memory, CLAUDE.md Frontier, this study's README (~L836), and the `grassland.py:101` comment.
  **The WALL-CONTEXT LAW's direction survives** (canyon drastically less coastal than grass/desert/snow ~97–99.7%),
  and both refusal gates are correctly wired (`island.py:249`, `transplant.py:493`).
- [x] **Snow "733/733 coastal"** — literal re-run: 272/8; true full-map: **1019/1016 (99.7%, not literally all)**.
  Max face height 5.73u does reproduce exactly.
- [x] **EXACT-PIN "60/63"** — exists only as a prose comment (`uaho_probe_panel.py:174`) citing itself; no committed
  script computes it (the script's `n_snap` counts a different, later operation).
- [x] **NO-FREE-MESA "74–95% high rim"** — no committed script computes it; the nearby ~74% in `crag_anatomy.py:20`
  measures a different quantity (course-weld fraction). The qualitative law itself is well corroborated.
- [x] **BAND-SWEEP "exactly 4.0 tiles / v 2.5–3.3 rows"** — no committed script computes the continuous spans;
  `uaho_flow_anatomy.py` prints discrete touched-tile sets (columns do cluster ~4; rows read as 3–4 discrete bins).
- [x] **Rock-tile base band "564/585 (rows 7–10 × cols 6–9)"** — 564 actually equals rows 9+10 summed across ALL
  columns; the stated rectangle sums to 556/585. Headline counts (8945 groups / 13929 pairs / 86 tiles / crest
  950/1006) all reproduce exactly.
- [x] **Wall foot-weld "~100% (15/15, 13/13, 19/19, 27/27)"** — those four are real but are the strongest cases;
  block (21,14) is **0/5** and (13,5) is 9/11. Course_vert_share=0.0 and crest 0/57 reproduce exactly. *(split 1-1
  on "acknowledged", confirmed as cherry-pick)*
- [x] **GORE-PANEL "residual p90 ≤ ~25px"** — re-run: 9 patches (vs "~8", fine), cut meridians 120°/270° match, but
  measured patch 3 has **u-residual p90 = 40px** — a real counterexample among the law's own specimens.

### C. Superseded laws still live in the canonical layer
- [x] **RING LADDER "exact fixed order"** — the kit's own later map-wide census admits the lawful **{sea1,sea5}**
  adjacency (sea3 skipped): `coastmorph.py:2820` `_LAWFUL_ADJ`, memory L2796. The LAW INDEX entry (L19) and
  `coast-laws.md:24` still state unqualified exact order. *(the index entries confirmed; the memory-body variant split)*
- [x] **MOAT LAW v2 labeled "final form"** — the "final form" label belongs to the **VERGE RULE** (2u topo-49
  relabel), not the superseded ~4u clearance; and `references/terrain-entrance.md:78` still prescribes "clip the sea
  mesh at the coast outline," which the FULL-CELL SEA REVELATION replaced.
- [x] **SHAPE-CLASS gate docstring** (`coastmorph.py:1259`) still carries the "+46% nose" framing that the 32-run
  re-census diagnosed as a pocket misread (the memory's LAW INDEX itself is correct). *(split at index level,
  confirmed at docstring level)*
- [x] **ONE GLOBAL WINDING FLIP is a dead law** — lived only in the abandoned `bay_warp` warp experiment; shipped
  `transplant.py` performs only det=+1 rigid rotations that can never flip winding. The LAW INDEX presents it as a
  durable principle for carried geometry generally.
- [x] **STRICT SHORE donor table stale vs its own tool** — under today's `cut_census`, donors (8,16) and (7,15)
  return **zero** ok cut lines, and (16,17)'s in-game-proven line 1056 now trips `conforming-on-line` (a risk added
  seven commits after the table was minted). *(split 1-1: the build it blessed remains proven; the table is stale)*

### D. The engine is sharper than the docs
- [x] **GHOST-4078 is not "invisible to every query"** — live engine paths set `WMPhysics.IgnoreExceptions=true`,
  re-enabling 4078/4088/2040 as hits: the **per-frame ground snap for every non-controlled actor** (ff9.cs:5116),
  the overworld-entry fix-up `w_movementChrFixBug` (ff9.cs:4666, every entry), and
  `w_movementChrVerifyValidCastPosition`. Matters for followers/co-op ghosts on custom ground.
- [x] **Mesh scan order has real exceptions** — block 219 (Water Shrine) early-returns after Object/Terrain/Sea3/4/5
  (WMWorld.cs:569); volcano blocks insert VolcanoCrater/VolcanoLava **before** Beach1 (WMWorld.cs:606). The
  placement simulator's "universal" order is right everywhere else.
- [x] **F6 vehicle allow-list: 9009 is NOT crash-safe in shipped code** — `VehicleAllowByWorld` is exactly
  {9002, 9010, 9011}; 9009 defaults FootOnly; forcing needs the separate default-OFF `_vehicleForceAll` "may CRASH"
  toggle. The vehicles memory claims otherwise (a 2026-07-08 in-game note says forcing 9009 didn't crash — reconcile
  docs vs dict, see roadmap).
- [x] **Navi-map markers: `ff9.navipos` locIds 49–53/59–63 are all-zero in BOTH map dimensions** — the bit math
  (base 736, bytes 92/94/96/98) and the 63→49 Chocobo's-Paradise alias verified exactly, but a revealed custom bit
  in that range has no coordinates to draw at. **Re-scopes any custom-marker plan.**
- [x] **Special/friendly pack empty slot is `0xFFFF`, not the documented 0** — OVERWORLD_ENGINE.md:949 says "0 =
  empty"; the kit's own `SPECIAL_EMPTY = 0xFFFF` (`worldpack.py:39`) and the real disc bytes (65535 everywhere) agree
  against the doc.
- [x] **Stale `ff9.cs:7141` citation for `w_nwpHit`** — s39's insertions moved it to ~7221; the stale line is baked
  into `terrain.py`'s module docstring, the terrain memory, and OVERWORLD_ENGINE.md:462.
- [x] **Disc-4 selection isn't "purely" SC≥11090** — `WorldConfiguration.GetDisc()` first checks the config-driven
  `_customDiscModifier.HasCondition` override, then falls back. *(split 1-1 — arguably a Memoria-config nuance)*
- [x] **Navi arming nuance** — 9002 truly never arms; 9000/9009 arm unconditionally; but **9005 arms conditionally
  on ScenarioCounter==9605** (the memory does scope 9005 separately; the "every… unconditionally EXCEPT 9002"
  shorthand is what's wrong). *(split — partial strawman)*
- [x] **world-reclaim streaming-site line cite wrong** — `IsSea` gate confirmed at WMWorld.cs:495 and **:1250**
  (not the documented :1180); mechanism itself fully verified, incl. `[NonSerialized]` and no downstream gate.
- [x] **terrain "591-up/0-down" winding figure** is block-(16,14)-specific, presented as general. The other three
  reshape "mesh bugs" verified solid (incl. live byte-identical boundary test across (2,7)+(2,8)).
- [x] **LOAD-BEARING RULE mechanism nuance** — "overlay loses the raycast" is the wrong mechanism: a render-only
  overlay is simply **never registered** in ActiveWalkMeshes; and overriding the Object part on a block whose stock
  prefab carries a real ObjectForm1 (town blocks) is a genuine walkability edge the universal framing misses.
  *(rule-of-thumb stands; split on the restatement, confirmed on the mechanism claim)* — **FIXED 2026-07-19**,
  both halves source-verified against the engine (not transcribed): `WMBlock.ActiveWalkMeshes` serves only
  Form1/Form2 lists, and `RegisterBareObjectOverride` (`WMWorld.cs:831`) calls `AddForm1Transform` but never
  `AddWalkMeshForm1` (`:846`) ⇒ non-registration, no raycast contest. The town-block edge is real and now
  documented with its selector: `:556` (`prefab.ObjectForm1` → `RegisterBlockComponent(form1: true)` → the
  override replaces `mesh` at `:790` and IS registered at `:813`) vs `:563` (bare → render-only). Corrected in
  the skill reference `terrain-entrance.md` and memory `project-ff9-overworld-terrain-authoring`.

### E. Precision nicks in the cliff/wall constants *(mostly split 1-1 — real data, arguably in-tolerance)*
- [x] Desert top-edge V is **not** zero-spread (IQR 0.018–0.029 across topo45/46); grass/highland/topo-27 genuinely
  are exact. Medians all reproduce (0.8926 / 0.8721 / 0.9443 / ~0.39).
- [x] Per-column lip anchor: (7,17) and (16,17) — 2 of 5 specimens — carry a small minority (6.7% / 2.6%) of
  off-band V values (0.8936/0.9219) on frame-edge verts, some at the waterline.
- [x] On-grain gate: code enforces **8.0u** (`island.py:352/594/611`), the law says "~6.6u".
- [x] Topo→family partition covers **35 of 37** ids — topo 38 (bare dirt hillsides, 3119 tris / 52 blocks) and
  topo 51 (stream) are unassigned extras.
- [ ] LOOK-FAMILY / ISLAND COROLLARY headline numbers reproduce almost exactly (14 components, one continent with
  high_a 31.6k / esc 211k); the splits are scope-phrasing.

### F. Unverifiable offline (trusted on their playtest record)
COL-FREEDOM's in-game invisibility; its row-swap converse (the pale off-course square); NO-ENCLOSED-DUNES under the
census 2000-cell cap.

### G. Rejected allegations (13 — the skeptic system working)
(7,17)-only-beach ×2, HUG LAW drift ×2, the 44-donor/block-219 claim, `mint_landmass` naming nit, VertexDisplace
envelope, step-ceiling 2.34375u, topo-13 shelf pinning, GROWTH CEILING skill restatement, mesh-precedence
restatement, WORLD09 roster claim, terrain-entrance 4-bug restatement — all died as strawmen, misreadings, or
caveats the source already carries.

---

## Phase 2 — the roadmap (28 candidates, 4-judge scored, synthesis-tiered)

Judge key: `feas`=feasibility/cost · `play`=player-visible value · `fide`=fidelity north-star · `leve`=leverage/risk.

### DO-NEXT
- [x] **Re-census wall-envelope map-wide, fix canyon/snow figures** (6.75: feas 9 play 1 fide 8 leve 9) — extend
  `family_wall_envelope.py`'s tally to all 260 blocks, inspect the ~3 flagged canyon-coastal tris, correct every
  citation. Root-causes 5 confirmed findings at once. Offline, zero risk.
- [x] **Doc/citation corrections batch** (5.5: feas 9 leve 9) — the ~18 stale passages from Phase 1 §B–E above.
  Zero player value; hardens the layer every future session reads.
- [x] **Fix pack_cell_tag's cell_z 6-bit mask** — landed on master `2b73900`.
- [x] **Auto-run world-mirror inside the deploy writers** (6.5: leve 8) — **DONE 2026-07-19** (`b7d2435`): all 14
  worldmap-writing verbs tail-call `discmirror.auto_mirror`; `--skip-mirror` opts out; standalone verb unchanged.
  Two adversarial review rounds hardened the design: auto_mirror consumes the actual written `Path` returns (a
  mocked hermetic test is inert by construction — the first draft could mirror the LIVE install from a unit test)
  and `mirror(cells=)` scopes the auto path to the cells written this call (no more whole-tree clobber of
  hand-authored disc-4 divergence). 23 regression tests incl. the reviewers' own reproductions; suite 3717 green.
  **Live check ★ DONE 2026-07-19**: the comp20 bench+carve deploy was the maiden run — 36 files cell-scoped to
  Disc4, inner-writer skip + one CLI pass exactly as designed, playtest clean.
- [x] **Grow the massif `--donor` library past 3** (6.75: feas 8 fide 8) — **census DONE 2026-07-19** (`ef31e18`,
  `donor_qualify_scan.py`): 87 rock components map-wide; sanity anchors reproduce all 3 known donors exactly;
  **7 new structurally-qualified candidates**; **comp20 (12,16)-(12,17) passed EVERY offline gate incl. a full dry
  carve** (bench r48/seed42, cleaner than the original Uaho numbers) → **★ IN-GAME PROVEN 2026-07-19 ("looks
  good", first-deploy pass): the 4th qualified `--donor`** — bench at (448,−1216) blocks (6-7,18-19), massif at
  (450,−1216) rot 180°, teleport (412.5,−1215.5), kept deployed. New laws: THE CONTINENTAL ROCK NETWORK (comp0 = 56% of all map rock, 66 blocks, disqualified
  by 36 nested rings incl. an unowned aperture) · THE DRY-CARVE ZIP GATE is a third independent filter (comp10
  passes structure+footing, fails the zip annulus). comp9 (multi-block span) + comp10 (zip notch) = rescue
  follow-ups.
- [x] **Decode the remaining discmr.img pack sub-tables** (6.75: fide 9) — **DONE 2026-07-19** (`3e4f797`,
  `discmr_subtables.py`, all 67 tables): **the ModelSea question is CLOSED negative** — table 66 loads but its only
  consumer is empty commented-out code with zero call sites (the rendered sea = `SeaBlockPrefab`), so `world-water`
  keeps its real-block byte survey as ground truth. The real find: **41–52 = twelve LIVE per-WorldEffect
  ambient-SPS effect-area tables** (64B sentinel-terminated records — a future authoring surface, needs full-pack
  repack for count changes); ColorTable(5) dead + superseded by `WeatherColors.csv`; AnimationTable(6) live for
  exactly the 2 beach foam-scroll speed fields; 32 dark unlabeled tables (8–40 minus 37); every live table
  byte-identical across discs. OVERWORLD_ENGINE.md's pack section corrected accordingly.

### SOON
- [x] **Resolve ground-family + ecotone decode gaps** (6.0) — topo-16 dirt has no translation formula; canyon's
  un-chased 3rd v-level; topo 7/62 lumped with 49 unconfirmed; the earmarked 5dp ecotone strip decode. **Gates** the
  ensemble-carry and mixed-biome items below — sequence first. — **★ ROUND 1 DONE 2026-07-19**
  (`3f99959` study + `b5bb1a7` productization; full record →
  `studies/overworld-topography/GROUND-FAMILY-DECODE-2026-07-19.md`). 6 decode lanes × 3 adversarial lenses
  (REPRODUCE/METHOD/OVER-CLAIM) + a completeness critic; 25 agents, 0 errors. Shipped: **the `wall_coastal` gate
  was failing OPEN** — `island.py` tested `is False`, so the *unset* key on scrub/brush/dunes returned `None` and
  every unmeasured family was silently ALLOWED to mint an island (its sibling `transplant.py` was already
  `is not True`); now fail-closed at both chokepoints · scrub=`False` (touches topo-58 exactly ONCE map-wide),
  dunes=`False` (ZERO topo-58 edges anywhere), brush deliberately UNSET → fail-closes · the new **`STRIPS`
  table** (grass|desert `du=0.52442,dv=-0.04687`; desert|dunes `du=-0.13476,dv=-0.09863`), which **corrected a
  shipped earmark whose dv was off by exactly one row pitch** — minted THE UNION METHOD (a single-side fit ties
  between row alignments because B's row0 is 1 texel shorter than rows 1-3) · `MOUNTAIN_ROCK_TOPOS` {49,7,62}→{49}
  (7 = flat walkable ground, 62 = steep stream-bank; absent from all 4 qualified donors, A/B-proven no-op:
  Uaho byte-identical, others identical refusal) · two corrected tallies (desert 12/13→**19/20 map-wide**; the
  canyon wall figure wrong a SECOND time — **594 of its 655 tris are topo-49 MURAL**, true wall = 60 tris/8 faces).
  New laws: **A UV-RECT COUNT IS NOT A TOPO COUNT** · **naive global-pooled min/max over specimens is unsafe**
  (broke in 3 lanes). ⚠ Deferred to round 2 (in flight): brush's `wall_coastal` (its n=1 open-sea face is *weaker*
  evidence than the scrub face just refused — an inconsistent bar), a canyon 2nd wall constant (43 tris, too thin),
  **topo-16's write-up** (cross-lane defect — its "unrecorded" zones are byte-identical to this round's own strip
  catalog), the **"secondary mains rect"** phenomenon, the **strip PLACEMENT policy** (the real remaining
  dunes-carry blocker — a proven rect is not an authoring recipe), and the **visual modality** (zero offline-eye
  renders ran).
  **★ ROUND 2 DONE same day** (`314f13a`; 5 lanes × 3 lenses, 20/21 agents — **no shipped-code contradiction**,
  round 2 cross-checked shared objects between lanes *before* publishing, exactly what round 1 failed to do):
  **brush SETTLED `False`** — the cross-block-aware adjacency scan (the blind spot every wall figure in this arc
  shared: within-block edges only) was built and run map-wide, adds **zero** new evidence for brush/scrub/dunes
  while proving itself non-null on the desert control (+9/1838 tris); brush and scrub **tie at one open-sea face
  each** and both fail the canyon bar. No family carries an unset `wall_coastal` any more · **topo-16 CLOSED as a
  SEAM-DRESSED ground** — 100.0% zero-residual decomposition into desert mains (36.5%) + both shipped STRIPS
  entries (50.2%+13.3%), independently re-derived and byte-identical at 5dp; its strip choice tracks its real
  neighbour (all 56 desert|dunes-strip tris sit in exactly the 4 of 6 blocks containing dunes); belongs in
  NEITHER table · **a genuinely NEW second desert ground rect** `du=0.85058 dv=-0.11425` (5-block cluster,
  proven-5dp, matching none of 21 catalogued regions; **not** the edge decal despite u-origins 0.85058 vs
  0.85059 — a >0.2 v-gap, a coincidence that cost a round) shipped data-only as
  `grassland.DESERT_MAINS_SECONDARY`, its "geographically isolated" framing STRUCK (block (13,4) is
  PRIMARY-exact and borders the secondary cluster — the rects interleave). **It surfaced as an apparent CONTROL
  FAILURE: read a control failure before you explain it away** · **the OFFLINE EYE ran for the first time in
  this arc's ground-family work** and immediately paid — grass|desert reads as an ordinary hard jigsaw boundary
  with NO visible blend ribbon (placement likely cosmetically free) while **desert|dunes shows a genuine soft
  halo (placement matters)**, which narrows all remaining work to desert|dunes; correction from review: the
  decal's "~47% mainstream" conflated block-INCIDENCE with AREA share (~13% of desert tris) — incidence ≠ extent.
- [x] **The ecotone strip PLACEMENT policy (desert|dunes)** — **★ BLOCKER CONSUMED 2026-07-21 by the real-scale
  mint** (`dunes_field_mint.py`, deployed). THE DUNES SIZE-CLASS LAW's whole-stamp unit dissolved the placement
  question: at ≥130-cell scale the entire boundary is real comp[1] boundary, so a bijective **k=0 identity**
  transform CARRIES the ecotone rows VERBATIM — no synthesized placement is spent at all (the round-3 BFS emitter
  is retained as a never-invoked residual fallback). The frozen eye (`dunes_mint_eye.judge`) lands byte-identical
  to comp[1]'s self-test (M1 5.076 / M2 0.3636 / M3 0.7536·5·hole / M4 0.0), 18/18 gates, deployed both discs at
  ~~census centre (608,−1376) r56 s2~~ → **RE-SITED 2026-07-21 to the IN-GRID stamp site (1248,−1184) =
  block (19,18), r56 s2, k=0, blocks (18–20,17–19)** — the census centre was block rows 20–22, OFF the engine's
  24×20 grid (THE GRID-BOUNDS INCIDENT; the vacuous open-ocean check off the map edge, caught by the debug-menu
  teleport bounds. Gate productized: `mesh.require_block_in_grid` at build_landmass + the deploy write funcs +
  single-source `24,20`; `tests/test_world_grid_bounds.py`). The eye numbers are unchanged (verbatim k=0 =
  site-independent). THE SIZE-CLASS LAW is SATISFIED. The two design reports were
  reconciled empirically (census owns siting, stamp design owns the strict dilate3 margin — r48 fails it, r56 k=0
  clears it). One honest deferred limit: 10/279 dune-crest tiles (off-rect atlas region) not reproduced by the
  generic `assign_mains` interior — the design's flagged dunes-2×2 gap. Full record: `GROUND-FAMILY-DECODE-2026-07-19.md`
  §Round 5 (cont.). Awaits the single playtest. — *original blocker history below, kept:*
- [ ] ~~(historical)~~ Depth-alone determinism is FALSIFIED (0.5–3.1%
  purity); the real structure is a locally-alternating small-step **dither** (|Δrow|=1 dominant, negative lag-1
  autocorrelation, adjacent-same-row 9.8% vs a 25.2% shuffled baseline) riding a soft family-relative bias — but
  the recipe is speculative: unimplemented, unrendered, untested. Unexplained: grass|desert's row marginals
  reject uniformity (χ²=11.92), desert|dunes' do not (χ²=1.62).
  **★ ROUND 3 RAN IT — result INCONCLUSIVE** (`dunes_strip_emitter.py`). A real seeded BFS emitter
  (per-touch-category empirical PMF × the measured |Δrow| prior) reproduces the aggregate dither
  (same-row 9.8% vs stock's 9.8%). It was initially judged FALSIFIED on a tight unshaded render —
  **that verdict is RETRACTED**. ⚠ **THE INSTRUMENT WAS NEVER CALIBRATED** (`render_calibration.py`,
  prompted by the user spotting hard edges in the render's own STOCK panel): rendering 100% unmodified
  stock at the same settings shows *pure stock desert* as a blatant repeating square grid (2.3×
  edge-enrichment on the 4u lattice — FF9 ground IS a 4u mosaic, so 32× unshaded exposes the lattice
  everywhere), and the missing **STOCK-vs-STOCK** control shows four *unmodified* desert|dunes windows
  spanning smooth-organic (18,3) to distinctly boxy (13,12). **Stock varies against itself as much as
  synth differed from the single stock window it was compared to — the test had no resolving power.**
  Builder + 2 judges + orchestrator all read "stock curves, synth staircases" into a panel where stock
  does no such thing. **NEW LAW: CALIBRATE THE INSTRUMENT BEFORE YOU JUDGE WITH IT** — render known-good
  stock through the same pipeline and establish how much stock varies against ITSELF before calling a
  synthesis different. (Same class as the GUI study's "an empty tempdir is not a clean room".)
  **★ THE CALIBRATED RE-RUN** (`dunes_strip_emitter_v2.py`) puts a real NULL in the sheet — TRANSPLANTS
  that lay one cluster's GENUINE stock rows over the render window (31 samples), scored by mean
  |Δ luminance| between adjacent strip cells: STOCK 5.01, **null band 3.83–5.85**, SYNTH 5.33,
  **emitter 20/20 seeds INSIDE (4.62–5.62)**, iid-random 4.49 inside, and **all-row-0 = 0.00 the ONLY
  one OUTSIDE**. So the emitter is inside stock's own range (the FALSIFIED verdict is contradicted, not
  just unsupported), and **round 3's eye had the controls BACKWARDS** — it called all-row-0 "closest to
  stock" when that is the single detectably-wrong assignment. **ROOT CAUSE of the whole episode: the 4
  strip rows differ in mean brightness by only ~5.9/255 ≈ 2.3%** — nearly the same tile, so no
  assignment can look very different, which is why every variant matched at normal zoom.
  ⇒ **the dunes-carry blocker shrinks from "a placement policy must be solved" to "it must merely be
  NON-DEGENERATE"** (the emitter qualifies; only all-one-row is out of family). ⚠ Limits: the metric
  cannot separate the emitter from iid-random ("not worse than stock" ✔, "better than random" ✘), and
  the emitter's lag-1 miss (+0.073 vs −0.423) is a real structural difference it does not capture.
  **The round's real prize is the discovery that explains the failure: the 4 strip rows are NOT abstract
  dither buckets — they are a literal hand-painted 4-step dune COVERAGE-DENSITY gradient** (row0 ≈20%
  dune blobs on desert red → row3 ≈80%+ dense mottling), seen for the first time in an atlas crop. Per-cell
  sampling fails *because* adjacent cells must cohere into a spatially smooth density gradient.
  **NEXT DESIGN (named, not attempted):** sample one CONTINUOUS scalar coverage field along the seam,
  interpolate spatially, snap each cell to the nearest row — then re-run the same tight-zoom render against
  the same specimen + controls before touching shipped code.
  ⚠ **And a stakes-lowering finding:** at wide and medium zoom *all four* variants (incl. both wrong
  controls) are near-indistinguishable — the strip is a 1-cell trim and the silhouette is set by the mains
  geometry beneath. Whether a full placement policy is needed for a shippable mint is now itself open.
  Nothing shipped to `ff9mapkit/` from round 3; the emitter is a documented negative result.
  **★ ROUND 4 (2026-07-19): the named coverage-field design was BUILT and REFUTED AS A MECHANISM**
  (`dunes_strip_emitter_v3.py` — calibration discards the diffusion at iters=0 for both quantizers; the
  iid+non-negative-diffusion family is structurally incapable of anti-correlation, same-row floor ~25% vs
  stock 9.8%; the snap variant's lag-1 sign flips between calibration and validation). The mint keeps the
  round-3 BFS emitter (same-row 9.77% == stock). The blocker remains lifted at "non-degenerate"; the first
  dunes MINT itself ran a 4-rung calibrated-EYE ladder the same day — full record in
  `GROUND-FAMILY-DECODE-2026-07-19.md` §Round 4.
- [x] **Screen remaining beach/snow/canyon coastal donors** (6.25) — only (7,17)/(10,17) proven of ~44 beach-bearing
  blocks; the realistic beaches-on-our-islands path now the mint ladder is dead. (Canyon expected near-empty per the
  re-censused wall envelope.) — **★ DONE 2026-07-19** (`donor_retile_screen.py`, round 4): **47** beach-bearing
  blocks (corrects the earmark) → 40 windows → desert **6/40** (the proven (7,17) + 5 new; best = **(8,17)+2×2
  auto**, 3-block self-contained; (13,10) is the 1 STRIPS-PARITY window); **snow 0/40** — 35/40 via sand_fam (snow
  has no SAND_BANDS entry) and **5 topo-33-only frozen-shore windows via the separate unclassified-content gap**
  (topo 33 = a distinct unmeasured family, parallel to topo-16 dirt); canyon tallied-only (wall_coastal). New snow
  candidates need a NON-beach coastal scan — a different enumeration, still open. **→ the (8,17)+2×2 carry is
  DEPLOYED 2026-07-20 at (11,18)+2×2** (the 3rd retile carry; teleport (778.5,−1196.5), A/B donor (586.5,−1132.5);
  playtest pending). En route: **THE DEGENERATE-SAND GUARD** — 3 donor sand tris straddle two grass cap_land
  sub-pins that collapse onto desert's single cap row → zero-area UV → texel banding; fixed by
  `strip_aware_retile.DegenerateSandGuardRetile` (study-local subclass; ⚠ the bare CLI `--ground` path has no
  tweak hook and WOULD REINTRODUCE the bug — deploy via `deploy_donor_8_17_desert.py` until the flagged shipped
  fix lands); + the CLI defaults trap (--shift auto/--land-margin 2 fail 4 gates on this donor — explicit
  `--shift 0,0 --land-margin 0` required); + SITE POLICY (user decision 2026-07-20): pre-reset content homes are
  NO LONGER RESERVED — only live content blocks placement. **★ IN-GAME PROVEN 2026-07-20 ("looks and walks
  verbatim")** with two findings: (1) the settlement/cave Object wears grass-cliff art — the shared world-Object
  atlas is untouched by ground retiles; an OBJECT-family translation is an undecoded surface (recorded caveat,
  user called it expected); (2) missing sea tiles — `beach_island_sea_patch.py`'s dense census found the REAL
  holes in block (12,18) x[777.5,790.5] z[-1197,-1182.5] hugging the free-ridden Object footprint (the reported
  ~(763,-1216) point itself is covered, refuted at 0.2u), and they are **GENUINE STOCK HOLES** (0/10 covered at
  the donor's home; the engine grounds per CONTAINING block only — the neighbour-cover hypothesis refuted) →
  patched with the mint sea-plane (10 tris topo 57, ONE Sea4 file + mirror; 0.1u block census 305→0 misses,
  boat-legal) **★ DEPLOYED 2026-07-20, re-test pending**. En route laws: a census over DEPLOYED files must model
  the Donor.txt FREE-RIDE parts (the deploy gate's "miss=3 inherited=3" both over- and under-counted; the shipped
  in-memory census gate does NOT share this blind spot — it censuses pre-write soups); + a LIVE field-entrance
  tile (event=1, area=0, topo 55) free-rides on the Object — flagged report-only, untested whether it can fire
  at the new location. **FINAL (2026-07-20): the sea patch's own ladder closed in-game** — v1 z-fought (coplanar, THE SEA-LAYER LAW: all sea layers Y=0, coexistence = disjoint plan coverage) → v2 refused (reopened 15 sub-0.1u holes in blanket-dropped margin cells) → v3 fine-clip+shave CRASHED the s34 loader (**THE FLAT-MESH INVARIANT**: verts==idx or RegisterBlockComponent aborts LoadBlocks — the 'pale tiles everywhere + relocated spawn' incident; the debug-DLL rebuild was exonerated by forensics) → flat v3 ★ IN-GAME CONFIRMED (z-fight gone, navigable, spawn normal). **The (8,17) beach-island rung is CLOSED**; the entrance tile confirmed inert. ⚠ **ONE OPEN ITEM found the same session, a DIFFERENT block**: a genuinely unnavigable pale-tile cluster at (755,-1216) — the census oracle's FIRST disagreement with the live engine all arc (offline says zero-miss/boat-legal at 0.1u; live blocks passage). Block (11,19) [donor (8,18)] is a WATER-ONLY carry (Sea3/4/5 overridden, NO Terrain override at all) — architecturally unique this session; Sea1/Sea2 free-ride and a bad carried topo were both TESTED and REFUTED (topo dump = 100% {54,57}, boat-legal). Leading hypothesis (directionally right): a Terrain-less water carry is unsupported. **★ ROOT-CAUSED + FIX DEPLOYED 2026-07-20 (awaiting playtest).** GAME/Memoria.log:55 = the smoking gun (only `Block[11][19] Sea4` loaded; the deployed Sea3/Sea5 never read). Precise mechanism (s34 source): the reclaim divert fires only on `HasLandOverride` = a `Terrain.ff9mesh` FILE existing (`WorldMeshOverride.cs:286-289`); (11,19) has none → the divert never fires → the cell loads the generic `SeaBlockPrefab`, which exposes ONLY a `Sea4` transform → only `Block[11][19] Sea4` binds; Sea3/Sea5 (and the `Donor.txt` sidecar) are dead. The carried donor-(8,18) Sea4 is a PARTIAL 474-tri mesh whose holes the unloaded Sea3/Sea5 were meant to fill → real ground-query holes = vehicle wall + pale void. **Fix (Route 2):** MERGE Sea3+Sea5 into the one bindable Sea4 (512 tris, topo tangent.x verbatim) + delete the inert Sea3/Sea5/Donor.txt so on-disk == what loads; both discs. The oracle gap is CLOSED: an effective-prefab gate (Terrain-less ⇒ only Sea4 binds) now reproduces the defect offline (pristine-Sea4-only = 304/4096 cell misses) and the merge = 0. `studies/overworld-topography/waterfix_1119.py`; full record → `GROUND-FAMILY-DECODE-2026-07-19.md` §4 ADDENDUM 3. **→ ROUND 2 (2026-07-20): navigability CONFIRMED in-game ("able to sail, no more empty tiles") but the merge STREAKED the render** — the 6+32 folded Sea3/Sea5 tris draw through the ONE Sea4 GameObject's caustic atlas (material is bound per transform NAME) = "the old stretched/random wang transition tiles" at the light/dark boundary. **★ FIX RE-DEPLOYED 2026-07-20 (awaiting playtest): RESTORE per-layer Sea3/Sea4/Sea5 + ARM the divert** — re-add `Donor.txt=8,18` + a degenerate zero-area `Terrain.ff9mesh` stub (`tangent.x=4078`, never binds — donor (8,18) is water-only) so `HasLandOverride` fires and the (8,18) prefab binds each Sea layer with its OWN material (streaks gone), walkmesh union = the same MISS=0/512 tris. Mints **THE WANG-CARRY LAW** (a water carry must carry-over or recalculate any Wang pattern that extended outside the pulled window; (11,19) itself needs 0 recalc — verbatim, all edges coherent) and SUPERSEDES ADDENDUM 3's "collapse to Sea4" productization (collapse is what streaks). `studies/overworld-topography/waterfix_1119_r2.py` (+`_eye.py`); full record → §4 ADDENDUM 4; fallback merged Sea4 in `backups/waterfix-1119-r2.20260720/`. **★ ROUND-2 PLAYTEST CONFIRMED 2026-07-20 ("it looks good") — the (11,19) arc is CLOSED in-game** (laws promoted to the coast memory). Remaining island items, the active next round: the **17 cropped-Wang rim seams** on (11,18).N/.W / (12,18).E / (12,19).E (`neighbor_seam_probe.py` — pre-existing since the carry, a hard shallow|deep boundary with no transition ring) + the two kit gates in `transplant.py` (effective-prefab: never emit sea layers the effective prefab can't bind, auto-arm water-only cells with the proven stub+Donor.txt pattern; Wang-carry: post-carry edge-coherence census). **★ BOTH LANDED + THE RIM PLAYTEST CONFIRMED 2026-07-20 ("good")** — `587cdaf`/`af4bb3d`/`d6f5594`/`6841df3`: frame seams 17→0 introduced 0 (pure repartition, `wang_rim_retile.py`); the gates ship `effective_prefab_arm` AUTO-ARM (byte-neutral over every lawful carry) + `wang_carry_gate` WARN-by-default (`!! WARNING` CLI line; `--enforce-wang-carry` refuses; the hard-fail-default remedy REFUTED by **THE SEA5-MEDIATION census** — stock has ZERO sea3-abuts-deep edges map-wide, all 194 sea5-mediated, `wang_seam_census.py`). **NEW OPEN (user-named, assess-don't-force):** the shallowest (sea1/sea2) ↔ deep sea4 **hard edge** where the crop cut the lagoon — no stock transition vocabulary exists for that adjacency; options round (census + lawful dispositions) in flight, disposition = the user's call. **★ RESOLVED 2026-07-20: the user chose OPTION B (the {sea1,sea5} LADDER), BUILT + DEPLOYED both discs (awaiting playtest).** `sea1_ladder_corner.py` — a 4-quad PURE REPARTITION in cell (12,18) only: `(15,14)`/`(15,15)` Sea1→Sea5 (E-tip), `(14,14)`/`(14,15)` Sea2→Sea1, so the corner reads sea2→sea1→sea5→deep (every adjacency lawful; the 2 hard sea1|deep edges → 0, s12 census independently confirms; verts+topo byte-exact = pure repartition; E-tip UVs verbatim-harvested from the donor's own Sea5/Sea1). No delta from the sketch (a geometry delta only: irregular shore tris → Sea5 corner-snap for Wang-fit, Sea1 bilinear). The stock-unique sea2|sea4 at (12,19)(14,0).S left alone. Full record → `GROUND-FAMILY-DECODE-2026-07-19.md` §4 ADDENDUM 10. **★ LADDER PLAYTEST CONFIRMED 2026-07-20 ("that looks correct now, the transition is clean") — the island's water is FULLY IN-LANGUAGE; the (8,17)+2×2 carry water arc is CLOSED** (all three classes in-game proven: the (11,19) water-only cell, the 17 rim seams, the shallow corner; THE SHALLOW-LADDER REMEDY minted). **★ THE GATE LEARNED THE COASTAL SHADES (`c666ba8`, 2026-07-20)** — `wang_carry_gate` bins sea1/sea2 (`SEA_ADJ_LAWFUL` byte-derived from stock: sea1/2→sea4 = 0, sea2→sea5 = 0), reports additive `incoherent_deep`+`incoherent_shallow` (deep verdicts byte-identical), and a fresh (8,17)+2×2 region carry now warns deep==12 + shallow==5 at carry time — the class that took three hand-fix rounds can no longer ship silently. **The water-carry arc has NO open items.**
- [x] **Resurrect rolling relief for minted islands** (6.0: play 8, feas 5) — **★ BUILT + DEPLOYED + IN-GAME PROVEN 2026-07-21 ("nice - gently rolling")**
  (`world-island --relief`). NOT a re-key of the old single-block snapshot (which was both frame-broken AND
  non-tileable): a deterministic WORLD-XZ VALUE-NOISE field (`grassland.relief`, base period 20u + detail 10u,
  amp 1.3; `GROUNDS[..]["relief_scale"]` per family, desert 1.6) — world-keyed BY CONSTRUCTION so the frame bug
  cannot recur and cross-block seams weld exactly. Opt-in; default OFF ⇒ **byte-identity proven** (all 17
  world-island oracle blocks hash-identical HEAD-vs-worktree with relief off; the 469 world tests green).
  Calibrated on stock lowland (detrended grass std ~0.5, slope p99 ~15-33, wavelength ~20u); the field measures
  std 0.58 / slope p99 11 / max 15 deg — a >2.4× margin under MAX_FLANK 28.6. New `verify_landmass` slope-envelope
  gate (`main_slope_p99 ≤ 28.6`) bites an over-amplitude mint, vacuous for flat. Rim FADE (smoothstep, fade 2→12u)
  keeps the wall-top ring welded at exactly land_height. Mutually exclusive with hill/forest/mountain per island
  (the 2.4u ROLLING-RELIEF ENVELOPE gate is the backstop). Demo island at **--cell 10,9 (672,−608) r44**
  (the inter-continental strait), both discs, `backups/relief-demo.20260721/`. Offline eye `relief_eye.py`
  (top-down hillshade + grazing, calibrated vs stock). **AWAITS PLAYTEST** (the aesthetic read is the only open
  risk). Full record: this README §THE ROLLING-RELIEF RESURRECTION.
- [x] **Fix minimap player-icon west-bias + document the w_naviGetPos dual regime** (6.0: play 9, leve 3) — likely a
  non-centered RectTransform pivot (WorldHUD.cs:651/733); the pre/post-SC-5990 formula switch is undocumented.
  DLL work — fold into one deliberate engine round. **★ DONE 2026-12-16 (engine patch s177,
  `studies/overworld-editor/C41.md`):** not a pivot -- the FULL map's pointers had a frame of their own, 2% wide and
  30 units west of the dots'; they now go where the dots go (lab: within 0.1 px; stock 10-19 px off). The corner
  minimap was not off. The two regimes are documented in OVERWORLD_ENGINE.md (the player blip).
- [~] **Playtest a targeted (non-uniform) encounter re-table** (6.0) — one `[[set]] area=N` edit + one F6 check **★ IN-GAME PROVEN 2026-07-22: four separate encounters = Serpion / Bombs / Lizard Man / Axe Beak — all four scene slots fired, non-uniform confirmed** (`f54e272`; THE ZONE-KEY LAW: tables are zone-keyed, minted terrain (area 0) shares zone 0 with the Mist start — no private island table without a DLL; disc-4 +254 index shift = the noted kit gap).
  closes the last gap on the offline-proven world-encounters feature. **★ BUILT + DEPLOYED + OFFLINE-PROVEN
  2026-07-21 (awaits the one playtest).** The demo relief island (cell 10,9 / world (672,−608), both discs) walkable
  ground decodes to IDALL **area=0, topograph=0** (cliffs topo 58) → encounter **zone 0** — SHARED with the
  Alexandria/Mist start (areas {0,1}); no minted island can get a private encounter table without a DLL (every area
  maps to a zone that also covers real map, and the table is zone-keyed), so this re-tables zone 0 and the mix appears
  on the island AND at the start (still ONE area's table, reversible). `world-encounters --config` set the two topo-0
  fog twins (disc-1 records 0+1) `scene[]=[206,165,5,230]` = `BSC_WM_0301/_0601/_0704/_0201` (four different disc-1
  formations, Lv 8–11, all valid — no superboss). Gates: pristine round-trip identity, all 1420 scene slots valid,
  **16-byte diff** (only the two records' scene fields, every other discmr.img byte verbatim), decode-back of the
  deployed override, idempotency. `studies/overworld-topography/encounter_retable_island.toml` +
  `encounter_retable_verify.py`; backup + revert `backups/encounter-retable.20260721/`. Deployed to
  `FF9CustomMap-world` disc1 only — **RELAUNCH** (discmr.img is a bundled asset, not ~-reloadable). En route:
  (a) the **Mu** friendly-monster special row targets zone-0 rec[0], overwriting its `scene[3]:=scene[2]` when the Mu
  quest is active (rec[1] fog-twin keeps the full 4-way); (b) **kit gap** — the area/zone matcher does NOT apply the
  disc-4 `+254` alternate-band shift (`ff9.cs:9175`), so a disc-4 re-table needs explicit `index=254/255`, not
  `area=0`. Playtest: on a **disc-1** save, ~ → World → Teleport to the island and walk until an encounter fires.
- [x] **Census and carry a standalone stream/falls part** (5.5) — ★ **CLOSED BY CENSUS 2026-07-22**
  (`standalone_water_census.py`, study `f385c65` + this mark; census re-run reproduces to the byte, `deployed=false`,
  no build forced). Do any Stream/River/Falls parts sit on lowland unattached to a massif, so a `world-river` mint
  could carry a SMALL self-contained water feature without dragging a mountain? **NO.** The water universe is 4 named
  sub-mesh parts — disc 1: `river` 10 blocks / `stream` 7 / `riverjoint` 6 / `falls` 3 (disc 4 identical bar one
  riverjoint) — over the **topo-62** channel bank (480 tris on 10 blocks, **10/10 within one block of a water part** ⇒
  topo 62 IS the carved channel, part of every ensemble); only **2** water-topo tris (48/50/51) are baked into terrain
  (single channel markers on (17,14)/(18,13)) — **no pond hides in terrain**, every real feature is a part.
  **THE TERMINATION CENSUS is decisive: 5 welded water components map-wide, ZERO OPEN tips** (6 until the D4-17 `read_block` fix) — welding all water parts
  and classifying each component's two flow-axis tips (SEA-anchored <8u / MASSIF-anchored <8u / OPEN >15u from both),
  **every single terminus is SEA or MASSIF.** Every stock river rises in a mountain (geographically correct) or runs
  massif-to-massif. The four systems: Daguerreo (5-6,15-16, both tips MASSIF — already carried); Plateau-B (14-15,17,
  y26–28 both ends rock, + an area-14 field entrance); Cluster-D (18-20,10-13, plateau→falls→valley-stream, y0.4→26.4,
  rock ≤80%, mountain-bound); **Cluster-C** (16,14)/(16,15)/(17,14) — the CLOSEST: a genuine lowland river-to-sea
  (y ~0–1, rock ≤16%, natural sea mouth riverjoint+beach1 at (16,15), tip **0u** from sea) **but its SOURCE is the
  massif foot** (upstream tip **3.2u** from rock, 23 rock tris within 12u; `out/streamC_topdown.png` = the offline eye,
  ribbon ends in grass at the rock base) + three place-entrances (areas 11/15). Excluding the mountain leaves an
  upstream **stump** (water from nowhere); including it **drags a mountain** — either way the constraint breaks.
  **⇒ the ENSEMBLE LAW's stream instance:** no standalone lowland water feature exists to carry, so `world-river` has
  nothing to mint; the lawful carriable unit for ANY water feature is the whole massif ENSEMBLE (Daguerreo, proven).
  **WHAT WOULD UNLOCK IT (LATER tier):** (a) carry **cluster D** (18-20,10-13) as the next falls-to-sea massif
  ensemble — still drags a mountain by definition, an ensemble carry not a standalone feature; or (b) carry **cluster
  C** as a **coastal-river ensemble** onto an island whose coast aligns with the (16,15) river mouth (terrain channel +
  stream + riverjoint + beach1 + sea, accepting/capping the massif-foot source) — a heavier coastal carry needing a
  coast-aligned bench, not the small inland feature 5.5 sought. Full tip table + provenance: study README
  "THE STANDALONE WATER-FEATURE CENSUS".
- [x] **Decode unstudied mesh parts: Beach2 (4 blocks), Sea6 (4), the sole Sea4f (12,0), block 219** (5.25) — ★ **DONE
  2026-07-22** (`mesh_parts_census.py`, study README "THE LAST-UNSTUDIED-MESH-PARTS CENSUS"; census re-run reproduces
  to the byte, `deployed=false`). All four decoded with numbers + engine file:line, each with a kit-impact verdict.
  **Beach2** (`11_128_128` atlas, own `Beach2Material`, 4f) = a DISTINCT regional shore on (6,3)/(7,3)/(8,2)/(8,3) —
  a far-north cluster whose 4/4 blocks carry **NO Beach1**, so Beach2 is an *alternative* coast, not a 2nd beach on a
  block (`WMWorld.cs:711-720`). **Sea6** (`11_192_64`, own material, 4f) = a single ~4×4u **2-tri** decorative
  open-ocean fleck on (8,15)/(12,0)/(19,7)/(22,13); u-max 0.9841 = Sea5's scale, **orthogonal to the depth ladder**,
  not a rung (`WMWorld.cs:766-770`). **Sea4f** = the sole `block[12][0] sea4f`, a **512-tri (16×16) full-cell**
  seamless-ocean FILL mesh = the runtime `SeaBlockPrefab` baked as `Block[12][0]f` (`WMWorld.cs:1161`); one prefab ⇒
  one mesh. **Block 219 = grid (3,9)**, the Water Shrine — the ONLY block with the `Sea3_2/4_2/5_2` water-LEVEL
  form-switch; its early return (`WMWorld.cs:569-604`) registers only Object/Terrain(f1+2)+WaterShrine+Sea3/4/5(f1+2)
  then `return`s. **KIT IMPACT:** `transplant.PARTS` (transplant.py:40) + `GroundRetile.for_donor` OMIT beach2 AND
  sea6, and the deploy loop (transplant.py:2656-2664) neither re-emits nor BLANKS a part outside `PARTS` ⇒ a
  **rotated/shifted** `world-transplant` of a beach2/sea6 donor leaves that part **free-riding UNROTATED** (beach2 = a
  visible floating shore = a **real latent gap, low reach**: none of the 8 blocks are qualified donors + the default
  ⚠ CORRECTED per adversarial re-verify: `list_coastal_donors(beach_only=True)` INCLUDES the beach2 four ('beach2'.startswith('beach'), extract.py:258/267) — reach stays low only because they serve the UNROTATED reclaim path (free-riding beach2 harmless there) and no qualified transplant donor bears them (transplant donors are user-specified, no auto-scan); fix = add `"beach2"`/`"sea6"` to `PARTS`+`for_donor`; sea6's loss is a
  negligible fleck). Sea4f + block 219 = **decode-only** (no kit path reads/targets either; the shrine is uncarriable
  — hardcoded `Number==219`). The disc-4 mirror is part-agnostic (unaffected). **No possible new vocabulary tier.**
- [x] **Scope a real navimap marker slot** (5.25: play 8, feas 3) — **DONE 2026-12-15** (editor rung C39, engine patch
  s175: `MapLocations.txt`, ids 0-254, in-game proven; `studies/overworld-editor/C39.md`). — given the all-zero navipos discovery, a custom
  location can never draw a pause-map dot without an engine table edit; scope minimal-entry vs repurposing dead
  slot 63 first. DLL round.

### LATER
- [ ] Reconcile the F6 9009 vehicle allow-list vs the 2026-07-08 in-game note (docs or dict — pick one) (4.5)
- [ ] Ensemble-carry rung for scrub/brush/dunes (5.0) — **blocked on the ecotone decode**; also resolve the deployed
  (544,−1248) scrub islet's amputation-stump ends — **2026-07-19: recreated + redeployed post-reset; 2026-07-20:
  playtested — stumps re-confirmed in-game → the OPEN-END TRIM was built (full8 8-adjacency escape gate) and
  proved NO subset of the window terminates naturally (one 232-cell donor system; the true donor block is
  (18,6), the "(13,3)" label was a print bug) → the user chose REMOVE: Block[8][19] is redeployed as the PLAIN
  desert islet, the scrub-PATCH rung is CLOSED BY REMOVAL.** The ensemble-carry rung above stays the lawful
  path (ground+shrub+slope+rock on a bigger bench); the stump-ends sub-item is moot.
- [ ] Gulug volcano parts + lava-hazard study (5.0) — prerequisite for any volcano/hazard terrain
- [ ] Mint a second island canvas; re-check the scenery-seal + interior rungs' generality (every proven rung landed
  on the one island-E mint) (5.0)
- [ ] Misc content-decode batch: chocograph destination table, friendly-monster GLOB 194/198 flip timing, airship
  encount 22/23, `m_GetIDArea` bit math (5.25)
- [ ] Small bug-fix batch: the r31 mint 1-tri hole, the confounded Uaho texture probe re-run (mist OFF), self-heal
  fallback point, the stale STRICT SHORE table, the open-ocean gate gap (5.25) — split, don't bundle
- [ ] Extend-feature batch: (6,15) mesa carry at scale, cliff+beach single-cell coast-morph gap, snow/canyon
  ecotones, fuse land-knit seam prototype, s34 sidecar stripping (4.25) — hold for precursors
- [ ] Playtest-verification + apply-recipes batch (4.5) — **violates one-change-per-test as bundled; split it**:
  vehicle-legality on minted terrain, beach-carry onto island E/F, buildings/minimap/chocobo recipes on shipped content
- [ ] Workspace GUI world tab (3.25) — authoring parity with battle/co-op tabs; zero player value

### RESEARCH QUESTIONS
- [ ] **Decode the vehicle topograph masks** (chocobo tiers / gold / airships / Invincible legality unenumerated;
  each dispatcher's vehicle switch undecoded) — settle the study before any F6 allow-list widening.
- [ ] **Can co-op ghosts exist on the overworld at all?** Netsync gates ghosts off at gMode==3 by design; a pure
  WMWorld.cs actor-registration read settles feasibility before any wire work.

### DROPPED
- F6 disc-switch navi-arm (DLL rebuild for a debug-only edge case, resting on a split finding)
- Island-F wall cosmetics (that geometry was reverted — it no longer exists)
- CSV seam for world encounters (no payoff over the byte-proven override path)

### Sequencing laws (from the synthesis)
1. The two trust repairs (wall re-census + doc batch) come **before** anything that cites those numbers again.
2. All DLL-touching items (minimap bias, navimap slot, vehicle masks) = **one deliberate engine round**, not
   piecemeal rebuilds (auto-deploy, no backup).
3. The ecotone/ground-family decode **gates** ensemble-carry and mixed-biome extension — don't schedule those first.
4. Batches that bundle in-game checks must be split per the one-change-per-test law.

---

*Full per-agent evidence: session 2026-07-18 workflow journals (runs `wf_6d85aadf-620` audit, `wf_4eac8404-698`
roadmap). This file is the durable record.*
