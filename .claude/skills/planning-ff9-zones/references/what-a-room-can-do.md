# What a room can do today, and what it cannot

Open this while the zone is still a list of rooms and wishes, before a floor is planned round any of them. Look up each
wish, read what it costs the plan, and put every wish that no painted room has used yet into the README's table *Not yet
played anywhere*, so that it gets a scratch room before the blockout.

Contents: 1. Reading the tables. 2. Ways through. 3. Things to press. 4. People. 5. Fights. 6. Scenes. 7. Movement and
sound. 8. State. 9. The limits that change a plan. 10. Not possible, or new kit work first. 11. A wish that is not here.

## 1. Reading the tables

*Block* is the name in the room's `field.toml`; its keys are in `ff9mapkit/docs/FORMAT.md` under that name. One such block
in the file is a *row*, and the story flag that a row waits for is its *gate*. *Played* says where it has been seen to
work in the game: in a painted room of **Highgale** or of the **village** (Black Lantern Village); only in a **test
room**, plain or copied from one of the game's own; or **built only**, with no record of anybody playing it.

Neither zone has a ladder, a jump, a moving lift, a lever, a 3D prop, a particle effect, music of its own, an optional scene
or a bed. The first zone to want one tries it on a scratch room, with its own leader, before the blockout.

## 2. Ways through

| Wish | Block | Played | What it costs the plan |
|---|---|---|---|
| a door to another room | `[[gateway]]` | both zones | Each direction is its own row, with a `[[player.arrival]]` at the far end. One flag gate a row; a door to the overworld takes none |
| a door that is shut and says so | `[[gateway]]` with `blocked` and `blocked_say` | test room | Turns the player back until a flag opens it. The village shut its gate with a person standing in it instead (HM_GATE) |
| a door that leads elsewhere later | two `[[gateway]]` rows with opposite gates, one zone right behind the other | built only | Needed at every door into a room that comes back changed; `zone.py rooms` writes them. Never on one spot: the engine asks only the first zone that holds the player, open or shut, and the other is dead |
| levels and stairs | the floor itself | Highgale (the Cloister climbs four terraces, 0 to 960) | A rise of 330 wants a run of 550 (`studies/aerie-campaign/blockout/BUILDING.md`). Two floors join only at the ends of a stair |
| a ladder | `[[ladder]]` | test room | Floor at both ends. It climbs with Zidane's clips unless you name others, and of the party only Zidane, Vivi, Garnet and Steiner have any |
| a jump over a gap | `[[jump]]` | test room | One row each way, and the gap left out of the floor. It plays Zidane's clip whoever leads. `lint` does not check that the landing is on floor |
| a lift that is seen to move | `[[platform]]` | test room | It carries the player and nobody else. What moves is a 3D model, 4 a room at most; paint cannot. A long ride hides the player: keep it short, or end it in another room (`warp_to`) |
| floor for people in scenes, not for the player | `[[surface]]` with `blocks = "player"` | test room | It marks whole triangles, so its edge is cut into the floor. No flag or lever lifts it |

## 3. Things to press

| Wish | Block | Played | What it costs the plan |
|---|---|---|---|
| words about a thing | `[[event]]` | both zones | Keep its zone 400 and more from anybody who talks, or the person answers (one case, Ondine and the telescope: Highgale's README). Where two zones overlap, the first takes every press, so one spot cannot say something else later |
| a question with answers | `[[choice]]` | village | On a person or a spot. A row can also give or take an item or gil, warp, pull a lever, open the save menu, or change the party (`ff9mapkit/docs/JOURNEYS.md`). One gate a row |
| a lever, a lamp, a drawbridge | `[[mechanism]]` | test room | Both states are painted, each as `[[layers]]` of its own, and the floor that opens is cut to match: settle it before the blockout. Worked from its own spot, a `[[choice]]` row or an `[ate]` row, never by a scene |
| a chest | `[[chest]]` | village | One item or some gil, and one flag. It is solid: two chests stand 320 apart |
| a find with no chest | `[[event]]` with `give_item` or `gil` | test room | A flag of its own, so that it is found once |
| a save | `[[savepoint]]` | both zones | No flag gate: it is there from the first visit. Tent, party change and letters have been played on it; a shop on it is built only |
| a shop | `[[shop]]` | village; a purchase only on a test room | One stock a shop number, for the whole mod folder. New stock later is a second shop and a second keeper. Its tables need a relaunch |
| a smith who makes things | `[[synthesis]]` | test room | As for a shop, with recipes |
| a bed that heals | `[[bed]]` | built only | A spot, or a person who has no menu and no shop. One flag gate |
| a key item with a page to read | `[[folklore]]` | test room | Only an `[[event]]` can give one. Numbers 80 to 254, about 190 characters each |

## 4. People

| Wish | Block | Played | What it costs the plan |
|---|---|---|---|
| somebody who stands and talks | `[[npc]]` | both zones | One row for each state of the story in which they say something else or stand elsewhere |
| a crowd | `[[npc]]` rows | Highgale: six people and a moogle | A test room ran 27 fighters (`studies/fort-condor/PLAN.md`). Two people jam closer than 112, a person and the player closer than 152 |
| a companion who steps out of the leader, acts, and folds back in | `[[npc]]` with `hidden`; steps `out_of` and `into` | Highgale | Between scenes only the leader is on the field |
| somebody who holds a tool or draws a sword | `[[npc]]` with `holds`, `sheathed`; steps `draw`, `sheathe` | Highgale | Not the leader, who can hold nothing that a scene shows |
| somebody behind a counter | `[[npc]]` on a patch of floor of their own | village, never pressed | The talk has to reach across: the prompt shows at 260 and at 320 (village README) |
| somebody who walks a round, guards or chases | `[behavior]` | village (the boss) | They cannot act in a scene, hold anything or wait for a flag. Their route avoids walls, not people (`ff9mapkit/docs/BEHAVIOR.md`) |

## 5. Fights

Where fights and rests belong, and how hard to make them: [fights-and-rests.md](fights-and-rests.md).

| Wish | Block | Played | What it costs the plan |
|---|---|---|---|
| a fight in the middle of a scene | step `{ battle = <id> }` | Highgale; the win on a weakened copy | After a win the scene goes on. A loss is Game Over unless `[deathrules]` says otherwise. Use a battle that cannot be fled |
| somebody who attacks when you come near | `[behavior]` with a battle and its `after` table | village; the win on a test copy | `after` sets the flag that says they are beaten. See *People* for what such a person cannot do |
| random fights | `[encounter]` | village | None in the first 2,400 units after a door or a fight. One battle a room, or exactly four |
| random fights that a flag stops or starts | `[encounter]` with a flag gate | built only | The flag is read all the time, so it works within one visit |
| an enemy or a boss of your own | `authoring-ff9-battles` | both zones | Every change needs a relaunch. The figure in the room and the enemy should be one creature (the owner, `studies/village-cave-campaign/HANDOFF.md`) |

## 6. Scenes

Staging is `writing-ff9-zone-stories`, references/scenes-in-rooms.md. What the plan needs to know:

| Wish | Block | Played | What it costs the plan |
|---|---|---|---|
| plays when the player comes in | `[[cutscene]]` | both zones | One a visit: if two could play, their gates must exclude each other |
| plays when the player steps somewhere, or talks to somebody | `[[cutscene]]` with `trigger` | stepping: Highgale; talking: test room | 8 a room, both kinds together. It waits only if its gate was open when the room loaded |
| the view moves to something | step `camera` | Highgale | Only as far as the painting goes: section 9 |
| the ground shakes; a flash; a sound | steps `shake`, `flash`, `sound` | Highgale; test room; built only | There is no record of anybody hearing a scene's sound, and Highgale's are still to be picked by ear |
| an optional scene somewhere else | `[ate]` | test room | One menu a room, offered from the first visit whatever the story has reached |
| a scene elsewhere that the player must watch | `[[gateway]]` with `ate = true`, into a room whose scene ends in `then_warp` | test room | Starts where the player walks, not at the end of a scene. That room's leader is drawn for a moment, even if the scene hides them first. (`ate = true` on the scene itself is an older form that `lint` warns about) |

## 7. Movement and sound

| Wish | Block | Played | What it costs the plan |
|---|---|---|---|
| a painted flag, lamp or wheel that moves | `[[tile_animation]]` | Highgale | A loop of pictures (the Signal Tower's pennant has eight), always running. The still one must be left out of the painting: say so in the brief |
| a thing that turns, swings, bobs or travels | `[[prop]]` with `motion` | test room | A 3D model, not paint. 16 a room, with 8 different periods at most. It cannot start, stop or change with the story |
| fire, smoke, sparks | `[[sps]]` | test room | Six ready-made kinds. Drawn flat over the picture, so keep them where nothing stands in front. A new picture needs engine work |
| music | `[music]` | test room | One track a room, whatever the story has reached. A room without one keeps the last room's |

## 8. State

| Wish | Block | Played | What it costs the plan |
|---|---|---|---|
| what the story remembers | `[[flag]]` | both zones | Yes or no. Numbers: `ff9mapkit/docs/GLOBAL_RESOURCES.md` |
| a painted piece that comes or goes with the story | `[[layers]]`, and a `[[mechanism]]` with a `flag` and nothing to press | test room, as a lever's state after a reload | It changes when the room next loads. Cheaper than a second room for a gate or a lamp; no use for another hour of the day |
| a room that comes back changed | a room of its own | none: Highgale has four planned | An id, a painting, an art pass and a walk each, and a second row at every door that leads there |
| a count or a score | `[behavior]` tables, with `persist = true` to keep them | test room | Kept in Memoria's extra save file, so whatever the plot depends on is a flag as well |
| who is in the party, their levels and gear | `[party]`; `[[on_entry]]` with `levels`, `equip`, `items`, `gil` | `[party]`: Highgale; the rest: test room | `[party]` runs at every entry to its room, with no gate |
| a small game | `[[qte]]` (buttons), `[[numeric_input]]` (a number), `[siege]` (a defense) | test room | `[siege]` needs the room's `[behavior]` for itself, so nobody else there can patrol |

## 9. The limits that change a plan

Roughly by how often each has forced a change; the order is a reader's judgment from the two zones' records.

1. **A row takes one flag: set, or clear, not both.** Twelve of the 28 scenes in Highgale's `story.toml` need both.
   Give such a scene one flag that means "it may play now": the scene before sets it, the scene itself clears it
   (`drip_ready` in the Rain Hall, `cdb9f4754`). Beside a flag, a row can ask only for the game's story counter: a scene
   takes `requires_scenario` and `set_scenario`, a person `scenario_min` and `scenario_max`; doors and look-at words read
   flags only. A zone that is a New Game of its own can count its whole story with it, as `examples/stolen-ember` does with
   100, 200, 300 (the engine itself looks at the number from 3170 up). Neither zone uses it yet.
2. **Who stands in a room, and which scenes wait there, is settled when it loads.** End a scene that changes who is there
   with `then_warp` into the same room (HM_ELDER). Doors, `[[event]]` words and menu rows read their flag when used. An
   `[[event]]` that sets a flag also brings in, at once, the people who wait for it (read in the code, tried in neither zone).
3. **One leader a room, on every visit, and only the leader on the field.** `[player] model` has no gate. Change leaders at
   a door, and write the leader into every room (thirteen of Highgale's drew Zidane until `9f51abac0`).
4. **A scene moves people, the view and words, and starts fights.** It cannot give anything, ask a question, pull a
   lever, or change a picture, the music or the party. Give things with an `[[on_entry]]` on the same gate, and let the
   scene say what was received (HM_ELDER); ask with a `[[choice]]` before it. Highgale's S14 (a mirror tilts three
   times) and S27 (bells swing harder) are written as if a scene could.
5. **The view goes only where the painting does.** The game shows 398 by 224 of a picture, round the player. An ordinary
   canvas (384 by 448) never moves sideways, so a long look needs a wide one. Highgale's S16 can only rise by 75 pixels.
6. **Random fights do not add up in a small zone.** Highgale's three path rooms together give 0.8 of a fight a crossing, at
   the highest rate there is (`studies/aerie-campaign/BALANCE.md`). Plan set fights.
7. **Some movements belong to Zidane**: the jump always, the ladder unless told otherwise, and footstep sounds, which are tied
   to his walk and run, so another leader may walk in silence (read in the code, not listened to).
8. **No story gate at all** on `[[savepoint]]`, `[[ladder]]`, `[[jump]]`, `[[platform]]`, `[[tile_animation]]`, `[[sps]]`,
   `[[surface]]`, `[music]`, `[party]`, a moving prop, a shop's own spot and the `[ate]` prompt. If one must come or go: a
   gated person or menu row in its place, a room of its own, or kit work.
9. **256 pictures a room**, counting layers and every picture of an animation. Painted rooms carry 10 to 177 layers, so a
   second full set fits only where the first is small.
10. **One new moogle who writes letters**, in the whole mod (`NEW_MOOGLE_ID` in `ff9mapkit/ff9mapkit/content/mognet.py`).
11. **The project's own engine is needed** for the place name in the menu (`[field] location`), and for ordinary and wide
    canvases in one zone (on the stock engine a room of the other width is first drawn about 22 pixels off).

## 10. Not possible, or new kit work first

| Wish | What stands in the way |
|---|---|
| a new ordinary item | All the numbers are taken. Rename and retune one that nobody needs (`[[item]]`, `[[item_text]]`) |
| a new film | The engine refuses a new slot (`ff9mapkit/docs/KNOWN_ISSUES.md`). Tell it as a scene |
| a ladder for Freya, Quina, Eiko or Amarant | They have no climbing clip: one would have to be made |
| a jump for a leader who is not Zidane | Everyone in the party has a jump clip, but `[[jump]]` has no key to name it |
| a lift that carries a companion or a load | It moves the player and one model. The owner left Highgale's painted basket still |
| an optional scene that waits for a flag | `[ate]` always offers its menu. All three that Highgale has written wait for one |
| a scene that pulls a lever, or changes how a prop moves | No such step |
| words about a thing that change with the story | An `[[event]]` keeps its spot (village README, *What is left*). Until then a person says them |
| choosing the enemy group of a set fight | The battle's own odds choose |
| wind that pushes the player; sound that loops in a place | Nothing in the kit does either |

**When a zone needs something the kit lacks, build it; do not write round it** (the owner's rule:
`studies/aerie-campaign/SCRIPT.md`, *What the kit needs*). One feature at a time, on its own scratch room, with a check
that can fail, before the zone uses it. To copy: `hide_room.field.toml` and `check_hide.py` in that study's `checks/`.

- **Anything that changes the floor or the picture comes before the blockout.** Highgale's early scratch rooms tried cameras
  and the party, not the jump, the lever and the ladder that three of its rooms were drawn round (the Long Ledge, the
  Windpipe, the Signal Tower). Two scenes still wait for floor at the top of that ladder.
- **Anything a scene needs comes from the scene list.** Read every scene's staging and count what it asks for. Six
  features came out of Highgale's list and were built in one day; six more turned up one by one while it was wired.

## 11. A wish that is not here

1. Look for a block in `ff9mapkit/docs/FORMAT.md`: *Section index*, then its line *Elsewhere*.
2. Look in `ff9mapkit/docs/FEATURES.md`. A tick means that it was seen in play, not that it was seen in a painted room or with
   your leader. Search `ff9mapkit/CHANGELOG.md` for "Not yet played in the game".
3. For a ceiling, open the block's module in `ff9mapkit/ff9mapkit/content/`: the numbers stand near its top.
4. For a gesture, in the folder `ff9mapkit`: `py -m ff9mapkit animations freya -f jump` for the party, and
   `py -m ff9mapkit models GEO_NPC_F0_BUC` for anybody else (model names: `py -m ff9mapkit archetypes`).
5. Try it on a scratch room: `py -m ff9mapkit lint <file>`, then deploy it with `--id` to a free scratch id (a new id
   needs a relaunch). A clean `lint` is no proof that the wish works. Put the result into the README's table.
