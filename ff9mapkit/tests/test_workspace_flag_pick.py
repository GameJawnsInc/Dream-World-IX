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
def loose(app, tmp_path):
    w = _window(app)
    p = tmp_path / "T.field.toml"
    p.write_text(_ROOM.format(name="T", fid=30100) + _LOOSE_EXTRA, encoding="utf-8")
    assert w.open_field(str(p))
    w.tabs.setCurrentWidget(w.doc_scroll)
    _pump(app)
    yield w
    _close(w)


@pytest.fixture
def camp(app, tmp_path):
    """Two members; blocks 64 wide from 8712: A = 8712-8775, B = 8776-8839. A has rows that take automatic
    once-flags (its cutscene 8712, its event 8713)."""
    members = [campaign.Member(300, 30100, "A", "borrow", 11, "", "A/A.field.toml", False),
               campaign.Member(301, 30101, "B", "borrow", 11, "", "B/B.field.toml", False)]
    plan = campaign.CampaignPlan(name="C", mod_folder="M", id_base=30100, flag_base=flags.FIRST_SAFE_FLAG,
                                 flags_per_field=64, entry_name="A", entry_entrance=0, members=members,
                                 edges=[], seams=[])
    plan.flags = [{"name": "boss_dead", "index": 8840}]          # shared flags live above every block
    (tmp_path / "campaign.toml").write_text(campaign.render_campaign_toml(plan), encoding="utf-8")
    for m in members:
        (tmp_path / m.name).mkdir()
        (tmp_path / m.toml_rel).write_text(
            _ROOM.format(name=m.name, fid=m.new_id) + (_AUTO_ROWS if m.name == "A" else ""), encoding="utf-8")
    w = _window(app)
    assert w.open_campaign(tmp_path / "campaign.toml")
    w.tabs.setCurrentWidget(w.doc_scroll)
    _pump(app)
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
    assert loose._node_problems("chest", second, "T") == []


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


def test_the_pick_would_have_collided_where_the_old_one_landed(camp, app):
    """Calibration: 8712 and 8713 ARE taken in A -- by rows that carry no number at all."""
    data = camp._doc("A").data
    slots = build.auto_flag_slots(data, build._FlagAlloc(8712), flags_per_field=64)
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
