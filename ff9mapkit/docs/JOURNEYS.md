# Journeys — multi-campaign arcs (the journey schema reference)

> **In the Workspace:** **New Journey…** creates one and [tutorial 07](tutorials/07-gui-journey.md)
> walks it through deploy. This page is the `journeys.toml` schema reference underneath it.

> **Status (updated 2026-06-13):** schema **ADOPTED**; the GUI's forward-compat display held
> (no change needed — the only `_journey_label` touch-point was never hit). **`gen-hub` is BUILT + shipped**
> — the single-field / single-campaign form (a bare-int `entry` + a `[hub]` table + a hub-side
> `set_scenario`); two journeys ship (Dali → field 4100, Treno → field 4501, both verbatim fields). The
> **multi-campaign assembler** (`campaigns` / `[[journey.link]]` / `[journey.seed]`) is **BUILT + ★ IN-GAME
> PROVEN** (`ff9mapkit/journey.py` + `lint-journey`/`assemble-journey` + `ff9mapkit deploy-journey` —
> load/resolve/lint/hub-emit + the deploy orchestration & playbook; see §9): a forked Ice Cavern → Ice
> Cavern/Outside arc, the cavern boundary warping campaign A into campaign B (2026-06-13) — BOTH link
> mechanisms now proven in-game: `field_remap` (a portal/scripted seam's `Field()` retargeted) AND
> `worldmap_inject` (the elided **world-map leg** — an overworld `WorldMap` exit body-replaced with a
> `Field()` warp). **The assembler is COMPLETE.** This doc is the journey schema reference + job list.
>
> **Ownership split:** the journey layer owns the World Hub + `gen-hub` + the assembler + the hub
> player-rig; the starting-state levers (`[startup]`/`[party]`/flags) own scenario/party/flag seeding and are
> the single composition owner for starting-state/New-Game. The GUI only *surfaces* the hierarchy. A journey
> is data that **composes** those seed levers.

---

## 1. Concept

A **journey** is a complete playable arc = **one or more chained campaigns**, picked at the World Hub.
Today a `campaign.toml` (`import-chain`) is a connected slice of fields; a journey sits **one level up**:
it names an ordered set of campaigns, says where the player **starts**, seeds the **starting story state**,
and defines how each campaign **hands off** to the next.

Worked example — **Evil Forest → Ice Cavern** (consecutive in FF9: escape the forest → world map → the
cavern). As a single journey, the inter-campaign world-map segment is **elided** to a direct field warp
(a journey chains
campaigns by a `Field()` warp from one campaign's exit to the next's entry, not by a real overworld leg).

Two shapes the hub can offer (both valid; the schema covers both):
- **A — separate journeys:** the hub menu lists *Evil Forest* and *Ice Cavern* as two pickable arcs (each
  one campaign). This already fits a 1-campaign journey.
- **B — one chained arc:** a single *"Escape to the Ice Cavern"* journey that plays Evil Forest then hands
  off into Ice Cavern. **This is the new model below.**

---

## 2. Schema — `journeys.toml`

A `journeys.toml` is a **`[hub]` table** (how the selector field presents) plus one or more
**`[[journey]]`** rows. There are **three journey forms, simplest first — `campaigns` is NOT mandatory**:

| Form | `entry` | What it is | Who builds it |
|---|---|---|---|
| **Single field** | `entry = <field id>` (bare int) | one verbatim field (the shipped Dali 4100 / Treno 4501) | `gen-hub` — **BUILT** |
| **Single campaign** | `entry = <field id>` of a member | one `campaign.toml` slice | `gen-hub` — **BUILT** |
| **Multi-campaign arc** | `entry = { campaign, field }` + `campaigns = [...]` | chained campaigns | the **assembler** — BUILT + ★ IN-GAME PROVEN (§9) |

```toml
# journeys.toml -- the World-Hub registry.  `ff9mapkit gen-hub journeys.toml` emits the selector field.

[hub]                                  # how the selector field itself presents (gen-hub consumes this)
name         = "WORLD_HUB"
id           = 4500
borrow_bg    = "GRGR_MAP420_GR_CEN_0"  # a real room as the backdrop (any area >= 10 field)
area         = 21
borrow_field = 950                     # the real field this room IS (gen-hub --extract-camera caches its camera)
camera       = "camera_hub.bgx"
prompt       = "Kupo! Which journey will you take?"
stay_text    = "Stay here, kupo..."    # the trailing no-warp (cancel) row
player_model = 220                     # walk the hub as a Moogle (220 = the save moogle)
player_spawn = [404, 127]
narrator       = "Stiltzkin"
narrator_model = 212                   # Stiltzkin's real rig (GEO_NPC_F3_MOG)
narrator_pos   = [600, 127]                # clear of the spawn: an NPC and the player need 152 apart
# entry_settle = 45                    # optional FRAMES held black on entry (hides the smooth-cam warp-in
#                                      # ease; default 45, 0 = off; true/false = default/off; "auto" = computed
#                                      # from the spawn's warp-in delta at build time)

# --- the SHIPPED form: one row per journey, a bare-int entry + an optional hub-side beat ---
[[journey]]
id    = "dali"                         # stable slug (hub-choice key + seed namespace)
name  = "The Village of Dali"          # the pretty menu label
entry = 4100                           # a FIELD ID -- warp straight here (a verbatim fork OR a campaign entry)
set_scenario = 2600                    # HUB-SIDE beat, set on the row right before the warp (gen-hub uses this)

# --- the multi-campaign ARC form (assembler BUILT + ★ in-game proven, §9): campaigns + links + a seed ---
[[journey]]
id        = "escape_ice"
name      = "Escape to the Ice Cavern"
campaigns = ["evil_forest", "ice_cavern"]                       # ORDERED folders, each with a campaign.toml
entry     = { campaign = "evil_forest", field = "EVF_START" }   # member NAME (preferred) or field id
set_scenario = 0                                                # optional hub-side beat (coexists w/ the seed)

  [journey.seed]                       # DESTINATION-SIDE starting-state capstone the assembler applies on arrival
  scenario  = 0                        #   (a SEPARATE layer from the row's hub-side set_scenario)
  party     = ["Zidane", "Vivi"]       #   -> the [party] block
  # inventory / equipment per the [startup] / [start_inventory] / [[equipment]] capstone

  # MOD-GLOBAL player/ability balance (BaseStats / abilities / leveling), the SAME blocks a field.toml carries,
  # namespaced under the journey. Injected into the ENTRY member's field.toml at deploy (no new emitter); the
  # engine reads ONE Data/*.csv per mod, so this is per-journey-clean for a single-journey hub.
  [[journey.tuning.character]]         # -> BaseStats.csv
  character = "Vivi"
  magic     = 50
  [[journey.tuning.battle_action]]     # -> Actions.csv  (also: status / leveling / ability_gem / command_set / ...)
  action    = "Fire"
  power     = 40

  [[journey.link]]                     # how evil_forest hands the player to ice_cavern (the elided world-map leg)
  from = { campaign = "evil_forest", field = "EVF_EXIT" }       # the BOUNDARY member: a member NAME whose
                                                                #   onward seam is retargeted (`seam` = alias)
  to   = { campaign = "ice_cavern",  field = "IC_ENT" }         # the entry member of ice_cavern
```

**The two seed layers coexist — they are NOT one, and don't conflict:**
- **`set_scenario`** (flat, on the `[[journey]]` row) — the **hub-side** beat set on the selector field
  right *before* the `Field()` warp. This is what **`gen-hub` uses** today (cheap, one value).
- **`[journey.seed]`** (`scenario`/`party`/inventory) — the **destination-side** starting-state **capstone**
  the **assembler** applies on arrival into the arc (richer: party/bag/gear). A journey may set **both**:
  a hub-side beat to enter on, and a fuller capstone once inside.

### Rows generated by `story-seed --hub`

`ff9mapkit story-seed --chain <dir> --beat N --hub journeys.toml --entry <member id>` derives a whole
story seed for a chain of verbatim forks and installs it as one `[[journey]]` row, between
`# --- story-seed journey "<id>" ---` markers. Re-run the command to refresh a row; don't edit inside the
markers. The command also strips any per-member seed from the chain, so the members stay pure verbatim forks
and the hub pick is the only place story state comes from.

**Prerequisite:** `story-seed` reads `research/dominance_census.json`, which is not shipped. In a repo
checkout, generate it once with `py research/dominance_census.py` from the repo root (it reads your install);
`story-seed` finds it by walking up from the current folder, or takes `--census <path>`. An installed kit has
no `research/` folder, so this form needs a repo checkout.

A generated row can carry these keys:

| Key | What the pick does with it |
|---|---|
| `set_scenario` | sets the scenario counter to the beat |
| `set_flags` | `[{ flag, value }]` story bits, set (1) or cleared (0) |
| `set_words` | `[{ byte, value }]` 16-bit words; each row writes bytes `byte` and `byte + 1` |
| `party_remove` / `party_add` | party members; removes run first, then adds |
| `entrance` | the arrival entrance the pick writes before its warp; the entry field's own setup picks the spawn from it |

The pick writes them in the order of this table, then warps to `entry`.

**The rule: a row stamps the state stock holds when its own flow hands control into the entry** (the
member and its entrance). There are two phases:

- **Before the beat's advance** (the default). The room whose script writes SC := beat has not run that
  store yet, so its writes are left to it. The entry path still plays the advance. This is the row every
  earlier version produced, unchanged.
- **After the advance** (`--after-advance --entrance N`), **for a proven hand-over only**. Today that is
  one hand-over: Dali at SC 2600, the wake room (field 352) handing over into the inn lobby (field 351) at
  entrance 6. Every other one is refused (see **Verified only** below). The entry is behind one exit
  gateway of the advance room. Stock ran the advance in place, handed control back, and the player walked
  out through that exit. The row also carries:
  - `entrance = N`;
  - each read bit that holds one literal value on every path through every SC := beat store;
  - what the exit writes on its way to `Field()`, ignoring code that cannot run at that beat;
  - `party_remove` for each member the advance removes with `if PARTYCHK(c) RemoveParty(c)`. A re-add of
    that member that every path from the remove to the store passes cancels the remove; a conditional
    re-add is assumed not taken.
  Comments name every site. They also list the bits with no single value at the hand-over (see below) and
  the conditional re-adds.

**Flags.**

| Flag | Effect |
|---|---|
| `--entrance N` | adds `entrance = N`. Without `--after-advance`, an entrance that is an exit of the advance room is refused, because the entry lies after the advance. An exit whose warp into the entry cannot run at the beat hands nothing over there, so it does not count. |
| `--after-advance` | the post-advance row. Needs `--entrance`. Accepted only for a proven hand-over. |
| `--pre-phase-control` | with `--entrance`: the plain row, entered through the advance room's exit on purpose, as a calibration control. The row says so in a comment. Refused when the entrance is not such an exit, or together with `--after-advance`. |
| `--name` | the menu label. The default is the nearest milestone and SC, plus the phase or the entrance when one is given. |

The row id is `<chain>_<beat>`, plus `_e<N>`, `_post` or `_control`. A post or control row therefore never
replaces the plain row of the same chain and beat. The library call (`storyseed.hub_journey_toml`) uses the
same id by default. The four flags are refused without `--chain`, `--beat` and `--hub`.

**`--after-advance` refuses**, and never guesses:
- a missing or wrong `--entrance`;
- a beat no member's script advances to;
- an entry into the advance room itself, where stock hands back in place;
- an entry deeper than one exit of the advance room;
- an advance whose own run leaves the scene after the store (that scripted warp IS stock's hand-over);
- a party change after the store (a remove, an add, the Party menu, `SetPartyReserve`);
- a `RemoveParty` on the way to the store that is not `if PARTYCHK(c) RemoveParty(c)` on every path to it;
- a store the advance's own run makes after the SC := beat store that moves the scenario counter, or a
  stamped word, off its value (the same store at the beat's or the stamp's own value is kept, and noted);
- an exit that can re-set the scenario counter (an increment included), or a stamped word, at that beat;
- an exit whose warp into the entry cannot run at that beat;
- removes that would leave the party empty;
- any hand-over not proven in the game, however well it is modelled. This is checked last, so a hand-over
  the model cannot take is named for that instead.

A read bit that has no single literal value at the hand-over keeps the value the plain row gives it; it is
never guessed. When the plain row sets it (1), the row still stamps 1 and the comments list it as `kept at
the pre-phase value 1`; otherwise the row leaves it clear and the comments list it as `not carried`. Either
way the row may differ from stock on that bit, and the comment names it.

**Verified only.** `--after-advance` stamps a row only for a hand-over that has been proven in the game.
Today there is one: Dali at SC 2600, from the wake room (field 352) through its exit into field 351 at
entrance 6. The story-trace session `story-rung5b2` proved it: VERDICT PROVEN on state, latches, party and
walk (`studies/story-trace/PLAN.md`, F5c). The model accepts other hand-overs too, in Dali (354 at SC 2610
into 350) and across the game, but none of them has been checked in the game. Each one is refused (exit
code 1). The message names the hand-over (advance room, beat, entry donor field, entrance), lists the proven
ones, and says how to add one. The check runs inside the library, in the post phase every
`storyseed.hub_journey_toml` call takes, so the CLI and every other caller of it hit it. It has no flag
and no keyword. The one route past it is `storyseed.unproven_candidate_row`, which exists for step 1
below: it is library only (no CLI flag), its row is marked as a candidate, and a tripwire test fails if
anything outside the kit's tests and `studies/story-trace/` calls it.

**What a proven hand-over covers.** The proof covers the hand-over: the advance room, the beat, the exit
and its entrance, and so what that advance and that exit add to the row. The rest of the row still comes
from the chain you pass (the plain-row half, and which read bits the post phase carries), just as a plain
row does. The game checked the row built on the chain the evidence names; for Dali that is F5's 12-member
chain. On a smaller chain the same hand-over is accepted, and its row can differ (a chain of only 352 and
351 stamps no `set_words`).

**Adding a proven hand-over** takes two steps:
1. A story-trace session proves it in the game. A harness under `studies/story-trace/` builds the
   candidate row with `storyseed.unproven_candidate_row` (the same data the proven row will stamp; its id
   ends in `_candidate` unless you pass `slug=`, and its first comment says it is unproven) and installs it
   with `storyseed.update_hub_journeys`. That row, entered past the advance, must land on the state a
   traced stock walk hands over (the F5b/F5c protocol in `studies/story-trace/PLAN.md`).
2. A code change adds it to `storyseed.PROVEN_HANDOVERS`, keyed `(advance room, beat, entry donor, entrance)`,
   with that session's label, its PLAN.md section and the chain it proved as the evidence. The same change
   updates the pin in `tests/test_storyseed.py` (`test_post_phase_refuses_an_unproven_handover` asserts
   the exact list), adds a real-bytes test that the hand-over's row is the row proven in the game (like
   `test_real_dali_only_the_proven_handover_is_accepted`), and adds it to the list on this page.

`--pre-phase-control` builds a plain row and is not affected.

**Locations:** a **project-root** `journeys.toml` (above campaign folders, for arcs) OR one beside a
`campaign.toml` / in the world_hub dir (the shipped single-field/campaign journeys). The GUI reads both.

**`[[journey.link]]`** (arc form only) is the cross-campaign hand-off: `from.field` (alias `seam`) names
the **boundary member** of that campaign, the member NAME whose onward seam (kind overworld/portal/scripted
— `campaign.campaign_graph`) leaves the campaign; the assembler **rewrites that seam's target** to `to`'s
field after id assignment. One link per campaign boundary.

### Journey-global story flags (`[[flag]]`)

A **top-level `[[flag]]`** table in `journeys.toml` declares **journey-global** named story flags — the
**whole-game** tier, shared across **every campaign** of the manifest and propagated to every member by name
at deploy (so any field, in any campaign, can `requires_flag = "<name>"` it). This is the top of the
**flag-scope hierarchy**, all of which are the *same* global `gEventGlobal` bit array — only the *naming
scope* differs:

| scope | declared in | shared with | edit in GUI |
|---|---|---|---|
| field-local | `field.toml` `[[flag]]` | one field (e.g. a chest's opened bit) | the field's **Flags** tree section |
| campaign-shared | `campaign.toml` `[[flag]]` | every member of one campaign | campaign root → **Shared flags…** |
| journey-global | `journeys.toml` `[[flag]]` | every campaign of one journey | journey hub root → **Shared flags…** |

```toml
[[flag]]                 # journey-global: cross-campaign story state
name  = "met_quina"
index = 12000            # safe band [8712, 16048) AND above every campaign's flag window
```

Each index must be in the safe custom band **and ABOVE every campaign's auto-flag window** (so it can't
collide with a member's auto once-flags) — `lint-journey` enforces this and the unique-name/index rules.
Most shared state is **campaign-shared** (a campaign is a self-contained arc; cross-arc progression usually
rides the scenario counter); reach for journey-global only for a flag genuinely read across campaigns.

---

## 3. Data model

```
Hub       { name, id, borrow_bg, area, borrow_field, camera, text_block, prompt, stay_text,
            player_model, player_spawn, narrator, narrator_model, narrator_pos, entry_settle? }
Journey   { id, name, entry: int | Ref, set_scenario?: int,        # set_scenario = HUB-SIDE beat (gen-hub)
            campaigns?: [folder], seed?: Seed, links?: [Link],     # the ?-marked fields = the ARC form only
            exits?: [int] }                                        # DECLARED intended-boundary field ids: a forked
            #                                                        field's warp to one is the arc's edge (a deliberate
            #                                                        exit to vanilla / a not-yet-forked next zone), so
            #                                                        the leak lint stays quiet about it -- leaving only
            #                                                        the UNdeclared (real-bug) leaks, e.g. a grey ATE.
Ref       { campaign: folder, field: member_name | int }          # resolves to a global field id at assemble
Link      { from: {campaign, field}, to: Ref }                   # from.field = the boundary member (alias seam)
Seed      { scenario, party, inventory?, equipment? }             # DESTINATION-SIDE starting-state capstone
```

A `journeys.toml` parses to `{ Hub, [Journey] }`. The single-field/campaign form (bare-int `entry`,
optional `set_scenario`) is what `gen-hub` reads; the `?`-marked `campaigns`/`seed`/`links` are the arc
form, read by the assembler (`journey.py`, §4/§9). The loader is pure and tk-free (it mirrors
`campaign.load_campaign`), so it's headless-testable.

---

## 4. The assembler's responsibilities (COMPLETE + ★ in-game proven; see §9)

> The **single-field / single-campaign** path is already shipped by **`gen-hub`** (it reads `[hub]` + each
> `[[journey]]`'s bare-int `entry` + hub-side `set_scenario` and emits the selector field). This section is
> the **multi-campaign assembler** — the part that turns `campaigns = [...]` + `[[journey.link]]` +
> `[journey.seed]` into a deployable chained arc.
>
> **Status (2026-06-13): COMPLETE + ★ IN-GAME PROVEN.** Built in `ff9mapkit/journey.py` +
> `tools/deploy_journey.py` — #1 id-band disjointness (validated globally), #2 flag-window assignment
> (`build_campaign(flag_base=)` / `deploy_campaign --flag-base`), #3 link `.eb` retarget
> (`apply_link_rewrites`, BOTH link modes: `field_remap` + the overworld-seam **`worldmap_inject`** world-map
> leg, below), #5 hub emit, #6 deploy orchestration + the `deploy_journey` playbook, #7 the full journey lint.
> #4 (seed/CSV promotion) is reused from `deploy_campaign`. A real chained journey (Ice Cavern → Outside) was
> playtested in-game with both link modes firing. Detail in §9.

A `build_journey(journey, out)` / `deploy_journey(...)` that orchestrates the existing per-campaign tools.
The hard parts are **global-namespace** ones (EventDB/SceneData are global — distinct ids required even
across mod folders):

1. **Disjoint id bands.** Each campaign already takes `id_base, +1, +2, …` (`assign_ids`). Across a
   journey, the assembler must hand each campaign a **non-overlapping** band (custom 4000–9899, or scratch
   30000–32767; Int16 cap 32767). Reuse `campaign.validate_ids` per campaign + a cross-campaign overlap
   check.
2. **Disjoint flag bands.** Campaigns allocate `flags_per_field` flags from `flag_base` (`FIRST_SAFE_FLAG`,
   safe band ≥ 8712). The assembler gives each campaign of the file a flag window of its own, so no two clobber
   each other's `gEventGlobal` bits. A later journey starts at the next step of 1024 flags (16 rooms), so an earlier
   story can gain rooms without moving the numbers that saves of the later one hold. When a file has more rooms than
   there are flags (5952), a journey that no longer fits reuses the numbers of another one, and `lint-journey` says
   which. Dialogue text blocks work the same way, from 20000 in steps of 100, and are never reused.
3. **Cross-campaign link resolution.** After id assignment, rewrite the onward seam of each
   `[[journey.link]].from` boundary member to the assembled global field id of `to`. This is the
   "EVF_EXIT → IC_ENT" warp. (A seam whose
   target is in *another* campaign is exactly what a single campaign's graph can't express today — it's the
   journey layer's job.)
4. **Seed application.** Emit `[journey.seed]` as the starting-state New-Game capstone on the entry field
   (`[startup]`/`[party]`/…), and promote the start-state CSVs to the highest mod folder
   (`deploy_campaign` already does CSV promotion + aborts on cross-folder EVT/FBG name collision —
   `--allow-name-collision` to override; reuse that).
5. **World-Hub generation.** Emit the hub field's `[[choice]]` rows — one per journey — each
   `warp = <journey entry global id>` + the seed (`set_scenario` / party). Per journey the hub needs only
   `{name, entry id, seed}`. Then retarget New Game (field-70 override) → the hub.
6. **Deploy orchestration.** `deploy_campaign` each member campaign reversibly into the mod folder
   (disjoint ids), deploy the hub, wire New Game. Use `import-chain --name-prefix` to keep FBG/EVT names
   from colliding across campaigns (EVT/FBG names are one global namespace).
7. **Journey lint.** Campaigns exist + parse; id bands disjoint; flag bands disjoint; every
   `[[journey.link]].from.field` resolves to a real boundary member and `to` to a real member; `entry` is valid; the
   seed is range-checked (scenario/party/items). Mirror `campaign.lint_campaign`'s shape `(errors, warnings)`.

---

## 5. The GUI display contract (DONE, forward-compatible)

> **Update (2026-06-18):** the Workspace now also **authors the multi-campaign arc incrementally** — the
> bottom-up "fork a region at a time → faithful chain" loop (the base game has no World Hub; the faithful
> recreation is New Game → opening → a chained arc). **New Journey ▸ Multi ▸ Pick FF9 regions…** seeds the arc
> from the catalog (renders `refarc.render_arc_journey_toml` → the fork playbook + entry/link templates), and a
> multi-campaign journey gains **Add region to arc…** (overview button / journey tree context / Ctrl-K palette →
> `refarc.append_region_to_arc`): it appends the region to `campaigns`, allocates a **disjoint id band**
> (max existing playbook band + `ARC_ID_SPAN`) + a unique name-prefix/mod-folder + the chain flag width, appends
> the `import-chain` line to the header playbook (so the Fork panel offers a Fork button), and drops a commented
> `[[journey.link]]` template. The entry member is filled by **Fill entry from forks**
> (`reconcile_arc_journey`) after the regions are forked; the cross-campaign links auto-wire at deploy. So: *seed → grow → fork each → reconcile → deploy.*
> At deploy time the **Build & Deploy** journey panel (and `ff9mapkit deploy-journey --newgame {none,hub,entry}`) picks
> where New Game lands: **none** (reach the hub via the debug menu (~)), **hub** (the selector menu — `retarget_newgame_warp`,
> seamless), or **entry** (STRAIGHT into the opening field, no menu — `wire_newgame_from_stock`, keeps the real
> opening FMV; single-journey arc only, since a multi-journey hub has no single opening). For a faithful single-arc
> recreation, **entry** is the base-game-true front door.

The PySide6 Workspace also **displays** a journey when one exists:

- It reads a `journeys.toml` **beside** the open `campaign.toml` *and* **one level up** (project root).
- A journey **matches the open campaign** when the campaign's **folder name is in `campaigns`** (the
  multi-campaign form) **or** its `entry` field id names one of the campaign's members (single-campaign).
- On a match, the breadcrumb shows `◆ <journey name> ▸ ▣ <campaign> ▸ ● <field> ▸ ▸ <object>` and the
  navigator nests the campaign under a journey root. No match → honest `campaign ▸ field ▸ object`.

So the instant a `journeys.toml` in this schema exists, the GUI lights up — **no GUI change
needed** beyond what's shipped. If the schema's field names change, the only GUI touch-point is
`Workspace._journey_label()` in `ff9mapkit/ff9mapkit/workspace/shell.py` (one method).

> **Validated (2026-06-13):** the schema was adopted and the GUI lit up with **zero changes** — the
> `_journey_label()` touch-point was never hit. The bare-int `entry = <field id>` form (the shipped Dali
> 4100 / Treno 4501 journeys) is matched by `entry in member_ids` and is already smoke-tested; the
> `campaigns`-list form is matched by folder name. All three journey forms display today.

**Possible follow-up (GUI, optional):** extend the navigator so a journey root expands to **all its
campaigns** (load each `campaigns` folder's `campaign.toml`) → each campaign's fields. Today the navigator
shows one campaign at a time; a multi-campaign tree is a nav enhancement, not required for the breadcrumb.

---

## 6. Decisions — resolved by the shipped `gen-hub`, vs still open for the assembler

**Resolved (gen-hub, shipped):**
- **`journeys.toml` location** — both: a **project-root** file for arcs, or the **world_hub dir** for the
  shipped single-field journeys. The GUI reads both.
- **`entry` form** — a **bare field id** is the shipped form (single field / campaign). For arcs,
  `entry = { campaign, field }` with a member **name** (resolved to an id at assemble).
- **Seed layers** — confirmed **two**: `set_scenario` (hub-side, gen-hub) + `[journey.seed]` (destination
  capstone, assembler). The starting-state levers stay the single composition owner of the capstone.

**Resolved by the assembler's offline core (2026-06-13; full rationale in §9):**
- **The elided world-map leg** — a bare cross-campaign `Field()` warp (the `[[journey.link]]`, realized at
  deploy time); no interstitial field for now. The link `from` names the boundary member (`field`, alias
  `seam`); lint flags a source with no out-of-chain seam.
- **One mod folder per journey, or shared?** Each campaign keeps its own `mod_folder` (from its
  `campaign.toml`); the assembler stacks them via `FolderNames` (as the shipped -sf / -ow journeys do). The
  hub owns the highest folder + New Game.
- **Replay / one-way** — one-way; New Game switches journeys (confirmed).

---

## 7. Prerequisites — you need the campaigns first

A journey references real campaigns. **Ice Cavern exists**; **Evil Forest must be forked**:

```bash
# needs the assets extra (UnityPy) + the game install; the Workspace's Import tab does the same
ff9mapkit import-chain <evil-forest-seed-field>   # forks a connected slice into one campaign.toml
# find the seed field id:  ff9mapkit list-fields evft   (Evil Forest's zone token; e.g. 250 = its entrance)
```

Then a minimal `journeys.toml` at the project root referencing both folders (§2) drives the assembler.

---

## 8. Ownership seams (collision rules)

- The **journey layer** owns this model + the assembler + the hub + the field-70 New-Game retarget.
- The **starting-state levers** (`[startup]`/`[party]`/scenario/flags) are what the seed composes — no
  parallel seed path.
- The **GUI** owns only *display* (§5).
- **Global namespace:** EventDB/SceneData/flag bands are global — the assembler is the *only* place that
  can guarantee disjoint id + flag bands across a journey's campaigns. That guarantee is the whole job.

---

## 9. Implementation status (assembler COMPLETE + ★ IN-GAME PROVEN)

`ff9mapkit/journey.py` + CLI `lint-journey` / `assemble-journey` + `tools/deploy_journey.py` implement the
**assembler** — the §8 namespace guarantee, the hub fold-in, AND the deploy orchestration (both link modes:
`field_remap` + `worldmap_inject`), fully unit-testable with no game install (`tests/test_journey.py`, 38
tests) and **proven in-game** (the Ice Cavern → Outside arc, below — both link mechanisms). The
schema is unified with the proven single-field hub journeys.

**The unified `journeys.toml`** — one file, `[hub]` (presentation, `ff9mapkit.hub`'s schema) + `[[journey]]`
rows that are **either** a *bare* single-field journey (the proven floor — `entry = <field id>`,
optional `set_scenario`) **or** the *multi-campaign* shape from §2 (`campaigns` / `entry = {campaign, field}`
/ `[journey.seed]` / `[[journey.link]]`). `gen-hub` builds **only** the bare rows (rejects multi-campaign);
`assemble-journey` resolves **both** (a bare row = the degenerate zero-campaign journey) and folds
`hub.render_hub_field_toml` in as its hub-emit step — one renderer, both paths.

**Built (offline, no game):**
- `load_journeys` — pure tk-free loader (mirrors `campaign.load_campaign`): `JourneyManifest{hub, journeys}`,
  `Journey{id, name, campaigns, entry: JourneyRef, seed: JourneySeed, links: [JourneyLink], set_scenario}`.
- `resolve_journey` / `load_campaign_plans` — resolve entry/link member names → **global field ids**, assign
  each campaign of the file a **disjoint flag window** and dialogue text blocks of its own (§4, item 2).
- `lint_manifest` — **the namespace guarantee**: every referenced campaign exists + parses + passes
  `lint_campaign`; **global id-disjointness** across every campaign of every journey + bare entries (one
  EventDB/SceneData namespace — all registered at launch, so a collision is a hard launch failure regardless
  of which journey is picked); per-journey flag windows fit below `KIT_STANDING_FLOOR` (bit 14664); no story flag is
  used twice, even where a room's file gives the number (a chest's `flag`, a campaign's `[[flag]]`); links resolve to
  real members + flag a non-boundary source; chain connectivity; entry valid; seed range-checked.
- `manifest_to_hub_spec` / `generate_hub` — emit the hub field.toml for bare + multi-campaign journeys.
- `render_journey_plan` — the read-only resolved view (`lint-journey --graph`).
- `build_deploy_plan` / `render_deploy_playbook` / `apply_link_rewrites` (+ `build_campaign(flag_base=)`,
  `deploy_campaign.py --flag-base`, `tools/deploy_journey.py`) — the **deploy orchestration**: each campaign
  into its own stacked mod folder at its disjoint flag window (`--no-warp`; the hub owns New Game), each
  cross-campaign link realized by byte-patching the boundary member's deployed `.eb` (all langs,
  revert-guarded), then the hub + New-Game retarget. `deploy_journey.py` (dry-run) prints the ordered,
  copy-pasteable **playbook** of these individually revert-guarded steps; its `--apply-links` executes the one
  journey-unique step (the link `.eb` patches). **Two link modes** (`_seam_remap` picks):
    * `field_remap` — a scripted/portal seam (one `Field(to_real)` op): `content.verbatim.remap_fields`
      retargets it → the next entry, length-preserving.
    * `worldmap_inject` — an **overworld** seam (exit-to-world-map: a `WorldMap` op, no field id, so nothing
      to retarget): `eb.edit.replace_function_body` swaps the boundary's tag-2 walk-out region handler for the
      proven field-109 gateway warp body (`Field(dst)` + arrival entrance), **reusing the region's existing
      map-edge zone** — no new entry slot, no zone authoring, no double-exit. This is the **elided world-map
      leg**: "leave to the world map" becomes "warp into the next campaign". A link `to.entrance` sets the
      arrival entrance; a boundary with no onward seam (or several `Field()` targets) is `none` (not wired).

**The §6 open decisions, resolved:**
1. **Location** — project root, campaign folders **relative to the journeys.toml** (`manifest.root`). A
   single-campaign demo beside its `campaign.toml` also works (folders are relative either way).
2. **Targets** — member **NAME** preferred (resolved to a global id at assemble); a raw id is accepted but
   lint **warns** (brittle to re-id).
3. **Elided world-map leg** — a bare cross-campaign `Field()` warp, no interstitial field. ★ DONE +
   IN-GAME PROVEN via `worldmap_inject` (body-replace the boundary's `WorldMap` walk-out region with a
   `Field(dst)` warp, reusing its zone — *not* a separately-injected region, which would risk a double-exit).
   The link `from` names the **boundary member** (key `field`, alias `seam`); a source with no onward seam at
   all is flagged `none` (nothing to wire).
4. **Seed** — `[journey.seed]` **IS** the starting-state capstone (the whole table is carried verbatim as
   `JourneySeed.raw`); no parallel mechanism. The hub also seeds `scenario` so the select path lands on the
   right beat.
5. **Mod folders** — each campaign keeps its own `mod_folder` (from its `campaign.toml`); the assembler
   stacks them via `FolderNames`. The hub owns the highest folder + New Game.
6. **Replay** — one-way; New Game switches journeys (confirmed).

**★ IN-GAME PROVEN (2026-06-13):** a forked **Ice Cavern → Ice Cavern/Outside** arc — `import-chain 300
--verbatim` (12 fields, 6200–6211) + `import-chain 312 --verbatim --max-fields 1` (1 field, 6300), each into
its own stacked mod folder at its disjoint flag window. After the playbook (deploy both `--no-warp
--flag-base`, then `deploy_journey --apply-links`), the cross-campaign link fires. BOTH link modes proven:
- **`field_remap`** — walking out the cavern **exit** (`JICE_IC_XIT`, 6211, a portal seam) lands in the
  **forked** Outside (6300): the boundary's `Field(312)` retargeted → 6300.
- **`worldmap_inject` (the elided world-map leg)** — walking out the cavern **entrance**'s WORLD-MAP exit
  (`JICE_IC_ENT`, 6200, a pure overworld seam — `WorldMap` op, no field id) lands in the forked Outside
  (6300): its tag-2 walk-out region body-replaced with the proven `Field(6300)` warp, reusing the region's
  own map-edge zone. So "leave to the world map" became "warp into the next campaign" (2026-06-13).

★ **Note:** `deploy_campaign` wholesale-replaces a folder, so `--apply-links` must run **last** and
be **re-run after any campaign re-deploy** (else the link patch is wiped — the symptom is landing in the real
target id). The playbook warns this.

**The assembler is COMPLETE.** Both polish items below are now BUILT (kit 0.9.87, offline-proven; awaiting an
in-game playtest of the one-shot path):
- **`deploy_journey --apply` (one-shot)** — runs the playbook in order (each campaign `--no-warp` at its
  flag window → the link rewrites → emit + deploy the hub field), capturing each sub-tool's own revert into
  ONE reverse-order `revert_journey.py` (in the reverts folder; the Build tab's **Revert journey** runs it). Fail-closed: any sub-step non-zero aborts after
  writing the partial revert. **New Game is NOT touched by default** — the field-70 override is SINGLE-OWNER,
  so forcing it would hijack an existing hub (e.g. a live World Hub); reach the new hub via **~ → Warp**, or
  pass `--wire-newgame` to opt into making it the New-Game landing. Ends by printing the manual FolderNames +
  relaunch steps (manual, outside the tool; edit `Priorities` to the same order in the same edit — the
  launcher rewrites `FolderNames` from `Priorities` at every Play click). `--apply-links` still runs only the link step (re-apply after a
  campaign re-deploy). **Pre-flight (step 0):** emit the hub + **auto-extract its `[hub] borrow_field`
  camera** (`assemble-journey --extract-camera` / `generate_hub(extract_camera=)`) and build-check it
  offline, so a missing camera aborts BEFORE any campaign is deployed — never mid-deploy after the campaigns
  + links have landed.
- **`[journey.seed]` capstone** — `journey.seed_to_field_blocks` translates the seed to the kit's
  `[startup]`/`[party]`/`[start_inventory]`/`[[equipment]]` blocks; `campaign.build_campaign(seed_blocks=)` →
  `apply_seed_blocks` merges them into the journey's ENTRY member in-memory before build (no forked-toml
  rewrite). **scenario + party** bake into the entry fork's own `.eb` (per-journey-clean, no collision; party
  drops Zidane). **inventory/equipment** map to the mod-GLOBAL New-Game CSVs (read once at New Game, SHARED
  across a hub's journeys) → lint **warns** they're single-journey-only + shadowed under `--no-warp`.
- **Per-journey starting items — DONE (scripted, no global collision):** add an `[[on_entry]]` block to the
  journey's ENTRY member field.toml: `items = [["Potion", 5], ["Tent", 1]]`, `gil = 200`, `flag = <N>`
  (an explicit once-flag in the entry campaign's window). It bakes `give_item`/`give_gil` into the entry
  fork's own `.eb`, **once-gated** (given exactly once per save) and optionally `requires_scenario`-gated —
  so each journey gets its own bag/gil with zero cross-journey leak (unlike the mod-global CSV). Equipment
  (auto-equip) has no scripted op yet → a follow-up; items + gil are the proven path
  (`content.onentry.on_entry_body` `item_pairs`/`gil`; `build._apply_on_entry`).
