"""Fences for the stage_text lane of GUI audit batch 9's tail: the empty stages' messages read whole.

* E1 -- an empty stage says what would give it something to draw: the Behavior stage 'No positions to draw --
  behavior units bind to named [[npc]]s with pos.', the Cutscene stage 'Nothing to stage yet -- a cast member, a
  marker, or the player spawn gives this scene a floor.' Each was ONE line from a fixed scene point, so it ran
  past the stage's right edge and the sentence that tells the author what to add was cut: natively the
  Cutscene message painted x=31 to 813 in a 661 px stage at 150% (cut after 'gives'), and to 647 against 627 at
  125% on the default window's short stage; the Behavior message to 646 against 627 at 150% there.

  Batch 9's fixup had just built the mechanism for the Cutscene stage's 'N movement targets unresolved' placard:
  wrap the words to the room from where the text paints to the stage's right edge, as many lines as the stage's
  height holds (the last elided), the whole sentence in the tooltip. It is now the base stage's, ONE mechanism
  every screen-fixed stage text that is no name goes through (``StageCanvas._add_placard`` / ``_fit_placard``),
  spent by both empty messages and the honesty placard, and run first in every label pass -- a draw, a fit, a
  zoom step, a resize, a text-size step, a pan once it rests. The empty branch of each draw now runs that pass
  (it returned before it), so a text-size step re-judges the message too.

THE GEOMETRY IS JUDGED BY THE SHARED ORACLE (tests/_stage_hint_oracle.py): where each text PAINTS, from each
item's own device transform, against the viewport -- never the stage's registry of placards. Offscreen widths
are fiction, so the offscreen fences only relate the live message to its own font and its own stage (each
stage is sized from the message's own one-line width); the real fonts are the two native children -- the
shipped surfaces through tools/gui_snap.py (``behavior:empty`` / ``cutscene:empty`` at 100/110/125/150 in the
1280 px window) and a census of stage sizes, resizes and dial steps. Each is calibrated on the very stage it
judges: with the fit turned off and the message one line again, as before, the oracle finds it past the edge.

Nothing here reads this machine: every game lookup lands on an EMPTY tmp game folder with the fall-through
closed (in the native children too), prefs are the root conftest's pin, and every widget is parked by qt_drain
(THE GC-CHILD LAW); the native children free each stage through Qt's deferred delete.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("PySide6", reason="GUI extra not installed")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")

_TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(_TESTS))

from _stage_hint_oracle import placard_faults, placard_texts   # noqa: E402  (tests/ is on sys.path)

#: each empty stage's message, the words the author must be able to read whole
WORDS = {"behavior": "No positions to draw — behavior units bind to named [[npc]]s with pos.",
         "cutscene": "Nothing to stage yet — a cast member, a marker, or the player spawn gives this scene a floor."}

# a [behavior] block whose units bind to [[npc]]s with no pos, and no [player]: nothing has a position (gui_snap's
# behavior:empty field, as the parsed dict); one narration scene in a field with nothing placed (cutscene:empty)
_UNPLACED = {"field": {"name": "UNPLACED", "id": 30992}, "npc": [{"name": "watch"}, {"name": "ward"}],
             "behavior": {"unit": [{"npc": n, "hp": 3, "branch": [{"do": {"hold_post": True}}]}
                                   for n in ("watch", "ward")]}}
_HOLLOW = {"field": {"name": "HOLLOW", "id": 30993},
           "cutscene": [{"requires_scenario": 100,
                         "steps": [{"say": "Dusk falls over an empty glen."}, {"wait": 30}]}]}


@pytest.fixture(autouse=True)
def _no_real_install(tmp_path, monkeypatch):
    """Every game lookup lands on an EMPTY tmp game folder, never the developer's install: the folder is made
    first (find_game_path trusts a path only when it exists) and the fall-through is closed
    (tests/test_worldforest.py's _no_real_install)."""
    from ff9mapkit import config
    game = tmp_path / "game"
    game.mkdir()
    monkeypatch.setenv("FF9_GAME_PATH", str(game))
    for var in ("FF9_MOD_FOLDER", "FF9_REPO"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, probe, lambda: [])
    return game


def test_no_test_here_finds_the_real_install(_no_real_install):
    from ff9mapkit import config
    assert Path(config.find_game_path()) == _no_real_install


@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    """THE GC-CHILD LAW: every widget a test built is parked by qt_drain, never left to a GC pass."""
    yield
    qt_drain()


# ------------------------------------------------------------------------------------------------ the stages
def _host_stage(app, which, scale, size):
    """An empty stage inside a host that carries the app's sheet at the dial (the chips' font comes from it), fed
    the real projection of a field with nothing placed, at its fit."""
    from PySide6.QtWidgets import QVBoxLayout, QWidget
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace import behaviorscan, cutscenescan, style
    from ff9mapkit.workspace.behaviordoc import StageCanvas
    from ff9mapkit.workspace.cutscenedoc import CutsceneStage
    pal = pick_palette("nord")
    h = QWidget()
    h.setStyleSheet(style.qss(pal, scale=scale))
    lay = QVBoxLayout(h)
    lay.setContentsMargins(0, 0, 0, 0)
    c = (StageCanvas if which == "behavior" else CutsceneStage)(pal, scale=scale)
    lay.addWidget(c)
    h.resize(*size)
    h.show()
    app.processEvents()
    if which == "behavior":
        m = behaviorscan.stage_model(_UNPLACED)
        assert m["bounds"] is None, "premise: nothing in the unplaced field has a position"
        c.set_model(m, None, refit=True)
    else:
        m = cutscenescan.stage_model(_HOLLOW, 0)
        assert not (m["markers"] or m["cast"] or m["obstacles"] or m["solids"] or m["player"]), \
            "premise: nothing in the hollow field is placed"
        c.set_scene(m, refit=True)
    app.processEvents()
    c._fit()
    return h, c


def _message(c):
    """The one placard an empty stage paints (read from the scene, oracle-style)."""
    ps = placard_texts(c)
    assert len(ps) == 1, f"an empty stage paints one message, not {[p['text'] for p in ps]}"
    return ps[0]


def _one_line_px(c, which):
    """How wide the message is on ONE line, at the font it paints in (the live widget's own font metrics)."""
    from PySide6.QtGui import QFontMetricsF
    return QFontMetricsF(_message(c)["item"].font()).horizontalAdvance(WORDS[which])


def _as_before(app, c, which):
    """The stage as it was before the fix -- the message one line, no fit -- judged by the oracle; then the fit put
    back and the stage judged again. Returns (the faults before, the faults after)."""
    msg = _message(c)["item"]
    c._fit_placard = lambda: None                  # an instance attribute over the method, taken off below
    try:
        msg.setText(WORDS[which])
        c._decollide_labels()
        was = placard_faults(c)[0]
    finally:
        del c._fit_placard
    c._decollide_labels()
    app.processEvents()
    return was, placard_faults(c)[0]


def _whole_inside(c, which, at):
    """The faults of an empty stage's message, in words: painted past the stage, or a word lost or cut."""
    faults, _v = placard_faults(c)
    p = _message(c)
    if p["text"].split() != WORDS[which].split():
        faults.append(f"the message reads {p['text']!r}, not the whole sentence")
    if p["tip"] != WORDS[which]:
        faults.append(f"the message's tooltip is {p['tip']!r}")
    return [f"{at}: {f}" for f in faults]


# --------------------------------------------------------------------------------------- E1, offscreen logic
@pytest.mark.parametrize("which", ["behavior", "cutscene"])
@pytest.mark.parametrize("scale", [100, 110, 125, 150])
@pytest.mark.parametrize("share", [0.75, 0.5])
def test_an_empty_stage_narrower_than_its_message_says_it_whole_inside_the_stage(app, which, scale, share):
    """The stage is cut to a share of the message's own one-line width (the live font's, so the relation holds
    whatever the font database measures): the message wraps to it and paints inside the stage, every word whole,
    the whole sentence in its tooltip. Calibrated on the same stage: one line, as before, it paints past the
    right edge -- and the fit puts it back clean."""
    _h, c = _host_stage(app, which, scale, (800, 500))
    w = int(_one_line_px(c, which) * share)
    _h, c = _host_stage(app, which, scale, (w, 500))
    at = f"{which} {scale}% {c.viewport().width()}x{c.viewport().height()}"
    assert _whole_inside(c, which, at) == []
    assert "\n" in _message(c)["text"], f"{at}: premise -- the stage is too narrow for one line"
    was, after = _as_before(app, c, which)
    assert any("past the" in f for f in was), f"calibration: one line, as before, fits the stage {was}"
    assert after == [], f"{at}: the stage did not come back clean {after}"


@pytest.mark.parametrize("which", ["behavior", "cutscene"])
def test_a_resize_judges_the_empty_message_again(app, which):
    """Dragging the split narrower re-wraps the message to the room it has now, and wider again puts it back on
    one line -- the resize runs the label pass, and the pass fits the message first. (The Behavior stage keeps
    its zoom on a resize; the Cutscene stage re-fits.)"""
    h, c = _host_stage(app, which, 100, (800, 400))
    wide = int(_one_line_px(c, which) * 1.4)
    h.resize(wide, 400)
    app.processEvents()
    c._fit()
    assert "\n" not in _message(c)["text"], "premise: the wide stage holds the message on one line"
    assert _whole_inside(c, which, "wide") == []
    h.resize(int(wide * 0.45), 400)
    app.processEvents()
    assert "\n" in _message(c)["text"], "the narrowed stage kept the message on one line"
    assert _whole_inside(c, which, "narrowed") == []
    h.resize(wide, 400)
    app.processEvents()
    assert "\n" not in _message(c)["text"], "the widened stage kept the message wrapped"
    assert _whole_inside(c, which, "widened") == []


@pytest.mark.parametrize("which", ["behavior", "cutscene"])
def test_a_text_size_step_judges_the_empty_message_again(app, which):
    """A stage that holds the message on one line at 100%: turned to 150% the message grows past it, and the
    redraw the dial runs wraps it whole inside the stage (the empty branch returned before the label pass, so
    nothing re-judged it); back at 100% it is one line again."""
    h, c = _host_stage(app, which, 100, (800, 400))
    h.resize(int(_one_line_px(c, which) * 1.25), 400)
    app.processEvents()
    c._fit()
    assert "\n" not in _message(c)["text"], "premise: the stage holds the 100% message on one line"
    c.set_scale(150)
    app.processEvents()
    assert _one_line_px(c, which) > c.viewport().width(), "premise: at 150% one line is wider than the stage"
    assert "\n" in _message(c)["text"], "the dial step left the 150% message on one line"
    assert _whole_inside(c, which, "150%") == []
    c.set_scale(100)
    app.processEvents()
    assert "\n" not in _message(c)["text"], "back at 100% the message stayed wrapped"
    assert _whole_inside(c, which, "100%") == []


@pytest.mark.parametrize("which", ["behavior", "cutscene"])
def test_a_stage_too_short_for_every_line_elides_the_last_and_keeps_the_sentence_in_its_tooltip(app, which):
    """Too short and narrow for every line: the message paints inside the stage still, its first words first, the
    last line elided, the whole sentence in its tooltip (the honesty placard's own rule)."""
    _h, c = _host_stage(app, which, 150, (800, 400))
    w = int(_one_line_px(c, which) * 0.3)
    _h, c = _host_stage(app, which, 150, (w, 90))
    p = _message(c)
    assert placard_faults(c)[0] == []
    assert "…" in p["text"], f"premise: the short stage cannot hold every line {p['text']!r}"
    assert p["text"].split()[0] == WORDS[which].split()[0], "the message lost its first word"
    assert p["tip"] == WORDS[which]


def test_one_mechanism_fits_every_stage_text_that_is_no_name(app):
    """THE CALL-SITE LAW: every text a stage paints that is no name -- both empty messages and the Cutscene stage's
    honesty placard -- is fitted by the base stage's one mechanism; the Cutscene stage keeps no fit of its own.
    Judged from the scene: on a stage narrower than each text's one line, each top-level text wraps inside the
    stage and carries its whole sentence in its tooltip."""
    from ff9mapkit.workspace.behaviordoc import StageCanvas
    from ff9mapkit.workspace.cutscenedoc import CutsceneStage
    assert "_fit_placard" not in CutsceneStage.__dict__ and "_decollide_labels" not in CutsceneStage.__dict__, \
        "the Cutscene stage grew a placard fit of its own"
    assert "_fit_placard" in StageCanvas.__dict__
    h, c = _host_stage(app, "cutscene", 150, (800, 400))
    c.set_scene({"markers": [{"name": "sw", "x": -2000, "z": -1000}, {"name": "se", "x": 2000, "z": -1000}],
                 "obstacles": [], "solids": [], "player": None, "cast": [], "legs": [], "unresolved": 2},
                refit=True)
    app.processEvents()
    c._fit()
    (p,) = placard_texts(c)
    assert p["item"].data(0) == "unresolved" and c._placard[0] is p["item"]
    from PySide6.QtGui import QFontMetricsF
    h.resize(int(QFontMetricsF(p["item"].font()).horizontalAdvance(p["tip"]) * 0.6), 400)
    app.processEvents()
    (p,) = placard_texts(c)
    assert "\n" in p["text"] and p["text"].split() == p["tip"].split() and p["tip"].startswith("2 movement")
    assert placard_faults(c)[0] == []
    for which in WORDS:                           # and each empty message is one of the same placards
        _h, e = _host_stage(app, which, 150, (300, 400))
        assert _one_line_px(e, which) > e.viewport().width(), f"premise: {which}'s one line is wider than the stage"
        assert _message(e)["item"].data(0) == "empty" and "\n" in _message(e)["text"]
        assert _whole_inside(e, which, which) == []


# ------------------------------------------------------------------------------------------ the native fences
def _native(code, *args, timeout=900):
    """Run ``code`` in a child on the NATIVE platform (offscreen stubs the font DB), cwd the kit, TEMP inside the
    test's tmp folder. Skips where no native Qt platform comes up."""
    import ff9mapkit
    pkg_root = Path(ff9mapkit.__file__).resolve().parent.parent
    env = {k: v for k, v in os.environ.items() if k != "QT_QPA_PLATFORM"}
    env["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run([sys.executable, "-c", code, *map(str, args)], capture_output=True, timeout=timeout,
                       env=env, cwd=str(pkg_root))
    lines = r.stdout.decode("utf-8", "replace").strip().splitlines()
    err = r.stderr.decode("utf-8", "replace")[-1500:]
    if "QT-PLATFORM-UP" not in lines:
        pytest.skip(f"no native Qt platform here: {err}")
    assert r.returncode == 0, f"the measuring child crashed AFTER Qt came up:\n{err}"
    out = json.loads(lines[-1])
    if out["platform"] in ("offscreen", "minimal"):
        pytest.skip(f"no native font database ({out['platform']})")
    assert Path(out["file"]).resolve().is_relative_to(pkg_root)
    return out


#: what the children judge against, handed over as their second argument (a child imports no test module: this
#: one sets QT_QPA_PLATFORM=offscreen at import, which would take the child's native fonts away)
_CHILD_DATA = json.dumps([WORDS, _UNPLACED, _HOLLOW])

# The pins every child takes before it imports the kit: the game is an EMPTY tmp folder with the fall-through
# closed, the deploy state answers "no game", TEMP and LOCALAPPDATA are inside the test's tmp folder.
_CHILD_PINS = r'''
import json, os, sys, tempfile
from pathlib import Path
os.environ.pop("QT_QPA_PLATFORM", None)
TMP = Path(sys.argv[1])
for var in ("TEMP", "TMP"):
    os.environ[var] = str(TMP)
tempfile.tempdir = None
os.environ["LOCALAPPDATA"] = str(TMP / "localappdata")
(TMP / "game").mkdir(exist_ok=True)
os.environ["FF9_GAME_PATH"] = str(TMP / "game")
for var in ("FF9_MOD_FOLDER", "FF9_REPO"):
    os.environ.pop(var, None)
sys.path.insert(0, os.getcwd())
sys.path.insert(0, "tests")
from ff9mapkit import config
config._read_user_config = lambda: {}
for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
    setattr(config, probe, lambda: [])
from ff9mapkit.editor import jobs
jobs.detect_game_mod = lambda repo_root=None: None
jobs.detect_deploy_target = lambda repo_root=None: ("FF9CustomMap", None)
(TMP / "scroll_out").mkdir(exist_ok=True)
jobs.scroll_out_dir = lambda repo_root: TMP / "scroll_out"
from _stage_hint_oracle import hint_faults, placard_faults, placard_texts
WORDS, _UNPLACED, _HOLLOW = json.loads(sys.argv[2])


def judge(c, which, at):
    """Every fault of an empty stage's message, in words; and the message as it paints."""
    out = [f"{at}: {f}" for f in placard_faults(c)[0]]
    out += [f"{at}: {f}" for f in hint_faults(c)[0]]
    ps = placard_texts(c)
    if len(ps) != 1:
        return out + [f"{at}: {len(ps)} messages"], None
    p = ps[0]
    if p["text"].split() != WORDS[which].split():
        out.append(f"{at}: the message reads {p['text']!r}")
    if p["tip"] != WORDS[which]:
        out.append(f"{at}: the tooltip reads {p['tip']!r}")
    return out, p


def as_before(c, which):
    """The faults with the message one line and no fit, as before the fix; then the fit put back."""
    item = placard_texts(c)[0]["item"]
    c._fit_placard = lambda: None
    item.setText(WORDS[which])
    c._decollide_labels()
    was = placard_faults(c)[0]
    del c._fit_placard
    c._decollide_labels()
    return was
'''

# The shipped surfaces, built by tools/gui_snap.py itself (its pinned prefs, its demo fields, its 1280 px window),
# each measured where gui_snap would grab it -- its _grab is swapped in the CHILD for the measurement (nothing is
# written).
_SNAP_CHILD = _CHILD_PINS + r'''
import importlib.util
from types import SimpleNamespace
spec = importlib.util.spec_from_file_location("gui_snap", str(Path(os.getcwd()).parent / "tools" / "gui_snap.py"))
gs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gs)                      # native or nothing: it refuses offscreen
print("QT-PLATFORM-UP", flush=True)
import ff9mapkit
seen, SCALE = {}, [100]


def measure(ctx, name, w):
    which = name.split("-")[0]
    if name not in ("behavior-empty", "cutscene-empty") or f"{which} {SCALE[0]}" in seen:
        return
    gs._settle()
    c = w.cutscene_doc.canvas if which == "cutscene" else w.behavior_doc.canvas
    at = f"{which} {SCALE[0]}%"
    faults, p = judge(c, which, at)
    seen[f"{which} {SCALE[0]}"] = {"faults": faults, "stage": [c.viewport().width(), c.viewport().height()],
                                   "lines": p["text"].count("\n") + 1 if p else 0,
                                   "before": as_before(c, which), "after": placard_faults(c)[0]}


gs._grab = measure                               # the child's own module name: no PNG, no report
for s in (100, 110, 125, 150):
    SCALE[0] = s
    ctx = gs._Ctx(SimpleNamespace(theme="nord", scale=s, guided="guided", width=1280, height=850,
                                  out=str(TMP / "snaps")))
    gs.snap_behavior(ctx, "empty")
    gs.snap_cutscene(ctx, "empty")
print(json.dumps({"platform": gs.app.platformName(), "file": ff9mapkit.__file__, "seen": seen}))
'''


def test_the_shipped_empty_stages_read_whole_at_every_rung_natively(tmp_path):
    """Natively, through tools/gui_snap.py in the 1280 px nord window -- ``behavior:empty`` and ``cutscene:empty``
    at 100/110/125/150%: each empty stage's message paints inside the stage, every word whole, the whole sentence
    in its tooltip, and the zoom hint keeps off it. Calibrated on the same stages: one line, as before, the
    message ran past the stage's right edge at 150% on both (the reported defect), and the fit put it back."""
    out = _native(_SNAP_CHILD, tmp_path, _CHILD_DATA)
    seen = out["seen"]
    assert set(seen) == {f"{w} {s}" for w in ("behavior", "cutscene") for s in (100, 110, 125, 150)}, seen
    for k, m in seen.items():
        assert m["faults"] == [], f"{k} on a {m['stage']} stage: {m['faults']}"
        assert m["after"] == [], f"{k}: the stage did not come back clean {m['after']}"
    for k in ("behavior 150", "cutscene 150"):
        assert any("past the" in f for f in seen[k]["before"]), f"calibration: one line fits {k} {seen[k]}"
        assert seen[k]["lines"] >= 2, f"calibration: {k} wrapped {seen[k]}"


# A census with real fonts: both empty stages, the four rungs, five stage sizes (the default window's short stages
# and two narrow ones), each judged at its fit, dragged narrower and wider, then turned to another rung. Every
# stage is destroyed through Qt's own deferred delete before the next is built, and the child reports how many
# are still alive at the end.
_CENSUS_CHILD = _CHILD_PINS + r'''
from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtWidgets import QApplication
app = QApplication([])
print("QT-PLATFORM-UP", flush=True)
import ff9mapkit
from ff9mapkit.editor import theme
from ff9mapkit.workspace import behaviorscan, cutscenescan, style
from ff9mapkit.workspace.behaviordoc import StageCanvas
from ff9mapkit.workspace.cutscenedoc import CutsceneStage
from ff9mapkit.workspace.shell import _apply_app_theme
pal = theme.pick_palette("nord")
_apply_app_theme(app, pal)
NEXT = {100: 150, 110: 125, 125: 100, 150: 110}
bad, before, wrapped, cases = [], [], 0, 0
for which in ("behavior", "cutscene"):
    for scale in (100, 110, 125, 150):
        for w, h in ((629, 181), (663, 236), (711, 236), (420, 181), (360, 300)):
            app.setStyleSheet(style.qss(pal, "comfortable", scale))
            c = (StageCanvas if which == "behavior" else CutsceneStage)(pal, scale=scale)
            c.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
            c.resize(w, h)
            c.show()
            app.processEvents()
            if which == "behavior":
                c.set_model(behaviorscan.stage_model(_UNPLACED), None, refit=True)
            else:
                c.set_scene(cutscenescan.stage_model(_HOLLOW, 0), refit=True)
            app.processEvents()
            c.repaint()                                                 # the first paint runs the pending fit
            app.processEvents()
            at = f"{which} {scale}% {w}x{h}"
            steps = [(at, None)] + [(f"{at} -> {nw}x{nh}", (nw, nh)) for nw, nh in ((w - 100, h), (w + 120, h + 80))]
            for label, size in steps:
                if size:
                    c.resize(*size)                                     # the split dragged both ways
                    app.processEvents()
                cases += 1
                faults, p = judge(c, which, label)
                bad.extend(faults)
                wrapped += bool(p and "\n" in p["text"])
                if size is None and any("past the" in f for f in as_before(c, which)):
                    before.append(label)
                    bad.extend(f"{label} (fit put back): {f}" for f in placard_faults(c)[0])
            app.setStyleSheet(style.qss(pal, "comfortable", NEXT[scale]))
            c.set_scale(NEXT[scale])                                    # the dial turned
            app.processEvents()
            cases += 1
            faults, p = judge(c, which, f"{at} -> {NEXT[scale]}%")
            bad.extend(faults)
            c.hide()
            c.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            app.processEvents()
alive = sum(isinstance(x, StageCanvas) for x in app.topLevelWidgets())
print(json.dumps({"platform": app.platformName(), "file": ff9mapkit.__file__, "bad": bad, "before": before,
                  "wrapped": wrapped, "cases": cases, "alive": alive}))
'''


def test_the_empty_messages_read_whole_across_stage_sizes_drags_and_dial_steps_natively(tmp_path):
    """Real fonts: both empty stages at 100/110/125/150%, in the default window's short stages and two narrow
    ones, each at its fit, dragged narrower and wider, then turned to another rung (160 judgements). After every
    step the message paints inside the stage, every word whole, the whole sentence in its tooltip, and the zoom
    hint keeps off it. The census is not vacuous: one line, as before, the message ran past the edge on the
    reported stages (Behavior 150% at 629x181, Cutscene 125% at 629x181 and 150% at 663x236) and on the narrow
    ones, and the fit wrapped it on many. It leaves no stage alive behind it (THE GC-CHILD LAW)."""
    out = _native(_CENSUS_CHILD, tmp_path, _CHILD_DATA)
    assert out["cases"] == 160
    assert out["bad"] == [], "\n".join(out["bad"][:40])
    for k in ("behavior 150% 629x181", "cutscene 125% 629x181", "cutscene 150% 663x236", "behavior 125% 360x300"):
        assert k in out["before"], f"calibration: one line, as before, fit {k}: {out['before']}"
    assert out["wrapped"] >= 30, f"calibration: the fit wrapped too few messages {out}"
    assert out["alive"] == 0, f"{out['alive']} stages are still alive at the census's end"
