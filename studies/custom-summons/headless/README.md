# Headless effect host

Runs `FF9SpecialEffectPlugin.dll`, the native battle-effect engine, **outside the game** in a plain
Python process. You give it a container (`ef###`), and it steps the plugin's own clock until the effect
ends itself. It reports what the plugin did: every primitive it emitted, the camera on every frame, the
summon slot, VRAM uploads/readbacks/blits, sound cues and damage points. It does this deterministically,
in seconds, with no game window and no owner cast.

Everything Tiers R and W learned by reading the DLL, or by arming an in-game probe and asking the owner
to cast, this host can answer by *running* the plugin. It's an oracle for the native layer; its
primitives are data. `raster.py` then draws them the way Memoria's managed renderer does, so "does this
reach the screen?" has an offline answer too (see *Pixels*).

```bash
py -I sfx_host.py stage                                   # copy the install's plugin into the SCRATCH cache
py -I sfx_host.py run --ef 227                            # one container from the SCRATCH corpus
py -I sfx_host.py run --ef 227 --from-install             # ... read from the install's resources.assets
py -I sfx_host.py run --ef 227 --container <path>         # an edited container / mod-folder override
py -I sfx_host.py run --ef 227 --frames-csv C:/gd/SCRATCH/summon-format/headless/ef227.csv
py -I sfx_host.py run --ef 74 --caster enemy              # an effect an ENEMY casts (its own timeline)
py -I sfx_host.py census --jobs 6                         # all 372 containers -> SCRATCH census-skip-channel/
py -I sfx_host.py census --caster enemy                   # ... as an enemy casts -> census-skip-channel-enemy/
py -I seed_probe.py calibrate --ef 72                     # the random generator: is the address it? how many draws?
py -I seed_probe.py sweep --ef 85,294 --seeds 8 [--draw] [--old-request]   # which reads are the dice's
py -I seed_probe.py corpus --seeds 4                      # ... every container, primitive level
py -I hx_gates.py                                         # the calibration (exit 0 / 1 FAIL / 2 MISSING input)
py -m pytest studies/custom-summons/headless/test_sfx_host.py -q
```

## Why it works

PLAN §3A already established the shape. The plugin has no graphics or file imports, 13 exports that
match Memoria's `DllImport` block one-to-one, and a single host callback. The host:

1. copies the user's own plugin and its CRTs into the SCRATCH cache;
2. routes CRT asserts to stderr **before** the plugin loads (the CRT's default is a modal dialog on the
   desktop);
3. calls `SFX_InitSystem(callback)`, `SFX_InitBattle` with the stock debug-room actors
   (`btl_id = 1 << i`, players 0–3), `SFX_Play` with **the request an SFXRework cast carries** (below),
   the engine's start signal, and then per frame `SFX_Update`, `SFX_LateUpdate`, `SFX_BeginRender`,
   `SFX_GetPrim` until empty, then `SFX_UpdateCamera`;
4. runs every container in a **child process**, so an assert, a native crash or a hang (the HIRAISHI
   self-loop class) becomes a verdict (`assert`/`crash`/`timeout`) instead of a dead caller.

**The callback is `SFXData.BattleCallbackDummy`, code by code.** That is the callback the live game
installs for every SFXRework cast (`SFXDataMesh.Runtime.Begin`). VRAM loads, readbacks and moves are
live; every SET call is swallowed. The animation queries (codes 9 and 10) answer a literal 1, and Stop
Animation echoes its argument. Each code writes exactly the bytes the managed handler writes; one wrong
width corrupted the plugin's stack in the first spike. `--mode legacy` gives `SFX.BattleCallback`
semantics (SFXRework=0) instead.

**The request is the SFXRework one: `flgs` bit 0 set, then the start signal.** Bit 0 tells the native
program to skip its own caster channel (the chant burst, and a wait on the caster's animation). The
legacy engine sets it in three places, none with a chant; SFXRework sets it on every cast
(`UnifiedBattleSequencer` `LoadSFX`: `sfxArg[3] = 1`), because the text sequence's `Channel` op does the
chant. The engine then calls `SFX.SetTaskMonsteraStart()` (`SFX_SendIntData(9, 0, 0, 0)`) once before the
first `SFX_Update` (`SFXDataMesh.Runtime.Load`). An effect cast by an enemy waits on that signal and never
draws without it. `sfx_host.request_for(mode, caster)` builds the request and `signal_start` sends the
signal; `--mode legacy` sends `flgs = 0` and no signal, the SFXRework=0 engine's request for a
player's ordinary cast.
**The host sent `flgs = 0` until 2026-11-28, and that was the frame offset** the cast battery measured:
see *The opening and the frame offset* under *Pixels*, and `tier-w/CAST-BATTERY.md`.

**The plugin's internal offsets** (summon slot, view matrix, OFX/OFY/H) are read only on the pinned
build (`PINNED_BUILDS`, x64 sha `5e01f899…`). On any other build those columns are `None` and the run
says so. The table is not kept here: the host loads the x64 entries of the kit's one pin table,
`ff9mapkit/ff9mapkit/sfxplugin.py`, which the `[SfxHybrid]` arm refusal also reads and a kit test pins
to the engine's s53/s58/s152 constants -- so a re-measured or newly pinned build reaches all three at once.

## Calibration (`hx_gates.py`, 9/9 PASS)

Each gate compares the headless run with something measured **in game**, or with a mechanism a cast
already proved.

| Gate | Checks | Result |
|---|---|---|
| HX0 | the staged plugin is the pinned build | x64 `5e01f899…` |
| HX1 | Bahamut's timeline vs all three archived s53 captures | H installs f58→256, f153→415, f302→512, f529→490; creature first frame **f82**; last frame **f561**, all exact |
| HX1b | the full 12-number native view matrix, frame by frame, f128–f528 | **391/401 frames exact (97.5%)**. One frame off either way drops to ≤ 3. The only difference is f424–433: rotation within 7/4096, translation within 17 units |
| HX2 | **the falsifier**: a wrong host (legacy, 30-frame caster animation) | H at f106/201/350, so HX1's comparison **rejects** it |
| HX3 | determinism | two runs, byte-identical primitive stream |
| HX4 | W3 retime, offline | aligned: last frame 561→609 (+48), every post-entrance H install +48, creature window 408→456 frames. Mis-retime: the same +48 camera, creature window 410. That's the desync the owner saw in the cast |
| HX5 | ef407's scroll blits really run | 252 blits rewrite (704,384) from (704,256), frames 66–192 |
| HX6 | the Phoenix dome mechanism | see *Findings* |
| HX7 | **the request**: the host draws exactly the frames the game drew, against the cast battery's logs | Odin's short cut f41–97, Magic Hammer f42–77, an enemy's Goblin Punch f33–63, all exact. Falsifiers: without the skip-channel flag Odin's cut draws f5–116; a player casting Goblin Punch draws f42–72. Both rejected |

Outside the matrix window, the frames that differ are explained. f59–127 is Bahamut's entrance-phase
camera shake (`rand()` × an envelope, per W3's emulator): rotation is identical, translation is off by
≤ 115 units, because the game's random-number state is whatever earlier effects in that battle left
behind. f529 onward is the hand-back to the battle camera, which a headless run doesn't have.
Frame numbers everywhere are the plugin's own `frameIndex`, the number every in-game probe logs.

**There is no fitted parameter.** The draft spike reproduced the cast only after a "caster animation
length" was set to 1. The SFXRework callback turned out to answer exactly that literal. The +18-frame
offset the first spike showed came from its stub reporting a 30-frame animation: the plugin waits on
the caster's animation. That wait is the program's own channel, and it ran only because the host's
request did not carry the SFXRework flag. With the flag the program asks for the caster's animation
length once in a full summon cut and never in a short cut or a spell (it asked 7 and 48 times before),
so the literal no longer decides anything in rework mode. HX2's falsifier is the legacy request, which
still channels.

## Census (372 containers, rework host, 6 children)

| | |
|---|---|
| Completed on their own | **372 / 372**, 0 host callback errors, a camera every frame in all of them |
| Frames per cast | 61 – 1,747, median 130 (Ark ef381 is the longest) |
| Primitives emitted | 22.7 M; 821 s of child-process time in total, the longest single run 34 s |
| Hold a live summon slot | 20 containers |
| Scroll-blits that execute | 64 containers, 136 (container, destination cell) pairs |
| Emit on-screen primitives sampling at 15bpp | 68 containers |

Output (stock-derived, SCRATCH only): one folder per request under `C:\gd\SCRATCH\summon-format\headless\`,
each with `census.json` / `census.tsv` (`sfx_host.census_dir`): `census-skip-channel` is the SFXRework
request as a player casts, `census-skip-channel-enemy` the same as an enemy casts, `census-legacy` the
SFXRework=0 request. The bare `census.json` beside them is the census the host wrote before it sent the
skip-channel flag; it is kept and never written again. The raster's censuses follow the same rule
(`raster\routes-skip-channel`, `screen-skip-channel`, `feeds-skip-channel`, `stale-skip-channel` beside
the old `routes`, `screen`, `feeds`, `stale`); `tier-w/census_dirs.py` names both generations.
Each row has the sampled cells (`"x704_y256@8"` → prims, on-screen prims, palettes, frame span), the
executed blit destinations (with their source cells and frames), H installs, the creature window, sound
and effect-point events, VRAM uploads, and the primitive-stream hash.

The draft sweep with a crude stub had ef089 asserting (`psx_compatibility.cpp:786`) and ef237 hanging.
Under the faithful rework host both complete. **A failed headless run is a statement about the host
before it's a statement about the container.**

## Findings

- **The Phoenix "dome" is reached by a blit, not drawn where it was painted.** W6b-2 recorded ef211's
  (704,384) as readerless yet drawn: the owner saw the dome bands. Headless, no primitive samples
  (704,384) at all. ef211 blits (704,384) → (704,256) 100 times over frames 235–284, and the 8bpp page
  that samples (704,256) draws over **exactly** frames 235–284. The cast was right that a repaint of
  (704,384) shows up, and right about 8bpp. The reason is that it's a scroll-blit *source*. That's also
  why no record binds it. (HX6)
- **ef407's scroll blits are reachable.** The Tier R DR_MOVE check found statically that (704,384) is a
  destination, but couldn't establish that the blit runs. It does: frames 66–192 (85–211 in runs made
  before the request fix, which were 19 frames late on this effect). A repaint there is
  overwritten every frame, so tier-w's planned gain-half cast must paint the source (704,256). (HX5)
- **The native plugin emits on-screen 15bpp-sampling primitives.** ef429's (448,256/384) and ef251's
  x512 column are examples, matching their registered tpages (e.g. 0x138, the "tpage 312"). So the
  ghost-layer observation (*every 15bpp-attributed cell probed was never drawn, or drawn at another
  depth*) is not the plugin declining to draw them. ⛳ **Resolved downstream by `raster.py`:** Memoria
  reads those pages from its render target, not VRAM (see *Pixels* below).
- **ef094, ef154 and ef237 hold a live summon slot when run alone** (posed bones, sane node 0, 61/39/61
  frames), although they carry no creature package. R1 read them as drawing a creature another effect
  registered. Run in isolation they set up a skeleton themselves; whether anything is drawn from it is
  not established.

## Pixels: the managed-renderer port (`raster.py`)

```bash
py -I raster.py run --ef 227 --frames 82,150,300 --scale 2      # PNGs + visible cells (SCRATCH)
py -I raster.py diff --ef 211 --b <edited container> --frames 230-290 --out <SCRATCH dir>
py -I raster.py routes --jobs 6 [--control]                     # every container: key sources + copies
py -I raster.py routes --draw --jobs 8 [--resume] [--timeout S] # THE DRAW CENSUS: every frame, traced
py -I raster.py routes --draw --roll 3 [--only 52,294]          # ... from roll 3 of the dice -> its own -roll3 folder
py -I raster.py run --ef 150 --trace                             # one container, reads charged to uploads
py -I stale_census.py [--only 499] [--control] [--rejoin] [--roll N]  # every container: is each copy ever SEEN?
py -I raster.py calibrate --ef 227 --log <s48 probe log> [--caster enemy] [--offset N]
py -I rx_gates.py [--battery]                                    # RX0-RX3 (+ RX4, the owner-verdict battery)
```

`sfx_host.py` says what the plugin *emitted*. `raster.py` ports, line for line, what Memoria then does
with it: `SFXRender.Add`/`GetMesh`/`PushCommandBuffer` (one batched mesh per *mesh key*, re-ordered by
blend family per `SFX.playParam`, not by the ordering table), the `SFXKey` encoding (bugs included),
`PSXTextureMgr`'s 50-entry texture cache and its `ClearKey` refresh rule, `PSXTexture`'s decode, and the
six `SFX_OPA/ADD/SUB_G[T]` shaders' D3D9 programs (vertex colour clamped, `abr` 0/1/3 as ADD at alpha
63/127/31, `abr` 2 as reverse-subtract, a depth buffer keyed on OT depth). It drives the plugin itself
(`RasterHost` subclasses the host; `sfx_host.py` is untouched), writes a 320×220 PNG per frame, and counts
per VRAM cell the fragments that **changed** the screen. `diff` renders two containers in separate
processes and diffs them frame by frame: offline "does my edit reach the screen?". `run(watch=[cells])`
also maps, per drawn frame, which screen pixels each named cell's fragments changed, so a diff can be
charged to the cell that carried it.

### Calibration (`rx_gates.py`)

Ground truth is in-game data already in SCRATCH: the s48 probe logs (every primitive the game got from
`SFX_GetPrim`, and every mesh Memoria built from them, per frame) and the W6b verdict casts (an edited
container, cast, judged on screen by the owner).

| Gate | Checks | Result |
|---|---|---|
| RX0 | the staged plugin is the pinned build | x64 `5e01f899…` |
| RX1 | input: on frames where the game and the host emitted the same prim sequence, first vertices agree | 754,632 vertices, **98.1% exactly** at Memoria's widescreen `drOffsetX` (+35, 0) |
| RX2 | batching: on frames whose primitives match in sequence **and depth**, the port reproduces the in-game command buffer (index, key, triangles) | **829/829** frames exact (Bahamut ×2, Phoenix ×2, Shiva) |
| RX3 | falsifier: the wrong render order (Add before Opa) must fail RX2 | 3/60 Bahamut and 122/258 Phoenix frames break |
| RX4 | pixels: 16 owner-verdict casts, edited container vs its pre-state, drawn vs not drawn | **15/15** scored verdicts reproduced; 1 contested (below) |

These counts are with the request fix. Before it RX1 had 207,453 vertices at 95.0% and RX2 306/306: far
fewer frames matched. One Bahamut capture now matches the headless stream on **504 of 504** frames (it
was 36). The likely reason is that the channel's burst drew from the plugin's random generator; that is
not tested.

**RX2's basis changed with the fix, and the reason is on the record.** RX2 used to score every frame whose
PRIM and STATE rows matched in index and code. With 877 such frames in place of 306, one fails: Phoenix
f88, where two meshes sit the other way round in the game's buffer. On that frame 25 primitives are at
other depths in game than headless. They are particles of one code (FT4), so they trade places in the
depth-sorted stream without changing a row's index or code, and a mesh's place in the buffer is the place
of its key's first primitive. The rows matched; the primitives did not. RX2 now also requires every
primitive's depth to match (`raster.input_match`), which leaves 829 frames, all exact. The 48
same-sequence frames it sets aside show in the gate's per-cast lines, with the count of them that differ.

RX4's cases: the Phoenix ladder (1a/1b wheels into (704,256) never seen; 1c–1f and the dome drawn),
Odin's channel-A cast A, ef446 cast B, ef251 cast 15 and its x512 probe, and ef429's census probe and
three cover probes (never seen). Every "never seen" cast renders byte-identical to its pre-state, and
every drawn one changes the screen. **The contested one is Phoenix cast 2b**, the bold wheel recorded as
eroding the vortex smoke. The port shows it on no frame, and the game's own ladder capture agrees on the
mechanism. ef211 rewrites the band the wheel sits in, (576,368) 28×112, from (604,368) with a cyclic scroll.
Those DR_MOVEs are the first commands of every frame from f47 to f360, and the page is drawn only in
f47–157. So the wheel is stock bytes at every draw, from the first. The recorded read compared two edited
casts (bold vs thin wheel), never stock. `rx_gates.py` prints that case on every run and does not score
it. Appearance matches where it was checked: **ef446's cyan `0x7FE0` bands
come out as hatched salmon/orange** (the 8bpp two-tone read the owner described), and **the dome bands are
clean bright yellow, first reaching the screen on f235**, the scroll blit's first frame. ef251's depth
signature (the owner's 4-cycle stripe) was not assessed. The Shiva U1 cast is reported, not gated (its own
verdict says U1 is not answered): the port has the marks sampled (x640_y256's visible fragments −21%) but
reaching the screen only as speckle on saturated ice (≤ 8.6% of pixels, f214–277), never as bands.

### Findings

- ★ **THE 15bpp GHOST LAYER, EXPLAINED.** Memoria never reads a 15bpp page at x ≥ 384 from VRAM once the
  cast has drawn into its `DR_AREA` render target (`PSXTextureMgr.isCreateGenTexture`, never reset during a
  cast): every such page samples the 512×256 target (VRAM x 384–895, y 256–511) instead, and a 15bpp page
  below x 384 is always the BLUR texture (the previous frame's screen). The target holds what the program
  *rendered* into it with indexed primitives. So a 15bpp repaint at x ≥ 384 in a target-using effect can
  never reach the screen (ef429's three covers), and the "15bpp" surface shows its indexed source instead
  (ef446's salmon, ef251's indexed read). **`routes` over all 372 containers (0 errors):** 66 render into
  the target; of the 181 (effect, page) pairs read at 15bpp, 70 read the target, 88 the blur texture, 13 the
  battle-ground capture, and only 10 VRAM. Of those 10, three are Memoria's hard-coded screenshot
  effects the port does not model (Slow, Devour, Silent Voice) and one is a reserved depth-3 page; the
  real ones are **Stop's (448,256)** and **Carbuncle's (576,256) in all four gem variants (ef177 / ef493–495),
  frames 181–211**, read from VRAM before ef177 first renders into the target at f265. Those are the only
  places a 15bpp repaint can reach the screen as painted. **Folded into the kit** (`render_target.py`,
  `tier-w/render_target_gates.py` R1–R6): every one of the 22 default-surface `direct15` cells reads
  NEVER_VRAM, and a build refuses an edit there by name, saying whether the cell's own bytes reach the
  screen another way (the target's draw reading them at 4/8 bpp, as indices: 8 of the 22) and
  naming the cells that draw the target. The falsifier: `routes --control` runs ef429 with
  `isCreateGenTexture` held down, and the same 58 reads (f53–110) come back from VRAM. One caveat the port
  cannot see: at Battle Speed ≥ 3 Memoria pre-records the cast (`SFXData.LoadSFXRawLoop`) and sets the
  flag after every frame (`SFXData.cs:403`), so there Carbuncle's VRAM reads go to the target too.
- ★ **THE REFRESH LAW: a VRAM copy can run every frame and never reach the screen.** Memoria refreshes a
  decoded page only for a write whose origin is in its own column, so a copy into an 8bpp page's second
  column changes VRAM and leaves the decode as it was. `run(track=True)` stamps every write and decode
  and charges each read of a texel written after its decode; `stale_census.py` ran it over all 372
  containers (0 errors). Of the 115 op-144 rect pairs: **103 read fresh, 9 MIXED** (refreshed once,
  then frozen, or stale on some readers), **3 READ_STALE** (ef131/ef250 (704,384), ef499 (512,256)) --
  every bad one a band in a page's later column. No LoadImage/MoveImage write is ever read stale. The
  falsifier: ef407 with column 640's ClearKey suppressed reads (704,384) stale. And the inversion: ef499's
  `x512_y256`, which the kit refused as a destination, repainted offline with the key, shows on 23 frames
  (up to 25,347 px) -- the stale decode keeps it. The kit now carries the table
  (`scroll_blit.REFRESH`, gate S8) and says so in its refusal and disclosures. The 8 pairs of the
  program's own scroll (next bullet) all read fresh (`--rejoin`: 111 / 9 / 3 of 123).
- ★ **THE OPEN GAP, CLOSED: the program's own scroll.** The census saw the plugin copy into four editable
  cells no op-144 site names (ef226 / ef509 `x448_y384` + `x512_y384`, the top 64 lines rewritten from
  their own bottom 64), so the kit licensed them. Six containers carry one routine of their own that takes
  op 144's arguments and issues the two copies itself through HLE op 7 -- a HORIZONTAL scroll (tier-r
  `CALLBACK-OPS.md` addendum 11). Its 11 call sites are now kit table rows, and both cells refuse. `routes`
  now records every executed copy, and over all 63 containers that copy, **the executed destinations
  equal the table's bands halfword for halfword** (gate S7). So do the sources, once 8 op-144 bands are
  read for what they are: FLIPBOOKS that scroll a different band-sized tile on different frames (ef429's
  16 tiles over (576..703, 256..511), its fold `(1,1)`). Each copy is attributed to the band whose scroll
  shape it has; 115 bands read exactly their fold and the 8 flipbooks' 107 tiles are kit data
  (`scroll_blit.TILES`), so remedies there name the tiles' cells.
- ★ **AN EDIT PRE-RUN: ef407's gained cell reaches the screen and scrolls**
  (`tier-w/ef407_gain_prerun.py`). Bars painted into `x704_y256`, a cell the U2 adoption licenses with no
  bound reader, change 110 of 146 frames (f75–192); 99.9 % of the changed pixels come through the op-144
  copy at (704,384), and on the ice spire (a footprint that holds still) they climb about 2 px a frame.
  The copy is visible only because a SECOND roll writes column 640: the readers' 8bpp decode is keyed at
  x640, and a write whose origin is in column 704 alone would leave it stale. **Cast-confirmed**: with
  the mark made legible (zebra bands; the first bars were measurable but invisible to the eye) the owner
  saw the bands, and the archived log ran 19 frames ahead of the headless run of the day, where all 121
  frames' DR_MOVEs matched move for move (`tier-w/PLAN.md`, owner item 1). The frame numbers in this
  bullet are that run's: with the request fix the same cast aligns at offset 0, 119 of 120 frames
  matching exactly, and every number here is 19 lower.
- **The binding census over-counts drawable cells, and the reason is now mechanical:** a cell can be bound
  and uploaded yet unreachable because a blit overwrites it before any read ((704,256) on Phoenix), or
  because its depth routes to the render target (the 15bpp class).
- **Memoria's renderer is not a PSX GPU, and the differences matter to a painter.** `abr` 0 (average)
  renders as B + 0.5F; an effect's colour strength comes from `SFX.playParam` (C1 effects draw modulated
  texels at half the PSX brightness); a decoded texture is refreshed only when a VRAM write's *origin* lies
  in its own 64×256 page, so a write into the second column of an 8bpp page, or a CLUT upload, leaves the
  old decode on screen; at most 50 textures per cast and 64 meshes per frame, beyond which Memoria throws.
- ★ **THE OPENING AND THE FRAME OFFSET: ONE CAUSE, FOUND, AND IT WAS THE HOST'S** (2026-11-28,
  `tier-w/CAST-BATTERY.md`). Every headless cast opened with a caster-side particle burst (G4 + sprites,
  ~f5–44) and an opening camera install no in-game capture contains, and the game's timeline ran ahead of
  the headless one by a constant of the effect: 0 on seven effects, 19 frames on the three short summon
  cuts and Magic Hammer, 28 on an enemy's Goblin Punch. **The burst and the lead are the native program's
  own caster channel**, which the game never runs under SFXRework: its request sets `flgs` bit 0
  (`sfxArg[3] = 1`) and the text sequence's `Channel` op does the chant. The host sent `flgs = 0`.
  With the bit set (and the engine's start signal, and an enemy as the caster for an enemy's effect) **all
  21 archived casts of the 12 effects align at offset 0**, and the headless run draws exactly the cast's
  first and last frame on 19 of them (the other two are one cast whose log stops early and one that draws
  a single frame longer in game). Goblin Punch's 28 was two things: 19 for the channel and 9 for being
  played as a player's cast (a player's draws f42–72, an enemy's f33–63, the game's own).
  - **RETRACTED: "the request flags" as ruled out.** An earlier round listed them among the things that
    do not remove the burst (with the SFXRework set-up drive, a real battle camera, start type, camera
    index, auto/fixed camera, actor placement, the caster's slot/serial, and state left by an earlier
    cast). No script or record of that trial is in the repository, so what it set cannot be checked. Bit
    0 of `flgs` (struct offset 68) removes the burst on all twelve effects. The other items on that list
    were not re-tested and are not needed.
  - **What this changes for a reader:** a frame number from a run made with the fixed host is the cast's
    frame number. Runs made before it are in the old numbering: the old SCRATCH censuses (`census.json`,
    `raster/routes`, `raster/screen`, `raster/stale`) and the kit tables built from them
    (`summons/draw_census.py`, `render_target.py`, `scroll_blit.py`) hold the burst's draws and, on an
    effect that channels, frames 19 late. Every census has been re-run under the fixed request into a
    `-skip-channel` folder beside the old one, and the kit tables are rebuilt from those (2026-11-29).
    See *What it unlocks next*.
- ★ **THE DICE: A CENSUS IS ONE ROLL, AND A FRESH PROCESS ROLLS LOW** (2026-11-29, `seed_probe.py`,
  `tier-w/RECENSUS.md`). An effect program draws its random numbers from one generator (the ANSI C LCG
  on a state word in the plugin's data; nothing reseeds it between effects). The word loads as 0, and
  the first value the generator yields from 0 is 0, so a run from a fresh process always takes the
  lowest outcome on its first roll. The probe sets the word before `SFX_Play`. Calibrated: the word
  sits on the LCG orbit of its start after a run (452 to 13,143 draws on five containers), one seed
  gives one primitive stream, another seed another. Over all 372 containers at four seeds, primitive
  level: every container draws; 343 emit a different stream under another seed; **none changes length
  and none changes which cells it blits into; 9 have a (cell, depth, CLUT) read that comes and goes**,
  and with every frame drawn more do (one-frame reads the primitive bounds do not separate).
  This is what the re-census found beside the burst: fourteen reads on nine containers differ between
  the old census and the new, none in the burst's window, and each is present under some seeds and
  absent under others. ef294's `x512_y384` at 4bpp is in the old census, under five of six seeds with
  the fixed request, and not in the new census, which ran from seed 0.
  - **So the kit's tables are a union over rolls.** `--roll N` on `raster.py run / routes` and
    `stale_census.py` starts the generator from roll N's state (roll 0 is the fresh process; the probe's
    seed k is roll k). Four rolls of every census, sixteen of the draw census on the 15 containers a
    row differed on; the tables hold a row if any roll read it (`tier-w/RECENSUS.md`, sections 8 to 13).
  - **What is left of the difference.** Exact frame matches are still a minority on most casts. In every
    log the FIRST effect of the launch matches on nearly every frame (Bahamut 504 of 504, Shiva 335 of
    342, Shiva's short cut 119 of 120, Odin's 56 of 57) and later ones on a minority, which is what a
    random generator carried from one effect to the next would do; that reading is not tested (it needs
    a headless replay of a whole launch's effects in order). Target count (1 to 4) changes nothing on the
    three effects tried.

### Limits

No 3D battle scene (the screen starts black and SFX depth-tests against nothing), no battle-ground capture
(`BACKGROUND` textures render transparent), the screenshot effects (Slow, Silent Voice, Devour, Detect,
Necron's death) are not ported, no widescreen, no `.seq` prevented/recoloured meshes, one render per SFX
frame, and the blur texture is the previous *headless* frame. Rasterisation follows D3D9 (pixel centres,
top-left fill rule, an 8-bit backbuffer) but is not a bit-exact GPU.

## Limits

- **`sfx_host.py` emits primitives, not pixels.** "Sampled" means a primitive the plugin emitted reads that
  VRAM cell; `on_screen` means its screen box meets the 320×240 PSX framebuffer. Neither proves a visible
  pixel: `raster.py` (above) is the step that does, with its own limits.
- **The actors stand at the origin.** Bahamut's camera is position-independent (a `FixedCameraEffects`
  member), but an effect anchored to units will emit at different screen positions than in a real
  battle. Timing matched on the one calibrated cast; positions are not calibrated.
- **No battle camera, no `.seq` layer.** Before an effect's camera takes over (Bahamut: before f58), the
  game shows the battle camera (H 300 on f11–57 in all three captures); this host shows the plugin's idle
  state (H 512). Under SFXRework the outer text
  sequence owns sounds, fades and damage. The host logs what the *program* asked for, not what Unity did.
- **Random state.** Runs are deterministic from a fresh process. The game's generator state at cast time
  is not, so `rand()`-driven motion (shakes, particle jitter) differs from any given cast. The first
  effect a launch plays is the exception the logs show: it matches the headless run on nearly every frame.
  It is more than motion: which CLUT a particle is drawn through, and on a few pages whether the page is
  read at all, is a roll (*The dice*, above). One run holds one roll's reads, so the censuses the kit
  is built from are several rolls (`--roll N`), combined; that is still a sample of the dice.
- **Who casts is an input.** `--caster player` (the default) or `enemy`. An enemy's effect played as a
  player's runs on another timeline (Goblin Punch: 9 frames later). The corpus does not say which effects
  are whose; the census runs every container as a player's cast. Measured over all 372
  (`census-skip-channel-enemy`, every one completes): as an enemy's cast 348 run 5 to 17 frames sooner
  (299 of them exactly 9) and 24 keep their length; the blit destinations are the same cells on all 372
  and the sampled reads differ on 3. So the caster moves frame numbers and not cells.
- **x64 only.** The x86 plugin is a different file (sha `8635255d…`) and needs a 32-bit Python. It is
  unpinned.
- **Calibrated on twelve containers, not 372.** HX1/HX1b calibrate Bahamut's timing and view matrix. The
  cast battery (`tier-w/CAST-BATTERY.md`) then compared the game's own probe log with the host on nine
  live summon effects: every texture key the game drew is one the host drew and the other way round (one
  one-frame key on Madeen aside, and one key a single cast did not draw), the renderer port reproduces
  the command buffer on 1,266 of 1,266 depth-matched frames, and all 222 of the draw census's rows there
  are confirmed in game. Three pre-recorded effects are aligned only. All twelve align at offset 0.
  Every other container is still trusted because it runs the same plugin through the same host.

## Provenance

The plugin is the user's own DLL. It is copied from their install into `<SCRATCH>\headless-bin\<sha12>\`
and loaded in a throwaway process: never committed, never redistributed, never patched. Containers come
from the user's install or the local SCRATCH extraction. Everything a run derives from a stock
container (per-frame tables, the census, run JSON) is written under SCRATCH only, and `_refuse_repo_path`
refuses an output path inside the repository. The committed files are the host, the gates and the
tests: code plus counts, with zero Square Enix bytes.

## What it unlocks next

- **An empirical edit surface for `summon-reskin`.** The census's sampled cells and executed blit
  destinations give Tier W's static depth attribution (channels P/G/H/A, `linear-add-v1`,
  `ORDER_UNMEASURED`) a measured counterpart for all 372 containers. Diff the two before trusting
  either.
- **Offline verification for every in-place edit.** Run the edited container and diff its primitive
  stream, camera and slot against stock (HX4 is the pattern).
- **A real lint for native containers.** The native-slot lane was deferred behind an unrecoverable hang;
  here a hang is just a timeout.
- **HLE op tracing.** Hook the interpreter's dispatch inside this process to log every op call per frame.
- ~~**A draw-side depth for the target's feeders.**~~ **DONE — CHANNEL D.** `run` now also records,
  per indexed cell, the CLUT each fragment was read through (`visible_cell_cluts` /
  `render_target_cell_cluts`). `routes --only <the 66 target containers> --out .../feeds` reproduces
  `render_target_cells` exactly and splits each by CLUT. The kit carries the split
  (`render_target._FEED_CLUT_ROWS`) and hands a feeder out at its drawn depth behind
  `acknowledge_drawn_depth`. 14 of the 22 refusals now name a paintable cell, and
  `tier-w/drawn_feed_prerun.py` shows a repaint of one reaching the screen through the target
  (gates `tier-w/drawn_gates.py` D1-D6).
- ~~**The screen draws.**~~ **DONE — THE DRAW CENSUS.** `routes --draw` renders every frame of all 372
  containers (about 38 min at 8 jobs, SCRATCH `headless/raster/screen`, 0 errors) with `run --trace`'s
  SOURCE TRACKER armed: every VRAM halfword remembers the container offset its LoadImage took it from,
  carried through MoveImage and DR_MOVE, and every fragment that samples a texel (before the cutout test,
  changed pixel or not) is booked against that upload and its 128-row band (`read_sources`, `loads`).
  `tier-w/screen_gates.py` charges each upload's reads to the kit page holding those bytes; the kit carries
  the result (`summons/draw_census.py`, 2,598 rows) and channel D reads it per page. (These are the
  first census's figures. Since the re-census the folders are `screen-skip-channel` and its `-rollN`
  siblings, the table has 2,603 rows and channel D hands out 1,668 pages; see the last items below.)
  - ★★ **It found a kit defect first.** Charging reads to pages failed for 1.2 G fragments that
    straddled two pages, and the uploads said why: **the kit put 943 of 2,531 id-0 page cells 380 to
    1,984 bytes too early.** The engine never splits a 64×128 upload unit across the id-0 / id-1
    boundary; it skips id-0's 0x55 sector pad and starts the unit at id-1. Fixed in
    `reskin.scenery_pages` (THE UPLOAD WALK); gate C1 holds the page map to all 2,648 measured uploads,
    the old cursor as its falsifier (914 missed).
  - On the fixed map: 89 of the 289 default-surface pages are read at another depth (78 indexed: the
    drawn-conflict gate refuses an edit there, key `acknowledge_drawn_conflict`); channel D hands out
    1,665 pages in 329 containers; 41 of the 187 the feeds alone handed out are read on the screen at a
    second depth and no longer emit. ef383 `cell.s0.x448_y256`, painted with the key, changes 36 of
    36 frames through its own screen draws (`drawn_feed_prerun.py --screen`).
- ~~**The opening divergence.**~~ **FOUND**: the request's `flgs` bit 0 (*The opening and the frame
  offset*, above).
- ~~**Re-run the censuses under the fixed request.**~~ **DONE** (2026-11-29, `tier-w/RECENSUS.md`). All
  five censuses, 372 containers each, 0 errors, in `-skip-channel` folders beside the old ones. Diffed
  (`tier-w/recensus_diff.py`): 264 containers end 1 to 21 frames sooner and 108 keep their length; the
  burst's 356 reads on 278 containers are gone and were no kit row; no route, target, feed or refresh
  row appears or disappears; 109 of 181 route rows and 47 of 66 targets are 19 frames sooner; the
  executed copies still equal the static bands halfword for halfword. Two draw-census rows and fourteen
  CLUT rows moved for another reason: *The dice*.
- ~~**Regenerate the kit tables.**~~ **DONE: THE UNION OVER ROLLS** (2026-11-29, `tier-w/RECENSUS.md`
  sections 8 to 13). The owner chose several rolls combined over one. `raster.py run / routes --roll N`
  and `stale_census.py --roll N` start a run from roll N's state of the generator (roll 0, and no
  `--roll`, is the fresh process; pinned build only). Every census was run under rolls 0 to 3, 372
  containers each, 0 errors. No route, target, feed, flipbook-tile or refresh key depends on the roll,
  so those tables carry roll 0's figures. The draw census does: 15 containers have a row some roll
  lacks, and `tier-w/deep_rolls.py` ran those under 16. The tables are the union (a row is in if any
  roll read it, with the counts of the first roll that did and a mask of the rolls): 2,603 read rows and
  3,432 CLUT rows, against 2,596 and 3,419 from roll 0 alone; no row of the old tables is lost. Rows
  only one roll saw: 3 and 6 after four rolls, 1 and 1 after the deep rolls, so it is a sample and the
  kit says so. `tier-w/regen_census_tables.py --write` rewrote every census table through each gate's
  own re-derivation, and `tier-w/census_dirs.CURRENT` is the new generation. For an author nothing
  moves on the default edit surface; with the drawn-depth key four pages are newly handed out, one is
  newly refused as read at two depths, and seven export in another palette (`RECENSUS.md` section 12).
- ~~**A check of the union from the game.**~~ **DONE** (`tier-w/cast_log_check.py`, gate C10). Every
  read the 16 archived probe logs show (34 casts of nine effects, 559 reads on the scenery surface) is
  in the tables at the log's grain: 536 in the draw census, 23 routed 15bpp, 0 missing. None of the nine
  is an open container, so the check has not yet been given a cast whose roll matters.
- ~~**A cast of an open container, logged.**~~ **DONE** (2026-11-29, `tier-w/open_container_cast.py`,
  `RECENSUS.md` section 11a). Nine casts of ef294 in two launches: no read missing against the union
  (18 logs, 43 casts, 620 reads). The read its refusal rests on was made by all eight casts that
  followed another effect and not by the one that was the first effect of its launch, which shows
  exactly roll 0's rows and frame counts. Held to roll 0's rows alone, eight of the nine casts show a
  read the table lacks. The other fourteen open containers are unlogged. To log one, note that none of
  the fifteen asks for the camera in its stock player sequence, so at Battle Speed 3 and up it is
  pre-recorded and the probe writes no MESH or UVR row: cast it through a private wrapper folder as
  that script does.
- **More rolls where the corpus-wide four agreed.** 357 containers were never rolled past four. A
  container can agree on four rolls and still differ on a fifth (ef072 and ef311 did under the old
  request).

## Files

| File | |
|---|---|
| `sfx_host.py` | the host, the child-process runner, the census, the CLI |
| `hx_gates.py` | the calibration gates HX0–HX7 |
| `test_sfx_host.py` | 29 tests; one is install-gated and says why it skips |
| `seed_probe.py` | the generator's state word set before the effect starts: which reads are the dice's |
| `test_seed_probe.py` | 4 tests on the probe's arithmetic (no plugin) |
| `raster.py` | the managed-renderer port: run / diff / routes / calibrate |
| `rx_gates.py` | the calibration gates RX0–RX4 |
| `stale_census.py` | the refresh census: every copy joined to the reads that see it, with its falsifier |
| `test_raster.py` | 32 tests on synthetic primitives and the gate scoring; one is install-gated |
