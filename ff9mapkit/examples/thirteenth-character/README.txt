THE 13th PLAYABLE CHARACTER — in-game proof recipe
==================================================

What this proves: a genuine NEW engine CharacterId (id 12) — a party member ALONGSIDE all 12 canon
characters — authored purely as data (CSV rows + a DictionaryPatch name + a minted model + field
bytecode), ZERO engine DLL. "Iviv" is its OWN roster slot with its OWN name, stats, and — with
custom_battle_model = true — its OWN independent battle model.

The whole character is one block in iviv.field.toml:

    [[playable]]
    name = "Iviv"
    borrow = "vivi"             # clone Vivi's stats / command kit as the starting point
    recruit = true              # join the party at field load
    custom_battle_model = true  # mint an INDEPENDENT, editable copy of Vivi's battle model, bound to Iviv
    custom_battle_anims = true  # ALSO give that model its OWN independent, editable battle ANIMSET
    stats = { magic = 40 }

custom_battle_model mints Vivi's battle model as a NEW GEO (id 6100, GEO_MAIN_B0_M100) at
Models/2/6100/, gives Iviv its own CharacterSerialNumber (19) + BattleParameters row using that GEO,
and reuses Vivi's battle animations (they bind by bone name). So Iviv starts looking like Vivi but is a
SEPARATE model — reshape/recolor Models/2/6100/6100.fbx in Blender (ff9mapkit model-gltf 6100 -> edit ->
model-import) to make it truly yours, and Vivi (id 5415) is never touched.

custom_battle_anims goes one step further: the 34 battle motions (idle / attack / cast / hit / ...) are
attached BY NAME, and a name's own token decides which folder its clip loads from — so simply reusing
Vivi's names would share Vivi's clips (editing them would change Vivi too). With this flag the kit ships
faithful copies of Vivi's 34 clips under Iviv's OWN model — Animations/6100/<key>.anim — and registers
them (3DModelAnimation lines) + re-points Iviv's BattleParameters row to the new names. They play
identically to Vivi UNTIL you edit them; editing any Animations/6100/*.anim (or the Blender clip loop)
changes only Iviv. Vivi's own Animations/5415/ is never written. (Trance animations stay shared in v1.)

    EDITING Iviv's animations in Blender (the donor is NEVER touched) — `ff9mapkit playable-anims`:
      ff9mapkit playable-anims iviv.field.toml                          # INFO: the loop + the motion->key table
      ff9mapkit playable-anims iviv.field.toml --export iviv_anims.glb  # NAMED Actions: 23_attack, 27_cast, ...
      # open iviv_anims.glb in Blender — the Action list reads "00_idle / 23_attack / 27_cast / ..." (not raw
      # numbers). Scrub the motion you want unique, edit a pose, export the .glb.
      ff9mapkit playable-anims iviv.field.toml --edit iviv_anims.glb --deploy <game>\FF9CustomMap
      # -> writes ONLY Iviv's Animations/6100/ (edited motions spliced, the rest faithful); RELAUNCH + fight.
    (Or hand-edit a shipped clip's JSON directly at Animations\6100\<key>.anim and relaunch — same effect.)
    NOTE: `playable-anims --edit --deploy` is the QUICK loop (edit live, iterate fast) but is WIPED by the next
    field/campaign re-deploy. To make the edits PERSIST, set `anim_edits = "iviv_anims.glb"` in the [[playable]]
    block (drop the edited .glb next to iviv.field.toml) — the BUILD then ships them every deploy.

A SECOND CHARACTER, A KIT OF THEIR OWN, AND A SCRIPTED ABILITY
--------------------------------------------------------------
The same file defines more than Iviv:

  * STEINIV — a second playable on a different rig: [[playable]] id = 13, borrow = "steiner", recruited
    ALONGSIDE Iviv. The kit allocates it distinct bands (preset 21, its own command, ability 193), so two
    custom characters coexist.
  * CUSTOM COMMANDS — [playable.abilities.command1] mints a brand-new battle command per character:
    Iviv's "Spark" (Blizzard + Cure + two custom spells) beside a stock "White Magic", and Steiniv's
    "Rune" (the custom sword skill "Iron Edge", cloned from Beatrix's Flare Sword).
  * CUSTOM ABILITIES — "Voltflare" (a Thunder spell cloned from Fire: inflicts Silence, costs 0 MP through
    an `effect` formula) and the SCRIPTED "Soul Leech": `script = { template = "drain_hp" }` deals magic
    damage AND heals the caster. That is a new battle formula no data edit can express, so the BUILD
    COMPILES A SCRIPTS DLL (StreamingAssets/Scripts/Memoria.Scripts.<mod folder>.dll). It needs a C#
    compiler at build/deploy time, and the DLL loads once at the title screen -- RELAUNCH FF9 to pick it up.

DEPLOY
------
In the Workspace: Field > Open Field... and pick iviv.field.toml. A bundled example opens read-only, so copy
it to a folder of your own first (the banner says so; the Cutscene tab's "Copy to a folder of mine..."
button makes the copy and opens it). Then Play > Build & Deploy: pick "Deploy at its own id" and press
Build / Deploy (F9).

From the command line, at the repo root (without --apply it is a dry run that prints the plan):

    ff9mapkit deploy ff9mapkit/examples/thirteenth-character/iviv.field.toml --id 4813 --apply

Pass --id 4813, the field's own id: without it the field goes to a different place than the steps below
expect. That deploys field 4813 into the shared mod folder (FF9CustomMap unless --mod-folder) and copies
the id-12/13 BaseStats.csv + CharacterParameters.csv + CommandSets.csv + BattleParameters.csv rows, the
CharacterDefaultName lines, the custom commands/abilities, the Scripts DLL, the minted Models/2/6100/ FBX,
and -- with custom_battle_anims -- the Animations/6100/ clips + their 3DModelAnimation lines, all
reversibly. The 3DModel/3DModelAnimation registrations, the Scripts DLL and the CSV rows are read at
LAUNCH, so everything here needs a relaunch to take effect.

TEST (the order matters)
------------------------
1. RELAUNCH FF9. The new CharacterParameters/BaseStats rows and the CharacterDefaultName directive load
   at STARTUP / New-Game init — the menu's "Reload field" will NOT pick them up (it only re-reads the field's
   .eb/.mes/scene/walkmesh). The deploy prints a "RELAUNCH to apply" reminder for exactly this.
2. NEW GAME. The engine builds the party with id-12 present (FF9Play_Init allocates a PLAYER for every
   loaded CharacterParameters row, so shipping an Id=12 row is what brings Iviv into existence).
3. ~ -> "Warp to field" -> 4813. Main_Init runs B_PARTYADD(12) and (13) on load -> Iviv and Steiniv join.

VERIFY (the three proofs)
-------------------------
A. APPEARS  — open the party menu. Iviv is its OWN member (Vivi's look, the name "Iviv", Magic 40).
              Open Equip/Status/Ability on Iviv — all should render.
B. FIGHTS   — walk around; this room has random battles (Evil Forest, weak). Iviv fights in the ATB
              line with its own name + commands (Spark, White Magic; Steiniv's Rune). Cast Soul Leech:
              the enemy takes damage and Iviv heals by the same amount (the Scripts DLL at work).
C. SAVES    — step on the save point (the "!" bubble), Save, then reload that save from the title.
              Iviv must still be in the party (it persists via Memoria's MemoriaExtraData block).

DO NOT open the in-game name-entry / rename screen for Iviv — that engine screen has a hardcoded < 12
reseed that would overwrite Zidane's name (a documented caveat; the name comes from the DictionaryPatch,
so there is no reason to open it). In FIELDS the engine renders only the party LEADER, so Iviv shows in
the MENU and BATTLE, not as a walking follower — that is expected, not a bug.

If any step fails, capture a few seconds of video of the failing step and report it — that is the fastest
way to pinpoint a coordinate/UI issue.

REVERT
------
The deploy prints the path of its undo script, revert_deploy_4813.py -- run it with `py <that path>`.
