"""A new hub is a room from the start, and is written without a look at the game: whose picture it borrows, the camera and
the floor that a deploy gets for it, and the places where its two people can stand (hubroom.py, scene/standing.py).

All pure: made-up floors under a made-up camera, and a stand-in for the kit's store of what came out of the game."""
from __future__ import annotations

import sys
import tomllib
from pathlib import Path

import pytest

from ff9mapkit import build, campaign, catalog, cli, crowding, deploy, deployfield, extract, hub, hubroom, journey
from ff9mapkit.cli import main
from ff9mapkit.scene import bgi, cam, guide
from ff9mapkit.scene.paint import HUMAN_HEIGHT
from ff9mapkit.scene.standing import Room

from ._playthrough import stand_in
from .test_journey_doors import _install, _pair

CAMERA = guide.make_camera(45.0, 4500.0, fov_x_deg=42.2)
GRGR, MOGNET = "GRGR_MAP420_GR_CEN_0", "MGNT_MAP810_MN_MOG_0"


@pytest.fixture(autouse=True)
def standin(monkeypatch):
    stand_in(monkeypatch)


def _floor(*rects) -> bgi.BgiWalkmesh:
    """A floor of rectangles ``(x0, z0, x1, z1[, y])``. Each stands by itself: one cannot walk from one to the next."""
    verts, faces, ids = [], [], []
    for n, (x0, z0, x1, z1, *y) in enumerate(rects):
        k, y = len(verts), y[0] if y else 0
        verts += [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]
        faces += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
        ids += [n, n]
    return bgi.build(verts, faces, floor_ids=ids)


WIDE, EAST = (-1000, -600, 1000, 600), (400, -300, 1400, 500)


@pytest.fixture
def store(tmp_path, monkeypatch):
    """The kit's store with one room of the game in it. ``got`` = what was asked for, ``start`` = where that room lets the
    player in; set ``broken`` for a computer without the game, and ``cached`` for a room that was read before."""
    class Store:
        got, start, broken, cached, floor, camera = [], [900, 100], False, False, _floor(EAST), CAMERA

        def cache_field(self, fid, *, game=None, force=False):
            self.got.append((fid, force))
            if self.broken:
                raise RuntimeError("extraction needs UnityPy")
            out = tmp_path / "store"
            out.mkdir(exist_ok=True)
            (out / "camera.bgx").write_text(cam.format_bgx_camera(self.camera), encoding="utf-8")
            if self.floor is not None:
                (out / "walkmesh.bgi").write_bytes(self.floor.to_bytes())
            got = {"dir": out, "camera": out / "camera.bgx", "cached": self.cached,
                   "walkmesh": out / "walkmesh.bgi" if self.floor is not None else None}
            return got if self.cached else {**got, "meta": {"player_start": self.start}}

        def extract_field(self, field, out_dir, *, game=None):
            self.got.append(("way in", field))
            if self.broken:
                raise RuntimeError("extraction needs UnityPy")
            return {"player_start": self.start}
    s = Store()
    s.got = []
    monkeypatch.setattr(extract, "cache_field", s.cache_field)
    monkeypatch.setattr(extract, "extract_field", s.extract_field)
    return s


def _hub(root, **kw) -> Path:
    """A new hub in ``root`` with one journey in its menu; returns its room's file."""
    root.mkdir(exist_ok=True)
    rows = [{"id": "x", "name": "X", "entry": 30800}]
    return journey.load_journeys(journey.new_hub(**{"hub_name": "Home", "journeys": rows, **kw}).write(root)).hub_room


def _lint(root) -> tuple:
    """What `lint-journey` says about the file, but for the room that the journey starts in: nobody made it."""
    errors, warnings = journey.lint_manifest(journey.load_journeys(root / "journeys.toml"), rooms=True)
    return errors, [w for w in warnings if "field 30800, which this project does not make" not in w]


def _places(room) -> tuple:
    raw = tomllib.loads(room.read_text(encoding="utf-8"))
    return raw["player"]["spawn"], raw["npc"][0]["pos"]


def _change(room, *pairs) -> str:
    text = room.read_text(encoding="utf-8")
    for old, new in pairs:
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    room.write_text(text, encoding="utf-8", newline="\n")
    return text


# ---------------------------------------------------------------- whose picture it is
@pytest.mark.parametrize("name, found", [(GRGR, (21, 950)), (MOGNET, (56, 3100)), (GRGR.lower(), (21, 950)),
                                         ("ICCV_MAP085_IC_ENT_0", (5, 300)), ("MY_OWN_PICTURE", None), ("", None)])
def test_whose_picture_this_is(name, found):
    assert catalog.picture(name) == found


@pytest.mark.parametrize("typed", [GRGR, GRGR.lower(), f" FBG_N21_{GRGR} "])
def test_a_hub_may_stand_in_front_of_a_picture_of_the_game(typed):
    assert hub.backdrop(typed) == (GRGR, 21, 950)


@pytest.mark.parametrize("typed, says", [
    ("GRGR_MAP420_GR_CEN", f"the game has no picture 'GRGR_MAP420_GR_CEN'. Did you mean {GRGR}?"),
    ("GRGR_MPA420_GR_CEN_0", f"Did you mean {GRGR}"),
    ("qqqq", "the game has no picture 'QQQQ'. `ff9mapkit list-fields` lists them"),
    ("ICCV_MAP085_IC_ENT_0", "is a picture of area 5, and a room can't borrow one of an area below 10")])
def test_a_picture_that_a_hub_can_not_have(typed, says):
    with pytest.raises(hub.HubError) as e:
        hub.backdrop(typed)
    assert says in str(e.value)
    with pytest.raises(hub.HubError):
        journey.new_hub(borrow_bg=typed)


def test_no_picture_is_suggested_that_a_room_can_not_borrow():
    assert "ICCV_MAP085_IC_ENT_0" not in catalog.pictures_like("ICCV_MAP085_IC_ENT")
    assert GRGR in catalog.pictures_like("grgr_map420") and len(catalog.pictures_like("map")) == 3


@pytest.mark.parametrize("given, notes", [({}, (3100, True)), ({"borrow_bg": "MY_OWN_PICTURE", "borrow_field": 950}, (950, True)),
                                          ({"borrow_bg": "MY_OWN_PICTURE"}, (None, False)), ({"player_spawn": [404, 127]}, (3100, False))])
def test_the_room_names_the_real_one_and_says_who_will_be_moved(given, notes):
    """The real room that its author named counts, before the one that the picture is known to be of."""
    spec = hub.HubSpec(**{"name": "Home", "id": 4600, "area": 56, "borrow_bg": MOGNET, "camera": "camera.bgx", **given})
    text = hub.render_hub_field_toml(spec, room=True)
    assert (tomllib.loads(text)["field"].get("borrow_field"), "A new hub does not know the floor" in text) == notes


def _problems(tmp_path, field) -> list:
    """What the check says about a room that borrows a picture; its camera is there."""
    (tmp_path / "c.bgx").write_text(cam.format_bgx_camera(CAMERA), encoding="utf-8")
    p = tmp_path / "r.field.toml"
    p.write_text(f'[field]\nid = 4500\nname = "R"\n{field}\n\n[camera]\nborrow = "c.bgx"\n\n[player]\nspawn = [0, 0]\n',
                 encoding="utf-8")
    return build.validate(build.FieldProject.load(p))


def test_a_picture_and_its_area_belong_together(tmp_path):
    """The game looks a picture up by both. With the wrong area it finds nothing and the screen stays black."""
    assert _problems(tmp_path, f'borrow_bg = "{GRGR}"\narea = 21') == []
    said, = _problems(tmp_path, f'borrow_bg = "{GRGR}"\narea = 11')
    assert said == (f"[field] area = 11, but {GRGR} is a picture of area 21: the game would look for it in the wrong place, "
                    f"and the screen stays black. Set area = 21.")
    assert _problems(tmp_path, 'borrow_bg = "MY_OWN_PICTURE"\narea = 11') == []            # another mod's: nobody knows it


def test_a_picture_of_an_area_below_ten_has_to_be_imported(tmp_path):
    said, = _problems(tmp_path, 'borrow_bg = "ICCV_MAP085_IC_ENT_0"\narea = 11')
    assert "is a picture of area 5" in said and "`ff9mapkit import 300 --native`" in said


@pytest.mark.parametrize("area", ["", "area = 5", "area = 100"])
def test_an_area_that_is_wrong_by_itself_is_reported_once(tmp_path, area):
    assert not [p for p in _problems(tmp_path, f'borrow_bg = "{GRGR}"\n{area}') if "is a picture of" in p]


# ---------------------------------------------------------------- a new hub
def test_a_new_hub_is_two_files(tmp_path):
    path = journey.new_hub(hub_name="My Home!", hub_id=4501, borrow_bg=GRGR.lower()).write(tmp_path)
    room = tmp_path / "My_Home" / "my_home.field.toml"
    assert tomllib.loads(path.read_text(encoding="utf-8")) == {"hub": {"room": "My_Home/my_home.field.toml"}}
    raw = tomllib.loads(room.read_text(encoding="utf-8"))
    assert raw["field"] == {"id": 4501, "name": "My_Home", "borrow_bg": GRGR, "area": 21, "borrow_field": 950,
                            "hide_area_title": True}
    assert raw["camera"]["borrow"] == "camera.bgx" and _places(room) == ([0, 0], [300, 0])
    assert raw["npc"][0]["model"] == hub.STILTZKIN_MODEL and raw["journey_menu"] == {"npc": raw["npc"][0]["name"]}
    assert "\n# original_game = true " in room.read_text(encoding="utf-8")


def test_a_new_hub_never_writes_over_a_file(tmp_path):
    (tmp_path / "Home").mkdir()
    new = journey.new_hub(hub_name="Home")
    assert new.taken(tmp_path) is None
    for name in ("Home/campaign.toml", "Home/home.field.toml", "journeys.toml"):
        (tmp_path / name).write_text("mine", encoding="utf-8")
        assert Path(new.taken(tmp_path)) == tmp_path / name
        with pytest.raises(journey.JourneyError, match="is there already. Nothing was written."):
            new.write(tmp_path)
        (tmp_path / name).unlink()
    assert not list(tmp_path.rglob("*.toml"))


def test_its_missing_files_are_nothing_to_report(tmp_path):
    """The next deploy gets them. A new hub must not open with a warning about them."""
    room = _hub(tmp_path)
    assert _lint(tmp_path) == ([], [])
    _change(room, ("[[npc]]", '[walkmesh]\nreference = "floor.bgi"\n\n[[npc]]'))
    assert _lint(tmp_path) == ([], [])


def test_the_check_of_the_room_alone_says_that_they_are_coming(tmp_path):
    room = _hub(tmp_path)
    rep = build.lint_all(build.FieldProject.load(room))
    (note,) = [w for w in rep.warnings if "camera.bgx" in w]
    assert rep.errors == [] and "`ff9mapkit fetch-assets home.field.toml` gets it from your game" in note
    assert note.endswith("A deploy does that by itself")
    assert any("fetch-assets home.field.toml" in p for p in build.validate(build.FieldProject.load(room)))   # a build stops
    _change(room, ("[[npc]]", '[walkmesh]\nreference = "floor.bgi"\n\n[[npc]]'))
    rep = build.lint_all(build.FieldProject.load(room))
    assert rep.errors == [] and len([w for w in rep.warnings if "A deploy does that by itself" in w]) == 2
    _change(room, (f'borrow_bg = "{MOGNET}"', 'borrow_bg = "MY_OWN_PICTURE"'))                        # nobody knows from where
    rep = build.lint_all(build.FieldProject.load(room))
    assert len(rep.errors) == 2 and not any("fetch-assets" in s for s in rep.errors + rep.warnings)


def test_a_camera_that_no_deploy_can_get_is_reported(tmp_path):
    _change(_hub(tmp_path), (f'borrow_bg = "{MOGNET}"', 'borrow_bg = "MY_OWN_PICTURE"'),
            ("[[npc]]", '[walkmesh]\nreference = "floor.bgi"\n\n[[npc]]'))
    errors, (camera, floor) = _lint(tmp_path)
    assert errors == [] and "[camera] borrow scene not found" in camera and "The build needs it" in camera
    assert "[walkmesh] reference not found" in floor


@pytest.mark.parametrize("picture, says", [
    (MOGNET, "-- `ff9mapkit fetch-assets a.field.toml` gets it from your game. The build needs it."),
    ("MY_OWN_PICTURE", ". The build needs it: `ff9mapkit extract-field <id>` makes it from your own install.")])
def test_a_missing_camera_is_said_with_one_way_to_get_it(tmp_path, picture, says):
    """In a room of a campaign, where the check names the way itself when the room does not know it."""
    room = _hub(tmp_path)
    text = room.read_text(encoding="utf-8").replace(f'borrow_bg = "{MOGNET}"', f'borrow_bg = "{picture}"')
    a = room.with_name("a.field.toml")
    a.write_text(text, encoding="utf-8")
    errors, warnings = campaign.room_problems(lambda: build.FieldProject.load(a))
    (camera,) = [w for w in warnings if "[camera] borrow scene not found" in w]
    assert errors == [] and camera.endswith(says) and camera.count("`ff9mapkit ") == 1


def test_a_camera_outside_the_room_is_reported_though_the_floor_is_coming(tmp_path):
    room = _hub(tmp_path)
    _change(room, ('borrow = "camera.bgx"', 'borrow = "../camera.bgx"'))
    assert set(hubroom.lacks(room)[1]) == {"walkmesh"}
    errors, warnings = _lint(tmp_path)
    assert any("camera.bgx" in w for w in errors + warnings)


# ---------------------------------------------------------------- the files
def test_a_deploy_gets_the_camera_and_the_floor(tmp_path, store):
    room = _hub(tmp_path)
    assert hubroom.lacks(room) == (3100, {"camera": room.parent / "camera.bgx", "walkmesh": room.parent / "walkmesh.bgi"})
    got = hubroom.fetch(room)
    assert store.got == [(3100, False)] and got["field"] == 3100
    assert got["written"] == [room.parent / "camera.bgx", room.parent / "walkmesh.bgi"]
    for name in ("camera.bgx", "walkmesh.bgi"):
        assert (room.parent / name).read_bytes() == (tmp_path / "store" / name).read_bytes()
    assert hubroom.lacks(room) is None and hubroom.fetch(room) is None and len(store.got) == 1


def test_what_lies_there_already_stays(tmp_path, store):
    room = _hub(tmp_path)
    (room.parent / "camera.bgx").write_text("mine", encoding="utf-8")
    assert hubroom.fetch(room, force=True)["written"] == [room.parent / "walkmesh.bgi"]       # force = read the game again
    assert (room.parent / "camera.bgx").read_text(encoding="utf-8") == "mine" and store.got == [(3100, True)]
    assert hubroom.fetch(room, force=True) is None
    assert len(hubroom.fetch(room, again=True)["written"]) == 2 and store.got[-1] == (3100, True)
    assert (room.parent / "camera.bgx").read_text(encoding="utf-8") != "mine"


def test_the_files_go_where_the_room_looks_for_them(tmp_path, store):
    room = _hub(tmp_path)
    _change(room, ('borrow = "camera.bgx"', 'borrow = "game/c.bgx"'),
            ("[[npc]]", '[walkmesh]\nreference = "game/floor.bgi"\n\n[[npc]]'))
    hubroom.fetch(room)
    assert sorted(p.relative_to(room.parent).as_posix() for p in room.parent.rglob("*.bg?")) == ["game/c.bgx", "game/floor.bgi"]


@pytest.mark.parametrize("old, new", [(f'borrow_bg = "{MOGNET}"', 'borrow_bg = "MY_OWN_PICTURE"'), ("area = 56", "area = 21"),
                                      (f'borrow_bg = "{MOGNET}"   # a real room as the backdrop (area >= 10)\n', "")])
def test_nothing_is_fetched_when_nobody_knows_from_where(tmp_path, store, old, new):
    room = _hub(tmp_path)
    _change(room, (old, new))
    assert hubroom.lacks(room, again=True) is None and hubroom.fetch(room, again=True) is None and store.got == []


def test_no_file_outside_the_room_is_written(tmp_path, store):
    room = _hub(tmp_path)
    _change(room, ('borrow = "camera.bgx"', 'borrow = "../camera.bgx"'),
            ("[[npc]]", '[walkmesh]\nreference = "../walkmesh.bgi"\n\n[[npc]]'))
    assert hubroom.lacks(room, again=True) is None and hubroom.provide(room, again=True) == []


def test_a_floor_without_a_name_is_for_a_room_that_has_the_folder_to_itself(tmp_path, store):
    """`walkmesh.bgi` is what every room calls it, and the floor of another picture would make each check of a room wrong."""
    room = _hub(tmp_path)
    (room.parent / "other.field.toml").write_text(room.read_text(encoding="utf-8"), encoding="utf-8")
    assert set(hubroom.lacks(room)[1]) == {"camera"}
    _change(room, ("[[npc]]", '[walkmesh]\nreference = "mine.bgi"\n\n[[npc]]'))
    assert hubroom.lacks(room)[1]["walkmesh"] == room.parent / "mine.bgi"


# ---------------------------------------------------------------- a deploy of the room alone
def _stop_at_the_build(monkeypatch) -> list:
    """What lay beside the room when the build began. Nothing is built: that takes the game's own files."""
    seen = []

    def begin(projects, *_a, **_kw):
        seen.append(sorted(p.name for p in projects[0].base_dir.iterdir()))
        raise build.BuildError("stop here")
    monkeypatch.setattr(build, "build_mod", begin)
    return seen


def _at_a_slot(room, root):
    return deployfield.deploy_field_at_id(room, field_id=4003, mod_folder="MF", game=root / "game",
                                          backups_dir=root / "bk", reverts_dir=root / "rv")["rc"]


def _nobodys_hub(root):
    """The same room without its menu: a hub is not given a folder of its own (test_hub_room_deploy.py)."""
    room = _hub(root)
    (root / "journeys.toml").unlink()
    room.write_text(room.read_text(encoding="utf-8").split("\n[journey_menu]")[0] + "\n", encoding="utf-8")
    return room


def _to_a_folder(room, root):
    (root / "game").mkdir(exist_ok=True)
    try:
        return deploy.deploy_field(room, game=root / "game", apply=True, backups_dir=root / "bk", reverts_dir=root / "rv")["rc"]
    except deploy.DeployError as e:
        print(e, file=sys.stderr)
        return 2


ALONE = pytest.mark.parametrize("room_in, deploy_it", [(_hub, _at_a_slot), (_nobodys_hub, _to_a_folder)])


@ALONE
def test_a_deploy_of_the_room_alone_gets_its_files(tmp_path, store, monkeypatch, capsys, room_in, deploy_it):
    """It is in the app, open by itself, where somebody presses Deploy. What they are writing stays theirs."""
    store.floor = _floor((500, 500, 1500, 1500))                          # where nobody of a new hub stands
    room, seen = room_in(tmp_path), _stop_at_the_build(monkeypatch)
    text = room.read_text(encoding="utf-8")
    assert deploy_it(room, tmp_path) == 2
    said = capsys.readouterr()
    assert seen == [["camera.bgx", "home.field.toml", "walkmesh.bgi"]] and "stop here" in said.err
    assert "got camera.bgx and walkmesh.bgi of field 3100, whose picture it borrows" in said.out
    assert room.read_text(encoding="utf-8") == text
    assert room_in is not _hub or hubroom.place_people(room)              # ...though there was somebody to move


@ALONE
def test_without_the_game_it_says_what_it_needs(tmp_path, store, monkeypatch, capsys, room_in, deploy_it):
    store.broken = True
    room, seen = room_in(tmp_path), _stop_at_the_build(monkeypatch)
    assert deploy_it(room, tmp_path) == 2 and seen == []
    assert ("home.field.toml borrows the picture of field 3100, and its camera could not be read from your game: "
            in capsys.readouterr().err)


def test_a_room_without_a_floor_and_a_computer_without_the_game(tmp_path, store):
    """The build needs the camera, so a deploy stops without it. It does without the floor."""
    room = _hub(tmp_path)
    store.broken = True
    with pytest.raises(RuntimeError, match="UnityPy"):
        hubroom.fetch(room)
    (room.parent / "camera.bgx").write_text("mine", encoding="utf-8")
    assert hubroom.fetch(room) is None and hubroom.provide(room) == [] and not (room.parent / "walkmesh.bgi").exists()
    store.broken, store.floor = False, None                              # a room of the game that has no floor file
    assert hubroom.fetch(room) is None and hubroom.provide(room) == []


# ---------------------------------------------------------------- where one can stand
@pytest.mark.parametrize("x, z, good", [(0, 0, True), (1000 - 81, 0, True), (1000 - 79, 0, False), (0, 600 - 79, False),
                                        (1001, 0, False)])
def test_on_the_floor_and_clear_of_its_walls(x, z, good):
    assert Room(_floor(WIDE), CAMERA).good(x, z) is good


def test_not_under_or_above_another_floor():
    room = Room(_floor(WIDE, (-300, -300, 300, 300, -849)), CAMERA)
    assert not room.good(0, 0) and room.good(400, 0) and room.on_floor(0, 0)
    level = Room(_floor(WIDE, (-300, -300, 300, 300, -20)), CAMERA)      # two parts nobody can walk between
    assert not level.good(0, 0)


def test_not_under_a_bridge_that_one_can_walk_up_to():
    """A floor with a ramp in the east and a bridge from there back over itself: one part, two heights."""
    floor = bgi.build([(-1000, 0, -600), (1000, 0, -600), (1000, 0, 600), (-1000, 0, 600), (2000, -849, -600), (2000, -849, 600),
                       (-300, -849, -600), (-300, -849, 600)],
                      [(0, 1, 2), (0, 2, 3), (1, 4, 5), (1, 5, 2), (4, 6, 7), (4, 7, 5)])
    room = Room(floor, CAMERA)
    assert len(floor.tri_components()) == 1 and room.good(-600, 0) and not room.good(0, 0)


def test_in_the_picture():
    far = Room(_floor((-9000, -9000, 9000, 9000)), CAMERA)
    w, _h = CAMERA.range
    edge = next(x for x in range(0, 9000, 10) if cam.to_canvas((x, HUMAN_HEIGHT, 0), CAMERA)[0] > w)       # their head
    assert far.good(edge - 400, 0) and not far.good(edge - 40, 0) and not far.good(-edge + 40, 0)
    assert far.on_floor(0, -8000) and not far.good(0, -8000)                           # behind the camera
    head = next(z for z in range(0, 9000, 10) if cam.to_canvas((0, 560, z), CAMERA)[1] < 0)
    assert cam.to_canvas((0, 0, head), CAMERA)[1] > 0 and not far.good(0, head) and far.good(0, head - 60)


def test_behind_the_camera_is_not_in_the_picture():
    """A floor above and behind the camera would be drawn, upside down, in the middle of the picture."""
    room = Room(_floor((-900, -6600, 900, -5400, -6000)), CAMERA)
    x, y = cam.to_canvas((0, 6000, -6000), CAMERA)
    assert 0 < x < CAMERA.range[0] and 0 < y < CAMERA.range[1] and room.on_floor(0, -6000) and not room.good(0, -6000)


@pytest.mark.parametrize("y, good", [(2300, True), (-2300, False)])
def test_a_floors_heights_count_downwards(y, good):
    """What stands on a floor 2300 up is out of this picture at the top; 2300 down it is still in it."""
    assert Room(_floor((-900, -600, 900, 600, y)), CAMERA).good(0, 0) is good


def test_the_nearest_good_spot():
    room = Room(_floor(EAST), CAMERA)
    assert room.nearest(900, 100) == [900, 100] and room.nearest(900.4, 99.6) == [900, 100]
    assert room.nearest(0, 0) == [480, 0] and room.nearest(0, 0, within=440) is None
    assert Room(_floor((400, -60, 460, 60)), CAMERA).nearest(0, 0) is None


def test_beside_somebody():
    room = Room(_floor(EAST), CAMERA)
    assert room.beside(480, 0, 300, least=152) == [780, 0]                             # the west is wall
    assert room.beside(900, 100, 300, least=152) in ([600, 100], [1200, 100])          # to the side, not behind them
    assert room.beside(900, 100, 300, least=152)[1] == 100
    small = Room(_floor((0, 0, 380, 380)), CAMERA)                                     # 220 to stand on, at most 311 apart
    x, z = small.beside(80, 80, 300, least=152)
    assert small.good(x, z) and 152 <= ((x - 80) ** 2 + (z - 80) ** 2) ** 0.5 < 312
    assert Room(_floor((0, 0, 300, 300)), CAMERA).beside(80, 80, 300, least=200) is None


def test_not_across_a_gap_or_up_a_wall():
    gap = Room(_floor((0, -400, 300, 400), (360, -400, 900, 400)), CAMERA)
    assert gap.good(150, 0) and gap.good(450, 0) and not gap.together((150, 0), (450, 0))
    assert gap.beside(150, 0, 300, least=152)[0] == 150                                # so up or down its own part
    ramp = Room(bgi.build([(0, 0, 0), (2000, -900, 0), (2000, -900, 500), (0, 0, 500)], [(0, 1, 2), (0, 2, 3)]), CAMERA)
    assert ramp.together((300, 250), (400, 250)) and not ramp.together((300, 250), (700, 250))


def test_somebody_close_to_a_wall_can_still_have_company():
    """A place that the author chose need not be one that this module would choose."""
    room = Room(_floor(EAST), CAMERA)
    assert not room.good(430, 100) and room.together((430, 100), (730, 100))
    assert not room.together((730, 100), (430, 100)) and not room.together((430, 100), (450, 100))      # not at the wall too
    assert not room.together((300, 100), (600, 100)) and not room.together((390, 100), (690, 100))      # nobody is there
    assert room.beside(430, 100, 300, least=152) == [730, 100]


def test_the_way_to_somebody_does_not_scrape_past_a_corner():
    at = [(0, 0), (1000, 0), (1000, 300), (300, 300), (0, 300), (300, 1000), (0, 1000)]
    room = Room(bgi.build([(x, 0, z) for x, z in at], [(0, 1, 2), (0, 2, 3), (0, 3, 4), (4, 3, 5), (4, 5, 6)]), CAMERA)
    assert room.good(440, 100) and room.good(100, 440) and room.on_floor(270, 270)
    assert not room.together((440, 100), (100, 440)) and room.together((440, 100), (140, 100))


# ---------------------------------------------------------------- the two people of a new hub
def test_a_new_hub_learns_where_its_people_stand(tmp_path, store):
    """The floor is to the east of where a new hub has them. Only the two places in its file change."""
    room = _hub(tmp_path)
    before = room.read_text(encoding="utf-8").splitlines()
    said = hubroom.provide(room)
    assert said == ["home.field.toml: got camera.bgx and walkmesh.bgi of field 3100, whose picture it borrows",
                    "home.field.toml: the player starts at (900, 100) and Stiltzkin stands at (1200, 100) now. Where a new "
                    "hub has them was no good place in this picture"]
    after = room.read_text(encoding="utf-8").splitlines()
    assert [(a, b) for a, b in zip(before, after) if a != b] == [("spawn = [0, 0]", "spawn = [900, 100]"),
                                                                 ("pos = [300, 0]", "pos = [1200, 100]")]
    assert len(before) == len(after) and _places(room) == ([900, 100], [1200, 100])
    assert build.validate(build.FieldProject.load(room)) == [] and hubroom.provide(room) == [] and store.got == [(3100, False)]


@pytest.mark.parametrize("camera", [CAMERA, guide.make_camera(45.0, 4500.0, fov_x_deg=42.2, yaw_deg=30.0)])
def test_a_good_place_stays(tmp_path, store, camera):
    """Also when another one would show the two further apart: this camera looks at the room from a corner."""
    store.floor, store.camera = _floor(WIDE), camera
    room = _hub(tmp_path)
    before = room.read_bytes()
    assert len(hubroom.provide(room)) == 1 and room.read_bytes() == before


def test_the_narrator_goes_along_with_a_player_who_has_to_move(tmp_path, store):
    """The player would stand in a wall. The narrator would not, but nobody should have to look for them."""
    store.floor = _floor((-40, -300, 1400, 500))
    room = _hub(tmp_path)
    hubroom.provide(room)
    assert _places(room) == ([900, 100], [1200, 100])


def test_only_the_narrator_stands_in_a_wall(tmp_path, store):
    store.floor = _floor((-900, -400, 200, 400))
    room = _hub(tmp_path)
    assert hubroom.provide(room)[1].startswith("home.field.toml: Stiltzkin stands at (-300, 0) now.")
    assert _places(room) == ([0, 0], [-300, 0])


def test_the_way_in_is_asked_for_when_the_store_does_not_know_it(tmp_path, store):
    """The store keeps the files of a room it has read, not where the game lets the player in."""
    store.cached = True
    room = _hub(tmp_path)
    hubroom.provide(room)
    assert store.got == [(3100, False), ("way in", "3100")] and _places(room)[0] == [900, 100]


def test_without_the_game_the_middle_of_the_floor_does(tmp_path, store):
    room = _hub(tmp_path)
    hubroom.fetch(room)
    store.broken = True
    hubroom.place_people(room)
    assert _places(room)[0] == [900, 100]                                              # EAST's middle


@pytest.mark.parametrize("pairs, places, says", [
    ([("spawn = [0, 0]", "spawn = [40, 0]")], ([40, 0], [300, 0]), None),              # off the floor: theirs to move
    ([("spawn = [0, 0]", "spawn = [600, 0]")], ([600, 0], [900, 0]), "Stiltzkin stands"),           # nobody chose this one
    ([("pos = [300, 0]", "pos = [320, 0]")], ([900, 100], [320, 0]), "the player starts"),
    ([("spawn = [0, 0]", "spawn = [600, 0]"), ("pos = [300, 0]", "pos = [900, 0]")], ([600, 0], [900, 0]), None)])
def test_a_place_that_the_author_chose_stays(tmp_path, store, pairs, places, says):
    room = _hub(tmp_path)
    _change(room, *pairs)
    said = hubroom.provide(room)[1:]                                                   # but for the files it got
    assert _places(room) == places and len(said) == (says is not None)
    assert not says or (says in said[0] and " and " not in said[0])


def test_the_narrator_of_a_hub_in_the_new_place_moves_along(tmp_path, store):
    """A converted hub: the player's place is the author's, and the narrator was put beside them."""
    room = _hub(tmp_path)
    _change(room, ("spawn = [0, 0]", "spawn = [1300, 0]"), ("pos = [300, 0]", "pos = [1600, 0]"))
    assert hubroom.provide(room)[1].startswith("home.field.toml: Stiltzkin stands at (1000, 0) now.")
    assert _places(room) == ([1300, 0], [1000, 0])


@pytest.mark.parametrize("floor, lost", [((400, -60, 460, 60), "the player and Stiltzkin"), ((400, -90, 580, 90), "Stiltzkin")])
def test_a_picture_with_no_room_for_them(tmp_path, store, floor, lost):
    store.floor, store.start = _floor(floor), [490, 0]
    room = _hub(tmp_path)
    assert hubroom.provide(room)[-1] == (f"home.field.toml: there is no good place for {lost} in its picture. Say yourself "
                                         f"where they stand")
    assert _places(room)[1] == [300, 0]


def test_a_picture_with_no_room_for_the_player_says_nothing_about_a_narrator_who_has_a_place(tmp_path, store):
    store.floor = _floor((400, -60, 460, 60))
    room = _hub(tmp_path)
    _change(room, ("pos = [300, 0]", "pos = [430, 0]"))
    assert "no good place for the player in its picture" in hubroom.provide(room)[-1] and _places(room) == ([0, 0], [430, 0])


def test_the_narrator_keeps_the_distance_the_two_need(tmp_path, store):
    need = crowding.PLAYER_REACH + crowding.reach("npc", {"model": hub.STILTZKIN_MODEL})
    for wide, there in ((160 + need + 20, True), (160 + need - 8, False)):
        store.floor, store.start = _floor((400, -85, 400 + wide, 85)), [480, 0]
        room = _hub(tmp_path / str(wide))
        hubroom.provide(room)
        spawn, pos = _places(room)
        assert (pos != [300, 0]) is there
        assert not there or abs(pos[0] - spawn[0]) >= need


@pytest.mark.parametrize("menu", ['[[journey_menu]]\nnpc = "Stiltzkin"', '[[journey_menu]]\nzone = [[0, 0], [9, 0], [9, 9]]\n\n'
                                  '[[journey_menu]]\nnpc = "Stiltzkin"'])
def test_a_room_with_more_than_one_menu(tmp_path, store, menu):
    room = _hub(tmp_path)
    _change(room, ('[journey_menu]\nnpc = "Stiltzkin"', menu))
    assert len(hubroom.provide(room)) == 2 and _places(room) == ([900, 100], [1200, 100])


def test_only_the_narrators_row_changes(tmp_path, store):
    """The hub is a room of the author's: other people may stand in it, and before the narrator in the file."""
    room = _hub(tmp_path)
    _change(room, ("[[npc]]", '[[npc]]\nname = "Keeper"\nmodel = 220\npos = [300, 0]\n\n[[npc]]'))
    hubroom.provide(room)
    raw = tomllib.loads(room.read_text(encoding="utf-8"))
    assert [n["pos"] for n in raw["npc"]] == [[300, 0], [1200, 100]]


@pytest.mark.parametrize("pairs", [
    [('[journey_menu]\nnpc = "Stiltzkin"', '[journey_menu]\nnpc = "Nobody"')],
    [("[journey_menu]", "[other]")],
    [(f'borrow_bg = "{MOGNET}"   # a real room as the backdrop (area >= 10)\n', "")]])
def test_a_room_that_is_no_new_hub_is_left_alone(tmp_path, store, pairs):
    room = _hub(tmp_path)
    hubroom.fetch(room)
    _change(room, *pairs)
    before = room.read_bytes()
    assert hubroom.place_people(room) == [] and room.read_bytes() == before


@pytest.mark.parametrize("name", ["camera.bgx", "walkmesh.bgi"])
def test_a_file_nobody_can_read_is_the_builds_to_report(tmp_path, store, name):
    room = _hub(tmp_path)
    (room.parent / name).write_bytes(b"\x00\x01")
    before = room.read_bytes()
    assert len(hubroom.provide(room)) == 1 and room.read_bytes() == before


# ---------------------------------------------------------------- who calls it
def test_a_hub_that_is_a_room_gets_it_all_when_it_is_built(tmp_path, store):
    room = _hub(tmp_path)
    path = tmp_path / "journeys.toml"
    assert journey.generate_hub(path)["said"] == [] and store.got == [] and hubroom.lacks(room)
    info = journey.generate_hub(path, extract_camera=True, force=True)
    assert len(info["said"]) == 2 and store.got == [(3100, True)] and info["path"] == room and info["extracted"] is None
    project = build.FieldProject.load(room, home=info["home"])
    assert build.validate(project) == [] and journey.generate_hub(path, extract_camera=True)["said"] == []


def test_assemble_journey_says_what_the_room_got(tmp_path, store, monkeypatch, capsys):
    monkeypatch.setattr(cli, "_has_unitypy", lambda: True)
    _hub(tmp_path)
    assert main(["assemble-journey", str(tmp_path / "journeys.toml"), "--extract-camera"]) == 0
    said = capsys.readouterr().out
    assert "is your own room" in said and "got camera.bgx and walkmesh.bgi of field 3100" in said
    assert "the player starts at (900, 100)" in said and "Next: extract the hub camera" not in said


def test_fetch_assets_does_it_for_one_room(tmp_path, store, monkeypatch, capsys):
    monkeypatch.setattr(cli, "_has_unitypy", lambda: True)
    room = _hub(tmp_path)
    assert main(["fetch-assets", str(room)]) == 0
    assert capsys.readouterr().out.count("home.field.toml: ") == 2 and store.got == [(3100, False)]
    (room.parent / "camera.bgx").write_text("mine", encoding="utf-8")
    assert main(["fetch-assets", str(room)]) == 0
    assert "nothing to fetch" in capsys.readouterr().out and store.got == [(3100, False)]
    assert main(["fetch-assets", str(room), "--force"]) == 0 and store.got[-1] == (3100, True)
    assert "got camera.bgx and walkmesh.bgi" in capsys.readouterr().out
    assert (room.parent / "camera.bgx").read_text(encoding="utf-8") != "mine"


def test_fetch_assets_says_why_it_could_not(tmp_path, store, monkeypatch, capsys):
    monkeypatch.setattr(cli, "_has_unitypy", lambda: True)
    store.broken = True
    assert main(["fetch-assets", str(_hub(tmp_path))]) == 2 and "UnityPy" in capsys.readouterr().err


@pytest.mark.parametrize("field, command", [(f'borrow_bg = "{GRGR}"\narea = 21', "fetch-assets <its .field.toml>"),
                                            ("area = 21", "extract-field <id>")])
def test_the_build_names_the_command_that_gets_a_missing_camera(tmp_path, field, command):
    p = tmp_path / "r.field.toml"
    p.write_text(f'[field]\nid = 4500\nname = "R"\n{field}\n\n[camera]\nborrow = "c.bgx"\n\n[player]\nspawn = [0, 0]\n',
                 encoding="utf-8")
    with pytest.raises(build.BuildError) as e:
        build.build_mod([build.FieldProject.load(p)], tmp_path / "mod", mod_name="m")
    assert f"for one field, `ff9mapkit {command}`" in str(e.value)


@pytest.mark.parametrize("single", [None, ""])
def test_a_journey_deploy_passes_on_what_it_did_and_what_the_builds_say(tmp_path, store, monkeypatch, capsys, single):
    """Nobody else tells the author: they never build these rooms one by one."""
    p = _pair(tmp_path, '\n[[npc]]\nname = "lost"\nmodel = 220\npos = [9000, 0]\n')
    p.unlink()
    room = _hub(tmp_path, journeys=[{"campaigns": ["village", "cave"]}])
    _change(room, ("pos = [300, 0]", "pos = [-900, 0]"))                               # the author's own mistake
    rc, folders = _install(p, tmp_path, monkeypatch, single)
    said = capsys.readouterr()
    assert rc == 0 and any(hub.own_id("Home") in ids for ids in folders.values())
    assert "home.field.toml: got camera.bgx and walkmesh.bgi of field 3100" in said.out
    assert "the player starts at (900, 100) now" in said.out and _places(room) == ([900, 100], [-900, 0])
    hubs = [ln for ln in said.err.splitlines() if ln.startswith("  warning: the hub: ")]
    assert any("Stiltzkin" in ln and "walkmesh" in ln for ln in hubs), said.err
    assert any(ln.startswith("  warning: campaign village: ") and "lost" in ln for ln in said.err.splitlines()), said.err


def test_a_long_list_of_warnings_is_cut_short():
    from ff9mapkit import deploy
    said = []
    deploy._pass_on(said.append, "the hub", [f"w{n}" for n in range(23)])
    assert said[0] == "  warning: the hub: w0" and said[-1] == "  ... and 3 more warnings about the hub" and len(said) == 21
    said.clear()
    deploy._pass_on(said.append, "the hub", ["w"] * 20)
    assert len(said) == 20
