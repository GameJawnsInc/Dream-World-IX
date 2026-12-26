"""Plays the hub in the game and writes a report. It takes about half an hour, and nobody has to touch the game.

    py studies/story-hub/play_hub.py --deploy          puts all that it plays into the game first
    py studies/story-hub/play_hub.py                   plays what is in the game

It goes through the list "What to try, in this order" of README.md with the test harness (ff9mapkit/docs/TEST_HARNESS.md):
New Game, both stories, the way home, Continue, Start over, the ending, and a second start of the game. Then it plays the test
room of ../own-things, with a third start, and with a fourth the test town of ../test-town: a hub of several rooms, somebody who
waits for the end of a story, and the original game's row in the menu. ``--only own`` plays the hall of ../test-things, a hub
whose stories have levels, gear, items and gil of their own. It is not among the rest, for it only makes sense once the test room
is right. ``--only hub``, ``--only things`` and ``--only town`` play one of the others.

    py studies/story-hub/play_hub.py --only own --save 2/0

plays the hall (or, with ``--only things``, the test room) with a COPY of one of the player's saves in the place of a New Game:
here the first one in slot 2, as ``ff9mapkit save-edit <SavedData_ww.dat> --list`` counts them. The later in the game it is, the more it tests.
The room it was made in has to be in the game still.

What it checks comes from the projects' own files: the stories out of ../journeys.toml, what is said in a scene, the doors and
save points out of the rooms, what the party sets out with out of Highgale's first room. Party, levels, things and gil it
reads in the save that the game writes on entering a room. While the harness runs, the game keeps its saves in a folder of the
harness, so the player's own are not touched.

What it can't judge is how things look. For that the report has pictures, each with a question. It lies in
.harness-runs/<day and time>-hub/ as report.html, and as report.txt to copy into a chat.
"""
from __future__ import annotations

import argparse
import datetime
import math
import random
import re
import shutil
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from hubplayer import (ARRIVE_TOL, FILM_S, REPO, SCENE_S, HarnessError, Player, Report, Room, Saved,  # noqa: E402
                       Stop, bare, carries, differences, flat)
from ff9mapkit import items, journey, save as saves, things as kept_things                         # noqa: E402
from ff9mapkit.config import ConfigError, find_game_path                                           # noqa: E402
from ff9mapkit.content import party as people, pathfind                                            # noqa: E402
from ff9mapkit.home import ORIGINAL_ROOM                                                           # noqa: E402
from harness import Session, ff9_pids                                                              # noqa: E402
from harness.artifacts import read_memoria_ini                                                     # noqa: E402
from harness.benchguard import bench_blockers, refuse_message                                      # noqa: E402
from harness.session import RUNS, scan_registrations, stock_field_ids                              # noqa: E402

STUDIES = REPO / "studies"
JOURNEYS = STUDIES / "journeys.toml"
AERIE, VILLAGE = STUDIES / "aerie-campaign", STUDIES / "village-cave-campaign"
THINGS = STUDIES / "own-things" / "own_things.field.toml"
TOWN, HALL = STUDIES / "test-town", STUDIES / "test-things"
CALLED = {"hub": "the hub and its stories", "things": "the test room", "town": "the test town", "own": "the hall of two stories"}
ALL = ("hub", "things", "town")                  # what is played if nothing else is asked for
NEEDS = {"own": ("things", "own")}               # what else has to be in the game for it: its door leads into the test room
DEPLOYS = {"hub": [REPO / "tools" / "deploy_journey.py", JOURNEYS, "--newgame", "hub", "--apply"],
           "things": [STUDIES / "own-things" / "own_things.py"],
           "town": [REPO / "tools" / "deploy_journey.py", TOWN / "journeys.toml", "--separate-folders", "--apply"],
           "own": [REPO / "tools" / "deploy_journey.py", HALL / "journeys.toml", "--apply"]}

TITLE_S = 12.0                                   # the title shows while the game is still loading
CURSOR_S, CONTINUE = 0.5, "Continue Button"      # how long the title's cursor takes for a row, and the engine's name for the first
ROOM_AT, MODE_AT, IN_A_ROOM = 9, 11, 1           # in a save: the number of the room, and whether it was made in one
MOOGLE, STILTZKIN = 220, 212                     # the models of the hub's room
MET_CORVIN, STONE = 10557, 8803                  # story flags: a Highgale scene has played; the Village has its stone back
BY_THE_SHRINE = (-600, 0)                        # in the village square: from here the whole lantern cage is in the picture
NONCE = 1990                                     # a byte of the save that nothing uses (../persistent-tables has it too)
LEFT_OVER = 4000                                 # one of the original game's story flags, as an earlier game would leave it
OPENING_S = 10.0                                 # until something shows of how the original game begins
NUMBERS = re.compile(r"gil (\d+), levels (\d+), gear (\d+), items (\d+), HP or MP (\d+)\. Abilities on: (\d+), now (\d+)\."
                     r"(?: Of 5 mistakes made on purpose, (\d+) were found\.)?")


def name(who: int) -> str:
    return people.CHAR_OLD_INDEX.get(who, f"person {who}")


class World:
    """The hub, its two stories, the rooms that the way goes through, and what the party sets out with. The test town, a hub
    of its own, with its two rooms and its short tale of two. And the hall of two stories, a third one."""

    def __init__(self):
        home = journey.home_of(journey.load_journeys(JOURNEYS))
        self.words, (self.aerie, self.village) = home.words, home.stories
        self.hub = Room(STUDIES / "story-hub" / "story_hub.field.toml")
        self.lift, self.cloister = (Room(AERIE / n / f"{n.lower()}.field.toml") for n in ("HG_LIFT", "HG_CLOISTER"))
        self.square, self.inn = (Room(VILLAGE / n / f"{n.lower()}.field.toml") for n in ("HM_SQUARE", "HM_INN"))
        self.things = Room(THINGS)
        home, folder = journey.home_of(journey.load_journeys(TOWN / "journeys.toml")), TOWN / "town"
        self.town_words, (self.tale,) = home.words, home.stories
        self.town, self.town_inn = (Room(folder / n / f"{n.lower()}.field.toml") for n in ("TT_SQUARE", "TT_INN"))
        self.road, self.hut = (Room(TOWN / "tale" / n / f"{n.lower()}.field.toml") for n in ("TT_ROAD", "TT_HUT"))
        home = journey.home_of(journey.load_journeys(HALL / "journeys.toml"))
        self.hall_words, (self.north, self.south) = home.words, home.stories
        self.hall, self.up, self.down = (Room(HALL / f / n / f"{n.lower()}.field.toml") for f, n in
                                         (("hall", "TH_HALL"), ("north", "TH_NORTH"), ("south", "TH_SOUTH")))
        first = self.lift.raw["on_entry"][0]
        self.levels = {people.resolve_member(who): n for who, n in first["levels"].items()}
        self.learns = {people.resolve_member(who): set(known) for who, known in first["learn"].items()}
        self.bag, self.gil = {items.resolve(i): n for i, n in first["items"]}, first["gil"]

    def rooms(self, only: str) -> list:
        of = {"hub": [self.hub, self.lift, self.cloister, self.square, self.inn], "things": [self.things],
              "town": [self.town, self.town_inn, self.road, self.hut], "own": [self.hall, self.up, self.down]}
        return of[only] if only else [room for which in ALL for room in of[which]]

    def home_of(self, story) -> Room:
        """The room whose menu begins the story."""
        return self.town if story is self.tale else self.hall if story in (self.north, self.south) else self.hub

    def words_of(self, story) -> dict:
        return self.town_words if story is self.tale else self.hall_words if story in (self.north, self.south) else self.words

    @staticmethod
    def gives(room: Room) -> dict:
        """What the first ``[[on_entry]]`` of a room of the hall gives: levels and weapons, the gil, and how many of an item
        there are at least."""
        first = room.raw["on_entry"][0]
        return {"levels": {people.resolve_member(who): n for who, n in first["levels"].items()}, "gil": first["gil"],
                "weapons": {people.resolve_member(who): items.resolve(g["weapon"]) for who, g in first["equip"].items()},
                "bag": {items.resolve(i): n for i, n in first["items"]}}


class HubTest(Player):
    """The parts of the test. ``kept`` = what one part leaves for the others, also from one start of the game to the next."""

    def __init__(self, g, report: Report, world: World, kept: dict):
        super().__init__(g, report)
        self.w, self.kept = world, kept

    # ------------------------------------------------------------ what comes up again and again
    def be_at(self, room: Room, entrance: int = 0) -> None:
        """For a part that starts there. After a part that went wrong the player may be anywhere, with a window open."""
        st = self.g.state
        if st.field_id == room.id and st.control and not st.dialog_open:
            return
        self.g._log(f"  to {room.name} by a warp, from field {st.field_id}")
        if st.ui_state == "Title":
            self.g.newgame()
        self.close_windows()
        self.g.close_ui()
        self.warp(room, entrance)

    def new_game_into(self, room: Room) -> None:
        """For the first part after a start of the game: out of wherever a New Game leads, by a warp."""
        st = self.g.wait_for(lambda s: s.ui_state in ("Title", "FieldHUD"), timeout=180.0, what="the title screen")
        if st.ui_state == "Title":
            self.load_the_lent() if "lent" in self.kept else self.g.newgame()
        self.warp(room, 0)

    def choose_continue(self) -> None:
        """The title's own *Continue*. The cursor does not always start there: the game looks for the save while the title comes
        up, and if the menu is there first, the cursor is on another row. So a press of the button waits until it is right."""
        self.g.wait_for(lambda s: s.ui_state == "Title", timeout=120.0, what="the title screen")
        self.g._sleep_alive(TITLE_S)
        for _ in range(6):
            on = self.g.state.raw.get("menu", {}).get("button")
            if on == CONTINUE:
                break
            self.g._log(f"  the title's cursor is on {on}, not on {CONTINUE}")
            self.g.press("up")
            self.g._sleep_alive(CURSOR_S)
        else:
            raise HarnessError("The cursor of the title screen would not go to Continue, so nothing was loaded.")
        self.g.press("confirm")
        self.g.wait_for(lambda s: s.ui_state == "FieldHUD" and s.field_id > 0, timeout=90.0, what="Continue to load the save")
        self.g._booted_once = True

    def load_the_lent(self) -> None:
        """*Continue* has the copy of the player's save (:func:`lend`). It leads wherever that was made."""
        self.choose_continue()
        self.g.watch_cutscene(timeout=SCENE_S)

    def is_the_lent(self, s: Saved) -> None:
        was = self.kept["lent"]
        self.as_before(was, s, f"The player has what your save has: {was.gil} gil, {sum(was.bag.values())} items, "
                               f"{len(was.keys)} key items, levels up to {max(p['level'] for p in was.people.values())}")

    def still_theirs(self, was: Saved, s: Saved, cast=None) -> None:
        """What a New Game has nothing of. Support abilities that go off at a lower level stay off, and no more than that may
        happen: whoever is not in the ``cast`` of a story must not lose one."""
        if "lent" not in self.kept:
            return
        lost = {who: on - s.on.get(who, set()) for who, on in was.on.items() if on - s.on.get(who, set())}
        seen = (f"support abilities on: {sum(map(len, was.on.values()))} before, {sum(map(len, s.on.values()))} now"
                + "".join(f"; {name(who)} lost {len(off)} of {len(was.on[who])}" for who, off in lost.items()))
        self.ok(was.learned == s.learned, "Everybody still knows what they had learned", seen)
        self.ok(was.party == s.party, "The party is the one from before", ", ".join(map(name, s.party)))
        if cast is not None:
            self.ok(not set(lost) - set(cast), "Whoever is in no story has the same support abilities on", seen)

    def be_in(self, story, room: Room, entrance: int) -> None:
        """The same for a part that starts in a story. A story knows only a player who came from the hub, so the way back
        into it is the hub's too: *Continue*, or *Begin* if there is none."""
        if self.g.state.field_id == room.id:
            return self.be_at(room, entrance)
        _said, rows = self.open_story(story)
        self.pick(rows[0])
        self.g.wait_for(lambda s: any(lo <= s.field_id <= hi for lo, hi in story.rooms), timeout=60.0, what=f"{story.name}")
        self.g.watch_cutscene(timeout=SCENE_S)
        self.be_at(room, entrance)

    def stories(self, room: "Room | None" = None) -> tuple:
        """Open the menu of stories in a room, which is Stiltzkin's if none is named."""
        room = room or self.w.hub
        return self.talk(room, *room.place_of(room.raw["choice"][0]["npc"]))

    def called(self, story) -> str:
        """The story's row in his menu."""
        words = self.w.words_of(story)
        return flat(story.name + (words["finished"] if story.id in self.kept.get("finished", ()) else ""))

    def open_story(self, story) -> tuple:
        """Pick a story in its hub. Returns what its window says, and its rows."""
        home = self.w.home_of(story)
        self.be_at(home)
        self.stories(home)
        self.pick(self.called(story))
        return self.rows()

    def go_home(self, room: Room) -> None:
        """Talk to the moogle of the room and go home."""
        words = self.w.words
        _said, rows = self.talk(room, *room.raw["savepoint"][0]["pos"])
        self.ok(words["home"] in rows, f"The moogle in {room.name} offers to go home", rows)
        self.pick(words["home"])
        said, rows = self.rows()
        self.ok(bare(words["leave"]) in bare(said) and rows == [words["leave_yes"], words["leave_no"]], "He asks first",
                [said, *rows])
        self.pick(words["leave_yes"])
        self.arrive(self.w.hub)
        self.is_the_moogle()

    def is_the_moogle(self) -> None:
        model = self.g.state.player_model
        self.ok(model == MOOGLE, "The player is the moogle", f"model {model}")

    def scene_plays(self, room: Room, heard: list, what: str) -> None:
        said, all_of_it = room.says(), bare(" ".join(heard))
        missing = [line for line in said if bare(line) not in all_of_it]
        self.ok(not missing, f"{what} plays, all {len(said)} lines of it" if len(said) > 1 else f"{what} plays",
                f"{len(missing)} not seen, the first: {missing[0]}" if missing else "")

    def nobody_speaks(self, heard: list, what: str) -> None:
        self.ok(not heard, what, heard[:3])

    def party_is(self, saved: Saved, story, what: str) -> None:
        self.ok(saved.party == list(story.card.party), what, ", ".join(map(name, saved.party)))
        for each in (self.w.aerie, self.w.village, self.w.tale, self.w.north, self.w.south):
            self.g._log(f"  {saved.place(each)}")

    def stands_at(self, room: Room, entrance: int, what: str) -> None:
        """The player has come by a door, and stands where it leads."""
        here, there = self.where(), room.arrivals[entrance]
        self.ok(math.dist(here, there) <= ARRIVE_TOL, what,
                f"at ({here[0]:.0f}, {here[1]:.0f}), the door leads to ({there[0]}, {there[1]})")

    def is_there(self, room: Room, who: str) -> bool:
        try:
            return bool(self.somebody_at(*room.place_of(who)))
        except Stop:
            return False

    def main_menu(self, question: str) -> None:
        """A picture of the main menu."""
        self.g.open_menu()
        self.g.wait_frames(60)
        self.look(question)
        self.g.close_menu()
        self.g.wait_control(timeout=20.0)

    def lit(self, flag: int) -> bool:
        self.g.watch(flag)
        return bool(self.g.wait_for(lambda s: s.flag(flag) is not None, timeout=5.0, what=f"story flag {flag}").flag(flag))

    # ------------------------------------------------------------ the hub, first start of the game
    def the_room(self) -> None:
        w = self.w
        self.g.newgame()
        try:
            self.in_the_room(w.hub, FILM_S)
            self.ok(True, "New Game leads to the hub")
            self.arrive(w.hub)
        except Stop as err:
            self.ok(False, "New Game leads to the hub", err)
            self.be_at(w.hub)
        self.is_the_moogle()
        model = self.somebody_at(*w.hub.place_of("Stiltzkin")).get("model")
        self.ok(model == STILTZKIN, "Stiltzkin stands where the file says", f"model {model}")
        self.look("Do the moogle and Stiltzkin both stand on the floor?")
        moved = {}
        for way in ("left", "up", "right", "down"):
            before = self.where()
            self.g.walk(way, 16)
            moved[way] = round(math.dist(before, self.where()))
        self.ok(sum(m >= 60 for m in moved.values()) >= 2, "The player can walk around", moved)
        said, rows = self.stories()
        self.ok(bare(w.words["prompt"]) in bare(said)
                and rows == [self.called(w.aerie), self.called(w.village), flat(w.words["stay"])],
                "Stiltzkin offers both stories", [said, *rows])
        self.look("Can you read Stiltzkin's menu, and does it stand well?")
        self.pick(flat(w.words["stay"]))
        self.g.wait_control(timeout=20.0)

    def highgale_begins(self) -> None:
        w = self.w
        said, rows = self.open_story(w.aerie)
        self.ok(bare(w.aerie.blurb) in bare(said) and rows == [w.words["begin"], w.words["not_now"]],
                "The story's own text stands above Begin", [said, *rows])
        self.pick(w.words["begin"])
        self.scene_plays(w.lift, self.arrive(w.lift, scene_s=SCENE_S), "The first scene")
        self.main_menu("Freya and Steiner and nobody else, both at level 22, and 2,500 gil?")
        before = self.stamp()
        self.go_through(w.lift, w.cloister)
        self.in_the_room(w.cloister)
        s = self.kept["set out"] = self.saved(before)
        self.party_is(s, w.aerie, "The party is Freya and Steiner")
        for who, level in w.levels.items():
            p, knows = s.people[who], sorted(filter(None, s.knows.get(who, ())))
            self.ok(p["level"] == level, f"{name(who)} is at level {level}", p["level"])
            self.ok((p["hp"], p["mp"]) == (p["most_hp"], p["most_mp"]), f"{name(who)} has full HP and MP",
                    f"HP {p['hp']} of {p['most_hp']}, MP {p['mp']} of {p['most_mp']}")
            self.ok({*map(bare, w.learns[who])} <= {*map(bare, knows)},
                    f"{name(who)} knows {' and '.join(sorted(w.learns[who]))}", ", ".join(knows))
        self.ok(s.bag == w.bag, f"The bag holds {carries(w.bag)}", carries(s.bag))
        self.ok(s.gil == w.gil, f"There are {w.gil} gil", s.gil)

    def home_from_the_cloister(self) -> None:
        w = self.w
        if self.g.state.field_id == w.cloister.id:
            self.scene_plays(w.cloister, self.arrive(w.cloister, scene_s=SCENE_S), "The Cloister's scene")
        else:
            self.be_in(w.aerie, w.cloister, 1)
        self.go_home(w.cloister)
        self.main_menu("Zidane, alone?")

    def village_begins(self) -> None:
        w = self.w
        said, _rows = self.open_story(w.village)
        self.ok(bare(w.village.blurb) in bare(said), "The story's own text stands above Begin", said)
        was, before = self.last_save(), self.stamp()
        self.pick(w.words["begin"])
        self.text_of_the_village(self.arrive(w.square))
        s, rec = self.saved(before), w.aerie.record
        self.begins_anew(s, w.village, was)
        self.party_is(s, w.village, "At home the party was Zidane again")
        self.ok(s.flag(rec.under_way) and s.word(rec.room) == w.cloister.id,
                "The save remembers Highgale's place, the Cloister", s.place(w.aerie))
        before = self.stamp()
        self.go_through(w.square, w.inn)
        self.arrive(w.inn)
        self.party_is(self.saved(before), w.village, "The party is Zidane")
        self.go_home(w.inn)

    def text_of_the_village(self, heard: list) -> None:
        text = self.w.square.raw["on_entry"][0]["message"]
        self.ok(bare(text) in bare(" ".join(heard)), "The village begins with its text", heard)

    def highgale_goes_on(self) -> None:
        w = self.w
        _said, rows = self.open_story(w.aerie)
        self.ok(rows == [w.words[k] for k in ("continue", "start_over", "not_now")],
                "The story offers to go on, or to start over", rows)
        self.on_to_the_cloister()
        self.go_home(w.cloister)

    def on_to_the_cloister(self) -> None:
        """*Continue* in Highgale's window, which is open."""
        w, before = self.w, self.stamp()
        self.pick(w.words["continue"])
        self.nobody_speaks(self.arrive(w.cloister, scene_s=SCENE_S), "No scene plays again in the Cloister")
        self.stands_at(w.cloister, 1, "The player stands where the door from the lift leads")
        s, was = self.saved(before), self.kept.get("set out")
        self.party_is(s, w.aerie, "The party is Freya and Steiner")
        if was:
            self.as_before(was, s, "They have the levels, gear, items and gil they had")

    def village_starts_over(self) -> None:
        w = self.w
        self.be_at(w.hub)
        self.g.flag(STONE, True)                                     # something of the Village that the start has to forget
        self.open_story(w.village)
        self.pick(w.words["start_over"])
        said, rows = self.rows()
        self.ok(bare(w.words["again"]) in bare(said) and rows == [w.words["yes"], w.words["no"]], "It asks first",
                [said, *rows])
        was, before = self.last_save(), self.stamp()
        self.pick(w.words["yes"])
        self.text_of_the_village(self.arrive(w.square))
        self.begins_anew(self.saved(before), w.village, was)
        self.ok(not self.lit(STONE), "What happened in the village is forgotten", f"story flag {STONE}")
        self.ok(self.lit(MET_CORVIN), "What happened in Highgale is not", f"story flag {MET_CORVIN}")

    def village_ends(self) -> None:
        w = self.w
        self.be_in(w.village, w.square, 0)
        self.g.flag(STONE, True)
        self.warp(w.square)                                          # Reload field, with the stone back in the village
        zone = w.square.raw["cutscene"][0]["trigger"]["zone"]
        self.go(w.square, *BY_THE_SHRINE, clear_of=[zone])           # where the player comes in, the cage is above the picture
        self.look("Does the stone glow in its cage?")
        self.go(w.square, *pathfind.region_goal(w.square.floor, zone), into=True)
        self.scene_plays(w.square, self.arrive_through_a_scene(w.hub), "The ending")
        self.is_the_moogle()
        self.kept["finished"] = {w.village.id}
        _said, rows = self.stories()
        self.ok(rows[:2] == [self.called(w.aerie), self.called(w.village)], "Stiltzkin calls the village finished", rows)
        if self.called(w.village) not in rows:
            self.kept.pop("finished")
        self.pick(self.called(w.village))
        self.pick(w.words["continue"])
        self.nobody_speaks(self.arrive(w.square), "Continue leads back to the square, and no scene starts again")

    def leave_the_game_in_highgale(self) -> None:
        w = self.w
        self.be_at(w.hub)                                            # out of the square by a warp: that is a way home too
        self.kept["nonce"] = random.randint(1, 255)
        self.g.poke(NONCE, self.kept["nonce"])
        self.open_story(w.aerie)
        self.on_to_the_cloister()
        self.kept["left in Highgale"] = shutil.copyfile(self.autosave, self.report.folder / "autosave-left.dat")

    # ------------------------------------------------------------ the hub, second start of the game
    def load(self, room: Room) -> tuple:
        """The title's own *Continue*. Returns what was said on arrival, and the save as the game had it in memory."""
        before = self.stamp()
        self.choose_continue()
        return self.arrive(room, scene_s=SCENE_S), self.saved(before)

    def after_a_new_start(self) -> None:
        w = self.w
        heard, s = self.load(w.cloister)
        self.ok(s.bytes[NONCE] == self.kept["nonce"], "It is the save that this test left", s.bytes[NONCE])
        self.nobody_speaks(heard, "No scene plays again in the Cloister")
        self.party_is(s, w.aerie, "The party is Freya and Steiner")
        self.go_home(w.cloister)
        _said, rows = self.stories()
        self.ok(rows[:2] == [self.called(w.aerie), self.called(w.village)], "Stiltzkin still knows both stories", rows)
        self.pick(self.called(w.aerie))
        self.on_to_the_cloister()

    def highgale_starts_over(self) -> None:
        """The pair sets out as it did the first time: with a New Game's things, and what the first room makes of them."""
        w = self.w
        self.open_story(w.aerie)
        self.pick(w.words["start_over"])
        said, rows = self.rows()
        self.ok(bare(w.words["again"]) in bare(said) and rows == [w.words["yes"], w.words["no"]], "It asks first",
                [said, *rows])
        self.pick(w.words["yes"])
        self.scene_plays(w.lift, self.arrive(w.lift, scene_s=SCENE_S), "The first scene")
        before = self.stamp()
        self.go_through(w.lift, w.cloister)
        self.as_before(self.kept["set out"], self.saved(before), "The pair sets out with the same things as the first time")
        self.scene_plays(w.cloister, self.arrive(w.cloister, scene_s=SCENE_S), "The Cloister's scene")

    # ------------------------------------------------------------ the test room of ../own-things
    def trip(self, row: int, what: str) -> None:
        """One row of the test room's menu: its window says what was wrong on arrival."""
        room = self.w.things
        self.talk(room, *room.raw["npc"][0]["pos"])
        began = time.time()
        self.pick(room.raw["choice"][0]["options"][row]["text"])
        self.g.wait_for(lambda s: s.dialog_open and "Wrong on arrival" in s.text, timeout=240.0,
                        what="the window with the numbers")
        took, said = time.time() - began, flat(self.g.state.text)
        n = NUMBERS.search(said)
        if not n:
            raise Stop(f"The window says {said!r}. Was the room put into the game with own_things.py?")
        self.ok(not any(int(v) for v in n.groups()[:5]), f"{what}: nothing is wrong on arrival",
                "wrong: gil {}, levels {}, gear {}, items {}, HP or MP {}".format(*n.groups()[:5])
                + f". It took {took:.1f} seconds")
        if n[8]:
            self.ok(int(n[8]) == 5, "All five mistakes made on purpose are found", n[8])
        self.g.advance()
        self.g.wait_control(timeout=20.0)

    def over_the_strip(self) -> Saved:
        """Onto the room's right edge, which leads back into the room: the game saves."""
        before, room = self.stamp(), self.w.things
        self.go(room, self.where()[0], -1500.0)                      # past whoever has the menu
        self._basis(room)
        self.g.walk_to(1110.0, -1500.0, strict=False, slides=True, halt_on_transition=True)
        s = self.saved(before)
        self.arrive(room)
        return s

    def as_before(self, a: Saved, b: Saved, what: str) -> None:
        other = differences(a, b)
        self.ok(not other, what, "; ".join(other[:12]))

    def trips(self) -> None:
        w = self.w
        self.new_game_into(w.things)
        own = Saved(self.autosave)
        if "lent" in self.kept:
            self.is_the_lent(own)
        self.trip(0, "Into the story")
        self.main_menu("Freya and Steiner at level 22, and 2,500 gil?")
        self.trip(1, "Home again")
        self.trip(2, "Sixty trips")
        s = self.over_the_strip()
        self.as_before(own, s, "After all of them the save holds what it held before")
        self.still_theirs(own, s)
        self.trip(0, "Into the story once more")
        s = self.over_the_strip()
        levels = [s.people[who]["level"] for who in w.levels]
        self.ok(s.gil == w.gil and levels == [*w.levels.values()],
                f"In the story there are {w.gil} gil, and {' and '.join(map(name, w.levels))} have the story's level",
                f"gil {s.gil}, levels {levels}")
        self.kept["left in the story"] = own

    def trips_after_a_new_start(self) -> None:
        self.load(self.w.things)
        self.trip(1, "Home again")
        own = self.kept["left in the story"]
        s = self.over_the_strip()
        self.as_before(own, s, "The save holds what it held before the test room")
        self.still_theirs(own, s)


    # ------------------------------------------------------------ the test town of ../test-town
    def story_point_is(self, n: int, what: str) -> None:
        self.ok(self.g.state.scenario == n, what, f"story point {self.g.state.scenario}")

    def into_the_town(self) -> None:
        """New Game leads wherever it does in this game, and a warp from there into the square."""
        w = self.w
        self.new_game_into(w.town)
        _said, rows = self.stories(w.town)
        self.ok(rows == [self.called(w.tale), flat(w.town_words["original_game"]), flat(w.town_words["stay"])],
                "The keeper offers the tale and the original game", rows)
        self.look("The square of the test town: do both stand on the floor, and can you read the menu?")
        self.pick(flat(w.town_words["stay"]))
        self.g.wait_control(timeout=20.0)
        self.go_through(w.town, w.town_inn)
        self.arrive(w.town_inn)
        self.stands_at(w.town_inn, 1, "The door leads into the inn")
        self.ok(not self.is_there(w.town_inn, "guest"), "Nobody waits for the end of the tale yet")
        self.go_through(w.town_inn, w.town)
        self.arrive(w.town)
        self.stands_at(w.town, 1, "The door leads back into the square")

    def out_of_the_tale_into_the_inn(self) -> None:
        w, tale, rec = self.w, self.w.tale, self.w.tale.record
        self.be_at(w.town)
        own = self.g.state.scenario
        _said, rows = self.open_story(tale)
        self.pick(rows[0])
        self.arrive(w.road)
        self.story_point_is(tale.card.scenario, "The tale begins, at its own story point")
        before = self.stamp()
        self.go_through(w.road, w.hut)
        self.arrive(w.hut)
        self.party_is(self.saved(before), tale, "The party is Zidane and Vivi")
        self.go_through(w.hut, w.town_inn)
        self.arrive(w.town_inn)
        self.story_point_is(own, "Whoever gets into the inn out of the tale is home: the story point is the hub's again")
        before = self.stamp()
        self.go_through(w.town_inn, w.town)
        self.arrive(w.town)
        s = self.saved(before)
        self.ok(s.party == [people.resolve_member("zidane")], "The party is Zidane alone", ", ".join(map(name, s.party)))
        self.ok(s.flag(rec.under_way) and (s.word(rec.room), s.word(rec.entrance)) == (w.hut.id, 1),
                "The save remembers the tale's place, the hut", s.place(tale))

    def the_tale_goes_on_from_the_inn(self) -> None:
        w, tale = self.w, self.w.tale
        self.be_at(w.town_inn, 1)
        _said, rows = self.stories(w.town_inn)
        self.ok(rows == [self.called(tale), flat(w.town_words["stay"])], "The innkeeper offers the tale too", rows)
        self.pick(self.called(tale))
        _said, rows = self.rows()
        self.ok(rows == [w.town_words[k] for k in ("continue", "start_over", "not_now")],
                "The tale offers to go on, or to start over", rows)
        self.pick(w.town_words["continue"])
        self.arrive(w.hut)
        self.stands_at(w.hut, 1, "The player stands in the hut, where the door from the road leads")
        self.story_point_is(tale.card.scenario, "The story point is the tale's")

    def the_tale_ends(self) -> None:
        w, tale = self.w, self.w.tale
        self.be_in(tale, w.hut, 1)
        self.go_through(w.hut, w.town)
        self.arrive(w.town)
        self.kept["finished"] = {*self.kept.get("finished", ()), tale.id}
        _said, rows = self.stories(w.town)
        self.ok(rows[0] == self.called(tale), "The keeper calls the tale finished", rows)
        if self.called(tale) not in rows:
            self.kept["finished"].discard(tale.id)
        self.pick(rows[-1])
        self.g.wait_control(timeout=20.0)
        self.go_through(w.town, w.town_inn)
        self.arrive(w.town_inn)
        self.ok(self.is_there(w.town_inn, "guest"), "Somebody who waited for the end of the tale is in the inn now")
        self.look("The inn of the test town: are there two people besides the player?")

    def the_original_game(self) -> None:
        """The last part: nothing leads back from there."""
        w = self.w
        self.be_at(w.town)
        self.g.flag(LEFT_OVER, True)
        self.stories(w.town)
        self.pick(flat(w.town_words["original_game"]))
        said, rows = self.rows()
        self.ok(bare(w.town_words["original"]) in bare(said) and rows == [w.town_words["begin"], w.town_words["not_now"]], "It asks first",
                [said, *rows])
        self.pick(w.town_words["begin"])
        if self.ok(self.comes(ORIGINAL_ROOM), f"The original game begins, in field {ORIGINAL_ROOM}",
                   f"field {self.g.state.field_id} ({self.g.state.ui_state})"):
            self.ok(not self.lit(LEFT_OVER), "What an earlier game left in the save is forgotten", f"story flag {LEFT_OVER}")
            self.g._sleep_alive(OPENING_S)
            self.look("Is this how the original game begins, with Zidane in the dark on board of the theater ship?")


    # ------------------------------------------------------------ the hall of ../test-things: own things for each story
    def leave_by(self, room: Room, to: Room) -> Saved:
        """Through a door. Returns the save as the game had it on the way: what the player carried then."""
        self.be_at(room)
        before = self.stamp()
        self.go_through(room, to)
        s = self.saved(before)
        self.arrive(to)
        return s

    def into(self, story, *rows) -> Saved:
        """Pick a story in the hall, and then the ``rows`` of its window. Returns the save on arrival, before its first room
        gives anything."""
        room = self.w.up if story is self.w.north else self.w.down
        self.be_at(self.w.hall)
        self.stories(self.w.hall)
        before = self.stamp()
        self.pick(self.called(story))
        for row in rows:
            before = self.stamp()
            self.pick(self.w.hall_words[row])
        s = self.saved(before)
        self.arrive(room)
        return s

    def has(self, s: Saved, room: Room, what: str) -> None:
        """What a room gives is there: levels, weapons, gil and items."""
        gives, other = self.w.gives(room), []
        for who, n in gives["levels"].items():
            if s.people[who]["level"] != n:
                other.append(f"{name(who)} is at level {s.people[who]['level']}, not {n}")
        for who, n in gives["weapons"].items():
            if s.people[who]["gear"][0] != n:
                other.append(f"{name(who)} has {items.name_of(s.people[who]['gear'][0])}, not {items.name_of(n)}")
        if s.gil != gives["gil"]:
            other.append(f"{s.gil} gil, not {gives['gil']}")
        other += [f"{s.bag.get(i, 0)} {items.name_of(i)}, not {n}" for i, n in gives["bag"].items() if s.bag.get(i, 0) != n]
        self.ok(not other, what, "; ".join(other))

    def last_save(self) -> "Saved | None":
        return Saved(self.autosave) if self.autosave.is_file() else None

    def begins_anew(self, s: Saved, story, was: "Saved | None") -> None:
        """A story begins with the things of a New Game, and nobody else is touched. ``was`` = the save before it, if there is one.
        The Moonstones in the bag are the save's and not a story's."""
        other, stones = [] if s.gil == kept_things.GIL else [f"{s.gil} gil"], was.bag.get(kept_things.MOONSTONE, 0) if was else 0
        if s.keys:
            other.append(f"{len(s.keys)} key items")
        if s.bag != {**kept_things.BAG, **({kept_things.MOONSTONE: stones} if stones else {})}:
            other.append(f"the bag holds {carries(s.bag)}")
        for who in story.card.party:
            p = s.people[who]
            if (p["level"], p["exp"], p["gear"]) != (1, 0, list(kept_things.GEAR_OF[who])):
                other.append(f"{name(who)} has level {p['level']}, experience {p['exp']}, gear {p['gear']}")
            if (p["hp"], p["mp"]) != (p["most_hp"], p["most_mp"]):
                other.append(f"{name(who)} has {p['hp']} of {p['most_hp']} HP, {p['mp']} of {p['most_mp']} MP")
        self.ok(not other, f"{story.name} begins with the levels, gear, items and gil of a New Game", "; ".join(other))
        if was is None:
            return
        other = [name(who) for who, p in was.people.items() if who not in story.card.party and p != s.people.get(who)]
        self.ok(not other, "Whoever is not in it is as before", ", ".join(other))

    def in_the_stories(self) -> set:
        return {*self.w.north.card.party, *self.w.south.card.party}

    def the_hall(self) -> None:
        w, lent = self.w, "lent" in self.kept
        if lent:                                                     # they have things of their own: the hall gives none
            self.g.wait_for(lambda s: s.ui_state in ("Title", "FieldHUD"), timeout=180.0, what="the title screen")
            self.load_the_lent()
            self.g.flag(w.hall.raw["on_entry"][0]["flag"], True)
        self.new_game_into(w.hall)
        said, rows = self.stories(w.hall)
        self.ok(rows == [self.called(w.north), self.called(w.south), flat(w.hall_words["stay"])], "The keeper offers both stories", rows)
        self.pick(flat(w.hall_words["stay"]))
        self.g.wait_control(timeout=20.0)
        own = self.leave_by(w.hall, w.things)
        if lent:
            self.is_the_lent(own)
        else:
            self.has(own, w.hall, "The player has what the hall gives, to tell their own things by")
        self.kept["own"] = own

    def the_north_begins(self) -> None:
        w = self.w
        s = self.into(w.north)
        self.begins_anew(s, w.north, self.kept["own"])
        north = self.kept["north"] = self.leave_by(w.up, w.hall)
        self.party_is(north, w.north, "The party is Zidane and Steiner")
        self.has(north, w.up, "Then its first room gives what it has for them")
        self.main_menu("900 gil? Zidane is at level 15 if he is in the party: at home the player has with them what they had in "
                       "the story.")

    def the_south_begins(self) -> None:
        w = self.w
        self.begins_anew(self.into(w.south), w.south, self.kept["north"])
        self.kept["south"] = self.leave_by(w.down, w.hall)

    def the_north_goes_on(self) -> None:
        w = self.w
        self.as_before(self.kept["north"], self.into(w.north, "continue"), "The north has the things that were left there")
        home = self.leave_by(w.up, w.hall)
        self.as_before(self.kept["north"], home, "Coming home changes nothing")

    def out_of_the_hall(self) -> None:
        w = self.w
        s = self.leave_by(w.hall, w.things)
        self.as_before(self.kept["own"], s, "At the door out of the hub the player has their own things again")
        self.still_theirs(self.kept["own"], s, self.in_the_stories())
        if "lent" in self.kept:
            self.main_menu("Is this the party of your save, with its own levels, HP and gil?")
        self.as_before(self.kept["south"], self.into(w.south, "continue"), "The south has the things that were left there")
        self.kept["left in the south"] = True

    def the_hall_after_a_new_start(self) -> None:
        w = self.w
        _heard, s = self.load(w.down)
        self.as_before(self.kept["south"], s, "The save has the things of the south")
        self.leave_by(w.down, w.hall)
        self.as_before(self.kept["north"], self.into(w.north, "continue"), "The north still has the things that were left there")
        self.leave_by(w.up, w.hall)
        s = self.leave_by(w.hall, w.things)
        self.as_before(self.kept["own"], s, "And the player gets their own at the door out")
        self.still_theirs(self.kept["own"], s, self.in_the_stories())

    def the_north_starts_over(self) -> None:
        w = self.w
        self.be_at(w.hall)
        self.stories(w.hall)
        self.pick(self.called(w.north))
        self.pick(w.hall_words["start_over"])
        said, rows = self.rows()
        self.ok(bare(w.hall_words["again"]) in bare(said) and rows == [w.hall_words["yes"], w.hall_words["no"]],
                "It says that everything in it will be lost", [said, *rows])
        before = self.stamp()
        self.pick(w.hall_words["yes"])
        s = self.saved(before)
        self.arrive(w.up)
        self.begins_anew(s, w.north, self.kept["own"])
        self.has(self.leave_by(w.up, w.hall), w.up, "And its first room gives everything once more")


# ---------------------------------------------------------------- what is played, and in which start of the game
#: (the number in README.md's list, what it is about, the part, what an earlier part has to have left for it)
HUB = [[("1", "The hub's room", "the_room", ""),
        ("2", "Highgale Heights, Begin", "highgale_begins", ""),
        ("3", "The Cloister, the moogle, Go home", "home_from_the_cloister", ""),
        ("4", "Black Lantern Village, Begin, and home from the inn", "village_begins", ""),
        ("5", "Highgale Heights, Continue", "highgale_goes_on", ""),
        ("6", "Black Lantern Village, Start over", "village_starts_over", ""),
        ("8", "The end of Black Lantern Village", "village_ends", ""),
        ("9", "Highgale Heights, Start over", "highgale_starts_over", "set out"),
        ("7a", "Back into Highgale, and leave the game there", "leave_the_game_in_highgale", "")],
       [("7b", "Start the game again and load: Go home and Continue still work", "after_a_new_start", "left in Highgale")]]
OWN_THINGS = [[("A", "The test room: own things for each story", "trips", "")],
              [("B", "The test room after a new start of the game", "trips_after_a_new_start", "left in the story")]]
THE_TOWN = [[("T1", "The test town: a square, an inn, and the door between them", "into_the_town", ""),
             ("T2", "The tale begins, and a door of it leads into the inn", "out_of_the_tale_into_the_inn", ""),
             ("T3", "The tale goes on, from the inn", "the_tale_goes_on_from_the_inn", ""),
             ("T4", "The tale ends, and somebody has waited for it", "the_tale_ends", ""),
             ("T5", "The original game, from the menu", "the_original_game", "")]]
THE_HALL = [[("O1", "The hall of two stories, and what the player has", "the_hall", ""),
             ("O2", "The north begins, with things of its own", "the_north_begins", "own"),
             ("O3", "The south begins, with others", "the_south_begins", "north"),
             ("O4", "The north goes on with what was left there", "the_north_goes_on", "south"),
             ("O5", "The door out of the hub, and the south goes on", "out_of_the_hall", "south")],
            [("O6", "After a new start of the game", "the_hall_after_a_new_start", "left in the south"),
             ("O7", "The north, Start over", "the_north_starts_over", "left in the south")]]
NOT_LEFT = "An earlier part did not leave the game where this one starts."


def starts_of(only: str) -> list:
    """The parts, a list for each start of the game."""
    of = {"hub": HUB, "things": OWN_THINGS, "town": THE_TOWN, "own": THE_HALL}
    return of[only] if only else [HUB[0], HUB[1] + OWN_THINGS[0], OWN_THINGS[1], *THE_TOWN]


def play(world: World, report: Report, only: str, open_game, lent=None) -> bool:
    """Play all of it. ``open_game(n)`` = the harness's Session for the ``n``-th start of the game. ``lent`` = the player's save
    to begin with, as :func:`lend` wants it."""
    kept: dict = {}
    starts, no_game = [list(parts) for parts in starts_of(only)], ""
    try:
        for n, todo in enumerate(starts, 1):
            if no_game or all(needs and needs not in kept for *_part, needs in todo):
                why = no_game or NOT_LEFT                            # nothing to start the game for
            else:
                why, opened = "", False
                try:
                    session = open_game(n)
                    if n == 1 and lent:                              # the title looks for a save as soon as it is there
                        sandbox = session.channel.dir / "save"
                        put_away(sandbox, report.folder / "saves-of-an-earlier-run")
                        kept["lent"] = Saved(shutil.copyfile(lend(*lent, sandbox), report.folder / "your-save.dat"))
                    with session as g:
                        opened, report.g, test = True, g, HubTest(g, report, world, kept)
                        if n == 1 and not lent:
                            put_away(test.autosave.parent, report.folder / "saves-of-an-earlier-run")
                        while todo:
                            no, title, part, needs = todo.pop(0)
                            gone = g.proc is not None and g.proc.poll() is not None
                            report.part(no, title, getattr(test, part), needs="The game has closed." if gone else
                                        NOT_LEFT if needs and needs not in kept else "")
                except HarnessError as err:
                    print(f"\n!! {err}")
                    why = str(err)
                    no_game = "" if opened else why                  # it can't be started: once is enough to know
            for no, title, *_part in todo:
                report.part(no, title, None, needs=why)
            todo.clear()
            report.write()
    except KeyboardInterrupt:
        print("\nStopped by hand.", file=sys.stderr)
        for no, title, *_part in [p for todo in starts for p in todo]:
            report.part(no, title, None, needs="The test was stopped by hand.")
    return report.right


def put_away(sandbox: Path, to: Path) -> None:
    """What an earlier run left in the harness's own save folder must never be what Continue loads."""
    for old in sorted(sandbox.glob("SavedData_ww*.dat")):
        to.mkdir(parents=True, exist_ok=True)
        shutil.move(str(old), str(to / old.name))


def lend(main: Path, block: int, sandbox: Path) -> Path:
    """Copy one of the player's saves into the harness's own save folder, as the autosave there: that is what the title's
    *Continue* loads. The player's files are only read. Returns Memoria's half of the copy."""
    data = saves.FF9Save.load(main)
    extra = Path(saves.extra_file_path(main, block))
    if not data.is_save_block(data._decrypt_block(block)) or not extra.is_file():
        raise HarnessError(f"There is no save in that place of {main}, or Memoria's own file for it is missing ({extra.name}).")
    (at, end), (to, to_end) = data._block_span(block), data._block_span(0)
    data.data[to:to_end] = data.data[at:end]
    sandbox.mkdir(parents=True, exist_ok=True)
    data.write(sandbox / "SavedData_ww.dat")
    return Path(shutil.copyfile(extra, saves.extra_file_path(sandbox / "SavedData_ww.dat", 0)))


def no_way_back(game: Path, main: Path, block: int) -> str:
    """Why *Continue* could not lead back to where that save was made, or "". A room that is no longer in the game is a black
    screen for good, and that says nothing about the hub."""
    data = saves.FF9Save.load(main)
    told = data._decrypt_block(block)
    if not data.is_save_block(told):
        return f"There is no save in that place of {main}."
    if told[MODE_AT] != IN_A_ROOM:
        return "That save was not made in a room (on the world map, perhaps). Take one from a save point in a room."
    room = int.from_bytes(told[ROOM_AT:ROOM_AT + 2], "little", signed=True)
    if room in stock_field_ids() or any(room == fid for _patch, rows in scan_registrations(game) for fid, _name in rows):
        return ""
    return (f"That save was made in room {room}, which is not in the game now. Continue would end on a black screen. Take "
            f"another save.")


def which_save(text: str) -> int:
    """``2/0`` -> its place in the save file."""
    m = re.fullmatch(r"(\d)/(\d\d?)", text)
    if not m or int(m[2]) >= saves.SAVE_COUNT:
        raise argparse.ArgumentTypeError("a slot from 0 to 9 and a save from 0 to 14, such as 2/0")
    return saves.block_index(int(m[1]), int(m[2]))


# ---------------------------------------------------------------- the command
def in_the_way(game: Path, world: World, only: str) -> list:
    """Why the test can't start. Reads the rooms out of the game on the way."""
    out = []
    ini = read_memoria_ini(game / "Memoria.ini", {"SaveFile": None}) or {}
    for key in ("DisableAutoSave", "AutoSaveOnlyAtMoogle"):
        if str(ini.get("SaveFile", {}).get(key, "0")).lower() in ("1", "true"):
            out.append(f"Memoria.ini has {key} = 1 under [SaveFile]. This test reads the save that the game writes on "
                       f"entering a room, so that has to be 0 while it runs.")
    listed = {fid for _patch, rows in scan_registrations(game) for fid, _name in rows}
    for which in NEEDS.get(only, (only,)) if only else ALL:
        lost = []
        for room in world.rooms(which):
            try:
                room.look_up(game)
                there = room.id in listed
            except Stop:
                there = False
            if not there:
                lost.append(f"{room.name} ({room.id})")
        if lost:
            out.append(f"Not in the game: {', '.join(lost)}. With --deploy this command puts {CALLED[which]} there first.")
    return out


def what_is_played(world: World, only: str) -> str:
    """Which mod folders the rooms come from, and when they were built. The date is the scripts' own: the one a folder has
    (.ff9build.json) stays the same when a single room is put into it."""
    made: dict = {}
    for room in world.rooms(only):
        made.setdefault(room.mod, []).append(room)
    return "; ".join(f"{', '.join(r.name for r in rooms)} from {mod.name}, built "
                     f"{datetime.datetime.fromtimestamp(min(r.built for r in rooms)):%Y-%m-%d %H:%M}"
                     for mod, rooms in made.items())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--deploy", action="store_true", help="first put the hub, its stories, the test room and the test town into "
                    "the game, as their READMEs say. New Game then leads to the hub until you take it out again")
    ap.add_argument("--only", choices=tuple(CALLED), default="",
                    help="play only the hub, only the test room of ../own-things, only the test town of ../test-town, or the hall "
                    "of ../test-things, which is not among the rest")
    ap.add_argument("--save", type=which_save, metavar="SLOT/SAVE", help="with --only own or --only things: begin with a copy of "
                    "this save of yours in the place of a New Game. `ff9mapkit save-edit <SavedData_ww.dat> --list` shows them")
    ap.add_argument("--game", default=None, help="the game's folder (found by itself)")
    args = ap.parse_args(argv)
    if args.save is not None and args.only not in ("own", "things"):
        ap.error("--save goes with --only own or --only things")
    for stream in (sys.stdout, sys.stderr):                          # a sign that the console lacks is no reason to stop
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    refusals, notes = bench_blockers()
    for n in notes:
        print(f"note: {n}")
    if refusals:
        print(refuse_message(refusals), file=sys.stderr)
        return 2
    if ff9_pids():
        print("The game is running. Close it, and its launcher too, then start this again.", file=sys.stderr)
        return 2
    try:
        game = find_game_path(args.game)
    except ConfigError as err:
        print(err, file=sys.stderr)
        return 2
    for which in (NEEDS.get(args.only, (args.only,)) if args.only else ALL) if args.deploy else ():
        print(f"== putting {CALLED[which]} into the game")
        if subprocess.run([sys.executable, *map(str, DEPLOYS[which])], cwd=REPO).returncode:
            print("\nThat did not go through, so nothing was played. In a new worktree, first run "
                  "`py -m ff9mapkit extract-templates` in ff9mapkit/.", file=sys.stderr)
            return 2
    world = World()                                                  # after the deploy, which may move somebody onto the floor
    if why := in_the_way(game, world, args.only):
        print("The test can't start:\n- " + "\n- ".join(why), file=sys.stderr)
        return 2
    lent = None
    if args.save is not None:
        lent = (Path(saves.default_save_dir() or "") / "SavedData_ww.dat", args.save)
        if not lent[0].is_file():
            print("The game's own save folder was not found.", file=sys.stderr)
            return 2
        if why := no_way_back(game, *lent):
            print(why, file=sys.stderr)
            return 2
    now = datetime.datetime.now()
    report = Report(RUNS / f"{now:%Y%m%d-%H%M%S}-hub", f"The hub, played in the game on {now:%Y-%m-%d at %H:%M}",
                    what_is_played(world, args.only))
    print(f"The game starts now, {len(starts_of(args.only))} times in all. Please leave it alone until this says it is done.")
    play(world, report, args.only, lambda n: Session(label=f"hub-{n}", game_path=game, run_dir=report.folder / f"start-{n}"),
         lent)
    page = report.write()
    print(f"\n{'-' * 80}\n{report.text()}\n\nDone. The report with the pictures: {page}")
    webbrowser.open(page.as_uri())
    return 0 if report.right else 1


if __name__ == "__main__":
    raise SystemExit(main())
