"""The multi-campaign journey ASSEMBLER (overworld's lane) -- one level above ``campaign.py``.

A **journey** is a complete playable arc = **one or more chained campaigns**, picked at the World Hub
(memory ``project-ff9-world-hub``; design ``docs/JOURNEYS.md``). A ``campaign.toml`` (``import-chain``) is a
connected slice of fields; a journey sits one level up: it names an ordered set of campaigns, says where the
player STARTS, seeds the starting story state, and defines how each campaign HANDS OFF to the next. The
World Hub is a journey selector -- this module turns a ``journeys.toml`` registry into (a) the namespace
guarantee that makes the whole thing buildable + (b) the hub field that selects + warps into each journey.

**Why this is the hard part:** EventDB / SceneData / the ``gEventGlobal`` flag
heap are GLOBAL -- distinct ids + non-overlapping flag windows are required even across mod folders. A single
campaign's ``assign_ids`` keeps its own members disjoint; only the *journey* layer can guarantee disjointness
ACROSS every campaign of every journey that ships together (the hub offers them all, so they're all
registered at launch). That cross-campaign guarantee is this module's whole job.

The schema unifies overworld's proven single-field hub journeys with the editor_gui handoff's multi-campaign
shape -- ONE ``journeys.toml`` whose ``[[journey]]`` rows are EITHER::

    [[journey]]                         # BARE single-field journey (overworld's proven floor: Dali, Treno)
    id    = "treno"
    name  = "Treno, City of Nobles"
    entry = 4501                        # a real/forked field id the hub warps straight into
    set_scenario = 7550                 # optional hub-side beat seed

    [[journey]]                         # MULTI-CAMPAIGN journey (the assembler's job)
    id        = "escape_ice"
    name      = "Escape to the Ice Cavern"
    campaigns = ["evil_forest", "ice_cavern"]    # ORDERED folder names (each holds a campaign.toml)
    entry     = { campaign = "evil_forest", field = "EVF_START" }   # member NAME (preferred) or raw id
    [journey.seed]                      # the save this journey starts with: the hub's menu sets it at the pick
    scenario  = 0
    party     = ["Zidane", "Vivi"]
    [[journey.link]]                    # only to send an exit of a FORKED room somewhere else: the game's own warps wire
    #                                     themselves at deploy, and a room you made has a [[gateway]] to the other campaign
    from = { campaign = "evil_forest", field = "EVF_EXIT" }   # the boundary member (an out-of-chain seam)
    to   = { campaign = "ice_cavern",  field = "IC_ENT" }     # the next campaign's entry member

    [[journey]]                         # A STORY: no `entry`. How it starts is in its first campaign's own file
    campaigns = ["highgale"]            # ([journey] in highgale/campaign.toml), and one save keeps the player's place in
    save      = 1                       # every story of the hub, by this number (:class:`Home`, :mod:`ff9mapkit.home`)

plus the shared ``[hub]`` presentation table (:mod:`ff9mapkit.hub`). ``gen-hub`` builds ONLY the bare rows
(it rejects multi-campaign ones); ``assemble-journey`` resolves BOTH (a bare row is the degenerate
zero-campaign journey -- just warp to ``entry``) and folds :func:`ff9mapkit.hub.render_hub_field_toml` in as
its hub-emit step, so one renderer serves both paths.

This session ships the OFFLINE core (model + resolution + lint + hub emit) -- the namespace guarantee, fully
unit-testable with no game install. The in-game deploy ORCHESTRATION (``deploy_journey``: build each
campaign at its band, realize each link as a live warp, seed the entry, deploy the hub, wire New Game) layers
on top of the existing ``tools/deploy_campaign.py`` + ``retarget_newgame_warp.py`` and is the next, in-game
step (Hard Constraint §2: I can't see the running game, so deploys are human-verified).
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field, replace
from functools import cached_property
from itertools import combinations
from pathlib import Path
from typing import NamedTuple

from . import campaign as _campaign
from . import fileformat as _fileformat
from . import home as _home
from . import hometoml as _hometoml
from . import hub as _hub
from . import journeystart as _start
from . import pack as _pack
from . import things as _things
from .content.startup import SCENARIO_MAX                     # noqa: F401 -- the app's dialogs read it from here
from .flags import FIRST_SAFE_FLAG, KIT_STANDING_FLOOR, SAFE_CUSTOM_END, STORY_FINISHED, is_safe_custom
from .flags import collect_flag_defs as _collect_flag_defs
from .flags import resolve_project_flags as _resolve_project_flags
from .flags import resolve_scenario as _resolve_scenario
from .idsites import ways as _ways
from .tomlcache import load_toml as _load_toml
from .tomltext import Doc, edited, fmt

ID_LO, ID_HI = _pack.CUSTOM_ID_MIN, _pack.FIELD_ID_MAX   # custom field-id band (Int16 cap; CLAUDE.md §3)
WORLD_ID_LO, WORLD_ID_HI = _pack.WORLD_ID_LO, _pack.WORLD_ID_HI   # engine-RESERVED world-map location ids
#                                             (EVT_WORLD_WORLD00..12, the WorldMap()/wldMapNo values; owner + the
#                                             why: pack.py). A forked FIELD id here clobbers the world script in the
#                                             GLOBAL EventDB -> any field->overworld transition loads a field .eb
#                                             name from the World/ folder -> not found -> black screen. The custom
#                                             band MUST skip this sub-band (lint error below).
_SLUG_RE = re.compile(r"^[A-Za-z0-9_]+$")    # a journey id slug -> hub-choice key + seed namespace


class JourneyError(ValueError):
    """A journeys.toml / assembler problem (caught + printed by the CLI)."""


# ---------------------------------------------------------------- the parsed model
@dataclass
class JourneyRef:
    """A reference to a field. For a journey INSIDE a campaign: ``campaign`` is the folder name and ``field``
    is a member NAME (preferred) or a raw global id. For a BARE single-field journey: ``campaign`` is None and
    ``field`` is the real/forked field id the hub warps straight into."""
    campaign: "str | None"
    field: "str | int"


@dataclass
class JourneyLink:
    """A cross-campaign hand-off: the boundary member ``src_field`` in ``src_campaign`` is realized as a live
    warp into ``dst``. This is an explicit OVERRIDE row; ALL other cross-campaign warps auto-wire from the real
    ``.eb`` seams at deploy (:func:`auto_seam_links`), so a journey needs NO link rows and the wired set is the
    full connectivity GRAPH, not N-1."""
    src_campaign: str
    src_field: str            # the boundary member name (handoff schema: from.field, alias from.seam)
    dst: JourneyRef
    dst_entrance: int = 0     # arrival entrance in the next campaign's entry field (to.entrance; default 0)


@dataclass
class JourneySeed:
    """The journey's ``[journey.seed]`` table. ``raw`` is the whole of it, so the inventory/equipment it can also carry
    survives untouched; ``scenario`` + ``party`` are pulled out. :attr:`start` is the part a pick stamps."""
    scenario: "int | None" = None
    party: list = field(default_factory=list)
    raw: dict = field(default_factory=dict)

    @property
    def start(self) -> "_start.Start":
        return _start.Start(scenario=self.scenario, flags=list(self.raw.get("flags") or []), party_add=list(self.party))

    @property
    def is_empty(self) -> bool:
        return self.scenario is None and not self.party and not self.raw


@dataclass
class Journey:
    """One ``[[journey]]`` row, normalized. ``campaigns`` empty => a BARE single-field journey (``entry.field``
    is a real id, no links). Otherwise a multi-campaign arc: ``entry`` lands inside the first campaign and
    ``links`` chain the rest."""
    id: str
    name: str
    campaigns: list                      # ordered folder names; [] => bare single-field journey
    entry: JourneyRef
    seed: JourneySeed
    links: list                          # [JourneyLink]
    set_scenario: "int | None" = None    # the row's own starting state (`story-seed --hub` writes these five), as
    set_flags: list = field(default_factory=list)       # written: names unresolved. starting_state() joins it with
    set_words: list = field(default_factory=list)       # the [journey.seed] table and resolves both.
    party_add: list = field(default_factory=list)
    party_remove: list = field(default_factory=list)
    entrance: "int | None" = None        # arrival entrance into the entry field (frames the entry camera)
    tuning: dict = field(default_factory=dict)   # [journey.tuning]: mod-GLOBAL player/ability CSV deltas (the same
    #                                  blocks a field.toml carries), injected into the entry member at deploy
    exits: tuple = ()                    # DECLARED intended-boundary field ids: a forked field's warp to one of
                                         #   these is the arc's edge (a deliberate exit to vanilla / a not-yet-forked
                                         #   next zone), NOT a bug -> the leak lint stays quiet about it.
    unread: list = field(default_factory=list)          # a sentence per key of the row nothing reads (a typo)
    card: "_start.Card | None" = None    # a STORY of the hub: the [journey] table of its first campaign says how it
    #                                      starts, and the row names no entry. None = a row that says it itself
    place: int = 0                       # the row's place in the file, from 0
    save: "int | None" = None            # the story's number in a player's save, as the row says it. None = it says none
    wrong: list = field(default_factory=list)           # a sentence per key of the row that may not be there
    held: "dict | None" = None           # the row was taken out (its ``removed``), and holds these numbers for the rows
    #                                      below it: {folder: Numbers}. None = it is in the file like any other

    @property
    def is_bare(self) -> bool:
        return not self.campaigns

    @property
    def number(self) -> int:
        """Where the story's record lies in a save (:class:`ff9mapkit.home.Record`): what the row says, else its place in
        the file, from 1."""
        return self.place + 1 if self.save is None else self.save

    @property
    def row_start(self) -> "_start.Start":
        """The starting state in the row's own keys, as written."""
        return _start.Start(self.set_scenario, self.set_flags, self.set_words, self.party_add, self.party_remove)

    @property
    def start(self) -> "_start.Start":
        """The whole starting state, the row's keys and the ``[journey.seed]`` table together, as written.
        :func:`starting_state` is the resolved one a hub is built from."""
        return _start.join(self.row_start, self.seed.start)

    @property
    def hub_scenario(self) -> "int | None":
        """The beat the hub seeds before warping in: the seed's scenario if present, else the row's
        ``set_scenario``."""
        return self.start.scenario


@dataclass
class JourneyManifest:
    """A whole ``journeys.toml``: the ``[hub]`` presentation table (raw dict; :mod:`ff9mapkit.hub` owns its
    schema) + the parsed journeys + the manifest path (its parent is the project root the campaign folders are
    relative to). ``flags`` = the top-level ``[[flag]]`` table: JOURNEY-GLOBAL named story flags (the whole-game
    tier -- shared across EVERY campaign, propagated to every member by name; cross-campaign story state)."""
    hub: dict                            # of a hub that is a ROOM (``room = "<field.toml>"``): with the id and the name
    #                                      that room has in its own file
    journeys: list                       # [Journey], as the hub lists them: in the order of ``[hub] order``, else the file's
    path: Path
    flags: list = field(default_factory=list)   # [{name, index}] journey-global named flags (cross-campaign)
    hub_wrong: str = ""                  # why the room that is the hub can't be read
    removed: list = field(default_factory=list)         # [Journey]: the rows that were taken out (:attr:`Journey.held`)

    @property
    def rows(self) -> list:
        """Every row in the order of the FILE, also those that were taken out. Where the files say no numbers, a save knows
        a story by the place of its row, and the story flags of its rooms come after those of the rows above it: whatever
        counts asks here."""
        return sorted([*self.journeys, *self.removed], key=lambda j: j.place)

    @property
    def numbered(self) -> bool:
        """Whether the rows say their stories' numbers in a save (``save``)."""
        return any(j.save is not None for j in self.rows)

    @property
    def wrong_saves(self) -> list:
        """What is wrong with the numbers that the rows say. A save finds the player's place in a story by its number, so
        where one row says it all of them do, and no two stories have the same."""
        if not self.numbered:
            return []
        out, has = [], {}
        for j in (j for j in self.rows if j.card is not None):
            if j.save is None:
                out.append(f"story {j.id!r}: its row says no number for a save, and other rows do. Write save = N into it, "
                           f"a number that no other story has.")
            elif has.setdefault(j.save, j) is not j:
                out.append(f"stories {has[j.save].id!r} and {j.id!r} both say save = {j.save}, so the hub would take the "
                           f"player's place in one for the place in the other. Give the one that nobody has played yet a "
                           f"number of its own.")
        free = home_of(self).free_saves if out else []
        return [f"{said} {f'{free[0]} is free.' if free else 'There is none left.'}" for said in out]

    @property
    def root(self) -> Path:
        return self.path.parent

    @property
    def hub_room(self) -> "Path | None":
        """The field.toml of a hub you designed (``[hub] room``). None = the hub is generated from the table."""
        return self.root / str(self.hub["room"]) if self.hub.get("room") else None

    @property
    def hub_campaign(self) -> "str | None":
        """The folder of the campaign that is the hub (``[hub] campaign``): a hub of several rooms, such as a town. The
        stories lead back to its first room, which counts as :attr:`hub_room`. None = the hub is one room by itself."""
        return self.hub["campaign"] if isinstance(self.hub.get("campaign"), str) else None

    @property
    def campaigns(self) -> list:
        """The folders of all campaigns that a deploy of the file installs: those of its journeys, then the hub's."""
        mine = [self.hub_campaign] if self.hub_campaign else []
        return list(dict.fromkeys([*(f for j in self.journeys for f in j.campaigns), *mine]))

    @property
    def hub_at(self) -> str:
        """Where the hub's field id and its name are written, for a message that asks for others."""
        return f"[field] in {self.hub['room']}" if self.hub.get("room") else f"[hub] in {self.path.name}"


# ---------------------------------------------------------------- the resolved plan
@dataclass
class ResolvedJourney:
    """A journey resolved into the global namespace: the entry field id the hub warps into, each campaign's
    member id list (for disjointness reporting) + assigned flag window, and each link's resolved src/dst global
    ids. A pure derived view over the manifest + the loaded campaign plans -- the assembler's deploy step
    consumes this; lint produces its findings from the same resolution."""
    journey: Journey
    entry_id: int
    campaign_ids: dict                   # folder -> [member new_ids]
    flag_windows: dict                   # folder -> (lo, hi, per_field), of the campaigns whose rows say no story flags
    links: list                          # [{src_campaign, src_field, src_id, dst_campaign, dst_field, dst_id}]


# ---------------------------------------------------------------- loading (pure, tk-free)
def _ref_from(value, *, what: str) -> JourneyRef:
    """Parse an ``entry`` / link endpoint value: a bare int (-> a campaign-less ref) or an inline table
    ``{campaign, field}``. Raises :class:`JourneyError` on a malformed table (the structural floor)."""
    if isinstance(value, dict):
        if "campaign" not in value or "field" not in value:
            raise JourneyError(f"{what} table needs both 'campaign' and 'field' (got {sorted(value)})")
        return JourneyRef(campaign=str(value["campaign"]), field=value["field"])
    try:
        return JourneyRef(campaign=None, field=int(value))
    except (TypeError, ValueError):
        raise JourneyError(f"{what} must be a field id (int) or a {{campaign, field}} table (got {value!r})")


def _link_from(raw: dict, jid: str) -> JourneyLink:
    """Parse one ``[[journey.link]]`` row. ``from`` names the boundary member (key ``field`` preferred, alias
    ``seam`` for the handoff schema); ``to`` is the next campaign's entry ref."""
    if "from" not in raw or "to" not in raw:
        raise JourneyError(f"story {jid!r}: a [[journey.link]] needs both 'from' and 'to'")
    frm = raw["from"]
    if not isinstance(frm, dict) or "campaign" not in frm:
        raise JourneyError(f"story {jid!r}: link 'from' must be a {{campaign, field}} table")
    # the boundary member: `field` (preferred) or `seam` (handoff alias) -- both name the source member
    src_field = frm.get("field", frm.get("seam"))
    if src_field is None:
        raise JourneyError(f"story {jid!r}: link 'from' needs 'field' (the boundary member; alias 'seam')")
    to = raw["to"]
    entrance = int(to["entrance"]) if isinstance(to, dict) and "entrance" in to else 0
    return JourneyLink(src_campaign=str(frm["campaign"]), src_field=str(src_field),
                       dst=_ref_from(to, what=f"story {jid!r} link 'to'"), dst_entrance=entrance)


def _seed_from(raw, what: str = "journey") -> JourneySeed:
    if raw is None:
        return JourneySeed()
    if not isinstance(raw, dict):
        raise JourneyError(f"{what}: [journey.seed] must be a table (got {type(raw).__name__})")
    st = _start.from_seed(raw, what, JourneyError)
    return JourneySeed(scenario=st.scenario, party=st.party_add,
                       raw={**raw, "flags": st.flags} if "flags" in raw else dict(raw))


def _tuning_from(raw) -> dict:
    """Normalize a ``[journey.tuning]`` table -> ``{block: [rows]}`` (a single inline table is coerced to a
    1-list, like a field.toml block). Structural only; unknown block names + bad rows are :func:`lint_manifest`'s
    job (so ``load_journeys`` stays a pure parse). ``None`` -> ``{}``."""
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise JourneyError(f"[journey.tuning] must be a table (got {type(raw).__name__})")
    return {k: (v if isinstance(v, list) else [v]) for k, v in raw.items()}


def _exits_from(row: dict, jid: str) -> tuple:
    try:
        return tuple(int(x) for x in (row.get("exits") or []))
    except (TypeError, ValueError):
        raise JourneyError(f"story {jid!r}: 'exits' must be a list of field ids (ints)")


def _story_row(root: Path, row: dict, place: int) -> Journey:
    """A ``[[journey]]`` row with ``campaigns`` and no ``entry``: the story of its first campaign. The name, the first
    room and the start are read from that campaign's own file, so everything that lists journeys shows them as for any
    other row. A campaign that is not there yet gives an empty card; :func:`load_campaign_plans` says what is missing."""
    campaigns = [str(c) for c in row["campaigns"]]
    first = campaigns[0]
    try:
        plan = _campaign.load_campaign(_campaign_path(root, first))
    except (OSError, ValueError, KeyError, TypeError):
        plan = None
    jid = row_id(row)
    what, cards = f"story {jid!r}", f"[journey] in {first}/campaign.toml"
    save = _start.whole(row.get("save"), f"{what}: save", JourneyError)
    if save is not None and not 1 <= save <= _home.MAX_STORIES:
        raise JourneyError(f"{what}: save = {save}, but a hub can keep the player's place under the numbers 1 to "
                           f"{_home.MAX_STORIES} only")
    try:
        card = _start.read_card((plan.journey if plan else None) or {}, cards, JourneyError)
    except JourneyError:
        if not row.get("removed"):
            raise
        card = _start.read_card({}, cards, JourneyError)      # it starts no story while the row is out
    seed = {k: v for k, v in (row.get("seed") or {}).items()} if isinstance(row.get("seed") or {}, dict) else {}
    start_here = [k for k in (*_start.ROW.values(), "entrance") if k in row]
    start_here += [f"[journey.seed] {k}" for k in ("scenario", "flags", "party") if k in seed]
    wrong = [f"{what}: {', '.join(start_here)} on a row that names no entry: how this story starts is in the {cards}. "
             f"Move {'it' if len(start_here) == 1 else 'them'} there."] if start_here else []
    return Journey(
        id=jid, name=card.name or (plan.name if plan else "") or _hub._humanize(jid), campaigns=campaigns,
        entry=JourneyRef(campaign=first, field=plan.entry_name if plan else ""), entrance=plan.entry_entrance if plan else 0,
        seed=JourneySeed(raw={k: v for k, v in seed.items() if k not in ("scenario", "flags", "party")}),
        links=[_link_from(lk, jid) for lk in row.get("link", [])], tuning=_tuning_from(row.get("tuning")),
        exits=_exits_from(row, jid), card=card, place=place, save=save, wrong=wrong,
        unread=(_start.unread({k: v for k, v in row.items() if k not in (*_start.ROW.values(), "entrance")},
                              _start.STORY_KEYS, what, other=_start.CARD_KEYS, other_what=f"in the {cards}")
                + _start.unread(seed, _start.SEED_KEYS, f"{what}: [journey.seed]") + card.unread))


def load_journeys(path) -> JourneyManifest:
    """Parse a ``journeys.toml`` into a :class:`JourneyManifest`. Raises :class:`JourneyError` on a STRUCTURAL
    problem (not a manifest; a journey missing ``id``/``entry``; a multi-campaign row whose ``entry`` isn't a
    ``{campaign, field}`` table; a malformed link). Semantic checks (campaigns exist, id/flag disjointness,
    links resolve, ranges) are :func:`lint_manifest`'s job so the CLI prints them all at once. Pure + tk-free
    (mirrors :func:`ff9mapkit.campaign.load_campaign`) -- unit-testable with no game install."""
    p = Path(path)
    data = _load_toml(p)
    if "hub" not in data and "journey" not in data:
        raise JourneyError(f"{p}: no journeys.toml (it has no [hub] table and no [[journey]] rows)")
    _fileformat.upgrade(data, "journeys", where=p.name, error=JourneyError)

    rows = []
    for i, j in enumerate(data.get("journey", [])):
        if j.get("campaigns") and "entry" not in j:
            rows.append(_story_row(p.parent, j, i))
            continue
        if "id" not in j:
            raise JourneyError(f"[[journey]] #{i}: missing required key 'id' (the stable slug)")
        jid = str(j["id"])
        if "entry" not in j:
            raise JourneyError(f"story {jid!r}: missing required key 'entry' (the New-Game landing field), or "
                               f"'campaigns' (a story that starts as its first campaign's own [journey] table says)")
        campaigns = [str(c) for c in j.get("campaigns", [])]
        entry = _ref_from(j["entry"], what=f"story {jid!r} entry")
        # consistency: a multi-campaign journey's entry must name a campaign; a bare row's must not.
        if campaigns and entry.campaign is None:
            raise JourneyError(f"story {jid!r}: has campaigns but entry is a bare field id -- a "
                               f"multi-campaign entry must be {{campaign = \"<folder>\", field = \"<member>\"}}")
        if not campaigns and entry.campaign is not None:
            raise JourneyError(f"story {jid!r}: entry names campaign {entry.campaign!r} but the story "
                               f"lists no 'campaigns' -- add it to campaigns, or use a bare entry = <id>")
        links = [_link_from(lk, jid) for lk in j.get("link", [])]
        if not campaigns and links:
            raise JourneyError(f"story {jid!r}: a bare single-field story can't have [[journey.link]]s "
                               f"(links chain campaigns; this story has none)")
        exits = _exits_from(j, jid)
        what = f"story {jid!r}"
        st = _start.from_row(j, what, JourneyError)
        seed = _seed_from(j.get("seed"), what)
        rows.append(Journey(
            id=jid, name=str(j.get("name") or _hub._humanize(jid)), campaigns=campaigns, entry=entry,
            seed=seed, links=links, set_scenario=st.scenario, set_flags=st.flags, set_words=st.words,
            party_add=st.party_add, party_remove=st.party_remove,
            entrance=_start.whole(j.get("entrance"), f"{what}: entrance", JourneyError),
            tuning=_tuning_from(j.get("tuning")), exits=exits, place=i,
            unread=(_start.unread(j, _start.ROW_KEYS, what, other=_start.SEED_KEYS, other_what="in [journey.seed]")
                    + _start.unread(seed.raw, _start.SEED_KEYS, f"{what}: [journey.seed]", other=_start.ROW_KEYS,
                                    other_what="on the [[journey]] row itself"))))

    for row, j in zip(rows, data.get("journey", [])):
        if j.get("removed"):
            row.held = _held(p.parent, row, j["removed"])
    flags = [{"name": str(f.get("name", "")), "index": f.get("index")}
             for f in (data.get("flag", []) or []) if isinstance(f, dict)]
    hub, wrong = _hub_table(p.parent, dict(data.get("hub", {})))
    at = {jid: k for k, jid in enumerate(_menu_order(hub))}
    return JourneyManifest(hub=hub, path=p, flags=flags, hub_wrong=wrong, removed=[j for j in rows if j.held is not None],
                           journeys=sorted((j for j in rows if j.held is None), key=lambda j: at.get(j.id, len(at))))


def _menu_order(hub: dict) -> list:
    """``[hub] order``: the ids of the journeys as the hub is to list them. One that it doesn't name comes after them."""
    if not isinstance(hub.get("order") or [], list):
        raise JourneyError("[hub] order must be a list of story ids, e.g. [\"highgale\", \"village\"]")
    return [str(jid) for jid in hub.get("order") or []]


class Numbers(NamedTuple):
    """What the numbers of a campaign are counted from. A row that was taken out says it for each of its campaigns, so that
    the rows below it keep theirs when those campaigns change, or go."""
    rooms: int                           # how many rows it has; 0 = the campaign was not made yet
    flags_per_field: int = 1
    flag_base: int = 0
    flags: tuple = ()                    # [(first, last)]: the story flags of its rooms, where its rows say them

    @classmethod
    def of(cls, plan: "_campaign.CampaignPlan") -> "Numbers":
        return cls(len(plan.rows), plan.flags_per_field, plan.flag_base, tuple(plan.flag_spans) if plan.numbered else ())

    @property
    def rows(self) -> range:
        return range(self.rooms)

    # ... and the same questions as to a campaign that is there (campaign.CampaignPlan)
    @property
    def numbered(self) -> bool:
        return bool(self.flags)

    @property
    def flag_spans(self) -> list:
        return list(self.flags) or [(self.flag_base, self.flag_base + self.rooms * max(1, self.flags_per_field) - 1)]

    def at(self, flag_base) -> "Numbers":
        return self if flag_base is None or self.numbered else self._replace(flag_base=flag_base)

    def said(self) -> dict:
        """As a row says it."""
        if not self.rooms:
            return {"rooms": 0}
        flags = {"flags": [list(pair) for pair in self.flags]} if self.flags else {"flag_base": self.flag_base}
        return {"rooms": self.rooms, "flags_per_field": self.flags_per_field, **flags}

    @classmethod
    def read(cls, row: dict) -> "Numbers":
        """The other way round. Raises ``TypeError``/``ValueError`` where a row says something else."""
        spans = row.get("flags", [])
        if not all(len(pair) == 2 for pair in spans):
            raise ValueError("flags")
        return cls(**{k: _start.whole(v, k) for k, v in row.items() if k != "flags"},
                   flags=tuple(tuple(_start.whole(n, "flags") for n in pair) for pair in spans))


#: What stands beside the two keys that keep the rows of a journeys.toml where they are.
ORDER_SAYS = "# How the hub lists them. The rows below keep their places: a save finds a story by the place of its row."
REMOVED_SAYS = "# out of the hub. The row stays: a save finds the stories below by their places."
#: ... in a file that says the numbers of its stories, and of some campaigns not: ...
ORDER_FLAGS = "# How the hub lists them. The rows below keep their places: the story flags of some campaigns count from there."
REMOVED_NUMBERED = "# out of the hub. The row stays: a save may hold its number, so no other story may get it."
#: ... and beside the number that a row says itself, whatever its place.
SAVE_SAYS = "# its number in a player's save: no other story may ever have it"


def order_says(manifest: JourneyManifest) -> str:
    """What stands above the ``order`` of this file's hub; ``""`` where nothing counts from the places of the rows."""
    if not manifest.numbered:
        return ORDER_SAYS
    return ORDER_FLAGS if home_of(manifest).windows else ""


def removed_says(manifest: JourneyManifest) -> str:
    """What stands behind ``removed`` in a row of this file."""
    return REMOVED_NUMBERED if manifest.numbered else REMOVED_SAYS


def _held(root: Path, j: Journey, said) -> dict:
    """:attr:`Journey.held` of a row whose ``removed`` says ``said``. With ``true``, as one writes it by hand, the campaigns
    themselves are asked, and one that is not there has no numbers here (:func:`load_campaign_plans` says so)."""
    if said is True:
        found = {}
        for f in j.campaigns:
            try:
                found[f] = Numbers.of(_campaign.load_campaign(_campaign_path(root, f)))
            except (OSError, ValueError, KeyError, TypeError):
                continue
        return found
    try:
        rows = [Numbers.read(row) for row in said]
    except (TypeError, ValueError, AttributeError):
        rows = []
    if not rows or len(rows) != len(j.campaigns):
        raise JourneyError(f"story {j.id!r}: removed must be true, or say for each campaign of the row how many rooms it "
                           f"had and how its story flags were numbered: {_removed_form(j.save is not None)}")
    return dict(zip(j.campaigns, rows))


def _removed_form(numbered: bool) -> str:
    """An example of a ``removed`` that says the numbers. ``numbered`` = for a file whose rows say theirs."""
    had = Numbers(14, 16, flags=((10400, 10623),)) if numbered else Numbers(14, 8, 10400)
    return f"removed = {fmt([had.said()])}"


def _with_held(journeys, plans: dict) -> dict:
    """``plans`` with the :class:`Numbers` of the campaigns that only a row has that was taken out."""
    return {**{f: (n, None) for j in journeys for f, n in (j.held or {}).items() if n.rooms}, **plans}


def _hub_table(root: Path, hub: dict) -> "tuple[dict, str]":
    """The ``[hub]`` table, and what is wrong with the room it names. ``room = "HOME/home.field.toml"`` makes the hub a
    room you designed: its field id and name are in that file, and everything that asks for them asks the table."""
    if hub.get("campaign"):
        return _hub_town(root, hub)
    if not hub.get("room"):
        return hub, ""
    room = root / str(hub["room"])
    try:
        own = _load_toml(room).get("field")
        own = {"id": int(own["id"]), "name": str(own["name"])}
    except OSError:
        return hub, f"[hub] room = {hub['room']!r}: there is no such file at {room}"
    except (ValueError, KeyError, TypeError) as e:       # a TOML error is a ValueError
        return hub, f"[hub] room = {hub['room']!r}: that file has no [field] with an id and a name ({e})"
    if hub.get("id") not in (None, own["id"]):
        return hub, (f"[hub] id = {hub['id']} but its room {hub['room']!r} is field {own['id']}. The room's own file says "
                     f"it: take the id out of [hub].")
    return {**hub, **own}, ""


def _seen_from(folder, root) -> str:
    """A folder as a file in ``root`` names it."""
    folder, root = Path(folder).resolve(), Path(root).resolve()
    return folder.relative_to(root).as_posix() if folder.is_relative_to(root) else str(folder)


def _hub_town(root: Path, hub: dict) -> "tuple[dict, str]":
    """The same for ``campaign = "town"``, a hub of several rooms: the room that the campaign starts in (its
    ``entry_field``) is the one with the hub's id and name, and stands in the table as ``room``."""
    folder = hub["campaign"]
    what = f"[hub] campaign = {folder!r}"
    if not isinstance(folder, str):
        return hub, f"{what}: it is the folder of one campaign, in quotes"
    if hub.get("room"):
        return hub, f"{what}, and room = {hub['room']!r}: the hub is one or the other. With the campaign, take `room` out."
    path = _campaign_path(root, folder)
    if not path.is_file():
        return hub, f"{what}: there is no campaign.toml at {path}"
    try:
        plan = _campaign.load_campaign(path)
        first = next((m for m in plan.members if m.name == plan.entry_name), None)
        own = {} if first is None else {"room": f"{folder}/{first.toml_rel}", "id": int(first.new_id),
                                        "name": _campaign.built_name(path.parent, first)}
    except (OSError, ValueError, KeyError, TypeError) as e:
        return hub, f"{what}: its campaign.toml can't be read ({e})"
    if not own:
        return hub, (f"{what}: its entry_field {plan.entry_name!r} is none of its rooms. The stories lead back to that room, so "
                     f"it has to be one." if plan.members else f"{what}: it has no room yet, and the stories lead back to one.")
    if hub.get("id") not in (None, own["id"]):
        return hub, (f"[hub] id = {hub['id']} but the first room of campaign {folder!r} is field {own['id']}. The campaign says "
                     f"it: take the id out of [hub].")
    return {**hub, **own}, ""


# ---------------------------------------------------------------- resolution
def _campaign_path(root, folder) -> Path:
    return Path(root) / folder / "campaign.toml"


def load_campaign_plans(manifest: JourneyManifest) -> dict:
    """Load every campaign folder referenced by the manifest exactly once: ``folder -> (CampaignPlan, dir)``.
    Raises :class:`JourneyError` if a referenced folder has no readable ``campaign.toml``: the campaigns come first."""
    plans: dict = {}
    for folder in manifest.campaigns:
        cpath = _campaign_path(manifest.root, folder)
        if not cpath.is_file():
            raise JourneyError(f"campaign folder {folder!r}: no campaign.toml at {cpath} -- make it first: "
                               f"`ff9mapkit new-campaign {folder} --name <name>` for rooms of your own, or fork "
                               f"it (`ff9mapkit import-chain <seed> --out {folder}`)")
        try:
            plans[folder] = (_campaign.load_campaign(cpath), cpath.parent)
        except (_campaign.CampaignError, tomllib.TOMLDecodeError, OSError) as e:
            raise JourneyError(f"campaign folder {folder!r}: {e}")
    for j in manifest.removed:
        if gone := [f for f in j.campaigns if f not in j.held and f not in plans]:
            why = ("Its rooms have story flags that no other room may get. Say in its row which" if manifest.numbered else
                   "The rows below it get other story flags without it, and every save would read the wrong ones. Say in its "
                   "row what it had")
            raise JourneyError(f"story {j.id!r} was taken out, and {gone[0]}/campaign.toml can't be read any more. {why}: "
                               f"{_removed_form(manifest.numbered)}")
    return plans


def taken_out(manifest: JourneyManifest) -> list:
    """``[(field id, name)]`` of the rooms that a deploy of this file leaves out because a row says so (``removed``): the
    room's own in its campaign.toml, or its story's here."""
    there = _readable_plans(manifest)
    gone = {f: p for f, p in _readable_plans(manifest, manifest.removed).items() if f not in there}
    return [(m.new_id, _campaign.built_name(p.root, m))
            for p, rooms in [*((p, p.removed) for p in there.values()), *((p, p.rows) for p in gone.values())] for m in rooms]


class RoomWays(dict):
    """``{folder: {room: [Way]}}``: the ways out of every campaign's rooms (:func:`ff9mapkit.campaign.room_ways`). A
    campaign's files are read once, when it is first asked for: a file can list hundreds of rooms."""

    def __init__(self, plans: dict):
        super().__init__()
        self._plans = plans                          # folder -> CampaignPlan

    def __missing__(self, folder) -> dict:
        self[folder] = found = _campaign.room_ways(self._plans[folder])
        return found


class Joined:
    """What a ``journeys.toml`` adds to the files of ONE of its campaigns, for :func:`ff9mapkit.campaign.lint_campaign`
    and :func:`ff9mapkit.campaign.build_campaign`: the fields a door of it may lead to besides its own rooms, the ways
    in from them, and the story flags its rooms can name. Each part is read when a check first asks for it."""

    def __init__(self, manifest: JourneyManifest, folder: str, *, plans: dict, ways: "RoomWays | None" = None,
                 home: "Home | None" = None):
        self.file, self.where = manifest.path, manifest.path.name
        self._manifest, self._folder, self._all, self._home = manifest, folder, plans, home
        self._plans = {f: p for f, p in plans.items() if f != folder}
        self._ways = RoomWays(self._plans) if ways is None else ways

    @cached_property
    def songs(self) -> set:
        """The numbers of the songs that the rooms of its other campaigns bring, and the hub's room."""
        return _songs_of(self._manifest, self._plans)

    @cached_property
    def flag_names(self) -> dict:
        """``{name: index}`` of the file's own ``[[flag]]`` table, and what its stories add (:func:`room_flag_names`)."""
        return room_flag_names(self._manifest)

    @cached_property
    def fields(self) -> frozenset:
        """The field ids that are installed with this campaign, or that its journey names: the rooms of the other
        campaigns, the hub, the rooms that bare rows start in, and the ways out it declares (``exits``)."""
        ids = {m.new_id for plan in self._plans.values() for m in plan.members}
        ids.add(self._manifest.hub.get("id"))
        for j in self._manifest.journeys:
            if j.is_bare:
                ids.add(j.entry.field)
            elif self._folder in j.campaigns:
                ids.update(j.exits)
        return frozenset(i for i in ids if isinstance(i, int))

    @property
    def plans(self) -> dict:
        """``{folder: CampaignPlan}`` of the other campaigns."""
        return self._plans

    @property
    def is_hub(self) -> bool:
        """Whether the campaign is the hub (:attr:`JourneyManifest.hub_campaign`)."""
        return bool(self._folder) and self._folder == self._manifest.hub_campaign

    @property
    def starts_here(self) -> bool:
        """Whether a journey starts in this campaign, or the player's whole save. One that only leads through it comes in by
        a door."""
        return not self._folder or self.is_hub or any(j.entry.campaign == self._folder for j in self._manifest.journeys)

    @cached_property
    def home(self) -> "Home":
        """The stories of the file (:class:`Home`)."""
        return self._home or Home(self._manifest, {f: (p, p.root) for f, p in self._all.items()})

    def place(self, room_id: int, *, adopt: bool = False) -> "_home.Place | None":
        """What this campaign's room ``room_id`` is to them."""
        return self.home.place(self._folder, room_id, adopt=adopt)

    @cached_property
    def in_story(self) -> bool:
        """Whether the campaign is in a story of the file. A save keeps the player's place in it, so its rooms have the
        numbers of this file, whichever command builds them. For any other campaign the ``flag_base`` in its own file
        counts when it is built by itself."""
        return any(j.card is not None and self._folder in j.campaigns for j in self._manifest.journeys)

    @property
    def flag_base(self) -> "int | None":
        """The first story flag of a campaign that is in a story. None: it is in none, or its rows say their flags."""
        return self.home.windows.get(self._folder, (None,))[0] if self.in_story else None

    def keeps(self, lo: int, hi=None) -> "Kept | None":
        """:meth:`Home.keeps`."""
        return self.home.keeps(lo, hi)

    @property
    def sets(self) -> frozenset:
        """:attr:`Home.sets`."""
        return self.home.sets

    @cached_property
    def free_flag(self) -> "int | None":
        """A story flag that nothing in the file has (:func:`_free_flag`)."""
        return _free_flag(self.home)

    @cached_property
    def ways_in(self) -> list:
        """``[(who, field id, entrance)]``: every way out of another campaign's rooms that names where the party
        arrives, wherever it leads."""
        return [(f"{folder}/{room}" + ("" if w.what == "door" else f"'s {w.what}"), w.dest, w.entrance)
                for folder in self._plans for room, ways in self._ways[folder].items() for w in ways
                if w.entrance is not None]

    def card_unread(self, ids=()) -> str:
        """:func:`card_unread` for this campaign."""
        return card_unread(self._manifest, self._folder, ids)

    @cached_property
    def leads_on(self) -> list:
        """``[(plan, its folder)]``: the other campaigns of the story that starts in this one."""
        rows = [j for j in self._manifest.journeys if j.card is not None and j.campaigns[0] == self._folder]
        return [(self._all[f], self._all[f].root) for j in rows[:1] for f in j.campaigns[1:] if f in self._all]


def rows_into(manifest: JourneyManifest, folder: str, ids=()) -> list:
    """The rows that lead into the campaign ``folder``, whose rooms are ``ids``: by its name, or by the id of a room."""
    return [j for j in manifest.journeys if folder in j.campaigns or (j.is_bare and j.entry.field in ids)]


def card_unread(manifest: JourneyManifest, folder: str, ids=()) -> str:
    """Why nothing reads the ``[journey]`` card of the campaign ``folder``: the rows that lead there (:func:`rows_into`)
    start some other way. ``""`` when a story starts with it, and when no row leads there."""
    if folder == manifest.hub_campaign:
        return "it is the hub, and no story: the player is at home there"
    rows = rows_into(manifest, folder, ids)
    if not rows or any(j.card is not None and j.campaigns[0] == folder for j in rows):
        return ""
    row = rows[0]
    if row.is_bare:
        return (f"story {row.id!r} starts in its room {row.entry.field}, and as its own row says. With `campaigns = "
                f"[\"<its folder>\"]` there in place of the `entry`, it starts as this says")
    if row.card is not None or row.entry.campaign != folder:
        return f"it is not the first campaign of story {row.id!r}"
    return f"story {row.id!r} has an `entry`, and starts as its own row says. Without that, it starts as this says"


def joined(manifest: JourneyManifest, folder: str) -> Joined:
    """What this file adds to one of its campaigns."""
    return Joined(manifest, folder, plans=_readable_plans(manifest))


def joined_beside(campaign_dir, ids=()) -> "Joined | None":
    """The :class:`Joined` of a campaign that is checked, built or deployed on its own (:func:`_beside`)."""
    got = _beside(campaign_dir, ids)
    return joined(*got) if got else None


def rows_beside(campaign_dir, ids=()) -> "tuple[Path, list] | None":
    """That ``journeys.toml``, and its rows that lead into the campaign."""
    got = _beside(campaign_dir, ids)
    return (got[0].path, rows_into(*got, ids)) if got else None


def _beside(campaign_dir, ids=()) -> "tuple[JourneyManifest, str] | None":
    """The ``journeys.toml`` that lists a campaign, or that starts a journey in one of its rooms (``ids``), and what it
    calls the campaign ("" for the second). That file is in the folder above it, else in its own, else two up (a campaign
    in a subfolder). None when there is none, or it cannot be read (its own check says why)."""
    here = Path(campaign_dir).resolve()
    for manifest in _manifests_near(here):
        root = manifest.root
        mine = next((f for f in manifest.campaigns if Path(f).name == here.name and (root / f).resolve() == here), None)
        if mine is not None or any(j.is_bare and j.entry.field in ids for j in manifest.journeys):
            return manifest, mine or ""
    return None


def hub_with(campaign_dir) -> "JourneyManifest | None":
    """The ``journeys.toml`` whose hub the campaign in this folder is (:attr:`JourneyManifest.hub_campaign`)."""
    manifest, folder = _beside(campaign_dir) or (None, None)
    return manifest if manifest is not None and folder and folder == manifest.hub_campaign else None


def _near(folder: Path) -> list:
    """The folders whose ``journeys.toml`` can speak of what lies in ``folder``: the one above it, itself, two up."""
    return list(dict.fromkeys((folder.parent, folder, folder.parent.parent)))


def _manifests_near(folder):
    """Every ``journeys.toml`` that can speak of what lies in ``folder``, nearest first."""
    for root in _near(folder):
        if (root / "journeys.toml").is_file():
            try:
                yield load_journeys(root / "journeys.toml")
            except (OSError, ValueError):
                continue


def hub_of(room_toml) -> "JourneyManifest | None":
    """The ``journeys.toml`` whose hub this room is (its ``[hub] room`` names the file). None for any other room."""
    path = Path(room_toml).resolve()
    return next((m for m in _manifests_near(path.parent) if m.hub_room is not None and m.hub_room.resolve() == path), None)


def home_of(manifest: JourneyManifest) -> "Home":
    """The stories of the file (:class:`Home`), of the campaigns that can be read."""
    return Home(manifest, {f: (p, p.root) for f, p in _readable_plans(manifest).items()})


def _readable_plans(manifest: JourneyManifest, rows=None) -> dict:
    """``{folder: CampaignPlan}`` of the file's campaigns (or of ``rows``), without those that are not made yet or that
    their own check has something to say about."""
    plans = {}
    for f in manifest.campaigns if rows is None else dict.fromkeys(f for j in rows for f in j.campaigns):
        try:
            plans[f] = _campaign.load_campaign(_campaign_path(manifest.root, f))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return plans


def _campaign_of(room_toml) -> "tuple[_campaign.CampaignPlan, Path] | None":
    """The campaign a room belongs to, with its folder: the ``campaign.toml`` that lists it, beside it or one folder up."""
    here = Path(room_toml).resolve()
    for folder in (here.parent, here.parent.parent):
        if not (folder / "campaign.toml").is_file():
            continue
        try:
            plan = _campaign.load_campaign(folder / "campaign.toml")
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if any((folder / m.toml_rel).resolve() == here for m in plan.members):
            return plan, folder
    return None


def member_of(room_toml) -> "_campaign.MemberOf | None":
    """What its campaign gives the room in this file (:class:`ff9mapkit.campaign.MemberOf`), for a room that is loaded by
    itself. None for a room of no campaign."""
    got = _campaign_of(room_toml)
    if got is None:
        return None
    (plan, folder), here = got, Path(room_toml).resolve()
    i = next(i for i, m in plan.placed() if (folder / m.toml_rel).resolve() == here)
    return _campaign.MemberOf(plan, folder, i, joined_beside(folder, {m.new_id for m in plan.members}))


def _numbers_of(plans: dict) -> set:
    """The numbers of the battles that these campaigns bring."""
    from .campaignbattles import numbers
    return {n for plan in plans.values() for n in numbers(plan)}


def _hub_tables(manifest: JourneyManifest) -> "dict | None":
    """The tables of the room that is the hub, None where there is none, or it can't be read, or it is one of a campaign's
    and counts among those."""
    try:
        return _campaign.load_room(manifest.hub_room) if manifest.hub_room and not manifest.hub_campaign else None
    except _campaign._ROOM_ERRORS:
        return None


def _songs_of(manifest: JourneyManifest, plans: dict) -> set:
    """The numbers of the songs that the rooms of these campaigns bring, and the hub's room."""
    from .campaignassets import own_songs
    rooms = [(m.new_id, raw) for plan in plans.values() if plan.root is not None
             for _i, m, raw in _campaign._member_tomls(plan, plan.root)]
    return own_songs([*rooms, (manifest.hub.get("id"), _hub_tables(manifest) or {})])


def battles_beside_hub(room_toml) -> set:
    """The battles that are installed with the room in this file because it is a hub: those of its stories' campaigns."""
    manifest = hub_of(room_toml) if room_toml is not None else None
    return _numbers_of(_readable_plans(manifest)) if manifest else set()


def hub_flag_names(room_toml) -> dict:
    """``{name: index}`` of the flags that a room of no campaign can name beside its own: the hub's all of its
    ``journeys.toml`` (:func:`room_flag_names`), any other the stories of the file near it, which it may offer."""
    manifest = hub_of(room_toml)
    return room_flag_names(manifest) if manifest else story_names_near(Path(room_toml).resolve().parent)


def hub_settable(room_toml) -> frozenset:
    """:attr:`Home.sets` for such a room, when it is checked by itself."""
    manifest = hub_of(room_toml)
    home = home_of(manifest) if manifest else home_near(Path(room_toml).resolve().parent)
    return home.sets if home else frozenset()


def place_of(room_toml, field_id) -> "_home.Place | None":
    """What the room in this file is to the stories around it (:class:`ff9mapkit.home.Place`), for a build of that room
    by itself. The hub's own room, and a room of no campaign, only have the ``journeys.toml`` near them. None = no story
    anywhere here."""
    if mine := _campaign_of(room_toml):
        plan, folder = mine
        return places_of(plan, folder, joined_beside(folder, {m.new_id for m in plan.members}))(field_id)
    near = home_near(Path(room_toml).resolve().parent, field_id)
    return near.place(None, field_id) if near else None


def places_of(plan: "_campaign.CampaignPlan", folder, joined: "Joined | None", *, adopt: bool = False):
    """``room id -> its Place`` (:class:`ff9mapkit.home.Place`, or None) for the rooms of one campaign: from the file that
    lists it (``joined``), else from its own card and the file near it, which files are read once here."""
    if joined:
        return lambda room_id: joined.place(room_id, adopt=adopt)
    near = home_near(Path(folder).resolve())
    return lambda room_id: alone_place(plan, folder, room_id, near)


def home_near(folder, hub_id=None) -> "Home | None":
    """The :class:`Home` of the ``journeys.toml`` near a room that is in no journey of it: the file whose hub the room
    is, else the nearest one. A moogle in such a room may offer those journeys."""
    near = sorted(_manifests_near(Path(folder)), key=lambda m: hub_id is None or m.hub.get("id") != hub_id)
    return home_of(near[0]) if near else None


class Kept(NamedTuple):
    """Story flags in which the hub remembers something (:meth:`Home.keeps`)."""
    lo: int
    hi: int
    what: str                            # ... and what that is
    story: str = ""                      # the id of the story whose record it is, in a file whose rows say their numbers

    def lies(self, of="") -> str:
        """Where a number is that lies there, for a message. ``of`` = whose hub it is."""
        return f"in the {self.lo}-{self.hi} where the hub{of} keeps {self.what}"


class Home:
    """The stories of a ``journeys.toml`` -- its rows without an ``entry`` -- as their rooms and the hub's menu compile
    them (:mod:`ff9mapkit.home`), and what one room is to them (:meth:`place`)."""

    def __init__(self, manifest: JourneyManifest, plans: dict):
        self.plans = plans                           # folder -> (CampaignPlan, its folder)
        self._manifest = manifest
        self.where = manifest.path.name
        self.floor = _ceiling(manifest.rows)         # the first story flag of the records: where the windows end
        self.rows = [j for j in manifest.journeys if j.card is not None and all(f in plans for f in j.campaigns)]
        self.absent = tuple(j.id for j in manifest.journeys if not all(f in plans for f in j.campaigns))
        hub = manifest.hub.get("id")
        self.hub = hub if isinstance(hub, int) and not isinstance(hub, bool) else None
        self.own_things = manifest.hub.get("own_things") is True
        self.words = {**_home.WORDS, **(_home.OWN_WORDS if self.own_things else {}),
                      **{k: str(v) for k, v in _words_of(manifest).items() if k in _home.WORDS}}

    @cached_property
    def windows(self) -> dict:
        """``{folder: (first story flag, last, how many a room)}`` of the campaigns that get theirs from this file, for
        their own rows say none (:func:`_flag_windows`)."""
        return _flag_windows(self._manifest.rows, self.plans)

    @cached_property
    def spans(self) -> dict:
        """``{folder: [(first story flag, last)]}``: what the rooms of every campaign have, of those too that only a row
        has that was taken out."""
        return {f: plan.at(self.windows.get(f, (None,))[0]).flag_spans
                for f, (plan, _dir) in _with_held(self._manifest.rows, self.plans).items()}

    def whose(self, lo: int, hi=None) -> "tuple[str, int, int] | None":
        """``(folder, first, last)`` of a campaign whose rooms have one of the story flags ``lo``..``hi``."""
        hi = lo if hi is None else hi
        return next(((f, a, b) for f, spans in self.spans.items() for a, b in spans if a <= hi and lo <= b), None)

    @cached_property
    def kept(self) -> list:
        """Every :class:`Kept`: the record of each story, also of one that was taken out, and home's. In a file whose rows say
        no numbers they are one, from :attr:`floor` on: the next story gets the place below them there."""
        stories = [j for j in self._manifest.rows if j.card is not None]
        if not stories:
            return []
        if not self._manifest.numbered:
            return [Kept(self.floor, KIT_STANDING_FLOOR - 1, "the player's place in each story")]
        records = [(j, _home.Record(min(j.number, _home.MAX_STORIES)).flags) for j in stories]
        return [*(Kept(r[0], r[-1], f"the player's place in the story {j.id!r}{', which was taken out' * (j.held is not None)}", j.id)
                  for j, r in records),
                Kept(_home.HOME.flags[0], KIT_STANDING_FLOOR - 1, "what the player set out with")]

    def keeps(self, lo: int, hi=None) -> "Kept | None":
        """What the hub remembers in one of the story flags ``lo``..``hi``."""
        hi = lo if hi is None else hi
        return next((k for k in self.kept if k.lo <= hi and lo <= k.hi), None)

    @cached_property
    def in_use(self) -> set:
        """Every story flag that a room of the file has or sets, or that a name in it stands for: no record can go there."""
        return {*self.flag_names.values(), *self.hub_flags, *(i for uses in self.flag_uses.values() for i in uses),
                *(i for spans in self.spans.values() for lo, hi in spans for i in range(lo, hi + 1))}

    @cached_property
    def free_saves(self) -> list:
        """The numbers for one more story, in a file whose rows say them. No row has them, also none that was taken out: a save may
        still hold its record. And nothing lies where the record would go, which for campaigns that get their flags from the
        file means above all of those (:func:`_flag_windows`)."""
        has, end = {j.number for j in self._manifest.rows if j.card is not None}, _flags_end(self)
        return [n for n in _home.free_numbers(self.in_use) if n not in has and _home.Record(n).flags[0] >= end]

    def wherever_free(self, folder: str) -> str:
        """For a message about a campaign that gets its story flags from the file and finds too few: in a file whose rows say
        their numbers there may be room between the hub's records, which only a campaign can have that says its own."""
        return (f" `ff9mapkit write-numbers {folder}/campaign.toml --new-flags` gives {folder} any that are free."
                if self._manifest.numbered else "")

    @cached_property
    def hub_flags(self) -> dict:
        """``{flag: [which of its tables]}``: the numbers that the hub's own room sets
        (:func:`ff9mapkit.campaign.written_flags`). Where that is one of a campaign's, they are among :attr:`flag_uses` too."""
        room = self._manifest.hub_room
        try:
            raw = _campaign.load_room(room) if room else {}
            _resolve_project_flags(raw, room_flag_names(self._manifest))
        except _campaign._ROOM_ERRORS:                   # its own check says so
            return {}
        return _campaign.written_flags(raw)

    @cached_property
    def sets(self) -> frozenset:
        """Every story flag that somebody in the project sets: a room of the campaigns, of those beside them too that no row
        lists, the hub's, a single room, and the start of a journey. What waits for another one waits for ever."""
        out = {*self.hub_flags, *story_flag_names(self._manifest).values()}
        listed = {Path(cdir).resolve() for _plan, cdir in self.plans.values()}
        beside = [(plan, plan.root) for _f, plan in _campaign.sibling_campaigns(self._manifest.root / "_")
                  if plan.root.resolve() not in listed]
        for plan, cdir in [*self.plans.values(), *beside]:
            try:
                out |= _campaign.flags_set(plan, cdir, {**room_flag_names(self._manifest),
                                                        **_collect_flag_defs({"flag": plan.flags})})
            except ValueError:                           # a malformed [[flag]] table: its own check says so
                continue
        for _path, raw in _single_rooms(self._manifest.root):
            out |= _campaign._member_flags_from_toml(raw)[0]
        for j in self._manifest.journeys:
            if j.id not in self.absent:
                out |= {r["flag"] for r in starting_state(j, self.plans, self.flag_names)[0].flags if r["value"]}
        return frozenset(out)

    @cached_property
    def flag_names(self) -> dict:
        """``{name: index}`` of the file's own ``[[flag]]`` table: shared by all of its rooms on purpose."""
        return manifest_flag_names(self._manifest)

    @cached_property
    def flag_uses(self) -> dict:
        """``{folder: {story flag: [(automatic, who)]}}`` of every campaign (:func:`ff9mapkit.campaign.flag_uses`). One
        with a malformed ``[[flag]]`` table is left out: its own check says so."""
        out = {}
        for folder, (plan, cdir) in self.plans.items():
            try:
                out[folder] = _campaign.flag_uses(plan.at(self.windows.get(folder, (None,))[0]), cdir,
                                                  names=room_flag_names(self._manifest))
            except ValueError:
                continue
        return out

    @cached_property
    def stories(self) -> tuple:
        """Every :class:`ff9mapkit.home.Story`, as the hub lists them."""
        stories = [_story(j, self.plans, self.flag_names) for j in self.rows]
        if self.own_things:
            stories = [replace(s, things=_things_of(j, self.plans, s)) for j, s in zip(self.rows, stories)]
        return tuple(stories)

    @cached_property
    def inside(self) -> tuple:
        """The field ids of the hub's own rooms and of the stories', as ranges (:attr:`ff9mapkit.home.Place.inside`)."""
        town = self.plans.get(self._manifest.hub_campaign)
        own = [m.new_id for m in town[0].members] if town else []
        return _home.id_ranges([*own, *([] if self.hub is None else [self.hub]),
                                *(i for s in self.stories for lo, hi in s.rooms for i in range(lo, hi + 1))])

    def story_of(self, j: Journey) -> _home.Story:
        """The one of row ``j``."""
        return next(s for row, s in zip(self.rows, self.stories) if row is j)

    @cached_property
    def others(self) -> tuple:
        """The rows that are no stories, as a menu writes them: ``(id, the [[choice]] option)``. Such a pick sets the whole
        start itself. One that doesn't resolve is left out: the check of the file says why."""
        out = []
        for j in self._manifest.journeys:
            if j.card is not None or j.id in self.absent:
                continue
            try:
                entry = j.entry.field if j.is_bare else _member_id(self.plans[j.entry.campaign][0], j.entry.field, what=j.id)
            except (KeyError, JourneyError):
                continue
            row = {"text": j.name, "warp": entry, **_start.option(starting_state(j, self.plans, self.flag_names)[0])}
            out.append((j.id, row if j.entrance is None else {**row, "entrance": j.entrance}))
        return tuple(out)

    def ways_home(self, j: Journey) -> "tuple[list, list]":
        """``(the rooms of story j that lead back to the hub, those of them that also finish it)``."""
        back, end = [], []
        place = _home.Place(self.hub, story=self.story_of(j), savepoints=self._savepoints)
        for f in j.campaigns:
            for _i, m, raw in _campaign._member_tomls(*self.plans[f]):
                words = _hometoml.words_home(raw, place)
                if words or any(w.dest == self.hub for w in _ways(raw)):
                    back.append(m.name)
                if _hometoml.END in words:
                    end.append(m.name)
        return back, end

    def can_save_home(self, j: Journey) -> bool:
        """Whether a save point could lead home in story ``j``: not in a room that is copied whole, which has none of
        yours."""
        return self._savepoints and any("verbatim_eb" not in raw for f in j.campaigns
                                        for _i, _m, raw in _campaign._member_tomls(*self.plans[f]))

    @property
    def _savepoints(self) -> bool:
        """Whether the save points of the stories lead home (``[hub] savepoints``)."""
        return self._manifest.hub.get("savepoints", True) is not False

    def place(self, folder: "str | None", room_id: int, *, adopt: bool = False) -> "_home.Place | None":
        """What room ``room_id`` of campaign ``folder`` is to the stories (:class:`ff9mapkit.home.Place`). ``folder``
        None = the hub's own room, or one of a campaign that the file doesn't list."""
        wrong = next((f"{self._manifest.path.name}: {w}" for w in (self._manifest.hub_wrong, *self._manifest.wrong_saves) if w), "")
        j = next((j for j in self.rows if folder in j.campaigns), None)
        if j is None:
            plain = next((j.id for j in self._manifest.journeys if j.card is None and folder in j.campaigns), "")
            return _home.Place(self.hub, self.stories, texts=self.words, others=self.others, absent=self.absent, wrong=wrong,
                               plain=plain, menu=tuple(j.id for j in self._manifest.journeys),
                               removed=tuple(j.id for j in self._manifest.removed),
                               at_home=folder is not None and folder == self._manifest.hub_campaign,
                               own_things=self.own_things, inside=self.inside if self.own_things else ())
        if wrong:                                        # else the story would be built as if it had no hub, or into the
            raise JourneyError(wrong)                    # place of another one
        story = self.story_of(j)
        first = room_id == story.entry
        if self.hub is None:
            return _home.Place(None, self.stories, story, first=first, alone=story.card if first else None)
        if first:
            story = replace(story, clears=self._clears(j, story))
        return _home.Place(self.hub, self.stories, story, first=first, adopt=adopt and first, texts=self.words,
                           savepoints=self._savepoints)

    def _clears(self, j: Journey, story: _home.Story) -> _home.Clears:
        """What a run of story ``j`` leaves in the save: its campaigns' own flags, the numbers and saved tables that
        their rooms name themselves, and for a slice of the real game that starts afresh the game's flags too. Rooms of
        your own leave none there. A flag that the file names for all of its campaigns belongs to none of them, and stays.
        So does one among the campaigns' own that only the rooms of another story name."""
        others = [f for f in self.plans if f not in j.campaigns]
        spans = [pair for f in j.campaigns for pair in self.spans[f]]
        within = {b for lo, hi in spans for b in range(lo, hi + 1)}

        def named(folders) -> set:
            return {i for f in folders for i, who in self.flag_uses.get(f, {}).items()
                    if is_safe_custom(i) and any(not auto for auto, _who in who)}
        for_all, own = set(self.flag_names.values()), named(j.campaigns)
        used = own.union(*(self.flag_uses.get(f, {}) for f in j.campaigns))
        keep = within & (for_all | named(others) - used)

        def tables(folders) -> set:
            return {tid for f in folders for _room, _name, tid, _v in _campaign.member_persistent_tables(*self.plans[f])}
        mine = tables(j.campaigns)
        if mine:                                     # one that another story keeps too is no more this one's to empty
            mine -= tables(others)
        return _home.Clears(tuple([_home.GAME_FLAGS, *spans] if story.slice and not story.resume else spans),
                            tuple(sorted(own - within - for_all)), tuple(sorted(mine)), tuple(sorted(keep)))


def _words_of(manifest: JourneyManifest) -> dict:
    words = manifest.hub.get("words")
    return words if isinstance(words, dict) else {}


def is_slice(campaigns) -> bool:
    """Whether one of these ``(plan, folder)`` copies rooms of the real game whole, script and all: such a room lives on
    the game's own story flags."""
    return any(plan.verbatim or any("verbatim_eb" in _member_raw(plan, cdir, m) for m in plan.members)
               for plan, cdir in campaigns)


def _is_slice(j: Journey, plans: dict) -> bool:
    return is_slice(plans[f] for f in j.campaigns)


def _story(j: Journey, plans: dict, journey_flags=None) -> _home.Story:
    """Row ``j`` as its rooms and the hub compile it. A wrong value in its card is left out: :func:`lint_manifest`
    names it, and no build goes on past that."""
    plan = plans[j.entry.campaign][0]
    card, _bad = _start.resolve_card(j.card, flag_names=_start_flag_names(j, plans, journey_flags),
                                     custom=lambda: _custom_characters(j, plans))
    copied = _is_slice(j, plans)
    return _home.Story(
        number=j.number, id=j.id, name=j.name, blurb=j.card.blurb, card=card, start_over=j.card.start_over,
        entry=next((m.new_id for m in plan.members if m.name == j.entry.field), 0), entrance=j.entrance,
        resume=j.card.resume if j.card.resume is not None else not copied, slice=copied,
        rooms=_home.id_ranges(m.new_id for f in j.campaigns for m in plans[f][0].members))


def _things_of(j: Journey, plans: dict, story: _home.Story) -> "_things.Things":
    """What the hub needs to know about the levels, gear, items and gil of a story that has its own. Its bag and its gear are
    those of a New Game into it, with what its row or its first room says about that (``[journey.seed]`` ``inventory`` and
    ``equipment``, ``[start_inventory]``, ``[[equipment]]``). A value that nothing can read is left out: the check names it."""
    from .content import equipment as _equipment, inventory as _inventory
    room = next((raw for _i, m, raw in _campaign._member_tomls(*plans[j.entry.campaign]) if m.name == j.entry.field), {})
    blocks = {**{k: room[k] for k in ("start_inventory", "equipment") if room.get(k)}, **seed_to_field_blocks(j.seed)}
    bag, gear = None, {}
    try:
        if "start_inventory" in blocks:
            bag = {i: n for i, n in _inventory.inventory_rows(blocks["start_inventory"]["items"]) if i < _things.ITEMS}
        for who, pieces in _equipment.equipment_rows(blocks.get("equipment", ())):
            name = _equipment.SET_NAME[who].lower()          # (the second Marcus, Beatrix and Blank are nobody in a party)
            gear.update({p: tuple(_things.NOTHING if i < 0 else i for i in pieces) for p in _people_in(name)})
    except (ValueError, TypeError, KeyError, AttributeError):
        pass
    return _things.Things(_things.shelf_of(j.id), _things.cast_bits(cast_of(j, plans, story)), bag, gear)


def cast_of(j: Journey, plans: dict, story: _home.Story) -> set:
    """Who starts anew when story ``j`` begins, where every story has its own levels and gear: its party, and everybody whom
    one of its rooms names, for that is who may join later. In a copy of the real game that is everybody."""
    if story.slice:
        return set(range(_things.PEOPLE))
    return {*story.card.party, *(who for f in j.campaigns for _i, _m, raw in _campaign._member_tomls(*plans[f])
                                 for who in _named_in(raw))}


def _named_in(row) -> set:
    """Everybody whom something in a room's tables takes into the party, or gives a level, gear or an ability."""
    if isinstance(row, list):
        return set().union(*map(_named_in, row))
    if not isinstance(row, dict):
        return set()
    given = [who for key in ("levels", "equip", "learn") if isinstance(row.get(key), dict) for who in row[key]]
    return _joining(row) | set(_people_in(given)) | set().union(*map(_named_in, row.values()))


def _joining(row: dict) -> set:
    """Whom one table of a room takes into the party."""
    party = row.get("party")
    return {*_people_in(row.get("party_add")), *_people_in(party.get("add") if isinstance(party, dict) else None)}


def alone_place(plan: "_campaign.CampaignPlan", manifest_dir, room_id, near: "Home | None" = None) -> "_home.Place | None":
    """The :class:`ff9mapkit.home.Place` of a room whose campaign no ``journeys.toml`` lists: its story starts as its
    ``[journey]`` table says, and that is all. ``near`` = :func:`home_near`: the journeys that the room may offer."""
    place = near.place(None, room_id) if near else None
    if plan.journey is None:
        return place
    story = _story(*_alone(plan, manifest_dir))
    return replace(place or _home.Place(None), alone=story.card if room_id == story.entry else None)


def _alone(plan: "_campaign.CampaignPlan", manifest_dir) -> "tuple[Journey, dict]":
    """The story of a campaign's own card, as if it had a row, and its campaigns."""
    return (Journey(id=plan.name, name=plan.name, campaigns=[""], entry=JourneyRef("", plan.entry_name), seed=JourneySeed(),
                    links=[], entrance=plan.entry_entrance,
                    card=_start.read_card(plan.journey, "[journey] in campaign.toml", JourneyError)),
            {"": (plan, Path(manifest_dir))})


def card_problems(plan: "_campaign.CampaignPlan", manifest_dir, joined: "Joined | None" = None) -> "tuple[list, list]":
    """``(errors, warnings)`` about the ``[journey]`` card of a campaign that is checked by itself. ``joined`` = what a
    ``journeys.toml`` adds: the names of its flags, and the characters of the story's other campaigns."""
    try:
        j, plans = _alone(plan, manifest_dir)
    except JourneyError as e:
        return [str(e).removeprefix("[journey] ")], []
    more = dict(enumerate(joined.leads_on if joined else []))
    j = replace(j, campaigns=[*j.campaigns, *more], card=replace(j.card, resume=None))      # (what a hub does is its check's)
    wrong, said = _start_problems(j, {**plans, **more}, joined.flag_names if joined else None)
    return wrong, [u.removeprefix("[journey] ") for u in j.card.unread] + said


# The scaffold placeholders a freshly-built / just-reconciled journey leaves for the human to fill: an entry
# (ENTRY_MEMBER) or a link boundary the reconcile couldn't auto-detect (BOUNDARY_MEMBER source / ARRIVAL_MEMBER
# target). They are NOT errors in the data -- they are "fill me" markers, so resolve SKIPS them (the rest of
# the journey still resolves) and lint reports them as actionable "not filled yet", not "bad member name".
UNFILLED_PLACEHOLDERS = frozenset({"ENTRY_MEMBER", "BOUNDARY_MEMBER", "ARRIVAL_MEMBER"})


def _is_unfilled(fieldref) -> bool:
    return isinstance(fieldref, str) and fieldref in UNFILLED_PLACEHOLDERS


def _member_id(plan: "_campaign.CampaignPlan", fieldref, *, what: str) -> int:
    """Resolve a member NAME (preferred) or a raw id against a campaign's members -> the global field id.
    A name must match a member; a raw int passes through (lint flags a raw id that isn't a member)."""
    by_name = {m.name: m for m in plan.members}
    if isinstance(fieldref, str) and fieldref in by_name:
        return by_name[fieldref].new_id
    if _is_unfilled(fieldref):
        raise JourneyError(f"{what}: still the {fieldref!r} placeholder -- fill it with a real member name "
                           f"('Fill entry from forks' couldn't auto-detect it; pick the member by hand)")
    try:
        return int(fieldref)
    except (TypeError, ValueError):
        raise JourneyError(f"{what}: {fieldref!r} is neither a member name nor a field id")


# A journey after the first starts at the next of these steps, not right behind the one before it, so that a story can
# gain rooms without moving the next story's numbers: a save holds them, and a build that moves them is refused
# (:mod:`ff9mapkit.stamp`). The smaller steps are for a file that is running out of flags.
_FLAG_STEPS = (1024, 512, 1)          # 16 rooms of the default size, 8, none


def _ceiling(journeys) -> int:
    """The first story flag that the campaigns of a file can not get from it: the kit's own, or the records of its stories."""
    stories = max((j.number for j in journeys if j.card is not None), default=0)
    return _home.floor(min(stories, _home.MAX_STORIES))


def _next_step(at: int, base: int, step: int) -> int:
    """The first of ``base``, ``base + step``, ``base + 2 * step`` ... that is not below ``at``."""
    return base - (base - at) // step * step


def _unplaced(journey, plans: dict, placed) -> list:
    """The campaigns of one journey that no journey before it has, in its order."""
    return [f for f in dict.fromkeys(journey.campaigns) if f in plans and f not in placed]


def _flag_windows(journeys, plans: dict) -> dict:
    """``{folder: (lo, hi, per_field)}``: the story flags that the rooms of each campaign get, for a whole
    ``journeys.toml``. A campaign has ONE window however many journeys list it. Campaigns whose rows say their rooms' flags
    are not here, and make no difference to the others: a save holds what those got before (:attr:`Home.spans` has both).

    The campaigns of one journey run together, so their windows never overlap: they lie end to end, from
    :data:`FIRST_SAFE_FLAG` for the first journey. Every further journey gets numbers of its own too while there are any
    below the kit's own flags -- a room can lead back to the hub, and then one save holds both stories. A journey that
    no longer fits starts again at the bottom, on numbers another one uses, and :func:`lint_manifest` says so. Only a
    journey that is too big by itself ends past :func:`_ceiling`, which is an error there.

    A campaign of a STORY that names a ``flag_base`` of its own keeps it while nothing else has those numbers: its rooms
    name flags that lie around them, and a build of it alone uses them. In a row with an ``entry`` it does not count, and
    never did: saves of such a journey hold the numbers laid out here.

    ``journeys`` = :attr:`JourneyManifest.rows`. The campaigns of a row that was taken out keep their window like any
    other, or every row below it would get another. One without a room has none: it can't be built, and its first room
    gets flags that its row says."""
    ceiling = _ceiling(journeys)
    plans = {f: p for f, p in _with_held(journeys, plans).items() if len(p[0].rows) and not p[0].numbered}
    together: dict = {}                               # folder -> every campaign that some journey plays beside it
    for j in journeys:
        for folder in j.campaigns:
            together.setdefault(folder, set()).update(j.campaigns)
    windows: dict = {}
    end = FIRST_SAFE_FLAG

    def free(lo, size) -> bool:
        return lo + size <= ceiling and all(hi < lo or lo + size <= first for first, hi, _k in windows.values())

    for j in journeys:
        new = _unplaced(j, plans, windows)
        span = {f: len(plans[f][0].rows) * max(1, plans[f][0].flags_per_field) for f in new}
        for folder in new if j.card is not None else ():
            lo, k = plans[folder][0].flag_base, plans[folder][0].flags_per_field
            if lo > FIRST_SAFE_FLAG and free(lo, span[folder]):
                windows[folder] = (lo, lo + span.pop(folder) - 1, k)
        new = [f for f in new if f in span]
        size = sum(span.values())
        at = next((lo for step in _FLAG_STEPS for lo in range(_next_step(end, FIRST_SAFE_FLAG, step), ceiling, step)
                   if free(lo, size)), None)
        for folder in new:
            if at is not None:
                lo, at = at, at + span[folder]
            else:                                     # no numbers left: the first gap beside those it plays with
                lo = FIRST_SAFE_FLAG
                for a, b, _k in sorted(windows[f] for f in together[folder] if f in windows):
                    if lo + span[folder] <= a:
                        break
                    lo = max(lo, b + 1)
            windows[folder] = (lo, lo + span[folder] - 1, plans[folder][0].flags_per_field)
            end = max(end, lo + span[folder])
    return windows


def auto_seam_links(campaigns, plain, *, exclude_members=frozenset()) -> list:
    """EVERY cross-campaign warp the forked ``.eb`` seams imply, as resolved link dicts -- so a journey needs NO
    ``[[journey.link]]`` rows: the deploy retargets each so a forked region's warps stay in-fork (leak-proof),
    derived from the real game connectivity, not the listed order. ``plain`` = ``{folder: CampaignPlan}``;
    ``exclude_members`` = ``(campaign, member)`` pairs an explicit ``[[journey.link]]`` already controls (an
    author override takes the whole member). A FIELD seam self-describes (its ``to_real`` -> the sibling that
    forks it; order-INDEPENDENT); a world-map exit, which names no destination, falls back to the listed order
    (its campaign -> the NEXT campaign's entry). PURE."""
    conn = campaign_connectivity(campaigns, plain)
    by_real = {c: {m.real_id: m for m in plain[c].members if m.real_id} for c in campaigns if c in plain}
    new_id = {c: {m.name: m.new_id for m in plain[c].members} for c in campaigns if c in plain}
    out, warp_seen = [], set()
    for a in campaigns:                              # (1) FIELD seams -> ONE link per distinct Field(to_real)
        rec = conn.get(a)                            #     warp (else a member warping to N fields would leave
        if not rec:                                  #     N-1 of them UN-retargeted -> leaks)
            continue
        for b, seams in rec["to"].items():
            for frm, to_real, _k in seams:
                sid = new_id[a].get(frm)             # guard: an orphaned seam's `frm` may be a stringified real id
                if sid is None or (a, frm) in exclude_members or (a, frm, to_real) in warp_seen:
                    continue                          # (not a member) -> skip, don't KeyError the whole deploy/lint
                arr = by_real[b].get(to_real)
                if arr is None:
                    continue                          # one Field(to_real) -> ONE place (shared donor: first b wins)
                warp_seen.add((a, frm, to_real))
                out.append({"src_campaign": a, "src_field": frm, "src_id": sid,
                            "dst_campaign": b, "dst_field": arr.name, "dst_id": arr.new_id, "dst_entrance": 0})
    wired = {(d["src_campaign"], d["dst_campaign"]) for d in out}
    for a, b in zip(campaigns, campaigns[1:]):        # (2) world-map exits -> fall back to the listed order
        rec = conn.get(a)
        if rec and rec.get("worldmap") and (a, b) not in wired and a in plain and b in plain:
            wm = rec["worldmap"][0][0]
            sid = new_id[a].get(wm)                   # same guard for a non-member world-map seam source
            if sid is None or (a, wm) in exclude_members:
                continue
            out.append({"src_campaign": a, "src_field": wm, "src_id": sid,
                        "dst_campaign": b, "dst_field": plain[b].entry_name,
                        "dst_id": new_id[b][plain[b].entry_name], "dst_entrance": 0})
    return out


def _entry_campaign_plan(journey: "Journey", plans: dict) -> "_campaign.CampaignPlan":
    """The loaded :class:`~ff9mapkit.campaign.CampaignPlan` for a multi-campaign journey's ``entry.campaign``,
    or a clean :class:`JourneyError` (not a raw KeyError) if it's not one of this journey's own ``campaigns``
    (e.g. a typo'd folder name) or its plan didn't load. The ONE place every ``plans[journey.entry.campaign]``
    lookup routes through, so a typo reports as a lint/JourneyError everywhere instead of crashing whichever
    caller reaches it first (:func:`resolve_journey`, :func:`_lint_journey`, :func:`render_journey_plan`)."""
    folder = journey.entry.campaign
    if folder not in journey.campaigns or folder not in plans:
        raise JourneyError(f"story {journey.id!r}: entry campaign {folder!r} is not in this story's "
                           f"campaigns {journey.campaigns}")
    return plans[folder][0]


def _member_raw(plan: "_campaign.CampaignPlan", cdir, member) -> dict:
    """A member room's own file, parsed; ``{}`` when it is missing or unreadable (the campaign's lint says so)."""
    path = Path(cdir) / member.toml_rel
    if not (_campaign._rel_is_clean(member.toml_rel) or _campaign._within(cdir, path)):
        return {}
    try:
        return _load_toml(path)
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def _start_flag_names(j: Journey, plans: dict, journey_flags=None) -> dict:
    """``{name: index}`` a starting state's flag NAMES are looked up in, as the entry room's own file would look them
    up: its own ``[[flag]]`` rows win, then its campaign's, then the journey-wide ones. A journey through no campaign
    has only the last."""
    names = dict(journey_flags or {})
    plan = plans.get(j.entry.campaign, (None,))[0] if not j.is_bare else None
    if plan is not None:
        for table in ({"flag": plan.flags}, _first_room(j, plans)[1]):
            try:
                names.update(_collect_flag_defs(table))
            except ValueError:                       # a bad table: its own lint says what is wrong with it
                pass
    return names


def custom_characters(campaigns) -> dict:
    """``{lowercased name: id}`` of every ``[[playable]]`` character that the rooms of these ``(plan, folder)`` define."""
    from .content import playable as _playable
    out: dict = {}
    for plan, cdir in campaigns:
        for m in plan.members:
            rows = _member_raw(plan, cdir, m).get("playable")
            if rows:
                try:
                    found = _playable.registry(_playable.parse_all(rows))
                except ValueError:                   # a bad table: the room's own build says what is wrong with it
                    continue
                for name, cid in found.items():
                    out.setdefault(name, cid)
    return out


def _custom_characters(j: Journey, plans: dict) -> dict:
    """:func:`custom_characters` of the campaigns ``j`` leads through."""
    return custom_characters(plans[f] for f in j.campaigns if f in plans)


def starting_state(j: Journey, plans: dict, journey_flags=None) -> "tuple[_start.Start, list]":
    """The state picking ``j`` stamps before its warp, RESOLVED (flags as indices, custom characters as ids), and a
    sentence for every value in it that is wrong. THE one answer to "what does this journey start with": the hub, the
    lint, the deploy plan and the app all ask here. ``journey_flags`` = :func:`manifest_flag_names`. A story's comes from
    its card, whose ``party`` is everybody: ``party_remove`` is empty here, and nobody else walks along."""
    names = _start_flag_names(j, plans, journey_flags)
    if j.card is not None:
        return _start.resolve(j.card.start, called=_start.CARD, flag_names=names,
                              custom=lambda: _custom_characters(j, plans))
    row, bad = _start.resolve(j.row_start, called=_start.ROW, flag_names=names,
                              custom=lambda: _custom_characters(j, plans))
    seed, bad_seed = _start.resolve(j.seed.start, called=_start.SEED, flag_names=names,
                                    custom=lambda: _custom_characters(j, plans))
    return _start.join(row, seed), bad + bad_seed


def starts_with(j: Journey, plans: dict, journey_flags=None) -> str:
    """The same in words, for a list of journeys: ``story 2600, 2 flags, party +Vivi``. ``""`` = nothing is set."""
    if j.card is not None:
        return _start.describe_card(j.card)
    return _start.describe(starting_state(j, plans, journey_flags)[0])


def _first_room(j: Journey, plans: dict) -> "tuple[object | None, dict]":
    """``(member, its own file parsed)`` of the room a journey starts in; ``(None, {})`` when it is not one of a
    campaign's (a bare row), or does not resolve."""
    plan, cdir = plans.get(j.entry.campaign, (None, None)) if not j.is_bare else (None, None)
    room = next((m for m in plan.members if j.entry.field in (m.name, m.new_id)), None) if plan is not None else None
    return room, (_member_raw(plan, cdir, room) if room is not None else {})


def first_room_start(j: Journey, plans: dict, journey_flags=None) -> "tuple[object | None, _start.Start, str]":
    """``(the room a journey starts in, *room_start(that room))``: what it sets by itself, after the journey's own."""
    room, raw = _first_room(j, plans)
    return room, *room_start(raw, _start_flag_names(j, plans, journey_flags), lambda: _custom_characters(j, plans))


def first_party(j: Journey, plans: dict, journey_flags=None) -> list:
    """Who walks along once the first room has loaded, by name: what the pick makes of the party, then what that room's
    own ``[party]`` makes of it."""
    return _start.party_after(starting_state(j, plans, journey_flags)[0], first_room_start(j, plans, journey_flags)[1],
                              custom=_custom_characters(j, plans))


def room_start(raw: dict, names=None, custom=None) -> "tuple[_start.Start, str]":
    """What a room's own ``[startup]`` / ``[party]`` writes when it loads, in the shape of a journey's starting state
    (RESOLVED; a wrong value is left out here, the room's own build names it), and when: ``"every time"``, or ``"the
    first time"`` where all of it is a ``[startup]`` with a ``once``."""
    su, party = (t if isinstance(t, dict) else {} for t in (raw.get("startup"), raw.get("party")))
    when = "the first time" if su.get("once") is not None and not party else "every time"
    beat = su.get("scenario")
    try:
        beat = _resolve_scenario(beat) if isinstance(beat, str) else _start.whole(beat, "[startup] scenario")
        own = _start.from_row({"set_scenario": beat, "set_flags": su.get("flags"), "set_words": su.get("words"),
                               "party_add": party.get("add"), "party_remove": party.get("remove")}, "the room")
    except ValueError:
        return _start.Start(), when
    return _start.resolve(own, flag_names=names, custom=custom)[0], when


def resolve_journey(journey: Journey, plans: dict, manifest: JourneyManifest) -> ResolvedJourney:
    """Resolve a journey into the global namespace using the pre-loaded campaign plans (see
    :func:`load_campaign_plans`): the entry field id, per-campaign member id lists, assigned flag windows, and
    the cross-campaign links. ``manifest`` = the file it is in: where this one's windows start depends on the rows
    above it. Links are the explicit ``[[journey.link]]`` OVERRIDES + every other cross-campaign
    warp AUTO-DERIVED from the real ``.eb`` seams (:func:`auto_seam_links`) -- so a journey deploys leak-proof
    with no link rows. PURE over the manifest + plans (no game install). Raises :class:`JourneyError` (not a
    raw KeyError) if ``journey.entry.campaign`` isn't one of ``journey.campaigns`` -- callers that haven't
    already lint-checked the manifest (e.g. :func:`render_journey_plan`) should expect this."""
    if journey.is_bare:
        return ResolvedJourney(journey=journey, entry_id=int(journey.entry.field),
                               campaign_ids={}, flag_windows={}, links=[])

    entry_plan = _entry_campaign_plan(journey, plans)
    entry_id = _member_id(entry_plan, journey.entry.field, what=f"story {journey.id!r} entry")
    campaign_ids = {f: [m.new_id for m in plans[f][0].members] for f in journey.campaigns}
    flags = _flag_windows(manifest.rows, plans)

    links, override_members = [], set()
    for lk in journey.links:                          # explicit links are OVERRIDES (the author takes the member)
        if _is_unfilled(lk.src_field) or _is_unfilled(lk.dst.field):
            continue                                  # an un-filled FILL/BOUNDARY scaffold row -> skip (lint flags)
        src_plan, _ = plans[lk.src_campaign]
        dst_plan, _ = plans[lk.dst.campaign]
        override_members.add((lk.src_campaign, lk.src_field))
        links.append({
            "src_campaign": lk.src_campaign, "src_field": lk.src_field,
            "src_id": _member_id(src_plan, lk.src_field, what=f"story {journey.id!r} link from"),
            "dst_campaign": lk.dst.campaign, "dst_field": lk.dst.field,
            "dst_id": _member_id(dst_plan, lk.dst.field, what=f"story {journey.id!r} link to"),
            "dst_entrance": lk.dst_entrance})
    plain = {f: plans[f][0] for f in journey.campaigns if f in plans}
    links.extend(auto_seam_links(journey.campaigns, plain, exclude_members=override_members))
    return ResolvedJourney(journey=journey, entry_id=entry_id, campaign_ids=campaign_ids,
                           flag_windows={f: flags[f] for f in journey.campaigns if f in flags}, links=links)


# ---------------------------------------------------------------- lint (the namespace guarantee)
def _member_seams(plan: "_campaign.CampaignPlan", name: str) -> list:
    """The ``[[seam]]`` rows of member ``name``: its out-of-chain exits (scripted/overworld/menu/portal), which are what
    a link can redirect into another campaign."""
    return [s for s in plan.seams if s.get("frm") == name]


def _dead_link(lk: JourneyLink, plans: dict) -> str:
    """Why the deploy can do nothing with a ``[[journey.link]]`` row, or "". It redirects an exit the room has
    (:func:`_seam_remap`) and never adds one. "" too for a row that does not resolve: the lint reports that by itself."""
    (src, src_dir), (dst, _dir) = plans.get(lk.src_campaign, (None, None)), plans.get(lk.dst.campaign, (None, None))
    to = next((m for m in dst.members if lk.dst.field in (m.name, m.new_id)), None) if dst else None
    if to is None or src is None or all(m.name != lk.src_field for m in src.members):
        return ""
    got = _seam_remap(src, lk.src_field, to.new_id, dst_reals=frozenset({to.real_id} if to.real_id else ()), src_dir=src_dir)
    return got["note"] if got["mode"] == "none" else ""


def _shared_room_names(manifest: JourneyManifest, plans: dict) -> list:
    """One error per pair of campaigns that build rooms under the same name, and one per room built under the hub's.
    Names compare without case: they are file names, and Windows does not tell ``Room1`` from ``ROOM1``."""
    rooms = {}                                    # folder -> {NAME: (the campaign's name for the room, its file)}
    for folder, (plan, cdir) in plans.items():
        rooms[folder] = {_campaign.built_name(cdir, m).upper(): (m.name, m.toml_rel) for m in plan.members}
    errors = []

    def _cure(folder, name) -> str:
        member, rel = rooms[folder][name]
        tag = _campaign.room_tag(folder)
        return (f"Change `name` under [field] in the room's own file, for example `name = \"{tag}_{name}\"` in "
                f"{folder}/{rel}" + ("" if member.upper() != name else f"; the campaign can go on calling it {member}"))

    folders = list(rooms)
    for i, a in enumerate(folders):
        for b in folders[i + 1:]:
            both = [n for n in rooms[a] if n in rooms[b]]
            if both:
                shown = ", ".join(both[:6]) + (f" and {len(both) - 6} more" if len(both) > 6 else "")
                errors.append(f"campaigns {a!r} and {b!r} each have a room built as {shown} -- the game finds a room's "
                              f"script and background by name, so one campaign's room would run the other's script. "
                              f"{_cure(b, both[0])}.")
    if manifest.hub.get("name") and not manifest.hub_campaign:
        token = _hub.name_token(manifest.hub["name"])
        for folder in folders:
            if token.upper() in rooms[folder]:
                errors.append(f"the hub and a room of campaign {folder!r} are both built as {token} -- the game finds "
                              f"a room's script by name, so one would run the other's. Rename the hub ([hub] name), "
                              f"or the room: {_cure(folder, token.upper())}.")
    return errors


def _fields_made_here(root) -> set:
    """The field ids that the files beside a ``journeys.toml`` make: the rooms of every campaign there, listed or not,
    and the single ``field.toml`` files there or one folder down."""
    ids = {m.new_id for _folder, plan in _campaign.sibling_campaigns(Path(root) / "_") for m in plan.members}
    return ids | {(raw.get("field") or {}).get("id") for _path, raw in _single_rooms(root)}


def _single_rooms(root) -> list:
    """``[(path, its tables)]`` of the ``field.toml`` files beside a ``journeys.toml`` or one folder down."""
    out = []
    for p in (*Path(root).glob("*.field.toml"), *Path(root).glob("*/*.field.toml")):
        try:
            raw = _load_toml(p)
        except (OSError, ValueError):                      # its own check says what is wrong with it
            continue
        if isinstance(raw.get("field", {}), dict):
            out.append((p, raw))
    return out


def shared_folders(manifest: JourneyManifest, plans: dict) -> dict:
    """``{mod folder: [the campaigns of the file that a deploy puts there]}``, where they are more than one."""
    into: dict = {}
    for folder in manifest.campaigns:
        if folder in plans:
            into.setdefault(plans[folder][0].mod_folder, []).append(folder)
    return {mod: folders for mod, folders in into.items() if len(folders) > 1}


def lint_manifest(manifest: JourneyManifest, *, deep: bool = True, rooms: bool = False, game=None,
                  one_folder: bool = True) -> "tuple[list, list]":
    """Validate a whole ``journeys.toml`` offline. Returns ``(errors, warnings)`` -- errors abort assembly,
    warnings are advisory (mirrors :func:`ff9mapkit.campaign.lint_campaign`). Covers:
    campaigns exist + parse + pass campaign-lint; the GLOBAL id-disjointness guarantee (the whole job);
    per-journey flag windows fit; links resolve to real members + boundaries; entry valid; seed range-checked.
    ``deep=False`` skips the per-campaign :func:`lint_campaign` recursion (structure only) for speed; ``rooms`` is
    that check's own: every room is also checked as its build would. ``game``: the install, where the caller knows
    it, because a bare row may start in a field that is already deployed there. ``one_folder``: the caller deploys
    everything into one mod folder, so it doesn't matter which one a campaign names."""
    errors, warnings = [], []

    if not manifest.journeys:
        # an empty SELECTOR hub ([hub] + no rows yet) is a valid in-progress scaffold -> a warning, not a hard
        # error (the build/assemble path still rejects it at validate_hub). Only a hub-less manifest errors.
        (warnings if manifest.hub else errors).append(
            "no [[journey]] rows yet -- add a story (GUI: 'Add story...') before deploying")
    if not manifest.hub:
        warnings.append("no [hub] table -- the stories pass their check, but there is no hub to pick them in. Add one: "
                        '[hub] room = "HOME/home.field.toml", a room of yours with a [journey_menu] in it '
                        "(docs/JOURNEYS.md).")

    # (a) journey id slugs: valid tokens, unique. A row that was taken out has one too: it can be put back
    seen: dict = {}
    for i, j in enumerate(manifest.rows):
        if not j.id or not _SLUG_RE.match(j.id):
            errors.append(f"story #{i}: id {j.id!r} must be a token (A-Z, 0-9, _) -- the hub-choice key")
        elif j.id in seen:
            errors.append(f"story id {j.id!r} is duplicated -- ids must be unique"
                          + (f". One of the two was taken out (removed): put that one back in place of the other, or give "
                             f"the other an id of its own" if (j.held is None) != (seen[j.id].held is None) else ""))
        seen.setdefault(j.id, j)
    if stray := [jid for jid in dict.fromkeys(_menu_order(manifest.hub)) if jid not in seen]:
        warnings.append(f"[hub] order names {', '.join(map(repr, stray))}, which no [[journey]] row is called.")

    # (a2) two menu rows warping to the SAME bare entry field -> almost always a typo (a copy-pasted row).
    entry_seen: dict = {}
    for j in manifest.journeys:
        if j.is_bare and isinstance(j.entry.field, int):
            if j.entry.field in entry_seen:
                warnings.append(f"stories {entry_seen[j.entry.field]!r} and {j.id!r} both warp to field "
                                f"{j.entry.field} -- two menu rows to the same destination (likely a copy-paste)")
            else:
                entry_seen[j.entry.field] = j.id

    # (a3) the stories: each has a place in the save, and a campaign belongs to one of them at most
    in_story: dict = {}
    errors.extend(numbers := manifest.wrong_saves)
    for j in (j for j in manifest.journeys if j.card is not None):
        errors.extend(j.wrong)
        if j.number > _home.MAX_STORIES:             # (a number that the row says itself is one of those)
            errors.append(f"story {j.id!r}: it is row {j.number} of the file, and a hub can keep the player's place in "
                          f"the first {_home.MAX_STORIES} only.")
        for folder in dict.fromkeys(j.campaigns):
            if folder in in_story:
                errors.append(f"campaign {folder!r} is in two stories, {in_story[folder]!r} and {j.id!r}. A save keeps one "
                              f"place in its rooms, so it can only be in one: join the two rows, or give one of them an "
                              f"`entry` (a row with an entry starts anew at every pick).")
            in_story.setdefault(folder, j.id)
    if in_story and not all(isinstance(w, str) for w in _words_of(manifest).values()):
        errors.append("[hub] words: each one is a text in quotes")
    if unknown := [k for k in _words_of(manifest) if k not in _home.WORDS]:
        warnings.append(f"[hub] words: nothing reads {', '.join(map(repr, unknown))}. There are "
                        f"{', '.join(_home.WORDS)}.")
    if not isinstance(manifest.hub.get("savepoints", True), bool):
        errors.append(f"[hub] savepoints must be true or false (got {manifest.hub['savepoints']!r})")
    if not isinstance(manifest.hub.get("own_things", False), bool):
        errors.append(f"[hub] own_things must be true or false (got {manifest.hub['own_things']!r})")

    # (a4) a hub that is a room of yours: nothing below makes sense while that room can't be the hub
    if manifest.hub_wrong:
        errors.append(manifest.hub_wrong)
        return errors, warnings
    if manifest.hub_campaign:
        mine = [j.id for j in manifest.rows if manifest.hub_campaign in j.campaigns]
        if mine:
            errors.append(f"campaign {manifest.hub_campaign!r} is the hub, and in the story {mine[0]!r} too. A room is either "
                          f"home or a part of a story: take it out of one of the two.")
            return errors, warnings
    elif manifest.hub_room is not None and (inside := _campaign_of(manifest.hub_room)):
        plan, folder = inside
        mine, its = f"[hub] room = {manifest.hub['room']!r} is a room of the campaign in {folder}", _seen_from(folder, manifest.root)
        if story := next((j.id for j in manifest.journeys if its in j.campaigns), None):
            errors.append(f"{mine}, which is the story {story!r}. A room is either home or a part of a story: take its [[field]] "
                          f"out of that campaign.toml, or make another room the hub.")
        else:
            errors.append(f"{mine}. If that whole campaign is the hub, name it instead of the room: campaign = \"{its}\". The "
                          f"stories lead back to its first room (its entry_field, {plan.entry_name}). If not, take the room's "
                          f"[[field]] out of that campaign.toml: a hub that is one room is installed on its own.")
        return errors, warnings
    if numbers:
        return errors, warnings                      # nor while two stories have one place in a save (Home.place)

    # (b) load every referenced campaign (folder exists + parses). Bare journeys reference none.
    try:
        plans = load_campaign_plans(manifest)
    except JourneyError as e:
        errors.append(str(e))
        return errors, warnings                  # can't resolve ids without the plans -- stop here

    # (c) per-campaign lint (structure/flags/art) -- prefix each finding with its folder. Hand each campaign what the
    #     file adds to it: the other campaigns' rooms, which a door may lead to, and the journey-GLOBAL flag names a
    #     member may gate on. The deploy's build is handed the same (build_deploy_plan), so lint == build.
    jflags = manifest_flag_names(manifest) if manifest.flags else {}
    home = Home(manifest, plans)
    plain = {folder: plan for folder, (plan, _dir) in plans.items()}
    ways = RoomWays(plain)
    if deep:
        for folder, (plan, cdir) in plans.items():
            try:
                cerr, cwarn = _campaign.lint_campaign(plan, cdir, in_journey=True, rooms=rooms, game=game,
                                                      joined=Joined(manifest, folder, plans=plain, ways=ways, home=home))
            except (_campaign.CampaignError, ValueError) as e:
                errors.append(f"campaign {folder!r}: {e}")
                continue
            errors.extend(f"campaign {folder!r}: {e}" for e in cerr)
            warnings.extend(f"campaign {folder!r}: {w}" for w in cwarn)

    # (c2) a campaign that says how its story starts, in a file whose rows say something else
    for folder, (plan, _dir) in plans.items():
        if plan.journey is not None and (why := card_unread(manifest, folder)):
            warnings.append(f"campaign {folder!r}: its [journey] table has no effect here, because {why}.")

    # (d) THE GLOBAL ID-DISJOINTNESS GUARANTEE: every field the assembler REGISTERS -- a
    #     campaign member or the hub -- must have a globally unique id (one EventDB/SceneData namespace). A bare
    #     entry only REFERENCES an installed field (the hub warps to it), so it must not collide with a
    #     registered field, but two bare journeys MAY warp to the SAME destination (e.g. New Game vs New Game+).
    owner: dict = {}                              # global field id -> a human label of who REGISTERS it
    def _claim(fid: int, label: str):
        if not isinstance(fid, int):
            return
        if fid in owner and owner[fid] != label:
            errors.append(f"field id {fid} is claimed by BOTH {owner[fid]} and {label} -- EventDB/SceneData "
                          f"are global; give them disjoint id bands. Move one campaign in place with "
                          f"`ff9mapkit reid <campaign.toml> --id-base N` (rewrites the manifest, every member "
                          f"and every door, keeping your authored content); re-forking with "
                          f"`import-chain --id-base N --fresh-ids` also works but DISCARDS hand-authored "
                          f"members. Or re-point a bare story.")
        else:
            owner.setdefault(fid, label)
    for folder, (plan, _) in plans.items():
        for m in plan.members:
            _claim(m.new_id, f"campaign {folder!r} member {m.name!r}")
    # the [hub] field id is ALSO registered -- it renders alongside every campaign, so a hub/member collision is
    # the same global-EventDB black screen. Claim it (before the bare-entry check, so a bare-vs-hub clash shows).
    if manifest.hub.get("id") is not None and not manifest.hub_campaign:      # (one of that campaign's rooms has it)
        try:
            _claim(int(manifest.hub["id"]), "the [hub] field")
        except (TypeError, ValueError):
            errors.append(f"[hub] id {manifest.hub.get('id')!r} must be a field id (int)")
    bare_ids: list = []
    for j in manifest.journeys:
        if j.is_bare:
            try:
                fid = int(j.entry.field)
            except (TypeError, ValueError):
                errors.append(f"story {j.id!r}: bare entry {j.entry.field!r} must be a field id (int)")
                continue
            bare_ids.append(fid)
            if fid in owner:                      # a bare entry collides with a REGISTERED field (member / hub)
                errors.append(f"field id {fid} is claimed by BOTH {owner[fid]} and story {j.id!r} (bare entry) "
                              f"-- a campaign member / the hub registers it; re-point this story.")
            # NB: NOT claimed into `owner` -- two bare journeys may legally warp to the same installed field
            # (the duplicate-destination case is the (a2) warning above, not a hard error).

    # (d1) ... and somebody has to put the field of a bare row in the game: nothing in this file does
    if bare_ids:
        from .newgame import folders_with_field
        made = _fields_made_here(manifest.root)
        for j in manifest.journeys:
            fid = j.entry.field
            if (j.is_bare and fid in bare_ids and ID_LO <= fid <= ID_HI and fid not in {*owner, *made, *_pack.ENGINE_IDS}
                    and not (game is not None and folders_with_field(game, fid))):
                warnings.append(f"story {j.id!r} starts in field {fid}, which this project does not make"
                                + (" and your game does not have" if game is not None else "")
                                + ". Deploy that field too, or picking the story opens a black screen.")

    # (d2) ... and the same for the rooms' FILE names. The game looks a room's script and background up by NAME in
    #      every mod folder and the highest one wins, so a name two campaigns share runs one campaign's script in the
    #      other's room -- with nothing on screen or in the log to say so.
    errors.extend(_shared_room_names(manifest, plans))

    # (d2b) ... and for the battles that the campaigns bring, whose numbers stand in the same list as the rooms' ids
    from . import campaignbattles as _battles
    hub = (manifest.hub["id"], "the hub") if isinstance(manifest.hub.get("id"), int) and not manifest.hub_campaign else None
    errors.extend(_battles.shared(plain, hub))

    # (d2c) ... and for the models that the rooms bring
    from . import campaignassets as _assets
    table = _hub_tables(manifest)
    errors.extend(_assets.shared_models({f: _campaign.rooms_for_models(plan, cdir) for f, (plan, cdir) in plans.items()},
                                        {"the hub's room": (table, manifest.hub_room.parent)} if table else None))

    # (d3) ... and for the folder in the game: a deploy replaces a campaign's whole folder, so it refuses two in one
    for mod, folders in shared_folders(manifest, plans).items() if not one_folder else ():
        warnings.append(f"campaigns {', '.join(map(repr, folders))} have the same mod_folder, {mod!r}. With a folder for each "
                        f"campaign a deploy would replace the first of them with the next, so it refuses that. Give each its "
                        f"own mod_folder in its campaign.toml, or put everything into one folder, as a deploy does by itself.")

    # (e) id band range (every registered id + every bare entry in the custom band)
    for fid, label in sorted(list(owner.items()) + [(b, f"a bare entry") for b in bare_ids]):
        if not (ID_LO <= fid <= ID_HI):
            errors.append(f"{label}: field id {fid} out of band -- custom ids are {ID_LO}-{ID_HI} "
                          f"(the live fldMapNo is Int16, so a higher id registers but is unreachable)")
        elif WORLD_ID_LO <= fid <= WORLD_ID_HI:
            errors.append(f"{label}: field id {fid} collides with the engine-RESERVED world-map id band "
                          f"{WORLD_ID_LO}-{WORLD_ID_HI} (EVT_WORLD_WORLD00..12) -- its FieldScene line clobbers the "
                          f"world script in the GLOBAL EventDB, so any field->overworld transition black-screens "
                          f"(the EVT_WORLD_* .eb is sought in the World/ folder under the fork's name). Re-fork this "
                          f"campaign at an id-base whose whole range is clear of {WORLD_ID_LO}-{WORLD_ID_HI}.")
        elif fid == _pack.ENDING_ID:
            errors.append(f"{label}: field id {fid} is {_pack.ENDING_TEXT}; give the room another id")

    # (f) per-journey resolution: entry, flag windows, links, seed
    for j in manifest.journeys:
        _lint_journey(j, plans, errors, warnings, home, ways, journey_flags=jflags)

    # (f1) a story that nobody can leave: the hub keeps its place, and there is no way to get there
    for j in home.rows if home.hub is not None else ():
        if any(plans[f][0].members for f in j.campaigns) and not home.ways_home(j)[0]:
            save = home.can_save_home(j)
            warnings.append(f"story {j.id!r}: none of its rooms leads back to the hub. "
                            + ("A [[savepoint]] has a row for that by itself, and a" if save else "A")
                            + " [[gateway]] can say to = \"hub\". The last scene says then_warp = \"end\", "
                              "which also marks the story as finished.")

    # (f1b) ... and the slices of the real game, which take the flags of a normal game along
    if home.hub is not None and (copies := [j.id for j, s in zip(home.rows, home.stories) if s.slice and not s.resume]):
        one = len(copies) == 1
        warnings.append(f"story{'s' * (not one)} {', '.join(map(repr, copies))} cop{'ies' if one else 'y'} rooms of the "
                        f"original game. Those run on the game's own story flags, and every start clears them. Somebody who "
                        f"comes to this hub out of a normal game would lose their progress in it, so the hub asks them first.")

    # (f2) the New Game files are read ONCE, at New Game, for the whole hub: two journeys that set one differently
    set_by: dict = {}
    for j in manifest.journeys:
        if not j.is_bare:                        # nothing applies them on a bare row (row_notes says so)
            for what, value in _new_game_blocks(j).items():
                set_by.setdefault(what, []).append((j.id, value))
    for what, rows in set_by.items():
        if any(value != rows[0][1] for _jid, value in rows):
            warnings.append(f"stories {', '.join(repr(jid) for jid, _v in rows)} each set {what}, to different "
                            f"things. The game reads it once, at New Game, for every story of the hub, so only one "
                            f"of them counts. Items of one story: an [[on_entry]] with items in each first room.")

    # (f3) ... and the story flags run out before the journeys do: some then share numbers (_flag_windows)
    windows = home.windows
    shared = [(j, k) for j in manifest.journeys for k in manifest.journeys if j is not k
              for f in j.campaigns for g in k.campaigns
              if f != g and f in windows and g in windows
              and windows[f][0] <= windows[g][1] and windows[g][0] <= windows[f][1]]
    twice = {j.id for j, _k in shared}
    if any(j.card is not None or k.card is not None for j, k in shared):
        errors.append(f"the story flags run out: {', '.join(repr(j.id) for j in manifest.journeys if j.id in twice)} would "
                      f"share some of the {home.floor - FIRST_SAFE_FLAG} there are, and one save holds "
                      f"every story of the hub. A smaller flags_per_field in their campaigns needs fewer."
                      + home.wherever_free(next(f for f in reversed(home.windows) if any(f in j.campaigns for j, _k in shared))))
    elif twice:
        warnings.append(f"stories {', '.join(repr(j.id) for j in manifest.journeys if j.id in twice)} share story-flag "
                        f"numbers: the {KIT_STANDING_FLOOR - FIRST_SAFE_FLAG} there are don't stretch to numbers of "
                        f"their own for all. That is fine while a save plays only one of them, so don't let a room lead "
                        f"back to the hub. A smaller flags_per_field in their campaigns needs fewer.")

    # (f4) ... and a campaign whose rows say their rooms' story flags has some that another one of the file has too: the
    #      two were made apart, or one grew. Nothing here may move either, for saves hold both.
    for f, g in combinations(home.spans, 2):
        same = next(((max(a, c), min(b, d)) for a, b in home.spans[f] for c, d in home.spans[g] if a <= d and c <= b), None)
        if same is None or (f in windows and g in windows) or (f not in plans and g not in plans):      # the first: (f3)
            continue
        errors.append(f"campaigns {f!r} and {g!r} have some of the same story flags ({same[0]}-{same[1]}), so what happens in "
                      f"one counts as done in the other. `ff9mapkit write-numbers {g if g in plans else f}/campaign.toml "
                      f"--new-flags` gives one of them others, and a save that was made in it does not fit any more.")

    # (g) JOURNEY-GLOBAL flags (manifest [[flag]], the whole-game shared tier): each a unique name + a unique
    #     index in the safe band AND outside every campaign's window (so it can't collide with any member's auto
    #     once-flag). Propagated to every member by name at build (Joined.flag_names).
    if manifest.flags:
        above, free = _flags_end(home), _free_flag(home)
        example = f", for example {free}." if free is not None else "."
        seen_n, seen_i = set(), set()
        for f in manifest.flags:
            nm = str(f.get("name", "")).strip()
            if not nm:
                errors.append("hub-wide [[flag]]: a flag needs a name")
                continue
            if nm in seen_n:
                errors.append(f"hub-wide flag {nm!r} is declared twice")
            seen_n.add(nm)
            idx = f.get("index")
            if not (isinstance(idx, int) and not isinstance(idx, bool)):
                errors.append(f"hub-wide flag {nm!r} needs an integer index")
                continue
            if not (FIRST_SAFE_FLAG <= idx < SAFE_CUSTOM_END):
                errors.append(f"hub-wide flag {nm!r} index {idx} is outside the safe band "
                              f"[{FIRST_SAFE_FLAG}, {SAFE_CUSTOM_END})")
            elif k := home.keeps(idx):
                errors.append(f"hub-wide flag {nm!r} index {idx} is {k.lies()}. Give it another number{example}")
            elif hit := home.whose(idx):
                folder, lo, hi = hit
                errors.append(f"hub-wide flag {nm!r} index {idx} falls inside a campaign's flag window "
                              f"({folder!r}: {lo}-{hi}) -- "
                              + (f"put hub-wide flags ABOVE every campaign (>= {above})." if folder in home.windows else
                                 f"give it a number that no campaign has{example}"))
            elif idx >= KIT_STANDING_FLOOR:
                warnings.append(f"hub-wide flag {nm!r} index {idx} is one of the numbers that the kit gives out itself "
                                f"({KIT_STANDING_FLOOR}-{SAFE_CUSTOM_END - 1}), so something in a room may have it too. Give it "
                                f"another number{example}")
            if idx in seen_i:
                errors.append(f"hub-wide flag index {idx} is used by two flags")
            seen_i.add(idx)

    # (g2) CROSS-TIER explicit-flag disjointness: every campaign's shared [[flag]] + the journey-global [[flag]]
    #      are ABSOLUTE bits in the one global array, so two declaring the SAME index alias (set one -> the other
    #      reads set). The per-tier lints only check within-tier; this catches campaign-vs-campaign AND
    #      campaign-vs-journey collisions (e.g. a campaign flag and a journey flag both left at the
    #      FIRST_SAFE_FLAG default).
    owner_of: dict = {}
    def _claim_flag(idx, who):
        if not (isinstance(idx, int) and not isinstance(idx, bool)):
            return
        if idx in owner_of and owner_of[idx] != who:
            errors.append(f"shared-flag index {idx} is declared by BOTH {owner_of[idx]} and {who} -- they alias "
                          f"the same global gEventGlobal bit; give each shared flag a distinct index.")
        else:
            owner_of.setdefault(idx, who)
    for folder, (plan, _) in plans.items():
        for f in (getattr(plan, "flags", None) or []):
            _claim_flag(f.get("index"), f"campaign {folder!r} flag {f.get('name')!r}")
    for f in manifest.flags:
        _claim_flag(f.get("index"), f"hub-wide flag {f.get('name')!r}")

    # (g3) CROSS-CAMPAIGN persistent-table agreement: a `persist = true` [[behavior.table]] id is one saved
    #      vector for the WHOLE journey (every campaign plays into one save), so the per-campaign (e4) check
    #      is not enough -- two campaigns that both take the docs' example id with different tables re-seed
    #      each other's copy forever. Within-campaign conflicts are (e4)'s and are not repeated here.
    if deep:
        decls, camp_of = [], {}
        for folder, (plan, cdir) in plans.items():
            for mname, nm, tid, vals in _campaign.member_persistent_tables(plan, cdir):
                who = f"campaign {folder!r} member {mname!r}"
                decls.append((who, nm, tid, vals))
                camp_of[who] = folder
        for tid in sorted({d[2] for d in decls}):
            rows = [d for d in decls if d[2] == tid]
            if len({camp_of[d[0]] for d in rows}) > 1:       # an id SHARED across campaigns
                perr, pwarn = _campaign.persistent_table_conflicts(rows)
                errors.extend(perr)
                warnings.extend(pwarn)

    if home.own_things:
        terr, twarn = _lint_things(manifest, home)
        errors.extend(terr)
        warnings.extend(twarn)

    # (g4) ... and the numbers the ROOMS use: windows keep the automatic flags apart, but a number written in a file (a
    #      chest's `flag`, a [[flag]] table) is the same wherever the journey puts the windows.
    if deep:
        ferr, fwarn = _flag_clashes(manifest, home)
        errors.extend(ferr)
        warnings.extend(fwarn)
        if manifest.hub_room is not None:
            herr, hwarn = _lint_hub_room(manifest, home, rooms=rooms, game=game)
            errors.extend(herr)
            warnings.extend(hwarn)

    return errors, warnings


#: What an [[on_entry]] can give that a story which has its own things begins without.
_GIVES = ("items", "gil", "levels", "equip", "remove_items")


def _lint_things(manifest: JourneyManifest, home: "Home") -> "tuple[list, list]":
    """``(errors, warnings)`` about ``[hub] own_things = true``."""
    errors, warnings, on = [], [], "[hub] own_things"
    if not home.rows and not home.absent:
        warnings.append(f"{on}: no row of this file is a story that the player can come back to, so nothing has its own things.")
    for j in (j for j in manifest.journeys if j.card is None and home.rows):
        warnings.append(f"story {j.id!r} has an `entry`, so it has no levels, gear, items and gil of its own. The player plays "
                        f"it with what they had before the first story.")
    shelves: dict = {}
    for s in home.stories:
        if (other := shelves.setdefault(s.things.shelf, s.id)) != s.id:
            errors.append(f"{on}: by chance the kit would put the things of the stories {other!r} and {s.id!r} into one place. "
                          f"Give one of them another `id`.")
    shared = {**home.flag_names, **{i: i for i in home.flag_names.values()}}
    for j in home.rows:
        for f in j.campaigns:
            for _i, m, raw in _campaign._member_tomls(*home.plans[f]):
                for row in raw.get("on_entry") or []:
                    if isinstance(row, dict) and row.get("flag") in shared and any(k in row for k in _GIVES):
                        warnings.append(f"story {j.id!r}: an [[on_entry]] of {m.name} gives or takes things, and its flag "
                                        f"{row['flag']!r} is one that all stories share. *Start over* leaves that set, but the "
                                        f"story begins with a New Game's things again, and this doesn't happen any more. Give "
                                        f"it a story flag of its own room.")
        if own := sorted(custom_characters(home.plans[f] for f in j.campaigns)):
            warnings.append(f"story {j.id!r}: {', '.join(own)} {'is a character' if len(own) == 1 else 'are characters'} that "
                            f"your mod adds. Their level and gear stay the same in every story.")
    return errors, warnings


#: What a [hub] that is a room of yours can say besides. The other keys are about a hub that is generated.
_HUB_ROOM_KEYS = ("room", "campaign", "id", "name", "order", "words", "savepoints", "own_things")


def _not_offered(manifest: JourneyManifest, home: "Home", raw: dict) -> list:
    """The ids of the journeys that the player can begin nowhere: on no menu of the hub's room (``raw``), nor on one of a
    room that is in no story."""
    left = [j.id for j in manifest.journeys if j.id not in home.absent]

    def without(raw) -> list:
        lists_all = any("journeys" not in m for m in _hometoml.menus(raw))
        there = set() if lists_all else set(map(str, _hometoml.named(raw)))
        return [] if lists_all else [i for i in left if i not in there]
    left = without(raw)
    if left:
        in_story = {(manifest.root / f).resolve() for j in home.rows for f in j.campaigns}
        others = [other for _f, plan in _campaign.sibling_campaigns(manifest.root / "_") if plan.root.resolve() not in in_story
                  for _i, _m, other in _campaign._member_tomls(plan, plan.root)]
        for other in [*others, *(other for path, other in _single_rooms(manifest.root) if path != manifest.hub_room)]:
            left = without(other)
    return left


def _wrong_ways(manifest: JourneyManifest, home: "Home", raw: dict, game) -> list:
    """What is wrong with the ways out of the hub's room (``raw``): those that lead to a room which a deploy of the file does
    not install, and into the original game with a menu row like any other."""
    there = {manifest.hub.get("id"), *_pack.ENGINE_IDS, *(m.new_id for plan, _dir in home.plans.values() for m in plan.members),
             *(j.entry.field for j in manifest.journeys if j.is_bare),
             *(s.get("to_real") for plan, _dir in home.plans.values() for s in plan.seams)}      # its author said so
    from .newgame import NEWGAME_FIELD, folders_with_field
    out, made = [], None
    for what, dest in dict.fromkeys((w.what, w.dest) for w in _ways(raw)):
        if dest in (_home.ORIGINAL_ROOM, NEWGAME_FIELD):
            out.append(f"a {what} leads to field {dest}, where the original game begins, with whatever the stories and an "
                       f"earlier game left in the save. A row with `original_game = true` in the menu starts it as a New "
                       f"Game does, and asks the player first.")
        if dest in there or not ID_LO <= dest <= ID_HI:
            continue
        if game is not None and folders_with_field(game, dest):
            continue
        made = _fields_made_here(manifest.root) if made is None else made
        out.append(f"a {what} leads to field {dest}, " + (
            f"which a deploy of {manifest.path.name} doesn't install: it installs the hub's room and the campaigns of its "
            f"rows. Deploy that field too, or whoever goes there sees a black screen." if dest in made else
            "which nothing in this project makes" + (" and your game doesn't have" if game is not None else "")
            + ". Whoever goes there sees a black screen."))
    return out


def _waits_for_ever(home: "Home", raw: dict) -> list:
    """What in a room of no story waits for a story flag of yours that nothing sets."""
    called = {f.get("index"): f.get("name") for f in reversed(home._manifest.flags) if isinstance(f, dict)}
    out = []
    for i, who in sorted(_campaign.waits_for(raw).items()):
        if FIRST_SAFE_FLAG <= i < KIT_STANDING_FLOOR and i not in home.sets and home.keeps(i) is None:
            flag = f"{called[i]!r} ({i})" if i in called else str(i)
            out.append(f"{' and '.join(who)} {'waits' if len(who) == 1 else 'wait'} for story flag {flag}, and nothing sets "
                       f"it: no room, and no story's start. Set it where the thing happens, for example in a scene with a "
                       f"step {{ set_flag = {fmt([called.get(i, i), 1])} }}.")
    return out


def _lint_hub_room(manifest: JourneyManifest, home: "Home", *, rooms: bool, game=None) -> "tuple[list, list]":
    """``(errors, warnings)`` about the room that is the hub, as its own file has it. ``rooms`` = also run the check that
    its build starts with. ``game`` = the install, where it is known."""
    errors, warnings, what = [], [], f"the hub's room {manifest.hub['room']!r}"
    unread = [k for k in manifest.hub if k not in _HUB_ROOM_KEYS]
    if unread:
        its = "yours" if manifest.hub_campaign else "its own"
        warnings.append(f"[hub] {', '.join(unread)}: nothing reads {'it' if len(unread) == 1 else 'them'}, because the hub "
                        f"is a room of {its}. Its file {manifest.hub['room']!r} says such things.")
    try:
        raw = _campaign.load_room(manifest.hub_room)
        _resolve_project_flags(raw, room_flag_names(manifest))
    except _campaign._ROOM_ERRORS as e:                   # a flag name nothing defines, or a scene.toml that can't be read
        return [f"{what}: {e}"], warnings
    town = home.plans.get(manifest.hub_campaign)
    rooms_of_it = {what: raw} if town is None else {
        f"the hub's room {m.name!r}": tables for _i, m, tables in _campaign._member_tomls(*town)}
    who, offered = what if town is None else "the hub", any(map(_hometoml.offers, rooms_of_it.values()))
    if not offered:                                       # (in a town the menu may stand in the inn)
        warnings.append(f"{who} offers no story, so nobody can begin one there. Add a [journey_menu]"
                        f"{' to one of its rooms' if town else ''}.")
    elif manifest.hub.get("order") and _hometoml.named(raw) and all("journeys" in m for m in _hometoml.menus(raw)):
        warnings.append(f"[hub] order: {what} names its stories one by one, and its menu keeps the order it has there.")
    if offered and (left := _not_offered(manifest, home, raw)):
        warnings.append(f"{who} offers no row for story {', '.join(map(repr, left))}, and no other room does, so nobody can "
                        f"begin {'it' if len(left) == 1 else 'them'}. Add {'it' if len(left) == 1 else 'them'} to the "
                        f"`journeys` of its menu, or as a [[choice]] row with `journey = \"{left[0]}\"`.")
    into = {fid: s.id for s in home.stories for lo, hi in s.rooms for fid in range(lo, hi + 1)}
    for one, tables in rooms_of_it.items():
        warnings += [f"{one}: {w}" for w in _wrong_ways(manifest, home, tables, game)]
        for w in _ways(tables):
            if w.dest in into:
                warnings.append(f"{one}: a {w.what} leads into field {w.dest}, a room of the story {into[w.dest]!r}. Whoever "
                                f"goes in there has not begun the story: nothing is set up, and their place in it is not "
                                f"kept. A [journey_menu] or a [[choice]] row with `journey = \"{into[w.dest]}\"` begins it.")
    if town is not None:                                  # the rest is in the check of every campaign
        return errors, warnings
    warnings += [f"{what}: {w}" for w in _waits_for_ever(home, raw)]
    from . import campaignbattles as _battles
    for n, said in _battles.unmade({manifest.hub["room"]: raw}, _numbers_of(_readable_plans(manifest))).items():
        warnings.append(f"{what} starts battle {n} ({said[0][1]}), but neither the original game nor a campaign of this file "
                        f"has it, and {_battles.BREAKS}. Give it a [[battle]] row in the campaign.toml of one of the "
                        f"stories: the whole game can use it then.")
    from .campaignassets import songs_not_brought
    warnings += songs_not_brought({what: raw}, _songs_of(manifest, _readable_plans(manifest)))
    errors += _outside_flags(home, {i: [f"{what} ({s})" for s in where]
                                    for i, where in _campaign.written_flags(raw).items()})
    if rooms:
        rerr, rwarn = _campaign.room_problems(lambda: hub_project(
            {"path": manifest.hub_room, "home": home.place(None, manifest.hub["id"]),
             "flag_names": room_flag_names(manifest), "sets": home.sets}))
        coming = _campaign.coming(manifest.hub_room)
        errors += [f"{what}: {e}" for e in rerr]
        warnings += [f"{what}: {w}" for w in rwarn if not w.startswith(coming)]
    return errors, warnings


def _outside_flags(home: "Home", uses: dict) -> list:
    """What is wrong with the story flags of rooms that are in no story but share a save with all of them: the hub, a town
    where a moogle offers the journeys. ``uses`` = ``{flag: [who writes it]}``. A number that a campaign of the file has
    too would mean two things at once."""
    taken: dict = {}
    for folder, found in home.flag_uses.items():
        for i, who in found.items():
            taken.setdefault(i, f"{min(who)[1]} (campaign {folder!r})")
    out, free = [], _free_flag(home, uses)
    for i, who in sorted(uses.items()):
        if i in home.flag_names.values() or not is_safe_custom(i):    # shared on purpose; the game's own are said elsewhere
            continue
        kept, hit = home.keeps(i), home.whose(i)
        lies = (kept.lies() if kept else f"in the {hit[1]}-{hit[2]} that the rooms of campaign {hit[0]!r} get" if hit else "")
        if lies or i in taken:
            out.append(f"{who[0]} sets story flag {i}, which is {lies or 'also that of ' + taken[i]}. One save holds both. "
                       f"Give it another number" + (f", for example {free}." if free is not None else "."))
    return out


def flags_beside(plan: "_campaign.CampaignPlan", folder) -> list:
    """The same for a campaign that no row lists, while its rooms offer the journeys of the file near it."""
    near = home_near(Path(folder).resolve())
    if near is None:
        return []
    uses, errors = {}, []
    for lo, hi in plan.flag_spans:
        kept, hit = near.keeps(lo, hi), near.whose(lo, hi)
        if not kept and not hit:
            continue
        meets = (f"the hub keeps {kept.what} in {kept.lo}-{kept.hi}" if kept else
                 f"the rooms of campaign {hit[0]!r} get {hit[1]}-{hit[2]}")
        base = next((at for at in (_next_step(_flags_end(near), FIRST_SAFE_FLAG, step) for step in _FLAG_STEPS)
                     if at + hi - lo < near.floor and near.whose(at, at + hi - lo) is None), None)
        errors.append(f"its rooms offer the stories of {near.where}, so one save holds this campaign and those stories. Its "
                      f"rooms get the story flags {lo}-{hi}, and {meets}. "
                      + ("`ff9mapkit write-numbers <campaign.toml> --new-flags` gives them others." if plan.numbered else
                         f"Set flag_base = {base} in [campaign]." if base is not None else
                         "There are none left that would fit: a smaller flags_per_field in the campaigns needs fewer."))
        break
    try:
        found = _campaign.flag_uses(plan, folder)
    except ValueError:                                    # a malformed [[flag]] table: said already
        return errors
    for i, who in found.items():
        written = [w for auto, w in who if not auto]
        if written:
            uses[i] = written
    return errors + _outside_flags(near, uses)


def _flag_clashes(manifest: JourneyManifest, home: "Home") -> "tuple[list, list]":
    """``(errors, warnings)``: one story flag that two campaigns use for two things, so that what happens in one counts
    as done in the other. The Workspace numbers a chest inside its room's own block and every campaign counts its blocks
    from the same flag, so the first chest of any two campaigns has the same number.

    Between campaigns of one journey: an error where one side is an AUTOMATIC flag, whose number nobody chose, else a
    warning (an author may mean it, as :func:`ff9mapkit.campaign.lint_campaign` allows inside one campaign). Between
    journeys it matters only to a save that plays both. A flag named in the file's own ``[[flag]]`` is shared on
    purpose."""
    errors, warnings, plans, windows, named = [], [], home.plans, home.windows, home.flag_names.values()
    uses = {folder: {i: who for i, who in found.items() if i >= FIRST_SAFE_FLAG and i not in named}
            for folder, found in home.flag_uses.items()}
    free = _free_flag(home)
    other = "another number" + (f", for example {free}" if free is not None else "")

    def said(folder, rows) -> "tuple[bool, str]":     # (automatic, words): what the author wrote says more than that
        auto, who = min(rows)
        return auto, (f"the automatic flag of {who}" if auto else who) + f" (campaign {folder!r})"

    for folder, (plan, _) in plans.items():           # a campaign against ITS OWN rooms, once the journey moved them
        if folder not in windows or folder not in uses or windows[folder][0] == plan.flag_base:
            continue
        lo, hi, _k = windows[folder]
        for i, rows in sorted(uses[folder].items()):
            written = [who for auto, who in rows if not auto]
            autos = [who for auto, who in rows if auto]
            named = [who for who in written if who.startswith("the shared flag")]
            if (autos and written) or (named and lo <= i <= hi):
                errors.append(f"campaign {folder!r}: {(named or written)[0]} is number {i}, and in this file its rooms "
                              f"get {lo}-{hi} for their automatic flags" + (f" ({autos[0]} has {i})" if autos else "")
                              + f". Give it {other}.")

    folders, told = list(uses), set()                 # (one whose rows say their flags has them wherever it is)
    for n, a in enumerate(folders):
        for b in folders[n + 1:]:
            both = [i for i in sorted(uses[a]) if i in uses[b]
                    and not all(auto for auto, _who in uses[a][i] + uses[b][i])]
            if not both:
                continue
            both.sort(key=lambda i: not (said(a, uses[a][i])[0] or said(b, uses[b][i])[0]))      # an automatic one first
            i = both[0]
            (auto_a, who_a), (auto_b, who_b) = said(a, uses[a][i]), said(b, uses[b][i])
            more = f" ({len(both) - 1} more between the two)" if len(both) > 1 else ""
            if any(a in j.campaigns and b in j.campaigns for j in manifest.journeys):
                line = (f"story flag {i} is used twice{more}: {who_a} and {who_b}. When one is set, the other counts as "
                        f"done too. Give {who_a if auto_b else who_b} {other}")
                if auto_a or auto_b:
                    errors.append(f"{line}.")
                else:
                    warnings.append(f"{line}, unless they are meant to be one: then name it in a [[flag]] of "
                                    f"{manifest.path.name}.")
                continue
            if manifest.hub_campaign in (a, b):       # every save has been there, whatever it plays
                errors.append(f"the hub and a story use the same story flag {i}{more}: {who_a} and {who_b}. One save holds "
                              f"both, so what happens in one counts in the other. Give {who_a if auto_b else who_b} {other}, or, "
                              f"if they are meant to be one, name it in a [[flag]] of {manifest.path.name}.")
                continue
            ja, jb = (next(j.id for j in manifest.journeys if f in j.campaigns) for f in (a, b))
            if all(any(j.card is not None and f in j.campaigns for j in manifest.journeys) for f in (a, b)):
                errors.append(f"stories {ja!r} and {jb!r} use the same story flag {i}{more}: {who_a} and {who_b}. One save "
                              f"holds both stories, so what happens in one counts in the other. Give "
                              f"{who_a if auto_b else who_b} {other}, or, if they are meant to be one, name it in a "
                              f"[[flag]] of {manifest.path.name}.")
            elif (ja, jb) not in told:
                told.add((ja, jb))
                warnings.append(f"stories {ja!r} and {jb!r} use some of the same story flags, for example {i}{more}: "
                                f"{who_a} and {who_b}. That matters only if one save can play both, as when a room "
                                f"leads back to the hub.")
    return errors, warnings


class Near(NamedTuple):
    """What lies around a campaign that needs story flags (:func:`flags_near`)."""
    taken: set                           # the flags that something else in the same save has, the hub's own records too
    beside: set                          # ... and those of the campaigns beside it, which a hub may join with it one day
    names: dict                          # the named flags of the hub's file


def flags_near(folder) -> Near:
    """What a pick of new story flags for the campaign in ``folder`` has to keep clear of: the ``journeys.toml`` near it,
    and the campaigns beside it."""
    here = Path(folder).resolve()
    home, taken, joined_with = home_near(here), set(), {here}
    if home is not None:
        for f, spans in home.spans.items():
            where = (home._manifest.root / f).resolve()
            joined_with.add(where)
            if where != here:
                taken.update(i for lo, hi in spans for i in range(lo, hi + 1))
                taken.update(home.flag_uses.get(f, ()))
        taken.update(home.flag_names.values(), home.hub_flags, *(range(k.lo, k.hi + 1) for k in home.kept))
    beside = set()
    for f, plan in _campaign.sibling_campaigns(here):
        if (here.parent / f).resolve() not in joined_with:
            beside.update(i for lo, hi in plan.flag_spans for i in range(lo, hi + 1))
            beside.update(f["index"] for f in plan.flags if isinstance(f, dict) and isinstance(f.get("index"), int))
            beside.update({plan.start_flag} - {None})
    return Near(taken, beside, room_flag_names(home._manifest) if home else {})


def _free_flag(home: "Home", taken=()) -> "int | None":
    """A story flag for something new: no campaign's rooms get it, nothing writes it. From the top, where windows grow to
    last, but only at the end from where the records of further stories go. ``taken`` = more that are not to be used."""
    used, end = home.in_use.union(taken), min(home.floor, _home.floor(_home.ROOM_FOR_STORIES))
    return next((i for i in (*range(end - 1, FIRST_SAFE_FLAG - 1, -1), *range(end, KIT_STANDING_FLOOR))
                 if i not in used and home.keeps(i) is None), None)


def _flags_end(home: "Home") -> int:
    """The first story flag above the campaigns that get theirs from the file (:attr:`Home.windows`)."""
    return max((hi + 1 for _lo, hi, _k in home.windows.values()), default=FIRST_SAFE_FLAG)


def manifest_flag_names(manifest: JourneyManifest) -> dict:
    """``{normalized name: index}`` for the journey-GLOBAL ``[[flag]]`` table -- the names propagated to every
    campaign member at build (:attr:`Joined.flag_names`) so ANY field can
    gate on a cross-campaign flag. Normalized like the campaign name map; ``{}`` on a malformed table."""
    try:
        return _collect_flag_defs({"flag": manifest.flags})
    except ValueError:
        return {}


def story_flag_names(manifest: JourneyManifest) -> dict:
    """``{"<id>.finished": story flag}`` of the stories of the file: what a room can wait for beside its ``[[flag]]``
    names (:attr:`ff9mapkit.home.Record.done`). The dot keeps them apart from those."""
    return {f"{j.id}{STORY_FINISHED}".casefold(): _home.Record(j.number).done for j in manifest.journeys
            if j.card is not None and 1 <= j.number <= _home.MAX_STORIES}


def room_flag_names(manifest: JourneyManifest) -> dict:
    """``{name: index}`` of everything that a room which shares a save with the stories of the file can wait for by name."""
    return {**story_flag_names(manifest), **manifest_flag_names(manifest)}


def story_names_near(folder) -> dict:
    """:func:`story_flag_names` for the rooms of a campaign that no row lists: of the file whose journeys they may offer
    (:func:`home_near`)."""
    near = next(_manifests_near(Path(folder).resolve()), None) if folder is not None else None
    return story_flag_names(near) if near else {}


def shared_flag_reservation(manifest: JourneyManifest) -> "tuple[int, set]":
    """``(floor, reserved)`` for picking a NEW journey-global flag index in the GUI: ``floor`` = above every
    campaign's window (so it can't hit a member's auto once-flag), ``reserved`` = every campaign's
    already-used shared-flag index (so a journey flag can't alias a campaign-shared one) and the flags of the rooms
    whose rows say them. Best-effort -- a campaign that doesn't load is skipped (lint is the authoritative net)."""
    plans: dict = {}
    for folder in dict.fromkeys(f for j in manifest.journeys for f in j.campaigns):
        try:
            plans[folder] = (_campaign.load_campaign(_campaign_path(manifest.root, folder)), manifest.root / folder)
        except Exception:                                # noqa: BLE001 -- unreadable member -> skip (lint flags it)
            continue
    reserved = {f["index"] for plan, _ in plans.values() for f in (plan.flags or [])
                if isinstance(f.get("index"), int) and not isinstance(f.get("index"), bool)}
    home = Home(manifest, plans)
    reserved |= {i for f, spans in home.spans.items() if f not in home.windows for lo, hi in spans for i in range(lo, hi + 1)}
    reserved |= {i for k in home.kept for i in range(k.lo, k.hi + 1)}
    return _flags_end(home), reserved


_FLAG_HEADER_MARK = "# Journey-global story flags"   # our rendered header line; stripped on re-write (no accumulation)


def render_manifest_flags(flags) -> str:
    """The journey-GLOBAL ``[[flag]]`` block(s) for ``journeys.toml`` (whole-game shared named flags). Empty
    list -> ``""`` (no block)."""
    if not flags:
        return ""
    out = [f"{_FLAG_HEADER_MARK} -- shared across EVERY campaign (cross-campaign state); the bit is global, the name "
           "lets any field gate by it."]
    for f in flags:
        out += ["[[flag]]", f'name = "{f["name"]}"', f"index = {int(f['index'])}", ""]
    return "\n".join(out).rstrip() + "\n"


def set_manifest_flags(path, flags) -> None:
    """Write the journey-GLOBAL ``[[flag]]`` table into ``journeys.toml`` -- replacing any existing top-level
    ``[[flag]]`` blocks, preserving the rest of the file (the GUI text-edits journeys.toml; there's no full
    re-render). ``flags`` = ``[{name, index}]``, validated like a campaign's shared flags (safe band, unique).

    Guarded the way the Workspace's own hub writer is: a protected path (a bundled example, an installed
    copy of the kit -- ``editor.model.protected_reason``) is refused before anything is read, a result that
    no longer parses is refused, and the write is atomic. Raises :class:`JourneyError`. (The Workspace's
    flags editor renders with :func:`set_manifest_flags_text` and saves through that writer, so the GUI
    and this library writer refuse the same files.)"""
    import tomllib
    from .editor.model import protected_reason
    from .fsutil import atomic_write_text
    p = Path(path)
    why = protected_reason(p)
    if why:
        raise JourneyError(f"{p.name} is protected: {why} -- nothing was written")
    new = set_manifest_flags_text(p.read_text(encoding="utf-8"), flags)
    try:
        tomllib.loads(new)
    except tomllib.TOMLDecodeError as e:
        raise JourneyError(f"the edited {p.name} would no longer parse ({e}) -- nothing was written") from e
    atomic_write_text(p, new, encoding="utf-8", newline="\n")


def set_manifest_flags_text(text: str, flags) -> str:
    """The TEXT half of :func:`set_manifest_flags`: ``text`` (a journeys.toml) with its top-level
    ``[[flag]]`` blocks replaced by ``flags`` (validated like a campaign's shared flags). Pure -- no file."""
    from . import campaign as _campaign
    cleaned = _campaign.validate_shared_flags(flags)
    lines = text.splitlines()
    kept, i, n = [], 0, len(lines)
    while i < n:                                          # strip every existing top-level [[flag]] block + our header
        if lines[i].lstrip().startswith(_FLAG_HEADER_MARK):    # our own rendered header comment (don't accumulate it)
            i += 1
            continue
        if lines[i].strip() == "[[flag]]":
            i += 1
            while i < n and lines[i].strip() and not lines[i].lstrip().startswith("["):
                i += 1                                    # its key lines (name/index), up to the next table / blank
            if i < n and not lines[i].strip():
                i += 1                                    # swallow one separator blank line
            continue
        kept.append(lines[i])
        i += 1
    body = "\n".join(kept).rstrip("\n")
    block = render_manifest_flags(cleaned)
    new = (body + "\n\n" + block) if block else (body + "\n")
    return new if new.endswith("\n") else new + "\n"


def row_notes(j: Journey) -> list:
    """What there is to say about one row as written: a key nothing reads, two different beats, items nothing gives.
    gen-hub and the lint both print it."""
    out = list(j.unread)
    if None not in (j.set_scenario, j.seed.scenario) and j.set_scenario != j.seed.scenario:
        out.append(f"story {j.id!r}: set_scenario = {j.set_scenario} and [journey.seed] scenario = "
                   f"{j.seed.scenario} disagree, and the second one wins -- keep one of them")
    if j.is_bare and any(j.seed.raw.get(k) is not None for k in ("inventory", "start_inventory", "equipment")):
        out.append(f"story {j.id!r}: nothing applies [journey.seed] inventory/equipment here -- this row warps into "
                   f"a room that is already installed, and those are written by a campaign's deploy. Give them in "
                   f"that room's own field.toml instead: an [[on_entry]] with items and equip.")
    return out


def _lint_journey(j: Journey, plans: dict, errors: list, warnings: list, home: Home, ways: RoomWays, *,
                  journey_flags=None) -> None:
    """Per-journey semantic checks (entry resolves, flag window fits, links resolve to real members +
    boundaries, the chain is connected, starting state in range). Appends to the shared errors/warnings lists."""
    warnings.extend(row_notes(j))
    # entry
    if not j.is_bare:
        for folder in j.campaigns:
            if folder not in plans:               # already errored in load_campaign_plans, but be defensive
                return
        try:
            entry_plan = _entry_campaign_plan(j, plans)
        except JourneyError as e:
            errors.append(str(e))
        else:
            if j.card is not None:
                pass                                 # the campaign's own entry_field: its lint checks that
            elif isinstance(j.entry.field, str) and j.entry.field not in {m.name for m in entry_plan.members}:
                errors.append(f"story {j.id!r}: entry field {j.entry.field!r} is not a member of campaign "
                              f"{j.entry.campaign!r}")
            elif isinstance(j.entry.field, int) and j.entry.field not in {m.new_id for m in entry_plan.members}:
                # a raw int entry that resolves to no member is a hard error (same as a bad NAME): it would flow
                # into plan.entry_field_id and `deploy_journey --newgame entry` would wire an unreachable
                # New-Game target.
                errors.append(f"story {j.id!r}: entry id {j.entry.field} is not a member of campaign "
                              f"{j.entry.campaign!r} -- prefer a member NAME (stable across re-id)")

        # Flag windows fit below the KIT-STANDING floor -- the SAME ceiling campaign.lint_campaign (a3)
        # enforces per member. This used the choice-scratch floor, 1656 bits higher, so a journey could
        # pass here and then hard-error at build: a lint disagreeing with the build it exists to predict.
        # (Rows that say their flags: lint_campaign names the room.)
        ceiling = home.floor
        high = max((home.windows[f][1] + 1 for f in j.campaigns if f in home.windows), default=FIRST_SAFE_FLAG)
        if ceiling < high <= KIT_STANDING_FLOOR:
            errors.append(f"story {j.id!r}: its campaigns need the flags up to {high - 1}, and from {ceiling} on the hub "
                          f"keeps the player's place in each story. Fewer rooms, a smaller flags_per_field -- or, for a "
                          f"story that needs them all, a journeys.toml of its own whose row has an `entry`: it starts "
                          f"anew at every pick, and no hub keeps a place in it."
                          + home.wherever_free(next(f for f in j.campaigns if f in home.windows)))
        elif high > KIT_STANDING_FLOOR:
            errors.append(f"story {j.id!r}: campaigns need {high - FIRST_SAFE_FLAG} flags "
                          f"({FIRST_SAFE_FLAG}..{high - 1}) -- past the kit-standing floor "
                          f"{KIT_STANDING_FLOOR}, where the kit's own allocators begin (the AUTO once-flag "
                          f"bands, the behavior blackboard, siege requests; see flags.py). Fewer members, a "
                          f"smaller flags_per_field, or split the arc.")

        # links: resolve + boundary + connectivity
        plain = {f: plans[f][0] for f in j.campaigns if f in plans}
        crossings = campaign_doors(j.campaigns, plain, ways)
        names_by = {f: {m.name for m in plans[f][0].members} for f in j.campaigns}
        for lk in j.links:
            if lk.src_campaign not in j.campaigns:
                errors.append(f"story {j.id!r}: link from campaign {lk.src_campaign!r} not in this story")
                continue
            if lk.dst.campaign not in j.campaigns:
                errors.append(f"story {j.id!r}: link to campaign {lk.dst.campaign!r} not in this story")
                continue
            if _is_unfilled(lk.src_field) or _is_unfilled(lk.dst.field):
                # an OBSOLETE leftover placeholder (a legacy file) -- cross-campaign links auto-wire from the
                # real seams now, so it's not needed. Warn (don't block); resolve skips it.
                warnings.append(f"story {j.id!r}: a leftover {lk.src_field if _is_unfilled(lk.src_field) else lk.dst.field!r} "
                                f"placeholder on the {lk.src_campaign!r} -> {lk.dst.campaign!r} link -- delete the "
                                f"row; cross-campaign warps auto-wire at deploy from the real .eb connectivity.")
            elif lk.src_field not in names_by[lk.src_campaign]:
                errors.append(f"story {j.id!r}: link source {lk.src_field!r} is not a member of "
                              f"{lk.src_campaign!r}")
            elif why := _dead_link(lk, plans):
                if not _member_seams(plain[lk.src_campaign], lk.src_field):
                    to = next(m for m in plain[lk.dst.campaign].members if lk.dst.field in (m.name, m.new_id))
                    why = ("that room has no out-of-chain seam, an exit of the game's own that a fork brings along and "
                           "the deploy redirects. "
                           + (f"It has a door to {lk.dst.campaign!r} already, so the row can go"
                              if lk.src_field in crossings[lk.src_campaign].get(lk.dst.campaign, ()) else
                              f"Give the room a door instead: a [[gateway]] with to = {to.new_id} ({to.name})"))
                warnings.append(f"story {j.id!r}: the [[journey.link]] from {lk.src_campaign!r}/{lk.src_field!r} does "
                                f"nothing: {why}.")
            dstf = lk.dst.field
            if not _is_unfilled(lk.src_field) and not _is_unfilled(dstf) \
                    and isinstance(dstf, str) and dstf not in names_by[lk.dst.campaign]:
                errors.append(f"story {j.id!r}: link target {dstf!r} is not a member of {lk.dst.campaign!r}")

        _lint_chain_connectivity(j, warnings, plain, crossings, [lk for lk in j.links if not _dead_link(lk, plans)])
        # LEAK check (single- AND multi-campaign): a forked field whose carried Field()/door warps the player to a
        # field NO journey campaign forks -> an exit into the un-forked real game. A SCRIPTED (forced cutscene/ATE)
        # one SOFTLOCKS; a PORTAL (walk-out door) is more often the arc's intended edge. A target DECLARED in the
        # journey's `exits = [...]` is an intended boundary -> stays quiet. Sibling-aware via campaign_connectivity.
        # A way out that the room's own file writes leaks the same way, unless a seam of that room covers it.
        conn = campaign_connectivity(j.campaigns, plain)
        _ids = lambda s: ",".join(str(t) for t in sorted(s)[:8]) + (" ..." if len(s) > 8 else "")
        for folder in j.campaigns:
            seamed = {(s.get("frm"), s.get("to_real")) for s in plain[folder].seams}
            ext = [(tid, knd) for _f, tid, knd in (conn.get(folder) or {}).get("external", [])
                   if knd in ("scripted", "portal")]
            ext += [(w.dest, "scripted" if w.what in ("scene", "script") else "portal")
                    for room, found in ways[folder].items() for w in found
                    if w.dest < ID_LO and (room, w.dest) not in seamed]
            ext = [(tid, knd) for tid, knd in ext if tid not in j.exits]
            forced = {tid for tid, knd in ext if knd == "scripted"}
            doors = {tid for tid, knd in ext if knd == "portal"}
            if forced:
                warnings.append(f"story {j.id!r}: campaign {folder!r} has a FORCED warp to un-forked field(s) "
                                f"{_ids(forced)} -- a carried cutscene/ATE Field() exits the story into the real "
                                f"game; a grey/unskippable one SOFTLOCKS the player. Fork those in, redirect the "
                                f"warp, or declare it intended via the story's `exits = [...]`.")
            if doors:
                warnings.append(f"story {j.id!r}: campaign {folder!r} has a walk-out door to un-forked field(s) "
                                f"{_ids(doors)} -- likely the arc's edge; fork the next zone or declare it intended "
                                f"via `exits = [...]`.")

    # the starting state: the same checks the hub room's own build makes, so a file that lints clean builds
    wrong, said = _start_problems(j, plans, journey_flags)
    errors.extend(f"story {j.id!r}: {bad}" for bad in wrong)
    warnings.extend(f"story {j.id!r}: {note}" for note in said)
    if not j.is_bare and not home.own_things and any(
            j.seed.raw.get(k) is not None for k in ("inventory", "start_inventory", "equipment")):
        warnings.append(f"story {j.id!r}: [journey.seed] inventory/equipment map to the MOD-GLOBAL New-Game "
                        f"CSVs (read once at New Game, SHARED across every story of the hub) -- clean only "
                        f"for a hub with one story, and shadowed under the campaigns' --no-warp deploy unless "
                        f"promoted to the highest folder. For items of ONE story, add an `[[on_entry]] "
                        f"items = [[\"Potion\", 5]] gil = 200 flag = <N>` block to the entry member's "
                        f"field.toml -- scripted, once-gated, baked into the entry fork's own .eb (no global "
                        f"leak). The story point, flags and party are per story already: its pick at the hub sets them.")

    # [journey.tuning] -- mod-global player/ability CSV deltas injected into the entry member at deploy
    if j.tuning:
        from .battle.build import _PLAYER_CSV_KEYS, player_csv_problems
        unknown = [k for k in j.tuning if k not in _PLAYER_CSV_KEYS]
        if unknown:
            errors.append(f"story {j.id!r}: [journey.tuning] unknown block(s) {unknown} -- valid blocks: "
                          f"{', '.join(_PLAYER_CSV_KEYS)}")
        errors += [f"story {j.id!r}: [journey.tuning] {p}"     # structural lint (install-free; names resolve at build)
                   for p in player_csv_problems({k: v for k, v in j.tuning.items() if k in _PLAYER_CSV_KEYS})]
        warnings.append(f"story {j.id!r}: [journey.tuning] writes MOD-GLOBAL player/ability CSVs (read once at "
                        f"New Game, ONE set per mod) -- clean for a hub with one story; with more than one "
                        f"every story shares them (highest-folder-wins), so one story can't have its own.")
        if j.is_bare:
            warnings.append(f"story {j.id!r}: [journey.tuning] is set but this is a BARE single-field story -- "
                            f"it's injected into a MULTI-campaign entry member's field.toml at deploy, so it WON'T "
                            f"apply to a bare row. Put the deltas on the entry FIELD's own field.toml, or make this "
                            f"a multi-campaign story.")


def _start_problems(j: Journey, plans: dict, journey_flags=None) -> "tuple[list, list]":
    """``(errors, warnings)`` about the state that ``j`` starts in: its values, and whether they survive the first room,
    whose own ``[startup]`` / ``[party]`` runs after them."""
    start, wrong = starting_state(j, plans, journey_flags)
    said: list = []
    if j.card is not None:
        start, wrong, said = _card_notes(j, plans, journey_flags)
    room, own, when = first_room_start(j, plans, journey_flags)
    lost = _start.replaced(start, own)
    if lost:
        said.append(f"its first room {room.name} sets its own starting state {when} it is "
                    f"entered ([startup] / [party] in its field.toml), after the story's: the player gets "
                    f"{'; '.join(lost)}. Take those values out of the room, or make the two agree.")
    if j.card is not None and lost and when == "every time" and _story(j, plans, journey_flags).resume:
        said[-1] += " The player also gets them when they come back to that room later."
    return wrong, said


def _card_notes(j: Journey, plans: dict, journey_flags=None) -> "tuple[_start.Start, list, list]":
    """``(the start its card names, what is wrong in the card, what to know about it)`` for a story. In that start the
    party is said in full, with everybody else taken out of it, so that a first room which adds somebody shows."""
    names = _start_flag_names(j, plans, journey_flags)
    card, wrong = _start.resolve_card(j.card, flag_names=names, custom=lambda: _custom_characters(j, plans))
    start = starting_state(j, plans, journey_flags)[0]
    if start.party_add:
        start = replace(start, party_add=list(card.party), party_remove=[i for i in range(12) if i not in card.party])
    said = [_start_unsaid(j, plans, journey_flags)] if plans[j.campaigns[0]][0].journey is None else []
    said += _walked_by_zidane(j, plans, _start.party_after(start, first_room_start(j, plans, journey_flags)[1],
                                                           custom=_custom_characters(j, plans)))
    if j.card.resume and _is_slice(j, plans):
        said.append("resume = true, but it copies rooms of the real game whole. Those run on the game's own story flags, "
                    "and a save has one set of them: another such story, or the real game, changes them under this one.")
    return start, wrong, said


def _walked_by_zidane(j: Journey, plans: dict, party: list) -> list:
    """What to know when the player is Zidane to look at in rooms of story ``j``, though the ``party`` that it starts with is
    without him: that is who a room shows unless its file says otherwise. A forked room shows whom the game does. Where
    somebody lets him join later, only the first room counts, for nobody can tell which rooms come after that."""
    if not party or "zidane" in party:
        return []
    rooms = [(m, raw) for f in j.campaigns if f in plans for _i, m, raw in _campaign._member_tomls(*plans[f])]
    if any(_lets_zidane_join(raw) for _m, raw in rooms):
        rooms = [(m, raw) for m, raw in rooms if m.name == j.entry.field]
    shown = [m.name for m, raw in rooms if "verbatim_eb" not in raw and (raw.get("player") or {}).get("model") is None]
    if not shown:
        return []
    listed = ", ".join(shown[:4]) + (f" and {len(shown) - 4} more" if len(shown) > 4 else "")
    who, model = party[0], _model_of(party[0])
    return [f"Zidane is not in the party, but the player walks as him in {listed}. A room shows him unless it says who: write "
            + (f"`model = \"{model}\"` ({who.title()}) into the [player] table of each." if model else
               "a `model` into the [player] table of each.")]


def _lets_zidane_join(row) -> bool:
    """Whether something in a room's tables takes Zidane into the party."""
    if isinstance(row, list):
        return any(map(_lets_zidane_join, row))
    if not isinstance(row, dict):
        return False
    return _home.ZIDANE in _joining(row) or any(_lets_zidane_join(v) for v in row.values())


def _people_in(names) -> list:
    """The ids of the game's own characters among ``names``."""
    from .content import party as _party
    out = []
    for n in names if isinstance(names, list) else [names]:
        try:
            out.append(_party.resolve_member(n))
        except (ValueError, TypeError):
            continue
    return out


def _model_of(who) -> str:
    """The model that somebody of the original party walks as, for ``[player] model``. ``""`` for anybody else."""
    from . import archetypes, catalog
    try:
        return getattr(catalog.model(archetypes.resolve(str(who))[0]), "name", "") or ""
    except (ValueError, TypeError):
        return ""


def _start_unsaid(j: Journey, plans: dict, journey_flags=None) -> str:
    """How a story starts whose campaign has no ``[journey]`` table, and what that table would say."""
    first = j.campaigns[0]
    room, own, when = first_room_start(j, plans, journey_flags)
    who = first_party(j, plans, journey_flags)
    says = [f"{k} = {fmt(v)}" for k, v, usual in (("party", who, ["zidane"]), ("scenario", own.scenario or 0, 0)) if v != usual]
    if not (who and says):
        return (f"campaign {first!r} has no [journey] table, so the story starts with Zidane alone, at story 0. Put one into "
                f"{first}/campaign.toml to say how it starts.")
    return (f"campaign {first!r} has no [journey] table, so the story starts as its first room {room.name} sets it, {when} "
            f"somebody walks in. Say it in {first}/campaign.toml instead, in a [journey] table with `{'` and `'.join(says)}`: "
            f"that happens once, when the story is picked.")


def unreachable_campaigns(campaigns, entry, pairs) -> list:
    """The ``campaigns`` that ``pairs``, the ``(from, to)`` steps between them, do not lead to from ``entry``. Pure."""
    steps: dict = {}
    for a, b in pairs:
        steps.setdefault(a, set()).add(b)
    reached, stack = {entry}, [entry]
    while stack:
        new = steps.get(stack.pop(), set()) - reached
        reached |= new
        stack.extend(new)
    return [c for c in campaigns if c not in reached]


def _lint_chain_connectivity(j: Journey, warnings: list, plain: dict, doors: dict, links: list) -> None:
    """A journey's campaigns must be reachable from the entry campaign -- by a door between their rooms (``doors`` =
    :func:`campaign_doors`), by a warp of the game's own that the deploy rewires (:func:`auto_seam_links`), or by one
    of ``links``, the ``[[journey.link]]`` rows that the deploy can act on. ``plain`` = ``{folder: CampaignPlan}``.
    NO link-count check: the journey wires the full connectivity GRAPH, so >N-1 links is normal + faithful."""
    if len(j.campaigns) <= 1:
        return
    pairs = [(a, b) for a, to in doors.items() for b in to]
    pairs += [(d["src_campaign"], d["dst_campaign"]) for d in auto_seam_links(j.campaigns, plain)]
    pairs += [(lk.src_campaign, lk.dst.campaign) for lk in links if not _is_unfilled(lk.src_field)]
    unreachable = unreachable_campaigns(j.campaigns, j.entry.campaign, pairs)
    if unreachable:
        first = plain[unreachable[0]]
        room = next((m for m in first.members if m.name == first.entry_name), first.members[0] if first.members else None)
        warnings.append(f"story {j.id!r}: campaign(s) {unreachable} unreachable from the entry campaign "
                        f"{j.entry.campaign!r}: nothing leads there. From a room you made, put a door to one of its "
                        f"rooms" + (f" ([[gateway]] to = {room.new_id} is {room.name})" if room else "")
                        + ". Between forked regions the game's own warps are the doors, so none of them leads there in "
                          "this set (a wrong region/entry, or they join via an order-only world-map hop).")
    # NB: NO link-count check. The journey wires the REAL connectivity GRAPH (every cross-campaign warp), so more
    # than N-1 links is normal + faithful (you can walk between regions both ways, as in the game). Reachability
    # above is the real test -- a missing connection shows up as an unreachable campaign, not a wrong count.


# ---------------------------------------------------------------- hub fold-in (reuse hub.py's renderer)
def manifest_to_hub_spec(manifest: JourneyManifest) -> "_hub.HubSpec":
    """Resolve every journey (bare + multi-campaign) to its global entry id + its whole starting state
    (:func:`starting_state`) and build the :class:`ff9mapkit.hub.HubSpec`. EVERY command that builds a hub comes
    through here (gen-hub by way of :func:`ff9mapkit.hub.load_journeys`), and one renderer writes the result
    (:func:`ff9mapkit.hub.render_hub_field_toml`). Raises :class:`JourneyError` if there's no ``[hub]`` table
    (nothing to render into), or a starting state holds a value the room build would refuse."""
    if not manifest.hub:
        raise JourneyError("no [hub] table in the manifest -- can't emit a hub field (add a [hub] block).")
    plans = load_campaign_plans(manifest)
    jflags = manifest_flag_names(manifest)
    hub_journeys, bad = [], []
    for j in manifest.journeys:
        rj = resolve_journey(j, plans, manifest)
        st, wrong = starting_state(j, plans, jflags)
        bad += [f"story {j.id!r}: {w}" for w in wrong]
        story = None
        if j.card is not None:
            story = (_start.describe_card(j.card) or "zidane alone") + (
                "" if _story(j, plans, jflags).resume else ", from the beginning at every pick")
        hub_journeys.append(_hub.Journey(
            id=j.id, name=j.name, entry=rj.entry_id, entrance=j.entrance, set_scenario=st.scenario, set_flags=st.flags,
            set_words=st.words, party_add=st.party_add, party_remove=st.party_remove, story=story))
    if bad:                                          # resolve() leaves a wrong value OUT: never build without it quietly
        raise JourneyError("a story's starting state can't be built:\n  - " + "\n  - ".join(bad))
    return _hub.hubspec_from_table(manifest.hub, hub_journeys)


def generate_hub(journeys_path, out_path=None, *, extract_camera=False, game=None, force=False) -> dict:
    """Load a ``journeys.toml``, lint it, and emit the hub ``field.toml`` (resolving bare + multi-campaign
    journeys alike). Returns ``{path, spec, home, flag_names, sets, errors, warnings, extracted, said}``.
    Raises :class:`JourneyError` on a lint error. The existing build/deploy path then compiles the emitted hub field
    (:func:`hub_project`). (gen-hub is the bare-only twin; this is the full assembler's hub step.)

    A hub that is a ROOM of yours (``[hub] room``) is not written: ``path`` is that room's file, wherever ``out_path``
    points. ``home`` = what the hub is to the journeys (:class:`ff9mapkit.home.Place`), ``flag_names`` = the flags of the
    file that it can name, ``sets`` = those that something sets (:attr:`Home.sets`).

    ``extract_camera`` (needs the install + UnityPy): auto-provision the hub's backdrop camera from ``[hub]
    borrow_field`` into the gitignored workspace cache and point the emitted ``[camera] borrow`` at it -- so a
    journey assemble/deploy "just works" without a manual extract step (the same lever as ``gen-hub
    --extract-camera``). A room of yours gets the files of its picture that are missing into its own folder, and a new one
    then learns where its people can stand (:func:`ff9mapkit.hubroom.provide`); ``said`` = what that did, in sentences."""
    manifest = load_journeys(journeys_path)
    errors, warnings = lint_manifest(manifest)
    if errors:
        raise JourneyError("journeys.toml lint failed:\n  - " + "\n  - ".join(errors))
    spec = manifest_to_hub_spec(manifest)
    home = Home(manifest, load_campaign_plans(manifest))
    given = {"spec": spec, "home": home.place(None, spec.id), "flag_names": room_flag_names(manifest), "sets": home.sets}
    if manifest.hub_room is not None:
        from .hubroom import provide
        return {"path": manifest.hub_room, **given, "errors": errors, "warnings": warnings, "extracted": None,
                "said": provide(manifest.hub_room, game=game, force=force) if extract_camera else []}
    herr, hwarn = _hub.validate_hub(spec)
    if herr:
        raise JourneyError("hub validation failed:\n  - " + "\n  - ".join(herr))
    out_path = Path(out_path) if out_path else (manifest.root / "hub.field.toml")
    if out_path.is_dir():
        out_path = out_path / "hub.field.toml"
    if spec.stories and not _finds(out_path, manifest):
        hwarn.append(f"the menu of {out_path} is read from a journeys.toml beside it, or one or two folders up, and "
                     f"{manifest.path} is none of those. `deploy-journey` installs this hub all the same; to build or "
                     f"deploy it by itself, write it beside the stories.")
    extracted = None
    if extract_camera:
        extracted = _hub.extract_camera_into_spec(spec, out_path.parent, game=game, force=force)
    text = _hub.render_hub_field_toml(spec, source=manifest.path.name)
    out_path.write_text(text, encoding="utf-8", newline="\n")
    return {"path": out_path, **given, "errors": errors, "warnings": list(warnings) + list(hwarn),
            "extracted": extracted, "said": []}


def hub_project(info: dict):
    """The hub that :func:`generate_hub` made or found, for its build (:class:`ff9mapkit.build.FieldProject`): that file
    speaks for the journeys, wherever the hub's own lies. What it waits for may be set in any story."""
    from .build import FieldProject
    project = FieldProject.load(info["path"], home=info["home"], flag_names=info["flag_names"])
    project.external_settable = info["sets"]
    return project


def _finds(room_toml, manifest: JourneyManifest) -> bool:
    """Whether a build of this room by itself finds ``manifest`` (:func:`_manifests_near`)."""
    return manifest.path.resolve() in [root / "journeys.toml" for root in _near(Path(room_toml).resolve().parent)]


# ---------------------------------------------------------------- read-only resolved view
def _toml_str(s) -> str:
    """Escape a value for a double-quoted TOML string (backslash + quote)."""
    return str(s).replace("\\", "\\\\").replace('"', '\\"')


def render_journey_row(jid: str, name: str, entry: int, *, scenario=None, entrance=None) -> str:
    """One bare ``[[journey]]`` block -- a World-Hub menu row that warps into an ALREADY-INSTALLED field
    (``entry``). Pure text (no game). Raises :class:`JourneyError` on a bad slug / non-int entry."""
    jid = str(jid).strip()
    if not _SLUG_RE.match(jid):
        raise JourneyError(f"story id {jid!r} must be a slug (A-Z, 0-9, _) -- it's the hub-choice key")
    try:
        entry = int(entry)
    except (TypeError, ValueError):
        raise JourneyError(f"entry {entry!r} must be a field id (the installed field the hub warps into)")
    L = ["[[journey]]",
         f'id = "{_toml_str(jid)}"',
         f'name = "{_toml_str(name) or jid}"',
         f"entry = {entry}          # the installed field this menu row warps into (>= 4000)"]
    if scenario is not None:
        L.append(f"set_scenario = {int(scenario)}        # seed this story beat before warping in")
    if entrance is not None:
        L.append(f"entrance = {int(entrance)}")
    return "\n".join(L) + "\n"


def render_story_row(campaigns, *, jid=None, save=None) -> str:
    """One ``[[journey]]`` row for a story of your own campaigns: it begins in the first one, whose ``[journey]`` card says
    how. ``jid`` = its id, where the name of that folder won't do; ``save`` = its number in a save, for a file whose rows
    say them."""
    folders = [str(f) for f in campaigns]
    if not folders:
        raise JourneyError("a story needs the folder of at least one campaign")
    return "\n".join(["[[journey]]", *([f'id = "{_toml_str(jid)}"'] if jid else []),
                      f"campaigns = {fmt(folders)}   # how it starts: the [journey] card in {folders[0]}/campaign.toml",
                      *([f"save = {int(save)}   {SAVE_SAYS}"] if save is not None else [])]) + "\n"


def story_folders(root, campaigns) -> list:
    """The campaign folders of one story, as a row of the ``journeys.toml`` in ``root`` writes them: spelled as they are on
    the disk. Raises :class:`JourneyError` for one that has no campaign, is too far away, or is there twice."""
    root, folders = Path(root).resolve(), []
    for f in (str(f).strip().replace("\\", "/").strip("/") for f in campaigns):
        there = (root / f).resolve()
        if not f or not (there / "campaign.toml").is_file():
            raise JourneyError(f"There is no campaign in {root / f}. Make that campaign first.")
        if root not in _near(there):
            raise JourneyError(f"{f!r} is too far from {root}: the rooms of a campaign look for the journeys.toml in the two "
                               f"folders above their own campaign.")
        f = there.relative_to(root).as_posix()
        if f in folders:
            raise JourneyError(f"{f!r} is named twice.")
        folders.append(f)
    return folders


def story_row(manifest: JourneyManifest, campaigns) -> str:
    """:func:`render_story_row` for a story that the file does not have yet, under an ``id`` and a number in a save that are
    free. An older file whose stories have the places of their rows for numbers goes on like that. Raises
    :class:`JourneyError` when these campaigns can't be one."""
    folders = story_folders(manifest.root, campaigns)
    if manifest.hub_campaign in folders:
        raise JourneyError(f"{manifest.hub_campaign!r} is the hub, so it can't be a story too.")
    for f in folders:
        has = next((j for j in (*manifest.journeys, *manifest.removed) if j.card is not None and f in j.campaigns), None)
        if has:
            raise JourneyError(f"{f!r} is in the story {has.name!r} already" + (
                "." if has.held is None else ", which was taken out of the hub. Put that one back."))
    return render_story_row(folders, jid=_own_id(folders, {j.id for j in manifest.rows}), save=_next_save(manifest, folders))


def _next_save(manifest: JourneyManifest, folders) -> "int | None":
    """The number in a save for one more story, of the campaigns ``folders``: one whose record lies on none of their own flags,
    where there is one. None in an older file, where it is the place of its row. Raises :class:`JourneyError` when nothing is
    left."""
    home, stories = home_of(manifest), [j for j in manifest.rows if j.card is not None]
    if len(stories) >= _home.MAX_STORIES:
        raise JourneyError(f"This hub has given all of the {_home.MAX_STORIES} places that a save has for stories.")
    full = "The story flags in which a save would keep the place in one more story are taken. "
    if stories and not manifest.numbered:
        n = len(manifest.rows) + 1
        if n > _home.MAX_STORIES or any(_home.floor(n) <= i < KIT_STANDING_FLOOR for i in home.in_use):
            raise JourneyError(full + (
                f"Once the rows say their numbers, a story goes wherever there is room: `ff9mapkit write-numbers "
                f"{manifest.path.name}`, in the Workspace *Write the save numbers down…*." if _home.free_numbers(home.in_use) else
                "It needs a hub of its own."))
        return None
    if not home.free_saves:
        raise JourneyError(full + "It needs a hub of its own.")
    own = _flags_said(manifest.root, folders)
    return next((n for n in home.free_saves if own.isdisjoint(_home.Record(n).flags)), home.free_saves[0])


def _flags_said(root, folders) -> set:
    """The story flags that campaigns have wherever they are listed: those that their rows say, and those that are written in
    their files. One that can't be read has none: its own check says why."""
    out: set = set()
    for f in folders:
        try:
            plan = _campaign.load_campaign(_campaign_path(Path(root), f))
            uses = _campaign.flag_uses(plan, plan.root, broken=True)
        except (OSError, ValueError, KeyError, TypeError):
            continue
        out.update(i for i, who in uses.items() if plan.numbered or not all(auto for auto, _who in who))
        out.update(i for lo, hi in (plan.flag_spans if plan.numbered else ()) for i in range(lo, hi + 1))
    return out


def with_row(text: str, row: str) -> str:
    """The text of a ``journeys.toml`` with one more row at its end (:func:`story_row`, :func:`render_journey_row`)."""
    doc = Doc(text.rstrip("\n") + "\n\n" + row)
    want = tomllib.loads(doc.text)
    if "save" in want["journey"][-1]:
        _fileformat.raise_line(doc, want, "journeys")
    return edited(doc, want)


def _own_id(campaigns, taken) -> "str | None":
    """The ``id`` a story needs where the name of its first folder is ``taken``; None where that name will do."""
    name = jid = row_id({"campaigns": campaigns})
    n = 1
    while jid in taken:
        n += 1
        jid = f"{name}_{n}"
    return None if jid == name else jid


def campaigns_below(root) -> list:
    """The campaigns that a ``journeys.toml`` in ``root`` can list, as its rows write them: the folders below it that have a
    campaign.toml, at most two deep (:func:`_near`)."""
    root = Path(root)
    found = [p.parent.relative_to(root) for deep in ("*", "*/*") for p in root.glob(f"{deep}/campaign.toml")]
    return sorted((f.as_posix() for f in found if not any(part.startswith(".") for part in f.parts)), key=str.lower)


def row_id(row: dict) -> str:
    """What a ``[[journey]]`` row is called: its ``id``, or for a story without one the name of its first folder."""
    first = next(iter(row.get("campaigns") or []), "")
    return str(row.get("id") or _hub.name_token(Path(str(first)).name, fallback="STORY"))


def _row_in(text: str, jid: str, what: str) -> "tuple[Doc, dict, int]":
    """A journeys.toml's TEXT as statements and as parsed, and the place of the row called ``jid`` in it."""
    want = tomllib.loads(text)
    k = next((k for k, row in enumerate(want.get("journey", [])) if row_id(row) == jid), None)
    if k is None:
        raise JourneyError(f"no story {jid!r} to {what} in this manifest")
    return Doc(text), want, k


def _with_row(doc: Doc, want: dict, jid: str) -> str:
    try:
        return edited(doc, want)
    except ValueError as e:
        raise JourneyError(f"story {jid!r}: {e} Change it by hand.") from None


def _seed_lines(scenario, party) -> list:
    """The two ``[journey.seed]`` keys the Workspace's dialog owns, as TOML lines."""
    L = []
    if scenario is not None:
        L.append(f"scenario = {int(scenario)}        # the story beat it starts at")
    if party:
        arr = ", ".join(str(p) if isinstance(p, int) else f'"{_toml_str(p)}"' for p in party)
        L.append(f"party = [{arr}]   # who is in the party when it starts")
    return L


def _party_names(party) -> list:
    """The dialog's party as written: blanks dropped, an id kept a number."""
    return [p if isinstance(p, int) else str(p).strip() for p in (party or []) if str(p).strip()]


def render_journey_seed(*, scenario=None, party=None) -> str:
    """One ``[journey.seed]`` sub-table -- the beat + party a journey starts with, stamped when it is picked. Pure
    text; returns ``""`` when neither is set. ``party`` = character names, or a custom character's id."""
    L = _seed_lines(scenario, _party_names(party))
    return "\n".join(["[journey.seed]                       # the state it starts with", *L]) + "\n" \
        if L else ""


def render_journey_tuning(tuning) -> str:
    """Render a journey's ``[journey.tuning]`` as ``[[journey.tuning.<block>]]`` array-of-tables text (the KNOWN
    player/ability CSV blocks, in canonical order; unknown keys dropped -- they only lint-warn). Pure text;
    ``""`` when nothing is set."""
    from .battle.build import _PLAYER_CSV_KEYS
    from .editor.model import _fmt_value
    out: list = []
    for block in _PLAYER_CSV_KEYS:
        for row in (tuning.get(block) or []):
            if not isinstance(row, dict):
                continue
            out.append(f"[[journey.tuning.{block}]]")
            for key, val in row.items():
                out.append(f"{key} = {_fmt_value(val)}")
            out.append("")
    return ("\n".join(out).rstrip("\n") + "\n") if out else ""


def set_journey_tuning(text: str, jid: str, tuning) -> str:
    """Set the ``[journey.tuning]`` of the row called ``jid`` in a journeys.toml's TEXT, preserving its other rows /
    ``[journey.seed]`` / ``[[journey.link]]`` / their comments. ALL existing ``[[journey.tuning.*]]`` tables are
    REPLACED by ``tuning`` (or removed when it renders empty), so any comment that sat WITHIN the old tuning
    tables is regenerated, not retained. The new ones go where the first old one was, else to the END of the row.
    Pure text. Raises :class:`JourneyError` if no journey with that id is present."""
    from .battle.build import _PLAYER_CSV_KEYS
    doc, want, k = _row_in(text, jid, "tune")
    row, new = want["journey"][k], {b: [r for r in tuning.get(b) or [] if isinstance(r, dict)] for b in _PLAYER_CSV_KEYS}
    new = {b: rows for b, rows in new.items() if rows}
    there = doc.about("journey", "tuning", nth=k)
    at = there[0].start if there else doc.about("journey", nth=k)[-1].end
    if new and there:                                # what is said above the old tables stays above the new ones
        doc.gone |= set(range(at, there[0].end))
    for t in doc.about("journey", "tuning", nth=k):
        doc.drop(t)
    row.pop("tuning", None)
    if new:
        row["tuning"] = new
        doc.insert_table(at, render_journey_tuning(new).splitlines(), above=not there)
    return _with_row(doc, want, jid)


def set_journey_seed(text: str, jid: str, *, scenario=None, party=None) -> str:
    """Set the beat and party the row called ``jid`` starts with, in a journeys.toml's TEXT, preserving its other rows /
    sub-tables / comments. An existing ``[journey.seed]`` keeps every OTHER key it has (``flags``, ``inventory``,
    ``equipment``): this writes ``scenario`` and ``party`` only, so the dialog that calls it cannot delete what it
    does not show. The table is removed when nothing is left in it, and a new one is placed before the row's first
    sub-table, so it reads right after the row's own keys. Pure text. Raises :class:`JourneyError` if no journey
    with that id is present, or the file is laid out in a way this cannot edit."""
    doc, want, k = _row_in(text, jid, "seed")
    row, table = want["journey"][k], ("journey", "seed")
    old, new = row.pop("seed", {}), {"scenario": None if scenario is None else int(scenario), "party": _party_names(party) or None}
    seed = {key: v for key, v in {**old, **new}.items() if v is not None}
    if seed:
        row["seed"] = seed
    there = doc.about(*table, nth=k)
    if not seed:
        for t in there:
            doc.drop(t)
    elif any(t.head and t.path == table for t in there):
        for key, value in new.items():
            if old.get(key) != value:
                doc.set(table, key, value, nth=k)
    elif there and there[0].path == table:           # seed = { ... } on one line
        doc.replace(there[0], seed)
    else:
        doc.insert_table(doc.own_end(("journey",), nth=k), render_journey_seed(**new).splitlines())
    return _with_row(doc, want, jid)


class NewHub(NamedTuple):
    """The two files of a hub that is new, as text: the journeys.toml, and the room that is the hub."""
    journeys: str
    room: Path                                # where the room's file goes, from the folder of the journeys.toml
    room_text: str

    def taken(self, folder) -> "str | None":
        """What stands in the way of writing them into ``folder``, or None."""
        folder = Path(folder)
        for p in (folder / "journeys.toml", folder / self.room, (folder / self.room).parent / "campaign.toml"):
            if p.exists():
                return str(p)
        return None

    def write(self, folder, *, again=False) -> Path:
        """Write both, and return the journeys.toml. Never over a file that is there. ``again``: that one is written anew,
        and a room that is there stays as its author made it."""
        path, room = Path(folder) / "journeys.toml", Path(folder) / self.room
        there = self.taken(folder)
        if there and not (again and Path(there) in (path, room) and not (room.parent / "campaign.toml").exists()):
            raise JourneyError(f"{there} is there already. Nothing was written.")
        room.parent.mkdir(parents=True, exist_ok=True)
        if not room.exists():
            room.write_text(self.room_text, encoding="utf-8", newline="\n")
        path.write_text(self.journeys, encoding="utf-8", newline="\n")
        return path


def free_hub_id(name, root, *, game=None) -> int:
    """The field id of a new hub in the folder ``root`` whose author names none: the one its name gives
    (:func:`ff9mapkit.hub.own_id`), or the next that no campaign below ``root`` has or gets to with its next rooms, and that
    is not in the install at ``game`` (None = unknown). Raises ``ValueError`` when none is left."""
    from . import campaignbattles as _battles
    from . import deploystack
    taken = deploystack.registered_field_ids(game) if game is not None else set()
    for f in campaigns_below(root):
        try:
            plan = _campaign.load_campaign(_campaign_path(Path(root), f))
        except (OSError, ValueError, KeyError, TypeError):       # its own check says what is wrong with it
            continue
        taken |= {*range(plan.id_base, plan.id_base + _pack.BLOCK_SIZE), *(m.new_id for m in plan.rows),
                  *_battles.own_numbers(plan)}
    return _hub.own_id(name, taken)


def hub_name_for(root, stories) -> str:
    """The name of a new hub in the folder ``root`` whose author names none: after its first story, because two hubs of one
    name can't be in one game. ``stories`` = the campaign folders of each."""
    first = next(iter(stories), None)
    return f"{_story_row(Path(root), {'campaigns': first}, 0).name} Hub" if first else "World Hub"


#: What stands at the top of a new ``journeys.toml``.
_HUB_SAYS = ("YOUR STORIES AND THEIR HUB. New Game lands in the hub, and each [[journey]] row below is a choice in its menu:",
             " - a story of your own names its campaigns. The player can come back to the hub and go on with it later;",
             "   one save holds them all.",
             " - a row with an `entry` warps into a field that is installed already, from the start at every pick.",
             "Add a row for each (GUI: 'Add story...'), then deploy + point New Game at the hub. docs/JOURNEYS.md")


def new_hub(*, hub_name="World Hub", hub_id=None, borrow_bg=None, journeys=None, root=None, says=_HUB_SAYS) -> NewHub:
    """A hub for stories of your own: a ``journeys.toml`` with a ``[[journey]]`` row for each of them
    (:func:`render_story_row`) or for a slice that is installed already (:func:`render_journey_row`), and the hub itself, a
    ROOM like any other from the start. It looks like ``borrow_bg``, by default Mognet Central, the home of FF9's moogles;
    its area and its camera follow from the picture. ``hub_id`` = :func:`free_hub_id`; None is the one its name gives.
    ``journeys`` = list of ``{campaigns, id?, note?}`` or ``{id, name, entry, scenario?}``; with none there are commented
    examples to fill (in the GUI: 'Add story...'). ``root`` = the folder it is for: no story gets a number in a save whose
    record would lie on the story flags of these campaigns. ``says`` = the comment at the top, line by line. Raises
    :class:`ff9mapkit.hub.HubError` for a picture that no room can borrow."""
    from . import refarc as _refarc
    bg, area, _field = _hub.backdrop(borrow_bg or _refarc.HUB_BORROW_BG)
    spec = _hub.HubSpec(name=_hub.name_token(hub_name), id=_hub.own_id(hub_name) if hub_id is None else int(hub_id), area=area,
                        borrow_bg=bg, camera=_hub.CAMERA_FILE, narrator_model=_hub.STILTZKIN_MODEL)
    room = _hub.room_file(spec.name)
    L = [*(f"# {s}".rstrip() for s in says),
         "",
         *([_fileformat.stamp("journeys"), ""] if any("entry" not in r for r in journeys or []) else []),
         "[hub]",
         _hub.room_line(room),
         ""]
    rows = list(journeys or [])
    if rows:
        taken = {r["id"] for r in rows if r.get("id")}
        used = _flags_said(root, [f for r in rows for f in r.get("campaigns", ())]) if root is not None else set()
        saves = iter(_home.free_numbers(used))
        for r in rows:
            if "entry" in r:
                row = render_journey_row(r["id"], r.get("name", r["id"]), r["entry"], scenario=r.get("scenario"))
            else:
                jid = r.get("id") or _own_id(r["campaigns"], taken)
                taken.add(jid or row_id(r))
                if (save := next(saves, None)) is None:
                    raise JourneyError("A save has no place for that many stories.")
                row = "".join(f"# {s}\n" for s in r.get("note", ())) + render_story_row(r["campaigns"], jid=jid, save=save)
            L += [row.rstrip("\n"), ""]
    else:
        L += ["# A story of your own, in a campaign folder beside this file (or use the GUI 'Add story...'):",
              "# [[journey]]",
              '# campaigns = ["my_story"]   # how it starts: the [journey] card in my_story/campaign.toml',
              f"# save = 1   {SAVE_SAYS}",
              "#",
              "# ... or a field that is installed already:",
              "# [[journey]]",
              '# id = "dali"',
              '# name = "Dali"',
              "# entry = 4100          # the installed field New Game warps into for this story",
              "# set_scenario = 2600   # optional: seed the story beat"]
    return NewHub("\n".join(L) + "\n", room, _hub.render_hub_field_toml(spec, room=True))


# ---------------------------------------------------------------- real connectivity (the seam oracle)
# Zones / id order are an ORGANIZING convenience, never a constraint -- a custom chain can run in any order the
# author wants. So we derive how campaigns ACTUALLY connect from the real warps in each forked .eb (the seams the
# fork already records), not from zone tokens or seed-id adjacency. This tells the author where a campaign really
# hands off (which may be a non-adjacent or non-chronological sibling) without forcing the game into our pattern.
def campaign_doors(folders, plans, ways) -> dict:
    """``{folder: {other folder: [room, ...]}}``: the rooms that lead to a room of another campaign in ``folders`` by its
    own field id. That is an ordinary door between two campaigns; the deploy has nothing to rewire. A ``[[seam]]`` that
    names such a room counts as well: what leads there is script that the kit does not read. ``plans`` =
    ``{folder: CampaignPlan}``, ``ways`` = their :class:`RoomWays`."""
    owner = {m.new_id: f for f in folders if f in plans for m in plans[f].members}
    out: dict = {}
    for f in folders:
        if f not in plans:
            continue
        leads = [(room, w.dest) for room, found in ways[f].items() for w in found]
        leads += [(s.get("frm"), s.get("to_real")) for s in plans[f].seams if isinstance(s.get("to_real"), int)]
        out[f] = {}
        for room, dest in leads:
            if owner.get(dest, f) != f and room not in out[f].setdefault(owner[dest], []):
                out[f][owner[dest]].append(room)
    return out


def campaign_connectivity(folders, plans) -> dict:
    """The cross-campaign warp graph read from each forked campaign's actual ``.eb`` seams (scripted / overworld
    / portal), NOT from zones or id order. ``folders`` = the journey's campaign list; ``plans`` = a
    ``{folder: CampaignPlan}`` map (unforked folders simply absent). Returns ``{folder: {"to": {dst_folder:
    [(frm, to_real, kind), ...]}, "external": [(frm, to_real, kind), ...], "worldmap": [(frm, kind), ...]}}`` --
    where each campaign's seams land: a SIBLING campaign in this journey, an unforked real field (a leak / a
    boundary out of the journey), or the world map. A seam to a custom field id is none of those: it leads there as it
    stands (:func:`campaign_doors`). PURE over the plans."""
    owner: dict = {}                                 # real field id -> [campaigns that fork it] (a donor id MAY be
    for f in folders:                                #   forked by >1 sibling -- distinct new_ids, same real_id)
        p = plans.get(f)
        if p is None:
            continue
        for m in p.members:
            if m.real_id:
                owner.setdefault(int(m.real_id), []).append(f)
    out: dict = {}
    for f in folders:
        p = plans.get(f)
        if p is None:
            continue
        rec = {"to": {}, "external": [], "worldmap": []}
        for s in p.seams:
            frm, kind, tr = s.get("frm"), (s.get("kind") or "scripted"), s.get("to_real")
            if tr == "WORLDMAP":
                rec["worldmap"].append((frm, kind))
                continue
            try:
                tr = int(tr)
            except (TypeError, ValueError):
                continue
            if tr >= ID_LO:
                continue
            owners = owner.get(tr, [])
            siblings = [d for d in owners if d != f]
            if not owners:
                rec["external"].append((frm, tr, kind))      # lands in a field NO journey campaign forks (a leak)
            for d in siblings:                                # name EVERY sibling that forks the target (not just one)
                rec["to"].setdefault(d, []).append((frm, tr, kind))
            # owners == [f] only -> a seam back into the same campaign; not a cross-campaign edge
        out[f] = rec
    return out


def _field_list(seams, limit=4) -> str:
    """A compact, de-duplicated, sorted list of the real field ids in a seam list: ``'200,202,206 ...'``."""
    ids = sorted({t for _, t, _ in seams})
    return ",".join(str(t) for t in ids[:limit]) + (" ..." if len(ids) > limit else "")


def _kind_tag(seams) -> str:
    """The warp KIND across a seam list -- ``scripted`` (a story/cutscene Field(), maybe gated) vs ``portal`` (a
    door edge) vs mixed -- so a one-time cutscene warp isn't mistaken for a freely-walkable connection."""
    kinds = sorted({k for _, _, k in seams})
    return kinds[0] if len(kinds) == 1 else "mixed"


def connection_targets(conn_rec) -> str:
    """One-line 'dst (via 204,209 scripted); other (via 55,67 scripted)' summary of a single campaign's
    ``campaign_connectivity`` record -- the siblings its seams reach + the warp kind, for a reconcile/lint hint.
    ``''`` if it reaches no sibling."""
    if not conn_rec or not conn_rec.get("to"):
        return ""
    return "; ".join(f"{dst} (via {_field_list(seams)} {_kind_tag(seams)})"
                     for dst, seams in conn_rec["to"].items())


def render_connectivity(folders, plans, *, wired=frozenset(), conn=None, doors=None) -> "list[str]":
    """Human report lines for :func:`campaign_connectivity`: each campaign and which siblings its real seams
    reach + the warp kind, plus out-of-journey leaks (with ids), and the ordinary ``doors`` between the campaigns
    (:func:`campaign_doors`). ``wired`` = the ``(src, dst)`` campaign pairs
    actually wired (from the resolved links -- explicit + auto-derived); an edge NOT in it is flagged
    ``[NOT wired]`` (rare -- a field seam always auto-wires; a non-adjacent overworld hop may not). ``conn`` = a
    precomputed map (else computed). Only campaigns with an out-of-campaign seam are listed. ``[]`` if nothing."""
    if conn is None:
        conn = campaign_connectivity(folders, plans)
    if not conn:
        return []
    rows = []
    for f in folders:
        rec = conn.get(f)
        if rec is None:                              # not forked yet -> omit (don't pad the report)
            continue
        bits = [f"-> {dst} (door in {', '.join(rooms[:4])}{' ...' if len(rooms) > 4 else ''})"
                for dst, rooms in ((doors or {}).get(f) or {}).items()]
        for dst, seams in rec["to"].items():
            tag = "" if (f, dst) in wired else "  [NOT wired]"   # almost always wired (every field seam auto-wires)
            bits.append(f"-> {dst} (via {_field_list(seams)} {_kind_tag(seams)}){tag}")
        if rec["worldmap"]:
            bits.append(f"-> world map x{len(rec['worldmap'])}")
        if rec["external"]:                          # out-of-journey leaks: ALWAYS shown, with ids (leak-hunting)
            bits.append(f"-> {len(rec['external'])} leak(s) to unforked fields ({_field_list(rec['external'])})")
        if bits:                                     # skip a terminal campaign with no out-of-campaign seams
            rows.append(f"  {f}: " + "  ".join(bits))
    if not rows:
        return []
    return ["how the campaigns connect (the doors in your rooms, and the game's own warps that a forked room brings "
            "along, which the deploy rewires):"] + rows


def render_journey_plan(manifest: JourneyManifest) -> str:
    """A human-readable view of the assembled namespace: each journey, its entry global id + hub seed, and (for
    a multi-campaign arc) its campaigns' id bands + flag windows + resolved cross-campaign links. Backs the
    `lint-journey --graph` / `assemble-journey` dry-run output. Tolerant of an un-resolvable manifest (prints
    what it can)."""
    out = [f"hub file: {manifest.path.name}  ({len(manifest.journeys)} stor{'y' if len(manifest.journeys) == 1 else 'ies'})"]
    if manifest.hub:
        out.append(f"  hub: {manifest.hub.get('name', '?')} (field {manifest.hub.get('id', '?')})")
    out.append("")
    try:
        plans = load_campaign_plans(manifest)
    except JourneyError as e:
        return "\n".join(out) + f"\n!! cannot resolve campaigns: {e}\n"
    _plain = {f: p for f, (p, _) in plans.items()}   # {folder: CampaignPlan} for campaign_connectivity
    ways = RoomWays(_plain)
    jflags = manifest_flag_names(manifest)
    home = Home(manifest, plans)
    for j in manifest.journeys:
        try:
            rj = resolve_journey(j, plans, manifest)
        except JourneyError as e:
            out.append(f"* {j.name}  [{j.id}]  !! cannot resolve: {e}")
            continue
        starts = starts_with(j, plans, jflags)
        seed = f"  starts with: {starts}" if starts else ""
        if j.card is not None:
            seed += "  (goes on where the player left it)" if _story(j, plans).resume else "  (from the beginning at every pick)"
        if j.is_bare:
            out.append(f"* {j.name}  [{j.id}]  -> field {rj.entry_id}  (bare single-field){seed}")
            continue
        out.append(f"* {j.name}  [{j.id}]  -> entry field {rj.entry_id}{seed}")
        if j.card is not None and home.hub is not None:
            back, end = home.ways_home(j)
            out.append(f"    back to the hub from: {', '.join(back) or 'nowhere yet'}   finished in: "
                       f"{', '.join(end) or 'no room yet'}")
        for folder in j.campaigns:
            ids = rj.campaign_ids[folder]
            rng = f"{min(ids)}..{max(ids)}" if ids else "(empty)"
            flags = ", ".join(f"{lo}..{hi}" for lo, hi in home.spans[folder]) or "none"
            out.append(f"    [{folder:<16}] ids {rng} ({len(ids)} fields)   flags {flags} (K={_plain[folder].flags_per_field})")
        rows = {(lk.src_campaign, lk.src_field): _dead_link(lk, plans) for lk in j.links}
        links = [d for d in rj.links if not rows.get((d["src_campaign"], d["src_field"]))]
        n_override = sum((d["src_campaign"], d["src_field"]) in rows for d in links)
        n_auto = len(links) - n_override
        doors = campaign_doors(j.campaigns, _plain, ways)
        if links:
            out.append(f"    links: {len(links)} cross-campaign warp(s) wired"
                       + (f" ({n_override} override + {n_auto} auto from .eb seams)" if n_override else
                          f" (all auto-derived from the real .eb seams -- no link rows)") + "; graph below")
        elif len(j.campaigns) > 1 and not any(doors.values()):
            out.append("    links: none -- nothing leads from one campaign to another yet")
        conn = campaign_connectivity(j.campaigns, _plain)        # the real warp graph, computed once per journey
        wired = {(d["src_campaign"], d["dst_campaign"]) for d in links}      # explicit + auto-derived
        # the REAL connectivity: the rooms' doors + each campaign's .eb seams (zones/id order are a convenience, not a rule)
        for line in render_connectivity(j.campaigns, _plain, wired=wired, conn=conn, doors=doors):
            out.append("    " + line)
        out.append("")
    if town := manifest.hub_campaign:
        ids, names = [m.new_id for m in _plain[town].members], [m.name for m in _plain[town].members]
        flags = ", ".join(f"{lo}..{hi}" for lo, hi in home.spans[town]) or "none"
        out += [f"* the hub is the campaign {town!r}: {', '.join(names)}. The stories lead back to {_plain[town].entry_name}.",
                f"    [{town:<16}] ids {min(ids)}..{max(ids)} ({len(ids)} fields)   flags {flags} "
                f"(K={_plain[town].flags_per_field})", ""]
    if manifest.removed:
        out.append(f"TAKEN OUT (their rows stay in {manifest.path.name}): " + ", ".join(j.id for j in manifest.removed))
    return "\n".join(out).rstrip() + "\n"


# ---------------------------------------------------------------- the deploy plan (the in-game step's brain)
@dataclass
class CampaignDeployStep:
    """One campaign's deploy parameters within a journey: WHERE it installs (its own stacked ``mod_folder``,
    from its campaign.toml), its id band, and the journey-assigned disjoint ``flag_base`` (passed to
    ``build_campaign(flag_base=)`` so its bits don't clobber a sibling campaign's). Each campaign needs its
    OWN folder -- ``deploy_campaign`` WHOLESALE-replaces a folder, so two campaigns sharing one would clobber."""
    folder: str
    campaign_path: Path
    mod_folder: str
    id_lo: int
    id_hi: int
    flag_base: "int | None"              # None = the campaign's rows say their rooms' story flags themselves
    members: int
    seed_blocks: "dict | None" = None    # the MOD-WIDE New Game files (inventory / equipment / [tuning]) of the journeys
    #                                      that start here (entry campaign only; build_campaign seed_blocks=)
    is_entry: bool = False               # a journey starts in this campaign
    start: "_start.Start | None" = None  # the starting state its first room sets ONCE: only with New Game straight into
    #                                      that room (build_campaign journey_start=). Otherwise the hub's pick sets it.
    joined: "Joined | None" = field(default=None, compare=False, repr=False)   # what the journey adds to its files
    #                                      (build_campaign / deploy_campaign joined=)
    adopt: bool = False                  # New Game goes straight into the first room of its STORY, with the hub beside
    #                                      it: the room counts the story as picked (build_campaign adopt=)
    is_hub: bool = False                 # the campaign is the hub (JourneyManifest.hub_campaign)


@dataclass
class LinkRewrite:
    """A cross-campaign hand-off realized as a byte-patch on the boundary member's deployed ``.eb`` (every
    language copy). ``mode`` picks how:
      * ``field_remap`` -- rewrite ``Field(seam.to_real)`` -> ``dst_id`` in place (``remap``;
        ``content.verbatim.remap_fields``, length-preserving). For a scripted/portal seam.
      * ``worldmap_inject`` -- body-replace the boundary's walk-out region handler (the one running
        ``WorldMap(loc)``) with a ``Field(dst_id)`` warp, reusing its existing map-edge zone (the elided
        world-map leg). ``dst_entrance`` = the arrival entrance set on the warp.
      * ``none`` -- not auto-wirable (no onward seam / ambiguous); ``retargetable`` is False."""
    src_campaign: str
    src_field: str
    src_id: int
    src_mod_folder: str
    eb_name: str                 # "EVT_<the room's [field] name>" -- the deployed .eb to patch (every lang copy)
    mode: str                    # "field_remap" | "worldmap_inject" | "none"
    remap: dict                  # {seam_to_real: dst_id}  (field_remap only; empty otherwise)
    dst_campaign: str
    dst_field: str
    dst_id: int
    dst_entrance: int
    seam_kinds: list
    retargetable: bool
    note: str = ""


@dataclass
class JourneyDeployPlan:
    """The whole manifest's in-game deploy, derived offline: each multi-campaign journey's campaign steps +
    link rewrites, the bare journeys (already-deployed -- the hub just points at them), the hub field id (New
    Game's target), and any mod-folder clobber conflict. Consumed by ``tools/deploy_journey.py``."""
    hub_field_id: "int | None"
    campaign_steps: list         # [CampaignDeployStep]  (deduped across journeys, by folder)
    links: list                  # [LinkRewrite]
    bare_entries: list           # [(journey_id, name, entry_id)]
    folder_conflicts: list       # [(mod_folder, folder_a, folder_b)] -- a wholesale-replace clobber
    entry_field_id: "int | None" = None   # the resolved opening entry id IF the manifest has exactly ONE
    #                                        journey (else None) -- the "New Game -> straight into the opening,
    #                                        no hub menu" target (deploy_journey.py --newgame entry)
    starts: dict = field(default_factory=dict)   # {journey id: its starting state in words}; only the ones that have one
    hub_folder: "str | None" = None       # the DEDICATED mod folder the hub field + the New-Game override deploy
    #                                        into (FF9CustomMap-<hub token>) -- a journey-OWNED folder the user
    #                                        stacks HIGHEST, NOT the ambient deploy-time highest (which a journey
    #                                        re-stack/band-collision may drop) and NOT a campaign folder (whose
    #                                        wholesale re-deploy would wipe the override).
    hub_token: str = ""                   # the hub's name as its files have it (EVT_<token>), and
    hub_at: str = ""                      # where its id and name are written (JourneyManifest.hub_at)

    @property
    def folders(self) -> list:
        """The journey's mod folders as they have to stand in the game's mod list: the hub's first."""
        return [f for f in dict.fromkeys((self.hub_folder, *(s.mod_folder for s in self.campaign_steps))) if f]

    @property
    def town(self) -> "CampaignDeployStep | None":
        """The step of the campaign that is the hub. None = the hub is one room, which has a step of its own."""
        return next((s for s in self.campaign_steps if s.is_hub), None)


def seed_to_field_blocks(seed: "JourneySeed | None") -> dict:
    """The part of a ``[journey.seed]`` that is NOT story state: ``inventory`` / ``equipment``, as the
    ``start_inventory`` / ``equipment`` blocks a field build already turns into the MOD-WIDE New Game CSVs
    (`InitialItems`/`DefaultEquipment`, read once at New Game, SHARED across a hub's journeys -- so they suit a hub with
    one journey; give per-journey items with an ``[[on_entry]]`` in the first room). ``{}`` when the seed has neither.
    Its story, flags and party are :func:`starting_state`: the hub's pick sets those."""
    if seed is None:
        return {}
    blocks: dict = {}
    inv = seed.raw.get("start_inventory", seed.raw.get("inventory"))
    if inv is not None:
        blocks["start_inventory"] = inv if isinstance(inv, dict) else {"items": inv}
    if seed.raw.get("equipment") is not None:
        blocks["equipment"] = seed.raw["equipment"]
    return blocks


def tuning_to_field_blocks(tuning: dict) -> dict:
    """Translate a journey's ``[journey.tuning]`` into the mod-GLOBAL player/ability CSV blocks the FIELD build
    already emits -- the SAME keys a field.toml carries (``battle_action`` .. ``ability_feature``), so they ride
    the proven seed -> entry-member -> field-emitter channel with NO new emitter. Returns ``{"player_csv":
    {block: rows}}`` for the KNOWN blocks present, or ``{}`` (empty tuning / only unknown keys -- those are a
    lint warning). :func:`apply_seed_blocks` merges the ``player_csv`` bundle onto the entry member's raw."""
    from .battle.build import _PLAYER_CSV_KEYS                # the canonical block list (don't re-enumerate)
    blocks = {k: list(tuning[k]) for k in _PLAYER_CSV_KEYS if tuning.get(k)}
    return {"player_csv": blocks} if blocks else {}


def _new_game_blocks(j: Journey) -> dict:
    """``{what the author wrote: its value}`` for everything of ``j`` that lands in the mod-wide New Game files."""
    out = {f"[journey.seed] {k}": v for k, v in seed_to_field_blocks(j.seed).items()}
    out.update({f"[journey.tuning] {k}": v for k, v in tuning_to_field_blocks(j.tuning).get("player_csv", {}).items()})
    return out


def _fill_blocks(have: dict, more: dict) -> dict:
    """``have`` plus the blocks of ``more`` it lacks. Two journeys can start in one campaign, and each New Game file
    exists once: the first journey's block stands (:func:`lint_manifest` says so when they differ), and a file only the
    second one writes is not dropped."""
    out = {k: dict(v) if k == "player_csv" else v for k, v in have.items()}
    for k, v in more.items():
        if k == "player_csv":
            out[k] = {**v, **out.get(k, {})}
        else:
            out.setdefault(k, v)
    return out


def _confirmed_no_walkout(src_dir, member_name: str) -> bool:
    """True ONLY when we can POSITIVELY confirm a boundary member's forked ``.eb`` has NO tag-2 WorldMap
    walk-out region -- i.e. its ``overworld`` seam is a VEHICLE/airship nav-menu or a scripted WorldMap call
    (the ``WorldMap`` op lives in a menu/cutscene func, not a tread exit) rather than a walk-off-the-edge zone
    :func:`apply_link_rewrites` could body-replace. :func:`_seam_remap` uses it to avoid planning a
    ``worldmap_inject`` that can't apply -- the hard deploy-abort the Hilda Garde / Blue Narciss boundaries hit.
    Reads the member's offline ``verbatim_eb.bin`` (the same bytecode that deploys; tag-2 presence is
    structural, unaffected by the field_remap literal patches). Undeterminable -- no ``src_dir``, no verbatim
    ``.eb`` (a non-verbatim member), or a parse error -> ``False``, so the classifier keeps its legacy
    worldmap_inject behavior and never NEWLY suppresses a wiring it can't disprove."""
    if src_dir is None:
        return False
    binp = Path(src_dir) / member_name / f"{member_name}.verbatim_eb.bin"
    if not binp.is_file():
        return False
    try:
        return not _worldmap_region_funcs(binp.read_bytes())
    except Exception:                             # noqa: BLE001 -- any .eb parse failure -> legacy-safe (don't suppress)
        return False


def _eb_name(plans: dict, folder: str, field_id: int) -> str:
    """The built script a link patches: ``EVT_<name>`` of the campaign's room with this id."""
    plan, cdir = plans[folder]
    room = next(m for m in plan.members if m.new_id == field_id)
    return f"EVT_{_campaign.built_name(cdir, room)}"


def _seam_remap(src_plan: "_campaign.CampaignPlan", member_name: str, dst_id: int, *,
                dst_reals=frozenset(), src_dir=None) -> dict:
    """Resolve a boundary member's onward seam into the cross-campaign link MODE. Returns a dict
    ``{mode, remap, kinds, retargetable, note}``. ``dst_reals`` = the REAL field ids that ARE the next campaign
    (its members' donor ids); supplying it lets a door straight INTO the next campaign be told apart from an
    incidental in-zone door. Order:
      * ``field_remap`` (PRECISE) -- the member has a ``Field()`` door whose target is in ``dst_reals`` (a real
        warp straight into the next campaign, e.g. a dungeon mouth -> the next field): patch that door to
        ``dst_id`` (``content.verbatim.remap_fields``). Beats the overworld -- the real door is the exact boundary.
      * ``worldmap_inject`` -- NO door into the next campaign, but an OVERWORLD seam WITH a real tag-2 walk-out
        region (a zone's world-map exit): the boundary leaves to the world map, so body-REPLACE its walk-out
        region with a ``Field(dst_id)`` warp (``apply_link_rewrites``). This is the cross-zone boundary for a
        world-connected chain, and is NOT shadowed by the member's incidental in-zone ``Field()`` doors (the
        dali/south_gate fix). A VEHICLE/airship overworld seam (a nav-menu WorldMap op, no tag-2 walk-out region
        -- Hilda Garde, Blue Narciss) is EXCLUDED here (:func:`_confirmed_no_walkout`): there is no region to
        body-replace, so it falls through rather than planning an inject that hard-aborts the deploy.
      * ``field_remap`` (REPURPOSE) -- no overworld and exactly ONE out-of-chain ``Field()`` door (not into the
        next campaign): repurpose it to ``dst_id`` (the lone-onward-door heuristic).
      * ``none`` -- no onward seam, or several ``Field()`` doors and no overworld (ambiguous): not auto-wired.

    NB (in-game-UNVERIFIED): the worldmap_inject-over-in-zone-doors path is a deploy-side change -- it matches the
    real game (you leave a zone via the world map) and preserves the proven Ice Cavern cases (entrance = pure
    overworld -> inject; internal exit = a lone ``Field()`` -> remap), but a both-seams boundary's wiring should
    be confirmed in a playtest (``apply_link_rewrites`` reports found=False if no walk-out region matches)."""
    seams = _member_seams(src_plan, member_name)
    kinds = sorted({s.get("kind") for s in seams if s.get("kind")})
    targets = sorted({s["to_real"] for s in seams if isinstance(s.get("to_real"), int)})
    into_next = [t for t in targets if t in dst_reals]
    if into_next:                                # a real door straight into the next campaign -> PRECISE boundary
        return {"mode": "field_remap", "remap": {into_next[0]: dst_id}, "kinds": kinds, "retargetable": True,
                "note": "" if len(into_next) == 1 else f"{len(into_next)} doors into the next campaign "
                        f"{into_next}; took the first"}
    if "overworld" in kinds and not _confirmed_no_walkout(src_dir, member_name):
        return {"mode": "worldmap_inject", "remap": {}, "kinds": kinds, "retargetable": True,   # world-map exit IS it
                "note": "overworld exit -- body-replace the walk-out region with Field(dst) (elided world leg)"
                        + (f"; ignores {len(targets)} in-zone Field() door(s) {targets}" if targets else "")}
    # An overworld seam whose WorldMap op has NO tag-2 walk-out region is a VEHICLE/airship nav-menu or a
    # scripted WorldMap call (the op lives in a menu/cutscene func, not a tread exit) -- there is no region for
    # apply_link_rewrites to body-replace, so DON'T plan a worldmap_inject that can't apply (it hard-aborts the
    # deploy -- the Hilda Garde / Blue Narciss boundaries). Fall through to a real Field() door; a vehicle has
    # none, so it lands on the vehicle-overworld 'none' below.
    if len(targets) == 1:                         # a lone out-of-chain Field() door -> repurpose it to the next
        return {"mode": "field_remap", "remap": {targets[0]: dst_id}, "kinds": kinds,
                "retargetable": True, "note": ""}
    if len(targets) > 1:
        return {"mode": "none", "remap": {}, "kinds": kinds, "retargetable": False,
                "note": f"{len(targets)} Field() seam targets {targets} -- ambiguous; pick a "
                        f"single-onward-seam boundary member, or split the boundary"}
    if "overworld" in kinds:                      # vehicle/menu overworld, no field door -> not auto-wirable
        return {"mode": "none", "remap": {}, "kinds": kinds, "retargetable": False,
                "note": "overworld exit is a vehicle/airship nav-menu (no tag-2 walk-out region to convert) -- "
                        "not auto-wirable; reach the next arc via the World Hub or a [[journey.link]] from another room"}
    return {"mode": "none", "remap": {}, "kinds": kinds, "retargetable": False,
            "note": "no onward seam on the boundary member -- nothing to retarget into the next campaign"}


def build_deploy_plan(manifest: JourneyManifest, *, newgame: str = "none") -> JourneyDeployPlan:
    """Resolve the whole manifest into its in-game deploy plan (PURE over the manifest + campaign plans; no
    game install). Lint first (:func:`lint_manifest`) -- this assumes a clean manifest. Each multi-campaign
    journey contributes its campaigns (each at its disjoint flag window, into its own mod folder) + link
    rewrites; bare journeys are recorded as already-deployed hub targets.

    ``newgame`` = where New Game is to land (``none`` | ``hub`` | ``entry``). Only ``entry`` changes the plan: New Game
    then never passes the hub, so the one journey's first room carries its starting state itself."""
    plans = load_campaign_plans(manifest)
    plain = {f: p for f, (p, _dir) in plans.items()}
    ways, home = RoomWays(plain), Home(manifest, plans)
    jflags = home.flag_names
    steps, links, bare = [], [], []
    conflicts = [(mod, folders[0], other) for mod, folders in shared_folders(manifest, plans).items() for other in folders[1:]]
    starts: dict = {}                            # journey id -> its starting state in words
    done_folders: set = set()                    # campaign folders already turned into a step (dedup)
    entry_ids: list = []                         # each journey's resolved entry id (for the single-journey case)
    for j in manifest.journeys:
        start = starting_state(j, plans, jflags)[0]
        if j.card is None and not start.is_empty:    # a story's first room sets it, whichever way the player gets there
            starts[j.id] = starts_with(j, plans, jflags)
        if j.is_bare:
            bare.append((j.id, j.name, int(j.entry.field)))
            entry_ids.append(int(j.entry.field))
            continue
        rj = resolve_journey(j, plans, manifest)
        entry_ids.append(rj.entry_id)
        for folder in j.campaigns:
            plan, _ = plans[folder]
            if folder not in done_folders:
                ids = rj.campaign_ids[folder]
                lo = rj.flag_windows.get(folder, (None,))[0]
                steps.append(CampaignDeployStep(
                    folder=folder, campaign_path=_campaign_path(manifest.root, folder),
                    mod_folder=plan.mod_folder, id_lo=min(ids), id_hi=max(ids), flag_base=lo,
                    members=len(ids),
                    joined=Joined(manifest, folder, plans=plain, ways=ways, home=home)))
                done_folders.add(folder)
        first = next(s for s in steps if s.folder == j.entry.campaign)      # EVERY journey's, a shared campaign's too
        first.is_entry, straight = True, newgame == "entry" and len(manifest.journeys) == 1
        by_the_hub = home.own_things and j.card is not None and not straight     # it gives the bag and the gear when the story begins
        first.seed_blocks = _fill_blocks(first.seed_blocks or {}, {**({} if by_the_hub else seed_to_field_blocks(j.seed)),
                                                                   **tuning_to_field_blocks(j.tuning)}) or None
        if straight:
            if j.card is not None:
                first.adopt = True
            elif not start.is_empty:
                first.start = start
        # BATCH the field_remap links by source member: many cross-campaign warps land on ONE member's .eb
        # (a cutscene hub like at_sln retargets ~14 Field()s), so merge them into a SINGLE multi-entry remap --
        # one .eb patch + one backup per member (no per-link read-after-write accumulation). worldmap_inject
        # links stay per-link (each body-replaces a distinct region).
        field_groups: dict = {}                      # (src_campaign, src_field) -> merged remap (insertion-ordered)
        for lk in rj.links:
            src_plan = plans[lk["src_campaign"]][0]
            dst_plan = plans[lk["dst_campaign"]][0]
            # the arrival member's DONOR id -> a boundary door that lands there is the precise cross-zone warp
            dst_real = next((m.real_id for m in dst_plan.members if m.new_id == lk["dst_id"]), None)
            sr = _seam_remap(src_plan, lk["src_field"], lk["dst_id"],
                             dst_reals=frozenset({dst_real}) if dst_real else frozenset(),
                             src_dir=plans[lk["src_campaign"]][1])
            if sr["mode"] == "field_remap" and sr["remap"]:
                src = (lk["src_campaign"], lk["src_field"])   # BOTH: two campaigns may each have an ENTRANCE
                g = field_groups.get(src)
                if g is None:
                    g = field_groups[src] = {"remap": {}, "lk": lk, "src_plan": src_plan,
                                             "kinds": set(), "dsts": []}
                g["remap"].update(sr["remap"])           # merge {to_real: dst_id}; distinct to_reals never collide
                g["kinds"].update(sr["kinds"])
                g["dsts"].append(lk["dst_campaign"])
            else:                                        # worldmap_inject / none -> one LinkRewrite per link
                links.append(LinkRewrite(
                    src_campaign=lk["src_campaign"], src_field=lk["src_field"], src_id=lk["src_id"],
                    src_mod_folder=src_plan.mod_folder, eb_name=_eb_name(plans, lk["src_campaign"], lk["src_id"]),
                    mode=sr["mode"], remap=sr["remap"],
                    dst_campaign=lk["dst_campaign"], dst_field=str(lk["dst_field"]), dst_id=lk["dst_id"],
                    dst_entrance=int(lk.get("dst_entrance", 0)),
                    seam_kinds=sr["kinds"], retargetable=sr["retargetable"], note=sr["note"]))
        for (_sc, sf), g in field_groups.items():        # one merged field_remap LinkRewrite per source member
            lk, n = g["lk"], len(g["remap"])
            dcs = sorted(set(g["dsts"]))
            links.append(LinkRewrite(
                src_campaign=lk["src_campaign"], src_field=sf, src_id=lk["src_id"],
                src_mod_folder=g["src_plan"].mod_folder, eb_name=_eb_name(plans, lk["src_campaign"], lk["src_id"]),
                mode="field_remap", remap=dict(g["remap"]),
                dst_campaign=dcs[0] if len(dcs) == 1 else f"{len(dcs)} campaigns",
                dst_field=f"{n} warp(s)" if n > 1 else str(lk["dst_field"]), dst_id=lk["dst_id"],
                dst_entrance=0, seam_kinds=sorted(g["kinds"]), retargetable=True,
                note=f"{n} cross-campaign warp(s) -> {', '.join(dcs)}"))
    if town := manifest.hub_campaign:
        plan = plans[town][0]
        ids = [m.new_id for m in plan.members]
        steps.append(CampaignDeployStep(
            folder=town, campaign_path=_campaign_path(manifest.root, town), mod_folder=plan.mod_folder, id_lo=min(ids),
            id_hi=max(ids), flag_base=None, members=len(ids), is_hub=True,
            joined=Joined(manifest, town, plans=plain, ways=ways, home=home)))
    hub_id = int(manifest.hub["id"]) if manifest.hub.get("id") is not None else None
    single_entry = entry_ids[0] if len(manifest.journeys) == 1 else None    # "straight into the opening" target
    return JourneyDeployPlan(hub_field_id=hub_id, campaign_steps=steps, links=links, bare_entries=bare,
                             folder_conflicts=conflicts, entry_field_id=single_entry,
                             hub_folder=hub_folder(manifest, {s.mod_folder for s in steps}), starts=starts,
                             hub_token=_hub.name_token(manifest.hub.get("name", "hub")), hub_at=manifest.hub_at)


def hub_folder(manifest: JourneyManifest, campaigns) -> "str | None":
    """The mod folder that a deploy gives the hub and its New Game entry: one of their own, and never one of the
    ``campaigns``' folders, which the next deploy replaces whole. None for a file without a hub. A hub that is a campaign
    has that one's folder, and a deploy puts the New Game entry back into it."""
    from . import hub as _hub
    if manifest.hub.get("id") is None:
        return None
    if manifest.hub_campaign and (plan := _readable_plans(manifest).get(manifest.hub_campaign)):
        return plan.mod_folder
    base = f"FF9CustomMap-{_hub.name_token(manifest.hub.get('name', 'hub')).lower()}"
    name, i = base, 1
    while name in campaigns:                     # a loop: the second choice can be taken too
        name = f"{base}-hub{'' if i == 1 else i}"
        i += 1
    return name


# ---- pre-flight collision sweep (the "remove these stale folders" report, before any install) ----

@dataclass
class JourneyCollisions:
    """Does this journey's FINAL set of registrations clash with the live ``Memoria.ini`` ``FolderNames`` stack?
    Computed BEFORE any install (``EventDB`` is GLOBAL across folders -- a shared id loads the wrong ``.eb`` ->
    black screen; CLAUDE.md §3).

    ``external_*`` collide with a folder that is NOT part of this journey -- the real BLOCKER (an unrelated mod on the
    same band, or an old deploy under other names). ``same`` are the journey's very rooms in such a folder
    (:func:`ff9mapkit.deploystack.same_rooms`), which only block when the game would show that folder's copies.
    ``stale_own`` are this journey's OWN folders that still hold a PRIOR deploy whose ids overlap a SIBLING's
    final band -- harmless (each is wholesale-replaced on deploy), but they would trip ``deploy_campaign``'s
    per-folder id check mid-install, which is exactly why ``deploy_journey`` relaxes THAT one check
    (``--allow-id-collision``) once this external sweep comes back clean."""
    external_ids: tuple = ()      # (id, my_folder, my_name, other_folder, other_kind, other_name)
    external_names: tuple = ()    # (kind, name, my_folder, other_folder)
    stale_own: tuple = ()         # (folder, (overlapping_ids, ...))
    external_folders: tuple = ()  # the distinct external folders that collide (the "remove these" headline)
    shared_blocks: tuple = ()     # (block, (mod_folder, ...)) -- text blocks shipped by >1 of THIS journey's campaigns
    same: tuple = ()              # (my_folder, deploystack.SameRooms)
    fix: str = ""                 # what to change about external_* (other_numbers)
    renamed: str = ""             # what one of external_ids may be as well (deploystack.renamed_hint)

    @property
    def has_blockers(self) -> bool:
        """SHARED TEXT BLOCKS BELONG HERE. A mesID is served by exactly ONE folder's field/<block>.mes across
        the stacked FolderNames, so two of this journey's campaigns shipping the same block means the loser's
        dialogue is silently replaced by the winner's -- the text-shadow trap, and a blocker by any reasonable
        reading. It was computed and rendered (render_collision_report) but left out of the predicate that
        decides whether to STOP, so the report said "collision" and the deploy proceeded."""
        from .deploystack import same_rooms_hide_us
        return bool(self.external_ids or self.external_names or self.shared_blocks
                    or same_rooms_hide_us(s for _mine, s in self.same))


def _journey_registrations(plan, *, dists=None, hub_name=None):
    """This journey's FINAL registrations: ``{id: (mod_folder, kind, name, earlier name, ...)}``, ``{eb_name:
    mod_folder}``, ``{scene_name: mod_folder}``. Reads the built dists when given (authoritative, incl. FBG scene names),
    else derives ids + ``EVT_<name>`` names straight from each campaign's files (no build -- the dry-run path).
    ``hub_name`` (the ``[hub] name``) adds the hub's own ``EVT_<token>`` to the name axis -- a BG-borrow hub
    ships its ``.eb`` but NO novel FBG scene dir (it points at the borrowed real art), so EVT is its only own
    name."""
    from . import campaignbattles as _battles
    from . import deploystack as _DS
    ids: dict = {}
    eb: dict = {}
    scene: dict = {}
    for s in plan.campaign_steps:
        d = (dists or {}).get(s.folder)
        if d is not None:                                  # authoritative: read what was actually built
            d = Path(d)
            for i, who in _DS.rooms_at(d).items():
                ids[i] = (s.mod_folder, *who)
            for nm in _DS.eb_names_at(d):
                eb[nm] = s.mod_folder
            for nm in _DS.scene_names_at(d):
                scene[nm] = s.mod_folder
        else:                                              # cheap pre-build derivation (ids + EVT names)
            cp = _campaign.load_campaign(s.campaign_path)
            for m in cp.members:
                nm = _campaign.built_name(Path(s.campaign_path).parent, m)
                ids[m.new_id], eb[f"EVT_{nm}"] = (s.mod_folder, "FieldScene", nm, *m.was), s.mod_folder
            for n, nm in _battles.numbers(cp).items():
                ids[n], eb[f"EVT_BATTLE_{nm}"] = (s.mod_folder, "BattleScene", nm), s.mod_folder
    if plan.hub_field_id is not None and plan.hub_folder:   # the hub registers its own id (+ EVT name) too
        ids.setdefault(int(plan.hub_field_id), (plan.hub_folder, "FieldScene",
                                                _hub.name_token(hub_name) if hub_name else "hub"))
        if hub_name:
            eb.setdefault(f"EVT_{_hub.name_token(hub_name)}", plan.hub_folder)
    return ids, eb, scene


def other_numbers(plan, ids, names) -> str:
    """What to change when another mod folder has something else on these ``ids`` and file ``names`` of the journey. The
    hub's stand in one file, and so do a battle's; a campaign's rooms are moved together, and that would not help the hub."""
    from .campaignbattles import numbers
    ids, names, todo = set(ids), set(names), []
    for n, name in {n: name for s in plan.campaign_steps for n, name in numbers(_campaign.load_campaign(s.campaign_path)).items()
                    }.items() if ids or names else ():
        if hit := [key for key, at in (("scene_id", n in ids), ("scene_name", f"EVT_BATTLE_{name}" in names)) if at]:
            todo.append(f"give battle {name} another {' and another '.join(hit)} in its battle.toml"
                        + (", and the rooms that start it the new number" if n in ids else ""))
        ids, names = ids - {n}, names - {f"EVT_BATTLE_{name}"}
    hub_id, hubs = plan.hub_field_id, {n for n in names if re.fullmatch(rf"(EVT|FBG_N\d+)_{re.escape(plan.hub_token)}", n)}
    if plan.town:                                           # its rooms are moved together, like any campaign's
        hub_id, hubs = None, set()
    own = [what for what, hit in (("id", hub_id in ids), ("name", hubs)) if hit]
    todo += [f"give the hub another {' and another '.join(own)}, under {plan.hub_at}"] if own else []
    if ids - {hub_id} or names - hubs:
        todo.append("give this story's campaign other ids and names (`ff9mapkit reid`)")
    return ", and ".join(todo)


def shared_text_blocks(campaign_steps, dists) -> list:
    """Text blocks (dialogue mesIDs) shipped by MORE THAN ONE of a journey's campaign dists. Each such block
    COLLIDES when the folders stack: the engine serves ONE folder's ``field/<block>.mes`` for every field that
    references that block, so the lower-priority campaigns' fields render the WRONG text (this bit a verbatim
    [[logic_edit]] dialogue rewrite -- it built into the right folder but a sibling campaign on the same block
    won the stack). Computed from the BUILT dists (``{folder: dist_dir}``), so it's independent of the
    ``Memoria.ini`` ``FolderNames`` order -- which is exactly why a per-folder / live-stack shadow check misses it.
    Returns ``[(block, (mod_folder, ...)), ...]`` sorted by block (``[]`` => disjoint, all clear)."""
    from . import deploystack as _DS
    from .config import LANGS as _LANGS
    block_folders: dict = {}
    for s in campaign_steps:
        d = (dists or {}).get(s.folder)
        if d is None:
            continue
        blocks = set().union(*(_DS.blocks_at(d, L) for L in _LANGS))
        for b in blocks:
            block_folders.setdefault(int(b), set()).add(s.mod_folder)
    return [(b, tuple(sorted(fs))) for b, fs in sorted(block_folders.items()) if len(fs) > 1]


def preflight_collisions(plan, game_dir, *, dists=None, hub_name=None, one_folder=None, order=None) -> JourneyCollisions:
    """Sweep this journey's FINAL ids/names against the live ``Memoria.ini`` ``FolderNames`` stack BEFORE any
    install. Folders this journey OWNS are excluded from the blocker set (each is wholesale-replaced); a FOREIGN
    folder with something else on one of its ids or names is the real blocker. Read-only -- touches no game files.
    Pass ``dists`` (``{folder: dist_dir}``) after the offline build for an authoritative pass (FBG names too),
    and ``hub_name`` (the ``[hub] name``) to also sweep the hub's ``EVT_<token>`` vs foreign folders.
    ``one_folder`` = the folder that the whole journey is merged into: then that one alone is its own. ``order`` = the
    mod list as the deploy will leave it, when that is another one than the game's now."""
    from . import deploystack as _DS
    game_dir = Path(game_dir)
    if order is None:
        ini = game_dir / "Memoria.ini"
        order = _DS.parse_folder_names(ini.read_text(encoding="utf-8", errors="ignore")) if ini.is_file() else []
    want_ids, *want_files = _journey_registrations(plan, dists=dists, hub_name=hub_name)
    if one_folder:
        want_ids = {i: (one_folder, *who) for i, (_f, *who) in want_ids.items()}
        want_files = [dict.fromkeys(names, one_folder) for names in want_files]
    own = {one_folder} if one_folder else {s.mod_folder for s in plan.campaign_steps} | {plan.hub_folder} - {None}
    others = [f for f in order if f.lower() not in {o.lower() for o in own}]        # only FOREIGN folders are blockers
    ext_ids: list = []
    ext_names: list = []
    same: list = []
    renamed = ""
    for mf in dict.fromkeys(f for f, *_who in want_ids.values()):
        ids = {i: tuple(who) for i, (f, *who) in want_ids.items() if f == mf}
        eb, scene = ({nm for nm, f in names.items() if f == mf} for names in want_files)
        here = [s for s in _DS.same_rooms(game_dir, mf, ids, order) if s.other_folder in others]
        same += [(mf, s) for s in here]
        hits = [c for c in _DS.check_id_collisions(game_dir, mf, ids, order, same=here) if c.other_folder in others]
        ext_ids += [(c.field_id, mf, ids[c.field_id][1], c.other_folder, c.other_kind, c.other_name) for c in hits]
        renamed = renamed or _DS.renamed_hint([c for c in hits if c.field_id != plan.hub_field_id], ids)
        ext_names += [(c.kind, c.name, mf, c.other_folder)
                      for c in _DS.check_name_collisions(game_dir, mf, eb, scene, order, same=here)
                      if c.other_folder in others]
    ext_folders = {row[3] for row in (*ext_ids, *ext_names)}
    # informational: which of THIS journey's OWN folders still hold a SIBLING's band (replaced on deploy)
    own_final = set(want_ids)
    stale: list = []
    for s in plan.campaign_steps if not one_folder else ():
        live = set(_DS.dictionary_ids_at(game_dir / s.mod_folder))
        sib = sorted(i for i in live & own_final if want_ids[i][0] != s.mod_folder)
        if sib:
            stale.append((s.mod_folder, tuple(sib)))
    # text-block (mesID) collisions AMONG this journey's OWN campaigns (needs the built dists to read the .mes
    # stems). Informational, not a blocker: a shared block shows the WRONG text, it doesn't black-screen.
    shared = shared_text_blocks(plan.campaign_steps, dists) if dists else []
    return JourneyCollisions(tuple(ext_ids), tuple(ext_names), tuple(stale), tuple(sorted(ext_folders)),
                             tuple(shared), tuple(same),
                             other_numbers(plan, [row[0] for row in ext_ids], [row[1] for row in ext_names]), renamed)


def render_collision_report(col: JourneyCollisions) -> str:
    """A human-readable pre-flight report (``""`` when fully clean): names the ``FolderNames`` folders with something
    else on the journey's ids or names (the blocker), then those that have its very rooms, then this journey's own
    folders that will be replaced in place."""
    from . import deploystack as _DS
    from .chain import format_id_ranges
    lines: list = []
    if col.external_ids or col.external_names:
        lines.append("PRE-FLIGHT COLLISION: this hub re-registers ids/names that a Memoria.ini FolderNames "
                     "folder NOT part of this hub still uses. FF9DBAll.EventDB is GLOBAL across folders, so a "
                     "shared id loads the WRONG .eb (-> black screen).")
        for (i, mf, nm, f, ok, on) in col.external_ids:
            lines.append(f"  - id {i}  ({mf} '{nm}')  collides with  '{f}' ({ok} '{on}')")
        for (kind, nm, mf, f) in col.external_names:
            lines.append(f"  - {kind} name '{nm}'  ({mf})  collides with  '{f}'")
        lines.append(f"FIX: these are other fields, so {col.fix}. Or, if you no longer need what is in "
                     + ", ".join(col.external_folders) + ", remove it from Memoria.ini [Mod] FolderNames and Priorities. "
                     "No game files were touched.")
        lines += [col.renamed] if col.renamed else []
    if col.same:
        if lines:
            lines.append("")
        lines += [("!! " if s.relation == "shadows_us" else "note: ") + _DS.same_rooms_note([s], mine)
                  for mine, s in col.same]
    if col.stale_own:
        if lines:
            lines.append("")
        lines.append("note: these of THIS hub's OWN folders still hold a prior deploy whose ids overlap a "
                     "sibling; each is wholesale-replaced on deploy, so the per-folder id check is relaxed:")
        for (f, ids) in col.stale_own:
            lines.append(f"  - {f}: had id(s) {format_id_ranges(list(ids))}")
    if col.shared_blocks:
        if lines:
            lines.append("")
        lines.append("TEXT-BLOCK COLLISION: more than one of these campaigns ships the same dialogue text block (mesID). "
                     "The engine serves ONE folder's field/<block>.mes for every room that uses it, so the other "
                     "campaign's rooms would show the wrong dialogue, and no FolderNames order cures that:")
        for (b, fs) in col.shared_blocks:
            lines.append(f"  - block {b}: {', '.join(fs)}")
        lines.append("FIX: delete the dist folder of each of these campaigns and deploy again. A deploy gives every "
                     "room a text block of its own, so these files are left from an earlier build. No game files "
                     "were touched.")
    return "\n".join(lines)


def _render_links(plan: JourneyDeployPlan) -> "list[str]":
    """What each link between the campaigns does to the installed files, or why it does nothing."""
    L = []
    for lk in plan.links:
        dst = f"[{lk.dst_campaign}/{lk.dst_field}]"
        if lk.mode == "field_remap":
            L.append(f"#    {lk.src_campaign}/{lk.src_field} (EVT, field {lk.src_id})  Field({list(lk.remap)[0]}) "
                     f"-> Field({lk.dst_id})  {dst}")
        elif lk.mode == "worldmap_inject":
            L.append(f"#    {lk.src_campaign}/{lk.src_field} (EVT, field {lk.src_id})  overworld exit "
                     f"-> Field({lk.dst_id}) region  {dst}  (elided world-map leg)")
        else:
            L.append(f"#    !! {lk.src_campaign}/{lk.src_field} -> {lk.dst_campaign}/{lk.dst_field}: NOT "
                     f"auto-wired -- {lk.note}")
    return L or ["#   (none: only an exit that a forked room brings along needs this step. A door in a room you made leads to "
                 "the other campaign by itself.)"]


def _render_newgame(plan: JourneyDeployPlan, newgame: str) -> "tuple[str, str]":
    """``newgame`` as an option of the command (``""`` for none), and where New Game starts after that."""
    if newgame == "hub":
        return " --newgame hub", f"New Game starts in the hub (field {plan.hub_field_id})."
    if newgame == "entry":
        return " --newgame entry", f"New Game starts in field {plan.entry_field_id}, without the hub."
    return "", "New Game stays as it is: add --newgame hub to start it in the hub, or get there with ~ -> Warp."


def _render_one_folder(plan: JourneyDeployPlan, folder: str, jref: str, newgame: str, listed, *, named: bool) -> str:
    """The steps of a deploy that merges the whole journey into ``folder``; ``named`` = its author chose that name. None of them is a command of its own: the ones
    that install a campaign by itself would replace the folder that its ``campaign.toml`` names."""
    parts = [f"{s.folder} ({s.members} room{'s'[:s.members != 1]})" for s in plan.campaign_steps if not s.is_hub]
    hub = f"the hub, {plan.town.folder} ({plan.town.members} room{'s'[:plan.town.members != 1]})" if plan.town else "the hub"
    option, lands = _render_newgame(plan, newgame)
    return "\n".join([
        f"# === Hub deploy: all of it into ONE mod folder, {folder} ===",
        "# With --apply, in one go, and one revert script takes all of it back:",
        f"# 1. Build {', '.join(parts)}{' and ' if parts else ''}{hub}. If one of them does not build, nothing is installed.",
        f"# 2. Put them together as {folder}. What this folder has in it now is replaced, and kept in the backups. No other "
        f"mod folder changes.",
        "# 3. Point the exits of forked rooms at the next campaign:",
        *_render_links(plan),
        *(f"# {'4.' if n == 0 else '  '} {line}" for n, line in enumerate(
            listed or [f"Put {folder} at the top of the game's mod list."])),
        f"# 5. {lands}",
        "",
        f"ff9mapkit deploy-journey {jref} --apply{option}" + (f" --single-folder {folder}" if named else ""),
        "",
        "# Then relaunch the game once, because it reads its mod list and the list of rooms only when it starts, and "
        "PLAYTEST."]) + "\n"


def render_deploy_playbook(manifest: JourneyManifest, *, hub_toml: str = "<hub.field.toml>", repo_rel: str = "",
                           journeys_ref: "str | None" = None, one_folder: str = "", newgame: str = "none", listed=()) -> str:
    """The ordered, copy-pasteable command sequence to deploy a journeys manifest in-game, built from the
    deploy plan. Each step is an EXISTING, individually revert-guarded tool (so the human applies + playtests
    incrementally -- "one change per in-game test"); the only journey-unique step is the link `.eb` remap
    (``deploy_journey.py --apply-links``). PURE text (no game touched). ``repo_rel`` prefixes campaign paths;
    ``journeys_ref`` is the manifest path as the human will type it (default: its bare name). ``one_folder`` = the folder
    that the whole journey is merged into. ``listed`` = what the deploy will do to the game's mod list, in words
    (:func:`ff9mapkit.modlist.told`)."""
    plan = build_deploy_plan(manifest, newgame=newgame)
    pre = (repo_rel.rstrip("/") + "/") if repo_rel else ""
    jref = journeys_ref or manifest.path.name
    if one_folder:
        from .deploy import one_folder_of
        return _render_one_folder(plan, one_folder, jref, newgame, listed, named=one_folder != one_folder_of(manifest))
    if plan.folder_conflicts:                    # and no steps: by hand, each of them would replace the shared folder too
        return "\n".join([
            "# !! --apply REFUSES this: these campaigns have the same mod_folder, and a deploy replaces a campaign's whole "
            "folder:", *(f"#    {a!r} and {b!r} both -> {mf!r}" for mf, a, b in plan.folder_conflicts),
            "# Give each campaign a mod_folder of its own in its campaign.toml, or leave out --separate-folders: then "
            "everything goes into one folder."]) + "\n"
    files = [s for s in plan.campaign_steps if s.seed_blocks]
    option, lands = _render_newgame(plan, newgame)
    L = ["# === Hub deploy playbook (apply + PLAYTEST each step in order) ===",
         f"# ONE-SHOT: `ff9mapkit deploy-journey {jref} --apply{option}` runs steps 1-3 (campaigns + links + hub), puts "
         f"the folders into the game's mod list, and writes ONE revert. {lands}",
         ("# A story's starting state (story point, flags, party) is set by the hub's menu, as the player picks it: going "
          "straight to its first room skips it." if plan.starts else ""),
         ("# (the manual steps below leave out the stories' New Game items / equipment / tuning -- --apply builds "
          "those)" if files else ""),
         ""]
    L = [x for i, x in enumerate(L) if x or i == len(L) - 1]   # drop a note that has nothing to say
    L.append("# 1. Deploy each campaign into its own stacked folder, with story flags and dialogue blocks of its own "
             "(--no-warp: the hub owns New Game):")
    for s in plan.campaign_steps:
        names = [n for k, v in (s.seed_blocks or {}).items() for n in (v if k == "player_csv" else [k])]
        seed_note = f"   # with --apply also: {', '.join(names)}" if names else ""
        L.append(f"ff9mapkit deploy-campaign {pre}{s.campaign_path.as_posix() if not pre else s.folder + '/campaign.toml'} "
                 f"--apply --no-warp --mod-folder {s.mod_folder} "
                 + (f"--flag-base {s.flag_base} " if s.flag_base is not None else "")
                 + "--own-text-blocks"
                 f"   # ids {s.id_lo}..{s.id_hi}{seed_note}")
    if not [s for s in plan.campaign_steps if not s.is_hub]:
        L.append("#   (no multi-campaign stories -- all stories are bare single fields, already deployed)")
    L.append("")
    L.append("# 2. Wire the cross-campaign links (retarget each boundary .eb Field() exit -> the next entry):")
    wired = [lk for lk in plan.links if lk.retargetable]
    L += _render_links(plan)
    if wired:
        L.append(f"ff9mapkit deploy-journey {jref} --apply-links")
        L.append("#    !! run --apply-links LAST + re-run it after ANY campaign re-deploy: deploy_campaign "
                 "wholesale-replaces a folder, which WIPES the link patch.")
    elif plan.links:
        L.append("#   (no auto-wirable links -- see the notes above)")
    L.append("")
    if plan.town:
        L.append(f"# 3. The hub is the campaign {plan.town.folder!r}, so step 1 has installed it into {plan.hub_folder!r} (reach it "
                 f"via ~ -> Warp {plan.hub_field_id}; New Game is as it was).")
    else:
        L.append(f"# 3. Emit + deploy the hub field into its OWN folder {plan.hub_folder!r} (reach it via ~ -> Warp; "
                 "this alone leaves New Game as it is):")
        L.append(f"ff9mapkit assemble-journey {jref} --out {hub_toml} --extract-camera")
    if plan.hub_field_id is not None:
        if not plan.town:
            L.append(f"ff9mapkit deploy {hub_toml} --id {plan.hub_field_id} --mod-folder {plan.hub_folder} --apply")
        L.append("# OPTIONAL New-Game landing (SINGLE-OWNER -- replaces your current target; into the hub folder):")
        L.append(f"ff9mapkit newgame {plan.hub_field_id} --mod-folder {plan.hub_folder}"
                 f"   # New Game -> the hub")
        if plan.entry_field_id is not None and not plan.starts:
            L.append(f"ff9mapkit newgame {plan.entry_field_id} --mod-folder {plan.hub_folder}"
                     f"   # New Game -> STRAIGHT into the opening (single arc; keeps the real FMV)")
        elif plan.campaign_steps and plan.entry_field_id is not None:
            L.append(f"ff9mapkit deploy-journey {jref} --apply --newgame entry"
                     f"   # New Game -> STRAIGHT into the opening. That skips the hub, so this builds the first room to "
                     f"set the starting state itself ({next(iter(plan.starts.values()))})")
    L.append("")
    if plan.bare_entries:
        L.append("# Bare single-field stories (already deployed elsewhere -- the hub just warps to them):")
        for jid, name, eid in plan.bare_entries:
            L.append(f"#    {name!r} [{jid}] -> field {eid}")
    if plan.folders:
        L.append("# Each of these commands puts its own folder into the game's mod list. --apply puts all of them at the top of "
                 "it, the hub's first:")
        L += [f"# {line}" for line in listed or [", ".join(plan.folders)]]
    L.append("# Then RELAUNCH once (the game reads its mod list, and the numbers of new rooms and battles, only when it starts) and "
             "PLAYTEST.")
    return "\n".join(L) + "\n"


# The WorldMap opcode (an overworld exit). Its operand is a world-map LOCATION id (9000-9012), NOT a field
# id -- so it can't be Field-retargeted; the elided world-map leg body-REPLACES the walk-out region instead.
# (eb/_optables.py; ground-truthed against real fields 300/311/312.)
_WORLDMAP_OP = 0xB6


def _worldmap_warp_body(dst_id: int, entrance: int = 0) -> bytes:
    """The proven walk-out region handler body that warps ``Field(dst_id)`` -- lifted from the in-game-proven
    field-109 gateway template (:mod:`ff9mapkit.content.gateway`): its tag-2 (tread) func body, patched with
    the destination field + arrival entrance. Spliced over a boundary field's WorldMap walk-out handler, it
    reuses that region's existing map-edge zone (its tag-0 SetRegion is untouched), turning "leave to the
    world map" into "warp into the next campaign" (the elided world-map leg)."""
    import struct
    from . import data
    from .content import gateway
    tpl = bytearray(data.region_template())
    struct.pack_into("<H", tpl, gateway.REL_ENTRANCE, int(entrance) & 0xFFFF)
    struct.pack_into("<H", tpl, gateway.REL_FIELD, int(dst_id) & 0xFFFF)
    fc, fbase = tpl[1], 2
    funcs = [(tpl[fbase + i * 4] | (tpl[fbase + i * 4 + 1] << 8),
              tpl[fbase + i * 4 + 2] | (tpl[fbase + i * 4 + 3] << 8)) for i in range(fc)]
    idx = next((i for i, (t, _) in enumerate(funcs) if t == 2), None)
    if idx is None:                                # kit invariant: the template's warp lives in tag 2
        raise JourneyError("gateway template has no tag-2 warp func (kit invariant broken)")
    start = fbase + funcs[idx][1]
    end = fbase + funcs[idx + 1][1] if idx + 1 < fc else len(tpl)
    return bytes(tpl[start:end])


def _worldmap_region_funcs(eb_bytes: bytes) -> list:
    """The walk-out region handlers that run an overworld exit: ``(entry_idx, func_tag)`` for every tag-2
    (tread) func containing a ``WorldMap`` op. These are the bodies the world-map-leg injection replaces with
    a ``Field(dst)`` warp; their entry's tag-0 SetRegion (the map-edge zone) is left intact, so the player
    crossing that same edge now warps into the next campaign instead of the world map."""
    from .eb import EbScript
    eb = EbScript.from_bytes(eb_bytes)
    hits = []
    for ei, e in enumerate(eb.entries):
        if e.empty:
            continue
        for f in e.funcs:
            if f.tag == 2 and any(i.op == _WORLDMAP_OP for i in eb.instrs(f)):
                hits.append((ei, f.tag))
    return hits


def apply_link_rewrites(plan: JourneyDeployPlan, game_root, *, dry_run=False, backup_dir=None,
                        mod_folder_override=None) -> list:
    """Apply each retargetable :class:`LinkRewrite` to the boundary member's DEPLOYED ``.eb`` (every language
    copy under ``<game>/<src_mod_folder>``) -- the one journey-unique in-game step. Two modes:
      * ``field_remap`` -- ``content.verbatim.remap_fields`` patches the ``Field(to_real)`` literal -> dst,
        length-preserving.
      * ``worldmap_inject`` -- ``eb.edit.replace_function_body`` swaps each WorldMap walk-out region handler
        for the proven ``Field(dst)`` warp body (the elided world-map leg), reusing the region's zone.
    ``mod_folder_override`` (the SINGLE-FOLDER deploy): every campaign's ``.eb`` lives in ONE merged folder,
    so look there instead of each link's per-campaign ``src_mod_folder``. Returns
    ``[{eb, mode, langs, regions, backups, found}]``. ``dry_run`` reports without writing; each patched file
    is backed up to ``backup_dir`` first (reversibility -- Hard Constraint §2)."""
    from .content.verbatim import remap_fields
    from .eb import edit as _edit
    game_root = Path(game_root)
    results = []
    for lk in plan.links:
        if not lk.retargetable:
            continue
        mod = game_root / (mod_folder_override or lk.src_mod_folder)
        ebs = sorted(mod.rglob(f"{lk.eb_name}.eb.bytes")) if mod.is_dir() else []
        body = _worldmap_warp_body(lk.dst_id, lk.dst_entrance) if lk.mode == "worldmap_inject" else None
        touched, backups, regions = [], [], 0
        for p in ebs:
            blob = p.read_bytes()
            if lk.mode == "field_remap":
                out = remap_fields(blob, lk.remap)
            elif lk.mode == "worldmap_inject":
                out, n = blob, 0
                for (ei, tag) in _worldmap_region_funcs(blob):   # slot indices are stable across replaces
                    out = _edit.replace_function_body(out, ei, tag, body)
                    n += 1
                regions = n                                      # structural -> identical across langs
            else:
                out = blob
            if out == blob:                       # nothing matched in this copy (wrong lang / no region)
                continue
            if not dry_run:
                if backup_dir:
                    Path(backup_dir).mkdir(parents=True, exist_ok=True)
                    # path-relative slug so per-lang copies (same filename, different dir) don't collide
                    rel = p.relative_to(mod).as_posix().replace("/", "_")
                    bk = Path(backup_dir) / f"{lk.src_mod_folder}_{rel}.preLINK"
                    if not bk.exists():               # keep the ORIGINAL: a member with several auto-wired warps
                        bk.write_bytes(blob)           # gets multiple rewrites -- don't clobber the first backup
                    backups.append((str(p), str(bk)))
                p.write_bytes(out)
            touched.append(str(p))
        results.append({"eb": lk.eb_name, "mode": lk.mode, "remap": dict(lk.remap), "dst_id": lk.dst_id,
                        "langs": len(touched), "regions": regions, "files": touched, "backups": backups,
                        "found": bool(touched)})
    if not dry_run:
        _record_link_receipts(plan, game_root, results, mod_folder_override=mod_folder_override)
    return results


def _record_link_receipts(plan, game_root, results, *, mod_folder_override=None) -> list:
    """Leave a ``.ff9links.json`` in every folder this just patched, and re-finalize that folder's stamp.

    Two jobs, and the second is not optional. A journey's doors exist ONLY as an edit to the live install
    -- no dist contains them, by construction -- so a later single-campaign ``deploy-campaign`` wholesale
    replace silently reverts them. The receipt makes that detectable
    (:func:`ff9mapkit.linkreceipt.check`) and gives ``deploy_campaign`` something to refuse on.

    And because patching changes bytes the build stamp already hashed, leaving the stamp alone would make
    ``verify-build`` report a CORRECT journey deploy as drift. Re-finalizing makes the patched state that
    folder's truth, so the drift check keeps meaning what it says -- and the receipt is what separates
    "patched on purpose" from "someone edited the install"."""
    from . import linkreceipt as _lr
    from . import stamp as _stamp
    folders = {mod_folder_override} if mod_folder_override else {lk.src_mod_folder for lk in plan.links}
    written = []
    for name in sorted(f for f in folders if f):
        root = Path(game_root) / name
        if not root.is_dir():
            continue
        # only the results whose files live under THIS folder (single-folder mode puts them all in one)
        mine = [r for r in results
                if r.get("found") and any(str(f).startswith(str(root)) for f in r.get("files", []))]
        cur = _stamp.read(root)
        if cur:                                        # stamp FIRST: the receipt records post-patch digests,
            _stamp.write(root, _stamp.finalize(cur, root))    # and both must describe the same bytes
        p = _lr.write_receipt(root, _lr.build_receipt(root, mine))
        if p:
            written.append(str(p))
    return written


# What a merged journey's ModDescription.xml says it is. pack.unfinished_mod_warnings keys on it: older kits left one
# campaign's build record in the folder, which describes that campaign and not the merged folder.
MERGED_DESCRIPTION = "A hub and its stories, by ff9mapkit"
MERGED_DESCRIPTIONS = (MERGED_DESCRIPTION, "Merged journey (single folder) by ff9mapkit")   # and what older kits wrote


#: The files the game reads for ONE room: its background, script, map settings, animations and dialogue.
_ROOM_FILES = re.compile(r"/(fieldmaps|mapconfigdata|eventanimation|eventbinary/field|text/[^/]+/field)/")
_BATTLE_FILES = re.compile(r"/(battlemap/(battlescene|battlemodel|battleinfo)|eventbinary/battle|text/[^/]+/battle)/")
_SONG_FILES = re.compile(r"/sounds/.*/(custom|field)\d+\.ogg$")                  # one that was added, not one of the game's


def merge_dists(dist_dirs, *, out, folder_name, entry_dist=None) -> dict:
    """Union built mod dists into ONE merged dist at ``out`` -- the single-folder journey install (one stacked
    ``FolderNames`` entry instead of one per campaign). The journey GUARANTEES id / FBG-scene / EVT / text-block
    disjointness across every campaign (the namespace job; the text blocks are the rooms' own ids), so the
    per-field assets union with no clobber: ``StreamingAssets`` (FieldMaps, event scripts, ``<mesid>.mes`` text,
    mapconfig) is copied from each dist into one tree. A room's or a battle's file that two dists hold with different
    contents is refused (:class:`JourneyError`), because one of the two would get the other's, and so are two songs or two
    models with one number. Two tables of the whole game (the shops of two campaigns, the lists of songs) become one with the
    rows of both. Of a row that both have, and of any other such file, the
    last dist's is used and ``replaced`` names it.

    The root ``DictionaryPatch.txt`` + ``BattlePatch.txt`` are
    CONCATENATED verbatim (NOT deduped -- ``Music: 0`` repeats legitimately per song-0 battle, and every
    FieldScene/MessageFile line is already unique by the disjointness guarantee). The one real collision is the
    FIXED-PATH start-state CSVs (``StreamingAssets/Data/...``): the New-Game seed must be ONE campaign's, so
    ``entry_dist`` is applied LAST and wins. Writes one ``ModDescription.xml`` (``InstallationPath`` =
    ``folder_name``) and one build record, of the rooms of all of them. Pure/offline -- no game touched. Returns a
    summary dict."""
    import shutil  # noqa: PLC0415

    from . import campaignassets as _assets
    from . import stamp as _stamp
    from .content.itemdata import join_tables
    from .sound import join_files
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    dirs = [Path(d) for d in dist_dirs]
    entry = Path(entry_dist) if entry_dist is not None else None
    ordered = [d for d in dirs if d != entry] + ([entry] if entry in dirs else [])   # entry LAST -> its CSVs win
    if wrong := _assets.clashes([m._replace(where=d.parent.name if d.name == "dist" else d.name) for d in ordered
                                 for m in _assets.built_models(d).values()]):
        raise JourneyError(" ".join(wrong) + " Nothing was installed.")
    # ANY root "*Patch.txt" is an ADDITIVE Memoria patch read per-folder (DictionaryPatch / BattlePatch /
    # TextPatch / ForkDonorPatch -- the fork-fidelity donor map for Dante's off-mesh exemption etc.) -> they MUST
    # be CONCATENATED, not last-wins-copied, or every non-entry campaign's directives are lost. The pattern auto-
    # covers any future *Patch.txt, so the merge can't silently drop one (the bug ForkDonorPatch first exposed).
    # JournalPatch is no such list: every build writes the kit's whole catalog, and the menu showed each chapter once per dist.
    def _is_patch(name: str) -> bool:
        return name.endswith("Patch.txt") and name != "JournalPatch.txt"
    parts: dict = {}                                                                  # patch filename -> [chunks]
    copied: dict = {}                      # path in lower case (Windows tells no difference) -> (whose, the file here)
    replaced: list = []                                                               # [(path, whose lost, whose won)]

    def _copy(src: Path, rel: Path, d: Path):
        name, whose = rel.as_posix(), d.parent.name if d.name == "dist" else d.name
        first, theirs = copied.get(name.lower(), (None, None))
        data = src.read_bytes()
        if theirs and not name.startswith(".") and theirs.read_bytes() != data:
            of = next((w for w, files in (("room", _ROOM_FILES), ("battle", _BATTLE_FILES), ("song", _SONG_FILES))
                       if files.search("/" + name.lower())), None)
            if of:
                raise JourneyError(f"{first} and {whose} both ship {name}, and the two differ: in one mod folder a {of} "
                                   f"of one would get the other's. Nothing was installed. If no {of} uses that file any "
                                   f"more, an earlier build left it: delete their dist folders and deploy again.")
            if (joined := join_files(theirs.read_bytes(), data, rel.name)) is not None:
                data, twice = joined
                if twice:
                    raise JourneyError(f"{first} and {whose} both have a song with the number {twice[0]}, and they are two "
                                       f"songs: in one mod folder the rooms of both would play one of them. Nothing was "
                                       f"installed. Give the one that was added by hand another number (`audio-import "
                                       f"--new-song --id N`), and use that in its room.")
                clash = []
            else:
                data, clash = join_tables(theirs.read_bytes(), data, rel.name) or (data, None)
            if clash is None or clash:
                replaced.append((name + (f" (id {', '.join(map(str, clash))})" if clash else ""), first, whose))
        dst = out / rel
        copied[name.lower()] = whose, dst
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)

    for d in ordered:
        if not d.is_dir():
            continue
        for item in sorted(d.iterdir()):                                              # EVERY top-level item:
            if item.is_file() and _is_patch(item.name):                               #   *Patch.txt -> concatenate
                txt = item.read_text(encoding="utf-8-sig").rstrip("\n")          # -sig: never concatenate a BOM mid-file
                if txt.strip():
                    parts.setdefault(item.name, []).append(txt)
                continue
            if item.name in ("ModDescription.xml", _stamp.STAMP_NAME):                #   written once below
                continue
            for f in sorted(item.rglob("*")) if item.is_dir() else [item]:            #   StreamingAssets/, FF9_Data/
                if f.is_file():                                                       #   (<mesid>.mes dialogue!), any
                    _copy(f, f.relative_to(d), d)                                     #   other root file
    for name, chunks in parts.items():
        (out / name).write_text("\n".join(chunks) + "\n", encoding="utf-8", newline="\n")
    (out / "ModDescription.xml").write_text(
        f"<Mod>\n    <Name>{folder_name}</Name>\n    <Author></Author>\n"
        f"    <InstallationPath>{folder_name}</InstallationPath>\n    <Category></Category>\n"
        f"    <Description>{MERGED_DESCRIPTION}</Description>\n</Mod>\n",
        encoding="utf-8", newline="\n")
    record = _stamp.merged([_stamp.read(d) for d in ordered], mod_name=folder_name, root=out)
    if record:
        _stamp.write(out, record)
    n_fields = sum(1 for line in "\n".join(parts.get("DictionaryPatch.txt", [])).splitlines()
                   if line.strip().startswith("FieldScene"))
    return {"dist": str(out), "dists_merged": len(dirs), "fields": n_fields, "battles": _stamp.battles_of(record),
            "patch_files": sorted(parts), "replaced": replaced,
            "battle_lines": sum(c.count("Battle:") for c in parts.get("BattlePatch.txt", []))}
