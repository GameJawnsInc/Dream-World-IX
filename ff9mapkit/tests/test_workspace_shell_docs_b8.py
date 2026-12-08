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


def _campaign_root(tmp_path, folder="demo", name="Demo"):
    """A two-member campaign (GLADE the entry, TRAIL), each with Cid and the two-scene dispatch."""
    root = tmp_path / folder
    root.mkdir()
    mem = [C.Member(100, 30100, "GLADE", "borrow", 11, "", "GLADE/GLADE.field.toml", False),
           C.Member(101, 30101, "TRAIL", "borrow", 11, "", "TRAIL/TRAIL.field.toml", False)]
    plan = C.CampaignPlan(name=name, mod_folder="M", id_base=30100, flag_base=C.FIRST_SAFE_FLAG,
                          flags_per_field=64, entry_name="GLADE", entry_entrance=0,
                          members=mem, edges=[], seams=[])
    (root / "campaign.toml").write_text(C.render_campaign_toml(plan), encoding="utf-8")
    for nm, fid in (("GLADE", 30100), ("TRAIL", 30101)):
        (root / nm).mkdir()
        (root / nm / f"{nm}.field.toml").write_text(_toml(nm, fid), encoding="utf-8")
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


@pytest.mark.parametrize("what", ["campaign", "journey", "field"])
def test_a_typed_filter_holds_over_a_freshly_populated_tree(win, tmp_path, what):
    _type_filter(win, "TRAIL" if what == "campaign" else "Intro" if what == "journey" else "zzz")
    if what == "campaign":
        assert win.open_campaign(_campaign_root(tmp_path))
        camp = win._member_items["GLADE"].parent()
        assert _visible_rows(camp) == ["TRAIL"], _visible_rows(camp)
    elif what == "journey":
        hub = tmp_path / "journeys.toml"
        hub.write_text(_HUB, encoding="utf-8")
        assert win.open_journey(hub)
        jset = win.tree.topLevelItem(0)
        assert not jset.isHidden(), "the hub row is the match's ancestor: it stays"
        assert _visible_rows(jset) == ["Intro"], _visible_rows(jset)
    else:
        assert win.open_field(_loose(tmp_path))
        assert win.tree.topLevelItem(0).isHidden(), "a field that does not match 'zzz' is still shown"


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


def test_an_empty_filter_leaves_the_rows_as_built(win, tmp_path):
    assert win.open_campaign(_campaign_root(tmp_path))
    win._member_items["TRAIL"].setExpanded(True)
    assert all(not win._member_items["TRAIL"].child(i).isHidden()
               for i in range(win._member_items["TRAIL"].childCount()))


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
    assert w._save_member("GLADE") == "cancel"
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
