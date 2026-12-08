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
  sheet inks ``$warn_text``. The stages' markers, pens and lines keep the canonical hue (a shape's floor is
  3.0; the lowest on ``surface`` is error in solarized-dark, 3.10), and so do the allow-listed status GLYPHS.
* I2 -- the fences. (a) contrast, read from what PAINTS: each stage word's brush against the stage's own
  background brush, through real StageCanvas / CutsceneStage instances fed a model that draws every such word,
  in all 8 palettes; the stages again across a LIVE theme switch (the Behavior one through its real doc's
  retheme); the tuning dialog's two warnings from its rendered pixels, built for real with a bare journey and a
  malformed block under the app's sheet. (b) a call-site census: an AST scan of ``workspace/*.py`` that fails
  on any raw status hue passed as TEXT ink -- a stage ``_label`` / ``_add_placard`` / map ``_pill`` argument, a
  chip's ink, a CSS/QSS ``color:`` in an f-string (a ``setStyleSheet`` or a rich-text ``<span style=...>``), a
  ``setForeground`` / ``setDefaultTextColor``, a QPalette text role, a text item's brush -- with an explicit,
  commented allow-list for the deliberate design-call sites, and a calibration that the scanner catches every
  sink kind, so it cannot pass by being blind.
* I3 -- ``CutsceneStage._placard`` was a property whose only reader was a test (test_workspace_stage_toml_b9's
  K3 fence). The fence finds the placard in the scene now (the shared oracle's ``placard_texts``) and builds
  the sentence it must say from the model; the property is gone. Fenced here: nothing in the package defines
  or reads it.

Colour is font-independent, so the offscreen colour reads hold (the skill's probe discipline); the pixels
natively are ``behavior:stage`` / ``behavior:sweep`` / ``cutscene:staged`` / ``cutscene:unresolved``.

Nothing here reads the developer's machine: every install lookup answers "no game" (``_no_real_install``),
prefs live under ``tmp_path``, the setup dialog's health report is a fixture, and every widget is parked by
``qt_drain`` (THE GC-CHILD LAW).
"""
from __future__ import annotations

import ast
import os
import re
from pathlib import Path

import pytest

pytest.importorskip("PySide6", reason="GUI extra not installed")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
os.environ.setdefault("FF9MAPKIT_NO_AUDIO", "1")

from PySide6.QtCore import QPoint, QRect, Qt                                  # noqa: E402
from PySide6.QtWidgets import (                                               # noqa: E402
    QApplication, QGraphicsEllipseItem, QGraphicsLineItem, QGraphicsSimpleTextItem, QLabel, QWidget,
)

from ff9mapkit import config, health, prefs                                   # noqa: E402
from ff9mapkit.editor.theme import THEMES, _contrast, _mix, derive, pick_palette   # noqa: E402
from ff9mapkit.workspace import behaviorscan, setupdialog, style              # noqa: E402
from ff9mapkit.workspace.behaviordoc import BehaviorDoc, StageCanvas          # noqa: E402
from ff9mapkit.workspace.cutscenedoc import CutsceneStage                     # noqa: E402
from ff9mapkit.workspace.tuningdialog import TuningDialog                     # noqa: E402

from tests.test_behaviordoc import demo_raw                                   # noqa: E402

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
                   "obstacles": [], "solids": [], "player": None, "cast": [], "legs": [], "unresolved": 3}
_CUTSCENE_VERDICTS = [{"a": (-400, 300), "b": (0, 0), "step": 2, "text": "Cid stalls 40u short of the well"}]
_PLACARD = "3 movement targets unresolved — not drawn (unknown name / unplaced actor)"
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


def test_the_cutscene_stages_words_follow_a_live_theme_switch(app):
    """The same switch on the Cutscene stage, as its host does it (CutsceneDoc.retheme: the stage's retheme,
    then the model re-fed): the verdict and the placard ink from the new palette."""
    c = _cutscene_stage(app, pick_palette("dark"))
    for mode in ("solarized-light", "nord", "light", "solarized-dark"):
        pal = pick_palette(mode)
        c.retheme(pal)
        c.set_scene(dict(_CUTSCENE_MODEL))
        _pump(app, 2)
        assert _status_word_faults(c, pal, _CUTSCENE_WORDS) == [], mode


# ============================================================================ I1/I2a: the tuning dialog
def _ink_on_ground(dlg, lab):
    """``(ink, ground)`` of ``lab`` as the dialog PAINTS it: the dialog grabbed over the label's rect, the ground
    its most common pixel, the ink the pixel that stands furthest from it."""
    img = dlg.grab(QRect(lab.mapTo(dlg, QPoint(0, 0)), lab.size())).toImage()
    counts = {}
    for y in range(img.height()):
        for x in range(img.width()):
            k = img.pixelColor(x, y).name()
            counts[k] = counts.get(k, 0) + 1
    ground = max(counts, key=counts.get)
    return max(counts, key=lambda k: _contrast(k, ground)), ground


@pytest.mark.parametrize("mode", PALETTES)
def test_the_tuning_dialogs_warnings_clear_the_text_floor(app, mode):
    """I1/I2a: the tuning dialog built for real -- a BARE journey with a malformed block, under the app's sheet
    on its parent window (where the Workspace puts it) -- and both warnings read from the dialog's own rendered
    pixels: their ink against the ground they sit on, 4.5 or better."""
    pal = pick_palette(mode)
    host = QWidget()
    host.setStyleSheet(style.qss(pal))
    host.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    dlg = TuningDialog(host, pal, "southring", {"character": "a bare value"}, is_bare=True)
    dlg.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    dlg.show()
    _pump(app)
    warns = [w for w in dlg.findChildren(QLabel) if w.text().startswith("⚠")]
    assert len(warns) == 2, f"premise: the bare-journey and the malformed-block warnings {[w.text() for w in warns]}"
    for lab in warns:
        ink, ground = _ink_on_ground(dlg, lab)
        assert ground == pal["bg"], f"calibration: the warning sits on the dialog's bg ({ground} vs {pal['bg']})"
        assert _contrast(ink, ground) >= TEXT_FLOOR, \
            f"{lab.text()[:40]!r} paints {ink} on {ground}: {_contrast(ink, ground):.2f}:1, under {TEXT_FLOOR}"
    dlg.reject()


# ============================================================================ the allow-listed glyphs
@pytest.mark.parametrize("mode", PALETTES)
def test_the_setup_dialogs_status_glyphs_clear_the_shape_floor(app, monkeypatch, tmp_path, mode):
    """The census's allow-list keeps the setup dialog's ✓ / ⚠ / ✕ beside each health row on the canonical hue: a
    status GLYPH, not words (the row's label and value carry the words, in text inks). Its floor is the shape
    floor, read from the dialog's rendered pixels on its ground in all 8 palettes. The health report is a
    fixture: nothing probes this machine."""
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
    glyphs = {w.text(): w for w in dlg.findChildren(QLabel) if w.text() in setupdialog._GLYPH.values()}
    assert set(glyphs) == set(setupdialog._GLYPH.values()), f"premise: one glyph per level {sorted(glyphs)}"
    for level, g in setupdialog._GLYPH.items():
        ink, ground = _ink_on_ground(dlg, glyphs[g])
        hue = {"ok": "success", "warn": "warn", "bad": "error"}[level]
        assert ground == pal["bg"], f"calibration: the glyph sits on the dialog's bg ({ground})"
        assert ink == pal[hue], f"the {level} glyph inks {ink}, not its canonical {hue} {pal[hue]}"
        assert _contrast(ink, ground) >= SHAPE_FLOOR, f"the {level} glyph: {_contrast(ink, ground):.2f}:1"
    dlg.close()


def test_the_map_cards_status_dot_clears_the_shape_floor():
    """The census's allow-list keeps the campaign map's status dot (● before 'entry' / 'needs export' /
    'unreachable', mapview._status_pill) on the canonical hue: a shape, its word beside it in muted text. It is
    drawn on POSTER cards only, on the pill's plate -- ``surface`` at alpha 230 -- over the card: the card's own
    ``surface_btn`` while its art is not cached, and the plate the map's own comment calls the ground ("text on it
    reads as text-on-surface"). Measured on both, in all 8 palettes.

    NOT a claim about every pixel of art: over a pure-white or pure-black stretch of thumbnail the 10% the plate
    lets through moves it, and the dot falls to 2.3-2.7:1 in nord, solarized and gruvbox (the lane's report has
    the numbers). That is an on-art question -- the backdrop's two-tone halo is the house answer to it -- and left
    to the owner, not fixed here."""
    a = 230 / 255
    for mode, pal in THEMES.items():
        for under in (pal["surface_btn"], pal["surface"]):
            plate = _mix(under, pal["surface"], a)
            for hue in ("success", "warn", "error"):
                assert _contrast(pal[hue], plate) >= SHAPE_FLOOR, (mode, hue, under, _contrast(pal[hue], plate))


# ============================================================================ I2b: the call-site census
_STATUS = ("warn", "error", "success")
_PAL_END = re.compile(r"(?:^|[._])(?:pal|palette|dpal)$")
_PAL_CALLS = {"derive", "pick_palette"}
_TEXT_ROLES = re.compile(r"ColorRole\.(?:Text|WindowText|ButtonText|BrightText|HighlightedText|PlaceholderText|"
                         r"ToolTipText)\b")
_CSS_COLOR = re.compile(r"(?<![-\w])color\s*:\s*$")
_CSS_COLOR_ANY = re.compile(r"(?<![-\w])color\s*:\s*(?:%s|\{)")
#: a call that draws WORDS, and which of its arguments ink them (None: every argument -- the text is a string,
#: its places numbers, so a raw hue anywhere in it is the ink)
_TEXT_CALLS = {"_label": None, "_add_placard": None, "_pill": None, "setDefaultTextColor": None,
               "setForeground": None, "set_chip": ("ink", 2)}
_TEXT_ITEMS = {"addSimpleText", "addText", "QGraphicsSimpleTextItem", "QGraphicsTextItem"}

# THE ALLOW-LIST: the deliberate design-call sites that hand a raw status hue to a text sink. Each says why; a new
# one cannot ship without a line here, and a line that no longer matches a site fails too (it cannot rot).
_ALLOWED = {
    # OWNER DESIGN CALL, left alone by the audit: a campaign tree row's words take their field's health hue
    # (shell._health: unreachable red, needs-export amber, entry green) -- the tree's status channel, with the
    # field icon tinted to match.
    ("shell.py", "_populate", "foreground"),
    # A status GLYPH, not words: the setup dialog's ✓ / ⚠ / ✕ beside each health row (its words carry the text
    # inks). Shape floor 3.0 on its ground, from pixels: test_the_setup_dialogs_status_glyphs_clear_the_shape_floor.
    ("setupdialog.py", "refresh", "css-color"),
    # A status GLYPH, not words: the map card's ● before its muted status word (mapview._status_pill's docstring:
    # "a status dot (shape, canonical hue) + muted text"). test_the_map_cards_status_dot_clears_the_shape_floor
    # (and what it leaves to the owner: the dot over extreme thumbnail art).
    ("mapview.py", "_status_pill", "text-call:_pill"),
}


def _name(node):
    """The terminal name of a call's callee (``self.a.b(...)`` -> ``b``), or None."""
    f = node.func if isinstance(node, ast.Call) else node
    return f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else None


class _Scope:
    """One top-level function's (or the module's) flow-insensitive view: which names are bound to a palette, which
    to a raw status hue (``raw``), and per-index for a tuple unpacked from a raw-returning call."""

    def __init__(self, returns):
        self.returns = returns                 # {function name: "*" or {raw tuple indexes}}
        self.pals, self.raw = set(), set()

    def is_pal(self, node):
        if isinstance(node, ast.Call) and _name(node) in _PAL_CALLS:
            return True
        if isinstance(node, ast.Name) and node.id in self.pals:
            return True
        try:
            return bool(_PAL_END.search(ast.unparse(node)))
        except Exception:                      # noqa: BLE001
            return False

    def raw_ref(self, node):
        """Does ``node`` (anywhere in its subtree) reach a raw status hue?"""
        for n in ast.walk(node):
            if (isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Constant) and n.slice.value in _STATUS
                    and self.is_pal(n.value)):
                return True
            if isinstance(n, ast.Name) and n.id in self.raw:
                return True
            if isinstance(n, ast.Call) and _name(n) in self.returns:
                return True
        return False

    def bind(self, target, value):
        if isinstance(target, ast.Name):
            if self.is_pal(value) and not isinstance(value, ast.Subscript):
                self.pals.add(target.id)
            if self.raw_ref(value):
                self.raw.add(target.id)
        elif isinstance(target, (ast.Tuple, ast.List)):
            if isinstance(value, (ast.Tuple, ast.List)) and len(value.elts) == len(target.elts):
                for t, v in zip(target.elts, value.elts):
                    self.bind(t, v)
            elif isinstance(value, ast.Call) and _name(value) in self.returns:
                idx = self.returns[_name(value)]
                for i, t in enumerate(target.elts):
                    if isinstance(t, ast.Name) and (idx == "*" or i in idx):
                        self.raw.add(t.id)
            elif self.raw_ref(value):
                for t in target.elts:
                    for n in ast.walk(t):
                        if isinstance(n, ast.Name):
                            self.raw.add(n.id)

    def bind_for(self, target, it):
        """``for a, b in ((pal["warn"], "x"), ...)`` binds per index; any other iterable reaching a raw hue
        binds every name."""
        if isinstance(it, (ast.Tuple, ast.List)) and isinstance(target, ast.Tuple) and all(
                isinstance(e, ast.Tuple) and len(e.elts) == len(target.elts) for e in it.elts):
            for i, t in enumerate(target.elts):
                for e in it.elts:
                    self.bind(t, e.elts[i])
        elif self.raw_ref(it):
            for n in ast.walk(target):
                if isinstance(n, ast.Name):
                    self.raw.add(n.id)


def _returns_raw(tree):
    """``{function name: "*" | {indexes}}``: every function whose return reaches a raw status hue (a tuple return
    is judged per element, so ``ink, glyph = self._room_ink(...)`` marks the ink and not the glyph)."""
    out = {}
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        sc = _Scope({})
        _bind_all(sc, fn)
        for r in ast.walk(fn):
            if not isinstance(r, ast.Return) or r.value is None:
                continue
            if isinstance(r.value, ast.Tuple):
                idx = {i for i, e in enumerate(r.value.elts) if sc.raw_ref(e)}
                if idx and out.get(fn.name) != "*":
                    out[fn.name] = set(out.get(fn.name, set())) | idx
            elif sc.raw_ref(r.value):
                out[fn.name] = "*"
    return out


def _bind_all(sc, scope):
    for _ in range(2):                         # twice: a name bound from a name bound later in the source
        for n in ast.walk(scope):
            if isinstance(n, ast.Assign):
                for t in n.targets:
                    sc.bind(t, n.value)
            elif isinstance(n, (ast.AnnAssign, ast.NamedExpr)) and n.value is not None:
                sc.bind(n.target, n.value)
            elif isinstance(n, ast.For):
                sc.bind_for(n.target, n.iter)
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n is not scope:
                args = n.args.args + n.args.kwonlyargs
                defaults = n.args.defaults + [d for d in n.args.kw_defaults if d is not None]
                for a, d in zip(args[len(args) - len(defaults):], defaults):
                    sc.bind(ast.Name(id=a.arg), d)


def _css_sinks(sc, node):
    """A CSS/QSS ``color:`` written from a raw hue in an f-string, a ``%`` format, a ``.format`` or a ``+``."""
    if isinstance(node, ast.JoinedStr):
        lit = ""
        for v in node.values:
            if isinstance(v, ast.Constant):
                lit += str(v.value)
            elif isinstance(v, ast.FormattedValue):
                if _CSS_COLOR.search(lit) and sc.raw_ref(v.value):
                    return True
                lit = ""
    if isinstance(node, ast.BinOp):
        left = node.left
        if isinstance(node.op, ast.Mod) and isinstance(left, ast.Constant) and isinstance(left.value, str):
            return bool(_CSS_COLOR_ANY.search(left.value)) and sc.raw_ref(node.right)
        if isinstance(node.op, ast.Add):
            tail = (left.value if isinstance(left, ast.Constant) and isinstance(left.value, str) else
                    str(left.values[-1].value) if isinstance(left, ast.JoinedStr) and left.values
                    and isinstance(left.values[-1], ast.Constant) else "")
            return bool(_CSS_COLOR.search(tail)) and sc.raw_ref(node.right)
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format"
            and isinstance(node.func.value, ast.Constant) and isinstance(node.func.value.value, str)):
        return bool(_CSS_COLOR_ANY.search(node.func.value.value)) and any(
            sc.raw_ref(a) for a in [*node.args, *(k.value for k in node.keywords)])
    return False


def census(source, filename="<src>"):
    """Every place ``source`` hands a raw status hue to TEXT ink: ``[(filename, scope, sink, line)]``. The scope
    is the top-level function or method it sits in (``<module>`` outside one)."""
    tree = ast.parse(source)
    returns = _returns_raw(tree)
    scopes = [("<module>", tree)]
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) or isinstance(node, ast.Module):
            for b in node.body:
                if isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    scopes.append((b.name, b))
    found = []
    for name, scope in scopes:
        sc = _Scope(returns)
        _bind_all(sc, scope)
        texts = set()                          # names bound to a text item (its brush is its ink)
        for n in ast.walk(scope):
            if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and _name(n.value) in _TEXT_ITEMS:
                texts |= {t.id for t in n.targets if isinstance(t, ast.Name)}
        if name == "<module>":                 # the module's own statements only: functions are their own scopes
            nodes = [n for b in tree.body if not isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef,
                                                                 ast.ClassDef)) for n in ast.walk(b)]
        else:
            nodes = list(ast.walk(scope))
        for n in nodes:
            line = getattr(n, "lineno", 0)
            if isinstance(n, ast.Call):
                callee = _name(n)
                if callee in _TEXT_CALLS:
                    spec = _TEXT_CALLS[callee]
                    if spec is None:
                        args = [*n.args, *(k.value for k in n.keywords)]
                    else:
                        kw, pos = spec
                        args = [k.value for k in n.keywords if k.arg == kw] + n.args[pos:pos + 1]
                    if any(sc.raw_ref(a) for a in args):
                        kind = {"setForeground": "foreground", "setDefaultTextColor": "default-text-color",
                                "set_chip": "chip-ink"}.get(callee, f"text-call:{callee}")
                        found.append((filename, name, kind, line))
                elif callee == "setColor" and any(_TEXT_ROLES.search(ast.unparse(a)) for a in n.args[:-1]) \
                        and n.args and sc.raw_ref(n.args[-1]):
                    found.append((filename, name, "palette-role", line))
                elif (callee == "setBrush" and isinstance(n.func, ast.Attribute)
                      and isinstance(n.func.value, ast.Name) and n.func.value.id in texts
                      and any(sc.raw_ref(a) for a in n.args)):
                    found.append((filename, name, "text-item-brush", line))
            if isinstance(n, ast.Dict):
                for k, v in zip(n.keys, n.values):
                    if k is not None and _TEXT_ROLES.search(ast.unparse(k)) and sc.raw_ref(v):
                        found.append((filename, name, "palette-role", line))
            if _css_sinks(sc, n):
                found.append((filename, name, "css-color", line))
    return sorted(set(found))


def _workspace_census():
    out = []
    for p in sorted(_WORKSPACE.glob("*.py")):
        out += census(p.read_text(encoding="utf-8"), p.name)
    return out


# Every sink kind the census claims to see, each written with a raw hue (it must be FOUND) and with the hue's
# text rung (it must NOT be): the scanner's own calibration, so the census cannot pass by being blind.
_CALIBRATION = {
    "text-call:_label": ('self._label("x", 0, 0, color=pal["warn"])',
                         'self._label("x", 0, 0, color=self._derived("warn_text"))'),
    "text-call:_add_placard": ('self._add_placard("x", 0, 0, color=self.pal["error"])',
                               'self._add_placard("x", 0, 0, color=self._derived("error_text"))'),
    "text-call:_pill": ('self._pill(0, 0, [("●", self.pal["success"])])',
                        'self._pill(0, 0, [("●", self.pal["muted"])])'),
    "chip-ink": ('self.crumb.set_chip("BATTLE", self.pal["warn"], self.pal["error"])',
                 'self.crumb.set_chip("BATTLE", self.pal["warn"], self._derived("warn_fg"))'),
    "foreground": ('item.setForeground(0, QBrush(QColor(self.pal["warn"])))',
                   'item.setForeground(0, QBrush(QColor(self._derived("warn_text"))))'),
    "default-text-color": ('t.setDefaultTextColor(QColor(palette["error"]))',
                           't.setDefaultTextColor(QColor(palette["text"]))'),
    "palette-role": ('qp.setColor(QPalette.ColorRole.WindowText, QColor(pal["warn"]))',
                     'qp.setColor(QPalette.ColorRole.Window, QColor(pal["warn"]))'),
    "text-item-brush": ('t = sc.addSimpleText("x")\n    t.setBrush(QBrush(QColor(pal["error"])))',
                        't = sc.addEllipse(0, 0, 1, 1)\n    t.setBrush(QBrush(QColor(pal["error"])))'),
    "css-color": ('lab.setStyleSheet(f"font-weight:700;color:{self.pal[\'warn\']};")',
                  'lab.setStyleSheet(f"border-left:4px solid {self.pal[\'warn\']};color:{self.pal[\'text\']};")'),
}


@pytest.mark.parametrize("kind", sorted(_CALIBRATION))
def test_calibration_the_census_sees_every_sink(kind):
    """The scanner finds a raw hue at each sink kind -- directly, through a local name, through a dict of hues,
    through a helper that returns one -- and passes the same sink inked in a text rung."""
    bad, good = _CALIBRATION[kind]
    found = census(f"def f(self, pal, palette, item, t, qp, lab, sc):\n    {bad}\n")
    assert [f[2] for f in found] == [kind], found
    assert census(f"def f(self, pal, palette, item, t, qp, lab, sc):\n    {good}\n") == []


def test_calibration_the_census_follows_names_and_helpers():
    """A hue reaches a sink through a name, a ``for`` over hue pairs, a dict of hues, a rich-text span and a
    helper's return -- the shapes the real sites take (the tree rows' ``col = _health(...)``, the setup dialog's
    ``col = {...}``) -- and a helper's NON-hue tuple element stays clean (``ink, glyph = self._room_ink(...)``)."""
    src = '''
def _health(node, pal):
    return pal["error"] if node else None

class W:
    def _room_ink(self):
        return self.pal["error"], "x "

    def a(self):
        col = _health(1, self.pal)
        mi.setForeground(0, QBrush(QColor(col)))

    def b(self):
        col = {"ok": self.pal["success"], "bad": self.pal["error"]}
        mark.setStyleSheet(f"color:{col.get(level, self.pal['muted'])};font-weight:700;")

    def c(self):
        for ink, word in ((self.pal["warn"], "w"), (self.pal["muted"], "m")):
            self._label(word, 0, 0, color=ink)

    def d(self):
        return f'<span style="color:{self.pal["error"]};">x</span>'

    def e(self):
        ink, glyph = self._room_ink()
        self._label(glyph + "room", 0, 0, color=self.pal["text"])
        line = sc.addLine(0, 0, 1, 1, QPen(QColor(ink)))
'''
    found = {(scope, kind) for _f, scope, kind, _l in census(src)}
    assert found == {("a", "foreground"), ("b", "css-color"), ("c", "text-call:_label"), ("d", "css-color")}, found


def test_no_raw_status_hue_inks_text_in_the_workspace():
    """I2b: the census over ``workspace/*.py``. Every raw ``warn`` / ``error`` / ``success`` handed to text ink is a
    fault unless the allow-list names it (with why); and every allow-list line must still name a real site."""
    found = _workspace_census()
    assert found, "calibration: the census reads the workspace (the allow-listed sites at least)"
    keys = {(f, scope, kind) for f, scope, kind, _l in found}
    faults = [f"{f}:{line} in {scope}: a raw status hue as {kind}" for f, scope, kind, line in found
              if (f, scope, kind) not in _ALLOWED]
    assert faults == [], "text inked in a RAW status hue (spend its *_text rung):\n" + "\n".join(faults)
    stale = sorted(_ALLOWED - keys)
    assert stale == [], f"allow-list lines that match no site any more (drop them): {stale}"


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
