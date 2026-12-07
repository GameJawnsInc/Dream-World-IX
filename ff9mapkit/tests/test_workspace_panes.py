"""Direction C -- every Workspace tab owns its side panes (``workspace/panes.py`` + ``shell._apply_panes``).

Before this, the central splitter's outer panes were the project tree and the Inspector on EVERY tab, 300 +
240 px of a 1280 window, and the tab widget floored the window at its FATTEST page. Each tab now declares what
its left and right panes hold (tree / field switcher / none; card / its own instruments / none), the shell
swaps them on a tab change, each tab keeps its own dragged sizes, and a squeeze heals per tab.

Offscreen (this module): the stub font DB invents widths, so nothing here asserts a rendered px width. The
fences assert DECISIONS (what is mounted, what is requested, what is recorded and persisted) and font-free
RELATIONS. The widths themselves were read off native ``tools/gui_snap.py`` PNGs at 100/125/150 %.
"""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import QCoreApplication, QEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QTabWidget, QWidget  # noqa: E402

from ff9mapkit import campaign as C  # noqa: E402
from ff9mapkit import prefs  # noqa: E402
from ff9mapkit.editor.theme import pick_palette  # noqa: E402
from ff9mapkit.workspace import panes, shell, widgets  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _pump(app, n=6):
    for _ in range(n):
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()


def _campaign(tmp_path):
    """Two plain fields, GLADE and TRAIL -- enough for a switcher to switch."""
    root = tmp_path / "demo"
    root.mkdir()
    mem = [C.Member(100, 30100, "GLADE", "borrow", 11, "", "GLADE/GLADE.field.toml", False),
           C.Member(101, 30101, "TRAIL", "borrow", 11, "", "TRAIL/TRAIL.field.toml", False)]
    plan = C.CampaignPlan(name="Demo", mod_folder="M", id_base=30100, flag_base=C.FIRST_SAFE_FLAG,
                          flags_per_field=64, entry_name="GLADE", entry_entrance=0,
                          members=mem, edges=[], seams=[])
    (root / "campaign.toml").write_text(C.render_campaign_toml(plan), encoding="utf-8")
    for nm, fid in (("GLADE", 30100), ("TRAIL", 30101)):
        (root / nm).mkdir()
        (root / nm / f"{nm}.field.toml").write_text(
            f'[field]\nid = {fid}\nname = "{nm}"\narea = 11\n\n[player]\nspawn = [0, 0]\n', encoding="utf-8")
    return root / "campaign.toml"


@pytest.fixture
def win(app):
    w = shell.Workspace(pick_palette("dark"))
    # WIDE on purpose: offscreen's stub font DB inflates Behavior's floor ~2x, and at 1280 the right pane
    # was pinned at its own floor -- which the squeeze law then (correctly) refuses to keep as a record.
    # The fences here are about decisions, so give the fiction room rather than fence the fiction.
    w.resize(2400, 1000)
    w.show()
    _pump(app)
    yield w
    w.close()
    _pump(app, 2)


@pytest.fixture
def opened(win, app, tmp_path):
    assert win.open_campaign(_campaign(tmp_path))
    _pump(app)
    return win


# ------------------------------------------------------------------------------ the declarations (pure)

def test_every_tab_declares_its_panes(win):
    """★ THE CALL-SITE LAW, both ways: every tab page is in the shell's id table, every id has a
    declaration, and no declaration names a tab that does not exist. The classic layout is a DECISION
    per tab, not a silent fallback -- a new tab added without one fails here."""
    pages = [win.tabs.widget(i) for i in range(win.tabs.count())]
    missing = [win.tabs.tabText(i) for i, p in enumerate(pages) if p not in win._tab_ids]
    assert not missing, f"tabs with no pane declaration: {missing}"
    assert set(win._tab_ids.values()) == set(panes.TAB_SPECS), "the id table and TAB_SPECS disagree"
    assert len(set(win._tab_ids.values())) == len(pages), "two tabs share one id"


def test_the_field_rendering_tabs_give_the_tree_back():
    """The redesign's whole point, pinned: the three tabs the review measured (plus Trace, the fourth
    with its own instruments column) no longer carry the full tree. (Place was the fourth: it retired into
    the Editor's room -- direction B rung 2 -- and a retired tab declares nothing.)"""
    for tab in ("behavior", "cutscene", "trace"):
        assert panes.TAB_SPECS[tab].left == panes.SWITCHER, tab
    assert "place" not in panes.TAB_SPECS
    for tab in ("behavior", "cutscene", "trace"):
        assert panes.TAB_SPECS[tab].right == panes.INSTRUMENTS, tab
    # the Editor's index IS the tree; its card gave way to the form beside the room (direction B)
    assert panes.TAB_SPECS["editor"] == panes.PaneSpec(panes.TREE, None, "editor")


def test_tabs_that_work_on_no_field_give_both_panes_back():
    """The owner's call, pinned: only the tabs that work through the project's fields keep a pane on the
    left (the tree, or the switcher); every other tab declares BOTH panes shut, each under its own key
    so it keeps its own sizes if a pane is dragged open there."""
    field_tabs = {"editor", "map", "behavior", "cutscene", "trace"}
    for tab, spec in panes.TAB_SPECS.items():
        if tab in field_tabs:
            assert spec.left is not None, tab
        else:
            assert (spec.left, spec.right, spec.key) == (None, None, tab), tab
    assert panes.TAB_SPECS["map"] == panes.CLASSIC


def test_an_instruments_tab_has_a_column_and_every_column_is_declared(win):
    """INSTRUMENTS may only be declared by a doc that HAS one, and every doc that has one declares it --
    a column with no declaration would never be docked again (the call-site law's inverse)."""
    by_id = {v: k for k, v in win._tab_ids.items()}
    for tab, spec in panes.TAB_SPECS.items():
        has = hasattr(by_id[tab], "instruments")
        assert has == (spec.right == panes.INSTRUMENTS), (
            f"{tab}: declares {spec.right!r} but {'has' if has else 'has no'} instruments column")


def test_a_bad_declaration_refuses_at_import():
    with pytest.raises(ValueError):
        panes.PaneSpec("sidebar", None, "x")
    with pytest.raises(ValueError):
        panes.PaneSpec(None, "card", "x")
    with pytest.raises(ValueError):
        panes.PaneSpec(None, None, "Not A Key")


# ------------------------------------------------------------------------------ the arithmetic (pure)

def test_repair_heals_a_squeeze_and_keeps_a_collapse():
    """Round 7's law, per tab: pinned within 2 px of the floor == forced -> default; EXACTLY 0 == a
    choice -> kept; comfortably above == a real drag -> kept. (A no-op repair fails the first three.)"""
    d = [150, 640, 200]
    assert panes.repair([90, 900, 300], (90, 70), d) == d
    assert panes.repair([300, 900, 72], (90, 70), d) == d
    assert panes.repair([92, 900, 300], (90, 70), d) == d
    assert panes.repair([0, 900, 300], (90, 70), d) == [0, 900, 300]
    assert panes.repair([300, 900, 0], (90, 70), d) == [300, 900, 0]
    assert panes.repair([200, 700, 260], (90, 70), d) == [200, 700, 260]
    assert panes.repair([200, 700], (90, 70), d) == d          # arity is part of "corrupt"
    assert panes.repair("tall", (90, 70), d) == d


def test_fit_shares_a_short_budget_by_what_each_pane_holds_above_its_floor():
    """The 1000 px / 125 % sliver: the outer panes asked for more than the window had, and Qt took it
    all from one of them. fit() takes it from both, in proportion to the width each holds ABOVE its own
    floor, never below a floor, and leaves a shut pane shut."""
    assert panes.fit(150, 200, 400, (80, 100)) == (150, 200)          # within budget: untouched
    left, right = panes.fit(180, 300, 330, (80, 100))                 # 150 over; room 100 + 200
    assert left + right == 330
    assert (left, right) == (130, 200)                                 # 1 : 2, as the room is
    assert panes.fit(180, 300, 0, (80, 100)) == (80, 100)              # never below a floor
    assert panes.fit(180, 0, 100, (80, 100)) == (100, 0)               # a shut pane stays shut
    assert panes.fit(80, 100, 50, (80, 100)) == (80, 100)              # floors don't fit: Qt's clamp


def test_the_new_panes_are_sized_in_text_units():
    """A px constant cannot hear the CALIBRE dial: the switcher and instruments defaults scale with the
    character width handed in, the classic ones stay the round-7 px, and a shut pane asks for 0."""
    small = panes.default_sizes(panes.TAB_SPECS["behavior"], 7, switcher_px=0)
    big = panes.default_sizes(panes.TAB_SPECS["behavior"], 10.5, switcher_px=0)
    assert big[0] > small[0] and big[2] > small[2]
    assert panes.default_sizes(panes.CLASSIC, 7) == list(panes.CLASSIC_SPLIT)
    assert panes.default_sizes(panes.TAB_SPECS["editor"], 7)[2] == 0
    lo, hi = panes.SWITCHER_CH
    assert panes.switcher_width(10, 7) == lo * 7                      # an empty list keeps its teach
    assert panes.switcher_width(10_000, 7) == hi * 7                  # one long name can't take the pane
    assert panes.switcher_width(120, 7) == 120                        # in between: the row's own width
    assert panes.switcher_floor(0, 7) == 0                            # an empty switcher floors at nothing
    assert panes.switcher_floor(10_000, 7) == lo * 7                  # a long name cannot hold the pane
    assert panes.switcher_floor(60, 7) == 60                          # a short one keeps its whole row


def test_prefs_carry_each_tabs_record_and_drop_garbage_alone(tmp_path, monkeypatch):
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    prefs.set_layout({"tab_splits": {"behavior": [150, 700, 200], "place": [140, 900, 0]}})
    assert prefs.layout() == {"tab_splits": {"behavior": [150, 700, 200], "place": [140, 900, 0]}}
    prefs.set_layout({"tab_splits": {"behavior": [150, 700, 200], "place": [140, -1, 0],
                                      "Bad Key": [1, 2, 3], "cutscene": [1, 2], "trace": [True, 2, 3]}})
    assert prefs.layout() == {"tab_splits": {"behavior": [150, 700, 200]}}   # each bad entry drops ALONE
    prefs.set_layout({"tab_splits": "wide"})
    assert prefs.layout() == {}
    for k in ("behavior", "a_1", "Behavior", "x" * 25, "", "é"):      # prefs and panes agree on a key
        prefs.set_layout({"tab_splits": {k: [1, 2, 3]}})
        assert ("tab_splits" in prefs.layout()) == panes.key_ok(k), k


# ------------------------------------------------------------------------------ the shell spends them

def test_switching_tabs_swaps_the_panes(opened, app):
    """Map: the tree and the card. Behavior: the switcher and Behavior's own column. Place: the
    switcher and NOTHING on the right (shut, handle still there). The Editor: the tree, and the card shut
    (the form beside the room took its place). Back to the Map: all restored."""
    w, sp = opened, opened._central_split
    w.tabs.setCurrentWidget(w.map)
    _pump(app)
    assert w._tree_col.isVisibleTo(w) and not w._switcher_col.isVisibleTo(w)
    assert sp.sizes()[2] > 0 and w.behavior_doc.instruments.parent() is None
    w.tabs.setCurrentWidget(w.behavior_doc)
    _pump(app)
    assert w._switcher_col.isVisibleTo(w) and not w._tree_col.isVisibleTo(w)
    assert w.behavior_doc.instruments.parent() is not None, "Behavior's column was not docked"
    assert not w.insp_body.isVisibleTo(w), "the ordinary card shows under Behavior's column"
    w.tabs.setCurrentWidget(w.import_field)               # (Place was this test's no-card tab until it
    _pump(app)                                            # retired into the Editor's room)
    assert w.behavior_doc.instruments.parent() is None, "Behavior's column outlived its tab"
    assert sp.sizes()[2] == 0, f"Import declared no right pane, but it is open: {sp.sizes()}"
    assert sp.handle(2).isVisible(), "a shut pane must keep its handle -- or it can never be opened"
    w.tabs.setCurrentWidget(w.editor_page)
    _pump(app)
    assert w._tree_col.isVisibleTo(w) and sp.sizes()[2] == 0, f"the Editor's card is shut: {sp.sizes()}"
    assert sp.handle(2).isVisible()
    w.tabs.setCurrentWidget(w.map)
    _pump(app)
    assert sp.sizes()[2] > 0 and w._tree_col.isVisibleTo(w) and w.insp_body.isVisibleTo(w)


def test_each_tab_keeps_its_own_drag(opened, app):
    """A drag (moveSplitter -- what emits splitterMoved, as a mouse drag does) is recorded under the
    CURRENT tab's key only; another tab's request is untouched by it, and coming back asks for it."""
    w, sp = opened, opened._central_split
    w.tabs.setCurrentWidget(w.behavior_doc)
    _pump(app)
    sp.moveSplitter(sp.sizes()[0] + 40, 1)
    _pump(app)
    rec = w._pane_records.get("behavior")
    assert rec is not None and rec == sp.sizes(), "the drag was not recorded for Behavior"
    assert "classic" not in w._pane_records, "a Behavior drag leaked into the classic layout"
    w.tabs.setCurrentWidget(w.editor_page)
    _pump(app)
    assert sp.sizes()[0] != rec[0], "the Editor wore Behavior's drag"
    w.tabs.setCurrentWidget(w.behavior_doc)
    _pump(app)
    assert w._pane_request(panes.TAB_SPECS["behavior"])[0] == rec[0]
    assert sp.sizes()[0] == rec[0], "Behavior lost its own width across a tab round trip"


def test_a_no_field_tab_opens_bare_and_keeps_a_pane_dragged_open(win, app):
    """Home (where the app opens) and the other no-field tabs show NEITHER pane, with both handles still
    there. A pane dragged open on Models is that tab's record alone: Sounds stays bare, Models comes
    back open, and what the opened pane holds is the classic content (the tree), never a blank."""
    sp = win._central_split
    assert win.tabs.currentWidget() is win._welcome_tab
    assert sp.sizes()[0] == 0 and sp.sizes()[2] == 0, f"Home declared no side panes: {sp.sizes()}"
    assert sp.handle(1).isVisible() and sp.handle(2).isVisible(), "a shut pane must keep its handle"
    win.tabs.setCurrentWidget(win.models_doc)
    _pump(app)
    assert sp.sizes()[0] == 0 and sp.sizes()[2] == 0
    sp.moveSplitter(240, 1)                              # drag the tree open
    _pump(app)
    opened = sp.sizes()
    assert opened[0] > 0 and win._pane_records.get("models") == opened
    assert win._tree_col.isVisibleTo(win), "an opened no-field pane must hold the tree, not a blank"
    win.tabs.setCurrentWidget(win.sounds_doc)
    _pump(app)
    assert sp.sizes()[0] == 0, "Sounds wore Models' drag"
    win.tabs.setCurrentWidget(win.models_doc)
    _pump(app)
    assert sp.sizes()[0] == opened[0], "Models lost the pane it was given"


def test_a_programmatic_size_is_not_a_preference(win, app):
    """setSizes is the app's arithmetic; only a drag is a choice. (splitterMoved never fires for it.)"""
    win._central_split.setSizes([10, 2000, 10])
    _pump(app)
    assert win._pane_records == {}


def test_a_squeezed_tab_record_heals_and_is_forgotten(opened, app):
    """Per tab, the round-7 law: a record pinned at the floor of the content THAT tab mounts heals to
    its default and is dropped (a fossil must not be re-saved); a 0 is a chosen collapse and survives.
    The floor is READ at runtime -- the switcher's here, not the tree's."""
    w, sp = opened, opened._central_split
    w.tabs.setCurrentWidget(w.behavior_doc)
    _pump(app)
    floor = sp.widget(0).minimumSizeHint().width()
    spec = panes.TAB_SPECS["behavior"]
    w._pane_records["behavior"] = [floor + 1, 900, 300]
    req = w._pane_request(spec)
    assert req[0] != floor + 1 and "behavior" not in w._pane_records
    w._pane_records["behavior"] = [0, 900, 300]
    assert w._pane_request(spec)[0] == 0 and w._pane_records["behavior"] == [0, 900, 300]


def test_the_layout_persists_per_tab_and_only_what_was_dragged(opened, app, monkeypatch):
    """Save writes the RECORDS, never the live sizes: an untouched layout writes no pane key at all (the
    next launch re-derives it from the live font), a Behavior drag writes ``tab_splits.behavior``, and a
    window restored from that asks for it when Behavior shows."""
    w, sp = opened, opened._central_split
    saved = {}
    monkeypatch.setattr(shell.prefs, "set_layout", saved.update)
    w._save_layout()
    assert "central_split" not in saved and "tab_splits" not in saved, saved
    w.tabs.setCurrentWidget(w.behavior_doc)
    _pump(app)
    sp.moveSplitter(sp.sizes()[0] + 30, 1)
    _pump(app)
    chosen = w._pane_records["behavior"]
    w._save_layout()
    assert saved.get("tab_splits") == {"behavior": chosen} and "central_split" not in saved

    monkeypatch.setattr(shell.prefs, "layout", lambda: {"tab_splits": {"behavior": chosen}})
    w2 = shell.Workspace(pick_palette("dark"))
    try:
        assert w2._pane_records.get("behavior") == chosen, "restore dropped the tab's record"
        assert "classic" not in w2._pane_records
    finally:
        w2.close()


def test_the_classic_record_keeps_its_old_key(win, app, monkeypatch):
    """A layout saved before per-tab panes is still read: ``central_split`` IS the classic record, and a
    classic drag is written back under it (not under tab_splits). The Map is the classic tab (the Editor
    gave its card to the form beside the room -- direction B)."""
    win.tabs.setCurrentWidget(win.map)
    _pump(app)
    sp = win._central_split
    sp.moveSplitter(sp.sizes()[0] + 30, 1)
    _pump(app)
    saved = {}
    monkeypatch.setattr(shell.prefs, "set_layout", saved.update)
    win._save_layout()
    assert saved.get("central_split") == win._pane_records["classic"] and "tab_splits" not in saved


def test_the_switcher_picks_the_field_this_tab_shows(opened, app):
    """The switcher lists the open project's fields and drives the SAME lane as a tree click
    (`_behavior_target`), without leaving the tab -- and follows a selection made elsewhere."""
    w = opened
    w.tabs.setCurrentWidget(w.behavior_doc)
    _pump(app)
    rows = [w.switcher.item(i).text() for i in range(w.switcher.count())]
    assert rows == ["GLADE", "TRAIL"], rows
    w.switcher.setCurrentRow(1)
    _pump(app)
    assert w._behavior_target() == "TRAIL"
    assert w.tabs.currentWidget() is w.behavior_doc, "picking a field jumped off the tab"
    assert w.behavior_doc.crumb_label() == "Behavior — TRAIL", "the tab did not follow the pick"
    w._select_member("GLADE")                               # a selection made elsewhere (Ctrl-K, a crumb)
    _pump(app)
    assert w.switcher.currentItem().text() == "GLADE", "the switcher did not follow the tree"


def test_the_fit_keeps_the_switcher_readable(opened, app):
    """★ THE CALL-SITE LAW: panes.switcher_floor exists so a short budget is not taken out of the
    switcher down to an icon and an ellipsis -- so the floor the fit reads must be at least it while the
    switcher is mounted, and only then (the tree has its own floor)."""
    w = opened
    w.tabs.setCurrentWidget(w.cutscene_doc)
    _pump(app)
    ch, row = w._switcher_measure()
    assert row > 0 and w._pane_floors()[0] >= panes.switcher_floor(row, ch)
    w.tabs.setCurrentWidget(w.map)
    _pump(app)
    assert w._pane_floors()[0] == w._central_split.widget(0).minimumSizeHint().width()


def test_the_switcher_teaches_when_nothing_is_open(win, app):
    win.tabs.setCurrentWidget(win.behavior_doc)
    _pump(app)
    assert win.switcher.count() == 0 and not win.switcher.isVisibleTo(win)
    assert win._switcher_empty.isVisibleTo(win)


def test_the_tab_floor_is_the_current_tabs_not_the_fattest(opened, app):
    """The window was floored by the widest page in the stack on every tab. Now the documents column
    asks for the CURRENT page's floor -- never more than Qt's own answer (safe), and strictly less on a
    thin page than the max-over-pages Qt computes. A RELATION, font-free, so it holds offscreen."""
    w = opened
    w.tabs.setCurrentWidget(w.editor_page)
    _pump(app)
    ours = w.tabs.minimumSizeHint().width()
    qts = QTabWidget.minimumSizeHint(w.tabs).width()
    assert ours <= qts
    w.tabs.setCurrentWidget(w.cutscene_doc)
    _pump(app)
    assert w.tabs.minimumSizeHint().width() <= QTabWidget.minimumSizeHint(w.tabs).width()
    assert ours < w.tabs.minimumSizeHint().width(), "the thin Editor page is floored like Cutscene"


# ------------------------------------------------------------------------------ the ladder wraps

def _row_widget(texts):
    host = QWidget()
    lay = widgets.FlowLayout(host, hspacing=7, vspacing=4)
    lay.setContentsMargins(10, 6, 10, 6)
    labs = [QLabel(t) for t in texts]
    for lab in labs:
        lay.addWidget(lab)
    return host, lay, labs


def test_a_flow_row_wraps_instead_of_demanding_its_sum(app):
    """The floor is the widest single item, the height follows the width, and a narrow width takes more
    lines -- never a cut. Font-free relations (offscreen widths are fiction, ratios are not)."""
    host, lay, labs = _row_widget(["hp_le 0", "active raider", "near raider 450", "→ announce",
                                   "raider · to market east_nook · speed 75"])
    one_line = lay.sizeHint().width()
    widest = max(lab.sizeHint().width() for lab in labs)
    assert lay.minimumSize().width() == widest + 20, "the floor is not the widest item"
    assert lay.minimumSize().width() < one_line
    assert lay.lines(one_line) == 1
    assert lay.lines(widest + 20) > 1
    assert lay.heightForWidth(widest + 20) > lay.heightForWidth(one_line)
    host.resize(widest + 20, lay.heightForWidth(widest + 20))
    lay.setGeometry(host.rect())
    for lab in labs:                                         # every item inside the row, none past it
        assert lab.geometry().right() <= host.width() - 10, lab.text()


def test_the_behavior_ladder_spends_the_flow_and_the_unit_bar_spills(app):
    """★ THE CALL-SITE LAW: the mechanisms above exist so the Behavior ladder stops clipping its verbs
    -- fenced at the call sites, a rule row's layout IS a FlowLayout and the unit bar IS a SpillRow."""
    from ff9mapkit.workspace.behaviordoc import BehaviorDoc, LadderView
    lv = LadderView(pick_palette("dark"), actions={"move": print, "edit": print, "delete": print})
    lv.set_rows("watchman", [{"index": 1, "conds": ["active raider", "near raider 450"], "verb": "announce",
                              "detail": "Raiders at the gate!", "decos": ["once cry", "raise alarm"],
                              "unconditional": False}])
    rows = [lv._lay.itemAt(i).widget() for i in range(lv._lay.count()) if lv._lay.itemAt(i).widget()]
    assert rows and isinstance(rows[0].layout(), widgets.FlowLayout)
    texts = [lab.text() for lab in rows[0].findChildren(QLabel)]
    assert "announce" in texts and "AND" in texts, texts
    doc = BehaviorDoc(pick_palette("dark"))
    assert isinstance(doc.unit_bar, widgets.SpillRow)
    assert doc.unit_bar.minimumSizeHint().width() < doc.unit_bar.sizeHint().width()
    lv.deleteLater()
    doc.deleteLater()



# ------------------------------------------------------------------------------ vertical space (owner, same arc)
# "Not a fan of how much room is wasted vertically": the status line had its own 43 px band for one sentence
# and a button or two, each field-rendering tab opened with a display title repeating its own tab label plus
# a tagline, and Trace/Place ended in a status row. Each moved into room that was already there.

def test_the_status_line_rides_the_breadcrumb_row(opened, app):
    """★ THE CALL-SITE LAW for the move: the status line is a child of the crumb row, between the trail
    and Deploy -- never a band of its own in the central column -- and its sentence is an ElideLabel, so
    it yields to the row instead of flooring the window."""
    w = opened
    row = w.crumb.parentWidget()
    assert w._spine_row.parentWidget() is row and w.deploy_btn.parentWidget() is row
    lay = row.layout()
    assert lay.indexOf(w.crumb) < lay.indexOf(w._spine_row) < lay.indexOf(w.deploy_btn)
    central = w.centralWidget().layout()
    assert all(central.itemAt(i).widget() is not w._spine_row for i in range(central.count()))
    assert isinstance(w._spine_text, widgets.ElideLabel)
    w._refresh_spine()                                   # a field just opened: the line speaks
    _pump(app)
    assert w._spine_row.isVisibleTo(w) and w._spine_text.fullText(), "this fence needs the line speaking"
    assert lay.stretch(lay.indexOf(w._spine_row)) > 0 and lay.stretch(lay.indexOf(w.crumb)) == 0, (
        "speaking, the line takes the row's slack (else its sentence starts half way along)")


def test_the_field_canvases_carry_no_display_title(win):
    """Trace and the Editor's room (Place, until it retired into the Editor) open straight onto their work:
    no NameLabel crown repeating a label. What Trace is for is said once -- its tab's tooltip and the
    page's accessible description; the room says it in its own accessible description."""
    doc = win.trace_doc
    assert not doc.findChildren(widgets.NameLabel), "Trace still wears a display title"
    i = win.tabs.indexOf(doc)
    assert doc.TAGLINE and win.tabs.tabToolTip(i) == doc.TAGLINE
    assert doc.accessibleDescription() == doc.TAGLINE
    room = win.editor_room
    assert not room.findChildren(widgets.NameLabel), "the Editor's room wears a display title"
    assert room.accessibleDescription() == room.TAGLINE


def test_place_says_its_status_on_the_canvas(win, app):
    """Place's status line is the canvas's note: pinned over the art's top-left (the bottom is where the
    floor, doors and contacts are), click-through, hidden when there is nothing to say, and inked by its
    state from the theme's fenced *_text tokens. (The Editor's room since the Place tab retired into it.)"""
    d = win.editor_room
    assert d.status is d.canvas.note and d.status.parentWidget() is d.canvas.viewport()
    from PySide6.QtCore import Qt as _Qt
    assert d.status.testAttribute(_Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    d.canvas.set_note("", "")
    assert d.status.isHidden()
    d.canvas.set_note("a wall here", "warn")
    assert not d.status.isHidden() and d.status.text() == "a wall here"
    assert d.canvas._ink["warn_text"].lower() in d.status.styleSheet().lower()
    root = d.layout()
    assert all(root.itemAt(i).widget() is not d.status for i in range(root.count())), "a row of its own again"


def test_trace_says_its_status_beside_generate(win):
    """Trace's status line rides its Generate row (the row's own empty width), not a row of its own
    under it -- a SpillRow, so it drops UNDER the controls when its sentence will not fit on one line
    beside them (beside, wrapped three lines deep, it cost more height than the row it replaced)."""
    d = win.trace_doc
    assert isinstance(d.out_row, widgets.SpillRow) and isinstance(d.status, widgets.LineNote)
    assert d.status.parentWidget() is d.out_row and d.out_row.isAncestorOf(d.gen_btn)
    root = d.layout()
    assert all(root.itemAt(i).widget() is not d.status for i in range(root.count())), "a row of its own again"


def test_a_line_note_spills_rather_than_wrapping_beside_its_row(app):
    """LineNote's width hint is its one-line length, so a SpillRow puts it beside its row only when the
    whole sentence fits there. Relations from the widgets' own hints, so the offscreen fonts cannot lie."""
    from PySide6.QtWidgets import QPushButton
    lead = QWidget()
    from PySide6.QtWidgets import QHBoxLayout as _H
    _H(lead).addWidget(QPushButton("Generate field project…"))
    note = widgets.LineNote("short")
    row = widgets.SpillRow(lead, note, margins=(0, 0, 0, 0))
    plain = QLabel("a sentence long enough to wrap " * 4)
    plain.setWordWrap(True)
    note.setText(plain.text())
    full = note.fontMetrics().horizontalAdvance(plain.text())
    assert note.sizeHint().width() >= full > plain.sizeHint().width(), "the hint is not the one-line length"
    note.setText("short")
    row.resize(row.sizeHint().width() + 5, 60)
    row._fit()
    assert not row.spilled(), "a note that fits must sit beside its row"
    note.setText(plain.text())
    row._fit()
    assert row.spilled(), "a note that cannot fit on one line beside the row must drop under it"


def test_trace_photo_and_tools_share_a_line_when_both_fit(app):
    """Trace's photo row (Open / file / Pitch) and its tools row ride ONE SpillRow: one line when the
    width holds both whole, two rows when it does not -- never one squeezed row (a shared HBox shaved
    the tool strip to a blank chip once). The tools row spans the width when it spills, so its own
    cut-out spill keeps the full row to decide on. A standalone page, sized whole (a child resized by
    hand is just re-laid by its parent); widths read off the rows' own asks."""
    from ff9mapkit.workspace.tracedoc import TraceDoc
    d = TraceDoc(pick_palette("dark"), shell.KIT, run=lambda *a, **k: None)
    top = d.top_row
    assert isinstance(top, widgets.SpillRow) and top.isAncestorOf(d.open_btn) and top.isAncestorOf(d.tools)
    d.show()
    pad = None
    for _ in range(2):                                   # settle the page once to learn its margins
        _pump(app)
        pad = d.width() - top.width()
    one_line = top._one_line_width()
    d.resize(pad + one_line + 4, 900)
    _pump(app)
    assert not top.spilled(), "both rows fit on one line, yet it spilled"
    d.resize(pad + one_line - 40, 900)
    _pump(app)
    assert top.spilled() and d.tool_row.width() >= top.width() - 2, "a spilled tools row must span the row"
    d.hide()
    d.deleteLater()
