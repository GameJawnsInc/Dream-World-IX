# Turning a written scene into one that plays in a room

Open this when a scene of `story.toml` goes into a room's `field.toml`, and for section 1 while the rooms are still
plans. Steps and keys: `ff9mapkit/docs/FORMAT.md`, *[cutscene]* to *Cast scenes*. `S03` is a scene of
`studies/aerie-campaign/story.toml`. Eleven scenes are wired, ten in Highgale: most rules rest on one or two cases.

Contents: 1. What the room must already give. 2. What starts it, and its flag. 3. Who is on stage, and in what order.
4. Walks. 5. Poses and the view. 6. Endings, fights, and voices alone. 7. Proving it, and the order of work.

Copy from the nearest finished one, `HG_<ROOM>/hg_<room>.field.toml` in `studies/aerie-campaign/`: BELLLOFT (S03)
plays on entering, CLOISTER (S02) has a long walk over stairs, FLAGSTAIR (S05) starts on the way, SHRINE (S06) is
voices only, ROOST (S08, S09) holds a fight. One that reloads its room:
`studies/village-cave-campaign/HM_ELDER/hm_elder.field.toml`.

## 1. What the room must already give

- **A mark for every stop, extras too**: `P.marker("corvin_meets", (-1250, -1800))` in the room's
  `blockout/plans/<key>.py`, then `py studies/<zone>/blockout/hm.py wire --room <key>`. That draws each as a person-high
  pole on the picture (`out/<key>/overlay.png`), so you see who would stand behind a post, if `out/<key>/flat_art.png` is
  there: `out/` is not in git, so copy it from the worktree that finished the room. Without it you get only `plan.png`,
  from above. Highgale's scenes needed 13 marks; its plans held one.
- **Floor for everybody at once, on one level, on the side the party comes from.** People have talked at 245 to 440
  apart. Five is the most on stage so far (S02); S20 and S21 want twelve, on a saddle with three marks.
- **The speaker inside the game's window**, which follows the leader. Write a `[[show]]` row in `zone.toml`: `room`,
  `what`, `at` the speaker's mark with the floor's height, `high = 530`, `from` where the leader stands at that line
  (`"arrival 1"`, `"marker bridge_end"` or `[east, north]`). With one for S03, `py tools/zone.py check studies/<zone>`
  says that Ondine stands at rows 116 to 185 and the game shows 148 to 371, so the scene opens by moving the view to her.
  Keep people off the line from the camera to whoever is spoken to (in S04 Steiner first hid the Elder).
- **A trigger zone across the whole way**, for a scene that starts mid-room; S05's is 250 deep. Prove it: save this in a
  scratch folder and run it from `ff9mapkit/` with `py -X utf8 <file>`. It prints a way through, then `None` with the zone
  closed:

```python
import sys; sys.path.insert(0, ".")
from ff9mapkit import build; from ff9mapkit.content import pathfind as pf
p = build.FieldProject.load("../studies/aerie-campaign/HG_FLAGSTAIR/hg_flagstair.field.toml")
floor, zone = build.behavior_walkmesh(p), [[450, -700], [700, -700], [700, -2320], [450, -2320]]
here, beyond = (-850, 900), (780, -1500)              # the arrival she comes by, a point past the zone
print(pf.route(floor, here, beyond), pf.route_avoiding(floor, here, beyond, [zone], 0))
```

- **The room in the scene's own state**: who has left, how a machine stands, the hour. Six of Highgale's scenes play
  in later-state rooms that nobody has built yet, and S14 sends somebody up to a tower deck that has no floor.

## 2. What starts it, and its flag

| In the script | In the room's `[[cutscene]]` | Take care |
|---|---|---|
| `entry` | no `trigger` | it plays whichever door the party came by |
| `step` | `trigger = { zone = [four corners] }` | not under an arrival: it would start as they land |
| `press` | the same, with `on = "press"`, `bubble = true` | 400 and more from anybody who talks, off look-at zones |
| `talk` | `trigger = { npc = "Hilde" }` | before and after the scene she says her own `dialogue` |
| `after` | the next steps of the same scene | in another room: `then_warp` with `then_entrance`, then a gated scene there |

- **Let one flag open the scene, be set at its end and clear the companion's row away.** Write `once = false` then:
  the gate does the work. A scene nothing else asks about takes `flag = "<name>"` instead.
- **Always name the flag, from the zone's own table.** Rooms deployed one at a time all give their first scene flag
  14704, so the second room's scene never played (`studies/aerie-campaign/README.md`, *Checks before the blockout*).
- **A row takes one flag, set or clear.** A scene that plays after X and sets Y has its second condition built in:
  `requires_flag = "X"`, `flag = "Y"`, `once` left on (not if it ends by reloading its own room: section 6). A person's
  row has not, so a companion who waits for that scene needs a helper flag: S03 sets `drip_ready`, S04 and its Steiner
  wait for it, S04 clears it. Or drop X, if the only way in already sets it (S03).
- **Let only one entry scene be open at a time.** Two with different gates that are both open on a first visit pass
  lint, and both would run (not played). In a hub, let each scene set the helper flag that the next one waits for.
- **Gates are read as the room loads**, for zone and talk scenes too: a flag set now opens a scene next time. Two of
  Highgale's talks (B2, B5) wait for a flag that is set earlier in the same visit, and would come one visit late.
- Press and talk have been played on test rooms only (`studies/aerie-campaign/checks/check_zone.py`, `check_talk.py`).

## 3. Who is on stage, and in what order

- **Everybody needs an `[[npc]]` row**, extras and the companion too. Rows are read once, as the room loads.
- **One leader a room**, named in every room's file: `[player] model = "GEO_MAIN_F0_FRJ"` is Freya. Thirteen of
  fourteen rooms left it out and drew Zidane (9f51abac0).
- **The companion is not on the field.** Either he stands there as the picture comes up, a row beside the arrival with
  the scene's own gate (S01 to S04), or he steps out of the leader: `hidden = true` on the row, no gate, then
  `walk = "<mark>", out_of = "player"` (S05, S08, S10). Only the second works mid-room. Send him home with
  `walk = "@player", into = true` from about 300 away; from 230 the owner found it a bit too quick.
- **A `[behavior]` unit cannot act**: it is drawn on every tick, whatever the scene does (020edae24).

Show what the first line is about, bring people in, let them talk, send everybody home. S03, shortened:

```toml
[[cutscene]]
actors = ["Ondine", "Steiner", "player"]     # everybody who walks, turns or speaks
once = false
requires_flag_clear = "ondine_asked"          # a [[flag]] row in this file gives its number
set_flags = [{ flag = "ondine_asked", value = 1 }, { flag = "drip_ready", value = 1 }]
steps = [
  { camera = "Ondine", frames = 40 },
  { actor = "Ondine", say = "Freya. Come and stand by me a moment.", speaker = "Mother Ondine" },
  { camera = "player", frames = 30 },                            # the view home before the leader walks
  { actor = "player", path = [[330, -1500], "freya_arch"] },     # first a point just inside the door she used
  { actor = "Steiner", walk = "steiner_back", with_prev = true },
  { actor = "player", turn = 192 },                              # face, then speak
  { actor = "player", say = "Burmecia is being rebuilt.", speaker = "[FRYA]" },
  { actor = "Steiner", walk = "@player", into = true },
]
```

- **Better open on a view, a walk or `{ wait = 20 }` than on a line.** S01's first line is up while the room is still
  dark (`studies/aerie-campaign/checks/probe_newgame_arrival.py`; a reader's judgement, for S04 opens on a line too).
- Each step waits for the one before; `with_prev` puts a walk, path, turn, animation or view beside it.
- `face_player = true` faces the leader. For anybody else, `turn = round(atan2(-dx, -dz) / (2 * pi) * 256) % 256`,
  with dx (east) and dz (north) from the one who turns to the other.

## 4. Walks

A blocked walker holds the scene forever, so mend every walk warning, except one that names somebody whose gate is closed
while the scene plays: lint and the planner count every row (HM_ELDER has three such). Give that walk as a `path`, or it
is bent round people who are not there. Lint judges each leg from where the scene has put everybody by then: S03 had
stalled on Steiner, who stopped on Freya's line in the same moment (5ed5bfaec).

- **Pass a standing person with 40 to spare beyond both bodies.** The leader reaches 96; party members, moogles and
  the Burmecian child 56; soldiers and the Burmecian woman 80; `old_man`, `sand_oracle`, `black_mage` 104; `innkeeper`,
  `granny`, `old_woman`, `high_priest` 128; a chest 160 (anybody else: `crowding.reach("npc", {"preset": "..."})`). So the
  leader's line runs 192 to 264 from a person. S01 froze on one with 1 to spare (0b83e5092).
- **Take a stair by its ends, in one `path`.** Line up about 200 before its top and leave by its foot. Its side has
  floor on both sides and still stops a walker (a8336fbd1), and each new step is a short halt. A plain `walk` finds
  its own way round walls and round people at the spots in their rows, but not round a stair's side, nor round anybody the
  scene has moved; and it bends round the room's default spawn when nobody stands there.
- **Give the leader's first move as a `path`, never as a plain `walk`**, with its first point just inside the door she
  used, or in the trigger zone. The build plans a `walk` from the room's default spawn, wherever she really stands: in
  S05's zone one ran back up the stair first.
- **Judge walks to a person yourself**, with `into` or without: they are neither routed nor checked. Corvin sent to
  `"@player"` straight off his ledge, over two terraces, passes lint; the same line to a point is warned about.
- **Move a resident who stands in the way, in the plan.** Moving the Mother gave Corvin one straight leg (34ed4984f).
- **Count the time**: 900 units a second. Corvin takes 8 seconds down three flights and 8 back, with the player held.

## 5. Poses and the view

- **Read the model's own clips before you say it has none.** `py -m ff9mapkit archetypes` names a preset's model and
  `py -m ff9mapkit models GEO_NPC_F0_BUC` lists its clips; `animations` knows only the eight playable characters. The
  Workspace plays them (*Browse...* on an animation step). Many names are Japanese: the owner picked `odoroku` for a
  child's jump, `konchiku` for a scold and `angry_talk` for a no (34ed4984f). An `old_man` sits only on a chair.
- **Hold a pose with `stand`, and enter it with `via` in the same step**: `stand = "hiza_2", via = "hiza_1"` kneels,
  `stand = "idle", via = "hiza_3"` rises. An `animation` plays once and falls back to the idle, and as two steps the
  idle showed for a frame (cdb9f4754). Give the leader her idle back before the end. Somebody who sits from the first frame
  on has that pose as `stand` in the row's `anims` (write all five clips); `stand = "idle"` is still the model's upright one
  (S12, Konrad).
- **A scene can open a door or work a lever**: `{ mechanism = "gate" }`, the name of a `[[mechanism]]` in the room (S11). Its
  pull sets its flag, so let the scene wait on that same flag (`requires_flag_clear`) and leave `set_flags` out: with a flag
  each, a mismatch would shut somebody out for good.
- **A line said while somebody else moves**: `open` it in a window of its own (`window = 1`), let the others move, then
  `{ wait_window = 1 }` (S11, the sentry running about under Steiner's "will you STAND STILL").
- **A speech window can hide the person the line is about.** Its lower edge hangs about `4 * animset + 50` units over the
  speaker's feet and goes below them by itself only where there is no room above. `tail = "LOR"` puts it below (S12, as
  Steiner names Konrad behind him). A named character whose row has no `animset` hangs it over their own face; Steiner,
  Freya and Zidane have theirs, for the others write 87 to 104. From the engine's code, not compared with the game yet.
- **The view moves only where the painting is larger than the window**: 224 rows up and down on a 448-row canvas, sideways
  only on a 768-wide one. A target further off is cut back to the edge without a word. S16's rising airship gets 75 of the
  tower's 224 rows only because its step says `height = 1200`: 3000 would reach the top of the painting. Plan a long look
  with the room.
- **Go along with a long walk**: `{ camera = "Corvin", follow = true, with_prev = true }`. A plain move runs ahead.
- Sounds are picked by ear, by the owner; Highgale's scenes have none yet. No step changes the music, and none hands
  over an item: in the village a silent `[[on_entry]]` under the same flag gives it, and a line names it.

## 6. Endings, fights, and voices alone

- Control and the view come back by themselves. What `set_flags` names is written last: a load, or a lost fight, plays it
  all again. A `{ set_flag = [N, 1] }` step writes at once: put the flag for a win right after the `battle` step.
- **Send everybody back to their `pos`** for the next visit: to a point or a mark, not to a name, which stops short.
- **If the story moves somebody, add a second row under the opposite gate and reload the room**: `then_warp` to its
  own id. An entry scene then needs `once = false` and a gate that its own `set_flags` closes. With `once` it would
  reload forever, and lint is silent (read in `build_body`, `ff9mapkit/ff9mapkit/content/conductor.py`; not played).
  If the scene turns the room into a later room of its own, warp to that one: a warp does not turn as a door does.
- **Say where the party comes in when a scene ends in another room**: `then_entrance` beside `then_warp`. Without it the
  entrance number that the last door wrote still stands: in the next room that is another door's spot (walked, from room 30971)
  or, if the room has no such number, its default one. `zone.py check` asks for it. An entrance that no door uses goes into that
  room's `scene_entrances` in the plan, and gets a spot on its floor.
- **Read the residents' own lines after the scene.** Three still spoke cut lines or repeated the scene's (541339d04).
- **A scene the party is not in has no clean form yet** (S15): the leader is drawn until a first `hide` step runs.
- **The talk, `{ battle = 31720 }` and what follows are one scene.** Its trigger, flags and test copies:
  planning-ff9-zones, `references/fights-and-rests.md`, *The boss as one scene*. Put both leads into their stance
  before it and out of it first after: the original game keeps them on the field in battle pose. A scene that follows
  a fight it did not start needs `after_battle = true`, or it waits for the next visit (020edae24).
- **A drawn sword is a prop**: `holds = "sword"` and `sheathed = true` on the row, a `draw` step before the stance, a
  `sheathe` step after the fight. Lint says that `sheathed` is ignored; it is not (95646504f).
- **To show a place, leave out `actors`**: lines and views, and nobody moves. S06 passed its first replay. It plays on
  entering; to start it from a zone, give it `actors = ["player"]`.
- **Give every line a speaker.** The owner wants no narrator in a scene. Text without one belongs to look-ats, or to
  one `[[on_entry]]` message like the village's first. Never let such a message and an entry scene open on one visit:
  closing one frees the player inside the other (FORMAT.md, *Control locking*).

## 7. Proving it, and the order of work

1. Lint the room (`py -m ff9mapkit lint <file>` from `ff9mapkit/`) and deploy it to its own id (`deploying-ff9-mods`).
2. Copy `studies/aerie-campaign/checks/_scene.py` and the nearest `play_sNN.py` into the zone's `checks/`: the room,
   the entrance the party really comes by, a few plain words of every line in order. Run `py tools/play.py <file>`.
3. It must see every window in order (a stuck walker shows as a timeout on the next), control back, the companion
   hidden on the leader's spot, everybody else within 20 of home, each flag (`g.expect_flag(10417, False)`), and
   nothing on a second visit. `play_s09.py` says that flags cannot be read; they can
   (`studies/village-cave-campaign/blockout/walk_all.py`).
4. Set what earlier scenes would have set (`g.flag(N, True)`), and walk into a zone the way the party does.
5. Look at every shot, then **ask the owner to watch, each time**. S01 and S04 each passed twice with a fault they saw
   at once: Steiner standing inside Freya, a kneel that fell back, one frame of a wrong pose (a948abaa4, cdb9f4754).

A replay does not judge a pose, a route, the pace or the framing. It warps in, so real doors and the fade are untried,
and no run on record plays S01 to S10 from door to door. Repeat it after any change to the room's floor, people or
front pieces. To see a scene again by hand, put its gate back in the `~` menu (Flags, Bit) and warp in: Set 0 for one with
`requires_flag_clear` or `flag`, Set 1 for one that waits for a flag (S04: 10417).

- **The words are now in three places.** The room's copy plays, the script's is what the owner reads and edits, and
  `checks/play_sNN.py` waits for a few words of each line. Change all three in one commit (dfae94ff2); on Highgale also
  run `py studies/aerie-campaign/review/build_review.py`. Nothing compares them: read every `say` of script and room side
  by side.
- **Write `# S03 "The Abbess" (story.toml)` right above the `[[cutscene]]`**: `py tools/zone.py status studies/<zone>`
  counts a scene as wired when a comment there has its id with its title. Say in it what is not staged yet.
- Read all the scenes for steps the kit lacks and try those on a test room first. Then wire in the order of play,
  since later gates read earlier flags: one scene a commit, with its replay. A scene over two rooms waits for both.
