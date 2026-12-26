"""A stand-in for the running game that plays the hub of the two zones, and the test town, by their real scripts, for tests
of the hub test (studies/story-hub/play_hub.py).

Two things come together. ``harness.fakegame.FakeGame`` speaks the test harness's protocol: walking, bodies, doors, windows,
menus. ``_playthrough.Built`` runs the scripts of built rooms on one save. :class:`HubGame` puts the second into the first: a
door, a talk, a row and New Game run what the room's script has for them, and the windows it opens are the ones on show. It
writes the autosave on entering a room, before the room's Main_Init, as ``EventEngine.StartEvents`` does.

``faults`` = ways to be wrong, for the tests that want the hub test to notice."""
from __future__ import annotations

import base64
import copy
import math
import struct
from pathlib import Path

from ff9mapkit import save as _save, save_items, things
from ff9mapkit.eb import EbScript, disasm as D
from ff9mapkit.home import END_ENTRANCE
from ff9mapkit.scene.bgi import BgiWalkmesh
from harness.fakegame import FakeGame

from ._playthrough import NOTHING, Built, _does, _experience, _function

FREYA, STEINER, ZIDANE = 4, 3, 0
KEY_ITEMS = 256                                      # how the scripts number them: from here on
OWN_THINGS, IN_THE_STORY = 31070, "Global.Bit[13300]"
HALL, NORTH, SOUTH = 31090, 31091, 31092             # studies/test-things
TOWN, TOWN_INN = 31080, 31081                        # studies/test-town. The tale is the save's story 11 (ff9mapkit/home.py)
HUT_IN_THE_SAVE, TALE_SEEN, OPENING = 1666, "Global.Bit[13314]", 50


class Ask(Exception):
    """The script waits for the player: a window with rows. ``shut`` = the places of those that are not on show."""

    def __init__(self, said, rows, shut):
        super().__init__(said)
        self.said, self.rows, self.shut = said, rows, shut


class Gone(Exception):
    """The script leads into another room."""

    def __init__(self, room):
        super().__init__(room)
        self.room = room


class Life(Built):
    """One save and the scripts that run on it. A window with rows stops the script (:class:`Ask`), and so does a warp."""
    KEPT = ("map", "places", "bag", "gil", "levels", "exp", "hp", "mp", "gear", "knows", "on", "lists", "free", "_mask", "_picked",
            "_first_tick")

    def __init__(self, *dists):
        self.steps_into: dict = {}                   # {field id: what a step into each zone runs that leads nowhere}
        super().__init__(*dists)
        self.lists, self.running = {}, False
        self.new_game()

    def new_game(self) -> None:
        self.save[:] = bytes(len(self.save))
        self.places, self.levels, self.lists, self.knows = [ZIDANE, None, None, None], {}, {}, set()
        self.exp, self.hp, self.mp, self.on = {}, {}, {}, {}
        self.bag, self.gil = dict(things.BAG), things.GIL
        self.gear = {who: list(worn) for who, worn in things.GEAR_OF.items()}

    def install(self, dist):
        for path in Path(dist).rglob("us/EVT_*.eb.bytes"):
            script = EbScript.from_bytes(path.read_bytes())
            treads = [f for e in range(1, len(script.entries)) if not script.entry(e).empty
                      for f in [_function(script, e, 2)] if f and not _does(f, 0x2B)]
            self.steps_into[path.name[len("EVT_"):-len(".eb.bytes")]] = treads
        return super().install(dist)

    def remember(self) -> dict:
        return {"save": bytes(self.save), **{k: copy.deepcopy(getattr(self, k)) for k in self.KEPT}}

    def go_back(self, to: dict) -> None:
        self.save[:] = to["save"]                    # in place: the stand-in game reads the same bytes
        for k in self.KEPT:
            setattr(self, k, copy.deepcopy(to[k]))

    def ask(self, said, rows, shut=()) -> str:
        if not self.picks:
            raise Ask(said, list(rows), list(shut))
        self.shown.append((said, [r for i, r in enumerate(rows) if i not in shut]))
        return self.picks.pop(0)

    def _window(self, text_id: int) -> None:
        said, rows = self.texts.get(text_id, ("", []))
        if rows and not self.picks:
            raise Ask(said, rows, [i for i in range(len(rows)) if self._mask >= 0 and not self._mask >> i & 1])
        super()._window(text_id)

    def play(self, body) -> None:
        """A piece of script, or a function that stands in for one."""
        self.run(body) if isinstance(body, (bytes, bytearray)) else body(self)

    def enter(self, room, entrance=None):
        if self.running:
            raise Gone(room)
        return super().enter(room, entrance)

    def run(self, body):
        outer, self.running = self.running, True
        try:
            return super().run(body)
        finally:
            self.running = outer


def lived(dists, *steps) -> dict:
    """A save after ``steps``: ``("enter", room, entrance)`` and ``("talk", rows...)``. For :class:`HubGame`'s ``begun``."""
    life = Life(*dists)
    there = Built(*dists)
    there.save, there.places, there.bag, there.gil, there.gear = life.save, life.places, life.bag, life.gil, life.gear
    for what, *how in steps:
        getattr(there, what)(*how)
    return {"save": bytes(there.save), **{k: getattr(there, k) for k in ("places", "bag", "gil", "levels", "exp", "hp", "mp",
                                                                         "gear", "knows", "lists")}}


def _number(model) -> int:
    return model if isinstance(model, int) else 8    # one by name: which one does not matter here


def _waits(body: bytes) -> bool:
    """The script goes back in its own code: a scene that waits for the player to step somewhere."""
    return any((D.jump_target(i) or i.end) < i.end for i in D.iter_code(body, 0, len(body)) if i.op == 0x01)


class HubGame(FakeGame):
    """``dists`` = the built mods; ``rooms`` = {field id: a play_hub Room}; ``hub`` = where New Game leads. ``begun`` = the save
    of a game that stands in the hub from the start, instead of the title."""

    def __init__(self, path, dists, rooms, hub: int, faults=(), begun=None, **kw):
        super().__init__(path, **{"fps": 480.0, "boot_state": "FieldHUD" if begun else "Title", **kw})
        self.life, self.places_of, self.hub_id, self.faults = Life(*dists), rooms, hub, set(faults)
        self.story_bytes = self.life.save            # one memory: the harness's flags and bytes are the script's
        self.facing_mode, self.clearance = "published", 80.0
        self.going, self.leaving, self.dists = None, None, [Path(d) for d in dists]
        self.floors: dict = {}
        if self.ui_state == "Title":                 # "slow title": the menu was there before the save was found
            self.title_row = 2 if self.faults & {"slow title", "stuck"} else 0
        if "untraded" in self.faults:                # the trade of the hall and of the hub does nothing
            for home in (HALL, hub):
                self.life.shared[home] = dict.fromkeys(self.life.shared[home], b"\x04")
        if begun:                                    # a save that has been played already (:func:`lived`)
            self.life.go_back({**self.life.remember(), **begun})
            self.visit(hub)

    #: what the game publishes of the story: the script's own word
    scenario = property(lambda self: self.life["Global.UInt16[0]"] if hasattr(self, "life") else 0, lambda self, _n: None)

    # ------------------------------------------------------------ the save
    @property
    def autosave(self) -> Path:
        return self.dir / "save" / "SavedData_ww_Memoria_Autosave.dat"

    def write_autosave(self, field: int) -> None:
        life, people = self.life, []
        for who in range(12):
            (hp, mp), now = life.most(who), life.points(who)
            people.append({"name": f"P{who}", "level": str(life.level(who)), "exp": str(life.exp.get(who, _experience(life.level(who)))),
                           "cur": {"hp": str(now[0] - ("tired" in self.faults) * 5), "mp": str(now[1])},
                           "max": {"hp": str(hp), "mp": str(mp)},
                           "info": {"slot_no": str(who), "menu_type": str(who)},
                           "equip": [str(i) for i in life.gear.get(who, [NOTHING] * 5)],
                           "sa_extended": [str(a) for a in sorted(life.on.get(who, ()))],
                           "pa_extended": [{"id": str(a), "cur": "255"} for w, a in sorted(life.knows) if w == who]})
        bag = [{"id": str(i), "count": str(n)} for i, n in life.bag.items() if i < KEY_ITEMS]
        keys = [{"id": str(i - KEY_ITEMS), "obtained": "True", "used": "False"} for i, n in life.bag.items() if i >= KEY_ITEMS and n]
        tree = {"20000_Event": {"gEventGlobal": base64.b64encode(bytes(life.save)).decode()},
                save_items.COMMON: {"players": people, "slot": [str(255 if w is None else w) for w in life.places],
                                    "gil": str(life.gil), "items": bag, "rareItemsEx": keys},
                "stand-in": {"field": str(field), "levels": {str(w): str(n) for w, n in life.levels.items()},
                             "lists": {str(k): _packed(v) for k, v in life.lists.items()}}}
        self.autosave.parent.mkdir(parents=True, exist_ok=True)
        self.autosave.write_bytes(_node(tree))

    def load(self) -> None:
        tree, life = _save.read_extra_tree(self.autosave), self.life
        common, own = tree[save_items.COMMON], tree["stand-in"]
        life.save[:] = base64.b64decode(tree["20000_Event"]["gEventGlobal"])
        if "forgets" in self.faults:
            life.save[1776:1840] = bytes(64)           # home's record, the stories', and which one it is
        life.places = [None if int(w) == 255 else int(w) for w in common["slot"]]
        life.gil, life.bag = int(common["gil"]), {int(i["id"]): int(i["count"]) for i in common["items"]}
        life.bag.update({KEY_ITEMS + int(k["id"]): 1 for k in common["rareItemsEx"]})
        life.on = {int(p["info"]["slot_no"]): {int(a) for a in p["sa_extended"]} for p in common["players"]}
        life.levels = {int(w): int(n) for w, n in own["levels"].items()}
        life.gear = {int(p["info"]["slot_no"]): [int(i) for i in p["equip"]] for p in common["players"]}
        life.exp, life.hp, life.mp = ({int(p["info"]["slot_no"]): int(get(p)) for p in common["players"]} for get in (
            lambda p: p["exp"], lambda p: p["cur"]["hp"], lambda p: p["cur"]["mp"]))
        life.knows = {(int(p["info"]["slot_no"]), int(a["id"])) for p in common["players"] for a in p["pa_extended"]}
        life.lists = {_list_name(k): _unpacked(v) for k, v in own["lists"].items() if "listless" not in self.faults}
        self.ui_state = "FieldHUD"
        self.visit(int(own["field"]))

    # ------------------------------------------------------------ the rooms
    def visit(self, field: int, entrance=None) -> None:
        """Come into a room: the save, the Main_Init, whoever stands there, and the scenes that play now."""
        life, room = self.life, self.places_of.get(field)
        if entrance is not None:
            life["Global.Int16[2]"] = entrance
        if "ending" in self.faults and life["Global.Int16[2]"] >= END_ENTRANCE:
            life["Global.Int16[2]"] = 0
        if field == NORTH and "robs" in self.faults:                      # before the save is written: the trade itself is wrong
            life.gil, life.levels[FREYA] = life.gil + 1, 9
        if field == NORTH and "dull" in self.faults:
            life.on[FREYA], life.knows = set(), set(sorted(life.knows)[1:])
        if field == OWN_THINGS and "keyless" in self.faults and things.OWNER in life.lists:
            life.bag = {i: n for i, n in life.bag.items() if i < KEY_ITEMS}
        if field == HALL and "homesick" in self.faults and life.gil == 900:
            life.gil = 4321
        self.write_autosave(field)
        self.field_id, self.control, self.going, self.leaving, self._exit = field, True, None, None, None
        self._visit += 1
        self._coast = None
        self._in_trigger.clear()
        self._end_scene("warp")
        n = len(life.shown)
        if field in life.rooms:
            life.enter(field)
        self.break_it(field)
        came_by = life["Global.Int16[2]"]
        at = room.arrivals.get(1000 if "door" in self.faults else came_by, room.arrivals[0]) if room else (0, 0)
        self.player = [float(at[0]), 0.0, float(at[1])]
        if room is None:
            return
        self.walkmesh = self.floor(room)
        self.player_body["model"] = _number(room.raw["player"].get("model", 98))
        self.people(field, room)
        for scene in life.scenes.get(field, []):
            if not _waits(scene):
                life.run(scene)
        if pages := [said for said, _rows in life.shown[n:]]:
            self.scene(*pages)

    def break_it(self, field: int) -> None:
        """What a wrong hub would do."""
        life = self.life
        if field == 31701 and "throws" in self.faults:
            self.throw()
        if field == 31701 and "closes" in self.faults:
            self.returncode = 1
        if field == self.hub_id and "grows" in self.faults:
            life.levels[STEINER] = 23
        if field == 31600 and "spills" in self.faults:
            life["Global.Bit[10557]"] = 0
        if field == 31700 and "alone" in self.faults:
            life.places[1:] = [None] * 3
        if field == 31700 and "weak" in self.faults:
            life.levels[STEINER] = 1
        if field == 31700 and "rich" in self.faults:
            life.gil, life.bag[236] = 3000, 17
        if field == 31700 and "untaught" in self.faults:
            life.knows.clear()
        if field == self.hub_id and "replay" in self.faults:
            life["Global.Bit[10557]"] = 0
        if field == 31600 and "remembers" in self.faults:
            life["Global.Bit[8803]"] = 1
        if field == self.hub_id and "still" in self.faults:
            life.places = [FREYA, STEINER, None, None]
        if field == TOWN_INN and "abroad" in self.faults:                 # as if only the town's first room were home
            life["Global.UInt16[0]"], life.places = 2000, [ZIDANE, 1, None, None]
        if field == TOWN_INN and "loses" in self.faults:
            life.save[HUT_IN_THE_SAVE] = 0
        if field == TOWN_INN and ("early" in self.faults or "late" in self.faults):
            life[TALE_SEEN] = int("early" in self.faults)
        if field == OPENING and "stale" in self.faults:
            life["Global.Bit[4000]"] = 1

    def floor(self, room):
        if room.name not in self.floors:
            files = [p for d in self.dists for p in d.rglob(f"FBG_N*_{room.name}.bgi.bytes")]
            self.floors[room.name] = BgiWalkmesh.from_file(files[0]) if files else self.box(room)
        return self.floors[room.name]

    @staticmethod
    def box(room) -> tuple:
        """A floor for a room with a borrowed picture: the real one is in the player's install. It reaches past everybody who
        stands there, wherever the deploy has put them."""
        at = [room.arrivals[0], *(n["pos"] for n in room.raw.get("npc", []) if "pos" in n)]
        x, z = zip(*at)
        return (min(-1200.0, min(x) - 400.0), min(-1900.0, min(z) - 400.0), max(1200.0, max(x) + 400.0), max(250.0, max(z) + 400.0))

    def people(self, field: int, room) -> None:
        """Everybody who stands there, and the doors. The first body is whoever has the menu."""
        flags = {f["name"]: f["index"] for f in room.raw.get("flag", [])}

        def there(row) -> bool:
            on = lambda key: self.life[f"Global.Bit[{flags.get(row[key], row[key])}]"]      # noqa: E731
            return (("requires_flag" not in row or bool(on("requires_flag")))
                    and ("requires_flag_clear" not in row or not on("requires_flag_clear")))
        self.keepers = {c.get("npc") for c in room.raw.get("choice", []) if c.get("_written_as")}       # of a [journey_menu]
        self.talkers = [(tuple(n["pos"]), n) for n in room.raw.get("npc", []) if "pos" in n and there(n)]
        self.talkers += [(tuple(s["pos"]), None) for s in room.raw.get("savepoint", [])]
        self.blockers[field] = [{"x": x, "z": z, "r": 152.0, "talk_r": 300.0, "model": _number((n or {}).get("model", 220))}
                                for (x, z), n in self.talkers]
        self.regions[field] = [{"zone": d["zone"], "to": d["to"], "arrive": (0, 0)} for d in room.doors]
        self.exit_frames = 10
        zone = next((s["trigger"]["zone"] for s in room.raw.get("cutscene", []) if "trigger" in s), None)
        for scene in filter(_waits, self.life.scenes.get(field, [])):
            def step(life, scene=scene):
                life["Map.Bit[112]"] = 1             # it waits for the zone: content/cutscene.py's two bits
                for tread in life.steps_into[room.name]:
                    life.run(tread)
                life.run(scene)
            if self.tried(step)[0]:
                self.regions[field].append({"zone": zone, "take": True, "body": step})

    def tried(self, body) -> tuple:
        """What a piece of script would show, without doing it: ``(what the windows say, the one with rows)``."""
        life, n = self.life, len(self.life.shown)
        was, life.picks, ask = life.remember(), [], None
        try:
            life.play(body)
        except Ask as a:
            ask = a
        except Gone:
            pass
        said = [s for s, _rows in life.shown[n:]]
        del life.shown[n:]
        life.go_back(was)
        return said, ask

    # ------------------------------------------------------------ what the player does
    def _execute(self, step) -> None:
        super()._execute(step)
        op, args = step[0].lower(), step[1:]
        if op == "newgame":
            self.life.new_game()
            self.control, self.leaving = False, (self.frame + 10, 70 if "elsewhere" in self.faults else self.hub_id)
        elif op == "warp":
            entrance = int(args[1]) if len(args) > 1 else -1
            self.visit(int(args[0]), None if entrance < 0 else entrance)

    @property
    def title_row(self) -> int:
        return self._title_row

    @title_row.setter
    def title_row(self, row: int) -> None:
        """The title's cursor, as the engine publishes it."""
        self._title_row = max(row, 0)
        on = ("Continue Button", "New Game Button", "Load Game Button")[self._title_row]
        self.menu = {**self.menu, "selected": on, "group": "Title.Menu", "button": on}

    def _menu_step(self, button: str) -> None:
        if self.ui_state == "Title" and button == "up" and "stuck" not in self.faults:
            self.title_row -= 1
            return
        if self.ui_state == "Title" and button == "confirm" and self.title_row:
            self.ui_state = "Serialize"                          # another row: the list of saves
            return
        idle = self.ui_state == "FieldHUD" and self.control and not self._beats and self._exit is None
        if self.ui_state == "Title" and button == "confirm" and self.autosave.is_file():
            self.load()
        elif button == "menu" and idle:
            self.open_menu(["Item", "Ability", "Equip"])
        elif button == "confirm" and idle and (body := self.spoken_to()) is not None:
            self.begin(body)
        else:
            super()._menu_step(button)

    def spoken_to(self):
        """What a press of the button runs here."""
        x, z = self.player[0], self.player[2]
        turn = math.radians(self._face_deg)
        near = sorted((math.dist((x, z), at), k) for k, (at, _npc) in enumerate(self.talkers))
        for far, k in near:
            (bx, bz), npc = self.talkers[k]
            if far > 300.0 or (bx - x) * -math.sin(turn) + (bz - z) * -math.cos(turn) < 0:
                continue
            if self.field_id == OWN_THINGS:
                return self.keeper
            if npc is None or npc["name"] in self.keepers:
                return next(b for b in self.life.menus[self.field_id] if self.tried(b)[1])
            return lambda life: life.shown.append((npc.get("dialogue", "..."), []))
        return None

    def begin(self, body) -> None:
        """Run a piece of script as far as it goes: to a window with rows, into another room, or to its end."""
        self.going = {"body": body, "was": self.life.remember(), "picks": [], "seen": 0, "then": None}
        self.control = False
        self.go_on()

    def go_on(self) -> None:
        """From the start again, with the rows picked so far. Then show what is new."""
        g, life, n = self.going, self.life, len(self.life.shown)
        life.go_back(g["was"])
        life.picks, g["then"] = list(g["picks"]), None
        try:
            life.play(g["body"])
        except (Ask, Gone) as then:
            g["then"] = then
        said = [s for s, rows in life.shown[n:] if not rows]
        beats, g["seen"] = said[g["seen"]:], len(said)
        if isinstance(ask := g["then"], Ask):
            if "no-way-home" in self.faults and "Go home" in ask.rows and "Save" in ask.rows:
                ask.shut = [*ask.shut, ask.rows.index("Go home")]
            on = [i for i in range(len(ask.rows)) if i not in ask.shut]
            beats.append({"header": ask.said, "options": ask.rows, "disabled": ask.shut, "default": on[0], "typing": 6})
        if beats:
            self.scene(*beats)
        else:
            self.after()

    def _next_beat(self, stale: int = 0) -> None:
        super()._next_beat(stale)
        if not self._beats and self.going is not None:
            self.control = False
            self.after()

    def after(self) -> None:
        """The windows are read, and the row is picked."""
        then = self.going["then"]
        if isinstance(then, Ask):
            self.going["picks"].append(then.rows[self.answered[-1]])
            self.go_on()
            return
        self.going, self.control = None, then is None
        if then is not None:
            self.leaving = (self.frame + 10, 70 if then.room == OPENING and "astray" in self.faults else then.room)

    def _step_world(self) -> None:
        if self.leaving is not None and self.frame >= self.leaving[0]:
            _due, room = self.leaving
            self.leaving = None
            self.visit(room)
        super()._step_world()

    def _enter_regions(self) -> None:
        x, z, free = self.player[0], self.player[2], self.control and self._exit is None
        super()._enter_regions()
        if free and not self.control and self._exit is None and (r := self._region_at(x, z)) and r.get("take"):
            self.begin(r["body"])

    def _step_exit_now(self) -> None:
        """Through a door, by the door's own script."""
        to, life = self._exit[1], self.life
        self._exit = None
        trade = life.shared.get(self.field_id, {})
        if self.field_id == HALL and "open" in self.faults:                # out of the hub with a story's things
            life.shared[HALL] = dict.fromkeys(trade, b"\x04")
        for body in life.doors.get(self.field_id, []):
            was = life.remember()
            try:
                life.run(body)
            except Gone as gone:
                if gone.room == to:
                    break
            life.go_back(was)
        life.shared[self.field_id] = trade
        self.visit(to)

    # ------------------------------------------------------------ the test room of studies/own-things
    def keeper(self, life) -> None:
        """Whoever has the menu there. The script of that room has a test of its own (studies/own-things/check.py)."""
        inside, rows = life[IN_THE_STORY], [o["text"] for o in self.places_of[OWN_THINGS].raw["choice"][0]["options"]]
        pick = life.ask("What do you want to try?", rows, [0 if inside else 1])
        if pick == rows[3]:
            return
        wrong = [3 if "wrong" in self.faults else 0, 0, 0, 0, 0]
        if pick == rows[2]:
            head, seen = "Sixty trips made.", 4 if "blind" in self.faults else 5
            tail = f"\nOf 5 mistakes made on purpose,\n{seen} were found."
        else:
            head, tail = "You are home again." if inside else "You are in the story now.", ""
            life.lists[str(inside)] = {"levels": life.levels, "gear": life.gear, "bag": life.bag, "gil": life.gil}
            start = {**copy.deepcopy(life.lists[str(inside)]), "bag": {236: 10}, "gil": 2500}
            start["levels"] = {**life.levels, FREYA: 22, STEINER: 22}
            new = life.lists.get(str(1 - inside), start)
            life.levels, life.gear, life.bag, life.gil = (copy.deepcopy(new[k]) for k in ("levels", "gear", "bag", "gil"))
            life[IN_THE_STORY] = 1 - inside
        if "thief" in self.faults and not life[IN_THE_STORY]:
            life.gil -= 10
        counts = "gil {}, levels {}, gear {},\nitems {}, HP or MP {}.".format(*wrong)
        life.shown.append((f"{head}\nWrong on arrival:\n{counts}\nAbilities on: 41, now 33.{tail}", []))


# ---------------------------------------------------------------- the file format of the game's saves, for writing
def _node(v) -> bytes:
    """``save._sjson_node`` the other way round."""
    if isinstance(v, dict):
        return struct.pack("<ii", 2, len(v)) + b"".join(_text(k) + _node(x) for k, x in v.items())
    if isinstance(v, list):
        return struct.pack("<ii", 1, len(v)) + b"".join(map(_node, v))
    return struct.pack("<i", 3) + _text(v)


def _text(s: str) -> bytes:
    raw, out = str(s).encode("utf-8"), b""
    n = len(raw)
    while n > 0x7F:
        out, n = out + bytes([n & 0x7F | 0x80]), n >> 7
    return out + bytes([n]) + raw


def _list_name(name: str):
    """The engine numbers its lists. That of the test room, which the stand-in plays by itself, are called by a word."""
    return int(name) if name.isdigit() and len(name) > 1 else name


def _packed(have) -> str:
    return repr(have)


def _unpacked(text: str):
    import ast
    return ast.literal_eval(text)
