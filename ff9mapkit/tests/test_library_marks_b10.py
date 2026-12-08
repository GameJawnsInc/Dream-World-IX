"""Fences for the no-emoji pass's LIBRARY lane (row C4): the kit's own text that reaches the Workspace says a problem in
WORDS, never with the warning-sign pictogram.

THE OWNER'S RULE (memory feedback-no-emoji-glyphs-svg-icons): a character Windows draws from Segoe UI Emoji -- U+26A0
above all -- paints as a COLOUR BITMAP deaf to the app's ink. Three library modules held it in text the Workspace
shows AND the terminal prints, so a picture is not available to them: the line is the same string on both surfaces.
Each now leads its problem with the word "Warning:" (one wording across the three):

* ``world/pointinfo.py`` ``describe()`` -- the World tab's 3D pick strip (worlddoc ``_finish_point``). Its five problem
  lines start with ``pointinfo.WARNING``; ``pointinfo.is_warning`` reads a line's kind from that word. THE CALL SITE
  (worlddoc) spends it: the strip wears the state's own mark (M2, ``widgets.set_state``: alert-warn in the words'
  ink) whenever a line is a warning, the warnings lead the strip so the mark sits before their words, and the mark
  goes with them (a clean point, a click on sky).
* ``models/deployed.py`` ``describe()`` -- the Models tab's deployed list and the revert prompt, and the CLI listing.
* ``cli.py`` -- the three ``print`` lines (world-mesh-build's degenerate / replaced-stock notes, world-atlas-add-tile's
  third-party base) that reach the Output console when the Workspace runs those jobs.

Left alone on purpose (the row's own scope): docstrings, comments, and argparse ``help=`` text -- world-entrance's
``--building-idall`` help still holds U+26A0; a fence below pins that it is the ONLY emoji-class site left in cli.py.

Nothing touches the developer's machine: the game is an empty tmp folder with the fall-through closed, prefs live in
tmp, the CLI verbs run with their writers swapped for stand-ins, and the World tab answers its pick from a fixed
record (no install read).
"""

from __future__ import annotations

import ast
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from tests import _glyph_census as gc

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")

from ff9mapkit import prefs                                               # noqa: E402
from ff9mapkit.models import deployed                                     # noqa: E402
from ff9mapkit.world import pointinfo as PI                               # noqa: E402

WORD = "Warning: "                     # THE wording, the same in all three modules


def _no_emoji(text) -> list[str]:
    """Every emoji-class character in ``text``, named (tests/_glyph_census.py's class: what paints as colour)."""
    return [f"U+{ord(c):04X} {gc.char_name(ord(c))}" for c in str(text) if gc.is_emoji_class(ord(c))]


@pytest.fixture(autouse=True)
def _no_real_install(tmp_path_factory, monkeypatch):
    """NEVER THE REAL INSTALL (tests/test_worldforest.py's _no_real_install): the game is an EMPTY tmp folder, made
    first; the fall-through (user config, registry, Steam, the default path) is closed; the deploy probes answer "no
    game" and the revert cache is a tmp folder; prefs live in tmp."""
    from ff9mapkit import config
    from ff9mapkit.editor import jobs
    game = tmp_path_factory.mktemp("game")
    monkeypatch.setenv("FF9_GAME_PATH", str(game))
    for var in ("FF9_MOD_FOLDER", "FF9_REPO"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, probe, lambda: [])
    monkeypatch.setattr(jobs, "detect_game_mod", lambda repo_root=None: None)
    monkeypatch.setattr(jobs, "detect_deploy_target", lambda repo_root=None: ("FF9CustomMap", None))
    scroll = tmp_path_factory.mktemp("scroll_out")
    monkeypatch.setattr(jobs, "scroll_out_dir", lambda repo_root: scroll)
    prefs_dir = tmp_path_factory.mktemp("prefs")
    monkeypatch.setattr(prefs, "_path", lambda: prefs_dir / "prefs.json")
    return game


def test_no_test_here_finds_the_real_install(_no_real_install):
    from ff9mapkit import config
    assert Path(config.find_game_path()) == _no_real_install


# ================================================================================ world/pointinfo.py describe()
def _facts(*, shadowed=False, stacked=False, missing=(), refused=(), hidden=(), sheets=((5.0, "Terrain", 0),)):
    """A point_info record (the shape tests/test_worldview3d.py pins) with the chosen problems in it."""
    return {"world": (100.5, -70.25), "block": (1, 1), "cell": (3, 2), "local": (36.5, -6.25),
            "ground": {"modelled": True, "note": "", "y": 5.0, "part": "Terrain", "idall": 0, "topograph": 0,
                       "area": 14, "event": 0, "walkable": True, "canopy": False, "stand_y": 5.0,
                       "sheets": list(sheets), "stacked": stacked or shadowed, "shadowed": shadowed},
            "owners": {"shown": ["FF9CustomMap-world"], "missing": list(missing),
                       "in_stack": not missing, "parts": {"Terrain": "FF9CustomMap-world"},
                       "hidden": list(hidden), "refused": list(refused)},
            "ledger": {"verb": "world-island", "utc": "2026-10-23T09:00:00+00:00", "part": "Terrain",
                       "removed": False},
            "landmark": {"name": "Treno", "dist": 228.0}}


_TWO = ((5.0, "Terrain", 0), (2.0, "Object", 0))
_PROBLEMS = {                                   # each of describe()'s five problem lines, and the words that name it
    "shadowed": (dict(shadowed=True, sheets=_TWO), "the engine grounds you on the LOWER one"),
    "stacked": (dict(stacked=True, sheets=_TWO), "Walkable sheets stacked here (the census's"),
    "missing": (dict(missing=["FF9CustomMap-lab"]), "FF9CustomMap-lab is not in Memoria.ini's FolderNames"),
    "refused": (dict(refused=[("Terrain", "FF9CustomMap", "version 0")]),
                "The game refuses FF9CustomMap's Terrain (version 0)"),
    "hidden": (dict(hidden=[("Terrain", "FF9CustomMap")]), "In game Terrain comes from FF9CustomMap"),
}


@pytest.mark.parametrize("problem", sorted(_PROBLEMS))
def test_a_point_problem_is_said_in_words_the_world_tab_and_a_reader_both_read(problem):
    """Each of the pick strip's five problem lines leads with the word "Warning:" -- never U+26A0 -- and is the one
    line ``is_warning`` reads as a problem; the triple, the ground, the files, the ledger and the landmark never are."""
    over, words = _PROBLEMS[problem]
    lines = PI.describe(_facts(**over))
    hit = [ln for ln in lines if words in ln]
    assert len(hit) == 1, (problem, lines)
    assert hit[0].startswith(WORD), f"{problem}: the problem line does not lead with {WORD!r}: {hit[0]!r}"
    assert [ln for ln in lines if PI.is_warning(ln)] == hit, lines
    for ln in lines:
        assert not _no_emoji(ln), f"an emoji-class character in a pick line: {_no_emoji(ln)} in {ln!r}"


def test_a_clean_point_has_no_warning_line():
    lines = PI.describe(_facts())
    assert lines and not any(PI.is_warning(ln) for ln in lines) and not any(WORD.strip() in ln for ln in lines)


# ================================================================================ models/deployed.py describe()
def _entry(kind="mint", registered=False):
    return {"kind": kind, "name": "GEO_NPC_F9_SMK", "geo_id": 6001, "files": ["a", "b"], "nbytes": 4096,
            "registered": registered, "dir": "x"}


def test_a_deployed_rows_problem_is_said_in_words():
    """The Models tab's deployed row (and the CLI listing, and the revert prompt) says an unregistered mint's problem
    as "Warning: no 3DModel line ..." -- no pictogram; a registered mint says nothing of the kind."""
    row = deployed.describe(_entry())
    assert f"{WORD}no 3DModel line" in row and "won't register" in row, row
    assert not _no_emoji(row), f"an emoji-class character in the deployed row: {_no_emoji(row)} in {row!r}"
    ok = deployed.describe(_entry(registered=True))
    assert WORD.strip() not in ok and "won't register" not in ok, ok


# ================================================================================ cli.py's three prints
def _run(argv):
    """One verb through the real parser, straight to its handler -- not main(), which reconfigures the console and
    records the argv in the deploy ledger's process-wide slot."""
    from ff9mapkit import cli
    args = cli.build_parser().parse_args(argv)
    return args.func(args)


def _said(out) -> list[str]:
    return [ln for ln in out.splitlines() if ln.strip().startswith(WORD.strip())]


def test_world_mesh_build_says_its_two_problems_in_words(tmp_path, monkeypatch, capsys):
    """world-mesh-build's degenerate-triangle and replaced-stock-mesh notes (printed to the Output console when the
    Workspace runs the job) lead with the word, and nothing the verb prints holds an emoji-class character. The writer
    is a stand-in: nothing is read or deployed."""
    from ff9mapkit.world import blendio
    info = {"into_block": (5, 5), "idall": 59, "verts": 3, "tris": 1, "dest": str(tmp_path / "out.ff9mesh"),
            "degenerate_tris": 2, "replaced_stock_tris": 40}
    monkeypatch.setattr(blendio, "build_from_obj", lambda *a, **k: dict(info))
    rc = _run(["world-mesh-build", str(tmp_path / "x.obj"), "--into-block", "5", "5",
               "--mod-folder", str(tmp_path / "mod")])
    out = capsys.readouterr().out
    assert rc == 0, out
    said = _said(out)
    assert len(said) == 2, out
    assert "2 DEGENERATE (zero-area) triangle(s)" in said[0] and "REPLACED the block's stock object mesh" in said[1]
    assert all(ln.startswith("  " + WORD) for ln in said), said
    assert not _no_emoji(out), f"world-mesh-build printed {_no_emoji(out)}:\n{out}"


def test_world_atlas_add_tile_says_a_third_party_base_in_words(tmp_path, monkeypatch, capsys):
    from ff9mapkit.world import atlas
    monkeypatch.setattr(atlas, "make_test_tile", lambda size: None)
    monkeypatch.setattr(atlas, "add_tile", lambda *a, **k: {
        "uv_rect": (0.1, 0.2, 0.3, 0.4), "box": (0, 0, 48, 48), "dest": str(tmp_path / "atlas.png"),
        "third_party": True, "source_path": "MoguriMain/atlas.png"})
    rc = _run(["world-atlas-add-tile", "--mod-folder", str(tmp_path / "mod")])
    out = capsys.readouterr().out
    assert rc == 0, out
    said = _said(out)
    assert len(said) == 1 and said[0].startswith("  " + WORD + "THIRD-PARTY BASE"), out
    assert not _no_emoji(out), f"world-atlas-add-tile printed {_no_emoji(out)}:\n{out}"


def _print_sites(path):
    """``(line, character)`` of every emoji-class character in a ``print(...)`` call's string literals."""
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "print":
            for sub in ast.walk(node):
                if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                    out += [(sub.lineno, f"U+{ord(c):04X}") for c in sub.value if gc.is_emoji_class(ord(c))]
    return out


def _help_lines(path):
    """The source lines a ``help=`` keyword's value spans."""
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    lines = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.keyword) and node.arg == "help":
            lines.update(range(node.value.lineno, node.value.end_lineno + 1))
    return lines


def test_no_cli_print_holds_an_emoji_and_only_argparse_help_is_left():
    """No ``print`` in cli.py holds an emoji-class character, and the census finds no site in cli.py outside an
    argparse ``help=`` text (left alone by this row's scope: the integrator decides those)."""
    cli_py = gc.PKG / "cli.py"
    assert not _print_sites(cli_py), _print_sites(cli_py)
    helps = _help_lines(cli_py)
    rest = [str(s) for s in gc.emoji_sites(["cli.py"]) if s.line not in helps]
    assert not rest, "an emoji-class character in cli.py output that is not argparse help:\n" + "\n".join(rest)


def test_the_census_finds_no_site_in_the_library_modules():
    """The M5 scanner itself, over the lane's two describe() modules: zero output sites."""
    assert gc.emoji_sites(["world/pointinfo.py", "models/deployed.py"]) == []


# ================================================================================ THE CALL SITE: the World tab's strip
@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6", reason="GUI extra not installed")
    pytest.importorskip("numpy")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    """THE GC-CHILD LAW's teardown half: widgets die here, never in a forced GC pass mid-test."""
    yield
    qt_drain()


def _world_doc(app, tmp_path, monkeypatch, theme="dark"):
    """A WorldDoc on the app sheet, its 3D page up, its point read answered from ``facts[0]`` (no install read)."""
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    from ff9mapkit.editor.theme import derive, pick_palette
    from ff9mapkit.workspace import style
    from ff9mapkit.workspace.worlddoc import WorldDoc
    from ff9mapkit.world import render as R
    pal = dict(derive(dict(pick_palette(theme))))      # (the derived tokens: warn_text)
    host = QWidget()
    host.setStyleSheet(style.qss(pal, "comfortable", 100))
    host.resize(1100, 700)
    doc = WorldDoc(pal, game_path_fn=lambda: tmp_path)
    QVBoxLayout(host).addWidget(doc)
    doc._census, doc._game = SimpleNamespace(root=tmp_path / "FF9CustomMap-world"), tmp_path
    doc._stack.setCurrentWidget(doc._atlas_page)        # the page a loaded folder shows (the strip under the views)
    doc.set_view_mode("3d", sync=True)
    doc._view3d.site = R.RenderSite(cells=(), game=tmp_path, mod_root=tmp_path / "FF9CustomMap-world")
    facts = [_facts()]
    monkeypatch.setattr(PI, "point_info", lambda site, wx, wz, **_k: facts[0])
    host.show()
    _pump(app)
    return host, doc, facts, pal


def _pump(app, n=4):
    for _ in range(n):
        app.processEvents()


def _pick(app, doc):
    doc._on_pick(((100.5, 5.0, -70.25), "Terrain"), sync=True)
    _pump(app)


def _mark_px(host, lab, ink):
    """Pixels near ``ink`` in the mark's box [0, icon px) of ``lab`` as drawn inside ``host`` -- after proving the box
    is the mark's: its room is reserved, and the air between it and the words holds no ink."""
    from PySide6.QtCore import QPoint, QRect
    from PySide6.QtGui import QColor, QImage

    from ff9mapkit.workspace import icons, widgets
    img = host.grab(QRect(lab.mapTo(host, QPoint(0, 0)), lab.size())).toImage()
    img = img.convertToFormat(QImage.Format.Format_RGB32)
    d = img.devicePixelRatio()
    px, room = icons.text_icon_px(lab.font()), widgets.mark_room(lab)
    q = QColor(ink)

    def near(x0, x1):
        n = 0
        for y in range(img.height()):
            for x in range(max(0, int(x0)), min(img.width(), int(x1))):
                c = img.pixelColor(x, y)
                n += abs(c.red() - q.red()) + abs(c.green() - q.green()) + abs(c.blue() - q.blue()) <= 90
        return n
    assert room > px, f"no mark room on {lab.text()!r} (room {room}, mark {px})"
    assert near((px + 1) * d, (room - 1) * d) == 0, "ink in the mark's air: the words do not start right of it"
    return near(0, px * d)


def test_the_world_strip_wears_the_mark_when_a_point_line_is_a_warning(app, tmp_path, monkeypatch):
    """THE CALL SITE spends M2: a pick whose facts hold a problem turns the strip's parts line to the warn state -- the
    alert-warn mark painted before its first line in the words' own ink (warn_text), "Warning" said to a screen reader
    -- and the warning LEADS the line, so the mark sits before the words that explain it (not before "Files from")."""
    from ff9mapkit.workspace import widgets
    host, doc, facts, pal = _world_doc(app, tmp_path, monkeypatch)
    facts[0] = _facts(hidden=[("Terrain", "FF9CustomMap")], sheets=((5.0, "Terrain", 0), (0.0, "Sea4", 57)))
    _pick(app, doc)
    parts = doc.sel_parts
    assert parts.text().startswith(WORD + "In game Terrain comes from FF9CustomMap"), parts.text()
    assert "Also on this vertical" in parts.text() and "Files from" in parts.text()   # the rest follows it
    assert parts.property("state") == "warn" and parts.accessibleDescription() == "Warning"
    assert widgets.mark_room(parts) > 0
    assert not _no_emoji(parts.text()) and not _no_emoji(doc.sel_facts.text())
    assert _mark_px(host, parts, pal["warn_text"]) >= 12, "the strip is warn but no alert-warn mark was painted"


def test_the_world_strips_mark_goes_with_its_warning(app, tmp_path, monkeypatch):
    """The mark is the warning's, not the strip's: a clean point after a warned one clears it (state, room, the spoken
    word), and so does a click on sky -- whose path never passes the block selection that resets the strip."""
    from ff9mapkit.workspace import widgets
    host, doc, facts, _pal = _world_doc(app, tmp_path, monkeypatch)
    facts[0] = _facts(missing=["FF9CustomMap-lab"])
    _pick(app, doc)
    assert doc.sel_parts.property("state") == "warn" and widgets.mark_room(doc.sel_parts) > 0
    facts[0] = _facts()
    _pick(app, doc)
    assert doc.sel_parts.property("state") in ("", None) and widgets.mark_room(doc.sel_parts) == 0
    assert doc.sel_parts.accessibleDescription() == "" and "Files from" in doc.sel_parts.text()
    facts[0] = _facts(refused=[("Terrain", "FF9CustomMap", "version 0")])
    _pick(app, doc)
    assert widgets.mark_room(doc.sel_parts) > 0
    doc._on_pick(None)                                   # a click on sky: the point and its warning go
    _pump(app)
    assert doc.sel_title.text() == "Sky"
    assert doc.sel_parts.property("state") in ("", None) and widgets.mark_room(doc.sel_parts) == 0
    assert doc.sel_parts.accessibleDescription() == ""
