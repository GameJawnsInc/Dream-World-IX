"""Plays the hub in the game and writes a report. It takes about twenty minutes, and nobody has to touch the game.

    py studies/story-hub/play_hub.py --deploy          puts the hub and the test room into the game first, then plays them
    py studies/story-hub/play_hub.py                   plays what is in the game

It goes through the list "What to try, in this order" of README.md with the test harness (ff9mapkit/docs/TEST_HARNESS.md):
New Game, both stories, the way home, Continue, Start over, the ending, and a second start of the game. Then it plays the test
room of ../own-things, with a third start. ``--only hub`` and ``--only things`` play one of the two.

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

from hubplayer import (ARRIVE_TOL, FILM_S, REPO, SCENE_S, HarnessError, Player, Report, Room, Saved, Stop,   # noqa: E402
                       bare, carries, differences, flat)
from ff9mapkit import items, journey, stamp                                                        # noqa: E402
from ff9mapkit.config import ConfigError, find_game_path                                           # noqa: E402
from ff9mapkit.content import party as people, pathfind                                            # noqa: E402
from harness import Session, ff9_pids                                                              # noqa: E402
from harness.artifacts import read_memoria_ini                                                     # noqa: E402
from harness.benchguard import bench_blockers, refuse_message                                      # noqa: E402
from harness.session import RUNS, scan_registrations                                               # noqa: E402

STUDIES = REPO / "studies"
JOURNEYS = STUDIES / "journeys.toml"
AERIE, VILLAGE = STUDIES / "aerie-campaign", STUDIES / "village-cave-campaign"
THINGS = STUDIES / "own-things" / "own_things.field.toml"
CALLED = {"hub": "the hub and its stories", "things": "the test room"}
DEPLOYS = {"hub": [REPO / "tools" / "deploy_journey.py", JOURNEYS, "--single-folder", "--newgame", "hub", "--apply"],
           "things": [STUDIES / "own-things" / "own_things.py"]}

TITLE_S = 12.0                                   # the title shows while the game is still loading
MOOGLE, STILTZKIN = 220, 212                     # the models of the hub's room
MET_CORVIN, STONE = 10557, 8803                  # story flags: a Highgale scene has played; the Village has its stone back
NONCE = 1990                                     # a byte of the save that nothing uses (../persistent-tables has it too)
NUMBERS = re.compile(r"gil (\d+), levels (\d+), gear (\d+), items (\d+), HP or MP (\d+)\. Abilities on: (\d+), now (\d+)\."
                     r"(?: Of 5 mistakes made on purpose, (\d+) were found\.)?")


def name(who: int) -> str:
    return people.CHAR_OLD_INDEX.get(who, f"person {who}")


class World:
    """The hub, its two stories, the rooms that the way goes through, and what the party sets out with."""

    def __init__(self):
        home = journey.home_of(journey.load_journeys(JOURNEYS))
        self.words, (self.aerie, self.village) = home.words, home.stories
        self.hub = Room(STUDIES / "story-hub" / "story_hub.field.toml")
        self.lift, self.cloister = (Room(AERIE / n / f"{n.lower()}.field.toml") for n in ("HG_LIFT", "HG_CLOISTER"))
        self.square, self.inn = (Room(VILLAGE / n / f"{n.lower()}.field.toml") for n in ("HM_SQUARE", "HM_INN"))
        self.things = Room(THINGS)
        first = self.lift.raw["on_entry"][0]
        self.levels = {people.resolve_member(who): n for who, n in first["levels"].items()}
        self.learns = {people.resolve_member(who): set(known) for who, known in first["learn"].items()}
        self.bag, self.gil = {items.resolve(i): n for i, n in first["items"]}, first["gil"]

    def rooms(self, only: str) -> list:
        hub = [self.hub, self.lift, self.cloister, self.square, self.inn]
        return {"hub": hub, "things": [self.things], "": [*hub, self.things]}[only]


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

    def stories(self) -> tuple:
        """Open Stiltzkin's menu."""
        return self.talk(self.w.hub, *self.stiltzkin)

    @property
    def stiltzkin(self) -> tuple:
        return next(tuple(n["pos"]) for n in self.w.hub.raw["npc"] if n["name"] == "Stiltzkin")

    def called(self, story) -> str:
        """The story's row in his menu."""
        return flat(story.name + (self.w.words["finished"] if story.id in self.kept.get("finished", ()) else ""))

    def open_story(self, story) -> tuple:
        """Pick a story in the hub. Returns what its window says, and its rows."""
        self.be_at(self.w.hub)
        self.stories()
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
        self.g._log(f"  {saved.place(self.w.aerie)}")
        self.g._log(f"  {saved.place(self.w.village)}")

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
        model = self.somebody_at(*self.stiltzkin).get("model")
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
        before = self.stamp()
        self.pick(w.words["begin"])
        self.text_of_the_village(self.arrive(w.square))
        s, rec = self.saved(before), w.aerie.record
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
        here, there = self.where(), w.cloister.arrivals[1]
        self.ok(math.dist(here, there) <= ARRIVE_TOL, "The player stands where the door from the lift leads",
                f"at ({here[0]:.0f}, {here[1]:.0f}), the door leads to ({there[0]}, {there[1]})")
        s, was = self.saved(before), self.kept.get("set out")
        self.party_is(s, w.aerie, "The party is Freya and Steiner")
        if was:
            other = [f"{name(who)} {k} {was.people[who][k]} -> {s.people[who][k]}" for who in w.levels
                     for k in ("level", "exp", "gear") if was.people[who][k] != s.people[who][k]]
            self.ok(not other, "They have the levels and the gear they had", "; ".join(other))

    def village_starts_over(self) -> None:
        w = self.w
        self.be_at(w.hub)
        self.g.flag(STONE, True)                                     # something of the Village that the start has to forget
        self.open_story(w.village)
        self.pick(w.words["start_over"])
        said, rows = self.rows()
        self.ok(bare(w.words["again"]) in bare(said) and rows == [w.words["yes"], w.words["no"]], "It asks first",
                [said, *rows])
        self.pick(w.words["yes"])
        self.text_of_the_village(self.arrive(w.square))
        self.ok(not self.lit(STONE), "What happened in the village is forgotten", f"story flag {STONE}")
        self.ok(self.lit(MET_CORVIN), "What happened in Highgale is not", f"story flag {MET_CORVIN}")

    def village_ends(self) -> None:
        w = self.w
        self.be_in(w.village, w.square, 0)
        self.g.flag(STONE, True)
        self.warp(w.square)                                          # Reload field, with the stone back in the village
        self.look("Does the stone glow in its cage?")
        self.go(w.square, *pathfind.region_goal(w.square.floor, w.square.raw["cutscene"][0]["trigger"]["zone"]), into=True)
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
        self.g.wait_for(lambda s: s.ui_state == "Title", timeout=120.0, what="the title screen")
        self.g._sleep_alive(TITLE_S)
        before = self.stamp()
        self.g.press("confirm")
        self.g.wait_for(lambda s: s.ui_state == "FieldHUD" and s.field_id > 0, timeout=90.0, what="Continue to load the save")
        self.g._booted_once = True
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
        st = self.g.wait_for(lambda s: s.ui_state in ("Title", "FieldHUD"), timeout=180.0, what="the title screen")
        if st.ui_state == "Title":
            self.g.newgame()
        self.warp(w.things, 0)
        own = Saved(self.autosave)
        self.trip(0, "Into the story")
        self.main_menu("Freya and Steiner at level 22, and 2,500 gil?")
        self.trip(1, "Home again")
        self.trip(2, "Sixty trips")
        self.as_before(own, self.over_the_strip(), "After all of them the save holds what it held before")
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
        self.as_before(own, self.over_the_strip(), "The save holds what it held before the test room")


# ---------------------------------------------------------------- what is played, and in which start of the game
#: (the number in README.md's list, what it is about, the part, what an earlier part has to have left for it)
HUB = [[("1", "The hub's room", "the_room", ""),
        ("2", "Highgale Heights, Begin", "highgale_begins", ""),
        ("3", "The Cloister, the moogle, Go home", "home_from_the_cloister", ""),
        ("4", "Black Lantern Village, Begin, and home from the inn", "village_begins", ""),
        ("5", "Highgale Heights, Continue", "highgale_goes_on", ""),
        ("6", "Black Lantern Village, Start over", "village_starts_over", ""),
        ("8", "The end of Black Lantern Village", "village_ends", ""),
        ("7a", "Back into Highgale, and leave the game there", "leave_the_game_in_highgale", "")],
       [("7b", "Start the game again and load: Go home and Continue still work", "after_a_new_start", "left in Highgale")]]
OWN_THINGS = [[("A", "The test room: own things for each story", "trips", "")],
              [("B", "The test room after a new start of the game", "trips_after_a_new_start", "left in the story")]]
NOT_LEFT = "An earlier part did not leave the game where this one starts."


def starts_of(only: str) -> list:
    """The parts, a list for each start of the game."""
    return {"hub": HUB, "things": OWN_THINGS, "": [HUB[0], HUB[1] + OWN_THINGS[0], OWN_THINGS[1]]}[only]


def play(world: World, report: Report, only: str, open_game) -> bool:
    """Play all of it. ``open_game(n)`` = the harness's Session for the ``n``-th start of the game."""
    kept: dict = {}
    starts, no_game = [list(parts) for parts in starts_of(only)], ""
    try:
        for n, todo in enumerate(starts, 1):
            if no_game or all(needs and needs not in kept for *_part, needs in todo):
                why = no_game or NOT_LEFT                            # nothing to start the game for
            else:
                why, opened = "", False
                try:
                    with open_game(n) as g:
                        opened, report.g, test = True, g, HubTest(g, report, world, kept)
                        if n == 1:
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
    for which in [only] if only else CALLED:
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
    """Which mod folders the rooms come from, and when those were built."""
    made: dict = {}
    for room in world.rooms(only):
        made.setdefault(room.mod, []).append(room.name)
    return "; ".join(f"{', '.join(rooms)} from {mod.name}, built {(stamp.read(mod) or {}).get('built_utc', '(no date)')}"
                     for mod, rooms in made.items())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--deploy", action="store_true", help="first put the hub, its stories and the test room into the game, as "
                    "their READMEs say. New Game then leads to the hub until you take it out again")
    ap.add_argument("--only", choices=tuple(CALLED), default="",
                    help="play only the hub, or only the test room of ../own-things")
    ap.add_argument("--game", default=None, help="the game's folder (found by itself)")
    args = ap.parse_args(argv)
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
    for which in ([args.only] if args.only else CALLED) if args.deploy else ():
        print(f"== putting {CALLED[which]} into the game")
        if subprocess.run([sys.executable, *map(str, DEPLOYS[which])], cwd=REPO).returncode:
            print("\nThat did not go through, so nothing was played. In a new worktree, first run "
                  "`py -m ff9mapkit extract-templates` in ff9mapkit/.", file=sys.stderr)
            return 2
    world = World()                                                  # after the deploy, which may move somebody onto the floor
    if why := in_the_way(game, world, args.only):
        print("The test can't start:\n- " + "\n- ".join(why), file=sys.stderr)
        return 2
    now = datetime.datetime.now()
    report = Report(RUNS / f"{now:%Y%m%d-%H%M%S}-hub", f"The hub, played in the game on {now:%Y-%m-%d at %H:%M}",
                    what_is_played(world, args.only))
    print(f"The game starts now, {len(starts_of(args.only))} times in all. Please leave it alone until this says it is done.")
    play(world, report, args.only, lambda n: Session(label=f"hub-{n}", game_path=game, run_dir=report.folder / f"start-{n}"))
    page = report.write()
    print(f"\n{'-' * 80}\n{report.text()}\n\nDone. The report with the pictures: {page}")
    webbrowser.open(page.as_uri())
    return 0 if report.right else 1


if __name__ == "__main__":
    raise SystemExit(main())
