# Workspace map, snap surfaces, and the Qt trap table

Lookup detail for `working-on-the-ff9-workspace`. The narrative record is
`studies/gui-aesthetics/STATE.md` + memory `[[project-ff9-gui-makeover]]` — this file is the index.

## Entry points

| Thing | Path |
|---|---|
| Double-click launcher | `apps/ff9_workspace.pyw` (inserts THIS worktree's `ff9mapkit/` on `sys.path` first, so the local package shadows any editable install) |
| Module entry | `py -m ff9mapkit.workspace.shell` |
| Snap harness | `py tools/gui_snap.py` (Windows-only — the prefs pin repoints `LOCALAPPDATA`, which `provision._user_dir` honours only on `nt`) |
| GUI extra | PySide6 is the optional `gui` extra; every Qt import must stay out of the CLI's import path |

## `ff9mapkit/ff9mapkit/workspace/` (Qt)

| Module | Owns |
|---|---|
| `shell.py` | The Workspace window: rail tabs, tree, inspector, Output dock, status bar (drift chip), Ctrl-K wiring, prefs + layout persistence (`_repair_central_split`, `_save_layout`), theme + `_apply_text_scale`, `run_job` |
| `style.py` | The QSS generator — **PySide6-free**, a `string.Template` over a palette dict (so it is unit-testable headless). The 4px spacing grid, the radius language, the type ramp |
| `widgets.py` | The shared widget vocabulary: `section` `card` `kv` `prose` `caption` `notice` `nameplate` `status_chip` `empty_state` `disclosure` `option` `id_field` `region_catalog_list` `page_column` `fit_dialog` `set_state` `repolish` `tabular` `TRANSPARENT` `WheelGuard` · `wrap_rows(list)` (rows that wrap to the column, each as tall as its text, icon on the first line: the Problems list and the Cutscene tab's staging list) with `WrapRowsDelegate` and `soften` · `ClampLabel` (a wrapped label that, short of height, shows the whole lines that fit and an ellipsis: the console's result line) with `clamp_lines` · `first_line_bottom(view)` (what a list's first line needs, for a pane's minimum height) |
| `forms_qt.py` | The generic Qt renderer for `editor/forms.py` specs — plus `CatalogLibrary`, the **Info Hub** dialog (its rich text is HTML, so no QSS role reaches it — it takes the CALIBRE scale explicitly via `set_text_scale`) |
| `palette.py` | The **Ctrl-K command palette** (fuzzy subsequence search over commands + project content). NOT colour — colour is `editor/theme.py` |
| `hero.py` | The Signet hero band on Home (QPainter; `band_metrics(scale)`) |
| `mapview.py` | The campaign MAP (QGraphicsView poster cards, ribbon merge, seam chip, Ctrl+scroll / Ctrl+0 / Ctrl+1) |
| `worlddoc.py` + `worldscan.py` | The World tab — the 24x20 overworld atlas and its Qt-free census half |
| `screenplaydoc.py` + `screenplayscan.py` | The Screenplay tab — a campaign's `story.toml` (route strip, outline, scene page, room text, problems; its own undo, Save, the outside-edit guard; the review strip over `ff9mapkit/storyverdicts.py`, saved to story.review.toml as it is made and joined there with what others wrote meanwhile: `update`) and its Qt-free half (read, outline, filter, page HTML, relint) |
| `screenplayeditor.py` | The Screenplay tab's Lines and Details views; every change is `doc.edit(label, fn)` over `ff9mapkit/storyedit.py` (Qt-free edits) |
| `coopdoc.py` | The Co-op tab (reads `[Netsync]` from `Memoria.ini`, detects the engine by marker strings) |
| `logfind.py` | Find-in-Output + the session JOB INDEX (`find_all` / `job_spans` are pure; `FindBar` is the thin Qt half) |
| `crashlog.py` | The per-session crash log, `%LOCALAPPDATA%\ff9mapkit\logs\workspace-<stamp>-<pid>.log`: faulthandler + both excepthooks + the `ff9mapkit` logger's warnings (pythonw has no stderr). Stdlib-only; a quiet session deletes its file, a file without the clean-exit line did not end on its own |
| `conceptmap.py` / `concepts.py` | The "how it all fits" diagram and the newcomer concept cards |
| `builddoc.py` `importdoc.py` `battledoc.py` `modelsdoc.py` `savedoc.py` `setupdialog.py` `tuningdialog.py` | The per-tab / per-dialog documents |
| `fieldcards.py` `modelcards.py` `thumbs.py` `icons.py` `anim.py` `gamewin.py` | Card pickers, the thumbnail cache, the SVG icon family, the ONE motion module, the post-deploy game-raise |
| `roomsketch.py` | The Inspector's ROOM MAP: a top-down, north-up drawing of one field (floor outline, zones, everything placed) fed by `shell._sync_sketch`. Paints on the pane's own ground in `muted` + `focus` only; paints no words but the N mark. `fit_width` holds its height to the pane's OUTER width; `_g()` is the mark scale (the dial, capped by the room the drawing has). On a TURNED camera it draws the screen mark under the N mark (an arrow and a small screen: which way is up on screen); `screen_words(frame)` is the sentence it stands for, printed on the card by `shell._sketch_caption` |
| `facingdial.py` | The COMPASS beside a facing box (`forms.FACING`, drawn by `forms_qt._facing_row`). Up on the dial is up on SCREEN: `set_frame(ScreenFrame)` turns the N/E/S/W letters to where they are on the picture, so the bottom of the dial faces the viewer on every camera. Clicks snap to the sixteen compass points AND the eight screen directions (`snap_points`); Shift = any angle. A pointer shortcut (`NoFocus`): the number box is the value and the keyboard's way in. Painted, so the shell tells it about the theme and the text size (`retheme` / `_apply_text_scale` walk `findChildren(FacingDial)`: the open form is not rebuilt by either) |
| `soundsdoc.py` + `audioplay.py` | The Sounds tab (browse / play / name / export every sound; reads NOTHING until the user's Load click, and every outside thing is a ctor seam: `catalog_fn` `audio_fn` `player_factory` `names_path` `mod_fn`, `sync=True` = the inline lane) and its tiered player. ⚠ `QtMultimedia` is a PySide6-**Addons** module and the `gui` extra pins Essentials: it is imported in ONE place, inside `QtPlayer.__init__`, and `make_player` falls back to `ffplay`, then the system player. The data half is `ff9mapkit/soundcat.py` (Qt-free), including `lore()`: the CATEGORY and the italic DESCRIPTION of an unnamed row are derived there (battle-effect names from the generated `_effectnames.py`, monster cries from the battle scenes, field-script usage, else the bank). A described row's font carries ONLY the italic flag so it follows the text dial, and `_RowsFitTheList` pins every row to the list's width so a long one elides in the middle instead of growing an h-bar |
| `summonsdoc.py` + `summonscan.py` | The Summons tab (look inside a stock summon: texture pages, palettes, camera shots; recolour a palette with the pages redrawn live; save an `ef###_reskin.toml`; run the `summon-reskin` ladder through `run_job`) and its Qt-free half. Reads NOTHING until the user picks an effect, and the read is one worker at a time behind the `read_fn` ctor seam (`sync=True` = the inline lane; `staging` / `from_path` are the job seams a test aims at a temp tree). The pictures are QImages built from the container bytes in memory: no decoded page, swatch or thumbnail is ever written. `summonscan.build` parses `spec_text`'s OWN output and calls `repaint.build_spec` on the bytes in memory, so the sha256 the tab shows is the one `summon-reskin plan` prints for the saved file. The five job buttons run the CLI itself (a subject must not say "deploy": `run_job` reads that as a field deploy). ⚠ A status line must not carry a full path: a path is one unbreakable word and floored the Spec card at 566px (snap-caught). The **View in Blender** card (below Camera shots, outside Spec and build, so every effect has it) runs `summon-view make --ef N` through `self._run` (= the shell's `run_job`): Export cast / Open folder / Choose folder (`--out`). It is one job at a time with the five reskin buttons: both go through `_set_jobs_busy` -> `_sync_view_buttons`. The Windows-only gate is `_view_platform_ok()` = `sys.platform` ONLY, never `sfxhost.stage.platform_refusal()` (its `platform.machine()` can run a WMI query, I/O the tab must not spend uninvited; the CLI makes the full check and its refusal reaches Output). Seams: `view_out`, `was_stopped` (the shell passes `lambda: bool(self._stopped)`), `_ask_view_folder`, `_reveal_folder`; the cast folder is computed on pick and LOOKED at only on Open folder. Stop is safe: the effect host lives inside the CLI's kill-on-close job (`sfxhost.child`) |
| `animframes.py` `clipplayer.py` `animpicker.py` | The animation-preview trio: the clip-frame service (clip-shaped queue, `supersede()` cancels, warm disk answers sync, `clipPlanned` carries the fill's total), the transport + playback mixin BOTH surfaces spend (`ModelsDoc`, `AnimPickerDialog` — each places `anim_strip` then `anim_foot`), and the picker dialog itself (gesture / movement / slots). Which clip a STILL is posed from is `catalog.stand_clip`; where previews live, their two-part version key and the clip cache's size cap are `models/thumbcache.py` |

## `ff9mapkit/ff9mapkit/editor/` (the shared, mostly Qt-free backend)

`theme.py` (palettes + `pick_palette` + `derive` + the token derivations `_selection_token` /
`_find_token` / `_fg_token` / `_text_token`) · `model.py` (load/edit/serialize a `field.toml`,
bpy/tk-free) · `forms.py` (form specs + parsers, tk-free) · `jobs.py` (the build/deploy/import job
layer) · `tomldiff.py` (semantic toml diff) · `deploysnap.py` (the parsed snapshot taken at deploy
time) · `picker.py` `dialogs.py` `feedback.py` `breadcrumb.py` `graphview.py` `battle_forms.py` ·
`app.py` is the older Tkinter field editor. `screenframe.py` answers WHICH WAY IS UP ON SCREEN for a
field, Qt-free: `field_cameras(data, base)` resolves the cameras the way the build does (`[]` when
none can be read here, never a guess), `field_frame(cam, near)` is THE frame of a field (measured
under the picture's centre line, see the trap table), and a `ScreenFrame` says where a world
direction or a facing byte points on the picture (`facing_word`, `up_word`, `turned`). The shell
caches the cameras per camera table (`_field_cams`) and hands ONE frame per field to the form's
compass, the room map and the card (`_screen_frame`). It also owns the facing vocabulary
(`facing_vector`, `world_word`); `fieldrefs.facing_word` delegates to it. `fieldrefs.py` reads ONE
field's parsed dict two ways for
the Inspector, Qt-free and install-free: `connections(data, key)` (the rows a row is tied to, each read
from both ends — a name that matches no row is not a tie, so it cannot contradict Check) and
`sketch(data, scene_pos)` (every row with a place, in world x/z). It also owns `row_label`, the one name
a list row is called in the tree, on its form and in a link. The same table of name and flag slots
(`_sites`) drives three more readers: `rename_refs(data, section, old, new)` (point every row that
named a renamed NPC / marker / flag at the new name; nothing moves while a namesake still answers to
the old one), `dependents(data, key)` (the rows a delete would strand) and `stray_mentions(data,
name)` (blocks the table does not model that still hold the name). Its flag slots are `flags.py`'s
own constants, and `test_a_flag_rename_reaches_every_slot_the_build_resolves` builds a file from
those constants, so a slot added to the build without the rename following it fails a test.

## gui_snap surfaces

```
home:fresh|midway|ready|veteran|open
tab:build|import|models|battle|story|items          (tab:coop and tab:world are pinned-only)
dlg:new-field|new-campaign|new-journey|fork-regions|import-fields|setup|prefs|about
    |concept-map|infohub|updates|fork-battle|campaign-newgame|anim-picker|animset-picker
models:cliplist|player|filling|filtered|restpose|cachemenu
sounds:guide|nogame|list|playing|naming
summons:guide|nogame|browse|recolour|selfcheck|refused|view   (summons:real reads YOUR install; never in `all`)
coop:nogame|stock|s36|s37|ready|live                 map:empty|plain|art
world:guide|nogame|atlas                             console:log|find|miss|jobs|rows|floor
drift:none|synced|ahead|campaign                     script:tree|panel
behavior:guide|bare|wizard|branchwiz|doc|compiled|edit|stage|sweep|siege|sim
trace:bare|traced|contacts|regions                   place:fork|regions|multicam|surface (the room's tools)
floorplan:bare|rooms|door|refused                    panes:shut|reopened
screenplay:guide|nostory|scene|multi|problems|changes|narrow|lines|lines-narration|details|details-multi|act|edited|review|review-outside|review-broken
room:npc|gateway|loading|refused|map|mapdrag|stock   (the Editor's page: the field's room beside the open row's form -- direction B; map = the top-down map, edited; stock = a fork's carried NPC, locked)
form:encounter|encounter-named|music|npc|npc-notice|npc-bar|facing|gateway|chest|cutscene|cutscene-dispatch|surface
insp:npc|problem|list|flag|held|field|tree|rename|doors|turned
```

`console:rows` fills the Problems column with rows longer than it is wide (a note, a warning, an
error ending in a path with no spaces, a short row) and grabs the column three times: at the
console's default height, pulled taller, and with the column dragged narrow. It MEASURES each row
with its own QTextLayout at the width the style says the text is painted at, and is void if the
list can scroll sideways, a row is too short for its text (Qt would end it in an ellipsis), a row
carries a spare line, or any line is wider than the row.

`console:floor` squeezes the console to its MINIMUM height (the documents take all they can) and
must be run at every rung: `--scale 100`, `110`, `125`, `150`. The floor is where the console sits
in a window of ordinary height, so it is the state to judge. It prints the window's own minimum
height (the price of the floor), the floor's parts, and is void unless: a one-line result is whole,
the first row's first line is whole, the column's parts add up to the column, and a result that
WRAPS shows one whole line (its ink clear of both edges of its box) with the rest in its tooltip.

`panes:*` drags the central splitter's outer panes shut (the `[0, N, 0]` a real prefs layout carries) and
open again over the SHOWCASE example, and PRINTS the native Tab walk: a stop at 0 px is focus landing in
a pane nobody can see. A collapsed QSplitter pane is parked off-screen, never hidden, so its widgets stay
on the Tab chain unless something hides them — `shell._collapsible_pane` hides the pane's BODY and leaves
the handle live.

`form:*` renders the field editor's LOGIC FORMS over a writable copy of the boletta example (guided
forced OFF, so `advanced` fields are inline instead of inside a collapsed drawer) and grabs
`doc_host`, not the window — a hint or placeholder judged inside an 850px window shot is unreadable.
`form:npc-notice` types an unparseable Position so an error notice shows, and PRINTS the dialogue
wrap-preview's height against its minimum: a form must be looked at in its ERROR state too, because a
notice is the one thing that changes a row's height after the form was laid out.
`form:npc-bar` grabs the SCROLL AREA instead of the body, with one unsaved edit and the form scrolled to
its end: the save bar is pinned under the page (`widgets.FooterScrollArea`), so it is in no body grab.
`form:facing` and `insp:turned` TURN the example's camera 60 degrees (`_turn_camera`): on a camera
that is not turned north is up on screen, and a compass that ignored the camera would look exactly
right. `form:facing` grabs the facing ROW upscaled, clicks the bottom of the dial and grabs it again;
it is void unless the dial's top is "up on screen", the words name a screen direction and that click
reads "down on screen" with a number that is not 0. `insp:turned` is void unless the room map draws
its screen mark and the card says the sentence; every OTHER `insp:*` state is void if a screen mark
shows on its plain camera.

`insp:*` renders the two SIDE panes of the field editor over a boletta copy that holds every kind of
tie (a flag an NPC waits on, a prop it holds, a choice it opens, an event and a choice option that set
the flag), one row with a problem and one unplaced row. It grabs the Inspector's scroll area (`tree`
grabs the tree): `npc` a placed row with the room map, `problem` a row whose card must LEAD with what is
wrong, `list` a group, `flag` a row with no place (the snap is void if a map shows), `held` a prop with
no place of its own (void unless the map picks its holder), `field` the whole room. Each prints the
map's size, how many marks it holds and which are picked. `tree` also shows the PROBLEM MARK (a
warning corner on a row with a problem, on its list and on its field). `insp:rename` renames an NPC
through its form's own Name box and Save button and grabs the WINDOW: the subject is the result (a
note row under the banner, the line beside Save, the tab, the breadcrumb, the relabelled choice),
and it prints the banner, the rows and the save-bar line. `insp:doors` builds a two-field campaign
in scratch and grabs the Player card: which door lands where, the door with no arrival row, the
arrival row no door uses.

`models:*` and `dlg:anim*-picker` render the animation preview, seeded by `_pin_anim_cache` (a scratch
`FF9MAPKIT_DATA` holding the still + its sidecar in the real posed shape + 16 deterministic frame PNGs +
the clip meta, with `NO_THUMBS` lifted for the surface only). `filling` drives a COLD arm through the
service's own signals (total announced, 5 of 16 landed) with no render; `restpose` seeds a sidecar with
no pose clip; `cachemenu` grabs the Previews QMenu itself. The seeds are placeholders (a lollipop) —
judging real art means rendering through `thumbcache` into a scratch cache and reading the PNGs. The two dialog surfaces open through their REAL call sites — the
`[[npc]]` form's `anims` Browse and the cutscene step's `animation` Browse, reached with `snap_form`'s
field-open scaffolding — because a bare `_make_win` has no open field to browse from.

`sounds:*` builds the tab through the real Workspace, then swaps its seams for the doubles owned by
`tests/test_workspace_sounds.py` (`rewire`: a 23-row kit-authored catalog, a silent `FakePlayer`, a scratch
names file) -- so no surface reads an install or opens an audio device. `list` / `playing` also grab the
detail pane, the transport strip at 3x and the Use card, and PRINT the detail pane's viewport against its
content floor per card: a pane under its content's floor grows an h-bar (the first cut did at 125% and 150%).

`summons:*` builds the tab through the real Workspace, then swaps its seams for the doubles owned by
`tests/test_workspace_summons.py` (`rewire`: a kit-authored synthetic container served under Ramuh's id,
file dialogs answered from a scratch folder, staging aimed at it) -- so no pinned surface reads an install.
`rewire` also swaps the SHELL's `run_job` for the test file's recording `_Runner` (a click on the real one
would start the real CLI: install + plugin, for a minute), `_was_stopped` for `lambda: False`, and pins
`view_out` into the scratch folder -- so `summons:view` clicks Export cast for real, PRINTS the argv, grabs
the card mid-export, then finishes the job with exit 0 and grabs `summons-view-done`. The shell fence
asserts `sd._run == win.run_job` BEFORE it rewires.
Each loaded state also grabs the whole detail pane and the two working cards, and PRINTS the detail
viewport against its content floor per card. `summons:real --summon-ef N` is the one surface that reads the
developer's own install: it recolours the first palette, saves the spec to the scratch folder and prints the
sha256 the tab shows, so `summon-reskin plan <that spec>` can be held to it. Its PNGs hold decoded stock art
(the out dir is gitignored): never commit one.

`script:*` renders the verbatim Script presentation over a KIT-AUTHORED synthetic .eb (zero SE bytes —
the builder is owned by `tests/test_workspace_script_tree.py` and loaded by path), so it works in a
template-less worktree where the smoke's ALEX-fixture block skips.

Flags: `--theme` (default `mist`), `--scale 100|110|125|150`, `--guided guided|full`,
`--width`/`--height` (default 1280x850), `--out`, `--campaign`, `--thumb-source`, `--list`.
Output: `tools/scroll_out/gui_snaps/<name>_<theme>_<scale>.png`.

**Harness rules encoded in the tool, worth knowing before you add a surface:**

- It **refuses offscreen** and asserts `app.platformName() != "offscreen"`.
- `_pin_prefs` writes an explicit `prefs.json` with EVERY value pinned (theme, text_scale, guided,
  density, motion off, restore_session off, recent) — an empty dir is not a clean room.
- `_settle()` pumps `DeferredDelete` as well as `processEvents`, because `processEvents` alone does
  not deliver it and a rebuilt row list photographs ZOMBIE widgets otherwise.
- Fake installs live at **stable** paths, never `mkdtemp` — a random suffix painted into a status
  row makes every run differ in its most prominent line and kills pixel-diffing.
- Modal stubs answer to the DEFAULT button and print what they saw; the unsaved-changes prompt is
  stubbed to **Discard** — a snap must never write the user's project.
- One bad surface must not kill the sweep (each is wrapped and reported `FAILED`).

## The Qt trap table (each one shipped as a real defect)

| Trap | Consequence | Cure |
|---|---|---|
| Pseudo-class written before pseudo-element (`:focus::indicator`) | Qt degrades it to an UNCONDITIONAL rule — every radio/checkbox wore a permanent accent rectangle and radios had no focus ring at all | `::indicator:focus`. Reproduce with `studies/gui-aesthetics/evidence/prove_radio_border.py` |
| An id selector out-ranks the generic `:pressed` rule | 6 of 7 id-scoped buttons dead on click; a cascade TIE killed the active rail segment | Fence the rendered state, not the selector string |
| A QSS property rule that does not name your widget class | Silent no-op (`mono` covers `QLabel`/`QLineEdit` only) | Extend the rule or drop the property |
| The bare `.QWidget` transparent form | Round 9: it un-filled every form-doc button since round 5 | `widgets.TRANSPARENT` is the EXACT-CLASS form; keep it |
| A widget stylesheet | Out-ranks the application sheet, so that surface goes deaf to theme + CALIBRE | Prefer roles/properties on the app sheet |
| `resize(W, H)` / `setFixedSize` on a dialog | Deaf to the text dial by construction; a squeezed dialog overpaints | `widgets.fit_dialog` |
| `QPlainTextEdit` in a fitted dialog | sizeHint is ~256x192 regardless of content (368px tall for three rows) | Use a `QListWidget` — `fit_dialog` measures real rows |
| A `QCheckBox`/`QLabel`/`QComboBox` carrying a sentence | No word-wrap, so `minimumSizeHint` IS the string — one control put a 797px floor under a card | Prose goes in a `Prose`/`caption`, never inside a control |
| `QShortcut` owned by a HIDDEN widget | Never fires (Shift+Enter was dead while the tooltip advertised it) | Own it on a visible parent |
| Static `QMessageBox.warning/information/question/critical` | Exec in C++ and ignore a Python-patched `QDialog.exec` — a headless run hangs forever | Stub the statics AND the instance `QMessageBox.exec` (they are different) |
| `setClearButtonEnabled(True)` | Eats Escape | Handle the key before the line edit does |
| An InstantPopup `QToolButton` | Draws its OWN menu arrow (a typed one gives two carets) | Do not type the caret |
| A forward text selection | `ensureCursorVisible` reveals the span's TAIL | Select backward to reveal the HEAD |
| Removing a `QGroupBox` | Qt derives a control's screen-reader name from the enclosing groupbox title — 13 names silently stripped | `setBuddy`, and re-run the a11y suite |
| `ExtraSelection` on `QPlainTextEdit` | It belongs to `QTextEdit`; PySide6 has no such attribute | Paint the highlight yourself |
| A silent hang with no output | Almost always an unstubbed modal | `faulthandler.dump_traceback_later` |
| A `QSplitter` pane dragged shut | Parked off-screen at 0 px, NEVER hidden — `isVisible()` stays True and its widgets stay on the Tab chain (the Inspector was a 0x675 stop on every tab). Hiding the pane instead hides its HANDLE, and then it can never reopen | `shell._collapsible_pane`: hide a wrapper's BODY while the wrapper is 0 px, with `retainSizeWhenHidden` so the pane's minimum (setGeo's collapse test, `_repair_central_split`'s floor) never reads 0 |
| A screen-fixed overlay parented to a `QGraphicsView` VIEWPORT | Qt scrolls via `QWidget::scroll`, which MOVES viewport children — every fit/zoom/pan dragged the floorplan's corner chips from C++ (no Python override sees it) until the zoom hint clipped at the canvas edge | Re-pin in a `scrollContentsBy` override (floorplandoc's `_place_hint`; still latent in mapview/backdrop/behaviordoc/worlddoc) |
| A PARKED (hidden, alive) widget's armed `QTimer` | `qt_drain` parks widgets alive, so a pending single-shot fires in whichever LATER test next runs an event loop — the shell's 3s thumb-release timer fired ~40 tests after its own test, spawned a worker that imported UnityPy→numpy, and `pytest.approx`'s lock-free `sys.modules` peek hit the half-imported module: ONE roaming failure per run, self-warming via the real thumb cache | `qt_drain` stops every parked widget's timers; a GUI module that builds a Workspace pins `FF9MAPKIT_NO_THUMBS=1` at module top (the sibling modules' pattern) |
| A `QFormLayout` holding wrapped rows | It caches height-for-width for TWO widths (the last asked, and its size-hint width) but keeps ONE row-height array, and `setGeometry` trusts the cache — rows arrive sized for the hint's width, sum to more than granted, and the shortfall comes out of the BIGGEST row. An error notice on Position took 56px from the NPC dialogue preview (120px → 64px around a fixed 74px box) | `widgets.FormLayout` (re-asks for the real width before arranging). Every editor form is built on it; a bare `QFormLayout` with a wrapped label in it has the bug |
| A `::item` rule on a `QTreeView` | Qt paints a row's INDENT as its own panel with the same rule — the selected row wore two rails with a seam, and a hovered row two blocks | A `::branch` rule with a background takes the indent back. It also stops Qt drawing its expand arrows, so the four `has-children` states need an `image:` (style.py's `branch-open`/`branch-closed`) |
| A `QAction` whose text ends in an ellipsis | A toolbar button paints `iconText`, which Qt derives by STRIPPING a trailing ellipsis — "Open Save…" read "Open Save", so the button no longer said it opens a dialog | `act.setIconText(act.text())` |
| A `QLabel` in a narrow pane | Its text IS its minimum width — the whole string unwrapped, the longest word when wrapped — and `setMinimumWidth(0)` does not change that. A long Inspector title put a 391px floor under a 238px viewport and every line was cut at the pane edge | Wrap it AND set the horizontal size policy to `Ignored` (edit the policy in place: `setWordWrap` put the height-for-width bit on it) |
| A row that must stay put over a scrolling page | Inside the page it scrolls away (the form's Save row sat at the end of 1,000-1,200px of form in a ~570px viewport); parented to the VIEWPORT it is dragged by every scroll, the row above's trap | `widgets.FooterScrollArea`: a child of the scroll area itself, with a viewport bottom margin of its height, re-fitted on resize and LayoutRequest |
| A widget that reaches its maximum size in a box layout | Qt CENTRES it in its cell; an alignment flag instead shrinks it to its size hint | A stretch beside it (`addWidget(w, 1)` then `addStretch(0)`): the widget takes the width up to its cap and the stretch takes the rest. To keep one input SHORT, the alignment flag is the tool (`addWidget(edit, 0, AlignLeft)` = its size hint, which follows the font) |
| A width cap set with `setMaximumWidth` | Deaf to the text dial: it keeps the px it was mounted with | QSS `max-width` works on a plain `QWidget` too (the style sets the maximum and takes it back when the rule stops matching): key it on a property, `repolish`, and one sheet re-render moves it (`docHost[column="true"]`, fed by `style.FORM_W`) |
| `findChildren` after a page swap, in a test | `deleteLater` is deferred and `qt_drain` parks rather than destroys, so the PREVIOUS page's widgets are still children — a row census read the Field form while the NPC form was showing | Find the mounted page by LAYOUT membership (`doc_host_lay.itemAt(i).widget()`), then search inside it |
| A painted widget that follows the text dial | In a NARROW pane at 150% the marks grew with the dial while the drawing stayed small, and piled up; its fixed height became far taller than the pane was wide | Scale marks by `min(dial, room the drawing has)` (`roomsketch._g`), and hold the height to the pane's OUTER width — the viewport's width moves when a scrollbar appears, and a height that follows it chases its own scrollbar |
| Words painted inside a custom widget | A painted line cannot wrap: at 150% in a 171px pane the map's caption was cut to "Shown where S…" | Paint no sentence. Put it in the rich-text card under the widget (`shell._sketch_caption`), where it wraps and follows the dial |
| `self.pal["focus"]` in the shell | `KeyError` in paintEvent: `Workspace.pal` is the RAW palette, and `focus` / `text_subtle` / `selection_*` are DERIVED keys | A painted widget calls `theme.derive(dict(pal))` itself, in its ctor and in `retheme` |
| Contrast of a custom-painted mark | Sampling one glyph's pixel passed while a ZONE outline, inked on another line of the painter, was the wrong token | Measure each KIND of stroke from pixels (`render` onto a ground-filled image WITHOUT `DrawWindowBackground`); a 2px axis-aligned stroke always covers one pixel row whole |
| A result written into the Problems BANNER | It is ONE line tall at the default console height (it and the list share ~70px, and Qt takes from the taller first): "Saved GLADE · npc:0 — wrote" and nothing after it. `banner.text()` held the whole sentence, so every test passed | A short headline; the detail is a ROW (`fb.Problem(fb.OK, ...)` is a NOTE: `alert-ok` in `muted`; rows wrap, so it needs no tooltip) and a line where the eye is (the save bar, `_save_said`). Judge a result line in a WINDOW render, never from the label's text |
| A fold that reports, inside an action that reports | Save All and Check fold the open form first, then write their own verdict over what the fold said: a rename's note flashed and was gone | The fold leaves its rows in `_carry`; the action empties it before the fold and takes it after (`_take_carry`). Undo must NOT take it: it would say "renamed" about the edit it just took back |
| Renaming a row that other rows name | Every tie is BY NAME (`choice.npc`, `prop.attach_to`, the cutscene cast and steps, each flag slot): the renamed row's users were left naming nothing | `fieldrefs.rename_refs`, called AFTER the row carries its new name, from both `_commit` and the fold (`_follow_rename`). It never writes the Blender scene.toml: that join is by name too, so it warns |
| A tree mark kept as item data | `_PROBLEM` paints nothing by itself, and a row's icon is rebuilt in four places (load, retheme, the unsaved-dot refresh, a relabel) | Every rebuild goes through `_type_icon_for`, which reads the item's own `_PROBLEM`. The mark takes the TOP-right corner; the unsaved dot owns the bottom-right |
| A `QListWidget` holding sentences | It scrolls sideways: every long row is a stub, and in a short pane the scrollbar sits on the one row there is room for. `setWordWrap(True)` alone is not the cure: the stock size hint wraps at the VIEW's width while the row is painted inside the sheet's padding and beside its icon, so the row is a line short and ends in an ellipsis | `widgets.wrap_rows(list)`. Its delegate asks the style for the width the text is painted at; scrolling goes per PIXEL (per item, a row taller than the pane never shows its last lines); the icon is redrawn on the first line; `soften` gives a path somewhere to break. Fenced on a bare list under `style.qss` in three looks |
| A bare widget in a test, "under the app's sheet" | `_apply_app_theme` sets the Fusion base and the palette only. The stylesheet is set on the WINDOW, so a bare `QListWidget` in a test had no item padding at all and a delegate fence measured nothing the app paints | `w.setStyleSheet(style.qss(pal))` on the test widget, and one calibration test that the sheet really changes what is measured |
| A pane's minimum height typed in px | Right at one text size, wrong at every larger one: the console body's `120` is exactly a result line plus one row line at 100%, and at 150% it showed 32 px of a 46 px line. And the floor is not a rare state: the documents hold their own minimum, so in an ordinary window the console SITS at its floor | Measure it from the widgets (`shell._console_floors`: `ensurePolished`, the label's contents margins, `widgets.first_line_bottom`) and re-apply it wherever the sheet is re-rendered (`_sync_console_floor`, from `_apply_text_scale` and `_apply_density`). Scaling 120 instead overshoots: the sheet's paddings do not grow with the type, and every px is a px of WINDOW minimum |
| A box layout short of its items' minimums | Qt takes from the BIGGEST first, so two items end at the same height whatever each needs. A `QListWidget`'s minimum hint is ~76 px, so the Problems column was always in this state at the floor: the result line had 36 of its 37 px at 100% for as long as the floor was 120 | Give the stretchy item an explicit minimum of exactly what it needs, so the layout is not short. When one item can still ask for more (a wrapping label), budget the LARGER need twice, or the cap lands a px under the other's minimum and that widget sticks out of the column |
| A `QLabel` given less height than its text | It draws from above its own box: the first line's top is cut off and the next line's top shows under it. `AlignTop` is not the cure: a framed label indents its text on the ALIGNED sides, which moves the text down and makes every one-line result taller | `widgets.ClampLabel`: the whole lines that fit, an ellipsis, the full text in the tooltip while cut. Offscreen pixels cannot tell the two apart (stub font); `gui_snap console:floor` can, and was calibrated by breaking it |
| An escape typed into an edit (`\u2028`) | It arrives in the file as the literal character. That is legal inside a Python string, and it breaks every line-based reader: `str.splitlines` splits there, patch anchors stop matching, and a subprocess whose traceback quotes the line returns undecodable output (a mutation run printed nothing) | Write such a line from a script that holds the escape, and check the bytes. Fenced: `test_no_workspace_source_holds_a_literal_line_separator` |
| A test that needs a font but not a window | `QApplication.font()` / `QTextLayout` with no QApplication is a hard crash with NO output; it passed in the full file because an earlier test had made the app | Every test that touches a font takes the `app` fixture, and is run ALONE once |
| A screen direction measured where a row stands | Perspective leans every direction on the floor toward the vanishing point: at the SIDE of a plain, unturned room "straight up on screen" is 13 degrees off north (measured). A compass turned by the frame at the row's own spot handed out 9 for a click on "down" where the author meant 0, and a different number for every row | One frame per FIELD, measured under the picture's vertical centre line, where the lean is exactly zero (`screenframe.field_frame` walks there with `axis_spot`): it equals the heading in the camera's own matrix to a hundredth of a degree. And the test room must sit OFF the camera's axis, or a frame measured at its middle passes too |
| A sentence that is shown whenever its condition is "not exactly" | "Up on screen is north on this map" tells nobody anything, and a threshold in degrees (12) printed it for a camera turned 13 | Decide by the WORD that would be printed: say it only when the word is not the default (`ScreenFrame.turned` is `up_word() != "north"`) |
| A patch script that assumes a file's line endings | The working copy is mixed (autocrlf): `forms.py`, `forms_qt.py`, `gui_snap.py` are CRLF, `shell.py`, `widgets.py` LF. `grep -q $'\r'` in Git Bash reports LF for both | Read the BYTES in Python (`b"\r\n" in raw`), patch in LF, write back what was there. And never put a backslash in a Bash heredoc: `\\n` arrives as a real newline (it wrote a string literal across four lines of a test) |
| A default that is the same in every file | "Add flag" counted from the field's own `[[flag]]` list, so every field's first flag was save bit 8712: one bit for every room's first chest, and in a campaign the first member's automatic cutscene flag | Pick from what is actually free: `shell._free_flag` goes to `campaign.pick_member_flag` (the top of the member's OWN flag block) or `flags.pick_free_flag`. A new chest gets its flag the same way. A number STORED in the row can be automatic; one recounted at build time cannot (it moves when a row is added) |
| A number recounted at every build | An event, scene or walk-on choice with no `flag` is numbered by its place in the file: deleting an earlier row renumbers it, and a saved game remembers the wrong row as done | The CREATION site writes the number down: `shell._free_flag(kind=...)` goes to `build.stored_once_flag` (the row type's own band, ABOVE every automatic number there, so no other row moves) or to the member's block. There are four creation sites besides Add: the Editor room's drawn zone (Regions) and the Cutscene tab's Add / Duplicate scene (each takes a `flag_fn` from the shell), and the fold that turns a choice into a walk trigger (`_store_walk_choice_flag`: it must also set the mounted form's box, or the next fold writes the empty box back over the number) |
| A size copied from a comment | The "two characters jam under 192" law came from a comment saying an injected NPC clones the player's collision size; the injector had since been rewritten to build each NPC with its model's own, so most NPCs reach 56, not 96. The room map drew every selection's ring at 96 | Read a size off the BUILT SCRIPT (`tests/test_crowding.py` reads each object's `SetObjectLogicalSize` back). `ff9mapkit/crowding.py` owns the rule Check, the row cards and the room map share; the map's selection ring is the row's own reach now. The Behavior and Cutscene drag guides take each row's reach from their host (`StageCanvas.set_guides`: Check's rule for a post, `build._walk_obstacles` for a walk target), and the layout probe reads `crowding.crowded` |
| A chip that grew a clause | The stage's drag chip gained "· too close to NPC 'raider'" and ran into the zoom hint on the same line (snap-caught at solarized-light 125%); the Cutscene stage's `resizeEvent` then re-showed the hint mid-drag (light 150%) | The live chip keeps the line: the idle hint yields (`_hint_yielded`) and is given back at the drop; a subclass decides the hint's size rule in `_hint_wanted()`, and its own resize must not override the yield. Fenced in `tests/test_stage_guides.py`; surfaces `behavior:clash`, `cutscene:clash` |

## Test suites

`py -m pytest -n 6` from `ff9mapkit/`. GUI-relevant: `tests/test_workspace_*.py`
(`smoke` `style` `a11y` `widgets` `prefs` `drift` `logfind` `mapview` `hero` `icons` `anim`
`conceptmap` `concepts` `thumbs` `savedoc` `update` `jobloop` `inspector_ux` `inspector_links` `row_safety` `wrap_rows` `console_floor` `facing` `flag_pick` `editor_page` `encounters`),
`test_screenframe.py` (which way is up on screen, Qt-free: held to the layout probe's COMPASS, to the
camera matrix's heading and to the projection itself),
`test_editor_fieldrefs.py` + `test_editor_fieldrefs_rename.py` (the Qt-free ties, rename and delete reads),
`test_gui_mode_lever.py`, `test_gui_wave2_wiring.py` (the call-site fences), `test_editor_theme.py`
(the token/contrast fences), `test_prefs.py`, `test_coop_tab.py`, `test_worldscan.py`,
`test_worlddoc.py`, `test_builddoc_dest_ledger.py`, `test_home_beginner.py`, `test_field_cards.py`,
`test_model_cards.py`, `test_workspace_sounds.py` (the Sounds tab + the player tiers; its backend is
`test_soundcat.py`), `test_workspace_summons.py` (the Summons tab over the compose suite's synthetic
container; it runs the five job commands for real in a temp tree and holds the tab's sha256 to
`summon-reskin plan`; the View in Blender job cannot run for real there -- it needs the plugin -- so its
argv goes through `cli.main` with `cast.capture_effect` monkeypatched to refuse, holding the parse, the
`--from`/`--out` routing and the exit-2 status), `test_workspace_script_tree.py` (the verbatim Script presentation, over a
synthetic .eb — runs in every worktree).

`tests/conftest.py`'s one autouse fixture repoints `prefs._path` at a tmp file. Anything else that
could reach the developer's machine (game install, thumbs cache, `backups/`, `FF9MAPKIT_DATA`) must
be pinned per test, function-scoped.
