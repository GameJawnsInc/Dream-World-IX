# 14 — Recolour and reframe a stock summon in place (`summon-reskin` / `summon-rescore`)

```toml
[tutorial]
track = "D"
goal = "Edit a stock summon's palette and camera in place, no new model."
requires = ["game", "gui", "assets"]
```

Edit a **stock** FF9 summon's own cinematic — its palette, its camera — with no donor swap and no
new model at all. Where tutorial 11 wears a stock summon's bones with *your own* creature,
`summon-reskin` and `summon-rescore` edit the stock creature's own container bytes in place: a CLUT
recolour (reskin) and a camera pose/focal-distance reframe (rescore), each spliced back at the exact
same file offsets so nothing else in the container moves. Design notes, the full spec-toml schema,
every refusal, and the laws behind them: [SUMMONS.md](../SUMMONS.md).

> **Part A is done in the Workspace**, in **Battles ▸ Summons**. Parts B (camera) and C (texture
> repaint) are command-line: the tab has no camera or repaint controls. It does show what both
> start from. Its **Camera shots** card lists each shot's letter, focal keyframes (H and frame) and
> camera moves, the table `summon-rescore read` prints, without the chunk and sub-file numbers an
> `[[edit]]` needs. Its **Texture pages** card draws every page and scenery cell it can decode, but
> exports none. Run Parts B and C in a terminal ([CLI.md](../CLI.md)).

**Prerequisites:** the kit set up with the `assets` and `gui` extras
(`py -m pip install "ff9mapkit[assets,gui]"`; both verbs read the stock container out of your
install's `resources.assets` via UnityPy); the FF9 install; nothing else. **Stock Memoria is
enough** — neither verb touches the engine DLL, only mod-folder data. Open **Dream World IX
(Workspace)** from the Start menu (`ff9mapkit-workspace`; from a source checkout,
`py apps\ff9_workspace.pyw`).

This tutorial works one effect end to end: **Phoenix, `ef211`** — chosen deliberately, not for
being the easiest case: its creature hits a real refusal partway through, so the guard rails are
seen doing their job rather than just read about.

## Part A — recolour it: `summon-reskin`

Every step is a control in **Battles ▸ Summons**. Each of the five job buttons saves the spec, then
runs the same `ff9mapkit summon-reskin` command on it and prints its whole report in the **Output**
panel, so a refusal there is the kit's own, word for word. The commands themselves are under
[Part A from the command line](#part-a-from-the-command-line).

### 1. Pick the summon

Open **Battles ▸ Summons**. Type `phoenix` (or `211`) in **Search name or id…** and click
**Phoenix (full) · ef211**. **Summons only** is ticked by default; untick it to list every named
battle effect.

The pick reads `ef211` out of your install (a few seconds) and does in memory what `scaffold` does
on the command line. It derives every palette the container actually declares, creature parts *and*
the effect's own scenery cells, whichever exist. It measures each one's hue, saturation and value
and its 5-bit headroom, and starts one row per palette **at identity** (hue rotated by 0°,
saturation ×1.00, value ×1.00). The header under the title names the stock bytes:
`ef211 · … bytes · sha256 5d028c0bae62… · read from …`. That hash is the drift guard
(`expect_sha256`) the saved spec will carry.

A row a gate would refuse (a shared palette, say) starts with **In the build** unticked and is
marked in the list (`off`, `shared`, `multi-writer`, `dual-depth`), with the reason printed under
its measurements. A shared palette needs **Acknowledge shared**. A multi-writer cell needs every
writer named, all in the **Set to** form. A dual-depth cell is refused outright, with no key.
Nothing has been recoloured yet, and nothing has been written: this step only reads.

### 2. Read what it found

**Texture pages** draws every page the container can decode, creature pages and scenery cells, and
counts the scenery cells it cannot (`summon-reskin export-art --ef 211` names each one). **Palettes
and recolour** lists one row per palette with a swatch strip. Click a row to see its name (such as
`pal.s0.x0_y247.e256`), its measurements (entries, depth, VRAM cell, mean H/S/V, peak and
headroom), its knobs, its **stock** and **built** swatches, and the pages drawn through it.

Two things about Phoenix specifically are worth watching for before you touch anything, because they
are exactly the refusals [SUMMONS.md](../SUMMONS.md#the-laws-behind-the-refusals-house-voice-study-grounded)
documents in the abstract:

- **The `creature.part0`–`part5` rows will not build at a cold hue.** Phoenix
  is one of the two most saturated creatures in the whole stock cast, and its fire ramp's apparent
  brightness is carried by *hue*, not by value — rotate it cold and the gate that protects relative
  luminance ordering refuses. This is THE SATURATED-RAMP LAW, not a bug in your numbers; leave the
  creature rows at identity (or **Set to** a hue within stock ±25°) and read the scenery instead.
- **The scenery rows (`pal.s0.x…`) are where a Phoenix reskin actually lives.** Set a shared cold
  key across them.

### 3. Dial the art

The knobs are the ones a `[[reskin.target]]` row has:

| control | spec key | what it does |
|---|---|---|
| **In the build** | `enabled` | off, the row states its intent and splices nothing |
| **Hue**, **Rotate by** | `hue_rotate` | a delta in degrees from the palette's own hue (−180 to 180) |
| **Hue**, **Set to** | `hue_to` | the absolute hue the palette's mean hue lands on (0 to 360) |
| **Saturation** | `saturation` | a scale (the slider runs ×0 to ×2, the box to ×4) |
| **Value** | `value` | a scale, same range |
| **Acknowledge shared** | `acknowledge_shared` | needed before a palette more than one model reads may be recoloured |
| **Acknowledge headroom** | `acknowledge_headroom` | needed before a value above ×1 on a row already at 31 of 31 |
| **Note** | `note` | free text, carried into the spec and its reports |

A row is in one hue form or the other, so it can never state both (the kit refuses a row that
does). Switching between **Rotate by** and **Set to** restates the same colour: on an untouched
row, **Set to** shows the row's own mean hue and changes nothing.

Every move rebuilds the spec in memory through the kit's own builder and redraws from the
container that build returned: the list swatch, the **built** swatch, the pages, and the row's
measurement line (`as built: mean H … → …`, the bytes that differ, the clipped count, `luma rho`).
**Show stock** flips the pictures under the swatches between the stock palette and the built one.
**Reset row** puts the selected row back the way `scaffold` writes it. The **Spec and build** card
shows the **reskin sha256** of what the rows build, the line `plan` prints, and the self-check's
verdict, or the kit's refusal in its own words.

Start with the fire field: click `pal.s0.x0_y247.e256`, choose **Set to**, and enter `280` (violet,
which pushes INTO the channel additive blending keeps, R). Leave **Saturation** at ×1.00: never
lower saturation on an already-max-sat fire ramp. In the saved spec that row reads:

```toml
[[reskin.target]]
name    = "pal.s0.x0_y247.e256"   # the fire field -- the largest thing on screen
hue_to  = 280.0
saturation = 1.0
value      = 1.0
```

Repeat for the other scenery rows at the set key, 250°. Not every row can hold it, and nothing in
the tab's starting rows says which: the self-check does. Key them all and the **Spec and build**
card says the self-check FAILS and that Build and Deploy will refuse to stage; **Plan** (step 5)
names every row under the luminance floor (0.90) with its number. On Phoenix that is three rows.
`pal.s0.x0_y245.e256` passes once it is brought back to 240°. `pal.s0.x0_y246.e256` and
`pal.s0.x192_y244.e16` pass at no cold hue: click **Reset row** on each and leave them stock. A
set key is a target, not a uniform: each palette holds it only as far as its own ramp allows. Seven
more rows are pure grey, which a hue rotation cannot move; `plan` lists them.

**The key that was cast, row by row.** It is the spec
`studies/custom-summons/tier-w/phoenix_reskin.toml` in the repository, whose comments carry the
measurement behind each number. **Open spec…** will not load that file (it carries an
`[reskin.orthogonality]` table, which the tab does not edit), so dial these numbers in by hand:

| row | `hue_to` | `saturation` |
|---|---|---|
| `pal.s0.x0_y247.e256` (the fire field) | 280 | 1.00 |
| `pal.s0.x80_y244.e16` | 280 | 1.00 |
| `pal.s0.x0_y245.e256` | 240 | 0.85 |
| `pal.s0.x0_y242.e256` | 250 | 0.80 |
| `pal.s0.x0_y243.e256` | 250 | 0.80 |
| `pal.s0.x0_y248.e256` | 250 | 0.80 |
| `pal.s0.x32_y244.e16` | 250 | 0.85 |
| `pal.s0.x160_y244.e16` | 250 | 0.90 |
| `pal.s0.x112_y244.e16` | 250 | 0.95 |
| `pal.s0.x144_y244.e16` | 250 | 0.95 |
| `pal.s0.x176_y244.e16` | 250 | 1.00 |

Every other row stays as the tab started it: the six creature rows, the two rows that cannot
hold the key, and the seven grey ones (at 250° or at identity a grey row builds the same bytes).

With exactly those numbers on fresh rows, **reskin sha256** reads `4daab8ade693…` (and `plan`
prints `reskin sha256  : 4daab8ade693…`) on an install whose stock `ef211` is `5d028c0bae62…`. The
two 280° rows are not a guess: a first, colder and less saturated key washed out in a real cast, and
280° at full saturation is what the calibration produced (THE ADDITIVE-COMPOSITING COROLLARY,
[SUMMONS.md](../SUMMONS.md#the-laws-behind-the-refusals-house-voice-study-grounded)). The lowered
saturations on the other rows are a choice about the look, not something a gate asks for: leave
every **Saturation** at ×1.00 and you have a different reskin that builds just as well
(`98e93e92513d…`).

### 4. Save the spec

Click **Save spec**. The first save asks where: name it `phoenix_reskin.toml`, in the folder you
will run Parts B and C from, so the file names there match (the tab's own suggestion is
`ef211_reskin.toml`); the **Spec file** box shows where it went. **Save as…** writes a copy under
another name, and the **Save spec** label gains a `*` while the rows have unsaved changes.

The file is an ordinary `summon-reskin` spec that the command line reads unchanged: the guards
(`expect_sha256`, the spans, each row's `expect_*`) derived from your own bytes, then your numbers.
Without asking, Save only rewrites a file this tab opened or wrote in this session; replacing any
other existing file has to be confirmed in the save dialog. **Open spec…**
continues a saved spec for the selected effect. It refuses a spec for another effect, one derived
against different bytes (the drift guard), and one carrying tables the tab does not edit
(`[[reskin.texel]]` rows, `[reskin.orthogonality]`, `readership`, `allow_unguarded`,
`acknowledge_texanim`); edit those by hand and run them from the command line.

### 5. Plan — resolve every target, no write

Click **Plan**. The **Output** panel prints the resolved delta for every enabled row (old value →
new, byte count, the luminance-ordering ρ each recoloured palette survives at) and every refusal a
disabled or misconfigured row would hit if you switched it on. Nothing is written to disk.

The tab already rebuilds on every knob, so you can dial without planning each time. **Plan** prints
the full report, a few hundred lines on a real summon, and it is the one that lists every gate with
its measurement: read it at least once before you deploy.

### 6. Build — stage it locally

Click **Build**. It reads the install again (re-checking the drift guard), splices every enabled
target, re-parses the patched container through the same reader that decoded it (the self-check),
renders previews, and writes the container + a manifest + a standalone deploy/revert script pair
under the kit's own per-effect staging folder; the report names it. The previews are a swatch
sheet of every palette, the creature pages (for the creature rows that are on), and each scenery
palette whose texels the container can resolve. On Phoenix that is one of the eleven recoloured
palettes, the fire field. The report prints `NO PREVIEW` and its reason for some of the others, and
says nothing about the rest, so most of this reskin is first seen in a cast.

The staging folder is local-only: a checkout path, a mod-asset tree, or (without an explicit allow)
the game install all refuse outright. This step never writes into your live mod folder.

### 7. Verify — check what's staged, as bytes

Click **Verify**. It re-derives the container from the spec and the install *right now* and
compares it byte-for-byte against what step 6 wrote, in the same staging folder — not "did a file
get written" but "are the bytes on disc still what this spec produces today". A stale manifest, a
missing preview, or a hand-edited container are each reported as their own distinct failure.

### 8. Deploy — rehearse, then write the override

**Mod folder** says where Deploy writes. Left empty, the kit chooses, exactly as on the command line
without a flag: `$FF9_MOD_FOLDER`, else the nearest `.ff9deploy.toml`, else `FF9CustomMap`. A folder
typed there or picked with **Browse…** is used as given (it is passed as `--root`), so give the mod
folder's full path.

**Rehearse (dry run)** is ticked by default. Click **Deploy** like that first: it stages into a
local mirror with its own staging root (`<staging root>/dry-run`), exercises the ledger and its
revert script, and touches no mod folder. Read the report, then untick **Rehearse (dry run)** and
click **Deploy** again.

That writes straight into `<mod folder>/FF9_Data/SpecialEffects/ef211` (extensionless — the
engine's on-disc override path reads the raw name) through the same write/backup/readback ledger
every summon verb uses, and writes a revert script into the staging root (not into the mod folder;
the report prints its path as `ledger_revert`). **Deploy refuses outright** if that mod folder
already carries a `ModFileList.txt` — see THE SILENT-FALLBACK LAW in
[SUMMONS.md](../SUMMONS.md#the-laws-behind-the-refusals-house-voice-study-grounded); this verb never
creates one either.

### 9. Cast it, and judge

No relaunch, and no `~ → Reload` — the override is re-read from disc on every cast. Fight anything
that summons Phoenix (or trigger your own bench encounter) and watch the fire-field key change while
the bird itself keeps its stock colouring — that split is the refusal from step 2 made visible
on-screen, not a mistake. If nothing changed at all: check the failure table in
[SUMMONS.md](../SUMMONS.md#the-laws-behind-the-refusals-house-voice-study-grounded) (the silent-fallback law) — a wrong mod folder, a stray extension, or another
`FolderNames` entry shipping its own `ef211` earlier in priority all produce the identical symptom,
because `SFX.Play` logs nothing on a miss.

### 10. Revert

Untick **Rehearse (dry run)**, then click **Revert**. With it ticked, **Revert** undoes only the
rehearsal, never a real deploy.

It runs the ledger's own revert script where **the plan recorded its writes**, which for a deploy
is the folder it resolved. The **Mod folder** field is not passed to it, and neither
`$FF9_MOD_FOLDER` nor `.ff9deploy.toml` re-targets it, because a revert's destination is a
historical fact, not a preference — rebasing a plan onto a folder it never wrote to would delete an
override it never created. (Only an explicit `--root`, or a `--mod-folder` naming another folder
than `FF9CustomMap`, on the command line re-targets it.) The script restores the pre-existing file if one existed, deletes the override if it
did not, and drops the `ModFileList.txt` line if one was added. This undoes a deploy, not a mere
build: a build-only stage never touched a mod folder, so there's nothing there to restore — delete
the local staging folder instead if you want to clear it out.

It acts only on the file its own deploy wrote. Run a second time it prints `already reverted` and
changes nothing. If something else has since been deployed over that file it prints `NOT REVERTED`,
leaves the file alone and exits 1 (the tab says `exit 1: a verdict said no`); "Shipping both
together" below is the one place this tutorial can put you there.

### Part A from the command line

The same ladder in a terminal, for experts and scripts. `--brief` and a chosen staging folder
(`--out`) have no control in the tab.

```powershell
ff9mapkit summon-reskin scaffold --ef 211 --out phoenix_reskin.toml   # step 1, written to a file
ff9mapkit summon-reskin plan phoenix_reskin.toml
ff9mapkit summon-reskin plan phoenix_reskin.toml --brief             # only the rows that are on + the self-check
ff9mapkit summon-reskin build phoenix_reskin.toml --out staging/ef211
ff9mapkit summon-reskin verify phoenix_reskin.toml --out staging/ef211
ff9mapkit summon-reskin deploy phoenix_reskin.toml --dry-run          # the Rehearse tick
ff9mapkit summon-reskin deploy phoenix_reskin.toml --root "<FF9>\FF9CustomMap"
ff9mapkit summon-reskin revert phoenix_reskin.toml
ff9mapkit summon-reskin revert phoenix_reskin.toml --dry-run          # preview the revert, write nothing
```

- **The scaffold file.** Every row is written at identity (`hue_rotate = 0.0`, `saturation = 1.0`,
  `value = 1.0`), with a commented `# hue_to = <the row's own measured mean hue>` under it; a row a
  gate would refuse is written `enabled = false`, with the reason and the key it needs beside it.
  To use `hue_to`, delete the `hue_rotate` line, uncomment that one and change its number (a row
  that states both refuses). `scaffold` will not overwrite an existing spec without `--force`.
- **`--out`** names the staging root. Pass the same one to `build` and `verify`, or omit it on both
  and the tool's own per-effect default agrees with itself.
- **`--mod-folder`** follows the resolver (`--mod-folder` > `$FF9_MOD_FOLDER` > `.ff9deploy.toml` >
  `FF9CustomMap`), except that `--mod-folder FF9CustomMap` counts as no flag: it is the default
  name, so a set `$FF9_MOD_FOLDER` or a `.ff9deploy.toml` still wins. **`--root`** names the mod
  folder unconditionally, as the tab's **Mod folder** field does; `<FF9>` above is your game folder.
- **Two different dry runs.** `deploy --dry-run` is the tab's rehearsal; its report prints the
  `revert … --out <staging root>/dry-run` command that rehearses its revert, which is what the tab's
  **Revert** runs while **Rehearse (dry run)** is ticked. `revert --dry-run` only prints what a real
  revert would restore or delete.

## Part B — reframe its camera: `summon-rescore`

The same six-verb shape, a different lever. A summon's camera is not reachable from its own effect
program — it is played by the container's sequence stream, the same block format the battle engine's
camera codec already round-trips — so a rescore reads the shot table, applies a declarative pose/
focal-distance delta, and splices the result back at the **same byte length**, with every duration
untouched (the camera and the effect program are two clocks the original author kept aligned; a
content rescore moves neither).

```powershell
ff9mapkit summon-rescore scaffold --ef 211 --out phoenix_rescore.toml
```

The scaffold prints the shot table (letter, chunk, sub-file, every keyframe's local frame). It does
**not** print a reframe budget: that needs the effect's phase table, which the kit does not recover,
so every shot's line says the budget is UNKNOWN. THE EFFECT-OWNED SCENERY LAW still holds — a shot
that draws the effect's own scenery is tight, and widening the frame there finds the set's edges —
so start with the focal distance and judge the result from a cast. Author one `[[edit]]`:

```toml
[rescore]
effect = 211
label  = "phoenix-w5-focal-pull"
expect_sha256 = "…"           # filled in by scaffold

[[edit]]
shot     = "A"
chunk    = 0
subfile  = 8
sequence = 0
frame    = 87                  # the shot's ONLY focal keyframe -- ef211 has just one camera op at all

focal = { distance = 288 }     # H 384 -> 288 (x0.75): a modest pull back, not a dramatic zoom
```

Phoenix's own camera happens to make an easy first example: it declares exactly one op, one shot,
one sequence (no alternate takes for THE THREE-SEQUENCE TRAP to catch you on), and zero
runtime-chosen ops — so `acknowledge_dynamic_ops` isn't needed here at all. A more typical stock
summon isn't this forgiving: **324 of 372 effects** carry at least one `PLAY_CAMERA arg2=3` op, and
on one of those `build` refuses until `[rescore] acknowledge_dynamic_ops = true` states you
understand that op's target is chosen by the battle field at runtime and cannot be enumerated
offline (THE DYNAMIC-OP DISCLOSURE, [SUMMONS.md](../SUMMONS.md#the-dynamic-op-disclosure)). Then
the same four verbs as Part A: `plan` (prints the delta and the alternates-track verdict), `build`
(splices + self-checks + stages), `verify` (re-derives and byte-compares), `deploy` (writes into the
mod folder, same `ModFileList.txt` refusal), and the emitted revert script.

## Shipping both together — orthogonality

A reskin and a rescore of the *same* effect can share a container, but don't just assume it —
name the sibling and let the tool prove it:

```toml
[reskin.orthogonality]
rescore = "phoenix_rescore.toml"   # resolved relative to THIS file's own directory
```

Once `phoenix_reskin.toml` carries this table the Summons tab will not reopen it; edit it by hand
from here. `summon-reskin verify` (and its `plan`/`build`) then rebuild `phoenix_rescore.toml` from its own spec
and intersect its changed-offset set with the reskin's — an empty intersection is the proof the two
edits land in disjoint bytes. Name a sibling that doesn't exist and the gate FAILS; name none and it
SKIPS with that stated, so an unproven disjointness is never reported as a proven one.

**The proof does not build the container.** Each verb reads stock and deploys to the same file, so
deploying the reskin and then the rescore leaves only the rescore live. To ship both, add two lines
to the camera spec and let `summon-rescore` build the one container:

```toml
[rescore.orthogonality]
reskin  = "phoenix_reskin.toml"    # resolved relative to THIS file's own directory
compose = true
```

```powershell
ff9mapkit summon-rescore plan   phoenix_rescore.toml
ff9mapkit summon-rescore deploy phoenix_rescore.toml --root "<FF9>\FF9CustomMap"
ff9mapkit summon-rescore revert phoenix_rescore.toml
```

`plan`, `build`, `verify` and `deploy` each rebuild `phoenix_reskin.toml` from stock, in memory, and
splice the camera edit onto it: one container, one `revert`. The camera spec keeps the stock
`expect_sha256` the scaffold wrote, however often you change the reskin. `plan` prints what each
half changes and the gate `THE COMPOSED HALVES ARE DISJOINT`. If the named reskin is missing, is for
another effect, or does not build, the camera build refuses and quotes the reskin's own refusal.

With the key of Part A and the one edit of Part B, `plan` prints `rescored sha : 17b6dcb630bd…`,
2,375 bytes from stock. In a cast the recolour shows first in the sparks a few seconds in, and the
frame is wider from shortly after the bird appears until the cinematic ends.

**If the reskin from Part A is still deployed** when you deploy the composed container, the mod
folder has had two deploys of one file, and each has its own revert. Undo the newest first:
`summon-rescore revert phoenix_rescore.toml` puts the reskin-only file back, then
`summon-reskin revert phoenix_reskin.toml` removes it. In the other order the reskin's revert
prints `NOT REVERTED` and leaves the file alone, because the file is no longer the one it wrote.

There is an older route that needs no rebuild of the reskin (build the camera spec `--from` the
reskin's staged container, with the camera spec's hash pinned to it by hand). It still works and is
described in [SUMMONS.md](../SUMMONS.md#one-container-both-verbs).

## Command map

| step | reskin | rescore |
|---|---|---|
| read the install, emit a guarded spec | `summon-reskin scaffold --ef N` | `summon-rescore scaffold --ef N` |
| resolve + print the delta, no write | `summon-reskin plan <spec>` | `summon-rescore plan <spec>` |
| splice + self-check + stage locally | `summon-reskin build <spec>` | `summon-rescore build <spec>` |
| re-derive and byte-compare what's staged | `summon-reskin verify <spec>` | `summon-rescore verify <spec>` |
| write the override into a mod folder | `summon-reskin deploy <spec>` | `summon-rescore deploy <spec>` |
| undo exactly what `deploy` wrote | `summon-reskin revert <spec>` | `summon-rescore revert <spec>` |

## Part C — repaint its texture: the texel lane (`[[reskin.texel]]`)

`summon-reskin` recolours; it cannot move a texel from one palette index to another, so it can
never change a shape, an edge, or a silhouette. The texel lane is the second lever on the same
verb. It covers **creature texture pages** (the one texel class measured free of every hazard the
corpus carries) and, since rung W6b-1, the effect's **own scenery** at three colour depths — see
[Repainting a summon's scenery](#repainting-a-summons-scenery) at the end of this part.
This part walks the emblem walk first: export a paintable page, edit it in index space, build, and
see the composed artifact (a recolour *and* a brand, in one container).

### 1. Export the paintable art

```powershell
ff9mapkit summon-reskin export-art --ef 227 --out art
```

Decodes every creature page Bahamut declares (six parts) to a **P-mode indexed PNG** — the pixels
ARE the palette indices, the loaded palette is display-only (the container stays the palette
authority; this lane writes zero CLUT bytes) — plus a `.coverage.png` per part (green hatch = the
texels no face ever samples; paint there is inert) and two sidecars: `art.manifest.json` (the
stock sha256 drift guard + every page's derived offset/size/palette) and `texel.scaffold.toml` (a
fully guarded `[[reskin.texel]]` table, every row `enabled = false`).

If you already have a spec for this summon — one saved from the Summons tab as in Part A, or written
by `summon-reskin scaffold` — add `--spec <that file>` and the same rows are appended to it, every one `enabled = false` and with
its `source` written relative to that file. That saves copying the rows across by hand in step 3.
(`--ef` can then be left out; the spec names the effect.) Once a spec carries `[[reskin.texel]]`
rows the Summons tab will not reopen it: from then on it is a command-line spec.

### 2. Edit the indexed PNG

Open `tex.part0.png` in a **palette/indexed-mode** editor (not a generic RGBA one — an editor that
flattens to RGBA on save breaks the byte-identity round trip this lane's whole gate rests on).
Paint using the page's *existing* indices only — this lane moves indices around, it never mints a
new colour. Keep `tex.part0.coverage.png` open beside it: anything outside the hatched pad is
readable in-game, anything inside it is on-screen but never sampled.

One boundary matters more than any other: index 0 is the model's transparent cutout on every stock
summon. Paint through it (turning a hole opaque) or over its edge (turning opaque texels into a
new hole) and the build will refuse until you say `acknowledge_cutout_reshape = true` on that row —
THE CUTOUT LAW, [SUMMONS.md](../SUMMONS.md#the-cutout-law-at-the-texel-level). Reshaping a torn
wing edge on purpose is legitimate; painting through a hole by accident is exactly what this catches.

### 3. Author the spec — recolour AND repaint, one container

The texel lane composes onto the CLUT lane rather than competing with it. Reusing `phoenix_reskin.toml`'s shape for Bahamut, one spec can carry both tables:

```toml
[reskin]
effect = 227
label  = "bahamut-emblem"
expect_sha256 = "…"                # filled in by export-art's manifest / summon-reskin scaffold

[[reskin.target]]                  # LEVER #1 -- the CLUT recolour (optional; omit for a bare repaint)
name    = "creature.part0"
enabled = true
hue_to  = 200.0

[[reskin.texel]]                   # LEVER #2 -- the texel repaint
name    = "tex.part0"
source  = "art/tex.part0.png"      # relative to THIS spec file
enabled = true
expect_page_offset = 0x0004a1a0    # filled in by export-art's scaffold
expect_page_bytes  = 0x4000
expect_page_wh     = [128, 128]
# palette_from = "creature.part0"  # optional; omitted = the stock palette, 0 CLUT bytes touched
```

A spec naming only `[[reskin.texel]]` rows is a bare repaint; naming only `[[reskin.target]]` rows
is the plain recolour from Part A. **With both present, `build` resolves the recolour first and
hands its patched bytes to the repaint** — one container, one ledger, one revert, with the two
lanes' changed-byte sets gated disjoint ("THE COMPOSED HALVES ARE DISJOINT" in the self-check).

There's a second route to the same artifact: instead of repeating the `[[reskin.target]]` row
inline, a **texel-only** spec (no `[[reskin.target]]` table at all) can point at an
**already-shipped** reskin spec and compose onto its rebuild:

```toml
[reskin.orthogonality]
reskin  = "bahamut_reskin.toml"    # the CLUT lane's own spec, resolved relative to THIS file
compose = true
```

### 4. Plan, build, verify, deploy, revert — the same ladder

```powershell
ff9mapkit summon-reskin plan   bahamut_emblem.toml
ff9mapkit summon-reskin build  bahamut_emblem.toml --out staging/ef227
ff9mapkit summon-reskin verify bahamut_emblem.toml --out staging/ef227
ff9mapkit summon-reskin deploy bahamut_emblem.toml --root "<FF9>\FF9CustomMap"
```

`plan`/`build` print both lanes' self-checks when both tables are present — the recolour's gates,
then a note that the texel lever is COMPOSING onto its patched bytes, then the texel lane's own
gates (the inverted region partition, the cutout census, the dead-pad report, the texanim
co-transform check, and the region invariant). `build` stages both sets of previews under
`<stage>/previews`: the before/after of every recoloured palette and of every repainted page.
`deploy` writes through the same ledger every summon verb uses; `revert` undoes exactly what it
wrote. The texel lever's hot-reload guarantee is the *stronger* of the two: `SFX.Play` re-reads the
container and unconditionally resets the texture cache on every cast, and a page upload IS the
event that invalidates it — so, like the CLUT lane, no `~ → Reload` and no relaunch, but here
there is no "wrong track" ambiguity either, because the whole cache is always dropped.

### The texanim table — five summons that are no longer off-limits

Five stock creature packages carry a small **texture-animation** table: **ef038** (Shiva) and
**ef177 / ef493 / ef494 / ef495** (Carbuncle, shipped four times over). Earlier releases refused
*every* creature edit on those five — recolour and repaint alike — because the table's layout was
unread and it might have been swapping the creature's palette mid-cast.

**It isn't.** The table copies a small rectangle of palette *indices* from a spare strip into a live
window inside one creature part's own texture page — Shiva's eyelid, Carbuncle's eye and mouth. It
cannot touch a palette at all. So what changed for you:

* **a recolour of any of the five now just works**, with no acknowledgement key. If your spec still
  carries `acknowledge_texanim = true`, it keeps building — the key is a **deprecated no-op** now,
  the build says so, and `scaffold` no longer writes it. Delete the line. (One corner keeps the key
  meaningful, and it never applies to a stock container: an armed table the tool *cannot decode*
  falls back to the old rules — creature refuses outright, scenery still needs the key.)
* **a repaint of any of the five now works too.** A whole-page repaint needs no key. A *localised*
  one only has to be consistent: if you repaint the animated window, repaint the frames it swaps in
  as well. Leave them stock and the build refuses with a **work order** — the clip, what you painted,
  and the exact rectangles you left behind — because the first time the clip runs, the window pops
  back to art your repaint never touched. `acknowledge_texanim_frames = true` on that row says the
  asymmetry is what you wanted.

`plan` and `export-art` both print the table now (each clip's part, frames and rectangle, plus the
protected set), so you can see what to avoid before you open the PNG. Bahamut carries no table at
all, which is why it's still this tutorial's donor — but the five are no longer a wall.

One rule the tool now enforces on your behalf, on every summon: it never resizes, moves or rewrites
that region. The engine keys a real decision on where it starts, and both levers are in-place splices
that never need to — so every build checks the region came out byte-identical and tells you so.

### The dead-texel report

`export-art`'s coverage measurement generalises: only 64.0% of the corpus's creature texels are
ever sampled by a face. Paint outside the hatched pad and the build still succeeds — it's reported
as an inert edit (dead texel count, per target), never a failure, exactly like a CLUT hue rotation
on an achromatic cloud band.

### Repainting a summon's scenery

A summon's cinematic ships **its own scenery** — the sky dome, ground plane, fire field and energy
rings the effect draws around the creature — and those are editable on the same lever. Two things are
different from a creature page, and both are worth knowing before you export.

**First: run `export-art` and read the refusals, because most cells are refused.** For a summon's
scenery the file often does not say what colour depth a block of texels is — no model in the container
samples it, so there is nothing that states the answer. Roughly **93% of scenery cells are in that
state**, and they refuse **by name**, with the reason printed in the report, the manifest, and as a
commented block in the emitted scaffold. (A statistical guess was built and tested; it was right about
half the time on a three-way choice, so it does not ship. A wrong depth makes a wrong-shaped picture
that packs to exactly the right number of bytes, which is the kind of mistake nothing downstream
catches.) What comes back editable is the part of the scenery the container is explicit about.

**Second: the names are cells, not parts.**

```powershell
ff9mapkit summon-reskin export-art --ef 211 --out art
```

```toml
[[reskin.texel]]
name        = "cell.s0.x704_y256"   # the writer, then the VRAM page-cell it uploads
source      = "art/cell.s0.x704_y256.png"
expect_bpp  = 8                     # STATED by you, CHECKED against the container
expect_cell = [704, 256]
enabled     = true
```

`expect_bpp` is worth writing every time. The same block of bytes is 256, 128 or 64 texels wide at 4,
8 or 15 bpp, so stating it wrong gives you a picture of the wrong shape that still packs to the right
size — this is the one guard that turns that into a refusal.

**At 4bpp** the PNG is still a plain indexed image: one byte per texel, values 0–15. Do not save it as
a 4-bit PNG; the packing is handled for you, and an index above 15 refuses rather than being quietly
masked into a different colour.

**At 15bpp there is no palette at all**, and you get **two** files: `<cell>.png` in RGBA — where the
colour is what counts and the **alpha marks the cut-out holes** — and `<cell>.stp.png`, a black/white
sidecar carrying the hardware's per-texel blend flag. Edit both. Keep them together: the sidecar
cannot be reconstructed from the picture, because a hole and a "black but blended" texel look
identical and are different values. If a texel's alpha and colour disagree — transparent but painted,
or opaque but encoding the exact value the hardware reads as a hole — the build says which texel and
what to do about it.

**Three refusals you may meet, each with a way through:**

| what it says | what to do |
|---|---|
| **THE CO-TRANSFORM REMEDY** — this cell is uploaded by more than one writer, and you named one | Add a row for each writer it names as **LEFT STOCK**, with its **own** art, and `acknowledge_cotransform = true` on every row. There is no "use this art for all of them" key: no two writers of a cell anywhere in the stock game hold the same bytes, so they are different pictures shown at different moments, and unifying them has to be your decision. |
| **THE NAME-EVERY-COLUMN GATE** — the picture is wider than one cell | Name every cell the model reads (the message lists them), art for each, `acknowledge_spill = true`. Open the read-only `spill.<geom>.png` the export wrote: it stitches the whole picture together so you can judge it while editing the pieces. |
| **PROGRAM-VRAM WRITE** | This effect's own program re-uploads texture memory while the cast runs, so your edit would be overwritten with no symptom at all. There is no key for it. (A program that only *reads* memory back is disclosed, not refused — that distinction is what makes Phoenix's fire field editable.) |

And two disclosures that are **not** refusals but change what you should paint: **SHARED READ** names
the other models your one edit will change, and **MULTI-PALETTE** tells you the same bytes are also
shown through a different palette, with a read-only `as-x…_y….png` preview of that second look.

Full detail: [SUMMONS.md](../SUMMONS.md#the-scenery-texel-lane-w6b-1).

## Provenance, one more time

The stock container is read fresh from *your* install's `resources.assets` on every `build`/`deploy`
— never from the repo, and never from a previous override, so a Steam/Moguri patch can't be silently
shadowed forever. A sha256 drift guard refuses to splice into bytes an edit wasn't derived against.
Everything staged offline is local-only by the same guard every summon verb shares (no repo path, no
mod-asset tree, no install path without an explicit allow, no `--force`); the only bytes that ever
reach a real mod folder are written by `deploy`, deliberately, into a folder you named.
