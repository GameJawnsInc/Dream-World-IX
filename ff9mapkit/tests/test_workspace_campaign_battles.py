"""A campaign's battles in the app: their rows in the tree, what can be done with one, and that a deploy, a save and a pick
know them.

What the files become is in test_campaign_battles.py and test_add_battle.py. Here: that every way to it leads there, and
that the window shows the campaign as it is afterwards. The game is the made-up one of test_add_battle.py, and a command that
the window runs as a job runs here in the same process."""
from __future__ import annotations

import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6", reason="GUI extra not installed")

from PySide6.QtWidgets import QFileDialog                                               # noqa: E402

from ff9mapkit import campaignbattles, cli, infohub, prefs                              # noqa: E402
from ff9mapkit.editor import jobs                                                       # noqa: E402
from ff9mapkit.workspace import shell                                                   # noqa: E402

from .test_add_battle import DONOR, ITS_MAP, _files, _fork, _wipe, lamp, the_game       # noqa: E402, F401
from .test_campaign_battles import FIGHT, _battle, _plan, _say                          # noqa: E402
from .test_same_rooms import _patch                                                     # noqa: E402
from .test_workspace_dialogs_b7 import (_box, _no_modal_past_the_seam, _no_real_install, _ok, _pump, _refused,  # noqa: E402, F401
                                        app, win)
from .test_workspace_rearrange import _here, _offers, _pick                             # noqa: E402
from .test_workspace_storystart import _drive, _link, _problems                         # noqa: E402

#: the imported fixture spends it too, but the census of test_seam_watchdog_b9.py follows no import
pytestmark = pytest.mark.usefixtures("seam_watchdog")

MOTH, RAY = "MOTH/battle.toml", "RAY/battle.toml"


@pytest.fixture
def job(win, monkeypatch):                                                             # noqa: F811
    """The commands that the window ran, each one finished before the next line of the test."""
    ran = []

    def run(argv, *, on_finished=None, **kw):
        assert argv[:3] == [sys.executable, "-m", "ff9mapkit"]
        ran.append((argv[3:], kw))
        rc = cli.main(argv[3:])
        if on_finished is not None:
            on_finished(rc)
        return True
    monkeypatch.setattr(win, "run_job", run)
    return ran


@pytest.fixture
def camp(win, lamp):                                                                   # noqa: F811
    """LAMP, LAMP_1 and the battle MOTH, number 6050, which LAMP_1 starts."""
    b = _fork(lamp)
    room = lamp / "LAMP_1/LAMP_1.field.toml"
    room.write_text(room.read_text(encoding="utf-8") + FIGHT.format(b.number), encoding="utf-8")
    assert win.open_campaign(lamp / "campaign.toml")
    return lamp


def _card(win, label) -> str:
    win.tree.setCurrentItem(win._battle_items[label])
    _pump()
    return win.insp_body.text()


def _rows(win) -> list:
    root = win._root_items[-1]
    return [root.child(i).text(0) for i in range(root.childCount())]


def _marked(win, label) -> bool:
    return bool(win._battle_items[label].data(0, shell._PROBLEM))


def _aim(win) -> str:
    return win._deploy_target().replace("\\", "/")


# ---------------------------------------------------------------- the rows
def test_the_battles_stand_below_the_rooms(win, camp):
    _fork(camp, "RAY")
    assert win.open_campaign(camp / "campaign.toml")
    assert _rows(win) == ["LAMP", "LAMP_1", "MOTH", "RAY"] and not _marked(win, MOTH)
    assert "this campaign brings into the game" in win._battle_items[MOTH].toolTip(0)
    assert _offers(win, win._battle_items[MOTH]) == ["Open in the Battle tab", "Remove from the campaign…"]
    assert {"Add battle…", "Add existing battle…"} <= set(_offers(win, win._root_items[-1]))
    card = _card(win, MOTH)
    assert "number: 6050" in card and f"a copy of: {DONOR}" in card and ITS_MAP in card and "goto:LAMP_1" in card
    assert "not there" not in card and [c.label for c in win._content_crumbs] == ["lamp", "MOTH"]
    assert win._content_chip == "battle"
    win.tree.setCurrentItem(win._root_items[-1])
    _pump()
    assert "2 fields and 2 battles" in win.insp_body.text()


def test_a_battle_that_can_not_be_built_is_marked_and_says_why(win, camp, job):
    _wipe(camp / "MOTH")                                                         # a fresh clone of the repository
    _say(camp, MOTH, "GONE/battle.toml")
    assert win.open_campaign(camp / "campaign.toml")
    assert _marked(win, MOTH) and _marked(win, "GONE/battle.toml")
    assert "Right-click it to make them from the game" in win._battle_items[MOTH].toolTip(0)
    assert "There is no such file. Correct the row in campaign.toml" in win._battle_items["GONE/battle.toml"].toolTip(0)
    assert _offers(win, win._battle_items["GONE/battle.toml"]) == ["Remove from the campaign…"]
    assert "The build needs files that are not there" in _card(win, MOTH)
    _link(win, f"getbattle:{MOTH}")
    assert [argv for argv, _kw in job] == [["fetch-assets", str(camp / MOTH)]]
    assert not _marked(win, MOTH) and _here(win) == "MOTH" and "not there" not in win.insp_body.text()
    assert "getbattle:" not in win.insp_body.text() and win.statusBar().currentMessage() == "MOTH has its files"
    win._open_battle("GONE/battle.toml")
    assert "GONE/battle.toml: there is no such file" in _problems(win) and win.battle.path is None


def test_the_guide_does_not_say_ready_over_a_battle_that_can_not_be_built(win, camp, job, monkeypatch):
    monkeypatch.setattr(prefs, "has_deployed", lambda: False)                    # it guides whoever never deployed
    monkeypatch.setattr(win, "_confirm", lambda *a, **k: True)
    ready = "Your campaign is ready — press Deploy to put it in your game."
    assert win.open_campaign(camp / "campaign.toml") and win._spine_text.text() == ready
    assert win.statusBar().currentMessage() == "lamp — 2 fields and 1 battle — mod folder FF9CustomMap-lamp"
    _wipe(camp / "MOTH")
    _say(camp, MOTH, "GONE/battle.toml")
    assert win.open_campaign(camp / "campaign.toml")
    text, ((label, show, _accent),) = win._next_actions()
    assert text == "2 battles can't be built yet — look at them before you deploy." and label == "Show me"
    show()
    assert _here(win) == "MOTH" and win._spine_text.text() == text
    _link(win, f"getbattle:{MOTH}")
    assert win._spine_text.text() == "1 battle can't be built yet — look at it before you deploy."
    win.on_remove_battle("GONE/battle.toml")
    assert win._spine_text.text() == ready


def test_a_battle_that_lost_its_author_s_own_map_does_not_offer_the_games(win, camp):
    _battle(camp / "RAY", number=6093, name="RAY", bbg="BBG_B410")               # no word on what its files were made from
    _say(camp, MOTH, RAY)
    (camp / "RAY/BBG_B410.fbx").unlink()
    assert win.open_campaign(camp / "campaign.toml")
    assert _marked(win, RAY) and "Right-click" not in win._battle_items[RAY].toolTip(0)
    assert _offers(win, win._battle_items[RAY]) == ["Open in the Battle tab", "Remove from the campaign…"]
    assert "BBG_B410.fbx" in _card(win, RAY) and "getbattle:" not in win.insp_body.text()


@pytest.mark.parametrize("row, says", [
    ('bbg = "BBG_B013"\n', "changes the game's own battles on this map"),
    ('bbg = "BBG_B410"\nrepoint_scene = 67\n', "gives battle 67 of the game another map"),
])
def test_a_battle_without_a_number_says_what_it_changes(win, camp, row, says):
    (camp / "RAY").mkdir()
    (camp / RAY).write_text(f"[battlemap]\n{row}", encoding="utf-8")
    _say(camp, MOTH, RAY)
    assert win.open_campaign(camp / "campaign.toml")
    assert says in _card(win, RAY) and "number:" not in win.insp_body.text() and "No room starts it" not in win.insp_body.text()


def test_a_room_without_a_campaign_has_none_of_it(win, camp):
    assert win.open_field(camp / "LAMP_1/LAMP_1.field.toml")
    assert win._battle_items == {} and win._battles() == []


# ---------------------------------------------------------------- opening one
@pytest.mark.parametrize("way", ["double-click", "right-click", "the card", "Ctrl-K", "the encounter"])
def test_every_way_opens_it_in_the_battle_tab(win, camp, way):
    row = win._battle_items[MOTH]
    if way == "double-click":
        win._on_tree_double(row, 0)
    elif way == "right-click":
        _pick(win, row, "Open in the Battle tab")
    elif way == "the card":
        _card(win, MOTH)
        _link(win, f"battle:{MOTH}")
    elif way == "Ctrl-K":
        next(go for text, kind, go in win._command_index() if (text, kind) == ("MOTH", "battle"))()
        assert _here(win) == "MOTH"
        return
    else:
        win._goto_battle_scene("6050")
    assert win.tabs.currentWidget() is win.battle and win.battle.path.resolve() == (camp / MOTH).resolve()
    assert "part of lamp" in win.battle.path_lbl.text()


def test_one_that_is_open_keeps_what_is_typed(win, camp):
    win._open_battle(MOTH)
    win.battle.data["battlemap"]["bbg"] = "BBG_B999"
    win.tabs.setCurrentWidget(win.map)
    win._open_battle(MOTH)
    assert win.battle.data["battlemap"]["bbg"] == "BBG_B999" and win.tabs.currentWidget() is win.battle


def test_an_encounter_with_another_battle_goes_on_as_before(win, camp):
    win._goto_battle_scene("67")
    assert win.tabs.currentWidget() is win.battle and win.battle.path is None


def test_a_row_follows_what_the_battle_tab_saved(win, camp):
    _card(win, MOTH)
    win._open_battle(MOTH)
    win.battle.data["battlemap"].update(scene_name="LAMP_MOTH", scene_id=6077)
    assert win.battle.save()
    win.tabs.setCurrentWidget(win.map)
    _pump()
    assert _rows(win) == ["LAMP", "LAMP_1", "LAMP_MOTH"] and "number: 6077" in win.insp_body.text()


def test_files_that_are_kept_elsewhere_are_found(win, camp):
    at = camp / "out/ray"
    _battle(camp / "RAY", number=6093, name="RAY", bbg="BBG_B410", files=at)
    campaignbattles.add(_plan(camp), camp, camp / RAY, files=at)
    assert win.open_campaign(camp / "campaign.toml") and not _marked(win, RAY)
    win._open_battle(RAY)
    assert win.battle.files.resolve() == at.resolve()
    said = []
    win.battle._post = lambda errs, warns, head, **kw: said.append((errs, warns))
    win.battle._check()
    assert said == [([], [])]


# ---------------------------------------------------------------- what F9 deploys
def test_f9_deploys_the_battle_on_its_tab_and_the_campaign_on_the_others(win, camp):
    assert _aim(win).endswith("lamp/campaign.toml")
    win._open_battle(MOTH)
    assert _aim(win).endswith("lamp/MOTH/battle.toml")
    win.tabs.setCurrentWidget(win.map)
    assert _aim(win).endswith("lamp/campaign.toml")
    win.tabs.setCurrentWidget(win.battle)
    assert _aim(win).endswith("lamp/MOTH/battle.toml")
    win.tabs.setCurrentWidget(win.build_deploy)
    assert _aim(win).endswith("lamp/MOTH/battle.toml")                            # what was looked at last
    win.tabs.setCurrentWidget(win.editor_page)
    assert _aim(win).endswith("lamp/campaign.toml")


def test_f9_leaves_any_other_target_alone(win, camp, tmp_path):
    other = _battle(tmp_path / "loose", number=6190, name="LOOSE", bbg="BBG_B411")
    win._open_battle(MOTH)
    assert win.battle.load(other) and _aim(win).endswith("loose/battle.toml")
    win.tabs.setCurrentWidget(win.map)
    assert _aim(win).endswith("loose/battle.toml")                                # nothing says that the campaign is meant
    room = camp / "LAMP_1/LAMP_1.field.toml"
    win.build_deploy.set_target(room)
    win._open_battle(MOTH)
    win.build_deploy.set_target(room)
    win.tabs.setCurrentWidget(win.editor_page)
    win.tabs.setCurrentWidget(win.battle)
    assert _aim(win).endswith("LAMP_1.field.toml")


@pytest.fixture
def installed(_no_real_install):                                                        # noqa: F811
    """The made-up install, with the campaign's rooms in a folder of its own."""
    game = _no_real_install[0]
    (game / "Memoria.ini").write_text('[Mod]\nFolderNames = "FF9CustomMap-lamp", "FF9CustomMap"\n', encoding="utf-8")
    _patch(game, "FF9CustomMap-lamp", "FieldScene 6000 10 LAMP LAMP 6000", "FieldScene 6001 10 LAMP_1 LAMP_1 6001")
    return game


def test_the_deploy_tab_names_the_folder_that_the_battle_goes_into(win, camp, installed, monkeypatch):
    said, ran = [], []
    monkeypatch.setattr(win.build_deploy, "_confirm", lambda title, text: said.append(text) or True)
    monkeypatch.setattr(win.build_deploy, "_stream", lambda argv, **kw: ran.append((argv, kw)))
    monkeypatch.setattr(win.build_deploy, "has_tools", False)
    win._open_battle(MOTH)
    assert "FF9CustomMap-lamp" in win.build_deploy.status.text()
    assert win.build_deploy.battle_dest.text() == "Mod folder: FF9CustomMap-lamp"
    win.build_deploy._go_battle(str(camp / MOTH))
    (argv, kw), text = ran[0], said[0]
    assert argv[argv.index("--mod-folder") + 1] == "FF9CustomMap-lamp" and "FF9CustomMap-lamp" in text
    assert kw["ok_headline"].endswith("FF9CustomMap-lamp")


def test_a_named_folder_wins_and_a_file_that_can_not_be_read_goes_where_the_tab_says(camp, installed, monkeypatch, tmp_path):
    assert jobs.battle_folder(camp / MOTH, "FF9CustomMap") == "FF9CustomMap-lamp"
    assert jobs.battle_folder(tmp_path / "none.toml", "FF9CustomMap-mine") == "FF9CustomMap-mine"
    monkeypatch.setenv("FF9_MOD_FOLDER", "FF9CustomMap-pinned")
    assert jobs.battle_folder(camp / MOTH, "FF9CustomMap") == "FF9CustomMap-pinned"


def test_the_campaigns_own_deploy_says_that_the_battles_go_along(win, camp):
    assert "2 fields (ids 6000-6001) and 1 battle →" in win.build_deploy.status.text()


# ---------------------------------------------------------------- a new one
def _new(copy="67", name=None, on=""):
    """The steps that fill in Add battle… and press OK."""
    def steps(dlg):
        steps.title, steps.was = dlg.windowTitle(), _box(dlg, "Name").text()
        _box(dlg, "Copy of").setText(copy)
        _box(dlg, "Map").setText(on)
        if name is not None:
            _box(dlg, "Name").setText(name)
        _ok(dlg).click()
    return steps


@pytest.mark.parametrize("opens", ["a right click", "Ctrl-K"])
def test_add_battle_copies_one_of_the_games(win, camp, job, opens):
    steps = _new(name="ray", on="bbg_b021")
    _drive(win, steps)
    if opens == "Ctrl-K":
        next(go for text, _kind, go in win._command_index() if text == "Add battle to campaign…")()
    else:
        _pick(win, win._root_items[-1], "Add battle…")
    assert (steps.title, steps.was) == ("Add battle to campaign", "LAMP_BATTLE1")
    (argv, kw), = job
    assert argv == ["add-battle", str(camp / "campaign.toml"), "--fork-scene", DONOR, "--name", "ray", "--map", "BBG_B021"]
    assert kw["subject"] == "Add battle ray" and "UnityPy" in kw["fail_hint"]
    assert _rows(win) == ["LAMP", "LAMP_1", "MOTH", "ray"] and [b.toml_rel for b in win.plan.battles] == [MOTH, "ray/battle.toml"]
    # it is open, with the row selected
    assert win.battle.path == camp / "ray/battle.toml" and win.tabs.currentWidget() is win.battle and _here(win) == "ray"
    assert win.statusBar().currentMessage().startswith(("Added ray", "Build & Deploy aimed at"))


def test_the_suggested_name_is_free(win, camp, job):
    _drive(win, _new())
    win.on_add_battle()
    steps = _new()
    _drive(win, steps)
    win.on_add_battle()
    assert steps.was == "LAMP_BATTLE2" and _rows(win)[2:] == ["MOTH", "LAMP_BATTLE1", "LAMP_BATTLE2"]
    assert [b.number for b in win._battles()] == [6050, 6051, 6052]


@pytest.mark.parametrize("label, value, says", [
    ("Copy of", "", "Say which of the game's battles to copy"),
    ("Copy of", "EF_R999", "EF_R999 is not one of the game's battles"),
    ("Name", "", "Name is empty"),
    ("Name", "THE RAY", "the game can't find a battle that has a space in its name"),
    ("Name", "RAY-2", "letters, digits and underscores only"),
    ("Name", "EF_R007", "one of the game's own battles"),
    ("Name", "LAMP_1", "is there already"),
    ("Map", "BBG_B900", "BBG_B900 is not one of the game's battle maps"),
])
def test_what_can_not_be_made_keeps_the_dialog_open(win, camp, job, label, value, says):
    was = _files(camp)

    def steps(dlg):
        for box, text in {"Copy of": "EF_R007", "Name": "RAY", "Map": "", label: value}.items():
            _box(dlg, box).setText(text)
        _refused(dlg, label, says)
        dlg.reject()
    _drive(win, steps)
    win.on_add_battle()
    assert _files(camp) == was and not job


def test_a_copy_that_fails_leaves_the_window_as_it_was(win, camp, job, monkeypatch):
    monkeypatch.setattr(cli, "_has_unitypy", lambda: False)
    _drive(win, _new(name="RAY"))
    win.on_add_battle()
    assert len(job) == 1 and _rows(win) == ["LAMP", "LAMP_1", "MOTH"] and win.battle.path is None


def test_a_copy_that_is_done_after_another_project_was_opened_changes_nothing_there(win, camp, monkeypatch):
    done = []
    monkeypatch.setattr(win, "run_job", lambda argv, *, on_finished=None, **kw: done.append((argv, on_finished)) or True)
    _drive(win, _new(name="RAY"))
    win.on_add_battle()
    assert win.open_field(camp / "LAMP_1/LAMP_1.field.toml")
    (argv, finished), = done
    finished(cli.main(argv[3:]))
    assert win.plan is None and win.battle.path is None


# ---------------------------------------------------------------- one that is made already
def _choose(monkeypatch, path):
    asked = []
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: asked.append(a[2]) or (str(path or ""), ""))
    return asked


def test_a_battle_from_elsewhere_is_copied_in(win, camp, monkeypatch, tmp_path):
    made = _battle(tmp_path / "loose", number=6190, name="RAY", bbg="BBG_B411")
    asked = _choose(monkeypatch, made)
    _pick(win, win._root_items[-1], "Add existing battle…")
    assert asked == [str(camp)] and _rows(win) == ["LAMP", "LAMP_1", "MOTH", "RAY"] and _here(win) == "RAY"
    assert (camp / RAY).is_file() and (camp / "RAY/BBG_B411.fbx").is_file() and made.is_file() and not _marked(win, RAY)


def test_the_battle_that_is_open_is_suggested_and_goes_on_as_the_campaigns(win, camp, monkeypatch, tmp_path):
    made = _battle(tmp_path / "loose", number=6190, name="RAY", bbg="BBG_B411")
    assert win.battle.load(made)
    asked = _choose(monkeypatch, made)
    win.on_add_existing_battle()
    assert asked == [str(made)]
    assert win.battle.path != made and win.battle.path.resolve().is_relative_to(camp.resolve())
    assert "part of lamp" in win.battle.path_lbl.text()


def test_a_cancelled_question_about_unsaved_edits_adds_nothing(win, camp, monkeypatch, tmp_path):
    made = _battle(tmp_path / "loose", number=6190, name="RAY", bbg="BBG_B411")
    assert win.battle.load(made)
    win.battle.data["battlemap"]["scene_id"] = 6191
    monkeypatch.setattr(win.battle, "_ask_unsaved", lambda: "cancel")
    was = _files(camp)
    _choose(monkeypatch, made)
    win.on_add_existing_battle()
    assert _files(camp) == was and win.battle.path == made


@pytest.mark.parametrize("pick, says", [("LAMP_1/LAMP_1.field.toml", "battle"), (MOTH, "already")])
def test_what_can_not_be_added_says_why(win, camp, monkeypatch, pick, says):
    was = _files(camp)
    _choose(monkeypatch, camp / pick)
    win.on_add_existing_battle()
    assert _files(camp) == was and says in _problems(win) and "Couldn't add the battle" in win.banner.text()


def test_nothing_picked_nothing_done(win, camp, monkeypatch):
    was = _files(camp)
    _choose(monkeypatch, None)
    win.on_add_existing_battle()
    assert _files(camp) == was


# ---------------------------------------------------------------- taking one out
def test_remove_asks_and_leaves_the_files(win, camp, monkeypatch):
    asked = []
    monkeypatch.setattr(win, "_confirm", lambda title, text: asked.append((title, text)) or len(asked) > 1)
    was = _files(camp)
    _pick(win, win._battle_items[MOTH], "Remove from the campaign…")
    assert _files(camp) == was and _rows(win)[-1] == "MOTH"                       # they said no
    _pick(win, win._battle_items[MOTH], "Remove from the campaign…")
    assert asked[0] == asked[1] and "MOTH" in asked[0][0] + asked[0][1]
    assert _rows(win) == ["LAMP", "LAMP_1"] and _plan(camp).battles == [] == win.plan.battles
    assert (camp / MOTH).is_file() and _here(win) == "lamp"


def test_a_shipped_example_takes_no_battle(win, camp, job, monkeypatch, tmp_path):
    monkeypatch.setattr(win, "_protected_campaign_words", lambda: "This is one of the kit's own examples.")
    was = _files(camp)
    win.on_add_battle()
    assert "one of the kit's own examples" in _problems(win)
    win.problems.clear()
    _choose(monkeypatch, _battle(tmp_path / "loose", number=6190, name="RAY", bbg="BBG_B411"))
    win.on_add_existing_battle()
    assert "one of the kit's own examples" in _problems(win) and _files(camp) == was and not job


# ---------------------------------------------------------------- the rest of the window
def test_an_encounter_names_and_offers_the_campaigns_battle(win, camp):
    row, = [e for e in infohub.browse("", kinds=("encounter", "scene"), limit=1, campaign_context=win.plan)]
    assert (row.name, row.ident) == ("MOTH", 6050) and "scene = 6050" in infohub.snippet(row)
    assert ("id", "6050") in infohub.detail(row, campaign_context=win.plan).facts
    said, = win._battle_party_lines({"encounter": {"scene": 6050}})
    assert "scene 6050 — MOTH" in said and 'href="goto:battle:6050"' in said
    said, = win._battle_party_lines({"encounter": {"scene": 6051}})
    assert "scene 6051</a>" in said                                               # none that anybody knows


def test_a_deploy_of_the_campaign_waits_for_a_battle_that_is_not_saved(win, camp):
    win._open_battle(MOTH)
    win._save_left = {"members": [], "battle": True}
    left = win._unsaved_in_target
    assert left(camp / "campaign.toml") == left(camp / MOTH) == ["battle.toml"]
    assert left(camp / "LAMP/LAMP.field.toml") == []


def test_an_edit_of_a_battle_is_an_edit_since_the_last_deploy(win, camp):
    assert win._drift_files()[MOTH]["battlemap"]["scene_id"] == 6050
    win._open_battle(MOTH)
    win.battle.data["battlemap"]["scene_id"] = 6077                                 # typed, and not saved
    win.tabs.setCurrentWidget(win.map)
    assert win._drift_files()[MOTH]["battlemap"]["scene_id"] == 6077
    assert win._drift_files(from_disk=True)[MOTH]["battlemap"]["scene_id"] == 6050


def test_a_closed_campaign_leaves_no_battle_behind(win, camp):
    win._close_project()
    assert win._battle_items == {} and win._battles() == []
