# Handoff: finish the no-emoji pass (Workspace GUI)

> **DONE -- merged to master as `5327b781` (2026-12-08).** Integrated, allow-lists emptied, cross-lane review (3 defects fixed and fenced), domain set + gate build slice green. All `claude/gui-noemoji-*` branches and review worktrees are deleted. Still owed: the owner's playtest and the open owner decisions below.

Written 2026-12-08 by the session that ran GUI audit batch 9. It stopped here at the owner's request ("wrap up after
this workflow, and create a handoff note to finish up this session on my other account"). Everything below is on
disk; nothing depends on that session's temp scratchpad.

## Where things stand

- **GUI audit batch 9 is DONE and on master** (`15463e87`). It has not been playtested, and neither have batches 6-8.
- **The no-emoji pass is BUILT, REVIEWED and UNMERGED.** The owner asked for it ("Replace the ⚠ emoji with an SVG
  icon app-wide"). Owner's rule: memory `feedback-no-emoji-glyphs-svg-icons`. A native two-ink census found that six
  characters in Workspace strings paint as colour bitmaps that ignore the app's ink: U+26A0 (84 output sites),
  U+23F9 (Jobs menu), U+2328 (Ctrl-K palette), U+2694 (breadcrumb BATTLE glyph), U+2699 and U+1F4CD (both in
  docstrings only).
- It ran as workflow `wf_dea43fd8-632` (20 Opus agents, none failed). First one mechanism lane, then four call-site
  lanes cut from its head. Each lane had two adversarial reviewers and a fixup. **All 20 of its worktrees are
  removed. The work lives on these branches only:**

| branch | head | what |
|---|---|---|
| `claude/gui-noemoji-mech-r` | `0a5e89a18e` | M1 `icons.inline_img` (rich-text `<img>` data-URI, sized to the capitals, DPR-exact); M2 `widgets.state_mark`, the mark a plain-text QLabel wears from its warn/error STATE (every `widgets.set_state` label, `notice`, `LineNote`, `ClampLabel`; hanging indent, a11y description); M3 `icons.mark_text_item` + `backdrop._label(mark=)` for canvas labels; M4 `style.CONSOLE_FAMILIES` (the Output console falls back to Segoe UI Symbol before the emoji face); M5 `tests/_glyph_census.py` + `tests/test_gui_no_emoji.py` (a static census with no Qt, and a native two-ink census) with the `ALLOWED` / `BARE_ALLOWED` lists. Fences: `tests/test_workspace_marks_b10.py`. |
| `claude/gui-noemoji-trace-r` | `834ee1378c` | tracedoc.py, all 37 sites (marks from state, leads capitalised); `test_workspace_trace_marks_b10.py` |
| `claude/gui-noemoji-shell-r` | `ba0edc31eb` | shell.py (Inspector `_warn_line` -> M1 + spoken words, Problems banner, form hints via `_say_hint`, `_badge`, Jobs-menu stop icon), palette.py (U+2328), editor/breadcrumb.py (U+2694), editor/feedback.py; `test_workspace_shell_marks_b10.py` |
| `claude/gui-noemoji-docs-r` | `14ce12bed3` | backdrop, placedoc, floorplandoc, mapview, worlddoc, worldforest, cutscenedoc (staging-row icons), cutscenescan, forms_qt, plus a `widgets._first_line_box` clamp fix; `test_workspace_doc_marks_b10.py` |
| `claude/gui-noemoji-library-r` | `ed08e439e1` | world/pointinfo.py describe(), models/deployed.py, cli.py's three prints -> "Warning:" words; the World tab strip call site in worlddoc.py; `test_library_marks_b10.py` |

The four call-site `-r` branches each contain `mech-r`. The non-`-r` branches are their pre-fixup ancestors. Per-lane
detail (rows, every review finding, every fixup answer) is in `lane_digest.txt` beside this note. The full agent
reports are in the shared `~/.claude`:
`~/.claude/projects/C--gd-Dream-World-IX--claude-worktrees-gui-audit-remaining-3878a5/87c431e1-e8b0-4a43-9853-2c8c26fd5d8e/subagents/workflows/wf_dea43fd8-632/journal.jsonl`
(one `{"type":"result"}` line per agent).

**Do NOT merge `mech-r` alone.** It marks every warn/error label, so any label whose words still hold U+26A0 would
show the SVG mark AND the colour glyph. Merge it only together with the four call-site lanes.

## Finish it, in order

Start in a fresh worktree off master. Re-verify the branches first (`git rev-parse` each one; other sessions prune
`claude/*` branches). Load the skill `working-on-the-ff9-workspace`, and read memory `project-ff9-gui-makeover`'s top
block.

1. **Integration branch:** `git checkout -B claude/gui-noemoji-int master`. Merge `claude/gui-noemoji-trace-r`,
   `-shell-r`, `-docs-r` and `-library-r` (`--no-ff`, one at a time). Expected conflicts:
   - **Master moved under the pass. This is the big one.** After base `15463e87`, master took `227a184e` + `c99dcb68`
     (merge `2bd1be0f`). Batch 9's freed dialogs exposed a native crash: a Python-built QListWidgetItem inside a
     dialog freed by `widgets.exec_and_free`. The fix is `widgets.add_row` / `row_data` / `current_data`, now THE way
     to build such rows: plain row data only, row-number signals only, never keep a row object. It touches
     `widgets.py`, `shell.py`, `palette.py`, `animpicker.py`, `worldprefabsave.py`, the card pickers and the drift
     list, and mech-r and shell-r edit five of those files. Keep master's `add_row` structure and re-apply the
     lane's change on top. In palette.py, drop the U+2328 from master's add_row version. Check that no lane code
     builds a Python row or listens to `currentItemChanged` / `itemActivated` in a freed dialog. Also new on master:
     `ed5aa084`, a per-session crash log (`workspace/crashlog.py`).
   - `ff9mapkit/tests/test_gui_no_emoji.py` `ALLOWED`: every lane deleted its own block. Keep all the deletions.
   - `ff9mapkit/ff9mapkit/workspace/worlddoc.py`: docs (its four sites) vs library (`sel_warn` /
     `_set_point_warnings`). Keep both, with one wording ("Warning: ..." or the mark) for the FolderNames caption.
   - `tools/gui_snap.py`: union the surface lists.
2. **Empty the allow-lists in `tests/test_gui_no_emoji.py`.** `ALLOWED` should then hold only `cli.py:12408` (the
   `world-entrance --building-idall` argparse help). Reword that help (no surface shows argparse help, but the list
   should end EMPTY) and delete the entry. `BARE_ALLOWED` names three bare state writes the lanes had to route
   through `widgets.set_state`: forms_qt `_LineNote:235`, shell `note:4580`, shell `_warn_label:8391`. Confirm
   each, then empty it.
3. **Check one deferred site:** the Trace canvas door/zone labels in `backdrop.py` (`self._label(lab, ("⚠ " if
   warn ...` around `_draw_regions` / `_region_quadless_label`). The trace fixup deferred it to the docs lane; the
   docs lane reports backdrop fixed. The census will tell.
4. `py -m pytest tests/test_gui_no_emoji.py tests/test_workspace_marks_b10.py` must be green with EMPTY lists. Its
   native census needs a real Qt platform (it skips cleanly offscreen). Then `py -m ruff check --select F` on the
   touched files against the base (line shifts only), and `py docsite/uiharvest.py --check` (if it drifts, run
   `py docsite/uiharvest.py` and commit the inventory).
5. **Domain tests:** `cd ff9mapkit; py -m pytest $(cat ../studies/gui-review/noemoji-handoff/domain_files.txt) -n 3 -q
   -p no:cacheprovider`, in the background (~30 min). It holds the batch 9 set plus the six b10 fence files and
   master's new tests.
6. **Render natively and READ the PNGs** (`py tools/gui_snap.py <surface> --theme light|nord --scale 100|150 --width
   1280`): insp:problem, insp:list, insp:unreachable, the Problems banner, console:jobs, the palette, a11y:crumb,
   trace:* (incl. trace:unsaved, trace:reopened), place, floorplan, map, world (world:atlas), cutscene:staged and a
   clicked staging row, form:*, dlg:tuning, dlg:setup. A colour blob anywhere is a bug.
7. **Cross-lane review:** adapt `cross_lane_review_template.js` (it is batch 9's; rewrite CONTEXT, the lenses, the
   KNOWN and the deliberately-left lists for this pass). Run it with `isolation: 'worktree'`; each agent first does
   `git checkout --detach <int head>`, because workflow worktrees start at the SESSION's first commit. Then merge
   its fixup.
8. **Build slice** (library and cli changed): `py studies/gui-review/noemoji-handoff/gate_slice.py <full sha>
   <log dir> studies/gui-review/noemoji-handoff/build_slice.txt`. It runs in the gate worktree `C:\gd\ff9-test-gate`
   (templates present) under the gate lock on 2 workers, then returns it to master. Stay out of the 04:00-~06:30
   nightly window.
9. **Merge to master** from the main repo (`git -C C:\gd\Dream-World-IX`, check it is on master and clean; master
   moves, so check overlap again). The post-merge hook prints the gate ledger: heed it.
10. **Clean up:** `git branch -d` the `claude/gui-noemoji-*` branches (they must be merged); remove the review
    workflow's worktrees once each is clean.
11. **Memory:** in `project-ff9-gui-makeover.md`'s top block, record the no-emoji mechanisms (M1-M5 above) and move
    the U+26A0 line out of STILL OPEN. In `feedback-no-emoji-glyphs-svg-icons.md`, name the mechanisms and the
    census. Then delete `project-ff9-noemoji-handoff.md` and its line in `MEMORY.md`.

## Open owner decisions (do not settle them yourself)

- The Cutscene staging rows now reserve an icon column, so stall sentences wrap to more lines in the narrow inspector
  (a matter of taste; the docs fixup left it).
- The Models tab's deployed row shows its problem only as "Warning: ..." words, with no icon. An icon would need a
  `ModelsDoc.retheme`.
- Place's regions pill: the docs fixup returned it to the muted resting line, and the warned zones carry the mark.
  Reversible if the owner prefers the warn pill.
- Visible changes for the owner's playtest: the Inspector says "Problem:" / "Warning:" before warning lines (the
  icon falls back to words); warning lines everywhere wear an SVG mark; the World summary turns warn-coloured with a
  mark when the Disc4 mirror is stale; a picked World point with a problem adds one marked caption line; the Jobs
  menu shows a stop icon; the Ctrl-K palette's shortcut column has no keyboard glyph.

## Traps this pass already paid for

- **A fresh worktree has no extracted templates**, so byte-level tests silently skip. That is why the build slice
  runs in the gate worktree. Never run the full suite yourself: it holds the owner's PC for ~3 hours and blocks
  their art session. Ask first; the 04:00 nightly owns it.
- **The Edit tool can decode a `\u26a0` escape in `new_string` into the literal glyph** (the trace fixup hit it).
  Build escapes from `chr(92)` in a script when a fence file must hold `\u` escapes; that file's
  `test_this_fence_file_holds_escapes_never_the_glyph` checks this.
- **On a cp1252 console, `py docsite/uiharvest.py --check` printed `⚠` and crashed** (fixed on master: stdout now
  escapes what it cannot print).
- **Bash heredocs collapse backslashes:** write Python scripts with the Write tool.
- Tests must request the shared `seam_watchdog` fixture when they answer a dialog or menu through a seam, or drive a
  real exec from a QTimer (`tests/test_seam_watchdog_b9.py` fails those that do not); put it after `app`, so a CI run
  without PySide6 still skips.

## Files beside this note

- `lane_digest.txt`: every lane's rows, review findings and fixup answers.
- `noemoji_workflow.js`: the workflow that produced the branches.
- `cross_lane_review_template.js`: batch 9's cross-lane review, to adapt for step 7.
- `gate_slice.py`: the build-slice runner (step 8).
- `domain_files.txt` / `build_slice.txt`: the test sets for steps 5 and 8, as paths relative to `ff9mapkit/`.
