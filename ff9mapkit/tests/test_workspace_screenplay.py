"""The Screenplay tab (workspace/screenplaydoc.py + its Qt-free half screenplayscan.py): what it reads, what it shows,
how it is fed and wired. Looked at with ``tools/gui_snap.py screenplay:*`` at 100/110/125/150 % in light and dark."""

from __future__ import annotations

import time

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")

from ff9mapkit import storyfile, storyreview                             # noqa: E402
from ff9mapkit.editor.theme import THEMES, derive, pick_palette        # noqa: E402
from ff9mapkit.workspace import panes                                    # noqa: E402
from ff9mapkit.workspace import screenplayscan as scan                   # noqa: E402

from .test_storyfile import CAMPAIGN, GOOD, MEMBERS                      # noqa: E402
from .test_storyreview import ROOM_TOML                                  # noqa: E402


@pytest.fixture
def campaign(tmp_path):
    (tmp_path / "campaign.toml").write_text(CAMPAIGN, encoding="utf-8")
    (tmp_path / "story.toml").write_text(GOOD, encoding="utf-8")
    for name, text in ROOM_TOML.items():
        (tmp_path / name).mkdir()
        (tmp_path / name / f"{name.lower()}.field.toml").write_text(text, encoding="utf-8")
    return tmp_path / "campaign.toml"


def story():
    s, probs = storyfile.parse(GOOD)
    assert probs == []
    return s


# =========================================================================== the Qt-free half
def test_load_reads_story_problems_and_rooms(campaign):
    res = scan.load(campaign)
    assert res["state"] == "ok" and res["error"] == ""
    assert [s["id"] for s in res["story"]["scene"]] == ["S01", "S02", "S03"]
    assert res["problems"] == []
    assert {r["name"] for r in res["rooms"]} == set(MEMBERS)


def test_load_says_when_there_is_no_story_or_it_is_broken(campaign):
    (campaign.parent / "story.toml").unlink()
    assert scan.load(campaign)["state"] == "nostory"
    (campaign.parent / "story.toml").write_text("[story\n", encoding="utf-8")
    res = scan.load(campaign)
    assert res["state"] == "error" and "not valid TOML" in res["error"]


def test_the_outline_holds_every_beat_once():
    groups = scan.outline(story())
    assert [g[1] for g in groups] == ["Act I. The Bells", "Act II. The Spur", "Optional ATEs",
                                      "Conversations along the path", "Lines that change"]
    keys = [k for _g, _t, rows in groups for k, _l, _d in rows]
    assert keys == [("scene", "S01"), ("scene", "S02"), ("scene", "S03"), ("ate", "ATE-A"), ("talk", "B1"),
                    ("changes", None)]
    s01 = groups[0][2][0]
    assert s01[1] == "S01  Up out of the Mist" and s01[2] == "M1 · On entry, until `arrived`"


def test_a_scene_in_no_act_is_still_shown():
    s = story()
    s["scene"][0]["act"] = "IX"
    assert scan.outline(s)[-4][1] == "Scenes in no act"
    assert scan.route(s)[-1][0] is None and scan.route(s)[-1][2][0][0] == "S01"


def test_the_route_runs_act_by_act():
    assert scan.route(story()) == [("I", "The Bells", [("S01", "Up out of the Mist", "M1")]),
                                   ("II", "The Spur", [("S02", "Nine bells", "HG_TOWER / HG_YARD_H"),
                                                       ("S03", "The tower", "HG_TOWER")])]


def test_the_filter_by_words_and_by_speaker():
    s = story()
    assert scan.matches(s, ("scene", "S01"), "basket")
    assert not scan.matches(s, ("scene", "S01"), "spur")
    assert scan.matches(s, ("scene", "S02"), "", "Lotte") and not scan.matches(s, ("scene", "S01"), "", "Lotte")
    assert scan.matches(s, ("talk", "B1"), "promise", "Freya")
    assert scan.matches(s, ("changes", None), "five spears") and not scan.matches(s, ("changes", None), "", "Freya")
    assert scan.all_speakers(s)[:2] == [("Lotte", 3), ("Freya", 2)]   # most lines first


def test_a_beat_page_shows_every_line_and_marks_one():
    s = story()
    html = scan.beat_html(s, "scene", s["scene"][1], colors={"Lotte": "#123456"}, hl=(1, 1), hl_color="#abcdef")
    assert "A light on the spur!" in html and "the knights&#x27; spears come up" in html
    assert "<a name='p0l1'></a>" in html and "<a name='p1l1'></a>" in html
    assert html.count("bgcolor='#abcdef'") == 1 and "Straight after S01" in html
    assert "style='color:#123456'" in html
    page = scan.beat_html(s, "scene", s["scene"][0], colors={}, rooms=[])
    assert "(cranks, then stops)" in page and "wait 30 frames: let it settle" in page
    assert "narration</td>" in page


def test_text_is_escaped_and_window_breaks_show():
    s = story()
    s["scene"][0]["part"][0]["lines"][2]["say"] = "<b>bold</b> & [PAGE]next"
    html = scan.beat_html(s, "scene", s["scene"][0], colors={})
    assert "&lt;b&gt;bold&lt;/b&gt; &amp; " in html and "(next window)" in html


def test_a_narration_part_says_so():
    s = story()
    del s["scene"][0]["part"][0]["cast"]
    assert "narration (no cast)" in scan.beat_html(s, "scene", s["scene"][0], colors={})


def test_room_text_and_changes_pages():
    s = story()
    rooms = [{"name": "HG_LIFT", "id": 31700, "title": "The Lift Landing", "events": [],
              "npcs": [{"name": "Old_Pell", "text": "Up.[PAGE]Mind.", "requires_flag": "arrived"}],
              "choices": [{"npc": "Old_Pell", "prompt": "Go?", "options": [{"text": "Yes", "reply": "Good."}]}]}]
    html = scan.room_html(s, rooms, ["HG_LIFT", "HG_YARD_H"])
    assert "M1 · The Lift Landing" in html and "after <code>arrived</code>" in html and "Yes → Good." in html
    assert "Not built yet" in html
    ch = scan.changes_html(s, rooms)
    assert "Five spears." in ch and "(not here)" in ch and "(adds)" in ch


def test_a_problem_points_at_its_beat_and_line():
    s = story()
    s["scene"][1]["part"][1]["lines"].append({"who": "Corvin", "say": "x"})
    probs = storyfile.lint(s, members=MEMBERS)
    (p,) = [p for p in probs if "Corvin" in p.text]
    assert scan.problem_target(p) == ("scene", "S02", 1, 2)
    assert scan.problem_text(p).startswith("Error: scene S02, part 2, line 3")
    assert scan.problem_target(storyfile.Problem("warning", ("story",), "x")) is None
    assert scan.problem_target(storyfile.Problem("error", ("line_change", 0), "x"))[0] == "changes"


@pytest.mark.parametrize("name", sorted(THEMES))
def test_speaker_and_act_colours_read_on_every_palette(name):
    """THE NINTH-GROUND LAW: a colour the tab invents is fenced on the grounds it is painted on -- speaker names on
    the page and on a marked line (text, 4.5), the route's act stretches on the tab's ground (a mark, 3.0)."""
    pal = derive(dict(pick_palette(name)))
    s = story()
    for col in scan.speaker_colors(s, pal["surface"], pal["selection_bg"]).values():
        for g in (pal["surface"], pal["selection_bg"]):
            assert storyreview.contrast(col, g) >= 4.5, (name, col, g)
    for col in scan.act_colors(s, pal).values():
        assert storyreview.contrast(col, pal["bg"]) >= 3.0, (name, col)
    # the picked station: its id in text ink on the selection ground (the route paints exactly these two)
    assert storyreview.contrast(pal["text"], pal["selection_bg"]) >= 4.5, name


def test_the_tab_keeps_both_shell_panes_shut():
    assert panes.TAB_SPECS["screenplay"] == panes.PaneSpec(None, None, "screenplay")


# =========================================================================== the Qt half
pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication, QLabel, QPushButton          # noqa: E402

from ff9mapkit import prefs                                               # noqa: E402
from ff9mapkit.workspace import anim, shell                               # noqa: E402
from ff9mapkit.workspace import screenplaydoc                             # noqa: E402
from ff9mapkit.workspace.screenplaydoc import ScreenplayDoc                # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    yield
    qt_drain()


def make_doc(**kw):
    return ScreenplayDoc(pick_palette("dark"), sync=True, **kw)


def test_construction_reads_nothing(app, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("the doc read at construction")
    monkeypatch.setattr(scan, "load", boom)
    doc = ScreenplayDoc(pick_palette("dark"))
    assert doc.guide_state == "noproject" and doc.result is None


def test_a_campaign_fills_every_part(app, campaign):
    doc = make_doc()
    doc.set_campaign(campaign)
    assert doc.guide_state is None and doc.result["state"] == "ok"
    assert len(doc._items) == 8 and doc.tree.currentItem().text(0) == "S01  Up out of the Mist"   # 6 beats + 2 acts
    assert "Last turn" in doc.page.toPlainText()
    assert "M1 · The Lift Landing" in doc.rooms.toPlainText() and "Up you come." in doc.rooms.toPlainText()
    assert doc.route.stops() == ["S01", "S02", "S03"] and doc.route._current == "S01"
    assert "3 scenes, 1 ATEs, 1 path talks, 14 lines" in doc.head_sum._full
    assert doc.problems.isHidden() and doc.probs_title.text() == "Problems: none"
    assert [doc.speaker.itemData(i) for i in range(doc.speaker.count())][:3] == ["", "Lotte", "Freya"]


def test_picking_on_the_route_or_the_outline_shows_the_beat(app, campaign):
    doc = make_doc()
    doc.set_campaign(campaign)
    doc.route.picked.emit("S02")
    assert doc._current == ("scene", "S02") and "A light on the spur!" in doc.page.toPlainText()
    assert doc.tree.currentItem() is doc._items[("scene", "S02")]
    assert "HG_YARD_H" in doc.rooms.toPlainText() and "Not built yet" in doc.rooms.toPlainText()
    doc.tree.setCurrentItem(doc._items[("talk", "B1")])
    assert doc._current == ("talk", "B1") and "Why did you stop me?" in doc.page.toPlainText()
    assert doc.route._current is None                      # a talk is no station
    doc.tree.setCurrentItem(doc._items[("changes", None)])
    assert "Five spears." in doc.page.toPlainText()


def test_a_problem_goes_to_its_line(app, campaign):
    path = campaign.parent / "story.toml"
    path.write_text(GOOD.replace('{who = "Lotte", say = "Visitors!"}',
                                 '{who = "Lotte", say = "Visitors!"},\n  {who = "Pell", say = "Hm."}'),
                    encoding="utf-8")
    doc = make_doc()
    doc.set_campaign(campaign)
    assert doc.problems.count() == 1 and not doc.problems.isHidden()
    assert doc.probs_title.text() == "Problems (1)" and "1 error(s)" in doc.head_sum._full
    doc.problems.setCurrentRow(0)
    assert doc._current == ("scene", "S03") and doc._hl == (0, 1)
    assert doc.pal["selection_bg"].lower() in doc.page.toHtml().lower()


def test_the_filter_hides_what_does_not_match(app, campaign):
    doc = make_doc()
    doc.set_campaign(campaign)
    doc.find.setText("promise")
    shown = [k for k, it in doc._items.items() if not it.isHidden() and k[0] != "act"]
    assert shown == [("talk", "B1")]
    doc.find.setText("")
    doc.speaker.setCurrentIndex(doc.speaker.findData("Lotte"))
    shown = [k for k, it in doc._items.items() if not it.isHidden() and k[0] != "act"]
    assert shown == [("scene", "S02"), ("scene", "S03"), ("ate", "ATE-A")]
    hidden_groups = [doc.tree.topLevelItem(i).text(0) for i in range(doc.tree.topLevelItemCount())
                     if doc.tree.topLevelItem(i).isHidden()]
    assert hidden_groups == ["Act I. The Bells", "Conversations along the path", "Lines that change"]


def test_no_story_a_broken_story_and_reload(app, campaign):
    (campaign.parent / "story.toml").unlink()
    doc = make_doc()
    doc.set_campaign(campaign)
    assert doc.guide_state == "nostory"
    (campaign.parent / "story.toml").write_text("[story\n", encoding="utf-8")
    doc.reload()
    assert doc.guide_state == "error" and "not valid TOML" in doc.result["error"]
    (campaign.parent / "story.toml").write_text(GOOD, encoding="utf-8")
    doc.reload()
    assert doc.guide_state is None
    doc.clear()
    assert doc.guide_state == "noproject" and doc.result is None


def test_the_empty_state_creates_a_starter_story_and_links_the_guide(app, campaign):
    """The no-story page named a repo path ("docs/STORY_FILES.md") an installed kit does not have. It now offers
    Create story.toml (a starter that lints clean: one act, one scene in the campaign's first room) and a
    Story file guide button that opens the web page; it never writes over a file."""
    story_toml = campaign.parent / "story.toml"
    story_toml.unlink()
    opened = []
    doc = make_doc(open_url=opened.append)
    doc.set_campaign(campaign)
    assert doc.guide_state == "nostory"
    words = " ".join(lb.text() for lb in doc._guide_page.findChildren(QLabel))
    assert "docs/STORY_FILES.md" not in words and "Active Time Events" in words
    btns = {b.text(): b for b in doc._guide_page.findChildren(QPushButton)}
    btns["Story file guide"].click()
    assert opened == [screenplaydoc.STORY_GUIDE_URL] and opened[0].startswith("https://")
    btns["Create story.toml"].click()
    assert story_toml.is_file() and doc.guide_state is None
    assert doc.result["state"] == "ok" and doc.result["problems"] == [], doc.result["problems"]
    assert [storyfile.beat_rooms("scene", s) for s in doc.result["story"]["scene"]] == [[MEMBERS[0]]]
    story_toml.write_text(GOOD, encoding="utf-8")         # a file that appeared: Create leaves it alone
    doc._create_story()
    assert story_toml.read_text(encoding="utf-8") == GOOD


def test_a_stale_read_is_dropped(app, campaign):
    doc = make_doc()
    doc.set_campaign(campaign)
    doc._on_loaded((doc._gen - 1, {"state": "nostory", "path": None, "story": None, "problems": [], "rooms": [],
                                   "error": ""}))
    assert doc.guide_state is None and doc.result["state"] == "ok"


def test_the_worker_read_lands(app, campaign):
    import time
    doc = ScreenplayDoc(pick_palette("dark"))
    doc.set_campaign(campaign)
    assert doc.guide_state == "loading"
    for _ in range(300):
        app.processEvents()
        if doc.result is not None:
            break
        time.sleep(0.01)
    assert doc.guide_state is None and doc.result["state"] == "ok"


def test_a_read_that_lands_after_the_doc_is_gone_is_dropped(app, campaign, monkeypatch):
    """A window closed mid-read: the worker finds its doc deleted and says nothing (no raise on the thread)."""
    import threading

    import shiboken6
    gate, raised = threading.Event(), []
    monkeypatch.setattr(threading, "excepthook", lambda args: raised.append(args.exc_value))

    def slow(path, plan=None):
        gate.wait(5)
        return scan.load(path, plan)

    doc = ScreenplayDoc(pick_palette("dark"), reader=slow)
    doc.set_campaign(campaign)
    (worker,) = [t for t in threading.enumerate() if t.name == "screenplay-read"]
    shiboken6.delete(doc)
    gate.set()
    worker.join(5)
    assert not worker.is_alive() and raised == []


def test_open_and_review_go_through_their_seams(app, campaign):
    opened, wrote = [], []
    doc = make_doc(open_file=opened.append, write_review=lambda p: wrote.append(p) or p.with_name("r.html"))
    doc.set_campaign(campaign)
    doc.open_btn.click()
    doc.review_btn.click()
    assert opened == [campaign.parent / "story.toml", campaign.parent / "r.html"]
    assert wrote == [campaign.parent / "story.toml"] and "Wrote r.html" in doc.note.text()


def test_retheme_and_scale_reach_what_the_sheet_cannot(app, campaign):
    doc = make_doc()
    doc.set_campaign(campaign)
    doc.show_beat(("scene", "S02"))
    light = pick_palette("light")
    doc.retheme(light)
    assert doc.route._pal["bg"] == light["bg"] and doc.pal["text"] == light["text"]
    assert scan.act_colors(doc._story(), derive(dict(light)))["I"] == doc.route._colors["I"]
    assert doc._current == ("scene", "S02") and "A light on the spur!" in doc.page.toPlainText()
    h = doc.route.sizeHint().height()
    f = doc.route.font()
    f.setPointSizeF(f.pointSizeF() * 1.5)
    doc.route.setFont(f)
    doc.set_scale(150)
    assert doc.route.sizeHint().height() > h, "the route's size comes from its font"


def test_the_user_split_stands(app, campaign):
    doc = make_doc()
    doc.set_campaign(campaign)
    doc.resize(1200, 700)
    doc.show()
    app.processEvents()
    doc._size_split()
    first = doc.split.sizes()
    doc.split.splitterMoved.emit(10, 1)
    doc.split.setSizes([300, 500, 400])
    doc._size_split()
    assert doc.split.sizes() != first and doc._user_split
    doc.hide()


# =========================================================================== the shell's wiring
@pytest.fixture
def win(app, tmp_path, monkeypatch):
    from ff9mapkit import config
    from ff9mapkit.editor import jobs
    game = tmp_path / "game"
    game.mkdir()
    monkeypatch.setenv("FF9_GAME_PATH", str(game))
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, probe, lambda: [])
    monkeypatch.setattr(jobs, "detect_game_mod", lambda repo_root=None: None)
    monkeypatch.setattr(jobs, "detect_deploy_target", lambda repo_root=None: ("FF9CustomMap", None))
    monkeypatch.setattr(jobs, "scroll_out_dir", lambda repo_root: tmp_path / "scroll")
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    anim.set_enabled(False)
    shell._apply_app_theme(app, pick_palette("dark"))
    w = shell.Workspace(pick_palette("dark"))
    w.screenplay_doc._sync = True                          # the read inline, so the fence needs no event loop
    yield w
    w.hide()


def test_the_shell_builds_the_tab_where_it_belongs(win):
    doc = win.screenplay_doc
    i = win.tabs.indexOf(doc)
    assert i >= 0 and win.tabs.tabText(i) == "Screenplay" and win.tabs.tabToolTip(i) == doc.TAGLINE
    assert win._tab_ids[doc] == "screenplay"
    maps = dict(win._rail_groups)["Maps"]
    assert maps[:2] == [win.map, doc]


def test_opening_and_closing_a_project_feeds_the_tab(win, campaign, tmp_path):
    assert win.open_campaign(campaign)
    doc = win.screenplay_doc
    assert doc._campaign[0] == campaign and doc.result["state"] == "ok"
    win._close_project()
    assert doc.guide_state == "noproject" and doc._campaign is None


def test_a_theme_and_a_text_size_reach_the_tab(win, campaign):
    """The call sites: the shell's theme and dial fan-outs spend the doc's retheme / set_scale."""
    seen = []
    doc = win.screenplay_doc
    doc.retheme = lambda pal: seen.append(("theme", pal["bg"]))
    doc.set_scale = lambda s: seen.append(("scale", s))
    light = pick_palette("light")
    win.retheme(light)
    win._apply_text_scale(125)
    assert ("theme", light["bg"]) in seen and ("scale", 125) in seen


# =========================================================================== editing (rung 5)
from PySide6.QtTest import QTest                                          # noqa: E402

from ff9mapkit import storyedit                                           # noqa: E402


def editing(campaign, mode="lines", key=("scene", "S01"), hl=None, **kw):
    doc = make_doc(**kw)
    doc.set_campaign(campaign)
    doc.modes.set_current(mode)
    doc.show_beat(key, hl=hl)
    return doc


def s01_lines(doc):
    return storyedit.lines_of(doc._story(), "scene", "S01", 0)


def on_disk(campaign):
    """The story as the file now reads (its parse notes -- an empty new line's "its say is empty" -- aside)."""
    return storyfile.load(campaign.parent / "story.toml")[0]


def test_typing_a_line_is_one_undo_step(app, campaign):
    heard = []
    doc = editing(campaign, hl=(0, 2), on_history=lambda: heard.append(1))
    le = doc.lines_ed
    assert le.text.toPlainText() == "He is with me." and le.who.currentText() == "Freya"
    for typed in ("He is", "He is WITH", "He is WITH me."):            # three keystrokes' worth: one step
        le.text.setPlainText(typed)
    assert s01_lines(doc)[2] == {"who": "Freya", "say": "He is WITH me."}
    assert le.list.item(2).text() == "Freya: He is WITH me."
    assert doc.has_unsaved() and doc.save_btn.isEnabled() and doc.head_sum._full.startswith("Unsaved changes · ")
    assert len(doc._history) == 1 and doc.undo_label() == "edit a line" and heard
    assert doc.on_undo() == "Undone: edit a line"
    assert s01_lines(doc)[2]["say"] == "He is with me." and not doc.has_unsaved()
    assert le.text.toPlainText() == "He is with me."                  # the editor shows the story undone
    doc.on_redo()
    assert s01_lines(doc)[2]["say"] == "He is WITH me." and doc.can_undo() and not doc.can_redo()


def test_the_route_gives_its_height_to_the_editor(app, campaign):
    doc = editing(campaign, mode="read")
    assert not doc.route_scroll.isHidden()
    doc.modes.set_current("lines")
    assert doc.route_scroll.isHidden()
    doc.modes.set_current("details")
    assert doc.route_scroll.isHidden()
    doc.modes.set_current("read")
    assert not doc.route_scroll.isHidden()


def test_every_field_of_a_line_edits_it(app, campaign):
    doc = editing(campaign, hl=(0, 0))
    le = doc.lines_ed
    le.who.setEditText("Lotte")
    QTest.keyClicks(le.do, ", slowly")
    QTest.keyClicks(le.note, "check the pause")
    assert s01_lines(doc)[0] == {"who": "Lotte", "do": "cranks, then stops, slowly",
                                 "say": "Last turn... and... there.", "note": "check the pause"}
    le.list.setCurrentRow(4)                                           # the wait
    assert not le._form.isRowVisible(le.text) and le._form.isRowVisible(le.wait)
    le.wait.setValue(45)
    assert s01_lines(doc)[4] == {"wait": 45, "note": "let it settle"}
    assert len(doc._history) == 4                                       # one step per field


def test_add_move_change_kind_and_remove_a_line(app, campaign):
    doc = editing(campaign, hl=(0, 2))
    le = doc.lines_ed
    before = copy_story(doc)
    le.add_btn.click()                       # after Freya's line; the line before hers is Steiner's: he answers
    assert le.list.currentRow() == 3 and s01_lines(doc)[3] == {"who": "Steiner", "say": ""}
    le.text.setPlainText("Then speak.")
    le.up_btn.click()
    assert [storyedit.line_text(ln) for ln in s01_lines(doc)][1:4] == ["salute", "Then speak.", "He is with me."]
    i = le.kind_pick.findData("narration")
    le.kind_pick.setCurrentIndex(i)
    le.kind_pick.activated.emit(i)
    assert s01_lines(doc)[2] == {"narration": "Then speak."}
    assert not le._form.isRowVisible(le.who) and le.text_label.text() == "Narration"
    le.remove_btn.click()
    assert len(s01_lines(doc)) == 5 and le.list.count() == 5
    while doc.can_undo():
        doc.on_undo()
    assert doc._story() == before and not doc.has_unsaved()


def copy_story(doc):
    import copy
    return copy.deepcopy(doc._story())


def test_details_edit_the_title_the_start_and_the_act(app, campaign):
    doc = editing(campaign, mode="details", key=("scene", "S03"))
    f = doc.details_ed.fields
    f["title"].end(False)
    QTest.keyClicks(f["title"], ", at night")
    doc._refresh_lists()                                                # (typing re-lints when it pauses)
    assert doc._items[("scene", "S03")].text(0) == "S03  The tower, at night"
    starts = f["starts"]
    i = starts.findData("after")
    starts.setCurrentIndex(i)
    starts.activated.emit(i)
    f = doc.details_ed.fields                                           # rebuilt: the start's own field
    assert "talk_to" not in f and "after_scene" in f and "talk_to" not in doc._story()["scene"][2]
    j = f["after_scene"].findData("S02")
    f["after_scene"].activated.emit(j)
    acts = f["act"]
    acts.activated.emit(acts.findData("I"))
    b = storyedit.find_beat(doc._story(), "scene", "S03")
    assert (b["starts"], b["after_scene"], b["act"]) == ("after", "S02", "I")
    act_one = doc._items[("act", "I")]
    assert [act_one.child(k).data(0, 0x0100)[1] for k in range(act_one.childCount())] == ["S01", "S03"]
    assert [p.text for p in doc.result["problems"] if p.level == "error"] == []


def test_a_parts_room_and_cast_and_an_acts_title(app, campaign):
    doc = editing(campaign, mode="details", key=("scene", "S02"))
    f = doc.details_ed.fields
    f["part1.room"].setEditText("HG_LIFT")
    f["part0.cast"].selectAll()
    QTest.keyClicks(f["part0.cast"], "Lotte, Pell")
    parts = storyedit.find_beat(doc._story(), "scene", "S02")["part"]
    assert parts[1]["room"] == "HG_LIFT" and parts[0]["cast"] == ["Lotte", "Pell"]
    doc.show_beat(("act", "II"))
    f = doc.details_ed.fields
    f["title"].selectAll()
    QTest.keyClicks(f["title"], "The Thistle Spur")
    doc._refresh_lists()
    assert doc._items[("act", "II")].text(0) == "Act II. The Thistle Spur"
    assert doc.route._acts[1][1] == "The Thistle Spur"


def test_a_refused_edit_is_said_and_changes_nothing(app, campaign):
    doc = editing(campaign, mode="details", key=("scene", "S01"))
    before = copy_story(doc)
    doc.details_ed.fields["title"].selectAll()
    QTest.keyClicks(doc.details_ed.fields["title"], "\b")              # the title emptied: refused
    assert doc._story() == before and not doc.can_undo()
    assert doc.note.text().startswith("Not changed: a scene needs a title")


def test_the_outline_moves_scenes_within_their_act_and_acts(app, campaign):
    doc = editing(campaign, mode="read", key=("scene", "S02"))
    assert not doc.up_beat.isEnabled() and doc.down_beat.isEnabled()  # first of act II
    doc.down_beat.click()
    assert [s["id"] for s in doc._story()["scene"]] == ["S01", "S03", "S02"]
    assert doc.route.stops() == ["S01", "S03", "S02"] and doc._current == ("scene", "S02")
    doc.show_beat(("act", "II"))
    assert "S03" in doc.page.toPlainText() and doc.up_beat.isEnabled()
    doc.up_beat.click()
    assert [a["id"] for a in doc._story()["act"]] == ["II", "I"] and doc.route.stops()[0] == "S03"
    doc.on_undo()
    doc.on_undo()
    assert [s["id"] for s in doc._story()["scene"]] == ["S01", "S02", "S03"] and not doc.has_unsaved()


def test_save_writes_a_file_that_reads_back(app, campaign):
    doc = editing(campaign, hl=(0, 2))
    doc.lines_ed.text.setPlainText("He is WITH me.")
    doc.lines_ed.add_btn.click()
    assert doc.save() and not doc.has_unsaved() and not doc.save_btn.isEnabled()
    assert on_disk(campaign) == doc._story()
    assert "Unsaved" not in doc.head_sum._full and doc.note.text() == "Saved story.toml."


def test_save_does_not_write_over_an_outside_edit_unless_told(app, campaign):
    answers = []
    doc = editing(campaign, hl=(0, 2), ask=lambda what: answers.pop(0))
    doc.lines_ed.text.setPlainText("He is WITH me.")
    path = campaign.parent / "story.toml"
    path.write_text(path.read_text(encoding="utf-8") + "\n# an outside note\n", encoding="utf-8")
    answers[:] = ["cancel"]
    assert not doc.save() and "changed outside the tab" in doc.last_error
    assert "# an outside note" in path.read_text(encoding="utf-8") and doc.has_unsaved()
    answers[:] = ["overwrite"]
    assert doc.save() and on_disk(campaign) == doc._story()
    assert ".bak" in doc.last_note                                      # its comment went to a .bak
    doc.lines_ed.text.setPlainText("He is with me, truly.")
    path.write_bytes(path.read_bytes())                                 # rewritten, the same bytes
    assert doc.save()                                                   # an unchanged file is no outside edit
    path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    doc.lines_ed.text.setPlainText("He is with me.")
    answers[:] = ["reload"]
    assert doc.save() and not doc.has_unsaved()                         # the file won; the edit is gone
    assert s01_lines(doc)[2]["say"] == "He is with me, truly."


def test_reload_and_a_switch_ask_about_unsaved_edits(app, campaign):
    answers = []
    doc = editing(campaign, hl=(0, 2), ask=lambda what: answers.pop(0))
    doc.lines_ed.text.setPlainText("Edited.")
    answers[:] = ["cancel"]
    doc.reload_btn.click()
    assert s01_lines(doc)[2]["say"] == "Edited." and doc.has_unsaved()
    answers[:] = ["cancel"]
    assert doc.resolve_unsaved() is False
    answers[:] = ["save"]
    assert doc.resolve_unsaved() and on_disk(campaign) == doc._story()
    doc.lines_ed.text.setPlainText("Edited again.")
    answers[:] = ["discard"]
    doc.reload_btn.click()
    assert s01_lines(doc)[2]["say"] == "Edited." and not doc.has_unsaved()


def test_the_review_page_waits_for_a_save(app, campaign):
    wrote = []
    doc = editing(campaign, hl=(0, 2), write_review=lambda p: wrote.append(p) or p, open_file=lambda p: None)
    doc.lines_ed.text.setPlainText("Edited.")
    doc.review_btn.click()
    assert wrote == [] and doc.note.text().startswith("Save first")


def test_a_problem_picked_in_lines_mode_picks_its_line(app, campaign):
    path = campaign.parent / "story.toml"
    path.write_text(GOOD.replace('{who = "Lotte", say = "Visitors!"}',
                                 '{who = "Lotte", say = "Visitors!"},\n  {who = "Pell", say = "Hm."}'),
                    encoding="utf-8")
    doc = editing(campaign, key=("scene", "S01"))
    doc.problems.setCurrentRow(0)
    assert doc._current == ("scene", "S03") and doc.lines_ed.list.currentRow() == 1
    assert doc.lines_ed.who.currentText() == "Pell"
    doc.lines_ed.who.setEditText("Lotte")                               # the fix, made where the problem points
    doc._refresh_lists()
    assert doc.result["problems"] == [] and doc.probs_title.text() == "Problems: none"


def test_acts_and_changes_have_no_lines_to_edit(app, campaign):
    doc = editing(campaign, key=("act", "I"))
    assert doc.lines_ed.message.text().startswith("An act holds scenes") and doc.lines_ed.list.isHidden()
    doc.show_beat(("changes", None))
    assert "read-only here for now" in doc.lines_ed.message.text()


def test_the_shells_undo_ctrl_s_and_save_all_reach_the_tab(win, campaign):
    assert win.open_campaign(campaign)
    doc = win.screenplay_doc
    win.tabs.setCurrentWidget(doc)
    assert win._local_undo_doc() is doc
    doc.edit("edit a note", lambda s: storyedit.set_beat(s, "scene", "S01", "note", "from the shell"))
    assert win.act_undo.isEnabled() and win.act_undo.toolTip() == "Undo edit a note (Ctrl+Z)"
    win._undo()
    assert "note" not in doc._story()["scene"][0] and win.act_redo.isEnabled()
    win._redo()
    win._save_shortcut()                                                # Ctrl+S on this tab: its story.toml
    assert not doc.has_unsaved() and on_disk(campaign)["scene"][0]["note"] == "from the shell"
    doc.edit("edit a note", lambda s: storyedit.set_beat(s, "scene", "S01", "note", "saved by Save All"))
    win.tabs.setCurrentWidget(win.map)                                  # Save All saves it from any tab
    win._save_all(quiet=True)
    assert on_disk(campaign)["scene"][0]["note"] == "saved by Save All"


def test_a_project_switch_asks_about_the_story(win, campaign, monkeypatch):
    assert win.open_campaign(campaign)
    doc = win.screenplay_doc
    doc._asker = lambda what: "cancel"
    doc.edit("edit a note", lambda s: storyedit.set_beat(s, "scene", "S01", "note", "kept"))
    monkeypatch.setenv("QT_QPA_PLATFORM", "a-real-screen")              # past the headless early return
    assert win._maybe_prompt_unsaved() is False                        # Cancel: the switch does not happen
    win._close_project()
    assert win.campaign_path is not None and doc._story()["scene"][0]["note"] == "kept"
    doc._asker = lambda what: "discard"
    win._close_project()
    assert win.campaign_path is None and doc.guide_state == "noproject"


def test_the_lines_keys_work_in_the_whole_window(win, campaign):
    """Delete / Insert / Alt+Up on the lines list, pressed in the real window: the shell's own Delete belongs to the
    field tree, which this tab's shut side pane hides -- a clash would make Qt fire neither."""
    from PySide6.QtCore import Qt as _Qt
    assert win.open_campaign(campaign)
    doc = win.screenplay_doc
    win.tabs.setCurrentWidget(doc)
    win.show()
    win.activateWindow()
    doc.modes.set_current("lines")
    doc.show_beat(("scene", "S01"), hl=(0, 2))
    lst = doc.lines_ed.list
    lst.setFocus()
    QApplication.processEvents()
    QTest.keyClick(lst, _Qt.Key.Key_Delete)
    assert len(s01_lines(doc)) == 4
    QTest.keyClick(lst, _Qt.Key.Key_Insert)
    assert len(s01_lines(doc)) == 5 and doc.lines_ed.list.currentRow() == 3
    lst.setFocus()
    QTest.keyClick(lst, _Qt.Key.Key_Up, _Qt.KeyboardModifier.AltModifier)
    assert doc.lines_ed.list.currentRow() == 2 and s01_lines(doc)[2]["say"] == ""


# =========================================================================== reviewing (rung 6)
from ff9mapkit import storyverdicts                                       # noqa: E402


def review_on_disk(campaign):
    return storyverdicts.load(campaign.parent / storyverdicts.FILE_NAME)


def test_a_verdict_is_saved_at_once_and_a_second_press_clears_it(app, campaign):
    doc = editing(campaign, mode="read", key=("scene", "S02"))
    assert doc.review_box.isVisible() or not doc.review_box.isHidden()
    doc.verdict_btns["rework"].click()
    assert review_on_disk(campaign) == ({"S02": {"verdict": "rework", "note": ""}}, [])
    assert doc.verdict_btns["rework"].isChecked() and not doc.verdict_btns["keep"].isChecked()
    assert doc._items[("scene", "S02")].text(0) == "S02  rework · Nine bells"
    doc.verdict_btns["cut"].click()
    assert review_on_disk(campaign)[0]["S02"]["verdict"] == "cut" and not doc.verdict_btns["rework"].isChecked()
    doc.verdict_btns["cut"].click()
    assert review_on_disk(campaign) == ({}, []) and doc._items[("scene", "S02")].text(0) == "S02  Nine bells"
    assert not doc.has_unsaved()                                        # the review is not the story's edit


def test_a_note_saves_when_typing_pauses_or_anything_drops_it(app, campaign):
    doc = editing(campaign, mode="lines", key=("scene", "S01"))
    QTest.keyClicks(doc.verdict_note, "tight opening")
    assert review_on_disk(campaign) == ({}, []) and doc._review_timer.isActive()   # not yet: typing
    assert doc.resolve_unsaved()                                       # the shell's question saves it first
    assert review_on_disk(campaign)[0] == {"S01": {"verdict": None, "note": "tight opening"}}
    doc.show_beat(("scene", "S03"))
    assert doc.verdict_note.text() == "" and "scene" in doc.verdict_note.placeholderText()
    QTest.keyClicks(doc.verdict_note, "and this")
    assert "S03" not in review_on_disk(campaign)[0]                    # still typing
    deadline = time.monotonic() + 5                                    # the pause: the 600 ms timer, waited for on
    while "S03" not in review_on_disk(campaign)[0] and time.monotonic() < deadline:   # the file (a fixed wait
        QTest.qWait(50)                                                # lost to a loaded -n 6 run)
    assert review_on_disk(campaign)[0]["S03"]["note"] == "and this" and not doc._review_timer.isActive()
    doc.show_beat(("scene", "S01"))
    assert doc.verdict_note.text() == "tight opening"


def test_the_strip_is_for_beats_only(app, campaign):
    doc = editing(campaign, mode="read", key=("talk", "B1"))
    assert not doc.review_box.isHidden() and "conversation" in doc.verdict_note.placeholderText()
    doc.show_beat(("act", "I"))
    assert doc.review_box.isHidden()
    doc.show_beat(("changes", None))
    assert doc.review_box.isHidden()


def test_the_outline_filters_by_verdict_with_counts(app, campaign):
    (campaign.parent / storyverdicts.FILE_NAME).write_text(
        '[[verdict]]\nid = "S01"\nverdict = "keep"\n\n[[verdict]]\nid = "S03"\nverdict = "rework"\n'
        '\n[[verdict]]\nid = "B1"\nnote = "hm"\n', encoding="utf-8")
    doc = editing(campaign, mode="read")
    texts = [doc.verdict_pick.itemText(i) for i in range(doc.verdict_pick.count())]
    assert texts == ["All verdicts", "Not marked yet (3)", "Keep (1)", "Rework (1)", "Cut (0)"]

    def shown():
        return [k for k, it in doc._items.items() if not it.isHidden() and k[0] != "act"]
    doc.verdict_pick.setCurrentIndex(doc.verdict_pick.findData("rework"))
    assert shown() == [("scene", "S03")]
    doc.verdict_pick.setCurrentIndex(doc.verdict_pick.findData("none"))
    assert shown() == [("scene", "S02"), ("ate", "ATE-A"), ("talk", "B1")]   # a note alone is not a verdict
    doc.show_beat(("scene", "S02"))
    doc.verdict_btns["keep"].click()                                   # marked: it leaves "not marked yet"
    assert ("scene", "S02") not in shown() and doc.verdict_pick.itemText(2) == "Keep (2)"


def test_copy_and_paste_notes_speak_the_review_pages_text(app, campaign):
    doc = editing(campaign, mode="read", key=("scene", "S03"))
    doc.verdict_btns["rework"].click()
    QTest.keyClicks(doc.verdict_note, "one more beat")
    doc.copy_notes_btn.click()                                         # (it saves the waiting note first)
    assert QApplication.clipboard().text() == "Test Heights script review notes\n- S03: rework -- one more beat"
    assert review_on_disk(campaign)[0]["S03"]["note"] == "one more beat"
    QApplication.clipboard().setText("Test Heights script review notes\n- S01: keep\n- S03: cut -- no\n"
                                     "- Room HG_LIFT: note -- brighter (from an earlier page)\n")
    doc.paste_notes_btn.click()
    v = review_on_disk(campaign)[0]
    assert v["S01"] == {"verdict": "keep", "note": ""} and v["S03"]["verdict"] == "rework"   # ours stood
    assert v["Room HG_LIFT"] == {"verdict": None, "note": "brighter"}  # a page key the tab does not mark: kept
    assert doc.note._full == "Took 2 verdict(s) and note(s) from the clipboard. Kept the tab's own on S03 (they differ)."
    assert doc._items[("scene", "S01")].text(0) == "S01  keep · Up out of the Mist"
    assert "Review: keep" in doc._items[("scene", "S01")].toolTip(0)
    QApplication.clipboard().setText("nothing here")
    doc.paste_notes_btn.click()
    assert doc.note.text().startswith("The clipboard holds no review notes")


def test_a_broken_review_file_is_said_and_mended_by_the_next_save(app, campaign):
    (campaign.parent / storyverdicts.FILE_NAME).write_text(
        '[[verdict]]\nid = "S01"\nverdict = "maybe"\n', encoding="utf-8")
    doc = editing(campaign, mode="read", key=("scene", "S01"))
    rows = [doc.problems.item(i).text() for i in range(doc.problems.count())]
    assert any("verdict is one of keep, rework, cut" in r for r in rows) and doc.probs_title.text() == "Problems (1)"
    doc.problems.setCurrentRow(0)                                       # it points at no scene: nothing moves
    assert doc._current == ("scene", "S01")
    doc.verdict_btns["keep"].click()
    assert review_on_disk(campaign) == ({"S01": {"verdict": "keep", "note": ""}}, [])
    assert doc.probs_title.text() == "Problems: none"


# ---- the same file written by somebody else while the tab is open (a session leaves its remarks there)
REMARK = '- "Nine bells" is said twice.\n- Let Lotte cut in earlier.'
SEEN = {"S01": {"verdict": "keep", "note": "tight"}}


def write_review(campaign, verdicts):
    (campaign.parent / storyverdicts.FILE_NAME).write_text(storyverdicts.dumps(verdicts), encoding="utf-8")


def note(text, verdict=None):
    return {"verdict": verdict, "note": text}


def wait_for_the_pause(doc):
    """The typing pause's own save (a 600 ms timer), waited for on the timer: a fixed wait loses to a loaded run."""
    assert doc._review_timer.isActive()
    deadline = time.monotonic() + 5
    while doc._review_timer.isActive() and time.monotonic() < deadline:
        QTest.qWait(20)
    assert not doc._review_timer.isActive()


def in_the_note_field(doc):
    """The cursor in the note field of a shown tab, as when the author types there."""
    doc.show()
    doc.activateWindow()
    doc.verdict_note.setFocus()
    QApplication.processEvents()
    assert doc.verdict_note.hasFocus()


def test_a_remark_written_outside_stays_and_is_shown_by_the_next_save(app, campaign):
    write_review(campaign, SEEN)
    doc = editing(campaign, mode="read", key=("scene", "S02"))
    write_review(campaign, {**SEEN, "S03": note(REMARK), "Room HG_LIFT": note("brighter")})
    doc.verdict_btns["rework"].click()
    assert review_on_disk(campaign) == ({**SEEN, "S03": note(REMARK), "Room HG_LIFT": note("brighter"),
                                         "S02": note("", "rework")}, [])
    assert "Let Lotte cut in earlier." in doc._items[("scene", "S03")].toolTip(0)
    assert "S03" in doc.note._full and "outside the tab" in doc.note._full and not doc.note.isHidden()
    assert "S01" not in doc.note._full and "S02" not in doc.note._full   # those are as the tab had them
    doc.show_beat(("scene", "S03"))
    assert doc.verdict_note.text() == REMARK


@pytest.mark.parametrize("by", ["the next save", "Reload"])
def test_what_was_changed_or_taken_out_outside_is_so_in_the_tab_too(app, campaign, by):
    write_review(campaign, {**SEEN, "S03": note(REMARK), "B1": note("", "cut")})
    doc = editing(campaign, mode="read", key=("scene", "S02"))
    write_review(campaign, {"S01": note("tight", "rework"), "B1": note("", "cut")})   # S03's remark was dealt with
    (doc.reload_btn if by == "Reload" else doc.verdict_btns["keep"]).click()
    assert review_on_disk(campaign)[0] == {"S01": note("tight", "rework"), "B1": note("", "cut"),
                                           **({} if by == "Reload" else {"S02": note("", "keep")})}
    assert doc._items[("scene", "S01")].text(0) == "S01  rework · Up out of the Mist"
    assert "Review" not in doc._items[("scene", "S03")].toolTip(0)
    assert "S01" in doc.note._full and "S03" in doc.note._full and "B1" not in doc.note._full
    assert doc.verdict_pick.itemText(doc.verdict_pick.findData("rework")) == "Rework (1)"


def test_a_scene_changed_here_and_outside_loses_neither(app, campaign):
    write_review(campaign, {"S02": note("Whose bells?", "keep")})
    doc = editing(campaign, mode="read", key=("scene", "S02"))
    write_review(campaign, {"S02": note("Whose bells?\n" + REMARK, "cut")})
    QTest.keyClicks(doc.verdict_note, " Hers.")
    doc.verdict_btns["rework"].click()
    joined = note("Whose bells? Hers.\n" + REMARK, "rework")            # the owner's verdict, and both notes
    assert review_on_disk(campaign) == ({"S02": joined}, [])
    assert doc.verdict_note.text() == joined["note"] and doc.verdict_btns["rework"].isChecked()
    assert "S02" in doc.note._full and "cut" in doc.note._full          # the verdict that gave way is named


def test_typing_on_in_a_note_a_remark_was_joined_to_loses_neither(app, campaign):
    doc = editing(campaign, mode="read", key=("scene", "S02"))
    in_the_note_field(doc)
    QTest.keyClicks(doc.verdict_note, "tight")
    write_review(campaign, {"S02": note(REMARK)})
    wait_for_the_pause(doc)
    assert review_on_disk(campaign)[0] == {"S02": note("tight\n" + REMARK)}
    assert doc.verdict_note.hasFocus() and doc.verdict_note.text() == "tight\n" + REMARK
    QTest.keyClicks(doc.verdict_note, " opening")                       # the cursor stood where the author left it
    assert doc.resolve_unsaved()
    assert review_on_disk(campaign)[0] == {"S02": note("tight opening\n" + REMARK)}
    doc.hide()


def test_the_cursor_keeps_its_place_when_a_remark_above_it_goes(app, campaign):
    write_review(campaign, {"S02": note("- a\n- b? yes")})
    doc = editing(campaign, mode="read", key=("scene", "S02"))
    in_the_note_field(doc)
    doc.verdict_note.setCursorPosition(len("- a\n- b"))
    QTest.keyClicks(doc.verdict_note, "ell")
    write_review(campaign, {"S02": note("- b? yes\n- c")})              # "- a" was dealt with, "- c" is new
    wait_for_the_pause(doc)
    assert doc.verdict_note.text() == "- bell? yes\n- c"
    QTest.keyClicks(doc.verdict_note, "s")
    assert doc.resolve_unsaved() and review_on_disk(campaign)[0] == {"S02": note("- bells? yes\n- c")}
    doc.hide()


def test_a_note_read_again_is_the_one_typed_on(app, campaign):
    write_review(campaign, {"S02": note("Whose bells?")})
    doc = editing(campaign, mode="read", key=("scene", "S02"))
    in_the_note_field(doc)
    write_review(campaign, {"S02": note(REMARK)})
    doc.reload()
    assert doc.verdict_note.hasFocus() and doc.verdict_note.text() == REMARK
    doc.verdict_note.end(False)
    QTest.keyClicks(doc.verdict_note, " Yes.")
    assert doc.resolve_unsaved()
    assert review_on_disk(campaign)[0] == {"S02": note(REMARK + " Yes.")}
    doc.hide()


def test_a_deleted_review_file_is_written_whole_again_and_said(app, campaign):
    write_review(campaign, {**SEEN, "S03": note(REMARK)})
    doc = editing(campaign, mode="read", key=("scene", "S02"))
    (campaign.parent / storyverdicts.FILE_NAME).unlink()
    doc.verdict_btns["keep"].click()
    assert review_on_disk(campaign)[0] == {**SEEN, "S03": note(REMARK), "S02": note("", "keep")}
    assert "story.review.toml was gone" in doc.note._full


@pytest.mark.parametrize("broken", [
    b'[[verdict]]\nid = "S01"\nnote = "one "quoted" word"\n',           # a session's slip: not TOML
    b'[verdict]\nid = "S01"\nnote = "one entry, not a list"\n',
    b'[[verdicts]]\nid = "S01"\nnote = "the wrong name"\n',
    '[[verdict]]\nid = "S01"\nnote = "d\u00e9j\u00e0 vu"\n'.encode("latin-1"),
], ids=["not-toml", "one-table", "wrong-name", "not-utf-8"])
def test_a_review_file_that_cannot_be_read_is_not_written_over(app, campaign, broken):
    write_review(campaign, SEEN)
    doc = editing(campaign, mode="read", key=("scene", "S02"))
    path = campaign.parent / storyverdicts.FILE_NAME
    path.write_bytes(broken)
    doc.verdict_btns["rework"].click()
    QTest.keyClicks(doc.verdict_note, "slow")
    doc.show_beat(("scene", "S03"))
    doc.verdict_btns["keep"].click()
    assert path.read_bytes() == broken and [p.name for p in campaign.parent.glob("*.bak*")] == []
    assert doc.note._full.startswith("The review was not saved: story.review.toml ")
    rows = [doc.problems.item(i).text() for i in range(doc.problems.count())]
    assert len(rows) == 1 and rows[0].startswith("Error: story.review.toml ")
    assert doc._items[("scene", "S02")].text(0) == "S02  rework · Nine bells"   # the marks wait in the tab...
    doc.reload_btn.click()                                              # ...through a re-read that fails too
    assert path.read_bytes() == broken and doc._items[("scene", "S01")].text(0).startswith("S01  keep")
    assert doc._items[("scene", "S02")].text(0) == "S02  rework · Nine bells"
    write_review(campaign, {**SEEN, "B1": note(REMARK)})                # mended, with a remark more
    doc.reload_btn.click()
    assert review_on_disk(campaign) == ({**SEEN, "B1": note(REMARK), "S02": note("slow", "rework"),
                                         "S03": note("", "keep")}, [])
    assert "not saved" not in doc.note._full and doc.probs_title.text() == "Problems: none"
    assert doc.verdict_btns["keep"].isChecked()


def test_marks_that_could_not_be_saved_are_not_left_behind_unasked(app, campaign):
    answers = []
    doc = editing(campaign, mode="read", key=("scene", "S02"), ask=lambda what: answers.pop(0)[what])
    path = campaign.parent / storyverdicts.FILE_NAME
    path.write_text("not toml [", encoding="utf-8")
    assert doc.resolve_unsaved()                                        # nothing marked here: nothing to ask
    doc.verdict_btns["rework"].click()
    answers[:] = [{"review": "cancel"}]
    assert doc.resolve_unsaved() is False and answers == []
    answers[:] = [{"review": "leave"}]
    assert doc.resolve_unsaved() is True and answers == [] and path.read_text(encoding="utf-8") == "not toml ["
    assert doc.note._full.startswith("The review was not saved")
    path.write_text("", encoding="utf-8")                               # mended: saved on the way out, unasked
    assert doc.resolve_unsaved() and review_on_disk(campaign)[0] == {"S02": note("", "rework")}
    assert doc.note._full == "" and doc.probs_title.text() == "Problems: none"
    path.write_text("not toml [", encoding="utf-8")
    doc.verdict_btns["cut"].click()
    doc.clear()                                                         # left: they are not asked about again
    assert doc.resolve_unsaved() and path.read_text(encoding="utf-8") == "not toml ["


def test_marks_wait_while_the_story_cannot_be_read_either(app, campaign):
    story_file, path = campaign.parent / "story.toml", campaign.parent / storyverdicts.FILE_NAME
    doc = editing(campaign, mode="read", key=("scene", "S02"))
    path.write_text("not toml [", encoding="utf-8")
    doc.verdict_btns["rework"].click()
    story_file.write_text("[story\n", encoding="utf-8")
    doc.reload()
    assert doc.guide_state == "error" and doc.review_unsaved()
    story_file.write_text(GOOD, encoding="utf-8")
    write_review(campaign, SEEN)
    doc.reload()
    assert doc.guide_state is None and review_on_disk(campaign)[0] == {**SEEN, "S02": note("", "rework")}
    assert doc.verdict_btns["rework"].isChecked()


def test_another_campaign_brings_its_own_review(app, campaign):
    other = campaign.parent / "other" / "campaign.toml"
    other.parent.mkdir()
    for name in ("campaign.toml", "story.toml"):
        (other.parent / name).write_bytes((campaign.parent / name).read_bytes())
    write_review(other, {"S03": note("", "cut")})
    meanwhile = []

    def reader(path, plan=None):
        res = scan.load(path, plan)
        while meanwhile:
            meanwhile.pop()()
        return res

    doc = editing(campaign, mode="read", key=("scene", "S02"), reader=reader)
    QTest.keyClicks(doc.verdict_note, "slow")                           # a note still typed goes to its own story,
    meanwhile.append(lambda: QTest.keyClicks(doc.verdict_note, "er"))   # typed on while the other one is read too
    doc.set_campaign(other)
    assert review_on_disk(campaign)[0] == {"S02": note("slower")}
    (campaign.parent / storyverdicts.FILE_NAME).write_text("not toml [", encoding="utf-8")
    doc.set_campaign(campaign)
    doc.show_beat(("scene", "S02"))
    doc.verdict_btns["keep"].click()
    doc.set_campaign(other)                                             # one no save could write is not taken along
    assert doc._review == {"S03": note("", "cut")} and not doc.review_unsaved() and doc.note._full == ""
    assert review_on_disk(other) == ({"S03": note("", "cut")}, [])


@pytest.mark.parametrize("what", ["a verdict", "a note"])
def test_a_mark_made_while_the_file_is_read_again_survives_the_read(app, campaign, what):
    meanwhile = []

    def reader(path, plan=None):
        res = scan.load(path, plan)                                     # read...
        for act in meanwhile:
            act()                                                       # ...and marked before the tab has it
        return res

    write_review(campaign, SEEN)
    doc = editing(campaign, mode="read", key=("scene", "S02"), reader=reader)
    meanwhile.append(doc.verdict_btns["keep"].click if what == "a verdict" else
                     lambda: QTest.keyClicks(doc.verdict_note, "slow"))
    doc.reload()
    meanwhile.clear()
    want = note("", "keep") if what == "a verdict" else note("slow")
    assert doc._review["S02"] == want and doc.verdict_btns["keep"].isChecked() == (what == "a verdict")
    assert doc.verdict_note.text() == want["note"]
    doc.show_beat(("scene", "S03"))
    doc.verdict_btns["cut"].click()
    assert review_on_disk(campaign)[0] == {**SEEN, "S02": want, "S03": note("", "cut")}


def test_paste_notes_joins_what_was_written_outside(app, campaign):
    doc = editing(campaign, mode="read", key=("scene", "S02"))
    write_review(campaign, {"S03": note(REMARK)})
    QApplication.clipboard().setText("Test Heights script review notes\n- S03: rework -- too long\n")
    doc.paste_notes_btn.click()
    assert review_on_disk(campaign)[0] == {"S03": note("too long\n" + REMARK, "rework")}
    assert doc.note._full.startswith("Took 1 verdict(s) and note(s) from the clipboard.")
    assert "S03" in doc.note._full and "outside the tab" in doc.note._full


def test_the_review_page_starts_from_the_review_file(app, campaign):
    from ff9mapkit import storyreview
    (campaign.parent / storyverdicts.FILE_NAME).write_text(
        '[[verdict]]\nid = "S02"\nverdict = "cut"\nnote = "too long"\n', encoding="utf-8")
    out, data = storyreview.write(campaign.parent / "story.toml")
    assert data["verdicts"] == {"S02": {"v": "cut", "n": "too long"}}
    html = out.read_text(encoding="utf-8")
    assert "D.verdicts" in html and '"too long"' in html
