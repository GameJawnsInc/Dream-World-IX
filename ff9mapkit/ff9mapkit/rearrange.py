"""Rename, take out, put back and move the rooms of a campaign, and the stories of a hub.

**A player's save knows a room and a story by numbers**: a room by its block of story flags, a story by the record where the
hub finds the room the player left. A row can say its number (``flags`` in a ``[[field]]`` row of campaign.toml, ``save`` in a
``[[journey]]`` row of journeys.toml), and nobody else may ever get that one. In a file whose rows say none, the numbers follow
from the places of the rows. A row that goes, or moves, then hands its numbers to another: doors stand open that nobody opened,
scenes that nobody saw do not play, and *Continue* leads into the wrong story. So nothing here takes a row out or moves one.
What is taken out keeps its row, which says ``removed``. What is moved is moved in the ``order`` of ``[campaign]`` or
``[hub]``, a list that only decides how it is shown.

A new name for a room goes into every file of the kit that says the old one, in one go: the row, the room's folder and files,
the doors and links that name it, the floor plan, the script. Its field id stays, and that is what doors lead to and what a
save holds. The files know a story by its id, and a save by its number, so a new name for one is a new line in the hub's menu.

Every function works a :class:`Change` out and writes nothing. :meth:`Change.apply` makes it, whole or not at all.
"""
from __future__ import annotations

import contextlib
import copy
import json
import os
import re
import tomllib
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path

from . import campaign as _campaign
from . import fsutil, tomlcache, tomltext
from .campaign import CampaignError
from .flags import STORY_FINISHED
from .tomltext import Doc, edited, fmt


@dataclass
class Change:
    """A change to the files of a campaign or a hub, worked out and not made yet. ``edits`` = ``(path, its text now, its text then)``;
    ``moves`` = ``(path, new path)``, one after the other; ``tells`` = ``(file, what it says then)``, for a change to many
    files; ``says`` = what its author should know before it is made; ``leaves`` = the files that go on saying the old name, or
    the old numbers."""
    edits: list = field(default_factory=list)
    moves: list = field(default_factory=list)
    tells: list = field(default_factory=list)
    says: list = field(default_factory=list)
    leaves: list = field(default_factory=list)

    def path(self, p: Path) -> Path:
        """Where a file of today is once the change is made."""
        for old, new in self.moves:
            if p == old or old in p.parents:
                p = new / p.relative_to(old)
        return p

    def apply(self) -> None:
        """Make it. Raises :class:`CampaignError` when a file says something else by now, or cannot be written or renamed:
        then everything is as it was. What another program has open is waited for, a second at most."""
        for path, before, _after in self.edits:
            if tomltext.read(path) != before:
                raise CampaignError(f"{path.name} was changed by something else just now. Nothing was written: try again.")
        steps = [(partial(fsutil.atomic_write_text, path, after, newline=""),
                  partial(fsutil.atomic_write_text, path, before, newline="")) for path, before, after in self.edits]
        steps += [(partial(_move, old, new), partial(_move, new, old)) for old, new in self.moves]
        undo: list = []
        try:
            for step, back in steps:
                fsutil.retry(step, tries=20)
                undo.append(back)
        except OSError as e:
            for back in reversed(undo):
                with contextlib.suppress(OSError):
                    fsutil.retry(back, tries=20)
            raise CampaignError(f"{e.strerror or e}: {Path(e.filename or '').name or 'a file'}. Another program may have it "
                                f"open. Everything is as it was.") from None
        finally:
            tomlcache.clear()                            # it knows a file by its time and size, and both can stay the same


def _move(old: Path, new: Path) -> None:
    """Rename a file or a folder. Windows refuses that for a folder that a program is in, and that program can be this one:
    picking a file in an "Open" window of Windows leaves the app in the file's folder. Then it steps out."""
    try:
        old.rename(new)
    except PermissionError:
        here = Path.cwd().resolve()
        if old != here and old not in here.parents:
            raise
        os.chdir(old.parent)
        old.rename(new)


def _read(path) -> str:
    """The text of a file that is to be changed. One that says a program writes it would be written over."""
    text = tomltext.read(path)
    if by := written_by(text):
        raise CampaignError(f"{Path(path).name} begins with \"{by}\"")
    return text


def written_by(text: str) -> str:
    """What a file says of the program that writes it, in its first line. ``""`` for one that people write."""
    return text.partition("\n")[0][2:].strip() if text.startswith("# Written by ") else ""


def _edit(path, change, prepare=None, *, made=False) -> "tuple | None":
    """``(path, text now, text then)`` of a TOML file once ``change`` was made to it, as parsed; None = it says so already.
    ``prepare`` puts in or takes out what is not only another value under the same key. ``made`` = also in one that a
    program writes."""
    text = tomltext.read(path) if made else _read(path)
    have, doc = tomllib.loads(text), Doc(text)
    want = copy.deepcopy(have)
    change(want)
    if want == have:
        return None
    try:
        prepare(doc) if prepare else doc.tell(want)
        return Path(path), text, edited(doc, want)
    except ValueError as e:
        raise CampaignError(f"{Path(path).name}: {e}") from None


# ---------------------------------------------------------------- rooms
def _room(campaign_toml, name) -> tuple:
    """The campaign, its room called ``name``, and whether that one is in the campaign."""
    plan = _campaign.load_campaign(campaign_toml)
    for rooms, there in ((plan.members, True), (plan.removed, False)):
        if (m := next((m for m in rooms if m.name == name), None)) is not None:
            return plan, m, there
    raise CampaignError(f"The campaign has no room called {name}.")


def take_out_room(campaign_toml, name: str) -> Change:
    """Take a room out of its campaign. Its row stays, and so do its files."""
    plan, room, there = _room(campaign_toml, name)
    if not there:
        raise CampaignError(f"{name} is out of the campaign already.")
    if name == plan.entry_name:
        raise CampaignError(f"{name} is the campaign's first room. " + (
            "Make another room the first one, and then remove this one." if len(plan.members) > 1 else
            "A campaign needs one: add another room, make that the first one, and then remove this one."))

    def mark(doc):
        if "removed" in tomllib.loads(doc.text)["field"][room.place]:
            return doc.set(("field",), "removed", True, nth=room.place)
        doc.insert(doc.own_end(("field",), nth=room.place), [f"removed = true   {_campaign.removed_says(plan)}"])

    out = Change([_edit(campaign_toml, lambda raw: raw["field"][room.place].update(removed=True), mark)])
    folder = Path(room.toml_rel).parent.as_posix()
    if into := ways_into(plan, room):
        out.says.append(f"{_list(into)} still lead{'s' * (len(into) == 1)} there. Change "
                        f"{'that' if len(into) == 1 else 'those'}: the campaign can't be built before.")
    out.says.append(f"Its files stay in {folder}/, and its row stays in campaign.toml, so "
                    + ("that no other room gets its story flags" if plan.numbered else "no other room's story flags move")
                    + ". You can put it back.")
    out.says.append("A save made in that room can't be loaded while it is out.")
    if n := _scenes_in(plan.root, name):
        out.says.append(f"story.toml still has {n} scene{'s' * (n != 1)} there.")
    if any(r.get("id") == room.new_id for r in _drawing(plan.root)[1].get("rooms", [])):
        out.says.append("The floor plan still has it. Delete it there too, or the next Compose puts it back.")
    return out


def put_back_room(campaign_toml, name: str) -> Change:
    """Put a room that was taken out back into its campaign, at the place it had."""
    plan, room, there = _room(campaign_toml, name)
    if there:
        raise CampaignError(f"{name} is in the campaign already.")
    if (other := next((m for m in plan.members if m.new_id == room.new_id), None)) is not None:
        raise CampaignError(f"{name} has the field id {room.new_id}, and by now {other.name} has it too.")
    if not (plan.root / room.toml_rel).is_file():
        raise CampaignError(f"{name} can't come back: {room.toml_rel} is not there any more.")
    return Change([_edit(campaign_toml, lambda raw: raw["field"][room.place].pop("removed"),
                         lambda doc: doc.set(("field",), "removed", None, nth=room.place))])


def put_back(plan, manifest_dir, name: str) -> "_campaign.Member":
    """:func:`put_back_room`, made: ``plan`` is the campaign as it is then."""
    path = Path(manifest_dir) / "campaign.toml"
    put_back_room(path, name).apply()
    vars(plan).update(vars(_campaign.load_campaign(path)))
    return next(m for m in plan.members if m.name == name)


def first_room(campaign_toml, name: str) -> Change:
    """Let a campaign start in another of its rooms, where its scene.toml puts the player (entrance 0)."""
    plan, _member, there = _room(campaign_toml, name)
    if not there:
        raise CampaignError(f"{name} is out of the campaign. Put it back first.")
    if name == plan.entry_name:
        raise CampaignError(f"{name} is the first room already.")
    return start(campaign_toml, _campaign.set_start(_read(campaign_toml), room=name, entrance=0, card={}))


def start(campaign_toml, text: str) -> Change:
    """Let a campaign start as ``text`` says, its campaign.toml with another first room or card. The floor plan names the first
    room too, and the next Compose would bring back the one it names."""
    path = Path(campaign_toml)
    name = tomllib.loads(text)["campaign"].get("entry_field")
    drawn = _in_floorplan(path.parent, lambda d: d.update(entry=name) if any(r.get("name") == name for r in d["rooms"]) else None)
    return Change([e for e in ((path, tomltext.read(path), text), drawn) if e])


def order_rooms(campaign_toml, names) -> Change:
    """List a campaign's rooms as ``names`` has them: all of them, once each."""
    plan, names = _campaign.load_campaign(campaign_toml), [str(n) for n in names]
    if sorted(names) != sorted(m.name for m in plan.members):
        raise CampaignError("The order has to name every room of the campaign, and each of them once.")
    order = names if names != [m.name for m in plan.rows if m in plan.members] else None
    made = _edit(campaign_toml, lambda raw: _put(raw["campaign"], "order", order),
                 lambda doc: put_order(doc, ("campaign",), order, "" if plan.numbered else _campaign._ORDER_SAYS))
    return Change([made] if made else [])


def _put(table: dict, key: str, value) -> None:
    table.pop(key, None)
    if value is not None:
        table[key] = value


def put_order(doc: Doc, table: tuple, order: "list | None", says: str) -> None:
    """Give a table the ``order`` of what is listed below it. None = as the file has it, which needs no key."""
    if order is not None and not doc.about(*table, "order"):
        return doc.insert(doc.own_end(table), [*filter(None, [says]), f"order = {fmt(order)}"])
    doc.set(table, "order", order)


def rename_room(campaign_toml, old: str, new: str, *, drawing: bool = True) -> Change:
    """Give a room another name: in its campaign, in its own file, on its folder and its files, and wherever another file of
    the kit names it. Its field id stays, and its row keeps the old name as well: the mod folders that have the room have it
    under that one. ``drawing`` False = the floor plan says what it is called already."""
    plan, room, _there = _room(campaign_toml, old)
    here, new = plan.root.resolve(), _campaign._validate_member_name(new)
    if new == old:
        raise CampaignError(f"The room is called {old} already.")
    if (other := next((m for m in plan.rows if m is not room and m.name.upper() == new.upper()), None)) is not None:
        raise CampaignError(f"The campaign has a room called {other.name} already"
                            f"{', one that was taken out of it' if other in plan.removed else ''}.")
    if there := _named_beside(plan, new):
        raise CampaignError(f"{there} has a room called {new.upper()}, and the game finds a room's files by that name.")

    out, rel = Change(), Path(room.toml_rel)
    folder, stems = (here / rel).parent, {old: new, old.lower(): new.lower()}
    files = {}                                           # what stands beside the room's file under its name -> its new name
    for p in sorted(folder.iterdir()) if folder.is_dir() and folder != here else ():
        stem, dot, rest = p.name.partition(".")
        if dot and stem in stems and p.is_file():
            files[p.name] = f"{stems[stem]}.{rest}"
    to = folder.with_name(new) if folder != here and folder.name.upper() == old.upper() else folder
    for path, wanted in [(folder / a, folder / b) for a, b in files.items()] + [(folder, to)] * (to != folder):
        if wanted.exists() and not wanted.samefile(path):
            raise CampaignError(f"{wanted.relative_to(here).as_posix()} is there already.")
        out.moves.append((path, wanted))
    at = (to / files.get(rel.name, rel.name)).relative_to(here).as_posix()

    def in_campaign(raw):
        head = raw["campaign"]
        _swap(head, old, new, "entry_field")
        head.update({"order": [new if n == old else n for n in head["order"]]} if "order" in head else {})
        raw["field"][room.place].update(name=new, toml=at, was=[n for n in (*room.was, old) if n != new])
        for row in raw.get("edge", []):
            _swap(row, old, new, "from", "to")
        for row in raw.get("seam", []):
            _swap(row, old, new, "from", "frm", "to_member")

    def write(doc):
        want = tomllib.loads(doc.text)
        noted = "was" in want["field"][room.place]
        in_campaign(want)
        doc.tell(want)
        if not noted:
            doc.insert(doc.own_end(("field",), nth=room.place), [f"was = {fmt([old])}   {_campaign._WAS_SAYS}"])

    def in_room(raw):
        if isinstance(raw.get("field"), dict) and "name" in raw["field"]:
            raw["field"]["name"] = new
        _each_text(raw, lambda s: files.get(s, s))

    out.edits.append(_edit(campaign_toml, in_campaign, write))
    if (here / rel).is_file():
        out.edits.append(_edit(here / rel, in_room))
        out.edits += [_edit(p, lambda raw: _each_text(raw, lambda s: files.get(s, s)))
                      for p in [(here / rel).with_name(rel.name.replace(".field.toml", ".scene.toml"))]
                      if p != here / rel and p.is_file()]
    for path in sorted(folder.glob("*.trace.json")) if folder != here else ():
        out.edits.append(_edit_json(path, partial(_in_trace, old, new, out)))
    for path in _journeys_with(here):
        out.edits.append(_edit(path, partial(_in_journeys, path.parent, here, old, new, (here / rel, at))))
    if (here / "story.toml").is_file():
        out.edits.append(_edit(here / "story.toml", partial(_in_story, old, new)))
    if drawing:
        out.edits.append(_in_floorplan(here, partial(_in_drawing, old, new)))
    out.edits = [e for e in out.edits if e]
    out.says = room_name_says(room)
    out.leaves = [out.path(p).relative_to(here).as_posix()
                  for p in _still_says(here, _names(old), {p: re.sub(r"(?m)^was *=.*", "", after)
                                                           for p, _before, after in out.edits})]
    return out


def room_name_says(room) -> list:
    """What to know before a room gets another name, whichever it is."""
    return [f"Doors and saves know the room by its number, {room.new_id}, which stays.",
            "The game has the new name after the next deploy, and a restart."]


def _swap(row: dict, old, new, *keys) -> None:
    row.update({k: new for k in keys if row.get(k) == old})


def _each_text(node, change) -> None:
    """Put ``change`` to every text value in a parsed file."""
    for k, v in list(node.items() if isinstance(node, dict) else enumerate(node)):
        if isinstance(v, str):
            node[k] = change(v)
        elif isinstance(v, (dict, list)):
            _each_text(v, change)


def _journeys_with(here: Path) -> list:
    """The ``journeys.toml`` files that list the campaign in this folder."""
    from . import journey
    return [m.path for m in journey._manifests_near(here) if any((m.root / f).resolve() == here
                                                                 for j in m.rows for f in j.campaigns)]


def _in_journeys(root: Path, here: Path, old, new, moved, raw: dict) -> None:
    """The rows that start in the room or link to it, and a hub that is this room."""
    def ref(value, *keys):
        if isinstance(value, dict) and "campaign" in value and (root / str(value["campaign"])).resolve() == here:
            _swap(value, old, new, *keys)

    for row in raw.get("journey", []):
        ref(row.get("entry"), "field")
        for link in row.get("link", []):
            ref(link.get("from"), "field", "seam")
            ref(link.get("to"), "field")
    hub = raw.get("hub")
    if isinstance(hub, dict) and hub.get("room") and (root / str(hub["room"])).resolve() == moved[0]:
        hub["room"] = (here / moved[1]).relative_to(root.resolve()).as_posix()


def _in_trace(old, new, change: Change, record: dict) -> None:
    """The name that the Trace tab generates a room under that was made from a picture, and what it finds in the room's folder."""
    def there(s):
        p = change.path(Path(s))
        return s if p == Path(s) else str(p)

    _swap(record, old, new, "name")
    _each_text(record, there)


def _in_story(old, new, raw: dict) -> None:
    """The script's list of rooms, and the room of everything that plays in one."""
    for row in raw.get("room", []):
        _swap(row, old, new, "name")
    for table in ("scene", "ate", "talk", "line_change", "examine_change"):
        for row in raw.get(table, []):
            for part in (row, *(row.get("part") or [])):
                _swap(part, old, new, "room")


def _in_drawing(old, new, plan: dict) -> None:
    for row in plan["rooms"]:
        _swap(row, old, new, "name")
    for row in plan.get("doors") or []:
        _swap(row, old, new, "a", "b")
    _swap(plan, old, new, "entry")


def _drawing(here: Path) -> "tuple[str, dict]":
    """The drawing that the Floorplan tab makes the campaign in a folder from: its text, and what is in it; ``("", {})`` =
    there is none, or it is no drawing, and then the tab says so."""
    try:
        text = tomltext.read(here / _FLOORPLAN)
        plan = json.loads(text)
        drawn = isinstance(plan, dict) and isinstance(plan.get("rooms"), list) and all(isinstance(r, dict) for r in plan["rooms"])
        return (text, plan) if drawn else ("", {})
    except (OSError, ValueError):
        return "", {}


def _in_floorplan(here: Path, change) -> "tuple | None":
    return _edit_json(here / _FLOORPLAN, change) if _drawing(here)[1] else None


def _edit_json(path: Path, change) -> "tuple | None":
    """:func:`_edit` for a file that a tab of the app writes: it has no comments. None too when it is no such file."""
    try:
        text = tomltext.read(path)
        have = json.loads(text)
    except (OSError, ValueError):
        return None
    if not isinstance(have, dict):
        return None
    want = copy.deepcopy(have)
    change(want)
    return (path, text, json.dumps(want, indent=2)) if want != have else None


# ---------------------------------------------------------------- stories
def _story(journeys_toml, jid) -> tuple:
    """The journeys.toml, its row called ``jid``, and whether that one is in the hub."""
    from . import journey
    man = journey.load_journeys(journeys_toml)
    for rows, there in ((man.journeys, True), (man.removed, False)):
        if (j := next((j for j in rows if j.id == jid), None)) is not None:
            return man, j, there
    raise CampaignError(f"The hub has no story {jid!r}.")


def take_out_story(journeys_toml, jid: str) -> Change:
    """Take a story out of its hub. Its row stays, and says what its campaigns were numbered from: those can change then, or
    go, without a word to the stories below."""
    from . import journey
    man, j, there = _story(journeys_toml, jid)
    if not there:
        raise CampaignError(f"{j.name} is out of the hub already.")
    k, numbers, gone = j.place, [], []
    for f in j.campaigns:
        path = journey._campaign_path(man.root, f)
        if not path.is_file():
            gone.append(f)
        try:
            numbers.append((journey.Numbers.of(_campaign.load_campaign(path)) if path.is_file() else journey.Numbers(0)).said())
        except (OSError, ValueError, KeyError, TypeError) as e:
            raise CampaignError(f"{f}/campaign.toml can't be read, and the row has to say which story flags it has. Put that "
                                f"right first: {e}") from None
    said = numbers or True

    def mark(doc):
        if "removed" in tomllib.loads(doc.text)["journey"][k]:
            return doc.set(("journey",), "removed", said, nth=k)
        doc.insert(doc.own_end(("journey",), nth=k), [f"removed = {fmt(said)}   {journey.removed_says(man)}"])

    out = Change([_edit(journeys_toml, lambda raw: raw["journey"][k].update(removed=said), mark)])
    rooms = _rooms_around(man, without=j)
    if named := [who for who, raw in rooms if jid in _offered(raw)]:
        out.says.append(f"{_list(named)} name{'s' * (len(named) == 1)} it in a menu. Take it out there too: "
                        f"{'that room' if len(named) == 1 else 'those rooms'} can't be built before.")
    if waiting := [who for who, raw in rooms if _waits_for(raw, jid)]:
        out.says.append(f"{_list(waiting)} wait{'s' * (len(waiting) == 1)} for the end of it ({jid}.finished). Take that out "
                        f"there too: {'that room' if len(waiting) == 1 else 'those rooms'} can't be built before.")
    plans = journey._readable_plans(man, [j])
    if into := _leads(rooms, {m.new_id for p in plans.values() for m in p.members}):
        out.says.append(f"{_list(into)} still lead{'s' * (len(into) == 1)} into it. Change "
                        f"{'that' if len(into) == 1 else 'those'}, or the player ends up in front of a black screen.")
    if gone:
        out.says.append(f"There is no campaign in {_list(f + '/' for f in gone)}. If the game has this story, put that folder "
                        f"back first and take the story out then: without it nothing here knows which story flags it had, "
                        f"and " + ("the stories below would get other ones." if journey.home_of(man).windows else
                                   "another room could get them."))
    stay = [f + "/" for f in j.campaigns if f not in gone]
    out.says.append((f"Its rooms stay in {_list(stay)}, and its" if stay else "Its") + " row stays in the journeys.toml, so "
                    + ("that no other story gets its place in a save" if man.numbered else
                       "no other story's place in a save moves") + ". You can put it back.")
    if j.campaigns:
        out.says.append("A save made inside it can't be loaded while it is out.")
    return out


def put_back_story(journeys_toml, jid: str) -> Change:
    """Put a story that was taken out back into its hub, at the place it had."""
    from . import journey
    man, j, there = _story(journeys_toml, jid)
    if there:
        raise CampaignError(f"{j.name} is in the hub already.")
    for f in j.campaigns:
        has = next((o for o in man.journeys if f in o.campaigns and j.card is not None and o.card is not None), None)
        if has is not None:
            raise CampaignError(f"By now {f} is in the story {has.name}, and a campaign can be in one story only.")
        if (f not in j.held or j.held[f].rooms) and not journey._campaign_path(man.root, f).is_file():
            raise CampaignError(f"{j.name} can't come back: there is no campaign in {f}/ any more.")
    return Change([_edit(journeys_toml, lambda raw: raw["journey"][j.place].pop("removed"),
                         lambda doc: doc.set(("journey",), "removed", None, nth=j.place))])


def order_stories(journeys_toml, ids) -> Change:
    """List the stories of a hub as ``ids`` has them: all of them, once each."""
    from . import journey
    man, ids = journey.load_journeys(journeys_toml), [str(i) for i in ids]
    if not man.hub:
        raise CampaignError(f"{man.path.name} has no [hub], so there is no menu to put in order.")
    if sorted(ids) != sorted(j.id for j in man.journeys):
        raise CampaignError("The order has to name every story of the hub, and each of them once.")
    order = ids if ids != [j.id for j in man.rows if j.held is None] else None
    made = _edit(journeys_toml, lambda raw: _put(raw["hub"], "order", order),
                 lambda doc: put_order(doc, ("hub",), order, journey.order_says(man)))
    out = Change([made] if made else [])
    if named := [who for who, raw in _rooms_around(man) if _offered(raw)]:
        out.says.append(f"The menu in {_list(named)} names its stories one by one, and keeps the order it has there.")
    return out


#: What stands above ``own_things`` where the kit writes it.
_OWN_THINGS_SAY = "# Every story keeps its own levels, gear, items and gil. It begins with those of a New Game."


def own_things(journeys_toml, on: bool) -> Change:
    """Give every story of a hub its own levels, gear, items and gil (:mod:`ff9mapkit.things`), or all of them one set again."""
    from . import journey
    man = journey.load_journeys(journeys_toml)
    if not man.hub:
        raise CampaignError(f"{man.path.name} has no [hub].")
    if on and not any(j.card is not None for j in man.journeys):
        raise CampaignError("No story of this hub remembers where the player left it, so none can keep things of its own. "
                            "Make the hub a home first.")

    def write(doc: Doc) -> None:
        if on and not doc.about("hub", "own_things"):
            return doc.insert(doc.own_end(("hub",)), [_OWN_THINGS_SAY, "own_things = true"])
        doc.set(("hub",), "own_things", True if on else None)
    made = _edit(journeys_toml, lambda raw: _put(raw["hub"], "own_things", True if on else None), write)
    out = Change([made] if made else [])
    out.says += ["Coming home changes nothing. When the player picks another story, they get what they had in that one.",
                 "A story begins with the levels, gear, items and gil of a New Game, and then its first room gives what its "
                 "[[on_entry]] says.",
                 "A save in which a story is under way goes on with what the player has.",
                 "The computer has played it in the game with two short stories, also with a save from the middle of a "
                 "normal game. Nobody has tried it with one from the end of the game."] if on else [
        "What the player carries stays with them, in every story. What they had in the other stories stays in the save, and nobody "
        "gets it while this is off."]
    return out


def rename_story(journeys_toml, jid: str, name: str) -> Change:
    """Give a story another name in the hub's menu: on the card of its first campaign, or in its row when that is what says
    it. Its id stays."""
    from . import journey
    man, j, _there = _story(journeys_toml, jid)
    name, k = " ".join(str(name).split()), j.place
    if not name:
        raise CampaignError("A story needs a name.")
    if name == j.name:
        raise CampaignError(f"The story is called {j.name} already.")
    if j.card is None:
        made = _edit(journeys_toml, lambda raw: raw["journey"][k].update(name=name),
                     lambda doc: doc.set(("journey",), "name", name, nth=k))
    else:
        path = journey._campaign_path(man.root, j.campaigns[0])
        if not path.is_file():
            raise CampaignError(f"Its name is on the card in {j.campaigns[0]}/campaign.toml, and there is no campaign yet.")
        plan, text = _campaign.load_campaign(path), _read(path)
        made = path, text, _campaign.set_start(text, room=plan.entry_name, entrance=plan.entry_entrance, card={"name": name},
                                               folder=path.parent)
    return Change([made], says=story_name_says(jid))


def story_name_says(jid: str) -> list:
    """What to know before a story gets another name, whichever it is."""
    return [f"Only the name in the hub's menu changes. In the files it goes on being called {jid}.",
            "The game shows the new name after the next deploy of the hub."]


# ---------------------------------------------------------------- what else speaks of a room, or of a story
def ways_into(plan, room) -> list:
    """Every way into a room, in words: from the other rooms of its campaign, and from the campaigns beside it."""
    from . import journey
    beside = journey.joined_beside(plan.root, {m.new_id for m in plan.members})
    return _leads([*((m.name, raw) for _i, m, raw in _campaign._member_tomls(plan, plan.root) if m.name != room.name),
                   *(_rooms_of(beside.plans) if beside else ())], {room.new_id})


def _leads(rooms, ids) -> list:
    """Every way that leads out of these rooms, ``(what it is called, its file)`` each, to one of these field ids, in
    words."""
    from .idsites import dest_ids, ways
    out: dict = {}
    for who, raw in rooms:
        found = [w.what for w in ways(raw) if w.dest in ids]
        found += ["lost fight" for _what, dest, is_way in dest_ids(raw) if dest in ids and not is_way]
        for what in found:
            out.setdefault((who, what), None)
    return [f"{who}'s {what}" for who, what in out]


def _rooms_of(plans: dict) -> list:
    return [(f"{f}/{m.name}", raw) for f, p in plans.items() for _i, m, raw in _campaign._member_tomls(p, p.root)]


def _rooms_around(man, without=None) -> list:
    """The rooms of a hub and of its stories, ``(what it is called, its file)`` each; ``without`` = of the others only."""
    from . import journey
    plans = {**journey._readable_plans(man, [j for j in man.journeys if j is not without]),
             **{f: p for f, p in journey._readable_plans(man).items() if f == man.hub_campaign}}
    out = _rooms_of({f: p for f, p in plans.items() if without is None or f not in without.campaigns})
    if man.hub_room is not None and not man.hub_campaign:
        with contextlib.suppress(OSError, tomllib.TOMLDecodeError):
            out.insert(0, ("the hub's room", _campaign.load_toml(man.hub_room)))
    return out


def _offered(raw: dict) -> list:
    """The journeys that the menus of a room name one by one."""
    from . import hometoml
    return hometoml.named(raw)


def _waits_for(tables, jid: str) -> bool:
    """Whether something in a room's tables is there, or not there, once the story ``jid`` is finished."""
    if isinstance(tables, dict):
        return any(_waits_for(v, jid) for v in tables.values())
    if isinstance(tables, list):
        return any(_waits_for(v, jid) for v in tables)
    return isinstance(tables, str) and tables.strip().casefold() == f"{jid}{STORY_FINISHED}".casefold()


def _named_beside(plan, name: str) -> str:
    """The campaign that a journey joins this one with and that has a room called ``name``, or ``""``."""
    from . import journey
    beside = journey.joined_beside(plan.root, {m.new_id for m in plan.members})
    return next((f for f, p in (beside.plans if beside else {}).items() for m in p.members
                 if _campaign.built_name(p.root, m).upper() == name.upper()), "")


def _scenes_in(folder: Path, name: str) -> int:
    """How many scenes of the campaign's script play in a room."""
    from . import storyfile
    try:
        story, _problems = storyfile.load(folder / storyfile.FILE_NAME)
    except (storyfile.StoryError, OSError, ValueError):
        return 0
    return sum(name in storyfile.beat_rooms("scene", s) for s in story["scene"])


_FLOORPLAN = "floorplan.json"                            # floorplan.SIDECAR: that module takes a while to import
_TEXT = {".toml", ".py", ".md", ".json", ".txt", ".html", ".ps1", ".csv"}
_MADE = {"dist", "out", "__pycache__", "node_modules", "scroll_out", "backups"}


def _names(name: str) -> list:
    """How a file can name a room."""
    return [name] + [name.lower()] * bool(re.search(r"[_\d]", name))           # `cave` in a note is a cave


def _still_says(here: Path, words, then: dict) -> list:
    """The files of a campaign's folder that go on saying one of ``words``: comments, notes, scripts of its author's own.
    ``then`` = what some of them will say."""
    if not (words := [*words]):
        return []
    word = re.compile(rf"(?<![A-Za-z0-9_])(?:{'|'.join(map(re.escape, dict.fromkeys(words)))})(?![A-Za-z0-9_])")
    out = []
    for p in sorted(here.rglob("*")):
        inside = p.relative_to(here)
        if p.suffix.lower() not in _TEXT or not p.is_file() or _MADE & set(inside.parts[:-1]) or inside.parts[0][:1] == ".":
            continue
        try:
            text = then.get(p) or p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if word.search(text):
            out.append(p)
    return out


def _list(words) -> str:
    words = list(words)
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} and {words[-1]}"
