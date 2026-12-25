"""The Workspace picks the save bit for a new flag -- and for a new chest.

"The next number after this field's own flags" was the old pick. Every field counts from the same place,
so every field's first flag was save bit 8712: two rooms' chests opened together, and in a campaign 8712
is also the first member's automatic cutscene flag. A chest was added with no flag at all, which sent its
author to add one by hand -- the place the same number got typed again.

A chest's flag CAN be automatic, as long as it is chosen once and written in the row: a stored number does
not move when rows are added or reordered. So the Workspace fills it in at "Add chest".

Offscreen is sound here: every fence is the file's data or a line edit's text.
"""
from __future__ import annotations

import os
import tomllib

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication, QFormLayout, QLineEdit, QPushButton   # noqa: E402

from ff9mapkit import build, campaign, flags                                      # noqa: E402
from ff9mapkit.workspace import anim                                              # noqa: E402

_ROOM = '''[field]
name = "{name}"
id = {fid}
area = 11

[walkmesh]
quad = [[-1200, 400], [1200, 400], [1200, -1800], [-1200, -1800]]

[player]
spawn = [0, -400]

'''
_LOOSE_EXTRA = '''[[flag]]
name = "gate_open"
index = 8712

[[event]]
name = "lever"
message = "Click."
once = true
flag = 8713
zone = [[700, -200], [1000, -200], [1000, -500], [700, -500]]
'''
_AUTO_ROWS = '''[[cutscene]]
once = true
steps = [{ say = "hello" }]

[[event]]
name = "tread"
message = "Click."
once = true
zone = [[700, -200], [1000, -200], [1000, -500], [700, -500]]
'''


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _window(app):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.shell import Workspace, _apply_app_theme
    anim.set_enabled(False)
    pal = pick_palette("dark")
    _apply_app_theme(app, pal)
    w = Workspace(pal)
    w.resize(1500, 800)
    w.show()
    return w


def _close(w):
    w._maybe_prompt_unsaved = lambda **_kw: True      # a test that leaves an edit must not open a dialog
    w.close()


def _pump(app, n=6):
    for _ in range(n):
        app.processEvents()


@pytest.fixture
def tmp_path(tmp_path):
    """A folder with nothing beside it. A new flag keeps clear of the campaigns beside its own, and beside pytest's folder
    for this test lie those of the tests before it, some of which are campaigns."""
    alone = tmp_path / "alone"
    alone.mkdir()
    return alone


@pytest.fixture
def loose(app, tmp_path):
    w = _window(app)
    p = tmp_path / "T.field.toml"
    p.write_text(_ROOM.format(name="T", fid=30100) + _LOOSE_EXTRA, encoding="utf-8")
    assert w.open_field(str(p))
    w.tabs.setCurrentWidget(w.editor_page)
    _pump(app)
    yield w
    _close(w)


def _campaign(app, tmp_path, k, shared, starts=()):
    """``starts``: the first story flag of each room, for a campaign whose rows say them."""
    members = [campaign.Member(300, 30100, "A", "borrow", 11, "", "A/A.field.toml", False),
               campaign.Member(301, 30101, "B", "borrow", 11, "", "B/B.field.toml", False)]
    for m, n in zip(members, starts):
        m.flags = (n,)
    plan = campaign.CampaignPlan(name="C", mod_folder="M", id_base=30100, flag_base=flags.FIRST_SAFE_FLAG,
                                 flags_per_field=k, entry_name="A", entry_entrance=0, members=members,
                                 edges=[], seams=[])
    plan.flags = [{"name": "boss_dead", "index": shared}]        # shared flags live above every block
    (tmp_path / "campaign.toml").write_text(campaign.render_campaign_toml(plan), encoding="utf-8")
    for m in members:
        (tmp_path / m.name).mkdir()
        (tmp_path / m.toml_rel).write_text(
            _ROOM.format(name=m.name, fid=m.new_id) + (_AUTO_ROWS if m.name == "A" else ""), encoding="utf-8")
    w = _window(app)
    assert w.open_campaign(tmp_path / "campaign.toml")
    w.tabs.setCurrentWidget(w.editor_page)
    _pump(app)
    return w


@pytest.fixture
def camp(app, tmp_path):
    """Two members; blocks 64 wide from 8712: A = 8712-8775, B = 8776-8839. A has rows that take automatic
    once-flags (its cutscene 8712, its event 8713)."""
    w = _campaign(app, tmp_path, 64, 8840)
    yield w
    _close(w)


@pytest.fixture
def tight_camp(app, tmp_path):
    """The same two members with FOUR flags each: A = 8712-8715 (8712 and 8713 taken by its automatic
    rows), B = 8716-8719. The shared flag sits at 8720, the first bit above both blocks."""
    w = _campaign(app, tmp_path, 4, 8720)
    yield w
    _close(w)


def _input(win, label):
    lay = win.doc_host_lay
    form = next(lay.itemAt(i).widget() for i in range(lay.count())
                if lay.itemAt(i).widget() is not None
                and isinstance(lay.itemAt(i).widget().layout(), QFormLayout))
    return next(w for w in form.findChildren(QLineEdit) if w.accessibleName() == label)


def _add(win, app, member, kind):
    win._add_list_item(member, kind)
    _pump(app)
    return win._doc(member).data[kind][-1]


# =========================================================================== a field in no campaign
def test_a_new_flag_steps_around_every_number_the_file_writes_down(loose, app):
    """8713 is not in the [[flag]] list -- it is an event's raw once-flag -- and it is just as taken."""
    assert _add(loose, app, "T", "flag")["index"] == 8714
    assert _add(loose, app, "T", "flag")["index"] == 8715


def test_a_new_chest_comes_with_its_flag(loose, app):
    first = _add(loose, app, "T", "chest")
    assert first["flag"] == 8714
    assert _input(loose, "Opened-flag").text() == "8714", "the form it lands in shows the number"
    second = _add(loose, app, "T", "chest")
    assert second["flag"] == 8715, "two chests never share one"
    # its flag is clean; the one thing its card says is true -- both new chests sit at [0, 0] until placed
    got = loose._node_problems("chest", second, "T")
    assert all("too close to chest #0" in p for p in got), got


def test_the_added_chest_is_saved_with_its_flag_and_the_build_takes_it(loose, app, tmp_path):
    _add(loose, app, "T", "chest")
    next(b for b in loose.doc_scroll.footer().findChildren(QPushButton) if b.text() == "Save").click()
    _pump(app)
    saved = tomllib.loads((tmp_path / "T.field.toml").read_text(encoding="utf-8"))
    assert saved["chest"][-1]["flag"] == 8714
    problems = build.validate(build.FieldProject.load(tmp_path / "T.field.toml"))
    assert [s for s in problems if "[[chest]]" in s and "flag" in s] == []


def test_the_pick_steps_around_an_open_journeys_flags(loose, app):
    from types import SimpleNamespace
    loose.manifest = SimpleNamespace(flags=[{"name": "met_quina", "index": 8714}])
    assert _add(loose, app, "T", "flag")["index"] == 8715


def test_nothing_free_says_so_instead_of_guessing(loose, app):
    loose._free_flag = lambda *_a: None
    assert "flag" not in _add(loose, app, "T", "chest"), "no flag is the honest answer; Problems asks for one"
    assert any("needs a flag" in p for p in loose._node_problems("chest", loose._doc("T").data["chest"][-1], "T"))
    row = _add(loose, app, "T", "flag")
    assert row["index"] == 0 and loose._node_problems("flag", row, "T"), "0 is refused out loud"


# =========================================================================== a campaign member
def test_a_members_flag_comes_from_the_top_of_its_own_block(camp, app):
    """NOT 8712: that is the first member's automatic cutscene flag, and what every field used to pick."""
    assert _add(camp, app, "A", "flag")["index"] == 8775
    assert _add(camp, app, "B", "flag")["index"] == 8839, "another member's first flag is another bit"


def test_a_members_chests_get_their_own_bits(camp, app):
    a1, a2 = _add(camp, app, "A", "chest"), _add(camp, app, "A", "chest")
    b1 = _add(camp, app, "B", "chest")
    assert (a1["flag"], a2["flag"], b1["flag"]) == (8775, 8774, 8839)
    assert _input(camp, "Opened-flag").text() == "8839"
    for member in ("A", "B"):                                    # ...and the campaign lint agrees
        camp._doc(member).save()
    errors, warnings = campaign.lint_campaign(camp.plan, camp.campaign_path.parent)
    assert [e for e in errors if "flag" in e.lower()] == []
    assert [w for w in warnings if "chest" in w.lower()] == []


def test_two_full_members_never_fall_back_to_the_same_number(tight_camp, app):
    """A full block falls back to the range above every block -- which is every field's fallback. The
    pick there looks at the other fields' rows too (an open field's unsaved ones included)."""
    win = tight_camp
    assert [_add(win, app, "A", "flag")["index"] for _ in range(2)] == [8715, 8714], "A's block is now full"
    assert _add(win, app, "A", "flag")["index"] == 8721, "above both blocks, past the shared flag at 8720"
    assert [_add(win, app, "B", "event")["flag"] for _ in range(4)] == [8719, 8718, 8717, 8716]
    assert _add(win, app, "B", "event")["flag"] == 8722, "not 8721: that is A's, and A has not been saved"
    assert _add(win, app, "A", "chest")["flag"] == 8723


def test_a_full_room_gets_more_flags_in_its_row(app, tmp_path, monkeypatch):
    """Where the rows of the campaign say each room's flags, a full one is given another block: nobody else's flags move,
    and the new row's flag is still the room's own."""
    w = _campaign(app, tmp_path, 4, 9000, starts=(10000, 10004))
    try:
        path = tmp_path / "campaign.toml"
        text = path.read_text(encoding="utf-8")
        assert [_add(w, app, "A", "chest")["flag"] for _ in range(2)] == [10003, 10002]      # 10000 and 10001: its scene, its event
        assert path.read_text(encoding="utf-8") == text
        assert _add(w, app, "A", "chest")["flag"] == 10011
        assert path.read_text(encoding="utf-8") == text.replace("flags = 10000", "flags = [10000, 10008]")
        assert "A had used all of its story flags, so its row in campaign.toml has 4 more now" in w.statusBar().currentMessage()
        assert [_add(w, app, "A", "event")["flag"] for _ in range(4)] == [10010, 10009, 10008, 10015]
        assert w.plan.members[0].flags == (10000, 10008, 10012) == campaign.load_campaign(path).members[0].flags
        assert _add(w, app, "B", "chest")["flag"] == 10007
        for member in ("A", "B"):
            w._doc(member).save()
        errors, warnings = campaign.lint_campaign(campaign.load_campaign(path), tmp_path)
        assert [m for m in errors + warnings if "flag" in m.lower()] == []

        from ff9mapkit.workspace import shell
        monkeypatch.setattr(shell, "protected_reason", lambda p: "that is a bundled example -- edit a copy")
        shown, was = [], path.read_bytes()
        w._show_problems = lambda verdict, probs: shown.append(" ".join(p.message for p in probs))
        assert [_add(w, app, "A", "chest").get("flag") for _ in range(4)] == [10014, 10013, 10012, None]
        assert path.read_bytes() == was and "bundled example" in shown[-1]
    finally:
        _close(w)


def test_the_shared_flags_of_a_campaign_keep_off_the_rooms_own(app, tmp_path):
    """The number that the list offers for a new one is nobody's, and a room's own is refused."""
    w = _campaign(app, tmp_path, 16, 9000, starts=(10000, 10016))
    try:
        shown, asked = [], []
        w._show_problems = lambda verdict, probs: shown.append(" ".join(p.message for p in probs))

        def editor(_title, rows, *, floor, reserved):
            asked.append((floor, {n for n in reserved if n >= floor}))
            return [*rows, {"name": "bell", "index": 10020}]
        w._edit_shared_flags = editor
        w.on_campaign_shared_flags()
        assert asked == [(10032, set())]
        assert shown == ["flag 'bell' index 10020 is one of B's own. 10032 is free."]
        assert campaign.load_campaign(tmp_path / "campaign.toml").flags == [{"name": "boss_dead", "index": 9000}]
        w._edit_shared_flags = lambda _title, rows, **_kw: [*rows, {"name": "bell", "index": 10032}]
        w.on_campaign_shared_flags()
        assert campaign.load_campaign(tmp_path / "campaign.toml").flags[-1] == {"name": "bell", "index": 10032} and len(shown) == 1
        assert "flags = 10016" in (tmp_path / "campaign.toml").read_text(encoding="utf-8")
    finally:
        _close(w)


def test_the_fallback_reads_a_field_that_is_not_open(tight_camp, app, tmp_path):
    win = tight_camp
    assert "B" not in win._docs, "calibration: B is only a file on disk"
    b = tmp_path / "B" / "B.field.toml"
    b.write_text(b.read_text(encoding="utf-8") + '\n[[flag]]\nname = "far"\nindex = 8721\n', encoding="utf-8")
    assert [_add(win, app, "A", "flag")["index"] for _ in range(3)] == [8715, 8714, 8722]


def test_the_pick_would_have_collided_where_the_old_one_landed(camp, app):
    """Calibration: 8712 and 8713 ARE taken in A -- by rows that carry no number at all."""
    data = camp._doc("A").data
    slots = build.auto_flag_slots(data, build._FlagAlloc(8712))
    assert set(slots) == {8712, 8713}
    assert camp._free_flag("A", data) not in slots


# =========================================================================== the problem mark
def test_a_chest_flag_inside_a_region_the_kit_keeps_is_a_problem(loose):
    row = {"pos": [0, 0], "item": ["Potion", 1], "flag": flags.COOP_CELLS_FLOOR + 4}
    got = loose._node_problems("chest", row, "T")
    assert len(got) == 1 and "netsync_coop_cells" in got[0], got
    row["flag"] = 8720
    assert loose._node_problems("chest", row, "T") == []


def test_a_flag_index_inside_a_region_the_kit_keeps_is_a_problem(loose):
    """The build's flag table refuses these; the form's problem mark said nothing."""
    got = loose._node_problems("flag", {"name": "x", "index": flags.BEHAVIOR_FLAG_BASE + 5}, "T")
    assert len(got) == 1 and "behavior_blackboard_flags" in got[0], got
    got = loose._node_problems("flag", {"name": "x", "index": flags.SAFE_CUSTOM_END}, "T")
    assert len(got) == 1 and "nameplate_explored_words" in got[0], got
    got = loose._node_problems("flag", {"name": "x", "index": flags.CHOICE_SCRATCH_FLOOR + 10}, "T")
    assert len(got) == 1 and "[8712, 16048)" in got[0], "the band it names is the one a flag can use"
    assert loose._node_problems("flag", {"name": "x", "index": 8720}, "T") == []


# =========================================================================== once-flags: events, scenes, walk choices
# A row with no `flag` is numbered at every build from its place in the file, so deleting an earlier row
# moves it and a saved game remembers the wrong row as done. The Workspace writes the number into the row
# it adds. (That a written-down number stays put, and moves no other row, is held to the built script in
# tests/test_flag_ownership.py; these are the places the Workspace creates such a row.)
_WALK_ZONE = "0 0; 100 0; 100 100; 0 100"
_WALK_CHOICE = '''[[choice]]
zone = [[-90, -90], [-60, -90], [-60, -60], [-90, -60]]
trigger = "walk"
prompt = "Go?"
options = [{ text = "Yes" }, { text = "No" }]
'''


@pytest.fixture
def opened(app, tmp_path):
    """Open a window on a one-room field with ``extra`` appended to its file."""
    wins = []

    def _open(extra, name="T"):
        w = _window(app)
        p = tmp_path / f"{name}.field.toml"
        p.write_text(_ROOM.format(name=name, fid=30100) + extra, encoding="utf-8")
        assert w.open_field(str(p))
        w.tabs.setCurrentWidget(w.editor_page)
        _pump(app)
        wins.append(w)
        return w

    yield _open
    for w in wins:
        _close(w)


def _save(win, app):
    next(b for b in win.doc_scroll.footer().findChildren(QPushButton) if b.text() == "Save").click()
    _pump(app)


def test_the_tabs_ask_the_window_for_a_new_rows_flag(loose):
    assert loose.cutscene_doc.flag_fn == loose._new_once_flag
    assert loose.editor_room.flag_fn == loose._new_once_flag


def test_a_new_event_comes_with_its_once_flag(loose, app):
    """In the events' own band -- where the build would have put it -- not down among the hand-picked flags."""
    first = _add(loose, app, "T", "event")
    assert first["flag"] == flags.AUTO_EVENT_BASE
    assert _input(loose, "Once-flag").text() == str(flags.AUTO_EVENT_BASE), "the form shows the number"
    assert _add(loose, app, "T", "event")["flag"] == flags.AUTO_EVENT_BASE + 1, "two events never share one"
    assert loose._node_problems("event", first, "T") == []


def test_a_new_event_goes_above_the_ones_the_build_numbers(opened, app):
    win = opened(_AUTO_ROWS)                       # a scene and an event, both left to the build
    assert _add(win, app, "T", "event")["flag"] == flags.AUTO_EVENT_BASE + 1
    win.tabs.setCurrentWidget(win.cutscene_doc)
    _pump(app)
    win.cutscene_doc._add_scene()
    assert win._doc("T").data["cutscene"][-1]["flag"] == flags.AUTO_CUTSCENE_BASE + 1


def test_editing_the_event_keeps_its_flag_and_the_author_can_hand_it_back(loose, app):
    row = _add(loose, app, "T", "event")
    _input(loose, "Name").setText("bell")
    assert loose._commit_active_ck()
    assert row["name"] == "bell" and row["flag"] == flags.AUTO_EVENT_BASE
    _input(loose, "Once-flag").setText("")
    assert loose._commit_active_ck() and "flag" not in row, "blank = the build numbers it again"


def test_the_added_event_is_saved_with_its_flag_and_the_build_takes_it(loose, app, tmp_path):
    _add(loose, app, "T", "event")
    _input(loose, "Zone (x z; x z; ...)").setText(_WALK_ZONE)
    _save(loose, app)
    saved = tomllib.loads((tmp_path / "T.field.toml").read_text(encoding="utf-8"))
    assert saved["event"][-1]["flag"] == flags.AUTO_EVENT_BASE
    proj = build.FieldProject.load(tmp_path / "T.field.toml")
    assert [s for s in build.validate(proj) + build.lint_logic(proj) if "flag" in s.lower()] == []


def test_a_members_new_event_takes_the_top_of_its_own_block(camp, app):
    """A's first two bits are a scene and an event the build numbers; the stored ones start at the far end."""
    assert _add(camp, app, "A", "event")["flag"] == 8775
    assert _add(camp, app, "A", "event")["flag"] == 8774
    assert _add(camp, app, "B", "event")["flag"] == 8839


def test_a_new_events_flag_steps_around_an_open_journeys_flags(loose, app):
    from types import SimpleNamespace
    loose.manifest = SimpleNamespace(flags=[{"name": "met_quina", "index": flags.AUTO_EVENT_BASE}])
    assert _add(loose, app, "T", "event")["flag"] == flags.AUTO_EVENT_BASE + 1


def test_a_full_band_falls_back_to_the_plain_pick(loose, app, monkeypatch):
    monkeypatch.setattr(build, "stored_once_flag", lambda *_a, **_k: None)
    assert _add(loose, app, "T", "event")["flag"] == 8714, "the lowest number the file does not write down"


# ---- the Cutscene tab
def test_a_new_scene_and_a_copy_each_get_a_flag_of_their_own(loose, app):
    loose.tabs.setCurrentWidget(loose.cutscene_doc)
    _pump(app)
    doc, base = loose.cutscene_doc, flags.AUTO_CUTSCENE_BASE
    doc._add_scene()
    doc._add_scene()
    scenes = loose._doc("T").data["cutscene"]
    assert [s["flag"] for s in scenes] == [base, base + 1]
    doc._dup_scene()                               # the copy of the second scene, inserted after it
    assert [s["flag"] for s in scenes] == [base, base + 1, base + 2], "never the flag of the scene it copies"


def test_a_members_second_scene_gets_the_flag_the_build_demands(camp, app):
    """A campaign field's flag block holds ONE automatic scene; a second with no flag is a build error."""
    with pytest.raises(build.BuildError):
        build._FlagAlloc(8712).cutscene(1)         # calibration: the build has no number for it
    camp._select_member("A")
    camp.tabs.setCurrentWidget(camp.cutscene_doc)
    _pump(app)
    camp.cutscene_doc._add_scene()
    scenes = camp._doc("A").data["cutscene"]
    assert len(scenes) == 2 and scenes[1]["flag"] == 8775 and "flag" not in scenes[0]


# ---- a choice that becomes a walk trigger
def test_a_choice_that_becomes_a_walk_trigger_is_given_its_flag(loose, app):
    row = _add(loose, app, "T", "choice")
    assert "flag" not in row, "a talk choice has no once-flag"
    _input(loose, "Default row").setText("1")
    assert loose._commit_active_ck() and "flag" not in row, "...and editing one does not give it one"
    _input(loose, "Trigger (zone)").setText("walk")
    assert loose._commit_active_ck() and "flag" not in row, "no zone of its own: still a talk choice"
    _input(loose, "Trigger (zone)").setText("")
    _input(loose, "Zone (x z; x z; ...)").setText(_WALK_ZONE)
    assert loose._commit_active_ck() and "flag" not in row, "a zone you PRESS in has no once-flag either"
    _input(loose, "Trigger (zone)").setText("walk")
    assert loose._commit_active_ck()
    assert row["flag"] == flags.AUTO_CHOICE_BASE
    assert _input(loose, "Once-flag (walk)").text() == str(flags.AUTO_CHOICE_BASE), "the form is shown it"
    _input(loose, "Default row").setText("0")      # the next fold must not write an empty box over it
    assert loose._commit_active_ck() and row["flag"] == flags.AUTO_CHOICE_BASE
    _input(loose, "Once-flag (walk)").setText("")  # the author hands it back to the build...
    assert loose._commit_active_ck() and "flag" not in row
    _input(loose, "Default row").setText("1")      # ...and it is not filled in a second time
    assert loose._commit_active_ck() and "flag" not in row


def test_saving_the_choice_form_stores_the_flag_too(loose, app, tmp_path):
    _add(loose, app, "T", "choice")
    _input(loose, "Zone (x z; x z; ...)").setText(_WALK_ZONE)
    _input(loose, "Trigger (zone)").setText("walk")
    _save(loose, app)
    saved = tomllib.loads((tmp_path / "T.field.toml").read_text(encoding="utf-8"))
    assert saved["choice"][-1]["flag"] == flags.AUTO_CHOICE_BASE
    assert _input(loose, "Once-flag (walk)").text() == str(flags.AUTO_CHOICE_BASE)


def test_a_members_choice_that_becomes_a_walk_trigger_takes_its_own_block(camp, app):
    row = _add(camp, app, "A", "choice")
    _input(camp, "Zone (x z; x z; ...)").setText(_WALK_ZONE)
    _input(camp, "Trigger (zone)").setText("walk")
    assert camp._commit_active_ck() and row["flag"] == 8775


def test_a_walk_choice_already_in_the_file_keeps_the_number_the_build_gives_it(opened, app):
    """Only a row the Workspace has just made a walk trigger is numbered. Writing a number into one that
    already was would change the bit a saved game holds for it."""
    win = opened(_WALK_CHOICE)
    win._select_object("T", "choice:0")
    _pump(app)
    row = win._doc("T").data["choice"][0]
    _input(win, "Default row").setText("1")
    assert win._commit_active_ck()
    assert row["default"] == 1 and "flag" not in row
