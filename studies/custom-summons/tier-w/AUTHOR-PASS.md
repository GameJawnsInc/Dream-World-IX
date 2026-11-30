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
pinned hash, was built the next day and closes findings 2 and 18 (section 11).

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
    every texel row is off for that build. *Left:* a guard that accepts such art (section 6).
11. **`[ok]` on a gate that did not run.** The self-check prints `[ok] W2's rescore edits are
    disjoint from this reskin's` above a line that says SKIPPED and UNPROVEN, and counts it in
    "18/18 gates". *Left.*
12. **"unsampled" for texels the blit shows.** The stripes on `cell.s0.x640_y256` are reported
    "live 0, unsampled 9210", which reads as an edit nobody will see. The next line says the scroll
    blit copies them in, and they are on screen in the cast. *Left.*
13. **Previews of the recolour.** Tutorial 14 says `build` renders a preview of every recoloured
    page. On a spec with both tables it stages the repainted pages' previews only; `plan --previews`
    renders the rest. *Fixed* in the tutorial. *Left:* the build itself.
14. **"stock sha256" on bytes that are not stock.** On the `--from` route the camera report labels
    the supplied container's hash "stock sha256". *Left.*

### Friction: it worked, slowly

15. **`hue_rotate = 0.0` on every scaffolded row.** The scaffold recommends `hue_to`; adding it
    refuses until the other line is deleted. The message is clear. *Fixed* in the docs only.
16. **Two scaffolds, merged by hand.** `scaffold` and `export-art` each write a `[reskin]` file. The
    texel rows are copied across and their `source` paths re-based. *Left.*
17. **Volume.** `plan` on this spec is about 310 lines. Several are single paragraphs of one to
    three thousand characters about depth channels that no row of the spec touches, and the reskin
    scaffold repeats one 1,100-character `note` on eight rows. The two lines that say what the edit
    did sit in the middle. *Left.*
18. **The hash is pinned by hand again after every reskin rebuild.** *Closed 2026-11-30* with
    finding 2 (section 11): the composed camera spec is pinned to stock and never re-pinned.
19. **The two-step needs a second copy of the spec** with its texel rows off, and a copy of the
    camera spec beside it for the orthogonality gate to find. *Left* (with finding 10).

### What held

- Every scaffold built 0 changed bytes as written.
- `verify` matched on both verbs, and the staged bytes matched an independent diff.
- The dry run kept to its own folder and printed the command that rehearses its revert.
- The deploy's ledger and its revert left the install exactly as the manifest had it.
- The scroll-blit disclosure was right: paint the source band and the blit shows it.
- `cell.s0.x640_y256` is a page the kit hands out on the displacement model alone, with no key. Its
  stamp is on screen.

## 6. Left for later

One line each.

- **A retime.** Ship the study's read-only two-clocks report as `summon-rescore clocks --ef N`
  first, so an author can see whether an effect has a clock pair to move at all.
- **Compose without a pin (findings 2, 18).** BUILT 2026-11-30, as proposed: section 11.
- **The two-step without a second spec (findings 10, 19).** `summon-reskin build --clut-only`, and
  an art guard that checks the page's own bytes and palette row instead of the whole container.
- **Skipped gates (finding 11).** Print `[--]` and report "16 of 16 gates, 2 skipped".
- **Blit-fed texels (finding 12).** Count texels inside a scroll blit's source band apart from the
  dead pad.
- **Recolour previews on a composed build (finding 13).** Render them, as `plan --previews` does.
- **The label (finding 14).** "source sha256" when the bytes came from `--from`.
- **One scaffold (finding 16).** `export-art --spec <file>` appends its rows to an existing spec,
  with paths relative to that file.
- **Volume (finding 17).** Print each law once at the foot and key rows to it; `--brief` prints the
  targets and the self-check only.
- **A commented `hue_to` (finding 15).** The scaffold writes `# hue_to = <measured mean>` beside
  each `hue_rotate` line.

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

The owner approved one item of section 6: "Yes, build it". The other six stay proposals.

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
bytes from stock. That composition has never been cast.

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
- A pose edit, a container with runtime-chosen camera ops, and a reskin with a co-transform or
  spill row were not composed. The compose reads none of those differently, but none was tried.
- The full kit suite, and the tier-w boards that read neither lane (`screen_gates`, `drawn_gates`,
  `render_target_gates`, `scroll_blit_gates`, `readership_gates`, `u1_gates`, `w6b_gates` and the
  `w6b2`/`w6b3` boards, `cast_log_check`).
- The other order (a reskin built on a staged rescore) still has no compose and is still untried.
