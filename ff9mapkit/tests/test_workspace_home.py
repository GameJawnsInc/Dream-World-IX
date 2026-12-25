"""The app's side of a hub that is a home: the card on the journey page, the dialog that makes the change, the way into the
hub's room and back to its stories, and the room's menu of journeys among its other rows.

The dialog is driven for real through the window's one seam (``_run_dialog``, as test_workspace_dialogs_b7.py does), and the
files on the disk are read afterwards. What a conversion changes is in test_journeyconvert.py.
"""
from __future__ import annotations

import os
import tomllib

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6", reason="GUI extra not installed")

from PySide6.QtCore import QCoreApplication, QEvent                                    # noqa: E402
from PySide6.QtWidgets import QAbstractButton, QComboBox, QDialogButtonBox, QLabel, QPlainTextEdit  # noqa: E402

from ff9mapkit import campaign as C                                                    # noqa: E402
from ff9mapkit import journeyconvert                                                   # noqa: E402
from ff9mapkit.workspace import palette, shell, widgets                                # noqa: E402

from .test_startcard import _aerie, _village                                           # noqa: E402
from .test_journey_page import newcomer                                                # noqa: E402, F401
from .test_workspace_dialogs_b7 import (_Driver, _no_modal_past_the_seam,              # noqa: E402, F401
                                        _no_real_install, _ok, _pump, _said, app, win)

#: the imported fixture spends it too, but the census of test_seam_watchdog_b9.py follows no import
pytestmark = pytest.mark.usefixtures("seam_watchdog")

HUB = '[hub]\nid = 4500\nname = "Home"\narea = 21\nborrow_bg = "GRGR_MAP420_GR_CEN_0"\n'
SKY = '\n[[journey]]\nid = "sky"\nname = "The Sky Road"\ncampaigns = ["aerie"]\nentry = { campaign = "aerie", field = "LIFT" }\n'
CARD = '\n[[journey]]\ncampaigns = ["village"]\n'
BARE = '\n[[journey]]\nid = "dali"\nname = "Dali"\nentry = 4100\n'
ROOM = 'Home/home.field.toml'
MAKE, GIVE, OPEN = "Make this hub a home…", "Give the hub its own room…", "Open the hub's room"
MORE, ENTER = "Give the hub more rooms…", "Open the hub's rooms"


@pytest.fixture
def root(tmp_path):
    """Two campaigns of one's own, neither with a card."""
    _aerie(tmp_path, card="")
    _village(tmp_path)
    return tmp_path


def _hub(win, root, rows, hub=HUB):
    p = root / "journeys.toml"
    p.write_text(hub + rows, encoding="utf-8")
    assert win.open_journey(p)
    win.tree.setCurrentItem(win._root_items[0])
    _pump()
    return p


def _a_room(win, root, rows=SKY):
    """The open hub, made a room."""
    p = _hub(win, root, rows)
    journeyconvert.apply(journeyconvert.plan(p, keep_rows=True))
    assert win.open_journey(p)
    _pump()
    return p


def _read(path):
    return tomllib.loads(path.read_text(encoding="utf-8"))


def _card(win):
    """``(what it says, its buttons)`` of the hub's card on the page, or None."""
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)      # the page before this one is gone
    for head in win.doc_host.findChildren(QLabel):
        if head.text() == "The hub" and head.isVisibleTo(win.doc_host):
            card = head.parentWidget()
            return (next(lb.text() for lb in card.findChildren(QLabel) if lb is not head),
                    [b.text() for b in card.findChildren(QAbstractButton)])
    return None


def _press(where, text):
    next(b for b in where.findChildren(QAbstractButton) if b.text() == text and b.isVisibleTo(where)).click()
    _pump()


def _texts(dlg) -> list:
    return [lb.text() for lb in dlg.findChildren(QLabel) if lb.isVisible()]


def _heads(dlg) -> list:
    return [lb.text() for lb in dlg.findChildren(QLabel) if lb.property("role") == "cardtitle"]


def _drive(win, steps):
    win._run_dialog = drive = _Driver(steps)
    return drive


def _no_dialog(win):
    win._run_dialog = lambda dlg: pytest.fail(f"{dlg.windowTitle()!r} opened")


def _problems(win) -> list:
    return [win.problems.item(k).text() for k in range(win.problems.count())]


# ---------------------------------------------------------------- the card on the page
@pytest.mark.parametrize("rows, says, buttons", [
    (SKY, "Every deploy writes the hub anew, from the [hub] table of the journeys.toml. Its stories start from the beginning "
          "at every pick. A home remembers where the player left each one.", [MAKE]),
    (SKY + CARD, "Every deploy writes the hub anew, from the [hub] table of the journeys.toml. Some of its stories start from "
                 "the beginning at every pick. A home remembers where the player left each one.", [MAKE]),
    (CARD + BARE, "Every deploy writes the hub anew, from the [hub] table of the journeys.toml. As a room of its own it can be "
                  "painted and furnished like any other.", [GIVE]),
])
def test_the_page_says_what_the_hub_is_and_what_it_could_be(win, root, rows, says, buttons):
    _hub(win, root, rows)
    assert _card(win) == (says, buttons)


def test_the_page_of_a_hub_that_is_a_room_opens_it(win, root):
    _a_room(win, root, CARD)
    assert _card(win) == (f"The player picks a story in a room of yours, {ROOM}.", [OPEN, MORE])
    _press(win.doc_host, OPEN)
    assert win._loose == "Home" and win.member_paths["Home"] == (root / ROOM).resolve()


def test_a_room_with_a_story_of_the_old_kind_has_both(win, root):
    _a_room(win, root, SKY + CARD)
    says, buttons = _card(win)
    assert says.startswith(f"The player picks a story in a room of yours, {ROOM}. Some of its stories start from")
    assert buttons == [OPEN, MAKE]


@pytest.mark.parametrize("rows", [
    '\n[[journey]]\nid = "arc"\nname = "Arc"\ncampaigns = ["not_there"]\nentry = { campaign = "not_there", field = "A" }\n',
    '\n[[journey]]\nid = "arc"\nname = "Arc"\ncampaigns = ["aerie"]\nentry = { campaign = "aerie", field = "NOT_YET" }\n',
])
def test_a_plan_whose_rooms_are_not_there_yet_has_other_things_to_do_first(win, root, rows):
    _hub(win, root, rows)
    assert _card(win) is None and win._home_offer() == ""
    assert not {MAKE, GIVE} & {text for text, _k, _go in win._command_index()}


def test_the_card_is_the_hubs_and_not_a_storys(win, root):
    _hub(win, root, SKY)
    win.tree.setCurrentItem(win._root_items[0].child(0))
    _pump()
    assert _card(win) is None


# ---------------------------------------------------------------- the dialog
def test_the_dialog_says_what_changes_and_changes_it(win, root):
    p = _hub(win, root, SKY + CARD + BARE)
    was = p.read_bytes()

    def steps(dlg):
        steps.title, steps.heads, steps.texts = dlg.windowTitle(), _heads(dlg), _texts(dlg)
        steps.buttons = [b.text() for b in dlg.findChild(QDialogButtonBox).buttons()]
        assert p.read_bytes() == was                       # nothing yet
        _ok(dlg).click()
    drive = _drive(win, steps)
    _press(win.doc_host, MAKE)
    assert drive.dlg.result() == 1 and steps.title == "Make this hub a home"
    assert steps.heads == ["The Sky Road", "The hub", "Rows that stay as they are", "Files", "What Check will say then"]
    assert steps.texts[0].startswith("The hub will remember where the player left each story, and take them back there.")
    assert any("the hub remembers where the player left it." in t for t in steps.texts)
    assert {"Change these files", "Show every line…"} < set(steps.buttons) and "OK" not in steps.buttons
    # the files
    assert _read(p)["hub"] == {"room": ROOM} and "entry" not in _read(p)["journey"][0]
    assert _read(root / "aerie/campaign.toml")["journey"]["name"] == "The Sky Road" and (root / ROOM).is_file()
    (kept,) = root.glob("journeys.toml.bak-*")
    assert kept.read_bytes() == was
    # the open window
    hub = win._root_items[0]
    assert [win._payload(hub.child(k)) for k in range(2)] == [("jhubroom", "The hub's room", "@hubroom"),
                                                              ("journey", "The Sky Road", "@journey:sky")]
    assert win.statusBar().currentMessage() == ("The hub is a home now. What each file said before is beside it, in the one "
                                                f"that ends in {kept.suffix}")
    win.tree.setCurrentItem(hub)
    _pump()
    assert _card(win)[1] == [OPEN, MORE]


def test_a_hub_without_old_stories_only_becomes_a_room(win, root):
    p = _hub(win, root, CARD)

    def steps(dlg):
        steps.title, steps.heads, steps.lead = dlg.windowTitle(), _heads(dlg), _texts(dlg)[0]
        _ok(dlg).click()
    _drive(win, steps)
    _press(win.doc_host, GIVE)
    assert steps.title == "Give the hub its own room" and steps.heads[:2] == ["The hub", "Files"]
    assert steps.lead == "The hub becomes a room that you can paint and furnish. It looks the same until you change it."
    assert _read(p)["hub"] == {"room": ROOM}
    assert win.statusBar().currentMessage().startswith("The hub is a room of yours now. ")


def test_cancel_changes_nothing(win, root):
    _hub(win, root, SKY)
    was = {q: q.read_bytes() for q in root.rglob("*") if q.is_file()}
    _drive(win, lambda dlg: dlg.reject())
    win.on_make_home()
    assert {q: q.read_bytes() for q in root.rglob("*") if q.is_file()} == was and win.manifest.hub_room is None


def test_every_line_that_changes_can_be_read(win, root, monkeypatch):
    p = _hub(win, root, SKY)
    shown, real = [], widgets.exec_and_free

    def look(dlg, *a, **kw):
        if dlg.windowTitle() != "Every line that changes":
            return real(dlg, *a, **kw)
        text = dlg.findChild(QPlainTextEdit)
        shown.append((dlg.windowTitle(), text.toPlainText(), text.isReadOnly()))
    monkeypatch.setattr(widgets, "exec_and_free", look)

    def steps(dlg):
        _press(dlg, "Show every line…")
        assert dlg.isVisible()                             # it is still there to agree to
        dlg.reject()
    _drive(win, steps)
    win.on_make_home()
    ((title, text, locked),) = shown
    assert title == "Every line that changes" and locked
    assert text == journeyconvert.diff(journeyconvert.plan(p)).strip("\n") and '-entry = { campaign = "aerie"' in text


def test_a_file_that_changed_in_the_meantime_is_said_in_the_open_dialog(win, root):
    p = _hub(win, root, SKY)

    def steps(dlg):
        p.write_text(HUB + SKY + "\n# a note of mine\n", encoding="utf-8")
        _ok(dlg).click()
        _pump()
        steps.said, steps.open = _said(dlg), dlg.isVisible()
        dlg.reject()
    _drive(win, steps)
    win.on_make_home()
    assert steps.open and "changed" in steps.said
    assert p.read_text(encoding="utf-8").endswith("# a note of mine\n") and not list(root.rglob("*.bak-*"))


def test_what_has_to_be_settled_first_comes_first(win, root):
    """Two stories that both write one story flag can't share a save."""
    for room in ("aerie/LIFT/LIFT", "village/GATE/GATE"):
        with open(root / f"{room}.field.toml", "a", encoding="utf-8") as f:
            f.write('\n[startup]\nflags = [{ flag = 11000, value = 1 }]\n')
    p = _hub(win, root, SKY + SKY.replace("sky", "vil").replace("aerie", "village").replace("LIFT", "GATE"))
    was = p.read_bytes()

    def steps(dlg):
        steps.heads, steps.texts = _heads(dlg), _texts(dlg)
        steps.buttons = [b.text() for b in dlg.findChild(QDialogButtonBox).buttons()]
        dlg.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Close).click()
    _drive(win, steps)
    win.on_make_home()
    assert steps.texts[0] == "This can't be done yet. Settle this first, then try again."
    assert steps.heads[0] == "Settle this first" and "story flag 11000" in " ".join(steps.texts)
    assert "Change these files" not in steps.buttons and p.read_bytes() == was
    assert win.manifest.hub_room is None


def test_a_file_that_fails_its_check_says_so_in_the_problems(win, root):
    """And no dialog opens. (The button is there: checking the whole project for it would make the page slow.)"""
    _hub(win, root, SKY + CARD.replace("]]\n", ']]\nid = "sky"\n'))      # one id twice
    assert _card(win)[1] == [MAKE]
    _no_dialog(win)
    win.on_make_home()
    assert win.banner.text().startswith("Couldn't change the hub: the journeys.toml has to pass its check first")
    assert any("journey id 'sky' is duplicated" in r for r in _problems(win))


def test_a_file_it_can_not_edit_safely_says_so_too(win, root, monkeypatch):
    _hub(win, root, SKY)

    def plan(path):
        raise journeyconvert.JourneyError("line 3 can't be read back")
    monkeypatch.setattr(journeyconvert, "plan", plan)
    _no_dialog(win)
    win.on_make_home()
    assert any("line 3 can't be read back" in r for r in _problems(win))
    assert shell.QApplication.overrideCursor() is None


@pytest.mark.parametrize("which, says", [("journeys.toml", "Copy the hub to a folder of your own first."),
                                         ("campaign.toml", "Copy the campaign to a folder of your own first.")])
def test_a_bundled_example_is_left_alone(win, root, monkeypatch, which, says):
    p = _hub(win, root, SKY)
    was = p.read_bytes()
    monkeypatch.setattr(shell, "protected_reason",
                        lambda q: "a bundled example -- the kit's own" if q and str(q).endswith(which) else None)
    _no_dialog(win)
    win.on_make_home()
    assert any(f"{which} cannot be changed here: a bundled example. {says}" in r for r in _problems(win))
    assert p.read_bytes() == was


# ---------------------------------------------------------------- every place that leads there
def _menu(win, item) -> dict:
    return dict(win._context_actions(item))


@pytest.mark.parametrize("opens", ["button", "menu", "link", "Ctrl-K"])
def test_the_ways_to_the_dialog(win, root, opens):
    _hub(win, root, SKY)
    drive = _drive(win, lambda dlg: dlg.reject())
    {"button": lambda: _press(win.doc_host, MAKE),
     "menu": lambda: _menu(win, win._root_items[0])[MAKE](),
     "link": lambda: _link(win, "makehome"),
     "Ctrl-K": lambda: next(go for text, _k, go in win._command_index() if text == MAKE)()}[opens]()
    assert drive.dlg.windowTitle() == "Make this hub a home"


@pytest.mark.parametrize("opened", ["by its file", "from its hub"])
def test_not_while_a_campaign_is_open(win, root, opened):
    """It would write the campaign.toml past the edits that are open in it."""
    p = _hub(win, root, SKY)
    if opened == "by its file":
        assert win.open_campaign(root / "aerie/campaign.toml") and win.manifest is None
    else:
        win._open_member_campaign("aerie")
        assert win.plan.name == "aerie" and win.manifest is not None
    assert win._home_offer() == ""
    assert MAKE not in {text for text, _k, _go in win._command_index()}
    _no_dialog(win)
    win.on_make_home()
    assert "entry" in _read(p)["journey"][0]


# ---------------------------------------------------------------- into the hub's room, and back
def _link(win, href):
    assert f'href="{href}"' in win.insp_body.text(), win.insp_body.text()
    win._inspect_link(href)
    _pump()


def _room_row(win):
    row = win._root_items[0].child(0)
    assert win._payload(row)[0] == "jhubroom"
    win.tree.setCurrentItem(row)
    _pump()
    return row


@pytest.mark.parametrize("opens", ["button", "double-click", "menu", "the hub's menu", "link", "the hub's link"])
def test_the_ways_into_the_room(win, root, opens):
    _a_room(win, root)
    hub = win._root_items[0]
    if opens in ("double-click", "menu", "link"):
        row = _room_row(win)
        {"double-click": lambda: win._on_tree_double(row), "menu": lambda: _menu(win, row)[OPEN](),
         "link": lambda: _link(win, "hubroom")}[opens]()
    else:
        win.tree.setCurrentItem(hub)
        _pump()
        {"button": lambda: _press(win.doc_host, OPEN), "the hub's menu": lambda: _menu(win, hub)[OPEN](),
         "the hub's link": lambda: _link(win, "hubroom")}[opens]()
    assert win._loose == "Home" and win.manifest is None and win.member_paths["Home"] == (root / ROOM).resolve()


def test_the_row_of_the_room_keeps_the_page_of_the_hub(win, root):
    """It is a place to go to. Ctrl-K finds it as one, too."""
    _a_room(win, root)
    _room_row(win)
    assert _card(win)[1] == [OPEN, MAKE] and "field id: 4500" in win.insp_body.text()
    assert [(c.level, c.label) for c in win._content_crumbs] == [("hub", "Home"), ("field", "The hub's room")]
    assert ("The hub's room", "jhubroom") in [(text, kind) for text, kind, _go in win._command_index()]
    assert palette._CATEGORY["jhubroom"] == "Go to"


def test_a_generated_hub_has_no_such_row(win, root):
    _hub(win, root, SKY)
    assert win._payload(win._root_items[0].child(0))[0] == "journey" and OPEN not in _menu(win, win._root_items[0])
    assert "hubroom" not in win.insp_body.text()


def test_the_room_stands_under_its_hub(win, root):
    p = _a_room(win, root)
    assert win.open_field(root / ROOM)
    hub, room = win._root_items[0], win._member_items["Home"]
    assert win._payload(hub)[:2] == ("jset", "Home") and room.parent() is hub and len(win._root_items) == 1
    assert win.tree.currentItem() is room and hub.isExpanded()
    assert [(c.level, c.label, c.key) for c in win._content_crumbs] == [("hub", "Home", "@journeys"), ("field", "Home", "Home")]
    assert "the hub of <b>The Sky Road</b>" in win.insp_body.text()
    win._on_crumb(win._content_crumbs[0])                       # up one step: its own card
    _pump()
    assert win.tree.currentItem() is hub and "its menu offers <b>The Sky Road</b>" in win.insp_body.text()
    assert win._journey_label_path == p.resolve()


@pytest.mark.parametrize("opened", ["by its file", "from its hub"])
def test_a_town_that_is_not_in_the_game_yet_is_not_deployed_alone(win, root, newcomer, opened):  # noqa: F811
    p = _a_town(win, root)
    toml = root / "Home" / "campaign.toml"
    assert win.open_campaign(toml) if opened == "by its file" else win._open_hub_room() is None
    text, actions = win._next_actions()
    assert text == "Your game does not have this hub yet — go back to it and deploy that: its stories come with it."
    win.build_deploy.town_target = {"folder": "FF9CustomMap-home"}                    # there it is
    assert win._next_actions()[0] == "Your campaign is ready — press Deploy to put it in your game."
    [(label, go, _main)] = actions
    go()
    assert label == "Open the hub" and win.journey_root == p.resolve() and win.plan is None
    assert win.open_campaign(root / "village" / "campaign.toml") and win.build_deploy.town_target is None


@pytest.mark.parametrize("opens", ["the room's link", "link", "double-click", "menu"])
def test_the_ways_back(win, root, opens):
    p = _a_room(win, root)
    assert win.open_field(root / ROOM)
    hub = win._root_items[0]
    if opens != "the room's link":
        win.tree.setCurrentItem(hub)
        _pump()
    {"the room's link": lambda: _link(win, "openhub"), "link": lambda: _link(win, "openhub"),
     "double-click": lambda: win._on_tree_double(hub),
     "menu": lambda: _menu(win, hub)["Open the hub"]()}[opens]()
    assert win.manifest is not None and win.journey_root == p.resolve() and win._loose is None and win._loose_hub is None


def test_a_hub_that_is_not_in_the_game_yet_is_not_deployed_alone(win, root, newcomer):  # noqa: F811
    """The line for somebody who never deployed sent them to Deploy the room by itself: a menu of stories that the game
    does not have."""
    p = _a_room(win, root)
    assert win.open_field(root / ROOM)
    assert win.statusBar().currentMessage().startswith("Home — the room that is your hub — ")
    text, actions = win._next_actions()
    assert text == "Your game does not have this hub yet — open it and deploy that: its stories come with it."
    assert [a[0] for a in actions] == ["Open the hub"]
    win.build_deploy.hub_target = {"folder": "FF9CustomMap-home"}                     # there it is
    assert win._next_actions()[0] == "Your field is ready — press Deploy to put it in your game."
    actions[0][1]()
    assert win.journey_root == p.resolve()


def test_unsaved_edits_of_the_room_mark_the_hub_above_it(win, root):
    """The dot rolls up to the top of the tree, as it does for a campaign."""
    _a_room(win, root)
    assert win.open_field(root / ROOM)
    seen = []
    real = win._type_icon_for
    win._type_icon_for = lambda item, unsaved=False: (seen.append((win._payload(item)[0], unsaved)), real(item, unsaved=unsaved))[1]
    win._doc("Home").data["field"]["title"] = "changed"
    win._refresh_dirty_marks()
    assert ("jset", True) in seen and ("field", True) in seen


@pytest.mark.parametrize("other", ["a room of a story", "a room of nobody", "a file that can't be read"])
def test_another_room_has_no_hub_above_it(win, root, other):
    p = _a_room(win, root)
    assert win.open_field(root / ROOM) and win._loose_hub is not None
    if other == "a file that can't be read":
        room = root / ROOM
        p.write_text("[hub\n", encoding="utf-8")
    elif other == "a room of nobody":
        room = root / "Alone/alone.field.toml"
        room.parent.mkdir()
        room.write_text((root / ROOM).read_text(encoding="utf-8"), encoding="utf-8")
    else:
        room = root / "aerie/LIFT/LIFT.field.toml"
    assert win.open_field(room)
    assert win._loose_hub is None and win.journey_name is None and win._journey_label_path is None
    assert win._payload(win.tree.topLevelItem(0))[0] == "field" and "openhub" not in win.insp_body.text()
    assert [c.level for c in win._content_crumbs] == ["field"]


def test_the_hubs_name_when_it_has_none(win, root):
    """A hub that is a room has its name there, and a journeys.toml its folder's."""
    p = _a_room(win, root)
    assert win.journey_name == "Home"
    p.write_text(SKY, encoding="utf-8")
    assert win.open_journey(p) and win.journey_name == root.name


@pytest.mark.parametrize("n, says", [(0, "0 journeys"), (1, "<b>A</b>"), (2, "<b>A</b> and <b>B</b>"),
                                     (3, "<b>A</b>, <b>B</b> and <b>C &amp; D</b>"), (4, "4 journeys")])
def test_a_hub_says_its_stories_by_name_while_they_are_few(win, n, says):
    class J:
        def __init__(self, name):
            self.name, self.id = name, "x"

    class M:
        journeys = [J(name) for name in ("A", "B", "C & D", "E")[:n]]
    assert win._stories_words(M) == says


# ---------------------------------------------------------------- the menu among the room's rows
def _menu_row(win):
    win._goto_row("Home", "journey_menu")
    _pump()
    assert win._payload(win.tree.currentItem())[2] == "journey_menu"


def _type(win, **now):
    """Answer the open form's boxes with these and save it."""
    ctx = win._save_ctx
    ctx["getters"] = {**ctx["getters"], **{key: (lambda value=value: value) for key, value in now.items()}}
    win._save()


def test_the_menu_has_a_row_and_a_form(win, root):
    _a_room(win, root)
    assert win.open_field(root / ROOM)
    assert '1 NPC' in win.insp_body.text() and '>journey menu</a>' in win.insp_body.text()
    _menu_row(win)
    assert win._save_ctx["mounted"] == {"npc": "Stiltzkin", "prompt": "", "stay": "", "journeys": "", "original_game": False}
    assert "asked by talking to" in win.insp_body.text() and ">Stiltzkin</a>" in win.insp_body.text()
    assert "offers every journey of the journeys.toml" in win.insp_body.text()
    _type(win, prompt="Where to,\nkupo?", journeys="sky")
    assert _read(root / ROOM)["journey_menu"] == {"npc": "Stiltzkin", "prompt": "Where to,\nkupo?", "journeys": ["sky"]}
    _type(win, original_game=True)
    _menu_row(win)
    assert _read(root / ROOM)["journey_menu"]["original_game"] is True and "the original game" in win.insp_body.text()


def test_the_flag_picker_has_the_ends_of_the_stories(win, root):
    """In the hub's room, in the hub, and in a room of a story: "lamp.finished" can stand wherever something waits for a flag."""
    from ff9mapkit import home

    def there():
        return {f["name"]: f["index"] for f in win._flag_pick_context().flags if f["name"].endswith(".finished")}
    _aerie(root)                                                          # with its card
    p = _a_room(win, root, '\n[[journey]]\ncampaigns = ["aerie"]\n' + CARD)
    want = {"aerie.finished": home.Record(1).done, "village.finished": home.Record(2).done}
    assert there() == want
    assert win.open_field(root / ROOM) and there() == want
    assert win.open_campaign(p.parent / "village" / "campaign.toml") and there() == want
    p.unlink()
    assert win.open_campaign(root / "village" / "campaign.toml") and there() == {}


def test_one_menu_with_two_brackets_has_the_same_form(win, root):
    _a_room(win, root)
    room = root / ROOM
    room.write_text(room.read_text(encoding="utf-8").replace("[journey_menu]", "[[journey_menu]]"), encoding="utf-8")
    assert win.open_field(room)
    _menu_row(win)
    assert win._save_ctx["mounted"]["npc"] == "Stiltzkin"
    _type(win, stay="Not today.")
    assert _read(room)["journey_menu"] == [{"npc": "Stiltzkin", "stay": "Not today."}]


def test_only_a_room_that_has_the_menu_has_the_row(win, root):
    assert win.open_campaign(root / "aerie/campaign.toml")
    win._member_items["LIFT"].setExpanded(True)
    keys = [win._payload(win._member_items["LIFT"].child(k))[2] for k in range(win._member_items["LIFT"].childCount())]
    assert "dialogue" in keys and "journey_menu" not in keys


def test_renaming_who_opens_the_menu_keeps_it_open(win, root):
    _a_room(win, root)
    assert win.open_field(root / ROOM)
    win._goto_row("Home", "npc:0")
    _pump()
    assert "opens: " in win.insp_body.text() and ">Journey menu</a>" in win.insp_body.text()
    _type(win, name="Mogryo")
    now = _read(root / ROOM)
    assert (now["npc"][0]["name"], now["journey_menu"]["npc"]) == ("Mogryo", "Mogryo")


def test_deleting_who_opens_the_menu_says_so_first(win, root, monkeypatch):
    _a_room(win, root)
    assert win.open_field(root / ROOM)
    asked = []
    monkeypatch.setattr(win, "_confirm", lambda title, text, *a, **kw: asked.append(text) or False)
    win._delete_object("Home", "npc", single=False, idx=0, label="NPC")
    assert "1 other row names it and will be left naming nothing: Journey menu." in asked[0]


@pytest.mark.parametrize("menu", ["[journey_menu]", "[[journey_menu]]"])
def test_a_menu_that_nobody_opens_shows_it(win, root, menu):
    """On its own card, in the tally of the room, and by a mark in the tree -- as for a [[choice]]."""
    _a_room(win, root)
    room = root / ROOM
    text = room.read_text(encoding="utf-8")
    assert win.open_field(room) and win._problem_rows("Home") == []
    room.write_text(text.replace('npc = "Stiltzkin"', 'npc = "Nobody"').replace("[journey_menu]", menu), encoding="utf-8")
    assert win.open_field(room)
    assert win._problem_rows("Home") == [("journey_menu", "Journey menu")]
    assert "goto:obj:Home:journey_menu" in win.insp_body.text()
    _menu_row(win)
    assert "no NPC named 'Nobody' in this field" in win.insp_body.text().replace("&#x27;", "'")


def test_several_menus_are_edited_in_the_file(win, root):
    """The form is one table's. It must not write one over the others."""
    _a_room(win, root)
    room = root / ROOM
    text = room.read_text(encoding="utf-8")
    room.write_text(text.replace("[journey_menu]", "[[journey_menu]]") + '\n[[journey_menu]]\nnpc = "Stiltzkin"\njourneys = ["sky"]\n',
                    encoding="utf-8")
    assert win.open_field(room)
    _menu_row(win)
    said = [lb.text() for lb in win.doc_host.findChildren(QLabel)]
    assert any("2 [[journey_menu]] tables are in home.field.toml, and this form can show only one." in s for s in said), said
    assert "menu #0 offers every journey of the journeys.toml" in win.insp_body.text() and "menu #1 offers sky" in win.insp_body.text()
    assert win._save_ctx is None or win._save_ctx.get("key") != "journey_menu"


def test_removing_the_menu_takes_only_it(win, root, monkeypatch):
    _a_room(win, root)
    assert win.open_field(root / ROOM)
    was = _read(root / ROOM)
    _menu_row(win)
    monkeypatch.setattr(win, "_confirm", lambda *a, **kw: True)
    _press(win.editor_page, "Remove journey menu")
    now = _read(root / ROOM)
    assert "journey_menu" not in now and {**now, "journey_menu": was["journey_menu"]} == was
    assert win._object_item("Home", "journey_menu") is None       # nor its row: only a hub has one
    win._undo()
    _pump()
    assert win._object_item("Home", "journey_menu") is not None and win._doc("Home").data["journey_menu"] == was["journey_menu"]


# ---------------------------------------------------------------- a hub of several rooms
def _a_town(win, root):
    """The open hub, a campaign whose first room is the one it had, with an inn besides."""
    p = _a_room(win, root, CARD)
    journeyconvert.apply(journeyconvert.more_rooms(p))
    C.add_field(C.load_campaign(root / "Home" / "campaign.toml"), root / "Home", name="INN")
    assert win.open_journey(p)
    win.tree.setCurrentItem(win._root_items[0])
    _pump()
    return p


@pytest.mark.parametrize("opens", ["button", "menu", "Ctrl-K"])
def test_a_room_can_get_more(win, root, opens):
    p = _a_room(win, root, CARD)
    win.tree.setCurrentItem(win._root_items[0])
    _pump()

    def steps(dlg):
        steps.title, steps.texts = dlg.windowTitle(), _texts(dlg)
        _ok(dlg).click()
    drive = _drive(win, steps)
    {"button": lambda: _press(win.doc_host, MORE), "menu": lambda: _menu(win, win._root_items[0])[MORE](),
     "Ctrl-K": lambda: next(go for text, _k, go in win._command_index() if text == MORE)()}[opens]()
    assert drive.dlg.result() == 1 and steps.title == "Give the hub more rooms"
    assert steps.texts[0].startswith("The hub becomes a campaign with the room it has now, and you can add more")
    assert _read(p)["hub"] == {"campaign": "Home"} and _read(root / "Home/campaign.toml")["campaign"]["entry_field"] == "Home"
    assert win.statusBar().currentMessage().startswith("The hub is a campaign now. Open it to add rooms. What each file said")
    win.tree.setCurrentItem(win._root_items[0])
    _pump()
    assert _card(win) == ("The hub is the campaign Home. The stories lead back to its first room, Home.", [ENTER])
    assert MORE not in _menu(win, win._root_items[0]) and MORE not in {text for text, _k, _go in win._command_index()}


def test_a_hub_with_old_stories_has_it_in_the_menu_only(win, root):
    """The page says one next step, and that is the home."""
    _a_room(win, root, SKY)
    win.tree.setCurrentItem(win._root_items[0])
    _pump()
    assert _card(win)[1] == [OPEN, MAKE] and MORE in _menu(win, win._root_items[0])


def test_a_generated_hub_has_to_be_a_room_first(win, root):
    _hub(win, root, SKY)
    assert MORE not in _menu(win, win._root_items[0]) and MORE not in {text for text, _k, _go in win._command_index()}
    win.on_more_hub_rooms()                                        # (no dialog comes: the seam would say so)


@pytest.mark.parametrize("opens", ["button", "double-click", "the hub's menu", "the hub's link"])
def test_the_ways_into_the_town(win, root, opens):
    _a_town(win, root)
    hub = win._root_items[0]
    row = hub.child(0)
    assert win._payload(row) == ("jcampaign", "The hub's rooms: Home", "Home")
    {"button": lambda: _press(win.doc_host, ENTER), "double-click": lambda: win._on_tree_double(row),
     "the hub's menu": lambda: _menu(win, hub)[ENTER](), "the hub's link": lambda: _link(win, "hubroom")}[opens]()
    assert win.plan is not None and [m.name for m in win.plan.members] == ["Home", "INN"] and win.manifest is not None


def test_the_town_opened_is_a_campaign_without_a_story(win, root):
    _a_town(win, root)
    assert "the campaign that is the hub" in win._journey_card("jcampaign", "Home")
    assert "a member campaign" in win._journey_card("jcampaign", "village")
    start = "How the story starts…"
    for folder, story in (("Home", False), ("village", True)):
        assert win.open_campaign(root / folder / "campaign.toml")
        row = next(it for it in win._root_items if win._payload(it)[0] == "campaign")
        win.tree.setCurrentItem(row)
        _pump()
        assert (start in _menu(win, row), start in win.insp_body.text(),
                start in {text for text, _k, _go in win._command_index()}) == (story,) * 3
        assert ("whoever is in one of its rooms is home" in win.insp_body.text()) is not story
        assert win.journey_name == ("village" if story else "The hub Home")


def test_the_town_is_not_offered_as_a_story(win, root):
    _a_town(win, root)

    def steps(dlg):
        steps.offered = [box.itemText(i) for box in dlg.findChildren(QComboBox) for i in range(box.count())]
        dlg.reject()
    _drive(win, steps)
    win.on_add_journey_row()
    assert "aerie" in steps.offered and "Home" not in steps.offered
