"""Two campaigns you made are joined by an ordinary door: a [[gateway]] in a room of one that leads to a room of the other.

There were three ways to write it and none worked. The door alone passed lint-journey, and the deploy's own build then
refused it. A [[seam]] row beside it got it built, with the second campaign still reported unreachable. A
[[journey.link]] row passed with the promise of a warp that nothing makes. All pure: hand-made campaigns, no game install."""
from __future__ import annotations

import pytest

from ff9mapkit import build, campaign, deploy, hub, journey, reid
from ff9mapkit.cli import main
from ff9mapkit.deploystack import dictionary_ids_at
from ff9mapkit.scene import cam, guide

from .test_journeystart import JOURNEY_FLAG, ROOM, _campaign, _script, _write

BODY = ROOM.split("\n\n", 1)[1]                        # a camera, a floor and a spawn: a room that builds
DOOR = '\n[[gateway]]\nto = {}\nentrance = {}\nzone = [[-100, -200], [100, -200], [100, -300], [-100, -300]]\n'
ROW = '[[journey]]\nid = "s"\nname = "S"\ncampaigns = ["village", "cave"]\nentry = { campaign = "village", field = "GATE" }\n'
LINK = '[[journey.link]]\nfrom = { campaign = "village", field = "GATE" }\nto = { campaign = "cave", field = "MOUTH" }\n'


def _pair(root, gate="", *, mouth="", row=ROW):
    """A village of GATE (6000) and WELL, and a cave of one room, MOUTH (6100); ``gate`` / ``mouth`` = more of that room."""
    _campaign(root, "village", 6000, ["GATE", "WELL"], extra={"GATE": BODY + gate, "WELL": BODY})
    _campaign(root, "cave", 6100, ["MOUTH"], extra={"MOUTH": BODY + mouth})
    return _write(root, row)


def _lint(path):
    return journey.lint_manifest(journey.load_journeys(path))


def _lint_alone(root, folder):
    return campaign.lint_campaign(campaign.load_campaign(root / folder / "campaign.toml"), root / folder)


def _add(path, text):
    path.write_text(path.read_text(encoding="utf-8") + text, encoding="utf-8", newline="\n")


# ---------------------------------------------------------------- a door is all it takes
def test_a_door_joins_two_campaigns_you_made(tmp_path):
    p = _pair(tmp_path, DOOR.format(6100, 0))
    assert _lint(p) == ([], [])
    m = journey.load_journeys(p)
    assert journey.build_deploy_plan(m).links == []                      # the deploy has nothing to rewire
    said = journey.render_journey_plan(m)
    assert "village: -> cave (door in GATE)" in said and "warp(s) wired" not in said


@pytest.mark.parametrize("way", [
    DOOR.format(6000, 0) + 'later = [{ requires_flag = 8720, to = 6100 }]\n',
    '\n[[choice]]\n[[choice.options]]\ntext = "Go in"\nwarp = 6100\n',
    '\n[[cutscene]]\nthen_warp = 6100\n',
])
def test_so_does_any_other_way_out_that_names_the_field(tmp_path, way):
    assert not [w for w in _lint(_pair(tmp_path, way))[1] if "unreachable" in w]


def _game(tmp_path, monkeypatch):
    """A made-up install. Only the game's blank room and the hub's camera are stood in."""
    monkeypatch.setattr(build, "build_script", lambda *a, **k: _script(b"\x04"))
    monkeypatch.setattr(hub, "extract_camera_into_spec", lambda *a, **k: None)
    (tmp_path / "c.bgx").write_text(cam.format_bgx_camera(guide.make_camera(45.0, 4500.0, fov_x_deg=42.2)), encoding="utf-8")
    game = tmp_path / "game"
    (game / "StreamingAssets").mkdir(parents=True, exist_ok=True)
    (game / "FF9_Launcher.exe").write_bytes(b"")
    (game / "Memoria.ini").write_text('[Mod]\nFolderNames = "MoguriMain"\nPriorities = "MoguriMain"\n', encoding="utf-8")
    return game


def _install(path, tmp_path, monkeypatch, single, *, list_as_it_is=None, **kw):
    """The whole of ``deploy-journey --apply``. ``list_as_it_is`` = the Memoria.ini that an earlier one left."""
    game = _game(tmp_path, monkeypatch)
    if list_as_it_is is not None:
        (game / "Memoria.ini").write_bytes(list_as_it_is)
    report = deploy.deploy_journey(path, game=game, apply=True, single_folder=single, backups_dir=tmp_path / "b",
                                   reverts_dir=tmp_path / "r", verbose=True, **kw)
    return report["rc"], {d.name: set(dictionary_ids_at(d)) for d in game.glob("FF9CustomMap-*") if d.is_dir()}


@pytest.mark.parametrize("single, folders", [
    (None, {"FF9CustomMap-village": {6000, 6001}, "FF9CustomMap-cave": {6100}, "FF9CustomMap-h": {4500}}),
    ("", {"FF9CustomMap-h": {4500, 6000, 6001, 6100}}),
])
def test_the_deploy_installs_what_the_lint_passed(tmp_path, monkeypatch, capsys, single, folders):
    """...with a flag of the journey's own in the door: installing one folder per campaign checked each of them again
    without the journey, and stopped half way at a name that only the journey has."""
    door = DOOR.format(6100, 0) + 'requires_flag = "met_vivi"\n'
    p = _pair(tmp_path, door, mouth=DOOR.format(4500, 0), row=ROW + "\n" + JOURNEY_FLAG)
    assert _lint(p)[0] == []
    assert _install(p, tmp_path, monkeypatch, single) == (0, folders)
    said = capsys.readouterr().out
    assert "nothing to rewire" in said and "New Game now lands" not in said


@pytest.mark.parametrize("dest", [6200, 4501])
def test_a_door_to_a_room_nobody_has_is_refused_by_the_lint_and_the_build(tmp_path, dest):
    p = _pair(tmp_path, DOOR.format(dest, 0))
    said = f"[[gateway]] to {dest} -- no member of this campaign has that id"
    assert [said in e and "nothing else in journeys.toml has it" in e for e in _lint(p)[0]] == [True]
    step = journey.build_deploy_plan(journey.load_journeys(p)).campaign_steps[0]
    with pytest.raises(campaign.CampaignError, match="no member of this campaign has that id"):
        campaign.build_campaign(step.campaign_path, out=tmp_path / "dist", joined=step.joined)


@pytest.mark.parametrize("dest, row", [(4500, ""), (4100, '\n[[journey]]\nid = "b"\nentry = 4100\n'), (4200, "exits = [4200]\n")])
def test_a_door_may_lead_to_whatever_else_the_file_names(tmp_path, dest, row):
    """The hub, the room of another row, a way out the journey declares."""
    errors, _w = _lint(_pair(tmp_path, DOOR.format(6100, 0) + DOOR.format(dest, 0), row=ROW + row))
    assert errors == []


# ---------------------------------------------------------------- the other two ways to write it
def test_a_seam_beside_the_door_is_not_needed_and_does_no_harm(tmp_path):
    p = _pair(tmp_path, DOOR.format(6100, 0))
    _add(tmp_path / "village" / "campaign.toml", '\n[[seam]]\nfrom = "GATE"\nto_real = 6100\nkind = "portal"\n')
    assert _lint(p) == ([], []) and _lint_alone(tmp_path, "village") == ([], [])


def test_a_seam_alone_says_the_room_leads_there(tmp_path):
    """For a room whose script the kit does not read."""
    p = _pair(tmp_path)
    assert any("unreachable" in w for w in _lint(p)[1])
    _add(tmp_path / "village" / "campaign.toml", '\n[[seam]]\nfrom = "GATE"\nto_real = 6100\nkind = "scripted"\n')
    assert _lint(p) == ([], [])


def test_a_link_row_says_that_it_does_nothing_and_what_does(tmp_path):
    p = _pair(tmp_path, row=ROW + LINK)
    errors, warnings = _lint(p)
    assert errors == [] and not any("inject" in w for w in warnings)
    link, unreachable = warnings
    assert "does nothing" in link and "[[gateway]] with to = 6100 (MOUTH)" in link
    assert "['cave'] unreachable from the entry campaign 'village'" in unreachable
    assert "[[gateway]] to = 6100 is MOUTH" in unreachable
    assert "nothing leads from one campaign to another yet" in journey.render_journey_plan(journey.load_journeys(p))


def test_a_link_row_beside_a_door_can_go(tmp_path):
    link, = _lint(_pair(tmp_path, DOOR.format(6100, 0), row=ROW + LINK))[1]
    assert "has a door to 'cave' already, so the row can go" in link


# ---------------------------------------------------------------- one campaign on its own
def test_a_campaign_checked_on_its_own_knows_its_journey(tmp_path):
    """lint-campaign, build-all, deploy-campaign (the manual steps of a journey deploy) and reid-campaign."""
    door = DOOR.format(6100, 0) + 'requires_flag = "met_vivi"\n'
    meets = '\n[[on_entry]]\nset_flags = [{ flag = "met_vivi", value = 1 }]\n'
    _pair(tmp_path, door, mouth=meets, row=ROW + "\n" + JOURNEY_FLAG)
    assert _lint_alone(tmp_path, "village") == ([], [])
    assert main(["lint-campaign", str(tmp_path / "village" / "campaign.toml")]) == 0


def test_a_journeys_file_that_is_not_about_the_campaign_changes_nothing(tmp_path):
    p = _pair(tmp_path, DOOR.format(6200, 0), row='[[journey]]\nid = "b"\nentry = 6200\n')
    assert ["6200" in e for e in _lint_alone(tmp_path, "village")[0]] == [True]
    p.write_text("not toml", encoding="utf-8")
    assert ["6200" in e for e in _lint_alone(tmp_path, "village")[0]] == [True]


def test_a_neighbour_that_no_journey_joins_is_a_warning(tmp_path):
    """The door works once both are installed, so it cannot be a mistake for certain."""
    _pair(tmp_path, DOOR.format(6100, 0)).unlink()
    errors, warnings = _lint_alone(tmp_path, "village")
    assert errors == [] and ["6100 leads to MOUTH of campaign 'cave'" in w and "deploy-journey" in w for w in warnings] == [True]


def test_moving_a_campaigns_ids_names_the_doors_that_others_have_into_it(tmp_path):
    _pair(tmp_path, DOOR.format(6100, 0) + DOOR.format(6001, 0))
    _add(tmp_path / "village" / "campaign.toml", '\n[[seam]]\nfrom = "WELL"\nto_real = 6100\nkind = "scripted"\n')
    first = reid.plan_reid(tmp_path / "cave" / "campaign.toml", id_base=6500).followups[0]
    assert "village/GATE (6100 -> 6500), village/campaign.toml [[seam]] from WELL (6100 -> 6500)." in first
    assert not any("others hold" in f for f in reid.plan_reid(tmp_path / "village" / "campaign.toml", id_base=6700).followups)


# ---------------------------------------------------------------- arriving from the other campaign
def test_a_way_in_from_the_other_campaign_is_one_of_the_rooms_ways_in(tmp_path):
    """Its entrance was called a typo, or a door outside this campaign."""
    arrivals = "".join(f'\n[[player.arrival]]\nentrance = {n}\npos = [0, -{200 + n}]\n' for n in (3, 4))
    p = _pair(tmp_path, DOOR.format(6100, 3), mouth=arrivals)
    (warning,), errors = _lint(p)[1], _lint(p)[0]
    assert errors == [] and "entrance 4 is not routed here" in warning and "inbound: [3]" in warning


def test_the_start_of_a_campaign_no_journey_starts_in_is_not_a_second_door(tmp_path):
    """The cave can start in MOUTH by itself. In the journey the only way in is the village's door, by the same entrance."""
    assert _lint(_pair(tmp_path, DOOR.format(6100, 0)))[1] == []
    back = _lint(_pair(tmp_path, DOOR.format(6100, 0), mouth=DOOR.format(6000, 0)))[1]
    assert ["GATE: 2 doors (<campaign entry>/cave/MOUTH) all arrive with entrance 0" in w for w in back] == [True]


# ---------------------------------------------------------------- a door out into the game
def test_a_door_into_the_games_own_field_is_reported_once_for_the_journey(tmp_path):
    """No seam says it for a room you made, so the journey's check never did."""
    p = _pair(tmp_path, DOOR.format(6100, 0) + DOOR.format(1001, 0))
    said = [w for w in _lint(p)[1] if "1001" in w]
    assert len(said) == 1 and "door" in said[0] and "exits" in said[0]
    assert _lint(_pair(tmp_path, DOOR.format(6100, 0) + DOOR.format(1001, 0), row=ROW + "exits = [1001]\n")) == ([], [])


# ---------------------------------------------------------------- a door kept in the scene file
def test_a_door_that_the_scene_file_keeps_counts_like_any_other(tmp_path):
    p = _pair(tmp_path, '\n[[gateway]]\nname = "cave"\n')
    scene = tmp_path / "village" / "GATE" / "GATE.scene.toml"
    scene.write_text('[[gateway]]\nname = "cave"\nto = 6100\nentrance = 0\n'
                     'zone = [[-100, -200], [100, -200], [100, -300], [-100, -300]]\n', encoding="utf-8")
    assert _lint(p) == ([], [])
    scene.write_text("not toml", encoding="utf-8")
    (error,), _w = _lint(p)
    assert "member GATE: scene.toml unreadable" in error
