"""Fences for the toml_files lane of GUI audit batch 8: the field.toml writer and the project-file router.

* M1 -- the first form save stripped every comment in a field.toml, the ``ff9mapkit new`` scaffold's teaching
  comments included, and said nothing. A save over a file that holds comments now first keeps it beside itself
  as ``<name>.bak`` (never overwritten; a write that fails takes its copy back, so a retry does not pile up
  copies), and SAYS so: in the Workspace on every save path (a Problems row, the save bar beside the Save
  button, the status bar) and in the Tk editor's log. The scanner and the backup helper are the ONE copy batch 7
  wrote for battle.toml, moved to ``editor/model.py`` and spent by both writers.
* M2 -- ``model.dumps`` wrote keys bare, so ``"my note" = 1`` came back as invalid TOML and ``"a.b" = 2`` came
  back re-nested as ``a = {b = 2}``. Every key that is not a bare key is quoted now, and every writer checks its
  own text parses back to the data BEFORE it touches the file: a mismatch refuses the write, the file on disk
  untouched, and says which key (the field.toml save and the battle.toml save both).
* M3 -- a malformed sibling scene.toml stopped the logic file opening, under a parse error that did not name the
  scene file. The field opens without it, the Workspace (banner + Inspector card) and the Tk editor (log + title)
  name the scene file and its error, and a save never writes the scene side.
* M4 -- ``jobs.detect_kind`` swallowed every loader error, so a broken campaign or journey became "field" and its
  Check ran a FIELD check. It parses once, reads the kind off the top table, and returns ``('invalid', reason)``;
  the Build tab (Check, Build / Deploy, Revert) and the shell's drop-to-open report that reason instead.
* REVIEW ROUND -- the .bak note lasts until a report that stays: a report made inside a save (a failed reload)
  or a RUNNING line shows it but keeps it, so F9 / the Build tab's Check and Deploy say it in their own verdict
  and the deploy's Output records it; a save that writes nothing names no earlier .bak. Refresh (F5) and the
  field card re-read a scene file fixed or broken since the field opened, and the build's own error names the
  scene file. A campaign / journey that does not load still undoes its own deploy; the crumb never shows the
  word "invalid". Qt and Tk are asked for by the fixtures, so the pure fences run where the gui extra is absent.
* ROUND TRIP -- every bundled example and every tests fixture .toml, COPIED to tmp_path first, goes through
  load + save: tomllib reads the output as exactly the input's data, so the build reads the same values before
  and after this lane; and every key in them is bare, so their bytes are the ones the base wrote.

Offscreen, behaviour and data only -- no width or font claim. Every file lives under tmp_path (the bundled
examples are copied, never written); the prefs store is the root conftest's pin; every game lookup lands on an
EMPTY tmp game folder with the fall-through closed; the Tk editor's ``messagebox`` and ``subprocess`` NAMES are
swapped for recorders (never the shared modules), and a Tk test skips cleanly where Tk cannot open a root.
"""
from __future__ import annotations

import os
import sys
import tomllib
import types
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")

from ff9mapkit import pack                                               # noqa: E402
from ff9mapkit.editor import feedback as fb                              # noqa: E402  (pure: no Qt, no Tk)
from ff9mapkit.editor import jobs                                        # noqa: E402
from ff9mapkit.editor import model                                       # noqa: E402
from ff9mapkit.editor.model import FieldDoc                              # noqa: E402
from ff9mapkit.editor.theme import pick_palette                          # noqa: E402  (pure)

# PySide6 and Tk are asked for by the FIXTURES that need them (app / win, _tk), never at module level: a
# module-level importorskip skipped EVERY test here where PySide6 is missing -- the pure round trip and the
# M2 / M3 / M4 fences included -- and release CI installs the kit without the gui extra.

_KIT = Path(__file__).resolve().parents[1]                              # ff9mapkit/ (the distribution dir)
_ROUND_TRIP = sorted([*(_KIT / "examples").rglob("*.toml"), *(_KIT / "tests").rglob("*.toml")])
_TOML = '[field]\nid = 30999\nname = "X"\narea = 11\n\n[camera]\nborrow = "c.bgx"\n'
_COMMENTED = "# a teaching note\n" + _TOML.replace("area = 11", "area = 11   # must be >= 10")


@pytest.fixture(autouse=True)
def _no_real_install(tmp_path, monkeypatch):
    """Every game lookup lands on an EMPTY tmp game folder, never the developer's install: the folder is made
    first (find_game_path trusts a path only when it exists) and the fall-through is closed
    (tests/test_worldforest.py's _no_real_install). No deploy pin leaks in from the developer's shell."""
    from ff9mapkit import config
    game = tmp_path / "game"
    game.mkdir()
    monkeypatch.setenv("FF9_GAME_PATH", str(game))
    for var in ("FF9_MOD_FOLDER", "FF9_REPO"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, probe, lambda: [])
    # ...and the deploy state a Workspace reads while it builds: the mod-folder probe answers "no game", the
    # deploy target the stock folder, and the revert cache the Build tab scans is a tmp folder -- never the
    # MAIN repo's tools/scroll_out (test_workspace_console_b8's pin). A scratch checkout a fence builds under
    # tmp_path keeps its own tools/scroll_out, as the real accessor gives it.
    scroll = tmp_path / "scroll_out"
    scroll.mkdir()
    real_scroll = jobs.scroll_out_dir
    tmp = tmp_path.resolve()

    def _scroll(repo_root):
        if repo_root is not None and Path(repo_root).resolve().is_relative_to(tmp):
            return real_scroll(repo_root)
        return scroll
    monkeypatch.setattr(jobs, "detect_game_mod", lambda repo_root=None: None)
    monkeypatch.setattr(jobs, "detect_deploy_target", lambda repo_root=None: ("FF9CustomMap", None))
    monkeypatch.setattr(jobs, "scroll_out_dir", _scroll)
    return scroll


def _field(tmp_path, text=_TOML, name="X.field.toml"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8", newline="\n")
    return p


def _keys(d):
    """Every key in a parsed TOML tree, at every depth."""
    if isinstance(d, dict):
        for k, v in d.items():
            yield k
            yield from _keys(v)
    elif isinstance(d, list):
        for v in d:
            yield from _keys(v)


# ================================================================== ROUND TRIP: the build reads the same values
@pytest.mark.parametrize("src", _ROUND_TRIP, ids=lambda p: p.relative_to(_KIT).as_posix())
def test_every_bundled_and_fixture_toml_round_trips_through_load_and_save(src, tmp_path):
    original = src.read_text(encoding="utf-8")
    p = tmp_path / src.name                          # a COPY: a bundled example is never written
    p.write_text(original, encoding="utf-8", newline="\n")
    data = tomllib.loads(original)
    doc = FieldDoc.load(p)
    assert doc.scene_error is None
    kept = doc.save()
    out = p.read_text(encoding="utf-8")
    assert tomllib.loads(out) == data, "the saved file does not read back as the data it was opened with"
    assert tomllib.loads(model.dumps(data)) == data
    assert all(model._BARE_KEY_RE.fullmatch(k) for k in _keys(data)), \
        "a key here needs quoting, so its bytes moved -- check the build still reads it"
    if model.has_toml_comment(original):
        assert kept is not None and kept.read_text(encoding="utf-8") == original, \
            "the save dropped this file's comments with no copy kept"
    else:
        assert kept is None and not list(tmp_path.glob("*.bak*"))
    assert src.read_text(encoding="utf-8") == original, "the bundled file itself was touched"


def test_no_module_level_gui_import_can_skip_the_pure_fences():
    """A module-level ``importorskip("PySide6")`` (or a top-level PySide6 / tkinter import) skips or errors the
    WHOLE module where the gui extra is missing -- release CI installs the kit without it -- and with it the
    round trip and every pure fence above. Qt and Tk are asked for inside the fixtures that need them."""
    import ast
    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    for node in tree.body:                           # module level only: a fixture body may ask for them
        for sub in ast.walk(node) if not isinstance(node, (ast.FunctionDef, ast.ClassDef)) else ():
            if isinstance(sub, ast.Call) and getattr(sub.func, "attr", "") == "importorskip":
                raise AssertionError(f"module-level importorskip at line {sub.lineno}")
            if isinstance(sub, (ast.Import, ast.ImportFrom)):
                mods = [a.name for a in sub.names] + ([sub.module] if isinstance(sub, ast.ImportFrom) else [])
                assert not any(m and m.split(".")[0] in ("PySide6", "tkinter", "shiboken6") for m in mods), \
                    f"module-level GUI import at line {sub.lineno}"
                assert not any(m and m.startswith("ff9mapkit.workspace") for m in mods), \
                    f"module-level import of the Qt Workspace at line {sub.lineno}"


def test_the_round_trip_covers_the_examples_and_the_fixtures():
    """A fence over an empty parametrize passes on nothing: pin what it walks."""
    names = {p.relative_to(_KIT).as_posix() for p in _ROUND_TRIP}
    assert "examples/vivi-hut/hut_int.field.toml" in names
    assert "examples/world_hub/journeys.toml" in names
    assert "tests/fixtures/household_rung4.field.toml" in names
    assert len(names) >= 19


# ================================================================== M2: keys are quoted; a write is checked first
_ODD_KEYS = {
    "field": {"id": 30999, "name": "X", "area": 11, "my note": "kept"},
    "my note": 1,
    "a.b": 2,
    "": "empty key",
    "odd table": {"x y": 3, "deeper.still": {"q": 1}, "rows": [{"k k": 1}, {"k k": 2}]},
    "npc": [{"name": "A", "anims": {"idle a": 1, "walk": 2}}],
    "[[x]]": [{"a": 1}],
}


def test_dumps_quotes_every_key_that_is_not_bare():
    text = model.dumps(_ODD_KEYS)
    assert tomllib.loads(text) == _ODD_KEYS, text
    assert '"my note" = 1' in text and '"a.b" = 2' in text
    assert '["odd table"."deeper.still"]' in text and '[["odd table".rows]]' in text
    assert '[["[[x]]"]]' in text
    assert "\nid = 30999\n" in text, "a bare key stays bare (the bytes of every existing file are unchanged)"


def test_a_quoted_key_survives_a_form_save(tmp_path):
    p = _field(tmp_path, _TOML + '\n[extra]\n"my note" = 1\n"a.b" = 2\n')
    doc = FieldDoc.load(p)
    doc.data["field"]["area"] = 12
    doc.save()
    back = tomllib.loads(p.read_text(encoding="utf-8"))
    assert back["extra"] == {"my note": 1, "a.b": 2}, "Save re-nested or broke a quoted key"
    assert back["field"]["area"] == 12


def _bad_dumps(text):
    """A ``model.dumps`` stand-in whose text does not read back as its data (the model module's own NAME is
    swapped, never tomllib's)."""
    return lambda data, **kw: text


@pytest.mark.parametrize("bad, words", [
    ('[field]\nid = 30999\nname = "X"\narea = 99\n\n[camera]\nborrow = "c.bgx"\n', "'field.area'"),
    ("my note = 1\n", "not valid TOML"),
])
def test_a_save_that_would_not_read_back_is_refused_and_the_file_kept(tmp_path, monkeypatch, bad, words):
    p = _field(tmp_path, _COMMENTED)
    before = p.read_bytes()
    doc = FieldDoc.load(p)
    monkeypatch.setattr(model, "dumps", _bad_dumps(bad))
    with pytest.raises(model.SaveRefused) as ei:
        doc.save()
    msg = str(ei.value)
    assert "X.field.toml" in msg and words in msg and "unchanged" in msg, msg
    assert p.read_bytes() == before, "a refused save wrote the file anyway"
    assert not list(tmp_path.glob("*.bak*")), "a refused save left a backup behind"


def test_the_write_check_compares_as_the_build_reads():
    assert model.verified_dumps({"t": (1, 2), "nan": float("nan")}) is not None   # a tuple IS the list back
    assert model._first_difference({"a": 1}, {"a": True}) == "'a' would read back as True instead of 1"
    assert model._first_difference({"a": [1, 2]}, {"a": [1]}) == "'a' would hold 1 entries instead of 2"
    assert model._first_difference({"a": {"b": 1}}, {"a": {}}) == "'a.b' would be missing"


# ================================================================== M1: the commented original is kept, and said
def _spy_on_the_shared_helpers(monkeypatch):
    """Record every call of the shared backup helpers, calling through (the model module's own NAMES)."""
    calls = []
    real_keep, real_drop = model.keep_commented_original, model.drop_unneeded_copy

    def keep(path):
        calls.append(("keep", Path(path).name))
        return real_keep(path)

    def drop(kept, path):
        calls.append(("drop", Path(path).name))
        return real_drop(kept, path)
    monkeypatch.setattr(model, "keep_commented_original", keep)
    monkeypatch.setattr(model, "drop_unneeded_copy", drop)
    return calls


def test_the_field_save_spends_the_shared_backup_helper(tmp_path, monkeypatch):
    """The field.toml save calls the ONE helper (a behaviour check, not a source string)."""
    calls = _spy_on_the_shared_helpers(monkeypatch)
    p = _field(tmp_path, _COMMENTED)
    assert FieldDoc.load(p).save() == tmp_path / "X.field.toml.bak"
    assert calls == [("keep", "X.field.toml")]


def test_the_battle_save_spends_the_same_shared_helpers(app, tmp_path, monkeypatch):
    """Batch 7 wrote the scanner and the backup helper for battle.toml; they moved to editor/model.py and the
    Battle tab's save CALLS them there -- a save that stops calling them fails here, not only in batch 7's
    tests (the source-string check this replaces stayed green with the call commented out)."""
    from ff9mapkit.workspace import battledoc
    from ff9mapkit.workspace.battledoc import BattleDoc
    assert battledoc.has_toml_comment is model.has_toml_comment
    calls = _spy_on_the_shared_helpers(monkeypatch)
    p = tmp_path / "battle.toml"
    original = '# battle-import guidance\n[battlemap]\nbbg = "BBG_B013"\n\n[scene]\n\n[[scene.enemy]]\nslot = 0\n'
    p.write_text(original, encoding="utf-8")
    doc = BattleDoc(pick_palette("dark"), problems=lambda v, rows: None)
    assert doc.load(str(p))
    doc._add_enemy()
    assert doc.save() is True
    assert calls == [("keep", "battle.toml")], calls
    assert (tmp_path / "battle.toml.bak").read_text(encoding="utf-8") == original
    calls.clear()
    from ff9mapkit import fsutil

    def _full_disk(*_a, **_k):
        raise OSError("disk full")
    p.write_text(original, encoding="utf-8")         # commented again, then a write that fails
    assert doc.load(str(p))
    doc._add_enemy()
    monkeypatch.setattr(battledoc, "fsutil", types.SimpleNamespace(atomic_write_text=_full_disk,
                                                                   backup_copy=fsutil.backup_copy))
    assert doc.save() is False
    assert calls == [("keep", "battle.toml"), ("drop", "battle.toml")], calls


def test_the_first_save_of_the_new_scaffold_keeps_its_teaching_comments(tmp_path):
    proj = pack.new_project("ROOMX", tmp_path, field_id=30999, placeholder_art=False)
    p = proj / "roomx.field.toml"
    original = p.read_text(encoding="utf-8")
    assert model.has_toml_comment(original), "the scaffold no longer teaches in comments -- fence void"
    doc = FieldDoc.load(p)
    doc.data["field"]["title"] = "Edited"
    kept = doc.save()
    assert kept == proj / "roomx.field.toml.bak" and doc.last_backup == kept
    assert kept.read_text(encoding="utf-8") == original, "the .bak must be the file as it was"
    assert tomllib.loads(p.read_text(encoding="utf-8"))["field"]["title"] == "Edited"
    doc.data["field"]["title"] = "Again"             # the rewritten file has no comments: no second copy
    assert doc.save() is None and doc.last_backup is None
    assert sorted(x.name for x in proj.glob("*.bak*")) == ["roomx.field.toml.bak"]
    p.write_text("# a new note\n" + p.read_text(encoding="utf-8"), encoding="utf-8")   # a NEW commented version
    doc = FieldDoc.load(p)
    assert doc.save() == proj / "roomx.field.toml.bak.2", "a .bak is never overwritten"
    assert kept.read_text(encoding="utf-8") == original


def test_a_failed_write_takes_its_copy_back_so_retries_do_not_pile_up(tmp_path, monkeypatch):
    p = _field(tmp_path, _COMMENTED)
    doc = FieldDoc.load(p)
    doc.data["field"]["area"] = 12

    def _full_disk(*_a, **_k):
        raise OSError("disk full")
    # the model module's NAME for fsutil, never the shared module: backup_copy stays the real one
    from ff9mapkit import fsutil
    monkeypatch.setattr(model, "fsutil", types.SimpleNamespace(atomic_write_text=_full_disk,
                                                               backup_copy=fsutil.backup_copy))
    for _ in range(2):
        with pytest.raises(OSError):
            doc.save()
    assert not list(tmp_path.glob("*.bak*")), "a failed write left its copy behind"
    assert p.read_text(encoding="utf-8") == _COMMENTED
    monkeypatch.undo()
    assert doc.save() == tmp_path / "X.field.toml.bak"
    assert sorted(x.name for x in tmp_path.glob("*.bak*")) == ["X.field.toml.bak"]


# ================================================================== M3: a broken scene.toml
_BROKEN_SCENE = "[[npc]]\nname = Vivi\npos = [1, 2]\n"          # an unquoted string: an error AT line 2


def test_a_broken_scene_file_no_longer_stops_the_field_opening(tmp_path):
    p = _field(tmp_path)
    sp = tmp_path / "X.scene.toml"
    sp.write_text(_BROKEN_SCENE, encoding="utf-8")
    doc = FieldDoc.load(p)
    assert doc.data["field"]["name"] == "X" and doc.scene_data is None
    assert doc.scene_path == sp and doc.scene_error
    note = doc.scene_notice()
    assert "X.scene.toml" in note and doc.scene_error in note and "line" in note, note
    assert doc.merged() == doc.data
    before = sp.read_bytes()
    doc.data["field"]["area"] = 12
    doc.save()
    assert sp.read_bytes() == before, "a save wrote the scene side over the broken file"
    assert tomllib.loads(p.read_text(encoding="utf-8"))["field"]["area"] == 12


_GOOD_SCENE = '[[npc]]\nname = "Vivi"\npos = [1, 2]\n'


def _bump(path, text=None):
    """(Re)write ``path`` and move its mtime 5 s on, so a stat-signature check sees the change on any clock."""
    if text is not None:
        path.write_text(text, encoding="utf-8")
    st = path.stat()
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000_000))


def test_reload_scene_follows_the_file(tmp_path):
    p = _field(tmp_path)
    sp = tmp_path / "X.scene.toml"
    sp.write_text(_BROKEN_SCENE, encoding="utf-8")
    doc = FieldDoc.load(p)
    assert doc.scene_error and doc.reload_scene(only_if_moved=True) is False, "re-read a file that had not moved"
    _bump(sp, _GOOD_SCENE)                                   # fixed by hand / re-exported
    assert doc.reload_scene(only_if_moved=True) is True
    assert doc.scene_error is None and doc.scene_notice() == ""
    assert doc.scene_data == {"npc": [{"name": "Vivi", "pos": [1, 2]}]} and doc.scene_path == sp
    _bump(sp, _BROKEN_SCENE)                                 # broken AFTER the field opened
    doc.reload_scene()
    assert doc.scene_data is None and "X.scene.toml" in doc.scene_notice()
    sp.unlink()
    doc.reload_scene()
    assert doc.scene_path is None and doc.scene_error is None and doc.scene_data is None


def test_a_scene_file_that_reads_says_nothing(tmp_path):
    p = _field(tmp_path)
    (tmp_path / "X.scene.toml").write_text('[[npc]]\nname = "Vivi"\npos = [1, 2]\n', encoding="utf-8")
    doc = FieldDoc.load(p)
    assert doc.scene_data and doc.scene_error is None and doc.scene_notice() == ""


# ================================================================== M4: detect_kind says why, never "field"
_CAMPAIGN = ('[campaign]\nname = "C"\nmod_folder = "FF9CustomMap"\n\n'
             '[[field]]\nid = 30100\nname = "A"\nsource = 100\n{toml}\n')
_JOURNEYS = '[hub]\nid = 30500\nname = "Hub"\n\n[[journey]]\nid = "one"\nentry = 30100\n'


def _legacy_detect_kind(path):
    """``detect_kind`` as it stood at the batch-8 base -- every VALID file must still get the kind it gave."""
    from ff9mapkit.campaign import load_campaign
    from ff9mapkit.journey import load_journeys
    try:
        return "campaign", load_campaign(path)
    except Exception:                                # noqa: BLE001
        pass
    try:
        return "journey", load_journeys(path)
    except Exception:                                # noqa: BLE001
        pass
    try:
        with open(path, "rb") as fh:
            if "battlemap" in tomllib.load(fh):
                return "battle", None
    except Exception:                                # noqa: BLE001
        pass
    return "field", None


@pytest.mark.parametrize("src", _ROUND_TRIP, ids=lambda p: p.relative_to(_KIT).as_posix())
def test_every_valid_file_keeps_the_kind_it_had(src):
    assert jobs.detect_kind(src)[0] == _legacy_detect_kind(src)[0]


def test_valid_campaign_journey_and_battle_files_are_still_told_apart(tmp_path):
    c = tmp_path / "campaign.toml"
    c.write_text(_CAMPAIGN.format(toml='toml = "A/A.field.toml"'), encoding="utf-8")
    assert jobs.detect_kind(c)[0] == "campaign" and jobs.detect_kind(c)[1].name == "C"
    j = tmp_path / "journeys.toml"
    j.write_text(_JOURNEYS, encoding="utf-8")
    assert jobs.detect_kind(j)[0] == "journey"
    b = tmp_path / "battle.toml"
    b.write_text('[battlemap]\nbbg = "BBG_B013"\n', encoding="utf-8")
    assert jobs.detect_kind(b) == ("battle", None)
    assert jobs.detect_kind(_field(tmp_path)) == ("field", None)


@pytest.mark.parametrize("text, name, words", [
    (_CAMPAIGN.format(toml=""), "campaign.toml", "'toml'"),                     # a row missing its toml
    (_JOURNEYS.replace('id = "one"\n', ""), "journeys.toml", "'id'"),         # a journey missing its id
    ('[field]\nid = 1\nname = "X\n', "X.field.toml", "could not be read as TOML"),
    ('[[field]]\nid = 30100\nname = "A"\ntoml = "A.field.toml"\n', "campaign.toml", "no [campaign] table"),
])
def test_a_broken_project_file_is_invalid_with_its_reason(tmp_path, text, name, words):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    kind, reason = jobs.detect_kind(p)
    assert kind == "invalid", f"a broken {name} was routed as {kind!r}"
    assert name in reason and words in reason, reason


def test_a_missing_key_is_said_as_one():
    """A bare KeyError reads only ``'toml'`` -- the word 'toml' is in the file name too, so the fence above
    cannot tell the wording apart; this one can."""
    assert jobs._why(KeyError("toml")) == "a row is missing its required key 'toml'"


def test_a_campaign_row_missing_its_key_says_so_in_words(tmp_path):
    p = tmp_path / "campaign.toml"
    p.write_text(_CAMPAIGN.format(toml=""), encoding="utf-8")
    kind, reason = jobs.detect_kind(p)
    assert kind == "invalid" and "missing its required key 'toml'" in reason, reason


@pytest.mark.parametrize("text, claimed", [
    (_CAMPAIGN.format(toml=""), "campaign"),
    (_JOURNEYS.replace('id = "one"\n', ""), "journey"),
    ('[campaign]\nname = "C\n', None),
    ('[[field]]\nid = 30100\nname = "A"\ntoml = "A.field.toml"\n', None),
])
def test_an_invalid_file_carries_the_kind_it_claims(tmp_path, text, claimed):
    p = tmp_path / "project.toml"
    p.write_text(text, encoding="utf-8")
    kind, reason = jobs.detect_kind(p)
    assert kind == "invalid" and isinstance(reason, str) and reason.claimed == claimed


def test_the_build_names_a_broken_scene_file(tmp_path):
    """Check, Build / Deploy and the CLI load through build.FieldProject: the bare parse error named no file,
    so it read as an error in the field.toml. It names the scene file now, and is still the TOMLDecodeError
    (so a ValueError) every existing handler catches."""
    from ff9mapkit import build
    p = _field(tmp_path)
    (tmp_path / "X.scene.toml").write_text(_BROKEN_SCENE, encoding="utf-8")
    with pytest.raises(tomllib.TOMLDecodeError) as ei:
        build.FieldProject.load(p)
    msg = str(ei.value)
    assert msg.startswith("X.scene.toml could not be read: ") and "line 2" in msg, msg
    assert getattr(ei.value, "lineno", 2) == 2


# ------------------------------------------------------------------ Qt: the Workspace, the Build tab, the Battle tab
_M = "X"                                                                  # open_field keys a member by [field] name


@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6")                  # HERE, not at module level: the pure tests above run without it
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    """Widgets die HERE, not in a forced GC pass (THE GC-CHILD LAW's teardown half)."""
    yield
    qt_drain()


def _pump(app, n=6):
    for _ in range(n):
        app.processEvents()


@pytest.fixture
def win(app, monkeypatch):
    from PySide6.QtCore import QProcess
    from ff9mapkit.workspace import anim
    from ff9mapkit.workspace.shell import Workspace, _apply_app_theme
    anim.set_enabled(False)
    _apply_app_theme(app, pick_palette("dark"))
    w = Workspace(pick_palette("dark"))
    monkeypatch.setattr(w.world_doc, "shutdown", lambda: None)
    w.show()
    _pump(app)
    yield w
    p = getattr(w, "proc", None)
    if p is not None and p.state() != QProcess.ProcessState.NotRunning:
        p.kill()
        p.waitForFinished(3000)
    w._close_after_job = False
    w.close()


def _rows(win):
    return [win.problems.item(i).text() for i in range(win.problems.count())]


# ---- M1 in the Workspace
def test_save_all_says_where_the_comments_went(win, app, tmp_path):
    p = _field(tmp_path, _COMMENTED)
    assert win.open_field(p)
    win._docs[_M].data["field"]["area"] = 12
    win._touch(_M)
    assert win._save_all()
    bak = tmp_path / "X.field.toml.bak"
    assert bak.read_text(encoding="utf-8") == _COMMENTED
    assert any("X.field.toml.bak" in r and "comments" in r for r in _rows(win)), _rows(win)
    assert win.banner.property("state") == "warn", "a report with a warning row read as clean"
    assert "X.field.toml.bak" in win.statusBar().currentMessage()
    win._show_problems(fb.Verdict(fb.OK, "something else"), [])
    assert not any(".bak" in r for r in _rows(win)), "the note was said twice"


def test_the_form_save_says_it_beside_the_button(win, app, tmp_path):
    p = _field(tmp_path, _COMMENTED)
    assert win.open_field(p)
    win.tabs.setCurrentWidget(win.editor_page)
    win._goto_tree_section(_M, "field")
    win._select_object(_M, "field")
    _pump(app)
    assert win._save_ctx is not None and win._save_ctx.get("member") == _M, "the Field form did not mount"
    win._docs[_M].data["field"]["area"] = 12
    win._touch(_M)
    win._active_save()
    _pump(app)
    assert (tmp_path / "X.field.toml.bak").is_file()
    line = win._save_state.fullText()
    assert "X.field.toml.bak" in line and "comments" in line, line
    assert any("X.field.toml.bak" in r for r in _rows(win)), _rows(win)


def _mount_field_form(win, app):
    win.tabs.setCurrentWidget(win.editor_page)
    win._goto_tree_section(_M, "field")
    win._select_object(_M, "field")
    _pump(app)
    assert win._save_ctx is not None and win._save_ctx.get("member") == _M, "the Field form did not mount"


def test_save_all_with_the_form_mounted_says_it_on_the_save_bar(win, app, tmp_path):
    """Save All writes through _save_member, whose ``_save_said`` line is the ONLY thing that puts the note
    beside the Save button when the save was not the form's own Save."""
    p = _field(tmp_path, _COMMENTED)
    assert win.open_field(p)
    _mount_field_form(win, app)
    win._docs[_M].data["camera"]["borrow"] = "d.bgx"         # a section the mounted form does not own
    win._touch(_M)
    assert win._save_all()
    _pump(app)
    assert (tmp_path / "X.field.toml.bak").is_file()
    line = win._save_state.fullText()
    assert "X.field.toml.bak" in line and "comments" in line, line


def test_a_save_that_writes_nothing_names_no_bak(win, app, tmp_path):
    """Only the file's TIMESTAMP moved (an editor re-saved it unchanged): Save adopts the disk and writes
    nothing -- and must not name the .bak an EARLIER save kept (here, another field's) as this one's."""
    p = _field(tmp_path)                                     # no comments: this save keeps no copy
    assert win.open_field(p)
    _mount_field_form(win, app)
    win._last_kept = tmp_path / "OTHER.field.toml.bak"       # left by an earlier save of another field
    _bump(p)
    win._active_save()
    _pump(app)
    assert win._last_kept is None
    assert "OTHER.field.toml.bak" not in win._save_state.fullText(), win._save_state.fullText()
    assert not any(".bak" in r for r in _rows(win)), _rows(win)
    assert not list(tmp_path.glob("*.bak*"))


def _two_members(win, tmp_path):
    """X (commented, the loose field) and Y (a second member), both with unsaved edits."""
    p = _field(tmp_path, _COMMENTED)
    assert win.open_field(p)
    y = _field(tmp_path, _TOML.replace('name = "X"', 'name = "Y"'), name="Y.field.toml")
    win.member_paths["Y"] = y
    win._doc("Y")
    win._docs[_M].data["field"]["area"] = 12
    win._touch(_M)
    win._docs["Y"].data["field"]["area"] = 13
    win._touch("Y")
    assert win._dirty_members() == [_M, "Y"], "X must be written BEFORE Y for this fence to mean anything"
    return p, y


def test_a_report_made_inside_a_save_all_does_not_take_the_bak_note(win, app, tmp_path):
    """Save All writes X (comments -> X.field.toml.bak), then Y, whose file changed on disk to text that does
    not parse: the author picks Reload, the reload fails and REPORTS, mid-save. That report used to take X's
    note, and the Save All summary that replaced it said nothing about the .bak."""
    _p, y = _two_members(win, tmp_path)
    _bump(y, '[field]\nid = 1\nname = "Y\n')                # changed on disk, and broken
    win._ask_disk_conflict = lambda member: "reload"
    assert not win._save_all()
    assert (tmp_path / "X.field.toml.bak").is_file()
    rows = _rows(win)
    assert any("X.field.toml.bak" in r for r in rows), rows
    assert any(r.startswith("Y:") for r in rows), rows


def test_f9_keeps_the_bak_note_for_the_deploys_own_verdict(win, app, tmp_path):
    """F9 saves, then deploys: the Save All summary is replaced at once by the deploy's RUNNING line and then
    its verdict. The note rides the RUNNING report, is written into the deploy's Output, and is said in the
    verdict that stays -- once. (The Build tab's ``_run`` seam starts a harmless real job.)"""
    p = _field(tmp_path, _COMMENTED)
    assert win.open_field(p)
    win._docs[_M].data["field"]["area"] = 12
    win._touch(_M)
    bd = win.build_deploy
    assert Path(bd.path.text().strip().strip('"')) == p and bd.kind == "field"
    bd._confirm = bd._confirm_reversible = lambda *a, **k: True
    started = []

    def run(argv, **kw):
        started.append(argv)
        return win.run_job([sys.executable, "-c", "pass"], subject=kw["subject"], deploy=False,
                           on_finished=kw.get("on_finished"))
    bd._run = run
    win._deploy_now()
    assert started, "F9 did not reach the deploy"
    assert (tmp_path / "X.field.toml.bak").is_file()
    assert win.banner.property("state") == "running"
    assert any("X.field.toml.bak" in r for r in _rows(win)), "the RUNNING report dropped the note"
    assert "Note: " in win.output.toPlainText() and "X.field.toml.bak" in win.output.toPlainText(), \
        "the deploy's Output does not record where the comments went"
    assert win.proc.waitForFinished(20000)
    for _ in range(50):
        _pump(app)
        if win.banner.property("state") != "running":
            break
    assert win.banner.property("state") != "running", "the job's verdict never came"
    assert any("X.field.toml.bak" in r for r in _rows(win)), "the deploy's verdict dropped the note"
    win._show_problems(fb.Verdict(fb.OK, "something later"), [])
    assert not any(".bak" in r for r in _rows(win)), "the note was said again after the verdict"


def test_the_build_tabs_check_keeps_the_bak_note_in_its_verdict(win, app, tmp_path):
    """The Build tab's Check saves first; the Check verdict replaces the Save All summary in the same call."""
    p = _field(tmp_path, _COMMENTED)
    assert win.open_field(p)
    win._docs[_M].data["field"]["area"] = 12
    win._touch(_M)
    win.build_deploy.on_check()
    assert (tmp_path / "X.field.toml.bak").is_file()
    assert any("X.field.toml.bak" in r for r in _rows(win)), _rows(win)
    assert not win._kept_notes, "the verdict said it and kept it queued"


@pytest.mark.parametrize("entry", ["via_build_tab", "via_f9_key"])
def test_a_build_skipped_for_unsaved_changes_drains_the_note(win, app, tmp_path, monkeypatch, entry):
    """A save before a build that leaves something unsaved stops there: its summary is the report that stays,
    so the note it showed must not wait around for an unrelated later report."""
    _p, y = _two_members(win, tmp_path)
    monkeypatch.setattr(win, "_unsaved_in_target", lambda target: ["Y"])
    went = []
    win.build_deploy.on_go = lambda: went.append(1)
    if entry == "via_f9_key":
        win._deploy_now()
        assert not went, "F9 deployed over unsaved changes"
    else:
        assert win._save_before_build(str(y)) is False
    assert any("X.field.toml.bak" in r for r in _rows(win)), _rows(win)
    assert not win._kept_notes


def test_saving_before_a_switch_says_where_the_comments_went(win, app, tmp_path, monkeypatch):
    """The open-another-file question's Save wrote and went on with no report at all, so the note would have
    waited for some later, unrelated report. (The question is skipped offscreen: the env NAME is pinned to a
    real platform for this one call, and the question itself is the window's instance seam.)"""
    p = _field(tmp_path, _COMMENTED)
    assert win.open_field(p)
    win._docs[_M].data["field"]["area"] = 12
    win._touch(_M)
    win._ask_unsaved_fields = lambda dirty: "save"
    monkeypatch.setenv("QT_QPA_PLATFORM", "windows")
    assert win._maybe_prompt_unsaved()
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    assert (tmp_path / "X.field.toml.bak").is_file()
    assert any("X.field.toml.bak" in r for r in _rows(win)), _rows(win)


# ---- M2 in the Workspace and the Battle tab
def test_a_refused_field_save_is_said_and_the_file_kept(win, app, tmp_path, monkeypatch):
    p = _field(tmp_path)
    assert win.open_field(p)
    before = p.read_bytes()
    win._docs[_M].data["field"]["area"] = 12
    win._touch(_M)
    monkeypatch.setattr(model, "dumps", _bad_dumps("my note = 1\n"))
    assert not win._save_all()
    assert p.read_bytes() == before
    assert any("not valid TOML" in r and "unchanged" in r for r in _rows(win)), _rows(win)
    assert _M in win._dirty_members(), "a refused save marked the field clean"


def test_the_battle_save_checks_its_text_too(app, tmp_path, monkeypatch):
    from ff9mapkit.workspace.battledoc import BattleDoc
    p = tmp_path / "battle.toml"
    p.write_text('[battlemap]\nbbg = "BBG_B013"\n\n[scene]\n\n[[scene.enemy]]\nslot = 0\n', encoding="utf-8")
    before = p.read_bytes()
    posts = []
    doc = BattleDoc(pick_palette("dark"), problems=lambda v, rows: posts.append((v, rows)))
    assert doc.load(str(p))
    doc._add_enemy()
    monkeypatch.setattr(model, "dumps", _bad_dumps('[battlemap]\nbbg = "BBG_B013"\n'))
    assert doc.save() is False
    assert p.read_bytes() == before, "a battle save that would not read back was written"
    assert "unchanged" in doc.last_error and "battle.toml" in doc.last_error, doc.last_error


# ---- M3 in the Workspace
def test_the_workspace_opens_a_field_whose_scene_file_is_broken_and_names_it(win, app, tmp_path):
    p = _field(tmp_path)
    sp = tmp_path / "X.scene.toml"
    sp.write_text(_BROKEN_SCENE, encoding="utf-8")
    before = sp.read_bytes()
    assert win.open_field(p), "a broken scene.toml stopped the field opening"
    assert "X.scene.toml" in win.banner.text(), win.banner.text()
    assert win.banner.property("state") == "warn"
    assert any("X.scene.toml" in r and "line" in r for r in _rows(win)), _rows(win)
    card = " ".join(" ".join(lines) for _h, lines in win._inspect_field(_M))
    assert "X.scene.toml could not be read" in card, "the field's card forgot the broken scene file"
    win._docs[_M].data["field"]["area"] = 12
    win._touch(_M)
    assert win._save_all()
    assert sp.read_bytes() == before, "a save wrote over the broken scene file"


def test_a_scene_notice_mid_save_leaves_the_comment_notes_to_the_save_report(win, app, tmp_path):
    """A member can load (or reload) INSIDE a save run; its scene notice must not swallow the comment notes
    the run collected, or the Save All summary that replaces it would say nothing about the .bak."""
    p = _field(tmp_path, name="Y.field.toml")
    (tmp_path / "Y.scene.toml").write_text(_BROKEN_SCENE, encoding="utf-8")
    win._kept_notes = ["Save does not keep comments, so A.field.toml ... is kept beside it as A.field.toml.bak."]
    win._say_scene_error("Y", FieldDoc.load(p))
    assert "Y.scene.toml" in win.banner.text()
    assert not any("A.field.toml.bak" in r for r in _rows(win)), "the scene notice took the save's note"
    win._show_problems(fb.Verdict(fb.OK, "Saved 1 field(s)"), [])
    assert any("A.field.toml.bak" in r for r in _rows(win)), "the save's own report lost its note"


def test_a_campaign_member_with_a_broken_scene_file_says_so_as_it_loads(win, app, tmp_path):
    p = _field(tmp_path, name="Y.field.toml")
    (tmp_path / "Y.scene.toml").write_text(_BROKEN_SCENE, encoding="utf-8")
    win.member_paths["Y"] = p
    win._doc("Y")
    assert "Y.scene.toml" in win.banner.text(), win.banner.text()


def _card(win):
    return " ".join(" ".join(lines) for _h, lines in win._inspect_field(_M))


def test_refresh_reads_a_scene_file_fixed_since_the_field_opened(win, app, tmp_path):
    """F5 re-reads the scene file into the OPEN doc: its merged view gains the scene rows again, the card
    stops naming the file, and the status bar says the file reads again."""
    p = _field(tmp_path)
    sp = tmp_path / "X.scene.toml"
    sp.write_text(_BROKEN_SCENE, encoding="utf-8")
    assert win.open_field(p)
    _bump(sp, _GOOD_SCENE)
    win.on_refresh_scene()
    doc = win._docs[_M]
    assert doc.scene_error is None and doc.scene_data, "F5 left the doc's scene as it was at open"
    assert "X.scene.toml can be read again" in win.statusBar().currentMessage(), \
        win.statusBar().currentMessage()
    assert "could not be read" not in _card(win)


def test_refresh_reports_a_scene_file_broken_since_the_field_opened(win, app, tmp_path):
    p = _field(tmp_path)
    sp = tmp_path / "X.scene.toml"
    sp.write_text(_GOOD_SCENE, encoding="utf-8")
    assert win.open_field(p)
    assert win._docs[_M].scene_data
    win._show_problems(fb.Verdict(fb.OK, "clean"), [])
    _bump(sp, _BROKEN_SCENE)
    win.on_refresh_scene()
    assert "X.scene.toml" in win.banner.text() and win.banner.property("state") == "warn", win.banner.text()
    assert win._docs[_M].scene_data is None


def test_the_field_card_reads_a_scene_file_that_moved(win, app, tmp_path):
    """Without F5 too: the card re-reads a scene file that changed since the doc read it, so it never keeps
    naming a file that reads fine now."""
    p = _field(tmp_path)
    sp = tmp_path / "X.scene.toml"
    sp.write_text(_BROKEN_SCENE, encoding="utf-8")
    assert win.open_field(p)
    assert "X.scene.toml could not be read" in _card(win)
    _bump(sp, _GOOD_SCENE)
    assert "could not be read" not in _card(win)


def test_reloading_a_field_whose_scene_file_is_broken_names_it(win, app, tmp_path):
    p = _field(tmp_path)
    assert win.open_field(p)
    (tmp_path / "X.scene.toml").write_text(_BROKEN_SCENE, encoding="utf-8")
    win._show_problems(fb.Verdict(fb.OK, "clean"), [])
    assert win._reload_member(_M)
    assert "X.scene.toml" in win.banner.text(), win.banner.text()


def test_check_names_the_broken_scene_file(win, app, tmp_path):
    """The shell's Check (and the Build tab's) loads through the build: its error names the scene file now."""
    p = _field(tmp_path)
    (tmp_path / "X.scene.toml").write_text(_BROKEN_SCENE, encoding="utf-8")
    assert win.open_field(p)
    win._check_loose()
    assert any("X.scene.toml could not be read" in r for r in _rows(win)), _rows(win)
    win.build_deploy.on_check()
    assert any("X.scene.toml could not be read" in r for r in _rows(win)), _rows(win)


# ---- M4 in the Build tab and the shell
def _scratch_repo(tmp_path):
    """A dev checkout with the deploy scripts (a dummy tools/deploy_field.py), bounded by its own .git."""
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    (repo / "tools").mkdir()
    (repo / "tools" / "deploy_field.py").write_text("raise SystemExit('never run')\n", encoding="utf-8")
    return repo


def _builddoc(tmp_path):
    """A Build tab over a scratch checkout whose test slot HAS a revert script (so a guessed field revert would
    be offered), every prompt an instance stub (a static box would exec a real modal offscreen)."""
    from ff9mapkit.workspace.builddoc import BuildDoc
    repo = _scratch_repo(tmp_path)
    (repo / "tools" / "scroll_out").mkdir()
    (repo / "tools" / "scroll_out" / "revert_deploy_4003.py").write_text("raise SystemExit(1)\n", encoding="utf-8")
    runs, posts = [], []
    doc = BuildDoc(pick_palette("dark"), repo,
                   run=lambda argv, **kw: runs.append(argv) or True,
                   problems=lambda v, rows: posts.append((v, [r.message for r in rows])))
    doc._confirm = lambda *a, **k: True
    doc._confirm_reversible = lambda *a, **k: True
    doc._info = doc._warn = lambda *a, **k: posts.append((fb.Verdict(fb.WARN, a[0]), [a[1]]))
    return doc, runs, posts


def test_the_build_tab_says_why_a_broken_campaign_cannot_be_checked_or_deployed(app, tmp_path):
    doc, runs, posts = _builddoc(tmp_path)
    c = tmp_path / "campaign.toml"
    c.write_text(_CAMPAIGN.format(toml=""), encoding="utf-8")
    doc.path.setText(str(c))
    assert doc.kind == "invalid", doc.kind
    assert "'toml'" in doc.status.text(), doc.status.text()
    ran = []
    doc._check_field = lambda f: ran.append(f)
    for act in (doc.on_check, doc.on_go):
        posts.clear()
        act()
        assert posts and posts[-1][0].level == fb.ERROR, act.__name__
        assert any("'toml'" in r for r in posts[-1][1]), posts[-1]
    assert not ran, "a FIELD check ran on a campaign.toml"
    assert not runs, "a broken campaign was built or deployed as something"
    assert doc.has_tools and doc.rb_test.isChecked(), "the fixture no longer arms a test-slot revert -- fence void"
    assert not doc.revert_available(), "the test slot's FIELD revert was offered for a campaign.toml"


def test_the_breadcrumb_says_cannot_build_never_the_internal_word(app, tmp_path):
    doc, _runs, _posts = _builddoc(tmp_path)
    c = tmp_path / "campaign.toml"
    c.write_text(_CAMPAIGN.format(toml=""), encoding="utf-8")
    doc.path.setText(str(c))
    assert doc.kind == "invalid"
    assert doc.crumb_label() == "cannot build · campaign.toml", doc.crumb_label()


def test_a_campaign_broken_since_its_deploy_can_still_undo_it(app, tmp_path):
    """Undoing a campaign deploy runs revert_campaign.py, which never reads the campaign file: a campaign.toml
    broken AFTER its deploy must not block undoing that deploy (the Build tab's Revert and the spine's Undo)."""
    doc, runs, posts = _builddoc(tmp_path)
    (doc.repo / "tools" / "scroll_out" / "revert_campaign.py").write_text("raise SystemExit(0)\n",
                                                                         encoding="utf-8")
    c = tmp_path / "campaign.toml"
    c.write_text(_CAMPAIGN.format(toml=""), encoding="utf-8")
    doc.path.setText(str(c))
    assert doc.kind == "invalid" and doc.invalid_reason.claimed == "campaign"
    assert doc.rev.text() == "Revert campaign"
    assert doc.revert_available(), "the campaign's own Undo was refused for a file its revert never reads"
    assert doc.deploy_dest_key() == ("campaign",), "a deploy's Undo retired because its file broke since"
    posts.clear()
    doc.on_revert()
    assert [Path(a[-1]).name for a in runs] == ["revert_campaign.py"], runs
    assert not any(v.level == fb.ERROR for v, _rows in posts), posts


def test_a_file_that_says_no_kind_still_refuses_revert(app, tmp_path):
    """An unparseable file names no kind, so which deploy it was is unknowable: no revert is guessed for it."""
    doc, runs, posts = _builddoc(tmp_path)
    (doc.repo / "tools" / "scroll_out" / "revert_campaign.py").write_text("raise SystemExit(0)\n",
                                                                         encoding="utf-8")
    c = tmp_path / "campaign.toml"
    c.write_text('[campaign]\nname = "C\n', encoding="utf-8")
    doc.path.setText(str(c))
    assert doc.kind == "invalid" and doc.invalid_reason.claimed is None
    assert not doc.revert_available()
    doc.on_revert()
    assert not runs and posts and posts[-1][0].level == fb.ERROR, posts


def test_a_file_fixed_since_is_not_refused(app, tmp_path):
    doc, _runs, posts = _builddoc(tmp_path)
    c = tmp_path / "campaign.toml"
    c.write_text(_CAMPAIGN.format(toml=""), encoding="utf-8")
    doc.path.setText(str(c))
    assert doc.kind == "invalid"
    c.write_text(_CAMPAIGN.format(toml='toml = "A/A.field.toml"'), encoding="utf-8")
    checked = []
    doc._check_campaign = lambda f: checked.append(f)
    doc.on_check()
    assert checked == [str(c)] and doc.kind == "campaign"


def test_dropping_a_broken_campaign_says_why_and_never_opens_it_as_a_field(win, app, tmp_path):
    c = tmp_path / "campaign.toml"
    c.write_text(_CAMPAIGN.format(toml=""), encoding="utf-8")
    opened = []
    win.open_field = lambda path: opened.append(path) or True
    assert win._open_dropped(c) is False
    assert not opened, "a broken campaign.toml was opened as a field"
    assert win.banner.property("state") == "error"
    assert any("'toml'" in r for r in _rows(win)), _rows(win)


# ------------------------------------------------------------------ Tk: ff9mapkit edit (editor/app.py)
@pytest.fixture(scope="module")
def _tk():
    """ONE Tk interpreter per module, retried (CPython-on-Windows' intermittent "Can't find a usable init.tcl").
    Tk is asked for HERE, so a Python without it skips only the Tk tests."""
    tk = pytest.importorskip("tkinter")
    err = None
    for _ in range(3):
        try:
            r = tk.Tk()
            break
        except tk.TclError as e:
            err = e
    else:
        pytest.skip(f"no Tk display: {err}")
    r.withdraw()
    yield r
    r.destroy()


@pytest.fixture
def tkeditor(_tk, tmp_path, monkeypatch):
    """An EditorApp on a fresh toplevel, its ``messagebox`` and ``subprocess`` NAMES swapped for recorders (a
    static box would exec a real modal and hang the run), over a scratch dev checkout."""
    import tkinter as tk
    from ff9mapkit.editor import app as tkapp
    errors = []
    monkeypatch.setattr(tkapp, "messagebox", types.SimpleNamespace(
        showerror=lambda *a, **k: errors.append(a), showinfo=lambda *a, **k: None,
        showwarning=lambda *a, **k: None, askyesno=lambda *a, **k: False, askyesnocancel=lambda *a, **k: None))

    def _no_subprocess(*a, **k):
        raise AssertionError(f"a test reached a real subprocess: {a}")
    monkeypatch.setattr(tkapp, "subprocess", types.SimpleNamespace(run=_no_subprocess, Popen=_no_subprocess))
    top = tk.Toplevel(_tk)
    top.withdraw()
    made = []

    def make(path):
        ed = tkapp.EditorApp(top, path, repo=_scratch_repo(tmp_path), game_mod_fn=lambda: None)
        made.append(ed)
        return ed
    make.errors = errors
    yield make
    try:
        tk.Toplevel.destroy(top)
    except tk.TclError:
        pass


def _log(ed):
    return ed.status.get("1.0", "end")


def test_the_tk_editor_says_where_the_comments_went(tkeditor, tmp_path):
    p = _field(tmp_path, _COMMENTED)
    ed = tkeditor(p)
    ed.doc.data["field"]["area"] = 12
    assert ed.on_save()
    assert (tmp_path / "X.field.toml.bak").read_text(encoding="utf-8") == _COMMENTED
    log = _log(ed)
    assert "X.field.toml.bak" in log and "comments" in log, log
    assert "warn" in ed.status.tag_names(ed.status.search("X.field.toml.bak", "1.0")), "not said as a warning"


def test_the_tk_editor_opens_a_field_whose_scene_file_is_broken_and_names_it(tkeditor, tmp_path):
    p = _field(tmp_path)
    (tmp_path / "X.scene.toml").write_text(_BROKEN_SCENE, encoding="utf-8")
    ed = tkeditor(p)
    assert ed.doc is not None and not tkeditor.errors, tkeditor.errors
    assert "X.scene.toml" in str(ed.title_lbl.cget("text"))
    assert "X.scene.toml could not be read" in _log(ed), _log(ed)


def test_the_tk_editor_says_why_a_save_was_refused(tkeditor, tmp_path, monkeypatch):
    p = _field(tmp_path)
    before = p.read_bytes()
    ed = tkeditor(p)
    ed.doc.data["field"]["area"] = 12
    monkeypatch.setattr(model, "dumps", _bad_dumps("my note = 1\n"))
    assert ed.on_save() is False
    assert p.read_bytes() == before
    assert "not valid TOML" in _log(ed) and tkeditor.errors, "the refusal was not said"


# ====================================================================== the merged batch's review
# ---- a broken scene file, said for what it is on every route
def test_the_tk_editor_never_calls_a_broken_scene_file_a_flag_name(tkeditor, tmp_path):
    """SceneFileError is a ValueError (so every old handler catches it), and the Tk editor's Check and Build
    caught every ValueError from the load as a flag name that did not resolve -- sending the author to the
    campaign's flags for a typo in the Blender scene file."""
    p = _field(tmp_path)
    (tmp_path / "X.scene.toml").write_text(_BROKEN_SCENE, encoding="utf-8")
    ed = tkeditor(p)
    ed._check()
    ed._build(tmp_path / "out")
    ed._drain()
    log = _log(ed)
    assert log.count("X.scene.toml could not be read") >= 3, log     # the open warning, Check, Build
    assert "flag name" not in log and "[[flag]]" not in log, log
    assert "export it from Blender again" in log, log
    assert not (tmp_path / "out").exists(), "the build went on past a scene file it cannot read"


def test_the_build_names_a_scene_file_that_is_not_utf8(tmp_path):
    """tomllib reads bytes, so a scene file saved as cp1252 raised a bare UnicodeDecodeError: the Workspace named
    the file as the field opened, and the very next Check / Build / CLI lint said only "'utf-8' codec can't
    decode byte 0xe9" -- the symptom the batch's SceneFileError was made to end."""
    from ff9mapkit import build
    p = _field(tmp_path)
    (tmp_path / "X.scene.toml").write_bytes('[[npc]]\nname = "Café"\n'.encode("cp1252"))
    with pytest.raises(build.SceneFileError) as ei:
        build.FieldProject.load(p)
    assert str(ei.value).startswith("X.scene.toml could not be read: ") and "utf-8" in str(ei.value)
    assert isinstance(ei.value, ValueError)


def test_a_broken_scene_file_row_keeps_its_plain_help():
    """The Build tab's Check writes the row as '<type>: <message>'. The parse error's plain help matched the
    substring 'tomldecodeerror', and the row reads 'SceneFileError: ...' now: no hover help, and the banner's
    next step (the help's, when the verdict has none) was blank."""
    for row in ("SceneFileError: X.scene.toml could not be read: Invalid value (at line 2, column 8)",
                "SceneFileError: spatial.toml could not be read: 'utf-8' codec can't decode byte 0xe9",
                "failed to load: X.scene.toml could not be read: Invalid value (at line 2, column 8)"):
        got = fb.humanize(row)
        assert got and "scene file" in got[0] and "Blender" in got[1], (row, got)


def test_the_build_tabs_check_gives_a_broken_scene_file_its_next_step(win, app, tmp_path):
    p = _field(tmp_path)
    (tmp_path / "X.scene.toml").write_text(_BROKEN_SCENE, encoding="utf-8")
    assert win.open_field(p)
    win.build_deploy.on_check()
    assert any(r.startswith("SceneFileError: X.scene.toml") for r in _rows(win)), _rows(win)
    assert "Export the scene from Blender again" in win.banner.text(), win.banner.text()


def test_the_spine_says_the_scene_problem_instead_of_ready(win, app, tmp_path):
    """The Build spine told a newcomer 'Your field is ready -- press Deploy' for a field whose scene file the
    build cannot read; the Problems banner that said otherwise is replaced by the next report."""
    from ff9mapkit import prefs
    assert not prefs.has_deployed(), "calibration: the newcomer tier, where READY speaks"
    p = _field(tmp_path)
    sp = tmp_path / "X.scene.toml"
    sp.write_text(_GOOD_SCENE, encoding="utf-8")
    assert win.open_field(p)
    assert "ready" in win._spine_text.text(), "calibration: a readable field reads as ready"
    _bump(sp, _BROKEN_SCENE)
    win.on_refresh_scene()
    said = win._spine_text.text()
    assert "X.scene.toml could not be read" in said and "ready" not in said, said
    _bump(sp, _GOOD_SCENE)
    win.on_refresh_scene()
    assert "ready" in win._spine_text.text(), win._spine_text.text()


def test_refresh_names_every_broken_scene_file_in_one_report(win, app, tmp_path):
    """F5 on a campaign re-read every loaded member's scene file and reported each broken one in a report of
    its own: each replaced the last, so only the last file was named. And with the members never expanded the
    status bar said 'nothing to refresh' right after it had re-read and judged them."""
    from ff9mapkit import campaign as C
    camp = tmp_path / "camp"
    plan = C.new_campaign("Probe", "FF9CustomMapProbe", camp, id_base=30000)
    for m in ("AAA", "BBB"):
        C.add_field(plan, camp, name=m)
    assert win.open_campaign(camp / "campaign.toml")
    for m in ("AAA", "BBB"):
        assert win._doc(m) is not None
        _bump(camp / m / f"{m.lower()}.scene.toml", _BROKEN_SCENE)
    root = next(win.tree.topLevelItem(i) for i in range(win.tree.topLevelItemCount())
                if (win._payload(win.tree.topLevelItem(i)) or (None,))[0] == "campaign")
    win.tree.setCurrentItem(root)
    win.on_refresh_scene()
    rows = _rows(win)
    assert any("aaa.scene.toml" in r for r in rows) and any("bbb.scene.toml" in r for r in rows), rows
    assert "2 scene files could not be read" in win.banner.text(), win.banner.text()
    assert "opened without" not in win.banner.text(), "a refresh opened nothing"
    assert "nothing to refresh" not in win.statusBar().currentMessage(), win.statusBar().currentMessage()


# ---- the .bak note belongs to the job that starts, never to a later report
def _commented_edit(win, tmp_path):
    p = _field(tmp_path, _COMMENTED)
    assert win.open_field(p)
    win._docs[_M].data["field"]["area"] = 12
    win._touch(_M)
    return p


def _settle(win, app):
    assert win.proc.waitForFinished(20000)
    for _ in range(50):
        _pump(app)
        if win.banner.property("state") != "running":
            return
    raise AssertionError("the job's verdict never came")


@pytest.mark.parametrize("stop", ["cancel", "no_tools", "no_folder"])
@pytest.mark.parametrize("entry", ["f9", "build_tab"])
def test_a_deploy_that_starts_no_job_leaves_no_bak_note_behind(win, app, tmp_path, entry, stop):
    """The save before a deploy holds its note for the deploy's own report. A deploy that then started nothing
    -- a Cancel on its confirm, no tools, no folder -- left the note queued: the next unrelated report showed it
    as a warning of its own (an OK verdict read as WARN) and the next unrelated job wrote it into its Output."""
    _commented_edit(win, tmp_path)
    bd = win.build_deploy
    started = []
    bd._run = lambda argv, **kw: started.append(argv) or True
    bd._confirm = bd._confirm_reversible = lambda *a, **k: False
    bd._warn = bd._info = lambda *a, **k: None
    if stop == "no_folder":
        bd.rb_other.setChecked(True)
        bd.other.setText("")
    else:
        bd.rb_test.setChecked(True)
        bd.has_tools = stop != "no_tools"
    (win._deploy_now if entry == "f9" else bd.on_go)()
    assert not started, "calibration: this deploy was to start nothing"
    assert (tmp_path / "X.field.toml.bak").is_file(), "calibration: the save before it kept a copy"
    win._show_problems(fb.Verdict(fb.OK, "Unrelated: Y — no problems"), [])
    assert not any(".bak" in r for r in _rows(win)), _rows(win)
    assert win.banner.property("state") == "ok", "an unrelated clean report read as a warning"
    win.output.clear()
    assert win.run_job([sys.executable, "-c", "pass"], subject="Lint something else", deploy=False)
    assert "Note:" not in win.output.toPlainText(), win.output.toPlainText()
    _settle(win, app)
    assert not any(".bak" in r for r in _rows(win)), _rows(win)


def test_a_report_made_while_the_deploy_runs_leaves_the_note_to_the_deploys_verdict(win, app, tmp_path):
    """A report made while the deploy ran (a Camera Apply, a Check) is settled, and took the note off the
    window-wide queue: it showed a .bak row of a save it had nothing to do with, and the deploy's own verdict
    said nothing of the .bak."""
    _commented_edit(win, tmp_path)
    bd = win.build_deploy
    bd._confirm = bd._confirm_reversible = lambda *a, **k: True
    bd.rb_test.setChecked(True)
    bd.has_tools = True
    bd._run = lambda argv, **kw: win.run_job([sys.executable, "-c", "import time; time.sleep(1.0)"],
                                             subject=kw["subject"], deploy=False)
    win._deploy_now()
    assert win._job_running(), "calibration: the deploy is running"
    win._show_problems(fb.Verdict(fb.OK, "Unrelated — no problems"), [])
    assert not any(".bak" in r for r in _rows(win)), _rows(win)
    assert win.banner.property("state") == "ok"
    _settle(win, app)
    assert any("X.field.toml.bak" in r for r in _rows(win)), "the deploy's verdict lost its note"
    assert win.banner.property("state") == "warn"


def test_a_job_takes_the_saves_note_as_it_starts(win, app, tmp_path):
    """The mechanism under both routes, at run_job itself: the job that starts after a save owns that save's
    notes -- taken off the window-wide queue as it starts, so no report made while it runs can take them, and
    handed to its own verdict."""
    _commented_edit(win, tmp_path)
    win._save_all_for_a_job()
    assert win._kept_notes, "calibration: the save before a job holds its note"
    assert win.run_job([sys.executable, "-c", "import time; time.sleep(1.0)"],
                       subject="Deploy to test field 4003", deploy=False)
    assert not win._kept_notes, "the started job left its note on the window-wide queue"
    win._show_problems(fb.Verdict(fb.OK, "Unrelated — no problems"), [])
    assert not any(".bak" in r for r in _rows(win)), _rows(win)
    _settle(win, app)
    assert any("X.field.toml.bak" in r for r in _rows(win)), "the job's verdict lost its note"
    assert not win._kept_notes


def test_a_deploy_refused_by_a_running_job_leaves_that_job_its_own_verdict(win, app, tmp_path):
    """The Build tab's Build / Deploy stays live while another tab's job runs; run_job refuses the deploy, and
    the save's note waited -- for the running job's verdict, which then showed a .bak it never made."""
    assert win.run_job([sys.executable, "-c", "import time; time.sleep(1.0)"], subject="Lint something",
                       deploy=False)
    _commented_edit(win, tmp_path)
    bd = win.build_deploy
    bd._confirm = bd._confirm_reversible = lambda *a, **k: True
    bd.rb_test.setChecked(True)
    bd.has_tools = True
    refused = []
    bd._run = lambda argv, **kw: refused.append(argv) or win.run_job(
        [sys.executable, "-c", "pass"], subject=kw["subject"], deploy=False)
    bd.on_go()
    assert refused and (tmp_path / "X.field.toml.bak").is_file(), "calibration: saved, then refused a start"
    _settle(win, app)
    assert not any(".bak" in r for r in _rows(win)), _rows(win)
    assert win.banner.property("state") == "ok"


# ---- Trace's Generate: a writer of the project field.toml like any other
_TRACE_FLOOR = [(130.0, 200.0), (254.0, 200.0), (364.0, 440.0), (20.0, 440.0)]


def _generate(tmp_path, **kw):
    """Trace's Generate as its job runs it (imagefield.build_image_field), into tmp_path/proj as ROOM."""
    from PIL import Image
    from ff9mapkit import imagefield as IF
    src = tmp_path / "photo.png"
    if not src.is_file():
        Image.new("RGB", (800, 600), (90, 80, 70)).save(src)
    return IF.build_image_field(src, _TRACE_FLOOR, tmp_path / "proj", name="ROOM", field_id=30999, **kw)


def _cutout(tmp_path):
    from PIL import Image
    fg = tmp_path / "pillar.png"
    Image.new("RGBA", (800, 600), (0, 0, 0, 0)).save(fg)
    return f"{fg}@159.2,202.9"


def test_every_comment_the_generator_writes_is_known_as_its_own(tmp_path):
    """The generator's banner, its settle note, an anchored occluder's note and the kept-content separator: a
    copy of them keeps nothing the author wrote, so none may call for a .bak (model._REGENERATED_COMMENTS)."""
    man = _generate(tmp_path, foreground=[_cutout(tmp_path)])
    toml = Path(man["toml"])
    toml.write_text(toml.read_text(encoding="utf-8") + '\n[music]\nsong = 5\n', encoding="utf-8")
    man = _generate(tmp_path, foreground=[_cutout(tmp_path)])
    text = toml.read_text(encoding="utf-8")
    said = model.toml_comments(text)
    assert len(said) >= 4 and any("preserved by the regenerate" in c for c in said) \
        and any("occluder anchored" in c for c in said), said
    assert model.has_toml_comment(text) and not model.has_hand_comment(text), said


def test_saving_a_generated_field_keeps_no_copy_of_the_generators_comments(tmp_path):
    """Every Generate -> edit -> Save cycle minted one more .bak (.bak, .bak.2, .bak.3 ...) holding only the
    generator's own banner -- which the next Generate wrote again -- and a warning on every such save."""
    for i in range(3):
        man = _generate(tmp_path)
        doc = FieldDoc.load(man["toml"])
        doc.data.setdefault("music", {})["song"] = 5 + i
        assert doc.save() is None, "a save kept a copy of the generator's own comments"
    assert not list((tmp_path / "proj").glob("*.bak*"))


def test_a_regenerate_keeps_the_authors_comments_in_a_bak_and_says_so(tmp_path, capsys):
    """A regenerate rewrites the field.toml from parsed data: the author's notes in it went with no copy and no
    word, though a form Save of the same file keeps one. Once kept, the generator's own comments call for no
    second copy."""
    from ff9mapkit import cli
    man = _generate(tmp_path)
    toml = Path(man["toml"])
    hand = (toml.read_text(encoding="utf-8") + '\n# door to the chapel, keep 4300\n'
            '[[npc]]\nname = "oldman"   # talks about the bell\n')
    toml.write_text(hand, encoding="utf-8")
    floor = " ".join(f"{x:g},{y:g}" for x, y in _TRACE_FLOOR)
    assert cli.main(["image-field", str(tmp_path / "photo.png"), "--floor", floor, "--out",
                     str(tmp_path / "proj"), "--name", "ROOM", "--id", "30999"]) == 0
    bak = toml.with_name(toml.name + ".bak")
    assert bak.read_text(encoding="utf-8") == hand
    out = capsys.readouterr().out
    assert "Generate does not keep comments" in out and bak.name in out, out
    assert tomllib.loads(toml.read_text(encoding="utf-8"))["npc"] == [{"name": "oldman"}]
    assert _generate(tmp_path)["comments_kept"] is None
    assert not toml.with_name(toml.name + ".bak.2").exists()


def test_a_kept_player_value_with_a_backslash_survives_the_regenerate(tmp_path):
    """The [player] splice handed the dumps text to re.subn as a replacement TEMPLATE, which unescaped it: a
    kept 'GEO\\MOG' was written as an invalid escape and the next open refused the file."""
    man = _generate(tmp_path)
    toml = Path(man["toml"])
    toml.write_text(toml.read_text(encoding="utf-8").replace(
        "[player]\n", '[player]\nmodel = "GEO\\\\MOG"\nnote = "two\\nlines"\n'), encoding="utf-8")
    _generate(tmp_path)
    player = tomllib.loads(toml.read_text(encoding="utf-8"))["player"]
    assert player["model"] == "GEO\\MOG" and player["note"] == "two\nlines", player


def test_a_kept_scene_pointer_stays_at_the_root(tmp_path):
    """dumps writes the [scene] pointer as a bare 'scene = {...}' key; appended after the generated tables it
    landed inside [player], and the merge reported it kept."""
    man = _generate(tmp_path)
    toml = Path(man["toml"])
    toml.write_text(toml.read_text(encoding="utf-8") + '\n[scene]\nfile = "spatial.scene.toml"\n',
                    encoding="utf-8")
    _generate(tmp_path)
    got = tomllib.loads(toml.read_text(encoding="utf-8"))
    assert got.get("scene") == {"file": "spatial.scene.toml"} and "scene" not in got["player"], got


def test_a_regenerate_that_would_not_read_back_writes_nothing(tmp_path, monkeypatch):
    from ff9mapkit import imagefield as IF
    man = _generate(tmp_path)
    toml = Path(man["toml"])
    toml.write_text(toml.read_text(encoding="utf-8") + '\n[music]\nsong = 5\n', encoding="utf-8")
    before = {p.name: p.read_bytes() for p in (tmp_path / "proj").rglob("*") if p.is_file()}
    monkeypatch.setattr(model, "dumps", _bad_dumps("music = 1\n"))
    with pytest.raises(IF.ImageFieldError, match="would not read back"):
        _generate(tmp_path)
    assert {p.name: p.read_bytes() for p in (tmp_path / "proj").rglob("*") if p.is_file()} == before


# ---- the Floorplan's recompose (K1)
_ROOM_A = [(-2400, -900), (0, -900), (0, 900), (-2400, 900)]
_ROOM_B = [(0, -900), (2400, -900), (2400, 900), (0, 900)]


def _floorplan():
    return {"name": "T", "id_base": 30500,
            "rooms": [{"name": "HALL", "poly": _ROOM_A}, {"name": "CELL", "poly": _ROOM_B}],
            "doors": [{"a": "HALL", "b": "CELL", "seg": [[0.0, -300.0], [0.0, 300.0]]}]}


def test_a_recompose_keeps_a_commented_room_in_a_bak_and_says_so(tmp_path):
    """The recompose wrote each member with a bare model.dumps: the author's comments went with no copy, no
    word, and no check that the text read back."""
    from ff9mapkit import floorplan as F
    F.compose_and_emit(_floorplan(), tmp_path, log=None)
    room = next((tmp_path / "HALL").glob("*.field.toml"))
    hand = "# the hall: keep the door on the east wall\n" + room.read_text(encoding="utf-8")
    room.write_text(hand, encoding="utf-8")
    _c, wrote = F.compose_and_emit(_floorplan(), tmp_path, log=None)
    bak = room.with_name(room.name + ".bak")
    assert bak.read_text(encoding="utf-8") == hand
    assert any("Compose does not keep comments" in w and bak.name in w for w in wrote["warnings"]), \
        wrote["warnings"]
    _c, wrote = F.compose_and_emit(_floorplan(), tmp_path, log=None)
    assert not room.with_name(room.name + ".bak.2").exists() and not wrote["warnings"], wrote["warnings"]


def test_a_recompose_that_would_not_read_back_writes_nothing(tmp_path, monkeypatch):
    from ff9mapkit import floorplan as F
    F.compose_and_emit(_floorplan(), tmp_path, log=None)
    before = {str(p): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    monkeypatch.setattr(model, "dumps", _bad_dumps("my note = 1\n"))
    with pytest.raises(F.ComposeError, match="was not saved"):
        F.compose_and_emit(_floorplan(), tmp_path, log=None)
    assert {str(p): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == before


# ---- no test here reads the developer's deploy state
def test_no_workspace_here_scans_the_real_revert_cache(app, _no_real_install, tmp_path, monkeypatch):
    """The call site, not only the accessor: the Build tab's ledger scans the revert cache while the window
    builds, and from any checkout that was the MAIN repo's tools/scroll_out."""
    from ff9mapkit.workspace.shell import Workspace
    seen, real = [], jobs.scan_deployed_reverts

    def spy(dict_patch, scroll_dir, **kw):
        seen.append(scroll_dir)
        return real(dict_patch, scroll_dir, **kw)

    monkeypatch.setattr(jobs, "scan_deployed_reverts", spy)
    w = Workspace(pick_palette("dark"))
    try:
        assert seen, "the premise: building a Workspace scans the revert cache"
        assert all(s in (_no_real_install, None) for s in seen), f"a scan read outside the pinned cache: {seen}"
    finally:
        w.hide()

