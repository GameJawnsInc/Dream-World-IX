# Troubleshooting

This page covers the most common failures as **symptom → cause → fix**. If you haven't set up yet,
start with [`SETUP.md`](../../SETUP.md); for what's stock vs. enhanced engine behavior see
[`ENGINE.md`](ENGINE.md); for the "ships no game data" guarantee see [`PROVENANCE.md`](PROVENANCE.md).

> First stop for almost anything: in the Workspace, **Settings** ▸ **Setup & health…**. It shows
> the kit version, whether UnityPy is present, the resolved game install, the mod root, whether
> templates are extracted, and the engine — most setup problems show up there immediately, as red
> rows to fix first. From a terminal, **`ff9mapkit doctor`** prints the same checks.

---

## Setting up

### The Workspace won't open

**Symptom.** Nothing happens when you open **Dream World IX (Workspace)**, or it reports a missing
dependency.

**Cause.** The installer didn't finish (it needs an internet connection on first run to download
Python and the toolkit), or — for a pip install — the `gui` extra (PySide6) is missing.

**Fix.** Re-run `DreamWorldIX-Setup.exe`; it upgrades or repairs in place. For a pip install, add
the extra and launch the entry point:

```powershell
py -m pip install "ff9mapkit[gui]"
ff9mapkit-workspace
```

From a source checkout: `pip install -e ".[gui]"`, then `py apps\ff9_workspace.pyw`
(`--smoke` runs a headless self-check). If it opens and then disappears, see
[The Workspace closed by itself](#the-workspace-closed-by-itself).

---

### FF9 install not found

**Symptom.** **Setup & health** shows the game install in red, or the Home checklist's first row
won't tick.

**Cause.** The kit couldn't find FF9 at any of the places it looks.

**Fix.** Press **Locate game…** and pick your `FINAL FANTASY IX` folder — the one containing
`FF9_Launcher.exe` and a `StreamingAssets` directory. The choice is remembered (in
`~/.ff9mapkit.toml`). Both the **Steam** and **GOG** builds are supported; the **Microsoft Store**
build is **not moddable**.

The kit resolves the install in this order: the `--game "<path>"` command-line flag, the
`$FF9_GAME_PATH` environment variable, `game_path = "..."` in `~/.ff9mapkit.toml`, then
auto-detection — the per-game **Steam and GOG registry keys** (the same keys Memoria reads), a scan
of Steam's `libraryfolders.vdf` for every Steam library, then the common install folders
(`Program Files (x86)\Steam\...`, `D:\SteamLibrary\...`, `C:\GOG Games`, `D:\GOG Games`, GOG Galaxy).

---

### Templates not extracted

**Symptom.** **Setup & health** (or `ff9mapkit doctor`) reports the base templates as not extracted, or a
build or import says to run `extract-templates`.

**Cause.** The kit ships **no Final Fantasy IX game data**. A handful of base assets (the blank field
every build starts from, the exit-region template, test fixtures) are *derived* from your own
install and must be regenerated once.

**Fix.** **Setup & health** ▸ **Run setup** (or the Home checklist's **Run setup…**) detects the
install, remembers it, extracts the templates, and reports the engine. From a terminal,
`ff9mapkit setup` does the same. The templates go to a per-user folder on an installed kit; only a
source checkout writes them inside the kit, and if that location is read-only, point
`$env:FF9MAPKIT_DATA` at a writable folder for the kit's data first. See [`PROVENANCE.md`](PROVENANCE.md) for the patches-not-bytes
mechanism.

---

### Importing, models, or battles say "needs UnityPy"

**Symptom.** Forking a field, browsing models, forking a battle (or the matching commands —
`import`, `list-fields`, `battle-import`, `export-art`, the `model-*` and `world-*` extraction
commands, …) prints *"needs UnityPy (pip install UnityPy) + your FF9 install."*

**Cause.** Everything that reads FF9's `p0data*.bin` asset bundles needs **UnityPy** and a
**detected FF9 install**. The Windows installer includes UnityPy; a pip install needs the `assets`
extra.

**Fix.** Check the UnityPy and game-install rows in **Setup & health**. For a pip install:
`py -m pip install "ff9mapkit[assets]"`. If UnityPy is present but the game still isn't found, see
[FF9 install not found](#ff9-install-not-found).

---

## In the game

### Black screen on a custom field

A custom field that registers but renders nothing (or shows an invisible player) almost always has
one of three causes.

**(a) The field's `area` is outside 10–99.** The background loader builds the scene name as
`"FBG_N" + area` and reads exactly **two characters** of the area, so single-digit areas (0–9)
black-screen and a three-digit area loads another area's art. A kit build refuses both (`[field]
area must be …`), so you meet this only with a field made or edited outside the kit's checks.

> **Fix.** The `area` must be **10–99**: the **Area (10–99)** box in the **New Field** dialog, or **Area**
> in the field's form on the Editor (from a terminal: `ff9mapkit new MY_ROOM --area 11`).

**(b) A global EventDB id collision across stacked mod folders.** The engine's registries are merged
across every mod folder, so a custom id reused in another folder collides — one field then loads a
**null `.eb`** (black screen / invisible player). Diagnose by searching **each stacked folder's**
`DictionaryPatch.txt` for the id — check every folder listed in `Memoria.ini [Mod] FolderNames`:

```powershell
Select-String "FieldScene <id>" "<game>\*\DictionaryPatch.txt"
```

> **Fix.** Give every custom field a **globally distinct id** (**Field ID** in the field's form), even
> across stacked folders. Custom ids are **4000–9899, avoiding 9000–9012** (the engine's world-map
> slots; a build refuses them). Reach a field with the ~ → Warp menu or via a gateway. (See
> [`GLOBAL_RESOURCES.md`](GLOBAL_RESOURCES.md) for the id namespace and the global-id rule.)

**(c) A field id above 32767.** The engine's `fldMapNo` is an **Int16** (max **32767**). A higher id
registers but is unreachable, and an out-of-range id can break the whole `DictionaryPatch.txt` parse.
A kit build refuses such an id.

> **Fix.** Keep ids within the Int16 range — the custom band is **4000–9899** (avoiding 9000–9012),
> with **30000–32767** reserved for dev scratch.

---

### After-battle softlock

**Symptom.** A random encounter ends, but control never returns — the screen sits and nothing
resumes.

**Cause.** The field is missing an entry-0 **tag-10 "Main_Reinit"** routine. After a battle the
engine suspends field objects and relies on that routine to fade back in and re-enable movement; a
field cloned from a cutscene field often lacks one.

**Fix.** The kit **emits a Main_Reinit automatically** for any field with encounters, so this only
bites when you hand-author bytecode or splice a script outside the normal build. Use the kit's build
path (or a fork mode that carries the real script) rather than hand-rolling the entry table.

---

### A forked room's background is scrambled

**Symptom.** The people and the floor are fine, but the background is cut into strips in the wrong places.

**Cause.** The room was forked with Moguri Mod installed and is playing without it, or the other way round. The two
pack their background art differently, and the game reads every room one way.

**Fix.** Fork the room again on the install you play it on, then move your changes across. The deploy warns about
this. To share rooms with everyone, see [S7](tutorials/s7-package-a-campaign.md#3-package-a-zip).

---

### A box says "Error Env Play()" when you enter a room

**Symptom.** Right after **~ → Warp to field**, a box reads `Error Env Play() Slot=0` (or `Slot=1`), and you
can't move until it closes.

**Cause.** It is a message FF9's own developers left in the room scripts, and a verbatim fork keeps it. The room
you left was still playing its background sound. An ordinary door stops that sound first; a warp doesn't.

**Fix.** Press Confirm, and the room carries on. Nothing is broken, and players who use the doors don't see it.

---

### Wrong dialogue but correct behavior — or a "(saved)" edit that still shows the old line

**Symptom.** A field plays its logic correctly (right doors, right events) but shows the **wrong
text** — often another field's lines. Or: a verbatim fork's dialogue was rewritten in the Workspace
**Script** panel, the edit shows **"(saved)"**, but the game still speaks the old line.

**Cause.** Two independent gaps sit between a saved edit and the screen:

1. **The edit isn't deployed yet.** A Script-panel rewrite is recorded in the field's `field.toml`
   (as a `[[logic_edit]]`); the GUI save does **not** touch the `.mes` — the build rewrites it. An
   **~ → Reload field** *without* a redeploy just re-reads the stale `.mes`.
2. **Text-block shadowing.** A field reads dialogue from `field/<text_block>.mes`, and the engine
   serves that block from the **highest-priority** folder in `Memoria.ini FolderNames`. A field
   with no text block set uses its own id, and a fork keeps its donor's real block; if a
   higher-priority folder (a churned `FF9CustomMap`, a leftover prior-journey folder, …) also
   defines the same block, it **shadows** the edit — the engine shows *that* folder's old text.
   (The *flags* are still correct, which is why the behavior looks right. The same gotcha hits
   `[[on_entry]]` lines.)

**Fix.**

1. **Rebuild + redeploy, then reload.** **Play ▸ Build & Deploy** → **Build / Deploy** (or **F9**)
   — for a campaign or journey, deploy it from the same tab with its `campaign.toml` /
   `journeys.toml` open — then **~ → Reload field** (or relaunch). From a terminal:
   `ff9mapkit deploy-campaign <campaign.toml> --apply` / `ff9mapkit deploy-journey <journeys.toml> --apply`,
   or `ff9mapkit deploy <field.toml> --id <id> --apply` for one field.
2. **Clear the collision.** The durable fix is a block that belongs to nobody. A
   field with no text block set derives one from its own **Field ID** and auto-registers it, so the
   usual answer is to **empty the Text block box** in the field's form (in the file, delete the
   `text_block` key):

   ```toml
   [field]
   id = 30250               # text_block derives to 30250 and is auto-registered
   ```

   > **Do NOT "pin a real `MesDB` id no higher folder defines"** — that was the old advice and it is what
   > put custom dialogue on Ice Cavern and Lindblum Castle. Every one of the 64 real blocks is owned by a
   > real location, and the base game is part of the engine's **cumulative** text merge, so writing to a
   > real block overwrites that location's own dialogue even with no stacked folder involved. "Arbitrary
   > ids don't load" is also no longer true: `register_text_block` emits a DictionaryPatch `MessageFile`
   > line that registers any id, no engine rebuild.

   A **fork is the exception** — it keeps its donor's real block, which is required, not merely allowed
   (voice-acting clips resolve off the same mesID, as does the dual-language remap).

   For the cross-folder half you may also deploy your folder higher in `FolderNames`, or remove the higher
   folder's copy of the block. When you reorder by hand, edit **both `[Mod] FolderNames` and
   `[Mod] Priorities`** to the same order (see the rule below).

   > **Relaunch is needed for a REGISTRATION change, not a CONTENT change.** Adding or re-pointing a
   > `MessageFile`/`FieldScene` line in `DictionaryPatch.txt` (a new id, a changed mesID, a renamed FBG)
   > needs a relaunch — `DataPatchers.Initialize()` runs once at process start behind an `_isInitialized`
   > guard. Editing dialogue *inside* an already-registered block does **not**: ~ → Reload picks it up
   > (in-game proven 2026-07-18).
   >
   > **Exception — `[LOADMES=...]` includes.** A shared `.mes` pulled in by a `[LOADMES=NAME]` tag is
   > memoized in `FF9TextTool.sharedTexts` for the whole process and never invalidated, so editing the
   > INCLUDED file needs a relaunch. Editing the including field's own `.mes` does not.

The deploy step guards this: `deploy_field` **and** `deploy_campaign` / `deploy_journey` run the
text-block **shadow check** and print a `TEXT SHADOWED: …` warning that names the blocking folder
and a safe alternative block; the Script panel also flags a dialogue edit on any real game block
(a field's own id is safe; a real block's text overwrites that place's dialogue). To diagnose directly from a terminal (advanced):

```powershell
py -c "from ff9mapkit.deploystack import check_text_block_shadow, shadow_warning; from ff9mapkit.config import find_game_path; print(shadow_warning(check_text_block_shadow(find_game_path(None), '<your-mod-folder>', <block>)) or 'clear')"
```

**Journey deploys are windowed against the sharper cross-campaign case.** A journey deploy
gives each campaign in the file **custom text blocks of its own** (each registered via a
DictionaryPatch `MessageFile` line), so two campaigns whose donors share a mesID no longer collide,
regardless of `FolderNames` order. If `deploy-journey` still stops with `TEXT-BLOCK COLLISION`, an earlier
build left files in a campaign: delete the `dist` folder of each campaign it names and deploy again.

---

### A door, a scene or a save point doesn't lead back to the hub

**Symptom.** A gateway with `to = "hub"` stays shut, a last scene with `then_warp = "end"` ends where it
is, or a save point has no *Go home* row. Or the hub offers *Begin* for a story you were just in.

**Cause.** These ways home open only for a player who picked the story in the hub. A player who got into
the room with **~ → Warp to field**, by a New Game of that campaign alone, or with a save from before the
hub had the story, is in none of its stories as far as the hub knows.

**Fix.** Warp to the hub (its field id is 4600, unless you chose another), talk to whoever has the menu
there, and pick the story. If the story is not in that menu, deploy the whole journey again: that puts in
the row and the rooms it leads to.

---

### A `Memoria.ini` `FolderNames` edit keeps reverting

**Symptom.** A hand edit to `FolderNames` looks fine, then silently reverts the next time the
launcher is started.

**Cause.** The Memoria **Launcher** treats `[Mod] Priorities` as the **master** mod order: when it
starts, it builds its mod list in `Priorities` order and **rewrites `FolderNames` from that list**
(`Memoria.Launcher/MainWindow_ModManager.cs`, `LoadModSettings`/`UpdateModSettings`). It does so again
whenever something is changed in it, so a launcher that was open during your edit puts its own list back.
The stock ini comment calling `Priorities` "only a hint" is wrong.

**Fix.** **Any hand edit that adds to or reorders `FolderNames` must edit BOTH keys — same
entries, same order — with the game *and* the launcher closed.** `Priorities` may additionally
list mods you have disabled in the launcher; leave those entries where they are. (Kit tools that
write `Memoria.ini` follow this rule via `ff9mapkit.coop.mod_order_updates`.)

For a mod folder that you deploy with the kit you don't have to: the deploy puts it in, both lines, and its
undo takes it out again ([CLI.md](CLI.md#the-mod-list)).

---

### Changes aren't showing up in-game

**Symptom.** You redeployed, but the field looks unchanged.

Check first that the game loads the mod folder it went into: in the Memoria launcher, under
**MODS ▸ Installed Mods**, the folder has to be ticked. Every deploy ticks it, but not when it was told
`--no-mod-list` or could not write `Memoria.ini`; then the end of its output says what to do. When another
mod folder has the same room, the one that stands higher in that list is shown.

**Cause.** Most edits to the *current* field can be hot-reloaded, but some changes are only read at
startup.

**Fix.** With the bundled custom engine, press **~ → Reload field** — it re-reads the current field's
`.eb`/`.mes`/scene/walkmesh/art from disk, no relaunch.

**Relaunch the game** only when ~ Reload can't pick a change up:

- the **first deploy into a mod folder** that the game did not load yet (the deploy switches it on in
  the game's mod list, and says so),
- the **first deploy of a new id** (it has to register its `DictionaryPatch.txt` line),
- a **`BattlePatch.txt`** change (battle tuning / per-encounter BGM),
- **start-state CSVs** or **`TextPatch.txt`** item names (read at startup / New Game),
- an **engine DLL rebuild**.

> **Note.** The **debug menu (~) needs the bundled custom engine** — it ships in the public engine
> bundle (`dwix-custom-memoria-*.zip`, installed by the Windows installer, by **Setup & health…** ▸
> **Install engine patches…**, or by `ff9mapkit setup --install-engine <zip>`; all back up the stock
> DLLs automatically), but it is
> not part of **stock** Memoria. On a stock install, reach a custom field through a **gateway** from
> a field you can already walk to, or by wiring it to **New Game**. See [`ENGINE.md`](ENGINE.md) for
> what's stock vs. enhanced.

---

---

## The Workspace

### The Workspace closed by itself

**Symptom.** The Workspace window vanished mid-session, with no error message.

**Cause.** Usually a crash inside Qt or PySide (native code). The Workspace runs without a console, so
there is nowhere on screen for the error to go.

**Fix.** Each session writes a crash log to `%LOCALAPPDATA%\ff9mapkit\logs\` (on macOS
`~/Library/Application Support/ff9mapkit/logs/`, elsewhere `~/.local/share/ff9mapkit/logs/`). Open the
newest `workspace-<date>-<time>-<pid>.log`. It names the Python line each thread was on when the app
died, plus any error the app hit and carried on from. A session that ends normally closes its log with a
`clean exit` line, or deletes the log when nothing happened. A file without that line is the session
that died. Attach that file when you report the crash, and say what you clicked just before.

---

## Command line and development

### `ff9mapkit: command not found` / `ModuleNotFoundError: No module named 'ff9mapkit'`

**Cause.** The console script isn't on your `PATH`, or the package was installed from the wrong
directory.

**Fix — you used the Windows installer.** Open a **new** terminal. The installer puts `ff9mapkit`
on your `PATH` (with `uv tool update-shell`), but that change only reaches terminals opened *after*
the install finished; a window that was already open never sees it. Don't switch to
`py -m ff9mapkit` instead: the installer's copy lives in its own uv tool environment, which `py`
does not reach (see [tutorial 01](tutorials/01-first-fork.md)). And most jobs don't need the
terminal at all: open the Workspace from Start menu ▸ **Dream World IX (Workspace)**.

**Fix — source checkout.** Install from the **package directory** (`ff9mapkit/`, where
`pyproject.toml` lives) — not the repo root:

```powershell
cd ff9mapkit
pip install -e .
```

If the `ff9mapkit` script still isn't found in a source checkout, the module form is identical
and always works when several Pythons are installed — run it from the kit root so the local
package shadows any other editable install:

```powershell
py -m ff9mapkit doctor
```

Python **≥ 3.11** is required (the kit uses stdlib `tomllib`).

---

### `save-edit` (or other save commands) fails

**Symptom.** A save command errors with *"save editing needs pycryptodome."*

**Cause.** FF9's `SavedData_ww.dat` is AES-encrypted; reading/writing it needs **pycryptodome**,
which the kit imports lazily. The Windows installer includes it; a pip install needs the `save`
extra.

**Fix.** `py -m pip install "ff9mapkit[save]"` (from a checkout: `pip install -e ".[save]"`).
(Inspecting a Memoria plaintext extra-save needs no crypto; only the encrypted container does.)

---

### `pytest` skips a bunch of tests

**Symptom.** Running the suite reports many **skipped** tests.

**Cause.** The byte-level (golden-master) tests need the derived base assets, which are skipped until
`extract-templates` has run. The **pure-logic** tests (camera math, the editor, packaging) always
run regardless.

**Fix.** Extract the templates once, then re-run:

```powershell
py -m ff9mapkit extract-templates
py -m pytest -n 6               # run from the ff9mapkit/ package dir
```

---

## See also

- [`SETUP.md`](../../SETUP.md) — install, first launch, a tour of the Workspace, the edit → deploy → play loop.
- [`KNOWN_ISSUES.md`](KNOWN_ISSUES.md) — known rough edges and engine limitations, when a symptom here doesn't match.
- [`ENGINE.md`](ENGINE.md) — what runs on stock Memoria vs. the bundled fork-fidelity patches.
- [`PROVENANCE.md`](PROVENANCE.md) — why the kit ships no game data and how `extract-templates` works.
- [`GLOBAL_RESOURCES.md`](GLOBAL_RESOURCES.md) — the id / flag / text namespaces and the global-id rule.
- [`CLI.md`](CLI.md) — the command-line reference.
