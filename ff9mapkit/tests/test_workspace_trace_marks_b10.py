"""Fences for the no-emoji pass's TRACE lane (C1): the Trace tab says a warning with the state mark, never U+26A0.

THE OWNER'S RULE (memory feedback-no-emoji-glyphs-svg-icons): U+26A0 paints as a COLOUR BITMAP on Windows that
ignores the app's ink. ``workspace/tracedoc.py`` held 37 of them -- the most of any file -- in the status line under
the Generate row, the Inspector's "THIS TRACE" summary, the cut-out combo and the reopen/regenerate sentences. The
mechanisms (tests/test_workspace_marks_b10.py) are spent here:

* C1a -- the file holds NO emoji-class character in its output text (the M5 scanner, run on this file alone), and
  the census allow-list (tests/test_gui_no_emoji.py ALLOWED) holds no tracedoc site: the lane deletes its block in
  the commit that fixes the sites, or the static census goes red on the stale entries.
* C1b -- THE STATUS LINE THAT LEADS WITH A WARNING IS A WARNING LINE. The status (a ``widgets.LineNote``, which wears
  ``widgets.state_mark``) used to say "<U+26A0> 2 above the horizon (red) · ..." in the MUTED state whenever
  ``_refresh`` composed it from what it judged: the glyph was the only thing that said "warning". Now the line is
  set ``warn`` whenever a warning clause (the trace's own, or the project's rows it cannot read or draw) leads it,
  so the alert mark sits before its first line, its ink is the warn ink and a screen reader hears "Warning"; the
  clauses stay plain words joined by " · ", ONE mark for the line. A status with nothing to fix stays unmarked.
* C1c -- every route that already set a state (Generate's refusal, Detect floor, an opaque cut-out, a pitch the
  slider cannot hold, a reopen that rebuilt the session, the record that did not save) keeps it and drops the glyph:
  its mark comes from the state.
* C1d -- each Inspector line that holds a problem is its own label and takes its own mark (``set_state`` installs
  it); the record-did-not-save line and the changed-since line too.
* C1e -- the cut-out combo's items hold no picture: the problem is NAMED in words ("invalid contact", "needs its
  PNG").
* C1f -- the call-site proof in pixels (colour is font-independent, so offscreen holds): the status line and an
  Inspector line PAINT the alert mark in their own ink, ahead of words that carry no glyph.
* C1g -- ONE FACT, ONE MARK: the session record that did not save is an ERROR on the status line AND on the
  Inspector's stamp line ("Problem", the error mark) -- both read one judge, ``TraceDoc._stamp_state``. The stamp
  line used to choose only warn, so the same failure wore two marks and two words.
* C1h -- A WARNING THAT LEADS THE LINE STARTS AS A SENTENCE. The glyph used to sit in front of each clause and hid
  its lowercase start; now a clause that begins with a word is capitalised AT ITS SOURCE ("Pitch 52 is outside...",
  "The source photo ...", "Could not read ...", "No field.toml is beside ...", "The field on disk ...", "The
  outline crosses itself", "Removed back_door, ..."), while one that begins with a file or row name keeps the
  name's own case ("fg0's PNG ...", "photo.trace.json is older ...", "traced_zone0 lost ...") -- never the whole
  line upper-cased.
* C1i -- THE MARK LEAVES: a composed status that was a warning goes back to no state, no mark and no description
  once the last warning is fixed (a state that sticks would keep saying "Warning" about nothing).

This file holds escapes, never the glyph (C1a reads it). Offscreen; nothing here measures a width (the native look at 100/150 in
light and nord is gui_snap's trace:* surfaces, Read by eye). Nothing reaches the developer's machine: every game
lookup lands on an empty tmp folder with the fall-through closed, prefs and the kit cache are tmp folders, the
photos and projects are written under ``tmp_path``, the cut-out picker is a stubbed instance seam under the shared
``seam_watchdog``, and every widget is parked by ``qt_drain`` (THE GC-CHILD LAW).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6", reason="GUI extra not installed")
pytest.importorskip("PIL")

from PySide6.QtCore import QPoint, QRect                                  # noqa: E402
from PySide6.QtGui import QColor, QImage                                  # noqa: E402
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget          # noqa: E402

from ff9mapkit import imagefield as IF                                    # noqa: E402
from ff9mapkit import prefs                                               # noqa: E402
from ff9mapkit.editor.theme import pick_palette                           # noqa: E402
from ff9mapkit.workspace import icons, style, widgets                     # noqa: E402
from ff9mapkit.workspace.tracedoc import TraceDoc                         # noqa: E402
from tests import _glyph_census as gc                                     # noqa: E402

KIT = Path(__file__).resolve().parents[1]                                 # the ff9mapkit checkout
W = "\u26a0"                                                          # the glyph that must not come back


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_real_install(tmp_path, monkeypatch):
    """NEVER THE REAL INSTALL (tests/test_worldforest.py's _no_real_install): the game is an EMPTY tmp folder, made
    first (find_game_path trusts only a path that exists); the fall-through (user config, registry, Steam, the
    default path) is closed; the kit cache and prefs are tmp."""
    from ff9mapkit import config, provision
    game = tmp_path / "game"
    game.mkdir()
    monkeypatch.setenv("FF9_GAME_PATH", str(game))
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, probe, lambda: [])
    monkeypatch.setattr(provision, "cache_dir", lambda: tmp_path / "_kit_cache")
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs" / "prefs.json")
    return game


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    """THE GC-CHILD LAW: the widgets a test built die parked, never under a forced GC pass mid-test."""
    yield
    qt_drain()


@pytest.fixture(autouse=True)
def _no_modal_past_the_seam(app, seam_watchdog):
    """The cut-out picker is answered through its instance seam (``_ask_cutout``). One a call site stops sending
    through it would exec a real QFileDialog and wait forever: the shared watchdog closes it and FAILS the test."""
    yield seam_watchdog


def test_no_test_here_finds_the_real_install(_no_real_install):
    from ff9mapkit import config
    assert Path(config.find_game_path()) == _no_real_install


# ------------------------------------------------------------------------------------------------ helpers
class _Run:
    """The run_job seam: records the argv, reports 'started'."""

    def __init__(self):
        self.calls = []

    def __call__(self, argv, **kw):
        self.calls.append((list(argv), kw))
        return True


def _pump(n=4):
    for _ in range(n):
        QApplication.processEvents()


def _doc(theme="dark"):
    """A SHOWN Trace tab under the app sheet (the state's ink is the sheet's), its Inspector summary hosted beside it
    under the same sheet (the shell docks it; here a plain host does)."""
    pal = pick_palette(theme)
    sheet = style.qss(pal, "comfortable", 100)
    doc = TraceDoc(pal, KIT, run=_Run())
    doc.setStyleSheet(sheet)
    doc.resize(1100, 720)
    doc.show()
    ins = QWidget()
    ins.setStyleSheet(sheet)
    QVBoxLayout(ins).addWidget(doc.instruments)
    # roomy: offscreen's stub font runs wide, and a squeezed caption wraps past the height its host gave it (its
    # first line then sits above the label's top -- a host artefact, not the line's; widths are gui_snap's to judge)
    ins.resize(640, 720)
    ins.show()
    doc._ins_host = ins                                  # kept alive with the doc (qt_drain parks both)
    _pump()
    return doc


def _photo(tmp_path, size=(800, 600)):
    from PIL import Image
    p = tmp_path / "photo.png"
    Image.new("RGB", size, (90, 80, 70)).save(p)
    return p


def _traced(tmp_path, theme="dark"):
    doc = _doc(theme)
    doc.load_image(_photo(tmp_path))
    doc.canvas._commit_floor([(130, 200), (254, 200), (364, 440), (20, 440)])
    _pump()
    return doc


def _draw(doc, kind, quad, *, to=0, message=""):
    """A zone drawn through the canvas's own signal path (four accepted clicks), as the author draws it."""
    doc.tools.set_current("regions")
    doc.rkind_btns[kind].setChecked(True)
    doc.gw_to.setValue(to)
    doc.ev_msg.setText(message)
    cam = doc.canvas.camera()
    doc._on_region_drawn([IF.click_to_world(cam, p) for p in quad])
    doc.tools.set_current("floor")


def _said_as(lab, state):
    """``lab`` says ``state`` with its mark -- and its words carry no glyph."""
    text = lab.text()
    assert W not in text, f"the warning glyph is back in {text!r}"
    assert lab.property("state") == state, (lab.property("state"), text)
    want = {"warn": "Warning", "error": "Problem", "": ""}[state]
    assert lab.accessibleDescription() == want, (lab.accessibleDescription(), text)
    if state:
        px = icons.text_icon_px(lab.font())
        assert widgets.mark_room(lab) == px + icons.text_icon_gap(px), f"no mark room on {text!r}"
    else:
        assert widgets.mark_room(lab) == 0, f"a mark on a line with nothing wrong: {text!r}"
    return text


def _dist(c, hexcol):
    q = QColor(hexcol)
    return abs(c.red() - q.red()) + abs(c.green() - q.green()) + abs(c.blue() - q.blue())


def _ink_px(img, x0, x1, ink, tol=60):
    return sum(1 for y in range(img.height()) for x in range(max(0, x0), min(img.width(), x1))
               if _dist(img.pixelColor(x, y), ink) <= tol)


def _grab(host, w):
    img = host.grab(QRect(w.mapTo(host, QPoint(0, 0)), w.size())).toImage()
    return img.convertToFormat(QImage.Format.Format_RGB32)


# ===================================================================================== C1a: the file holds none
def test_the_trace_tab_holds_no_emoji_glyph_in_its_output_text():
    """THE M5 SCANNER on this lane's file: no emoji-class character in any output literal of tracedoc.py (it held
    37 U+26A0). Docstrings and comments are not output and are not read."""
    left = gc.emoji_sites(["workspace/tracedoc.py"])
    assert left == [], "an emoji glyph in the Trace tab's text -- say it with the state mark or a word:\n" + \
        "\n".join(map(str, left))


def test_the_census_allows_no_trace_site_any_more():
    """C1a, the allow-list half: every tracedoc.py site is fixed, so the census's ALLOWED names none. An entry left
    behind fails test_gui_no_emoji's stale check (the nightly goes red), and while it is there a NEW U+26A0 on one of
    those very source lines would pass the census unseen. The lane deletes its block in the same commit."""
    from tests.test_gui_no_emoji import ALLOWED
    left = [a for a in ALLOWED if a[0] == "workspace/tracedoc.py"]
    assert left == [], f"{len(left)} tracedoc.py entries still allowed -- delete the block:\n" + \
        "\n".join(map(str, left))


def test_this_fence_file_holds_escapes_never_the_glyph():
    """C1a: the docstring's claim, read from the file's own bytes -- the glyph is named by its escape only (a
    literal one here is the very character the rule removes, and it slipped in once)."""
    text = Path(__file__).read_text(encoding="utf-8")
    assert chr(0x26A0) not in text, "a literal U+26A0 in this fence file -- write its escape"


# ===================================================================================== C1b: the composed status
def _above_horizon(doc, tmp_path):
    doc.canvas._commit_floor([(100, 100), (280, 100), (280, 430), (100, 430)])
    doc.pitch.setValue(6)                                # the horizon drops to y~175: two vertices above it


def _crossed(doc, tmp_path):
    doc.canvas._commit_floor([(100, 300), (280, 440), (280, 300), (100, 440)])   # a bowtie


def _png_missing(doc, tmp_path):
    doc._ask_cutout = lambda: None                       # the picker, cancelled: the contact stands
    doc.fg_btn.setChecked(True)
    doc._on_contact(230.0, 320.0)


def _door_untargeted(doc, tmp_path):
    _draw(doc, "gateway", [(40.0, 400.0), (150.0, 400.0), (150.0, 430.0), (40.0, 430.0)], to=0)


def _law_warned(doc, tmp_path):
    _draw(doc, "event", [(220.0, 380.0), (330.0, 380.0), (220.0, 430.0), (330.0, 430.0)],   # a bowtie zone
          message="It creaks underfoot.")


def _zone_hidden(doc, tmp_path):
    _draw(doc, "gateway", [(40.0, 120.0), (150.0, 120.0), (150.0, 150.0), (40.0, 150.0)], to=4005)
    doc.pitch.setValue(6)                                # its corners go above the horizon: hidden


def _project_rows_hidden(doc, tmp_path):
    """The project's own door, behind the camera at any pitch (as test_workspace_tracedoc's file row)."""
    doc._context = [{"kind": "gateway", "name": "behind", "to": 302, "entrance": 0,
                     "zone": [(-100.0, -9000.0), (100.0, -9000.0), (100.0, -8800.0), (-100.0, -8800.0)]}]
    doc._refresh_regions()


def _project_rows_unreadable(doc, tmp_path):
    toml = tmp_path / "proj" / "ROOM.field.toml"
    toml.parent.mkdir()
    toml.write_text("[field]\nid = 30779\n[[gateway]\n", encoding="utf-8")   # broken by hand
    assert doc._read_context(toml)


# (scenario, the clause the status must LEAD with)
COMPOSED = [
    (_above_horizon, "2 above the horizon (red)"),
    (_crossed, "The outline crosses itself"),            # the build's own clause, started as a sentence (C1h)
    (_png_missing, "1 PNG missing"),
    (_door_untargeted, "1 door without a target (right-click → Set gateway target)"),
    (_law_warned, "1 zone with a problem (point at one to read it)"),
    (_zone_hidden, "1 zone above the horizon, hidden — slide the pitch back to see it"),
    (_project_rows_hidden, "1 of the project's own doors and zones cannot be drawn at this pitch"),
    (_project_rows_unreadable, "Could not read the project's own doors and zones"),
]


@pytest.mark.parametrize("make, lead", COMPOSED, ids=[m.__name__.strip("_") for m, _ in COMPOSED])
def test_a_status_the_tab_composes_from_a_warning_is_a_warning_line(app, tmp_path, make, lead):
    """C1b: every clause ``_refresh`` composes from what it judged -- the trace's (vertices above the horizon, a
    crossed or too-narrow outline, cut-outs without a contact or a PNG, a door without a target, a zone the laws
    warn about or the pitch hides) and the project's own rows (unreadable, or not drawable at this pitch) -- LEADS
    the status in plain words, and the status is a WARN line: the mark before its first line, "Warning" to a
    screen reader. It used to be the muted state with U+26A0 in the words."""
    doc = _traced(tmp_path)
    make(doc, tmp_path)
    doc._refresh()
    _pump()
    text = _said_as(doc.status, "warn")
    assert text.startswith(lead), text


def test_several_warnings_share_one_line_and_one_mark(app, tmp_path):
    """C1b: warnings that join keep their words, separated as before (" · "), with ONE mark for the line -- never a
    mark (or a glyph) per clause."""
    doc = _traced(tmp_path)
    _png_missing(doc, tmp_path)
    _door_untargeted(doc, tmp_path)
    doc._refresh()
    text = _said_as(doc.status, "warn")
    assert text.split(" · ") == ["1 PNG missing", "1 door without a target (right-click → Set gateway target)",
                                 "1 zone with a problem (point at one to read it)"], text   # (the door's own: no target)


def test_a_status_with_nothing_to_fix_wears_no_mark(app, tmp_path):
    """C1b's other half: a traced floor with nothing to fix is the next step alone -- no state, no mark, no
    description. (A mark on every line would say nothing.)"""
    doc = _traced(tmp_path)
    doc._refresh()
    assert _said_as(doc.status, "") == "Generate the field project."
    doc2 = _doc()
    assert _said_as(doc2.status, "") == doc2._TEACH                  # the empty tab's teach


def _fix_png(doc):
    doc.fg_box.setCurrentIndex(0)
    doc.on_fg_remove()                                   # the cut-out that owed its PNG goes


def _fix_pitch(doc):
    doc.pitch.setValue(26)                               # the vertices come back below the horizon


def _fix_door(doc):
    doc._regions[0]["to"] = 4005                         # the door gets a target...
    doc._refresh_regions()                               # ...and the laws re-judge it


@pytest.mark.parametrize("make, fix", [(_png_missing, _fix_png), (_above_horizon, _fix_pitch),
                                       (_door_untargeted, _fix_door)], ids=["png", "pitch", "door"])
def test_the_status_mark_leaves_when_the_last_warning_is_fixed(app, tmp_path, make, fix):
    """C1i: the composed status goes warn -> clean on the SAME label: once the last warning is fixed it is the next
    step alone, with no state, no mark and no description left behind. A fresh tab with nothing to fix proves
    nothing about this -- its status never held a state to shed."""
    doc = _traced(tmp_path)
    make(doc, tmp_path)
    doc._refresh()
    _pump()
    _said_as(doc.status, "warn")
    fix(doc)
    doc._refresh()
    _pump()
    assert _said_as(doc.status, "") == "Generate the field project."
    for lab in (doc.ins_floor, doc.ins_fg, doc.ins_zones):
        _said_as(lab, "")                                # the Inspector's lines shed theirs too


# ===================================================================================== C1c: the routes with a state
def _generate_crossed(doc, tmp_path):
    _crossed(doc, tmp_path)
    doc.on_generate()


def _opaque_png(doc, tmp_path):
    from PIL import Image
    png = tmp_path / "opaque.png"
    Image.new("RGB", (800, 600), (200, 30, 30)).save(png)             # no alpha at all (T21)
    doc._ask_cutout = lambda: str(png)
    doc.fg_btn.setChecked(True)
    doc._on_contact(230.0, 320.0)


def _record_unsaved(doc, tmp_path):
    doc._project = {"out": str(tmp_path / "proj"), "name": "HALL", "fid": "30779"}
    doc._record_error = "Could not write the session record photo.trace.json (Access is denied)"
    doc._stamped = False
    doc._refresh()


def _changed_since(doc, tmp_path):
    doc._project = {"out": str(tmp_path / "proj"), "name": "HALL", "fid": "30779"}
    doc._stamped = False
    doc._refresh()


ROUTED = [
    (_generate_crossed, "error", "The floor cannot be built: the outline crosses itself"),
    (_opaque_png, "warn", "fg0's PNG has no transparent pixels"),
    (_record_unsaved, "error", "Could not write the session record"),
    (_changed_since, "warn", "Changed since the last Generate — Regenerate HALL to update the project"),
]


@pytest.mark.parametrize("make, state, lead", ROUTED, ids=[m.__name__.strip("_") for m, *_ in ROUTED])
def test_a_route_that_set_its_state_keeps_it_and_drops_the_glyph(app, tmp_path, make, state, lead):
    """C1c: Generate's refusal of a crossed floor (error), an opaque cut-out (T21, warn), the session record that
    did not save (error) and edits the project on disk does not have (warn) -- each leads with its words and takes
    its mark from the state it already set."""
    doc = _traced(tmp_path)
    make(doc, tmp_path)
    _pump()
    text = _said_as(doc.status, state)
    assert text.startswith(lead), text


def test_detect_floor_finding_none_is_a_warning_in_words(app, tmp_path):
    pytest.importorskip("numpy")
    doc = _doc()
    doc.load_image(_photo(tmp_path))                     # one flat colour: no floor boundary
    doc.detect_btn.click()
    assert _said_as(doc.status, "warn").startswith("No floor found — "), doc.status.text()


def test_a_pitch_the_slider_cannot_hold_leads_a_warning_line(app, tmp_path):
    photo = _photo(tmp_path)
    side = tmp_path / "photo.trace.json"
    side.write_text(json.dumps({"image": str(photo), "pitch": 52,
                                "floor": [[100, 300], [200, 300], [150, 400]]}), encoding="utf-8")
    doc = _doc()
    doc.load_trace(side)
    assert _said_as(doc.status, "warn").startswith(
        "Pitch 52 is outside this slider (now 48) — a Regenerate re-projects through 48 and MOVES the floor · "
        "Reopened photo.trace.json"), doc.status.text()


def _built_project(tmp_path):
    """A REAL compiled image-field project (the offline builder itself) and its session record."""
    from PIL import Image
    photo = tmp_path / "room.png"
    Image.new("RGB", (1536, 1792), (90, 80, 70)).save(photo)
    floor = [(130.0, 200.0), (254.0, 200.0), (364.0, 440.0), (20.0, 440.0)]
    man = IF.build_image_field(photo, floor, tmp_path / "proj", name="HALL3", field_id=30779, pitch=21)
    toml = Path(man["toml"])
    side = toml.parent / "room.trace.json"
    side.write_text(json.dumps({"image": str(photo), "pitch": 21, "floor": [list(p) for p in floor],
                                "fg": [{"contact": [230, 320], "image": str(tmp_path / "gone.png"),
                                        "offset": None}],
                                "regions": [], "name": "HALL3", "id": "30779"}), encoding="utf-8")
    return toml, side, photo


def test_a_reopen_that_rebuilt_the_session_leads_a_warning_line(app, tmp_path):
    """C1c: the session record names a photo that is gone -- the reopen rebuilds from the project's own art and
    says so FIRST, in words, on a warn line."""
    _toml, side, photo = _built_project(tmp_path)
    photo.unlink()
    doc = _doc()
    doc.load_trace(side)
    assert _said_as(doc.status, "warn").startswith(
        "The source photo room.png is missing — reopened from the project's own art (art/base.png)."), \
        doc.status.text()


def test_a_reopened_png_that_cannot_be_read_is_a_warning_in_words(app, tmp_path):
    """C1c: a reopened cut-out whose PNG is junk -- the rest of the session loads, and the status leads with which
    one, in words, on a warn line."""
    _toml, side, _photo_ = _built_project(tmp_path)
    junk = tmp_path / "gone.png"
    junk.write_bytes(b"not a png")
    doc = _doc()
    doc.load_trace(side)
    assert _said_as(doc.status, "warn").startswith("Could not read fg0's gone.png ("), doc.status.text()


# ===================================================================================== C1h: a lead is a sentence
def test_a_record_with_no_field_beside_it_leads_with_a_sentence(app, tmp_path):
    """C1h: a session record copied out alone (no field.toml beside it) reopens unstamped; its warning follows the
    stamp clause as the next sentence -- " · No field.toml is beside ...", never "no field.toml ..." where a glyph
    used to stand."""
    photo = _photo(tmp_path)
    folder = tmp_path / "copied"
    folder.mkdir()
    side = folder / "photo.trace.json"
    side.write_text(json.dumps({"image": str(photo), "upright": True, "pitch": 26, "session": "sessB",
                                "after": "sessA", "floor": [[130, 200], [254, 200], [364, 440], [20, 440]],
                                "name": "HALL", "id": "30791"}), encoding="utf-8")
    doc = _doc()
    doc.load_trace(side)
    assert doc._stamped is False, "calibration: the record is in step with nothing on disk"
    text = _said_as(doc.status, "warn")
    # unstamped, the stamp clause heads the line; the drift clause is the next sentence after the " · "
    assert text.startswith("Changed since the last Generate"), text
    assert " · No field.toml is beside photo.trace.json, so no field was built from it here" in text, text


def test_a_record_ahead_of_its_field_leads_with_a_sentence(app, tmp_path):
    """C1h: a record one Generate AHEAD of the field beside it (that job never finished) -- " · The field on disk was
    not built from ...", a sentence on a warn line."""
    from PIL import Image
    photo = tmp_path / "room.png"
    Image.new("RGB", (1536, 1792), (90, 80, 70)).save(photo)
    floor = [(130.0, 200.0), (254.0, 200.0), (364.0, 440.0), (20.0, 440.0)]
    man = IF.build_image_field(photo, floor, tmp_path / "proj", name="HALL3", field_id=30779, pitch=21,
                               session="sessA")                  # the field was built from session A...
    side = Path(man["toml"]).parent / "room.trace.json"
    side.write_text(json.dumps({"image": str(photo), "upright": True, "pitch": 21,
                                "floor": [list(p) for p in floor], "regions": [], "name": "HALL3",
                                "id": "30779", "session": "sessB", "after": "sessA"}),   # ...the record is B
                    encoding="utf-8")
    assert IF.generated_session(side.parent) == "sessA", "calibration: the walkmesh names session A"
    doc = _doc()
    doc.load_trace(side)
    assert doc._stamped is False, "calibration: the record is ahead of the field"
    text = _said_as(doc.status, "warn")
    assert text.startswith("Changed since the last Generate"), text
    assert (" · The field on disk was not built from room.trace.json — the Generate that wrote it did not "
            "finish") in text, text


def test_a_lead_after_a_reopen_sentence_starts_a_sentence_too(app, tmp_path):
    """C1h: the reopen's own lead ends in a full stop and the drift clauses follow it -- "(art/base.png). Pitch 52
    is outside ...", where the clause behind the lost glyph read "(art/base.png). pitch 52"."""
    toml, side, photo = _built_project(tmp_path)
    toml.write_text(toml.read_text(encoding="utf-8").replace("pitch = 21", "pitch = 52", 1), encoding="utf-8")
    assert "pitch = 52" in toml.read_text(encoding="utf-8"), "calibration: the project's camera pitch is 52"
    photo.unlink()
    doc = _doc()
    doc.load_trace(side)
    text = _said_as(doc.status, "warn")
    assert "(art/base.png). Pitch 52 is outside this slider (now 48)" in text, text


def _took(tmp_path, old, new_toml):
    toml = tmp_path / "X.field.toml"
    toml.write_text(new_toml, encoding="utf-8")
    return TraceDoc._what_it_took(old, toml)


_ZONE = [[0, 0], [1, 0], [1, 1], [0, 1]]
_SPAWN_MOVED = ({"player": {"spawn": [0, 100]}}, "[player]\nspawn = [0, 200]\n")
_HAND_ROW_GONE = ({"gateway": [{"name": "back_door", "to": 5, "zone": _ZONE}]}, "")
_KEY_DROPPED = ({"event": [{"name": "traced_zone0", "zone": _ZONE, "message": "hi", "give_item": [232, 1]}]},
                '[[event]]\nname = "traced_zone0"\nmessage = "hi"\nzone = [[0, 0], [1, 0], [1, 1], [0, 1]]\n')


@pytest.mark.parametrize("old, new, lead", [
    (*_SPAWN_MOVED, "The spawn point moved · "),
    (*_HAND_ROW_GONE, "Removed back_door · "),
    ({**_HAND_ROW_GONE[0], **_SPAWN_MOVED[0]}, _SPAWN_MOVED[1], "Removed back_door, the spawn point moved · "),
    (*_KEY_DROPPED, "traced_zone0 lost “Give item” · "),
], ids=["spawn", "removed", "removed-then-spawn", "row-name"])
def test_what_a_regenerate_took_leads_as_a_sentence_and_keeps_a_rows_name(tmp_path, old, new, lead):
    """C1h: what a regenerate took leads the status (E13). Its first clause starts the sentence when it begins with a
    word ("The spawn point moved", "Removed back_door"); the clauses after it stay mid-sentence; a clause that begins
    with a row's own name keeps the name's case -- the line is never upper-cased whole."""
    assert _took(tmp_path, old, new) == lead


# ===================================================================================== C1d: the Inspector's lines
def test_each_inspector_line_holding_a_problem_takes_its_own_mark(app, tmp_path):
    """C1d: the Inspector's summary lines are separate labels; one that holds a problem is a warn line with its own
    mark and "Warning" -- the floor's, the cut-outs', the zones' -- its clauses words joined by " · "; a line with
    nothing wrong wears none."""
    doc = _traced(tmp_path)
    for lab in (doc.ins_pitch, doc.ins_floor, doc.ins_fg, doc.ins_zones, doc.ins_stamp, doc.ins_next):
        _said_as(lab, "")
    _png_missing(doc, tmp_path)
    _door_untargeted(doc, tmp_path)
    _law_warned(doc, tmp_path)
    doc.canvas._commit_floor([(100, 100), (280, 100), (280, 430), (100, 430)])
    doc.pitch.setValue(6)
    _pump()
    assert _said_as(doc.ins_floor, "warn") == "Floor: 4 vertices · 2 above the horizon"
    assert _said_as(doc.ins_fg, "warn") == "Cut-outs: 1 · 1 PNG missing"
    zones = _said_as(doc.ins_zones, "warn")
    assert zones.startswith("Zones: 2 · 1 door without a target · "), zones
    _said_as(doc.ins_pitch, "")                          # the pitch line holds no problem


@pytest.mark.parametrize("record_error, state", [(False, "warn"), (True, "error")],
                         ids=["changed", "record-unsaved"])
def test_the_inspector_stamp_line_says_its_warning_with_the_mark(app, tmp_path, record_error, state):
    """C1d + C1g: the PROJECT section's stamp line says its problem in words, with the mark of its state: edits the
    project on disk does not have are a WARN line; the session record that did not save is an ERROR line ("Problem",
    the error mark) -- the state the status line gives the same fact, from the same judge. ONE FACT, ONE MARK: the
    stamp line used to be warn either way, beside an error status."""
    doc = _traced(tmp_path)
    doc._project = {"out": str(tmp_path / "proj"), "name": "HALL", "fid": "30779"}
    doc._record_error = "Could not write the session record" if record_error else ""
    doc._stamped = False
    doc._refresh()
    _pump()
    want = ("The last Generate could not save its session record." if record_error
            else "Changed since the last Generate.")
    assert _said_as(doc.ins_stamp, state) == want
    _said_as(doc.status, state)                          # the status line says it with the same mark
    assert doc.ins_stamp.accessibleDescription() == doc.status.accessibleDescription()


# ===================================================================================== C1e: the combo's items
def test_the_cut_out_combo_names_its_problems_in_words(app, tmp_path):
    """C1e: a combo item holds no state mark, so its problem is a WORD: a contact the camera cannot judge is an
    "invalid contact", a missing PNG "no PNG attached" -- never U+26A0."""
    doc = _traced(tmp_path)
    _png_missing(doc, tmp_path)
    assert doc.fg_box.itemText(0) == "fg0 · no PNG attached"
    doc._fg.append({"contact": (230.0, 60.0), "image": None})   # a reopened contact up the photo...
    doc.pitch.setValue(6)                                         # ...that this pitch puts above the horizon
    doc._refresh()
    assert doc.fg_box.itemText(1) == "fg1 · invalid contact · no PNG attached"
    assert not any(W in doc.fg_box.itemText(i) for i in range(doc.fg_box.count()))


# ===================================================================================== C1f: the mark, in pixels
@pytest.mark.parametrize("theme", ["dark", "light"])
def test_the_status_and_an_inspector_line_paint_the_mark_in_their_own_ink(app, tmp_path, theme):
    """C1f, the call-site proof: on the composed warning line (vertices above the horizon) the status PAINTS the
    alert mark in the room before its words, in the ink its words wear -- and so does the Inspector's floor line.
    The air between the mark and the words is clear (the mark is not the words' first letter). Colour is
    font-independent: offscreen holds."""
    doc = _traced(tmp_path, theme)
    _above_horizon(doc, tmp_path)
    doc._refresh()
    _pump(6)
    for host, lab in ((doc, doc.status), (doc._ins_host, doc.ins_floor)):
        _said_as(lab, "warn")
        ink = lab.palette().color(lab.foregroundRole()).name()
        img = _grab(host, lab)
        d = img.devicePixelRatio()
        px, room = icons.text_icon_px(lab.font()), widgets.mark_room(lab)
        lead = lab.contentsMargins().left() - room       # a margin the label had before the mark's room
        assert _ink_px(img, int((lead + px + 1) * d), int((lead + room - 1) * d), ink, tol=90) == 0, \
            f"ink in the mark's air on {lab.text()!r}: the words do not start right of the mark"
        assert _ink_px(img, int(lead * d), int((lead + px) * d), ink) >= 12, \
            f"no alert mark painted in the ink of {lab.text()!r} ({theme})"
