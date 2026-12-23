# 14 — Recolour and reframe a stock summon in place (`summon-reskin` / `summon-rescore`)

```toml
[tutorial]
track = "D"
goal = "Edit a stock summon's colours, camera and textures in place, with no new model."
requires = ["game", "gui", "assets"]
```

This tutorial edits one of FF9's own summons. You change its colours, its camera and its textures,
and keep its model. ([Tutorial 11](11-summon-transplant.md) puts a model of your own on a summon's
bones instead.)

- `summon-reskin` changes the palettes (Part A) and the textures (Part C).
- `summon-rescore` changes the camera (Part B).

Both write a patched copy of the summon's data file, called its *container*, into your mod folder.
The spec keys, every refusal and the reasons behind them are in [SUMMONS.md](../SUMMONS.md).

> **Part A is done in the Workspace**, in **Battles ▸ Summons**. Parts B and C are command-line, so
> run them in a terminal ([CLI.md](../CLI.md)). The tab still helps with both. Its **Camera shots**
> card lists each shot's letter, focal keyframes (H and frame) and camera moves. Its **Texture
> pages** card draws every page and scenery cell it can decode.

**Prerequisites:** the FF9 install, and the kit with the `assets` and `gui` extras
(`py -m pip install "ff9mapkit[assets,gui]"`). **Stock Memoria is enough.** Open **Dream World IX
(Workspace)** from the Start menu (`ff9mapkit-workspace`; from a source checkout,
`py apps\ff9_workspace.pyw`).

Parts A and B work on **Phoenix, `ef211`**. Its creature refuses a cold recolour, so you also see
what a refusal looks like. Part C uses Bahamut for its first example.

## Part A — recolour it: `summon-reskin`

Every step is a control in **Battles ▸ Summons**. Each of the five job buttons saves the spec, runs
the matching `ff9mapkit summon-reskin` command on it, and prints the whole report in the **Output**
console. The commands are listed under [Part A from the command line](#part-a-from-the-command-line).

### 1. Pick the summon

Open **Battles ▸ Summons**. Type `phoenix` (or `211`) in **Search name or id…** and click
**Phoenix (full) · ef211**. **Summons only** is ticked by default; untick it to list every named
battle effect.

The tab reads `ef211` out of your install, which takes a few seconds. It finds every palette in the
file, for the creature and for the effect's own scenery, and starts one row for each. A new row
changes nothing: hue rotated by 0°, saturation ×1.00, value ×1.00.

The header under the title shows `ef211 · … bytes · sha256 5d028c0bae62… · read from …`. The saved
spec carries that hash as `expect_sha256`. If the stock file ever differs from it, the kit refuses
to build.

Some rows start with **In the build** unticked, because the kit would refuse them as they stand.
The list marks them, and the reason is printed under the row's measurements:

- `shared`: more than one model reads the palette. Tick **Acknowledge shared** to recolour it.
- `multi-writer`: the effect uploads that palette from more than one place. Name every writer, all
  in the **Set to** form.
- `dual-depth`: always refused.

This step only reads. Nothing has been written.

### 2. Read what it found

**Texture pages** draws every page the kit can decode, and counts the scenery cells it cannot
(`summon-reskin export-art --ef 211 --out art` names each one, in `art/texel.scaffold.toml`).
**Palettes and recolour** lists one row per palette with a swatch strip. Click a row to see its name (such as `pal.s0.x0_y247.e256`), its
measurements, its knobs, its **stock** and **built** swatches, and the pages drawn through it.

Phoenix has two kinds of row:

- **The `creature.part0`–`part5` rows cannot all take one cold hue.** Phoenix is one of the two most
  saturated creatures in the game, and its fire colours get their brightness from their hue. Turned
  cold, the light and dark parts start to change places, and the kit refuses. At blue it refuses all
  six rows, and at violet (280°) it still refuses three. Leave these rows alone, or use **Set to**
  with a hue within 15° of the stock one. Details: THE SATURATED-RAMP LAW in
  [SUMMONS.md](../SUMMONS.md#the-laws-behind-the-refusals-house-voice-study-grounded).
- **The scenery rows (`pal.s0.x…`) are the ones to recolour.** Give most of them the same cold hue.

### 3. Dial the art

Each knob is a key of a `[[reskin.target]]` row in the spec:

| control | spec key | what it does |
|---|---|---|
| **In the build** | `enabled` | off, the row stays in the spec and changes nothing |
| **Hue**, **Rotate by** | `hue_rotate` | turns the palette's own hue by this many degrees (−180 to 180) |
| **Hue**, **Set to** | `hue_to` | moves the palette's mean hue to this value (0 to 360) |
| **Saturation** | `saturation` | a scale (the slider runs ×0 to ×2, the box to ×4) |
| **Value** | `value` | a scale, same range |
| **Acknowledge shared** | `acknowledge_shared` | needed before a palette more than one model reads may be recoloured |
| **Acknowledge headroom** | `acknowledge_headroom` | needed before a value above ×1 on a row already at 31 of 31 |
| **Note** | `note` | free text, carried into the spec and its reports |

A row uses either **Rotate by** or **Set to**. Switching between them keeps the same colour: on an
untouched row, **Set to** shows the row's own mean hue and changes nothing.

Every move rebuilds the result in memory and redraws the swatches, the pages and the row's
measurement line (`as built: mean H … → …`). **Show stock** flips the pictures under the swatches
between the stock palette and the built one. **Reset row** undoes your changes to the selected row.
The **Spec and build** card shows the **reskin sha256** of the result, and either the self-check's
verdict or the kit's refusal.

Start with the fire field, the largest thing on screen. Click `pal.s0.x0_y247.e256`, choose **Set
to**, and enter `280` (violet). Leave **Saturation** at ×1.00, because a fire palette washes out in
the cast when you lower it. In the saved spec that row reads:

```toml
[[reskin.target]]
name    = "pal.s0.x0_y247.e256"
hue_to  = 280.0
saturation = 1.0
value      = 1.0
```

Set the other scenery rows to 250°. Three of them cannot hold it. The **Spec and build** card then
says the self-check FAILS and that Build and Deploy will refuse to stage. **Plan** (step 5) names
each row that falls under the luminance floor (0.90), with its number:

- `pal.s0.x0_y245.e256` passes at 240°.
- `pal.s0.x0_y246.e256` and `pal.s0.x192_y244.e16` pass at no cold hue. Click **Reset row** on each
  and leave them stock.

Seven more rows are pure grey, so a hue change does nothing to them. **Plan** lists them under
`targets the transform cannot move`. The coloured rows you leave alone are listed on their own line,
`targets left at stock`.

**The finished key, row by row.** These numbers have been cast in the game:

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

Leave every other row as the tab started it: the six creature rows, the two that cannot hold the
key, and the seven grey ones.

With those numbers on fresh rows, **reskin sha256** reads `4daab8ade693…`, provided your stock
`ef211` is `5d028c0bae62…`. The two 280° rows need full saturation. A colder, duller first try
washed out in a real cast. The lower saturations on the other rows are a matter of taste: with every
**Saturation** at ×1.00 the reskin also builds (`98e93e92513d…`).

The same key is in the repository as `studies/custom-summons/tier-w/phoenix_reskin.toml`, with
notes on each number. **Open spec…** will not load that file, because it holds a table the tab does
not edit.

### 4. Save the spec

Click **Save spec**. The first save asks where. Name it `phoenix_reskin.toml` (the tab suggests
`ef211_reskin.toml`) and put it in the folder you will run Parts B and C from, so the file names
there match. The **Spec file** box shows where it went. **Save as…** writes a copy under another
name. The **Save spec** label gains a `*` while the rows have unsaved changes.

The command line reads the same file. **Open spec…** continues a saved spec for the selected effect.
It refuses three kinds:

- a spec for another effect;
- a spec made from different stock bytes;
- a spec with tables the tab does not edit (`[[reskin.texel]]` rows, `[reskin.orthogonality]`,
  `readership`, `allow_unguarded`, `acknowledge_texanim`). Edit those by hand and run them from the
  command line.

### 5. Plan — resolve every target, no write

Click **Plan**. The **Output** console prints what every enabled row changes, every check with its
measurement, and every refusal. Nothing is written.

The report is about 190 lines for Phoenix. You don't need it after every knob, but read it once
before you deploy.

### 6. Build — stage it locally

Click **Build**. It reads the install again, applies every enabled row, checks the result, and
writes the patched container, its deploy and revert scripts and some previews into a staging folder.
The report names the folder. Your mod folder is not touched. The staging folder can't be inside a
source checkout, a mod's asset folders or the game install.

The previews are a swatch sheet of every palette, the creature pages, and the scenery palettes whose
textures the kit can decode. On Phoenix only one of the eleven recoloured palettes, the fire field,
gets a scenery preview. You see the rest for the first time in a cast.

### 7. Verify — check what's staged, as bytes

Click **Verify**. It rebuilds the container from the spec and the install, and compares it byte for
byte with what step 6 staged. A stale manifest, a missing preview and a hand-edited container are
each reported separately.

### 8. Deploy — rehearse, then write the override

**Mod folder** says where Deploy writes. Left empty, the kit chooses: `$FF9_MOD_FOLDER`, else the
nearest `.ff9deploy.toml`, else `FF9CustomMap`. If you type a folder or pick one with **Browse…**,
give the mod folder's full path.

**Rehearse (dry run)** is ticked by default. Click **Deploy** like that first. It stages into its
own folder (`<staging root>/dry-run`) and touches no mod folder. Read the report, untick **Rehearse
(dry run)** and click **Deploy** again.

That writes `<mod folder>/FF9_Data/SpecialEffects/ef211`, with no file extension. It backs up any
file already there and writes a revert script into the staging folder (the report prints its path as
`ledger_revert`).

**Deploy refuses outright** if the mod folder already has a `ModFileList.txt`. With that file
present, the game ignores any override the list doesn't name, and shows no error.

### 9. Cast it, and judge

The game reads the file again on every cast, so you need no relaunch and no **~ → Reload field**.
Fight anything that summons Phoenix, or set up a test battle of your own.

**What you should see:** the fire field in its new colour, and the bird in its stock colours.

If nothing changed, the game used another file and logged nothing. Check three things:

- you deployed to the right mod folder;
- the file has no extension;
- no other folder higher in `Memoria.ini`'s `FolderNames` ships its own `ef211`.

### 10. Revert

Untick **Rehearse (dry run)**, then click **Revert**. With it ticked, **Revert** undoes only the
rehearsal.

One **Revert** undoes all your deploys of this recolour, however many times you changed a number and
deployed again. If the mod folder had no `ef211` before the first one, Revert deletes the override
and the stock Phoenix plays again. If it had one, Revert puts that file back.

Revert works on the folder the last deploy wrote to, whatever **Mod folder** says now. If you want to
deploy to a different mod folder, revert first: a deploy to the new folder replaces the script that
undoes the old one. A build you never deployed has nothing to revert; delete its staging folder if
you want it gone.

Run a second time, it prints `already reverted` and changes nothing. If something else has been
deployed over the file since, it prints `NOT REVERTED`, leaves the file alone and exits 1 (the tab
says `exit 1: a verdict said no`). [Shipping both together](#shipping-both-together--orthogonality)
shows how that can happen.

### Part A from the command line

The same steps in a terminal. The tab has no control for `--brief` or for choosing the staging folder
(`--out`).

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

- **The scaffold file.** Every row starts unchanged (`hue_rotate = 0.0`, `saturation = 1.0`,
  `value = 1.0`), with a commented `# hue_to = <the row's own measured mean hue>` under it. To use
  `hue_to`, delete the `hue_rotate` line, uncomment that one and change its number; a row with both
  is refused. A row the kit would refuse is written `enabled = false`, with the reason and the key
  it needs. `scaffold` will not overwrite an existing spec without `--force`.
- **`--out`** names the staging folder. Pass the same one to `build` and `verify`, or leave it out of
  both.
- **`--root`** names the mod folder by its full path, as the tab's **Mod folder** field does. `<FF9>`
  above is your game folder. **`--mod-folder`** takes a name, and comes before `$FF9_MOD_FOLDER` and
  `.ff9deploy.toml`. The exception is `--mod-folder FF9CustomMap`: it is the default name, so it
  counts as no flag and either of those still wins.
- **Two dry runs.** `deploy --dry-run` is the tab's rehearsal, and its report prints the command that
  rehearses the revert. `revert --dry-run` only prints what a real revert would restore or delete.

## Part B — reframe its camera: `summon-rescore`

`summon-rescore` has the same steps as `summon-reskin`. It changes the camera's position and focal
distance at the keyframes you name, and leaves every duration as it is.

```powershell
ff9mapkit summon-rescore scaffold --ef 211 --out phoenix_rescore.toml
```

The file it writes lists the camera shots and holds an `[[edit]]` set to its stock value. Phoenix has
one shot with one focal keyframe. Change its `distance` from `384` to `288`:

```toml
[rescore]
effect = 211
label  = "ef211-rescore"
expect_sha256 = "…"           # filled in by scaffold

[[edit]]
shot     = "A"
chunk    = 0
subfile  = 8
sequence = 0
frame    = 87                  # Phoenix's only focal keyframe

focal = { distance = 288 }     # was 384; a lower number shows a wider view
```

Then run the same verbs as in Part A:

```powershell
ff9mapkit summon-rescore plan   phoenix_rescore.toml
ff9mapkit summon-rescore build  phoenix_rescore.toml
ff9mapkit summon-rescore verify phoenix_rescore.toml
ff9mapkit summon-rescore deploy phoenix_rescore.toml --root "<FF9>\FF9CustomMap"
ff9mapkit summon-rescore revert phoenix_rescore.toml
```

If the reskin from Part A is deployed, read the next section before you deploy this one: both write
the same file.

Three limits:

- **The kit can't say how far a shot can widen.** Every shot is listed as budget UNKNOWN. A wider view
  can show the edges of the effect's own scenery, so judge the result in a cast.
- **Many ordinary battle effects need one more key, but no summon does.** In 324 of the game's 372
  effects, the battle chooses at least one camera while the cast runs, and the kit cannot list that
  one for you. `build` refuses those until you add `acknowledge_dynamic_ops = true` under
  `[rescore]`. Leave the key out for a summon: `build` refuses it where it isn't needed. Details:
  [SUMMONS.md](../SUMMONS.md#the-dynamic-op-disclosure).
- **Some shots have more than one version, and the game picks one during the cast.** If the versions
  differ, `build` refuses an edit to only one of them. Phoenix's shot has one version. Among the
  summons, only Fenrir has shots like this, and its versions have their keyframes at different
  frames. Write one `[[edit]]` for each version, with its own `sequence`, a `frame` that version has,
  and a value that frame carries. The scaffold and the refusal both list them. In Fenrir's shot A
  (`ef210`) only one version has a `focal` value; the others need `camera` or `target`. In other effects the versions often share
  their frames, and there `all_sequences = true` on one `[[edit]]` changes them all.

## Shipping both together — orthogonality

A reskin and a rescore of the same summon deploy to the same file. Deploy one after the other and
only the last one stays. To ship both, add two lines to the camera spec and let `summon-rescore`
build the one file:

```toml
[rescore.orthogonality]
reskin  = "phoenix_reskin.toml"    # relative to THIS file's own folder
compose = true
```

```powershell
ff9mapkit summon-rescore plan   phoenix_rescore.toml
ff9mapkit summon-rescore deploy phoenix_rescore.toml --root "<FF9>\FF9CustomMap"
ff9mapkit summon-rescore revert phoenix_rescore.toml
```

`plan`, `build`, `verify` and `deploy` each rebuild `phoenix_reskin.toml` from stock and add the
camera edit to it. Keep the `expect_sha256` the scaffold wrote, even when you change the reskin
later. If the reskin is missing, is for another effect or does not build, the camera build refuses
and says why.

`plan` prints what each half changes and the check `THE COMPOSED HALVES ARE DISJOINT`, which means
the two edits share no bytes. With the key of Part A and the edit of Part B it prints
`rescored sha : 17b6dcb630bd…`, 2,375 bytes from stock.

**What you should see:** the new colour first shows in the sparks a few seconds in. The view is wider
from shortly after the bird appears until the end.

**If the reskin from Part A was still deployed**, the mod folder has now had two deploys of one file,
and each has its own revert. Undo the newest first: `summon-rescore revert phoenix_rescore.toml` puts
the reskin-only file back, then `summon-reskin revert phoenix_reskin.toml` removes it. In the other
order the reskin's revert prints `NOT REVERTED` and leaves the file alone.

To only check that the two edits share no bytes, name the camera spec in the reskin instead:

```toml
[reskin.orthogonality]
rescore = "phoenix_rescore.toml"   # relative to THIS file's own folder
```

`summon-reskin plan`, `build` and `verify` then compare the two. The check fails if the named file
does not exist. It does not combine them, and the Summons tab will not open a spec with this table.

[SUMMONS.md](../SUMMONS.md#one-container-both-verbs) describes another way to combine the two, by
building the camera from the reskin's staged file.

## Command map

| step | reskin | rescore |
|---|---|---|
| read the install, write a starting spec | `summon-reskin scaffold --ef N` | `summon-rescore scaffold --ef N` |
| print the changes, write nothing | `summon-reskin plan <spec>` | `summon-rescore plan <spec>` |
| build and check in a staging folder | `summon-reskin build <spec>` | `summon-rescore build <spec>` |
| compare what's staged with a fresh rebuild | `summon-reskin verify <spec>` | `summon-rescore verify <spec>` |
| write the override into a mod folder | `summon-reskin deploy <spec>` | `summon-rescore deploy <spec>` |
| undo what `deploy` wrote | `summon-reskin revert <spec>` | `summon-rescore revert <spec>` |

## Part C — repaint its texture: the texel lane (`[[reskin.texel]]`)

A recolour can't change a shape or an edge. For that, repaint the texture: its pixels, or *texels*,
are palette index numbers, and you change which index each one holds. This works on the creature's
texture pages and on some of the effect's
[own scenery](#repainting-a-summons-scenery).

The example paints an emblem on Bahamut and recolours him in the same spec.

### 1. Export the paintable art

```powershell
ff9mapkit summon-reskin export-art --ef 227 --out art
```

For each of Bahamut's six creature pages this writes:

- `tex.partN.png`, an indexed PNG whose pixels are the palette indices;
- a `.coverage.png`, where green hatching marks the texels the model never uses.

It also exports the scenery cells it can. Beside them it writes `art.manifest.json`, which records
the stock file, and `texel.scaffold.toml`, a ready `[[reskin.texel]]` row for each picture, all
`enabled = false`.

If you already have a spec for this summon, add `--spec <that file>`. The rows are added to the end
of it, with each `source` written relative to it, and you can leave `--ef` out. Once a spec has
`[[reskin.texel]]` rows, the Summons tab will not open it.

These pictures are Square Enix's art. Keep them on your own machine.

### 2. Edit the indexed PNG

Open `tex.part0.png` in an editor that keeps **indexed (palette) mode** when it saves. One that turns
the picture into RGBA breaks the file for this step. Paint with the indices the page already has.
You can't add a colour.

If your editor only works in RGBA, export with `--art-lane paint` instead. The kit then matches your
colours to the closest ones in the palette. See "Painting in colour" in
[SUMMONS.md](../SUMMONS.md).

Keep `tex.part0.coverage.png` open beside it. Paint under the green hatching never shows. The build
counts it and carries on.

Index 0 is transparent on every stock summon. If you fill in a hole or cut a new one, the build
refuses until you add `acknowledge_cutout_reshape = true` to that row. Add it when you meant to change
the outline. Details: [SUMMONS.md](../SUMMONS.md#the-cutout-law-at-the-texel-level).

### 3. Author the spec — recolour AND repaint, one container

Save this as `bahamut_emblem.toml`, in the folder that holds `art`:

```toml
[reskin]
effect = 227
label  = "bahamut-emblem"
expect_sha256 = "…"                # copy it from art/texel.scaffold.toml

[[reskin.target]]                  # the recolour (leave it out for a repaint alone)
name    = "creature.part0"
enabled = true
hue_to  = 200.0

[[reskin.texel]]                   # the repaint
name    = "tex.part0"
source  = "art/tex.part0.png"      # relative to THIS spec file
enabled = true
expect_page_offset = 0x0004a1a0    # copy these three from the scaffold too
expect_page_bytes  = 0x4000
expect_page_wh     = [128, 128]
```

`build` applies the recolour first and the repaint on top. You get one file and one revert.

If you are adding `[[reskin.texel]]` rows to a recolour spec you have already deployed, run
`summon-reskin revert` on it before you add them. A spec with texel rows keeps its own revert, and that
one only goes back to the recolour.

If the recolour is already in a spec of its own, leave `[[reskin.target]]` out of this one and point
to that spec:

```toml
[reskin.orthogonality]
reskin  = "bahamut_reskin.toml"    # relative to THIS file
compose = true
```

### 4. Plan, build, verify, deploy, revert — the same ladder

```powershell
ff9mapkit summon-reskin plan   bahamut_emblem.toml
ff9mapkit summon-reskin build  bahamut_emblem.toml --out staging/ef227
ff9mapkit summon-reskin verify bahamut_emblem.toml --out staging/ef227
ff9mapkit summon-reskin deploy bahamut_emblem.toml --root "<FF9>\FF9CustomMap"
ff9mapkit summon-reskin revert bahamut_emblem.toml
```

`plan` and `build` print the recolour's checks, then the repaint's. `build` puts before and after
pictures of every recoloured palette and every repainted page in `<stage>/previews`. As in Part A,
the next cast shows the change, with no reload and no relaunch.

### The texanim table — five summons that are no longer off-limits

Five stock effects carry a small texture animation for their creature: **ef038** (Shiva's eyelid) and
**ef177**, **ef493**, **ef494** and **ef495** (Carbuncle's eye and mouth). Each frame is copied from a
spare strip into a window on the same page.

- **A recolour** of these works like any other. If an old spec has `acknowledge_texanim = true`, delete
  the line; it no longer does anything on a stock summon.
- **A whole-page repaint** works like any other.
- **A repaint of part of a page** that touches the window must also repaint the frames copied into it.
  Otherwise the window would go back to the stock art when the animation runs. The build refuses, and
  lists the rectangles you left. If you want it that way, add `acknowledge_texanim_frames = true` to
  the row.

`plan` and `export-art` print each animation's part, frames and rectangle, so you can see them before
you paint.

### The dead-texel report

The models use only 64% of the texels on the stock creature pages. Paint anywhere else still builds,
and the report counts it as dead texels for each page. Check that number if your paint doesn't show.

### Repainting a summon's scenery

A summon also brings its own scenery: the sky, the ground, fire, rings of energy. You can repaint some
of it with the same `[[reskin.texel]]` rows.

```powershell
ff9mapkit summon-reskin export-art --ef 211 --out art
```

**Read the refusals first.** Many cells are refused. The report gives the count, and
`art/texel.scaffold.toml` names each one with its reason. Usually the file never says what colour depth the cell has. The kit doesn't guess, because a wrong
depth gives a wrong picture that still fits. For some of these, `--acknowledge-drawn-depth` exports
them at the depth the effect draws them with; see
[SUMMONS.md](../SUMMONS.md#acknowledge_drawn_depth--paint-a-page-the-effects-draws-give-a-depth-to).

Scenery is named by *cell*, a block of video memory, where a creature page is named by part:

```toml
[[reskin.texel]]
name        = "cell.s0.x704_y384"   # where the effect loads it in video memory
source      = "art/cell.s0.x704_y384.png"
expect_bpp  = 8                     # the depth you expect; the kit checks it
expect_cell = [704, 384]
enabled     = true
```

Keep `expect_bpp` in every row. The same bytes make a picture of a different shape at another depth,
and this line lets the kit catch that.

**In a 4-bit cell** (`expect_bpp = 4`) the PNG is still an ordinary indexed image, with values 0–15.
Don't save it as a 4-bit PNG. An index above 15 is refused.

**Some refusals tell you what to do next:**

| what it says | what to do |
|---|---|
| **THE CO-TRANSFORM REMEDY**: more than one part of the effect loads this cell, and you named one | Add a row for each one it lists as **LEFT STOCK**, each with its own art, and `acknowledge_cotransform = true` on every row. They are usually different pictures shown at different moments. |
| **THE NAME-EVERY-COLUMN GATE**: the picture is wider than one cell | Add a row and art for every cell the message lists, with `acknowledge_spill = true`. The export also writes a read-only `spill.<geom>.png` that shows the whole picture in one piece. |
| **SCROLL-BLIT DESTINATION**: the effect copies another cell over this one while it runs | Paint the source cell the message names. On Phoenix, `cell.s0.x704_y256` is refused this way, and `cell.s0.x704_y384` is its source. |
| **RENDER TARGET**: the effect draws into this cell while it runs | Your paint would not show. If the message names another cell to paint, paint that one. If not, leave it. Every cell the kit can read as 15-bit colour is refused this way. |
| **PROGRAM-VRAM WRITE**: the effect loads its own data over texture memory while it runs | Your paint would be overwritten. There is no key for this one. |

Two notes are not refusals, but they change what you paint. **SHARED READ** names the other models
your edit also changes. **MULTI-PALETTE** says the same picture is also shown in other colours, and
gives you a read-only `as-x…_y….png` of that second look.

Full detail: [SUMMONS.md](../SUMMONS.md#the-scenery-texel-lane-w6b-1).

## Provenance, one more time

Every build reads the stock summon from your own install. The pictures and staged files hold Square
Enix's data, so they stay on your machine: the kit refuses to write them into the repository, a mod's
asset folders or the game install. Only `deploy` writes to a mod folder.
