# The in-game test harness

Drive a real running FF9 from Python: press buttons, read where the character is, read what the
dialogue box says, capture frames, and assert on all of it.

This lifts the project's oldest hard constraint. Before it, a change could be built, deployed and
photographed (`tools/game_snap.ps1`) but never *exercised* — so every behavioural claim cost a human
playtest, and "it built" was routinely mistaken for "it works".

> **It does not replace playtesting.** The harness answers *did the mechanism fire* — did the field
> load, did the flag set, did the chest give a Potion, did the character actually move. It cannot
> answer *does it feel right*, and it cannot see anything it was not told to look at. Feel, framing
> and art judgment stay with the human. This is the same lesson the gate suites taught: **a green run
> is a regression harness, not an oracle.**

---

## What you need

The harness is a **developer tool**: it lives in the repo, not in an installed `ff9mapkit`.

- **A repo checkout.** The driver is `tools/harness/` + `tools/play.py`, and the scenarios and suites are
  under `studies/test-harness/`. `tools/play.py` puts `tools/` on `sys.path` itself; a script of your own
  that does `from harness import Session` must add the repo's `tools/` folder to `sys.path` first. The
  driver also imports `ff9mapkit`, so run from the checkout (or with the kit installed).
- **Windows and an FF9 install** that the harness may launch and close. It refuses to start while another
  FF9 is running unless you pass `--attach`.
- **The Dream World IX custom engine with the harness agent, `s83`.** Some verbs need later patches too:
  `g.no_encounters()` needs `s94`, `g.world_reload()` needs `s170`, and `g.storytrace()` needs `s88`. An
  engine without one of them refuses that verb with a message. Which patches a given engine build carries
  is in [`memoria-patches/README.md`](../../memoria-patches/README.md); the run's `env.json` records the hash
  of the `Assembly-CSharp.dll` it actually drove.
- **For suites: `[Control] SoftReset = 1` in your `Memoria.ini`.** The recovery ladder between scenarios
  uses the soft reset, and Memoria's own default is 0 (see [the isolation contract](#the-isolation-contract)).
- **The bench fields a scenario warps to**, deployed and registered. A suite checks this before it launches
  ([the bench preflight](#before-the-launch-the-bench-preflight)).

---

## The two halves

| Half | Where | What it does |
|---|---|---|
| **Agent** | `memoria-patches/s83-harness-agent.patch` → `Memoria/Harness/HarnessAgent.cs` | Injects virtual controller input, publishes per-frame state, captures PNGs from inside the renderer. |
| **Driver** | `tools/harness/` + `tools/play.py` | Owns the process, sends steps, waits on state, records checks, keeps artifacts. |

They meet over these files in `<game>/x64/ff9harness/`:

```
arm            presence gates the whole mechanism -- no file, no harness
req.txt        driver -> game.  line-oriented text, first line `seq <n>`
state.json     game -> driver.  rewritten every other frame
events.jsonl   game -> driver.  append-only log of accepts, acks, shots, errors
story.jsonl    game -> driver.  the story-write trace (s88), only after `storytrace 1`
shots/         PNGs captured by the engine itself
```

Text in, JSON out — deliberately asymmetric. The game side must parse requests inside the frame loop
and Assembly-CSharp bundles no JSON library, so a text protocol costs it a `Split`. The driver side
reads JSON for free. Neither half hand-rolls a parser it did not need.

### It does not take your keyboard

Input is injected at `HonoInputManager.IsInput` / `IsInputDown` / `IsInputUp` — the single choke point
every consumer reads. The game believes a controller button is held. Consequences worth knowing:

- **No window focus needed.** The game can sit behind your editor while a scenario runs.
- **Real input still works**, because the harness value is OR-ed in, never substituted. You can grab
  the controller mid-scenario and drive the same session by hand.
- Screenshots come from `ReadPixels` inside the engine, so they cannot return the all-black frame that
  exclusive fullscreen gives the external `PrintWindow` capture.

### It is inert unless armed

With no `ff9harness/arm` file, `HarnessAgent.Active` is a false static, the input hooks early-out on
one branch, and nothing is written. An unarmed engine behaves identically to an unpatched one — which
is what makes this safe on an install shared by many concurrent worktrees and by the person who
actually plays this game. The driver creates `arm` on start and removes it on teardown, **including
when the scenario raises**.

⚠ **Arming is a TRANSITION, not a file that exists.** The agent compares the file against its own flag
and returns early when they agree, so writing over an existing `arm` changes nothing on its side: the
sequence numbers are not reset, held buttons are not released, the error latch is not cleared. A run
that inherits a leaked arm therefore has every request discarded as stale *while the stale ack answers
its waits* — every step a silent no-op reported as success. The driver deletes, waits out the agent's
30-frame poll, then creates, and it will not start at all while another **live** run owns the arm (the
file carries the owner's pid).

### It does not touch your save

⚠ **It used to.** Measured on 2026-08-31: an ordinary `newgame(); warp()` — the opening every scenario
shares — rewrote both live save containers, because `EventEngine` autosaves on ordinary field entry
whenever `[SaveFile] DisableAutoSave` is 0 (it was on the install measured; check your `Memoria.ini`).
Manual slots survived; the autosave did not.

Two defences now:

- **The engine sandboxes** (`s83` rev 2): while armed, saves go to `ff9harness/save/` instead of your
  save folder, and the path is published so the driver can check it. `Session.start()` **refuses to
  run** if the engine says it did not redirect. A sandbox that is trusted rather than verified is a
  check that cannot fail.
- **The driver backs up** the live containers into `<run>/saves-before/` before the game is launched,
  on every engine version, and tells you at teardown if any of them moved.

---

## Running a suite

One launch, many scenarios. The overhead a harness pays is almost all fixed -- a cold boot, the title
settle, the New Game cutscene -- and paying it once instead of ten times is most of what makes the
harness usable day to day. Measured on the core suite when it held ten scenarios: **264s in one
launch, against 519s run one at a time.** (It holds sixteen now; the saving grows with it.)

```bash
py tools/play.py --suite studies/test-harness/suites/core.toml
```

A manifest is TOML, and paths resolve against the repo root so it reads like the command line you
would otherwise have typed:

```toml
[suite]
name = "core"
field = 30801                 # default bench; a scenario entry can override it

[[scenario]]
path = "studies/test-harness/scenarios/walk_check.py"

[[scenario]]
path = "studies/test-harness/scenarios/cutscene_check.py"
field = 30601
```

### The isolation contract

Sharing a launch means sharing state, so the runner's real job is making sure a scenario that leaves
the game in a menu, mid-battle or on a black screen cannot poison whatever runs next.

**The baseline is the TITLE SCREEN** — not "a field", not "wherever the last one finished" — because
every scenario opens with `newgame()`, and that verb requires it.

The ladder, one rung at a time, **each followed by re-checking the precondition rather than assuming
the rung worked**:

| Rung | What it does |
|---|---|
| `reset` | releases every held button, clears the watch list, restores timescale, turns encounters back on |
| `leave_game_over` | on the Game Over screen only: one Confirm, the only key that screen answers; anywhere else it presses nothing |
| `close_ui` | presses Cancel until the game is on a field, the world map, or the title |
| soft reset | FF9's own L1+L2+R1+R2+Start+Select — closes every dialog, disables all button groups and the battle menu, un-pauses, normalises `btl_seq`, and replaces the scene with Title |

**Why `close_ui` comes first, and how we know.** An earlier version of this page said the soft reset
"reaches a battle, a stuck menu or a black screen". That was wrong about menus.
`UIKeyTrigger.Update` runs `if (HandleMenuControlKeyPressCustomInput()) return;` **before** the
soft-reset check, and that handler consumes `Control.Select` unconditionally — note the neighbouring
Pause branch *is* guarded with `&& !SoftResetKeyPSXForPause`, so the engine authors protected the
combo from one branch and not the other.

Reading the code gave two answers, so it was measured instead
(`scenarios/soft_reset_reach.py`): **from a field YES, from an open MainMenu NO.** A menu is where a
scenario is most likely to end and `warp` also refuses outside `FieldHUD`, so without the `close_ui`
rung the ladder would have poisoned every scenario after one that left a menu open. That scenario is
now in the suite and asserts the measurement, so an engine change reports itself.

**Why the Game Over screen has a rung of its own.** A fight lost outside a NoGameOver scene ends on
`GameOverUI`, whose single handler is `OnKeyConfirm`. Cancel is not handled there and the soft reset
is not answered, so both rungs below could only time out on it: a suite run that lost a fight sat
there for 65 seconds and poisoned the two scenarios after it. Measured the same way
(`scenarios/gameover_reach.py`, in the suite): **Cancel NO, soft reset NO, Confirm YES.** The rung
presses only against a fresh `GameOver` read, never on a timer, because the title answers Confirm
too.

Two more things worth knowing:

- **All six buttons must report `IsInputDown` on the same frame**, which is why they go in one
  request — every step of a request drains in a single pass, so their Down edges coincide. Six
  separate presses would never overlap and the reset would simply never fire.
- It is gated on `[Control] SoftReset` in `Memoria.ini` — check yours: the **engine** default is 0, and a
  suite needs 1 — so `soft_reset()` asserts the title actually arrived and raises naming that setting
  otherwise.

### Verdicts, and the two that exist to stop the suite lying

| Verdict | Means |
|---|---|
| `pass` | ran, recorded checks, all passed |
| `fail` | ran, at least one check failed |
| `error` | raised — the next scenario still runs |
| **`poisoned`** | **never ran**: the runner could not give it a clean baseline |
| **`proved-nothing`** | ran and recorded no checks |

`poisoned` is the important one. A scenario that never ran cannot have failed, and recording it as a
failure would be the harness blaming the game for its own inability to clean up — the exact mistake
this arc has already made three times. Neither `poisoned` nor `proved-nothing` counts toward a pass,
and the exit code is 0 only when every member passed.

⚠ Under a suite the run-level `report.json` carries **no verdict** — it points at `suite.json`
instead. It is written from the session's check list, which belongs to whichever scenario ran last,
so scoring it would describe one member and label it the run. (It did exactly that until an audit
caught it: a ten-scenario suite whose first nine failed wrote `"passed": true`.)

### What you get back

`.harness-runs/<stamp>-suite-<name>/` with a `suite.json` tally, and **one directory per scenario**
holding its own `report.json` and screenshots. Shots are namespaced by scenario, so two scenarios
both capturing `"before"` no longer overwrite each other — and the evidence you lose that way is
always the failing run's. Every check carries a snapshot of the game as it was when the check was
made, and **the first failure of each scenario is photographed automatically**, because re-running to
see what the screen looked like costs the whole suite.

### Reading a failed run without re-running it

A run directory carries enough to answer "what was the game doing when this failed" and "which
step never landed" on its own:

| File | What it is |
|---|---|
| `steps.jsonl` | One row per request: the literal steps, `accept_ms` (the agent read it) and `ack_ms` (it finished). **`accept_ms` null on an awaited row = the agent never read the request; `ack_ms` null = it read it and never finished.** Refusals and timeouts leave their row too (`error`). Check rows (`kind: check`) sit in the same timeline with the `seq` they followed. |
| `states-FAILED-<k>.jsonl` | The last ~10 s of published state (300 distinct frames) as it was when check *k* failed — flushed **before** the screenshot, so its newest row is the check's own snapshot. |
| `shots/FAILED-<k>.png` | The screen at that failure. |
| `states-final.jsonl` | The ring as it stood **before** `quit`. (`state-final.json` is the agent's last document, written *after* the quit was accepted — the wrong moment, and kept only for compatibility.) |
| `env.json` | The install the run happened on: the sha256 of the `Assembly-CSharp.dll` actually driven, every mod folder's registrations, the `Memoria.ini` values that change what a result means (`[AnalogControl] Enabled`, `[Cheats]`, `[Control] SoftReset`, `[SaveFile] DisableAutoSave`, FolderNames), the driver's git head, and — under a suite — the manifest and member list. A probe that could not answer writes `null` **and** a named entry in `errors`, so "could not read" is never "not set". |
| `Memoria.log`, `output_log.txt` | The two exception logs as they were at teardown. Caught exceptions, which includes all battle code, are in the first; uncaught ones are in the second ([two logs](#engine-exceptions-live-in-two-logs)). `output_log.txt` is left out when the game never wrote it this launch, because it would be the previous run's and nothing in it says so. |

Evidence is **capped at three failed checks per scenario**; later failed checks say so on their
row (`shot_skipped`). A shot is also skipped, with the reason, when the channel is stale (a hung
game would cost the whole ack timeout for a picture of nothing new), when the game has exited, or
when the frame is the one already photographed. The ring is flushed regardless.

Under a suite each member's directory (`<NN>-<label>/`) holds its own `steps.jsonl` slice — including
the recovery ladder's steps, tagged `phase: baseline` — its rings (`states-FAILED-k`, `states-ERROR`
for a raise, `states-POISONED` for a baseline the ladder could not restore, `states-END` for a
non-pass member with no other evidence) and its shots, while the run-level `steps.jsonl` keeps the
whole timeline. Every writer here is allowed to fail and none can fail the run: a dropped ledger
row is counted in `report.json` (`steps_dropped`), and the artifact steps sit *after* the disarm in
the teardown ladder, so a full disk cannot leave the shared install armed.

### Before the launch: the bench preflight

Bench ids are a global namespace shared with every other worktree's deploys, and a campaign deploy
wholesale-replaces a mod folder — so a bench that ran yesterday can be gone today. Rather than find
that out four minutes into a boot, one `warp()` refusal at a time, `--suite` first reads **every**
`<mod folder>/DictionaryPatch.txt` under the install and prints, per bench the manifest needs, which
folder serves it:

```
bench preflight -- 4 mod folder(s) read: FF9CustomMap, FF9CustomMap-msgs, FF9CustomMap-schema, FF9CustomMap-world
   30601  FF9CustomMap-msgs (TEST30601)                     <- cutscene_check
   30801  FF9CustomMap (TEST30801)                          <- rev2_proof, save_untouched, ...
   30820  FF9CustomMap-schema (ROOM_A)                      <- gateway_check
```

That last column is the one people get wrong: a bench "missing" from the folder you happened to grep
is usually served by another lane's folder, and the harness reads them all. A bench no folder
registers (and that is not a stock field) makes the run **refuse before launching**, naming the
command that puts it back when the manifest carries a `deploy =` hint:

```toml
[[scenario]]
path = "studies/test-harness/scenarios/cutscene_check.py"
field = 30601
deploy = "studies/messages/bench/winstyle.field.toml"    # -> py tools/deploy_field.py <it> --id 30601
```

Pass `--allow-missing-benches` to run the rest anyway; those members then `error` at their warp,
which is honest but slower. The preflight also flags an id registered by **two** folders: EventDB is
global across stacked folders, so one of them loads the wrong `.eb` — the classic black screen — and
which wins is `Memoria.ini` FolderNames order, which the preflight does not read.

---

## Battles

The state channel was completely dark on battles until `s83` rev 3. It now publishes the roster, HP,
MP, ATB, statuses, the command cursor, the rewards and the result:

```python
g.start_battle(67)                     # a REAL battle, not the diorama
for u in g.state.units(player=False):
    print(u["name"], u["hp"], "/", u["hp_max"])
g.expect_battle_result("victory")
```

**The traps are the design.** Almost every value the engine keeps is ambiguous or stale rather than
absent, so a plausible wrong answer is the default failure here:

- `battle_result` is **0 both during a battle and before any has ever run**, and it persists after
  one. Everything is anchored to `battle_epoch` (`party.battle_no`), the only unambiguous start edge.
- `IsBattleScene()` is true for the **diorama** too, which runs under `isDebug` where the engine
  suppresses the auto-end - a fight that can never finish. `in_battle` excludes it, and
  `wait_battle_over()` refuses outright rather than hanging.
- Each unit carries HP **twice**: `hp`/`hp_max` are the logical values the HUD shows, `hp_raw`/
  `hp_max_raw` are what the AI script reads. They differ by 10000 for a non-dying boss. Asking for
  "the" HP is asking the wrong question.
- `alive` is the **Death status bit**, not `hp == 0` - a unit under a DeathChanger effect sits at 0
  HP alive.
- `name` is rendered and `name_raw` is the source, because enemy names carry markup
  (`[STRT=27,1]Fang[ENDN]`).
- `phase`, `units` and `turn` are published **only inside a battle**. The engine leaves them holding
  the last fight's contents, and a full historical battle reported on a field is worse than nothing.

---

## Playing a battle

```python
g.start_battle(306)
slot = g.wait_turn()                  # the game's own "your move" -- who it is asking
menu = g.menus(slot)                  # what that character can do, BY NAME
g.act("Attack", slot=slot)            # or "Fire", or "Potion": commands, abilities and items
g.fight()                             # ...or just play the whole thing out
g.expect_battle_result("victory")
g.flee()                              # or leave, if the scene allows it
```

Names come from the engine (`FF9TextTool`, resolved through the character's preset, trance state and
equipment), so nothing here keeps a table that can drift. `act()` resolves a name in three places in
order - the command list, the ability list (its parent command is inferred), then the inventory -
and picks a legal target for the ability's own target type unless you name one.

WARNING: **`act()` tests the battle logic, not the HUD.** Nothing in it presses a button: it commits
through `BattleHUD.SendNetCommand`, the same entry point co-op uses. A scenario that must prove the
menu itself works wants `battle_act()`, which steers the cursor — proven live by
`scenarios/battle_hud_check.py` (a core-suite member), whose first run taught two facts the verbs had
assumed away: **the command list is a two-column grid that does not wrap** (a one-direction walk from
`Steal` saw `Item` forever and never `Attack`, one row up — `battle_pick` now walks to both edges and
the neighbouring column), and **`Battle.Ability` / `Battle.Item` are submenus, not the target cursor**
(`Battle.Target`) — `battle_act` drives one-step commands (Attack, Steal, Defend, Change) and refuses a
command that opens a submenu rather than confirming whatever is highlighted in it. The target cursor's
label is published raw (`[STRT=33,1]Goblin[ENDN]`), so steer targets by unit, not by label.

WARNING: **`menus()` is a request, and its answer is a snapshot.** Collecting it writes the HUD's
ability cache, so it is not part of every state sample - an instrument may not mutate what it
observes thirty times a second. It carries `slot` and `epoch`; `state.menu_is_for(slot)` is what
tells you the answer is about this battle rather than the last one.

WARNING: **wait for `turn_slot`, never for `turn_slot_raw`.** `CurrentPlayerIndex` is reset by
`InitialBattle()`, which runs *later* than the battle scene goes live - so through the opening
camera of the second battle in a session the raw field still holds the previous fight's slot. Acting
on it froze a fight solid: no HUD, no ATB, the intro camera held for four minutes. `turn_slot` is
published through the engine's own `FF9BMenu_IsEnable()` gate and is safe; the raw one is kept only
so that window is diagnosable.

Fleeing is a **dice roll**, not a duration: `200 / avgEnemyLevel * avgPlayerLevel / 16` percent per
unbroken second of holding, integer division throughout. `flee()` returning False is usually
variance. It raises - rather than returning False - if the engine never saw the hold at all, because
that is a different fault entirely.

The roll's second is a **real** second and the fight runs on game time, so a scenario that must see
the roll land can slow the fight while it holds (`g.timescale(0.1)`, back to `1.0` in a `finally`):
the party lives ten times longer in real seconds and the roll's clock is untouched. `flee_check`
does this, and sizes its number of holds from the published levels. Without it a weak party is
simply dead first: at 2 percent a roll, four runs in ten lost the fight before any roll landed.

---

## Co-op benches

The co-op client's solo benches (the F1 field gates, the F2 intent + L1 co-location, the F3 dialogue
lockstep) live behind IMGUI buttons in the ~ menu, which no injected controller input can press. The
`netsync` verbs call the same static entry points the buttons call:

```python
g.netsync("selftest", 1)      # force the selftest role for THIS process; Memoria.ini is never touched
g.netsync("bench", 1)         # the F1 field-gate lever (no talks/chests/gateways for a "following guest")
g.netsync("l1", 1)            # the host-event flag the L2 lockstep engages under (snap + pin)
g.netsync("advance")          # inject one host ADVANCE frame against the frontmost open window
g.netsync("choice", 3)        # inject a CHOICE frame forcing index 3, then confirm
g.netsync("unmatched")        # a frame no window can match -- the DialogWaitMs timeout proof
g.netsync("talk", 3)          # replay a host's press-fired talk on this copy, by NPC uid (F3.1)
g.state.raw["player"]["listener"]   # the uid the player's LAST talk targeted -- how to learn one
g.state.netsync               # the lockstep observables: suppress, pending, align_win/text, wait_ms...
```

Every refusal carries the engine's reason (no window open, the bench lever off, the L1 flag off, a
live host/client session). The override is process-local and released on disarm, fault and `reset`,
so a leaked run cannot hand the next player a ghost beside the character or a frozen one.

WARNING: **never inject into a `[NFOC]` or `[TIME]` window.** Those set `Dialog.ignoreInputFlag`, so
`OnKeyConfirm` never closes them -- and since the host's tap lives inside that close, a real host never
emits a frame for one. A fabricated frame "applies", the window stays open, and the lockstep holds
`suppress` for as long as it does. Page such windows out with the player's own Confirm, which for a
polled page is the script's own close. `State.raw_texts` shows the tags.

WARNING: **a still-typewriting window eats the first Confirm as a fast-forward** and closes on the
next. Press the way a player presses -- repeatedly, checking the state between presses -- rather than
once. (The injected path never sees this: its apply fast-forwards, holds the frame, and re-applies.)

`scenarios/coop_dialogue_authority.py` is the F3.2 acceptance test (host-authoritative dialogue, s96):
lock from open, per-key apply, the orphan rule, and every release path, with the old F3 procedure kept as a
calibration mode (`COOP_CALIBRATE=1`, automatic on an engine with no `netsync.dialogue` key). It
supersedes `scenarios/coop_dialogue_lockstep.py`, the F3 test (40/40 on 2026-09-04), which is retired and
refuses to load: its 8 s "local advance restored" hand-back and its L1 pin are exactly what F3.2 deleted.
`scenarios/coop_talk_relay.py` covers F3.2 C1, the relay with no snap and no pin.

F3.3 adds three capabilities on top of the F3.2 contract, each additive under protocol 5 and each told
by its own published key, never by a tag (`netsync.dialogue` stays `"authority"`). The driver refuses a
verb whose capability the deployed engine lacks before it spends the step, naming the patch:

```python
g.netsync("dioboot", 4)       # s97: boot a battle diorama from a live field (selftest role) ...
g.netsync("dioleave")         # ... and request its return: state.diorama_boot / diorama_last_return = warm|cold
g.netsync("host", "adv", 1)   # s98: the bench HOST -- open|shut|adv|choice|key|gap|epoch|freeze|menu|battle,
                              #      delivered through state section 7 (bench + lock on)
g.netsync("host", "key", 12, 64)    # s99: a relayed script-key press (compact b6 = Confirm) for reader uid 12
g.netsync("tap-record", 1)    # s99: record this copy's real taps (lock OFF) ... then lock 1 + replay
g.netsync("replay", 0)        # ... feed the tape into the bench host's ring (default paced)
```

The capabilities read `State.diorama_warm_return` (s97, the `netsync.diorama` block),
`State.dialogue_ring` (s98, `wire` >= 14) and `State.script_key_relay` (s99, `key_hold`); every key has a
typed accessor (`dialogue_epoch`, `dialogue_head_seq`, `dialogue_last_seen`, `dialogue_gaps`,
`dialogue_host_stalled`, `dialogue_host_flag_set`, `dialogue_cursor`, `script_key_hold`,
`script_key_reader`, `script_keys`, `bench_tape`, `diorama_boot_xz`, ...) that reads None when the engine
cannot publish it. On s98+ the C2 verbs (`advance`/`choice`/`unmatched`) ride the same ring, so an inbox
head's `seq` is the ring's u16 seq: it skips 0, and a release restarts it at 1 under a new epoch. On s99
the bench REFUSES an `advance`/`choice`/`host adv` aimed at an input-inhibited window (LAW :1369) --
drive its script's poll with `host key <uid> <bits>`, the polling uid being `script_key_reader`.

The battle co-op arc (B4/B5, `studies/battle-coop/B4-B5-DESIGN.md`, memoria-patches s100-s105) adds one
`netsync.battle` block with four sub-objects -- `host` (my own battle as I stream it), `peer` (the battle
view I parsed: the selftest loopback's, or a real peer's), `menu` (the guest's battle menu lane) and `end`
(the guest's presentation of the host's end, and its exit with the host) -- plus `battle.seq`,
`battle.hud`, `battle.result_ui` and `battle.units[].cmd_busy`. Still protocol 5: each stage is told by a
key's presence, one level deeper than F3.3, and the driver refuses a verb (or an `endbench` op) its engine
lacks before spending the step, naming the patch AND quoting the engine's would-be refusal ("unknown
sub-verb" / "unknown op"). Every verb is selftest-role only; every lever is released on disarm, fault and
`reset`:

```python
from harness import battlewire as BW
g.netsync("guestslots", 2)      # s100: party slot 1 of a selftest OWN battle belongs to the loopback guest
g.netsync("bcmd", BW.command_hex(1, BW.ACT_ATTACK, mask=0x10))   # a raw v1 frame, drained inside an own battle
g.netsync("hostgates", 0)       # s100's calibration lever (the pre-stage host)
g.netsync("containment", 0)     # s101's lever (no R9, no G2); g.netsync("bctl", "00 00") = a raw control frame
g.netsync("bmenu", "open", 0)   # s102: inside a `dioboot` diorama, the stock command panel for local slot 0
g.netsync("bmenu", "capture", "off")   # s102's lever: the commit runs its stock body (into R9)
g.netsync("endbench", "victory")       # s103: a fabricated host END BLOCK through the real codec (peer.end, bench)
g.netsync("endbench", "ui", 1); g.netsync("endbench", "state", 7)   # s105: the host's result screen hidden
g.netsync("endbench", "guest", "settle")   # s104's lever; "exit off" is s105's; "host cadence|off" s103's
```

The capabilities are `State.coop_host_gates` (s100), `coop_containment` (s101), `coop_stock_menu` (s102),
`coop_end_trailer` (s103), `coop_presentation` (s104) and `coop_exit_with_host` (s105); every key has a
typed accessor (`coop_host_caps`, `coop_peer_ready_mask`, `coop_menu_r9_refused`, `coop_menu_captured`,
`coop_peer_end`, `coop_present_r8_hits`, `coop_exit_trigger`, `coop_exit_stamp`, ... --
`State.NETSYNC_BATTLE_ACCESSORS` maps every key path to its accessor) that reads None when the engine
cannot publish it; a null string reads `""`, a null record (`host.end`, `peer.end`, `menu.captured`) None.
`tools/harness/battlewire.py` is the lane's codec in Python -- the v1 command frame, the control frame,
the END BLOCK trailer, ClassifyEnd and the guest's pure decisions -- pinned to the patch stack by
`tests/test_harness_netsync.py` (NetSyncEnd's constants, the engine SelfTest's own ClassifyEnd rows).
Counters marked monotonic (`cmd_refused`, `r9_total`, `captures`, `ach_held`, ...) are per process: assert
on deltas. `end.r8_hits` is non-decreasing, NOT per frame: assert a rise over seconds, never between polls.

Stages 7-11 (s106-s110) grow the same block -- `menu` (the roster-fed content; the production ready mirror),
`host` / `peer` (the result manifest), `end.replay` (the guest's write-nothing result-screen replay) and
`host.handback` -- with `battle.hud.mirrored` and `battle.result_ui`'s labels / rows / model / items /
`replay`. One new sub-verb, `bbench` (s106 inserts it BEFORE `endbench` in the agent's list), new
`endbench` ops, and two NAMED ops of the old `bench` verb:

```python
g.netsync("bbench", "roster", "auto", 0)    # s106: the two-marker roster for local slot 0 (or a raw v1 roster:
                                            #   BW.encode_roster(...) / BW.hex_bytes); `content <mask>` its lever
g.netsync("bbench", "start", "0x01"); g.netsync("bbench", "ready", "0x01")   # s107: the bench feed's wire Ready bit
g.netsync("endbench", "manifest", 1)        # s108: the TWO-MARKER manifest rides the bench end (peer.end.manifest)
g.netsync("endbench", "ui", 1)              # s109: ...the replay arms once R8 holds; `replay off|local`, `quit on`
g.netsync("bench", "lapse", "hold")         # s110: the loopback guest STALLS; `bench handback 0` is its lever
```

The capabilities are `coop_menu_content` (s106), `coop_ready_mirror` (s107), `coop_result_manifest` (s108),
`coop_result_replay` (s109) and `coop_slot_handback` (s110). The driver refuses a `bbench` feed op before s107
(quoting s106's own "unknown op" text), `endbench manifest` before s108 (quoting the "stage 9" refusal an
s103-s107 engine gives), `fieldsong|replay|quit` before s109 -- and NEVER sends `bench lapse` / `bench handback`
to an engine without `netsync.battle.host.handback`: an older agent reads them as `bench 1` and turns the
field-gate bench ON. Never press Confirm on the quit prompt `endbench quit on` opens: its Yes quits the game.
`battlewire` adds the v1 roster codec (ParseRoster / EncodeRoster / RosterSignature), the manifest codec
(EncodeManifest / DecodeManifest, LevelAfter, LearnSchedule) and the replay's pure decisions (ArmVerdict,
FollowVerdict, SongVerdict, ...), each evaluated against the engine SelfTest's own rows.

Guest traversal (s156, `studies/field-coop/GUEST-TRAVERSAL.md`) lets a following guest climb a stock ladder,
take a jump or a carry on its own copy of the room, but only for a row on the CRC-checked allowlist. It adds one
block, `netsync.guestlocal`, as netsync's LAST key after `world`, and one sub-verb, `guestlocal`. It stays on
protocol 5: the capability is that block's presence, read as `State.coop_guest_local`. The driver refuses
`guestlocal` on an engine without the block ("this engine publishes no `netsync.guestlocal` (s156)") before it
spends the step. On the selftest role it also refuses a malformed op in the engine's own words. The engine checks
the role first:

```python
g.guestlocal("shadow")      # every verdict computed, counted and logged; every press declined as s155
g.guestlocal("off")         # CALIBRATION: the s155 spectator gate byte for byte (only verdicts.lever_off moves)
g.guestlocal("mutate", 3)   # ONE-SHOT: the next re-hash feeds byte 3 of its input flipped (the script is untouched)
g.guestlocal("clear")       # act, the mutate disarmed and forgotten, the verdict lines re-armed
g.guestlocal("teleport")    # the F11 / held L3 path no injected input reaches: tp_calls +1, tp_last its outcome
```

Every key has a typed accessor: `guest_local_mode`, `_lever`, `_rows`, `_funcs`, `_table_crc`, `_selftest`,
`_last`, `_verdicts`, `_in_flight`, `_flight`, `_climbs` ... `_mutate`. `State.NETSYNC_GUESTLOCAL_ACCESSORS`
maps every key to its accessor. An absent key reads None and a null string reads `""`.

Compare `rows`, `funcs` and `table_crc` with the kit's committed table (`ff9mapkit.guest_traversal.load()`),
never with a literal. The counters, `verdicts.*` included, count in every mode and are never reset, so assert on
deltas. Judge a press only after `last.seq` has moved and `last.field` is this field. The flight ends on control,
not on the region. The lever is read live on the selftest role only, and every lever and a mutate are released on
disarm, fault and `reset`. The stand-in (`fakegame`) models the block, the lever, the mutate's read-back, the
refusals and `teleport`. It cannot model a press, a ladder or a jump: its `guest_local_note` seam books one
verdict for a judge to read. The in-game bench is `scenarios/coop_guest_traversal.py` (solo, undressed).

## Walking, and why every measurement settles first

`walk_to(x, z)` steers on the published position rather than counting frames, and it calibrates
which button moves the character which way in world space (`calibrate_axes`) because FF9 fields are
viewed by a yawed camera - "up" is +z on one field and -x on the next.

WARNING: **a displacement only means something if the character was stationary at both ends.** The
engine's movement runs about a frame behind the input, so the tail of one burst lands in the next
one's measurement window. Measured on 30820, one frame of `left` was credited with 114 units of pure
-z - the previous `down` still finishing - and `walk_to` concluded the axis basis was wrong and
discarded a perfectly correct one. `Session.settle()` is what closes that window, and every
measurement here goes through it.

For the same reason the basis verdict only judges a burst whose movement is *consistent with what
was commanded*: far too little means the character is blocked (24 units when 1350 were asked), far
too much means the window was contaminated (114 when 30 were asked). Neither is evidence about the
basis.

Calibration will step away from a wall and re-measure rather than refuse where it stands - being
against a wall is a fact about where the character is, not about the field, and it varies between
runs. It still refuses ground no retry can fix, and it refuses to walk through a gateway while
backing off, since that would cache the next room's basis under this room's id.

---

## What the driver refuses to tell you

A harness that reports confidently and wrongly is worse than no harness, and this one did it three
times before the defects were found. So a number of verbs now decline rather than guess. If one of
these fires, it is telling you it *cannot know* — not that the game is broken.

| It refuses | Because |
|---|---|
| a step whose request the agent never accepted | `req.txt` is one last-write-wins slot; overwriting it destroys the previous request invisibly |
| a predicate that raised on every sample | that is a broken assertion, not a failed game condition |
| a wait satisfied only by a frozen channel | a hung agent's last `state.json` satisfies most predicates |
| `warp` when no `DictionaryPatch.txt` can be read | "nothing is registered" and "I could not read the registrations" are different facts |
| an axis basis measured against a wall | the character keeps *moving* when he slides, so "did it move" cannot catch it |
| `expect_text("")` | `"" in anything` is true — it passed against an empty screen |
| `timescale 0` | the engine runs no logical ticks while every step still acks |
| a field verb on the overworld | `player.x` there is the same value ×256 — a different space, not a null |
| `menu_labels()` with no menu open | those 30 direction presses would drive the field instead, walking the character under test |
| a second run while another live one owns the arm | they would delete each other's artifacts and overwrite each other's requests |

`report.json` has three verdicts, not two: `pass`, `fail`, and **`proved-nothing`** for a run that
recorded no checks. It also records `driver_protocol` and `engine_protocol`, because a green run
against an older channel is green *under caveats*.

---

## Running one

```bash
py tools/play.py --smoke
```

The smoke test is the end-to-end proof that the loop is closed: it waits for the agent, starts a new
game if it is sitting at the title, checks the player has control, walks, **verifies the character's
position actually changed** (accepting a button is not the same as acting on it), and captures a frame.
Run it first whenever a harness result looks strange — it tells you whether the harness or the content
is the liar.

```bash
py tools/play.py --smoke --field 30810
```

Same, but warps to a slot first.

```bash
py tools/play.py studies/test-harness/scenarios/walk_check.py --field 30801
```

Runs one scenario file — here the core suite's walk test, against the bench field it expects. A scenario
is plain Python exposing `run(g)`, or `run(g, field)` to receive `--field`. A minimal one:

```python
def run(g):
    g.newgame()
    g.warp(30810)
    g.walk("up", 45)
    g.press("confirm")
    g.expect_text("Potion")
    g.shot("after-chest")
```

Exit code is 0 only when every check passed **and at least one check was recorded** — a scenario that
asserts nothing is reported as having proved nothing, rather than passing.

Artifacts land in `.harness-runs/<stamp>-<label>/`: `report.json`, `events.jsonl`, `story.jsonl` (when traced),
`state-final.json`, **both** exception logs (`Memoria.log` and Unity's `output_log.txt` — see
[Engine exceptions live in two logs](#engine-exceptions-live-in-two-logs)), and every `shots/*.png`.

A test that needs the game started more than once, to load what it saved, opens its own `Session` for each start.
`studies/story-hub/play_hub.py` is one: it plays a hub and its stories in three starts and writes a report for a person.

### Options

| Option | Does |
|---|---|
| `--field N` | The field `--smoke` warps to; passed to a scenario's `run(g, field)` when it takes one. |
| `--label NAME` | Names the run's artifact directory (`.harness-runs/<stamp>-<label>/`). Default: the scenario's name. |
| `--game PATH` | The FF9 install to drive. Default: auto-detected, as the kit finds it. |
| `--timeout SECONDS` | How long to wait for the engine's agent to come up after the launch (default 240). |
| `--instance ROOT` | Drive the FF9 of a second **instance root** on this machine (`tools/harness/instance.py`, a copy junctioned to the install) instead of the install itself: only a game running from that root blocks the start or is attached to, and the root is claimed and refreshed before the launch. Two paired games: `tools/harness/duo.py`. |
| `--attach` / `--keep-open` | See *Process safety*, below. |
| `--suite FILE` / `--allow-missing-benches` | See [Running a suite](#running-a-suite). |

### Process safety

The harness **refuses to start when an FF9 is already running** and only ever closes a game it
launched itself. Pass `--attach` to deliberately drive the running one (useful for poking at a
session you already have set up), or `--keep-open` to leave the game up after the scenario.

---

## The driver API

```python
from harness import Session

with Session(label="chest") as g:
    ...
```

**Acting**

| Call | Notes |
|---|---|
| `g.press(button, frames=2)` | Tap, and block for its duration. |
| `g.hold(button, frames)` | Start holding, do **not** block — so you can walk and act at once. |
| `g.release(button)` | |
| `g.walk(direction, frames)` | `hold` + `wait`. The everyday movement verb. |
| `g.wait_frames(n)` | The explicit sync. |
| `g.newgame()` | Title → New Game → control on a field. |
| `g.warp(field, entrance=, scenario=)` | Warp and wait until actually playable. |
| `g.teleport(x, z)` | Overworld position. |
| `g.world_reload()` | Reloads the world map where the game stands (engine s170): the `~` menu's "Reload overworld on a state" onto the world state the game is on, so the engine re-reads every block override, with no field visit and no story change. It returns once the world's tick counter (`world.ticks`) has restarted and the same world is back with its blocks loaded. It is refused aboard a vehicle or while a world transition is in flight. An engine without s170 is told how to get it. The party stays where it was. |
| `g.flag(bit, value)` / `g.poke(index, value)` | Story flags / raw `gEventGlobal` bytes. |
| `g.storytrace(on=True)` / `g.story_rows()` | The s88 story-write trace: every `gEventGlobal` store with the script position that made it, as validated rows (`ff9mapkit.storytrace`; read collected runs with `ff9mapkit story-trace`). Refused on an engine whose `state.json` does not advertise it. `storytrace(False)` returns only once `story.jsonl` holds every row the engine counted, and raises on a tracer that faulted; teardown closes an open trace before the disarm, and a suite member that traced gets its own `story.jsonl`. One launch's file holds one run per `storytrace 1` -- `story-trace RUN#N` picks one. |
| `g.timescale(x)` | Speed the game up — a long walk need not cost real seconds. |
| `g.no_encounters(on=True)` | Random encounters off (engine s94): Memoria's no-random-encounter booster, the one F4 toggles, set directly. A world walk at level 1 otherwise dies in its first random battle. `reset` turns it off again. |
| `g.shot(name)` | Returns the PNG path once it is on disk. |

Buttons take the enum names plus the aliases you would actually type: `confirm`/`x`, `cancel`,
`menu`, `special`, `start`, `select`, `up`/`down`/`left`/`right`, `l1`/`r1`/`l2`/`r2`. An unknown name
is rejected locally rather than shipped to the game.

**Observing**

`g.state` is a fresh sample: `.field_id`, `.field_name`, `.ui_state`, `.scene`, `.fading`,
`.sys_mode`, `.scenario`, `.player_x/y/z`, `.pos`, `.control`, `.world_id`, `.dialog_open`, `.texts`,
`.text`, `.choice`, `.held`, `.flag(bit)`.

`g.state` is safe to poll in a tight loop. The agent rewrites `state.json` in place, so a read can land
while the file is empty. That gap is usually under a millisecond, but it can run to ~200 ms, and more
often at `g.state_every(1)`. `g.state` waits out an unreadable file for up to `STATE_MISS_BUDGET`
(1 s) and raises only when the channel stays unreadable. `g.channel.state()` is ONE read: its `None`
means "nothing readable right now", not "no state", so loop on it instead of treating it as a
verdict.

WARNING: **the state does not say which walkmesh triangle or floor the player is on.** `state.json`
carries `player.tri`/`player.floor`, but they are `PosObj`'s battle-entry snapshot: 0/0 until the
session's first battle, then frozen. Read them only as `.player_tri_battle_snapshot` /
`.player_floor_battle_snapshot`; the offline suite refuses a scenario that reads the bare keys. For
the live value, read `expr:B_PTR(250) B_BGIID` in the field, e.g. as a `[[behavior.hud]]` row
(the operand is a RAW uid, so `const(250)` reads -1), or run `scene.bgi.BgiWalkmesh` at the published x/z.

`g.watch(*bits)` publishes those `gEventGlobal` bits in every later sample — flags are otherwise not
reported, because dumping 2048 bits per frame is noise.

### Engine exceptions live in two logs

Which log an exception lands in depends on **who catches it**:

| Log | Gets | Format |
|---|---|---|
| `Memoria.log` (game root, or `x64/` — newest wins) | Anything thrown under a Memoria `catch { Log.Error(err); }`. That includes **all battle code**, because `HonoluluBattleMain.Update` wraps the battle loop in one. | Timestamped `\|E\|` lines, one per stack frame |
| `x64/FF9_Data/output_log.txt` (Unity's own, rewritten every launch) | Exceptions **nobody caught**, e.g. a MonoBehaviour `Update` throwing (`FieldMapActorController.MovePC`) | An untimestamped block |

Each exception lands in exactly one of them. One measured run had 637 battle-init NREs in
`Memoria.log` and none in `output_log.txt`, plus 18 `MovePC` NREs in `output_log.txt` and none in
`Memoria.log`. A check that reads only one file comes back falsely clean. So read both, through the
driver:

```python
mark = g.log_mark()                       # a line-aligned mark in BOTH logs
g.start_battle(30910, group=0)
...
for e in g.exceptions_since(mark):        # LogException: .log .type .name .message .trace .stamp .where
    if e.through("btl_init", "btlseq"):   # any frame mentions any of these
        print(e)                          # "NullReferenceException at btl_init.OrganizeEnemyData (Memoria.log)"
```

`exceptions_since()` with no mark reads each current log whole. On a launched game that means this
launch, and a log the game has not written since launch is skipped. On an `--attach` it also covers
whatever came before you attached, so take a mark.

`g.diagnose()` is how a failed wait explains itself. When the channel freezes, the error names the
exception, the frame it was thrown at, and which log it came from. It reads both logs and reports
every log with a marker, newest first. It refuses to use a log last written more than `max_age` ago
or before this launch. It only counts lines from the last `window` seconds: `Memoria.log` by its
line timestamps, `output_log.txt` by a size the driver notes about once a second.

**Waiting and asserting**

| Call | Notes |
|---|---|
| `g.wait_for(pred, timeout=, what=)` | Raises with the last state it saw. |
| `g.wait_playable()` | Waits for **control on a field**, not merely "the field loaded". |
| `g.expect(pred, description)` | Records a pass/fail instead of raising. |
| `g.expect_field(id)` / `g.expect_text(fragment)` / `g.expect_flag(bit, value)` | |
| `g.check(ok, description, detail)` | Record a result you computed yourself. |

`expect*` is non-fatal on purpose: one scenario should report **every** failed expectation, not stop
at the first.

> **`wait_playable`, not "the field loaded".** A field is loaded, faded in and rendering long before
> its entry script hands control over. A scenario that starts walking too early silently drops its
> input on the floor and then fails somewhere unrelated, which is a miserable thing to debug. Every
> built-in verb that lands you somewhere new already waits for control.

---

## Testing the harness itself

`ff9mapkit/tests/test_harness.py` drives the **driver** against `harness.fakegame` — a protocol
stand-in that implements the s83 wire format and nothing else. It runs in about five seconds with no
game.

Be precise about what that proves. A green run says sequence numbers advance and are awaited, torn
`state.json` reads are survived, waits are bounded and report the last state, a dead game is detected
instead of hung on, artifacts land, and the process guard holds. It says **nothing** about whether the
engine patch behaves. That is what `--smoke` against a real game is for.

The stand-in has already earned its keep: it caught the ack latch bug — the ack was held on a
frame-local "was the queue busy", so any command whose last step blocked (press, wait, warp, shot —
almost all of them) lost its ack forever and hung until timeout. That was found in five seconds
instead of across a dozen 40-second game launches, and the same bug was fixed in the engine.

---

## When something goes wrong

| Symptom | Likely cause |
|---|---|
| "the agent never published state" | The running engine predates s83, or the game never reached the title. Check the run's `Memoria.log` **and** `output_log.txt`. |
| A wait fails with "the channel is frozen -- the engine threw ..." | The exception named there is the likely cause, and `(from ...)` says which log recorded it. A battle-code exception is in `Memoria.log`; an uncaught field/world one is only in `output_log.txt`. |
| "no state published: state.json stayed unreadable for 1.0s -- EMPTY ..." | The game hung or died INSIDE a publish: it truncated `state.json` and never wrote it. A single empty read is normal and `g.state` waits it out; this one lasted the whole budget. |
| "FF9 is already running" | By design. Close it, or pass `--attach`. |
| Steps acknowledged but nothing happens | The game is in a UI state that ignores input (a transition, a modal). Sample `g.state.ui_state`. |
| `warp` refused | `Ff9mkDebugMenu.Warp` only fires from `FieldHUD`; use `world_warp` from the overworld. |
| Everything times out at once | The agent disarmed after an unhandled error — grep `Memoria.log` for `[ff9mk harness]`. |

The agent logs through `Memoria.Prime.Log.Message`, the only channel that reaches `Memoria.log`; a
plain `Debug.Log` is dead-lettered.
