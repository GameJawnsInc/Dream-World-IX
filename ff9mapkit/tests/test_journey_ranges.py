"""Every campaign of a journeys.toml gets story flags of its own (journey._flag_windows) and files its dialogue under the
ids of its rooms (campaign._own_text_blocks), and the lint names the numbers two campaigns share all the same.

Both kinds of numbers used to start again at the same one for every journey. All of them are installed at once, so in a
hub with two stories the rooms of one showed the other's dialogue. All pure: hand-written campaigns, no game install."""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from ff9mapkit import build, campaign, cli, deploy, home, journey, stamp
from ff9mapkit.config import LANGS
from ff9mapkit.flags import FIRST_SAFE_FLAG, KIT_STANDING_FLOOR

from .test_journey_doors import BODY, _install
from .test_journeystart import _campaign, _script, _write

F = FIRST_SAFE_FLAG


def _laid_out(*journeys, own=(), stories=False, **rooms):
    """``{campaign: first flag}`` for journeys written as ``"a b"``, and rooms per campaign. ``own`` = the ``flag_base``
    that a campaign.toml names; ``stories`` = the rows have no ``entry``."""
    js = [NS(campaigns=j.split(), card=stories or None, number=i + 1, held=None) for i, j in enumerate(journeys)]
    plans = {f: (journey.Numbers(n, 64, dict(own).get(f, F)), None) for f, n in rooms.items()}
    flags = journey._flag_windows(js, plans)
    for f, (lo, hi, _k) in flags.items():
        assert hi - lo + 1 == rooms[f] * 64
    return {f: lo for f, (lo, _hi, _k) in flags.items()}


def _apart(a, b):
    return a[1] < b[0] or b[1] < a[0]


# ---------------------------------------------------------------- the layout
def test_one_journey_is_laid_out_as_it_always_was():
    """Its saves hold these numbers."""
    assert _laid_out("a b c", a=3, b=1, c=2) == {"a": F, "b": F + 192, "c": F + 256}


def test_a_second_journey_gets_numbers_of_its_own():
    assert _laid_out("a b", "c d", a=3, b=1, c=2, d=2) == {"a": F, "b": F + 192, "c": F + 1024, "d": F + 1152}


def test_a_story_can_gain_rooms_without_moving_the_next_ones_numbers():
    """A save holds the numbers, and a build that moves them is refused (stamp.py)."""
    assert {_laid_out("a", "b", a=n, b=5)["b"] for n in range(1, 17)} == {F + 1024}
    assert _laid_out("a", "b", a=17, b=5)["b"] == F + 2048


def test_the_steps_get_smaller_before_two_journeys_share():
    got = _laid_out(*"abcdef", **dict.fromkeys("abcdef", 14))
    assert [got[f] - F for f in "abcdef"] == [0, 1024, 2048, 3072, 4096, 4096 + 14 * 64]


def test_a_journey_that_no_longer_fits_starts_at_the_bottom_again():
    got = _laid_out("a", "b", "c", a=50, b=60, c=2)
    assert got["b"] == F
    assert got["c"] == F + 4096                                      # and what is still free goes to the next


def test_a_campaign_in_two_journeys_has_one_window_and_keeps_clear_of_both():
    got = _laid_out("a s", "s b", a=50, s=20, b=40)
    a, s, b = ((got[f], got[f] + n * 64 - 1) for f, n in (("a", 50), ("s", 20), ("b", 40)))
    assert _apart(a, s) and _apart(s, b) and not _apart(a, b)        # b has no numbers left, and never plays with a


def test_a_campaign_of_a_story_keeps_the_numbers_that_its_own_file_names():
    """Its rooms name flags around them, and a save that it made alone holds them."""
    rooms = dict(a=3, b=2, c=1)
    got = _laid_out("a", "b", "c", own={"a": F + 1700}, stories=True, **rooms)
    assert [got[f] - F for f in "abc"] == [1700, 0, 1024]                 # the next one is laid out as if it were not there
    assert _laid_out("b", "a", "c", own={"a": F + 1700}, stories=True, **rooms) == {"b": F, "a": F + 1700, "c": F + 1024}


@pytest.mark.parametrize("base, why", [(F + 64, "the first campaign has them"), (F - 8, "the game's own"),
                                       (KIT_STANDING_FLOOR - 100, "the hub's memory"), (F, "what every file says")])
def test_numbers_that_are_not_free_are_not_kept(base, why):
    assert _laid_out("a", "b", own={"b": base}, stories=True, a=3, b=2)["b"] == F + 1024, why


def test_what_is_laid_out_goes_round_the_numbers_that_a_campaign_kept():
    got = _laid_out("a", "b", "c d", own={"a": F + 100}, stories=True, a=20, b=2, c=1, d=1)
    assert [got[f] - F for f in "abcd"] == [100, 2048, 3072, 3072 + 64]


def test_a_row_with_an_entry_is_laid_out_as_it_always_was():
    """Whatever flag_base its campaigns name: saves of a journey that is installed hold these numbers."""
    assert _laid_out("a b", own={"b": F + 1700}, a=3, b=1) == {"a": F, "b": F + 192}


# ---------------------------------------------------------------- what is installed
STORY = '[[journey]]\nid = "{0}"\ncampaigns = ["{0}_one", "{0}_two"]\nentry = {{ campaign = "{0}_one", field = "{1}" }}\n\n'


FOUR = ("alpha_one", "alpha_two", "beta_one", "beta_two")


def _two_stories(root, **extra):
    for i, f in enumerate(FOUR):
        rooms = [f"{f}_{r}".upper() for r in "ab"]
        _campaign(root, f, 6000 + 100 * i, rooms, extra=extra.get(f))
    return journey.load_journeys(_write(root, STORY.format("alpha", "ALPHA_ONE_A") + STORY.format("beta", "BETA_ONE_A")))


def _blocks_at(folder) -> dict:
    """{room id: dialogue block}, as the game reads them when it starts."""
    rows = [ln.split() for ln in (folder / "DictionaryPatch.txt").read_text(encoding="utf-8").splitlines()]
    listed = {int(r[1]) for r in rows if r and r[0] == "MessageFile"}
    got = {int(r[1]): int(r[5]) for r in rows if r and r[0] == "FieldScene"}
    assert all(b in listed for b in got.values() if not build.is_real_text_block(b))        # or the game skips the room
    return got


def test_no_two_stories_are_installed_on_one_dialogue_block(tmp_path, monkeypatch):
    """All four campaigns copy rooms of one real place, the Ice Cavern, and the kit files the lines of a copy under that
    place's block. Under the ids of the rooms they meet no other mod of the game either."""
    monkeypatch.setattr(build, "build_script", lambda *a, **k: _script(b"\x04"))
    m = _two_stories(tmp_path, **{f: dict.fromkeys((f"{f}_a".upper(), f"{f}_b".upper()), BODY) for f in FOUR})
    for p in tmp_path.glob("*_*/*/*.field.toml"):
        p.write_text(p.read_text(encoding="utf-8").replace("area = 11\n", "area = 11\ntext_block = 8\n", 1), encoding="utf-8")
    steps = journey.build_deploy_plan(m).campaign_steps
    flags = [s.flag_base + i for s in steps for i in range(s.members * 64)]
    assert len(set(flags)) == len(flags)
    assert _install(m.path, tmp_path, monkeypatch, "")[0] == 0                               # one folder for everything
    folder, = (d for d in (tmp_path / "game").glob("FF9CustomMap-*") if d.is_dir())
    assert _blocks_at(folder) == {4500: 4500, **{6000 + 100 * i + k: 6000 + 100 * i for i in range(4) for k in (0, 1)}}


def test_the_manual_steps_give_the_same_numbers(tmp_path, monkeypatch):
    m = _two_stories(tmp_path)
    book = journey.render_deploy_playbook(m)
    for s in journey.build_deploy_plan(m).campaign_steps:
        assert f"--flag-base {s.flag_base} --own-text-blocks" in book
    line = next(x for x in book.splitlines() if x.startswith("ff9mapkit deploy-campaign") and "beta_one" in x)
    args = cli.build_parser().parse_args(line.partition("#")[0].split()[1:])
    seen = {}

    def build(*a, **k):
        seen.update(k)
        raise campaign.CampaignError("stop here")
    monkeypatch.setattr(campaign, "build_campaign", build)
    monkeypatch.setattr(deploy, "_game_or_none", lambda: None)
    with pytest.raises(deploy.DeployError, match="nothing was installed: stop here"):
        deploy.deploy_campaign(tmp_path / "beta_one" / "campaign.toml", game=tmp_path / "game", apply=True,
                               flag_base=args.flag_base, own_text_blocks=args.own_text_blocks, no_warp=True,
                               backups_dir=tmp_path / "b", reverts_dir=tmp_path / "r", verbose=False)
    assert (seen["flag_base"], seen["own_text_blocks"]) == (F + 1024, True)


@pytest.mark.parametrize("single", [None, ""])
def test_a_story_deployed_with_the_old_numbers_stops_once(tmp_path, monkeypatch, capsys, single):
    """Saves of the second story hold the numbers it shared with the first. The deploy says so before it installs
    anything, in the words the Build tab looks for, and goes on once it is told to."""
    monkeypatch.setattr(build, "build_script", lambda *a, **k: _script(b"\x04"))
    m = _two_stories(tmp_path, **{f: dict.fromkeys((f"{f}_a".upper(), f"{f}_b".upper()), BODY) for f in FOUR})
    alpha, _, beta, _ = journey.build_deploy_plan(m).campaign_steps
    campaign.build_campaign(beta.campaign_path, flag_base=alpha.flag_base, own_text_blocks=True)
    assert _install(m.path, tmp_path, monkeypatch, single) == (2, {})
    said = capsys.readouterr().err
    assert stamp.MOVES in said and "no game files touched" in said and "--reflow-flags" in said
    rc, got = _install(m.path, tmp_path, monkeypatch, single, allow_reflow=True)
    assert rc == 0 and len(set().union(*got.values())) == 9                                # 8 rooms and the hub
    (tmp_path / "b").rename(tmp_path / "first backups")                                     # they are named by the second
    assert _install(m.path, tmp_path, monkeypatch, single)[0] == 0


def _dist(root, name, files):
    for rel, text in files.items():
        p = root / name / "dist" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return root / name / "dist"


@pytest.mark.parametrize("rel", [
    "FF9_Data/embeddedasset/text/us/field/20000.mes",
    "StreamingAssets/assets/resources/commonasset/eventengine/eventbinary/field/us/EVT_ROOM.eb.bytes",
    "StreamingAssets/assets/resources/FieldMaps/FBG_N11_ROOM/FBG_N11_ROOM.bgx",
    "StreamingAssets/assets/resources/commonasset/mapconfigdata/EVT_ROOM.bytes",
])
def test_the_merge_refuses_to_put_one_rooms_file_over_anothers(tmp_path, rel):
    """The install reported success with 4 of 8 rooms showing the other story's dialogue: nothing compared the files."""
    a, b = _dist(tmp_path, "alpha", {rel: "alpha's"}), _dist(tmp_path, "beta", {rel: "beta's"})
    with pytest.raises(journey.JourneyError, match="alpha and beta both ship"):
        journey.merge_dists([a, b], out=tmp_path / "out", folder_name="M")
    b = _dist(tmp_path, "gamma", {rel.replace("ROOM", "Room").replace("field/us", "field/US"): "gamma's"})
    with pytest.raises(journey.JourneyError, match="alpha and gamma both ship"):                 # one file on Windows
        journey.merge_dists([a, b], out=tmp_path / "out", folder_name="M")
    b = _dist(tmp_path, "beta", {rel: "alpha's"})
    assert journey.merge_dists([a, b], out=tmp_path / "out", folder_name="M")["replaced"] == []


def test_the_merge_says_which_other_files_only_one_campaign_kept(tmp_path):
    table = "FF9_Data/embeddedasset/text/us/keyitem/imp_name.mes"
    a = _dist(tmp_path, "alpha", {table: "rope", "StreamingAssets/Data/same.csv": "x", ".ff9build.json": "1"})
    b = _dist(tmp_path, "beta", {table: "bell", "StreamingAssets/Data/same.csv": "x", ".ff9build.json": "2"})
    got = journey.merge_dists([b, a], out=tmp_path / "out", folder_name="M", entry_dist=b)
    assert got["replaced"] == [(table, "alpha", "beta")]             # the entry campaign is copied last
    assert (tmp_path / "out" / table).read_text(encoding="utf-8") == "bell"


FORK = ('[camera]\npitch = 45\n\n[walkmesh]\nquad = [[-1000, -100], [1000, -100], [1000, -1000], [-1000, -1000]]\n\n'
        '[player]\nspawn = [0, -300]\n\n[verbatim_eb]\nbin = "d.bin"\ndonor = 300\ntext = "d.json"\n')


def test_a_rebuild_does_not_keep_the_last_builds_files_of_a_renamed_room(tmp_path):
    """The game finds a room's files by name, registered or not. A room renamed because another campaign had its name
    went on hiding the other's, and so did the dialogue under a number that no room has any more."""
    cdir = _campaign(tmp_path, "village", 6000, ["ROOM1", "BIG_ROOM1"], extra=dict.fromkeys(["ROOM1", "BIG_ROOM1"], FORK))
    for room in ("ROOM1", "BIG_ROOM1"):
        (cdir / room / "d.bin").write_bytes(_script(b"\x04"))
        (cdir / room / "d.json").write_text('{"us": "[STRT=10,1]Hello[ENDN]"}', encoding="utf-8")
        toml = cdir / room / f"{room}.field.toml"
        toml.write_text(toml.read_text(encoding="utf-8").replace("area = 11\n", "area = 11\ntext_block = 300\n", 1),
                        encoding="utf-8")

    def built(**kw):
        campaign.build_campaign(cdir / "campaign.toml", **kw)
        files = [p.relative_to(cdir / "dist").as_posix() for p in (cdir / "dist").rglob("*") if p.is_file()]
        return {f for f in files if journey._ROOM_FILES.search("/" + f.lower())}
    first = built()
    assert {f"FF9_Data/embeddedasset/text/{lang}/field/300.mes" for lang in LANGS} <= first
    toml = cdir / "ROOM1" / "ROOM1.field.toml"
    toml.write_text(toml.read_text(encoding="utf-8").replace('"ROOM1"', '"VILLAGE_ROOM1"'), encoding="utf-8")
    again = built(own_text_blocks=True)
    assert again == {f.replace("EVT_ROOM1", "EVT_VILLAGE_ROOM1").replace("N11_ROOM1", "N11_VILLAGE_ROOM1")
                     .replace("/field/300", "/field/6000") for f in first}


def test_a_block_clash_is_not_blamed_on_a_folder_that_is_not_there():
    """It opened with "remove the superseded folder(s) from FolderNames --", and then named none."""
    said = journey.render_collision_report(
        journey.JourneyCollisions(shared_blocks=((20000, ("FF9CustomMap-a", "FF9CustomMap-b")),)))
    assert "20000: FF9CustomMap-a, FF9CustomMap-b" in said and "delete the dist folder" in said
    assert "superseded" not in said


# ---------------------------------------------------------------- the lint
def _lint(root, a, b, *, together=True, flags=(), top="", rooms=2):
    """Two campaigns with these rows in their first rooms, in one journey or in two."""
    for folder, base, extra in (("village", 6000, a), ("cave", 6100, b)):
        names = [f"{folder}{i}".upper() for i in range(1, rooms + 1)]
        _campaign(root, folder, base, names, extra={names[0]: extra}, flags=flags if folder == "cave" else ())
    if together:
        body = '[[journey]]\nid = "j"\ncampaigns = ["village", "cave"]\nentry = { campaign = "village", field = "VILLAGE1" }\n\n'
    else:
        body = "".join(f'[[journey]]\nid = "{f[0]}"\ncampaigns = ["{f}"]\nentry = {{ campaign = "{f}", field = "{f.upper()}1" }}\n\n'
                       for f in ("village", "cave"))
    return journey.lint_manifest(journey.load_journeys(_write(root, body + top)))


CHEST = '[[chest]]\npos = [0, 0]\nitem = "Potion"\nflag = {}\n'
CUTSCENE = '[cutscene]\nsteps = [{ do = "wait", frames = 1 }]\n'


def test_two_chests_on_one_flag_are_reported_across_campaigns(tmp_path):
    """The Workspace gives the first chest of the first room of EVERY campaign the number 8775."""
    errors, warnings = _lint(tmp_path, CHEST.format(8775), CHEST.format(8775))
    said, = (w for w in warnings if "8775" in w)
    assert errors == [] and "VILLAGE1's [[chest]] (campaign 'village')" in said and "CAVE1's [[chest]]" in said
    assert f"for example {home.floor(home.ROOM_FOR_STORIES) - 1}" in said and "[[flag]] of journeys.toml" in said


def test_a_number_on_another_campaigns_automatic_flag_is_an_error(tmp_path):
    """Nobody chose the automatic one, so it can't be meant."""
    errors, _w = _lint(tmp_path, CUTSCENE, CHEST.format(F))
    said, = errors
    assert "the automatic flag of VILLAGE1's [[cutscene]] #0" in said and "Give CAVE1's [[chest]]" in said


def test_between_journeys_it_is_one_warning_and_says_when_it_matters(tmp_path):
    two = CHEST.format(8775) + CHEST.format(8774)
    errors, warnings = _lint(tmp_path, two, two, together=False)
    said, = (w for w in warnings if "877" in w)
    assert errors == [] and "journeys 'v' and 'c'" in said and "1 more" in said and "only if one save can play both" in said


def test_a_flag_named_in_the_file_is_shared_on_purpose(tmp_path):
    named = '[[flag]]\nname = "gate_open"\nindex = 14000\n'
    errors, warnings = _lint(tmp_path, CHEST.format(14000), CHEST.format(14000), top=named)
    assert errors == [] and not any("14000" in x for x in warnings)


def test_a_shared_flag_among_its_own_campaigns_moved_numbers_is_caught_where_the_build_would_stop(tmp_path):
    """The journey moves the campaign's rooms up, onto a number that was free while the campaign stood alone."""
    index = F + 5 * 64                                               # the cave has 4 rooms: just above them, alone
    errors, _w = _lint(tmp_path, "", "", flags=[{"name": "met_elder", "index": index}], rooms=4)
    said, = errors
    lo = F + 4 * 64
    assert f"the shared flag 'met_elder' is number {index}" in said and f"{lo}-{lo + 4 * 64 - 1}" in said
    assert campaign.lint_campaign(campaign.load_campaign(tmp_path / "cave" / "campaign.toml"), tmp_path / "cave")[0] == []
    with pytest.raises(campaign.CampaignError, match="falls inside the per-member auto-flag blocks"):
        campaign.build_campaign(tmp_path / "cave" / "campaign.toml", out=tmp_path / "o", flag_base=lo)


def test_journeys_that_share_numbers_are_named(tmp_path):
    for folder, base in (("village", 6000), ("cave", 6200)):
        _campaign(tmp_path, folder, base, [f"{folder}{i}".upper() for i in range(60)])
    rows = "".join(f'[[journey]]\nid = "{f}"\ncampaigns = ["{f}"]\nentry = {{ campaign = "{f}", field = "{f.upper()}0" }}\n\n'
                   for f in ("village", "cave"))
    errors, warnings = journey.lint_manifest(journey.load_journeys(_write(tmp_path, rows)), deep=False)
    said, = (w for w in warnings if "story-flag numbers" in w)
    assert errors == [] and "journeys 'village', 'cave' share" in said


def test_a_journey_flag_may_lie_between_the_windows(tmp_path):
    for index, bad in ((F + 200, False), (F + 1030, True)):
        top = f'[[flag]]\nname = "x"\nindex = {index}\n'
        errors, _w = _lint(tmp_path, "", "", together=False, top=top)
        assert bool(errors) is bad, errors
    assert "('cave': 9736-9863)" in errors[0]
    assert journey.shared_flag_reservation(journey.load_journeys(tmp_path / "journeys.toml")) == (F + 1024 + 128, set())
