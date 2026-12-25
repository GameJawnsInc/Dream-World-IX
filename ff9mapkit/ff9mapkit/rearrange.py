"""Rename, take out, put back and move the rooms of a campaign.

**A row's place in the file is what the player's save knows it by.** A room's story flags are numbered from the place of its
``[[field]]`` row in campaign.toml. A row that goes, or moves, hands its numbers to another room: doors stand open that nobody
opened, and scenes that nobody saw do not play. So nothing here takes a row out or moves one. A room that is taken out keeps
its row, which says ``removed = true``. A room that is moved is moved in ``[campaign] order``, a list of names that only decides
how the rooms are shown.

A new name for a room goes into every file of the kit that says the old one, in one go: the row, the room's folder and files,
the doors and links that name it, the floor plan, the script. Its field id stays, and that is what doors lead to and what a
save holds.

Every function works a :class:`Change` out and writes nothing. :meth:`Change.apply` makes it, whole or not at all.
"""
from __future__ import annotations

import contextlib
import copy
import json
import re
import tomllib
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path

from . import campaign as _campaign
from . import fsutil, tomlcache, tomltext
from .campaign import CampaignError
from .tomltext import Doc, edited, fmt


@dataclass
class Change:
    """A change to the files of a campaign, worked out and not made yet. ``edits`` = ``(path, its text now, its text then)``;
    ``moves`` = ``(path, new path)``, one after the other; ``says`` = what its author should know before it is made;
    ``leaves`` = the files that go on saying the old name."""
    edits: list = field(default_factory=list)
    moves: list = field(default_factory=list)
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
        then everything is as it was."""
        for path, before, _after in self.edits:
            if tomltext.read(path) != before:
                raise CampaignError(f"{path.name} was changed by something else just now. Nothing was written: try again.")
        undo: list = []
        try:
            for path, before, after in self.edits:
                fsutil.atomic_write_text(path, after, newline="")
                undo.append(partial(fsutil.atomic_write_text, path, before, newline=""))
            for old, new in self.moves:
                old.rename(new)
                undo.append(partial(new.rename, old))
        except OSError as e:
            for step in reversed(undo):
                with contextlib.suppress(OSError):
                    step()
            raise CampaignError(f"{e.strerror or e}: {Path(e.filename or '').name or 'a file'}. Another program may have it "
                                f"open. Everything is as it was.") from None
        finally:
            tomlcache.clear()                            # it knows a file by its time and size, and both can stay the same


def _read(path) -> str:
    """The text of a file that is to be changed. One that says a program writes it would be written over."""
    text = tomltext.read(path)
    if text.startswith("# Written by "):
        raise CampaignError(f"{Path(path).name} begins with \"{text.partition(chr(10))[0][2:].strip()}\"")
    return text


def _edit(path, change, prepare=None) -> "tuple | None":
    """``(path, text now, text then)`` of a TOML file once ``change`` was made to it, as parsed; None = it says so already.
    ``prepare`` puts in or takes out what is not only another value under the same key."""
    text = _read(path)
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
    raise CampaignError(f"the campaign has no room called {name}")


def take_out_room(campaign_toml, name: str) -> Change:
    """Take a room out of its campaign. Its row stays, and so do its files."""
    plan, room, there = _room(campaign_toml, name)
    if not there:
        raise CampaignError(f"{name} is out of the campaign already")
    if name == plan.entry_name:
        raise CampaignError(f"{name} is the campaign's first room. " + (
            "Make another room the first one, and then take it out." if len(plan.members) > 1 else
            "A campaign needs one: add another room, make that the first one, and then take this one out."))

    def mark(doc):
        if "removed" in tomllib.loads(doc.text)["field"][room.place]:
            return doc.set(("field",), "removed", True, nth=room.place)
        doc.insert(doc.own_end(("field",), nth=room.place), [f"removed = true   {_campaign._REMOVED_SAYS}"])

    out = Change([_edit(campaign_toml, lambda raw: raw["field"][room.place].update(removed=True), mark)])
    folder = Path(room.toml_rel).parent.as_posix()
    if into := ways_into(plan, room):
        out.says.append(f"{_list(into)} still lead{'s' * (len(into) == 1)} there. Change "
                        f"{'that' if len(into) == 1 else 'those'}: the campaign can't be built before.")
    out.says.append(f"Its files stay in {folder}/, and its row stays in campaign.toml, so no other room's story flags move. "
                    f"You can put it back.")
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
        raise CampaignError(f"{name} is in the campaign already")
    if (other := next((m for m in plan.members if m.new_id == room.new_id), None)) is not None:
        raise CampaignError(f"{name} has the field id {room.new_id}, and by now {other.name} has it too")
    if not (plan.root / room.toml_rel).is_file():
        raise CampaignError(f"{name} can't come back: {room.toml_rel} is not there any more")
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
        raise CampaignError(f"{name} is out of the campaign. Put it back first")
    if name == plan.entry_name:
        raise CampaignError(f"{name} is the first room already")
    text = _read(campaign_toml)
    drawn = _in_floorplan(plan.root, lambda d: d.update(entry=name) if any(r["name"] == name for r in d["rooms"]) else None)
    return Change([e for e in ((Path(campaign_toml), text, _campaign.set_start(text, room=name, entrance=0, card={})), drawn) if e])


def order_rooms(campaign_toml, names) -> Change:
    """List a campaign's rooms as ``names`` has them: all of them, once each."""
    plan, names = _campaign.load_campaign(campaign_toml), [str(n) for n in names]
    if sorted(names) != sorted(m.name for m in plan.members):
        raise CampaignError("the order has to name every room of the campaign, and each of them once")
    order = names if names != [m.name for m in plan.rows if m in plan.members] else None
    made = _edit(campaign_toml, lambda raw: _put(raw["campaign"], "order", order),
                 lambda doc: put_order(doc, ("campaign",), order, _campaign._ORDER_SAYS))
    return Change([made] if made else [])


def _put(table: dict, key: str, value) -> None:
    table.pop(key, None)
    if value is not None:
        table[key] = value


def put_order(doc: Doc, table: tuple, order: "list | None", says: str) -> None:
    """Give a table the ``order`` of what is listed below it. None = as the file has it, which needs no key."""
    if order is not None and not doc.about(*table, "order"):
        return doc.insert(doc.own_end(table), [says, f"order = {fmt(order)}"])
    doc.set(table, "order", order)


def rename_room(campaign_toml, old: str, new: str, *, drawing: bool = True) -> Change:
    """Give a room another name: in its campaign, in its own file, on its folder and its files, and wherever another file of
    the kit names it. Its field id stays. ``drawing`` False = the floor plan says what it is called already."""
    plan, room, _there = _room(campaign_toml, old)
    here, new = plan.root.resolve(), _campaign._validate_member_name(new)
    if new == old:
        raise CampaignError(f"it is called {old} already")
    if (other := next((m for m in plan.rows if m is not room and m.name.upper() == new.upper()), None)) is not None:
        raise CampaignError(f"the campaign has a room called {other.name}"
                            + (", which was taken out of it" if other in plan.removed else "") + " already")
    if there := _named_beside(plan, new):
        raise CampaignError(f"{there} has a room called {new.upper()}, and the game finds a room's files by that name")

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
            raise CampaignError(f"{wanted.relative_to(here).as_posix()} is there already")
        out.moves.append((path, wanted))
    at = (to / files.get(rel.name, rel.name)).relative_to(here).as_posix()

    def in_campaign(raw):
        head = raw["campaign"]
        _swap(head, old, new, "entry_field")
        head.update({"order": [new if n == old else n for n in head["order"]]} if "order" in head else {})
        raw["field"][room.place].update(name=new, toml=at)
        for row in raw.get("edge", []):
            _swap(row, old, new, "from", "to")
        for row in raw.get("seam", []):
            _swap(row, old, new, "from", "frm", "to_member")

    def in_room(raw):
        if isinstance(raw.get("field"), dict) and "name" in raw["field"]:
            raw["field"]["name"] = new
        _each_text(raw, lambda s: files.get(s, s))

    out.edits.append(_edit(campaign_toml, in_campaign))
    if (here / rel).is_file():
        out.edits.append(_edit(here / rel, in_room))
        out.edits += [_edit(p, lambda raw: _each_text(raw, lambda s: files.get(s, s)))
                      for p in [(here / rel).with_name(rel.name.replace(".field.toml", ".scene.toml"))]
                      if p != here / rel and p.is_file()]
    for path in _journeys_with(here):
        out.edits.append(_edit(path, partial(_in_journeys, path.parent, here, old, new, (here / rel, at))))
    if (here / "story.toml").is_file():
        out.edits.append(_edit(here / "story.toml", partial(_in_story, old, new)))
    if drawing:
        out.edits.append(_in_floorplan(here, partial(_in_drawing, old, new)))
    out.edits = [e for e in out.edits if e]
    out.says = [f"Doors and saves know the room by its number, {room.new_id}, which stays.",
                "The game has the new name after the next deploy of the whole campaign, and a restart."]
    out.leaves = [out.path(p).relative_to(here).as_posix()
                  for p in _still_says(here, old, {p: after for p, _before, after in out.edits})]
    return out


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
                                                                 for j in m.journeys for f in j.campaigns)]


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
    """:func:`_edit` for the drawing. A program writes that file, and it has no comments."""
    text, plan = _drawing(here)
    if not plan:
        return None
    change(plan)
    return (here / _FLOORPLAN, text, json.dumps(plan, indent=2)) if json.loads(text) != plan else None


# ---------------------------------------------------------------- what else speaks of a room
def ways_into(plan, room) -> list:
    """Every way into a room, in words: from the other rooms of its campaign, and from the campaigns beside it."""
    from . import journey
    from .idsites import dest_ids, ways
    out: dict = {}
    beside = journey.joined_beside(plan.root, {m.new_id for m in plan.members})
    for who, raw in (*((m.name, raw) for _i, m, raw in _campaign._member_tomls(plan, plan.root) if m.name != room.name),
                     *(((f"{f}/{m.name}", raw) for f, p in beside.plans.items() for _i, m, raw in _campaign._member_tomls(p, p.root))
                       if beside else ())):
        found = [w.what for w in ways(raw) if w.dest == room.new_id]
        found += ["lost fight" for _what, dest, is_way in dest_ids(raw) if dest == room.new_id and not is_way]
        for what in found:
            out.setdefault((who, what), None)
    return [f"{who}'s {what}" for who, what in out]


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


def _still_says(here: Path, name: str, then: dict) -> list:
    """The files of a campaign's folder that go on naming a room: comments, notes, scripts of its author's own. ``then`` =
    what some of them will say."""
    names = [name] + [name.lower()] * bool(re.search(r"[_\d]", name))          # `cave` in a note is a cave
    word = re.compile(rf"(?<![A-Za-z0-9_])(?:{'|'.join(map(re.escape, dict.fromkeys(names)))})(?![A-Za-z0-9_])")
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
