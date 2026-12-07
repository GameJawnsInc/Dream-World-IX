"""The project tree's rows and the Inspector's card: what a row IS, what is wrong with it, what it is
tied to, and where it stands.

A review of the field editor found two panes that did not earn their width:

* THE TREE WAS ONE GLYPH. Every row under a field wore the same rounded square -- it read as a column
  of unticked checkboxes -- and "dimmed" meant "not set yet" for a single section but nothing for a
  list, with no words anywhere saying so.
* THE INSPECTOR RESTATED THE FORM. It printed the values the form beside it was already showing, put
  a row's problems LAST, said "2 object(s) with issues — select one to see" without saying which two,
  and knew nothing about the ties between rows (which choice an NPC opens, what sets a flag) or about
  where anything stood.

Every fence here is a relation, a property or a pixel colour -- never a text-derived width -- so
offscreen is sound.
"""
from __future__ import annotations

import os
import re

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt                            # noqa: E402
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter, QRegion          # noqa: E402
from PySide6.QtTest import QTest                                                  # noqa: E402
from PySide6.QtWidgets import (QApplication, QFormLayout, QLabel, QLineEdit,      # noqa: E402
                               QPushButton, QSizePolicy, QWidget)

from ff9mapkit.editor import fieldrefs, theme                                     # noqa: E402
from ff9mapkit.workspace import anim, icons, roomsketch, style                    # noqa: E402

_M = "T"                                              # open_field keys the member by its [field] NAME
_TOML = '''
[field]
name = "T"
id = 30100
area = 11

[walkmesh]
quad = [[-1200, 400], [1200, 400], [1200, -1800], [-1200, -1800]]

[player]
spawn = [0, -400]
face = 128

[music]
song = 42

[cutscene]
actors = ["bob"]
[[cutscene.steps]]
actor = "bob"
walk = "stage"

[[flag]]
name = "gate_open"
index = 8712

[[flag]]
name = "spare"
index = 8720

[[flag]]
name = "lonely"
index = 8721

[[npc]]
name = "bob"
preset = "vivi"
dialogue = "hi there"
pos = [0, 0]
face = 0
requires_flag = "gate_open"

[[npc]]
name = "ann"
preset = "vivi"
pos = [600, -900]
requires_flag = "declared_elsewhere"

[[npc]]
name = "typo"
preset = "vivvi"

[[prop]]
name = "staff"
prop = "barrel"
attach_to = "bob"

[[prop]]
prop = "barrel"
pos = [-700, -1200]

[[event]]
name = "lever"
message = "Click."
set_flag = ["gate_open", 1]
zone = [[700, -200], [1000, -200], [1000, -500], [700, -500]]

[[gateway]]
name = "door"
to = 100
entrance = 0
zone = [[-200, -1800], [200, -1800], [200, -1650], [-200, -1650]]

[[chest]]
pos = [-1000, 200]
item = ["Potion", 1]
flag = "spare"

[[marker]]
name = "stage"
pos = [0, -900]

[[choice]]
npc = "bob"
prompt = "Open the gate?"
[[choice.options]]
text = "Yes"
set_flag = ["gate_open", 1]
[[choice.options]]
text = "No"
'''


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def win(app, tmp_path):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.shell import Workspace, _apply_app_theme
    anim.set_enabled(False)                           # a test that leaves motion on strands real animations
    pal = pick_palette("dark")
    _apply_app_theme(app, pal)
    w = Workspace(pal)
    w.resize(1500, 800)
    w.show()
    p = tmp_path / "T.field.toml"
    p.write_text(_TOML, encoding="utf-8")
    assert w.open_field(str(p))
    w.tabs.setCurrentWidget(w.editor_page)
    _pump(app)
    # the Editor's card starts SHUT beside its room (direction B) -- one drag opens it, and the Editor keeps
    # that (a drag is a preference). The jumps below land on the Editor, so the card is opened there.
    sp = w._central_split
    sp.moveSplitter(sp.width() - 320, 2)
    _pump(app)
    assert sp.sizes()[2] > 0, f"the card did not open: {sp.sizes()}"
    yield w
    w.close()


def _pump(app, n=6):
    for _ in range(n):
        app.processEvents()


def _select(win, app, key):
    """Select a tree row the way the shipped jumps do (group header first, so its children exist)."""
    win._goto_tree_section(_M, key.split(":")[0])
    if ":" in key:
        win._select_object(_M, key)
    _pump(app)
    return win.tree.currentItem()


def _group(win, section):
    it = win._object_item(_M, section, kind="group")
    assert it is not None, f"no group row for {section}"
    return it


def _card(win) -> str:
    return win.insp_body.text()


def _links(win) -> list:
    return re.findall(r'href="goto:obj:T:([^"]+)"', _card(win))


def _img(icon):
    return icon.pixmap(16, 16).toImage()


def _mark(sk, key, kind=None):
    return next(m for m in sk.marks() if m.key == key and (kind is None or m.kind == kind))


def _painted_on(sk, ground) -> QImage:
    """The map as it lands on a ground: it paints no background of its own, so the test supplies the
    pane's (WITHOUT DrawWindowBackground, which would lay the widget's palette colour under it)."""
    img = QImage(sk.size(), QImage.Format.Format_ARGB32)
    img.fill(QColor(ground))
    p = QPainter(img)
    sk.render(p, QPoint(0, 0), QRegion(), QWidget.RenderFlag.DrawChildren)
    p.end()
    return img


# =========================================================================== the tree
def test_every_section_has_a_glyph_that_exists():
    """The map is a table of NAMES; a name with no drawing behind it is a blank slot in the tree."""
    from ff9mapkit.workspace import shell
    sections = [k for k, _ in shell._SINGLE] + [k for k, _ in shell._LISTS] + ["field", "camera"]
    for s in sections:
        assert s in shell._SECTION_ICON, f"[{s}] has no glyph of its own -- it falls back to the generic one"
        assert shell._SECTION_ICON[s] in icons._ICONS, f"[{s}] names an icon that is not drawn"
    lists = [shell._SECTION_ICON[k] for k, _ in shell._LISTS]
    assert len(set(lists)) == len(lists), "two lists share a glyph -- the tree cannot tell them apart"


def test_a_list_and_its_rows_wear_one_glyph_and_lists_differ(win, app):
    _select(win, app, "npc:0")
    _select(win, app, "prop:0")
    _select(win, app, "marker:0")
    npc_row = win._object_item(_M, "npc:0")
    prop_group, prop_row = _group(win, "prop"), win._object_item(_M, "prop:0")
    # (the NPC list itself wears a problem mark here -- one of its rows has a problem -- so the
    # list-and-row pairs compared are the ones with nothing wrong in them)
    assert _img(_group(win, "marker").icon(0)) == _img(win._object_item(_M, "marker:0").icon(0)), \
        "a marker row does not wear the Markers glyph"
    assert _img(prop_group.icon(0)) == _img(prop_row.icon(0))
    assert _img(npc_row.icon(0)) != _img(prop_row.icon(0)), \
        "an NPC and a prop wear the same glyph -- the column of identical squares is back"


def test_the_breadcrumb_wears_the_rows_glyph(win, app):
    _select(win, app, "npc:0")
    want = icons.pixmap("person", win.pal["text"], 14).toImage()
    shown = [lab.pixmap().toImage() for lab in win.crumb.findChildren(QLabel)
             if lab.pixmap() is not None and not lab.pixmap().isNull()]
    assert want in shown, "the breadcrumb's last crumb does not wear its tree row's glyph"


def test_an_empty_list_is_dimmed_like_an_unset_section_and_says_so(win, app):
    from ff9mapkit.workspace import shell
    muted = QColor(win.pal["muted"])
    empty, full = _group(win, "surface"), _group(win, "npc")
    assert empty.data(0, shell._DIM) is True and empty.foreground(0).color() == muted
    assert not full.data(0, shell._DIM) and full.foreground(0).color() != muted
    assert "shown dim" in empty.toolTip(0) and "shown dim" not in full.toolTip(0)
    unset, set_ = win._object_item(_M, "dialogue"), win._object_item(_M, "music")
    assert unset.data(0, shell._DIM) is True and "shown dim" in unset.toolTip(0), \
        "an unset section is dim with no words saying what dim means"
    assert not set_.data(0, shell._DIM) and "shown dim" not in set_.toolTip(0)


def test_the_first_row_undims_its_list(win, app):
    from ff9mapkit.workspace import shell
    win._doc(_M).data["surface"] = [{"footstep": "alt", "floor": 0}]
    win._refresh_objects(_M)
    _pump(app)
    assert not _group(win, "surface").data(0, shell._DIM)


def test_dim_rows_follow_a_theme_switch(win, app):
    """The dim ink is a BRUSH on the item, so no stylesheet re-tints it: a theme switch has to."""
    light = theme.pick_palette("light")
    assert light["muted"] != win.pal["muted"]
    win.retheme(light)
    _pump(app)
    assert _group(win, "surface").foreground(0).color() == QColor(light["muted"])


# =========================================================================== the card
def test_a_rows_problems_come_first(win, app):
    _select(win, app, "npc:2")
    body = _card(win)
    assert "unknown archetype" in body
    assert body.index("PROBLEMS") < body.index("unknown archetype") < body.index("SUMMARY"), \
        "the one thing wrong with this row is not the first thing its card says"


def test_a_plain_row_keeps_a_plain_card(win, app):
    """Headings only when there are two things to tell apart -- a barrel is not a report."""
    _select(win, app, "prop:1")
    body = _card(win)
    assert "SUMMARY" not in body and "PROBLEMS" not in body and "CONNECTIONS" not in body
    assert "barrel" in body


def test_an_npcs_card_links_to_what_it_is_tied_to(win, app):
    _select(win, app, "npc:0")
    assert set(_links(win)) == {"flag:0", "prop:0", "choice:0", "cutscene"}
    assert "CONNECTIONS" in _card(win)


def test_a_flags_card_lists_what_sets_and_reads_it(win, app):
    _select(win, app, "flag:0")
    assert set(_links(win)) == {"npc:0", "event:0", "choice:0"}
    body = _card(win)
    assert "when set, shows" in body and "set by" in body


def test_a_flag_nothing_uses_says_so(win, app):
    _select(win, app, "flag:2")
    assert "nothing in this field sets or reads it yet" in _card(win)
    assert not _links(win)


def test_a_link_selects_the_row_it_names(win, app):
    _select(win, app, "npc:0")
    win._inspect_link(f"goto:obj:{_M}:choice:0")
    _pump(app)
    assert win._payload(win.tree.currentItem())[2] == "choice:0"
    assert "bob" in _card(win) and f"goto:obj:{_M}:npc:0" in _card(win), "the choice does not link back"
    win._inspect_link(f"goto:obj:{_M}:cutscene")           # a single section is a row too
    _pump(app)
    assert win._payload(win.tree.currentItem())[2] == "cutscene"


def test_every_link_on_every_card_lands_on_a_real_row(win, app):
    """A link is a promise. Walk every row of the field and keep every one."""
    from ff9mapkit.workspace import shell
    data = win._doc(_M).data
    keys = [k for k, _ in shell._SINGLE if k in data]
    keys += [f"{sect}:{i}" for sect, _ in shell._LISTS for i in range(len(data.get(sect, []) or []))]
    seen = 0
    for key in keys:
        _select(win, app, key)
        for target in _links(win):
            win._goto_tree_section(_M, target.split(":")[0])     # build the target's group, as a click would
            assert win._object_item(_M, target) is not None, f"{key}'s card links to {target}, which is no row"
            seen += 1
    assert seen >= 12, f"only {seen} links were checked -- the fixture lost its ties"


def test_a_tie_is_a_link_once_and_a_bare_name_is_still_printed(win, app):
    _select(win, app, "npc:0")                  # requires_flag = one of THIS field's flags
    assert "shows when flag set" not in _card(win), "the gate is printed AND linked"
    _select(win, app, "npc:1")                  # requires_flag = a name no row here declares
    assert "shows when flag set: declared_elsewhere" in _card(win), \
        "a flag another file declares vanished from the card"
    _select(win, app, "prop:0")                 # held by an NPC of this field
    assert _card(win).count("held by") == 1


def test_a_list_and_the_field_name_the_rows_with_problems(win, app):
    _select(win, app, "npc")
    body = _card(win)
    assert "1 row with a problem" in body and f'href="goto:obj:{_M}:npc:2"' in body
    win._select_object(_M, "field")
    _pump(app)
    body = _card(win)
    assert f'href="goto:obj:{_M}:npc:2"' in body, "the field's tally does not say WHICH row"
    assert "object(s) with issues" not in body
    assert win._count_node_problems(_M) == len(win._problem_rows(_M)) >= 1


def test_the_tally_and_the_card_use_one_predicate(win, app):
    """Every row the field calls a problem shows that problem on its own card, and no other does."""
    from ff9mapkit.workspace import shell
    data = win._doc(_M).data
    bad = {k for k, _ in win._problem_rows(_M)}
    for sect in shell._PROBLEM_LISTS:
        for i, e in enumerate(data.get(sect, []) or []):
            assert (f"{sect}:{i}" in bad) == bool(win._node_problems(sect, e, _M))


def test_a_placed_row_says_where_it_stands_in_words(win, app):
    _select(win, app, "npc:0")
    assert "at 0, 0" in _card(win) and "facing south" in _card(win)


def test_a_gateway_says_where_its_player_lands(app, tmp_path, monkeypatch):
    """The other half of ``entrance`` lives in the TARGET field's file. Same words as the campaign
    check: a row for that entrance, or the one spawn."""
    from ff9mapkit import campaign as C
    from ff9mapkit import prefs
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace import shell
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    root = tmp_path / "demo"
    root.mkdir()
    mem = [C.Member(100, 30100, "GLADE", "borrow", 11, "", "GLADE/GLADE.field.toml", False),
           C.Member(101, 30101, "TRAIL", "borrow", 11, "", "TRAIL/TRAIL.field.toml", False)]
    plan = C.CampaignPlan(name="Demo", mod_folder="M", id_base=30100, flag_base=C.FIRST_SAFE_FLAG,
                          flags_per_field=64, entry_name="GLADE", entry_entrance=0,
                          members=mem, edges=[], seams=[])
    (root / "campaign.toml").write_text(C.render_campaign_toml(plan), encoding="utf-8")
    for nm in ("GLADE", "TRAIL"):
        (root / nm).mkdir()
    (root / "GLADE" / "GLADE.field.toml").write_text(
        '[field]\nid = 30100\nname = "GLADE"\narea = 11\n\n'
        '[[gateway]]\nname = "east"\nto = 30101\nentrance = 2\n\n'
        '[[gateway]]\nname = "west"\nto = 30101\nentrance = 5\n', encoding="utf-8")
    (root / "TRAIL" / "TRAIL.field.toml").write_text(
        '[field]\nid = 30101\nname = "TRAIL"\narea = 11\n\n[player]\nspawn = [0, 0]\n\n'
        '[[player.arrival]]\nentrance = 2\npos = [10, 20]\n', encoding="utf-8")
    w = shell.Workspace(pick_palette("dark"))
    try:
        assert w.open_campaign(root / "campaign.toml")
        w._on_expand(w._member_items["GLADE"])
        w._goto_row("GLADE", "gateway:0")
        _pump(app)
        body = w.insp_body.text()
        assert 'href="goto:obj:TRAIL:player"' in body and "its arrival 2" in body and "(10, 20)" in body, body
        w._goto_row("GLADE", "gateway:1")
        _pump(app)
        body = w.insp_body.text()
        assert "its spawn" in body and "no arrival for entrance 5" in body, body
        w._inspect_link("goto:obj:TRAIL:player")          # ...into a field whose rows were never built
        _pump(app)
        assert w._payload(w.tree.currentItem())[2] == "player"
        assert w._payload(w._ancestor_field(w.tree.currentItem()))[1] == "TRAIL"
    finally:
        w.close()


# =========================================================================== the room map
def test_the_map_shows_for_a_placed_row_and_picks_it(win, app):
    _select(win, app, "npc:0")
    sk = win.insp_sketch
    assert sk.isVisible() and sk.selected() == frozenset({"npc:0"})
    assert _mark(sk, "npc:0").xz == (0.0, 0.0)


@pytest.mark.parametrize("key", ["music", "flag:0", "cutscene"])
def test_the_map_stays_away_from_rows_with_no_place(win, app, key):
    _select(win, app, "npc:0")
    _select(win, app, key)
    assert not win.insp_sketch.isVisible(), f"a room map over a {key.split(':')[0]} row"


def test_a_list_picks_every_placed_row_of_its_kind(win, app):
    _select(win, app, "npc")
    assert win.insp_sketch.isVisible() and win.insp_sketch.selected() == frozenset({"npc:0", "npc:1"})


def test_the_field_shows_the_whole_room_with_nothing_picked(win, app):
    win._select_object(_M, "field")
    _pump(app)
    assert win.insp_sketch.isVisible() and win.insp_sketch.selected() == frozenset()
    assert {m.kind for m in win.insp_sketch.marks()} >= {"npc", "prop", "chest", "marker", "gateway",
                                                          "event", "spawn"}


def test_a_held_prop_is_shown_where_its_holder_stands(win, app):
    _select(win, app, "prop:0")
    assert win.insp_sketch.selected() == frozenset({"npc:0"})
    assert "the map shows bob" in _card(win), "the map picked another row and the card does not say why"


def test_a_choice_an_npc_asks_is_shown_at_that_npc(win, app):
    _select(win, app, "choice:0")
    assert win.insp_sketch.selected() == frozenset({"npc:0"})


def test_an_unplaced_row_says_so_instead_of_pointing_at_the_origin(win, app):
    _select(win, app, "npc:2")
    assert win.insp_sketch.isVisible() and win.insp_sketch.selected() == frozenset()
    assert "Not placed on the floor yet." in _card(win)


def test_the_floor_is_drawn_from_the_fields_own_table(win, app):
    assert len(roomsketch.outline(win._floor_tris(_M))) == 4, "a quad floor is four edges, no diagonal"
    assert win._floor_tris(_M) is win._floor_tris(_M), "the floor is re-read on every selection"


def test_north_is_up_and_east_is_right(win, app):
    """A WORLD view: +z up the map, +x to the right -- the frame every coordinate in the form uses."""
    _select(win, app, "npc:0")
    sk = win.insp_sketch
    bob, ann, stage = (sk.mark_pos(_mark(sk, k)) for k in ("npc:0", "npc:1", "marker:0"))
    assert bob.y() < stage.y(), "bob stands north of the stage mark and is drawn below it"
    assert abs(bob.x() - stage.x()) < 0.5
    assert ann.x() > stage.x() and abs(ann.y() - stage.y()) < 0.5


def test_no_mark_sits_under_the_n(win, app):
    _select(win, app, "npc:0")
    sk = win.insp_sketch
    edge = sk.width() - sk._gutter()
    for m in sk.marks():
        for p in ([m.xz] if m.xz is not None else list(m.poly)):
            assert sk._at(sk._view(), p).x() <= edge + 0.5, f"{m.label} is drawn in the N mark's strip"


def test_clicking_a_mark_selects_its_row(win, app):
    _select(win, app, "npc:0")
    sk = win.insp_sketch
    QTest.mouseClick(sk, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     sk.mark_pos(_mark(sk, "npc:1")).toPoint())
    _pump(app)
    assert win._payload(win.tree.currentItem())[2] == "npc:1"
    assert win.insp_sketch.selected() == frozenset({"npc:1"})
    QTest.mouseClick(sk, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     sk.mark_pos(_mark(sk, "player", "spawn")).toPoint())
    _pump(app)
    assert win._payload(win.tree.currentItem())[2] == "player"


def test_clicking_inside_a_zone_selects_it(win, app):
    _select(win, app, "npc:0")
    sk = win.insp_sketch
    QTest.mouseClick(sk, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     sk.mark_pos(_mark(sk, "event:0")).toPoint())
    _pump(app)
    assert win._payload(win.tree.currentItem())[2] == "event:0"


def test_hover_reaches_the_map_with_no_button_held(win, app):
    """Through Qt's own delivery: a button-less move is DROPPED for a widget without mouse tracking,
    and a fence that calls mouseMoveEvent itself would never notice."""
    _select(win, app, "npc:0")
    sk = win.insp_sketch
    assert sk.hasMouseTracking()
    at = sk.mark_pos(_mark(sk, "npc:1"))
    ev = QMouseEvent(QEvent.Type.MouseMove, at, QPointF(sk.mapToGlobal(at.toPoint())),
                     Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(sk, ev)
    assert sk.cursor().shape() == Qt.CursorShape.PointingHandCursor
    off = QPointF(2, sk.height() - 2)
    QApplication.sendEvent(sk, QMouseEvent(QEvent.Type.MouseMove, off, QPointF(sk.mapToGlobal(off.toPoint())),
                                           Qt.MouseButton.NoButton, Qt.MouseButton.NoButton,
                                           Qt.KeyboardModifier.NoModifier))
    assert sk.cursor().shape() != Qt.CursorShape.PointingHandCursor


def test_a_marks_tooltip_says_what_where_and_which_way():
    m = fieldrefs.Mark("npc:0", "npc", "bob", xz=(120.0, -1400.0), face=64)
    assert roomsketch.mark_words(m) == "bob — NPC, at 120, -1400, facing west"


def test_a_save_redraws_the_card_and_the_map(win, app):
    _select(win, app, "npc:0")
    lay = win.doc_host_lay
    form = next(lay.itemAt(i).widget() for i in range(lay.count())
                if lay.itemAt(i).widget() is not None
                and isinstance(lay.itemAt(i).widget().layout(), QFormLayout))
    pos = next(w for w in form.findChildren(QLineEdit) if w.accessibleName() == "Position (x, z)")
    pos.setText("300, -600")
    next(b for b in win.doc_scroll.footer().findChildren(QPushButton) if b.text() == "Save").click()
    _pump(app)
    assert win._doc(_M).data["npc"][0]["pos"] == [300, -600]
    assert _mark(win.insp_sketch, "npc:0").xz == (300.0, -600.0), "the map still shows the old place"
    assert "at 300, -600" in _card(win), "the card still says the old place"


def test_another_tabs_column_hides_the_whole_card_and_gives_it_back(win, app):
    _select(win, app, "npc:0")
    assert win.insp_sketch.isVisible()
    win.tabs.setCurrentWidget(win.behavior_doc)
    _pump(app)
    assert win.insp_body.isHidden() and win.insp_sketch.isHidden(), \
        "the room map stayed up over another tab's column"
    win.tabs.setCurrentWidget(win.editor_page)
    _pump(app)
    assert win.insp_sketch.isVisible() and not win.insp_body.isHidden()


def test_closing_the_project_takes_the_map_with_it(win, app, monkeypatch):
    """The card's text has always outlived its project; a CLICKABLE map of a closed field must not."""
    _select(win, app, "npc:0")
    assert win.insp_sketch.isVisible()
    monkeypatch.setattr(win, "_maybe_prompt_unsaved", lambda **_kw: True)
    win._close_project()
    _pump(app)
    assert not win.insp_sketch.isVisible()
    win._on_sketch_pick("npc:0")                # ...and a stray pick is a no-op, not a crash


def test_the_map_never_floors_the_pane(win):
    sk = win.insp_sketch
    assert sk.minimumSizeHint().width() == 0
    assert sk.sizePolicy().horizontalPolicy() == QSizePolicy.Policy.Ignored


def test_the_map_follows_the_text_size_dial(win, app):
    # The map's height is held to the PANE's width (test below), and since direction C a window too
    # narrow for both side panes shares the shortfall between them (panes.fit). Offscreen's stub font
    # DB roughly doubles the Editor's floor at 150 %, so at 1500 px the fit trims the card and the map
    # shrinks -- the fiction, not the dial (native 1280 / 150 %: the card went 171 -> 231 px). Give the
    # fiction room so this fence measures the dial alone.
    win.resize(2600, 800)
    _pump(app)
    _select(win, app, "npc:0")
    sk = win.insp_sketch
    h100 = sk.height()
    win._apply_text_scale(150)
    _pump(app)
    assert sk.height() == sk._height() >= h100
    assert sk.height() <= style.scale_px(roomsketch.HEIGHT, 150)
    assert sk._g() <= 1.5


def test_a_narrow_pane_gets_a_map_no_taller_than_it_is_wide(app):
    """The dial sets the height; a narrow pane at a large text size got a tall, mostly empty drawing."""
    sk = roomsketch.RoomSketch(theme.pick_palette("dark"), 150)
    assert sk.height() == style.scale_px(roomsketch.HEIGHT, 150)
    sk.fit_width(150)
    assert sk.height() == max(style.scale_px(roomsketch.MIN_HEIGHT, 150), int(150 * roomsketch.ASPECT))
    sk.fit_width(900)
    assert sk.height() == style.scale_px(roomsketch.HEIGHT, 150)
    sk.resize(140, sk.height())
    assert sk._g() < 1.5, "the marks grew with the dial in a pane that had no room for them"
    sk.deleteLater()


def test_the_card_sits_on_the_ground_the_map_was_measured_against(win, app):
    """The map paints no ground of its own: its two inks are fenced against ``bg``, so the pane had
    better BE ``bg``. Read from pixels -- a property is not a rendered colour."""
    _select(win, app, "music")                  # a text-only card: its corner is bare ground
    img = win._insp_scroll.grab().toImage()
    assert QColor(img.pixel(3, img.height() - 3)).name() == QColor(win.pal["bg"]).name()


@pytest.mark.parametrize("name", sorted(theme.THEMES))
def test_both_inks_clear_the_non_text_floor_in_every_theme(app, name):
    """Measured from the PAINTED pixels on the pane's ground: the selected row's ``focus`` and
    everything else's ``muted`` each need 3:1 as a drawing (WCAG non-text)."""
    pal = theme.THEMES[name]
    sk = roomsketch.RoomSketch(pal, 100)
    sk.resize(240, 150)
    marks = [fieldrefs.Mark("npc:0", "npc", "a", xz=(-400.0, 0.0)),
             fieldrefs.Mark("npc:1", "npc", "b", xz=(400.0, 0.0))]
    sk.set_room(marks, (), {"npc:0"})
    img = _painted_on(sk, pal["bg"])
    for key, token in (("npc:0", "focus"), ("npc:1", "muted")):
        at = sk.mark_pos(_mark(sk, key)).toPoint()
        ink = QColor(img.pixel(at)).name()
        assert ink != QColor(pal["bg"]).name(), f"{name}: nothing was painted where {key} stands"
        ratio = theme._contrast(ink, pal["bg"])
        assert ratio >= 3.0, f"{name}: the {token} mark is {ratio:.2f}:1 on the pane"
    sk.deleteLater()


@pytest.mark.parametrize("name", sorted(theme.THEMES))
def test_a_picked_zones_outline_clears_the_floor_too(app, name):
    """A zone is an OUTLINE, inked on a different line of the painter than a point mark -- so it gets
    its own measurement. A 2px axis-aligned stroke always covers one pixel row whole; that row is the
    stroke's true ink."""
    pal = theme.THEMES[name]
    sk = roomsketch.RoomSketch(pal, 100)
    sk.resize(240, 150)
    zone = fieldrefs.Mark("event:0", "event", "z", poly=((-300.0, 300.0), (300.0, 300.0),
                                                         (300.0, -300.0), (-300.0, -300.0)))
    sk.set_room([zone], (), {"event:0"})
    img = _painted_on(sk, pal["bg"])
    top = sk._at(sk._view(), (0.0, 300.0)).toPoint()          # the middle of its top edge
    best = max(theme._contrast(QColor(img.pixel(top.x(), top.y() + dy)).name(), pal["bg"])
               for dy in range(-3, 4))
    assert best >= 3.0, f"{name}: a picked zone's outline is {best:.2f}:1 on the pane"
    sk.deleteLater()


def test_the_picked_mark_is_bigger_not_only_another_colour(app):
    """Selection must survive a reader who cannot tell the two inks apart."""
    pal = theme.pick_palette("dark")
    sk = roomsketch.RoomSketch(pal, 100)
    sk.resize(240, 150)
    marks = [fieldrefs.Mark("npc:0", "npc", "a", xz=(-400.0, 0.0)),
             fieldrefs.Mark("npc:1", "npc", "b", xz=(400.0, 0.0))]
    sk.set_room(marks, (), {"npc:0"})
    img = _painted_on(sk, pal["bg"])
    bg = QColor(pal["bg"]).rgb()

    def painted(key):
        c = sk.mark_pos(_mark(sk, key)).toPoint()
        return sum(1 for dx in range(-9, 10) for dy in range(-9, 10)
                   if img.pixel(c.x() + dx, c.y() + dy) != bg)
    assert painted("npc:0") > painted("npc:1") * 1.5
