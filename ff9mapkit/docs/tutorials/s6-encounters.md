# S6 — Random encounters

```toml
[tutorial]
track = "S"
step = 6
builds_on = ["s5-cutscene-and-music"]
goal = "Random battles in your field — choose what spawns and how often, and win one."
requires = ["game", "gui", "assets"]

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

This step arms random encounters, using the weakest battle pool in the game so a starter party
can win.

**Starting from:** a room that runs the kit's own script, not the donor's. The rooms from S1-S5
are **Verbatim** forks, which ship the real field's script whole: on them the **Encounter** section
only sets the battle music, the donor's own battles (if any) still play, and **Check** says so. To
add battles, fork a vetted room (**Suggest a test room…**) on **Fields ▸ Import** with the fork mode
set to **Re-authorable — editable content; you rebuild the logic (advanced)**, give it its own
**Field id:** (say `4202`) and **Name (optional):** (say `MYROOM3`), and deploy it at its own id
([S1](s1-fork-and-deploy.md)). A New Field ([tutorial 03](03-original-art-field.md)) works too.
To make it part of the build, give it a gateway to one of your other rooms and one back, as in
[S3](s3-gateways.md); S7 then packages all three.

## 1. Arm the field

In the Editor, open the **Encounter** section. A re-authorable fork brings its donor's own
encounter with it, if the donor had one, so the section may already be filled in; change it to
the values below:

![The encounter form — battle scene by name, frequency, battle music](../../../docsite/assets/shots/editor-encounter_mist.png)

- **Battle scene** — which monsters spawn: an id or a `BSC_` name; **Browse…** lists them.
  `BSC_EF_R007` is Evil Forest's pool — the first and weakest battles in FF9.
- **Frequency (0-255)** — how often walking triggers a battle. The default 255 triggers very
  often; `64` is a low rate.
- **Battle music id** — blank keeps the normal battle theme. A value is set on the battle
  scene, not the room, so it applies wherever that scene is fought in your mod — including the
  real Evil Forest, while the mod is installed.

One thing the form does silently but is worth knowing: adding an encounter also adds the
**after-battle re-entry handler** the field needs — without one, a field freezes when the battle
returns.

## 2. Verify in-game

Deploy, **~ → Reload field**, and walk. (If you set a **Battle music id**, relaunch the game once:
that line goes into `BattlePatch.txt`, which the game reads only at startup.) **What you should see:** within a stretch of walking, a battle
starts against Evil Forest monsters; win it, and the party returns to the room, walkable, with
the field music resumed.

If battles trigger too often or too rarely, adjust **Frequency** — one change, one deploy, one
walk: the S2 loop.

## Next

- [S7 — Package a campaign](s7-package-a-campaign.md).
- Scene pools, per-scene boss music, battle tuning: [`[encounter]`](../FORMAT.md#encounter-optional)
  · [`[[battle_bgm]]`](../FORMAT.md#battle_bgm-optional-array-of-tables) ·
  [BATTLE_DESIGN.md](../BATTLE_DESIGN.md).
