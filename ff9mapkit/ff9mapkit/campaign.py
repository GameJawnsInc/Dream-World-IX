"""import-chain (P2): fork a walked region into a campaign -- N retargeted field.tomls + a campaign.toml.

P1 (chain.py) walks the door graph and returns a GraphResult. P2 turns that into an authorable, buildable
campaign: it assigns each forkable member a new id (id_base + i, BFS order), forks each real field, and --
the load-bearing step -- RETARGETS every in-chain gateway so it points at the chain's own new id instead of
the live game's. Out-of-chain / scripted / overworld / menu connections are recorded in campaign.toml as
[[seam]]s (NOT live gateways -- a live door to a real id would warp the player back into the live game and
can crash, e.g. field 100). Build-all/deploy-all/flag-allocation are later phases (P3/P4/P5).

The retarget itself happens at extract._imported_content_toml's single gateway-emit site via the threaded
``id_remap`` kwarg; this module orchestrates the id assignment, per-member fork loop, and manifest render.

Each member lands in its OWN subdir (camera.bgx/walkmesh.bgi have fixed names and would otherwise collide):
    <out>/IC_ENT/IC_ENT.field.toml + camera.bgx + walkmesh.bgi
    <out>/campaign.toml          (references "IC_ENT/IC_ENT.field.toml")
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field, replace
from functools import cache, cached_property
from pathlib import Path, PureWindowsPath
from types import SimpleNamespace

from . import chain
from . import pack as _pack
# Safe GLOB story-flag allocation band -- single source of truth in ``flags`` (re-censused 2026-07-19
# with byte-addressed vars included): real FF9 uses the Mognet lock band 8376-8511 AND the read-mail
# payload bytes 1064-1088 (bits 8512-8711, whole-byte-clobbered by ordinary play); the choice scratch
# is at bit 16320+; custom flags live in [8712, 16048), a campaign's own below 14664. History: flag_base=8300 + 64/field collided
# with the lock band from member index 1 onward; the 8512 default sat on the payload bytes.
from .flags import (CHOICE_SCRATCH_FLOOR, FIRST_SAFE_FLAG, JOURNEY_START_FLAG, KIT_STANDING_FLOOR,
                    MOGNET_LOCK_HI, MOGNET_LOCK_LO,
                    READMAIL_PAYLOAD_HI, READMAIL_PAYLOAD_LO, SAFE_CUSTOM_END,
                    _norm as _flag_norm, authored_flag_indices, collect_flag_defs, free_blocks, pick_free_flag,
                    resolve_project_flags, start_for)
from .fileformat import stamp as _format_stamp, upgrade as _upgrade_format
from .tomlcache import load_toml
from .tomltext import Doc, edited, fmt

_MAP_SEG = re.compile(r"^map\d", re.I)     # the 'map<NNN>' segment of an FBG folder


class CampaignError(ValueError):
    """A campaign manifest / build-all problem (caught + printed by the CLI)."""


@dataclass
class Member:
    real_id: int
    new_id: int
    name: str                 # IC_ENT, ...
    mode: str                 # "borrow" (area>=10) | "native" (area<10 fork) | "editable" (blank room)
    src_area: int
    folder: str               # ID_TO_FBG[real_id]
    toml_rel: str             # "IC_ENT/IC_ENT.field.toml"
    needs_export: bool        # member with no usable background art -> a logic-only stub
    place: "int | None" = field(default=None, compare=False)     # its row's place in campaign.toml, from 0. None = a
    #                           room that is in no file yet: it comes after those that are (CampaignPlan.rows)
    was: tuple = ()           # what the room was called before, the oldest name first. A mod folder from that time has the
    #                           room under that name, and is known by it (deploystack.same_rooms)
    flags: tuple = ()         # the first story flag of each block its row says is the room's (flags = N). () = the row
    #                           says none (CampaignPlan.flags_of)


@dataclass
class Battle:
    """A ``[[battle]]`` row: a battle of the campaign's own, built into the same mod as its rooms
    (:mod:`ff9mapkit.campaignbattles`). A battle that is taken out loses its row: no save goes by it."""
    toml_rel: str             # "BOSS/battle.toml"
    files: str = ""           # the folder with its map and its files from the game, where they are not beside its battle.toml


@dataclass
class CampaignPlan:
    name: str
    mod_folder: str
    id_base: int
    flag_base: int
    flags_per_field: int
    entry_name: str
    entry_entrance: int
    members: "list[Member]" = field(default_factory=list)
    edges: list = field(default_factory=list)   # {frm, to, entrance, story_conditional}
    seams: list = field(default_factory=list)    # {frm, to_real, kind, note, to_member?}
    flags: list = field(default_factory=list)    # [[flag]] shared named flags: {name, index} (cross-field)
    verbatim: bool = False                       # forked with --verbatim: every member ships its donor's WHOLE
    #                                              .eb, so a story-conditional stacked door is carried + resolved
    #                                              by the engine at runtime (NOT re-authored from [[edge]]s).
    journey: "dict | None" = None                # [journey]: the story that starts in this campaign, as written
    #                                              (journeystart.read_card). None = no story starts here
    root: "Path | None" = field(default=None, compare=False, repr=False)   # the folder its campaign.toml is in, once it
    #                                              has one: where the rooms' own files are read from (room_ways)
    order: list = field(default_factory=list)    # [campaign] order: the rooms' names as they are to be listed. ``members``
    #                                              stands in that order, and a room it does not name comes after them
    removed: "list[Member]" = field(default_factory=list)   # the rooms taken out of the campaign: rows that say so
    removed_edges: list = field(default_factory=list)       # the [[edge]] and [[seam]] rows of those rooms, which come
    removed_seams: list = field(default_factory=list)       # back with them
    battles: "list[Battle]" = field(default_factory=list)   # [[battle]]: the campaign's own battles

    @property
    def needs_export(self):
        return [m.name for m in self.members if m.needs_export]

    @property
    def start_flag(self) -> "int | None":
        """The story flag that says "the story of the ``[journey]`` card has started", where no hub starts it: the card's
        own ``start_flag``, or the one that all cards without it share. None = there is no card."""
        own = (self.journey or {}).get("start_flag")
        return None if self.journey is None else own if isinstance(own, int) and not isinstance(own, bool) else JOURNEY_START_FLAG

    # A player's save holds the rooms' story flags, so a room must keep the ones it has. Its row says them: ``flags = N``.
    # In a campaign whose rows say none they follow from the PLACE of the row in the file, and there a row never moves and
    # never goes: a room that is taken out keeps its row, and the order in which rooms are listed is a list of names of its
    # own. Whatever counts rooms to find a number counts these rows, not ``members``.
    @property
    def rows(self) -> list:
        """Every ``[[field]]`` row as the file lists them, those of the rooms taken out of the campaign too."""
        return sorted([*self.members, *self.removed], key=lambda m: (m.place is None, m.place or 0))

    def placed(self) -> list:
        """``[(the place of its row, room)]`` of the campaign's rooms."""
        at = {id(m): i for i, m in enumerate(self.rows)}
        return [(at[id(m)], m) for m in self.members]

    @property
    def numbered(self) -> bool:
        """The rows say which story flags their rooms have. All of them do then, or none (:func:`_flag_row_problems`)."""
        return any(m.flags for m in self.members) or any(m.flags for m in self.removed)

    @property
    def flag_width(self) -> int:
        """How many story flags a block has."""
        return max(1, self.flags_per_field)

    def flags_of(self, m: Member, i: int) -> tuple:
        """The first story flag of each block that room ``m`` has, whose row is the ``i``-th. ``()``: the other rows say
        theirs, and this one doesn't."""
        return m.flags or (() if self.numbered else (self.flag_base + i * self.flag_width,))

    def flag_blocks(self) -> list:
        """``[(first flag, last flag, room)]`` of every block that a row has, those of the rooms taken out too."""
        return [(lo, lo + self.flag_width - 1, m) for i, m in enumerate(self.rows) for lo in self.flags_of(m, i)]

    @property
    def flag_spans(self) -> list:
        """``[(first flag, last flag)]``: the story flags of all rows, with neighbours joined."""
        return joined_spans((lo, hi) for lo, hi, _m in self.flag_blocks())

    @property
    def flags_end(self) -> int:
        """The first story flag above the blocks of all rows."""
        return max((hi + 1 for _lo, hi in self.flag_spans), default=self.flag_base)

    def room_with(self, flag: int) -> "Member | None":
        """The room that has story flag ``flag``, one taken out of the campaign too."""
        return next((m for lo, hi, m in self.flag_blocks() if lo <= flag <= hi), None)

    def at(self, flag_base) -> "CampaignPlan":
        """The campaign with its rooms' story flags counted from ``flag_base``, as the file that joins it to others says.
        Itself where nothing says so (None), and where its rows say their numbers."""
        return self if flag_base is None or self.numbered else replace(self, flag_base=int(flag_base))


def joined_spans(spans) -> list:
    """``spans`` (pairs of first and last number) in order, those that touch joined into one."""
    out: list = []
    for lo, hi in sorted(spans):
        if out and lo <= out[-1][1] + 1:
            out[-1] = (out[-1][0], max(out[-1][1], hi))
        else:
            out.append((lo, hi))
    return out


def member_name(folder: str, idx: int, taken: set, prefix: str = "") -> str:
    """Deterministic, collision-safe member name from an FBG folder. ``fbg_n05_iccv_map085_ic_ent_0`` ->
    ``IC_ENT`` (the segments after ``map<NNN>``, trailing variant digit dropped). Collisions get a zone
    prefix then a numeric suffix. Falls back to ``<ZONE>_<idx>`` when the folder has no map segment."""
    parts = folder.split("_")
    mi = next((i for i, p in enumerate(parts) if _MAP_SEG.match(p)), None)
    tail = parts[mi + 1:] if mi is not None else []
    if tail and tail[-1].isdigit():            # drop the trailing variant index (..._0 / ..._4)
        tail = tail[:-1]
    base = "_".join(tail).upper() if tail else f"{chain.zone_label(folder).upper()}_{idx:03d}"
    nm = base
    if nm in taken:
        nm = f"{chain.zone_label(folder).upper()}_{base}"
        k = 2
        while nm in taken:
            nm = f"{base}_{k}"
            k += 1
    taken.add(nm)
    # A campaign-unique PREFIX makes the deployed FBG_N<area>_<NAME> + EVT_<NAME> globally unique, so two
    # campaigns/worktrees that fork the SAME source field don't collide on the by-NAME, highest-folder-wins
    # scene/.eb file resolution (a stacked-FolderNames shadow that serves the WRONG fork -> torn load).
    pfx = prefix.strip().upper().rstrip("_")
    return f"{pfx}_{nm}" if pfx else nm


def assign_ids(result, *, id_base: int, name_prefix: str = "", prior=None, reserved_ids=None, avoid=()):
    """(members_ids, new_id, name_of) for the FORKABLE nodes of a walk, in BFS discovery order.

    Without ``prior`` (a fresh fork): ``members_ids[i] -> id_base + i``; ``name_of[real]`` is the unique
    member name (``name_prefix`` namespaces it globally so cross-campaign/cross-worktree forks of the same
    field don't collide on the deployed names).

    With ``prior`` (a ``{source_real_id: (fork_id, member_name)}`` map from an existing campaign.toml --
    STABLE-ID mode, the save-survives-a-re-fork path): a re-discovered donor keeps its EXACT prior fork-id +
    name, and a net-NEW donor is APPENDED at the next id ABOVE every prior id (never reusing a prior id, so a
    stale save can't land on the wrong field; the append-above-max rule also keeps every prior member's
    POSITION when the caller emits members id-sorted -> its position-based flag window is stable too). Names
    stay stable: prior names are reused verbatim and new names are disambiguated against them. ``reserved_ids``
    (the new ids of EVERY prior member, including source-less / hand-appended ones NOT in ``prior``) are
    protected from re-allocation so a net-new donor can never collide with one. ``avoid`` = the numbers of the campaign's
    battles, which the game keeps in the same list: a net-new donor steps over them. ``prior={}`` + no
    ``reserved_ids`` reproduces the original index-based allocation byte-for-byte."""
    from . import extract
    members_ids = [fid for fid, info in result.nodes.items() if info.get("found")]
    prior = prior or {}
    taken: set = {pname for (_pid, pname) in prior.values()}   # a new name can't collide with a reused one
    used: set = {pid for (pid, _pname) in prior.values()} | set(reserved_ids or ())  # every prior id is off-limits
    cursor = max([id_base - 1, *used]) + 1                      # net-new members append above EVERY prior id
    new_id: dict = {}
    name_of: dict = {}
    for i, real in enumerate(members_ids):
        if real in prior:                                      # re-discovered: freeze its id + name
            new_id[real], name_of[real] = prior[real]
        else:                                                  # net-new donor: a fresh non-colliding id
            while cursor in used or cursor in _pack.ENGINE_IDS or cursor in avoid:
                cursor += 1
            new_id[real] = cursor
            used.add(cursor)
            cursor += 1
            name_of[real] = member_name(extract.ID_TO_FBG[real], i, taken, name_prefix)
    return members_ids, new_id, name_of


def _emit_logic_only_member(folder, member_dir, name, field_id, id_remap, live_seams, game, real_id=None):
    """An editable member whose art was never [Export]'d: still emit camera.bgx + walkmesh.bgi (offline)
    and a logic-only field.toml (retargeted gateways, NO [[layers]]) so the campaign STRUCTURE is complete.
    The human exports the art in-game later, then re-forks with --editable to add the repaintable layers.

    ``real_id`` is the DONOR's real field id: the member carries that donor's dialogue, so it must sit on the
    donor's own text block (mirrors the verbatim path). Without it the member fell back to the shared literal
    1073 -- Black Mage Village -- and merged the donor's text over that location's."""
    from . import extract
    from ._fieldtext import EVENT_ID_TO_MES
    meta = extract.extract_field(folder, member_dir, game=game)        # camera.bgx + walkmesh.bgi
    safe_area = extract.safe_custom_area(meta["area"])
    content_blocks, control_dir, summary = extract._content_for_import(
        folder, game, out_dir=member_dir, name=name, id_remap=id_remap, live_seams=live_seams)
    meta["imported_content"] = summary
    cm = meta["camera"]
    x, z = meta["player_start"]
    scroll = "[camera.scroll]\nenabled = true\n" if meta["scrolling"] else ""
    control_line = f"control_direction = {control_dir}\n" if control_dir is not None else ""
    # the donor's own block when known; otherwise omit the key entirely so the build derives it from the
    # field id and auto-registers (never fall back to a shared real block).
    _donor_tb = EVENT_ID_TO_MES.get(int(real_id)) if real_id is not None else None
    _tb_line = (f"text_block = {_donor_tb}   # the donor's own block (carries its dialogue)\n"
                if _donor_tb is not None else "")
    # Record the donor id too. It is what ForkDonorPatch keys off: build_mod emits `<forkId> <donorRealId>`
    # from this key, so WITHOUT it a member built standalone (`ff9mapkit build --out`) loses every
    # fork-donor behavior -- off-mesh exemptions, name-keyed overlay occlusion, scroll binds -- with no
    # error anywhere. The campaign path was covered only because build_campaign emits the same map from
    # plan.members' real_id; this closes the standalone hole and makes the two sets agree. It also completes
    # the pairing the text-block line above already assumes (deploystack.donor_block_for / lint_text_block
    # read source_field to grant this member its donor's block).
    _src_line = (f"source_field = {int(real_id)}   # the real field this fork mirrors; the build emits "
                 f"ForkDonorPatch so name-keyed fidelity (occlusion/location) resolves\n"
                 if real_id and int(real_id) != int(field_id) else "")
    toml = (
        f"# EDITABLE member (logic + camera + walkmesh) of {meta['field']} (source area {meta['area']}).\n"
        f"# !! NEEDS ART: export this field in-game once (Memoria.ini [Export] Field=1), then re-run\n"
        f"#    `ff9mapkit import {folder} --editable` to add the repaintable layer_*.png. The gateways,\n"
        f"#    walkmesh and camera here are correct + retargeted; only the background art is missing.\n"
        f"# Camera: pitch {cm['pitch_deg']} deg, FOV {cm['fov_deg']} deg.\n\n"
        f"[field]\nid = {field_id}\nname = \"{name}\"\narea = {safe_area}\n{_tb_line}{_src_line}\n"
        f"[camera]\n{extract._ENTRY_SETTLE_LINE}borrow = \"camera.bgx\"\n{control_line}{scroll}\n"
        f"[walkmesh]\nbgi = \"walkmesh.bgi\"\n\n"
        f"{extract._player_block(meta)}"
        f"{extract._content_section(content_blocks, x, z)}"
    )
    p = Path(member_dir) / f"{name}.field.toml"
    p.write_text(toml, encoding="utf-8", newline="\n")
    meta["field_toml"] = str(p)
    return meta, p


def _dedup(rows, keys):
    seen, out = set(), []
    for r in rows:
        k = tuple(r.get(x) for x in keys)
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


def _collect_edges_seams(result, members_ids, new_id, name_of):
    """Build the [[edge]] (in-chain walk-in) + [[seam]] (everything else) rows for the manifest."""
    inchain = set(members_ids)
    edges = []
    for real, info in result.nodes.items():
        if not info.get("found") or real not in inchain:
            continue
        # group walk-in edges by zone polygon to detect story-conditional stacked exits
        groups: dict = {}
        for e in info["edges"]:
            if e["kind"] == chain.WALK_IN:
                groups.setdefault(tuple(map(tuple, e.get("zone") or [])), []).append(e)
        for e in info["edges"]:
            if e["kind"] != chain.WALK_IN:
                continue
            to = int(e["to"])
            if to not in inchain:
                continue                                      # out-of-chain -> a seam (below), not an edge
            grp = groups[tuple(map(tuple, e.get("zone") or []))]
            cond = bool(e.get("story_conditional")) and sum(1 for x in grp if int(x["to"]) in inchain) >= 2
            edges.append({"frm": name_of[real], "to": name_of[to],
                          "entrance": int(e.get("entrance", 0)), "story_conditional": cond})

    seams = []
    for s in result.seams:                                   # scripted / teleport warps
        to = int(s["to"])
        seams.append({"frm": name_of.get(s["from"], str(s["from"])), "to_real": to, "kind": "scripted",
                      "note": f"trigger:{s.get('trigger')}", "to_member": name_of.get(to)})
    for real, info in result.nodes.items():                  # overworld exits
        if info.get("overworld_exits"):
            seams.append({"frm": name_of.get(real, str(real)), "to_real": "WORLDMAP", "kind": "overworld",
                          "note": f"{len(info['overworld_exits'])} WorldMap op(s)"})
    for p in result.portals:                                 # out-of-scope walk-in targets
        seams.append({"frm": name_of.get(p["from"], str(p["from"])), "to_real": int(p["to"]),
                      "kind": "portal", "note": f"zone {p.get('to_zone')}; {p.get('reason')}",
                      "to_member": name_of.get(int(p["to"]))})
    for u in result.unforkable:                              # shop/menu/variant targets (no background)
        seams.append({"frm": name_of.get(u["from"], str(u["from"])), "to_real": int(u["to"]),
                      "kind": "menu", "note": "no background (shop/menu/variant)"})
    # dedup: a scripted warp can recur across cutscene variants; a double-door is one edge
    return _dedup(edges, ("frm", "to", "entrance")), _dedup(seams, ("frm", "to_real", "kind"))


#: How many story flags a room of a new campaign gets. One that needs more gets another block (:func:`flags_for`).
NEW_FLAGS_PER_FIELD = 16


def write_campaign(result, out_dir, *, id_base=6000, flag_base=FIRST_SAFE_FLAG, flags_per_field=NEW_FLAGS_PER_FIELD,
                   name: str, mod_folder: str, game=None, live_seams=False,
                   entry_entrance=0, verbatim=False, swap_player=None,
                   neutralize_gestures=False, name_prefix="", prior_plan=None) -> CampaignPlan:
    """Fork the walk into ``out_dir``: a per-member subdir each + a top-level campaign.toml. Returns the
    CampaignPlan. Members in area>=10 BG-borrow; area<10 members fork as a NATIVE scene (own atlas+.bgs, no
    .bgx -- seamless, no in-game export needed). Both are fully offline; a field with no usable background
    atlas degrades to a logic-only stub (camera+walkmesh+retargeted gateways) flagged needs_export.

    ``verbatim`` (the MOST faithful chain -- docs/FORK_FIDELITY.md): fork EVERY member native + VERBATIM --
    each ships its donor's WHOLE event script (entry-0 + objects + gateways, run as-is) with the in-chain
    ``Field()`` exits retargeted to this chain's own member ids, plus the donor's whole ``.mes`` at the
    donor's OWN registered textid (``EVENT_ID_TO_MES`` -- a valid MesDB key, so the FieldScene registers;
    same-zone members share it harmlessly, ship identical text). The chain then plays its real logic +
    speaks its real lines, doors wired to each other instead of back into the live game."""
    from . import extract
    from ._fieldtext import EVENT_ID_TO_MES
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    if prior_plan and prior_plan.numbered:                # its rows say blocks of that size
        flags_per_field = prior_plan.flags_per_field
    # STABLE-ID mode: when re-forking on top of an existing campaign (``prior_plan``), freeze every
    # re-discovered donor's prior fork-id + name and APPEND net-new donors above the highest prior id, so an
    # in-fork SAVE survives the re-fork (it stores the field id + the room's story flags).
    # A room taken out counts too: the walk that finds it again brings it back, at the id and the place it had.
    prior = ({m.real_id: (m.new_id, m.name) for m in (*prior_plan.removed, *prior_plan.members) if m.real_id}
             if prior_plan else None)
    # EVERY prior row's id is reserved (incl. source-less / hand-appended ones absent from `prior`), so a
    # net-new donor can't collide with one even though only real donors can be re-discovered by name/id.
    reserved = {m.new_id for m in prior_plan.rows} if prior_plan else None
    from .campaignbattles import own_numbers
    members_ids, new_id, name_of = assign_ids(result, id_base=id_base, name_prefix=name_prefix,
                                              prior=prior, reserved_ids=reserved,
                                              avoid=own_numbers(prior_plan, out) if prior_plan else ())
    if not members_ids:
        raise ValueError("no forkable fields in the walk -- nothing to fork (try a different seed/--zones)")
    # Carry forward any prior member the new walk did NOT re-discover (a hand-appended out-of-band fork like a
    # missed cross-zone cutscene field, OR a source-less blank-room/logic member) -- keep its files + id so
    # (a) it isn't orphaned/dropped and its cross-link doesn't re-leak, and (b) other members' retargets to it
    # still resolve. Carry only a member whose field.toml is still on disk; one whose files vanished is out of the
    # campaign, and only its row stays (CampaignPlan.rows: the flag blocks of the later ones count from it).
    carried: list = []
    carried_missing: list = []
    if prior_plan:
        discovered = set(members_ids)
        for m in prior_plan.members:
            if m.real_id and m.real_id in discovered:
                continue                                  # re-discovered -> re-forked below with its frozen id
            if (out / m.toml_rel).exists():
                if m.real_id:
                    new_id[m.real_id] = m.new_id          # so re-forked members' Field(real)->fork resolve
                    name_of[m.real_id] = m.name           # keep new_id/name_of CONSISTENT: a re-forked verbatim
                    #   member's Field(carried) exit feeds the edge-synth `name_of[d]` below -- a carried id in
                    #   new_id but absent from name_of crashes it (KeyError). real_id 0 never a Field() dest.
                carried.append(m)
            else:
                carried_missing.append(m)

    swap_name = None
    if swap_player and verbatim:                             # the swap patches each member's verbatim donor .eb
        from . import playerswap
        swap_name, _ = playerswap.resolve_char(swap_player)  # fail fast on a bad char before forking the chain
    members = []
    member_exits: dict = {}                                  # real -> its donor .eb Field() dests (verbatim)
    degraded: list = []                                      # verbatim members that fell back to declarative
    swap_gesture_warn: dict = {}                             # mname -> scripted-gesture count (will glitch on swap)
    swap_skipped: list = []                                  # verbatim members with no swappable player entry
    for real in members_ids:
        folder = extract.ID_TO_FBG[real]
        donor = str(real)                                    # identify the donor by ID, not the FBG folder --
        #     several field ids can SHARE one folder (the same room at a different story beat, e.g. 52/3008), so
        #     a folder-name lookup is ambiguous + DROPS the member; the id resolves its own scene + .eb exactly.
        area, _ = extract.parse_fbg_folder(folder)
        # verbatim ships its own native scene + the donor's whole .eb, so it forks NATIVE for any area
        mode = "native" if verbatim else ("borrow" if area >= extract.MIN_CUSTOM_AREA else "native")
        mname = name_of[real]
        mdir = out / mname
        mdir.mkdir(parents=True, exist_ok=True)
        needs_export = False
        try:
            if verbatim:
                # the donor's OWN registered textid (a valid MesDB key); shipping its .mes there is an
                # identity override, and same-zone members share it (identical text -> harmless).
                tb = EVENT_ID_TO_MES.get(real, 1073)
                _meta, p = extract.write_native_project(donor, mdir, name=mname, field_id=new_id[real],
                                                        text_block=tb, game=game, id_remap=new_id,
                                                        live_seams=live_seams, verbatim=True)
                member_exits[real] = _meta.get("imported_content", {}).get("field_exits", [])
                if swap_name:                            # play as one char across the chain (per-member swap)
                    try:
                        n = extract.apply_player_swap(p, swap_name, neutralize=neutralize_gestures)
                        if n:
                            swap_gesture_warn[mname] = n
                    except playerswap.NoSwappablePlayer:
                        swap_skipped.append(mname)       # no swappable player entry (e.g. a cutscene member)
                        # a real overflow/corruption ValueError is NOT caught here -> it propagates loudly
            elif mode == "borrow":
                _meta, p = extract.write_field_project(donor, mdir, name=mname, field_id=new_id[real],
                                                       game=game, id_remap=new_id, live_seams=live_seams)
            else:   # area<10: NATIVE fork (own atlas+.bgs, NO .bgx) -- seamless + fully offline (no [Export])
                _meta, p = extract.write_native_project(donor, mdir, name=mname, field_id=new_id[real],
                                                        game=game, id_remap=new_id, live_seams=live_seams)
        except RuntimeError:                                # a field with no usable background atlas (rare)
            if mode == "borrow":
                raise
            # verbatim degrades to a logic-only stub too (loses the verbatim .eb for this one member)
            _meta, p = _emit_logic_only_member(donor, mdir, mname, new_id[real], new_id, live_seams, game, real_id=real)
            needs_export = True
            if verbatim:
                degraded.append(mname)                       # surfaced loudly in the CLI summary (NOT verbatim)
        members.append(Member(real, new_id[real], mname, mode, area, folder,
                              f"{mname}/{p.name}", needs_export))

    edges, seams = _collect_edges_seams(result, members_ids, new_id, name_of)
    # In a verbatim chain the LIVE doors are the donor .eb's retargeted Field() exits -- which include
    # scripted/self warps that aren't walk-in [[edge]]s. Surface every in-chain retarget as an edge so the
    # graph/reachability reflect what was baked into the shipped .eb (else a member reachable only via a
    # retargeted scripted warp reads as UNREACHABLE). Skip self-loops; dedup against the walk-in edges.
    if verbatim:
        have = {(e["frm"], e["to"]) for e in edges}
        for real, exits in member_exits.items():
            for d in exits:
                if d in new_id and d != real and (name_of[real], name_of[d]) not in have:
                    edges.append({"frm": name_of[real], "to": name_of[d], "entrance": 0,
                                  "story_conditional": False})
                    have.add((name_of[real], name_of[d]))
    members.extend(carried)               # keep prior forks the new walk didn't re-discover (no orphan/re-leak)
    members.sort(key=lambda m: m.new_id)  # Fresh fork: ids are id_base+i in walk order, so this is already sorted.
    # A prior row keeps its story flags, and where the rows say none its place in the file, which they are counted from; a
    # net-new member comes after them all.
    at = {m.new_id: i for i, m in enumerate(prior_plan.rows)} if prior_plan else {}
    for m in members:
        m.place = at.get(m.new_id)
        if m.place is not None:
            m.was, m.flags = prior_plan.rows[m.place].was, prior_plan.rows[m.place].flags
    now = {m.new_id for m in members}
    removed = [m for m in prior_plan.rows if m.new_id not in now] if prior_plan else []
    for m in removed:
        m.place = at[m.new_id]
    gone = {m.name for m in removed}
    # Entry: the first-discovered (seed) member, BUT on a stable re-fork keep the PRIOR entry if that member
    # still exists -- a changed discovery order must not silently repoint New Game / the journey entry.
    entry_name = name_of[members_ids[0]]
    if prior_plan and prior_plan.entry_name and any(m.name == prior_plan.entry_name for m in members):
        entry_name = prior_plan.entry_name
    plan = CampaignPlan(name=name, mod_folder=mod_folder, id_base=id_base, flag_base=flag_base,
                        flags_per_field=flags_per_field, entry_name=entry_name,
                        entry_entrance=entry_entrance, members=members, edges=edges, seams=seams,
                        flags=list(prior_plan.flags) if prior_plan else [],      # written by hand: no walk finds them
                        journey=prior_plan.journey if prior_plan else None,
                        battles=list(prior_plan.battles) if prior_plan else [],
                        order=list(prior_plan.order) if prior_plan else [], removed=removed,
                        removed_edges=[e for e in prior_plan.removed_edges if e["frm"] in gone or e["to"] in gone]
                        if prior_plan else [],
                        removed_seams=[s for s in prior_plan.removed_seams if s["frm"] in gone] if prior_plan else [])
    new = [m for m in members if m.place is None]
    for m, flags in zip(new, flags_for(prior_plan or replace(plan, members=[], removed=[]), out, [{}] * len(new))):
        m.flags = flags
    plan.stable_ids = bool(prior_plan)    # transient: re-fork reused the prior donor->id+name map
    plan.reused_ids = sorted(r for r in members_ids if prior and r in prior)   # re-discovered, frozen id
    plan.appended_ids = sorted(r for r in members_ids if not (prior and r in prior))  # net-new this fork
    plan.returned = [m.name for m in prior_plan.removed if m.new_id in now] if prior_plan else []   # found again
    plan.carried = [m.name for m in carried]              # prior forks kept verbatim (not re-discovered)
    plan.carried_missing = [(m.name, m.new_id) for m in carried_missing]  # prior forks whose files vanished
    plan.verbatim = bool(verbatim)        # PERSISTED: gates the declarative-only stacked-door lint (the donor
    #                                       .eb resolves story-conditional doors itself -- nothing to re-author)
    plan.verbatim_degraded = degraded     # transient build-time signal (NOT persisted): verbatim members
    plan.swap_player = swap_name          # transient: --swap-player char applied to every member, + the
    plan.swap_gesture_warn = swap_gesture_warn   # members whose scripted gestures will glitch on the new rig,
    plan.swap_skipped = swap_skipped      # and members with no swappable player entry (left as the donor's)
    plan.neutralized = bool(neutralize_gestures and swap_name)   # those gestures were rewritten to idle (won't glitch)
    (out / "campaign.toml").write_text(render_campaign_toml(plan), encoding="utf-8", newline="\n")
    return plan


#: What stands above the ``[journey]`` table where the kit writes one.
_CARD_SAYS = "# The story that starts here, in entry_field: how it begins, and what a hub shows for it (docs/JOURNEYS.md)."


def set_start(text: str, *, room: str, entrance: int, card: dict, notes: "dict | None" = None, folder=None) -> str:
    """The TEXT of a campaign.toml whose story starts in ``room``, by ``entrance``, as ``card`` says: these keys of the
    ``[journey]`` table, where None takes one out. The keys it does not name stay, and so does the rest of the file with its
    comments. A campaign without the table gets one, unless there is nothing to put in it. ``notes`` = ``{key: comments}`` to
    go above the keys of a new table. ``folder`` = the campaign's, for a new table to say its ``start_flag``. Raises
    :class:`CampaignError` when the file is laid out in a way this can't edit."""
    doc, want, notes = Doc(text), tomllib.loads(text), notes or {}
    head, have = want["campaign"], want.get("journey")
    try:
        for key, value, unsaid in (("entry_field", room, ""), ("entry_entrance", entrance, 0)):
            if head.get(key, unsaid) != value:
                head[key] = value
                doc.set(("campaign",), key, value)
        if have is None:
            card = {k: v for k, v in card.items() if v is not None}
            if card:
                used = _new_start_flag(folder, room) if folder is not None else None
                want["journey"] = card if used is None else {**card, "start_flag": used}
                doc.insert_table(doc.own_end(("campaign",)), [
                    _CARD_SAYS, "[journey]", *(ln for k, said in notes.items() if k not in card for ln in said),
                    *(ln for k, v in card.items() for ln in (*notes.get(k, ()), f"{k} = {fmt(v)}")),
                    *([f"start_flag = {used}   {_USED_SAYS}"] if used is not None else [])])
        else:
            for key, value in card.items():
                if have.get(key) != value:
                    have.pop(key, None)
                    have.update({} if value is None else {key: value})
                    doc.set(("journey",), key, value)
        return edited(doc, want)
    except ValueError as e:
        raise CampaignError(f"{e} docs/JOURNEYS_OLDER.md says what to change by hand.") from None


def write_card(plan: "CampaignPlan", folder, *, name=None, scenario=None) -> bool:
    """Give the campaign in ``folder``, which was just made, the ``[journey]`` card of a story that starts in it. One that has
    a card keeps it (False): its author may have changed it since."""
    if plan.journey is not None:
        return False
    path = Path(folder) / "campaign.toml"
    path.write_text(set_start(path.read_text(encoding="utf-8"), room=plan.entry_name, entrance=plan.entry_entrance,
                              card={"name": name or None, "scenario": scenario}, folder=folder), encoding="utf-8", newline="\n")
    return True


#: What stands behind a new card's ``start_flag``.
_USED_SAYS = "# without a hub, the first room starts the story once. This story flag remembers it."


def _new_start_flag(folder, room: str) -> "int | None":
    """The ``start_flag`` for a new card of the campaign in ``folder``: one of the story flags that its first room has, or
    where all of those are in use one that nothing near it has. None where the rows say no story flags: there a hub moves
    those of the rooms, and one that is written down could end up among another campaign's."""
    from .journey import flags_near
    plan = load_campaign(Path(folder) / "campaign.toml")
    raw = next((raw for _i, m, raw in _member_tomls(plan, folder) if m.name == room), None)
    if not plan.numbered or raw is None:
        return None
    used = flag_uses(plan, folder, names=flags_near(folder).names, broken=True)
    own = pick_member_flag(plan, room, raw, also_taken=used)
    return own if own is not None else next(iter(free_flag_blocks(plan, folder, width=1)), None)


#: What stands behind the two keys that keep the rows of a campaign.toml where they are.
_ORDER_SAYS = "# How the rooms are listed. Their rows below keep their places: their story flags count from there."
_REMOVED_SAYS = "# out of the campaign. The row stays: the story flags of the rooms below count from its place."
_REMOVED_NUMBERED = "# out of the campaign. The row stays: it keeps the room's story flags, so that no other room gets them."
_WAS_SAYS = "# what the room was called before. A mod folder from that time has it under that name."


#: What stands above the ``[[battle]]`` rows where the kit writes the first one, and behind their ``files``.
_BATTLES_SAY = "# The campaign's own battles. They are built, installed and packed together with its rooms."
_FILES_SAY = "# the folder with its map and its files from the game"


def removed_says(plan: "CampaignPlan") -> str:
    """What stands behind ``removed = true`` in a row of this campaign."""
    return _REMOVED_NUMBERED if plan.numbered else _REMOVED_SAYS


def _flag_row_problems(plan: CampaignPlan, folder) -> list:
    """What is wrong with the story flags that the rows say. A save holds all of them, so where one row says some every row
    does, and no two rooms have the same."""
    if not plan.numbered:
        return []
    free, problems, room_at = None, [], {}

    def another() -> str:
        nonlocal free
        free = free_flag_blocks(plan, folder) if free is None else free
        return f", for example flags = {free[0]}" if free else ""
    problems += [f"member {m.name}: its row says no story flags, and the others do. Give it some{another()}."
                 for m in plan.rows if not m.flags]
    for lo, hi, m in plan.flag_blocks():
        if (other := next((room_at[i] for i in range(lo, hi + 1) if i in room_at), None)) is not None:
            problems.append(f"member {m.name}: two of its blocks of {plan.flag_width} story flags overlap (flags = "
                            f"{fmt(list(m.flags))})." if other is m else
                            f"members {other.name} and {m.name} have some of the same story flags ({lo}-{hi}), so what "
                            f"happens in one counts as done in the other. A row that was copied needs a number of its "
                            f"own{another()}.")
        room_at.update((i, m) for i in range(lo, hi + 1))
    return problems


def _q(note: str) -> str:
    """A TOML-safe basic string (drop the only char that would break a quoted value)."""
    return str(note).replace('"', "'")


def render_campaign_toml(plan: CampaignPlan) -> str:
    """The campaign.toml text -- valid TOML (array-of-tables, multi-line): [campaign] header, [[field]]
    members, [[edge]] in-chain graph, [[seam]] non-gateway connections, [initial_flags]. Parseable by
    tomllib (so P3's build-all can load it)."""
    L = ["# Campaign manifest emitted by ff9mapkit import-chain (P2).",
         "# Members are forked real fields with gateways RETARGETED to this chain's own ids.",
         "# [[edge]] = a door that import-chain read in the real game's script. A room's own doors are read from its field.toml.",
         "# [[seam]] = scripted/overworld/menu/portal connections that are NOT live gateways -- author by hand.",
         "",
         _format_stamp("campaign", None if plan.numbered or plan.battles else 1)
         + "   # the campaign.toml format: a newer kit upgrades it, an older one refuses it",
         "",
         "[campaign]",
         f'name            = "{plan.name}"',
         f'mod_folder      = "{plan.mod_folder}"',
         f"id_base         = {plan.id_base}",
         *([] if plan.numbered or (not plan.rows and plan.flag_base == FIRST_SAFE_FLAG) else      # the rows say them
           [f"flag_base       = {plan.flag_base}"]),
         f"flags_per_field = {plan.flags_per_field}",
         f'entry_field     = "{plan.entry_name}"',
         f"entry_entrance  = {plan.entry_entrance}"]
    if plan.order:
        L += [*([] if plan.numbered else [_ORDER_SAYS]), f"order           = {fmt(plan.order)}"]
    if plan.verbatim:                             # verbatim members ship the donor .eb whole -> story-conditional
        L.append("verbatim        = true   # every member ships its donor's whole .eb (real logic + real doors)")
    if plan.journey is not None:
        from .editor.model import _fmt_key, _fmt_value
        L += ["", _CARD_SAYS, "[journey]", *(f"{_fmt_key(k)} = {_fmt_value(v)}" + f"   {_USED_SAYS}" * (k == "start_flag")
                                             for k, v in plan.journey.items())]
    L += ["",
          "# Members id-sorted. Fresh fork: id = id_base + BFS-index. Stable re-fork (--out had a prior",
          "# campaign.toml): a re-discovered donor keeps its prior id+name; net-new donors append above the max."]
    out = {id(m) for m in plan.removed}
    for m in plan.rows:
        L.append("[[field]]")
        L.append(f'name = "{m.name}"')
        L.append(f"source = {m.real_id}")
        L.append(f"id = {m.new_id}")
        L.append(f'mode = "{m.mode}"')
        L.append(f'toml = "{m.toml_rel}"')
        if m.flags:
            L.append(f"flags = {fmt(m.flags[0] if len(m.flags) == 1 else list(m.flags))}")
        if m.needs_export:
            L.append("needs_export = true   # logic-only stub: this field had no usable background atlas")
        if m.was:
            L.append(f"was = {fmt(list(m.was))}   {_WAS_SAYS}")
        if id(m) in out:
            L.append(f"removed = true   {removed_says(plan)}")
        L.append("")
    if plan.battles:
        L.append(_BATTLES_SAY)
    for b in plan.battles:
        L += ["[[battle]]", f"toml = {fmt(b.toml_rel)}", *([f"files = {fmt(b.files)}   {_FILES_SAY}"] if b.files else []), ""]
    if plan.edges or plan.removed_edges:
        L += ["# In-chain connectivity (each = a retargeted live [[gateway]] in the member toml)."]
    for e in [*plan.edges, *plan.removed_edges]:
        L.append("[[edge]]")
        L.append(f'from = "{e["frm"]}"')
        L.append(f'to = "{e["to"]}"')
        L.append(f"entrance = {e['entrance']}")
        if e.get("story_conditional"):
            L.append("story_conditional = true")   # explicit marker -> survives load (NOT inferred from gated_by,
            #                                         which verbatim omits) so a DEGRADED-member lint still fires
            if plan.verbatim:
                # the donor .eb owns this conditional door (if(flag){A}else{B}) -- it's carried verbatim and the
                # engine resolves it at runtime, so there is NOTHING to gate here (informational only).
                L.append("# the donor .eb resolves this story-conditional door at runtime (informational)")
            else:
                L.append('gated_by = ""   # STORY-COND: one doorway, several exits -- one [[gateway]] in the '
                         'member toml, turned by a story flag with `later`'
                         + ("" if plan.numbered else f' (suggest {plan.flag_base + 7})'))
        L.append("")
    if plan.seams or plan.removed_seams:
        L += ["# Seams: NOT live gateways -- scripted teleports / overworld exits / menu / out-of-chain."]
        for s in [*plan.seams, *plan.removed_seams]:
            L.append("[[seam]]")
            L.append(f'from = "{s["frm"]}"')
            L.append('to_real = "WORLDMAP"' if s["to_real"] == "WORLDMAP" else f"to_real = {s['to_real']}")
            L.append(f'kind = "{s["kind"]}"')
            if s.get("to_member"):
                L.append(f'to_member = "{s["to_member"]}"')
            L.append(f'note = "{_q(s["note"])}"')
            L.append("")
    if plan.flags:
        L += ["# Shared NAMED flags -- members gate by NAME (requires_flag = \"<name>\"). Place ABOVE the",
              f"# per-member auto-flag blocks; indices must be in [{FIRST_SAFE_FLAG}, "
              f"{KIT_STANDING_FLOOR}), clear of real-FF9 usage."]
        for fdef in plan.flags:
            L += ["[[flag]]", f'name = "{fdef.get("name", "")}"', f"index = {int(fdef.get('index', 0))}", ""]
    L += ["[initial_flags]", "# GLOB flags pre-set at campaign entry (empty by default)", ""]
    return "\n".join(L)


def _texts_of(value) -> tuple:
    """A list of names, or a single one that somebody wrote without the brackets."""
    return tuple(str(n) for n in (value if isinstance(value, list) else [value] if value else ()))


def _flags_said(row: dict, path) -> tuple:
    """The ``flags`` of a ``[[field]]`` row: where the room's block of story flags starts, or a list of such numbers."""
    said = row.get("flags", [])
    starts = said if isinstance(said, list) else [said]
    if ("flags" in row and not starts) or any(isinstance(n, bool) or not isinstance(n, int) for n in starts):
        raise CampaignError(f"{path}: room {row.get('name')!r} says flags = {fmt(said)}. It should be the number of the "
                            f"room's first story flag, for example flags = {FIRST_SAFE_FLAG}.")
    return tuple(starts)


def _battles_said(data: dict, path) -> list:
    """The ``[[battle]]`` rows."""
    rows, out = data.get("battle", []), []
    if not isinstance(rows, list):
        raise CampaignError(f"{path}: [battle] is written with one bracket. Write [[battle]]: each row is one battle of the "
                            f"campaign.")
    for i, row in enumerate(rows, 1):
        row = row if isinstance(row, dict) else {}
        toml, files = row.get("toml"), row.get("files", "")
        if not isinstance(toml, str) or not toml.strip():
            raise CampaignError(f"{path}: [[battle]] row {i} does not say where its battle is. Write for example "
                                f'toml = "BOSS/battle.toml".')
        if not isinstance(files, str):
            raise CampaignError(f"{path}: [[battle]] row {i} says files = {fmt(files)}. It should be the folder with the "
                                f"battle's map and scene files, for example files = \"BOSS/project\".")
        out.append(Battle(toml, files))
    return out


# ---- P3: load a campaign.toml + build all members into one mod ---------------------------
def load_campaign(path) -> CampaignPlan:
    """Parse a campaign.toml back into a CampaignPlan (the inverse of render_campaign_toml). Members keep
    their FINAL ids + retargeted gateways (those live in the member field.tomls, not here)."""
    data = load_toml(path)   # mtime+size-cached: a journey open loads the same campaign.toml several times
    #                          (lint + overview + flag names); an on-disk edit still re-parses
    if "campaign" not in data:
        raise CampaignError(f"{path}: not a campaign manifest (no [campaign] table)")
    _upgrade_format(data, "campaign", where=Path(path).name, error=CampaignError)
    c, card = data["campaign"], data.get("journey")
    if card is not None and not isinstance(card, dict):
        raise CampaignError(f"{path}: [[journey]] is written with two brackets. Write [journey]: one story starts in a "
                            f"campaign.")
    members, removed = [], []
    for i, f in enumerate(data.get("field", [])):
        (removed if f.get("removed") else members).append(
            Member(real_id=int(f.get("source", 0)), new_id=int(f["id"]), name=f["name"], mode=f.get("mode", "borrow"),
                   src_area=0, folder="", toml_rel=f["toml"], needs_export=bool(f.get("needs_export", False)), place=i,
                   was=_texts_of(f.get("was")), flags=_flags_said(f, path)))
    if not isinstance(c.get("order") or [], list):
        raise CampaignError(f"{path}: [campaign] order must be a list of rooms, e.g. [\"CAVE\", \"HALL\"]")
    order = [str(n) for n in c.get("order") or []]
    at = {name: k for k, name in enumerate(order)}
    members.sort(key=lambda m: at.get(m.name, len(at)))        # a stable sort: the others as the file lists them
    edges = [{"frm": e["from"], "to": e["to"], "entrance": int(e.get("entrance", 0)),
              # the explicit marker (new) OR a legacy gated_by placeholder (back-compat with older forks)
              "story_conditional": bool(e.get("story_conditional")) or ("gated_by" in e)}
             for e in data.get("edge", [])]
    # normalize seams to the in-memory shape (from -> frm), exactly as edges above; render_campaign_toml
    # writes `from`, but _collect_edges_seams/lint/campaign_graph all key on `frm`, so a raw passthrough
    # left loaded seams with `from` (dropping them from the resolved graph + nulling lint messages).
    seams = [{"frm": s.get("frm", s.get("from")), "to_real": s.get("to_real"), "kind": s.get("kind"),
              "note": s.get("note", ""), "to_member": s.get("to_member")}
             for s in data.get("seam", [])]
    gone = {m.name for m in removed} - {m.name for m in members}
    return CampaignPlan(
        name=c.get("name", "CAMPAIGN"), mod_folder=c.get("mod_folder", "FF9CustomMap"),
        id_base=int(c.get("id_base", 4000)), flag_base=int(c.get("flag_base", FIRST_SAFE_FLAG)),
        flags_per_field=int(c.get("flags_per_field", 64)), entry_name=c.get("entry_field", ""),
        entry_entrance=int(c.get("entry_entrance", 0)), members=members,
        verbatim=bool(c.get("verbatim", False)), root=Path(path).parent, journey=card,
        flags=list(data.get("flag", [])), order=order, removed=removed, battles=_battles_said(data, path),
        edges=[e for e in edges if e["frm"] not in gone and e["to"] not in gone],
        removed_edges=[e for e in edges if e["frm"] in gone or e["to"] in gone],
        seams=[s for s in seams if s["frm"] not in gone], removed_seams=[s for s in seams if s["frm"] in gone])


def validate_ids(plan: CampaignPlan):
    """The one campaign-level check P3 owns: ids non-empty, distinct, and in the custom band [4000, 32767]
    (>=4000 per CLAUDE.md; <=32767 because the live fldMapNo is Int16 -> a higher id is unreachable).
    Per-field schema/placement validation runs later inside build_field/validate."""
    if not plan.members:
        raise CampaignError("campaign has no [[field]] members to build")
    ids = [m.new_id for m in plan.members]
    dups = sorted({i for i in ids if ids.count(i) > 1})
    if dups:
        raise CampaignError(f"duplicate member ids {dups} -- EventDB/SceneData are global dicts and collide at launch")
    bad = [i for i in ids if not (4000 <= i <= 32767)]
    if bad:
        raise CampaignError(f"member ids out of range {sorted(set(bad))}: must be 4000-32767 (fldMapNo is Int16)")
    # The engine-RESERVED world-map hole. EventDB[9000..9012] are the world-state dispatchers
    # (EVT_WORLD_WORLD00..12), so a FieldScene there clobbers the world scripts. The journey tier guards it
    # (pack.WORLD_ID_LO/HI), the floorplan pre-flight guards it, and reid refuses to move onto it -- but
    # the CAMPAIGN lane, which every one of those ultimately builds through, did not. A hand-edited manifest
    # or a plain `add-field` walking the allocator up from 8990 lands in it with nothing to say so.
    hole = sorted({i for i in ids if _pack.WORLD_ID_LO <= i <= _pack.WORLD_ID_HI})
    if hole:
        raise CampaignError(
            f"member ids {hole} are in the world-map hole: {_pack.WORLD_ID_LO}–{_pack.WORLD_ID_HI} are used by the "
            "world map; give those members other ids.")
    if _pack.ENDING_ID in ids:
        raise CampaignError(f"member id {_pack.ENDING_ID} is {_pack.ENDING_TEXT}; give that member another id.")


def apply_seed_blocks(raw: dict, blocks: dict) -> None:
    """Merge a journey's MOD-WIDE New Game blocks -- ``start_inventory`` / ``equipment`` from ``[journey.seed]`` and the
    ``player_csv`` bundle from ``[journey.tuning]`` -- into a member's ``FieldProject.raw`` IN PLACE (the bag / equipment
    lists replace, the player CSV blocks EXTEND). They ride the ENTRY member because its build writes those files
    (:func:`ff9mapkit.journey.seed_to_field_blocks` / :func:`ff9mapkit.journey.tuning_to_field_blocks` produce
    ``blocks``); its field.toml on disk is never rewritten, so the fork stays clean and a re-deploy is idempotent. Empty
    ``blocks`` -> no mutation (byte-identical build).

    The journey's STORY STATE (scenario, flags, words, party) is not merged here, and must not be: a room's
    ``[startup]`` runs at every entry, so the story went back to its first beat each time the player walked back into
    the first room. The hub's pick sets it, or :func:`build_campaign` ``journey_start`` sets it once."""
    if not blocks:
        return
    if "start_inventory" in blocks:
        raw["start_inventory"] = blocks["start_inventory"]
    if "equipment" in blocks:
        raw["equipment"] = blocks["equipment"]
    if "player_csv" in blocks:                            # [journey.tuning]: the mod-global player/ability CSV
        for block, rows in blocks["player_csv"].items():  # blocks EXTEND the entry member's same-named blocks (a
            raw[block] = list(raw.get(block, [])) + list(rows)   # fork rarely has its own -> usually just sets them)


def _own_text_blocks(projects) -> None:
    """The dialogue blocks of a campaign that is built for its journey: the lines of a room are filed under the room's own
    id, the one number that no two rooms of a game share. Under the block that their files name, two campaigns that copy
    rooms of one real place would each ship the file of that place, and the game would show the lines of one of them.

    Rooms of the campaign whose files name the same block go on sharing one file, which has the lines of all of them
    (:func:`ff9mapkit.build._reconcile_mes`): under the lowest of their ids. No save goes by these numbers. The game looks
    a room's up whenever it loads the room, in a list that it reads when it starts."""
    rooms: dict = {}
    for p in projects:
        rooms.setdefault(p.text_block, []).append(p)
    for together in rooms.values():
        block = min(p.id for p in together)
        for p in together:
            p.block = block


def shared_flag_names(plan: CampaignPlan, joined) -> dict:
    """``{name: index}`` of the story flags that every room of the campaign can name: its own ``[[flag]]`` table, and
    that of the journey it is in (``joined``). The campaign's own wins on a clash, which journey lint forbids. Raises
    ``ValueError`` on a malformed table of the campaign."""
    return {**_names_around(plan, joined), **collect_flag_defs({"flag": plan.flags})}


def _names_around(plan: CampaignPlan, joined) -> dict:
    """The names from outside the campaign: of the ``journeys.toml`` that lists it, or the stories of the one near it."""
    from .journey import story_names_near
    return joined.flag_names if joined else story_names_near(plan.root)


class MemberOf:
    """What a campaign gives ONE of its rooms, for a room that is checked, built or deployed by itself: the flag names it
    can use, the story flags its unnumbered scenes and events take, and which flags the other rooms set. The same as in
    :func:`build_campaign`, for one save holds both builds of the room.

    Not its dialogue block. A journey files the lines of its rooms under other numbers than some of their files say
    (:func:`_own_text_blocks`), but only in the mod folder that it is deployed into: ``deployfield`` reads the room's there.

    ``i`` = the place of its row (:meth:`CampaignPlan.placed`)."""

    def __init__(self, plan: CampaignPlan, folder, i: int, joined):
        self.plan, self.folder = plan, Path(folder)
        self.journeys_file = joined.file if joined else None
        self.joined = joined
        self.flags = _flags_of_row(plan.at(joined.flag_base if joined else None), i)   # where each block of its flags starts
        self.was = plan.rows[i].was
        self.unread = ""                                   # why the campaign's table of flag names can't be used
        try:
            self.flag_names = shared_flag_names(plan, joined)
        except ValueError as e:
            self.flag_names, self.unread = {}, f"The table of shared flags in {self.folder.name}/campaign.toml: {e}"

    @cached_property
    def settable(self) -> frozenset:
        """The story flags that some room of the campaign sets, and those the whole journey shares."""
        return flags_set(self.plan, self.folder, self.flag_names) | frozenset(_names_around(self.plan, self.joined).values())


def flags_set(plan: CampaignPlan, manifest_dir, names: dict) -> frozenset:
    """The story flags that some room of a campaign sets. ``names`` = the flags that its rooms can name."""
    out: set = set()
    for _i, _m, raw in _member_tomls(plan, manifest_dir):
        try:
            resolve_project_flags(raw, names)
        except _ROOM_ERRORS:                               # a name that nothing defines: that room's own check says so
            continue
        out |= _member_flags_from_toml(raw)[0]
    return frozenset(out)


def waits_for(raw: dict) -> dict:
    """``{story flag: [who]}``: what in a room is only there, or only goes on, once a flag is SET. Its flag names must be
    resolved already."""
    out: dict = {}

    def look(row, who):
        if isinstance(row, dict):
            if "journey" in row:
                who = f"the row of story {row['journey']!r}"
            flag = row.get("requires_flag")
            if isinstance(flag, int) and not isinstance(flag, bool) and row.get("requires_set", True):
                out.setdefault(flag, []).append(who)
            for below in row.values():
                look(below, who)
        elif isinstance(row, list):
            for below in row:
                look(below, who)
    for section, rows in raw.items():
        if isinstance(rows, list):
            for i, row in enumerate(rows):
                name = row.get("name") if isinstance(row, dict) else None
                look(row, f"[[{section}]] {name!r}" if name else f"[[{section}]] #{i}")
        else:
            look(rows, f"[{section}]")
    return {flag: list(dict.fromkeys(who)) for flag, who in out.items()}


def _flags_of_row(plan: CampaignPlan, i: int) -> tuple:
    """:meth:`CampaignPlan.flags_of` the ``i``-th row, for a build of that room: raises where the row says no story flags
    and the others do."""
    m = plan.rows[i]
    if starts := plan.flags_of(m, i):
        return starts
    raise CampaignError(f"room {m.name} has no `flags` in its row of campaign.toml, and the other rooms say theirs. "
                        f"`ff9mapkit lint-campaign` names a free number for it.")


def _member_project(plan: CampaignPlan, i: int, toml_path, flag_names: dict, place=None):
    """The room of row ``i`` as its build reads it (:class:`ff9mapkit.build.FieldProject`): it gates by shared flag NAME,
    and has once-flags of its own so that its auto event/cutscene/choice flags can't alias a sibling's (the
    per-field-counter-resets-per-build bug). Its blocks (:meth:`CampaignPlan.flags_of`) are packed by build._FlagAlloc;
    lint_campaign asserts every block is in the provably-safe band. (A [[chest]]'s opened-flag is NOT auto-packed here --
    build.validate REQUIRES every chest to pin a DEFINED safe-band flag, a named [[flag]] or index; campaign members
    share the flag NAME space, so name it.) ``place`` = what the room is to the campaign's story and to the hub it is
    offered at (:func:`ff9mapkit.journey.places_of`)."""
    from .build import FieldProject
    proj = FieldProject.load(toml_path, flag_names=flag_names, home=place)
    proj.take_flags(plan, _flags_of_row(plan, i))
    proj.was = plan.rows[i].was
    return proj


def _in_its_journey(plan: CampaignPlan, manifest_dir, joined, flag_base, own_text_blocks) -> tuple:
    """``(joined, flag_base, own_text_blocks)`` with which a campaign is built: the player's save holds the story it is in,
    whichever command builds it."""
    joined = joined or _journey_of(plan, manifest_dir)
    if joined and (joined.in_story or joined.is_hub):
        flag_base, own_text_blocks = joined.flag_base if flag_base is None else flag_base, True
    return joined, flag_base, own_text_blocks


def _context(flag_base, own_text_blocks) -> str:
    """What the stamp of a build says about who gave it its numbers. A journey assigns a campaign its flag window and its
    dialogue blocks, and both tiers build into the SAME <campaign>/dist."""
    return "journey" if flag_base is not None or own_text_blocks else "standalone"


def numbers(plan: CampaignPlan, manifest_dir, *, joined=None, flag_base=None, own_text_blocks=False) -> dict:
    """What a save knows the rooms of a campaign by, as a build with the same arguments records it
    (:func:`ff9mapkit.stamp.compute`), worked out from its files alone: the story flags of each room, and the number of its
    story. ``plan`` has passed its lint."""
    from . import stamp
    from .journey import places_of
    joined, flag_base, own_text_blocks = _in_its_journey(plan, manifest_dir, joined, flag_base, own_text_blocks)
    plan, place = plan.at(flag_base), places_of(plan, manifest_dir, joined)
    rooms = []
    for i, m in plan.placed():
        first, *more = _flags_of_row(plan, i)
        rooms.append(SimpleNamespace(name=built_name(manifest_dir, m), id=m.new_id, was=m.was, home=place(m.new_id),
                                     flag_base=first, more_flags=more, flags_per_field=plan.flags_per_field))
    return stamp.compute(rooms, mod_name=plan.mod_folder, context=_context(flag_base, own_text_blocks))


def build_campaign(campaign_path, out=None, *, author="", description="", allow_artless=False,
                   flag_base=None, seed_blocks=None, journey_start=None, own_text_blocks=False, joined=None,
                   adopt=False, allow_reflow=False, newgame=False, game=None) -> dict:
    """Compile every member of a campaign.toml, and every battle it lists, into ONE staged Memoria mod (DictionaryPatch +
    BattlePatch + ModDescription + per-field and per-battle assets), reusing build.build_mod. Returns build_mod's dict +
    ``plan``/``out``. Does NOT deploy (P4). ``out`` defaults to ``<campaign-dir>/dist``.

    ``allow_reflow`` accepts a build that MOVES an existing member's flag window relative to
    this folder's last build (:mod:`ff9mapkit.stamp`). This is the campaign tier's most under-guarded edit:
    a member's window is ``flag_base + i * flags_per_field`` over the place of its row, so deleting or moving a
    ``[[field]]`` row by hand -- or a recompose resetting ``flags_per_field`` -- slides every later member's
    save-persistent bits with nothing to detect it. (:mod:`ff9mapkit.rearrange` does both without moving a row.)

    ``flag_base`` (the JOURNEY assembler's lever): override the campaign's own ``flag_base`` so the journey
    can hand each of its campaigns a NON-OVERLAPPING ``gEventGlobal`` flag window (two campaigns in one
    journey run together -- they must not clobber each other's bits; :mod:`ff9mapkit.journey`). Applied
    before lint, so the per-member auto-flag blocks + the safe-band checks both use the override.

    ``own_text_blocks``: file the dialogue as a journey does (:func:`_own_text_blocks`).

    ``seed_blocks``: a journey's mod-wide New Game blocks (``start_inventory``/``equipment``/``player_csv``), merged
    into the ENTRY member's project before build (:func:`apply_seed_blocks`). ``None`` -> none.

    ``journey_start``: a journey's starting state (a RESOLVED :class:`ff9mapkit.journeystart.Start`) for the ENTRY
    member to set itself, ONCE per save (:func:`ff9mapkit.build._apply_journey_start`). Only for New Game straight into
    that room: through the hub, the pick sets it before the room loads. ``None`` -> the room sets nothing.

    ``joined``: the journey this campaign is built for (:class:`ff9mapkit.journey.Joined`): its rooms may lead into the
    journey's other campaigns, and gate on its flags by name. ``None`` -> a ``journeys.toml`` beside it is looked up. A
    campaign that is in a STORY of that file gets the file's flag window also then, and dialogue blocks of its own: the
    player's save holds that story, whichever command built it.

    ``adopt``: New Game goes straight into the first room of that story, and the hub is installed too."""
    from .build import build_mod
    campaign_path = Path(campaign_path)
    manifest_dir = campaign_path.parent
    plan = load_campaign(campaign_path)
    joined, flag_base, own_text_blocks = _in_its_journey(plan, manifest_dir, joined, flag_base, own_text_blocks)
    if flag_base is not None and plan.numbered:
        raise CampaignError(f"flag_base = {flag_base} does nothing here: each row of {campaign_path.name} says which story "
                            f"flags its room has (flags = N).")
    plan = plan.at(flag_base)                              # journey-assigned disjoint flag window
    lint_errors, lint_warnings = lint_campaign(plan, manifest_dir, joined=joined, game=game)
    if lint_errors:
        raise CampaignError("campaign lint failed:\n  - " + "\n  - ".join(lint_errors))
    out = Path(out) if out else (manifest_dir / "dist")

    from .journey import places_of
    place = places_of(plan, manifest_dir, joined, adopt=adopt)
    campaign_names = shared_flag_names(plan, joined)       # lint already validated the table
    projects = []
    for i, m in plan.placed():
        toml_path = (manifest_dir / m.toml_rel).resolve()      # member subdir -> sidecars resolve via base_dir
        if not toml_path.is_file():
            raise CampaignError(f"member {m.name}: field.toml not found at {toml_path}")
        if m.needs_export and not allow_artless:
            raise CampaignError(
                f"member {m.name} needs in-game art before build: export it once (Memoria.ini [Export] "
                f"Field=1) + re-fork --editable, or pass --allow-artless to build it with no background.")
        proj = _member_project(plan, i, toml_path, campaign_names, place(m.new_id))
        # Do NOT override text_block to a per-member id. The FieldScene textid (6th DictionaryPatch token)
        # MUST already be a key in FF9DBAll.MesDB, or DataPatchers SKIPS the whole scene registration
        # (DataPatchers.cs:392-395 `if (!MesDB.ContainsKey(mesID)) continue;` -- verified in-game: textid
        # 30100 -> "invalid message file ID 30100" -> the field never registers, absent from the debug menu). Empty
        # members ship no .mes, so they keep the kit default 1073 (a real base block in MesDB). Distinct
        # textids only become needed -- AND valid -- once a member SHIPS its own .mes for dialogue; doing
        # that safely (a custom .mes that registers its id in MesDB) is a follow-up, not done here.
        projects.append(proj)

    if own_text_blocks:
        _own_text_blocks(projects)

    # Cross-member flag producers: a member's gate is routinely opened by a SIBLING field's write (one
    # field's cutscene/gateway/event sets the flag another field's door reads -- the campaign norm). The
    # member-scoped lint_logic can only see its own writes, so thread the campaign-wide union in; the true
    # dangling-gate check (no member sets it at all) already ran in lint_campaign above.
    all_produced: set = set(_names_around(plan, joined).values())                # the journey's: another campaign may
    for proj in projects:
        prod, _cons = _member_flags_from_toml(proj.raw)
        all_produced |= prod
    for proj in projects:
        proj.external_settable = frozenset(all_produced)

    # each member's per-member flag_base was set on its FieldProject above; build_script's _FlagAlloc packs
    # that member's auto event/cutscene/choice flags into its own disjoint block (no cross-field alias). A
    # [[chest]] opened-flag is the exception -- it is never auto-allocated; build.validate REQUIRES every chest
    # to define a safe-band flag (a named [[flag]] is campaign-unique by name), so chests can't alias.
    # the entry member's project (by member index) -> precise non-entry lint for the mod-global new-game blocks
    entry_project = next((p for p, m in zip(projects, plan.members) if m.name == plan.entry_name), None)
    if entry_project is not None:                        # the journey's parts that the ENTRY room's build carries
        apply_seed_blocks(entry_project.raw, seed_blocks)
        if journey_start is not None and not journey_start.is_empty:
            from .journeystart import option as _start_option
            entry_project.journey_start = _start_option(journey_start)
    from . import campaignbattles as _battles
    battles, left_out = _battles.for_build(plan, manifest_dir, leave_out=allow_artless)
    from . import newgame as _newgame
    _newgame.clear_override(out)                         # a dist carries the New Game entry only when THIS build
    #                                                      asks for it: a stale one from an earlier --newgame build
    #                                                      would ride a --no-warp deploy into the install
    info = build_mod(projects, out, mod_name=plan.mod_folder, author=author, description=description,
                     entry_project=entry_project, allow_reflow=allow_reflow, battles=battles,
                     stamp_source=str(campaign_path), stamp_context=_context(flag_base, own_text_blocks))
    # [ff9mapkit] fork-fidelity: ForkDonorPatch.txt maps each custom-id fork -> its donor real field id, so
    # the engine's behaviors hardcoded on a real fldMapNo (off-mesh exemptions, cutscene party-shape guards,
    # scroll player-binds -- docs/FORK_IDGATE_MAP.md) still fire for the fork. Read by the patched DataPatchers
    # (memoria-patches/s24-fork-donor-remap); a no-op on a stock engine that doesn't read the file.
    #
    # NOT redundant with build_mod's own emit above, which overwrites -- KEEP BOTH. build_mod derives the donor
    # from each member TOML (build._verbatim_donor_id). Every writer records source_field now (BG-borrow,
    # native, the art-less editable stub and a re-fork with art), but a member toml written before that did not,
    # so build_mod cannot see it -- only plan.members' real_id can. Deleting this write silently drops those
    # members' mappings.
    donor_lines = [f"{m.new_id} {m.real_id}" for m in plan.members
                   if getattr(m, "real_id", None) and m.new_id != m.real_id]
    if donor_lines:
        (Path(out) / "ForkDonorPatch.txt").write_text(
            "# ff9mapkit fork-fidelity: <forkId> <donorRealId>\n" + "\n".join(donor_lines) + "\n",
            encoding="utf-8", newline="\n")
        # RE-STAMP: build_mod finalized the content digest when IT finished, and the line above then
        # rewrote a file inside the dist -- so the digest described a folder that no longer existed and a
        # freshly built campaign reported ForkDonorPatch.txt as drift. (Caught by `verify-build` on its
        # first real build, which is the gate doing its job on the hand that wrote it.) Anything that
        # writes into `out` after build_mod has to refresh the stamp, or the drift check cries wolf --
        # and a drift check nobody believes is not a check.
        from . import stamp as _stamp
        if info.get("stamp"):
            info["stamp"] = _stamp.finalize(info["stamp"], out)
            _stamp.write(out, info["stamp"])
    info["newgame"] = None
    if newgame:                                          # the New Game entry INTO the dist, so a zip carries it
        entry = next((m for m in plan.members if m.name == plan.entry_name),
                     plan.members[0] if plan.members else None)
        if entry is None:
            raise CampaignError("--newgame: the campaign has no members, so there is no room to start in")
        from .config import find_game_path
        ng = _newgame.write_into(out, entry.new_id, game=find_game_path(game))
        if not ng["ok"]:
            raise CampaignError(f"--newgame: {ng['error']}")
        info["newgame"] = ng
        from . import stamp as _stamp
        if info.get("stamp"):                            # it wrote into the dist after build_mod: re-stamp
            info["stamp"] = _stamp.finalize(info["stamp"], out)
            _stamp.write(out, info["stamp"])
    info["plan"] = plan
    info["out"] = str(Path(out).resolve())
    info["warnings"] = list(lint_warnings) + left_out + list(info.get("warnings", []))
    return info


# ---- P5: campaign lint (structural + cross-field flags) ---------------------------------
_CONSUME_KEYS = ("requires_flag", "requires_flag_clear")    # explicit flag READS (gates)
_PRODUCE_KEYS = ("flag", "set_flag")                        # explicit flag WRITES


def _collect_flags(obj, produced: set, consumed: set):
    """Walk a member field.toml dict, collecting EXPLICIT GLOB flag indices (ints) under the gate/set
    keys. Auto-allocated 'once' flags are NOT in the toml (computed at build) -> not seen here; per-member
    auto-allocation is a deferred follow-up, so this is the explicit-flag cross-field check."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in _CONSUME_KEYS and isinstance(v, int):
                consumed.add(v)
            elif k in _PRODUCE_KEYS and isinstance(v, int):
                produced.add(v)
            elif (k == "set_flag" and isinstance(v, (list, tuple)) and v and isinstance(v[0], int)
                  and not isinstance(v[0], bool)):
                # THE DOCUMENTED SHAPE, `set_flag = [index, value]`, is a list, so the int test above never
                # saw it: field A setting a flag that field B's door needs warned "no member sets it -- the
                # gate is permanently locked". A pair that CLEARS (value 0) is not a setter.
                if len(v) < 2 or v[1] not in (0, False):
                    produced.add(v[0])
            else:
                _collect_flags(v, produced, consumed)
    elif isinstance(obj, list):
        for it in obj:
            _collect_flags(it, produced, consumed)


def _flag_roles(obj, latches: set, writes: set, parent=None):
    """Sort a member's numeric flags by what the row DOES with them. ``latches``: a row's own ``flag`` -- the
    bit it owns as its once / opened / state latch (a chest's opened-flag, an explicit once-flag).
    ``writes``: a bit a row sets on the side (``set_flag``, a ``set_flags`` / ``[startup] flags`` entry).
    Reads are neither: gating on a bit never changes it."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "flag" and isinstance(v, int) and not isinstance(v, bool):
                (writes if parent in ("set_flags", "flags") else latches).add(v)
            elif k == "set_flag":
                idx = v[0] if isinstance(v, (list, tuple)) and v else v
                if isinstance(idx, int) and not isinstance(idx, bool):
                    writes.add(idx)
            else:
                _flag_roles(v, latches, writes, k)
    elif isinstance(obj, list):
        for it in obj:
            _flag_roles(it, latches, writes, parent)


def _alloc_of(plan: "CampaignPlan", m: Member, i: int):
    """What hands out the automatic flags of room ``m`` in its build (:class:`ff9mapkit.build._FlagAlloc`), whose row is
    the ``i``-th. None for a row that says no flags where the others do: there is no build of that."""
    from .build import _FlagAlloc
    first, *more = plan.flags_of(m, i) or (None,)
    return None if first is None else _FlagAlloc(first, more=more, width=plan.flag_width)


def free_flag_blocks(plan: "CampaignPlan", folder, count: int = 1, *, width=None, also_taken=()) -> list:
    """The first story flags of ``count`` more blocks for the rooms of the campaign in ``folder``, which nothing near it
    has (:func:`ff9mapkit.journey.flags_near`): behind the last ones that it has, so that a number whose row somebody cut
    out is not the first to be given away; or for its first room where its name says (:func:`ff9mapkit.flags.start_for`; a
    ``flag_base`` in the file is a start that the author chose). Fewer than ``count`` = no more are free. ``width`` = how
    many flags a block has, if not as many as a room's; ``also_taken`` = more that are not free."""
    from . import home, journey
    near = journey.flags_near(folder)
    mine = _own_flags(plan, folder, near.names).union(also_taken)
    roomy = home.floor(home.ROOM_FOR_STORIES)              # above it only once there are no others, and below what the hub keeps
    start = (plan.flags_end if plan.flag_blocks() else plan.flag_base if plan.flag_base != FIRST_SAFE_FLAG else
             start_for(plan.name, below=roomy))
    found: list = []
    for taken, below in ((near.taken | near.beside, roomy), (near.taken | near.beside, KIT_STANDING_FLOOR),
                         (near.taken, KIT_STANDING_FLOOR)):
        found = free_blocks(count, width or plan.flag_width, start=start, taken=taken | mine, below=below)
        if len(found) == count:
            break
    return found


def _own_flags(plan: "CampaignPlan", folder, names=None) -> set:
    """The story flags that the campaign in ``folder`` has: those of its rooms, and those that its files write."""
    return {*(i for lo, hi in plan.flag_spans for i in range(lo, hi + 1)), *flag_uses(plan, folder, names=names, broken=True)}


def shared_flag_reservation(plan: "CampaignPlan", folder) -> "tuple[int, set]":
    """``(floor, reserved)`` for picking the number of a NEW shared flag of the campaign in ``folder``: ``floor`` = where to
    start looking, behind its rooms; ``reserved`` = what something has already."""
    if not plan.numbered:
        return plan.flags_end, set()
    from . import journey
    near = journey.flags_near(folder)
    return (next(iter(free_flag_blocks(plan, folder, width=1)), plan.flags_end),
            near.taken | near.beside | _own_flags(plan, folder, near.names))


def flags_for(plan: "CampaignPlan", folder, rooms) -> list:
    """The ``flags`` of the rows that rooms get in the campaign in ``folder``, for each of ``rooms`` (its tables, as
    :func:`load_room` reads them; ``{}`` for a new one): a block of story flags that nothing has, or as many as its rows
    need. ``()`` for each in a campaign whose rows say none: there they follow from the place of the row
    (:attr:`CampaignPlan.rows`)."""
    from .build import flags_needed
    if plan.rows and not plan.numbered:
        return [() for _ in rooms]
    need = [(flags_needed(raw) - 1) // plan.flag_width + 1 for raw in rooms]
    starts = free_flag_blocks(plan, folder, sum(need))
    if len(starts) < sum(need):
        raise CampaignError(f"there are not enough story flags left for {len(need)} more room{'s'[:len(need) != 1]}, at "
                            f"{plan.flag_width} for each ([campaign] flags_per_field): mods have {FIRST_SAFE_FLAG}-"
                            f"{KIT_STANDING_FLOOR - 1}, for all campaigns that one save can hold.")
    it = iter(starts)
    return [tuple(next(it) for _ in range(n)) for n in need]


def pick_member_flag(plan: "CampaignPlan", member_name: str, raw: dict, *, also_taken=(), others=set) -> "int | None":
    """A free story-flag index for a NEW authored flag in one member's field (a ``[[flag]]`` row, a chest's
    opened-flag): the top free bit of that member's OWN flag blocks. Clear of what the member's file writes down, of
    the automatic once-flags its rows are
    handed, of the campaign's shared flags and of ``also_taken`` (a journey's global flags). ``None`` when
    the member is not in the plan or nothing is free -- the caller leaves the value empty, never guesses.

    WHEN THE BLOCK IS FULL. Where the rows say the rooms' flags, ``None``: the room needs another block
    (:func:`ff9mapkit.savenumbers.another_block`). Where they don't, the first free bit above every member's block. That
    range is every field's fallback, and two full fields were handed the same first number, so there the pick is also
    clear of ``others()``: what the other fields write down.

    WHY THE OWN BLOCK. "The lowest free index" is what every field picked for itself, so every field's
    first flag was the same save bit (8712) -- and in a campaign that bit is the first member's automatic
    cutscene flag. A member's block is the one range no other member's rows are ever handed."""
    from .build import auto_flag_slots
    alloc = next((_alloc_of(plan, m, i) for i, m in plan.placed() if m.name == member_name), None)
    if alloc is None:
        return None
    taken = set(authored_flag_indices(raw)) | set(auto_flag_slots(raw, alloc))
    taken |= {f.get("index") for f in (plan.flags or []) if isinstance(f, dict)}
    taken |= {plan.start_flag, *also_taken}
    own = pick_free_flag(taken, window=alloc.spans, floor=KIT_STANDING_FLOOR)
    return own if own is not None or plan.numbered else pick_free_flag(taken | others(), floor=plan.flags_end)


def _member_flags_from_toml(member_raw: dict):
    """A member's explicit flag writes / reads. A ``[[mechanism]]`` row's ``flag`` is its STATE, written only when it
    is pulled -- by its own press zone or an option naming it -- so a never-pulled mechanism produces nothing (its
    replay just reads the flag another member sets)."""
    produced, consumed = set(), set()
    _collect_flags({k: v for k, v in member_raw.items() if k != "mechanism"}, produced, consumed)
    from .build import _mechanism_refs
    pulled = {ref for _w, ref, _o in _mechanism_refs(member_raw) if isinstance(ref, str)}
    rows = member_raw.get("mechanism")
    for m in rows if isinstance(rows, list) else []:
        if isinstance(m, dict) and isinstance(m.get("flag"), int) and not isinstance(m.get("flag"), bool) and (
                m.get("zone") or (isinstance(m.get("name"), str) and m["name"] in pulled)):
            produced.add(int(m["flag"]))
    return produced, consumed


def persistent_table_conflicts(decls) -> "tuple[list, list]":
    """``(errors, warnings)`` over persistent-table declarations ``[(who, name, tid, values)]`` gathered
    from fields that SHARE ONE SAVE (a campaign's members, or every campaign of a journey). A persistent id
    is save-global and its guard hashes name + length, so one id declared with a different name or length
    is an ERROR (each declaring field's Main_Init re-seeds the others' copy on every alternating entry --
    the player's data never survives). Different seed values on one id, or one name at two ids, WARN."""
    from collections import defaultdict
    errors, warnings = [], []
    by_tid = defaultdict(list)
    by_name = defaultdict(set)
    for who, nm, tid, vals in decls:
        by_tid[tid].append((who, nm, tuple(vals)))
        by_name[nm].add(tid)
    for tid, rows in sorted(by_tid.items()):
        whos = sorted({w for w, _n, _v in rows})
        if len({(nm, len(vals)) for _w, nm, vals in rows}) > 1:
            shown = "; ".join(f"{w}: {nm!r} x{len(vals)}" for w, nm, vals in rows)
            errors.append(f"{', '.join(whos)} declare persistent table id {tid} differently ({shown}) -- "
                          f"a persistent id is save-GLOBAL and its guard hashes name + length, so each "
                          f"field's Main_Init RE-SEEDS the others' copy on every alternating entry (the "
                          f"player's data never survives). Declare it identically everywhere, or give each "
                          f"table its own id.")
        elif len({vals for _w, _n, vals in rows}) > 1:
            warnings.append(f"persistent table {rows[0][1]!r} (id {tid}) seeds different values in "
                            f"{', '.join(whos)} -- whichever the player enters first seeds it")
    for nm, tids in sorted(by_name.items()):
        if len(tids) > 1:
            warnings.append(f"persistent table {nm!r} is declared at different ids {sorted(tids)} -- "
                            f"those are SEPARATE saved tables; give them one id if they are one ledger")
    return errors, warnings


def load_room(path) -> dict:
    """A room's tables as its build reads them: the ``field.toml`` at ``path`` with the ``scene.toml`` beside it joined
    in, because a door may keep its target or its entrance in either. A private copy per call; raises ``OSError``, or a
    ``ValueError`` that names the scene file when that is the one that cannot be read."""
    from .build import _find_scene, _merge_scene
    raw = load_toml(path)
    scene = _find_scene(Path(path), raw)
    return raw if scene is None else _merge_scene(raw, scene)


# what reading a malformed room can raise: it is not there, it is not TOML, or a table is not the shape it should be
_ROOM_ERRORS = (OSError, ValueError, TypeError, AttributeError)


def _member_tomls(plan: CampaignPlan, manifest_dir):
    """``(the place of its row, member, its tables)`` for every member. Unreadable / escaping / missing files are skipped --
    :func:`lint_campaign` reports those, so a check ACROSS campaigns never double-reports or crashes on them."""
    manifest_dir = Path(manifest_dir)
    base = manifest_dir.resolve()
    for i, m in plan.placed():
        p = manifest_dir / m.toml_rel
        if not (_rel_is_clean(m.toml_rel) or _within(base, p, base_resolved=True)) or not p.is_file():
            continue
        try:
            raw = load_room(p)
        except _ROOM_ERRORS:
            continue
        yield i, m, raw


def rooms_for_models(plan: CampaignPlan, manifest_dir, raws: "dict | None" = None) -> dict:
    """``{name: (tables, the folder of its file)}`` of a campaign's rooms, as :mod:`ff9mapkit.campaignassets` takes them.
    ``raws`` = ``{name: tables}``, when already read."""
    if raws is None:
        raws = {m.name: raw for _i, m, raw in _member_tomls(plan, manifest_dir)}
    return {m.name: (raws[m.name], (Path(manifest_dir) / m.toml_rel).parent) for m in plan.members if raws.get(m.name)}


def room_ways(plan: CampaignPlan) -> dict:
    """``{room: [Way]}``: every way out of a campaign's rooms that names the field it leads to, from the rooms' own files
    (:func:`ff9mapkit.idsites.ways`). Empty for a plan that is in no folder yet."""
    from .idsites import ways
    return {m.name: ways(raw) for _i, m, raw in _member_tomls(plan, plan.root)} if plan.root is not None else {}


def connections(plan: CampaignPlan, ways: "dict | None" = None) -> list:
    """Every way from one room of a campaign into another: ``[{"frm", "to", "entrance", "gated", "what"}]``, ``what`` as
    in :class:`ff9mapkit.idsites.Way`. ``entrance`` None = it names none. ``ways``: :func:`room_ways`, when already read.

    The rooms' own files say where their doors lead. An ``[[edge]]`` row of campaign.toml is what ``import-chain`` read in
    the real game's script. It stands only for what the file cannot say -- the entrance of a door that a fork carries as
    it was, the doors of a room whose file cannot be read -- so an old row does not keep a door that was moved or deleted."""
    ways = room_ways(plan) if ways is None else ways
    name_of = {m.new_id: m.name for m in plan.members}
    out, vague = {}, []

    def add(frm, to, entrance, gated, what):       # one row per arrival, open if any of the ways to it is
        c = out.setdefault((frm, to, entrance, what),
                           {"frm": frm, "to": to, "entrance": entrance, "gated": gated, "what": what})
        c["gated"] = c["gated"] and gated

    for frm, w in ((frm, w) for frm, ws in ways.items() for w in ws if w.dest in name_of):
        row = (frm, name_of[w.dest], w.entrance, w.gated, w.what)
        add(*row) if w.entrance is not None else vague.append(row)
    unnamed = {row[:2] for row in vague}
    for e in plan.edges:
        if e.get("frm") not in ways or (e.get("frm"), e.get("to")) in unnamed:
            add(e.get("frm"), e.get("to"), _as_int(e.get("entrance")), bool(e.get("story_conditional")), "door")
    known = {key[:2] for key in out}
    for row in vague:
        if row[:2] not in known:
            add(*row)
    return list(out.values())


def member_persistent_tables(plan: CampaignPlan, manifest_dir) -> list:
    """``[(member name, table name, tid, values)]`` for every persistent table a campaign's members declare."""
    from .content import behaviortoml as _BT
    return [(m.name, nm, tid, vals) for _i, m, raw in _member_tomls(plan, manifest_dir)
            for nm, tid, vals in _BT.persistent_tables(raw)]


_USED_BY = "the start_flag of its card"                      # ... in the words of flag_uses


def flag_uses(plan: CampaignPlan, manifest_dir, *, names=None, broken: bool = False) -> dict:
    """``{flag index: [(automatic, who)]}``: every story flag a campaign writes. The automatic ones are counted as the plan
    has them (:meth:`CampaignPlan.at`); a number written in a file is the same in every journey. ``names`` = the
    journey's own named flags. Raises ``ValueError`` on a malformed ``[[flag]]`` table, or with ``broken`` goes on
    without it."""
    from .build import auto_flag_slots
    uses: dict = {}
    try:
        shared = collect_flag_defs({"flag": plan.flags})
    except ValueError:
        if not broken:
            raise
        shared = {}
    for nm, idx in shared.items():
        uses.setdefault(idx, []).append((False, f"the shared flag {nm!r}"))
    if plan.start_flag not in (None, JOURNEY_START_FLAG):
        uses.setdefault(plan.start_flag, []).append((False, _USED_BY))
    known = {**(names or {}), **shared}
    for i, m, raw in _member_tomls(plan, manifest_dir):
        try:
            resolve_project_flags(raw, extra_names=known)
        except ValueError:                             # a flag name nothing defines: lint_campaign says so
            continue
        alloc = _alloc_of(plan, m, i)
        for idx, row in (auto_flag_slots(raw, alloc) if alloc else {}).items():
            uses.setdefault(idx, []).append((True, f"{m.name}'s {row}"))
        for idx, sections in written_flags(raw).items():
            uses.setdefault(idx, []).extend((False, f"{m.name}'s {section}") for section in sections)
    return uses


def written_flags(raw: dict) -> dict:
    """``{story flag: ["[[event]]", ...]}``: the numbers that a room's own file sets, and in which of its tables. Its flag
    names must be resolved already."""
    out: dict = {}
    for section, rows in raw.items():
        latches, writes = set(), set()
        _flag_roles({section: rows}, latches, writes)
        for idx in latches | writes:
            out.setdefault(idx, []).append(f"[[{section}]]" if isinstance(rows, list) else f"[{section}]")
    return out


def _journey_of(plan: CampaignPlan, manifest_dir):
    """What the ``journeys.toml`` beside a campaign adds to it (:class:`ff9mapkit.journey.Joined`), or None."""
    from .journey import joined_beside
    return joined_beside(manifest_dir, {m.new_id for m in plan.members})


# The build's words for a file that a room reads from the game's own data. It is not in a fresh checkout, and the author
# has not done anything wrong: a warning that says how to make it.
_FROM_THE_GAME = ("[camera] borrow scene not found", "[walkmesh] reference not found")


def room_problems(load) -> tuple:
    """``(errors, warnings)`` of the check that the build starts a room with (:func:`ff9mapkit.build.validate`).
    ``load()`` gives its project."""
    from .build import validate
    try:
        problems = validate(load())
    except ValueError as e:                           # what the build says when it reads the file
        problems = [str(e)]
    except Exception as e:                            # noqa: BLE001 -- the build would stop on it: say so, go on checking
        problems = [f"the build could not read it ({type(e).__name__}: {e})"]
    errors, warnings = [], []
    for p in problems:
        if p.startswith(_FROM_THE_GAME):
            warnings.append(f"{p}. The build needs it" + ("." if "`ff9mapkit " in p or "extract-field" in p else
                            ": `ff9mapkit extract-field <id>` makes it from your own install."))
        else:
            errors.append(p)
    return errors, warnings


def coming(room_toml) -> tuple:
    """How the warnings begin about what the next deploy of a hub's room gets from the game by itself
    (:func:`ff9mapkit.hubroom.provide`)."""
    from .hubroom import lacks
    files = (lacks(room_toml) or (None, ()))[1]
    return tuple(s for s in _FROM_THE_GAME if any(s.startswith(f"[{file}]") for file in files))


def _room_problems(plan: CampaignPlan, manifest_dir, rooms, flag_names: dict, joined=None, fetched=False) -> tuple:
    """The same for the members named in ``rooms``. ``fetched`` = the deploy gets what they lack (:func:`coming`)."""
    from .journey import places_of
    place = places_of(plan, manifest_dir, joined)
    manifest_dir = Path(manifest_dir)
    errors, warnings = [], []
    lacking = [name for name in missing_assets(plan, manifest_dir) if name in rooms]
    for i, m in plan.placed():
        if m.name not in rooms:
            continue
        found = room_problems(lambda: _member_project(plan, i, manifest_dir / m.toml_rel, flag_names, place(m.new_id)))
        if fetched and found[1]:
            found = found[0], [w for w in found[1] if not w.startswith(coming(manifest_dir / m.toml_rel))]
        for said, into in zip(found, (errors, warnings)):
            into += [f"member {m.name}: {p}" for p in said       # one row below stands for all of a fork's missing files
                     if not (m.name in lacking and " not found: " in p)]
    if lacking:
        shown = ", ".join(lacking[:6]) + (f" and {len(lacking) - 6} more" if len(lacking) > 6 else "")
        warnings.append(f"{shown}: files taken from the game are missing, and the build needs them. Run "
                        f"`ff9mapkit fetch-assets <campaign.toml>` to make them from your own install.")
    return errors, warnings


def lint_campaign(plan: CampaignPlan, manifest_dir, *, in_journey: bool = False, joined=None,
                  rooms: bool = False, game=None) -> tuple:
    """Validate a campaign without building. Returns ``(errors, warnings)``; errors abort build-all,
    warnings are advisory. Pure manifest + member-toml read (no game install). For the empty forks
    import-chain produces, the structural checks fire and the flag checks are silent (correct).

    ``joined``: the journey the campaign belongs to (:class:`ff9mapkit.journey.Joined`): which other fields its doors
    may lead to, the ways in from them, and the flags its rooms may gate on by name. A caller that has none in hand gets
    the ``journeys.toml`` beside the campaign, so that a campaign checked, built or deployed on its own is not refused
    over a door or a flag its journey explains. ``in_journey``: the caller reports the ways out into the real game
    itself (:func:`ff9mapkit.journey.lint_manifest`, which knows what the sibling campaigns fork).

    ``rooms``: also run the check that the build starts each room with, so that a room it would refuse is reported here.
    The build itself does not ask for it: it runs that check on each room right after this one.

    ``game``: the install, where the caller knows it. It may have a battle that the campaign does not bring."""
    from collections import defaultdict
    manifest_dir = Path(manifest_dir)
    if joined is None and not in_journey:
        joined = _journey_of(plan, manifest_dir)
    if not in_journey and joined:                        # in a story: the file's numbers, as its build takes them
        plan = plan.at(joined.flag_base)
    keeps = joined.keeps if joined else lambda _lo, _hi=None: None       # where a hub remembers something in a save
    of = f" of {joined.where}" if joined else ""

    def another() -> str:                                 # (what to do is worked out where something is wrong)
        n = joined.free_flag
        return "Give it another number" + (f", for example {n}." if n is not None else ".")

    @cache
    def one_of_the_two(story: bool) -> str:               # a save may hold the room's flags, and that record of a story
        can = [f"the room in its row (flags = {n})" for n in free_flag_blocks(plan, manifest_dir)]
        can += [f"the story in its row (save = {n})" for n in joined.home.free_saves[:1] if story]
        return (f"Give the one that nobody has played yet another number: {', or '.join(can)}." if can else
                "One save has no place for both." + " The story needs a hub of its own." * story)
    errors, warnings = [], []
    names = {m.name for m in plan.members}
    if not in_journey and plan.journey is not None:      # (a journey's check reads the cards itself)
        from .journey import card_problems
        if joined and (why := joined.card_unread({m.new_id for m in plan.members})):
            warnings.append(f"its [journey] table has no effect here, because {why}.")
        elif plan.entry_name in names:
            wrong, said = card_problems(plan, manifest_dir, joined)
            errors += [f"[journey] {w}" for w in wrong]
            warnings += [f"[journey] {w}" for w in said]

    try:                                          # (a) ids non-empty / distinct / in [4000,32767]
        validate_ids(plan)
    except CampaignError as e:
        errors.append(str(e))

    mem_names = [m.name for m in plan.members]    # (a2) names distinct (they key edges/seams + the navigator)
    name_dups = sorted({n for n in mem_names if mem_names.count(n) > 1})
    if name_dups:
        errors.append(f"duplicate member names {name_dups} -- names must be unique "
                      f"(edges/seams + the campaign navigator key on them)")
    gone = {m.name: m for m in plan.removed}      # (a5) rooms taken out: their rows stay, and hold a name and an id
    for m in plan.members:
        if m.name in gone:
            errors.append(f"member {m.name}: a room that was taken out of the campaign (removed = true) has the same name. "
                          f"Rename one of them.")
        if (was := next((r for r in plan.removed if r.new_id == m.new_id), None)) is not None:
            errors.append(f"member {m.name}: id {m.new_id} was {was.name}'s, which was taken out of the campaign: a save "
                          f"made in that room would open in this one. Give {m.name} an id of its own.")
    if stray := [n for n in dict.fromkeys(plan.order) if n not in names and n not in gone]:
        warnings.append(f"[campaign] order names {', '.join(map(repr, stray))}, which the campaign does not have.")

    K = plan.flags_per_field                      # (a3) per-member flag blocks: in the provably-safe band,
    #                                                    clear of real-FF9's chest bitfield + the scratch
    # A WIDTH BELOW 1 IS NOT A SMALL WINDOW, IT IS NO WINDOW. Every check below is written in terms of
    # [lo, hi] = [base + i*K, base + i*K + K - 1], and at K=0 that degenerates to hi = lo - 1: an EMPTY
    # range that satisfies every band test while every member sits on the SAME base, so member 2's
    # cutscene once-flag IS member 1's. Nothing anywhere had a floor -- not load_campaign (:497), not
    # new_campaign, not the CLI -- so `flags_per_field = 0` linted clean and built a campaign whose
    # members all share one bit. Negative K only errored by accident (the window walks DOWN past the
    # safe floor and trips the check below).
    if K < 1:
        errors.append(f"[campaign] flags_per_field = {K} -- a member's flag block must be at least 1 bit "
                      f"wide. At {K} every member's window starts on the SAME bit ({plan.flag_base}), so "
                      f"their auto once-flags are the same flags -> SAVE CORRUPTION. The width must cover "
                      f"the member's own layout: 1 (a [[cutscene]]) + one bit per auto-flagged [[event]], "
                      f"and 33+ if any member has a walk-[[choice]] (choices start after the event block).")
        K = 1                                      # keep the per-member checks below meaningful, not absurd
    blocks = plan.flag_blocks()
    errors += _flag_row_problems(plan, manifest_dir)
    if plan.numbered and plan.flag_base != FIRST_SAFE_FLAG:
        warnings.append(f"[campaign] flag_base = {plan.flag_base} does nothing: each row says which story flags its room has. "
                        f"You can take it out.")
    in_its_row = "Give the room another number in its row (flags = N)."
    for lo, hi, m in blocks:
        if m.name not in names:
            continue
        if lo < FIRST_SAFE_FLAG:
            errors.append(f"member {m.name}: flag block {lo}-{hi} dips below the safe floor "
                          f"{FIRST_SAFE_FLAG} (overlaps real-FF9 flags) -- "
                          + (in_its_row if plan.numbered else "raise [campaign] flag_base."))
        if lo <= READMAIL_PAYLOAD_HI and hi >= MOGNET_LOCK_LO:
            errors.append(f"member {m.name}: flag block {lo}-{hi} intersects real-FF9's Mognet band "
                          f"(locks {MOGNET_LOCK_LO}-{MOGNET_LOCK_HI} / read-mail payload "
                          f"{READMAIL_PAYLOAD_LO}-{READMAIL_PAYLOAD_HI}) -> SAVE CORRUPTION -- "
                          + (in_its_row if plan.numbered else f"set [campaign] flag_base = {FIRST_SAFE_FLAG}."))
        if hi < KIT_STANDING_FLOOR and (plan.numbered or not in_journey) and (k := keeps(lo, hi)):
            errors.append(f"member {m.name}: flag block {lo}-{hi} lies {k.lies(of)}. "
                          + (one_of_the_two(bool(k.story)) if plan.numbered else
                             "A smaller [campaign] flags_per_field needs fewer numbers."))
        elif hi >= KIT_STANDING_FLOOR:
            cap = (KIT_STANDING_FLOOR - plan.flag_base) // K
            errors.append(f"member {m.name}: flag block {lo}-{hi} crosses the kit-standing floor "
                          f"{KIT_STANDING_FLOOR} (the safe-band partition: bits above it belong to the "
                          f"kit's own allocators -- AUTO once-flag bands, the behavior blackboard, siege "
                          f"requests; see flags.py). "
                          + (in_its_row if plan.numbered else
                             f"Max {cap} members at this base/K -- shrink "
                             f"flags_per_field or the member set; do NOT raise flag_base past real saves."))

    try:                                          # (a4) shared [[flag]] names: valid + clear of member blocks
        shared = collect_flag_defs({"flag": plan.flags})
    except ValueError as ex:
        shared, _ = {}, errors.append(f"campaign [[flag]]: {ex}")
    for nm, idx in sorted(shared.items()):
        if (whose := plan.room_with(idx)) is not None:
            errors.append(f"shared flag {nm!r} (index {idx}) falls inside the per-member auto-flag blocks "
                          + (f"-- it is one of {whose.name}'s own. Give it a number that no room has." if plan.numbered
                             else f"[{plan.flag_base}, {plan.flags_end - 1}] -- put shared flags ABOVE them "
                                  f"(>= {plan.flags_end})."))
        elif k := keeps(idx):
            errors.append(f"shared flag {nm!r} (index {idx}) is {k.lies(of)}. {another()}")
        elif idx >= KIT_STANDING_FLOOR:
            errors.append(f"shared flag {nm!r} (index {idx}) sits at/above the kit-standing floor "
                          f"{KIT_STANDING_FLOOR} -- the campaign lane is [{FIRST_SAFE_FLAG}, "
                          f"{KIT_STANDING_FLOOR}); shared flags live there, outside the member blocks.")

    for e in plan.edges:                          # (b) edges resolve to members
        if e.get("frm") not in names:
            errors.append(f"edge from {e.get('frm')!r}: not a campaign member")
        if e.get("to") not in names:
            errors.append(f"edge to {e.get('to')!r}: not a campaign member")
    if plan.members and plan.entry_name not in names:
        errors.append(f"entry_field {plan.entry_name!r} "
                      + ("was taken out of the campaign. Name another first room, or put that one back"
                         if plan.entry_name in gone else "is not a campaign member"))

    for s in plan.seams:                          # (c) seams: frm member; to_real int|WORLDMAP; to_member valid
        tr = s.get("to_real")
        if tr != "WORLDMAP" and not isinstance(tr, int):
            errors.append(f"seam from {s.get('frm')!r}: to_real must be an int or 'WORLDMAP' (got {tr!r})")
        if plan.members and s.get("frm") not in names:
            warnings.append(f"seam from {s.get('frm')!r}: not a campaign member (stale name?)")
        tm = s.get("to_member")
        if tm and tm not in names and tm not in gone:       # one to a room taken out: (e3) says it of the room's own way
            warnings.append(f"seam from {s.get('frm')!r}: to_member {tm!r} is not a member (stale name?)")

    # (c2) LEAK to an UN-FORKED field: a seam whose target no member forks (to_member is None) and that's a real
    # FIELD warp -- a scripted cutscene/ATE Field() or an out-of-chain door. The verbatim fork carries that
    # Field() un-remapped, so the player is sent OUT to the real (un-forked) game; a GREY/unskippable cutscene
    # warp there softlocks the journey (the exact class that warped a forked Dali ATE into Qu's Marsh). Excludes
    # 'menu' (shops return) and 'overworld'/WORLDMAP (an intended world-map boundary). SUPPRESSED inside a
    # multi-campaign journey -- a sibling campaign's field reads as a non-member here; journey.campaign_connectivity
    # is the sibling-aware check there. A seam to a CUSTOM id is no leak: it is how a room declares a way out to a
    # field this campaign does not have.
    if not in_journey:
        bad = sorted({(int(s["to_real"]), s.get("kind"), str(s.get("frm"))) for s in plan.seams
                      if s.get("kind") in ("scripted", "portal")
                      and isinstance(s.get("to_real"), int) and s["to_real"] < 4000 and s.get("to_member") is None})
        forced = [(frm, tid) for tid, k, frm in bad if k == "scripted"]   # carried cutscene/ATE Field() -> softlock
        doors = [(frm, tid) for tid, k, frm in bad if k == "portal"]      # walk-out door -> often the arc's edge
        if forced:
            shown = "; ".join(f"{frm}->{tid}" for frm, tid in forced[:6]) + (" ..." if len(forced) > 6 else "")
            warnings.append(f"{len(forced)} FORCED leak(s) out of the campaign ({shown}) -- a carried cutscene/ATE "
                            f"Field() warps the player to an UN-FORKED field (the real game); a grey/unskippable "
                            f"one SOFTLOCKS. Fork those in (import-chain --whole-zone) or redirect the warp.")
        if doors:
            shown = "; ".join(f"{frm}->{tid}" for frm, tid in doors[:6]) + (" ..." if len(doors) > 6 else "")
            warnings.append(f"{len(doors)} walk-out door(s) to un-forked field(s) ({shown}) -- likely the "
                            f"campaign's edge; fork the next zone, or accept it as the boundary.")

    from .build import SceneFileError
    member_raw = {}                               # (e) member field.toml exists, within the campaign folder
    base = manifest_dir.resolve()                 # once for the whole member loop (a journey lints 800+ members)
    for m in plan.members:
        p = manifest_dir / m.toml_rel
        # a crafted toml_rel ('../..') must not read outside; the lexical screen answers the well-formed
        # case syscall-free, and anything suspicious pays the resolve-based guard (see _rel_is_clean)
        if not (_rel_is_clean(m.toml_rel) or _within(base, p, base_resolved=True)):
            errors.append(f"member {m.name}: field.toml path escapes the campaign folder ({m.toml_rel})")
            continue
        if not p.is_file():
            errors.append(f"member {m.name}: field.toml not found at {p}")
            continue
        try:
            # cached parse, private copy -- (h) resolve_project_flags rewrites this dict in place
            member_raw[m.name] = load_room(p)
        except _ROOM_ERRORS as ex:
            file = "scene.toml" if isinstance(ex, SceneFileError) else "field.toml"
            errors.append(f"member {m.name}: {file} unreadable ({ex})")

    for m in plan.members:                        # (e2) explicit flags must avoid real-FF9's chest band
        raw = member_raw.get(m.name)
        if raw is None:
            continue
        # (e2b) the WIDE Blackboard band is STANDALONE-only, enforced HERE (build_campaign refuses on
        # lint errors -- the contract used to live only in a content/behavior.py comment): its flag
        # window (9520-9759) + byte band (1220-1989, bits 9760-15919) sit INSIDE the campaign lane, and
        # the member's own Main_Init clears its allocations there -- wiping SIBLING members' per-member
        # once-flags in a live save. [siege] desugars to exactly that band (it cannot fit the safe one).
        _bband = (raw.get("behavior") or {}).get("byte_band") if isinstance(raw.get("behavior"), dict) else None
        if _bband == "wide" or isinstance(raw.get("siege"), dict):
            _src = '[behavior] byte_band = "wide"' if _bband == "wide" else "[siege] (it desugars to the wide band)"
            errors.append(f"member {m.name}: {_src} -- the wide Blackboard band (flags 9520-9759 + bytes "
                          f"1220-1989) overlaps the campaign per-member flag windows in "
                          f"[{FIRST_SAFE_FLAG}, {KIT_STANDING_FLOOR}); this member's Main_Init would "
                          f"clear sibling members' once-flags -> SAVE CORRUPTION. Wide-band behavior / "
                          f"[siege] fields are STANDALONE-only (content/behavior.py).")
        prod, cons = _member_flags_from_toml(raw)
        for idx in sorted(prod | cons):
            if MOGNET_LOCK_LO <= idx <= READMAIL_PAYLOAD_HI:
                errors.append(f"member {m.name}: explicit flag {idx} is inside real-FF9's Mognet band "
                              f"(locks {MOGNET_LOCK_LO}-{MOGNET_LOCK_HI} / read-mail payload "
                              f"{READMAIL_PAYLOAD_LO}-{READMAIL_PAYLOAD_HI}) -> SAVE CORRUPTION -- use "
                              f"an index in [{FIRST_SAFE_FLAG}, {SAFE_CUSTOM_END}).")
            elif k := keeps(idx):
                errors.append(f"member {m.name}: explicit flag {idx} is {k.lies(of)}. {another()}")
            elif idx >= FIRST_SAFE_FLAG and idx >= CHOICE_SCRATCH_FLOOR:
                warnings.append(f"member {m.name}: explicit flag {idx} is at/above the choice-scratch floor "
                                f"{CHOICE_SCRATCH_FLOOR} (engine-owned) -- pick a lower index.")

    # (e4) PERSISTENT TABLES are save-GLOBAL: a `persist = true` [[behavior.table]] id is one saved vector
    #      shared by EVERY member that declares it, and its guard hashes name + length. Two members that
    #      declare one id with a different name or length re-seed each other's copy on every alternating
    #      entry -- the player's data never survives, and no single member's build can see it. (A journey
    #      runs the same check ACROSS its campaigns -- journey.lint_manifest (g3).)
    from .content import behaviortoml as _BT
    _decls = [(f"member {m.name!r}", nm, tid, vals)
              for m in plan.members if member_raw.get(m.name) is not None
              for nm, tid, vals in _BT.persistent_tables(member_raw[m.name])]
    _perr, _pwarn = persistent_table_conflicts(_decls)
    errors.extend(_perr)
    warnings.extend(_pwarn)

    # (e5) [[prop]] motion is NOVEL-FIELD ONLY (content/motion.py, THE NOVEL-FIELD LAW): 0xAD/0x87 carry per-field
    #      hotfix branches keyed on the engine's EFFECTIVE id, and build_campaign writes a forked member's
    #      ForkDonorPatch line from THIS manifest's `source` -- so the effective id becomes the donor's even when
    #      the member toml records no donor that build.validate could see (a toml written before source_field
    #      was). Only the manifest knows; build_campaign runs this lint first, so lint and build-all agree.
    from .content import motion as _motion, photo as _photo
    for m in plan.members:
        raw = member_raw.get(m.name)
        if raw is not None and m.real_id and m.real_id != m.new_id and _motion.any_motion(raw):
            errors.append(f"member {m.name}: [[prop]] motion on a FORKED member (donor field {m.real_id} -> "
                          f"{m.new_id}) -- motion is novel fields only. THE NOVEL-FIELD LAW: 0xAD/0x87 carry "
                          f"per-field hotfixes keyed on the effective id, which the campaign's "
                          f"ForkDonorPatch.txt makes the donor's ({m.real_id}); forks are rung 2. Drop the "
                          f"motion, or author the room as a novel member.")
        if raw is not None and m.real_id and m.real_id != m.new_id and _photo.any_photo(raw):
            errors.append(f"member {m.name}: [photo] on a FORKED member (donor field {m.real_id} -> {m.new_id}) -- "
                          f"photo mode is novel fields only: the campaign's ForkDonorPatch.txt makes the effective "
                          f"id the donor's ({m.real_id}), so the engine's pan box and widescreen width would be the "
                          f"donor's; forks are rung 2. Drop [photo], or author the room as a novel member.")

    # (e3) MANIFEST <-> ARTIFACT reconciliation -- the only check here that compares the manifest to the files
    #      it describes; everything else validates the manifest's own model against itself. A member's field id
    #      is stored TWICE (the [[field]] id row here, and the member's own [field] id) and the two are read by
    #      DIFFERENT consumers: build_mod registers the MEMBER's copy as `FieldScene <id> ...` while
    #      deploy.resolve_entry wires New Game / the journey entry from the MANIFEST's. Disagreement boots the
    #      mod at an id nothing registered -- a null-.eb black screen on the first frame, with every other gate
    #      green. Door targets are the same class one level down: an id move that misses a [[gateway]] to or a
    #      retarget value leaves a live door pointing at an id no member owns. Both are pure dict reads over
    #      member_raw, which (e) already parsed.
    member_ids = {m.new_id for m in plan.members}
    seam_reals = {s["to_real"] for s in plan.seams if isinstance(s.get("to_real"), int)}
    known_dests = member_ids | seam_reals

    # The door-target list is NOT local to this lint. `ff9mapkit.reid` rewrites the same keys when a
    # campaign moves band, and while the two tables were maintained separately they drifted: an id-bearing
    # key present in one and absent from the other means reid strands a door at a retired id and THIS check
    # then certifies the result clean. One owner (:mod:`ff9mapkit.idsites`), both read it.
    from .idsites import dest_ids as _dest_ids
    gone_ids = {m.new_id: m.name for m in plan.removed}
    beside = None                                 # id -> the room of a campaign beside this one: read when needed

    for m in plan.members:
        raw = member_raw.get(m.name)
        if raw is None:
            continue
        fblock = raw.get("field")
        fid = fblock.get("id") if isinstance(fblock, dict) else None
        if fid is None:
            errors.append(f"member {m.name}: its field.toml has no [field] id, but the manifest assigns it "
                          f"{m.new_id} -- the build registers the MEMBER's id, so nothing would claim "
                          f"{m.new_id} and every door into it black-screens. Set `id = {m.new_id}`.")
        elif isinstance(fid, bool) or not isinstance(fid, int):
            errors.append(f"member {m.name}: [field] id = {fid!r} is not an integer field id "
                          f"(the manifest assigns {m.new_id}).")
        elif int(fid) != m.new_id:
            errors.append(f"member {m.name}: MANIFEST/ARTIFACT id mismatch -- campaign.toml says {m.new_id}, "
                          f"{m.toml_rel} says [field] id = {int(fid)}. The build registers {int(fid)} while "
                          f"the entry/journey wiring targets {m.new_id}, so the mod boots at an unregistered "
                          f"id (null .eb -> black screen). Make them agree (both files, plus every "
                          f"[[gateway]] to / retarget value that names this member).")
        for what, dest, is_way in _dest_ids(raw):
            if dest in gone_ids and dest not in member_ids:
                errors.append(f"member {m.name}: {what} {dest} leads to {gone_ids[dest]}, which was taken out of the "
                              f"campaign: "
                              + ("walking in would end on a black screen. " if is_way else
                                 "a lost fight would end on a black screen. ")
                              + f"Lead it to another room, or put {gone_ids[dest]} back.")
                continue
            if dest in known_dests:
                continue
            if dest < 4000:       # a REAL FF9 field: a leak out to the un-forked game -- the (c2) class, advisory
                #                   (a defeat may well wake the party in one: nobody walks there, so there is no door to fork)
                if is_way and not in_journey:     # there the journey's own leak check says it
                    warnings.append(f"member {m.name}: {what} {dest} is a REAL (un-forked) field -- walking that "
                                    f"door leaves the campaign into the live game. Fork it in "
                                    f"(import-chain --whole-zone), or declare it as a [[seam]] if it is the "
                                    f"campaign's intended edge.")
                continue
            if (dest in joined.fields) if joined else in_journey:
                continue          # a room of another campaign of the journey, or its hub: installed beside this one
            if beside is None:
                near = sibling_campaigns(manifest_dir)
                beside = {o.new_id: f"{o.name} of campaign {folder!r}" for folder, other in near for o in other.members}
                # the first rooms whose card counts as used as soon as this campaign's is, or as the hub has been seen
                used = {plan.start_flag, JOURNEY_START_FLAG if joined and joined.in_story else None} - {None}
                late = {o.new_id: other.start_flag for _folder, other in near if other.start_flag in used
                        for o in other.members if o.name == other.entry_name}
            if dest in beside:    # a campaign beside this one has it: one deploy of both, or one each
                warnings.append(f"member {m.name}: {what} {dest} leads to {beside[dest]}, which this campaign does "
                                f"not install: deploy that one too, or {'the door' if is_way else 'a lost fight'} ends on "
                                f"a black screen. "
                                + (f"A story of {joined.where} that lists both" if joined else
                                   "A journeys.toml that lists both") + " installs them together (deploy-journey)."
                                + (f" The story of its card doesn't start there either: story flag {late[dest]}, which "
                                   f"says that it has, is set by then. Give it a start_flag of its own." if dest in late
                                   else ""))
            else:                 # a CUSTOM-band id no member owns and no seam declares -> a stale target,
                #                   the exact residue an id move leaves behind
                errors.append(f"member {m.name}: {what} {dest} -- no member of this campaign has that id "
                              f"(members: {min(member_ids)}..{max(member_ids)})"
                              + (f", nothing else in {joined.where} has it," if joined else "")
                              + " and no [[seam]] declares it. "
                              + ("A custom-band door to an id nothing registers black-screens on walk-in; this "
                                 "is what a half-finished id move leaves behind. Retarget it to a member id, "
                                 "or declare the crossing as a [[seam]]." if is_way else
                                 "A lost fight here would warp the party to a field nothing registers (a black screen). Give "
                                 "it a member's id, or the id of one of the game's own fields, in every room that carries "
                                 "this [deathrules] block."))

    from . import campaignbattles as _battles      # (e6) the campaign's own battles, and those that its rooms start
    for said, into in zip(_battles.problems(plan, manifest_dir, member_raw, joined=joined, game=game), (errors, warnings)):
        into += said

    from . import campaignassets as _assets        # (e7) two models on one number, and songs that nothing here brings
    errors += _assets.clashes(_assets.models_of(rooms_for_models(plan, manifest_dir, member_raw)))
    warnings += _assets.songs_not_brought(member_raw, _assets.own_songs(
        [(m.new_id, member_raw.get(m.name) or {}) for m in plan.members]) | (joined.songs if joined else set()))

    for nm in plan.needs_export:                  # (f) artless members
        warnings.append(f"member {nm}: needs in-game art ([Export] Field=1) before a real build")

    # (g) a stacked story-conditional door -- DECLARATIVE gateways only. A VERBATIM member ships the donor
    #     .eb whole, so its if(flag){A}else{B} door is carried + resolved by the engine (nothing authored to
    #     gate -> the warning would be a false positive). BUT a DEGRADED member (needs_export: a logic-only stub)
    #     re-authors its gateways declaratively even in a verbatim chain, so it still needs the advice.
    #     The manifest only says the real door HAS several exits; the member's file says what was made of it.
    #     Settled = something in the file leads to every one of them (a [[gateway]]'s `to` or `later` row, a door
    #     carried whole), and no two [[gateway]] rows share a spot (the engine asks one region per spot, whatever
    #     its gate says -- content.gateway.later_exits).
    from .content.gateway import one_spot_groups as _one_spot_groups
    degraded = set(plan.needs_export)
    stacked = defaultdict(list)
    for e in plan.edges:
        frm = e.get("frm")
        if e.get("story_conditional") and (not plan.verbatim or frm in degraded):
            stacked[frm].append(e.get("to"))
    id_of = {m.name: m.new_id for m in plan.members}
    for frm, tos in stacked.items():
        raw = member_raw.get(frm)
        if len(tos) < 2 or raw is None:
            continue
        led = {dest for _what, dest, is_way in _dest_ids(raw) if is_way}
        missing = [t for t in dict.fromkeys(tos) if id_of.get(t) not in led]
        twice = _one_spot_groups(raw.get("gateway"))
        if missing or twice:
            why = (f"nothing in its field.toml leads to {', '.join(map(str, missing))}" if missing else
                   "two of its [[gateway]] rows stand on one spot, and only one of them can ever answer")
            warnings.append(f"member {frm}: {len(tos)} stacked same-zone exits (story-conditional) -- {why}. The "
                            f"real door picks its exit by the story: make it ONE [[gateway]] whose `to` is where "
                            f"it leads first, with later = [{{ requires_flag = ..., to = ... }}] for the rest")

    # (g2) per-door ARRIVAL coverage -- the destination-side half of the entrance contract (the field-entry
    #      arc, studies/field-entry). Every connection carries the entrance its gateway WRITES (D8:2 before
    #      Field()); a synthesized/declarative member reads it only through its [[player.arrival]] rows --
    #      with none, every door lands on the one [player] spawn (the collapse a real field never has).
    #      A VERBATIM member ships the donor .eb whole (its real arrival table is carried), so only
    #      DEGRADED members are audited in a verbatim chain -- and rows ON a carried verbatim member are
    #      dead weight (the verbatim composition never reads [player] face/arrival). A verbatim fork that somebody
    #      put into a campaign of their own is one too: there only the room itself says so.
    from .idsites import ways as _ways
    name_of = {m.new_id: m.name for m in plan.members}
    inbound = {}                                   # member -> {entrance: {frm, ...}}
    # a scene, a menu row, a ladder or a lift that leads here and NAMES its arrival is a way in like a door. One
    # that names none arrives by whatever entrance the last door wrote, so it says nothing about this room's rows.
    for c in connections(plan, {nm: _ways(raw) for nm, raw in member_raw.items()}):
        if c["to"] in names and c["entrance"] is not None:
            inbound.setdefault(c["to"], {}).setdefault(c["entrance"], set()).add(
                str(c["frm"]) + ("" if c["what"] == "door" else f"'s {c['what']}"))
    if joined and (degraded or not plan.verbatim):
        for who, dest, ent in joined.ways_in:      # ... and so is one from another campaign of the journey
            if dest in name_of:
                inbound.setdefault(name_of[dest], {}).setdefault(ent, set()).add(who)
    entry_ent = int(plan.entry_entrance or 0)      # the campaign itself ENTERS through its entry member ...
    if plan.entry_name in names and (joined is None or joined.starts_here):   # ... unless its journey starts elsewhere
        inbound.setdefault(plan.entry_name, {}).setdefault(entry_ent, set()).add("<campaign entry>")
    for m in plan.members:
        raw = member_raw.get(m.name)
        if raw is None:
            continue
        rows = (raw.get("player") or {}).get("arrival") or []
        covered = {int(r["entrance"]) for r in rows if isinstance(r, dict) and r.get("entrance") is not None}
        if "verbatim_eb" in raw or (plan.verbatim and m.name not in degraded):
            if rows:
                warnings.append(f"member {m.name}: [[player.arrival]] rows are IGNORED on a verbatim member "
                                f"-- the donor .eb carries its own real per-door arrival table (use "
                                f"[[logic_edit]] to move a donor arrival)")
            continue
        ins = inbound.get(m.name, {})
        if not rows:
            if len(ins) >= 2:
                doors = ", ".join(f"{e} (from {'/'.join(sorted(ins[e]))})" for e in sorted(ins))
                warnings.append(f"member {m.name}: {len(ins)} doors arrive here with distinct entrances "
                                f"[{doors}] but it has no [[player.arrival]] rows -- every door lands on "
                                f"the one [player] spawn. Add a row per entrance for per-door arrival.")
            elif len(ins) == 1:
                (ent, srcs), = ins.items()
                if len(srcs) >= 2:
                    warnings.append(f"member {m.name}: {len(srcs)} doors ({'/'.join(sorted(srcs))}) all "
                                    f"arrive with entrance {ent} -- the destination can't tell them apart. "
                                    f"Give each source [[gateway]] a distinct entrance= and add "
                                    f"[[player.arrival]] rows for per-door arrival. (advisory)")
            continue
        for ent in sorted(set(ins) - covered):
            warnings.append(f"member {m.name}: inbound entrance {ent} (from {'/'.join(sorted(ins[ent]))}) "
                            f"has no [[player.arrival]] row -- that door falls through to the default "
                            f"[player] spawn. (advisory)")
        for ent in sorted(covered - set(ins) - ({entry_ent} if m.name == plan.entry_name else set())):
            warnings.append(f"member {m.name}: [[player.arrival]] entrance {ent} is not routed here by any door "
                            f"of the campaign (inbound: {sorted(ins) if ins else 'none'}) -- a typo, or a "
                            f"door outside this campaign? (advisory)")

    # journey-GLOBAL flag names (manifest [[flag]]) are resolvable here too -- a member may gate on a
    # cross-CAMPAIGN flag SET by a sibling campaign (or the [journey.seed]); without them the member's
    # `requires_flag = "<journey-global>"` mis-reads as "unknown flag name" and BLOCKS the deploy (the
    # exact lint/build disagreement that broke the journey-global tier). The campaign's own name wins.
    jglobal = dict(_names_around(plan, joined))                 # name -> absolute index
    known = {**jglobal, **shared}

    if not errors:                                 # (h) cross-field flag dependencies (NAME gates included)
        jglobal_idx = set(jglobal.values())
        producers, consumers = {}, []
        for m in plan.members:
            raw = member_raw.get(m.name)
            if raw is None:
                continue
            try:                                   # resolve member-own + shared + journey-global NAME gates ->
                resolve_project_flags(raw, extra_names=known)   # indices, so a name dependency is seen (not skipped)
            except ValueError as ex:               # a gate on a name defined NOWHERE -> the build would fail too
                errors.append(f"member {m.name}: {ex}")
                continue
            prod, cons = _member_flags_from_toml(raw)
            for idx in prod:
                producers.setdefault(idx, set()).add(m.name)
            for idx in cons:
                consumers.append((idx, m.name))
        for idx, who in consumers:
            if idx in producers:
                continue
            if idx not in jglobal_idx:
                warnings.append(f"member {who}: requires explicit flag {idx}, but no member sets it -- "
                                f"the gate is permanently locked")
            elif joined and idx not in joined.sets:   # the journey's own: any room of the file may set it
                name = next(nm for nm, i in jglobal.items() if i == idx)
                warnings.append(f"member {who}: requires the flag {name!r} ({idx}) of {joined.where}, but nothing sets it: "
                                f"no room of its campaigns, and no story's start -- the gate is permanently locked")
        declared = set(shared.values()) | jglobal_idx
        chest_twice, _first = set(), {}            # a bit two members' CHESTS latch: (h2) names the chests,
        for m in plan.members:                     # which says more than "written by multiple members"
            rows = (member_raw.get(m.name) or {}).get("chest")
            for ch in rows if isinstance(rows, list) else []:
                f = ch.get("flag") if isinstance(ch, dict) else None
                if isinstance(f, int) and not isinstance(f, bool) and _first.setdefault(f, m.name) != m.name:
                    chest_twice.add(f)
        for idx, who in sorted(producers.items()):
            # a declared shared flag is MEANT to be written by several members
            if len(who) >= 2 and idx not in declared and idx not in chest_twice:
                warnings.append(f"explicit flag {idx} written by multiple members {sorted(who)} -- "
                                f"unintended cross-field coupling (use distinct indices)")

        # (h2) ONE SAVE BIT, ONE MEANING. Everything above reads an explicit index as "a flag two fields
        #      agreed to share". Nothing asked whether it is ALSO a bit the build hands out by itself: each
        #      member's rows without a `flag` take automatic once-flags from the bottom of that member's
        #      block, and a member's allocator does NOT step around authored flags (its block layout must
        #      stay byte-stable). So a chest flag typed as 8712 -- the number the Workspace minted first in
        #      every field, and the one the build's own message suggested -- IS the first member's cutscene
        #      once-flag. The campaign's own table was held clear of the blocks by (a4); a member's file
        #      never was.
        from .build import auto_flag_slots
        own = {}                                   # member -> its blocks, in words
        for lo, hi, m in blocks:
            own[m.name] = own[m.name] + f", {lo}-{hi}" if m.name in own else f"{lo}-{hi}"
        auto_owner = {}                            # index -> (member, the row the build hands it to)
        for i, m in plan.placed():
            raw, alloc = member_raw.get(m.name), _alloc_of(plan, m, i)
            if raw is None or alloc is None:
                continue
            for idx, row in auto_flag_slots(raw, alloc).items():
                auto_owner.setdefault(idx, (m.name, row))
        named = {}                                 # index -> {name: [who declares it]}
        for nm, idx in shared.items():
            named.setdefault(idx, {}).setdefault(nm, []).append("the campaign")
        for nm, idx in jglobal.items():
            named.setdefault(idx, {}).setdefault(_flag_norm(nm), []).append("the hub")
        chest_at = {}                              # index -> [(member, row)]
        for m in plan.members:
            raw = member_raw.get(m.name)
            if raw is None:
                continue
            its_own = f"{m.name}'s own block ({own.get(m.name, 'its row says none')})"
            latches, writes = set(), set()
            _flag_roles(raw, latches, writes)
            for idx in sorted(latches | writes):
                hit = auto_owner.get(idx)
                if hit is None:
                    continue
                whose = "its own" if hit[0] == m.name else f"member {hit[0]}'s"
                if idx in latches:
                    errors.append(f"member {m.name}: flag {idx} is a row's own latch here AND {whose} automatic "
                                  f"once-flag ({hit[1]}) -- one save bit, two meanings: when either happens "
                                  f"the other counts as done (SAVE CORRUPTION). Move it to a free bit of "
                                  f"{its_own}, or give {hit[1]} in {hit[0]} an "
                                  f"explicit `flag = N`.")
                else:
                    warnings.append(f"member {m.name}: set_flag writes {idx}, which is {whose} automatic "
                                    f"once-flag ({hit[1]}) -- setting it marks that row as already done. If "
                                    f"that is the point, give the row an explicit `flag = N` so the number "
                                    f"cannot move. (advisory)")
            rows = raw.get("chest")
            for k, ch in enumerate(rows if isinstance(rows, list) else []):
                f = ch.get("flag") if isinstance(ch, dict) else None
                if not isinstance(f, int) or isinstance(f, bool):
                    continue
                chest_at.setdefault(f, []).append((m.name, f"[[chest]] #{k}"))
                if (room := plan.room_with(f)) is not None and room.name != m.name and f not in auto_owner:
                    other = room.name
                    warnings.append(f"member {m.name}: [[chest]] #{k} flag {f} sits in member {other}'s flag "
                                    f"block ({own[other]}) -- "
                                    + ("that room was taken out of the campaign, and a save from before may have the bit "
                                       "set. " if other in gone else
                                       "free today, but that member's next automatic once-flag can land on it. ")
                                    + f"Use a free bit of {its_own}. (advisory)")
            frows = raw.get("flag")
            for fd in frows if isinstance(frows, list) else []:
                if (isinstance(fd, dict) and fd.get("name") is not None and isinstance(fd.get("index"), int)
                        and not isinstance(fd.get("index"), bool)):
                    named.setdefault(fd["index"], {}).setdefault(_flag_norm(fd["name"]), []).append(
                        f"member {m.name}")
        if (start := plan.start_flag) not in (None, JOURNEY_START_FLAG):
            also = [who for _auto, who in flag_uses(plan, manifest_dir, names=jglobal, broken=True)[start] if who != _USED_BY]
            also += [f"the shared flag {nm!r} of the journeys.toml" for nm, idx in sorted(jglobal.items()) if idx == start]
            wrong = (f"is the number of {also[0]} too, so when one of the two happens the other counts as done" if also else
                     f"lies {k.lies(of)}" if (k := keeps(start)) else "")
            if wrong:
                free = _new_start_flag(manifest_dir, plan.entry_name)
                errors.append(f"[journey] start_flag = {start} {wrong}. Give the card another"
                              + (f", for example {free}." if free is not None else "."))
        for idx, names_at in sorted(named.items()):
            if len(names_at) > 1:
                shown = "; ".join(f"{nm!r} in {', '.join(sorted(set(who)))}"
                                  for nm, who in sorted(names_at.items()))
                errors.append(f"flag index {idx} carries {len(names_at)} different names -- {shown}. Two "
                              f"different flags cannot share one save bit (setting either sets both); give "
                              f"each its own index.")
        for f, rows in sorted(chest_at.items()):
            if len({mem for mem, _row in rows}) > 1:
                shown = " and ".join(f"{mem} {row}" for mem, row in rows)
                warnings.append(f"{shown} share opened-flag {f} -- looting one leaves the other open and "
                                f"empty. Give each chest its own flag, unless picking one of them is the "
                                f"point. (advisory)")

    if joined is None and not in_journey:          # (h2) no journey has it, but its rooms offer those near it
        from .hometoml import offers
        from .journey import flags_beside
        if any(offers(raw) for raw in member_raw.values()):
            errors += flags_beside(plan, manifest_dir)

    if rooms:                                      # (i) what the build would stop at in each room
        room_errors, room_warnings = _room_problems(plan, manifest_dir, member_raw, known, joined,
                                                    fetched=in_journey and bool(joined) and joined.is_hub)
        errors += [e for e in room_errors if e not in errors]     # both find a flag name that nothing defines
        warnings += room_warnings
    return errors, warnings


# ---- read-only resolved graph (the campaign-workspace view; pure, no game) ---------------
@dataclass
class GraphNode:
    """A member resolved into its place in the chain: its live in/out doors (to member NAMES, not raw ids)
    + onward seams, plus reachability/leaf flags. A derived view: nothing here that isn't in the campaign's own files.

    A seam leads out of the campaign: a ``[[seam]]`` row (:func:`leads_to` says where), or a way out of the room's file
    that leads to a place without a field id, which it names as ``place`` ("the hub", "the world map")."""
    name: str
    new_id: int
    real_id: int
    mode: str
    needs_export: bool
    is_entry: bool
    reachable: bool                 # reachable from the entry via LIVE edges (seams don't count)
    dead_end: bool                  # no onward connection at all (no edges, no seams)
    out_edges: list                 # [{"to": name, "entrance": int|None, "gated": bool}]  (None = it names none)
    in_edges: list                  # [{"frm": name, "entrance": int|None, "gated": bool}]
    seams: list                     # [{"to_real": int|"WORLDMAP", "kind": str, "note": str, "to_member", "place"}]


@dataclass
class CampaignGraph:
    """The whole campaign resolved for navigation/visualization: members as GraphNodes (in BFS-id order) +
    the campaign-level findings a workspace UI surfaces (unreachable members, dead-ends, dangling edges)."""
    entry: "str | None"             # resolved entry member name (falls back to first member)
    entry_valid: bool               # plan.entry_name actually names a member
    nodes: list                     # list[GraphNode], in member (id) order
    unreachable: list               # member names with no live-door path from the entry
    dead_ends: list                 # member names with no onward connection
    dangling_edges: list            # [[edge]] rows whose from/to is not a member (stale manifest)
    dangling_seams: list            # [[seam]] rows whose `from` is not a member (stale manifest)
    lost: list = field(default_factory=list)   # (member, what in it, the removed room that it still leads to)

    @property
    def by_name(self) -> dict:
        return {n.name: n for n in self.nodes}


def _as_int(v, default=0):
    """``int(v)`` but tolerant -- a malformed/None value (from a hand-edited manifest) degrades to
    ``default`` instead of raising, so campaign_graph keeps its 'never choke on a stale toml' contract."""
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def leads_to(seam: dict) -> str:
    """Where a seam of a :class:`GraphNode` leads, for people to read."""
    return str(seam.get("place") or seam.get("to_member") or seam.get("to_real") or "?")


def campaign_graph(plan: CampaignPlan) -> CampaignGraph:
    """Resolve a CampaignPlan into a navigable graph: every member with its in/out live doors (to member
    NAMES), onward seams, and reachability from the entry. The doors are :func:`connections`: read from the
    rooms' files as they are on disk now, so an edit shows on the next call (no game install needed; a plan
    that is in no folder has its ``[[edge]]`` rows only). A door to the room itself is left out. Tolerant of a stale /
    hand-edited manifest: an edge to a non-member is recorded in ``dangling_edges`` rather than raising (that's
    lint_campaign's job). Entry resolution mirrors deploy_campaign (explicit member name > first member)."""
    from . import hometoml, idsites
    names = [m.name for m in plan.members]
    nameset = set(names)
    out_by = {n: [] for n in names}
    in_by = {n: [] for n in names}
    seams_by = {n: [] for n in names}
    dangling_edges = [dict(e) for e in plan.edges if e.get("frm") not in nameset or e.get("to") not in nameset]
    dangling_seams = []
    raws = {m.name: raw for _i, m, raw in _member_tomls(plan, plan.root)} if plan.root is not None else {}
    gone = {m.new_id: m.name for m in plan.removed if m.new_id not in {n.new_id for n in plan.members}}
    lost = [(nm, what, gone[dest]) for nm, raw in raws.items() if gone
            for what, dest, _way in idsites.dest_ids(raw) if dest in gone]
    doors: dict = {}                                     # (from, to, entrance) -> gated: a door and a menu that arrive
    for c in connections(plan, {nm: idsites.ways(raw) for nm, raw in raws.items()}):   # at the same spot are one here
        if c["frm"] in nameset and c["to"] in nameset and c["frm"] != c["to"]:
            key = (c["frm"], c["to"], c["entrance"])
            doors[key] = doors.get(key, True) and c["gated"]
    for (frm, to, ent), gated in doors.items():
        out_by[frm].append({"to": to, "entrance": ent, "gated": gated})
        in_by[to].append({"frm": frm, "entrance": ent, "gated": gated})
    for s in plan.seams:
        frm = s.get("frm")
        if frm in seams_by:
            seams_by[frm].append({"to_real": s.get("to_real"), "kind": s.get("kind"),
                                  "note": s.get("note", ""), "to_member": s.get("to_member")})
        else:                                            # a seam from a non-member -> surface it, don't drop it
            dangling_seams.append(dict(s))
    for nm, raw in raws.items():                         # the hub and the world map have no field id to be a door to
        listed = any(s["to_real"] == "WORLDMAP" for s in seams_by[nm])
        seams_by[nm] += [{"to_real": None, "kind": what, "note": "", "to_member": None, "place": place}
                         for what, place in hometoml.places_out(raw)
                         if not (listed and place == hometoml.place_said(hometoml.WORLDMAP))]

    entry_valid = plan.entry_name in nameset
    entry = plan.entry_name if entry_valid else (names[0] if names else None)

    reached = set()                                      # BFS from the entry over live edges only
    if entry is not None:
        reached.add(entry)
        stack = [entry]
        while stack:
            for nxt in (oe["to"] for oe in out_by.get(stack.pop(), [])):
                if nxt not in reached:
                    reached.add(nxt)
                    stack.append(nxt)
    # A VERBATIM fork ships each member's WHOLE donor .eb, so its real connectivity -- story-scripted warps,
    # per-door arrival tables, story-gated transitions -- is intact and runs in-game, but the static walk-in-edge
    # BFS can't see it: a whole-zone fork's screens reached only by cutscene, or other-disc room variants, read
    # as "unreachable" though every forked real field WAS reachable in the real game (FF9 has no unused fields).
    # So don't flag verbatim members as unreachable -- it's a false-positive flood, not stranded content. (A
    # DECLARATIVE campaign's reachability IS meaningful: its gateways are authored from these very edges.)
    if getattr(plan, "verbatim", False):
        reached = set(names)

    nodes = []
    for m in plan.members:
        dead = not out_by[m.name] and not seams_by[m.name]
        nodes.append(GraphNode(
            name=m.name, new_id=m.new_id, real_id=m.real_id, mode=m.mode, needs_export=m.needs_export,
            is_entry=(m.name == entry), reachable=(m.name in reached), dead_end=dead,
            out_edges=out_by[m.name], in_edges=in_by[m.name], seams=seams_by[m.name]))
    return CampaignGraph(
        entry=entry, entry_valid=entry_valid, nodes=nodes,
        unreachable=[m.name for m in plan.members if m.name not in reached],
        dead_ends=[n.name for n in nodes if n.dead_end],
        dangling_edges=dangling_edges, dangling_seams=dangling_seams, lost=lost)


def render_graph(plan: CampaignPlan) -> str:
    """A human-readable view of a LOADED campaign's connectivity -- the post-fork twin of chain.render
    (which only works on a fresh GraphResult). Each member, its live doors resolved to member names, onward
    seams, and dead-end / unreachable / needs-export flags. Backs the `lint-campaign --graph` CLI + the
    campaign workspace's text graph panel."""
    g = campaign_graph(plan)
    ids = [m.new_id for m in plan.members]
    rng = f"{min(ids)}..{max(ids)}" if ids else "-"
    note = "" if g.entry_valid or not plan.members else "  (entry_field not a member -- using first)"
    out = [f"campaign {plan.name}  ({len(plan.members)} members, ids {rng})  "
           f"entry: {g.entry or '(none)'} (entrance {plan.entry_entrance}){note}", ""]
    for n in g.nodes:
        tags = []
        if n.is_entry:
            tags.append("ENTRY")
        if n.mode != "borrow":
            tags.append(n.mode)
        if n.needs_export:
            tags.append("needs-export")
        if not n.reachable:
            tags.append("UNREACHABLE")
        if n.dead_end:
            tags.append("dead-end")
        tagstr = ("  [" + ", ".join(tags) + "]") if tags else ""
        out.append(f"{n.name:<16} id={n.new_id}" + (f" (was {n.real_id})" if n.real_id else "") + tagstr)
        for oe in n.out_edges:
            out.append(f"    -> {oe['to']}" + (f" (entrance {oe['entrance']})" if oe["entrance"] is not None else "")
                       + (" [gated]" if oe["gated"] else ""))
        for s in n.seams:
            out.append((f"    ~> {s['place']} ({s['kind']})" if s.get("place") else f"    ~> seam[{s['kind']}] -> {leads_to(s)}")
                       + (f"  ({s['note']})" if s.get("note") else ""))
        if not n.out_edges and not n.seams:
            out.append("    (no onward connections)")
        out.append("")
    if plan.removed:
        out.append("TAKEN OUT (their rows stay in campaign.toml): " + ", ".join(m.name for m in plan.removed))
    if g.unreachable:
        out.append("UNREACHABLE FROM ENTRY: " + ", ".join(g.unreachable))
    if g.dangling_edges:
        out.append("DANGLING EDGES (target not a member -- stale manifest?): "
                   + ", ".join(f"{e.get('frm')}->{e.get('to')}" for e in g.dangling_edges))
    if g.dangling_seams:
        out.append("DANGLING SEAMS (from not a member -- stale manifest?): "
                   + ", ".join(f"{s.get('frm')}->{s.get('to_real')}" for s in g.dangling_seams))
    return "\n".join(out).rstrip() + "\n"


# ---- P6: mutation / creation API (author/edit a campaign WITHOUT import-chain) -----------
# import-chain FORKS a connected real-game region; this is the from-scratch / hand-edit twin -- create an
# empty campaign and add/remove/rename members + edges by hand. Every mutation re-renders campaign.toml
# through render_campaign_toml so the manifest stays the single round-trip-safe source of truth, and ids
# are next-free (never renumbered -- a renumber would have to rewrite every member's retargeted gateways).
def _save_plan(plan: CampaignPlan, manifest_dir) -> Path:
    """(Re)write campaign.toml from the in-memory plan -- the single persistence point for every mutation."""
    p = Path(manifest_dir) / "campaign.toml"
    p.write_text(render_campaign_toml(plan), encoding="utf-8", newline="\n")
    plan.root = p.parent
    return p


def validate_shared_flags(flags) -> list:
    """Normalize + validate a campaign's SHARED named flags (a list of ``{name, index}``): non-empty unique
    names, integer indices that are UNIQUE and in the provably-safe custom band ``[FIRST_SAFE_FLAG,
    SAFE_CUSTOM_END)`` (so a shared flag can't collide with FF9's real bits or the kit's regions above it).
    Returns the cleaned list; raises :class:`CampaignError` on the first problem."""
    out, seen_n, seen_i = [], set(), set()
    for f in flags or []:
        nm = str((f or {}).get("name", "")).strip()
        if not nm:
            raise CampaignError("a shared flag needs a name")
        if nm in seen_n:
            raise CampaignError(f"duplicate shared-flag name {nm!r}")
        try:
            idx = int(f.get("index"))
        except (TypeError, ValueError):
            raise CampaignError(f"shared flag {nm!r} needs an integer index")
        if not (FIRST_SAFE_FLAG <= idx < SAFE_CUSTOM_END):
            raise CampaignError(f"shared flag {nm!r} index {idx} is outside the safe band "
                                f"[{FIRST_SAFE_FLAG}, {SAFE_CUSTOM_END})")
        if idx in seen_i:
            raise CampaignError(f"shared-flag index {idx} is used by two flags")
        seen_n.add(nm)
        seen_i.add(idx)
        out.append({"name": nm, "index": idx})
    return out


def set_shared_flags(plan: CampaignPlan, manifest_dir, flags) -> Path:
    """Replace the campaign's SHARED ``[[flag]]`` table (cross-field named story flags every member gates by
    name) + re-render campaign.toml. ``flags`` = a list of ``{name, index}``; validated by
    :func:`validate_shared_flags`. The build already hands these names to every member (``flag_names``)."""
    plan.flags = validate_shared_flags(flags)
    return _save_plan(plan, manifest_dir)


def _next_member_id(plan: CampaignPlan, manifest_dir=None) -> int:
    """Next free member id: max existing + 1 (ids needn't be contiguous), or id_base for the first member. Never
    renumbers existing members (that would rewrite their retargeted gateways). A room that was taken out keeps its id:
    a save made in it must not open in another room. Steps over the ids the engine keeps: a room made at 9000 was one
    the build then refused. And over those of the campaign's own battles, for rooms and battles share one list in the
    game."""
    from .campaignbattles import own_numbers
    nid, taken = max((m.new_id for m in plan.rows), default=plan.id_base - 1) + 1, own_numbers(plan, manifest_dir)
    while nid in _pack.ENGINE_IDS or nid in taken:
        nid += 1
    return nid


def _within(base, path, *, base_resolved=False) -> bool:
    """True if ``path`` resolves to ``base`` itself or somewhere inside it -- the guard that keeps a
    crafted/stale ``toml_rel`` (``../..``) from letting a mutation rename/rmtree/read OUTSIDE the campaign.
    ``base_resolved=True``: ``base`` is already ``Path.resolve()``d -- a caller checking many members
    against ONE base resolves it once instead of per member (``resolve()`` is syscall-priced on Windows)."""
    if not base_resolved:
        base = Path(base).resolve()
    path = Path(path).resolve()
    return path == base or base in path.parents


def _rel_is_clean(rel) -> bool:
    """A relative member path with NO upward step, drive, or absolute root joins INSIDE its base by
    construction -- so ``_rel_is_clean(rel) or _within(base, base / rel)`` is the member-loop containment
    check without a per-member ``Path.resolve()`` (a journey open realpathed 816 members = 15-19% of a
    warm open, ~0.65 s of a cold one; measured 2026-07-24). ``resolve()`` can only disagree with the
    lexical join through a symlink/junction planted inside the campaign tree -- which nothing in the
    campaign format creates, and which on the READ paths that spend this (lint / fork-report) would
    only redirect a parse-and-report on the user's own machine. Anything lexically suspicious returns
    False and pays the full resolve-based ``_within``. Windows path rules are applied on every OS
    (``PureWindowsPath`` sees both separators + drives), so the screen is conservative everywhere."""
    # NOT is_absolute(): under Windows rules '/abs' has a root but no drive, is_absolute() says False,
    # and joining it onto a base REPLACES the base's tail -- refuse a drive OR a root, each alone.
    q = PureWindowsPath(str(rel))
    return not q.drive and not q.root and ".." not in q.parts


def built_name(manifest_dir, member: Member) -> str:
    """The name ``member``'s files are built under (``EVT_<name>.eb``, ``FBG_N<area>_<name>``): the ``[field] name``
    in the room's own file. The campaign may call the room something else, so anything that looks a built file up
    or compares two rooms' files asks here, not ``member.name`` -- which is the answer only when the room's file
    cannot be read (the campaign's lint reports that)."""
    path = Path(manifest_dir) / member.toml_rel
    if not (_rel_is_clean(member.toml_rel) or _within(manifest_dir, path)):
        return member.name
    try:
        fld = load_toml(path).get("field")
    except (OSError, tomllib.TOMLDecodeError):
        return member.name
    name = fld.get("name") if isinstance(fld, dict) else None
    return name if isinstance(name, str) and name else member.name


# --- what a new campaign and its next room are called when the author does not say ----------------------

def sibling_campaigns(manifest_dir) -> list:
    """``[(folder name, CampaignPlan)]`` for every OTHER campaign beside this one (the direct subfolders of its
    parent folder): the ones a journeys.toml there can join it with. One that cannot be read is left out."""
    here = Path(manifest_dir).resolve()
    out = []
    try:
        dirs = sorted(p for p in here.parent.iterdir() if p != here and (p / "campaign.toml").is_file())
    except OSError:
        return out
    for d in dirs:
        try:
            out.append((d.name, load_campaign(d / "campaign.toml")))
        except (OSError, ValueError, KeyError, TypeError):   # its own lint says what is wrong with it
            continue
    return out


def ids_beside(manifest_dir, *, game=None) -> set:
    """The numbers of rooms and of battles, which the game keeps in one list, that belong to somebody else than the campaign
    in this folder: to the campaigns beside it, the hubs near it, and to what the mods in the install at ``game`` have
    (None = unknown)."""
    from . import campaignbattles, deploystack, journey
    taken = {i for _f, p in sibling_campaigns(manifest_dir)
             for i in (p.id_base, *(m.new_id for m in p.rows), *campaignbattles.own_numbers(p))}
    taken |= {i for m in journey._manifests_near(Path(manifest_dir).resolve()) if isinstance(i := m.hub.get("id"), int)}
    return taken | (deploystack.registered_field_ids(game) if game is not None else set())


# A new campaign's first field id and mod folder were fixed (4000, FF9CustomMap), so two campaigns made with the
# defaults claimed the same ids and, deployed, replaced each other. The two functions below pick ones that no other
# campaign is using: not one BESIDE this one (sibling_campaigns), nor what the install at `game` already holds (None =
# unknown). `pinned` is the checkout's own choice (.ff9deploy.toml): kept while it is free. Both return
# (value, why it is not the usual one -- "" when it is).

def free_id_base(name, manifest_dir, *, pinned=None, game=None) -> "tuple[int, str]":
    """The first field id a new campaign gets when its author names none: the block its name hashes to
    (:func:`pack.suggest_base`), or the ``pinned`` one, or the next free block after that. A block with the hub in it is
    not free."""
    from . import pack
    taken = ids_beside(manifest_dir, game=game)
    if pinned is None:
        return pack.suggest_free_base(pack.suggest_base(str(name)), taken), ""
    base = pack.suggest_free_base(int(pinned), taken, avoid=())
    return base, "" if base == int(pinned) else (f"Field ids start at {base}: some from {int(pinned)} up are "
                                                 f"already used.")


def free_mod_folder(name, manifest_dir, *, pinned=None, game=None) -> "tuple[str, str]":
    """The mod folder a new campaign gets when its author names none: the usual one, or one named after the campaign
    when another CAMPAIGN is in it. Rooms deployed there one by one do not count: a campaign made from them is meant
    to replace them."""
    from . import hub, stamp
    here = Path(manifest_dir).resolve()
    beside = {str(p.mod_folder).lower(): f for f, p in reversed(sibling_campaigns(here))}

    def used_by(folder: str):
        if folder.lower() in beside:
            return beside[folder.lower()]
        source = (stamp.read(Path(game) / folder) or {}).get("source") if game is not None else None
        if isinstance(source, str) and PureWindowsPath(source).name == "campaign.toml" \
                and Path(source).parent != here:
            return PureWindowsPath(source).parent.name
        return None

    usual = str(pinned or "FF9CustomMap")
    other = used_by(usual)
    if other is None:
        return usual, ""
    own = f"{usual}-{hub.name_token(name, fallback='campaign').lower()}"
    folder, n = own, 1
    while used_by(folder) is not None:
        folder, n = f"{own}{n + 1}", n + 1
    return folder, (f"The campaign '{other}' is in {usual}, and deploying a campaign replaces its whole mod folder, "
                    f"so this one gets a folder of its own: {folder}.")


_TAG_SKIP = frozenset({"THE", "A", "AN", "OF", "AND", "MY"})


def room_tag(name) -> str:
    """The short tag a campaign's suggested room names start with: its name's first real word (``The Sunken
    Cathedral`` -> ``SUNKEN``)."""
    words = [w for w in re.split(r"[^A-Z0-9]+", str(name).upper()) if w]
    return next((w for w in words if w not in _TAG_SKIP), words[0] if words else "CAMP")[:12]


def suggest_room_name(plan: CampaignPlan, manifest_dir) -> str:
    """A name for the campaign's next blank room: its tag and a number (``CAVE_ROOM1``). The tag matters -- the game
    finds a room's script and art by NAME across every mod folder, so two campaigns that each have a ``ROOM1`` run
    one script for both (``journey.lint_manifest`` refuses the pair). A campaign beside this one with the same tag
    makes the whole campaign name the tag, unless this campaign's rooms carry the short one already."""
    from . import hub
    beside = [p for _f, p in sibling_campaigns(manifest_dir)]
    mine, others = {m.name.upper() for m in plan.rows}, {m.name.upper() for p in beside for m in p.members}
    tag = room_tag(plan.name)
    if not any(n.startswith(f"{tag}_") for n in mine) and (
            any(room_tag(p.name) == tag for p in beside) or any(n.startswith(f"{tag}_") for n in others)):
        tag = hub.name_token(plan.name, fallback="CAMP").upper()
    n = len(plan.rows) + 1
    while f"{tag}_ROOM{n}" in mine | others:
        n += 1
    return f"{tag}_ROOM{n}"


def validate_folder_name(name: str) -> str:
    """A name that becomes an on-disk subdir: no path separators / traversal / surrounding whitespace."""
    name = str(name)
    if not name or name != name.strip() or name in (".", "..") or any(c in name for c in "/\\"):
        raise CampaignError(f"invalid member name {name!r} (no path separators / leading-trailing space)")
    return name


def _validate_member_name(name: str) -> str:
    """A member name is a simple token -- it becomes an on-disk subdir + the key edges/seams reference, and the name that
    the game finds the field by (:func:`ff9mapkit.pack.name_problem`)."""
    name = validate_folder_name(name)
    if why := _pack.name_problem(name):
        raise CampaignError(f"invalid member name {name!r}: {why}.")
    return name


def _resolve_source_id(source) -> int:
    """A real field reference (an id, or a unique FBG-folder substring) -> its FIELD ID (the donor). For
    add_field's fork path. The ID is what disambiguates a folder SHARED by several fields (the same room at
    different story beats, e.g. 52/3008) -- a folder name can't, so a shared-folder substring is rejected
    (pass the id). Raises if it's not a single known field. (Mirrors import-chain's fork-by-id; the donor must
    resolve its OWN .eb, not the folder-keyed winner.)"""
    from . import extract
    try:
        fid = int(source)
        if fid in extract.ID_TO_FBG:
            return fid
    except (TypeError, ValueError):
        pass
    s = str(source).lower()
    hits = sorted(fid for fid, f in extract.ID_TO_FBG.items() if s in f.lower())
    if len(hits) == 1:
        return hits[0]
    raise CampaignError(f"source {source!r} matched {len(hits)} fields {hits[:8]} -- give a field id "
                        f"(a shared FBG folder maps to several fields) or a unique FBG name")


def new_campaign(name, mod_folder, manifest_dir, *, id_base=4000, flag_base=FIRST_SAFE_FLAG,
                 flags_per_field=NEW_FLAGS_PER_FIELD, entry_entrance=0, on_existing="refuse") -> CampaignPlan:
    """Create an EMPTY campaign (no members) and write its campaign.toml -- the from-scratch path that
    import-chain (which forks a real region) doesn't cover. Add members with :func:`add_field`, which writes the story
    flags of each into its row; a ``flag_base`` above the first safe one is where it starts to look for them.

    ``on_existing`` decides what happens when ``manifest_dir`` ALREADY holds a campaign.toml. This file has
    exactly one writer (:func:`render_campaign_toml`) and it RENDERS a plan rather than merging into the
    existing text -- so whatever the plan does not carry is dropped, and a FRESH plan carries no [[flag]]
    rows, no [[seam]] rows, and the DEFAULT flag_base/flags_per_field. Overwriting blind therefore relocates
    every member's story flags, which
    corrupts a live save with nothing anywhere able to detect it. The [[flag]] loss is at least loud -- a
    member gating on a lost NAME fails the next lint -- but the allocation reset is silent.
      * ``"refuse"`` (default) -- raise. The Workspace already applied this guard at its own call site
        (``workspace/shell.py`` _new_campaign) while the library did not, so any non-GUI caller could still
        clobber; this moves it under all of them. ``CampaignError`` is a ``ValueError``, so callers already
        catching ValueError keep working.
      * ``"preserve"`` -- carry the prior manifest's AUTHORED state forward: [[flag]] rows, [[seam]] rows, [[battle]] rows,
        the [journey] card, flag_base, flags_per_field, verbatim, the order, and the entry. Members/edges are NOT carried (a
        caller asking for a new campaign is rebuilding those), but the rows of the rooms stay, as rooms taken out
        (:attr:`CampaignPlan.rows`): ``add_field(name=, field_id=)`` brings one back to its place, and one that the caller
        does not add again leaves the others' story flags where they are. ``flag_base``/``flags_per_field`` arguments are
        ignored in favour of the prior's -- preserving an allocation the author may have tuned is the entire point.
      * ``"replace"`` -- the historical blind overwrite, now only on explicit request.
    """
    if on_existing not in ("refuse", "preserve", "replace"):
        raise CampaignError(f"on_existing must be 'refuse', 'preserve' or 'replace' (got {on_existing!r})")
    if not (4000 <= id_base <= 32767):
        raise CampaignError(f"id_base {id_base} out of range (must be 4000-32767)")
    manifest_dir = Path(manifest_dir)
    existing = manifest_dir / "campaign.toml"
    prior = None
    if existing.is_file():
        if on_existing == "refuse":
            raise CampaignError(
                f"a campaign.toml already exists in {manifest_dir} -- creating over it would render a FRESH "
                f"manifest and drop its [[flag]] rows, [[seam]] rows and any tuned flag_base/flags_per_field "
                f"(an allocation change moves every member's story-flag window and corrupts live saves). "
                f"Choose an empty folder, or pass on_existing='preserve' to carry that state forward "
                f"(on_existing='replace' to overwrite anyway).")
        if on_existing == "preserve":
            prior = load_campaign(existing)          # read BEFORE the write; a failed parse must not clobber
    plan = CampaignPlan(name=str(name), mod_folder=str(mod_folder), id_base=int(id_base),
                        flag_base=int(flag_base), flags_per_field=int(flags_per_field),
                        entry_name="", entry_entrance=int(entry_entrance))
    if prior is not None:                            # authored, manifest-ONLY state has no other home
        plan.flag_base = prior.flag_base
        plan.flags_per_field = prior.flags_per_field
        plan.flags = list(prior.flags)
        plan.journey = prior.journey
        plan.battles = list(prior.battles)
        plan.seams, plan.removed_seams = list(prior.seams), list(prior.removed_seams)
        plan.order, plan.removed = list(prior.order), prior.rows
        plan.verbatim = prior.verbatim
        plan.entry_name = prior.entry_name           # add_field only claims the entry when none is set
        plan.entry_entrance = prior.entry_entrance
    manifest_dir.mkdir(parents=True, exist_ok=True)
    _save_plan(plan, manifest_dir)
    return plan


def add_field(plan: CampaignPlan, manifest_dir, *, name, source=None, game=None, field_id=None) -> Member:
    """Add a member to a campaign + re-render campaign.toml. ``source=None`` scaffolds a BLANK room
    (offline, via pack.new_project -- placeholder art, walkable). A ``source`` (a real field id or a unique
    FBG-folder substring) FORKS that real field (needs the game install, like import-chain), retargeting
    any gateway that points at an existing member. The member gets the next free id (no renumber), or ``field_id``
    where the caller gives the ids out (a floor plan pins those of its rooms): with the name and the id of a room that
    was taken out, it is that room made anew, at the place it had. The first member added becomes the entry if none is
    set yet."""
    from . import extract
    name = _validate_member_name(name)
    manifest_dir = Path(manifest_dir)
    if any(m.name == name for m in plan.members):
        raise CampaignError(f"member name {name!r} is already in this campaign")
    gone = next((m for m in plan.removed if m.name.upper() == name.upper()), None)
    if gone is not None and (gone.name, gone.new_id) != (name, field_id):
        raise CampaignError(f"{gone.name} was taken out of this campaign, and its files are still in "
                            f"{Path(gone.toml_rel).parent.as_posix()}/. Put it back, or choose another name.")
    new_id = _next_member_id(plan, manifest_dir) if field_id is None else int(field_id)
    if new_id > 32767:
        raise CampaignError(f"next member id {new_id} exceeds 32767 (the live fldMapNo is Int16)")
    holder = next((m for m in plan.rows if m.new_id == new_id and m is not gone), None)
    if holder is not None:
        raise CampaignError(f"field id {new_id} is already {holder.name}'s -- every field in a campaign needs its own id")
    flags = gone.flags if gone is not None else flags_for(plan, manifest_dir, [{}])[0]
    if source is None:                                   # blank/template member -- fully offline
        from . import pack
        pack.new_project(name, manifest_dir, field_id=new_id, area=11)
        member = Member(0, new_id, name, "editable", 11, "", f"{name}/{name.lower()}.field.toml", False)
    else:                                                # fork a real field -- needs the game
        real_id = _resolve_source_id(source)             # the donor ID (disambiguates a shared FBG folder)
        folder = extract.ID_TO_FBG[real_id]
        donor = str(real_id)                             # fork by ID, not the (possibly shared) folder name --
        #     so the writers ship THIS field's .eb/scene, not the folder-keyed winner (mirrors write_campaign).
        area, _ = extract.parse_fbg_folder(folder)
        mode = "borrow" if area >= extract.MIN_CUSTOM_AREA else "native"
        mdir = manifest_dir / name
        mdir.mkdir(parents=True, exist_ok=True)
        remap = {m.real_id: m.new_id for m in plan.members if m.real_id}
        remap[real_id] = new_id                          # so a self/back-reference retargets to this member
        needs_export = False
        try:                                             # area<10 forks NATIVE (own atlas+.bgs, no .bgx)
            fork = extract.write_field_project if mode == "borrow" else extract.write_native_project
            _meta, p = fork(donor, mdir, name=name, field_id=new_id, game=game, id_remap=remap)
        except RuntimeError:                             # a field with no usable background atlas (rare)
            if mode == "borrow":
                raise
            _meta, p = _emit_logic_only_member(donor, mdir, name, new_id, remap, False, game, real_id=real_id)
            needs_export = True
        member = Member(real_id, new_id, name, mode, area, folder, f"{name}/{p.name}", needs_export)
    member.flags = flags
    if gone is not None:
        plan.removed.remove(gone)
        member.place = gone.place
    plan.members.append(member)
    if not plan.entry_name:
        plan.entry_name = name
    _save_plan(plan, manifest_dir)
    return member


def add_existing_field(plan: CampaignPlan, manifest_dir, field_toml, *, name=None) -> Member:
    """Add a field project the author ALREADY MADE (a fork or a New Field, edited and deployed on its own)
    to a campaign, keeping its OWN id -- the gateways it already has point at the ids of the rooms they
    lead to, so a renumber here would break them. ``add_field`` cannot do this: it only scaffolds a blank
    room or forks a real one, both at the next free id.

    A project outside the campaign folder is COPIED in (its whole folder, as ``<manifest_dir>/<name>/``):
    members must live inside the campaign (lint refuses a toml_rel that escapes it), and a copy leaves the
    original untouched. One already inside is referenced where it is. ``name`` defaults to the field's
    ``[field] name``. Refuses a name or id another member already has, a folder that holds more than one
    field project (copying it would carry the others along), and a campaign folder inside the project
    (the copy would recurse). The first member added becomes the entry if none is set yet."""
    import shutil
    manifest_dir = Path(manifest_dir)
    src = Path(field_toml)
    if not src.is_file():
        raise CampaignError(f"{src}: no such field.toml")
    try:
        fld = (load_toml(src).get("field") or {})
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise CampaignError(f"{src.name}: could not read it ({e})") from None
    fid = fld.get("id")
    if not isinstance(fid, int) or isinstance(fid, bool):
        raise CampaignError(f"{src.name}: its [field] has no id -- set the Field ID first")
    if not (4000 <= fid <= 32767):
        raise CampaignError(f"{src.name}: field id {fid} is outside the custom band 4000-32767")
    try:
        _pack.check_custom_id(fid)
    except ValueError as e:                              # an id the engine keeps: the build would refuse it
        raise CampaignError(f"{src.name}: {e}") from None
    name = _validate_member_name(name if name is not None else str(fld.get("name") or src.stem.split(".")[0]))
    gone = next((m for m in plan.removed if m.new_id == fid or m.name.upper() == name.upper()), None)
    if gone is not None:                                 # a room that was taken out: its own file brings it back
        if gone.new_id == fid and (manifest_dir / gone.toml_rel).resolve() == src.resolve():
            from . import rearrange
            return rearrange.put_back(plan, manifest_dir, gone.name)
        raise CampaignError(f"{gone.name} (id {gone.new_id}) was taken out of this campaign, and its row still has the "
                            f"{'id' if gone.new_id == fid else 'name'}. Put it back, or give {src.name} another.")
    if any(m.name == name for m in plan.members):
        raise CampaignError(f"member name {name!r} is already in this campaign")
    clash = next((m for m in plan.members if m.new_id == fid), None)
    if clash is not None:
        raise CampaignError(f"field id {fid} is already member {clash.name!r}'s -- every field in a campaign "
                            f"needs its own id (change one Field ID first)")
    try:
        flags = flags_for(plan, manifest_dir, [load_room(src)])[0]
    except _ROOM_ERRORS as e:
        raise CampaignError(f"{src.name}: {e}") from None
    base = manifest_dir.resolve()
    proj_dir = src.resolve().parent
    if _within(base, proj_dir, base_resolved=True) and proj_dir != base:
        toml_rel = src.resolve().relative_to(base).as_posix()          # already inside: reference it in place
    else:
        if _within(proj_dir, base):
            raise CampaignError(f"the campaign folder is inside {proj_dir.name}'s project folder -- copying the "
                                f"project in would copy the campaign into itself. Keep them side by side.")
        others = [p for p in proj_dir.glob("*.field.toml") if p.resolve() != src.resolve()]
        if others or (proj_dir / "campaign.toml").is_file() or (proj_dir / "journeys.toml").is_file():
            raise CampaignError(f"{proj_dir.name} holds more than this field project, so copying the folder "
                                f"would carry the rest along. Give the field a folder of its own first.")
        dest = manifest_dir / name
        if dest.exists():
            raise CampaignError(f"{dest} already exists -- pick another member name")
        shutil.copytree(proj_dir, dest)
        toml_rel = f"{name}/{src.name}"
    member = Member(0, fid, name, "editable", int(fld.get("area") or 0), "", toml_rel, False, flags=flags)
    plan.members.append(member)
    if not plan.entry_name:
        plan.entry_name = name
    _save_plan(plan, manifest_dir)
    return member


# ---- SE-derived member sidecars: what a tracked checkout is missing + how to re-materialize it ----
# The per-mode sidecars a forked member's BUILD reads (its authored toml references them by these fixed
# names), plus the donor MapConfigData when the authored toml declares it (_declared_mapconfig).
# Everything else the fork writers emit (object/gateway bins, background.png, carrytext) is copied
# opportunistically by fetch_assets, but its absence is legal -- the authored toml may not reference it.
_REQUIRED_ASSETS = {
    "borrow": ("camera.bgx", "walkmesh.bgi"),
    "native": ("camera.bgx", "walkmesh.bgi", "scene.bgs.bytes", "atlas.png"),
}


def _declared_mapconfig(toml_path) -> "str | None":
    """The member toml's ``[field] mapconfig`` -- the donor MCF its build ships (build.mapconfig_bytes), and
    validate() refuses the build when that file is absent. Both fork writers (borrow + native) emit it, but
    only as the key's value, so it is required only where the authored toml says so: a member forked before
    the writer emitted it has no key and builds without the file. ``[field]`` never comes from a scene.toml
    (build._SCENE_SCALAR), so the field.toml alone decides. None for no key, an unreadable toml, or a path
    that would leave the member folder (the build refuses that one itself)."""
    try:
        mc = (load_toml(toml_path).get("field") or {}).get("mapconfig")
    except (OSError, tomllib.TOMLDecodeError):
        return None
    return mc if isinstance(mc, str) and mc and _rel_is_clean(mc) else None


def _member_required_assets(plan: CampaignPlan, m: Member, mdir) -> tuple:
    """The SE-derived sidecars member ``m``'s build reads, as paths relative to its folder ``mdir``, whose
    authored toml is consulted for ``[field] mapconfig``."""
    if not m.real_id or m.mode not in _REQUIRED_ASSETS:
        return ()                                        # blank/editable member: nothing SE-derived
    if m.needs_export:                                   # logic-only stub: no art shipped, just the frame
        return _REQUIRED_ASSETS["borrow"]
    req = _REQUIRED_ASSETS[m.mode]
    if plan.verbatim:                                    # a verbatim member also ships its donor's whole .eb
        req = req + (f"{m.name}.verbatim_eb.bin",)
    mc = _declared_mapconfig(Path(mdir) / Path(m.toml_rel).name)
    if mc and mc not in req:                             # the donor lighting its toml ships
        req = req + (mc,)
    return req


def missing_assets(plan: CampaignPlan, manifest_dir) -> "dict[str, list[str]]":
    """The SE-derived sidecars a build of this campaign needs that are NOT on disk (member -> missing
    names). A tracked checkout ships only the authored tomls -- the fork sidecars are gitignored
    (provenance gate: zero Square Enix bytes in the repo) and ``extract-templates`` does NOT produce
    them -- so a fresh clone/worktree reports every forked member here until :func:`fetch_assets` runs."""
    manifest_dir = Path(manifest_dir)
    out = {}
    for m in plan.members:
        mdir = (manifest_dir / m.toml_rel).parent
        miss = [a for a in _member_required_assets(plan, m, mdir) if not (mdir / a).is_file()]
        if miss:
            out[m.name] = miss
    return out


def fetch_assets(plan: CampaignPlan, manifest_dir, *, game=None, force=False) -> "dict[str, list[str]]":
    """Re-materialize the gitignored SE-derived sidecars of a campaign's forked members from the user's
    OWN install, WITHOUT touching the authored tomls. Returns {member name: files written}.

    Runs the same fork writers ``add-field --source`` / ``write_campaign`` use, but into a scratch dir,
    then copies over only the sidecar files a member is missing (``force`` re-copies them all) -- the
    writer's freshly generated field.toml is discarded, so the authored toml (the tracked, hand-edited
    artifact) is never rewritten. This replaces the old manual dance the stolen-ember manifest used to
    document (delete the member dir, re-run ``add-field``, restore the toml from git)."""
    import shutil
    import tempfile

    from . import extract
    from ._fieldtext import EVENT_ID_TO_MES
    from .config import LANGS
    from .content import verbatim as _vb
    manifest_dir = Path(manifest_dir)
    remap = {m.real_id: m.new_id for m in plan.members if m.real_id}
    written: dict = {}
    for m in plan.members:
        mdir = (manifest_dir / m.toml_rel).parent
        required = _member_required_assets(plan, m, mdir)
        if not required:
            continue
        if not force and all((mdir / a).is_file() for a in required):
            continue
        with tempfile.TemporaryDirectory(prefix=f"ff9mk-fetch-{m.name}-") as td:
            donor = str(m.real_id)                       # fork by ID (folders can be shared across ids)
            if m.needs_export:                           # logic-only stub: just the camera + walkmesh frame
                extract.extract_field(donor, td, game=game)
            elif plan.verbatim:                          # mirror write_campaign's verbatim member call
                extract.write_native_project(donor, td, name=m.name, field_id=m.new_id,
                                             text_block=EVENT_ID_TO_MES.get(m.real_id, 1073),
                                             game=game, id_remap=remap, verbatim=True)
            elif m.mode == "borrow":
                extract.write_field_project(donor, td, name=m.name, field_id=m.new_id,
                                            game=game, id_remap=remap)
            else:
                extract.write_native_project(donor, td, name=m.name, field_id=m.new_id,
                                             game=game, id_remap=remap)
            files = []
            # a verbatim member's per-language donor .eb files travel WITH its us `bin`: a KEPT bin may carry an
            # import-time --swap-player patch the fresh extraction lacks, so pairing it with fresh siblings would
            # ship a different player per language. Those only land when the bin itself is re-written.
            bin_rel = f"{m.name}.verbatim_eb.bin"
            siblings = ({_vb.lang_bin_rel(bin_rel, L) for L in LANGS if L != _vb.BASE_LANG}
                        if plan.verbatim else set())
            keep_bin = (mdir / bin_rel).is_file() and not force
            for src in sorted(Path(td).rglob("*")):
                if not src.is_file() or src.name.endswith(".field.toml"):
                    continue                             # the generated toml: the authored one stays
                rel = src.relative_to(td)
                dest = mdir / rel
                if dest.exists() and not force:
                    continue
                if keep_bin and rel.as_posix() in siblings:
                    continue
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dest)
                files.append(str(rel))
        still = [a for a in required if not (mdir / a).is_file()]
        if still:
            raise CampaignError(f"{m.name}: the fork writer produced no {still} for donor field "
                                f"{m.real_id} -- the member's authored toml expects them")
        written[m.name] = files
    return written


# NOTE: the Phase-D per-item mutation API (remove_field / rename_field / set_entry / add_edge /
# remove_edge / add_flag / remove_flag) lived here until 2026-07-17. Its only caller was the retired
# tkinter apps/campaign_editor.pyw; the Workspace rebuilt campaign mutation on new_campaign / add_field /
# set_shared_flags (whole-list replace) and never used it. Recover from git history if a per-item
# surface is ever wanted again -- and re-fit it to the current editor idioms first.
