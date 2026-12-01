# One author's pass through one summon: Ramuh (ef186), 2026-11-29

One whole edit of one stock summon, made the way a user of the kit would make it: from
`ff9mapkit/docs/SUMMONS.md`, tutorial 14, each verb's `--help`, and the text the tools print. Every
time that was not enough, the gap was written down before any kit source or study note was opened.

**Result.** The edit was built, verified, rehearsed, deployed, cast beside a stock control and
reverted. It carries five recoloured palettes, three repainted texture pages and two camera
keyframes in one container (`00d82c089d7a...`, 18,360 bytes away from stock). The recolours, the
three repaints and the first camera keyframe show in the cast frames; the second camera keyframe
was not picked out in them. A retime could not be made: the kit has no such lever. The path stopped
twice, pointed the wrong way twelve times, and was slow in five more places. Nine of those are
fixed here, two more in the docs only, and one was fixed on master by another session during the
pass. The seven left are listed with a proposal each. One of the seven, the compose that needs no
pinned hash, was built the next day and closes findings 2 and 18 (section 11). The rest of section 6,
all but the retime, was then taken as one batch of eight (section 12). The retime is the one item
still open. Section 13 then cast tutorial 14's own example (Phoenix), ran the composed deploy over a
live reskin and the paint lane's two-step on real bytes, and found ten more things, one of them a
revert that could delete another deploy's file.

**The look is not judged.** The harness made the casts and this session read the frames listed in
section 4. The owner has not looked.

## 1. The summon, and why

Ramuh, effect 186, bench row "Stock Ramuh" (`rung8.field.toml`, id 209).

- The bench casts it live.
- It has every surface: five creature pages, thirteen scenery palettes, eight scenery cells the kit
  hands out, two camera shots.
- Almost nothing of it was in this folder. The one spec was `ramuh_part.toml`, a zebra on a single
  scenery cell, `(448,384)`, cast earlier the same day. No recolour, no creature repaint and no
  camera spec existed for it.

One thing this choice did not exercise: Ramuh's camera has no runtime-chosen op and one track per
shot, so `acknowledge_dynamic_ops` and `all_sequences` were never asked for. 324 of 372 effects
would have asked.

## 2. The levers

| Lever | What was done | Bytes |
|---|---|---|
| Recolour | `creature.part2` (cloak) to blue, `creature.part4` (robe) to magenta, `pal.s0.x32_y250.e16` to yellow, `pal.s0.x0_y244.e256` (the wall of light) to green, `pal.s0.x0_y252.e256` (shared by four models, the cloud deck) to red | 1,742 |
| Repaint, creature | `tex.part4`, paint lane: a white bolt and a framed square on the robe page | 2,285 |
| Repaint, scenery | `cell.s0.x448_y256`, indexed lane: an 8-texel checker. `cell.s0.x640_y256`, indexed lane: diagonal stripes inside the scroll blit's source band | 5,120 + 9,210 |
| Camera | shot A f57 focal distance 512 to 256; shot B f1 490 to 245 | 3 |
| Retime | refused: the kit has no retime | 0 |

Specs: `ramuh_author_reskin.toml`, `ramuh_author_rescore.toml`,
`ramuh_author_rescore_riding.toml`. The art is in SCRATCH only; `author_pass_art.py` stamps it
again on a fresh export. Rebuilt from those four files, the container is the one that was cast.

### Refusals met, and whether the message alone was enough

| Refusal | Enough to go on? |
|---|---|
| `hue_to` and `hue_rotate` on one row | Yes. It says to keep one. |
| A shared palette switched on without `acknowledge_shared` | Yes. It names the key and the four models. |
| A paint row on a palette the same spec recolours | Partly. It names the route (build the recolour, export `--from` it). It did not say every texel row has to be off for that build (finding 10). |
| `focal.duration` | No. It ended "(the retime lane owns timing)" and no verb is a retime lane (finding 1). |
| Drift guard on a `--from` file | No. It said "in this install" and "re-derive the shot indices" (finding 2, finding 9). |
| ART DRIFT on re-exported paint art | No. Its advice led back to the refusal before it (finding 10). |

## 3. The ladder

All from `ff9mapkit/`, on files under `C:\gd\SCRATCH\summon-format\author-pass\ef186\`.

1. `summon-reskin scaffold --ef 186`, `summon-reskin export-art --ef 186 --art-lane paint`,
   `summon-rescore scaffold --ef 186`, `summon-rescore read --ef 186`.
2. `plan` after each change to a spec.
3. `summon-reskin build` (stage `caca82805c31...`), `summon-reskin verify`: PASS.
4. `summon-rescore build --from` that staged container (stage `00d82c089d7a...`),
   `summon-rescore verify --from`: PASS. An independent byte diff against stock: 18,360 bytes, all
   of them inside the five palettes, the three pages and the two camera blocks.
5. `summon-rescore deploy --dry-run --from ...`, then the `revert --out <stage>/dry-run` line the
   dry run prints. Both did what they said, and neither touched the mod folder.
6. `install_manifest.py take` (2,536 files), bench deploy `--id 30301`, stock control cast,
   `summon-rescore deploy --from ... --mod-folder FF9CustomMap` from a fresh staging root, edit cast.
7. `summon-rescore revert`, `revert_deploy_30301.py`, `install_manifest.py check`: 0 gone, 0 new,
   0 changed.

## 4. The cast

Bench 30301, two launches through the harness (`author_pass_cast.py`, 4 of 4 checks each).

| | Stock control | Edit |
|---|---|---|
| Frames | 104 over 28.0 s | 102 over 28.0 s |
| Probe log, MESH rows for effect 186 | 6,502 | 6,361 |

The 141-row difference between the two logs was not looked into.

The edit's probe log (`channel_d_verdict.py`):

- `(448,256)`: read at 8bpp through CLUT (0,245) on 23 frames, f233 to f255, no other depth.
- `(640,256)`: read at 8bpp through CLUT (0,252); a draw's bound touches the cell on 92 frames, f47
  to f138, none lies wholly inside it, no other depth.

**What I looked at.** Four sheets and three enlargements, all in
`C:\gd\SCRATCH\summon-format\author-pass\casts\2026-11-29\`:

- `sheet-stock-every3.png`: every third stock frame.
- `sheet-stock-over-edit-a.png`, `sheet-stock-over-edit-b.png`: stock over edit, paired by seconds
  (worst gap 0.15 s), every other pair from 5.0 s to 22.5 s. That is 32 of 64 pairs.
- `zoom-robe-edit.png`: edit frames 048 to 055, cropped on Ramuh.
- `zoom-checker.png`: stock 067, 068, 070 and edit 066, 067, 069.
- `zoom-robe.png`: stock 051 to 057 and edit 050, 058, 059 (its four crops missed Ramuh).
- `sheet-closing-stock-over-edit.png`: all 14 pairs from 18.3 s to 22.2 s.

**What those frames show.** A description, not a verdict on the look.

| | Stock | Edit |
|---|---|---|
| The cloud deck | blue-grey | red, with diagonal light and dark stripes across it (edit 021 to 027 along the bottom edge, 036 to 041 behind Ramuh) |
| Lightning arcs | blue and white | green, some yellow (edit 021 to 027, 066 to 077) |
| Ramuh's cloak | tan | blue (edit 050 to 055) |
| Ramuh's robe | green | dark purple-brown, with white bolt shapes on it (edit 050 to 054) |
| The hold on Ramuh (shot A, f57) | close: head and shoulders fill the frame (stock 039 to 043) | wide: the whole figure, small (edit 036 to 047). At edit 047 to 049 a curved rim with black beyond it is in frame, which the stock frames at those times do not show |
| The wall of light round the staff | blue-white | green (edit 066, 067) |
| The floor disc under the staff | plain | a checker (edit 066, 067, 069) |
| The closing shot (shot B, f1) | | not picked out. Over 18.3 s to 22.2 s the two casts run about 0.3 s apart, and no pair I looked at isolates that shot. Stock 079 against edit 077 (a broad beam against a thin one) may be it |
| The party, the enemies, the HUD | stock | stock |

Not attributed: which of the two recoloured lightning palettes makes which arcs green or yellow.

All frames: `...\casts\2026-11-29\stock\shots\ramuh-author-stock-NNN.png` and
`...\edit\shots\ramuh-author-edit-NNN.png`, with each run's `*.shots.json`, `report.json` and probe
logs beside them. The two probe logs were NOT added to `capture-logs`, so no gate that counts that
folder moved.

**The install.** Manifest `...\author-pass\install-before.json`, taken before the bench deploy.
After both reverts: 2,536 files, 0 gone, 0 new, 0 changed. 30301 is unregistered, there is no
`SpecialEffects` folder in `FF9CustomMap`, and the harness closed the game after each launch.

## 5. Findings

Fixed means fixed in this branch. Each kit fix has a test that failed before the fix.

### Stopped: the docs and the messages were not enough to go on

1. **Retime.** `focal = { distance = 256, duration = 30 }` refused with "(the retime lane owns
   timing)". No verb is a retime lane, and `SUMMONS.md` called it "study-only" without saying what
   it covers. In the study record the writing half is hand-derived for Bahamut ef227 alone, and its
   own report on ef186 finds no state machine it can read ("NO lock pair anywhere in this effect").
   *Fixed:* the refusal and `SUMMONS.md` now say that no kit verb retimes a stock summon and where
   the one retime is recorded. *Left:* a retime itself (section 6).
2. **A recolour and a camera edit in one container.** `SUMMONS.md` "Orthogonality" and tutorial 14
   "Shipping both together" said the two "can ship in one container" and showed
   `[reskin.orthogonality] rescore = "..."`. That key proves the edits disjoint. The staged reskin
   still held stock camera bytes, and each verb deploys to the same file. Got through from `--help`
   alone: build the camera spec `--from` the staged reskin, with a copy of the spec pinned to that
   build's hash. The first try refused with a message about "this install". *Fixed:* both docs give
   the route; the refusal on a `--from` file says the bytes were supplied, prints the hash to pin
   and names the route. *Closed 2026-11-30:* `[rescore.orthogonality] compose = true` builds the one
   container with the camera spec pinned to stock (section 11).

### Misled: a message or a doc line was wrong, or pointed the wrong way

3. **Scaffold rows are not `enabled = false`.** `SUMMONS.md` (twice) and tutorial 14 said every
   scaffolded palette row is off. The scaffold writes 17 of Ramuh's 18 rows live at identity; only
   the shared one is off. *Fixed* in the docs.
4. **`export-art`'s report.** It printed "5 page(s) exported" and five creature pages while writing
   eight scenery cells and refusing nine. *Fixed on master* by another session during this pass
   (`0fcae1ec`). The doc lines that said it "prints every name" are corrected here.
5. **"TOTAL 0 bytes" on a build that had moved 1,742.** With the texel rows off, a spec carrying
   both tables ends its report with the texel lever's own count. *Fixed:* a composed build adds how
   many bytes differ from stock in all, and the staged manifest carries `changed_bytes_from_stock`.
6. **The reframe budget.** Tutorial 14 said the camera scaffold prints a verdict per shot. The CLI
   never passes it a phase table, so it prints "phases: none supplied" for every shot of every
   effect. *Fixed:* the docs say so, and the scaffold says why there are none.
7. **"SPILLS IN" on a reader that does not spill.** The texel scaffold's rows for
   `cell.s0.x640_y256`, `cell.s0.x640_y384` and `cell.s0.x512_y384` said "SPILLS IN: its own column
   is 640" on a cell at column 640, told the author to add a row for every cell and wrote
   `acknowledge_spill = false`. The build asks for none of it: the displacement moves that reader
   whole into the next column and nothing crosses a page. The scaffold keyed the text on the column
   the record binds; the gate keys on the cover the model reads. *Fixed:* the row says the reader
   arrives whole and from which column, and carries no spill key.
8. **The cutout in the indexed PNG.** `SUMMONS.md` says `tRNS` shows the cutout to a painter. It
   marked the first transparent entry only: one of 60 on `cell.s0.x640_y256`, one of 73 on
   `cell.s0.x448_y256`. The rest open as opaque black. The build's cutout count would have caught a
   slip, so this was guarded, not silent. *Fixed:* every transparent entry is marked.
9. **The drift refusal spoke for the wrong lane.** On a recolour spec it said "this rescore" and
   "re-derive the shot indices". *Fixed:* it names the lane and that lane's way to re-derive.
10. **The paint lane's two-step.** The refusal and `SUMMONS.md` said to build the recolour with "the
    paint row" off and export from that. With the two scenery rows still on, the staged build was
    not the recolour alone, the re-exported art recorded its hash, and the next build refused ART
    DRIFT with "re-run export-art against this install". That returns stock-coloured art and the
    first refusal again. It did not bite in the pass itself (the scenery rows were added later); it
    bit when the edit was rebuilt from the committed spec. *Fixed:* both refusals and the doc say
    every texel row is off for that build. *Closed 2026-11-30* (section 12): `build --clut-only`
    builds the recolour alone from the spec as it stands, and the art guard accepts a painting on
    its own page and palette row.
11. **`[ok]` on a gate that did not run.** The self-check prints `[ok] W2's rescore edits are
    disjoint from this reskin's` above a line that says SKIPPED and UNPROVEN, and counts it in
    "18/18 gates". *Fixed 2026-11-30* (section 12): it prints `[--]` and is counted apart.
12. **"unsampled" for texels the blit shows.** The stripes on `cell.s0.x640_y256` are reported
    "live 0, unsampled 9210", which reads as an edit nobody will see. The next line says the scroll
    blit copies them in, and they are on screen in the cast. *Fixed 2026-11-30* (section 12): the
    row reads "live 0, blit-fed 9210, unsampled 0".
13. **Previews of the recolour.** Tutorial 14 says `build` renders a preview of every recoloured
    page. On a spec with both tables it stages the repainted pages' previews only; `plan --previews`
    renders the rest. *Fixed* in the tutorial, and *in the build 2026-11-30* (section 12): it
    stages both sets.
14. **"stock sha256" on bytes that are not stock.** On the `--from` route the camera report labels
    the supplied container's hash "stock sha256". *Fixed 2026-11-30* (section 12): "source
    sha256", on all three levers and `export-art`.

### Friction: it worked, slowly

15. **`hue_rotate = 0.0` on every scaffolded row.** The scaffold recommends `hue_to`; adding it
    refuses until the other line is deleted. The message is clear. *Fixed* in the docs, and *in
    the scaffold 2026-11-30* (section 12): it writes the `hue_to` line as a comment under each one.
16. **Two scaffolds, merged by hand.** `scaffold` and `export-art` each write a `[reskin]` file. The
    texel rows are copied across and their `source` paths re-based. *Closed 2026-11-30* (section
    12): `export-art --spec <file>` appends them.
17. **Volume.** `plan` on this spec is about 310 lines. Several are single paragraphs of one to
    three thousand characters about depth channels that no row of the spec touches, and the reskin
    scaffold repeats one 1,100-character `note` on eight rows. The two lines that say what the edit
    did sit in the middle. *Half closed 2026-11-30* (section 12): `--brief` prints the short
    report. The default report is as long as it was.
18. **The hash is pinned by hand again after every reskin rebuild.** *Closed 2026-11-30* with
    finding 2 (section 11): the composed camera spec is pinned to stock and never re-pinned.
19. **The two-step needs a second copy of the spec** with its texel rows off, and a copy of the
    camera spec beside it for the orthogonality gate to find. *Closed 2026-11-30* with finding 10
    (section 12): `--clut-only` builds from the one spec.

### What held

- Every scaffold built 0 changed bytes as written.
- `verify` matched on both verbs, and the staged bytes matched an independent diff.
- The dry run kept to its own folder and printed the command that rehearses its revert.
- The deploy's ledger and its revert left the install exactly as the manifest had it.
- The scroll-blit disclosure was right: paint the source band and the blit shows it.
- `cell.s0.x640_y256` is a page the kit hands out on the displacement model alone, with no key. Its
  stamp is on screen.

## 6. Left for later

One line each, as proposed on 2026-11-29, with what became of it. One item is still open.

- **A retime.** Ship the study's read-only two-clocks report as `summon-rescore clocks --ef N`
  first, so an author can see whether an effect has a clock pair to move at all. **OPEN.** It was
  left out of the batch on purpose and nothing here touches it.
- **Compose without a pin (findings 2, 18).** BUILT 2026-11-30, as proposed: section 11.
- **The two-step without a second spec (findings 10, 19).** `summon-reskin build --clut-only`, and
  an art guard that checks the page's own bytes and palette row instead of the whole container.
  BUILT 2026-11-30, both halves (`5b0d7b63`, `99b55cdf`): section 12.
- **Skipped gates (finding 11).** Print `[--]` and report "16 of 16 gates, 2 skipped". BUILT
  2026-11-30 (`5eeb694e`).
- **Blit-fed texels (finding 12).** Count texels inside a scroll blit's source band apart from the
  dead pad. BUILT 2026-11-30 (`129d2ca6`).
- **Recolour previews on a composed build (finding 13).** Render them, as `plan --previews` does.
  BUILT 2026-11-30 (`ead85fad`).
- **The label (finding 14).** "source sha256" when the bytes came from `--from`. BUILT 2026-11-30
  (`da1e6083`).
- **One scaffold (finding 16).** `export-art --spec <file>` appends its rows to an existing spec,
  with paths relative to that file. BUILT 2026-11-30 (`1eb402ae`).
- **Volume (finding 17).** Print each law once at the foot and key rows to it; `--brief` prints the
  targets and the self-check only. HALF BUILT 2026-11-30 (`73179cda`): `--brief`. Printing each law
  once in the default report was left, and section 12 says why.
- **A commented `hue_to` (finding 15).** The scaffold writes `# hue_to = <measured mean>` beside
  each `hue_rotate` line. BUILT 2026-11-30 (`fc7499da`).

## 7. Not tried

A pose edit (only focal distance was moved). A 4bpp or a 15bpp cell. A cell two writers upload. The
spill gate on a picture that does cross a column (the staff, cells 768 and 832). A value above 1.0.
A cutout reshape. A texanim summon. `--readership bound`. A reskin built `--from` a staged rescore
(the other order).

## 8. What was read outside the user docs

For running things, not for authoring: memory `project-ff9-custom-summons` (the cast procedure),
the hand-over note `so-part-more-casts.md`, `rung8.field.toml` (the bench rows), `part_cast.py`,
`channel_d_cast.py`, `install_manifest.py`, and `SO-ORDER.md` sections 13 and 14.10. The
`authoring-ff9-battles` skill was not loaded.

For authoring, after the finding was written down: `retime.py` and `bahamut_retime.toml` (finding
1). Kit source under `summons/` was first opened after finding 13 of the running log, to make the
fixes.

## 9. Checks

Each in its own command, on the branch as merged.

| | |
|---|---|
| Kit summon tests (`pytest tests -k summon -n 6`, from `ff9mapkit/`) | 1,023 passed, 4 skipped |
| Study tests (`pytest ../studies/custom-summons/tier-w ../studies/custom-summons/headless -n 4`) | 444 passed, 1 skipped |
| `test_docs_cli_drift.py`, `test_provenance_tripwire.py`, `test_cli_game_flag.py` | 15 passed, 1 skipped |
| Boards that read an export, a scaffold or the indexed PNG: `w6_gates` 7/7, `w6b_gates` 7/7, `w7_gates` 5/5, `w6q_gates` 20/20, `readership_gates` 6/6, `u1_gates` 7/7, `so_order_gates` 12/12 | all pass |

Not run: the other tier-w boards (`screen_gates`, `drawn_gates`, `render_target_gates`,
`scroll_blit_gates`, `w6b2_gates`, `w6b2i_gates`, `w6b3_gates`, `w6b3i_gates`, `w4_gates`, `w5_gates`,
`cast_log_check`) and the full kit suite. Nothing here changes which cells are pages, a depth, a
palette verdict or a container byte: the two specs build the same hashes before and after the fixes.

Each kit fix has a test that failed before it. One of them, the camera scaffold's wording, is an
existing test tightened; it was run against the old wording afterwards and failed there.

The first study run failed once: the camera spec that rides on the reskin was named
`..._on_reskin.toml`, and the registry gate builds every `*_reskin.toml` in this folder as a reskin.
It is `ramuh_author_rescore_riding.toml` now.

## 10. Reproduce

The commands are in the headers of `ramuh_author_reskin.toml` (the art and the reskin),
`ramuh_author_rescore_composed.toml` (the one container, no pin) and
`ramuh_author_rescore_riding.toml` (the same container by hand). `py author_pass_gates.py` does all
of it on a fresh export and checks the hashes. Then, with bench 30301 deployed:

    py tools/play.py studies/custom-summons/tier-w/author_pass_cast.py --label author-pass-stock
    py tools/play.py studies/custom-summons/tier-w/author_pass_cast.py --label author-pass-edit

`author_pass_cast.py` casts the stock control when `FF9CustomMap` holds no ef186, the edit when it
holds `00d82c089d7a...`, and refuses anything else.

## 11. The compose that needs no pin (2026-11-30)

The owner approved one item of section 6: "Yes, build it". The others stayed proposals until the
batch of section 12.

**What was built.** Two lines in the camera spec:

    [rescore.orthogonality]
    reskin  = "ramuh_author_reskin.toml"
    compose = true

`summon-rescore plan / build / verify / deploy` then rebuild the named reskin from stock, in memory,
and splice the camera edit onto it. The camera spec is pinned to stock and stays so. The shape is the
one proposed here, and the texel lane's own: naming a sibling proves the two edits disjoint,
`compose = true` builds onto it. Nothing about the shape needed the owner's judgement.

**One implementation of "what a reskin spec builds".** `repaint.build_spec` is new. The
`summon-reskin` CLI builds through it, and so does the camera lane's compose, so what a camera spec
rides on is what `summon-reskin build` stages.

**Refusals, each by name, each with a test.** The named reskin is missing; is for another effect;
does not build (its own refusal is quoted: a drifted install, art that is gone, any gate); fails its
own self-check; changes a byte inside a camera block. `compose` is not a boolean. `compose = true`
names no reskin. A composing spec handed a staged reskin through `--from` (the two routes stacked).

**The hand-pinned route is unchanged** and held by a test against the composition: on a synthetic
container the two build the same bytes.

**On real bytes.** `ramuh_author_rescore_composed.toml` builds `00d82c089d7a...`, pinned to the
stock hash. That is the container that was cast, byte for byte, so **no new cast is owed** and none
was made. `author_pass_gates.py` (A1 to A6) re-exports the art, stamps it and rebuilds by both
routes: 6 of 6. Its falsifier: the same spec with the composition declined builds `a1b234d2fd69...`,
the camera edit on stock. Tutorial 14's own example was also run: `phoenix_rescore.toml` composed on
`phoenix_reskin.toml` builds `17b6dcb630bd...` on the cast-proven reskin `4daab8ade693...`, 2,375
bytes from stock. That composition has never been cast. (Wrong as written, see section 13.1: those
bytes are W5's "combined-v2", cast and approved by the owner on 2026-07-26. What had not been cast
was a build of them by this route; that was done on 2026-11-30, section 13.)

**Deploy and revert**, against the three revert-safety fixes of 2026-11-29:

- The reskin is rebuilt in memory and stages nothing, so a composed build leaves one container and
  the camera lane's scripts only. No reskin or repaint script, manifest or container is written.
- `build` writes `revert_summon_camera_staged_186.py`; only a real deploy writes
  `revert_summon_camera_186.py`, the name `revert` reads.
- A dry run stages under `<stage>/dry-run` and leaves the live deploy's revert script as it was. So
  does a `build` after a deploy.
- A composed deploy over a reskin that is already live keeps the reskin-only file as its one
  backup; the camera's revert puts it back, the reskin's revert then removes it.

The first three were run on real bytes into a scratch mod folder
(`C:\gd\SCRATCH\summon-format\author-pass\ef186\fake-mod`): deployed `00d82c089d7a`, verified,
dry-run, rebuilt, reverted, the file gone. The fourth is held by a synthetic test through the CLI.

**One change outside the camera lane.** The reskin lane's own `rescore = "..."` gate used to rebuild
the camera spec from the install, whatever bytes the reskin itself was built from. It now rebuilds
it on the stock bytes the reskin build read, and always asks for the camera spec's own edit
(`compose` declined). That is what lets two specs name each other, and what makes that gate work on
`--from` bytes. On an install the result is the same.

### Checks for this change

| | |
|---|---|
| Kit summon tests, their own command | 1,045 passed, 4 skipped (22 new, in `tests/test_summon_compose.py`) |
| Study tests (tier-w + headless), their own command | 447 passed, 1 skipped (3 new, `test_author_pass.py`) |
| Boards | `w1_gates` 5/5, `w2_gates` 8/8, `w3_gates` 8/8, `w4_gates` 8/8, `w5_gates` 9/9 (the camera lane); `w6_gates` 7/7, `w6q_gates` 20/20, `w7_gates` 5/5, `so_order_gates` 12/12 (they build composed reskin specs); `author_pass_gates` 6/6 |

Every new kit test was run before the feature and failed, except the two that check the fixture
and an unknown key (those pass either way).

### Not run, not checked

- No cast, and no deploy into the shared install. The composed container is the one already cast.
- The composed deploy over a live reskin was not run on real bytes, only through the synthetic test.
  (Run on the install on 2026-11-30: section 13.4.)
- A pose edit, a container with runtime-chosen camera ops, and a reskin with a co-transform or
  spill row were not composed. The compose reads none of those differently, but none was tried.
- The full kit suite, and the tier-w boards that read neither lane (`screen_gates`, `drawn_gates`,
  `render_target_gates`, `scroll_blit_gates`, `readership_gates`, `u1_gates`, `w6b_gates` and the
  `w6b2`/`w6b3` boards, `cast_log_check`).
- The other order (a reskin built on a staged rescore) still has no compose and is still untried.

## 12. The batch of eight (2026-11-30)

The owner approved the rest of section 6 as one batch ("Yes, batch them"): everything but the
retime. One commit per item, the cheapest and safest first, each with a test that failed before the
change. The two-step took two commits, so there are nine.

| | Item | Finding | Commit | What an author sees |
|---|---|---|---|---|
| 1 | The label | 14 | `da1e6083` | Bytes handed in with `--from` are "source" and "source sha256". "stock" is kept for bytes read from the install. |
| 2 | A commented `hue_to` | 15 | `fc7499da` | Under every `hue_rotate = 0.0` the scaffold writes `# hue_to = <the row's own mean hue>`. |
| 3 | Recolour previews | 13 | `ead85fad` | `build` of a spec with both tables stages the recoloured palettes' previews too. |
| 4 | Skipped gates | 11 | `5eeb694e` | `[--]` on a gate that did not run, and `SELF-CHECK  (17/17 gates, 1 skipped)`. |
| 5 | Blit-fed texels | 12 | `129d2ca6` | `live 0, blit-fed 9210, unsampled 0` on a cell with a scroll-blit source band. |
| 6 | The two-step: the build | 10, 19 | `5b0d7b63` | `build --clut-only` builds the recolour alone from the spec as it stands. |
| 7 | The two-step: the guard | 10 | `99b55cdf` | A paint row's art is accepted on its own page and palette row. |
| 8 | One scaffold | 16 | `1eb402ae` | `export-art --spec <file>` appends its rows to the spec. |
| 9 | Volume | 17 | `73179cda` | `--brief`: the rows that are on, and the self-check. |

Nothing in the batch changes what a spec builds. The Ramuh specs build the same four hashes as
before it (`author_pass_gates.py` A1 to A6).

### The art guard: what stopped being refused

This was the one item with a condition on it: say exactly which cases stop being refused and why
each is safe, and leave the guard alone if a case that was refused for a reason would now pass
silently. None does. The guard was changed.

A paint file is a render of two things: the page's index bytes and the palette row it is read
through. The old rule asked for more. The whole container the export read had to be stock, or this
build's composition base. `export-art` now records the sha256 of the row (`clut_sha256`) beside the
page's own (`page_sha256`), and a paint row whose two hashes are the bytes the build is about to
quantize against is accepted.

Two cases stop being refused:

- **Art exported from a build of the same spec that had other texel rows on.** This page's indices
  and its row are, in that container, the composition base's. The quantizer's inputs are the same
  bytes, so the build is the same build. This is the case finding 10 met.
- **Art exported from any other container in which this page and its row are the bytes being
  quantized against.** The render is a function of those two and nothing else, so the painting is
  what an export from the base would have been. The rest of the container being built is still held
  by the spec's own drift guard, and the page record (offset, size, depth, cell, reading) is still
  checked against the header.

Neither is silent. The art-guard line of the report says "ACCEPTED ON THE PAGE'S OWN EVIDENCE" and
names the container the art came out of.

What still refuses, each with a test:

- The row is not the one being mapped onto (stock colours on a recoloured palette). This is the
  case the old rule existed for.
- The page's indices are not the ones being quantized (an earlier paint of the same page).
- The manifest was written before `clut_sha256` existed. Art exported before this change keeps the
  old rule.
- Any indexed-lane art from a container that is not stock. The indexed lane was not touched.

**On Ramuh's bytes.** `author_pass_gates.py` has a seventh gate for this. It exports the paint art
from the recolour plus the two scenery rows (`ad803f5b9880...`, neither stock nor the recolour
alone), stamps it, and builds the spec: `caca82805c31...`, the reskin of the cast, with the art
guard naming that container. The gate fails if the export came out of the recolour alone, because
the old rule would pass that and it would prove nothing.

### Held to every stock effect

Scaffold changes are easy to get right on a fixture and wrong on real data (finding 7 was one).
`scaffold_corpus_check.py` runs both scaffold changes over all 372 effects in the SCRATCH corpus.

- **The `hue_to` line.** 369 effects have a recolour scaffold, 3,188 palette rows. Each scaffold
  parses, carries only known keys and builds zero changed bytes, as emitted and again with every
  `hue_to` switched on in place of its `hue_rotate`. The value is the identity on every palette.
  The other three effects (ef252, ef253, ef302) hold no palette and the scaffold refuses them by
  name.
- **`export-art --spec`.** Of those 369, 81 have a page the texel lane repaints. 351 rows were appended
  for 351 exported pages. Each appended spec parses, carries only known keys and builds zero
  changed bytes, and every `source` is a relative path to a file the export wrote. The other 288
  effects are refused by `export-art` by name, as before, and their specs were checked to be byte
  for byte what they were.

372 pass, 0 fail. The first run of the texel half failed on ef012 because the check counted that
named refusal as a failure; the check was wrong and was fixed, the kit was not.

By the CLI, on Ramuh: `scaffold` then `export-art --spec` appends 13 rows in the indexed lane and
in the paint lane, each spec plans with exit 0 and zero changed bytes, and a second `--spec` on the
same spec refuses. A spec with CRLF line endings keeps them (tried by hand, see below).

### Volume: `--brief`, and what was left

`summon-reskin plan ramuh_author_reskin.toml` prints 264 lines, 47 KB. With `--brief` it prints 67
lines, 6.7 KB: the rows that are on, each lever's self-check header, the one skipped gate of each,
and the totals. A failing gate is printed whole.

The default report is unchanged, and that was measured: `plan` on the author-pass spec and on a
scaffolded and appended Ramuh spec is byte-identical before and after the change.

**Left: each law printed once in the default report.** The rule for the batch was to restructure
the default only if every board and test that reads it still passes unchanged, and to ship `--brief`
alone otherwise. It was not tried. Moving a row's note to a footnote changes the line that row
prints, and the tests that match on report text were not surveyed for it. `--brief` does print a
note shared by several rows once.

`summon-rescore` does not carry `--brief`. Its report is short.

### Checks for the batch

Each in its own command, on the branch as merged.

| | |
|---|---|
| Kit summon tests (`pytest tests -k summon -n 6`, from `ff9mapkit/`) | 1,057 passed, 4 skipped |
| Study tests (`pytest ../studies/custom-summons/tier-w ../studies/custom-summons/headless -n 4`) | 447 passed, 1 skipped |
| `test_docs_cli_drift.py`, `test_provenance_tripwire.py`, `test_cli_game_flag.py` | 15 passed, 1 skipped |
| `docsite/tests/test_tutorial_system.py`, `test_docsite.py` (tutorial 14 changed) | 33 passed |
| Scaffold corpus, `scaffold_corpus_check.py --texel`, all 372 effects | 372 pass, 0 fail |
| Boards: `w1_gates` 5/5, `w2_gates` 8/8, `w3_gates` 8/8, `w4_gates` 8/8, `w5_gates` 9/9, `w6_gates` 7/7, `w6b_gates` 7/7, `w6b2i_gates` 11/11, `w6q_gates` 20/20, `w7_gates` 5/5, `so_order_gates` 12/12, `readership_gates` 6/6, `u1_gates` 7/7, `scroll_blit_gates` 8/8, `render_target_gates` 6/6, `author_pass_gates` 7/7 | all pass |
| The shared install against its manifest of 2026-11-29 (`install_manifest.py check`) | 2,536 files; 0 gone, 0 new, 0 changed |

**The first full kit run failed once, and it was this batch's fault.** The blit-fed change
(`129d2ca6`) made the dead-pad line read `blit_fed` off its row, and an existing test hands that
line a stand-in row with no such field. It was not caught when the item was committed because only
the files the item touched were run then. Fixed in `75586e5a`: a row with no count reads as none,
so that test passes unchanged. The table above is the run after the fix.

Every kit change has a test that failed before it, except two: the CRLF test of `--spec` (the
behaviour was already right; the test holds it) and the test line that pins the default report to
what it was.

Order of the runs, since the code moved between them: the corpus check ran after item 6 and before
item 7 and the fix; neither touches what a scaffold emits or what `--spec` appends. `w1_gates` and
`w2_gates` ran before the fix; they are camera boards and never reach the dead-pad line. Everything
else in the table ran on the final code.

### Not run, not checked

- No cast, and nothing deployed. Nothing in the batch changes a byte a spec builds, so no cast was
  owed. The game was not started. The install was only read.
- The look of anything. No frame was made.
- The full kit suite. Only the summon tests and the files named above were run; the nightly gate
  owns the rest. This batch was merged after the 04:00 gate began, so the first gate to test it is
  the next night's.
- The other tier-w boards: `screen_gates`, `drawn_gates`, `w6b2_gates`, `w6b3_gates`,
  `w6b3i_gates`, `cast_log_check`. None reads an export, a scaffold or a report.
- `--brief` on `verify` and on `deploy` (a dry run included) was not run on real bytes. It was run
  on `plan` for Ramuh and on `plan` and `build` for a synthetic container. All four print through
  the same call.
- `export-art --spec` was held to the corpus in the indexed lane at the default reading only. The
  paint lane was run on Ramuh alone. `--art-lane direct15` with `--spec` was not tried.
- `build --clut-only` was run on Ramuh by hand: it stages `af3d48eb04f9...`, the recolour alone.
  The export and the rebuild that follow it were run through the CLI on a synthetic container only;
  on Ramuh they run through the library (`author_pass_gates.py`). `verify --clut-only` has no test
  of its own. (Both done on 2026-11-30: section 13.6.)
- Whether the two cases the art guard now accepts are the right two is a reading of the old rule's
  reason, and it is this session's reading. The guard is one commit, `99b55cdf`; board gate A7 and
  its test rest on it and would go with it. `--clut-only` does not depend on it.
- Printing each law once in the default report (above).

## 13. Tutorial 14's own example, cast; the compose route on real bytes (2026-11-30)

Section 11 left three things undone on real bytes: a cast of tutorial 14's Phoenix composition, a
composed deploy over a reskin that is already live, and the paint lane's two-step through the CLI.
This section does the three. 13.1 was written and committed before the game was started.

### 13.1 The prediction, written before the first launch

**What is cast.** `phoenix_rescore_composed.toml` (new: the one edit of `phoenix_rescore.toml` plus
the two compose lines) on `phoenix_reskin.toml`. It builds
`17b6dcb630bd66ba39589af6fc047bc87e86cea0fe07a5d813293b096c7c1338`, 2,375 bytes from stock: 2,374
in eleven scenery palettes and one in the camera block. The reskin alone is `4daab8ade693...`.
Three launches on bench 30301, row "Stock Phoenix", one change each: stock, the reskin alone, the
composition.

**What the prediction rests on.** The stock cast of 2026-11-28 (the cast battery's set 1 probe
log) and two headless runs made today, stock and composed (`headless/sfx_host.py run`). Headless
stock was first held to that log: the focal distance agrees on all 395 logged frames from f47 to
f454, the view matrix on 388 of them. Frame numbers are the effect's own. From the two Ramuh casts
of section 4 the effect runs about 15 frames a second and its frame 0 falls about 3 s after the
command is committed, so "f133" is about 12 s into a capture. Those two numbers are estimates.

**The camera.** One byte moves: shot A's only focal keyframe, distance 384 to 288.

| Effect frames | Stock focal distance | Edit | About, in a capture |
|---|---|---|---|
| before f47 | 300 (the battle's camera) | the same | to 6 s |
| f47 to f132 | 512 | 512 | 6 s to 12 s |
| f133 to f171 | eases 508 down to 387 | eases 506 down to 293, lower than stock on every frame | 12 s to 14.5 s |
| f172 to the hand-back (f455 in the stock log) | 384 | 288 | 14.5 s to 33 s |
| after the hand-back | 300 | 300 | |

So the two casts frame alike until f132. From f172 on, everything the effect draws is three
quarters of its stock size about the middle of the screen (288 / 384), and that holds to the end
of the cinematic. The view matrix does not change on any frame: the camera stands where it stood.

**The colours.** Eleven palettes carry changed bytes. The stock cast reads ten of them:

| Palette | Key | Read in the stock cast | About | Size of the read |
|---|---|---|---|---|
| `x32_y244` | 250 | f97 to f234, 4bpp, page (448,256) | 9.5 s to 18.5 s | 76,855 prims |
| `x176_y244` | 250, a tint (S 0.09) | f78 to f121 | 8 s to 11 s | 4,950 |
| `x112_y244` | 250, a tint (S 0.20) | f133 to f439, sprites | 12 s to 32 s | 157,410 |
| `x0_y242` | 250 | f131 to f465, 8bpp, page (448,256) | 11.5 s to 34 s | 67,149 |
| `x0_y248` | 250, a tint (S 0.09) | f123 to f189 | | 241 |
| `x0_y245` | 240 | f147 to f189, sprites | | 310 |
| `x0_y247`, the fire field | 280 | f235 to f284, 8bpp, page (704,256) | 18.5 s to 22 s | 52,416 |
| `x80_y244` | 280 | f235 to f360, 4bpp, page (640,256) | 18.5 s to 27 s | 78,144 |
| `x144_y244` | 250 | f301 to f360, 4bpp, page (768,256) | 23 s to 27 s | 12,846 |
| `x160_y244` | 250 | f362 to f448, sprites | 27 s to 33 s | 210,226 |

`x0_y243` is recoloured and no draw of the stock cast reads it.

Left alone, and read: the six creature palettes (f109 to f360), so **the bird keeps its fire
colours in every frame**; the two warm-locked palettes `x0_y246` (f123 to f189) and `x192_y244`
(f124 to f226), so some warm pieces stay inside the cold set over those frames; seven grey
palettes that a hue rotation cannot move. Party, enemies and HUD: stock.

**What would count as a miss.**

- *Log, camera.* Any frame from f47 to the hand-back where the reskin-only cast's focal distance
  is not the stock control's; any frame where the composition's is not the table above (the
  headless composed run's value, frame for frame, on f133 to f171); a hand-back more than two
  frames from the control's.
- *Log, colours.* The probe does not log a palette's contents, so the log can only say what was
  read. A (depth, palette, page) group or a sprite palette that one cast reads and another does
  not; a recoloured palette read outside its stock window by more than two frames in the
  reskin-only cast. (Under the wider frame the headless run moves four creature windows by one
  frame; the composition is allowed that.)
- *Frames.* The reskin-only cast framed differently from stock at any time. The composition not
  visibly wider than the reskin-only cast after about 14.5 s, or wider before about 12 s. The fire
  field (about 18.5 s to 22 s) still orange. The bird recoloured. Anything of the party, the
  enemies or the HUD changed.

**One correction to section 11 before the cast.** It says the Phoenix composition "has never been
cast". The bytes have been: `17b6dcb6...` is W5's "combined-v2" container, deployed and watched by
the owner on 2026-07-26 ("the pull back works, set edges look fine", `PLAN.md`, W5). What had not
been done is a build of it by the compose route, and a cast through the harness with a probe log
and a stock control beside it.

### 13.2 What following the tutorial built

Tutorial 14 was followed as written, from two fresh scaffolds of ef211, into
`C:\gd\SCRATCH\summon-format\tutorial14\work\`.

| | Reskin | Composed | Bytes from stock |
|---|---|---|---|
| The tutorial's prose, as it stood | `98e93e92513d...` | `725264d6a2c1...` | 2,377 |
| The committed specs, and the record | `4daab8ade693...` | `17b6dcb630bd...` | 2,375 |

**The prose did not build the hash the record names.** It gave the hues (250, two rows at 280, one
at 240) and no saturation. `phoenix_reskin.toml` lowers the saturation of seven rows to between
0.80 and 0.95. With those seven numbers on the same scaffold the build is `4daab8ade693...` and the
composition is `17b6dcb630bd...`, so the saturations are the whole difference, and the record's
hash is confirmed. The tutorial now carries the key row by row, and
`test_following_tutorial_14_builds_the_container_that_was_cast` follows it on a fresh scaffold.

Findings on the way, each fixed (section 13.7 has the list).

### 13.3 The casts

Bench 30301, row "Stock Phoenix", three launches through the harness (`author_pass_cast.py` with
`AUTHOR_CAST=phoenix`), 4 of 4 checks each. Between launches one thing changed: nothing, then the
reskin deployed, then the composition deployed over it.

| | Stock | Reskin alone | Composition |
|---|---|---|---|
| Container in `FF9CustomMap` | none | `4daab8ade693` | `17b6dcb630bd` |
| Frames | 130 over 36.6 s | 129 over 37.2 s | 135 over 39.2 s |
| Probe log, MESH rows for effect 211 | 10,896 | 10,935 | 11,242 |
| Its cinematic starts later than the stock cast's by | | 0.45 s | 2.55 s |

The last row was not predicted. A launch does not start the effect the same time after the
command, so frames paired by seconds would have been 2.5 s apart. The lags are where each cast's
brightness over time best matches the stock cast's (r 0.98 and 0.95); the sheets apply them.

**The probe log** (`phoenix_compose_score.py`, 7 checks; with the wrong log handed in as the
composition or as the reskin it misses 2 and 1):

| | Predicted | Logged |
|---|---|---|
| Stock control, focal distance | 300, 512 from f47, the ease from f133, 384 from f172, 300 at the hand-back | that, on all 435 logged frames; hand-back f455 |
| Reskin alone | the control's on every frame | equal on all 343 frames compared; hand-back f455 |
| Composition | 512 to f132; the headless composed run's value on each eased frame; 288 from f172; hand-back within 2 frames | 512 to f132; all 33 logged eased frames equal; 288 on all 257 logged frames f172 to f454; hand-back f455 |
| Composition against the control | lower from f133, the same before | lower on 266 of 266 frames f133 to f454; no frame before f133 differs |
| Groups read | the same in all three casts | 31 in each (26 depth, palette and page groups, 5 sprite palettes), none in one cast only |
| Recoloured palettes | ten read, each in its stock window; `x0_y243` never | ten read; in the reskin-alone cast every window within 2 frames of the control's; `x0_y243` in no cast |

**One prediction missed, and it was the prediction.** 13.1 says the view matrix does not change on
any frame. The composition's differs from the control's on 29 of 343 frames (the rotation on 9 of
them). But the reskin-alone cast, which has the control's camera bytes, differs from the control on
33 (rotation on 10). The matrix is not the same from one launch to the next, so "no frame" was
never available. The check now holds the composition to that band. The warning was in the
calibration and was not read: the 2026-11-28 cast already differed from headless on 7 of 395
frames.

**The frames. What I looked at:** two contact sheets, at the reduced size they open at, and no
single frame at full size. They hold every composition frame from 2.5 s to 36.5 s (118 of 135),
each under the stock and the reskin-alone frame nearest in time:

    C:\gd\SCRATCH\summon-format\tutorial14\casts\2026-11-30\frames\sheet-stock-over-reskin-over-composed-a.png   (2.5 s to 21.5 s)
    C:\gd\SCRATCH\summon-format\tutorial14\casts\2026-11-30\frames\sheet-stock-over-reskin-over-composed-b.png   (21.5 s to 36.5 s)

**What they show.** A description, not a verdict. Times are the stock cast's.

| About | Stock | Reskin alone | Composition |
|---|---|---|---|
| to 5 s | the battle fades to black | the same | the same |
| 5.4 s to 7.5 s | a dark red swirl, a white ring | the same colours | the same |
| 7.7 s to 10.4 s | a white starburst over orange | violet sparks in it from about 9.7 s | as the reskin |
| 10.4 s to 11.9 s | the bird close up: yellow, red, green and violet feathers | the same bird | the same bird |
| 12 s to 15 s | the bird in rings of light, orange sparks | the bird the same; the sparks blue-violet stars | the same colours; the bird smaller in frame by about 13.5 s |
| 15.4 s to 17.5 s | rays over the ground, orange embers | blue-violet stars | the same, in a wider frame |
| 18.1 s to 21.2 s | the fire field: an orange and yellow dome, then flames under the bird | the dome and the flames magenta and violet; the bird yellow and orange | the same colours; dome and bird smaller, a dark band above the dome |
| 22.4 s to 24.2 s | an orange ball of fire, the bird circling it | the ball pink and magenta with blue-violet patches | the same, smaller |
| 24.8 s to 25.7 s | the bird close up, yellow | the bird yellow, violet behind it | the same |
| 27.3 s to 32.5 s | warm white sparkles, then orange star crosses filling the frame | violet-white sparkles, blue-violet crosses filling the frame | the same colours; the cluster smaller and centred |
| from 32.7 s | the battle, the enemy falling | the same | the battle; a different enemy formation |

Against 13.1: the fire field was predicted from 18.5 s to 22 s and is on the sheets from 18.1 s to
21.2 s; the first recolour was predicted at 9.5 s and is there at about 9.7 s; the hand-back was
predicted at 33 s and the battle is back at 32.7 s. The reskin-alone cast is framed as stock in
every pair. The bird keeps its colours. Party and HUD are stock. The other enemy formation in the
third launch is the bench's encounter, not the edit.

Not picked out: the pieces the two warm-locked palettes should leave warm between 11 s and 18 s, and
the three small reads (`x0_y248`, `x0_y245`, `x176_y244`).

**The widening, measured on the frames** (`cast_scale_fit.py`: the scale about the frame centre that
best maps one cast's frame onto another's; 288 / 384 predicts 0.75):

| Stock clock | Stock to reskin alone | Reskin alone to composition |
|---|---|---|
| 5 s to 11.5 s | 1.000 (20 pairs) | 0.987 (14) |
| 11.5 s to 14.5 s, the ease | 0.987 (9) | 0.725 (4) |
| 14.5 s to 20 s | 1.012 (12) | 0.769 (8) |
| 20 s to 26 s | 1.000 (20) | 0.725 (18) |
| 26 s to 32.5 s | 0.962 (22) | 0.750 (10) |

Medians. The fit steps by 0.0125 and the particles of two launches are not the same particles; the
probe log's focal distance is the measurement and this agrees with it.

**The look is not judged by this session.** The owner approved these bytes as cast on 2026-07-26;
nobody has looked at today's frames but this session, at sheet size. All of them:

    C:\gd\SCRATCH\summon-format\tutorial14\casts\2026-11-30\frames\stock\phoenix-tutorial-stock-NNN.png        (000 to 129)
    C:\gd\SCRATCH\summon-format\tutorial14\casts\2026-11-30\frames\reskin\phoenix-tutorial-reskin-NNN.png      (000 to 128)
    C:\gd\SCRATCH\summon-format\tutorial14\casts\2026-11-30\frames\composed\phoenix-tutorial-composed-NNN.png  (000 to 134)

Each run's `report.json`, `*.shots.json` and probe logs are in `...\2026-11-30\stock`, `reskin` and
`composed`. The three logs were NOT added to `capture-logs`, so no gate that counts that folder
moved.

**By the way, Ramuh's second keyframe.** Section 4 could not pick out shot B in the frames. The
probe log has the focal distance on every frame (PSXCAM rows), which that pass did not use. In the
two logs of 2026-11-29: stock 512 from f103 and the edit 256 on f103 to f205 (shot A); stock 490 on
f318 to f341 and the edit 245 on f317 to f340 (shot B). Both keyframes were cast.

### 13.4 A composed deploy over a live reskin, and the reverts, on the install

The default staging roots, as the tutorial uses them. Manifests: `install-before.json` (2,536
files, before the bench) and `install-bench-deployed.json` (2,555), both in
`C:\gd\SCRATCH\summon-format\tutorial14\`.

| | Step | `FF9_Data\SpecialEffects\ef211` in `FF9CustomMap` | Revert scripts and backups | Against the bench manifest |
|---|---|---|---|---|
| 1 | bench deployed, `--id 30301`; stock cast | absent | none | equal |
| 2 | `summon-reskin deploy ... --dry-run` | absent | `reskin\ef211\dry-run\` only | equal |
| 3 | `summon-reskin deploy phoenix_reskin.toml --mod-folder FF9CustomMap`; cast | `4daab8ade693` | `reskin\ef211\revert_summon_reskin_ledger_211.py`; no backup (there was no file) | 1 new |
| 4 | `summon-rescore deploy phoenix_rescore_composed.toml ... --dry-run` | `4daab8ade693` | `rescore\ef211\dry-run\` only; the reskin's revert scripts byte-identical | 1 new |
| 5 | `summon-rescore deploy phoenix_rescore_composed.toml --mod-folder FF9CustomMap`; cast | `17b6dcb630bd` | `rescore\ef211\revert_summon_camera_211.py`; one backup, `ef211.pre-20261130-095003` = `4daab8ade693`; the reskin's scripts byte-identical | 1 new |
| 6 | `summon-rescore revert phoenix_rescore_composed.toml` | `4daab8ade693` | both still on disc | 1 new |
| 7 | `summon-reskin revert phoenix_reskin.toml` | gone, and the `SpecialEffects` folder with it | both still on disc | equal: 2,555 files, 0 gone, 0 new, 0 changed |
| 8 | `revert_deploy_30301.py` | | | against `install-before.json`: 2,536 files, 0 gone, 0 new, 0 changed |

The file went composed, reskin-only, gone. 30301 is unregistered and the harness closed the game
after each launch. The staging roots this made under `C:\gd\SCRATCH\summon-transplant\` (`reskin\ef211`,
`rescore\ef211`) were removed afterwards: their revert scripts were spent and aimed at the install.

### 13.5 The same two reverts in the wrong order, and a spent one run again

Not on the install: on Phoenix's real bytes in a scratch mod folder
(`...\tutorial14\revert-order\`), with the ledger as it was.

- **The reskin's revert first.** It deleted the composed container, a file it had not written, and
  exited 0. The camera's revert then restored its backup, the reskin-only file. Both reverts had
  run and `ef211` was live as `4daab8ade693`.
- **In order, then the camera's revert a second time.** After the file was gone, the spent script
  copied its backup back in: `4daab8ade693` live again, exit 0. Its own header said "Idempotent:
  safe to run more than once".

Neither happened on the install, where each revert ran once and in order. Either would have left a
recolour live in the shared install with nothing saying so.

**Fixed** (`5e8e83a2`, one commit, so it can be taken out alone). A deploy records the sha256 it
wrote. Its revert reads the live file first and acts only on its own:

| The live file is | The revert |
|---|---|
| what this deploy wrote | restores or deletes, as before |
| what was there before the deploy, or absent when nothing was | `already reverted`, exit 0 |
| anything else | `NOT REVERTED`, says whose file it is not, changes nothing, exit 1 |

`--force` on the script is the old behaviour. A plan written before the change has no hash and
acts as it did. Run again on the real bytes with the fix (`...\revert-order-after-fix\`): the
reskin's revert out of order exits 1 and leaves `17b6dcb630bd`; the camera's restores, and at once
again says `already reverted`; the reskin's deletes, and again says `already reverted`; the camera's
spent revert then exits 1 and puts nothing back.

**This is a change to what a revert does**, made without asking. Two things an owner might read
differently: a spent revert whose stack is gone exits 1 and not 0, and the override is `--force` on
the script by hand, not a flag of the verb.

### 13.6 The paint lane's two-step through the CLI, on Ramuh

Offline, in `...\tutorial14\two-step\`, on re-aimed copies of `ramuh_author_reskin.toml` and its
camera sibling. Every step is the CLI's.

| | Command | Result |
|---|---|---|
| 1 | `summon-reskin export-art --ef 186 --art-lane paint`; the scenery stamps | art written |
| 2 | `summon-reskin build <spec>` | refuses: THE RECOLOURED-PALETTE REFUSAL, naming `--clut-only` |
| 3 | `summon-reskin plan <spec> --clut-only` | `af3d48eb04f9...`, 1,742 bytes, nothing written |
| 4 | `summon-reskin build <spec> --clut-only --out <stage>` | stages `<stage>\clut-only\`, `af3d48eb04f9...`; prints the `export-art --from` line |
| 5 | `summon-reskin verify <spec> --clut-only --out <stage>` | PASS |
| 6 | that `export-art --from` line; the creature stamp | art written |
| 7 | `summon-reskin build <spec> --out <stage>` | `caca82805c31...`; the art guard says the paint art was re-exported against the recoloured row |
| 8 | `summon-reskin verify <spec> --out <stage>`, then `verify --clut-only` again | PASS, PASS: both builds staged, neither over the other |
| 9 | one byte flipped in the recolour-alone stage | `verify --clut-only` FAILS (DIVERGES); `verify` still passes; restored, it passes |

The two hashes are the record's (section 12). `verify --clut-only` now has a test
(`test_verify_clut_only_holds_the_recolour_alone_and_never_the_full_build`), which also covers
`plan --clut-only`. That test holds behaviour that was already right; it did not fail first.

One finding, at step 2. The paint row points at art the two-step has yet to make, and the refusal
said that file "was rendered against the STOCK row". It did not exist. The advice was the right
one all the same. Fixed: it says the file is not there yet, where it looked, and what makes it.

### 13.7 Findings, and what was fixed

Each kit fix has a test that failed before it.

| | Finding | Kind | Fixed |
|---|---|---|---|
| 20 | Tutorial 14's prose does not build the container its example is. It gives no saturation, and never says where "the shipped Phoenix spec" is | misled | the tutorial has the key row by row, the spec's path, and the hash each step prints; two study tests hold it |
| 21 | "checking each one's own frontier in the scaffold's comments": the scaffold prints no hue frontier. "one page tops out at 240 and says so": nothing says so, the row fails the gate at 250 | misled | the tutorial says what happens: `plan` fails the gate and names the rows |
| 22 | Two of Phoenix's rows hold no cold key at all, and the tutorial did not mention them | stopped | the tutorial names them and says to leave them at identity |
| 23 | The failed luminance gate printed its three lowest rows, failing or not, with no floor and no way on | misled | `4e1319ad`: the floor, every row under it and none over it, and what clears it |
| 24 | "renders preview PNGs of every recoloured page": on Phoenix one of eleven recoloured palettes has a preview | misled | the tutorial says which previews there are |
| 25 | "emits a revert script beside it": the script is in the staging root, not beside the override | misled | the tutorial says where, and the name the report prints |
| 26 | The reskin's revert deletes a composed container laid over it; a spent revert run again restores its backup | unsafe | `5e8e83a2` (13.5); `SUMMONS.md` and the tutorial give the order and what a refusal looks like |
| 27 | THE RECOLOURED-PALETTE REFUSAL calls art that does not exist stock-rendered | misled | `0c395a87` |
| 28 | Section 11: "has never been cast". The bytes were cast and approved on 2026-07-26 | the record | corrected in 13.1 and at section 11 |
| 29 | Section 4: shot B "not picked out". It is in that cast's own probe log | the record | 13.3 |

Tooling: `author_pass_cast.py` takes the summon from `AUTHOR_CAST`; `part_cast_sheets.py` takes
`--rows` (more than two casts) and `--lag`; `phoenix_compose_score.py` and `cast_scale_fit.py` are
new.

### 13.8 Checks, and what was not run

Each in its own command, on the branch as merged.

| | |
|---|---|
| Kit summon tests (`pytest tests -k summon -n 6`, from `ff9mapkit/`) | 1,062 passed, 4 skipped (5 new) |
| Study tests (`pytest ../studies/custom-summons/tier-w ../studies/custom-summons/headless -n 4`) | 449 passed, 1 skipped (2 new, in `test_author_pass.py`) |
| `test_docs_cli_drift.py`, `test_provenance_tripwire.py`, `test_cli_game_flag.py` | 15 passed, 1 skipped |
| `docsite/tests/test_tutorial_system.py`, `test_docsite.py` (tutorial 14 changed) | 33 passed |
| `author_pass_gates.py` | 7/7, on a fresh export |
| The install against `install-before.json` (`install_manifest.py check`) | 2,536 files; 0 gone, 0 new, 0 changed |

Not run, not checked:

- The look of anything. No frame was opened at full size.
- The full kit suite; the nightly gate owns it. The other tier-w boards were not re-run: nothing
  here changes a byte a spec builds, and the four hashes above are the record's.
- The revert guard on the other lanes that use the same ledger was run through their tests only,
  not by hand: the texel lane's deploy, and a `ModFileList.txt` line (those entries carry no hash
  and act as before).
- A revert script written before the guard, run after it: by reading, it is the old template and
  is unchanged. No such script was run.
- The wrong order was never run on the install, only in a scratch mod folder.
- One cast of each container. A launch is one roll of the effect's dice.
- The paint lane's two-step on a second summon; `--brief` on `verify` and `deploy` on real bytes
  beyond the two `deploy --brief` runs here; a reskin built on a staged rescore.
