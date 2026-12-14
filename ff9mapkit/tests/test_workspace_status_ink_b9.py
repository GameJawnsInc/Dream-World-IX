"""Status-ink fences, batch 9 (GUI audit, found while integrating the batch): WORDS inked in a RAW status hue.

Batch 9's R3 moved the Inspector's warning text off the raw ``warn`` hue onto its derived text rung. The same
class stood elsewhere: words inked in ``pal["warn"]`` / ``["error"]`` / ``["success"]`` -- the hues fenced at
3.0, the NON-text floor, because their first job is shapes -- where text needs 4.5.

* I1 -- the sites. The Behavior stage's refuge flag ('⚑N unit'), its jam label ('✕ off-mesh ~Nu' / '✕ floor
  break (no seam)'), its wall-hug label ('Nu from a wall') and its pursuit caption; the Cutscene stage's verdict
  ('step N stalls here') and its 'N movement targets unresolved' placard; the tuning dialog's two warnings.
  Measured on their grounds: the stages' ``surface`` -- warn 3.31 solarized-light, 4.05 solarized-dark, 4.30
  light; error 3.10 solarized-dark, 3.12 nord, 3.82 gruvbox, 3.98 solarized-light, 4.23 dracula -- and the
  dialog's ``bg`` -- warn 3.89 light, 3.14 solarized-light. The stages now ink every status word through ONE
  helper (``StageCanvas._derived``, the stage's road to ``editor/theme.py derive``), re-derived whenever the
  stage holds another palette; the tuning dialog's warnings are ``widgets.notice(kind="warn")``, which the app
  sheet inks ``$warn_text``, and no '⚠' leads them (natively it paints as a colour emoji, not in the ink). The
  stages' markers, pens and lines keep the canonical hue (a shape's floor is 3.0; the lowest on ``surface`` is
  error in solarized-dark, 3.10). So do the setup dialog's status MARKS -- SVG icons now (``icons.py`` alert-*):
  its '⚠' glyph, too, painted as a colour emoji natively -- and the map card's status dot.
* I2 -- the fences. (a) contrast, read from what PAINTS: each stage word's brush against the stage's own
  background brush, through real StageCanvas / CutsceneStage instances fed a model that draws every such word,
  in all 8 palettes; the stages again across a LIVE theme switch, each through its real doc's ``retheme``; the
  tuning dialog's two warnings from its rendered pixels (their ink IS ``warn_text``), built for real with a bare
  journey and a malformed block under the app's sheet. (b) a call-site census: an AST scan of
  ``workspace/*.py`` that fails on any raw status hue handed to TEXT ink, with an explicit, commented allow-list
  that names one INK -- ``(file, function, sink, the ink's own source)`` and how many times it occurs -- never a
  whole function, so a second raw ink beside an exempt one is a fault.

  What the census follows, each calibrated below: a hue through a local name, a ``for`` over hue pairs, a dict of
  hues, a helper's return (per tuple element), an ATTRIBUTE set in one method and read in another
  (``self._ink = derive(...)``, ``self._hue = pal["warn"]``), a palette's ``.get("warn")``, a computed key
  (``pal[hue]`` with ``hue = "warn" if bad else ...``), a LOOKUP helper handed a status key
  (``self._derived("warn")``, ``self._icon_color("error")`` -- ``derive`` keeps the raw keys, so the stage's own
  road returns the raw hue for one), and a WRAPPER that hands an argument on to a text sink (a ``_caption(text,
  color)`` around ``_label``; a ``_chip(text, kind)`` whose key indexes its ink). Its sinks: a stage ``_label`` /
  ``_add_placard`` / map ``_pill`` argument (``_pill``'s ``(text, ink)`` pairs judged one by one), a chip's ink,
  ``setForeground`` / ``setDefaultTextColor`` / ``setTextColor``, a QPalette text role (``QPalette.WindowText``
  or ``QPalette.ColorRole.WindowText``, through ``setColor`` / ``setBrush`` or a role dict), an item model's
  ``ForegroundRole``, a text item's brush (bound directly, through a wrapper such as ``self._child(...)``, on an
  attribute, or under a dict key), a QPainter pen that a ``drawText`` in the same function writes with, and a
  CSS/QSS ``color:`` / ``selection-color:`` or an HTML ``color=`` in an f-string, ``%``, ``.format`` or ``+``.
  What it does NOT follow (no site does today; a new one would need a calibration row first): a hue carried in a
  container other than a dict or tuple literal, an ALIAS of a lookup or wrapper (``f = self._label``), a palette
  under a name that is neither pal / palette / dpal nor bound from ``derive`` / ``pick_palette``, a key built at
  run time (``"wa" + "rn"``), and a pen set in one function for a ``drawText`` in another. A helper is known by its
  NAME: a call is judged against every definition of that name, each by its own parameters -- an over-reach that
  can only add a finding, never hide one.
* I3 -- ``CutsceneStage._placard`` was a property whose only reader was a test (test_workspace_stage_toml_b9's
  K3 fence). The fence finds the placard in the scene now (the shared oracle's ``placard_texts``) and builds
  the sentence it must say from the model; the property is gone. Fenced here: nothing in the package defines
  or reads it.

Colour is font-independent, so the offscreen colour reads hold (the skill's probe discipline); the pixels
natively are ``behavior:stage`` / ``behavior:clash`` / ``cutscene:staged`` / ``cutscene:unresolved`` /
``dlg:tuning`` / ``dlg:setup``. The setup marks' and the tuning notices' native face (no colour emoji) is the
snaps' to show: offscreen draws every glyph as a box in its ink, so only the fact that the mark is an icon and
the notice carries no '⚠' can be fenced here.

Nothing here reads the developer's machine: every install lookup answers "no game" (``_no_real_install``),
prefs live under ``tmp_path``, the setup dialog's health report is a fixture, and every widget is parked by
``qt_drain`` (THE GC-CHILD LAW).
"""
from __future__ import annotations

import ast
import os
import re
import tomllib
from collections import Counter
from pathlib import Path

import pytest

pytest.importorskip("PySide6", reason="GUI extra not installed")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
os.environ.setdefault("FF9MAPKIT_NO_AUDIO", "1")

from PySide6.QtCore import QPoint, QRect, QRectF, Qt                          # noqa: E402
from PySide6.QtGui import QImage, QPainter                                    # noqa: E402
from PySide6.QtWidgets import (                                               # noqa: E402
    QApplication, QGraphicsEllipseItem, QGraphicsLineItem, QGraphicsSimpleTextItem, QLabel, QWidget,
)

from ff9mapkit import campaign, config, health, prefs                         # noqa: E402
from ff9mapkit.editor.theme import THEMES, _contrast, derive, pick_palette    # noqa: E402
from ff9mapkit.workspace import behaviorscan, icons, mapview, setupdialog, style   # noqa: E402
from ff9mapkit.workspace.behaviordoc import BehaviorDoc, StageCanvas          # noqa: E402
from ff9mapkit.workspace.cutscenedoc import CutsceneDoc, CutsceneStage        # noqa: E402
from ff9mapkit.workspace.tuningdialog import TuningDialog                     # noqa: E402

from tests.test_behaviordoc import demo_raw                                   # noqa: E402
from tests.test_cutscenedoc import FIELD_TOML, _mesh_bytes                    # noqa: E402

PALETTES = tuple(THEMES)                       # all 8
TEXT_FLOOR, SHAPE_FLOOR = 4.5, 3.0
_WORKSPACE = Path(__file__).resolve().parents[1] / "ff9mapkit" / "workspace"


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_real_install(monkeypatch, tmp_path):
    """NEVER THE REAL INSTALL: every install lookup answers "no game" (tests/test_worldforest.py's pin), and the
    prefs file lives under ``tmp_path``."""
    monkeypatch.delenv("FF9_GAME_PATH", raising=False)
    monkeypatch.delenv("FF9_MOD_FOLDER", raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for name in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, name, lambda: [])
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    """Widgets are parked HERE, never freed by a forced GC pass mid-test (THE GC-CHILD LAW's teardown half)."""
    yield
    qt_drain()


def _pump(app, n=4):
    for _ in range(n):
        app.processEvents()


def _hex(c):
    return c.name()


# ============================================================================ the stages' models
# The Behavior stage: a flee unit's two refuges, a post, and a sweep that paints every verdict word -- an
# off-mesh jam, a floor break, a wall hug and a pursuit caption (SweepResult is the real dataclass).
_BEHAVIOR_MODEL = {
    "posts": [{"name": "raider", "unit": "raider", "x": 0, "z": 0, "pooled": False}],
    "routes": [], "rings": {}, "scans": [], "wanders": [], "player": (0, -600),
    "refuges": [{"unit": "raider", "points": [(600, 400), (-600, 400)]}],
    "bounds": (-600, -600, 600, 400),
}


def _sweep():
    return behaviorscan.SweepResult(
        ok=True,
        jams=[{"a": (-400, 0), "b": (400, 0), "t0": 0.25, "t1": 0.5, "mid": (-100, 0), "span": 40},
              {"a": (-400, 200), "b": (400, 200), "t0": 0.4, "t1": 0.6, "mid": (0, 200), "span": 0,
               "kind": "floor"}],
        hugs=[{"a": (-400, -300), "b": (400, -300), "minwall": 35}],
        pursuits=[{"unit": "raider", "tested": 10, "blocked": 5,
                   "worst": [{"a": (-300, -500), "b": (300, -500), "mid": (0, -500)}]}])


#: every status WORD the Behavior stage paints for that model -> the hue it reports (its text rung inks it)
_BEHAVIOR_WORDS = {"⚑1 raider": "warn", "⚑2 raider": "warn", "✕ off-mesh ~40u": "error",
                   "✕ floor break (no seam)": "error", "35u from a wall": "warn",
                   "raider pursuit jams (50% of pairs)": "warn"}
#: the shapes beside them -> the canonical hue they keep (anchor tags for markers, item tags for lines)
_BEHAVIOR_MARKS = {"refuge": "warn", "jam": "error", "pursuit": "warn", "post": "success"}
_BEHAVIOR_LINES = {"jam": "error", "hug": "warn", "pursuit": "warn"}

# The Cutscene stage: two markers, one painted stall verdict and three unresolved movement targets.
_CUTSCENE_MODEL = {"markers": [{"name": "door", "x": -400, "z": 300}, {"name": "well", "x": 400, "z": -300}],
                   "obstacles": [], "solids": [], "player": None, "cast": [], "legs": [], "unresolved": 3,
                   "undrawn": {"place": [0, 1, 2], "who": []}}
_CUTSCENE_VERDICTS = [{"a": (-400, 300), "b": (0, 0), "step": 2, "text": "Cid stalls 40u short of the well"}]
_PLACARD = "Steps 0, 1 and 2 are not drawn: they go to a place this room does not have"
_CUTSCENE_WORDS = {"step 2 stalls here": "error", _PLACARD: "warn"}


def _behavior_stage(app, pal):
    c = StageCanvas(pal)
    c.resize(760, 460)
    c.set_model(dict(_BEHAVIOR_MODEL), "raider", refit=True)
    c.set_verdicts(_sweep())
    _pump(app)
    return c


def _cutscene_stage(app, pal):
    c = CutsceneStage(pal)
    c.resize(760, 460)
    c.set_scene(dict(_CUTSCENE_MODEL), refit=True)
    c.set_verdicts(list(_CUTSCENE_VERDICTS))
    _pump(app)
    return c


def _words(c):
    """``{text: (brush hex, the item)}`` for every word the stage paints: each text item's own brush, its text as
    painted with a wrapped placard's line breaks undone. Read from the scene, never from a registry."""
    out = {}
    for it in c.scene().items():
        if isinstance(it, QGraphicsSimpleTextItem):
            out[" ".join(it.text().split())] = (_hex(it.brush().color()), it)
    return out


def _ground(c):
    """The ground the stage's words sit on: the view's own background brush (what paints behind them)."""
    return _hex(c.backgroundBrush().color())


def _status_word_faults(c, pal, expected):
    """What is wrong with the stage's words, in words: a status word missing (the model must draw it), a status
    word not in its hue's TEXT rung, any word under the 4.5 text floor on the stage's ground."""
    d, ground, words = derive(dict(pal)), _ground(c), _words(c)
    out = []
    for text, hue in expected.items():
        if text not in words:
            out.append(f"premise: {text!r} is not on the stage ({sorted(words)})")
            continue
        ink = words[text][0]
        if ink != d[f"{hue}_text"]:
            out.append(f"{text!r} inks {ink}, not {hue}_text {d[f'{hue}_text']} "
                       f"(raw {hue} is {pal[hue]}: {_contrast(pal[hue], ground):.2f}:1 on {ground})")
    for t, (ink, _it) in words.items():
        if _contrast(ink, ground) < TEXT_FLOOR:
            out.append(f"{t!r} measures {_contrast(ink, ground):.2f}:1 ({ink} on {ground}), under {TEXT_FLOOR}")
    return out


# ============================================================================ I1/I2a: the stages' words
def test_calibration_the_raw_status_hues_fail_the_stage_ground():
    """The fences below can fail: on the stage's ground (``surface``) the RAW hue -- what the words were inked in
    -- is under the text floor in several palettes, so a word put back on it is caught. And the canonical hue
    clears the SHAPE floor everywhere, which is why the markers and lines keep it."""
    under = {(n, k) for n, p in THEMES.items() for k in ("warn", "error")
             if _contrast(p[k], p["surface"]) < TEXT_FLOOR}
    assert {("solarized-light", "warn"), ("light", "warn"), ("solarized-dark", "error"),
            ("nord", "error")} <= under, under
    lows = {(n, k): round(_contrast(p[k], p["surface"]), 2) for n, p in THEMES.items()
            for k in ("warn", "error", "success")}
    assert min(lows.values()) >= SHAPE_FLOOR, lows


@pytest.mark.parametrize("mode", PALETTES)
def test_every_word_on_the_behavior_stage_clears_the_text_floor(app, mode):
    """I1/I2a: the refuge flags, both jam labels, the wall hug and the pursuit caption, read from each word's own
    brush against the stage's background brush: every status word in its hue's TEXT rung, and every word the
    stage paints (the names too) at 4.5 or better."""
    pal = pick_palette(mode)
    c = _behavior_stage(app, pal)
    assert _ground(c) == pal["surface"], "calibration: the stage's ground is its surface"
    assert _status_word_faults(c, pal, _BEHAVIOR_WORDS) == []


@pytest.mark.parametrize("mode", PALETTES)
def test_every_word_on_the_cutscene_stage_clears_the_text_floor(app, mode):
    """I1/I2a: the verdict ('step 2 stalls here') and the honesty placard, from what paints."""
    pal = pick_palette(mode)
    c = _cutscene_stage(app, pal)
    assert _ground(c) == pal["surface"], "calibration: the stage's ground is its surface"
    placard = [it for it in c.scene().items() if isinstance(it, QGraphicsSimpleTextItem)
               and it.data(0) == "unresolved"]
    assert len(placard) == 1 and placard[0].toolTip() == _PLACARD, "premise: the placard says the whole sentence"
    assert _status_word_faults(c, pal, _CUTSCENE_WORDS) == []


def _shape_faults(c, pal, marks, lines):
    """The shapes beside the words keep their CANONICAL hue (a marker's pen, a line's pen) and clear the 3.0
    shape floor on the stage's ground -- the text fix must not have repainted them."""
    ground, out, seen = _ground(c), [], set()
    for it in c.scene().items():
        key = None
        if isinstance(it, QGraphicsEllipseItem) and it.data(2) in marks:
            key, hue = ("marker", it.data(2)), marks[it.data(2)]
        elif isinstance(it, QGraphicsLineItem) and it.data(0) in lines:
            key, hue = ("line", it.data(0)), lines[it.data(0)]
        if key is None:
            continue
        seen.add(key)
        ink = _hex(it.pen().color())
        if ink != pal[hue]:
            out.append(f"a {key[1]} {key[0]} inks {ink}, not its canonical {hue} {pal[hue]}")
        if _contrast(ink, ground) < SHAPE_FLOOR:
            out.append(f"a {key[1]} {key[0]} measures {_contrast(ink, ground):.2f}:1 on {ground}")
    want = {("marker", t) for t in marks} | {("line", t) for t in lines}
    return out + [f"premise: no {t} {k} on the stage" for k, t in sorted(want - seen)]


@pytest.mark.parametrize("mode", PALETTES)
def test_the_stages_shapes_keep_the_canonical_hue_over_the_shape_floor(app, mode):
    """The markers, rings and lines are graphics: their floor is 3.0, every raw status hue clears it on the
    stage's ground in all 8 palettes, and they keep the hue (only the words moved)."""
    pal = pick_palette(mode)
    assert _shape_faults(_behavior_stage(app, pal), pal, _BEHAVIOR_MARKS, _BEHAVIOR_LINES) == []
    assert _shape_faults(_cutscene_stage(app, pal), pal, {"verdict": "error"}, {"verdict": "error"}) == []


def test_the_behavior_stages_words_follow_a_live_theme_switch(app):
    """A theme switch re-inks every status word from the NEW palette -- through the real host: BehaviorDoc's
    retheme hands the stage the palette and re-renders its model (the sweep's verdicts persist across it). A
    text rung derived once and kept would paint the old theme's ink after the switch."""
    doc = BehaviorDoc(pick_palette("dark"))
    try:
        doc.show_field("BGLADE", demo_raw(), None)
        doc.canvas.set_verdicts(_sweep())
        refuges = {t for t in _words(doc.canvas) if t.startswith("⚑")}
        assert refuges, "premise: the demo field's flee unit paints its refuge flags"
        expected = {t: "warn" for t in refuges}
        expected.update({k: v for k, v in _BEHAVIOR_WORDS.items() if not k.startswith("⚑")})
        for mode in ("solarized-light", "light", "nord", "solarized-dark", "dark"):
            pal = pick_palette(mode)
            doc.retheme(pal)
            _pump(app, 2)
            assert _ground(doc.canvas) == pal["surface"], f"calibration: the stage took {mode}'s ground"
            assert _status_word_faults(doc.canvas, pal, expected) == [], mode
    finally:
        doc._sim_timer.stop()
        doc._resweep_timer.stop()


# The Cutscene doc's own fixture (tests/test_cutscenedoc.py owns it), edited so the doc's REAL staging check paints
# both words: scene #0's walk leaves the floor (a stall: 'step 0 stalls here'), and scene #1 is a cast scene whose
# walk names a marker that does not exist (its placard: 'Step 0 is not drawn: ...').
_CUT_TOML = FIELD_TOML.replace('walk = "altar"', "walk = [2000, 2000]").replace(
    '[[cutscene]]\nrequires_scenario = 300\nsteps = [\n  { say = "Dusk falls over the glen." },\n'
    '  { wait = 30 },\n]',
    '[[cutscene]]\nactors = ["Mira"]\nrequires_scenario = 300\n'
    'steps = [ { walk = "nowhere", actor = "Mira" } ]')
_CUT_WORDS = {0: {"step 0 stalls here": "error"},
              1: {"Step 0 is not drawn: it goes to a place this room does not have": "warn"}}


def test_the_cutscene_stages_words_follow_a_live_theme_switch(app, tmp_path):
    """The same switch on the Cutscene stage, through its real host: a CutsceneDoc fed the cutscene fixture, its
    staging checked for real (the verdict rows live on the doc), then ``CutsceneDoc.retheme`` -- the stage's
    retheme and the model re-fed from the doc -- per palette, on each scene: the verdict and the placard ink from
    the new palette. The stage is left holding the OLD palette's words before each switch."""
    assert 'walk = "nowhere"' in _CUT_TOML and "walk = [2000, 2000]" in _CUT_TOML, "the fixture edits must land"
    p = tmp_path / "GLEN.field.toml"
    p.write_text(_CUT_TOML, encoding="utf-8")
    (tmp_path / "walkmesh.bgi").write_bytes(_mesh_bytes())
    doc = CutsceneDoc(pick_palette("dark"))
    try:
        doc.show_field("GLEN", tomllib.loads(_CUT_TOML), p)
        doc.stage_now(sync=True)
        assert [v["scene"] for v in doc._verdicts] == [0], f"premise: scene #0 stalls {doc._verdicts}"
        prev = "dark"
        for mode in ("solarized-light", "nord", "light", "solarized-dark", "gruvbox-dark"):
            pal = pick_palette(mode)
            for scene in (0, 1):
                doc.retheme(pick_palette(prev))
                doc.rail.setCurrentRow(scene)          # the stage paints this scene in the OLD palette
                _pump(app, 2)
                doc.retheme(pal)                       # ...and the switch must re-ink it
                _pump(app, 2)
                assert doc._scene == scene
                assert _ground(doc.canvas) == pal["surface"], f"calibration: the stage took {mode}'s ground"
                assert _status_word_faults(doc.canvas, pal, _CUT_WORDS[scene]) == [], (mode, scene)
            prev = mode
    finally:
        doc._restage_timer.stop()
        doc.hide()
        doc.instruments.setParent(None)


# ============================================================================ I1/I2a: the tuning dialog
def _ink_on_ground(dlg, lab):
    """``(ink, ground)`` of ``lab`` as the dialog PAINTS it: the dialog grabbed over the label's rect, the ground
    its most common pixel, the ink the pixel that stands furthest from it."""
    img = dlg.grab(QRect(lab.mapTo(dlg, QPoint(0, 0)), lab.size())).toImage()
    counts = Counter(img.pixelColor(x, y).name() for y in range(img.height()) for x in range(img.width()))
    ground = max(counts, key=counts.get)
    return max(counts, key=lambda k: _contrast(k, ground)), ground


@pytest.mark.parametrize("mode", PALETTES)
def test_the_tuning_dialogs_warnings_clear_the_text_floor(app, mode):
    """I1/I2a: the tuning dialog built for real -- a BARE journey with a malformed block, under the app's sheet
    on its parent window (where the Workspace puts it) -- and both warnings read from the dialog's own rendered
    pixels: each is a warn NOTICE, its ink IS the warn hue's text rung (not plain body text, not the raw hue),
    and that ink clears 4.5 on the ground it sits on. No '⚠' leads them: natively it paints as a colour emoji."""
    pal = pick_palette(mode)
    want = derive(dict(pal))["warn_text"]
    host = QWidget()
    host.setStyleSheet(style.qss(pal))
    host.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    dlg = TuningDialog(host, pal, "southring", {"character": "a bare value"}, is_bare=True)
    dlg.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    dlg.show()
    _pump(app)
    labels = dlg.findChildren(QLabel)
    warns = [w for w in labels if "BARE single-field" in w.text() or "isn't written as a list of entries" in w.text()]
    assert len(warns) == 2, f"premise: the bare-journey and the malformed-block warnings {[w.text() for w in labels]}"
    assert [w.text()[:1] for w in labels if "⚠" in w.text()] == [], "a '⚠' paints as a colour emoji natively"
    for lab in warns:
        assert (lab.property("role"), lab.property("state")) == ("notice", "warn"), \
            f"{lab.text()[:40]!r} is not a warn notice (the sheet's warn_text rule would not reach it)"
        ink, ground = _ink_on_ground(dlg, lab)
        assert ground == pal["bg"], f"calibration: the warning sits on the dialog's bg ({ground} vs {pal['bg']})"
        assert ink == want, f"{lab.text()[:40]!r} paints {ink}, not warn_text {want} (raw warn is {pal['warn']})"
        assert _contrast(ink, ground) >= TEXT_FLOOR, \
            f"{lab.text()[:40]!r} paints {ink} on {ground}: {_contrast(ink, ground):.2f}:1, under {TEXT_FLOOR}"
    dlg.reject()


# ============================================================================ the shapes beside the words
@pytest.mark.parametrize("mode", PALETTES)
def test_the_setup_dialogs_status_marks_are_icons_in_the_canonical_hue(app, monkeypatch, tmp_path, mode):
    """The setup dialog's ✓ / ⚠ / ✕ beside each health row were text glyphs, and the ⚠ painted as a COLOUR EMOJI
    natively (a multicoloured triangle, ~68 colours, whatever hue it was given). Each mark is an SVG icon now
    (setupdialog._MARK): a status GRAPHIC on the canonical hue, read here from what the label shows -- its pixmap
    IS that icon rendered in that hue, it carries no glyph text to fall back to an emoji face, it names its level
    for a screen reader -- and the hue clears the shape floor on the ground the dialog paints under it, in all 8
    palettes. The row's label and value carry the words, in text inks. The health report is a fixture."""
    rows = [{"label": f"Check {lv}", "value": "v", "level": lv, "advice": ""} for lv in ("ok", "warn", "bad")]
    monkeypatch.setattr(health, "health_report", lambda *a, **k: [dict(r) for r in rows])
    pal = pick_palette(mode)
    host = QWidget()
    host.setStyleSheet(style.qss(pal))
    host.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    dlg = setupdialog.SetupHealthDialog(host, pal, kit_cwd=tmp_path)
    dlg.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    dlg.show()
    _pump(app)
    grid = dlg._grid.layout()
    for i, r in enumerate(rows):
        icon, hue, word = setupdialog._MARK[r["level"]]
        mark = grid.itemAtPosition(i, 0).widget()
        assert mark.text() == "", f"the {r['level']} mark is a text glyph {mark.text()!r}"
        assert mark.accessibleName() == word
        pm = mark.pixmap()
        assert pm is not None and not pm.isNull(), f"the {r['level']} mark shows no icon"
        dpr = pm.devicePixelRatio()
        size = round(pm.width() / dpr)
        assert pm.toImage() == icons.pixmap(icon, pal[hue], size, dpr=dpr).toImage(), \
            f"the {r['level']} mark is not {icon} in its canonical {hue} {pal[hue]}"
        _ink, ground = _ink_on_ground(dlg, mark)
        assert ground == pal["bg"], f"calibration: the mark sits on the dialog's bg ({ground})"
        assert _contrast(pal[hue], ground) >= SHAPE_FLOOR, \
            f"the {r['level']} mark: {pal[hue]} on {ground} is {_contrast(pal[hue], ground):.2f}:1"
    dlg.close()


def _status_graph():
    """A campaign whose three cards each wear a status pill: the entry (success), a member that needs a Blender
    export (warn) and one no gateway reaches (error)."""
    M = campaign.Member
    members = [M(300, 30100, "ENT", "borrow", 11, "", "ENT/ent.field.toml", False),
               M(301, 30101, "COR", "borrow", 11, "", "COR/cor.field.toml", True),
               M(302, 30102, "LOST", "borrow", 11, "", "LOST/lost.field.toml", False)]
    plan = campaign.CampaignPlan(name="ICE", mod_folder="M", id_base=30100, flag_base=campaign.FIRST_SAFE_FLAG,
                                 flags_per_field=64, entry_name="ENT", entry_entrance=0, members=members,
                                 edges=[{"frm": "ENT", "to": "COR", "entrance": 2}], seams=[])
    return campaign.campaign_graph(plan)


_PILL_WORDS = {"entry": "success", "needs export": "warn", "unreachable": "error"}


def _scene_ground(mv, rect, hide):
    """The colour the map PAINTS under ``rect`` (scene units) with the ``hide`` items hidden: the scene rendered
    over the view's own background brush, its most common pixel."""
    img = QImage(max(1, round(rect.width())), max(1, round(rect.height())), QImage.Format.Format_ARGB32)
    img.fill(mv.backgroundBrush().color())
    for it in hide:
        it.setVisible(False)
    p = QPainter(img)
    mv.scene().render(p, QRectF(0, 0, img.width(), img.height()), rect)
    p.end()
    for it in hide:
        it.setVisible(True)
    counts = Counter(img.pixelColor(x, y).name() for y in range(img.height()) for x in range(img.width()))
    return max(counts, key=counts.get)


@pytest.mark.parametrize("mode", PALETTES)
def test_the_map_cards_status_dot_clears_the_shape_floor(app, tmp_path, mode):
    """The census's allow-list keeps the campaign map's status dot (the ● before 'entry' / 'needs export' /
    'unreachable', mapview._status_pill) on the canonical hue: a shape, its word beside it in muted text. Read
    from a REAL map in poster mode (a thumbnail named but not cached: the honest quiet card, ``surface_btn``,
    under the pill's translucent plate): each dot's brush and each word's brush, against the ground the scene
    paints under them with the pill's text hidden -- the dot on its canonical hue at 3.0 or better, the word in
    ``muted`` at 4.5 or better.

    NOT a claim about every pixel of art: over a pure-white or pure-black stretch of thumbnail the 10% the plate
    lets through moves it, and the dot falls to 2.3-2.7:1 in nord, solarized and gruvbox. That is an on-art
    question -- the backdrop's two-tone halo is the house answer to it -- and left to the owner, not fixed here."""
    pal = pick_palette(mode)
    mv = mapview.CampaignMap(pal, thumbs=lambda name: str(tmp_path / "not-cached.png"))
    mv.resize(900, 600)
    mv.render(_status_graph())
    _pump(app, 2)
    texts = [it for it in mv.scene().items() if isinstance(it, QGraphicsSimpleTextItem)]
    dots = [it for it in texts if it.text() == "●"]
    words = {it.text(): it for it in texts if it.text() in _PILL_WORDS}
    assert len(dots) == 3 and set(words) == set(_PILL_WORDS), \
        f"premise: one status pill per card in poster mode {[t.text() for t in texts]}"
    for word, hue in _PILL_WORDS.items():
        w = words[word]
        dot = min(dots, key=lambda d: abs(d.sceneBoundingRect().center().y() - w.sceneBoundingRect().center().y())
                  + abs(d.sceneBoundingRect().right() - w.sceneBoundingRect().left()))
        for it, ink, floor in ((dot, pal[hue], SHAPE_FLOOR), (w, pal["muted"], TEXT_FLOOR)):
            got = _hex(it.brush().color())
            under = [u for u in mv.scene().items(it.sceneBoundingRect().center()) if u is not it
                     and not isinstance(u, QGraphicsSimpleTextItem) and hasattr(u, "brush")
                     and 0 < u.brush().color().alpha() < 255]
            assert under, f"premise: the {word!r} pill's translucent plate lies under {it.text()!r}"
            ground = _scene_ground(mv, it.sceneBoundingRect(), texts)
            assert got == ink, f"{it.text()!r} on the {word!r} card inks {got}, not {ink}"
            assert _contrast(got, ground) >= floor, \
                f"{it.text()!r} on the {word!r} card: {got} on {ground} is {_contrast(got, ground):.2f}:1"


# ============================================================================ I2b: the call-site census
_STATUS = frozenset(("warn", "error", "success"))
_PAL_END = re.compile(r"(?:^|[._])(?:pal|palette|dpal)$")
_PAL_CALLS = frozenset(("derive", "pick_palette"))
#: QPalette's text roles (``QPalette.ColorRole.WindowText`` and the short ``QPalette.WindowText``) and an item
#: model's ink roles (``Qt.ItemDataRole.ForegroundRole``)
_TEXT_ROLES = frozenset(("Text", "WindowText", "ButtonText", "BrightText", "HighlightedText", "PlaceholderText",
                         "ToolTipText"))
_INK_ROLES = frozenset(("ForegroundRole", "TextColorRole"))
_ROLE_HEAD = re.compile(r"(?:^|\.)(?:QPalette|ColorRole|ItemDataRole|Qt)$")
#: a CSS/QSS ``color:`` (never background-color / border-color; selection-color IS text ink) or an HTML ``color=``
#: (``<font color="...">``) closing the literal before a formatted value ...
_CSS_COLOR = re.compile(r"(?:(?<![-\w])|(?<=selection-))color\s*(?::|=\s*[\"']?)\s*$")
#: ... or standing before a ``%s`` / ``{`` placeholder of a ``%`` / ``.format`` template
_CSS_COLOR_ANY = re.compile(r"(?:(?<![-\w])|(?<=selection-))color\s*(?::|=\s*[\"']?)\s*(?:%s|\{)")
#: a call that draws WORDS, and which of its arguments ink them (None: every argument -- the text is a string,
#: its places numbers, so a raw hue anywhere in it is the ink). A list of ``(text, ink)`` pairs is judged per pair.
_TEXT_CALLS = {"_label": None, "_add_placard": None, "_pill": None, "setDefaultTextColor": None,
               "setForeground": None, "setTextColor": None, "set_chip": ("ink", 2)}
_KIND = {"setForeground": "foreground", "setDefaultTextColor": "default-text-color", "setTextColor": "text-color",
         "set_chip": "chip-ink"}
_TEXT_ITEMS = frozenset(("addSimpleText", "addText", "QGraphicsSimpleTextItem", "QGraphicsTextItem"))
_SINK_SHAPED = frozenset(_TEXT_CALLS) | {"setColor", "setBrush", "setData", "setPen"}

# THE ALLOW-LIST: the deliberate design-call sites that hand a raw status hue to a text sink. Each line names ONE
# ink -- (file, function, sink, the ink expression's own source) -- and how many times it occurs there, never a
# whole function: another raw ink in the same function, or a second copy of this one, is a fault. A line that no
# longer matches its count fails too (it cannot rot).
_ALLOWED = {
    # OWNER DESIGN CALL, left alone by the audit: a campaign tree row's NAME takes its field's health hue
    # (shell._health: unreachable red, needs-export amber, entry green) -- the tree's status channel, with the
    # field icon tinted to match. Only the member row's one tint: the journey and campaign rows beside it take
    # accent_text, and are not exempt.
    ("shell.py", "_populate", "foreground", "QBrush(QColor(col))"): 1,
    # A status GLYPH, not words: the ● before the map card's status word (mapview._status_pill's docstring: "a
    # status dot (shape, canonical hue) + muted text"). Only the dot's (text, ink) pair: the word's pair is text and
    # takes muted. test_the_map_cards_status_dot_clears_the_shape_floor reads both from a real map (and what it
    # leaves to the owner: the dot over extreme thumbnail art).
    ("mapview.py", "_status_pill", "text-call:_pill", "('●', dot)"): 1,
    # A MEASURED pick, not a status ink: the formation view's enemy disc is filled error red (muted when it cannot be
    # dragged), and its digit and ring take FormationView.ink_on(fill) -- whichever of text / surface / accent_fg
    # contrasts most with that fill (>= 3.6:1 bold on error over the 8 palettes). The census sees the fill handed in
    # as an argument; the colour that comes out is never the hue. The chosen ring is accent, not exempt.
    ("formationview.py", "_enemy", "painter-text", "QPen(ring, max(2.0, r / 3))"): 1,
    ("formationview.py", "_enemy", "painter-text", "ink"): 1,
}


def _dotted(node):
    """``self._ink`` / ``pal`` as a dotted name, or None (a call, a subscript, ...)."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return None
    parts.append(node.id)
    return ".".join(reversed(parts))


def _name(node):
    """The terminal name of a call's callee (``self.a.b(...)`` -> ``b``), or None."""
    f = node.func if isinstance(node, ast.Call) else node
    return f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else None


def _is_role(node, roles):
    """``QPalette.ColorRole.WindowText`` / ``QPalette.WindowText`` / ``Qt.ItemDataRole.ForegroundRole``: one of
    ``roles`` spelled through Qt's enums."""
    head, _, last = (_dotted(node) or "").rpartition(".")
    return last in roles and bool(_ROLE_HEAD.search(head))


def _targets(t):
    """The dotted names a binding target writes (a tuple's elements, a starred one), never a subscript's base."""
    if isinstance(t, (ast.Name, ast.Attribute)):
        d = _dotted(t)
        return [d] if d else []
    if isinstance(t, (ast.Tuple, ast.List)):
        return [d for e in t.elts for d in _targets(e)]
    if isinstance(t, ast.Starred):
        return _targets(t.value)
    return []


def _params(fn):
    """A function's ``(positional parameters, keyword-only parameters)``, ``self`` / ``cls`` dropped: a method is
    called on its object, so its first argument is its first parameter after them."""
    pos = [a.arg for a in fn.args.posonlyargs + fn.args.args]
    if pos and pos[0] in ("self", "cls"):
        pos = pos[1:]
    return tuple(pos), tuple(a.arg for a in fn.args.kwonlyargs)


def _arg(call, params, p):
    """What ``call`` hands parameter ``p`` (by keyword, else by position), or None."""
    for k in call.keywords:
        if k.arg == p:
            return k.value
    pos = params[0]
    if p in pos:
        i = pos.index(p)
        if i < len(call.args) and not any(isinstance(a, ast.Starred) for a in call.args[:i + 1]):
            return call.args[i]
    return None


def _pairs(arg):
    """``[(text, ink), ...]`` judged pair by pair (``_pill``); any other argument whole."""
    if isinstance(arg, (ast.List, ast.Tuple)) and arg.elts and all(isinstance(e, ast.Tuple) for e in arg.elts):
        return list(arg.elts)
    return [arg]


class _Facts:
    """What the census LEARNS from the modules it reads before it judges a site: how a hue travels BETWEEN
    functions -- an attribute bound in one method and read in another, a helper that returns one, a lookup helper
    keyed by its argument, a wrapper that hands its argument on to a text sink. Learned over every module read
    together (CutsceneStage spends StageCanvas's ``_derived`` and ``_label``, which live in behaviordoc)."""

    def __init__(self):
        self.pal_attrs, self.raw_attrs, self.text_attrs = set(), set(), set()
        self.text_keys = set()     # a dict-literal key whose value is a text item (``items["title"].setBrush``)
        self.returns = {}          # function -> "*" | {tuple indexes}: what it returns reaches a raw hue
        #: function -> {its params: {the params that KEY the palette it returns from}} (one entry per definition)
        self.lookups = {}
        #: function -> {its params: {param: {"hue", "key"}}}: a param that reaches a text sink inside it
        self.wrappers = {}

    def state(self):
        """A count that only grows as the facts do (every table only gains), so a pass that leaves it equal
        learned nothing."""
        return (len(self.pal_attrs), len(self.raw_attrs), len(self.text_attrs), len(self.text_keys),
                sum(1000 if v == "*" else len(v) for v in self.returns.values()),
                sum(len(k) for d in self.lookups.values() for k in d.values()),
                sum(len(k) for d in self.wrappers.values() for h in d.values() for k in h.values()))


class _Scope:
    """One function's (or the module's own statements') flow-insensitive view: which names are a palette, a raw
    status hue, a status KEY ("warn" ...), a text item. An attribute target (``self._ink``) counts here, and in a
    learning pass is also recorded in the facts, so another method reading it knows."""

    def __init__(self, facts, learn=False, strict=False):
        self.f, self.learn, self.strict = facts, learn, strict
        self.pals, self.raw, self.keys, self.texts = set(), set(), set(), set()

    def is_pal(self, node):
        if isinstance(node, ast.Call):
            nm = _name(node)
            return nm in _PAL_CALLS or (nm == "dict" and bool(node.args) and self.is_pal(node.args[0]))
        d = _dotted(node)
        return bool(d) and (d in self.pals or d in self.f.pal_attrs or bool(_PAL_END.search(d)))

    def is_key(self, node):
        """Can ``node`` evaluate to a status KEY: the constant, a name bound to one, a conditional or an ``or``
        over one, a dict literal's lookup that yields one."""
        if isinstance(node, ast.Constant):
            return isinstance(node.value, str) and node.value in _STATUS
        if isinstance(node, (ast.Name, ast.Attribute)):
            return _dotted(node) in self.keys
        if isinstance(node, ast.IfExp):
            return self.is_key(node.body) or self.is_key(node.orelse)
        if isinstance(node, ast.BoolOp):
            return any(self.is_key(v) for v in node.values)
        if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Dict):
            return any(self.is_key(v) for v in node.value.values)
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get"
                and isinstance(node.func.value, ast.Dict)):
            return any(self.is_key(v) for v in node.func.value.values) or (
                len(node.args) > 1 and self.is_key(node.args[1]))
        return False

    def is_text(self, node):
        """Is ``node`` a text item: a name or attribute bound to one, a dict entry learned as one, or a call that
        builds one (``self._child(sc.addSimpleText(...), a)``)."""
        d = _dotted(node)
        if d is not None:
            return d in self.texts or d in self.f.text_attrs
        if isinstance(node, ast.Subscript):
            return isinstance(node.slice, ast.Constant) and node.slice.value in self.f.text_keys
        return isinstance(node, ast.Call) and any(
            isinstance(m, ast.Call) and _name(m) in _TEXT_ITEMS for m in ast.walk(node))

    def carries(self, node):
        """STRICT reach, for a seeded parameter (the wrapper search): does ``node``'s VALUE carry a raw hue -- the
        name itself, a conditional / ``or`` over it, a ``QColor`` / ``QBrush`` / ``QPen`` / ``str`` of it, its
        ``.name()``, a tuple holding it, or a palette indexed by a key. A parameter used as a widget's parent or a
        flag's condition carries nothing, where :meth:`raw_ref`'s anywhere-in-it reach would call it a hue."""
        if isinstance(node, (ast.Name, ast.Attribute)) and _dotted(node) is not None:
            return _dotted(node) in self.raw
        if isinstance(node, ast.IfExp):
            return self.carries(node.body) or self.carries(node.orelse)
        if isinstance(node, ast.BoolOp):
            return any(self.carries(v) for v in node.values)
        if isinstance(node, (ast.Tuple, ast.List)):
            return any(self.carries(e) for e in node.elts)
        if isinstance(node, ast.Subscript):
            return self.is_key(node.slice) and self.is_pal(node.value)
        if isinstance(node, ast.Call):
            nm = _name(node)
            if nm in ("QColor", "QBrush", "QPen", "str"):
                return bool(node.args) and self.carries(node.args[0])
            if nm in ("name", "lighter", "darker") and isinstance(node.func, ast.Attribute):
                return self.carries(node.func.value)
            if nm == "get" and isinstance(node.func, ast.Attribute) and node.args:
                return self.is_key(node.args[0]) and self.is_pal(node.func.value)
            return any(self.is_key(a) for params, keys in self.f.lookups.get(nm, {}).items() for p in keys
                       if (a := _arg(node, params, p)) is not None)
        return False

    def raw_ref(self, node):
        """Does ``node`` (anywhere in it) reach a RAW status hue?"""
        if self.strict:
            return self.carries(node)
        for n in ast.walk(node):
            if isinstance(n, ast.Subscript):
                if self.is_key(n.slice) and self.is_pal(n.value):
                    return True
            elif isinstance(n, ast.Call):
                nm = _name(n)
                if (nm == "get" and isinstance(n.func, ast.Attribute) and n.args and self.is_key(n.args[0])
                        and self.is_pal(n.func.value)):
                    return True
                if nm in self.f.returns:
                    return True
                for params, keys in self.f.lookups.get(nm, {}).items():
                    for p in keys:
                        a = _arg(n, params, p)
                        if a is not None and self.is_key(a):
                            return True
            elif isinstance(n, (ast.Name, ast.Attribute)):
                d = _dotted(n)
                if d is not None and (d in self.raw or d in self.f.raw_attrs):
                    return True
        return False

    def bind(self, target, value):
        if isinstance(target, (ast.Name, ast.Attribute)):
            d = _dotted(target)
            if d is None:
                return
            learn = self.learn and isinstance(target, ast.Attribute)
            if self.is_pal(value) and not isinstance(value, ast.Subscript):
                self.pals.add(d)
                if learn:
                    self.f.pal_attrs.add(d)
            if self.raw_ref(value):
                self.raw.add(d)
                if learn:
                    self.f.raw_attrs.add(d)
            if self.is_key(value):
                self.keys.add(d)
            if any(isinstance(m, ast.Call) and _name(m) in _TEXT_ITEMS for m in ast.walk(value)):
                self.texts.add(d)
                if learn:
                    self.f.text_attrs.add(d)
        elif isinstance(target, (ast.Tuple, ast.List)):
            if isinstance(value, (ast.Tuple, ast.List)) and len(value.elts) == len(target.elts):
                for t, v in zip(target.elts, value.elts):
                    self.bind(t, v)
            elif isinstance(value, ast.Call) and _name(value) in self.f.returns:
                idx = self.f.returns[_name(value)]
                for i, t in enumerate(target.elts):
                    if idx == "*" or i in idx:
                        self.raw.update(_targets(t))
            elif self.raw_ref(value):
                self.raw.update(_targets(target))

    def bind_for(self, target, it):
        """``for a, b in ((pal["warn"], "x"), ...)`` binds per index; ``for k in ("warn", "error")`` binds a key;
        any other iterable reaching a raw hue binds every name."""
        if isinstance(it, (ast.Tuple, ast.List)) and isinstance(target, ast.Tuple) and it.elts and all(
                isinstance(e, ast.Tuple) and len(e.elts) == len(target.elts) for e in it.elts):
            for i, t in enumerate(target.elts):
                for e in it.elts:
                    self.bind(t, e.elts[i])
        elif isinstance(it, (ast.Tuple, ast.List, ast.Set)) and any(self.is_key(e) for e in it.elts):
            self.keys.update(_targets(target))
        elif self.raw_ref(it):
            self.raw.update(_targets(target))

    def bind_all(self, nodes):
        for _ in range(2):                     # twice: a name bound from a name bound later in the source
            for n in nodes:
                if isinstance(n, ast.Assign):
                    for t in n.targets:
                        self.bind(t, n.value)
                elif isinstance(n, (ast.AnnAssign, ast.NamedExpr)) and n.value is not None:
                    self.bind(n.target, n.value)
                elif isinstance(n, ast.For):
                    self.bind_for(n.target, n.iter)
                elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    args = n.args.posonlyargs + n.args.args
                    for a, d in zip(args[len(args) - len(n.args.defaults):], n.args.defaults):
                        self.bind(ast.Name(id=a.arg), d)
                    for a, d in zip(n.args.kwonlyargs, n.args.kw_defaults):
                        if d is not None:
                            self.bind(ast.Name(id=a.arg), d)

    # -- the sinks
    def sinks(self, nodes):
        """Every TEXT ink in ``nodes`` that reaches a raw status hue: ``[(sink, line, the ink's source)]``."""
        drawers = {_dotted(n.func.value) for n in nodes if isinstance(n, ast.Call) and _name(n) == "drawText"
                   and isinstance(n.func, ast.Attribute)} - {None}
        out = []
        for n in nodes:
            line = getattr(n, "lineno", 0)
            if isinstance(n, ast.Call):
                out += [(kind, line, ast.unparse(e)) for kind, e in self._call_sinks(n, drawers)]
            elif isinstance(n, ast.Dict):
                out += [("palette-role", line, ast.unparse(v)) for k, v in zip(n.keys, n.values)
                        if k is not None and _is_role(k, _TEXT_ROLES) and self.raw_ref(v)]
            css = self._css(n)
            if css is not None:
                out.append(("css-color", line, ast.unparse(css)))
        return out

    def _call_sinks(self, n, drawers):
        nm = _name(n)
        recv = n.func.value if isinstance(n.func, ast.Attribute) else None
        if nm in _TEXT_CALLS:
            spec = _TEXT_CALLS[nm]
            if spec is None:
                args = [*n.args, *(k.value for k in n.keywords)]
            else:
                kw, pos = spec
                args = [k.value for k in n.keywords if k.arg == kw] + n.args[pos:pos + 1]
            for a in args:
                for e in _pairs(a):
                    if self.raw_ref(e):
                        yield _KIND.get(nm, f"text-call:{nm}"), e
            return
        if nm in ("setColor", "setBrush") and len(n.args) >= 2 and any(
                _is_role(a, _TEXT_ROLES) for a in n.args[:-1]):
            if self.raw_ref(n.args[-1]):
                yield "palette-role", n.args[-1]
            return
        if nm == "setData" and len(n.args) >= 2 and any(_is_role(a, _INK_ROLES) for a in n.args[:-1]):
            if self.raw_ref(n.args[-1]):
                yield "item-data-foreground", n.args[-1]
            return
        if nm == "setBrush" and recv is not None and self.is_text(recv):
            yield from (("text-item-brush", a) for a in n.args if self.raw_ref(a))
            return
        if nm == "setPen" and recv is not None and _dotted(recv) in drawers:
            yield from (("painter-text", a) for a in n.args if self.raw_ref(a))
            return
        for params, how in self.f.wrappers.get(nm, {}).items():
            for p, kinds in how.items():
                a = _arg(n, params, p)
                if a is not None and (("hue" in kinds and self.raw_ref(a)) or ("key" in kinds and self.is_key(a))):
                    yield f"text-call:{nm}", a

    def _css(self, node):
        """The value a CSS/QSS ``color:`` (or an HTML ``color=``) takes from a raw hue, or None."""
        if isinstance(node, ast.JoinedStr):
            lit = ""
            for v in node.values:
                if isinstance(v, ast.Constant):
                    lit += str(v.value)
                elif isinstance(v, ast.FormattedValue):
                    if _CSS_COLOR.search(lit) and self.raw_ref(v.value):
                        return v.value
                    lit = ""
        elif isinstance(node, ast.BinOp):
            left = node.left
            if isinstance(node.op, ast.Mod) and isinstance(left, ast.Constant) and isinstance(left.value, str):
                if _CSS_COLOR_ANY.search(left.value) and self.raw_ref(node.right):
                    return node.right
            elif isinstance(node.op, ast.Add):
                tail = (left.value if isinstance(left, ast.Constant) and isinstance(left.value, str) else
                        str(left.values[-1].value) if isinstance(left, ast.JoinedStr) and left.values
                        and isinstance(left.values[-1], ast.Constant) else "")
                if _CSS_COLOR.search(tail) and self.raw_ref(node.right):
                    return node.right
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format"
              and isinstance(node.func.value, ast.Constant) and isinstance(node.func.value.value, str)
              and _CSS_COLOR_ANY.search(node.func.value.value)):
            return next((a for a in [*node.args, *(k.value for k in node.keywords)] if self.raw_ref(a)), None)
        return None


def _sink_shaped(facts, nodes):
    """A cheap pre-filter: could ``nodes`` hold a text sink at all (a sink-named call, a wrapper's call, a string
    naming a colour, a dict keyed by a QPalette text role)?"""
    for n in nodes:
        if isinstance(n, ast.Call) and (_name(n) in _SINK_SHAPED or _name(n) in facts.wrappers):
            return True
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and "color" in n.value:
            return True
        if isinstance(n, ast.Dict) and any(k is not None and _is_role(k, _TEXT_ROLES) for k in n.keys):
            return True
    return False


def _learn_function(f, fn, nodes, binders):
    """One function's contribution to the facts (see :class:`_Facts`)."""
    sc = _Scope(f, learn=True)
    sc.bind_all(binders)
    params = _params(fn)
    names = params[0] + params[1]
    for r in nodes:
        if not isinstance(r, ast.Return) or r.value is None:
            continue
        # what it returns reaches a raw hue (a tuple return judged per element)
        if isinstance(r.value, ast.Tuple):
            idx = {i for i, e in enumerate(r.value.elts) if sc.raw_ref(e)}
            if idx and f.returns.get(fn.name) != "*":
                f.returns[fn.name] = set(f.returns.get(fn.name, set())) | idx
        elif sc.raw_ref(r.value):
            f.returns[fn.name] = "*"
        # a LOOKUP: what it returns IS a palette indexed by one of its own parameters, or another lookup handed one
        # (through a conditional or an ``or``) -- not a string that merely holds one
        values, tops = [r.value], []
        while values:
            v = values.pop()
            if isinstance(v, ast.IfExp):
                values += [v.body, v.orelse]
            elif isinstance(v, ast.BoolOp):
                values += v.values
            else:
                tops.append(v)
        for n in tops:
            key = None
            if isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Name) and sc.is_pal(n.value):
                key = n.slice.id
            elif isinstance(n, ast.Call):
                if (_name(n) == "get" and isinstance(n.func, ast.Attribute) and n.args
                        and isinstance(n.args[0], ast.Name) and sc.is_pal(n.func.value)):
                    key = n.args[0].id
                for prm, qs in f.lookups.get(_name(n), {}).items():
                    for q in qs:
                        a = _arg(n, prm, q)
                        if isinstance(a, ast.Name):
                            key = a.id
            if key is not None and key in names:
                f.lookups.setdefault(fn.name, {}).setdefault(params, set()).add(key)
    for n in nodes:                            # a dict entry that holds a text item names one by its key
        if isinstance(n, ast.Dict):
            f.text_keys.update(k.value for k, v in zip(n.keys, n.values)
                               if isinstance(k, ast.Constant) and isinstance(k.value, str) and sc.is_text(v))
    # a WRAPPER: a parameter that reaches a text sink in here, as a hue or as the key of one (or both: the key of
    # ``self.pal[kind]`` is the hue's only part a caller writes)
    if not names or fn.name in _TEXT_CALLS or not _sink_shaped(f, nodes):
        return
    base = _Scope(f)
    base.bind_all(binders)
    base = set(base.sinks(nodes))

    def reaches(seed, ps):
        sc = _Scope(f, strict=True)
        getattr(sc, seed).update(ps)
        sc.bind_all(binders)
        return bool(set(sc.sinks(nodes)) - base)

    for kind, seed in (("hue", "raw"), ("key", "keys")):
        if reaches(seed, names):               # all at once first: most functions are no wrapper
            for p in names:
                if reaches(seed, [p]):
                    f.wrappers.setdefault(fn.name, {}).setdefault(params, {}).setdefault(p, set()).add(kind)


_BINDS = (ast.Assign, ast.AnnAssign, ast.NamedExpr, ast.For, ast.FunctionDef, ast.AsyncFunctionDef)


def _learn(trees):
    """The facts of every module in ``trees`` read together, to a fixed point (a helper's facts rest on another's:
    a wrapper of a wrapper, an attribute bound from a lookup)."""
    f = _Facts()
    fns = []
    for t in trees:
        for fn in ast.walk(t):
            if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                nodes = list(ast.walk(fn))
                fns.append((fn, nodes, [n for n in nodes if isinstance(n, _BINDS)]))
    for _ in range(6):
        before = f.state()
        for fn, nodes, binders in fns:
            _learn_function(f, fn, nodes, binders)
        if f.state() == before:
            return f
    raise AssertionError("calibration: the census's facts did not settle in 6 passes")


def _scopes(tree):
    """``(name, nodes)``: the module's own statements, then every top-level function and method (a class's,
    a nested class's) with everything inside it."""
    own = [n for b in tree.body if not isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
           for n in ast.walk(b)]
    out = [("<module>", own)]

    def walk(body):
        for b in body:
            if isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef)):
                out.append((b.name, list(ast.walk(b))))
            elif isinstance(b, ast.ClassDef):
                walk(b.body)
    walk(tree.body)
    return out


def census(sources):
    """Every place the modules in ``sources`` (``{filename: source}``, or one source) hand a raw status hue to TEXT
    ink: ``[(filename, function, sink, line, the ink's source)]``. The function is the top-level function or method
    it sits in (``<module>`` outside one)."""
    if isinstance(sources, str):
        sources = {"<src>": sources}
    trees = {name: ast.parse(src) for name, src in sources.items()}
    facts = _learn(list(trees.values()))
    found = set()
    for fname, tree in trees.items():
        for scope, nodes in _scopes(tree):
            sc = _Scope(facts)
            sc.bind_all([n for n in nodes if isinstance(n, _BINDS)])
            found.update((fname, scope, kind, line, expr) for kind, line, expr in sc.sinks(nodes))
    return sorted(found)


def _workspace_sources(only=None, edit=None):
    """``{file name: source}`` for workspace/*.py (or the files named in ``only``), with ``edit`` -- ``(file name,
    old, new)`` -- applied: ``old`` must stand there exactly once."""
    out = {p.name: p.read_text(encoding="utf-8") for p in sorted(_WORKSPACE.glob("*.py"))
           if only is None or p.name in only}
    if edit is not None:
        name, old, new = edit
        assert out[name].count(old) == 1, f"premise: {old!r} stands exactly once in {name}"
        out[name] = out[name].replace(old, new)
    return out


def _judge(found):
    """``(faults, stale)``: the census's findings against THE ALLOW-LIST. A finding no line names is a fault, and so
    is a named ink found MORE times than its line allows; a line whose ink is found fewer times is stale."""
    seen = Counter((f, scope, kind, expr) for f, scope, kind, _l, expr in found)
    faults = [f"{f}:{line} in {scope}: a raw status hue ({expr}) as {kind}"
              for f, scope, kind, line, expr in found if (f, scope, kind, expr) not in _ALLOWED]
    faults += [f"{k}: found {seen[k]} times, the allow-list names {n}" for k, n in _ALLOWED.items() if seen[k] > n]
    stale = [f"{k}: the allow-list names {n}, found {seen[k]}" for k, n in _ALLOWED.items() if seen[k] < n]
    return faults, stale


# Every sink kind the census claims to see, each written with a raw hue (it must be FOUND, as that kind) and the
# same sink with a text rung or a non-text role (it must NOT be): the scanner's calibration, so it cannot pass by
# being blind. Each snippet is the body of ``def f(self, pal, palette, item, t, qp, lab, sc, p, ed, it, a)``.
_CALIBRATION = {
    "_label": ("text-call:_label", 'self._label("x", 0, 0, color=pal["warn"])',
               'self._label("x", 0, 0, color=self._derived("warn_text"))'),
    "_add_placard": ("text-call:_add_placard", 'self._add_placard("x", 0, 0, color=self.pal["error"])',
                     'self._add_placard("x", 0, 0, color=self._derived("error_text"))'),
    "_pill's word": ("text-call:_pill", 'self._pill(0, 0, [("●", self.pal["muted"]), ("w", self.pal["warn"])])',
                     'self._pill(0, 0, [("●", self.pal["muted"]), ("w", self.pal["muted"])])'),
    "set_chip": ("chip-ink", 'self.crumb.set_chip("BATTLE", self.pal["warn"], self.pal["error"])',
                 'self.crumb.set_chip("BATTLE", self.pal["warn"], self._derived("warn_fg"))'),
    "setForeground": ("foreground", 'item.setForeground(0, QBrush(QColor(self.pal["warn"])))',
                      'item.setForeground(0, QBrush(QColor(self._derived("warn_text"))))'),
    "setDefaultTextColor": ("default-text-color", 't.setDefaultTextColor(QColor(palette["error"]))',
                            't.setDefaultTextColor(QColor(palette["text"]))'),
    "setTextColor": ("text-color", 'ed.setTextColor(QColor(pal["warn"]))', 'ed.setTextColor(QColor(pal["text"]))'),
    "QPalette long role": ("palette-role", 'qp.setColor(QPalette.ColorRole.WindowText, QColor(pal["warn"]))',
                           'qp.setColor(QPalette.ColorRole.Window, QColor(pal["warn"]))'),
    "QPalette short role": ("palette-role", 'qp.setColor(QPalette.WindowText, QColor(pal["warn"]))',
                            'qp.setColor(QPalette.Window, QColor(pal["warn"]))'),
    "QPalette group + role": ("palette-role",
                              'qp.setColor(QPalette.ColorGroup.Active, QPalette.ColorRole.Text, QColor(pal["error"]))',
                              'qp.setColor(QPalette.ColorGroup.Active, QPalette.ColorRole.Base, QColor(pal["error"]))'),
    "QPalette brush role": ("palette-role", 'qp.setBrush(QPalette.ColorRole.ButtonText, QBrush(QColor(pal["warn"])))',
                            'qp.setBrush(QPalette.ColorRole.Button, QBrush(QColor(pal["warn"])))'),
    "QPalette role dict": ("palette-role", 'roles = {QPalette.ColorRole.Text: pal["warn"]}',
                           'roles = {QPalette.ColorRole.Base: pal["warn"]}'),
    "item ForegroundRole": ("item-data-foreground",
                            'it.setData(0, Qt.ItemDataRole.ForegroundRole, QBrush(QColor(pal["warn"])))',
                            'it.setData(0, Qt.ItemDataRole.BackgroundRole, QBrush(QColor(pal["warn"])))'),
    "text item": ("text-item-brush", 't = sc.addSimpleText("x")\n    t.setBrush(QBrush(QColor(pal["error"])))',
                  't = sc.addEllipse(0, 0, 1, 1)\n    t.setBrush(QBrush(QColor(pal["error"])))'),
    "wrapped text item": ("text-item-brush",
                          't = self._child(self._scene.addSimpleText("! stale"), a)\n'
                          '    t.setBrush(QBrush(QColor(self.pal["warn"])))',
                          't = self._child(self._scene.addPath(QPainterPath()), a)\n'
                          '    t.setBrush(QBrush(QColor(self.pal["warn"])))'),
    "text item on an attribute": ("text-item-brush",
                                  'self._cap = QGraphicsSimpleTextItem("x")\n'
                                  '    self._cap.setBrush(QBrush(QColor(pal["error"])))',
                                  'self._cap = QGraphicsRectItem(0, 0, 1, 1)\n'
                                  '    self._cap.setBrush(QBrush(QColor(pal["error"])))'),
    "text item chained": ("text-item-brush", 'sc.addSimpleText("x").setBrush(QBrush(QColor(pal["warn"])))',
                          'sc.addRect(0, 0, 1, 1).setBrush(QBrush(QColor(pal["warn"])))'),
    "painter": ("painter-text", 'p.setPen(QColor(pal["warn"]))\n    p.drawText(0, 0, "x")',
                'p.setPen(QColor(pal["warn"]))\n    p.drawEllipse(0, 0, 4, 4)'),
    "css color": ("css-color", 'lab.setStyleSheet(f"font-weight:700;color:{self.pal[\'warn\']};")',
                  'lab.setStyleSheet(f"border-left:4px solid {self.pal[\'warn\']};color:{self.pal[\'text\']};")'),
    "css selection-color": ("css-color", 'lab.setStyleSheet(f"selection-color:{pal[\'error\']};")',
                            'lab.setStyleSheet(f"selection-background-color:{pal[\'error\']};")'),
    "html font color": ("css-color", 'lab.setText(f\'<font color="{pal["warn"]}">x</font>\')',
                        'lab.setText(f\'<span style="background:{pal["warn"]}">x</span>\')'),
    "css % format": ("css-color", 'lab.setStyleSheet("color:%s;" % pal["warn"])',
                     'lab.setStyleSheet("border-color:%s;" % pal["warn"])'),
    "css .format": ("css-color", 'lab.setStyleSheet("color:{};".format(pal["error"]))',
                    'lab.setStyleSheet("background:{};".format(pal["error"]))'),
    "css +": ("css-color", 'lab.setStyleSheet("color:" + pal["warn"])',
              'lab.setStyleSheet("background-color:" + pal["warn"])'),
}
_CAL_DEF = "def f(self, pal, palette, item, t, qp, lab, sc, p, ed, it, a):\n    {}\n"


@pytest.mark.parametrize("label", sorted(_CALIBRATION))
def test_calibration_the_census_sees_every_sink(label):
    """The scanner finds a raw hue at each sink, as that sink, and passes the same sink inked in a text rung (or
    a non-text role / property)."""
    kind, bad, good = _CALIBRATION[label]
    found = census(_CAL_DEF.format(bad))
    assert [f[2] for f in found] == [kind], found
    assert census(_CAL_DEF.format(good)) == []


# Every way the census claims to follow a hue to a sink, one method each (``by_*``, with the sink it must report),
# and the look-alikes that are NOT a raw hue on text (``clean_*``, which must report nothing): the shapes the real
# sites take, and the ones the review found it blind to.
_REACH = '''
def _health(node, pal):
    return pal["error"] if node else None


class Stage:
    def __init__(self, palette):
        self.pal = palette
        self._ink = derive(palette)                    # a derived palette held on the object
        self._hue = self.pal["warn"]                   # a raw hue held on the object
        self._cap = self._scene.addSimpleText("x")     # a text item held on the object
        self._cards = {"title": self._scene.addSimpleText("t"), "ring": self._scene.addPath(QPainterPath())}

    def _derived(self, key):                           # a LOOKUP: what it returns is keyed by its argument
        if self._dpal_of is not self.pal:
            self._dpal, self._dpal_of = derive(self.pal), self.pal
        return self._dpal[key]

    def _icon_color(self, role):                       # a lookup through a lookup
        if role in self.pal:
            return self.pal[role]
        return self._derived(role)

    def _room_ink(self):
        return self.pal["error"], "x "

    def _caption(self, text, color):                   # a WRAPPER: its colour reaches a text sink
        self._label(text, 0, 0, color=color, dy=4)

    def _chip(self, text, kind="text"):                # a KEY wrapper: its key indexes the ink
        self.lab.setStyleSheet(f"color:{self.pal[kind]};")

    def by_helper_return(self):
        col = _health(1, self.pal)
        mi.setForeground(0, QBrush(QColor(col)))

    def by_dict_of_hues(self, level):
        col = {"ok": self.pal["success"], "bad": self.pal["error"]}
        mark.setStyleSheet(f"color:{col.get(level, self.pal['muted'])};font-weight:700;")

    def by_for_over_pairs(self):
        for ink, word in ((self.pal["warn"], "w"), (self.pal["muted"], "m")):
            self._label(word, 0, 0, color=ink)

    def by_rich_text(self):
        return f'<span style="color:{self.pal["error"]};">x</span>'

    def by_attribute_palette(self):
        self._label("x", 0, 0, color=self._ink["error"])

    def by_attribute_hue(self):
        self._label("x", 0, 0, color=self._hue)

    def by_get(self):
        self._label("x", 0, 0, color=self.pal.get("warn", "#000000"))

    def by_computed_key(self, bad):
        hue = "warn" if bad else "text"
        self._label("x", 0, 0, color=self.pal[hue])

    def by_key_loop(self):
        for k in ("warn", "error"):
            self._add_placard(k, 0, 0, color=self.pal[k])

    def by_lookup(self):
        self._add_placard("x", 0, 0, color=self._derived("warn"))

    def by_lookup_of_a_lookup(self):
        lab.setStyleSheet(f"color:{self._icon_color('error')};")

    def by_derived_copy(self):
        d = derive(dict(self.pal))
        self._label("x", 0, 0, color=d["success"])

    def by_hue_wrapper(self):
        self._caption("x", self.pal["warn"])

    def by_key_wrapper(self):
        self._chip("x", "warn")

    def by_text_attribute(self):
        self._cap.setBrush(QBrush(QColor(self.pal["error"])))

    def by_text_key(self, name):
        self._cards["title"].setBrush(QBrush(QColor(self.pal["warn"])))

    def clean_tuple_element(self):
        ink, glyph = self._room_ink()
        self._label(glyph + "room", 0, 0, color=self.pal["text"])
        line = sc.addLine(0, 0, 1, 1, QPen(QColor(ink)))

    def clean_rungs_and_shapes(self, state):
        self._label("x", 0, 0, color=self._ink["error_text"])
        self._add_placard("x", 0, 0, color=self._derived("warn_text"))
        ink = {"warn": "warn_text", "error": "error_text"}.get(state, "muted")
        self._label("x", 0, 0, color=self._ink.get(ink, self.pal["muted"]))
        self._label("x", 0, 0, color=self.pal.get("text", "#000000"))
        self._caption("x", self.pal["text"])
        self._chip("x", "warn_text")
        self._cards["ring"].setBrush(QBrush(QColor(self.pal["warn"])))
        self._marker(0, 0, self.pal["warn"], hollow=True)
'''
_REACHED = {("by_helper_return", "foreground"), ("by_dict_of_hues", "css-color"),
            ("by_for_over_pairs", "text-call:_label"), ("by_rich_text", "css-color"),
            ("by_attribute_palette", "text-call:_label"), ("by_attribute_hue", "text-call:_label"),
            ("by_get", "text-call:_label"), ("by_computed_key", "text-call:_label"),
            ("by_key_loop", "text-call:_add_placard"), ("by_lookup", "text-call:_add_placard"),
            ("by_lookup_of_a_lookup", "css-color"), ("by_derived_copy", "text-call:_label"),
            ("by_hue_wrapper", "text-call:_caption"), ("by_key_wrapper", "text-call:_chip"),
            ("by_text_attribute", "text-item-brush"), ("by_text_key", "text-item-brush")}


def test_calibration_the_census_follows_names_attributes_lookups_and_wrappers():
    """A hue reaches a sink through a name, a ``for`` over hue pairs or over keys, a dict of hues, a rich-text span,
    a helper's return, an attribute bound in another method, ``.get``, a computed key, a lookup (and a lookup of a
    lookup) handed a status key, a derived copy, a wrapper's argument (a hue, or a key) and a text item held on an
    attribute or under a dict key -- each found, as its sink. A helper's NON-hue tuple element, the text rungs, a
    lookup's text key, a dict of rung names, a wrapper handed a text ink and a SHAPE in a raw hue are not."""
    found = census(_REACH)
    got = {(scope, kind) for _f, scope, kind, _l, _e in found}
    assert got == _REACHED, (f"missed: {sorted(_REACHED - got)}; false: {sorted(got - _REACHED)}")


def test_the_allow_list_exempts_one_ink_not_a_function():
    """THE ALLOW-LIST names one INK. Run over the real modules with one ink each turned raw -- beside an exempt one
    (the map pill's WORD, a second tree-row tint, the journey row's name), in the setup dialog's report (its
    advice span, a row's label), through backdrop's derived-palette attribute, its ``.get``, and through the
    stage's own ``_derived`` road -- the judgement must FAULT every one. Each is judged over its own module and
    behaviordoc (the stage's road lives there), which judge clean unedited: each fault is the edit's."""
    def faults(f, old=None, new=None):
        only = {f, "behaviordoc.py"}
        return _judge(census(_workspace_sources(only, None if old is None else (f, old, new))))[0]

    cases = {
        "the pill's word in the dot's hue": ("mapview.py", '(word, self.pal["muted"])', "(word, dot)"),
        "a second member-row tint": ("shell.py", "mi.setForeground(0, QBrush(QColor(col)))",
                                     "mi.setForeground(0, QBrush(QColor(col)))\n"
                                     "                mi.setForeground(1, QBrush(QColor(col)))"),
        "the journey row's name raw": ("shell.py",
                                       'jr.setForeground(0, QBrush(QColor(self._derived("accent_text"))))',
                                       'jr.setForeground(0, QBrush(QColor(self.pal["warn"])))'),
        "the journey row's name through _derived": ("shell.py",
                                                    'jr.setForeground(0, QBrush(QColor(self._derived("accent_text'
                                                    '"))))',
                                                    'jr.setForeground(0, QBrush(QColor(self._derived("warn"))))'),
        "the setup advice span": ("setupdialog.py", 'color:{self.pal["muted"]};">{_html', 'color:{self.pal["warn"]};">{_html'),
        "a setup row's label": ("setupdialog.py", 'lab.setStyleSheet("font-weight:600;")',
                                'lab.setStyleSheet(f"font-weight:600;color:{self.pal[\'warn\']};")'),
        "backdrop's derived palette, raw key": ("backdrop.py", 'self._ink["error_text"] if bad',
                                               'self._ink["error"] if bad'),
        "backdrop's .get": ("backdrop.py", "f\"color: {self._ink.get(ink, self.pal['muted'])};\"",
                            "f\"color: {self.pal.get('warn')};\""),
        "the placard through _derived": ("cutscenedoc.py", 'color=self._derived("warn_text"), tag="unresolved"',
                                         'color=self._derived("warn"), tag="unresolved"'),
        "a jam label through _derived": ("behaviordoc.py", 'color=self._derived("error_text"), dy=-20',
                                         'color=self._derived("error"), dy=-20'),
    }
    for f in sorted({f for f, _o, _n in cases.values()}):
        assert faults(f) == [], f"premise: {f} judges clean unedited"
    missed = [why for why, (f, old, new) in cases.items() if not faults(f, old, new)]
    assert missed == [], f"the census let these raw inks through: {missed}"


def test_no_raw_status_hue_inks_text_in_the_workspace():
    """I2b: the census over ``workspace/*.py``. Every raw ``warn`` / ``error`` / ``success`` handed to text ink is a
    fault unless the allow-list names that very ink (with why), as many times as it names; and every allow-list
    line must still name a real site."""
    found = census(_workspace_sources())
    assert found, "calibration: the census reads the workspace (the allow-listed sites at least)"
    faults, stale = _judge(found)
    assert faults == [], "text inked in a RAW status hue (spend its *_text rung):\n" + "\n".join(faults)
    assert stale == [], f"allow-list lines that match no site any more (drop or recount them): {stale}"


# ============================================================================ I3: no production code for a test
def test_the_cutscene_stage_keeps_no_placard_seam_for_tests():
    """I3: ``CutsceneStage._placard`` existed only so one test could read the placard; that test finds it in the
    scene now. Nothing in the package defines or reads it again."""
    assert not hasattr(CutsceneStage, "_placard"), "CutsceneStage._placard is back"
    pkg = _WORKSPACE.parent
    hits = [f"{p.relative_to(pkg)}:{i}" for p in pkg.rglob("*.py")
            for i, ln in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
            if re.search(r"\._placard\b", ln)]
    assert hits == [], hits
