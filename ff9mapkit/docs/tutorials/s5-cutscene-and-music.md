# S5 — A cutscene and music

```toml
[tutorial]
track = "S"
step = 5
builds_on = ["s4-story-flags"]
goal = "An entry cutscene that plays once, over a music pick of your own."
requires = ["game", "gui", "assets", "engine-bundle"]

[[tutorial.ui]]
label = "Play once"
widget = "form:cutscene.once"

[[tutorial.ui]]
label = "Requires beat"
widget = "form:cutscene.requires_scenario"

[[tutorial.ui]]
label = "Then set beat"
widget = "form:cutscene.set_scenario"

[[tutorial.ui]]
label = "Field BGM song id"
widget = "form:music.song"

[[tutorial.ui]]
label = "File (custom track)"
widget = "form:music.file"

[[tutorial.ui]]
label = "Suggest a test room…"
widget = "import_field.rooms_btn"
```

A **cutscene** is a list of steps that run in order while the player can't move. This step adds a
short one, plus music for the field.

**Starting from:** any one deployed room of the build. To start fresh, fork a suggested room
(**Suggest a test room…**) and deploy it ([S1](s1-fork-and-deploy.md)). As in S4, a fresh room won't
be part of the S7 campaign unless you connect it.

## 1. A scene on entry

Open **Fields ▸ Cutscene**. A field with no scenes shows a short guide with an **Add a scene** button.
Press it, and your new scene appears in the list on the left. Its settings open too, so you can name it:

![The Cutscene tab — the scene list, the row for the people in the scene, and a step open for editing](../../../docsite/assets/shots/editor-cutscene_mist.png)

First, put the player in the scene. The row above the steps reads *Nobody is in this scene (narration
only).* Pick **The player** from **Add someone…** in that row. This matters because the room is a
verbatim fork, and a verbatim fork skips a scene with nobody in it. The **Problems** column on the
right warns you if that happens.

The new scene already has one step, the line *A new scene.* Click its **pencil**, write your first
line over it, and press **Apply**. Then press **＋ Step** and add two more steps. For each, choose what
the step **Does**, fill in the box under it, and press **Apply**:

1. **Wait** — a pause in frames. 30 is about one second.
2. **Say a line** — a line of dialogue. The scene waits until the player closes the window.

After you add a step, the editor stays open, ready for the next one. **＋ Step** inserts after the
selected row, so you can go back and add a line in the middle. Each row has buttons too: the
**pencil** opens the step and closes it again, **↑ ↓** move it, **⧉** duplicates it and **✕** removes
it. The preview under a line shows where it will break on the FF9 screen.

In **Settings**, above the steps, leave **Play once** checked. The scene then plays only once per
save. It uses a story flag the Workspace picked for you, like S4's chest.

Deploy, press **~ → Reload field**, and let the room load. **What you should see:** the party stops,
the lines play in order, and control returns. On a second visit the scene doesn't play.

The flag is in your save, so deploying again does not clear it. To watch the scene again while you
work on it, do one of these:

- Load a save from before the scene.
- Clear the flag in **~** → **Flags**: type its number in **Bit** and press **Set 0**. The number is
  **Once-flag override** in the scene's **Settings**, under **Advanced options**.
- Uncheck **Play once** until you are done.

A scene can also move people. Add an NPC with **Add someone…**, or name them in a step's **Who** box;
**Apply** then adds them to the scene. They can walk, turn and speak. These help you check it:

- The **Stage** under the steps draws the room's walls and every walk. It stays folded until a step
  moves or turns someone. Press its header to open it yourself.
- **Check staging**, in the right column, warns about a walk that would stall the scene.
- **▶ Storyboard** steps through the scene one moment at a time.

A field can hold several scenes, each for its own point in the story, which FF9 counts as a number
called the story beat. In **Settings**, **Requires beat** sets the beat a scene waits for, and
**Then set beat** moves the story on when it ends. This needs a field you author yourself or a
re-authorable fork. A verbatim fork plays only its first scene with people in it, and the **Problems**
column marks the rest.

## 2. Field music

Select **Music** under the field in the tree. The form sets the field's background music (BGM):

- **Field BGM song id** — any of FF9's tracks. **Browse…** lists them by name. The track starts when
  the player enters and resumes after battles. **~ → Reload field** picks up a change.
- **File (custom track)** — your own audio file, such as wav, mp3 or ogg. Leave the song id blank, or
  the file is ignored. The build converts the file with `ffmpeg`, which you need to have installed.
  The game loads custom audio at startup, so relaunch it to hear the track.

On a verbatim fork, either one **replaces the donor's own music**, so it works only in a room that had
a track of its own. About half the suggested rooms are silent or choose their music in script. For
those, **Check** reports that the donor has *no replaceable field BGM*, and the build stops. Take
the music out again, then try this step in a room that plays music, or in a field you author yourself.

Deploy, then reload, or relaunch for a custom file. **What you should hear:** your track, under the
scene.

## Next

- [S6 — Random encounters](s6-encounters.md).
- Every kind of step, scenes with a cast, and story beats:
  [`[cutscene]`](../FORMAT.md#cutscene--cutscene-optional). Music: [`[music]`](../FORMAT.md#music-optional).
