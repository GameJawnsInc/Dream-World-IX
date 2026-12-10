"""The workspace rail: the segmented control above the tab strip that picks which group of tabs shows.

Fences the regroup by subject (Home / Fields / Maps / Battles / Assets / Play): every tab lives in exactly
one group, the strip reads in the group's order, and a rail click lands on the tab the strip shows first.
The last one was broken before the regroup -- the old Assets strip led with Battle (construction order)
while a click on Assets opened Import (list order).
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication                                     # noqa: E402

from ff9mapkit.workspace.shell import Workspace, _apply_app_theme             # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(scope="module")
def win(app):
    from ff9mapkit.editor.theme import pick_palette
    pal = pick_palette("dark")
    _apply_app_theme(app, pal)
    w = Workspace(pal)
    w.resize(1280, 820)
    w.show()
    app.processEvents()
    yield w
    w.close()


def test_the_rail_names_its_groups_by_subject(win):
    assert [n for n, _ in win._rail_groups] == ["Home", "Fields", "Maps", "Battles", "Assets", "Play"]
    assert [s.text() for s in win._rail_segs] == [n for n, _ in win._rail_groups]


def test_every_tab_is_in_exactly_one_group(win):
    pages = [win.tabs.widget(i) for i in range(win.tabs.count())]
    members = [w for _n, ms in win._rail_groups for w in ms]
    assert len(members) == len(set(members)), "a tab sits in two groups"
    assert set(members) == set(pages), "a tab no rail group reaches is a tab nobody finds"


def test_the_strip_reads_in_group_order(win):
    members = [w for _n, ms in win._rail_groups for w in ms]
    assert [win.tabs.widget(i) for i in range(win.tabs.count())] == members


@pytest.mark.parametrize("gi", range(6))
def test_a_rail_click_opens_the_tab_the_strip_shows_first(app, win, gi):
    home = win.tabs.currentWidget()
    try:
        win._activate_group(gi)
        app.processEvents()
        name, members = win._rail_groups[gi]
        shown = [win.tabs.widget(i) for i in range(win.tabs.count()) if win.tabs.isTabVisible(i)]
        assert shown == members, f"{name}: the strip shows exactly its group"
        assert win.tabs.currentWidget() is shown[0], f"{name}: the click lands on the strip's first tab"
        assert win._rail_segs[gi].isChecked()
    finally:
        win.tabs.setCurrentWidget(home)
        app.processEvents()


def test_the_subjects_land_where_their_names_say(win):
    g = dict(win._rail_groups)
    assert {win.import_field, win.trace_doc} <= set(g["Fields"]), "the two ways to start a field"
    assert {win.map, win.screenplay_doc, win.floorplan_doc, win.world_doc} == set(g["Maps"])
    assert {win.battle, win.summons_doc} == set(g["Battles"])
    assert {win.models_doc, win.sounds_doc} == set(g["Assets"])
    assert {win.build_deploy, win.story_state, win.item_equip, win.coop_doc} == set(g["Play"])
