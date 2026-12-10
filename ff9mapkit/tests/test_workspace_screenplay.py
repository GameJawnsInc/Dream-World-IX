"""The Screenplay tab (workspace/screenplaydoc.py + its Qt-free half screenplayscan.py): what it reads, what it shows,
how it is fed and wired. Looked at with ``tools/gui_snap.py screenplay:*`` at 100/110/125/150 % in light and dark."""

from __future__ import annotations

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
from PySide6.QtWidgets import QApplication                                # noqa: E402

from ff9mapkit import prefs                                               # noqa: E402
from ff9mapkit.workspace import anim, shell                               # noqa: E402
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
    assert len(doc._items) == 6 and doc.tree.currentItem().text(0) == "S01  Up out of the Mist"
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
    shown = [k for k, it in doc._items.items() if not it.isHidden()]
    assert shown == [("talk", "B1")]
    doc.find.setText("")
    doc.speaker.setCurrentIndex(doc.speaker.findData("Lotte"))
    shown = [k for k, it in doc._items.items() if not it.isHidden()]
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
