"""Fences for GUI-audit batch 8, lane shell_docs: the shell's last open rows and the leftovers the batch 6 and
7 reviews deferred. Each was proven to FAIL with its fix undone.

* J1 -- opening a journey left the last field's Inspector card (its name, its rows, its copy-path link), its
  room map, the Editor's room beside the overview and the crumb trail down to an NPC on screen. The hub is
  where you are now: the card is the empty state, the map and the room are gone, the crumb names the hub.
* J2 -- the tree filter's text survived a populate (a campaign, a journey, a loose field), a lazy expand and
  a rebuilt subtree, and was never run over the new rows: the box said one thing, the tree showed another.
* J3 -- a "needs definition" tree row and an edit row's "(unsaved)" tail were drawn in raw ``warn`` -- a hue,
  3.1-4.3:1 as text in three palettes -- and baked at mount. They take ``warn_text`` now, which clears 4.5 on
  the ground each lands on in EVERY palette (read from the tokens, the real number per palette), and a live
  theme switch re-applies it.
* J4 -- the Camera panel answered neither Enter nor Ctrl+S, and Apply only staged. Enter applies through the
  button's own guarded apply; Ctrl+S (the real shortcut) applies and saves, refusing a bad value and a
  bundled example without writing.
* J5 -- a reload from disk and the Editor's Remove cutscene threw the Cutscene tab's unapplied typing away
  with no word. A reload the typing cannot survive waits and says why (the undo guard, ``_cutscene_drops``);
  Trace's own "Regenerated on disk" question and Remove's confirm name the typing, so a Yes is consent.
* J6 -- Shared flags on a campaign nothing may write (a bundled example) opened the editor and then wrote the
  file anyway. It is said BEFORE the editor opens, and refused again AT the write.
* J7 -- New Field over a FILE named like the room closed the dialog, then failed with raw "[WinError 183]".
  The planner refuses it inside the dialog, on the Name box, naming the file.
* J8 -- every Info Hub open left a CatalogLibrary parented to the window for the session. It is freed.

The adversarial review of those fixes found, and these fence:

* J2 -- a field the filter found expanded to nothing (a match now keeps its own rows); the 'loading…'
  placeholder matched a filter such as 'a' or 'in', built every member at once and nested the filter once
  per member (it is never a match now, and never expands its row); and a landing on a row the filter hid
  (Add, Define, a redo, a project's entry) selected a hidden row, so its form never mounted (the navigator
  shows a row the program makes current, and the filter keeps it shown).
* J4 -- Enter on the value the field already holds put the unsaved dot up; Ctrl+S on it rewrote the file.
* J5 -- a reload, a Trace regenerate or a delete of ANOTHER field was refused, or asked about, for the
  Cutscene tab's typing; and a save whose reload waits for that typing reported "kept your edits".

Nothing here reaches the developer's machine: every file is under ``tmp_path``; the prefs store is pinned;
every install lookup lands on an empty tmp game folder with the fall-through closed (proven by
``test_no_test_here_finds_the_real_install``); the battle index reads and writes a tmp cache. A dialog that
runs modally past the ``Workspace._run_dialog`` seam is rejected by a watchdog and FAILS the test, never
hangs it. Widgets are drained deterministically (THE GC-CHILD LAW).
"""
from __future__ import annotations

import os
import re
import time
import tomllib
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6", reason="GUI extra not installed")

from PySide6.QtCore import QCoreApplication, QEvent, QTimer               # noqa: E402
from PySide6.QtGui import QKeySequence, QShortcut                         # noqa: E402
from PySide6.QtWidgets import (QApplication, QDialog, QDialogButtonBox,   # noqa: E402
                               QFormLayout, QLabel, QLineEdit)

from ff9mapkit import campaign as C                                       # noqa: E402
from ff9mapkit import prefs                                               # noqa: E402
from ff9mapkit.editor import breadcrumb as bc                             # noqa: E402
from ff9mapkit.editor.theme import THEMES, _contrast, derive, pick_palette  # noqa: E402
from ff9mapkit.workspace import anim, shell                               # noqa: E402

_SCENES = """
[[cutscene]]
actors = ["Cid"]
requires_scenario = 100
steps = [
  { say = "First line.", speaker = "Cid" },
  { wait = 30 },
]

[[cutscene]]
requires_scenario = 300
steps = [
  { say = "Dusk falls over the glen." },
  { wait = 30 },
]
"""


def _toml(name, fid, *, scenes=True):
    return (f'[field]\nid = {fid}\nname = "{name}"\narea = 11\n\n[camera]\nborrow = "c.bgx"\n\n'
            '[player]\nspawn = [0, 0]\n\n[[npc]]\nname = "Cid"\nmodel = "GEO_SUB_F0_CID"\n'
            'pos = [0, 400]\n' + (_SCENES if scenes else ""))


_HUB = ('[hub]\nname = "TestHub"\nid = 4600\nborrow_bg = "N11_HUT"\n\n'
        '[[journey]]\nid = "intro"\nname = "Intro"\nentry = 4100\n\n'
        '[[journey]]\nid = "other"\nname = "Other"\nentry = 4101\n')


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_real_install(tmp_path_factory, monkeypatch):
    """NEVER THE REAL INSTALL: a Workspace looks for the game while it builds (the Build tab's deployed list,
    the Co-op card, the Models card, the health probe). Every lookup lands on an EMPTY tmp game folder (made
    first: find_game_path trusts a path only when it exists), the fall-through (user config, registry,
    Steam, the default path) is closed, the mod-folder probe answers "no game", and the undo cache and the
    deploy-target probe answer from tmp / the stock folder."""
    from ff9mapkit import config
    from ff9mapkit.editor import jobs
    game = tmp_path_factory.mktemp("game")
    monkeypatch.setenv("FF9_GAME_PATH", str(game))
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, probe, lambda: [])
    monkeypatch.setattr(jobs, "detect_game_mod", lambda repo_root=None: None)
    monkeypatch.setattr(jobs, "detect_deploy_target", lambda repo_root=None: ("FF9CustomMap", None))
    scroll = tmp_path_factory.mktemp("scroll_out")
    monkeypatch.setattr(jobs, "scroll_out_dir", lambda repo_root: scroll)
    return game, scroll


def test_no_test_here_finds_the_real_install(app, _no_real_install):
    from ff9mapkit import config
    from ff9mapkit.editor import jobs
    game, scroll = _no_real_install
    assert config.find_game_path(None) == game.resolve()
    assert jobs.detect_deploy_target(None) == ("FF9CustomMap", None)
    assert jobs.scroll_out_dir(None) == scroll


@pytest.fixture(autouse=True)
def _no_modal_past_the_seam(app):
    """A dialog that runs MODALLY hangs a test: every dialog these fences open goes through the
    ``Workspace._run_dialog`` instance seam. A modal widget seen on a tick is rejected (the test goes on)
    and the test FAILS, naming it -- so a fix undone back to a bare ``exec()`` fails instead of hanging."""
    seen = []

    def _tick():
        w = QApplication.activeModalWidget()
        if w is None:
            return
        seen.append(w.windowTitle() or type(w).__name__)
        if isinstance(w, QDialog):
            w.reject()
        else:
            w.close()

    timer = QTimer()
    timer.setInterval(1500)
    timer.timeout.connect(_tick)
    timer.start()
    yield
    timer.stop()
    if seen:
        pytest.fail(f"a dialog ran MODALLY past Workspace._run_dialog ({', '.join(seen)}) -- the watchdog "
                    "rejected it; without it this test would have hung", pytrace=False)


@pytest.fixture(autouse=True)
def _teardown(qt_drain):
    """THE GC-CHILD LAW: widgets die parked, never under a forced GC pass."""
    yield
    for w in QApplication.topLevelWidgets():
        try:
            t = getattr(w, "_restage_timer", None)
            if t is not None:
                t.stop()
        except RuntimeError:
            pass
    qt_drain()


def _make_win(tmp_path, monkeypatch, theme="dark"):
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    anim.set_enabled(False)
    w = shell.Workspace(pick_palette(theme))
    w._last_new_dir = str(tmp_path)               # the New pickers start here, never in the repo
    return w


@pytest.fixture
def win(app, tmp_path, monkeypatch):
    w = _make_win(tmp_path, monkeypatch)
    yield w
    w.hide()


def _pump(n=4):
    for _ in range(n):
        QApplication.processEvents()


def _campaign_root(tmp_path, folder="demo", name="Demo", names=("GLADE", "TRAIL")):
    """A campaign of ``names`` (the first is the entry; GLADE and TRAIL by default), each with Cid and the
    two-scene dispatch."""
    root = tmp_path / folder
    root.mkdir()
    mem = [C.Member(100 + i, 30100 + i, nm, "borrow", 11, "", f"{nm}/{nm}.field.toml", False)
           for i, nm in enumerate(names)]
    plan = C.CampaignPlan(name=name, mod_folder="M", id_base=30100, flag_base=C.FIRST_SAFE_FLAG,
                          flags_per_field=64, entry_name=names[0], entry_entrance=0,
                          members=mem, edges=[], seams=[])
    (root / "campaign.toml").write_text(C.render_campaign_toml(plan), encoding="utf-8")
    for i, nm in enumerate(names):
        (root / nm).mkdir()
        (root / nm / f"{nm}.field.toml").write_text(_toml(nm, 30100 + i), encoding="utf-8")
    return root / "campaign.toml"


def _loose(tmp_path, *, scene=None):
    """A loose field GLEN (Cid placed), with an optional sibling scene.toml."""
    d = tmp_path / "GLEN"
    d.mkdir()
    p = d / "GLEN.field.toml"
    p.write_text(_toml("GLEN", 30998), encoding="utf-8")
    if scene is not None:
        (d / "GLEN.scene.toml").write_text(scene, encoding="utf-8")
    return p


def _visible_rows(item):
    out = []
    for i in range(item.childCount()):
        c = item.child(i)
        if not c.isHidden():
            out.append(c.text(0))
    return out


# ============================================================ J1: opening a journey leaves nothing of the field
@pytest.mark.parametrize("picked", ["field", "npc"])
def test_opening_a_journey_leaves_nothing_of_the_last_field(win, app, tmp_path, picked):
    hub = tmp_path / "journeys.toml"
    hub.write_text(_HUB, encoding="utf-8")
    assert win.open_campaign(_campaign_root(tmp_path))
    win.tabs.setCurrentWidget(win.editor_page)
    mi = win._member_items["GLADE"]
    mi.setExpanded(True)
    row = mi if picked == "field" else win._object_item("GLADE", "npc:0")
    win.tree.setCurrentItem(row)
    _pump()
    # the premise: the field's card is up -- else the fence measures nothing
    assert win.insp_title.text() == ("GLADE" if picked == "field" else row.text(0))
    if picked == "field":
        assert win._inspect_path and win._inspect_path.endswith("GLADE.field.toml"), win._inspect_path
        assert "GLADE" in win.insp_body.toolTip(), "premise: hovering the card names the field's file"
    else:
        assert not win.insp_sketch.isHidden(), "premise: the NPC's room map is up"
        assert any(c.level == bc.OBJECT for c in win.crumb._crumbs), win.crumb._crumbs
    assert win.editor_room.isVisibleTo(win), "premise: the Editor's room shows GLADE beside the form"

    assert win.open_journey(hub)
    _pump()
    assert win.insp_title.text() == "Inspector", f"the card still names {win.insp_title.text()!r}"
    body = win.insp_body.text()
    assert "GLADE" not in body and "copy" not in body, f"the last field's card is still up: {body!r}"
    assert body == win._insp_empty_text(), "the Inspector is not in its empty state"
    assert win._inspect_path is None, "the copy-path link still copies the closed field's file"
    assert win.insp_body.toolTip() == "", f"hovering the empty card shows {win.insp_body.toolTip()!r}"
    win._copy_inspect_path("copy")
    assert "GLADE" not in QApplication.clipboard().text()
    assert win.insp_sketch.isHidden() and not win._sketch_wanted, "the last field's room map stayed up"
    assert not win.editor_room.isVisibleTo(win), "the Editor's room still shows GLADE beside the overview"
    crumbs = win.crumb._crumbs
    assert [c.level for c in crumbs] == [bc.HUB] and crumbs[0].label == "TestHub", crumbs
    assert win.crumb._chip.text() == "HUB"


# ============================================================ J2: the tree filter holds over new rows
def _type_filter(win, text):
    win.tree_filter.setText(text)
    _pump(2)


def _calls(win, name):
    """Count calls of ``win.<name>`` and how deep they nest. An INSTANCE attribute: the shell's own
    ``self.<name>(...)`` calls go through it (the signal connections made at construction do not)."""
    real = getattr(win, name)
    rec = {"calls": 0, "depth": 0, "max": 0}

    def wrap(*a, **k):
        rec["calls"] += 1
        rec["depth"] += 1
        rec["max"] = max(rec["max"], rec["depth"])
        try:
            return real(*a, **k)
        finally:
            rec["depth"] -= 1
    setattr(win, name, wrap)
    return rec


def _kind(win, item):
    return (win._payload(item) or (None,))[0]


@pytest.mark.parametrize("what", ["campaign", "journey", "field"])
def test_a_typed_filter_holds_over_a_freshly_populated_tree(win, tmp_path, what):
    """The filter runs over the new rows. The one row it does not hide is the row the open lands on (a
    campaign's entry, a loose field): its form is mounted beside the tree, so it stays shown."""
    _type_filter(win, "TRAIL" if what == "campaign" else "Intro" if what == "journey" else "zzz")
    if what == "campaign":
        assert win.open_campaign(_campaign_root(tmp_path, names=("GLADE", "TRAIL", "CAVE")))
        camp = win._member_items["GLADE"].parent()
        assert win.tree.currentItem() is win._member_items["GLADE"], "premise: the open lands on the entry"
        assert _visible_rows(camp) == ["GLADE", "TRAIL"], _visible_rows(camp)
    elif what == "journey":
        hub = tmp_path / "journeys.toml"
        hub.write_text(_HUB, encoding="utf-8")
        assert win.open_journey(hub)
        jset = win.tree.topLevelItem(0)
        assert not jset.isHidden(), "the hub row is the match's ancestor: it stays"
        assert _visible_rows(jset) == ["Intro"], _visible_rows(jset)
    else:
        assert win.open_field(_loose(tmp_path))
        glen = win._member_items["GLEN"]
        assert glen.childCount() > 3, "premise: the open built the field's rows"
        assert _visible_rows(glen) == [], f"rows that do not match 'zzz': {_visible_rows(glen)}"
        assert not glen.isHidden() and win.tree.currentItem() is glen
        assert (win._save_ctx or {}).get("member") == "GLEN", "the field's form did not mount"


@pytest.mark.parametrize("how", ["expand", "open"])
def test_a_match_keeps_its_own_rows(win, tmp_path, how):
    """Find a field by name, then open it: its rows show. The filter used to hide them once it ran over
    rows built on expand -- the field a filter found expanded to nothing."""
    if how == "expand":
        assert win.open_campaign(_campaign_root(tmp_path))
        _type_filter(win, "TRAIL")
        mi = win._member_items["TRAIL"]
        mi.setExpanded(True)                                   # the lazy load, under the filter
    else:
        _type_filter(win, "GLEN")
        assert win.open_field(_loose(tmp_path))
        mi = win._member_items["GLEN"]
    _pump(2)
    every = [mi.child(i).text(0) for i in range(mi.childCount())]
    assert len(every) > 3 and not mi.isHidden(), every
    assert _visible_rows(mi) == every, f"a matching field shows {_visible_rows(mi)} of {every}"


def test_a_filter_that_reads_into_loading_builds_nothing_and_never_nests(win, tmp_path):
    """'a' is a substring of the placeholder's 'loading…': it matched, the walk expanded the member, the
    expand built it and ran the filter again from the top -- every member built at once, the filter nested
    once per member (Python's recursion limit on a large campaign)."""
    names = tuple(f"M{i:03d}" for i in range(12))
    loads = _calls(win, "_load_objects")
    walks = _calls(win, "_filter_tree")
    _type_filter(win, "a")
    assert win.open_campaign(_campaign_root(tmp_path, names=names))
    _pump(2)
    assert loads["calls"] == 0, f"a filter matching 'loading…' built {loads['calls']} member(s) at once"
    assert walks["calls"] >= 1, "premise: the populate ran the filter"
    assert walks["max"] == 1, f"the filter nested {walks['max']} deep"
    for nm in names:
        mi = win._member_items[nm]
        assert mi.childCount() == 1 and _kind(win, mi.child(0)) == "__lazy__", f"{nm} was built"
        assert not mi.isExpanded(), f"{nm} was opened on its placeholder"


def test_an_empty_filter_box_walks_nothing(win, tmp_path):
    """An empty box shows every row, which is how rows are built: no walk runs at a populate, an expand or a
    rebuild (a cost, not a rule -- the walk covers the whole tree)."""
    walks = _calls(win, "_filter_tree")
    assert win.open_campaign(_campaign_root(tmp_path))
    win._member_items["TRAIL"].setExpanded(True)
    win._refresh_objects("TRAIL")
    assert walks["calls"] == 0, f"the filter walked the tree {walks['calls']} time(s) for an empty box"


def _verbatim_campaign(tmp_path):
    from tests.test_workspace_script_tree import make_demo_campaign
    return make_demo_campaign(tmp_path / "vdemo")             # GLADE: a verbatim fork with a Script group


def _script_group(win, member):
    mi = win._member_items[member]
    return next(mi.child(i) for i in range(mi.childCount()) if _kind(win, mi.child(i)) == "logic_root")


def test_a_blocked_rebuild_under_a_filter_leaves_no_row_open_on_a_placeholder(win, tmp_path):
    """A rebuild runs with the tree's signals blocked (an add, a delete, a reload, an undo). The filter that
    matched 'loading…' opened the rebuilt Script group, and with no itemExpanded nothing ever loaded it: a
    row open on 'loading…' until collapsed and opened again."""
    assert win.open_campaign(_verbatim_campaign(tmp_path))
    win._member_items["GLADE"].setExpanded(True)
    _type_filter(win, "in")
    win.tree.blockSignals(True)
    win._refresh_objects("GLADE")
    win.tree.blockSignals(False)
    grp = _script_group(win, "GLADE")
    kinds = [_kind(win, grp.child(i)) for i in range(grp.childCount())]
    assert kinds == ["__lazy_logic__"], f"premise: the rebuilt Script group is not built yet ({kinds})"
    assert not grp.isExpanded(), "the Script group is open on 'loading…', and nothing will load it"


def test_a_script_group_opened_under_a_filter_is_filtered(win, tmp_path):
    """The logic map built on expand answers the typed filter too (its own call site in _on_expand)."""
    assert win.open_campaign(_verbatim_campaign(tmp_path))
    win._member_items["GLADE"].setExpanded(True)
    grp = _script_group(win, "GLADE")
    win.tree.setCurrentItem(grp)                              # the current row stays shown under the filter
    _type_filter(win, "Talk handler")
    assert grp.childCount() == 1, "premise: the map is not built yet"
    grp.setExpanded(True)                                     # the lazy logic-map load
    _pump(2)
    entries = [grp.child(i) for i in range(grp.childCount())]
    talks = [e for e in entries if any("Talk handler" in e.child(j).text(0) for j in range(e.childCount()))]
    assert talks and len(entries) > len(talks), [e.text(0) for e in entries]
    shown = [e for e in entries if not e.isHidden()]
    assert shown == talks, f"entries with no Talk handler still show: {[e.text(0) for e in shown]}"


def _landed(win, member, key):
    it = win._object_item(member, key)
    assert it is not None, f"no {key} row under {member}"
    assert not it.isHidden(), f"the {key} row the author landed on is hidden by the filter"
    assert win.tree.currentItem() is it and it.isSelected(), "the landing is not the selection"
    assert (win._save_ctx or {}).get("key") == key, f"{key}'s form did not mount: {win._save_ctx}"
    return it


def test_add_under_a_filter_lands_on_the_new_row(win, tmp_path):
    assert win.open_campaign(_campaign_root(tmp_path))
    win._member_items["GLADE"].setExpanded(True)
    _type_filter(win, "Cid")
    win._add_list_item("GLADE", "npc")
    _pump(2)
    _landed(win, "GLADE", "npc:1")
    cut = win._object_item("GLADE", "cutscene")
    assert cut is not None and cut.isHidden(), "the filter no longer stands over the other rows"
    win._member_items["TRAIL"].setExpanded(True)              # the filter runs again (rows built on expand)
    _pump(2)
    _landed(win, "GLADE", "npc:1")                            # ...and keeps the row whose form is open


def test_define_under_a_filter_lands_on_the_new_row(win, tmp_path):
    assert win.open_field(_loose(tmp_path, scene='[[npc]]\nname = "Ghost"\npos = [200, 200]\n'))
    _type_filter(win, "needs")                                # how an author finds what needs a definition
    un = win._object_item("GLEN", "npc:Ghost", kind="undef_spatial")
    assert un is not None and not un.isHidden(), "premise: the filter finds the row to define"
    win._on_tree_double(un)                                   # Define
    _pump(2)
    new = _landed(win, "GLEN", "npc:1")
    assert "Ghost" in new.text(0)


def test_a_redo_under_a_filter_lands_on_its_row(win, tmp_path):
    assert win.open_campaign(_campaign_root(tmp_path))
    win._member_items["GLADE"].setExpanded(True)
    _type_filter(win, "Cid")
    win._add_list_item("GLADE", "npc")
    win._undo()
    assert win._object_item("GLADE", "npc:1") is None, "premise: the undo took the row away"
    win._redo()
    _pump(2)
    _landed(win, "GLADE", "npc:1")


def test_a_lazy_expand_under_a_typed_filter_is_filtered(win, tmp_path):
    assert win.open_campaign(_campaign_root(tmp_path))
    trail = win._member_items["TRAIL"]
    assert trail.childCount() == 1, "premise: TRAIL's rows are not loaded yet"
    _type_filter(win, "Cid")
    trail.setExpanded(True)                                   # the lazy load
    _pump(2)
    shown = _visible_rows(trail)
    assert shown and all(t.startswith("NPCs") for t in shown), f"rows that do not match 'Cid': {shown}"
    npcs = win._object_item("TRAIL", "npc", kind="group")
    assert _visible_rows(npcs) == ["Cid"], _visible_rows(npcs)


def test_a_rebuilt_subtree_under_a_typed_filter_is_filtered(win, tmp_path):
    assert win.open_campaign(_campaign_root(tmp_path))
    win._member_items["TRAIL"].setExpanded(True)
    _type_filter(win, "Cid")
    win._refresh_objects("TRAIL")                             # an add / delete / reload rebuilds the rows
    shown = _visible_rows(win._member_items["TRAIL"])
    assert shown and all(t.startswith("NPCs") for t in shown), f"rows that do not match 'Cid': {shown}"


# ============================================================ J3: cautionary TEXT clears 4.5 in every palette
_PALETTES = sorted(THEMES)


def _grounds(name):
    """The grounds the ink lands on, from the tokens: the tree well is `surface` (style.py's QTreeWidget
    rule); a panel row sits on the page, `bg` (the QWidget rule), and warn_text is solved for `surface_2`
    too (a card)."""
    d = derive(dict(THEMES[name]))
    return d, {"surface": d["surface"], "bg": d["bg"], "surface_2": d["surface_2"]}


def _inked(img, rect, hexes):
    return sum(img.pixelColor(x, y).name() in hexes for x in range(rect.left(), rect.right() + 1)
               for y in range(rect.top(), rect.bottom() + 1))


def test_a_needs_definition_row_reads_in_every_palette_and_follows_a_theme_switch(app, tmp_path, monkeypatch):
    """The brush's ink against the tree's ground, per palette -- and the RENDERED row, because a property is
    not a pixel: the tree's QSS item rule could out-rank the brush. Colour is font-independent, so the
    offscreen render is a real measurement here (no width is claimed)."""
    from PySide6.QtCore import Qt
    w = _make_win(tmp_path, monkeypatch, theme="solarized-light")     # a palette raw warn failed (3.31:1)
    try:
        assert w.open_field(_loose(tmp_path, scene='[[npc]]\nname = "Ghost"\npos = [200, 200]\n'))
        w.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
        w.show()
        w._member_items["GLEN"].setExpanded(True)
        un = w._object_item("GLEN", "npc:Ghost", kind="undef_spatial")
        assert un is not None and "needs definition" in un.text(0)
        assert not un.isSelected(), "premise: a selected row is inked by the selection rule, not the brush"
        seen = {}
        for name in ["solarized-light"] + [n for n in _PALETTES if n != "solarized-light"]:
            if name != "solarized-light":
                w.retheme(pick_palette(name))                 # the LIVE switch: the brush was baked at mount
            d, grounds = _grounds(name)
            ink = un.foreground(0).color().name()
            r = _contrast(ink, grounds["surface"])
            seen[name] = round(r, 2)
            assert r >= 4.5, f"{name}: 'needs definition' reads {r:.2f}:1 on the tree ({ink} on {grounds['surface']})"
            assert ink == d["warn_text"], f"{name}: the row is inked {ink}, not this palette's warn_text"
            w.tree.scrollToItem(un)
            _pump()
            img = w.tree.viewport().grab().toImage()
            rect = w.tree.visualItemRect(un)
            assert rect.height() > 0, "premise: the row is laid out"
            assert _inked(img, rect, {ink}) > 0, f"{name}: no pixel of the row is drawn in {ink}"
            assert _inked(img, rect, {d["warn"]} - {ink}) == 0, f"{name}: the row still draws raw warn"
        assert set(seen) == set(THEMES), seen
    finally:
        w.hide()


def _site():
    from ff9mapkit import logic_edit as LE
    return LE.EditSite(group="gil", value_kind="int", label="gives gil", old=100,
                       templates=[{"kind": "gil", "entry": 2, "tag": 3, "old": 100}])


_ROWS = {   # each "(unsaved)" call site, built with an edit the saved baseline does not hold
    "logic_site": lambda w: w._logic_site_row("M", 2, 3, _site(),
                                               [{"kind": "gil", "entry": 2, "tag": 3, "old": 100, "new": 500}]),
    "logic_add": lambda w: w._logic_add_row("M", 2, 3, 0, {"kind": "give_gil", "amount": 500}),
    "chocobo_timer": lambda w: w._chocobo_timer_row(
        "M", _ns(timer=_ns(value=100)), {"tuning": {"timer": 200}}),
    "chocobo_slot": lambda w: w._chocobo_slot_row(
        "M", _ns(timer=None), _ns(index=3, value=1050, tier=1), {"prize": [{"slot": 3, "gil": 50}]}),
}


def _ns(**kw):
    from types import SimpleNamespace
    return SimpleNamespace(**kw)


_UNSAVED = re.compile(r'color:\s*(#[0-9a-fA-F]{6});?["\']>\(unsaved\)')


@pytest.mark.parametrize("site", sorted(_ROWS))
def test_an_unsaved_tail_reads_in_every_palette_and_follows_a_theme_switch(win, site):
    win._clean = {"M": {}}                                    # nothing of it is saved: the tail says unsaved
    row = _ROWS[site](win)
    win.doc_host_lay.addWidget(row)                           # parented, so the window's sheet reaches it
    lbl = next(x for x in row.findChildren(QLabel) if "(unsaved)" in x.text())
    for name in _PALETTES:
        win.retheme(pick_palette(name))
        m = _UNSAVED.search(lbl.text())
        assert m, f"{site}: no inked '(unsaved)' in {lbl.text()!r}"
        ink = m.group(1)
        d, grounds = _grounds(name)
        for gname, g in grounds.items():
            r = _contrast(ink, g)
            assert r >= 4.5, f"{name}/{site}: '(unsaved)' reads {r:.2f}:1 on {gname} ({ink} on {g})"


def test_the_saved_tail_stays_muted(win):
    win._clean = {"M": {"logic_add": [{"kind": "give_gil", "amount": 500}]}}
    row = win._logic_add_row("M", 2, 3, 0, {"kind": "give_gil", "amount": 500})
    lbl = next(x for x in row.findChildren(QLabel) if "(saved)" in x.text())
    assert win.pal["muted"] in lbl.text()
    row.setParent(win.doc_host)


# ============================================================ J4: the Camera panel hears Enter and Ctrl+S
@pytest.fixture
def camera(win, tmp_path):
    p = _loose(tmp_path)
    assert win.open_field(p)
    win._open_editor("GLEN", "object", "camera")
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)   # the field form it replaced
    edits = win.doc_host.findChildren(QLineEdit)
    assert len(edits) == 1, edits
    shown = []
    win._show_problems = lambda verdict, probs: shown.append(
        verdict.headline + " " + " ".join(p_.message for p_ in probs))
    return win, p, edits[0], shown


def _ctrl_s(win):
    sc = next(s for s in win.findChildren(QShortcut) if s.key() == QKeySequence("Ctrl+S"))
    sc.activated.emit()                                      # the window's real Ctrl+S binding


def _settle_on_disk(p):
    return (tomllib.loads(p.read_text(encoding="utf-8")).get("camera") or {}).get("entry_settle")


def test_enter_applies_the_typed_settle(camera):
    win, p, edit, _shown = camera
    edit.setText("45")
    edit.returnPressed.emit()
    assert win._doc("GLEN").data["camera"]["entry_settle"] == 45, "Enter did nothing"
    assert "GLEN" in win._unsaved() and _settle_on_disk(p) is None, "Enter applies, it does not save"


def test_ctrl_s_applies_and_saves_the_typed_settle(camera):
    win, p, edit, _shown = camera
    edit.setText("30")
    _ctrl_s(win)
    assert _settle_on_disk(p) == 30, "Ctrl+S did not save the Camera panel's value"
    assert "GLEN" not in win._dirty_members()


@pytest.mark.parametrize("key", ["enter", "ctrl_s"])
def test_a_bad_settle_is_refused_and_nothing_is_written(camera, key):
    win, p, edit, shown = camera
    before = p.read_bytes()
    edit.setText("soon")
    if key == "enter":
        edit.returnPressed.emit()
    else:
        _ctrl_s(win)
    assert "entry_settle" not in (win._doc("GLEN").data.get("camera") or {})
    assert p.read_bytes() == before
    assert shown and "whole frame count" in shown[-1], shown


def test_ctrl_s_never_writes_a_bundled_example(camera, monkeypatch):
    win, p, edit, shown = camera
    before = p.read_bytes()
    monkeypatch.setattr(shell, "protected_reason", lambda path: "that is a bundled example -- edit a copy")
    edit.setText("30")
    _ctrl_s(win)
    assert p.read_bytes() == before, "Ctrl+S wrote into a protected field"
    assert "entry_settle" not in (win._doc("GLEN").data.get("camera") or {}), "a save that cannot happen staged"
    assert shown and "bundled example" in shown[-1], shown


def test_enter_on_an_untouched_box_changes_nothing(camera):
    """Enter is a reflex key: on the value the field already holds it puts no unsaved dot up and records no
    undo step; and a value typed back to the saved one takes the dot down again."""
    win, p, edit, shown = camera
    steps = len(win._undo_stack)
    edit.returnPressed.emit()                                 # the box as mounted: blank, the field has none
    assert "GLEN" not in win._unsaved(), "Enter on an untouched box put the unsaved dot up"
    assert len(win._undo_stack) == steps, "Enter on an untouched box recorded an undo step"
    assert shown and "nothing changed" in shown[-1], shown
    edit.setText("45")
    edit.returnPressed.emit()
    assert "GLEN" in win._unsaved(), "premise: a real change is unsaved"
    edit.setText("")
    edit.returnPressed.emit()                                 # back to what the file holds
    assert "GLEN" not in win._unsaved(), "the dot stayed up over a field that matches its file"


def test_ctrl_s_on_an_untouched_box_does_not_rewrite_the_file(camera):
    win, p, edit, shown = camera
    before = (p.read_bytes(), p.stat().st_mtime_ns)
    time.sleep(0.02)                                          # a rewrite would move the mtime past this
    _ctrl_s(win)
    assert (p.read_bytes(), p.stat().st_mtime_ns) == before, "Ctrl+S rewrote a file nothing had changed"
    assert shown and "nothing to save" in shown[-1], shown


# ============================================================ J5: the Cutscene tab's typing is asked about
@pytest.fixture
def cut(app, tmp_path, monkeypatch):
    """GLADE and TRAIL with the two-scene dispatch; GLADE's Cutscene row selected, the Cutscene tab shown,
    and a line half-typed into GLADE's scene 0, step 0 (the route test_workspace_cutscene_b6 takes)."""
    w = _make_win(tmp_path, monkeypatch)
    path = _campaign_root(tmp_path)
    assert w.open_campaign(path)
    w._member_items["GLADE"].setExpanded(True)
    w.tree.setCurrentItem(w._object_item("GLADE", "cutscene"))
    w.tabs.setCurrentWidget(w.cutscene_doc)
    doc = w.cutscene_doc
    doc._edit_step(0)
    doc.editor.value_text.setPlainText("First line, half-typed")
    assert doc.has_unsaved() and doc.shown_field()[0] == "GLADE"
    yield w, doc, path.parent / "GLADE" / "GLADE.field.toml"
    w.hide()


def _rewrite(p, text):
    """An out-of-band writer moved the file: new bytes AND a newer mtime (the doc's changed-on-disk test)."""
    st = p.stat()
    p.write_text(text, encoding="utf-8")
    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns + 50_000_000))


def _scene0_gone():
    return _toml("GLADE", 30100, scenes=False) + _SCENES.split("[[cutscene]]", 2)[0] + \
        "[[cutscene]]" + _SCENES.split("[[cutscene]]", 2)[2]


def test_a_reload_that_would_drop_the_typing_waits_and_says_why(cut):
    w, doc, p = cut
    _rewrite(p, _scene0_gone())
    buf = w._docs["GLADE"]
    assert w._reload_member("GLADE") is False, "the reload went ahead over the typing"
    assert w._docs["GLADE"] is buf and len(buf.data["cutscene"]) == 2, "the buffer was replaced"
    msg = w.statusBar().currentMessage()
    assert "Reloading GLADE from disk waits" in msg and "not applied" in msg, msg
    assert doc.has_unsaved() and doc.editor.value_text.toPlainText() == "First line, half-typed"
    doc._close_editor()                                       # the author drops it: the reload goes
    assert w._reload_member("GLADE") is True
    assert len(w._docs["GLADE"].data["cutscene"]) == 1


def test_a_save_that_meets_a_moved_file_does_not_reload_the_typing_away(cut):
    """The clean-buffer branch of _save_member reloads without a question: that reload is guarded too."""
    w, doc, p = cut
    _rewrite(p, _scene0_gone())
    assert "GLADE" not in w._dirty_members(), "premise: a CLEAN buffer (the branch with no question)"
    assert w._save_member("GLADE") == "waits"                 # nothing written; the reload waits, and says so
    assert tomllib.loads(p.read_text(encoding="utf-8"))["cutscene"][0]["requires_scenario"] == 300, \
        "the moved file was written over"
    assert doc.has_unsaved() and doc.editor.value_text.toPlainText() == "First line, half-typed"


def test_a_reload_the_typing_survives_goes_ahead(cut):
    w, doc, p = cut
    _rewrite(p, _toml("GLADE", 30100).replace("pos = [0, 400]", "pos = [0, 480]"))
    assert w._reload_member("GLADE") is True
    assert w._docs["GLADE"].data["npc"][0]["pos"] == [0, 480]
    assert doc.has_unsaved() and doc.editor.value_text.toPlainText() == "First line, half-typed"


@pytest.mark.parametrize("answer", [False, True])
def test_trace_regenerated_names_the_typing_in_its_one_question(cut, answer):
    w, doc, p = cut
    _rewrite(p, _scene0_gone())
    asked = []
    w._confirm = lambda title, text: (asked.append(text), answer)[1]
    w._trace_regenerated(str(p))
    assert len(asked) == 1, f"one question, naming the typing (asked {len(asked)})"
    assert "Cutscene tab" in asked[0] and "not applied" in asked[0] and "the open step" in asked[0], asked[0]
    if answer:
        assert len(w._docs["GLADE"].data["cutscene"]) == 1, "a Yes did not reload"
        assert "waits" not in w.statusBar().currentMessage(), "the Yes was refused after it was given"
    else:
        assert len(w._docs["GLADE"].data["cutscene"]) == 2
        assert doc.has_unsaved() and doc.editor.value_text.toPlainText() == "First line, half-typed"


def test_remove_cutscene_names_the_typing_it_would_drop(cut):
    w, doc, p = cut
    asked = []
    w._confirm = lambda title, text: (asked.append(text), False)[1]
    w._delete_object("GLADE", "cutscene", single=True, label="cutscene")
    assert asked and "Cutscene tab holds changes to GLADE that are not applied (the open step)" in asked[0] \
        and "drops them" in asked[0], asked
    assert len(w._docs["GLADE"].data["cutscene"]) == 2, "a No deleted"
    assert doc.has_unsaved() and doc.editor.value_text.toPlainText() == "First line, half-typed"


def test_a_delete_the_typing_survives_does_not_mention_it(cut):
    w, doc, _p = cut
    asked = []
    w._confirm = lambda title, text: (asked.append(text), False)[1]
    w._delete_object("GLADE", "npc", single=False, idx=0, label="NPC")
    assert asked and "Cutscene tab" not in asked[0] and "not applied" not in asked[0], asked


def _trail_moved(w):
    """TRAIL (the field the Cutscene tab does NOT hold) loaded here, then moved on disk: Cid at [0, 560]."""
    w._doc("TRAIL")
    p = w.member_paths["TRAIL"]
    _rewrite(p, _toml("TRAIL", 30101).replace("pos = [0, 400]", "pos = [0, 560]"))
    return p


def _typing_kept(doc):
    return doc.has_unsaved() and doc.shown_field()[0] == "GLADE" \
        and doc.editor.value_text.toPlainText() == "First line, half-typed"


def test_another_fields_reload_neither_waits_nor_touches_the_typing(cut):
    """GLADE's typing is not TRAIL's: a reload of TRAIL never moves the tab's field, so it is not asked
    about. It used to be refused for GLADE's sake (the doc answers "always" for another field -- the undo
    answer, because an undo selects that field)."""
    w, doc, _p = cut
    _trail_moved(w)
    assert w._reload_member("TRAIL") is True, w.statusBar().currentMessage()
    assert w._docs["TRAIL"].data["npc"][0]["pos"] == [0, 560]
    assert "waits" not in w.statusBar().currentMessage()
    assert _typing_kept(doc)


@pytest.mark.parametrize("trail_dirty", [False, True])
def test_trace_regenerating_another_field_never_names_the_typing(cut, trail_dirty):
    """A clean TRAIL reloads with no question; a dirty one is asked about ITS edits only -- the question
    used to claim the Cutscene tab held changes to TRAIL, and a No left TRAIL's buffer stale but marked in
    sync with the file, so its next Save overwrote the regenerated file."""
    w, doc, _p = cut
    p = _trail_moved(w)
    if trail_dirty:
        w._docs["TRAIL"].data["npc"][0]["name"] = "Cid the Elder"
    asked = []
    w._confirm = lambda title, text: (asked.append(text), True)[1]
    w._trace_regenerated(str(p))
    if trail_dirty:
        assert len(asked) == 1 and "Cutscene tab" not in asked[0] and "not applied" not in asked[0], asked
        assert "TRAIL had unsaved edits" in asked[0], asked
    else:
        assert asked == [], f"a clean field was asked about: {asked}"
    assert w._docs["TRAIL"].data["npc"][0]["pos"] == [0, 560], "TRAIL was not reloaded"
    assert not w._docs["TRAIL"].changed_on_disk()
    assert _typing_kept(doc)


def test_deleting_on_another_field_does_not_name_the_typing(cut):
    """The delete's question names the typing only when the typing is the deleted field's."""
    w, doc, _p = cut
    asked = []
    w._confirm = lambda title, text: (asked.append(text), False)[1]
    w._delete_object("TRAIL", "cutscene", single=True, label="cutscene")
    assert asked and "Cutscene tab" not in asked[0] and "not applied" not in asked[0], asked
    assert _typing_kept(doc)


def test_save_all_says_the_reload_waits_for_the_typing(cut):
    """The author picks Reload from disk; the reload would drop the Cutscene tab's typing, so it waits. Save
    All used to report "kept your edits; the file changed on disk" -- not what the author chose."""
    w, doc, p = cut
    w._docs["GLADE"].data["npc"][0]["pos"] = [0, 410]          # a committed edit: GLADE is dirty
    _rewrite(p, _scene0_gone())                                # the reload would lose the open step's scene
    w._ask_disk_conflict = lambda member: "reload"
    shown = []
    w._show_problems = lambda verdict, probs: shown.append([pr.message for pr in probs])
    assert w._save_all() is False
    rows = shown[-1]
    assert not any(shell._KEPT_OVER_DISK in r for r in rows), rows
    hit = [r for r in rows if r.startswith("GLADE:")]
    assert hit and "not reloaded" in hit[0] and "Cutscene tab" in hit[0] and "the open step" in hit[0], rows
    assert w._docs["GLADE"].data["npc"][0]["pos"] == [0, 410], "the edit was dropped"
    assert _scene0_gone() == p.read_text(encoding="utf-8"), "the moved file was written over"
    assert _typing_kept(doc)


@pytest.mark.parametrize("path", ["form_save", "ensure_saved"])
def test_a_save_whose_reload_waits_is_never_reported_saved(cut, path):
    """The other callers of the write path: a reload that waits wrote nothing, so the field stays unsaved
    and nothing says "Saved" (an outcome they did not know would have fallen through to marking it clean)."""
    w, doc, p = cut
    w.tree.setCurrentItem(w._object_item("GLADE", "npc:0"))   # the same field: its NPC form mounts
    _pump()
    assert (w._save_ctx or {}).get("key") == "npc:0" and _typing_kept(doc), "premise"
    clean = w._clean["GLADE"]
    _rewrite(p, _scene0_gone())
    w._ask_disk_conflict = lambda member: "reload"
    shown = []
    w._show_problems = lambda verdict, probs: shown.append(f"{verdict.headline} {verdict.next_action}")
    if path == "form_save":
        w._save()
        assert shown and "not saved" in shown[-1] and "waits" in shown[-1], shown
        assert not any(s.startswith("Saved") for s in shown), shown
    else:
        assert w._ensure_saved() is False, "Check went on as if the field were saved"
    assert w._clean["GLADE"] is clean, "the field was marked saved; nothing was written"
    assert w._docs["GLADE"].changed_on_disk() and len(w._docs["GLADE"].data["cutscene"]) == 2
    assert _typing_kept(doc)


def test_the_delete_and_the_question_drop_the_same_rows(cut):
    """_drop_rows is the one owner: the buffer the doc is asked about is the buffer the delete leaves."""
    w, _doc, _p = cut
    import copy
    data = copy.deepcopy(w._doc("GLADE").data)
    assert shell.Workspace._drop_rows(data, "cutscene", single=True) is True
    assert len(data["cutscene"]) == 1 and data["cutscene"][0]["requires_scenario"] == 300
    assert shell.Workspace._drop_rows(data, "npc", single=False, idx=5) is False


# ============================================================ J6: a protected campaign is said before the editor
@pytest.fixture
def camp(win, tmp_path):
    path = _campaign_root(tmp_path)
    assert win.open_campaign(path)
    shown = []
    win._show_problems = lambda verdict, probs: shown.append(" ".join(p.message for p in probs))
    floor = win.plan.flag_base + len(win.plan.members) * win.plan.flags_per_field
    return win, path, shown, floor


def test_a_protected_campaign_is_said_before_the_flags_editor_opens(camp, monkeypatch):
    win, path, shown, floor = camp
    before = path.read_bytes()
    opened = []
    win._edit_shared_flags = lambda *a, **k: opened.append(a) or [{"name": "met_quina", "index": floor + 10}]
    monkeypatch.setattr(shell, "protected_reason", lambda p: "that is a bundled example -- edit a copy")
    win.on_campaign_shared_flags()
    assert not opened, "the flags editor opened on a campaign its edits cannot be saved to"
    assert shown and "bundled example" in shown[-1] and "copy" in shown[-1].lower(), shown
    assert path.read_bytes() == before


def test_the_campaign_flags_write_is_guarded_at_the_write(camp, monkeypatch):
    """A campaign that became protected while the editor was open is still refused AT the write."""
    win, path, shown, floor = camp
    before = path.read_bytes()
    state = {"locked": False}

    def _editor(*a, **k):
        state["locked"] = True
        return [{"name": "met_quina", "index": floor + 10}]
    win._edit_shared_flags = _editor
    monkeypatch.setattr(shell, "protected_reason",
                        lambda p: "that is a bundled example -- edit a copy"
                        if state["locked"] and Path(p) == path else None)
    win.on_campaign_shared_flags()
    assert path.read_bytes() == before, "the flags were written over a protected campaign"
    assert shown and "bundled example" in shown[-1]

    state["locked"] = False                                   # writable: the same flags are saved
    win._edit_shared_flags = lambda *a, **k: [{"name": "met_quina", "index": floor + 10}]
    win.on_campaign_shared_flags()
    assert C.load_campaign(path).flags == [{"name": "met_quina", "index": floor + 10}]


# ============================================================ J7: a FILE named like the room, refused in the dialog
def _box(dlg, label):
    for form in dlg.findChildren(QFormLayout):
        for r in range(form.rowCount()):
            li = form.itemAt(r, QFormLayout.ItemRole.LabelRole)
            fi = form.itemAt(r, QFormLayout.ItemRole.FieldRole)
            if li is None or fi is None or not isinstance(li.widget(), QLabel):
                continue
            if li.widget().text() == label:
                w = fi.widget()
                return w if isinstance(w, QLineEdit) else w.findChild(QLineEdit)
    raise AssertionError(f"no {label!r} row in {dlg.windowTitle()!r}")


def _said(dlg) -> str:
    for lab in dlg.findChildren(QLabel):
        if lab.property("role") == "notice" and lab.property("state") == "error" and lab.isVisible():
            return lab.text()
    return ""


class _Driver:
    """The ``_run_dialog`` stand-in: shows the REAL dialog (never on the desktop), runs ``steps(dlg)``."""

    def __init__(self, steps):
        self.steps, self.dlg = steps, None

    def __call__(self, dlg):
        from PySide6.QtCore import Qt
        self.dlg = dlg
        dlg.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
        dlg.show()
        _pump()
        self.steps(dlg)
        return dlg.result() == QDialog.DialogCode.Accepted


def test_new_field_refuses_a_file_named_like_the_room_before_it_closes(win, tmp_path):
    (tmp_path / "ROOM").write_text("not a folder\n", encoding="utf-8")
    said = []

    def steps(dlg):
        ok = dlg.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok)
        _box(dlg, "Name").setText("ROOM")
        _box(dlg, "Destination").setText(str(tmp_path))
        ok.click()
        _pump()
        assert dlg.isVisible(), "OK closed the dialog over a file in the room's way -- every value is gone"
        said.append(_said(dlg))
        assert dlg.focusWidget() is _box(dlg, "Name"), "the cursor is not in the Name box"
        _box(dlg, "Name").setText("ROOM2")
        ok.click()
    drive = _Driver(steps)
    win._run_dialog = drive
    win.on_new_field()
    assert said and "'ROOM'" in said[0] and "file" in said[0] and "WinError" not in said[0], said
    assert drive.dlg.result() == QDialog.DialogCode.Accepted
    assert (tmp_path / "ROOM2" / "room2.field.toml").is_file()
    assert (tmp_path / "ROOM").read_text(encoding="utf-8") == "not a folder\n"


def test_the_create_step_refuses_it_too(win, tmp_path):
    (tmp_path / "ROOM").write_text("not a folder\n", encoding="utf-8")
    with pytest.raises(shell._BadInput) as ei:
        win._new_field("ROOM", str(tmp_path))
    assert ei.value.box == "name" and "WinError" not in str(ei.value)


# ============================================================ J8: the Info Hub is freed when it closes
@pytest.fixture
def _private_battle_index(tmp_path, monkeypatch):
    """The battle index reads and writes a tmp cache only, and starts cold (no memo, no build history)."""
    from ff9mapkit import infohub
    from ff9mapkit.battle import locate as loc
    from ff9mapkit.workspace import forms_qt
    monkeypatch.setattr(loc, "_cache_dir_path", lambda: tmp_path / "battlemap")
    monkeypatch.setattr(loc, "_cache_file_path", lambda: tmp_path / "battlemap" / "battlemap.json")
    monkeypatch.setattr(forms_qt, "_locate_mod", None)
    monkeypatch.setattr(loc, "_BUILT", {})
    monkeypatch.setattr(loc, "_FAILED", {})
    monkeypatch.setattr(infohub, "_SONG_CACHE", None)
    monkeypatch.setattr(infohub, "_UNREADABLE", {})
    loc._MEMO.clear()
    yield
    loc._MEMO.clear()


def test_the_info_hub_is_freed_when_it_closes(win, _private_battle_index):
    import shiboken6
    from ff9mapkit.workspace.forms_qt import CatalogLibrary
    seen = []
    win._run_dialog = lambda dlg: seen.append(dlg) or False
    for _ in range(2):
        win._open_catalog()
    assert len(seen) == 2 and all(isinstance(d, CatalogLibrary) for d in seen), seen
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    _pump()
    assert not any(shiboken6.isValid(d) for d in seen), "an Info Hub outlived its close"
    assert win.findChildren(CatalogLibrary) == [], "a closed Info Hub is still parented to the window"


@pytest.mark.parametrize("opener", ["_open_palette", "_open_about", "_open_preferences", "_open_drift",
                                    "_show_concept_map"])
def test_every_window_dialog_is_freed_when_it_closes(win, opener):
    """The Info Hub's class (K3 and the review's About / Preferences): each of these built ``QDialog(self)``,
    exec'd it and never freed it, so every open left one more dialog parented to the window for the session --
    Preferences with its whole form, re-polished on every retheme and text-size change."""
    import shiboken6
    seen = []
    win._run_dialog = lambda dlg: seen.append(dlg) or False
    before = len(win.findChildren(QDialog))
    for _ in range(2):
        getattr(win, opener)()
    assert len(seen) == 2 and all(isinstance(d, QDialog) for d in seen), seen
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    _pump()
    assert not any(shiboken6.isValid(d) for d in seen), f"{opener}'s dialog outlived its close"
    assert len(win.findChildren(QDialog)) == before, "a closed dialog is still parented to the window"
