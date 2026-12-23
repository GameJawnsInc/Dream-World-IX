# Custom summons — transplant, recolour, reframe

> **Status.** Five surfaces on this page, at different maturities.
>
> - **Transplant (`[[summon]]`)** — the *mechanism* is hand-built and **in-game proven** (Milestone
>   1b, 2026-07-24 — a user's own skinned model, posed every frame by a stock summon's real 93-bone
>   skeleton, "it works, thomas flies with the dragon's motion": `studies/custom-summons/
>   thomas-swap/m1b/RUNBOOK.md`). The *productized kit surface* around that mechanism (the
>   `[[summon]]` block's schema + validation, the deploy engine, `summon-import`/`summon-deploy`)
>   is landed and test-covered, per the binding Milestone-2 plan (`studies/custom-summons/
>   thomas-swap/m2/DESIGN.md`). Full key reference: [FORMAT.md —
>   `[[summon]]`](FORMAT.md#summon-optional-repeatable). Blender round-trip, step by step:
>   [tutorial 11](tutorials/11-summon-transplant.md).
> - **Recolour in place (`summon-reskin`) and reframe in place (`summon-rescore`)** — promoted
>   from the TIER W study (`studies/custom-summons/tier-w/PLAN.md`) and **cast-proven in-game on
>   TWO stock summons**: Bahamut ef227 (rungs W2–W4: reframed, retimed, and whole-set recoloured,
>   "worked as described" on every cast) and, past the point where the tools were generalised to
>   ANY stock summon (rung W5), Phoenix ef211 (scenery recolour + camera reframe) and Madeen ef251
>   (creature recolour) — all three levers judged in-game a second time on effects the tools were
>   never hand-tuned against. Unlike the transplant lane, these two verbs never swap in a new
>   model: they edit a stock summon's OWN container bytes — palettes for a reskin, camera pose/
>   focal-distance keyframes for a rescore — and ship the result as a mod-folder override plus a
>   self-contained revert script, exactly like every other summon verb. Schema, refusals and the
>   laws behind them are documented on this page (there is no separate FORMAT.md block — a reskin/
>   rescore spec is its own standalone TOML, not a `field.toml` block). In the Workspace both live
>   on **Battles → Summons**; step by step: [tutorial 14](tutorials/14-summon-reskin-rescore.md).
> - **Repaint in place (`summon-reskin export-art` + `[[reskin.texel]]`)** — TIER W rung W6a, the
>   second lever on the SAME `summon-reskin` verb: not a colour rotation but the texel INDICES
>   themselves, so it can move a shape, an edge, a silhouette — the one thing a CLUT recolour
>   structurally cannot do. **Landed this rung for creature texture pages only** (the one texel
>   class measured free of every known hazard corpus-wide) and **offline-proven**: the indexed
>   round trip is byte-identical on all 93 stock creature pages across all 24 decodable packages,
>   every refusal ships with a test, and a composed proof artifact (the W4 spectral-mist Bahamut
>   rebuilt plus a hard-edged brand stamped on its own wing) gates clean end to end — an in-game
>   cast is the next step, not yet run in this rung. **Rung W6b-1 extended it to the effect's own
>   SCENERY** — sky domes, fire fields, ground planes — at 4, 8 and 15 bpp, with remedies for the
>   multi-writer, spilling and multi-palette cells and a named refusal (carrying its measurement) for
>   the ones no remedy touches: see [the scenery texel lane](#the-scenery-texel-lane-w6b-1) below.
>
> - **Retime in place (`summon-retime`)** — makes one phase of a stock cinematic longer or shorter
>   by moving four clocks together: the effect program, the sequence, the camera's frame words and
>   the install's text `Sequence.seq`. It is a narrow lever. Of the 372 stock effects two phases
>   qualify: Bahamut's entrance, which was cast in game at +48 on 2026-07-26 and which the kit
>   rebuilds byte for byte, and one phase of Ark, which has an offline engine run and no cast. See
>   [Retime a stock summon in place](#retime-a-stock-summon-in-place--summon-retime).
>
> - **View a stock summon's cast in Blender (`summon-view`)** — view only, never a source for a mod.
>   Plays a stock summon through your own game's effect plugin, outside the game, and writes a `.glb`
>   that Blender plays as the cast: the game's own battle camera on every frame, the summoned
>   creature, textured and skinned, wherever the plugin drew it, and the effect's props, each placed
>   where the plugin drew it and wearing the texture, colour, blend and fade the game drew it with
>   (`--no-look` writes them as grey placeholders, `--no-props` leaves them out). Its left-right
>   handedness is confirmed against the game, and the owner has checked the textured props by eye; the
>   particles, the moving textures, the battle background and the party are not in it yet. From the
>   command line or the Workspace's Summons tab. See
>   [View a stock summon's cast in Blender](#view-a-stock-summons-cast-in-blender--summon-view-view-only).
>
> **Separate surface, still explicitly out of scope:** *dumping* a summon's raw container to
> stdout/SCRATCH for reading, and *forking* one summon's structure into a brand-new effect
> (`summon-inspect` / `summon-disasm` / `summon-fork`, the study's disassembly-only
> `ef_container.py` reading path + `summons/ef_geom_writer.py`) is a different job with different
> failure modes and stays unshipped (`disasm/TRANSPLANT.md` §2.3). `summon-reskin`/`summon-rescore`
> (this page), `summon-export`/`summon-rig-ref` and `summon-view` (below) are the container-reading
> surfaces that DO ship: they read a stock container to export it, view it or edit it in place, never
> to fork it into a second one.

## What this is

"Wear a stock FF9 summon's real cast — its live bones, its native camera, its damage timing — with
your own model." Not a billboard composited over the fight: the puppet is posed, frame by frame,
from the same skeletal data the real creature uses, so it flies, banks, and scales exactly like
the donor (`disasm/TRANSPLANT.md` §1 — ten iterations of a hand-choreographed rigid overlay were a
proven "fidelity dead end" before this approach).

## The two lanes

| | **hybrid** (default) | **overlay** |
|---|---|---|
| Motion | the donor's real per-frame bones, read live from the running native cast | the donor's motion clips, decoded once to loose `.anim` files in your mod folder |
| Camera / staging | inherited for free — the same `Camera.main` every SFX effect renders through | the overlay host `.seq` nests the donor cast, so the donor's camera and timing play. The model itself stays in one place in the arena by default; a `[summon.staging]` table moves it with **authored** Movement/Rotation/Scaling curves + an animation playlist (see *Move your model during a stock summon's cast* below) |
| Engine requirement | **needs the custom `memoria-patches` build** — the s58 `SfxHybridDrive` feature (`studies/custom-summons/thomas-swap/m0/S58-DRAFT.md`); `summon-deploy` **refuses to arm** on a stock engine | **stock Memoria** — the DLL-free rung-7 FileList/`.sfxmodel`/`.anim` route |
| Fidelity | the proven ceiling: real articulation + real staging + real camera | flapping motion only; the clip carries **no** root travel worth naming (every axis of every Bahamut clip ≤246 units — `disasm/TRANSPLANT.md` §3.5) unless you also supply staging |
| `lane =` | `"hybrid"` | `"overlay"` |

Pick **hybrid** unless you specifically need a build without the custom engine — it is strictly
the more faithful lane and is the one that shipped M1b.

## The recipe (one block, no `.eb`)

```toml
[[summon]]
donor  = 227                    # the native summon whose cast we inherit (id or SpecialEffect name)
model  = "thomas_skinned.fbx"   # your retargeted mesh, bone000..092
lane   = "hybrid"                # or "overlay"
```

Everything else — the mint id/name, the private sequence-host id, the hide mask, the overlay-only
staging/clip knobs — has a byte-grounded default. Full table:
**[FORMAT.md → `[[summon]]`](FORMAT.md#summon-optional-repeatable)**.

Two facts worth knowing before you read that table:

- **The cast trigger is NOT this block.** `[[summon]]` emits assets + an engine-arm manifest, not
  bytecode. Firing the cast is the existing ability → effect lane you already use for any command:
  give the ability a `[[battle_action]]` block with `vfx1` **and** `vfx2` set to the block's
  `private_ef` id ([an example](FORMAT.md#summon-optional-repeatable)). The game plays `vfx2` for the
  short version it often picks after a summon's first cast, and when a one-or-many ability is aimed at
  one target. (A block with its own `short_sequence` gives `vfx2` that cast's id instead.) `lint`
  **reminds** you until an ability in the same file does this; the block never edits `Actions.csv` for you.
- **Never point anything at the donor's own `ef{donor:D3}/` folder.** A `FileList.txt`/`Model`
  line dropped there silently replaces the ENTIRE native cast for that effect id — fatal to the
  hybrid lane, which needs the native engine actually running so the live bone data exists to read
  (`m0/FBX-PATHS.md` §3, "the donor-FileList replacement law"). That's why the block always mints
  a **private, stock-absent** effect id (`private_ef`, default auto-picked from the 24 unused
  `SpecialEffect` slots) to host the sequence + (overlay only) the JSON mesh.

## Move your model during a stock summon's cast (overlay lane)

On the overlay lane your model stays in one place in the arena unless you say otherwise. A
`[summon.staging]` table moves it. This one brings it down from above over three seconds:

```toml
[[summon]]
donor      = 227
lane       = "overlay"
model      = "thomas_skinned.glb"
private_ef = 84

[summon.staging]
anchor = "world"              # measure from the middle of the arena
end    = 0                    # stay until the clips and the moves are both done

[[summon.staging.move]]
duration = 45                 # 15 is one second at the default BattleTPS
from = [0, 800, 0]
to   = [0, 0, 0]

# [[summon.staging.turn]]     # optional: without it the model stays upright
# duration = 45
# from = [0, 180, 180]        # upright
# to   = [0, 540, 180]        # one full turn

# [[summon.staging.play]]     # optional: choose the clips yourself, in order
# clip   = "0"
# repeat = 2
```

- **Clips.** Without `play` rows, the summon's own clips play once each, in order, as they do without the
  table. With `play` rows, only the clips you list play. They are named by number: `"0"`, `"1"` and so on
  (`clip0` in a `summon-export` file is `"0"` here). A name the summon doesn't have is refused.
- **Length.** With `end = 0` the model leaves when the longer of its clips and its moves is done. With
  another `end`, the durations of the `move` rows must add up to `end - start`, and so must those of the
  `turn` rows and any `scale` rows. If the clips run out first, the model holds its last pose.
- **Moves.** A row without `from` starts where the row before it ended. The other rules for these tables
  are in the next section.

## An original summon — no donor at all (overlay lane)

A transplant *wears* a stock cast. An **original** summon has no donor to wear: you author the cast
yourself. Four optional keys turn the overlay lane into that, and they make `donor` optional:

```toml
[[summon]]
lane       = "overlay"                                     # DLL-free, stock Memoria
model      = "nimbra/6400.fbx"
private_ef = 91                                            # PIN it -- see the warning below
sequence   = "nimbra.seq"                                  # your own PlayerSequence.seq, copied verbatim
manifest   = "nimbra_manifest.sfxmodel"                    # the bare name FileList.txt reveals
clips      = ["emerge.anim", "drift.anim", "strike.anim"]  # authored clips (vs "all"/"none"/indices)
particles  = ["MistWisps.sfxmodel"]                        # sprite models, copied beside the manifest

[summon.staging]                    # the table's PRESENCE selects curve staging
anchor = "target_average"           # caster | target_average | world
start  = 0
end    = 330                        # pin it: your .seq's WaitSFXDone beat depends on it

[[summon.staging.move]]             # -> Movement pieces, in order. Offsets are added to the anchor.
duration = 45
from = [0, -900, 0]
to   = [0,  120, 0]
ease = ["Linear", "SinusOut", "Linear"]
[[summon.staging.move]]
duration = 285                      # `from` omitted -> the engine inherits the previous destination
to   = [0, 190, 0]

# [[summon.staging.turn]]  -> Rotation pieces (ABSOLUTE euler)
# [[summon.staging.scale]] -> Scaling pieces (a scalar `from`/`to` fans out to all three axes)
# [[summon.staging.play]]  -> the Animations playlist: clip = "emerge", speed = 2, repeat = 2
```

With `sequence` set, **nothing stock is read**: no donor `.seq`, no `ef###.bytes`, no drift guard —
so the whole emit runs offline and everything it produces is yours to commit.

The build refuses, rather than shipping something the engine drops in silence:

- **the `.seq` is linted** (`ff9mapkit summon-seq-lint` runs the same checks standalone). An unknown
  operation is dropped by the parser *with no log*, and an unknown argument key is stored and never
  read — so a typo is invisible until a playtest. The linter also refuses `PlayCamera`/`ShiftWorld`
  (inert or harmful — see `studies/custom-summons/rung8-epic/STORYBOARD.md` §2) and checks the
  proven cast laws: no clip-bound wait inside the `PlaySFX…WaitSFXDone` window, no `EffectPoint`
  under a background blackout, a `PlayAnimation: … Anim=Idle` release, `Char=` on every
  `CreateVisualEffect`, and every `SFXModel=`/`SFX=` resolving to something staged.
- **the curves must span `end - start`** on all three axes, every first piece must carry a `from`,
  and an unrecognised `ease` name is refused (the engine silently falls back to `Constant`).
- **`move` is required; `turn` and `scale` are optional.** Without `move` the model would sit at the
  middle of the arena's floor for the whole cast, so the build refuses it. Without `turn` the kit keeps
  the model upright, at `[0, 180, 180]`. Without `scale` it keeps its own size.
- **every row needs a `duration` of at least 1.** The first frame the game draws is frame 1, so it never
  reads a row that lasts 0.
- **`ease` is five names on a creature curve, not seven.** `Turning1`/`Turning2` are **sprite-only**:
  they are the only interpolations that read the engine's `customParam` dictionary, and they read it
  without a null check — which is fine for a particle (it is handed one) and a `NullReferenceException`
  on *every render frame* for an FBX (it is handed `null`). Use `Constant`, `Linear`, `Sinus`,
  `SinusIn`, or `SinusOut`. In a **particle** `.sfxmodel` the two are legal and useful, but only when
  that sprite's `Emission` carries a `ParameterMin0`/`ParameterMax0` pair — without one the dictionary
  is null there too, and `summon-seq-lint` says so.
- **the playlist must cover the window.** There is no loop flag — a short playlist *freezes* the
  model on its last frame — so `repeat` is checked against each clip's real frame count.
- **`anchor = "target"` is refused**: a multi-target cast passes a null target into the position
  setup, every `TargetPosition*` evaluates to 0, and the creature renders at the world origin.

> ⚠ **Pin `private_ef`.** Auto-allocation takes the first free of **80 / 84 / 91** (the mild ids), then
> the other stock-absent ids, and **18** last, whose legacy semantics are *"would apply effect instantly"*.
> It skips ids the folder already holds, so an unpinned block takes another id on every deploy, and your
> ability's `vfx1` and `vfx2` still point at the old one. Pin the id the first deploy prints.

**File paths are relative to the TOML that declares them** — `model`, `sequence`, `clips`, `particles`
and `textures` all resolve against the field toml's own directory, whether the block is reached through
`lint`/`build` or through `ff9mapkit summon-deploy --from-toml <file>` (which rebases them the same way,
so the verb works from any working directory). Absolute paths are taken as given. Unlike the field's own
asset refs (`[[layers]] image`, `portrait`, …), these are **not** confined to the toml's directory: a
`[[summon]]` block may reach into a sibling folder that owns the artifact.

## Relaunch vs. recast

| change | takes effect on |
|---|---|
| the `3DModel <id> <name>` DictionaryPatch line (first deploy of a new mint id) | **relaunch** |
| the `[SfxHybrid]` ini section (read once at process start) | **relaunch** |
| the s58 engine feature itself (building/deploying the DLL) | **relaunch** |
| the host `ef{private_ef}/PlayerSequence.seq` + the loose model FBX (+ overlay `.sfxmodel`/`FileList.txt`/`.anim`) | **recast** — zero-cache, mod-folder shadowed, re-read per cast |

So the first arm of a new summon costs one relaunch; iterating the model or its motion afterward
does not.

## Arming the hybrid lane — `summon-deploy`

Deploying a `[[summon]]` block's **assets** (the model, the DictionaryPatch line, the host `.seq`)
is a deliberately **separate** step from writing `Memoria.ini [SfxHybrid]` — the ini write mutates
the user's live engine config and is relaunch-gated, so arming is the explicit, confirm-first
`--arm` flag on `summon-deploy` (the same shape as `coop host`: never a silent side effect of
`build`). `ff9mapkit build`/`lint` **validate** a `[[summon]]` block today (schema, lane,
donor/private-ef sanity, the ability reminder); the CLI verbs `summon-import` (the Blender return
trip) and `summon-deploy` (standalone asset deploy + arm) drive `summons.deploy.stage_import()` /
`summons.deploy.deploy()` — the latter does rows 1/1b/2 always, and (with `--arm`) row 3.

It follows the kit's existing `[Netsync]` writer pattern exactly (`coop.py`), not a new one:
back up `Memoria.ini` first (`coop._backup_ini`, `:352`), rewrite the section in place
(`coop.update_ini_section`, `:294` — survives repeated headers, drops poisoned duplicate keys),
vet every pair for control characters (`coop._check_ini_pair`, `:260`), and print the applied diff
(mirroring `write_netsync`, `:361`). One gate is new and decisive: **before writing `[SfxHybrid]`,
`summon-deploy` string-probes the deployed `Assembly-CSharp.dll` for the `SfxHybridDrive` type
name** (the same presence check `m1b/RUNBOOK.md` §0 used by hand). Absent that string, the running
engine is stock and the hybrid lane **refuses to arm** — "the hybrid lane requires the s58
SfxHybridDrive engine; deploy the custom Memoria bundle or use `lane = "overlay"`." This is the
kit's engine-independence split made executable for summons: a **novel** field still runs on stock
Memoria, but the **hybrid** summon lane requires the custom engine, while **overlay** (DLL-free)
is never gated.

Every deploy writes `<mod folder>/.summon-revert/revert_summon_<id>.py`. It removes the files and the
DictionaryPatch line, and puts the `[SfxHybrid]` section back as it was; the rest of `Memoria.ini`
stays as it is now. After several deploys of one `id`, it goes back to before the first of them. If you replaced one
of the files yourself between two deploys, your file comes back.

A second gate guards the native memory itself. The drive reads `FF9SpecialEffectPlugin.dll`'s
memory at fixed offsets and writes the body-hide mask there, and those offsets were derived from
one build of the plugin (the Steam release, linked 2016-10-19). So `--arm` also hashes the
install's plugin (x64 and x86) and **refuses an unknown build**, saying which arch and hash it
found. The known builds live in one table, `ff9mapkit/sfxplugin.py`. A GOG or updated plugin
that isn't byte-identical to the Steam release is refused until its offsets are measured and it is
pinned there. On such an install, use `lane = "overlay"`.

## Provenance, in plain terms

- **A stock summon's own bytes never leave your machine.** `summon-export` / `summon-rig-ref`
  (already shipped — the `_cmd_summon_export`/`_cmd_summon_rig_ref` verbs in `cli.py`) refuse to
  write into a repo, a mod folder or the install. By default they write to the per-user summon
  folder, `%LOCALAPPDATA%\ff9mapkit\summons\` (`$FF9MAPKIT_SUMMON_DIR` names another) — no
  `--force` (`summons/export.py`'s `assert_local_only`). This is unchanged by anything on this page.
- **Your own retargeted model is yours.** `summon-import` packages *your* mesh — skinned onto the
  stock rig reference, never containing the donor's own geometry — into *your own* mod folder. Same
  footing as any other verbatim-fork carry: your content, your output.
- **The decoded donor clips (overlay lane) follow the same line.** They deploy as loose `.anim`
  files into your mod folder (yours to ship), but the offline decode that produced them stays in
  that same summon folder, never committed.
- **The donor `.seq` splice is Square-Enix-derived** (a copy of the real donor sequence with one
  spliced line). It is fetched fresh from *your* install at deploy time, drift-guarded against a
  known hash, and never written back into the repo.
- **A `summon-view` cast stays on your machine too.** It runs *your own* effect plugin, copied from
  your install into a per-user cache, `%LOCALAPPDATA%\ff9mapkit\cache\sfxplugin\`, and never
  committed. The capture and the cast go to a per-user folder, `%LOCALAPPDATA%\ff9mapkit\summon-view\`
  by default, through the same `assert_local_only` guard (no repo path, no mod folder, no install
  path). The cast is derived from a stock summon (the creature's texture pages and the props' page images
  are decoded from your own capture): it is view only (every kit importer refuses it) and local only —
  never commit or share it. The rules for running your own plugin:
  [PROVENANCE.md — the headless effect host](PROVENANCE.md#what-about-the-headless-effect-host-running-your-own-effect-plugin).

## Orientation: an exported creature is a mirror image of the game

`summon-export` and `summon-rig-ref` write the creature left-right mirrored relative to what the game
shows. The effect engine's world is right-handed; the kit's glTF conversion flips one axis, which is right
for field and battle models but mirrors a summon. This is confirmed against the game: the cast viewer
below writes the frame without that flip, and its handedness was checked blind against in-game stills
(`studies/summon-viewing-export/PLAN.md`).

- These two commands and `summon-import` keep the frame as it is, so a rig reference and the import that
  reads it back agree with each other. Whether a mesh skinned in Blender against the rig reference shows
  mirrored in game has not been checked in game.
- The cast viewer (`summon-view`, below) writes a correctly handed frame instead and marks its
  files view-only in places a Blender re-export keeps; the kit's importers refuse a marked file. Skin your
  own creature against `summon-rig-ref`, never a view file: a new mesh exported alone from a view file's
  armature, with Custom Properties off, carries no mark.
- Textured exports made before the "textured summon creatures split every quad" fix carry broken quads;
  re-export them.

## View a stock summon's cast in Blender — `summon-view` (view only)

`summon-view` plays a stock summon through **your own** effect plugin, outside the game, and writes a
`.glb` that Blender plays as the cast. The `.glb` carries the **camera** (the game's own camera, frame by
frame, with its zoom), the **creature** (textured, skinned, and on every frame exactly where the plugin
drew it) and the **props**: the other models the effect draws, each placed where the plugin drew it, on
the frames it drew it, and wearing the **look** the game drew it with -- its texture page, uv, colour,
blend and draw-by-draw fade. The particles and the moving textures are the next rungs of
`studies/summon-viewing-export/PLAN.md`.

```
ff9mapkit summon-view make --ef 227          # Bahamut: capture, then export
ff9mapkit summon-view capture --ef 186       # just the capture (.ff9cast)
ff9mapkit summon-view export --ef 186        # just the .glb, from that capture -- runs on any OS
ff9mapkit summon-view make --ef 227 --no-props   # the camera and the creature only
ff9mapkit summon-view export --ef 186 --no-look  # the props as grey placeholders, as before textures
```

- **Capturing needs Windows x64 and the install** (it runs the game's `FF9SpecialEffectPlugin.dll`, a
  pinned build only). Exporting a capture runs anywhere. A capture of the same container, plugin build,
  roll and caster is reused; `--recapture` makes a new one. `--from FILE` plays an edited container (a
  `summon-reskin` build, say) instead of the stock one.
- **Output** goes to a per-user folder, `%LOCALAPPDATA%\ff9mapkit\summon-view\ef###_r<roll>_<caster>\`
  (`--out` to choose; refused inside the repo, a mod folder or the install): the capture, the
  `_cast.glb` and its `_cast.view.json`.
- **From the Workspace**, go to **Battles → Summons**, pick an effect and use the **View in Blender**
  card below *Camera shots*. It is outside *Spec and build*, so it shows for every effect.
  - **Export cast** runs `ff9mapkit summon-view make --ef N` for the effect shown, through the
    Workspace's job runner: the command's own report streams into the Output panel, and it runs one job
    at a time with the tab's Plan/Build/Verify/Deploy/Revert buttons. Like `make`, it records and writes
    the props, textured. A capture that still matches is reused; the cast is rewritten. The files land in
    `%LOCALAPPDATA%\ff9mapkit\summon-view\ef###_r0_player\`: `ef###_r0_player.ff9cast` (the capture),
    `ef###_r0_player_cast.glb` and `ef###_r0_player_cast.view.json`.
  - **Open folder** shows that folder in Explorer once this effect's `_cast.glb` is in it. Until then it
    says *Nothing exported for ef### yet — Export cast first.*
  - **Choose folder…** writes the cast somewhere else (passed as `--out`). The repo, a mod folder and
    the install are refused by the kit's local-only guard, and the refusal shows in the Output panel.
    **Default folder** appears after a choice and goes back to the per-user folder.
  - An export can take a minute or two (see *The props* below). **Stop** in the Output panel ends the
    command, and the effect host with it (the host runs inside the command's kill-on-close Windows job).
    Capturing needs Windows x64; elsewhere the card is greyed out and says why (importing a cast in
    Blender works on any OS).
- **In Blender**, use the add-on's *Summon Cast > Import Cast* on the `_cast.glb`. It first sets 15 frames
  per second, the cast's frame range and 320x240 (the glTF importer would otherwise convert the keys at
  24 fps and stop at frame 250), then imports and looks through the game's camera (Numpad 0). One plugin
  frame is one Blender frame.
- **How exact:** the camera is within 0.2 px of the plugin's own projection; against the integer pixels
  the game draws, about 1 px (the integer arithmetic's rounding). It is the camera of one run: the
  effect's random shake can differ from a given cast in the game.
- **The creature** is the plugin's own bone matrices, frame by frame (not its motion clips replayed): its
  vertices sit within 0.12% of its size of where the plugin put them, on Bahamut, Leviathan, Ramuh, Shiva,
  Madeen and Ark. It is shown only on the frames the plugin drew it. In Blender the armature object is the
  creature's *flight* (where the summon places it); its scale goes to 0 while the creature is not drawn,
  and negative on the frames the plugin draws it mirrored (Bahamut 153-177). Parts the summon hides on
  some frames (Ramuh hides pieces of himself) are keyed hidden by Import Cast. Faces are single-sided,
  as the plugin draws them; the cast's `.view.json` lists anything unusual about the run as notes.
- **The props** are the other models the effect draws (Bahamut's rings, Shiva's shards), each placed with
  the matrix the plugin drew it with, on the frames it drew it.
  - In Blender they hang under an empty, `ff9_cast_props`: one object per prop *track*, named
    `ff9_prop_<geom>_<k>` (plus the cast's view-only mark), where `<geom>` is the model's address in the
    effect's container (hex) and `<k>` counts that model's tracks. A track follows one copy of a model
    from frame to frame (the copy its effect slot names, else the nearest one). Its scale is 0 on the
    frames it is not drawn, with Constant keys of its own.
  - A model the effect redraws with its corners pulled apart, a new shape every frame (Shiva's shards),
    is one object with a shape key per shape it takes, at most one of them on at a time.
  - A draw the plugin makes **mirrored** (a negative scale: Ramuh 2, Ark 13) goes on an object of its own
    whose mesh is named `_mirrored` and wound the other way, so it shows the faces the game draws rather
    than their backs. A draw flattened on one axis (Bahamut's rings) keeps its zero scale.
  - A prop drawn on several bones (none of the nine measured casts has one) imports as an armature named
    for its track, with its mesh under it; a mirrored bone needs no separate object there. Its armature
    keeps a scale of 1 when the animation is not playing (Blender's importer cannot build an armature at
    scale 0), so a viewer that does not play the cast shows it at its first draw.
  - Faces the plugin culls when they face away are single-sided; faces it never culls are double-sided
    (on a `--no-look` cast, the grey materials `ff9_prop_cull` and `ff9_prop_nocull`). What each face
    wears is *The props' look* below.
  - A surface the game builds from two single-sided faces back to back on the same corners is written on
    copies of those corners, because Blender's importer deletes a face whose corners another face already
    uses (Ark has 434 such triangles). So both sides import.
  - **How much is placed:** on the nine casts measured, the kit identifies 74-100% of the prop draws that
    emitted polygons (Bahamut 98%, Shiva 96%, Ark 91%, Ramuh 89%, Leviathan 80%, Odin 74%). Of the
    placed props' faces a viewer shows, 98.5% or more land on the game's own pixels within 1 px. Ramuh's
    disc is placed on only 4 frames: 24 more draws whose best match is the disc are not identified (the
    `.view.json` counts them).
  - **The `.view.json`** gains a `props` block (Import Cast checks it): each prop object's model, the
    draws it shows, its effect slots and whether it is mirrored or exploded; counts of how the draws were
    placed; the look's own counts (`look`, below); and **disclosures**, plain sentences about this cast
    (draws not identified and their polygons, mirrored or flattened draws, stacked copies, packets left
    unplaced, a matrix that is not a clean rotation and scale, and what the look shows differently). After
    an export the command prints one props line: the objects written, the draws identified of those that
    emitted polygons, and how many disclosures there are.
  - **`--no-props`** (on `make`, `capture` and `export`) leaves the props out: the camera and the
    creature only. A capture made with props still serves an export without them. Exporting a capture
    made without props says so, and how to capture it again with them; `make` (and the Workspace's
    **Export cast**) captures again by itself.
  - **The cost:** props make the capture bigger and the export slower (placing the props is the slow
    part). The nine measured captures take 0.3-11 MB, Ark (the longest cast) 32.6 MB, captured in about
    25 s. Exporting Bahamut takes about 16 s (11 s without props), Ark 40-60 s (10 s without).
  - **Where a viewer differs from the game:** the plugin decides whether to draw a four-cornered face on
    its first triangle, then draws both halves; a viewer decides per triangle. The look's **fold** (below)
    follows the plugin's decision with a shape key per folding face. What remains is disclosed: a face the
    game drew while the kit's own projection of its first triangle is turned away or edge-on shows its
    second triangle alone, or nothing (Madeen 1,390 face-draws, Ark 263); and on a `--no-look` cast (or a
    prop whose mesh also changes shape, none on the nine) a culled face folded along its diagonal can show
    its second triangle where the game drew nothing (Odin: 75 faces), and a face the game drew whole can
    show one triangle.
- **The props' look** (on by default; Blender add-on 0.9.36 or later shows it). Each prop face wears what
  the game drew it with most often, read only off the draws where the game drew that face *exactly* (a
  packet of the game's on the face's own integer screen corners):
  - **Texture:** the page and palette (CLUT) the game sampled, as one whole 256x256 image per page and
    palette (`ff9_prop_page_<tpage>_<clut>`), decoded from the capture's own replayed VRAM, with Memoria's
    colour codec, at the first frame the game drew it; the face's uv on that page; a smooth (bilinear)
    sampler, as Memoria filters props.
  - **Colour:** the colour stored with the face in the effect's container, per corner (`COLOR_0`).
  - **Blend:** the class Memoria actually draws the face in -- opaque with its alpha cut out, additive at
    one of three strengths, or subtractive -- which is not always the packet's own: Memoria batches draws
    by page and palette, and a batch takes its first draw's blend (Shiva draws about a fifth of its
    semi-transparent packets at another strength). The kit ports that rule from Memoria, with Memoria's
    MIT notice ([PROVENANCE.md](PROVENANCE.md)). Each material is named for what it is
    (`ff9_prop_<cull>_<texture>_<class>_...`) and carries the `ff9_*` extras Import Cast reads.
  - **The fade:** the game fades and flashes a prop draw by draw. The `.view.json` carries one factor per
    draw as change-only keys per prop object (`props.look.fade`: Bahamut 1,205 keys on 37 objects, Ark
    3,111 on 167), and Import Cast keys it on each prop's object as `ff9_fade` (for a prop drawn on several
    bones, on the mesh its armature skins), which its materials multiply in. A plain glTF viewer shows the
    unfaded colour.
  - **The fold:** where a culled four-cornered face folds on screen, its second triangle is written
    two-sided on a shape key of its own (`fold_q<face>`), collapsed on the frames the game did not draw
    the face: 470 faces on Madeen's props, 330 on Ark's, 7-33 on five other casts.
  - **Still grey:** faces the game never drew exactly (`unbound`: Ramuh 232, Shiva 605, Ark 1,094), and
    faces that sample the effect's own render target rather than a texture page (`15bpp`: Bahamut 64,
    all 72 of Carbuncle's, Madeen 143, Ark 64), each material naming what it samples.
  - **In Blender**, Import Cast rebuilds each prop material the way Memoria blends it, and a textured cast
    switches the scene to the **Raw** view transform with every image it imports marked **Non-Color**, the
    creature's included: the game blends in gamma space, and only so does Blender add the colours as the
    game does (the creature looks a little different from an untextured cast for the same reason). Keep
    Raw while you look. A textured cast also turns EEVEE's shadows off (add-on 0.9.37): the game draws
    none, and the shadow pages EEVEE reserves around every blended prop filled its pool ("Shadow buffer
    full") and slowed the viewport. Every other cast -- `--no-look`, no props, camera only, or a cast whose
    props are all grey (Carbuncle) -- imports exactly as before, on Standard and sRGB, its shadows as they were.
  - **How exact,** measured on the nine casts against the game's own packets: the page and palette and the
    uv match on 99.8% or more of the face-draws the game drew exactly, the blend on 96.8% or more; every
    page image equals the game's VRAM decode at its frame; with the fade, a face-draw's drawn colour is
    matched within one byte on every channel on 94% of Bahamut's face-draws (Phoenix 51%, Ark 73%, 86-100%
    elsewhere; each cast's disclosures give its own figure); every fold shape key collapses exactly where
    the game did not draw the face. The owner compared Bahamut, Phoenix and Ramuh with the game by eye:
    "they look good" (before the fade and the fold were added).
  - **What still differs** is listed per cast, with its count, in the `.view.json`'s `props` disclosures:
    a page's texels are shown frozen at one frame (55% of the nine's textured face-draws drew other
    texels; Phoenix's fire 95%); each face shows its most-drawn look on every frame; a gradient face
    saturates after interpolating, not per corner as the game does; a texture drawn smaller than its texels
    is mip-blurred by EEVEE; an opaque prop's cut-out edge renders dithered (Import Cast keeps opaque props
    Dithered so they hide what is behind them, as the game's depth pass does -- blended sorting hid whole
    props); Blender interpolates textures perspective-correct where the game is affine; and subtractive
    draws on a face that mostly draws additive show additive (Bahamut 536 face-draws, Ark 25,804).
  - After an export the command prints one look line: the page images, the look materials, the frozen
    share, the grey faces by kind, the view transform, the fade's keys and the fold's shape keys.
  - **`--no-look`** (on `export` and `make`) writes the props exactly as before textures, grey
    placeholders byte for byte, which add-on 0.9.35 still imports. Add-on 0.9.35 refuses a textured cast
    with "re-export the cast": update the add-on instead.
  - **The cost:** the page images and per-corner uv and colour make the cast bigger (Bahamut 2.6 -> 2.9 MB,
    Ark 4.6 -> 7.7 MB) and the export slower (Bahamut about 16 s, Ark about 110 s; `--no-look` as before).
    Import Cast takes a second or two.
- **Not in the cast (yet):** particles, moving textures (a prop's texture is shown at one frame), the
  battle background and the party; widescreen.
  Fenrir's second copy is not the summoned creature's draw and is missing. The creature's colours are its
  decoded texture pages; the owner has judged them only as part of the whole cast. Close to the camera the
  game's integer arithmetic rounds by 2-3 px (and can saturate), which the float camera does not.
- **View only:** the file is in a different, correctly handed coordinate frame from `summon-export`'s, and
  every kit importer refuses it. To make your own creature, skin against `summon-rig-ref`.
- **Handedness is confirmed against the game.** The owner picked each render out from its mirror,
  blind, against in-game stills of the same moments, and a blind agent panel shown mirrored controls
  agreed (`studies/summon-viewing-export/PLAN.md`).

## Design-risk flag — read before you invest in skinning

A humanoid or vehicle mesh riding a **93-node, long-necked flyer's** skeleton poses *correctly*
(every bone goes exactly where the dragon's bone goes) and can still **look wrong** — the donor's
silhouette and yours may simply disagree (a train's rigid flat panels vs. a dragon's flex, a
biped's two legs vs. a quadruped's four). This is a design judgment call, not a defect the kit can
detect for you: preview your retarget against the donor's own clips (`summon-export --anims all`
gives you the full clip set to scrub in Blender) before committing to final art.

## Reused, not reinvented (the transplant lane)

| piece | module |
|---|---|
| the forward exporter (rig + skin + clips, glTF) | `summons/export.py` (`export_summon_glb`, `export_rig_ref`) |
| the model-struct adapter + offline clip decoder | `summons/build.py`, `summons/motion.py` |
| the mint (GEO id, name, `3DModel` line) | `models/mint.py` — same `MINT_BAND_START = 6000` band and `[[mint]]` uses |
| the `.anim` clip writer | `models/anim.py:clip_to_anim_json` — the JSON `AnimationClipReader.ReadAnimationClip_JSON` already reads; no new clip format |
| the `Memoria.ini` section writer | `coop.py` — `update_ini_section` / `_backup_ini` / `_check_ini_pair` / `write_netsync` |
| the cast trigger | the existing `vfx1`/`vfx2` ability lane, `battle/actiondelta.py:64` — paired, not compiled, by `[[summon]]` |

The reskin/rescore lanes (below) reuse the same container reader, texture decoder, and write ledger
the rest of the kit already ships — `summons/container.py` (extended, not forked, by this
promotion), `summons/texture.py`, and a new `summons/ledger.py` that is a strict superset of the
transplant lane's own write/backup/readback/revert accumulator (`summons/deploy.py`'s `_Ledger`,
left as-is — this is a documented, one-directional duplication, not a silent fork).

The cast viewer (`summon-view`) reuses the same way:

| piece | module |
|---|---|
| reading the stock container out of your install | `summons/rescore.py` (`read_stock_effect`) — the reader the reskin, rescore and retime verbs use |
| the summoned creature's package and geometry | `summons/container.py` (`creature_package`, `creature_geom`) |
| the creature's model struct and its decoded textures | `summons/build.py` (`adapt_model`), `summons/export.py` (`resolve_textures`) — the same pieces `summon-export` uses |
| the local-only guard on every file it writes | `summons/export.py` (`assert_local_only`) |
| the per-user default folder | `provision.py` (`_user_dir`) |
| the known plugin builds | `sfxplugin.py` (`PINNED_BUILDS`) — the table `summon-deploy --arm` checks |
| the glTF buffer writer | `models/_gltf_io.py` (`GltfBuffer`) |

## Recolour a stock summon in place — `summon-reskin`

*In the Workspace this is **Battles → Summons** — see [In the Workspace](#in-the-workspace--the-summons-tab)
below; this section is the spec and command-line reference.*

Not a texture repaint and not a new model: a **CLUT recolour**. Not one texel moves. `summon-reskin`
reads a stock summon's container out of *your own install*, rotates its declared palettes — the
creature's **and** the effect's own scenery (see THE EFFECT-OWNED SCENERY LAW, below) — through HSV,
and splices the result back at the exact same file offsets. Geometry, UVs, the program, the
sequence, and the camera are untouched; the container's byte length never changes. Ships as a
mod-folder override with a self-contained revert script, exactly like every other summon verb.

```
ff9mapkit summon-reskin scaffold --ef 211            # read the install, EMIT a complete guarded toml
ff9mapkit summon-reskin plan     phoenix_reskin.toml  # resolve every target, print the numbers, no write
ff9mapkit summon-reskin build    phoenix_reskin.toml  # stage the container + previews + scripts locally
ff9mapkit summon-reskin verify   phoenix_reskin.toml  # re-check what's staged, as bytes
ff9mapkit summon-reskin deploy   phoenix_reskin.toml  # write the override straight into a mod folder
ff9mapkit summon-reskin revert   phoenix_reskin.toml  # undo exactly what deploy wrote
```

`deploy --dry-run` rehearses the deploy against a local mirror instead of the mod folder. The
rehearsal gets its own staging folder, `<staging root>/dry-run`, so it never rewrites the revert
script or manifest of a deploy that is live; the command prints that folder, and
`revert <spec> --out <staging root>/dry-run` rehearses the revert. A plain `revert` only ever undoes
a real deploy. The same holds for `summon-rescore`.

**A revert acts only on the file its own deploy wrote.** The deploy records the sha256 it wrote, and
the revert reads the live file before it restores or deletes anything. If the file is already what
was there before the deploy (or absent, when nothing was), it prints `already reverted` and exits 0,
so a revert can be run again safely. If the file is anything else it prints `NOT REVERTED`, says
whose file it is not, changes nothing and exits 1. That happens when a later deploy of the same
effect was laid over this one (a camera edit composed over a reskin that was already live: revert
the later one first), or when a revert whose work is long done is run again after everything under
it was taken out too. The revert script is a standalone file in the staging root; run by hand with
`--force` it restores or deletes whatever is there, as it did before it checked. A deploy made
before this rule carries no hash and its revert behaves as it always did.

**One revert undoes a run of deploys.** Deploy, change a number, deploy again: the revert goes back to
before the first of them, not to the version in between. A deploy keeps the earlier backup when the
file it replaces is the last one the same verb deployed. If anything else has changed the file since
(another verb, a hand copy), that file is backed up and is what the revert puts back. Once a revert
has run, the next deploy starts afresh; the script leaves a small `.reverted` file beside itself to
say so. The same holds for `summon-rescore` and `summon-retime`.

A spec with `[[reskin.texel]]` rows keeps its own revert, and that one only goes back to the recolour. If
the recolour is already deployed, run `summon-reskin revert` before you add texel rows to its spec.

**`--brief` — the short report.** `plan`, `build`, `verify` and `deploy` print the whole record: the
derivation, every palette and page, every gate with its measurement. On a real spec that is a few
hundred lines. Add `--brief` to read the same build for one question — what did the edit do, and did
it pass:

```
ff9mapkit summon-reskin plan phoenix_reskin.toml --brief
```

It prints the rows that are **on** (what moved and where it landed, the same lines the full report
prints) and the self-check: its count, every gate that **failed or was skipped**, and the totals. A
failing gate is always printed whole. A note, a hazard or an art-guard line is cut to one line ending
` ...`, a note shared by several rows is printed once, and passing gates are counted rather than
listed; the derivation, the palette and page lists and the depth channels are left out. It is a
printing flag only: the build, the gates and what is staged are the same with or without it, and the
default report is unchanged. `scaffold`, `export-art` and `revert` print no such report and refuse
the flag. (`summon-rescore` does not carry it; its report is short already.)

`scaffold` is the intended starting point on **any** stock summon, not just the ones this page
names: it reads your install, derives every palette the container declares (creature parts *and*
scenery cells, whichever exist), measures each row's hue/saturation/value and its 5-bit headroom,
and emits a complete TOML with the drift-guard hash filled in and every declared row **at identity**
(`hue_rotate = 0.0`, `saturation = 1.0`, `value = 1.0`), so the scaffold as written builds 0 changed
bytes. A row is live as soon as you move one of its numbers. The only rows written `enabled = false`
are the ones a gate would refuse (a shared palette, say), each with the reason and the key it needs
beside it. You dial `hue_to`/`saturation`/`value` — you never hand-type an offset, a VRAM cell, or a
palette name. Every row carries `hue_rotate = 0.0` and, on the line under it, a commented
`# hue_to = <the row's own measured mean hue>` — the absolute form, written at the value where it
changes nothing. To use `hue_to`, delete the `hue_rotate` line, uncomment that one and move its
number (a row that states both refuses).

### In the Workspace — the Summons tab

The same recolour, with the picture in front of you. Open the Workspace, go to **Battles → Summons**,
and pick a summon. The tab reads that effect's container out of your install (a few seconds, once; up
to half a minute for the largest, Ark) and
shows its texture pages, its palette rows and its camera shots. Nothing it decodes is written to disk.

Pick a palette row under **Palettes and recolour** and move a knob. Each knob is one key of that row's
`[[reskin.target]]` table: *In the build* is `enabled`, *Rotate by* / *Set to* are `hue_rotate` /
`hue_to`, then `saturation`, `value`, the two acknowledgements and `note`. Every move rebuilds the spec
in memory through the same builder the command line uses, and the pages redraw from the container that
build returned. If the kit refuses the spec, the refusal is shown as the kit worded it and the pictures
stay on the last spec that built.

**Save spec** writes an ordinary `ef###_reskin.toml`, the file every command on this page takes. The
`reskin sha256` in the tab is the line `summon-reskin plan` prints for that file. **Plan**, **Build**,
**Verify**, **Deploy** and **Revert** run those commands on the saved spec and print their whole report
in the Output panel. *Rehearse (dry run)* is ticked by default, so Deploy stages into a local mirror
until you untick it; *Mod folder*, when filled in, is passed as `--root`.

**View in Blender**, the card below *Camera shots*, is not part of the recolour: it shows for every
effect and exports that effect's stock cast (the game's camera and the summoned creature) for Blender.
**Export cast** runs `ff9mapkit summon-view make --ef N` in the Output panel, one job at a time with the
five buttons above; **Open folder** shows the cast in Explorer; **Choose folder…** writes it somewhere
else. It needs Windows x64 and the game installed. Step by step:
[View a stock summon's cast in Blender](#view-a-stock-summons-cast-in-blender--summon-view-view-only).

What the tab does not do: it edits palettes only. A spec with `[[reskin.texel]]` rows or an
orthogonality table is not opened here (saving would drop them), the camera shots are read-only, and
the tab draws no preview of the cast: the cast is watched in Blender, through *View in Blender*. The
look in game is still judged by casting.

### The spec schema

`[reskin]` (one per spec):

| key | required | meaning |
|---|---|---|
| `effect` | **yes** | the stock `SpecialEffect` id to recolour (e.g. `211` for Phoenix). Selects which container the build reads out of your install. |
| `label` | no | a human tag carried into reports/manifests; no engine meaning. Defaults to `"reskin"`. |
| `expect_sha256` | *needed unless the effect has a registered hash* | sha256 of the pristine stock container this edit was derived against — THE DRIFT GUARD. Without it, and without an entry already registered for `effect` in the module's own hash table, the build REFUSES unless `allow_unguarded = true`. `scaffold` fills this in from your own install. |
| `allow_unguarded` | no | splice with **no** drift guard at all — an explicit escape hatch for a deliberately unguarded edit, never a default. |
| `acknowledge_texanim` | **deprecated — a no-op, with one exception** | it used to be required before a scenery target could build on a texanim-armed effect. The assumption behind it is a measurement now — **when the table decodes** — so on every stock container it does nothing: still accepted (and reported) for one release so older specs keep building, `scaffold` no longer emits it, and you should delete the line. The exception: on an armed table the reader **cannot decode**, the measurement never ran, and the key is **required** for scenery in its original meaning (orthogonality assumed, not proven). See THE TEXANIM TABLE, below. |
| `defaults` | no | a `[reskin.defaults]` sub-table of transform fields (`hue_rotate` / `hue_to` / `saturation` / `value`) every `[[reskin.target]]` row inherits unless it overrides them. |
| `spans` | no | a `[reskin.spans.<name>]` sub-table per named span (`offset`, `length`) — GUARDS on the derivation: if the container's own header derives a different span, the build refuses rather than splice into a place this edit was not derived against. |
| `orthogonality` | no | a `[reskin.orthogonality]` sub-table naming sibling spec paths (`rescore = "…"`, `retime = "…"`), resolved **relative to this spec file's own directory** — see Orthogonality, below. |

`[[reskin.target]]` (repeatable — one row per palette you touch):

| key | required | meaning |
|---|---|---|
| `name` | **yes** | the palette's *derived* name: `creature.part{N}` (the creature strip) or `pal.s{slot}.x{X}_y{Y}.e{entries}` (a scenery cell, keyed on chunk SLOT + VRAM cell + bit depth). A hand-authored ef227 spec's legacy `scenery.*` / `c{index}_*` names still resolve through an alias map. `scaffold` prints every name the container actually declares. |
| `enabled` | no, default `true` | `false` ships the row's *intent* without splicing a byte — its acknowledgements only become mandatory the moment it is switched on. `scaffold` writes it only on a row a gate would refuse (with the reason); every other row is emitted live, at identity. |
| `hue_rotate` | no, default `0.0` | a hue **delta** in degrees. Mutually exclusive with `hue_to` on one row — declaring both refuses. |
| `hue_to` | no | the **absolute** hue in degrees the palette's own measured mean hue should land on; the build computes the delta for you. Required on **every** writer of a multi-writer CLUT cell (see the refusal table). |
| `saturation` | no, default `1.0` | a scale on S. |
| `value` | no, default `1.0` | a scale on V. `> 1.0` on a palette that already peaks at 31/31 (zero headroom) refuses without `acknowledge_headroom`. |
| `acknowledge_shared` | *conditional* | required (`= true`) before an **enabled** target on a DERIVED-shared palette may build (bound by more than one GEOM model, or unattributed at incomplete `so`-coverage — see the laws, below). **W6b-3 repaired the binder count this gate reads** — the `so` record is a multi-part binding *array* the old reader dropped whole. Five palettes that claimed "exactly one GEOM model binds this cell" were wrong and now arm the key; 46 that could name no binder at all now resolve to one named model and no longer need it; and a fourth verdict, `UNBOUND at COMPLETE so-coverage (NOVEL-DEPENDENT)`, names the 122 palettes whose `so`-coverage is complete only because of records first readable at W6b-3. Those 122 needed the key until a cast put one of them on screen; they **no longer do** (see the laws, below). A spec that still carries the key on one of them builds as before. |
| `acknowledge_headroom` | *conditional* | required (`= true`) before a `value > 1.0` on a zero-headroom row may build. |
| `expect_entries` / `expect_vram` / `expect_offset` | no | guards: if the derivation disagrees with what you name here, the build refuses rather than splice at a place this row was not authored against. |
| `note` | no | free text, carried into manifests/reports only. |

The five hard rules below apply to **every** target and are not configurable by any key: `0x0000`
stays `0x0000` (the OPAQUE cutout); the transparency bit is carried, never recomputed; every output
channel clamps to 0–31; the rotation runs in HSV over the decoded BGR555 and re-encodes to 5 bits;
and every changed byte must land inside a derived span, or the build refuses outright.

### Refusals

| trigger | satisfied by | why (the law) |
|---|---|---|
| no `expect_sha256`, and the effect has no registered hash | `allow_unguarded = true` | a Steam/Moguri patch or another mod could move a span under the edit and nothing would notice — the drift guard exists so that never happens quietly. |
| a **creature** target on a TEXANIM-armed effect whose table **does not decode** | *nothing lifts this — it's outright* | the table's format is read now, but the lift is conditional on a **successful parse**, never on the absence of an error. A region the reader cannot decode is the state this tool was in before it could read any of them, so each scope gets exactly its pre-W7 posture: creature refuses outright, and a **scenery** target is back to needing `acknowledge_texanim = true` (the key's original meaning). An unknown container shape must degrade to the safe behaviour, not slip past it. |
| a DUAL-DEPTH CLUT cell touched (two different entry-count readings of the same VRAM bytes) | *nothing lifts this — it's outright* | the two readings are two different pictures over the same bytes, and no evidence exists either way about how they interact. |
| a MULTI-WRITER cell (more than one file offset streams into the same VRAM cell) with not every writer named | name every writer | recolouring one writer leaves the others stock, and the cast flickers between two keys. |
| … named, but not every one with `hue_to` | rewrite every writer with `hue_to` | each writer has its own measured mean hue, so a shared `hue_rotate` **delta** lands them on *different* hues — the flicker this gate exists to stop. |
| a DERIVED-shared palette enabled | `acknowledge_shared = true` on that target | it may only be recoloured as the group it is — the acknowledgement shows the author knows more than one set piece moves together. |
| `value > 1.0` on a row whose brightest live channel is already 31/31 | `acknowledge_headroom = true` on that target | "stock leaves headroom" was an ef227-only measurement — 46 of the corpus's 93 creature rows (all six of ef211's) have none, and a lift there can only flatten the ramp, never brighten it. |
| a `build`/`deploy` destination inside a checkout, a mod-asset tree, or (without an explicit allow) the game install | *never — no `--force`* | the same local-only provenance guard every summon verb already enforces. |
| `deploy` into a mod folder that already has a `ModFileList.txt` | *never — and this verb never creates one either* | THE SILENT-FALLBACK LAW, below. |

One more gate lives beside the table above, reported rather than raised as an exception: the
self-check measures the worst **relative-luminance ordering** (Spearman ρ) any recoloured palette
survives at, on every `plan`/`build`/`verify`/`deploy`. Nothing configures a threshold, but a failing
self-check still blocks `build`/`deploy` from writing a byte (a *verdict* refusal — the CLI's own
exit code 1 — rather than the exception-raising refusals in the table, exit code 2). The study's own
shipped rows never go below 0.90; a lower ρ means light/dark modelling within that ramp is inverting
under the hue you chose (see THE SATURATED-RAMP LAW, below).

### The laws behind the refusals (house voice, study-grounded)

- **THE TEXANIM TABLE — read, and no longer a refusal.** Corpus-wide, exactly five stock creature
  packages carry a non-empty texture-animation region between the model image's geometry block and
  its first motion clip — **ef038** (Shiva, 116 bytes) and **ef177 / ef493 / ef494 / ef495**
  (Carbuncle ×4, 364 bytes each and byte-identical: one creature shipped as four ability rows).
  Everywhere else that span is zero bytes. Earlier releases refused every creature edit on those five
  because the region's layout was unread. It is read now: `u32 clipCount`, then one 20-byte **clip**
  record per clip, then one 12-byte destination **window** per clip, then packed 4-byte frame lists —
  three arrays that account for every byte of the region exactly, which is what proves the reading.
  **What it describes is a texel blit**: a small rectangle of 8-bit palette *indices* copied from a
  spare strip into a live window **inside one creature part's own 128×128 page**. It never binds or
  writes a palette word, never rewrites palette contents (its rectangles cannot even reach the
  palette strip), and never touches a UV. So a recolour survives it **by construction** — a blit of
  indices looks the same under any palette — and a scenery target was never in its reach at all,
  because every clip names a *creature* part and every rectangle is local to that part's page. Both
  refusals lifted; `acknowledge_texanim` is a deprecated no-op. (On the PC build nothing plays these
  tables anyway: the only engine code that reaches the region writes three state fields and returns.)
  Full record: `studies/custom-summons/tier-w/W7-TEXANIM.md`.
- **THE REGION INVARIANT — the rule that replaced the refusal.** The engine compares the region's own
  start against the first motion clip and takes a different code path when they are equal, so **that
  span is never resized, relocated, zeroed or rewritten, and its start offset is never edited** — by
  either lever. Both a recolour and a repaint are in-place splices that never need to, so honouring it
  costs nothing; every build asserts it on the bytes it is about to hand back and reports the verdict
  in `plan`. This tool ships a **reader** for the table, never a writer: there is no consumer of it in
  the shipped engine, so no authored edit to it could be verified.
- **Headroom is measured, never assumed.** "Stock leaves headroom for a brighter value" was true
  of ef227 (its six creature rows peak at 22–28 of 31) and false of the corpus at large — 46 of 93
  creature CLUT rows peak at the 5-bit ceiling, including every one of Phoenix ef211's. The gate
  measures each row's own peak rather than trusting the one effect the tools were first proven on
  (`W5-GENERALIZE.md` §1).
- **THE SATURATED-RAMP LAW, plus the TWO-LOBE refinement.** A reskin's *reachable* hue range shrinks
  as the creature's own mean saturation rises. Phoenix and Rebirth Flame (mean S 0.711, the two most
  saturated stock creatures) share one texture, and there is **no** cold hue that all six of its rows
  can take under the luminance-ordering gate. Turned by the same amount, all six pass up to about 20°
  either side of stock; at 25° some fail. Single rows reach further: at violet (280°) three of the
  six pass, and at blue none do. On less saturated creatures, where a forbidden trough exists, it
  sits on the **stock hue's complement**, with a passing lobe on either side: on a fire-coloured one,
  cyan/teal *and* violet both pass, and the pure blue between them does not
  (`PLAN.md` "Status — W5"; `W5-GENERALIZE.md` §2). This is why Phoenix ef211 ships a
  **scenery-only** reskin (its own creature rows are parked `enabled = false`, at the measured
  passing key, one gate away) while the creature-lever's second proof rides Madeen ef251 instead —
  a summon whose lower mean saturation actually reaches a cold hue.
- **THE EFFECT-OWNED SCENERY LAW, and H-first.** A summon's cinematic is a self-contained set —
  creature, props, *and* an authored ground/sky/fire-field that travels with the effect and is drawn
  on its own schedule — not the arena it happens to be cast in (falsified by casting the same
  summon in two different locations and seeing the same ground both times). Rescoring the camera
  without regard for that set shows the set's edges, so: **focal distance (H) is the safest lever**
  — it reframes without moving the eye, exposing less of the effect's own set than a pose change
  would — and a phase that draws effect models is a
  phase where the reframe budget is tight (`PLAN.md` "★ THE EFFECT-OWNED SCENERY LAW"). The
  kit's own `summon-rescore scaffold` cannot tell you which phases those are: it recovers no phase
  table, so every shot's budget prints as UNKNOWN and a cast is how you find it. Reskin
  inherits this too: a reskin's scope is the WHOLE set, creature and scenery, precisely because the
  scenery is part of what the cinematic was authored to show.
- **THE ADDITIVE-COMPOSITING COROLLARY, and probe-then-key.** For a VFX texture that the engine
  blends additively, the in-game read keeps whichever channel the blend favours — a cold, desaturated
  key that looked right in an offline preview washed to near-white against stock fire cores in the
  live cast, and lowering saturation on an already-max-sat ramp made it worse, not better (the
  attempt clipped every entry and the blow-out gate refused it: fire IS max-sat; the lawful punch is
  **hue at saturation 1.0**). The recovery method that generalises: stage a diagnostic PROBE first —
  every live entry of the bound palettes driven to one saturated primary — and read what the *cast*
  shows, not what the preview PNG shows, before committing to a final key
  (`PLAN.md` "Status — W5"; the magenta probe that re-grounded Phoenix's scenery lever after its
  first cast read stock).
- **Hot per cast, and THE SILENT-FALLBACK LAW.** A staged container is re-read from disc on every
  cast — no `~ → Reload` needed to see a new spec take effect, and no relaunch either, once the
  override is in place. The failure mode this cuts both ways on: `SFX.Play` suppresses its own
  missing-asset error, so a wrong mod folder, a stray file extension, a selector picking a track
  you didn't edit, or another `FolderNames` entry shipping its own copy of the same effect id ALL
  produce the identical symptom — "nothing changed" — with nothing logged anywhere. Deliberately
  large first deltas and `verify`'s byte-level re-check exist because of this one law, shared
  verbatim with the rescore lane below.
- **★ THE `so` RECORD IS AN ARRAY, AND THE OLD READER'S ERROR WAS A WRONG ANSWER, NOT A MISSING ONE.**
  A palette is `DERIVED PRIVATE` when **exactly one GEOM model binds its cell** — the mechanism behind
  every `acknowledge_shared` verdict, and the thing that was wrong. The record is `8 + 8P` bytes with a
  **P-entry binding array**; the reader accepted only `P ∈ {0, 1}`, so 126 records and 309 binding slots
  were invisible and the kit published **five FALSE "exactly one model binds this cell" verdicts** —
  including one cell that seven distinct models bind. That is not a missing depth, it is an author being
  told it is safe to recolour a set piece other models read. Fixed **unconditionally**, as a safety fix,
  ahead of and separately from any decision about the depths those records also carry.
- **THE VERDICT COUNTS MODELS, NEVER BINDING SLOTS.** A multi-part record lets **one** model bind one
  palette from two entries of its own array. The reason string says *"%d GEOM models"*, and a count that
  does not match its own noun is a false statement in the safest-sounding direction: 3 palettes would
  have read as SHARED when one model binds them, and 2 more would have had the right verdict with the
  wrong number. A single model binding through several entries now says so — *"through 2 entries of its
  own binding array"* — rather than hiding the arity behind a plain single binding.
- **AN ENTRY NO FACE CAN SELECT IS NOT A BINDING.** The game's effect code keeps six binding entries
  per model. One record in the game stores seven (ef130), and the faces that ask for the seventh are
  drawn with none of the record's entries. The kit used to count that seventh entry as a model
  reading `pal.s0.x112_y244.e16` and printed `DERIVED PRIVATE`; nothing the effect draws reads that
  palette, so a recolour of it would have shown nothing. It now reads `SHARED-UNKNOWN`, asks for
  `acknowledge_shared` like any palette the kit cannot attribute, and its reason names the entry
  (*"NAMED WITHOUT BEING BOUND: record 0x29cf8 entry 6"*). One palette in 372 effects. No other
  palette verdict moved, and no texel page at any reading.
- **★ COVERAGE STATES ITS READER POPULATION, AND A LOOSENING PRODUCED BY A SAFETY FIX IS STILL A
  LOOSENING.** `so`-coverage decides between *"shared, acknowledge it"* and *"free to recolour"*. Reading
  the true record population flips **19 containers** to COMPLETE, which would have released **122**
  palettes from `acknowledge_shared` **with no binder naming any of them** — 24× the population of the
  five verdicts the fix exists to repair, moving the permissive way. The coverage figure stays honest
  (publishing a number the container's own bytes contradict would be the same defect class the fix
  repairs), and those palettes take a fourth verdict of their own, `UNBOUND at COMPLETE so-coverage
  (NOVEL-DEPENDENT)`, whose reason says that this container's completeness is exactly what the new
  reading bought. The kit first shipped that verdict with the **guard armed**: 0 palettes were released
  by the coverage flip, because nothing about the reading had been seen in game.
- **★ THOSE 122 ARE NOW FREE TO RECOLOUR, ON A CAST.** One of them (Odin's short cut, ef424
  `pal.s0.x48_y244.e16`) was recoloured green and cast: the closing puff cloud turned green, the spear
  beside it (the model the multi-part record belongs to) kept its colour, and the game's own draw log
  paired that palette with one page and nothing else. Offline, every `so` record in all 18 containers
  was re-aimed at a marker palette: every model's primitives followed their record, and the readers of
  all 122 palettes stayed put. So `acknowledge_shared` is no longer asked for on them. **What that does
  and does not say:** it says no GEOM model reads the palette. It does not say what does, or that only
  one thing does — 121 of the 122 were never cast, and 32 of them are read by nothing the offline run
  draws. The verdict keeps its name and carries this record in its reason, so `scaffold` and `plan`
  print it beside every such palette.
- **The ModFileList refusal.** When a mod folder carries a `ModFileList.txt`, the engine's asset
  lookup TRUSTS that list and never probes the folder directly — so a file the list omits is
  invisible, and (per the law above) that invisibility logs nothing. `deploy` refuses outright into
  such a folder rather than silently maintaining a registry it doesn't own, and — like the
  transplant lane's own ledger — never creates one itself: doing so would make every *other* file in
  that folder invisible at a stroke.

## Repaint a stock summon's texture in place — the texel lane (`[[reskin.texel]]`)

`summon-reskin` is a per-index **colour function** — it can rotate a hue, but it structurally
cannot move a texel from one index to another, so it can never change a shape, an edge, or a
silhouette. The texel lane is the second lever on the same verb: it rewrites the **indices**
themselves. Lands in a new sibling module, `summons/repaint.py`, which *consumes* what
`reskin.py` already derives (`creature_pages`, `PaletteMap`, `texanim_region`, a `partition`
parameter on `_regions`) rather than re-deriving it — `reskin.py`'s own docstring earmarks the
repaint as "a different lane" and now names where it lives.

**TWO SURFACES, ONE LEVER.** Rung W6a shipped the **creature texture pages**: every id-4 page is
single-writer (0 collisions against every scenery rect and every id-9 block, measured over 24
packages / 93 pages) and uniform 8bpp — the one texel class free of every hazard the corpus carries.
Rung **W6b-1** added the effect's own **scenery** — sky domes, fire fields, ground planes, energy
rings — at 4, 8 and 15 bpp, with a remedy for each of the hazards that surface actually carries and a
refusal, by name and with its measurement, for the ones no remedy touches. See
**[the scenery texel lane](#the-scenery-texel-lane-w6b-1)**, below.

```
ff9mapkit summon-reskin export-art --ef 227    # -> <summon folder>\repaint\ef227\art
  # decode every creature page to a paintable indexed PNG + a coverage overlay + a guarded scaffold
ff9mapkit summon-reskin build  bahamut_emblem.toml   # resolves [[reskin.texel]] ALONGSIDE [[reskin.target]]
ff9mapkit summon-reskin plan   bahamut_emblem.toml   # every gate, no write
ff9mapkit summon-reskin verify bahamut_emblem.toml   # re-check what's staged, as bytes
ff9mapkit summon-reskin deploy bahamut_emblem.toml   # write the override, same ledger as the CLUT lane
ff9mapkit summon-reskin revert bahamut_emblem.toml   # undo exactly what deploy wrote
```

There is no separate CLI verb: `export-art` is a new `summon-reskin` action (only on the reskin
lane — `summon-rescore` does not carry it), and `build`/`plan`/`verify`/`deploy`/`revert` climb the
**same six-verb ladder** already documented above, now resolving whichever of `[[reskin.target]]`
(CLUT lane) / `[[reskin.texel]]` (texel lane) a spec declares — either alone, or **both in one
file**: a spec carrying both builds the recolour first and hands its patched bytes to the repaint,
so the two levers ship as ONE container, ONE ledger, and ONE revert, with their changed-byte sets
gated disjoint (see Orthogonality, below).

### `export-art` — the paint workflow

```
ff9mapkit summon-reskin export-art --ef <id> [--out DIR] [--art-lane indexed|direct15|paint] [--no-coverage] [--spec SPEC]
```

Reads the stock container out of your own install (or `--from <file>`), decodes every addressable
page — creature parts **and** every scenery cell whose depth the container states — and writes, per
part, under a **local-only** root (`export.assert_local_only` — no
repo path, no `StreamingAssets` tree, no install path, no `--force`, because a decoded page is
Square-Enix content):

- **`tex.part<N>.png`** — the paintable page itself, at the format of record (below).
- **`tex.part<N>.coverage.png`** — the same page with its never-sampled texels hatched (green =
  outer pad, red = an interior hole); omit with `--no-coverage`.
- **`art.manifest.json`** — one record per part: `stock_sha256` (the drift guard a later `build`
  re-checks), `page_offset`/`page_bytes`/`wh`/`clut_offset`/`tpage`/`clut`, and the measured
  `covered_texels`/`dead_texels`/`interior_holes`/`transparent_indices` census.
- **`texel.scaffold.toml`** — a fully guarded `[[reskin.texel]]` table, every `expect_*` filled in
  from the derivation and every row `enabled = false` — the same "scaffold at identity, dial one
  row at a time" posture the CLUT lane's own `scaffold` uses.

**One spec, not two (`--spec`).** `summon-reskin scaffold` writes a `[reskin]` file holding the
palette rows, and `export-art` writes another holding the texel rows. To have both in the spec you
already have, without copying rows across and re-basing every `source` by hand, name that spec:

```
ff9mapkit summon-reskin export-art --spec ramuh_reskin.toml
```

The export runs as usual (the scaffold beside the art is still written) and its rows are then
**appended** to the spec. Nothing already in the file is rewritten. Every appended row is
`enabled = false`, so the spec builds exactly what it built before until you switch one on, and each
`source` is written relative to the spec file, which is where a spec's sources resolve from. `--ef`
may be left out: the spec names the effect. It prints `--spec : appended N row(s) to <spec>`.

It refuses, before it writes anything, a spec for another effect; a spec whose `expect_sha256` is
not the container being exported (so not together with `--from` a recolour — in the paint lane's
two-step the row is already in the spec, and only its art moves); a non-default `--readership`
(that is a `[reskin]` key, and `--spec` appends rows, it never rewrites a table); and a spec that
already has rows of those names (re-export without `--spec` to refresh the art). An effect with no
page this lane can repaint refuses as `export-art` always has, and leaves the spec untouched.

`--art-lane rgba` is named in the CLI on purpose, not omitted: asking for it returns the
measurement that rules it out (below) rather than a bare "unknown choice" error. `--dither` is named
for the same reason and refuses the same way.

`--art-lane paint` writes **two more files per page** beside the exact indexed one — see *Painting in
colour*, below.

### The format of record: an INDEXED PNG, never RGBA

Every export is a **P-mode (palette-indexed) PNG** whose *pixels are the palette indices*, with the
live CLUT row loaded as the PNG's own palette (**display-only** — the container stays the palette
authority, and this lane writes **zero CLUT bytes**) and `tRNS` marking every transparent entry
(one on a creature row; a scenery row can hold dozens) so the cutout is visible to a painter, not
just correct on import. Measured over every stock
creature page: `decode → P-mode PNG → reload → indices` is **byte-identical 93/93** across all 24
decodable packages. An RGBA round trip is not: 8.31% of the corpus's palette entries duplicate the
full 16-bit word (STP included), so an RGBA export that **paints nothing at all** still moves 1,844
of 16,384 texels re-importing ef251 part 0 — a lane whose no-op is not a no-op cannot carry a
byte-identity gate, so `rgba` refuses with that number rather than shipping a silent trap. Import
refuses anything that isn't mode `"P"`, isn't the exported size (no rescale — an index page has no
meaningful resample), or uses an index past the page's own CLUT row length.

### Painting in colour — `--art-lane paint` and `source_paint`

The indexed lane above is exact and unchanged. It is also, if you want to *paint*, a strange way to
work: you edit index numbers in a palette editor. `--art-lane paint` lets you open an ordinary RGBA
picture instead, and it is the one import in this kit that is **not** a bijection — so everything
about it is built around saying so.

```
ff9mapkit summon-reskin export-art --ef 227 --art-lane paint --out C:/art/bahamut
# paint C:/art/bahamut/tex.part0.paint.png in any RGBA editor
ff9mapkit summon-reskin plan  C:/art/bahamut/bahamut.toml --previews
```

Each page gets three files instead of one: `<name>.png` (the **exact** indexed export, still there and
still the format of record for precise work), `<name>.paint.png` (**the editable RGBA render**), and
`<name>.swatch.png` (this page's palette, one 8×8 patch per entry in index order). The choice is
**per row**, not per export: the scaffold emits both `source` and `source_paint`, one commented, so
switching lanes is a one-character edit and a spec can paint one part while hand-editing another.

**Three things the paint file means.**

1. **Alpha is the cutout, and it is authoritative.** 0 or 255 only — a partial alpha refuses, naming
   the texel and its `(x, y)`. Alpha 0 selects from the row's transparent entries; alpha 255 selects
   from everything else. That rule is not cosmetic: without it a plain 40° hue slider on `ef227
   tex.part0` sends **502 of 15,931 opaque texels onto the transparent index** — 502 holes nobody
   drew. With it, 0, across every page measured.
2. **Colour is approximated, and this lane writes zero CLUT bytes.** Your painting is mapped onto the
   palette the container already carries, by nearest colour in the 5-bit BGR cube. `plan` prints
   exactly how far each texel had to move, and `--previews` adds a fourth panel — `before | after |
   moved | error` — showing *where* the palette could not follow you.
3. **The coverage overlay still applies.** Paint outside the sampled island and the edit is inert.

**THE INCUMBENT LOCK — why the no-op is still exact.** The selection order is
`(the container's own index at this texel, an entry whose STP matches it, the lowest index)`. The
container's indices are an *input*, not just an output, so wherever the stock index is still a correct
answer it wins — and an unedited export re-imported through this lane changes **0 container bytes, on
240 of 240 lawful surfaces**, including pages that are 100% ambiguous and a row with a 239-way tie.
Delete that first term and the naive rule moves **767,531 texels across 191 of those 240 surfaces**,
and exactly the **1,844 of 16,384** on `ef251 tex.part0` that the `rgba` refusal has always quoted.
That single number is the whole reason `rgba` refuses and `paint` does not.

Determinism is structural rather than observed: a total order over unique indices, integer arithmetic
only, no set or dict iteration anywhere in the decision, and no floating point at all. The same
container plus the same PNG produce the same byte on every platform and every `PYTHONHASHSEED`.

**THE ALTERNATE-SPLIT REFUSAL, and it has no acknowledge key.** A class-C cell is one index array read
through *two or more* palettes. If a genuine edit leaves two or more entries equally near your colour,
and those entries render as **different colours** in the cell's other key, the build refuses. Measured
over the corpus, **298 of 365 duplicate groups on 11 of 16 class-C cells split like that** — so a tool
that broke the tie inside the editable key would be 81.6% likely to be choosing a visibly different
colour in a picture you were never shown. Your own index choice is a choice; the tool's is not, so it
refuses instead. Both fixes are cheap and the message names them: paint a colour that is **unique** in
the row (the swatch marks those), or use `source =` and choose the index yourself. The gate is
edit-scoped (a no-op and every unchanged texel are exempt) and structurally unreachable on all 93
creature pages, which have no alternate key at all.

**What still refuses, each with its own measurement:** a non-RGBA file; the wrong size (no rescale,
ever); a partial alpha; a row with no transparent entry when you painted one (45 of 147 lawful scenery
rows are in that class, 0 of 93 creature rows — a hole there needs a palette *write*, which is why the
refusal quotes the `--mint-clut` deferral in full); `source` and `source_paint` on one row; a 15bpp
cell (use `--art-lane direct15`, which is already RGBA **and** exact); an unacknowledged quantize; a
palette this spec recolours; a manifest whose `page_sha256` or `render_key` says the art came out of a
different container; and `--dither` (error diffusion is stateful across texels, so an *unedited* page
would dither and move bytes — dither in your own editor at 5-bit depth instead and this lane
reproduces it exactly).

**PAINTING ONTO A ROW YOU ALSO RECOLOUR — the two-step, and it really works.** If the same build
recolours the row a paint row quantizes against (a `[[reskin.target]]` in this spec, or the sibling a
`[reskin.orthogonality] compose = true` build composes onto), art painted against the *stock* colours
would be mapped onto colours you never saw, and the build refuses. Its first named fix is the ordinary
one: build the recolour on its own, export the paint art from that, paint it.

```
ff9mapkit summon-reskin build <spec> --clut-only --out <stage>     # the recolour ALONE, under <stage>/clut-only
ff9mapkit summon-reskin export-art --ef 227 --art-lane paint --from <stage>/clut-only/mod/FF9_Data/SpecialEffects/ef227 --out ...
```

Paint *that* export, point the row's `source_paint` at it, and build the spec as it stands.
`--clut-only` builds the spec's `[[reskin.target]]` rows and none of its texel rows; it goes on
`plan`, `build` and `verify`, and it stages under its own `<stage>/clut-only` so it never replaces
the full build. It prints the `export-art` line to run next. (By hand the same container is a build
with **every** `[[reskin.texel]]` row `enabled = false`, not only the paint row.) The build then
measures — the export manifest records the
whole-container sha256 of what it read, and it equals this build's own composition base — and prints
`re-exported against the recoloured row` instead of refusing. `acknowledge_recoloured_palette = true`
is the *other* answer, for when you want the stock-painted colours re-mapped onto the new row
deliberately; it is never the only one.

**What the art guard holds a paint file to.** A paint file is a render of two things: the page's
index bytes and the palette row it is read through. `export-art` records the sha256 of each per
page (`page_sha256`, `clut_sha256`). If the container the art came out of is stock or this build's
composition base, the build accepts it as before. If it is neither, a paint row is still accepted
when **both** of its hashes are the bytes the build is about to quantize against, and the build
says so (`ACCEPTED ON THE PAGE'S OWN EVIDENCE`, naming that container). That is the case of an
export taken from a build that had other texel rows switched on: the same painting, byte for byte.
Everything else refuses as it did: a row that is not the one being mapped onto (stock colours on a
recoloured palette), a page whose indices moved, a manifest written before `clut_sha256` existed,
and any indexed-lane art from a container that is not stock.

**What it does not claim, stated so no gate is asked to prove it:** that re-importing an *edited*
paint file is exact. It never was on any lane. `acknowledge_quantize` is where you say so.

`verify` re-reads the staged container as bytes *and* re-reads the paint file: if the source is gone it
says so and fails rather than reporting a pass on art it can no longer see.

**`--mint-clut` (writing a new palette fitted to your art) stays deferred**, and the reason is now
measured rather than architectural: the mechanism exists — a mint decomposes into a CLUT-lane row
write and a texel-lane index write, each gated by the partition that already licenses exactly it. What
is missing is that STP is *carried, never recomputed* and gated as a per-palette population, while the
blow-out and headroom gates key on a knob and a stock peak — a minted entry has none of the three; and
that the shared-read direction inverts and is unbounded. The kit already has a palette writer that
satisfies all of it: `[[reskin.target]]`. Use it, or paint against the row you have.

### The `[[reskin.texel]]` schema

`[reskin]` gains no new required key for the texel lane — `effect`/`label`/`expect_sha256`/
`allow_unguarded` mean exactly what they mean for `[[reskin.target]]` (a spec may declare either
table, or both, under one `[reskin]` header). It gains one optional key, and `[reskin.orthogonality]`
gains one more switch:

| key | required | meaning |
|---|---|---|
| `readership` | no, default `"effective"` | which cell a scenery model is taken to read. `"effective"` is the cell the hardware samples under the measured second-array displacement (`linear-add-v1`); `"bound"` is the cell each record binds, the reading from before that was adopted, which declines the gain half (see THE EFFECTIVE COVER, below). `"single-part"` sits between them: the default without the faces of multi-part effect models, which is the default as it was before 2026-11-29 (see *The order of a multi-part record's array*). `export-art --readership bound` (or `single-part`) writes it for you; art exported under one reading refuses to build under another. Refused on a spec with no `[[reskin.texel]]`. |
| `orthogonality.reskin` | *conditional* | a sibling `[[reskin.target]]` spec's path (relative to THIS file), composed onto by `compose = true` — see Composing with the CLUT lane, below. |
| `orthogonality.compose` | no, default `false` | `true` rebuilds the named `reskin` sibling and splices this spec's texel edits onto ITS patched bytes instead of stock — the CLI's own one-spec path sets this implicitly whenever a spec carries both tables. |

`[[reskin.texel]]` (repeatable — one row per page you touch):

| key | required | meaning |
|---|---|---|
| `name` | **yes** | the page's *derived* name, over BOTH namespaces: `tex.part{N}` for a creature part, `cell.{writer}.x{X}_y{Y}` for a scenery VRAM page-cell (e.g. `cell.s0.x704_y256`, `cell.id9.s0.x832_y384`). The old rect spelling `page.*.h256` still refuses — an `h = 256` rect is **not** an addressable unit, it is two stacked cells the engine uploads separately — and the refusal now names the two `cell.*` halves it splits into. `export-art` writes every name the container declares, and every cell it refuses with the reason, into `texel.scaffold.toml`; its printed report lists the creature pages and counts the scenery cells exported and refused. |
| `source` | *conditional* | the indexed PNG path (relative to the spec file), required the moment the row is `enabled` — unless the row uses `source_paint` instead. |
| `source_paint` | *conditional* | the **RGBA painting**'s path — the QUANTIZE lane. Mutually exclusive with `source`: two formats of record for one page refuses by name. See *Painting in colour*, below. |
| `acknowledge_quantize` | *conditional* | required (`= true`, a literal boolean) on every `source_paint` row: your colours are **approximated** onto the row the container already carries. |
| `acknowledge_recoloured_palette` | *conditional* | required (`= true`, a literal boolean) when the row a `source_paint` row quantizes against **has been recoloured under this build** — by this same spec's `[[reskin.target]]`, or by the sibling a `[reskin.orthogonality] compose = true` build composes onto — **and the art was painted against the stock colours**. Otherwise your colours land on colours you never saw. It is *not* required when you took the other fix and re-exported the paint file `--from` the staged container: the build then measures that the art came out of the recoloured row and says so instead of refusing. |
| `enabled` | no, default `true` | `false` ships the row's *intent* without splicing a byte — its guards and acknowledgement only become mandatory the moment it's switched on. |
| `expect_page_offset` / `expect_page_bytes` / `expect_page_wh` | no | guards: if the container's own id-4 header derives a different span, the build refuses rather than splice into a place this row wasn't authored against. `export-art`'s scaffold fills these in for you. |
| `palette_from` | no | names the CLUT-lane row (`creature.part{N}`) this page indexes into, as a stated cross-reference — a page's palette is a HEADER FACT, not a choice, so naming any other row refuses. Omitted = the stock palette, 0 CLUT bytes touched (this rung's default). |
| `acknowledge_cutout_reshape` | *conditional* | required (`= true`, a literal boolean — a truthy string refuses rather than arms) before an edit that crosses the transparent-index boundary in either direction may build. See THE CUTOUT LAW, below. |
| `acknowledge_texanim_frames` | *conditional* | required (`= true`, a literal boolean) before a repaint that touches **some** of an animated clip's rectangles and leaves its siblings stock may build — a deliberately asymmetric strip. See THE TEXANIM CO-TRANSFORM, below. |
| `expect_bpp` | no *(scenery: strongly advised)* | **4, 8 or 15** — stated by you, CHECKED against the container's own `so` record, never chosen for you. The same `0x4000` bytes are 256 / 128 / 64 texels wide at 4 / 8 / 15 bpp, so a wrong depth makes a picture of the wrong shape that nonetheless packs to exactly the right byte count. Guarded a second time against the chunk's own `nClut4`/`nClut8`. |
| `expect_cell` | no | `[X, Y]` — the VRAM page-cell this row means. Refuses on a creature page, whose addressable unit is the id-4 PART. |
| `acknowledge_cotransform` | *conditional* | required (`= true`, a literal boolean) on **every** row of a VRAM cell that more than one writer uploads, and only reachable once every one of those writers is named with its own art. See THE CO-TRANSFORM REMEDY, below. |
| `acknowledge_spill` | *conditional* | required (`= true`, a literal boolean) on **every** row of a model whose picture crosses a VRAM column, and only reachable once every cell that model reads is named. See THE NAME-EVERY-COLUMN GATE, below. |
| `acknowledge_scroll_blit_destination` | *conditional* | required (`= true`, a literal boolean) before an edit that changes a texel inside a band the effect's program **rewrites every frame** may build. Say it only if you judge that blit is not running when your cell is drawn. See SCROLL-BLIT DESTINATION, below. |
| `acknowledge_render_target` | *conditional* | required (`= true`, a literal boolean) before a 15bpp edit may build on a cell whose every measured 15bpp read samples the effect's render target instead of your art. Say it only if you judge a read in your cast samples VRAM. See RENDER TARGET, below. |
| `acknowledge_drawn_depth` | *conditional* | required (`= true`, a literal boolean) to edit a cell whose depth comes from CHANNEL D, the depth the effect's draws read it at, measured offline. **It must be paired with a matching `expect_bpp`.** See `acknowledge_drawn_depth`, below. |
| `acknowledge_drawn_conflict` | *conditional* | required (`= true`, a literal boolean) before an edit may build on a page the effect's draws read at a depth other than the page's own. Say it only if you judge your cast reads the bytes at the page's depth. See `acknowledge_drawn_conflict`, below. |
| `note` | no | free text, carried into manifests/reports only. |

### THE CUTOUT LAW, at the texel level

`0x0000` decodes to alpha 0 on every stock summon, and the corpus puts **exactly one** such entry
in every one of its 93 CLUT rows, always at index 0 — the transparent set is **derived from the
active palette** on every build, never assumed to be `{0}`. A palette recolour can never touch this
(the CLUT lane already carries "`0x0000` stays `0x0000`" as one of its five hard rules), but a
texel edit changes which *index* a pixel holds, so it controls the model's silhouette directly.
Every enabled row is counted **both directions** — `punch` (an opaque texel crossing into the
transparent index) and `fill` (a transparent texel crossing into an opaque one) — and any non-zero
count REFUSES unless the row says `acknowledge_cutout_reshape = true`. That is the one escape hatch
this lane needs that the CLUT lane doesn't: reshaping a torn wing edge is a legitimate texel-level
artistic move; painting through a hole by accident is not, and this is what catches the difference.

### THE TEXANIM CO-TRANSFORM — an obligation, not a refusal

Five stock creature packages carry a texture-animation table (see THE TEXANIM TABLE, above): **ef038**
(Shiva) and **ef177 / ef493 / ef494 / ef495** (Carbuncle ×4). Earlier releases refused a texel repaint
on all five outright, with no key. The table is decoded now, so the hazard is a **known set of
rectangles** rather than an opaque window: per clip, the live destination window plus every source
frame it can blit into that window. The build checks your actual edit against that set, per clip
family, and there are exactly three outcomes:

* **your edit touches none of those rectangles** → it builds. The animation cannot disturb it.
* **your edit reaches every rectangle of each family** → it builds. What the tool measures is
  **reach** — at least one changed texel in each rectangle — not that the same transform landed on
  each; a dense whole-page repaint (a global recolour, a filter, a full repaint) passes in practice,
  while a *sparse* page-wide remap can genuinely miss a rectangle and refuse (correctly: that
  rectangle really is left stock). Whether the reached rectangles were repainted *consistently* is
  your claim as the author, and the build note says so.
* **your edit repaints some and leaves siblings stock** → it **refuses**, and the message is a work
  order: the clip, the rectangles you painted, and the exact ones you left stock. The reason is
  concrete — the first time that clip runs, the window shows art your repaint never touched and the
  cast flickers between two pictures. Repaint the siblings the same way, or say
  `acknowledge_texanim_frames = true` on that row to state that the asymmetry is deliberate.

Treat overlapping rectangles as **one group and paint the union of their texels the same way** —
two of Carbuncle's mouth frames sit one row apart and share texels (and one eye frame overlaps
them into a three-rect group), so transforming each rect independently would double-apply on the
overlap. The readouts group them for you; the build itself checks reach per rect. `export-art`'s
report and scaffold and `plan` all print the protected set, so you can see it **before** you paint.
A table the reader **cannot decode** still refuses outright, exactly as before — the lift is
conditional on a successful parse.

### The dead pad — reported, never fatal

Only **64.0%** of the corpus's creature texels are sampled by any face (975,202 of 1,523,712 across
all 93 pages) — the rest is padding the geometry never reads. And over 99.6% of a page's dead
texels form ONE border-connected margin, which is why `export-art`'s `.coverage.png` (rasterised
from the container's OWN uv pools, corner-included so a one-texel-thin face still lights its own
texel) is a complete instruction: paint inside the island. Editing the pad is **inert**, exactly the
way a hue rotation is inert on the CLUT lane's achromatic cloud bands — so it's reported, with a
per-target dead/live split and a count, and never fails a build.

### Composing with the CLUT lane — one container, one ledger, one revert

Two routes to the same artifact, because the two levers' byte spans are provably disjoint (the CLUT
strip and the texel pages sit adjacent and non-overlapping in the container, e.g. on ef227:
palettes at `0x0621a0..0x062da0`, texel pages at `0x04a1a0..0x0621a0`):

- **one spec, both tables** — a `[reskin]` spec carrying `[[reskin.target]]` *and*
  `[[reskin.texel]]` builds the recolour first and hands its patched bytes to the repaint. This is
  the CLI's own path whenever both tables are present.
- **`[reskin.orthogonality] reskin = "…"` + `compose = true`** — a texel-ONLY spec composes onto a
  SHIPPED reskin spec's own rebuild, so the palette half keeps exactly one source of truth instead
  of being copied into a second file that can drift.

Either way the kit **proves** the disjointness rather than asserting it: the composed build's own
self-check rebuilds the CLUT half from its own spec and intersects the two changed-offset sets —
"THE COMPOSED HALVES ARE DISJOINT" is its own gate, right beside the region-partition gate that
proves the CLUT strip, the id-4 header, and every geometry/program/camera/sequence region stayed
byte-identical under the texel lane's own inverted partition. The reverse direction works too: a
`[[reskin.target]]` spec can name `orthogonality.repaint = "…"`, and the CLUT lane's own
`self_check` grows a `repaint` intersection gate — `reskin.py`'s `ORTH_REBUILDERS` now carries both
`rescore` and `repaint`.

### The scenery texel lane (W6b-1)

A summon's cinematic ships **its own scenery** — sky domes, fire fields, ground planes, energy rings —
and rung W6b-1 makes those editable too. Be warned up front about the shape of it, because it is
unusual: **the codec never fails and the gate refuses most of the surface.** That asymmetry is the
honest answer, not a limitation being worked around.

**The addressable unit is the VRAM PAGE-CELL** — 64 halfwords × 128 lines = `0x4000` bytes, the
quantum the engine uploads — named `cell.{writer}.x{X}_y{Y}`. It is deliberately not the container's
page *rect*: most stock rects are 256 lines tall and cover **two stacked cells** whose hazards
routinely differ (on Phoenix's column 576 the top half is a two-palette refusal and the bottom half is
clean 4bpp), and the rect view could name only the top one. The per-cell map names **1,179** cells
that previously had no name at all.

**Each cell is where the game loads it from.** An effect's page data can start in one resource of the
file and continue in the next, and the game never splits a cell across the two: it skips the first
resource's filler and starts that cell at the next one. The kit follows the same walk, checked offline
against every cell upload the game's own effect plugin makes (2,648 of 2,648). Before this, the kit
read straight through the filler and took 943 cells too early in the file. Their pictures came out
shifted by 3 to 15 rows, and a repaint landed shifted and overwrote the end of the cell before. A spec
exported before the fix carries the old `expect_page_offset` on those cells and refuses to build;
export the art again.

**Three depths, dispatched on what the container declares — never on the picture you hand back:**

| depth | the file(s) you edit | the rule |
|---|---|---|
| **8bpp** | `<cell>.png`, P-mode indexed | identical to the creature lane |
| **4bpp** | `<cell>.png`, P-mode indexed, 256×128 | **one byte per texel, values 0..15** — never Pillow's 4-bit mode, so no PNG bit-order convention can reach the container. An index above 15 REFUSES rather than being masked into a different, plausible colour |
| **15bpp** | `<cell>.png` RGBA8 **+ `<cell>.stp.png`** | direct colour, no palette at all. RGB is authoritative; **alpha is a cutout flag that is checked and discarded**; the sidecar carries bit 15 (the hardware's blend selector) and **is authoritative**. A missing sidecar refuses — it cannot be recovered, because "a hole" and "black, but blended" are different values that render identically |

State the depth with **`expect_bpp`**. It is *checked*, never chosen: the same `0x4000` bytes are 256,
128 or 64 texels wide at the three depths, so a wrong depth produces a wrong-shaped picture that packs
to exactly the right byte count — the one number on this lane that can be wrong quietly.

#### The four remedies — obligations you can discharge, not refusals

**THE CO-TRANSFORM REMEDY.** Some VRAM cells are uploaded by **more than one writer**, and across the
whole stock corpus **only 2 of those 156 writer pairs hold the same bytes** (two on Ark, where two
writers upload one texture) — the rest are genuinely different pictures shown at different points in
the cast. Repainting one and leaving the others stock
makes the cast flicker between the new art and the old, which only a playtest catches. So: name every
writer, supply art for each, and put `acknowledge_cotransform = true` on every row of the cell. The
refusal names exactly which writers are **LEFT STOCK** and the `cell.*` names to add.

> **There is no "same art for all writers" shorthand, on purpose.** A key that broadcast one PNG to N
> writers would be the tool asserting the uploads are interchangeable, which the container's own data
> denies. Two rows MAY name the same file — that is your decision to unify the flicker — and the build
> discloses it rather than accepting it silently.

**THE NAME-EVERY-COLUMN GATE.** A model's `u` coordinate is 8-bit, but an 8bpp page is only 128 texels
wide, so a picture can reach into the *next* VRAM column — sometimes into a different resource
entirely. Every spilling picture in the corpus is wider than one page, and **none of them spills by a
negligible amount**, so a page-scope edit hands you half a picture and silently changes a model this
cell does not name. Name every cell the model reads, art for each, `acknowledge_spill = true`. Three
things refuse: a **foreign** model reading this cell (page scope is simply the wrong unit there), an
**unnamed** column, and a column **no writer in the container uploads** — there, nothing puts bytes at
that address, so the obligation cannot be discharged and no art exists to supply. A read-only stitched
`spill.<geom>.png` preview ships beside the editable cells: **judge the whole picture, edit the pieces
it is made of.**

**THE DISPLAY-PALETTE RULE.** A cell read by several models through *different* palettes is one index
array with several renderings. The editable PNG is in the lowest-addressed binding's key; every other
key ships as a NAMED read-only `<cell>.as-x{X}_y{Y}.png` alternate view of the same bytes. Both are in
the manifest, because an author who never learns the second key would tune a colour they cannot see.

**THE SHARED-READ DISCLOSURE.** A cell several models read at the *same* depth through the *same*
palette carries no signal at all that one edit changes two things — so the build **names the other
models**. A disclosure, never a refusal.

#### What refuses, by name, with its measurement

- **DEPTH-UNKNOWN — most of the surface.** **93% of scenery cells have no model in the container that
  samples them**, so the file never states their colour depth. A statistical probe was built to guess
  it and **falsified**: 54.5% agreement on a three-way choice. It does not ship, not even as a
  suggestion, because a plausible guess here writes a wrong-shaped picture that every other gate
  passes.
- **SAME-BYTES-TWO-DEPTHS.** Two models read one byte block at different depths — two different index
  arrays over the same bytes, and no single picture is coherent under both. Refuses *earlier* than the
  palette logic and with its own message.
- **PROGRAM-VRAM WRITE.** Some effects' own programs re-upload VRAM while the cast runs. A repaint
  there is a **lost edit with no symptom** — the container on disc still holds your art. The
  direction matters and is measured: a program that only *reads* VRAM back cannot clobber anything, so
  those containers **disclose** instead of refusing (which is what makes Phoenix's fire field editable
  at all).
- **SCROLL-BLIT DESTINATION — the write the list above never held.** 63 effects animate a texture by
  copying one band of VRAM onto another every frame (a scroll with wraparound, done as a VRAM blit:
  vertical in 59 of them, and horizontal in 6 that carry a scroll routine of their own), and on 24 of
  them the band they copy *onto* covers cells you can export — 100 cells. Paint
  there and your edit is byte-correct on disk, deploys, verifies, and is **overwritten while the blit
  runs**: nothing on screen, no error anywhere. So the build counts how many of your changed texels
  land in such a band and refuses by name, telling you which cell the band is copied **from** — paint
  that one instead and your edit shows, scrolling. An edit that stays outside the band (some bands
  cover half a cell) builds and says so; painting the *source* cell never refuses and is disclosed.
  Texels in a source band are usually ones no model samples where they lie, so the report counts
  them on their own: `live 0, blit-fed 9210, unsampled 0` means the whole edit reaches the screen
  through the blit, where `unsampled` alone would have read as an edit nobody sees.
  The refusal has a key because the kit does not know whether a blit runs during the part of the cast
  you care about. Every in-game check so far sides with the refusal: on Phoenix (ef211) two wheels
  painted on the fire-field cell `(704,256)`, a full destination, never showed, and the game's own
  capture shows the band under a third wheel, in cell `(576,384)`, copied over on every frame that
  cell is drawn.
  `export-art`'s scaffold prints the band and the remedy on the row, before you paint. Checked
  against the effects run offline: every copy they execute lands inside a band the kit knows about,
  and reads from where the kit says. On 8 of them the copy cycles through several source tiles, a
  different one on different frames; there the remedy names every cell those tiles lie in.
- **RENDER TARGET — a 15bpp read that never samples your art.** Once an effect has drawn into its
  off-screen render target, Memoria reads every 15bpp page at x ≥ 384 from that target, not from the
  texture data, until the next cast starts (and a 15bpp page left of x 384 is always the previous
  frame's screen). Run over all 372 effects, **every one of the 22 cells `--art-lane direct15` hands
  out is in such an effect**, so a repaint there is byte-correct on disk, deploys, verifies, and never
  shows as painted. The build refuses it by name and says whether your bytes reach the screen another
  way: on 8 of the 22 the target's own drawing reads them at 4 or 8 bpp, so they show as palette indices,
  not your colours (an Atomos cast's cyan bands came out as a salmon checker this way). It also names
  the cells that draw the target, which is what the screen really shows. Most of those cells have no
  depth the kit can read from the container, but the offline run measures the depth the target's
  draw reads each one at, and the palette it uses (CHANNEL D, below). So on 14 of the 22 the refusal
  names a cell you can paint: 2 straight out of `export-art`, and 12 with `acknowledge_drawn_depth`
  (alone, or after `acknowledge_second_array_displacement`). Offline, a repaint of one of them changes
  the screen through the target. The other 8 have no route: ef381 overwrites its own texture memory,
  ef429's feeder is drawn at two depths, and ef447's is vetoed. Three earlier casts agree with the
  refusal. The key exists because the measurement runs the effect offline, not in a real battle.
  `export-art`'s scaffold prints the verdict on the row, before you paint; the build report lists it too.
- **An UNWRITTEN column** — see the spill gate, above.
- **RGBA on the INDEXED lane** — unchanged, and refused for its own reason rather than this one: that
  refusal is about **exact recovery**, and it would hold if every cell in the corpus were lawful.
  Painting in colour has its own lane now (`--art-lane paint`, above), whose format of record is *two
  files* — the painting **plus** the container's own index page, which the codec reads as the
  incumbent — and which writes zero CLUT bytes.
- **`--mint-clut`** — still deferred, on three measured items rather than on an architecture (see
  *Painting in colour*). The bare spellings `quantize` and `mint_clut` remain **unknown keys** on every
  table and refuse as such; the shipped quantize key is `source_paint`.

Run `export-art` before you paint: the scaffold it writes lists every cell it refuses **and why**, as a
commented block (the printed report gives only the counts). On this surface the refusals *are* most of the shape, so they are
written to teach rather than merely to omit.

#### One more thing the build now protects

A scenery repaint writes into the container's id-0 **page pixel stream**, which the page-block header
and its rect table point at. Both are now gated on every build, and the page map is **re-derived** from
the patched bytes and compared — not merely byte-checked — because a mis-seek there would re-aim the
whole map while the container still parsed, the length still matched and every palette still
re-derived. The fail-safe is proven non-vacuous against a deliberately perturbed rect table.

Every law, its measurement and its provenance live in the study record:
`studies/custom-summons/tier-w/W6b-SCENERY.md` (and `W6-TEXEL.md` for the creature lane).

### Where a depth comes from — the attribution channels (W6b-2, and CHANNEL A in W6b-3)

W6b-1 closed the section above with an honest asymmetry: **the codec never fails and the gate refuses
93% of the surface**, because 2,385 of 2,572 scenery cells have no model that samples them and the
container therefore states no depth. Rung **W6b-2** asked whether the container states it *somewhere
else*, and found two places. **246 of the 2,385 now carry a depth. 2,139 still do not**, and the
refusal now says which kind of "no" it means.

Rung **W6b-3** added a third place — and, more importantly, fixed a **reader** that had been dropping
part of the first one. The `so` record is a multi-part binding **array**; the old reader accepted only
its one-entry and zero-entry lengths, so 126 records and all 309 of their binding slots were invisible.
Reading them is a **safety** fix to the palette verdicts (see `acknowledge_shared`, above) and it is
unconditional. Their **depths** are a separate decision, and they DISCLOSE rather than license.

Everything below turns on one sentence about the hardware:

> **DEPTH is a property of the PAGE. READERSHIP is a property of the UVs.**
> A texture page is 64 halfwords × **256** lines; an addressable page-cell is 64 × **128**. So one
> page word names a **column of two stacked cells**, and a page's draw mode governs all 256 lines *for
> a given draw*. Collapsing the first two clauses is what produced W6b-1's lower-half blind spot;
> dropping the third would license a page drawn twice at two depths to be averaged into one, which is
> a hazard class, not a contradiction.

Every page you get back now carries **`depth_source`**, and the plan/report lines print it:

| `depth_source` | where the depth came from | posture |
|---|---|---|
| `so-uv` | a model whose stored UVs land in **this cell** declares it — W6b-1's rule, unchanged (187 cells) | editable, no key |
| `so-page` | **CHANNEL G**: no model samples this cell, but the container binds its **column**, so the depth is inherited from the page (57 cells) | **LICENSED** — no key |
| `so-array` | **CHANNEL A** (W6b-3): the same `so` record class read at its true length — the depth comes from an **entry of the column's multi-part binding array**, an entry no kit before W6b-3 could read (65 cells) | **DISCLOSED** — an acknowledgement *and* a matching `expect_bpp`, and **nothing about this channel is in-game** |
| `program` | **CHANNEL P**: the effect's own id-3 program *registers* this page at a constant depth (189 cells) | **DISCLOSED** — an edit needs an acknowledgement *and* a matching `expect_bpp`, **and even then it reaches only the 55 that are 15bpp** (see below) |
| `drawn` | **CHANNEL D**: the effect's draws read this page's bytes at one depth, on the screen or into its render target, measured offline, through a palette the container declares or as direct colour (1,602 page names in 329 effects) | **DISCLOSED** — an edit needs `acknowledge_drawn_depth` *and* a matching `expect_bpp`; `export-art --acknowledge-drawn-depth` hands out the PNG (see below) |

> **THE ONE COUNT THAT MOVED, AND IT MOVED THE STRICT WAY.** Channel A holds **veto** power and never
> emission power, so consulting it can only ever make the picture *less* certain. On the author-facing
> licensed default its two hazard classes withdraw **6 cells** that used to resolve: `so-uv` goes
> **187 → 183** and `so-page` **57 → 55**, and `depth-unknown` on that surface goes **2,298 → 2,290**
> because 8 more cells now refuse under a sharper name. **The census default is untouched** — 187 and
> 2,385, byte for byte, because a caller that declines to consult `so-array` is told nothing by it,
> refusals included. Decline channel A and every W6b-2 number comes back exactly.

#### THE EFFECTIVE COVER — where a model actually SAMPLES, not where its record BINDS

Every channel above answers *"at what depth are these bytes read?"*. There is a second question
underneath all of them — **which cell does a model actually sample?** — and until W6b-3 (iv) this kit
answered it with the cell the record BINDS, because that is all it could read.

The `so` record carries a **second array** (`P × {u16, u16}`) that the reader used to walk past. Four
log-only casts measured what it does: **`effective = stored + halfword`, on each axis independently,
LINEAR ADDITION** — pair position 0 displaces `u` (in texels, converted at the page's own depth) and
position 1 displaces `v` (in VRAM lines, depth-free). Measured on ef038 at 0.97, generalised on ef227
and ef446 with control gates PASS, and the operation settled by a value test on ef227 that excludes
OR, XOR, a flag reading and inertness. The model is named **`linear-add-v1`** wherever the kit stamps a
derivation. 151 of the corpus's 340 readers carry a non-zero pair; **68 of them carry a `v` term
only**, which moves the read into the *other stacked cell of the same column*.

**What it changes for you.** The kit keeps two answers and names both: the **bound** cover (what the
record states — unchanged, and what every writer-side derivation still uses) and the **effective**
cover (what the hardware reads — what the editable surface is now joined on). Pages carry
`readership = "bound" | "displaced"`, which is a separate field from `depth_source` on purpose.

- **45 cells in 26 containers now REFUSE as `displaced-readerless`** — every model the container binds
  to those bytes samples somewhere else. 41 of them carry no other export-blocking refusal. ⚠ These
  rows did not build before this rung either — the previous rung's second-array gate already refused
  every one of them. What is new is that the kit can now say *where the readers went*, and refuses at
  export instead of at build, so you learn it before you paint. 7 more cells (10 page names) refuse as
  `displaced-readership-substituted`, where a **disjoint
  foreign** set of models arrives instead — paint there and a *different* model shows it. Both are
  lifted by the same key those rows already needed,
  `acknowledge_second_array_displacement = true`, and `export-art --acknowledge-displacement` puts the
  refused cells back on the export lane — **but not, on 16 of the 55 names, the picture you had.** The
  ledger is the next bullet and it is not a footnote to this sentence.
- **⚠ THE KEY LIFTS THE REFUSAL, NOT THE GUARANTEE — and the ledger is measured, not promised.** Over
  all **55** page names the two classes cover (45 `displaced-readerless` + 10
  `displaced-readership-substituted`; that second class is 7 *cells*, one of which four writer slots
  upload), with the key said:

  | with the key you get | names | what happened |
  |---|---|---|
  | the **identical** picture | **39** | 34 of them move only `depth_source`, `so-uv` → `so-page`: the cell falls back to its **column's** depth at the **same** bit depth. This is the common case and it is why the fallback exists |
  | a **DIFFERENT** picture | **6** | **four flip 4 bpp → 8 bpp** — ef179 `cell.id9.s0.x768_y256`, ef227 `cell.s0.x512_y256`, ef498 `cell.id9.s0.x832_y256`, ef498 `cell.s0.x576_y256`: *the same 16,384 bytes handed back as a different picture*, half the texel width, indexed through a 256-entry key instead of a 16-entry one. Two more (ef226 `cell.s0.x512_y256`, ef424 `cell.s0.x448_y384`) keep their depth and change CLUT |
  | **nothing at all** | **10** | the refusal lifts and the cell falls straight through to `depth-unknown` (9) or `channel-g-dual-depth` (1) — the channel that has to speak next does not always have an answer either, and when it has two that is a hazard, not a vote |

  So acknowledging is not "give me my page back". If you ack a cell and the export comes out indexed
  against a 256-entry palette it was never keyed to, that is this table and not a bug: what you are
  handed is the *arriving* model's rendering or the *column's*, which is exactly the substitution the
  class names warn about. And on 10 of 55 names the key buys you nothing at all.
- **70 declared cells GAIN a reader they do not bind, 29 of them (30 page names) previously
  `depth-unknown`** — and that half needs no key at all, because the arriving model states its depth
  off its own `so` record. ⚠ **That is the honest limit of this rung, and it is an asymmetry, not a
  convenience.** Where the derivation takes readership *away* the kit refuses and you override it with
  a stated key; where it *hands* readership to a cell nothing binds, the page is licensed on the
  derivation alone with nothing to gate it — so if `linear-add-v1` does not hold on your container, a
  perfect repaint of a gained cell is **invisible in game with no error anywhere**, which is the same
  silent failure the loss half refuses to let you risk. The export scaffold says `GAINED` on every one
  of them; a cast is the only thing that closes it (ef407's did, on ef407). **You can decline this
  half:** export with `--readership bound` and the scaffold writes `readership = "bound"` into
  `[reskin]`. The kit then reads the cell each record *binds*, the reading from before the second array
  was adopted. A gained cell refuses again with its old reason, and the refusal says the default reading
  would have licensed it. Declining it also lifts the early refusal of the loss half: 54 of the 55
  cells whose every model the displacement moves away (47 of 52 on today's default, which also reads
  multi-part models) come back as pages, and the build stops an unacknowledged
  repaint there with the second-array gate instead (`acknowledge_second_array_displacement`). The
  reading lives in the spec. On `plan` / `build` / `verify` / `deploy`, `--readership` only checks the
  spec and refuses a mismatch, and art exported under one reading refuses to build under the other.
  `readership_gates.py` D1 checks that this is the earlier reading exactly: on the `single-part`
  reading, forcing every displacement to zero reproduces its pages and refusals on all 372 containers.
  **27 of those 30 hand back a paintable PNG:**
  21 straight out of
  `export-art`, and 6 more (all 15 bpp) via `export-art --art-lane direct15` — though all 6 sit in
  effects that read 15bpp from their render target, so their builds refuse (see RENDER TARGET, above).
  The other **3 hand back
  nothing in either lane** — all on ef038, all blocked by the pre-existing and correct
  `program-vram-write` refusal, which is an older and separate judgement about whether an edit survives
  the cast at all.

  The worked case is therefore **ef407**, not ef038. It declares both cells of column 704 and binds no
  reader to either, so every earlier kit handed you neither picture — while 20 of the 27 readers it
  attributed to `cell.s0.x640_y256` sample column 704 instead. You now get `cell.s0.x704_y256`
  (1 reader) and **`cell.s0.x704_y384` (20)** — the lower stacked cell, because the `v` term puts them
  there — and both of those pages really do export. ⚠ **But `cell.s0.x704_y384` is a scroll-blit
  destination** (`(704,384)` is rewritten from `(704,256)` every frame — see SCROLL-BLIT DESTINATION,
  above), so a repaint of it refuses at build. Paint `cell.s0.x704_y256` and expect the mark in the
  scrolling band. ⚠ **ef038 is that same derivation cell for cell and
  delivers no art at all:** it is a program-VRAM writer, so `cell.s0.x640_y256`, `cell.s0.x704_y256`
  and `cell.s0.x704_y384` are all refused `program-vram-write`, and `export-art --ef 38` writes none of
  them. Derivable is not deliverable.
- One VETO, `displaced-vs-page-depth`: a gained cell whose arriving model contradicts the column's own
  page depth. Two values is a hazard, not a vote — the kit states both and picks neither.

**Scope, and it is the containment.** There are now three channel sets: `CENSUS_CHANNELS` (frozen at
W6b-1), `LICENSED_CHANNELS` (frozen at the W6b-3 scope), and **`EDIT_CHANNELS`** — the licensed set
plus `so-displaced` (and, since the order measurement below, `so-part`, with `drawn` consulted) —
which is what `texel_page`, `export-art`, `build`, `scenery_texel_pages` and `scenery_lines` default
to. The edit set as this rung left it is kept under its own name, `DISPLACED_CHANNELS`, and every
count in this section was measured on it. Measured over all 372 containers, **the first two surfaces are
byte-identical before and after this rung**: 0 moved pages, 0 moved cells, 0 moved refusal classes,
0 moved bytes. One deliberate exception, stated so a literal diff does not read as a surprise: the
55 `second-array-mover` records on the licensed surface carry a **rewritten reason string**, because
the caveat they quote was rewritten when the mechanism generalised. No page, cell, class or emitted
byte moves with it, and `u1_gates` U6 pins the retired wording as ABSENT so a silent revert fails
loud.

**And the reach is stated, not implied.** When this rung shipped, a `P >= 2` record's array entry
order was unmeasured, so `Binding.mover` refused to answer there and 142 multi-part slots carried a
pair nothing modelled. The order has since been measured and the edit surface models 131 of those 142
(*The order of a multi-part record's array*, below); the other 11 sit in records no cast draws. The
effective cover is still a **lower bound** on readership, which is why every refusal in this class
says *"no reader this kit can attribute samples here"* and never *"nothing reads it"*. Deriving that a model
samples a cell makes it DERIVABLE, never proven visible: BINDING-IS-NOT-A-DRAW still holds.

**CHANNEL G LICENSES.** It is not new evidence — it is the *same* `so` record the lane already ships
on, read at the granularity the hardware actually uses. Calling that an inference would mean the kit's
existing depth source has been an inference all along. 55 of its 57 cells are the lower half of a tall
rect and are addressable **only** through the per-cell map, which is exactly the blind spot the map was
built for. They flow through every other gate unchanged: **56 clear every refusal and one refuses on a
program-VRAM write** like any other cell would — and of those 56, **49 are hazard-clean and 7 carry the
class-C multi-palette disclosure**, because their *column* is bound with two or three different CLUT
keys. That last split matters more than it looks: class-C evidence is taken at the **same granularity as
the depth**, so a readerless cell's alternate renderings come from the column's binders. Read off
*readers* — which a readerless cell has none of — the predicate would be false by construction and those
7 cells would ship one of two or three renderings with no disclosure and no `.as-` PNG.

**CHANNEL P DISCLOSES.** A constant page word folded out of the container's own program *is* the
machine declaring how those bytes will be read — and it is a **REGISTRATION, not a draw**. W6b-1 minted
`BINDING-IS-NOT-A-DRAW` at the cost of two negative playtests; W6b-2's own written upgrade path was
*"channel P earns a licence when a cast proves a program-derived depth on screen"*, and **that trigger
fired once and failed.** The refusal now carries the result:

> **REGISTRATION-IS-NOT-A-DRAW, CONFIRMED IN-GAME.** ef251 (Madeen) column x512, program-registered
> tpage 312 = 15bpp, was cast with solid white `0x7FFF` words — flat white would have meant a 15bpp
> read — and drew a 4-cycle "bumper strip" of fine ridged micro-stripes: a **4bpp** read.

and its general form, from the ef446 ladder the same day:

> **THE DEPTH COROLLARY.** A stated depth is a **binding-side** fact, not a draw fact. On ef446 the
> `so` record's 15bpp bound its own (evidently undrawn) model while the surface that draws the nucleus
> read the *same bytes* at 8bpp under a warm CLUT. **The draw can read the bytes at another depth than
> anything that binds them.**

So a channel-P cell is refused by default, and its refusal *names the depth it is refusing to use*.

**CHANNEL A DISCLOSES — and A IS FOR ARRAY, NOT ARCHIVE.** The rung that found this channel went
looking for models hiding inside id-2 **archive** sub-files, and that premise was falsified: the
census walker already descends into every sub-file id. The real blindness was in the **record
reader**. An `so` record is `8 + 8P` bytes carrying a **P-entry binding array** — `P` runs 0 to 7 in
the corpus — and the kit probed only `P ∈ {0, 1}`, returning `None` for anything longer. So 126
records and all 309 of their slots were invisible, and the channel's honest name is the one the bytes
support: **a record-length channel**, not an id-2 one (the 126 split id-2 61 / id-6 53 / id-3 12, so
the archive framing would have been wrong on 65 of them and would have cost 52% of the reach).

Like channel G, this is **not new evidence** — it is the *same record class the lane already ships
on*, read at its true length. Unlike channel G it gets **no licence**, and the difference is argued
rather than asserted. What licensed G was three things together: it reads the record the kit already
reads, its calibration had **informative rows** (16/18 — `W6b2-ATTRIBUTION.md`'s measurement, not
re-run here), and **a cast held**. Channel A has the first and neither of the others:

> **NOTHING ABOUT CHANNEL A IS IN-GAME.** The ghost-layer prediction it was recruited to explain
> scored **0 hits, 4 misses and 2 vacuous passes** over six named cells. Its agreement with the census
> (17 of 21 = 81%) is indistinguishable from the corpus's own column-homogeneity base rate (78.5%), so
> that statistic is not a calibration. `BINDING-IS-NOT-A-DRAW` and `THE DEPTH COROLLARY` apply in full.

Its surface is **65 cells** — depth-unknown cells whose column the multi-part reading names
unanimously — and the honest hazard split behind that number is **26 clean + 34 class-C + 7 on a
program-VRAM write** (2 cells carry two of those, so the three account for 65 once the overlap is
counted once). All 65 come out of the 861 covered-but-uncovered cells; the 1,278 cells behind the
structural wall gain **zero**, and that zero is an identity, not a measurement.

★ **And one clause of the record's own spec was unmeasured when this channel shipped, so the channel
spends only the other one.** *"selected by the primitive's `part` byte"* states an **arity** and an
**order**. The arity is corroborated twice from outside the record's own header (the part-byte range
test: 0 of 502 records has `max(part) >= P`, and a stride-8 reading over-runs on 126 of 126; the
CLUT-arity test: 264/264 against a 16.2% random floor and a 53.3% ambient). The order was not: a
static fit scored identity 63.3% / reversed 56.0% / random permutations 59.4%, about 0.9σ above
chance. It has since been measured (next section). **Channel A still treats `parts` as a SET**: it
reads the array at page granularity, a reason string names a record offset and a slot index as
*identification*, and the depth it states does not depend on which entry came first. A sharper reading of the lower halves (five of
the 65 are **directly sampled** rather than inherited, and a four-cell cast shortlist follows from it)
is **withheld for exactly that reason** and stays in the study record. An error running into false
modesty is a defect; shipping a correction on unmeasured evidence would be a worse one.

#### The order of a multi-part record's array: measured, and spent on the edit surface

A multi-part `so` record names several `(tpage, CLUT)` entries, and each face of its model carries a
part byte. **A face whose part byte is *k* is drawn with entry *k*, and takes second pair *k*.** That
was measured on 2026-11-29 by asking the effect plugin directly, offline: every entry was given a
marker CLUT word of its own, then every part byte of a model was forced to one value and the emitted
primitives were read back. On 117 of the corpus's 126 multi-part records, 286 of 287 entries read
identity and none read any other order; the shipped part bytes agree; and the archived in-game probe
logs hold it on three effects (ef424, ef179, ef226). The record is
`studies/custom-summons/tier-w/SO-ORDER.md`.

**What the kit does with it, and where.** On the default edit surface (and only there) a multi-part
record's model is a reader, one reader per entry: the faces whose part byte is *k*, on entry *k*'s
page and palette, moved by second pair *k*. This is the `so-part` channel of `EDIT_CHANNELS`. The
`bound` reading (`readership = "bound"`) declines it along with the displacement, and the census and
licensed surfaces cannot see it.

**You can decline it on its own.** `readership = "single-part"` (or `export-art --readership
single-part`) is the default surface without these readers: the edit surface exactly as it was before
this change. A cell only a multi-part model reads refuses there with the reason it had before, and the
refusal says the default reading would have licensed it. Use it when you want the surface the casts on
record were made on, or to keep building a spec written before 2026-11-29 (below).

**What moves for an author.** 90 cells in 24 effects, all on the default edit surface:

- 78 cells that refused (71 `depth-unknown`, 7 `displaced-readerless`) are now pages: 59 + 7 at 8bpp,
  7 at 4bpp, 5 at 15bpp.
- 7 more are pages with a refusal still beside them (5 `program-vram-write`, 2
  `same-bytes-two-depths`), so they are listed and not handed out.
- 5 change the refusal they carry.
- A page that already had a reader keeps its depth and its palette, and may list more readers (47 do).
  Two pages that had no reader and were keyed by their column, ef261 and ef438 `cell.s0.x448_y384`,
  now take the palette of the faces that sample them; art exported for those two before this change
  is refused at build rather than built in the old palette.

A page read through a multi-part record says so in its disclosures (`MULTI-PART READER(S)`), and the
reader is named with its entry (`GEOM 0x2f9bc entry 0`).

**A spec written before this change may ask for more than it did.** The new readers are held to the
same rules as the old ones. If a multi-part model's picture reaches your cell and three others, the
build now tells you so and asks you to name all four (the name-every-column gate), where before it
knew of no such model and built. Two ways on: add the rows it names, or put `readership =
"single-part"` in `[reskin]` and the spec builds as it did. Art exported before this change carries
the old surface in its manifest, and a spec that states `single-part` accepts it as it is.

**The new pages against what the effect draws.** The kit also holds a census of every draw of every
effect, run offline. Of the 85 new pages, 69 are read by the effect's draws at the page's own depth
and no other. 8 are read at their own depth and at a second one; an edit to those is refused without
`acknowledge_drawn_conflict`, as it is for any page drawn at two depths. None is read only at another
depth. 8 are read by no draw in any cast tried, so a repaint of one of those may never be seen.

**The limits, which are the measurement's.**

- **Only where it was measured.** The kit carries the list of the 117 records the measurement drew.
  Nine multi-part records are never drawn by any cast tried, and are readers of nothing; so is any
  record of an effect the kit was not told the id of.
- **The plugin's table holds six entries.** One record (ef130) has a seventh; faces with part byte 6
  draw with none of the record's entries, so that entry is no reader. It is no binding either, on any
  reading: the palette only it names reads `SHARED-UNKNOWN` (see `acknowledge_shared`, above).
- **One model applies no u half.** On three records (one model in ef094, ef154, ef237) the second
  pair's v half is applied and its u half is not. Their stock u half is 0, so nothing moves.
- **A binding is still not a draw.** The order says which bytes a face is submitted with. A page it
  hands out is licensed on that evidence alone, like every other `so-uv` page; whether a pixel of it
  reaches the screen is the draw census's question (`acknowledge_drawn_depth`, *Channel D*).
- **One of these pictures has been cast; the rest have not.** Leviathan's sky dome (ef179: one
  picture over four of the 85 new pages) was repainted in bands through this licence and cast in game
  on 2026-11-29. The dome showed the bands from edge to edge, in the two colours its palette
  predicts, and the game's own draw log read all four pages at the depth and palette the kit states.
  The other 81 pages have not been painted and looked at.

#### `acknowledge_program_derived_depth` — and why it is useless alone

| key | when | what it does |
|---|---|---|
| `acknowledge_program_derived_depth` | *conditional* | required (`= true`, a **literal boolean** — a truthy string refuses rather than arms) to edit a cell whose depth came from CHANNEL P. **It must be paired with a matching `expect_bpp`; on its own it FAILS BY NAME.** |

```toml
[[reskin.texel]]
name        = "cell.s0.x448_y256"
source      = "cell.s0.x448_y256.png"
acknowledge_program_derived_depth = true   # "I have read what happened the one time this was cast"
expect_bpp  = 15                           # ...and here is the number the kit checks that against
```

Five ways it refuses, each by name:

- **no acknowledgement** → the cell does not resolve at all, and the reason names the key, the derived
  depth, its call-site count and the in-game refutation;
- **the acknowledgement with no `expect_bpp`** → refused: the ack is *your judgement*, `expect_bpp` is
  the number the kit checks it against, and a judgement with nothing to check is not a guard;
- **a `expect_bpp` that does not match the derivation** → refused, naming which channel it argues with;
- **a cell the program registers at TWO depths** → refused *even with* a correct-looking ack. Unanimity
  is the verdict rule; two values is a hazard, not a vote, and **no key lifts a hazard** — there is no
  single value for a judgement to be about. 22 cells in 10 containers are in that class;
- **★ a cell whose derived depth is INDEXED (4 or 8 bpp)** → refused as `program-depth-no-palette`
  *whatever* you acknowledge, and this is the one that hits the most cells. **Channel P states a DEPTH
  and names no CLUT**; no `so` record names one either, because no `so` reader samples the cell at all —
  that is the premise of the whole channel. An index array with no key cannot be rendered, and picking
  one of the container's own would be the kit *choosing* a rendering. The ack admits a **depth**; what
  is missing here is a **key**, so no combination of keywords reaches it.

> **THE ACK'S REAL SURFACE, since the four conditions above are necessary and not sufficient.** Of
> channel P's 189 cells, **134 are indexed and not one of them renders** (102 reach the refusal above;
> the other 32 refuse earlier on a program-VRAM verdict). The acknowledgement's live surface is the
> **55 that are 15bpp direct colour** — which index no palette by definition — and **43 of those clear
> every other gate**. The disclosure says so per cell: an indexed channel-P cell's refusal states that
> the ack cannot reach it instead of offering a remedy that does not exist.

**The author carries the judgement; the kit carries the check.** This is `expect_bpp`'s own law, and
W6b-2 does not soften it: the kit still declines to *choose* a depth anywhere, including here.

#### `acknowledge_drawn_depth` — paint a page the effect's draws give a depth to

Most scenery pages have no depth the kit can read from the container (`depth-unknown`). The offline
run measures one: it plays every effect headless, draws every frame, and books every fragment that
samples a page's bytes, on the screen and into the render target, with the depth and the palette (CLUT)
the drawing primitive reads them through. It follows the bytes, not the cell: a read is charged to the
page whose bytes it sampled, wherever in video memory the effect has copied them. That is CHANNEL D.

```toml
[[reskin.texel]]
name        = "cell.s0.x448_y256"
source      = "cell.s0.x448_y256.png"
acknowledge_drawn_depth = true   # "the effect's draws read this page at this depth, and so does my cast"
expect_bpp  = 8                  # ...and here is the number the kit checks against the measurement
```

- Without the key the page refuses `depth-unknown`, and the refusal states the measured depth, the
  palette and the key to say.
- With the key and no `expect_bpp` it refuses, and with an `expect_bpp` that does not match it refuses
  naming CHANNEL D.
- A page any draw reads at **two** depths stays refused whatever you say: the same bytes are two
  pictures. A depth counts even where every texel it read happens to be clear, because a repaint is what
  makes them visible.
- A page read only at 15bpp is handed out as direct colour, with no palette.
- `export-art --acknowledge-drawn-depth` writes the PNG in the draws' own palette (the lowest-addressed
  one, with the others as read-only alternates). The scaffold carries each such page as a commented
  block with the key and the depth already filled in, so the first build is still a no-op.
- A cell the displacement calls readerless can still be drawn. Its refusal says so, and
  `acknowledge_second_array_displacement` (with this key, where the column gives no depth) hands it back.
- It began as the render-target remedy (the cells a target is drawn from, see RENDER TARGET), and that
  remedy still names 14 of its 22 refusals' feeders as paintable.

**What it cannot see.** The run is the offline stage, not a battle: no battle camera, the actors at the
origin, Battle Speed < 3, and the effect cast by a player (cast by an enemy the same effect runs about
9 frames sooner and reads the same cells, so a frame number in a message is a player's cast). A draw on
a frame the stage never reached, or one a real battle's camera would change, is invisible to it, which
is why it needs your word.

**The dice.** An effect rolls its own random numbers, and which palette a particle is drawn through
depends on the roll; on a few pages, so does whether the page is drawn at all. The offline run plays
every effect under four rolls, and under sixteen where a read differed between those four (15 effects),
and keeps a read if any roll made it. Where a read was not on every roll the message says so ("on 15 of
the census's 16 rolls"). A depth seen on one roll counts in full, so a page can refuse over a read most
casts will not make; that is the safe direction, and the keys above still lift it. The rolls are a
sample, not every cast: a cast can make a draw no roll here made.

Offline, a page only the screen's draws
give a depth to (ef383 `cell.s0.x448_y256`), painted this way, changes all 36 of the frames it is drawn
on; ef150's largest target feeder changes 40 of 92, only through the target.

#### `acknowledge_drawn_conflict` — a page the draws read at another depth

The same measurement checks the pages the kit already hands out. On 78 of them the effect's draws read
the page's bytes at a depth other than the one the container's `so` record (or its column's binding)
gives it, or at that depth and another. An edit there is painted at one depth and drawn at another, so
it reaches the screen as a second picture of the same bytes. The build refuses it by name, with the
measurement:

- the scaffold marks the row (`DRAWN AT ANOTHER DEPTH`) and writes `acknowledge_drawn_conflict = false`;
- `= true` lifts it, if you judge your cast reads the bytes at the page's own depth. The page keeps its
  depth; the key admits no other;
- an edit that changes no texel builds, so the scaffold's first build is still a no-op;
- a 15bpp page whose own bytes feed the render target is the RENDER TARGET refusal's to state, not this one's.

#### `acknowledge_array_derived_depth` — and what it cannot buy you

| key | when | what it does |
|---|---|---|
| `acknowledge_array_derived_depth` | *conditional* | required (`= true`, a **literal boolean** — a truthy string refuses rather than arms) to edit a cell whose depth came from CHANNEL A. **It must be paired with a matching `expect_bpp`; on its own it FAILS BY NAME.** |

```toml
[[reskin.texel]]
name        = "cell.s0.x448_y384"
source      = "cell.s0.x448_y384.png"
acknowledge_array_derived_depth = true   # "I have read that this channel has never been on screen"
expect_bpp  = 8                          # ...and here is the number the kit checks that against
```

Six ways it refuses, each by name:

- **no acknowledgement** → the cell does not resolve at all, and the reason names the key, the derived
  depth, the record offset and slot it came off (as *identification*), and the order clause;
- **the acknowledgement with no `expect_bpp`** → refused: the ack is *your judgement*, `expect_bpp` is
  the number the kit checks it against, and a judgement with nothing to check is not a guard;
- **an `expect_bpp` that does not match the derivation** → refused, naming CHANNEL A as the channel it
  argues with;
- **`= "true"` as a string** → refused, not armed — the literal-boolean law, shared with channel P;
- **a cell on an `array-dual-depth` column** → refused *even with* a correct-looking ack. There is no
  single value for a judgement to be about, and **no acknowledgement lifts a hazard**;
- **a cell on the `array-vs-column-depth` column** → refused likewise, and this one **takes away a page
  the lane used to hand back**.

> ⚠ **THE ACK'S REAL SURFACE, and the sentence that has to ride with it.** Channel A discloses **65**
> cells: **26 are clean**, **34 sit on a column bound with 2–4 distinct CLUT words** (class C — a
> disclosure with an alternate PNG per key, not a refusal), and **7 land on a program-VRAM write**.
> The key admits a **fact about a binding**, and this channel's fact has never been checked against a
> screen: **0 hits, 4 misses, 2 vacuous passes**. Nothing in the residue arithmetic moves either —
> channel A is **consulted, not adopted**, so W6b-2's `246 / 1,278 / 861` split still describes the
> shipped surface exactly, and channel A's own "if it were adopted, 2,139 → 2,074" line is printed as a
> **second line that is never reconciled with the first**.
>
> **AND THE ORDER CLAUSE.** The array's arity is measured twice; its *order* is measured by nothing.
> `expect_bpp` is safe under that gap because a slot's page and that slot's own depth travel together,
> index-free — but no `.png` you paint, and no verdict the kit prints, may assume entry *k* belongs to
> part *k*. A permutation-invariance gate re-runs the whole shipped path with each record's entries
> shuffled and asserts every verdict-bearing output is bit-identical, so this is proven un-consumed
> rather than merely un-grepped.

#### Six more refusals, by name, and what each is worth

- **PROGRAM-DEPTH-NO-PALETTE** — the largest of the four: an indexed channel-P cell with no key, the
  class described above. It has its **own** wording rather than reusing `no-declared-clut`, whose text
  quotes *"the reader's `so` record"* — a record that by the channel's own premise does not exist. A
  reason may never drift from the predicate that produced it.
- **PROGRAM-DUAL-DEPTH** — 22 cells in 10 containers the program names at two depths. The `so` census
  could not see this class at all, because the program is the only channel that speaks there.
- **CHANNEL-G-DUAL-DEPTH** — 8 cells whose *column* is bound at two depths. Derived live from the
  container on every call rather than cached, because these were named in no recon dossier: a tool that
  built its refusal list from the attribution sweep alone would have shipped all 8 unlisted.
- **SPILL-vs-OWN-PAGE** — 2 cells where every reader binds the *neighbouring* page at one depth while
  this cell's own page is named at another. **Both predicates are true of the same bytes**; the build
  prints both and picks neither. Stated plainly: this class **protects nothing new** — both cells
  already refuse through the name-every-column gate — and it exists to carry the *reason*. Silently
  picking one of the two numbers would have manufactured a certainty nobody measured.
- **ARRAY-DUAL-DEPTH** *(W6b-3)* — **12 cells over 6 columns** whose column the multi-part records name
  at two different depths. Derived live from the container like the channel-G class above, never tabled.
  The 12 split **8 + 4** on an exact predicate — *is the column's INCUMBENT depth set empty?* — and the
  split is printed because it is informative, but the **treatment is uniform: all 12 refuse.** The 8
  were refusing as `depth-unknown` anyway, so naming them costs nothing; **the other 4 sit on columns
  `so-uv` or `so-page` does serve, and on a path that consults `so-array` this refusal takes that page
  away.** That is deliberate. Channel A holds **veto** power and never emission power: where it can
  only make the picture less certain it is allowed to, where it could only make it *more* certain it is
  not. The softer treatment — state the hazard alongside and keep the page — was considered and **not
  shipped**, because loosening later is cheap and tightening after shipping is not.
- **ARRAY-vs-COLUMN-DEPTH** *(W6b-3)* — **2 cells, one column, and ★ it withdraws a page: the rung's
  one deliberate permissiveness regression.** The column carries a unanimous depth from the records the
  kit has always read (channel G, which it **licenses**) and a unanimous, *different* depth from an
  entry of a multi-part record's array — the same record class, read at its true length, on texels whose
  UV covers overlap. **A licence contradicted by its own instrument is void for that column.** These two
  cells resolved to an editable picture before W6b-3 and do not now; keeping the incumbent number would
  have manufactured a certainty neither predicate supports. It is the only column in the corpus
  satisfying the predicate, and the addressability cost is gated by a counterfactual rather than
  asserted: **−6 cells on the licensed path (these 2 plus `array-dual`'s 4), 0 on the census path.**

#### And what the depth-unknown refusal says now

It no longer says the container is silent, because for most of the residue that was **false**:

- **189** cells name their program-derived depth and its call-site count (with the refutation above);
- **334** more carry a **CHANNEL H narrowing** — the container's own `nClut4`/`nClut8` arity. `hint = 4`
  means *"this container ships no 8-entry-per-byte CLUT, so this page is 4bpp **or** 15bpp"*. It is a
  narrowing, **not a depth**, it licenses no decode, and it breaks **0 of the 30** dual-depth ties — a
  clean negative, recorded so nobody re-tries it;
- and every one of them ends with **the residue split**: of 2,385, **246 gain a depth** and **2,139 keep
  refusing — 1,278 of them inside the 222 containers that declare no model at all** (their programs
  register nothing and structurally never could) and **861** in model-bearing containers the lever does
  not cover. `246 + 1,278 + 861 = 2,385`, and the kit asserts that closure rather than quoting it.

> **TWO POPULATIONS, AND THE KIT PRINTS BOTH.** The number the derivation actually refuses under the
> name `depth-unknown` on the edit surface is **2,298** — the 2,385 less channel G's 57 and less the 30
> cells that now refuse under their own dual-depth names. The **2,139** above is the record's
> *attribution residue*: cells with no depth on **any** channel, i.e. those 2,298 less the 189 channel P
> discloses, plus the 30 dual-depth cells, which sit **inside** the residue as a subset and are never an
> addend. Adding the flat list up double-counts them, so the string says which is which.
>
> ⚠ **BOTH NUMBERS ARE W6b-2-SCOPED, AND THE STRING NOW SAYS SO.** They describe the edit surface with
> `so-array` **not** consulted. Consult channel A and its two hazard classes withdraw 6 cells (2 on the
> `array-vs-column` column, 4 whose columns `so-uv`/`so-page` served) and rename 8 more out of
> `depth-unknown`, so that count reads **2,290**. The 2,298 is not restated as 2,290, because a channel
> a caller declines to consult must not appear to have spoken: the scope is stated instead.

`scenery_surface()` still defaults to the census channel set, and on that default the refusal strings
are W6b-1's **byte for byte** — a channel a caller declined to consult must not appear to have spoken,
and a residue split is a W6b-2 measurement. That containment is what makes W6b-3 a **contained** change
too: on the census default nothing at all moved (187 cells read, 2,385 depth-unknown, every hazard count
identical), and the only movement on the licensed default is the −6 the paragraph above names.

> **THE CEILING IS STRUCTURAL, NOT STATISTICAL.** Do not read "10% of the dark surface was recovered"
> as a rate that can be pushed. The program idiom registers a texture *onto a model*; 222 containers
> have no model, make zero such calls, and hold 1,278 of the unknown cells. That projection goes
> through a wall.

#### Three views, kept apart

`reskin.attribution` answers **readership** (which model samples which halfwords) and
`reskin.page_depth_view` answers **depth** (what mode the whole 256-line page is read in). They are
separate entry points on purpose and are never merged: measured against the census they agree on
138/140 rows overall and **16/18 on the informative ones**, and *both* rows that could have falsified
the page predicate did — they are the spill-vs-own-page class above, flagged rather than reconciled.

★ **The third view is the WITNESS PARTITION, and it is what kept W6b-3 from moving anything by
accident.** A binding slot's witness class is a property of the **record** it came out of, not of the
slot: a record with `P <= 1` is one the old reader already accepted (**INCUMBENT**), and a record with
`P >= 2` was returned as `None` in its entirety, so the record, slot 0 *and* every later slot are all
**NOVEL** together. Measured: filtering the fixed reader to the incumbent class reproduces the pre-W6b-3
population **exactly — 340/340 bindings and 376/376 accepted records, tuple for tuple, 0 of 372
containers differing**. So "the census and channel G did not move" is a statement about their **input**,
not a claim about their output.

Which view each entry point asks for is a decision, spelled at every call site:

- `attribution()` answers the **true** population by default. Its old answer was not a scope choice, it
  was a defect, and a default chosen to preserve a defect so that counts do not move is the guard-rail
  defeated by construction.
- `page_depth_view()` (channel G) and `repaint.bound_models` (the census) **say INCUMBENT explicitly**,
  each with a comment naming what it protects — these two are the paths that LICENSE, and widening them
  would have handed channel A channel G's authority silently.
- `array_depth_view()` is channel A: `page_depth_view`'s **novel half**, a wrapper on the same
  derivation rather than a second scanner, so the two channels are separately *nameable* without being
  separately *derived*.

`scenery_surface()` defaults to the **census** channel set (`so-uv` only), so W6b-1's published counts
are byte-for-byte what they were; `scenery_texel_pages()`, `texel_page()`, `export-art` and `build` —
everything an author actually touches — default to the **licensed** set, which since W6b-3 also carries
`so-array`. A channel a caller declines to consult is not merely un-adopted: its refusals are not stated
either, because a verdict from an instrument you declined to run is a verdict you cannot check.

The channel-P table is the one **cached measurement** in the lane (recovering it is a const-folding
walk over 385 program images, which no build can afford to re-run), so it is **re-derivation-pinned**:
`studies/custom-summons/tier-w/w6b2i_gates.py` re-rolls it from the recon artifacts and asserts
equality cell for cell, exactly as the program-VRAM lists already are. Channels G, H, the spill class
and **channel A** are all derived **live** — channel A costs strictly less than channel G, which was
already live, because it is the same `scan_geom` pass over the same records and differs only in which
slots it keeps.

W6b-3 also repaired a house-law defect it found in that module rather than leaving it for the round
that would have been bitten by it: `GAIN_SO_PAGE`, `CHANNEL_G_DUAL_CELLS` and `REFUSED_AMBIGUOUS` were
guarded only by an assert built from *the same constants*, which is self-consistent and therefore
structurally incapable of noticing that one of them had gone wrong. They — and `GAIN_ARRAY` and every
new channel-A count — are now **re-rolled from the 372 containers through the shipped derivation** and
asserted equal. *A constant nobody re-checks is a claim.* The full records, with every number
re-measured, are `studies/custom-summons/tier-w/W6b2-ATTRIBUTION.md` and `W6b3-ARCHIVE.md` (with the
moved pins itemised in `W6B3I-PIN-DELTA.md`).

## Reframe a stock summon's camera in place — `summon-rescore`

A summon's camera is not reached from the effect's own program: it is played by the container's
sequence stream, which names a camera sub-file inside an id-2 archive — the **same block format**
the battle engine's `camera_codec` already round-trips, byte-for-byte, across all 372 stock
containers. `summon-rescore` reads a stock summon out of your install, applies a declarative delta
in the read-out's own vocabulary (shot / chunk / sub-file / sequence / local frame / pose / focal
distance), and splices the re-serialised block back at the **same length** — nothing else in the
container moves.

```
ff9mapkit summon-rescore read     --ef 211            # the full shot READ-OUT, every keyframe in human terms
ff9mapkit summon-rescore scaffold --ef 211            # read the install, EMIT a shot-table toml
ff9mapkit summon-rescore plan     phoenix_rescore.toml # resolve every edit, print the delta, no write
ff9mapkit summon-rescore build    phoenix_rescore.toml # stage the container + scripts locally
ff9mapkit summon-rescore verify   phoenix_rescore.toml # re-check what's staged, as bytes
ff9mapkit summon-rescore deploy   phoenix_rescore.toml # write the override straight into a mod folder
ff9mapkit summon-rescore revert   phoenix_rescore.toml # undo exactly what deploy wrote
```

### The three hard constraints (each enforced at the call site, not just stated)

1. **Durations are never touched.** A camera's keyframe timing and the effect program's own phase
   thresholds are two clocks the original author kept aligned by construction — a content rescore
   moves neither. Any `duration` key (`focal.duration`, `camera_move.duration`,
   `target_move.duration`) is refused outright. A duration is the length of one interpolation, not
   a position on the timeline, and no kit verb changes one. To make a phase of the cinematic longer
   or shorter there is [`summon-retime`](#retime-a-stock-summon-in-place--summon-retime), which
   moves the phase's end and every keyframe after it and leaves durations alone too. The refusal
   says so, and the same edit builds with the duration left out.
2. **The container's byte length never changes.** A camera sub-file's length is fixed by the next
   id-2 directory entry, and the slack is 0–2 bytes corpus-wide — so the rescored block must
   re-serialise to *exactly* the stock length, or the build refuses rather than risk shifting the
   directory.
3. **A Code's `frame` word's undecoded high bits survive**, because this lane never writes one at
   all — the strongest form of preserving marks nobody has decoded yet.

### The spec schema

`[rescore]` (one per spec):

| key | required | meaning |
|---|---|---|
| `effect` | **yes** | the stock `SpecialEffect` id to reframe. |
| `label` | no | a human tag, no engine meaning. Defaults to `ef###`. |
| `expect_sha256` | no | sha256 of the pristine stock container this edit was derived against. Unlike the reskin lane, this is a **warn-not-refuse** guard: an effect with no registered hash and no `expect_sha256` builds anyway, reported as "UNGUARDED" rather than blocked — matching the deploy engine's existing posture toward an unrecognised donor. Set it (or let `scaffold` set it) whenever you want drift caught rather than warned about. |
| `acknowledge_dynamic_ops` | *conditional* | required (`= true`) before the build proceeds on a container carrying a `PLAY_CAMERA arg2=3` op — see THE DYNAMIC-OP DISCLOSURE, below. A stale `= true` on a container with **zero** dynamic ops also refuses (a spec copied from another effect). |
| `orthogonality` | no | a `[rescore.orthogonality]` sub-table, below: the reskin this camera edit is proven disjoint from, or built onto. |

`[rescore.orthogonality]` (optional):

| key | required | meaning |
|---|---|---|
| `reskin` | no | the path of a `[reskin]` spec **of the same effect**, relative to this spec file. Named alone it is a proof: the reskin is rebuilt from the same stock bytes and its changed bytes are held disjoint from the camera's. |
| `compose` | no, default `false` | `true` (a literal boolean) splices the camera edit onto the named reskin's own rebuild instead of onto stock, so `summon-rescore` builds and deploys **one container** carrying both. `expect_sha256` stays the stock hash. See [One container, both verbs](#one-container-both-verbs), below. |

`[[edit]]` (repeatable — one row per keyframe you touch):

| key | required | meaning |
|---|---|---|
| `shot` | *one of `shot` / `chunk`+`subfile`* | the shot LETTER from the read-out (`A`, `B`, …). |
| `chunk` / `subfile` | *one of `shot` / `chunk`+`subfile`* | the (chunk, id-2 sub-file) pair the shot resolves to. When both a letter and a pair are given, they're cross-checked — a mismatch means the read-out this spec was written against is not the effect in front of you. |
| `sequence` | no, default `0` | which of the block's declared tracks to edit (see THE THREE-SEQUENCE TRAP, below). |
| `all_sequences` | no | `true` fans the identical delta across every declared track — the short way to edit all of them when they differ. It needs a keyframe at that `frame` in every track. Where the tracks have their keyframes at different frames (Fenrir's do), write one `[[edit]]` per track instead, each with its own `sequence`, a `frame` that track has, and a value that keyframe carries. |
| `frame` | **yes** | the keyframe's LOCAL frame number, exactly as the read-out prints it. |
| `occurrence` | no, default `0` | which repeat of that frame number, on a block that reuses one (a placement and the move it starts often share a frame). |
| `camera` / `target` | no | the 6-byte pose sub-tables: `code` / `flags` / `pitch` / `orientation` / `roll` / `distance`. |
| `focal` | no | the 4-byte focal sub-table: `distance` — **H, the projection distance** — is the one camera value an in-game capture can observe directly, so it's the calibrated half of any reframe; `flags` is the other editable field. `duration` is refused. |
| `camera_move` / `target_move` | no | the 4-byte movement sub-tables: `type` / `unknown`. `duration` is refused. |

### Refusals

| trigger | satisfied by | why (the law) |
|---|---|---|
| any `duration` key on any of the three movement/focal sub-tables | *nothing — refused outright* | the two-clocks law: a camera reframe that also drifts a duration desyncs the cut from the program's phase beat. |
| the rescored block re-serialises to a different length | *nothing — refused outright* | the id-2 directory's slack is 0–2 bytes; only a same-length splice is legal here. |
| a block's alternates genuinely differ and only one track was edited | one `[[edit]]` per track, each naming a frame that track has and a value that keyframe carries, or `all_sequences = true` where every track has a keyframe at that frame (the refusal lists each track's frames and their values) | THE THREE-SEQUENCE TRAP: the runtime selector may pick an alternate you never touched, and the cast looks completely unchanged. |
| no `acknowledge_dynamic_ops`, and the container runs a `PLAY_CAMERA arg2=3` op | `acknowledge_dynamic_ops = true` | THE DYNAMIC-OP DISCLOSURE, below. |
| `acknowledge_dynamic_ops = true`, but the container runs zero such ops | remove the key | a stale acknowledgement copied from another effect states a risk this container does not carry. |
| `[rescore.orthogonality]` names a reskin that is missing, targets another effect, does not build, fails its own self-check, or changes a camera block | fix the reskin spec, or remove the key | a camera edit is never built onto a base the kit had to guess at. Each case is named; see [One container, both verbs](#one-container-both-verbs). |
| `compose = true` with no `reskin`, or a `compose` that is not `true`/`false` | name the reskin; write a boolean | which bytes the edit is spliced into is stated, never inferred. |
| a `build`/`deploy` destination inside a checkout, a mod-asset tree, or (without an explicit allow) the game install | *never — no `--force`* | the same local-only provenance guard every summon verb enforces. |
| `deploy` into a mod folder that already has a `ModFileList.txt` | *never — and this verb never creates one either* | THE SILENT-FALLBACK LAW (see the reskin section, above — shared verbatim). |

### THE DYNAMIC-OP DISCLOSURE

`PLAY_CAMERA` with `arg2 == 3` chooses its block from a table keyed by the **battle field at
runtime** — a table that is not merely undecoded, it is *absent from the container entirely*. So
from these bytes alone nothing can say whether the (chunk, sub-file) pair you're editing is *also*
the target of a lookup under some other battle condition, or which other blocks that lookup might
reach instead. Corpus-wide this is the common case, not the exception: **324 of 372 stock effects**
carry at least one such op. That is why `acknowledge_dynamic_ops` exists and why its own message
spells out that only an in-game cast across *varied* battle conditions closes the question an offline
gate cannot. None of the 33 summon effects has such an op, so a summon spec never needs the key.

## Retime a stock summon in place — `summon-retime`

`summon-retime` makes one **phase** of a stock summon's cinematic longer or shorter. A phase is a
stretch of the cinematic that the effect's own program runs as one state: Bahamut's entrance, for
example, is a phase of 70 ticks (15 ticks to the second).

```
ff9mapkit summon-retime clocks   --ef 227                           # what can be retimed here
ff9mapkit summon-retime scaffold --ef 227 --machine c0 --state 0 --out ef227_retime.toml
ff9mapkit summon-retime plan     ef227_retime.toml                  # build in memory, print every gate
ff9mapkit summon-retime build    ef227_retime.toml                  # stage locally
ff9mapkit summon-retime verify   ef227_retime.toml                  # re-check what is staged, as bytes
ff9mapkit summon-retime deploy   ef227_retime.toml                  # write the override into a mod folder
ff9mapkit summon-retime revert   --ef 227                           # undo exactly what deploy wrote
```

### Which summons it works on

Very few. Run over all 372 stock effects (`studies/custom-summons/tier-w/retime_corpus_check.py`):

| | |
|---|---|
| effects whose program is a readable state machine | 12 of 372 |
| phase boundaries in those 12 | 88 |
| phases that pass every check made on the bytes | 3 |
| of those, clean when run on the game's own effect engine | **2**: Bahamut (ef227) `c0` state 0, its entrance, and Ark (ef381) `c3` state 4 |

`clocks` prints this per effect. Each phase is either `RETIMABLE`, with the scaffold command for it,
or `no` with the reason. The reason given is the first check that failed: no camera keyframe near the
boundary or one that trails it (51 phases), a program the kit cannot retune mechanically (21), no
`WAIT` in the sequence that ends on the cut (12), a camera interpolation still running at the cut (1),
and one phase that builds and is not clean (below). Ramuh, Shiva, Ifrit, Odin, Leviathan and the rest
have no readable state machine at all, and `clocks` says so.

**The third phase is the reason the engine is consulted.** Bahamut's `c0` state 2 passes every check
the kit can make on the bytes. Run on the engine, the creature keeps moving at that phase's own rate
for the added ticks, ends 384 units per added tick off its path, and stays there for the 96 frames
until the next program takes over. That motion is a plain per-tick rate, so there is nothing in the
container that marks it. The kit therefore carries a record of what the engine did with each phase
(`retime.ENGINE_RECORD`, measured by `studies/custom-summons/tier-w/retime_kit_headless.py`).

**For one phase the length matters.** Each row of the record lists the lengths that were run and a
rule for the rest:

| phase | rule | run clean | run not clean |
|---|---|---|---|
| Bahamut's entrance (`ef227` `c0` 0) | any length | 18 lengths, -18 to +96 | none |
| Ark (`ef381` `c3` 4) | a multiple of 8 ticks | +24, +48, +72, +96 | -12, -6, +7, +12, +36 |
| Bahamut `c0` 2 | none | none | -6, +7, +12, +24, +48 |

Ark's phase leaves an emitter that fires every 8 frames. At any other length it fires out of step
with stock for the 73 frames after the phase: one primitive more or fewer on about 19 of them, and
nothing else. The rule was predicted from five runs and then held at four more.

`plan` says whether the length asked for was run or is judged by the rule. A length the record does
not call clean is refused unless the spec says `acknowledge_engine_record = true`.

Relaxing the camera rule would not help on its own. Tried as an experiment, a cut placed at the phase
boundary itself opened none of the 85 refused phases: 47 still stop at the program and 35 at the
sequence.

### Why a retime moves four things

A cinematic runs on four clocks that its author kept in step. Lengthen a phase on one and the others
drift, so one build moves all four:

| | the clock | what moves |
|---|---|---|
| E1 | the effect **program** | the phase's threshold, and the reciprocals that scale its ramps to the phase's length |
| E2 | the **sequence** stream | one byte: the `WAIT` whose span ends on the cut. Later ops follow, because time in the stream is a running sum |
| E3 | the **camera** | the frame word of every keyframe at or after the cut, in each shot installed before it. No duration is touched |
| E4 | the install's text **`Sequence.seq`** | one `Wait: Time=` line. The engine plays this effect's sounds, fades and damage cue from that file, not from the container |

The container override goes to `<mod>/FF9_Data/SpecialEffects/ef###` and the text override to
`<mod>/StreamingAssets/Data/SpecialEffects/ef###/Sequence.seq`. One ledger owns both, so one revert
puts both back. The build needs the game install on every sub-verb, because the text is read from it.

### The spec

`scaffold` writes it. As written it changes nothing: `ticks = 0` is the identity.

```toml
[retime]
effect  = 227
machine = "c0"          # the program image, as `clocks` names it
state   = 0             # the phase, as `clocks` numbers it
ticks   = 48            # +N lengthens, -N shortens; 15 ticks are one second
expect_sha256 = "..."   # the container this was derived against

[retime.expect]         # GUARDS, not instructions: the build derives each again and refuses a mismatch
threshold   = 69
beat        = 82
cut_tick    = 81
lead        = -1
wait_offset = 0x432
wait_time   = 46
shots       = "A"
frame_words = 10

[retime.text]
expect_sha256     = "..."   # the install's Sequence.seq
expect_wait_index = 2
expect_wait_time  = 56
```

Four acknowledgements exist. `scaffold` writes each one as `false` only when the phase needs it, and
the build refuses until you change it to `true`:

- `[retime] acknowledge_engine_record`: the record does not call this length clean (no record, a
  phase that is clean at no length, or for Ark a length that is not a multiple of 8). `scaffold`
  writes what the record says above the line.
- `[retime] acknowledge_dynamic_ops`: a camera op before the cut picks its block at run time, so that
  block cannot be retimed.
- `[retime] acknowledge_unread_programs`: another program started before the cut keeps its own time.
- `[retime.text] acknowledge_uncoretimed`: the caster's own script (`PlayerSequence.seq`) has timed
  beats after the boundary, and a retime does not move them.

### What `plan` proves, and what it does not

The self-check re-reads both clocks out of the **patched** bytes and holds them to a table of
camera-versus-phase pairs taken from the stock bytes:

- every changed byte is named, and none is a duration;
- the container re-parses and every camera block survives the codec;
- the patched program's threshold moved by exactly N, and each retuned ramp still ends on its stock
  value;
- every pair keeps its lead, and every pair after the cut moved by N on both clocks;
- with the program edit left out, the same table drifts by N. This shows the check could have failed.

It does not replay the phase tick by tick, and that gap is real: a motion the phase leaves running
is invisible to every check above. The engine record covers it for the phases it lists. `plan` prints
the record for the phase being built.

The engine run is made outside the game, with the engine's random generator reset before every
frame so that a longer phase cannot change later particles by drawing more random numbers. A clean
phase is one whose retimed run equals the stock run frame for frame until the phase begins, and
equals the stock run N frames later from the phase's end to the end of the effect, on the projection
distance, the summon slot and bones, the creature's root, the view matrix and the primitives per
frame. It runs the native layer only: sounds, fades and the damage cue come from the text sequence,
which is not in that run, and it is not a picture.

### What has been cast

- **Bahamut's entrance at +48** was cast on 2026-07-26 from a hand-derived build
  (`studies/custom-summons/tier-w/W3-RETIME.md`). The kit builds that container byte for byte from
  the spec above (sha256 `692ec8cb…`), with the same text override.
- **Bahamut's entrance at -12**, built by `summon-retime`, was cast on 2026-11-30: the camera's
  installs and the creature's motion matched the engine's prediction frame for frame, and the owner
  judged the shorter entrance good in motion. The sounds and the damage number were not judged.
- **Ark has never been cast retimed.** Its clean record is the engine run alone.

### With a recolour or a reframe

A retime derives every site from the bytes it is handed. To put it on a container another lever
built, pass that staged container with `--from` and set `expect_sha256` to its hash. The text
override is the retime's alone, so the two levers' reverts do not collide on it; they do share the
container file, and the ledger's revert guard handles the order.

## Orthogonality — proving a reskin and a rescore can ship on one container together

The proof runs from the **reskin** side: its `self_check` rebuilds a **sibling** spec from its own
TOML (a rescore, a repaint, or the study's own retime spec) and intersects its changed-offset set with the
reskin's own — an empty intersection is the proof that the two edits land in disjoint bytes and can
ship together. The sibling is named in `[reskin.orthogonality]` (`rescore = "…"`, `repaint = "…"`,
`retime = "…"`), resolved **relative to the spec file's own directory**, never the module's. A
sibling named `repaint` reads its effect id out of its OWN `[reskin]` table (a texel spec is a
`[reskin]` spec too — one file, two possible levers), not a `[repaint]` table that doesn't exist. A
texel-only spec proves the same disjointness from its own side, in reverse: `orthogonality.reskin =
"…"` names the CLUT sibling it composes onto (see the texel-lane section, above). A sibling the spec names
but that doesn't exist FAILS the gate outright; a sibling nobody named is SKIPPED with that stated
(the report prints `[--]` for it, not `[ok]`, and counts it apart: `SELF-CHECK  (17/17 gates, 1
skipped)`), so an unproven disjointness is never reported as a proven one — and a sibling that targets a
*different* effect id is skipped too (rebuilding Bahamut's camera proves nothing about a reskin of
Phoenix). On top of the changed-offset intersection, the check also gates whole regions
byte-identical: sector 0 (the resource table + sequence stream), every id-3 program image, every
camera block, every GEOM block, the id-4 header+texel region, and the id-2 model image — i.e.
everything a repaint or a retime would touch instead. The camera spec can ask the same question
from its side: `[rescore.orthogonality] reskin = "…"` rebuilds the reskin and reports the two
edits disjoint, and with `compose = true` builds onto it (next section). Without that key,
`summon-rescore`'s own `verify`/`plan` prove only that lane's own byte-identity.

### One container, both verbs

`summon-reskin` and `summon-rescore` each read the stock container, each stage their own, and each
deploy to the same file (`<mod folder>/FF9_Data/SpecialEffects/ef###`). Deploy one after the other
and only the second is live. (A recolour and a repaint are different: both are `summon-reskin`, and
one spec carrying both tables builds one container.)

To ship a reskin and a camera edit together, the camera spec **names the reskin and composes onto
it**:

```toml
[rescore]
effect = 186
expect_sha256 = "…"                  # the STOCK hash, exactly as `scaffold` wrote it

[rescore.orthogonality]
reskin  = "ramuh_reskin.toml"        # a [reskin] spec of the same effect, relative to THIS file
compose = true
```

```
ff9mapkit summon-rescore plan   ramuh_rescore.toml
ff9mapkit summon-rescore build  ramuh_rescore.toml --out <stage>
ff9mapkit summon-rescore verify ramuh_rescore.toml --out <stage>
ff9mapkit summon-rescore deploy ramuh_rescore.toml --mod-folder <folder>
ff9mapkit summon-rescore revert ramuh_rescore.toml
```

- Every one of those rebuilds the named reskin from stock, in memory, and splices the camera edit
  onto it. The rebuild is the one `summon-reskin build` runs (the recolour, the repaint, or the
  repaint composed on the recolour), so what the camera rides on is what that verb would stage.
- Nothing is staged for the reskin. There is one container, one ledger and one `revert`.
- The camera spec stays pinned to **stock**. Change or rebuild the reskin as often as you like;
  nothing in the camera spec moves.
- `plan` prints the splice base, the bytes each half changes, and the count against stock. The gate
  is `THE COMPOSED HALVES ARE DISJOINT`.
- The reskin's art has to be where its spec says: a texel row reads its PNG on every build.
- `reskin = "…"` without `compose = true` is the proof alone. The build is the camera edit on
  stock, and the report says the two edits are disjoint (`NOT composed`).
- The two specs may name each other (`[reskin.orthogonality] rescore = "…"` on the reskin). Each
  gate rebuilds the other's own edit on stock, so neither rebuilds itself.
- If the reskin is already deployed by itself, the composed deploy replaces it and keeps the
  reskin-only file as its backup. Revert the camera spec first, then the reskin: the file goes
  composed, reskin-only, gone. In the other order the reskin's revert finds a file it did not write,
  prints `NOT REVERTED` and changes nothing (it used to delete the composed container, after which
  the camera's revert put the reskin back and left it live).

It refuses, each by name, and builds nothing:

| the named reskin… | what the refusal says |
|---|---|
| is not at that path | `no reskin spec at …` (a relative name resolves against the camera spec's own folder) |
| targets another effect | `… targets ef227, this rescore targets ef186` |
| does not build | `the named reskin … does not build`, followed by the reskin's own refusal: a drifted install, art that is gone, any of its gates |
| fails its own self-check | `fails its own self-check`, with each failing gate |
| changes a byte inside a camera block | `OVERLAP`, with the block and the first offset. No stock reskin can do this (its own gates hold every camera block byte-identical); it is checked, not assumed |

`compose` has to be `true` or `false` (a string refuses), and `compose = true` with no `reskin`
refuses.

**The other route, by hand.** Before `compose` this was the only way, and it still works: build the
camera spec on the reskin's *staged* container, with the camera spec pinned to that build.

```
ff9mapkit summon-reskin  build  ramuh_reskin.toml --out <stage>      # from stock; prints patched_sha256
#   copy the camera spec, and in the copy set [rescore] expect_sha256 to that patched_sha256
ff9mapkit summon-rescore build  ramuh_rescore_riding.toml --from <stage>/mod/FF9_Data/SpecialEffects/ef186 --out <stage-all>
ff9mapkit summon-rescore deploy ramuh_rescore_riding.toml --from <the same file> --mod-folder <folder>
```

`--from` then goes on every sub-verb that reads the container (`plan`, `build`, `verify`,
`deploy`), and the pin is set again each time the reskin is rebuilt. Use it when the reskin was
built somewhere you cannot rebuild it (no art, another machine). Do not stack the two routes: a
spec that says `compose = true` and is handed a staged reskin refuses, because it would apply the
reskin twice.

A report on bytes handed in with `--from` labels them `source` and `source sha256`. `stock source`
and `stock sha256` are printed only for bytes read out of the install, so on this route the hash at
the top of the camera report is the staged reskin's, and it is labelled as such. (The same holds for
`summon-reskin` and `export-art` with `--from`.)

Both routes build the same bytes. On Ramuh ef186 (five palettes, three texel pages, two focal
keyframes) each builds `00d82c089d7a…`, the container that was cast on 2026-11-29;
`studies/custom-summons/tier-w/author_pass_gates.py` holds them equal on a fresh export. A
composed build was cast on 2026-11-30: Phoenix ef211, `17b6dcb630bd…`, tutorial 14's own example,
beside a stock control and the reskin alone, and deployed over the reskin while it was live
(`studies/custom-summons/tier-w/AUTHOR-PASS.md`, section 13). A reskin built `--from` a staged
rescore (the hand route in the other order) has not been tried.

## Byte-identity acceptance — how this promotion is held to the study's own proof

These verbs are only as trustworthy as their claim to reproduce what TIER W already cast in-game.
Rebuilding the *committed* study specs through the kit's own CLI/module code must reproduce the
exact bytes the study staged and the owner judged in-game — install-gated (it skips cleanly without
the user's own FF9 install and the study's committed spec tomls), re-deriving rather than trusting a
recorded hash, the same posture the transplant lane's own M1b acceptance test uses:

| artifact | study sha256 | covered by |
|---|---|---|
| ef227 reskin (Bahamut, W4 whole-set recolour) | `7fef205f…` | `summon-reskin`'s own CLI acceptance test |
| ef211 reskin v2 (Phoenix, GLACIAL v2 scenery key) | `4daab8ad…` | `summon-reskin`'s own CLI acceptance test |
| ef251 reskin (Madeen, GLACIAL MADEEN creature recolour) | `78b395f8…` | `summon-reskin`'s own CLI acceptance test |
| ef227 rescore (Bahamut, W2 opening reframe) | `8146eff4…` | `summons.rescore`'s own module-level acceptance test |
| ef211 rescore (Phoenix, H 384→288 camera pull) | `7979566f…` | the CLI acceptance test (`summon-rescore build` end-to-end, in `tests/test_summon_reskin.py`) |

Every cast-proven artifact the promotion's design brief named is pinned: the three reskins and the
ef227 rescore at module level, and the ef211 rescore through the full CLI build path — the one place
the second verb's whole read → build → splice → stage ladder runs against real bytes.

## Further reading

- [FORMAT.md — `[[summon]]`](FORMAT.md#summon-optional-repeatable) — every key, its default, both lanes.
- [tutorial 11 — the Blender round-trip](tutorials/11-summon-transplant.md) — the transplant, step by step.
- [tutorial 14 — recolour and reframe a stock summon](tutorials/14-summon-reskin-rescore.md) — the
  `summon-reskin`/`summon-rescore` workflow, step by step.
- `studies/custom-summons/thomas-swap/disasm/TRANSPLANT.md` — the full feasibility study (why the
  hybrid wins, the milestone ladder, the risk ledger).
- `studies/custom-summons/thomas-swap/m0/FBX-PATHS.md` — the file-by-file path resolution this
  block's deploy contract is built on.
- `studies/custom-summons/thomas-swap/m0/S58-DRAFT.md` — the `[SfxHybrid]` engine feature spec.
- `studies/custom-summons/thomas-swap/m2/DESIGN.md` — the binding module plan this page follows.
- `studies/custom-summons/tier-w/PLAN.md` — the reskin/rescore ladder (W1–W5), every law, the
  full cast record on both proof summons.
- `studies/custom-summons/tier-w/W5-GENERALIZE.md` — the generalisation report: what each lane
  became, the laws it minted, the second-proof cast protocol.
- `studies/summon-viewing-export/PLAN.md` — the plan for viewing a stock summon's cast in Blender
  (`summon-view`): what the cast holds, how exact it is, the handedness check, and what comes next.
