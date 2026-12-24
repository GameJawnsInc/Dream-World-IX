# What a room can do today, and what it cannot

Open this while the zone is still a list of rooms and wishes, before a floor is planned round any of them. Look up each
wish, read what it costs the plan, and put every wish that no painted room has used yet into the README's table *Not yet
played anywhere*, so that it gets a scratch room before the blockout.

Contents: 1. Reading the tables. 2. Ways through. 3. Things to press. 4. People. 5. Fights. 6. Scenes. 7. Movement and
sound. 8. State. 9. The limits that change a plan. 10. Not possible, or new kit work first. 11. A wish that is not here.

## 1. Reading the tables

*Block* is the name in the room's `field.toml`; its keys are in `ff9mapkit/docs/FORMAT.md` under that name (`[ate]` in
ATE_SYSTEM.md, `[[sps]]` in SPS.md, `[behavior]` in BEHAVIOR.md, all in that folder). One such block in the file is a *row*, and
the story flag that a row waits for is its *gate*. *Played* says where it has been seen to work in the game: in a painted room
of **Highgale** or of the **village** (Black Lantern Village); only in a **test room**, plain or copied from one of the game's
own; or **built only**, with no record of anybody playing it.

Neither zone has a ladder, a jump, a moving lift, a lever, a 3D prop, a particle effect, music of its own, an optional scene
or a bed. The first zone to want one tries it on a scratch room, with its own leader, before the blockout.

## 2. Ways through

| Wish | Block | Played | What it costs the plan |
|---|---|---|---|
| a door to another room | `[[gateway]]` | both zones | Each direction is its own row, with a `[[player.arrival]]` at the far end. One flag gate a row; a door to the overworld takes none |
| a door that is shut and says so | `[[gateway]]` with `blocked` and `blocked_say` | test room | Turns the player back until a flag opens it. A room nobody may enter before a flag is set says so in the plan (`from`: [the-plan.md](the-plan.md), section 8). The village shut its gate with a person standing in it instead (HM_GATE) |
| a door that leads elsewhere later | `[[gateway]]` with `later` | test room (30971) | One door with one zone, and a list of flags and rooms in the order of the story: of the rows whose flag is set the last wins. The flag is read as the player walks in, so one that rises in this room turns the door at once. Every door into a room that comes back changed needs it: [the-plan.md](the-plan.md), section 8. The row stands below this table |
| levels and stairs | the floor itself | Highgale (the Cloister climbs four terraces, 0 to 960) | A rise of 330 wants a run of 550 (`studies/aerie-campaign/blockout/BUILDING.md`). Two floors join only at the ends of a stair |
| a ladder | `[[ladder]]` | test room | Floor at both ends, unless its top leaves the room (into one that never comes back changed: a ladder cannot turn as a door does). The climbing form (`navigable`) uses Zidane's clips unless you name others, and of the party only Zidane, Vivi, Garnet and Steiner have any. The plain form (`top`, `bottom`) shows no climb and puts any leader at the other end at a press |
| a jump over a gap | `[[jump]]` | test room | One row each way, and the gap left out of the floor. It plays Zidane's clip whoever leads. `lint` does not check that the landing is on floor |
| a lift that is seen to move | `[[platform]]` | test room | It carries the player and nobody else. What moves is a 3D model, 4 a room at most; paint cannot. A long ride hides the player: keep it short, or end it in another room (`warp_to`; one that never comes back changed) |
| floor for people in scenes, not for the player | `[[surface]]` with `blocks = "player"` | test room | It marks whole triangles, so its edge is cut into the floor. No flag or lever lifts it |

The door to a room that comes back changed, in the `field.toml` of the room the door stands in (`zone.py rooms` writes it for a
room that has no files yet; in a finished room add it by hand). Its name is the exit's. Where it leads first, its entrance and its
zone stay in the `scene.toml`, so the ground plan and the walked doorway do not change. `zone.py check` holds the row against the
plan:

```toml
[[flag]]
name = "bridge_rebuilt"
index = 10555

[[gateway]]
name = "to_shrine"
later = [{ requires_flag = "bridge_rebuilt", to = 31715 }]        # HG_SHRINE_E, by the same entrance
```

## 3. Things to press

| Wish | Block | Played | What it costs the plan |
|---|---|---|---|
| words about a thing | `[[event]]` | both zones | Keep its zone 400 and more from anybody who talks, or the person answers (one case, Ondine and the telescope: Highgale's README). Where two zones overlap, the first takes every press, so two of these on one spot cannot take turns (section 10 has a way round) |
| a question with answers | `[[choice]]` | village | On a person or a spot. A row can also give or take an item or gil, warp, pull a lever, open the save menu, or change the party (`ff9mapkit/docs/JOURNEYS.md`). One gate a row |
| a lever, a lamp, a drawbridge | `[[mechanism]]` | test room | Both states are painted, each as `[[layers]]` of its own, and the floor that opens is cut to match: settle it before the blockout. Worked from its own spot, a `[[choice]]` row, an `[ate]` row or a scene's step (`{ mechanism = "<name>" }`). The pull sets its flag |
| a door that is seen to open | a `[[tile_animation]]` that a `[[mechanism]]` plays once | Highgale (the Spur Gate, at the end of S11) | A few pictures of the whole doorway in one layer: shut, and on the way. Open, it is the room as painted. So the leaves are a front piece of their own, the floor through the door is a strip of its own, and the room is rendered once for each picture (`artpass/gate.py --swing`, then `gate_leaves.py`), all of it again after a new finish |
| a chest | `[[chest]]` | test room; nobody has recorded opening the village's | One item or some gil, and one flag. It is solid: two chests stand 320 apart |
| a find with no chest | `[[event]]` with `give_item` or `gil` | test room | A flag of its own, so that it is found once |
| a save | `[[savepoint]]` | village; Highgale's two moogles have never been pressed | No flag gate: it is there from the first visit. Tent, party change and letters have been played on it; a shop on it is built only |
| a shop | `[[shop]]` | test room; the village's stall has never been pressed | One stock a shop number, for the whole mod folder. New stock later: a `[behavior]` branch with `add_shop_item` (test room; forgotten when the game closes, so assert it and its opposite at each entry), or a second shop and a second keeper. Its tables need a relaunch |
| a smith who makes things | `[[synthesis]]` | test room | As for a shop, with recipes |
| a bed that heals | `[[bed]]` | built only | A spot, or a person who has no menu and no shop. One flag gate |
| a key item with a page to read | `[[folklore]]` | test room | Only an `[[event]]` can give one. Numbers 80 to 254, about 190 characters each |

## 4. People

| Wish | Block | Played | What it costs the plan |
|---|---|---|---|
| somebody who stands and talks | `[[npc]]` | both zones | One row for each state of the story in which they say something else or stand elsewhere |
| a crowd | `[[npc]]` rows | Highgale: six people and a moogle | A test room ran 27 fighters (`studies/fort-condor/PLAN.md`). Two people jam closer than their two reaches added: two soldiers need 160, a soldier and the player 176. `lint` names each pair; the list of reaches is in writing-ff9-zone-stories, references/scenes-in-rooms.md, *Walks* |
| a companion who steps out of the leader, acts, and folds back in | `[[npc]]` with `hidden`; steps `out_of` and `into` | Highgale | Between scenes only the leader is on the field |
| somebody who holds a tool or draws a sword | `[[npc]]` with `holds`, `sheathed`; steps `draw`, `sheathe` | Highgale | Not the leader, who can hold nothing that a scene shows |
| somebody behind a counter | `[[npc]]` on a patch of floor of their own | village, never pressed | The talk has to reach across: the prompt shows at 310 (the stall) and at 260 (the counter, though it may have been a bystander's), village README |
| somebody who walks a round, guards or chases | `[behavior]` | village (the boss) | They cannot act in a scene or hold anything, and their row takes no flag. The story still reaches them: an `[[on_entry]]` or `[[event]]` that waits for the flag raises one of the behavior's `public_flags`, and a branch sends them away or wakes them (HM_LAIR). Their route avoids walls, not people (`ff9mapkit/docs/BEHAVIOR.md`) |

## 5. Fights

Where fights and rests belong, and how hard to make them: [fights-and-rests.md](fights-and-rests.md).

| Wish | Block | Played | What it costs the plan |
|---|---|---|---|
| a fight in the middle of a scene | step `{ battle = <id> }` | Highgale; the win on a weakened copy | After a win the scene goes on. A loss is Game Over unless `[deathrules]` says otherwise. Use a battle that cannot be fled |
| somebody who attacks when you come near | `[behavior]` with a battle and its `after` table | village; the win in the real room only on a branch not merged yet (`d72acda67`) | `after` sets the flag that says they are beaten. See *People* for what such a person cannot do |
| random fights | `[encounter]` | test room; none on record in the village | None in the first 2,400 units after a door or a fight. One battle a room, or exactly four |
| random fights that a flag stops or starts | `[encounter]` with a flag gate | built only | The flag is read all the time, so it works within one visit |
| an enemy or a boss of your own | `authoring-ff9-battles` | both zones | A new fight and every line of a battle patch (an attack's power, drop rates, music) need a relaunch; its map and the enemy's HP and stats are read when the fight starts. The figure in the room and the enemy should be one creature (the owner, `studies/village-cave-campaign/HANDOFF.md`) |

## 6. Scenes

Staging is `writing-ff9-zone-stories`, references/scenes-in-rooms.md. What the plan needs to know:

| Wish | Block | Played | What it costs the plan |
|---|---|---|---|
| plays when the player comes in | `[[cutscene]]` | both zones | One a visit: if two could play, their gates must exclude each other |
| plays when the player steps somewhere, or talks to somebody | `[[cutscene]]` with `trigger` | stepping: Highgale; talking: test room | 8 a room, both kinds together. It waits only if its gate was open when the room loaded (a scene that starts when a flag rises is built on another branch: section 9, 4) |
| the view moves to something | step `camera` | Highgale | Only as far as the painting goes: section 9 |
| the ground shakes; a flash; a sound | steps `shake`, `flash`, `sound` | Highgale; test room; built only | There is no record of anybody hearing a scene's sound, and Highgale's are still to be picked by ear |
| an optional scene somewhere else | `[ate]` | test room | One menu a room, and its prompt shows from the first visit. A row of the menu can wait for a flag (`requires_flag`) |
| a scene elsewhere that the player must watch | `[[gateway]]` with `ate = true`, into a room whose scene ends in `then_warp` | test room | Starts where the player walks, not at the end of a scene. That room's leader is drawn for a moment, even if the scene hides them first. (`ate = true` on the scene itself is an older form that `lint` warns about) |

## 7. Movement and sound

| Wish | Block | Played | What it costs the plan |
|---|---|---|---|
| a painted flag, lamp or wheel that moves | `[[tile_animation]]` | Highgale | A loop of pictures (the Signal Tower's pennant has eight), always running. The still one must be left out of the painting: say so in the brief |
| a sky that lags behind, a glow that breathes, light that runs along something | `parallax`, `tint`, `drift` on a `[[layers]]` or `[[tile_animation]]` row | no | Each needs a layer of its own, and a sliding one must be painted wider than the window. First used in `studies/dreamscape` |
| a thing that turns, swings, bobs or travels | `[[prop]]` with `motion` | test room | A 3D model, not paint. 16 a room, with 8 different periods at most. It cannot start, stop or change with the story |
| fire, smoke, sparks | `[[sps]]` | test room | Six ready-made kinds, or a copy of any effect in the game's rooms (`copy_from`), moved your own way. Drawn flat over the picture, so keep them where nothing stands in front. A new picture needs engine work |
| music | `[music]` | test room | One track a room, whatever the story has reached; a file of your own loops by itself. A room without one keeps the last room's |

## 8. State

| Wish | Block | Played | What it costs the plan |
|---|---|---|---|
| what the story remembers | `[[flag]]` | both zones | Yes or no. Numbers: `ff9mapkit/docs/GLOBAL_RESOURCES.md` |
| a painted piece that comes or goes with the story | `[[layers]]`, and a `[[mechanism]]` with a `flag` and nothing to press | test room, as a lever's state after a reload | It changes when the room next loads. Cheaper than a second room for a gate or a lamp; no use for another hour of the day |
| a thing that stands there only for a while | a still `[[prop]]` with a flag gate | test room | The cheapest change there is: like a person, it takes one flag, read as the room loads |
| a room that comes back changed | a room of its own | none: Highgale has four planned | An id, a painting, an art pass and a walk each, and a `later` row on every door that leads there (section 2). If only the leader, the music, a save or a shop differ it costs no paint: a second room file in the same folder, with its own id and the same pictures (built only) |
| a count or a score | `[behavior]` tables, with `persist = true` to keep them | test room | Kept in Memoria's extra save file, so whatever the plot depends on is a flag as well |
| who is in the party, their levels and gear | `[party]`; `[[on_entry]]` with `levels`, `equip`, `items`, `gil` | `[party]`: Highgale; `items` and `gil`: village (nobody looked in the bag); `levels` and `equip`: test room | `[party]` runs at every entry to its room, with no gate |
| a small game | `[[qte]]` (buttons), `[[numeric_input]]` (a number), `[siege]` (a defense) | test room | `[siege]` and `[[qte]]` allow no `[behavior]` of yours beside them, so nobody else there can patrol; a number cannot be asked for beside a `[[behavior.hud]]` |

## 9. The limits that change a plan

Roughly by how often each has forced a change; the order is a reader's judgment from the two zones' records.

1. **A row takes one flag: set, or clear, not both.** Twelve of the 28 scenes in Highgale's `story.toml` need both, and in
   each the one that must be clear is the flag the scene itself sets. A scene has that built in: `requires_flag` for what must
   have happened, `flag` for the flag it sets, `once` left on. A person who stands there for that scene has not, and needs a
   helper flag that means "it may play now" (`drip_ready` in the Rain Hall, `cdb9f4754`); so does S28, which waits for three.
   Beside a flag, a row can ask only for the game's story counter: a scene takes `requires_scenario` and `set_scenario`, a
   person `scenario_min` and `scenario_max`, an `[[on_entry]]` `requires_scenario`, a shut door `blocked_scenario_min` and
   `blocked_scenario_max`; open doors, look-at words and menus read flags only. A zone that is a New Game of its own can count
   its whole story with it, as `examples/stolen-ember` does with 100, 200, 300 (in rooms of your own the engine looks at the
   number from 9520 up, on the overworld from 2400). Neither zone uses it yet.
2. **Who stands in a room, and which scenes wait there, is settled when it loads.** End a scene that changes who is there
   with `then_warp` into the same room (HM_ELDER). Doors, `[[event]]` words and menu rows read their flag when used. An
   `[[event]]` that sets a flag also brings in, at once, the people who wait for it (read in the code, tried in neither zone);
   those who should leave stay until the next load, so end a swap with a reload. A scene that ends in another room
   (`then_warp`) says where the party comes in with `then_entrance`. Without it the entrance number that the last door wrote
   still stands: in that room it is another door's spot or, if the room has no such number, the default one. The same goes for a
   menu row's `warp` and its `entrance`. And a warp does not turn as a door does: name the room as it is by then. `zone.py check`
   looks at all of this. An entrance that no door uses wants its place in that room's `scene_entrances`.
3. **One leader a room, on every visit, and only the leader on the field.** `[player] model` has no gate. Change leaders at
   a door, and write the leader into every room (thirteen of Highgale's drew Zidane until `9f51abac0`).
4. **A scene moves people, the view and words, and starts fights.** It cannot give anything, ask a question, pull a
   lever, or change a picture, the music or the party. Give things with an `[[on_entry]]` on the same gate, and let the
   scene say what was received (HM_ELDER); ask with a `[[choice]]` before it. A scene can leave a lever pulled: set its flag
   at the end and `then_warp` into the same room. Highgale's S14 (a mirror tilts three times) and S27 (bells swing harder)
   are written as if it could do more. A `music` step, a scene that starts when a flag rises (`start_on_flag`), `wait_flag`
   and `[[npc]] talk = false` are built and were played, on a branch that was never merged (`8dab044b9`,
   `claude/inspiring-clarke-c45186`): bring them over, do not build them again.
5. **The view goes only where the painting does.** The game shows 398 by 224 of a picture, round the player. An ordinary
   canvas (384 by 448) never moves sideways on a 16:9 screen, so a long look needs a wide one.
6. **Random fights do not add up in a small zone.** The three rooms with fights on Highgale's path give about one a crossing
   together, at the highest rate there is ([fights-and-rests.md](fights-and-rests.md), section 2). Plan set fights.
7. **Some movements belong to Zidane**: the jump always; the ladder unless told otherwise; footstep sounds, which are tied to
   his walk and run; and the idle he falls into after 7 to 40 seconds of standing still. Every room led by Freya or Steiner has
   the last two today (read in the built script, not seen or heard). The repair is written and tested, and was never merged:
   `cf2438588`, branch `claude/player-model-rig-clips`.
8. **No story gate at all** on `[[savepoint]]`, `[[ladder]]`, `[[jump]]`, `[[platform]]`, `[[tile_animation]]`, `[[sps]]`,
   `[[surface]]`, `[music]`, `[party]`, a moving prop, a shop's own spot and the `[ate]` prompt. If one must come or go: a
   gated person or menu row in its place, a room of its own (without new paint, if the picture stays), or kit work.
9. **256 pictures a room**, counting layers and every picture of an animation. Painted rooms carry 10 to 177 layers, so a
   second full set fits only where the first is small.
10. **One new moogle who writes letters**, in the whole mod (`NEW_MOOGLE_ID` in `ff9mapkit/ff9mapkit/content/mognet.py`).
11. **The project's own engine is needed** for the place name in the menu (`[field] location`). How stock Memoria frames a
    picture 384 wide on a 16:9 screen has not been looked at.

## 10. Not possible, or new kit work first

| Wish | What stands in the way | What can be done today |
|---|---|---|
| a new ordinary item | The kit writes only the game's own numbers, 0 to 254, and those are taken. The engine loads more from a mod's `Items.csv` (read, never tried), so it is kit work | Rename and retune one that nobody needs (`[[item]]`, `[[item_text]]`) |
| a new film | The engine has no slot for one more, and no step starts a film from a room | Your file in place of a film the zone never shows, or of the opening (`authoring-ff9-scenes`); or tell it as a scene |
| a climb for Freya, Quina, Eiko or Amarant | They have no climbing clip: one would have to be made | The plain ladder, which shows no climb |
| a jump for a leader who is not Zidane | Everyone in the party has a jump clip, but `[[jump]]` has no key to name it | |
| a lift that carries a companion or a load | It moves the player and one model | The owner left Highgale's painted basket still |
| an optional scene that waits for a flag | The prompt of `[ate]` always shows. All three that Highgale has written wait for a flag | The row of its menu waits for the flag; until then only the last row is there |
| a scene that pulls a lever, or changes how a prop moves | No such step | It can leave the lever pulled: limit 4 |
| words about a thing that change with the story | Two `[[event]]`s on one spot cannot take turns, nor two `[[choice]]`s (village README, *What is left*) | The first words as a `[[choice]]` (two rows at least) with `requires_flag_clear`, the later ones as an `[[event]]` with `requires_flag` on the same spot: they change at the next load (built and read, not played). Or a person says them |
| choosing the enemy group of a set fight | The battle's own odds choose; naming the group at the fight itself is small kit work | A battle of your own: `[scene] monster_count` puts one group into all its formations (the Stormroc's). Or set the odds of a stock one (`[[battle_patch.pattern]] rate`, built only) |
| wind that pushes the player; sound that loops in a place | Nothing pushes them while they keep control, and nothing loops beside a tune or near its source | One gust: a `[[platform]]` with `trigger = "tread"`, a `land` point and no model takes control and slides them there (built only). A loop as the room's one track |

**First look on the other branches**: `git log --all --not HEAD --since=2026-10-01 --oneline -- ff9mapkit/ff9mapkit/content
ff9mapkit/ff9mapkit/build.py`. Two answers to the limits above wait there, and the camera step was once built twice.

**When a zone needs something the kit lacks, build it; do not write round it** (the owner's rule:
`studies/aerie-campaign/SCRIPT.md`, *What the kit needs*). One feature at a time, on its own scratch room, with a check
that can fail, before the zone uses it. To copy: `hide_room.field.toml` and `check_hide.py` in that study's `checks/`.

- **Anything that changes the floor or the picture comes before the blockout.** Highgale's early scratch rooms tried cameras
  and the party, not the jump, the lever and the ladder that three of its rooms were drawn round (the Long Ledge, the
  Windpipe, the Signal Tower). Two scenes still wait for floor at the top of that ladder.
- **Anything a scene needs comes from the scene list.** Read every scene's staging and count what it asks for. Six
  features came out of Highgale's list and were built in one day; six more turned up one by one while it was wired.

## 11. A wish that is not here

1. Read the headings of `ff9mapkit/docs/FORMAT.md` (`grep -n "^##" ff9mapkit/docs/FORMAT.md`, 80 lines): its *Section index*
   leaves out eleven blocks, the ferry and the value bar among them. Blocks with a page of their own are on its line
   *Elsewhere*.
2. Look in `ff9mapkit/docs/FEATURES.md`. A tick means that it was seen in play, not that it was seen in a painted room or with
   your leader. Search `ff9mapkit/CHANGELOG.md` for "Not yet played in the game".
3. For a ceiling, open the block's module in `ff9mapkit/ff9mapkit/content/`: the numbers stand near its top.
4. For a gesture, in the folder `ff9mapkit`: `py -m ff9mapkit animations freya -f jump` for the party, and
   `py -m ff9mapkit models GEO_NPC_F0_BUC` for anybody else (model names: `py -m ff9mapkit archetypes`).
5. Try it on a scratch room: `py -m ff9mapkit lint <file>`, then deploy it with `--id` to a free scratch id (a new id
   needs a relaunch). A clean `lint` is no proof that the wish works. Put the result into the README's table.
