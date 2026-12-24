"""``lint-campaign`` and ``lint-journey`` check the rooms too, as the build does.

A door written ``to = "HALL"`` passed both and then stopped ``build-all``; in a journey it stopped the deploy half way,
with the first campaigns already installed. And a hub whose rows start in fields that nothing installs passed without a
word. All pure: hand-made campaigns, no game install."""
from __future__ import annotations

import pytest

from ff9mapkit import build, campaign, journey
from ff9mapkit.cli import main

from .test_campaign_add_existing import win  # noqa: F401 -- the offscreen window
from .test_journey_doors import BODY, DOOR, ROW, _add, _install, _lint, _pair
from .test_journeystart import JOURNEY_FLAG, _campaign, _script, _write

BY_NAME = '\n[[gateway]]\nto = "WELL"\nzone = [[-100, -200], [100, -200], [100, -300], [-100, -300]]\n'


def _check(root, folder="village"):
    return campaign.lint_campaign(campaign.load_campaign(root / folder / "campaign.toml"), root / folder, rooms=True)


@pytest.mark.parametrize("gate", [
    BY_NAME,                                                                         # a room's name, not its id
    '\n[[gateway]]\nto = 6001\n',                                                    # no place to stand
    DOOR.format(6001, 0) + 'requires_flag = "ghost"\n',                              # a flag nobody named
    '\n[[npc]]\nname = "Guard"\npreset = "vivvi"\npos = [0, 0]\n',
    '\n[[layers]]\nimage = "gone.png"\nz = 100\n',
    "\n[gateway]\nto = 6001\n",                                                      # one bracket: the file does not load
    DOOR.format(6001, 0),                                                            # ...and one that is right
])
def test_the_check_refuses_what_the_build_refuses(tmp_path, monkeypatch, gate):
    monkeypatch.setattr(build, "build_script", lambda *a, **k: _script(b"\x04"))
    _campaign(tmp_path, "village", 6000, ["GATE", "WELL"], extra={"GATE": BODY + gate, "WELL": BODY})
    errors, _warnings = _check(tmp_path)
    if gate == DOOR.format(6001, 0):
        campaign.build_campaign(tmp_path / "village" / "campaign.toml")
        assert errors == []
    else:
        with pytest.raises((build.BuildError, ValueError)) as refused:
            campaign.build_campaign(tmp_path / "village" / "campaign.toml")
        assert len(errors) == 1 and errors[0].startswith("member GATE: ")
        assert errors[0].removeprefix("member GATE: ") in str(refused.value)


def test_a_room_whose_check_crashes_is_reported_and_the_others_are_still_checked(tmp_path, monkeypatch):
    _campaign(tmp_path, "village", 6000, ["GATE", "WELL"], extra={"GATE": BODY + BY_NAME, "WELL": BODY + BY_NAME})
    real = build.validate
    monkeypatch.setattr(build, "validate", lambda p: real(p) if p.name == "WELL" else {}["gone"])
    first, second = _check(tmp_path)[0]
    assert first == "member GATE: the build could not read it (KeyError: 'gone')"
    assert second.startswith("member WELL: [[gateway]] to = 'WELL'")


def test_only_a_check_reads_the_rooms(tmp_path, capsys):
    """The build checks every room by itself, so what it runs first need not; opening a journey stays quick."""
    p = _pair(tmp_path, BY_NAME)
    plan = campaign.load_campaign(tmp_path / "village" / "campaign.toml")
    assert campaign.lint_campaign(plan, tmp_path / "village")[0] == [] and _lint(p)[0] == []
    assert main(["lint-campaign", str(tmp_path / "village" / "campaign.toml")]) == 2
    assert "error: member GATE: [[gateway]] to = 'WELL'" in capsys.readouterr().err
    assert main(["lint-journey", str(p)]) == 2
    assert "error: campaign 'village': member GATE: [[gateway]] to = 'WELL'" in capsys.readouterr().err


def test_a_room_is_checked_with_the_flags_of_its_campaign_and_its_journey(tmp_path):
    named = DOOR.format(6001, 0) + 'requires_flag = "{}"\n'
    _pair(tmp_path, named.format("met_vivi"), row=ROW + "\n" + JOURNEY_FLAG)
    assert _check(tmp_path)[0] == []
    _add(tmp_path / "village" / "campaign.toml", '\n[[flag]]\nname = "well_open"\nindex = 9000\n')
    _add(tmp_path / "village" / "WELL" / "WELL.field.toml", named.replace("6001", "6000").format("well_open"))
    assert _check(tmp_path)[0] == []


def test_a_journey_with_a_broken_room_installs_nothing(tmp_path, monkeypatch, capsys):
    """The first campaign is sound. It used to be in the game by the time the second one's build stopped."""
    p = _pair(tmp_path, DOOR.format(6100, 0), mouth=BY_NAME.replace("WELL", "GATE"))
    assert _install(p, tmp_path, monkeypatch, None) == (2, {})
    assert "campaign 'cave': member MOUTH: [[gateway]] to = 'GATE'" in capsys.readouterr().err


def test_files_that_come_from_the_game_are_a_warning(tmp_path):
    """A checkout has the rooms as they were written, not what the kit reads out of the game: nothing is wrong with
    them. The other mistakes of such a room are still errors."""
    toml = '[camera]\nborrow = "camera.bgx"\n\n[walkmesh]\nreference = "walkmesh.bgi"\n'
    _campaign(tmp_path, "village", 6000, ["GATE", "WELL"], extra={"GATE": toml + BY_NAME, "WELL": toml})
    errors, warnings = _check(tmp_path)
    assert len(errors) == 1 and "to = 'WELL'" in errors[0]
    assert [w for w in warnings if "extract-field" in w and "camera.bgx" in w and w.startswith("member WELL: ")]
    path = tmp_path / "village" / "campaign.toml"                    # the same rooms as forks of real ones
    path.write_text(path.read_text(encoding="utf-8").replace("source = 0", "source = 300")
                    .replace('mode = "editable"', 'mode = "borrow"'), encoding="utf-8")
    errors, warnings = _check(tmp_path)
    assert len(errors) == 1 and "to = 'WELL'" in errors[0]
    said = [w for w in warnings if "taken from the game" in w]
    assert len(said) == 1 and said[0].startswith("GATE, WELL: ") and "fetch-assets" in said[0]
    assert not [w for w in warnings if "not found" in w]


# ---------------------------------------------------------------- a row that starts in a single field
def _deployed(game, folder, line):
    (game / folder).mkdir(parents=True, exist_ok=True)
    (game / folder / "DictionaryPatch.txt").write_text(line + "\n", encoding="utf-8")


def test_a_row_that_starts_in_a_field_nothing_makes_is_reported(tmp_path):
    hub, game = tmp_path / "hub", tmp_path / "game"
    hub.mkdir()
    game.mkdir()
    p = _write(hub, '[[journey]]\nid = "dali"\nentry = 4100\n')

    def said(**kw):
        errors, warnings = journey.lint_manifest(journey.load_journeys(p), **kw)
        assert errors == []
        return [w for w in warnings if "which this project does not make" in w]

    assert len(said()) == 1 and said()[0].startswith("journey 'dali' starts in field 4100") and "game" not in said()[0]
    assert "and your game does not have" in said(game=game)[0]
    _deployed(game, "FF9CustomMap-x", "BattleScene 4100 A B")                       # a battle is not a room
    assert said(game=game)
    _deployed(game, "FF9CustomMap-y", "FieldScene 4100 11 A DALI 4100")
    assert said(game=game) == [] and said()                                         # deployed: the pick has a room
    for where in ("a.field.toml", "ROOM/a.field.toml"):                             # or its file is in the project
        f = hub / where
        f.parent.mkdir(exist_ok=True)
        f.write_text("[field]\nid = 4100\n", encoding="utf-8")
        assert said() == []
        f.unlink()
    _campaign(hub, "town", 4100, ["SQUARE"])                                        # or a campaign beside it has it
    assert said() == []


def test_a_row_with_a_worse_mistake_is_reported_once(tmp_path):
    for entry in (100, 9005, 4500):                          # the game's own, a world-map number, the hub itself
        errors, warnings = _lint(_write(tmp_path, f'[[journey]]\nid = "a"\nentry = {entry}\n'))
        assert errors and not [w for w in warnings if "does not make" in w], entry


# ---------------------------------------------------------------- the Workspace's Check, on the campaign and the journey
def test_the_apps_check_reads_the_rooms_too(win, tmp_path):
    p = _pair(tmp_path, BY_NAME)
    said = "member GATE: [[gateway]] to = 'WELL'"

    def shown():
        rows = [win.problems.item(i).text() for i in range(win.problems.count())]
        return sum(said in r for r in rows)

    assert win.open_journey(p) and shown() == 0                                    # opening it only checks the structure
    win.on_check()
    assert shown() == 1
    win.problems.clear()
    win.build_deploy._check_journey(str(p))
    assert shown() == 1
    assert win.open_campaign(tmp_path / "village" / "campaign.toml")
    win.problems.clear()
    win.on_check()
    assert shown() == 1
    win.problems.clear()
    win.build_deploy._check_campaign(str(tmp_path / "village" / "campaign.toml"))
    assert shown() == 1
