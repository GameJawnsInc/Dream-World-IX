# Changelog

All notable changes to `ff9mapkit`. Format follows [Keep a Changelog](https://keepachangelog.com);
versioning is [SemVer](https://semver.org). The Blender add-on has its own version, kept in lockstep.

## [Unreleased]

### Added — A scene can start when the player talks to someone
- **`[[cutscene]] trigger = { npc = "<name>" }`** makes a cast scene wait for a talk instead of playing when the
  room loads. Talking to that `[[npc]]` locks control and starts the scene with no reload. Otherwise the NPC says
  its own `dialogue`: after a `once` scene has played, while the scene's gate is closed, or before it is offered.
  The story keys work as on any scene (`requires_*`, `set_*`, `once`), and `then_warp` warps only after the scene
  played.
- **How it runs:** when the room loads, the scene checks its gates and once-flag and, if it could play, waits. The
  NPC's talk starts it only while it waits, so a talk can never lock the player with no scene to run. The talk
  takes the lock itself, so no free frame separates the press from the scene, and the scene skips the entry
  scene's wait for the room's control grant, which has already happened. Two transient Map bits per scene
  (112-127), so up to 8 per room. Several may name the same NPC: the first one waiting takes the talk. A talk scene
  never fires on load, so it is exempt from the one-scene-per-load rule.
- **Refused with a reason:** a scene with no cast, an unknown NPC, `owns_control = false`, a verbatim fork, more
  than 8, and `trigger = { zone = ... }` (a press-zone scene is a later step). The Workspace's scene header reads
  "plays when you talk to Hilde, once".
- **Checked in the game**, 12 of 12 on a scratch room (`studies/aerie-campaign/checks/check_talk.py`, bench
  31736). The room loads with the player free. A talk starts scene A, and the harness saw control held on every
  page, including across a gesture between two pages, and back after. A second talk gets her own line. After a
  room load, a second talk scene gated on what A set plays, then her own line again.

### Added — A cast scene can hide an actor and bring it back
- **Two new cast-scene steps, `hide = true` and `show = true`**, on any cast member or `"player"`. `hide` makes the
  actor vanish: not drawn, walked through by everyone, and no talk prompt. That is `SetObjectFlags(14)`, stock's
  despawn idiom and the most common argument in the game's field scripts. `show` brings it back drawn, solid and
  talkable (`SetObjectFlags(5)`, the engine's own actor default, which every kit NPC and the player carry). For the stock "companion falls in
  behind the leader" (walk to `"@player"`, then `hide`) and for an away scene that keeps the player out of view.
- **Both run in the actor's own script**, the way `face_player` does, because the engine writes those flags only
  on the object whose script runs them. They are instant and sequential (`with_prev` is refused), and a value
  other than `true` is a problem. A hidden actor stays hidden until a `show` or a room load.
- **The Workspace's Cutscene tab offers both** under Move ("Vanish from view", "Come back into view").
- **Checked in the game**, 14 of 14 on a scratch room (`studies/aerie-campaign/checks/check_hide.py`, bench 31735).
  The harness read the NPC's flags at each window as 5, then 14 after `hide`, then 5 after `show`, and took a frame
  of each. After `show` he talks again. After a closing `hide`, Freya walks onto his spot (28 units from it) and a
  Confirm there opens nothing. A room load brings him back. The player's own `hide` and `show` were checked from
  the frames only: the harness publishes no flags for the player.
- **The first run corrected a guess.** `show` was first written as `SetObjectFlags(1)`, worked out offline. The game
  read 5 before any hide (the engine's Actor constructor adds 4), so 1 would have made every shown NPC solid to
  other NPCs.

### Added — A story flag can switch a room's random battles off (or on)
- **`[encounter]` takes `requires_flag_clear` and `requires_flag`**, the same keys and values as a gated
  `[[npc]]` or `[[gateway]]` (a `[[flag]]` name or an index). `requires_flag_clear = "stormroc_down"` runs the
  room's random battles while that flag is clear and stops them once it is set; `requires_flag` does the
  opposite. Without either key a room builds exactly as before.
- **It holds on every way into the room:** entering it and loading a save there, coming back from a battle,
  and the flag being set while the player stands in the room (for example by a `battle`'s `after` table,
  which runs after the room has come back). The room checks the flag every frame and sets its battle rate to
  0 while the battles should not run, the way the game's own rooms turn theirs off (Fossil Roo's entrance,
  field 1422).
- **Checked offline:** an unknown flag name fails `lint`, both keys at once is a problem, `requires_flag`
  with nothing in the room setting its flag is warned like a gated NPC, and the key on a block with no
  `scene` is reported as doing nothing. Not yet played in the game.

### Added — A bed: a free full rest
- **`[[bed]]`** is a place where the party rests and gets everything back, the way an inn does. It is offered
  by a press `zone` (with the "!") or by an `[[npc]]`'s talk, asks a Yes/No question whose wording you set
  (`prompt`, `yes_row`, `no_row`; the defaults are plain words), and can cost gil (`price`, default free; a
  party that can't pay sees `no_gil`). `requires_flag` / `requires_flag_clear` offer it only while a story
  flag is set or clear: a closed NPC bed makes the NPC say their own line instead.
- **A rest is the stock inn's own sequence**, read from the game's inn scripts and matched byte for byte: the
  music and screen fade with the rest chime, then every character's HP and MP go to maximum and Petrify,
  Venom, Silence, Darkness, Trouble and Zombie are cleared. As at every inn, Virus stays, and a fallen
  character is revived. Two operands differ from the inns: the music comes back at the kit's own volume, and
  an ignored fade operand is a plain number. Not yet played in the game.
- `ff9mapkit lint` checks a bed: one of `zone` / `npc`, an NPC that exists and does nothing else on talk,
  a price the gil test can hold, wording that is text, one story gate. Documented in `docs/FORMAT.md`.

### Added — Starting gear
- **`[[on_entry]] equip = { freya = { weapon = "Mythril Spear" } }`** puts gear on characters when the player first
  enters a field: a campaign's starting gear, set by the room's own script and not by a per-folder table. It sends
  Memoria's `SetCharacterEquipment`: the piece that was worn goes into the bag, the new one comes out of it (or is
  worn all the same if the bag holds none), and the stats and lent abilities are worked out again. Once only
  (`once = false` is refused). Lint refuses a piece that does not fit the slot or the character, where it can read
  the install's item tables: the engine checks neither. **Played in the game:** a room that put a Partisan and a
  Gold Helm on Freya and a Mythril Sword and a Rubber Helm on Steiner gave them, in battle, the four skills those
  pieces lend.

### Added — A starting level
- **`[[on_entry]] levels = { freya = 22, steiner = 22 }`** sets characters straight to a level when the player
  first enters a field, for a campaign that begins mid-story. It sends Memoria's `SetCharacterLevel`, which sets
  experience to that level's threshold and rebuilds the stats, maximum HP/MP and magic stones for it, then fills HP
  and MP. Once only (`once = false` is refused: it would undo every level gained). It teaches no abilities; pair it
  with `[[learn]]`. **Played in the game:** a level-22 Freya and Steiner read level 22, full HP and MP, their
  level's magic stones and exactly 22,486 experience, and re-entering the room did not reset them.

### Added — A fight simulator
- **`ff9mapkit battle-sim <scenario.toml>`** fights a battle outside the game a thousand times and reports how often
  the party wins, how long it takes, and what it costs in HP, MP and potions. The scenario file names the party
  (character, level, gear, support abilities, commands), a bag, and one or more stock battle scenes, each with
  optional proposed numbers (`retune`) so a change can be fought before it is built. Several fights are also played
  in a row with one party and one bag. Two built-in players: a careful one and a careless one.
- The damage, hit and status formulas are ports of the engine's own scripts, and the turn gauge and status timers
  follow the engine's clock. How often an enemy uses each attack is read from its script where the script is the
  common kind, and so is how it answers being hit (a Griffin's White Wind when low, a Zuu's Swallow on a roll);
  a `retune` can set those answers too (`reactions`). A party member stands in the row the game starts them in
  (Freya, Vivi and Garnet: the back row) unless the scenario says otherwise.
- It fights with the four Breaks (Armour, Power, Mental, Magic) and the Blood Sword's draining blow, and the
  careful player uses a Break when it pays: once on an enemy, when it cuts what that enemy is expected to deal
  by a tenth or more. `Armor Break` is found under the table's own spelling.
- A retune can give an enemy **phases**: under a share of its HP it draws from other attacks, with their own
  odds (`phases = [{ hp_share = 0.5, attacks = { 0 = 1, 2 = 2 } }]`). The careful player weighs an enemy by the
  attacks it has now.
- The bag can hold the items that cure a status (Eye Drops, Antidote, Echo Screen, Remedy). The careful player
  uses one in a fight; either player uses one between fights. Blind and the other statuses the game leaves on
  a character after a battle now carry into the next fight of a run, where before every fight began clean.
- **Checked against the running game:** in three recorded runs all 123 changes in HP were amounts the simulator
  can produce, the turn gauge ran at the simulator's rate, and seven played fights came out as ordinary results
  for it. The lengths of a weapon swing, a Jump, a Potion and seven enemy attacks are the measured ones. A
  fourth run recorded Regen: a tick is a sixteenth of maximum HP, and the time between ticks and how long it
  lasts were the simulator's to within a tick, for two characters. The same run timed four of the party's skills
  (Reis's Wind, Lancer, Armour Break, Minus Strike), which now carry their own lengths; any other skill or spell
  of the party's is still an estimate. Every report lists what it could not simulate. See
  [docs/BATTLE_SIM.md](docs/BATTLE_SIM.md).

### Changed — Setting a cutscene up in the Workspace
- **Who is in a scene is a row of its own.** The Cutscene tab shows the scene's cast above its steps, with an
  **Add someone…** box listing the player and the room's characters and an ✕ on each name. It was a
  comma-separated **Cast** line inside Settings, where the player joined by typing the word `player`. Settings
  now holds only when the scene plays and what it changes when it ends.
- **The stage draws the room.** The walls of the field's saved walkmesh are drawn under the actors, marks and
  walks, so a position reads as a place in the room. The room is read when the tab shows a saved field and
  again on each **Check staging**; a field with no saved file shows no walls.
- **The stage folds away.** It stands folded to a **Stage** header, so the steps and an open step have the
  whole pane, and it opens by itself for what it shows: a walk, route or teleport step that is selected or
  being edited, a pick on the stage, a staging problem on the scene, and the storyboard. Press the header to
  open or close it yourself: opened by hand it stays open; closed by hand it stays closed until there is
  something new to show. In a pane too short for both an open step and the stage, the stage folds and says so.
- **A step is asked in the order it is said:** who, does what, then the value, whose label names what is wanted
  ("To where:", "Says:", "To face:"). A walk, teleport or route step lists the places it can name (the field's
  marks, where the other characters start, the player), and a turn step lists the eight directions.
- **A step's row reads as a sentence** ("Cid walks to altar", "Mira turns to face north (128)", "Narration"),
  with the row's buttons after it. It showed the file's key (`walk altar`) after five buttons.
- **A step nobody can do says so on its row.** A walk, turn or animation in a scene with nobody in it, or given
  to a character who is not in the scene, is marked on the row, and where a character of the room would mend
  it the row offers **Add <name> to the scene**. The step's **Who** box lists everyone in the room: giving a
  step to somebody outside the scene adds them to it on Apply (one undo takes back both). The Problems message
  for a scene with nobody in it is in words; it quoted `actors = ["<npc name>"]`.
- **A turn shows which way it looks.** The direction box beside the number shows the direction that number is
  (it always read "Pick a direction…"). The stage opens for a turn and draws an arrow out of the actor, as
  the number is typed. Each actor's starting facing is drawn too (where the room sets one), and the storyboard
  draws the way each actor looks at the end of every moment: the last turn, or the way their last walk ended.
- **A scene can have a name.** **Scene name** in Settings writes a `name` key on the `[[cutscene]]` block; the
  scene list and the header show it. The game never reads it, and the unknown-key check accepts it.
- **When a scene plays is a sentence** ("plays at beat 100, once", "plays every time you enter the field").
  An ungated scene read "always", which did not say whether it replays.
- **Step types are grouped and named for what they do.** The type box groups them as Talk, Move, Timing and
  story, and Windows (advanced), and the names changed: for example "Say (dialogue)" is **Say a line**, "Turn
  (angle 0-255)" is **Turn to face a direction**, "Teleport to" is **Appear at a place**. The form editor
  shows the same names. The file's keys are unchanged.
- **Duplicate and Delete sit under the scene list**, beside **Add scene**, and on a scene's right-click menu.
  They were "⧉ Scene" and "− Scene" in the step bar.
- **The empty tab and the header describe the tab, not the file.** They no longer quote `[[cutscene]]`,
  `actors = [names]` or "dispatch".
- **A dialogue step's extra options are small fields.** The drawer is now **More options**: each field is as
  wide as what it holds, they wrap onto as many lines as the pane needs, and a blank box says what blank
  means ("default", "bubble", "never"). The engine's tags (`[SPED=n]`, `[TIME=n]`, `[IMME]`) moved from the
  labels to the tooltips. **Window tail** and **Window style** complete from the names the build accepts.
- **Scene settings has pickers.** **Requires beat** and **Then set beat** browse the game's story beats and
  write the beat's number; **Then set flags** browses the flags in scope and adds the pick to the list as
  `name, 1`; **Then warp to field** browses the open campaign's fields and writes the id. The `[startup]`
  form's beat and flag boxes gained the same two pickers. The help lines under the settings are shorter.
- **The stage has a key.** While the stage is open its header shows what each mark is (in the scene,
  others, player's start, a place, a walk, facing); under the storyboard it shows that view's marks. Entries that do not fit are left out whole, and the tooltip always lists them all.
- **A problem shows on the step it is about.** A step's row is marked for every problem the build would
  report on it, in two or three words ("no such place", "can't run together", "does nothing yet"), with the
  full sentence in the tooltip. Before, only a step nobody could do was marked. A walk the staging check
  finds stalling is marked on its row too ("ends off the floor", "something is in the way").
- **The Problems column is a list you can click.** Each problem is one line in plain words, starting with
  where it is ("Scene #0, step 3: "far_door" is not a place in this room."); a click shows that scene and
  selects the step. The tooltip adds what to do and keeps the build's own sentence.
- **The scene list marks a scene that has something wrong**, and its tooltip says how many problems or
  stalling walks it has.
- **The stage says which steps it did not draw**, and why: "Steps 3 and 4 are not drawn: they go to a place
  this room does not have". It used to say "2 movement targets unresolved".
- **The first-run line no longer says "Your field is ready" over rows with a problem.** It says how many
  rows have one and offers **Show me**.
- **The Cutscene tab holds up at large text in a small window** (150% text at 1280 wide):
  - A step row's tools are always as wide as their icons. Squeezed, Duplicate was cut into a different
    shape. Where the step list is narrow, a row shows **Edit** and one **…** menu holding Move up, Move
    down, Duplicate and Remove; a wider list shows all five as before.
  - A row with a problem keeps its sentence. The fix button ("Add Tam") now carries the red mark itself and
    gives way first: the whole label, then "Add", then the mark alone. The row used to read "Tam t… Add".
  - Under the storyboard, a pane too short for every step and a usable stage shows only the steps of the
    moment on show (the count says "its steps only"); the stage gets the rest. The strip's "offline
    storyboard" line is gone; its notes are the tooltip of the moment count.
  - An open step editor always shows who, does, the value and its hint. Where those and the stage do not
    both fit, the stage folds; **Pick on the stage** opens it. The editor no longer scrolls sideways: its
    pick boxes can be narrower than their longest entry, and the dropped list still shows whole entries.
  - The stage's axis line ("+z back …") is left off a stage too short for it. The stage key's tooltip says
    which way the stage is turned at every size.
- **The step editor says when it holds changes.** "Not applied yet" shows beside **Apply** from the first
  change and goes when the change is applied or typed back. **Esc** closes the step; with changes it asks
  once and drops them on a second Esc. Esc first cancels an armed **Pick on the stage**.
- **A turn is one box.** A turn to one of the eight directions shows only the direction ("East (192)").
  **Another angle (0 to 255)…** opens the number box for any other value.
- **A wait reads in seconds.** A row says "Wait 1 second (30 frames)", and the editor says what the number
  typed comes to ("About 1.5 seconds (45 frames)").
- **The dialogue box is as tall as its text**, from two lines to nine. It used to open at five lines.
- **The Who row explains a name with nobody behind it.** A line with a Speaker name and no Who says the
  name is shown but the window points at nobody, and offers the pick when that name is in the scene.
- **The step types' help lines are in plain words** ("What is said. The scene waits until the player
  closes the window."). The old form editor shows the same lines.
- **The setup stage draws a walk along the route the build compiles.** It drew a straight line through a
  wall the storyboard walked around. The route appears once the room's floor has been read.
- **A checked button looks checked.** Settings and Storyboard looked the same on and off. An on button
  now takes the selected row's colours. The same fix applies to every checkable button of that kind in
  the Workspace (Stage edit, Simulate, Show stock and others).
- **The storyboard plays itself, and says what happens.** **Play** steps through the moments, holding
  each long enough to read its line, and stops on the last. A moment nobody speaks in says what happens
  ("Nobody speaks. Cid walks to altar.") where it said "(no line at this moment)". The notes in its
  tooltip are in plain words.
- **More keys on a step row, and rows can be dragged.** On a focused row, **Delete** removes the step,
  **Ctrl+D** duplicates it and **Alt+Up** / **Alt+Down** move it. Each row has a grip at its left edge
  to drag the step to another place: one drag is one edit, so Ctrl+Z puts it back. A list too narrow
  for the row tools has no grips either; there the keys and the row's menu move a step. The row
  tools' tooltips and the narrow row's menu name the keys.
- **The stage key and the stage use the same words.** Both say "player's start". A walk that stalls
  leads the key while the stage shows one, and the ring that marks "too close" while you drag is in it.
- **A read-only field is read-only on the Cutscene tab.** On a bundled example every tool used to stay
  live, so you could make edits that Save then refused. Now the step tools, + Step, Settings, the scene
  buttons, the cast strip and the stage's drag handles are off, and the banner has **Copy to a folder of
  mine…**: it copies the field's whole folder to one you pick and opens the copy, ready to edit. It never
  writes into a folder that is already there.
- **Duplicate and Add scene open the new scene's settings.** A duplicated scene plays at the same point
  of the story as its original, which the build refuses, so its settings open at the beat with a line
  saying so. A new scene's settings open at its name.
- **Closing the window no longer raises an error** from the Cutscene tab's problems list.
- **A scene says where in the story it plays.** A beat names its part of the story: the header reads
  "plays at beat 2550 (Ice Cavern), once", and a scene with no name of its own leads the scene list with
  the place ("#0 · Ice Cavern"), its beat's number on the second line. A place typed in the beat box
  ("dali") reads as its beat's number. Beats before the first place keep their number alone.
- **More options names its fields plainly.** "Window (0-7)" is **Window slot**, "Window tail" is **Bubble
  pointer**, the close-after field says "30 = 1 s", and the signal field says what it does: **Ends a signal
  wait (+ or a number)**. The ranges and the game's own tags are in the tooltips.
- **The on-screen preview is as tall as the lines it shows,** from 2 lines to 9, as the dialogue box
  above it is. It stood five lines tall over a one-line sentence. Field forms keep their fixed preview.
- **The stage's axis line uses the steps' words**: "north, the back of the room · south, toward the
  camera · east", where it said "+z back · −z front (camera) · +x east".
- **A line that prints a cast member's name but is given to nobody has a button.** Under Who, **Point it
  at Cid** gives the line to Cid; the note used to end "pick Cid here".
- **The stage key names only what the stage draws.** It listed all eight marks over an empty stage, and
  "drag to move" and "too close" with nothing selected to drag. The drag handle in the key is now the
  handle's own colour.
- **The "not drawn" note stands above the drawing.** On a short stage it was painted across the room's
  walls, its dots and its names; now the stage fits the room below it, and it stays at the top when you pan.
- **The scene list is as wide as what it holds.** It was 200 px at every text size, a third of the pane at
  150%, while the steps beside it cut their words. It now takes its rows' width, up to 40% of the pane, and
  never less than its buttons. Dragging the divider keeps your width. With the storyboard on at 150%, its
  counter no longer squeezes the list until Duplicate and Delete are cut: the counter keeps "moment 1 of 2"
  and shortens its note, which is in its tooltip.
- **Scene settings has Close, and names its beats.** Close (or Esc) closes the card without applying;
  with changes, Esc asks first. "Not applied yet" shows beside Apply. Under a beat box, a line names the
  beat ("Beat 2500 is Ice Cavern."), in every form that has a beat box.

### Changed — Choice menus pop at once, and a save moogle's menu comes back
Both match what the game does; both change how existing fields play after a rebuild.
- **A `[[choice]]` window (and the `[ate]` menu) now appears fully drawn.** Every one of the game's own choice
  windows does: all 1,313 choice entries in the US field text carry the instant-display tag. The kit used to add
  it only with `instant = true`, so a kit choice typed its prompt and rows on at the player's text speed. `instant`
  now defaults to `true`; `instant = false` types it on. An option's `reply` is ordinary dialogue and still types.
- **A save moogle's menu comes back after the save.** In the game, after you leave the save screen the moogle hops
  back and his menu is up again, and the same after a tent, the shop, the party screen or a declined "Save?"; only
  Cancel ends the talk. A `[[savepoint]]` with a moogle now does this (the moogle's talk and the press zone both).
  It used to end the talk when the save screen closed. A `moogle = false` save point still closes after a save,
  as the game's moogle-less save points do. A field can hold at most four save points before a moogle's.

### Added — What a field writes when a scripted battle is over
- **`[behavior]`'s `battle` takes an `after` table.**
  `do = { battle = 31611, after = { set_flag = [8801, 1], raise_flags = ["beaten"] } }` sets a story flag and raises
  a behavior flag when the battle returns to the field. So a boss can be marked beaten by the win itself, and a
  `die` branch on that flag removes him as the room fades back in: no walk trigger, no second visit. The writes run
  on any return to the field (a win, or a flee where the scene allows one), so use them to mark a fight won only on
  a scene that cannot be fled. The flag lints count them as setters. See `docs/BEHAVIOR.md`.

### Fixed — `lint` checks `[player] model`
- **`lint` now refuses a `[player] model` that `build` would refuse.** It never read the key, so
  `model = "freya"` linted clean and only failed at build time. The key takes a model id or GEO name, the same
  values `[[npc]] model` takes. When you write a character or archetype name, the error names the model to
  write instead: `"freya"` -> `model = "GEO_MAIN_F0_FRJ"` (or `192`), and for `"zidane"` it says to leave the
  key out, because the player is Zidane already.
- **On a verbatim fork, `lint` warns that `[player] model` is ignored.** A verbatim fork keeps the donor's own
  player. Re-skin it at import time with `import --swap-player`.
- The FORMAT reference no longer says character names work in `[player] model`. It now notes that a `[cutscene]`
  with `"player"` in its cast plays the re-skinned player's gestures from that model's own clips.

### Added — A warning for the 1-pixel line along a layer's edge
- **`build` and `lint` warn when a `[[layers]]` PNG will draw a 1-pixel line along one of its edges.** The game
  samples each layer's PNG with wrap mode REPEAT, so each edge blends with the opposite one. A front piece the
  frame cuts is opaque along that edge, so it draws a line of that edge's colour down its far side, over the
  room. The warning names the layer and the edge. The fix is a clear ring one game pixel wide round the PNG
  (4 texels at the usual size x4). A plate opaque all round, a PNG whose ring is already clear, and a line that
  would fall on the canvas border draw no warning. The build still ships your PNG exactly as you painted it.

### Added — Render all, in both card pickers
- **The field and model card pickers can render every picture ahead of time.** Each has a **Render all**
  button (*Render all field art* / *Render all previews*) that queues every card without a picture. It runs in
  the background behind whatever cards you scroll to, keeps going after you close the picker, and the same
  button reads *Stop rendering (N to go)* while it runs, in any picker you open. A field takes a few seconds, so
  an empty field cache is tens of minutes of work; models take a fraction of a second each. The pictures are
  kept per checkout, so this is done once for the folder you run the Workspace from.
- **Opening a picker no longer decodes every cached picture first.** A card's picture is decoded when the card
  is first drawn. With every field cached, opening the field picker used to freeze for about 3 seconds (about
  1.3 for models); now it costs a file check per card.
- **A closed picker is freed.** Each picker you opened stayed in memory for the rest of the session, holding its
  pictures and still decoding every render that finished. That would have multiplied the cost of a long
  Render all.
- **At 150% text size, the field picker's count line no longer overlaps the bottom row of cards.**

### Added — A battle map can have a light layer
- **A piece of a battle map can draw on a shader of its own.** In the map geometry the kit builds an FBX
  from, a submesh may now carry `"shader": "PSX/BattleMap_Plus_Abr_1"`. That is the game's own additive
  layer: a glow round a lamp, a shaft of light, a flame. It writes no depth, so a fighter standing in front
  of it still covers it. Proven in-game on a boss arena's lamp and crystals.
- **Fixed: a map made of several same-named pieces loads back whole.** Reading a kit-built map (the Blender
  add-on's Import Battle Map does this) merged every `Group_0` piece onto the first one's vertices, so a map
  split under Unity's vertex limit came back scrambled. Pieces with their own vertices now stay apart.

### Changed — Workspace: the Editor shows the field's room beside the form
- **One page for a field's rows and where they stand.** Selecting a row on the Editor now shows that row's
  field on its own art, with the row's form beside it. The row whose form is open is ringed on the art (a
  zone is drawn heavier).
- **Click the art to edit.** The room starts in a new Select tool: a click on an NPC, a prop, the spawn, an
  arrival or a zone opens its form, a drag moves it, and a click on the bare floor adds nothing. Place and
  Regions are on the same strip, and anything placed or drawn there opens its new form at once.
- **The form and the room stay in step.** What you type in the form is applied before any click or drag on
  the room, so neither can overwrite the other. A form with an invalid value keeps the room waiting until it
  is fixed. Undoing an edit made on the room returns to the Editor, on the form that was open.
- **The form gets the width it needs.** The NPC and Player forms have parts that cannot shrink, so the form's
  column widens to fit them. Once you drag the divider between room and form, it stays where you put it.
- **The Inspector starts shut on the Editor.** The form sits where the Inspector was; drag the right edge to
  open the Inspector again. The Map still shows it.
- **The room loads by itself.** A moment after you pick a field, its art loads in the background; clicking
  quickly down the tree loads only the field you stop on. Until the art arrives, a top-down map of the field
  stands in: the floor and every placed row, north up, each named, with the open row picked. Clicking a row
  on the map opens its form too. If the art cannot load (for example, no game install is found), the map
  stays, the reason is shown above it, and Load the room tries again.
- **Fields the room cannot edit still show their map.** A bundled example or an unsaved field shows where
  everything stands, read-only, with the reason above it.
- **The Place tab is gone; its tools are on the Editor.** The room beside the form has the same Place and
  Regions tools. A field card's **Place content on this field** and Ctrl-K's **Place content on the art**
  open the field on the Editor with Place picked, and the form hints point at the room beside the form. When
  the room is narrow, the tool's own choices (NPC, Prop, Spawn, Arrival, or the zone kinds) move to a row
  under the tool strip instead of squeezing the form.
- **Lay a field out on the map.** A new **Art | Map** switch on the room shows the top-down map instead of the
  art, and the same tools work on it: Place puts the chosen thing where you click, a drag moves an NPC, a
  prop, a chest, the spawn or an arrival, and four clicks with Regions draw a gateway or an event zone (Esc
  or a right-click drops a half-drawn one). The map shows true distances and the too-close warnings, so it
  is the place to space things out; it also works before the art has loaded. A spot off the floor is
  refused, with the reason, because the game resets anyone standing off the walkmesh. Things the room
  cannot move (a verbatim fork's spawn, anything placed in Blender) are not draggable on the map either.
  Surfaces are still drawn on the art, where the walkmesh's triangles show.
- **The zone settings no longer squeeze the form.** With Regions picked, a door's target and entrance now
  each take their own line when the room is narrow, instead of pushing the form beside it into a sideways
  scroll. Switching from Regions back to Place no longer leaves the room wider than it needs to be.
- **A fork's stock NPCs show on the room.** The donor's own NPCs and props, which an import carries as
  their own script (`[[object]]`), are now drawn on the art and the map where the import recorded them,
  labelled "stock NPC" and in the fixed (muted) ink. They can't be moved or opened: a click says whose
  they are. The too-close warnings (on the map, and in Check) now count them against what you place,
  at the size their own script gives them; two stock NPCs are never reported against each other, since
  that is the original game's layout.
- **A room whose art could not load keeps saying so.** The note above the map now says the art could not
  load, and that Load the room tries again, until you press it; before, the next click in the tree replaced
  the reason with the map's ordinary note.

### Fixed — The co-op bridge no longer drops its relay connection every few seconds
- **The bridge read a harmless "not now" from its relay connection as a disconnect.** Its two threads share one
  encrypted connection, and a read on it can come back "would block" (Windows error 10035, or OpenSSL's
  want-read / want-write) while the other thread uses it. The bridge treated that as the relay hanging up and
  reconnected, roughly every 25 seconds on each machine; a real two-PC session saw ~45 such drops in 10 minutes,
  and a pair could go briefly silent. It now waits for the data instead. A real reset still reconnects, and its
  log line names the error that ended the connection.
- **A bridge started from the Workspace's Co-op tab now writes its log file** (with a time on every line) under
  `%LOCALAPPDATA%\ff9mapkit\bridge-logs\`, as `ff9mapkit coop host` / `join` always did. The tab shows the
  file's path when the bridge starts.

### Changed — Every spacing check uses each row's own size
- **A cutscene walk is judged by the sizes the game uses.** Check's warnings that a walk target sits inside a
  character, or that a walk passes through one, treated every character as the player's size: closer than 192
  counted as touching. They now add the two characters' own sizes, the ones the built script gives them: two NPCs
  such as Vivi touch under 112, an NPC and the player under 152. The automatic detour around a character uses the
  same numbers, so a walk that passes 150 from a standing Vivi now goes straight instead of around. A walk to a
  character stops just outside the pair's two sizes plus a small margin: Vivi walking to the player stops 192
  away, not 232.
- **The player's own walk is no longer blocked by the spot the player started on.** In a cutscene where the
  player walks, every walk away from the start was flagged as "passing through the player's spawn".
- **Solid props and chests block a cutscene walk too.** The walk warnings and the automatic detour knew only
  the player and the NPCs, so a walk straight through a chest compiled as written and stopped against it in
  the game. A chest (160) and every solid prop now count, each at its own size; a walk-through prop
  (`collision = false`) and a held one don't. A prop or chest that only appears after a flag still counts,
  because the build can't know which flags a scene runs under. The Cutscene tab marks them on its stage, and
  when a drag comes too close to two rows at once its coordinates line names the closer clash first.
- **The Behavior and Cutscene tabs show each row's real size while you drag.** Dragging a post, the player's
  start or a walk target shows a ring at that row's own size. When it comes too close to another row, both rings
  turn the warning colour and the coordinates line names the other row; the zoom hint steps aside while that line
  needs the room. A post is judged the way Check judges two rows, so a pair that is never there at the same time
  does not warn; a walk target is judged by the same list as the cutscene walk warnings. The ring used to be 192
  for everything.
- **`tools/field_layout_probe.py` reports the same close pairs as Check** and draws each ring at its row's own
  size. Pairs that are never there at the same time are no longer called tight.

### Fixed — A treasure chest checks the bag before it gives
- **The item is no longer lost.** A `[[chest]]` opened with 99 of its item already held said "Received",
  latched open and gave nothing. It now does what FF9's own chests do: it opens, and only with room for
  the whole count gives the item and stays open. Without room it shows the game's "Cannot carry another
  …" box, closes its lid again and stays unopened, so the player can come back. Gil chests are unchanged
  (gil stops at 9,999,999 by itself).
- **A chest holds 1 to 99,** and so does an `[[event]]`'s `give_item` -- a bigger count can never fit, so
  the build refuses it. An event's *Skip if bag full* now checks for room for its whole gift, not just one.

### Added — Rows standing too close
- **Check warns when two solid rows jam.** NPCs, props, chests and the player's start each take up room
  on the floor; two closer than that block each other -- a walk that reaches either one stops, and nothing
  passes between them. Each row's size is the one its built script gives it: 56 for Vivi, the moogles and
  most NPCs and props, 96 for the player, 160 for a chest.
- **The Inspector shows it too.** The row's card says what it stands too close to, the field counts it
  among its problem rows, and the room map rings both rows of each pair and ties them with a line.
- **Rows that are never there together are left alone:** two NPCs on opposite gates of one flag (the
  before/after pair on one spot), beat windows that never meet, the spawn and the arrivals, and a pooled
  behavior unit that only appears when spawned.

### Changed — Workspace: each tab decides what sits beside it
- **The Place, Behavior, Cutscene and Trace tabs get their width back.** Before, the project tree and the
  Inspector took about 540 of a 1280 px window on every tab. These four tabs each show one whole field, so
  the tree on their left is now a narrow **field switcher**: one row per field of the open project, with
  the same icon and unsaved dot as the tree. Picking a row shows that field without leaving the tab.
  Behavior, Cutscene and Trace keep their own column on the right (Problems, Compile, Staging). Place has
  nothing there, so its canvas runs the full width. Measured at 1280 px and 100 %, the Place canvas went
  from 708 to 1105 px wide.
- **Tabs that don't work on the project's fields show no side panes.** Home, Import, Floorplan, World,
  Battle, Summons, Models, Sounds, Build & Deploy, Story State, Item & Equip and Co-op now run the full
  width of the window. Both panes start shut, and either can still be dragged open from the window's
  edge; the tab remembers it. The Editor and the Map keep the project tree and the Inspector.
- **Each tab keeps its own sizes.** Drag a divider on the Behavior tab and Behavior remembers it, across
  tab changes and restarts, while the Editor keeps its own. Only a drag is remembered. A size the window
  forced, a pane pinned at its narrowest, is forgotten the next time the tab shows, and a pane dragged
  fully shut stays shut. A layout saved by an earlier version still applies to the tree-and-Inspector tabs.
- **A narrow window shares out the space.** When the window cannot fit both side panes at their usual
  width, each gives up some width in proportion to how much it has above its narrowest, instead of one
  of them dropping to a sliver. This happens again whenever the window is resized. The window's narrowest
  width now depends on the tab showing, not on the widest tab: at 125 % text, with a field open on the
  Behavior tab, it fell from 1102 to 836 px.
- **The Behavior rule ladder wraps instead of cutting off.** A rule that does not fit on one line continues
  on the next, so the verb (what the rule does) is never hidden off the right edge. "AND" stays with its
  condition and "→" stays with its verb. The unit bar's four buttons move under the unit's name when the
  bar is narrow.
- **The Editor tab's label stays "Editor".** It used to change to "Editor — Field", "Editor — NPCs" and so
  on with every click, which moved every tab after it along the strip. What the Editor holds is now in
  the tab's tooltip.

### Changed — Workspace: more of the window is work area
- **The status line shares the breadcrumb row.** "You have unsaved edits", "Your field is ready" and
  "Deployed to your test slot" used to take a full-width row of their own under the breadcrumb, for one
  sentence and a button or two. They now sit between the breadcrumb and Deploy, on one line; a sentence
  that does not fit ends in "…" and shows in full on hover.
- **Place and Trace open straight onto their work.** The large "Place" and "Trace" titles repeated the
  tab's own name, and their one-line descriptions took another line; both are gone, and the description
  is now the tab's tooltip.
- **Their status notes moved out of the way.** Trace's note ("Reopened …", "Changed since the last
  Generate …") sits on the Generate row when it fits on one line beside it, and under it when it does not.
  Place's note sits in the top-left corner of the room view, where it does not cover the floor.
- **Trace's two top rows become one when they fit.** The photo row (Open a photo, Pitch) and the drawing
  tools (Floor, Cut-outs, Regions, Detect floor, Undo, Clear) share a line on a wide window and split
  into two rows as before on a narrow one.
- At 1280 × 800 and 100 % text, the Place room view went from 352 to 499 px tall.

### Changed — New events, scenes and walk-on choices come with their once-flag
- **The number is written into the row.** An event, a cutscene scene or a walk-on choice with no `flag`
  is numbered at every build from its place in the file. Deleting or inserting an earlier row moved it,
  and a saved game then remembered the wrong row as done. The Workspace now writes the number in when it
  creates the row: **Add Event**, a zone drawn on the Place tab, **Add scene** and **Duplicate scene** on
  the Cutscene tab, and a choice at the moment it is given a zone and `trigger = walk`.
- **Which number.** In a field in no campaign, the lowest bit of that row type's own band above every
  number the build hands out there (a field's first event still gets 14664), so no other row moves and
  nothing lands in the range a campaign's blocks use. In a campaign field, the top free bit of that
  field's own flag block, as for a chest. A second scene in a campaign field needed a hand-picked flag
  before; it now has one.
- **A full block.** When a campaign field's own block is full, the number comes from above every block.
  That pick now also steps around what the other fields of the campaign write down (their unsaved rows
  included), so two full fields are no longer handed the same number. This holds for chests and flags
  too.
- **The Event and Choice forms show it.** Both gain an advanced *Once-flag* box. Clearing it hands the
  row back to the build's numbering.
- Rows already in a file are not touched, and a hand-written row with no `flag` builds as before. The
  older `ff9mapkit edit` form editor does not fill the number in.

### Fixed — The flag-band numbers in the docs, the forms and the error messages are the kit's own
- **The custom band is [8712, 16048).** The docs, the Flag form's help and a dozen error messages said
  `[8712, 16320)`. Everything from 16048 up belongs to the kit (the nameplate words, the QTE scratch, the
  co-op cells), so an index picked from the printed band was refused by the next check. Every message
  now prints one name, `flags.SAFE_CUSTOM_END`. What a field may use has not changed. A campaign's or
  journey's shared flag and a `[siege] flag_base` are now refused at 16048 rather than 16320.
- **Automatic once-flags start at 14664, not 9100.** FORMAT.md, GLOBAL_RESOURCES.md, tutorial 08 and the
  field-scripts skill still gave the bands the kit left when the safe band was partitioned. They are
  event 14664 / cutscene 14704 / choice 14744 / on_entry 14784 / ate 14824, 40 bits each. The campaign
  docs now give the member-block ceiling as 14664 (93 fields at 64 flags each), not the choice scratch.
- **`[siege] flag_base` was checked against the old bands.** A base inside the real automatic bands
  passed, and a free one in 9100–9599 was refused. The check reads the bands from `flags.py`, and
  refuses a band that runs into another kit region: nine or more hire classes at the default base ran
  into the ferry words.
- **"Mognet locks" in `flags-inspect` and the save list counted too many.** The count took in the byte
  after the lock tables, so the first-moogle latch and the kit's defeat marker each counted as a letter.
  It counts bits 8376–8503.
- **Workspace:** a `[[flag]]` index inside a region the kit keeps now shows a problem mark; the build
  already refused it.
- A test (`tests/test_flag_band_docs.py`) holds every `[8712, N)` and every automatic-band number in the
  docs, the skills and the package to `flags.py`.

### Fixed — Chest flags are checked like every other flag, and the Workspace picks them
- **A new chest comes with its flag.** Adding a chest in the Workspace fills in its opened-flag. The
  number is written in the row, so it does not move when rows are added or reordered. A hand-written
  chest still needs a flag; the build's message now names a free one for that field instead of always
  8712.
- **"Add flag" no longer gives every field the same bit.** A field's first flag was always 8712,
  counted from that field's own flag list alone. Two rooms' chests then opened together, and in a
  campaign 8712 is also the first member's automatic cutscene flag. A campaign member now gets the top
  free bit of its own flag block, and any field's pick steps around every number its file writes down.
- **Refused: a chest flag inside a region the kit keeps for itself** (compiled behavior state, the ferry
  word, the co-op cells) typed as a raw number. The same number in a `[[flag]]` row was already refused.
- **Check, one field.** A chest now counts as setting its flag, so an NPC or door that appears on a
  chest's flag no longer warns "no event sets it". Two chests on one flag are named. A chest flag that
  is also an automatic once-flag of the same campaign member is reported; so is any flag typed onto a
  member's automatic cutscene flag, which was missed for every kind of row.
- **`lint-campaign`.** A chest flag or explicit once-flag that is another member's automatic once-flag
  (or its own) is an error. A chest flag inside a sibling's flag block, and two members' chests on one
  flag, are warnings. Two different names on one index, across members or against a campaign flag, is
  an error. `set_flag = [index, value]` now counts as setting the flag: field A setting what field B's
  door needs used to warn "permanently locked". A declared shared flag set by several members no longer
  warns.
- Not changed: events, cutscenes and choices without a `flag` still get automatic once-flags counted off
  the row order. No existing campaign in this repo or the playtest folders lints differently (52
  checked).

### Added — The Memoria launcher shows which Dream World IX engine is installed
- With the Dream World IX engine installed, the Memoria launcher shows a **DREAM WORLD IX** badge beside
  **MEMORIA ENGINE**, naming the engine's version. Its tooltip gives the engine patch it was built through and the
  Memoria release it is built on. It also warns that updating Memoria from the launcher replaces the Dream World IX
  engine with stock Memoria.
- The badge reads the engine file itself, so it goes away when a Memoria update or a restore puts stock Memoria back.
  The launcher's own Memoria version now names that release instead of the engine's build date.
- `ff9mapkit setup --install-engine` installs the launcher too when the engine bundle carries it, backing up the old
  one. If the launcher is open it is left alone, and the engine is still installed.
- `tools/build_memoria.py --dwix-version VER` sets the version the badge shows; local builds say `dev`.
- `ff9mapkit doctor` and the Workspace's **Setup & Health** page read the same version from the engine file, e.g.
  "Dream World IX engine dev (through s173), built on Memoria 2026.11.09". They used to judge from the
  `dwix-engine-backups/` folders the installer leaves, which stay behind after a Memoria update puts stock Memoria back,
  so they could claim the Dream World IX engine when it was gone. Stock Memoria now reads as stock whatever backups
  are left. An engine from before s173, such as the 1.0.0b22 bundle, has no version to read and is named as "from
  before s173". Off Windows the engine file's version can't be read, so `doctor` still goes by the backups and says
  that is a guess.

### Changed — Workspace: facing is a compass, window tail is a dropdown
- **Facing has a compass.** The NPC, chest, prop and player-spawn forms showed facing as a number from
  0 to 255. Each now has a small compass beside the number: click or drag it to turn the row, or keep
  typing the number. Hold Shift for an angle between the compass points.
- **The compass follows the field's camera.** Up on the compass is up on screen, and its N, E, S and W
  turn to where those directions are in the picture, so a click at the bottom faces the viewer on
  every camera. The old hint said "0 = south (toward the camera)", which is only true on a camera
  that is not turned.
- **Words beside it say both**, for example "south-west · left on screen". When the field's camera
  cannot be read on this machine (a borrowed camera file that is not here), north is up and the screen
  half is left out rather than guessed.
- **Window tail is a dropdown.** It was a text box that took one of eleven codes. The rows now read
  "Upper right (UPR)" and so on, and the first row names the one the game uses when the key is left
  out. The file still gets the code.
- **The Inspector's room map shows which way is up on screen** when the camera is turned: an arrow
  under its N mark, and a sentence on the card. The card's facing lines add where a row looks on screen.
- A facing outside 0–255 is refused as it is typed. The build already refused it for an NPC and the
  player spawn; for a prop it wrapped around without a word (300 became 44).
- Not changed: the facing inside a per-door arrival row and the cutscene editor's turn step are still
  plain numbers.

### Changed — Workspace: the console's minimum height follows the text size
- **At its smallest the console shows a whole result line and a whole row.** Its minimum height was
  a fixed 120 pixels, which fits one result line and the first line of the Problems list at the 100%
  text size and cut both in half at 150%. It is now worked out from the text size and density in use.
- **A result too long for its room ends in an ellipsis.** It shows the whole lines that fit, and the
  full text is in its tooltip. It used to show the bottom of one line and the top of the next.
- **The collapsed console strip grows with the text.** It kept the height it had when it was collapsed,
  so a larger text size cut its header off.
- The window's own minimum height rises with it at the larger text sizes: by 4 pixels at 110%, 18 at
  125% and 32 at 150%. At 100% nothing changes.

### Changed — Workspace: the Problems list wraps its rows
- **A long row wraps to the column.** It used to run off the right edge behind a sideways scrollbar,
  and in a short console that scrollbar covered the one row there was room for. A file path breaks
  after its separators, so the file name at the end of an error stays in view.
- **A row's icon sits on its first line**, so the mark that says whether a row is an error shows even
  when only one line of it does.
- **The list scrolls smoothly** instead of a row at a time, so a row taller than the console can be
  read to its end.

### Changed — Workspace: renaming and deleting a row is safer, and problems show in the tree
- **A rename takes the rows that name it along.** Renaming an NPC, a marker or a story flag now also
  renames it in every row of the field that named it: the choice an NPC opens, the prop it holds, the
  cutscene it is cast in or walks to, the Behavior tab's units, and every place a flag is set or read.
  It used to leave those rows naming something that no longer existed. The save bar and the Problems
  list say which rows were changed, and one Undo takes all of it back.
- **What a rename cannot follow is said.** If a Blender scene beside the field places the row by its
  old name, or a part of the file the rename does not read still holds that name, the save warns
  about it. When two rows share the name being changed, the rows that name it are left alone.
- **Delete says what depends on the row.** The question asked before a row is deleted lists the other
  rows that name it and would be left naming nothing.
- **Rows with a problem are marked in the tree.** A row with a problem wears a small warning corner on
  its icon, and so do its list and its field, so a problem is in view without selecting each row.
- **The Player card lists the doors that arrive.** In a campaign, a field's Player card lists each
  gateway that leads into the field and where its player lands, says when a door falls back to the
  spawn because the field has no arrival row for it, and names an arrival row no door uses. Each door
  is a link to its gateway. The card also writes the spawn and each arrival row in words.
- **A renamed row is renamed everywhere on screen.** The Editor tab and the breadcrumb went on showing
  the old name after a save; they now change with the tree and the form's title.

### Changed — Workspace: the project tree and the Inspector say more about each row
- **Each kind of row has its own icon.** Every row under a field wore the same rounded square, which read
  as a column of unticked checkboxes. NPCs, props, gateways, events, chests, flags, markers, choices and
  the rest now each have their own, and the breadcrumb above the form wears the same one.
- **An empty list is dimmed.** A list with nothing in it ("Surfaces (0)") is drawn dim, the way a section
  that is not set yet already was, and hovering a dim row says what dim means.
- **A row's problems come first.** The Inspector lists what is wrong with the selected row before
  anything else. A field, and each list, names the rows that have a problem as links — it used to say
  "2 object(s) with issues — select one to see" without saying which two.
- **Rows link to the rows they are tied to.** An NPC's card links to the choice it opens, the prop it
  holds and the cutscene it is cast in; a story flag's card lists everything that sets or reads it; a
  gateway into another field of the campaign says where the player lands there. Each is a link that
  selects that row.
- **A small map of the room.** Above the card is a top-down drawing of the field: its floor, its
  gateways and event zones, and everything placed in it, with the selected row picked out and a tick
  showing which way it faces. North is up. Hovering a mark names it and clicking one selects its row.
  The map is for finding your way; the Place tab is still where things are moved.

### Changed — Workspace: the field editor's forms are easier to read and to save
- **A form is titled with its row's name.** The title was the row's internal key ("npc:0"). It is now the
  name the tree shows ("Sage"), with the kind of thing beside the field's name above it. A chest is named
  for what is inside it ("Potion x1") and an unnamed prop for what it is ("barrel"), in the tree too.
- **Save stays on screen.** Save, Reset and Delete are pinned under the form instead of sitting at its end,
  so they are in view however far the form is scrolled. Delete sits alone at the far end of the bar. When
  the field has unsaved changes the bar names the field, and Save's tooltip names the file it writes.
- **Long forms have sections.** The NPC, event, chest and prop forms are cut into headed groups such as
  "Who it is", "What it says", "Where it stands" and "When it appears".
- **Hints point at the app.** Position and zone hints name the Place tab, which sets them with a click;
  the footstep-sound hint names the Sounds tab, which lists every sound with its id.
- **Inputs stop at a readable width.** A form no longer stretches across a wide window, and boxes that
  take a whole number (Facing, Field ID, Gil) are short.
- **Plainer wording.** "2 NPCs on this field" (was "2 npc(s)"), and "Remove player setup" (was "Remove
  player").

### Fixed — Workspace: five display faults in the field editor
- **The Inspector no longer cuts off its text.** Selecting a row with a long title (a `[[surface]]` row, whose
  title is a sentence) cut every line of the Inspector off at the pane's edge. The title now wraps, and nothing
  the card says can push it wider than the pane.
- **A mistyped value no longer squashes another field.** When any field showed an error under it, the tallest
  other field lost height to make room: on an NPC, the dialogue preview was cut short and its "fits the
  window" line printed over the preview. Every field now keeps its own height.
- **The selected row in a tree has one highlight.** It drew two accent bars with a gap between them, and a
  hovered row drew two blocks. Both are one shape now, in the project tree and the Behavior tab's unit list.
- **"Open Save…" shows its ellipsis** in the toolbar. At the default window width the search button beside it
  reads "Search anything" and no longer loses a letter.
- **The Cutscene summary page** keeps its text and buttons together at the top.

### Added — shape a stretch of a minted island's coast
- `world-island ... --coast-edit X,Z:WIDTH:DEPTH` (repeatable, applied in order) pushes one stretch of the island's
  coast out to sea (DEPTH > 0) or pulls it in (DEPTH < 0): the coast point nearest X,Z and WIDTH units of shore around
  it move along the coast's outward direction, the whole DEPTH at the point, easing to nothing at the stretch's ends.
  It works on a drawn coast (`--sketch`) and on a rolled island (`--center`/`--cell`).
- The rest of the island comes out exactly as it was without the edit: its rock texture, its grass tiles, its meadow
  patches, and every block the edit does not reach, byte for byte. Adding another edit far away leaves the earlier
  ones' stretches exactly as they were too. A meadow patch whose ground the edit takes is dropped, and the command
  says so. An island minted with its own `--rim-run` keeps that cliff run along the edited stretch.
- An edit is refused in plain words when its point is not on this island's coast, when its width (16 to 120) or depth
  (-10 to +12) is outside what was measured to mint, or when it would make the coast cross itself, pinch a neck, sharpen
  a tip past what the cliff wall can follow, take the island's centre, or leave the coastline off the game's own shape.
  Edits whose stretches together leave none of the coast where it was are refused too, and so is an island with
  `--relief` (its rolling ground eases to the cliff top, so it would move with the coast).
- Recipes keep it: the `[[island]]` row gains `coast_edits = [[x, z, width, depth], ...]`; a row without it replays the
  bytes it always did.
- In the World tab, **Shape a coast** now shapes the coast of an island your draft made, on the game's own world or a
  blank one (where the card is now offered, for those islands only). Click the island's coast: the card draws the
  island's coast and the stretch that will move, with two handles, Width (how much of the coast) and Move (plus pushes
  it out, minus pulls it in). Click by a stretch already shaped (its marker) to drag it along the coast, retune it, or
  Remove it; click anywhere else on the coast to shape another stretch. Check runs the island's own command with the
  stretch added and says what the island's gates say, with the island card's time estimate.
- Accept writes it as an edit of the island's step: the step and the ones after it come out of the draft, the island
  goes back with its coast shaped, and the steps after it go back on top -- so Undo, Redo, Edit and Delete work on it
  as on any step, and a step whose ground the stretch takes refuses, leaving the draft exactly as it was. The recipe
  bar's Edit of an island whose coast is shaped opens this card on it. Stock coasts are morphed exactly as before.
- When you move, retune or Remove a stretch, every stretch shaped after it keeps its place along the coast, even one
  you placed on the land the earlier stretch pushed out (that one used to be refused with "pick it on the coast"),
  and the card says so.
- When the island's edit closes, the card says how it went, in full: the recipe bar's report of the edit (with the
  steps put back on top, or why it was not written), while the bar keeps one short line. An island with a stretch the
  handles cannot show (a hand-written width like 30.5) is refused when you click it, in the same words the bar's Edit
  uses, before any Check. Copy command waits for the bar's Edit of the island (an Accept here is no single command),
  and the card's words name `world-island`. A stretch moved or retuned reads "its handles changed" on the bar, not
  "X is now X".
- Show in game after a shaped stretch puts the party on the island as written, at least 4 u inside its new coast (a
  pulled-in stretch's old point is sea). On a blank world the card shows only the island's handles and words.
- An edit that would push an island over the map's top or bottom edge is refused as that edit's doing ("push that
  stretch out less"), not with advice to move the island; a refusal names the x you typed, even across the world seam.
- A prefab cannot carry a shaped coast yet: Save as prefab greys a shaped island and says why, and `world-prefab
  --save` and the catalog reader refuse one up front, in the same words.

### Changed — `world-transplant --in-place` refuses a disc it cannot reshape
- `--in-place` reshapes the game's own map on disc 1 or 4. `--target-disc` with it, or `--disc 2`, `3` or `9`, is now
  refused before anything is read (exit 2); before, `--target-disc` was silently ignored and other discs were
  accepted. The coast morphs' wall-cycle reader takes only the game's own whole-texel walls, so a minted wall never
  feeds a stock morph.

### Fixed — coast morphs run on the disc they name
- A recipe's `[[morph]]` row now morphs the disc `world-fuse --disc` composes (disc 4 reshapes disc 4's coast; before,
  it morphed disc 1 and, with `--skip-mirror`, left disc 4 alone); `--disc 2`, `3` or `9` is refused in words before
  any step runs. The World tab composes on disc 1, as before.
- `world-morphs --disc 4` judges every window on disc 4's own bytes and prints deploy lines that carry `--disc 4`
  (before, it found disc-4 windows but tested them on disc 1 and printed disc-1 commands). Disc-1 output is unchanged.

### Changed — every World-tab check and Accept about a second faster
- Each card's check and Accept used to spend about a second loading the reader for the game's asset files, to read
  the stock world map. The first job now saves what it read into one cache file (about 56 MB, in the kit's local
  cache, rebuilt when your install or the kit changes), and every job after it reads that instead. A carry, island,
  terrain or coast check now takes about half a second (was nearly 2); forest and mountain about 2 (were over 3).
- **Remove an island** accepts in about 2.5 s (was 5.5): besides the faster jobs, the undo copy it takes of the whole
  map is now written as one file instead of a thousand.
- Every job writes exactly the same bytes as before. Set `FF9MAPKIT_NO_STOCK_CACHE=1` to turn the cache off.

### Changed — island and prefab checks and Accepts are faster
- **Add a prefab** accepts in about 10 s (was 21) and checks in 6 (was 10). **Add an island** accepts a round island in
  half the time, and a 900u drawn coast in about 30 s (was over 2 minutes).
- Two pieces of the mint were slow: the step that marks where boats may land around new land, and the cut of the
  deep sea from under it. Both are faster, and both write exactly the same bytes as before: every card's Accept was
  compared file for file against the previous code.
- The island card's time estimates were measured again. An Accept now says how long it will take whenever that is
  more than a few seconds.

### Changed — a drawn island can be up to 900u across (was 400u)
- **Draw the coast** (and `world-island --sketch`) now mints islands up to 900u across; the old 400u limit was a
  guess. An 880u drawn C was minted onto a blank world and walked into through a door, and every part of it stood
  where the kit predicted.
- The mint is much faster on big islands, so this is practical: a 600u island checks in about 10 s (was nearly 4
  minutes) and a 900u one in about 20 s (was over 20 minutes). Every island the kit could mint before comes out byte for byte the
  same; only a drawn coast past the old limit takes the new, faster grass layout.
- The island card says how long its check and its Accept will take, from the size of the coast you drew (an Accept
  takes about one and a half times the check).
- The card now refuses a coast that reaches block (3, 9) as soon as you draw it. The mint always refused that block
  (the engine loads the Water Shrine's block in an order of its own), but on a blank world you only found out after
  the full check.

### Fixed — drawing a large coast no longer freezes the island card
- With **Draw the coast**, a large or crescent-shaped island froze the Workspace for seconds on every corner added
  and every drag step. Finding the island's centre walked a 2u grid over the whole shape point by point (2 to 6.6 s
  for a C about 300u across). It now finds the same point at once (0.07 s), and a drag carries the centre along
  until the drop. Measured on the card: a corner about 150 ms, a drag step about 25 ms. The mint is centred on the
  same point as before.

### Added — Prefabs on a blank world
- **Add a prefab** now works on a blank world: a catalog landmass on its open sea, turned or not. From the command
  line: `ff9mapkit world-prefab NAME --cell BX,BY --mod-folder F --target-disc 9`.
- A prefab there is held to the same identity as on the game's own world. Every catalog prefab composes on a blank
  world as its catalog land, fingerprint for fingerprint (measured for all eight), and a blank world has no stock
  land near any site, so the check is the full fingerprint everywhere. Its clear window reads the blank world only,
  and nothing is copied to disc 4.
- **Save the draft as a prefab** works from a blank world's draft too. The new prefab is fingerprinted on the game's
  own world as before, and places on either world.
- A recipe's `[[prefab]]` row places into the blank world when the recipe is a blank world's.

### Fixed — a blank world's recipe carried its coasts into the game's own world
- A recipe made on a blank world replayed each **Carry a coast** step into the folder's Disc1, the game's own world,
  instead of the blank world. That included the World tab's own: opening a recipe, and putting the later steps back
  after you edit a placed one. It now carries into the blank world. A sink or coast-morph row in a blank world's recipe is refused (both act on the
  game's own world).

### Added — More cards on a blank world
- **Add forest**, **Add mountain**, **Add a hill** and **Carry a coast** now work on a blank world. The forest,
  mountain and hill go on an island you made there; Carry a coast puts a real coastal block onto its open sea.
- Each writes the blank world's own ground in one step (`--target-disc 9`; the carry adds `--all-sea-target`). The
  game's own world is not touched, and nothing is mirrored to disc 4. A recipe saved on a blank world replays these
  steps too.
- The cards that still do not work there are greyed in **Edit the map**, each with its own reason: Add a prefab,
  Change with the story, Shape a coast (it reshapes the game's own coastline in place), Move the river, Sink an
  island and Save the draft as a prefab.

### Fixed — the cards on a blank world read its own ground
- On a blank world every card read the ground under its ghost from the game's own world in the same folder. Once
  the blank world had a draft (after the first Accept), the cards said "The island could not be read", so a second
  island or a reshape could not be placed from the Workspace. They read the blank world's own land now, and a blank
  world with no land yet is open sea.
- The blank world's summary line no longer ends with "its land under Disc9". At 150% text size it wrapped far
  enough to cut a card's verdict short.

### Added — A way out of a blank world
- **Add a landmark** now works on a blank world, where it is the world's way out. Click its land and pick the field
  it enters; in the game the party stands there, a "!" appears, and Confirm enters the field. With a door into the
  world in the same field, the two make a round trip.
- From the command line: `ff9mapkit world-landmark --mod-folder F --disc 9 --at X,Z --enters FIELD`. `--disc 9`
  means the blank world the folder registers.
- It is written into the blank world's own script (every language) and its own ground only. The game's own world is
  not touched, and nothing is mirrored to disc 4. **Show in game** picks it up without a relaunch.
- Removing it (click its cell again, or `--remove --disc 9 --at X,Z`) gives the blank world's script back exactly
  as `world-blank` wrote it.
- On a blank world the way out enters a field of your own and has no nameplate and no building yet. Open sea is
  refused: place it on land you made, once that land is promoted.

### Fixed — a blank world's inherited entrances
- A blank world's script is a copy of the game's WORLD11, and `world-landmark --list` counted its 41 inherited
  entrances as the folder's own landmarks. The landmark card then offered to remove them. Each world's landmarks
  are now listed and removed apart, and a blank world's script is read against the copy it came from.
- A blank world's script no longer counts as "another folder's world scripts", which refused landmarks of the
  game's own world in every other folder.
- The World tab lists a folder that registers a blank world even before it holds any land.

### Added — A blank world to build on
- The World tab's folder list offers **Start a blank world in <folder>…**: a third overworld (world 9013) that
  starts as open sea, for land you make yourself. It needs the custom engine (the Path D patches, s70-s75).
- Starting one registers it in that folder: a `WorldScene 9013 WORLD13` line in its `DictionaryPatch.txt`, and the
  world's script, a copy of the game's own WORLD11 dispatcher read from your install. The game reads the line at
  launch, so it needs one relaunch. The same from the command line: `ff9mapkit world-blank` (`--status`,
  `--remove`, `--dry-run`, `--id`, `--name`). `--remove` takes the registration back and keeps the land.
- Pick **<folder> · blank world 9013** in the list to edit it. Its land goes under `FF9_Data/WorldMap/Disc9`, so
  nothing done there touches the game's own world, and nothing is mirrored to disc 4. It has its own draft
  (`<folder>.disc9.draft`), undo history and recipe. A recipe saved on it starts with `target_disc = 9`, and
  `world-fuse` composes it into the blank world without a flag to remember.
- **Add an island** and **Reshape the ground** work on a blank world. The other cards are greyed in the **Edit the
  map** menu, and their tooltips say why. Reshape refuses open sea there, since a blank world has only the land you
  made. The Before/After story switch is hidden.
- A way in: `[[gateway]] to = "worldmap", world = 9013, arrive = [x, z]` in a field.toml is a door that goes
  straight to that world and lands the party at `arrive`. `arrive` is required: a blank world's own arrival point
  is open sea.
- **Show in game** on a blank world reloads it in place when the game is already there. Otherwise it says how to
  get in (a door, or the `~` menu's World tab).

### Fixed — greyed menu entries
- A disabled menu entry is now drawn greyed. Before, it looked the same as the entries you can pick.

### Added — Change with the story: which script sets the flag
- A story change that waits on a flag nothing sets never happens in play. Every check in the **Change with the
  story** card now says which script sets the flag ("Set by field 4011 (ROOM2)."), or warns: "Nothing the game
  loads sets it, so this never happens in play."
- A new **Flags…** button beside the flag number lists the story flags that the game's own scripts set, grouped by
  the script that sets them. Pick one, and the change happens when that script sets it.
- The answer comes from reading every field, world and battle script that the game loads from your mod folders
  (in `Memoria.ini` order, the first folder holding a script winning). Each script's flag writes are kept in a
  cache until the file changes, so only the first read takes a few seconds.
- With a field, campaign or journey open in the Workspace, the menu shows the names its `[[flag]]` tables give the
  flags ("9531 cave_sealed"), and lists the flags it names that nothing the game loads sets yet.
- A flag inside a byte that a script writes whole (a counter, not a flag) is pointed out.
- New command: `ff9mapkit flags-writers [FLAG ...]` prints which loaded script sets each flag, or lists every
  story flag some script sets. `world-terrain --when` and `world-forms --when` print the same line, and their
  `--report-json` carries it as `set_by`.
- The "Change" caption before the card's first list is gone (the card's title already says it): that keeps the
  card inside a 1280-wide window at the 150% text size with the new button.

### Added — Change with the story: a block's building and entrance too
- The **Change with the story** card's new **Change** list adds **The building** and **The entrance** to
  **The ground**. Click a block, and once the story reaches the condition:
  - its stock building is **Removed**, and the hole in the ground under it is filled from the ground around it;
  - or **Another building** stands there instead (an OBJ you pick, placed where you clicked; it is drawn only, and
    the ground under it is blocked);
  - its entrance **Closes**, or **Opens only then**.
- Accept is one command, and the recipe keeps it as one step: `world-forms --building2 X Y none|PATH.obj --when
  "<condition>"` and `world-forms --entrance2 X Y off|only --when "<condition>"` mark the block to switch on the
  condition once every check has passed, on disc 1 and on disc 4's own ground. Where disc 4 has no entrance on
  that block, the check says disc 4 keeps the block as it is. A recipe holds them as `[[building2]]` and
  `[[entrance2]]` rows.
- The 3D view's **After the story changes** now draws the block's form-2 building as the engine does: a removed
  building is gone, another one is drawn, and a block with no `Object2` keeps its building.
- `world-forms --report-json PATH` writes the verdict as JSON, as the other world verbs do.
- Needs the custom engine (patches s92 and s93).

### Changed — up to 52 custom playable characters, and they can change their gear
- `[[playable]]` ids now run **12–63** instead of 12–15. The old cap was the kit's caution, not an engine
  limit: the roster is a dictionary, and 63 is where the engine's per-character equip bit would wrap onto a
  canon character's. Each character still gets its own preset (now 20–71), battle serial, model id and portrait.
- The pools shared by the whole mod are wider too. Minted battle commands use `46`, `35`–`40`, then `100`–`255`
  (Memoria reserves only `48`–`99`), so every custom character can mint both command slots; the old 7-slot pool
  ran out at four characters. Custom abilities run `192`–`383` instead of `192`–`223`. Existing builds keep
  their ids: the new ranges only extend the old ones.
- A custom character can now **equip** gear. Stock `Items.csv` has no column for an id past 11, so before this
  it kept its starting set and the Equip screen offered nothing. The build now writes Memoria's
  `Data/Items/ItemEquipPatch.txt`: by default the character equips whatever its `borrow` can, following any
  `[[item]] equippable_by` change to that character. New keys `equip_like`, `equip_add`, `equip_remove`
  adjust it; `equip_like = false` keeps the old behaviour. `deploy_field` ships and reverts the file.
- Custom portraits now fail the build if their packed sheet would pass 8192 px (52 at the stock 132×190 fit).
- Custom characters now stay on the bench through the story's party resets, on the custom engine (patch s171).
  Real FF9 fields rebuild the roster with `SetPartyReserve`, whose masks can never name an id past 11, so a custom
  member who was not in the active four used to vanish from every later Party menu. s171 leaves custom characters
  out of that reset; canon characters behave exactly as before. On stock Memoria the old behaviour remains. Proved
  by the harness against the engine before the patch (`studies/playable-characters/bench/benchcheck.py`).
- New `[[playable]] available_when`: a story flag decides whether a custom character is on the bench, on the
  custom engine (patch s172). Set the flag to bring the character in, even with a full party or without ever
  recruiting it; clear it to send the character away. The build writes `Data/Characters/BenchFlags.txt`, and
  `deploy_field` ships and reverts it. The build warns when a character has `recruit = true` and nothing in the
  mod sets its flag, since it would leave the bench the first time it left the party. Stock Memoria ignores the
  file. Proved by the harness against the s171 engine
  (`studies/playable-characters/bench/benchflags.py`).
- Custom characters can be renamed, on stock Memoria too. A `[[choice]]` row's new `rename` key opens the game's
  rename screen, using the same script bytes as the game's own renamer in Daguerreo. Before this the kit had no way to
  open it, and the screen was black for a custom character, with its name field barely visible and a raw text key
  where the profile goes. Every custom character now gets a background (new `rename_art`, or by default its
  `portrait` fading into a light panel) and a profile (new `profile`), and `deploy_field` ships and reverts both.
- Saving and reloading keeps custom characters intact at ids 12, 26, 40 and 63, checked in the game across two
  launches (`studies/playable-characters/bench/savecheck.py`).

### Added — Change with the story: ground that changes when the story does, from the World tab
- A new card in the World tab's **Edit the map** menu stamps a raise, lower or level, like **Reshape the ground**.
  The stamp goes into the ground the blocks switch to once the story reaches a condition: a story flag being set
  (8712-16143), the story reaching a ScenarioCounter, or a condition you type. Until then the game shows the ground
  as it was. The game decides each time the world map loads.
- The 3D view's new **Before / After the story changes** switch draws the blocks with the ground they switch to.
  The card turns it to After when it opens.
- For a story-flag condition, after a Promote, **Show before** and **Show after** clear or set that flag in the
  running game, reload the world and put the party at the change, so both grounds can be walked
  (`tools/world_reload.py --flag BIT 0|1`). The flag is kept only if the game is saved.
- One command does it: `world-terrain --form 2 --when "<condition>"` marks every block it edits to switch on the
  condition, once every check has passed, and does the same on disc 4's own ground. A recipe's `[[terrain]]` row
  carries it as `form = 2` and `when`.
- Needs the custom engine (patch s92). The 26 blocks the stock game already switches (Alexandria, Cleyra, the Water
  Shrine ...) follow their own story and are refused by the card.

### Fixed — the World tab's "Show in game" works again, and no longer needs a bench field
- In a development checkout, "Show in game" made the running game re-read the world map by walking through bench
  field 6603 and back. The world-map reset of 2026-11-08 removed that field, so since then the button either
  refused or depended on whatever another project had deployed in slot 6603.
- It now reloads the world where the game stands: the `~` menu's own "Reload overworld on state", onto the world
  state the game is on, reached through a new test-harness verb (`worldreload`, engine patch s170). There is no
  field visit, the story state is left as it was, and the party is then placed at the edit as before
  (`tools/world_reload.py`, `Session.world_reload`).
- The reload is confirmed by the world's tick counter restarting, not taken on trust. An engine without s170 is
  refused with a note to rebuild it, or to press the `~` menu's button by hand.

### Added — the script tools tell Memoria's second `.eb` container apart, and read it
- Memoria v2026.11.09 reads event scripts in a second container layout (header byte 2 = 3), which Hades
  Workshop 0.52 and later writes: 17-byte entry rows that also store an id, a player link and "append" bits,
  offsets counted from the end of the table, and "append files" that patch a field's script entry by entry.
  The kit used to take such a file for a stock one: a whole script read as having no entries, and the editors
  wrote into it without an error.
- The script reader the other tools are built on, every script editor, the logic map and `lint-eb` now
  **refuse** such a file by name instead of misreading it.
- `eb-src`, `eb-asm` and `disasm` **read** it. `eb-src` writes it as `.container 3 mode=M` with `id=`
  `link=` `append=` on each entry and says what the engine does with each row; `eb-asm` assembles that
  source back to the same bytes. `eb-asm --against` does not take such a donor.
- `eb-src` no longer carries header byte 2 as an opaque `.byte2 N`: it is the container version, and every
  stock script says 2. `.byte2 3` and above are refused; 0 and 1 (hand-built test fixtures) still pass through,
  with a note that the new engine would not load such a file.
- Checked offline only. No file in this layout was available, so the reading is held to the engine's own
  loader code, run outside the game. No such file has been loaded by the game. The kit still writes the stock
  layout.

### Added — the completion journal reads the counters Memoria v2026.11.09 gave scripts
- Three journal rows that were offline-only now have an in-game read and a line on the dashboard's Party page:
  **Battles** (`party.battles`, `Null.SBit[11]`), **Escapes** (`party.escapes`, `Null.SBit[12]`) and **Category
  kills** (`party.kills_by_category`, `B_CATEGORY_KILL_COUNT` summed over the eight enemy categories). On an
  engine older than Memoria v2026.11.09 the three lines show 0.
- Successful steals (`party.thefts`) and enemies defeated (`party.kills_total`) still have no in-game read. The
  reasons `journal rows` prints for them now say why on this engine: no script can read the steal count, and the
  category counts do not add up to the kill total (an enemy has none, one or several categories).
- `journal report` reads kills by category from a save written by the new engine, which stores them as one
  `kills_per_category` array in place of eight separate values. Older saves read as before.
- `journal lint` now checks every operator's result against the script engine's 26-bit limit where the result is
  produced, not only the final value, and allows the full 32-bit range for an expression that is a single
  variable read (the battle count is one).
- Proven in the game by the test harness on a bench: each of the three lines moved by the amount fixed
  beforehand across one escape and two won battles, and matched `journal report` on the save written
  afterwards. The owner has not looked at the page yet.

### Added — the script tools read Memoria v2026.11.09's new opcodes and functions
- `disasm`, `eb-src` / `eb-asm`, `lint-eb` and the battle-AI view now know the four script opcodes that release
  added: `SetDefaultFieldLight` (`0x11F`), `SetWalkpathLight` (`0x120`), `SetModelLight` (`0x121`) and
  `ChangeElementalAffinity` (`0x122`). Before, a script using one decoded as a no-operand opcode followed by
  garbage. Each operand is a 3-byte value or an expression; a negative one (`SetModelLight`'s -1 for "every
  model") prints unsigned (`16777215`) and assembles back to the same bytes.
- Three expression functions have names: `B_CATEGORY_KILL_COUNT`, `B_MODEL_KILL_COUNT` and
  `B_ABILITY_USE_COUNT` (one argument each). `flex(23,1)` .. `flex(25,1)` still assemble.
- The opcode-table generator derives Memoria's own opcodes from the engine's opcode enum and case bodies, so a
  new one is picked up by re-running it, and it stops on a shape it cannot read.
- Checked offline only: scripts written with the new opcodes and functions round-trip byte for byte, and the
  install's own scripts still do. No script using these has been run in the game.

### Added — `summon-view`: the props' look (the game's textures, colours, blends and fades, and the fold)
- The cast's props are now **textured** by default: each face wears the texture page, uv and colour the game
  drew it with most often, decoded from the capture's own VRAM, and Blender add-on **0.9.36**'s *Import Cast*
  rebuilds its material the way Memoria blends it (alpha-cut opaque, additive, subtractive). Faces the game
  never drew exactly, and faces that sample the effect's own render target, stay grey placeholders. A textured
  cast imports under Blender's **Raw** view with its images **Non-Color**: the game blends in gamma space.
  `--no-look` writes the grey props of before, byte for byte. The owner compared Bahamut, Phoenix and Ramuh
  with the game in Blender: "they look good".
- Each face's blend is the one Memoria **draws**, not always its packet's own: Memoria batches draws by page and
  palette, and a batch takes its first draw's blend (Shiva draws about a fifth of its semi-transparent packets
  at another strength). The kit ports that rule and the per-effect render settings from Memoria, so
  `summons/view/look.py` carries Memoria's MIT notice, which now ships as `LICENSES/Memoria.txt` (listed in the
  package's `license-files`); `models/fbx_validate.py`, already a port of Memoria's FBX reader, carries it too.
- Measured on the nine casts against the game's own packets (`studies/summon-viewing-export/view_gates.py g5`,
  each cast also imported and checked in Blender 5.1): page, palette and uv right on 99.8% or more of the
  face-draws the game drew exactly, the blend on 96.8% or more, every page image equal to the game's VRAM
  decode. What a viewer still shows differently is listed in each cast's `props` disclosures with its count:
  texels frozen at one frame (55% of the nine's textured face-draws drew other texels), each face's most-drawn
  look on every frame, gradients saturating after interpolation, minified textures mip-blurred, the cut-out edge
  of an opaque prop dithered (opaque props render Dithered so that they hide what is behind them).
- A textured cast is bigger (Ark 4.6 -> 7.7 MB) and slower to export (Bahamut about 16 s, Ark about 110 s).
- **The fade.** The game fades and flashes each prop draw by draw. The export now writes one factor per draw
  (the median of the drawn colour over the stored one) as change-only keys per prop object in the
  `.view.json` (`props.look.fade`: Bahamut 1,205 keys on 37 objects, Ark 3,111 on 167), and *Import Cast*
  keys them on each prop's object as `ff9_fade`, which its materials multiply in. With it the cast matches the
  game's drawn prop colours within one byte on 94% of Bahamut's face-draws (Phoenix 51%, Ark 73%, 86-100%
  elsewhere; each cast's `props` disclosures give its own figure). A plain glTF viewer shows the unfaded
  colour.
  *Import Cast* tags each faded object for Blender's dependency graph, so the viewport (Material Preview,
  Rendered) shows the fade as an F12 render does; untagged, the viewport read the factor as 0 and drew
  the props black.
- The look line after an export now names the fade's keys.
- **The fold.** The game culls a four-cornered prop face on its first triangle and then draws the second whatever
  way it faces, so where a face folds on screen a viewer that culls each triangle showed half a face the game did not
  draw, or hid half of one it did. Now such a face's second triangle is written two-sided on a shape key of its own
  (`fold_q<face>`), collapsed on the frames the game did not draw the face: 470 faces on `ef251`'s prop meshes,
  330 on Ark's, 7-33 on five other casts. A prop whose mesh also morphs keeps the old per-triangle culling (none
  on the nine), as do the frames the game drew while the face's first triangle is turned away (1,390 on `ef251`,
  263 on Ark); each cast's disclosures count them. The look line names the fold's shape keys.
- **Shadows off.** Add-on **0.9.37**'s *Import Cast* turns EEVEE's shadows off for a textured cast, and its report
  line says so. EEVEE reserves shadow pages over the whole bounding box of every blended prop, so a textured
  cast filled the shadow pool ("Shadow buffer full" in the viewport, the frame rate falling around Bahamut's beam
  and through Madeen); the game draws no shadows. A cancelled import puts the setting back; every other cast
  (no look, or all-grey props) leaves it alone.
- Add-on 0.9.35 refuses a textured cast with "re-export the cast": update the add-on instead.

### Added — `summon-view`: the effect's props join the cast
- The cast `.glb` now carries the summon's **props**, the other models its effect draws (Bahamut's rings,
  Shiva's shards), each placed with the matrix the plugin drew it with, on the frames it drew it. In
  Blender they hang under `ff9_cast_props`, one object per prop track (`ff9_prop_<geom>_<k>`), scaled to 0
  on the frames it is not drawn. On the nine casts measured, 74-100% of the prop draws that emitted
  polygons are identified (Bahamut 98%, Ark 91%), and 98.5% or more of the faces a viewer shows land on
  the game's own pixels within 1 px (`studies/summon-viewing-export/view_gates.py g5`; each of the nine
  imported and checked in Blender 5.1).
- They are grey placeholders until the textures rung: faces the plugin culls single-sided, the rest
  double-sided. Shiva's shards are shape keys. A mirrored draw gets an object of its own, wound the other
  way, so it shows the faces the game draws. A surface built from two faces back to back is written on
  copies of its corners, so Blender's import keeps both sides.
- `make` and `capture` now record the props and `export` writes them; `--no-props` leaves them out on all
  three. The Workspace's **Export cast** runs `make`, so it records them too, and a capture made without
  them is captured again on the next `make`. They cost size and time: Ark, the longest cast, captures to
  32.6 MB in about 25 s and exports in 40-60 s (10 s without props).
- After an export the command prints one props line. The `.view.json` gains a `props` block: what each
  prop object holds, how the draws were placed, and plain disclosures of what this cast lacks.
- In a viewer that hides back faces, a culled four-cornered face folded along its diagonal, or seen
  edge-on, can show its second triangle where the game drew nothing (Odin: 75 faces). It is disclosed;
  no single mesh can follow the plugin's per-face decision.
- A prop the effect draws on several bones (none of the nine) imports as an armature with its mesh, on the
  plain winding even where a bone is mirrored; it keeps a scale of 1 while the animation is not playing,
  since Blender's importer cannot build an armature at scale 0 (proven on synthetic casts only).
- Blender add-on **0.9.35**: *Import Cast* checks the new `props` block; the props themselves need no add-on
  code, Blender's own glTF import brings them in.

### Fixed — a landmark's building on an island you made
- **A building on a minted island was refused.** `world-landmark --building` (and the landmark card's
  **Building…**) stopped with *OBJ geometry escapes block …'s frame* on any block a kit island stands on,
  whatever the model. The island's hidden placeholder was being kept under the building and tripped the
  check. It is no longer kept.
- **The building is judged before anything is written.** A building that could not be placed was refused only
  after the entrance itself had been written, and a dry run never checked it: the card's Check said *Ready*
  and **Place it** then failed, leaving an entrance with no building. The check now runs first, in the dry
  run too, so nothing is written when it fails.

### Fixed — World tab: Promote no longer says disc 4 was left out of a reshape
- Promoting a reshape, a sink or a coast change over ground that differs between the discs printed
  *NOT MIRRORED … re-run the edit with --disc 4*, though disc 4 had the edit: the draft held disc 4's own
  files and Promote wrote them. Promote now leaves such a step's disc 4 to the draft and says so. No file
  it wrote was wrong.

### Fixed — the kit works on Memoria v2026.11.09
Memoria's November 2026 release changed the shape of ten of the data tables it installs, and the meaning of seven
`BattlePatch.txt` fields. On that release the kit read the tables wrongly and wrote values the game read as
something else. Both are fixed; an install on an older Memoria, or on the Dream World IX engine bundle, behaves
exactly as before.

- **Enemy elements and categories in `BattlePatch.txt`.** `weak` / `absorb` / `half` / `null` / `bonus_element` on an
  enemy, `element` on an attack and an enemy's `category` are now written the way the installed engine parses them.
  The newer engine reads these as a list of names, and read the kit's old number as something else: `weak =
  ["Fire", "Ice"]` made an enemy weak to Earth. The kit asks the install's own engine which form it wants; set
  `FF9MAPKIT_BATTLEPATCH=mask` or `=list` to choose yourself, for example when you build for someone else's game.
- **One thing the newer engine cannot be told.** It has no way to write "no elements at all" in `BattlePatch.txt`,
  so `weak = []` is now a build error there instead of silently becoming a Fire weakness. Leave the field out, or
  fork the scene and clear it in the `[scene]` tuner.
- **Items, equipment, weapons, abilities and characters.** `[[item]]`, `[[weapon]]`, equipment bonuses, item
  effects, `[[battle_action]]` and `[[character]]` read the renamed columns again and write element and status
  cells in the form the installed table uses. Before, most of these either stopped with "this install's CSV has no
  ... column" or skipped the field with a warning.
- **The item catalog.** The Info Hub and `items-inspect` showed the wrong characters as able to equip almost every
  item on the newer release, because one new column name has no data behind it. Fixed.

### Fixed — Workspace: a job whose program cannot start no longer leaves every tab busy
- When a job's program could not even start (missing, not executable, or an interpreter that vanished
  under a running Workspace), the job never ended. *Working…*, the Stop button and every tab's busy
  state stayed up until a restart. It now ends like any failed job: the reason (*Could not start …*)
  in the Output panel and on the verdict, and the next job free to run.

### Added — draw your own island, and a front door for enterable places
- **Draw an island's coast.** `world-island --sketch "X,Z X,Z ..."` mints the shape you lay down (a crescent, a
  bar, an L) instead of a rolled blob. The corners are only the massing: the coast between them gets the same
  undulation and ripple a rolled island has, and every gate judges it the same way. In the World tab, **Edit the
  map → Add an island** has a shape picker: choose **Draw the coast** and click the corners on the map; the ghost
  is the coast the island will have. A drawn island is a recipe row like any other step.
- **`world-landmark`: one command for an enterable place.** `--at WX,WZ --enters FIELD --name "Waystation"` places
  a town, tower or cave mouth. A custom field gets the game's own nameplate on the next free case; a stock place
  rides the game's own entrance; a field no loaded folder registers is refused before anything is written.
  `--building tower.obj` seats a model and blocks its footprint. `--list` shows what a folder holds.
  `world-entrance` stays for everything else.
- **Placement flags read either spelling.** `--center 96,-160` and `--center 96 -160` both work on `world-island`,
  `world-hill`, `world-forest`, `world-mountain`, `world-terrain`, `world-sink` and `world-prefab`, and `--at` names
  a world point on all of them.

### Added — landmarks: remove them, and place them from the World tab
- **`world-landmark --remove`** takes an enterable place back out, named by `--at` (a point in its cell) or
  `--name`: its trigger out of every world script, the event bits off its tiles, its name out of the table, so the
  nameplate case is free for the next place. `--dry-run` says what it would undo. A block that also carries a
  building needs `--keep-building`: the entrance goes and the building stays as scenery.
- **Edit the map → Add a landmark.** Click the ground, pick the field the place enters, name it, and pick a
  building if you have one. The card shows the plan in one line and **Place it** asks before writing, because a
  landmark goes into the mod folder itself rather than a draft. Clicking a cell that already holds a landmark offers
  **Remove it**.

### Added — reshape the ground from the World tab
- **Edit the map → Reshape the ground.** Click any land, stock continents included, and raise it, lower it or
  level it under a disc: pick the operation, the radius, the amount and how the edge fades. Level starts at the
  height of the ground you clicked. The check says how many of the ground's corners move and how many are held where
  the land meets water, a beach, a river or a building; a refused edit says why in plain words ("it would leave a
  wall the party cannot climb back up") and marks the spot. Accept writes it into the draft, on both discs, as one
  recipe step that undoes, replays and reopens like any other.
- **`world-terrain --report-json`** writes the reshape's verdict as data, and a `[[terrain]]` row in a `world-fuse`
  recipe runs the same reshape.

### Fixed — new islands are refused far less often
- **Four causes of "landmass NOT CLEAN" are gone.** A stock meadow patch that does not fill its own outline left a
  hole in the grass wherever it landed; a patch laid against the cliff lip could leave a hairline gap; two grass
  triangles meeting along a grid line at a crowded tip could leave another; and islands of radius 45 to 60 could
  fail on a check that only planned the layout. Over 150 random islands the refusals fell
  from 23 to about 10, and every island that built before builds the same bytes now. Minting is also about five
  times faster.
- **A refused island says why.** "The cliff wall stands too steep in 1 place. Roll another --seed" replaces a
  printed report dictionary. The island card shows the reason as soon as you place the shape, marks the spot, and
  **New shape** only rolls shapes that pass.
- **`--help` no longer crashes on a console that is not UTF-8** (`world-entrance --help` printed a traceback when
  piped on Windows).

### Added — Workspace: view a stock summon's cast in Blender from the Summons tab
- Pick an effect on the **Summons** tab and its new **View in Blender** card runs
  `ff9mapkit summon-view make --ef N` for you. The CLI's own report streams into the Output panel, and it
  shares the one-job-at-a-time rule with the reskin buttons. **Open folder** shows the cast in Explorer,
  and **Choose folder…** writes it somewhere else (`--out`; the kit still refuses the repo, a mod folder
  and the install). **Default folder** goes back to the per-user folder. Then, in Blender: *Summon Cast >
  Import Cast*.
- Stop in the Output panel ends the export, and the effect host with it. A new Windows test kills a
  stand-in CLI the way Stop does and watches its effect host die.
- The capture needs Windows x64 and your game's own effect plugin. Elsewhere the card is greyed out and
  says why.
- The card is there for every effect, including those with no palette rows. Building or showing the tab
  still reads nothing: the cast's folder is worked out when you pick an effect, and only looked at when
  you press Open folder.

### Added — `summon-view`: the summoned creature joins the cast
- The cast `.glb` now carries the **creature**: textured, skinned, and on every frame where the plugin
  drew it — its own bone matrices, not its motion clips replayed. Its vertices sit within 0.12% of its
  size of the plugin's, on Bahamut, Leviathan, Ramuh, Shiva, Madeen and Ark; the faces the plugin drew
  land on its pixels within 2 px on 98% or more of them (within 1 px on 99% for Bahamut and Ark; near
  the camera the game's integer arithmetic rounds by 2-3 px) (`studies/summon-viewing-export/view_gates.py g3`).
- It shows only on the frames the plugin drew it. The armature object is the creature's flight: scale 0
  while it is not drawn, negative where the plugin draws it mirrored (Bahamut 153-177). Faces are
  single-sided, as drawn.
- Parts a summon hides on some frames (Ramuh) are listed in the `.view.json` on the frames the game hides
  them (the plugin applies a hide one tick after it is set), and Blender add-on **0.9.34**'s *Import
  Cast* keys them hidden.
- Captures carry the creature and the container they played, so an export needs nothing else;
  captures made before this re-capture on the next `summon-view make`. Export a camera-only capture and
  the `.view.json` says so.
- The cast's left-right handedness is confirmed against the game. The owner picked each export render
  out from its mirror, blind, against in-game stills of the same moments. A blind agent panel with
  mirrored-control rows agreed unanimously.
- Not yet: the effect props, particles, the battle background and the party. The colours still wait on
  an owner check against the game.

### Added — `summon-view`: watch a stock summon's cast in Blender through the game's own camera
- `ff9mapkit summon-view make --ef 227` plays the summon through **your own** effect plugin (Windows
  x64, the install), saves what it emitted as a local `.ff9cast` capture, and writes `_cast.glb` +
  `_cast.view.json` to a per-user folder. `capture` and `export` run the halves apart; exporting a
  capture runs on any OS. View only and local only (refused inside the repo, a mod folder or the install).
- This first rung carries the **camera**: one key per game frame, with its zoom, in a correctly handed
  frame (not the mirror `summon-export` writes). Within 0.2 px of the plugin's own projection, about 1 px
  of the integer pixels the game draws. The creature's flight, the set, particles and moving textures
  follow (`studies/summon-viewing-export/PLAN.md`).
- Blender add-on **0.9.33**: a **Summon Cast** box with *Import Cast* (sets 15 fps, the frame range and
  320x240 from the sidecar before importing, then looks through the cast camera; restores the scene if
  the import fails) and *Cast Command* (copies the command to run). A plain glTF import of the same file
  plays at 24 fps and stops at frame 250. The add-on manifest now passes Blender's extension validator
  (its file-permission text was over the 64-character limit) and declares its clipboard use.
- The capture checks itself: the 13 camera floats the plugin hands the engine each frame must be the
  next frame's view matrix and zoom (561 of 561 on Bahamut), or the capture is refused.

### Added — the headless effect host, inside the kit (no command yet)
- `ff9mapkit/sfxhost/` plays a stock summon's effect container through **your own**
  `FF9SpecialEffectPlugin.dll`, outside the game, and records what it emits: the primitives, the
  camera, the summon slot. It is the player behind the planned `summon-view` cast export (rung R1 of
  `studies/summon-viewing-export/PLAN.md`). Windows x64 only, and only on a plugin build the kit has
  measured (`ff9mapkit/sfxplugin.py`).
- It is the study's calibrated host carried into the kit, not a rewrite, and it is held to it: over
  all 372 stock effect containers the two give identical results (`studies/custom-summons/headless/
  kit_host_parity.py`), and at random-generator rolls 1-3 its output matches the study renderer's.
- The plugin is copied from your install into a per-user cache outside any git tree, re-hashed on
  every run, and loaded in a throw-away child process that dies with its parent (a Windows job).
  Refused with a reason: not Windows, a 32-bit or non-x64 Python, an unmeasured plugin build, a missing
  C runtime, a cache folder inside a git checkout. Before reading the plugin's memory, the host checks
  the loaded image is the build its hash names; a run the host itself declines is reported as
  `refused`, never as a plugin crash.
- Provenance: a new section in `docs/PROVENANCE.md` (what is read, the only two writes, where output
  goes); the provenance tripwire now also refuses committed `.dll`, `.ff9cast` and `ef###.bytes` files.

### Fixed — `summon-export`: textured summon creatures split every quad the wrong way
- The default (textured) export triangulated each four-cornered face as `(0,1,2) + (0,2,3)`. Summon
  quads are Z-ordered (v0 v1 over v2 v3), so that split is a bowtie: one half of the face drawn twice,
  a wedge left out, the two halves facing opposite ways. Every textured quad of every exported
  creature was affected (Bahamut 83 of 83, Ramuh 578 of 578). The untextured path was fixed in July;
  the textured one was missed. Both now share one helper (`summons.build._quad_fan`), and re-exported
  creatures have whole faces. Measured on six real creatures (`studies/summon-viewing-export/view_gates.py
  g0`): every quad's two triangles now wind the same way in texture space (the 3 of 1,646 quads whose
  texture corners are flat have no winding to score), and the old split fails the same check on every
  quad. Re-export anything you exported before to get the fixed mesh.
- Untextured exports and `summon-rig-ref` are byte-for-byte unchanged (pinned by tests), so a rig you
  skinned against stays valid.

### Changed — groundwork for viewing a whole summon cast in Blender (no new command yet)
- **Found: a `summon-export` creature is a left-right mirror of the game** (measured offline against the
  effect engine's own output; not yet confirmed with an in-game screenshot). The effect engine's world is
  right-handed; the kit's glTF conversion negates one axis, which Memoria's source shows is right for
  field and battle models but mirrors a summon. `summon-export`, `summon-rig-ref` and `summon-import`
  keep that frame (the transplant round trip depends on it). The coming viewing export writes a
  correctly handed frame instead (`summons/view/frame.py`: `(x,y,z) -> (x,-y,-z)`, which also turns the
  creature's faces outward) and marks its files view-only in places a Blender re-export keeps (node and
  scene extras, mesh names). The kit's glTF importers refuse a marked file, including one re-exported
  from Blender with either setting of "Custom Properties".
- `models.gltf.build_model_gltf`: the glTF builder without the write, split out of `emit_model_gltf`
  (whose output is byte-identical). `summons/view/gte.py`: the effect engine's integer projection, the
  reference the viewing export's checks score against.
- Plan: `studies/summon-viewing-export/PLAN.md` (rung R0 of R0-R9).

### Added — `summon-retime`: make one phase of a stock summon's cinematic longer or shorter
The lever the author's pass could not find (`studies/custom-summons/tier-w/AUTHOR-PASS.md`, finding 1).
- **A third in-place verb, on the same ladder as `summon-reskin` and `summon-rescore`:** `clocks`
  (read), `scaffold`, `plan`, `build`, `verify`, `deploy`, `revert`. A retime moves four clocks in one
  build: the effect program's phase threshold and the reciprocals that scale its ramps, one `WAIT` of
  the sequence, the camera's frame words, and one `Wait:` line of the install's text `Sequence.seq`.
  The container and the text ship as two overrides under one ledger and one revert script.
- **A spec names a phase and a length; every site is derived.** `[retime] machine`, `state`, `ticks`.
  `scaffold` writes the guards and builds zero changed bytes as written. No offset is typed by hand.
- **It is a narrow lever, and `clocks` says so per phase.** Of the 372 stock effects 12 have a program
  the kit can read as a state machine, with 88 phase boundaries between them. Three phases pass every
  check made on the bytes. Each of the other 85 is refused with its reason.
- **The kit rebuilds the one retime that was cast.** Bahamut's entrance at +48, cast in game on
  2026-07-26 from a hand-derived build, comes out byte for byte from a four-line spec (container
  sha256 `692ec8cb…`, same text override).
- **And a kit-built retime was cast.** Bahamut's entrance shortened by 12 ticks: the camera and the
  creature matched the engine's prediction frame for frame, and the owner judged it good in motion.
- **A byte-level pass is not taken as proof.** Run on the game's own effect engine outside the game,
  one of the three phases (Bahamut `c0` state 2) passes every gate and still breaks: the creature
  keeps moving for the added ticks and stays 384 units per tick off its path until the next program
  takes over. The kit therefore carries a record of what the engine did with each phase, as the
  lengths run and a rule for the rest (`retime.ENGINE_RECORD`), and refuses a length the record does
  not call clean unless the spec says `acknowledge_engine_record = true`. Bahamut's entrance is clean
  at every length run (18, from -18 to +96). Ark's `c3` state 4 is clean only at a multiple of 8
  ticks: an emitter firing every 8 frames is otherwise out of step for 73 frames, by one primitive.
  That rule was predicted from five runs and held at four more.
- **The kit can now read a summon's effect program.** New modules `summons/mips.py`, `mips_annot.py`,
  `phases.py` and `retime_program.py`, carried unchanged from the study by dependency closure and held
  to it over every stock effect (`studies/custom-summons/tier-w/retime_kit_parity.py`, 4 of 4).
- **`summon-rescore`'s duration refusal names the new verb,** and says what an author reaching for a
  duration needs to hear: a retime moves a phase's end and the keyframes after it, and it does not
  change a duration either.
- Not built: an orthogonality rebuilder for a retime inside `summon-reskin`'s gate (a retime rides on
  a recolour through `--from`), and any way to cut inside a sequence `WAIT`, which is what stops most
  of the phases whose program the kit can retune.

### Added — the Workspace's Summons tab: look inside a stock summon, and recolour it
A new tab beside Sounds on the Assets rail (`workspace/summonsdoc.py`, Qt-free half
`workspace/summonscan.py`).
- **Browse.** The list is every named battle effect, the summons first. Picking one reads its container
  out of your install on a worker and shows, decoded in memory: the texture pages `summon-reskin
  export-art` can decode, the palette rows `summon-reskin scaffold` declares (as swatches, with the
  measurements the scaffold prints), and the camera shots `summon-rescore read` lists, with each shot's
  focal distance and durations. No decoded page, swatch or thumbnail is written anywhere.
- **Recolour.** Each palette row has the knobs a `[[reskin.target]]` row has (in the build, hue as a
  rotation or an absolute hue, saturation, value, the two acknowledgements, a note). Moving one rebuilds
  the spec in memory through the kit's own builder and redraws the pages from the container that build
  returned, a few hundredths of a second per move against 4 to 10 seconds for a fresh command.
- **Save** writes an ordinary `ef###_reskin.toml`. The tab builds from the exact text it saves, so the
  `reskin sha256` it shows is the one `summon-reskin plan` prints for the file. Save will not replace a
  spec this session did not open or write, and Open refuses one that carries tables the tab does not edit.
- **Plan / Build / Verify / Deploy / Revert** run `ff9mapkit summon-reskin` on the saved spec through the
  Output panel. Deploy rehearses (`--dry-run`) unless you untick it. The tab adds no gate and bypasses
  none: a refusal is shown as the kit worded it.

### Fixed — `summon-reskin` / `summon-rescore`: a revert acts only on the file its own deploy wrote
Found casting tutorial 14's own example and deploying it over a live reskin
(`studies/custom-summons/tier-w/AUTHOR-PASS.md`, section 13).
- **Two deploys of one container no longer undo each other out of order.** A camera edit composed over a
  reskin that is already live makes two deploys of one file, each with its own revert. Run first, the reskin's
  revert deleted the composed container, a file it never wrote; the camera's revert then put the reskin back
  and left it live with both scripts spent. And a revert run a second time, after everything was unwound,
  copied its backup back into the mod folder. A deploy now records the sha256 it wrote and its revert reads the
  live file first: its own file it restores or deletes as before; a file that is already what was there before
  the deploy prints `already reverted` and exits 0; anything else prints `NOT REVERTED`, is left as it stands,
  and the script exits 1. Run by hand with `--force`, the revert script behaves as it did. A deploy made by an
  earlier version carries no hash, and its revert is unchanged. In the right order nothing changes: the file
  goes composed, reskin-only, gone.
- **A failed luminance gate names every row under its floor.** It printed the three lowest rows, failing or
  not, with no floor and no way on. It now states the floor (0.90), names every row under it and none over it,
  and says to bring the hue back toward the row's own or leave the row at identity.
- **THE RECOLOURED-PALETTE REFUSAL no longer says art that does not exist "was rendered against the STOCK
  row".** On the first pass of the paint lane's two-step the paint file has not been made yet; the refusal
  says so, where it looked, and that `build --clut-only` then `export-art --from` makes it.
- **Tutorial 14 builds the container that was cast.** Its prose gave Phoenix's hues and no saturation, and
  following it built a different reskin. It now carries the key row by row, says which rows cannot hold a cold
  key and how `plan` shows that, and quotes the hash each step prints. A study test follows the tutorial on a
  fresh scaffold and holds it to those hashes.

### Added — `summon-reskin`: four shortcuts for one whole edit of one summon
The leftovers of `studies/custom-summons/tier-w/AUTHOR-PASS.md`, section 6. None changes what a spec builds.
- **`build --clut-only` — the recolour alone, from the spec as it stands.** A paint row on a palette the same
  spec recolours has to be painted on art exported from the recolour alone. That used to need a second copy of
  the spec with every texel row switched off. `summon-reskin plan / build / verify <spec> --clut-only` builds
  the spec's `[[reskin.target]]` rows and none of its texel rows, stages under its own `<stage>/clut-only` (it
  never replaces the full build) and prints the `export-art --from` line to run next. It refuses on `deploy`,
  `revert`, `scaffold` and `export-art`, and on a spec with no `[[reskin.target]]`.
- **`export-art --spec <file>` — one spec, not two.** `scaffold` wrote one `[reskin]` file and `export-art`
  another, and the texel rows were copied across by hand with every `source` re-based. `--spec` appends the
  export's rows to the spec you already have. Nothing in the file is rewritten; every appended row is
  `enabled = false`, so the spec builds what it built before; each `source` is written relative to the spec.
  `--ef` may be left out. It refuses, before writing anything, a spec for another effect, a spec pinned to
  another container, a non-default `--readership`, and a spec that already has those rows.
- **`--brief` — the short report.** On `plan`, `build`, `verify` and `deploy` it prints the rows that are on
  and the self-check: its count, every gate that failed or was skipped, and the totals. A failing gate is
  printed whole; a note or hazard is cut to one line; passing gates are counted. On the Ramuh (ef186) spec of
  the author pass the report goes from 264 lines to 67. The default report is unchanged, byte for byte.
- **The scaffold writes `# hue_to = <mean hue>` under every `hue_rotate = 0.0`.** The scaffold recommends
  `hue_to`, and adding it refused until the other line was deleted. The commented line is the absolute form at
  the row's own mean hue: switched on in place of `hue_rotate`, it changes nothing until the number moves.
- **Held to every stock effect, not only a test fixture**
  (`studies/custom-summons/tier-w/scaffold_corpus_check.py`, over all 372). Of those, 369 have a recolour
  scaffold: each parses, carries only known keys and builds zero changed bytes, as emitted and again with every
  `hue_to` switched on (3,188 palette rows). The other three hold no palette and the scaffold refuses them by
  name. `export-art --spec` appends 351 rows over 81 effects, each appended spec building zero changed bytes;
  288 effects have no page this lane repaints, `export-art` refuses them by name and the spec is left as it
  was.
- **Not done:** printing each law once in the *default* report. That moves lines other tools and tests match
  on; `--brief` does it for the short report only.

### Fixed — `summon-reskin` / `summon-rescore`: five report and guard faults from the same edit
- **The paint lane refused art that was the right painting.** A paint file is a render of two things: the
  page's index bytes and the palette row it is read through. The art guard asked for the whole container the
  export read to be stock or the recolour alone, so art exported from a build with another texel row on
  refused as ART DRIFT, and its advice led back to the refusal before it. `export-art` now records the sha256
  of the row beside the page's own (`clut_sha256` in `art.manifest.json`), and a **paint** row whose two hashes
  are the bytes the build quantizes against is accepted, with the art-guard line saying so and naming the
  container. Still refused, each tested: art rendered through a different row (stock colours on a recoloured
  palette), a page whose indices moved, a manifest written before `clut_sha256` existed, and any indexed-lane
  art from a container that is not stock. Art exported before this change keeps the old rule.
- **`[ok]` on a gate that did not run.** The self-check printed `[ok]` over a detail line that said SKIPPED and
  UNPROVEN, and counted it in "18/18 gates". A skipped gate now prints `[--]` and the header counts the gates
  that ran: `SELF-CHECK  (17/17 gates, 1 skipped)`. Printing only: a skipped gate is still `ok` in the data, and
  a named sibling that is missing still fails.
- **"unsampled" for texels a scroll blit puts on screen.** A texel no model samples was reported "unsampled".
  Inside a scroll blit's source band that reads wrongly: the blit copies it into the band the screen samples.
  On a cell with a source band the row now reads `live 0, blit-fed 9210, unsampled 0`, and the staged manifest
  carries `blit_fed`. Rows on every other cell are unchanged.
- **A spec with both tables staged no preview of its recolour.** `build` staged the repainted pages' previews
  only; a recoloured palette with no texel row had a before/after nowhere but `plan --previews`. Both sets are
  staged now, in one manifest, and `verify` counts them. `--no-previews` still stages none.
- **"stock sha256" on bytes that were not stock.** With `--from`, all three levers and `export-art` labelled
  the supplied file's hash "stock". They now say "source" and "source sha256" for bytes a caller supplied, and
  keep "stock" for bytes read from the install.

### Added — `summon-rescore`: a camera edit and a reskin in one container, with no hash to pin
- **What it is.** Two lines in the camera spec, `[rescore.orthogonality] reskin = "<the reskin's spec>"` and
  `compose = true`. `summon-rescore plan / build / verify / deploy` then rebuild that reskin from stock, in
  memory, and splice the camera edit onto it. One container carries the recolour, the repaint and the camera
  edit; one `revert` undoes it. `summon-rescore scaffold` writes the two lines as a comment.
- **Why.** `summon-reskin` and `summon-rescore` each build from stock and deploy to the same file. The only
  way to ship both was to build the camera spec `--from` the reskin's staged container, with the camera spec's
  `expect_sha256` set by hand to that build's hash, and set again after every reskin rebuild. With `compose`
  the camera spec stays pinned to stock.
- **The same keys as the texel lane.** Naming the reskin without `compose = true` is a proof only: the build is
  the camera edit on stock, and the report says the two edits are disjoint. The two specs may name each other.
- **It refuses, by name,** when the named reskin is missing, is for another effect, does not build (its own
  refusal is quoted), fails its own self-check, or changes a byte inside a camera block; when `compose` is not
  a boolean; and when `compose = true` names no reskin. A composing spec handed a staged reskin through `--from`
  refuses too, and says to hand it the stock container.
- **The hand-pinned route still works** and builds the same bytes; it is the fallback where the reskin cannot
  be rebuilt. The refusal on a `--from` file now names both routes, the one with no pin first.
- **Checked on real bytes.** The Ramuh (ef186) specs of `studies/custom-summons/tier-w/AUTHOR-PASS.md` build
  `00d82c089d7a…` by both routes, the container that was cast on 2026-11-29
  (`studies/custom-summons/tier-w/author_pass_gates.py`). The composed route was not cast again.
- **For toolkit developers.** `repaint.build_spec` / `repaint.SpecBuild` is the one implementation of "what a
  `[reskin]` spec builds", used by the `summon-reskin` CLI and by the camera lane's compose.
  `rescore.build_patched(..., compose=)`; `Build.stock / composed / base_label / base_changed / orth`. A
  rebuilder in `reskin.ORTH_REBUILDERS` that sets `takes_stock = True` is handed the stock container the build
  read, so the reskin lane's `rescore = "…"` gate now works on `--from` bytes and never re-reads the install.

### Fixed — `summon-reskin` / `summon-rescore`: what one whole edit of one summon ran into
Found by making one edit of Ramuh (ef186) with every lever, starting from the docs
(`studies/custom-summons/tier-w/AUTHOR-PASS.md`).
- **A recolour and a camera edit in one container: the docs said they "can ship" together and did not say
  how.** Naming the sibling under `[reskin.orthogonality]` proves the two edits are disjoint; it does not build
  them into one container, and each verb deploys to the same file. `SUMMONS.md` and tutorial 14 now give the
  route: build the camera edit `--from` the reskin's staged container, with the camera spec's `expect_sha256`
  set to that build's hash.
- **The drift refusal on a `--from` file** said "in this install" and "the install changed". It now says the
  bytes were supplied, prints the hash to pin, and names the route above. On a recolour or repaint spec it also
  no longer says "this rescore" and "re-derive the shot indices".
- **`export-art`'s scaffold asked for a spill key the build never asks for.** A reader the displacement moves
  whole into the next column crosses no page, but its row said "SPILLS IN: its own column is" (followed by the
  cell's own column), told the author to add a row for every cell and wrote `acknowledge_spill = false`. The
  row now says the reader arrives whole and from which column; rows that do owe the key are unchanged.
- **The indexed PNG marked one transparent entry.** A scenery row can hold dozens of transparent entries; all
  but the first opened in a palette editor as opaque black. Every one is marked now. Indices are untouched, so
  the round trip is byte for byte what it was, and art exported earlier still builds.
- **"TOTAL 0 bytes" on a build that had recoloured a palette.** With every texel row off, a spec carrying both
  tables ended its report with the texel lever's own count and nothing else. A composed build now adds how
  many bytes differ from stock in all (`changed_bytes_from_stock` in the staged manifest).
- **A `duration` key's refusal** ended "(the retime lane owns timing)". It now says that no kit verb retimes a
  stock summon and where the one retime that exists is recorded. `summon-rescore scaffold` says why a shot has
  no phases instead of "none supplied".
- **Docs.** `scaffold` rows are written live at identity, not `enabled = false` (only a row a gate would
  refuse is off); `summon-rescore scaffold` prints no reframe budget; `export-art` lists scenery cells and
  refusals in its scaffold file, not in its printed report.

### Fixed — summons: a deploy could overwrite one of its own backups, and a revert then restored the wrong file
- **What was wrong.** Every summon deploy backs a file up before replacing it, under the file's name plus a
  one-second timestamp. Two files with one name therefore shared one backup. A `[[summon]]` with a short cast
  writes `PlayerSequence.seq` into two effect folders, so on a redeploy the second backup replaced the first and
  the revert put the short cast's old sequence into the full cast's folder. The same name was also reached by
  two deploys of one effect inside a second (`summon-reskin`, `summon-rescore`), where the original bytes were
  then gone from the backups.
- **What it does now.** A backup is never written over another one: a second backup of the same name gets a
  `.2` (then `.3`) suffix. Each revert script already records the exact backup it restores from, so nothing else
  changes.
- **Backups made before this fix** are as they were. If you redeployed a summon with a short cast and then
  reverted, check the full cast's `PlayerSequence.seq`, or redeploy.
- **For toolkit developers.** `fsutil.backup_copy` (exclusive create, so two processes cannot share a name
  either); used by `summons.ledger.Ledger` and by `summons.deploy._Ledger`.

### Fixed — `summon-reskin` / `summon-rescore`: a rehearsal could replace the script that undoes a live deploy
- **What was wrong.** `deploy --dry-run` staged into the same folder as a real deploy and rewrote that folder's
  revert script and build manifest, pointed at its own local mirror. After "deploy, then rehearse a variant", a
  plain `revert` deleted the mirror, reported the revert complete, and left the override live in the mod folder
  with nothing on disk that could undo it. On `summon-rescore`, a plain `build` after a deploy did the same.
- **What it does now.** A dry run gets its own staging folder, `<staging root>/dry-run`, and everything it writes
  lands there: the mirror (`mod/`), the revert script, the manifest, the previews and the backups. It prints that
  folder and the command that rehearses the revert (`revert <spec> --out <staging root>/dry-run`).
  `summon-rescore build` writes its staged tree's revert as `revert_summon_camera_staged_<ef>.py`, a name
  `revert` never reads.
- **What changes for you.** `revert` after only a dry run (or, on `summon-rescore`, only a build) now says there
  is nothing to revert, and names the rehearsal if one is staged, instead of deleting a local mirror. The mirror
  moved from `<staging root>/dry-run-mod` to `<staging root>/dry-run/mod`.
- **A staging folder from before this fix** may still hold a revert script a dry run wrote. If you rehearsed in
  the folder of a deploy that is still live, open that script and check the `mod_root` it records before
  trusting it.
- **For toolkit developers.** `cli._summon_edit_dry_run_root`; `rescore.stage(..., revert_prefix=)` with
  `rescore.DEPLOY_REVERT_PREFIX` and `rescore.STAGED_REVERT_PREFIX`.

### Fixed — `summon-reskin export-art`: "0 page(s) exported" on a container that has no creature
- **What was wrong.** The first line of the output counted creature pages only. An effect with no creature
  package (Odin's short cast, the Tent) printed `0 page(s) exported` while writing every scenery cell, and the
  output said nothing else about them. The files, the manifest and the scaffold were right all along.
- **What it prints now.** The count is what was written, split by kind: `N page(s) exported (C creature, S
  scenery cell(s))`. A `scenery` line follows with how many cells were exported and how many were refused, and
  names the scaffold file where each row and each refusal is listed.

### Fixed — `summon-reskin export-art`: the scaffold left out a reader's entry and two keys a row owes
- **The reader line names the entry.** A multi-part effect model is several readers of one GEOM, each its own
  picture on its own page. The scaffold's `# reader GEOM 0x...` line, and the list of page-crossing pictures at
  its foot, now say `GEOM 0x... entry N` for those; a single-part reader's line is unchanged.
- **The two "name them all" keys are written on the rows that owe them.** A row whose picture crosses a page
  boundary now carries `acknowledge_spill = false`, and a row of a cell several writers upload carries
  `acknowledge_cotransform = false`. Before, the scaffold only described the obligation in a comment and the
  build's refusal was the first place the key appeared. No other row gains a key, and a scaffold still builds
  zero changed bytes as emitted.

### Fixed — `summon-reskin`: one palette read as private on a binding nothing draws through (ef130)
- **What was wrong.** ef130's palette `pal.s0.x112_y244.e16` read `DERIVED PRIVATE: exactly one GEOM model binds
  this cell`. The binding it rested on is the seventh entry of a seven-entry record, and the game's effect code
  keeps six entries per model: faces that ask for the seventh are drawn with none of the record's entries. Nothing
  the effect draws reads that palette, so recolouring it would have changed nothing on screen, with no error.
- **What it reads now.** `SHARED-UNKNOWN`, with the entry named in the reason (`NAMED WITHOUT BEING BOUND: record
  0x29cf8 entry 6`). A spec that enables that palette now needs `acknowledge_shared = true`.
- **How far it reaches.** An entry at index 6 or above is no longer a binding anywhere in the kit. The game has
  one such entry. One palette verdict moved in 372 effects; no texel page moved at any reading.
- **For toolkit developers.** `reskin.SO_TABLE_ENTRIES` (the value is `part_order.TABLE_ENTRIES`); `attribution`
  files such entries in `Attribution.past_table` instead of `bindings`. The corpus binding count is 648 of 649
  stored entries.

### Changed — `summon-reskin`: the faces of a multi-part effect model are now readers (85 more pages)
- **What was measured.** An effect model's binding record can name several texture pages and palettes, and each
  face of the model carries a part byte. Which entry a face draws with had never been measured, so the kit treated
  such a model as reading nothing. It is measured now, by asking the effect plugin directly, offline: a face whose
  part byte is *k* draws with entry *k*. That held on 286 of 287 entries over the 117 multi-part records the plugin
  draws, with none in any other order, and the archived in-game probe logs agree on three effects.
- **What moves for an author.** On the default edit surface, 90 cells in 24 effects. 78 cells that used to refuse
  (`depth-unknown`, or `displaced-readerless`) are now pages you can export and repaint; 7 more are listed with a
  refusal still beside them; 5 change the refusal they carry. A page that already had a reader keeps its depth and
  its palette. Two pages that had no reader, ef261 and ef438 `cell.s0.x448_y384`, now export in the palette of the
  faces that sample them, and art exported for those two before this change is refused at build.
- **You can decline it.** A third reading, `readership = "single-part"` (`export-art --readership single-part`),
  is the default surface without these readers, exactly as it was before this change. A cell only a multi-part
  model reads refuses there, and the refusal says the default would have licensed it.
- **A spec written before this change may ask for more.** If a multi-part model's picture spans your cell and
  others, the build now asks you to name them all. Add the rows it names, or state `readership = "single-part"`
  and the spec builds as it did. Art exported before this change is accepted as it is by a spec that states
  `single-part`: the art manifest records the surface it came from, and the build compares that, not the name.
- **The new pages against the draw census.** Of the 85, the effect's own draws read 69 at the page's depth only,
  8 at that depth and a second (an edit to those needs `acknowledge_drawn_conflict`), none only at another depth,
  and 8 are read by no draw in any cast tried.
- **What does not move.** `readership = "bound"` declines this along with the displacement. Palette verdicts
  (`summon-reskin` targets) are unchanged.
- **Cast in game, once.** One of the new pictures, Leviathan's sky dome (ef179, four of the 85 pages), was
  repainted in bands through this licence and cast: the dome showed the bands, and the game's draw log read
  all four pages at the depth and palette the kit states. The other 81 pages have not been cast.
- **Counts that describe the default surface moved with it.** Pages needing `acknowledge_drawn_depth`: 1,668 →
  1,602 (66 of them need no key now). 15bpp cells that read their render target: 22 → 27. Cells a scroll blit
  copies onto: 94 in 22 effects → 100 in 24. The gates that guard those cells apply to the new pages unchanged.
- **Limits.** Nine multi-part records are never drawn by any cast tried and stay unmodelled; one record's seventh
  entry is past the plugin's six-entry table; one model ignores the horizontal half of its offset pair. A new page
  is licensed because a face is submitted with those bytes, which does not prove a pixel of it reaches the screen.
- **For toolkit developers.** The channel is `so-part` in `repaint.EDIT_CHANNELS`; the measured records are
  `summons/part_order.py`; the edit surface as it was is `repaint.DISPLACED_CHANNELS`, which is
  `READINGS["single-part"]`.
  `depth_attribution.ORDER_UNMEASURED` is renamed `ORDER_CLAUSE`. Record: `studies/custom-summons/tier-w/SO-ORDER.md`.

### Changed — `summon-reskin`: the draw census is re-measured on a cast's own frames, over several rolls
- **Frame numbers in summon messages are now the cast's own.** The offline run that measures what an effect draws
  used to ask the effect plugin for the wrong thing, so it drew a caster burst no cast shows and counted most later
  frames 19 to 21 late. It now sends the request a real cast carries, and every census was run again. Frame numbers
  in render-target and scroll-blit messages moved to match (ef446's target "exists from f41", was f60). They are a
  player's cast; an enemy casting the same effect runs about 9 frames sooner and reads the same cells.
- **The census is now several rolls of the effect's dice, combined.** An effect rolls its own random numbers, and
  which palette a particle is drawn through depends on the roll; on a few pages, so does whether the page is drawn at
  all. One run sees one roll. Every effect was run under four rolls, and the 15 where a read came and went under
  sixteen. A read is kept if any roll made it, and a message says when a read was not on every roll ("on 15 of the
  census's 16 rolls"). A depth seen on one roll counts in full, so the kit errs toward refusing. The rolls are a
  sample: a cast can still make a draw no roll here made.
- **What moves for an author.** Nothing on the default edit surface: every page, depth, refusal and render-target
  or scroll-blit verdict is the same. With `acknowledge_drawn_depth`, four pages are newly handed out at 8bpp (ef052
  `cell.s0.x448_y256` and `cell.s0.x448_y384`, ef305 `cell.s0.x576_y384`, ef457 `cell.s0.x640_y384`); one is newly
  refused because two rolls read it at a second depth (ef303 `cell.s0.x448_y256`); and seven pages export in another
  palette, the lowest-addressed one now taken over more rolls (ef072 `cell.s0.x448_y256`, ef215 `cell.s0.x512_y256`,
  ef311's four cells, ef457 `cell.s0.x704_y384`), with the old one kept as a read-only alternate. ef066 and ef410
  gain an alternate palette on one page each.
- **Checked against the game.** Every draw the archived in-game probe logs show (43 casts of ten effects) is in the
  combined census, at the grain the logs record. Nine of those casts are of ef294, one of the effects where a read
  comes and goes: the read its `cell.s0.x512_y384` refusal rests on was made by every cast except the first effect
  of a launch, so a census of one fresh run would have missed it.

### Changed — `summon-reskin`: 122 scenery palettes no longer ask for `acknowledge_shared`
- In 18 stock effects, 122 palettes are bound by no model, in a container whose model list is complete only
  through the multi-part `so` records. The kit kept `acknowledge_shared` required on them until that reading had
  been seen in game. One of them (Odin's short cut, ef424 `pal.s0.x48_y244.e16`) has now been recoloured and
  cast: one surface changed colour, the multi-part model beside it did not, and the game's draw log paired the
  palette with one page. Offline, re-aiming every `so` record in all 18 effects moved every model's primitives
  and none of the 122 palettes' readers.
- Those palettes now build without the key. A spec that still carries `acknowledge_shared = true` on one builds
  as before. `scaffold` no longer writes them `enabled = false  # SHARED`.
- The verdict keeps its name, `UNBOUND at COMPLETE so-coverage (NOVEL-DEPENDENT)`, and its reason states the
  evidence and its limits: it says no model reads the palette, not what does. 121 of the 122 were never cast.

### Fixed — `summon-reskin`: an edit that reaches the screen is no longer called "inert"
- **The dead-pad line was wrong for scenery the effect draws itself.** A build reports how much of an edit lies
  outside every model's UV cover, and it used to call that part "inert at run time". The cover only counts the
  container's models; an effect's program also draws pages no model samples. Two edits the build called 100 % inert
  were cast in game (Leviathan's sky panel, Fenrir's dust) and both were on screen. On a scenery page the line now
  asks the draw census about that page and says what it saw; it says "inert" only where no draw reads the page.
- **The two casts are quoted where the kit asks you to trust the draw census.** The `acknowledge_drawn_depth` and
  `acknowledge_drawn_conflict` notes, and the refusal the second one lifts, now state what the game showed: bands at
  the depth the census named, and a hatch with no bands on a page read at another depth than it is painted at.
  They also carry a wider check made without any edit: stock casts of nine summons, whose every draw-census row
  the game's own log confirms.

### Fixed — `deploy_field`: a slot's revert script survives the worktree that wrote it
- **A revert no longer dies with its worktree.** A deploy writes `revert_deploy_<id>.py`, and the next deploy of
  that slot runs it first. The script imported the kit of the checkout that deployed it, so once that worktree
  was removed it failed at the import, before touching anything, and the redeploy was refused as "possibly
  half-reverted". A new script falls back to the kit beside the backups (the main repo's), and a deploy hands
  the older scripts already on disk its own kit as the fallback. A pinned kit that still exists is still used.

### Added — `[[mechanism]]`: levers, lamps and bells that change the room
- **A switch that changes the room and remembers it.** A `[[mechanism]]` row shows or hides tile layers (on a
  `--native` fork it can also play the donor's own tile animation), opens or closes walkmesh triangles, and sets a save
  flag. It is pulled from its own press zone or from a `[[choice]]` option (`mechanism = "<name>"`), once or as a
  toggle.
- **The end state survives.** The engine rebuilds the scene and walkmesh on every field load, a battle return included,
  so the build replays the state from the flag at the top of Main_Init (after `[startup]`) and in the after-battle
  handler. This copies FF9's own doors (Gizamaluke's bell doors, the Ice Cavern wall), which replay in both places.
- **Checked at build.** No engine op checks its overlay, animation, frame or triangle index, and a bad one throws
  in-game, so the build range-checks each one against the layers, the donor `.bgs` (each animation's own frames),
  `borrow_scene_counts` or the walkmesh, and `walkmesh verify` / `lint` report a refused one as an error. On a
  `--native` fork the replay draws against the donor's load state (it shows the overlays the donor ships hidden).
  Lints flag a spawn, arrival or NPC stranded on a triangle a mechanism closes, a press zone it shuts out, a picker
  that picks nothing, a stock save bit, a flag two mechanisms share or another writer changes, and a multi-camera
  field. A `once` lever's zone retires with its flag. Verbatim forks are refused for now.
- **`[field] borrow_scene_counts` is a known key.** It is documented for `[[gauge]]` on a BG-borrow field, but the
  unknown-key check used to flag it.

### Added — footstep surfaces and door strips on the walkmesh
- **Forks keep them.** Each walkmesh triangle has an attribute byte the engine reads: the alternate footstep sound
  (0x1000) and the door strips closed to the player (0x8000) or to NPCs (0x4000). A fork built from its `.obj`
  (`[walkmesh] obj`, what a reshape uses) used to lose all of them, so a forked Dali lost its doorway strips and
  every alternate footstep. The build now carries each triangle's attribute from the donor `walkmesh.bgi`, by
  its floor name, its face, or its position: on all 674 stock walkmeshes, unedited, renumbered, nudged,
  stripped of floor names, with a floor moved or deleted, no triangle got a wrong attribute; one the carry cannot
  place is reported. `walkmesh verify` prints the counts. An import also writes the donor Zidane's own footstep
  pair into `[player] footstep` / `footstep_alt` (Dali: 912 / 907), so the carried floor sounds as it should.
- **Novel fields can author them**, with a top-level `[[surface]]` row (by floor and/or a zone: `footstep =
  "alt"`, `blocks = "player" | "npc" | "both" | "none"`) or an `.obj` material tag `usemtl ff9_tri_<hex4>`.
- **`[player] footstep` / `footstep_alt`** set the sound ids. The template plays 912 on both, so an alternate
  surface was inaudible; the build warns when it still would be. A verbatim fork ignores them (and says so).
- **Lints** for a spawn, an arrival, a gateway zone or an NPC that a strip shuts out (BG-borrow forks too, on the
  real mesh). Kit NPC routes and the cutscene stall check (cutscene walks, `[behavior]` `route = "auto"`) treat
  an NPC-closed triangle as a wall; the player's own cutscene walks do not.
- **Authored in the Workspace too.** The Editor tree has a **Surfaces** list (also in `ff9mapkit edit`): what a
  row does (footstep, closed to) as fixed choices, its floor and its zone. **Place → Regions → Surface** draws a
  zone on the room's art, and the triangles the build will mark fill in. They are chosen by the same code the build
  uses, so the fill matches what ships, including triangles marked whole past the outline. A new row starts empty,
  and the tree flags it until it does something. The tree also says when an alternate footstep would be
  inaudible. A row the build would refuse no longer stops Place from loading the room.

### Added — Blender add-on 0.9.31: mark footstep surfaces and door strips
- **A Surfaces section in the Walkmesh box.** Select faces in Edit Mode and mark them: Footstep *Normal* /
  *Alternate*, Closed to *Player* / *NPCs* / *Both* / *Open*, or *Clear* to leave the face to the build. A click keeps
  the bits it does not set, as a `[[surface]]` row does. *Preview* colours the walkmesh by surface instead of by floor.
- **Imported forks show their donor's surfaces.** Import Field fills each face from the real walkmesh, so a door
  strip or an alternate-footstep floor is visible and keeps its value face by face through a reshape.
- **Export writes them** into `walkmesh.obj` as `usemtl ff9_tri_<hex4>` tags, which beat the fork carry. A face you
  add, or one you clear, writes no tag and the build decides. A walkmesh with no marks exports the same file as before.
  On Dali (field 350), an unmarked Blender round trip builds a walkmesh identical to the CLI's, byte for byte, and a
  marked one changes exactly the marked triangles.
- **A `[walkmesh] bgi` field takes no marks.** That walkmesh ships byte for byte, so the panel says so and Export warns
  when your marks differ from it. `import --editable` writes `bgi` by default: switch `[walkmesh]` to
  `obj = "walkmesh.obj"` (the comment under it shows how) before you import it into Blender to mark it.

### Fixed — Blender add-on 0.9.32: a re-exported fork builds again
- **An imported fork's exits survive Import Field → Export Field.** `ff9mapkit import` writes each `[[gateway]]` with no
  `name`, and Export wrote it back into the scene.toml with nothing to join it by. The build kept the field.toml's rows
  and appended the scene's, so Dali (field 350) failed with `[[gateway]] needs a 'to'` eight times. A scene row now
  joins an unnamed field.toml row by its place in the list (`row = 3`), and Import Field uses the build's own join.
  The Dali round trip now builds with all eight gateways, each with its own `to`, `entrance` and zone.
- **A fork keeps its `[camera] control_direction` through Blender.** The scene's `[camera]` replaces the field.toml's
  whole, and the add-on writes only the placement, so every re-export dropped the donor's WASD-vs-camera setting
  that `import` records (and any `[camera.scroll]` `frame_count` / `scroll_type`). The build now carries those back
  from the field.toml, as it already did `entry_settle`; a value the scene sets still wins. Unmarked, the Dali
  round trip now ships the same files as the CLI fork, byte for byte.
- **Forks imported before the fix need no re-import**, and a scene.toml an older add-on already wrote still builds
  when it has as many unnamed rows as the field.toml (an untouched round trip). A different count pairs nothing and
  fails as before, rather than shifting every later door's destination by one.
- **Unnamed NPCs and events are no longer doubled.** Import Field named them "NPC" / "event", which matched nothing,
  so the build quietly added a second copy. A **named** gateway also kept its name on export; it had been dropped.

### Fixed — footsteps and door strips after a battle
- The engine wipes every footstep registration and resets the walkmesh's triangle mask on each field load,
  the return from a battle included. A novel field's after-battle handler restored neither, so after a fight
  the player's footsteps fell silent and door strips stopped blocking. It now re-registers the footsteps and
  sets the mask as stock's Main_Reinit does. Checked in-game: the harness measured a strip that the old
  handler lost after a battle and the new one kept, and a playtest heard the footsteps after a fight. That
  the old handler made them SILENT is still read from the engine source, not heard.

### Fixed — `[difficulty]`: scripted boss fights broke when HP was scaled down
- `enemy_hp` scaling ate the stock +10000 HP buffer of FF9's scripted "non-dying" bosses under the default
  Memoria.ini (`[Battle] CustomBattleFlagsMeaning = 0`). A nerf could put a boss under the 10000 her script
  treats as beaten, so it went into its ending from the first frame: Beatrix 1 at `enemy_hp = 0.5` (13630 to
  6815 HP) never acted, her HP refilled every tick, and the battle never ended. The scaler now checks the mode
  at battle start and, for those bosses, scales only the HP above 10000. Under `= 1` nothing changes. Rebuild
  the mod and relaunch the game to pick it up.

### Added — Sounds tab: browse, hear and name every sound in the game
- **A new Sounds tab (Assets, beside Models).** It lists every music track, sound effect, ambience stream and
  movie-audio track in your install (about 3,200), and plays the selected one in the app: play, pause, seek, a
  volume slider, and a Loop box that repeats a track's own loop region. *Load sounds* reads your install once
  (about fifteen seconds) and is instant after that; nothing in the game is changed.
- **Every sound is filed under a category.** Twenty of them, each with a count: Ambience & loops, Doors & exits,
  Pickups & rewards, Party & named characters, NPCs & creatures, Scene events, World map, Minigames, Battle:
  spells & abilities, Battle: summons, Battle: monster voices and so on. The category is worked out from how the
  game uses the sound. A tag of yours that names a category (door, pickup, npc, menu, ambience, monster, spell)
  moves the sound there.
- **Unnamed sounds say what they are.** 2,609 of the 3,007 unnamed sounds now carry a description, shown in
  italics: the battle effect that loads them ("Fire (single) · sound 2 of 3"), the monster whose death or battle
  cry they are ("Whale Zombie death cry"), or what a field script was doing when it played them ("Moogle talk ·
  Lindblum +29", "Door or exit · Treno", "Ambience loop · Ice Cavern", "Sound set of Zidane +4"). The other 398
  say which bank they ship in. A description is not a name: *Unnamed only* still lists these sounds, and *Use the
  description* starts a name from one for you to correct by ear.
- **Who or what plays a sound is named.** 101 model families are named ("Puck · Alexandria", "Owl · Treno",
  "Hedgehog Pie · Desert Palace", "Gulug Stone · Oeilvert", "Knight of Pluto · Alexandria Castle"), each checked by
  rendering the model and looking at it and against where it appears in the game. Three models that could not be
  identified still show as a code.
- **The detail pane explains the description**: which effects load the sound, which monsters make it, which
  routines play it and how often, and whether scripts fade or stop it. Length and looping show as soon as you
  pick a row.
- **Banks say what they hold.** SE05 to SE15 are area sets, and the filter names their areas ("SE06 · Dali, Ice
  Cavern, Cargo Ship").
- **Search by name, id, tag, bank, description, or the place a sound plays.** The kit now knows which field
  scripts name each sound, so `lindblum` finds what plays in Lindblum, `death cry` finds the monster voices,
  `fire` the Fire spells' sounds, and `loop`, `short` or `long` filter by length. Each sound's panel lists its
  places.
- **Names.** Music tracks and about ninety sound effects carry a title ("Vivi's Theme", "Door opening") instead of
  `music008`. The other ~3,000 effects have no name anywhere, so the tab lets you name and tag a sound as you
  listen: *Unnamed only* is the queue, *Play on select* auditions each row, and Shift+Enter saves and moves on.
  Your names are kept in your own file and survive kit updates.
- **The audio round trip in one place:** copy the `[music] song = N` or `sfx = N` line, export a sound as a plain
  `.ogg`, replace it with your own audio file, or add yours as a brand-new id. Replaced and added tracks from your
  mod folder show in the list.
- **The Music form's song picker and `music-list` / `sfx-list` show the same titles**, and `--filter` matches them.
- **`audio-export <id> [--kind music|sfx|stream|movie]`** writes one of the game's sounds out as an `.ogg`.
- In-app playback uses Qt's audio module when your Python has it, else `ffplay` (it ships with ffmpeg), else your
  system's default player. The app's install requirement is unchanged.

### Changed — Models tab: clearer previews, a managed cache, a better clip player
- **A model's preview now shows it standing.** 222 of the 710 previews were posed from the wrong clip: Zidane
  lay flat on the floor, the party's battle forms stood in a T-pose or mid-attack, and most monsters were caught
  mid-motion. A field model is now posed from its `idle` clip, an overworld actor from `stand`, a battle form
  from its battle idle. Existing previews re-render the first time they scroll into view.
- **The detail pane says what the picture shows** (`Posed from its 'idle' clip`), and says so plainly when a rig
  has no idle clip and is shown in its rest or bind pose. The bone and vertex counts now appear as soon as the
  preview lands, not only after you re-select the model.
- **Previews render as you scroll.** Rows past the first 96 used to stay blank until selected.
- **A `Previews` menu under the list:** how much is rendered, `Render all previews` (in the background, behind
  whatever you click; a few minutes, once) and `Clear the preview cache`.
- **Rendered animation clips are capped at 256 MB**, least recently played first (`FF9MAPKIT_ANIM_CACHE_MB`
  changes the cap; 0 removes it). The cache used to grow with every clip ever clicked.
- **The clip player says how far a render is** (`Rendering 12 of 45 frames`), plays the clip as it is drawn and
  loops it once whole, and has a speed button (1x, 1/2x, 1/4x, 2x). With motion on in Preferences a picked clip
  plays without a second click. The animation pickers in the field editor get the same player.
- **A filter box over the clip list** for models with more clips than the list shows (Zidane has 416).

### Fixed — Disc changes on forks, and the boss flag that did nothing
- **A verbatim fork's disc change now stays in the mod.** FF9 changes disc with its own warp (stock fields 70,
  1800 and 2750 use it), and the fork remap only knew the ordinary field warp, so that scene dropped the player
  into the real game. The remap now retargets it too and keeps the disc number. A disc change can only reach
  field ids up to 16383, so a `retarget` past that is refused by `lint` and the build, with the fix named.
- **import-chain and lint-campaign now see disc changes.** They are listed as exits and as scripted seams, so a
  chain that leaves one out is warned about like any other scene that warps out of the fork. An object whose loop
  changes disc is no longer carried onto a rebuilt fork as a plain NPC, and New Game wiring leaves field 70's
  own disc change alone.
- **`non_dying_boss` now says when it does nothing.** The engine reads that enemy flag only when the player's
  `Memoria.ini` has `[Battle] CustomBattleFlagsMeaning = 1` (default 0). Under the default only the game's own
  boss battles keep HP at 1, so a boss in a new battle scene could be killed. The build now warns and points to
  the game's own method: 10000 extra HP and an AI that ends the fight below it.

### Fixed — Models tab
- Minting onto an id the mod folder already uses replaced that model without a word. It now asks first and names
  the next free id; Refresh and a finished deploy move the id box off a taken id.
- The deployed list was stale after an import, mint or reskin until Refresh was clicked.
- The mint id box clipped its digits at the larger text sizes.
- A version bump of the preview renderer left the whole previous generation of preview files on disk.

### Added — Save as prefab: grow the catalog from your own landmasses
- **World tab → Edit the map → Save the draft as a prefab…** freezes an island (or a carried coast) in your draft,
  with the forest, mountain and hill on it, as a prefab of your own. Tick the steps, name it, Save. It takes a minute
  or two and changes nothing in the draft or the game; then **Add a prefab** offers it, marked new until you walk it.
- **`world-prefab NAME --save --from DRAFT|RECIPE [--steps 1,3]`** does the same from the command line. The prefab
  is built outside the install, checked at a clean site, checked again at a second site to prove it is the same land
  wherever it goes, and each quarter turn is measured. It refuses, saving nothing, when any check fails.
- Your prefabs live in your own catalog (`prefabs.toml` in the kit's settings folder, beside your preferences), read
  after the kit's: one list, and a name can be used only once.

### Added — turned prefabs: four looks from one walked landmass
- **`world-prefab NAME --cell BX,BY --turn 90|180|270`** places a prefab turned by a quarter turn. It is the same
  walked land, turned whole, never a new island: the prefab is built at its catalog site, checked against its
  fingerprint, then turned block by block and written, and the written land must be exactly the catalog's land with
  that turn applied. Turning by quarter turns keeps every ground and sea tile one the game already draws.
- **Seven of the eight prefabs turn** (`desert-peak-isle`, `meadow-grove-isle`, `snow-ridge-isle`,
  `desert-scrub-isle`, `comma-isle`, `crystal-reef`, `terminus-pair`). `beach-chain` stays at turn 0: the Chocobo's Lagoon object on it cannot turn, and the command
  refuses to turn it.
- **The World tab's Add a prefab card has a Turn picker** beside the prefab. It appears only for a prefab that turns.
  The ghost shows the turned land, and the step's recipe row carries the turn.
- A turn has not been walked in game until you walk it: the card and the command say so. The desert peak isle turned
  90 has been walked in game.

### Added — World tab: "Add a prefab", a whole landmass in one click
- **Edit the map → Add a prefab** places a catalog prefab where you click: pick it, see its land as a ghost on the
  ocean, and the card checks it with `world-prefab` (about half a minute: the prefab is built outside the install
  and held to the land its catalog names). Accept puts it in your draft as one step, and one Undo takes the whole
  landmass back. A placed prefab can be opened again from the recipe bar like any other step, and saved recipes
  carry it as a `[[prefab]]` row.

### Added — landmass prefabs: a whole island in one command
- **`world-prefab NAME --cell BX,BY --mod-folder F`** places a landmass from the new catalog
  (`world/data/prefabs.toml`): an island plus the mountain, forest or hill carried onto it, as one unit, on the
  block you name. It builds the prefab in a staging folder first and refuses, writing nothing, unless that land
  is the land the catalog's fingerprint names. It also refuses when your folder already holds land it would cover
  or read, or when another installed folder has land in its footprint. `--list` shows the catalog, `--dry-run`
  checks without writing, `--recipe-out` saves the placed rows as a `world-fuse` recipe, and `--fingerprint`
  takes a new entry's fingerprint.
- **Eight prefabs, every one walked in game:** `desert-peak-isle`, `meadow-grove-isle` (a meadow island with a forest
  and a hill), `snow-ridge-isle` (a two-lobe snow island with the coastal snow ridge and its inlet) and
  `desert-scrub-isle` (a desert island with the scrub crag and its walled canopy), and the four walked stock carry
  units as prefabs: `comma-isle`, `crystal-reef`, `terminus-pair` and `beach-chain` (real beaches).
- **Placement reaches across the x seam and beside stock land.** Near stock land the island's sea is re-classed for
  boats by the coast-nav stamp; placement then checks the island against a reference copy built at the catalog's
  clean site, and requires the stamp to have settled those classes. The disc-4 copy is checked too.

### Added — the prefab frame: the same island wherever you place it
- **`--prefab-frame`** on `world-island` and `world-mountain`, and `prefab_frame = true` on their `world-fuse`
  rows: an island and its carried relief, moved by whole 64u blocks, write the same bytes at the new site, so one
  in-game walk of a landmass stands for every place it can go. It is the groundwork for landmass prefabs
  (`studies/overworld-editor/PREFABS.md`). It needs `--seed` and does not combine with `--beach`. Off (the
  default), every mint and carry writes exactly what it did before, so saved recipes replay unchanged.

### Fixed — Trace, Place and the Editor: ways to lose work
- **A Trace regenerate no longer deletes doors and zones drawn in the Place tab.** On a project traced with no
  regions, the first region a session added made the regenerate take Place's `door0` / `zone0` for an old
  generator's rows and delete them, with one "removed" line in Output as the only notice. Only a `traced_` row is
  ever deleted now. A project made before 1.0.0b20 keeps its old `door0` / `zone0` rows: one whose exact quad the
  run draws again is renamed to its `traced_` twin (listed under "retook"), the rest stay as your own rows, and
  reopening such a project's `field.toml` no longer pulls them into the Trace session.
- **A regenerate now says what it takes from a traced door or zone.** A `traced_` row is regenerated whole, so a
  target changed in Place, or a reward or flag gate added to it in the Editor, was replaced with no notice. Each
  value and key that goes is now named under "retook". (Keep such keys on a row of your own: any door or zone
  without the `traced_` name is never touched.)
- **Two photos with the same file name no longer share a project folder.** The Trace tab's first Generate wrote to
  `<photo name>-field` whatever was already there, so a second `image.png` or `IMG_0001.jpg` replaced the first
  project's art, floor and session record — and merged into its `field.toml` when both kept the default name. A
  photo opened fresh now never writes into a folder that already holds a project, not even its own: it goes to
  `<photo name>-field-2` (then `-3`, ...) and the status line says so. To update a project, open its `field.toml`
  or `.trace.json`.
- **Regenerating from Trace no longer leaves a stale copy of the project open.** A regenerate rewrote the open
  project's `field.toml` and the window kept its old copy, so the next Save All wrote the old file back: the doors,
  events and camera the regenerate added were gone, while its new floor stayed. When a regenerate finishes, the
  window now reloads the project if its file changed (the undo history for that field goes with the old copy) and
  the Behavior, Cutscene and Place tabs drop the old floor. Generate refuses while the open project has unsaved
  edits and says to Save All first; edits made while the job ran are kept or dropped only on your answer; a save
  that lands while the job runs is reported instead of silently winning or losing.
- **A traced project can no longer be regenerated into a second file.** Changing the Name box of an open Trace
  project (or renaming the field in the Editor) and regenerating wrote a second `field.toml` beside the first, over
  the same floor and art. Generate now refuses while the folder holds another field's file, and names it.
- **An Editor form can no longer write into the wrong row after an edit in the Place tab.** With an unsaved change
  typed into a gateway, event or NPC form, deleting an earlier row of the same kind in Place made the next click
  write the form over a different row: one destroyed, another doubled. The form's Save, Delete and Reset buttons
  aimed at the same wrong row, and a zone dragged in Place could be written back to its old shape. A form now
  follows its own row wherever it moves; opening the Behavior, Cutscene or Place tab first commits what you typed
  (one Undo step; a value that cannot be read keeps you on the form, and Problems says why); and a form left open
  behind those tabs is rebuilt when they change its row.

### Fixed — Cutscene tab: the step editor, the staging check, and checks that disagreed with the build
- **The step editor's Apply writes only to the step it was opened on.** After an Undo, a scene removed in the Editor
  tree, or a scene added at its position, Apply could overwrite a different step or land in another scene. If the
  step is gone, Apply now says so and writes nothing. Dragging the open step's target on the stage (or adding or
  removing a waypoint) updates the editor, so a later Apply keeps it.
- **"Check the staging" always reads the saved walkmesh.** It could judge a floor that had since been regenerated or
  re-exported, or another project's floor when two fields shared a name; Behavior's "Sweep routes" had the same fault.
  Closing the project clears the old result, a check whose walkmesh fails to load no longer leaves an old checkmark
  standing, and Undo, Redo and edits in other tabs re-check an armed staging.
- **A staging problem is drawn only on its own scene**, not on whichever scene is selected.
- **A Window style typed as a number** (for example 128) is saved as a number, so applying the step no longer breaks
  the build.
- **"Set flag" takes a flag name** as well as an index. PROBLEMS now warns about an index in a reserved,
  save-corrupting band and about a name neither the field nor its campaign defines; both used to pass every check in
  the Workspace.
- **The wrap preview and the storyboard show the line the game will display**: the speaker's name line, the quotes,
  colour markup, and a typed `\n` as a line break.
- **"Pick on the stage" shows when it is armed** (the button stays pressed, the stage shows a crosshair) and ends
  with its step, so it can no longer capture a later drag.
- **Scene-bar buttons show their whole label** ("+ Step", not "+ St…") at the default window size.

### Fixed — Place tab: the room on screen is the room on disk
- **A traced or composed room is read from disk again** whenever you come back to the Place tab or to that room, and
  on every "Load the room". It used to be read once per session, so clicks could land on a floor that no longer
  existed. A room you had loaded comes back by itself, keeping your zoom; a failed read leaves no old floor
  clickable. Donor rooms (forks of real fields) stay cached.
- **Two fields with the same name are no longer confused** (every traced project is called PICTURE by default): the
  previous room's art and floor are not left clickable over the new one, and a camera picked for one no longer
  leaves the other stuck on "Loading".
- **A room's late load never shows on another room**, and never re-enables Load mid-flight.
- **Under camera 1 or later**, a room with an auto-framed walkmesh shows the floor the build ships.

### Fixed — Trace tab and the job runner
- **Regenerate keeps the Editor's Field-form settings** (location, title, text block, borrowed background). Only the
  id, name and area are the generator's.
- **A finished Generate is no longer reported "failed"** because of an arrow, Japanese text or a non-Latin folder
  name. Every job the Workspace runs now reads and writes UTF-8.
- **Ctrl+Z on the Trace and Floorplan tabs undoes that tab's own last gesture.** It used to undo an unrelated field
  edit and jump to another tab.
- **A failed first Generate no longer leaves the tab set to "Regenerate — in place"**, and the status line now says
  how each Generate ended.

### Fixed — Place tab: fields exported from Blender, layered art, and small traps
- **A field exported from Blender shows where the build puts things.** Place now reads the field's `scene.toml`; it
  used to ignore it, so Blender's spawn, zones and NPCs were missing from the art. They appear where the build will put
  them, marked "(Blender)". Place refuses to move, retarget, reword or delete anything Blender owns (a change made
  here would be discarded by the build) and says to change it in Blender and re-export. A gateway or event with no
  name, which is how the add-on writes them, is handled the same way. New doors, zones and NPCs never take a name the
  scene already uses.
- **A field with its own layered art** (for example an `import --editable` fork) shows each layer at its real
  position, size and camera. Place no longer writes a `.place_backdrop.png` into the project folder.
- **A prop placed after another was deleted gets its own name** instead of reusing a live one.
- **"Set message" refuses an empty line.** "Set gateway target" leaves a world-map door alone instead of turning it
  into a field warp, and a door aimed at the reserved world-map ids (9000-9012) shows a warning on the art.
- **The control row wraps onto a second line** instead of pushing the window wider, and the field name shows in full
  whenever there is room (it was cut to "donor field #3…" at 110% and 150% text size).
- **The Inspector's Contents list follows Place**: a drop, and an Undo or Redo of one, update the tally at once.
- **Tooltips and wording.** NPC, Prop, Spawn and Arrival each say what they place and the shape it is drawn as. The
  verbatim-fork warning no longer sticks to Spawn and Arrival after you open an ordinary field. After a drop, the
  status says where to give the NPC or prop its model and words. The empty state and the Load prompt cover every kind
  of field, not only forks, and a bundled example says how to get an editable copy from inside the app. The Regions
  status names the kind of zone being drawn and shows the walk-out tip only for gateways.

### Changed — Trace and Place canvas: readable on any art, and clicks that do what the cursor says
- **Labels, handles and lines stay readable on any background art, in every theme.** Labels sit on small plates,
  handles carry a light-and-dark outline, and lines ride a contrasting casing. Labels move aside instead of piling up,
  stay beside what they name, and never leave the view.
- **Placed content is told apart by shape**: a circle for an NPC, a square for a prop, a box for a chest, a triangle
  for the spawn, a diamond for an arrival. An invalid floor point or contact is drawn hollow with a ✕. Finished zones
  no longer number their corners; a gateway's walk-out edge is the thick edge with the arrow.
- **The canvas re-fits when its space changes** (a row wrapping, the cut-out strip appearing, the window resized)
  until you zoom yourself. A zoom you set is kept, and Ctrl+0 fits exactly as the first view did.
- **The hint in the corner says what a click does in the current tool**, stays in its corner while you pan, and gets
  out of the way after your first click.
- **Ctrl+scroll zoom follows how far you scroll**, so precision touchpads zoom smoothly, and a sideways wheel no
  longer zooms out.
- **Esc cancels a drag.** A drag whose mouse release was lost (to a right-click menu, for example) ends instead of
  following the pointer.
- **A click is a click.** In Regions, a click inside an existing zone starts a new one; in Cut-outs, a click on an
  attached snip marks a new contact; snips show the move cursor only where they can be dragged. A label is never a
  grab handle, and right-clicking a zone's label opens that zone's menu.
- **The Trace Regions tool keeps the traced floor outline in view**, so doors can be put on the walkable edge.
- **Disabled tool buttons, and the radio buttons and checkboxes beside them, look disabled.** Their labels used to
  stay at full contrast.

### Fixed — Trace tab: unsaved work, names and ids, phone photos, and a window that fits
- **Closing the app, opening another image, or loading the open field asks first** when the Trace tab holds work the
  last Generate has not written, including an Undo taken after a Generate. "Upgrade & restart" asks once, and starts
  the updater only after the close is accepted.
- **Phone photos open the right way up, and 16-bit images are no longer a white rectangle**, on the canvas and in the
  built art. A project traced before this change on a photo that carries a camera orientation tag reopens from the
  project's own art, so the floor stays where it was drawn, and the status says so.
- **A project whose photo was moved or deleted reopens from its own art**, with a warning naming the missing photo. A
  project with a missing or broken walkmesh is refused before anything changes on screen, and the automatic offer says
  why it did not load a field.
- **Opening a new photo names the field after the photo** and never carries over the Field id of the project you just
  generated, so a second room cannot replace the first in the game.
- **A new field name with characters other than letters, digits and underscores is refused before anything is
  written**; an existing project keeps the name it has. A zone drawn too far up the photo for the game's coordinate
  range is refused at the click.
- **Clear empties only what the active tool owns** (the floor, the cut-outs or the regions) as one Undo step; its
  tooltip says which.
- **The status line wraps, and the warning you need to act on comes first** instead of being cut off at the right
  edge. A region hidden by a pitch change tells you to slide the pitch back, not to right-click a zone that is not on
  the canvas.
- **The tab no longer pushes the window wider than a 1280-pixel screen at 150% text size.** The cut-out strip, Undo
  and Clear share the tools row when there is room.
- **Cut-out entries lead with what matters** (whether one still needs its PNG, whether it is a snip); hover an entry
  for its contact point and depth.
- **After Generate, the next step points to Deploy (F9)** instead of a terminal command. Generate says so when another
  job is still running, and an event drawn with an empty message box says it has no words yet.
- **`image-field` command**: `--id` is checked against the custom field-id band before anything is built, and the
  deploy hint prints the id you gave (it always printed 30058) with the path quoted.

### Fixed — Cutscene tab: typing that vanished, checks that disagreed with the build, lists you could not read
- **A step with typing that was not applied is no longer thrown away** by the row buttons, + Step, another row's
  pencil, or selecting, adding, duplicating or deleting a scene. The editor says to Apply or Close first, right under
  its Apply and Close buttons. A step you open and leave alone never blocks.
- **Values typed in Scene settings survive** a tab switch, a drag on the stage, an undo of something else and a theme
  change. Adding or removing a scene rebuilds the form.
- **PROBLEMS agrees with the build for scenes with a cast.** It flags a step that cannot run with the previous beat,
  one actor twice in the same beat, an untagged step in a cast of two or more, a scene with no steps, and an unknown
  window tail or style. It no longer flags a `player` step outside the cast, which the build accepts. A scene it
  cannot finish checking says so. Animation names are checked by "Check the staging" and by the build.
- **Duplicate Scene no longer copies a pinned once-flag**, and PROBLEMS flags two play-once scenes that share one.
- **A line with `signal = "+"` or `signal = true` opens and applies** in the step editor; the field takes +, a
  number, or blank.
- **Opening a step keeps its Apply and Close buttons and the row being edited in view.** An error from Apply is
  shown under those buttons.
- **The scene list shows what tells scenes apart first** ("#0 · beat 100" over "3 steps · cast 2") and shortens a row
  with an ellipsis instead of cutting it off above a sideways scrollbar. Hover a row for the whole line.
- **The staging problems list shows the whole sentence.** Click a problem, or press Enter on it, to go to its scene
  and step; the stage scrolls to where the walk stalls without changing your zoom. "Check the staging" does the same
  for the scene you are on.
- **The storyboard clears when a scene loses its last step**, and its "(no line this beat)" placeholder is a quiet
  caption.
- **Undo and Redo of adding, duplicating or deleting a scene select the scene that changed.**
- "Runs with the previous beat" is available on the second line of a scene you start from empty.

### Changed — Place tab: move and delete what you placed
- **Drag a placed NPC, prop, chest, spawn or arrival to move it** (one Undo step), and right-click one to delete it.
  Clicking one no longer drops a second item on top of it. A drop off the walkable floor, Esc, or a lost mouse
  release puts it back, and a drop off the floor says why.
- **A marker Place cannot change** (the spawn or an arrival on a verbatim fork, an NPC placed in Blender) is drawn
  greyed, shows no move cursor, and says why when you hover or click it. The spawn can be moved but not deleted.
- **Drawing a gateway with no target, or an event zone, asks for the target or the message straight away.** Cancel
  keeps the marked placeholder, and a blank message is still refused.
- **On a field it cannot edit** (a bundled example, an installed copy), the tab shows a message saying why and what
  to do, instead of an empty frame.
- **Where floors overlap**, the chooser lists each floor once and explains that only the spot is stored; the game
  finds the height there.
- **A zone whose corners lie in a line or on one spot warns that it can never fire** (Place and Trace).
- **A zone the tab refuses snaps back on the art** instead of staying where you let go (Place and Trace), and a floor
  vertex dragged above the horizon on the Trace tab is refused like a click there.
- While a room loads, the status names it plainly. The breadcrumb reads "Place — <field>", like Behavior and
  Cutscene.

### Fixed — Trace tab: floors the build could not walk, the spawn point, and cut-outs
- **A floor outline whose sides cross, or with a gap too narrow to walk through, is refused at the Generate button**
  with the vertex named, and nothing is written. Before, the walkmesh silently covered floor you never traced. The
  dashed walk edge on the photo is the edge the build cuts: a very sharp tip is trimmed instead of being thrown far
  across the room. A session saved with such an outline still opens so you can fix it.
- **An L- or U-shaped floor puts the player's spawn point on the floor.**
- **Regenerate keeps a spawn point you placed in the Place tab** while the new floor still covers it. After a
  regenerate the status says what it took: a spawn point that moved, a row you wrote by hand that went, or something
  you added to a traced door or zone. A project generated before this version takes the generator's spawn point one
  more time, and says so.
- **A cut-out PNG made at the full 384x448 frame (or a whole multiple of it) lines up with the photo** instead of
  shrinking to a small piece. The cut-out wording says what to make: a copy of the photo with everything but the
  object erased, or a crop of the object to drag into place.
- **Trace says so when a cut-out cannot be read, or when Generate cannot write a placed cut-out beside the photo**,
  warns when a cut-out has no transparent pixels (it would hide the character everywhere behind it), and previews a
  file named "...@2x.png" at its real size.
- **An event message that starts with a dash** (such as "-Stop!") no longer makes Generate fail.
- **When the horizon is above the picture, Trace says how far**, next to the Pitch slider and on the picture's top
  edge.
- **The "Load <field>" button follows the field you select in the tree.** The Undo tooltip says a pitch change is not
  undone, and a zone reshape the tab refuses says why.

### Added — Place and Trace work from the keyboard
- **Tab into the art and aim a crosshair with the arrow keys** (hold Shift to move one pixel). Enter or Space clicks
  there, Shift+F10 or the Menu key opens the menu of what is under it, and Delete deletes it. The keys run the same
  code as the mouse, so whatever a click would refuse there is refused in the same words.
- **A key acts only where you can see it.** If you zoomed or panned and the crosshair is off screen, the first press
  brings it back and changes nothing. Holding a key clicks once; only the arrows repeat.
- The hint in the corner lists the keys when you reach the canvas from the keyboard, and the crosshair shows only
  after an arrow key, so mouse users never see it. Moving a thing by keyboard is delete, then place: there is no
  keyboard dragging yet.
- **Handles, markers and zone corners grow with the text size**, like the labels beside them, and so does the area
  you can grab.
- **A placed marker's right-click menu has "Open in the Editor"**, which selects its row and opens its form.
- A zone that exists only in a Blender scene.toml no longer looks draggable on Place: it is drawn greyed, with no
  handles or menu, and says why.

### Added — Trace tab: the project's own doors, a session summary, Detect floor
- **Trace shows the doors and zones the project already has** (drawn in Place or written by hand), greyed and marked
  "(project)", so a new door is not drawn over one blind. A traced door that overlaps one is warned about. Trace
  never moves, changes or deletes them, and says where you can.
- **Traced doors and zones are named on the canvas the way Generate writes them** ("traced_door0"), so one cannot be
  mistaken for a "door0" made in Place.
- **The Inspector sums up the session**: the photo, the pitch, the floor and its size in game units, the cut-outs and
  zones with their warnings, the project folder, whether the last Generate has seen every change, and the next step.
  The status line under the canvas now shows only what needs your attention.
- **Detect floor** lays a starting outline from the photo's colours on an empty floor, as one Undo step; drag it onto
  the floor's real edges.
- **An empty Trace tab asks you to open or drop a photo**, and a photo dropped on the window opens in Trace (it asks
  first if traced work would be replaced). "Trace a photo…" sits beside New Field in the Field menu and in the
  command list (Ctrl+K).
- **A Generate you stop says "stopped", not "failed".** The next step no longer tells you to press Deploy (F9) when
  the Editor has a different field open; it says to open this field first.

### Changed — Cutscene tab: room for the stage, a step list you can drive from the keyboard, plainer words
- **The step list takes only the height its steps need** (up to half), so the stage gets the rest. A split you drag
  is kept, and opening a step or Scene settings still gets room. The stage re-fits when its pane changes size,
  unless you have zoomed.
- **The Problems / Staging column fits the Inspector at 150% text size** instead of being cut off at the window
  edge. Its buttons are now "Check staging" and "Open .toml".
- **A name label on the stage never sits on a marker** (Cutscene and Behavior).
- **The selected step is highlighted**, also in storyboard mode, and **the step list works from the keyboard**: Tab
  reaches each step, Up and Down select, Enter opens the step, and after Move, Duplicate or Remove the keyboard stays
  on that step's button. The step editor's Tab order runs through its fields before Apply and Close.
- **A step with unapplied typing is also kept when you click its own pencil or press Enter on it**; the editor asks
  you to Apply or Close.
- Step buttons are at least 24 pixels tall, and Move up on the first step and Move down on the last are disabled.
- **Every Editor form field has a name a screen reader can say.**
- **The storyboard's unit is now a "moment"** ("moment 1 of 2", "Runs together with the previous step"). "Beat" means
  only the story position a scene is gated to.
- A step's speaker is shown by name in the step list. Deleting a scene says what went and that Ctrl+Z restores it.
  Scene settings help is in plain words. The first-run banner says "Your field is ready" for any field.

### Fixed — Inspector
- Switching straight from the Cutscene tab to Behavior no longer leaves the ordinary Inspector card showing under
  Behavior's column.

### Fixed — build checks for cutscenes: a shared once-flag is refused, one message per problem, plainer words
- **Two play-once scenes that would use the same once-flag are refused by the build**, and flagged in the Cutscene
  tab, naming both scenes and the flag. Before, whichever played first set the flag and the other never played, with
  no warning. The check judges the flag each scene is really compiled with: a pinned number, a flag name, or the one
  the build picks.
- **A bad `tail` on a cutscene step is reported once**, and in a field with several scenes the message says which
  scene ("[cutscene] #1 step 0 ..."). The same label is on a bad window style or window id.
- **Problems in a scene with a cast are written in plain words**, the same in the build's output and in the Cutscene
  tab. They name the step, the offending name and the cast, and say what to do: "step 2: 'Mira' is not in the cast
  (Cid, Vivi) -- add 'Mira' to the cast (actors), or give the step to a cast member or "player"".
- Cutscene tab: PROBLEMS judges a cast scene's tail the way the build does, on every step.

### Changed — World tab: faster, and the window no longer freezes while it works
- **Undo, Redo and every Accept no longer reload the whole 3D map.** Only the blocks whose files changed are drawn
  again: Undo and Redo come back in under a second (8-11 s before), a forest Accept in about 5 s (22-25 s).
- **The window stays responsive while a card writes.** An Accept's history snapshot and record, Open...'s draft copy
  and each of its rows' steps, starting a job, and seating the game camera's party all run off the window's thread;
  a sink Accept froze the window 10-36 s. A whole-map step also reads and rewrites only the files that moved.
- **Checks and recipe rows are faster:** a forest Check about 5 s (6.8), `world-forest --near` 28 s (305), a hill
  Accept about 2.5 s (6.6), a sink recipe row 16 s (27); the first 3D view 7 s (9.5). Every one was held to the old
  code on real data: the same verdicts, the same bytes.
- **Dragging and turning are smooth:** a forest ghost drag 5 ms a move (45-55), a game-camera frame 11 ms (95-104).
- **The river card opens at once after its first time on an install** (its shape is cached; 15-24 s before).

### Fixed — World tab
- After a reload with the game camera on, its eye followed the old terrain.
- A sink or coast Check whose disc-4 replay refuses showed disc 4's verdict instead of disc 1's, and said both discs
  would be written: it now says "on disc 1 only" (or that disc 4 was not checked).
- The draft's history keeps exact when the disk refuses: a draft is discarded whole or not at all, a step's record
  waits out a reader of history.json, an abort that failed is finished before the next step, edit, undo, redo,
  promote or revert, and a commit whose folder cannot be moved leaves its step whole.
- An Edit the disk refuses half way leaves the draft and its history as they were. Before, the steps after the
  edited one could be lost from the draft for good and, for a step in the game, from the game too.
- An Accept or a recipe row whose history step cannot be recorded is taken back at once, and says so. It said Undo
  could not take it back, and the next Undo then took it out and undid the step before it too.
- An Undo, Redo or Cancel edit the disk refuses part way leaves the draft as it was and says so. A cancel that could
  not finish keeps the draft held (Undo, Redo and the cards wait) until the recipe bar's Cancel edit closes it, or
  its Discard draft starts over, and an in-game step's recipe then goes back into the game. Before, a refused
  cancel could lose a step's record for good, leave the edit open forever, or let later writes run under it.
- An Edit or Delete whose last step, closing the edit, the disk refuses is cancelled with nothing lost. Before, the
  steps from the edited one on could be lost to the next cancel.
- A sink or coast Accept whose disc-4 call died says disc 4 may hold a half write (Undo takes it back) instead of
  saying disc 4 kept its own ground, an edit's Accept included.
- An edit whose later step cannot be put back on top is cancelled and says why; it used to stop silently.

### Fixed — co-op: the guest lands right behind the host when the host changes field (engine patch s164)
From the field-swap timing study (`studies/field-coop/FIELD-SWAP-TIMING.md`); the owner chose its round 1 with the 12-tick
follow fade ("stock wipe speed, about 0.5 s faster"). Design: `studies/field-coop/SWAP-TIMING-S164.md` and
`studies/field-coop/ARRIVAL-GUARD-S164.md`. Proven with two real games on one desktop (the duo bench: 45 of 45 checks, and every calibration word red exactly where predicted, the `pin` word on its re-run) and on the solo bench (43 of 43). Not yet played on two PCs.
- **On a door or gateway the guest's screen now fades with the stock 12-tick wipe and lands about 0.43 s after the host,
  not about 0.93 s.** It loads as soon as the screen is black instead of on a fixed 0.9 s timer. When the guest plays
  at 3x, its screen no longer sits black for about 0.6 s after the fade.
- **A scripted exit no longer reloads the room first once the host's exit has reached the guest.** On two PCs, 2 of the
  5 scripted Dali exits bounced, both 351's inn rest to 352: the guest's game reloaded the room it was leaving before
  following, which cost about 1.5 s and showed the room twice. When the host's exit reaches the guest's game before its
  own copy of the scene gets to the exit (the third session's bounce), that exit now goes straight to the host's field
  in one load. When the guest's copy gets there first (the second session's bounce, which the one-PC bench also hit at
  the slowest host paging), it still reloads the room once and then follows: not fixed in this round.
- **On a scripted exit the follow carries on the fade the guest's own scene already started** instead of restarting it
  from a bright screen, so the flash at the start of the follow is gone. A fade to white still flashes.
- **The guest arrives in the host's story state.** When the guest lands within about 2.5 s of the host's landing (the
  normal case), its game now applies the story as the host's game had it when it left the old field, not a later one:
  a story change the host's game makes after leaving no longer reaches the guest's arrival early (the bench checks it
  with a story mark the host sets after it leaves). A later landing (for example a guest that held its pause screen
  across the exit), a rejoin from the world map, or a host still on s163 gets the host's latest story, as before.
- **A slow guest still follows the host's exit.** The host keeps its exit on the wire for at least 2 s, and 1 s past
  its own landing, so a guest a second behind no longer falls back to the slower follow.
- **The guest's line is no longer closed early while the host is still in the scene.** On 351 "Cat's Eye" the guest's
  game closed the innkeeper's first line by itself before the host's game reached it (the fourth two-PC session's
  Finding 11). Now the guest holds a line while the host's control is off on the same field, until the host's own line
  closes it.
- **Landing sooner does not make the guest step out at quiet arrivals.** On a field whose entry holds both players
  still with no line, the guest's step-out now counts from the host's landing, so it comes about when it did when the
  guest landed a second later.
- The log stamps each field change to the millisecond and writes one summary line per change (`[NetSync] swap #N to field
  F (from S) closed ...`), so a slow landing can be read from the log alone.
- Both PCs need s164: the host keeps its exit on the wire longer and marks its landing, which the story fix and the
  quiet-arrival fix read, and the guest's engine does the rest. Under an s163 host an s164 guest takes the host's latest
  story, as s163 did, and does not hold its step-out at quiet arrivals.

### Fixed — co-op: a host playing at 3x no longer leaves the guest behind in a scene (engine patch s163)
From the third two-PC session (`studies/field-coop/GUEST-TRAVERSAL-TWO-PC.md`, Finding 10); the owner chose "match host
speed". Design: `studies/field-coop/SPEED-MIRROR.md`. Proven for an ATE with two games on one PC replaying "Dagger Tries", the
host at 3x (it paged the scene in ~20 s; the owner took ~16 s): the guest's copy reached the last line and was back
0.4 s after the host (with the mirror turned off, its copy was cut at line 162 again and came back 7.6 s late). An
ordinary scene has been checked only on the one-game bench, and a relayed talk only in the engine's self-test.
Confirmed on two PCs in the owner's fourth session: with the host at 3x, the guest's copy played "Dagger Tries" at 3x
and left 450 within about a second of the host.
- **While the host plays a scene or an ATE with its booster on, the following guest's copy plays it at booster speed
  too.** Before, a 1x guest fell behind: in "Dagger Tries" its copy was cut at line 162 (the scene's lines are numbered
  153 to 175) and came home about 11 s after the host.
- It applies only while the guest's own control is off in the host's scene. Free roam, battles and the world map stay
  at the guest's own speed, and the guest's own booster still works there (inside a mirrored scene, turning it off
  does not slow the scene).
- Both PCs need the same `[Cheats] SpeedFactor` and `[Graphics] FieldTPS`. If the guest's SpeedFactor x FieldTPS is
  higher than the host's, or its SpeedFactor is 1, the mirror stays off, and the first scene it skips logs why on the
  guest. If it is lower, the mirror runs at the guest's own slower speed, and the guest can still fall behind.
- The host's engine sends its booster setting and the guest's engine mirrors it, so install s163 on both PCs.

### Fixed — co-op: no double character at the start of an Active Time Event (engine patch s162)
From the third two-PC session (`studies/field-coop/GUEST-TRAVERSAL-TWO-PC.md`, Finding 9); confirmed on two PCs in the
fourth ("no 2 Vivis").
- **When the guest's game arrives in an ATE, the guest steps out at once.** Before, both screens showed the other
  player's character for about a second, until the ATE's first line ("2 Vivis"). Now neither screen draws it.
- Ordinary doors and gateways are unchanged: the guest still walks in visibly.
- The log now says which timer let a lagging guest's ATE go: "made no progress for 8 s" or the 30 s cap.
- The fix is in the guest's engine; install s162 on both PCs as usual.

### Fixed — co-op: the guest sees the host's Active Time Events (engine patch s161)
From the 2026-10-28 two-PC session (`studies/field-coop/ATE-RELAY.md`).
- **When the host opens an Active Time Event, the guest's game opens the same ATE menu.** It closes on the host's pick, then
  the guest sees the title card, the white fade and the ATE's own lines, and walks back with the host. Before, the guest
  only saw the ATE notice; its game was then carried to the next field without the scene.
- The guest presses nothing: the host chooses for both.
- Both PCs need the s161 engine. With an older guest, nothing changes.

### Fixed — co-op: the step-out follows the guest's own body when another character holds control (engine patch s159)
From the second two-PC session (`studies/field-coop/GUEST-TRAVERSAL-TWO-PC.md`, Finding 6).
- **In a scene where the game hands control to another party member, the guest now steps out too.** In Dali's inn night
  scene the game gives control to Garnet while Zidane speaks. s158 stepped out the controlled Garnet (who has nothing to hide),
  so the guest's Steiner stayed in Zidane's part beside the real Steiner. The step-out now acts on the guest's dressed body
  wherever control sits, so the guest sees Zidane there.
- Nothing changes in scenes where Zidane holds control.
- Both PCs need the s159 engine.

### Fixed — co-op: the guest no longer appears twice in story scenes (engine patch s158)
From `studies/field-coop/GUEST-TRAVERSAL-TWO-PC.md`, Finding 3 of the first two-PC session.
- **During a host scene the guest steps out on both screens.** Both copies run the scene, so the guest's character
  used to stand inside Zidane (Dali 359: two Steiners, one inside Zidane). Now, while the host is on the guest's field
  with control off and the guest's own control is off, the guest's body and its ghost on the host hide. It happens at
  once when a new line opens, else after 1.5 s, so a door's fade-in never flashes it. The guest comes back 0.5 s after
  its control returns, on a field change, or when the session ends.
- **A dressed guest sees the solo scene.** Its own screen draws Zidane in the body's place, at the body's position and
  in Zidane's own clip at the body's frame, so a guest playing Steiner watches the scene as a solo player would.
- **The host also hides the guest's ghost in its own plain scenes**, even when the guest still has control. Talking to
  an NPC, opening a chest or reading a sign keeps the guest visible.
- Not covered: party members met in free roam, a talk that turns into a party cutscene, and a scene with no line
  shorter than 1.5 s. The step-out is a pop, not a fade.
- Both PCs need the s158 engine. A guest on s157 never steps out, and a host on s157 can still show an s158 guest's
  ghost during a scene.

### Fixed — co-op: a dressed guest climbs in its own clips, and a stopped climber's ghost holds still (engine patch s157)
From `studies/field-coop/GUEST-TRAVERSAL-TWO-PC.md`, Findings 1 and 2 of the first two-PC session.
- **A guest dressed as another character climbs ladders and takes jumps in that character's own animations.** Steiner
  used to slide up the rungs standing stiff in his idle pose (the "pencil"). The engine maps each of Zidane's ladder
  and jump clips to the worn character's own: the same clip when that character has it, else its nearest plain jump.
  A character with no matching clip keeps the old idle pose. The table holds ids and frame counts only.
- **A ghost whose climber stops on a ladder stops too.** The 30 Hz position message now carries the animation frame
  (2 more bytes, no protocol bump), and the other screen shows that frame instead of looping the clip.
- The guest-traversal table in the engine is the kit's 80-row table again (the 1209 monster-patrolled ladder is
  refused in game too).
- Both PCs need the s157 engine for both fixes to show. With one PC still on s156 the pair still works, but the
  ghosts loop their clips as before.

### Added — co-op: the guest climbs ladders and takes jumps on its own (engine patch s156)
From `studies/field-coop/GUEST-TRAVERSAL.md`, rungs R0-R2.
- **A following guest can use the room's own ladders, jumps and carries**, the ones that only move the player, instead
  of watching the host climb and waiting for the follow warp. Everything else a guest presses (doors, chests, people,
  story events) is still the host's.
- **The allowlist is built from your own install.** `py -m ff9mapkit.guest_traversal --check` re-derives it (all 7
  languages) and compares it to the committed `ff9mapkit/data/guest_traversal.json`; the engine compiles the same
  table (ids, lengths and checksums only, no game bytes). At every press the engine re-checks the bytes it is about to
  run, so a mod that changed a ladder's script just keeps the old decline.
- **A host conversation that starts while the guest is mid-climb is held** and opens on the guest's screen when it
  lands, even after the host's usual hold time runs out. Teleport-to-host refuses mid-climb and says why.
- The kit's classifier (`ff9mapkit.eb.pressclosure`) now owns what "locomotion only" means; it matches the census it
  came from on every region press. The shipping filter is stricter than the census: a value the climb writes must not
  be read first by another function on any path through it, and a row may not restart or end another object, write
  save data, poll any key but the directions, or carry the guest onto ground none of the room's entrances reach where
  stepping on a spot or meeting a monster starts something. That refuses six stock rows the census allowed (two stone
  switches in 2702, one in 353, two in 2507, a monster-patrolled ladder in 1209). The deployed engine predates the last
  rule and still allows the 1209 ladder (the monster's battle is skipped on the guest's screen); s157 refuses it too.
  What still gets through, on the guest's screen only, is listed in the study with its engine follow-up.

### Fixed — co-op: the rest of the fix-first list (engine patch s154, the kit's own host code)
The second half of `studies/coop-review/REVIEW.md` section 1. Each fix has its own check: in game where the harness can
reach it, calibrated on the previous engine (or, for the number-key panel, on the previous code behind a bench lever).
- **Following no longer strands or double-loads a guest** whose own door or scene change runs at the same moment as the
  host's: a follow never writes into another scene change, a field load ends a pending follow, and the follow re-arms
  toward the host from wherever the guest landed.
- **A guest who pairs on the world map fights the host's world battles with the host's party**, not its own, with the
  levels and order the host has at that battle (the battle seats the host's party from the host's own state, never from
  the guest's last field load).
- **Leaving co-op returns a guest to where its own game was when the partner came online**, not to an older autosave.
  The guest's own game is autosaved once at that moment (Memoria's save-anywhere kind: Continue reloads that field at its
  entrance with the progress up to then). It is skipped, and the log says why, under `[SaveFile] AutoSaveOnlyAtMoogle` or
  `DisableAutoSave`, mid-event, or on a place co-op moved the guest to.
- **Turning co-op off, or the host leaving, while the guest is at the title screen** no longer pulls the guest out of
  the save or New Game it picks next.
- **A guest who leaves a battle mid-fight no longer hears the battle song over the field's own music**, warm or cold
  return; a song that was already playing when the battle began is kept.
- **The number-key battle panel keeps each number's unit and item** for as long as the list is open: a target that falls
  or an item that runs out is refused with the stock buzzer and a note, never moved onto another unit (it used to be able
  to hit the host's Zidane) or another item.
- **A PC that joined a friend no longer hosts on the friend's code.** The kit keeps this PC's own code in
  `[Netsync] HostSessionCode`, the Workspace never sends its code field when hosting, and an explicit
  `coop host <code you joined with>` dials it for that run only. An existing host keeps its code; if this PC ever hosted
  on a friend's code before, `ff9mapkit coop host --new-code --no-bridge` (then Start hosting again) mints a fresh one.

### Fixed — co-op at the session edges (engine patch s153, the bridge, `coop` setup)
From the co-op adversarial review (`studies/coop-review/REVIEW.md` section 1). Each fix has its own in-game check
(`studies/test-harness/scenarios/coop_session_edges.py` solo, `coop_session_edges_duo.py` on two games), calibrated red
on the previous engine first.
- **After the host quits, a guest's own game gets random battles and autosaves back.** The pause now needs a live host,
  not just the connection to the guest's own bridge (which stays up). The log says when it turns on and off.
- **A guest watching a battle is no longer frozen in it** when it turns co-op off, changes the link settings or stops
  following: the battle view leaves by itself.
- **A `Memoria.ini` saved with a byte-order mark no longer loses its mod list** on the first co-op setup (it used to
  load only `FF9Coop`). A BOM is kept, and an ini the old bug already split is named, with where the original list is.
- **The ending plays through on a following guest** instead of replaying its last scene three times; a guest watching
  the host's ending is not marked as having finished the game, and no achievement is filed for it.
- **Dialogue:** a guest who pauses between the host's lines keeps the host's answers (they were later auto-answered
  "No"); a stock "ask again until Yes" loop with no host answer takes the other answer, then hands the choice back.
- **Battle:** a guest pick can no longer throw or use the host's items: Throw, Item-type and Mix commands are refused
  at the host's intake and are not offered in the number-key menu.
- **A host never follows its guest**, whatever its ini says (a stale or copied `FollowHost = 1`).
- **Direct-LAN hosting restarts cleanly** when co-op is turned off and on in the same session.
- **Two connections on one session code no longer knock each other off many times a second.** The bridge backs off
  (2 s up to 30 s) and says, once, that another player or PC is on the same code, with advice for a host or a guest.
- **A partner animation this install lacks** no longer stalls the co-op update loop.

### Fixed — World tab: editing a step that is in the game, the edit cards and the game camera (a review of C12-C23)
- **A step that is in the game** (C19). Edit and Delete promote the recipe back when they close. Before, that wrote
  every step in the draft, so a step placed after the last promote went into the game too, even on Cancel. Now
  such a step opens only with nothing after the game's steps on top: the bar says to Promote or Undo them first.
- **Closing or crashing mid-edit no longer leaves the game reverted.** What the game is owed is written next to the
  draft. Closing the window waits for every job that writes (the bar's, one after another, and a card's own
  Accept, Promote or Revert promote) and then promotes the game's steps back. After a crash, the next launch
  does it when the 3D view opens, and says so.
- **Nothing changes under an open edit or a card that writes.** While an edit is open, its steps go back on top
  or the chain runs, the folder box, Rescan and the Edit the map menu wait, and no card opens but the edit's own.
  A cancel always goes to the edit's own draft. While a card's Accept, Promote or Revert promote runs, Edit,
  Delete, the menu, the view toggle, the folder box and Rescan wait. A card closed anyway waits for its write
  instead of killing it, and a card's Close is off while it writes. A job whose program cannot start ends as a
  failed job instead of locking the tab. Deleting the newest in-game step no longer reports a false error.
- **The edit cards** (C12):
  - a mountain placed on desert or snow opens again: its handles wait while the island is read, then it is judged;
  - a coast edit keeps its depth through a second read of its block;
  - a step on the river's blocks can be picked;
  - Show in game goes to the right place for a carry across x = 0;
  - a read begun before an edit (the river's, the island's), or its error, no longer decides it;
  - a sink edit's ticks neither outlive it nor are wiped mid-edit;
  - a folder change reaches every card;
  - a hand-written row that spells a default (`rot = 0.0`) opens.
- **The game camera** (C18):
  - a fog key Memoria.ini leaves out is Memoria's own default (250 / 350, not 86 / 142);
  - the fog colour comes from the WeatherColors.csv the stack gives, read as Memoria reads it (any encoding, a
    byte-order mark);
  - Home puts the camera's controls away, and the 3D view draws the last load asked, not the first;
  - the fog's GPU test measures the land, and its software twin samples where the raster does.

### Fixed — summon repaint: a third of the scenery pages were read and written at the wrong place
- `summon-reskin export-art` and `[[reskin.texel]]` now find every scenery page cell where the game actually loads
  it. Before, 943 of the 2,531 id-0 page cells (in 236 effects; 136 of the 272 pages the default surface hands
  out) were taken 380 to 1,984 bytes too early in the file. Their exported pictures came out shifted by 3 to 15
  rows, with filler rows at the top, and a repaint landed shifted the same way and overwrote the last rows of the
  cell before it.
- The cause: an effect's page data starts in one resource and continues in the next, and the game never splits a
  64x128 cell across the two; it skips the first resource's filler and starts that cell at the next resource. The
  kit read straight through the filler. Checked offline against the game's own effect plugin: the kit's offsets
  now match all 2,648 cell uploads the plugin makes over all 372 effects.
- Specs exported before this fix carry the old `expect_page_offset` on those cells and refuse to build, by name.
  Export the art again.

### Changed — summon repaint: channel D reads every draw, and a page the draws read at another depth refuses
- Channel D (`acknowledge_drawn_depth`) now reads every draw an effect makes, on the screen as well as into its
  render target, measured offline over all 372 effects and charged to the page whose bytes each draw read. Before,
  it saw only the draws into the target, and only per cell.
  `export-art --acknowledge-drawn-depth` hands out 1,665 pages in 329 effects (was 187 in 52).
- A page any draw reads at two depths is never handed out. That now holds back 41 of the 187 pages the old channel
  handed out: their bytes are also read on the screen at a second depth.
- A page the kit hands out at one depth that the effect's draws read at another (or at two) now refuses an edit at
  build time, by name: 78 pages. `acknowledge_drawn_conflict = true` lifts it if you judge your cast reads
  the bytes at the page's own depth. The scaffold marks those rows and carries the key, and its first build is
  still a no-op.
- A page read only at 15bpp is handed out as a direct-colour page, with no palette.

### Added — carry a coast across the map's edge
- "Carry a coast" can now place a multi-block carry across x = 0, where the world map wraps round: click near
  the edge and the carry's blocks fill both sides. Measured in game: the land stands whole on both sides.

### Fixed — `world-ledger` sees files put back behind it
- `world-ledger --drift` now checks the `Donor.txt` sidecars too, and judges each file by its own latest ledger row, so
  a file restored from a backup by hand shows up as stale instead of passing. The new `--repair` records those
  files again under the run that wrote their bytes; files the ledger never saw are left alone.

### Fixed — the flying gold chocobo's camera, and vehicles boarded on foot
- "As the game sees it" now frames the flying gold chocobo, the Hilda Garde III and the Blue Narciss the way the
  game does when you get aboard in play: on disc 1 the camera sits lower than it used to draw. Two new choices
  show the higher camera the game uses after feeding the gold chocobo a Dead Pepper in the air, and when the
  airship comes back from its bridge. Measured in game.

### Changed — the beach chain is a tested carry
- "Carry a coast"'s beach chain (the beach island and its chain of small islands, 4x2 blocks) is now marked as
  tested: carried by the World tab and walked in game.

### Added — change a shape that is already in the game
- Edit and Delete now work on a placed step you have already promoted into the game. The World tab takes that
  promote back out of the game while the step is open, then promotes the recipe again when you accept or cancel,
  so you no longer need Revert promote first. If the game's files changed since (another tool wrote them), nothing
  is changed and the bar says so.

### Added — the game's mist in the World tab's game view
- "As the game sees it" now draws the world map's fog the way the game does: the Mist fading the far land into
  the sky, with high ground standing out of it. A "Mist" switch shows the years without mist instead. The fog was
  measured from the game's own frames and uses your install's fog colour and Memoria.ini settings.

### Changed — "Add a mountain" offers places that work
- About half the places the mountain card offers now pass its check, up from about one in seven: it no longer
  refuses over steep ground nearby that it does not change, and it spots at once two problems with the ground round
  its foot that used to show only after the check.

### Changed — the World tab shows where a shape was refused
- A refused mountain now marks the place on the map in every case the editor was measured to meet (before, most
  of its refusals only printed a sentence).
- "Add a mountain" no longer refuses because of a tiny seam somewhere else on the island that it never touches.
- "Carry a coast" now says at once when a donor can never be carried on its own (its land fills its whole block)
  and marks the edges its land runs to, instead of refusing after a ten-second check.

### Added — edit a sunk island, a coast change or a river move
- Every step the World tab places can now be opened again with Edit, not only deleted: a sunk island (pick another
  island, or change "With its cluster" and "Allow entrances"), a coast change (another stretch of coast, another
  change, or another depth) and a river move (another free place for it). The steps after it go back on top as
  before.
- Edit opens a card only on settings the card can show exactly as the step has them; otherwise it says why, and
  Delete still works.

### Fixed — carrying a block onto the map's edge
- `world-transplant` onto an edge of the map (column 0 or 23, row 0 or 19) now checks the carried coast's
  transition tiles against the blocks across that edge too. Before, it ignored that side: a correct tile there could be reported as wrong, and
  `--redress-orphans` could change it. Carries made without `--redress-orphans` are unchanged.

### Fixed — World tab
- Clicking open sea with "Sink an island" open failed with an error instead of saying "Click an island."
- "Shape a coast" could refuse a coast change it had just made, after an Undo, as "already edited".
- A picked river move's marker was drawn in the wrong place; it is no longer drawn for a river (a click on any
  block the river changed picks it).

### Changed — edits are faster
- After you edit or delete a placed shape, islands, carried coasts and sunk islands placed after it now come back
  at once instead of being made again, unless the edit touched the ground they stand on. An edit with an island,
  a carry and a sink after it took 8 seconds instead of about 36.
- Coast changes and river moves placed after an edit come back at once too: an edit with one of each after it took
  7 seconds instead of about 50.

### Fixed — editing a shape in a recipe you opened
- Editing a step of a recipe opened with "Open…" could stop with "exit code 2" when the steps after it were
  put back. It now works.
- Clicking Edit right after Accept could stop half way on Windows while the card was still reading the island.

### Added — place forests, mountains and hills across the map's edge
- The World tab's 3D view now draws the map's east and west edges side by side where they meet, so an island that
  crosses the edge reads whole, and "Add forest", "Add mountain" and "Add a hill" can place a shape across it.
- Tested in game: a hill placed across the edge stood at the same height on both sides of it.

### Fixed — one point, one result
- `world-forest`, `world-mountain`, `world-hill` and their `world-fuse` rows now treat a centre written past the
  map's edge (x -2) exactly as the same point inside it (x 1534). Before, the two could write slightly different
  files.

### Added — change a shape after you placed it
- In the World tab's 3D view, click a forest, mountain, hill, island or carried coast you placed: the recipe bar
  names it, with Edit and Delete. Edit opens its card on its own settings, so you can drag it, turn it or retune it
  and accept again; Delete takes it out. Either way the shapes placed after it go back on top in their order.
- Shapes whose ground did not change come back exactly as they were, in a moment; the others are placed again by
  `world-fuse`. If one no longer fits on the new ground, nothing changes and the bar says which one and why.
- The recipe bar's buttons are now "Save…" and "Open…".
- Tested in game: a hill moved and lowered this way stood where the edit put it, and its old place was lawn again.

### Fixed — Promote could stop half way
- Promoting a draft after another draft of the same folder had been promoted and reverted could fail part way
  through, leaving some files written and no way to Revert. Promote now works out everything it will record before
  it writes anything, and only re-labels files the draft itself changed hands on.

### Fixed — `summon-reskin` refuses four more repaints that a scroll copy overwrites
- Six effects scroll a texture sideways with a routine of their own, not the vertical scroll the kit already
  knew. On two of them (ef226 and ef509) it rewrites the top half of `cell.s0.x448_y384` and
  `cell.s0.x512_y384` every frame, and the kit used to let you paint there. Those edits now refuse by name, and
  the bottom halves (where the copy reads from) build with a note.
- Checked against the effects run offline: every copy they execute now lands inside a band the kit knows about.
- On 8 effects the copy does not read one fixed source: it cycles through several source tiles, a different
  one on different frames, and the kit's analysis named the wrong place. The kit now carries the tiles measured
  from the copies, so the build names the cells to paint instead and notes how many tiles a cell holds.
  Checked offline: the copies' sources now match the kit's too, on every effect.

### Added — `summon-reskin` can paint what a summon's render target is drawn from
- When an effect draws into its off-screen render target, its 15bpp pages show that target, never your
  texture, so the kit refuses a repaint there and names the cells the target is drawn from. Until now, on
  20 of the 22 such refusals none of those cells could be painted: the container gives them no depth.
- The offline run now records the depth and the palette each of those cells is drawn with. Say
  `acknowledge_drawn_depth = true` with a matching `expect_bpp` on the row, and the cell builds at that
  depth; `export-art --acknowledge-drawn-depth` hands out its PNG in the draw's own palette. 14 of the 22
  refusals now name a cell you can paint.
- A cell drawn at two different depths stays refused. Checked offline: painting ef150's largest drawn cell
  changes the effect on screen, through its render target.

### Added — `summon-reskin` can decline the cells it gained from the second array
- 70 scenery cells became paintable when the kit adopted the second-array displacement, and nothing could
  contradict that if the model were wrong on your effect: the repaint would just not show. You can now turn it
  off: `export-art --readership bound` reads the cell each model's record binds, the reading the kit used before,
  and writes `readership = "bound"` into the scaffold's `[reskin]`. A gained cell then refuses with its old reason
  and says the default would have allowed it.
- The default is unchanged. The reading lives in the spec: `--readership` on `plan`/`build`/`verify`/`deploy` only
  checks it, and art exported under one reading refuses to build under the other.
- Checked offline on all 372 effects: the `bound` reading is exactly the pre-adoption surface, and ef407's cast
  spec still rebuilds the cast's bytes by default.

### Added — see the map from a vehicle as the game does
- "As the game sees it" now has a vehicle chooser: on foot, a chocobo, the flying gold chocobo, the Blue Narciss, the
  Hilda Garde III or the Invincible, and a height for the flyers. Each frames the map the way that vehicle's camera does
  in the game, read from your own `TransportControls.csv` and Memoria.ini.
- Checked against in-game screenshots aboard the boat, a chocobo and the airship.

### Added — carry whole multi-block islands from the World tab
- "Carry a coast" now offers multi-block islands beside the single coastal blocks: the comma (2×3), the crystal reef
  (2×2), the terminus pair (1×2) and the beach chain (4×2), the only stock rects that hold every island they touch
  whole. Pick one and a turn, click open ocean, and the rect fits the click; `world-transplant` checks it and Accept
  carries it into the draft. Islands not yet walked in game are marked "new".
- `world-fuse`'s `[[transplant]]` row takes `size`, and `world-transplant --report-json` names every block a
  multi-block carry fills.
- Tested in game: the party stood on the carried comma at the predicted height (9.55), where it had been in open sea.
  The crystal reef (9.27) and the terminus pair (5.04) were walked the same way and are no longer marked "new".

### Changed — `summon-reskin` refuses a 15bpp repaint that can never be seen
- Once an effect draws into its off-screen render target, Memoria reads every 15bpp page from that target, not
  from the texture data. Measured over all 372 effects: all 22 cells the `direct15` export offers are in such
  effects, so a repaint there builds, deploys and never shows as painted. Three earlier casts agree.
- The build now refuses that edit by name. It says whether the cell's own bytes reach the screen another way (on 8
  of the 22 the target's own drawing reads them, so they show as palette indices) and names the cells that draw the
  target. The export scaffold says the same before anyone paints, and the build report lists it.
  `acknowledge_render_target = true` lifts the refusal.

### Added — see the map as the game's camera does
- "As the game sees it" on the World tab's 3D page frames the picked point the way the game's own camera would for
  the party standing there: its distance, height and field of view from the engine's tables and your Memoria.ini
  `[Worldmap]` settings. Click to stand the party elsewhere, drag sideways to turn the camera; "Free view" goes back.
- Checked against nine in-game screenshots: it lands within the game's own small camera-height easing.

### Fixed — the 3D view and `world-render` showed the world mirrored
- Both drew the map as a mirror image of the game (east and west swapped). They now use the game's own handedness.

### Added — raise a hill from the World tab
- "Add a hill" (in "Edit the map"): click a deployed island's lawn, drag it, and set its height and radius. The ghost
  is the very hill `world-hill` will make, and its slope and height limits show while you drag; `world-hill` checks
  the rest, and Accept raises it in the draft.
- `world-hill --report-json`, and `world-hill`'s refusals now say where (the World tab marks them on the map).
- Tested in game: the party stood on the hill's top at the predicted height (7.32, on a lawn at 3.20).

### Changed — `summon-reskin`'s scroll-copy notes follow what the screen actually sees
- Memoria refreshes a decoded texture only when a write starts in that texture's own column, so an effect's
  per-frame scroll copy into the second column of an 8bpp page can run and never reach the screen. Measured over
  all 372 effects: of the 115 copies, 103 are always seen, 9 freeze at one frame, and 3 are never seen.
- On a copy that freezes or is never seen, painting its source no longer promises "it also appears there,
  scrolling": the build note and the export scaffold say what happens instead.
- On a copy that is never seen, the refusal to repaint its destination keeps its key but no longer says the paint
  can't show: the screen keeps what that band held before the copy, so a repaint there does show, held still.
  The one editable cell this affects is ef499's `cell.s0.x512_y256`.

### Added — move the river from the World tab
- "Move the river" (in "Edit the map"): the card finds where the carried river stands, a click picks where it goes
  (only the river's own placements are offered, each marked free or held), and `world-river` checks it; Accept moves
  it in the draft.
- `world-river --move-from DX,DZ` moves the verb's own river: the new placement is judged as if the old river were
  gone, and the old one is taken out only once every check passes, so a refused move changes nothing.
  `world-river --report-json` writes the verdict, and `world-fuse`'s `[[river]]` row takes `move_from`.
- Tested in game: the river moved one block north; its old ground is open sea and its new ground is walkable at the
  predicted height.

### Fixed — world drafts and their ledger
- Promote now carries a draft's deletions into the live folder (and Revert restores them). Before, a removal made in
  a draft never reached the game.
- Promote keeps the verb that wrote each file in the folder's ledger, so a promoted river can still be moved or
  removed by `world-river`. Undo and Redo keep the draft's ledger in step with its files.
- When `world-river` meets its own earlier river, its message names where that river stands.

### Changed — one handle table for the relief verbs
- `world-forest`, `world-mountain` and `world-hill` declare their shape flags once (`ff9mapkit/world/handles.py`):
  the command line, `world-fuse`'s `[[forest]]`/`[[mountain]]`/`[[hill]]` rows and the World tab's cards all read the
  same table, so a flag, a row key and a card's limits can no longer drift apart. The flags themselves are unchanged.

### Added — carry a coast from the World tab
- "Carry a coast" (in "Edit the map"): pick one of the qualified coastal blocks and a quarter turn, click an
  open-ocean cell, and the block's own land stands there; `world-transplant` checks it (and the ghost moves by the
  shift it chose), and Accept carries the block, whole, into the draft.
- `world-fuse` has a `[[transplant]]` table (cell, donor, rot) that runs `world-transplant` itself, the recipe's row
  for a carry. (`[[placement]]`, the fused layout, refuses some carries the single-cell command makes.)
- `world-transplant --report-json` now writes a carry's verdict too (its shift and gates).
- Tested in game: the party stood on the carried island at the predicted height (3.738), where it had been in open sea.

### Added — mint a new island from the World tab
- "Add an island" in the 3D view: click open ocean and the island's own coastline stands there (the one the mint will
  build); drag it, and set its radius, lobes, height, ground and shape (with "New shape" to roll another). It refuses
  at once over real land or coast, or where another edit already holds the ocean. `world-island` checks it, and Accept
  mints it into the draft. It is an `[[island]]` row of the recipe.
- `world-island --report-json PATH` writes the mint's verdict as JSON.
- Tested in game: the party stood on the new island at the predicted height (3.199 against 3.200), where before it
  had been in the open sea.

### Changed
- The World tab's map tools (forest, mountain, island, coast, sink) sit in one "Edit the map" menu on the 3D view's
  bar, so the bar fits narrower windows.

### Added — shape a coast from the World tab
- "Shape a coast" in the 3D view: click near a real island's cliff or beach, and the lawful window there is drawn.
  Only the morphs that pass there are offered (push a cliff out, a headland, a bay; move, reshape or slide a beach),
  and the depth stops at the deepest the window takes. `world-transplant --in-place` checks it, and Accept writes it to
  the draft on disc 1 and on disc 4. A block already edited in the draft or the mod stack is not offered.
- `world-fuse` has a `[[morph]]` table (cell, verb, window, depth), so a coast morph is a recipe row like the others.
- `world-transplant --report-json PATH` writes an in-place morph's verdict as JSON.
- Tested in game: a cliff pushed out 2.5 units; the party stood on the new land at the predicted height (4.219).

### Added — sink an island from the World tab
- "Sink an island" in the 3D view: click a real island and its outline shows where the sea will close; its verdict
  shows at once (sunk whole, its land only, or with the islands its water joins; an island with an entrance needs
  "Allow entrances"). `world-sink` checks it, and Accept writes it to the draft on disc 1 and on disc 4. It is a
  `[[sink]]` row of the recipe, and Promote takes it into the game.
- The island list takes about three minutes to read the first time and is kept in the kit's cache afterwards.
- `world-sink --report-json PATH` writes the verdict as JSON. `world-sink --list` rows now carry each island's outline.
- Tested in game: the island was gone after the promote and the reload, and the party stood in open water where it
  had been.

### Fixed
- Promoting a draft whose edit lands on blocks the live folder had no files at (a sunk stock island) wrote the
  files but then failed to save its record, so it could not be reverted. The record is now always written.

### Changed — `summon-reskin` refuses a repaint the effect overwrites every frame
- Some stock summons animate a texture by copying one band of VRAM onto another every frame. A repaint
  inside such a band builds, deploys and verifies, then never shows. `summon-reskin build` and `plan` now
  refuse an edit that changes a texel there, by cell name, and say which cell the band is copied from:
  paint that one instead and the edit shows, scrolling. An edit outside the band builds as before.
- `acknowledge_scroll_blit_destination = true` on a row lifts the refusal, for when you judge the copy is
  not running while your cell is drawn. Painting the cell a band is copied from is never refused; the
  build says where the edit will also appear.
- `export-art` records the bands per cell in its manifest and prints them, with the remedy, on the
  scaffold row before you paint. No picture is withheld.
- 88 exportable cells across 20 effects are affected, including Phoenix's fire-field cell `(704,256)`.

### Fixed — the hybrid summon lane checks the effect plugin before arming
- `summon-deploy --arm` now hashes the install's `FF9SpecialEffectPlugin.dll` (x64 and x86) and refuses to arm
  `[SfxHybrid]` unless it is the build the hybrid drive's native memory offsets were taken from (the Steam release,
  linked 2016-10-19). On any other build the drive would read, and write 4 bytes, at addresses that mean nothing.
  The refusal says which arch and hash it found and points at `lane = "overlay"`, which needs no engine and reads
  no native memory. Nothing is written when it refuses, not even the summon's model and sequence files.
- A GOG or updated plugin that differs from the Steam release is refused the same way. The known builds are listed
  in one place, `ff9mapkit/sfxplugin.py`.

### Added — the World tab's recipe: undo, redo, save and open
- A "Recipe" bar above the forest and mountain cards lists the draft's edits as a `world-fuse` recipe: each Accept is
  one `[[forest]]` or `[[mountain]]` row, built from the very command it ran.
- Undo and Redo walk the edits, restoring each one's files exactly (no carve re-runs). An edit already promoted into
  the game is not undone here: Revert promote first.
- "Save recipe…" writes the rows as a TOML file; `ff9mapkit world-fuse <recipe> --mod-folder <folder>` composes it to
  the same bytes (checked on a real island: 1,531 files identical). "Open recipe…" composes a recipe into a fresh
  draft, one row at a time, so each row can be undone.
- `world-fuse` rows may carry `step = N`, which keeps the order edits were made in (a recipe without steps composes as
  before), and a `[[sink]]` row runs `world-sink` with its disc-4 replay.
- The mountain card's placement check now also refuses a rim over open sea inside a deployed block, as the carve does.

### Added — place a mountain from the World tab's 3D view
- "Add mountain" sits beside "Add forest" in the 3D view and works the same way: click where the massif goes, drag
  its ghost, and set which of the seven qualified stock massifs to carry, its angle, its spread (up to ×1.5) and its
  rock height (up to ×2.0, held at ×1 for a massif with falls on its face). The ghost stretches as the carve does.
- A chip names the ground the massif stands on at home and the ground under the ghost, and warns when they differ:
  the carry is lawful there, but its foot meets a ground it never meets in stock. The command speaks the island's
  own ground (`--ground`).
- While you move it, the placement rules are checked at once (the island blocks its span needs, the edge of those
  blocks, anything but plain ground under its rim, the peak cap) and match `world-mountain`'s own on 60 of 60 spots
  of a real island. When you let go the tab runs `world-mountain --dry-run`; Accept writes it into the same draft
  the forest uses, and Promote takes it into the game.
- A mountain placed in the tab writes exactly the bytes the same command typed by hand writes (on a real island:
  1,719 files identical). Tested in game, promoted and reloaded: the party stood on the carried rock at the
  predicted height (15.523 against 15.521), and beside it on the apron (2.867 against 2.868).
- `world-mountain --report-json PATH` writes the verdict as JSON, and its refusals now say where they fail (the
  footprint, the span, the missing blocks, the hole, the geometry, the zip, the apron, the peak, the probes), with
  the printed text unchanged.

### Added — promote a World tab draft into the game
- The forest card's draft row has "Promote": after a confirm it writes the draft's edits into the live mod folder.
  Each file is backed up first, the disc-4 mirror runs, and the blocks are snapshotted so "Revert promote" puts the
  folder back exactly; the edits then stay in the draft. Promote refuses, writing nothing, when a file it would write
  changed in the folder since the draft was made (another deploy wrote it).
- `ff9mapkit world-promote <draft>` is the command behind it (`--revert`, `--dry-run`, `--report-json`).
- In a development checkout, "Show in game" makes the running game re-read the world map (a quick trip through a
  bench field and back, no relaunch and no engine change) and puts the party at the edit (`tools/world_reload.py`).
  Tested in game: the party stood on the promoted forest at the predicted height after the reload, and on the old
  grass again after a revert; about 13 seconds from Promote to the edit on screen.

### Added — place a forest from the World tab's 3D view
- In the 3D view, "Add forest" opens a card under the map. Click where the forest goes and a ghost of the canopy
  stands there; drag it to move it, and set its angle, its spread (up to ×1.5, the widest judged in game) and which
  stock canopy to carry (only the catalogue's qualified ones are offered).
- While you move it, the footprint rule is checked at once: on rock, a stamped tile, the coast or off the island the
  ghost turns red with marks where it fails, and nothing runs. When you let go, the tab runs `world-forest
  --dry-run` and shows its verdict, the carve's own numbers when it passes or the refusing rule and marks where it
  refused.
- "Accept into draft" runs the same `world-forest` command into a draft: a copy of the folder's world files kept
  outside the game folder, which the game does not load. The view then draws the draft in place of its folder.
  "Copy command" copies the command, and "Discard draft" deletes the draft.
- The tab runs the command itself, so a forest placed in the tab writes exactly the bytes the same command typed by
  hand writes (checked on a real island, 1,531 files identical). Tested in game with the draft loaded: the party
  stood on the new canopy at the predicted height, within 0.003 units.
- `world-forest --report-json PATH` writes the verdict as JSON beside the unchanged printed text: whether it passed,
  the carve's report, the files written, and on a refusal the rule, its message and the world points where it fails.

### Added — the World tab shows the map in 3D
- The World tab has a "3D view" button. It shows the whole overworld as the game loads it: every mod folder in
  `Memoria.ini`'s FolderNames in priority order, each block file from the first folder that has it, stock land
  under them, open sea round them, and the parts a donor brings along. A file the game cannot read is drawn the way
  the game draws it, as stock. "Only this folder" shows one folder over stock instead, to preview a folder the game
  does not load. A caption names the folder order it drew. Tested in game with two extra folders on top: the party
  stood at the height the view predicted at all four test points, including where the top folder's file was
  unreadable. Drag to orbit, right-drag
  to pan, use the wheel to zoom, and press Home to re-frame; a selected block opens the view centred on it.
- It draws with the same rules as `world-render` (unlit, nearest-texel, sea at its first frame, the same back-face
  cull), and its stills match `world-render`'s at the six committed bench cameras, apart from one-pixel differences
  at texture and triangle edges.
- It is read-only. The map loads on the first click, in about five seconds. On a display without OpenGL (a remote
  desktop, a headless run) the page says so instead of showing a blank view.
- Click the map to pick a point: a pin marks it, and the details strip shows its world, block and cell coordinates,
  the ground the engine puts you on there (height, terrain type, whether you can walk it, the forest canopy's sink),
  a warning where walkable ground is stacked, which mod folder the game takes each file from, the last kit verb
  that wrote the block, and the nearest landmark. "Copy position" copies the point for the debug menu's teleport.
- In a development checkout, "Teleport game here" moves the party in the running game to the picked point through
  the test harness (`tools/world_teleport.py`). Tested on three landmarks: the party landed within 0.004 units of
  the pick, at the predicted height.

### Fixed — no sky showing through the sea at a cove's inner corner on `world-island` islands
- An island with a concave bend in its coast (a cove or notch) showed small sky-coloured wedges in the water at the
  inner corner, below the cliff wall. The mint removes the deep-sea sheet under the land so boats cannot sail through
  it, and it judged "under land" by a triangle's three corners. At a cove's inner corner all three corners of a
  sea triangle can sit under the two walls while its middle is open water, so that water was removed too.
- A sea triangle is now removed only when its whole area lies under land. In a sweep of 20 test islands, 8 had these
  holes before the fix and none after; only the sea files of islands with a concave corner change, never the land.
- Islands deployed before this fix keep their holes until they are minted again.

### Changed — the mountain carve keeps a donor's own near-vertical walls
- The carve refuses any new triangle that faces down, because on the world map that usually means a flipped triangle:
  a see-through hole, and ground the party cannot stand on. But the shipping map itself has near-vertical walls that
  lean past vertical by a fraction of a degree (55 of disc 1's 83,937 ground triangles), and a carried mountain brings
  its own along. comp10, a grass massif, was refused for two of them.
- A carried triangle is now kept when it was copied unchanged from the donor, already faced down at home, and leans
  past vertical by no more than ny -0.02 (about 1.15 degrees). Each one kept is named in the log. Anything the carve
  flips, and any steeper overhang, is still refused.
- Every catalogued donor writes the same bytes as before. comp10 now carries offline at all 6 test angles (with its
  forest canopy) and walked in game with it; it is not catalogued yet.

## [1.0.0b22] - 2026-10-23 — Play the story together, and a world map that changes with it

> Re-cut of the never-published 1.0.0b20 and 1.0.0b21: their tags' CI runs failed on the bare Ubuntu box (no FF9
> install, no Qt) and nothing shipped under either. Same content, plus the portability fixes listed under Fixed below.

### Fixed — what the release CI's Linux runs of this release caught
- `world-entrance --fresh`'s discard warning no longer crashes when no FF9 install is found; it has nothing to
  warn about, like its sibling check.
- The in-game test harness on Linux and macOS: a dead run's lock is now recognised as dead (every process used to
  read as alive there), and creating a test instance says plainly that it needs Windows instead of failing on a
  missing `cmd`.
- Tests that need the FF9 install, the extracted templates or Windows now skip with a reason on a machine without
  them. The overworld mint checks compare exact bytes only where the C math library matches the one they were
  pinned on, and compare shape and values at a 1e-6 tolerance everywhere else.
- The world-map co-op duo bench no longer gives up on its host's fight while the host is still waiting, by design,
  for the guest's battle menu: the wait is timed, so the 120-turn "cannot win" cap no longer counts those turns.

### Fixed — the sound-effect memory leak: the engine bundle ships a leak-fixed `SaXAudio.dll`
- Stock Memoria's audio plugin (its July-2025 `SaXAudio.dll`) leaked about 0.7 MB of memory per sound effect
  played, so menu-heavy and battle-heavy sessions grew without bound. The b22 engine bundle carries
  `SaXAudio.dll` built unchanged from Memoria's own upstream fix (commit `5b49756c`, MIT) for both x64 and x86.
  Measured on a sound-effect bench, memory growth fell from 0.71 MB/s to 0.003 MB/s, and repeated choice
  menus no longer grow either. The plugin's interface is identical to stock, so nothing else changes.
- `ff9mapkit setup --install-engine` (and the Windows installer's engine task) now installs a bundle's
  `Plugins/<arch>/SaXAudio.dll` into each arch's `FF9_Data/Plugins`, backing up the stock one to
  `dwix-engine-backups/<timestamp>/<arch>/Plugins/` first. A bundle that carries the plugin for only one arch
  is refused before anything is written; an older managed-only bundle still installs as before.
- For developers: `tools/build_saxaudio.py` builds the plugin from the pinned upstream source and installs or
  restores it on a dev install behind the same backup and SHA checks as `build_memoria.py`.

### Added — co-op: the guest follows the host's conversations (custom engine s84–s85, s95–s99)
- When the host talks to an NPC or uses a save moogle, a following guest sees the same scene on their own screen,
  and only the host's presses turn the pages and pick the choices (s84 lockstep, s85 talk relay, s96 the host
  decides). Scenes that wait on a button press rather than a text window, such as a save moogle's menu, answer to
  the host's press too (s99).
- Co-op no longer snaps or pins the guest to the host when a conversation starts; the guest stays where they
  stand (s95).
- A guest who watched the host's battle returns to the field where they stood, the way a normal random battle
  returns, instead of re-entering the room (s97).
- The host's dialogue presses ride on every state update, so a lost packet heals instead of dropping a line
  (s98). This moves co-op to protocol v14: both players need the b22 engine bundle, and mismatched engines
  refuse to pair.

### Added — co-op: the guest fights from FF9's real battle menu (custom engine s100–s121, s131–s137, s143)
- Inside the host's battle the guest gets the stock command, ability, item and target menus for the party
  members they command, filled from the host's party: its commands, learned abilities, MP and items (s100–s102,
  s106–s107; `[Netsync] GuestStockMenu`). The host checks every guest command, and the guest can never act for
  the host's own party members (s100–s101).
- The guest sees the battle open the way the host's did, the victory poses and camera, the host's reward screen
  (it moves when the host's does, and nothing is written to the guest's save), running away with the host's
  "dropped gil" figure, and defeat; the guest leaves the battle with the host (s103–s105, s108–s109, s111,
  s115–s117).
- The guest sees the real attack, spell, item and enemy animations. Damage numbers, flinches and deaths wait for
  each animation's hit, and trance changes at the right moment; an action with no animation to replay falls
  back to one stock clip (s133–s137).
- Timing is fair to both players: in Wait mode the host's gauges freeze only while the guest is in a submenu, as
  for a local player (s113); the host holds its gauges while the guest's screen is still loading the battle
  (s114); and a party member the host's menu took while the guest stalled is handed back once the guest is live
  again (s110, s118).
- A dropped connection no longer throws the guest out of the fight: the session waits for the host for up to
  `[Netsync] SessionGraceMs` (default and maximum 40 seconds) and resumes the same battle (s119–s120, s131–s132).
- The guest never commands the character the host walks as: when the story puts the host's leader in one of the
  guest's party positions, the guest gets the next member instead (s143).
- A following guest still has no main menu, but pressing for it now plays the refusal sound (s121).

### Added — co-op: the guest appears as the party member they command (custom engine s139–s141)
- With `ff9mapkit coop host --ghost-as auto`, the guest appears as the first party member they command, on both
  screens: the guest's own game now dresses its player from the host's pick, with footsteps, held props and
  lighting (s139–s141). A guest who only spectates appears as a moogle.
- Blank, Marcus, Cinna and Beatrix now appear in their own models, and `--ghost-as` also takes `moogle`,
  `cinna`, `marcus`, `blank` and `beatrix`.
- `--ghost-as` is now the host's setting; a joining guest normally leaves it `off` (a guest's own
  `[Netsync] SelfDress=0` keeps their own model).

### Added — co-op on the world map (custom engine s144, s145)
- On the world map the host drives: a following guest waits where they stand and rejoins the host at the next
  field the host enters (s144). The `~` debug menu's "Co-op: release world freeze" lets the guest walk again
  until the next load.
- When the host fights on the world map, the battle plays on the guest's screen too, and the guest returns to
  the world map where they stood (s145).

### Changed — `ff9mapkit coop` and the Workspace Co-op tab follow the new co-op engine
- **The Co-op tab is redesigned around playing the story together.** It asks first whether this PC is the
  host (who plays their own save) or the guest (whose game follows along), then how the two PCs connect, and
  shows only that side's settings. The host sets which party positions their friend commands, what the friend
  appears as, and how long a guest turn may pause the gauges. The guest gets no settings, just what following
  means: pulled along between screens, conversations in step, battles from FF9's own menu, no saving while
  paired. A PC already in a session opens on its real role, and the old meeting-room status and the separate
  "play style" card are gone.
- **A host can no longer be set to follow its guest.** The tab used to offer "Follow the host" to both sides,
  and a host that ticked it chased its following guest between two screens every few seconds. Joining now
  always follows and hosting never does, and `coop host --follow-host on` is refused with an explanation.
- `coop host|join` help, `coop show` and the Co-op tab describe the new behaviour (the world map, the leader
  rule, who `--ghost-as` dresses), and the tab's outfit list gains the moogle and the four new models. The Co-op
  and Setup engine rows turn amber when the installed engine is older than the current co-op engine.
- The co-op bridge now time-stamps its lines and keeps one log per run under
  `%LOCALAPPDATA%\ff9mapkit\bridge-logs\` (`--bridge-log FILE`). A game that stops sending for 10 seconds
  (`--hang-after`) is logged, and `--hang-dump` (off by default; a dump is 1–3 GB) also saves a memory dump of
  the hung game for a bug report.

### Added — an early in-game Journal menu, off by default (custom engine s81, s82, s150)
- The engine bundle carries an early Journal that takes Folklore's seat in the main menu (s81), with a Story
  tab: a "Now" banner naming the current main-story objective and the list of story sections, unreached ones
  shown as "????" (s82).
- It is not finished, so it ships off: the main menu stays stock unless you set `[Journal] Enabled=1` in
  `Memoria.ini` (s150). The kit's journal catalog and `ff9mapkit journal` are unaffected.

### Added — a desert crag with its scrub canopy: `world-mountain --donor 14-15,3`
- comp26, a small desert crag, is now a catalogued massif donor (`desert-scrub`). At home its rock rises from a walled
  scrub canopy, and carrying the rock alone left a vertical step the seam could not close. Its catalogue entry now
  carries the whole canopy, walls and all, as the mountain's floor, so rock and canopy stand on one level foot.
- Proven in game (77/77 checks at 0, 90, 200 and 270 degrees) and passed by the owner's eye. The party sinks into the
  carried canopy exactly as into stock forest and walks across it to the rock.
- No code change was needed: the catalogue entry's floor names the canopy, and `world-mountain` / `world-fuse` hand
  it to the carve. Mint `world-island --ground desert --radius 55`, then `world-mountain --donor 14-15,3 --ground desert`.

### Added — a snow mountain: `world-mountain --donor 8-10,0-1` carries comp9 with its inlet floor
- comp9, a coastal snow ridge, is now a catalogued massif donor (`snow-ridge` in `world-donors --class massif`). It
  carries its rock, a 2-triangle rock plate, and the snow floor of its inlet, so the rim closes across the inlet's
  mouth. Proven in game twice (58/58 checks each) at 0, 200 and 270 degrees, and passed by the owner's eye.
- `world-mountain` and `world-fuse` now hand a catalogued donor's alcove (a cave or inlet floor) to the carve. Uaho's
  alcove is the same as before, and donors without one carry none, so every other donor writes the same bytes.
- The ridge is large: mint `world-island --ground snow --radius 88 --lobes 2` (a one-lobe island this big fails the
  coastline shape check), then `world-mountain --donor 8-10,0-1 --ground snow`. Some placements refuse on one
  near-vertical stock rock face; try another `--near`.

### Fixed — no white sliver where a mountain's rock plate is carried
- A carried rock plate takes its texture from the rock around it. For comp9 it reached past that rock into the next
  painted patch of the atlas: a pure-white gutter line on the Moguri atlas, which showed in game as a white
  triangle at the back of the inlet. A plate now stays inside its surrounding rock's patch. Uaho's plates were
  already inside it, so they are unchanged (every catalogued donor writes the same bytes).
- The mountain carve's texture check now also refuses triangles that sample those white gutter texels. No stock
  ground triangle on disc 1 does.

### Changed — the mountain carve can bring a snow massif's inlet floor, and its rock plugs are judged by their own rock
- `carve_mountain`'s `alcove` spec takes an optional fourth element naming the floor's topographs. The default is
  grass, so Uaho's alcove reads as before. A snow massif's inlet floor rides with `(27,)`.
- The aperture-plug check required a plug to sit in the grass-world rock band of the texture atlas. Rock is painted
  from a different band in each biome, so a plug now also passes inside the band its own donor's rock uses.
- Every catalogued donor writes the same bytes as before (all 44 files checked). comp9, the snow massif this was
  built for (`studies/terrain-malleability/mountaindonors/INLET.md`), has since been proven in game and catalogued:
  see "a snow mountain" above.

### Fixed — `world-rim-retile` and `world-coastnav` now copy their changes to disc 4
- Every other world-override command copies what it writes to the disc-4 tree, so a custom island also exists on
  disc 4. These two did not. `world-rim-retile` never copied, and `world-coastnav` copied only when given
  `--mirror-disc`. Their `[[rim_retile]]` and `[[coastnav]]` rows in a `world-fuse` recipe never copied either.
- So after an island carry, which does copy, a rim retile fixed the shallow-water seams on discs 1-3 only, and
  disc 4 kept the seams. A coastnav restamp that stops boats at the cliffs did the same, so on disc 4 boats could
  still sail through. Reproduced on a scratch folder: the retile left disc 4's Sea3 and Sea5 files behind, and the
  stamp left all five Sea files behind.
- Both commands now copy the files they wrote, the same way the other commands do: only those cells, and only where
  the cell's stock ground is the same on both discs. `--skip-mirror` opts out, and a dry run writes nothing.
  `--mirror-disc` still works but is no longer needed for disc 4. Run on a Path D world (disc 9), they still never
  write a real disc. Checked offline only, not yet in game.

### Fixed — a hill fits beside the `world-river` island's bank
- `world-hill`'s check for open seams counted every open seam within its radius + 4 units, including seams the
  island already had. On the river island at 512,128, where the grass edge meets the carried river bank, a hill
  centred at (31,-826) or (30,-824) was refused for 9 or 13 such seams.
- It now counts only seams the hill opens, as the `world-forest` and `world-mountain` checks do. The island's own
  open seams are listed, not refused. A seam the hill moves still counts as the hill's, even when it was already
  open. Checked offline only, not yet in game. Where `world-hill` already worked, it writes the same bytes.

### Fixed — relief commands no longer rewrite blocks they leave alone
- `world-forest` and `world-mountain`, and their `[[forest]]` / `[[mountain]]` rows in a `world-fuse` recipe, read
  every block around the spot and write each one back. On land that carries stock pieces, such as the `world-river`
  island, they rewrote blocks they had not changed: the forest in the `[[river]]` + `[[forest]]` recipe wrote 8
  Terrain files where 2 hold the forest.
- The other 6 differed from the river's files in one value per vertex, a tangent component the game does not draw
  with, which the commands rebuilt instead of copying. They now copy it, so a block the change leaves alone keeps
  its exact bytes and is not written, and the deploy ledger keeps it under the step that wrote it. The recipe's
  forest now writes only its 2 blocks. Checked offline only.
- On islands minted by `world-island` the written bytes are the same as before.

### Fixed — a forest fits on the `world-river` island
- `world-forest` could not place a forest anywhere on the river island at 512,128, and the `[[river]]` +
  `[[forest]]` recipe in `world-fuse` failed the same way. Both refusals were about the island, not the forest.
- The ground check that `world-forest`, `world-mountain` and `world-hill` run before writing tested the land without
  the river's own water pieces, so it reported the river channel as a place the player would fall through. It now
  reads every piece the island has deployed, as the game loads them, and refuses only spots the change itself
  leaves without ground. Spots the island already had are listed, not refused.
- `world-forest`'s check for open seams around the new forest also counted a seam the island already had. It now
  counts only seams the forest opens, as `world-mountain`'s check already did.
- `world-forest --near 49,-824` on the river island now places the forest at (44,-824). Checked offline only, not
  yet in game. Where these commands already worked, they write the same bytes as before.

### Fixed — `world-forest`, `world-mountain` and `world-hill` work across the world's seam
- The three relief commands, and their `[[forest]]`, `[[mountain]]` and `[[hill]]` rows in a `world-fuse` recipe,
  refused any island within reach of the world's seam (the edge between columns 23 and 0, at x 0 / 1536). The
  `world-river` island at 512,128 straddles it, so nothing could be built on that island.
- They now read an island across the seam whole, in one piece, and write each block back to the file the game
  loads (column 23, never a column -1 file the game would never read). This is the same approach `world-island`
  has used since it learned to mint across the seam.
- The centre and teleport point they print are always inside the world (x 0 to 1535), even when the carve stands
  on the seam.
- Away from the seam nothing changes: the same reads and the same written bytes.

### Added — a river in a `world-fuse` recipe
- A `[[river]]` row (`donor`, `at`, `area`, `apron`) puts a stock river on a new island as part of a composed world.
  It runs the same steps as `world-river`, so it writes the same files: checked byte for byte at the in-game
  placement, all 264 files on both discs.
- It runs with the island rows, before mountains, forests and hills, so those can then be built on the river island.
  `at = "auto"` works only on a dry run, so a recipe always lands in the same place when run again.
- `world-river --remove` can take out a river that a recipe deployed. The deploy ledger now records which command's
  steps wrote each file, not just which command was typed.
- A dry run of a recipe now explains why a mountain, forest or hill row cannot find an island that an earlier row
  of the same recipe would have built.

### Added — `world-river --remove`: take a river back out, or redeploy it in the same place
- `py -m ff9mapkit world-river --mod-folder FF9CustomMap-world --at 512,128 --remove` takes out the river deployed
  at that placement, on disc 1 and on the disc-4 mirror. Run the ordinary command again to redeploy it in the same
  place. Before, the command refused its own earlier deploy there, and the only way back was deleting files by hand.
- It removes only files the mod folder's deploy ledger says `world-river` wrote there, and only while their bytes
  are still the ones it wrote. Each file is copied aside as `<name>.bak-<time>` first, and each removal is written
  to the ledger (`world-ledger` shows it as REMOVED).
- It is all or nothing. A hand-edited file, a file from another command or another placement, or a file the ledger
  has no row for stops it with `R1` before anything is deleted. Other mod folders in the stack are never touched.
  `--dry-run` lists what would go, and `--skip-mirror` leaves disc 4 alone.

### Added — `world-river`: carry a real river onto a new island in one command
- `py -m ff9mapkit world-river --mod-folder FF9CustomMap-world --at 512,128` carries the lowland river, its bridge,
  its cove and the island in the cove onto open ocean and grows a kit island round them. That placement is the one
  played in game. `--at auto` finds the nearest open-ocean spot that no mod folder in the stack already overrides.
- `--dry-run` runs every check, including the check of the written files: it writes the island to a temporary
  folder outside the game, checks it there, prints the result and deletes the folder. A real run deploys exactly
  those checked files, with the deploy ledger and backups, and mirrors them to disc 4. On the proven placement the
  132 files were byte for byte the ones the in-game test used, until the cliff-top fix below changed the kit
  island's edge.
- It refuses rather than overwrite, and names the check that failed: a placement off the 4u water grid or not a
  whole map block, a map cell another mod folder already overrides on disc 1 or disc 4, or a failed geometry or
  water check.
- The river's source ends in open lawn, and the command warns and prints where. The warning used to suggest putting
  a mountain there with `world-mountain`; it no longer does. A mountain the river was not born at is not how the
  original map looks, and `world-mountain` cannot seat one that close to the banks anyway. The warning now says to
  leave the lawn as it is: a `world-forest` canopy does not fit on this narrow island either.

### Fixed — kit islands no longer show a streaked grass band along the top of their cliffs
- A few grass triangles along every minted cliff's top edge stretched one line of the grass texture across
  themselves, and in game they read as a streaked band along the lip. The islands already in the overworld folder
  carried 23 of them; the river carry's island carried 12.
- The kit now cuts the cliff's top edge where it crosses the grass grid and splits the edge grass along the same
  lines, so every grass triangle shows its own square of the texture at full detail. This is how the original map
  builds its cliff tops.
- Only the edge changes: the rest of the island's grass and its meadow patches stay exactly as before, the cliff
  rock keeps its own texture, and `world-forest`, `world-hill` and `world-mountain` carve the same places the same
  way.
- A new check, `lip_streaks`, counts any streaked triangle a mint makes. Islands already in the game keep their old
  edge until they are minted again.

### Fixed — coast morphs no longer leave streaked grass where they refill the cliff top or a beach's berm
- `--cliff-headland`, `--cliff-bay`, `--cliff-lobes` and the seaward `--beach-slide` refill the grass they move with
  new grass, and that refill had the same fault: a grass triangle crossing the grass grid could stretch one line of
  the texture across itself. Six of the windows `world-morphs` lists as ready to deploy had one such triangle; a
  sweep over every depth those windows build at, composed lobes included, found 58.
- The refill is now cut along the grass grid like a minted island's edge. The cliff wall, the moved beach band and
  the original grass beside the refill are split at the same points without changing how they look, so no gap opens
  between them. Grass along a map block's edge is never split, because the neighbouring block shares that edge.
- Every window `world-morphs` lists still builds at the same depths. Morphs already deployed keep their old refill
  until they are deployed again.

### Changed — the river carry also refuses map cells another mod already overrides
- The river carry's cell check now reads the mod folder as well as the original map. If another deploy already
  overrides a target cell, the check fails and names the files. Before, a cell counted as free whenever the original
  map had open sea there.
- The carry has now been tested in the game: the river, its bridge, the cove, the beach and the island are walkable
  and sailable where the kit's own simulation said they would be. The lowland river is now a `qualified` donor in
  the catalog.

### Added — `world-render --mod-root`: render a build that never went into the game
- `world-render --mod-root DIR` reads overworld overrides from any folder laid out like a mod folder. The folder can
  be a scratch build outside the game, and `--stock` still fills in the real map around it.
- A render across the world's seam (between columns 23 and 0) now shows the whole site. Before, the columns past
  the edge were dropped.

### Added — the river carry written out and checked from the files (the fourth piece of `world-river`)
- The kit can now write the whole river carry to a scratch folder and check the written files:
  - every map cell points at a map piece that has all its parts, and nothing from that piece shows through
    unasked;
  - the game's ground test over the written files finds no hole that the original map does not have.
- The open sea round the new island is cut away under the island and the river's cove. The cove's water is joined
  to it with the game's own transition tiles, taken from the original cove, so the shallows fade into the deep
  instead of stopping at a hard edge.

### Added — the river composed onto an island, checked end to end (the third piece of `world-river`)
- The kit can now put the whole river carry together without writing anything: it places the river and its cove
  on open ocean, grows the island round them, and opens a hole in the island where the river goes. It then seams
  the island's grass to the river's banks and beaches, and plans which game files each map cell needs.
- Every check passes on the lowland river. Inside the carried area, the composed island stands exactly as the
  original map does at every one of 10,124 sampled points. It has no cracks, and every cell binds to a map piece
  that carries all its parts.
- The carried land takes the island's own map area (place name, camera and encounters). The steep stream banks the
  game never stands on keep theirs, and stray event markers are removed.

### Added — islands can be minted to a given coastline (the second piece of `world-river`)
- The island mint (`island.build_landmass`) can now take a coastline of your own instead of growing a random one.
  It can also pin chosen cliff-top points exactly, and set where the cliff texture starts along the coast.
- For the river carry, the kit draws a coastline round the river and its cove. The new island's cliffs meet the
  stock cliffs at two points exactly: the same positions, and texture that lines up across the seam.
- Islands minted the old way were unchanged by this, byte for byte; a test checks nine kinds of mint (the
  cliff-top fix above has since changed their edges).

### Added — a river donor in the catalog: the first piece of `world-river`
- The donor catalog has a new class, `river`, with one candidate: the lowland river at blocks (16,14)–(17,15), with
  its bridge, its beached cove and the island in the cove. `world-donors --class river` lists it.
- The kit can now lift that river out of the stock map as one piece and check the cut. Nothing that must carry whole
  (a forest, a rock, a building, a beach or an island) is cut in half, and the line across the cove's mouth runs
  through deep water only, round the island rather than through it. Carrying the piece onto an island
  (`world-river` itself) is still to come.

### Added — `world-render` sees rivers, streams and waterfalls; `--stock` draws what the game binds
- The offline renderer now draws Stream, River, RiverJoint and Falls, with the textures the engine gives them.
- `world-render --stock` fills every place without an override with what the game shows there. That means stock land
  under your edits, open sea around them, and a carried cell's free-riding donor parts, such as a river that came
  along with a transplant. Before, the renderer drew only your deployed files.
- Checked against in-game stills of a stock river and waterfall. Default renders are unchanged.

### Fixed — a carried mountain no longer turns skipped stream banks into ground
- `world-mountain` strips the donor's entrance and camera bits from what it carries. It now keeps the few ID values the
  game's ground query skips outright (steep stream banks), because there the stripped bits change how the ground walks.
- A new gate refuses any carry that changes whether the game can stand on a carried triangle. No existing mountain is
  affected.

### Added — `world-mountain --spread`: a carried mountain, wider
- `world-mountain --spread S` (1.0–1.5) carries the massif S times wider in plan about its centre, heights kept: the
  massif twin of `world-forest --spread`. The rock, its rim, the alcove plugs and any falls/river parts all move
  together, so every weld holds; UVs are carried. With `--rock-height S` as well, the mountain scales whole.
  `world-fuse`'s `[[mountain]]` takes `spread` too.
- The rock-rigid gate measures the carry against the widened shape, so any deformation it does not declare is
  still refused. A widened rim edge longer than the donor's longest is split along itself (renders the same), as
  the forest's is, so the seam round the foot never gets coarser than the donor's.
- Offline, 46 of 48 widened carves pass every gate (the five donors, four angles, ×1.25 / ×1.5, and the whole
  scale). The horseshoe refuses two placements where its widened falls straddles a block border. In game, Uaho
  ×1.25, ×1.5 and ×1.5 scaled whole passed every check (57/57), and the owner passed the look: all three read as
  stock mountains.

### Added — `world-fuse` recipes can turn and size what they carry
- A `[[forest]]` row now takes `spread` and `rot`, and a `[[mountain]]` row takes `rot` and `rock_height`: the same
  handles as `world-forest --spread/--rot` and `world-mountain --rot/--rock-height`, under the same names. A row
  without them carves exactly what it did before.
- A row now hands the carve the same arguments the command does. A test checks this for every relief table by
  running both down to the carve. A value past a proven ceiling (a forest wider than ×1.5) is refused in the same
  words either way. The ceilings stay in the verb, not the recipe.
- `donor` is optional on both rows (the commands' defaults: the (15,15) forest and Uaho). A row without one used to
  stop the whole compose with a `KeyError`. A forest row also takes the donor as `"BX,BY"`, as the command does.

### Added — `world-mountain`: a desert mountain, and a warning when a mountain leaves its home ground
- A new qualified donor, `world-mountain --donor 19,3 --ground desert`: a desert peak (139 rock triangles, about
  12u tall) for desert islands (`world-island --ground desert`). It carves cleanly at every angle tried, and in game
  it read as built at 0°, 200° and 30° ×1.5 taller; the owner passed the look. `world-donors --class massif` lists it.
- Every mountain donor stands on one ground at home: Uaho, comp20 and the horseshoe on grass, the crag and the
  desert peak on desert. The donor catalog records it, and `world-mountain` (and `world-fuse`'s `[[mountain]]`)
  prints a warning when `--ground` differs. It is a warning, not a refusal: the carry is lawful, but its foot meets
  a ground it never meets in the game.

### Added — `world-forest --donor`: four more forest shapes
- `world-forest --donor BX,BY` now carries the largest forest touching that block whose edge meets only grass,
  collected whole across block borders. A census of all 44 disc-1 forests qualifies five (one outline, grass and
  an edge wall all round, level, no building): the July (15,15) plus a long one (`3,12`), a round one (`19,8`), a
  small one (`18,15`) and a grove (`13,15`). `world-donors --class canopy` lists them.
- A forest that meets rock or other ground is refused with a message: carried alone it would leave an open,
  unwalled edge.
- Offline, 40/40 carves (five donors, ×1.0 and ×1.5, four angles); in game, all five walk on, across and off
  with every height as built (66/66), and the owner passed the look. The default carry is unchanged byte for byte.

### Added — `world-forest --spread` / `--rot`: a carried forest wider and at any angle
- `world-forest --spread S` (1.0–1.5) scales the carried canopy S times wider in plan, and `--rot DEG` turns it to
  any angle (clockwise seen from above, as `world-mountain --rot`), both about its centre; its heights, texture and
  topographs are carried, so every edge wall stays vertical and every existing gate judges the result. Neither
  option given = the verbatim carry, byte for byte.
- A widened or turned canopy closes the stock donor's one hairline wall corner (a 0.02u strip no ground query
  lands on), splits its stretched rim edges back to the donor's size, and zips the grass round it with the
  mountain's minimal-chord strip, steered round slivers.
- Offline, 40/40 carves at ×1.0–1.5 and ten angles pass every gate. In game, the verbatim carry, 45°, ×1.25 and
  ×1.5 all passed every height and walk-through check; the owner keeps all four (×1.5 "starting to look stretched
  but still feels fine").

### Added — `world-mountain --rot`: a carried mountain at any angle
- `world-mountain --rot DEG` turns the carried massif about its centre to any angle (clockwise seen from above):
  exact with `--center`, the only angle `--near` tries. The rock's texture turns with it unchanged; the grass stays
  on its grid and the seam round the foot is built fresh and gated as before. Quarter angles produce exactly the
  bytes they did before.
- Offline, Uaho, the crag and comp20 carve cleanly at every 15° (rigid and with `--rock-height 1.5`). In game, the
  Uaho carry at 0°, 45° and 30° (×1.5) passed every height, foot and walk check, and the owner's look.

### Fixed — hairline seams round a carried mountain's or forest's foot
- `world-mountain` and `world-forest` built the grass side of the seam round the foot from rounded vertex keys, so
  about 30 points per carve sat up to 0.0005u off the grass beside them: invisible to every gate, single-pixel
  holes on screen. The seam now takes the grass's exact positions. Present since the first carve; seen in game.

### Fixed — `world-island` names the probe that refused a mint
- A "NOT CLEAN" refusal printed every gate as clean when the failure was a placement probe (left out as too long);
  it now names the failing probes, e.g. a ground-query miss in one block.

### Added — `world-mountain --rock-height`: carry a mountain taller
- `world-mountain --rock-height S` (1.0–2.0) stretches the carried rock S times taller about its rim, its
  texture carried. The rim, the welds to any floor or ledge and the aperture plugs stay where they are, so the
  grass apron and the seam round the foot are exactly the rigid carry's.
- The rigid-rock gate now measures the carry against the declared stretch, so any other deformation of the rock
  is still refused.
- Refused for a mountain with loose geometry on its face (the horseshoe's waterfall and river mouth would not
  follow) and for a peak above stock's tallest terrain (42.68), where a flying airship would sit inside the rock.
- Proven in game first: the Uaho rock stretched ×1.25, ×1.5 and ×2.0 on the Path D world, judged from blind
  stills; ×2.0 passed ("2x honestly doesn't look bad"). The kit's stretch reproduces that build exactly.

### Added — the world map loses the land you sink (`world-minimap` erase)
- `world-minimap` now takes land a folder REMOVED off the in-game map: an island `world-sink` sank, or a coast an
  in-place cut pulled back, is repainted as the sea round it, open parchment where the new water is deep, the
  green shallow-water halo where the chart round it draws one. The chart is hand-painted and its coasts sit up to
  ~19px off the true geometry, so each island is found on the painted art (the geometry slid to its best overlap),
  and only what the chart draws of it goes. A site the chart does not draw is skipped and named.
- The disc-1 Mist map (`world_map_full_mistcontinent.png`, shown before the story reaches the rest of the world)
  gets the same erase as its own override; its frame is registered against the stock land (1.300 x 1.3075 px/u).
- The CLI prints each site: pixels repainted, how far the chart sat from the geometry, or why it was skipped.
- Proven in game: five islands sunk with `world-sink` were gone from both maps after a relaunch, and drawn again
  with the composite taken away.

### Changed — `world-minimap` draws new land where the painted world sits
- The all-world map is not painted to its registered frame: measured over 46 islands, the painting is ~4% short
  down and ~0.9% narrow across, so near its top and bottom edges the art sits up to ~24px from the frame. New land
  is now drawn through the frame plus that measured drift (`WORLD_MAP_DRIFT`), beside the painted coasts as they are
  painted: a landmass in the far south moves ~20px up, one at the east edge ~11px left. The land colour is unchanged.

### Fixed — `world-minimap` painted over a real cell's own land, and stray dots
- On a real cell the folder edited in place, only the land the folder ADDED is drawn; before, the cell's whole
  terrain was repainted flat in the islet colour over the painted art.
- A hidden or divert-arm stub (a zero-area triangle) no longer paints a land-coloured dot in open sea (one sat
  in the middle of block (11, 19) on the live overworld's map).

### Added — `[household]`, the sims life sim as one block
- A bare `[household]` builds a whole household: a Sim with five needs (hunger, thirst, energy, hygiene, fun)
  that drift on a day clock, a prop and a press-Confirm order menu per need (orders queue), priority autonomy,
  posed use clips, fainting at a need of 0, mood and idle emotes, one HUD strip. `[household.job]` adds a
  workday, real gil at a household ledger and a persistent skill; `[household.shop]` adds buy mode. Every number
  defaults to the value the Manor arc tuned in game and can be overridden. The desugared output is frozen as
  parity tests against the two proven benches (30433, 30435). Example: `examples/household/`; reference:
  `docs/FORMAT.md` § `[household]`.

### Fixed — a Sim glided instead of walking after a posed hold
- A `hold_ground` + `anim` pose ended by replaying the unit's stand clip. That sets the engine's one-shot flag,
  and a moving actor only switches to its walk clip while that flag is clear, so the unit slid on the stand
  clip until it ended. The undo now only clears the animation flags and restores the unit's own stand/walk;
  the engine picks idle or walk itself.

### Fixed — clips lost on a battle return (a frame-smoother exception burst)
- Every field build now ships the field's EventAnimation clip list (`EVT_<name>.txt`, the file every stock field
  has). A battle return rebuilds every model and puts back only that list plus the five locomotion slots. Without
  the list, the player's idle fidget (`SetInactiveAnimation`) was gone, and the first time the idle timer played it
  Memoria's `SmoothFrameUpdater_Field.RegisterState` threw a NullReferenceException every frame until the clip
  ended. The list is derived from the field's own compiled script and only names clips the engine can load. The
  repro bench: `studies/after-battle-clips/` (260 exceptions without the list, 0 with it, across 3 runs).

### Added — sink an island into open water (`world-sink`)
- `world-sink --mod-folder F --at WX WZ` turns a whole real island into open water, in place, the way disc 4
  removes Shimmering Island: the island's land goes, every 4u tile it touched (with the coast-conforming water round
  it) is re-tiled whole as stock water, and the near-shore band only the island explained becomes open water, so a
  boat can sail where it stood. Islands across several blocks sink in one edit; a block left with no land gets the
  hidden blanking stub. Replayed on disc 4 where disc 4's blocks differ; `--dry-run` says what disc 4 will get.
- Islands in shallow water sink too: the new water takes the bands of the water round it, as the open-ocean
  marching band lays them (`world-water`'s model): mid water (sea3) where the island stood in mid water, deep sea
  (sea4) where in deep, and where it stood on the edge of a shelf the transition band (sea5) carried across where
  it stood, each transition tile drawn from the learned tile table so every kept tile round it keeps its look. The
  island's own beach water (sea1, sea2) goes with it. New water carries stock's navigation classes for its band
  (mid water 54 and deep 57 are sailable; within 2u of remaining land, the belt and keel). New gates: a block whose
  prefab lacks a band the sink needs, a band pair stock never lays side by side, a transition tile that does not
  decode as its own edges.
- Island clusters: where an island's coastal water also hugs a neighbour's coast, the island sinks ALONE by its
  footprint, the way disc 4 removed Shimmering Island and kept its seven islets: its land becomes water, a cell it
  covers whole re-tiled in the band round it, a part-cell carrying on the kept water beside it (band, uv map), and
  every water tri round it and every neighbour stays; where a 4u line crosses the old coastline the kept water is
  split there, so the fill meets it vertex to vertex. `--cluster` sinks the island together with every island its
  water joins instead.
- The whole-tile sink now splits a kept coastal tri that runs past a re-tiled tile's corner (it left a T-junction
  there on 20 of 25 islands); its fills are otherwise byte-identical.
- Islands with a building: the building (its Object, a waterfall, rivers and their joints, joined to the island by
  shared vertices, with any land it carries) goes with the island, and the hole it plugged in the island's ground --
  or, for a building across the coast, in the land and the water -- becomes water too. A building that also stands
  on other land is refused. Daguerreo, a lagoon island with a cliff arch across its coast, and the corner island at
  (0, 0) sink; an entrance on the building (Daguerreo's is its Object's) needs `--allow-entrances` like one on the
  ground.
- `world-sink --list` scans the map: 43 of disc 1's 49 islands sink (26 re-tiled, 17 by their footprint; 38 to
  8,301 u²), all but Shimmering replayed on disc 4 (disc 4 removed that one itself), each with its ready-to-run
  line; with `--cluster`, 5 clusters sink together. The rest are named with the reason (beach water shared with
  another coast, a band the block's prefab has no part for). Land no water meets (a rock top an Object rings, a
  plateau between falls) is no longer listed as an island.
- Proven in game: terrain study round 10 (28/28), a 4,813 u² island over five blocks became open sea on both discs
  and the Blue Narciss sailed across where it stood (on stock it stops at the island's coast); round 11 (48/48), a
  lagoon island with a beach and a shelf-edge island sank on both discs, the water re-banded round them, and the
  boat crossed where each stood; round 12 (60/60), Shimmering's main island sank alone on disc 1 with its islets
  kept, as disc 4 has it, a pair sank together with `--cluster`, and the boat crossed both; round 13 (72/72),
  Daguerreo, the lagoon island and the corner island sank with their buildings on both discs, nothing left over the
  sea, Daguerreo's neighbours kept, and the boat crossed.
- `world-transplant --in-place` writes the hidden blanking stub for a part an edit empties (a 0-vert mesh was refused
  mid-deploy), and its frame gate can compare positions across parts and exempt a border shared with another block of
  the same edit (`morph_in_place(frame_shared=..., frame_across_parts=True)`).
- The in-place morph writes each part under the engine's own name (`RiverJoint`; `str.capitalize` gave `Riverjoint`,
  which no block registers), and its entrance guard reads every walk part it loads (an Object's entrance tiles too),
  not only Terrain and Beach1.

### Fixed — coast morphs on the real map now reach disc 4 (`world-transplant --in-place`)
- An in-place cliff or beach morph (`--cliff-bump`, `--cliff-bay`, `--beach-reshape`, ...) builds its edit from one
  disc's bytes, so where disc 4's real cell differs (disc 4 redrew 180 of its 275 blocks) the automatic mirror could
  not copy it: the edit stayed on disc 1 and disc 4 kept its stock coast, with one `SKIP` line. Now the verb re-runs
  itself on disc 4 there, every morph rebuilt from disc 4's own coast and checked by the same gates, as `world-terrain`
  and `world-deploy` already did. Where the morph does not fit disc 4's coast, disc 4 keeps its stock coast and the
  deploy says `NOT MIRRORED`. Over the terrain study's 129 coastal cells where a certified cliff bump used to stay on
  disc 1, 116 now reach disc 4 (106 replayed, 10 copied: they differ from disc 1 only in triangle order) and 13 stay on
  disc 1 (the bump folds or has no cliff run on disc 4's coast).
- An `--in-place --dry-run` now ends with what disc 4 will get: a copy (the cell is the same there), a replay that
  passes its gates, or a refusal there (disc 1 only), with disc 4's own gate table.
- Proven in game (terrain study round 9, 16/16): a cliff bump round a lake shore on (7,13) moved the shore 2.5u on
  disc 1 and, replayed, on disc 4; the kit's old output left disc 4's shore stock; disc 4's own rock ridge in the
  cell survived the replay.

### Added — entrances that change with the story (`world-forms --entrance2`)
- `world-forms --mod-folder F --entrance2 X Y off|only|both` sets an armed custom cell's entrance in form 2, the
  way the stock game closes Cleyra's entrance and opens the Water Shrine's: `off` closes it when the cell switches
  (its `Terrain2` tiles lose their event bits), `only` opens it only then (the form-1 `Terrain` loses them, a
  form-1-only override on purpose), `both` gives each form's ground the other's again. Only event bits change; the
  world script's trigger is untouched. Events follow the plan onto a re-cut `Terrain2` (a `--building2` fill or a
  split). Replayed on disc 4 when the cell is armed there and has the entrance there too (else noted and skipped).
  Needs engine `s92`; no DLL change.
- Proven in game (terrain study round 8, 10/10): on (18,12) the Ice Cavern's entrance closed on a story flag with
  `off` (no prompt, Confirm does nothing) and opened only on it with `only`.

### Added — `Session.no_encounters()`: random encounters off in harness runs (custom engine patch `s94`)
- The harness's `noencounter` verb sets Memoria's no-random-encounter booster, the one F4 toggles (injected input
  cannot press a keyboard key). A level-1 world walk otherwise dies in its first random battle. `reset` turns it
  off; memory only, never saved. The live DLL was rebuilt with it (pre-build backup `20261009-130705`).

### Added — buildings that change with the story (`world-forms --building2`; custom engine patch `s93`)
- `world-forms --mod-folder F --building2 X Y none|keep|PATH.obj` sets an armed custom cell's building in form 2:
  - `none` removes its stock building there. Every stock building plugs a hole in its cell's ground (on all 59 disc-1
    cells with one, nothing else answers under 90% of its footprint), so the cell's `Terrain2` gets that hole filled
    from the tiles around it: the hole's edge tiles are split at the 4u tile lines (each keeps its look), and the coast
    morphs' gated tile carry fills it from nearby tiles that map onto one atlas rect (never an entrance tile; walkable
    ground when any is near). Refused, before anything is written, when the hole reaches the cell's edge or a fill gate
    fails. On disc 1, 8 of the 37 buildings outside the 26 switchable cells can be removed (the same 8 on disc 4;
    (6,12)'s 117 u^2 is the largest, the rest 0.5-13.5 u^2); 25 stand on ground open to the cell's edge, where the
    building is the ground, and 4 fail a fill gate.
  - `PATH.obj` shows that building instead, also on a cell with no building (engine patch `s93`): render only, the
    ground under its footprint impassable (topograph 59), seated on the form-2 ground; `--at WX WZ` places it.
  - `keep` deletes the `Object2` again, so the form-1 building stays in form 2.
  - Planned on every disc before the first write; replayed on disc 4's own ground when the cell is armed there too. A
    cell whose building is a kit `Object` is refused (its footprint's topograph 59 is in the ground both forms share).
- `world-forms` lists what form 2 does to each custom cell's building; the form check counts a kit `Object` on an
  armed cell with an `Object2` as form 1 only.
- Engine patch `s93` (custom engine): an armed cell's loose `Object2` counts on a cell with no stock building too,
  where it renders in form 2 only and a bare kit `Object` beside it in form 1 only. The live DLL was rebuilt with it
  (pre-build backup `20261009-121328`); the shipped bundle lags until it is re-cut.
- Proven in game (terrain study round 7, 15/15): on one story flag, (6,12)'s building vanished in form 2 with the fill
  under it, a beacon appeared on bare (7,12) and blocked the walk at its face, `keep` brought the building back, and
  disc 4 did the same on its own ground.

### Added — story terrain on any overworld cell (custom engine patch `s92`; `world-forms --arm`)
- Stock FF9 switches exactly 26 cells between two block forms; every other cell is baked unswitchable, and no data
  file could change that. Engine patch `s92` makes any cell switch: a cell with a loose `Terrain2` override is armed
  at world load, and switches to that ground when its `Block[x][y] Form.txt` condition holds (one NCalc line,
  evaluated once per world load like an `Environment.txt` condition). Its form-1 Object stays in form 2 unless a loose
  `Object2` replaces it. No serialized field is added; without those files every load is stock.
- `world-forms --mod-folder F --arm X Y --when "<condition>"` writes the `Form.txt` (`--disarm` removes it; `--disc`
  picks the namespace); it refuses the 26 stock cells, whose condition is their place's. `world-forms` lists each
  folder's custom cells and whether they are armed (a `Terrain2` is there too).
- `world-terrain`/`world-deploy --form 2` edit a custom cell's `Terrain2`, starting from its own form-1 ground.
  Cells with the same condition switch, and are edited, together; cells on different conditions refuse one edit. Its
  pins keep the form-1 Object (or the deployed `Object2`). Disc 4: replayed only where the cells are armed there too.
- The form check warns about a form-1 `Terrain` edit on a custom cell, naming its condition.
- Needs the custom engine. The live DLL was rebuilt with `s92` (pre-build backup `20261009-092849`); the shipped
  bundle lags until it is re-cut.
- Proven in game (terrain study round 6, 12/12): on cell (6,12) a `true` condition and a story flag set in a field
  each switched the ground; `false`, the flag off and no `Form.txt` each left it stock; the Object stayed walkable in
  form 2.

### Added — `world-terrain --form 2` and `world-deploy --form 2`: edit a switchable cell's alternate ground
- On the 26 cells that switch with a story place, a reshape edited only form 1, the ground shown until the place
  switches; in game that edit vanished the moment the place switched (terrain study round 5). No verb could write
  the form-2 ground, `Terrain2`, though the kit's own warning told authors to.
- `--form 2` reshapes that alternate ground: it reads the cell's deployed `Terrain2` (else stock form 2) and writes
  `Terrain2`. Run the same edit with and without `--form 2` to make it in both forms. The seam pins follow the form:
  the shared water and the form-2 Object hold it, the form-1 Object does not, and every cell outside the place is held
  at its border, so the edit cannot tear while the place has switched.
- It edits one place at a time (two places switch independently, so an edit across them would tear when only one had
  switched), on disc 1 or 4. It is never copied to disc 4, whose form-2 ground differs from disc 1's on 5 of 20 cells:
  for Mognet Central and Chocobo's Paradise, which switch on disc 4 too, the edit is re-run on disc 4's own form 2;
  for the disc-1 places nothing is done there, and the receipt says so.
- `world-deploy --form 2` runs `world-terrain`'s reshape (so its one-way-wall gate applies) and refuses `--lift`,
  `--spike` and the faithful copy. `world-deploy --lod` other than `0_1` is now refused: the engine reads overrides
  only under `0_1`, and `0_2` (where stock keeps form 2) looked like the way to edit form 2.
- Black Mage Village, `--flatten --height 26 --radius 12 --form 2`: byte-equal to the `Terrain2` rounds 1 and 5
  walked in game.
- New: `terrain.reshape(form=)`, `terrain.form2_part`, `terrain.form2_partners`. The defect-19 warning now says to
  re-run the edit with `--form 2`.

### Fixed — `world-transplant` no longer refuses a disc-4 carry of (18,4) for near-miss pairs stock already has
- The weld audit refused any two vertices closer than 0.05u, on the claim that stock has none. Disc 4's (18,4)
  Terrain+Sea3 has 3 (disc 1 and every other disc-4 block have 0), so a disc-4 carry of it failed on unmodified
  bytes, in every pose.
- The gate is now a differential, like the T-junction gate beside it: a pair whose ends both map back, through the
  carry's own inverse, onto one stock pair of the donor is reported as `inherited`, not refused. A pair the carry
  makes (or one whose height a tweak moved) still refuses. Applies to single-cell and region carries.
- New: `mesh.near_miss_pairs` (the weld audit over bare positions); the weld gate reports `inherited`.

### Added — the world writers warn when an edit lands on one form of a switchable cell; new `world-forms`
- 26 overworld cells swap block form when one of 9 story places switches (Alexandria destroyed, Cleyra gone, the
  Water Shrine opened ...). There `Terrain` and `Object` are form-1 parts, so a kit edit of one vanishes, render and
  walk, the moment the place switches and the stock `Terrain2`/`Object2` comes back. No kit check knew the set.
- Every world writer now names such an edit in its post-step (it runs under `--skip-mirror` too), unless a form-2
  override (`Terrain2`, `Object2`) already sits beside it. A disc-1 place's cells on disc 4 and Path D cells are
  quiet: they do not switch by default.
- `world-forms` lists the 26 cells with each place's default condition; `--mod-folder F` or `--stack` checks deployed
  overrides and exits 1 on an uncovered one. On today's live install it finds none on discs 1 and 4, and one dormant
  Path D cell.
- New: `world/forms.py` (`PLACE_CELLS`, `DEFAULT_CONDITION`, `part_form`, `form_hits`, `mod_folder_hits`).
  `environment.FORM_PLACES` now comes from it.
- Proven in game (terrain study round 5): a `world-deploy` edit on Black Mage Village's cell vanished when its place
  switched, and a `Terrain2` beside it kept the edit. `--form 2` (above) now writes one.

### Fixed — `world-environment`'s conditions replace lower mod folders' instead of OR-ing with them
- The engine reads every stacked `Environment.txt` from the lowest-priority folder to the highest, and conditions for
  one key accumulate. A kit `Place Cleyra` line in a folder that stacks over another that also sets Cleyra ORed with
  it, so the place could switch on a condition the author never wrote.
- Each place/effect/mist/disc4 line now follows its `Clear` (`Place Cleyra Clear`), so the folder's condition
  replaces what lower folders set for that key. `stack = "combine"` keeps the old OR. Rain and light zones still add.
- On write the verb names every stacked line for the same keys: lower folders' (replaced), higher folders' (read
  later, still applied), and any `Clean` line. Memoria's shipped header documents `Clean`, but the parser reads only
  `Clear`, so such a line does nothing.
- A place without an alternate block form (56 of the 65 names) is refused: the engine only ever asks about the 9 that
  switch (`environment.FORM_PLACES`). A place or effect listed twice is refused too.
- The docs' `disc4` example used `w_frameDisc`, which is not an NCalc parameter; it is now `ScenarioCounter >= 11090`.
- Proven in game (terrain study round 5, two stacked folders): the higher folder's `Clear` replaced the lower folder's
  condition, the old output (no `Clear`) ORed with it so the lower folder's `true` won, and `Clean` did nothing.

### Changed — `world-deploy --lift`/`--spike` refuse a torn seam unless `--allow-tear`
- The two diagnostic bumps hold no seam, and only printed a warning after writing. Round a town's walkable floor (an
  Object filling a hole in the Terrain), a lift builds the shaft that froze the player at Dali in July 2026 (terrain
  study in-game round 4). On Dali's block, `--lift 4` tears 96 welds, the town plate's among them.
- They now refuse before anything is written. `--allow-tear` deploys the test anyway, with the warning. The gate also
  reads the unedited neighbour blocks' Terrain, because a lift splits every border of its block; a reshape moves
  every block its radius reaches as one field, so it never needed to.
- `--allow-tear` without `--lift`/`--spike` is a usage error: a reshape's tear is a kit bug and always refuses.

### Fixed — `world-terrain` no longer refuses an edit for a wall that was already there
- The one-way-wall gate refused a reshape when any edge of a triangle it touched was steeper than ~79.4°. Most such
  edges were stock town walls and cliffs the edit never made: over 2,400 random ±4 land edits (r8-24) it refused
  1,218, and 28 of the 43 stock door-arrival spots could not take even a +1 hill or a 3u lowering.
- It now refuses only an edge the edit turns from climbable into unclimbable, on a tile the walker can enter. An edge
  longer than one 0.4375u step is unclimbable above ~79.4°; a shorter one when it rises more than 2.34375u (in game a
  ~1u vertical step was climbed and a 2.5-3u one was not). On canopy the reach is 1.171875u, since the player stands
  sunk. Rock tiles (topograph 49 and the like) are walls by their topograph and never refuse.
- The same 2,400 edits now refuse none; steep sculpts still refuse (36 of 360 r4-6 ±12-20 sculpts, a median 2.19u
  past the climb limit). The stretch warning (28.6°) now names the steepest edge the edit made steeper, and the
  summary's `walkability` row carries the refusing edge as `barrier`. `--allow-steep` still overrides.

### Fixed — the automatic disc-4 mirror no longer leaves a step where an edit crosses a cell disc 4 changed
- Every world writer mirrors what it wrote into the `Disc4` tree, but cell by cell: a cell whose real ground differs
  on disc 4 is skipped, and its neighbours were copied anyway. An edit across both left the edit on one side of
  their border and stock ground on the other. Over 400 random multi-cell reshapes near such cells, 60 left a step on
  disc 4 (35 of 1u or more, up to 3.9u).
- The mirror now takes a group of adjacent written cells whole or not at all, and prints `NOT MIRRORED` when it holds
  one back. `world-terrain` and `world-deploy` re-run the same reshape on disc 4's own ground instead of copying
  (every gate runs again there) and name each cell where disc 4 differs. Over the same 400 edits: 0 steps; 399 were
  re-run on disc 4, and 1 was refused by disc 4's own wall gate, which left disc 4 untouched.
- The copy gate compares each real part as a triangle multiset, so the 10 land cells whose triangles disc 4 only
  stores in another order are now copied (179 land cells refused, not 189).
- The standalone `world-mirror` still gates cell by cell, and now names any refused cell that borders a copied one.
  New: `discmirror.mirror(atomic=, replay=)`, `auto_mirror(replay=)`, and `discmirror.REPLAY`, the `skip_mirror`
  value a replay hands the call it re-runs, which skips its own mirror without a log line.

### Fixed — reshaping can no longer delete an overworld entrance's trigger tiles, and no longer refuses to raise one
- Only `world-deploy` guarded entrances, and it refused any reshape of a block that carried entrance tiles at all:
  half of all r16 edits. `world-terrain` and `world-transplant --in-place` had no guard.
- All three now share one rule: refuse an edit that drops or re-cuts a walk-on entrance tile, because the
  dispatcher would still route that entrance with no trigger left to fire it. `--allow-entrances` (now on all three
  verbs) overrides. A tile the edit only moves is reported, not refused.
- Raising or lowering the ground under an entrance is allowed. A field exit stores a landing height, but the world
  load then drops the player onto whatever ground is there. In game, a landing raised 3.6u above its stored height
  put the player on the new ground, and he walked off it. An interim rule on master refused raising ground more
  than 1.17u near an entrance; it was dropped on that evidence before any release. The July 2026 Dali freeze it
  was built on reproduces in game as something else: a hill raised without the seam pins left Dali's walkable town
  plate at the bottom of a 21u shaft, and walking into town trapped the player there. The pins (below) prevent it.
- New: `mesh.entrance_guard`, `entrance.door_arrivals` (the 43 stock door-arrival points, read from the install's
  field scripts); `terrain.reshape`/`morph_in_place` take `allow_entrances=`.

### Fixed — `world-transplant` checks every seam the carry or morph could tear
- `world-transplant --in-place` moved only the parts it loads (terrain, beach and the sea layers). A vertex welded to
  an Object, river, falls, volcano, Beach2 or Sea6 stayed behind, and a 1u tear passed every gate. The morph now runs
  the stitch gate over every part the cell carries, holding the ones it does not move; a tear fails the gate.
- A carry (`world-transplant` without `--in-place`) still ran only the near-miss weld audit, which cannot see a seam
  pulled wider than 0.05u. It now also checks every donor weld through its tweaks, rotation and shift, against the
  parts the donor's prefab still renders where they are. A growth cut's split welds count as re-welded when its
  filler column lands on both pieces.
- Calibrated on real data: of the 453 morphs the `world-morphs` scanner certified under the old gates, the stitch
  gate fails 4, all one cliff window at (8,15) that pulled a Terrain/Sea4 vertex 0.75u off its Sea6 weld (the
  entrance guard refuses none of them and reports moved tiles on 2); over every disc-1 block carried by
  default it fails none of the carries that passed before, and every carry it does fail names a part the carry
  leaves behind. The 334 transplant-family tests pass unchanged.
- `mesh.stitch_gate` takes `rewelded=` and reports a `rewelded` count.

### Fixed — overwritten world overrides keep every backup
- Two writes to the same file in one second gave their `.bak-<time>` copies the same name, so the second backup
  replaced the first. Backups now take `-2`, `-3`, ... when the name is taken, and are created so that no other
  session can overwrite one either (`mesh.park_backup`).

### Changed — `world-island` and `world-reclaim` stamp a chosen area on new land, not area 0
- Every minted tri used to carry area 0. Area 0 is encounter zone 0, so the grass rolled Mist Continent battles
  (Goblin, Python, Mu), and the window title, main menu and save slot read "Gunitas Basin". The Southern Ring had
  to restamp 112 files afterwards to get its safe road.
- Land out at open sea now gets area 14, the safe road: zone 6 has no battle records for any ground the kit mints,
  so with the s60 engine patch (in the engine bundle) nothing rolls; it reads "Lindblum Plateau". `world-island`
  always mints at open sea.
- A `world-reclaim` cell beside stock land with walkable ground at the shared edge takes that ground's area, so the
  camera, battles and name carry on across the join (stock has no walkable camera seam).
- `--area N` (both verbs) picks any area; the verb prints the area, why it was chosen, and what it drives. Sea parts
  keep area 0, as the stock ocean does.
- Land deployed before this change keeps area 0 until it is re-minted. New: `mesh.SAFE_ROAD_AREA`, `mesh.stamp_area`,
  `terrain.host_area_for_cells`, `terrain.minted_area`.

### Fixed — `world-terrain`/`world-deploy` no longer tear the seams where land meets water, beach, rivers or buildings
- Both verbs write Terrain only, but stock Terrain shares exact vertices with every other part it touches. A reshape
  moved the Terrain side of those seams and left the other side behind. A +3 edit at a beach opened a 3u slit and a
  one-way wall: you could walk down onto the beach but not back up. Before the fix, 149-154 of 154 beach-centred ±3
  edits did this.
- Every Terrain vertex shared with another part is now held in place, and the land fades in over `--seam-taper`
  units from it (default 4; `0` holds without a fade). Re-run over the study's 5,292 seam-centred edits, 0 tear,
  and 22 leave a wall where 2,085 did, all at Treno's gate; beach walls go from 455-460 of 462 at ±3/±6 to 0. The
  edit keeps 70% of its displacement next to the seam.
- A stitch gate checks every seam before anything is written and refuses on any tear. With the hold switched off it
  counts exactly the study's tear model on all 5,292 edits.
- A reshape now reads and checks every block before writing any, so a refusal never leaves earlier blocks written.
- A flatten with no `--height` spanning several blocks flattened each to its own mean, splitting their shared border.
  It now uses one mean.
- `--lift`/`--spike` (`world-deploy` diagnostics) hold no seam; they refuse a tear unless `--allow-tear` (above).
- New: `mesh.stitch_gate`, `mesh.stitch_pins`/`StitchPins`, `mesh.mean_height`, `terrain.stitch_partners`,
  `terrain.SEAM_TAPER`; the deform functions take `pinned=`.

### Fixed — in-place world edits stack: a second edit of a block no longer erases the first
- `world-terrain`, `world-deploy`, `world-retarget` and `world-transplant --in-place` read pristine stock, so the
  last writer silently erased every earlier edit of the block. A reshape or retarget also killed a
  `world-entrance`: its trigger tiles were erased, but its world `.eb` trigger remained, so the entrance was dead.
  Measured over 8 cross-writer pairs on one real block: every one erased the first edit.
- All four now read the mod folder's deployed override when there is one (as `world-entrance` always did) and print
  `stacked on N deployed override(s)`. Re-run against a real block, 9 of the pairs stack; the tenth refuses (below).
  `world-terrain` can now also reshape a kit island, which it used to skip as open sea.
- **A re-run now compounds**: `--raise 3` run twice is +6. `--fresh` (new on all four) re-reads stock to re-do an
  edit from scratch. It names every deployed file it discards, and refuses to erase a kit entrance's trigger tiles
  unless `--allow-overwrite` is also given (`--allow-mod-overwrite` on `world-transplant`). The library calls take
  `fresh=` and `allow_overwrite=`.
- `world-transplant --in-place` builds its tweaks from stock, so it now refuses to change tris that a deployed edit
  already changed, and names the count per part. The same waiver applies.
- New: `mesh.deployed_override`, `mesh.entrance_tags`, `mesh.fresh_reset_gate`, `transplant.world_tris_stacked`.

### Fixed — `world-entrance`: trigger tiles take the area of the ground around them, not the dispatch case
- The trigger tiles' AREA bits were stamped with the dispatch case number (`& 0x3F`). Dispatch never reads area,
  but the encounter zone, camera place, the area-12 camera lock, spawn weather, the location label (window title,
  main menu, save slot) and the beach search do. So the case imported an unrelated stock region onto the trigger:
  of the 151 cases it could stamp, 3 lock the camera, 9 set weather, 62 move the camera, 49 arm the beach search,
  and 70 make the trigger roll battles. The Southern Ring's quays rolled zone-0 battles inside a safe road this way.
- The default is now `--tile-area host`: the dominant area of the walkable ground within 3u of the trigger, read
  with the engine's ground query (`mesh.host_area`). That is stock's own rule. Over every stock entrance cluster
  it returns the tiles' own area for 75 of 76 on disc 1 and 54 of 55 on disc 4. The miss is a trigger on a 43/44
  boundary, which only changes the label. No stock entrance carries its case.
- `--tile-area keep` leaves each tile's area, `case` restores the old stamp, and `N` sets one area. Any of them
  that leaves the trigger off its host's area prints a `!! WARNING` naming what changes. `--no-tile-area` still
  works, as `--tile-area keep`, and the library's `set_tile_area` bool still works too.
- Help text and docstrings no longer call the area "cosmetic" (`world-retarget --area`, `world-locate`,
  `extract.decode_id`, `mesh.retarget_tiles`). New `mesh.area_effects(area)` names what an area drives.
- An entrance deployed before this fix keeps its tiles' area. Re-running its original `world-entrance` command
  (with the same `--building`, if it had one) restamps them.

### Fixed — `world-reclaim`: no sea under reclaimed land, so a boat can no longer sail beneath it
- A reclaimed ocean cell writes no `Donor.txt`, so the engine loads its fallback land donor, `Block[12][10]`.
  That block is an open-ocean islet: its Sea1/Sea3/Sea4/Sea5 cover 97% of the cell. The water stayed in place
  under the new land. In-game, the boat sailed under a 6u flat reclaim, and stopped on the islet's hidden rim.
- Each reclaimed cell now also gets a hidden stub for those four water parts, so nothing stays in place under
  the land. A boat stops at the cell edge for every profile; the cliff profile was also boat-permeable before.
  Confirmed in game for the flat and cliff profiles.
- A `flat` slab raised above the water now shows open sky under its edge, where the free-riding sea used to
  show. `world-reclaim` warns when a raised flat slab has open sea beside it, and names the cells. Use
  `--profile cliff` for raised land (its rock wall comes down to the waterline) or `world-island` for a
  rounded coast.
- Every profile fills its cell at or above the waterline. A `flat` reclaim with a negative `--height` is now
  refused, since the cell has no water left to cover it. No `Donor.txt` is written, so nothing else about the
  cell changes. A cell reclaimed before this fix keeps the free-riding water until it is re-run with
  `--allow-overwrite`.

### Fixed — overworld block reads: a part name no longer matches a longer part that starts with it
- Reading a block's `sea4` sub-mesh could hand back its `Sea4f`, and `river` could hand back `RiverJoint`,
  depending on which one came first in the game bundle. Five reads were wrong: disc-4 (12,0) `sea4`,
  `river` at disc-1 (19,11) and disc-4 (5,16), and `river` at (16,15) on both discs, a block with no River.
- Every world verb that copies, mirrors or compares a block's parts inherited it. `world-mirror`'s
  identical-part check skipped disc-4 (12,0) when the parts were identical. A (19,11) donor pinned
  RiverJoint twice and never River. `world-island --disc 4` built its open sea from Sea4f.
- The lookup now matches the part name exactly. A block without the part reports "mesh not found".

### Fixed — `world-mountain`: no step in the grass fringe where two donor texture charts meet
- Where two of a donor's uv charts meet at a corner of a rock-to-grass contact triangle, the fringe's blades
  ended at a different height on either side of the shared edge: a dark rock tooth hanging below the fringe.
  Stock has 6 such seams in 2,536 shared fringe positions on disc 1, every one on a contact triangle, and 3 in
  Uaho's home.
- The carve now moves every rock corner at such a position onto one value already present there: one that flips
  no triangle's texture and moves the fewest corners. A position holding a plug or foot-course corner, or one
  with no flip-free value, is left and named.
- UV only: no position moves, every gate reads the same, and the step logs what it moved.
- Byte-neutral for a donor with no such seam: comp20 carves identically. Uaho moves 8 v values at 2 positions.

### Fixed — `world-mountain`: the rock's grass fringe meets the lawn where stock puts it
- Stock seats every rock-to-grass contact (rock wearing the fringed r10 c6-9 tile) on the tile's painted
  lawn line: 2,081 of 2,088 disc-1 contact-edge ends. A donor rim vertex that stood off it at home read as
  bare rock hitting the grass once carried onto open lawn. Uaho's SE end, a shore strip nobody saw at home,
  drew the owner's "no transition tile".
- The carve now snaps such a contact end onto the line, wherever the carried rock meets the zip grass. It
  moves the end in every rock corner at that position, and only where all of them are zip contacts: a
  position an interior tri fans at is left alone and named, because a snap there would open a v seam.
- UV only: no position moves, every gate reads the same, and the snap logs what it moved.
- Byte-neutral for a donor already on the line: comp20 carves identically. Uaho moves 3 v values at 2 rim
  positions.

### Fixed — `world-mountain`: small massifs seat on a continent interior (all-lawn spans, deployed neighbours)
- A span with no non-plain tri (a small donor's single-block seat in a continent's interior) used to refuse
  with "no coast to place against": the placement scan ranks candidates by clearance to the coast, and there was
  none to measure. Clearance is now unbounded there. The scan takes the candidate nearest the requested seat
  (rot 0 keeps its 0.75u preference), and the apron's coast taper sees no coast. Every downstream gate still runs.
- Byte-neutral wherever a coast exists. The rebuilt July Uaho bench and comp20's continent carve produce
  identical bytes before and after.
- A small donor beside DEPLOYED neighbour blocks now takes the multi-block span. It used to take the
  single-block pipeline, which loads only the seed block, so an apron lift reaching a border it shares with
  a deployed neighbour split the weld. The geometry gate refused it (Uaho at the west-seam R4 slot: 8 new
  once-edges on x=1472). Now a deployed neighbour inside the apron reach (and a fully covered core rect)
  routes the carve to the multi-block span, which loads the neighbour and lifts per position on both sides.
  - With no neighbour in the soup (the Uaho identity bench), the single-block pipeline runs byte-frozen.
  - The same A/B holds: the July bench and comp20 are byte-identical.
  - Uaho at the R4 slot now carves with every gate clean.

### Fixed — `world-mountain --foot-course`: a continuous fringe along the base, and no false walls at a corner
- Owner-filed on the R4 west-seam massif's SE corner (take 9's harness frames): a stretched transition tile, a
  grass triangle cutting into the mountain, and the streaks left when the texture was fixed vertically.
- Fringe u is a per-VERTEX function: arc length along the course (4.6u per tile), mirror-repeated across the
  contiguous exemplar strip (its right edge is an atlas gutter, so a plain repeat could not wrap). Before, every
  tri stretched its own arc extent over one full tile width: foot-to-foot u seams on most shared positions.
- Rock-vs-grass is asked of the TRI (the massif rises within 6u and the tri rises above the lawn), not of the
  nearest rim to its centroid — which at a buried rim painted a 52° face grass.
- A foot tri shallower than 25° (stock's rock-grass contact p01; p05 31°) is ground, and so is one reaching
  down to a BURIED rim (the donor's rim under the lawn, its free-base burial): as rock the first was a skirt
  and the second smeared the fringe's edge row; as plain face rock it read as a shard lying on the lawn.
- The foot-course tests carve a saddle that stands a real wall; the window test asserts "no apron lift" as
  the law it means (every grass vert above the plateau is a rim position).

### Fixed — `world-mountain --foot-course`: no rock lying on the ground, and a fringe course that matches stock
- Owner-filed on the R4 west-seam massif (take 8, judged from the first overworld harness run's
  frames): a thin rock sliver lying on the lawn, a squashed grass-to-rock transition band along
  the base, and one tri's fringe meeting its neighbour's rock top along a shared edge.
- The rock-vs-grass predicate also requires the NEAREST carried rim to stand above the lawn, and
  no foot tri lying wholly at or below the lawn is painted rock: a low slab beside a tall face
  rejoins the apron for its free-base burial instead of minting rock on a dip.
- Fringe v is a per-VERTEX function: at a carried rim vert the course finishes the donor's own cut
  r10 tile; elsewhere one full tile spans 3u of height over the lawn line (stock's short-contact
  density, p50 0.33 tile-heights/u over 1130 disc-1 rock-grass contacts). Before, each tri spread
  a full tile over its own span: 0.45–0.56 tile-heights/u on short courses (stock p90 0.34) and a
  different v for one vertex in every tri sharing it. Measured on the massif: fringe seams > 0.25
  tile 10/32 → 0/28 (stock 6/2536), base density 0.23–0.27 (owner-passed faces 0.23–0.29).

### Added — `PlayerWalkmesh(closed=...)`: triangles a script has closed
- `content.pathfind.PlayerWalkmesh` takes an opt-in `closed` set: the triangles a field script shuts after load
  (`EnablePathTriangle(n, 0)`, or a whole floor under `EnablePath`), which the walkmesh bytes on disk cannot show.
  They count as walls, and `standing_at` never opens them as an exit strip. Stock 116's fallen plank (triangle 217)
  is the case that needed it. The default is empty, so existing callers route exactly as before.

### Fixed — a verbatim fork shipped one English locale's field text as the other's
- **What broke.** The kit picked each language's copy of a field text block (`<block>.mes`) by content: a
  stopword score. That score reads the us and uk copies as the same language, so both took the SAME body in all
  64 real blocks. us got the UK copy in 35 blocks, and uk got the US copy in 29. A verbatim fork ships that text
  whole over the donor's block, so it overwrote one English locale's stock dialogue with the other's. This is live
  for blocks 2, 187 and 276 in `FF9CustomMap`. The same pick fed `--carry-text`, `dialogue-import`, `fork-report
  --explain`, `logic-map`, `eb-src` previews and the world-map marker renames.
- **The fix.** Each language's copy is now the asset the engine itself loads by resource path,
  `EmbeddedAsset/Text/<lang>/Field/<block>.mes`. It is read from the ResourceManager index in `mainData`, as
  battle text already was. Every `<n>.mes` asset in `resources.assets` has such a path, and all 64 blocks ship
  all 7 languages. A language a block does not ship is now absent, never another language's copy. The content
  score is only a fallback for an install whose index can't be read. There, us and uk are split by US/UK
  spelling, which separates all 64 blocks. A split that spelling can't make is reported on stderr, not passed
  silently. `extract_field_mes` now reads through `extract_field_mes_all_langs`, so the two can't disagree.
- **What moves.** us and uk text changes for every fork, carry and preview that read a real block. Other
  languages are unchanged.
- **Repairing a fork imported before the fix.** A re-deploy alone does NOT fix it: a verbatim fork keeps its
  text in `<NAME>.verbatim_mes.json`, written once at import, and every build re-ships that. Run
  `py tools/refresh_verbatim_text.py <fork dirs>` (a dry run; add `--apply`), then rebuild and re-deploy. It
  rewrites only the sidecar, from the donor the field.toml records, and only when its difference from the donor
  is exactly this defect. Anything else (a hand edit, another donor) is refused and named, so the rest of the
  project, its `[startup]` seed and retarget table included, is kept. On the existing playtest forks it finds
  103 sidecars, all exactly the defect. The world-map place-name override (`FF9CustomMap-world` `68.mes`)
  is not a sidecar. Its renames merge onto the deployed file, so remove the deployed file before re-applying
  them.

### Fixed — a battle AI patch landed on the wrong constant in a language whose script differs
- **What broke.** `[[scene.ai_patch]]` takes `at`, a constant's byte offset in the us donor (`battle-ai
  --sites`), and the build wrote that same offset in every language's own battle `.eb`, on the assumption that the
  bytecode is language-identical. It is not: 41 of the 562 stock battle scenes differ in length between languages
  (35 jp-only, 5 in all six non-us, 1 European-only), in AI entries 0-3. In those scenes 16,004 of the 25,521
  us-site/language pairs were refused late, at build, while validate (which composed us only) stayed green. 155
  more, in 39 scenes, silently wrote a DIFFERENT constant that happened to hold the same value. `[[scene.ai_insert]]`
  had the same flaw: its `at`/`before`/`after` locator resolved on each language's own bytes, so a jp function
  with an extra instruction took the fragment at a different point, or refused late. A `monster_count` spawn edit
  (which re-authors Main_Init, shifting every later entry) also stranded every donor-cited `at`.
- **The fix.** `at` is now only a citation. It resolves once, on the us donor, to a structural anchor (entry,
  function tag, instruction ordinal, constant ordinal), and each language's function is matched against the us
  one (`aipatch.correspond`). Instructions compare modulo their literal values. The match is a common prefix plus
  suffix, keeping only positions every such alignment agrees on, and every matched jump or switch must land
  alike. A constant with no provable counterpart, or holding another value there, refuses that language with a
  message naming it. `ai_insert` locators are carried the same way (`at = 0` stays a prepend everywhere).
  Validate now composes all 7 languages, and applies a `[scene.ledger]` to each, so it reports exactly what the
  build refuses. A donor offset now survives the `monster_count` rewrite. A patch into the Main_Init that
  `monster_count` re-authors is refused outright.
- **What moves.** The 521 identical scenes match one-to-one everywhere, so every existing patch there builds
  byte-identical. Across the divergent 41, 21,181 of the 25,521 pairs now patch. Each one lands on the
  instruction a stricter alignment (literals compared, only jump offsets masked) also picks. The 155 mispatches
  are refused or moved to their real counterpart. 433 pairs the offset used to carry are refused as unprovable:
  432 in `WM_9900`-`WM_9903`, whose other languages merge two us dialog blocks into one, plus one jp expression
  that differs around its constant.

### Fixed — a verbatim fork shipped the English `.eb` to all seven languages
- **What broke.** `import --verbatim` / `import-chain --verbatim` captured only the donor's `us` event script, and
  the build wrote it to every language. The bytecode is not language-identical: only 238 of 818 stock fields
  match across the seven. So a Japanese, French, German, Italian or Spanish player of a verbatim fork ran the
  English logic: its dialogue-window geometry, its text-pacing waits and its voice sound ids. Stock field 52's
  jp `.eb` is 5112 bytes, and the fork shipped the 5124-byte us one in its place.
- **The fix.** Import captures every language's donor in one pass over the bundle. `bin` keeps the us donor,
  and each other language sits beside it as `X.verbatim_eb.<lang>.bin`. The files are found by name, so the
  toml does not change. The build composes each language onto its own donor: the retarget, the field-load
  inserts, `[music]`, `[[logic_edit]]`, `[[logic_add]]` and the additive blocks. Each pass locates its own site.
  `--swap-player` now swaps every captured language, each on its own bytes, and `fetch-assets` never pairs a
  fresh language file with a kept `bin`.
- **When a language still ships the us logic, the build says so.** There are three cases:
  - no donor was captured for that language, which is every fork imported before this change;
  - composing onto that language's donor fails;
  - an authored edit would land on a different instruction there.
  The third is the new guard. An edit is located by op and old value inside its function, so where that
  function differs, a same-valued instruction elsewhere could be patched silently. The build compares where
  the edits landed, function shape and instruction ordinal, against us. Each case ships what every language
  shipped before and warns with the languages named. `import` also warns when the install lacks a language.
- **Upgrading an existing fork:** re-import it, or run `ff9mapkit fetch-assets --force` for a campaign. Until
  then it builds exactly as before, with the warning.
- Stock fields 50 and 52 were checked byte for byte. Each language now ships its own donor. Field 50's fr
  differs from us only outside the code, and its jp differs in expression constants. Field 52's jp keeps its
  own 5112-byte layout under a retarget. The non-English languages have not been playtested in game.
- Docs: the "bytecode is language-identical" statements are corrected in `GLOSSARY.md`,
  `CAMPAIGN_IMPORT.md`, `FORK_FIDELITY.md`, the field-script skill and the in-package docstrings.

### Fixed — replacing a kit-built field's `Main_Init` cut past entry 0
- **What broke.** The blank template's entry 0 parks Main_Loop (tag 1) 65 bytes past the entry's declared end,
  and `add_reinit` lists tag 10 after it in the table but before it in the file. `EbScript` ended each function
  at the next-LISTED `fpos`, unclamped, so Main_Init ran 65 bytes past entry 0, and also over Main_Reinit once
  there was one. `eb.edit.replace_function_body` cut to there. In a back-to-back layout that deleted the head of
  the next entry. In the blank's own layout it declared entry 0 65 bytes short of the new Main_Init, and for a
  small new body it raised a misleading 64KB-reach error instead. It also deleted Main_Reinit and pointed tag 10
  into the new Main_Init. `insert_in_function` / `remove_in_function` accepted offsets inside the parked margin,
  and growing tag 10 left Main_Loop behind, because `fpos` moved by table index. Exposed: `logic-edit` /
  `logic-add` on a novel field's Main_Init, and every `disasm` of one, which decoded Main_Reinit and 65 bytes of
  NOPs as Main_Init.
- **The fix.** A function now ends at the next body in ADDRESS order, never past its entry's end, and a function
  parked at or past the end is empty. `replace_function_body` moves `fpos` for the bodies after it in that same
  order. Replacing the parked function itself (the save-point director graft) keeps its old output byte for byte.
- **What moves.** Nothing stock: all 296096 functions of the 9753-binary corpus are listed in address order inside
  their entries, and the model bounds plus the replace/insert/remove outputs are byte-identical on every one. The
  bundled examples build byte-identical `.eb`s. `disasm` of a novel field now stops Main_Init at its own end.

### Added — `story-seed --hub` can derive a journey row that enters after the beat's own advance
- **The rule.** A journey row stamps the story state stock holds at the moment its own flow hands control
  into the row's entry (the member field and its entrance). Without the new flags nothing changes: the row
  is the state BEFORE the beat's advance, byte for byte as before. The advance's own writes are left to the
  advance, which the entry path still plays.
- **`--after-advance` (needs `--entrance N`) — verified hand-overs only.** It stamps a row only for a
  hand-over proven in the game, and today there is one: Dali at SC 2600, the wake room (field 352) handing
  over through its exit into the inn lobby (field 351) at entrance 6. Every other hand-over is refused (see
  the last refusal below). The hand-over it models: an entry behind one exit gateway of the room whose
  script writes SC := beat. Stock ran that advance in place, handed control back, and the player walked out
  through that exit. On top of the plain row, the row carries:
  - `entrance = N`, the exit's own entrance;
  - each read story bit that holds one literal value on every path through every SC := beat store (a
    value that differs from the plain row goes into `set_flags`, a 0 included);
  - what the exit's own walk-in writes before its `Field()`, with code that cannot run at that beat left out;
  - `party_remove` for each member the advance removes with `if PARTYCHK(c) RemoveParty(c)`, when every
    advance function of the beat does so. A re-add every path from the remove to the store passes cancels
    it; a conditional re-add is assumed not taken.
  Comments name every site, the stores that cannot run at that beat, the bits with no single value (`kept
  at the pre-phase value 1` when the plain row still stamps them, else `not carried`), and the conditional
  re-adds assumed not taken.
- **The post phase's write reader** follows the engine's expression stack: an assignment writes its
  left-hand variable only (`A := B` no longer counts B as written), `++`/`--` write their operand, and an
  assignment inside a condition is a store of unknown value. A bit store of any nonzero value sets the bit.
- **What `--after-advance` refuses** (exit 1, `story-seed: ...`):
  - a missing `--entrance`, or one that is not the exit's;
  - a beat that no member's script advances to;
  - an entry into the advance room itself (stock hands control back there without a `Field()`);
  - an entry that is not behind an exit of the advance room;
  - an advance whose own run leaves the scene after the store (its scripted warp is the hand-over);
  - a party change after the store (a remove, an add, the Party menu, `SetPartyReserve`);
  - a `RemoveParty` on the way to the store that is not `if PARTYCHK(c) RemoveParty(c)` on every path;
  - a store the advance's own run makes after the SC := beat store that moves the scenario counter, or a
    word the row stamps, off its value (the same store at the beat's or the stamp's own value is noted);
  - an exit that can re-set the scenario counter (an increment included), or a word the row stamps, at
    that beat;
  - an exit whose warp into the entry cannot run at that beat;
  - removes that would leave no member in the party;
  - **any hand-over not proven in the game**, however well it is modelled. This is checked last, so a
    hand-over the model cannot take is named for that instead. The message names the hand-over (advance
    room, beat, entry donor, entrance), lists the proven ones with their evidence, and says how to add one.
    The check sits in the library, in the post phase every `storyseed.hub_journey_toml` call takes, so the
    CLI and every other caller of it hit it; it has no flag and no keyword. The one route past it is
    `storyseed.unproven_candidate_row` (below), and a tripwire test fails if anything outside the kit's
    tests and `studies/story-trace/` calls it. `storyseed.PROVEN_HANDOVERS` is read-only.
- **What a proven hand-over covers.** The hand-over: the advance room, the beat, the exit and its entrance,
  and so what they add to the row. The rest of the row still comes from the chain passed, as a plain row
  does; the game checked the row built on the chain the evidence names (for Dali, F5's 12-member chain).
- **Adding a proven hand-over.** First a story-trace session proves it in the game. A harness under
  `studies/story-trace/` builds the candidate row with `storyseed.unproven_candidate_row`: the post-phase
  row without the proven-only check, the same data the proven row will stamp, marked by an id ending in
  `_candidate` (unless `slug=` is given) and a first comment saying it is unproven. That row, entered past
  the advance, must land on the state a traced stock walk hands over (the F5b/F5c protocol,
  `studies/story-trace/PLAN.md`). Then a code change adds it to `storyseed.PROVEN_HANDOVERS`, keyed
  `(advance room, beat, entry donor, entrance)`, with that session's label, its PLAN.md section and the
  chain it proved. The same change updates the pin in `tests/test_storyseed.py`
  (`test_post_phase_refuses_an_unproven_handover`) and adds a real-bytes test that the hand-over's row is
  the row proven in the game.
- **`--entrance N` without `--after-advance`.** The plain row plus `entrance = N`. If that entrance IS an
  exit of the advance room whose warp can run at the beat, it is refused (the entry lies after the
  advance), unless `--pre-phase-control` asks for the plain row there on purpose, as a calibration control.
  The row then says so in a comment. `--pre-phase-control` on an entrance that is not such an exit is
  refused.
- **`--name`** sets the menu label, escaped as a TOML string. The default label adds the phase or the
  entrance when one is given. The plain label is unchanged.
- **The row id** is `<chain>_<beat>`, plus `_e<N>`, `_post` or `_control` as given, from the CLI and the
  library call alike (`storyseed.hub_row_slug`); a candidate row adds `_candidate`. A new row never
  replaces a plain row of the same chain and beat. The four flags are refused without `--chain --beat --hub`.
- **Status.** Proven in the game at exactly one hand-over, Dali at SC 2600 entering the inn lobby (field 351)
  at entrance 6: story-trace session `story-rung5b2` (`studies/story-trace/PLAN.md`, F5c) read VERDICT
  PROVEN on all four halves (state, latches, party, walk). That is the only hand-over `--after-advance`
  accepts. The model also accepts other corpus hand-overs (among them 613@3125, 1450@9410, 1550@6300,
  1605@6625, 2301@9950, 2751@11100 and Dali's own 354@2610), and none of them was checked in the game, so
  each one is refused. Offline, a regression gate shows the plain rows, the deployed F5 hub's script bytes,
  the single-field seeds and `seed_chain` output are unchanged.

### Fixed — `eb.edit.insert_in_function` on an entry that repeats a function tag
- **What broke.** Stock repeats a tag in 15 entries across 14 of the 818 US field EVTs (field 2452 entry 4
  lists tag 1 twice). The insert moved the other functions' `fpos` by skipping every function with the
  edited TAG, so a prepend to the first tag 1 left the second one starting inside the inserted bytes.
- **The fix.** `fpos` now moves by function INDEX. `insert_in_function` and `remove_in_function` take
  `func_index=` to address a namesake past the first, sharing `replace_function_body`'s selector.

### Fixed — synthesized fields clear a stale ambient-error flag
- **What broke.** Every stock field's `Main_Init` opens with an ambient-sound prologue per slot. A `Byte[13]`
  (or `Byte[14]`) that arrives as 2, "the last field's ambient is still playing", becomes 9 in a field that owns
  no ambient. Stock then closes that with a tail that reports the 9 in a developer window and clears it. The kit's
  blank template is stock field 1357 through a provenance patch, and that patch dropped the whole tail, window and
  clear together. So every synthesized field kept the 9, and the next stock or verbatim field entered showed the
  report window. In session 1 of the story-trace F5b party test it appeared in 31101 after a hub revisit and
  twice voided the check. Verbatim forks carry their donor's own tail and were never affected.
- **The fix.** New `ff9mapkit.content.ambient`. `build_script` now restores the tail before any other pass, at
  stock's position just before `set MAP159 = 1`: `if Byte[13] == 9 { Byte[13] := 0 }` and the same for
  `Byte[14]`. Each statement is stock's own encoding, and there is no window: the kit field's text block has no
  such line, and the harness cannot close it. `classify` tells a script's tail apart (`restored`, `stock-tail`,
  `missing`) and refuses template drift.
- **What moves.** Every synthesized `.eb` grows by 38 bytes in entry 0. This covers `new`, BG-borrow, `--editable`
  and non-verbatim `--native` imports, campaign and journey synth members, gen-hub hubs and the bundled examples.
  Verbatim forks and the New-Game override are byte-identical. The vivi-hut golden moves from `2c6f18b9…` to
  `55d9b7b8…`, by exactly the tail. The blank, its 7 patches and the manifest's `blank.sha256` are unchanged, so
  no extracted template cache needs re-extracting.

### Fixed — the New-Game override stops its opening ambient before it warps (F-NG)
- **What broke.** Right before its `Field(50)`, stock field 70 marks `Byte[13] := 2`, starts its ambient 643 and
  sets the keep-playing flag. That is a same-id handoff, because field 50 owns 643 too. Stock only ever hands a
  playing ambient to a field that owns the same id (1040 of 1059 keep-flag warps, by a linear scan). The override
  swapped only the `Field()` literal. So every New-Game target was entered with 643 still playing and a 2 that its
  prologue turns into the error mark 9. The ambient clear above hid the 9 in a synthesized target. A verbatim fork
  of a donor with no ambient would still have shown the report window.
- **The fix.** The override now follows stock's exit rule. The decision reads the target's own script, resolved
  the way the engine resolves it: the FolderNames registration, the folder being wired, else the stock script.
  - When the target owns 643 (a fork of 50, such as the faithful opening's 6000), the handoff stays stock's, and
    only the literal changes.
  - Otherwise, 70's own exit stop is inserted right before `Int16[2] := 0; Field(<id>)`, where every stock exit
    puts it: `if Byte[13] < 9 { Byte[13] := 3 }; RunSoundCode1(20864, 643, 0)`. These are the 28 bytes of 70's
    disc-change branch. The same form appears 2,669 times across all 526 stock fields that own an ambient. The
    target then arrives with `Byte[13] = 3`, which its prologue turns into 0.
  - `wire_from_stock` inserts the stop. `retarget` inserts it or removes it (`eb.edit.remove_in_function`, the
    exact inverse of `insert_in_function`), so pointing New Game back at a 643 owner restores stock's handoff.
  - An override already on its target is upgraded too.
  - An override reshaped away from 70's warp is refused and reported as not wired, never half-wired.
  - New helpers: `content.ambient.ambient_id` / `exit_stop` and `newgame.set_handoff` / `handoff` /
    `target_ambient`.
- **What moves.** An override for a target that does not own 643 grows by 28 bytes. One for a 643 owner is
  byte-identical to before. The backups and reverts copy whole files, so they undo the insertion unchanged. A
  live override changes only when it is re-wired: `tools/retarget_newgame_warp.py <id>`, or `deploy_campaign`'s
  own re-wire. Offline, the real override runs to `Byte[13] = 3` at its warp (2 before the fix).
- **Proven in game (F-PROBE, 7/7).** `studies/story-trace/f_ng_probe.py` ran a full-opening New Game into the
  re-wired hub 4600 under the story trace. Field 70 wrote `Byte[13]` 1 → 2 at the play and 2 → 3 at the inserted
  stop, both before 4600's first write. 4600's prologue then wrote 3 → 0. There was no 9 and nothing for the tail
  to clear, and `[13]` and `[14]` read 0 in the hub. The harness has no audio channel, so the trace proves the
  stop instruction ran before the warp; the silence itself is heard, not measured.

### Known issues — the ambient clear
- **F-REDEPLOY: a deployed field changes only when it is rebuilt and redeployed.** The 47 synthesized fields
  deployed on the development machine keep the defect until then:
  - `FF9CustomMap`: 4010-4013, 6500, 30416, 30801, 30860-30863, 30870, 30880, 30883, 30890, 30900,
    30910-30912, 30920-30922, 30925, 30930, 30935-30937, 30945-30949, 30955, 30956, 30960, 31100, 31113, 31114;
  - `FF9CustomMap-world`: 4600, 6601-6603;
  - `FF9CustomMap-schema`: 30820-30821;
  - `FF9CustomMap-msgs`: 30601-30603.

  **Do not rebuild them from source**: a field deployed before later kit changes rebuilds with those changes
  too. 4600 and 6601-6603 rebuilt +51 bytes, not +38. The extra changes are the moved entry-settle hold, blob
  shadows, animation-block padding and, on 6602, a talk-window movement lock. The rebuild also writes a newer
  `JournalPatch.txt`. Redeploy instead with `tools/ambient_splice.py <id> --mod-folder <folder>` (dry run; add
  `--apply` with the game closed). It writes the live `.eb` plus exactly the tail, checked instruction by
  instruction, and nothing else, so registrations and the New-Game override stay as they are and need no
  re-wire.

  Status: **done on the development machine. All 47 carry the clear, and every one is proven in game** under
  the story trace (`studies/story-trace/f_redeploy_*.py`).
  - 4600, on the real New-Game route. Its prologue marks `Byte[13]` 2 → 9 and the tail clears it 9 → 0.
  - 6601, 6602 and 6603, each entered with both slots arriving as 2. Each marks both 9 and clears both to 0,
    which proves slot 1 (`Byte[14]`) in game for the first time. Each room's own NPC still plays as deployed.
  - 31113 and 31114 were redeployed by the F5c session and proven there.
  - The other 41 were spliced one id at a time and proven in one run (`f_redeploy_rest.py`). These are 36 in
    `FF9CustomMap`, 2 in `FF9CustomMap-schema` and 3 in `FF9CustomMap-msgs`. Each was entered with both slots
    arriving as 2. Each marked both 9 and cleared both to 0, at the instruction offsets predicted from its own
    bytes.

  A read-only check: `ambient.classify` on the `field/us/*.eb.bytes` of these 47 ids reads `missing` before a
  redeploy and `restored` after. It now reads `restored` for all 47. Run over a whole folder, it reads `stock-tail` for every verbatim fork, and it raises
  `ValueError` on the New-Game override in `FF9CustomMap-world` (`evt_alex1_ts_opening`, stock field 70, one
  of the five stock fields with no tail). A loop over a folder must skip that file or catch the error.
- **F-NG: fixed (above), and the development machine's live override is re-wired.** The
  `FF9CustomMap-world` override (→ 4600) carries the stop since F-PROBE. Any other override copy changes only
  when it is re-wired.
- **F-WARP: kit warps do not write stock's exit idiom.** Choice, event, ladder and jump warps, and remapped
  same-id handoffs, skip stock's `if Byte[13] < 9 { Byte[13] := 3 }` before `Field()`, so they can leave an
  ambient sound playing. Into a synthesized field they no longer leave a 9 behind. Into a stock or verbatim field
  that owns no ambient, that field's own tail still shows the report window.
- **F-IMPORT: BG-borrow, `--editable` and non-verbatim `--native` imports lose the donor's ambient sound.** Their
  `Main_Init` takes its ambient ids from the blank (65535, none), so the room is silent where stock plays its
  ambient. `--verbatim` keeps it. Tracked as row 15 of `docs/FORK_FIDELITY.md`.

### Added — `fork-report --trace`: what a field's scripts actually wrote, and what a fork of it gets wrong
- **The stock walk alone (`--trace RUN...`).** Under the report, every story write the recorded stock runs
  made in this field: the instruction it joined to, and in how many runs. The static Story-writes candidates
  are split into three groups. The first is written by the field's own script on these walks, with each value
  and its run count. The second is never run, which is no evidence. The third is traced writes no candidate
  lists.
- **Against a fork (`--fork-trace RUN...`).** The story-trace set difference cut to this field: STOCK ONLY,
  FORK ONLY, UNSTABLE, seams, REACHED ONLY ACROSS A SEAM, neighbour-byte clobbers, pre-empted seed values and
  join failures. The whole comparison's totals follow (join failures and member donor mismatches included), so
  a clean field in a broken chain never reads clean.
- **Chains.** `--member FORK=DONOR,...` names a chain's members. Two cases are flagged: a fork run that walks
  into the real game with no member set (its rows there would silently match stock), and fork rows that name no
  real donor (no ForkDonorPatch row, no `--donor`).
- Reads runs exactly as `story-trace` does, with the same `--donor`/`--script`/`--fork-script`/`--fork-root`/
  `--lang`. A trace option with nothing to read is refused, and so is `--trace` with `--explain`. Without
  `--trace` the report is unchanged. Traces need an engine with memoria-patch s88 (the dev engine), recorded by
  the in-game test harness.

### Fixed — `story-trace` reads a few cases more truthfully
- **Alignment.** A fork function is no longer aligned to its donor when a same-shape expression was inserted
  in it. The old check filed the fork's real store as its `[startup]` prepend, and then as PRE-EMPTED.
- **Seams.** A crossing counts each run once, and names every real field any run walked across it.
- **Repeated flags.** `--fork` given twice now accumulates. Before, only the last one was kept.
- **Refusals and errors.** `--donor`/`--fork-script` with no `--fork` are refused, and so is a `--donor` that
  contradicts a `--member`. An unreadable `--script` is a message, not a traceback.

### Fixed — `tools/deploy_field.py` backups can no longer be overwritten by a same-second deploy
- **What broke.** Every pre-deploy backup was named `<file>.preDEPLOY.<STAMP>` with a one-second stamp. When
  a scripted batch landed two deploys in one second, the later one's backups replaced the earlier one's. By
  then they held the earlier field's own `FieldScene` line and ForkDonorPatch row. The earlier field's revert
  deleted its `.eb` but restored its registration, which is the null-.eb black screen. Six story-trace
  rung-3 forks and one fight-ledger bench had such a revert.
- **The fix.** New `ff9mapkit.deploybackup`. The stamp is now to the microsecond, and each deploy claims it by
  writing its DictionaryPatch backup create-exclusive. A taken name gets a `-<n>` suffix. Every other backup is
  also written create-exclusive: if its name is already taken, the deploy stops with a message instead of
  replacing the file.
- **Reverts written before the fix.** `tools/repair_collided_backups.py` scans `tools/scroll_out` for them.
  `--plan` checks each one and simulates its revert against the live folder without writing anything.
  `--repair` removes the earlier field's own lines from the shared DictionaryPatch/ForkDonorPatch backups and
  keeps the originals as `<name>.collided-orig`. It refuses whenever the other backups cannot show exactly
  which lines that deploy wrote.

### Fixed — `tools/build_memoria.py --no-deploy` no longer deploys the two sibling DLLs
- **What leaked.** `--no-deploy` passed `-p:DWIXNoDeploy=true`, which s45 honored only in
  `Assembly-CSharp.csproj`. msbuild builds `Memoria.Prime` and `UnityEngine.UI` first, and each has its
  own `AfterBuild` Deploy with no condition. So every compile check copied their `.dll` and a freshly
  generated `.dll.mdb` over both arches of the live install, with no backup.
- **The engine side.** New stack patch `s91-sibling-afterbuild-nodeploy.patch` gives both targets the
  s45 condition. msbuild passes the property down to referenced projects, so one flag now switches off
  all three deploys. The siblings are still compiled, so an edit to them is still checked.
- **The wrapper side.**
  - `--no-deploy` refuses unless every Deploy task in Assembly-CSharp's ProjectReference closure is gated.
  - It sha-compares all 12 live engine files (each DLL and its `.mdb`, both arches) before and after the
    build. This also runs when the build fails, because a sibling deploys before Assembly-CSharp compiles.
  - On any drift it exits 4, names each changed file, and keeps the changed DLLs' previous bytes where
    `restore_memoria_dll.py` can restore them.
  - It prints "NOTHING deployed" only after that comparison passes.

### Added — Photo mode (`[photo]`): the player pans, hides and tints, and gets the camera back
- **A bare `[photo]` gives any novel field a photo mode.**
  - **Open (Select):** stops the player and takes the camera exactly where it is.
  - **Pan (d-pad):** 4 px of the painting a tick, never past the camera's own scroll box.
  - **Hide (R1):** hides the next step of `hide`: the player, an `[[npc]]` or `[[prop]]` by name, then `"all"`.
  - **Grade (L1):** toggles a held warm tint.
  - **Close (Cancel):** puts back exactly what was hidden (an object already hidden stays hidden), clears the tint,
    gives control back and eases the camera onto the player. The camera follows the player if they walk off at once,
    so it lands on them with no snap.

  Every button is rebindable: open to Select, L1, R1, L2 or R2; the others to those or Cancel. On the Japanese
  build, where scripts see Cancel and Confirm swapped, the player's own Cancel still closes it.
- **Safety.**
  - It opens only after a second of player control, so never mid-cutscene, mid-dialogue (one that stops the player,
    as dialogue does by default) or the instant one ends.
  - It closes itself with the same exact restore when anything else takes over: a script giving control back, a
    conductor scene starting, a camera switch.
  - It writes no story flag and no field variable (its state is its own script's locals).
  - It never switches the camera services off, which would silently drop every scripted camera move.
- **Refusals (one text in validate, `lint` and the build).** The first four are the hard ones:
  - forks (a donor, `[verbatim_eb]`, a borrowed camera or background; `lint-campaign` and `deploy_field` refuse the
    forked-member and live-donor-row cases);
  - an open button another feature already polls on the field (`[ate]`, a hire pool, including one written as the
    shoulder's physical int, or `[siege]`);
  - hide targets that do not exist the whole visit, or can be busy when it opens (flag- or scenario-gated, behavior
    units, carriers, held props, a `lock = false` NPC, an actor of a `[[cutscene]]` that leaves the player free);
  - a field where no camera can pan.

  Also refused: Start, Menu, the d-pad, Confirm and Special as photo buttons; `"all"` not last; more than 8 steps
  or 15 objects; a camera `range` / `viewport` of the wrong shape.
- **The build re-checks the finished script** (build only): no other script moves the camera, switches camera
  services off or polls the open button; each hide target is the object the toml names, created under its own slot.
- **Reports:** the build prints each camera's pan box for 4:3 and 16:9 and notes a room whose X is pinned under
  widescreen. `lint` adds only notes to act on (a `mask_buttons` that blocks opening or panning; `"all"` beside
  pooled units), so a valid `[photo]` lints clean.
- **Byte identity:** a field without `[photo]` never reaches its code, and the vivi-hut oracle is unchanged.
- **Proof:**
  - **Rung 0** proved every mechanism with a study-local script, 154/154 checks over six harness runs, and the owner
    playtested it (hotkeys, pan speed and exit glide confirmed; the one defect, a snap when walking during the exit
    glide, fixed by re-issuing the release every tick).
  - **Rung 1 in-game (bench 30956, 16/16):** everything above, authored only through `[photo]`, including the first
    in-game flags-hide of an NPC.
  - **Offline:** the daemon runs tick by tick in a camera model calibrated on rung 0's measurements
    (`tests/_ebengine.py`).

  `docs/FORMAT.md` § `[photo]`; studies/photo-mode/PLAN.md.

### Added — `[[prop]] motion = { height = N }` holds a prop at a height
- **A non-zero `height` on its own is now a hold**: the prop stays at that height, re-placed each tick by the
  field's motion script like any other mover (walk-through, shadowless). Before, `motion` needed a `radius`,
  `to`, `bob` or `turn`, so the only way to raise a still prop was a ±1 bob, and the new bob lint rightly called
  that bob too small to see. A hold takes no clock; a field whose only movers are holds gets a script with no
  counters at all. `height = 0` alone is still refused (it would do nothing). In-game: a hold at 300 draws
  exactly where the ±1 bob did, beside other movers (bench 30948, 5/5) and alone on its field (bench 30949, 4/4).

### Added — `lint` warns when a `[[prop]] motion` bob will not read as a bob
- **A small, slow bob on a path toward or away from the camera is invisible**, and `ff9mapkit lint` now says
  so. Such a path already carries the prop up and down the screen (at a 48° pitch a unit of depth moves it about
  1.45 times as far as a unit of height), and a bob small and slow next to that folds into it. The owner saw this
  on bench 30946: a cask bobbing +-60 every 256 ticks on a 128-tick orbit showed no bob. A bob reads when its own
  up-and-down is faster on screen than the path's at every point of the lap, or out-travels the path's; a 2- or
  3-tick bob is a flicker. lint judges every bob on the part of its path each camera shows, and gives one note
  per prop with only fixes it has checked on every camera that shows the fixed prop: the longest bob period that
  reads (never a 9th clock, whatever mix of the notes' fixes is applied), or a larger amp that keeps the bob's lowest point,
  never snapping, crossing a camera's plane or straying further off a canvas than the author's bob. A legal
  16-mover field on 8-16 cameras lints in a few seconds. `docs/FORMAT.md` § A bob that reads.
- **In-game proof that the height is drawn** (bench 30948): a prop held at height 300 draws 76 px above the
  floor at 720p and a 0..300 bob sweeps the same band (5/5; the rung-1 proof had read only the event pos).

### Fixed — `[[prop]] motion`'s shadow rule states the right reason
- An airborne mover still needs `shadow = false`, but the reason was wrong: the engine draws the blob at the
  prop's own height, a dark disc in mid-air, not on the floor below.

### Added — `[[prop]] motion`: props that orbit, shuttle, bob, spin and swing
- **A `[[prop]]` gains `motion = { ... }`** (the sine-kit arc, board entry #7, rung 1). An orbit (`radius`) or
  a sine-eased shuttle (`to`), a `height`, a vertical `bob` and a facing channel (`turn = "travel"`, `"spin"`
  or `"swing"`, with the prop's `face` as an offset) combine on one prop. `period` is exact in ticks; `phase`
  and `reverse` place the cycle. See `docs/FORMAT.md` § Computed motion.
- **One latch-free daemon per field** re-places every mover each tick with `MoveInstantXZYEx` (0xAD) and
  `TurnInstantEx` (0x87) from `B_SIN2`/`B_COS2`, on angles masked into [0, 4095]. On that range the engine's
  float32 `rsin` equals the exact truncated sine, so the predictor in `content/motion.py` is an integer table
  that gives every tick exactly (it reproduces rung 0's in-game path for n < 771). There is one clock per
  distinct period, in the daemon's own `Instance.Int16` locals at byte offsets 0, 2, …: no flags, no Map or
  Global variables, nothing saved. The daemon audits its own emitted bytes against an op and a token
  allowlist.
- **THE ORDER LAW replaces rung 0's latch.** The build arms the daemon in Main_Init right after the last
  mover's `InitObject`, and proves on the final bytes, by dominance, that every mover is created before it on
  every path. Objects first run the frame after they are created, in creation order, so each mover's
  straight-line Init (checked against an op allowlist) finishes before tick 0 writes pose 0. The daemon reads
  nothing outside its own locals, so it needs no ready bits, and no movement latch (which would freeze the
  props through every entry cutscene).
- **Refusals**, with one text in validate, `lint` and the build: novel fields only (no `[verbatim_eb]`, no
  donor: 0xAD and 0x87 carry per-field hotfixes keyed on the donor id; `lint-campaign` refuses a member the
  manifest forks from a real field); a prop that changes position needs
  `collision = false` and an airborne one `shadow = false`; no airborne mover on a field with
  `[field] mapconfig`; no `requires_flag`, `requires_flag_clear`, `attach_to` or composite archetype on a
  mover; at most 16 movers and 8 periods; `motion` on an `[[npc]]`. The build also checks each mover's slot
  (its SetModel is the toml's model; not a player/party alias uid), its Init, and the 64-stride law (a
  STARTSEQ from entry S-64, such as a ladder climb, would dispose the object at slot S).
- **The build prints each mover's exact path**: bounds, the largest step per tick, ticks 0-3, a shuttle's far
  end, and `SNAPS` past the smoother's 400 u or 45 degrees per tick (which `lint` repeats as an advisory).
  **`ff9mapkit motion <field.toml> [--csv OUT] [--ticks N]`** prints the same lines without building and
  writes the per-tick path.
- **Byte identity:** a field without `motion` builds byte for byte as before; the arm step runs only when some
  `[[prop]]` has one.
- **In-game proof** (harness, `studies/sine-kit` rung 1, bench 30946/30947): 26/26. Eight props (orbits, a
  reversed orbit, a shuttle, a spin, a swing, the r 8191 edge, a static control) matched the predictor in 979 of
  979 samples, worst error 0, from the first frame, across a re-entry, past 1024 ticks and through a battle
  (the motion resumes mid-cycle). The daemon-first mutant loses tick 0, as THE ORDER LAW predicts.

### Fixed — `shadow = false` works on a field that ships MapConfigData, for every actor
- **The player, an `[[npc]]`, a `[[chest]]` and a `[[savepoint]]` now honour `shadow = false` on an MCF field.**
  The key used to be ignored there with a build warning, because the MCF (`fldmcf`) sets every actor's shadow
  itself. The one lever a script has there is off, and the build now uses it. It emits stock's `DisableShadow` at
  the actor's Init tail, as the rung-3 set pieces already do, on synthesized forks and on kit actors added to a
  verbatim fork that ships its donor's MCF.
- **Whatever would turn the shadow back on is handled where it happens.** The save act's two landing
  `EnableShadow` ops become `DisableShadow`, so a save no longer brings the moogle's shadow back. The player is
  the only kit actor that jumps. The engine turns a jumper's shadow back on when it lands (`FinishJump`), so the
  kit re-disables it before the RETURN of every player function that Jumps: its jump arcs and ladder climbs. All
  51 stock jump arcs and 52 stock ladder climbs have exactly one RETURN and take the insert. During the landing
  animation the shadow still shows.
- The build warning now names only `{ size, intensity }` tables, whose values the MCF overwrites. `true` and
  `false` both take effect.
- **Byte identity:** a field without an MCF builds byte for byte as before. On an MCF field the build changes by
  exactly the `DisableShadow` ops of the `false` actors plus the act's swapped landings. `tests/test_shadow.py`
  and `tests/test_verbatim.py` pin this with a real `[field] mapconfig`. Seven mutations (never disable, no
  post-jump re-disable, the act unwired, the synth NPC, the cask, the verbatim NPC, the verbatim chest) each turn
  a test red.
- **In-game proven** (harness, `studies/actor-shadow` rung 4, bench 30937: the set-pieces bench on field 1607's
  MCF, with `shadow = false` on the player, the chest, a save point and an NPC, plus a player `[[jump]]`). Against
  a HEAD-identical control, those four actors' spawn boxes read 1.05-1.11 on/control, and the untouched actors
  read 1.000. After the jump, the landed player's feet read 1.160 against a build without the post-jump
  re-disable, where the engine had brought the full blob back (1.158 against control). The noise floor is 0.999.

### Fixed — on a field that ships MapConfigData, a held or stock-dark prop no longer casts the MCF's shadow
- **A `[[prop]]` part that must not cast now gets stock's `DisableShadow` when the field ships an MCF.** That
  covers a held prop (`attach_to`, `[[npc]] holds`), a model stock keeps dark (`STOCK_CASTS`: the tent, the
  cactus, the save book), and `shadow = false`. The MCF service (`fldmcf`) gives every actor a shadow, and on
  such a field the kit emitted nothing. So a native, editable or BG-borrow fork drew a blob under a tent, and a
  large dark one under a held cup; stock switches both off in the object's Init (139 of its 140 held objects).
  The op goes at the Init tail, straight into the RETURN, where stock puts it on 86 free-standing and 37 held
  objects. It sets character attribute bit 16, which the MCF's per-frame writes never clear. Kit props on a
  verbatim fork get it too, when the fork ships its donor's MCF.
- A `[[prop]]`'s `shadow = false` / `true` now take effect on an MCF field (off / the MCF's shadow). Only a
  `{ size, intensity }` table is still reported as ignored.
- **Byte identity:** a field without an MCF builds byte for byte as before. On an MCF field the build changes by
  exactly one `DisableShadow` per prop part that must not cast. `tests/test_shadow.py` pins this with a real
  `[field] mapconfig`, and `tests/test_verbatim.py` covers the verbatim fork. Each is mutation-checked: no op,
  held-only, the verbatim path unwired, `holds` unwired.
- **In-game proven** (harness, `studies/actor-shadow` rung 3, bench 30936: the set-pieces bench shipping field
  1607's MCF). The control is the same toml built by the old code, byte-identical to it. Against that control,
  the floor under the stock-dark cactus reads 1.107 on/control and the holder's feet 1.19: the MCF blobs under
  the cactus and the held cup are gone. Every casting actor reads 1.000.

### Fixed — a `[[platform]]` land ride no longer throws the player sideways
- **A Map var index is a byte offset, not a slot number.** `EventContext.mapvar` is 80 bytes, and the engine reads
  an Int16 at index k from bytes k and k+1. The ride kept its state in Int16s at 3, 4, 5 and 6, so they overlapped.
  Capturing the boarding x, then z, then height left the stored x holding one byte of the height and one of z. The
  ride starts from that x. Boarding at x = -540, the first ride frame put the player at x = 7203.
- **The ride state now sits at bytes 70-77** (Int16s at 70, 72, 74 and 76). Those bytes are clear of the object-Init
  position scratch (0-7), the ladder (2), every kit Map bit band, and nearly every stock script.
- **The cutscene `wait_signal` guard moves from 3 to 68.** At 3 it shared a byte with the ladder's scratch at 2 and
  with the Init scratch's y and z.
- Proven in-game by the harness on bench 30960 (`studies/platform-land/`), an A/B on one scene. With the old layout,
  the first ride frames match the offline model exactly (7203, 7036, 6869, …). With the fix, every sampled ride
  frame is within 1 unit of the straight line from the boarding point to the landing (9/9 checks).
  `tests/test_mapvar_layout.py` checks the declared constants, each emitter's bytes and a whole built field, and it
  runs the ride on a byte-offset model of `mapvar`. With the old constants patched back in, 10 of its 16 tests fail.

### Fixed — an authored shadow `intensity` stops at 15, because the engine's blob colour wraps after it
- **`shadow = { intensity = N }` now takes 0–15, not 0–31**, on `[player]`, `[[npc]]`, `[[prop]]`, `[[chest]]`
  and `[[savepoint]]`. The kit emits `SetShadowAmplifier(intensity << 3)`, and the op's one-byte argument encodes
  all of 0–31. But `EventEngine.SetRenderer` draws the blob in colour `(Byte)(amp * 2)`, so from 16 the colour
  wraps: 16 drew no shadow at all, and 31 drew the same as 15. An author asking for a darker shadow got a lighter
  one or none. Validate (and the build) now refuse 16–31. The message explains the wrap and names the model's
  census value when the model is known (`[[npc]]`, and every build-time resolve).
- **The census is unchanged.** Models 200 and 488 carry stock's own MapConfigData intensity 16, which wraps the
  same way in stock, so an absent key still emits it and still matches stock.
- **In-game proven** (harness, bench 30922, `studies/actor-shadow/intensity_wrap.py`). Two runs swap the
  intensities between the same four NPC slots. The same slot at 15 and at 31 is pixel-identical, within each run's
  own repeat-shot noise, and so is 16 against 0. Against a no-shadow control, 15 and 31 darken the floor by 8–11%
  luminance, and 16 and 0 read 0.998–1.000. `tests/test_shadow_intensity_wrap.py` pins the cap to the engine's
  colour formula (`shadow.blob_colour`). Each test is mutation-checked.

### Fixed — a kit-built player is the player from its first tick, so 2507's fork keeps it on the walkmesh
- **Every synthesized field's player took ~1.6 s to become the player.** The blank template's player Init
  carries eight stale `RunSoundCode(4616, 912)` preloads, and the build zero-filled them to stop the per-frame
  "Music Id 912" exception. But `0x00` is not a no-op in the engine: `DoEventCode` `case NOP` returns 1, a
  one-tick yield. The 48 zero bytes sat between `SetModel` and `DefinePlayerCharacter`, so the player's
  controller existed with `isPlayer` false for ~48 ticks.
- **That window is where 2507's delayed hotfix struck.** `FieldMap.DelayedActiveTri` runs 0.5 s after load and
  detaches every controller whose `isPlayer` is false. On a `--native`, `--editable` or BG-borrow fork with a
  donor row it caught the player, who then walked off the stairwell walkway. `--verbatim` forks run the real
  script and were never affected.
- **The build now jumps over those ops instead** (`content.npc.neutralize_player_audio_cruft`, via the new
  `eb.edit.skip_range`). The player's Init runs in one tick and binds before the pass, as the real one does. The
  re-attach guard added for this (`content.walkmesh_hotfix.reattach_player`, never released) is removed.
- **The entry-settle hold moved ahead of Main_Init's `set MAP159 = 1`.** With the player ready on its first tick,
  its own handshake grant would have handed control back during the black hold. Main is now "not ready" for the
  hold, so the template's handshake grants when it ends, and `[player] locked_entrances` stays covered by the two
  sites `content.entrylock` already gates. A Main_Init without that handshake keeps the old
  `DisableMove; Wait; EnableMove` before the reveal fade.
- **`eb.edit.nop_range` / `nop_cinematics` now document that each 0x00 costs one event tick.** Their behavior
  is unchanged.
- Every synthesized field builds different bytes; the vivi-hut build golden is re-pinned.
- **In-game (harness, no guard anywhere):** `--editable`, `--native` and BG-borrow forks of 2507 with a donor
  row all stop at the real field's exact edge point, as does the real field. On the borrow, 3 s after arrival,
  the HUD shows the chests detached (the pass fired) and the player still on its triangle. Each kit player is
  published 2–4 frames after the switch (was ~1.7 s), and control returns when the settle hold ends. 9/9 and
  14/14, no engine exceptions (`studies/fork-walkmesh-hotfix/FINDINGS.md`). The entry still settles unseen:
  owner-confirmed on a warp into the waystation (6500), no drift.

### Fixed — `fetch-assets` restores a campaign member's missing MapConfigData
- **A member whose toml declares `[field] mapconfig` now requires that file.** Both fork writers (borrow and
  native) emit `mapconfig.bytes` and the line, and the build refuses a member whose MCF is absent. But
  `campaign.missing_assets` checked only the fixed per-mode set (camera, walkmesh, native scene). So a member with
  its art present and its MCF gone was never reported, and `fetch-assets` skipped it as complete. The required
  set now adds the MCF the member's own toml names (`campaign._declared_mapconfig`). A member forked before the
  writers emitted the line has no key and is not asked for one; stolen-ember's HEARTH and CHAPEL are such members.
- Proven on a copy of stolen-ember with only TRAIL's `mapconfig.bytes` deleted: `fetch-assets` restores it,
  byte-identical to the original. `tests/test_campaign.py` covers borrow, native and verbatim members, values
  that point out of the member folder, and the fetch itself. Each is mutation-checked.

### Fixed — a plain BG-borrow `import` records its donor, so it gets a ForkDonorPatch row
- **`ff9mapkit import <field>` (BG-borrow) now writes `[field] source_field = <donor id>`**, as `--native`,
  `--verbatim` and `--editable` do. A standalone borrow used to get no ForkDonorPatch row while the same borrow as
  a campaign member got one from `plan.members`, so the two disagreed. Without the row, the custom engine's
  `EffectiveFieldId` gates never fired on a standalone borrow.
- **Only the id-keyed gates change.** A borrow runs on the donor's own `.bgs`/`.bgi` under the donor's FBG name,
  so the name-keyed ones (s31 overlay offsets, s32) already resolved. Now 2161's tri 69 comes from the engine (a
  borrow lost it outright before: no row and no prepend), 2507's delayed pass fires (the chests settle, then their
  landing tris drop), and the in-field menu LOCATION shows the donor's place name instead of a blank
  (`[field] location = "…"` still overrides it). A borrow of 2507 keeps its player through the
  first-tick player bind above.
- **What else sees the donor:** `lint` and the deploy-time text guard accept the donor's own text block, as they do
  for a native fork, and the Workspace Place tab places content on the donor's real room, which is the room a
  borrow renders. A fork forked in place on the donor's id, or whose donor id did not resolve, records nothing.
- **In-game (harness):** a 2507 borrow with the row and the same toml without it, one launch. With the row the
  chests read triangle -1 (the pass fired), without it they sit on the landing; the player stays on the walkway
  on both and stops where the real field's does; the menu LOCATION reads "I. Castle/Stairwell" with the row and
  is blank without it. 14/14, no engine exceptions (`studies/fork-walkmesh-hotfix/`).
- **A borrow of 2356 gets its walkmesh hotfix.** The borrow path now writes the same walkmesh-hotfix line as the
  other imports, so 2356's raw-gated toggle (no row can fire it) is prepended; the path used to write none, and
  the hotfix was lost. A borrow runs on the donor's own `.bgi`, so the toggled tris are exactly the donor's.
  **In-game (harness):** the 2356 borrow with the toggle line and without it (the chest removed from both,
  since its ~268u collision walls off the whole patch). Without it the player walks onto tri 80; with it the
  player is held on tri 5 at the patch edge. 5/5, no engine exceptions.

### Fixed — an `import --editable` fork records its donor, so it gets a ForkDonorPatch row
- **`import --editable` now writes `[field] source_field = <donor id>`**, as `--native`, `--verbatim` and every
  campaign member already did. That key is the only thing `deploy_field` and `build --out` turn into the
  ForkDonorPatch `<forkId> <donorId>` row. Without it, the custom engine's `EffectiveFieldId` gates never fired
  on a standalone editable fork: the walkmesh hotfixes, off-mesh exemptions, the 406 tri-keyed collision rule,
  smooth-cam exclusions, and the in-field menu location, which read blank.
- **2507 (Ipsen's Castle stairwell) keeps its delayed walkmesh hotfix on an editable fork.** The engine drops
  tris 174/175/177/178 0.5 s after load, after the chest props settle onto them, so no Main_Init prepend can
  reproduce it. The editable toml used to say the hotfix was lost. 2161's tri 69 now comes from the engine as it
  does on native forks, instead of the kit's prepend.
- **What the row does not touch:** the name-keyed overlay offsets (s31 `FieldMapExtraOffset.SetOffset`) run only
  on the `.bgs` load path. An editable fork ships a `.bgx` scene, so its re-sliced layers are never offset by the
  donor's overlay indices. The donor-keyed gates do assume the donor's walkmesh tri ids and object uids, and a
  reshaped `walkmesh.obj` can move them. With the id recorded, the fork walkmesh-literal lint's engine-hotfix lane
  now checks those tris on an editable fork too.
- **The Workspace Place tab still places an editable fork on its own surface**, its `walkmesh.obj` and
  `[[layers]]`, not on the donor's real room, which a recorded donor would otherwise select. A reshaped or
  repainted fork keeps its own geometry and art.
- An editable fork on the donor's own id (in place) still omits the key. A donor that does not resolve still
  gets the 2161 prepend and the "LOST" note for 2507, which now names the key to set.
- **In-game (harness A/B):** two slots built from one `import 2507 --editable`, differing only in the key.
  With the row, `DelayedActiveTri` fired: a HUD reading the walkmesh triangle under each carried chest showed
  -1 (detached), against 178 and 174 without it. The same run found that the coroutine also detaches the
  kit-built player, including on `--native` forks, which already had the row. The entry above fixes that.
  (`studies/fork-walkmesh-hotfix/`)

### Added — floor sensors: a `[behavior]` tree asks the engine which walkmesh floor an actor is on
- **`on_floor` / `same_floor` / `other_floor` conditions and a `floor:<who>` HUD source** (the walkmesh-sensor
  arc, board entry #2, in-game proven by the harness on two benches). The engine's own `B_BGIFLOOR` read — the
  floor under the player or any unit, recomputed every frame — replaces nothing the kit could compute: a
  `same_floor`-gated chaser no longer runs into the lip of a terrace it cannot climb. Floors are named by the
  walkmesh OBJ's `o`/`g` lines (or given as integers) and resolved against the mesh the field SHIPS.
- **THE SENSOR-MIRROR LAW:** the token runs only in the ticker's mirror block (the player via `B_PTR(250)` behind
  the staged latch; a unit via its uid inside its active gate, with an inactive arm writing −1); conditions read
  the Int16 mirrors. **THE UNKNOWN-FLOOR LAW:** −1 is never a floor — `Invert` refuses a sensor condition,
  `not_on_floor`/`not_same_floor`/`not_other_floor` are refused by name, `Main_Init` presets every mirror to −1,
  and a pooled unit's activation seeds its floor from the player's. Each read is followed by THE BATTLE-BYTE
  FOLD (a battle backs the engine's floor up into a byte, so an unknown floor came back as 255; it folds to −1).
  A class name as a condition's self is refused outside its own tree (Python API). A field with no floor verb
  compiles byte-identically.
- `behavior lint`'s pursuit sweep checks only same-floor pairs for a `same_floor`-gated chase and names the
  cross-floor jams it skipped; `behavior compile` lists each sensed actor, its mirror, and a HUD row that
  shows its live triangle for debugging. `behavior compile`/`view` refuse an unknown floor name (or a floor
  table that cannot resolve) with the same error `lint` gives; on a BG-borrow the check also reads the donor
  mesh beside `[camera] borrow`, and warns when no mesh is available to check an index against.

### Added — the fork walkmesh-literal lint
- **Donor code that keys on walkmesh triangle ids or floor indices warns when a fork's rebuilt mesh moved them**
  (210 of 818 stock scripts do: `B_BGIFLOOR`/`B_BGIID` compares, `EnablePathTriangle`, `EnablePath`, and the
  custom engine's per-field C# hotfixes that fire on forks). Decoded, level-aware (a swap of XZ-stacked floors is
  caught), silent on a pure vertex-move reshape — a triangle is the same FACE when it keeps its vertex indices,
  however far those moved; at build, `walkmesh verify` and `lint`. It runs on an `--editable` fork too (that
  import records no donor id; its donor mesh and carried code make it a fork). It never rewrites donor bytes —
  keep the donor mesh, or reshape without adding, deleting or reordering faces (`docs/FORK_FIDELITY.md` §
  WALKMESH IDS).
- The walkmesh hotfix catalog gains the engine's per-triangle COLLISION rules (Dali 406, which fires on forks;
  Iifa 1752, which a fork loses), derived from the engine source by a clone-gated test; an opcode augment (1753)
  is reported only when carried code toggles its trigger triangle.

### Fixed — the player-ref law's token list, and the field schema's condition vocabulary
- `B_ANGLE`/`B_DISTANCE`/`B_FRAME` (gCur casts that throw in a ticker condition) and `B_ANGLEA`/`B_BGIID`/
  `B_BGIFLOOR` join the tokens a Python-API behavior condition (`Cond` text / `FieldBehavior.raw()`) refuses;
  a HUD `expr:` source may still read them.
- The field-schema harvest ITERATED each condition/action dict (which its recorder cannot see), so the
  shipped schema called `not_near`, `any_active`, `have_item`, flee's `to` and other legal keys unknown;
  it now records the whole condition/action vocabulary (`_fieldschema.py` regenerated).

### Changed — walkmesh triangles are floor-major: the build regroups, a bad `.bgi` is refused
- **The engine builds its walkmesh triangle list floor by floor but indexes it by triangle id**, so floor 0
  must list triangles `0..k`, floor 1 the next run, and each triangle's `floor_ndx` must match its floor.
  Every stock `.bgi` obeys this (674/674). An OBJ that reopened a floor (`o A` … `o B` … `o A`) used to break
  it silently; `bgi.build` now **regroups** the faces floor by floor (a stable sort — every existing mesh is
  byte-identical) and checks its own output, the `[walkmesh] obj` build warns naming the reopened floor and
  how many triangle ids moved, and a shipped `[walkmesh] bgi` that is not floor-major is **refused**.
- **A shipped `[walkmesh] bgi` the build refuses is a `lint` error** (and so fails the deploy dry-run), not an
  advisory; `walkmesh verify` still prints its floor table. A non-manifold error on a regrouped OBJ also names
  the input faces behind the renumbered triangle ids.
- **`walkmesh verify` prints the floor table**: `floors: 0 'ground' tris 0-7 | 1 'terrace' tris 8-15
  floor-major: yes`, with floor NAMES from the obj's `o`/`g` lines (`bgi.obj_floor_names`, numbered by first
  appearance among the faces). New `BgiWalkmesh.tris_at(x, z)`: every triangle id under a point.
- **A multi-word walkmesh floor name is kept whole** (`o upper deck` silently became floor `upper` and
  merged with `o upper ledge`; now they are two floors, and OBJ's `g a b` names one floor `a b`).
- Blender add-on **0.9.30**: the vendored walkmesh builder carries the regroup, so `bridge.mesh_to_bgi_bytes`
  (Blender face order, material slots interleaved) now yields a floor-major `.bgi` equal to the OBJ route.

### Fixed — `fork-report` no longer lists behaviours the fork-gate engine restores as lost
- **The narrow-map letterbox, the Chocobo dig HUD, most ATE-trophy mappings and four per-actor tweaks are kept.**
  `idgated.lost_on_mint` said a fork lost all of them. The custom engine routes their gates through
  `EffectiveFieldId`: s23 and s65 for the map width, s24 for `EventHUD`'s Hot&Cold state, s65 for `FieldMapActor`
  661/2102/2107/3002 and for `MappingATEID`'s inner field compares. So a fork that records its donor
  (`import --native`/`--verbatim`) keeps them. Their details now say "reproduced", which drops them from the
  verdict's fork-in-place steer. With no donor row (an `--editable` or plain BG-borrow import) the width falls back to the BG
  camera's own width.
- **The ATE trophy key carries even without the engine.** `MappingATEID` keys on `fldLocNo`, the registered mes id,
  and every kit import puts a fork on its donor's text block. Only field 956's compulsory ATE, a raw `fldMapNo`
  compare, is still lost. Locations 8, 359 and 525 map only one field's ATE, so their other fields no longer report
  an ATE trophy at all. This comes from the source; it has not been checked in-game.
- **New loss reported: the narrow-camera letterbox.** `NarrowMapList.RestrictedCams` holds one camera of 24 fields
  narrower than the field, and `PSXCameraAspect.cs` reads it on the raw `fldMapNo`. No patch touches that file, so a
  fork renders that camera at the field's width. `tools/bake_narrowmap.py` now bakes the table as
  `_narrowmap_data.RESTRICTED_CAMS`, and `idgated.restricted_cams` reports each camera.
- Still lost, unchanged: the field-70 intro FMV and the other 10 per-actor tweaks.
- **The catalog is checked against `memoria-patches/`.** `tests/test_idgated.py` and
  `tests/test_fieldmapactor_tweaks.py` name the engine gates each claim rests on and fail when a patch wraps or
  unwraps one. Each check was mutation-tested with a throwaway patch. The patch-stack reader moved to
  `tests/_patchstack.py`, shared with `tests/test_walkmesh_hotfix.py`.
- API: `idgated.is_letterboxed` (the old `loses_letterbox` meaning), `loses_letterbox(donor_recorded=)`,
  `restricted_cams`, `ate_field_gate`, `ATE_FIELD_GATES`; `ActorTweak.engine_remapped`.


### Fixed — `import` stops prepending a walkmesh hotfix the fork-gate engine already applies
- **A fork of field 2161 (L. Castle/Guest Room, disc 3) no longer gets `walkmesh_tri_toggles = [[69, 0]]`.**
  Memoria patch s65 routes its `FieldMap.cs` gate through `EffectiveFieldId`, so the custom engine deactivates
  tri 69 on any fork that records its donor. `import --native` and `--verbatim` forks got it twice, once from
  the engine and once from the kit's Main_Init prepend. `BGI_triSetActive` sets the bit absolutely, the engine
  writes first (in `FieldMap.HonoAwake`), and 2161's own script never touches tri 69, so the second write was
  redundant, not harmful. Existing tomls that carry the line keep working.
- **`walkmesh_hotfixes` now records which gates the engine remaps, checked against `memoria-patches/`.**
  2161 (s65), 2507 (s29), and 450 / 1421 / 1753 / 1606 (s30, DoEventCode) are `engine_remapped`. 2356 and all
  of `turnOffTriManually` (1900, 1455, and the second halves of 900 / 2803) stay on the raw id. A new `delayed`
  flag carries 2507's 0.5 s timing, which `engine_remapped` had been standing in for. The catalog also gains
  `fork_tris`, the tris the engine still toggles on a fork. `tests/test_walkmesh_hotfix.py` reads the live patch
  stack and fails when a gate's wrap and the catalog disagree.
- **The prepend now follows the fork's donor row** (`Hotfix.needs_prepend(donor_recorded=)`). A standalone
  `import --editable` records no donor, so it gets no ForkDonorPatch row and the engine's remapped gates stay
  false. It keeps the 2161 prepend. For 2507 its toml now says the hotfix is lost on that fork, where it used
  to claim the engine reproduced it. A fork on the real id (in place) gets no prepend, since every engine gate
  fires there.
- **`fork-report`:** remapped walkmesh hotfixes read "reproduced by the engine fork-donor remap" and drop out of
  the verdict's fork-in-place steer. 900 and 2803 stay losses, and the report names the tri the remapped half
  keeps.

### Fixed — a plain (BG-borrow) import's carried donor objects are lit and shadowed like the real field
- **A plain `ff9mapkit import` now ships the donor's MapConfigData** (`mapconfig.bytes` + `[field] mapconfig`),
  as `--native` and `--editable` do. A BG-borrow fork carries the donor's objects too, but it wrote no MCF, so
  its grafted `[[object]]`s cast no shadow and rendered bright and untinted. The MCF loads by the fork's own
  event name, whatever scene it borrows. With it, the build retires the kit's script shadows, as on every MCF
  field. Delete the `mapconfig` line to go back.
- **A borrow ships its MCF verbatim, always.** It ships no walkmesh (the engine runs it on the donor's own
  `.bgi`), so the per-floor lights key exactly. `build.mapconfig_bytes` no longer re-keys them for a borrow,
  whatever its `[walkmesh]` says.
- **Byte identity:** `tests/test_fork_mapconfig.py` now pins the on/off invariant on both fork shapes. A borrow
  changes by exactly the shipped MCF plus the kit shadow ops it retires, and still ships no scene of its own.
  Campaign borrow members get the file and the line too. Existing member tomls are untouched.
- **In-game proven** (harness, `studies/actor-shadow` rung 2, a borrow of field 1607, the rung-1 donor). With the
  MCF the carried moogles cast a shadow on the art and take the room's tint; without it they cast nothing. The
  tint matches the editable fork's to three decimals ((0.734, 0.661, 0.593) vs (0.735, 0.658, 0.595)), as does
  the shadow under the lower-right moogle (581 vs 579 px).

### Fixed — marker renames no longer write world text block 68 with CRLF line endings
- **The deployed overworld `68.mes` is LF-only again, like stock.** `navimap.deploy_marker_renames` wrote it
  with a bare text-mode `write_text`, so on Windows every LF became CRLF. That put a `\r` into every world message
  in all 7 languages (item-get lines, Moguo, Zorn/Thorn, the navigation menus), not only the renamed marker label.
  The write now goes through `fsutil.atomic_write_text(..., newline="\n")`.
- Both callers are covered: `world-rename-markers` and the `world-entrance` nameplate surgery, which registers
  its custom name through the same function.
- **A CRLF override already on disk heals on the next rename deploy.** The merge branch re-reads the deployed file
  in universal-newline mode and writes it back LF-only, keeping earlier renames. `tests/test_navimap_rename.py`
  checks the written bytes (a text read would hide the `\r`), on a fresh deploy and on a seeded CRLF override.

### Fixed — a reshaped multi-floor walkmesh keeps its cross-floor seams
- **Deleting or reordering an `o floor_<N>` block no longer strands floors.** The `walkmesh.links.toml` sidecar
  numbers its seams by the donor's floors, and `bgi.build` renumbers `.obj` floors in first-seen order, so a
  reshape that renumbered them made seams miss. In `studies/actor-shadow` rung 1, an editable fork of field 1607
  written in floor order 3,1,2,0,... dropped 2 of 14 seams and stranded floors [1,3,4]. The build now translates
  each seam through the `floor_<donor index>` names, using the map that already re-keys the MCF lights
  (`build._donor_floor_map`, `BgiWalkmesh.apply_seams(seams, floor_map)`).
- A seam whose floor is no longer in the `.obj` (deleted, or renamed away from `floor_<N>`) counts as missing.
  The warning now names that donor floor. An added floor takes a fresh `floor_<N>`; see docs/WALKMESH_EDITING.md.
- **Byte identity:** the unedited round-trip skips the translation and builds byte for byte. The census
  covered all 674 field walkmeshes, 550 of them multi-floor with 5,983 seams. The unedited re-export is the
  identity on every one. With each multi-floor walkmesh's floors written in reverse, the re-keyed build
  reproduces its exact link set, where the old reconcile dropped 3,756 seams in 353 walkmeshes.
  `tests/test_fork_walkmesh_links.py` pins this on an authored 5-floor donor and on the real 7-floor fixture,
  plus reorder, delete and rename reshapes.
- **An authored multi-floor mesh keeps its seams again.** An `.obj` naming no floor `floor_<N>` (`o ground` / `o terrace`)
  got an EMPTY re-key map, which dropped every seam of its links sidecar and every per-floor MCF light; it is
  not a re-export, so nothing is translated.
- **In-game proven** (harness, the 1607 reshape bench at slot 30930,
  `studies/actor-shadow/seam_rekey_ingame.py`). The player walks from donor floor 0 across a seam onto floor 5
  and back. Built with the old reconcile, the same seam stops him.

### Fixed — the vanilla-overwrite text warning no longer fires for a field that ships no `.mes`
- **The vanilla-overwrite warning now fires only when the deploy writes a `.mes` for the real block.** It used to
  judge the FieldScene textid, so an `import --editable` fork without `--carry-text` got the warning. Such a fork
  keeps its donor's real block and records no donor key, but its build ships no `.mes` at all: it only reads that
  location's dialogue, and nothing of it enters the engine's text merge. Seen on an editable fork of field 1607
  (block 358) at slot 30930.
- `deploystack.check_text_block_shadow` takes **`writes_mes`**. It defaults to `True`, so a caller that can't
  see the built files stays loud. `deploy_field.py` passes the languages its `.mes` copy actually wrote. A field
  that does write a real block's `.mes` is warned exactly as before. The cross-folder SHADOWED axis is unchanged,
  because a higher folder's `.mes` on the block still changes what the field shows. The campaign, journey and
  hub guards already checked only the `.mes` files in the dist.
- **`ff9mapkit lint` follows the same rule.** Its "text_block N is a REAL FF9 text block" finding now fires only
  when the build would write that block's `.mes`. The new `build.ships_field_mes` answers that offline, mirroring
  `build_field`'s two branches: a verbatim `.eb` always writes (its donor body is the base), a synthesized field
  writes when it has dialogue or a `[carry_text]` plan. A test holds it to what real builds write. A predicate
  failure counts as writing, so lint stays loud rather than crashing.
- **The carried-object "shows dialogue the fork doesn't carry" warning follows it too.** An un-carried talk
  window keeps its donor txid, and on the donor's own real block the base game still serves the donor's line
  there. The warning now fires only when the field sits off the donor's block, or when the field's own `.mes`
  (its dialogue at 500+, or the `[carry_text]` band at 1000+) writes that exact txid. That second case gets its
  own message naming the txids. On the 1607 fork all 4 talking objects are clean; adding one NPC line flags only
  the one window at txid 500. An `--editable` or plain BG-borrow import records no donor, so a real
  `text_block` is taken as the donor's (the importer sets it that way). A recorded donor (a native fork's
  `source_field`, a verbatim one's `[verbatim_eb] donor`) must match exactly.
- **In-game proven** (harness, the 1607 editable fork). With no `.mes` shipped, talking to the carried moogle
  object8 shows the donor's own line 504, read from the base game's block 358. It matches that entry best out of
  all 864, 0.93 against 0.84 for the runner-up. The control adds five event messages so the field's own
  `358.mes` holds txids 500-504, and the same press shows the field's own line 504 instead. Both runs 5/5, no
  exceptions.

### Fixed — a field revert removes the `.mes` its deploy wrote fresh
- **The revert used to leave behind a `field/<block>.mes` that the deploy wrote where none existed.** It only
  restored backups, and a fresh write has none. On a real FF9 block the leftover is live content: the engine
  merges every folder's `.mes` over the base game per txid, so it kept overwriting that location's dialogue.
  Each redeploy runs the prior revert first, so the file also outlived redeploys that no longer ship it. The
  warning above no longer flags it, because this deploy did not write it.
- `deploy_field.py` now records each language it wrote without a backup, with the sha256 of the bytes it wrote.
  `reverttmpl.build_revert_script(mes_fresh=...)` deletes those files, but only while they still hold those
  bytes. A later deploy into the same block keeps its text, and the revert prints that it left the file.
- **Leftovers from older reverts are not cleaned up.** The next deploy sees such a file as pre-existing and backs
  it up, and its revert restores it. Delete a stranded `.mes` by hand once.

### Fixed — an editable fork's carried donor objects are lit and shadowed like the real field
- **`import --editable` now ships the donor's MapConfigData** (`mapconfig.bytes` + `[field] mapconfig`), exactly
  as `--native` does. The engine's MCF service (`fldmcf.ff9fieldMCFService`) gives every actor its per-model blob
  shadow and tint plus the light of the floor it stands on. The kit's script shadows only ever reached the player
  and `[[npc]]`s, so an editable fork's grafted `[[object]]`s had no shadow and rendered bright and untinted. With
  the MCF, the build retires those script ops, as on a native fork. Delete the `mapconfig` line to go back.
- **The MCF now ships from any scene type**, not only a native one. Before, a non-native field declaring
  `[field] mapconfig` shipped no MCF and also skipped its script shadows, so its actors cast nothing.
- **A reshaped walkmesh keeps its lights.** Per-floor lights key on the BGI floor index, and `bgi.build`
  renumbers `.obj` floors in first-seen order. The build re-keys the MCF's per-floor lights through the
  `o floor_<donor index>` names that both exporters write (`build.mapconfig_bytes`,
  `mapconfig.remap_light_floors`, `bgi.obj_built_floor_donors`). The unedited round-trip is the identity on all
  816 shipping walkmeshes, so it ships the MCF byte for byte.
- **Byte identity:** native and verbatim forks build byte-identically (field 122, all three import modes, HEAD
  vs this change). An editable fork changes by exactly the shipped MCF plus the player's 7 retired shadow bytes.
  `tests/test_fork_mapconfig.py` pins this on an authored fork with a grafted object.
- **In-game proven** (harness, `studies/actor-shadow` rung 1, an editable fork of field 1607). With the MCF, the
  carried moogles cast a shadow on the art and take the room's tint; without it, they cast nothing. Swapping two
  floors in the reshaped walkmesh keeps the player's light exactly (1.002). Cancelling the re-key darkens him to
  0.867 against the engine formula's predicted 0.857.

### Fixed — actors on a kit-built field cast the stock blob shadow
- **The player and every `[[npc]]` (so every behavior unit) now get FF9's blob shadow.** A real field never
  scripts its shadows: its MapConfigData (MCF) gives each model a size and darkness through
  `fldmcf.ff9fieldMCFService`. A synthesized field ships no MCF, so that service never ran and each actor's
  shadow kept its zero default scale. The build now emits `SetShadowSize` + `SetShadowAmplifier`, the two
  engine calls the MCF service makes, with per-model values from a census of all 818 shipping MCFs
  (`_shadowparams.py`, regenerate with `python -m ff9mapkit._regen_shadowparams`; Zidane `(9, 4)`, the CSO
  NPC `(9, 3)`, the moogle `(6, 2)`). They go where stock puts them: the tail of an NPC Init, straight into
  its RETURN, and right after the player Init's `SetHeadFocusMask`.
- **`shadow = false`** on `[player]` or an `[[npc]]` opts out; **`shadow = { size = N, intensity = N }`**
  overrides either value (a custom model with an unusual footprint).
- **Byte identity:** a built `.eb` gains exactly 7 bytes per actor and nothing else changes. The tests build
  each field with shadows on and with them forced off and compare the decompiled source. A field that ships an
  MCF (`[field] mapconfig`, a native fork) and every verbatim fork build byte-identically, because their MCF
  already shadows every actor. The vivi-hut golden hash moves for its two actors.
- New `ff9mapkit.mapconfig`: a MapConfigData decoder that mirrors the engine's row lookup.

### Fixed — set pieces on a kit-built field cast the shadow stock gives them
- **`[[prop]]`, `[[chest]]` and the save point's moogle + barrel_pop cask now get the same two ops** — but a
  prop follows stock's SCRIPT as well as its MCF. The MCF gives every actor a shadow, yet stock's object
  Inits `DisableShadow` most set dressing: for 68 of the 84 accessory models it shows standing free (the
  tent, the save book, the letter, the cactus), on every path through the Init. So a new census column,
  `_shadowparams.STOCK_CASTS` (a dominator check per Init over all 817 scripts, held objects excluded),
  decides a prop's default: the cask and every chest cast, the cactus does not. A model no stock object
  shows standing free casts none (`PROP_DEFAULT_CASTS`).
- **A held prop never casts** (`attach_to`, `[[npc]] holds`): stock disables 139 of its 140 held objects,
  and the engine takes the blob's height from the item's bone-local offset. `shadow = true` on one is a
  validate error.
- **`shadow`** is now a key on `[[prop]]` (absent = stock's verdict for the model; `true` / a table casts
  anyway), `[[chest]]` and `[[savepoint]]` (`false` darkens the moogle and its cask, a table sizes the
  moogle). The act's book + feather keep their donor `DisableShadow`; the act's verbatim hop
  `DisableShadow`/`EnableShadow` pair now has a shadow to hide.
- **In-game (harness, bench 30921, against a same-bench control):** the cactus with `shadow = true`, the
  chest and the save moogle darken their floor; the stock-dark cactus, the player and the NPC read 1.000; the
  barrel_pop reveal still pops the moogle and opens the menu. The cask's census shadow is real but is
  drawn entirely under the barrel's own footprint, as stock's is — a calibration build at size 40 throws
  a wide halo around both casks.
- **Byte identity:** each casting set piece gains 7 bytes, nothing else changes, and a field shipping
  `[field] mapconfig` or a verbatim fork builds byte-identically. `tests/test_shadow.py` holds the
  invariant over a field carrying every case.

### Added — roll streams: seeded randomness a field can predict
- **`[[behavior.stream]]` + a branch `roll`** (the roll-stream arc, board entry #5, in-game proven by the
  harness). A stream is a seeded Lehmer generator in one vector cell (`x' = 236·x mod 65537`, full period —
  the largest product stays inside the 26-bit CalcStack); `roll = { stream, counter, range = [lo, hi] }` advances
  it once and writes `lo + S % n`. Ephemeral streams re-seed at every field entry, so a visit replays its draws;
  `persist = true` + `id` (6000000..6999999) guards the state like a persistent table, so **a reload cannot
  re-roll**. The build prints each stream's start state and first states; `behavior compile` lists the roll
  each draw site makes from them — the numbers the game then draws.
- **`wander` gains `seed = N`**: the targets come from a private stream, the same sequence after every entry
  (the Workspace simulator replays it). A HUD value `"stream:<name>"` shows a stream's state.
- The draw-cadence laws are refusals at build: a roll rides the edge idiom (a public flag its branch requires
  and clears, raised by nothing inside the tree); a `roll` in `when` is refused; so is anything that writes a
  roll's flag every frame — a walk tread with `once = false`, a tread whose once-latch is that flag, a `[[coop]]`
  gate. A wander box past the Int16 target slots (±32767) is refused for every wander.

### Changed
- **`eb.edit.insert_bytes` refuses an insert that would strand a function pointer.** It fixes only the entry
  table, so it was safe only when no function of the containing entry starts past the insert point -- a
  docstring rule four callers broke (the blank's past-the-end Main_Loop pointer drifted toward Main_Reinit).
  It now raises `ValueError` naming the function; everything else goes through `insert_in_function`, which
  moves the siblings' `fpos` with the bytes. Kit builds are byte-identical. The three pre-kit tools that
  carried private copies of the raw relayout (`alex_add_music`, `wire_alexandria`, `eb_add_field_music`)
  now route through the kit.
- **A `[behavior]` table with no `[[behavior.unit]]` is now refused.** It compiled to nothing — its tables,
  streams, counters and HUDs never ran — and said nothing. On a verbatim fork any `[behavior]` block is refused
  by name (it was silently dropped when it had no unit).
- **Python API: an author's condition text (`FieldBehavior.raw()`, a bare `Cond`) may no longer write or draw.**
  A condition is evaluated every tick it is reached, so a `B_LET` there rewrote state once per evaluation and a
  `B_SYSVAR[0]` advanced the engine RNG per evaluation, silently. The text is classified with `eb/exprsem.py`,
  like the hud `expr:` lane: a write is refused toward a branch's `raise_flags`/`adjust`, an RNG draw toward a
  roll stream, and an unclassifiable operator is refused too. Compiler-generated conds and `unsafe_ok=True` are
  unaffected; no TOML `when` verb reaches this path.

### Fixed — a `const4(N)` literal the engine would wrap is refused at build
- **The expression assembler refuses a `const4(N)` outside -33554432..33554431.** The engine reads a
  4-byte literal as 26-bit signed, so a wider one wrapped in-game with no error: `const4(40000000)` read
  as -27108864. It was reachable from `[[behavior.hud]]` `expr:` values, `[[choice]]` values, journal rows
  and hand-edited `eb-src`. The error names the value the engine would have read.
- **The disassembler prints a const4 as the value the engine reads.** Negatives print signed
  (`const4(-40000)`, not `const4(4294927296)`). Stock ships two 4-byte patterns that are not their value's
  ordinary form: 0x80000000, which reads 0, and 0x02000000, which reads -33554432. These print as
  `const4raw(0x80000000)`, which reassembles to the same bytes, so `eb-src --verify-all` stays 9753/9753.
  A `.ebs` written by an earlier version spells negatives unsigned. That spelling is now refused, and the
  error names the signed value to write.

### Fixed — the overflow docs, the wander simulator, the branch editor
- **CalcStack overflow wraps mod 2^26** and stays an integer, measured in-game; the kit's comments and docs
  said it changed the value's class.
- **The Workspace simulator's `wander`** honours `every` and counts down per unit, as the compiled wander does.
- **The Workspace branch editor** dropped a branch's `adjust` on open + Apply.

### Fixed — `[camera.scroll]` and a D9-positioned `[[object]]` no longer shrink Main_Loop's margin
- The blank template's entry-0 Main_Loop points 65 bytes past entry 0's end, an out-of-range IP the engine
  simply returns from. Enabling scroll (`EnableCameraServices`) and arming a Main_Init-D9-positioned object
  graft (`needs_d9`) inserted their Main_Init code without moving that pointer, so each byte they added
  ate one byte of the margin: 5 per scrolling field, 19 per D9-armed instance, on top of what the
  after-battle handler ate (the other half of this fix, in the `[behavior]` battle entry below). A 3-camera
  scrolling field with an `[encounter]` and `[music]` went past zero, and the engine ran Main_Loop from
  inside the after-battle handler on every field load. Both now move the pointer with the bytes. A scrolling or D9-grafting field's `.eb` changes in that one pointer only;
  every other field is byte-identical.

### Added — the fight ledger: a battle writes a field's persistent table
- **`[scene.ledger]`** (the fight-ledger arc, board entry #4,
  in-game proven by the harness). A minted battle names the field that declares a `persist = true` table and
  records how the fight went from its enemies' AI — `on = "init"` (tag 0), `"reaction"` (tag 7, every effect
  landed) or `"dying"` (tag 9); `set` an integer or a source (`field`, `hp`, `command`, `ability`, `killer`,
  `killer_hp`), `add`, or set a `[[flag]]`. The table's identity is read from `declared_in`; every cell write
  is gated on the table being live, so a battle can never create, grow or re-seed it; `dying` ORs `die_atk` and
  replays the slot's `reaction` rows where the engine refuses the lethal hit's tag 7. The field reads it with
  the readers it already has. See `docs/BATTLE_DESIGN.md` § (b′).

### Fixed — `[[scene.enemy]] type` on a multipart boss
- **`type` no longer strips a multipart boss's master.** It wrote the slot's SB2_PUT flags as a plain
  targetable enemy, so `slot = 0, type = 0` on a boss like GT_R004 or TA_R003 cleared the master's multipart
  bit, left its parts with no master, and crashed the battle at start. A part now keeps its multipart flag
  when the new type keeps its role (master = type 0, slave part = type > 0). A `type = 1` on a slave now keeps
  it a part; it used to spawn a second full copy of the boss.
  Proven in-game by the harness on GT_R004 (Sand Golem + Core), against a pre-fix control that crashed in
  `btl_init.OrganizeEnemyData`: `studies/battle-multipart/`.
- **A slave with no master is refused.** Validate names any active slave part with no master before it, such
  as when the master was retyped and a part was left without a `type`. A part that becomes a normal enemy
  now warns.

### Fixed — battle validate, the AI tag labels, battle scene ids
- **`battle validate` composes the AI edits exactly as the build ships them.** It used to apply `ai_*` edits to
  the donor Main_Init while the build applied them after the `monster_count` rewrite, so an `ai_patch` offset
  that was right for the donor and wrong for the shipped bytes validated clean and then failed the build.
- **The enemy-AI tag labels:** tag 5 is the ATB turn (it holds the `Attack`), tag 7 the post-hit reaction — the
  kit called tag 7 "ATB". Tag 9 (Dying) runs only with the enemy's `die_atk` flag.
- **A behavior `battle` action's scene id is 0..32767**, not 0..65535: bit 15 of the Battle operand is
  Steiner's state and the engine masks the scene to 15 bits.

### Added — persistent data tables: state that survives the save
- `persist = true` on a `[[behavior.table]]` makes a table the kit does NOT re-seed at every field
  entry: what play writes into it survives field entry, `~ → Reload`, battles, and save → quit →
  relaunch → load. Each persistent table owns a one-cell guard vector (id + 1000000) holding a check
  word over its name and length; `Main_Init` seeds the table only when it is stale (a New Game, a save
  whose Memoria extra file was lost, a rename or length change, a different table on the id), so every
  failure mode degrades to the declared values instead of breaking. Seed-value edits reach new games only.
- The id is the table's save-global identity: required, author-chosen, inside 6000000..6999999 (like a
  `[[flag]]` index). The kit's auto allocators refuse to reach the reserved band 6000000..7999999, and
  `lint-campaign` refuses campaign members that declare one persistent id with a different name or
  length (they would re-seed each other's copy on every entry), and `lint-journey` runs the same check
  across the campaigns of one journey. Values are fenced to ±1000000.
- A counter-indexed `adjust`/`drift` write to a persistent table is fenced at `index < length`: the
  engine APPENDS a cell at exactly `index == length` (not a no-op, as the docs used to say), which would
  otherwise ride the save and trip the table's own guard.
- `ff9mapkit.save.read_extra_tree` / `read_extra_vectors` decode the Memoria extra save file (SimpleJSON
  binary) — the only container that carries vectors.
- Grounded in-game first (`studies/persistent-tables/`): a harness round trip across three launches
  proved vectors survive a real relaunch and ride only the extra file.

### Changed — table ids
- An ordinary `[[behavior.table]]` id may not sit inside 6000000..7999999, and `id = true` (a TOML
  bool, which used to pass as id 1) is refused.

### Fixed — a `[behavior]` battle gets the same after-battle handler as an `[encounter]`
- A field whose battles come from a `[behavior]` `battle` action now gets the full after-battle handler
  an `[encounter]` field gets: the `[deathrules] on_defeat` wipe-warp check (losing such a battle used
  to revive + flee but never warp, leaving the wipe marker set), the field-BGM resume, and the
  multi-camera restore. One installer serves both battle sources, so the two can no longer drift.
- The `[deathrules] on_defeat` coverage warning now names behavior-battle fields that lack the block
  (it only looked for `[encounter]`), and no longer names an `[encounter]` with no `scene` (inert: it
  fights nothing).
- A field with BOTH an `[encounter]` and a `[behavior]` battle plus `[deathrules] on_defeat` failed its
  build ("install produced NEW lint errors"). The lint was right: the blank template's entry-0
  Main_Loop points just past entry 0's end (an out-of-range IP the engine simply returns from), and
  growing the after-battle handler slid it INTO the handler. Adding a function now keeps such a pointer
  past the end, and the BGM/camera prepends move it with the bytes, so a long handler (any
  `on_defeat` field, `[encounter]` ones included) no longer runs Main_Loop from mid-handler on every
  field load. Every battle field's `.eb` changes by that one pointer; nothing else moves.

### Fixed — the deploy pin reaches the last three folder readers, and the Build tab says where its slot came from
- `world-ledger` no longer REQUIRES `--mod-folder`: it resolves the folder like every other verb
  (`--mod-folder` > `$FF9_MOD_FOLDER` > this checkout's `.ff9deploy.toml` > `FF9CustomMap`), so a pinned
  checkout reads its own ledger. Setup & Health's Mod folder row and its custom battle-formula DLL
  probe read the same resolved folder instead of a hardcoded `FF9CustomMap`. The Workspace's
  "Install to game" (Build tab) and "Deploy into" (Models tab) targets follow the checkout's pin too —
  a pinned worktree used to INSTALL into the shared default, the collision the pin exists to prevent.
  All of them key the pin on the checkout the Workspace was launched from, not on its working directory,
  and the Build tab's test-slot line honours `$FF9_MOD_FOLDER` like `tools/deploy_field.py` does.
- The Build tab's test-slot radio reads `Test slot 30004  (pinned in .ff9deploy.toml)` or
  `Test slot 4003  (the shared default)`, and its deploy passes that number as `--id` — the label
  and the landing slot are one fact, and `tools/deploy_field.py` stops nagging the tab. A pin whose
  `id` is `0` reads as a pin (and is refused by the tool aloud) instead of silently deploying to 4003.
- `gen-hub` refuses a hub id in the engine-reserved world-map hole (9000–9012) up front, through
  the shared `pack.check_custom_id` validator (its message replaces the hub's own "out of range").
- A build's "this would unregister field N (…)" refusal names the field's NAME, not its map id.
- Every reader of an existing `DictionaryPatch.txt` / `BattlePatch.txt` / `ForkDonorPatch.txt` decodes
  `utf-8-sig` — the collision guards, the model inventory / anim registry / mint appender, the summon
  ledger, the Build tab's ledger, the journey merge, and the repo-root deploy tools: a file re-saved from
  Notepad carries a BOM, its first line was invisible to every guard, and the two tools that write back
  what they read (`deploy_field.py`'s fork-donor merge, `deploy_battle.py`) re-emitted the BOM mid-file,
  where nothing ever strips it. The cross-folder collision reports name the colliding field by its NAME,
  not its borrowed-art map id.
- `summon-deploy --dry-run` allocates a deferred `private_ef` against the LIVE folder's occupancy
  (the mirror now names each populated `efNNN/`, one empty marker each, never the bytes); a
  name-pinned, id-less `[[summon]]` redeploys onto the id the folder already registers under that
  name instead of minting a fresh one every time (a block pinning neither id nor name still re-mints:
  the default name derives from the id, so it has no key).

### Fixed — the summon lane joins the `3DModel` GEO-id collision guard
- `summon-deploy` / `summon-import` were the one path shipping a `3DModel` line with no guard at
  all, and their deferred-`id` allocator inferred occupancy from `Models/*/<id>/` folders alone —
  a weapon mint (`GEO_WEP_*`, type 6) lives under `BattleMap/BattleModel/6/`, so the next id-less
  summon re-minted its id (two `3DModel <id>` lines; the engine's last writer wins and one side
  loads the wrong mesh). The allocator now seeds from the folder's own `DictionaryPatch.txt` and
  skips every id another stacked FolderNames folder registers; a PINNED id that collides gets the
  same loud-WARN + print-on-crash banner the three other lanes print (once per emit, through the
  caller's `out`). A dry run stages into a mirror seeded with the live folder's registry, so its
  receipt reports the id (and the `NEW GEO id` relaunch line) the real deploy would, and
  `summon-deploy --dry-run` honours `--mod-folder` (it mirrored the default folder).
  `models.mint.MINT_BAND_END` (32767, the i16 ceiling) names the band's top.

### Changed — THE PROFILE LAW: `world-mountain --foot-course` builds a base that continues the face
- Owner-filed across eight rejected takes on the R4 west-seam arc, closed by a 926-foot stock
  census: stock's base course CONTINUES the face above it to the ground (first-8u climb p25–p75
  = 42–53°, kink centered +1.5°) — while the window's old geometry parked the contact at the
  tessellation-quantized ~6.7u and the toe read as a 21–36° walkable skirt under a 55–61° face.
  One predicate now governs the window (the carried massif rises ≥ 2.5u within 6u): where it
  rises, the hole HUGS the rim (clearance 0.75u) so the rock toe spans the face's own angle;
  where it does not, the zip emits GRASS (no rock paint on flat ground, no sub-course curbs —
  "a mountain that does not rise gets no rock course") and those rim nodes rejoin the apron
  field for the lawful free-base burial. Foot tris leave the grass zip-rise gate (deliberately
  steep rock, gated by their own winding floor). A window whose rim never rises now refuses
  with the relief-gate message instead of painting rock on the lawn.
- Owner-filed on the west-seam continent's R4 rim walk: on a high-foot donor arc (foot 4.3–5.1
  over a 3.2 plateau) the apron faithfully LIFTED grass to meet the rigid rim — minting a grass
  knoll pressed against mid-wall with no grass–mountain transition, while low-foot arcs (buried
  bases, THE FREE-BASE LAW) read fine. New opt-in `--max-apron-lift U`: the apron rises at most U;
  any carried-boundary column still higher CONFORMS DOWN to the capped grass — the bottom wall
  row stretches with uv kept (THE WALL V CORNER-ROLE LAW: V is a corner assignment, never f(y)),
  so flat host ground meets the wall at the crease, as the donor's own home reads.
- Selection runs on the CARRIED floats' own once-edges (blob + sweep = the true rock-meets-grass
  boundary); two earlier cuts are recorded in the study log — a `rim_set`-keyed map missed
  sweep-extra boundary verts, and an XZ-only aperture exemption was spuriously triggered by the
  falls mouth 15–29u OVERHEAD (now 3D: within 4u AND 3u vertically). Aux ensemble verts ride the
  same map so the falls-outlet weld stays byte-coincident; conformed columns are exempt from the
  rock-rigid gate (the stretch is deliberate); DOWN-only (dips keep the proven mechanism).
  Default None = byte-identical legacy behavior (the frozen island-E/Uaho identity baselines).
- Measured on the re-carve (cap 0.75): 13 columns conformed (max drop 1.13u), zipRise 2.13→1.88,
  zipNyMin 0.59→0.66, all gates clean, junction verts above the cap anywhere on the massif: 0.

### Fixed — THE INTERIOR-BLOCK SEA: a continent-scale mint crashed mid-deploy on its first fully-interior block
- Found by the first r144 mint (the ratified west-seam continent at (1520,−464)): a block whose
  land footprint covers the WHOLE cell leaves `_cut_plane` with nothing — and the 0-vertex Sea4
  sailed into `write_ff9mesh`'s loader-range refusal MID-DEPLOY, stranding a 55-file partial write
  (recovered via the deploy ledger's own rows). Every prior mint (r20–r72) kept some sea in every
  footprint block, so the branch had never executed: a mint below ~r91 structurally cannot produce
  a fully-interior block (64·√2⁄2 ≈ 45.3u half-diagonal).
- The correct sea for such a block is NONE — but the file must still exist: the cell's `Donor.txt`
  diverts it to the donor prefab, and an un-overridden part FREE-RIDES that donor's own sea
  verbatim under our land. New `island._sea4_override` returns the cut plane, or the standard
  `hidden_block_mesh` blanking stub when the cut consumed everything — the same mechanism
  `HIDDEN_PARTS` already uses. Three hermetic tests (stub shape + far-below-world placement, the
  coastal case keeps the genuine cut plane, the stub carries the WRAPPED label on a seam-side
  block); non-vacuity proven by disabling the branch.

### Added — THE SEAM-WRAP GAP closed: `world-island` can mint across the x-seam
- The overworld is an x-torus (`WMWorld.Wrap` shifts the whole world in 64u steps mod 1536; block
  identity is only ever the wrapped `InitialX` in [0,24), and a `Block[-1]`/`Block[24]` override
  is a DEAD file the engine can never probe). `island._split_at_borders` had no wrap, so a mint
  straddling x=0/1536 refused at the grid gate — the judged composed-world design's named unblock
  for the (48,−240) pocket (164.7u free radius; any r≥49 mint there crosses the seam).
- **The fix shape:** geometry is built AND verified in CONTINUOUS unwrapped world coordinates
  (texgates' world-coord round-trip, sea-plan adjacency and the placement census all need that
  frame); the LABEL wraps exactly once, at the deploy stage (`mesh.wrap_block_col`). The
  grid gate now refuses off-grid ROWS only (edged-z stays kit policy; the dunes refusal is
  unchanged) plus a new label-collision refusal (a footprint ≥ 24 columns). Both install-probing
  gates (OPEN-OCEAN, MOD-OVERWRITE) probe the WRAPPED labels — on unwrapped seam keys both passed
  VACUOUSLY. `_cut_plane`/`_part_blockmesh` take a dual frame (unwrapped column for the cut-cell
  and local math, wrapped label for the identity). Centres canonicalize mod 1536 — cx and cx+1536
  name the same site but would otherwise mint different relief/mains phases.
- **Instrument fixes riding along:** coastnav's locale/standoff-belt/fringe distances are now
  toroidal (`_tdx`, the engine's own `ff9.PosDiff` shape — a plain delta across the seam read
  ~1534u where the engine walks 2u, silently blinding the belt for any coast within 18u of
  columns 0/23); the placement census's Water-Shrine check wraps its column (unwrapped seam keys
  could false-fire Number 219 and abort a lawful census); `world-minimap` projects seam blocks
  from the wrapped block origin instead of folding per vertex (which smeared a seam polygon
  across the whole chart). `rimretile` and the interior relief verbs (`world-mountain`/`forest`/
  `hill`) are seam-blind by construction and now REFUSE seam-spanning inputs loudly (they
  silently read phantom ocean / partial islands before); toroidalizing them is a follow-on rung.
- End-to-end (dry-run, live install): an r20 islet at (8,−240) builds, verifies clean, and
  reports wrapped deploy blocks {23,0}×{3,4} with hard gates green. En route the r96 seed-137
  attempt reached block (1,1) and **THE MOD-OVERWRITE GATE refused it live, naming the R4
  bench's 36 files** — the gate's first production catch, on exactly the defect class it was
  built for. In-game seam-walk playtest still pending — the mint itself was not deployed.

### Fixed — `Donor.txt` gets the same guard as the meshes (ledger + backup + ownership refusal)
- `deploy_donor_sidecar` was a bare `write_text`: no ledger row, no backup, no refusal — on 177
  live load-bearing files, while every mesh beside them had all three. The sidecar picks which
  real coastal prefab the s34 divert renders, so a foreign overwrite silently changes a cell's
  whole coastal look. It now carries `deploy_override`'s exact contract under ledger part
  `"Donor"`: refuse a differing overwrite whose bytes match no ledger row (`force_overwrite` /
  `$FF9_WORLD_FORCE_OVERWRITE` overrides; empty ledger stays bootstrap-permissive), park
  `.bak-<ts>` first, ledger every write. Identical re-points take no backup and never refuse —
  the deploy loops re-run their sidecar writes on every deploy. All 8 call sites unchanged.
- The disc mirror now ledgers mirrored sidecars as part `"Donor"` too (a deliberate flip of the
  earlier "meshes only" pin, which predated the sidecar refusal) — without it a mirrored Disc4
  sidecar would leave the new refusal in its permissive branch on the whole destination disc.

### Fixed — THE MOD-OVERWRITE GATE extended to the rest of the world lane
- The back-port to `world-island` (below) closed one lane; an audit of all 14 write-capable entry
  points in `world/` found only `transplant.transplant_region`, `fuse.compose_layout` and
  `island.landmass` gating on the MOD tree at all. The rest split cleanly in two, and the split is
  **measured, not stylistic** — it turns on whether the writer reads the mod tree.
- **REFUSAL + `--allow-overwrite`, for the writers that read NOTHING from the mod tree** (so a
  target another deploy owns is silently replaced): `world-reclaim` (`terrain.reclaim`),
  `world-coast` (`terrain.coast`), `world-water` in all three modes (`water.water` /
  `deploy_verbatim` / `reproduce`), and `water.deploy_island_sea`. The gate runs over the WHOLE
  cell list at each public entry, never per-cell inside the deploy loop — refusing at cell 3 of 5
  would leave a half-deploy. It reads the **write** disc (`target_disc`, engine patch s74), because
  a gate on the read disc looks populated and protects nothing.
- **WARN ROW, never a refusal, for the IN-PLACE editors** — `interior.deploy_mountain_parts` and
  `entrance.author_entrance --fresh`. These READ the deployed override and write it back
  (`read_deployed_blocks` literally refuses when the mod tree is EMPTY), so occupancy is the normal
  case and a refusal would be a wall rather than a guard rail — the same reason `terrain.reshape`
  and `transplant.morph_in_place` stay ungated. What each warn names is the part a refusal could
  never have caught: `deploy_mountain_parts` replaces every `ENSEMBLE_PART` with carried content
  **or a hidden blank** and never reads those parts back, so a prior deploy's `Object` (a
  `world-entrance` building) at a span block was erased silently; `--fresh` re-reads pristine
  p0data, so on a cell another deploy owns it reverts that deploy's terrain/building to stock.
  `interior.deploy_changed` gets neither, recorded at the call site: every block it writes came
  from `read_deployed_blocks`, so even a warn would be 100% vacuous.
- **Still one reader, now one gate.** `mesh.existing_overrides` gains an optional `parts=` scope
  (used only where a writer legitimately shares a cell with another layer — `deploy_island_sea`
  lays sea around an island whose `Terrain` the caller itself just wrote), and the refusal itself
  moves into `mesh.mod_overwrite_gate` beside it; `island.landmass`'s inline copy now calls that.
  Seven call sites, one implementation — the hole survived six weeks because each lane had its own.
- 23 hermetic tests in `tests/test_world_mod_overwrite_gate.py` (tmp game root; no install or
  templates — occupancy is a filesystem question) plus an install-gated pin that
  `author_entrance` actually CALLS its note. Non-vacuity proven the house way: each gate disabled
  in turn turns exactly its own tests red, nine for nine, including both `parts=` scopes.
- Re-scoped (not loosened) `test_hermeticity_mocked_deploy_calls_never_touch_a_real_install`: the
  writer gained a legitimate new READ, so the bar is now stated in two halves — with the gate
  stubbed the original ZERO-resolutions law holds verbatim, and with it live there is exactly one.

### Fixed — `world-island` could silently overwrite another deploy's content (THE MOD-OVERWRITE GATE, back-ported)
- `world-transplant` closed this hole on 2026-07-15 (`_mod_overwrite_gate`, the dunes-islet
  incident: *"the real-target gate reads STOCK data only, so a target cell already holding a PRIOR
  MOD DEPLOY sailed straight through and was silently overwritten"*). `island.landmass` had copied
  the pre-fix shape three days earlier — its own comment says *"the world-transplant gate, ported
  here 2026-07-12"* — and the fix was never propagated. THE OPEN-OCEAN TARGET LAW probes the STOCK
  tree, which answers a different question from *"is this target free"*, so a mint whose footprint
  is stock-open-ocean passed while already holding deployed content.
- **One occupancy reader now.** `fuse._existing_overrides` (the copy carrying the correct
  `.ff9mesh`/`.txt` extension filter, audit rec 6) is promoted to **`mesh.existing_overrides`**,
  beside the write seam. `island.landmass` gates on it before any write, with `allow_overwrite` /
  **`--allow-overwrite`** as the deliberate hatch; `fuse`'s `[[island]]` runner threads the flag
  through (it called `landmass` directly and bypassed compose's occupancy check entirely).
  `transplant._mod_overwrite_gate` was deliberately NOT the one promoted: its donor hatch passes
  any cell whose `Donor.txt` names this deploy's donor, and with `DEFAULT_DONOR = (0,0)` that
  fails open on the mint lane, on exactly the case it should catch.
- Five hermetic tests (tmp game root; no install or templates needed — occupancy is a filesystem
  question), including the refusal with stock stubbed *free*, the `.bak-<ts>` regression pin, and
  write-disc-vs-read-disc. Non-vacuity proven by disabling the gate: exactly the two refusal tests
  go red. Also escaped `match=r"REAL world block.*(3, 1)"` in the pre-existing test — unescaped
  parens are a regex group, so a message that lost its parens still passed.

### Fixed — the disc mirror never ledgered, so THE OWNERSHIP REFUSAL protected nothing on disc 4
- `discmirror.mirror` wrote both the mirrored copies and the free-ride pins with raw
  `write_bytes` / `write_ff9mesh`, never through `deploy_override` and never calling
  `record_ledger_write`. Every mirrored file therefore stayed absent from `.ff9world.jsonl`, and
  THE OWNERSHIP REFUSAL (`mesh.deploy_override`) is permissive by design when a cell+part has **no**
  ledger row at all (`if shas and cur_sha not in shas`). Net effect: the refusal — the kit's one
  guard against 18+ concurrent sessions overwriting each other's deployed world content — was
  disarmed for the entire destination disc, and stayed that way, because the ledger is write-side
  only and has no adopt/backfill path. Measured on the live install before the fix: **Disc4 held 438
  deployed overrides and 0 ledger rows.** Both write sites now `record_ledger_write` with
  `write_disc` = the destination and `read_disc` = the source (mirroring the pattern `coastnav`
  already used for its own mirror write). Sidecars are excluded — `Donor.txt` is not a cell+part the
  refusal consults. Dry runs still write nothing.
- Tested behaviourally, not by asserting a line exists: a foreign edit to a mirrored disc-4 override
  is now REFUSED by the next `deploy_override` at that cell+part, `force_overwrite` still overrides,
  and a negative control with the ledger removed shows the same edit being silently overwritten —
  the pre-fix behaviour. Audit instrument: `studies/overworld-topography/ledger_coverage_audit.py`.

### Added — `world-encounter-frequency`: the REAL overworld encounter-rate lever
- **`world-encounter-frequency`** retunes the ordinary overworld encounter rate by rewriting the
  per-ZONE `ENCRATE` (`0x57`) ladder each free-roam dispatcher feeds to `ProcessEncount`'s step
  accumulator. `--multiplier` / `--set` / `--peaceful`, `--zone Z` for one zone, `--list` to print
  the ladder with each zone's areas. Per-language `.eb` shadow, no DLL, stacks on `world-entrance`
  and `world-encounter-rate`; relaunch to apply.
- **The multiplier is quadratic and the verb squares it for you** — the engine accumulates, so
  encounter frequency goes as `sqrt(encratio)`; `--multiplier 2.0` writes `16 -> 64`. `encratio` is
  a Byte in both the ladder target and the opcode cast, so every value clamps to 0..255 (256 would
  truncate to 0 = encounters silently off) and a `--multiplier` result floors at 1 — only
  `--peaceful` means zero.
- A **structure gate** refuses a dispatcher whose ladder is not the shipping shape (wrong switch
  selector / arm variable / arm count) with `EncrateStructureError`, rather than mis-patching it.

### Fixed — `world-encounter-rate` is the RAGTIME MOUSE, not the encounter rate
- Docstrings, CLI help and printed output corrected across the kit and docs. `w_frameEventBattleProb`'s
  only engine reader is `w_frameGetParameter` case 205, and every free-roam dispatcher spends case 205
  on exactly one thing: the story-gated `Battle(0,941/942)` = `BSC_WM_9900/9901` = Ragtime Mouse, on
  topograph 37/38. The verb's behaviour is unchanged and its name is kept for compatibility, but
  `--peaceful` does **not** make the overworld encounter-free — use `world-encounter-frequency` for that.

### Added — the full-fidelity walkthrough catalog: first section + the checklist surface
- **`data/journal_catalog.toml`** (shipped package data) opens the completion journal's second
  layer: the ENTRY catalog the frozen schema defines (one row per obtainable thing, keyed on the
  engine predicate that proves the player has it). The whole 55-section walkthrough spine ships
  from day one; **`d1.prima-vista` is the first authored section** — 30 rows (the Prima Vista ship
  + the Alexandria prologue sweep), machine-seeded from the treasure_join v2 reward-event atlas
  (410 events over 410 latch bits, mined from 818 real fields' `.eb`) and prose-passed by hand.
  Rows a covered room owns but a later story visit grants are **declared `[[deferred]]`
  omissions**, never silent ones — a stale deferral (the row now exists) is refused.
- **`journalcatalog.py`** loads and lints the catalog: the schema's eight laws, each
  provable-breakable in `tests/test_journalcatalog.py` (exactly-one-predicate; atlas
  exhaustiveness both directions, scoped to covered rooms; the Main_Init catch-up refusal — the
  33-bit 3818 class ships as data so the lint runs install-free; missable-confidence gating;
  runtime name resolution; measured text budgets; exclusive-group structure; crosscheck rows
  never ship text).
- **The missable column (LAW 4).** `journalcatalog.missable_verdict(entry, sc, collected)` is the
  renderer half of the law -- the ONLY two verdict strings, keyed by confidence (`owner` =
  "PERMANENTLY MISSED", `derived` = "Window likely closed", anything else renders nothing), and
  the in-game Journal's `MissableVerdict` is the same function. The lint additionally refuses a
  `close_sc` at or before its own section's enter. The first seven derived rows ship: the
  Prima Vista's cargo-hold/engine-room and the Alexandria rooftop pickups -- the rows whose latch
  bit is written ONLY by an opening-visit room (atlas `fields`); the 24 rows a disc-3 twin room
  also writes are not missable, and one unknown row carries no column rather than a guess.
- **The checklist page** (`journalfield.checklist_pages`/`render_checklist`/`lint_checklists`):
  the catalog's in-game surface. Per entry, slot *s* publishes `Global.Bit[<latch>]` and
  `[TEXT=marks,s]` renders `--`/`OK`; an item row publishes its **unified item id** into slot
  *s+1* and `[ITEM=s+1]` renders `ETb.GetItemName()` off the LIVE tables (NGUIText.cs:87-90,
  ETb.cs:237-246 — regular/important/card; a Moguri rename shows the Moguri name, the schema's
  runtime-resolution law); a gil row is literal text. The packer folds a section under the 8-slot
  and ~13-line ceilings at once, preserving authored order, and refuses a non-latch row loudly.
  Bench 30801 carries the first pack as one new menu arm; the built-artifact tests count its 8
  value writes in the emitted `.eb` and resolve its `marks` bank to the real txid.

### Added — minted `3DModel` GEO ids get their own cross-folder collision guard
- `3DModel <id> <name>` DictionaryPatch lines register minted GEO ids (band 6000–32767) in
  the GLOBAL `FF9BattleDB.GEO` — a **different** global DB from the `FF9DBAll.EventDB` the
  FieldScene/BattleScene guard covers — so a cross-folder 3DModel-vs-3DModel duplicate id
  made the wrong model load in battle/field, and nothing checked it. New kind-aware
  `deploystack.model_ids_at` / `check_model_id_collisions` / `model_id_collision_warning`
  (deliberately NOT merged into `dictionary_ids_at`: the mint band overlaps the custom
  field band 4000–9899, so a 3DModel id equal to a foreign FieldScene id is routine, not a
  collision — merging the namespaces would mint false positives). Wired, under the Lane-I
  loud-WARN + print-on-crash contract, into every path that ships `3DModel` lines:
  `tools/deploy_field.py`'s mint-lines merge, `tools/deploy_battle.py`'s dictionary splice,
  and the `model-mint --deploy` CLI path. Pinned by AST alongside the other live-stack
  guards in `tests/test_deploy_field_script.py`; unit-covered in `tests/test_deploystack.py`
  (including the both-directions false-positive fence).

### Fixed — the deploy-time warning layer can no longer fail silently (adversarial review, Lane I)
- The live-stack guards in `tools/deploy_field.py` (text-block shadow, global-EventDB id
  collision, CSV shadow) each ran inside `except Exception: pass` — so a regression in
  `deploystack` would have disabled the entire warning layer silently and permanently,
  while every deploy kept printing a clean-looking transcript (the "check that cannot
  fail" class). A guard crash now prints a visible one-liner naming what went unchecked
  (still never breaks a deploy — the check functions handle a missing `Memoria.ini`
  themselves; the handler only fires when the guard itself is broken).
- `tools/deploy_battle.py`, which registers `BattleScene` ids in the same GLOBAL EventDB,
  carried **no id-collision guard at all** — and the canonical 30011 black-screen incident
  was precisely a FieldScene-vs-BattleScene cross. It now runs the same guard over every
  BattleScene id it splices. Both wirings (and the print-on-crash handlers) are pinned by
  AST in `tests/test_deploy_field_script.py`. Audited healthy, no change: the package
  deploy lanes (campaign / journey / single-folder) run all three guards pre-install and
  ABORT by default (`allow_id_collision` / `allow_name_collision` to override), unwrapped.

### Fixed — the engine build/restore loop gets its enforcement call sites (adversarial review, Lane H)
- The engine-DLL build was the one place a CLAUDE.md hard constraint ("back up before
  editing any game/engine file") was violated by design: raw msbuild AUTO-DEPLOYS over the
  live install, and its four safety rules (snapshot first — forgotten once historically;
  dash-style switches, MSYS mangles `/t:` into paths; the `SolutionDir` trailing backslash;
  a by-hand post-deploy sha comparison) were all procedural. New `tools/build_memoria.py`
  is their call site: it refuses to build until the full 3×2 pre-build snapshot exists,
  runs msbuild as a list-args subprocess (the MSYS class cannot occur), sha-verifies the
  deploy landed on BOTH arches (a build while FF9 runs can fail the Deploy task partway —
  a MIXED deploy is now flagged loudly with the restore one-liner), reports the shared
  clone's in-flight edit count before deploying it, and offers `--no-deploy` via the s45
  `DWIXNoDeploy` csproj lever (refused when the clone's csproj cannot honor it).
- `tools/restore_memoria_dll.py` — the emergency revert path — is now ALL-OR-NOTHING: every
  destination is probed for writability before the first copy, because a running FF9
  memory-maps only the arch it runs, so file-by-file copying could restore x86 and fail
  x64 — a mixed-version engine, worse than either side. And the selector is required: the
  old no-argument default chased the long-gone `baseline` set (a documented trap); a bare
  run now prints usage plus the newest backups on disk.

### Fixed — the field-id band law is enforced at the chokepoints (adversarial review, Lane G)
- The engine-reserved world-map hole (EventDB[9000..9012] = the world-state dispatchers
  `EVT_WORLD_WORLD00..12`) and the real-field band (ids below 4000) were guarded by four
  private call sites (journey, reid, campaign, floorplan) — but not at the chokepoint
  every lane funnels through, so `deploy_field.py --id 9005`, `ff9mapkit build`/`deploy`
  of a toml declaring such an id, and the Workspace New pickers all sailed to a
  `FieldScene` registration that clobbers a world dispatcher (every field→overworld
  transition in that world state then black-screens) or repoints a REAL location's
  script. Now: `build.validate` refuses both bands (the one lawful sub-4000 case — a
  fork sitting on its OWN donor id, an in-place edit whose FieldScene matches the
  vanilla registration — is recognised via the fork's donor record);
  `pack.check_custom_id` (the shared validator all GUI pickers route through) refuses
  the hole, closing the documented gap that had taught callers to hand-roll their own
  pre-flight; `deploy_field.py` band-checks the slot id through it BEFORE the build
  (fail fast, touch nothing); and the kit's own allocators stop proposing what its
  chokepoint rejects — `pack.suggest_base` bumps a mod name hashing onto the 9000
  block, `pack.suggest_ids` refuses a run intersecting the hole. `pack` now owns the
  hole constants (`WORLD_ID_LO/HI`; journey re-exports), and the editor feedback table
  translates both refusals.

### Added — the provenance TRIPWIRE (adversarial review, Lane F)
- The zero-SE-bytes gate (`docs/PROVENANCE.md`) gets its first check that can fail:
  `tests/test_provenance_tripwire.py` scans the tracked tree for game-derived byte classes
  against a justified allowlist, pins the wheel `package-data` to provenance-clean globs,
  and scans locally built dists. The audit that motivated it found one real violation —
  the committed `release/FF9CustomMap` demo's built `.eb` files embed the SE-derived
  blank-field template verbatim (the same subtlety that makes build goldens hashes) — the
  owner ruled it a deliberate one-off, now documented in PROVENANCE.md ("The release-demo
  exception") and FROZEN to the exact grant-time files (the tripwire enforces the freeze:
  any new derived file under the folder fails). Everything else the audit swept (studies,
  fixtures, docsite, examples, FLAG_LORE caps) verified clean, and the "a build can never
  bundle FF9 bytes even on a provisioned machine" claim tested TRUE empirically for both
  wheel and sdist. The offline hut dialogue proof now builds from the tracked example
  instead of the bundle, and the hut's kit-synthesized camera `.bgx` moved to `art/hut/`.

### Fixed — a wholesale install can no longer silently destroy a concurrent locked deploy (M8)
- The M7 sidecar locks serialise two rewriters of ONE patch file, but a WHOLESALE install
  (deploy-campaign / deploy-journey / the hub overlay: snapshot → rmtree → copytree)
  cannot use them — rmtree would have to delete the very lockfile a concurrent field
  deploy holds open, and on Windows an open fd inside the tree fails the rmtree partway.
  So a concurrent `tools/deploy_field.py` RMW into the same folder (the shared
  `FF9CustomMap` default is the realistic case) could land its LOCKED rewrite between
  snapshot and rmtree and be silently destroyed — invisible to the wiped-regs guard,
  which compares snapshot-time state. New `fsutil.locked_mod_folder` closes it: one
  `<game>/<folder>.ff9lock` OUTSIDE the folder (beside `Memoria.ini`, stable across the
  replace), on the same proven `exclusive_fd_lock`, with a folder-scale timeout
  (`FOLDER_LOCK_TIMEOUT`, 120s — a folder section is whole-tree copies, not the
  sidecar's milliseconds). Taken by the wholesale paths (`deploy_campaign`,
  `deploy_field`, `_install_hub`, `_apply_journey_single`) around snapshot→replace, and
  by the RMW writers around their WHOLE live-mutation section — `tools/deploy_field.py`,
  `tools/deploy_battle.py`, `model-mint --deploy`, `model-anim-new`, and both generated
  dev-loop reverts (`revert_deploy_<id>.py`, `revert_battle_<BBG>.py`). Lock ORDER is
  folder THEN sidecar, everywhere; M7 semantics carry over (deploy-path timeout aborts
  loudly, revert timeouts propagate into the prelude's checked exit code, lockless
  platforms degrade non-fatally). Proven by a barrier-synchronised two-process test
  (field RMW vs wholesale replace) whose unlocked negative control measurably loses the
  write — and a one-sided control (field locked, wholesale not) lost 8/8, so the
  wholesale-side adoption is the load-bearing half; adoption is pinned by AST in
  `tests/test_folder_lock.py`. Residual gap, deliberate: the campaign/journey generated
  reverts (snapshot restores, run manually) and the legacy scroll spikes stay
  sidecar-only — they are standalone-by-design or one-offs.

### Fixed — the campaign deploy re-wires New Game itself (adversarial review, Lane E)
- A wholesale campaign replace wipes a field-70 New-Game override living in the folder it
  reinstalls; re-wiring was a manual law ("re-run `wire_newgame_from_stock` after each
  opening re-deploy") that cost a playtest whenever forgotten. `deploy_campaign` now
  recreates the override from stock into the installed folder when none is live (the
  snapshot owns its undo); a corrupt-override state still warns without stacking a copy.
- Three silent-clobber closes in the same pass: the journey hub install's dead-but-loaded
  `or highest` fallback (which would have let the hub overlay replace a SHARED folder's
  DictionaryPatch wholesale) is a loud abort; the fresh-folder DictionaryPatch bootstrap
  uses `O_EXCL` (the M7 fix's missed twin); and the campaign/field revert generators now
  carry toml-derived names only as `repr()` literals (the reverttmpl injection class).

### Fixed — flag-band laws get their call sites (adversarial review, Lane D)
- A campaign/journey member carrying `[behavior] byte_band = "wide"` — or `[siege]`, which
  desugars to the wide band — is now **refused** at `lint_campaign` (and by a post-desugar
  belt in the build): the wide Blackboard band overlaps the campaign per-member flag
  windows, so that member's `Main_Init` would clear sibling members' once-flags in a live
  save. The standalone-only contract previously lived only in a comment.
- A `[[qte]]`/`[[numeric_input]]` `result` word can no longer silently overlap the
  project's own story flags: the result home (bytes 1990–2005) is deliberately unreserved,
  so each side's validator passed alone while every submit whole-word-clobbered the flag —
  `build.validate` now cross-checks the two channels and names the colliding indices.
- `flags.py`'s `kit_world_flags` registry entry stopped claiming free space: the band is
  fully consumed by the ferry departure byte + origin Int24, which now appear in
  `NAMED_WORDS` (save inspector + `named_word_at` coverage, with an Int24 read path).

### Fixed — concurrent deploys can no longer lose each other's DictionaryPatch lines
- The `DictionaryPatch.txt` read→merge→write in `tools/deploy_field.py`,
  `tools/deploy_battle.py`, and the generated revert scripts now holds a cross-process
  lock (`fsutil.locked_sidecar`, a `DictionaryPatch.txt.lock` sidecar) for the whole
  window. Concurrent sessions deploying into ONE mod folder could interleave those
  windows and silently drop each other's `FieldScene`/`BattleScene` lines — the null-.eb
  black-screen class, invisible to the foreign-drop guard because the clobber happens in
  the other process's window (they also raced onto the shared `.tmp` staging name and
  died on PermissionError). The fd-level lock is the deploy ledger's measured,
  tear-tested one, extracted to `fsutil.exclusive_fd_lock` so both share it; exotic
  platforms with neither `fcntl` nor `msvcrt` degrade to unlocked non-fatally (like the
  ledger), but a lock TIMEOUT aborts a deploy loudly — proceeding unlocked is the one
  wrong answer. `deploy_field`'s fresh-folder bootstrap creates the empty registry with
  `O_EXCL` (its check-then-write could land `""` over a just-merged rewrite). Proven by a
  barrier-synchronised multi-process test with an unlocked negative control that
  measurably loses lines.
- The SAME lost-update class is now locked at every OTHER patch-file writer, one sidecar
  per target file: the `BattlePatch.txt` / `TextPatch.txt` / `ForkDonorPatch.txt` splices
  in `tools/deploy_field.py` + `tools/deploy_battle.py` and their generated revert
  fragments (the splices are non-clobbering only against what they READ — a concurrent
  pair could still drop each other's blocks in the read-to-write window), the
  `MusicMetaData.txt` minted-song-id merge, the direct live-DictionaryPatch writers
  `model-mint --deploy` and `model-anim-new` (whose lock also spans the free-key scan —
  two concurrent mints could allocate the same key; a lost `3DModelAnimation` line WAS
  the vanished key 60001), and the legacy one-off tools (`install_tworoom`, the scroll
  spikes — now atomic as well as locked). Deploy-path tools catch `FileLockTimeout` by
  name and abort loudly; revert fragments let it propagate into the prelude's checked
  exit code. Pinned by AST in `tests/test_patchfile_locks.py` (each pin verified to fail
  when its write is moved outside the lock).

### Fixed — the field/battle deploy loop survives its own failures (adversarial review, Lane B)
- `tools/deploy_field.py` builds BEFORE running the prior revert as its prelude: a typo'd
  toml path or a lint refusal used to abort with the slot's prior deploy already torn down
  (un-registered + files deleted), black-screening a mid-playtest ~ Reload on that id. The
  prelude's exit code is now checked (a half-reverted folder aborts the deploy loudly), and
  the generated revert tolerates a campaign-wiped mod folder instead of crashing over it.
- The BattlePatch/TextPatch/ForkDonorPatch deploy-reverts are SURGICAL (new
  `battlepatch.extract_block`/`has_block`/`revert_splice`, `itemtext` mirrors, new
  `ff9mapkit.forkdonor` row helpers): the old whole-snapshot restore re-clobbered every
  block/row another deploy spliced in between — a redeploy runs its revert as the prelude,
  so redeploying field A silently deleted a co-deployed battle's tuning block and a later
  fork's donor row. `tools/deploy_battle.py`'s restore also looked for its backup in the
  wrong directory (crashed whenever needed); its surgical fragment embeds the absolute
  path. Both scripts' triggers match the exact begin marker (never a substring — "field
  300" armed on field 3000's block).
- A malformed `.ff9deploy.toml` ABORTS the deploy scripts (it used to silently fall back
  to the SHARED default mod folder — the exact clobber the pin exists to prevent); the
  package reader warns on stderr. `deploy_field` also warns whenever `--id` was defaulted.
- Live `DictionaryPatch.txt`/`BattlePatch.txt`/`TextPatch.txt` rewrites (both deploy
  scripts + the generated revert) route through `fsutil.atomic_write_text` — a truncated
  DictionaryPatch unregisters the whole folder, and at revert time the live file is the
  only copy of foreign lines added since the deploy.

### Changed — `image-field` re-runs MERGE instead of overwriting
- Regenerating an image-field project used to rewrite `<name>.field.toml` wholesale,
  destroying every hand-authored table (`[[npc]]`, `[[chest]]`, `[music]`, doors drawn in
  the Place tab, extra painted `[[layers]]`, …). A re-run now merges: the generator owns
  `[field]`/`[camera]`/`[walkmesh]`/`[player]` plus its OWN rows of
  `[[layers]]`/`[[gateway]]`/`[[event]]`; everything else rides through verbatim and is
  named in the output. Generated region rows now carry the `traced_door`/`traced_zone`
  prefix so ownership stays decidable against hand rows (a pre-prefix project's
  `door0`/`zone0` rows are claimed once and reported, never doubled — and the legacy claim
  is OFF entirely on a no-regions regenerate, so a Place-drawn `door0` on a doorless traced
  project survives indefinitely). Every generator row the session dropped is named in the
  output. An existing project toml that does not parse refuses BEFORE anything is written —
  as does every other refusal, ahead of every artifact write; the new `--force` discards
  hand content deliberately. `[player]` merges per key: the spawn stays generator-owned
  (a hand-moved spawn is re-derived and the retake reported) while Place-authored
  `[[player.arrival]]` rows ride through untouched.
- The Workspace Trace tab carries the project's own camera rig: a project generated at a
  non-default `--distance`/`--fov` reopens and regenerates through ITS camera (the rig
  rides the `.trace.json`), and the tab refuses floorplan-composed rooms, scrolling rooms
  and poseless forks with a message naming the tab that serves them, instead of silently
  re-projecting through the wrong camera.

### Added — the Floorplan tab imports a traced room, per-room cameras, cross-tab opens
- "Import a room…": a Trace-tab `.trace.json` (or the project `field.toml` beside one)
  becomes a floorplan room — geometry only, un-projected through the trace's own rig and
  simplified to corners the composer accepts; the composer re-solves the camera.
- The room right-click menu gains "Camera (pitch & fov)…" — per-room overrides the live
  judge re-fits immediately; Reset returns the room to the composer's defaults.
- Floorplan Open accepts the composed dungeon's `campaign.toml` or one room's
  `field.toml` (the sidecar resolves from either); a first Trace Generate opens the new
  project in the Editor so placing content on it is one flow.

### Added — `adjust` + `[[behavior.drift]]`: the behavior vocabulary's first numeric write
- Until now a compiled tree could read tables and counters but never assign one
  (`die = "<counter>"` and the schedule clock were the whole write surface). A branch
  may now carry `adjust = { counter =|table = + index =, by =, clamp = [lo, hi],
  every = }` — a CLAMPED write applied while the branch is selected (the use-loop:
  holding at the stove fills hunger), with `index` accepting a counter name for a
  genuinely runtime-computed write (the scan loop's in-game-proven composition).
  `[[behavior.drift]]` is the field-level twin: a periodic clamped write in the
  ticker's clock segment, independent of tree selection (need decay must tick while
  the unit walks, cooks, or sleeps — and the selector only fires one branch per unit
  per tick, so decay could never live on branches). Clamps are mandatory and every
  operand is fenced to ±10^6: the 26-bit CalcStack re-reads an overflow as a
  different variable class, so an unclamped meter is unrepresentable, not merely
  discouraged. A field using neither compiles byte-identical to before, on both
  backends; a drift gate flag nothing ever raises refuses at build.

### Fixed — a `[behavior]` timer field's countdown no longer follows you out
- FF9's countdown HUD is engine-global and save-persisted by design (the Festival of the
  Hunt's clock spans Lindblum), so a minigame clock armed by `timer =` used to keep
  rendering on the world map and in unrelated fields after any walk-out — and even
  survive save/load. Every exit the build compiles for a timer field (gateways incl.
  worldmap and forced-ATE, choice/ferry rows, `[ate]` warps, cross-field ladder tops,
  elevator `warp_to`) now disarms the clock right before the transition; battles keep it
  on purpose (battle AI reads the countdown). A no-timer field builds byte-identically.
  The bundled engine's ~ debug menu warp does the same teardown (s80), since it bypasses
  the field's scripted exits.

## [1.0.0b19] - 2026-08-06 — A third world map, dungeons drawn by hand, and summons of your own

> Re-cut of the never-published 1.0.0b18: its tag's CI run failed on the bare Ubuntu box (the first
> non-Windows, no-install, no-Qt machine this release's tests ever met) and nothing shipped under it.
> Same content plus the portability fixes below.

### Fixed — bare-box portability (the b18 CI catch): three real bugs, seven test gates
- **`reid` crashed on every Python below 3.13** — both its EOL-preserving reads used
  `Path.read_text(newline="")`, a 3.13-only keyword; the floor is 3.11. Now `read_bytes().decode()`,
  which preserves CRLF/LF exactly the same way on every version.
- **The summon staging default broke POSIX** — `DEFAULT_OUT_DIR` was a Windows drive path, which on
  Linux/macOS is *relative*: it landed inside the caller's cwd (the repo, on CI) and the local-only
  provenance guard rightly refused it. Non-Windows now gets a home-anchored default with the same
  outside-everything properties.
- **`summon-import` validated the file extension AFTER resolving the game path** — a user with a bad
  file and an unset game path got the config error instead of the real one. The extension refusal now
  comes first and needs nothing else.
- Seven test-side gates for machines without PySide6 or an FF9 install, each the established pattern:
  module-level `importorskip` on four Workspace GUI files, scoped skips on the behavior-sim Qt half and
  the two placedoc region tests, the proven `_game_ready()` install gate on the eight ferry
  worldmap-cascade tests and the nameplate dispatcher oracle, and platform gates on the two tests that
  asserted Windows path semantics (case-insensitive snapshot keys, backslash spelling-fold) which are
  correct per-platform behavior, not portability bugs.

### Added — mains-rect orphan census (Class C) in the orphan-decal gate
- The orphan-decal gate (`world/orphangate.py`, WARN-by-default in `world-transplant`/
  `transplant_region` and the junction generator's advisory) now censuses **mains-rect
  orphans**: a tri wearing one ground family's mains rect while its own IDALL topograph
  belongs to a different family — the batch-1 grow-9013 **family-selector slip** (tri 521
  of Block[2][17]: a grass-topo wedge wearing a byte-lawful desert mains evaluation,
  invisible to the STRIPS-only census; forensics in
  `studies/path-d-new-world/grow/batch1-junction/TRIANGLE.md`). A raw family mismatch is
  NOT the defect — the ratified landmass wears 150 deliberate cross-family tris (the
  dunes sand-patch dressing, stock's scrub substitution idiom) — so Class C carries THE
  SPARING LAWS (island-class worn rects only; THE ISOLATED-STRAY LAW, the forensics'
  size-1-component discriminant; THE MIXED-CELL PAIR LAW), byte-validated on the live vs
  pre-fix trees: `{}` vs exactly the filed tri. `--redress-orphans` fixes a Class-C hit
  via THE TRANSLATION LAW in reverse (`fix_triangle.py`'s applied shape): uv-only, IDALL
  never touched, refused without a per-vert worn-family evaluation witness (a smear
  translated is still a smear). Gate results gain `checked_mains`; census stats gain
  `n_class_c` and the `mains_spared` re-adjudication trail.

### Fixed — turbo-injection (arm B) guards on the three polled minted lanes
- `[[qte]]`, `[[numeric_input]]` and `[[behavior.hud]]` all polled `B_KEYON` behind
  dismiss-inhibited Auto/Transparent windows — exactly `ShouldTurboDialog`'s second arm
  (UIKeyTrigger.cs:984-988), which synthesizes a Confirm into the script's own input
  stream under a latched F9 (TurboDialog is ON by default, session-persistent, no
  indicator). Un-guarded: a QTE round resolved itself hit-or-miss on frame 1 (the
  injected mask carries the PHYSICAL face-button bit bound to Confirm, EventInput.cs:521-527,
  so the lane's Cross/Circle polls read it), a bid stepper submitted its start value
  (its poll mask contains KEY_CONFIRM), and a hud strip armed the predicate for every
  other poll in its field (hire pollers, ATE gates, press-action regions). Every minted
  window in the three lanes now carries `[NTUR]` (`preventTurboKey` bails before BOTH
  arms, renders nothing, never blocks real presses); the QTE score/payout and stepper
  echo READOUTS gain it by the same rule the TOML lanes get from `want_no_turbo`.
  Window styles untouched — flags 160/16 are the lanes' stock look and overlay
  mechanism. Known cost, documented at `hud_mes_text`: while a hud strip's guard is
  asserted, dialogue turbo-skip in that field is mostly off. In-game F9 A/B: all three
  lanes owner-confirmed; the QTE finale needed a round 2 — THE FINALE RENDER-RACE
  (`[NTUR]` asserts only on a label render pass; the turbo fan-out clears it on every
  delivery, so a guarded window opening the frame after a turbo-eaten one dies unrendered).
  The verdicts now carry the guard too (the outcome is a readout in spirit) and
  `Wait(FINALE_GAP)` idles the machinery before each post-score finale window.

### Added — guard-rail hardening: skip ceiling, dual-topology check, meshedit properties
- **THE SKIP CEILING** (`tools/nightly_gate.py --skip-ceiling`, default 32): the collect
  floor is structurally blind to a module-level `skipif` — a silenced family still
  *collects* — so 56 tests skipping en masse read as a green ledger. A green run whose
  skipped count exceeds the ceiling now gets its own `skip-long` verdict (rc 1), tripping
  the standing red-ledger triage rule. Proven fired live (narrowed `--pytest-args` run,
  state restored); rationale + re-seeding rule in `tools/nightly_gate.md`.
- **THE DUAL-TOPOLOGY CHECK**: `BlockMesh` carries its topology twice (`tris` +
  `flat_index`); a builder editing one and not the other shipped a mesh whose census read
  one representation while the engine read the other. `validate_blockmesh` now refuses the
  divergence at the write seam. Converting `.tris` to a derived property is REJECTED (the
  winding fix legitimately mutates tris in place) — recorded at the check.
- **Four Hypothesis properties on `meshedit`** (and only meshedit — the 100% offline
  layer, so they run in public CI and in a fresh worktree): every ring edge appears in the
  triangulation (the RING-CONFORMITY law — the class that shipped one missing face past a
  sampled gate), plan area conserved, no off-ring vertex, `flat_patch` winding matches the
  requested sign. `hypothesis` joins the `dev` extra. Guard-rail loudness, not coverage —
  gates are not oracles. Audit rec 18: the audit's 18 ranked recommendations are now ALL
  either shipped or explicitly refused-with-reasons.

### Added — the provenance gate's world chapter + THE ATLAS-LAUNDERING GUARD
- `docs/PROVENANCE.md` now covers the one pillar whose deliverable IS derived bytes: deployed
  `.ff9mesh` worlds are Square-Enix-derived, never committed or wheeled, and **the shareable
  artifact is the recipe** — the `world-fuse` compose toml + `world_manifest.json` + the deploy
  ledger reproduce a world byte-for-byte on the recipient's own install (measured: zero diffs
  on re-compose). And the third-party vector is closed: `world-atlas-add-tile` paints into the
  atlas the ENGINE resolves — Moguri's HD artwork on a Moguri install — and used to deploy the
  painted whole silently. `atlas.add_tile` now warns when the base is a loose third-party
  override, records the lineage in a `<atlas>.png.provenance.json` sidecar, and carries the
  taint forward across repaints of our own override; the CLI prints the third-party notice and
  the clean-room path (`extract_atlas(source="bundle")` → repaint → `deploy_atlas`).
  Audit rec 17 (CRITIC #5).

### Added — THE COMPOSED WORLD: one toml, fixed tiers, a manifest that refuses foreign bytes
- `world-fuse` now runs full compositions: beside `[[placement]]`, the layout toml takes
  `[[island]]`, `[[mountain]]`/`[[forest]]`/`[[hill]]`, and `[[coastnav]]`/`[[rim_retile]]`
  tables — each calling its verb's existing entry point unchanged (no new geometry code,
  unknown keys refuse) — executed in the fixed tier order base-mint → relief → nav-stamp
  regardless of document position (a literal ordered list, not a solver). A real run stops
  at the first failing step and reports the rest `skipped` (later tiers read the deploys of
  earlier ones). `world_manifest.json` lands beside the deploys recording per-file md5 plus
  the spec table that produced it (the bench_pipeline pattern); a later compose REFUSES
  over manifest-diverged files without `--allow-overwrite`. Measured live: the same toml
  re-composed writes ZERO changed files — reproducibility the Southern Ring never had.
  Deliberate layering: `--allow-overwrite` waives the manifest gate only; the rec-6 seam
  ownership refusal keeps its own lever. Audit rec 16.
- **THE OUT-OF-SEAM LEDGER GAP, found live by the compose smoke and fixed**: the coastnav
  stamp and the rim retile rewrote deployed `.ff9mesh` files in place WITHOUT a ledger row,
  so the very next `deploy_override` at that cell+part refused our own bytes as foreign
  (island mint → its default coastnav stamp → island re-mint refused). New
  `mesh.record_ledger_write` ledgers legitimate byte-level rewrites; both writers call it.
- **The Tweak protocol** (`transplant.Tweak` + `_check_tweak`): the contract every tweak
  class already satisfies (part / apply / emit / gate), now enforced at the top of
  `transplant`, `transplant_region` and `morph_in_place` — a malformed tweak fails at the
  call site by class name instead of as a mid-build AttributeError. Constructor args stay
  bulk geometry by design; the declarative boundary is the builder functions.

### Changed — the DCC bridge split: fail-closed write path, permissive read path
- **The TERRAIN rebuild lane is CLOSED.** `world-mesh-build --part` now offers `object`
  only, and `blendio.build_from_obj(part="terrain")` refuses with a message naming the
  real terrain paths (`world-terrain` reshape, `world-transplant` carry, the interior
  relief verbs): the OBJ round-trip cannot carry per-triangle IDALL, so a rebuilt terrain
  would wear ONE uniform walk/event id — a walkability bug no gate can see. A face-index
  IDALL sidecar was rejected (Blender does not guarantee face count/order across an
  edit); `allow_uniform_terrain_idall=True` remains as the explicit bench-prop escape.
  Exporting terrain to LOOK at it is untouched.
- **THE BLOCK-FRAME GATE**: `build_from_obj` now refuses, before the deploy, any build
  whose local bbox escapes the block frame (x∉[0,64] / z∉[−64,0] beyond `FRAME_EPS`) —
  an out-of-frame vertex is culled or garbage in-game, and the two shipped test fixtures
  that had quietly modelled north of their block prove the class is real. A
  degenerate-triangle count rides the summary as a printed warning, never a refusal.
  (No `weld_audit` here — it is calibrated on carried stock and would false-refuse
  hand-modeled buildings.)
- **THE DEPLOYED-INSPECTION EXPORT**: `world-mesh-export --mod-folder` routes every
  block read through `entrance.read_block_stacked` (override-first), so the OBJ shows
  what the engine will actually LOAD — kit output included; `--part all` exports every
  carried part with a sidecar `.mtl`: the real extracted atlas (`map_Kd`) for
  terrain/object and colour-coded flat materials for the beach/sea ring, so the ring
  ladder reads at a glance in Blender. Read-only and permissive (a missing part skips, a
  failed atlas extract degrades to untextured). Audit rec 15.

### Added — THE T-JUNCTION DIFFERENTIAL gate on every transplant build
- Both carry builders (`transplant` / `transplant_region`, i.e. every `world-transplant`)
  now gate on MINTED T-junctions — a vertex resting in the interior of another face's
  edge, watertight in exact arithmetic but a float32 hairline crack in game, invisible to
  the weld audit (which only sees near-MISS duplicate vertices) and to the render gate at
  most cameras. Differential like the census/stacked gates: the baseline is the pristine
  gather (donor tris + clipped strip polys, pre-tweak), each hit back-maps through the
  census's own donor inverse, and a hit is inherited only when its witness vertex, its
  edge (or the pristine edge it is a clip sub-segment of), AND the witness-on-edge
  relation all exist in the donor — so stock's own T-junctions carry green and only
  authored connectivity is judged. Edited scope is found by EDGE membership (a patch that
  reuses pristine boundary vertices verbatim is still judged on its new connectivity),
  the scan is clustered to the edited tris' 8u neighbourhoods (a plain rigid carry scans
  nothing: `edited=0`), and every 2D plan hit is confirmed in 3D the study-probe way, so
  a bridge deck crossing a gully edge in plan reports `layered`, not a crack.
  `--allow-tjunc FILE` takes a NAMED-exception list (the study `tjunction_allowlist.json`
  shape — never a blanket waiver). Calibrated green on the in-game-proven (7,17) rot-90
  carry, the accepted (8,17)+2x2 island, a (14,1)+4x2 crescent-shape region and the
  `--ground desert` retile; the hermetic red test fails if the gate is unhooked. Promotes
  `studies/path-d-new-world/probe_tjunction.py`'s law through the kit's own
  `meshedit.find_tjunctions`. Audit rec 14.

### Added — `world-donors` + the falsified-lane banner: the CLI carries the verdicts
- The project's falsified/proven verdicts lived in CLAUDE.md §8, a 1200-line study README
  and code comments — never in `--help`, never at runtime. Now `world-island --beach`
  (THE LADDER MINT, falsified over 4 playtests; not `world-transplant --beach-mint`, which
  is live) banners its verdict in `--help`, at runtime, and in the module docstring, each
  pinned by a test that goes red if the banner is deleted. And the qualified-donor list —
  which contradicted itself across sources — is now the read-only catalog
  `world/data/donors.toml`, printed by `world-donors [--class massif]`; a DRIFT test pins
  every frozen donor literal in interior/island/transplant to a catalog row, so the table
  cannot become a fifth stale copy. The geometry modules keep their bit-frozen literals by
  design. Audit rec 13.

### Added — `frames.py`: the canonical coordinate frames, additive only
- `world/frames.py` states the world/block/lattice conventions in NAMES: `lattice_ij`
  (j≥0 from negated z) vs `lattice_raw_xz` (j≤0 raw floor) — the same input, different j,
  now a name mismatch instead of a silent sign bug; `wrap_world_xz` is the ONE toroidal
  fold (moved from navimap; coastnav's ground query now folds BOTH axes). The falsifier
  test ran FIRST and proved the 14 scattered literals already agree, so nothing was
  refactored — existing call sites keep their playtest-proven arithmetic (directional
  rule: new code imports frames). Loudness: `terrain reshape` reports `off_grid` + a SEAM
  NOTE instead of silently not touching the far side of the world seam, and the placement
  census's `frame="block_local"` refuses a world-frame mesh that would have passed
  vacuously green. Audit rec 12.

### Added — ONE engine-cited registration order; the census measures the carried ensemble
- `placement.REGISTRATION_ORDER` (cited to `WMWorld.cs LoadBlock`) replaces four
  hardcoded copies in three mutually inconsistent orders; `build_meshlist()` is the one
  constructor and `census()` refuses an out-of-order stack. `world-mountain`'s census now
  measures the REAL carried Object/Falls/River/RiverJoint overrides instead of hidden
  blanks — Object registers ahead of Terrain, so a carried massif Object over the probe
  point fails the gate instead of passing by omission. Also fixes the stacked read's
  `str.capitalize` wart that could never name a deployed `RiverJoint` override. Audit
  rec 11.

### Added — `world-readback`: the zero-consumer instrument gets its first reader
- The s22 debug menu's block dump (engine ACTUALS: every child mesh, the walkmeshes the
  Raycast reads, the bound material/shader/texture) shipped with zero consumers — every
  offline gate scored the kit's intent while the one ground-truth instrument went unread.
  `world-readback <dump-dir> --mod-folder X --disc N` reconciles a dump against the
  deployed tree: vert-for-vert at float32 width (the dump's `R`-format floats round-trip
  float32; float64 `==` would flake), the walk IDALL set from the `# tan` trailers (catches
  the same-geometry-wrong-identity divert class), which render child each Form1 walkmesh
  actually is, and the empirically-bound materials the EFFECTIVE-PREFAB law was guessing
  at. Human-in-the-loop by design: ~ → World → Dump, then run the verb. Audit rec 10
  complete (step 4, the engine-side sea fallback fix, waits for the next DLL rebuild).

### Added — the engine's own loader predicates now guard the write seam
- `validate_blockmesh` transcribes the s34 loader's ReadMesh checks verbatim (version 1;
  vcount 1..65535 — Unity 5.2.3 has 16-bit mesh indices only; icount ≤ vcount*3; every index
  in range) plus the UNINDEXED CONTRACT (now ValueError, not assert — the `-O` trapdoor) and
  a NaN/inf scan the loader cannot catch, running inside `ff9mesh_bytes` so nothing
  engine-rejectable reaches any file — a runtime-rejected override does not fall back to
  ocean on a reclaimed cell, it silently becomes a DIFFERENT block's walkable geometry. A
  drift test pins the patch's literals so an engine-side bump fails the suite instead of
  voiding deploys; `read_ff9mesh_header` is now THE one header parser (worldscan and
  coastnav each carried a private copy). Audit rec 10 steps 1-2; the `world-readback`
  ground-truth verb (step 3) follows.

### Added — THE ONE-WAY WALL GATE: world-terrain finally checks what it sculpts
- `world-terrain` displaced stock land with no check of any kind (the audit's one named
  coverage hole). The gate the audit prescribed (per-edge `GATE_CLIMB`) was RE-derived from
  the engine's actual mechanics and corrected: a displaced continuous mesh never makes a
  step discontinuity — the true ceiling is per-tick (ground may rise 2.34375 per 0.4375u
  step, `placement.WALK_SPEED`), so faces above ~79.4° are ONE-WAY WALLS (descendable,
  unclimbable — the soft-lock pit class) and REFUSE without `--allow-steep`, while slopes
  above 28.6° (the grass-look p99) warn about texture stretch. The per-edge letter would
  have refused a 43° hill the engine walks happily. Per-block `walkability` in the summary
  + CLI notes. Audit rec 9 step 4, closed.

### Fixed — the gate headline stops lying, and a REFUTATION worth recording
- `world-transplant`/`world-morphs`/`world-island` printed "gates CLEAN" in the same breath
  as warn rows (`clean = all(g["ok"])` is the DEPLOY verdict; under WARN-default a dirty
  gate keeps `ok=True`). Every texgate row now carries a `status` (pass/warn/fail) and the
  three headlines derive from one `_world_gate_headline` helper — a warn row can never
  print as CLEAN again. ALSO: the audit's companion step ("promote the two 1.000-calibrated
  texture gates to enforce-by-default") was tried and REFUTED by the kit's own corpus —
  family-rect fails real desert-family region carries (its stock calibration covered grass
  mains only) and zero-uv-area flips 20+ dummy-UV hermetic fixtures; the refutation is
  recorded at the composite so it is not re-proposed. Audit rec 9 (the honesty half;
  the terrain-reshape climb gate follows separately with its own calibration).

### Added — the coupling note: what a geometry edit silently invalidates
- Six audit lenses reviewed the producer side; nobody asked what is a FUNCTION of the
  geometry. The disc mirror was the only auto-run post-step — vehicle legality
  (`world-coastnav`), the minimap, and the `(zone, topograph)` encounter join all go stale
  without a word (the sail-through-cliff class). Eleven land-writing handlers now print
  `COUPLED, not rebuilt:` naming exactly what to re-run, flag-scoped per verb (topograph
  changers add the encounter line; interior relief skips coast/minimap). Auto-restamping is
  deliberately NOT done — a coastnav stamp needs the coast's vehicle-class intent, and a
  wrong stamp is authored surface. Audit rec 8 / critic finding #1, the "cheapest 80%".

### Fixed — ONE Sea5 tile classifier (three copies had three arity rules)
- The same question — "which deepset/transition tile is this cell?" — had three answers:
  `water.read_sea5_tiles` required all 4 corners, transplant's carry-gate reader took ≥3 with
  a degeneracy guard, and rimretile's rim-audit reader fitted WHATEVER corners existed — a
  2-corner sliver got the first rotation in `ROTS` order (an arbitrary answer) and the audit
  iterated to a fixed point on it. Now `water.classify_sea5_cell` (+ `sea5_deepset_of`) is
  the one owner; the arity is an EXPLICIT argument at all four call sites (4 = reference,
  3 = the sliver relaxation, <3 refused outright), and the two deepset readers agree by
  construction. Calibrated on all 52 deployed Disc9 Sea5 parts: 276 cells, old-vs-new
  identical (0 dropped / 0 flipped) — behavior-preserving on accepted content, the sliver
  hazard closed for future crop/shift edits. Audit rec 7 / critic finding #3.

### Added — the world deploy LEDGER + the ownership refusal (the shared-install seam)
- Every `deploy_override` write appends one JSON line (cell/part/discs/sha256/kit/utc/argv)
  to `<mod_folder>/.ff9world.jsonl` — append-only JSONL because 18+ concurrent sessions
  share one install. Before overwriting DIFFERING bytes the seam now (a) REFUSES when the
  on-disk bytes match no ledger entry — another session or a hand edit owns them
  (`force_overwrite=True` / `$FF9_WORLD_FORCE_OVERWRITE` overrides; an empty ledger is
  permissive, the bootstrap case) — and (b) parks a `.bak-<ts>` beside the file (hoisted
  from the interior lane so ALL nine writers get it; backups are invisible to the disc
  mirror and the fuse existing-overrides gate, whose bare `startswith` was a live hazard).
  `world-ledger [--drift]` reads it back: last write per target + every deployed file
  matching no entry. Mesh bytes untouched (`ff9mesh_bytes` factored for in-memory compare;
  the determinism pin is the headline test), and `read_ff9mesh` now rejects a foreign
  version int instead of silently riding an abandoned experiment. Audit rec 6 — the item
  three lenses converged on (the Grimhorn-falls overwrite class).

### Changed — THE PATCH-AVOIDANCE LAW supersedes patch consumption (owner round 7)
- The whole-component consumption below survived one deploy: it LEGALLY ate the
  crescent's visible authored meadow (the wobble-escape ladder bit its rim, patch-whole
  consumed the component) and the island degraded to scattered 1-edge singles. Patch
  features (topo 4/38/42) are now inviolable: a structural drop touching one REFUSES
  ("PATCH-AVOIDANCE"), and the ladder consumes MODAL-family tiles only. Consequence,
  measured by a full scanner sweep: the bent crescent currently has ZERO lawful deep
  windows — the wobbly-cell fill is the registered reopener. The deployed instance is
  reverted to the pure excise carry (meadow restored byte-exact, 36/36 grass tris).
  Build coverage moved to a synthetic fixture (mixed cell, wedge, containment, weld);
  3 mutations killed.

### Added — the stacked-sheet walkability census: the gate for walking UNDER the ground
- `placement.all_sheets` (ported from the bench walk instrument that reproduced the
  lawn-under-hill playtest pin at 0.00u): every filter-passing sheet on the vertical line in
  engine scan order. `census()` gains `stacked`/`inversions` — samples where ≥2 WALKABLE
  sheets (`WALK_OK`, the decoded on-foot topograph mask) stack with the top two ≥0.3u apart
  (`STACK_GAP_MIN`, calibrated against the owner-accepted V-shore bench: without the floor,
  5 relief-seam micro-overlaps judged the ACCEPTED island defective). `place()` is
  first-hit-or-MISS and structurally blind to this class. Gated at all three lanes:
  `interior.census_gate` raises, the island `clean` predicate refuses, and `world-transplant`
  judges DIFFERENTIALLY (an inherited donor stack — a canopy, a bridge deck — is not an
  introduced defect). Plus: the engine's 0x31EE flight-only VETO now abandons the whole mesh
  in `place()` (walk_sim semantics), and `census`/`build_meshlist_index` REFUSE the two
  registration-order exception blocks the simulator does not model (Water Shrine 219's short
  scan list; prefab-driven Volcano splices). Audit rec 3 — the last Tier-1 item.

### Fixed — the interior census gate could not fire: it scored an UNCUT Sea4 no lane deploys
- `interior.census_gate` censused the whole synthetic sea plane, so any terrain hole grounded
  on phantom sea at y=0 and the `MISS == 0` predicate was unreachable for the one stranding
  class it exists to catch (a study ledger had already banked its silence as a pass signal).
  Now it cuts the plane via `island._cut_plane` — against the PRE-EDIT terrain when the new
  `baseline=` is given (the disk's Sea4 was cut against that footprint; all three
  `world-forest`/`hill`/`mountain` call sites pass it), else against the edited bm. Proven
  red-on-old/green-on-new by a hermetic punched-hole test (single-cell and 2x2, monkeypatched
  sea plane, no install); a companion test pins that hole-BOUNDARY sea tris drop even without
  baseline (the per-tri conservative cut, edge-inclusive). Audit rec 4, step 1.

### Fixed — the world relaunch tax was self-imposed: geometry edits apply via the scene reload
- Playtest-proven (hill deployed, byte-swapped mid-session, vanished on the next reload;
  `Memoria.log` re-reads every `[WorldMeshOverride]` per reload): the world-scene rebuild
  (`~ → World → "Reload overworld on state"`, or exit to a field and return) re-reads every
  loose `.ff9mesh` override — the CLI's "RELAUNCH (a loose asset isn't hot-reloaded)" claim
  was FALSE and taxed every world iteration. All 11 geometry-verb apply notes now route
  through one `_world_apply_note` helper stating the reload path + the honest RELAUNCH-only
  list (DictionaryPatch/BattlePatch line, FolderNames change, DLL rebuild), gated by a
  source test that goes red if the false claim returns. World iteration: deploy → reload →
  look, ~1s. Also: `world-deploy`'s "+ smooth normals" now says the channel is render-inert
  on WorldMap/Terrain, and `docs/OVERWORLD_RECIPES.md` collects the proven overworld
  command sequences (indexed from the tutorials page).

### Changed — the placement ground query gained a spatial index (a pure accelerator)
- `placement.build_index`/`build_meshlist_index` (promoted from `coastnav._build_grid`, which now
  aliases them — one copy, so a calibration fix lands once) + an `index=` fast path on `place()`;
  `census()` indexes by default. Byte-identical verdicts by construction (ascending AABB buckets
  reproduce the file-order first hit), gated by a dense agreement test over stacked/skipped/
  down-wound/bucket-spanning geometry. Measured 34x on the audit's 4.6k-tri census benchmark
  (larger on stacked meshlists, where a MISS used to scan every triangle of every part) — the
  fix that makes "sample the census finer" affordable (audit rec 2, CRITIC #2).

### Added — `world-render`: the offline overworld renderer, promoted into the kit
- `world.render` — the Path D render gate's engine-faithful software rasterizer (UNLIT,
  NEAREST, alpha-0=white, game-eye cull, perspective-correct UV, per-pixel owner buffer),
  promoted from `studies/path-d-new-world/render_gate.py` as a site-parameterized library
  (the meshedit precedent; the study file is now a thin shim bound to the bench preset).
  Byte-faithful lift: the six committed bench cameras render 0-px-identical, and the
  bench's flow/blank/holes/peer gates stay green through the shim.
- `world-render --around WX,WZ | --preset bench-vshore` — render deployed blocks with an
  auto-derived rig reproducing the two committed close-range vantage classes (near-top-down
  ~60° `close_*`, low waterline `graze_*`, four azimuths each, heights anchored to the
  site's own median ground). Read-only; a report, never a gate — the blind-spot ledger
  prints with every run. Needs numpy (`ff9mapkit[image]`).

### Added — THE PATCH-WHOLE LAW + THE WOBBLE-ESCAPE LADDER (the unseamable patch)
- Round 6's verdict ("you're trying to seam the unseamable") is now law. The map-wide
  census (90 topo-4 rects, 40-90% soft neighbour context, 20 patch components) proves
  grass-on-desert patches are artist-authored FORM, not a decodable coding — so the
  tiled fill's drop consumes any touched patch-family component (topo 4/38/42) WHOLE
  (refusing when it reaches the morph's rect frame) and the fill NEVER emits patch
  tiles: the vacancy refills modal ground, and stock's own patch edges are never cut.
  The whole-component extension can land the hole boundary on wobbly stock rows; the
  wobbly refusal now carries its offending edge and THE WOBBLE-ESCAPE LADDER consumes
  the owner tile and retries (measured convergence on the crescent: 5 hops). THE SEAM
  INVARIANT is a test: no kept patch tri shares an edge with the fill. 3 mutations
  killed; redeployed — the crescent's cut 6-cell grass component is honestly gone,
  the big southern patch untouched stock.
### Added — `polled` / `no_focus`: a window a turbo session cannot eat
- **`polled = true`** on a `[[choice.options]]` — or an `[ate]` option, the second lane into the same
  emitter — swaps a reply from the ordinary blocking window to the shape
  a page the player must *read* actually needs: **open async → hold → poll for a real button edge →
  close from the script** (32 bytes, values published before the open so the width bakes over the real
  numbers). A blocking window cannot be turbo-proofed at all — every tag that survives a latched **F9**
  also blocks the player's own Confirm, and then the blocking window hangs the script forever.
- **The reason `[NTUR]` alone was not enough.** `ShouldTurboDialog` has **two** arms. The known one
  fans a synthesized confirm out to every open window. The second fires *only* when every open window
  is button-inhibited **and** one is in the bubble/transparent family **and** the script armed a button
  poll — and it writes a confirm **into the script's own input stream**, so the poll reads a press
  nobody made. Since the poll opcode is itself what arms that path, “hold the window and poll” was the
  exact configuration it serves: same symptom, new mechanism. A polled window therefore ships **three
  independent guards** — a poll-safe `style` (structural, refused at the emitter), `[NFOC]`, `[NTUR]`.
- **New `no_focus` key** on every dialogue-bearing block emits `[NFOC]` (button-inhibit + no choice
  reset). On any **blocking** window it is an unconditional softlock, and `lint` refuses it on *every*
  such block — `[[npc]]`, `[[prop]]`, `[[event]]`, `[[on_entry]]`, `[[coop]]`, a cutscene `say`, and a
  `[[choice]]`/`[ate]` option reply — together with `hold = true` and a literal `[NFOC]`/`[TIME=-1]`,
  none of which had any check at all before. A cutscene `open` step is the async exception: the hold
  is load-bearing there and the window ledger already enforces its `close`.
- **`polled` is refused where it is not wired.** The key is *read* on every dialogue block (it
  defaults `no_focus` on), so `[[npc]] polled = true` used to mint that same softlock while the
  schema lint claimed the build never read it. `lint` now refuses the key outside its two emitting
  lanes and the schema message says what really happens.
- **`no_turbo` no longer discards an explicit `true` on a held window.** The rule opened with “an
  already-inhibited window needs nothing”, which made *inhibited **and** turbo-proof* unrepresentable
  — precisely the polled page's shape. `lint` also checks the emitted `.mes` entry of a polled row for
  both tags and refuses `[IMME]` / `[PAGE]` / `[WDTH=…]` / any `duration`, each a different
  in-game-only failure. (The width arm was keyed on a valueless `[WDTH]` the engine never writes, so
  it could not fire; it matches the real `[WDTH=…]` form now, and `[WDTH]` is refused because the
  engine *dummies* it, not because it changes a width.)
- The shape is one of stock's most common idioms (2,034 `WindowAsync`+poll sites across 115 shipping
  fields), not an invention; Chocobo's Forest counts your catches exactly this way.

### Added — the completion Journal: one catalog, an offline report and an in-game dashboard
- **`ff9mapkit journal report|diff|rows|lint`** reads a real save (`EncryptedSavedData`, AES-256-CBC)
  and prints a 100%-completion readout: story beat, Treasure-Hunter points and rank, chocographs found
  and dug, beaches, Stellazzio, ragtime, cards and collector level, Mognet delivery and lock state,
  gil, key items, play time — **48 rows, each carrying the engine `file:line` its read was derived
  from**, and `diff` reports what one session completed.
- **The rows are a CATALOG, not a report.** The same 48 `RowSpec`s carry both a Python reader and an
  `.eb` expression for the same quantity, so the offline tool and the in-game screen cannot drift:
  31 rows declare an expression, 17 declare a reason for having none, and a row with **neither or
  both** fails `journal lint` and a test. Denominators come from the engine's own `AchievementInfo`
  targets (re-verified identical across `DataWorld` and `DataJapanese`), never from a wiki.
- **The in-game dashboard (`journalfield`)** renders those rows as seven paged screens on **stock
  Memoria, no engine patch**: talk to a lectern, pick a category, read live counters published into
  `gMesValue` by `.eb` expressions immediately before a modal window opens. Because the window is
  modal, the engine's 8-slot `gMesValue` ceiling becomes *8 per page* rather than 8 globally, which
  is what makes 48 rows fit in 4.8% of the `.eb` offset budget.
- **`[[choice]]` options gained `values`** — a list of expressions published to `gMesValue` slots just
  before that option's reply window. Any reply that echoes a live number can use it; it reuses the
  hud lane's validator rather than forking it, and the `[TEXT=]` row-index clamp is *emitted* rather
  than checked.
- **`eb/exprsem.py`** classifies **all 122 expression operators** by arity and read/write/impure
  against the C#, with a completeness test that fails in both directions — added because a
  name-pattern gate had been letting `B_PARTYADD` (which recruits a party member) into a value
  re-evaluated every frame. It also brings real RPN stack-balance validation; `exprasm.assemble` was
  never an arity checker despite a docstring saying so.
- Not shipped, deliberately: **a chest count**. FF9 has no per-chest registry at any price, so the
  row is declared `untracked` rather than fabricating `N/446` from a figure that does not
  self-reconcile. Treasure-Hunter points and rank are exact and first-party; those ship instead.

### Added — `[[text_table]]`, a field's own string banks
- **`[[text_table]]`** declares a `[TBLE]` string bank (`name` + `rows`) and any authored line can read
  a row from it with `[TEXT=<name>,slot]`, where the slot holds the row index the `.eb` publishes. The
  bank operand is a **txid in the field's own `.mes`**, and the build assigns txids **by position** —
  so a hand-written `[TEXT=612,2]` bakes an id that moves the moment a line is added above it, and
  every way that goes wrong is silent in-game (a wrong bank renders another table's row; a bank with
  no entry renders `String.Empty`, i.e. a blank line, with no log). The lane therefore takes a name,
  allocates the entry **last** — so a field without one is byte-identical to before — and substitutes
  the real txid, from the same function `build_mes` derives its own mapping from. An unknown name is
  refused at the substitution site, not merely reported. This is what a prose row like a Treasure-
  Hunter *rank letter* or a Festival-of-the-Hunt *winner name* needs; before it, the kit's only
  `[TBLE]` emitter was hardwired to the Mognet roster.

### Fixed — THE WEDGE GROUND LAW + THE MIXED-CELL PAIR (the grass-edge mismatch)
- Round 5 on the bent crescent: stock's grass-on-desert patches are an EDGE-CODED tile
  system (~8 distinct rects — interior/edge/corner, a Wang-like land vocabulary) that a
  nearest-source clone cannot compose; the fill had extended the patch into new territory
  with interior tiles and Voronoi-chunk borders. Now NEW territory clones only the MODAL
  ground family; a patch family reproduces only in its own offset-zero cells, whose stock
  edge tiles already carry the transition (the beach-mint lesson, on land). Mixed cells
  (two topos on the tile diagonal) keep their PAIR — pieces split at the exact diagonal,
  each side carrying its own rect + idall. 3 mutations killed; redeployed — the fill's
  grass is the faithful 7-tri stock fragment, the wedge pure desert.

### Fixed — THE TILE-RECT CONTAINMENT LAW (the promontory shards)
- The tiled-mains fill assigned each Delaunay tri ONE source tile's affine map by centroid
  cell; a tri spanning cells (or sitting on stock's WOBBLY lattice — 4u spacing, per-vert
  jitter to ~2u) mapped uvs outside the source tile's atlas rect and rendered gutter/foreign
  sub-tiles in-game (white/water/rock shards on the bent crescent's promontory, 22 of 51
  authored tris measured escaped). The land atlas is not the self-tiling water sheet: the sea
  zip's documented escape tolerance is a WATER-texture property, and capability 1 carried the
  vocabulary without that hidden precondition. Now: the new outline refines at every 4u
  cell-line crossing (stock coast outlines carry exactly these verts; tiled lane only — grass
  stays byte-identical), fill tris clip per cell with chord verts snapped onto boundary/
  triangulation verts (no T-junctions; `_BOUNDARY_SNAP` 0.4u, pinned by the playtest's
  visibility line), uvs evaluate by THE CUT-VERT LAW's shape — the fill cell's EXACT square
  onto the source tile's EXACT uv rect — and a hard per-tri rect-containment gate plus a fill
  weld pass (near-miss chord canonicalization) close the class. Redeployed clean: 98 authored
  tris, 0 escaped. HONEST SHRINKAGE: the comma's hole boundaries wobble to 1.24u past the
  lattice and now refuse (their earlier CLEAN scores came from the containment-blind gate
  set); the wobbly-cell fill is the registered follow-up. 5 mutations killed.

### Added — fuse off-lattice water tolerance (study 3) — and the honest strait verdict
- `fuse_layout` refused any off-lattice vert at a shared border. New: an off-lattice vert on
  a PURE open-water row classifies `water-offlat` and fuses against another placement's
  water/prefab — a conforming vert of the donor's own sheet cannot tear land. Off-lattice
  rows carrying land/beach/shallows keep the hard refusal (mutation-verified both ways).
  The registered target — the Iron Gate strait (comma + reef at 36.2u) — is measured NOT
  unlocked: the predicate clears its off-lattice sea3 rows, but the reef brings its live
  sea1 shore wash to the channel frame (4 rows), which the fuse law rightly refuses. The
  strait class at stock width needs a shore-ladder termination on that frame (the rim-retile
  family lane), registered as the follow-up.

### Fixed — the rim retile's two shifted-carry laws (found by the cluster-shift playtest)
- **THE CROP-SEAM WIDENING**: `plan_rim` audited only outer-frame shallow quads — correct for
  unshifted carries (crop lines land on the frame), blind for a cluster-shifted carry whose
  crop lines land mid-cell. A quad is now planned on MEASURED seam truth anywhere: sea3
  touching deep (stock abuts sea3 to deep nowhere map-wide), or a sea5 whose encoded deep-set
  mismatches its geometric one. **THE CUT-VERT LAW**: `apply_rim` corner-snapped every vert's
  uv — invisible on full frame tiles, a stretched-face smear on the coast-cut partial tiles
  the widening newly plans; the variant's 4-corner map is now evaluated AT the vert (bilinear;
  bit-identical on lattice corners). Both mutation-killed. The composed dot pair is
  playtest-confirmed with both fixes live.

### Added — THE CLUSTER SHIFT: compose carried masses at stock archipelago spacing (study 2)
- `transplant_region` pinned every shift to the ±8u neighbour-strip window, so two carried
  masses could never sit closer than their rects allow (measured floor ~49.8u against stock's
  4–20u cluster regime). An EXPLICIT shift may now exceed the window when the trailing side is
  tongue-less AND strip-less (prefab-ocean-backed): the vacated band is minted as stock-shaped
  sea4 (`lattice_patch`, THE LATTICE LAW) welded to the sheet's own frame verts, generated in
  pre-shift coordinates so the standard shift+partition welds it like any carried tri. Proven
  offline: two chain dots composed at a 5.4u land gap, both dry-runs fully CLEAN. The AUTO
  shift never widens (spacing is an explicit design choice); fail-closed refusals name land
  within the leading margin, a data-backed trailing side, a tongued trailing side, and
  diagonal shifts (one axis at a time). Four mutations killed.

### Added — THE PINCH WALL: single-triangle wall gaps decode (capability 3)
- Byte-level decode of the "window gap N is neither a clean one-quad wall nor a refined fan"
  refusals: 5 of 6 specimens are THE PINCH — the crease contracts to a point
  (`crease[i] == crease[i+1]` byte-exact) and the wall gap is ONE triangle, a real stock
  vocabulary (crescent ×4, chain, comma) that hard-failed `CliffWindow` construction, killing
  even the bump. The decode now accepts a pinch gap (exactly one tri on its 3 roles, else the
  old refusal); `cliff_bump` displaces it like any tile; the structural morphs refuse it
  POSITIONALLY ("window gap K is a crease-pinch"), which the scanner's refusal-steered
  sub-window search turns into viable sub-runs. Results: 4 of 5 pinch-blocked windows bump at
  their geometric ceilings (one carries sea1+sea2+sea3+sea5 — capabilities 2+3 compounding),
  and SIX new structural sub-windows open on the crescent's (17,1)/(14,2)/(15,2) runs. With
  all three capabilities: deep morphs on 3 of 8 palette masses (was 1), the shallow bump on
  every mass with a window. Two mutations killed.

### Added — THE SHALLOW BOW: the conforming bump on shallow-fronted shores (capability 2)
- The cliff verbs refused any window whose waterline touches sea3/sea5 ("pure sea4" law) —
  correct for the structural morphs (part-scoped tweaks would leave coincident verts behind),
  over-broad for the bump, which never drops or refills a sheet. `cliff_bump` now CARRIES the
  coincidence: one part-scoped `SeaBump` per shallow sheet (the proven affine re-eval — the
  caustic stays pinned, the waterline cuts it at a new place), exact per-part expected counts,
  and the fold precheck extended over the shallow tiles. beach1 coincidence still refuses (the
  beach verbs' domain); headland/bay on shallow shores keep the unchanged refusal (the ladder
  rebuild is a registered future rung). 9 of the 10 shallow-refused palette windows flip at the
  full 2.5u envelope; the tenth folds a tile at 1.0u (a genuine geometric ceiling). Also fixes
  THE ANCHOR-ONLY READ GAP: the purity and reach gates read only the anchor cell's water parts,
  so a region window in a non-anchor cell dodged them — all readers now span the rect
  (`CliffWindow.part_tris`), with a region-aware test. Three mutations killed.

### Added — THE TILED-MAINS FILL: deep coast morphs on desert/brush tops (capability 1)
- The cliff morphs' "no grass mains — painted-mural" refusal fired on *not grass*, not on
  *mural*: the morph-envelope study measured 5 of 6 refused coast tops at 81–98% uv-rect reuse —
  heavily tiled families with a real fill language. `cliff_headland`/`cliff_bay` now admit them:
  **THE MEASURED MURAL GATE** (uv-rect reuse ≥ 40%, censused over the window's own rect; topo
  number never decides — topo-49 is 90% tiled on one island and 5% unique on another) and a
  **translate-clone fill lane** that repeats the window's own dropped tiles (the proven water
  vocabulary applied to land; per-tri source idall, MAINS DENSITY GATE, grain-aware clearance
  ladder with a denser 0.9 rung). The wall rebuild's U-cycle is now **harvested from the window's
  own clean gaps** when the grass CYC constants don't cover it (ramp-consistency + ambiguity
  refusals); the grass path stays byte-identical (content-dump-verified) and all golden hashes
  hold. **THE ONE-LANE LAW**: a drop mixing grass with a tiled family refuses — no single fill
  language spans it — and ring extensions admit only already-gated families. Result: deep shape
  control went from 1 to 3 of the 8 palette masses (chain + comma + crescent, all verified
  through the real region transplant gates); the isthmus honestly refuses (its windows consume a
  genuine 5%-reuse mural). Six mutations killed; the coast scanner also stops treating
  "outline vert escapes" as depth-independent, so probe ladders report honest ceilings.

### Fixed — THE GHOST SIDECAR: the object exclusion now applies to the NATURAL donor
- A region carry's per-cell sidecar law ("an Object-bearing donor cell never hosts a foreign
  target cell") was enforced only in the *substitute* search; the natural-donor branch skipped the
  check, so the first object-bearing carry (the crescent) ghost-rendered its donor's baked harbor
  in open ocean at the prefab's block-local pose. The natural donor now requires no Object or the
  identity transform (in-place morphs legitimately render their own). The test named for the law
  only exercised the substitute path — both directions are now covered and mutation-verified.
- Operational corollary, learned the same session: **a redeploy regenerates the sea meshes and
  silently discards a prior `world-rim-retile` — always re-run the retile after redeploying.**

### Fixed — THE LATTICE LAW: the excise fill is now stock-SHAPED water, not just stock-vocabulary water
- `flat_patch` ear-clipped the whole footprint: lawful geometry, synthetic water shape. Stock sea4 is
  a strict 4u lattice (tri area max 10.5u², edge max 7u); the crescent's fill minted **615u² /
  71.5u-edge** triangles, and the wave-animated sheet rendered them in-game as a faceted "iceberg"
  with one tile quadrant smeared across ~18 tiles. New `meshedit.lattice_patch`: full 4u tiles as
  stock builds them (per-tile quadrant, mixed diagonals), margins clipped per cell so no triangle
  spans a tile. Final fill: 308 tris, max 8.02u² / 5.66u, uv statistics inside the tiling gate's
  stock bands.
- Three latent defects fixed on the way, each with a both-sides test: the modulo-wrap UV
  (`(x/4)%1` collapses a lattice-aligned tile onto one texel — inherited from `flat_patch`'s
  formula), a zero-width clip spur jamming the ear-clipper, and **excise being FAIL-OPEN on a
  skipped ring** (tweaks handed back with the assembly dropped and nothing filled — now refuses).
  Boundary crossings snap onto the sheet's own exact-float vertices (DENSIFY FIRST; round to key,
  emit the float).

### Added — excise v3: THE STRUCTURE NOTCH — a dropped mass's baked-structure footprint closes over
- The world sheet is CUT under baked structures the way sea4 is cut under land, and it welds to the
  structure's y=0 base verts. `TR.PARTS` never collects `object`, so an excised mass owning a
  structure (measured: the crescent's harbor at block `(14,2)` — its 5 "interior" waterline verts
  are the structure's entire base, byte-exact) refused as an unweldable sheet hole. Since THE
  OBJECT ANCHOR means no carry ever ships the structure, `excise_plan` now deletes the ring's whole
  off-frame detour around a structure base and fills straight across — sea4 where the harbor stood.
- **Fail-closed three ways**: a run with no waterline vert is never touched (an ordinary crop
  profile corner), a waterline vert not byte-exact in the rect's own object base still refuses with
  the v1 reason, and a structure-free rect skips the pass. Swept every 2x2/3x2/4x3 rect on disc 1:
  exactly one rect ever reaches the exactness gate and fails it, and it is this one.
- Unlocks the crescent — `(14,1)+4x2`, 8624u², 78% walkable, terrain 1386: the largest carry in the
  palette, `gates CLEAN`.

### Fixed — THE GHOST TONGUE: the island-tongue rule is judged on land that survives the tweaks
- `transplant_region` judged the tongue on **pre-tweak** land, so an excised mass touching a border
  opened that border's window and the strips carried the mass's own continuation — the ghost of the
  thing just dropped — back into the carry, steering the auto-shift with it (measured on the
  crescent: land-fit FAIL + 26 introduced census misses + `object-anchor moved=True`, all cleared).
  The probe is read-only over `DropTris` keys (`apply()` mutates its scope-gate counter). The
  isthmus's own redeploy was failing the same way and now carries exactly its published 578.

### Added — `world-rim-retile`: terminate a carried island's cropped shallow ring
- Carrying a coastal island standalone crops the neighbour blocks that hosted its sea5 transition
  rings, so its shallow band ends against open ocean with no transition — a hard `sea3|deep` seam
  along a straight block-frame line. The wang-carry gate has always flagged this and named the
  remedy, while pointing at a study script hardcoded to one island. **That remedy is now a verb.**
- **The replacement tiles are HARVESTED byte-exact from the donor's own sea5 terminations.** A
  deep-set with no verbatim donor tile **refuses** rather than being synthesized — two authored-uv
  attempts reached playtests first (a checkerboard, then stretched coast tiles) and both passed
  every geometry gate, because geometry was never what was wrong.
- **The edit is a pure repartition, gated**: each quad keeps its exact verts, normals and topo, so
  the `(verts, topo)` multiset is identical before and after and walk/boat legality is preserved by
  construction. It also **iterates to a fixed point** — retiling changes the shade map the next pass
  reads, so one pass does not converge.
- Reports the two classes separately, because only one is the defect: `under` (a tile facing deep
  with no transition there — the hard seam) and `over` (a transition facing shallow — a gradient
  where none is needed). In-game proven on the Path D isthmus: **under 3 → 0**.

### Fixed — three fail-closed gaps in `--ground`
- **A `beach1` triangle that was neither foam nor water shipped silently.** The branch returned
  any non-foam triangle verbatim with no counter and no refusal, so water and a class nobody has
  measured were indistinguishable — while the *same* class in `terrain` refused. Water now passes
  verbatim and is counted (`beach1_water`); anything else refuses. Census of every `beach1`
  topograph in disc 1 is `{30: 443, 34: 280, 53: 4, 55: 10}` — foam and water only — so the new
  refusal cannot fire on stock data and costs no shipped donor.
- **Snow's shore sand (topo 33) made a block read as BEACHLESS.** `SAND_BANDS` covers grass(31)
  and desert(32) only, so the third member of the family fell through: the source family was then
  guessed from the mains and the sand triangles refused later as anonymous "unclassified". It now
  refuses **by name**, saying which class is missing and how to measure it. Attested on disc 1 as
  42 triangles across 5 blocks, all snow-mains.
- **The recover budget counted refusals that could never recover.** Recover *cells* are chosen by
  source-family refusals, but the budget summed **every** refusal in those cells, including foreign
  classes the recover path never takes — making `expected["recovered"]` unreachable, so the gate
  could only fail. Donor `(4,12)` budgeted 8 against 5 reachable triangles; now 5.

### Fixed — `--excise` no longer cracks a fill at a block border
- **The two large laddered rects now build clean.** The sinuous island `(3,11)+2x4` and
  Daguerreo `(5,15)+3x2` were being refused by the weld audit with one and four near-miss
  vertex pairs; both now pass every gate, with the placement census unchanged at
  `miss=0 inherited=0 introduced=0`.
- **The cause was the fill's own triangulation, not a divergence from the sheet.** Every
  offending vertex was minted by a *fill-internal* diagonal where it crossed a block border —
  the fill's ring and the deep sheet's hole boundary agreed bit-for-bit. Ear-clipping took the
  first valid ear, and since a collinear vertex can never *be* an ear, a run of them survived
  until it could only be triangulated against a distant vertex, fanning into slivers whose
  border crossings landed 0.02–0.04u apart.
- **`meshedit.earclip` takes a `quality=` selection** (best-shaped ear rather than first valid);
  `flat_patch` opts in. Same ring, same triangle count, bit-identical covered area — only the
  diagonals move. Default stays off, so every other caller's triangulation is untouched.

### Fixed — a donor without a beach was assumed to be grass
- **`--ground` mis-read the source family of any beachless landmass.** The family was detected
  from the sand band alone, falling back to `"grass"` when there was none — so a desert island
  with no beach was retiled *from grass*, matched nothing, and refused with a bare `mains=0`
  and a handful of cryptic "unclassified" triangles. The family is now read from the ground
  **mains** when there is no sand band; where a sand band exists it stays authoritative, so no
  beach donor's behaviour changes.
- **`--ground <the donor's own family>` now correctly reports "already <family>"** instead of
  claiming the donor was grass.
- **The refusal now names the real limit.** Retiling only supports a **grass source**: the
  translation census measured `grass -> X` and nothing else, so a desert or snow source
  reclassifies nothing whatever the target. `--ground` says exactly that, and points at
  carrying the donor verbatim or choosing a grass-family donor, rather than leaving you to
  infer it from a zero count.

### Changed — the cliff morphs work on a MULTI-BLOCK carry
- **`--cliff-bump`, `--cliff-headland`, `--cliff-bay` and `--cliff-lobes` now accept `--size`.**
  Previously any `--size` refused every morph outright ("single-cell v1"), so a multi-block
  landmass was frozen verbatim the moment it landed — and on a synthetic world there is no
  second chance, because in-place morphing reads the stock install and only discs 1 and 4
  exist. You can now reshape a coast that runs across a block line.
- **A window may cross an interior border.** The morph window reads every cell of the rect and
  frames against the *region's* outer boundary, so an interior block line is no longer treated
  as the edge of the world. Adjacent stock blocks weld exactly there, so the outline chains
  across with no tolerance.
- **Single-cell behaviour is byte-identical** — verified by signature-hashing all four verbs
  against the previous implementation.
- **The beach verbs are still single-cell** and are now refused *by name* under `--size`
  (`--beach-bump`, `--beach-slide`, `--beach-mint`, …) rather than silently truncated.
- A sea-zip crash (`list.index(x): x not in list`) is now a diagnosis: it means that stretch
  of waterline fronts the shallow ladder rather than deep sea, which the zip does not rebuild.

### Added — `world-transplant --excise`: carry an island whose NEIGHBOUR sits in the way
- **A multi-block carry is normally refused because of a mass you did not want anyway.** The
  `land-fit` gate rejects any donor rect where land runs to the frame, since carrying it ships a
  landmass cropped to a ruler-straight 64u slice ending in mid-air. Measured over disc 1, the
  disqualifier is almost never the island you are after — it is a *neighbouring* mass clipping one
  corner. `--excise` drops that neighbour and re-zips deep ocean over its footprint.
- **The waisted island at donor `(6,6)+2x2`** — the one object in FF9 that reads as an isthmus —
  goes from `land-fit FAIL` to all gates clean this way.
- **The fill is exact by construction, not by tolerance.** The dropped assembly's own boundary IS
  the hole, and every waterline vertex on it is already a vertex of the deep sheet, so the patch
  reuses them verbatim and introduces no new boundary vertex.
- **It refuses, with the reason, when it cannot be exact.** If the crossing mass owns a
  shallow-water ladder of its own, the vacated region does not abut deep sea all the way round;
  excise says so up front rather than handing back a patch that fails a later gate.
- New pure-geometry primitives in `world/meshedit.py`: `vertex_components`, `boundary_cycles`,
  `flat_patch`.
### Added — several windows at once, text-synchronized beats, and coloured text
- **Multi-window cutscene steps** `open` / `close` / `wait_window` / `raise` on both scene flavors
  (narration and a cast). `say` opens one window and blocks; splitting that is how stock builds unison
  speech, staged countdown captions and a hint held under rolling dialogue — none of which the kit
  could express. An async window is yours to close, and the build refuses a scene that leaks one.
- **Text-synchronized signals** — `signal = "+" | n` and `hold` on any line, plus `{ set_signal = n }`
  and `{ wait_signal = n, timeout = 250 }` steps. A tag inside a line fires when that text appears on
  screen, so a script can block until a line has finished typing. **The wait is always guarded and
  there is no unguarded form to author**: stock puts a 250-frame countdown beside every one of these
  waits (117 of its 319 signal reads), because text is not a guaranteed event and an unguarded spin
  hangs the field.
- **Coloured text** via `{name}…{/}` / `{item}…{/}` / `{amount}…{/}` (plus the six colour names stock
  ships) on every authored line, including choice rows. Colour in FF9 is semantic: it marks the parts
  of a line that came from the save rather than the script. Emits the game's exact
  `[CODE][HSHD]…[C8C8C8][HSHD]` pair; unbalanced markup is linted, and a line without markup is
  byte-identical to before.

### Fixed
- **The completion dashboard's two STRING rows never resolved, and its pages drew rows that can never
  hold a value.** T.Hunter rank and Hunt winner render a `[TBLE]` row, and with no general `[TBLE]`
  emitter the shipped bench substituted each tag with that table's *widest literal row* — so the rank
  was frozen at `H` and the winner at a fixed name on every save, while the `.eb` dutifully published
  the correct index into a slot nothing read (the computation was never wrong: 215 pts → index 1 →
  `G`, matching the in-game debug menu). Both now carry a real `[TEXT=<bank>,slot]` tag through the new
  `[[text_table]]` lane. Separately, a page used to carry a line for **all 48** catalog rows and print
  `--` (offline only) or `n/a` (not tracked anywhere) where no value could exist — a distinction that
  is invisible to a player, so Party read as 9 broken rows out of 11 and Combat & Meta as 8 of 11. A
  page now renders only the 30 rows with a live read; the other 18 keep their declared reason and stay
  in the catalog, `journal rows` and `journal report`. The placement audit grew a second arm to match
  ("on exactly one page **or** declared unrenderable", no third state), so a working row still cannot
  vanish silently — and a row whose `.eb` read exists but whose counter the game never moves
  (`meta.step_count`) is refused from a page rather than printing a permanent `0`.
- **A turbo-dialog session silently ate every readout window** — FF9's dialogue skip
  (`Memoria.ini [Control] TurboDialog`, on by default; latched with **F9**, or held as
  RightBumper/Shift + Confirm) synthesizes a confirm *every frame with no player input*, and the
  engine delivers it to every open window, closing each one the instant its text finishes showing.
  The window opens, the text appears, and it immediately plays its closing animation and unwinds the
  whole handler — indistinguishable from a script bug, and invisible in the emitted bytes (it cost
  four rounds on a dashboard bench). A choice menu is immune already, so the *selector* survives and
  only the pages die, which points the blame in exactly the wrong direction. Windows that render a
  live value (`[NUMB=]`/`[TEXT=]`/`[ITEM=]`) now emit `[NTUR]` automatically — the one inhibitor that
  blocks the synthesized press while leaving the player's own Confirm working. New **`no_turbo`** key
  overrides it either way on any dialogue-bearing block; `lint` refuses `no_turbo = false` on a
  readout. Narrative dialogue stays skippable, like the base game's.
- **A confirm press dismisses every open window, not the topmost one** — so an async window that must
  survive a line of dialogue needs `hold = true`, or the press that advances the dialogue closes it
  too. Now refused at build time (this cost a playtest), along with the mirror deadlock of holding a
  window a `wait_window` is waiting on.
- **A space after an inline button glyph never renders** — the engine discards every one of them, in
  both the measuring and drawing passes. Now linted, pointing at stock's own `[DBTN=CROSS]: Confirm`
  legend form.
- **Button glyphs measured as zero width** when wrapping, so any `[DBTN]`-bearing line was
  under-measured.

### Fixed — `[[npc]] face` was documented but never wired; every authored NPC shipped facing south
- **`face = <0..255>` on an `[[npc]]` now sets which way it stands** (0=south/toward the camera,
  64=west, 128=north, 192=east — the same compass `[player]`, chest and prop `face` already used).
  It was documented in `FORMAT.md`, drawn by `tools/field_layout_probe.py`, and named in the layout
  skill, but the build never read it: `lint` reported it as an unknown key and the value was dropped,
  so a room laid out with NPCs turned to each other shipped with all of them facing the camera.
- **No new opcodes.** The facing rides the object's own `SetVar D9(6)` const, which the real-NPC Init's
  `TurnInstant(D9(6))` already consumed right after `CreateObject` — so the NPC is turned on frame 0
  (no spawn-facing flash) and `face = 0` is byte-identical to every previous build. Wired on both the
  synthesized-field and verbatim-fork paths; an out-of-range value is a `lint` error instead of a
  silent mask. Head-tracking is unchanged and separate: most rigs still turn their *head* toward the
  player, while the body keeps this facing.

### Changed — cutscene `turn` steps now animate (the stock look) instead of snapping
- **A `turn` beat rotates the actor with its turn animation** (`TimedTurn`/`TimedTurnEx` at the
  engine's default speed) instead of instantly snapping its facing (`TurnInstant`), in both the
  single-actor cutscene and the multi-actor conductor — matching how real FF9 cutscenes turn
  (in-game verified: solo quarter/half turns, a parallel two-actor turn, and player turns, with
  control returned cleanly). The instant snap was a hang guard from the era when kit NPCs were
  player clones without reliable turn clips; every NPC the kit builds now ships real left/right
  turn clips, so the guard only cost the look.
- **The softlock rule is unchanged:** the turn is paced by a fixed ~24-frame hold (the anim-hold
  idiom), never a blocking `WaitTurn`/`WaitTurnEx`. A parallel (`with_prev`) turn fires without an
  inline hold — its hold folds into the group's one join `Wait`, so the fan stays simultaneous.
  Init/spawn facing is untouched: `TurnInstant` after `CreateObject` **is** the byte-faithful
  stock shape there.

### Added — `ff9mapkit lint` now catches misspelled keys the build silently ignores
- **A typo'd key in a `field.toml` was never an error — it was silently ignored**, which is the whole
  bug class: `dialouge` on an NPC just means no dialogue, with no message anywhere. `lint` now reports
  every key the build never reads, with a did-you-mean (`entrace` → `entrance`) — and it knows the
  difference between a misspelling and a key that is real *somewhere else* (`zone` on an `[[npc]]`
  names the sections it does belong to).
- **The key set is harvested from what the build actually reads, not from example files.** A whitelist
  scraped from authored TOMLs is usage, not a schema — any valid-but-unused key would false-positive.
  Instead, the pipeline runs over the bundled examples with every dict access recorded, and the schema
  is what the consumers *ask about* (`_regen_fieldschema.py` → `_fieldschema.py`). A section whose
  consumers never ran end-to-end offline is recorded but **not enforced** — no confident guesses.
  Every authored example in the repo lints clean against it.

### Added — `ff9mapkit fetch-assets`: a fresh clone can rebuild the bundled example
- **New verb `fetch-assets <campaign.toml>`** re-materializes a campaign's gitignored, SE-derived
  member sidecars (`camera.bgx` / `walkmesh.bgi` / a native member's `scene.bgs.bytes` + `atlas.png` +
  `mapconfig.bytes` / carried ladder-climb and object bins) from your **own** install — the authored
  tomls are never touched. It runs the same fork writers `add-field --source` uses, into a scratch
  dir, and copies over only what a member is missing (`--force` re-extracts everything). This replaces
  the manual dance the stolen-ember manifest used to document (delete the member dir, re-run
  `add-field`, restore the toml from git). The provenance gate is unchanged: no Square Enix bytes are
  shipped or committed — you supply them from the game you own.
- **`extract-templates` now also runs it for `examples/stolen-ember`** when invoked from a repo
  checkout (installed wheels ship no `examples/`, so they are unaffected), so one command makes a
  fresh clone fully buildable *and* its test suite runnable. Best-effort: an example fetch failure
  warns and points at `fetch-assets` instead of failing the template extraction.
- The suite's stolen-ember build test previously **failed** on a checkout whose sidecars were never
  materialized (they are gitignored, and no documented command produced them). It now skips loudly,
  naming the missing files and the exact `fetch-assets` command.

### Added — `eb-src` / `eb-asm`: byte-exact `.ebs` source for every field event script
- **`ff9mapkit eb-src <field|path>` decompiles a complete field `.eb` to readable,
  re-assemblable `.ebs` source, and `ff9mapkit eb-asm` compiles it back — byte-exact.** Function
  bodies use the proven labeled command-assembler form (symbolic `L<n>` jump/switch targets,
  pretty expressions); the derivable envelope (entry table offs/sizes, func tables, empty-slot
  offsets) is computed from grammar, while the 124-byte per-language name block is preserved as
  verbatim hex. `eb-src` self-verifies: it reassembles its own output and refuses to emit
  source that doesn't reproduce the input.
- **Kit-built and kit-edited fields round-trip too**, not just stock: explicit `off=` overrides
  (stale empty-slot parked offs, out-of-order physical layouts), a per-entry `raw=` escape
  hatch (func tables the structured form can't express), and `.gap` records (the
  blank-template lineage keeps live Main_Loop code OUTSIDE any entry's declared span) — all
  133 currently deployed custom `.eb` files verify byte-exact.
- **`ff9mapkit eb-src --verify-all` is the standing gate — and it covers the WHOLE event
  corpus:** every field, battle, and world event binary in your install, all 7 languages —
  **9753 binaries** (field 5726 + battle 3934 + world 93), reported per group. Two jp-only
  world binaries carry noise in unused argFlag bits; an entry-level encode-verify ships those
  entries as verbatim `raw=` rather than silently normalizing them. The gate refuses to pass green on a partial corpus,
  and every bad input (corrupt file, hand-source syntax error) is a clean one-line error, never
  a traceback. An expression operand on an opcode that carries no argFlag byte is now a hard
  assembler error (it used to encode silently different instructions).
- Grounded by a corpus census (`studies/eb-roundtrip/FINDINGS.md`) that also corrected a
  long-standing assumption: event bytecode is NOT language-identical (only 238/818 fields are;
  dialogue-window operands, text-pacing waits, and voice sound ids differ per language, and 94
  fields differ in length) — so `.ebs` source is per (field, language).
- **The source is annotated.** `eb-src` output carries trailing `#` comments from the kit's own
  offline semantic layers: what each entry is (`# NPC (Vivi), talkable`), what each routine does
  (`# Talk handler — says 8 lines · 2 warps`), and per-instruction joins — `Field(355)  # ->
  Dali/Pub`, `AddItem(236, 1)  # Potion`, dialogue previews from the field's own `.mes`, battle
  scene names, story-flag band phrases (`# flag 8511 (stock Mognet lock band)`). Comments are
  presentation only — `eb-asm` strips every `#`, and the self-verify reassembles the commented
  text and still demands byte equality. `--plain` turns them off.
- **`eb-asm --against <donor.eb>` edits THROUGH the source without rebuilding the file.** It
  assembles each function and splices only the ones whose bytes actually changed into the donor's
  own bytes, so every untouched byte — header, name block, other functions, `.gap` overhang code,
  `raw=` entries — is the donor's, and an edit to one function cannot perturb another region even
  in principle. Changing the Ice Cavern chest's `AddItem` operand in the source moves **1 byte of
  9268**, with the entry table bit-identical; the CLI reports `1 function(s) spliced, 90 untouched`.
  It refuses ANY structural difference from the donor by name (a `.func` added/removed/re-tagged, a
  changed `type=`/`loc=`/`flags=`/`off=`, an edited `raw=` blob or `.gap`) and points at plain
  `eb-asm`. Three self-verifies guard it: the envelope match, no new `lint-eb` errors, and — the
  keystone — the splice must agree byte-for-byte with the full reassembly of the same text, so two
  independent paths have to reach one answer. Composes with `--verify-against`.

### Added — the Cutscene DOC TAB: scene rail, step ladder, stage, beat storyboard
- The Author rail gains a dedicated **Cutscene** tab — the doc-tab treatment the Behavior tab
  proved, applied to `[[cutscene]]`: a scene rail (every scene in the field, its gates and cast at
  a glance), THE ACCORDION step ladder (the one window — playtest feedback replaced the earlier
  windowed ladder), a stage view drawing routes over the field's own art, and a beat storyboard
  pairing text beats with the windows they open. The tab is the one WRITE surface (THE FLIP: the
  tree node is now a summary that links here); editing is a toggle with an SVG pencil, and the
  Qt-free model layer (`workspace/cutscenescan.py`) carries projections, paintable verdicts and
  ops so the whole surface tests without a display. Seven pinned `cutscene:*` snapshot surfaces
  joined the docsite harvest. ⚠ Shipped after real GUI playtest rounds, but no cutscene authored
  end-to-end THROUGH the tab has been confirmed in-game yet — the compiler beneath it is proven;
  check the written TOML when in doubt.

### Fixed — the Cutscene tab: a `[[cutscene]]` field no longer freezes the editor, and dialogue stops eating itself
- **Opening the Cutscene tab on a field with `[[cutscene]]` scenes used to kill the session.** After
  that, every tree click, undo, redo, refresh, Check and Save All did nothing — silently, because the
  app launches from a `.pyw` and the traceback had nowhere to go, so it just looked frozen. Both
  shipped `stolen-ember` examples did it, and so did `ff9mapkit edit`, which crashed outright on the
  same files. One helper (`editor.forms.single_block`) now answers "which scene does this form edit?"
  for every path in both editors instead of three of them disagreeing about it.
- **Writing two lines of dialogue in a row kept only the last one.** *Add / Update* guessed which one
  you meant from the step's TYPE, so a second `say` overwrote the first — three lines in, one out, no
  warning, and no way to clear the selection with the mouse. It is now **Add step** (always inserts,
  after the selected row, so you can author into the middle) and **Update selected** (always rewrites
  the selected step). Changing a step's type in place works for the same reason: it used to leave the
  original alone and drop a stray step at the end. **Duplicate** joins Remove/Up/Down.
- **The Inspector was blind to a multi-scene field** — it bailed on the whole dispatch, so no step was
  ever checked and the health badge read 0 problems on a broken scene. It also still looked for the
  singular `actor` key that the cast redesign replaced with `actors`, so it called every cast scene
  "narration". It now summarizes every scene, names the cast, and prefixes each warning with the scene
  it came from. Walk-stall warnings from the build do the same (`[cutscene] #1 step 3: …`).

### Added — the Cutscene tab tells you before the game does
- **"Check the staging"** walks every actor's route against the saved walkmesh and reports the legs
  that would **stall** — the in-game symptom is a scene that locks up with the actor pressed into a
  wall. The kit could already predict this exactly; nothing in the GUI could reach it, so it only ever
  fired from `ff9mapkit lint`. Runs off the UI thread. (Mesh from the *saved* file, steps from what is
  open — editing steps never moves the mesh.)
- **"Runs with the previous beat"** — a checkbox for parallel choreography (two actors moving at
  once). The compiler has always supported it and the step list has always *displayed* `[with prev]`;
  there was simply nothing anywhere that could write it. Enabled only where the compiler accepts one
  (walk / route / animation / turn, never the first step), from the compiler's own rule.
- **A live on-screen wrap preview under the dialogue box**, the same one the other dialogue fields
  get, using the same wrapper the build uses. FF9 never wraps text itself.
- **Step rows are numbered**, 0-based, matching how the build's own warnings address them.

### Changed — `ff9mapkit floorplan` recomposing MERGES; it no longer overwrites your room
- **A recompose now keeps everything you put in a composed room** and regenerates only what the
  composer derives from the plan. `[[npc]]`, `[[prop]]`, `[[chest]]`, `[[event]]`, `[[choice]]`,
  `[behavior]` — anything the Place tab or the Editor forms wrote — survives verbatim. So does a
  **hand-drawn door** and an **extra painted `[[layers]]` row**, which live inside composer-owned
  tables: the composer's own rows are identified (`door_to_*`, `art/back.png` + `art/floor.png`) and
  replaced, and everything else in those tables is left alone. Deleting a door from the plan still
  deletes its gateway — which is why those rows are found by prefix and not merged by name.
- **Your painted art survives too.** Each compose records the sha256 of the two placeholder PNGs it
  wrote; next time, a file that still matches is the composer's and gets repainted, and one that does
  not is yours and is put back. If the reshape moved the floor under a painting, it says so and points
  at `ff9mapkit paint-template` rather than quietly leaving a mismatched backdrop.
- **A reshape that strands your content names it.** An NPC now outside the new outline, inside the
  80u wall clamp, or under a door the recompose moved on top of it is reported per room — all three
  are silent in-game (an off-mesh NPC still renders, standing in the air). It warns; it never deletes.
- `[camera]`, `[player]`, `[field]`, `[walkmesh]`, `[encounter]` and `[savepoint]` are still
  regenerated whole — a per-key merge would leave a stale `range`/`scroll` alive under a room that
  stopped scrolling — and a recompose now *reports* each one whose on-disk value it replaced instead
  of reverting it silently.
- **A composed door the plan no longer wires is named when it goes** — which also covers the one way
  a hand-drawn gateway can vanish: naming it `door_to_…` puts it in the composer's own namespace.
- `--force` keeps its meaning and is no longer the normal path: it regenerates every room from
  scratch, discarding all of the above. The one surviving refusal is a room whose `field.toml` will
  not parse — there is nothing to merge into — and it fires before a single byte is written.

### Fixed — the Floorplan tab's Compose was silently renumbering deployed dungeons
- **The tab stamped its in-memory plan over `floorplan.json` a moment before the verb read it**, and
  a plan drawn in the tab is `{name, poly}` — so the pinned room **`id`** was destroyed on every
  recompose. A dungeon you had already deployed came back on the next free id block, invalidating
  every `deploy_field.py --id N` you wrote down, every external gateway aimed at those rooms, and
  the New Game wiring. The pin has existed since the composer shipped; it never worked from the GUI.
  The tab's write now merges rather than stamps, and the session absorbs what the verb recorded.
- **A `[[sps]] pos` is `[x, y, z]`**, so the new recompose gate read its height as its depth; and
  `[[gauge]]`/`[[numeric_input]]` positions are screen pixels, which it judged as world coordinates
  and reported off-mesh forever. Both fixed, per table.
- **Off the mesh is not automatically wrong.** A normal FF9 NPC stands against the back wall, just
  past the floor edge (the in-game-verified hut oracle has Vivi ~100u out), so the gate now uses the
  same `2 × 96u` talk reach `build`'s own placement lint uses instead of refusing any overhang.

### Fixed — the traversal guard rejected the documented central-cache camera reference
- **`build`/`lint` on a toml referencing the workspace extract cache crashed validate with
  `PathTraversalError`.** The asset-ref confinement trusted only the toml's own directory, but
  `extract-field` / `gen-hub --extract-camera` — and the bundled `continent-v1` waystation example —
  reference ONE central `.ff9mapkit-cache/fields/<id>/camera.bgx` by design. `FieldProject.path()` now
  trusts the cache's `fields/` subtree as a second root. The security model is unchanged: the cache's
  *location* comes from the environment/install, never from the toml, so an untrusted `field.toml`
  still can't point the build at arbitrary files — and the cache's deploy backups stay off-limits.
- **An unpopulated cache is now a clean `[camera] borrow scene not found` finding**, not a
  mid-validate crash — `lint` on a fresh clone points at the `extract-field` command instead of a
  traceback.

### Added — see an animation before you attach it (Workspace)
- **The Models tab plays a model's clips.** The comma blob of action names is a clip LIST (the five
  movement slots first, then the model's own gestures, cross-form rows marked "other form"); picking a
  row renders that clip and plays it in the preview box — play/pause, a frame scrubber, and an honest
  counter (`f 9/16 · 30fps`, and `preview 15fps` when a long clip is strided). Frames render in the
  background and the loop EXTENDS as they land, so a clip starts playing before it finishes filling;
  Reset puts the still back. Frames are disk-cached per `(model, clip, frame)` under `anim_frames/`,
  bounded at 60 rendered frames per clip (~2.7 MB). Bundled clips only for now — a minted or loose
  `.anim` says so instead of pretending. Plus one "Copy anims= snippet" button.
- **Pickers, so nobody hand-hunts a clip id again.** An `[[npc]]`'s movement clips, a `[[prop]]`'s
  `pose`, and a cutscene `animation` step all grow a **Browse…** that lists what *that block's rig* can
  actually play, previews it, and writes the value back. Scope comes from one shared model-precedence
  helper (`blockmodel.resolve_block_model` — archetype/preset → explicit `model =`, `[player]` → the
  stock avatar), the same answer the build ships, so a picker can never be scoped to a different model
  than the field uses. A gesture picker refuses cross-form clips; the movement picker shows them
  marked; the five-slot editor's blank slot means AUTO and says what auto would fill.
- **Cutscene animation NAMES now work for model actors and the player**, closing FORMAT.md's documented
  gap (a name used to require a playable preset, so every plain-model NPC had to use raw ids). A name
  resolves through the actor's own rig: own-form gestures first, then the five movement slots; a
  cross-form name is refused, listing the own-form alternatives. One alias table is shared by both
  actor kinds — `idle`/`stand`, `walk`, `run`, `turn_left`/`turn_l`/`left`, `turn_right`/`turn_r`/
  `right` — and `lint` runs the very same resolver, so a name that lints clean cannot die mid-build.
- **Lint:** minted clip keys (`60000-65535`) no longer false-positive the AnimationDB check (they
  register at launch via DictionaryPatch), and an `[[npc]] anims` id that is not one of the resolved
  model's own clips now warns — a foreign rig's clip binds by bone name and can pose the model wrong.

### Changed — `[[prop]] pose` resolves the model's OWN FORM first
- A held pose is a one-shot, and a different form code is a different **skeleton**: playing another
  form's clip twists the model in-game. `pose = "<name>"` now resolves through the model's own-form
  gestures before the any-form join. A name only the cross-form join can answer **still builds**
  (backward compat) but emits a lint warning naming the trap and the own-form alternatives.
- **This can change the resolved clip id** for a `[[prop]]`/held model whose form is not `F0` and whose
  pose name exists in more than one form — that is the fix (the old id was the twisted pose). Numeric
  poses, and anything on an `F0` rig, are unchanged.
### Added — summon-reskin: the `so` record's SECOND ARRAY, disclosed
- `so_record` now returns the `P × {u16, u16}` block at `+arrayB` that it used to walk past and
  discard by name (`second`), and `Binding` carries it as `second_pairs`. Nothing interprets it:
  the read is inside a record the reader already accepted (`arrayB == 8 + 4P` is the acceptance
  test), and the `P == 0` invariant is untouched.
- **Why it is disclosed and not modelled.** One stock log-only cast of ef038, read through the U1
  s77 instrument (per-mesh min/max of the primitives' own `u,v` bytes), **measured that array as a
  per-slot texel displacement — pair position 0 onto `u`, pair position 1 onto `v`, +128 texels
  each, one 8bpp column (640 → 704) — on ONE container, at 0.97.** The displacement is baked into
  the submitted primitive and absent from the container's stored UV pool, so every span the kit
  holds is the *undisplaced* coordinate. Five riders stay open and all five are carried verbatim in
  a quotable constant (`depth_attribution.U_DISPLACEMENT_CAVEAT`): generalisation beyond that one
  container; the *operation* (only the values 0 and 128 appear there, so "add 128" and "toggle the
  top bit" are the same function on every observation); depth (every population read was 8bpp);
  wrap-vs-clamp at the byte boundary; and that per-slot is established only where slot equals
  record, so `ORDER_UNMEASURED` is untouched. **Adopting** the displacement into the derivation is
  now an owner decision rather than a blocked one — the instrument that gated it has been built,
  deployed, cast and read.
- `CellHazards.second_array` names, per reader, the non-zero pair and both candidate effective
  columns — `swapped_*` is the measured reading, `original_*` is retained as the retired one so the
  disclosure stays auditable; both are informational, and empty wherever the caller did not consult
  a W6b-2+ channel.
  One new refusal class, `second-array-mover`, is **appended alongside** (the `spill-vs-own-page`
  precedent, never displacing the refusal an author would otherwise be shown) on a cell **all** of
  whose readers carry a non-zero pair: the conservative, labelling-independent predicate.
  `export-art`'s manifest and scaffold print the disclosure before the paint, and a build gate
  refuses an enabled row on such a cell until it says
  `acknowledge_second_array_displacement = true` — a literal boolean, and the one acknowledgement
  in this lane that pairs with **no** `expect_bpp`, because it admits a question about READERSHIP
  and there is no derived number to check it against.
- **The emission set does not move**: same pages, same names, same depths, same bytes. The class
  is in neither `_UNADDRESSABLE` nor `_EXPORT_BLOCKING` (addressability delta 0, export delta 0),
  it adds no `hazards.names` slug and no `DEPTH_SOURCES` token, no published constant moves, and
  under the census channel set it is not stated at all.
- Measured over the 372-container corpus and re-derivation-pinned: **52 cells in 29 containers**
  fire, **47 of them fully open today** (`export-art` hands them back as licensed paintable pages
  with no other refusal). The predicate is labelling-independent *by construction* — it never asks
  which halfword moves which axis and never applies a displacement — which is why the s77 read moved
  none of those three numbers. It is a strict superset of the two earlier lost-cell lists (16 / 19,
  union 35) and contains both completely; since the read, both of those lists are known to be
  **u-only** models, and re-rolling the measured two-axis arithmetic over the same corpus reproduces
  this firing set exactly. `ef038 cell.s0.x640_y256` — 20 movers and seven zero-pair controls — is
  deliberately NOT in it, and a cell read only through a multi-part record cannot be tested at all,
  because pairing an array entry to a binding slot is the order this kit does not claim.

### Changed — summon-reskin: the second array is **ADOPTED** (the effective cover)
- **The kit now models the displacement it used to only disclose**, and this is the first rung in
  that lane that deliberately changes behaviour. Three more log-only casts closed the two riders the
  disclosure rode on: the mechanism GENERALISED (ef227 — key isolated, tri ratio 1.00, control gate
  PASS — and ef446, control gate PASS, with ef038 reproducing in the same log), and the OPERATION was
  settled by a decisive value test on ef227 (raw pool `{0, 25, 55, 85, 111}`, observed extremes
  `{16, 41, 101, 127}` = pool + 16; OR would read 25/85, XOR 9/69, and a FLAG reading predicts a
  disjoint range). **The model is `linear-add-v1`: effective = stored + halfword, per axis,
  independently — pair position 0 onto `u` (texels, converted at the page's own depth), position 1
  onto `v` (VRAM lines, depth-free).**
- **One named seam, one law, both enforced at the call site.** `sampled_halfword` / `effective_cell`
  are the only arithmetic; `assert_intra_page` re-checks THE INTRA-PAGE LAW on every displaced
  binding and fails CLOSED. A tpage is cell-aligned and stored `u,v` are bytes, so a displaced read
  never leaves its own page — measured 340/340 — which is what makes linear-vs-mod-256-wrap
  degenerate, an arriving reader's depth non-extrapolated, and an off-VRAM read impossible.
  ⚠ **And the call site is `effective_cell_readers`, not `bound_models`** — the law is spent where a
  caller has ASKED for the effective join, so only a scope that named `so-displaced` can fail on it.
  Asserting inside the rasteriser (which every scope walks) gave a law-breaking container a way to
  refuse under `CENSUS_CHANNELS` and `LICENSED_CHANNELS` as well, two frozen surfaces that never read
  `effective_cover` at all — which made "the frozen surfaces are unmoved" a fact about the stock 372
  (where the law holds 340/340 and the assertion never fires) instead of a property of the code.
  Demonstrated by inflating one incumbent pair on ef038 (record `0x29dbc`, arrayB `@0x29dc8`,
  `du` 128 → 250): before, all three scopes raised; after, only `EDIT_CHANNELS` does, and all four
  measured surfaces (census / licensed / edit / edit-with-ack) are byte-identical across the fix.
- **Two covers, named, never merged.** `BoundModel.cover` / `cell_readers` keep their meaning forever
  (they are what the writer side, the census freeze and the audit trail are written about);
  `BoundModel.effective_cover` / `effective_cell_readers` answer READERSHIP. They are the **same
  object** wherever nothing is displaced (189 of 340 readers), so the undisplaced path is untouched
  by construction. `columns`/`spills` stay BOUND; `effective_columns`/`effective_spills` are what THE
  NAME-EVERY-COLUMN obligation is now taken on (58 bound → 60 effective).
- **THE DISPLACED CELL NOW NAMES ITS DESTINATION.** `displaced-readerless` (**45 cells / 26
  containers**, 41 of them carrying no other export-blocking refusal) and
  `displaced-readership-substituted` (**7 cells / 10 page names**, where a *disjoint foreign* set
  arrives instead, 4 of them at another depth) now REFUSE by name, in both `_UNADDRESSABLE` and
  `_EXPORT_BLOCKING`. ⚠ The
  number is **45, not the impact scoping's 16**: that list modelled `u` alone, and v-only
  displacement is the largest mover class in the corpus (68 of 151). Both are lifted by the
  **existing** `acknowledge_second_array_displacement`, the same key those rows already needed in
  order to build — so no row that built yesterday needs a new word today; what moves is that the
  refusal now arrives at EXPORT time and NAMES where the readers went.
- **⚠ THE ACKNOWLEDGEMENT LIFTS THE REFUSAL, NOT THE GUARANTEE, and the ledger is measured rather
  than promised.** Over all **55 page names** the two lifted classes cover, with the key said (BEFORE
  = the pre-adoption package at `LICENSED_CHANNELS`, AFTER = the adopted one at `EDIT_CHANNELS` with
  the ack): **39 come back as the identical picture** (34 of them moving only `depth_source`, `so-uv`
  → `so-page` — the column's own depth at the same bit depth, which is the case the fallback was
  written for); **6 come back as a DIFFERENT picture**, and **four of those flip 4 bpp → 8 bpp** —
  ef179 `cell.id9.s0.x768_y256`, ef227 `cell.s0.x512_y256`, ef498 `cell.id9.s0.x832_y256`, ef498
  `cell.s0.x576_y256`, i.e. *the same 16,384 bytes handed back as a different picture*, half the
  texel width through a 256-entry key instead of a 16-entry one (the other two, ef226
  `cell.s0.x512_y256` and ef424 `cell.s0.x448_y384`, keep their depth and change CLUT); and **10 come
  back with nothing at all**, falling through to `depth-unknown` (9) or `channel-g-dual-depth` (1),
  because the channel that has to speak next does not always have an answer either. The ledger is
  stated in the two class texts, in `U_DISPLACEMENT_ACK_WARNING` (printed on every build that says
  the key) and in `docs/SUMMONS.md`. An author who acks and is handed another palette — or nothing —
  was told that was possible.
- **The gain half is licensed by DEFAULT, behind no new key: 70 declared cells acquire a reader they
  do not bind, 29 of them (30 page names) refused `depth-unknown` before.** It is not a new channel —
  it is the sampling arithmetic of one the licensed path already consults, and the arriving reader
  states its depth off its own `so` record at an address inside that same record's tpage. ⚠ **And
  that is this rung's honest limit, stated as an asymmetry rather than left implicit: the loss half
  fails LOUDLY (a refusal, overridable with a stated key) and the gain half fails SILENTLY (no key,
  nothing to contradict it) — so if `linear-add-v1` does not hold on a given container, a perfect
  repaint of a gained cell is invisible in game with no error anywhere.** The scaffold now prints
  `GAINED` on every such cell and `DISPLACEMENT_DERIVATION` carries the sentence; a cast is the only
  thing that closes it. **27 of the
  30 hand back a paintable PNG** — 21 out of `export-art`'s default indexed lane and 6 (all 15 bpp)
  via `--art-lane direct15`; the remaining **3 hand back nothing in either lane**, all on ef038, all
  blocked by the pre-existing and correct `program-vram-write` refusal. ⚠ **So the headline case is
  ef407, not ef038.** Both derive identically — `cell.s0.x640_y256` goes 27 readers → 7, `x704_y256`
  gains 1 and **`x704_y384` gains 20**, the LOWER stacked cell because the `v` term puts them there —
  but `export-art --ef 38` writes none of those pictures, before this rung or after it — for two
  different reasons, which the docs now separate rather than crediting the older one for both: ef038
  is a program-VRAM writer, so three of its four column-640/704 pages carry `program-vram-write`,
  while the fourth (`cell.s0.x640_y384`) is withdrawn by this rung's own `displaced-readerless`.
  ef407 carries no such refusal and
  both gained pages export. *Derivable is not deliverable*, and the docs now say which is which. One
  new VETO, `displaced-vs-page-depth` (1 cell), where an arriving reader contradicts the channel-G
  page depth that was serving a readerless cell: two values is a hazard, not a vote — and no
  acknowledgement lifts it, so it is not in the 55 above.
- **A third channel set, so the delta is a diff between two NAMED sets and never a number that moved
  under a constant's old name.** `CENSUS_CHANNELS` (frozen at W6b-1) / `LICENSED_CHANNELS` (frozen at
  the W6b-3 scope) / **`EDIT_CHANNELS`** (= `LICENSED_CHANNELS + ("so-displaced",)`, the new default
  of `texel_page`, `export_art`, `build`, `scenery_texel_pages`, `scenery_lines`). Measured over all
  372 containers: **the census and W6b-3 surfaces are byte-identical before and after — 0 moved
  pages, 0 moved cells, 0 moved refusal classes, 0 moved bytes on 372/372.** ⚠ One deliberate
  exception a literal diff will show: the 55 `second-array-mover` records on the licensed surface
  carry a rewritten *reason string*, because the caveat they quote was rewritten when the mechanism
  generalised past one container. Nothing addressable moves with it, and `u1_gates` U6 pins the
  retired wording ABSENT so a silent revert fails loud. On the edit surface: pages 300 → 289, refusals
  2,499 → 2,453, exportable pages 211 → 202, exported bytes 3,457,024 → 3,309,568 (−147,456 =
  9 × 0x4000), with all 41 newly-exportable and 50 no-longer-exportable names listed by class.
  **And the 2,499 → 2,453 is nameable term by term, not just netted** (refusal RECORDS, 372/372;
  a cell can carry two classes, which is why records exceed distinct names): −55 `second-array-mover`
  and −15 `channel-g-dual-depth` (both retired by the new join), −30 `depth-unknown` and −11
  `program-vram-write` (cells that gained an attributable reader), +45 `displaced-readerless`,
  +10 `displaced-readership-substituted`, +1 `displaced-vs-page-depth`, and **+9
  `same-bytes-two-depths`** — the last because a displaced reader can move a depth conflict into the
  *other* stacked cell of its column, which is the same mechanism that resolved ef227
  `cell.s0.x576_y256` and raised it at `x576_y384`. Every other class is unmoved.
- `export-art --acknowledge-displacement` exports the loss half's refused names too (the build still
  needs the row key), so an author who overrides the derivation can get whatever channel still speaks
  for the cell — subject to the ledger two bullets up: 10 of the 55 have nothing left to speak.
  `TexelPage.readership` (`"bound"` / `"displaced"`) is a separate field, never an overload of
  `depth_source`. New re-derivation-pinned constants sit BESIDE the W6b-3 ones rather than moving
  them — `SECOND_ARRAY_MOVER_CELLS = 52` is the **VACATE** count (every reader of the cell leaves it)
  and `DISPLACED_READERLESS_CELLS = 45` is the **READERLESS** one; ⚠ they are two readings of one
  population and **not addends** (45 + 7 = 52, 41 + 6 = 47, over the same 29 containers).
- **The reach is unchanged and stated with a number.** `Binding.mover` still refuses to answer on a
  `P >= 2` record, so `ORDER_UNMEASURED` is untouched and **142 novel slots carry a pair nothing here
  models** — the effective cover is a LOWER BOUND on readership, and every string in the lane says
  *"no reader this kit can attribute samples here"*, never *"nothing reads it"*.

### Added — `world-coastnav`: vehicle-legality classes on a synthetic coast
- The Southern Ring's in-game-proven coast-nav stamp (R5d sail-through seal + R5e standoff
  belt) is a kit verb: re-derives every deployed sea override's water-triangle topograph into
  KEEL-BLOCK 56 (under high ground — the seal) / STANDOFF BELT 55 (within 3.5u of a wall) /
  BEACH 53 / CLIFF-FRONT 54, topo bits only, geometry and look byte-preserved. Two landability
  policies: `land-anywhere` (the ring's plateau isles) and `cliffs-refuse` (stock grammar —
  53 fronts beaches only, so a cliff-ringed island can be sailed to but never disembarked on).
  `--disc`/`--mirror-disc` aware; dry-run by default.
- The hour-class runtime is gone, killed twice over — measured on the same five cells as the
  hour-class baseline, results byte-identical per the gate probe:
  1. a uniform-grid triangle index under the stacked ground query (bucketed 2D AABBs, first-hit
     order preserved exactly — calibrated 0/1500 mismatches against the linear scan): ~6×;
  2. the real villain, found by profile, was not Python math at all: **97% of the remaining time
     was UnityPy re-parsing p0data bundles** — on a synthetic disc the loader's stock fallback
     rescanned every bundle per missing part (`_worldmap_env` cached only winners). The loader
     now reads a synthetic namespace's deployed overrides directly, and a no-bundle disc is
     memoized per process. Full five-cell pass: **635s → 0.8s**.
- `island.landmass` (`world-island`) stamps its own cells with the navigation classes **by
  default** after every real deploy — before the Disc-4 mirror, so parity carries the stamped
  bytes. A fresh mint no longer ships boat-permeable straddling triangles, a missing standoff
  belt, or a get-off-less coast. `--coastnav-policy {land-anywhere,cliffs-refuse}` picks the
  landability language; `--skip-coastnav` opts out (A/B work only). Re-stamping is idempotent.
- `terrain.reclaim` deliberately does NOT stamp: per the engine source a sidecar-less reclaimed
  cell resolves to the inland donor (no sea sub-meshes) and never loads `SeaBlockPrefab`, so it
  holds no water at all — miss-sealed at the cell edge by the invisible-wall rule, with no
  in-cell fringe to classify.

### Added — the read/write disc split reaches every world verb
- `world-transplant`, `world-fuse`, `world-forest`, `world-hill`, `world-mountain` and
  `world-minimap` take `--target-disc` (and, where the open-ocean probe applies,
  `--all-sea-target`), completing the split `world-terrain`/`world-reclaim`/`world-coast`/
  `world-island` shipped with: `--disc` stays the stock read disc, the overrides land in the
  target namespace (9 = a Path D synthetic world). The interior verbs move their deployed-
  island READ too, like `terrain.reshape` — before this, a carve near a synthetic island
  silently read and reshaped whatever real disc-1 override sat at those coordinates.

### Added — `ff9mapkit floorplan`: a hand-drawn multi-room plan becomes a wired dungeon
- One verb turns a `floorplan.json` (room outlines + declared doors, in one shared plan
  frame) into a buildable campaign: one FF9 field per room, gateways both ways, an
  arrival position **and facing** per side, encounters, and save-point siting. Each room
  gets its own member directory with a `field.toml`, a `walkmesh.obj` and placeholder art
  clipped to the room's real footprint, plus a `campaign.toml` and the re-editable
  sidecar. `build-all` then compiles the whole set, and each room deploys **additively**
  with `deploy_field.py --id N` (never `deploy-campaign --apply`, which replaces a whole
  mod folder wholesale).
- THE DRAWN-MESH LAW holds throughout: the human's polygon IS the walkmesh, and the
  composer only handles topology. It offers candidate shared walls; the author declares
  which are doors.
- Fifteen gates refuse a plan that cannot become a legal dungeon, and they refuse rather
  than warn — a self-intersecting outline, a room with nowhere to stand or a walkable area
  split by a too-narrow neck, overlapping rooms, a door too shallow for the player's
  centre to enter, an arrival that would strand or instantly re-warp the player, an
  arrival with no facing, a room that will not fit its own camera, two trigger zones that
  would starve each other, and an id already registered in the live game. Warnings cover
  the judgment calls (an unreachable room, a cramped floor, an arrival a step from another
  zone).
- The id pre-flight reads the live `DictionaryPatch` stack **before** minting ids, so a
  collision surfaces while you are authoring rather than at deploy time — and an
  unreadable stack reports UNKNOWN, never "clear".
- `scene.placeholder.write_placeholders` accepts `floor_tris=` and clips the checkerboard
  to the real walkable footprint. Its rectangular frame previously painted ground the
  player cannot reach (68% of one composed room), inverting the placeholder's own purpose
  as an in-game alignment check.

### Added — the Workspace **Floorplan** tab: draw the dungeon, watch the gates
- A new tab on the Author rail beside Map. Draw room outlines on a plan-view chart,
  click a shared wall to turn it into a door, press Compose. The composer runs on
  **every edit**, so its gates paint on the drawing itself — an offending room or
  door strokes in the error colour, every problem is listed in the author's own
  words, and Compose stays disabled while any error stands. Compose then opens the
  finished dungeon as a live campaign, so its graph is immediately visible on the
  Map tab.
- The chart is a chart, not a camera: one isotropic pixel↔world scale with +z up
  the screen, matching the layout probe's frame so the two instruments agree. A
  click lands on the cursor after any zoom or pan.
- Undo is per-session and covers the whole plan, so declaring a door — which
  writes both sides at once — is a single step. A half-undone door would be a
  gateway with no arrival.

### Fixed — two rooms snapped into a shared wall were refused as overlapping
- Assembling two rooms so they share a wall — the thing snapping exists to make
  possible — reported "rooms ROOM1 and ROOM2 overlap: they share floor area", with
  nothing visibly wrong and nothing the author could adjust.
- The segment test underneath treats a cross product of exactly zero as one side
  rather than as contact, so two walls meeting at a shared corner read as a
  crossing. That inclusiveness is wanted elsewhere — an outline whose wall ends on
  another of its own walls is degenerate, and it is what catches two parallel
  rooms overlapping in a band where no corner is strictly inside anything — so the
  overlap check now ignores wall pairs that meet at a shared corner, which is what
  an abutment is, instead of the shared test being weakened. Tightening that test
  was tried first and measurably broke both of the cases it protects.
- The bug is as old as the composer and could not be reached until now: corners
  aimed by hand land close enough to count as a shared wall but never on the same
  exact coordinate, so nothing ever produced the exact contact that triggers it.
- Attaching a corner to the middle of a wall is exact too: the stored coordinates
  are whole numbers and a wall is usually diagonal, so rounding could put the
  corner a fraction of a unit inside its neighbour — a real, invisible overlap.
  The rounding now always goes to the outside, where a sub-unit gap is harmless.

### Fixed — a corner two rooms share can now be grabbed, and moving it keeps them joined
- When you snapped one room's corner onto another's, the resulting stacked handles
  were picked by room order, so only the room drawn first could be grabbed — the other
  room's corner could not be selected at all.
- Coincident corners now move together. That is the point of them: they are stacked
  only because you snapped them into a shared wall, and dragging one out alone would
  tear that wall apart — leaving you to re-make it by landing the other corner within
  eight units by hand, which is the thing snapping exists to spare you. The coordinate
  chip says when a corner is welded, one Undo puts the whole group back, and dragging a
  room bodily still separates it from its neighbour.

### Fixed — the spawn-near-a-door warning fired on ordinary rooms
- The composer warns when a room's spawn sits in line with a trigger zone and close
  enough that "one step could fire it". The reach was four times the player's radius,
  and the distance it measures is fixed by the room's size — so it warned about every
  room under about 1140 units across. A first two-room dungeon with a single door and
  nothing wrong with it collected two of these.
- The reach is now the player's own diameter, which is what the message actually
  claims: inside one body-length, being displaced into the zone is possible; beyond it
  the player has to walk there deliberately. A spawn genuinely a step from a trigger is
  still caught, with a wide margin.

### Fixed — the placeholder floor did not follow a room that wasn't a rectangle
- The checkerboard a composed room ships as stand-in art is there for one reason: to
  let you see, in-game, whether the walkable area matches the art. On a freeform room
  it did the opposite. The dark base was clipped to the real footprint, but each light
  square was painted whole whenever its centre fell inside and skipped entirely
  otherwise — so squares hung off the edges and notches appeared where a square
  straddling the boundary was dropped. The floor read as a ragged chessboard rather
  than as the room's own shape, and some of the paint sat over ground the player
  cannot reach.
- On a rectangle every square is wholly in or wholly out, so this never showed and no
  test noticed. It took walking a five-sided room in-game to see it.
- The footprint is now a per-pixel stencil, so a square that straddles the edge comes
  out cut off at the edge. Measured on the dungeon that found it: 2.57% and 2.87% of
  painted pixels fell outside the walkable area; now none do.

### Added — the Place tab now works on fields you made yourself, not just forks of real ones
- Place let you click content onto a field's background art, but only if that field was
  forked from a real FF9 room. Anything you made yourself — a room composed from a
  floorplan, a new field from the toolbar, a field traced from a photo — was turned away
  with "a novel field places content in Blender or the Editor forms".
- That test was about where the field came from, not about whether it could be placed on.
  Clicking on a floor needs a camera and a walkmesh, and a field you made has both — a
  composed room's camera is in fact known more precisely than a forked one's, because the
  composer worked it out rather than reading it back from the game.
- All three now open at once: composed rooms, new-field scaffolds, and traced fields. The
  background is the field's own layers, composited; the camera and walkmesh come from the
  same resolvers the build uses, so what you click on is what ships. No game install is
  needed.
- Place still refuses a field that has never been saved, since the surface is resolved from
  the file on disk.

### Fixed — recomposing a floorplan silently destroyed anything you had added to its rooms
- Composing a dungeon writes one field file per room. Adding an NPC, a chest or an event
  to one of those rooms — which is what the Place tab and the editor forms do — and then
  recomposing the *unchanged* plan deleted it. No error, no warning, and the command
  reported success.
- Recomposing now refuses when a room carries anything the composer did not put there,
  and says which rooms and which content. `--force` recomposes anyway and discards it.
  Preserving that content through a recompose, rather than refusing, is the next step.
- The check runs before anything is written, so a refusal leaves the campaign exactly as
  it was rather than half-rewritten.
- **A dungeon no longer collides with itself.** Room ids are recorded when a dungeon is
  first composed, and the check that guards against clashing with fields already in your
  game now knows which of those are your own rooms. Previously, deploying a dungeon and
  then recomposing it renumbered every room — invalidating the deploy commands you had
  written down, any gateway pointing into it, and the New Game wiring.

### Added — a room too wide for one screen now scrolls, and one too big to render is refused
- FF9 fields can be painted wider than the screen and pan to follow the player, and the
  toolkit has supported that for a while — but the floorplan composer always emitted a
  single screen-sized camera. A long hall therefore framed by pushing the camera back
  until the whole room fitted, which on a 9762-unit room meant a distance of 18227 and a
  character about two and a half pixels tall.
- Rooms are now fitted at screen size first and only widened when that is not legible,
  in screen-width steps, up to the widest painting FF9 itself ships. The same room now
  paints 960 wide and renders the character at nearly three times the size. A room that
  already framed well is untouched and emits exactly what it did before.
- **A room that cannot be rendered legibly even at the widest painting is now refused
  rather than quietly composed.** The thresholds are measured, not chosen: across all 741
  cameras in the shipped game a character covers 9.3 pixels at the median and 3.9 at the
  5th percentile, so anything below that 5th percentile is refused and anything below the
  25th is warned about.
- The refusal names the fix, and checks it first. Width costs far more than depth — the
  same corridor is nearly three times cheaper drawn the other way round — so where
  rotating the room would genuinely help, it says so with the size that would result;
  where it would not, it says to split the room into two joined by a door, which is what
  FF9 does with a large space and what this composer already builds.

### Fixed — the Floorplan chart moved under the cursor while you were drawing on it
- Every corner you placed recomputed the chart's extent from the outline *in progress*,
  so the first corner of a room collapsed that extent to a fraction of its size and the
  view re-centred — the whole chart jumped, measured at 375px right and 253px down on the
  first click alone. Four clicks aimed at a rectangle on screen produced a misshapen room,
  because every click after the first landed in a different frame.
- It reported as three separate problems and was one: the view shifting as points were
  added, the same spot being impossible to click twice, and the first point appearing to
  land at the origin. That last one is the same bug wearing a disguise — the point never
  moved, the chart did, until the point was sitting where the origin marker had been.
- A second, subtler slide sat behind the first: with a corner placed, simply moving the
  mouse dragged the chart about a pixel per redraw — and the rubber band redraws on every
  mouse move — until it hit a limit and stopped. That one only happened when the chart's
  width was an odd number of pixels, which is why it survived a test suite whose window
  is always an even width.
- The chart now holds still in both cases. Its extent is derived from the rooms alone and
  never from where the view happens to be looking, it grows but never shrinks out from
  under you, Ctrl+0 still frames the rooms rather than wherever you had panned to, and
  scrollbars stay hidden.

### Added — corners and walls snap, so two rooms can actually be made to share one
- Two rooms are offered as a door only if their walls lie within 8 world units, and the
  chart opens at roughly 9 units per screen pixel — so a pixel-perfect click was outside
  the tolerance before the mouse even moved, and all you got was "No shared wall here"
  with nothing to correct. Placing a room against its neighbour was a matter of zooming
  in and nudging until it took.
- A corner or wall within ~12 screen pixels now captures the point you are placing or
  dragging, exactly, and the rubber band previews where it will land so you can see the
  capture before you commit. Corners win over walls, and a corner being dragged never
  snaps to its own room. Measured on identical clicks 3–5px off a shared wall: no door
  offered before, the entire 1049-unit wall offered after.

### Fixed — the Floorplan tab's live gate was a stall: a gesture cost ~17s, now ~0.6s
- Every edit re-derived the **whole** plan from scratch, so on an eight-room dungeon every
  single gesture cost what drawing the plan cost — about 17 seconds, with Compose disabled
  throughout. Typing a name spawned one background check per keystroke, nine of them for a
  nine-character name, which then stacked. Past about four rooms the feature that makes the
  tab worth using stopped being usable.
- A gesture now re-derives only what it touched, and **costs the same on a twelve-room plan
  as on a three-room one** — about 0.6s either way. Re-checking a plan whose geometry did
  not move is 4–18ms, and the first judge of a freshly drawn eight-room plan is ~4s.
- Four changes, largest win first: the tab carries one geometry cache **across** checks
  (keyed on each room's own coordinates, which is the only thing that decides "unchanged"
  here — room records are edited in place, and undo restores a copy, so object identity
  is wrong in both directions); the two grid samplers walk the polygon by rows instead of
  testing every cell of its bounding box; the spawn search rejects cells against a grown
  bounding box before measuring; and a check that has been superseded now stops instead of
  running to completion. `ff9mapkit floorplan` on the command line gets the same speedup.
- The cache memoizes the *answers* — cell counts, fractions, sites — not the geometry
  behind them, and the full grids live only for the duration of one check. The first cut
  kept the grids, which retained over a gigabyte after a few seconds of dragging and, worse,
  fell off a cliff at 33 doors: a check touches each entry exactly once in a fixed order, so
  past the cache's size limit the entry evicted is always the one wanted next and the hit
  rate is not reduced but zero. A 25-room dungeon went back to 4.3s per gesture. Both are
  fenced now.
- **The gates say exactly what they said before.** Every step was gated on a 400-plan
  differential against the previous implementation — errors, warnings, ids, spawns,
  arrivals, facings, camera fits and door quads, all identical — and the row sampler is
  fenced bitwise against the original double loop it replaced.
- Reproduce any number with `studies/click-authoring/gate_bench.py` — `--drag N` measures
  before and after in one run, loading the previous implementation from git rather than
  guessing at it.

### Fixed — a background check finishing mid-drag silently ate the drag (Floorplan tab)
- Dragging a room or a corner while the live gate was running could end with the room
  snapping back to where it started: the check's result re-fed the chart, which discarded
  the in-progress drag, so the mouse release committed nothing — no move, no undo entry,
  no message. A release that had barely travelled was then re-read as a click, which in
  Rooms mode silently started a new outline. It needed a slow check to reproduce, which
  the fix above makes rare, so it is fixed outright rather than left to chance: the
  author's live gesture now outranks a result landing under it.

### Fixed — `[encounter] scene` accepted a battle-scene NAME at lint, then died at build
- `scene = "BSC_CA_E013"` linted **clean** — `lint_logic` resolved the name through the
  catalog to report on it — and then the build compiled it with a bare `int()`, so the
  same value failed as `invalid literal for int() with base 10: 'BSC_CA_E013'` with no
  field, no key and no suggestion. Every shipped example writes a numeric id, so nothing
  exercised the name path through a build.
- Names now resolve in the build (`build.resolve_encounter_scenes`), consistent with what
  the lint already advertised and with `[[npc]] model`'s GEO names. Both consumers go
  through the one seam — the `.eb` `SetRandomBattles` injection and the scene-keyed
  BattlePatch `Battle:`/`Music:` line, which would otherwise have emitted an unmatchable
  `Battle: BSC_…`. A numeric id still passes through untouched, so existing builds stay
  byte-identical.
- The plural `scenes` pool resolves names per slot, and both keys are **fenced**: an
  unresolvable name is now a fatal `validate` problem naming the field, the key (with the
  slot index for a pool) and did-you-mean candidates — so the value either builds or fails
  lint. A pool that isn't exactly 4 slots also fails lint instead of raising mid-build.
- Two silent-nothing gaps in the same block closed: the model-bucket (`BSC_B3_*`,
  in-game null-ref) warning now covers the `scenes` pool, not just `scene`; and a pool
  with **no `scene`** — which arms nothing, since `has_encounter` tests `scene` alone —
  now warns instead of building an encounter-free field in silence.

### Fixed — the form editor was stricter than the format it edits (and its placeholder said so)
- Once `[encounter] scene` took a battle-scene NAME (above), the form editor still parsed it as an
  int: typing `BSC_CA_E013` — the very thing the line edit's own placeholder invited, "a encounter
  name or id" — was refused at **Save** with `expected a whole number`, on a value that is legal TOML
  and builds. `[[npc]] model` had the same split all along: the build resolves a GEO name, `FORMAT.md`
  documents one, and the Inspector's preflight validates one, but the form rejected it.
- Both are now the new `forms.CATINT` kind — a number stays an id, a name stays a **name** (the build
  resolves it, so re-opening and saving no longer rewrites the author's file). Two rules the two
  editors used to duplicate inline now have one owner each: `forms.wants_id` (Browse still fills the
  numeric **id**, unchanged for every user — a warm `encounter` picker LABEL reads "Goblin, Fang —
  Evil Forest (field 250, random)", which no resolver takes) and `forms.placeholder_for`, which can no
  longer promise a name the field's own parser would refuse. The id-only catalogs say so: `song` and
  the carried-effect picker now read "a song id" / "a sps id".
- `[[battle_bgm]] scene` takes a `BSC_` name too. It named the same thing as `[encounter] scene` and
  accepted less, so one file could build a name in one block and fail lint on it in the other; both
  now go through one resolver, and an unknown name fails lint naming the ROW. `song` stays
  integers-only — an akao song-play id has no name catalog — and the error says that.
- The Inspector RESOLVES a named scene instead of falling back to plain text, so the field that
  authors the friendlier value keeps both the `— #67` gloss and the Battle-tab jump the row exists
  for. New pinned snap surfaces `form:encounter` / `form:encounter-named` / `form:music` / `form:npc`
  — the logic forms had none, which is how a placeholder could contradict its own parser unseen.

### Fixed — the layout probe called a correct field COLLIDING
- `tools/field_layout_probe.py` compared `[player] spawn` against `[[player.arrival]]`
  rows as if they were two actors. An entrance-0 arrival is conventionally equal to the
  spawn, so a correct field reported "0u apart -- COLLIDING". The player is exactly one of
  them at a time; NPC-vs-spawn collisions still report.

### Added — the `so` record is a multi-part ARRAY: a reader fix, the witness partition, CHANNEL A (W6b-3)
- **The reader was wrong, and the consequence was a wrong ANSWER, not a missing one.** An `so` binding
  record is `8 + 8P` bytes carrying a **P-entry binding array** (`P` runs 0–7 in the corpus);
  `reskin.so_record` hard-probed `recLen ∈ {0x08, 0x10}` and returned `None` for anything longer, so
  **126 records and all 309 of their binding slots were invisible** — the record, slot 0, and every later
  slot together. The palette lane's `DERIVED PRIVATE` verdict means *exactly one GEOM model binds this
  cell*, so the shipped `summon-reskin` published **five FALSE `DERIVED PRIVATE` verdicts**, named and
  now repaired: `ef179 pal.s0.x16_y244.e16` · `ef179 pal.s0.x0_y248.e256` · `ef381 pal.s0.x0_y248.e256`
  (**seven** distinct models bind that one) · `ef438 pal.s0.x0_y242.e256` · `ef438 pal.s0.x0_y248.e256`.
  The acceptance test now rests on **`arrayB` at +0x06** (`== 8 + 4P`), an independent halfword agreeing
  502/502 and taking a value outside a `P<=1` corpus's two constants on 126 of 126 novel records —
  `recLen == 8 + 8P` is near-tautological given `P := (recLen-8)//8` and is flagged as such.
- **THE SAFETY FIX, unconditional.** Verdicts over the 372-container corpus through the shipped
  `palette_map`: **148 DERIVED PRIVATE / 129 DERIVED SHARED / 2,395 SHARED-UNKNOWN / 301 UNBOUND at
  COMPLETE / 122 UNBOUND at COMPLETE (NOVEL-DEPENDENT)** = 3,095. False-private **5 → 0**. The 205-palette
  move closes exactly as **83 gaining a named binder + 122 whose container's coverage flipped**, and the
  83 split **46 PRIVATE + 37 SHARED** by distinct GEOM model (43 + 40 by slot, measured and printed
  beside it). Guard transitions measured on the field `_gate_shared` actually reads: **46 palettes
  released, 5 newly armed — and the 5 are exactly the five historical false-private names.**
- **★ THE VERDICT COUNTS MODELS, NEVER SLOTS.** One model can bind one palette from two entries of its
  own array, and the reason string says *"GEOM models"*. Two measured populations: **3 palettes flip the
  VERDICT** (`ef179 x0_y249`, `ef186 x0_y248`, `ef415 x0_y248` — on two of them the model's two entries
  name *different columns*) and **2 more keep the verdict with a wrong printed count** (`ef186 x0_y252`
  5→4 models, `ef226 x0_y249` 7→6). A single model binding through several entries now says *"through N
  entries of its own binding array"*. **0 cases corpus-wide of one model binding one palette at two
  different depths**, so the dedupe can never collapse a depth conflict.
- **★ COVERAGE STATES ITS READER POPULATION — and the release it would have granted is measured, not
  taken.** The true record population flips `so`-coverage to COMPLETE on **19 containers** (ef058, 094,
  154, 155, 179, 186, 237, 261, 290, 300, 382, 390, 415, 424, 431, 432, 438, 439, 490), which would have
  released **122 palettes** from `acknowledge_shared` with no binder naming any of them — 24× the
  population of the five verdicts the fix repairs, moving the permissive way. Coverage stays honest
  (a figure the container's own bytes contradict would be the same defect class the fix repairs) and the
  guard stays **ARMED**: those palettes take a new verdict, `UNBOUND at COMPLETE so-coverage
  (NOVEL-DEPENDENT)`, `shared = True`, whose reason states how many GEOM blocks the new reader bought,
  that nothing about that reading is in-game, and that the release awaits owner ratification or a cast.
  **0 palettes released by the coverage flip.** (`W6b3-ARCHIVE.md` §8.2's "the fix makes the kit less
  conservative only in the `len(binders) == 1` branch" is corrected in the same breath — it is wrong;
  there is a second, larger permissive direction and only an explicit decision keeps it shut.)
- **★ THE WITNESS PARTITION — and why no published count moved.** A binding slot's witness class is a
  property of the **record**: `P <= 1` is INCUMBENT (the old reader accepted it), `P >= 2` is NOVEL in
  its entirety. Filtering the fixed reader to INCUMBENT reproduces the pre-fix population **exactly —
  340/340 bindings and 376/376 accepted records, tuple for tuple, 0 of 372 containers differing** — so
  containment is a statement about the consumers' **input**, not an inspection of their output.
  `attribution()` now answers the TRUE population by default (its old answer was a defect, not a scope
  choice); everything that means CHANNEL G or THE CENSUS **says `witness=WITNESS_INCUMBENT` explicitly**,
  at ten call sites, each with a comment naming what it protects and every one findable by grep.
  `w6b_gates` / `w4` / `w5` / `w7` are green **untouched**, as the control.
- **CHANNEL A DISCLOSES — 65 cells, behind `acknowledge_array_derived_depth` + a matching `expect_bpp`.**
  New `depth_source = "so-array"`, new `reskin.array_depth_view` (a WRAPPER on `page_depth_view`'s novel
  half — one derivation, two names, not two scanners). **A is for ARRAY, not ARCHIVE**: the round's own
  id-2-archive premise was falsified, the 126 invisible records split id-2 61 / id-6 53 / id-3 12, and
  the id-2 framing would have cost 52% of the reach. It DISCLOSES rather than licenses because what
  licensed channel G was never binding-ness — it was reading the record the kit already reads, an
  informative calibration, **and a cast**. Channel A has the first only: **0 hits, 4 misses, 2 vacuous
  passes** over six named cells, carried as a call-sited constant on every disclosure and both refusals.
  The 65 split **26 clean + 34 class-C + 7 program-VRAM-write** (2 carry two, so they account for 65 once).
- **Two new refusals, and one of them TAKES A PAGE AWAY.** `array-dual-depth` — **12 cells over 6
  columns** named at two depths by the multi-part entries, derived live and never tabled. They split
  **8 + 4** on an exact predicate (*is the column's incumbent depth set empty?*) and the split is
  printed, but **treatment is uniform: all 12 refuse**, including the 4 whose columns `so-uv`/`so-page`
  does serve — channel A holds **veto power and never emission power**, and the softer
  state-it-alongside treatment is recorded as considered and not shipped. `array-vs-column-depth` —
  **2 cells, one column (`ef184 x448`), the only one in the corpus satisfying the predicate**: channel G
  says 4bpp, an entry of a multi-part record says 8bpp, and their UV covers overlap. *A licence
  contradicted by its own instrument is void for that column.* Both classes are `_UNADDRESSABLE`, and
  this is the rung's one non-zero addressability decision, gated by a counterfactual measuring
  **exactly −6 cells on the licensed path (`so-uv` 187→183, `so-page` 57→55, depth-unknown 2,298→2,290)
  and 0 on the census path**. All four dual-depth classes are re-measured **pairwise disjoint (0 overlap
  on 6 of 6 pairs)**, so the ladder's order is a statement rather than a tie-break.
- **Nothing a caller declined to consult appears to have spoken.** `CENSUS_CHANNELS` is unchanged and
  the census default is byte-identical — 187 cells read, 2,385 depth-unknown, every hazard count
  unmoved — because the channel-A views are gated on the token exactly as channel G's are.
  `LICENSED_CHANNELS` gains `so-array` (CONSULTED, never adopted without the ack), and declining it
  reproduces every W6b-2 number exactly. `W6B_REASON`'s 2,298 / 2,139 populations are **scoped rather
  than restated**, with the 6-cell withdrawal and the 8-cell rename spelled out at both live sites.
- **Class C at the same granularity as the depth.** 34 of the 65 sit on a column bound with 2–4 distinct
  CLUT words. The census's `multi_palette` flag is **reader**-derived and 65/65 of these cells are
  readerless, so its clean `0` there is **vacuous, not a clear** — it is printed beside the derived
  answer so nobody mistakes silence for a pass. Keys come from the column's **novel** slots when the
  depth did, and `export-art` writes an `.as-` alternate PNG for every key.
- **★ THE ORDER CLAUSE IS UNMEASURED AND THE KIT SHIPS THE ARITY ONLY.** *"Selected by the primitive's
  `part` byte"* states an arity **and** an order. The arity is corroborated twice from outside the
  record's header (part-byte range: 0 of 502 records has `max(part) >= P`, stride-8 over-runs 126/126;
  CLUT-arity 264/264 against a 16.2% random floor and a 53.3% ambient). The order is corroborated by
  nothing (identity 63.3% / reversed 56.0% / permutations 59.4%, ~0.9σ). So `parts` is a **SET**
  everywhere, display keys tie-break on **values** (`geom`, `tpage`, `clut_word`) and never on the array
  index, and the sharper reading that would follow from the order — 5 of the 65 are *direct reads* rather
  than inherited, plus a four-cell cast shortlist — is **withheld** and stays in the study. Proven, not
  asserted: a permutation-invariance gate re-runs the shipped path over all 372 containers with each
  record's entries shuffled and asserts every verdict-bearing output is bit-identical.
- **`GAIN_SO_PAGE`, `CHANNEL_G_DUAL_CELLS` and `REFUSED_AMBIGUOUS` are now RE-DERIVATION-PINNED**, with
  `GAIN_ARRAY` and the seven new channel-A counts alongside them. Their only guard was an assert built
  from the same constants — self-consistent, and therefore structurally incapable of catching its own
  drift. Repaired now, while they are still right. New gate board
  `studies/custom-summons/tier-w/w6b3i_gates.py` (I0–I11, incl. the permutation-invariance rung) drives
  every claim above through the code that ships.

### Added — trigger regions drawn on the art (the Place tab's Regions tool)
- Gateway and walk-in-event zones are now DRAWN, not typed: a per-canvas tool strip
  (Place / Regions — explicit click semantics, the strip every canvas mode was waiting
  for) arms a region mode where four clicks build one quad, corner and whole-quad drags
  reshape it, and the quad's own menu rotates its walk-out edge or deletes it. New
  `[[gateway]]` rows take their target field + entrance from the strip's own boxes;
  events land with a placeholder message for the Editor form to word.
- Both region LAWS render on the canvas instead of waiting for the lint: overlapping
  tread regions mark in warn with the starvation explained (the TREADQUAD one-fire law,
  judged by the same `region_overlap_pairs` the lint formats), and every zone is audited
  against the engine's real IsInQuad fan — a dead zone (drawn area that silently never
  fires, the hand-authored collinear-strip class) hatches in error, an over-trigger
  spill (a non-convex/self-crossing quad firing OUTSIDE its own outline) washes in warn.
  A gateway's corners-0→1 walk-out edge draws thick with an outward chevron — the edge
  the exit walks the player across.
- Zone corners project at the walkmesh's real floor height and may hang off the mesh
  (normal donor door layout): an off-mesh click lands through the new plane-at-height
  conversion (`imagefield.click_to_plane` — THE PLANE LAW's one-parameter
  generalization), raycast-exact everywhere the mesh is under the pixel.
- The PHOTO lane draws regions too: the Trace tab grew the same tool strip
  (Floor / Cut-outs / Regions — the Add-cut-out toggle became the Cut-outs segment) and
  stores drawn zones in canvas pixels alongside the floor, so a pitch change re-judges
  them and Generate emits them through the CLI's own new `--gateway
  "to[,entrance]@cx,cy;…"` / `--event-zone "message@cx,cy;…"` arguments —
  `image-field` un-projects the quads through the same camera as the floor and writes
  real `[[gateway]]`/`[[event]]` rows, so a photo project's doors and walk-in messages
  survive every in-place regenerate. The `.trace.json` sidecar and the field.toml
  reopen path round-trip them (a compiled project's world zones invert back to the
  session's canvas pixels).

### Changed — THE DEFAULT-VALUE LAW: GUI-minted defaults are real or loudly invalid
- A sweep of every value the Workspace mints for you, after two playtests traced their bugs
  to quietly-plausible defaults (the Field(0) door, the top-right "..." box). The law: a
  minted default must either render correctly in-game or be refused by a gate — never sit
  in between. Changes: a form-added gateway now defaults to `to = 0` (loudly refused by the
  Field(0) gates and retargetable from its quad) instead of `to = 100`, a REAL field id
  nobody chose that silently warped there; each added `[[flag]]` mints the NEXT free index
  instead of always 8712 (a fixed default aliased every added flag onto one save bit — and
  `validate` now reports index collisions directly instead of leaving them to a load crash);
  minted NPCs (form + Place tab) carry no `dialogue` so the build's silent-talk channel
  shows the canonical FF9 silent line instead of a hand-rolled "..." window; the form's
  default prop is a barrel, not a chest look-alike that isn't openable.
- Drawn event zones got the same treatment as gateway targets: the quad's own menu gains
  **Set message…** (on the photo lane there is no other editor for a drawn zone's words),
  and a zone still carrying the drawn-zone placeholder warns on the canvas and in the lint
  ("it ships as a literal '...' popup") unless it's a `received` item box.

### Fixed — the painted-row inverse spanned the projection pole (low-pitch cameras lost their floor)
- **`cam.solve_z_for_canvasY` bisected across a discontinuity.** `project` divides by `num =
  abs(res.z)`, so past the projection pole at `res.z = 0` the SAME canvas row is re-produced,
  MIRRORED, by points behind the camera. The solver bracketed `[-30000, +30000]` — a window that
  SPANS that pole — so its two-endpoint sign test came back same-sign and returned `None` for rows
  that had a perfectly good front-branch root. Measured at pitch 15 / distance 3000: rows 365, 420
  and 440 all returned `None` (true roots -1650/-1900/-1970, which re-project to exactly those
  rows). It is **not only a shallow-camera bug**: swept over world z genuinely IN FRONT of the seven
  real donor cameras in the regression suite, the old solver lost **112 of 886 samples — all 32 on
  TRNO0_inv**, whose `r[2][2] < 0` puts its entire front branch at negative z.
- **Replaced by the exact closed form.** `canvasY(z)` along a world line is a Möbius function of z,
  so the inverse needs no search: `z = (a*E - A*H)/(B*H - a*G)` on the front branch, with the
  coefficients read straight out of `project`. Exact for ANY camera — yaw, roll, a real imported
  `centerOffset` — not only pure-pitch synthesis: it round-trips `to_canvas` to ~1e-13 px and to
  **zero misses on all seven real cameras**. `zlo`/`zhi` keep their old meaning as a reachable
  window (the default ±30000 is the walkmesh's own Int16 coordinate budget).
- **`horizon_canvas_y` is now exact too.** It probed `z = +1e7`, which rides the same `abs(res.z)`
  mirror — on TRNO0_inv it reported row 321 for a true horizon of -13, a 334-row lie under the
  Workspace's "no floor above" line and `imagefield`'s row cap. And 1e7 is not infinity: the
  residual is O(1/z), still 6.5 rows out on the map158 donor. It is now the analytic asymptote.
- **`guide.frame_floor` stopped lying about why.** It raised at EVERY distance for pitch 15 and 20
  with "canvas Y=420 is above the horizon … horizon at canvas Y~100" — false by 320 rows, because
  the `None` came from the bracket, not from the horizon. It now quotes the reason
  `cam.canvas_row_z` gives (row past the horizon / root behind the camera / root outside the
  window) and names the side of the horizon that is actually reachable — which takes
  `sign(G·det)`, not `sign(G)`: the obvious guess is wrong on TRNO0_inv and on any `det < 0` camera.
- **`ff9mapkit new --pitch 15` no longer ships a mesh that doesn't match its camera.**
  `pack.new_project` wrapped the frame in `except (ValueError, ZeroDivisionError): pass` and fell
  back to a HARD-CODED quad, so the scaffold looked fine and shipped a walkmesh belonging to no
  camera — and because the solver was broken below ~30° pitch, that was the common case, not the
  extreme one. The quad is now ALWAYS derived from the scaffold's own camera, and an unframeable
  camera (a near-level pitch, where the back row really is past the horizon) REFUSES with the knob
  to turn instead of guessing a floor. Nothing is created on the way out.

### Changed — `floorplan` retires its private camera-math fork now that the shared solver is fixed
- `floorplan.cam_params` / `z_for_row` / `horizon_row` existed only because the shared
  `cam.solve_z_for_canvasY` / `cam.horizon_canvas_y` used to lose reachable low-pitch rows across
  the projection pole — a defect, not a preference, and the private form was still only ~0.05 canvas
  px accurate (~0.07 px for `project_floor`'s depth) where the fixed shared math is exact. With the
  pole fix landed, that reason is discharged: `fit_play_camera` now calls `cam.solve_z_for_canvasY`
  and `cam.horizon_canvas_y` directly, and `project_floor` is a thin composition of `cam.to_canvas` +
  `cam.project`'s signed depth rather than its own formula. This also drops the module's yaw-0-only
  restriction — the private math was off by 25–6138 canvas px on the real donor cameras, so it could
  never have been pointed at an imported/forked camera. `pitch_floor` stays as the composer's own
  policy gate (refuse a camera whose horizon falls inside the canvas); its actual gate check now
  reads `cam.horizon_canvas_y(cam) >= 0` directly, which additionally honours a nonzero
  `centerOffset` that the old `range_h/2`-assuming formula silently ignored. No behaviour change for
  any camera the composer builds today (pitch still refused under `p* ≈ 25.7°` at fov 42.2) — the win
  is exactness, real-camera reach, and one owner of this math, not new pitches.

### Fixed — a `received` event now shows the REAL item-get box (the top-right "..." bug)
- `[[event]] received = true` re-styled the author's message as the window-7 item box at the
  dialogue-default geometry — a tiny box pinned to the TOP-RIGHT corner, with no item name in
  it (the Place tab's drawn-zone placeholder made it a literal "..."). Both text channels
  (synthesize + verbatim) now emit the chest's own canonical box — `[STRT]` auto-centering,
  `DEFT` tail, `Received <item>!` with the live item name — through the one shared builder
  chests already used. A `received` event no longer needs a `message` at all; with one, your
  text fills the box verbatim (you own its codes, chest-style), and the bare "..." placeholder
  never ships as box text.

### Fixed — `cooldown` over a one-shot is now an EVENT (the hangout greet latch)
- A `cooldown` branch whose action is a one-shot (`announce`/`sfx`/`flash`/`stop_timer`)
  compiled with sticky-engagement semantics: selecting the announce halts the walker
  (the dispatch-halt), so two neighbours greeting each other on `near` conds parked
  inside each other's radius, the condition could never fail, and both held selection
  forever — statues after their first exchange (only player-keyed rows escaped, because
  the player is an external mover). The cooldown now compiles fire-and-release on the
  one-shot request lane, symmetric with the event `once`: the delivery ARMS the timer
  (a byte on the central clock, or a brain-private slot under `brains`) and clears the
  request, and the branch releases the tick the timer lands. Sticky semantics are
  unchanged for movement children ("chase me, re-aggro N after I escape"). The offline
  stepper had modeled the intended event semantics all along (its cooldown never even
  armed) — the exact divergence that hid the latch — and now arms the timer at fire and
  models the dispatch-halt, converging with the compiled bytes.

### Added — the Place tab (click-to-place content on a forked room's own art)
- A new Workspace document on the Author rail: open any fork of a real field (verbatim,
  native/editable, or BG-borrow — the donor resolves from `[verbatim_eb] donor` /
  `[field] source_field` / `borrow_field`), press **Load the room**, and the donor's
  composited background, real camera, and real walkmesh arrive together (built off the
  GUI thread, disk-cached per camera). Every click raycasts the walkmesh — you click
  what you SEE, slopes and stairs included — and drops an `[[npc]]`, `[[prop]]`,
  `[player] spawn`, or `[[player.arrival]]` row (upserted per entrance) straight into
  the OPEN field.toml: one undo step per drop, Save through the ordinary editor path.
  A stacked-floor pixel (a bridge over a floor) lists its floors and asks — never a
  silent guess. Placed content renders as markers at its real floor height; multi-camera
  fields composite and place per camera. Refusals are hard and honest: bundled examples
  and installed copies refuse the whole surface; a field with no donor says why; a
  verbatim fork refuses spawn/arrival (the donor's own entry sequence runs) while
  npc/prop placement seats below the donor's party band at build, as always.
- The field-card picker knows what you already fork: a card whose room is open in the
  current project offers **Place content on this field** instead of a second fork.

### Added — foreground cut-outs in the Trace tab (occluder contacts)
- Mark a photo's foreground occluder (a pillar, a doorframe) directly on the art: **Add
  cut-out** arms a contact click — click where the object MEETS the floor — and the tab
  derives the overlay depth from the camera (`occluder_z`, the in-game-proven anchor:
  occlusion flips exactly at that line), asks for the object's cut-out PNG,
  and lists every contact in a strip with its depth, re-judged live on every pitch
  change. A contact traced up the body (depth at/behind the base layer) or above the
  horizon refuses with the CLI's own message. Generate emits the classic
  `--foreground path@cx,cy` form, so the build is byte-identical to the CLI loop's.
- **Generate is in place after the first run**: the tab remembers its project, so later
  Generates rebuild the same folder with no dialog (open a new image to start another),
  and it writes a `<stem>.trace.json` session record beside the build — Open it later
  to restore the whole editable state: photo, floor, pitch, cut-outs at their dragged
  spots, name and id.
- **The open field offers itself**: showing the Trace tab with a field open in the Editor
  auto-loads its trace session when the tab is empty, or shows a one-click
  "Load NAME (the open field)" button when a session is already in progress — no
  navigating to a folder the app already has open. And edits made after a Generate flag
  the status ("not stamped — Regenerate…") until the project on disk is updated.
- **Open accepts the project's `field.toml` too** — and a project generated BEFORE the
  session record existed still reopens: the tab rebuilds the editable session from the
  compiled artifacts themselves (the walkmesh ring inverted back through the collision
  outset, the camera block's pitch, the generator's own anchored-contact comments), then
  writes the record on the next Generate. No traced project is ever a dead end.
- **Draggable things now say so**: trace vertices, contact anchors, snip overlays, and
  the Behavior stage's handles/grips show the move (or resize) cursor on hover — the
  pan hand no longer masks what grabs. (Under the hood this surfaced a real crasher:
  canvas child items created with a parent argument were Python-owned and double-freed
  under garbage collection; all child items are now scene-created and reparented.)
- Cut-outs **preview on the art** and snips are **positionable**: a PNG sharing the
  photo's frame registers pixel-for-pixel (inert, exactly where the artist painted it);
  any other size is a SNIP — shown at its natural photo scale with its base parked on
  the contact, draggable into place (its depth anchor rides along, re-deriving live; a
  transparent surround never blocks tracing). Each contact also has its own draggable
  handle to re-tune the flip line alone. Generate composites placed snips onto the full
  frame automatically — cut out just the object, drop it on the art, drag until it sits.

### Added — `[[prop]]` as a first-class editor kind
- Props now appear in the Editor tree (their own "Props" group), with a full form
  (archetype/model/pose/pos/face/collision/gates/attach), Inspector summary + rollup
  tally, and per-node lint mirroring the build's own reads (archetype-or-model, an
  unknown archetype/GEO name, a missing pos).

### Added — floor-aware spatial instruments (THE FLOOR LAW)
- A walker lives on ONE floor of a multi-floor walkmesh and changes floors only across a
  SEAM edge — everywhere else two floors meeting in flattened 2D (a terrace base, a
  balcony lip) is a wall the old point tests could not see, so a wander target / route
  point / post on a raised terrace passed every offline gate while the ground walker
  wedged (the HANGOUT bench, field 559's four floors). Now: `BgiWalkmesh.floors_at`
  reports every floor containing a point and `seam_edges_xz` the legal crossings; the
  route sweep flags any leg crossing floors away from a seam (a lint ERROR, "NO SEAM");
  the pursuit sweep counts such crossings as jams; and a new WANDER sweep models the
  engine's roll honestly — it lands anywhere in the box, mesh or not, so off-mesh and
  off-floor box area is reported with the jam fraction. The layout probe tints each
  floor, draws seams in green, marks unseamed crossings with a magenta X, and reports
  each item's floor(s) plus a per-floor summary. `route = "auto"`'s safety re-sweep
  refuses a detour that still crosses an unseamed floor break (its A* is floor-blind).

### Added — ferry DEPARTURE arms (`[[ferry.destination]] depart_code`)
- A destination row with `depart_code = N` becomes a departure arm: the arm writes the
  code into the pending-departure byte (`flags.FERRY_DEPART_BYTE` by default; `[ferry]
  depart_byte` overrides) and lands at the ferry's `stage_arrive` — the home-quay shore
  where a world-side departure director (the scene-ladder study's WORLD11 build) consumes
  the code, plays the sail-away scene, and completes the journey to the row's real
  `arrive` point. Lint requires `stage_arrive` with any `depart_code`, bounds codes to
  1–255, and rejects duplicates. The plain (code-less) arm is byte-identical to before.
- The depart arm now also caches the hall-entry world X — `Global.Int24[64]`, the world
  mirror's record of where the player stood when they entered the field — into
  `Global.Int24[flags.FERRY_ORIGIN_X_INT24]` (1873) before the stage preset overwrites
  it, so the world-side director can classify the ORIGIN port and stage the sail-out at
  the quay the player actually boarded from (scene-ladder rung 3c). The cache write sits
  in the arm's on-exit block, strictly before `arrive_writes`; a code-less arm carries
  nothing new.

### Added — the archetype stamp WIZARD (one teaching surface, not a picker chain)
- "Stamp an archetype…" now opens a single dialog: the proven trees listed with their
  teach text, the actor bindings (target npc, the guard's enemy, the shift pair's
  partner) appearing exactly when the picked archetype needs them, and a LIVE preview
  of the ladder the stamp will write — produced by running the real stamp on a scratch
  copy, so it can never drift from what lands. Minted route markers are disclosed in
  the preview; anything illegal (a guard with no seated enemy, a pair without a second
  free npc) disables Stamp and says why in place.

### Added — five new behavior archetypes (the ambient-life family)
- The stamp wizard's proven trees grow from five to ten: **Follower** (tails the
  player at a polite standoff — the pet/escort), **Town crier** (a cooldown-gated
  line for every passer-by), **Commuter** (an alternator walks it between two spots
  on the clock), **Duel pair** (two units wearing the guard's whole ladder at each
  other — a sparring match with no referee), and **Chatty pair** (neighbours who
  wander their corners and greet when they drift together). Every stamp still runs
  the real compiler in its fence; the Info Hub cards and wizard rows derive
  automatically.

### Added — branch archetypes (one proven row into an existing ladder)
- ＋ Branch now opens a small picker: a blank row (the old behaviour) or one of four
  proven guarded branches — **Flee when badly wounded**, **Announce once + raise the
  alarm**, **Swing when in reach**, **Chase on sight** — each with its teach text, a
  target picker where the row binds one (swing offers units only; the player can be
  chased and fled but never swung at), and a verbatim preview of the exact row that
  will land.

### Fixed — `lint` rejected every route marker
- The full-field lint required `pos` on every `[[marker]]`, predating path markers —
  so any field carrying a patrol beat (including everything the archetype stamps
  mint) flagged a false error. A marker is now a named point (`pos`) or a named
  route (`path`).

### Added — the ladder tells you when a branch can NEVER run
- A branch whose conditions are subsumed by an earlier row's (a `near 400` below a
  `near 900` on the same target, an `hp_le 0` below an `hp_le 2`, anything below a
  plain unconditional row) now wears a "never selects — row N wins first" chip, with
  the fix options on hover (reorder / tighten / gate). Deliberately conservative: it
  only claims what first-match priority proves, and a sticky `once`/`cooldown` row is
  exempt as a shadower — a latched one-shot releases the rows below it, which is
  exactly how the announce-then-fight idiom works.

### Changed — the ladder's row tools stop out-massing the rows
- The per-branch ↑ ↓ ✎ ✕ controls are now quiet borderless glyphs (a fill only under
  the cursor), so a ladder reads as branches first and furniture second — and more of
  each row fits before it scrolls. The unit bar's stats caption now keeps a readable
  stub when width is tight instead of vanishing, stage labels flip left rather than
  clip at the canvas's right edge, and a label pushed below its marker clears the dot
  row instead of striking through it.

### Changed — a new [[npc]] gets an FF9-flavoured name, never the literal "NPC"
- Adding an NPC (Workspace Editor tab or `ff9mapkit edit`) now mints a fresh compound
  default like `gysahl_peddler` or `mist_porter`, deduped against the field's own cast —
  three new NPCs used to arrive as three identical "NPC"s, and the name is load-bearing
  (behavior units, the field/scene merge, and the archetype wizard all bind by it).

### Changed — a Behavior-tab UX pass (the readable-by-default round)
- The cast rail now asks for its own longest row on each field switch (capped), so
  unit/class info bits ("class ×3 · 4 hp") stop eliding at the default window; a rail
  the user drags stays where they put it until the next field.
- Stage labels negotiate vertical tiers instead of overlapping, and a class's members
  parked in a rank (the [siege] pool bench) collapse to one counted label
  ("soldier ×3 · pooled" — hover names the members) while every member keeps its dot.
- The ▶ Simulate strip: the scrub slider can no longer be starved by long captions
  (the latest event has its own line; the honesty ledger shows its short tags with the
  full sentences on hover), the timer reads "timer 57s" instead of an emoji-font ⏱
  blob, and play/pause/reset wear real SVG icons.
- The [siege] read-only banner and the unit-bar stats elide instead of flooring the
  whole tab's minimum width (the siege face demanded 2300px before).

### Added — ▶ Simulate: the Behavior tab's offline tick-stepper
- Step or play a `[behavior]` tree offline at the engine's own 30 ticks/s: ▶ sweeps the
  ladder rows as branches select, units move as ghosts on the stage, the strip shows
  tick · seconds · the countdown timer and the latest one-shot event, and clicking the stage
  moves the sim's player (the move joins the timeline, so scrubbing back and forward
  replays identically). Built to catch the priority/starvation authoring family — sticky
  `once` vs the event-once release, hysteresis keeps, dead branches — before a playtest.
  An INSTRUMENT, not proof, and it says so on its face: walks are straight lines (no
  walkmesh — the Sweep lane owns wall truth), pooled units stay dormant, `battle` only
  logs. Semantics are grounded in the docs + engine (Chebyshev proximity, speed
  units-per-frame, defaults derived from the compiler itself); works read-only on
  `[siege]` fields' generated armies.

### Fixed — the Info Hub library's "?" help badge rendered as an empty circle at 150% text size
- The round violet help button pinned its box at 30px in Python while the app stylesheet's button
  padding — which grows with the text-size dial — kept applying inside it; at 150% the padding alone
  consumed the whole box and the "?" glyph rendered nothing. The badge's box now lives in the
  stylesheet with zero padding, on the same even-circle arithmetic as the concept badge, so the
  circle grows with the dial and the radius stays exactly half. It also gained real pressed and
  keyboard-focus states.

### Fixed — the Info Hub library opened with an h-scrollbar on its own category sidebar
- The catalog library's three panes were allocated at construction, against a splitter that had
  never been laid out, with a request summing to the dialog's width — margins the panes never
  get — while the detail pane's button bar puts a hard floor under the third pane. Qt settles an
  oversubscribed request by shaving every pane proportionally, so the category sidebar always
  opened a little narrower than its own longest row and grew a horizontal scrollbar. The panes
  are now allocated once at first show, when the splitter's width is real: the sidebar gets its
  measured ask (still capped so a runaway label can't eat the browser), the detail pane its 55%
  or its own floor, the middle list the true remainder.

### Added — the Info Hub's "Behavior stamps" section (the archetype cards)
- A new library section holds one card per Behavior-tab archetype (sentry / patroller /
  civilian / guard / shift pair) plus the `[siege]` whole-block skeleton — searchable by what
  each tree DOES (the teach text is the search body). Every card's snippet is the REAL stamp
  op's output on a scratch field (never a hand-copied tree, so the stamps changing changes the
  cards), validate-clean once its placeholder npcs are renamed; the detail pane teaches the
  in-app doorway (the Behavior tab's ＋ Archetype… / the empty-field guide). Picker-only like
  Encounters — the cards never bloat the All list.

### Fixed — the Workspace Behavior tab speaks class rows (`npcs =`)
- The `[siege]` brains default handed the tab's read-only siege view CLASS rows its projections
  had never seen: the dry-compile lane KeyError'd, the cast rendered `?` units with no ladder,
  and class members had no posts/rings/handles on the stage. A class row is now first-class
  under its CLASS name (validate already pins it unique and npc-clash-free): ONE ladder for the
  shared program, `class ×N` with members in the cast rail, every member's post and ring on the
  stage with one shared radius write path (any member's grip resizes the class's ring — the
  program IS shared), `speeds` presets in the ladder header, and class members counted as taken
  NPCs and offered as archetype targets. Applies equally to hand-authored `[behavior]` class
  rows, not just `[siege]` views.

### Fixed — quad UV covers fanned the WRONG WAY (GEOM quad corners are Z-ordered, not a perimeter)
- `summons.repaint._face_polys` and `summons.build._mesh_tris` triangulated a 4-corner face as
  `(0,1,2) + (0,2,3)`, documented as valid "because a quad's corners are perimeter-ordered". Measured
  corpus-wide, they are not: every quad bucket — creature FT4 included — carries the PSX GPU's own
  Z-order, and the fan is now `(0,1,2) + (1,3,2)` (scoring both fans for winding consistency over
  372 containers: Z 29,725 of 29,986 textured quads, perimeter 13, 0 of 612 quad-bearing geoms
  leaning perimeter). The perimeter fan on a Z-ordered quad is a BOWTIE — one half double-covered, a
  wedge uncovered, and the wrong triangle can even mark texels outside the quad — so quad-bearing
  coverage was mis-counted everywhere: 110 of the corpus's 340 `so`-bound scenery models move
  (+73,626 halfwords net; ef211's pool arc alone was short 700, 17.4%), ef227's creature census
  gains 31 texels (65,267 → 65,298), and its part-5 "interior holes" collapse 33 → 2 — the bowtie
  wedges had been reading as holes. What does NOT move: every W6b census pin (no cell gains or loses
  a reader — the fix changes cover density, never attribution), the u-spill column census, and the
  fire-field cell's 8,128. `summon-export` meshes now emit the Z fan too, so exported quads no
  longer carry a self-crossing triangle pair. (Correction: only its UNTEXTURED path did; the default
  textured path kept the bowtie until the later "textured summon creatures split every quad" fix.)

### Added — behavior CLASSES: `npcs = [...]` shares ONE brain across same-tree units
- With `[behavior] brains = true`, a `[[behavior.unit]]` row may bind a LIST of NPCs
  (`npcs = ["kn0", ...]` + optional `class = "name"`): its branches compile ONCE into a single
  shared brain entry every member spawns as its own coroutine — the engine binds each running
  copy to its spawner, and the brain reads that member's state through the caller's own uid
  (engine-native object-variable field 5, resolved through the same expression path the data-
  table indices use). Per-member state (posts, targets, speeds, mirrors, sticky latches, the
  engage register) strides into uid-indexed script-vector cells seeded like every kit table, so
  it also stops consuming the blackboard flag band. Measured on the 7v7 scoreboard brawl: 14
  brawlers share TWO 1.5KB brains — 15.3KB of new bytes vs 46.9KB on per-unit brains (32%).
- v1 class vocabulary: the feeds, `engage`, `swing_at`, `hold_ground`, `die`, sticky
  `once`/`cooldown`, `raise_flags`/`clear_flags`; the one-shot family (`battle`/`award`/shop
  verbs/`sfx`/`flash`/`stop_timer`/`announce*`) stays on single-npc rows, and a class name is
  never a condition target (name a member). `hp`/`speed`/`pooled`/`pool` apply to every member;
  `anim` needs a shared model; class self-`hp_le` needs one hp home (same group, or ungrouped).
  Class-free builds (both backends) compile byte-identically to before.
- The one-shot family (`battle` / `sfx` / `flash` / `stop_timer` / `announce` /
  `announce_npc`) now runs on class rows with **once-PER-MEMBER** latches (each member's
  latch is its own uid-indexed cell; class-wide once = `raise_flags` + `not_flag`). A class
  `battle` also installs the after-battle Main_Reinit, and the engine's battle park/restore
  is uid-keyed and object-kind-blind, so shared brains ride a battle round-trip like any
  stock NPC. Only the payout verbs (`award` / shop stock+synth) still refuse class rows —
  once per member there would mean N payouts.
- Brain-PRIVATE state (sticky `once`/`cooldown` latches + timers, patrol progress, wander
  state, the one-shot request lanes) migrated into each brain coroutine's own PRIVATE variable
  block (zeroed at spawn = reset for free; one copy per running brain = per member for free
  under a class). It costs no script-vector table and no `gEventGlobal` band bytes; the brain
  ticks its own cooldown timers. Body-shared state (the sel/run protocol, mirrors, targets,
  body-written latches) keeps its addressable homes. v1 (ticker) builds are byte-identical;
  the `~` Flags panel cannot see private latches — the compile report prints each brain's
  block map.
- A `die` dispatched from a brain is now **must-land**: it issues the engine's BLOCKING
  script request (REQSW), which waits until the unit's script level frees — a death that
  triggers while the unit is held by an open talk dialogue or a blocked walk still lands the
  moment it releases, where the old fire-and-forget form would have been dropped silently.
  Routine dispatches keep the non-blocking form on purpose (drop-while-busy is the run-gate),
  each brain blocks only itself, and dispatch bodies are pinned never to carry the blocking
  form (a body waiting on the very level it holds would deadlock). v1 ticker builds keep the
  retrying non-blocking dispatch — one shared ticker must never wait on one busy unit — and
  stay byte-identical.
- The **one-shot family runs INLINE in the brain** (battle / event-once announce / sfx /
  flash / stop_timer / award / shop): the work is global by audit (a battle id, a window, a
  sound, a fade, an inventory edit — never a bare actor op), so it executes directly in the
  brain coroutine instead of being dispatched onto per-member function copies — a class pays
  for ONE copy of each one-shot, and the last per-member body duplication is gone (~13.6KB at
  fort-condor scale). The engine's busy-check is preserved by READING the unit's script level
  before firing: a one-shot that triggers while you hold the unit's talk dialogue open defers
  and fires the moment the dialogue closes — never lost, never mid-dialogue. Looping
  (non-once) variants keep per-member bodies (they hold the unit's dispatch level while
  selected); v1 ticker builds are byte-identical.
- **`[siege]` now compiles onto per-class Seq brains BY DEFAULT** — each ally type and each
  raider group becomes ONE shared brain (`npcs =` class rows), raiders walk their SHARED lane
  at private per-member progress from their stage spawns, and the base's ending theater runs
  inline. Same ratified game (played back-to-back on the acceptance field, and the default
  build is byte-identical to the ratified opt-in build), far smaller bytecode: the central
  ticker collapses ~32KB → ~7KB on the reference siege, with class-count headroom for bigger
  armies. `brains = false` is the escape hatch back to the original central-ticker emission
  (kept golden-pinned) — reach for it if a dense field's entry layout collides with the
  brains' +64 uid band. Class rows also gain `speeds = [...]` — per-member walk speeds
  (mutually exclusive with `speed`), so classed marchers keep their anti-lockstep jitter.
- **The class-approach guard**: a classed `march`/`patrol` with `route = "auto"` now verifies
  at build time that every member has a STRAIGHT walkable leg from its spawn to the route's
  first point — a classed route is one shared program, so that approach cannot be auto-routed
  per member, and a spawn tucked behind a wall used to compile fine and jam in-game. Refused
  loudly, naming the member and the fix.
- Fixed: **`byte_band = "wide"` brings its own 240-flag window** (seated flush under the wide
  byte band, same standalone-only contract). The safe partition had left the blackboard flag
  window at 96, which a condor-scale siege's event-once latch + request lanes exceed under the
  v1 ticker — the shipped siege acceptance field could no longer compile. The wide byte band
  keeps its full measured 770 bytes.

### Added — where a scenery cell's DEPTH comes from: two attribution channels (W6b-2)
- W6b-1 shipped the scenery texel lane **attribution-limited**: 2,385 of 2,572 cells had no `so`
  reader, so the container stated no bit depth and the lane refused them by name. W6b-2 asks whether
  the container states it *somewhere else*. **246 of the 2,385 now carry a depth; 2,139 still do not**,
  and the refusal now says which kind of "no" it means. Every page carries a new `depth_source`.
- **CHANNEL G LICENSES — 57 cells, no key.** New `reskin.page_depth_view` reads the container's own
  `so` records at **PAGE** rather than **UV** granularity: a texture page is 256 lines and an
  addressable cell is 128, so one page word names a **column of two stacked cells**. That is not new
  evidence — it is the same record the lane already ships on, read at the granularity the hardware
  uses, and it is exactly W6b-1's lower-half blind spot fixed as a class. 55 of the 57 are addressable
  only through the per-cell map. They flow through every other gate unchanged: **56 build, 1 refuses on
  a program-VRAM write**. Kept as a SECOND VIEW beside `attribution`'s reader view and never merged —
  the two agree 138/140 overall and **16/18 on the informative rows**, and both rows that could have
  falsified the page predicate did.
- **CHANNEL P DISCLOSES — 189 cells, behind `acknowledge_program_derived_depth` + a matching
  `expect_bpp` — and the ack's live surface is 55 of them, which the refusal says out loud.** Channel P
  states a *depth* and names no CLUT, so an INDEXED (4/8bpp) channel-P cell has no key to render
  against and refuses as `program-depth-no-palette` whatever is acknowledged: **134 of the 189 are
  indexed and not one of them renders** (102 reach that refusal, 32 refuse earlier on a program-VRAM
  verdict). The remaining 55 are 15bpp direct colour, 43 of which clear every other gate. The class has
  its own wording rather than reusing `no-declared-clut`, whose text quotes "the reader's `so` record"
  on a channel whose premise is that no such reader exists.
  New `summons/depth_attribution.py` caches the depth the effect's own id-3 program
  *registers* each page at, recovered by const-folding two independently written disassemblers to
  **238/238 sites and 233/233 values**. It is DISCLOSED and not licensed because **the channel's own
  upgrade trigger fired once and failed in-game**: ef251's program-registered 15bpp page drew a 4-cycle
  "bumper strip" — a 4bpp read. `REGISTRATION-IS-NOT-A-DRAW` and its general form, `THE DEPTH
  COROLLARY` (a stated depth is a *binding-side* fact; the draw can read the same bytes at another
  depth), are carried as constants in the refusal text rather than as docstrings. The ack alone
  **FAILS BY NAME**: it is the author's judgement, `expect_bpp` is what the kit checks it against, and
  a judgement with nothing to check is not a guard. A truthy string still refuses (the literal-boolean
  law).
- **Four new refusals, four different populations, and one of them protects nothing on purpose.**
  `program-depth-no-palette` (above); `program-dual-depth` (22 cells in 10 containers the program names
  at two depths — a class the `so` census could not see); `channel-g-dual-depth` (8 cells whose column
  is bound at two depths — named in no recon dossier, so it is derived live from the container rather
  than cached); and `spill-vs-own-page` (2 cells where every reader binds the *neighbouring* page at one
  depth while this cell's own page is named at another). **Unanimity is the verdict rule; two values is
  a hazard, not a vote, and no acknowledgement lifts one.** The spill class is stated plainly as adding
  **zero** cells to the protected set — both already refuse through the name-every-column gate — and
  existing to carry the reason; a gate asserting otherwise would fail, and the gate that asserts it
  measures the counterfactual (`_EXPORT_BLOCKING` re-run with the class added) rather than an identity.
- **Class-C evidence is now taken at the same granularity as the depth.** `multi_palette` reads the
  CLUT keys the cell's *readers* name — and a channel-G cell has none, so the predicate was false by
  construction across the whole newly licensed surface. 7 of the 57 sit on a column bound with two or
  three different CLUTs (one with three): they now carry the class-C disclosure and `export-art` writes
  their read-only `.as-<clut>.png` alternate renderings, as it always did for a multi-reader cell. So
  channel G's 57 split **49 hazard-clean + 7 class-C + 1 refused on a program write**, not 56 + 1.
- **The depth-unknown refusal stopped saying the container is silent, because for most of the residue
  that was false.** It now names the program-derived depth and its call-site count where there is one,
  says WHICH **CHANNEL H** narrowing applies where the container's own `nClut4`/`nClut8` arity speaks
  (`hint = 4` means "4bpp **or** 15bpp" — a narrowing, not a depth, and it breaks 0 of the 30
  dual-depth ties), and ends with the **residue split**: `246 + 1,278 + 861 = 2,385`, asserted rather
  than quoted. The 1,278 sit in the 222 containers that declare no model at all, whose programs
  register nothing and structurally never could — **the ceiling is structural, not statistical.** The
  refusal offers the acknowledgement path only where there is one: on an indexed channel-P cell it says
  the ack cannot reach it, rather than naming necessary conditions a reader would take for sufficient.
- **`repaint.W6B_REASON` names BOTH depth-unknown populations** — the 2,298 cells that refuse under
  that name on the edit surface *and* the record's 2,139-cell attribution residue — with the arithmetic
  between them spelled out, because the 30 dual-depth cells are a subset of the residue and a flat list
  double-counts them. The gate re-measures the printed number against the derivation instead of
  matching it as a substring.
- **Two channel sets, so no published count moved under a caller that did not ask for the new one.**
  `scenery_surface()` defaults to `CENSUS_CHANNELS` (W6b-1's, byte-for-byte); `scenery_texel_pages()`,
  `texel_page()`, `export-art` and `build` default to `LICENSED_CHANNELS`. The precedent is
  `attribution(include_direct=)`: a parameter, never a second derivation. A channel a caller declines
  to consult is not merely un-adopted — its refusals are not stated either, **down to the reason
  strings**: on the census default a depth-unknown refusal is W6b-1's own text byte for byte, not
  merely its own count.
- **The cached table is RE-DERIVATION-PINNED**, like the program-VRAM id lists before it: new
  `studies/custom-summons/tier-w/w6b2i_gates.py` (I0–I10) re-rolls it from the recon artifacts and
  asserts equality cell for cell, re-derives every count per run, and drives the whole acknowledgement
  ladder through the real build path. Its count pins are also asserted **at import**, so a truncated
  table fails loudly instead of quietly attributing fewer cells.

### Added — paint a summon's texture pages in COLOUR: `--art-lane paint` + `source_paint`
- `summon-reskin export-art --art-lane paint` writes an editable **RGBA render** (`<name>.paint.png`)
  and a marked palette (`<name>.swatch.png`) beside the exact indexed PNG, per creature part and per
  lawful 4/8bpp scenery cell. A `[[reskin.texel]]` row picks the lane with `source_paint = "…"`
  instead of `source = "…"` (naming both refuses). The lane writes **indices only and zero CLUT
  bytes**, so every shipped gate — the region partition, the orthogonality intersection, the span
  gate, the cutout law, the region invariant, the page-cell derivation identity — runs unchanged.
- **THE INCUMBENT LOCK makes the no-op exact.** The container's own index at each texel is the first
  term of the selection order, so an unedited export re-imported through this lane changes **0 bytes
  on 240 of 240 lawful surfaces**, including 100%-ambiguous pages and a 239-way tie. Without it the
  naive nearest rule moves 767,531 texels across 191 of those surfaces — and exactly the 1,844 of
  16,384 on ef251 part 0 that the `rgba` refusal has always quoted. That number is the entire reason
  `rgba` refuses and this does not; `INDEXED_RGBA_REASON` is byte-for-byte untouched.
- **Alpha is the cutout and it is authoritative**, both directions: without that rule a plain 40° hue
  slider punches 502 holes on ef227 part 0 that nobody drew; with it, 0. Partial alpha refuses,
  naming the texel. Determinism is structural — a total order over unique indices, integer arithmetic
  only, no set/dict iteration in any decision path, no floating point at all.
- **The approximation is disclosed per texel**, never refused: `plan` prints a QUANTIZE CENSUS
  (exact / approximated / mean, p95 and worst d², ambiguous, ties, STP changes, opaque black, cutout
  crossings) and `--previews` gains a fourth `error` panel. **No error threshold ships**: a fixed CLUT
  is a small subset of a 32,768-colour cube, so any hue move leaves it — and a hue move is this lane's
  own primary use case. A build whose every texel is maximally wrong still passes every gate, while
  the no-op through the same lane stays byte-exact.
- **New refusal: THE ALTERNATE-SPLIT TIE, with no acknowledge key.** On a class-C cell (one index
  array read through several palettes), an edit whose surviving candidates render as different
  colours in another declared key refuses rather than choosing — 298 of 365 duplicate groups on 11 of
  16 such cells split that way. Edit-scoped, candidate-set-scoped, and structurally unreachable on all
  93 creature pages. Fixes named in the message: paint a colour the swatch marks UNIQUE, or use the
  exact lane. Also new: `acknowledge_quantize`, `acknowledge_recoloured_palette`, `page_sha256` and
  `render_key` manifest guards, an absent-paint-source branch in `verify`, and `--dither`, which
  refuses by name (error diffusion is stateful, so an unedited page would dither and move bytes).
- **Painting onto a row you also recolour has a workflow that works, not only an acknowledgement.**
  When the CLUT half of the same build moves the row a paint row maps onto, the build refuses — and
  its first named fix (build the CLUT half, re-export `--art-lane paint --from` the staged container,
  switch the row on) now *clears* the gate: the export manifest records the whole-container sha256 of
  what it read, so the build can measure that the art really was rendered against the row it is being
  mapped onto. `acknowledge_recoloured_palette = true` is the deliberate second answer, never the only
  one. A refusal that names a fix which does not work is worse than one that names none.
- **`--mint-clut` stays deferred**, now with a shipped `MINT_CLUT_REASON` quoted verbatim at a real
  call site and in the docs. The bare spellings `quantize` and `mint_clut` remain **unknown keys**.

### Fixed — `[[reskin.target]]` and `[reskin]` silently ignored a mistyped key
- The fail-closed unknown-key gate existed on `[[reskin.texel]]` only. Both other tables read every
  key through `.get`, so `acknowledge_shard = true` armed nothing while reading like consent, and a
  misspelt `expect_offset` dropped a derivation guard with no error anywhere — **a guard may only
  ever fail CLOSED**. Both now refuse, naming the key and listing the known ones, through one shared
  key set both loaders consume. The deprecated-but-parsed `acknowledge_texanim` stays a known key.

### Changed — the gEventGlobal safe band is now PARTITIONED (campaign lane vs kit-standing lane)
- Campaign/journey per-member flag windows and the kit's own allocators used to share the safe
  band ungoverned — a `flag_base = 8712` campaign's windows silently overlapped the AUTO
  once-flag bands, the behavior Blackboard, and `[siege]`'s request flags. `flags.py` now owns
  the partition: windows grow up from `FIRST_SAFE_FLAG` and must end below
  `KIT_STANDING_FLOOR` (14664, enforced by the campaign lint at the window validator); every
  kit-standing allocator moved above it (AUTO bands 14664-14863 at width 40, Blackboard flags
  14864-14959, siege requests 14960-14975, named world flags 14976-15007, Blackboard bytes
  1876-1989). Bytes 1990-2005 stay unreserved as the `[[qte]]`/`[[numeric_input]]` `result`
  landing. Deployed content keeps its baked indices until rebuilt; saves are untouched.
- `[behavior]` gains `byte_band = "safe" | "wide"`: the default byte band is campaign-compatible
  (114 bytes, ~11 grouped units); `"wide"` reclaims the historical 770-byte band (bytes
  1220-1989) for standalone-world scale — it overlaps campaign flag windows, so never deploy
  wide-band behavior content onto a save that also plays a campaign. `[siege]` generates
  `"wide"` (a condor-scale siege cannot fit otherwise).

### Added — `behavior lint` catches THE DRAINING-CONDITION LAW (and it caught `[siege]`)
- The selector fires **one branch per unit per tick**, so N `once` branches sharing a gate
  need it to hold for N consecutive ticks. Lint now warns when a stack of them rides a gate
  that can stop holding, names the offending condition, and states the fix (latch the moment
  on the first branch, gate the rest on that flag). Sticky and therefore exempt:
  `flag`/`not_flag`/`any_flag` (unless something `clear_flags`es them), `time_below`,
  `hp_le`, and `counter_ge` on a counter **no `[[behavior.scan]]` feeds** — a scan headcount
  rises and falls, a schedule or kill tally only rises.
- **It immediately found a real fragility in the shipped generator:** `[siege]`'s alarm cue
  and alarm text both rode `any_near`, which drains the moment the raider that tripped it
  dies or steps away — the lines below the cue could silently never fire. The alarm chain is
  now generated latched (cue raises `alarmed`, the rest gate on it), pinned by tests.

### Fixed — a standalone-installed FORK silently lost every fork-donor behavior
- `build_mod` now emits **`ForkDonorPatch.txt`**, the `<forkId> <donorRealId>` map the engine's
  s24–s33 fork gates resolve through. `build --out` already shipped a complete standalone mod —
  DictionaryPatch, BattlePatch, TextPatch, ModDescription, every asset — but this one file was
  written only at deploy time by the repo's `tools/deploy_field.py`. A forked real field
  **installed** rather than deployed from the repo therefore booted with off-mesh exemptions,
  name-keyed overlay occlusion and scroll player-binds all silently off: it built, it booted, and
  it looked subtly wrong with no error anywhere. Novel fields were never affected (no donor → no
  file, and none is emitted now either).
- Installing into a folder that already holds another fork no longer drops that fork's mapping
  (`--preserve-existing` gained the same foreign-line merge `DictionaryPatch` already had).
- An **editable** campaign member now records `[field] source_field`, so it too carries its donor
  through a standalone `build --out` — and it completes the pairing its `text_block` already
  assumed (`donor_block_for` / `lint_text_block` read that key to grant the donor's own block).

### Added — `ff9mapkit deploy`: reversible single-field install (no repo needed)
- New `deploy` verb (alias `deploy-field`) installs ONE `field.toml` into a **dedicated** mod
  folder (`FF9CustomMap-<name>` by default). SAFE BY DEFAULT: lints and prints the plan, touching
  nothing until `--apply`. Snapshots any existing folder, then writes a revert script that either
  restores the snapshot or removes the folder the deploy created.
- Runs the same guards as `deploy-campaign` against the built dist — EVT/FBG name collisions and
  GLOBAL-EventDB id collisions abort (`--allow-name-collision` / `--allow-id-collision` override),
  text-block shadowing warns.
- Pointed at a SHARED folder holding other fields it **aborts** rather than unregistering them
  (`--allow-drop` overrides): a single-field install owns its folder and replaces it wholesale.
  Iterating many fields into one shared folder stays the repo dev loop's job.
- This is the installed-copy twin of `tools/deploy_field.py`. That script stays repo-only and
  unchanged — its sandbox id-forcing, `.ff9deploy.toml` resolution and prior-id auto-revert are
  dev-loop concerns with no meaning on a single-game install.
### Added — Behavior ARCHETYPES: stamp a whole proven tree (rung D, first slice)
- The Behavior tab's cast rail (and its no-behavior guide) gained **＋ Archetype…**: pick a
  proven tree, pick a named `[[npc]]`, and the unit is seated in one undo step — **sentry**
  (announces once and raises `alarm` when the player closes, chases from mid range, walks a
  minted beat), **patroller** (die guard + beat), **civilian** (bolts from the player to
  refuge points, strolls a wander box at home). Sentry/patroller mint a closed 4-point beat
  marker around the post (220u legs — clear of the ~192u actor-jam spacing; names dedupe)
  with `route = "auto"`, so jammed legs heal at build; shape everything afterwards with
  Stage edit's drag handles. Every archetype binds against `player`, needs no second unit,
  and is CI-fenced by a real dry-compile of the stamped document.
### Added — `examples/siege/`: the shipped `[siege]` example (+ two lint false positives fixed)
- A whole tower-defense minigame as a bundled example: a **novel** field on **stock Memoria**
  (no donor, no engine patches) that lints, builds offline with the generated placeholder art,
  and shows the `[siege]` surface end to end — waves, priced hire pools, the war council, the
  payout, and the theater dials. `examples/README.md` and `docs/FORMAT.md` point at it.
- Writing it exposed **two lint false positives that fired on every `[siege]` field**, both now
  fixed: a generated hire row's `requires_flag` reads a pool's `hireable` gate, which the
  compiled TICKER publishes rather than an `[[event]]` (new `behaviortoml.published_flags`,
  sharing the deterministic two-pass `siege.resolve_hireable` uses); and **pooled units are
  parked off-play by design** (the ARMOURY idiom), so the placement check no longer calls
  their 9000-band seats a misplacement. The example linted 10 warnings before, 1 advisory now.

### Added — `[siege]` per-siege announce theater: THE WAVE HERALD
- A siege's waves used to arrive in **silence** — the one moment a player most needs told.
  `text_waves = [...]` (one cry per wave, `""` skips a wave) and `wave_sfx` now herald each
  arrival off the wave counter, cue first then line. Because that counter is **monotonic**,
  the cries ride the event-Once lane straight (the draining-condition law's exemption), and
  the `counter_ge` gate means a busy tick can never swallow one.
- `alarm_sfx` cues the breach alarm the same way, and `text_alarm` now accepts a **list**,
  staging like the ending texts. A siege declaring none of these emits the proven shapes
  byte-for-byte — one plain alarm, no wave branches (regression-pinned). Cast-proven:
  "wave heralds land, sounds read fine."

### Added — `behavior lint` catches THE CLOCK-COUPLED BATTLE LAW
- A field with a `timer` that fires a `battle` now has that scene's own AI read from the
  install and scanned for `B_SYSVAR[17]` (= `TimerUI.Time`); a hit warns that the scene
  **ends itself when the clock reads 0** — the Festival of the Hunt rule, which lives
  inside the battle script, and which killed the REDOUBT's loss battle for a full playtest
  round. New `battle.battleai.reads_timer` / `scene_reads_timer` (a conservative scan of
  function bodies for the `0x7A 0x11` operand, so stray container bytes can't trip it).
- Deliberately a WARNING: the same design is correct once the clock is stopped, so it goes
  quiet when the behavior uses `stop_timer` anywhere (`[siege]` is quiet by construction),
  when the field has no timer, and when the scene can't be read — an unreadable scene is
  reported as unknown, never assumed safe.

### Added — fight theater: strike clips, hit cues, and the death beat (theater rung E)
- `swing_at` / `engage` take `anim` (a one-shot clip on the striker) + `hit_sfx` (the impact
  cue), fired on the DAMAGE tick — inside the interval gate, never per frame. The clip is
  fire-and-forget (no `WaitAnimation`), so a strike stays interruptible and a looping clip
  can't wedge the swing loop.
- `die` takes `anim` + `linger`: the long-standing "instant vanish" becomes a collapse —
  active drops first (the corpse is inert immediately), the clip plays once and holds its
  final pose, then the body vanishes after `linger` frames. Cast-proven over five rounds,
  each a distinct mechanism, now written up as **THE FIELD-ANIMATION LAWS** in BEHAVIOR.md:
  a blocking body must hold its dispatch level; a different form is a different skeleton;
  never `WaitAnimation` in a level-4 async body; a one-shot is a LAYER (it ends → reverts to
  the stand clip, and a blocked walk's clip overrides it → install as stand+walk); and it
  must then FREEZE AT END (`SetAnimationFlags(1, 0)`) or a stand clip loops it forever.
- **THE OWN-CLIP LAW, now enforced at the call site:** `anim` takes a gesture NAME resolved
  against that unit's own model, and a foreign name is a lint error listing what the model
  owns. Field rigs are not battle rigs — `GEO_MON_F0_MUU` owns only locomotion + `jump` and
  `GEO_MON_F0_FFG` adds `howl_*`; there is no attack/death clip to borrow. Raw ids bypass
  the lookup.
- **⚠ THE CROSS-FORM CLIP TRAP (in-game):** resolution is **same-form only** (new
  `catalog.own_form_gestures`), not the `(group, token)` join — **a different FORM is a
  different SKELETON**. The CSO token's `attack_cid_*` exist only in the F3 form, and one on
  a `GEO_NPC_F1_CSO` rig renders the model twisted upside-down; cross-form names are now
  refused with the offending clip named. Within a token family the forms own wildly
  different sets (F3 = attacks + `hiza_*`, F0 = `hiza_*` only, F1 = neither, F4 = almost
  nothing), so some units honestly have no clip.
- **Fixed — a dying unit kept acting:** the `die` body never held the dispatch level, which
  was harmless while it was instantaneous but let the ticker keep dispatching the unit's
  other bodies (its swings) once the death beat made it block. It now holds the level and
  never releases it.
- `[siege]`: per-class `anim` / `death_anim` / `linger` + a siege-wide `hit_sfx`. A siege
  with no theater dials emits the proven shapes byte-for-byte (regression-pinned).

### Fixed — the loss battle dying on entry: THE CLOCK-COUPLED BATTLE LAW
- `B_SYSVAR[17]` **is** `TimerUI.Time`, and real battle AI reads it: the Festival of the
  Hunt scenes (id 35 + the `LB_E080x` family — what a Lindblum-plaza fork borrows as its
  donor-native fight) run `B_SYSVAR[17] B_NOT → RunBattleCode` end, terminating themselves
  the instant the countdown reads 0. A siege's ending theater takes seconds, so a late
  loss let the clock hit 0:00 before the `battle` fired and the fight ended the moment
  combat started — nothing wrong in the generated script. New `stop_timer` behavior verb
  (`RunTimer(0)`, needs a field `timer`), and `[siege]` now freezes the clock at the TOP
  of its loss lane (above the sting and the staged text) and on the rout. Diagnosed with
  `ff9mapkit battle-ai` — verify any scene a timed field fires. Cast-proven: "the fight
  works now, clock froze."

### Fixed — the `[[qte]]`/`[[numeric_input]]` result caps clear the nameplate words
- The extended-nameplate band claimed gEventGlobal bytes 2006-2017 as live overworld
  visited state (the explored words), but the modal `result` caps still read 4..2016 —
  the reserved-region walk already refused 2005-2016, so the caps promised offsets the
  validator then rejected, and the QTE suite's own pinned example (`result = 2006`) sat
  on the first explored word. Both caps now derive from one owner,
  `flags.RESULT_WORD_CAP` (2004, flush below `NAMEPLATE_EXPLORED_FLOOR`), so a future
  floor move carries them along; docs and error messages updated, and `lint_flag_bands`
  regression-pins that a result word in the nameplate words is named as such.

### Fixed — the behavior Blackboard byte band clears the reserved heap top
- The compiler's blackboard allocator handed out gEventGlobal bytes 1220..2040 linearly
  with no reserved-region guard — but the top of that range is live state: the nameplate
  explored words (2006-2017, save-persistent overworld visited bits), the `[[qte]]`
  scratch, the netsync co-op cells (engine-written every frame under co-op), and the
  choice mask (2040). A field needing ~786+ blackboard bytes silently allocated into all
  of it. The ceiling is now `behavior.BYTE_END_DEFAULT` (2005, derived from
  `flags.NAMEPLATE_EXPLORED_FLOOR` so a floor move carries it), the sibling of the
  `RESULT_WORD_CAP` fix above; overflow stays a loud build-time `BehaviorError`. The
  measured swarm wall moved with it (~5 swing pairs per unit at 40 units, was ~6 — the
  6th only ever fit inside the reserved bytes), and a regression test exhausts the band
  proving every handed-out word clears `flags.is_reserved`.

### Added — the Behavior tab AUTHORS ON THE STAGE (rung C)
- **Stage edit** (the ✥ toggle): every writable point on the stage grows a drag handle —
  unit posts, the player spawn, patrol/march/flee route points (a point that is a NAME
  reference moves the NAMED marker/NPC, never a silent literal copy), wander/scan centres,
  `near_point` centres — and the selected unit's engagement rings grow a resize grip (the
  radius dial, floored at 16u). One drop = one labeled undo step; right-click a route point
  to insert (lands on the leg's midpoint, ready to drag) or delete (2-point floor). Guides
  while you drag: the world compass in the layout probe's own words (+z back ▲ · −z front/
  camera ▼ · +x east ▶), the ~192u actor-jam spacing ring around a dragged post, and a live
  coordinate readout.
- **Sweep routes** (the Instruments' WALKABILITY section): the `behavior lint` walkability
  lane painted in place — every route leg swept against the field's walkmesh (an OFF-MESH
  sub-segment draws in error with a ✕ at the exact named spot; a wall-hugging leg in warn
  dashes) plus the chase/wander pursuit families (worst position-pairs drawn with the
  blocked rate). The findings text is the CLI's word for word. Two truths, stated on the
  button: the walkmesh comes from the SAVED file, the geometry from the open document; the
  first press is the only disk read, after which every committed edit re-judges on the warm
  mesh, debounced, on a worker.

### Added — staged win/lose text (`announce` delay/sustain + `[siege]` list texts, theater rung D)
- `announce` (and `announce_npc`) grew `delay = <frames>` — hold the dispatch level
  SILENTLY before the window opens (the staged-text primitive: a chain of once-announces
  on one monotonic flag pages like a cutscene, each delay the previous line's read time) —
  and `sustain = <frames>` (hold after the open, so a line is read before a queued
  `battle` takes the screen). Same level-holding law as `sfx`/`flash`.
- `[siege] text_win` / `text_rout` / `text_loss` now also take a LIST of lines, paged at
  `text_pace` frames (default 120). Win/rout aftermath lines page AFTER the proven
  cry → purse → jingle beat; loss lines page PRE-detect (the sting idiom scaled to text),
  the last line sustained before a `loss_battle`. Flashless staging grows `routed` on the
  rout detect so win stages can tell the endings apart. Plain strings keep the proven
  single-window shapes byte-for-byte (regression-pinned).

### Added — the `sfx` + `flash` behavior verbs + `[siege]` win theater (theater rungs A+B)
- `do = { sfx = <id> }` (+ optional `bank`) plays one sound-effect cue from a behavior
  branch — `RunSoundCode3` (0xC8) with the exact bank + pan/volume triple the kit's
  treasure chest plays in-game (bank 53248; ids via `ff9mapkit sfx-list`). Once-wrapped it
  rides the event-Once lane (fire-and-release — the purse-fanfare shape, gated on the same
  monotonic flag as an `award`); bare, it plays at dispatch and idles while selected (a
  bare `announce`'s no-spam shape). Lint checks id/bank ranges; unknown option keys refuse.
- `do = { flash = [r, g, b] }` (+ optional `pause` frames) washes the screen to a colour,
  holds a beat, and releases — stock's ADD-channel `FadeFilter` (0xEC) flash idiom, field
  682's exact `(0,24,white) → Wait(25) → (1,16,black)` pair. THE FADE-CHANNEL LESSON
  (REDOUBT round 2): `mode & 2` = the SUB filter, and SUB toward white is the stock warp
  fade to BLACK — a flash must ride the ADD channel or it reads as a field transition.
  Same once/bare stances as `sfx`; queued one-shots fire when the body releases.
- `[siege]` grew the win-theater dials `win_sfx = <id>` and `win_flash = true | [r,g,b]`,
  choreographed on THE REVEAL BEAT (round-3 playtest: the win cry opening as the white-out
  starts fights it): with `win_flash`, the DETECT branch carries the wash and the cries
  move below it — the wash body holds the base's dispatch level, and the request lane
  fires on run==0 in ladder order, so cry → purse → jingle land on consecutive ticks
  right at the release. Without `win_flash`, the proven announce-on-detect shape is
  byte-unchanged. Win-lane only by design: a loss cue on the base would race its
  die-on-`lost` `TerminateEntry`, so a loss keeps its own drama (the cry / the battle).
  Docs: BEHAVIOR.md, FORMAT.md; bench: REDOUBT (30421). All three rounds
  cast-proven: rung A ("victory sound fired once, nothing on defeat"), the wash
  ("white wash works now, pause feels right"), the reveal beat ("the beat landed").
- `[siege] loss_sfx = <id>` — the loss sting, via THE PRE-DETECT STING: an event-Once
  branch holds selection until it delivers, so seated between die-on-`lost` and the loss
  detect it is guaranteed to ring before the cry / the `loss_battle` transition / the
  base's collapse — no watcher unit needed, the reveal-beat serialization pointed the
  other way. (`hp <= 0` is monotonic — swings gate on target hp > 0 — so the stacked
  once-branches ride the draining-condition law's exemption.) Round 2 added the `sfx`
  verb's `sustain = <frames>` option and gave the sting ~1s of it: the event-once lane
  guarantees ORDER, not DURATION — without sustain the sting got one ~33ms frame of air
  before the boss battle took the audio (the round-1 playtest). Cast-proven: "the sound
  played then battle fires. it was a good defeat noise" (1942's timbre confirmed).
### Added — the texel repaint reaches a summon's SCENERY, at all three colour depths
- **TIER W rung W6b-1** (`studies/custom-summons/tier-w/W6b-SCENERY.md`): `summon-reskin`'s texel
  lever could only repaint a summon's *creature* pages. It now reaches the effect's own **scenery** —
  the sky domes, fire fields, ground planes and energy rings a cinematic ships with itself.
  `export-art --ef N` emits those cells too, and `[[reskin.texel]]` names them
  **`cell.s0.x704_y256`** (writer, then the VRAM cell), beside the creature lane's `tex.part0`.
- **Three colour depths, dispatched on what the container itself declares** — never on the shape of
  the PNG you hand back, so a wrong depth is a refusal instead of a differently-shaped picture that
  happens to pack to the right byte count:
  - **8bpp and 4bpp** are indexed PNGs, exactly as the creature lane already was. A 4bpp cell's PNG
    carries **one byte per texel with values 0..15** — never Pillow's 4-bit mode — so no PNG bit-order
    convention can reach the container, and an index above 15 refuses rather than being masked into a
    different, plausible colour.
  - **15bpp direct colour** ships as a pair: `<cell>.png` (RGBA8 — the colour is authoritative, the
    alpha is a *cutout flag* that is checked but never read back) plus **`<cell>.stp.png`**, a
    one-bit-per-texel sidecar carrying the hardware's blend flag. Both files are the format: a hole
    and a "black, but blended" texel are different values that look identical on screen, so one alpha
    channel structurally cannot carry both. A missing sidecar refuses.
- **New guards, both stated by you and checked against the container**: `expect_bpp` (the same
  `0x4000` bytes are 256, 128 or 64 texels wide at 4 / 8 / 15 bpp, so this is the one number that can
  be wrong quietly) and `expect_cell`.
- **Four things that used to be flat refusals are now remedies you can discharge**:
  - a cell **uploaded by more than one writer** builds once you name *every* writer with its own art
    and say `acknowledge_cotransform = true`. There is deliberately **no "same art for all writers"
    shorthand** — across the whole stock corpus no two writers of a cell hold the same bytes, so a
    broadcast key would be the tool asserting something the game's own data denies;
  - a model whose **picture is wider than one page** builds once you name every cell it reads and say
    `acknowledge_spill = true`; a read-only stitched `spill.<geom>.png` preview ships beside the
    editable cells so you can judge the whole picture while editing the pieces it is made of;
  - a cell **shown through two different palettes** is editable in one of them, with every other key
    written out as a NAMED read-only alternate view of the same bytes — an author who never learns
    the second key would tune a colour they cannot see;
  - a cell **read by several models** builds, and the report NAMES the other models rather than
    letting one edit change two things silently.
- **What still refuses, and why it says so by name.** Most of a summon's scenery is unaddressable for
  a reason no feature fixes: **93 % of scenery cells have no model in the container that samples
  them**, so the file never states what colour depth they are, and a statistical guess was built,
  tested and thrown away (it agreed with the truth 54.5 % of the time on a three-way choice). Those
  cells refuse **by name, with that measurement**, and so do: a cell two models read at *different*
  depths; the containers whose own effect program re-uploads VRAM at run time (a repaint there is a
  lost edit with no symptom); and a model reading a column nothing in its container uploads. Running
  `export-art` lists every refused cell and its reason, and the emitted scaffold prints them as a
  commented block — the refusals are most of the surface, so they teach rather than merely omit.
- **A real gap closed while doing it**: a scenery repaint used to run with the container's page-block
  header and rect table *ungated*, where a mis-seek would have silently re-aimed the whole page map
  while everything still parsed. Both are now protected on every build, and the map is **re-derived**
  from the patched bytes and compared, not merely byte-checked. Docs:
  [`docs/SUMMONS.md`](docs/SUMMONS.md#the-scenery-texel-lane-w6b-1),
  [tutorial 14](docs/tutorials/14-summon-reskin-rescore.md#repainting-a-summons-scenery).

### Changed — five stock summons that could not be reskinned at all now can (the TEXANIM read)
- **TIER W rung W7** (`studies/custom-summons/tier-w/W7-TEXANIM.md`): five stock summon containers —
  **ef038 (Shiva)** and **ef177 / ef493 / ef494 / ef495 (Carbuncle ×4)** — carry a *texture-animation*
  table that `summon-reskin` refused to edit, because nobody had read its format and one of the things
  it might have been doing (swapping the creature's palette mid-cast) would have made a recolour
  pointless. **The table is read now, and it does none of those things**: it copies a small rectangle
  of palette *indices* from a spare strip into a live window inside one creature part's own texture
  page. It cannot change a palette, and on the PC build nothing plays it at all. So:
  - **a creature recolour on those five effects now BUILDS, with no acknowledgement key** — the whole
    class was previously unreachable;
  - **a scenery recolour on them needs no key either.** `acknowledge_texanim` is now a **deprecated
    no-op wherever the table decodes** (that is: on every stock container): it is still accepted for
    one release so existing specs keep building, it is reported when used, and `scaffold` no longer
    emits it. Delete the line when you next touch a spec. On an armed table the reader *cannot*
    decode, the key keeps its original pre-W7 meaning and is still **required** for scenery;
  - **a texel repaint on those five now builds too** — a whole-page repaint with no key, and a
    *localised* one once your edit **reaches** every rect of each animated clip family (the check is
    at least one changed texel per rect — a dense repaint passes in practice, a sparse remap can
    honestly miss a rect and refuse). If you repaint an animated window and leave the frames it swaps
    in untouched, the build refuses with a **work order**: the clip, the rects you painted, and the
    exact rects you left stock. `[[reskin.texel]]`
    gains `acknowledge_texanim_frames = true` (a literal boolean) for a deliberately asymmetric strip.
- **The authoring readouts now print the decoded table** instead of `TEXANIM ARMED (116 bytes)` —
  `scaffold`, `plan`, both lanes' derivation reports **and `export-art`** (report, manifest and the
  emitted texel scaffold) list each clip's part, frame count and rect, plus the protected rect set a
  repaint has to respect — visible *before* you paint, not as a later refusal. The opaque byte count
  was the reason the old refusal could not be acted on.
- **New `summons/texanim.py` — a READER, deliberately with no writer.** It refuses rather than
  guesses: a region whose three sub-arrays do not tile it exactly, whose offsets leave it, or whose
  rects leave the part's own page does not decode — and a table that does not decode is treated
  exactly as it was before this release, per scope: a creature target refuses outright, a scenery
  target needs `acknowledge_texanim`. The lift is conditional on a *successful
  parse*, so an unknown container shape degrades to the old behaviour instead of silently passing.
- **New hard rule, enforced in both lanes at the point of the edit:** the texanim region is never
  resized, relocated, zeroed or rewritten, and `firstBlock` is never edited — the loader keys a real
  decision on that comparison. Every `summon-reskin` build (recolour or repaint) now asserts the
  region came out byte-identical and reports the verdict in `plan`/`describe`.
- **27 new kit tests** (`test_summon_texanim.py`, plus the inverted and split pins in
  `test_summon_reskin.py` / `test_summon_repaint.py`): the decoder's round trip is byte-identical on
  every armed region and on synthetic fixtures, `parse` never raises across all 372 stock containers,
  and the corpus census (which effects are armed, how many clips, which part, and that the four
  364-byte tables are byte-identical — one Carbuncle shipped as four ability rows) is re-measured from
  the containers rather than asserted from a constant. Docs:
  [`docs/SUMMONS.md`](docs/SUMMONS.md) (the texanim sections in both lanes),
  [tutorial 14](docs/tutorials/14-summon-reskin-rescore.md#the-texanim-table--five-summons-that-are-no-longer-off-limits).
  **Cast-proven in-game, both ways**: a recoloured Shiva reads magenta across her whole cast, and a
  marker painted into the animation's spare frame strip never appears — the animation really is
  dormant on the PC build, confirmed on a 60 fps capture, not only in the disassembly.

### Added — `summon-reskin` gains a second lever: the TEXEL REPAINT (`export-art`, `[[reskin.texel]]`)
- **TIER W rung W6a** (`studies/custom-summons/tier-w/PLAN.md`): `summon-reskin` grows a second
  edit lever alongside the CLUT recolour above — a texel repaint that rewrites the palette INDICES
  themselves, so it can move a shape, an edge, a silhouette, which a recolour structurally cannot.
  Landed for **creature texture pages only**, the one texel class corpus-wide free of every known
  hazard (single-writer 24/24 packages, 0 VRAM-cell and 0 file-span collisions against every
  scenery/id-9 page over 93 pages, uniform 8bpp). Scenery pages refuse by name — co-transform /
  same-bytes-two-bindings / u-spill / 15bpp — deferred to a later rung (W6b).
- **New `summons/repaint.py`** (1,621 lines) — consumes `reskin.py`'s own derivations
  (`creature_pages`, `PaletteMap`, `texanim_region`, a new `partition` parameter on `_regions`)
  rather than re-deriving them. The format of record is a **P-mode indexed PNG** — pixels ARE the
  palette indices, the loaded palette is display-only (the container stays the palette authority;
  this lane writes zero CLUT bytes), `tRNS` marks the cutout entry — measured byte-identical round
  trip **93/93** across every stock creature page in every one of the 24 decodable packages; an
  RGBA export is refused by name with the measurement that rules it out (an identity round trip
  that paints nothing already moves 1,844 of 16,384 texels on ef251 part 0, because 8.31% of the
  corpus's palette entries duplicate the full 16-bit word, STP included). Ships THE CUTOUT LAW (an
  index crossing the palette's one alpha-0 entry, in either direction, refuses unless
  `acknowledge_cutout_reshape = true`, a literal boolean), an unconditional TEXANIM refusal on the
  five armed creature packages (ef038/177/493/494/495 — no key lifts it, unlike the CLUT lane's
  scenery-only escape hatch, because there is no scenery half of a texel edit to fall back to), a
  CO-TRANSFORM collision gate measured per target rather than assumed, the region partition
  INVERTED for this lane (the CLUT strip gated byte-identical instead of the texel pages, via a new
  `partition=` argument on `reskin._regions` — one function, two partitions, never a second copy
  that drifts), and a dead-pad census reported, never fatal (only 64.0% of the corpus's creature
  texels are ever sampled by a face — 975,202 of 1,523,712).
- **`export-art` — a new `summon-reskin` action**, registered on the reskin lane only: decodes
  every creature page to its paintable PNG + a `<part>.coverage.png` UV overlay (green hatch = the
  never-sampled pad, rasterised from the container's own uv pools, corner-included so a
  one-texel-thin face still lights its own texel) + `art.manifest.json` (the stock sha256 drift
  guard + every page's derivation) + a guarded `texel.scaffold.toml`, under the same local-only
  root every summon art-export already refuses to write outside of.
- **Composes with the CLUT lane in one container, one ledger, one revert** — a spec may carry
  `[[reskin.target]]`, `[[reskin.texel]]`, or both; with both, `build` recolours first and hands the
  patched bytes to the repaint, and the composed self-check proves the two halves' changed-offset
  sets are disjoint rather than asserting it. **`summons/reskin.py`** gains the matching hook in
  reverse: `ORTH_REBUILDERS["repaint"]`, so a CLUT-only spec can also name a texel sibling and prove
  the same disjointness from its own side. **`cli.py`** gains the `export-art` action wiring and the
  one-spec composed build/plan/verify/deploy/revert path, staged by whichever lane owns the
  resulting artifact.
- **73 new kit tests** (`test_summon_repaint.py`) — every refusal named above ships with its own
  test, plus install/corpus-gated acceptance: the 93/93 indexed round trip and the 0-collision
  census over the real 24-package corpus (via the kit's own `creature_texel_pages`), `export-art`
  end to end against ef227 (6 pages, 65,267 covered texels reproduced exactly), and — THE PROOF —
  an offline composed build that rebuilds the CLUT lane's cast-proven ef227 spectral-mist reskin
  (`sha 7fef205f…`, the artifact the owner already judged in-game — re-pinned and still
  byte-identical after this rung, alongside Phoenix ef211 and Madeen ef251) and splices a
  procedural brand onto part 0's wing on top: **4,832 CLUT bytes + 1,036 texel bytes changed, zero
  cutout flips, zero dead-pad bytes, the two halves' changed-offset sets disjoint by construction
  and gated so** — composed `sha 353f7867…`. An in-game cast of this artifact has not run yet; the
  offline gates are green and the artifact is staged for one.
- Docs: [`docs/SUMMONS.md`](docs/SUMMONS.md) (the texel-lane section — the `export-art` workflow,
  the `[[reskin.texel]]` schema, the indexed-PNG format of record, THE CUTOUT LAW, the
  unconditional texanim refusal, the dead-pad report, and an honest W6b deferral naming the
  scenery hazards), [`docs/FEATURES.md`](docs/FEATURES.md) row,
  [tutorial 14, Part C](docs/tutorials/14-summon-reskin-rescore.md#part-c--repaint-its-texture-the-texel-lane-reskintexel),
  [`../SETUP.md` §7](../SETUP.md#7-cli-command-reference).

### Added — `summon-reskin` / `summon-rescore`: recolour and reframe a STOCK summon in place
- **Promotes the TIER W study** (`studies/custom-summons/tier-w/`) into two first-class CLI verbs
  that edit a stock FF9 summon's OWN container bytes — no donor swap, no new model, unlike the
  `[[summon]]` transplant lane. `summon-reskin` is a CLUT recolour: the creature's palettes AND the
  effect's own scenery (THE EFFECT-OWNED SCENERY LAW — a summon's cinematic ships its own ground/
  sky/fire-field, drawn on its own schedule, not the arena it's cast in), rotated in HSV and spliced
  back at the exact same file offsets, with `0x0000` held byte-exact and the transparency bit
  carried, never recomputed. `summon-rescore` reframes a shot's pose/focal distance on the same
  id-2 camera-archive format the battle engine's `camera_codec` already round-trips byte-identical
  across all 372 stock effects, with every duration and the container's byte length untouched (the
  camera and the effect program are two clocks the original author kept aligned; a content rescore
  moves neither). Both climb one shared six-verb ladder — `scaffold | plan | build | verify | deploy
  | revert` — where `scaffold --ef <id>` reads ANY stock summon out of the user's own install and
  emits a fully guarded, commented spec toml with every knob at identity, and `deploy`/`revert` write
  through / undo a write ledger straight into a resolved mod folder.
- **New `summons/camera.py`** (692 lines) — the camera extractor + adapter + read-out, carrying the
  id-2 extra-sector correction and the Code frame-word high-bit correction. Deliberately ships
  WITHOUT the study's tier-R state-machine recovery (a full MIPS disassembler + annotator, ~4,650
  lines + a 165 KB data file the corpus proved is advisory-only — one "reframe budget" column);
  `machines=()` is the default everywhere, matching the study's own `--no-phases` mode.
- **New `summons/rescore.py`** (1,451 lines) — the pure content-rescore engine: the three hard
  constraints enforced at the call site (no duration edit, no byte-length change, the frame word's
  undecoded high bits survive by never being written), THE THREE-SEQUENCE TRAP, and THE DYNAMIC-OP
  DISCLOSURE gate — **324 of 372 stock effects** carry a runtime-chosen `PLAY_CAMERA arg2=3` camera
  op whose reachable blocks are absent from the container entirely; ef227, the effect this lane was
  first hand-proven on, was the zero-op outlier and its offline completeness claim does not carry
  past it.
- **New `summons/reskin.py`** (2,577 lines) — the pure whole-set recolour engine, generalised past
  the one hand-tuned effect: every palette span DERIVED (never tabulated) off a container's own
  id-0/id-4 headers, `so`-record attribution replacing a hand-authored SHARED table, THE TEXANIM
  GATE (creature scope refused outright on ef038/177/493-495; scenery needs
  `acknowledge_texanim = true`), multi-writer/dual-depth CLUT-cell detectors, and a MEASURED headroom
  gate (46 of the corpus's 93 creature CLUT rows peak at the 5-bit ceiling — ef227 was the one
  effect that happened to have headroom to spare, and "stock leaves headroom" was never a law).
- **New `summons/ledger.py`** (267 lines) — the write/backup/readback/revert accumulator both edit
  lanes share, a strict superset of the transplant lane's own `_Ledger` (`summons/deploy.py`, left
  as-is — a documented, one-directional duplication, not a silent fork); a `ModFileList.txt` is
  appended to and never created, and every emitted revert script is `--root`-rebasable.
  **`summons/container.py`** gains `parse_directory` / `Op`+`parse_op_stream` / `scan_geom`+
  `Geom.end` (ported from the study's disassembly-only `ef_container.py`, folded onto the kit's own
  parser rather than duplicated into a second one). **`battle/camera_codec.py`** gains public
  `parse_camera`/`serialize_camera`/`split_code` aliases over its existing underscored functions (the
  battle round-trip tests stay green by construction). **`config.py`** gains `resolve_mod_folder()` —
  the documented `--mod-folder > $FF9_MOD_FOLDER > .ff9deploy.toml > FF9CustomMap` precedence,
  implemented once and used by these two new verbs (the existing `summon-import`/`summon-deploy`
  still carry the literal-default subparser trap this promotion's own regression tests pin down;
  retro-fitting them is a separate decision).
- Docs: [`docs/SUMMONS.md`](docs/SUMMONS.md) (the full spec-toml schema for both lanes, every
  refusal, and the laws behind them in house voice — THE TEXANIM GATE, THE SATURATED-RAMP LAW +
  the TWO-LOBE refinement, THE EFFECT-OWNED SCENERY LAW, THE ADDITIVE-COMPOSITING COROLLARY, THE
  SILENT-FALLBACK LAW), [tutorial 14](docs/tutorials/14-summon-reskin-rescore.md), the
  [`FEATURES.md`](docs/FEATURES.md) row, [`SETUP.md` §7](../SETUP.md#7-cli-command-reference).
- **233 new kit tests** (`test_summon_reskin.py` 81, `test_summon_rescore.py` 93,
  `test_summons_camera.py` 43, `test_summons_container.py` +16), pure-logic + hand-built synthetic
  containers that run on every CI pass with zero install/corpus, plus the CLI's own registration and
  `argparse.SUPPRESS` root-flag-survival regression tests. Every refusal named above ships with its
  own test, and the build path is additionally held to install-gated byte-identity acceptance tests
  against the study's own cast-proven artifacts — `summon-reskin`'s covers all three reskin
  artifacts (Bahamut ef227, Phoenix ef211, Madeen ef251); `summons.rescore`'s covers Bahamut ef227's
  rescore at module level; and the Phoenix ef211 rescore (`7979566f…`) is pinned end-to-end through
  `summon-rescore build` in the CLI acceptance suite. All four artifacts the promotion's design
  brief named as the acceptance bar are wired to tests.
- Grounded in TIER W (`studies/custom-summons/tier-w/PLAN.md`): rungs W2–W4 cast-proven in-game on
  Bahamut ef227 ("worked as described" on every judged cast — reframed, retimed, whole-set
  recoloured), then W5 generalised every tool past that one hand-tuned effect and cast-proved all
  three levers a SECOND time on effects never hand-tuned against — Phoenix ef211 (scenery recolour +
  camera reframe, after THE ADDITIVE-COMPOSITING COROLLARY corrected a first key that read stock in
  its own cast) and Madeen ef251 (creature recolour). The study's own scripts
  (`reskin.py`/`rescore.py`/`summon_camera.py`) now shim onto this kit surface rather than
  duplicating it.

### Added — the Behavior tab EDITS (rung B: the ladder is writable)
- The ladder's rows grew move-up/down (the priority edit — first-match-wins means order IS
  the program), Edit, and Delete; the unit bar adds branches and removes units; the cast rail
  (and the no-behavior guide) gained **Add unit…**, seating a minimal legal tree (death branch
  + `hold_post` fallback) on any named `[[npc]]`. Edit opens the **branch editor**: the branch
  as its own TOML fragment — exactly the text the chips render — with When/Do insert menus
  generated from the compiler's verb tables and a live readout (parse errors, then
  `validate()`'s own words over the applied copy, then the quiet go-ahead). Apply writes into
  the open document through the Workspace's real undo (one labeled step per edit; Ctrl+Z lands
  back on the Behavior tab), dirty-dots the member, and re-renders ladder + stage + problems.
  A new inert branch (`flag = "never"` guard) opens ready to shape.

### Added — the Workspace **Behavior** tab (read-only, rung A)
- A new Author-group tab rendering the open field's `[behavior]` block: the CAST rail
  (units / groups / pools / counters, tables, schedules, scans, HUD strips), the selected
  unit's LADDER (branches as guarded priority rows in TOML order — the compiled semantics —
  with decorator chips and the required fallback labeled), and the STAGE (posts, patrol/march
  routes, flee refuges, scan/wander boxes, and the selected unit's engagement radii drawn on
  a zoomable canvas in the layout probe's +z-up frame). The Instruments column docks into
  the shell's INSPECTOR while the tab shows (the ladder keeps the doc's width): the
  compiler's own `validate()` problems live, and a **Compile (dry)** button runs the real
  `behavior compile` lane off the saved file on a worker thread — blackboard map, byte
  histogram, and public/pool flag indices with copy-ready `set_flag = [N, 1]` rows. Fully
  read-only: editing stays in the Editor form (rung B is the ladder editor). Vocabulary is
  derived from the compiler's own verb tables, so new verbs render with zero GUI changes.
  Charter: `studies/behavior-trees/GUI-VISION.md`.
### Added — `[siege]`: the fort-condor tower-defense as ONE declarative block
- THE PRODUCTIZATION of the fort-condor arc (`content/siege.py`): the 557-line
  bench script's authoring decisions — clock, waves, hireable classes, raider
  types, base, economy, positions — as a single TOML table. Desugars at project
  load (the `[[ferry]]` pattern) into the round-4 GROUP RE-FIT shape proven on
  field 30400: the data-table wave clock, the two rosters + alive-headcount
  scans, the war-room `[[behavior.hud]]` strip, priced pools (the SELECT
  poller on the first), every unit tree (raiders march/PIN/commit; allies
  fight by STANCE — "chase" pursues, "hold" is contact=radius-1 artillery),
  THE WIN-CONDITION SHAPE (endings detect, ONE payout), parked 9000-band
  pooled seats, and the honest WAR COUNCIL (rows gated on the pools' hireable
  flags, resolved by an internal allocation pass — the bench's two-pass,
  productized). `[siege]` OWNS `[behavior]` (conflict = build error); refuses
  verbatim forks. Named for the game shape, like [[gauge]]/[[qte]]/[[ferry]].

### Fixed — `cam.to_canvas` now folds in a real camera's GTE `centerOffset`
- The painted-canvas map (`cam.to_canvas`, and through it `solve_z_for_canvasY` /
  `horizon_canvas_y`) omitted the camera's GTE `centerOffset` — correct for every kit-authored
  camera (always `[0, 0]`, byte-identical there) but wrong for imported REAL cameras. Proven
  case: donor `fbg_n11_ldbm_map158_lb_plz_0` (field 559, centerOffset `[26, 400]`) projected
  its spawn OFF-canvas at (-9.5, -13.8) instead of the true (16.5, 386.2). The map is now
  `canvasX = rawProj.x + centerOffset.x + w/2`, `canvasY = h/2 + centerOffset.y - rawProj.y`
  (the exact canvas-frame image of the engine's `project_screen`). Downstream, this corrects
  import spawn selection (`extract`'s on-camera test), the `compose_background` walkmesh
  footprint / Blender backdrop, the repaint-native walkmesh outline, `field_layout_probe`'s
  camview, and the Blender editable-fork view-offset fit on offset donors. Regression pinned
  against the real map158 camera in `tests/test_cameras.py`.

### Fixed — single-field auto story-flags moved into the provably-safe band (save-corrupter default)
- The single-field auto once/gate-flag defaults (an unflagged `[[event]]` / `[[cutscene]]` /
  zone-`[[choice]]` / `[[on_entry]]` / `[ate]`) allocated from the legacy 8000/8100/8200/8300
  bands — all below `FIRST_SAFE_FLAG` (8712), and the on_entry/ate band (8300+) sat **inside the
  stock Mognet MAILBOX slot bytes** (`Byte[1024-1045]` = bits 8192-8367 — wipe-guard, delivered
  counter, and the 12 live letter-slot bytes, whole-byte-written by ordinary play at any real
  moogle): a defaulted `[[on_entry]]` hook corrupted real letter state, and reading a letter
  cleared the hook's once-flag. `[ate]` and `[[on_entry]]` #0 also shared index 8300 outright.
  The defaults now live in per-lane bands inside the safe band (`flags.AUTO_*_BASE`: event 9100+ /
  cutscene 9200+ / choice 9300+ / on_entry 9400+ / ate 9500+, width 100, placed clear of the
  `[behavior]` compiler's blackboard bands), and `build._FlagAlloc` **skips any flag index the
  same project references explicitly** (`flags.collect_safe_flag_indices`) — a defaulted block can
  no longer alias an authored story flag in the same build; band exhaustion is a loud `BuildError`.
  `flags.py` gains the `mognet_mailbox` reserved region (8192-8367), so `lint` / `flags-inspect`
  now name a write there. Campaign/journey member allocation (per-member `flag_base` windows) is
  unchanged. Migration note: a save that had legacy auto flags set replays those once-blocks one
  time; a toml that hand-referenced a legacy auto index (e.g. gating on 8000 to read event #0's
  implicit flag) should switch to an explicit `flag = N` — the dangling-flag lint points at it.

### Changed — every import mode now emits `entry_settle = "auto"`
- `ff9mapkit import` (native / editable / BG-borrow / lightweight) and `import-chain`
  logic-only members now write `entry_settle = "auto"` under `[camera]` — the computed
  camera-settle hold behind the entry fade — so a fork never boots with visible warp-in
  drift unless the author deletes the key. Verbatim forks stay bare: the donor `.eb`
  carries its own real entry sequence, so the key would be a lint-flagged dead no-op
  there. Tomls without the key build byte-identically (the settle machinery is unchanged;
  only the generated scaffold gained the line).
- Blender add-on **0.9.29**: `bridge.editable_field_toml` (the CLI-mirror re-export of an
  editable fork) now emits the same `entry_settle = "auto"` line first under `[camera]` —
  it silently dropped the settle on re-export, the same silent-loss class the `_merge_scene`
  camera graft closed. The line is a byte-for-byte mirror of the CLI's constant, pinned by
  a blender test (the add-on can't import `ff9mapkit` inside Blender).
- The remaining generators now emit the same line: the `ff9mapkit new` scaffold (its
  template camera resolves, so the scaffold still builds clean — the one surfaced line is
  the computed hold, asserted) and the experimental `image-field` toml. Every field.toml
  generator in the kit now carries the settle; the ONLY bare `[camera]` left is a verbatim
  fork's, by design.

### Fixed — `world-locate`: geography now follows the engine's CELL-tag dispatch, not tile IDALL areas
- The area→place join was measured wrong (2026-07-25 Object-mesh census): the engine packs the
  walked tile's CELL COORDINATES into the world dispatch key (`WorldEvent`:
  `0x8000 | z<<8 | x<<2 | id`), GetIP-matches it against object-0's function tags, and the
  matched trigger's `Byte[39]` literal picks the dispatch-switch case — the tile's IDALL
  `area` bits are never read (a cosmetic regional tag). The old join filed Alexandria's tile
  cluster under Marsh/Entrance 650 and Qu's Marsh under Treno/Gate 908 because case numbers
  coincide with unrelated area numbers. `world/locate.py` now decodes `case_to_cells` /
  `case_to_blocks` from the object-0 cell tags (alias tags = multi-cell entrances resolve
  through the shared body; triggers with no `Byte[39]` report under case `None`), names each
  entrance by the engine's `navipos` landmark table (embedded, with honest distances), and
  `area_to_fields` is renamed `case_to_fields` (old name kept as an alias — the cases never
  were IDALL areas). `world-locate` prints cells + landmark per case and drops `--disc`
  (geography is dispatcher-derived); `--area` filter is now `--case` (old spelling accepted).
  `world-retarget` no longer implies a tile-area stamp routes anywhere: it now reports the
  block's actual dispatcher triggers. Landmark pins (Alexandria Harbour block (21,10),
  Lindblum Dragon's Gate (14,15)) + the cell-tag join are regression-tested.
### Added — `[[gauge]]`: the tiles-as-sprites value bar (the DLL-free gauge)
- FF9 has no gauge opcode; `[[gauge]]` builds one from the tile vocabulary
  (`content/gauge.py`): the kit GENERATES `segments+1` fill-state PNGs (a complete
  self-backed bar per state), appends them as pure-Memoria overlays plus one
  script-controlled (`SingleFrame`) tile ANIMATION, and a looping daemon drives the
  bar with ONE `SetTileAnimationFrame` per tick — the level is a branchless
  clamp expression computed inline in the opcode arg (`EBG_animShowFrame`: frame i
  shows target overlay i; 255 hides all, which is how `requires_flag` hides the bar).
  Sources: `global:<off>` / `item:<name-or-id>` / `gil`. `pulse_below` shimmers low
  values with field 64's Sin color pulse, carried VERBATIM (`Sin(t<<2)/360+144` on
  the visible overlay via `SetTileColor`). The daemon's state lives in ENTRY LOCALS
  (stock's `allocate 2` — `eb.edit.append_entry`/`seat_entry` grew a `loc` param),
  so gauges coexist with `[behavior]`. Three scene hosts: novel (appends to the
  field's own `.bgx`), NATIVE (`[field] bgs` — an own-scene `USE_BASE_SCENE` hybrid
  re-loads the shipped `.bgs` first, per-tile depth untouched, base indices read
  from that header offline; the minigame-arena path), and BG-borrow (the hybrid
  under the DONOR scene name, pinned by `[field] borrow_scene_counts`; scene-name
  keyed — bench-scoped). `scene/bgx.py` grew the typed `Animation` block
  (+ bare-flag `Loop`/`Palindrome` parse). Verbatim forks refused in v1.

### Added — `[[qte]]`: the Blank-duel reaction game as kit vocabulary
- FF9's one QTE (the Prima Vista sword fight, field 64) decoded and re-emitted with
  rounds / reaction window / prompt set / texts as parameters (`content/qte.py`):
  random no-repeat button prompts (stock's own [DBTN]/[MOBI] glyph lines, verbatim),
  the nine-button edge poll with Start-bail, and stock's exact two-channel scoring —
  a hit banks the countdown LEFTOVER (speed is the score) plus the current combo.
  Finale: a 1..100 score into `Global.Int16[result]`, tiered verdicts, the optional
  gold-lettered gil purse (stock's formula), an optional completion flag. One modal
  seated entry opened from a `[[choice]]` option's `qte =` (the numeric_input
  architecture — stock only split issuer/poller across entries for its actor
  choreography, which is deferred theater along with hit/miss SFX and the
  combo-gated difficulty ramp). Synth-only; refuses [behavior] coexistence (scratch
  band overlap).
- The modal scratch band moved to bytes 2018-2031 (was 2026-2039): the old band's four
  Int16 channels (combo / max-combo / points / bonus) sat exactly on the netsync co-op
  cells (bytes 2032-2039), which the engine rewrites EVERY FRAME while `[Netsync]` co-op
  runs — on any field, `[[coop]]` gates or none — so a bout under live co-op had its
  scoring clobbered per frame. The band is now the `qte_scratch` reserved region in
  `flags.py` (bits 16144-16255), so a `[[qte]]` `flag`/`result` — or any lint-walked
  story flag — can no longer be allocated inside the scratch; `result` caps at 2016.

### Fixed — a `[[numeric_input]]` result word can no longer land on live engine state
- The stepper's `result` cap dropped 2038 → 2016 and the word's 16 bits now walk the
  reserved save regions (the same validation a `[[qte]]` result gets): the old cap
  admitted a result inside the netsync co-op cells (bytes 2032-2039) — which the engine
  rewrites every frame while co-op runs, clobbering the submitted value — and did not
  refuse the Mognet mailbox/lock/read-mail bytes or the byte-23 menu handshake either.

### Added — `add_shop_synth` / `remove_shop_synth`: runtime synthesis recipes (0x116)
- The AddShopItem twin with the mutation inverted: grafts the SHOP onto the RECIPE's
  shop list (the engine's silent no-op guard is on the recipe). `recipe` = a vanilla
  int id, or a `[[synthesis]]` RESULT name resolved at build to the CSV emitter's
  deterministic mint (keyed by resolved item id — "Phoenix Down"/"PhoenixDown" both
  land; a string selector needs a reachable install). Lint refuses a BUY-shop target
  (a `[[shop]]` id or vanilla 0-31 opens as Buy and never renders recipes). The
  hidden-recipe idiom: declare the locked recipe on a PARKED shop id, graft the real
  shop at runtime. Same event-Once + remove-then-add + session semantics as 0x115.

### Fixed — `have_item` reads a top-of-tick snapshot (the pool-consumption race)
- Pool activation runs before the tree blocks, so a live `have_item` read raced an
  item pool consuming the same item — holding exactly N never satisfied
  `have_item >= N` (ARMOURY round 2, owner-diagnosed: the unlock needed 4 writs, not
  3). The cond now reads a snapshot written with the mirrors, before any pool
  consumes; the pool's own gate stays live (it is the consumer). Regression-pinned:
  snapshot → consume → judge ordering asserted on the compiled ticker.

### Added — `add_shop_item` / `remove_shop_item`: runtime shop stock (AddShopItem 0x115)
- Behavior branches can now mutate a shop's buy list mid-run — the wave-by-wave
  armoury unlock (`do = { add_shop_item = [40, "Elite Contract"] }`, `once` required).
  First use of Memoria's extended `AddShopItem` opcode anywhere (zero shipping fields
  carry it). The compiler bakes in the engine semantics: remove-then-add idempotence
  (the raw list-add duplicates), lint refusal of a shop id absent from ShopItems.csv
  (the engine silently no-ops), and the event-Once lane so the session-global
  mutation re-asserts per field entry (the seed law; resets at relaunch, never saved).

### Added — the ITEM pool: the native shop as a hire menu
- `[[behavior.pool]] item = "<item>"` makes a pooled roster's currency an ITEM: no
  request-flag lane at all — holding the item IS the request. Each ticker pass converts
  one held item into one spawn at the player (`B_HAVE_ITEM` gate; `RemoveItem` at the
  spawn site, so an exhausted pool consumes nothing — contracts are real inventory).
  The hire UX is the native `Menu(2, id)` shop (`[[shop]]` + `opens_shop`, both already
  shipped): the shop hard-pauses the ticker while open, so purchases muster on the
  first tick after it closes. Companions: the `have_item = ["<item>", n]` cond (live
  GetItemCount) and the `item:<item>` hud value source. `item` is exclusive with
  price/button/request_flag; the pool's `hireable` flag reads the inventory.

### Added — choice `recall`: render a numeric input's SAVED value later
- A `[[choice]]` option's `recall = "<numeric_input>"` re-loads `[NUMB=0]` from the
  input's save-backed result var (× multiplier) before the row's reply — the NUMPAD
  round-3 lesson: gMesValue slot 0 is transient display state shared by every
  stepper's submit echo, so a readback row without `recall` renders whatever number
  was displayed last (the bench's muster Report row showed the previous *bid*).

### Added — `[[numeric_input]]`: the Treno bid stepper as kit vocabulary
- The game's one number-entry idiom — the Treno auction's 3-digit ×100 stepper, carried
  byte-for-byte by nine shipping fields (852/909/1600/1607/1909/2800/2950/2951/2952) —
  re-emitted with digits (1–4), multiplier, ceiling, `gil_ceiling` (the live GetGil
  clamp), start value, and texts as parameters (`content/numinput.py`, grounded on field
  909's `Code10_31` + `.mes` 203–206; the kit's default-position cursor overlays
  reproduce stock's entries BYTE-FOR-BYTE, pinned by test). Opens from a `[[choice]]`
  option's `input = "<name>"` (modal, movement locked by the choice bracket; such menus
  auto-dispatch via the one-read switch — the nested-window sysvar-9 law). On submit the
  stepped value lands in `Global.Int16[result]`, gMesValue slot 0 loads the full value
  for `[NUMB=0]` echoes/replies, and an optional `flag` bit raises; cancel touches
  nothing. Layout is font-metric-free by construction: the digit run lives in its own
  frameless window and each pink cursor overlay ([B880E0][HSHD], FFIXTextTagCode.Pink)
  re-renders the same [NUMB] at `x + 7·i` — stock's own overlay mechanism, decoded.
  Synthesized fields only for now; a field can't carry both a stepper and a
  `[[behavior.hud]]` strip (one shared 8-slot gMesValue bank; validate refuses).

### Fixed — `world-forest`: the zip annulus' fallback cells wear the mint's own texture policy
- The carve's fully-dropped ring cells — on a real island MOST of the ring (36 of 41
  cells on the island-E bench) — resolved through an uncoupled per-cell uniform pick,
  which the UV arc proved reads as a chevron/diamond quilt (same-rotation ~0.23 vs the
  real map's ~0.49). They now resolve through `grassland.assign_mains_seeded`, the
  UV-arc-proven constrained-boundary mirror of `assign_mains` (uvf_fix2's DIVERSITY
  POLICY): cells decoded from the kept bytes pre-seed the W/S coupling and are never
  rewritten; with an empty pre-seed the mirror is bit-identical to `assign_mains`
  (pinned by test). Byte-conservative outside the fill — only fallback-cell zip UVs
  change (verified per-channel old-vs-new on the island-E carve; ring same-ori 0.23 →
  0.52). `decode_cell_pick` stays for single-cell forensic use. NOTE: a pre-policy
  island-E deploy no longer byte-matches the identity net — re-carve rather than
  restore old backups.

### Added — HUD value sources (`gil` / `timer` / `hp:<unit>`) + per-slot `digits`
- A strip's `values` are now value SOURCES, not just counters: a counter name, `"gil"`
  (the live purse, `B_SYSVAR[6]`), `"timer"` (the countdown HUD's remaining seconds), or
  `"hp:<unit>"` (a unit's hit points — the roster cell for a group member). `digits`
  takes a per-slot list so a 6-digit gil readout can share a strip with 2-digit
  headcounts. The Int16 dirty mirrors are gone: slots are written every pass (a
  `gMesValue` store is a bare array write and the ENGINE already re-renders only on a
  real change), which also removes the Int16 ceiling a gil readout would have hit.

### Added — the substrate polish round: scan group form + `alive_only`, engage `nearest`, `[[behavior.hud]]`, extended opcodes
- **Scan group form**: `[[behavior.scan]] group = "<roster>"` loops the group's OWN
  tables (no position copies), `point`/`radius` become optional (absent = a pure roster
  headcount), and `alive_only = true` gates every cell on act && hp>0 — the team-wipe /
  alive-count primitive (`counter_eq = ["mus_alive", 0]` fires the moment the roster is
  wiped; the truthful-counter lesson from the brawl's unreachable 13-kill finale). ~100B
  of ticker per scan; the group mirror block now runs before scans (same-pass freshness).
- **Engage `nearest = true`**: the acquire loop becomes an argmin over Chebyshev distance
  (|d| by conditional negate, max by conditional copy — the no-squares Int24 stance) —
  units pair off with the closest living foe and survivors pivot to the closest next
  victim. Scratch registers shared field-wide (four blackboard slots total).
- **`[[behavior.hud]]`** — the live counter strip on the stock substrate every PC
  minigame HUD uses (no number opcode exists in FF9): `SetTextVariable` (0x66, the cell
  as an expression arg) feeds `[NUMB=i]` slots and a TRANSPARENT `WindowAsync` (flags 16)
  re-issues in place, only on change (the hunt-points dirty-mirror shape). The `.mes`
  line mints like an announce, `[IMME]` auto-prepended. 1..8 counter values per strip,
  one strip per window id, ~150B of ticker.
- **Extended opcodes 0x112–0x11E** (`AddShopItem`, `WalkEx`, `ClearMemoriaVector`,
  `AddBattleStatus`, …): the regen script grew a documented CUSTOM_EXTENDED block (the
  engine reads these ad hoc with getv3 — they are absent from its static tables) and the
  optables now carry their true arg shapes; encode→decode round-trips pinned by tests.

### Added — `[[behavior.group]]` + the `engage` verb: THE GROUP LOOP (v2 rung 1)
- Rosters as table state: a group's members get `group.<name>.px/pz/act` mirrors and an
  `hp` table that IS their hit points (the `hp_le`/`hp_gt` conds and every SwingAt
  damage write reroute to the cells — one home, no drift; `table_*` conds can read
  them). The `engage` branch verb replaces the unrolled pair apparatus: a sticky
  acquire loop holds a first-in-range target register (roster order = priority order,
  v1 parity), the branch runs two-phase (contact -> ONE target-indexed strike body
  with computed-index damage and table-position facing; else -> a pursue feed on the
  target's cells), and a dead/escaped target drops the register for automatic
  re-acquisition. Measured on the 7v7 parity bench: **42% of the unrolled bytes** for
  the same fight (~880B vs ~2,340B of ticker per unit; one ~170B body vs six ~108B) —
  the ratio is pinned by a suite test. Rung-1 limits: one engage per unit, no
  self-group targets, no raise/clear flags on the branch.

### Added — `[[behavior.scan]]`: the vector loop (v2 rung 0, EXPERIMENTAL)
- The first stone of the vector substrate: per tick, the roster's position mirrors are
  copied into gScriptVector px/pz tables and a bounded backward-jump loop walks them by
  a LIVE index byte — vector reads **and** writes through the loop variable (the one
  0xD3 composition the BTTABLE proof did not cover) — publishing the inside-the-box
  headcount into a counter and the per-unit 0/1 flags into a named table the `table_*`
  conds can read. The count is derived through the flag write-then-read round trip, so
  an indexing fault breaks the number instead of passing silently. ~400B of ticker per
  8-unit roster. In-game proven (THE PILGRIMAGE, 30416: the whole 1/4/8 announce ladder
  landed true off the loop). Caveat: mirrors freeze on deactivation (a dead unit keeps
  counting); the group-loop proper builds on this.

### Added — the compiled-behavior BYTE HISTOGRAM (`CompiledBehavior.size_report()`)
- The compiler now accounts for every byte it emits: zero-width `__seg` markers in the
  ticker (provably byte-inert — labels emit nothing) + exact body lengths yield a
  per-unit / per-branch histogram — ticker segment, duty body, and each dispatch body by
  action — plus the shared-infrastructure segments (head/mirrors/clocks/pools/hireable)
  and the island-overhead delta. Study benches print it on every dry build. First run on
  the shipped Fort Condor build settled where the budget goes: 126 SwingAt dispatch
  bodies × 108B of byte-identical code (13.6KB of the 15KB body total) — the measured
  target for the scoped v2 byte-economy work (`studies/behavior-trees/PLAN.md`, THE
  THREE WALLS). A third wall was measured en route: the blackboard scratch band is 820
  bytes of `gEventGlobal`, exhausting near 40 units × 6 swing pairs (loudly).

### Fixed — assembler + entry-table hardening (the stress pass)
- **Island REUSE**: long jumps that share a target now repoint at an existing in-reach
  island instead of minting one each (batched per fixpoint round; the strictly-between
  progress law prevents an island's own hop from reusing itself — a cycle). Dense
  same-target bails (thousands of branches jumping to one far label) previously cost 6
  bytes + a fixpoint round APIECE and could exhaust the convergence cap.
- Long-jump **detection now uses the true emit limits** (±32767 signed / 65535 unsigned)
  while island **placement keeps the safe-margin goal** — detecting at the soft margin
  made dense island clusters churn (every insertion nudged neighbors over the soft line
  and re-routed them). The convergence cap scales with input size instead of a flat 400.
- `eb.edit.append_entry`: the chunked entry-table growth **no longer overshoots the
  255-slot ceiling** when the requested slot itself still fits (at 250 entries, slot 250
  used to ask for 258 and be refused); slot 255 stays a loud refusal. New boundary,
  dense-jump, distinct-target, histogram, and 40-unit swarm stress tests (suite +9).

### Added — `[behavior]` `award` + the published per-pool `hireable` flag (the Fort Condor economy pieces)
- **`award`** (`do = { award = 2000, item = "Phoenix Down", count = 1 }`): pay the player gil
  (0..16777215, `AddGil` 0xCE) and/or an item (name or id via the items resolver, `AddItem`
  0x48) — the minigame win-reward lane. **Requires `once`** and compiles on the event-Once
  machinery (edge-latched request lane, latch-FIRST body, no idle loop), which is exactly what
  makes the payout exactly-once even under a forever-true win condition (`time_below = 1`); a
  bare Award, an Award shared across sites, and an un-resolvable item are all refused.
- **`pool.<name>.hireable`** (published, printed in the report): `(gil >= price, when priced)
  AND not sold out`, refreshed by the ticker every run pass (after the activation blocks, so
  the tick that sells a pool out flips it the same pass; Main_Init presets it optimistic).
  Wire it into a hire row's `requires_flag` and the row VANISHES instead of saying
  "Deployed!" to a hire the activation block would refuse — the recorded fort-condor polish
  debt, closed. One parked menu may now serve SEVERAL pools (each row its own
  `set_flag`/`requires_flag`; only the `button` pool needs the menu match).
- First composed consumer: `studies/fort-condor/condor_fit_bench.py` (rung 5 — field 30400
  rebuilt as THE FORT CONDOR FIT on the owner-ratified design). En route, two bench-layout
  laws earned their keep: anchors snap to the spawn's CONNECTED COMPONENT of the tri-neighbor
  graph (same-floor pockets can be disconnected sheets — the route planner rightly refuses
  them) with a ~120u wall-clearance filter, and the v1 central ticker has a REAL capacity
  ceiling (~32KB — relative jumps are signed-16), which caps per-ally target lists; a
  long-jump relaxation pass in `labelasm` is the queued fix.

### Added — LONG-JUMP RELAXATION in the label assembler (the ~32KB body ceiling, removed)
- `.eb` signed jumps (0x01 JMP / 0x03 JMP_IF) reach ±32767, so any assembled body past
  ~32KB used to die in `struct.pack` — a hard ceiling on how much behavior one ticker could
  hold (the fort-condor rung-5 capacity finding). `labelasm.asm()` now RELAXES: an
  out-of-range jump re-routes through an inserted ISLAND (`JMP skip; island: JMP target;
  skip:` — 6 bytes, jumped over by fall-through, safe at any block boundary), placed at the
  nearest legal boundary strictly BETWEEN source and target (the progress guarantee) and
  iterated to a fixpoint; spans beyond two hops chain naturally. Invariants pinned by 11
  tests: a body with no out-of-range jump assembles BYTE-IDENTICAL (golden stability), a
  decoder-walk FOLLOWS every chain to its true target, no island ever splits an expression
  statement from the conditional consuming it, and a 30-unit 40KB+ behavior compiles
  deterministic and structurally sound. `JMP_IFNOT` (unsigned forward, 64K reach) keeps its
  backward-refusal.
- **The next wall is now LOUD:** the `.eb` entry table is u16-addressed (whole-file reach
  ≈ 64KB, engine-fixed) and `binutils.set_u16` used to MASK — an oversized file registered a
  silently-wrapped entry offset (garbage function tags, no error at the write site; caught
  post-hoc by lint in the condor round-3 build). `set_u16` is now STRICT (raises with the
  file-budget explanation) and `append_entry` pre-checks both offset and entry size. The
  practical consequence, measured on the condor bench: relaxation frees the BODY, but a
  donor fork's TOTAL behavior budget is ~50-55KB of compiled bodies — the roster/target
  cross-product is now a file-budget decision, not a jump-span accident.

### Added — `[behavior]` `hold_ground` (THE PIN)
- `do = { hold_ground = true }`: a dispatch action whose SELECTION halts the duty walk (the
  dispatch-halt clause) and whose body just idles while the branch holds — a marcher gated on
  `any_near(interceptors)` stands and takes the fight instead of jogging away from its
  attackers, and resumes the march at its current waypoint when it shakes free. Minted from
  the condor round-1 playtest ("the Mu run right to the depot instead of engaging soldiers");
  the raiders' full COUNTER-damage remains blocked on the ticker's ~32KB jump ceiling.

### Fixed — THE MONOTONIC-ONCE STARVATION: `once` over an `announce` is an EVENT, not an engagement
- BTTABLE round 2 (the data-table bench): the herald's win line — `once` + `announce` gated on
  `counter_ge ["kills", 2]` — fired correctly, then **held the selection for the rest of the
  match** and silently starved the wave-three line below it. Sticky `Once` (the rung-1 design,
  correct for feeds: "chase me while I'm near, never again once I escape") disengages when its
  child's conditions go false — but announce conditions are usually **monotonic** (a kill tally,
  a spent wave counter, `time_below`) and never go false again. Any mid-match one-shot line above
  other branches would hit this; branch reordering can't fix two monotonic onces.
- Now `Once` whose branch ends in an `Announce` compiles as **fire-and-release**: selection
  edge-latches a request flag; the one-shot request lane (the same machinery as `battle`'s
  clobber fix — a one-tick selection can be eaten by a body still holding the dispatch level)
  fires the window when the level frees; the dispatch body sets the Once latch FIRST (a
  re-request can never re-fire) and returns without an idle loop — the async window persists on
  its own, and the branch releases the next tick. Sticky semantics are UNCHANGED for movement
  behaviors, and a bare (un-`once`d) `announce` keeps its idle-while-selected spam guard.
  An `Announce` object shared between a `once` site and a bare site is refused at compile.
  3 new tests (the starvation shape structurally, the sticky-feed control, the shared-site
  negative). Docs: BEHAVIOR.md § Alarms, FORMAT.md.

### Added — `[behavior]` DATA TABLES: gScriptVector arrays, counters, and the schedule clock
- **`[[behavior.table]]`** (`name` / `values` 1..64 ±26-bit ints / optional `id`): named int
  arrays in the save's `gScriptVector`, written through the engine's 0xD3 VECTOR lane the
  `exprasm` entry-fee unlock made emittable — **the first consumer of `.eb` computed array
  indexing anywhere**. Every table (and every counter) **re-seeds at each field entry**:
  the Main_Init seed forces size→0 then size→n (the engine zero-fills a grow, so all-zero
  cells cost nothing and a redeploy can never leave a stale tail in the save), then writes
  only non-zero cells. Auto ids allocate from 1000 per field; save-global aliasing is
  harmless by the re-seed.
- **`counters = [...]`** (runtime cells, one internal table) + condition verbs
  **`counter_ge`/`counter_le`/`counter_eq`** and **`table_ge`/`table_le`/`table_eq`** —
  the table verbs' `index` may be a **counter name**, compiling a genuinely
  runtime-computed lookup (`sched[wave]` — nested VECTOR reads compose; the engine keys
  sub-operands by CalcStack depth). **`die = "<counter>"`** bumps a cell exactly once
  (the death body runs once — edge-safe for free).
- **`[[behavior.schedule]]`** (`counter` + `table`, needs `timer =`): THE WAVE CLOCK —
  `counter += 1` while the countdown HUD sits below `table[counter]`, one generic engine
  replacing N unrolled `time_below` bands, and the schedule is DATA (a rebalance edits the
  table, not the trees). Self-terminating by construction: the counter walking off the
  table's end reads 0 (engine fail-soft) and `timer < 0` never holds — no latch flag.
- Python surface: `TableSpec`, `FieldBehavior(tables=, counters=)`, `schedule()`,
  `counter_*`/`table_*` Cond builders, `Die(count=)`. Full validate coverage (unknown
  names, index bounds, 26-bit domain, duplicate ids, schedule-without-timer). Bench:
  field 30415 `studies/behavior-trees/bttable_bench.py` — dormant waves woken by the
  clock, a kill tally, and the OOB terminator, all announced live.
  Docs: [BEHAVIOR.md § Data tables](docs/BEHAVIOR.md), [FORMAT.md](docs/FORMAT.md).

### Added — `behavior lint` sweeps the DYNAMIC feeds too: the pursuit sweep for `chase`/`wander`
- `route = "auto"` refuses `chase`/`wander` because a runtime target has no build-time leg to
  splice — so lint now checks what *is* knowable: the **family** of pursuit lines the branch's own
  engagement gate admits. `scene.routes.sweep_pursuit` tests every pair of *occupiable* positions
  inside the compiler's Chebyshev `near` box (excluding pairs already inside the `standoff`, where
  the pursuer holds ground, and truncating each leg at the standoff ring) and reports the blocked
  fraction plus spatially distinct worst-case pairs as coordinates. New
  `behaviortoml.pursuit_refs` reads each chase's binding radius from the **tightest** `near` /
  `any_near` row that names its target (branch rows are ANDed), turns a `near_point` row into a
  source-box restriction, and models a `wander` as its own box spanning twice the radius; a chase
  with no row bounding its target is reported as **UNGATED** (family = the whole field).
- **WARNINGS, never errors** — a dynamic jam needs the quarry to stand on a bad spot, unlike a
  static route's off-mesh leg, which jams every lap; the hint points at the two real fixes
  (tighten the `near` radius, or `march route = "auto"` the approach and chase from close range).
  Calibration from the Path-B study: 0% of sub-600u pursuit lines jam on the benches' donut field,
  so the check is naturally quiet on sane layouts. Across the four benches that carry a
  `[behavior]` table: silent on `BTROUTE` (patrol-only, no dynamic feed), 5.1% on the raid bench's
  900u guard chase, 3.4%/2.0% on the pool bench, and the swarm bench's 40 ungated chases are
  reported as UNGATED. (`BTREE`/`BTWAR` predate the TOML surface and have no table to lint.)
- **Honest coverage:** the raster/leg **grain** is fixed at the collision radius and never scales
  with the radius, only the sampled endpoint spacing does — and both are printed, so a sampled
  sweep can never read as exhaustive (the reported rate is a floor, not a ceiling). Two false-clean
  bugs found and fixed by the new tests while building it: sizing the sampling off an ungated
  radius rather than off the floor that exists drove a ~4000u endpoint grid on a 1600u mesh, and
  selecting endpoints by `gi % stride == 0` (a modulus on absolute grid indices) matched no cell at
  all — each reported "0 pairs tested" as clean. Sources are now chosen by **bucketing**, and every
  sizing decision is clamped to the occupiable extent. 16 new tests
  (`test_behavior_pursuit.py`). Docs: [BEHAVIOR.md § Movement](docs/BEHAVIOR.md).
  Rationale + the measurements: `studies/behavior-trees/PLAN.md § PATH B`.

### Added — `[behavior]` static-feed auto-routing: `route = "auto"` on `patrol`/`march`
- **`route = "auto"`** on a `patrol`/`march` verb re-routes any leg the walkability sweep finds
  OFF-MESH through the walkmesh A* (`content.pathfind.route_polyline`, the same pathfinder
  cutscene walks use) and splices the detour waypoints in at build time — the concave-notch
  wedge `behavior lint` could only *diagnose* is now *fixed* by the build. **Opt-in and
  conservative:** a field without the key never resolves a walkmesh (byte-identical builds,
  guarded by test), and within an opted-in route clear legs stay exactly as authored. `patrol`
  routes its wrap leg too (it always cycles); routing avoids **walls only** (other units move —
  build-time character obstacles would be stale guesses; the docs say so); the spliced total
  must fit the verb's 8-point ceiling or the build fails naming the field/unit/branch/leg.
  `walk_to`/`hold`/`flee` are refused with an explanation — their legs have no build-time
  origin (and spliced flee points would become extra refuges), that's the dynamic-routing
  problem, deliberately out of scope here.
- **`behavior lint` stays truthful:** an auto-routed patrol/march is swept on its ROUTED line
  (what the build compiles) and each detoured leg is reported as `routed:`, not as a jam; a jam
  on a *non*-routed patrol/march now prints a `route = "auto"` hint. Lint sweeps also became
  verb-aware: a `patrol` is swept CLOSED regardless of the marker's `closed` flag (the compiler
  always cycles the wrap leg — previously a wrap-leg jam on an open marker went unswept), a
  `march` open, and inline point lists are now swept too (previously only markers were).
  `behavior compile`/`view` and the build report the same auto-routed-leg lines
  (`describe_autoroute`), and `build_script` errors cleanly when `route = "auto"` has no
  resolvable walkmesh. New shared resolver `build.behavior_walkmesh` keeps what lint checks ==
  what the build compiles. 10 new tests (`test_behavior_autoroute.py`: detour-splice + re-sweep
  clean + determinism, clear-leg byte identity, wrap-leg routing, ceiling error text,
  off-mesh-waypoint/disconnected-floor refusals, TOML negatives, built-`.eb` byte identity).
  Docs: [BEHAVIOR.md § Movement](docs/BEHAVIOR.md), `FORMAT.md § [behavior]`.

### Added — `[behavior]` pooled units: runtime activation ("hire a soldier at your feet")
- **`pooled = true` / `pool = "name"` on a `[[behavior.unit]]`**: the unit's NPC is seated
  DORMANT at boot (no spawn, no reveal flag — `inject_npc` gains `boot_spawn=False`) and joins a
  named pool. Each pool allocates a **spawn-request flag** (printed at build + `behavior
  compile`); a `[[choice]]` row's `set_flag = [<index>, 1]` makes the next never-spawned unit
  **materialize at the player's feet**, the press-time position becoming its *placement post*.
  The activation block rides the compiled ticker and is the fort-condor rung-3 in-game-proven
  byte shape verbatim: runtime `InitObject` → 2-frame settle → `MoveInstantEx` (the new
  `opcodes.move_instant_ex`, DPOS 0xBF) to the captured post, mirrors seeded before the unit's
  first tree tick (law-clean: no object read precedes its spawn). One spawn per request;
  exhausted pools consume silently; a dead pooled unit stays consumed; reload refills.
- **New action verb `hold_post = true`** (valid unconditional fallback): hold MY placement
  post — with chase/swing branches this is the **placement defender** (the Fort Condor unit).
  On a boot-spawned unit the post is its own spawn.
- Fields with no pooled units and no `hold_post` compile **byte-identical** to before (guarded
  by test). 8 new tests across `test_behavior.py`/`test_behavior_toml.py` (activation-lane
  instruction walks, allocation hygiene, TOML negatives, a built-`.eb` e2e proving the pooled
  entry has no boot `InitObject`). Bench: `studies/behavior-trees/btpool_bench.py` → field
  30413. Docs: [BEHAVIOR.md § Pooled units](docs/BEHAVIOR.md), `FORMAT.md § [behavior]`.

### Added — `.eb` expressions: COMPUTED ARRAY INDEXING (the 0xD3 `flexible_varfunc` lane)
- **`exprasm` can now emit — and every kit expression walker correctly decode — Memoria's
  `0xD3` expression sub-command** (the Path-B study's dividend: stock-Memoria script arrays,
  in the pinned engine base since 2023). New tokens: **`B_VECTOR`** (`<id> <idx> B_VECTOR` —
  reads `gScriptVector[id][idx]`, and as an LVALUE writes it via `B_LET`: index == size
  APPENDS, a missing id at index 0 CREATES, all fail-soft), **`B_VECTOR_SIZE`**,
  **`B_DICTIONARY`**, plus the generic **`flex(id,argc)`** for every other
  `flexible_varfunc` (arity rides the wire — no arity table to trust). Both stores are
  **save-serialized** (JsonParser) — persistent per-save arrays, writable and readable
  entirely from field bytecode: data tables, wave schedules, per-unit params.
- **A latent decoder desync fixed with it**: `0xD3 >= 0xC0`, so all four kit expression
  walkers (`read_expr` / `pretty_expr` / the uid- and const-offset walkers) previously
  parsed it as a 1-byte-operand variable token — 2 bytes of desync per occurrence on any
  field using the Memoria extension. All four now carve it out (engine-faithful: `EBin.expr`
  checks `0xD3` before var decoding). 3 new test groups incl. the walker-desync guard;
  `assemble()`'s round-trip self-verification covers the new tokens by construction.
  Offline-verified; the first in-game consumer (e.g. condor rung-5 wave/cost tables) is the
  natural live proof.

### Added — `[behavior]` waves + win/loss: the countdown clock and REAL battles
- **`timer = <seconds>`** (field-level): starts FF9's own countdown HUD on field entry —
  the Festival of the Hunt's exact start triplet (`ChangeTimerTime`/`ShowTimer`/`RunTimer`,
  in-game proven on a custom id); `~ → Reload` resets the clock. Two condition verbs read
  it: **`time_below` / `time_above`** (remaining seconds) — gate march branches on
  descending bands for TIMED WAVES (the Hunt's `GetTimerTime` scheduling shape).
- **`battle = <scene id>`** action verb: fire a REAL battle — `Battle(0, scene)`, the
  donor-grounded shape (559's tread battles; the engine owns the swirl). **One-shot per
  field load by construction**: a compiled latch gates the dispatch so the reactive tree
  can't re-fire it after the return. The build auto-installs the **entry-0 tag-10
  Main_Reinit** (the after-battle resume law) + the field-BGM resume whenever a behavior
  compiles a battle — no `[encounter]` block needed; a stock scene id needs no BattlePatch.
- Together with pooled units + the hire economy this completes the Fort Condor core loop:
  bench 30400 = THE SIEGE (3:00 clock, two waves × two lanes with `route = "auto"`
  marches, the herald as the hp'd GATE, breach → 559's own boss battle, survive → the
  win cry). 5 new tests (incl. a built-`.eb` e2e asserting the tag-10 installs); suite
  green.

### Added — `[behavior]` pool ECONOMY: price + the buy-anywhere hire button
- **`[[behavior.pool]]`** rows configure a pool: `price` compiles a gil gate
  (`B_SYSVAR[6] >= price`, the inn-553 idiom) into the activation block with `RemoveGil` at
  the SPAWN site — a broke or pool-empty request is consumed **without charging**; works for
  every request source (button, NPC-talk menu, walk-in zone). `button = true` (or a PSX
  button-mask int; default Special|Select) seats a **buy-anywhere POLLER** entry — the
  fort-condor rung-3 in-game-proven shape verbatim: a Wait(1) `B_KEYON` poll (debounce only
  after a menu round), the Hunt's announce blip, then `RunScriptSync(4, <menu>, 3)` opening a
  **parked zone [[choice]]** (zone far off-mesh; its Hire row `set_flag`s the pool's
  `request_flag`, which `button` requires explicit and outside the blackboard band — the
  build matches menu→pool by that flag). 5 new tests; suite 4868. Bench: 30400 (the
  fort-condor placement/economy rebuild — 4 recruits @300 gil, mutual attacker↔recruit
  combat via plain branches).

### Fixed — `[behavior]` staged latch: the New-Game entry NullRef (playtest-caught)
- **Every compiled behavior's staged latch now requires proof the player object is BOUND**, not
  just `B_SYSVAR[2]` (usercontrol): on the New-Game auto-warp entry path usercontrol is set
  before `DefinePlayerCharacter` runs, so the first ticker pass deref'd `obj(250)` on a null
  object → `NullReferenceException` → CalcStack desync → the whole behavior system dead for the
  session (bench-30413 playtest + Memoria.log). `install()` now inserts a `player.bound`
  flag-set immediately after every `DefinePlayerCharacter` (0x2C) in a tag-0 Init (the
  `insert_in_function` docstring's own blessed pattern) and the latch is
  `(bound AND usercontrol) OR latched`; an `.eb` with no 0x2C anywhere is refused (obj(250)
  could never be safe). Flag allocation shifts by one for ALL compiled behaviors — re-run any
  bench `gen` so `[[choice]]` `set_flag` indices re-bind. Benches 30410–30412/30400 remain
  deployed on the old latch (safe via ~ Warp entry); they pick the fix up on their next redeploy.

### Added — `[[summon]]`: transplant your own model onto a stock summon's real cast *(experimental)*
- **The productized custom-summon kit surface** (Milestone 2 of the summon-transplant arc —
  `studies/custom-summons/thomas-swap/m2/DESIGN.md`, the binding module plan): a declarative
  `field.toml` block for wearing a stock FF9 summon's real per-frame bones, native camera, and
  damage timing with a user's own retargeted model, in place of the donor creature. Two lanes:
  **hybrid** (default — the s58 `SfxHybridDrive` engine feature poses the model from the donor's
  live bones; requires the custom `memoria-patches` engine build) and **overlay** (DLL-free —
  baked `.anim` clips + authored or donor-nested staging, the rung-7 FileList/`.sfxmodel` route).
  Emits assets + a printed engine-arm manifest, never `.eb` bytecode; the cast trigger pairs with
  the existing ability `vfx1` lane (`battle/actiondelta.py:64`), unchanged.
  **New `content/summon.py`** — the block-schema layer: resolves a `donor` SpecialEffect *name* to
  its numeric id, enforces the field-schema requirements, and is registered into `ff9mapkit
  build`/`lint` (unknown-key/lane/donor/`private_ef` checks + a `vfx1` cast-trigger reminder); it
  delegates all structural normalization to `summons/deploy.py` rather than duplicating it.
  **New `summons/deploy.py`** — the deploy/arm engine: the mint via `models/mint.py`, the private
  stock-absent sequence host + host-`.seq` splice, `.anim` clips via
  `models/anim.py:clip_to_anim_json`, the overlay `.sfxmodel`/`FileList.txt`, and the `[SfxHybrid]`
  ini writer following `coop.py`'s `[Netsync]` pattern exactly (including the engine-string-probe
  gate that refuses to arm the hybrid lane on a stock engine); every deploy writes a self-contained
  `revert_summon_<id>.py`. **New CLI verbs `summon-import`** (the Blender return trip — a `.glb` or
  `.fbx` in, validated + staged) **and `summon-deploy`** (standalone asset deploy + the explicit,
  confirm-first `--arm` step) join the already-shipped `summon-export`/`summon-rig-ref`. Docs:
  [`docs/SUMMONS.md`](docs/SUMMONS.md), [tutorial 11](docs/tutorials/11-summon-transplant.md),
  [`FORMAT.md` — `[[summon]]`](docs/FORMAT.md#summon-optional-repeatable). Native read/fork
  (`summon-inspect`/`summon-fork`) stays a separate, out-of-scope surface. 70 new tests
  (`test_summon_block.py`/`test_summon_deploy.py` ×2/`test_summons_build.py`), pure-logic + an
  install-gated byte-identity acceptance against the live M1b deployment (skips cleanly without an
  install). Grounded in the in-game-proven hand-built pipeline (Milestone 1b, 2026-07-24 — a
  skinned model flying live on a stock dragon's real 93-bone motion,
  `studies/custom-summons/thomas-swap/m1b/RUNBOOK.md`); this productized surface is itself not yet
  independently cast in-game.
### Added — `[behavior]`: behavior TREES compiled to field bytecode (NPC AI as content)
- **`[behavior]` + `[[behavior.unit]]`** on any novel/native/editable field: give named `[[npc]]`s
  priority-ordered AI branches — patrols with shift clocks (`alternators`), notice-and-chase
  (`near`/`any_near`), MUTUAL combat with HP and deaths (`swing_at`/`die`), flee-at-low-HP with
  priority refuges (`flee`), alarms (`raise_flags`), random wandering (`wander`), multi-leg
  marches (`march`), sticky `once`/`cooldown` decorators, per-action `speed=` that applies
  mid-walk — all compiled to pure `.eb` (zero DLL, stock-Memoria-safe) and installed by the
  normal `build`. Docs: `docs/BEHAVIOR.md` + the FORMAT.md section.
- **`ff9mapkit behavior compile|lint|view`**: dry-compile report (the blackboard map doubles as
  the debug menu's live trace; public-flag indices for `[[choice]]` lever wiring), static checks
  plus walkability SWEEPS of referenced route markers, and a full disassembly of the generated
  bodies.
- **Route markers**: a `[[marker]]` may carry `path = [[x,z], ...]` (+ `closed = true`) — the
  polyline a scripted walker travels. `tools/field_layout_probe.py` draws and sweeps them
  (off-mesh legs = a walker that jams, named with world coordinates), `behavior lint` runs the
  same sweep (shared core: `ff9mapkit.scene.routes`), and `patrol`/`march` verbs reference them
  by name — the route you verified is the route they walk. The probe also stops flagging
  OFF-CANVAS content on scrolling fields (the viewport pans).

### Added — synthesis recipes in the Info Hub item detail (+ fork-report labels synthesists)
- **`itemstats` joins the base `Synthesis.csv`** (live from your install, cached, nothing committed —
  the same provenance stance as the stat join): an item's Info Hub detail now shows **synthesize**
  ("Dagger + MageMasher @ 300 gil (synth shops 32, 33, 34, 35, 38)") and **synth ingredient of**
  (Ore → all eight gems + TinArmor). New `synthesis_of` / `synthesis_uses` / `recipe_desc` API;
  degrades to nothing offline.
- **fork-report** now tells a donor's shops apart: an id absent from `ShopItems.csv` opens as
  SYNTHESIS (`ff9buy.FF9Buy_GetType`) — "opens SYNTHESIS shop(s) #38" + the recipes-caveat, and
  `--explain` says "a synthesis shop".

### Added — `[[synthesis_edit]]`: retune or remove a VANILLA synthesis recipe
- **`[[synthesis_edit]] recipe = "Butterfly Sword"`** (or the recipe's integer Id) + any of
  `price` / `ingredients` (full replacement, dups matter) / `result` / `shops` (which synthesists
  list it, 32..255) — or **`remove = true`** to unlist it from every shop. The engine merges
  `Synthesis.csv` by id whole-row, so the kit re-emits the base row with only the edited cells
  changed; removal ships an **empty `Shops` cell** (`Int32Array("")` → `[]`; `ShopUI` only shows
  rows whose `Shops` contains the open shop's id). Selector checked against the install's base
  file at lint when reachable (unknown/ambiguous flagged); edits to one recipe coalesce across
  blocks (later wins per key, warned). Same footing as `[[synthesis]]`: mod-global CSV delta,
  RELAUNCH to apply, needs a reachable install at build.

### Changed — journey/campaign opens ~2x faster (the tomlcache seam)
- **`tomlcache.load_toml`** — an mtime+size-keyed TOML parse cache at ONE seam: `campaign.load_campaign`,
  `lint_campaign`'s member reads, and the Workspace flag-name annotator. A journey open was parsing
  ~1850 tomls for ~890 distinct files (lint + overview + flag names each re-reading the same members);
  repeats are now cheap private copies — every caller gets its OWN tree (lint's in-place flag-name
  resolution can't poison the cache), an on-disk edit always re-parses (F5/build honesty), and
  parse/IO errors propagate uncached. Bench (73-campaign arc, warm): open 1.18s → 0.79s, re-open
  1.2s → 0.5s. `lint_campaign` also resolves the campaign dir once per lint instead of per member
  (`_within(base_resolved=)` — `Path.resolve()` is syscall-priced on Windows).

### Added — THE MOGNET DONOR-FORK LANE (★ in-game proven): patch a real moogle field in place
- **`tools/mognet_donor_patch.py` + `content/mognetdonor.py`** — the 42nd moogle becomes a full
  network citizen at a REAL donor field, generated from your own install at deploy time (nothing
  SE-derived is shipped; all 7 languages; revert script emitted). Three faces, all proven on
  Kupo/field 1865: the **42nd roster row** (a stock field renders "from Kupo to Mogwai"), **letter
  content** for our variants (guarded arms spliced at ALL FOUR of the donor's letter switches —
  read-mail display + delivery announce/display/thanks, the per-letter txid triplet), and the
  **inbound give** (the donor offers a letter to our moogle inside its own Mognet flow, anchored
  after the migration guard's `Byte[1024] := 1` — the universal donor invariant).
- **Jump-table-aware `edit.insert_in_function`** — the enabling primitive: straddling jumps and
  0x06/0x0B jump tables are now FIXED on insert (crossing targets grow; a target exactly at the
  insert point flows into the fragment — the convergence-splice donor patches ride on).
- **`[savepoint.mognet]` fidelity pass** (the donor playtests' laws): Mognet is a SUBMENU — the
  moogle's menu reopens after every Mognet exit; the no-mail line is FF9's own invariant bubble
  "I want mail!  Kupo!" spoken by the moogle (the 2nd documented game-text exception,
  `docs/PROVENANCE.md`) and closes every visit including the submenu's Cancel; the letter
  header-body separator is the stock two blank lines.

### Added — the visible `[[platform]]` model (★ in-game proven) + the block documented
- **`[[platform]]` gains `prop`/`model` (+ `model_offset`, `model_pos`)** — a visible platform that
  rides with the player in lockstep: the model gets its own walk-through, walkmesh-detached object
  entry whose loop pins it to the player's live position (the 0x78 obj-var read) while a per-platform
  MAP ride-bit (`Bit[328..331]`, a new reserved band) is held by the ride function. No duration math,
  any easing, and one model serves a bidirectional zone pair — it rests wherever the last ride left
  it. Without a model every ride body is byte-identical to before (test-pinned). ★ In-game proven
  (a cask lift riding up under the player, then the `warp_to` fade tail).
- **`[[platform]]` is now documented in FORMAT.md** (it never was — v1's whole zone/land/rise/entry/
  warp_to surface plus the new model keys, and the engine visibility law: keep visible rides short,
  do big floor changes with `warp_to`, fork Pandemonium `--verbatim` for a tall faithful elevator).

### Added — from-scratch navigable jumps (`[[jump]] to =`): the copy-only gap closed (★ in-game proven)
- **`content/jump.py jump_arc_body(to, via=, steps=)`** generates FF9's real ledge-hop arc from just the
  landing point(s) — no verbatim sidecar needed. Grounded in a full-game census (51 navigable hops over
  15 fields): the Ice Cavern hop template is the game-wide modal shape, and the generator reproduces
  **all 6 of field 301's real arcs byte-for-byte** from their coords (single- and two-hop). Per hop:
  turn + wait-turn + jump anim + leap sfx (1324) + `SetupJump`/`Jump` + landing sfx (2342) + land anim;
  the engine arcs from the player's current position, so no take-off point is authored.
- **`[[jump]]` gains `to = [x, z(, y)]`** (the generated lane; `y` = the landing floor's height),
  `via = [[...]]` (intermediate landings — a multi-hop crossing like the real two-hop Ice Cavern gaps),
  `steps` (frames per hop, default 11 = the census mode; scalar or per-hop list), and `sfx = false`.
  `jump = "<file>"` stays the faithful verbatim lane; exactly one of the two is required (lint-enforced).
  Closes `FORK_FIDELITY.md`'s "jumps are copy-only" note (the save-Moogle pop-out remains, same class).

### Added — the orphan-decal gate (`world-transplant` / `transplant_region`): a third carry-time census
- **`world/orphangate.py` productizes the comp[1] fringe arc's proven rule set** (Round 10 of
  `studies/overworld-topography/GROUND-FAMILY-DECODE-2026-07-19.md`, in-game proven across 3 redress
  rounds / 15 cells on the deployed comp[1] region, 2026-07-22): a transition-vocabulary tri
  (`grassland.STRIPS` — today `('grass','desert')` or `('desert','dunes')`, any row, any orientation) is an
  **orphan** unless its neighbourhood context justifies wearing it — straddle rows (1/3) need a genuine
  same-cell straddle of the pair's two families; fringe rows (0/2) need the partner family within the
  calibrated accept radius (2 cells; the observed curvature bound is 4) — plus a second, independent
  **topo-consistency** check (a `(pair,row)` fringe group's topo is measured LIVE; a tri breaking an
  overwhelming majority is a topo/UV mismatch even with lawful context nearby — this axis is what a
  colour-band filter alone cannot see, and what let a misassigned tile slip past one).
- **Follows `wang_carry_gate`'s exact shape**: WARN by default (`ok` stays `True`, a `warn` flag surfaces
  the finding + names the cells/missing-context/remedy), `--enforce-orphan-decals` hard-fails,
  `--allow-orphan-decals` waives even then. In WARN mode (the default) the gate is **purely read-only** —
  it never mutates a byte of any mesh it inspects, so wiring it into `transplant()`/`transplant_region()`
  changes **zero** output bytes of any existing mint/carry/retile path.
- **`--redress-orphans`** auto-fixes every finding to the wearing side's plain `grassland.GROUNDS` mains —
  the arc's own proven FIX-G shape (`assign_mains` → `ground_uv`, the SAME per-cell call the shipped
  `GroundRetile` "recovered" path already uses): UV always, topo only when the tri still carries the
  STRIPS decal's own dedicated fringe topo (not yet the family's own plain-mains topo); vertex positions,
  normals and tangent[1:] are never touched. Applied **in memory, at build time, before any write** — never
  touches an already-deployed file — then the census re-runs over the mutated meshes so a fully successful
  auto-fix makes even an enforced build clean. Opt-in: changes output bytes vs. a plain carry.
- **Scope**: hooked into `transplant()`/`transplant_region()` only — `world-island`/`world-mountain`/
  `world-forest` never touch the STRIPS vocabulary at all (confirmed by grep), and `morph_in_place` has no
  donor mapping, matching both precedent gates' own scope boundary. Validated against real deployed bytes:
  the current comp[1] region censuses zero orphans (already hand-redressed), and the PRE-redress backup
  bytes (`backups/comp1-redress.20260722-140044/`) reproduce the real historical defects — including the
  exact Round-3 topo/UV mismatch at cell (305,−299) — with `--redress-orphans` fixing every one.
  `world/fuse.fuse_layout` reaches `transplant_region()` without a dedicated top-level orphan-decal
  parameter of its own — a placement dict may still set one, but absent that it stays WARN-only by
  default (safe: WARN mode never mutates a byte).

### Fixed — the orphan-decal gate now reads a RING of real context, and never guesses on an overlap
- **RULE-FIDELITY fix (2026-07-22) vs `--census3` (`comp1_orphan_redress.round3_generalized_census`)**:
  the gate's Class-A fringe-row radius search and Class-B topo-consistency group statistics were
  scoped to the just-carried region alone — the study's own instrument always reads a 1-block Moore
  RING of real bordering terrain (deployed override where one exists, else stock) alongside the
  carried core for both checks. `orphan_decal_gate` now takes an injectable `context_provider`
  (default `default_context_provider`, read-only, deployed-override-else-stock) and feeds ring
  records into both checks exactly as the study does — a thin local topo group that needed a larger
  sample to see its own minority member, and a lawful edge-fringe decal whose partner family sits
  just outside the carry, are both handled correctly now. Read-only; changes zero output bytes on
  the default (WARN, no `--redress-orphans`) path.
- **AMBIGUOUS verdict**: a cell Class A and Class B independently claim (the study's own
  `round3_build_and_gate` hard-refuses/asserts on this shape) is now its own `klass="AMBIGUOUS"`
  verdict rather than being silently folded into whichever class happened to be inserted first — it
  still counts toward `n_orphans`/`warn`/fails an enforced build, but `--redress-orphans` refuses to
  auto-fix it (never guess on an unmodelled state). Surfaced as `n_ambiguous`/`ambiguous_cells` on
  the gate result.

### Fixed — a stale atlas cache can no longer shadow the atlas the game renders
- **`world/atlas.load_atlas` now returns the atlas the ENGINE renders by default.** Previously an existing
  `StreamingAssets/.ff9atlas_*.png` extract cache always won — so on an HD-modded install (Moguri) every
  texture-judging instrument built on `load_atlas` could silently measure the VANILLA 1024×1024 atlas while
  the game rendered Moguri's HD one (terrain 2048×4096 — not square; UVs are normalized so any dims render).
  New `resolve_atlas_source(part)` mirrors `AssetManager.SearchAssetOnDisc` for
  `WorldMap/Textures/res(1_24)_<part>.png` exactly: the `Memoria.ini [Mod] FolderNames` stack high→low, then
  the game root, probing `StreamingAssets/Assets/Resources/...` before a `FF9_Data/...` fallback sweep,
  honoring a mod folder's `ModFileList.txt` loose-entry gate (MoguriMain ships one). A loose override is read
  directly and never cached; the extract cache only ever serves the BUNDLE and is keyed to its source
  `p0data*.bin` (size+mtime) via a `.src.json` sidecar — a sidecar-less cache is never trusted, and the
  legacy artifact is deleted once a loose override is what renders. `load_atlas(source="bundle")` /
  `world-atlas-extract --source bundle` keep the vanilla atlas reachable (the extract CLI now reports the
  resolved source + real dimensions).

### Added — Workspace FIELD card picker (region-divided)
- **A region-divided card view over FF9's ~818 real fields** (`workspace/fieldcards.py`
  `FieldCardPicker`): every field as a card of its actual pre-rendered background, with a region list
  (Prima Vista, A. Castle, Alexandria, … — derived from the fields' place names, ordered by first
  field id ≈ story order) dividing the catalog, plus search by place/room/id/FBG name. Opened from the
  Import tab (**Cards…** beside Find…) and from the realfield picker (**Card view…**) — the pick fills
  the fork-source box. Art rides the SHARED field thumbnail service (the same composites the campaign
  Map shows, so caches are shared both ways), requested only for the cards in view; a machine without
  the install degrades to labeled cards.

### Added — Workspace model CARD picker + no-geometry filter; preview caching pass
- **A card-grid model picker** (`workspace/modelcards.py` `ModelCardPicker`): browse the ~2000-model GEO
  catalog as big thumbnail CARDS (search + group / field-only filters, double-click to pick). Opened from
  the Models tab (**Cards…**) — picking selects that model in the tab — and from any form's catalog
  picker on the `model` kind (**Card view…**), answering the form field directly. Renders are requested
  **only for the cards in view** (scroll-driven, debounced), so opening it never floods the render queue.
- **"Hide models with no geometry"** — a new toggle on both the Models tab (opt-in) and the card picker
  (default on) drops the ids the render worker has PROBED as unshipped (PSX-era catalog leftovers; the
  `absent` sidecars, now scanned by `thumbcache.absent_ids()`). The count label reports how many rows are
  hidden, and the set grows live as previews render (`ModelThumbService.missed`). A fresh cache honestly
  hides nothing.
- **Preview caching/performance**: both thumbnail services now answer from the WARM DISK CACHE on the
  GUI thread (one stat) instead of re-queuing every previously-rendered thumb through the worker each
  session — field art shows instantly on campaign open and model list icons on first fill; the Models
  list also memoizes decoded row icons (a search keystroke used to re-load every cached PNG from disk)
  and skips render requests for known no-geometry ids.

### Added — `world-island` OPT-IN rolling relief (THE DEAD-RELIEF RESURRECTION)
- **`world-island --relief` adds gentle inland undulation to minted islands** — the resurrection of the
  ambient relief field RETIRED 2026-07-15 (THE DEAD-RELIEF DISCOVERY: the first `relief_field` keyed a
  donor block's LOCAL 4u lattice while `fill_y` sampled it with WORLD coords, so it read 0.0 everywhere
  off block (0,0)). The rebuild is **not** a re-key of that single-block snapshot (which was also
  non-tileable) — it is a **deterministic WORLD-XZ VALUE-NOISE field** (`grassland.relief(x, z, seed,
  amp)` + `relief_fade`): 2 octaves (base period 20u + detail 10u), default amp 1.3, scaled per ground
  family by `GROUNDS[..]["relief_scale"]` (grass 1.0, desert 1.6). Because it is a PURE function of world
  (x, z), the frame bug **cannot recur** (same world point → same height) and cross-block seams **weld by
  construction** (a block-local field would crack them). **Opt-in — default OFF ⇒ byte-identity**
  (`relief_amp=0` returns `land_height` unchanged; all 17 world-island oracle blocks re-mint
  hash-identical, the same no-op the retire proved). CLI: `--relief` / `--relief-amp N` (default 1.3) /
  `--relief-seed N` (default from the centre). The rim-weld short-circuit the retire dropped is
  **restored** (rim vertices → exactly `land_height`) plus a smoothstep FADE (fade 2→12u ≈ one
  wavelength) so the wall-top ring never moves. New `verify_landmass` **slope-envelope gate**
  (`main_slope_p99 ≤ 28.6` = the measured lowland-grass ceiling; bites an over-amplitude mint, vacuous for
  flat). Calibrated on stock lowland (detrended grass std ~0.5, slope p99 ~15-33, wavelength ~20u); the
  field measures std 0.58 / slope p99 11 / max 15 deg (>2.4× walkability margin), position-independent.
  Relief is mutually exclusive with `world-hill`/`world-forest`/`world-mountain` per island (the 2.4u
  ROLLING-RELIEF ENVELOPE gate is the backstop). Tests: 7 new in `tests/test_world_island.py`
  (world-XZ purity/position-independence, seed decorrelation, fade-to-zero at shore, relief-off
  byte-identity, in-envelope gates-clean, over-amplitude refusal, cross-border weld). Study record +
  offline eye: `studies/overworld-topography/README.md` §THE ROLLING-RELIEF RESURRECTION, `relief_eye.py`.

### Added — overworld grid-bounds gate (the 24×20 block grid)
- **`world-island` / `build_landmass` and the loose-mesh deploy layer now refuse an OFF-GRID target.**
  The engine's world is a fixed **24×20** block grid (`WMWorld.BuildBlockArray = new WMBlock[24, 20]`;
  cols 0..23, rows 0..19; world x 0..1535, z 0..−1279). A landmass whose footprint spills off it streams
  nothing — the overrides are dead files — and the OPEN-OCEAN TARGET check was **vacuously satisfied off
  the map edge** (no mesh assets because there is no map), so nothing caught a dunes-field mint that landed
  on rows 20–22 until the user's debug-menu teleport bounced. New single source of truth
  `mesh.GRID_COLS/GRID_ROWS = 24, 20` + `mesh.block_in_grid` / `mesh.require_block_in_grid` (cited to
  `WMWorld.cs:1675` and the debug-menu bounds `Ff9mkDebugMenu.cs:1595`); `terrain.py`/`water.py`/
  `transplant.py` re-export `GRID_X/GRID_Y` from it. `build_landmass` refuses before building a `BlockMesh`
  (naming every off-grid block); `mesh.deploy_override` / `deploy_donor_sidecar` refuse before touching the
  filesystem (belt-and-braces for any direct-deploy path). Tests: `tests/test_world_grid_bounds.py`.

### Added — battle locations: `encounters` verb + `battle.locate` (scene↔place census, monster names)
- **`ff9mapkit encounters`** answers "what battles are in Evil Forest" and "where does a Goblin appear"
  — the join FF9 never ships: each field's own `.eb` names its battle scenes (`SetRandomBattles` /
  `Battle`/`BattleEx`, decoded by the existing `eventscan`), joined to `region_catalog.toml`'s 73
  story-visit arcs and to each scene's real enemy display names. No args = a per-place summary +
  coverage totals; a query auto-detects a place, monster, or `BSC_` scene name/id (`--monster`/`--place`
  force an axis, `--scene` prints one scene's places + monster/attack names, `--unresolved` prints the
  honest gap report, `--lang` picks the name language). Distinct from `scenes` (bare id/name catalog)
  and `world-encounters` (overworld terrain table only).
- **`ff9mapkit.battle.locate`** — the read-live engine underneath: an ~6s census over all 818 real
  fields (zero computed operands in the whole corpus; scene id 0 is a real scene), honest per-scene
  classification (`placed` 284 / `model-bucket` 176 / `overworld` 274 / `unplaced` 122 of 856), and a
  bulk monster-name extractor that resolves battle text through `mainData`'s ResourceManager container
  path (battle and field `.mes` share bare numeric names inside `resources.assets` — name-matching
  returns the wrong text) in ONE pass instead of per-scene 590MB reloads. Cached under the gitignored
  `provision.cache_dir()/battlemap/` (cold ~9s, warm ~0.006s; `--force` rebuilds); extracted content is
  never committed as repo data.
- **`battle-scene <donor>`** now prints each enemy type's real display name and a "found in:
  <place> (field N, kind)" line. **InfoHub** scene entries show BSC name, classification, enemies, and
  place; the Workspace detail pane wires it lazily via a new `scene_usage_fn` hook (separate from the
  model `usage_fn` — the two id spaces collide numerically).
- A new `engine` block reports whether Memoria is installed, whether the Dream World IX patches were
  applied (detected via the `dwix-engine-backups/` dirs our installer leaves), and — when they weren't —
  which pillars already work unmodified (novel fields, models, battle, audio, playable characters) versus
  which need the bundle (forked real fields, the `world-*` overworld commands). No bundle zip required.
- The installed engine's compile date is decoded from its FileVersion alone (`AssemblyVersion("1.1.*")`
  fills the build field with days since 2000-01-01); a drift of more than ~180 days from the pinned base
  adds a note that the prebuilt bundle may not be a clean match and to build from `memoria-patches/`
  instead. Advisory only — nothing here affects `doctor`'s exit code.

### Added — overworld sea-carry gates (`world-transplant` / `transplant_region`)
- **The effective-prefab gate + auto-arm** — the s34 sea→land divert binds a cell's sub-mesh overrides
  only for the transforms its *effective* prefab exposes, looked up by `transform.name`: an un-armed
  ocean cell loads the generic `SeaBlockPrefab` whose only transform is **`Sea4`**, so every other emitted
  layer (Sea3/Sea5/Beach1…) is silently dropped (holes + a pale/black void — the (11,19) bug). A
  water-only carry that emits more than one sea layer now **auto-arms** the divert with a degenerate,
  never-bound `Terrain` stub (`mesh.stub_terrain_mesh`: one zero-area tri, `tangent.x = 4078` = the
  placement IDALL-skip, byte-identical to the in-game-proven (11,19) fix) plus the `Donor.txt` sidecar, so
  each layer binds its own material. The stub is provably harmless — a water-only donor prefab has no
  `TerrainForm1`, so `LoadBlock`'s `if (prefab.TerrainForm1)` branch never binds it — and idempotent (a
  cell already shipping a Terrain override is left byte-unchanged). `auto_mirror` needs no change: because
  `terrain` joins the overridden set, the Disc4 free-ride pin computes no extras. The gate still **fails**
  a carry that emits a layer the armed donor prefab cannot bind.
- **The Wang-carry gate** — a post-carry, land-aware marching-band edge census of the carried cells' outer
  frame: a shallow/transition tile abutting the open-ocean deep ring with no transition ring is a cropped-
  Wang seam (the 17 rim seams the (8,17)+2×2 island carry introduced). The predicate is **sound** — a
  map-wide census of shipping FF9 finds **zero** sea3-directly-abuts-sea4 edges across any block border
  (all 194 shallow→deep transitions are sea5-mediated; `studies/overworld-topography/wang_seam_census.py`),
  so a flagged edge is a real seam. **Report-only by default, but now WARNS visibly** — `world-transplant`
  prints a `!! WARNING wang-carry: N cropped-Wang frame seam(s)…` line (no longer a bare `-> ok`) pointing
  to the re-tile / `--enforce-wang-carry` / `--allow-wang-seams`. It does *not* refuse by default because
  carrying **any** coastal island standalone necessarily crops the neighbour blocks that hosted its sea5
  transition rings, so a real coastal donor (e.g. (7,17) alone → 16 flagged edges) legitimately produces
  frame seams, fixed by a human-reviewed post-carry re-tile (the shallow-rim look at the exact carry is the
  user's visual call, Hard-Constraint S2). A **donor-baseline subtraction does not enable a safe hard-fail
  default**: with zero pre-existing sea3-abuts-deep edges anywhere, there is nothing to subtract — every
  flagged sea3 frame edge is crop-introduced, so the subtraction collapses to the raw count and would
  refuse every coastal carry (empirically the donor-outward-deep baseline calls 15/16 of the proven (7,17)
  carry "introduced"). `--enforce-wang-carry` hard-fails on any incoherent frame edge (a fresh mint onto
  known-deep open ocean, or a post-retile CI check); `--allow-wang-seams` waives even then. Both gates are
  byte-neutral over every already-deployed lawful carry.
- **The Wang-carry gate learns the coastal shades (Sea1/Sea2).** The gate's shade grid binned only the
  *deep* Sea3/4/5 alphabet, so a **Sea1/Sea2** frame tile read as deep and was never flagged — the exact
  class the `{sea1,sea5}` ladder had to close by hand on the deployed island (2 sea1|sea4 sand-spit corner
  tiles at (12,18)). The gate now bins the coastal shades too (`_sea_shallow_grid`) and flags a Sea1/Sea2
  frame tile facing the deep ring, because stock authors `sea1|sea4` and `sea2|sea4` **zero** times map-wide
  (`studies/overworld-topography/s12_stock_map_census_opus.py`, land-aware, interior + cross-block): a sea1
  tile's *deepest* lawful neighbour is sea5, a sea2 tile's is sea3 (the ring ladder
  `sea4>sea5>sea3>sea1>sea2>beach1>land`), so neither ever faces the deep ring. The lawful set is
  byte-derived, never invented — `transplant.SEA_ADJ_LAWFUL` / `sea_adjacent_lawful()`, with the measured
  stock counts cited per pair (sea1|sea3 588, sea2|sea1 517/488, sea1|sea5 78, sea2|sea3 9, shore contacts
  sea1|beach1 78 / sea2|beach1 465; off-language sea1|sea4 0, sea2|sea4 0, sea2|sea5 0). The report gains
  **additive** keys — `incoherent_deep` (sea3/mis-sea5, byte-identical to the old count) + `incoherent_shallow`
  (sea1/sea2) — and the two systems are mutually exclusive per edge, so the deep verdicts never reclassify.
  The lone interior donor-verbatim `sea2|sea4` tile at (12,19) is an interior edge the frame census never
  sees, so it never false-positives. Public behaviour is unchanged: warn-by-default, `--enforce-wang-carry`
  refuses, `--allow-wang-seams` waives. A fresh `world-transplant --size 2 --donor 8,17` now warns about
  **both** crop classes at carry time (12 deep + 5 shallow), so the sand-spit corner is caught before deploy
  instead of after a playtest.

### Changed — the in-game debug menu: functionality round
- **Three tabs** (Go / Cheats / Flags): Time merged into Cheats as a "Time scale" section. The Go tab's
  "More options" hide-toggle is gone — the entrance/scenario fields are one always-visible row. New
  **Recent fields** chips (the last 6 fields you were on or warped to, session-scoped) under Favorites —
  the everyday 2-3-field bounce no longer needs pins or typing. The screen-blanking "Break control
  (test)" button is removed (the s39 self-heal it validated is long proven). One type step up across the
  whole menu (15px controls on 32px rows, 20px title) with brighter secondary text and full-color
  section headers.

### Changed — the in-game debug menu hotkey is now `~` (tilde/backquote), was F6
- Stock Memoria binds **F6 to its LvMax cheat** (F1–F9 are all cheat/booster keys), and the menu's
  early intercept swallowed it; BackQuote is bound to nothing engine-wide. Engine patch
  `s43-debug-menu-ux-tilde` (rides the next engine-bundle rebuild). Because tilde types a character,
  the toggle is suppressed while a menu text box is focused. Same round: a menu UX pass — one prefs
  row, per-tab scroll reset, boxed status bar, bolder section titles, brighter readouts, the battle
  diorama bench moved below the everyday Go actions, an in-menu "~ toggles" hint, and the Flags batch
  "bad index" error now prints the op grammar. Docs and tool output say `~` throughout; historical
  release notes and studies keep F6 as a record.

## [1.0.0b17] - 2026-07-19 — The moogle letter network, experimental co-op, and living overworld terrain

### Fixed — THE VANILLA SQUAT: custom dialogue was overwriting real locations' text
- A field's dialogue is keyed by mesID in one flat global namespace shared with the BASE GAME, and
  `FF9TextTool` merges every source per-txid with the base game applied first — so custom text on a REAL
  block overwrote that location's own dialogue, needing no stacked mod folder at all. The kit default
  **1073 is Black Mage Village**; the World Hub's 8 is Ice Cavern; 22 is Lindblum Castle. The old cure for
  the cross-folder shadow ("pick a real MesDB id no higher folder defines") is what caused it: all 64 real
  blocks are owned. `text_block` now defaults to the field's **own id** and emits its own
  `MessageFile` registration; forks keep their donor's block (voice-acting and the dual-language remap key
  off it). Identity, not an offset band — mesID *consumption* is Int16, so `40000+id` wraps and loads zero
  text.
- The collision guard now reports that axis too (it called all three live corruptions CLEAR), and suggests
  free custom ids instead of real in-use blocks. Per-language sweep; fork exemption scoped to the donor's
  own block; wired into the journey single-folder and hub installs, which had no text check at all.
- `deploy_field` carries the `MessageFile` line into the live `DictionaryPatch.txt`, before the `FieldScene`
  line — it rebuilds that file from parts rather than copying the dist's, so the registration was dropped
  and the field black-screened (`DataPatchers` skips a scene whose mesID fails the `MesDB` gate).
- `ff9mapkit import` passes the donor's block through; it previously emitted 1073 for every fork.

### Fixed — the 2026-07 adversarial-review pass: 47 defects across the whole kit
- A package-wide adversarial review (24 subsystem reviewers, every finding independently
  refuted-or-confirmed) confirmed 48 defects; 47 are fixed here (1 was informational).
  The worst, most severe first: `bgi.rebuild_neighbors` refuses a non-manifold walkmesh edge
  (3+ triangles on one edge — previously silently mislinked neighbors into a corrupt shipped
  `.bgi`); `deploy-campaign` restores the pre-install snapshot when the wholesale folder
  replace fails partway (previously a half-installed live folder with no revert script); a
  journey whose `entry.campaign` names a non-member campaign is a clean `JourneyError` at all
  three consumption sites (previously a raw `KeyError` from lint itself); a `[[platform]]`
  `land=` carry guards the zero-span interpolation at runtime (previously a divide-by-zero
  fling whenever the boarding floor's height equals the landing height); and
  `insert_in_function`'s jump-straddle safety check reads `JMP_IFNOT` UNSIGNED like the engine
  (a `raw>=0x8000` straddle previously slipped through and silently corrupted the `.eb`).
- Atomicity + backup discipline, kit-wide: the new shared `fsutil.atomic_write_bytes/text`
  (sibling `.tmp` + `os.replace`) now backs every load-bearing writer — the save container
  (`FF9Save.write`), `Memoria.ini` (both coop writers, and `ensure_folder_registered` now
  takes the same timestamped backup `write_netsync` always did), `DictionaryPatch.txt`
  (model mint/anim/strip), the form editor's `field.toml` save, engine-DLL installs, and the
  sound manifest (which is also only written AFTER a successful OGG encode). Save backups are
  collision-proof within the same second everywhere (`save_items`, `save.apply_story_edit`,
  and the `save-edit --in-place` CLI backup all probe for a free name instead of truncating
  an existing backup).
- The rest, briefly: `eventscan` no longer crashes on computed InitObject/STARTSEQ operands
  (skips what it can't prove, like its sibling guards); the scene.toml merge no longer drops
  unnamed content items; a malformed `CAMERA` line is a hard parse error, not a silent
  default camera; a field revert can no longer claim another mod's same-numbered `3DModel`
  registration; the top-level `--game`/`--mod-folder` survive every subcommand that
  redeclares them (`argparse.SUPPRESS` sweep — `world-encounters --config` consequently
  inherits the standard `FF9CustomMap` default rather than demanding its own flag);
  `world-deploy` refuses `--lift/--spike` composed with a reshape instead of silently
  dropping the reshape; `[startup] words` accepts its full documented UInt16 range
  (`region`'s `GLOB_UINT16` consts now pack unsigned); a `[[chest]]` `gil` above 65535 is a
  build-time refusal (the popup's engine text slot is 2 bytes — an honest error beats a
  wrapped number); duplicate-INDEX `[[flag]]`s and same-name-different-content custom
  statuses are build errors; `requires_flag` + `requires_flag_clear` together is rejected on
  every block type (not just `[[choice]]`/`[[cutscene]]`); the editor preserves cutscene
  `actor`/`with_prev` on step updates and escapes all control characters in emitted TOML
  strings; `[journey.tuning]` entries the tuning dialog can't represent are preserved with a
  visible warning instead of silently deleted; plus HiDPI campaign-map thumbnails, the
  Workspace logic-map cache made content-aware (stale on the very first edit before), the
  `blob_cliff_block_mesh` winding fix now applied to the serialized index buffer, `read_clip`
  through the O(1) anim index, an LRU bound on the mod-bundle cache, deploy tempdir cleanup,
  IPv6 relay-host bracket handling, weapon-model mints deferred until the whole item pass
  validates, and `arc_id_base` doing a real interval-overlap check against the reserved
  9000–9012 world band.

### Added — `--diorama on|off`: the battle diorama's config surface (s40 engine)
- The s40 engine's `[Netsync] Diorama` knob (default ON: a following guest's screen boots the
  host's battles live, render-only) joins the established play-style surface: `coop host|join
  --diorama on|off` (written only when given, like every play-style flag), a `coop show` line
  (an absent key reads as the engine default ON), and a Workspace Co-op tab checkbox that greys
  out when the installed DLL predates s40 (`NetSyncDiorama` scan) so the key is never written
  for an engine that can't read it.

### Added — THE BEACH TRANSLATION LAW: the desert sand band (family-keyed beach verbs)
- The desert-beach study (2026-07-15, `studies/overworld-topography/desert_beach_*.py`)
  measured stock desert beaches (14 Outer-Continent blocks; 112 map-wide sand↔topo-17 back
  welds): the topo-32 desert sand band is the grass band's structure at its own atlas spot —
  the u-strip shifted exactly +335/1024 texels (P/Q split preserved) with its own
  single-valued v pins (run 548→579, cap 580→611; the ribbon is 2 texels taller), foam
  universal, and the sand topo family-keyed 1:1 with the backing ground (zero mixed blocks).
  `coastmorph.SAND_BANDS` + per-donor auto-detection now run every sand-band verb
  (`beach_mint`/`virgin_mint`/`sand_rebuild`/`cap_rebuild`/`beach_slide`/`beach_reshape`)
  on either family; grass is byte-frozen through the refactor (the 44 golden tests are the
  proof) and the desert side is proven against every real desert beach block (decode 82%
  vs grass 73%; identity rebuilds green). topo 33 = the Lost Continent's foam-less frozen
  shore (+330 texels) — measured, not yet mintable.

### Fixed — `morph_in_place` silently dropped emissions into parts the cell doesn't carry
- An in-place morph on a real cell whose prefab lacks a part's transform (e.g. minting a
  beach on a never-beached block: no Beach1 to bind an override to) used to skip the part
  entirely — INCLUDING tweak emissions into it — while the tweak gates still read clean, so
  a deploy could ship a beach with no foam/wash. It now refuses actionably, naming the part
  and the eaten tri count.

### Added — five more ground families: THE TRANSLATION LAW IS UNIVERSAL
- The ground-families census (`studies/overworld-topography/ground_families_anatomy.py`,
  2026-07-15) ran the desert method over every remaining stock walkable ground: each one is the
  grass mains 2×2 translated in the atlas, outer-bound byte-exact at 5dp (the grass control
  recovers delta (0,0) with zero spread; dirt topo-19/20 recover the desert constants exactly —
  the "in-family ids are gameplay variants" model byte-proven). `grassland.GROUNDS` (and so
  `world-island --ground` / `world-mountain --ground`) grew: **scrub** (topo 4, the grass↔dirt
  ecotone set), **brush** (topo 38 — whose stock cliff wall is measurably the DESERT wall),
  **snow** (topo 27, with its own measured icy wall band), **canyon** (topo 45, red-rock wall
  band), **dunes** (topo 41 — its own pale-sand set, the one family-model exception). Scrub and
  dunes never coast in stock and borrow the desert wall. Grass and desert stay byte-identical
  (both frozen identity acceptances pass unchanged); constants pinned in
  `test_ground_families_registry`.
- The ground-sampler playtest (five one-block islets, one per family) added a stock-role CLASS
  per family (`GROUNDS[..]["cls"]`): grass/desert/snow/canyon are **island**-class (snow
  sampler-proven; canyon pending a verbatim compare); **scrub** is a *transition* seam set (a
  filled field shows raw tiling mismatches — stock only lays it as narrow grass↔dirt strips),
  **brush** a *slope* set (flat fills read as brush canopy), **dunes** an *interior* fill
  (no native coast). `world-island` prints a note when minting a non-island-class ground.

### Removed — `world-island`: the ambient rolling-relief field (THE DEAD-RELIEF DISCOVERY)
- The desert tile fidelity check (2026-07-15) found `relief="auto"` had NEVER applied: the field
  keyed its lattice on the donor block's LOCAL 4u nodes (around world block (0,0)) while the mint
  sampled it with WORLD coordinates — 0.0 everywhere in practice, so every island ever minted is
  flat. Flat interiors are repeatedly in-game approved (up to an r52 pure-plain desert island:
  "this looks like a fine desert"), so the dead plumbing is RETIRED rather than fixed:
  `grassland.relief_field`/`relief_at` and `build_landmass(relief=...)` are removed, `--flat` now
  means only "skip the verbatim meadow stamps", and docs state the interior is flat at `--height`
  by design (explicit height = `world-hill`/`world-forest`/`world-mountain`). **Byte-identity
  preserved:** removing a `+0.0` changes no floats — a post-change re-mint of the r52 desert
  island reproduces the deployed files byte-for-byte. Resurrection notes for continent-scale
  plains (per-ground measured relief + the frame fix) live in
  `studies/overworld-topography/README.md` (THE DESERT TILE FIDELITY CHECK).

### Fixed — `world-island`: a concave corner dent could ship a one-triangle grass hole
- In-game confirmed (2026-07-13, `--center 160,-1246 --radius 31 --seed 42`): Block[2][19] shipped
  with one grass face MISSING at the rim — a dark sliver through the grass, a closed 3-cycle of
  once-edges at world (143–144, y 3.2, z −1262..−1265). Root cause: the grass triangulation is an
  UNCONSTRAINED Delaunay — at a concave corner dent it may legally pick the other diagonal of the
  quad spanning the notch, so the rim ring edge (the wall-top weld line) is not a triangulation
  edge at all; the centroid keep-filter then drops both cover triangles and the face between the
  wall top and the grass is emitted by nobody. `build_landmass` now runs constrained ring-edge
  RECOVERY (Sloan-style diagonal flips) after the Delaunay; a 60-seed sweep found the same latent
  defect in 2 more seeds (34, 37 — multi-flip cascades included), all clean after recovery.
- **Byte-identity preserved for proven mints:** with zero flips the triangulation is returned
  untouched — the island E baseline (seed 55, the world-forest/world-hill identity proof) needs
  zero flips and re-passes the full mint→forest→hill zero-byte-diff acceptance against the
  deployed, in-game-proven files.
- New CLOSED-SURFACE GATE in `verify_landmass` (and thus the deploy refusal): a position-welded
  once-edge may lie only on the y=0 sea-skirt ring (where the wall base meets the separate Sea4
  plane); `open_edges` / `missing_faces` (once-edge 3-cycles) join the report and `clean`. The old
  30×30 sampled-holes gate could never see a sub-sample-spacing missing face. (Rounded-degenerate
  edge keys are skipped: the border clip lawfully mints ~0.0005u hairline cut-vert pairs.)

### Added — `world-entrance --nameplate-name`: a custom-named native overworld entrance (AREA-switch surgery)
- `world-entrance --field-direct <id> --nameplate-name "Waystation"` authors a custom overworld entrance that
  runs the game's **real native flow**, so its approach nameplate shows a genuine **custom location name** (+ the
  native "Enter with [X]" dialog). It repoints a **dead** AREA-switch case → a tiny appended handler `[set the
  location's explored bit] + Field(<id>)`, writes the **stock** dispatcher trigger to that case, and registers the
  name — the entrance is indistinguishable from a real town's, so none of the self-timing failure modes apply.
- The mechanism, pinned over the investigation: the approach nameplate name is **world text block 68** txid-0
  `split[case]` (`SetTextVariable(0, Byte[24])` + a `[TEXT=0,0]` tag → `GetTableText(0)[Byte[24]]`), **not**
  `worldLocationText` (that feeds the in-menu header). The kit's `world.navimap` writes block 68; a location reads
  "?" until its known bit (`gEventGlobal[92/94/96/98]`, per case range) is set — the handler sets it on entry, so
  the plate faithfully shows "?" until first visit, then the name. The default case is 53 (a placeholder slot with
  no live map-marker side effect).
- New generic tooling: `eb.edit.repoint_switch_case` / `find_switch` / `switch_case_reloff_pos` — a contiguous
  (0x0B/0x0D) switch-arm repoint that appends a handler and rewrites one 2-byte reloffset, refuses a live (mapped)
  case, and asserts round-trip identity. Round-trip byte-exact across all 9 free-roam dispatchers × 7 languages.
  (The earlier self-summon `--action-prompt --nameplate` path is superseded — kept as a flag.)

### Fixed — `world-entrance` worldmap EXIT fades out before the transition (was a hard cut)
- Leaving a field back to the overworld hard-cut instead of fading. The kit carries only the SHARED exit
  cascade SUFFIX (routing + the WorldMap arms); each real exit field's fade lives in its per-field HEAD,
  which the extraction drops. `worldmap_exit_body` now prepends `exit_fade()` = `DisableMove` +
  `FadeFilter(6,24,white)` + `Wait(25)` (matching field 2800's real exit head, the same mode-6 fade the
  choice/gateway warps use) before the arrive/key writes. Default on (`fade=True`); byte-asserted test.

### Added — `world-entrance --action-prompt`: the faithful "!" confirm-to-enter entrance
- Correcting an earlier wrong claim: **stock FF9 overworld town/dungeon entry is CONFIRM-gated, not
  walk-on.** The real dispatcher's fade→`Field()` block is guarded by `B_KEYON(Confirm)` (the
  `0x20000` button mask) — you stand on the tile and press Confirm to enter. (The "walk-on"
  reading was a mis-decode: the RPN operator `0x4F` is `B_KEYON`, a controller read, not a field
  opcode.) Our `--field-direct` trigger warped immediately on walk-on, skipping that gate.
- `world-entrance --field-direct <id> --action-prompt` now builds the faithful entrance: the tile
  trigger (which the engine re-fires every frame you stand on it) raises the `FICON` "!" bubble and
  warps only on a Confirm press — the `B_KEYON(Confirm)` test byte-copied from the real dispatcher
  gate. Default (no flag) stays auto-warp (fine for scripted/cutscene entrances). Pairs with
  `--trigger-only` to retrofit an already-authored entrance.

### Fixed — `world-entrance --field-direct` now performs the real zone-in (fade + arrival sentinel)
- The direct trigger used to warp `Field(N)` bare, bypassing the choreography the real
  `Byte[39]`+`RunScriptAsync` handshake reaches in the dispatcher's main loop — so a custom
  destination loaded IN THE CLEAR: no fade-to-black, the smooth-cam settle fully visible (in-game
  report on the waystation entrance), and the destination read a STALE last-gateway `D8:2`. The
  trigger body now carries the real run, byte-identical to WORLD00's own (donor-oracle test):
  `DisableMove/DisableMenu` + window cleanup + the two PSX worldcodes (Memoria stubs, carried for
  fidelity) + `FadeFilter` to black (24 frames) + `Wait(25)` + `D8:2 = 9999` (the worldmap-arrival
  entrance sentinel) + the ready poll, then `Field(N)`.
- New `world-entrance --trigger-only`: re-deploy just the dispatcher trigger funcs (deployed
  terrain / event tiles / building untouched) — the refresh mode for picking up a trigger-body
  kit upgrade on an already-authored entrance (a full re-run without the original `--building`
  would re-stamp event tiles without the building-hull exclusion).

### Added — `entry_settle = "auto"`: the computed entry black-hold (field-entry rung 7)
- `[camera] entry_settle = "auto"` now COMPUTES the frames held black on entry instead of
  hand-copying "the hub precedent" (45). The estimator (`content.entry_settle`) replicates the
  engine's smooth-cam exactly (Memoria `FieldMap.cs`): the camera's target is the player-aim's
  clamped GTE screen position (aim = spawn + `charAimHeight` 324, the `.bgx` Viewport clamp), it
  rests at the bare projection offset until the player binds, and it eases geometrically by
  `CameraStabilizer/100` per frame — so the hold = bind delay + `ln(delta/0.25px) / −ln(0.85)`,
  rounded up to a multiple of 5 and clamped to 20–90. Calibrated against the in-game-proven holds
  (hub 45/60, waystation 45; 90 read as over-long): all three compute 45–50. A sub-pixel delta
  returns 0 (nothing to hide — byte-identical build); an offline-unresolvable camera falls back
  to the proven 45 with a warning. Best-effort: `CameraStabilizer` is per-user (baked for the
  default 85).
- The chosen value is surfaced in the build output and by `lint` (which also now treats `"auto"`
  as legal, reports what it resolves to, and counts it in the multicam-disagreement check).
- `"auto"` is accepted everywhere the key lives: the `[hub]` generator (emitted quoted), the
  Workspace Camera panel (type `auto` in the entry-settle box), and `fork-report` now suggests
  `entry_settle = "auto"` for scrolling synth forks. The bundled waystation example switched to
  it (computes 50; shipped 45 before).

### Added — battle co-op + visitor mode reach the CLI and the Workspace Co-op tab
- `ff9mapkit coop host|join` grows the s37 play-style flags, each written to `[Netsync]` only when
  given (re-runs never clobber hand tuning): `--guest-slots` (which of YOUR party slots the other
  player commands in battle — human party positions 1-4, `'2,3'`, `'all'`, `'none'`),
  `--guest-wait` (seconds a guest turn may freeze the ATB gauges; 0 = no cap), `--ghost-as`
  (visitor mode: dress their ghost as `auto`/a playable name/`off`), and `--follow-host on|off`
  (guest side: auto-warp to the host's field + own-encounter pause). Unknown outfit names and bad
  slot specs refuse up front — before the room build — instead of silently un-dressing in-engine.
- New `ff9mapkit coop show`: the current `[Netsync]` config printed in human terms (read-only,
  safe with the game running).
- The Workspace **Co-op** tab gains a **Play style** panel mirroring the same four knobs (slot
  checkboxes, wait-cap spinner, outfit picker, follow-host toggle) with its own **Apply** button —
  the engine hot-reloads `[Netsync]`, so changes land in a running game, mid-session, in a couple
  of seconds. The panel reads its state from Memoria.ini on refresh, feeds Start co-op, and greys
  out with a pointer when the engine predates s37 (detection: `NetSyncBattle` in the DLL).

### Added — `world-mirror`: custom overworld land now survives disc 4
- THE DISC-4 GAP (found in-game: "the island no longer exists when I switch to Disc 4"): the
  overworld ships exactly TWO asset trees — `worldmap/disc1` (serving discs 1–3) and
  `worldmap/disc4` (its own art; only `WorldDisc1`/`WorldDisc4` prefabs exist) — and every s34
  lookup (override files, `Donor.txt` sidecars, the reclaim fallback prefab) keys on the engine's
  `currentDisc`. Anything deployed only under `Disc1/` vanishes once the scenario (or the F6 disc
  switch) crosses the disc-4 threshold.
- `world-mirror --mod-folder M` copies every Block override + sidecar into the `Disc4` tree,
  gated per cell (the destination's real cell must be open ocean or byte-identical across discs —
  an `--in-place` edit of a block that differs, e.g. (9,17), skips with a warning), and PINS a
  sidecar cell's un-overridden donor-prefab free-ride parts (falls/rivers/objects) as explicit
  source-disc-byte overrides — the disc-4 Daguerreo donors genuinely differ, so without the pin
  the mirrored island would wear disc-4 variants on disc-1 terrain. Run it after any
  custom-ocean world deploy; RELAUNCH to apply.

### Added — `--ground desert`: a second walkable ground family (THE TRANSLATION LAWS)
- The desert anatomy (`studies/overworld-topography/desert_ground_anatomy.py`) proved topo-17
  wasteland speaks the grass ground grammar — exact linear-in-XZ per 4u cell, one 128px tile
  per cell, 4 rotations, grass handedness, avoid-repeat neighbours — with its mains 2×2 rects
  and its coastal cliff-wall band each sitting at a TRANSLATED atlas spot, byte-exact at 5dp:
  mains (+0.65332, −0.09863), wall (−0.27127, −0.02066). `grassland.GROUNDS` records the
  families; `ground_uv`/`ground_main_region` re-base the proven grass machinery.
- `world-island --ground desert` mints a topo-17 desert island (desert mains + the desert
  cliff band; meadow stamps are grass vocabulary and disable); `world-mountain --ground
  desert` makes the carve's plain-ground checks, zip annulus (UVs + topograph), and rim
  probes speak the bench's family. Grass is the bit-frozen identity: both byte-identity
  acceptances (the Uaho bench AND island E) pass unchanged through the threading, and the
  full desert path runs green offline end-to-end (desert mint → verify → the crag carve).

### Added — `world-mountain`: carry a real rock massif onto a deployed island
- The in-game-approved Uaho carry study (`massif_carry.py`, 2026-07-13 — "the cliff is great —
  walkable, seams against the grass great") is now a kit verb (`interior.carve_mountain`):
  * `world-mountain --mod-folder M --near WX,WZ` (or `--center` exact, rotation 0) carries the
    donor block's REAL massif whole — the largest topo-49/7/62 rock component + enclosed raised
    tris + the donor-conditional alcove floor + the Object-mesh APERTURE PLUGS wearing the rock
    collar's own affine UV chart (small mountains are terrain+object ensembles; `--donor`
    defaults to `0,0` = Uaho, the only donor with an anatomy study behind it).
  * THE ROCK-RIGID LAW: carried rock never deforms beyond the de-tilt affine + the vertical
    anchor; ALL seating deformation goes to the grass as a weld-safe per-POSITION pure-Y apron
    lift (worldmap meshes don't share vertex entries — a one-sided lift splits the weld). Hole
    carve + a minimal-total-chord DP zip + an apron normal re-smooth close the seam; the
    placement scan (exact 90° rotations as fallbacks) keeps the whole band inside ONE block.
  * Gates: rim/aperture accounting, baseline-subtracted once-edges, ROCK-RIGID drift < 3.5%,
    zip rise/winding envelope, apron slope ≤ 29.5°, rock/grass placement probes, the
    Moguri-atlas alpha gate (when installed), and the census.
  * THE DONOR-DISPATCH STRIP: a carried IDALL keeps its topograph + flags but drops the donor's
    event/area bits — dispatch CONTEXT that is meaningless and hazardous on a custom island
    (Uaho's massif is baked area=63, which `w_cameraArea2Place[63]` maps to place bucket 2 =
    cameraDistance 6000, the alcove camera zoom-out; five alcove-floor tiles even carry event=1,
    a latent PLACE-ENTRANCE trigger into the world `.eb`). Verified surgical on the bench:
    re-carve vs the prior approved bytes differs in exactly the 149 carried tris' tangent.x and
    nothing else.
- Acceptance was proven by IDENTITY (`mountain_productize_check.py`): the pristine bench mint →
  module carve reproduces the deployed, playtested Uaho bench byte-for-byte (the scan converges
  on the study's exact placement, (162,-1246) rot 0); the go-forward fresh-mint path differs
  only by the mint's own concave-dent fix (24 tris at the two dents, far outside the carve).
- THE ENSEMBLE CARRY: a water-bearing massif's aperture (the river/falls MOUTH — its ring is
  owned by the UNION of the donor's Object/Falls/River/RiverJoint parts, not the Object part
  alone) now classifies as an ENSEMBLE aperture, and the parts ride the carry: every aux
  component inside the massif footprint transforms under the same rigid map (real tangents as
  sheared directions, UVs verbatim — the animated water materials bind by part name) into
  per-block part overrides, deployed with BLANKS for uncarried parts on every span block plus
  a `Donor.txt` divert to a part-carrying donor block. Gate evolution (each Uaho-frozen, both
  byte-identity acceptances pass): segment-proximity exemption for lawful open rings, the edge
  gate on synthetic zip only, a ≤2-tri zip bank allowance in [0.5, 0.83), the carried-peak
  placement probe (a horseshoe's bbox centre is its open mouth), and apron-wide span widening
  with a per-position taper. `world-island` gains adaptive outline density past r60 + a
  conditional >8u interior refinement (no-ops on every existing radius) for horseshoe-scale
  benches. Proven offline end-to-end on the Daguerreo horseshoe — 713 terrain + 122 aux tris
  over a 10-block span, census MISS=0.
- MULTI-BLOCK carries: `--donor` also takes a block rect (`10,5-6` = the crag island's stock
  massif, which straddles a border — the blob builds on the merged world-frame donor bytes),
  and the TARGET sizes itself automatically: a blob that fits one block runs the proven
  single-block pipeline byte-identically, a bigger one works over the minimal SPAN of deployed
  blocks covering its footprint — new tris split at the 64u borders (`split_borders8`, identity
  welds), the weld-safe apron lift welds internal borders per POSITION and tapers only at the
  span's OUTER borders, and the crack/census gates run across the whole span. Proven offline by
  the crag carry (294 tris across a 2×2 span, every gate green; the Uaho identity acceptance
  still passes bit-for-bit through the generalization).

### Added — `world-forest` + `world-hill`: interior topography on a deployed island
- The two in-game-proven island-E studies are now kit verbs (`ff9mapkit/world/interior.py`), operating
  on the DEPLOYED override bytes of a kit island (never a real block — that is `world-terrain`'s job):
  * `world-forest --mod-folder M --near WX,WZ` (or `--center` exact) carries a REAL canopy blob
    (verbatim topo-37 verts/UVs/normals from `--donor`, default `15,15`) — lattice hole carve, zip
    annulus with per-cell byte-DECODED mains UVs, the comprehensive canopy STEP-LAW rim lift, and a
    perimeter walk-in simulation of the engine climb rule as the deploy gate.
  * `world-hill --near WX,WZ [--height 4.2 --radius 18]` raises a raised-cosine grass hill by pure-Y
    displacement inside the measured grass-language envelope (flank p99 ≤ 28.6°, lowland peak cap,
    local normal re-smooth); the placement scan refuses footprints outside the rolling-relief
    envelope (no stacking on prior displacement).
- Acceptance was proven by IDENTITY: clean seed-55 mint → module forest carve → module hill
  reproduces the deployed, playtested island E byte-for-byte on all 5 blocks — and the CLI verbs'
  own `--near` scans, run end-to-end on a scratch copy, converge on the studies' exact placements
  and reproduce the same bytes.

### Fixed — the placement simulator's walking ray had a phantom drop limit
- Engine-truth correction (source-verified 2026-07-12): `ff9.rayDistance` (2.8) is passed into
  `WMBlock.Raycast` but the parameter is never read — dead code. A walking step can therefore descend
  ANY height (that is how canopies and ledges are exitable); only the climb ceiling (`y + 2.34375`)
  exists. `world/placement.py::place()` dropped its unfaithful `max_drop` window and the module doc +
  tests state the corrected spec. Found while root-causing a forest-canopy stuck report on the
  grass-island canvas: the effective climb is surface-to-surface across one foot step (~0.44u/frame),
  so an un-hittable vertical wall face samples the dome BEYOND it — the wall jump plus one step of
  interior slope, not the face rise alone.

### Added — `world-island` now enforces the open-ocean target law
- The transplant path's OPEN-OCEAN TARGET gate is ported into `world-island`: every footprint block
  must be TRUE open ocean (no real per-block mesh assets), or the whole deploy refuses naming the
  offending blocks and their parts. Root cause (found in-game 2026-07-12, the archipelago canvas):
  a real sea-only block loads its OWN prefab, which has no `Terrain` transform for the s34 loose
  override to bind to — the island fragment silently never renders (one block of the landmass
  missing, water in its place); on a real land block the island would replace real continent
  geometry. No escape hatch — unlike transplants there is no legitimate use.

### Fixed — Memoria.ini mod-order edits now survive the Launcher (FolderNames + Priorities together)
- Root cause (2026-07-12): the Memoria **Launcher** treats `[Mod] Priorities` as the MASTER mod order —
  `LoadModSettings` builds its list in Priorities order and `UpdateModSettings` rewrites `FolderNames`
  from it at every Play click — so any tool (or hand edit) touching only `FolderNames` was silently
  reverted. New `coop.mod_order_updates` sets both keys together (actives in the same order, inactive
  Priorities entries kept in place); `ff9mapkit coop`'s folder registration routes through it, every
  kit-printed "edit Memoria.ini" instruction and the docs now state the both-fields rule, and a
  launcher-round-trip unit test guards the invariant.

### Added — `on_defeat` covers VERBATIM forks
- The wipe-warp check now also lands on **verbatim forks**: a fork carrying the `[deathrules]` block gets
  the check **prepended into its donor's existing tag-10** after-battle handler (an offset-0
  `insert_in_function` prepend — always safe, even over a jump table; part of `compose_verbatim_eb`, so
  logic-edit discovery, the GUI dry-run, and the build all see one stream). A donor without a tag-10 has
  no battles — nothing is injected. With outpost *registration* already riding the shared `[startup]`
  path, a journey's real forked fields now participate fully: register as outposts AND warp on a wipe.
  The build's coverage warning now also names verbatim members lacking the block (their battles are the
  donor's, so it's a maybe-gap: battle-less donors can ignore it). Awaiting in-game playtest on a real
  battle-donor fork.
### Added — `world-minimap`: the custom continent appears on the in-game world map (no DLL)
- The big in-game map (`world_map_full_all.png`) is a mod-overridable loose PNG; `world-minimap
  --mod-folder <mod>` draws the folder's deployed overworld land onto it — the engine's own
  `w_naviGetPos` projection (the mapped world is exactly 1536×1280 units) onto the image's
  structurally-detected art rect, colours sampled from how the map draws real islets, verified
  against the 49 live navipos town anchors. Composes with Moguri's HD map (the override must sit
  above MoguriMain in FolderNames). Markers/labels at custom coords remain the known DLL seam.

### Added — the continent ENTRANCE pair: `world-entrance --field-direct` + `[[gateway]] to = "worldmap"`
- **`world-entrance --field-direct <id>`** wires an overworld entrance to a CUSTOM field: the trigger func
  keeps the proven template's vehicle/state gate verbatim and warps `Field(id)` directly — no dispatcher
  case is used or touched (the AREA switch only carries real base fields), so custom entrances compose
  additively across every free-roam world state.
- **`[[gateway]] to = "worldmap"`** gives a synthesized field a faithful walk-out to the world map: the
  base game's own shared exit cascade (byte-identical across all 79 real world-exit fields) is carried
  VERBATIM at build time, prefixed with the field's region-key write (`region_key`, default 62 — the
  open-sea key every ScenarioCounter band resolves to 9009, the all-vehicle free-roam superset).
  On-exit `set_scenario`/`set_flags` compose behind the usercontrol guard.
- The shipped example: `examples/continent-v1/waystation.field.toml` — the ISLAND WAYSTATION (field 6500,
  BG-borrows Daguerreo/Entrance: real art/walkmesh/camera, our logic; a save moogle + savepoint; the
  worldmap exit reuses field 2800's own real door region), entered from island B's minted cay via a tight
  4-tile trigger on the inland grass tip (the beach stays freely walkable).

### Added — declarative shore tweaks: `world-fuse` layouts + `world-transplant` mint a beach on a kit-made shore
- **`[placement.bank_lower]` + `[placement.virgin_mint]`** sub-tables in a `world-fuse` layout (and the
  matching `world-transplant --bank-lower "CX,CZ:RADIUS[:SLOPE[:CAP]][:along=AX,AZ/BX,BZ]"` /
  `--virgin-mint "...[:pins=PX,PY]"` flags) productize the in-game-proven island-B pattern: sink a
  mesa/cliff bank to a beach-capable profile (the corridor `along=` mode included) and mint a real-scale
  beach on it, `pins_from` byte-reading the foam/sand language from a beach-bearing reference block.
  Coordinates are donor-world; each verb's tweak block derives from them and must sit inside the placement
  region. One shared builder (`coastmorph.build_shore_tweaks`) serves both surfaces; the shipped
  `examples/continent-v1/` layout now carries island B's minted beach and reproduces the deployed world
  **byte-identically** (a re-deploy over the live folder changes zero bytes).
- `fuse_layout` now takes **`tweaks_factory`** per placement (rebuilt fresh for the gate pass and the
  deploy pass — tweak objects are stateful) and refuses plain `tweaks` on a real deploy actionably; the
  CLI wires the factory automatically. This closes a latent double-apply bug for any tweaked layout.

### Fixed — `bank_lower` cliff walls: the per-COLUMN lip anchor + the V-IN-BAND gate
- The wall V re-evaluation is now corner-role true (byte-checked map-wide: crest v=0.8926 / base
  v=0.9229 on every real face whatever its height): every crest keeps its painted lip row verbatim (no
  hard/bevel alternation), each base vert crops along its own column at the column's original density,
  the per-vert map closes seams (any face whose verts change re-emits), and the permanent **V-IN-BAND
  gate** refuses any emitted wall texel outside the byte-derived rock strip — the class that read as
  white gashes/grass bleeding in-game can no longer pass offline. In-game proven on continent island B.

### Added — the OUTPOST system: `on_defeat` warps to "the last camp visited"
- **`[field] outpost = true`** marks a field as an outpost: on **every entry** it writes its own id into a
  kit-reserved save-backed var (`gEventGlobal` bytes 1060–1061; last-write-wins = *the last outpost the
  player entered*; the write rides the `[startup]` injection, so **verbatim forks register too**). A
  `[deathrules] on_defeat` wipe now warps to that var's field — `warp_to` demotes to the **fallback** for
  a wipe before any outpost. Register-on-save/inn policies stay modder-side: the var is documented, write
  it from an `[[event]]` instead of tagging the field.
- The enabling engine mechanism, now a kit primitive: **op arguments can be expressions**
  (`EventEngine.getv2()`/`gArgFlag`: a set bit routes the operand through `CalcExpr` — the "computed ids"
  lane real fields use). New `region.field_to_var()` emits the computed `Field(<var>)`; the kit's own
  disassembler (which already parses the argFlag lane in real fields) round-trips the emission byte-exactly.
- In-game proven 2026-07-11, **both branches**: the computed warp (a wipe in a self-registered outpost
  returned to it) and the fallback (var zeroed → the `warp_to` field, HP/gil knobs intact). Two operational
  notes from the proof: the outpost var must always be written as a **whole word** (a half-written var is a
  garbage field id, and a garbage id black-screens the warp — there is no script-side registry check), and
  the F6 Flags BATCH word-write grammar is `w<i>=<v>` (e.g. `w1060=0`).

### Changed — `on_defeat`: the INSTANT exit (no body slide)
- Round-2 playtest: the quiet defeat worked but the escape sequence's run-away drift slid the fallen
  bodies during the fade. Workaround found in the same escape code: the slide only runs while
  `btl_escape_fade` counts down, so `on_defeat` now zeroes it — the exit is **instant** (no slide, no
  run-away fade, no flee whoosh — which was thematically off for a defeat anyway), and the battle closes
  the next frame, which also all-but-closes the mid-fade re-kill window the double-dock guard covers
  (the guard stays, as defense in depth). In-game proven 2026-07-11 ("instant exit works, no slide") —
  the whole `on_defeat` flow is now ★ proven end to end.

### Changed — `on_defeat`: the QUIET DEFEAT + the double-dock guard
- Playtest verdict on the first cut: mechanically proven (the wipe warps, no game over, gil docks,
  victories don't warp — and `Field()` from a tag-10 context is now an established fact), but the flee
  fade raced the get-up animations, and a mid-fade re-kill could dock gil twice. Both addressed:
  the revive no longer stands the party up (**the quiet defeat** — the battle fades out over the fallen
  party, who are on their feet at the destination because the field spawn owns motion there; this also
  shrinks the re-hit window), and a per-battle **double-dock guard** (`_defeatWarpFired`) makes a re-kill
  during the escape fade re-assert the exit without ever re-docking gil, re-setting the marker, or
  re-rolling a fresh second wind. Builds without `on_defeat` are byte-identical to the proven ones.
- A true "wait for the get-up, then flee" was rejected on engine grounds: no per-frame mod hook exists to
  delay the escape, the engine's escape branch has no motion-wait for living players (an engine patch
  would break the channel's stock-Memoria compatibility), and waiting would widen the ATB re-hit window.

### Added — `[deathrules] on_defeat`: warp instead of a game over
- **`on_defeat = { warp_to = <field id>, hp = 0.2, gil_loss = 0.1, flag = ... }`** cancels the party wipe
  and sends the player somewhere instead of the Game Over screen — the roguelike "back to camp". A DLL +
  FIELD composition built from one table: the DLL half revives the fallen quietly (the proven short-anim
  death-changer recipe) at `hp` × max, optionally docks `gil_loss` × party gil, sets a kit-reserved
  wipe-marker story bit (8508, `flag` overrides), and ends the battle through the engine's **own flee
  sequence** (the `SysEscape` trigger transcribed — the run-away fade, no flee-stat pollution, no engine gil
  cut); the FIELD half is a tag-10 (after-battle) prologue the build injects into every encounter field
  carrying the block: marker set → clear it → the proven fade → `Field(warp_to)`. Composes with
  `second_wind` (the wind fires first; spent or a failed `chance` roll falls through to the warp — the
  proven straight-line second-wind C# stays byte-stable when `on_defeat` is absent). The build **names**
  encounter fields missing the block (a wipe there revives + flees but cannot warp). Offline-proven (the
  money test compiles the DLL surface against the live engine; the tag-10 prologue is byte-tested) —
  awaiting in-game playtest.

### Added — `[lowhp]`: reparameterize the LowHP threshold
- A **`[lowhp]`** table in `field.toml` changes when a player counts as "HP is low" (vanilla: at or below
  1/6 of max HP — the yellow HP number + the engine `LowHP` status that HP-is-low supporting abilities and
  AI key on). `threshold` takes an exact `"N/D"` fraction (denominator ≤ 100) or a number in `(0, 1)`
  (snapped to ≤ 1/100 granularity); the emitted comparison is exact integer math in the engine's own `* 6`
  shape, so there is no float-boundary drift. Optional `flag` gate: bit clear = the vanilla 1/6, toggling
  **live** (the checkpoint runs on every HP/MP change). Rides the Overload channel's second RETURNING hook,
  `UnitCheckPoint` — single-owner; the displaced default's side effects (LowHP status add/remove, HP/MP UI
  colors) are transcribed verbatim with only the threshold changed, and the hub's fail-safe returns `0` (no
  forced status; the side effects retry at the next checkpoint). Facts pinned by the dive: a 0-HP unit is
  dead *before* the hook (not a death-prevention site), and the caller acts only on the returned `Death`
  bit. In-game proven 2026-07-11 (threshold 1/2: the HP number goes yellow on the hit that puts a
  character below half max). ([SCRIPTS_DLL.md §12](docs/SCRIPTS_DLL.md), [FORMAT.md `[lowhp]`](docs/FORMAT.md))

### Added — `[deathrules]` short-animation second wind
- **`animation = "short"`** on the second wind skips the full Rebirth Flame summon (flagged as potentially
  obnoxious in an authored context): instead of queueing the Phoenix command, the fallen party is revived
  directly the way the engine's own death-changer statuses do (`AutoLifeStatusScript.OnDeath` +
  `DeathStatusScript.Remove` + the `DecidePlayerDieSequence` cancel branch: set HP → `RemoveStatus(Death)` →
  `SetDefaultIdle`) — no choreography, the party simply stands up. Since the engine ability no longer decides
  the revive HP, a **`revive_hp`** fraction knob comes with it (of max HP, `(0, 1]`, floor 1 HP, default
  `0.2`). `animation = "full"` (the default) is the in-game-proven Phoenix variant, emitted unchanged. Only
  dead players revive (petrify stays, like the Phoenix ability); a wipe with nobody revivable falls through
  to a vanilla defeat. In-game proven 2026-07-11 (no summon; the party stands up at the set fraction;
  second wipe → game over; next battle → recharged).

## [1.0.0b15] - 2026-07-11 — Battle balance rules, a hand-built continent, and Chocobo Hot & Cold

> v1.0.0b14 was tagged and pushed but never published -- the release CI's Linux test job caught 4
> pre-existing gaps in tests added over the prior few days (never run on a bare, no-install/no-GUI
> machine before). Fixed same-day (commit `740d334`); this is the same content re-cut as b15.

### Added — Chocobo Hot & Cold: custom dig prizes on a verbatim forest fork
- A new declarative **`[chocobo]`** table sets the Chocobo's Forest dig prizes and timer tuning
  (`[[chocobo.prize]]` / `[chocobo.tuning]`) on a `--verbatim` forest fork, via `chocobo-export` +
  a new generic `[[logic_edit]] kind = "expr_literal"` edit primitive (in-expression-literal patching,
  reusable beyond chocobo). Popup text, the item actually given, and the tally all agree by
  construction. In-game proven on **all three Chocobo Forests** (2026-07-10): Elixir (2950),
  Phoenix Down (2951), Magic Tag (2952). Warp-in for testing is one F6 Flags-batch preset.
- The F6 debug menu's Flags tab gained a **BATCH story-flag operator**: bit/byte/word operations in
  one click, all-or-nothing, with named presets — the general tool this chocobo work needed and now
  ships for any story-flag testing.

### Added — the coast-morph pillar: reshape any verbatim coastline in place
- **Cliff morphs**: `--cliff-bump` (a conforming bow, ≤2.5u), `--cliff-headland` (a structural
  promontory, wall rebuilt over a pushed outline), `--cliff-bay` (the inward mirror), and
  `--cliff-lobes` (composed multi-lobe coastlines — a bay between two headlands in one window) on
  any `world-transplant`ed coastline.
- **Beach morphs**: `--beach-bump` (the first morph on a sandy shore — a whole-assembly cosine-tapered
  drag field), `--beach-reshape` (structural shape morph — the sand/waterline/berm assembly slides as
  a unit, the water ladder re-lays through the learned Wang tables), and `--beach-slide` (full-assembly
  translation, growing a beach seaward with native grass fill).
- **`--in-place`** deploys any of the above directly onto the REAL, already-shipped map coastline — no
  carrying/transplanting required first. A new **`ff9mapkit world-morphs --block BX,BY | --all`**
  scanner probes every real coastline window and catalogs **324 lawful morph windows map-wide** (297
  cliff, 27 beach), each with a ready-to-run `--in-place` deploy line.
- All in-game proven across 2026-07-09 through 2026-07-10, including on the live custom continent
  (below) through its `world-fuse` placement.

### Added — beach-mint: author a wholly new beach, not just carry one
- **`--beach-mint WIDTH|auto[:LAND]`** re-mints a real beach's sand+foam assembly from chain specs at
  any width — the seam chain, topology, and every UV are synthesized (no fan-transport from the
  donor), gated by the ribbon/slope/swash envelope laws. `:LAND` additionally synthesizes a new land
  chain (the berm pushed landward and BSP-clipped at the synthetic boundary) — a fully kit-authored
  beach, not a carried one. In-game proven 2026-07-11 (rungs 1 and 2a).
- Underpinning this: the **sand-band edge table** (`sand_rebuild`) and the **end-cap foam/sand tables**
  (`cap_rebuild`) were fully byte-learned map-wide and proven to regenerate every real beach
  byte-for-byte — **the shore tile vocabulary is now closed**.

### Added — the first hand-built continent
- Four real FF9 islands — a cliff/highland island, a shore island, a real sandy beach, and Uaho (FF9's
  own air-only islet) — fused into one seamless multi-island archipelago in open ocean via
  **`world-fuse`**, each carried verbatim and stitched at every shared border with zero seams. In-game
  proven 2026-07-09 ("all 4 islands render and walk fine, no seam at the strait"); ships as a worked
  example, `ff9mapkit/examples/continent-v1/`.
- New growth primitives underneath: `world-transplant --size NxM` carries a multi-cell landmass as one
  rigid assembly; `RowInsert`/`chain_row_inserts` grow an island by inserting real lattice columns
  (bit-exact seam extrusion); `spill-clip` unlocks growth using an empty neighboring cell's water as
  slack, without synthesizing new bytes.

### Added — battle-model export gap closed (all 71 alias ids)
- `extract.resolve_prefab` now replays the engine's own battle-model alias-resolution chain (boss
  forms, alternate outfits, field-avatar aliases), so all **71** shipped alias ids export, preview,
  reskin, and deploy engine-faithfully (a battle form = the shared field body + a battle overlay + its
  own animset; overrides land at the donor prefab folder). The 43 genuinely-unshipped ids now refuse
  with an actionable message. Byte-identical baselines confirmed offline (2026-07-10).

### Added — bone semantic display labels (`model-gltf`)
- Exported skeletons now carry anatomical bone names (e.g. `bone012_R_hand`) for 83% of FF9's rigs,
  derived from family-clustered rest-pose heuristics (`+x` = right, face = `−z`, pinned via weapon-hand
  anchors); binding is untouched, `--plain-bones` opts back out. Makes hand-editing a skinned mesh in
  Blender far easier to navigate. Offline-proven 2026-07-11.

### Added — image-field: `--auto-floor`, anchored occluders, real-photo proof
- **`--auto-floor`** (numpy seeded region grow, refusal-biased) auto-detects the walkable floor region
  instead of requiring a hand-traced polygon, and pre-loads the `--trace` browser tool for correction.
- **Anchored occluders** (`--foreground img.png@cx,cy`) now depth-sort against the player correctly —
  a cut-out's Z is set to the actor's own OT depth at its floor-contact point, so walking behind an
  object hides behind it and walking in front draws over it.
- A full-resolution cover-crop fix sharpens the deployed background (earlier builds shipped a softened
  image); rebuild any pre-existing `image-field` project to pick it up.
- *In-game proven on a real photograph* (2026-07-09) via the `--trace` tracer — the user's own hallway,
  walkable in FF9.

### Added — F6: overworld vehicle/disc tooling + the canonical coordinate readout
- New overworld vehicle-mode swap and disc-switch tooling in F6's Go tab, reverse-engineered from the
  dispatcher tables.
- The Position readout now leads with the canonical WRAPPED coordinate triple every kit tool speaks
  (`world (x,z) · block [x][y] (⌊x/64⌋,⌊−z/64⌋) · cell (x,z) (⌊x/32⌋,⌊−z/32⌋)`) instead of the engine's
  raw unwrapped position — ending a recurring coordinate-confusion class of bug. Copy position copies
  the canonical pair. In-game proven 2026-07-09.

### Added — `[deathrules]`: declarative game-over rules (the first RETURNING Overload hook)
- A **`[deathrules]`** table in `field.toml` owns the party-wipe verdict (`OnGameOver`): **`second_wind`**
  cancels the wipe once per battle with a full Phoenix party revive — the engine's own `SysLastPhoenix`/
  `RebirthFlame` command queued exactly the way the vanilla Eiko default queues it, recharging each battle —
  with an optional **`chance`** (whole percent) roll; **`keep_rebirth_flame = false`** removes Eiko's vanilla
  auto-revive (hardcore). Owning the hook displaces the engine's Eiko default, so the kit transcribes it
  verbatim and keeps it unless turned off. The optional **`flag`** gate means *fully vanilla* while clear
  (Eiko included — the rule sleeps, it isn't half-applied) and toggles live: the next wipe obeys the new
  state. Fail-safe by construction (any hiccup = a vanilla defeat, never a canceled wipe with nobody
  revived). Mod-global, relaunch-scoped, lint gate names it. In-game proven 2026-07-11 (first wipe →
  Phoenix revive at partial HP, second wipe same battle → normal game over, next battle → recharged).
  Known behavior: the revive plays the full Rebirth Flame summon animation (it's the real engine command)
  — a short-animation knob is a noted follow-up for authored contexts.
  ([SCRIPTS_DLL.md §12](docs/SCRIPTS_DLL.md), [FORMAT.md `[deathrules]`](docs/FORMAT.md))
- The Overload hub gained a **returning-hook mode**: hooks whose return value the engine acts on
  (`OnGameOver` → cancel-the-game-over) are single-owner — the hub returns the one owning feature's verdict
  expression and refuses a tree where two features claim one (`render_hub`); void hooks still compose any
  number of features. New `overload.flag_expr_cs` (the gate as a testable condition, for features whose
  vanilla path must run while the flag is clear).

### Added — `[rebalance]`: declarative HP-damage multiplier
- A **`[rebalance]`** table in `field.toml` scales the final HP-damage number by the caster's side —
  `player_damage` / `enemy_damage` (`0.05`–`20.0`) — with the same optional **`flag`** gate as
  `[difficulty]`. Where `[difficulty]` scales enemy *stats*, this is a flat post-formula multiplier and
  the only way to scale what the **party** deals; the two compose. Only pure HP damage is touched
  (healing/recovery/MP untouched). Honest limits documented in-source + docs: the engine clamps to 9999
  after the hook unless `[Battle] BreakDamageLimit = 1` in `Memoria.ini`, and the `IsDmg9999` cheat forces
  player damage to 9999. Rides the Overload channel's `OnDamageFinalChanges` as a **mutator** (runs after
  the verbatim reflect-multiplier default, before telemetry's observer — so a capture logs the rebalanced
  number). Mod-global, relaunch-scoped, lint gate names it. ([SCRIPTS_DLL.md §12](docs/SCRIPTS_DLL.md),
  [FORMAT.md `[rebalance]`](docs/FORMAT.md))
- The `gEventGlobal`-bit flag gate is now a shared `overload.flag_gate_cs` helper (byte-identical to
  `[difficulty]`'s prior inline gate; both features emit it). Flag-gate granularity follows the hook: a
  `[rebalance]` toggle takes effect **per hit** (live mid-battle), a `[difficulty]` toggle **per battle**
  (next battle) — both in-game proven 2026-07-11.

### Added — `[difficulty]`: declarative enemy scaling ("hard mode")
- A **`[difficulty]`** table in `field.toml` scales every enemy once per battle — `enemy_hp` /
  `enemy_attack` / `enemy_magic` (`0.05`–`20.0`), players untouched — with an optional **`flag`** gate
  (a `[[flag]]` name or `gEventGlobal` bit index) so a journey can switch hard mode on/off at runtime
  (seed via `[startup]`/an event; toggle live with F6 → Flags). Mod-global (one per deployed folder);
  identical repeats across campaign members are allowed, conflicting blocks refuse at build. Compiles
  into the mod scripts DLL via the Overload channel's `OnBattleInit` (a hook with **no engine default**
  — nothing vanilla is displaced; any state hiccup degrades to vanilla). Relaunch-scoped like the whole
  channel; the lint toolchain gate now also names `[difficulty]` when `csc` is missing.
  ([SCRIPTS_DLL.md §12](docs/SCRIPTS_DLL.md), [FORMAT.md `[difficulty]`](docs/FORMAT.md))

### Changed — the Overload channel got a HUB (one `IOverload*` implementer per interface)
- The engine registers Overload hooks **one implementer per interface per DLL** (last-wins, type order
  unspecified), so the kit now emits a single regenerated `Sources/Overload/0000_OverloadHub.cs` that
  implements the claimed interfaces (verbatim engine defaults included) and calls features — now plain
  static classes — in a fixed order: **mutators before observers** (telemetry's roster log shows the
  difficulty-scaled stats). Battle telemetry was refactored onto the hub (same events, same JSONL,
  same CLI); a live telemetry source left by an older kit is auto-upgraded at the next compile.
  A hand-dropped `.cs` colliding with the hub (or with another source) on an `IOverload*` interface is
  now a clear compile-time refusal instead of a silent coin flip.
- `deploy_field` deploy-stickiness is **generic**: ANY live-owned Overload feature (telemetry today) is
  folded back into a freshly deployed DLL through one code path (`overload.compile_live`), and
  build-owned script sources (`Battle`, `Difficulty`, the hub) are now **replaced** on deploy so removed
  declarative content can't resurrect from a stale live copy.

### Changed — housekeeping
- 11 project-scoped Claude Code skills added under `.claude/skills/` (deploy loop, `.eb` scripting,
  forking, scenes, overworld, battles, characters, models, engine builds, campaigns, items/saves) as
  load-on-demand agent procedures; the repo-root `CLAUDE.md` agent brief was slimmed from 785 to 186
  lines to route into them. Internal AI-agent tooling — no effect on the toolkit itself.
- The release CI workflow now gates the GitHub Release + PyPI publish on the full test suite passing
  and the git tag matching `pyproject.toml`'s version, and smoke-installs the built wheel into a clean
  venv before anything is published.

## [1.0.0b13] - 2026-07-08 — 14th playable character, Scripts-DLL scripting, custom models & creatures, synthetic overworld

> Versions **b3–b12** predate this file's return to per-version stamping; their notes live in
> [`release-notes/`](../release-notes/) and on the
> [GitHub Releases](https://github.com/GameJawnsInc/Dream-World-IX/releases) page. The per-version log
> resumes at b13.

### Added — EXPERIMENTAL: image → explorable field (`image-field`, MVP)
- **`ff9mapkit image-field <image> --floor "cx,cy …" --out DIR`** synthesizes a walkable FF9 field
  from an arbitrary image + a hand-traced floor polygon: the image becomes the painted background,
  the floor polygon is **un-projected onto the world ground plane into a walkmesh**, and a vanilla
  FF9 camera ties them together (optional `--foreground` cut-out PNGs become occluder overlays).
  Pillow-only, no new dependencies. The one genuinely new piece of math is the floor un-projection —
  because FF9's field projection is **perspective** (not orthographic) and we target a single plane,
  it's a closed-form projective **homography** (verified to round-trip `cam.to_canvas` to ~2e-12
  world units; uses `inv3(R_view)`, never a transpose — the k=14/15 squash makes `R_view`
  non-orthonormal). Everything downstream (camera synth, `.bgi` codec, `.bgx` overlay writer,
  deploy) is existing, in-game-proven machinery. This is the MVP hand-mask slice of a researched
  design; auto floor-detection + neural depth are optional future tiers. Awaiting in-game proof.

### Added — custom battle FORMULAS with no engine rebuild (the Scripts-DLL channel)
- A `[[playable]]` custom ability now takes **`script = { template = "drain_hp" }`** (or `{ body = "<C#>" }`)
  and the kit mints a genuinely new battle-calc formula — a `[BattleScript(id≥256)]` class compiled into a
  mod-owned **`Memoria.Scripts.<Mod>.dll`**, loaded *in addition to* the base engine by `ScriptsLoader`, with
  **zero engine-DLL rebuild**. Four stock-donor templates (`drain_hp`/`drain_mp`/`magic_damage`/`white_wind`) +
  a raw C# `body` escape hatch; the scriptId (256–511) is decoupled from the ability id (192–223). ★ In-game
  proven — Iviv's "Soul Leech" drain (damage + self-heal). Docs: **[docs/SCRIPTS_DLL.md](docs/SCRIPTS_DLL.md)**.
- The DLL is compiled at build/deploy against the INSTALLED engine (version-coupled) and loads once at the title
  screen (RELAUNCH — F6 won't reload it). Reversible deploy (`tools/deploy_field.py`).
- **Lint gate:** `ff9mapkit lint` now fails early with a clear, build-blocking error when a field carries a
  scripted ability but no C# compiler (`csc`) is findable — instead of the build dying mid-compile. Fix by
  setting `$FF9_CSC` or installing VS Build Tools (the always-present .NET Framework csc works too).
- **Engine-version stamp + drift warning:** each build stamps the DLL with the engine FileVersion it compiled
  against (a `<dll>.buildinfo.json` sidecar); deploy and the Setup & Health check warn when a deployed DLL was
  built against a different engine than the one now installed (e.g. after a Memoria update) — catching the
  version-coupling drift offline, before the in-battle `MissingMemberException`.
- **Paired field effects (the channel fan-out):** a custom ability's `script` now accepts a `field = {template/body}`
  sub-table → the kit mints a paired **`[FieldAbilityScript(id)]`** into the *same* DLL at the *same* scriptId, so a
  curative ability works both **in and out of combat** (five field templates transcribed from Memoria's
  `SFieldCalculator`; requires a paired battle formula — they share one minted id). ★ In-game proven — Iviv's
  "Lifewell" healed in battle *and* healed an ally from the field menu. See [docs/SCRIPTS_DLL.md](docs/SCRIPTS_DLL.md) §2.
- **Custom status behaviours (the channel's third surface):** an ability's `status` list accepts a table
  `{ name, template/body, hooks }` → the kit mints a `[StatusScript(BattleStatusId.CustomStatusN)]` (behaviour) into
  the same DLL, a `StatusData.csv` row at the auto-allocated custom id (33–63, so the engine can inflict it), and the
  `StatusSets` row that applies it. Templates `auto_life` (revive-on-death) / `auto_attack` (Berserk) + a raw `body`
  + `hooks`. A per-tick DoT is engine-gated (documented); the reachable hooks are Apply/Remove/OnDeath/OnATB/
  OnFigurePoint/OnFinishCommand. Each custom status **borrows a vanilla status's HUD icon** (template default, or
  `icon = "<vanilla status>"`) via a `BuffIcon`/`DebuffIcon` DictionaryPatch line registered at launch, so it shows
  in every panel display (battle HUD, target/"hover", resists, party menu); an `over_model = "<vanilla status>"`
  additionally gives it an ON-MODEL indicator (inheriting that status's SHP over-model chevron / SPS particle / tint
  from `StatusData`). The `auto_life` template takes a `power` knob (revive at power% of max HP, default 50).
  ★ Behaviour + panel icon + on-model chevron in-game proven (a custom revive-on-death status fired + showed both).

### Added — the Models tab (the custom-3D-models pillar's front door in the Workspace)
- A new top-level **Models** tab: browse every GEO model the kit knows (search + group filter +
  field-placeable filter) with **real rendered thumbnails**, a detail pane (preview still,
  bones/meshes/verts/textures, the model→animation action join, story-evolved/hair-swap appearance
  caveats, overworld-actor identity, Copy name / Copy `[[npc]]` snippet), and the whole DLL-free
  edit round-trip in one place — Export `.glb` (anims auto/all/none) · Import the edited `.glb` ·
  Mint a new id · Dump editable `.anim` clips — each streaming `ff9mapkit model-*` to the Output
  panel. Ctrl-K "Go to Models", a Home row, and dropping a `.glb` on the window all land here; the
  Import tab's old models box is now a pointer. Previews render on a background worker (per-user
  disk cache, `ModelThumbService`); a machine without the install degrades to text rows.

### Added — texture reskin (`model-reskin` + the Models tab's cheapest edit)
- **`ff9mapkit model-reskin <model> --export-textures DIR`** writes a model's pristine textures as
  editable `{name}.png` files; **`--deploy MODFOLDER --texture <edited.png…>`** ships them back to
  the model's own override dir (weapons' `BattleMap/BattleModel/6/` path included). No Blender, no
  FBX, no DLL — the engine probes `<model dir>/{textureName}.png` per material for every
  bundle-loaded model (`ModelFactory.cs:100-116`) and swaps the texture by NAME, so names are
  validated fail-loud (a mis-named PNG deploys fine and then silently never loads). Any size works
  (upscales fine); Zidane's F3/F4/F5 alt-costume forms are warned (the engine skips the probe for
  them). The Models tab gets **Export textures… / Deploy reskin PNG(s)…** buttons.

### Added — deployed-model inventory (`model-deployed` + the Models tab's panel)
- The loose-override system is write-only; this is the read side. **`ff9mapkit model-deployed
  <modfolder>`** lists everything model-side deployed in a mod folder — loose FBX **overrides**,
  PNG-only **reskins** (weapon tree included), **mints** (named via their `3DModel` DictionaryPatch
  line; an unregistered mint is flagged), **anim overrides**, and **dangling** `3DModel` lines whose
  folder is gone. `--revert <id> [--kind …]` deletes one entry (a mint also loses its line;
  path-guarded to the mod folder). The Models tab gets a **"Deployed in this mod folder"** panel
  with Refresh + a confirm-first **Revert selected…**.

### Added — wholly NEW animation clips (`model-anim-new`)
- The anim pillar authored *edits* of real clips; now it authors **new ones**: `ff9mapkit
  model-anim-new <model> --glb <blender.glb> --action <name> --deploy <mod>` (or no `--glb` for the
  built-in spin demo) builds a from-scratch clip — full-hierarchy `SetCurve` bone paths from the
  model's own skeleton — writes the loose `Animations/<id>/<key>.anim`, and registers it with an
  idempotent `3DModelAnimation <key> <ANH_…_SUFFIX>` DictionaryPatch line (keys minted in a
  2,000,000+ band, clear of real ids and the battle-animset band). Play it anywhere an anim id
  goes: `[[npc]] anims = { stand = <key> }`, a cutscene `animation` step. RELAUNCH to register.

### Added — custom weapon models (`[[weapon]] model`)
- A weapon item can now change what it LOOKS like: `model = "GEO_WEP_B1_030"` points it at a stock
  weapon model; `model = { id = 6500, tint = [1.7, 0.5, 0.5] }` (or `hue` / per-stem `textures`)
  **mints a recolored variant** at the new id — the loose FBX + PNGs land at the weapon override
  path (`BattleMap/BattleModel/6/<id>/`), the `3DModel` line registers the name, and the item's
  `Weapons.csv` `Model` column carries it, so the engine resolves it exactly like a stock weapon
  (`btl_eqp.InitWeapon` → `GetGEOID` → the disc probe). Composes with the existing `[[weapon]]`
  stat knobs; validated offline (mint band, ops, duplicate ids — all-specs-first so a bad block
  never leaves earlier mints half-emitted); deploy ships the weapon tree. RELAUNCH to register.
- Fixed: `ModLayout.model_dir` now routes type 6 to `BattleMap/BattleModel/` (was `Models/6/`,
  where the engine never probes).

### Added — palette-swap enemies (`[[scene.enemy]] skin`)
- The classic FF9 move (Goblin → Goblin Mage) as one declarative knob on a forked battle:
  `skin = { id = 6210, hue = 150 }` (or `tint = [r,g,b]` multipliers / `textures = { "<stem>" =
  "my.png" }` hand-painted overrides, composable; optional `from`/`name`). The build mints the
  enemy's model at the new id (≥ 6000) with the recolored textures, registers the `3DModel` line,
  and points the enemy's `Geo@30` at the mint — so the original creature stays vanilla everywhere
  else, and the variant keeps its own skeleton + clips (no cross-model retarget quirk, unlike a
  body re-skin). Alpha (the cutout mask) is preserved exactly; validation is offline + fail-loud
  (mint band 6000–32767 — `Geo@30` is a signed 16-bit field). RELAUNCH to register the id.

### Added — the `[[playable]]` form + the playable-anims GUI
- A **Playables** section in the field editor's object tree: a `[[playable]]` block's flat keys —
  id / name / borrow / recruit / `custom_battle_model` / `custom_battle_anims` / `anim_edits`
  (file-picked) / `portrait` (file-picked) / `battle_model_from` (model-picker) / `battle_model_id`
  — are now form-editable. The nested tables (stats / abilities / commands / status / script) stay
  TOML-authored and **survive a form save untouched** (the editor's save only replaces the keys the
  form owns; pinned by the smoke). The Models tab gains a **"Custom playable's battle animset"** box
  driving `playable-anims` (export the donor `.glb` with motion-named Actions / route the edited
  `.glb` onto the character's own minted animset).

### Added — model previews across the Info Hub + catalog pickers
- Every model-backed Info Hub page (models, archetypes, creatures, props) and the in-form catalog
  picker now show the rendered preview — leading the detail pane (an image below a 197-entry
  animation list reads as no image at all). Strictly CACHE READS (`models/thumbcache.py`, Qt-free):
  browsing the Models tab / running `model-preview` fills the per-user cache; the Info Hub never
  renders on the GUI thread, so a cold cache or a game-less machine degrades to text.

### Added — model previews (`model-preview` + the renderer behind the GUI thumbnails)
- **`ff9mapkit model-preview <model>`** software-renders any FF9 model to a textured PNG still — pure
  PIL (no OpenGL/Blender), orthographic 3/4 view, `--size/--yaw/--pitch/--rest`. Under the hood
  (`models/preview.py`): TRUE linear-blend skinning of the raw prefab (`boneWorld · m_BindPose · v`,
  exact even for the divergent per-bone binds the rigid G-bake approximates — the `GEO_SUB_W0_*`
  overworld actors rendered scrambled without it), posed at **frame 0 of the model's stand clip**
  (some rigs' rest pose is a collapsed authoring pose the player never sees), per-triangle affine
  texture mapping with REPEAT-wrap tile normalization, painter's sort + flat lambert shading.

## [1.0.0b2] - 2026-06-24 — verbatim-fork spatial authoring + engine refresh

Toolkit + engine-bundle refresh on top of the first public beta.

### Added — place additive content on a verbatim fork, visually
- **Verbatim-aware Blender export**: an imported verbatim/faithful fork (its `field.toml` ships
  `[walkmesh] bgi=`) now exports the spatial markers ONLY and keeps the real `.bgi` byte-exact — it
  never round-trips the walkmesh through the `.obj` path (which rebuilds neighbor links by shared
  vertex index and strands multi-floor seams). Closes a latent footgun where a verbatim fork
  mis-detected as editable and shipped a fragmenting walkmesh on export.
- The Blender spatial NPC marker now carries **name + position only**; the model/dialogue is authored
  in the `field.toml` (joined by name). The misleading `preset` field is gone.
- **Workspace** surfaces a scene-placed (`scene.toml`) NPC/marker with no `[[npc]]`/`[[marker]]`
  definition as a **"needs definition"** tree node + count badge, with one-click **Define**; a
  **Refresh (F5)** re-reads the `scene.toml` after a Blender re-export without re-opening the field.
- `lint_logic` warns a bare NPC (no model/preset/archetype) will clone the player model.
- Blender add-on **0.9.20**.

### Changed — engine bundle (`dwix-custom-memoria-1.0.0b2.zip`)
- Rebuilt with the full live fork-fidelity set **s23–s33** (was s23/s24/s29 in 1.0.0b1): adds the
  DoEventCode scripted-walk positions (s30), the name-keyed overlay/control/menu gates (s31/s32), and
  the `fldMapNo`-argument lookups incl. the authorable in-field LOCATION name (s33). Disc-1 + the
  walk/occlusion/menu fixes are in-game proven; s32 and the s33 sibling sweeps ship unverified
  (identity-safe for real fields).

## [1.0.0b1] - 2026-06-19 — Dream World IX public beta

First public (beta) release of **Dream World IX** (the `ff9mapkit` toolkit). The entries below
document the development history leading to this release; the per-entry version labels are the
pre-release development progression.

### Added — raw17 `btlseq` NET-NEW sequence authoring: assembler + length-changing splice (0.9.90)
The final raw17 tier: author choreography from scratch and splice it in, mirroring the proven `.eb`-AI
`cmdasm`/`aiauthor` path. The same-length patcher (0.9.89) edits operands in place; this CHANGES a sequence's
length and repacks the whole file.
- **`battle/seqcodec.serialize_repacked`** — the length-changing serialize: re-lays distinct bodies contiguously,
  recomputes every `seqOffset[]` (+4 skew) + `camOffset` (4-aligned), re-appends the camera block verbatim (its
  offsets are camOffset-relative → it floats intact). Range-checks both i16 offsets. Logical round-trip proven on
  all 562 corpus files (`parse(serialize_repacked(parse(b)))` == same sequences + camera).
- **`battle/seqasm.py`** + CLI **`battle-seq --asm "<src>"`** — the assembler (inverse of the disassembler):
  `Name(field=value, …)` lines → instruction bytes, each operand range-checked against its field; a leading
  `[offset]` + trailing `# comment` paste back in. `to_source`↔`assemble` is an exact mutual inverse, proven
  byte-for-byte over all 3525 distinct corpus bodies; `assemble` self-verifies its output re-decodes. A
  terminator-free `assemble_fragment` feeds inserts.
- **`battle/seqauthor.py`** + battle.toml **`[[scene.seq_replace]]`** (replace a whole sequence body) +
  **`[[scene.seq_insert]]`** (splice a fragment at a `before`/`after` locator — an instruction index or opcode
  name) + CLI **`battle-seq --lint`** (`lint_seq`: the one semantic crash class the codec can't see — an `Anim`
  code resolving past `animList`). Length-changing edits run AFTER `seq_patch` in the build (its offsets stay
  valid), then repack; shared-body aliasing is warned. Composed + validated offline like the AI authoring.
- The keystone for a brand-NEW attack slot (grow `seqCount` + wire a raw16 `AA_DATA` + the `.eb` AI to select it);
  the replace/insert primitives + the repack are its foundation.

### Added — raw17 `btlseq` attack-sequence codec + disassembler + same-length patcher (0.9.89)
The raw17 attack-CHOREOGRAPHY body — the last battle frontier — is now read + patchable, mirroring the proven
`.eb` enemy-AI on-ramp (read → same-length patch → lossless codec). PROVEN against `btlseq.cs` + a 562-scene /
3814-sequence corpus sweep: a width table derived from the 34-entry `gSeqProg[]` delegate table (cross-checked
against the independent `AdvanceSeqCode` skip table — the engine's own built-in parity check, agreeing for all 34
opcodes) disassembles 3814/3814 sequences to a terminator, and the codec round-trips `serialize(parse(b)) == b`
byte-exact on 562/562 real donors (the raw16/camera-codec golden analog).
- **`battle/seqcodec.py`** — the lossless codec (`parse`/`serialize`) + the in-memory model (header + per-body
  decoded instructions + the verbatim camera block, which the separate `camera_codec` owns). The 34-opcode table
  (name + operand width/signedness/kind per `SeqExec*`/`SeqInit*`); the `+4` body skew; `seqOffset` aliasing
  (multiple `sub_no` → one shared body); verbatim gap/pad capture (padding is NOT a derivable alignment rule);
  rejects a body opcode of 34 (the latent `gSeqProg[34]` out-of-bounds crash).
- **`battle/seqdis.py`** + CLI **`battle-seq <scene>`** — the read-only disassembler view: each `sub_no` (= attack
  index) as named instructions with annotated operands + the resolved global anim ids
  (`animList[seqBaseAnim[sub_no] + animCode]`). `--sites` lists the patchable operands (the `aipatch --sites` analog).
- **`battle/seqpatch.py`** + battle.toml **`[[scene.seq_patch]]`** — same-length operand patches (the `aipatch`
  analog): `constant_sites` yields every patchable operand (frame counts, anim/camera/vfx/sfx ids, masks, coords;
  the 0x19 Sfx discarded-pad byte is excluded); `[[scene.seq_patch]]` does an `at`/`old`-guarded/`new` in-place
  edit (no offset repack — byte-accurate by construction), applied to the forked raw17 in the mint build + lint-
  validated offline. raw17 is language-independent, so one patch covers all languages.
- Deferred (the §8 tail): length-changing edits — an instruction assembler + a net-new sequence (a coordinated
  raw16 `AA_DATA` + raw17 header/body + `.eb` AI-by-`sub_no` edit). The `seqcodec` model + offset-fixup are the
  foundation for it.

### Added — `[[learn]]` → Abilities/<Preset>.csv: the character ability-progression curve (0.9.88)
The last Character-CSV lever (and the highest-value): author what each character LEARNS + the AP to master, per
preset. WHOLE-FILE per preset (highest-priority-wins, mirroring `[[leveling]]`): reads the base
`Abilities/<Preset>.csv`, overrides an existing token's AP / appends a new one / drops a removed one, re-emits the
COMPLETE list.
- **`[[learn]]`** = `preset` (a `CharacterPresetId` name/id 0-19 — guests split Cinna1/2 etc.; bare names are an
  ambiguous error) + `[[learn.ability]]` sub-tables (`ability` + `ap`) + an optional `remove = [...]`. The
  `ability`/`remove` tokens accept `0` / `AA:n` / `SA:n` (range-checked), an SA NAME (committed table → `SA:id`),
  or an active-ability NAME (resolved live via Actions.csv → `AA:id`). Multiple blocks per preset merge.
- New `characterdelta.build_learn_file` (per-preset FILE SET) + `_resolve_learn_token` + `_group_learns` + a
  `ModLayout.abilities_csv(preset)` METHOD + the build validate/emit + a dedicated **per-preset deploy step**
  (walks the staging `Abilities/` dir, each file its own reversible backup; folds the 20 preset stems into the
  startup-CSV relaunch set). 3 tests; full suite green. **Character-CSV niche lane COMPLETE** (only `Commands`
  command-DEFINITIONS deferred, cross-ref into Actions).

### Added — `[[character_param]]` + `[[command_set]]`: character identity + battle-menu layout (0.9.87)
The first two of the player-character CSVs (partial per-id deltas, mirroring `[[character]]`/BaseStats):
- **`[[character_param]]`** → `CharacterParameters.csv`: `character` + `row` / `win_pose` / `category` /
  `menu_type` (a CharacterPreset name/id) / `equipment_set` + the advanced `serial_formula` / `name_keyword`
  Strings. CRITICAL: written by **FIXED column index** (the file's legend names are stale — `DefaultMenuType`
  etc.); all numerics are Byte (0-255), range-checked offline; String cells reject an embedded `;`.
- **`[[command_set]]`** → `CommandSets.csv`: re-point a character's battle-menu command SLOTS (`attack` / `defend`
  / `ability1` / `ability2` / `item` / `change` + their `*_trance` variants) to existing `BattleCommandId`s
  (0-47) — e.g. give Vivi a different ability command. Keyed by **preset 0-19** (`CharacterPresetId`, NOT the
  0-11 CharacterId — guests split into Cinna1/2 etc.; bare names are an ambiguous error). Handles the file's
  **tab-padding** (strips every cell) + the colliding `Attack(Trance)` legend (fixed-index slots).
- New committed `PRESET_IDS` (0-19 CharacterPresetId names) + `config` paths + build validate/emit + deploy
  startup-CSV wiring. 4 tests; full suite green. (The `[[learn]]` ability-progression lists + a `commands`
  catalog are the remaining character-CSV pieces.)

### Added — `[[magic_sword_set]]` → MagicSwordSets.csv: author combo unlocks (0.9.86)
The last battle-CSV-family lever: Steiner+Vivi-style combo unlocks — a **Supporter**'s `base_abilities` unlock a
**Beneficiary**'s `unlocked_abilities` (Vivi's Black Magic → Steiner's Magic Sword), unless a `*_blocking_status`
is present. **`[[magic_sword_set]]`** = `id` + `supporter`/`beneficiary` (CharacterId name/id, reuses
`characterdelta._resolve_char_id`) + `base_abilities`/`unlocked_abilities` (active-ability ids → `AA:n` tokens) +
`supporter_blocking_status`/`beneficiary_blocking_status` (reuse `encode_status_list`). Emits a PARTIAL
`MagicSwordSets.csv` (per-id merge, `EnumerateCsvFromLowToHigh`, no base read → offline). Row verified vs the base
(`1;1;3;AA:25, AA:26;AA:50;Silence(3);Sleep(17), Mini(28)`). build validate/emit + deploy startup-CSV wiring. 2 tests.

### Added — `[[status_set]]` → StatusSets.csv: author the status BUNDLES actions inflict (0.9.85)
Completes the action→status story: `[[battle_action]] status_index` (0.9.84) points an ability at a status SET;
this authors new sets. **`[[status_set]]`** = `id` (0-38 = base, ≥39 = custom), `name` (cosmetic), `statuses`
(a BattleStatus list, reusing `encode_status_list`). Emits a PARTIAL `Data/Battle/StatusSets.csv` — the engine
merges per-id low→high (`FF9BattleDB.LoadStatusSets` via `EnumerateCsvFromLowToHigh`), so it ships ONLY the
author's rows (no base read → fully offline + provenance-clean). `actiondelta.build_status_sets` + the build
validate/emit wiring + the deploy startup-CSV copy loop (RELAUNCH). Row format `Name;Id;Name(idx)…` verified
against the base (`Doom + Slow;39;Doom(27), Slow(20)`). 5 tests; full suite green.

### Added — round out `[[battle_action]]` / `[[status]]`: targeting, presentation + status interaction (0.9.84)
The niche player-side levers, completing the Actions.csv / StatusData.csv author surfaces (column-adds to the
existing `actiondelta` emitter + three new committed encoders):
- **`[[battle_action]]`**: `targets` (TargetType, by name/id), `menu_window` (TargetDisplay), `default_ally` /
  `for_dead` / `default_on_dead` / `camera` (booleans), `vfx1` / `vfx2` (anim ids; `vfx1` is signed Int16),
  `status_index` (the StatusSets row an action inflicts/cures).
- **`[[status]]`**: `clear_on_apply` / `immunity_provided` (BattleStatus lists — what applying a status CLEARS /
  what it grants IMMUNITY to).
- New `battlecsv` encoders: `encode_target_type` / `encode_target_display` (committed `TargetType` / `TargetDisplay`
  enum names → `Name(value)`) + `encode_status_list` (`BattleStatusId` → `Name(idx), …`). Verified against the
  engine PARSE side (`CsvParser.EnumValue` reads the int in the parens — the name is cosmetic; `Boolean` reads
  char 0; `ParseBattleStatus` splits the comma-list), so the emit round-trips the base file's own write format
  EXACTLY (`Defend(15), Poison(16)`, `AllEnemy(8)`). cp1252/LF, range-checked offline. 11 tests; full suite green.

### Added — `[[ability_feature]]` → AbilityFeatures.txt: author what abilities DO, no DLL (0.9.83)
The player-side "prize" lever: emit a drop-in Memoria `AbilityFeatures.txt` — the DSL behind Auto-Haste, killers
(Man Eater), MP+20%, Counter, gil-gated casts, command disables. A PARTIAL file merged per-ability over the base.
- **`[[ability_feature]]`**: `kind` (SA/AA/CMD), `ability` (a SupportAbility/active name or id; CMD = int id),
  `cumulate` (the trailing `+` merge flag; default `true` = stack over the base, `false` = full override / clear),
  `comment`, `features` (the `[code=...]` / feature-line body, passed through OPAQUE — the engine validates the
  NCalc formula at load). `abilityfeatures.py` (mirrors `battlepatch` in shape, the CSV-deltas in lifecycle).
- Reuses the committed SA name table (`characterdelta`) + the live `Actions.csv` AA resolver (`actiondelta`);
  provenance-clean (emits only the author's blocks). Offline structure-validation: id range per kind, balanced
  `[code]`/`[/code]`, no nested header, the closed AA/CMD `[code=TAG]` sets (warn on unknown/cross-kind), the
  special-id words `Global`/`GlobalLast`/`GlobalEnemy`/`GlobalEnemyLast` (kind-gated). CLI `ability-features [--tags]`.
  Deploys via the startup-CSV copy loop (`.txt`-aware backup/revert) → **RELAUNCH to apply**.
- Built from a 4-agent recon spec + validated by a 4-lens adversarial review. The review confirmed the whitelists
  EXACTLY match the engine parsers (no real ability is false-rejected or mangled) and caught two bugs + four
  fidelity fixes: ★ the **indented-SA-verb silent no-op** (the engine `^verb` matcher ignores leading whitespace
  → emit now strips body lines to column 0), a **single-table dict build crash** (→ routed through `_as_list` so
  build matches lint), the empty-body "clear" override, the multi-line `[code]` warning, the AA id-0 warning, and
  the exact-token SA verb hint. 28 tests; full suite green. ★ **IN-GAME PROVEN (2026-06-14):** a `>SA Global`
  `StatusInit AutoStatus Haste` block (emitted from `bt_trigger.field.toml`, deployed via `deploy_field.py`'s
  `.txt`-aware copy loop, RELAUNCH) made the WHOLE PARTY start every battle Hasted, no ability equipped — the
  no-DLL ability-effect DSL works end-to-end (author → build → deploy → in-engine).

### Added — enemy `flags` lever + the gap-map reconciled (0.9.82)
- **`[[scene.enemy]] flags`** (raw16 `SB2_MON_PARM.Flags@48`): the one enemy-identity field BattlePatch can't
  reach (not a `[PatchableField]`). Named bits `die_atk`/`die_dmg` (death-animation path) + **`non_dying_boss`**
  (the enemy SURVIVES HP=0 — for scripted boss phases); accepts a name / list of names / raw int (the unnamed
  high bits pass through to the enemy's AI `.eb`). `scene_data._MON_FLAG_NAMES`, from `ENEMY.cs:37-39`.
- **Gap map reconciled — the WHOLE lever map** (`docs/BATTLE_DESIGN.md`): the "Kit" column was systematically
  stale (Phases 3/5/6 shipped but the doc wasn't updated). Two audit passes (the second a 7-agent workflow that
  verified every claim against the code) flipped ~36 stale entries:
  - §2 **(a)** per-enemy stats: `category`/`hit_rate`/4 defences/`blue_magic`/`win_card`/element affinities/status
    masks/`bonus_element`/drop-steal rates/`max_damage_limit` are all built (`scene_data` raw16 + `battlepatch` BP);
    `flags` added (above); only the inert per-type `AP@50` remains unexposed.
  - **(a′)** the AA_DATA enemy attack table → done via `[[battle_attack]]`/`[[battle_patch.attack]]` (BP by name).
  - **(a″)** pattern Rate/AP → done (BP / `[scene] ap`). **(a‴)** scene-wide flags (preemptive/back-attack/
    can-escape/…) → done via the BattlePatch SCENE token (`battlepatch.SCENE_FLAGS`).
  - **(b)** enemy AI: all six rows were understated → done (the Phase-6c `[[scene.ai_function]]`/`ai_phase`/
    `ai_insert`/`ai_patch` + `ai_entry` surfaces).
  - **(c)/(d)/(e)** CSV deltas: `[[battle_action]]`/`[[status]]` (`actiondelta`) + `[[character]]`/`[[leveling]]`/
    `[[ability_gem]]` (`characterdelta`) → done (Phase 3/5/5b).
  - §4 fidelity: the raw16 scene + battle-eb container + raw17 camera are codec-proven on real donors; the
    "what each lever needs first" list is nearly drained (only the raw17-btlseq codec remains).
  - §9: MergeScripts (default false) + raw16-tail preservation marked RESOLVED. The gap map now matches the code.

### Added — enemy BODY re-skin: `[[scene.enemy]] model =` / `model_scene =` (0.9.81)
Make a forked battle enemy LOOK like a different creature while keeping its own gameplay (stats/affinities/
rewards/AI) — the "altered model" lever, no DLL, no new codec.
- **How:** transplant a REAL donor enemy's self-consistent model block (Geo + the 6 Mot animation ids + Mesh +
  Radius + the model-attached cosmetics: bones, die/start SFX, status-icon + shadow bones/offsets) into the
  target type's `SB2_MON_PARM`, leaving every gameplay field. The donor block is read LIVE from the install (so
  the bytes are guaranteed engine-valid — `btl_init.cs:240`/`:521-522`: a Mot id that doesn't belong to the
  loaded Geo freezes the battle). `scene_data._RESKIN_RANGES` is the byte map; `reskin.py` resolves the donor.
- **Two forms:** `model_scene = "<SCENE>"` (+ `model_type = N`) copies a named real battle scene's enemy (the
  reliable form, "look like THAT enemy"); `model = "<GEO_MON_B3_* / numeric id>"` resolves a geo id and scans
  the install for the first real enemy that uses it. (Friendly creature names are FIELD models, not battle
  enemies — use a donor scene or a `GEO_MON_B3_*` id.) `--game` added to `battle-build` for non-standard installs.
- **HONEST SCOPE — a BODY re-skin, not a full one** (adversarial review flagged it; ★ in-game test confirmed the
  split): the transplanted Mot[6] drive the new model's OWN idle/damage/death, but the per-ATTACK animation is
  bound by the untouched raw17 btlseq (keyed by Konran@78) — so the ATTACK plays the target's clip retargeted onto
  the new mesh. Proven in-game: a Goblin re-skinned to the Fang IDLED as a quadruped Fang but Knifed / Goblin-Punched
  with the Goblin's animation (clip load is by name, `AnimationFactory.cs:60`, so the cross-model attack retarget
  never crashes). The build warns per slot; a full re-skin (donor raw17 attack binding + AA_DATA) is deferred.
- Validated by a 4-lens adversarial review (verified the byte ranges partition cleanly model-vs-gameplay, the
  Konran/MesCnt/Flags exclusions are correct, Radius@28 is live; caught + fixed: the attack-anim mis-scoping
  [now warns], a broken friendly-name form [F0 field models ≠ B3 battle enemies; docs/errors corrected], raw
  tracebacks on a missing install/UnityPy [now actionable `ReskinError`], a silent `model_type`-alone typo, and
  the dead `--game` plumbing). 14 new tests incl. 2 install-gated real-donor golden transplants. Full suite green.

### Changed — raw17 camera codec real-donor proven + the btlseq/sequence doc corrected (0.9.80)
A test + docs pass (no behaviour change) closing two `docs/BATTLE_DESIGN.md` gaps surfaced by an analysis workflow.
- **Camera codec golden round-trip on a REAL donor** (`test_battle_scene_codec.py::test_camera_codec_golden_roundtrip_real_donor`,
  install-gated): `serialize_block(parse_block(raw17)) == raw17[camOffset:]` **and** `splice_block(raw17, …) == raw17`
  on `EF_R007`. The opening-camera codec was previously synthetic-tested only; it is now proven lossless on actual
  Square-Enix bytes (the camera-codec analog of the raw16 scene-codec golden). Resolves the §9 open question.
- **Doc correction (the mischaracterization):** the raw17 `btlseq` attack-choreography body was labelled "cannot
  author." Corrected — the *kit* lacks a sequence codec, but the *engine* permits **data authoring with no DLL**.
  New **§2(h)** documents the engine-verified facts (a 10-agent analysis, 3 claims adversarially re-derived from
  source): two channels (binary `btlseq.raw17` via `gSeqProg[]`; text `Data/SpecialEffects/<ef>/*.seq` via
  `UnifiedBattleSequencer`, gated by `SFXRework`), both no-DLL whole-file overrides; the genuine gameplay levers
  (hit-count = total damage via repeated `Calc`; effect-gating; text-only target-rescope + `gEventGlobal` writes);
  what sequences CANNOT change (the damage math, bound from `AA_DATA`/`scriptId` before the sequence); and why
  sequence authoring is **not** a custom-model stepping-stone (it references existing anim/model ids by name).

### Added — `[[scene.enemy]] ai_entry` = an explicit AI-binding override -> a forked boss is now FULLY declarative (0.9.79)
Closes the last gap: a complete forked boss from `battle.toml` alone, no hand-patches.
- **`[[scene.enemy]] ai_entry = N`** overrides `rewrite_main_init`'s generic `1+type` AI binding (used by
  `monster_count`). EF_R007 is an OFFSET-entry donor — its Main_Init `SWITCH(B_SYSVAR[31])` binds the Goblin
  (type 0) to entry **2** (entry 1 is a different type's AI), so `monster_count` alone bound the WRONG, turn-less
  AI (the Goblin stood idle). `ai_entry` pins the right entry (find it with `battle-ai <scene>`). Validated offline
  (a bad/empty entry fails `validate` with a clear message, not just at build).
- So the whole forked boss = `monster_count` (uniform spawn) + `[[scene.enemy]] type=… ai_entry=…` (the binding) +
  `[[scene.ai_phase]]` (the HP phase). The previously-needed rotation **reseed drops out** — `ai_phase` overrides
  the attack index, so the seed is moot. Proven on a clean EF_R007 fork: Main_Init binds entry 2 + the HP-phase
  splices + lint-clean (the same behaviour as the hand-patched, in-game-proven build).
- 4 new tests; full suite green.

### Added — declarative enemy-AI authoring: `[[scene.ai_phase]]` / `[[scene.ai_insert]]` + `B_MEMBER` naming (0.9.78)
Productizes the in-game-PROVEN HP-phase / branch-insert capability into `battle.toml` (was hand-spliced Python).
- **`[[scene.ai_phase]]`** — a high-level "enrage below X% HP" surface: `entry`/`tag`/`stat` (hp/mp/at)/`below`
  (unit fraction)/`then`/`else` (attack index below/above the threshold). Generates the exact `cur < max/N`
  branch 56 shipping bosses use (the `_E`/`B_PICK`/`B_COUNT` extract idiom) and splices it before the function's
  `Attack`; the attack-index variable is INFERRED from that `Attack`. **Proven byte-identical** to the hand-built
  branch that was in-game proven (Goblin Knifes above half HP → Goblin Punch below). `then`/`else` are
  range-checked against the scene attack count (the one fault the composed lint can't see).
- **`[[scene.ai_insert]]`** — the general length-changing primitive made declarative: splice an assembled
  fragment into a function at a locator (`before`/`after` = a command mnemonic, or `at` = a body offset), via
  `eb.edit.insert_in_function`. Composed + linted in the build like `ai_function`/`ai_patch`.
- **`B_MEMBER` naming** (`eb/_membertable.py`): the `btl_scrp.GetCharacterData` selector→field map (cur.hp=36,
  max.hp=35, MP/ATB/status/defence/…). `disassemble_ai` now annotates `B_MEMBER(36)` as `# B_MEMBER 36=cur.hp`
  (read), and the assembler accepts `B_MEMBER(cur.hp)` by name (write) — the `pretty_expr` round-trip stays raw.
- Validated by a multi-lens adversarial review (caught + fixed: a boundary-blind jump-straddle guard that could
  ship a corrupt-but-unlinted eb, a mid-instruction `at`, an append-at-end locator/splice contradiction, an
  uncaught non-numeric `below`, a divisor overflow, an unchecked then/else). `eb.edit.insert_in_function`'s
  straddle check is now boundary-correct (rejects genuine corruption, allows the "before X" target retarget).
- 40 new tests; full suite 1361 green. **Branch/phase splice in-game proven; the declarative surface reproduces
  it byte-for-byte.** Remaining gap: the Main_Init binding fix + seed reseed aren't yet declarative.

### Fixed — scalar-`zone` / string-iterable lint guards on `[[shop]]` / `[[jump]]` / `[[savepoint]]` (0.9.90)
- The `validate()` paths for `[[shop]]`, `[[jump]]`, and `[[savepoint]]` called `len(zone)` on the raw value, so a
  scalar `zone = 5` raised an uncaught `TypeError` that aborted the whole lint with a traceback (instead of a clean
  problem); and `[[shop]] sells = "Potion"` (a bare string) iterated char-by-char into per-character "unknown item
  'P'/'o'…" noise. Added `isinstance(list/tuple)` guards (a new `_zone_desc` helper reports the point count or the
  type, never `len()`-crashing in the message) — mirroring the same guards the synthesis review folded into
  `[[synthesis]]`. The deferred sibling-hardening follow-up from that review, now closed. +4 tests.

### Added — `[[item_text]]`: an item's menu NAME + description text, no DLL (0.9.89, ★ IN-GAME PROVEN)
- Rename an item or rewrite its description — the text companion to the stat tuners (`[[item_effect]]` changes how
  much a Potion *heals*; `[[item_text]]` changes the menu text that *says* so): `[[item_text]] name = "Potion"` +
  `display_name = "Mega Potion"` and/or `description = "Restores 15 HP."` (at least one). Mod-global + repeatable.
- **Channel = a drop-in `TextPatch.txt`** at the mod-folder root — the *same* per-folder patch-file mechanism the
  kit already emits for `DictionaryPatch.txt` / `BattlePatch.txt` (read once per folder at
  `DataPatchers.Initialize` → `TextPatcher.PatchTexts`). Each item becomes a `>DATABASE` find/replace gated by NCalc
  on `Database == 'RegularItem' && EntryId == <id> && IsNameEntry/IsHelpEntry`. The kit writes **only your strings +
  the resolved id** — it reads nothing from the bundles (fully provenance-clean, unlike the CSV deltas).
- **Grounded in the Memoria source** (`TextPatcher.cs` + `FF9TextTool.cs:776-789`, both fully read): `SetItemName`
  flags `IsNameEntry`; `SetItemHelpDesc` **and** `SetItemBattleDesc` BOTH flag `IsHelpEntry` → the menu-help and
  in-battle descriptions are **inseparable** through this channel, so `description` sets both. Full-replace uses the
  Multiline-immune `Find: \A[\s\S]*\z`; the emitter escapes `$`→`$$` (Regex.Replace group-ref) and carries real
  newlines as `\n` (the engine reads the patch line-by-line, then converts `\n`→newline).
- New `content/itemtext.py` (`render_block_lines` / `validate_blocks` / `merge_text_patch`) + `ModLayout.text_patch`
  + `build._emit_item_text` (mod-global aggregate + dedup-warn) writing `TextPatch.txt` in `build_mod` +
  `validate()` lint + `deploy_field.py` non-clobbering splice-under-`//`-markers (mirrors the `BattlePatch.txt`
  merge) with revert + RELAUNCH note. `deploy_campaign` ships it for free (whole-dist copytree). 31 tests
  (1530 total). FORMAT.md `[[item_text]]` section.
- **Multi-lens adversarial review** (3 lenses × verify) folded 4 real findings: reject a *literal* backslash-`n`
  (the engine rewrites `\n`→newline, so it can't be shown literally — fail offline, not in-game); reject `NoItem`
  (255), mirroring the sibling `[[shop]]`/`[[synthesis]]` guards; key the cross-field dedup-warn on the **resolved
  id** so name/id aliases of one item still warn; and reword the same-field-twice warning ("twice on X" vs the
  misleading "in two fields (X and X)"). One finding refuted (first-error-only lint — intentionally mirrors
  `battlepatch.validate_blocks`).
- **★ IN-GAME PROVEN (2026-06-13):** a `[[item_text]]` on the Potion (item 236) showed **"Mega Potion"** in the
  Items menu with the help bubble **"Restores 15 HP."** — both the `display_name` (IsNameEntry) and the
  `description` (IsHelpEntry, menu-help + battle) landed. This also settles the last open question: the patchers
  ARE loaded before the item text is imported (`DataPatchers.Initialize` in `AssetManager.DelayedInitialization`
  precedes the text-bundle import), so a startup-time `>DATABASE` patch applies. Pairs with the 0.9.88
  `[[item_effect]]` proof (that made the Potion *heal* 15; this makes the menu *say* so) — a full no-DLL retune.

### Added — `[[item_effect]]`: tune a consumable's use-effect (ItemEffects.csv), no DLL (0.9.88, ★ IN-GAME PROVEN)
- Tune what a **usable item** does: `[[item_effect]] name = "Potion"` + any of `power` (heal/damage, 0-9999) /
  `rate` (status chance, 0-100) / `element` / `status` (a `BattleStatus` mask by name, e.g. `["Poison"]`) /
  `for_dead` (usable on a KO'd target). Emits an `ItemEffects.csv` (`ItemEffect`) delta — the item is located by its
  `EffectId` and the row is edited **in place** (`EffectId` is **1:1** with a usable item — verified 32/32, no
  shared `Empty` row, unlike `BonusId`). The effect's **behaviour** (`ScriptId`/VFX/target) is preserved, so
  `status` only sets *which* statuses the effect concerns — inflict-vs-cure follows that existing `ScriptId`.
- **Grounded in the Memoria source:** `ItemEffects.csv` = `Id;Targets;DefaultAlly;Display;AnimationId;Dead;
  DefaultDead;ScriptId;Power;Rate;Element;Status` with `#! IncludeId`; whole-row merge by Id (`ff9item.LoadItemEffects`
  via `EnumerateCsvFromLowToHigh`) → a partial delta carries the base header verbatim + only the patched rows.
  `encode_statuses` maps status names → the `BattleStatus` UInt64 mask (the kit's existing `itemstats.STATUSES`).
- New `[[item_effect]]` block in `content/itemdata` (+ `build_item_effects_delta`, `encode_statuses`) + the
  `_emit_item_data` bucket + `write_item_data` param + `ModLayout.item_effects_csv` + `config` + `deploy_field`
  reversible CSV loop + `_STARTUP_CSVS` (RELAUNCH) + `validate()`. Base read LIVE in cp1252, **no game data
  committed**. Multi-lens adversarially reviewed (0 blockers): folded a `UInt64` upper-bound guard on a raw
  `status` bitmask (an over-range mask would `OverflowException` + hard-quit at load) + relaxed the lint to match
  the engine (a gem/Tent with a use-effect is tunable, not just "Usable"-typed consumables). 14 tests (1547
  total).
- **★ IN-GAME PROVEN (2026-06-13):** Potion `power` retuned 10→1 → it healed **15 in combat** (`Power × 15`,
  `BattleCalculator.CalcHpMagicRecovery`) and **10 out of combat** (the field's `× 10`), down from vanilla 150/100 —
  a single `Power` edit scaling **every** use-context because both the battle script and the field item-use read
  the same `ItemEffect.Power`. (The menu *description* still reads "150 HP" — that's the separate item-text channel.)

### Added — `[[item]] teaches`: the abilities a piece of gear teaches (Items.csv AbilityIds), no DLL (0.9.87, ★ IN-GAME PROVEN)
- FF9's "learn abilities from equipment" core: `[[item]] teaches = ["Soul Blade", "Auto-Reflect"]` (ability **names**,
  or explicit **`AA:`** active / **`SA:`** support tokens) **REWRITES** the item's `Items.csv` `AbilityIds` cell — the
  character can use those abilities while the gear is equipped and masters them by earning AP. Rides the existing
  whole-row `[[item]]` delta (composes with `price`/`sell`/`equippable_by`/BonusId-repoint on one row); `teaches = []`
  clears it.
- **Grounded in the Memoria source:** the `AbilityIds` cell is a **comma-list of `AA:X`/`SA:X` tokens inside one
  semicolon-cell** (no delimiter clash), parsed by `CsvParser.AnyAbilityArray`/`AnyAbility` (`AA:` pooled `/192`,
  `SA:` `/64 + 192`). Names resolve via the kit's existing provenance-clean `abilities` module (live-read of the
  per-character pool CSVs — `AA` = Actions, `SA` = support), canonicalised to tokens via `decode_token(resolve(...))`.
  The AP-to-master *cost* stays on the character pools (the battle/character lane), not the item.
- `content/itemdata.ability_tokens` + the `[[item]]` delta wiring + `abilities.is_token` + `build.validate` (tokens
  checked offline; a NAME only when the pools are reachable — no false positive offline). Base read LIVE in cp1252,
  **no game data committed**. Multi-lens adversarially reviewed (0 blockers): folded a real offline-lint gap (a
  token-SHAPED-but-malformed entry like `AA:nope` was misclassified as a name, so a no-install lint silently
  skipped it — `is_token`/`resolve` now treat any `AA:`/`SA:` prefix as a token and reject a bad index offline) +
  a non-equipment `teaches` no-op guard + the per-character-pool + ambiguous-name caveats in FORMAT.md. 13 tests
  (1536 total). **★ Engine note:** a taught ability only takes effect for a character whose learnable pool already
  contains it (`ff9feqp`/`BattleResultUI.AddAp` match `AbilityIds` against the wearer's pool).
- **★ IN-GAME PROVEN (2026-06-13):** `teaches = ["Soul Blade"]` on Mage Masher (vanilla teaches Detect/What's That)
  → equipping it on Zidane made **Soul Blade** appear in his Skill command + Ability screen (Soul Blade is in
  Zidane's pool); **unequipping removed it** — the falsifiable check confirming it's the item, not pre-mastery.

### Added — `[[synthesis]]`: custom synthesis shops (recipes + opener), no DLL (0.9.86, ★ IN-GAME PROVEN)
- A **synthesis shop** combines ingredient items + gil into a new item. `[[synthesis]] shop = N` + `recipes = [{
  result, ingredients, price }, ...]` emits a `Data/Items/Synthesis.csv` (`FF9MIX_DATA`) delta; the opener is the
  **same `Menu(2, id)`** as a buy shop (reused verbatim from `content/shop.py` — NPC `opens_shop = N` or a standalone
  `zone`). The one whole FF9 item-system the kit had **zero** support for (gap-audit's biggest hole).
- **Grounded byte-for-byte in the Memoria source:** `Synthesis.csv` = `Comment;Id;Shops;Price;Result;Ingredients`
  with `#! UseShopList` (so `Shops` parses as an `Int32[]`), **whole-row merge by Id** (`ff9mix.LoadSynthesis` via
  `EnumerateCsvFromLowToHigh`) → the kit **mints recipe ids above the base max (63)** so a delta only *adds* recipes.
  A shop id opens as **Synthesis iff it is absent from `ShopItems.csv`** (`ff9buy.FF9Buy_GetType`); a shop's recipes
  are every row whose `Shops` contains the id (`ShopUI.InitializeMixList`). So the synth `shop` id must be `>= 32`,
  `<= 255`, and **not** a `[[shop]]` buy id — the build **errors** on that collision (it would flip to a buy shop).
- Ingredient duplicates are preserved (need N copies); `NoItem` dropped; base read LIVE in cp1252, **no game data
  committed**. `content/synthesis.py` + `build._emit_synthesis` (mod-global) + the synth `zone` opener (reuses
  `shop.inject_shop_regions`) + `ModLayout.synthesis_csv` + `config` + `deploy_field` reversible CSV loop +
  `_STARTUP_CSVS` (RELAUNCH note) + `validate()`. Multi-lens adversarially reviewed (0 blockers; folded a real
  `ConfigError`-escapes-the-build fix — also in the `itemdata` sibling — + lint type-guards for a scalar `zone` /
  string `ingredients` + doc/message precision). 21 tests (1520 total).
- **★ IN-GAME PROVEN (2026-06-13):** a custom synth shop (id 50, opened by a press-region `Menu(2, 50)` in a test
  field) opened as a **Synthesis** shop and offered a **net-new** recipe (Mythril Dagger ← Mage Masher + Potion, 50
  gil — not a vanilla combo); synthesizing it produced the item and deducted the ingredients + gil. Confirms the
  minted `Synthesis.csv` recipe row + the buy-vs-synthesis routing (id 50 absent from `ShopItems.csv` → Synthesis).

### Added — quick-win item columns: weapon `category`/`status_index`/`rate` + item `equippable_by` (0.9.85, ★ IN-GAME PROVEN)
- Extends the `[[weapon]]`/`[[item]]` CSV-delta surface (`content/itemdata.py`) with four more stock-moddable,
  no-DLL levers the kit previously only **read** for the Info Hub:
  - **`[[weapon]] category`** — the weapon class (`short-range`/`long-range`/`throw`/`offset`, by name or a 0-255
    `WeaponCategory` bitmask). Adding `throw` makes a weapon eligible for Amarant's Throw. (`Weapons.csv Category`, a Byte.)
  - **`[[weapon]] status_index` + `rate`** — the weapon's status effect: `status_index` selects an existing
    `StatusSets.csv` row (the `add_status[]` table). In Memoria the live consumer is **Soul Blade** (Zidane's Skill,
    for his thief-swords), which applies it directly; the normal-attack "Add Status" path is **dummied**
    (`TryAddWeaponStatus` has no callers), so `rate` (0-100) only feeds custom NCalc formulas (`WeaponRate`).
  - **`[[item]] equippable_by`** — a list of party-character names that **REWRITES** the item's 12 `Items.csv`
    equip-by-character bits (exactly those can equip it; everyone else cleared). Composes whole-row with `price`/`sell`/BonusId.
- Grounded byte-for-byte in the Memoria schema (`ItemAttack.cs` cols Category/StatusIndex/Rate, `ItemInfo.cs` 12-char
  mask, `WeaponCategory`) + the real install CSVs. `category` clamps to a Byte and `rate` to 0-100 (overflow crashes the
  loader / over-applies otherwise); `encode_category`/`encode_characters` validate names. `build.validate` lints bad
  category/character names + an **out-of-range `status_index`** (a KeyNotFound battle-crash, like the Phase-4 trap),
  range-guarded against the install's `Data/Battle/StatusSets.csv`. +15 tests (53 in test_itemdata; **1499** total).
- Closes two deferred item-lane tails (weapon class/status-on-hit + who-can-equip). Still deferred: consumable
  use-effects, synthesis recipes, the gear→ability list, item name/description text, net-new ids (>254, needs a DLL).
- **★ IN-GAME PROVEN (2026-06-13):** `equippable_by = ["Zidane"]` on **Broadsword** (vanilla Steiner/Marcus/Blank
  only) made it appear in Zidane's weapon-equip list. `status_index` on **The Ogre** (a Soul Blade thief-sword,
  re-pointed from Blind to **Mini**, set 10) — using **Soul Blade** in battle visibly shrank the enemy (vs vanilla
  Blind), confirming the on-hit status edit (the live route is Soul Blade, not a plain Attack — the latter is dummied;
  a first test with Venom+Poison killed the weak enemy via DoT before the icon could be read). `category` verified
  byte-correct in the deployed `Weapons.csv`. `FORMAT.md` documents the Soul Blade mechanic.

### Added — lint warns on a verbatim-carried gated door's un-remappable window text (#11) (0.9.80)
- A `[[gateway_carry]]` story-gated door is grafted verbatim, so if it opens its OWN window (e.g. "it's locked")
  the window keeps the DONOR txid — and the carry-text remap only touches `[[object]]`/`[[player_func]]` windows,
  so `--carry-text` can't fix it. `lint_logic` now decodes each carried gateway entry's windows and WARNS when
  it shows donor text, pointing to `--verbatim` (which ships the whole donor `.mes`, so the txid resolves) or
  authoring the line — instead of silently shipping wrong text. Only **2 real fields** (352, 552) hit this; the
  full carry+remap of gateway-entry windows is deferred (low value). +2 tests. This clears the #11 interim.
- **Docs:** `FORK_FIDELITY.md` trued up — #9 marked LANDED+PROVEN, #11 status, and a "small/orthogonal backlog
  is CLEAR" summary (the rest is battle-pillar #6/#13, mitigated cosmetic #8, or `--verbatim`-covered #12).

### Changed — a synth fork now spawns at the donor's real main arrival, not a centroid guess (#9) (0.9.79, ★ IN-GAME PROVEN)
- `extract_field`'s spawn cascade now PREFERS a real per-entrance ARRIVAL position (the player Init's
  `D9(0)/D9(4)` block, where the engine actually drops the player walking in a door) over the donor charPos
  (often a cutscene staging spot) or the c.1 walkmesh-centroid. Among the arrivals valid for the fork (in-bounds,
  on-camera, clear of every trigger zone, in the main walkmesh region) it takes the one nearest the visible
  centroid — the natural main-entrance landing, and FAITHFUL (a coordinate the real field uses). The Dali shop
  fork now spawns at its real entrance `(439,-122)` instead of the centroid `(83,209)`.
- Falls through to the exact c.1 charPos→centroid cascade when no arrival qualifies (a single-spawn field, a
  frame mismatch, or all arrivals off-screen/gated) → **byte-identical** there, so c.1 (in-game proven) and the
  blank/hut paths are preserved. A synth fork still can't reconstruct the per-DOOR table (its gateways are
  retargeted — that's `--verbatim`'s job), but the DEFAULT landing now matches the real field. +1 test.
  ★ **IN-GAME PROVEN** (Dali synth fork on scratch slot 4012): the player spawns at the shop's real entrance.

### Added — fork-report flags per-door player spawn (#9) (0.9.78)
- `eventscan.scan_player_arrivals(eb)` decodes a field's per-ENTRANCE arrival table: a warp sets the entrance
  var `D8:2` then `Field()`, and the target's player Init reads `D8:2` (a bare `05 D8 02 7F` push feeding a
  `0x06` switch) and branches to one `D9(0)/D9(4)/D9(6)` (x/z/face) block per entrance. Returns
  `{reads_entrance, arrivals, distinct}` (read-only; never raises). Grounded in the engine (`EventEngine`
  `JMP_SWITCHEX` 0x06) and verified across fields (Alexandria Main St = 4 blocks; Dali shop = 2 distinct spots).
- `fork-report` gains an **Arrival** line when a field has >1 distinct spawn: it warns that a SYNTH fork
  collapses the table to one `[player] spawn` (you arrive at the same spot via every door) and that `--verbatim`
  ships the real table. This is the #9 fidelity signal — surfaced before you fork. +3 tests.
- **Scope note (honest):** per-door spawn is FAITHFUL under `--verbatim` (it carries the whole player Init). A
  synth fork can't meaningfully *reconstruct* the table because its gateways are RETARGETED — the donor's
  entrance indices don't carry over to a fork's own doors. So the right answer for per-door fidelity is
  `--verbatim`, and the report now points there. (A bounded synth follow-up: use the donor's PRIMARY arrival as
  the default single spawn — a better default than the c.1 walkmesh-centroid — left for a separate in-game tick.)

### Added — equip stat bonuses: `[[equip_bonus]]` → `Stats.csv` / ItemStats (the level-up-growth lever, full authorship), IN-GAME PROVEN (0.9.81)
- Tune an item's **equip stat bonus** + elemental affinity via a partial CSV delta — **no DLL**. New block in
  `content/itemdata.py`: `[[equip_bonus]] name=…` with `speed`/`strength`/`magic`/`spirit` (the 4 growth-stat
  bonuses = `Stats.csv` Dexterity/Strength/Magic/Will — the input the engine's level-up accumulator reads,
  `ff9play.cs:302-305`, ~32 levels per permanent point) + `attack_element`/`guard_element`/`absorb_element`/
  `half_element`/`weak_element` (the 5 affinity bitmask columns). This closes the items-lane gap behind the
  classic FF9 "equip stat-boosting gear before you level" mechanic — the bonus shows immediately in the status
  menu on equip (`elem = base + bonus`) and drives permanent growth.
- ★ **The shared-`Empty`-row footgun, handled.** An item's bonus lives in `Stats.csv` keyed by its `BonusId`,
  but ~100 items share the all-zero `Empty` row 0 — editing it would buff every other no-bonus item. The builder
  detects sharing (counts each `BonusId`'s users from `Items.csv`): an item with a **dedicated** bonus row (used
  by it alone) is edited **in place** (seeded from the base so unchanged columns carry); otherwise it **mints a
  fresh `Stats.csv` row** (id = max existing + 1) **and repoints the item's `BonusId`** in an `Items.csv` delta —
  isolating the change to that one item. The repoint merges into the **same** `Items.csv` row as any `[[item]]`
  price edit (whole-row merge: both channels must ship together).
- Merge model = the same `EnumerateCsvFromLowToHigh` whole-row-wins as Weapons/Armors/Items (confirmed
  `ff9equip.cs:26`); base read LIVE from the install in cp1252; the repo commits **no game data**. Wired
  mod-global (`build._emit_item_data` gained an `equip_bonus` bucket) + `ModLayout.stats_csv` + the `deploy_field`
  reversible CSV loop (+ the RELAUNCH `_STARTUP_CSVS` note) + `validate()` (name-resolves / equippable[best-effort]
  / sets a field / element-names / non-negative) + `ItemStat.is_equippable`. 16 new tests (38 in `test_itemdata`).
  ★ **IN-GAME PROVEN (2026-06-13):** Bone Wrist (id 91) equipped → **Strength +50** (in-place, dedicated row 4);
  Mage Masher (id 2) equipped → **Magic +30** (mint id 176 + Items.csv `BonusId` repoint 0→176) — both confirmed
  in the status menu. **Roadmap #1-6 remain complete; this is the deferred `Stats.csv` follow-up of #6, now
  CLOSED.** RELAUNCH to apply (startup CSV).

### Added — item-data tuning: `[[weapon]]` / `[[armor]]` / `[[item]]` (roadmap #6, the last items-lane item), IN-GAME PROVEN (0.9.77)
- Tune EXISTING item stats via partial CSV deltas — **no DLL**. New `content/itemdata.py` + field.toml blocks:
  - `[[weapon]] name=… power=… elements=[…]` → a `Data/Items/Weapons.csv` delta (ItemAttack Power/Elements).
  - `[[armor]] name=… p_def=… p_eva=… m_def=… m_eva=…` → an `Armors.csv` delta (ItemDefence).
  - `[[item]] name=… price=… sell=…` → an `Items.csv` delta (ItemInfo Price/SellingPrice).
- ★ The engine MERGES these by id low→high **whole-row-wins** (`EnumerateCsvFromLowToHigh`), so a delta = the
  base file's header block (verbatim, incl. the `#!` option flags) + only the patched rows, each COMPLETE. The
  base rows are read LIVE from the user's install (cp1252, byte-preserving — apostrophes in weapon names
  round-trip) and the delta is GENERATED at build time into the mod folder — the repo commits **no game data**
  (the same provenance stance as `itemstats`). A `[[weapon]]` resolves the item → its `WeaponId` (via Items.csv)
  → the Weapons.csv row; `[[armor]]` via `ArmorId`; `[[item]]` by item id directly.
- Wired mod-global at the mod-write stage (`build._emit_item_data`, beside `_emit_shops`) + `ModLayout`
  `weapons_csv`/`armors_csv`/`items_csv` + the deploy CSV loop (`deploy_field.py`, reversibly). `validate()`
  checks name-resolves / right-type (best-effort, needs the install) / editable-field-present / element names /
  non-negative values. Needs a RELAUNCH (item CSVs load at startup, not via F6).
- 22 tests (synthetic-CSV builders, install-free, + install-gated end-to-end + validate). ★ **IN-GAME PROVEN
  (2026-06-13):** a `[[weapon]] name="Dagger" power=88` delta deployed to `FF9CustomMap` → relaunch → the equip
  menu showed the Dagger's Attack jump (base 12 → 88), confirming the whole CSV-delta pipeline (build → emit →
  deploy → merge → engine load) end-to-end. Deferred to a follow-up: weapon Category/status, `Stats.csv` equip
  bonuses + affinity, consumable effects, who-can-equip (`CharacterMask`), and minting net-new item ids (>254 —
  needs the `RegularItem` enum/DLL).

### Fixed — a synth fork no longer stacks a self-positioning NPC into a duplicate pair (#13 a) (0.9.76)
- `scan_objects_verbatim` now **dedups InitObject sites by arg**. `InitObject(slot, arg)` addresses *instance*
  `arg`, so the same `(slot, arg)` emitted twice is one instance re-init'd — in the donor a beat **director**
  fires just one of those sites per beat, but a SYNTH (non-`--verbatim`) fork has no director and would emit
  them all, **stacking identical copies**. Found in-game forking the Dali Weapon Shop: `DAF` (a shop NPC that
  hard-sets its own position via local `D9(0)/D9(4)`, ignoring the arg) is `InitObject`'d twice at arg 0 → a
  stacked pair. The scan now carries it as **one** instance at its real self-set spot `(-226,-241)`.
- Distinct args are a genuine row and are **kept** (field-122 `BBX`: a single entry offset per arg 128/129/130 —
  it self-positions from a `D9` *base* it shifts by the arg, so the old `slot_count==1` self-position guard was
  wrong; replaced by the arg-dedup, which is correct whether the object self-positions or inherits Main_Init D9).
- No effect on `--verbatim` forks (they ship the whole `.eb`, bypassing the object graft). +2 tests (a pure
  inject-then-arm round-trip; an install-gated end-to-end on the real Dali roster). Part of the #13 (c) tail.

### Performance — the test suite no longer re-reads the 68 MB event bundle on every install-gated call (0.9.75)
- **Root-caused the "test suite takes 2 hours" report.** The full suite is healthy: **1348 passed in ~146s** serially.
  The 2-hour run was resource **contention** — while pytest (pinned to one core) ran, concurrent background work
  hammered all cores AND re-read the large `p0data*.bin` bundles, thrashing the OS file cache so each of the
  ~150 install-gated `UnityPy.load(p0data7)` calls became a *cold* 68 MB physical read instead of a warm one.
- **Fix (hardens that failure mode):** `extract._load_env()` — a bounded-LRU in-process cache of the loaded
  STATIC base-game bundles, keyed by absolute path. `extract_event_script` / `extract_mapconfig` /
  `EventBundle` / `find_field` now reuse one parse of the hot event bundle instead of re-loading it per call
  (~5x on that pattern; the cache holds exactly the bundles in flight, the hot one staying resident by recency).
  Mirrors the existing `_load_mod_bundle` but kept SEPARATE — mod-folder bundles mutate on deploy, base bundles
  never do. `build_field_index` (force-scan, disk-cached) and `_events_bundle` (one-time detection) are untouched.
  This also speeds real CLI usage (a fork reads the event bundle for `.eb` + MapConfig). +2 tests.
- **Parallelism (optional):** added `pytest-xdist` to the `dev` extra. `py -m pytest -n 6` runs the suite in
  ~56s (2.6x) and stops a single pytest process being starved under load. ~6 workers beats `-n auto`/12 (66s) —
  the install-gated tests are disk-bound on the shared bundles, so too many workers re-contend on I/O.

### Fixed — a fork no longer spawns the player in a walled-off walkmesh pocket (#13 c.1) (0.9.73, ★ IN-GAME PROVEN 0.9.75)
- `import` now keeps the auto-picked `[player] spawn` in the **main walkable region**. A real field's stored
  spawn (`.bgi` charPos) is often a cutscene staging spot — for a shop it sits BEHIND the counter, a small
  walkmesh component walled off from the customer area, so a fork stranded the player there with no way out
  (found in-game forking the Dali shop). The spawn cascade now computes the walkmesh's connected components
  (`BgiWalkmesh.tri_components()`, by triangle neighbour links) and restricts every spawn candidate to the
  component with the most on-camera verts — so charPos is accepted only if it's in that main region, else the
  fallback centroid is taken from it too.
- ★ Offline-confirmed on the Dali shop: its walkmesh splits into a 21-tri customer area + a 7-tri behind-counter
  pocket; the spawn moved from `(-489,-348)` (pocket) to `(83,209)` (the customer area). **No-op on a
  single-region walkmesh → byte-identical** (the common case is untouched). +3 tests (`test_spawn`, incl. an
  install-gated Dali main-region assertion). This is part of the #13 (c) diorama tail.
- ★ **IN-GAME PROVEN** (fork deployed to scratch slot 4012): the player now spawns in the customer area, free to
  walk and reach the exit — no longer trapped behind the counter.

### Added — save-item editor: VANILLA (main-block) AP / ability editing, IN-GAME PROVEN (0.9.72)
- The AP / ability-mastery editor now reaches **vanilla (no-extra) saves** too, via the encrypted main block's
  old-format `pa` array — completing AP across both save kinds (the 7→7b pattern, now 8→8b).
- ★ **Layout finding (derived from the alpha-sorted SharedDataBytesStorage schema, empirically confirmed):** the
  244-byte old player struct (base `basis@5751`) lays out `…equip@5784 exp info@5793 level max name(128) pa@5936
  sa@5984…`, old-slot 8 ending exactly at `rareItems@7947`. A vanilla save's `pa@5936` decodes to each char's
  base-pool AP (Flee@40, Soul Blade@35, …), and the per-slot `info.menu_type@5793` gives the live preset. The
  vanilla saves use the **vanilla pool order**, so by-name resolution is correct on them.
- **`save_items.set_main_ap(container, block, character, ability, value)`** writes the `pa` byte(s) for one
  old-slot — `all` (mod-safe, every position) or a single ability by name/`AA:X`/`SA:X`/id resolved to its pool
  index. + `read_main_abilities` + `main_report`/`ItemReport.abilities` (so `items-inspect` shows AP on vanilla
  slots) + **`set_ap_in_save`** dual-write (extra-first, vanilla → main only) + `render_ability_dual`. CLI
  `items-set-ap` on a container now dual-writes; GUI Abilities works on vanilla slots.
- 5 new tests (synthetic container + install-gated by-name); 1336 suite green. Offline-validated on a temp copy
  of the real container's vanilla block (single by-name `Sacrifice` 28→55, `all max` 21/48→48/48, scoped to only
  that block + that slot's `pa`).
- ★ **IN-GAME PROVEN (2026-06-13):** `items-set-ap … Zidane all max --slot 0 --save-no 0 --apply` on the VANILLA
  slot 1/save 1 → loaded → Zidane's Ability menu showed every ability mastered (`21/48` → `48/48`). Note the old
  format caps at **48** abilities/char (the modern Moguri `pa_extended` carries 50 — see 0.9.71); each `all` masters
  everything that save's format can hold.

### Added — save-item editor: AP / ABILITY-MASTERY editing (the "AP unlocks" the user asked about), IN-GAME PROVEN (0.9.71)
- A new editor for a character's **ability AP / mastery** — set the AP a character has earned toward an ability
  (so an active ability becomes permanently usable, or a support ability becomes equippable). Memoria-extra-only
  for now (a vanilla no-extra save's main-block AP is a follow-up, like the stat editor's 7→7b).
- **`abilities.py`** (new, provenance-clean like `itemstats`/`keyitems` — ships nothing): the mod-agnostic
  `AA:X`/`SA:X` ↔ integer `abil_id` codec (matches Memoria `CsvParser.AnyAbility`/`ff9abil` exactly, round-trips
  even mod high-pool ids), plus a **best-effort** name + AP-to-master lookup read live from the install's
  per-character pool CSVs (`Data/Characters/Abilities/<Preset>.csv`). A modded id with no base entry degrades to
  its `AA:X`/`SA:X` token (no crash) — important because the user runs Moguri (custom ability pools).
- **`save_items.set_ap_extra(character, ability, value)`** — `ability` = a name / `AA:X` / `SA:X` / numeric id /
  `all`; `value` = `master` (the requirement, or AP_CAP=255 when unknown) / `max` / `forget` / a number. Edits
  the EXTRA's `players[].pa_extended` (`{id,cur}`), keyed by `info/menu_type` = the `CharacterPresetId`. The save's
  own `pa_extended` is the source of truth (the engine keys AP by pool entry), so it's correct on a modded save.
  Same safety as every prior writer: GATE 1 + a scoped diff (only that player's `pa_extended` moves) + atomic +
  post-write confirm + dry-run default + `.bak`. + `read_abilities` (mastered / in-progress, in `items-inspect`)
  + `render_ability_write`. CLI **`items-set-ap`**; GUI **Abilities** section; **`items --abilities`** lists which
  ability names resolve per character.
- **Adversarial-review hardening** (a 3-lens engine-fidelity / python-safety / integration workflow, 4 findings,
  all folded in + regression-tested): a save with `pa_extended` but no `menu_type` now degrades instead of
  crashing the whole report; a **duplicate** `pa_extended` id sets EVERY match (the engine loads the last) so the
  edit is deterministic; the bulk `all` summary classifies mastery from the resolved per-ability outcome and shows
  `changed/pool-total`.
- New `abilities.py` tests + ability write tests (synthetic + install-gated real-save dry-run); 1307 suite green.
- ★ **IN-GAME PROVEN (2026-06-13):** `items-set-ap <save> Zidane all max --apply` on the real Moguri save →
  loaded → Zidane's Ability menu showed **every ability mastered** (filled gem icons; 0/50 → 50/50). Confirms the
  `pa_extended` AP write loads and masters in-game, names/tokens resolve on a modded pool, and the mod-robust
  `max` force-master works.

### Added — battle-tuning Phase 6c-iii: the enemy-AI LINTER + the `[[scene.ai_function]]` build surface (0.9.72)
- **`battle/ailint.py`** — the CAPSTONE of the battle-AI stack: validate a scene's enemy AI OFFLINE (the "I can't
  see the game" superpower applied to AI). `lint_ai(eb, atk_count=)` runs SOUND checks — a shipping scene must lint
  CLEAN: **decode** (every function decodes to its boundary), **jump bounds** (every relative jump lands on an
  instruction inside its function), **reachable terminator** (a forward reachability walk flags a path that falls
  through the END without a RET/terminator — trailing NOP padding after a RET/loop is correctly UNREACHABLE), and
  **Attack index** (an immediate Attack operand `< the scene attack count`). ★ **Soundness proven by a 562-scene
  sweep: ALL 562 shipping battle scenes lint CLEAN (0 false positives).** CLI **`battle-ai --lint <scene>`** (exit 1
  on any issue).
- **`battle/aiauthor.py` + `build.py`** — the declarative **`[[scene.ai_function]]`** surface: a `battle.toml` adds
  or replaces an enemy-AI function (`entry` / `tag` / `source` / `replace`), assembled (6c-ii `cmdasm`) + spliced at
  build, applied per-language AFTER `[[scene.ai_patch]]` (length-changing follows same-length). The build VALIDATE
  hook now lints the **composed** (`ai_patch` + `ai_function`) eb — exactly what ships.
- ★ A 3-lens adversarial review (it independently re-ran the 562-sweep) confirmed the design SOUND and found + fixed
  four real defects: **(HIGH)** `_jump_target` decoded `JMP_IFNOT` (0x02) *signed*, but the engine reads it
  **unsigned** (`beq`/`getUShortIP`, unlike `bra`/`bne`) — so the backward-`JMP_IFNOT` fault the linter promises to
  catch was *missed*; now decoded unsigned (it lands out of bounds → flagged). **(MEDIUM)** the validate hook linted
  the *un-patched* donor, not the composed eb the build ships → now composes `ai_patch`+`ai_function` and lints the
  result (catches an `ai_patch` that repoints a jump/Attack-index out of range). **(LOW)** the terminator set
  `{RET, TerminateEntry}` missed the engine's other `adFin()` path-enders (`GameOver` 0xF5, `STOP`, `Battle`, …) →
  a branch ending in one was false-flagged; the set is widened and SHARED with `aiauthor`'s authoring guard so they
  never drift. **(LOW)** an out-of-`u16`-range `tag` crashed with a raw `struct.error` → now a clean `AiAuthorError`.
  44 tests (`test_ailint` + `test_aiauthor` + `test_cmdasm`). **Phase 6c COMPLETE** — the kit now reads, tunes,
  authors, *and* validates the whole enemy-AI stack on stock Memoria.

### Added — save-item editor: vanilla (main-block) STAT editing + the GUI on vanilla slots, IN-GAME PROVEN (0.9.69)
- The stat editor now reaches **vanilla (no-extra) saves** too, and the GUI's Stats control works on them —
  completing the stat editor across both save kinds (and the GUI across all five editors on every slot).
- ★ **Layout finding (empirical, verified vs the extra on all 9 players):** the old-format player struct stores
  `basis` (displayed, Bytes) at **5751** and `bonus` (the equipment accumulator, UInt16 LE) at **5759**, +244·old-slot;
  per-stat byte offsets basis `{dex:0, mgc:5, str:6, wpr:7}`, bonus `{dex:0, mgc:2, str:4, wpr:6}`.
- **`save_items.set_main_stat(container, block, character, stat, target)`** — writes the basis Byte + bonus UInt16
  (same target-stat / formula-delta model as `set_stat_extra`), scoped to those ≤3 bytes, validate gate + atomic +
  backup + confirm. + `read_main_stats` + `main_report`/`ItemReport.stats`. **`set_stat_in_save`** dual-write; CLI
  `items-set-stat` on a container dual-writes; `render_stat_dual`. GUI `_edit_stat` now uses the container path.
- 6 new tests. ★ **IN-GAME PROVEN (2026-06-13):** set Zidane's Strength 27 → 99 on the VANILLA slot 1/save 1's
  main block → loaded → the status menu showed 99 (gil + key items + other slots untouched). **The #5 save-item
  editor is now complete: gil/items/equipment/key-items/stats on BOTH Memoria and vanilla saves, via CLI and GUI.**

### Added — save-item editor: the equipment-driven STAT editor (`items-set-stat`), IN-GAME PROVEN (0.9.68)
- Edit a character's permanent growth stat — Speed / Strength / Magic / Spirit — the hidden "level up in stat
  gear" system. ★ **Engine formula (`ff9level.cs`):** `displayed = base + level·growth + (bonus >> 5)`, capped per
  stat (Speed/Spirit 50, Strength/Magic 99); `bonus` is the equipment accumulator, `basis` is the displayed
  value (recomputed from `bonus` only at level-up; on LOAD the engine runs `FF9Play_Update`, not `_Build`).
- **`save_items.set_stat_extra(extra, character, stat, target)`** — the "set target stat" model: writes BOTH
  `players[].basis.<field>` (shows immediately) AND `players[].bonus.<field>` (holds the value through level-ups).
  ★ The needed bonus comes from the **formula delta** — `new_bonus = (target − old_basis + (old_bonus>>5)) << 5` —
  which cancels the base/growth terms, so **no game-data table is needed**. Scoped to that one player's
  basis+bonus; GATE 1 + atomic + backup + post-write confirm + dry-run. + `read_stats` + `render_stat_write`.
- CLI **`items-set-stat <save> <character> <stat> <value>`**; GUI gains a **Stats** control (who / stat / value →
  Preview / Apply). 6 new tests.
- Scope: extra-only (Memoria saves — the load-authoritative store). The vanilla **main-block** stat editor is a
  follow-up — the offsets are already mapped (basis @ 5751, bonus @ 5759 UInt16, + 244·old-slot).
- ★ **IN-GAME PROVEN (2026-06-13):** set Zidane's Strength 21 → 99 on slot 1/save 3 → loaded → the status menu
  showed Strength 99 (Vivi + gil untouched). The displayed value + the bonus accumulator both set correctly.

### Added — battle-tuning Phase 6c-ii: the enemy-AI COMMAND assembler + branch insertion (0.9.70)
- **`eb/cmdasm.py`** — assembles a whole INSTRUCTION (and a BLOCK of them), the next step after 6c-i's expression
  assembler: the body of a NEW enemy-AI branch. It mirrors `disasm.read_code`'s byte-walk step for step (the `0xFF`
  extended page, the `argFlag` byte for `op >= 0x10`, the forced-expr `SET`=0x05, the stream-read operand count for
  the variable ops 0x06/0x0B/0x0D + the count-prefixed 0x29), so it reproduces the exact bytes `read_code` decoded.
  Expression operands (`{ … }`) go through 6c-i's `exprasm.assemble`; immediates are LE of the opcode's `argsize`.
- **`assemble_block`** adds the authoring layer: `label:` lines + symbolic jump targets (`JMP done`,
  `JMP_IF {expr} loop`) resolved in a two-pass walk to the relative offset the engine reads (instruction sizes are
  known up front — a jump immediate is always 2 bytes — so offsets precede the targets).
- **`battle/aiauthor.py`** — the bridge: `add_ai_function` / `replace_ai_function` assemble a branch and splice it
  into a forked battle `.eb` via the EXISTING byte-safe length-changing primitives (`eb.edit.add_function` grows the
  func table + fixes every `fpos` and later-entry offset; `replace_function_body` swaps a body of any length). The
  first LENGTH-CHANGING AI edit. CLI **`battle-ai --asm-block`** previews a block → bytes + a re-disasm proof.
- ★ A 3-lens adversarial review (decode inversion · block/jump layout · insertion safety) confirmed the layout math
  and the relative-jump survival of the splice, and found + fixed two real defects: **(HIGH)** the engine has *no
  per-function length bound*, so a branch that doesn't end in a flow terminator runs the IP off into adjacent
  bytecode at runtime — `aiauthor` now REQUIRES the body to end in `RET` (0x04) or `TerminateEntry` (0x1C);
  **(MEDIUM)** the engine reads `JMP_IFNOT` (0x02, `beq`) offset **unsigned** while `JMP`/`JMP_IF` (`bra`/`bne`) are
  signed, so a *backward* `JMP_IFNOT` would execute as a ~64KB forward jump — now rejected with a clear error.
  Plus a bracket-imbalance guard in the operand splitter. The strongest test walks the **real EF_R007 AI** and
  asserts every instruction *and* every function assembles back byte-for-byte, and that `add_ai_function` on the
  shipping Goblin AI re-parses with every other function + later entry byte-intact. 35 tests
  (`test_cmdasm` + `test_aiauthor`). **Phase 6c next (6c-iii):** a battle linter (valid AI tags, an Attack index in
  range, a reachable RET) + the declarative `[[scene.ai_function]]` build surface.

### Added — save-item editor: vanilla key items (main-block `rareItems`) + the GUI key-item control, IN-GAME PROVEN (0.9.66)
- Completes key items: a **vanilla (no-extra) save's key items** are now editable, and the **GUI** gains a
  Key-items give/remove control — so the #5 editor covers **every data type on every save kind**.
- ★ **Layout finding (empirical):** the old-format main block holds key items in a **64-byte `rareItems`
  bitfield at offset 7947** — 2 bits per item (obtained at the even bit, used at odd), 256 items (item `j` →
  byte `7947 + j//4`, shift `(j%4)*2`). Verified byte-stable: the vanilla blocks decode to sensible key-item
  sets (16 / 21 items). (The probe memory's "rareItems@7947 was WRONG" was a save with zero key bytes there —
  the *offset* is right.)
- **`save_items.set_main_keyitem(container, block, keyitem, *, obtained, used)`** — flips exactly the item's 2
  bits (validate gate · scoped byte-diff: only that byte moves · atomic · backup · position-aware confirm ·
  dry-run). + `read_main_keyitems` + `main_report` now carries key items. **`set_keyitem_in_save`** dual-write
  (main `rareItems` + extra `rareItemsEx`); CLI `items-set-keyitem` on a container dual-writes; `render_keyitem_dual`.
- **GUI** (`apps/ff9_items.pyw`): a "Key items" section (name → Preview / Give / Remove), dual-write on a
  container (handles vanilla), extra-only on an extra-save. 8 new tests.
- ★ **IN-GAME PROVEN (2026-06-12):** gave Falcon Claw to the VANILLA slot 1/save 1's main block → loaded → it
  shows in the Key Items menu (16 → 17), gil/equipment intact. **The #5 save-item editor is now 100% complete** —
  every data type (gil, items, equipment, key items) on every save kind (Memoria + vanilla), via CLI and GUI.

### Added — battle-tuning Phase 6c-i: the enemy-AI EXPRESSION ASSEMBLER (`eb/exprasm.py`) (0.9.67)
- **`eb/exprasm.py`** — the keystone of Phase-6c new-branch *authoring*: the exact **inverse of the Phase-6a
  disassembler** (`disasm.pretty_expr`). Authoring new enemy-AI logic (a phase-switch condition, a counter
  trigger) means writing the RPN **expression token stream** the engine evaluates; this `assemble()`s that stream
  from the same readable `{ tok tok … }` form the disassembler prints. The load-bearing property is the **round
  trip**: `assemble(pretty_expr(bytes)) == bytes` (byte-exact for canonical bytecode) and
  `pretty_expr(assemble(text)) == text`.
- Each token maps to one encoded token (the inverse of every `pretty_expr` branch): a bare op mnemonic
  (`B_LT`/`B_CURHP`) → its `op_binary` byte; `const(N)` → `B_CONST` (0x7D + 2 LE bytes); `const4(N)` → `B_CONST4`
  (0x7E + 4 LE bytes — `pretty_expr` now prints `const4(N)` distinctly so the round trip is exact); `Source.Type[i]`
  → the `0xC0` variable token (the engine's *minimal* encoding: a 1-byte index, or the `0x20` long-bit + a 2-byte
  LE index when `i > 0xFF`); `B_SYSVAR[i]`/`B_SYSLIST[i]`/`obj(uid=U).f[F]`/`B_MEMBER(i)`/`B_PTR(i)` → their
  operand tokens; `B_EXPR_END` (0x7F) terminates. Provenance-clean (only the open-source op/enum **names**).
- CLI **`battle-ai --asm "{ … }"`** assembles an expression → its bytes + a re-disassembly proof (no scene needed).
- ★ A 3-lens adversarial review (round-trip inversion · engine fidelity vs `EBin.cs` · robustness/API) confirmed
  the engine byte-layout matches `EBin.cs` exactly (var bits, long-index LE, `B_OBJSPECA` uid/field order, const
  widths) and found + fixed: **(HIGH)** the `opXX` fallback was a back-door — a numeric `op7D`/`opC4` assembled to
  a *bare* byte that desynced the stream and mis-executed in-engine; `assemble` now accepts `opXX` only for a
  genuinely-unnamed pure-operator byte (`< 0xC0`, not in the op table) and rejects a named or variable byte with a
  "write it by name / in operand form" message. **(LOW)** the CLI re-disasm dumped a raw `IndexError` traceback on
  a non-re-parsing stream — `assemble()` now **self-verifies** (re-parses its own output, raising `AssembleError`
  unless it consumes exactly every byte), making the round trip a *library-boundary invariant* (this also closes
  the CLI crash and a mid-stream-`B_EXPR_END` edge). **(consistency)** `const`/`const4` now range-check (honoring
  `assemble_token`'s docstring + matching the var/sysvar siblings + the 6b `B_CONST4` cap) instead of silently
  masking a typo. The strongest test walks the **real EF_R007 AI** and asserts `assemble` reproduces the shipping
  game's expression bytes byte-for-byte; + a 256-byte `opXX` sweep. The long-form-small-index and `0x80-0xBF`
  divergences were reviewed and confirmed out-of-scope (the engine's own encoder never emits those). 35 tests
  (`test_exprasm`). **Phase 6c next:** the command assembler + length-changing `add_function` branch insertion + a
  battle linter (this assembler is the prerequisite).

### Added — battle-tuning Phase 6b: same-length enemy-AI constant patches (`[[scene.ai_patch]]`) (0.9.64)
- **`battle/aipatch.py`** — the first AI *authoring* step (read = Phase-6a `battle-ai`). An enemy's AI is the
  per-scene `EVT_BATTLE_*.eb` bytecode; the safest edit is a *literal* one — change a numeric CONSTANT in place
  (an HP threshold a phase-switch compares, the attack index a turn selects, a `Wait` count) **without moving any
  byte**: no `fpos`/entry-table fixup, byte-accurate by construction (the eb-codec identity holds), like
  `scene_data`'s surgical raw16 patch.
- `constant_sites` locates every patchable numeric constant (command immediates + `B_CONST`/`B_CONST4` expression
  literals) with its byte offset + width — a walk that **mirrors the proven `read_code`/`pretty_expr` byte-for-byte**
  so a reported offset is exactly where the constant lives. `battle-ai <scene> --sites` prints them (224 on the
  real EF_R007). `[[scene.ai_patch]]` (in `battle.toml`) cites `at = <offset>`, a required `old`-value guard (a
  stale/wrong offset fails LOUD, never corrupts a byte), and `new` (must fit the same width). Applied to the forked
  eb at build, per-language at the same offset (the bytecode is language-identical).
- Reaches NUMERIC LITERALS only (the "same-length literal patch" tier); structural changes + an expression
  assembler are Phase-6c. Read-the-AI-first is mandatory — you cite the offset the disassembler prints.
- ★ A 3-lens adversarial review (site-walk fidelity vs the decoders · patch safety · build wiring) found and
  fixed: a **3-byte (Int24) immediate** crashed the patcher with `KeyError` (the width map had only 1/2/4 → now a
  generic little-endian width-N pack); a truncated/corrupt eb leaked a raw `IndexError` (now a clean
  `AiPatchError`, mirroring the read path); and `B_CONST4` is **masked to 26 bits** in-engine so a too-large `new`
  would silently change in-game (now per-site capped). The B_CONST signedness path was confirmed benign
  (byte-faithful round-trip). 9 tests (`test_aipatch`) + a real-donor round-trip; *in-game proof is the human step.*

### Fixed — a synthesized fork no longer carries cutscene WARP-directors (#13b), IN-GAME PROVEN (0.9.62)
- A non-`--verbatim` fork's object carry (`content.object.graft_objects`) now SKIPS cutscene **warp-directors** —
  an object whose kept LOOP (tag 1) fires `Field()`. Carrying one renders it as a STACKED, DUPLICATE actor
  (object-carry treated the director as a standing NPC) — the #13 stacked-spawn symptom — and its gated `Field()`
  warps could fire if its phase advanced. Empirically the Dali Weapon Shop's director was carried
  `graft_safety='clean'` with all 13 `Field()` ops in its loop. New `object._loop_warps()`;
  `graft_objects(..., out_skipped=[])` collects the dropped directors' donor ids.
- ★ **IN-GAME PROVEN (2026-06-12):** an A/B of synth Dali-shop forks (4012 = fixed, 4013 = a monkeypatched
  buggy control that keeps the director) — the buggy fork shows **2 shopkeepers** (the real one + the director
  rendered on top), the fixed fork shows **1**. (The warp itself didn't fire — the director's phase was idle at
  the entered beat — so the observable harm is the stacked duplicate, the canonical #13 case.)
- Deliberately NARROW (`Field()` only, checked on the carry_tags-filtered bytes): an `init_only` object whose loop
  was already dropped still renders, and phase-switch-only animated props + the save-Moogle (no LOOP `Field()`) are
  UNAFFECTED — the proven prop/save-point/player-graft carries keep working. `--verbatim` keeps directors whole.
- This is #13's last code piece (after the roster-by-beat analyzer): a synth fork of a story-event field is now a
  clean static diorama instead of a stacked-cutscene mess. +6 tests (`test_object_graft`, incl. an install-gated
  Dali assertion). Remaining #13 tail: the multi-instance self-positioned + per-door spawn sub-bugs (e.g. the
  synth fork still spawns the player behind the shop counter — the donor's cutscene staging spot).

### Added — battle-tuning Phase 6a: the enemy-AI disassembler view (`battle-ai`) (0.9.63)
- **`battle/battleai.py` + CLI `battle-ai <scene>`** — the read-only "see the enemy's AI" step (the foundation of
  Phase 6, per the doc's staging: disassembler → same-length patches → new branches). A battle scene's
  `EVT_BATTLE_*.eb` is the same bytecode container + `EventEngine` interpreter as a field script, so the kit
  already round-trips and decodes it — what was missing to *read* enemy AI is the vocabulary:
  - **`eb/_exprtable.py`** — the `op_binary` expression-operator table (all 128 values, transcribed from the
    open-source `EBin.cs`) + the variable-token decode: a `0xC0+` token → `Source.Type[index]` (so a story-flag
    read shows as `Global.Bit[8512]` — the kit's `GLOB_BOOL` encoding — and an enemy-HP read as `B_CURHP`).
  - **`eb/disasm.pretty_expr`** — names an expression token stream (`op{52}` → `B_CURHP`), mirroring the proven
    `read_expr`'s byte-walk exactly.
  - **`battleai.disassemble_ai`** — walks the eb: entry 0 = Main_Init (spawn/AI binding), entries `1..TypCount` =
    per-enemy-type AI, functions by TAG (Main/Counter/ATB/Dying), each instruction with named commands
    (`SET`/`JMP_IF`/`InitObject`/`BTLCMD`, incl. a control-opcode overlay `OP_NAMES` leaves unnamed) + annotated
    expressions.
- Read-only + offline; provenance-clean (only the open-source opcode/operator NAMES committed; donor bytes read
  live, never committed). Already reads the real EF_R007 Goblin AI cleanly.
- ★ The load-bearing property is **byte-walk parity**: a parity test asserts `_decode_func_pretty` yields the SAME
  instruction offsets as the proven `read_code` across every AI function of a real donor — so the annotated view
  can never mis-align. 10 tests (`test_battleai`), verified by a 3-lens adversarial review (table vs `EBin.cs`,
  byte-walk fidelity, presenter/provenance) which found only a low truncated-eb `IndexError` (guarded — a legible
  `<malformed>` note). *Authoring (Phase 6b: same-length constant patches) is next.*
### Added — save-item editor #5 step 6: KEY/important items (`items-set-keyitem`), IN-GAME PROVEN (0.9.65)
- The last data type: **give / remove a key (important) item by name** in a Memoria save. FF9 has no symbolic
  enum for key items, so names are read **LIVE** from `<install>/StreamingAssets/Text/<lang>/KeyItems.strings`
  (`"$keyNNNN" = "Name"`), cached in-memory, **shipping/committing nothing** — the same provenance-clean live
  pattern as `itemstats`. New `ff9mapkit/keyitems.py` (`resolve`/`name_of`/`available`; 80 key items, ids 0-79).
- **`save_items.set_keyitem_extra(extra, keyitem, *, obtained=True, used=False)`** — edit the extra's
  `40000_Common/rareItemsEx` list (each entry `{id, obtained, used}`; ★ the bools are VALUE strings
  `"True"`/`"False"`, NOT Bool leaves — `bool("False")` would be a bug, so the text is compared). Both flags False
  removes the entry; otherwise add (ascending-id) / update. Same safety (GATE 1 + scoped-change check (only
  `rareItemsEx` moves) + atomic + backup + post-write confirm + dry-run). `read_keyitems` + `ItemReport.keyitems`
  + the inspect/render now show held key items; CLI **`items-set-keyitem <save> <name> [--remove] [--used]`**.
- Scope: key items are EXTRA-only here (the load-authoritative store, Memoria saves). Main-block `rareItems`
  (the 64-byte 2-bit bitfield, for vanilla saves) + a GUI key-item control are follow-ups. 7 new tests; 1200 green.
- ★ **IN-GAME PROVEN (2026-06-12):** gave Falcon Claw to slot 1/save 3 (a Memoria save with 0 key items) → loaded
  → it shows in the Key Items menu (gil/items untouched). **The #5 editor now covers every save data type** — gil,
  regular items, equipment, and key items.

### Added — fork-report ROSTER-BY-BEAT: which carried cast a story-event director spawns at each beat (#13) (0.9.60)
- `fork-report` now prints a **Roster by beat** table for rotating-cast (story-event) fields: for each
  ScenarioCounter beat the field gates on (plus a scenario-zero baseline), the carried NPCs/actors the director
  actually spawns at that beat — so you can pick the right `[startup]` beat OFFLINE instead of deploy-and-warp.
  Built on a small **symbolic walk of Main_Init** (`_spawned_slots`): it evaluates only the ScenarioCounter
  comparisons that drive a conditional jump (decoded by `_sc_cond`/`_eval_cmp`), follows forward jumps incl. the
  unconditional 0x01 (correctly stepping over an if/else's else-branch), and collects the `InitObject` slots
  reached — handling dispatch chains, if/else, and nesting (vs naive range-containment). New `ForkReport.beat_roster`.
- This operationalizes the #13 finding (verbatim + `[startup]` shows a beat-correct rotating roster): the table
  REPRODUCES the in-game observation OFFLINE — on the real Dali Weapon Shop (354) the cast is `DAC`+`DAF*` at
  Dali (2600), gains `DAW` at Iifa/Alexandria (6990/8800), and is wholly different (`HUF`/`HUM`) at Pandemonium
  (11090). Honest about its limits (flag gates assumed present, compound/looping gates run once, a director's
  OWN per-beat model swap not traced — all surfaced in the output caveat). Reviewed by a 2-lens adversarial +
  verify pass (the variation gate now compares (slot, model); backward-jump fall-through pinned by a test).
- +9 tests (`test_forkreport`): the condition decode, the symbolic walk (dispatch chain / if-else / non-SC
  fall-through / backward-jump), and an install-gated Dali rotation assertion.

### Added — battle-tuning Phase 5b: support-ability gem-cost deltas (`[[ability_gem]]`) (0.9.61)
- **`[[ability_gem]]` → `Data/Characters/Abilities/AbilityGems.csv`** (in `battle/characterdelta.py`) — re-cost a
  support ability's gem requirement, the build-economy balance lever (cheaper Auto-Haste = stronger builds). A
  per-SupportAbility **partial delta** (`EnumerateCsvFromLowToHigh`, `ff9abil.cs:409`): only the changed rows are
  emitted, the base supplies the other 63. `ability` resolves a SupportAbility by name (the enum `AutoHaste`, the
  CSV display `Auto-Haste`/`HP+10%`, or a 0-63 id) via a committed name table; `gems` sets `GemsCount`.
- The **`#! IncludeBoosted`** option line + the Boosted column are preserved verbatim (load-bearing: the engine
  parses Boosted only when that option is present). Range-checked offline; the SupportAbility name table is the
  open-source Memoria enum (provenance-clean), gem **values read live, never committed**.
- Wired mod-global into `build`/`validate_field`/`deploy_field`. CLI **`ability-gems`** lists the abilities +
  live costs (the tuning targets; `-f` filter).
- ★ A 3-lens adversarial review (engine source + the live 64-row CSV) verified the name table (64/64 vs the
  enum), the `#! IncludeBoosted`/Boosted handling, the partial-merge + coverage gate, and provenance, and caught
  one real gap: the CSV display name **"Odin's Sword"** (the only possessive) normalized to `odinssword` ≠ the
  enum `OdinSword`→`odinsword`, so copying the catalog-printed name failed to resolve — aliased (now every one of
  the 64 displayed names round-trips). 6 tests + a real-install smoke; *in-game proof is the human step.*

### Added — save-item editor #5 step 4b: main-block EQUIPMENT (vanilla saves fully editable), IN-GAME PROVEN (0.9.59)
- The last deferred piece: a **vanilla (no-extra) save's EQUIPMENT** is now editable, completing the editor.
- ★ **Layout finding (empirical):** the old format stores **9 player structs of 244 bytes**, each with a
  **5-BYTE equip array** `[weapon,head,wrist,armor,accessory]` at `MAIN_EQUIP_OFF=5784 + 244·old_slot` — verified
  byte-stable (all 9 players decoded correctly vs the extra on the autosave, and to valid loadouts on both
  vanilla blocks). The 9 old-slots: 0-4 = Zidane/Vivi/Garnet/Steiner/Freya, 8 = Beatrix; **slots 5/6/7 are SHARED
  by Quina/Eiko/Amarant and their story temp-replacements Cinna/Marcus/Blank** (`SelectOldSaveSlot`) — the
  GUI/inspect shows each slot's current gear so you target the right one.
- **`save_items.set_main_equip(container, block, character, slot, item)`** — set one of a character's 5 equip
  bytes (`character` = CharacterId / name / Cinna·Marcus·Blank → old-slot; `item` = name/id or `empty`/255).
  Same proven safety (validate gate · scoped byte-diff: exactly one byte moves · atomic · backup · position-aware
  confirm · dry-run). Plus `read_main_equipment` + `main_report` now carries the 9 players' equipment.
- **`save_items.set_equip_in_save`** dual-write orchestrator (extra keyed by CharacterId/12, main by old-slot/9 —
  resolved independently); CLI `items-set-equip` on a container dual-writes; `render_equip_dual`. The **GUI** now
  enables the Equipment editor on vanilla slots (was refused).
- A focused adversarial-verify workflow reviewed it (3 doc-staleness findings, all folded in). 18 new tests; 1172
  suite green.
- ★ **IN-GAME PROVEN (2026-06-12):** on the vanilla slot 1/save 1 — Steiner weapon→Excalibur + Ribbon accessory,
  and **Quina (an active-party member at the SHARED old-slot 5) weapon→Gastro Fork showed in-game** (also proving
  the shared slot-5 mapping correctly targets Quina, not Cinna). **The #5 save-item editor is now COMPLETE and
  fully proven** — read+write gil/items/equipment on both the Memoria extra and the encrypted main block (vanilla
  saves), via CLI and GUI. Only key/important items (the 2-bit `rareItems` bitfield) remain deferred.

### Added — save-item editor #5 step 4b cont.: main-block ITEMS + GUI vanilla-save editing, IN-GAME PROVEN (0.9.57)
- Completes editing a **vanilla (no-extra) save** — now its **inventory** is editable too (gil landed in 0.9.56),
  via both the CLI and the GUI.
- **`save_items.set_main_item(container, block, item, count)`** — set an item's count in the main block's 256-pair
  array (count 0 removes → clean `{0,255}` padding; updates in place / adds at the first free slot, reserving the
  last as the padding terminator; clamps 99; `NoItem` rejected). Same safety as `set_main_gil`: validate gate, a
  **scoped byte-diff** that only item-array bytes may move, atomic write, timestamped backup, a **position-aware**
  post-write confirm, dry-run default. Plus `read_main_inventory` (collects all live stacks, tolerating the
  count==0 mid-list gaps FF9 leaves) + `main_report`.
- **`save_items.set_item_in_save`** dual-write orchestrator (main + extra mirror). CLI `items-set-item` on a
  container now dual-writes. `render_item_dual`.
- **GUI (`apps/ff9_items.pyw`)** — refactored to dict targets carrying the container/block; a **vanilla slot is
  now editable** (gil + items via the main block), a Memoria slot dual-writes, and equipment is correctly refused
  on a vanilla slot (main-block equip is the deferred follow-up). `items-inspect` + `inspect()` now decode vanilla
  slots too (were "not yet supported").
- A 3-lens adversarial-verify workflow (crypto/engine · python-safety · integration/GUI) found 11 issues — all
  folded in. The load-bearing one (a **bug**): the dual-write committed the main block before the load-
  authoritative extra, so a failed extra leg would silently show the OLD value in-game → **now the extra (authoritative)
  leg is written FIRST** (a partial failure leaves the visible value correct; documented). Also: reserve the last
  item slot as the padding terminator; a clean ValueError (not IndexError / a wrong-block read) for a bad block
  index; a position-aware post-write confirm; and the stale "extra-only / main mirror pending" docstrings refreshed.
- 18 new tests (synthetic encrypted containers + the GUI `--smoke` vanilla path); suite green.
- ★ **IN-GAME PROVEN (2026-06-12):** on the vanilla slot 1/save 1, edited the inventory via the main block —
  Potion 68→99 (change) + DarkMatter x3 (add, not previously held) — gil + other items + other slots untouched —
  loaded in-game and both showed, inventory intact. **Step 4b is fully done: a vanilla (no-extra) save is editable
  for gil AND items, via CLI + GUI.** The #5 editor is now functionally complete (extra: gil/items/equip; main
  block: gil/items); only main-block equipment + key items remain, both deferred.

### Added — battle-tuning Phase 5: character/growth CSV deltas (`[[character]]` / `[[leveling]]`) (0.9.58)
- **`battle/characterdelta.py`** — the PLAYER side of battle balance (the Phase-3 `actiondelta` twin for the
  enemy/ability side), as `Data/Characters` CSV deltas read live from the install:
  - `[[character]]` → **BaseStats.csv** (`dexterity`/`strength`/`magic`/`will`/`gems` by character name or 0-11
    id) — a **per-id partial delta** (`EnumerateCsvFromLowToHigh`, `ff9level.cs:30`): only the changed characters
    are emitted, the base supplies the other 11.
  - `[[leveling]]` → **Leveling.csv** (`exp`/`bonus_hp`/`bonus_mp` by `level = 1..99`) — the 99-step growth curve.
    The engine reads this **WHOLE-FILE** (`GetCsvWithHighestPriority`, `ff9level.cs:53`) and gates at ≥99 rows, so
    a partial would *wipe* the curve → the emitter reads the base 99 rows live, patches the named levels, and
    re-emits ALL 99 (HP grows `BonusHP·Strength/50`, MP `BonusMP·Magic/100`).
- Range-checked offline against the real C# column types (Dex/Str/Mag/Will = Byte, Gems = UInt32, Exp = UInt32,
  BonusHP/BonusMP = UInt16) so an out-of-range value fails the build, not the game's boot. The `CharacterId`
  name→id table is the open-source Memoria enum (provenance-clean); stat **values are read live, never committed**.
- Wired mod-global into `build` (`_emit_character_data`), offline lint into `validate_field`, both CSVs into
  `deploy_field`'s reversible deploy, and **Leveling into the deploy-time shadow guard** (`deploystack`, whole-file
  like `InitialItems`). CLI **`characters`** lists the live base stats (the tuning targets). `ModLayout` paths.
- ★ A 4-lens adversarial review (engine source + the live CSVs) verified the column layout, the whole-file
  Leveling handling, the range guards, and the merge model, and caught: a **provenance leak** (a test fixture row
  was byte-identical to the real install — de-leaked), the **missing Leveling shadow guard** (added), and a
  single-table `[character]` vs `[[character]]` build/lint disagreement (now normalized). 15 tests + a real-install
  smoke.
- ★ **IN-GAME PROVEN (2026-06-12):** a `[[character]]` boost of Vivi (Dexterity/Strength/Magic/Will → 40/80/90/45)
  seeded into the party (`[party] add = ["vivi"]`) on a New-Game landing field — at a **fresh New Game** her
  status menu read **Speed 40 / Strength 80 / Magic 90 / Spirit 45** vs vanilla 16/12/24/19. So `[[character]]` →
  `BaseStats.csv` lands at the New-Game party build. (Leveling shares the read-base/emit machinery + the
  real-install smoke; its in-game proof is a follow-up.)

### Added — save-item editor #5 step 4b: encrypted MAIN-block gil write + dual-write (edit vanilla saves), IN-GAME PROVEN (0.9.56)
- The editor can now write the **encrypted main AES block** of a `SavedData_ww.dat`, not just the Memoria extra
  file — so a **vanilla save with no Memoria extra is now editable**, and a Memoria save's main block is kept
  consistent with its load-authoritative extra (a dual-write).
- ★ **Layout finding (empirical, this install):** in the OLD save format the main block puts `40000_Common/gil`
  at a **fixed** offset (5235, UInt32 LE) and the 256-pair `{count,id}` item array at 5239 — byte-stable across
  saves at scenario 0→7200 and across Memoria *and* vanilla saves (the earlier "offsets shift" worry was about
  the *modern extra* format). The two no-extra slots turned out to be **vanilla saves** (hence no extra), with
  real mid-game gil/inventories editable via the main block.
- **`save_items.set_main_gil(container, block, gil)`** — decrypt → edit gil → re-encrypt one block (AES-CBC
  round-trips the untouched bytes), guarded by **`validate_main_block`** (refuses unless the 256-pair item array
  parses cleanly at the expected offset — a wrong/foreign layout is rejected, not corrupted), atomic container
  write, timestamped backup, post-write re-read confirm, dry-run default. Plus `read_main_gil`/`read_main_inventory`/
  `decode_main_block` (read a slot's gil/inventory straight from the main block — what a no-extra slot needs).
- **`save_items.set_gil_in_save(container, block, gil, mirror=True)`** — the dual-write orchestrator: writes the
  main block AND mirrors to the extra when present (vanilla → main only). CLI **`items-set-gil`** on a container
  now dual-writes (was extra-only); given an extra-save directly it still writes just that. `render_gil_dual`
  shows both legs; `_resolve_block` factored out and shared with `resolve_extra`.
- 16 new tests (synthetic encrypted containers via the save AES key); 1157 suite green. ★ **IN-GAME PROVEN
  (2026-06-12):** set a vanilla save's (slot 1/save 1, no extra) gil 43,162 → 7,777,777 in the main block — the
  whole container backed up, only block 1's ciphertext changed, other slots untouched — loaded in-game and the
  gil showed 7,777,777 with the inventory intact. The encrypted-write path the extra-only editor couldn't reach.
- Scope: gil first (the safe single-field win). Main-block **items** (the 256-pair array, structure now mapped)
  and the GUI's no-extra-slot editing are the next 4b increment; main-block **equipment** (the old-format
  9-player struct) is the deferred follow-up.

### Fixed — `deploy_campaign` wires New Game via the field-70 retarget, not the legacy field-100 hop (0.9.55)
- `deploy_campaign --apply` now wires New Game by calling `tools/retarget_newgame_warp.py` (byte-patch the shared
  field-70 opening override's `Field()` literal → the chain's entry id: New Game → field 70 → `Field(entry)`)
  instead of the old `newgame_warp.py` field-100 hop, whose injection site (a `RunSoundCode` after the InitRegion
  cluster) doesn't exist on every install — it **silently failed on the live install**, leaving New-Game wiring to
  depend on a manual retarget. `NewGame()` is stock → `fldMapNo` 70, so field 70 IS the New-Game field; a
  self-seeding verbatim chain bakes its party/beat via `[startup]`/`[party]`, so the field-100 party-setup hop isn't
  needed (memory `project-ff9-new-game-entry`). `--stock` is now a deprecated no-op; `revert_campaign.py` chains the
  retarget's revert. Surfaced by running the productionized `--apply` live (the warp step errored, the new guards
  worked). +1 regression-guard test.
- ★ **IN-GAME PROVEN (2026-06-12):** the full productionized path — `deploy_campaign --apply` (collision guard +
  CSV promotion + field-70 retarget) → relaunch → New Game — **boots straight into the Dali chain.** The
  end-to-end campaign New-Game capstone is now reproducible from one command + a relaunch.

### Added — save-item editor #5 step 4c: the Item & Equipment GUI (`apps/ff9_items.pyw`), IN-GAME PROVEN (0.9.54)
- A standalone tkinter app — the item/equip companion to the Story State console — to inspect + EDIT a save's
  gil, inventory and equipment by name, with a click. A **SEPARATE surface** (touches only `save_items`, never
  the story-state core; project-ff9-branch-lanes rule 3), modelled on `ff9_storystate.pyw`'s conventions.
- **Inspect** — pick a `SavedData_ww.dat` (enumerates its populated slots' extra files; the container read needs
  pycryptodome) or a Memoria extra-save directly; the left list shows each slot, the Inspect tab its decoded
  gil/inventory/equipment (`save_items.inspect`). Editable only for slots that have a Memoria extra file (the
  load-authoritative store); a slot with none is shown read-only (the main-block mirror is step 4b).
- **Edit** — three grouped editors (Gil / Item / Equipment), each with **Preview** (dry-run) + **Apply**
  (backup-guarded, atomic, re-read-confirmed via the proven `set_gil`/`set_item`/`set_equip`). Apply pops a
  confirm dialog showing the exact change; the character dropdown is populated from the selected slot; the slot
  dropdown is the five equip slots. After a write, the view refreshes against the just-written save.
- Registered in the launcher (`ff9_studio.pyw`, now 8 tools). A `--smoke` headless self-test exercises the full
  load → gil/item/equip preview+apply → backup path (no display, no real save). ★ Logic also verified against
  the real save's container (5 slots, 3 editable).
- ★ **IN-GAME PROVEN (2026-06-12):** the GUI renders, lists the slots, inspects gil/inventory/equipment, and a
  GUI-made equipment change showed up in-game. Also confirmed crash-safe under misuse: equipping a non-weapon
  (Ore) into the weapon slot via save edit doesn't crash — the engine's equip-load net only checks the item
  *exists* (not slot-appropriateness; that's a menu-only rule), so it loads and renders a fallback model.

### Added — `deploy_campaign` productionized: auto-promote start-state CSVs + a name-collision guard (0.9.53)
- **Name-collision guard** — `tools/deploy_campaign.py` now checks, before install, whether any `EVT_*.eb.bytes`
  or `FBG_*` scene name the chain ships collides (same name) with another live `Memoria.ini` `FolderNames` folder.
  Scene/`.eb` files resolve BY NAME, highest-folder-wins, so a same-named file in a stacked sibling folder silently
  serves the WRONG fork → torn load / black screen (the cross-worktree shadow that black-screened the Dali chain).
  Previewed in the dry-run (EVT names from the manifest), authoritatively checked at `--apply` against the built
  dist (EVT + FBG, ground truth) where it **ABORTS** (override `--allow-name-collision`); the message points at the
  fix, `import-chain --name-prefix <TAG>`. New `deploystack` helpers `check_name_collisions` / `name_collision_warning`
  / `eb_names_at` / `scene_names_at`.
- **Start-state CSV promotion** — a campaign installs into its OWN mod folder (usually NOT the highest), so its
  new-game `InitialItems.csv` (read highest-priority-wins) would be shadowed. When the campaign claims New Game,
  `deploy_campaign` now PROMOTES the entry field's `InitialItems`/`DefaultEquipment`/`ShopItems` CSVs up to the
  highest `FolderNames` folder, reversibly (single-owner, like the warp). Skip with `--no-promote-csv`, retarget with
  `--promote-csv-to <folder>`; gated off for `--no-warp` slices (a World-Hub journey shares the global bag/gear and
  seeds per-journey via scripted `give_item`). `revert_campaign.py` now restores/removes the promoted CSVs too.
- This is the manual lesson from the campaign-scale capstone session, made automatic. The generated
  `revert_campaign.py` is hardened too: it no longer `rmtree`s the live folder when the snapshot is missing,
  tolerates a vanished backup CSV, and is emitted even if CSV promotion fails partway. +13 tests.

### Added — save-item editor #5 step 4a: inventory + equipment WRITES, IN-GAME PROVEN (`items-set-item`/`items-set-equip`) (0.9.52)
- Extends the proven step-3 extra-file write path from gil to **items and equipment**, by name, same safety model.
- **`save_items.set_item(extra, item, count)`** — set an item's inventory stack count (a kit name or 0-254 id).
  `count` 0 REMOVES the stack; a new item inserts in **ascending-id position** (matching how the engine writes
  the bag); count clamps to the in-game cap (99); `NoItem` is rejected (the engine discards it on load anyway).
  The extra's `40000_Common/items` is a variable `[{id,count}]` list of live stacks.
- **`save_items.set_equip(extra, character, slot, item)`** — set one of a character's five equip slots
  (`weapon`/`head`/`wrist`/`armor`/`accessory`, + aliases `body`/`acc`). `character` = a **CharacterId** 0-11,
  the in-save name, a canonical name, or an alias (`dagger`/`salamander`); `item` = a name/id, or
  `empty`/`255`/`None` to unequip. The save's `players[].equip` is a 5-int array keyed by `info/slot_no`
  (CharacterId); the engine resets an unknown id to `NoItem` and recomputes derived defence/affinity on load, so
  only the id is written. Byte-grounded against `JsonParser.cs` (items write/load, equip write/load, player match).
- **`sjbinary.diff_paths(a, b)`** — a generic tree-diff powering the new **scoped-change** check
  (`_assert_scoped`): a variable-length edit (items add/remove) is verified to touch ONLY the allowed subtree
  (the `items` array / one player's `equip`) — the general analog of the gil write's byte-surgical gate.
- Shared `_atomic_write` (temp + `os.replace`, timestamped no-clobber backup) — `set_gil` refactored onto it too.
- CLI **`items-set-item <save> <item> <count>`** / **`items-set-equip <save> <character> <slot> <item>`** (shared
  save-target flags; dry-run unless `--apply`). Reports + renderers per write.
- 32 new tests (66 in `test_save_items` + `test_sjbinary`); 1111 suite green. ★ Build caught + fixed a real bug
  (the CLI passes `character` as a string, so a numeric CharacterId `"6"` failed — `_find_player` now treats
  digit strings as CharacterIds). A 3-lens adversarial-verify workflow (engine-fidelity / python-safety /
  integration) found 6 low-sev issues, all fixed (count-leaf guard, stale docstring, render + scoped-abort +
  post-write-confirm + backup-assertion test coverage).
- ★ **IN-GAME PROVEN (2026-06-12):** applied to slot 1/save 3 — Potion 7→99, +5 Elixir (inserted at its ascending-id
  position), Zidane weapon Dagger→Mage Masher — the main container untouched — loaded in-game and all three showed
  correctly. The editor now writes **gil + items + equipment** to a real save, schema-faithful.

### Added — save-item editor #5 step 3: the first real-save WRITE = gil (`items-set-gil`), IN-GAME PROVEN (0.9.50)
- **`save_items.set_gil(extra_path, gil, *, dry_run=True, backup=True)`** — write `40000_Common/gil` into a
  Memoria EXTRA save file (the **load-authoritative** store — it overrides the encrypted main block on load,
  memory `project-ff9-save-item-layout`). gil is a length-stable Int32 leaf (IntValue, tag 4), so this is the
  smallest possible real-save mutation: the editor's FIRST write, and the falsifiable in-game **proof** that the
  extra overrides the main block (write ONLY the extra — if the in-game gil changes to match, the extra wins).
  Extra-only by design; the main-block mirror + items/equipment are step 4. Never touches `00001_time`.
- **Two safety gates** (it writes a REAL save): (1) refuses to edit any file the SimpleJSON codec can't reproduce
  byte-for-byte (guards an unhandled leaf); (2) asserts the edit is surgical — same length, only the gil's ≤4
  contiguous value bytes move. The write is **atomic** (temp file + `os.replace`) and re-reads to **confirm** the
  new gil; a **timestamped** `.bak.<ts>` backup is taken first (never clobbers a prior one, matching
  `save.apply_story_edit`). **dry-run by default**; a no-op (gil already == requested) writes nothing even on apply.
- **`save_items.resolve_extra(...)`** — target an extra file directly, or resolve one from a `SavedData_ww.dat`
  container + 0-indexed `--slot`/`--save-no` (or `--autosave`; the two are mutually exclusive).
- **CLI `items-set-gil <save> <gil> [--slot S --save-no N | --autosave] [--apply] [--no-backup]`** — dry-run
  preview unless `--apply`. (`render_gil_write` shows the diff + the proof instructions.)
- 14 new tests (37 in `test_save_items`), incl. a CLI-glue test + an install-gated real-save **dry-run** (no
  write). A 3-lens adversarial-verify workflow (engine-fidelity / python-safety / integration) hardened it:
  atomic write, timestamped no-clobber backup, no-op short-circuit, non-Class guard, `--save-no` message fix,
  gil=0 + CLI coverage.
- ★ **IN-GAME PROVEN (2026-06-12):** applied gil `500 → 1,234,567` to the EXTRA file of slot 1/save 3 — the main
  container `SavedData_ww.dat` was byte-untouched — loaded the save and the in-game menu showed **1,234,567**.
  So **the extra overrides the encrypted main block on load = confirmed live** (the whole #5 dual-write thesis).
  ★ And **no relaunch was needed** — the extra is re-read on every save-load, so the edit→load loop is as fast as
  an F6 field reload.

### Added — battle-tuning Phase 4: the `BattlePatch.txt` emitter (enemy/attack/scene by name) (0.9.51)
- **`battle/battlepatch.py`** — author Memoria's reflection-patch `BattlePatch.txt` declaratively, reaching the
  combat data CSV can't and that raw16 `[scene]` can only reach by FORKING the scene. Three `field.toml` blocks
  map 1:1 to the engine's selector model (`DataPatchers.PatchBattles`):
  - `[[battle_patch]]` — **scene-scoped** (`scene = <id|BSC_ name>`): scene flags (`back_attack`, `preemptive`,
    `runaway`, …, → `BTL_SCENE_INFO`) + nested `[[battle_patch.enemy]]` / `.attack` / `.pattern` sub-blocks
    targeting an enemy/attack by `index =` or `name =`. Patches ANY scene **in place** (no fork, no raw16 repack).
  - `[[battle_enemy]]` / `[[battle_attack]]` — **global by-name** (`AnyEnemyByName:` / `AnyAttackByName:`): retune
    EVERY enemy/attack of that name across ALL scenes — the campaign-wide WIN over Hades Workshop ("buff every
    Goblin across the chain").
  - Reaches the **BP-only** levers with no raw16 slot: drop/steal **rate** arrays, `BonusElement`,
    `MaxDamageLimit`/`MaxMpDamageLimit`, `WinCardRate` — and the **enemy ATTACK table** (`AA_DATA`/`BTL_REF`:
    power/element/rate/`status_set`/mp/script), which the kit could not touch before. Plus the full enemy combat
    identity (stats, the 4 element affinities, the 3 status masks, defences, level/category, drop/steal ids).
- **Uniform integer emission**: `.NET Enum.Parse` accepts integer strings for every enum/flags field, so element/
  status/item values resolve through the committed `battlecsv`/`itemstats` name↔bit tables + `items.resolve` —
  **no new SE-derived table is committed** (provenance: the authored toml holds only overrides; the emitted
  `BattlePatch.txt` is build-output, never committed). Narrow engine column types (Byte/UInt16/UInt32) are
  RANGE-CHECKED offline so a value the engine would silently drop fails the lint/build instead.
- **Non-clobbering deploy** (`merge_battle_patch`): the built block is spliced into the live `BattlePatch.txt`
  under per-field `//` sentinel markers (the engine skips `//` lines), so a co-deployed battle's BGM/repoint
  lines + a stacked worktree's lines survive; idempotent + reversible (`deploy_field.py`). `build_mod` merges the
  Phase-4 lines with the per-encounter BGM `Battle:`/`Music:` block into one file.
- CLI **`battle-patch <field.toml>`** previews the emitted lines offline; `battle-patch --fields` lists the
  tunable `[PatchableField]` names by token. Offline lint wired into `validate_field`.
- ★ A 4-lens adversarial review (engine source + the structs) verified the grammar/ordering, every field
  name↔`[PatchableField]`↔token↔range, and the value-encoding sound, and caught three real bugs (fixed): the
  `status_set`/`AddStatusNo` cap was `_U16` but `StatusSetId` defines only 0-38 → an undefined id is a
  `KeyNotFoundException` crash at command-build (capped at 38); a malformed (non-table/non-list) toml block
  tracebacked instead of raising `BattlePatchError`; and the `scene` selector was unvalidated → a
  float/list/over-Int32 value silently emitted a dead `Battle:` line the engine never matches (the whole block
  no-oping). 23 tests (`test_battlepatch.py`).
- ★ **IN-GAME PROVEN (2026-06-12):** a `[[battle_patch.attack]]` on the forked EF_R007 Goblin (scene 30055,
  `FF9CustomMap-bt`) patched the enemy's **normal attack** by index — `power = 30` (now lethal) + `status_set = 16`
  — and both landed: the attack inflicted status-set 16, whose `StatusSets.csv` bundle (`AutoLife`, `Vanish`,
  `Regen`, `Haste`, `Protect`, …) showed up exactly as authored (hit party members revived at 1 HP from AutoLife
  and went invisible from Vanish). So the **enemy `AA_DATA` attack lever** (untouchable by the kit before) works
  by name via BattlePatch. (Lesson for authors: `status_set` is a `StatusSetId` row — 16 = the Dispel bundle,
  Poison = 20; pick the row you mean.)
- ★ **FULLY PROVEN (2026-06-12):** a follow-up confirmed every Phase-4 channel in one fight — `AnyEnemyByName:
  Goblin` (the Goblin started **Poisoned** via `initial_status`; since "Goblin" is a real FF9 enemy, that one
  block also buffs real Goblin battles — the campaign-wide win over Hades Workshop), `AnyAttackByName: Goblin
  Punch` (neutered to **power 1**), the `back_attack` **scene flag** (party started reversed), and a guaranteed
  `drop_rates` **Elixir**. Every selector + the BP-only rate arrays + scene flags are now in-game proven.

### Fixed — `deploy_field` DictionaryPatch revert is now surgical (was clobbering co-deployed registrations)
- `deploy_field`'s generated revert restored the **whole** pre-deploy `DictionaryPatch.txt` snapshot, so when a
  field and a battle scene share one mod folder (the battle-tuning loop: `deploy_battle` registers
  `BattleScene <id>` into `FF9CustomMap-bt`, then `deploy_field` deploys the trigger field there), the field
  deploy's pre-revert wiped the `BattleScene` line → the battle **black-screened** on entry. The revert now drops
  only the field's own `FieldScene <id>` line from the *current* live file and restores that id's prior line from
  the backup, preserving every co-deployed line. (Same wholesale-snapshot hazard the World Hub note flagged.)

### Added — World Hub: a playable journey selector (choice `warp` action + `[player] model=`), IN-GAME PROVEN (0.9.48)
- The **World Hub** is a playable field that lets the player pick which **journey** (a complete arc = one or
  more chained campaign slices) to play, then warps them in — NOT a worldmap (no engine fork), just a field +
  a dialogue-choice menu + warps. overworld's lane (memory `project-ff9-world-hub`). Reuses the existing
  `[[npc]]`+`[[choice]]` pipeline + two small general additions:
  - **The choice `warp` action** (`content/event.warp` + `choice.option_body`): a `[[choice.options]]` row can
    `warp = <field id>` (+ optional `set_scenario = N`). Grounded finding: a `Field` op transitions directly
    from a **tag-3 talk handler** (14+ shipping fields do — the Dali innkeeper, the airship, Gargan Roo),
    unlike a bare `Field` in Main_Init. The warp = `RunSoundCode(265,65535)` + `Field`; `warp` is last in the
    option body (it transitions away). Byte-identical without it.
  - **`[player] model=`** (`npc.set_player_model` + build wiring): re-skin a synthesized field's player avatar
    to any model — the hub's stock Moogle (**220** `GEO_NPC_F0_MOG`, the save moogle), keeping
    `DefinePlayerCharacter`. The field-side twin of `--swap-player`; free-roam-only.
- `examples/world_hub/` — a self-contained 3-field scaffold (hub 4500 + journeys 4501/4502). `validate()` flags
  a bad `warp`/`set_scenario`. 9 tests (`test_world_hub`).
- ★ **IN-GAME PROVEN (2026-06-12):** F6→Warp 4500 — walk as the moogle, talk → the journey menu shows, pick →
  warp into the destination (custom arrival dialogue), "Stay here" closes. Playtest fixes: stock moogle = 220
  (not 199, a bat-winged variant); the text block must avoid **1073** (shadowed by the higher `FF9CustomMap`
  folder). ★ Deploy gotcha (CLAUDE.md §3): `deploy_field`'s wholesale-snapshot revert RE-CLOBBERS a multi-field
  text block back to the first-deployed value — verify the DictionaryPatch textids, or deploy as a campaign.
- **Deferred follow-up now UNBLOCKED:** New-Game→hub uses master's new `tools/retarget_newgame_warp.py 4500`
  (point the field-70 override at the hub). The `[[journey]]` sugar + generator ("hardcoded MVP → generator")
  remains the next step.

### Added — campaign-scale New-Game capstone: boot directly into a forked verbatim CHAIN (0.9.47)
- **`tools/retarget_newgame_warp.py <id>`** — point the field-70 New-Game override at any custom field id (the
  chain's entry), byte-patching its `Field()` literal in place via `content.verbatim.remap_fields`. Composes with
  `skip_opening_fmv.py`. So New Game → a forked `import-chain --verbatim` slice that runs its real story.
- **`import-chain --name-prefix <TAG>`** — namespace every member's deployed FBG/EVT name (e.g. `DC_DL_INN`) so two
  campaigns/worktrees that fork the SAME source field don't collide on the by-name, highest-`FolderNames`-folder-wins
  scene/`.eb` resolution (a shadow that silently serves the WRONG fork → black screen). Byte-identical when unused.
  `member_name`/`assign_ids`/`write_campaign` gain a `name_prefix`; CLI `--name-prefix`. (75 campaign tests pass.)
- ★ IN-GAME PROVEN (Dali): New Game → wake up in the Dali inn → the slice plays its REAL logic (party splits to
  explore town — faithful) → Garnet rejoins at scenario 2640. A forked chain advancing real story state from a fresh
  game. Lessons: seed `[startup]` to the donor's OWN beat (Dali = 2600, not a notch past it); deploy the chain to
  `-sf` but promote the entry's start-state CSVs UP to the highest folder. See memory `project-ff9-new-game-entry`.

### Added — starting-state capstone: a New Game that boots into a custom field with the right beat/party/bag/gear (0.9.43)
- `examples/capstone/` — a self-contained entry `field.toml` that composes all FOUR new-game starting-state channels
  on ONE field: `[startup]` (ScenarioCounter + a story bit) + `[party]` (add Steiner/Freya) → the field `.eb`
  (prepended to Main_Init at synthesis); `[start_inventory]` → `Data/Items/InitialItems.csv` + `[[equipment]]` →
  `Data/Characters/DefaultEquipment.csv` (emitted at the mod-write stage). `build`/`deploy_field` fire all four
  automatically; the CSVs are read **only at a true New Game**. ★ IN-GAME PROVEN end-to-end — New Game → field 4003
  as **Zidane/Steiner/Freya**, Steiner wearing his Excalibur+Genji delta, the custom bag, at ScenarioCounter 2600.
- The entry is the engine-independent field-70 override (`Field(4003)`, FMV-skipped) — no DLL.
- ★ Deploy to **id 4003 in the highest mod folder** (`--id 4003 --mod-folder FF9CustomMap`): the override warps
  `Field(4003)` and `InitialItems.csv` is highest-priority-wins (a lower folder's bag would shadow it silently).
- `tests/test_capstone.py` (5 tests): the four-channel emission + two design invariants — `[party]` adds the others,
  not Zidane (the new-game base is Zidane-slot-0, and added members join wearing their `[[equipment]]` gear); the
  `[startup]` flag stays in the custom safe band.
- No kit code changed — the four channels already existed; this is the **composition + the proof** (story_flags'
  composition lane). Engine facts verified by a 3-lens adversarial review against Memoria source.

### Added — deploy-time shadow guard for the highest-wins `InitialItems.csv` (0.9.43)
- A cross-branch handoff (story_flags' CSV-shadow lane): `deploystack` warned on a `.mes` text-block shadow but
  not on an `InitialItems.csv` shadow. The starting bag is read **highest-priority-wins** (a whole-file win, not
  a per-id merge like `ShopItems`/`DefaultEquipment`), so deploying it into a folder that a **higher**-priority
  `FolderNames` folder also ships **silently drops it** — no error, the wrong bag loads.
- New `deploystack.check_csv_shadow` (mirrors `check_text_block_shadow`): given the mod stack, it flags a
  highest-wins CSV that a higher folder shadows, with a concrete fix (deploy to the highest folder / remove the
  higher copy). `HIGHEST_WINS_CSVS` lists the one file that needs it (`InitialItems.csv`); the merged CSVs don't.
  `tools/deploy_field.py` runs it for each highest-wins CSV it actually shipped, after the text-shadow guard
  (and never breaks a deploy on an odd `Memoria.ini`). 5 tests. kit 0.9.43.

### Added — `[[shop]]` — author a custom shop: inventory + opener (0.9.43)
- A new `[[shop]]` block defines a shop the player can buy from — its **inventory** plus an **opener** — entirely
  on stock Memoria (no DLL). The author-side complement to the `fork-report` Items/Treasure axis.
- **Inventory** → a `StreamingAssets/Data/Items/ShopItems.csv` delta (`content/shop.py`
  `render_shop_items`/`write_shop_items`), emitted once at the mod-write stage (`build._emit_shops`, alongside
  the new-game CSVs). The engine **merges** shops by id over the base (which supplies shops 0-31), so the delta
  lists only the custom shops; ids are `>= 32` (a `< 32` clash overrides a vanilla shop — warned) and `<= 255`
  (the `Menu` sub-id byte). Item names/ids resolved via the kit's item table; duplicates within a shop collapse;
  `NoItem` (255) dropped. Shops collect from **every** built field (not entry-restricted — they merge by id);
  a duplicate id across the mod is warned (last-wins).
- **Opener** → `Menu(2, id)` (`OpenShopMenu`; the `Menu(4, 0)` save-point family). Two shapes:
  - **`[[npc]] opens_shop = N`** — talking to a shopkeeper NPC opens shop `N` (a vanilla 0-31 shop too); its
    `dialogue` is the greeting shown first. Reuses `content/npc.py`'s `speak_body` slot (`shop_speak_body`).
  - **`[[shop]] zone = [...]`** — a standalone press-to-interact region opens the shop (the save-point region
    shape: `DisableMove; Menu(2, id); EnableMove`), `bubble` toggles the "!" prompt. `shop_region`/`inject_shop_regions`.
- `validate()` checks the shop id type/range, a non-empty resolvable `sells`, the zone shape, and `opens_shop`
  range. `_emit_shops` warns on a vanilla-id override, a duplicate id, and an `opens_shop` pointing at an
  undefined custom shop. `ModLayout.shop_items_csv` is the new mod path.
- Byte-identical when no `[[shop]]` is present (no region injected, no CSV written — the base shop file is not
  clobbered). New module `content/shop.py`; touches `build.py` (inject + emit + validate) + `config.py`. 25 tests
  (`tests/test_shop.py`); clear of story_flags' compose lane + overworld's forkreport lane. kit 0.9.43.
- ★ A 3-lens adversarial-review workflow (engine-fidelity / Python-correctness / integration-at-scale) caught
  defects the first pass missed, all fixed: **(blocker)** `tools/deploy_field.py` didn't ship the new
  `ShopItems.csv` (the same selective-copy gap #3 had) — added to its reversible CSV-deploy loop, so the
  edit→deploy→F6 loop actually carries shop stock; **(blocker)** an author `comment` was emitted verbatim as CSV
  column 0, so a `;` corrupted the row (mis-parsed the Id) and a leading `#` made the engine skip the whole line
  (the shop silently never loaded) — `shop.safe_comment` neutralizes `;`/newline/leading-`#` (the label is
  cosmetic); **(bug)** an NPC with both a `[[choice]]` and `opens_shop` silently dropped the shop (the talk-body
  `elif`) — now a `validate()` error; **(bug)** a `sells` that resolves entirely to `NoItem` passed validate then
  built an empty shop — now caught post-resolution; **(smell)** `_emit_shops` made dup-id and vanilla-override
  mutually exclusive (`if/elif`) and could crash on a malformed id (build skips `validate`) — both now independent,
  and a bad id is skipped-with-warning not a crash; **(smell)** a verbatim fork silently dropped a synthesized
  shop opener — now warned (the inventory CSV still ships). The cross-worktree same-id merge collision is noted
  in FORMAT.md.
- ★ **IN-GAME PROVEN (2026-06-12):** a test field (slot 4003) with both openers — a shopkeeper NPC (`opens_shop`)
  and a standalone `zone` counter — opens shop 40 / shop 41 with their authored inventories, and a real purchase
  (a Mage Masher) deducted gil + added the item. The deploy shipped `ShopItems.csv` (the gap fix confirmed).

### Added — `fork-report --explain`: decode a field's NPC interactions into readable English (0.9.44)
- `fork-report <field> --explain` traces every carried NPC's **tag-3 talk routine** into plain steps —
  real `.mes` dialogue + items/gil/menus + the funcs it `RunScript`s — and **inlines** those funcs (the
  Main_Init shared logic `uid 0`, the player sequences `uid 250`/a player entry, a sibling object) so a
  multi-NPC sidequest reads as one quest. It also shows **why** a render-only NPC is render-only: you SEE
  that its talk routine *is* the field's own quest logic (shared/player/economy), not a graftable gesture
  → "fork with `--verbatim` to keep it interactive." Validated on the Daguerreo 2F (field 2803) positive
  control — the debate, the librarian's book quest, the old man's **Excalibur** trade, all legible.
- `forkreport.explain_eb` is **pure** (`.eb`-only structure; a parsed `.mes` enriches the windows with real
  text, else `<line N>` placeholders) → offline-testable; `forkreport.explain` is the id→bytes loader over
  it; `format_explain` renders the transcript (ASCII chrome). Read-only — reuses the disassembler + the
  item-pool decode + `dialogue.parse_mes`; no carry/graft logic of its own (analysis lane). 7 tests.

### Closed (proven infeasible) — #14 talk-handler graft closure
- The carry-fidelity gap "graft a render-only NPC's talk routine into a non-verbatim fork" is **infeasible**.
  A **verified census of all 675 forkable fields under maximal grafting** (`graft_player_funcs` + `carry_text`
  + `graft_seq_helpers` + `graft_savepoint`, with the self-dependency fixpoint modelled) found **55 NPCs across
  36 fields that render faithfully but lose their tag-3 talk handler, and 0 of them are blocked only by a
  graftable gesture**: every one depends on the field's own logic — Main_Init shared dialogue branches (40),
  exotic non-gesture player sequences (15), uncarried co-actors (4), an unsafe background script (1), a party
  op (1). (A further **39 objects in 20 fields are refused outright** — their tag-1 LOOP itself is un-graftable,
  an even harder case.) The census agrees with `fork-report`'s interaction axis (field 2803 = 3 render-only).
  In FF9 an NPC's *interactive* talk handler **is** the field's transaction logic (dialogue + rewards + menus +
  walkmesh-triangle toggles the engine even hardcodes per-field), inseparable from its text/economy/geometry.
  `--verbatim` already carries all of it byte-for-byte, so the standing answer for "keep these NPCs interactive"
  is `--verbatim`. `--explain` is the shipped takeaway: read the quest, decide per-field. (Memory
  `project-ff9-fork-fidelity-worklist`.)

### Fixed — `import <id>` now means the FIELD ID, not a `map<NNN>` folder substring (0.9.42)
- `import <field>` / `import-chain` resolved a token by **FBG-folder substring**, while `fork-report` /
  `list-fields` / `find-rooms` resolve a digit as a **field id** — so they targeted *different* fields for the
  same number. `import 100` forked the Dali field whose folder contains `map100`; `fork-report 100` analyzes
  field id 100 (Alexandria). Field ids and the folder `map<NNN>` numbers are **unrelated schemes** (0 of 676
  coincide), so a numeric token diverged for **every** field — 79 silently forked the wrong field, 38 errored
  ambiguously, 559 just failed.
- Fix: `extract.resolve_field` is now **digit-first** — a pure-digit token resolves via `ID_TO_FBG[int]` (parity
  with `fork-report`); non-digit tokens keep the FBG/mapid-substring behavior (so `map100` / `vgdl_map100` still
  match a folder by its map number). This transitively fixes an **internal** mismatch too: `import 100 --verbatim`
  used to ship the Dali field's `.eb` (folder-keyed) with Alexandria's `.mes` (the dialogue path is already
  digit-first) — now both halves are the same field. Surfaced + grounded by a 2-agent workflow (full caller audit:
  the only digit token entering `resolve_field` is the user's `import` arg; campaign/chain seeds were already
  digit-first; issue #2 "multi-id folders → wrong event" confirmed non-existent — the table is strictly 1:1).
  4 tests (3 offline + an install-gated consistency check). One minor remainder noted: `import` still doesn't
  match bare event-name tokens (`EVT_…`) the way `fork-report` does — a possible future polish. kit 0.9.42.

### Added — `--swap-player --neutralize-gestures`: stand cleanly through a cutscene (0.9.41)
- `import <field> --swap-player <char> --neutralize-gestures` (also on `import-chain`) makes a swapped
  character STAND/idle cleanly through a cutscene field instead of T-posing on the donor rig's scripted
  gestures. On every swap-target player entry it rewrites each `RunAnimation` (0x40) clip — and any LOOP
  movement re-set (`SetStandAnimation`/…) — to the swapped rig's OWN idle clip, leaving `WaitAnimation`/
  `Wait`/`SetAnimationFlags` intact so timing is preserved. (The character won't *emote* — for story fidelity
  use a verbatim fork at the right beat. Requires `--swap-player`.)
- **Engine-grounded** (a workflow read Memoria's `DoEventCode`/`ProcessAnime`/`AnimationFactory`): RunAnimation
  is NAME-keyed via one global clip dict, so a foreign donor gesture clip loads a foreign-skeleton clip = the
  glitch; the swapped rig's idle is already loaded (by `--swap-player`'s SetStandAnimation), so substituting it
  gives a real frame count and the paired `WaitAnimation` completes (no hang). NOP-ing was rejected (it orphans
  the `WaitAnimation`). 0xBD (RunAnimationEx) is left untouched (never targets the player in 676 fields; its clip
  arg sits behind an object selector). `playerswap.neutralize_gestures` (reuses the proven `_put_arg` patch);
  `apply_player_swap(neutralize=)`; `write_campaign(neutralize_gestures=)`.
- **A 2-lens adversarial review caught a blocker** (both lenses): `apply_player_swap` ran swap then neutralize
  as two passes, each re-deriving `swap_targets()` — but `swap_player` mutates the SetModel id those target on,
  so on Zidane-present multi-PC fields (87/668 = 13%) the second pass DRIFTED to a co-actor, neutralizing the
  wrong entry AND corrupting a bystander. Fixed by resolving the target set ONCE on the original bytes and
  reusing it (the `entry=` override now accepts a list), plus a defensive model-match guard in
  `neutralize_gestures` (only rewrite an entry actually swapped to `char`). Field 500 (Cargo Ship) regression
  test. The review also fixed a false "will glitch" WARN in the chain summary (now reports NEUTRALIZED). 6 tests
  (3 offline + a field-500 + an install-gated). kit 0.9.41.

### Added — `list-fields --players` / `--non-zidane`: who you play as in each field (0.9.39)
- `ff9mapkit list-fields --players` enriches the field list with **who you control** in each field, and
  `--non-zidane` (implies `--players`) narrows to fields where you play as **someone other than Zidane** —
  the verbatim-fork donors — so they're discoverable without forking each one. e.g. `list-fields alxt
  --players` shows field 100 = `Vivi *`, and the live `--non-zidane` sweep finds **89 of 675** — split in the
  footer into **53 playable-cast donors** (Steiner 19, Garnet 18, Vivi 10, Eiko 4, Freya/Amarant 1) and 36
  cutscene-driver `GEO_SUB` "players" (so you can tell a real swap donor from a scripted actor).
- **Id-centric** (a player is a property of the `.eb`), so an alternate event script on a shared background
  is its **own** row — revealing the non-Zidane variants folder-centric listing hides (the Steiner `_b`
  scripts 2050–2053 surface next to their Zidane `_a` twins on the same map). The `non_zidane` flag uses the
  in-game-proven, stricter definition (non-Zidane only when **no** Zidane is among the PCs), so it excludes
  Zidane-present multi-PC escape scenes where you actually control Zidane — the honest "you really play as
  someone else" set (which is why 91 < the census's looser 178).
- New `forkreport.field_players` (sweeps `ID_TO_FBG`, reuses `analyze_eb`'s player resolution — one
  `EventBundle`, eb-only) + `player_label` + the `FieldPlayer` dataclass (with a `playable` flag); the CLI
  gained the two flags (`_list_fields_with_players`). Plain `list-fields` (no flags) is unchanged + fast. A
  full no-pattern sweep is ~30s (a pattern narrows it). Read-only; `forkreport.py`/`cli.py` only — clear of
  the build + graft lanes.
- A 2-lens adversarial review caught a real classification bug (both lenses): **`eventscan.ZIDANE_MODELS` was
  missing the ZDD disguise (532) + the ZDN LOD forms (203/432/668-670)**, so Zidane fields leaked into the
  non-Zidane lists (field 401 literally listed as `Zidane(ZDD) *`). Fixed at the root (`ZIDANE_MODELS` now
  covers every `GEO_MAIN_*_ZDN`/`_ZDD` form — which also corrects `find-rooms` + the fork-report Player axis);
  the count drops 91→89. Also hardened `player_label` (keep the non-Zidane flag when the binder name is blank)
  and surfaced the playable-vs-cutscene-driver split. 7 tests (4 pure + 3 install-gated). kit 0.9.39.

### Added — `[start_inventory]` / `[[equipment]]`: new-game starting bag & default gear (0.9.40)
Author what the player **starts a New Game with** — the starting inventory and each character's default
equipment — as **engine-independent CSV deltas** (stock Memoria). This is the item/equip half of the
New-Game-into-a-fork capstone; it composes with the scenario/party half (`[startup]`/`[party]`) and the
seamless New-Game entry (`nop_cinematics`).

```toml
[start_inventory]                              # the FULL starting bag (REPLACES the base; highest-priority-wins)
items = [["Potion", 20], ["Phoenix Down", 5], ["Tent", 3]]

[[equipment]]                                  # a character's starting loadout (partial: only the chars you list)
character = "steiner"
weapon = "Excalibur"
armor  = "Genji Armor"                         # omitted slots (head/wrist/accessory) start empty
```

- `content/inventory.py` renders the FULL `Data/Items/InitialItems.csv` (the engine reads it
  **highest-priority-wins**, so it replaces the base bag; counts clamp to 99, dup ids sum) and
  `content/equipment.py` renders a PARTIAL `Data/Characters/DefaultEquipment.csv` (the engine **merges** it
  low→high over the base's 15 sets, so only the named characters change; each row is a complete loadout).
  Character name→`EquipmentSetId` is a names/ids-only table (provenance-clean, like `_itemdb`).
- Emitted at the **mod-write stage** (`build_mod`, alongside DictionaryPatch/BattlePatch via `ModLayout`),
  not into any `.eb` — these are mod-global files. They live on the **entry field's** `field.toml` only; the
  build **warns** if a block lands on a non-entry field (precise for a campaign via the entry member) and
  surfaces the `InitialItems` highest-wins/shadow caveat. New-game-only scope (read once at new-game init).
- `validate()` resolves every item + character name. New `ModLayout.initial_items_csv` / `default_equipment_csv`.
- **Provenance:** the writers are deterministic from the author's `field.toml` + the committed name tables —
  no game stat data is read or committed. Adversarially reviewed (3 lenses: engine-format / Python / provenance)
  — the partial `DefaultEquipment.csv` was confirmed to merge with the base (no "must define 15 sets" boot
  crash). 15 tests (`test_startstate.py` pure renderers + `test_build.py` emit/validate/lint).
- The dev loop ships them: `deploy_campaign.py` already copied the whole mod (wholesale); `deploy_field.py` now
  also deploys the two CSVs **reversibly** (it previously copied only the field's `.eb`/scene/`.mes`), so a
  single-field test reflects them. Test: deploy → **relaunch** (the bag is read at New-Game init, not via F6
  reload) → **New Game** → check the items/equipment menu (the bag/gear is set before you warp to the field).

### Added — `remove_item`: the symmetric take-item reward lever (0.9.36)
`[[event]]` and `[[choice]]` rewards could `give_item` but not take one back. New `remove_item = [item, count]`
(id or name) emits `RemoveItem` (`0x49`) — pair it with `give_item` for a **trade**, or use it alone to
**consume a quest item**. (Giving equipment by name and the "Received X" box already worked for any item,
incl. weapons/armor — this closes the one missing half.)

```toml
[[event]]                       # a trade: take a Dagger, give a Potion
zone = [[300,-400],[700,-400],[700,-800],[300,-800]]
remove_item = ["Dagger", 1]
give_item   = ["Potion", 1]
message     = "Traded!"
```

- New `opcodes.remove_item` (0x49) + `event.take_item` (name-resolved, like `give_item`); wired symmetrically
  into the event + choice-option builders and `validate()` (a sole `remove_item` is a valid action; an unknown
  name is caught). The engine clamps removal to what's held, so over-removing is safe.
- 4 tests across `test_content` / `test_choice` / `test_build` (a trade event with both ops, a trade choice
  option, a remove-only event validates + builds with `0x49`, and a bad name is rejected).

### Added — `find-rooms`: sweep all fields for the best swap/demo test rooms
- A new `ff9mapkit find-rooms` subcommand scans every forkable field and ranks the best **swap/demo test
  rooms** — a place to walk as a `--swap-player` character or stage a visual test where the model's detail is
  visible. The proven anchor field 1200 `ac_rst_x` ranks #1; the top results match the hand-verified clean
  rooms (1911 Treno house, 310 Ice Cavern cafe, 3055 BMV weapon shop, …).
- A "good room" is the AND of: single-PC + swap-clean + a PLAYABLE controller + a STATIC roster + a **close
  3/4 single-screen camera**. The camera test is the subtle part: **FOV alone is NOT a detail proxy** — FF9's
  projection is orthographic-like (k≈0.93, the camera-math invariant), so a sub-10° "FOV" is a far *telephoto*
  (model is a speck), not a close shot. So the filter ANDs a bounded FOV (10–45°) **with** a 3/4 pitch band
  (6–48°) **with** the camera's visible `range_height` (≤420; the key signal, now exposed from
  `field_camera_info`) **with** a `_CS_` cutscene-name guard. Scrolling is a rank demerit, not a disqualifier.
- Two-phase for speed (~45s over ~675 fields): a cheap `.eb`-only prefilter (one `EventBundle`, no per-field
  scene load) keeps single-PC + swap-clean + static-roster + playable fields, then the expensive per-field
  camera read runs ONLY on those ~75 survivors. `--limit` / `--max-fov`; `find_rooms(ids=…)` scopes the sweep.
- New in `forkreport.py`: `find_rooms` / `room_score` / `RoomSweep` / `format_room_table` / `_is_real_fbg` +
  the `ROOM_*` calibration constants. `extract.field_camera_info` now returns `range_w`/`range_h`;
  `ForkReport` gains `cam_range_h`. The `_camera_line` Camera axis gained a `distant` label for sub-10° FOV
  (a telephoto, not "close" — corrects the just-shipped axis). Grounded in a 676-field calibration sweep and
  hardened by a 3-lens adversarial review (caught the missing low-pitch bound, the loose max-pitch, the
  vehicle-player donor, and story-event leakage — all fixed). Read-only; `forkreport.py`/`extract.py`/`cli.py`
  only. 12 tests (8 pure + 2 install-gated integration). kit 0.9.37.

### Added — `fork-report` Camera axis: the lens a fork plays through (close / medium / wide)
- A new **`Camera`** line previews how the field is framed: a **`close` / `medium` / `wide`** feel bucketed by
  horizontal FOV, plus the raw `pitch`/`FOV`, and notes when the field is `scrolling` or has multiple cameras.
  E.g. field 1200 `ac_rst_x` = `close (FOV 29.5 deg, pitch 28.8 deg); 2 cameras`, the Hangar 1357 =
  `wide (FOV 61.3 deg, pitch 0 deg)` (the "super far away" view), Vivi's street 100 =
  `close (FOV 17.2 deg, pitch 38.5 deg); scrolling` (a tight lens that pans).
- Pairs with the Player swap-friendliness tag: **`swap-clean` + `close`** = a good `--swap-player` / demo test
  room (the detail is actually visible), vs a `wide` establishing shot where models are tiny.
- The camera lives in the scene `.bgs` (not the `.eb`), so it needs the install: a new read-only
  `extract.field_camera_info` (pitch/FOV/scrolling/count — no walkmesh/atlas extraction) populates the report in
  `forkreport.analyze()`. The pure `.eb`-only `analyze_eb` is untouched (no camera → the line is omitted), so the
  fixture reports stay byte-identical. Reuses the existing `cam.pitch_deg` / `cam.decompose` (FOV) math; no new
  camera code. 4 tests (`tests/test_forkreport.py`, incl. an install-gated render). kit 0.9.34.

### Added — `fork-report` Player axis: swap-friendliness tag (is this a good `--swap-player` target?)
- The Player line now ends with a swap-friendliness tag: **`swap-clean`** (a free-roam field — `--swap-player`
  works cleanly) or **`swap: N gesture(s) glitch`** (a cutscene field whose player plays N scripted gestures
  that would glitch on a swapped rig, since only movement clips are swapped). It's the *before-you-fork* preview
  of the existing swap-time `WARN`, useful for browsing/choosing a swap or demo target (e.g. field 1200
  `ac_rst_x` = `swap-clean`, a close 3/4 camera; the Vivi field 100 = `swap: 15 gesture(s) glitch`). Reuses
  `playerswap.scripted_gesture_ops` (the same controlled-leader-targeted gesture count the swap + CLI warn use)
  — `.eb`-only, no new scanner. 1 test (`tests/test_forkreport.py`). kit 0.9.33.

### Added — item stat/effect catalog: the Info Hub now shows what an item DOES (0.9.35)
`ff9mapkit items` and the Info Hub item detail were names-only; they now surface **weapon power + element**,
**armor defence**, **equip stat bonuses + elemental affinity**, the **consumable use-effect**, **price**,
**type/slot**, **who can equip it**, and the **abilities it teaches**.

```
$ ff9mapkit items -f excalibur
   28  Excalibur         weapon - Atk 77 Holy, 19000 gil
   30  ExcaliburII       weapon - Atk 108 Holy, 39000 gil
```

- New `itemstats.py` JOINS the five FF9 item-data CSVs (`Items` + `Weapons`/`Armors`/`Stats`/`ItemEffects`,
  keyed by the catalog's FKs) into one `ItemStat` per id, with `summary()` (one-line) + `facts()` (the detail
  pane). Element/weapon-category/type bitmasks decode to names (`Fire`/`Holy`, `short-range/throw`, …).
- **Provenance:** item STATS are game DATA, so — unlike the committed names table `_itemdb.py` — they are
  **never committed**. `itemstats` reads them **live from YOUR install** (`<install>/StreamingAssets/Data/Items/
  *.csv` — Memoria's editable item tables) and caches in-memory; the repo/wheel ship nothing. Column layout is
  read from each CSV's `#`-legend (not hard-coded indices), so it survives Memoria's option-driven column
  toggles. If the install isn't reachable, every accessor returns `None`/`[]` and the Info Hub degrades to
  id+name (it still works offline). See docs/PROVENANCE.md.
- Wired into `infohub.py` (browse summary + detail facts) and the `items` CLI; both degrade gracefully.
- Consumable use-effects decode the `BattleStatus` mask (a cure/revive item like Phoenix Down has Power 0 and
  acts entirely via the status set), so it shows `effect status Death` rather than a misleading `use pow 0`;
  an all-zero effect row (a stat accessory with a dummy EffectId) shows no use-effect line at all.
- 11 tests (`tests/test_itemstats.py`): pure decoders/parser/formatters + graceful-degradation run offline;
  the real-value join (Dagger Atk 12, Excalibur Atk 77 Holy, Iron Helm M.Def 7, Potion/Phoenix-Down effects) is
  install-gated. Provenance + engine-fidelity + Python were adversarially reviewed (3 lenses). This is the
  read-only foundation the shop/reward/save-editor item pillars build on.

### Added — seamless New-Game entry: `eb.edit.nop_cinematics` + `tools/skip_opening_fmv.py` (0.9.38)
A spin-off from verifying how a New Game reaches a custom field (memory `project-ff9-new-game-entry`): the whole
path is **engine-independent** (the only custom DLL is the F6 menu; `NewGame()` is stock `fldMapNo = 70`, and a
mod **overrides field 70** `EVT_ALEX1_TS_OPENING` to `Field(4003)` after its opening movie). This adds the lever
to make that entry **seamless**, all stock:
- **`eb.edit.nop_cinematics(data, *, entry_index=0, func_tag=0, before_op=0x2B)`** — NOPs every `Cinematic`
  (`0x28`, FMV-playback) op in a function up to the first `Field()` warp, **length-preserving** (in-place `0x00`
  NOPs = engine-confirmed "do nothing", `DoEventCode` case `NOP`; no offsets shift, no jumps to fix). Returns
  `(new_data, n_nopped)`; byte-identical when there are no cinematics.
- **`tools/skip_opening_fmv.py`** — a dev-loop driver: auto-finds the live opening override across all language
  folders (or takes explicit paths), backs each up (per-language backup name — fixed a same-second collision),
  strips the pre-warp cinematics, `--dry-run` supported. Provenance-safe (operates on local/deployed `.eb`s; the
  repo ships no SE bytes). In-game: drop the 2 cinematics in field 70's override → New Game lands in the target
  field instantly, no FMV, no DLL, no `SkipIntros` (that's boot-only).
- 1 test (`tests/test_eb.py::test_nop_cinematics_strips_only_pre_warp_fmv`): pins that only the pre-warp cinematic
  is NOPed, the warp + post-warp cinematics survive, and the `.eb` still round-trips. *(In-game verification of
  the instant New Game is the human step.)*

### Added — `fork-report` Items / Treasure axis: preview the treasure, gil & shops a fork reproduces (0.9.32)
The item-side companion to the Player / Roster / Interaction / Dialogue / Party axes — what a fork does to your
**inventory**. Read-only; reuses the kit's disassembler (no new scanner of its own).

- `forkreport.scan_item_ops` decodes the item ops a field's `.eb` runs: `AddItem` (`0x48`), `AddGil` (`0xCE`),
  and shop opens `Menu(2, id)` (`0x75`). A `--verbatim` fork RUNS these byte-identically; a plain/synthesize
  fork has **no item scanner**, so it **DROPS** every treasure + shop. A shop's stock is also parasitic on the
  base `ShopItems.csv` (a fork can't change the inventory) — the line says so.
- Item ids are classified by the engine's pool rule (`ff9item.FF9Item_Add_Generic`, `id % 1000`): 0-255 regular
  (named via `items`), 256-511 key item, 512-611 Tetra Master card, `>= 612` **inert** (engine no-op → excluded).
  A plain 0-255 regular id is named; higher pools are classified but unnamed.
- Counts are **per-grant maxes, not summed** across the field's mutually-exclusive story branches (else an Ether
  granted on two paths would read as "x2"); a gil literal above the 9,999,999 cap is suppressed as a scripted
  sentinel ("gil (scripted)"). Computed-id grants/shops surface as "computed-id item(s)" / "opens a story-gated
  shop" (the latter recovers 42 gated-shop fields incl. Dali inn 351 / Ice Cavern 300).
- Validated by a 3-lens adversarial-review workflow (engine-fidelity / Python-correctness / scale over all 676
  real fields): the decode is engine-exact, zero false positives; it caught a latent under-report (computed-id-only
  grants/shops rendered nothing) that this lands fixed. 12 tests (`tests/test_forkreport.py`). `forkreport.py` only.
- Recon context: the engine's full item/equipment data model is **CSV-moddable on stock Memoria**
  (`StreamingAssets/Data/Items/*.csv`, no DLL rebuild) — see memory `project-ff9-items-equipment` + docs/FORK_REPORT.

### Added — `--swap-player` accepts ANY model (the field-side bridge to custom characters)
- `--swap-player` (single `import` and `import-chain`) now takes a playable name OR **any registered model** —
  a `GEO_..` name or a numeric id (a moogle `199`, `GEO_NPC_F0_BMG`, …; `ff9mapkit models`). A playable uses
  its proven home-field rig table; any other model resolves its 5 movement clips (stand/walk/run/turn) via the
  kit's model→animation join (`catalog.npc_anims`), so you can **walk as a moogle / an NPC / a creature**. A
  model with no movement (a static monster) raises cleanly; an arbitrary model keeps the field's eye-height
  (cosmetic dialog anchor). This is the **field-side bridge to custom characters** — a registered custom model
  would be driven by exactly this path (`SetModel` + movement clips), no DLL. Smoke-verified (Vivi field → a
  moogle). 2 tests. ★ Cross-rig GESTURE remap was probed and is **infeasible** — a cutscene field's player
  gestures are scene-specific (Vivi field 100's 15 = KOKE/RECEIVE/GIVE/KISS_ME/HIZA, **0** with a Steiner
  equivalent), not a shared vocabulary, so the cutscene-glitch caveat is fundamental and the `WARN` stays the
  right handling. `playerswap.resolve_char` (general) + `cli.py`; read-only join reuse. kit 0.9.30.

### Added — `[party]` block: add/remove party members at field load (0.9.31)
The authoring complement to overworld's `import --swap-player` — where that changes who you **walk as**,
`[party]` changes who's **in the party** (the menu + battle roster). Field *control* and party *state* are
decoupled (memory `project-ff9-pc-party-system`); this is the declarative half flagged for the story_flags
lane.

```toml
[party]
add    = ["steiner", "vivi"]   # add existing playable characters (B_PARTYADD, the real JOIN form)
remove = ["zidane"]            # optional: RemoveParty
```

- New `content/party.py`: `add_member` emits the **in-game-proven** probe bytes `05 C5 93 7D <id> 00 6D 2C
  7F` (op `0x6D` `B_PARTYADD` — the kit had no expression-opcode emitter for it; this is the first), and
  `remove_member` is `RemoveParty` (`0xDD`) via the existing `opcodes.encode`. `party_body`/`inject_party`
  prepend the sequence to **Main_Init** like `[startup]` (`edit.insert_in_function`, byte-safe; byte-identical
  when the block is absent). Names resolve via a CharacterOldIndex table (Zidane 0..Blank 11; aliases
  `dagger`/`salamander`; bare `0`–`11` ok) kept in lockstep with `forkreport.CHAR_OLD_INDEX` by a test.
- Wired into `build.py`: `_apply_party` runs in BOTH the synthesize path (`build_script`) and the verbatim
  `.eb` path (`build_field`) — so a verbatim fork's `[party]` fires too, mirroring `[startup]`/`[[on_entry]]`.
  `validate()` resolves every name (`_validate_party`). ★ A verbatim fork that rebuilds the roster
  (`SetPartyReserve`, `0xB4`, which runs **after** our prepend → can wipe the op) gets a build **warning**
  (`field_resets_party` scan). `.eb`-only, no DLL; FF9 renders only the leader, so an added member shows in
  the menu/battle, not as a field follower. No flag allocation (party state, not gEventGlobal).
- **Adversarial review (3-lens workflow) caught two real bugs the tests missed — both fixed before landing:**
  (1) **jump-table crash** — `inject_party` (and the pre-existing `[startup]`/`[[on_entry]]`) raised an *opaque*
  `ValueError` on the ~11% of real fields (incl. **field 100**) whose Main_Init opens with a 0x06 jump table the
  byte-inserter can't shift past. Now the verbatim path **fails closed** with a clear `BuildError` (shared
  `_field_load_inject` wrapper, all three levers). (2) **wipe-warning blind spot** — the reset scan only looked
  at entry-0/tag-0, but real `SetPartyReserve` lives in object Inits / tag-1 (only **2 of 111** reset fields keep
  it in Main_Init); broadened to all non-empty entries' tag-0 + tag-1 (`field_resets_party`, catches 111/111).
  Plus two minor fixes: the wipe gate widened to `add OR remove`, and `inject_party` normalized to accept bytes
  or `EbScript`. Doc note: don't `remove` every member (an empty party hangs the menu).
- 12 tests (`tests/test_party.py`): emitters pinned to the proven probe, name/alias/int resolution + errors, the
  table↔forkreport lockstep, build injection (prepended, parses clean), byte-identity when absent, validation
  shapes, the broadened reset scan (a non-Main_Init `0xB4` is detected), and the jump-table fail-closed guard.
  (Adding a brand-new *custom* member is still the engine-fork frontier — Tier C in the memory.)

### Added — `import-chain --swap-player <char>`: play as one character across a whole forked region
- `import-chain <seed> --swap-player steiner` swaps EVERY verbatim member's player rig, so you walk as the
  chosen character across the whole forked slice (implies `--verbatim`; party/menu unchanged). Factored a
  shared `extract.apply_player_swap(toml, char)` (the sidecar swap, used by both the single import and the
  chain); `campaign.write_campaign(swap_player=…)` applies it per member + records `swap_gesture_warn`
  (cutscene members whose gestures glitch) and `swap_skipped`; the CLI summary reports the swap.
- ★ The swap-TARGET was fixed by an adversarial review (3-lens workflow) that the test suite missed: on a
  **Zidane-present** multi-PC field, `controlled_player` mispredicts (control routes through the party SLOT to
  the Zidane leader, not the last-`DefinePlayerCharacter` binder), so the swap was re-skinning a **co-actor**
  (Vivi/Garnet) while you still controlled Zidane — **66 of 169** such fields (Cargo Ship 500, Dali Wheel 350…).
  Now the swap targets the controlled-**leader model**: a Zidane field form (98/532) when present, else the
  proven binder for the no-Zidane fixed-SID lane; it patches ALL entries matching that model (`playerswap.
  leader_model` / `swap_targets`). Also: `controlled_player` downgrades to `low` confidence on a Zidane-present
  field; `swap_player` raises a distinct `NoSwappablePlayer` (so a chain SKIPs a no-player member but a real
  overflow/corruption ValueError still propagates loudly); the chain validates the char BEFORE the graph walk
  (true fail-fast); the summary is qualified ("N verbatim member(s) swapped"). 3 tests incl. a Cargo-Ship
  regression (swap hits Zidane, the Vivi co-actor untouched). kit 0.9.29.

### Added — `fork-report` Party axis: what a fork does to your party
- `fork-report` now reports a **Party** line — the party-membership ops a field performs, which a `--verbatim`
  fork RUNS (a plain fork inherits your current party). It decodes the literal single-char `B_PARTYADD`
  (`B_CONST <CharacterOldIndex> B_PARTYADD`, the expr op `0x6D`) inside expression statements + the statement
  party ops (`RemoveParty` 0xDD, `SetPartyReserve` 0xB4 = roster rebuild, `SetCharacterData`/JOIN 0xFE, `Party`
  menu 0xB2) — e.g. field 60 "adds Zidane, Vivi, Garnet, Marcus; sets the recruitable roster", field 100 "adds
  Vivi; rebuilds the roster (story reset)", the Dali Inn "opens the change-members menu"; a party-neutral field
  (the Hangar) gets no line. The `NONE` (0xFFFF) add-terminator is filtered and the lists are deduped. Read-only
  (`forkreport.py` only; `scan_party_ops` reuses the disasm) — completes the fork-preview (Player / Roster /
  Interactions / Dialogue / Story-gating / **Party**), and directly serves the PC/party goal (the recipe lives
  in memory `project-ff9-pc-party-system`). 4 tests (`tests/test_forkreport.py`). kit 0.9.27.

### Added — `import --swap-player <char>`: walk as a different existing character (Tier A, productionized)
- Fork a field and **swap who you walk as** to any existing playable — `import <field> --swap-player steiner`
  (zidane/vivi/steiner/garnet/freya/quina/eiko/amarant; aliases dagger, salamander). It patches the player
  entry's Init `SetModel` + the movement anim ids (idle/walk/run/turn-L/turn-R/idle-break) to that character's
  rig — a same-length, width-aware byte patch (`playerswap.swap_player`). Implies `--verbatim` (it needs the
  donor's real player entry in the shipped `.eb`); **party/menu state is unchanged** (field control and party
  roster are decoupled). The character table is real data, EXTRACTED from each character's home field (model
  id + eye-height + movement clips). ★ The productionized form of the **in-game-proven Tier-A probe** (walk as
  Steiner in a Zidane field; memory `project-ff9-pc-party-system`). New module `ff9mapkit/playerswap.py`
  (read-only transform) + the `--swap-player` flag wired through `cli.py` (forces verbatim, applies the swap to
  the shipped sidecar `.eb`). `.eb`-only, no DLL. ★ CAVEAT (warned): the swap repoints only the 6 MOVEMENT
  clips, so it's CLEAN on a free-roam field but on a CUTSCENE field the player's scripted GESTURES
  (`RunAnimation`, rig-specific) glitch on the new model — `playerswap.scripted_gesture_ops` counts them (Vivi
  field 100 = 15) and the CLI prints a `WARN`. For STORY fidelity (be a character *through* the story), use a
  verbatim fork at the right beat + the right party, not a model swap. 6 offline tests
  (`tests/test_playerswap.py`) — incl. a Vivi field→Steiner round-trip, a "swap to self is identity" check that
  proves the baked table matches the real game, and the gesture-warning detector. kit 0.9.26. (The complementary
  party-MEMBERSHIP authoring — `B_PARTYADD` etc. — is a declarative block in story_flags' lane; here only the
  fork-transform half landed.)

### Fixed — chest-band provenance: it is NOT the Treasure-Hunter scoring region (0.9.28)
Tracked down whether the kit's reserved "treasure-chest 'opened' bitfield" (bits **8376–8511**, bytes
1047–1063) is accurately attributed, after the modern-save safe-band audit flagged a possible conflation.
Verified directly from real `.eb` bytes (fields 115/300/2203/407 + 44 more):
- **The band IS real and correctly reserved** — ~48 chest-bearing fields (Ice Cavern, Burmecia Vault, Dali
  Storage, Cleyra, Palace, …) genuinely read-gate *and* set these bits. Custom flags there WOULD corrupt
  real chest state. `CHEST_FLAG_LO/HI`, the reservation, the lint, and `FIRST_SAFE_FLAG = 8512` are unchanged.
- **But the `EventState.GetTreasureHunterPoints` citation was WRONG** — that engine method scores a *separate*
  region (bytes **182–186 + 896–975**, already correct in `TH_POINT_RANGES`); the **stock engine never reads
  8376–8511** at all (grep-confirmed; the only chest-band reference in the engine tree is the kit's own F6
  debug-menu label). The chest band is justified by the field-script census alone.
- **And "every bit a 48-writer computed index → identity not static" was a misread** — the 48-writers-per-bit
  pattern comes from a **byte-identical 130-entry dispatch block** compiled verbatim into ~48 chest fields
  (fields 115 vs 300 share the same SHA over the 130 `bit = 1` statements), each statement targeting a
  *literal* bit index in a branch — a static block, not a runtime-computed index.

No behavior change (band bounds, reservation, safe band, TH scoring all identical). Corrected the prose +
citation in `flags.py` (the `chest_opened` region), the gate advisory in `build.py`, and the research record
(`research/STORY_FLAGS.md`, `research/make_catalog.py`); added a regression test asserting the chest band and
the engine TH-scoring bytes are disjoint and that the region no longer claims `GetTreasureHunterPoints`.

### Fixed — Story State console: B-slot dropdown + Memoria extra-save authority
- The Diff tab's **"B slot" dropdown couldn't be clicked** — it was created with no menu items and only
  populated when a *second* file loaded. It now fills from the loaded save's slots (or the B file's) on every load.
- **Memoria per-slot extra-save is now treated as authoritative** (the likely cause of "I set a flag but in-game
  it's still 0"): Memoria writes a per-slot `SavedData_ww_Memoria_*.dat` holding the gEventGlobal it RESTORES
  from on load, so the encrypted main block can be stale. `save.inspect` now reads the extra when present (and
  tags the slot) so the console shows what the game *actually loads*; `save.apply_story_edit` re-reads the extra
  after patching to **verify** the write took (`extra_patched`), and the GUI's Apply reports `[OK]` / `[WARN]`
  so an edit that won't show in-game is no longer silent. 3 save tests; kit 0.9.24.

### Added — Story State GUI console (inspect / diff / EDIT a save's story state)
- A new app `apps/ff9_storystate.pyw` (`StoryStateApp`) surfaces the story-flag pillar's save verbs in one
  window — the save-side companion to the Info Hub's story-flag *registry*: **Inspect** (each populated
  slot's ScenarioCounter→beat + story bits by named region, via `save.inspect` + `flags.render_report`),
  **Diff** (load a second save / slot → the A→B delta, `flags.diff_reports`), and **Edit** (set the
  ScenarioCounter / set+clear story bits → write back). Editing is **backup-guarded** (a `.bak` first) and
  **reserved-region-refused**, sharing the CLI's guards via a new `save.apply_story_edit` convenience
  (the in-place edit+backup+write+extra-patch path as one call, with a `dry_run` for the Preview;
  `edit_story_state` stays the shared core). Wired into the launcher + a Campaign-Editor tab. 3 save tests
  (`tests/test_save.py`) + a headless `--smoke` (inspect/diff crypto-free; edit-preview when pycryptodome is
  present). kit 0.9.23.

### Corrected — fork-fidelity #10 premise (entry cutscenes are `.eb`-borne, not a C# `NarrowMapList` trigger)
- A load-bearing belief in the docs/memory was **wrong** and is now corrected (verified directly in the Memoria
  source): `NarrowMapList.cs` is the engine's per-field **camera-WIDTH / widescreen** table (PSX screen widths,
  narrow-vs-wide cam, crop margins) with **zero** cutscene logic — its only callers are `FieldMap`/`PSXCameraAspect`.
  A field's **entry cutscene runs from its own `.eb`** (entry-0 + actor sequences), so a `--verbatim` fork carries
  it (in-game proven: Vivi/field 100's opening), and `[[on_entry]]` re-authors one for a synthesize fork. The
  "needs a dev-engine `NarrowMapList` patch" framing of #10 was a phantom; the only genuine engine-side residual is
  **cosmetic and keyed on the donor's real id** — widescreen camera-width (`MapWidth` defaults to 500 for a custom
  id), a few per-actor anim tweaks (`FieldMapActor.cs`), and FMV playback (field 70). Docs/comments-only correction
  across CLAUDE.md, FORK_FIDELITY.md, FORMAT.md, FEATURES.md, CAMPAIGN_IMPORT.md, `content/onentry.py`, `build.py`,
  the tests, and the project memory (no code-behaviour change).

### Added — `fork-report` Dialogue axis (the #5 text gap, previewed before you fork)
- `fork-report` now reports a **Dialogue** axis (orthogonal to the interaction-safety axis): how many carried
  NPCs **speak** (a tag-3 talk window) and how many lines — e.g. Daguerreo 2F "6 NPC(s) speak 36 line(s)".
  Their words render **wrong** unless the fork carries the text, so the line says ship with `--carry-text`
  (or `--verbatim`), pointing at the build-side lint (FORK_FIDELITY.md #5) as a *before-you-fork* preview.
  Read-only — reuses `dialogue.scan_dialogue` (the analysis-layer `.eb` reader), filtered to the carried
  objects' talk handlers; no scanner logic of its own. Validated on real fields (Daguerreo 6/36, Dali Inn
  1/8). 2 offline tests + an install-gated assertion (`tests/test_forkreport.py`); kit 0.9.21.

### Added — `fork-report` computes the REAL controlled PC in a multi-PC non-Zidane fork
- The control-bind mechanism is now **engine-sourced + in-game proven** (a 3-lens workflow over the Memoria
  C# + the donor bytes + a verbatim playtest). When a field defines >1 `DefinePlayerCharacter` (0x2C), the
  engine binds player control to the entry whose 0x2C **executes LAST** at load (`controlUID = gExec.uid`,
  last-write-wins, `EventEngine.DoEventCode.cs`); entries run their Init in **InitObject (0x09) order**, so the
  binder is the entry whose tag-0 Init runs a 0x2C **unconditionally** and is InitObject'd **latest**. It is
  **party-leader-independent** for fixed-SID character fields. ★ **IN-GAME PROVEN** on a verbatim fork of the
  Treno Dagger+Steiner room (`evt_treno1_tr_qhm_0`, shipped over the FBG scene): you control **Garnet** (entry
  9, last-executed 0x2C) — NOT Steiner (entry 10, spawned first), NOT Zidane (party leader); free-roam, and the
  bind persists across gateways. The party MENU still shows Zidane — `controlUID` is decoupled from party state.
- So `fork-report`'s **Player** axis now reports the *real* controlled character (`controlled_player` = last
  unconditional 0x2C by InitObject order) for a non-Zidane multi-PC field — e.g. `controls Eiko of [Garnet,
  Eiko]` — instead of the old `pents[0]` guess (the FIRST entry, which mispredicts: ac_alt binds Eiko not the
  first-entry Garnet). It's scoped to the non-Zidane lane (where it's validated); a **Zidane-present** multi-PC
  field keeps the conservative "likely Zidane party-leader" hedge (control there can route through a party slot
  to the live leader, which this doesn't model — the Cargo Ship would mispredict). Confidence is hedged (`?`)
  when the binder is multi-spawned or only gated. Read-only (`forkreport.py` only). 2 tests; memory
  `project-ff9-non-zidane-donors`. (No reliable offline free-roam-vs-cutscene flag exists — player-LOOP length
  doesn't separate them: Vivi-100/Dali-Inn free-roam at ploop 254/272, the ac_alt *cutscene* at 50 — so none
  was added; the first multi-PC probe burned a playtest on the ac_alt coronation cutscene.) kit 0.9.22.

### Added — `fork-report` is now PLAYER-CHARACTER aware (non-Zidane donors)
- A field's controlled character isn't always Zidane (Vivi/Steiner/Garnet/Eiko/Freya/Amarant solo sequences).
  A census of all 818 field `.eb` (one events-bundle pass; `eventscan.resolve_player_entries` + `_player_model`)
  found **178 non-Zidane-primary** fields, ~80 *truly playable as a party member*. `fork-report` now reports a
  **Player** axis: who you play as, single- vs **multi-PC** (`[MULTI-PC]`), and — for a non-Zidane controlled
  character — switches the suggested recipe to **`--verbatim`** (which ships the donor player rig + anim packs
  + the field's own party/cutscene setup whole; the `--graft-player-funcs` path *drops* a non-Zidane player's
  funcs as `"model"` graft-safety — another rig's clip ids). The multi-PC inference is conservative: the FIRST
  `DefinePlayerCharacter` is NOT reliably who you control (the Cargo Ship lists Blank first; you play Zidane),
  so a single-PC field is crowned confidently while a multi-PC field is only called non-Zidane-controlled when
  **no Zidane is among the PCs** (the Treno Dagger/Steiner split) — else it's flagged "likely the Zidane
  party-leader; co-actors are the rest". **★ In-game proven (Vivi / Alexandria street, field 100):** a
  `import --verbatim` fork plays IDENTICALLY — Vivi renders + animates + is in the party menu, and the field's
  real ticket-girl opening cutscene plays (so that intro lives in the `.eb` entry-0, not a C# `NarrowMapList`
  table — the verbatim fork carries it). So a clean single-PC non-Zidane field already forks faithfully with
  ZERO new code; the frontier is the multi-PC / scenario-gated-player bind. Read-only (`forkreport.py` only),
  reuses the existing scanners. 2 tests (`tests/test_forkreport.py`); memory `project-ff9-non-zidane-donors`.
  kit 0.9.19.

### Added — softlock / wrong-text lint for a plain (no-carry) import (FORK_FIDELITY.md #5)
- A plain `import` (no carry flags) carries a real field's objects but **not** their player funcs or dialogue
  text, which can softlock or mis-render in-game. Both halves are now caught **build-side, offline**:
  - **(b) dangling player tag = the softlock** was already a build-blocking `validate()` error — a carried
    `[[object]]` that `RunScript`s the player at an un-grafted tag (`_entry_player_call_tags`).
  - **(a) un-carried talkable text = wrong/missing dialogue** is the new piece: `lint_logic` decodes each
    carried object's talk windows (`_entry_window_txids` — mirrors the player-call decoder) and warns when a
    shown donor txid isn't in the `[carry_text]` plan (\"import with --carry-text, or author the line\").
  Validated against real imports — a plain `--native` Daguerreo fork flags all 5 talkable NPCs, a
  `--carry-text` fork is silent (no false positive), props are skipped. Reads only stable build-side
  representations (the `[[object]]` bins + the carry plan); orthogonal to the eventscan classifier.
  5 tests (`tests/test_carry_text_lint.py`); kit 0.9.20.

### Added — message-in-verbatim: an `[[on_entry]]` narration line now SHOWS in a verbatim fork
- After the convergence (`build._apply_on_entry` runs on the verbatim path), an `[[on_entry]]` gated
  state-advance already fired in a `--verbatim` fork — but the narration **message** was dropped (the donor
  `.mes` ships verbatim, with no slot for authored text). Now the authored line is **appended to the donor
  `.mes` above its max txid** (`build._verbatim_on_entry_messages`, floored at `textcarry.CARRY_BASE_TXID`
  1000 — the same append-and-resolve trick `--carry-text` uses), and the hook's `WindowSync` resolves into
  it. So a verbatim fork's on_entry beat now fires its message **and** its state-advance on top of the
  donor's real logic. `_apply_on_entry` is unchanged (its `drop_messages` param stays a general capability);
  only the verbatim branch of `build_field` now supplies the text channel, and the now-obsolete
  "message won't show in verbatim" lint warning is retired. **In-game proven** on a Dali-Inn verbatim fork
  (the appended line renders, `set_flags` advances state, the inn's own NPCs still speak their real lines).
  3 tests (`tests/test_on_entry.py`); kit 0.9.18.

### Added — deploy-time text-block SHADOW guard (`deploystack.py`)
- A field loads its dialogue by **mesID** (`text_block`), and the engine reads that `.mes` from the **first**
  mod folder in `Memoria.ini` `FolderNames` that defines `field/<mesID>.mes`. When several stacked worktree
  mod folders (`FF9CustomMap-*`) all use the kit-default block **1073**, a lower-priority folder's text is
  **shadowed** — the field renders a *higher*-priority folder's block-1073 text instead. This bit an
  `[[on_entry]]` playtest: a probe in `FF9CustomMap-sf` showed `FF9CustomMap`'s stale "Rally-ho!" rather than
  its authored line (the flags were correct; only the text was someone else's). `tools/deploy_field.py` now
  **warns at deploy time** — naming the shadowing folder and suggesting real mesIDs no higher-priority folder
  defines (e.g. "use text_block = 187"). The check is a pure, offline, tested kit function
  (`deploystack.check_text_block_shadow` / `parse_folder_names` / `shadow_warning`); deploy also accepts
  `--text-block N` (or `text_block = N` in `.ff9deploy.toml`) to pin a worktree-unique block. 8 tests
  (`tests/test_deploystack.py`). kit 0.9.16.

### Added — `[[on_entry]]`: gated, once field-load beats (FORK_FIDELITY.md #10)
- *(Premise corrected later — see "fork-fidelity #10 premise" below: a field's entry cutscene runs from its own
  `.eb`, so a verbatim fork carries it; `[[on_entry]]` re-authors one for a synthesize fork. The "C# `NarrowMapList`
  table" framing was a misread — that's the camera-width table.)* `[[on_entry]]` is the declarative re-authoring
  hook: fire a narration `message`
  and/or story-state writes (`set_scenario` / `set_flags`) the moment the player **enters** the field, **once**,
  but **only when the story state matches** (`requires_scenario` = a ScenarioCounter `== N`, and/or
  `requires_flag`). The gating is the new capability — neither `[startup]` (unconditional, every entry) nor
  `[cutscene]` (ungated, single) can say "fire this beat only at scenario N / when bit B is set". Each hook is a standalone code entry armed by an `InitCode`
  in Main_Init (the proven narration-cutscene arming, now robust for any count via the region-arming fix below),
  so it runs at field load *before* control is re-enabled (hence no movement gate); a `message` beat reuses the
  cutscene's reorder-`Wait` + `DisableMove`/`EnableMove` lock so the window shows cleanly during the entry fade.
  `content/onentry.py` + `build.py` (validate / collect_text / inject / lint) + `flags.py` (name resolution,
  read/write parity); surfaced in the dialogue viewer/editor (`collect_text_refs`). Byte-identical when absent.
  An adversarial pre-commit review (4 read-only lenses) hardened two edges: the single-field auto once-flag
  band is guarded against reaching FF9's reserved chest bitfield (a `BuildError` instead of silent save
  corruption), and `lint_logic` warns when `[[on_entry]]` coexists with a `--verbatim` fork (which ships the
  donor `.eb` as-is, bypassing the hook). 16 tests (`tests/test_on_entry.py`); 828 suite. kit 0.9.15.

### Fixed — region arming silently lost on fields with >2 regions
- `eb.edit.activate` (the Main_Init region-arming primitive) overwrites a `Wait` filler shift-free, but the
  blank/borrowed template has only **2 `Wait` fillers**; the 3rd+ region fell back to a raw `insert_bytes` at
  a **stale Main_Init position**, so the 2nd+ insertion landed in already-consumed bytecode and that region
  **silently never armed** (its trigger never fired). It bit a forked **campaign chain** (a field's 2 gateways
  consumed both fillers, so its on-entry events never fired) and would bite any content-rich fork. Fixed by
  routing the fallback through `insert_in_function` (the fpos-fixing insert, same primitive `[startup]` uses),
  so any number of regions arm correctly even on a borrowed field with a real entry-0 tag-1 function.
  Within-budget fields (≤2 regions) still hit the patch path and are **byte-identical**. New `tests/test_arming.py`
  (5 regions all arm; the `.eb` stays parseable). Surfaced by an adversarial diagnosis workflow.
- `build.lint_logic` now counts a gateway's `set_flags` and `[startup]`'s `flags` as flag **setters**, so a
  same-field "a door reveals an NPC" pattern no longer false-warns "no event sets it".

### Added — `fork-report`: preview a real field's fork fidelity (offline)
- **`ff9mapkit fork-report <field>`** (id or FBG substring) answers, before you fork, "will this field play
  faithfully?" — reading the compiled `.eb` with no game running. It reports two INDEPENDENT axes:
  **roster fidelity** (how many objects a fork carries, how many are `Field()`-warp **directors** = cutscene
  actors carried as NPCs, and whether content rotates by story beat) and **interaction fidelity** (per NPC,
  whether its talk handler ports — `clean` = fully interactive / `init_only` = render-only / `refuse` = stub).
  Plus story-gated doors, the ScenarioCounter **beats the field gates content on**, and a suggested
  `[startup] scenario` (the earliest gate) + `import` recipe. Verdict: a clean static-roster field (forks
  faithfully) vs a story-event field (a high-fidelity diorama — rotating cast / cutscene actors). Validated:
  the real Dali Weapon Shop → STORY-EVENT (1 director, 11 rotating beats Dali→Pandemonium); Daguerreo 2F →
  CLEAN static-roster. **Read-only** — reuses `eventscan.scan_objects_verbatim` (the carry `graft_safety`
  classification) + `scan_gateway_entries` + the `flags` beat table; adds no carry/scanner logic. New module
  `ff9mapkit/forkreport.py` (pure `analyze_eb` + thin id-loader, unit-tested offline against a fixture).
  Surfaced as a **Preview fidelity** button in the FFIX Import GUI (`apps/ff9_import.pyw`) — standalone and the
  Campaign Editor's Import tab — so you can read the verdict before importing.
  (`docs/FORK_REPORT.md`; `docs/FORK_FIDELITY.md` — the north star is "fork a real field → does it play identically?")

### Added — `[[gateway]]` on-exit story advance (fork-fidelity #3)
- A `[[gateway]]` can now **advance story state when the player takes that exit**: `set_scenario = N | "area"`
  bumps the ScenarioCounter and `set_flags = [{flag = <index|name>, value = 0|1}]` sets/clears gEventGlobal
  bits. The `set_var` writes are prepended to the gateway's Range trigger **behind a `usercontrol` guard**
  (so they fire on an actual walk-out, not a puppeted pass) and **behind any `requires_flag` gate** (so a
  gated door only advances the story when it's actually open), just before `Field()` — the values commit to
  the save-backed gEventGlobal before the transition. This is the write-side complement to `[startup]`'s
  entry-side assert: a forked field **chain** can now progress the beat as the player moves through it.
  Reuses `content/startup.startup_body`; `validate` + the reserved-band `lint` mirror `[startup]` (a write
  into a reserved region is flagged). Flag **names** in `set_flags` (and `[startup]`'s `flags`) resolve at
  load against the project's `[[flag]]` table **merged with campaign-shared names** — read/write parity with
  `requires_flag`, so a campaign member can write a shared story flag by name. Byte-identical build when the
  keys are absent. (`docs/FORK_FIDELITY.md` #3.)

### Added — FFIX Import GUI: the import-from-game functions, made discoverable
- **`apps/ff9_import.pyw`** — a front door to the kit's "bring content in from the real game" commands, so
  the powerful but cryptic `import` flags become **plain checkboxes**. Two tabs: **Field** (pick a real
  field — `Find…` runs `list-fields` — choose Background art `Native` / BG-borrow / Editable, and tick what
  to carry: *NPCs & props* / *real dialogue* / *dialogue stubs* / *save point*; then `Import field`) and
  **Read & Inspect** (`dialogue-import` a field, `flags-inspect` a save, `list-fields`, regenerate base
  templates). Each action shells out to `py -m ff9mapkit …` from the kit root and **streams** the output;
  the Field tab ends with a "→ deploy with Build & Deploy" hint. Standalone (in the `ff9_studio` launcher)
  **and** a new **Import** tab in the Campaign Editor. The fidelity mapping is a pure, smoke-tested
  `import_args()` (e.g. Native + carry-NPCs + carry-text → `import <f> --out … --id … --native
  --graft-player-funcs --carry-text`).

### Added — `[startup]`: assert the story beat a forked field represents
- **A forked real field boots with a zero `gEventGlobal`**, so every story-gated NPC/door/event takes the
  not-yet-happened branch — the field plays in its scenario-zero state. The new **`[startup]`** block presets
  the **ScenarioCounter** (`scenario = N` or an area name like `"Alexandria Castle"`) and/or specific story
  bits (`flags = [{flag = <index|name>, value = 0|1}]`) **unconditionally at field load**, prepended to
  Main_Init so every gate evaluated afterwards sees the asserted state. The biggest single fork-fidelity lever
  (`docs/FORK_FIDELITY.md` #1): a fork can finally boot in the right beat.
- Author-side only (you assert the beat — you have the game knowledge); no extraction. The ScenarioCounter is
  written via the engine's `0xDC` token (`set_var(GLOB_UINT16, 0, value)`); a story bit via
  `set_var(GLOB_BOOL, idx, value)` (long-index aware). Injected with `edit.insert_in_function` (entry-0 tag-0,
  offset 0 → byte-safe, fpos fixed), so a field **without** `[startup]` builds byte-for-byte as before.
- Unlike authored `set_flag` (safe `[8512,16320)` band only), a `[startup]` preset is *meant* to assert REAL
  FF9 story bits below 8512 — so the safe-band rule doesn't apply; the lint still flags a preset into a
  genuinely *reserved* region (chest bitfield / byte-23 handshake / worldmap unlocks / choice scratch).
  Spine: `content/startup.py`. *In-game verification (F6 reads the asserted beat) is the human step.*

### Added — story-flag registry depth: the worldmap Navi known-location words
- **Four new engine-grounded named vars** (`flags.NAMED_WORDS`): `WorldmapKnownLocationsF0..F3` (bytes
  92/94/96/98, UInt16, tier a) — the worldmap Navi cursor's known-location bitmasks (`keventNaviLocF0..F3`;
  F0 is the engine's own `knownLocations`). The first engine-reader pass grepped `gEventGlobal[<const>]`
  directly and missed the wrapper-accessor form (`ushort_gEventGlobal(92)`); re-scanning the complete
  fixed-index set recovered them. Naming bytes 92–99 as words also reclassifies that slice of the
  "write-only worldmap-unlock bits" as recognized word data (a decoded save now reports
  `WorldmapKnownLocationsF0 = N` instead of anonymous set bits). Surfaces automatically through
  `flags-inspect` / the Info Hub / `flags-diff`. `NAMED_WORDS` stays tier-(a)-pure (tested invariant).

### Added — dialogue polish: campaign-wide review + a live-text resolver diagnostic
- **`ff9mapkit dialogue` now accepts a `campaign.toml`** (it auto-detects a `[campaign]` manifest) and
  reviews **every member field's** authored dialogue in one pass — per-field sections with the final
  on-screen wrapping, plus a roll-up (total lines, which fields may overflow). A member that fails to load
  is noted and skipped, never aborts the review. Single-field `dialogue <field.toml>` is unchanged. Spine:
  `dialogue.campaign_dialogue` + `dialogue.flag_overflow` (the overflow check, now shared by both paths).
- **`dialogue-import` now says WHY a real field's text didn't resolve.** When the live `<zone>.mes` read
  comes back empty it distinguishes the two install/dependency failure modes — UnityPy not installed, or
  the game install / `resources.assets` not found (pass `--game`) — from "the source is fine, the field's
  block just didn't cover these txids; pass `--zone-id`." Spine: `dialogue.text_source_status` (never raises).
- **`ff9mapkit lint <field.toml>` runs the WHOLE offline suite in one go.** It used to be schema
  (`validate`) + story/flag logic (`lint_logic`) only; the walkmesh geometry / content-placement /
  layer-art / cutscene-movement checks lived behind `walkmesh verify`, and the camera-pitch advisory
  behind `guide`. They now all surface through `lint`, grouped by `[section]` — `logic`, `flags`,
  `placement`, `camera`. The pass degrades gracefully: a project whose camera/walkmesh can't resolve
  still reports its schema + logic findings (the resolve failure is recorded as an error, never a crash).
  Spine: `build.lint_all(project) -> LintReport` (the single source of truth; `walkmesh verify` is
  unchanged and still standalone).
- **New check — reserved story-flag bands.** A raw `set_flag = [N, 1]` / hand-written once `flag = N` /
  `requires_flag = N` (on an event, NPC, **prop**, gateway, cutscene, or choice) that lands in a *reserved*
  `gEventGlobal` region (the treasure-chest 'opened' bitfield 8376-8511, the byte-23 menu handshake, the
  worldmap-unlock bits, or the choice-mask scratch) is flagged and named — a WRITE there corrupts real
  save/engine state; a chest-band READ is unreliable. This extends the `[[flag]]` validator's safe-band
  guard to the literal indices that bypass it. The kit's established 8000+ working band is free space, so
  it draws no warning. `build.lint_flag_bands`.
- **Refined — the off-walkmesh content check no longer cries wolf on back-wall NPCs.** An NPC is placed by
  a world transform and renders regardless of the walkmesh; a normal FF9 NPC stands against the back wall,
  just past the floor edge, and the player talks to it from the adjacent floor. The check now HARD-warns
  only when an NPC is *grossly* off (farther than talk reach outside the floor's bounding box — a real
  misplacement), instead of flagging every edge-adjacent NPC as "will float / be unreachable." The player
  spawn and ladder landings still require being on the mesh. (Fixes a false-positive the unified `lint`
  exposed on the in-game-verified `vivi-hut` oracle; affects `build` / `walkmesh verify` warnings too.)

### Added — `flags-diff`: compare two saves' story state
- **`ff9mapkit flags-diff <A> [B]`** decodes two saves' `gEventGlobal` and shows the **A → B delta** — the
  ScenarioCounter change (with beat names), FieldEntrance, Treasure-Hunter points, chests, named word vars,
  and the story **bits set / cleared** (grouped by named region). The practical way to learn what a story
  beat writes: save before, do the thing, save after, diff. Reads the same forms as `flags-inspect` (an
  encrypted `SavedData_ww.dat`, a Memoria extra-save, a save JSON, or a bare Base64 blob); with one save,
  `--slot-a` / `--slot-b` diff two slots (default slot 0 → slot 1). Spine: `flags.diff_reports` /
  `flags.render_diff` (the bit-grouping is shared with `render_report`, so a bit is classified identically).

### Added — faithful object carry v1.5: the STARTSEQ-helper closure (+ two v1 correctness fixes)
- **A forked object now carries the concurrent Seq it launches.** A real field object often runs a
  benign per-frame helper via `STARTSEQ` (RunSharedScript) — a forward-lean, a shadow toggle, a small
  animation loop. v1 dropped that helper, so the object was REFUSED (left to a hand-authored stub).
  v1.5 carries the helper too — appended at a free slot and the launcher's entry-arg remapped, exactly
  like the proven ladder `sequences` graft — so the object renders faithfully. Across the real game this
  **un-refuses 53 objects and un-stubs 23 more** (faithful object coverage ~65% → ~70%); 109 helpers are
  carried, every one a benign type-1 Seq. Always on for `import` (a pure fidelity win, no flag).
- **The closure is body-vetted, not blind.** A helper that runs a cutscene op — a `MoveCamera` sweep, a
  `Battle`, a `Field`/`PreloadField` warp, a menu, a window — is NOT carried (it would fire in a static
  fork): those objects stay refused. The helper is appended-but-never-armed (a Seq is launched at runtime,
  not `InitObject`'d) and a helper shared by several objects is appended **once** (field-scoped dedup).
  `ff9mapkit lint` rejects an unsafe / non-type-1 / nested-STARTSEQ / double-armed helper.
- **Sibling-OBJECT closure was investigated and found EMPTY** — every uncarried object-to-object reference
  resolves to the party, the player, a controller, save machinery, or out-of-range, so there is nothing
  safe to carry there; v1.5 is exclusively the STARTSEQ-helper closure (a 676-field census + adversarial
  verification).
- **Fix: a sibling read inside an EXPRESSION operand is now remapped.** A grafted body that reads another
  object via the `op78` (B_OBJSPECA) expression token kept the donor's entry index after the move → it
  acted on the wrong/empty fork entry. The graft now walks the expression token stream and remaps it (a
  same-length 1-byte patch) — fixing ~31 already-shipped v1 objects as well as the closure.
- **Fix: a field with several `DefinePlayerCharacter` entries (182 of them) is classified correctly.** A
  reference to a *secondary* player entry was mis-read as an uncarried sibling; it now classifies as the
  player and the graft normalizes every PC entry to the runtime controlUID (250). Removes ~170 false
  "uncarried" refs and 7 secondary-PC false objects.
- Single-field authored builds stay **byte-identical** (the closure is off by default in
  `scan_objects_verbatim`; the hut SHA-256 golden is unchanged). Every real field's objects graft and
  round-trip (676/676, 0 errors). See `docs/OBJECT_CARRY.md` §2.

### Added — dialogue pillar (a dialogue editor + a stock-dialogue viewer)
- **The read side of FF9 field text.** New `ff9mapkit.dialogue` spine (UI-agnostic, tk-free): `parse_mes`
  (the missing `.mes` reader — handles BOTH the base game's index-implicit entries, where the txid is the
  entry's 0-based position with no `[TXID=]` tags, and the kit's explicit form it round-trips), `scan_dialogue`
  (decode every dialogue-window call + its txid out of a field's `.eb`), and `read_local_dialogue` /
  `read_field_dialogue` that JOIN the two into "NPC → text". A real field's text block is found via the
  engine's own `eventIDToMESID` table (baked into `_fieldtext.py`), language picked by stopword match.
  `project_dialogue` lists a `field.toml`'s authored lines with their final on-screen wrapping. The proven
  write path (`content.text` wrap/build_mes) is untouched — goldens stay byte-identical.
- **`ff9mapkit dialogue <field.toml>`** views a field's authored dialogue (every NPC line / event message /
  choice prompt+reply / cutscene say) and how each line wraps; flags lines that may overflow the window.
- **`ff9mapkit dialogue-import <field>`** reads a REAL FF9 field's dialogue live from your install and shows
  "NPC → text" — the "import from the game to prove plausibility" verb. `--mod <built mod folder>` reads a
  field offline with no install (the kit's own shipped hut joins to *"I miss you Zidane"*); `--zone-id <n>`
  reads a specific `<n>.mes` text block; `--out` writes a gitignored JSON view (SE-derived). By default it
  shows only real dialogue — `flags=0` system/notification windows (a field's error guard, "Received item!"
  popups) and repeated call sites are hidden (`--all` shows them), and the kit-only `@x,z` position heuristic
  is dropped on real fields.
- **Re-author a fork (`ff9mapkit import <field> --dialogue`)** appends the real field's NPC lines as
  ready-to-use, commented `[[npc]]` blocks (real model resolved by GEO name, clean editable text, a `pos`
  placeholder) — the "fork a field and rewrite its script" workflow. They parallel the verbatim-carried
  `[[object]]` NPCs; uncomment + reposition + rewrite the ones you want.
- **A dedicated Dialogue editor GUI** (`apps/ff9_dialogue.pyw`): every line of a field in one list, each with
  a **live preview of how it wraps on the FF9 screen** (so simple dialogue stays well-formatted — FF9 never
  auto-wraps), speaker + window-tail edited alongside, and an "Import from game" panel that views stock
  dialogue and can drop lines in as NPC stubs. Edits round-trip the same `field.toml` the Logic Editor uses.
- **Integrated:** a **Dialogue tab** in the Campaign Editor that **shares one `FieldDoc`** with the Logic
  Editor (the words edited in either are the same data, no divergence); the Logic Editor's new **"Dialogue…"**
  button hands the current field off to it; and a launcher entry. View stock dialogue, or word-smith a
  campaign's lines, from the same surface.

### Added — battle-map pillar (custom 3D battle backgrounds)
- `ff9mapkit battle-import <BBG>` forks a REAL FF9 battle background out of your install (geometry +
  per-submesh textures) into an editable `battle.toml` + `<BBG>.fbx`; `ff9mapkit battle-build` compiles
  it into a Memoria mod; `tools/deploy_battle.py` installs it reversibly into the per-worktree mod
  folder. `battle-list` browses the real BBGs available to fork.
- A battle map is a real textured **3D mesh** (child groups Group_0/2/4/8 = additive/ground/minus/sky)
  shipped as a loose ASCII **FBX** that **stock Memoria** loads instead of the bundle — no engine
  rebuild. **In-game verified** (texture reskin, a synthetic quad, and a byte-faithful BBG_B013
  round-trip). The first practical custom-battle-background pipeline for FF9. See `docs/FORMAT.md`
  → "Battle maps". Provenance-clean: geometry/textures are extracted from your own install at runtime,
  never committed.
- **Tier-c MINT — a brand-new battle SCENE (in-game proven).** `battle-import --fork-scene <DONOR>`
  also forks a real battle's gameplay/sequence/camera/text (raw16 + raw17 + per-lang `.eb` + `.mes`) into
  the project; `battle-build` emits a net-new `BattleScene <id> <NAME> <BBG>` registration plus those
  assets, and `--ship-as BBG_B<N>` ships the geometry under a **brand-new bbg number** (a wholly original
  map — the kit authors a static `.inb` for it). `deploy_battle.py --trigger-field N` repoints a field's
  encounter at the minted scene so you can fight it. No camera authoring needed (the donor's raw17 carries
  a working camera; a static `.inb` dodges the per-id anim tables). **In-game proven**: a net-new
  `BBG_B200` + scene on stock Memoria, fully fightable. The kit's emitted raw16/raw17/eb/mes are
  byte-identical to the hand-built probe verified in real gameplay. Provenance-clean: forked scene assets
  are SE-derived, written to a gitignored project dir, never committed.
- **Tune the fight (`[scene]`).** A minted battle's forked gameplay is now AUTHORABLE, not just a clone:
  a `[scene]` section in battle.toml overrides enemy **positions** (`pos`/`y`/`rot`), **stats**
  (`hp`/`mp`/`gil`/`exp`/`level`/`speed`/`strength`/`magic`/`spirit`), **rewards** (`drop`/`steal`, items
  by name), and the **camera** pose. The kit surgically patches the forked `raw16` (only edited bytes
  change) and keeps enemy TYPES intact so the forked attack sequences stay valid; items resolve by name
  (`"Hi-Potion"`); shared-type edits warn. Validated against the real Evil Forest scene (Goblin HP 33 →
  1500, etc.).
- **Spawn composition (`[scene]`) — recompose AND grow the encounter.** `monster_count` sets how many
  slots spawn (1–4, the engine cap) and a per-slot `type` chooses which enemy fills it (the scene's
  EXISTING types, so the forked raw17 sequences + GEO cover them; made targetable + auto-grounded). It
  writes the composition to EVERY pattern (a deterministic fight) and **re-authors the battle eb's
  `Main_Init` to bind one enemy-AI object per spawned slot** (`InitObject(1+type, 0x80+slot)`, reusing the
  donor's per-type AI entries). That removes the earlier donor-count cap entirely: a mint can now spawn
  MORE enemies than its donor natively did (e.g. a 1-enemy Evil Forest → four Goblins) with no player-model
  twitch — every slot has a real AI object, so no death misroutes into the player
  (`EventEngine.RequestAction`). In-game proven. Errors only if a needed per-type AI entry is absent
  (a non-standard donor eb). raw16 + Main_Init only; raw17 untouched.
- **Opening-camera tweaks (`[scene]`).** `camera_yaw` / `camera_pitch` / `camera_zoom` rotate / tilt / zoom
  a minted battle's opening camera by offsetting the donor's `SFXDataCamera` keyframes in raw17 IN PLACE
  (no offset-table repack). Cracked the "closed DLL camera" frontier: the native FF9SpecialEffectPlugin.dll
  reads the raw17 camera bytes directly (`SFX_StartPlungeCamera` gets the pinned raw17 + camOffset), so this
  renders with NO engine rebuild — in-game proven. Targets `cameraList[CameraNo]` = the raw16 `camera`
  selector. yaw + zoom are predictable; **pitch is an offset onto the donor's base angle (large values can
  dip the camera below the floor — use small steps).** Full from-scratch keyframe authoring (length-changing)
  is a future tier needing the offset repack.

### Added — `give_item` by name; gil can subtract
- `give_item = ["Potion", 1]` — items resolve by name (case/space/hyphen-insensitive) or numeric id,
  baked from Memoria's `RegularItem` enum (`ff9mapkit items` lists them). No more memorizing ids
  (236 = Potion; 232 was Sapphire). Negative `gil` now correctly **subtracts** (`RemoveGil`).

### Added — dialogue choices (`[[choice]]`)
- Talk to an NPC, pick from a menu, and **branch** on the answer — the interaction / puzzle primitive
  (merchant, Yes/No lever, quest-giver). Each option can show a reply, give an item / gil, and set a
  story flag (feeding the same `requires_flag` system). Grounded byte-for-byte in a real FF9 shop
  choice: a synchronous `WindowSync` prompt (rows after `[CHOO]`) + a `GetChoose()` branch. See
  `docs/FORMAT.md` → `[[choice]]`. **In-game verified.**
- The form editor (`ff9mapkit edit`) has a **Choices** section: edit the prompt/NPC and a list of
  options (text / reply / give item / gil / set flag), reorderable, with `give_item` by name.
- A choice can be **zone-triggered** (a lever / sign): `[[choice]] zone = [...]` instead of `npc`.
  Default `trigger = "action"` (stand on the zone and press) — re-usable, "decline" is non-destructive,
  and it can't loop (edge-triggered by the button), like a real FF9 lever. `trigger = "walk"` auto-pops
  on tread (flag-gated for loop-safety; `once` true/false). Movement locks while the menu is open.

### Added — modern Field Editor look
- The form-based editor (`ff9mapkit edit`) now ships a cohesive theme: a flat `clam`-based palette
  that **matches your Windows light/dark setting** (with a safe light fallback), Segoe UI typography,
  an accent on the primary actions (Save / Build & Test), roomier tree rows, and a colour-tagged
  console log. No new dependency — the palettes + OS probe are pure-stdlib (`editor/theme.py`).

### Changed — provenance: the repo ships no Square Enix game data
- The blank field, exit-region template, and binary test fixtures are no longer committed. They are
  regenerated from the user's **own** FF9 install by the new **`ff9mapkit extract-templates`**
  command, into a local (gitignored) cache. The repo/wheel ship only our copy/insert **patches**
  (our edits + copy offsets) and a SHA-256 manifest — never game bytes. Verified airtight: no patch
  insert run ever duplicates a run in the source field; a built wheel contains zero game bytes.
- `doctor` now reports whether templates are extracted; the byte-level test suite skips cleanly (with
  a pointer to `extract-templates`) when they aren't, so a fresh clone still runs the pure-logic
  tests offline. See [`docs/PROVENANCE.md`](docs/PROVENANCE.md).

Toward the first public **1.0**, remaining:
- Gallery screenshots (`docs/gallery/`).

## [0.9.3] — feature-complete, in-game-verified

The full custom-field pipeline, proven end to end in real gameplay. See
[`docs/FEATURES.md`](docs/FEATURES.md) for the complete capability list and
[`docs/TECHNICAL.md`](docs/TECHNICAL.md) for how the hard parts work. Highlights:

### Fields & camera
- Mint brand-new fields on a **stock Memoria** install (no engine fork).
- BG-borrow and fully-editable custom scenes.
- **Import / fork any of ~670 real fields** — camera, walkmesh, art, and (extracted from the script)
  exits, encounters, field BGM, and movement tuning.
- Author **any camera angle** from scratch; scrolling fields; multi-camera switch zones.

### Walkmesh & art
- Hand-model in Blender or import a real walkmesh; reshape multi-floor forks (seam-preserving).
- Pixel-accurate paint guide; depth layers; foreground occlusion; light/shadow blend layers.
- Build-time validation: reachability, content-on-mesh, near-edge, zero-area tris, seams, layer aspect.

### Content & scripting
- NPCs, custom dialogue, gateways, encounters (+ battle music), events (chests/gil/flags),
  story branching, and cutscenes (narration + actor walk/turn/emote/teleport). Save-persistent flags.

### Front-ends & engineering
- CLI, Blender add-on, form-based logic editor, build GUI; two-file (scene/logic) authoring.
- Byte-exact codecs (`.eb` / `.bgi` / `.bgx` / `.mes`); 254 kit + 47 Blender offline tests;
  opcode + projection math baked from Memoria source.

### Notes
- `0.9.x` unified the CLI and Blender add-on versions; the CLI was previously `0.1.0`.

[1.0.0b17]: https://github.com/GameJawnsInc/Dream-World-IX/compare/v1.0.0b15...v1.0.0b17
[1.0.0b2]: https://github.com/GameJawnsInc/Dream-World-IX/compare/v1.0.0b1...v1.0.0b2
[1.0.0b1]: https://github.com/GameJawnsInc/Dream-World-IX/releases/tag/v1.0.0b1
