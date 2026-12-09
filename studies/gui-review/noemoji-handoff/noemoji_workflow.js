export const meta = {
  name: 'gui-no-emoji-pass',
  description: 'The no-emoji pass: one mechanism lane (inline rich-text icon, plain-label mark, canvas mark, console fallback, static + native censuses), then four call-site lanes replace every colour-emoji glyph the Workspace draws; two adversarial reviewers and a fixup per lane',
  phases: [
    { title: 'Mechanisms', detail: 'one Opus lane builds M1-M5 at the base' },
    { title: 'Call sites', detail: 'four Opus lanes from the mechanism head: trace, shell, docs, library' },
    { title: 'Review', detail: 'two Opus refuters per lane: correctness and the look, fences and the call-site law' },
    { title: 'Fixup', detail: 'close the confirmed findings on a -r branch' },
  ],
}

const BASE = args.base

const CONTEXT = `CONTEXT. Dream World IX's PySide6 Workspace (package ff9mapkit/ff9mapkit/, the app in workspace/, its shared backend in editor/, tests in ff9mapkit/tests/). THE OWNER'S RULE (memory feedback-no-emoji-glyphs-svg-icons): no emoji glyphs in the GUI. Characters Windows draws from Segoe UI Emoji paint as colour bitmaps that IGNORE the app's ink -- unreadable on dark grounds and off-language everywhere. Button faces and anything that can hold a picture get workspace/icons.py SVG icons (the _ICONS dict of 24-box stroke paths; alert-warn, alert-error, alert-ok, alert-info exist; add new shapes there -- tests/test_workspace_icons.py sweeps every name). Inline TEXT that cannot hold a picture uses a WORD instead. Plain typographic glyphs that follow the ink (+ - x arrows, the flag, middle dot, bullets) are fine.
A native census (render each non-ASCII character of every string literal in workspace/ + editor/ in two inks; a glyph whose pixels do not follow the ink is a colour bitmap) found exactly six such characters: U+26A0 the warning sign (84 output sites, the bulk: tracedoc.py 37, shell.py 15, backdrop.py 5, world/pointinfo.py 5, worlddoc.py 4, cli.py 3 prints, placedoc/mapview/forms_qt/floorplandoc 2 each, worldforest/cutscenedoc/cutscenescan/models/deployed.py/editor/feedback.py 1 each), U+23F9 (shell.py ~3043, the Jobs menu row's stopped mark), U+2328 (palette.py ~56, the Ctrl-K palette's shortcut column), U+2694 (editor/breadcrumb.py GLYPH[BATTLE]); U+2699 and U+1F4CD occur only in docstrings. A probe proved two building blocks natively: a QLabel's rich text shows <img src="data:image/png;base64,..."> of an icons.pixmap inline, in the ink; and a font whose family list puts "Segoe UI Symbol" before the emoji fallback paints U+26A0 as a monochrome outline in the text's own ink. Docstrings and comments are not output: leave them.`

const MECH_ROWS = `
M1 A rich-text inline icon: icons.inline_img (or a name in that spirit) returns an <img> tag (data: URI PNG of an _ICONS shape) sized to the text it sits in -- from the target widget's font metrics, so it follows the CALIBRE text dial -- rendered at that widget's screen ratio (devicePixelRatio, as icons.set_label_icon is), vertically centred on the text line, tinted with a colour the caller passes (a derived *_text ink for a warning). One helper, documented as THE way a rich-text sink shows a pictogram.
M2 A leading mark for PLAIN-TEXT labels: a warning/error status line, notice or form hint keeps its text PLAIN (screen readers read the live text; widgets.LineNote's one-line sizeHint and any elision keep working) and shows an alert-warn / alert-error SVG mark before its first line, with wrapped lines hanging under the text, not under the mark. Driven by the label's existing state/kind (the role="notice"/state or LineNote state the app already sets), so a call site that sets state="warn" gets the mark with no glyph in its words; spent by widgets.notice and widgets.LineNote and available to any QLabel hint through one helper. Sized from the label's font (dial), DPR-exact, tinted with the state's derived *_text ink, re-tinted on a live theme switch and on a state change, cleared when the state clears; the size hint includes it; the accessible description says Warning / Problem so the meaning is not carried by the picture alone.
M3 A mark for GRAPHICS text (canvas labels drawn as QGraphicsSimpleTextItem): one helper that sets an SVG mark beside a label item -- ignoring view transformations like the label, sized from the label's font, tinted with the label's own ink, moving and hiding with it -- for workspace/backdrop.py's _label and any other canvas that labels a warned item.
M4 A safety net where the app shows text it did not write: the Output console (and the log find highlighting over it) draws with a font whose family list puts a monochrome symbol font ("Segoe UI Symbol" on Windows; harmless where absent) ahead of the emoji fallback, so a job's printed warning sign, or any character the OS would draw as an emoji, paints in the console's ink. Keep the console's own font choice and size; only the fallback order changes.
M5 The fences that keep it so: (a) tests/test_gui_no_emoji.py (or a similar new file) with a STATIC census (no Qt; runs on a CI machine without PySide6): every non-docstring string literal under workspace/ and editor/ is scanned, and any character in the measured set or in a Unicode default-emoji presentation range (e.g. U+1F000-U+1FAFF and the BMP emoji-presentation code points) fails it, naming file:line; (b) a NATIVE two-ink census (skips cleanly when no native Qt platform starts; runs in a subprocess the way tests/test_workspace_stage_toml_b9.py's native children do) that renders every distinct non-ASCII character of those literals in two inks and fails on any whose pixels ignore the ink -- the whole class, not a list. Both carry ONE explicit allow-list naming every site that is still there today (the call-site lanes after you fix them; the integrator empties the list) -- keyed per file and character with a count, so a NEW site fails at once while the old ones wait. Expose the scanner as a function the later lanes can run on their own files. Fence M1-M4 each with a native check of what paints (an icon present in the ink, no pixel ignoring the ink, size following the dial at 100/125/150, a live theme switch re-tinting) and prove every fence fails with its mechanism removed.
Do NOT change the call sites themselves (except one demonstration site per mechanism if a fence needs a real one -- say which): four lanes after you fix them, from your head.`

const LANES = [
  { key: 'trace', test: 'ff9mapkit/tests/test_workspace_trace_marks_b10.py',
    rows: `
C1 workspace/tracedoc.py: every U+26A0 in an output string (37 sites: the status note through _refresh(text, state), the instrument strip in _refresh_instruments, load_trace's lead/drift lines, _pitch_drift_note, _crossed_note, _what_it_took, _opaque_note, _unread_note, _read_context/_context_note, on_detect_floor, on_generate, _refresh_fg_strip ...). A line shown in a warn/error state takes the M2 mark from its state and drops the glyph from its words; a line that joins several warnings keeps them as words separated as today (" · "), with ONE mark for the line; a strip item that is its own label takes its own mark; text with no picture slot (a tooltip, a combo item) names the problem in words. Make sure every warning line is still SAID as a warning (its state is warn/error where it was flagged only by the glyph before). Update every test that asserted the old strings (tests/test_workspace_tracedoc.py and any other -- grep). Run the M5 scanner on tracedoc.py: zero sites left. Snap the Trace surfaces that show these lines (gui_snap --list; trace:*) natively at 100 and 150, light and nord, and Read the PNGs.` },
  { key: 'shell', test: 'ff9mapkit/tests/test_workspace_shell_marks_b10.py',
    rows: `
C2 workspace/shell.py, workspace/palette.py, editor/breadcrumb.py, editor/feedback.py: every colour-emoji output character. The Inspector's _warn_line (rich text) takes the M1 inline icon in its ink (alert-warn for warn_text, alert-error for error_text) instead of the sign; _malformed_row's refusal, _mount_logic_node / _mount_chocobo notes, the form hints (hint.setText(f"<sign> {e}") and siblings, ~8534-9499), the journey-seed note (~4576) and the drift chip's tooltip line (~1130) take M2 marks or words by sink; _badge (~423) and the Problems banner's verdict glyph in _show_problems (~13409, fed by editor/feedback.py's _GLYPH) take an SVG mark where they are drawn (feedback._GLYPH may stay for the Tk editor and the CLI if they use it -- check every reader; the Workspace must not draw the sign); the Jobs menu row's U+23F9 stopped mark (~3043) becomes a QAction icon (add a stop shape to icons.py if none fits) with the verdict also in words or the accessible text; the Ctrl-K palette's U+2328 shortcut column (palette.py ~56) drops the pictogram (the shortcut text stays, aligned as now) or takes an item icon; the breadcrumb's BATTLE glyph U+2694 (editor/breadcrumb.py GLYPH) -- find every place it is drawn in the Workspace and draw an SVG (the crumb's _type_icon path, batch 8) or a plain glyph that follows the ink; keep the Tk editor working. Update every test that asserted the old strings (test_workspace_shell_recent_b9.py, test_workspace_status_ink_b9.py, test_workspace_drift.py, test_workspace_row_safety.py, test_window_attrs.py, ... grep). Run the M5 scanner on your files: zero sites left. Snap insp:problem, insp:list, insp:unreachable, the Problems banner, the Jobs menu if a surface shows it, palette, a11y:crumb natively at 100 and 150, light and nord; Read the PNGs.` },
  { key: 'docs', test: 'ff9mapkit/tests/test_workspace_doc_marks_b10.py',
    rows: `
C3 the other Workspace documents: workspace/backdrop.py (canvas region/surface labels "<sign> name" -> the M3 mark beside the label; the tooltips' "\\n<sign> warn" lines -> words), placedoc.py (2: status notes -> M2 via state, or words), floorplandoc.py (2: the paint status and the room-drawn note), mapview.py (2: node tooltips -> words), worlddoc.py (4: the cell tip, the folder caption, the blank-world words), worldforest.py (1: the draft info line), cutscenedoc.py (1: a stage item list entry -> an item icon or words), cutscenescan.py (1: the summary bits), forms_qt.py (2: the overflow note and validate's message -> M2). Every warning stays SAID as a warning (a state, a mark, or words that name the problem). Update every test that asserted the old strings (test_workspace_backdrop.py, test_workspace_floorplan.py, test_workspace_forms_b7.py, test_cutscenedoc.py, test_worldview3d.py, ... grep). Run the M5 scanner on your files: zero sites left. Snap the surfaces you touched (place, floorplan, map, world, cutscene, form) natively at 100 and 150, light and nord; Read the PNGs.` },
  { key: 'library', test: 'ff9mapkit/tests/test_library_marks_b10.py',
    rows: `
C4 library text that reaches the Workspace: world/pointinfo.py describe() (5 lines; find where the World tab shows them), models/deployed.py describe() (1; the Models tab), and cli.py's three print lines (~5069, ~5075, ~6974; they reach the Output console when the Workspace runs those jobs) -- the same strings also serve the CLI. Write each as words that name the problem (e.g. a leading "Warning:" or a reworded sentence -- consistent across the three modules) so no surface, GUI or terminal, depends on the pictogram; if a Workspace call site shows a describe() line in a widget that can carry the M2 mark, it may add the mark from the line's kind. Leave docstrings, comments, argparse help, journalfield's generated-TOML comment line and the in-game harness (tools/harness) alone. Update every test that asserted the old strings (test_world_pointinfo.py and any other -- grep). Run the M5 scanner on the modules you touched: zero output sites left.` },
]

const RULES = `
RULES:
- Line numbers in the rows are approximate; find the code by name. Confirm each site still exists at your base first.
- Fix each row at its root, at every call site the row names. A mechanism that no call site spends is not a fix (the call-site law).
- Fence every fix in the lane's own test file (named below). Prove each fence has teeth: undo the source fix (keep the test), run the test, see it FAIL, restore the fix, see it pass. Report this per fence. A layout or contrast fix gets a fence that reads the real number (a height from font metrics, a contrast ratio from the palette), not a constant. Offscreen Qt widths are fiction (the skill): a geometry fence compares live widgets with their own fonts, or the claim is checked natively with gui_snap.
- Tests never touch the developer's machine: no real prefs.json, game install, mod folders, backups/, thumbs cache, LOCALAPPDATA fall-through, find_game_path falling through to the real install (close it as tests/test_worldforest.py's _no_real_install does), no QCursor.setPos, no socket on Any. A static QMessageBox/QInputDialog/QFileDialog call execs in C++ past monkeypatches, so route every new prompt through an instance seam the tests can stub. Never monkeypatch a Qt class's virtual (e.g. QMessageBox.exec on the class), and never patch a shared module attribute process-wide (threading.Thread, subprocess.run): swap the importing module's NAME.
- THE GC-CHILD LAW: a fence file that builds dialogs or widgets drains them deterministically (tests/conftest.py qt_drain; see test_workspace_backdrop.py's autouse fixture). Batch 7 found a 0xc0000374 heap crash from a dialog freed by a cyclic GC mid-test.
- New prompts and messages: plain words, no emoji glyphs, name the thing and the consequence.
- THE OWNER'S PC IS SHARED WITH OTHER WORK: keep test load low. Run tests from the ff9mapkit/ dir as \
- A fence that answers a dialog or menu through a seam, or drives a real exec from a QTimer, requests the shared seam_watchdog fixture (tests/conftest.py); tests/test_seam_watchdog_b9.py's census fails a test that does not.`

const FIX_SCHEMA = { type: 'object', properties: {
  branch: { type: 'string' }, head_sha: { type: 'string' }, worktree: { type: 'string' },
  rows: { type: 'array', items: { type: 'object', properties: {
    id: { type: 'string' }, status: { type: 'string', enum: ['fixed', 'partial', 'declined'] },
    summary: { type: 'string' }, fence: { type: 'string' }, fence_fails_without_fix: { type: 'boolean' } },
    required: ['id', 'status', 'summary'] } },
  tests: { type: 'array', items: { type: 'object', properties: { command: { type: 'string' }, result: { type: 'string' } }, required: ['command', 'result'] } },
  files: { type: 'array', items: { type: 'string' } }, notes: { type: 'string' } },
  required: ['branch', 'head_sha', 'rows', 'tests', 'files'] }

const REVIEW_SCHEMA = { type: 'object', properties: {
  findings: { type: 'array', items: { type: 'object', properties: {
    row: { type: 'string' }, severity: { type: 'string', enum: ['high', 'medium', 'low'] },
    claim: { type: 'string' }, evidence: { type: 'string' }, suggested_fix: { type: 'string' }, confirmed: { type: 'boolean' } },
    required: ['row', 'severity', 'claim', 'evidence', 'confirmed'] } },
  summary: { type: 'string' } }, required: ['findings', 'summary'] }

const FIXUP_SCHEMA = { type: 'object', properties: {
  branch: { type: 'string' }, head_sha: { type: 'string' },
  addressed: { type: 'array', items: { type: 'object', properties: {
    claim: { type: 'string' }, action: { type: 'string', enum: ['fixed', 'not-a-defect', 'deferred'] }, detail: { type: 'string' } },
    required: ['claim', 'action', 'detail'] } },
  tests: { type: 'array', items: { type: 'object', properties: { command: { type: 'string' }, result: { type: 'string' } }, required: ['command', 'result'] } },
  notes: { type: 'string' } }, required: ['branch', 'head_sha', 'addressed', 'tests'] }

const LENSES = [
  { key: 'correctness', text: `Correctness, regressions and the look. For each row, drive the changed surfaces against the fixed code and RENDER them natively with tools/gui_snap.py (light, solarized-light and nord at --scale 100 and 150; --list names the surfaces) and Read the PNGs: is every former colour emoji gone, is every mark/icon in the line's ink, aligned on the text, sized with the dial, crisp (DPR), re-tinted after a live theme switch? Is any warning now NOT said as a warning (a glyph dropped with no state, mark or word left)? Did a label's size hint, wrapping, elision or accessible text regress? Does any mark or icon outlive its warning (state cleared, text replaced)? Run the existing test files for every touched module (no -n) and report any failure.` },
  { key: 'fences', text: `Fences and the call-site law. For each new test, revert ONLY that row's source change (keep the tests) and confirm the test FAILS; flag any vacuous fence. For the censuses: plant a colour-emoji character in a string literal of a scanned file and confirm both the static and the native census fail on it; plant one in a docstring and confirm neither does. Find any call site of the class the row names that does NOT spend the new mechanism (grep for the old patterns, for setText/ toolTip / addSimpleText / rich-text spans holding a pictogram). Flag any test that touches the real machine (prefs.json, the game install, a real mod folder, backups/, LOCALAPPDATA fall-through, find_game_path falling through), any offscreen geometry asserted as real, any fence file that builds Qt objects without draining them (the GC-CHILD law), any monkeypatched Qt class virtual or process-wide module patch, and any fence that answers a dialog or menu through a seam or drives a QTimer without requesting the shared seam_watchdog fixture (tests/test_seam_watchdog_b9.py's census will flag it).` },
]

function fixPrompt(lane, base, phase) {
  return `You are lane "${lane.key}" of the no-emoji pass for the Dream World IX Workspace. ${CONTEXT}
${phase === 'mech' ? 'You build the MECHANISMS. Four call-site lanes start from your head afterwards and spend them, so make each one easy to spend correctly and document it where a reader of the call site will find it.' : 'The mechanisms M1-M5 were built and reviewed in the commit you start from (read `git log -3` and the M5 census test first; spend those mechanisms, do not build a second way). Do NOT edit the census allow-list: the integrator empties it once every lane is merged; run the exposed scanner on your own files instead.'}
Your lane does ONLY these rows:
${lane.rows}

SETUP -- do this first, before reading or editing anything: you are in a fresh isolated git worktree cut from a STALE commit (a known harness behavior). Run
  git checkout -B claude/gui-noemoji-${lane.key} ${base}
and confirm \`git log -1 --format=%H\` prints ${base}. All your work happens in this worktree; never cd into any other checkout.
Then load the skill \`working-on-the-ff9-workspace\` and follow it.

Your fence file: ${lane.test}
${RULES}

Return the structured report: branch, head_sha (after your last commit), worktree path, each row's status with its fence and whether you saw the fence fail without the fix, the tests you ran with results, files touched, and notes (anything declined, any owner decision, the uiharvest --check result, anything a reviewer should look at hard).`
}

function reviewPrompt(lane, base, fix, lens) {
  return `Adversarially review lane "${lane.key}" of the no-emoji pass (Dream World IX Workspace, PySide6; package ff9mapkit/ff9mapkit/, tests ff9mapkit/tests/). ${CONTEXT}

SETUP first: you are in a fresh isolated worktree cut from a stale commit. Run \`git checkout --detach ${fix.head_sha}\` (the lane's head) and confirm it. The lane's change is \`git diff ${base}..${fix.head_sha}\`. Work only in this worktree.

The rows the lane was asked to fix:
${lane.rows}

The lane's own report (claims to test, not to trust):
${JSON.stringify(fix, null, 1)}

YOUR LENS: ${lens.text}

Try to REFUTE the claim that the lane's fixes are complete and correct. Report only findings you confirmed by reading the code and, where possible, running a test, a probe or a native snap; an unconfirmed suspicion goes in with confirmed=false. Do not touch the developer's machine (prefs, install, mod folders, backups/). The owner's PC is shared: run tests from ff9mapkit/ as \`py -m pytest <files> -q -p no:cacheprovider\` (no -n), only the relevant files. Scratch files go in a NEW subfolder of your scratchpad named after your lane and lens. When done, leave the worktree clean (\`git checkout -- . && git clean -fd\`). Do not commit.`
}

function fixupPrompt(lane, state, confirmed) {
  return `Finish lane "${lane.key}" of the no-emoji pass (Dream World IX Workspace, PySide6; package ff9mapkit/ff9mapkit/, tests ff9mapkit/tests/). ${CONTEXT}

SETUP first: you are in a fresh isolated worktree cut from a stale commit. Run
  git checkout -B claude/gui-noemoji-${lane.key}-r ${state.fix.head_sha}
and confirm the head. Load the skill \`working-on-the-ff9-workspace\`.

The rows this lane fixes:
${lane.rows}

Adversarial reviewers CONFIRMED these findings against the lane's work:
${JSON.stringify(confirmed, null, 1)}

Fix each one (or show with evidence that it is not a defect -- reviewers can be wrong; a finding outside this lane's rows can be deferred with a reason). Fence each fix in ${lane.test} and prove the fence fails without the fix. Then run the lane's fence file plus the existing test files of every touched module and report results.
${RULES}
Commit on claude/gui-noemoji-${lane.key}-r. Return the structured report.`
}

async function runLane(lane, base, phase) {
  const fix = await agent(fixPrompt(lane, base, phase),
    { label: `fix:${lane.key}`, phase: phase === 'mech' ? 'Mechanisms' : 'Call sites', schema: FIX_SCHEMA, model: 'opus', isolation: 'worktree' })
  if (!fix || !fix.head_sha) return { lane: lane.key, fix, reviews: [], fixup: null }
  const reviews = (await parallel(LENSES.map(lens => () => agent(reviewPrompt(lane, base, fix, lens),
    { label: `review:${lane.key}:${lens.key}`, phase: 'Review', schema: REVIEW_SCHEMA, model: 'opus', isolation: 'worktree' })))).filter(Boolean)
  const confirmed = reviews.flatMap(r => r.findings || []).filter(f => f.confirmed)
  if (confirmed.length === 0) return { lane: lane.key, fix, reviews, fixup: null }
  const fixup = await agent(fixupPrompt(lane, { fix }, confirmed),
    { label: `fixup:${lane.key}`, phase: 'Fixup', schema: FIXUP_SCHEMA, model: 'opus', isolation: 'worktree' })
  return { lane: lane.key, fix, reviews, fixup }
}

phase('Mechanisms')
const mech = await runLane({ key: 'mech', test: 'ff9mapkit/tests/test_gui_no_emoji.py (the censuses) and ff9mapkit/tests/test_workspace_marks_b10.py (M1-M4)', rows: MECH_ROWS }, BASE, 'mech')
const mechHead = (mech.fixup && mech.fixup.head_sha) || (mech.fix && mech.fix.head_sha)
if (!mechHead) return { mech, lanes: [], failed: 'mechanism lane produced no head' }
log(`mechanisms at ${mechHead}; four call-site lanes start there`)

phase('Call sites')
const lanes = await pipeline(LANES, lane => runLane(lane, mechHead, 'sites'))
return { mech, mechHead, lanes }
