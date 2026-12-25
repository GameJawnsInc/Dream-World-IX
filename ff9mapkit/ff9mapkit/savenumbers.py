"""The numbers that a player's save knows a mod by, written into its files: the story flags of a room, in its ``[[field]]`` row
of campaign.toml (``flags = N``); the number of a story, in its ``[[journey]]`` row of journeys.toml (``save = N``); and in a
room the story flag of everything that happens once, in its own row (``flag = N``).

A file that says them can be changed in every other way, and saves go on: rooms can be added, moved and taken out, and two
people can work on it at once. In a file that says none they follow from the places of the rows. :func:`write` writes down
what follows from them today, so that nothing moves. :func:`new_flags` gives a campaign other story flags, where something
that was made apart from it has the same ones.

Every function works a :class:`ff9mapkit.rearrange.Change` out and writes nothing.
"""
from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

from . import campaign as _campaign
from . import fileformat, home, tomltext
from .campaign import CampaignError
from .flags import (FIRST_SAFE_FLAG, KIT_STANDING_FLOOR, authored_flag_indices, collect_flag_defs, pick_free_flag,
                    resolve_project_flags)
from .rearrange import Change, _edit, _list, _room, _still_says, written_by


def another_block(campaign_toml, name: str) -> Change:
    """Give the room ``name`` one more block of story flags, for it has used the ones that its row says."""
    plan, room, _there = _room(campaign_toml, name)
    if not plan.numbered:
        raise CampaignError(f"The rows of {plan.name} say no story flags. There a room gets more with a larger "
                            f"flags_per_field, which gives every room others.")
    free = _campaign.free_flag_blocks(plan, plan.root)
    if not free:
        raise CampaignError(f"There are no {plan.flag_width} story flags left for {name}, in one piece.")
    flags = [*room.flags, *free]
    return Change([_edit(campaign_toml, lambda raw: raw["field"][room.place].update(flags=_said(flags)))])


def _said(blocks):
    """The ``flags`` of a row, for a room whose blocks of story flags start at these numbers."""
    return blocks[0] if len(blocks) == 1 else list(blocks)


# ---------------------------------------------------------------- which files belong together
def report(change: Change, *, new: bool = False) -> str:
    """A change of :func:`write`, or of :func:`new_flags` (``new``), for a person to agree to."""
    if not change.edits:
        done = ("Nothing near it has a story flag that this campaign has." if new else
                "Every number is written down already.")
        return "\n".join([done, *(f"- {s}" for s in change.says)])
    out = [f"{name}: {what}" for name, what in change.tells] + [""]
    if not new:
        out.append("No number changes: saves go on, and the game gets the same files.")
    out += [f"- {s}" for s in change.says]
    if change.leaves:
        out += ["", "These files of the campaign have one of the old numbers too. Look whether it means a story flag there:",
                *(f"  {p}" for p in change.leaves[:12]), *[f"  and {len(change.leaves) - 12} more"] * (len(change.leaves) > 12)]
    return "\n".join(out)


def _file(path) -> Path:
    """The file that a path names. A folder stands for the hub in it, or for the campaign."""
    path = Path(path)
    if path.is_dir():
        path = next((path / n for n in ("journeys.toml", "campaign.toml") if (path / n).is_file()), path / "campaign.toml")
    return path.resolve()


def _read(path: Path, how=lambda path: tomllib.loads(tomltext.read(path))):
    """What ``how`` makes of a file. Where it is no TOML, the reason names the file."""
    try:
        return how(path)
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
        raise CampaignError(f"{path}: {e}") from None


def _kind(path: Path) -> str:
    """What a file is, by its tables: ``"room"``, ``"campaign"`` or ``"hub"``."""
    raw = _read(path)
    for kind, table in (("campaign", "campaign"), ("hub", "hub"), ("hub", "journey"), ("room", "field")):
        if table in raw:
            return kind
    raise CampaignError(f"{path.name} is no journeys.toml, no campaign.toml and no room's field.toml.")


def _called(man, folder: Path) -> str:
    """What a journeys.toml calls the campaign in this folder, also in a row that was taken out. ``""`` = it doesn't list it."""
    return next((f for j in man.rows for f in j.campaigns if (man.root / f).resolve() == folder.resolve()), "")


def _hub_with(folder: Path):
    """The journeys.toml that lists the campaign in this folder: its numbers come from there. One that can't be read may be
    the one, so it has to be put right first."""
    from . import journey
    files = [root / "journeys.toml" for root in journey._near(folder) if (root / "journeys.toml").is_file()]
    return next((man for man in (_read(p, journey.load_journeys) for p in files) if _called(man, folder)), None)


# ---------------------------------------------------------------- write them down
def unwritten(path) -> bool:
    """Whether a row of a hub (its journeys.toml), of one of its campaigns, or of a campaign says no number yet, so that
    :func:`write` has something to do. It reads no room, for a menu that has to open at once."""
    from . import journey
    path = _file(path)
    if _kind(path) == "campaign":
        plans, man = [_campaign.load_campaign(path)], None
    else:
        man = journey.load_journeys(path)
        plans = journey._readable_plans(man, man.rows).values()
    return (any(not m.flags for plan in plans for m in plan.rows)
            or man is not None and any(j.card is not None and j.save is None for j in man.rows))


@dataclass
class _Rows:
    """A campaign, and the story flags that its rooms have today."""
    plan: "_campaign.CampaignPlan"       # its rooms' flags counted from where they lie today (CampaignPlan.at)
    blocks: list                         # for each row the first flag of every block. () = the room has none yet
    alone: "int | None" = None           # where they lie when the campaign is built by itself, if that is somewhere else

    def spans(self) -> list:
        """``[(first flag, last flag, room)]``."""
        w = self.plan.flag_width
        return [(lo, lo + w - 1, m) for m, los in zip(self.plan.rows, self.blocks) for lo in los]

    def joined(self) -> list:
        return _campaign.joined_spans((lo, hi) for lo, hi, _m in self.spans())


def write(path) -> Change:
    """Write today's numbers into the files of a hub (its journeys.toml), of a campaign, or of a room that is in none. No
    number is another one afterwards, so every save goes on, and the game gets the same files.

    The campaigns of a hub get their numbers from it, one after the other, and with one of them written down those below it
    would get others. So a campaign that a hub lists is written together with the whole hub."""
    from . import journey
    path = _file(path)
    kind = _kind(path)
    if kind == "room":
        return _allowed(_write_room(path))
    man = journey.load_journeys(path) if kind == "hub" else _hub_with(path.parent)
    if man is not None:
        return _allowed(_write(man, *_todays(man)))
    plan = _campaign.load_campaign(path)
    return _allowed(_write(None, {"": _Rows(plan, [plan.flags_of(m, i) for i, m in enumerate(plan.rows)])}, {}))


def _allowed(out: Change) -> Change:
    """The change, unless it is one to the kit's own files."""
    from .editor.model import protected_reason
    for path, _before, _after in out.edits:
        if why := protected_reason(path):
            raise CampaignError(f"{path.name} can't be changed: {why}.")
    return out


def _todays(man) -> "tuple[dict, dict]":
    """``({campaign: its rows}, {campaign: its Numbers})`` of a hub: of the campaigns that are there, and of those that only a
    row knows whose story was taken out."""
    from . import journey
    hub = journey.Home(man, journey.load_campaign_plans(man))
    told = {f for j in man.journeys if j.card is not None for f in j.campaigns}      # built alone, they ask the hub too
    here, gone = {}, {}
    for j in man.rows:
        for f in j.campaigns:
            if f in here or f in gone:
                continue
            lo, hi, _k = hub.windows.get(f, (None, None, None))
            held, file = None, journey._campaign_path(man.root, f)
            if f in hub.plans:
                plan = hub.plans[f][0]
            else:
                held = j.held.get(f)
                if not file.is_file():
                    if held is not None and held.rooms:
                        gone[f] = held if held.numbered else held._replace(flags=((lo, hi),))
                    continue
                plan = _campaign.load_campaign(file)
                if held is not None and not plan.numbered and (
                        held.numbered or held.rooms > len(plan.rows) or held.flags_per_field != plan.flags_per_field):
                    raise CampaignError(f"{f}/campaign.toml is not as it was when the story {j.id!r} was taken out: it had "
                                        f"{held.rooms} rooms with {held.flags_per_field} story flags each then"
                                        f"{', and its rows said which' * held.numbered}. Put that back first.")
            if plan.rows:
                known, at = len(plan.rows) if held is None else held.rooms, plan.at(lo)      # later ones have none yet
                here[f] = _Rows(at, [at.flags_of(m, i) if i < known or plan.numbered else () for i, m in enumerate(at.rows)],
                                plan.flag_base if at is not plan and f not in told and lo != plan.flag_base else None)
    return here, gone


def _write(man, here: dict, gone: dict) -> Change:
    """:func:`write` for the campaigns of a hub, or for one that is in none (``man`` = None)."""
    _no_clash(man, here, gone)
    out, given = Change(), set()                         # the story flags that a room gets here for the first time

    def more(mine, count=1) -> list:
        free = _campaign.free_flag_blocks(mine.plan, mine.plan.root, count, also_taken=given)
        if len(free) < count:
            raise CampaignError(f"There are not enough story flags left for the rooms of {mine.plan.name}.")
        given.update(i for lo in free for i in range(lo, lo + mine.plan.flag_width))
        return free

    for f, mine in here.items():
        if new := [i for i, los in enumerate(mine.blocks) if not los]:
            for i, lo in zip(new, more(mine, len(new))):
                mine.blocks[i] = (lo,)
        rooms = Change()
        _rooms(mine, lambda mine=mine: more(mine)[0], f, rooms)
        _campaign_file(mine, f, out)
        if man is not None:
            _other_hubs(man, mine, f, out)
        for name in ("edits", "tells", "says"):
            getattr(out, name).extend(getattr(rooms, name))
    if man is not None:
        _hub_file(man, here, gone, out)
    newer = [f"{p.parent.name}/{p.name}" if len(here) > 1 and p.name == "campaign.toml" else p.name
             for p, before, after in out.edits if _format(before) != _format(after)]
    if newer:
        out.says.append(f"A kit from before this can't open {_list(newer)} any more.")
    return out


def _format(text: str):
    return tomllib.loads(text).get(fileformat.KEY)


def _no_clash(man, here: dict, gone: dict) -> None:
    """Refuse to write numbers down that two rooms share today: then they would share them for good. Two that both say theirs
    already are the check's to tell."""
    from . import journey
    spans = [(lo, hi, f, m.name, bool(m.flags)) for f, mine in here.items() for lo, hi, m in mine.spans()]
    spans += [(lo, hi, f, "", False) for f, n in gone.items() for lo, hi in n.flags]
    top = None
    for r in sorted(spans):
        if top is not None and r[0] <= top[1] and not (r[4] and top[4]):
            a, b = ("/".join(filter(None, x[2:4])) for x in (top, r))
            other = next((x[2] for x in (top, r) if x[4] and x[2]), "")
            raise CampaignError(f"{a} and {b} have some of the same story flags today ({r[0]}-{min(r[1], top[1])}). Written "
                                f"down, they would share them for good. " + (
                                    f"`ff9mapkit write-numbers {other}/campaign.toml --new-flags` gives one of them others."
                                    if other else "There are not enough for all of them: with a smaller flags_per_field "
                                    "they need fewer, and every room gets other ones."))
        top = r if top is None or r[1] > top[1] else top
    end = KIT_STANDING_FLOOR if man is None else journey._ceiling(man.rows)
    if top is not None and top[1] >= end:
        raise CampaignError(f"The story flags of {top[2] or 'its rooms'} go up to {top[1]}, and mods have {FIRST_SAFE_FLAG}-"
                            f"{end - 1}. With a smaller flags_per_field the rooms need fewer, and every room gets other ones.")


def _other_hubs(man, mine: _Rows, name: str, out: Change) -> None:
    """Say so where the numbers written down for a campaign are not the ones it had in every place."""
    from . import journey
    if mine.plan.numbered:
        return
    now = ", ".join(f"{lo}-{hi}" for lo, hi in mine.joined())
    if mine.alone is not None:
        out.says.append(f"{name}, built by itself, had its story flags from {mine.alone} on. From now on it has the journey's "
                        f"there too ({now}).")
    for other in journey._manifests_near(mine.plan.root):
        f = _called(other, mine.plan.root) if other.path.resolve() != man.path.resolve() else ""
        lo = journey.home_of(other).windows.get(f, (None,))[0] if f else None
        if lo not in (None, mine.plan.flag_base):
            out.says.append(f"{other.path.resolve()} lists {name} too, and there its story flags began at {lo}. From now on they are "
                            f"{now} there as well, so saves of that hub don't fit any more.")


# ---------------------------------------------------------------- campaign.toml and journeys.toml
def _campaign_file(mine: _Rows, name: str, out: Change) -> None:
    """Let the rows of a campaign.toml say their rooms' story flags, ``mine.blocks``."""
    path, rows, gone = mine.plan.root / "campaign.toml", mine.plan.rows, []
    if all(m.flags == tuple(los) for m, los in zip(rows, mine.blocks)):
        return

    def change(raw):
        for m, los in zip(rows, mine.blocks):
            raw["field"][m.place]["flags"] = _said(los)
        raw["campaign"].pop("flag_base", None)
        raw[fileformat.KEY] = fileformat.CURRENT["campaign"]

    def prepare(doc):
        for m, los in zip(rows, mine.blocks):
            if m.flags != tuple(los):
                doc.set(("field",), "flags", _said(los), nth=m.place)
        for item in doc.about("campaign", "flag_base"):
            gone.append(" ".join(ln.lstrip("# ") for ln in doc.drop(item)))
        doc.set_top(fileformat.KEY, fileformat.CURRENT["campaign"])
    out.edits.append(_resaid(_edit(path, change, prepare), {_campaign._ORDER_SAYS: "",
                                                            _campaign._REMOVED_SAYS: _campaign._REMOVED_NUMBERED}))
    called = f"{name}/campaign.toml" if name else path.name
    out.tells.append((called, f"every room's row says its story flags ({', '.join(f'{a}-{b}' for a, b in mine.joined())})"))
    out.says += [f"{called} loses its flag_base, and what stood beside it: {said}" for said in gone if said]


def _hub_file(man, here: dict, gone: dict, out: Change) -> None:
    """Let the rows of a journeys.toml say their stories' numbers in a save, and those that were taken out the story flags
    of their campaigns."""
    from . import journey
    saves, free = {}, iter(man.free_saves)
    for j in man.rows:
        if j.card is not None and j.save is None:
            saves[j.place] = next(free, None) if man.numbered else j.number
            if saves[j.place] is None or saves[j.place] > home.MAX_STORIES:
                raise CampaignError(f"A save has numbers for {home.MAX_STORIES} stories, and there is none for {j.id!r}.")
    raw, now = tomllib.loads(tomltext.read(man.path)), dict(gone)
    for f, mine in here.items():
        now[f] = journey.Numbers(len(mine.plan.rows), mine.plan.flags_per_field, mine.plan.flag_base, tuple(mine.joined()))
    held = {j.place: [now.get(f, j.held.get(f, journey.Numbers(0))).said() for f in j.campaigns] for j in man.removed
            if isinstance(raw["journey"][j.place]["removed"], list)}             # (a plain `true` asks the campaigns)
    held = {n: said for n, said in held.items() if said != raw["journey"][n]["removed"]}
    _hub_room(man, out)
    if not saves and not held:
        return

    def change(raw):
        for n, save in saves.items():
            raw["journey"][n]["save"] = save
        for n, said in held.items():
            raw["journey"][n]["removed"] = said
        raw[fileformat.KEY] = fileformat.CURRENT["journeys"]

    def prepare(doc):
        for n, save in saves.items():
            doc.insert(doc.own_end(("journey",), nth=n), [f"save = {save}   {journey.SAVE_SAYS}"])
        for n, said in held.items():
            doc.set(("journey",), "removed", said, nth=n)
        doc.set_top(fileformat.KEY, fileformat.CURRENT["journeys"])
    out.edits.insert(0, _resaid(_edit(man.path, change, prepare), {
        journey.ORDER_SAYS: "", journey.ORDER_FLAGS: "", journey.REMOVED_SAYS: journey.REMOVED_NUMBERED}))
    if saves:
        shown = [f"{j.id} {saves[j.place]}" for j in man.rows if j.place in saves]
        out.tells.insert(0, (man.path.name, f"every story's row says its number in a save ({', '.join(shown)})"))
    else:
        out.tells.insert(0, (man.path.name, "the stories that were taken out say the story flags of their rooms"))


def _resaid(made: tuple, swaps: dict) -> tuple:
    """An edit in which the comments that the kit put there stay true. ``""`` = that one goes; it has its line to itself."""
    path, before, after = made
    want = tomllib.loads(after)
    for old, new in swaps.items():
        after = after.replace(old, new) if new else re.sub(rf"[ \t]*{re.escape(old)}\r?\n", "", after)
    return (path, before, after) if tomllib.loads(after) == want else made


# ---------------------------------------------------------------- the rooms
def _rooms(mine: _Rows, more, name: str, out: Change) -> None:
    """Let everything in a campaign's rooms that happens once say its story flag. A room that needs more than it has gets
    another block (``more()``), which goes into ``mine.blocks``."""
    from . import journey
    from .build import _FlagAlloc
    plan, seen, unread = mine.plan, set(), []
    near = journey.flags_near(plan.root)
    names = {**near.names, **collect_flag_defs({"flag": plan.flags}, check_index_collisions=False)}
    others = {*_campaign.flag_uses(plan, plan.root, names=near.names, broken=True), *near.names.values(), *near.taken}
    out_of_it = {id(m) for m in plan.removed}
    for i, m in sorted(enumerate(plan.rows), key=lambda row: id(row[1]) in out_of_it):       # (two rows can name one file)
        path = plan.root / m.toml_rel
        if path in seen or not (_campaign._rel_is_clean(m.toml_rel) or _campaign._within(plan.root, path)):
            continue
        seen.add(path)
        try:
            raw = _tables(path, names)
        except _campaign._ROOM_ERRORS:
            unread += [m.name] * (id(m) not in out_of_it)
            continue

        def alloc(_raw=None, i=i):
            first, *rest = mine.blocks[i]
            return _FlagAlloc(first, more=rest, width=plan.flag_width)
        while (got := _numbers(raw, alloc(), others, alloc().spans)) is None:
            mine.blocks[i] = (*mine.blocks[i], more())
        others.update(n for _r, n in got)
        _room_file(path, got, alloc, names, f"{name}/{m.toml_rel}" if name else m.toml_rel, out)
    if unread:
        shown = _list([*unread[:5], *([f"{len(unread) - 5} more"] if len(unread) > 5 else [])])
        out.says.append(f"{plan.name}: {shown} can't be read, so nothing in there gets a number. The check says why.")


def _tables(path: Path, names: dict, own: "dict | None" = None) -> dict:
    """The tables of a room as its build counts them, with the numbers of the flags that it names (``names`` = those from
    outside its file). ``own`` = what its file will say."""
    from .build import _find_scene, _merge_scene
    raw = _campaign.load_room(path) if own is None else own
    if own is not None and (scene := _find_scene(path, own)) is not None:
        raw = _merge_scene(own, scene)
    resolve_project_flags(raw, extra_names=names)
    return raw


def _write_room(path: Path) -> Change:
    """:func:`write` for a room that is in no campaign."""
    from . import journey
    member = journey.member_of(path)
    if member is not None:
        raise CampaignError(f"{path.name} is a room of {member.plan.name}. Name its campaign.toml: the numbers of all its "
                            f"rooms are written together.")
    out = Change()
    _loose_room(path, journey.hub_flag_names(path), path.name, out)
    return out


def _hub_room(man, out: Change) -> None:
    """The same for the room that is the hub."""
    from . import journey
    if man.hub_room is None or man.hub_wrong:
        return
    try:
        _loose_room(man.hub_room, journey.manifest_flag_names(man), man.hub["room"], out)
    except _campaign._ROOM_ERRORS as e:
        out.says.append(f"{man.hub['room']} can't be read ({e}), so nothing in it gets a number.")


def _loose_room(path: Path, names: dict, called: str, out: Change) -> None:
    """Let everything that happens once in a room of no campaign say its story flag: one of those that the kit keeps for such
    rooms."""
    from . import journey
    from .build import _FlagAlloc

    def alloc(raw):
        return _FlagAlloc.for_project(SimpleNamespace(raw=raw, flag_base=None))
    raw, near = _tables(path, names), journey.flags_near(path.parent)
    got = _numbers(raw, alloc(raw), {*names.values(), *near.taken, *near.beside}, None)
    _room_file(path, got or [], alloc, names, called, out)


def _once(raw: dict, alloc) -> list:
    """The rows of a room that a save has to remember and that say no number, each with the one that the build gives it. A
    chest gets none, and can't be built without."""
    from .build import Unnumbered, unnumbered_rows
    chests = raw.get("chest")
    return unnumbered_rows(raw, alloc) + [
        Unnumbered("chest", i, None, f"[[chest]] #{i}") for i, row in enumerate(chests if isinstance(chests, list) else [])
        if isinstance(row, dict) and "flag" not in row]


def _numbers(raw: dict, alloc, others: set, where: "list | None") -> "list | None":
    """``[(row, story flag)]`` for the rows of a room that say none. One that the build gives a flag keeps that. The others
    get free ones: from the end of the blocks ``where``, or the lowest that is free (None). None = there are not enough."""
    rows, out = _once(raw, alloc), []
    taken = others | authored_flag_indices(raw) | {r.slot for r in rows if r.slot is not None}
    for r in rows:
        n = r.slot
        if n is None:
            n = pick_free_flag(taken, window=where, floor=KIT_STANDING_FLOOR if where else None)
            if n is None:
                return None
            taken.add(n)
        out.append((r, n))
    return out


def _room_file(path: Path, got: list, alloc, names: dict, called: str, out: Change) -> None:
    """Write ``got``, ``[(row, story flag)]``, into a room's file. The rows of one table get theirs all or none: where one says
    its number, the build can count another one differently. ``alloc(tables)`` = what gives the rows of a room their flags."""
    tables: dict = {}
    for r, n in got:
        tables.setdefault(r.table, []).append((r, n))

    def write_in(names) -> "tuple | None":
        rows = [x for name in names for x in tables[name]]

        def change(own):
            for r, n in rows:
                (own[r.table][r.at] if isinstance(own[r.table], list) else own[r.table])[r.key] = n

        def prepare(doc):
            for r, n in rows:
                doc.insert(_line_for(doc, r), [f"{r.key} = {n}"])
        return _edit(path, change, prepare)

    good, why = [], ""
    for name in tables:
        try:
            write_in([name])
            good.append(name)
        except (KeyError, IndexError):
            why = "Its scene.toml has a row that this file has not"
        except CampaignError as e:
            why = str(e).removesuffix(" Nothing was written.").rstrip(".")
    if left := [r.who for name in tables if name not in good for r, _n in tables[name]]:
        out.says.append(f"{called}: {_list(left)} {'goes' if len(left) == 1 else 'go'} on without a number in the file, and "
                        f"{'its' if len(left) == 1 else 'their'} story flag follows from the place there, as before. {why}"
                        + "." * (not why.endswith('"')))
    if not good:
        return
    made, had = write_in(good), {(r.table, r.at): n for r, n in got}
    raw = _tables(path, names, tomllib.loads(made[2]))
    for r in _once(raw, alloc(raw)):                     # the last look: what goes on without one has the one it had
        if r.slot is not None and r.slot != had[r.table, r.at]:
            raise CampaignError(f"{called}: {r.who} would get another story flag than it has ({r.slot}). Nothing was written.")
    rows = [f"{r.who} {n}" for name in good for r, n in tables[name]]
    out.tells.append((called, "what happens once says its story flag (" + ", ".join(rows[:3])
                      + (f" and {len(rows) - 3} more" if len(rows) > 3 else "") + ")"))
    out.edits.append(made)


def _line_for(doc, r) -> int:
    """Where a row gets its number: above the first thing in it that takes more than a line, else below its last key."""
    end = doc.own_end((r.table,), nth=r.at)
    head = next(t for t in doc.items if t.head and t.path == (r.table,) and t.nth == r.at)
    return next((doc.above(t) for t in doc.items if head.end <= t.start < end and t.code - t.start > 1), end)


# ---------------------------------------------------------------- other story flags
#: The keys whose value is a story flag, or a pair that begins with one. ``flags`` = the blocks of a room, in its row.
_FLAG_KEYS = {"flag", "requires_flag", "requires_flag_clear", "set_flag", "guard", "available_when", "request_flag", "flags",
              "start_flag"}


def new_flags(path) -> Change:
    """Give a campaign other story flags wherever something near it has the same ones, as when two that were made apart are
    to share a hub. What moves is the campaign's own: the flags of its rooms, block by block, and what it sets outside of
    them. A flag that it only asks for is somebody else's, and stays."""
    from . import journey
    path = _file(path)
    if _kind(path) != "campaign":
        raise CampaignError("Name the campaign.toml of the campaign that is to get other story flags.")
    plan = _campaign.load_campaign(path)
    if not all(m.flags for m in plan.rows):
        raise CampaignError(f"{plan.name} doesn't say the story flags of its rooms yet. Without --new-flags, this command writes "
                            f"them down.")
    w, rows = plan.flag_width, sorted(((lo, m) for m in plan.rows for lo in m.flags), key=lambda r: r[0])
    for (a, m), (b, n) in zip(rows, rows[1:]):
        if b < a + w:
            raise CampaignError(f"The rows of {m.name} and {n.name} say the same story flags ({b}-{a + w - 1}). Take `flags` out "
                                f"of the row that was copied from the other one: without --new-flags, this command gives that "
                                f"room some of its own.")
    near = journey.flags_near(plan.root)
    others, mine = near.taken | near.beside, {i for lo, _m in rows for i in range(lo, lo + w)}
    try:
        uses = _campaign.flag_uses(plan, plan.root, names=near.names)
    except ValueError as e:
        raise CampaignError(f"{plan.name}: {e}") from None
    blocks = [lo for lo, _m in rows if lo + w > near.below or not others.isdisjoint(range(lo, lo + w))]
    single = sorted(i for i in uses if i not in mine and i not in near.names.values()
                    and FIRST_SAFE_FLAG <= i < KIT_STANDING_FLOOR and (i in others or i >= near.below))
    to: dict = {}
    for old, width in ((blocks, w), (single, 1)):
        free = _campaign.free_flag_blocks(plan, plan.root, len(old), width=width, also_taken=to.values())
        if len(free) < len(old):
            raise CampaignError(f"There are not enough story flags left for {plan.name}.")
        to.update((lo + k, new + k) for lo, new in zip(old, free) for k in range(width))
    out = Change()
    if to:
        _renumber(plan, to, out)
        moved = [m.name for m in plan.rows if set(m.flags) & set(blocks)]
        rooms = _list(moved) if len(moved) < 4 else f"{len(moved)} of its rooms"
        out.tells += [(m.name, f"story flags {', '.join(f'{to.get(lo, lo)}-{to.get(lo, lo) + w - 1}' for lo in m.flags)} (before "
                               f"{', '.join(f'{lo}-{lo + w - 1}' for lo in m.flags)})") for m in plan.rows if m.name in moved]
        out.tells += [(uses[i][0][1], f"story flag {to[i]} (before {i})") for i in single]
        out.says.append(f"A save made in {plan.name} doesn't fit any more: it finds nothing of what happened there."
                        if len(moved) == len(plan.rows) else
                        f"A save made in {plan.name} forgets what happened in {rooms if moved else 'the rows above'}.")
    return _allowed(out)


def _renumber(plan, to: dict, out: Change) -> None:
    """Put other story flags into the files of a campaign, ``to`` = {flag: the one it becomes}, and say which files that
    leaves behind."""
    from . import journey
    from .editor.model import _find_scene_path
    files, wrote = [plan.root / "campaign.toml"], set()
    for m in plan.rows:
        room = plan.root / m.toml_rel
        if room.is_file() and (_campaign._rel_is_clean(m.toml_rel) or _campaign._within(plan.root, room)):
            files += [room, _find_scene_path(room, tomllib.loads(tomltext.read(room)))]
    for p in dict.fromkeys(files):
        if not p.is_file():
            continue
        text = tomltext.read(p)
        made = _edit(p, lambda raw: raw.update(_with(raw, to, wrote)), made=True)
        if made is None:
            continue
        out.edits.append(made)
        if by := written_by(text):
            out.says.append(f"{p.name} says \"{by}\". Change the numbers there too, or the next run puts the old ones back.")
    then = {p: after.replace(f"[{FIRST_SAFE_FLAG}, {KIT_STANDING_FLOOR})", "") for p, _before, after in out.edits}
    out.leaves = [p.relative_to(plan.root).as_posix()                        # (not for the bounds in the kit's own comment)
                  for p in _still_says(plan.root, map(str, sorted(wrote)), then)]
    home = journey.home_near(plan.root)
    if home is None:
        return
    man, spans = home._manifest, _campaign.joined_spans((to.get(lo, lo), to.get(lo, lo) + plan.flag_width - 1)
                                                        for m in plan.rows for lo in m.flags)
    called = _called(man, plan.root)

    def rows_of_it(raw):
        for j in man.rows:
            if called in j.campaigns:
                row = raw["journey"][j.place]
                row.update(_with({k: v for k, v in row.items() if k != "removed"}, to, wrote))
                if isinstance(row.get("removed"), list):
                    row["removed"][j.campaigns.index(called)] = journey.Numbers(
                        len(plan.rows), plan.flags_per_field, plan.flag_base, tuple(spans)).said()
    if called and (made := _edit(man.path, rows_of_it)):
        out.edits.insert(0, made)
    for f, (other, _dir) in home.plans.items():
        if f == called:
            continue
        theirs = {i for lo, hi in home.spans[f] for i in range(lo, hi + 1)} | set(home.flag_uses.get(f, ()))
        for _i, m, raw in _campaign._member_tomls(other, other.root):
            out.says += _asks(f"{f}/{m.name}", raw, theirs, to, plan)
    if man.hub_room is not None and not man.hub_wrong:
        out.says += _asks(man.hub["room"], _campaign.load_room(man.hub_room), set(home.hub_flags), to, plan)


def _asks(who: str, raw: dict, own: set, to: dict, plan) -> list:
    """What to say of a room outside of the campaign that asks for a flag of it."""
    asked = sorted((authored_flag_indices(raw) & set(to)) - own)
    return [f"{who} has the story flag{'s' * (len(asked) > 1)} {_list([str(i) for i in asked])}. If that is {plan.name}'s, "
            f"change it to {_list([str(to[i]) for i in asked])}."] if asked else []


def _with(said, to: dict, wrote: set, key: str = ""):
    """A file's tables with other story flags, ``to`` = {flag: the one it becomes}. ``wrote`` collects those that were
    there."""
    if isinstance(said, dict):                           # (a [[flag]] row says its number as index = N)
        return {k: _with(v, to, wrote, "flag" if (key, k) == ("flag", "index") else k) for k, v in said.items()}
    if isinstance(said, list):
        if key == "set_flag" and said and not isinstance(said[0], (list, dict)):
            return [_with(said[0], to, wrote, key), *said[1:]]
        return [_with(v, to, wrote, key) for v in said]
    n = int(said) if isinstance(said, str) and said.strip().isdigit() else said
    if key not in _FLAG_KEYS or isinstance(n, bool) or not isinstance(n, int) or n not in to:
        return said
    wrote.add(n)
    return str(to[n]) if isinstance(said, str) else to[n]
