"""Fences for the no-emoji pass's LIBRARY lane (row C4): the kit's own text that reaches the Workspace says a problem in
WORDS, never with the warning-sign pictogram.

THE OWNER'S RULE (memory feedback-no-emoji-glyphs-svg-icons): a character Windows draws from Segoe UI Emoji -- U+26A0
above all -- paints as a COLOUR BITMAP deaf to the app's ink. Three library modules held it in text the Workspace
shows AND the terminal prints, so a picture is not available to them: the line is the same string on both surfaces.
Each now leads its problem with the word "Warning:" (one wording across the three):

* ``world/pointinfo.py`` ``describe()`` -- the World tab's 3D pick strip (worlddoc ``_finish_point``). Its five problem
  lines start with ``pointinfo.WARNING``; ``pointinfo.is_warning`` reads a line's kind from that word. THE CALL SITE
  (worlddoc) spends it: the warnings go on the strip's own WARNINGS line (``sel_warn``, between the facts and the
  parts), which wears the state's mark (M2, ``widgets.set_state``: alert-warn in the words' ink); the parts line
  keeps only plain facts in the caption's ink (review: when the whole parts line took the state, "Files from",
  "Last written by" and the landmark were drawn in warn ink after the mark and read as the warning). The line goes
  with its warning (a clean point, a click on sky, a block selection).
* ``models/deployed.py`` ``describe()`` -- the Models tab's deployed list and the revert prompt, and the CLI listing.
  The problem LEADS the line (review: at the end of a long one-line row it ran past the list's edge at 150%, the
  word "Warning" too), and the Models tab's row carries the whole line as its tooltip.
* ``cli.py`` -- the three ``print`` lines (world-mesh-build's degenerate / replaced-stock notes, world-atlas-add-tile's
  third-party base) that reach the Output console when the Workspace runs those jobs.

The census's allow-list (tests/test_gui_no_emoji.py ``ALLOWED``) no longer names any of the nine sites fixed here --
a fence below holds the lane's files to it exactly.

The row left argparse ``help=`` text alone (no Workspace surface shows it), but the integration of the pass reworded
the last site -- world-entrance's ``--building-idall`` help now says "Warning: NEEDED ..." -- and emptied the
allow-list, so a fence below pins that this lane's three files hold NO emoji-class site and the list names none.

Nothing touches the developer's machine: the game is an empty tmp folder with the fall-through closed, prefs live in
tmp, a world draft asked for with no root of its own lands in tmp (never the kit's cache, the owner's real drafts in
the MAIN repo), the CLI verbs run with their writers swapped for stand-ins, and the World tab answers its pick from a
fixed record (no install read).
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
    from ff9mapkit.world import draft as world_draft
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
    # a WorldDoc built with no drafts root (``_world_doc``) asks world.draft for one; its 3D page's RecipeBar then
    # refreshes AND settles that draft -- takes its hold, cancels an open edit, clears or re-runs an owed promote
    drafts = tmp_path_factory.mktemp("world-drafts")
    monkeypatch.setattr(world_draft, "drafts_dir", lambda: drafts)
    return game


def test_no_test_here_finds_the_real_install(_no_real_install):
    from ff9mapkit import config
    assert Path(config.find_game_path()) == _no_real_install


def test_no_test_here_reads_the_real_world_drafts(_no_real_install, tmp_path_factory):
    """A WorldDoc built with no drafts root asks world.draft for one: that fell through to
    provision.cache_dir()/world-drafts -- the checkout's kit cache, the owner's real drafts when run in the MAIN repo."""
    from ff9mapkit import provision
    from ff9mapkit.world import draft as D
    p = D.draft_path(Path("FF9CustomMap-world"))
    assert Path(tmp_path_factory.getbasetemp()) in p.parents, p
    assert Path(provision.cache_dir()) not in p.parents, p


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


def test_a_deployed_rows_problem_is_said_in_words_and_leads_the_line():
    """The Models tab's deployed row (and the CLI listing, and the revert prompt) says an unregistered mint's problem
    as "Warning: no 3DModel line ..." -- no pictogram -- and says it FIRST: the row is one line in a list that scrolls
    sideways, and at the end of a long row the problem (the word "Warning" too) ran past the list's edge at 150%
    (review, measured natively). The entry's identity follows it. A registered mint says nothing of the kind."""
    row = deployed.describe(_entry())
    assert row.startswith(f"{WORD}no 3DModel line"), f"the problem does not lead the deployed row: {row!r}"
    assert "won't register" in row and "minted model — GEO_NPC_F9_SMK (id 6001), 2 file(s), 4 KB" in row, row
    assert not _no_emoji(row), f"an emoji-class character in the deployed row: {_no_emoji(row)} in {row!r}"
    ok = deployed.describe(_entry(registered=True))
    assert WORD.strip() not in ok and "won't register" not in ok, ok
    assert ok.startswith("minted model — GEO_NPC_F9_SMK"), ok


@pytest.fixture
def _no_real_cache(tmp_path, monkeypatch):
    """The model thumbs / clip cache is a tmp folder (the narrow accessor, never FF9MAPKIT_DATA's two meanings)."""
    from ff9mapkit import provision
    cache = tmp_path / "cache"
    cache.mkdir()
    monkeypatch.setattr(provision, "cache_dir", lambda: cache)
    return cache


def test_the_models_tabs_deployed_row_leads_with_its_problem_and_shows_it_whole_on_hover(app, tmp_path,
                                                                                       _no_real_cache):
    """THE CALL SITE (modelsdoc.on_deployed_refresh): a tmp mod folder holding one minted model with no 3DModel line
    lists ONE row whose text starts with the problem's word, and whose tooltip is the whole line -- the row is one
    line in a sideways-scrolling list, so at the larger text sizes its end is past the list's edge. Every row carries
    its line: a registered entry too."""
    from tests.test_anim_preview import _StubAnimFrames, _StubThumbs   # the full service surfaces, no worker

    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.modelsdoc import ModelsDoc
    mod = tmp_path / "mod"
    loose = mod / "StreamingAssets" / "Assets" / "Resources" / "Models" / "2"
    (loose / "7000").mkdir(parents=True)
    (loose / "7000" / "7000.fbx").write_bytes(b"x" * 3000)         # a mint: no catalog row, no 3DModel line
    (loose / "8").mkdir()
    (loose / "8" / "8.fbx").write_bytes(b"x")                       # a real model's override: nothing wrong
    doc = ModelsDoc(pick_palette("dark"), ".", run=lambda *a, **k: True, model_thumbs=_StubThumbs(),
                    anim_frames=_StubAnimFrames())
    doc.mdl_mod.setText(str(mod))
    doc.on_deployed_refresh()
    rows = [doc.dep_list.item(i) for i in range(doc.dep_list.count())]
    assert len(rows) == 2, [r.text() for r in rows]
    warned = [r for r in rows if WORD.strip() in r.text()]
    assert len(warned) == 1 and warned[0].text().startswith(WORD + "no 3DModel line"), [r.text() for r in rows]
    assert "(id 7000)" in warned[0].text()
    for r in rows:
        assert r.toolTip() == r.text(), f"the row's whole line is not its tooltip: {r.toolTip()!r} vs {r.text()!r}"
        assert not _no_emoji(r.text())


def test_the_census_allow_list_names_none_of_this_lanes_fixed_sites():
    """The census's allow-list is a CEILING each lane lowers in its own commit: tests/test_gui_no_emoji.py ``ALLOWED``
    names no site of pointinfo / deployed / cli.py -- for this lane's three files it is exact (nothing over it,
    nothing stale). The argparse help this row left was the last entry; the pass's integration reworded it ("Warning:
    NEEDED ...") and emptied the list, so these files hold no emoji-class site at all."""
    from tests import test_gui_no_emoji as census
    lane = ("cli.py", "models/deployed.py", "world/pointinfo.py")
    allowed = [k for k in census.ALLOWED if k[0] in lane]
    sites = gc.emoji_sites(list(lane))
    assert gc.over_allowance(sites, allowed) == []
    assert gc.stale(sites, allowed) == [], "fixed sites still allowed -- delete them from ALLOWED"
    assert allowed == [], allowed
    assert sites == [], sites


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


def _grab(host, lab):
    """``lab`` as drawn inside ``host`` (its sheet, its ground), as RGB32, and the image's device ratio."""
    from PySide6.QtCore import QPoint, QRect
    from PySide6.QtGui import QImage
    img = host.grab(QRect(lab.mapTo(host, QPoint(0, 0)), lab.size())).toImage()
    return img.convertToFormat(QImage.Format.Format_RGB32), img.devicePixelRatio()


def _near(img, ink, x0=0, x1=None) -> int:
    """Pixels of ``img`` within 90 (summed RGB distance) of ``ink`` in the columns [x0, x1)."""
    from PySide6.QtGui import QColor
    q = QColor(ink)
    x1 = img.width() if x1 is None else x1
    n = 0
    for y in range(img.height()):
        for x in range(max(0, int(x0)), min(img.width(), int(x1))):
            c = img.pixelColor(x, y)
            n += abs(c.red() - q.red()) + abs(c.green() - q.green()) + abs(c.blue() - q.blue()) <= 90
    return n


def _mark_px(host, lab, ink):
    """Pixels near ``ink`` in the mark's box [0, icon px) of ``lab`` as drawn inside ``host`` -- after proving the box
    is the mark's: its room is reserved, and the air between it and the words holds no ink."""
    from ff9mapkit.workspace import icons, widgets
    img, d = _grab(host, lab)
    px, room = icons.text_icon_px(lab.font()), widgets.mark_room(lab)
    assert room > px, f"no mark room on {lab.text()!r} (room {room}, mark {px})"
    assert _near(img, ink, (px + 1) * d, (room - 1) * d) == 0, "ink in the mark's air: the words do not start right of it"
    return _near(img, ink, 0, px * d)


def _ink_gap(a, b) -> int:
    from PySide6.QtGui import QColor
    p, q = QColor(a), QColor(b)
    return abs(p.red() - q.red()) + abs(p.green() - q.green()) + abs(p.blue() - q.blue())


def test_the_world_strips_warning_has_its_own_marked_line_and_the_facts_keep_the_caption_ink(app, tmp_path,
                                                                                            monkeypatch):
    """THE CALL SITE spends M2 on the WARNINGS, not on the facts beside them (review: when the whole parts line took
    the warn state, "Files from", "Last written by" and the landmark were drawn in warn ink after the mark, and read
    as part of the warning). A pick whose facts hold a problem shows it on the strip's warnings line, between the
    facts and the parts: warn state, the alert-warn mark painted before it in its own ink (warn_text), "Warning" said
    to a screen reader. The parts line under it holds the plain facts, unmarked, and its words are drawn in the
    caption's ink -- measured from the pixels: not one is near warn_text."""
    from ff9mapkit.workspace import widgets
    host, doc, facts, pal = _world_doc(app, tmp_path, monkeypatch)
    assert _ink_gap(pal["warn_text"], pal["muted"]) > 2 * 90, "premise: the two inks are told apart at this tolerance"
    facts[0] = _facts(hidden=[("Terrain", "FF9CustomMap")], sheets=((5.0, "Terrain", 0), (0.0, "Sea4", 57)))
    _pick(app, doc)
    warn, parts = doc.sel_warn, doc.sel_parts
    assert warn.isVisible() and warn.text().startswith(WORD + "In game Terrain comes from FF9CustomMap"), warn.text()
    assert warn.property("state") == "warn" and warn.accessibleDescription() == "Warning"
    assert _mark_px(host, warn, pal["warn_text"]) >= 12, "the warnings line is warn but no alert-warn mark was painted"
    assert doc.sel_facts.y() < warn.y() < parts.y(), "the warnings line sits between the facts and the parts"
    said = parts.text()
    assert "Also on this vertical" in said and "Files from" in said and "Nearest landmark" in said, said
    assert WORD.strip() not in said, f"a warning on the parts line: {said!r}"
    assert parts.property("state") in ("", None) and widgets.mark_room(parts) == 0
    assert parts.accessibleDescription() == ""
    img, _d = _grab(host, parts)
    assert _near(img, pal["muted"]) >= 30, "premise: the parts line's words were drawn (in the caption ink)"
    assert _near(img, pal["warn_text"]) == 0, "the parts line's plain facts are drawn in warn ink"
    assert not _no_emoji(warn.text() + parts.text() + doc.sel_facts.text())


def test_the_world_strips_warnings_line_goes_with_its_warning(app, tmp_path, monkeypatch):
    """The warnings line is the warning's: a clean point after a warned one puts it away (hidden, state cleared, no
    mark, nothing spoken), and so do a click on sky -- whose path never passes the block selection -- and a block
    selection on the chart. A second warned point shows it again."""
    from ff9mapkit.workspace import widgets
    host, doc, facts, _pal = _world_doc(app, tmp_path, monkeypatch)

    def gone():
        w = doc.sel_warn
        return (not w.isVisible() and w.text() == "" and w.property("state") in ("", None)
                and widgets.mark_room(w) == 0 and w.accessibleDescription() == "")

    assert gone(), "a fresh strip shows no warnings line"
    facts[0] = _facts(missing=["FF9CustomMap-lab"])
    _pick(app, doc)
    assert doc.sel_warn.isVisible() and widgets.mark_room(doc.sel_warn) > 0
    assert "FF9CustomMap-lab is not in Memoria.ini's FolderNames" in doc.sel_warn.text()
    facts[0] = _facts()
    _pick(app, doc)
    assert gone() and "Files from" in doc.sel_parts.text()
    facts[0] = _facts(refused=[("Terrain", "FF9CustomMap", "version 0")])
    _pick(app, doc)
    assert doc.sel_warn.isVisible()
    doc._on_pick(None)                                   # a click on sky: the point and its warning go
    _pump(app)
    assert doc.sel_title.text() == "Sky" and gone()
    _pick(app, doc)
    assert doc.sel_warn.isVisible()
    doc._on_select(None)                                 # a chart selection ends the 3D pick, and its warning
    _pump(app)
    assert gone()
