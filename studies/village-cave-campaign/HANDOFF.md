# Black Lantern Village (the Hollowmere study): handoff for a future session

Written 2026-12-08, after the art passes, the follow-up passes, the depth-sliced front pieces and the rename. Read the
study's `README.md` first (`## The campaign`, `## What is left`), and the repo's `CLAUDE.md`. The campaign is eleven
rooms, fields 31600-31610, plus the boss battle 31611 (`HM_WARDEN`). **In the game the village is called Black Lantern
Village** (the owner's name); "Hollowmere" and the `HM_` deploy prefix are only the study's working names.

## The owner's playthrough notes (their words, then what is known)

The owner played it through. These are their findings. **Notes 1, 4, 5 and 6 are FIXED (2026-12-08, the
`village-handoff-fixes` session): each says what was found and what changed. Notes 2 and 3 are still open.**
The four fixes were checked in the real game by the harness, 19 of 19 checks (`blockout/check_fixes.py`; README
`## The first playthrough's notes` has what each check measured). What the harness cannot judge is feel: whether
the choice popping at once, and the moogle's menu coming back, read right to the owner.

### 1. The Elder's choice list prints slowly -- FIXED (a kit default)
*Stock, checked:* every stock choice window prints at once. All 1,313 `[CHOO]` entries in the US field text (all
64 text blocks) carry `[IMME]`, the tag that pops a window fully drawn; none types on. The kit wrote the tag only when
a `[[choice]]` said `instant = true`, so every kit choice typed at the player's text speed.
*Fix:* `instant` now defaults to true for every choice-shaped window the kit writes (`[[choice]]` and the `[ate]`
menu); `instant = false` types it on. `content/text.py` `choice_instant`; `ff9mapkit/docs/FORMAT.md`. An option's
reply is ordinary dialogue and still types. HM_ELDER redeployed.

*The note as first written:*
*Owner:* the Elder's choice list prints its text slowly, instead of quickly or instantly like usual choices.
*Review to confirm stock behaviour before changing anything:* does a stock FF9 choice window (a `[CHOO]` list) print its
options at once, or at the player's text speed? Read a real field with a choice (the Inn's "Buy/Sell" shop prompt, a
yes/no in Dali) in the game, and the stock `.eb`/`.mes` for how the window is opened.
*Where:* the Elder's `[[choice]]` is in `HM_ELDER/hm_elder.field.toml`; the kit compiles it in
`ff9mapkit/ff9mapkit/content/choice.py` (the prompt and option text are assembled in `build.py`, as that file's header
says: `[CHOO][MOVE=18,0]` rows). Suspects: the window is opened with `WindowAsync`/`WindowSync` in a mode that animates
the text, or the text carries no instant-print code. If stock prints instantly, find the code or window mode stock uses
and make the kit's choice windows do the same for every field (not only here).

### 2. The boss can be talked to; make it the FFIX classic entrance
*Owner:* you can walk up and talk to the boss (a "..." dialogue). Instead: when the player walks close (and move the
trigger CLOSER to the entrance than it is now), the camera pans up to the boss and the boss theme plays. Disable player
movement and interaction during this, so they cannot walk up and talk. After the dialogue, before the fight starts, the
boss does one of his animations.
*Where:* `HM_LAIR/hm_lair.field.toml`. The approach is two event bands (`warden_wakes`, the south band, raises the
`[behavior]` public flag `wake` = 14867; `warden_story`, the north band, writes `boss_down`); the Warden is an `[[npc]]`
with a `[[behavior.unit]]` whose branches show the war cry (an announce), then fire `battle = 31611`. The boss's `[[npc]]`
has a talk handler (the "..."); remove it or the NPC's collision for the talk, and lock the player for the sequence.
*Tools that already exist:*
- the camera pan: the photo-mode study (`studies/photo-mode/PLAN.md`; memory `project-ff9-photo-mode`) is the kit's
  first field-camera pan, proven in-game. READ it before writing camera `.eb`.
- movement and control locks: memory `project-ff9-movement-locks` (there is no engine dialog lock; a script must
  `DisableMove`/`EnableMove` and block the press).
- a cutscene with several actors: `[[cutscene]]` and memory `project-ff9-cutscene-multiactor` (one conductor function).
- the boss theme is already set for the battle (`[[battle_bgm]]`, song 35); playing it on the approach needs the field
  music call (memory `project-ff9-verbatim-music`: BGM needs PLAY and LOAD).
- an animation for the boss: the NPC's own clips (memory `project-ff9-npc-anim-autoresolve`: a model's own animation
  family).
Mind the existing fight-restart behaviour (items 4 and 5) when you rebuild the approach: the trigger, the war cry and
the battle start should become ONE sequence that sets its own once-flag.

### 3. The boss model differs in battle: use Prison Cage for both
*Owner:* the boss model is different in battle. Prison Cage (the existing field model) is a good choice for the actual
boss too.
*Where:* the field NPC is Evil Forest's plant beast (the field model, `HM_LAIR/hm_lair.field.toml`, `[[npc]] Root Warden`),
which is the Prison Cage. The BATTLE is `scene 31611 HM_WARDEN`, a fork of stock scene 326 (Gizamaluke, `BSC_GZ_E014`) on
its own battle map `BBG_B316` (`HM_WARDEN/battle.toml`, `blockout/battle_arena.py`; README `## The boss arena`), with
Gizamaluke left as a stand-in on the owner's word ("leave it for later"). The work: fork Prison Cage's stock battle scene
instead (find its scene id with `ff9mapkit encounters` / `battle.locate`, or the Evil Forest boss fight), keep the
custom arena `BBG_B316` and the boss theme, and give it stats a New Game party can beat (Gizamaluke cannot be beaten
by one). Skill: `authoring-ff9-battles`; memory `project-ff9-battle-tuning`, `project-ff9-battle-backgrounds`. A Warden
that is a Prison Cage in the field and in battle also makes the field picture's arena match honest.

### 4. The boss does not disappear after the fight until the lantern is taken and the field reloaded -- FIXED (with 5)
*Fix (4 and 5 together):* a `[behavior]` battle can now say what the field writes when the battle RETURNS:
`do = { battle = 31611, after = { set_flag = [8801, 1], raise_flags = ["beaten"] } }` (`ff9mapkit/docs/BEHAVIOR.md`).
The engine has already stepped past the Battle op when it leaves for the battle scene, so the same routine resumes
on the next op when the fight is over; the writes sit there. `boss_down` is set by the win itself, and `beaten`
makes the Warden's top branch `die` on the next tick, so he is gone as the room fades back in. The second walk band
(`warden_story`) and its once-flag (8794) are removed. HM_LAIR redeployed. What is NOT changed: the trigger band's
place, the war cry, the talk "..." (all note 2), and the fight itself (note 3).

*The note as first written:*
*Owner:* the boss model stays after the fight until you take the lantern and reload the field.
*Known cause (README `## What is left`, and the header comment of `hm_lair.field.toml`):* the Warden is always created and
removed by an `[[on_entry]]` that sets the behavior's `beaten` flag (14868) when `boss_down` is set, and an after-battle
return restores objects rather than re-running `Main_Init`, so nothing removes him until the room is entered again. A
behavior `die` chained after the battle was NOT wired (it could race the battle's own dispatch).
*Fix directions:* handle the after-battle re-entry (`Main_Reinit`, entry-0 tag 10; memory `project-ff9-encounters`:
"clones need tag-10") so the Warden is removed on return; or restructure it as the new single sequence from item 2.

### 5. If you do not pick up the lantern you can leave and fight the boss again -- FIXED (see 4)
*Owner:* if you do not pick up the lantern, you can leave the field and fight the boss again.
*Cause (known):* `boss_down` (8801) is written by the NORTH band (`warden_story`), "the step after its battle starts"; it is
NOT written by the battle's outcome. After the fight the player stands south of that band, so leaving the room before
crossing it leaves `boss_down` clear and the south band wakes the Warden again. (README: "`boss_down` is set by the walk
band just past the battle trigger, not by the battle itself.")
*Fix:* set `boss_down` when the battle is WON (the after-battle path, as item 4), not by walking. A boss battle cannot be
fled and a loss is a game over, so on return the win is certain: write the flag there. Keep the `stone_taken` flag as it is.

### 6. The save moogles: the save menu does not return to their dialogue -- FIXED (a kit default)
*Stock, checked:* the owner is right. In stock field 300 (Ice Cavern/Entrance, the stamped save-moogle script)
every row of the moogle's menu -- the save itself, a declined "Save, kupo?", the tent, Mognet, the shop, the party
screen -- jumps back to the menu window; only Cancel ends the talk. There is no closing line: the menu is simply up
again. (The moogle-LESS save point, field 2919, is the other way: its menu closes after a save.)
*Fix:* a `[[savepoint]]` with a moogle (the default) now does the same on both its interact points, the moogle's
talk and the press zone. `ff9mapkit/docs/SAVEPOINT.md`. `moogle = false` still closes after the save, as stock's
does. HM_INN and HM_MOUTH redeployed. Not done: stock's chime on each menu display, and its cursor remembering the
last row picked.

*The note as first written:*
*Owner:* the moogles have a non-stock quirk: you do not exit the save slot select menu back into their dialogue; when
you exit, the dialogue has already ended.
*Review to confirm stock behaviour:* in a stock FF9 save-moogle scene, does the "Kupo! ... save?" prompt stay up while the
save menu is open and return to a closing line after it, or does the prompt close first? Watch one in the game and read the
stock field's save-moogle script (memory `project-ff9-savepoint`: the real flow is `Menu(4,0)` opcode 0x75; the moogle
cluster is cosmetic).
*Where:* the kit's `[[savepoint]]` (`content/savepoint.py`): the action function is `DisableMove; Menu(4,0); EnableMove`, with
the prompt text in `savepoint.prompt` (Cliff Hollow: "Kupo! It's awful dark in that cave, kupo. Rest a while first?";
the Inn's save point has none). The prompt is shown, the menu opens, and nothing follows it. If stock re-enters the dialogue after
the menu, add a closing line (and keep the window open across the menu) in the kit so EVERY field's save point matches.

## Notes from the session that made these rooms (nothing the owner asked for, but a future session will want them)

**What exists now.** All eleven rooms have a first art pass (Opus 5.5) AND a follow-up pass (Fable 5.2); each room's section in
`README.md` has a `#### Follow-up pass (Fable 5.2)` with what was found, the check rows, the in-game frames and what is
still weak. Every room's front pieces are cut into depth slices (README `### Depth-sliced front pieces`; `artpass/slices.py`).
The text can be edited through `textedit.py` (README `### Editing the text`; export, apply with a dry run).
The campaign was also given its in-game name, Black Lantern Village, with the owner's 28 text edits applied.

**Still open, in rough order of value for a showcase video:**
- No lit-village look anywhere. After `stone_returned` the story says the lanterns are lit again, but every room still has its
  dark picture. Needs a second plate (or additive light layers) per village room, gated on the flag; the Square and Pond Lane first.
  The Square matters most: the story now ends there, at the shrine, with "The lantern is lit again." in front of an empty cage.
- The Square's inn sign reads as a lit lantern at a glance (its painted pane comes out pale; two attempts to darken it failed),
  and its pump reads as a plank.
- The stone still glows in the Root Chamber after it is taken: the room has one look.
- The field Root Chamber now has floor roots and six dead lanterns the battle arena lacks (README `## The boss arena`): the
  arena may want a re-bake (the owner's call).
- Plan changes recommended and not made: `SHOPKEEPER = (940, 40)` in `blockout/plans/inn.py` (centres him in his aisle; optional).
- The Elder's House is lit at DUSK (cold and blue), a later hour than the daylit Pond Lane outside it. Say if the two should match.
- The inn dialogue now mentions firewood while its art has oil cans (the owner said the oil cans are fine).
- A depth-slice caveat: a piece that carries a lit lamp with its own additive light layer must be kept whole
  (`finish.py --slice-keep <piece>`), or the lamp covers its own glow.
- The kit-level version of depth slices for hand-painted layers (no depth pass) is proposed in the depth-slice session's
  report but NOT built: a `[[layers]]` option with a foot and a height, cut into bands at build (`build.py` `build_overlays`
  and `scene/layerslice.py`); about a day; right for posts, trunks, spires, wrong for tables and arches.
- The first-entry width offset (about 22 screen px on a first entry after a room of another width) was a bug of our own engine
  patch `s23`, mended by `s174` (`memoria-patches/README.md`). Stock Memoria never had it.
- Shipping: ids 31600-31611 are in the dev scratch band and should move to the shipped band (4000-9899, avoiding 9000-9012);
  the campaign's story flags share the live opening campaign's lane, so the two cannot be in one playthrough as they stand.
- Not played end to end by the owner except in their own playthrough just now; the findings above are all they sent.

**How to work on it** (all in the README): render and finish a room with `artpass/<key>.py` and `artpass/finish.py`; run
`blockout/run.py --room <key> --only rewire,build,lint,probe`; deploy in place with
`py tools/deploy_field.py <field.toml> --id <id> --name <HM_NAME>` (both flags always); photograph with
`HM_ROOM=<key> py tools/play.py studies/village-cave-campaign/artpass/probe.py` (the bench guard waits while any session runs
pytest; never bypass it). A text-only change needs no render, only a deploy. After changing a field's logic, the harness
walkers (`blockout/walk_all.py`) check every arrival and door.

**The cloud lane.** The middle of an art pass (render and finish) can run in a Linux cloud session with no game install
(README `## Splitting an art pass between a cloud session and this PC`; `tools/cloud_artpass_setup.sh`). Measured: a 160-sample
render of the Square took 18 min on 4 cloud vCPUs against about 5 min on the PC's GPU.
