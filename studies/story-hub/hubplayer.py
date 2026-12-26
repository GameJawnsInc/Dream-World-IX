"""What play_hub.py plays with: the rooms as their files say, a player who walks, talks and picks rows, the game's own save
read back, and the report.

The player is the test harness (ff9mapkit/docs/TEST_HARNESS.md): ``g`` is its Session. It walks by the floor and the camera of
the rooms AS THEY ARE IN THE GAME, and stands beside somebody before it talks, like the hub scenario of the story-trace study
(studies/story-trace/rung5_hub.py), which did both in the game.
"""
from __future__ import annotations

import html
import json
import math
import shutil
import struct
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path[:0] = [str(REPO / "ff9mapkit"), str(REPO / "tools")]

from ff9mapkit import build, dialogue, eventscan, items, save, save_items                          # noqa: E402
from ff9mapkit.config import ModLayout                                                             # noqa: E402
from ff9mapkit.content import movement, pathfind                                                   # noqa: E402
from ff9mapkit.deploystack import parse_folder_names                                               # noqa: E402
from ff9mapkit.home import CURRENT_BYTE                                                            # noqa: E402
from ff9mapkit.scene.bgi import BgiWalkmesh                                                        # noqa: E402
from harness import HarnessError                                                                   # noqa: E402
from harness.session import ChoiceUnseen                                                           # noqa: E402

ARRIVE_TOL = 110.0        # how far from a door's arrival the player may stand on entering (walk_room.py uses the same)
SCENE_S = 420.0           # the longest that a scene may take, with every window read at once
LOAD_S = 60.0             # the longest that a room may take to come
FILM_S = 300.0            # ... and after New Game, which plays the opening film first
SETTLE_S = 1.5            # how long the player has to be able to walk before an arrival counts as over
NOBODY = 255


class Stop(Exception):
    """This part of the test can't go on. The text says why, for the report."""


def flat(text) -> str:
    """One line, without the text's own commands: what somebody reads."""
    return " ".join(dialogue.strip_tags(str(text)).split())


def bare(text) -> str:
    """Only the letters and digits, to compare a text of the files with what a window shows: the game sets quotation marks
    and dashes in its own way, and puts the speaker in front."""
    return "".join(c for c in flat(text).lower() if c.isalnum())


def listed(what) -> str:
    """Several things on one line, for a person."""
    if isinstance(what, dict):
        what = [f"{k} {v}" for k, v in what.items()]
    return " / ".join(map(str, what)) if isinstance(what, (list, tuple)) else str(what)


# ---------------------------------------------------------------- a room, as its files say and as it is in the game
class Room:
    def __init__(self, toml):
        self.toml, self.raw = Path(toml), build.FieldProject.load(Path(toml)).raw
        self.id, self.name = int(self.raw["field"]["id"]), self.raw["field"]["name"]
        player = self.raw.get("player", {})
        self.arrivals = {0: tuple(player["spawn"]),
                         **{int(a["entrance"]): tuple(a["pos"]) for a in player.get("arrival", [])}}
        self.doors = [g for g in self.raw.get("gateway", []) if g.get("zone")]
        self.floor = self.script = self.mod = self.built = None

    def look_up(self, game: Path) -> "Room":
        """Its script and its floor, out of the highest mod folder that has the room."""
        for mod in mod_folders(game):
            script = ModLayout(mod).eb_path("us", f"EVT_{self.name}.eb.bytes")
            if script.is_file():
                self.script, self.mod, self.built = script.read_bytes(), mod, script.stat().st_mtime
                own = next(mod.rglob(f"FBG_N*_{self.name}.bgi.bytes"), None)
                lent = self.toml.with_name("walkmesh.bgi")           # a borrowed picture: the deploy puts its floor here
                floor = own if own is not None else lent if lent.is_file() else None
                self.floor = BgiWalkmesh.from_file(floor) if floor else None
                return self
        raise Stop(f"{self.name} (field {self.id}) is in no mod folder of the game.")

    def says(self, k: int = 0) -> list:
        """What is said in the room's ``k``-th scene, a window each."""
        return [flat(s["say"]) for s in self.raw["cutscene"][k]["steps"] if "say" in s]

    def place_of(self, who: str) -> tuple:
        """Where the file puts somebody."""
        return next(tuple(n["pos"]) for n in self.raw["npc"] if n["name"] == who)

    def door_to(self, room: "Room") -> dict:
        return next(d for d in self.doors if d["to"] == room.id)


def mod_folders(game: Path) -> list:
    """The mod folders the game reads, the highest first."""
    ini = (Path(game) / "Memoria.ini").read_text(encoding="utf-8", errors="replace")
    return [Path(game) / name for name in parse_folder_names(ini) if (Path(game) / name).is_dir()]


# ---------------------------------------------------------------- the save that the game writes on entering a room
class Saved:
    """The autosave. The game writes it on entering a room, BEFORE that room's script does anything: it holds what the room
    before left behind."""

    def __init__(self, path: Path):
        tree = save.read_extra_tree(path)
        common = tree[save_items.COMMON]
        self.path, self.bytes = path, save.read_extra_gEventGlobal(path)
        self.party = [int(who) for who in common["slot"] if int(who) != NOBODY]
        self.gil = int(common["gil"])
        self.bag = {int(i["id"]): int(i["count"]) for i in common.get("items", []) if int(i["count"])}
        self.people = {int(p["info"]["slot_no"]): {
            "level": int(p["level"]), "exp": int(p["exp"]), "hp": int(p["cur"]["hp"]), "mp": int(p["cur"]["mp"]),
            "most_hp": int(p["max"]["hp"]), "most_mp": int(p["max"]["mp"]), "gear": [int(e) for e in p["equip"]]}
            for p in common["players"]}
        self.on = {int(p["info"]["slot_no"]): {int(a) for a in p.get("sa_extended", [])} for p in common["players"]}
        self.learned = {int(p["info"]["slot_no"]): {int(a["id"]): int(a["cur"]) for a in p.get("pa_extended", [])}
                        for p in common["players"]}
        self.keys = {int(k["id"]) for k in common.get("rareItemsEx", []) if str(k.get("obtained")).lower() == "true"}
        self.knows = {a["slot_no"]: {n for _id, _token, n in a["mastered"]}
                      for a in save_items.read_abilities(save_items.load_extra_common(path)[0])}

    def word(self, at: int) -> int:
        return int.from_bytes(self.bytes[at:at + 2], "little")

    def flag(self, bit: int) -> bool:
        return bool(self.bytes[bit >> 3] >> (bit & 7) & 1)

    def place(self, story) -> str:
        """What the save remembers of a story (ff9mapkit/home.py)."""
        rec = story.record
        return (f"{story.name}: under way {int(self.flag(rec.under_way))}, finished {int(self.flag(rec.finished))}, "
                f"room {self.word(rec.room)}, entrance {self.word(rec.entrance)}, beat {self.word(rec.beat)}, "
                f"party {list(self.bytes[rec.party:rec.party + 4])}; now in story {self.bytes[CURRENT_BYTE] & 0x7F}")


def carries(bag: dict) -> str:
    return ", ".join(f"{n} {items.name_of(i) or f'item {i}'}" for i, n in sorted(bag.items())) or "nothing"


def differences(a: Saved, b: Saved) -> list:
    """What a second save has other than the first, of all that a trip should bring back. HP and MP may be less where they are
    full: an ability that raised them may have gone off."""
    out = [f"gil {a.gil} -> {b.gil}"] if a.gil != b.gil else []
    for i in sorted({*a.bag, *b.bag}):
        if a.bag.get(i, 0) != b.bag.get(i, 0):
            out.append(f"{items.name_of(i) or f'item {i}'} {a.bag.get(i, 0)} -> {b.bag.get(i, 0)}")
    out += [f"key item {k} {'is gone' if k in a.keys else 'is new'}" for k in sorted(a.keys ^ b.keys)]
    for who, was in a.people.items():
        now = b.people.get(who)
        if now is None:
            out.append(f"person {who} is gone")
            continue
        out += [f"person {who} {k} {was[k]} -> {now[k]}" for k in ("level", "exp", "gear") if was[k] != now[k]]
        out += [f"person {who} {k} {was[k]} -> {now[k]}" for k in ("hp", "mp")
                if was[k] != now[k] and not (now[k] == now[f"most_{k}"] < was[k])]
    return out


# ---------------------------------------------------------------- the player
class Player:
    """Somebody at the controls. ``g`` = the harness's Session of this launch."""

    def __init__(self, g, report: "Report"):
        self.g, self.report, self.ok, self.look = g, report, report.ok, report.look

    # -- the save
    @property
    def autosave(self) -> Path:
        return self.g.channel.dir / "save" / "SavedData_ww_Memoria_Autosave.dat"

    def stamp(self):
        """When the autosave was written last. Read it BEFORE a step into another room, for :meth:`saved`."""
        return self.autosave.stat().st_mtime_ns if self.autosave.is_file() else None

    def saved(self, before, *, timeout: float = 20.0) -> Saved:
        """The autosave, once it is another one than at ``before``."""
        deadline, why = time.time() + timeout, "it was not written again"
        while time.time() < deadline:
            now = self.stamp()
            time.sleep(0.3)
            if now not in (None, before) and now == self.stamp():    # and the game is not still writing it
                try:
                    return Saved(self.autosave)
                except (KeyError, ValueError, TypeError, IndexError, struct.error) as err:       # caught in mid-write
                    why = f"it can't be read ({err!r})"
        raise Stop(f"The game saves by itself on entering a room, and this test reads that save. This time {why}.")

    # -- windows
    def rows(self, timeout: float = 15.0) -> tuple:
        """The open window with rows: ``(what it says, its rows)``."""
        self.g.wait_for(self.g._choice_ready, timeout=timeout, what="a window with rows")
        return flat(self.g.prompt()), [flat(r) for r in self.g.options()]

    def pick(self, row: str) -> None:
        """Pick a row by what it says."""
        said, there = self.rows()
        if row not in there:
            raise Stop(f"The window {said!r} has no row {row!r}, but these: {listed(there)}.")
        for _ in range(3):
            try:
                if not self.g.choose_landed(self.g.option_index(self.g.options()[there.index(row)]))["landed"]:
                    raise Stop(f"The window {said!r} does not take the row {row!r}.")
                return
            except ChoiceUnseen:                                     # a stutter hid the moment. Is the window still up?
                time.sleep(1.0)
                if not self.g._choice_ready(self.g.state) or self.rows() != (said, there):
                    return
        raise Stop(f"Nothing says whether the window {said!r} took the row {row!r}.")

    def close_windows(self) -> None:
        """Out of whatever is being said: the last row of a menu does nothing, in every menu of the kit."""
        for _ in range(8):
            st = self.g.state
            if st.choice is not None:
                self.g.wait_for(self.g._choice_ready, timeout=5.0, what="the open menu")
                self.pick(self.rows()[1][-1])
            elif st.dialog_open:
                self.g.advance(max_pages=1)
            else:
                return

    # -- rooms
    def comes(self, field: int, seconds: float = 0) -> bool:
        """Wait until the game has loaded a field."""
        try:
            self.g.wait_for(lambda s: s.field_id == field, timeout=seconds or LOAD_S, what=f"field {field} to load")
            return True
        except HarnessError:
            return False

    def in_the_room(self, room: Room, seconds: float = 0) -> None:
        """Wait until the game has loaded ``room``. A scene may have the player from the first moment."""
        if not self.comes(room.id, seconds):
            st = self.g.state
            raise Stop(f"{room.name} (field {room.id}) did not come. The game is in field {st.field_id} ({st.ui_state}), at "
                       f"{st.player_x}, {st.player_z}, and its window says {flat(st.text)!r}.")

    def arrive(self, room: Room, *, scene_s: float = 60.0) -> list:
        """Wait until the player is in ``room`` and can walk. Returns what the windows said until then, one for each."""
        self.in_the_room(room)
        return [flat(p) for p in self.g.watch_cutscene(timeout=scene_s, settle=SETTLE_S)]

    def arrive_through_a_scene(self, room: Room) -> list:
        """The same, where a scene of the room before leads there. Its windows count too."""
        heard, deadline = [], time.time() + LOAD_S
        while time.time() < deadline and self.g.state.field_id != room.id:
            if self.g.state.dialog_open:
                heard += [flat(p) for p in self.g.advance(max_pages=1)]
            else:
                time.sleep(0.05)
        return heard + self.arrive(room)

    def warp(self, room: Room, entrance: int = -1) -> list:
        """The warp of the ~ menu; -1 = it says no entrance, as *Reload field* does. The Session's own waits until the player
        can walk, and here a scene may come first. Returns what was said on arrival."""
        before = self.stamp()
        self.g.send(f"warp {room.id} {entrance} -1")
        self.in_the_room(room)
        self.saved(before)                                           # into the same room, only this tells that it came anew
        return self.arrive(room, scene_s=SCENE_S)

    def where(self) -> tuple:
        st = self.g.state
        return (st.player_x, st.player_z) if st.player_x is not None else (float("inf"),) * 2

    def go(self, room: Room, x: float, z: float, *, into: bool = False, clear_of=()) -> None:
        """Walk to a place in the room, clear of its doors and of the zones in ``clear_of``. ``into`` = a scene begins there: the walk
        is over as soon as the player can't move. Whoever calls looks where the player ended (:meth:`where`), or tries another place."""
        try:
            if room.floor is not None:
                self.g.route_to(x, z, smooth=True, unstick=True, basis="prior", prior=self._prior(room), walkmesh=room.floor,
                                avoid=[*(d["zone"] for d in room.doors), *clear_of], timeout=40.0, handoff=into)
            else:
                self._basis(room)
                self.g.walk_to(x, z, strict=False, slides=True, halt_on_transition=True)
        except HarnessError as err:                                  # a walk that ends short may still be near enough
            self.g._log(f"  on the way to ({x:.0f}, {z:.0f}): {err}")
        if room.floor is not None and not room.doors and math.dist(self.where(), (x, z)) > 100:     # no door to stumble into
            self._basis(room)
            self.g.walk_to(x, z, strict=False, slides=True, halt_on_transition=True)

    def go_through(self, room: Room, to: Room) -> None:
        """Walk into the door that leads to ``to``. Whoever calls waits for the other room."""
        door = room.door_to(to)
        x, z = pathfind.region_goal(room.floor, door["zone"])
        try:
            self.g.route_cross(x, z, walkmesh=room.floor, zone=door["zone"], smooth=True, unstick=True, basis="prior",
                               prior=self._prior(room), avoid=[d["zone"] for d in room.doors if d is not door], timeout=60.0,
                               handoff=True)
        except HarnessError as err:
            self.g._log(f"  through the door {door.get('name')}: {err}")

    def _prior(self, room: Room) -> dict:
        """Which way each button leads in this room, by its own script."""
        twist = eventscan.scan_control_twist(room.script)
        return movement.key_move_basis(None if twist is None else twist[self.g._key_twist_operand()])

    def _basis(self, room: Room) -> dict:
        return self.g.calibrate_axes(prior=self._prior(room))

    # -- people
    def somebody_at(self, x: float, z: float) -> dict:
        """Who stands there and can be talked to."""
        st = self.g.wait_for(lambda s: s.objects is not None, timeout=10.0, what="the people of the room")
        near = sorted((o for o in st.objects if o.get("talk")), key=lambda o: math.dist((o["x"], o["z"]), (x, z)))
        if not near or math.dist((near[0]["x"], near[0]["z"]), (x, z)) > 200:
            raise Stop(f"Nobody to talk to stands near ({x:.0f}, {z:.0f}) in field {st.field_id}.")
        return near[0]

    def talk(self, room: Room, x: float, z: float) -> tuple:
        """Go to whoever stands at (x, z) and press the button until their menu opens: ``(what it says, its rows)``."""
        them = self.somebody_at(x, z)
        spots, tried = self._beside(room, them), []
        for spot in spots:
            self.go(room, *spot)
            tried.append(tuple(round(v) for v in self.where()))
            for _ in range(3):
                self._face(room, them)
                if self.g.interact(timeout=6.0) is not None:
                    try:
                        return self.rows(timeout=5.0)
                    except HarnessError:                             # a window without rows: somebody else, or a sign
                        self.g._log(f"  a window without rows: {self.g.advance()}")
                        break
        raise Stop(f"No menu opened beside ({them['x']:.0f}, {them['z']:.0f}). The player pressed the button at {tried}.")

    def _beside(self, room: Room, them: dict) -> list:
        """Places to stand and talk, the nearest way first: outside their body and inside the reach of a talk."""
        body, reach = them.get("r") or 152.0, them.get("talk_r") or 0.0
        d = max(body + 20.0, min(body + 40.0, reach - 20.0)) if reach else body + 40.0
        here, at, ways = self.where(), (them["x"], them["z"]), []
        level = None if room.floor is None else room.floor.point_on_walkmesh(*(round(v) for v in at))
        for deg in range(0, 360, 30) if level is not None else ():
            p = round(at[0] + d * math.cos(math.radians(deg))), round(at[1] + d * math.sin(math.radians(deg)))
            if room.floor.point_on_walkmesh(*p) == level and (room.floor.distance_to_boundary(*p) or 0) >= 90:
                way = pathfind.route_avoiding(room.floor, here, p, [z["zone"] for z in room.doors])
                if way:
                    ways.append((sum(math.dist(a, b) for a, b in zip([here, *way], way)), p))
        n = math.dist(here, at) or 1.0                               # last, or with no floor to read: straight towards them
        return [p for _far, p in sorted(ways)[:2]] + [(at[0] + (here[0] - at[0]) / n * d, at[1] + (here[1] - at[1]) / n * d)]

    def _face(self, room: Room, them: dict) -> None:
        if self.g.state.facing_status == "cannot":
            return
        basis, here = self._basis(room), self.where()
        to = them["x"] - here[0], them["z"] - here[1]
        ways = {"up": basis["v"], "right": basis["h"], "down": [-c for c in basis["v"]], "left": [-c for c in basis["h"]]}
        self.g.turn_in_place(max(ways, key=lambda k: ways[k][0] * to[0] + ways[k][1] * to[1]), 20)


# ---------------------------------------------------------------- the report
class Report:
    """What was tried and what came of it. One part for each point of the README's list."""

    def __init__(self, folder: Path, title: str, played: str = ""):
        self.folder, self.title, self.played, self.parts, self.g = Path(folder), title, played, [], None
        self.folder.mkdir(parents=True, exist_ok=True)

    def part(self, no: str, title: str, play, *, needs: str = "") -> bool:
        """Play one part. Whatever goes wrong in it is written down, and the next part goes on. ``needs`` = why it can't even
        start, if it can't."""
        row = {"no": no, "title": title, "rows": [], "looks": [], "stopped": "", "not_tried": needs, "seconds": 0}
        self.parts.append(row)
        if needs:
            return False
        print(f"\n== {no}. {title}")
        began, mark = time.time(), self.g.log_mark()
        try:
            play()
        except Exception as err:                                     # noqa: BLE001 -- every part gets its line
            row["stopped"] = str(err) if isinstance(err, (Stop, HarnessError)) else f"{type(err).__name__}: {err}"
            print(f"  STOPPED  {row['stopped']}")
            (self.folder / "stops.txt").open("a", encoding="utf-8").write(f"== {no}. {title}\n{traceback.format_exc()}\n")
            self.look("Where the test stopped", needed=False)
        try:
            bad = self.g.exceptions_since(mark)
            if bad:
                self.ok(False, "The game's logs have no new errors", "; ".join(f"{e.type}: {e.message}" for e in bad)[:600])
        except HarnessError as err:
            self.g._log(f"  the logs can't be read: {err}")
        row["seconds"] = round(time.time() - began)
        self.write()
        return self.came_out(row) == "RIGHT"

    def ok(self, good, what: str, seen="") -> bool:
        """One thing that was checked. ``what`` = how it should be, ``seen`` = how it is."""
        self.parts[-1]["rows"].append({"ok": bool(good), "what": what, "seen": listed(seen)})
        self.g.check(bool(good), what, listed(seen))
        return bool(good)

    def look(self, question: str, *, needed: bool = True) -> None:
        """A picture for a person to look at."""
        name = f"{len(self.parts):02d}-{len(self.parts[-1]['looks']) + 1}"
        try:
            shutil.copyfile(self.g.shot(name), self.folder / f"{name}.png")
            self.parts[-1]["looks"].append({"picture": f"{name}.png", "question": question, "needed": needed})
        except Exception as err:                                     # noqa: BLE001 -- a picture is no reason to stop
            print(f"  no picture: {err}")

    # -- the end
    @staticmethod
    def came_out(part: dict) -> str:
        if part["not_tried"]:
            return "NOT TRIED"
        return "WRONG" if part["stopped"] or not part["rows"] or not all(r["ok"] for r in part["rows"]) else "RIGHT"

    @property
    def right(self) -> bool:
        return bool(self.parts) and all(self.came_out(p) == "RIGHT" for p in self.parts)

    def text(self) -> str:
        n = [self.came_out(p) for p in self.parts]
        out = [self.title, f"{n.count('RIGHT')} right, {n.count('WRONG')} wrong, {n.count('NOT TRIED')} not tried",
               f"Rooms: {self.played}", ""]
        for p, came in zip(self.parts, n):
            out.append(f"{came:<9}  {p['no']}. {p['title']}")
            out += [f"           - {'yes' if r['ok'] else 'NO '}  {r['what']}" + (f"  [{r['seen']}]" if r["seen"] else "")
                    for r in p["rows"] if came == "WRONG"]
            out += [f"           {word}: {p[k]}" for k, word in (("stopped", "Stopped"), ("not_tried", "Why")) if p[k]]
        return "\n".join(out)

    def write(self) -> Path:
        told = {"title": self.title, "rooms": self.played, "parts": self.parts}
        (self.folder / "report.json").write_text(json.dumps(told, indent=1), encoding="utf-8")
        (self.folder / "report.txt").write_text(self.text() + "\n", encoding="utf-8")
        e, (title, counts, rooms) = html.escape, self.text().splitlines()[:3]
        page = [f"<h1>{e(title)}</h1><p><b>{e(counts)}</b></p><p>{e(rooms)}</p>"]
        eyes = [(p, k) for p in self.parts for k in p["looks"] if k["needed"]]
        if eyes:
            page.append("<h2>Please look at these yourself</h2>" + "".join(
                f'<figure><img src="{e(k["picture"])}"><figcaption>{e(p["no"])}. {e(k["question"])}</figcaption></figure>'
                for p, k in eyes))
        for p in self.parts:
            came = self.came_out(p)
            page.append(f'<h2 class="{came.split()[0].lower()}">{e(p["no"])}. {e(p["title"])}: {came.lower()}</h2>')
            page += [f"<p><b>{word}:</b> {e(p[k])}</p>" for k, word in (("stopped", "Stopped"), ("not_tried", "Why")) if p[k]]
            if p["rows"]:
                page.append("<table>" + "".join(
                    f'<tr class="{"right" if r["ok"] else "wrong"}"><td>{"yes" if r["ok"] else "NO"}</td>'
                    f'<td>{e(r["what"])}</td><td>{e(r["seen"])}</td></tr>' for r in p["rows"]) + "</table>")
            page += [f'<figure><img src="{e(k["picture"])}"><figcaption>{e(k["question"])}</figcaption></figure>'
                     for k in p["looks"] if not k["needed"]]
        out = self.folder / "report.html"
        out.write_text(PAGE.replace("{title}", e(self.title)).replace("{body}", "\n".join(page)), encoding="utf-8")
        return out


PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><title>{title}</title><style>
body { font: 16px/1.5 system-ui, sans-serif; max-width: 1000px; margin: 2em auto; padding: 0 1em }
body { color: #222; background: #fff }
h2 { margin-top: 2em; border-left: 8px solid #999; padding-left: .5em } h2.right { border-color: #2a7d3c }
h2.wrong { border-color: #b3261e } table { border-collapse: collapse; width: 100%; table-layout: fixed }
td { border-bottom: 1px solid #ddd; padding: .3em .6em; vertical-align: top } td:first-child { font-weight: bold; width: 2.5em }
tr.wrong td:first-child { color: #b3261e } tr.right td:first-child { color: #2a7d3c } td:last-child { color: #555; width: 55% }
figure { margin: 1em 0 } img { max-width: 100%; border: 1px solid #ccc }
</style><body>
{body}
</body></html>
"""
