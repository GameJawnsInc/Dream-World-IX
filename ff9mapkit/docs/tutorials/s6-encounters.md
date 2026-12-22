# S6 — Random encounters

```toml
[tutorial]
track = "S"
step = 6
builds_on = ["s5-cutscene-and-music"]
goal = "Random battles in your field — choose what spawns and how often, and win one."
requires = ["game", "gui", "assets", "engine-bundle"]

[[tutorial.ui]]
label = "Battle scene"
widget = "form:encounter.scene"

[[tutorial.ui]]
label = "Frequency (0-255)"
widget = "form:encounter.freq"

[[tutorial.ui]]
label = "Battle music id"
widget = "form:encounter.battle_music"

[[tutorial.ui]]
label = "Suggest a test room…"
widget = "import_field.rooms_btn"
```

This step adds random battles. It uses the Goblin and Fang fights from Evil Forest, which a starter
party can win.

**Starting from:** a re-authorable fork. The rooms from S1–S5 are **Verbatim** forks, which run the
real field's own script. On those, the **Encounter** section only sets the battle music, any battles
the donor had still play, and **Check** says so. To add battles, make a third room:

1. On **Fields ▸ Import**, pick a suggested room (**Suggest a test room…**).
2. Set the fork mode to **Re-authorable — editable content; you rebuild the logic (advanced)**.
3. Give it its own **Field id:** (say `4202`) and **Name (optional):** (say `MYROOM3`).
4. Import it and deploy it at its own id ([S1](s1-fork-and-deploy.md)).

A New Field ([tutorial 03](03-original-art-field.md)) works too. To make the room part of the build,
add a gateway from it to one of your other rooms and one back, as in [S3](s3-gateways.md). S7 then
packages all three.

## 1. Arm the field

In the Editor, open the **Encounter** section. If the donor room had random battles, a re-authorable
fork brings them along and the section is already filled in. Change it to these values:

![The encounter form — battle scene by name, frequency, battle music](../../../docsite/assets/shots/editor-encounter_mist.png)

- **Battle scene** — which monsters appear: an id or a `BSC_` name. **Browse…** lists them. Use
  `BSC_EF_R007`, the Evil Forest fights.
- **Frequency (0-255)** — how often walking starts a battle. The default, 255, is very often. FF9's
  own rooms mostly use 40 to 120, and `64` is the most common.
- **Battle music id** — leave it blank for the normal battle theme. The music belongs to the battle
  scene, so a value here also applies in the real Evil Forest while your mod is installed.

In the app, **The fight** card under the form fills with a picture of the battle. The screenshot was
taken without the game's art, so its card is still empty.

The build also adds the code that restarts the field after a battle. Without it, the game would
freeze when the battle ends.

## 2. Verify in-game

Deploy, then relaunch the game. The battle music is saved in `BattlePatch.txt`, even when you leave
the box blank, and the game reads that file only at startup. Warp to the room and walk around.

**What you should see:** after some walking, a battle starts against Goblins or Fangs. Win it, and you
return to the room, can walk again, and hear the field music resume.

A starter party wins these fights one at a time, but the damage adds up. Heal between battles when you
test at 255, or a long run of them can end in a Game Over.

If battles come too often or too rarely, change **Frequency**, deploy, and press **~ → Reload field**.
The chance of a battle builds up as you walk, so a small change is hard to notice: `64` gives a little
over twice the walking time between battles that 255 does.
You need another relaunch only if you change the battle scene or its music.

## Next

- [S7 — Package a campaign](s7-package-a-campaign.md).
- Using several battle scenes: [`[encounter]`](../FORMAT.md#encounter-optional). Music for one battle:
  [`[[battle_bgm]]`](../FORMAT.md#battle_bgm-optional-array-of-tables). Tuning enemies:
  [BATTLE_DESIGN.md](../BATTLE_DESIGN.md).
