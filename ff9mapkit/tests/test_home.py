"""The hub as a home (ff9mapkit.home): the scripts of a hub and its stories, played through on one save."""
import struct

import pytest

from ff9mapkit import eblint, flags, home
from ff9mapkit.content import choice

from ._playthrough import Game

HUB = 31690
ZIDANE, VIVI, GARNET, STEINER, FREYA = range(5)
CUSTOM = 13                                          # a character the kit adds has their own number
OTHER_FLAG = 8712                                    # a flag of the campaign lane no story here has


def _story(number, **kw) -> home.Story:
    """Story ``number``: rooms 30100, 30101, 30102 for the first one, and a hundred flags of its own."""
    first = 30000 + 100 * number
    kw = {"id": f"s{number}", "name": f"Story {number}", "entry": first, "rooms": ((first, first + 2),),
          "clears": home.Clears(spans=((_flag(number), _flag(number, 99)),)), **kw}
    return home.Story(number, **kw)


def _flag(number, k=0) -> int:
    return 9000 + 1000 * number + k


HIGHGALE = _story(1, name="Highgale", blurb="Two knights, one lift.",
                  card=home.Card(party=(FREYA, STEINER), scenario=300, flags=((_flag(1, 5), 1),), words=((1200, 77),)))
VILLAGE = _story(2, name="Village", card=home.Card(party=(ZIDANE, VIVI, GARNET, CUSTOM)))
DALI = _story(3, name="Dali", resume=False, slice=True, card=home.Card(party=(ZIDANE, VIVI), scenario=2600),
              clears=home.Clears(spans=(home.GAME_FLAGS, (_flag(3), _flag(3, 99)))))


class Home(Game):
    """A hub and three rooms per story, with each Main_Init as the build puts it together."""

    def __init__(self, *stories, adopt=None, hub=True):
        super().__init__()
        self.stories = stories
        rows, bodies = [], []
        for s in stories:
            windows, ids = home.pick_windows(s, home.WORDS), {}
            for name, win in windows.items():
                ids[name] = self._write(win)
            rows.append(s.name)
            bodies.append(home.pick_body(s, windows, ids))
            for i in range(3):
                place = home.Place(HUB, stories, s, first=i == 0, adopt=i == 0 and s is adopt)
                self.rooms[s.entry + i] = home.room_body(place, s.entry + i)
        menu = self._write({"prompt": "Which story?", "options": [{"text": r} for r in [*rows, "Stay"]]})
        self.menu = choice.switch_body(menu, [*bodies, b""])
        if hub:
            self.rooms[HUB] = home.arrival_body(stories)

    def _write(self, win) -> int:
        self.texts[500 + len(self.texts)] = (win["prompt"], [o["text"] for o in win["options"]])
        return 499 + len(self.texts)

    def pick(self, *rows) -> "Home":
        """Talk to the one who keeps the stories, and answer."""
        assert self.at == HUB
        self.picks = list(rows)
        self.run(self.menu)
        assert self.picks == [], f"never asked for {self.picks}"
        return self

    def new_game(self, room=HUB) -> "Home":
        return self.enter(room, 0)

    def place(self, story) -> dict:
        rec = story.record
        return {"room": self[f"Global.UInt16[{rec.room}]"], "entrance": self[f"Global.Int16[{rec.entrance}]"],
                "under_way": self[f"Global.Bit[{rec.under_way}]"], "finished": self[f"Global.Bit[{rec.finished}]"]}

    beat = property(lambda self: self["Global.UInt16[0]"])
    away = property(lambda self: self[f"Global.Bit[{home.AWAY_FLAG}]"])


def test_a_story_starts_with_its_card():
    g = Home(HIGHGALE, VILLAGE).new_game()
    assert (g.party, g.beat, g.away) == ([ZIDANE], 0, 0)
    g.pick("Highgale", "Begin")
    assert (g.at, g.party, g.beat, g.away) == (30100, [FREYA, STEINER], 300, 1)
    assert g.flags(_flag(1, 5)) == [1] and g["Global.UInt16[1200]"] == 77
    assert g.shown[-1] == ("Two knights, one lift.", ["Begin", "Not now"])


def test_walking_back_into_the_first_room_leaves_the_story_alone():
    g = Home(HIGHGALE).new_game().pick("Highgale", "Begin")
    g.places, g["Global.UInt16[0]"], g[f"Global.Bit[{_flag(1, 5)}]"] = [FREYA, None, None, None], 350, 0
    g.enter(30101, 1)
    g.enter(30100, 2)
    assert (g.party, g.beat, g.flags(_flag(1, 5))) == ([FREYA], 350, [0])


def test_a_story_goes_on_where_it_was_left():
    """Home, another story, home, and back: the room, the way in, the party in its order, the beat, the last outpost."""
    g = Home(HIGHGALE, VILLAGE).new_game().pick("Highgale", "Begin")
    g.places, g["Global.UInt16[0]"], g["Global.UInt16[1074]"] = [STEINER, None, FREYA, None], 420, 30101
    g[f"Global.Bit[{_flag(1, 40)}]"] = 1
    g.enter(30102, 7)
    g.enter(HUB, 3)
    assert (g.party, g.beat, g["Global.UInt16[1074]"], g.away, g["Global.Int16[2]"]) == ([ZIDANE], 0, 0, 0, 3)
    g.pick("Village")
    assert (g.at, g.party, g.beat) == (30200, [ZIDANE, VIVI, GARNET, CUSTOM], 0)
    g.enter(30201, 4)
    g.enter(HUB)
    g.pick("Highgale", "Continue")
    assert (g.at, g["Global.Int16[2]"], g.party, g.beat) == (30102, 7, [STEINER, FREYA], 420)
    assert g["Global.UInt16[1074]"] == 30101 and g.flags(_flag(1, 40)) == [1] and g.away == 1
    g.enter(HUB)
    g.pick("Village", "Continue")
    assert (g.at, g["Global.Int16[2]"], g.party, g.beat) == (30201, 4, [ZIDANE, VIVI, GARNET, CUSTOM], 0)


def test_home_is_as_the_player_left_it():
    """A hub in the middle of another game: its party, beat and outpost come back, whichever way the story went."""
    g = Home(HIGHGALE, VILLAGE)
    g.places, g["Global.UInt16[0]"], g["Global.UInt16[1074]"] = [ZIDANE, None, VIVI, STEINER], 6200, 552
    at_home = ([ZIDANE, VIVI, STEINER], 6200, 552)
    g.enter(HUB, 0).pick("Highgale", "Begin")
    assert (g.party, g.beat, g["Global.UInt16[1074]"]) == ([FREYA, STEINER], 300, 0)
    g["Global.UInt16[0]"], g["Global.UInt16[1074]"] = 420, 30101
    for _ in range(2):
        g.enter(30102, 1).enter(HUB)
        assert (g.party, g.beat, g["Global.UInt16[1074]"]) == at_home
        g.places, g["Global.UInt16[0]"], g["Global.UInt16[1074]"] = [VIVI, None, None, None], 6300, 553
        at_home = ([VIVI], 6300, 553)                                   # life at home goes on
        g.pick("Highgale", "Continue")
        assert (g.party, g.beat, g["Global.UInt16[1074]"]) == ([FREYA, STEINER], 420, 30101)
    g.enter(HUB, home.END_ENTRANCE)
    assert (g.party, g.beat, g["Global.UInt16[1074]"]) == at_home
    g.enter(HUB)                                                        # and out of the door and in again
    assert (g.party, g.beat, g["Global.UInt16[1074]"]) == at_home


def test_a_story_that_is_not_in_the_file_any_more():
    """Its row was taken out while the player was in it: home is still home."""
    g = Home(HIGHGALE, VILLAGE).new_game().pick("Village")
    kept = bytes(g.save)
    g.rooms[HUB] = home.arrival_body((HIGHGALE,))
    g.enter(HUB)
    assert (g.party, g.away) == ([ZIDANE], 0) and g.save[4:home.CURRENT_BYTE] == kept[4:home.CURRENT_BYTE]


def test_a_story_that_names_nobody_starts_with_zidane():
    g = Home(_story(1)).new_game()
    g.places = [FREYA, STEINER, None, None]
    assert g.pick("Story 1").party == [ZIDANE]


@pytest.mark.parametrize("answers, at", [(("Not now",), HUB), (("Begin",), 30100)])
def test_the_first_window_can_be_left(answers, at):
    g = Home(HIGHGALE).new_game().pick("Highgale", *answers)
    assert g.at == at and g.away == (at != HUB)


def test_starting_over_asks_first():
    g = Home(HIGHGALE).new_game().pick("Highgale", "Begin")
    g[f"Global.Bit[{_flag(1, 40)}]"] = 1
    g.enter(30102, 7)
    g.enter(HUB)
    for answers in (("Not now",), ("Start over", "No")):
        g.pick("Highgale", *answers)
        assert g.at == HUB and g.place(HIGHGALE) == {"room": 30102, "entrance": 7, "under_way": 1, "finished": 0}
    g[f"Global.Bit[{OTHER_FLAG}]"] = 1
    g.pick("Highgale", "Start over", "Yes, start over")
    assert (g.at, g.party, g.beat) == (30100, [FREYA, STEINER], 300)
    assert g.flags(_flag(1, 40), _flag(1, 5), OTHER_FLAG) == [0, 1, 1]        # what is not the story's stays
    assert g.place(HIGHGALE) == {"room": 30100, "entrance": 0, "under_way": 1, "finished": 0}


def test_the_highlighted_row_of_the_second_question_is_no():
    assert home.pick_windows(HIGHGALE, home.WORDS)["again"]["default"] == 1


def test_a_story_that_cannot_start_over_says_so():
    g = Home(_story(1, start_over=False)).new_game().pick("Story 1")
    g.enter(HUB)
    g.pick("Story 1", "Continue")
    assert g.shown[-1] == ("Story 1", ["Continue", "Not now"])


def test_an_ending_marks_the_story_as_finished():
    g = Home(HIGHGALE, VILLAGE).new_game().pick("Highgale", "Begin")
    g.enter(30102, 1)
    g.enter(HUB, home.END_ENTRANCE + 4)
    assert g["Global.Int16[2]"] == 4                                    # the hub's own arrivals see the author's number
    assert g.place(HIGHGALE)["finished"] == 1 and g.place(VILLAGE)["finished"] == 0
    g.pick("Highgale", "Start over", "Yes, start over")
    g.enter(HUB, 0)
    assert g.place(HIGHGALE)["finished"] == 1                           # seen is seen
    g.pick("Highgale", "Continue")
    assert g.at == 30100


def test_the_hub_only_puts_away_the_story_the_player_was_in():
    g = Home(HIGHGALE, VILLAGE).new_game().pick("Highgale", "Begin")
    g.enter(HUB)
    kept = bytes(g.save)
    g.places, g["Global.UInt16[0]"] = [CUSTOM, None, None, None], 999
    g.enter(HUB, home.END_ENTRANCE)                                     # a warp of the debug menu, say
    assert g.save[4:] == kept[4:]


def _another_hub():
    """A save that was in another hub: its first story done, and left again in the middle of a second run."""
    lamp = _story(1, id="lamp", name="Lamp", entry=31100, rooms=((31100, 31102),))
    g = Home(lamp).new_game().pick("Lamp")
    g.enter(HUB, home.END_ENTRANCE).pick("Lamp", "Start over", "Yes, start over")
    g.places, g["Global.UInt16[0]"] = [CUSTOM, None, None, None], 555
    return g.enter(31102, 3).enter(HUB), lamp


def test_the_place_in_another_hubs_story_is_not_this_ones():
    """Both hubs count from 1. In a save of the other one the menu offered to go on with a story that nobody had begun,
    and showed it as finished."""
    g, lamp = _another_hub()
    kept = g.place(lamp)
    assert kept == {"room": 31102, "entrance": 3, "under_way": 1, "finished": 1}
    here = Home(HIGHGALE, VILLAGE)
    here.save, here.places = g.save, g.places
    here.enter(HUB)
    assert here.place(HIGHGALE) == kept                                 # only looked at: it is there for its own hub
    here.pick("Highgale", "Begin")                                      # and not "Continue"
    assert (here.at, here.party, here.beat) == (30100, [FREYA, STEINER], 300)
    here.enter(30101, 2).enter(HUB)
    assert here.place(HIGHGALE) == {"room": 30101, "entrance": 2, "under_way": 1, "finished": 0}
    here.pick("Highgale", "Continue")
    assert (here.at, here.party) == (30101, [FREYA, STEINER])
    back = Home(lamp)                                                   # and the other hub sees what it lost
    back.save, back.places = here.save, here.places
    back.enter(HUB).pick("Lamp")
    assert back.at == 31100 and back.place(lamp)["finished"] == 0


def test_a_save_that_is_inside_another_hubs_story():
    """Its rooms are gone, or this hub's have their numbers: what is written there on the way stays the other hub's."""
    g, _lamp = _another_hub()
    g.pick("Lamp", "Continue")
    here = Home(HIGHGALE)
    here.save, here.places = g.save, g.places
    here.enter(30102, 1).enter(HUB, home.END_ENTRANCE)
    assert (here.party, here.away) == ([ZIDANE], 0)
    here.pick("Highgale", "Begin").enter(HUB)
    assert here.place(HIGHGALE)["finished"] == 0


def test_a_place_from_before_there_were_marks():
    """Such a save says nothing about whose it is, so the story goes on, and is finished still."""
    g = Home(HIGHGALE).new_game().pick("Highgale", "Begin")
    g.enter(30102, 7).enter(HUB, home.END_ENTRANCE)
    g[f"Global.Byte[{HIGHGALE.record.whose}]"] = 0
    g.pick("Highgale", "Continue")
    assert g.at == 30102
    g.enter(HUB).pick("Highgale", "Start over", "Yes, start over")
    assert g[f"Global.Byte[{HIGHGALE.record.whose}]"] == HIGHGALE.record.mark and g.place(HIGHGALE)["finished"] == 1


def test_a_slice_of_the_real_game_starts_fresh_every_time():
    g = Home(DALI, HIGHGALE).new_game().pick("Highgale", "Begin")
    g[f"Global.Bit[{_flag(1, 40)}]"] = 1
    g.enter(HUB)
    before = g.place(HIGHGALE)
    for _ in range(2):
        g.pick("Dali")
        assert (g.at, g.party, g.beat, g.away) == (30300, [ZIDANE, VIVI], 2600, 1)
        assert not any(g.save[4:1047]) and g.flags(_flag(3, 9)) == [0]
        g["Global.UInt16[0]"], g["Global.Byte[13]"] = 2700, 9
        for f in (2090, home.GAME_FLAGS[1], _flag(3, 9), flags.MOGNET_LOCK_LO):
            g[f"Global.Bit[{f}]"] = 1
        g.enter(30301, 2)
        g.enter(HUB)
    assert g.flags(flags.MOGNET_LOCK_LO, _flag(1, 40)) == [1, 1] and g.place(HIGHGALE) == before
    assert home.GAME_FLAGS == (32, 1047 * 8 - 1)


@pytest.mark.parametrize("goes_on", [False, True])
def test_a_slice_asks_first_in_a_save_with_a_normal_game_in_it(goes_on):
    """Its rooms run on the flags of that game, whether a start clears them or plays on with them."""
    slice_ = _story(3, name="Dali", slice=True, resume=goes_on, blurb="The village of windmills.",
                    clears=home.Clears(spans=(home.GAME_FLAGS,) * (not goes_on) + ((_flag(3), _flag(3, 99)),)))
    g = Home(slice_, HIGHGALE)
    g["Global.UInt16[0]"], g["Global.Bit[2090]"] = 6200, 1
    kept = bytes(g.save)
    g.enter(HUB, 0).pick("Dali", "Not now")
    g.pick("Dali", "Begin", "Not now")
    assert g.at == HUB and g.save[4:1047] == kept[4:1047]
    assert "your progress in the original game is lost" in g.shown[-1][0]
    assert home.pick_windows(slice_, home.WORDS)["own_game"]["default"] == 1          # the cursor stands on Not now
    g.pick("Dali", "Begin", "Begin anyway")
    assert (g.at, g.beat, g.flags(2090)) == (30300, 0, [int(goes_on)])
    g.enter(30301, 2).enter(HUB)
    assert g.beat == 6200
    if goes_on:                                                         # it is under way: that was settled
        assert g.pick("Dali", "Continue").at == 30301
        g.enter(HUB).pick("Dali", "Start over", "Yes, start over", "Not now")
        assert g.at == HUB and g.place(slice_)["room"] == 30301
    else:
        g.pick("Dali", "Begin", "Not now")
    g.pick("Highgale", "Begin")                                         # a story of its own rooms has nothing to ask
    assert g.at == 30100


def test_a_story_played_without_its_hub():
    """The same rooms in a campaign that is installed alone: the start once per save, and nothing else."""
    g = Home(HIGHGALE, hub=False).new_game(30100)
    assert (g.party, g.beat, g.away) == ([FREYA, STEINER], 300, 0)
    g["Global.UInt16[0]"], g.places = 350, [FREYA, None, None, None]
    g.enter(30101, 1)
    g.enter(30100, 2)
    assert (g.party, g.beat) == ([FREYA], 350)
    records = g.save[home.Record(1).base:home.CURRENT_BYTE + 1]
    assert not any(records) and g.flags(flags.JOURNEY_START_FLAG) == [1]


def test_a_room_visited_from_the_hub_by_the_debug_menu():
    """Not recorded, and no reason to start a story that is under way."""
    g = Home(HIGHGALE, VILLAGE).new_game()
    g.enter(30100)
    assert (g.party, g.beat, g.flags(_flag(1, 5))) == ([ZIDANE], 0, [0])
    g.enter(30202)
    g.enter(HUB)
    assert g.place(VILLAGE) == {"room": 0, "entrance": 0, "under_way": 0, "finished": 0}
    g.pick("Highgale", "Begin")
    g[f"Global.Bit[{_flag(1, 40)}]"] = 1
    g.enter(30102, 7)
    g.enter(HUB)
    g.enter(30100)
    assert g.flags(_flag(1, 40)) == [1] and g.place(HIGHGALE)["room"] == 30102


def test_new_game_past_the_hub_can_still_go_home():
    """New Game leads straight into the story, with the hub beside it: it counts as picked there."""
    g = Home(HIGHGALE, VILLAGE, adopt=HIGHGALE).new_game(30100)
    assert (g.party, g.beat, g.away) == ([FREYA, STEINER], 300, 1)
    g.enter(30101, 5)
    g.enter(HUB)
    assert (g.party, g.beat) == ([ZIDANE], 0)
    g.pick("Village")
    g.enter(HUB)
    g.pick("Highgale", "Continue")
    assert (g.at, g["Global.Int16[2]"], g.party, g.beat) == (30101, 5, [FREYA, STEINER], 300)


def test_new_game_past_the_hub_remembers_who_set_out():
    g = Home(HIGHGALE, adopt=HIGHGALE)
    g.places = [VIVI, None, None, None]                                 # another mod's New Game
    g.new_game(30100).enter(HUB)
    assert g.party == [VIVI]


def test_a_room_that_was_taken_out_leads_to_the_first_one():
    first = _story(1, rooms=((30100, 30100), (30102, 30102)), entrance=6)
    g = Home(first).new_game().pick("Story 1")
    g.enter(30101, 3)                                                   # it was a room of the story then
    g.enter(HUB)
    g["Global.UInt16[0]"] = 0
    g.pick("Story 1", "Continue")
    assert (g.at, g["Global.Int16[2]"]) == (30100, 6)
    g.enter(30102, 3)
    g.enter(HUB)
    assert g.pick("Story 1", "Continue").at == 30102


def test_the_way_home_from_a_save_point():
    place = home.Place(HUB, (HIGHGALE, DALI), HIGHGALE)
    windows = home.leave_windows(HIGHGALE, home.WORDS)
    assert "come back" in windows["leave"]["prompt"]
    assert "from the beginning" in home.leave_windows(DALI, home.WORDS)["leave"]["prompt"]
    g = Home(HIGHGALE).new_game().pick("Highgale", "Begin")
    body = home.leave_body(place, windows, {"leave": g._write(windows["leave"])})
    g.picks = ["Stay here"]
    assert g.run(body).at == 30100
    g.picks = ["Go home"]
    assert g.run(body).at == HUB and g["Global.Int16[2]"] == 0 and g.place(HIGHGALE)["room"] == 30100


def test_the_flags_a_start_clears():
    """Whole bytes at once, and not a bit more than it was told."""
    clears = home.Clears(spans=((8721, 8760), (8800, 8807)), bits=(8712, 8714, 8761, 8762, 8763, 8764, 8765, 8766, 8767))
    g = Game()
    g.save[:] = b"\xff" * 2048
    g.run(home.clear_body(clears))
    off = [i for i in range(2048 * 8) if not g.save[i >> 3] >> (i & 7) & 1]
    assert off == clears.all_bits() == sorted({*range(8721, 8768), *range(8800, 8808), 8712, 8714})
    assert home.clear_body(None) == home.clear_body(home.Clears()) == b""


def test_where_the_records_lie():
    """Below the lane the kit keeps for itself, the first story's highest: a story more at the end moves none."""
    assert home.CURRENT_BYTE * 8 + 8 == flags.KIT_STANDING_FLOOR == home.floor(0)
    taken = [set(range(r.base, r.base + home.RECORD_SIZE)) for r in map(home.Record, range(home.MAX_STORIES + 1))]
    assert len(set().union(*taken)) == home.RECORD_SIZE * (home.MAX_STORIES + 1) and home.HOME == home.Record(0)
    assert max(taken[0]) == home.CURRENT_BYTE - 1 and min(taken[-1]) * 8 >= flags.FIRST_SAFE_FLAG
    assert home.floor(2) == min(taken[2]) * 8 and home.MAX_STORIES < home.AWAY
    with pytest.raises(ValueError, match="52 stories"):
        home.floor(home.MAX_STORIES + 1)
    assert [list(home.Record(n).flags) == [b * 8 + i for b in sorted(taken[n]) for i in range(8)] for n in (0, 3)] == [True, True]
    assert home.free_numbers(set()) == list(range(1, home.MAX_STORIES + 1))
    assert home.free_numbers({home.Record(1).finished, home.Record(3).flags[-1]})[:3] == [2, 4, 5]
    rec = home.Record(3)
    fields = [(rec.under_way // 8, 1), (rec.whose, 1), (rec.room, 2), (rec.entrance, 2), (rec.party, 4), (rec.beat, 2),
              (rec.outpost, 2)]
    used = [b for at, n in fields for b in range(at, at + n)]
    assert len(used) == len(set(used)) and set(used) == taken[3] and rec.finished // 8 == rec.base
    assert {home.mark_of(f"story{i}") for i in range(3000)} == set(range(1, 256))         # a byte, and never 0


def test_the_flag_page_names_the_records():
    assert flags.bit_region(home.AWAY_FLAG).name == flags.bit_region(home.Record(8).under_way).name == "home_hub_records"
    assert flags.bit_region(home.Record(9).under_way) is None
    assert flags.is_safe_custom(home.AWAY_FLAG)                         # a file without stories may use them


def test_a_room_without_a_story_or_a_hub_gets_nothing():
    assert home.room_body(home.Place(HUB, (HIGHGALE,)), 30100) == b""
    assert home.room_body(home.Place(None, (HIGHGALE,), HIGHGALE, first=True), 30100) == b""


@pytest.mark.parametrize("body", [
    home.arrival_body((HIGHGALE, VILLAGE, DALI)),
    home.room_body(home.Place(HUB, (HIGHGALE,), HIGHGALE, first=True, adopt=True), 30100),
    home.room_body(home.Place(HUB, (HIGHGALE,), HIGHGALE), 30101),
    home.pick_body(HIGHGALE, home.pick_windows(HIGHGALE, home.WORDS), {"begin": 1, "continue": 2, "again": 3}),
    home.pick_body(DALI, home.pick_windows(DALI, home.WORDS), {"own_game": 9}),
])
def test_the_pieces_are_sound_scripts(body):
    head = bytearray(0x80)
    head[:2], head[3] = b"EV", 1
    code = bytes([0, 1]) + struct.pack("<HH", 0, 4) + body + b"\x04"
    assert eblint.lint_eb(bytes(head) + struct.pack("<HHBBH", 8, len(code), 0, 0, 0) + code) == []
