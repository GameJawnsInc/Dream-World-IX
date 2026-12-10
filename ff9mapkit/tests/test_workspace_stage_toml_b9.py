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
  The review round: the Cutscene stage's 'N movement targets unresolved' placard is ground for the hint too (a
  top corner it had moved to printed across it); the hint meeting no other chip is fenced offscreen as well as
  natively; and a pan (a wheel, the hand drag, a scroll bar) no longer carries the chips off their corners --
  they re-pin at once and the stage is judged again once the pan rests.
* S2 -- ``editor/model.py``'s ``_fmt_value`` raised TypeError on a TOML date, time or date-time, so a field.toml
  or battle.toml holding one could not be saved at all, and batch 8's read-back check never got to compare it.
  Each is written as its TOML literal now -- an offset date-time with its offset (``Z`` for UTC), a local
  date-time, a local date, a local time, the fraction of a second kept to the microsecond ``tomllib`` reads
  -- and the read-back check compares them as TOML does: the same form, fields and offset. Python's own
  ``==`` called ``10:00+02:00`` and ``08:00Z`` equal (one instant), so a writer that moved an offset would
  have passed. A value TOML cannot write (a time with an offset) is refused in words, the file kept. Every
  bundled example and fixture saves to the very bytes the writer wrote before this lane, held against a golden
  of the base writer's own output (``_BASE_WRITER``), so a writer change that moves a byte fails even where it
  reads back equal.

THE GEOMETRY IS JUDGED BY ITS OWN ORACLE (tests/_stage_hint_oracle.py, shared with the batch-7 label fence):
where every marker dot, name and placard PAINTS (each item's own device transform, never the pass's registries
or the stage's own predicate), where each corner puts the hint at its live size, and whether the hint stands in
the first corner clear of them. Offscreen widths are fiction, so the offscreen fences only compare live widgets
with each other; the real fonts are the two native children -- the shipped surfaces through
``tools/gui_snap.py`` at 150%, and a census of layouts, rungs, split drags, dial steps and pans.

The S2 fences are pure (no Qt): PySide6 is asked for by the fixtures that need it. Nothing here reads this
machine: every game lookup lands on an EMPTY tmp game folder with the fall-through closed (in the native
children too), prefs are the root conftest's pin, the bundled examples are copied before a save, and every
widget is parked by qt_drain (THE GC-CHILD LAW).
"""
from __future__ import annotations

import datetime as dt
import hashlib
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


# The BASE writer's bytes -- editor/model.py as it was before this lane (ad65ed84) -- captured once for every file
# the round trip walks: the sha256 (first 16 hex digits) of the source text as read, of dumps() under the
# field.toml schema (what FieldDoc.save writes), and of dumps() under the battle.toml schema. A file edited since
# no longer matches its source digest and drops out of the byte check (it is still held to reading back equal);
# the floor test says when too few are left -- then re-capture from a writer KNOWN to be unchanged, never from one
# under review.
_BASE_WRITER = {
    "examples/stolen-ember/campaign.toml": ("b0b164b32e7ca851", "9a9c5e61a29f01d4", "30f6b51dad031f9d"),
    "examples/stolen-ember/CHAPEL/CHAPEL.field.toml": ("2f7933b5f6c0c218", "a1644753165f80eb", "7b05832832a297ef"),
    "examples/stolen-ember/HEARTH/HEARTH.field.toml": ("b7486fd857dd0e69", "6caa4f0f600dbe14", "18629050c052589a"),
    "examples/stolen-ember/TRAIL/TRAIL.field.toml": ("1bfee293e6afe6ec", "947ae65e69f74671", "2fc399af1dac21db"),
    "ff9mapkit/examples/boletta/boletta.field.toml": ("928c945190a91986", "f9a5e64a0a747436", "9f065124b6dd7e3c"),
    "ff9mapkit/examples/capstone/capstone.field.toml": ("a5e5ee1905207243", "e9cfb5653e46b30c", "aff4430bc7764f5b"),
    "ff9mapkit/examples/continent-v1/continent_v1.toml": ("76d3a9b141a43916", "da53d6ad096738a3", "da53d6ad096738a3"),
    "ff9mapkit/examples/continent-v1/waystation.field.toml": ("06ccdd50e2cda6dd", "b4ff26fa8bed50ad",
                                                              "e89d06b3299bf592"),
    "ff9mapkit/examples/household/household.field.toml": ("6da84dd161a80e28", "630aff5c75fe6070", "339de78171b2b259"),
    "ff9mapkit/examples/items-equipment/items_equipment.field.toml": ("c88bffc1737c0853", "5648ce56d33d7c9e",
                                                                      "5648ce56d33d7c9e"),
    "ff9mapkit/examples/scroll-demo/scroll_demo.field.toml": ("ccfd51df94055d77", "7f00a8b0f767e988",
                                                              "063401b9e912a421"),
    "ff9mapkit/examples/SHOWCASE/showcase.field.toml": ("9e6c04fca3d956b4", "bcaa997145a2e567", "2167c5ca1ac8ec7e"),
    "ff9mapkit/examples/siege/siege.field.toml": ("679451be166d91ee", "0c8154a63099346a", "12e044de3c4d1c4b"),
    "ff9mapkit/examples/thirteenth-character/iviv.field.toml": ("06a1d7f3e9806bbf", "9eba94c8c47ad3ea",
                                                                "c02dd6167cb341d1"),
    "ff9mapkit/examples/toolkit-test/testroom.field.toml": ("327b090102bc2596", "ea2901c0e0c2d4f0", "ea2901c0e0c2d4f0"),
    "ff9mapkit/examples/vivi-hut/hut_int.field.toml": ("1cdf46ee5af678fa", "3bf1adbb9d4ab6ad", "af419cf94146edd3"),
    "ff9mapkit/examples/world_hub/hub.field.toml": ("0f07359afad7c9ba", "f84880a17dda0dbc", "f84880a17dda0dbc"),
    "ff9mapkit/examples/world_hub/hub_lobby.field.toml": ("f75b0b2b627ddf46", "34cfa23f277ee1ae", "34cfa23f277ee1ae"),
    "ff9mapkit/examples/world_hub/journey_one.field.toml": ("c511bca03c5d68e1", "44bb89304f971312", "44bb89304f971312"),
    "ff9mapkit/examples/world_hub/journey_two.field.toml": ("8b1b442a2c00e17e", "ea0467ee3a6daeef", "ea0467ee3a6daeef"),
    "ff9mapkit/examples/world_hub/journeys.toml": ("8a5cb4e71f6b7993", "4a0e9e5b27b4c013", "4a0e9e5b27b4c013"),
    "ff9mapkit/tests/fixtures/household_rung4.field.toml": ("7d5abb3c1f1aeb60", "5ec8dd194e0d2ae2", "4d90d21d0471b787"),
    "ff9mapkit/tests/fixtures/household_rung6.field.toml": ("dd782e9fd4dfa150", "4ea64bc1e1a42f22", "9b6d4f14712c4a93"),
}
_BATTLE_SCHEMA = {"inline_table_keys": frozenset(), "root_order": ("battlemap", "scene")}


def _sha16(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def test_the_base_writers_bytes_still_hold_most_bundled_files():
    """Calibration for the byte fence below: the golden names files the round trip walks today, and at least
    three in four of them are still the very files it was captured from (so the byte check is spent)."""
    walked = {p.relative_to(_REPO).as_posix() for p in _ROUND_TRIP}
    live = [rel for rel, (src, _f, _b) in _BASE_WRITER.items()
            if rel in walked and _sha16((_REPO / rel).read_text(encoding="utf-8")) == src]
    assert len(live) * 4 >= len(_BASE_WRITER) * 3, \
        f"only {len(live)} of {len(_BASE_WRITER)} bundled files are the ones the base writer's bytes came from"


@pytest.mark.parametrize("src", _ROUND_TRIP, ids=lambda p: p.relative_to(_REPO).as_posix())
def test_every_bundled_file_saves_to_the_bytes_the_base_writer_wrote(src, tmp_path):
    """Every file the build reads goes through load + save on a COPY (a bundled example is never written), and
    none holds a date or time. The save writes EXACTLY the bytes the writer wrote before this lane, and so does
    the battle.toml schema's writer: each is compared with the base writer's own output (_BASE_WRITER), so a
    writer change that moves any byte of a plain value -- an int written '+5', a float's repr, a key's quoting --
    fails here, even where it reads back equal. A file edited since the capture is held to reading back equal."""
    rel = src.relative_to(_REPO).as_posix()
    original = src.read_text(encoding="utf-8")
    data = tomllib.loads(original)
    assert list(_temporals(data)) == [], "this file holds a date: its bytes are this lane's to check"
    p = tmp_path / src.name
    p.write_text(original, encoding="utf-8", newline="\n")
    FieldDoc.load(p).save()
    saved = p.read_bytes().decode("utf-8")
    battle = model.verified_dumps(data, **_BATTLE_SCHEMA)
    assert tomllib.loads(saved) == data and tomllib.loads(battle) == data
    golden = _BASE_WRITER.get(rel)
    if golden is not None and golden[0] == _sha16(original):
        assert (_sha16(saved), _sha16(battle)) == golden[1:], f"{rel}: the writer's bytes moved"
    assert src.read_text(encoding="utf-8") == original, "the bundled file itself was touched"


# ================================================================================ S1: the stage's zoom hint
# The oracle (tests/_stage_hint_oracle.py), shared with the batch-7 label fence and the native children: it
# reads where things PAINT from each item's own device transform, never from the pass's registries.
from _stage_hint_oracle import (hint_faults, hint_verdict, names_alone,   # noqa: E402  (tests/ is on sys.path)
                                placard_faults, placard_texts)

_ORACLE = ("from _stage_hint_oracle import hint_faults, hint_verdict, names_alone, "   # the children's import
           "placard_faults\n")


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


def _block(c, *corners):
    """A marker dot under each of ``corners``' hint spots (the hint at its live size), then the stage's pass."""
    from PySide6.QtCore import QPoint
    for corner in corners:
        x, y = c._hint_spot(corner)
        c._marker(*_world(c, QPoint(x + c._hint.width() // 2, y + c._hint.height() // 2)), c.pal["text"])
    c._decollide_labels()


# two markers at the bottom, one movement leg from the top (a line, its target dot at the bottom: the top corners
# hold no dot and no name) and two movement targets the scan could not resolve -- the honesty placard. The
# review's own layout (a third marker at the top) is the native census's.
_PLACARD_MODEL = {"markers": [{"name": "sw", "x": -2000, "z": -1000}, {"name": "se", "x": 2000, "z": -1000}],
                  "obstacles": [], "solids": [], "player": None, "cast": [],
                  "legs": [{"step": 0, "kind": "walk", "points": [(0, 1000), (0, -1000)]}], "unresolved": 2}


@pytest.mark.parametrize("scale", [100, 125, 150])
def test_the_hint_keeps_off_the_cutscene_stages_unresolved_placard(app, scale):
    """The Cutscene stage's honesty placard ('2 movement targets unresolved -- not drawn ...') is screen-fixed
    text along the scene's top edge, half the stage long. With dots under both bottom corners the hint went to a
    top corner and printed across it (the review's native probe: 125% and 150% at 629x181, 150% at 711x236) --
    the placard was no ground for it, only dots and names were. It is now: a placard is there to be read, so
    the hint keeps off it as off a name, and here (the placard under both top corners) it gives way.
    Calibrated: with the placard hidden, the corner the hint would take is clear -- the placard is the one
    thing under it."""
    from PySide6.QtWidgets import QGraphicsSimpleTextItem
    from ff9mapkit.workspace.cutscenedoc import CutsceneStage
    _h, c = _host_stage(app, CutsceneStage, scale, (629, 181))
    c.set_scene(dict(_PLACARD_MODEL), refit=True)
    app.processEvents()
    c._fit()
    _block(c, "bottom-right", "bottom-left")
    placard = next(it for it in c.scene().items()
                   if isinstance(it, QGraphicsSimpleTextItem) and it.data(0) == "unresolved")
    placard.hide()
    free = hint_verdict(c)["clear"]
    placard.show()
    faults, v = hint_faults(c)
    assert v["placards"] and free and free[0] in v["placard_spots"], \
        f"calibration: the placard is the one thing under the corner the hint would take {free} {v}"
    assert faults == [], faults
    assert not v["shown"], f"the hint stands over the placard: {v}"


# a row of markers along the top of the scene, under the placard's line, and one at the bottom: K3's layout
_ROW_MODEL = {"markers": [{"name": f"m{i}", "x": -2000 + 800 * i, "z": 1000} for i in range(6)]
              + [{"name": "sw", "x": -2000, "z": -1000}],
              "obstacles": [], "solids": [], "player": None, "cast": [], "legs": [], "unresolved": 3,
              "undrawn": {"place": [0, 1, 2], "who": []}}


@pytest.mark.parametrize("size", [(629, 181), (480, 300)])
@pytest.mark.parametrize("scale", [100, 125, 150])
def test_no_name_paints_across_the_cutscene_placard_and_it_stays_on_the_stage(app, scale, size):
    """K3 (the merged batch's review): the honesty placard was ground for the zoom hint but not for the names, so
    a marker's name painted across it -- the sentence that says what is NOT drawn, crossed out by a name -- and
    on a narrow stage at 150% it ran past the stage's right edge. The names keep off it now, and its words wrap
    to the stage (the whole sentence in its tooltip). Judged from where everything PAINTS (the shared oracle:
    each item's own device transform, never the pass's registries). Calibrated on the same stage: with the
    placard taken off the names' ground and left one line long, as before, the oracle finds the faults."""
    from ff9mapkit.workspace.cutscenedoc import CutsceneStage
    _h, c = _host_stage(app, CutsceneStage, scale, size)
    c.set_scene(dict(_ROW_MODEL), refit=True)
    app.processEvents()
    c._fit()
    # the placard as the scene holds it (the shared oracle), and its whole words from what the MODEL says --
    # never from the stage's own registry: the sentence the stage owes for _ROW_MODEL's three dropped steps
    words = "Steps 0, 1 and 2 are not drawn: they go to a place this room does not have"
    found = [p["item"] for p in placard_texts(c) if p["item"].data(0) == "unresolved"]
    assert len(found) == 1, f"premise: one unresolved placard in the scene {[p['text'] for p in placard_texts(c)]}"
    t = found[0]
    faults, v = placard_faults(c)
    assert v["placards"] and v["names"] == 7, f"premise: the placard and the seven names are drawn {v}"
    assert faults == [], faults
    assert t.toolTip() == words and t.text().split() == words.split(), "the placard lost a word"
    c._placard_boxes = lambda: []              # calibration: as before -- no ground for the names, one line,
    c._fit_placard = lambda: None              # and not docked: no band above the drawing, the note at its
    c._docked = []                             # old scene point by the room's top-left
    c._fit()
    r = c._drawn_rect
    t.setPos(r.left() + 8, r.top() + 6)
    t.setText(words)
    c._decollide_labels()
    was, _v = placard_faults(c)
    assert was, f"calibration: as before, the {size} stage at {scale}% shows no fault"
    if size == (629, 181):                     # the short stage: the row's names stood on the placard's line
        assert any("paints across the placard" in f for f in was), f"calibration: no name met the placard {was}"
    del c._placard_boxes, c._fit_placard
    c._docked = [t]
    c._fit()
    assert placard_faults(c)[0] == [], "the stage did not come back clean"


def test_the_hint_meets_no_other_chip(app):
    """The hint never takes a corner another chip holds -- the edit compass's (top-left), a drag's coordinates
    chip's (bottom-left) -- with 8 px between them. Dots under its three other corners: it gives way rather than
    stand on the compass. Mid-drag (a Ctrl+wheel zoom step judges the stage then), dots under both right
    corners: it gives way rather than stand on the drag's chip or the compass. Live widgets compared with each
    other offscreen (the census measures it with real fonts)."""
    _h, c = _behavior(app, _demo(), size=(700, 400), edit=True)
    _block(c, "bottom-right", "bottom-left", "top-right")
    faults, v = hint_faults(c)
    assert c._compass.isVisible(), "calibration: the compass is up in edit mode"
    assert faults == [], faults
    grown = c._hint.geometry().adjusted(-8, -8, 8, 8)
    assert not (c._hint.isVisible() and grown.intersects(c._compass.geometry())), "the hint is on the compass"
    assert not v["shown"], f"only the compass's corner was left: {v}"

    _h, c = _behavior(app, _demo(), size=(700, 400), edit=True)
    c._set_hint_corner("top-right")                    # off the drag chip's row, so the drag does not send it away
    assert c._begin_drag(("handle", 0))
    assert c._coords.isVisible() and c._hint.isVisible() and not c._hint_yielded, "calibration: a live drag"
    _block(c, "bottom-right", "top-right")             # the pass a zoom step runs mid-drag
    faults, v = hint_faults(c)
    assert c._compass.isVisible() and c._coords.isVisible(), "calibration: both chips up"
    assert faults == [], faults
    grown = c._hint.geometry().adjusted(-8, -8, 8, 8)
    for ch in (c._compass, c._coords):
        assert not (c._hint.isVisible() and grown.intersects(ch.geometry())), f"the hint is on {ch.text()[:20]!r}"
    assert not v["shown"], f"only the chips' corners were left: {v}"
    c._end_drag()


def _names_under_chips(c):
    """Every name that paints under a chip the author can see (the compass, the zoom hint), in words."""
    from PySide6.QtCore import QRectF
    from PySide6.QtWidgets import QGraphicsSimpleTextItem
    vt = c.viewportTransform()
    chips = [ch for ch in (c._compass, c._hint) if not ch.isHidden()]
    return [f"{it.text()!r} under {ch.text()[:12]!r}" for it in c.scene().items()
            if isinstance(it, QGraphicsSimpleTextItem) and it.data(2) == "label"
            for ch in chips if it.deviceTransform(vt).mapRect(it.boundingRect()).intersects(QRectF(ch.geometry()))]


def _chips_off_their_corners(c):
    """The chips the author can see that stand off their corners right now, in words."""
    out = []
    if not c._compass.isHidden() and (c._compass.x(), c._compass.y()) != (10, 8):
        out.append(f"the compass stands at {(c._compass.x(), c._compass.y())}, off its corner")
    if not c._hint.isHidden() and (c._hint.x(), c._hint.y()) != c._hint_spot(c._hint_corner):
        out.append(f"the hint stands at {(c._hint.x(), c._hint.y())}, off its {c._hint_corner} corner")
    return out


def _settle_pan(app, c):
    """Let the pan rest until the stage's settle timer has judged it (the real timer, never called by hand)."""
    import time
    deadline = time.monotonic() + 3.0
    while c._pan_settle.isActive():
        assert time.monotonic() < deadline, "the pan's judgement never ran"
        time.sleep(0.01)
        app.processEvents()


def test_a_pan_keeps_the_chips_in_their_corners_and_judges_the_stage_again(app):
    """A pan -- here the scroll bars; a plain wheel, the hand drag and ensureVisible scroll the same way --
    scrolled the viewport's child widgets with the content (QWidget.scroll), so the hint left its corner and
    the compass slid off the stage (the review: zoom x3, one 40/25 px step, natively and offscreen alike). Over a
    sweep of pans the chips stand in their corners the moment each step lands, and once the pan rests the
    stage is judged again against what has panned under them: the hint covers nothing and stands in the first
    clear corner, and no name sits under a chip. The sweep is not vacuous: the hint changes corner as the dots
    pan past."""
    _h, c = _behavior(app, _demo(), size=(700, 400), edit=True)
    c.scale(3, 3)
    c._zoom *= 3
    c._decollide_labels()
    app.processEvents()
    hb, vb = c.horizontalScrollBar(), c.verticalScrollBar()
    assert hb.maximum() - hb.minimum() > 200 and vb.maximum() - vb.minimum() > 100, "calibration: it pans"
    seen, bad = set(), []
    for i in range(9):
        for j in range(5):
            hb.setValue(hb.minimum() + (hb.maximum() - hb.minimum()) * i // 8)
            vb.setValue(vb.minimum() + (vb.maximum() - vb.minimum()) * j // 4)
            at = f"pan ({hb.value()}, {vb.value()})"
            bad += [f"{at}, at once: {f}" for f in _chips_off_their_corners(c)]
            if not c._pan_settle.isActive():
                bad.append(f"{at}: the pan owes the stage no judgement")
            _settle_pan(app, c)
            faults, v = hint_faults(c)
            bad += [f"{at}: {f}" for f in faults] + [f"{at}: {u}" for u in _names_under_chips(c)]
            bad += [f"{at}: {f}" for f in _chips_off_their_corners(c)]
            seen.add(v["at"] if v["shown"] else None)
    assert bad == [], "\n".join(bad[:20])
    assert len(seen) > 1, f"calibration: the hint stood in one corner over the whole sweep {seen}"
    # a plain wheel notch, delivered as Qt delivers it (to the viewport): the same pan
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtWidgets import QApplication
    vb.setValue(vb.minimum())
    _settle_pan(app, c)
    centre = QPointF(c.viewport().rect().center())
    ev = QWheelEvent(centre, QPointF(c.viewport().mapToGlobal(centre.toPoint())), QPoint(0, 0), QPoint(0, -120),
                     Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(c.viewport(), ev)
    assert vb.value() > vb.minimum(), "calibration: the wheel panned the stage"
    assert _chips_off_their_corners(c) == [] and c._pan_settle.isActive(), "the wheel's pan carried the chips off"
    _settle_pan(app, c)
    assert hint_faults(c)[0] == [] and _names_under_chips(c) == []


def test_a_pass_pays_the_judgement_a_pan_owes(app):
    """A draw, fit or zoom step scrolls the view on its way (setSceneRect, centerOn, a new transform) and then
    runs the label pass itself: that pass settles the pan's judgement, so no second pass follows a beat later
    (a pass costs ~23 ms natively on a sixty-patrol field). A pan by itself still owes one."""
    _h, c = _behavior(app, _demo(), size=(700, 400), edit=True)
    for step in (c._fit, c._draw, lambda: (c.scale(2, 2), c._decollide_labels())):
        step()
        assert not c._pan_settle.isActive(), "a pass ran and still left the pan's judgement owed"
    hb, vb = c.horizontalScrollBar(), c.verticalScrollBar()
    bar = hb if hb.maximum() > hb.minimum() else vb
    was = bar.value()
    bar.setValue(was + (40 if was < bar.maximum() else -40))
    assert bar.value() != was and c._pan_settle.isActive(), "calibration: a pan owes a judgement"
    _settle_pan(app, c)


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


# A census with real fonts: six layouts (five Behavior stages, and the review's Cutscene stage with its unresolved
# placard), five rungs, four stage sizes, each stage dragged two ways, turned to another rung, then zoomed and
# panned; the oracle after every step. Every stage is destroyed through Qt's own deferred delete before the next
# is built (a running loop's DeferredDelete, which processEvents never delivers), and the child reports how many
# are still alive at the end.
_CENSUS_CHILD = _CHILD_PINS + r'''
import time
from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtWidgets import QApplication
app = QApplication([])
print("QT-PLATFORM-UP", flush=True)
import ff9mapkit
from ff9mapkit.editor import theme
from ff9mapkit.workspace import behaviorscan as BS, style
from ff9mapkit.workspace.behaviordoc import StageCanvas
from ff9mapkit.workspace.cutscenedoc import CutsceneStage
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
           ("three", posts({k: v for k, v in corners.items() if k != "sw"}), True),
           # the review's Cutscene stage: a marker at the top, two at the bottom corners, the honesty placard
           ("placard", {"markers": [{"name": "n", "x": 0, "z": 1000}, {"name": "sw", "x": -2000, "z": -1000},
                                    {"name": "se", "x": 2000, "z": -1000}],
                        "obstacles": [], "solids": [], "player": None, "cast": [], "legs": [], "unresolved": 2},
            None))
NEXT = {100: 150, 125: 100, 150: 100, 250: 150, 300: 125}
bad, tally, cases = [], {"home": 0, "moved": 0, "gone": 0, "home_dots": 0, "placard": 0, "panned": 0,
                        "placard_names": 0}, 0


def check(c, at, edges=True):
    global cases
    cases += 1
    faults, v = hint_faults(c)
    bad.extend(f"{at}: {f}" for f in faults)
    pf, pv = placard_faults(c, edges=edges)
    bad.extend(f"{at}: {f}" for f in pf)
    tally["placard_names"] += bool(pv["placards"] and pv["names"])
    now, alone = names_alone(c)
    if now != alone:
        bad.append(f"{at}: the hint moved a name")
    if not c._compass.isHidden() and (c._compass.x(), c._compass.y()) != (10, 8):
        bad.append(f"{at}: the compass stands at {(c._compass.x(), c._compass.y())}, off its corner")
    tally["home_dots"] += v["home_dots"] > 0
    tally["placard"] += bool(v["placard_spots"])
    if v["shown"]:
        tally["home" if v["at"] == "bottom-right" else "moved"] += 1
    elif v["wanted"]:
        tally["gone"] += 1


for name, raw, edit in LAYOUTS:
    for scale in (100, 125, 150, 250, 300):
        for w, h in ((711, 236), (629, 181), (700, 400), (900, 500)):
            app.setStyleSheet(style.qss(pal, "comfortable", scale))
            c = (StageCanvas if edit is not None else CutsceneStage)(pal, scale=scale)
            c.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
            c.resize(w, h)
            c.show()
            app.processEvents()
            if edit is None:                                            # the Cutscene stage's own model
                c.set_scene(raw, refit=True)
            else:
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
            c.scale(2, 2)                                               # a zoom step, then a pan
            c._zoom *= 2
            c._decollide_labels()
            app.processEvents()               # the scroll bars come up and the viewport takes its size FIRST: a
            hb, vb = c.horizontalScrollBar(), c.verticalScrollBar()     # resize re-pins, which hid the pan's fault
            was = (hb.value(), vb.value())
            hb.setValue(hb.value() + 40)
            vb.setValue(vb.value() + 25)
            app.processEvents()
            deadline = time.monotonic() + 3.0
            while c._pan_settle.isActive() and time.monotonic() < deadline:    # the pan rests: it is judged
                time.sleep(0.01)
                app.processEvents()
            tally["panned"] += (hb.value(), vb.value()) != was
            check(c, f"{at} -> {NEXT[scale]}% zoomed and panned", edges=False)   # the scene's corner may be off
            c.hide()
            c.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            app.processEvents()
alive = sum(isinstance(w, StageCanvas) for w in app.topLevelWidgets())
print(json.dumps({"platform": app.platformName(), "file": ff9mapkit.__file__, "bad": bad, "tally": tally,
                  "cases": cases, "alive": alive}))
'''


def test_the_hint_covers_no_dot_or_name_across_layouts_rungs_drags_and_dial_steps_natively(tmp_path):
    """Real fonts: the demo field, an eight-post knot, a bottom-edge route, posts in all four corners and in
    three, and the review's Cutscene stage with its unresolved placard, at 100/125/150/250/300% in the default
    window's stages and roomier ones, each stage dragged narrower and wider, turned to another rung, then
    zoomed and panned (600 judgements). After every step the hint covers no dot, no name, no placard and no
    chip, stands in the first clear corner (or gives way only where none is), and moves no name, and the
    compass stands in its corner; no name paints across the placard, and the placard paints inside the stage
    wherever the stage stands at its fit (GUI audit batch 9's K3: natively the 'n' marker's name sat on it, and
    at 125-150% it ran past the right edge of the short stages). The census is not vacuous: the hint stood home, stood elsewhere, and gave
    way; a dot lay under its home corner and the placard under one of its corners in some of them; the pans
    moved the stage. And it leaves no stage alive behind it (THE GC-CHILD LAW: none is left to the
    interpreter's shutdown)."""
    out = _native(_CENSUS_CHILD, tmp_path)
    assert out["cases"] == 600
    assert out["bad"] == [], "\n".join(out["bad"][:40])
    t = out["tally"]
    assert t["home"] and t["moved"] and t["gone"] and t["home_dots"] and t["placard"], f"calibration: {t}"
    assert t["placard_names"] >= 100, f"calibration: the placard layout was judged against its names {t}"
    assert t["panned"] >= 100, f"calibration: the pans moved too few stages {t}"
    assert out["alive"] == 0, f"{out['alive']} stages are still alive at the census's end"
