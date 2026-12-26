"""The Workspace speaks of a journey as what it is: campaigns of your own rooms, or forks of the game's.

Two campaigns made by hand were shown as "Fork the arcs (2/2 forked)", a room you made as "source: real field 0", and the
line for a newcomer called a hub "Your field" and sent them to a Deploy button that only prints the plan. All offscreen,
hand-made campaigns, no game install."""
from __future__ import annotations

import pytest

from ff9mapkit import journey, prefs

from .test_campaign_add_existing import win  # noqa: F401 -- the offscreen window
from .test_journey_doors import DOOR
from .test_journeystart import HUB, _campaign

ROWS = '[[journey]]\nid = "a"\nname = "A"\nentry = {{ campaign = "village", field = "{}" }}\ncampaigns = ["village", "cave"]\n'


@pytest.fixture
def newcomer(monkeypatch):
    monkeypatch.setattr(prefs, "has_deployed", lambda: False)


def _two(root, text=HUB + ROWS.format("GATE"), cave=True):
    _campaign(root, "village", 6000, ["GATE", "WELL"])
    if cave:
        _campaign(root, "cave", 6100, ["MOUTH"])
    p = root / "journeys.toml"
    p.write_text(text, encoding="utf-8")
    return p


def _fork(root, folder, real_id=300):
    """Make the campaign's first room a fork of a real field, in the manifest only."""
    p = root / folder / "campaign.toml"
    text = p.read_text(encoding="utf-8")
    assert "source = 0\n" in text
    p.write_text(text.replace("source = 0\n", f"source = {real_id}\n", 1), encoding="utf-8")


def _words(win):
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtWidgets import QLabel, QPushButton
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)      # the page before this one is gone
    page = win.doc_host_lay.parentWidget()
    return ([lab.text() for lab in page.findChildren(QLabel)]
            + [b.text() for b in page.findChildren(QPushButton)])


def test_a_journey_of_your_own_campaigns_does_not_speak_of_forks(win, tmp_path):  # noqa: F811
    assert win.open_journey(_two(tmp_path))
    words = _words(win)
    assert "Campaigns   (2/2 made)" in words and words.count("your own rooms") == 2
    assert not [w for w in words if "fork" in w.lower()], words


def test_a_campaign_that_is_not_there_yet_can_be_made_or_forked(win, tmp_path):  # noqa: F811
    assert win.open_journey(_two(tmp_path, cave=False))
    words = _words(win)
    assert "Campaigns   (1/2 made)" in words and "not made yet" in words
    hint = next(w for w in words if "don't exist yet" in w)
    assert "New Campaign…" in hint and "import-chain" in hint
    (tmp_path / "cave").mkdir()
    (tmp_path / "cave" / "campaign.toml").write_text('[campaign]\nname = "C"\nid_base = 6100\n', encoding="utf-8")
    assert win.open_journey(tmp_path / "journeys.toml") and "no rooms yet" in _words(win)
    (tmp_path / "cave" / "campaign.toml").write_text("[campaign\n", encoding="utf-8")
    assert win.open_journey(tmp_path / "journeys.toml") and "cannot be read" in _words(win)


def test_a_journey_of_forks_keeps_its_fork_card(win, tmp_path):  # noqa: F811
    p = _two(tmp_path)
    _fork(tmp_path, "village")
    assert win.open_journey(p)
    words = _words(win)
    assert {"Campaigns   (2/2 made)", "forked", "your own rooms"} <= set(words)
    assert "Fill entry from forks" not in words, "the row names the room it starts in"
    _fork(tmp_path, "cave")
    assert win.open_journey(p)
    words = _words(win)
    assert "Fork the arcs   (2/2 forked)" in words and words.count("forked") == 2


def test_a_region_added_to_your_own_campaigns_has_its_fork_button(win, tmp_path):  # noqa: F811
    from ff9mapkit import refarc
    p = _two(tmp_path)
    text, _notes = refarc.append_region_to_arc(p.read_text(encoding="utf-8"), refarc.load_reference_arcs().arcs[2])
    p.write_text(text, encoding="utf-8")
    assert win.open_journey(p)
    words = _words(win)
    assert "Campaigns   (2/3 made)" in words and "Fork" in words
    assert "which <b>Fork</b> runs for you" in next(w for w in words if "don't exist yet" in w)


def test_a_scaffold_nobody_forked_yet_keeps_its_playbook(win, tmp_path):  # noqa: F811
    from ff9mapkit import refarc
    arcs = refarc.ReferenceArcSet("Two arcs", refarc.load_reference_arcs().arcs[:2])
    p = refarc.arc_hub(arcs).write(tmp_path)
    assert win.open_journey(p)
    words = _words(win)
    assert "Fork the arcs   (0/2 forked)" in words and words.count("Fork") == 2 and "Fill entry from forks" not in words
    assert "Fill entry from forks…" not in [e[0] for e in win._command_index()]


def test_a_scaffold_of_an_older_kit_can_still_be_filled_in(win, tmp_path):  # noqa: F811
    p = _two(tmp_path, HUB + ROWS.format("ENTRY_MEMBER"))
    assert win.open_journey(p) and "Fill entry from forks" in _words(win)
    assert "Fill entry from forks…" in [e[0] for e in win._command_index()]
    _fork(tmp_path, "village")
    win.on_reconcile_journey()
    assert "ENTRY_MEMBER" not in p.read_text(encoding="utf-8") and "Fill entry from forks" not in _words(win)


def test_the_missing_campaign_message_names_both_ways_to_make_it(tmp_path):
    errors = journey.lint_manifest(journey.load_journeys(_two(tmp_path, cave=False)))[0]
    assert len(errors) == 1
    assert "`ff9mapkit new-campaign cave --name <name>`" in errors[0]
    assert "`ff9mapkit import-chain <seed> --out cave`" in errors[0]


def test_a_room_you_made_has_no_real_field(win, tmp_path):  # noqa: F811
    _two(tmp_path)
    _fork(tmp_path, "village")
    assert win.open_campaign(tmp_path / "village" / "campaign.toml")

    def source(name):
        return next(ln for _head, lines in win._inspect_field(name) for ln in lines if "source:" in ln)
    assert "source: real field 300 ·" in source("GATE")
    assert "source: none (a room you made) ·" in source("WELL")


# ---------------------------------------------------------------- the line for somebody who never deployed
def test_the_first_run_line_names_what_is_open(win, tmp_path, newcomer):  # noqa: F811
    p = _two(tmp_path)
    assert win.open_journey(p)
    text, actions = win._next_actions()
    assert text == "Your hub is ready — put it in your game from Build & Deploy."
    assert [a[0] for a in actions] == ["Open Build & Deploy"]
    assert win._spine_btns_lay.itemAt(0).widget().text() == "Open Build && Deploy"      # a single & is not drawn
    assert win.build_deploy.rb_jour_preview.isChecked()     # why it does not send you to Deploy: that prints the plan
    actions[0][1]()
    assert win.tabs.currentWidget() is win.build_deploy
    assert win.open_campaign(tmp_path / "village" / "campaign.toml")
    assert win._next_actions()[0] == "Your campaign is ready — press Deploy to put it in your game."
    assert win.open_field(tmp_path / "cave" / "MOUTH" / "MOUTH.field.toml")
    assert win._next_actions()[0] == "Your field is ready — press Deploy to put it in your game."


def test_the_first_run_line_is_silent_over_an_empty_hub_or_campaign(win, tmp_path, newcomer):  # noqa: F811
    p = tmp_path / "journeys.toml"
    p.write_text(HUB, encoding="utf-8")
    assert win.open_journey(p) and win._next_actions() == ("", [])
    from ff9mapkit import campaign
    campaign.new_campaign("MINE", "FF9CustomMap-mine", tmp_path / "mine", id_base=6000)
    assert win.open_campaign(tmp_path / "mine" / "campaign.toml") and win._next_actions() == ("", [])


def test_the_first_run_line_does_not_say_ready_over_a_broken_journey(win, tmp_path, newcomer):  # noqa: F811
    p = _two(tmp_path, HUB + ROWS.format("NOWHERE"))
    assert win.open_journey(p)
    assert win._next_actions() == ("This hub has 1 problem — look at it before you deploy.", [])
    p.write_text(HUB + ROWS.format("GATE"), encoding="utf-8")
    assert win.open_journey(p) and win._next_actions()[0].startswith("Your hub is ready")


def test_the_first_run_line_does_not_say_ready_over_a_door_to_a_removed_room(win, tmp_path, newcomer, monkeypatch):  # noqa: F811
    c = _campaign(tmp_path, "village", 6000, ["GATE", "WELL"], extra={"GATE": DOOR.format(6001, 0)})
    ready = "Your campaign is ready — press Deploy to put it in your game."
    monkeypatch.setattr(win, "_confirm", lambda *a, **k: True)
    assert win.open_campaign(c / "campaign.toml") and win._spine_text.text() == ready
    win.on_remove_room("WELL")
    lost, ((label, show, _accent),) = win._next_actions()
    assert lost == "A door still leads to a room that was removed — change it before you deploy." and label == "Show me"
    assert win._spine_text.text() == lost
    assert win.open_campaign(c / "campaign.toml") and win._spine_text.text() == lost        # and when it is opened again
    win.problems.clear()
    show()
    assert "leads to WELL, which was taken out of the campaign" in win.problems.item(0).text()
    gate = c / "GATE" / "GATE.field.toml"
    was = gate.read_text(encoding="utf-8")
    gate.write_text(was.replace(DOOR.format(6001, 0), ""), encoding="utf-8")
    win._follow_doors()                                                                     # what a save starts
    assert win._spine_text.text() == ready
    gate.write_text(was, encoding="utf-8")
    win.on_put_back_room("WELL")
    assert win._spine_text.text() == ready
