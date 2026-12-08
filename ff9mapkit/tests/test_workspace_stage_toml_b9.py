"""Fences for the stage_toml lane of GUI audit batch 9: the stage's zoom hint, and the TOML writer's dates.

* S1 -- the Behavior / Cutscene stage's idle zoom hint ('Ctrl+scroll zooms · Ctrl+0 fits') stood in its home
  corner whatever was under it: on a short stage at 150% it painted over marker dots (natively, gui_snap
  ``behavior:edit --theme nord --scale 150 --width 1280``: the patrol route's points and the watchman's post),
  and a name under it was moved off its own marker to make room. Batch 8 made the visible chips occupied
  ground for the NAMES; the hint now yields to the stage instead. The names are placed without it, and it
  takes the first corner (bottom-right, bottom-left, top-right, top-left) that covers no marker dot and no
  name and meets no other chip; with none clear it gives way. Each label pass starts it from home again, so
  it is re-judged on every draw, fit, zoom step, resize and text-size change. A drag's coordinates chip takes
  the hint's place only where the two would meet (it used to send a hint away that stood a whole stage above
  it). One code path, ``StageCanvas._decollide_labels``, spent by the Behavior stage and the Cutscene stage.
* S2 -- ``editor/model.py``'s ``_fmt_value`` raised TypeError on a TOML date, time or date-time, so a field.toml
  or battle.toml holding one could not be saved at all, and batch 8's read-back check never got to compare it.
  Each is written as its TOML literal now -- an offset date-time with its offset (``Z`` for UTC), a local
  date-time, a local date, a local time, the fraction of a second kept to the microsecond ``tomllib`` reads
  -- and the read-back check compares them as TOML does: the same form, fields and offset. Python's own
  ``==`` called ``10:00+02:00`` and ``08:00Z`` equal (one instant), so a writer that moved an offset would
  have passed. A value TOML cannot write (a time with an offset) is refused in words, the file kept.

THE GEOMETRY IS JUDGED BY ITS OWN ORACLE (``_ORACLE``): where every marker dot and name PAINTS (each item's own
device transform, never the pass's registries), where each corner puts the hint at its live size, and whether
the hint stands in the first corner clear of them. Offscreen widths are fiction, so the offscreen fences only
compare live widgets with each other; the real fonts are the two native children -- the shipped surfaces
through ``tools/gui_snap.py`` at 150%, and a census of layouts, rungs, split drags and dial steps.

The S2 fences are pure (no Qt): PySide6 is asked for by the fixtures that need it. Nothing here reads this
machine: every game lookup lands on an EMPTY tmp game folder with the fall-through closed (in the native
children too), prefs are the root conftest's pin, the bundled examples are copied before a save, and every
widget is parked by qt_drain (THE GC-CHILD LAW).
"""
from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")

from ff9mapkit.editor import model                                       # noqa: E402  (pure: no Qt)
from ff9mapkit.editor.model import FieldDoc                              # noqa: E402

_KIT = Path(__file__).resolve().parents[1]                              # ff9mapkit/ (the distribution dir)
_REPO = _KIT.parent
_TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(_TESTS))


@pytest.fixture(autouse=True)
def _no_real_install(tmp_path, monkeypatch):
    """Every game lookup lands on an EMPTY tmp game folder, never the developer's install: the folder is made
    first (find_game_path trusts a path only when it exists) and the fall-through is closed
    (tests/test_worldforest.py's _no_real_install); the deploy state a Workspace reads answers "no game"."""
    from ff9mapkit import config
    from ff9mapkit.editor import jobs
    game = tmp_path / "game"
    game.mkdir()
    monkeypatch.setenv("FF9_GAME_PATH", str(game))
    for var in ("FF9_MOD_FOLDER", "FF9_REPO"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, probe, lambda: [])
    scroll = tmp_path / "scroll_out"
    scroll.mkdir()
    monkeypatch.setattr(jobs, "detect_game_mod", lambda repo_root=None: None)
    monkeypatch.setattr(jobs, "detect_deploy_target", lambda repo_root=None: ("FF9CustomMap", None))
    monkeypatch.setattr(jobs, "scroll_out_dir", lambda repo_root: scroll)
    return game


def test_no_test_here_finds_the_real_install(_no_real_install):
    from ff9mapkit import config
    assert Path(config.find_game_path()) == _no_real_install


@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    """THE GC-CHILD LAW: every widget a test built is parked by qt_drain, never left to a GC pass (a no-op
    where no test here imported Qt)."""
    yield
    qt_drain()


# ====================================================================================== S2: dates and times
_UTC = dt.timezone.utc
_PLUS_0530 = dt.timezone(dt.timedelta(hours=5, minutes=30))
_MINUS_07 = dt.timezone(dt.timedelta(hours=-7))

# (TOML literal as the writer writes it, the value tomllib reads it as) -- the four forms, each with and without
# a fraction, and an offset date-time with Z, a positive and a negative offset
_FORMS = {
    "offset-z": ("1979-05-27T07:32:00Z", dt.datetime(1979, 5, 27, 7, 32, tzinfo=_UTC)),
    "offset-plus": ("1979-05-27T07:32:00.25+05:30", dt.datetime(1979, 5, 27, 7, 32, 0, 250000, tzinfo=_PLUS_0530)),
    "offset-minus": ("1979-05-27T00:32:00.999999-07:00",
                     dt.datetime(1979, 5, 27, 0, 32, 0, 999999, tzinfo=_MINUS_07)),
    "local-datetime": ("1979-05-27T07:32:00.000001", dt.datetime(1979, 5, 27, 7, 32, 0, 1)),
    "local-date": ("1979-05-27", dt.date(1979, 5, 27)),
    "local-date-year-99": ("0099-01-02", dt.date(99, 1, 2)),
    "local-time": ("07:32:00", dt.time(7, 32)),
    "local-time-fraction": ("00:32:00.5", dt.time(0, 32, 0, 500000)),
}


def _same(a, b, path="") -> list:
    """Every place two parsed TOML trees differ AS TOML WRITES THEM: Python type for type (a date is not the
    datetime at its midnight, a bool not its int), and a date-time's offset as well as its instant."""
    if type(a) is not type(b):
        return [f"{path or 'the file'}: {type(b).__name__} instead of {type(a).__name__}"]
    if isinstance(a, dict):
        if a.keys() != b.keys():
            return [f"{path}: keys {sorted(b)} instead of {sorted(a)}"]
        return [d for k in a for d in _same(a[k], b[k], f"{path}.{k}" if path else k)]
    if isinstance(a, list):
        if len(a) != len(b):
            return [f"{path}: {len(b)} entries instead of {len(a)}"]
        return [d for i, (x, y) in enumerate(zip(a, b)) for d in _same(x, y, f"{path}[{i}]")]
    if isinstance(a, (dt.datetime, dt.time)) and (a.utcoffset() != b.utcoffset()
                                                  or a.replace(tzinfo=None) != b.replace(tzinfo=None)):
        return [f"{path}: {b.isoformat()} instead of {a.isoformat()}"]
    return [] if a == b else [f"{path}: {b!r} instead of {a!r}"]


def test_the_forms_are_what_tomllib_reads():
    """Calibration: each literal here parses to the value it is paired with, exactly (else the fences below
    compare the writer with a wrong key)."""
    for name, (lit, value) in _FORMS.items():
        assert _same(value, tomllib.loads(f"v = {lit}")["v"]) == [], name


@pytest.mark.parametrize("name", list(_FORMS))
def test_each_date_and_time_form_is_written_as_its_literal(name):
    lit, value = _FORMS[name]
    assert model._fmt_value(value) == lit
    back = tomllib.loads(model.verified_dumps({"v": value}))["v"]
    assert _same(value, back) == [], f"{name} did not read back as itself"


def test_utc_written_with_an_offset_reads_back_as_utc():
    """``+00:00`` and ``-00:00`` read back as UTC, the value ``Z`` writes."""
    for lit in ("1979-05-27T07:32:00+00:00", "1979-05-27T07:32:00-00:00"):
        v = tomllib.loads(f"v = {lit}")["v"]
        assert model._fmt_value(v) == "1979-05-27T07:32:00Z"


def test_a_fraction_past_the_microsecond_is_the_value_tomllib_read():
    """tomllib keeps six digits of a fraction (it reads ``.123456789`` as 123456 microseconds): the writer
    writes what it read, every digit of it, and it reads back equal."""
    v = tomllib.loads("v = 1979-05-27T07:32:00.123456789+05:30")["v"]
    assert model._fmt_value(v) == "1979-05-27T07:32:00.123456+05:30"
    assert _same(v, tomllib.loads(model.verified_dumps({"v": v}))["v"]) == []


_FIELD_WITH_DATES = """[field]
id = 30999
name = "X"
area = 11
made = {made}

[camera]
borrow = "c.bgx"

[[npc]]
name = "Mira"
pos = [0, 0]
seen = [{made}, {made}]
frame = {{at = {made}}}

[npc.note]
at = {made}
"""


@pytest.mark.parametrize("name", list(_FORMS))
def test_a_field_toml_holding_a_date_saves_and_reads_back_as_it_was(name, tmp_path):
    """Load + save through FieldDoc (the Workspace's and the Tk editor's one writer): the file is written, in
    a key, an array, an inline table and a sub-table alike, and reads back as exactly what was opened -- the form, the
    fields and the offset. Before, the save raised TypeError and wrote nothing."""
    lit, value = _FORMS[name]
    p = tmp_path / "X.field.toml"
    p.write_text(_FIELD_WITH_DATES.format(made=lit), encoding="utf-8", newline="\n")
    opened = tomllib.loads(p.read_text(encoding="utf-8"))
    assert _same(value, opened["field"]["made"]) == [], "calibration: the file holds the form under test"
    doc = FieldDoc.load(p)
    doc.data["field"]["area"] = 12                     # an edit, so the save is a real rewrite
    assert doc.save() is None                          # no comments in the file: no .bak
    out = p.read_text(encoding="utf-8")
    back = tomllib.loads(out)
    opened["field"]["area"] = 12
    assert _same(opened, back) == []
    assert f"made = {lit}\n" in out and f"seen = [{lit}, {lit}]" in out and f"frame = {{at = {lit}}}" in out
    assert f"[npc.note]\nat = {lit}\n" in out


@pytest.mark.parametrize("name", list(_FORMS))
def test_a_battle_toml_holding_a_date_saves_and_reads_back_as_it_was(name, app, tmp_path):
    """The Battle tab's own save (its battle.toml schema: [scene] as real sections), through BattleDoc's load
    and Save -- the same writer and the same read-back check."""
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.battledoc import BattleDoc
    lit, value = _FORMS[name]
    p = tmp_path / "battle.toml"
    p.write_text(f'[battlemap]\nbbg = "BBG_B013"\nmade = {lit}\n\n[scene]\nstamps = [{lit}]\n\n'
                 f"[[scene.enemy]]\nslot = 0\nseen = {lit}\n", encoding="utf-8", newline="\n")
    opened = tomllib.loads(p.read_text(encoding="utf-8"))
    said = []
    doc = BattleDoc(pick_palette("dark"), problems=lambda v, rows: said.append((v, rows)))
    assert doc.load(str(p))
    doc._add_enemy()                                   # an edit, so the save is a real rewrite
    assert doc.save() is True, f"the save failed: {doc.last_error!r}"
    back = tomllib.loads(p.read_text(encoding="utf-8"))
    assert len(back["scene"]["enemy"]) == 2
    back["scene"]["enemy"].pop()
    assert _same(opened, back) == []
    assert _same(value, back["battlemap"]["made"]) == [] and f"made = {lit}\n" in p.read_text(encoding="utf-8")


def test_the_write_check_compares_dates_as_toml_writes_them():
    """``_first_difference`` (the read-back check every writer spends) tells apart what Python's ``==`` does
    not: one instant at two offsets, a time with and without an offset. And a date is never its midnight."""
    plus2 = dt.timezone(dt.timedelta(hours=2))
    at10 = dt.datetime(2024, 1, 1, 10, tzinfo=plus2)
    at8z = dt.datetime(2024, 1, 1, 8, tzinfo=_UTC)
    assert at10 == at8z, "calibration: Python calls the same instant equal"
    assert model._first_difference({"t": at10}, {"t": at8z}) == \
        "'t' would read back as 2024-01-01T08:00:00+00:00 instead of 2024-01-01T10:00:00+02:00"
    assert model._first_difference({"t": dt.date(2024, 1, 1)}, {"t": dt.datetime(2024, 1, 1)}) == \
        "'t' would read back as 2024-01-01T00:00:00 instead of 2024-01-01"
    assert model._first_difference({"t": dt.datetime(2024, 1, 1)}, {"t": dt.date(2024, 1, 1)}) is not None
    assert model._first_difference({"t": dt.time(7, 32, tzinfo=plus2)}, {"t": dt.time(7, 32)}) is not None
    assert model._first_difference({"t": dt.datetime(2024, 1, 1, 7)}, {"t": at8z}) is not None
    assert model._first_difference({"t": dt.time(7, 32, 0, 1)}, {"t": dt.time(7, 32)}) is not None
    assert model._first_difference({"t": "07:32:00"}, {"t": dt.time(7, 32)}) is not None
    for _lit, value in _FORMS.values():                # each form equals itself, read back
        assert model._first_difference({"t": value}, {"t": value}) is None


@pytest.mark.parametrize("value, words", [
    (dt.time(7, 32, tzinfo=dt.timezone(dt.timedelta(hours=2))), "'t' would read back as 07:32:00 instead of "
                                                                 "07:32:00+02:00"),
    (dt.datetime(2024, 1, 1, tzinfo=dt.timezone(dt.timedelta(seconds=90))), "+00:01:30"),
], ids=["time-with-an-offset", "offset-with-seconds"])
def test_a_date_toml_cannot_write_is_refused_and_the_file_kept(value, words, tmp_path):
    """TOML has no offset time and no offset finer than a minute: such a value (only code can make one) is
    written as near as TOML goes, and the read-back check refuses the save in words, the file untouched."""
    p = tmp_path / "X.field.toml"
    p.write_text('[field]\nid = 30999\nname = "X"\narea = 11\n', encoding="utf-8", newline="\n")
    before = p.read_bytes()
    doc = FieldDoc.load(p)
    doc.data["t"] = value
    with pytest.raises(model.SaveRefused) as ei:
        doc.save()
    assert words in str(ei.value) and "X.field.toml was not saved" in str(ei.value), str(ei.value)
    assert p.read_bytes() == before


# ---------------------------------------------------------------- the files the build reads: bytes unchanged
_ROUND_TRIP = sorted([*(_KIT / "examples").rglob("*.toml"), *(_KIT / "tests").rglob("*.toml"),
                      *(_REPO / "examples").rglob("*.toml")])


def _temporals(d, path=""):
    if isinstance(d, dict):
        for k, v in d.items():
            yield from _temporals(v, f"{path}.{k}" if path else k)
    elif isinstance(d, list):
        for i, v in enumerate(d):
            yield from _temporals(v, f"{path}[{i}]")
    elif isinstance(d, (dt.date, dt.time)):
        yield path


def test_the_round_trip_covers_every_bundled_example_and_fixture():
    names = {p.relative_to(_REPO).as_posix() for p in _ROUND_TRIP}
    assert "ff9mapkit/examples/vivi-hut/hut_int.field.toml" in names
    assert "examples/stolen-ember/campaign.toml" in names, "the repo-root examples/ are in the walk"
    assert "ff9mapkit/tests/fixtures/household_rung4.field.toml" in names
    assert len(names) >= 23


@pytest.mark.parametrize("src", _ROUND_TRIP, ids=lambda p: p.relative_to(_REPO).as_posix())
def test_every_bundled_file_saves_to_the_bytes_it_did(src, tmp_path, monkeypatch):
    """Every file the build reads goes through load + save on a COPY (a bundled example is never written). None
    holds a date or time, so the date writers are never spent on them -- swapped here for ones that refuse,
    and the save still writes -- and the bytes it writes are every one of the plain writer's: the same text the
    writer produced before this lane (compared once, against the base's own model.py, for this lane's report).
    The battle.toml schema's writer is held to the same."""
    original = src.read_text(encoding="utf-8")
    data = tomllib.loads(original)
    assert list(_temporals(data)) == [], "this file holds a date: its bytes are this lane's to check"

    def _never(v):
        raise AssertionError(f"a date writer was spent on {v!r}")
    for name in ("_fmt_datetime", "_fmt_date", "_fmt_time"):
        monkeypatch.setattr(model, name, _never)       # the model module's own NAMES
    p = tmp_path / src.name
    p.write_text(original, encoding="utf-8", newline="\n")
    FieldDoc.load(p).save()
    assert p.read_text(encoding="utf-8") == model.dumps(data)
    assert tomllib.loads(model.verified_dumps(data, inline_table_keys=frozenset(),
                                              root_order=("battlemap", "scene"))) == data
    assert src.read_text(encoding="utf-8") == original, "the bundled file itself was touched"


# ================================================================================ S1: the stage's zoom hint
# The oracle, shared by the offscreen fences and the native children (exec'd here, pasted into the children):
# it reads where things PAINT from each item's own device transform, never from the pass's registries.
_ORACLE = r'''
def hint_verdict(c):
    """Where the zoom hint stands and what it covers, judged from the painted stage: every marker dot (an
    ellipse child of a screen-fixed anchor) with the house's breathing room (the stage's own _k(2)), every
    name (a text child of a label anchor) where it paints, and the chips the author can see (the compass, a
    drag's chip) with the 8 px the chips keep between them. The hint's four corners are placed at its live
    size: 10 px in from a side, 8 px from the top or the bottom."""
    from PySide6.QtCore import QRectF
    from PySide6.QtWidgets import QGraphicsEllipseItem, QGraphicsSimpleTextItem
    vw, vh = c.viewport().width(), c.viewport().height()
    vt = c.viewportTransform()
    gap = c._k(2)
    dots, names = [], []
    for it in c.scene().items():
        if it.data(2) is None:                     # not a child of a screen-fixed anchor (_child stamps slot 2)
            continue
        if isinstance(it, QGraphicsEllipseItem):
            r = it.rect().width() / 2
            p = it.deviceTransform(vt).map(it.rect().center())
            dots.append(QRectF(p.x() - r - gap, p.y() - r - gap, 2 * (r + gap), 2 * (r + gap)))
        elif isinstance(it, QGraphicsSimpleTextItem) and it.data(2) == "label":
            names.append((it.text(), it.deviceTransform(vt).mapRect(it.boundingRect())))
    chips = [QRectF(ch.geometry()).adjusted(-8, -8, 8, 8) for ch in (c._compass, c._coords) if not ch.isHidden()]
    h = c._hint
    w, hh = h.width(), h.height()
    spots = {"bottom-right": (vw - w - 10, vh - hh - 8), "bottom-left": (10, vh - hh - 8),
             "top-right": (vw - w - 10, 8), "top-left": (10, 8)}

    def under(rect, slack):
        """What ``rect`` grown by ``slack`` px meets (a hundredth of a pixel either way absorbs the float noise
        between two exact mappings, never a real overlap)."""
        rect = rect.adjusted(-slack, -slack, slack, slack)
        return ([f"a dot at ({d.center().x():.0f}, {d.center().y():.0f})" for d in dots if rect.intersects(d)]
                + [f"the name {n!r}" for n, r in names if rect.intersects(r)]
                + ["another chip" for ch in chips if rect.intersects(ch)])
    clear = [k for k, (x, y) in spots.items() if not under(QRectF(x, y, w, hh), 0.01)]
    home = QRectF(*spots["bottom-right"], w, hh)
    return {"shown": not h.isHidden(), "wanted": c._chip_wanted(h),
            "at": next((k for k, (x, y) in spots.items() if (x, y) == (h.x(), h.y())), None),
            "clear": clear, "covers": under(QRectF(h.geometry()), -0.01) if not h.isHidden() else [],
            "home_dots": sum(home.intersects(d) for d in dots),
            "home_names": [n for n, r in names if home.intersects(r)], "dots": len(dots), "names": len(names)}


def hint_faults(c):
    """What is wrong with where the hint stands, in words (empty: nothing), and the verdict."""
    v = hint_verdict(c)
    out = []
    order = ["bottom-right", "bottom-left", "top-right", "top-left"]
    if v["shown"]:
        if v["at"] is None:
            out.append("the hint stands off its four corners")
        elif v["covers"]:
            out.append(f"the hint stands {v['at']} and covers " + ", ".join(v["covers"]))
        elif v["clear"] and order.index(v["at"]) > order.index(v["clear"][0]):
            out.append(f"the hint stands {v['at']}, past the clear {v['clear'][0]}")
    elif v["wanted"] and v["clear"]:
        out.append(f"the hint gave way with {v['clear']} clear")
    return out, v


def names_alone(c):
    """Where the names stand, and where they stand when the stage wants no zoom hint at all: the same places
    when the hint moved no name. The stage is judged again as it was afterwards."""
    def places():
        return [(round(lab["item"].pos().x(), 2), round(lab["item"].pos().y(), 2)) for lab in c._labels]
    now = places()
    c._hint_wanted = lambda: False                 # an instance attribute over the Python method, put back
    try:
        c._decollide_labels()
        alone = places()
    finally:
        del c._hint_wanted
        c._decollide_labels()
    return now, alone
'''
exec(_ORACLE)                                                           # noqa: S102 -- our own source


def _host_stage(app, cls, scale, size, mode="mist"):
    """A stage inside a host that carries the app's sheet at the dial (the chips' font comes from it)."""
    from PySide6.QtWidgets import QVBoxLayout, QWidget
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace import style
    pal = pick_palette(mode)
    h = QWidget()
    h.setStyleSheet(style.qss(pal, scale=scale))
    lay = QVBoxLayout(h)
    lay.setContentsMargins(0, 0, 0, 0)
    c = cls(pal, scale=scale)
    lay.addWidget(c)
    h.resize(*size)
    h.show()
    app.processEvents()
    return h, c


def _behavior(app, raw, scale=100, size=(700, 300), edit=False):
    from ff9mapkit.workspace import behaviorscan as BS
    from ff9mapkit.workspace.behaviordoc import StageCanvas
    h, c = _host_stage(app, StageCanvas, scale, size)
    c.set_edit(edit)
    c.set_model(BS.stage_model(raw), BS.cast_model(raw)["units"][0]["name"], refit=True,
                handles=BS.stage_handles(raw) if edit else None)
    app.processEvents()
    c._fit()
    return h, c


def _cutscene(app, scale=100, size=(700, 400)):
    from ff9mapkit.workspace import cutscenescan
    from ff9mapkit.workspace.cutscenedoc import CutsceneStage
    from test_cutscenedoc import _raw as glen_raw
    h, c = _host_stage(app, CutsceneStage, scale, size)
    c.set_scene(cutscenescan.stage_model(glen_raw(), 0), refit=True)
    app.processEvents()
    c._fit()
    return h, c


def _demo():
    from test_behaviordoc import demo_raw
    return demo_raw()


def _world(c, viewport_pt):
    """The world point a viewport point shows (+z up-screen)."""
    from ff9mapkit.workspace.behaviordoc import _WORLD
    sp = c.mapToScene(viewport_pt)
    return sp.x() / _WORLD, -sp.y() / _WORLD


def _which_stage(app, which):
    return _behavior(app, _demo(), size=(700, 400)) if which == "behavior" else _cutscene(app)


@pytest.mark.parametrize("which", ["behavior", "cutscene"])
def test_a_dot_under_the_hints_corner_sends_it_to_the_next_clear_one(app, which):
    """A marker dot put under the hint's home corner: the next pass stands the hint in the first corner that
    covers no dot and no name. A dot in every corner: it gives way. Both stages -- the Cutscene stage rides
    the Behavior stage's pass. (Relations of the live widgets with each other; the real fonts are the native
    fences'.)"""
    from PySide6.QtCore import QPoint
    _h, c = _which_stage(app, which)
    faults, v = hint_faults(c)
    assert faults == [] and v["shown"] and v["at"] == "bottom-right", f"calibration: the hint starts home {v}"
    c._marker(*_world(c, c._hint.geometry().center()), c.pal["text"])
    c._decollide_labels()
    faults, v = hint_faults(c)
    assert v["home_dots"] >= 1, "calibration: the dot is under the home corner"
    assert faults == [], faults
    assert v["shown"] and v["at"] != "bottom-right", f"the hint stayed over the dot: {v}"
    for corner in ("bottom-left", "top-right", "top-left"):     # a dot in every corner
        x, y = c._hint_spot(corner)
        c._marker(*_world(c, QPoint(x + c._hint.width() // 2, y + c._hint.height() // 2)), c.pal["text"])
    c._decollide_labels()
    faults, v = hint_faults(c)
    assert faults == [] and not v["shown"] and v["clear"] == [], f"a dot in every corner: {v} {faults}"


@pytest.mark.parametrize("which", ["behavior", "cutscene"])
def test_the_hint_moves_no_name(app, which):
    """A name whose own place is under the hint's home corner keeps that place: the hint goes to a clear
    corner instead. Before, the name was moved off its marker to a tier clear of the hint."""
    from PySide6.QtCore import QPointF
    _h, c = _which_stage(app, which)
    g = c._hint.geometry()
    k = c._k(1)
    # the name's own place (_label's dx=8, dy=-16 at the dial) starts just inside the hint's left half
    anchor = QPointF(g.x() + 12 - 8 * k, g.y() + g.height() / 2 + 16 * k)
    c._label("a name under the hint", *_world(c, anchor.toPoint()))
    c._decollide_labels()                              # the pass places it, as every draw's pass does
    faults, v = hint_faults(c)
    now, alone = names_alone(c)
    own = (round(8 * k, 2), round(-16 * k, 2))
    assert alone[-1] == own, "calibration: with no hint at all the name stands in its own place"
    assert now == alone, "the hint moved a name"
    assert "a name under the hint" in v["home_names"], f"calibration: the name is under the home corner {v}"
    assert faults == [] and v["shown"] and v["at"] != "bottom-right", f"{faults} {v}"


def _three_corners():
    """Posts near three corners of a 4000x2000 field and one in the middle: after a fit, a post sits under
    the hint's home corner on a short stage, and the bottom-left stays free of dots."""
    pts = {"ne": (2000, 1000), "nw": (-2000, 1000), "se": (2000, -1000), "c": (0, 0)}
    npcs = [{"name": k, "pos": list(v)} for k, v in pts.items()]
    return {"player": {"spawn": [0, -200]}, "npc": npcs,
            "behavior": {"unit": [{"npc": n["name"], "hp": 1, "branch": [{"do": {"hold_post": True}}]}
                                  for n in npcs]}}


def test_a_resize_judges_the_hint_again(app):
    """The split dragged: the stage's corners move against the dots, so each resize re-judges the hint. Here a
    dot comes under the home corner as the stage narrows, the hint stands clear of it, and it comes home when
    the stage is roomy again -- the oracle holds after every step, and the hint moves no name."""
    h, c = _behavior(app, _three_corners(), scale=100, size=(711, 236))
    seen = []
    for size in ((611, 196), (711, 236), (831, 316), (611, 196), (711, 236)):
        h.resize(*size)
        app.processEvents()
        faults, v = hint_faults(c)
        assert faults == [], f"at {size}: {faults}"
        now, alone = names_alone(c)
        assert now == alone, f"at {size} the hint moved a name"
        seen.append((size, v["at"] if v["shown"] else None, v["home_dots"]))
    assert any(d and at != "bottom-right" for _s, at, d in seen), f"calibration: a dot under home {seen}"
    assert seen[-1][1] == "bottom-right", f"the hint did not come home on a roomy stage: {seen}"


def test_a_text_size_change_judges_the_hint_again(app):
    """The dial: the hint (and every dot and name) changes size, so a dial change re-judges where it stands --
    at each rung it covers nothing and stands in the first clear corner, and the hint moves no name."""
    h, c = _behavior(app, _three_corners(), scale=150, size=(711, 236))
    h.resize(611, 196)
    app.processEvents()
    seen = []
    for scale in (150, 100, 125, 150):
        c.set_scale(scale)
        app.processEvents()
        faults, v = hint_faults(c)
        assert faults == [], f"at {scale}%: {faults}"
        now, alone = names_alone(c)
        assert now == alone, f"at {scale}% the hint moved a name"
        seen.append(v["at"] if v["shown"] else None)
    assert len(set(seen)) > 1, f"calibration: no dial step here changed where the hint stands {seen}"


def test_a_drag_chip_takes_the_hints_place_only_where_they_meet(app):
    """The coordinates chip rides the bottom-left while a handle is dragged. A hint that stands at the top
    keeps standing however wide the chip runs (it went away before: the test was 'the chip's right edge
    passes the hint's left edge', whichever row the hint was on); a hint the chip would meet gives way, and
    is judged again at the drop."""
    long = "the_watchman_who_keeps_the_north_gate_all_night_long"
    raw = {"player": {"spawn": [0, -400]}, "npc": [{"name": long, "pos": [0, 200]}],
           "behavior": {"unit": [{"npc": long, "hp": 1, "branch": [{"do": {"hold_post": True}}]}]}}
    _h, c = _behavior(app, raw, scale=100, size=(700, 400), edit=True)
    grab = next(i for i, row in enumerate(c._move_items) if row["handle"]["id"] == ("pos", long))
    c._set_hint_corner("top-right")
    c._hint.show()
    assert c._begin_drag(("handle", grab))
    coords, hint = c._coords.geometry(), c._hint.geometry()
    assert coords.right() + 8 > hint.left(), "calibration: the chip runs past the hint's left edge"
    assert not coords.adjusted(-8, -8, 8, 8).intersects(hint), "calibration: on another row"
    assert c._hint.isVisible() and not c._hint_yielded, "the hint gave way to a chip it does not meet"
    c._end_drag()
    c._set_hint_corner("bottom-left")
    c._hint.show()
    assert c._begin_drag(("handle", grab))
    assert not c._hint.isVisible() and c._hint_yielded, "the hint stayed under the drag's chip"
    c._end_drag()
    faults, v = hint_faults(c)
    assert faults == [] and not c._hint_yielded, f"the drop did not judge the hint again: {faults} {v}"


def test_the_hint_never_keeps_a_corner_an_earlier_stage_chose(app):
    """Each pass judges the corners in their order, whatever the hint stood in before: a hint an earlier stage
    sent to the top-left (or away), redrawn with its home clear, stands home again -- never stuck in a corner a
    narrower stage, another field or a dot that has since moved chose for it."""
    _h, c = _behavior(app, _demo(), size=(700, 400))
    faults, v = hint_faults(c)
    assert faults == [] and v["at"] == "bottom-right", f"calibration: home is clear here {v}"
    for hidden in (False, True):
        c._set_hint_corner("top-left")                 # where an earlier stage put it
        c._hint.setHidden(hidden)
        c._draw()
        faults, v = hint_faults(c)
        assert faults == [] and v["shown"] and v["at"] == "bottom-right", f"kept an old corner: {v}"


# ---------------------------------------------------------------------------------------- the native fences
def _native(code, *args, timeout=600):
    """Run ``code`` in a child on the NATIVE platform (offscreen stubs the font DB), cwd the kit, TEMP inside
    the test's tmp folder. Skips where no native Qt platform comes up."""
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
'''

# The shipped surfaces, built by tools/gui_snap.py itself (its pinned prefs, its demo fields, its window), each
# measured where gui_snap would grab it -- its _grab is swapped in the CHILD for the measurement (nothing is
# written).
_SNAP_CHILD = _CHILD_PINS + r'''
import importlib.util
from types import SimpleNamespace
spec = importlib.util.spec_from_file_location("gui_snap", str(Path(os.getcwd()).parent / "tools" / "gui_snap.py"))
gs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gs)                      # native or nothing: it refuses offscreen
print("QT-PLATFORM-UP", flush=True)
import ff9mapkit
''' + _ORACLE + r'''
seen = {}


def measure(ctx, name, w):
    if name not in ("behavior-edit", "behavior-stage", "cutscene-staged") or name in seen:
        return
    gs._settle()
    c = w.cutscene_doc.canvas if name.startswith("cutscene") else w.behavior_doc.canvas
    faults, v = hint_faults(c)
    now, alone = names_alone(c)
    seen[name] = {"faults": faults, "verdict": v, "moved_names": now != alone,
                  "stage": [c.viewport().width(), c.viewport().height()], "hint_px": c._hint.font().pixelSize()}


gs._grab = measure                               # the child's own module name: no PNG, no report
ctx = gs._Ctx(SimpleNamespace(theme="nord", scale=150, guided="guided", width=1280, height=850,
                              out=str(TMP / "snaps")))
gs.snap_behavior(ctx, "edit")
gs.snap_behavior(ctx, "stage")
gs.snap_cutscene(ctx, "staged")
print(json.dumps({"platform": gs.app.platformName(), "file": ff9mapkit.__file__, "seen": seen}))
'''


def test_the_shipped_stages_at_150_keep_the_hint_off_every_dot_and_name_natively(tmp_path):
    """Natively, through tools/gui_snap.py at 150% in a 1280px nord window -- the reported surface
    (behavior:edit: the branch editor open, the stage a short strip) and the two other stages (behavior:stage,
    edit mode; cutscene:staged): the hint covers no marker dot, no name and no chip, stands in the first clear
    corner or gives way only where none is clear, and moves no name. Before: behavior:edit painted the hint over
    the patrol route's points and the watchman's post."""
    out = _native(_SNAP_CHILD, tmp_path)
    seen = out["seen"]
    assert set(seen) == {"behavior-edit", "behavior-stage", "cutscene-staged"}, seen
    for name, m in seen.items():
        assert m["faults"] == [], f"{name}: {m['faults']} {m['verdict']}"
        assert not m["moved_names"], f"{name}: the hint moved a name"
        assert m["verdict"]["dots"] and m["verdict"]["names"], f"calibration: {name} drew its stage {m}"
    assert seen["behavior-edit"]["verdict"]["home_dots"] >= 1, \
        f"calibration: the reported state, a dot under the hint's home corner {seen['behavior-edit']}"


# A census with real fonts: five layouts, five rungs, four stage sizes, each stage dragged two ways and turned to
# another rung; the oracle after every step.
_CENSUS_CHILD = _CHILD_PINS + r'''
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
app = QApplication([])
print("QT-PLATFORM-UP", flush=True)
import ff9mapkit
from ff9mapkit.editor import theme
from ff9mapkit.workspace import behaviorscan as BS, style
from ff9mapkit.workspace.behaviordoc import StageCanvas
from ff9mapkit.workspace.shell import _apply_app_theme
from test_behaviordoc import demo_raw
''' + _ORACLE + r'''
pal = theme.pick_palette("mist")
_apply_app_theme(app, pal)


def posts(pts):
    npcs = [{"name": k, "pos": list(v)} for k, v in pts.items()]
    return {"player": {"spawn": [0, -200]}, "npc": npcs,
            "behavior": {"unit": [{"npc": n["name"], "hp": 1, "branch": [{"do": {"hold_post": True}}]}
                                  for n in npcs]}}


corners = {"ne": (2000, 1000), "nw": (-2000, 1000), "se": (2000, -1000), "sw": (-2000, -1000), "c": (0, 0)}
LAYOUTS = (("demo", demo_raw(), True),
           ("knot", posts({f"guard_{i}": (100 + 40 * i, 100 + 30 * (i % 3)) for i in range(8)}), True),
           ("edge", {"player": {"spawn": [0, 1500]}, "npc": [{"name": "sentry", "pos": [0, 3000]}],
                     "behavior": {"unit": [{"npc": "sentry", "hp": 1, "branch": [
                         {"do": {"patrol": [[0, 0], [0, 40], [40, 40]]}}]}]}}, False),
           ("corners", posts(corners), False),
           ("three", posts({k: v for k, v in corners.items() if k != "sw"}), True))
NEXT = {100: 150, 125: 100, 150: 100, 250: 150, 300: 125}
bad, tally, cases = [], {"home": 0, "moved": 0, "gone": 0, "home_dots": 0}, 0


def check(c, at):
    global cases
    cases += 1
    faults, v = hint_faults(c)
    bad.extend(f"{at}: {f}" for f in faults)
    now, alone = names_alone(c)
    if now != alone:
        bad.append(f"{at}: the hint moved a name")
    tally["home_dots"] += v["home_dots"] > 0
    if v["shown"]:
        tally["home" if v["at"] == "bottom-right" else "moved"] += 1
    elif v["wanted"]:
        tally["gone"] += 1


for name, raw, edit in LAYOUTS:
    for scale in (100, 125, 150, 250, 300):
        for w, h in ((711, 236), (629, 181), (700, 400), (900, 500)):
            app.setStyleSheet(style.qss(pal, "comfortable", scale))
            c = StageCanvas(pal, scale=scale)
            c.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
            c.resize(w, h)
            c.show()
            app.processEvents()
            c.set_edit(edit)
            c.set_model(BS.stage_model(raw), BS.cast_model(raw)["units"][0]["name"], refit=True,
                        handles=BS.stage_handles(raw) if edit else None)
            app.processEvents()
            c._fit()
            at = f"{name} {scale}% {w}x{h}"
            check(c, at)
            for nw, nh in ((w - 100, h - 40), (w + 120, h + 80)):     # the split dragged both ways
                c.resize(nw, nh)
                app.processEvents()
                check(c, f"{at} -> {nw}x{nh}")
            app.setStyleSheet(style.qss(pal, "comfortable", NEXT[scale]))
            c.set_scale(NEXT[scale])                                    # the dial turned
            app.processEvents()
            check(c, f"{at} -> {NEXT[scale]}%")
            c.hide()
            c.deleteLater()
            app.processEvents()
print(json.dumps({"platform": app.platformName(), "file": ff9mapkit.__file__, "bad": bad, "tally": tally,
                  "cases": cases}))
'''


def test_the_hint_covers_no_dot_or_name_across_layouts_rungs_drags_and_dial_steps_natively(tmp_path):
    """Real fonts: the demo field, an eight-post knot, a bottom-edge route, posts in all four corners and in
    three, at 100/125/150/250/300% in the default window's stages and roomier ones, each stage dragged
    narrower and wider and turned to another rung (400 judgements). After every step the hint covers no dot,
    no name and no chip, stands in the first clear corner (or gives way only where none is), and moves no
    name. The census is not vacuous: the hint stood home, stood elsewhere for a dot or a name, and gave way,
    and a dot lay under its home corner in some of them."""
    out = _native(_CENSUS_CHILD, tmp_path)
    assert out["cases"] == 400
    assert out["bad"] == [], "\n".join(out["bad"][:40])
    t = out["tally"]
    assert t["home"] and t["moved"] and t["gone"] and t["home_dots"], f"calibration: {t}"
