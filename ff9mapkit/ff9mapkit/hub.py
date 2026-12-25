"""World-Hub generator (overworld's lane): a ``journeys.toml`` registry -> a hub ``field.toml``.

A *World Hub* is the New-Game-landing **journey selector** (memory: ``project-ff9-world-hub``): you walk as
a Moogle, talk to a narrator NPC, pick a **journey** (a complete arc = one or more chained campaign slices)
from a dialogue menu, and warp into its entry field -- optionally seeding the story beat first. The hub is
THIN: per journey it needs only ``{display name, entry field id, seed}``; HOW a journey plays internally is
the journey's own business (story_flags' campaign lane). This module is the "hardcoded MVP -> generator"
step the world-hub MVP left as a follow-up: it turns a small ``journeys.toml`` into a complete hub
``field.toml``, built on the in-game-proven primitives -- the choice ``warp`` action
(:func:`ff9mapkit.content.event.warp`) + ``[player] model=`` (the Moogle PC).

It **emits a field.toml** (the existing build/deploy path then compiles it -- no new build path), mirroring
:func:`ff9mapkit.campaign.render_campaign_toml`'s emit-then-build pattern. The generated hub is a normal
synthesized BG-borrow field: a camera ``borrow`` + a Moogle player + a narrator NPC + one ``[[choice]]``
whose options ``warp`` to each journey's entry, plus a trailing no-warp "stay" row (the cancel target).

``journeys.toml`` shape::

    [hub]
    name      = "WORLD_HUB"          # -> EVT_<name>.eb / FBG_N<area>_<name>
    id        = 4500                 # the hub field id (>= 4000)
    area      = 21                   # >= 10 (the BG-borrow loader reads 2 digits; single digits black-screen)
    borrow_bg = "GRGR_MAP420_GR_CEN_0"   # BG-borrow a real room for the backdrop (the MVP art path)
    camera    = "camera_hub.bgx"     # that room's camera (you extract it from your own install; gitignored)
    # text_block omitted: derives from `id` above and auto-registers (a real block would overwrite that location)
    prompt    = "Kupo! Which journey will you take?"
    stay_text = "Stay here, kupo..." # the trailing no-warp (cancel) row label
    player_model   = 220             # the Moogle PC (220 = GEO_NPC_F0_MOG, the iconic save moogle)
    player_spawn   = [404, 127]
    narrator       = "Stiltzkin"
    narrator_model = 220             # default = player_model
    narrator_pos   = [600, 127]      # clear of the spawn: an NPC and the player need 152 between them

    # Set-dressing (author-customizable) -- dress the hub without hand-editing the generated field.toml.
    [[hub.props]]                    # static set-dressing (the proven [[prop]] path; non-interactive)
    prop = "save_point"             #   a prop archetype by name (save_point/chest/tent/barrel/...) OR
    pos  = [300, 100]               #   model = <GEO id> + pose = "<anim>" for a bare standing figure
    [[hub.ambient_npcs]]             # a flavor character (talk -> its dialogue line, if any)
    archetype = "moogle"            #   archetype name OR model = <GEO id>
    pos       = [260, 150]
    dialogue  = "Kupo! Safe travels!"   # optional; omit for a silent standing NPC

    [[journey]]
    id    = "black_mage_village"     # stable slug (hub-choice key + seed namespace; docs/JOURNEYS.md)
    name  = "The Black Mage Village" # the menu row label (default: humanized id)
    entry = 4501                     # the journey's entry field id (the warp target)
    set_scenario = 2600              # optional: seed the beat hub-side before the warp

Regenerate the hub after editing the registry (``ff9mapkit gen-hub journeys.toml``); the emitted
``hub.field.toml`` is a build artifact -- don't hand-edit it.
"""

from __future__ import annotations

import hashlib
import os
import re

from . import deploystack as _deploystack
from . import home as _home
from . import journeystart as _start
from . import pack as _pack
from dataclasses import dataclass, field
from pathlib import Path

from .content import choice as _choice, entry_settle as _es

# The iconic save Moogle (GEO_NPC_F0_MOG). NOT 199 (GEO_NPC_F5, a bat-winged variant that surprised the
# world-hub playtest -- memory project-ff9-world-hub). Both share the MOG movement clips via catalog.npc_anims.
MOOGLE_MODEL = 220
STILTZKIN_MODEL = 212      # his own rig (GEO_NPC_F3_MOG), read off Mognet Central; walked up to in examples/world_hub
DEFAULT_AREA = 21
DEFAULT_PROMPT = _home.WORDS["prompt"]
DEFAULT_STAY = _home.WORDS["stay"]
DEFAULT_NARRATOR = "Stiltzkin"
DEFAULT_CAMERA = "camera_hub.bgx"
# Hold the screen black this many frames before the reveal fade so the engine's smooth-camera follower
# settles UNSEEN (else warping into the hub visibly eases the camera to rest -- the borrowed room's camera
# vs the warp-in delta). ~1.5s @ 30fps; engine-independent. Tune/disable (0) via [hub] entry_settle.
DEFAULT_ENTRY_SETTLE = 45
# None => derive from the hub's field id and auto-register (build.default_text_block). A literal default
# cannot be safe here: every real mesID is owned by a real location, so the previous pick of 8 put the hub's
# menu text on top of ICE CAVERN's dialogue (13 real fields, 300-312), and 1073 sat on Black Mage Village.
DEFAULT_TEXT_BLOCK = None
#: Where the player starts in a hub's room when nobody said where, and how far east of them the narrator stands: an NPC and
#: the player need 152 between them, and people who talk stand 250 to 400 apart (the laying-out-ff9-fields skill).
SPAWN, BESIDE = [0, 0], 300
#: What a room keeps beside its field.toml of the real room whose picture it borrows, as an import does: the camera, which
#: the build needs, and the floor, which it only checks the room's people and doors against.
CAMERA_FILE, FLOOR_FILE = "camera.bgx", "walkmesh.bgi"
MENU_ROWS = _choice.SCREEN_LINES - 1      # journeys + the stay row, under a question of one line

_NAME_RE = re.compile(r"^[A-Za-z0-9_]+$")     # a field/journey name -> EVT_/FBG_ token + comment/subdir-safe


def name_token(s, *, fallback="HUB") -> str:
    """Coerce a hub display name to an EVT_/FBG_ TOKEN: the ``[hub]`` ``name`` becomes ``EVT_<name>.eb`` +
    ``FBG_N<area>_<name>`` (validated by :data:`_NAME_RE`), so spaces/punctuation must collapse to underscores
    (``World Hub`` -> ``World_Hub``). Already-valid tokens pass through unchanged; empty -> ``fallback``."""
    t = re.sub(r"[^A-Za-z0-9_]+", "_", str(s)).strip("_")
    return t or fallback


#: A new hub's id lies below the ids that the forked regions of an arc get (``refarc.DEFAULT_ID_BASE``), which come later.
ID_END = 6000


def own_id(name, taken=()) -> int:
    """The field id of a new hub, from its ``name``: two hubs that are called differently rarely get the same one. (Two of one
    name can't be in one game whatever their ids are: a hub's mod folder and its room's files go by the name.) It lies in
    the upper half of a block of ids, where a campaign gets with its 51st room. One that is in ``taken`` is passed over.
    Raises ``ValueError`` when none is left."""
    ids = [i for i in range(_pack.CUSTOM_ID_MIN, ID_END) if i % _pack.BLOCK_SIZE >= _pack.BLOCK_SIZE // 2]
    at = int.from_bytes(hashlib.sha1(name_token(name).upper().encode("utf-8")).digest()[:4], "big") % len(ids)
    free = next((i for i in (*ids[at:], *ids[:at]) if i not in taken), None)
    if free is None:
        raise ValueError(f"no free field id for a hub in {ids[0]}–{ids[-1]}; type one yourself")
    return free


class HubError(ValueError):
    """A journeys.toml / hub-generation problem (caught + printed by the CLI)."""


@dataclass
class Journey:
    """One row of the journey menu, RESOLVED: the ``name`` on the menu, the ``entry`` field id it warps into, and the
    starting state the pick stamps before that warp (:mod:`ff9mapkit.journeystart`), with flags as indices and custom
    characters as ids. ``id`` is the stable slug. :func:`ff9mapkit.journey.manifest_to_hub_spec` makes one from every
    ``[[journey]]`` row, whichever command asked."""
    id: str
    name: str
    entry: int
    set_scenario: "int | None" = None
    entrance: "int | None" = None        # arrival entrance into the entry field (D8:2) -- frames the entry camera
    # The FULL hub-side story seed (narrative-state round 7 -- `story-seed --hub` derives these):
    # flags + save-backed words (ATE availability) + the party roster, all stamped by the journey
    # pick BEFORE the warp, so the destination members stay pure verbatim forks with no [startup].
    set_flags: "list" = field(default_factory=list)      # each: {flag = <bit>, value = 0|1}
    set_words: "list" = field(default_factory=list)      # each: {byte = <idx>, value = <u16>}
    party_add: "list" = field(default_factory=list)      # names, or a custom character's id (12-63)
    party_remove: "list" = field(default_factory=list)
    story: "str | None" = None           # a story's start in words, for the list only: its own rooms set it, and the hub
    #                                      keeps the player's place in it (ff9mapkit.home). None = the pick stamps the above

    @property
    def start(self) -> "_start.Start":
        return _start.Start(self.set_scenario, self.set_flags, self.set_words, self.party_add, self.party_remove)


@dataclass
class HubSpec:
    """The whole hub registry: the hub field's identity + backdrop + Moogle/narrator rig + the journeys."""
    name: str
    id: int
    area: int = DEFAULT_AREA
    borrow_bg: str = ""
    borrow_field: "int | None" = None       # the real field id whose camera `gen-hub --extract-camera` pulls
    camera: str = DEFAULT_CAMERA
    entry_settle: "int | str" = DEFAULT_ENTRY_SETTLE   # frames held black on entry (or "auto" = computed)
    text_block: "int | None" = DEFAULT_TEXT_BLOCK   # None => derived from `id`, auto-registered
    prompt: str = DEFAULT_PROMPT
    stay_text: str = DEFAULT_STAY
    player_model: "int | str" = MOOGLE_MODEL
    player_spawn: "list | None" = None
    narrator: str = DEFAULT_NARRATOR
    narrator_model: "int | str | None" = None    # None -> inherit player_model
    narrator_pos: "list | None" = None
    # Set-dressing (author-customizable): static [[prop]]s (save point / lamp / a bare standing moogle) +
    # ambient [[npc]]s (a talkable flavor character). All BG-borrow + the proven prop/npc build path.
    props: "list" = field(default_factory=list)          # each: {prop=<archetype>|model=N, pos, pose?, face?}
    ambient_npcs: "list" = field(default_factory=list)    # each: {archetype=<name>|model=N, pos, dialogue?}
    journeys: "list[Journey]" = field(default_factory=list)
    notes: "list" = field(default_factory=list)          # what the reader had to say about the rows; validate_hub
    #                                                      passes them on as warnings

    @property
    def narrator_model_resolved(self):
        return self.narrator_model if self.narrator_model is not None else self.player_model

    @property
    def stories(self) -> bool:
        """The file has stories, so the menu is a ``[journey_menu]`` (:mod:`ff9mapkit.hometoml`), which reads the rows."""
        return any(j.story is not None for j in self.journeys)


def _humanize(name: str) -> str:
    """``black_mage_village`` -> ``Black Mage Village`` -- a default menu label from a journey's token name."""
    return " ".join(w.capitalize() for w in str(name).replace("_", " ").split()) or str(name)


def hubspec_from_table(h: dict, journeys: "list[Journey]") -> HubSpec:
    """Build a :class:`HubSpec` from a parsed ``[hub]`` table + a resolved journey list. The single source
    of truth for the ``[hub]`` presentation schema: :func:`ff9mapkit.journey.manifest_to_hub_spec` resolves the rows
    and calls here, for every command that builds a hub. Raises :class:`HubError` on a missing required key;
    semantic checks stay in :func:`validate_hub`."""
    if "name" not in h:
        raise HubError("[hub] missing required key 'name' (becomes EVT_<name>.eb / FBG_N<area>_<name>)")
    if "id" not in h:
        raise HubError("[hub] missing required key 'id' (the hub field id, >= 4000)")
    return HubSpec(
        name=str(h["name"]),
        id=int(h["id"]),
        area=int(h.get("area", DEFAULT_AREA)),
        borrow_bg=str(h.get("borrow_bg", "")),
        borrow_field=int(h["borrow_field"]) if h.get("borrow_field") is not None else None,
        camera=str(h.get("camera", DEFAULT_CAMERA)),
        # a BOOLEAN entry_settle is on/off, not a frame count -- int(True) would bake a useless 1-frame
        # hold (the exact trap the old JOURNEYS.md example taught); true = the proven default, false = off;
        # "auto" passes through (the build computes the hold from the warp-in delta)
        entry_settle=(DEFAULT_ENTRY_SETTLE if h.get("entry_settle") is True else
                      0 if h.get("entry_settle") is False else
                      "auto" if _es.is_auto(h.get("entry_settle")) else
                      int(h.get("entry_settle", DEFAULT_ENTRY_SETTLE))),
        text_block=(int(h["text_block"]) if h.get("text_block") is not None else None),
        prompt=str(h.get("prompt", DEFAULT_PROMPT)),
        stay_text=str(h.get("stay_text", DEFAULT_STAY)),
        player_model=h.get("player_model", MOOGLE_MODEL),
        player_spawn=list(h["player_spawn"]) if "player_spawn" in h else None,
        narrator=str(h.get("narrator", DEFAULT_NARRATOR)),
        narrator_model=h.get("narrator_model"),
        narrator_pos=list(h["narrator_pos"]) if "narrator_pos" in h else None,
        props=[dict(p) for p in h.get("props", [])],
        ambient_npcs=[dict(n) for n in h.get("ambient_npcs", [])],
        journeys=journeys,
    )


def load_journeys(path) -> HubSpec:
    """Parse a ``journeys.toml`` into a :class:`HubSpec`, for gen-hub: the single-entry rows only. Raises
    :class:`HubError` on a STRUCTURAL problem (no ``[hub]`` table, a ``[[journey]]`` missing ``id``/``entry``, or a
    journey through campaigns, which needs the assembler); semantic checks (id band, dup ids, missing
    ``borrow_bg`` ...) are :func:`validate_hub`'s job so the CLI can print them all at once.

    It has NO READER OF ITS OWN. :mod:`ff9mapkit.journey` parses and resolves the file, as it does for
    assemble-journey and deploy-journey, so the same file gives the same hub whichever command reads it."""
    from . import journey as _journey                   # it imports this module, so only at call time
    try:
        man = _journey.load_journeys(path)
        if not man.hub:
            raise HubError(f"{Path(path)}: not a journeys manifest (no [hub] table)")
        if man.hub.get("room"):
            raise HubError(f"[hub] room = {man.hub['room']!r}: this hub is a room of yours, so there is nothing to generate. "
                           f"Build it like any other room; `ff9mapkit deploy-journey` installs it with the journeys.")
        for j in man.journeys:
            if not j.is_bare:
                raise HubError(f"[[journey]] {j.id!r}: a journey through campaigns (campaigns / entry = "
                               f"{{campaign, field}}) needs the journey ASSEMBLER (`ff9mapkit assemble-journey`, "
                               f"docs/JOURNEYS_OLDER.md), not gen-hub. gen-hub builds the single-entry form: "
                               f"entry = <field id>.")
        spec = _journey.manifest_to_hub_spec(man)
        spec.notes = [n for j in man.journeys for n in _journey.row_notes(j)]
        return spec
    except _journey.JourneyError as e:
        raise HubError(str(e)) from None


def validate_hub(spec: HubSpec) -> "tuple[list, list]":
    """Validate a :class:`HubSpec`. Returns ``(errors, warnings)`` -- errors abort generation, warnings are
    advisory (like :func:`ff9mapkit.campaign.lint_campaign`). The emitted field.toml then runs the kit's own
    :func:`ff9mapkit.build.validate` at build time; this catches the hub-spec-level problems early + clearly."""
    errors, warnings = [], list(spec.notes)

    if not spec.name or not _NAME_RE.match(spec.name):
        errors.append(f"[hub] name {spec.name!r} must be a non-empty token (A-Z, 0-9, _) -- it becomes "
                      f"EVT_<name> / FBG_N<area>_<name>")
    try:
        _pack.check_custom_id(spec.id, what="[hub] id")     # the ONE band validator: 4000-32767 AND the 9000-9012 hole
    except ValueError as e:
        errors.append(str(e))
    if spec.area < 10:
        errors.append(f"[hub] area {spec.area} must be >= 10 -- the BG-borrow loader builds 'FBG_N<area>' "
                      f"and reads 2 digits, so single-digit areas black-screen")
    if not spec.borrow_bg:
        errors.append("[hub] borrow_bg is required -- BG-borrow a real room (area >= 10) for the hub "
                      "backdrop. For a picture of your own, make the hub a room that you design: "
                      '[hub] room = "HOME/home.field.toml", with a [journey_menu] in it (docs/JOURNEYS.md)')
    if not spec.camera:
        errors.append("[hub] camera is required -- the borrowed room's .bgx (extract it from your install; "
                      "it's gitignored, you supply the bytes). Or set borrow_field = <id> and run "
                      "`gen-hub --extract-camera` to cache it automatically.")
    if spec.borrow_field is not None and not (isinstance(spec.borrow_field, int) and spec.borrow_field > 0):
        errors.append(f"[hub] borrow_field {spec.borrow_field!r} must be a positive real field id (the room "
                      f"whose camera --extract-camera pulls into the cache)")
    if not spec.journeys:
        errors.append("a hub needs at least one [[journey]] -- nothing to select")

    seen: set = set()
    for i, j in enumerate(spec.journeys):
        if not j.id or not _NAME_RE.match(j.id):
            errors.append(f"[[journey]] #{i}: id {j.id!r} must be a token (A-Z, 0-9, _) -- the stable slug")
        elif j.id in seen:
            errors.append(f"[[journey]] id {j.id!r} is duplicated -- journey ids must be unique")
        seen.add(j.id)
        if not (isinstance(j.entry, int) and j.entry > 0):
            errors.append(f"[[journey]] {j.id!r}: entry {j.entry!r} must be a positive field id "
                          f"(the warp destination)")
        elif j.entry == spec.id:
            warnings.append(f"[[journey]] {j.id!r}: entry {j.entry} is the hub itself -- picking it warps "
                            f"the hub onto itself")
        errors += [f"[[journey]] {j.id!r}: {bad}" for bad in _start.resolve(j.start)[1]]

    spawn = spec.player_spawn or [0, 0]      # the narrator defaults to the player spawn -> they'd overlap
    npos = spec.narrator_pos if spec.narrator_pos is not None else spawn
    if list(npos) == list(spawn):
        warnings.append(f"[hub] narrator_pos {list(npos)} == player_spawn (or unset) -- the player spawns "
                        f"INSIDE the narrator. Set player_spawn / narrator_pos at least 152 apart on "
                        f"the walkmesh (e.g. player [404,127], narrator [600,127] for a Gargan Roo backdrop).")

    if spec.text_block is not None and _deploystack.vanilla_fields_on(spec.text_block):
        warnings.append(f"[hub] text_block {spec.text_block} is a REAL FF9 block "
                        f"({_deploystack.describe_vanilla(spec.text_block)}) -- the base game is part of the "
                        f"engine's cumulative text merge, so the hub menu's text is written OVER that "
                        f"location's own dialogue, and a higher-priority stacked folder defining the same "
                        f"block also shadows it. Drop the key to derive it from the hub's field id.")
    rows = len(spec.journeys) + 1     # + the trailing stay row
    if rows > MENU_ROWS:
        warnings.append(f"{rows} menu rows (journeys + stay): the game shows a menu all at once, and the screen has room "
                        f"for about {MENU_ROWS}.")

    # set-dressing structural checks (unknown prop/archetype NAMES are caught by build.validate on the
    # emitted field.toml -- here we just ensure each row is well-formed so the emit produces valid TOML).
    def _check_pos(label, row):
        if not (isinstance(row.get("pos"), (list, tuple)) and len(row["pos"]) == 2):
            errors.append(f"{label}: needs pos = [x, z] (a point on the hub walkmesh)")
    for k, p in enumerate(spec.props):
        if p.get("prop") is None and p.get("model") is None:
            errors.append(f"[[hub.props]] #{k}: needs a 'prop' (archetype name, e.g. \"save_point\") or "
                          f"'model' (a GEO id) + optional 'pose'")
        _check_pos(f"[[hub.props]] #{k}", p)
    for k, n in enumerate(spec.ambient_npcs):
        if n.get("archetype") is None and n.get("model") is None:
            errors.append(f"[[hub.ambient_npcs]] #{k}: needs an 'archetype' (name, e.g. \"moogle\") or "
                          f"'model' (a GEO id)")
        _check_pos(f"[[hub.ambient_npcs]] #{k}", n)
    return errors, warnings


def _q(s) -> str:
    """A TOML-safe basic-string value (escape backslash + double-quote)."""
    return str(s).replace("\\", "\\\\").replace('"', '\\"')


def _model_toml(v) -> str:
    """Emit a model value: a numeric id (or digit string) bare, a GEO name quoted."""
    if isinstance(v, int):
        return str(v)
    s = str(v)
    return s if s.isdigit() else f'"{_q(s)}"'


def _settle_toml(v) -> str:
    """Emit an entry_settle value: a frame count bare, ``"auto"`` quoted (valid TOML)."""
    return '"auto"' if _es.is_auto(v) else str(v)


def _prop_block(p: dict) -> list:
    """A ``[[prop]]`` toml block from a ``[[hub.props]]`` row -- static set-dressing (a prop archetype by
    name, e.g. ``save_point``/``lamp``, or a raw ``model`` + ``pose`` for a bare standing figure)."""
    out = ["[[prop]]"]
    if p.get("prop") is not None:
        out.append(f'prop = "{_q(p["prop"])}"')
    elif p.get("model") is not None:
        out.append(f"model = {_model_toml(p['model'])}")
    pos = p.get("pos") or [0, 0]
    out.append(f"pos = [{int(pos[0])}, {int(pos[1])}]")
    if p.get("pose") is not None:
        out.append(f"pose = {_model_toml(p['pose'])}")
    if p.get("face") is not None:
        out.append(f"face = {int(p['face'])}")
    out.append("")
    return out


def _ambient_npc_block(n: dict, idx: int) -> list:
    """A non-narrator ``[[npc]]`` block from a ``[[hub.ambient_npcs]]`` row -- a flavor character (talk -> its
    ``dialogue`` line, if any). Resolved by ``archetype`` name or raw ``model``."""
    out = ["[[npc]]", f'name = "{_q(n.get("name") or f"Ambient_{idx}")}"']
    if n.get("archetype") is not None:
        out.append(f'archetype = "{_q(n["archetype"])}"')
    elif n.get("model") is not None:
        out.append(f"model = {_model_toml(n['model'])}")
    pos = n.get("pos") or [0, 0]
    out.append(f"pos = [{int(pos[0])}, {int(pos[1])}]")
    if n.get("dialogue"):
        out.append(f'dialogue = "{_q(n["dialogue"])}"')
    out.append("")
    return out


def backdrop(borrow_bg) -> "tuple[str, int, int]":
    """``(borrow_bg, area, field id)`` of the game's own picture by this name, with or without the ``FBG_N<area>_`` in
    front of it. Raises :class:`HubError` for one that a hub can't stand in front of, in words for whoever typed it."""
    from .catalog import picture, pictures_like
    name = re.sub(r"^FBG_N\d\d_", "", str(borrow_bg).strip().upper())
    found = picture(name)
    if found is None:
        like = pictures_like(name)
        raise HubError(f"the game has no picture {name!r}. " + (f"Did you mean {' or '.join(like)}?" if like else
                       "`ff9mapkit list-fields` lists them; the name begins behind FBG_N and the two digits."))
    if found[0] < 10:
        raise HubError(f"{name} is a picture of area {found[0]}, and a room can't borrow one of an area below 10: the screen "
                       f"stays black. Pick another one.")
    return name, *found


def room_file(folder) -> Path:
    """Where the room in ``folder`` lies: ``World_Hub`` -> ``World_Hub/world_hub.field.toml``."""
    folder = Path(folder)
    return folder / f"{folder.name.lower()}.field.toml"


def room_line(rel) -> str:
    """What ``[hub]`` says when the hub is a room of the author's."""
    return f'room = "{_q(Path(rel).as_posix())}"   # the hub is a room of yours: edit it like any other'


def campaign_line(folder) -> str:
    """... and when it is a campaign of theirs."""
    return f'campaign = "{_q(folder)}"   # the hub is this campaign. The stories lead back to its first room'


def beside(spawn) -> list:
    """Where the narrator of a hub's room stands, when nobody said where."""
    return [spawn[0] + BESIDE, spawn[1]]


def picture_field(area, borrow_bg) -> "int | None":
    """The real field that this picture is of, when ``area`` is the picture's own."""
    from .catalog import picture
    found = picture(borrow_bg)
    return found[1] if found and found[0] == area else None


def _area_title_lines(spec) -> list:
    """Emit the area-title autohide when the hub BG-borrows a real AREA-TITLE room (Ice Cavern, Mognet
    Central, ...): that room's localized title overlay is Active by default and the synthesized hub has no
    donor ``.eb`` to retire it, so it would sit there statically claiming to be that place. Resolve the
    overlay range OFFLINE (areatitle manifest) so the build needn't re-read resources.assets. Best-effort:
    degrade to nothing if the manifest is unreachable (a non-area-title borrow returns nothing anyway)."""
    try:
        from . import areatitle
        rng = areatitle.title_range(f"FBG_N{int(spec.area):02d}_{spec.borrow_bg}")
    except Exception:
        rng = None
    if not rng:
        return []
    return [f"hide_area_title = true            # borrows an area-title room but isn't that place --",
            f"area_title_overlays = [{rng[0]}, {rng[1]}]    # hide its title card (mapLocalizeAreaTitle.txt)"]


def render_hub_field_toml(spec: HubSpec, *, source: "str | None" = None, room: bool = False) -> str:
    """The hub ``field.toml`` text -- valid TOML the existing build/deploy path compiles. Mirrors the proven
    hand-authored ``examples/world_hub/hub.field.toml`` shape (BG-borrow + Moogle PC + narrator + the journey
    ``[[choice]]``). ``source`` (the journeys.toml name) is noted in the header comment. ``room`` = the author gets the
    file as a room of their own (``[hub] room``): it is written once, and its menu reads the rows in every case."""
    src = f" from {source}" if source else ""
    cancel = len(spec.journeys)            # the trailing stay row's 0-based index = number of journeys
    of = (spec.borrow_field or picture_field(spec.area, spec.borrow_bg)) if room else None
    spawn = spec.player_spawn or [0, 0]
    npos = spec.narrator_pos or list(spawn)
    if room and list(npos) == list(spawn):
        npos = beside(spawn)
    L = [
        "# ============================================================================",
        "#  THE HUB: the room your stories start from and lead back to.",
        "#  It is a room like any other, and this file is yours: paint it, furnish it, put people in it",
        "#  (docs/FORMAT.md). Its menu is filled from the [[journey]] rows of the journeys.toml",
        "#  (docs/JOURNEYS.md).",
        "# ============================================================================",
        "",
    ] if room else [
        "# ============================================================================",
        f"#  WORLD HUB -- generated by `ff9mapkit {'assemble-journey' if spec.stories else 'gen-hub'}`{src}.",
        "#  A journey selector: walk as the Moogle, talk to the narrator -> a menu of journeys ->",
        "#  each row warps you into that journey's entry field (the in-game-proven choice `warp`",
        "#  action + `[player] model=`). REGENERATE after editing the journeys.toml -- this file is a",
        "#  build artifact, hand edits are overwritten. (memory: project-ff9-world-hub)",
        "# ============================================================================",
        "",
    ]
    L += [
        "[field]",
        f"id = {spec.id}",
        f'name = "{_q(spec.name)}"',
        f'borrow_bg = "{_q(spec.borrow_bg)}"   # a real room as the backdrop (area >= 10)',
        f"area = {spec.area}",
        *([f"borrow_field = {of}   # the real room of this picture: the app shows it, and the game's fixes for it hold here"]
          if of else []),
        *([f"text_block = {spec.text_block}"] if spec.text_block is not None else []),
        *(["hide_area_title = true   # the title card on the picture, if it has one, names another place"] if room else
          _area_title_lines(spec)),
        "",
        "[camera]",
        *(["# The camera of the picture comes out of your game. Don't commit it: `ff9mapkit deploy-journey` gets it again."]
          if of else []),
        f'borrow = "{_q(spec.camera)}"   # the borrowed room\'s camera' + (
            "" if of else " (gitignored; extract from your install)"),
        *([f"entry_settle = {_settle_toml(spec.entry_settle)}   # hold black on entry so the camera "
           f"settles unseen (no warp-in ease); 0 = off, \"auto\" = computed"] if spec.entry_settle else []),
        "",
        *(["# A new hub does not know the floor of its picture. When the player or the narrator would stand off it,",
           "# `ff9mapkit deploy-journey` moves them onto it. A place that you give them stays."]
          if of and not spec.player_spawn else []),
        "[player]",
        f"spawn = [{spawn[0]}, {spawn[1]}]",
        f"model = {_model_toml(spec.player_model)}   # walk the hub as the Moogle ([player] model=)",
        "",
        "[[npc]]",
        f'name = "{_q(spec.narrator)}"   # the narrator -- talk to open the journey menu',
        f"pos = [{npos[0]}, {npos[1]}]",
        f"model = {_model_toml(spec.narrator_model_resolved)}",
        "",
    ]
    if spec.props or spec.ambient_npcs:
        L += ["# What stands about, and who."] if room else [
            "# Set-dressing (author-customizable via [[hub.props]] / [[hub.ambient_npcs]]): static props",
            "# + ambient flavor NPCs. All BG-borrow; the proven prop/npc build path compiles them."]
        L.append("")
    for p in spec.props:
        L += _prop_block(p)
    for k, n in enumerate(spec.ambient_npcs):
        L += _ambient_npc_block(n, k)
    if spec.stories or room:
        L += ["# The journey menu: a row for every [[journey]] of the journeys.toml, which has to lie beside this file or",
              "# one or two folders up. The pick begins a story, or offers to go on where the player left it.",
              "[journey_menu]",
              f'npc = "{_q(spec.narrator)}"',
              *([f'prompt = "{_q(spec.prompt)}"'] if spec.prompt != DEFAULT_PROMPT else []),
              *([f'stay = "{_q(spec.stay_text)}"'] if spec.stay_text != DEFAULT_STAY else []),
              *(["# original_game = true          # one more row, which starts the original game"] if room else []),
              ""]
        return "\n".join(L)
    L += [
        "# The journey menu: each option warps to a journey's entry field; set_scenario (optional) seeds",
        "# the beat hub-side before the warp. The trailing row has no warp -- it just closes the menu.",
        "[[choice]]",
        f'npc = "{_q(spec.narrator)}"',
        f'prompt = "{_q(spec.prompt)}"',
        f"cancel = {cancel}                  # B / cancel -> the last row (no warp)",
        "instant = true                  # pop the menu fully drawn ([IMME]) -- a selector, like FF9 shop menus",
        "",
    ]
    for j in spec.journeys:
        L.append("[[choice.options]]")
        L.append(f'text = "{_q(j.name)}"')
        L.append(f"warp = {j.entry}")
        if j.set_scenario is not None:
            L.append(f"set_scenario = {j.set_scenario}")
        if j.set_flags:
            rows = ", ".join("{ flag = %d, value = %d }" % (int(p["flag"]), int(p.get("value", 1)))
                             for p in j.set_flags)
            L.append(f"set_flags = [ {rows} ]")
        if j.set_words:
            rows = ", ".join("{ byte = %d, value = %d }" % (int(w["byte"]), int(w["value"]))
                             for w in j.set_words)
            L.append(f"set_words = [ {rows} ]   # save-backed words (e.g. the ATE availability state)")
        for key, who in (("party_add", j.party_add), ("party_remove", j.party_remove)):
            if who:                                      # a custom character's id stays a number: quoted, it is no name
                L.append(f"{key} = [ " + ", ".join(str(n) if isinstance(n, int) else f'"{_q(n)}"' for n in who) + " ]")
        if j.entrance is not None:
            L.append(f"entrance = {j.entrance}   # arrival entrance -> frames the entry camera (no static frame)")
        L.append("")
    L.append("[[choice.options]]")
    L.append(f'text = "{_q(spec.stay_text)}"   # no warp -- closes the menu')
    L.append("")
    return "\n".join(L)


def menu_lines(spec: HubSpec) -> list:
    """The menu as gen-hub and assemble-journey print it: where each row goes and everything its pick stamps, so a
    starting state that is missing something can be seen before it is played."""
    out = []
    for j in spec.journeys:
        starts = j.story if j.story is not None else _start.describe(j.start)
        out.append(f"  {j.name!r} -> field {j.entry}" + (f", starts with {starts}" if starts else ""))
    return out


def _relpath(target, start_dir) -> str:
    """A forward-slash path from ``start_dir`` to ``target`` -- repo-relative (portable across clones/OSes),
    falling back to absolute only across Windows drives."""
    target, start_dir = Path(target).resolve(), Path(start_dir).resolve()
    try:
        return Path(os.path.relpath(target, start_dir)).as_posix()
    except ValueError:                              # different drives on Windows -> can't relativize
        return target.as_posix()


def extract_camera_into_spec(spec: HubSpec, out_dir, *, game=None, force=False) -> dict:
    """Pull the ``[hub] borrow_field`` room's camera into the gitignored workspace cache and point
    ``spec.camera`` at that ONE central copy (a repo-relative path from ``out_dir``). Returns the
    ``extract.cache_field`` result. Shared by :func:`generate` (gen-hub) and the journey assembler's hub emit
    (:func:`ff9mapkit.journey.generate_hub`) so both auto-provision the borrowed camera identically. Needs the
    install + UnityPy."""
    if not spec.borrow_field:
        raise HubError("camera extraction needs [hub] borrow_field = <real field id> (the room whose camera "
                       "to extract; e.g. borrow_field = 950). Or supply the [hub] camera .bgx yourself.")
    from . import extract as _extract
    extracted = _extract.cache_field(spec.borrow_field, game=game, force=force)
    spec.camera = _relpath(extracted["camera"], Path(out_dir))   # point at the ONE central cache copy
    return extracted


def generate(journeys_path, out_path=None, *, extract_camera=False, game=None, force=False) -> dict:
    """Load a ``journeys.toml``, validate it, and emit the hub ``field.toml``. Returns a summary
    ``{path, spec, warnings, journeys, extracted}``. Raises :class:`HubError` on a validation error.
    ``out_path`` defaults to ``hub.field.toml`` beside the registry; a directory ``out_path`` writes
    ``hub.field.toml`` inside it.

    ``extract_camera`` (needs the install + UnityPy): pull the borrowed room's camera (``[hub]
    borrow_field``) into the gitignored workspace cache once and point the emitted ``[camera] borrow`` at
    that single central copy -- so ``gen-hub`` then build/deploy "just works", no manual extract step."""
    journeys_path = Path(journeys_path)
    spec = load_journeys(journeys_path)
    errors, warnings = validate_hub(spec)
    if errors:
        raise HubError("journeys.toml validation failed:\n  - " + "\n  - ".join(errors))
    out_path = Path(out_path) if out_path else (journeys_path.parent / "hub.field.toml")
    if out_path.is_dir():
        out_path = out_path / "hub.field.toml"

    extracted = None
    if extract_camera:
        extracted = extract_camera_into_spec(spec, out_path.parent, game=game, force=force)

    text = render_hub_field_toml(spec, source=journeys_path.name)
    out_path.write_text(text, encoding="utf-8", newline="\n")
    return {"path": out_path, "spec": spec, "warnings": warnings, "journeys": len(spec.journeys),
            "extracted": extracted}
