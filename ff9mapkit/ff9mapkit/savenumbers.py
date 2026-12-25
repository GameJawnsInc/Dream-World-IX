"""The numbers that a player's save knows a mod by, written into its files: the story flags of a room, in its ``[[field]]`` row
of campaign.toml (``flags = N``); the number of a story, in its ``[[journey]]`` row of journeys.toml (``save = N``); and in a
room the story flag of everything that happens once, in its own row (``flag = N``).

A file that says them can be changed in every other way, and saves go on: rooms can be added, moved and taken out, and two
people can work on it at once. In a file that says none they follow from the places of the rows. :func:`write` writes down
what follows from them today, so that nothing moves; or, where rows were moved already, the numbers of another copy of the
mod, as the one in the game. :func:`new_flags` gives a campaign other story flags, where something that was made apart from it
has the same ones.

Every function works a :class:`ff9mapkit.rearrange.Change` out and writes nothing.
"""
from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, replace
from pathlib import Path
from types import SimpleNamespace

from . import campaign as _campaign
from . import fileformat, home, stamp, tomltext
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
def report(change: Change, *, new: bool = False, where: str = "") -> str:
    """A change of :func:`write`, or of :func:`new_flags` (``new``), for a person to agree to. ``where`` = the other copy of
    the mod that says the numbers, in words."""
    if not change.edits:
        done = ("Nothing near it has a story flag that this campaign has." if new else
                "Every number is written down already" + f", and is the same {where}" * bool(where) + ".")
        return "\n".join([done, *(f"- {s}" for s in change.says)])
    out = [f"{name}: {what}" for name, what in change.tells] + [""]
    if not new:
        out.append(f"These are the numbers {where}, so saves that were made with those go on." if where else
                   "No number changes: saves go on, and the game gets the same files.")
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
    """What a journeys.toml calls the campaign in this folder, also in a row that was taken out. ``""`` = it doesn't list it, or
    there is none (``man`` = None)."""
    return next((f for f in (_listed(man) if man is not None else ())
                 if (man.root / f).resolve() == folder.resolve()), "")


def _listed(man) -> list:
    """The folders of the campaigns that a journeys.toml lists: in a row, also one that was taken out, and as the hub."""
    return list(dict.fromkeys([*(f for j in man.rows for f in j.campaigns), *man.campaigns]))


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
        plans = {**journey._readable_plans(man, man.rows), **journey._readable_plans(man)}.values()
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


def write(path, there: "stamp.Copies | None" = None) -> Change:
    """Write today's numbers into the files of a hub (its journeys.toml), of a campaign, or of a room that is in none. No
    number is another one afterwards, so every save goes on, and the game gets the same files.

    The campaigns of a hub get their numbers from it, one after the other, and with one of them written down those below it
    would get others. So a campaign that a hub lists is written together with the whole hub.

    ``there`` = other copies of the mod. Then everything gets the numbers it has there, for saves were made with those. What
    is not there keeps its own, or gets free ones if another room there has those. Where two campaigns have the same ones
    there, the one that ``path`` names keeps them. Raises :class:`NotThere` when none of the rooms is there."""
    from . import journey
    path = _file(path)
    kind = _kind(path)
    if kind == "room":
        if there is not None:
            raise CampaignError(f"{path.name} is one room. Name its campaign.toml, or the journeys.toml.")
        return _allowed(_write_room(path))
    man = journey.load_journeys(path) if kind == "hub" else _hub_with(path.parent)
    here, gone = _todays(man, path)
    if there is None:
        return _allowed(_write(man, here, gone))
    return _allowed(_write_as(there, man, here, gone, None if kind == "hub" else _called(man, path.parent)))


class NotThere(CampaignError):
    """None of the rooms is in the other copy of the mod that is to say their numbers (:func:`write`)."""


def unlike(path, there: "stamp.Copies") -> str:
    """What to know before today's numbers are written down, where other copies of the mod have other ones: saves were made
    with those, and rows were moved since. ``""`` = they are the same, or none of the rooms is there."""
    if _kind(_file(path)) == "room":
        return ""
    try:
        change = write(path, there)
    except NotThere:
        return ""
    except CampaignError as e:
        return f"Some numbers are other ones {there.where}. {e}"
    return f"{change.says[0]} Saves were made with those." if change.edits != write(path).edits else ""


def _write_as(there: "stamp.Copies", man, here: dict, gone: dict, only: "str | None") -> Change:
    """:func:`write` with the numbers that other copies of the mod have. ``only`` = the campaign that the path names, None =
    it names the whole hub ``man``."""
    if not there.rows:
        raise NotThere(f"The kit has left no record of a build {there.where}, so there are no numbers to take.")
    from . import journey
    folders = [mine.plan.mod_folder for mine in here.values()]
    there = there._replace(own=(*there.own, *folders, journey.hub_folder(man, folders) if man is not None else ""))
    rows, held = {}, {}                                  # {campaign: its rooms' rows there}; {story flag: whose rows say it}
    for f, mine in here.items():
        root = mine.plan.root
        rows[f], where = stamp.rooms_in(there, [{"id": m.new_id, "name": _campaign.built_name(root, m), "was": m.was}
                                                for m in mine.plan.rows])
        for row in (r for p in {*where} - {None} for r in there.rows[p]):
            for n in _flags_there(row):
                held.setdefault(n, []).append(row)
    if not held:
        raise NotThere(f"None of the rooms is {there.where}, so there are no numbers to take.")
    first = {n for row in rows.get(only, ()) for n in _flags_there(row)}
    want, lost, back = {}, [], False                     # {campaign: its rooms' blocks}; rooms that lose what they have there
    for f in sorted(here, key=lambda f: f != only):      # the one that is named comes first
        mine, w = here[f], here[f].plan.flag_width
        leave = f != only and (back or only is not None and mine.plan.numbered)
        want[f] = []
        for m, los, row in zip(mine.plan.rows, mine.blocks, rows[f]):
            has, new = [] if leave else stamp.blocks(row or {}), tuple(los)
            if has and f != only and not first.isdisjoint(_flags_there(row)):
                lost.append(m.name)
                has = []
            if wide := {hi - lo + 1 for lo, hi in has} - {w}:
                raise CampaignError(f"{m.name} has {min(wide)} story flags {there.where}. Put flags_per_field = {min(wide)} "
                                    f"into {f'{f}/' * bool(f)}campaign.toml first.")
            if has:
                new = tuple(lo for lo, _hi in has)
            elif any(r is not row for lo in los for n in range(lo, lo + w) for r in held.get(n, ())):
                new = ()                                 # another room has those there
            want[f].append(new)
        back = back or f == only and mine.plan.numbered and want[f] != [tuple(los) for los in mine.blocks]
    moves = {f: [(m.name, new) for m, los, new in zip(mine.plan.rows, mine.blocks, want[f]) if tuple(los) != new]
             for f, mine in here.items()}
    numbered = next((f for f in moves if moves[f] and here[f].plan.numbered and f != only), "")
    if numbered and only is None:
        raise CampaignError(f"The rows of {numbered}/campaign.toml say other story flags than it has {there.where}. Name "
                            f"that file first, instead of {man.path.name}.")
    if clash := numbered or back and next((f for f in moves if moves[f] and f != only), ""):
        raise CampaignError(f"{clash} has some of the story flags that {only} has {there.where}, so {only} can't have them.")
    stories, saves = [j for j in (man.rows if man is not None else ()) if j.card is not None], {}
    for j in sorted(stories, key=lambda j: only not in j.campaigns):
        n = next((row["story"] for f in j.campaigns for row in rows.get(f, ()) if row and row.get("story")), None)
        if n is not None and n not in saves.values():
            saves[j.place] = n
    if back:                                             # its rooms say them too: they get other ones, as by new_flags
        made, saves = _back(here[only], want[only], set(held)), {}
    else:
        for f, mine in here.items():
            mine.blocks = want[f]
        made = _write(man, here, gone, saves, held)
    other = [*(name for f in moves for name, new in moves[f] if new and name not in lost),
             *(j.id for j in stories if saves.get(j.place, j.number) != j.number)]
    fresh = [name for f in moves for name, new in moves[f] if not new and name not in lost]
    says = []
    for names, one, many in (
            (other, "has other numbers {} than the files give today", "have other numbers {} than the files give today"),
            (fresh, "gets free story flags, for another room has the ones {} that the files give it today",
             "get free story flags, for other rooms have the ones {} that the files give them today"),
            (lost, "has story flags {} that a room of {} has there too, and gets others: a save from there doesn't fit it",
             "have story flags {} that rooms of {} have there too, and get others: a save from there doesn't fit them")):
        if names:
            shown = _list([*names[:4], *([f"{len(names) - 4} more"] if len(names) > 4 else [])])
            says.append(f"{shown} {(one if len(names) == 1 else many).format(there.where, only)}.")
    return replace(made, says=says + made.says)


def _flags_there(row: "dict | None") -> list:
    """The story flags of a room's row in a stamp."""
    return [n for lo, hi in stamp.blocks(row or {}) for n in range(lo, hi + 1)]


def _back(mine: _Rows, want: list, held: set) -> Change:
    """Give the rooms of a campaign, whose rows say their story flags, the blocks ``want``. ``()`` = free ones."""
    plan, w = mine.plan, mine.plan.flag_width
    lacks = sum(len(los) for los, new in zip(mine.blocks, want) if not new)
    free = iter(_campaign.free_flag_blocks(plan, plan.root, lacks, also_taken=held))
    to = {lo + k: new + k for los, got in zip(mine.blocks, want) for lo, new in zip(los, got or free) for k in range(w)}
    return _renumber(plan, {old: new for old, new in to.items() if old != new}, Change())


def _allowed(out: Change) -> Change:
    """The change, unless it is one to the kit's own files."""
    from .editor.model import protected_reason
    for path, _before, _after in out.edits:
        if why := protected_reason(path):
            raise CampaignError(f"{path.name} can't be changed: {why}.")
    return out


def _todays(man, path=None) -> "tuple[dict, dict]":
    """``({campaign: its rows}, {campaign: its Numbers})`` of a hub: of the campaigns that are there, and of those that only a
    row knows whose story was taken out. ``man`` = None: of the campaign.toml ``path``, which is in none."""
    from . import journey
    if man is None:
        plan = _campaign.load_campaign(path)
        return {"": _Rows(plan, [plan.flags_of(m, i) for i, m in enumerate(plan.rows)])}, {}
    hub = journey.Home(man, journey.load_campaign_plans(man))
    told = {f for j in man.journeys if j.card is not None for f in j.campaigns}      # built alone, they ask the hub too
    here, gone = {}, {}
    for j in [*man.rows, None]:                          # (None: the campaign that is the hub, if there is one)
        for f in j.campaigns if j else filter(None, [man.hub_campaign]):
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


def _write(man, here: dict, gone: dict, saves=None, held=(), moves=None) -> Change:
    """:func:`write` for the campaigns of a hub, or for one that is in none (``man`` = None). ``saves`` = ``{place of a story's
    row: its number}`` where that is another one than today's; ``held`` = story flags that no room may get as a new one;
    ``moves`` = the campaign that gets others afterwards where something else has them (:func:`new_flags`)."""
    saves = _saves(man, here, gone, saves or {}) if man is not None else {}
    _no_clash(man, here, gone, saves, bool(held), moves)
    out, given = Change(), {*held, *(i for n in saves.values() for i in home.Record(n).flags)}       # and those that a room gets here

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
        _rooms(mine, lambda mine=mine: more(mine)[0], f, rooms, apart=f != moves)
        _campaign_file(mine, f, out)
        if man is not None and f != moves:
            _other_hubs(man, mine, f, out)
        for name in ("edits", "tells", "says"):
            getattr(out, name).extend(getattr(rooms, name))
    if man is not None:
        _hub_file(man, here, gone, saves, out)
    newer = [f"{p.parent.name}/{p.name}" if len(here) > 1 and p.name == "campaign.toml" else p.name
             for p, before, after in out.edits if _format(before) != _format(after)]
    if newer:
        out.says.append(f"{_list(newer)} {'needs' if len(newer) == 1 else 'need'} this kit or a newer one from now on. An older "
                        f"one doesn't know the numbers and would build others.")
    return out


def _format(text: str):
    return tomllib.loads(text).get(fileformat.KEY)


def _spans(here: dict, gone: dict) -> list:
    """``[(first story flag, last, campaign, room, does its row say them)]`` of every room, and of the campaigns ``gone`` in one
    piece."""
    return [*((lo, hi, f, m.name, bool(m.flags)) for f, mine in here.items() for lo, hi, m in mine.spans()),
            *((lo, hi, f, "", False) for f, n in gone.items() for lo, hi in n.flags)]


def _saves(man, here: dict, gone: dict, told: dict) -> dict:
    """``{place of a story's row: the number in a save that it is to say}``. ``told`` = some that are known (:func:`_write`); the
    others keep theirs, or get one that is free."""
    from . import journey
    out, has = {}, {*told.values(), *(j.number for j in man.rows if j.card is not None)}
    used = {*journey.home_of(man).in_use, *(i for lo, hi, *_who in _spans(here, gone) for i in range(lo, hi + 1))}
    free = iter(n for n in home.free_numbers(used) if n not in has)
    for j in man.rows:
        if j.card is None:
            continue
        n = told.get(j.place) or (j.save if man.numbered else j.number)
        if n is None or j.place not in told and n in told.values():
            n = next(free, home.MAX_STORIES + 1)
        if n > home.MAX_STORIES:
            raise CampaignError(f"A save has numbers for {home.MAX_STORIES} stories, and there is none for {j.id!r}.")
        out[j.place] = n
    return out


def _no_clash(man, here: dict, gone: dict, saves: dict, there: bool, moves: "str | None") -> None:
    """Refuse to write numbers down that two rooms share today, or a room and the hub's record of a story: then they would share
    them for good. Two that both say theirs already are the check's to tell. ``saves`` = :func:`_saves`; ``there`` = the
    numbers are those of another copy of the mod; ``moves`` = the campaign that gets others where it shares some."""
    top, spans, order = None, [s for s in _spans(here, gone) if s[2] != moves], [*here]
    for r in sorted(spans):
        if top is not None and r[0] <= top[1] and not (r[4] and top[4]):
            a, b = ("/".join(filter(None, x[2:4])) for x in (top, r))
            later = max((x[2] for x in (top, r) if x[2] in here), key=order.index, default="")
            if there and top[2] != r[2]:
                raise CampaignError(f"{a} and {b} have the same story flags there ({r[0]}-{min(r[1], top[1])}), so only one can "
                                    f"keep them. Name its campaign.toml instead, and the other one gets others.")
            raise CampaignError(f"{a} and {b} have some of the same story flags today ({r[0]}-{min(r[1], top[1])}). Written "
                                f"down, they would share them for good. " + _others(later))
        top = r if top is None or r[1] > top[1] else top
    records = [(home.Record(n).flags[0], home.Record(n).flags[-1], man.rows[k].id, man.rows[k].save is not None)
               for k, n in saves.items()]
    records += [(home.HOME.flags[0], KIT_STANDING_FLOOR - 1, "", False)] if saves else []
    for lo, hi, f, room, said in spans:
        if hi >= KIT_STANDING_FLOOR:
            raise CampaignError(f"The story flags of {f or 'its rooms'} go up to {hi}, and mods have {FIRST_SAFE_FLAG}-"
                                f"{KIT_STANDING_FLOOR - 1}. With a smaller flags_per_field the rooms need fewer, and every room "
                                f"gets other ones.")
        for a, b, story, says in records:
            if a <= hi and lo <= b and not (said and says):
                raise CampaignError(f"{'/'.join(filter(None, (f, room)))} has the story flags {lo}-{hi}, and in {a}-{b} the hub "
                                    f"keeps {f'the place in {story!r}' if story else 'what the player set out with'}. "
                                    + _others(f if f in here else ""))


def _others(campaign: str) -> str:
    """How a campaign of a hub gets other story flags, for a message. ``""`` = it is one that only its row knows."""
    return (f"`ff9mapkit write-numbers {campaign}/campaign.toml --new-flags` gives {campaign} others." if campaign else
            "With a smaller flags_per_field the rooms need fewer, and every room gets other ones.")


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
    out.tells.append((called, _says_flags(mine.joined())))
    out.says += [f"{called} loses its flag_base, and what stood beside it: {said}" for said in gone if said]


def _says_flags(spans: list) -> str:
    return f"every room's row says its story flags ({', '.join(f'{lo}-{hi}' for lo, hi in spans)})"


def _hub_file(man, here: dict, gone: dict, saves: dict, out: Change) -> None:
    """Let the rows of a journeys.toml say their stories' numbers in a save (``saves`` = :func:`_saves`), and those that were
    taken out the story flags of their campaigns."""
    from . import journey
    saves = {k: n for k, n in saves.items() if n != man.rows[k].save}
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
            if "save" in raw["journey"][n]:
                doc.set(("journey",), "save", save, nth=n)
            else:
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
def _rooms(mine: _Rows, more, name: str, out: Change, apart=True) -> None:
    """Let everything in a campaign's rooms that happens once say its story flag. A room that needs more than it has gets
    another block (``more()``), which goes into ``mine.blocks``. ``apart`` = keep off what has some of its flags."""
    from . import journey
    from .build import _FlagAlloc
    plan, seen, unread = mine.plan, set(), []
    near = journey.flags_near(plan.root)
    names = {**near.names, **collect_flag_defs({"flag": plan.flags}, check_index_collisions=False)}
    others = {*_campaign.flag_uses(plan, plan.root, names=near.names, broken=True), *near.names.values(),
              *(near.taken if apart else ())}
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
    if man.hub_room is None or man.hub_wrong or man.hub_campaign:                    # (that one's rooms are written with it)
        return
    try:
        _loose_room(man.hub_room, journey.room_flag_names(man), man.hub["room"], out)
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
    them. A flag that it only asks for is somebody else's, and stays.

    A campaign whose rows say none yet says them afterwards, and so does the hub that it is in: they are written down first
    (:func:`write`), and the ones that something else has get others."""
    path = _file(path)
    if _kind(path) != "campaign":
        raise CampaignError("Name the campaign.toml of the campaign that is to get other story flags.")
    if all(m.flags for m in _campaign.load_campaign(path).rows):
        return _allowed(_new_flags(path))
    man = _hub_with(path.parent)
    here, gone = _todays(man, path)
    name = _called(man, path.parent)
    first = _write(man, here, gone, moves=name)
    to: dict = {}
    with tomltext.as_if(first.edits):
        then = _new_flags(path, to)
    made = _both(first, then)
    with tomltext.as_if(made.edits):
        plan = _campaign.load_campaign(path)
    if man is not None:
        _other_hubs(man, replace(here[name], blocks=[m.flags for m in plan.rows], alone=None), name, made)
    if not then.edits:
        made.says.insert(0, f"Nothing near {plan.name} has a story flag that it has, so no number changes: saves go on.")
    called = f"{name}/campaign.toml" if name else path.name
    made.tells = [(file, _says_flags(plan.flag_spans) if file == called else
                   re.sub(r"\d+", lambda n: str(to.get(int(n[0]), n[0])), what)) for file, what in first.tells] + then.tells
    return _allowed(made)


def _both(first: Change, then: Change) -> Change:
    """Two changes in one: ``then`` was worked out on what ``first`` makes (:func:`ff9mapkit.tomltext.as_if`)."""
    now = {p.resolve(): text for p, _before, text in then.edits}
    had = {p.resolve() for p, _before, _after in first.edits}
    return Change([*((p, before, now.get(p.resolve(), after)) for p, before, after in first.edits),
                   *(e for e in then.edits if e[0].resolve() not in had)],
                  tells=first.tells + then.tells, says=then.says + first.says, leaves=then.leaves)


def _new_flags(path: Path, to: "dict | None" = None) -> Change:
    """:func:`new_flags` for a campaign whose rows say theirs. ``to`` is filled with ``{flag: the one it becomes}``."""
    from . import journey
    plan = _campaign.load_campaign(path)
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
    blocks = [lo for lo, _m in rows if lo + w > KIT_STANDING_FLOOR or not others.isdisjoint(range(lo, lo + w))]
    single = sorted(i for i in uses if i not in mine and i not in near.names.values()
                    and FIRST_SAFE_FLAG <= i < KIT_STANDING_FLOOR and i in others)
    said, to = to is None, {} if to is None else to          # (does the file say them, or were they written down just now)
    for old, width in ((blocks, w), (single, 1)):
        free = _campaign.free_flag_blocks(plan, plan.root, len(old), width=width, also_taken=to.values())
        if len(free) < len(old):
            raise CampaignError(f"There are not enough story flags left for {plan.name}. " + (
                "It needs a hub of its own." if said else
                f"With a smaller flags_per_field ({w} now) its {len(plan.rows)} rooms need fewer."))
        to.update((lo + k, new + k) for lo, new in zip(old, free) for k in range(width))
    out = Change()
    if to:
        _renumber(plan, to, out)
        moved = [m.name for m in plan.rows if set(m.flags) & set(blocks)]
        rooms = _list(moved) if len(moved) < 4 else f"{len(moved)} of its rooms"
        out.tells += [(uses[i][0][1], f"story flag {to[i]} (before {i})") for i in single]
        out.says.append(f"A save made in {plan.name} doesn't fit any more: it finds nothing of what happened there."
                        if len(moved) == len(plan.rows) else
                        f"A save made in {plan.name} forgets what happened in {rooms if moved else 'the rows above'}.")
    return out


def _renumber(plan, to: dict, out: Change) -> Change:
    """Put other story flags into the files of a campaign, ``to`` = {flag: the one it becomes}, and say which files that
    leaves behind. Returns ``out``."""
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
    w = plan.flag_width
    out.tells += [(m.name, f"story flags {', '.join(f'{to.get(lo, lo)}-{to.get(lo, lo) + w - 1}' for lo in m.flags)} (before "
                           f"{', '.join(f'{lo}-{lo + w - 1}' for lo in m.flags)})") for m in plan.rows if set(m.flags) & set(to)]
    then = {p: after.replace(f"[{FIRST_SAFE_FLAG}, {KIT_STANDING_FLOOR})", "") for p, _before, after in out.edits}
    out.leaves = [p.relative_to(plan.root).as_posix()                        # (not for the bounds in the kit's own comment)
                  for p in _still_says(plan.root, map(str, sorted(wrote - set(to.values()))), then)]
    home = journey.home_near(plan.root)
    if home is None:
        return out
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
    if man.hub_room is not None and not man.hub_wrong and not man.hub_campaign:
        out.says += _asks(man.hub["room"], _campaign.load_room(man.hub_room), set(home.hub_flags), to, plan)
    return out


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
