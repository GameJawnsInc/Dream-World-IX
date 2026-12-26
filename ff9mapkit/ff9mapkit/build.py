"""Compile a declarative ``field.toml`` project into a Memoria mod folder.

One ``field.toml`` describes one field; a mod is one or more of them sharing a mod root. The
builder turns a project into:
  * the background scene  FieldMaps/<FBG>/<FBG>.bgx + overlay PNGs + <FBG>.bgi.bytes (walkmesh)
  * the event script      field/<lang>/EVT_<name>.eb.bytes  (all languages), built from the
                          blank field by the content injectors
  * dialogue text         FF9_Data/embeddedasset/text/<lang>/field/<textBlock>.mes
  * registration          a DictionaryPatch FieldScene line, BattlePatch (if encounters),
                          and ModDescription.xml

See docs/FORMAT.md for the schema. The whole build is offline and deterministic, so it can be
validated by diffing against known-good assets before ever launching the game.
"""

from __future__ import annotations

import difflib as _difflib
import itertools
import math
import shutil
import struct
import tomllib
from dataclasses import dataclass, field as _dc_field
from typing import NamedTuple
from pathlib import Path

from .config import LANGS, ModLayout, fbg_name
from .content import ambient as _ambient
from .content import ate as _ate
from .content import behaviortoml as _behaviortoml
from .content import camera as _camera
from .content import choice as _choice
from .content import coop as _coop
from .content import cutscene as _cutscene
from .content import conductor as _conductor
from .content import encounter as _enc
from .content import entrylock as _entrylock
from .content import event as _event
from .content.chest import ITEM_CAP as _CHEST_ITEM_CAP   # the bag holds 99 of an item (FF9Item_Add)
from .content import gateway as _gw
from .content import jump as _jump
from .content import ladder as _ladder
from .content import movement as _movement
from .content import music as _music
from .content import npc as _npc
from .content import gauge as _gauge
from .content import numinput as _numinput
from .content import qte as _qte
from .content import siege as _siege
from .content import household as _household
from .content import texttable as _texttable
from .content import object as _object
from .content import onentry as _onentry
from .content import pathfind as _pathfind
from .content import platform as _platform
from .content import prop as _prop
from .content import region as _region
from .content import party as _party
from .content import playable as _playable
from .content import reinit as _reinit
from .content import entry_settle as _entry_settle
from .content import walkmesh_hotfix as _walkmesh_hotfix
from .content import mechanism as _mechanism
from .content import savepoint as _savepoint
from .content import bed as _bed
from .content import shadow as _shadow
from .content import shop as _shop
from .content import motion as _motion
from .content import photo as _photo
from .content import summon as _summon
from .content import synthesis as _synthesis
from .content import startup as _startup
from .content import text as _text
from .content import tile_animation as _tile_animation
from . import abilities as _abilities
from . import animations as _animations
from . import deploystack as _deploystack     # the REAL-mesID table (vanilla_fields_on); imports no build code
from . import archetypes as _archetypes
from . import blockmodel as _blockmodel          # THE model/anims precedence, shared with the GUI
from . import crowding as _crowding              # rows standing too close; the Inspector reads the same
from . import prop_archetypes as _prop_archetypes
from ._held_poses import HELD_POSES                  # (carrier_model, prop_model) -> (bone, held_pose)
from . import catalog as _catalog
from . import eventanim as _eventanim
from . import fileformat as _fileformat     # the format = N line: a newer file is refused, an older one upgraded
from . import flags as _flags
from . import home as _home
from . import things as _things
from . import hometoml as _hometoml
from . import items as _items
from . import itemstats as _itemstats
from .content import itemdata as _itemdata
from . import data as _data
from . import mapconfig as _mapconfig
from . import tomlcache as _tomlcache
from .eb import EbScript, opcodes
from .eb import disasm as _disasm
from .eb.disasm import iter_code
from .scene import bgi, bgx, cam, guide
from .scene import entityjoin as _entityjoin
from . import walkmesh_hotfixes as _walkmesh_hotfixes


class BuildError(RuntimeError):
    pass


# --------------------------------------------------------------------------- project model
# Two-surface authoring (Godot-style): the SCENE (where things are) and the LOGIC (what they do) can
# live in separate files. `<x>.field.toml` is the project (logic: dialogue, conditions, events,
# encounters + content identity by `name`); a sibling `<x>.scene.toml` is owned/overwritten by the
# Blender add-on (spatial: camera, walkmesh, layers, player spawn, camera zones, and each entity's
# position/zone tagged by name). `load` OVERLAYS the scene onto the field by name, so Blender never
# clobbers your script. Single-file field.tomls (no scene sibling) build exactly as before.

_SCENE_SCALAR = ("camera", "walkmesh", "layers", "camera_zone")   # spatial sections the scene owns
_ENTITY_LISTS = _entityjoin.ENTITY_LISTS                           # split logic + spatial, joined per row


def _merge_entities(base_list, scene_list):
    """Join a field.toml entity list (logic) with its scene.toml twin (spatial): by the scene row's
    ``row`` index (how the Blender add-on carries an UNNAMED field row, e.g. an imported gateway), else by
    ``name``; scene wins per key; scene-only rows are appended, field-only rows kept. The ONE join, shared
    with the add-on's Import Field -- see scene/entityjoin.py."""
    return _entityjoin.merge_entities(base_list, scene_list)


def _auto_settle_frames(project, warnings=None) -> int:
    """Resolve ``[camera] entry_settle = "auto"`` -> a computed frame count (content.entry_settle's
    estimator: the spawn's clamped-screen warp-in delta under the engine's geometric smooth-cam ease,
    baked for the default CameraStabilizer 85). The LOAD camera (index 0) + ``[player] spawn`` drive
    it; an unresolvable camera (e.g. a missing borrow .bgx) degrades to the proven default 45. Either
    way the chosen value is surfaced once through ``warnings`` so the build output shows what "auto"
    picked."""
    try:
        camera = resolve_camera(project)
        spawn = (project.raw.get("player") or {}).get("spawn") or (0, 0)
        n = _entry_settle.estimate_entry_settle(camera, spawn)
        d = _entry_settle.warp_in_delta_px(camera, spawn)
        msg = (f'[camera] entry_settle = "auto" -> {n} frames (warp-in delta {d:.0f}px, '
               f'CameraStabilizer {_entry_settle.DEFAULT_STABILIZER})')
    except Exception as e:                          # a camera that can't resolve offline -- never a crash
        n = _entry_settle.DEFAULT_ENTRY_SETTLE
        msg = (f'[camera] entry_settle = "auto": the camera could not be resolved ({e}) -- '
               f'falling back to the proven default {n}')
    if warnings is not None and msg not in warnings:   # build_script runs once per language -- say it once
        warnings.append(msg)
    return n


def _camera_entry_settle(cam):
    """The ``entry_settle`` a camera table (dict) or [[camera]] multicam list carries, or None.
    None means ABSENT (the build then defaults to "auto"); an explicit 0/false is the opt-out and
    must round-trip as itself -- on multicam, a truthy value in any block wins (the settle is one
    Main_Init-wide hold), else an explicit 0/false wins over absence."""
    if isinstance(cam, dict):
        return cam.get("entry_settle")
    if isinstance(cam, list):
        vals = [c.get("entry_settle") for c in cam if isinstance(c, dict)]
        return next((v for v in vals if v), next((v for v in vals if v is not None), None))
    return None


#: The [camera] keys that are LOGIC, not placement, so the field.toml owns them. A scene's [camera] replaces
#: the field's WHOLESALE (merged per key, a room that stopped scrolling would keep its old wide range under a
#: camera re-solved for one screen), so a Blender re-export -- which writes none of these -- dropped them. Each
#: is read off camera 0: ``entry_settle`` (the entry black-hold), ``control_direction`` (the WASD-vs-camera
#: twist an import records from its donor) and ``scroll`` ``frame_count`` / ``scroll_type`` (how the scrolling
#: camera eases onto the player; the add-on writes only ``enabled``).
_CAMERA_LOGIC = ("control_direction",)
_CAMERA_SCROLL_LOGIC = ("frame_count", "scroll_type")


def _first_camera(cam):
    """Camera 0's table of a ``[camera]`` table or a ``[[camera]]`` list, or None."""
    if isinstance(cam, dict):
        return cam
    if isinstance(cam, list) and cam and isinstance(cam[0], dict):
        return cam[0]
    return None


def _camera_logic_graft(base_cam, scene_cam) -> dict:
    """The field.toml's camera LOGIC keys a scene camera does not set, to put back into its camera 0. The
    scene's own value always wins; a scene camera with no ``scroll`` table takes no scroll keys back (the
    room no longer scrolls)."""
    s0 = _first_camera(scene_cam)
    if s0 is None:
        return {}
    graft = {}
    es = _camera_entry_settle(base_cam)
    if es is not None and _camera_entry_settle(scene_cam) is None:
        graft["entry_settle"] = es
    b0 = _first_camera(base_cam) or {}
    for k in _CAMERA_LOGIC:
        if k in b0 and k not in s0:
            graft[k] = b0[k]
    bs, ss = b0.get("scroll"), s0.get("scroll")
    if isinstance(bs, dict) and isinstance(ss, dict):
        keep = {k: bs[k] for k in _CAMERA_SCROLL_LOGIC if k in bs and k not in ss}
        if keep:
            graft["scroll"] = {**ss, **keep}
    return graft


def _merge_scene(base: dict, scene: dict) -> dict:
    """Overlay a Blender `scene.toml` onto a `field.toml` dict. Spatial sections come from the scene;
    content lists merge by name (scene = position/zone, field = logic)."""
    merged = dict(base)
    for key in _SCENE_SCALAR:
        if key in scene:
            merged[key] = scene[key]
    if "camera" in scene:                       # the scene owns the SPATIAL camera, the field its logic keys
        graft = _camera_logic_graft(base.get("camera"), merged["camera"])
        if graft:
            cam = merged["camera"]
            merged["camera"] = {**cam, **graft} if isinstance(cam, dict) else [{**cam[0], **graft}] + list(cam[1:])
    if "player" in scene:
        merged["player"] = {**base.get("player", {}), **scene["player"]}
    for key in _ENTITY_LISTS:
        if key in base or key in scene:
            merged[key] = _merge_entities(base.get(key, []), scene.get(key, []))
    return merged


class SceneFileError(tomllib.TOMLDecodeError):
    """A scene file (the Blender-owned ``<x>.scene.toml``) that does not parse -- or is not UTF-8 text -- its
    message NAMING the file.
    Still a ``TOMLDecodeError`` (so a ``ValueError``): every handler that caught the bare parse error catches
    this one the same way, and only the words change. Carries the parse error's ``msg`` / ``doc`` / ``pos`` /
    ``lineno`` / ``colno`` when it has them, and ``path``."""

    def __init__(self, path, err):
        # ValueError's own __init__: TOMLDecodeError's differs across Pythons (3.14 takes msg, doc, pos)
        ValueError.__init__(self, f"{Path(path).name} could not be read: {err}")
        self.path = Path(path)
        for attr in ("msg", "doc", "pos", "lineno", "colno"):
            if hasattr(err, attr):
                setattr(self, attr, getattr(err, attr))


class FieldTomlError(tomllib.TOMLDecodeError):
    """A field.toml that does not parse, its message carrying a plain-words hint where one is known. Still a
    ``TOMLDecodeError`` (so a ``ValueError``), so every existing handler catches it the same way."""

    def __init__(self, err, hint: str):
        ValueError.__init__(self, f"{err} -- {hint}")
        for attr in ("msg", "doc", "pos", "lineno", "colno"):
            if hasattr(err, attr):
                setattr(self, attr, getattr(err, attr))


def _toml_hint(text: str, err) -> str | None:
    """Why a parse error happened, when the bare message hides it. The common one: an inline table ``{ ... }``
    broken across lines -- TOML 1.0 forbids that, and tomllib reports "Invalid initial character for a key
    part" at the line where the ``{`` opened, which reads as if that line's key were wrong."""
    import re
    ln = getattr(err, "lineno", None)
    if not ln:                                  # Python before 3.14 names the line only in the message
        said = re.search(r"\(at line (\d+), column \d+\)", str(err))
        ln = int(said[1]) if said else None
    if not ln:
        return None
    lines = text.splitlines()
    if not 1 <= ln <= len(lines):
        return None
    line = re.sub(r'"(?:[^"\\]|\\.)*"|\'[^\']*\'', "", lines[ln - 1].split("#", 1)[0])  # drop strings + comment
    if line.count("{") > line.count("}"):
        return ("an inline table { ... } must stay on one line in TOML; join it onto one line, or use a "
                "[[table]] block for a long one")
    return None


def _find_scene(field_path: Path, base: dict):
    """The scene overlay for a field.toml: explicit ``[scene] file`` wins, else a sibling
    ``<stem>.scene.toml`` (``<x>.field.toml`` -> ``<x>.scene.toml``). Returns the parsed dict or None."""
    ref = base.get("scene", {}).get("file")
    if ref:
        sp = (field_path.parent / ref)
    else:
        nm = field_path.name
        stem = nm[:-len(".field.toml")] if nm.endswith(".field.toml") else field_path.stem
        sp = field_path.parent / f"{stem}.scene.toml"
    if not sp.is_file():
        return None
    try:
        scene = _tomlcache.load_toml(sp)
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:   # the bare error named no file: Check, Build
        raise SceneFileError(sp, e) from e      # and the CLI said "Invalid value (at line 2 ...)" -- or, for a
        # file saved in another encoding, "'utf-8' codec can't decode byte" -- as if the field.toml had it
    return _fileformat.upgrade(scene, "scene", where=sp.name)


class PathTraversalError(ValueError):
    """A ``field.toml`` asset reference resolved OUTSIDE its trusted roots -- an absolute path or a ``..``
    escape. Raised by :meth:`FieldProject.path` so an untrusted/shared field.toml can't make the build read an
    arbitrary file off the builder's disk (and bake its bytes into the shared mod). Two roots are trusted: the
    toml's OWN directory, and the workspace extract cache's ``fields/`` subtree (``provision.cache_dir()`` --
    the documented central-copy home of ``extract-field`` cameras/walkmeshes; its LOCATION is env/install
    controlled, never toml-controlled, so a hostile toml still can't choose what the build reads). A
    ``ValueError`` subclass so existing ``except ValueError`` handlers still catch it."""


def _desugar_ferries(raw: dict) -> None:
    """Expand every ``[[ferry]]`` into an ordinary ``[[choice]]`` with worldmap-exit option rows.

    THE FERRY LANE. Stock FF9 books boat travel through a PERSON -- you talk to the Blue Narciss's
    captain and pick a port -- not by walking through one unmarked door per destination. This block is
    that idiom, productized: an NPC whose talk menu sails you to any of several OVERWORLD landings.

    It desugars rather than growing a parallel implementation, so a ferry inherits the whole proven
    choice pipeline for free: the ONE-text-entry prompt+rows assembly (and with it the window-geometry
    law -- the entry carries its own [STRT]/[TAIL] geometry, which is why a ferry menu is authored as
    text, never hand-pointed), CANCEL-picks-the-last-row, the runtime availability mask, flag gating,
    and every existing ``raw["choice"]`` consumer in this module. The only genuinely new byte-level
    behaviour is the per-row worldmap exit itself (``choice.option_body``'s ``worldmap`` arm), which
    reuses ``worldexit.worldmap_exit_body`` -- the same primitive a walk-out gateway uses.

    Shape::

        [[ferry]]
        npc = "Purser"                 # must name an [[npc]]
        prompt = "Where shall we sail?"
        decline = "Stay ashore."       # REQUIRED -- the last row, which CANCEL/B also picks
        decline_reply = "..."          # optional line after declining
        instant = true                 # optional -- pop the menu fully drawn (default true here)

        [[ferry.destination]]
        name = "Ashvale"               # the menu row
        arrive = [60.0, -1168.0]       # where you land on the overworld
        arrive_face = 192              # facing there (0=S 64=W 128=N 192=E)
        reply = "..."                  # optional line before the fade

    The decline row is appended LAST on purpose: with no ``[PCHC]`` pre-tags the engine's CANCEL (B)
    returns the last row, so "changed my mind" is the free default and a mis-press can never sail you
    somewhere. Validation lives in :func:`lint_project` under the ``[[ferry]]`` label so errors point at
    the surface the author wrote, not at the generated choice."""
    ferries = raw.get("ferry") or []
    if not ferries:
        return
    from . import flags as _flags
    choices = raw.setdefault("choice", [])
    for f in ferries:
        opts = []
        for d in (f.get("destination") or []):
            o = {"text": d.get("name", "?")}
            if "reply" in d:
                o["reply"] = d["reply"]
            if "arrive" in d:
                o["worldmap"] = {"arrive": d["arrive"], "face": d.get("arrive_face", 0)}
                if "depart_code" in d:
                    # THE DEPARTURE ARM (scene-ladder rung 2b): the arm writes the pending-port
                    # code into the world-flags byte and lands at the ferry's STAGE (the home
                    # quay's waters) instead of the destination -- the overworld's departure
                    # director (WORLD11) plays the sail and completes the journey to the real
                    # arrive point. The toml keeps the honest destination in `arrive=`; the
                    # swap here is the mechanism. Requires `[ferry] stage_arrive`.
                    o["worldmap"]["depart"] = (int(f.get("depart_byte",
                                                         _flags.FERRY_DEPART_BYTE)),
                                               int(d["depart_code"]))
                    stage = f.get("stage_arrive")     # absent -> lint_project reports it
                    if stage is not None:
                        o["worldmap"]["arrive"] = stage
                        o["worldmap"]["face"] = int(f.get("stage_face", d.get("arrive_face", 0)))
            opts.append(o)
        if "save" in f:
            # the SAVE row -- one NPC is both ferry and save point, so the hall needs no twin
            # save-moogle prop standing beside him (the Lantern Hall shipped two identical
            # model-220 moogles 330u apart and the playtester read them as clutter).
            sv = {"text": f["save"], "save": True}
            if "save_reply" in f:
                sv["reply"] = f["save_reply"]
            opts.append(sv)
        if "decline" in f:
            dec = {"text": f["decline"]}
            if "decline_reply" in f:
                dec["reply"] = f["decline_reply"]
            opts.append(dec)                       # LAST: CANCEL/B lands here
        ch = {"options": opts}
        for k in ("npc", "zone", "prompt", "speaker", "tail", "trigger", "default", "cancel"):
            if k in f:
                ch[k] = f[k]
        ch["instant"] = f.get("instant", True)     # a travel menu wants to pop, not type on
        ch["_ferry"] = True                        # provenance, so lint can label errors correctly
        choices.append(ch)


# The fieldschema harvest seam: while fieldschema.harvesting() is active this is a wrapper that
# clothes the merged raw tree in a recording dict, so the schema harvest sees every key the load
# pipeline itself probes (flag resolution, the ferry/siege desugarers) as well as the build's.
# Identity (None) in production -- see fieldschema.py.
_load_instrument = None

_FROM_THE_FILES = object()                         # FieldProject.place: nobody has said, look


@dataclass
class FieldProject:
    raw: dict
    base_dir: Path
    # Per-member campaign once-flag base (set by campaign.build_campaign). None => the single-field
    # safe-band auto bands (flags.AUTO_*_BASE via _FlagAlloc, which also skips this project's own
    # authored flag indices).
    flag_base: int | None = None
    flags_per_field: int = 64    # width of this member's flag block -> the overflow guard's choice cap
    more_flags: tuple = ()       # where its further blocks of that width start, for a room whose row has several
    # A journey's starting state, for the room New Game goes STRAIGHT into (set by campaign.build_campaign): the keys
    # of the hub menu row that would have set it (journeystart.option). None => the hub sets it, or there is none.
    journey_start: dict | None = None
    # The authored file this project was loaded from (None when constructed from a dict, as tests
    # and generators do). lint_unknown_keys re-reads it to check what the USER typed, pre-merge.
    toml_path: Path | None = None
    # What this room is to the stories of a hub (home.Place), or None: set by campaign.build_campaign, which knows. A
    # room that is built by itself reads it from the campaign and journeys files around it, when something asks (home).
    place: object = _FROM_THE_FILES
    # What this room's campaign gives it (campaign.MemberOf), for a room that is loaded by itself. None: it is in no
    # campaign, or the campaign's own build has set all of that above.
    member: object = None
    # The dialogue block that the deploy of this room alone has for it, before the one in its file: the one that somebody
    # chose, or the one that the journey gave the room in that mod folder.
    block: int | None = None
    # Story flags that rooms outside this one set: for the check that a flag which something here waits for is set at all.
    external_settable: frozenset = frozenset()
    ask_settable: object = None  # ... and a function that gives those of a hub, which reads every room of its stories
    was: tuple = ()              # what the room was called before (campaign.Member.was)

    def take_flags(self, plan, starts) -> None:
        """The story flags that the campaign ``plan`` gives this room: blocks that start at ``starts``."""
        self.flag_base, *more = starts
        self.more_flags, self.flags_per_field = tuple(more), plan.flags_per_field

    @property
    def home(self):
        """:class:`ff9mapkit.home.Place` of this room, or None when no story has to do with it."""
        if self.place is _FROM_THE_FILES:
            from .journey import place_of
            self.place = place_of(self.toml_path, self.field.get("id")) if self.toml_path is not None else None
        return self.place

    @classmethod
    def load(cls, toml_path, *, flag_names: dict | None = None, home=_FROM_THE_FILES) -> "FieldProject":
        """The room in ``toml_path``, ready to check or build. A build of its whole campaign says what the room is to a
        hub (``home``) and which shared flags it can name (``flag_names``). Without ``home`` the room is loaded BY ITSELF,
        and gets the same from the files around it (:func:`ff9mapkit.journey.member_of`): a room that is checked or
        deployed alone must not become another one. ``flag_names`` then only adds to what is found there."""
        p = Path(toml_path)
        data = p.read_bytes()
        try:
            base = tomllib.loads(data.decode("utf-8"))
        except tomllib.TOMLDecodeError as e:
            hint = _toml_hint(data.decode("utf-8", "replace"), e)
            if hint is None:
                raise
            raise FieldTomlError(e, hint) from e
        _fileformat.upgrade(base, "field", where=p.name)
        for key in _ENTITY_LISTS:                  # one table where a list goes: the join below would drop it without a word
            if isinstance(base.get(key), dict):
                raise ValueError(f"{p.name}: [{key}] is written with one bracket. Write [[{key}]]: a field can have "
                                 f"several of them.")
        scene = _find_scene(p, base)
        raw = _merge_scene(base, scene) if scene is not None else base
        if _load_instrument is not None:
            raw = _load_instrument(raw)
        project = cls(raw, p.parent, toml_path=p, place=home)
        names = dict(flag_names or {})
        if home is _FROM_THE_FILES:
            from . import journey as _journey
            project.member = _journey.member_of(p)
            if project.member is not None:
                project.take_flags(project.member.plan, project.member.flags)
                project.was = project.member.was
                names = {**project.member.flag_names, **names}
            elif hub_names := _journey.hub_flag_names(p):
                project.ask_settable = lambda: _journey.hub_settable(p)
                names = {**hub_names, **names}
        # [journey_menu] and `journey` rows -> [[choice]] (hometoml): before the names below, since such a menu may
        # be gated by one like any other
        _hometoml.desugar(raw, lambda: project.home)
        # Resolve named flag references (a [[flag]] table + optional campaign-level `flag_names`) to
        # integer indices BEFORE any int() reads them. A project with no named flags is left unchanged
        # (numeric flags pass through), so single-field builds stay byte-identical.
        try:
            _flags.resolve_project_flags(raw, names)
        except ValueError as e:
            if project.member is not None and project.member.unread:
                raise ValueError(f"{e} {project.member.unread}") from e
            raise
        _desugar_ferries(raw)
        # [siege] -> [behavior]/[[npc]]/[[choice]] (content.siege) -- after ferries so a
        # siege field may still carry one, before anything reads the behavior table.
        _siege.desugar(raw)
        # [household] -> [behavior]/[[npc]]/[[prop]]/[[marker]]/[[choice]] (content.household): the sims
        # life sim; owns the behavior table exactly as [siege] does.
        _household.desugar(raw)
        return project

    # convenience accessors
    @property
    def field(self) -> dict:
        return self.raw.get("field", {})

    @property
    def id(self) -> int:
        return int(self.field["id"])

    @property
    def name(self) -> str:
        return self.field["name"]

    @property
    def area(self) -> int:
        return int(self.field["area"])

    @property
    def text_block(self) -> int:
        """The field's mesID -- the ``field/<text_block>.mes`` key. Defaults to :func:`default_text_block`
        (the field's OWN id), NOT the old shared literal 1073. An explicit ``text_block`` wins, which is what keeps a
        fork on its donor's real block. The build of a whole journey gives its rooms others
        (:func:`ff9mapkit.campaign._own_text_blocks`)."""
        if self.block is not None:
            return self.block
        tb = self.field.get("text_block")
        return int(tb) if tb is not None else default_text_block(self.id)

    @property
    def register_text_block(self) -> bool:
        """True when this field's ``text_block`` is a CUSTOM mesID the build must register in MesDB (via a
        DictionaryPatch ``MessageFile`` line) so DataPatchers' FieldScene gate (``!MesDB.ContainsKey(mesID)``)
        passes. An UNREGISTERED custom id makes DataPatchers skip the whole FieldScene ("invalid message file
        ID N") -> the field never registers -> black screen, which is what sank the 2026-06-09 attempt at
        per-field ids (docs/CAMPAIGN_IMPORT.md).

        Auto-true whenever the block is NOT a real shipping mesID, so the value and its registration can never
        drift apart -- that decoupling is the failure mode, not a convenience. An explicit
        ``register_text_block`` still wins, for the block that the file names. A fork on its donor's real block
        correctly resolves False (already in MesDB)."""
        explicit = self.field.get("register_text_block") if self.block is None else None
        if explicit is not None:
            return bool(explicit)
        return not is_real_text_block(self.text_block)

    @property
    def sole_text_block(self) -> bool:
        """True when no other room's file can have lines on this field's registered block: it is the field's own id, and
        not a block that the file names (rooms may share one of those)."""
        named = self.field.get("text_block")
        return self.register_text_block and self.text_block == self.id and (named is None or int(named) == self.id)

    @property
    def fbg(self) -> str:
        return fbg_name(self.area, self.name)

    def path(self, rel: str) -> Path:
        # Confine every field.toml-supplied asset ref to its trusted roots: an absolute `rel` wins the
        # `/` join outright and `..` can climb out -- either way an untrusted/shared field.toml could otherwise
        # make the build read an arbitrary file (portrait/image/obj/bin/...) off the builder's disk and bake
        # its bytes into the mod. resolve() BOTH sides (base_dir may be relative or hold `..`) then require
        # containment; a path is relative-to itself so an empty/"." rel (== base_dir) still passes.
        # Second trusted root: the extract cache's fields/ subtree -- the documented central-copy pattern
        # (`extract-field` / gen-hub --extract-camera put ONE camera.bgx there and any number of tomls
        # reference it). Only the ref's RESOLVED target is checked against it; where that root LIVES comes
        # from provision (env/install), so a toml can point INTO the builder's own extract cache but nowhere
        # else. fields/ only -- the cache's deploy backups/thumbs stay off-limits.
        base = self.base_dir.resolve()
        p = (base / rel).resolve()
        if not p.is_relative_to(base):
            from . import provision
            cache_fields = (provision.cache_dir() / "fields").resolve()
            if not p.is_relative_to(cache_fields):
                raise PathTraversalError(
                    f"asset path {rel!r} escapes the field directory {base} -- field.toml asset paths must "
                    f"stay under the toml's own directory (no absolute paths, no '..' climbing out) or under "
                    f"the workspace extract cache {cache_fields}")
        return p

    def carry_text_plan(self):
        """The faithful text-carry plan (a ``list[content.textcarry.CarriedEntry]``) from this project's
        ``[carry_text] bin`` sidecar, or ``[]`` when there is none. The donor's referenced dialogue text +
        the donor->carried txid map; the build remaps the grafted windows to it + ships it per-language
        (import-only, opt-in -- a plain authored field has no ``[carry_text]`` and this returns ``[]``)."""
        ct = self.raw.get("carry_text")
        if not ct or not ct.get("bin"):
            return []
        from .content import textcarry as _textcarry
        return _textcarry.load_sidecar(self.path(ct["bin"]))

    def logic_edits(self):
        """The ``[[logic_edit]]`` list (Phase-2 in-place value edits on a verbatim fork's .eb/.mes), or ``[]``
        when none -- a plain/synthesized field has no edits and the build stays byte-identical."""
        return self.raw.get("logic_edit", []) or []

    def logic_adds(self):
        """The ``[[logic_add]]`` list (Phase-4a length-changing guarded-prepend additions on a verbatim fork's
        .eb), or ``[]`` when none -- a plain/synthesized field has none and the build stays byte-identical."""
        return self.raw.get("logic_add", []) or []

    def chocobo(self):
        """The ``[chocobo]`` block (the Chocobo Hot & Cold dig prize-pool / timer lane on a verbatim forest
        fork -- content/chocobo.py), or ``{}`` when absent. Resolved at build into [[logic_edit]]
        expr_literal swaps against the composed stream; no block -> byte-identical."""
        return self.raw.get("chocobo") or {}

    def sps_edits(self):
        """The ``[[sps_edit]]`` list (Tier-1 re-skin of a carried ``.sps`` effect -- recolour/tint/scale/
        reposition), or ``[]`` when none. Only applies on the native-scene branch (it edits the donor's
        staged ``sps/`` bins); a plain/synthesized field has none and the build stays byte-identical."""
        return self.raw.get("sps_edit", []) or []

    def sps_blocks(self):
        """The ``[[sps]]`` list (Tier-2 from-scratch effects -- a new ``<id>.sps.bytes`` over a reused/borrowed
        ``spt.tcb``, triggered by an injected ``RunSPSCode``), or ``[]`` when none -- byte-identical absent."""
        return self.raw.get("sps", []) or []


# --------------------------------------------------------------------------- validation

def _entry_player_call_tags(entry_bytes, donor_player_entry, carry_tags=None) -> set:
    """The player function tags a verbatim object entry ``RunScript``s in its CARRIED funcs -- decode and
    collect ``RunScript(uid, tag)`` where uid resolves to the player (250 or the donor player entry index).
    ``carry_tags`` (the init_only subset; ``None`` = whole entry) gates which funcs are scanned: a DROPPED
    interactive func can't dangle. Used by the dangling-tag lint (a carried player call to an un-grafted
    tag would softlock)."""
    from .binutils import u16
    from .eb.disasm import iter_code
    out: set = set()
    b = entry_bytes
    if len(b) < 2:
        return out
    keep = None if carry_tags is None else {int(t) for t in carry_tags}
    fc = b[1]
    funcs = [(u16(b, 2 + i * 4), u16(b, 2 + i * 4 + 2)) for i in range(fc)]   # (tag, fpos)
    for i, (tag, fpos) in enumerate(funcs):
        if keep is not None and tag not in keep:
            continue                                      # this func is DROPPED (init_only) -> not carried
        start = 2 + fpos                                  # fpos is relative to entryStart+2 (= offset 2)
        end = (2 + funcs[i + 1][1]) if i + 1 < fc else len(b)
        for ins in iter_code(b, start, end):
            if ins.op in (0x10, 0x12, 0x14):              # RunScript[Async|Sync](level, uid, tag)
                uid, t = ins.imm(1), ins.imm(2)
                if t is not None and (uid == 250 or (donor_player_entry is not None and uid == donor_player_entry)):
                    out.add(int(t))
    return out


def _entry_window_txids(entry_bytes, carry_tags=None) -> set:
    """The literal WindowSync txids a carried object entry SHOWS in its CARRIED funcs -- decode and collect
    each window op's txid immediate (``0x1F``/``0x20`` -> ``imm(2)``; ``0x95``/``0x96`` -> ``imm(3)``); an
    EXPRESSION operand (``imm`` None) is skipped. ``carry_tags`` (the init_only kept subset; ``None`` = whole
    entry) gates which funcs are scanned -- a DROPPED func's window never runs. Used by the text-carry lint:
    a carried talkable object whose donor lines aren't carried shows WRONG/missing dialogue in the fork."""
    from .binutils import u16
    from .eb.disasm import iter_code
    out: set = set()
    b = entry_bytes
    if len(b) < 2:
        return out
    keep = None if carry_tags is None else {int(t) for t in carry_tags}
    fc = b[1]
    funcs = [(u16(b, 2 + i * 4), u16(b, 2 + i * 4 + 2)) for i in range(fc)]   # (tag, fpos)
    for i, (tag, fpos) in enumerate(funcs):
        if keep is not None and tag not in keep:
            continue                                      # a dropped func's window never runs -> ignore
        start = 2 + fpos
        end = (2 + funcs[i + 1][1]) if i + 1 < fc else len(b)
        for ins in iter_code(b, start, end):
            txid = ins.imm(2) if ins.op in (0x1F, 0x20) else (ins.imm(3) if ins.op in (0x95, 0x96) else None)
            if txid is not None:
                out.add(int(txid))
    return out


def _seq_helper_problem(bin_bytes) -> str | None:
    """Reason a STARTSEQ-helper sidecar (docs/OBJECT_CARRY.md S2 v1.5) is UNSAFE to graft, or None. Mirrors
    ``eventscan._seq_helper_safe`` on a standalone entry sidecar: a type-1 Seq/region entry with a benign body
    (no warp/battle/camera/menu/window op) and no nested ``STARTSEQ`` (the closure is depth-1). Guards a
    hand-edited project; the kit's own emit always passes."""
    from . import eventscan
    from .binutils import u16
    from .eb.disasm import iter_code
    b = bytes(bin_bytes)
    if len(b) < 2:
        return "empty / too short"
    if b[0] != 1:
        return f"not a type-1 Seq/region entry (type byte {b[0]})"
    fc = b[1]
    funcs = [(u16(b, 2 + i * 4), u16(b, 2 + i * 4 + 2)) for i in range(fc)]
    for i, (_tag, fpos) in enumerate(funcs):
        start = 2 + fpos
        end = (2 + funcs[i + 1][1]) if i + 1 < fc else len(b)
        for ins in iter_code(b, start, end):
            if ins.op == eventscan.RUN_SHARED_SCRIPT:
                return "contains a nested STARTSEQ (the closure carries depth-1 helpers only)"
            if ins.op in eventscan.UNSAFE_SEQ_OPS:
                return f"contains the cutscene op {ins.name} (warp/battle/camera/menu/window) -- would fire in a static fork"
    return None


def _story_names(project: FieldProject) -> dict:
    """``{name: index}`` from the project's ``[[flag]]`` table, for resolving named flags in story-state
    writes. Defensive: a malformed ``[[flag]]`` table is reported by its own validation, so degrade to
    ``{}`` here rather than crash validate()/lint (an unresolved name then surfaces as its own problem)."""
    try:
        return _flags.collect_flag_defs(project.raw)
    except Exception:
        return {}


def _validate_story_writes(d: dict, label: str, names: dict, problems: list, *,
                           scenario_key: str = "scenario", flags_key: str = "flags",
                           words_key: str | None = None, bytes_key: str | None = None,
                           markers_key: str | None = None) -> None:
    """Validate a story-state write block -- the ``[startup]`` presets OR a ``[[gateway]]``'s on-exit
    advance (``set_scenario``/``set_flags``). ``<scenario_key>`` is 0..SCENARIO_MAX or an area name;
    ``<flags_key>`` is a list of ``{flag = <index|name>, value = 0|1}``. ``<words_key>`` (only ``[startup]``
    passes it) is a list of ``{byte = <0..2046>, value = <0..65535>}`` -- a save-backed UInt16 word write
    (e.g. the ATE-availability mask at byte 236) that spans two bytes. ``<bytes_key>`` (also ``[startup]``)
    is a list of ``{byte = <0..2047>, value = <0..255>}`` -- a save-backed SINGLE-byte write (no neighbour
    clobber). Appends human-readable problems."""
    sc = d.get(scenario_key)
    if isinstance(sc, str):
        try:
            _flags.resolve_scenario(sc)
        except ValueError as e:
            problems.append(f"{label} {scenario_key}: {e}")
    elif sc is not None and (isinstance(sc, bool) or not isinstance(sc, int)
                             or not (0 <= sc <= _startup.SCENARIO_MAX)):
        problems.append(f"{label} {scenario_key} must be 0..{_startup.SCENARIO_MAX} or an area name "
                        f"(got {sc!r})")
    fl = d.get(flags_key, [])
    if not isinstance(fl, list):
        problems.append(f"{label} {flags_key} must be a list of {{flag = <index|name>, value = 0|1}}")
        return
    for i, p in enumerate(fl):
        if not isinstance(p, dict) or "flag" not in p:
            problems.append(f"{label} {flags_key} #{i} needs a `flag` (a gEventGlobal index or a "
                            f"[[flag]] name)")
            continue
        try:
            _flags.resolve(p["flag"], names)
        except ValueError as e:
            problems.append(f"{label} {flags_key} #{i}: {e}")
        if p.get("value", 1) not in (0, 1):
            problems.append(f"{label} {flags_key} #{i} value must be 0 or 1 (got {p.get('value')!r})")
    if words_key is not None:
        wd = d.get(words_key, [])
        if not isinstance(wd, list):
            problems.append(f"{label} {words_key} must be a list of {{byte = <0..{_startup.WORD_BYTE_MAX}>, "
                            f"value = <0..{_startup.WORD_VALUE_MAX}>}}")
        else:
            for i, w in enumerate(wd):
                if not isinstance(w, dict) or "byte" not in w or "value" not in w:
                    problems.append(f"{label} {words_key} #{i} needs `byte` (a gEventGlobal byte offset) and "
                                    f"`value` (a 16-bit word, 0..{_startup.WORD_VALUE_MAX})")
                    continue
                b, v = w["byte"], w["value"]
                if isinstance(b, bool) or not isinstance(b, int) or not (0 <= b <= _startup.WORD_BYTE_MAX):
                    problems.append(f"{label} {words_key} #{i} byte must be 0..{_startup.WORD_BYTE_MAX} (got {b!r})")
                elif b == 0:
                    problems.append(f"{label} {words_key} #{i}: byte 0 is the ScenarioCounter -- use "
                                    f"`scenario = N` instead")
                if isinstance(v, bool) or not isinstance(v, int) or not (0 <= v <= _startup.WORD_VALUE_MAX):
                    problems.append(f"{label} {words_key} #{i} value must be 0..{_startup.WORD_VALUE_MAX} "
                                    f"(got {v!r})")
    if bytes_key is not None:
        bw = d.get(bytes_key, [])
        if not isinstance(bw, list):
            problems.append(f"{label} {bytes_key} must be a list of {{byte = <0..{_startup.BYTE_BYTE_MAX}>, "
                            f"value = <0..{_startup.BYTE_VALUE_MAX}>}}")
        else:
            for i, b in enumerate(bw):
                if not isinstance(b, dict) or "byte" not in b or "value" not in b:
                    problems.append(f"{label} {bytes_key} #{i} needs `byte` (a gEventGlobal byte offset) and "
                                    f"`value` (a single byte, 0..{_startup.BYTE_VALUE_MAX})")
                    continue
                idx, val = b["byte"], b["value"]
                if isinstance(idx, bool) or not isinstance(idx, int) or not (0 <= idx <= _startup.BYTE_BYTE_MAX):
                    problems.append(f"{label} {bytes_key} #{i} byte must be 0..{_startup.BYTE_BYTE_MAX} (got {idx!r})")
                elif idx == 0:
                    problems.append(f"{label} {bytes_key} #{i}: byte 0 is the ScenarioCounter -- use "
                                    f"`scenario = N` instead")
                if isinstance(val, bool) or not isinstance(val, int) or not (0 <= val <= _startup.BYTE_VALUE_MAX):
                    problems.append(f"{label} {bytes_key} #{i} value must be 0..{_startup.BYTE_VALUE_MAX} "
                                    f"(a single byte; use `words` for a 16-bit value) (got {val!r})")
    if markers_key is not None:
        mk = d.get(markers_key)
        if mk is not None:
            if not isinstance(mk, (list, str, int)) or isinstance(mk, bool):
                problems.append(f"{label} {markers_key} must be a list of location names / locIds (0-63) "
                                f"or the string 'all'")
            else:
                from .world import navimap as _navimap
                try:
                    _navimap.resolve_markers(mk)
                except ValueError as e:
                    problems.append(f"{label} {markers_key}: {e}")


def _validate_gate_exclusive(d: dict, label: str, problems: list) -> None:
    """Reject ``requires_flag`` and ``requires_flag_clear`` set together -- ``_gate_of`` checks
    ``requires_flag`` first and returns as soon as it matches, so the ``requires_flag_clear`` condition
    would be silently dropped rather than composed."""
    if "requires_flag" in d and "requires_flag_clear" in d:
        problems.append(f"{label} can't have BOTH requires_flag and requires_flag_clear -- "
                        f"pick one (shown when SET vs when CLEAR).")


def _validate_party(pty, problems: list, extra=None) -> None:
    """Validate the ``[party]`` block -- ``add`` / ``remove`` lists of existing-character names (or 0..11
    CharacterOldIndex, or a custom 12..63 / ``[[playable]]`` name via ``extra``). Each name must resolve;
    unknown keys are flagged."""
    if not isinstance(pty, dict):
        problems.append("[party] must be a table (add = [names], remove = [names])")
        return
    for key in ("add", "remove"):
        members = pty.get(key, [])
        if not isinstance(members, list):
            problems.append(f"[party] {key} must be a list of character names (e.g. [\"steiner\", \"vivi\"])")
            continue
        for m in members:
            try:
                _party.resolve_member(m, extra)
            except ValueError as e:
                problems.append(f"[party] {key}: {e}")
    for key in pty:
        if key not in ("add", "remove"):
            problems.append(f"[party] unknown key {key!r} (use add / remove)")
    if not pty.get("add") and not pty.get("remove"):
        problems.append("[party] has no add or remove -- give at least one (add = [\"steiner\"])")


def _equip_misfit(who, slot: str, item, item_id: int) -> list:
    """Why ``item`` cannot go in ``who``'s ``slot``, as the install's item tables say: it is another kind of
    piece, or the character cannot wear it. The engine checks neither, so a wrong one would be worn silently.
    Best effort: with no install to read, or a character that is not one of the stock twelve, it says nothing."""
    st = _itemstats.for_id(item_id)
    if st is None:
        return []
    out = []
    if st.types and slot not in st.types:
        out.append(f"{item!r} is not a {slot} piece (it is: {', '.join(st.types)})")
    wearers = [str(w).lower() for w in (st.equip or [])]
    stock = {"zidane", "vivi", "garnet", "steiner", "freya", "quina", "eiko", "amarant",
             "cinna", "marcus", "blank", "beatrix"}
    if str(who).lower() in stock and wearers and str(who).lower() not in wearers:
        out.append(f"{who} cannot wear {item!r} (it fits: {', '.join(st.equip)})")
    return out


ON_ENTRY_ACTIONS = ("message", "set_scenario", "set_flags", "items", "gil", "levels", "learn", "equip", "remove_items")


def _on_entry_items(rows) -> list:
    """``[(item, count), ...]`` of an ``[[on_entry]]``'s ``items`` / ``remove_items``: a bare item is one of it."""
    return [(r[0], int(r[1]) if len(r) > 1 else 1) if isinstance(r, (list, tuple)) else (r, 1) for r in rows or []]


def _ability_preset(char_id: int) -> "int | None":
    """Which ability list a character learns from (the engine's CharacterPresetId): the eight main characters have
    the list of their own number. The others have two each, or one of their own making: None, not looked up."""
    return char_id if 0 <= char_id <= 7 else None


def _validate_on_entry_learn(h: dict, label: str, problems: list, extra) -> None:
    """``learn = { character = ["Ability", ...] }``. The abilities' names are in the install's own lists: with no
    install to read, only an ``AA:``/``SA:`` token can be checked."""
    learn = h["learn"]
    if not isinstance(learn, dict) or not learn:
        problems.append(f'{label} learn must be a table of character = ["Ability", ...] '
                        f'(learn = {{ freya = ["Lancer"] }})')
        return
    for who, abilities in learn.items():
        try:
            preset = _ability_preset(_party.resolve_member(who, extra))
        except ValueError as e:
            problems.append(f"{label} learn: {e}")
            continue
        if not isinstance(abilities, list) or not abilities:
            problems.append(f'{label} learn: {who} must be a list of abilities, e.g. ["Lancer"] -- got {abilities!r}')
            continue
        for ability in abilities:
            if not (_abilities.is_token(ability) or _abilities.available()):
                continue
            try:
                ability_id = _abilities.resolve(preset, ability)
            except ValueError as e:
                problems.append(f"{label} learn: {who}: {e}")
                continue
            if ability_id > _onentry.ABILITY_MAX:
                problems.append(f"{label} learn: {who}: {ability!r} is not one of the game's own abilities, and the "
                                f"command that teaches one can name only those -- put it on the character's list "
                                f"with [[learn]]")


def _lint_on_entry_learn(raw: dict) -> list:
    """An ability that an ``[[on_entry]]`` teaches somebody who does not have it on their list: the engine skips it
    without a word. A note and no error, for a ``[[learn]]`` in another room of the mod may put it there."""
    out: list = []
    if raw.get("learn"):                                 # this room changes the lists itself: nothing to go by
        return out
    for k, h in enumerate(raw.get("on_entry", []) or []):
        learn = h.get("learn") if isinstance(h, dict) else None
        for who, abilities in (learn.items() if isinstance(learn, dict) else ()):
            try:
                own = {a.abil_id for a in _abilities.pool_for_preset(_ability_preset(_party.resolve_member(who)))}
                missing = [a for a in abilities if own and _abilities.resolve(None, a) not in own]
            except (ValueError, TypeError):              # said by validate(), or a [[playable]] with a list of its own
                continue
            for ability in missing:
                out.append(f"[[on_entry]] #{k} learn: {ability!r} is not on {who}'s own list, and the game skips such "
                           f"an ability without a word (`ff9mapkit items --abilities` shows the lists; a [[learn]] in "
                           f"another room can put it there)")
    return out


def _validate_on_entry_bag(h: dict, label: str, problems: list) -> None:
    """``items`` and ``remove_items`` (``[["Potion", 5], ...]``), ``gil``, and ``top_up`` over the two that give."""
    ids: dict = {}
    for key in ("items", "remove_items"):
        if key not in h:
            continue
        rows = h[key]
        if not isinstance(rows, list) or not rows:
            problems.append(f'{label} {key} must be a non-empty list [["Potion", 5], ...]')
            continue
        for row in rows:
            try:
                (item, count), = _on_entry_items([row])
                ids.setdefault(key, {})[_items.resolve(item)] = item
            except (ValueError, IndexError, TypeError) as e:
                problems.append(f"{label} {key}: {e}")
                continue
            if (key == "remove_items" or h.get("top_up")) and not 1 <= count <= _CHEST_ITEM_CAP:
                problems.append(f"{label} {key}: {item!r} {count} -- a count is 1 to {_CHEST_ITEM_CAP}, all that the "
                                f"bag holds of an item")
    for item in sorted(set(ids.get("items", {})) & set(ids.get("remove_items", {}))):
        problems.append(f"{label} gives {ids['items'][item]!r} in items and takes it out again in remove_items")
    gil = h.get("gil")
    if "gil" in h and (isinstance(gil, bool) or not isinstance(gil, int)):
        problems.append(f"{label} gil must be an integer (positive adds, negative subtracts)")
        gil = None
    if "top_up" not in h:
        return
    if not isinstance(h["top_up"], bool):
        problems.append(f"{label} top_up must be true or false")
    elif h["top_up"] and "items" not in h and "gil" not in h:
        problems.append(f"{label} top_up has nothing to fill up -- it goes with items and gil")
    elif h["top_up"] and gil is not None and not 1 <= gil <= _onentry.GIL_MAX:
        problems.append(f"{label} gil = {gil} with top_up -- that is the amount the party has afterwards, "
                        f"1 to {_onentry.GIL_MAX}")


def _validate_on_entry(hooks, names: dict, problems: list, extra=None) -> None:
    """Validate the ``[[on_entry]]`` list -- field-load beats (a ``message`` and/or ``set_scenario`` /
    ``set_flags`` story writes) optionally gated by ``requires_scenario`` (a ScenarioCounter ``== N``)
    and/or ``requires_flag``. Each hook needs at least one action; the write block reuses
    :func:`_validate_story_writes`; the gates resolve like any flag/scenario reference."""
    if not isinstance(hooks, list):
        problems.append("[[on_entry]] must be a list of hooks (each: message / set_scenario / set_flags "
                        "+ optional requires_flag / requires_scenario)")
        return
    for i, h in enumerate(hooks):
        label = f"[[on_entry]] #{i}"
        if not isinstance(h, dict):
            problems.append(f"{label} must be a table")
            continue
        if not any(k in h for k in ON_ENTRY_ACTIONS):
            problems.append(f"{label} does nothing -- give it a {', '.join(ON_ENTRY_ACTIONS[:-1])} "
                            f"and/or {ON_ENTRY_ACTIONS[-1]}")
        if "learn" in h:
            _validate_on_entry_learn(h, label, problems, extra)
        # per-entry starting gear: put a piece on a character, once. Once for the same reason as the level: a
        # second run would undo whatever the player has changed since.
        if "equip" in h:
            eq = h["equip"]
            slot_names = ", ".join(_onentry.EQUIP_SLOTS)
            if not isinstance(eq, dict) or not eq:
                problems.append(f'{label} equip must be a table of character = {{ slot = "Item" }} '
                                f'(equip = {{ freya = {{ weapon = "Mythril Spear" }} }})')
            else:
                for who, slots in eq.items():
                    try:
                        _party.resolve_member(who, extra)
                    except ValueError as e:
                        problems.append(f"{label} equip: {e}")
                    if not isinstance(slots, dict) or not slots:
                        problems.append(f"{label} equip: {who} must be a table of slot = \"Item\" "
                                        f"(the slots: {slot_names})")
                        continue
                    for slot, item in slots.items():
                        if slot not in _onentry.EQUIP_SLOTS:
                            problems.append(f"{label} equip: {who} has no slot {slot!r} (the slots: {slot_names})")
                            continue
                        try:
                            item_id = _items.resolve(item)
                        except (ValueError, IndexError, TypeError) as e:
                            problems.append(f"{label} equip: {e}")
                            continue
                        problems.extend(f"{label} equip: {p}" for p in _equip_misfit(who, slot, item, item_id))
            if h.get("once", True) is False:
                problems.append(f"{label} equip with once = false would put the gear back on EVERY entry, undoing "
                                f"whatever the player has changed -- leave `once` at its default (true)")
        # per-entry starting levels: set a character straight to a level, once. It MUST be once: a second
        # run would put a character who has levelled up since back to the start.
        if "levels" in h:
            lv = h["levels"]
            if not isinstance(lv, dict) or not lv:
                problems.append(f'{label} levels must be a table of character = level (levels = {{ freya = 22 }})')
            else:
                for who, level in lv.items():
                    try:
                        _party.resolve_member(who, extra)
                    except ValueError as e:
                        problems.append(f"{label} levels: {e}")
                    if isinstance(level, bool) or not isinstance(level, int) or not (
                            _onentry.LEVEL_MIN <= level <= _onentry.LEVEL_MAX):
                        problems.append(f"{label} levels: {who} = {level!r} -- a level is a whole number "
                                        f"{_onentry.LEVEL_MIN}..{_onentry.LEVEL_MAX}")
            if h.get("once", True) is False:
                problems.append(f"{label} levels with once = false would reset the character's level on EVERY "
                                f"entry, undoing every level gained -- leave `once` at its default (true)")
        if "message" in h and not isinstance(h["message"], str):
            problems.append(f"{label} message must be a string")
        # per-entry starting items/gil (scripted give, once-gated -- the per-journey bag, NOT the global CSV)
        _validate_on_entry_bag(h, label, problems)
        _validate_story_writes(h, label, names, problems,
                               scenario_key="set_scenario", flags_key="set_flags")
        rs = h.get("requires_scenario")
        if isinstance(rs, str):
            try:
                _flags.resolve_scenario(rs)
            except ValueError as e:
                problems.append(f"{label} requires_scenario: {e}")
        elif rs is not None and (isinstance(rs, bool) or not isinstance(rs, int)
                                 or not (0 <= rs <= _startup.SCENARIO_MAX)):
            problems.append(f"{label} requires_scenario must be 0..{_startup.SCENARIO_MAX} or an area name "
                            f"(got {rs!r})")
        rf = h.get("requires_flag")
        if rf is not None:
            try:
                _flags.resolve(rf, names)
            except ValueError as e:
                problems.append(f"{label} requires_flag: {e}")


def _validate_beds(project) -> list[str]:
    """The ``[[bed]]`` rows (content.bed): exactly one opener (a press ``zone`` or an ``[[npc]]`` whose talk
    offers it), the wording strings, a whole-number price the gil test can hold, at most one story gate.
    Every key outside :data:`content.bed.KEYS` is refused -- a mistyped key would otherwise build a bed that
    does something other than what the author wrote, with no word about it."""
    problems: list = []
    beds = project.raw.get("bed")
    if beds is None:
        return problems
    if not isinstance(beds, list):
        return ["[[bed]] must be an array of tables ([[bed]], not [bed])"]
    npcs = {n.get("name"): n for n in project.raw.get("npc", []) or [] if isinstance(n, dict) and n.get("name")}
    choice_npcs = {ch.get("npc") for ch in project.raw.get("choice", []) or [] if isinstance(ch, dict)}
    offered_by: dict = {}
    for k, bd in enumerate(beds):
        if not isinstance(bd, dict):
            problems.append(f"[[bed]] #{k} must be a table")
            continue
        label = f"[[bed]] {bd.get('name')!r}" if isinstance(bd.get("name"), str) else f"[[bed]] #{k}"
        for key in sorted(set(bd) - set(_bed.KEYS)):
            problems.append(f"{label} unknown key {key!r} -- expected one of {', '.join(sorted(_bed.KEYS))}")
        for key in _bed.TEXT_KEYS:
            if key in bd and not isinstance(bd[key], str):
                problems.append(f"{label} {key} must be a string, got {bd[key]!r}")
        has_zone, npc = "zone" in bd, bd.get("npc")
        if has_zone and npc is not None:
            problems.append(f"{label} has both zone and npc -- a bed is offered by one or the other: a press "
                            f"zone, or the talk of an [[npc]]")
        elif not has_zone and npc is None:
            problems.append(f"{label} needs a zone (where the player presses to rest) or an npc (whose talk "
                            f"offers the rest)")
        if has_zone:
            z = bd["zone"]
            if (not isinstance(z, (list, tuple)) or len(z) not in (4, 5)
                    or not all(isinstance(p, (list, tuple)) and len(p) == 2
                               and all(isinstance(v, int) and not isinstance(v, bool) for v in p) for p in z)):
                problems.append(f"{label} zone must be 4 or 5 [x, z] points (the press area), got "
                                f"{_zone_desc(z)}")
        if npc is not None:
            if not isinstance(npc, str) or npc not in npcs:
                problems.append(f"{label} npc = {npc!r} names no [[npc]] in this field")
            else:
                if npc in offered_by:
                    problems.append(f"{label} and [[bed]] #{offered_by[npc]} are both offered by {npc!r} -- an "
                                    f"NPC's talk can offer one bed")
                offered_by.setdefault(npc, k)
                if npc in choice_npcs or npcs[npc].get("opens_shop") is not None:
                    problems.append(f"{label}: [[npc]] {npc!r} also has a [[choice]] or opens_shop -- its talk "
                                    f"can do one thing; the bed would replace it (move the bed to a zone or "
                                    f"to another NPC)")
            if "bubble" in bd:
                problems.append(f"{label} bubble applies to a zone bed (the \"!\" over the press area); an "
                                f"NPC's talk shows its own prompt -- remove bubble")
        if "bubble" in bd and not isinstance(bd["bubble"], bool):
            problems.append(f"{label} bubble must be true or false, got {bd['bubble']!r}")
        price = bd.get("price", 0)
        if not isinstance(price, int) or isinstance(price, bool) or not 0 <= price <= _bed.MAX_PRICE:
            problems.append(f"{label} price must be a whole number of gil, 0..{_bed.MAX_PRICE} (0 = free; the "
                            f"gil test holds a 16-bit number), got {price!r}")
            price = 0
        if not price and "no_gil" in bd:
            problems.append(f"{label} no_gil is the line for a party that cannot pay, but the bed is free -- "
                            f"set a price or remove no_gil")
        if not price and "{price}" in str(bd.get("prompt", "")):
            problems.append(f"{label} prompt names {{price}} but the bed is free -- it would read 0")
        _validate_gate_exclusive(bd, label, problems)
        for key in ("requires_flag", "requires_flag_clear"):
            if key in bd and (not isinstance(bd[key], int) or isinstance(bd[key], bool)):
                problems.append(f"{label} {key} must be a story flag (an index, or a [[flag]] name), got "
                                f"{bd[key]!r}")
    return problems


def _zone_desc(z) -> str:
    """A safe description of a zone's size for a lint message: the point count for a list/tuple, else the
    Python type name -- so a scalar/string zone never throws a TypeError from ``len()`` inside the message
    (the lint must surface a clean problem, never traceback on bad input)."""
    return str(len(z)) if isinstance(z, (list, tuple)) else f"a {type(z).__name__}"


def _logic_guard_params(project: FieldProject) -> dict:
    """The once-guard allocator inputs shared by the build + Check (so they allocate IDENTICALLY), as keywords of
    :func:`ff9mapkit.logic_add.apply_logic_adds` (:func:`_guard_params`)."""
    return _guard_params(project.raw, _FlagAlloc.for_project(project))


def _guard_params(raw: dict, alloc: "_FlagAlloc") -> dict:
    """:func:`_logic_guard_params` of a field's tables: the member's flag blocks (campaign), and what a guard must keep
    clear of: the field's authored safe-band flags, and in a campaign the automatic once-flags of its events and scenes,
    which come out of the same blocks. (A second guard used to get the first event's flag, so that a gift taken counted as
    that event done.) A single field has no base -> the allocator uses the whole safe band, where no lane of those is."""
    try:
        reserved = _flags.collect_safe_flag_indices(raw)
        if alloc.base is not None:
            reserved |= {r.slot for r in _once_rows(raw, alloc) if r.slot is not None}
    except Exception:                                   # noqa: BLE001 -- flag collection must never break the build
        reserved = set()
    return {"guard_base": alloc.base, "guard_window": None if alloc.base is None else alloc.width,
            "guard_more": alloc.starts[1:], "reserved_flags": reserved}


def _chocobo_edits(project: "FieldProject", base: bytes) -> list:
    """Resolve the project's ``[chocobo]`` block into [[logic_edit]] expr_literal dicts against *base* (the
    composed verbatim stream -- the same bytes the logic_edit pass applies to). ``[]`` when the project has
    no block. Raises :class:`content.chocobo.ChocoboError` on unsafe authoring."""
    cfg = project.chocobo()
    if not cfg:
        return []
    from .content import chocobo as _choco
    return _choco.resolve_edits(base, cfg)


def _validate_chocobo(project: FieldProject, problems: list) -> None:
    """OFFLINE dry-run of ``[chocobo]`` (the Hot & Cold dig prize/timer lane) so a bad block -- or one on a
    non-verbatim / non-forest field -- surfaces in `lint`/the Workspace Check, not only at full build.
    Mirrors :func:`_validate_logic_edits` (compose -> resolve -> apply -> lint)."""
    cfg = project.chocobo()
    if not cfg:
        return
    if "verbatim_eb" not in project.raw:
        problems.append("[chocobo] only applies to a VERBATIM fork ([verbatim_eb]) of a Chocobo Hot & Cold "
                        "forest (2950/2951/2952); this field is synthesized from field.toml -- it would be "
                        "ignored.")
        return
    from . import eblint as _eblint
    from . import logic_edit as _le
    from .content.chocobo import ChocoboError as _ChocoErr
    try:
        base, _suffix = compose_verbatim_eb(project)
        if base is None:
            problems.append("[chocobo] needs a [verbatim_eb] block with a valid `bin` (the fork's .eb); "
                            "without it the block is ignored at build.")
            return
        out = _le.apply_logic_edits(base, _chocobo_edits(project, base))
        problems += [f"[chocobo] composed .eb: {e}" for e in _eblint.errors(_eblint.lint_eb(out))]
    except (_ChocoErr, _le.LogicEditError) as ex:
        problems.append(f"[chocobo] {ex}")
    except Exception as ex:                              # noqa: BLE001 -- never crash validate
        problems.append(f"[chocobo] could not be validated: {type(ex).__name__}: {ex}")


def _validate_logic_edits(project: FieldProject, problems: list) -> None:
    """OFFLINE dry-run of [[logic_edit]] (Phase-2 in-place edits) so a bad/drifted/overflowing edit -- or an edit
    on a non-verbatim field -- surfaces in `lint`/the Workspace Check, not only at full build. Mirrors the
    build-time apply + eblint gate; reuses the applier's own validation (a LogicEditError -> a clean problem)."""
    edits = project.logic_edits()
    if not edits:
        return
    if "verbatim_eb" not in project.raw:
        problems.append("[[logic_edit]] only applies to a VERBATIM fork ([verbatim_eb]); this field is "
                        "synthesized from field.toml -- it would be ignored. Edit the source blocks directly.")
        return
    from .content import verbatim as _vb
    from . import eblint as _eblint
    from . import logic_edit as _le
    from .config import LANGS as _LANGS
    try:
        base, _suffix = compose_verbatim_eb(project)      # same byte stream the build edits (retarget + inserts)
        if base is None:                                  # [verbatim_eb] present but no `bin` (build silently skips)
            problems.append("[[logic_edit]] needs a [verbatim_eb] block with a valid `bin` (the fork's .eb); "
                            "without it the edits are ignored at build.")
            return
        out = _le.apply_logic_edits(base, edits)
        problems += [f"[[logic_edit]] composed .eb: {e}" for e in _eblint.errors(_eblint.lint_eb(out))]
        for lang in _LANGS:                              # the .mes text rewrites, per language (cheap; local sidecar)
            _le.apply_logic_text_edits(_vb.verbatim_mes(project, lang) or "", edits, lang)
    except _le.LogicEditError as ex:
        problems.append(f"[[logic_edit]] {ex}")
    except Exception as ex:                              # noqa: BLE001 -- never crash validate (e.g. a missing bin)
        problems.append(f"[[logic_edit]] could not be validated: {type(ex).__name__}: {ex}")


def _validate_sps_edits(project: FieldProject, problems: list) -> None:
    """OFFLINE dry-run of [[sps_edit]] (Tier-1 re-skin of a carried .sps) so a bad/drifted edit -- or an edit on
    a field that carries no .sps -- surfaces in `lint`/the Workspace Check, not only at full build. [[sps_edit]]
    only applies on the NATIVE-scene branch (it edits the donor's staged sps/ bins). Mirrors _validate_logic_edits."""
    edits = project.sps_edits()
    if not edits:
        return
    from .sps import edit as _se
    try:
        _se._edit_list(edits)                            # container shape ([[sps_edit]], not [sps_edit])
    except _se.SpsEditError as ex:
        problems.append(f"[[sps_edit]] {ex}")
        return
    for e in edits:                                      # every edit needs an integer `sps` selector
        if not isinstance(e.get("sps"), int) or isinstance(e.get("sps"), bool):
            problems.append(f"[[sps_edit]] every edit needs an integer `sps` selector (the effect <id>); "
                            f"got {e.get('sps')!r}")
            return
    if not project.field.get("bgs"):
        problems.append("[[sps_edit]] only applies to a NATIVE-scene fork ([field] bgs -- the path that carries "
                        "the donor's .sps effects); this field has none, so the edits would be ignored.")
        return
    sps_src = project.path("sps")
    if not sps_src.is_dir():
        problems.append("[[sps_edit]] present but no sps/ sidecar was carried (the donor has no SPS effects, or "
                        "it was forked without --native). Nothing to re-skin.")
        return
    staged = {p.name for p in sps_src.iterdir() if p.name.endswith(".sps.bytes")}
    for sid in sorted({e["sps"] for e in edits}):
        base = f"{sid}.sps.bytes"
        if base not in staged:
            problems.append(f"[[sps_edit]] sps={sid}: no {base} in the field's sps/ sidecar "
                            f"(staged: {sorted(staged)})")
            continue
        data = (sps_src / base).read_bytes()
        problems += [f"[[sps_edit]] sps={sid}: {p}" for p in _se.validate_sps_edits(data, edits, sps_id=sid)]


def _validate_sps_blocks(project: FieldProject, problems: list) -> None:
    """OFFLINE dry-run of [[sps]] (Tier-2 from-scratch effects): each block resolves to a valid .sps (copy_from /
    inline) + a valid placement, with a unique id disjoint from any carried sps/ effect. Donor reads are
    install-gated, so an unreadable copy_from/borrow degrades to a clean message. Mirrors _validate_sps_edits."""
    blocks = project.sps_blocks()
    if not blocks:
        return
    from .sps import author as _author
    try:
        _author._block_list(blocks)                         # container shape ([[sps]], not [sps])
    except _author.SpsAuthorError as ex:
        problems.append(f"[[sps]] {ex}")
        return
    ids = []
    for b in blocks:
        if not isinstance(b.get("id"), int) or isinstance(b.get("id"), bool):
            problems.append(f"[[sps]] every effect needs an integer `id`; got {b.get('id')!r}")
            return
        ids.append(b["id"])
    dups = {i for i in ids if ids.count(i) > 1}
    if dups:
        problems.append(f"[[sps]] duplicate effect id(s) {sorted(dups)} -- each [[sps]] needs a unique id")
    sps_src = project.path("sps")                           # an authored id must not shadow a carried donor effect
    carried = sorted(int(p.name[: -len(".sps.bytes")]) for p in sps_src.glob("*.sps.bytes")
                     if p.name[: -len(".sps.bytes")].isdigit()) if sps_src.is_dir() else []
    clash = sorted(set(ids) & set(carried))
    if clash:
        problems.append(f"[[sps]] id(s) {clash} collide with a carried donor effect of the same id -- "
                        "pick a free id (the custom band, e.g. 5000+).")
    # A field that carries its OWN spt.tcb can host only effects that reuse THAT texture: the engine loads one
    # texture per scene, so a cross-field template / copy_from (a different field's pixels) silently won't render.
    carries_tcb = sps_src.is_dir() and (sps_src / "spt.tcb.bytes").is_file()
    loader = _author.make_donor_loader(project.path("sps"))   # so copy_from = { sps = N } validates offline
    for b in blocks:
        problems += [f"[[sps]] id={b['id']}: {p}" for p in _author.validate_sps_block(b, donor_loader=loader)]
        if carries_tcb:
            try:
                mode, token = _author.tcb_source(b)
            except _author.SpsAuthorError:
                continue                                    # a malformed block -- already reported above
            if mode == "borrow":
                problems.append(f"[[sps]] id={b['id']}: this field carries its OWN texture (spt.tcb), so a "
                                f"cross-field template / copy_from (here from {token!r}) samples the WRONG pixels "
                                f"and won't render. Clone one of THIS field's effects instead -- "
                                f"copy_from = {{ sps = N }} -- it carries: {carried or 'none'}.")


_SHARED_DEFAULT_TEXT_BLOCK = 1073   # the RETIRED default: a real block (MES_MAGE2 = Black Mage Village)


def is_real_text_block(text_block) -> bool:
    """Is ``text_block`` a mesID that a REAL FF9 field already uses? Such a block is already in ``MesDB`` (so it
    needs no ``MessageFile`` registration) -- and writing custom text to it OVERWRITES that location's shipping
    dialogue, because the base game is part of the engine's cumulative per-txid text merge."""
    try:
        return bool(_deploystack.vanilla_fields_on(int(text_block)))
    except (TypeError, ValueError):
        return False


def default_text_block(field_id) -> int:
    """The default mesID for a field that does not name one: **its own field id**.

    Why identity rather than a shared constant or an offset band:
    - A shared constant cannot work. Every field on it collides -- with each other across stacked mod folders,
      and with the REAL location that owns it. The kit's old default 1073 is Black Mage Village; ``hub.py``'s
      8 is Ice Cavern. There is no "free" real block: all 64 are owned.
    - An OFFSET band (e.g. ``40000 + id``) is actively dangerous. Registration is Int32, but CONSUMPTION is
      Int16: ``HonoluluFieldMain`` does ``fldLocNo = (Int16)eventIDToMESID[fldMapNo]`` and passes THAT to
      ``UpdateFieldText``. 40003 truncates to -25533, the path resolves to nothing, and the field loads ZERO
      dialogue -- silent total text loss. Since field ids are themselves Int16-capped at 32767, any positive
      offset overflows for high ids, so 0 is the only safe one.
    - Identity is Int16-safe by construction, is never a real block for any id in the kit's custom bands (the
      maximum real mesID is 1073, custom ids start at 4000), and inherits cross-folder uniqueness from field-id
      uniqueness, which ``.ff9deploy.toml``'s bands + ``deploystack.check_id_collisions`` already enforce.
      ``examples/stolen-ember`` independently arrived at exactly this by hand (30100/30101/30102).

    A FORK is unaffected: it names its donor's real block explicitly and that always wins. Keeping it is
    required, not merely allowed -- voice-acting clips resolve off the same mesID and ``UniversalTextId``'s
    dual-language remap is keyed by a table of real mesIDs."""
    fid = int(field_id)
    if _deploystack.vanilla_fields_on(fid):
        # Only reachable for a field id inside the REAL band (<=1073) that also happens to be a real mesID.
        # Custom ids (>=4000) can never land here. Refuse rather than silently squat a real location.
        raise BuildError(
            f"[field] id = {fid} is also a REAL FF9 text block "
            f"({_deploystack.describe_vanilla(fid)}), so the derived default text_block would overwrite that "
            f"location's dialogue. Custom fields belong in the 4000+ bands; set an explicit [field] "
            f"text_block with register_text_block = true if you really mean this id.")
    return fid


def shared_text_block_hint_for(edits, text_block) -> "str | None":
    """A non-blocking pre-flight hint (str|None): a dialogue rewrite (a ``[[logic_edit]]`` with ``kind="text"``)
    shipped on a REAL location's text block will be merged OVER that location's own dialogue (the base game is
    part of the engine's cumulative text merge), and is additionally liable to be SHADOWED in a stacked deploy
    by a higher-priority ``Memoria.ini`` ``FolderNames`` folder that defines the same block. STATIC + offline;
    the AUTHORITATIVE check is at deploy time (``deploy_field`` / ``deploy_campaign`` run
    ``deploystack.check_text_block_shadow`` against the LIVE stack -- the only place the target mod folder is
    known). ``None`` when N/A. NOTE this cannot see whether the field is a FORK legitimately carrying its
    donor's block, so the deploy-time check (which can) is the one that decides."""
    has_text = any(isinstance(e, dict) and e.get("kind") == "text" for e in (edits or []))
    if not has_text or text_block is None or not is_real_text_block(text_block):
        return None
    return (f"dialogue is rewritten on text_block {int(text_block)}, a REAL FF9 block "
            f"({_deploystack.describe_vanilla(text_block)}) -- unless this field is a FORK of one of those, "
            f"the edit is merged OVER that location's own dialogue, and a higher-priority Memoria.ini "
            f"FolderNames folder defining the same block also SHADOWS it. Give the field its own block "
            f"(text_block = <field id>, register_text_block = true).")


def shared_text_block_hint(project: FieldProject) -> "str | None":
    """:func:`shared_text_block_hint_for` for a built :class:`FieldProject` (its logic edits + text block)."""
    try:
        return shared_text_block_hint_for(project.logic_edits(), project.text_block)
    except Exception:  # noqa: BLE001 -- a hint must never break a build/lint/GUI save
        return None


def _validate_logic_adds(project: FieldProject, problems: list) -> None:
    """OFFLINE dry-run of [[logic_add]] (Phase-4a length-changing prepends) so a bad/unsafe add -- or an add on
    a non-verbatim field -- surfaces in `lint`/the Workspace Check, not only at full build. Mirrors the build's
    order + guard params EXACTLY (composed .eb + logic_edits, then the adds with the same guard window/reserved
    flags, then eblint)."""
    adds = project.logic_adds()
    if not adds:
        return
    if "verbatim_eb" not in project.raw:
        problems.append("[[logic_add]] only applies to a VERBATIM fork ([verbatim_eb]); this field is "
                        "synthesized from field.toml -- it would be ignored. Author the source blocks directly.")
        return
    from . import eblint as _eblint
    from . import logic_add as _la
    from . import logic_edit as _le
    try:
        base, _suffix = compose_verbatim_eb(project)
        if base is None:                                  # [verbatim_eb] present but no `bin`
            problems.append("[[logic_add]] needs a [verbatim_eb] block with a valid `bin` (the fork's .eb); "
                            "without it the adds are ignored at build.")
            return
        base = _le.apply_logic_edits(base, project.logic_edits() + _chocobo_edits(project, base))  # adds run AFTER edits (build order)
        from .config import LANGS as _LANGS
        la_txids, _la_suffix = _logic_add_message_plan(project, _LANGS)  # message txids match the build
        out = _la.apply_logic_adds(base, adds, message_txids=la_txids, **_logic_guard_params(project))
        problems += [f"[[logic_add]] composed .eb: {e}" for e in _eblint.errors(_eblint.lint_eb(out))]
        # a menu_row also splices a .mes ROW per language -- dry-run it against each donor body (missing txid /
        # no [CHOO] / [PCHM] mask-gated / row-count mismatch), like the build's text loop. base = pre-add bytes.
        plan = _la.menu_row_text_plan(base, adds)
        if plan:
            from .content import verbatim as _vb
            own = _vb.lang_txid_maps(project)
            for lang in _LANGS:
                _la.apply_menu_row_text(_vb.verbatim_mes(project, lang) or "", plan, lang, own_txids=own.get(lang))
    except (_la.LogicAddError, _le.LogicEditError) as ex:
        problems.append(f"[[logic_add]] {ex}")
    except Exception as ex:                              # noqa: BLE001 -- never crash validate
        problems.append(f"[[logic_add]] could not be validated: {type(ex).__name__}: {ex}")


def dry_run_logic_adds(project: FieldProject) -> "str | None":
    """OFFLINE dry-run of the project's ``[[logic_add]]`` list: compose the verbatim ``.eb``, apply the
    ``[[logic_edit]]`` value swaps, then the adds (EXACT build order), with the same guard params + message
    txids the build uses, and lint. Returns the FIRST error string, or ``None`` if everything applies cleanly.
    The single-error sibling of :func:`_validate_logic_adds` (which appends every problem) -- used by the
    Workspace 'Add effect' panel to gate a candidate add before it's written, mirroring the build 1:1 so a
    GUI-authored add that passes here also builds."""
    adds = project.logic_adds()
    if not adds:
        return None
    if "verbatim_eb" not in project.raw:
        return ("[[logic_add]] only applies to a VERBATIM fork ([verbatim_eb]); this field is synthesized "
                "from field.toml -- author the source blocks directly.")
    from . import eblint as _eblint
    from . import logic_add as _la
    from . import logic_edit as _le
    from .config import LANGS as _LANGS
    try:
        base, _suffix = compose_verbatim_eb(project)
        if base is None:
            return "[[logic_add]] needs a [verbatim_eb] block with a valid `bin` (the fork's .eb)."
        base = _le.apply_logic_edits(base, project.logic_edits() + _chocobo_edits(project, base))  # adds run AFTER edits (build order)
        la_txids, _ = _logic_add_message_plan(project, _LANGS)
        out = _la.apply_logic_adds(base, adds, message_txids=la_txids, **_logic_guard_params(project))
        errs = _eblint.errors(_eblint.lint_eb(out))
        if errs:
            return f"composed .eb: {errs[0]}"                    # EbIssue.__str__ (str+EbIssue would TypeError)
        plan = _la.menu_row_text_plan(base, adds)               # a menu_row also splices a .mes row (per lang)
        if plan:
            from .content import verbatim as _vb
            own = _vb.lang_txid_maps(project)
            for lang in _LANGS:
                _la.apply_menu_row_text(_vb.verbatim_mes(project, lang) or "", plan, lang, own_txids=own.get(lang))
        return None
    except (_la.LogicAddError, _le.LogicEditError) as ex:
        return str(ex)
    except Exception as ex:                              # noqa: BLE001
        return f"{type(ex).__name__}: {ex}"


def _validate_verbatim_retarget(project: FieldProject, problems: list) -> None:
    """OFFLINE check: a ``[verbatim_eb] retarget`` entry that sends a donor ``ChangeDisc`` to a fork id above
    16383 cannot be encoded (the engine reads 14 bits of a disc change's field), and ``remap_fields`` refuses
    it at build. Report it in `lint`/the Workspace Check too -- import-chain writes these tables, and a plain
    verbatim fork has no other validator that composes its `.eb`. Each captured language donor is checked."""
    spec = project.raw.get("verbatim_eb")
    if not isinstance(spec, dict) or not spec.get("bin") or not spec.get("retarget"):
        return
    from .content import verbatim as _verbatim
    try:
        retarget = {int(k): int(v) for k, v in dict(spec["retarget"]).items()}
    except (TypeError, ValueError):
        return                                            # a malformed table fails the build's own parse
    for dest, new in retarget.items():                    # the import's template reads `= 0` until it is filled in
        if new <= 0:
            problems.append(f"[verbatim_eb] retarget {dest} = {new}: give the id of the field exit {dest} should "
                            f"lead to (your own field's id), or take {dest} out of the table so it keeps leading "
                            f"into the real game")
    seen = set()
    for lang in LANGS:
        own = _verbatim.has_lang_donor(project, lang)
        rel = _verbatim.lang_bin_rel(spec["bin"], lang) if own else spec["bin"]
        if rel in seen:
            continue
        seen.add(rel)
        try:
            bad = _verbatim.unencodable_disc_targets(project.path(rel).read_bytes(), retarget)
        except (OSError, ValueError, IndexError):        # an unreadable donor is reported by the build itself
            continue
        for dest, new in bad:
            problems.append(f"[verbatim_eb] retarget {dest} = {new}: the donor reaches field {dest} through a "
                            f"ChangeDisc, which packs its destination into 14 bits (max "
                            f"{_verbatim.DISC_FIELD_MASK}), so the build refuses it. Give that fork an id of "
                            f"{_verbatim.DISC_FIELD_MASK} or below (e.g. the 4000-9899 band).")
        if bad:
            return                                        # one report per table; every language agrees


# The save keeps 2048 bytes of story flags (gEventGlobal), so a flag is a number 0-16383. A larger one used to
# pass lint, Check, build and deploy: above 65535 the script encoder masked it to a REAL story flag (70000 ->
# 4464), and 16384-65535 addresses past the end of the save's flag array.
SAVE_FLAG_COUNT = 2048 * 8


def _validate_flag_capacity(project: FieldProject, problems: list) -> None:
    seen = set()
    try:
        values = list(_flags._iter_flag_refs(project.raw))
        try:
            values += list(_flags.collect_flag_defs(project.raw).values())
        except ValueError:                                # a malformed [[flag]] table -- reported by validate
            pass
    except Exception:                                     # noqa: BLE001 -- never crash validate
        return
    for v in values:
        if isinstance(v, bool):
            continue
        if isinstance(v, str) and v.strip().isdigit():
            v = int(v.strip())
        if isinstance(v, int) and v >= SAVE_FLAG_COUNT and v not in seen:
            seen.add(v)
            problems.append(f"story flag {v} is past the end of the save, which holds flags 0-"
                            f"{SAVE_FLAG_COUNT - 1}; your own flags go from {_flags.FIRST_SAFE_FLAG} to "
                            f"{_flags.SAFE_CUSTOM_END - 1}. Use a named [[flag]] or a number in that range.")


def _validate_flagless_rows(project: FieldProject, problems: list) -> None:
    """The rows of a campaign's room that the build would stop at, for want of a story flag."""
    try:
        alloc = _FlagAlloc.for_project(project)
        rows = rows_without_a_flag(project.raw, alloc)
    except Exception:                                     # noqa: BLE001 -- never crash validate; the build says what is broken
        return
    if not rows:
        return
    named = ", ".join(rows[:5]) + (f" and {len(rows) - 5} more" if len(rows) > 5 else "")
    free = _suggest_free_flag(project)
    firsts = [f"{n} {what}s" if n > 1 else what for n, what in ((1, "scene"), (alloc.most_events, "event"),
                                                              (alloc.most_choices, "walk-on choice")) if n > 0]
    problems.append(
        f"{named}: give {'each of them' if len(rows) > 1 else 'it'} a story flag (flag = N{f', for example {free}' if free else ''}), "
        f"so that a save remembers it. In a campaign a room's first {' and first '.join(firsts)} get one by themselves, and no "
        f"others. `ff9mapkit write-numbers <campaign.toml>` writes them for you.")


def _validate_music(project: FieldProject, problems: list) -> None:
    """OFFLINE check: a [music] song on a VERBATIM fork REPLACES the donor's field BGM in place (at build via
    music.replace_field_music). Surface the no-replaceable-BGM case (a silent / expression-scored donor) in
    `lint`/the Workspace Check, not only at build. On a SYNTHESIZE field [music] is injected by build_script
    (a fresh play, always valid), so there is nothing to pre-check there."""
    mus = project.raw.get("music") or {}
    song = mus.get("song")
    if song is not None:
        num = song if isinstance(song, int) and not isinstance(song, bool) else None
        if num is None and isinstance(song, str) and song.strip().isdigit():
            num = int(song.strip())
        if num is None:
            problems.append(f"[music] song = {song!r} -- give the song's NUMBER, not its name. Find it on "
                            f"Assets > Sounds in the Workspace (or `ff9mapkit music-list`).")
            return
        if not 0 <= num <= 0xFFFF:
            problems.append(f"[music] song = {num} is not a song number (they run from 0 up; see Assets > Sounds "
                            f"or `ff9mapkit music-list`).")
            return
    custom = song is None and mus.get("file")            # a custom track takes the same route: it replaces the
    if (song is None and not custom) or "verbatim_eb" not in project.raw:   # donor's own BGM, so it fails the
        return                                            # same way (lint said OK, then the build refused it)
    try:
        base, _suffix = compose_verbatim_eb(project)
        if base is None:                                  # no `bin` -- a separate, already-reported gap
            return
        from .content import music as _music
        _out, n, old = _music.replace_field_music(base, int(song) if song is not None else 0)
        if n == 0 and old is None:
            problems.append(f"[music] {'song' if song is not None else 'file'}: this verbatim fork's donor has "
                            "no replaceable field BGM (no immediate "
                            "RunSoundCode(0, song) -- it is silent or scores its BGM by a computed value). [music] "
                            "on a verbatim fork REPLACES the donor's track; author a synthesized field to ADD one.")
    except Exception:                                     # noqa: BLE001 -- never crash validate (e.g. a missing bin)
        return                                            # a compose failure is surfaced by the other validators


def _validate_savepoint_mognet(project, sp) -> list:
    """Lint one ``[savepoint.mognet]`` block -- the network moogle joining FF9's real Mognet
    (docs/SAVEPOINT.md). The hard gates guard save data and base-game text; everything textual has a
    default, so a minimal block is just ``name``."""
    mg = sp.get("mognet")
    if mg is None:
        return []
    from .content import mognet as _mognet
    out = []
    if not isinstance(mg, dict):
        return [f"[savepoint.mognet] must be a table, got {mg!r}"]
    mgs = [s for s in project.raw.get("savepoint", []) if s.get("mognet")]
    if len(mgs) > 1 and sp is not mgs[0]:
        out.append("[savepoint.mognet] only ONE network moogle per field is supported -- the roster "
                   "grows a single 42nd row (multi-moogle identity allocation is a campaign-level "
                   "design, deferred with the inbound-mail rung)")
    _keys = {"name", "give", "accept", "received", "mognet_row", "accept_prompt", "accept_yes",
             "accept_no", "thanks", "give_prompt", "give_yes", "give_no", "give_line", "nothing",
             "erase", "status_none", "menu_prompt", "accept_row", "read_row", "cancel_row",
             "read_prompt", "arrive_line"}
    for k in sorted(set(mg) - _keys):
        out.append(f"[savepoint.mognet] unknown key {k!r} -- expected one of {', '.join(sorted(_keys))}")
    name = mg.get("name")
    if not isinstance(name, str) or not name or "\n" in name or "[" in name:
        out.append(f"[savepoint.mognet] needs a `name` (the 42nd roster row -- this moogle's identity), "
                   f"got {name!r}")
    # The roster + menus ship as LOW txids (entry 0 = the name table), which is only safe in a MINTED
    # text block -- writing them into a shared base block would shadow the base game's text for every
    # field using it (the text-block-shadow trap). Enforce the stolen-ember recipe.
    from ._fieldtext import EVENT_ID_TO_MES
    if not project.register_text_block:
        out.append("[savepoint.mognet] needs a MINTED text block: set `[field] text_block = <fresh id "
                   ">= 30000>` AND `register_text_block = true` (the roster ships as text entry 0, which "
                   "must not land in a shared base block)")
    elif project.text_block in set(EVENT_ID_TO_MES.values()):
        out.append(f"[savepoint.mognet] text_block {project.text_block} is a BASE-GAME mes block -- "
                   f"its entry 0 belongs to the base game. Mint a fresh id (e.g. 30000+)")
    if sp.get("dialogue") is False:
        out.append("[savepoint.mognet] requires the dialogue flow (`dialogue = false` skips the menu "
                   "the Mognet row lives in)")
    give = mg.get("give")
    if give is not None:
        if not isinstance(give, dict) or set(give) - {"variant", "to"} or "variant" not in give or "to" not in give:
            out.append(f"[savepoint.mognet] give must be {{ variant = <49..63>, to = <moogle name or id> }}, "
                       f"got {give!r}")
        else:
            try:
                _mognet.check_variant(give["variant"])
            except (ValueError, TypeError) as e:
                out.append(f"[savepoint.mognet] give.variant: {e}")
            if isinstance(give.get("to"), str) and isinstance(name, str) and give["to"] == name:
                out.append("[savepoint.mognet] give.to is this moogle itself -- a moogle cannot mail itself")
    acc = mg.get("accept", [])
    if not isinstance(acc, (list, tuple)):
        out.append(f"[savepoint.mognet] accept must be a list of letter variants (ints, or "
                   f"{{ variant, letter }} tables), got {acc!r}")
    else:
        for it in acc:
            if isinstance(it, dict):
                bad = set(it) - {"variant", "letter", "from", "title"}
                if bad or "variant" not in it:
                    out.append(f"[savepoint.mognet] accept entry must be {{ variant = <49..63>"
                               f"[, letter = \"...\"][, from = <sender>, title = \"...\"] }}, got {it!r}")
                    continue
                if "letter" in it and not isinstance(it["letter"], str):
                    out.append(f"[savepoint.mognet] accept letter must be a string, got {it['letter']!r}")
                # from + title (BOTH, non-blank) turn an accept letter into a Read-mail row; one
                # without the other -- or a blank one, which collect_text's truthy row predicate
                # would silently drop -- is a half-authored row: refuse rather than not list it
                if ("from" in it) != ("title" in it):
                    out.append(f"[savepoint.mognet] accept variant {it.get('variant')}: `from` and "
                               f"`title` come together (both make the letter re-readable via Read "
                               f"mail); got only one of them")
                elif "title" in it and (not str(it.get("title", "")).strip()
                                        or (isinstance(it.get("from"), str) and not it["from"].strip())):
                    out.append(f"[savepoint.mognet] accept variant {it.get('variant')}: `from`/`title` "
                               f"must be non-blank (a blank one would silently drop the Read-mail row)")
                elif "title" in it and "letter" not in it:
                    out.append(f"[savepoint.mognet] accept variant {it.get('variant')}: a Read-mail row "
                               f"(`from`/`title`) needs the `letter` body to re-display")
                it = it["variant"]
            try:
                _mognet.check_variant(it)
            except (ValueError, TypeError) as e:
                out.append(f"[savepoint.mognet] accept: {e}")
        try:
            acc_variants, _ = _mognet.normalize_accept(acc)
        except (ValueError, TypeError, KeyError):
            acc_variants = []
        if give is not None and isinstance(give, dict) and give.get("variant") in acc_variants:
            out.append(f"[savepoint.mognet] give.variant {give['variant']} is also in accept -- a letter "
                       f"cannot be both FROM and TO this moogle (their one-shot locks would collide)")
    # `received` -- auto-arriving letters (the Read-mail list's second source). Every entry needs the
    # full render kit (variant/from/title/letter); the gates are optional ints.
    rec = mg.get("received", [])
    if not isinstance(rec, (list, tuple)):
        out.append(f"[savepoint.mognet] received must be a list of tables, got {rec!r}")
        rec = []
    rec_variants = []
    for it in rec:
        if not isinstance(it, dict) or set(it) - {"variant", "from", "title", "letter", "announce",
                                                  "requires_flag", "requires_scenario"} \
                or not {"variant", "from", "title", "letter"} <= set(it):
            out.append(f"[savepoint.mognet] received entry must be {{ variant = <49..63>, from = "
                       f"<sender>, title = \"...\", letter = \"...\"[, announce = \"...\"]"
                       f"[, requires_flag = N][, requires_scenario = N] }}, got {it!r}")
            continue
        try:
            rec_variants.append(_mognet.check_variant(it["variant"]))
        except (ValueError, TypeError) as e:
            out.append(f"[savepoint.mognet] received: {e}")
        rf = it.get("requires_flag")
        if rf is not None and (isinstance(rf, bool) or not isinstance(rf, int)):
            out.append(f"[savepoint.mognet] received variant {it.get('variant')}: requires_flag must "
                       f"be an int, got {rf!r}")
        elif rf is not None and _flags.is_reserved(int(rf)):
            r = _flags.bit_region(int(rf))
            out.append(f"[savepoint.mognet] received variant {it.get('variant')}: requires_flag {rf} "
                       f"is inside FF9's reserved '{r.name}' region -- gate on a story flag "
                       f"(>= {_flags.FIRST_SAFE_FLAG}, or a real stock story bit), not engine/kit "
                       f"state")
        rs = it.get("requires_scenario")
        if rs is not None and (isinstance(rs, bool) or not isinstance(rs, int)
                               or not 0 <= rs <= 32767):
            out.append(f"[savepoint.mognet] received variant {it.get('variant')}: requires_scenario "
                       f"must be an int in 0..32767 (every real beat is <= 12000), got {rs!r}")
        for sk in ("title", "letter"):
            if not isinstance(it.get(sk), str) or not it[sk].strip():
                out.append(f"[savepoint.mognet] received variant {it.get('variant')}: {sk} must be a "
                           f"non-blank string")
        if "announce" in it and (not isinstance(it["announce"], str) or not it["announce"].strip()):
            out.append(f"[savepoint.mognet] received variant {it.get('variant')}: announce must be a "
                       f"non-blank string when given")
        if isinstance(it.get("from"), str) and not it["from"].strip():
            out.append(f"[savepoint.mognet] received variant {it.get('variant')}: from must be a "
                       f"non-blank roster name or id")
    # the read-mail window has 10 payload rows (Byte[1064..1073]) -- refuse an 11th titled letter at
    # validate time instead of the raw ValueError read_row_population would raise mid-build
    n_rows = (sum(1 for it in acc if isinstance(it, dict) and "title" in it)
              if isinstance(acc, (list, tuple)) else 0) + len(rec)
    if n_rows > _mognet.PAYLOAD_ROWS:
        out.append(f"[savepoint.mognet] {n_rows} Read-mail rows (titled accept + received) exceed the "
                   f"payload budget of {_mognet.PAYLOAD_ROWS} (stock's Byte[1064..1073] row array)")
    # one variant = one letter, forever (the stock census law: variants 3-48 each belong to exactly one
    # recipient) -- so no variant may be authored twice across accept/received, nor shared with give
    # (the give-in-accept case is already reported above; give-vs-received is new here).
    try:
        acc_vs, _ = _mognet.normalize_accept(acc if isinstance(acc, (list, tuple)) else [])
    except (ValueError, TypeError, KeyError):
        acc_vs = []
    seen = {}
    for src, v in [("accept", v) for v in acc_vs] + [("received", v) for v in rec_variants]:
        if v in seen:
            out.append(f"[savepoint.mognet] variant {v} is authored twice ({seen[v]} + {src}) -- one "
                       f"variant is one letter forever (its one-shot locks are save-global)")
        else:
            seen[v] = src
    if isinstance(give, dict) and give.get("variant") in rec_variants:
        out.append(f"[savepoint.mognet] give.variant {give['variant']} is also in received -- a letter "
                   f"cannot be both FROM and TO this moogle (their one-shot locks would collide)")
    for k in ("mognet_row", "accept_prompt", "accept_yes", "accept_no", "thanks", "give_prompt",
              "give_yes", "give_no", "give_line", "nothing", "erase", "status_none", "menu_prompt",
              "accept_row", "read_row", "cancel_row", "read_prompt", "arrive_line"):
        if k in mg and not isinstance(mg[k], str):
            out.append(f"[savepoint.mognet] {k} must be a string, got {mg[k]!r}")
    return out


def _validate_folklore(project: FieldProject, problems: list) -> None:
    """[[folklore]] codex entries: id in the 80-254 key-item band, unique, named, structurally clean
    text (the precise counterpart of _emit_folklore's warn-and-skip -- build does NOT run validate)."""
    from .content import folklore as _folklore
    problems += _folklore.validate_blocks(project.raw.get("folklore", []))


def _validate_summon(project: FieldProject, problems: list) -> None:
    """[[summon]] transplant blocks: schema (unknown keys, lane enum), the mint id band, donor sanity
    (range + not a stock-absent id), private_ef in the absent set + != donor, and the model path (when it
    resolves). Emits asset artifacts + a [SfxHybrid] ARM manifest, no .eb -- so validation is pure schema
    (the compile/arm is the explicit summon-deploy step, DESIGN.md section 2.4)."""
    problems += _summon.validate_blocks(project.raw.get("summon", []), base_dir=project.base_dir)


#: Every key a ``[[ladder]]`` table may carry: the validator's, build_script's own knobs, and the two retired
#: ones (refused by name below). A ladder SELECTS its mechanism by which keys are present (navigable /
#: top+bottom / zone+climb / zone+to), so an unknown key is not "ignored" -- it silently picks another
#: mechanism -- and the harvested unknown-key lint does not enforce [[ladder]] (no bundled example's ladder
#: completes the offline pipeline). validate() refuses one, naming the near miss (scout F13).
_LADDER_KEYS = frozenset({
    "navigable", "rungs", "bottom", "top", "zone", "top_action", "top_field", "top_worldmap",   # navigable
    "top_entrance", "floor_landing", "top_landing", "top_zone", "two_way_mount",                 # navigable ends
    "reentry_entrance", "reentry_frac",                                                          # on-vine re-entry
    "step", "up_mask", "down_mask", "dirs", "right_alias",                                       # navigable input
    "mount_steps", "mount_anim", "top_mount_anim", "top_mount_steps",                            # navigable mount
    "dismount_anim", "dismount_steps", "climb_frames",                                           # navigable motion
    "climb", "to",                                                                               # faithful / one-way
    "animation", "climb_anim", "face_angle", "steps", "zone_radius",                             # build_script knobs
    "arc_from", "arc_to",                                                                        # retired (refused)
})
# ⚠ Every key build_script's ladder loop reads MUST be here, or validate() refuses a ladder the build
# would honour -- the first cut of this set missed 14 navigable keys (floor_landing, reentry_entrance,
# two_way_mount, ...) and refused every two-way / re-entry / landing ladder. test_ladder pins the set to
# the keys the loop reads (test_ladder_key_vocabulary_covers_every_key_the_build_reads).


def _picture_problems(f: dict) -> list:
    """What is wrong with borrowing one of the game's pictures under this room's area. A picture that is not the game's own
    (another mod's) is left alone."""
    own, area = _catalog.picture(f["borrow_bg"]), f.get("area")
    if own is None or area == own[0] or not isinstance(area, int) or not 10 <= area <= 99:    # the last two are told already
        return []
    if own[0] < 10:
        return [f"[field] borrow_bg = {f['borrow_bg']!r} is a picture of area {own[0]}, and a room can't borrow one of an "
                f"area below 10: the screen stays black. Import it instead (`ff9mapkit import {own[1]} --native`), or pick "
                f"another picture."]
    return [f"[field] area = {area}, but {f['borrow_bg']} is a picture of area {own[0]}: the game would look for it in the "
            f"wrong place, and the screen stays black. Set area = {own[0]}."]


_GET_IT = "`ff9mapkit fetch-assets"


def _how_to_get(project: FieldProject) -> str:
    """How to come by a file that is missing beside a room which borrows one of the game's pictures, as the end of the
    sentence that names it. A deploy of the room does it too (:func:`ff9mapkit.hubroom.provide`)."""
    from .hub import picture_field
    area, name = project.field.get("area"), project.field.get("borrow_bg")
    if project.toml_path is None or not isinstance(name, str) or picture_field(area, name) is None:
        return ""
    return f" -- {_GET_IT} {project.toml_path.name}` gets it from your game"


def validate(project: FieldProject) -> list[str]:
    """Return a list of human-readable problems (empty => OK)."""
    problems = []
    problems += _behaviortoml.validate(project.raw,
                                       verbatim="verbatim_eb" in project.raw)
    _validate_logic_edits(project, problems)
    _validate_chocobo(project, problems)
    _validate_logic_adds(project, problems)
    _validate_sps_edits(project, problems)
    _validate_sps_blocks(project, problems)
    _validate_music(project, problems)
    _validate_verbatim_retarget(project, problems)
    _validate_surfaces(project, problems)
    _validate_mechanisms(project, problems)
    _validate_folklore(project, problems)
    _validate_summon(project, problems)
    _validate_flag_capacity(project, problems)
    _validate_flagless_rows(project, problems)
    story_names = _story_names(project)
    # the [[flag]] table's own errors, reported DIRECTLY: _story_names degrades to {} on a bad
    # table (so name resolution can report unknowns), which left a table nobody references
    # failing SILENTLY -- two flags on one index alias a single save bit with no complaint
    # (the mechanism existed in collect_flag_defs; no call site spent it).
    try:
        _flags.collect_flag_defs(project.raw)
    except ValueError as e:
        problems.append(str(e))
    from . import pack as _pack
    f = project.field
    for key in ("id", "name", "area"):
        if key not in f:
            problems.append(f"[field] missing required key '{key}'")
    if why := _pack.name_problem(f.get("name", "")):
        problems.append(f"[field] name {f['name']!r}: {why}.")
    if "id" in f:                                          # the engine fldMapNo is Int16 -> ids > 32767 are
        #                                                    unreachable AND can break the WHOLE DictionaryPatch
        try:                                               # parse (a higher id black-screens New Game; 2026-06-15)
            _fid = int(f["id"])
            if not (1 <= _fid <= 32767):
                problems.append(f"[field] id {_fid} out of range 1-32767 (the engine fldMapNo is a signed 16-bit "
                                "int; a larger id registers unreachable and can break DictionaryPatch parsing -> "
                                "a New-Game/black-screen). Use the custom band 4000-9899 or dev scratch "
                                "30000-32767 -- an id below 4000 also collides with the REAL field bands, and "
                                "since text_block derives from the id, a low one can land on a real text "
                                "block (default_text_block refuses rather than squat it).")
            # This is THE chokepoint every lane funnels through (ff9mapkit build/deploy, deploy_field.py's
            # --id override, campaign members, gen-hub's emitted toml) -- so the two in-range-but-forbidden
            # bands are refused HERE, not just in the four private guards that grew around the gap
            # (journey / reid / campaign / floorplan). ONE lawful sub-4000 case exists: a fork sitting on
            # its OWN donor id (an in-place edit of that real field -- its FieldScene line matches the
            # vanilla registration, so nothing is repointed; the self-mapping ForkDonorPatch skip is the
            # same recognition one file over).
            elif _fid < _pack.CUSTOM_ID_MIN and donor_field_id(project.raw) != _fid:
                problems.append(f"[field] id {_fid} is in the REAL-band (ids below {_pack.CUSTOM_ID_MIN} are "
                                "base-game territory): its FieldScene line would REPOINT that real location's "
                                "script to this field's EVT name, so the real screen black-screens in normal "
                                "play. Use the custom band 4000-9899 or dev scratch 30000-32767 -- or, if "
                                "this is a deliberate in-place edit of that real field, record the fork "
                                f"([field] source_field = {_fid} / [verbatim_eb] donor = {_fid}).")
            elif _pack.WORLD_ID_LO <= _fid <= _pack.WORLD_ID_HI:
                problems.append(f"[field] id {_fid} is in the world-map hole: {_pack.WORLD_ID_LO}–"
                                f"{_pack.WORLD_ID_HI} are used by the world map (a field there breaks walking "
                                "out onto it); pick another id.")
            elif _fid == _pack.ENDING_ID:
                problems.append(f"[field] id {_fid} is {_pack.ENDING_TEXT}; pick another id.")
        except (TypeError, ValueError):
            problems.append(f"[field] id must be an integer (got {f['id']!r})")
    if "area" in f and int(f["area"]) < 10:
        problems.append(f"[field] area must be >= 10 (got {f['area']}); single-digit areas black-screen")
    elif "area" in f and int(f["area"]) > 99:
        problems.append(f"[field] area must be 10-99 (got {f['area']}); the game reads exactly two digits of "
                        "the area from the scene name, so a three-digit area loads another area's art")
    _bb = f.get("borrow_bg")
    if isinstance(_bb, str) and _bb.upper().startswith("FBG_"):
        # The build names the folder FBG_N<area>_<borrow_bg>, so a prefixed value doubles it
        # (FBG_N15_FBG_N15_...) -- a folder the game never finds. FORMAT.md's own example was prefixed.
        _bare = _bb.split("_", 2)[2] if _bb.count("_") >= 2 else _bb
        problems.append(f"[field] borrow_bg = {_bb!r} starts with FBG_: give the bare map name "
                        f"({_bare!r}); the build adds FBG_N<area>_ itself")
    elif isinstance(_bb, str) and _bb:
        problems += _picture_problems(f)          # the game finds a picture of its own under that picture's area only
    how = _how_to_get(project)                        # ...and the kit gets the files of one that the room borrows
    cfgs = camera_cfgs(project)
    if not cfgs:
        problems.append("[camera] section is required")
    for ci, cc in enumerate(cfgs):
        if "borrow" not in cc and "pitch" not in cc:
            problems.append(f"[camera] #{ci} needs either 'borrow' or 'pitch' (+ distance/fov)")
        if cc.get("borrow"):
            try:
                bp = project.path(cc["borrow"])
            except PathTraversalError as e:                # a finding, not a validate crash
                problems.append(f"[camera] {e}")
            else:
                if not bp.is_file():
                    hint = how
                    from . import provision
                    cache_fields = (provision.cache_dir() / "fields").resolve()
                    if bp.is_relative_to(cache_fields):    # the central-cache pattern, just unpopulated
                        rel = bp.relative_to(cache_fields).parts
                        hint = (f" -- the extract cache has no field {rel[0]}; run: "
                                f"py -m ff9mapkit extract-field {rel[0]}") if rel else ""
                    problems.append(f"[camera] borrow scene not found: {cc['borrow']}{hint}")
    zones = project.raw.get("camera_zone", [])
    if zones:
        if len(cfgs) < 2:
            problems.append("[[camera_zone]] needs at least 2 cameras ([[camera]] array)")
        for z in zones:
            if "to_camera" not in z or "zone" not in z:
                problems.append("[[camera_zone]] needs 'to_camera' and 'zone'")
            elif not 0 <= int(z["to_camera"]) < len(cfgs):
                problems.append(f"[[camera_zone]] to_camera {z['to_camera']} out of range (have {len(cfgs)} cameras)")
            elif len(z["zone"]) not in (4, 5):
                problems.append(f"[[camera_zone]] zone must have 4 or 5 points (got {len(z['zone'])})")
    wm = project.raw.get("walkmesh", {})
    if wm.get("obj") and not project.path(wm["obj"]).is_file():
        problems.append(f"[walkmesh] obj not found: {wm['obj']}")
    if wm.get("bgi") and not project.path(wm["bgi"]).is_file():
        problems.append(f"[walkmesh] bgi not found: {wm['bgi']}")
    if wm.get("links") and not project.path(wm["links"]).is_file():
        problems.append(f"[walkmesh] links not found: {wm['links']}")
    if wm.get("reference") and not project.path(wm["reference"]).is_file():
        problems.append(f"[walkmesh] reference not found: {wm['reference']}{how}")
    wt = f.get("walkmesh_tri_toggles")           # reproduce a real field's load-time engine walkmesh hotfix
    if wt is not None:
        if not isinstance(wt, list):
            problems.append("[field] walkmesh_tri_toggles must be a list of [tri, state] pairs")
        else:
            for t in wt:
                if (not isinstance(t, (list, tuple)) or len(t) != 2
                        or int(t[0]) < 0 or int(t[1]) not in (0, 1)):
                    problems.append(f"[field] walkmesh_tri_toggles entry {t!r} must be [tri >= 0, state 0|1]")
                    break
    for q, b in enumerate(project.raw.get("battle_bgm", [])):   # scene-keyed donor battle songs (verbatim carry)
        if not isinstance(b, dict) or "scene" not in b or "song" not in b:
            problems.append(f"[[battle_bgm]] #{q} needs scene = <battle scene id/name> and "
                            f"song = <akao song-play id>")
            continue
        # scene takes a BSC_ NAME as well as an id, exactly like [encounter] (resolve_battle_bgm) -- the two
        # name the same thing, so they must accept the same thing. Resolve HERE so an unknown name is a lint
        # problem with the row and a suggestion, not an int() death mid-build.
        try:
            _bscene, _bsong = resolve_battle_bgm_row(b, q)
        except ValueError as e:
            problems.append(str(e))
        else:
            if _bscene < 0 or _bsong < 0:
                problems.append(f"[[battle_bgm]] #{q}: scene and song must be >= 0")
    # [encounter] scene / scenes: a battle-scene NAME is legal (resolve_encounter_scenes), so the only
    # failure left is a name that doesn't resolve -- report it HERE, named, instead of letting it reach the
    # compile. This is the fence: the value either builds or it fails lint. The message carries the FIELD
    # because build_field's own BuildError doesn't ("invalid field project"), so on a campaign build-all
    # an unresolvable name would otherwise not say WHICH member owns it.
    _enc_blk = project.raw.get("encounter")
    if isinstance(_enc_blk, dict):
        # the story-flag switch: ONE of the two gate keys, as on every other gated row
        _validate_gate_exclusive(_enc_blk, f"field {_field_name(project)!r} [encounter]", problems)
        try:
            _pool = resolve_encounter_scenes(_enc_blk)[1]
        except ValueError as e:
            problems.append(f"field {_field_name(project)!r} {e}")
        else:
            if _pool is not None and len(_pool) != 4:
                problems.append(f"field {_field_name(project)!r} [encounter] scenes needs exactly 4 "
                                f"battle scene ids (SetRandomBattles takes 4 slots), got {len(_pool)} "
                                f"-- repeat an id to fill the pool, or use `scene` for a single table")
    bgf = project.field.get("bgs")               # NATIVE custom scene (Moguri/vanilla path): own .bgs + atlas
    if bgf:
        if not project.path(bgf).is_file():
            problems.append(f"[field] bgs (native scene) not found: {bgf}")
        atl = project.field.get("atlas")
        if not atl:
            problems.append('[field] a native scene needs an atlas too -- add  atlas = "atlas.png"')
        elif not project.path(atl).is_file():
            problems.append(f"[field] atlas not found: {atl}")
        if not (wm.get("bgi") or wm.get("obj")):
            problems.append("[field] a native scene needs a [walkmesh] (bgi or obj)")
    mc = project.field.get("mapconfig")              # OPTIONAL, any scene: the donor's 3D-model lighting config
    if mc and not project.path(mc).is_file():
        problems.append(f"[field] mapconfig (lighting) not found: {mc}")
    for layer in project.raw.get("layers", []):
        if "image" not in layer:
            problems.append("[[layers]] entry missing 'image'")
        elif not project.path(layer["image"]).is_file():
            problems.append(f"[[layers]] image not found: {layer['image']}")
    _validate_tile_animations(project, problems)
    problems += _shadow.problems((project.raw.get("player") or {}).get("shadow"), "[player]")
    problems += _player_model_problems(project)
    for i, n in enumerate(project.raw.get("npc", [])):
        if "pos" not in n:
            problems.append(f"[[npc]] {n.get('name', '#' + str(i))!r} has no position -- set "
                            f"pos = [x, z] in the field.toml, or place its marker in the Blender scene.")
        _npc_model = None                                 # (lets a bad shadow.intensity name the census value)
        if "model" in n and n["model"] is not None:
            try:
                _npc_model = resolve_npc_model(n["model"])   # a GEO name must resolve (a raw id passes through)
            except ValueError as e:
                problems.append(f"[[npc]] {n.get('name', '#' + str(i))!r} model: {e}")
        arch = n.get("archetype") or n.get("preset")
        if arch is not None:
            try:
                _archetypes.resolve(arch)                 # a named archetype (or vivi/zidane) must be known
            except ValueError as e:
                problems.append(f"[[npc]] {n.get('name', '#' + str(i))!r} archetype: {e}")
        label = f"[[npc]] {n.get('name', '#' + str(i))!r}"
        fc = n.get("face")
        if fc is not None and not (isinstance(fc, int) and not isinstance(fc, bool) and 0 <= fc <= 255):
            problems.append(f"{label} face {fc!r} must be a raw facing byte 0..255 "
                            f"(0=south 64=west 128=north 192=east)")
        problems += _shadow.problems(n.get("shadow"), label, _npc_model)
        _validate_gate_exclusive(n, label, problems)
        try:                                              # rotating-cast beat window (min inclusive, max exclusive)
            smin, smax = _scenario_window_of(n)
        except (ValueError, KeyError) as e:
            problems.append(f"{label} scenario window: {e}")
            smin = smax = None
        for bound, val in (("scenario_min", smin), ("scenario_max", smax)):
            if val is not None and not (0 <= val <= _startup.SCENARIO_MAX):
                problems.append(f"{label} {bound} must be 0..{_startup.SCENARIO_MAX} (or an area name); got {val}")
        if smin is not None and smax is not None and smin >= smax:
            problems.append(f"{label} scenario_min ({smin}) must be < scenario_max ({smax}) "
                            f"-- the window is half-open [min, max); an empty/inverted window never appears.")
    for gc in project.raw.get("gateway_carry", []):     # #2b: a verbatim story-gated door entry sidecar
        binref = gc.get("bin")
        if not binref:
            problems.append('[[gateway_carry]] needs bin = "<file>" (a verbatim entry sidecar, from import)')
        elif not project.path(binref).is_file():
            problems.append(f"[[gateway_carry]] entry sidecar not found: {binref}")
        rt = gc.get("retarget")
        if rt is not None and not isinstance(rt, dict):
            problems.append("[[gateway_carry]] retarget must be a table { <real id> = <new id> }")
        pcalls = gc.get("player_calls")
        if pcalls:
            # #3: a player-call door's RunScript(player, T) must resolve to a grafted [[player_func]] --
            # a dangling call is the exact walk-up softlock the object-lane dangling-tag validator blocks.
            have = {int(p["donor_tag"]) for p in project.raw.get("player_func", []) if p.get("donor_tag") is not None}
            missing = [t for t in pcalls if int(t) not in have]
            if missing:
                problems.append(f"[[gateway_carry]] {binref}: player_calls {missing} have no matching "
                                f"[[player_func]] (dangling player call -> walk-up softlock). "
                                f"Re-import with --graft-player-funcs, or drop the block.")
    for gw in project.raw.get("gateway", []):
        if "to" not in gw:
            problems.append("[[gateway]] needs a 'to' (destination field id, or \"worldmap\", \"hub\" or \"end\").")
        elif isinstance(gw["to"], str) and gw["to"].strip().lower() != "worldmap":
            problems.append(f"[[gateway]] to = {gw['to']!r} -- a field id (int) or one of the strings "
                            f"\"worldmap\" (the walk-out world-map exit), \"hub\" and \"end\" (back to the hub "
                            f"the story was started at).")
        elif isinstance(gw["to"], bool) or (isinstance(gw["to"], int) and gw["to"] <= 0):
            problems.append(f"[[gateway]] to = {gw['to']!r} is not a field id -- Field(0)/negative "
                            f"never resolves, so walking into this door BLACK-SCREEN softlocks the "
                            f"game (in-game 2026-07-29). Set the real destination id "
                            f"(reference/field-manifest.tsv names the stock fields).")
        elif isinstance(gw["to"], int) and gw["to"] > 32767:
            problems.append(f"[[gateway]] to = {gw['to']} is above 32767, the highest field number the game "
                            f"can load -- no field has that id, so the door would black-screen. Set the real "
                            f"destination id.")
        if str(gw.get("to")).strip().lower() == "worldmap":
            rk = gw.get("region_key", 62)
            if not isinstance(rk, int) or isinstance(rk, bool) or not (1 <= rk <= 255):
                problems.append(f"[[gateway]] region_key {rk!r} must be an int 1..255 (the D8:2 "
                                f"region key; default 62 = the generic-return arm: 9009 + arrive "
                                f"where the player stood. 0/un-cased keys DO NOT WARP -- the "
                                f"cascade's switch default is a bare return).")
            for bad in ("entrance", "ate", "requires_flag", "requires_flag_clear", "later"):
                if bad in gw:
                    problems.append(f"[[gateway]] to=\"worldmap\" does not take '{bad}' (the exit "
                                    f"cascade owns the transition).")
            arr = gw.get("arrive")
            if arr is not None and (not isinstance(arr, (list, tuple)) or len(arr) != 2):
                problems.append("[[gateway]] arrive must be [x, z] world coordinates (the "
                                "deterministic world arrival point).")
            if "world" in gw:                       # a door into a chosen world (a blank world's way in: C31)
                wv = gw["world"]
                if not isinstance(wv, int) or isinstance(wv, bool) or not (9000 <= wv <= 9099):
                    problems.append(f"[[gateway]] world {wv!r} must be a world id, 9000-9012 (the game's own) or "
                                    "9013-9099 (a blank world: ff9mapkit world-blank registers one).")
                if arr is None:
                    problems.append("[[gateway]] world needs arrive = [x, z]: with no position record a blank "
                                    "world puts the party at its default point, which is open sea.")
                if "region_key" in gw:
                    problems.append("[[gateway]] world goes straight to that world: region_key (the exit "
                                    "cascade's key) does not apply.")
        z = gw.get("zone", [])
        if len(z) not in (4, 5):
            problems.append(f"[[gateway]] zone must have 4 or 5 points (got {len(z)})")
        # on-exit story advance: set_scenario / set_flags fire when the player takes this exit
        _validate_story_writes(gw, "[[gateway]]", story_names, problems,
                               scenario_key="set_scenario", flags_key="set_flags")
        # forced-ATE warp-in: ate = true flashes the grey banner WARNING before this exit warps (the faithful
        # grey-ATE trigger -- pair with a plain [cutscene] + then_warp on the destination, which returns you).
        if "ate_mode" in gw and not gw.get("ate"):
            problems.append("[[gateway]] ate_mode is set but ate is not true -- set ate = true to make this "
                            "exit a forced-ATE warp (grey banner warning, then warp), or drop ate_mode.")
        if gw.get("ate"):
            m = gw.get("ate_mode", _cutscene.ATE_DEFAULT_MODE)
            if not isinstance(m, int) or isinstance(m, bool) or not (0 <= m <= 255):
                problems.append(f"[[gateway]] ate_mode {m!r} must be an int 0..255 "
                                f"(6 = grey unskippable ATE banner; ATE 0xD7 mode).")
        if "ate_title" in gw:
            if not gw.get("ate"):
                problems.append("[[gateway]] ate_title is set but ate is not true -- set ate = true (it's the "
                                "title window the forced-ATE warp-in shows), or drop ate_title.")
            elif not isinstance(gw["ate_title"], str) or not gw["ate_title"].strip():
                problems.append("[[gateway]] ate_title must be a non-empty string (the ATE title-window text).")
        if str(gw.get("to")).strip().lower() != "worldmap":   # worldmap already rejects both keys outright above
            _validate_gate_exclusive(gw, "[[gateway]]", problems)
        _validate_gateway_blocked(project, gw, problems)
        _validate_gateway_later(gw, problems)
    # THE PER-FRAME WRITER LAW (roll streams): a roll draws once per EXECUTION of its branch, and the branch
    # is selected while its edge flag is set -- so nothing may rewrite that flag every frame. roll_edge_flags
    # runs a throwaway build: computed lazily, once, and only for a field that has a writer to check.
    _roll_edges_cache: dict = {}

    def _roll_edges() -> dict:
        if "v" not in _roll_edges_cache:
            _roll_edges_cache["v"] = _behaviortoml.roll_edge_flags(project.raw)
        return _roll_edges_cache["v"]

    def _bit_of(v):
        """A flag index from ``[idx, val]`` or a bare ``idx`` -- None for anything else (validate never raises)."""
        v = v[0] if isinstance(v, (list, tuple)) and v else v
        return v if isinstance(v, int) and not isinstance(v, bool) else None

    for ev in project.raw.get("event", []):
        z = ev.get("zone", [])
        if len(z) not in (4, 5):
            problems.append(f"[[event]] zone must have 4 or 5 points (got {len(z)})")
        _validate_gate_exclusive(ev, "[[event]]", problems)
        if not any(k in ev for k in ("message", "give_item", "remove_item", "gil", "set_flag",
                                     "give_folklore", "mask_buttons", "unmask_buttons")):
            problems.append("[[event]] needs at least one action "
                            "(message / give_item / remove_item / gil / set_flag / give_folklore / "
                            "mask_buttons / unmask_buttons)")
        for k in ("mask_buttons", "unmask_buttons"):
            if k in ev:
                try:
                    _movement.button_mask(ev[k])
                except (ValueError, TypeError) as e:
                    problems.append(f"[[event]] {k}: {e}")
        for k in ("give_item", "remove_item"):
            if k in ev:
                try:                                  # the shape first: a bare "236" resolved its "2" and passed
                    _items.resolve(_event.item_pair(ev[k])[0])
                except (ValueError, IndexError, TypeError) as e:
                    problems.append(f"[[event]] {k}: {e}")
        if "give_item" in ev:
            try:
                _n = _event_item_count(ev)
            except (TypeError, ValueError):
                problems.append("[[event]] give_item's count must be a whole number")
            else:
                if not 1 <= _n <= _CHEST_ITEM_CAP:
                    problems.append(f"[[event]] give_item gives {_n} -- give 1 to {_CHEST_ITEM_CAP}: the bag holds "
                                    f"{_CHEST_ITEM_CAP} of an item and drops the rest")
        if "give_folklore" in ev:
            from .content import folklore as _folklore
            try:
                _folklore.resolve(ev["give_folklore"], project.raw.get("folklore", []))
            except (ValueError, TypeError) as e:
                problems.append(f"[[event]] give_folklore: {e}")
        for k in ("received", "require_space"):
            if ev.get(k) and "give_item" not in ev:
                problems.append(f"[[event]] {k} only applies with a give_item (it's an item-chest nicety)")
        trig = ev.get("trigger")
        if trig is not None and trig not in ("walk", "action"):
            problems.append(f"[[event]] trigger {trig!r} must be \"walk\" (tread, the default) or "
                            f"\"action\" (press-to-fire, edge-triggered -- the repeatable sign)")
        if trig == "action" and ev.get("once", True) is False and any(
                k in ev for k in ("give_item", "gil")):
            problems.append("[[event]] trigger=\"action\" with once=false and a give_item/gil reward "
                            "is an infinite item/gil faucet (every press pays out) -- set once=true, "
                            "or drop the reward from a repeatable sign")
        if trig in (None, "walk"):
            # the build keys the tread's latch on TRUTHINESS (`if ev.get("once", True)`), so `once = 0` is an
            # unlatched tread too -- test it the same way, never `is False`
            _set_bit = _bit_of(ev.get("set_flag")) if not ev.get("once", True) else None
            _latch_bit = _bit_of(ev.get("flag")) if ev.get("once", True) else None
            if _set_bit is not None and _set_bit in _roll_edges():
                problems.append(f"[[event]] a walk tread with once = false re-fires every frame while the player "
                                f"stands in it -- it writes roll edge flag {_roll_edges()[_set_bit]!r} (bit "
                                f"{_set_bit}) every frame, so the roll would draw once per TICK; use trigger = "
                                f"\"action\" (a press) or once = true")
            if _latch_bit is not None and _latch_bit in _roll_edges():
                problems.append(f"[[event]] a walk tread's once-latch flag {_latch_bit} is roll edge flag "
                                f"{_roll_edges()[_latch_bit]!r} -- the roll's clear RE-ARMS the tread, so it "
                                f"re-fires every frame the player stands in it and the roll draws once per TICK; "
                                f"drop `flag` (the build allocates a private latch) or use trigger = \"action\"")
        if ev.get("bubble") and trig != "action":
            problems.append("[[event]] bubble (the \"!\" press prompt) needs trigger = \"action\" -- "
                            "a walk event's tread slot IS its trigger, there is no press to prompt for")
    from .content import chest as _chest
    for k, ch in enumerate(project.raw.get("chest", [])):
        _validate_gate_exclusive(ch, f"[[chest]] #{k}", problems)
        problems += _shadow.problems(ch.get("shadow"), f"[[chest]] #{k}")
        if len(ch.get("pos", []) or []) < 2:
            problems.append(f"[[chest]] #{k} needs a pos = [x, z] (where the chest sits)")
        if ("item" in ch) == ("gil" in ch):
            problems.append(f"[[chest]] #{k} needs exactly one of item = ... or gil = ...")
        if "item" in ch:
            try:
                _items.resolve(ch["item"][0] if isinstance(ch["item"], list) else ch["item"])
            except (ValueError, IndexError, TypeError) as e:
                problems.append(f"[[chest]] #{k} item: {e}")
            try:
                _n = _chest_item_count(ch)
            except (TypeError, ValueError):
                problems.append(f"[[chest]] #{k} count must be a whole number")
            else:
                if not 1 <= _n <= _CHEST_ITEM_CAP:
                    problems.append(f"[[chest]] #{k} holds {_n} -- a chest holds 1 to {_CHEST_ITEM_CAP}: the bag "
                                    f"holds {_CHEST_ITEM_CAP} of an item, so it could never be opened")
        if "gil" in ch:
            try:
                _gil = int(ch["gil"])
            except (TypeError, ValueError):
                problems.append(f"[[chest]] #{k} gil must be an integer")
            else:
                if not (0 <= _gil <= 0xFFFF):
                    problems.append(
                        f"[[chest]] #{k} gil {_gil} is out of range -- the \"Received X gil!\" popup binds the "
                        f"amount through SetTextVariable, a 16-bit slot (0..65535); a bigger amount would add "
                        f"the right total but the popup would show the wrong (wrapped) number. Split it "
                        f"across multiple chests instead.")
        if "model" in ch:                              # the F0..F3 variant (or a raw TBX id) must be known
            try:
                _chest.resolve_chest_variant(ch["model"])
            except ValueError as e:
                problems.append(f"[[chest]] #{k} model: {e}")
        # THE OPENED-FLAG IS A STORED NUMBER, NEVER ONE WORKED OUT AT BUILD TIME. An automatic once-flag is
        # counted off the row order, so it moves when a row is added or removed -- and in a saved game the
        # wrong chest would then read as looted. A chest's flag is therefore written in its row: by the
        # Workspace when it adds the chest (flags.pick_free_flag), or by hand. What the build owes it is that
        # the number is SAFE: in the custom band, and not inside a region the kit keeps for itself (the plain
        # band test let 14900 = compiled behavior state and 16260 = the co-op cells through, while the same
        # number typed into a [[flag]] row was refused). (`flag` is resolved name->int at load, so by here it
        # is an int or absent.)
        _flag = ch.get("flag")
        if _flag is None:
            _free = _suggest_free_flag(project)
            problems.append(
                f"[[chest]] #{k} needs a flag -- the save bit that records it as looted"
                + (f" (e.g. flag = {_free}, which nothing else in this field uses)" if _free else "")
                + ". Any free index in the safe band works, or a [[flag]] name; the Workspace fills one in "
                  "when it adds a chest. The build does not pick it: a number worked out from the row order "
                  "moves when a chest is added or removed, and a saved game would then open the wrong chest.")
        elif isinstance(_flag, int) and not isinstance(_flag, bool) and not (
                _flags.FIRST_SAFE_FLAG <= _flag < _flags.CHOICE_SCRATCH_FLOOR):
            problems.append(
                f"[[chest]] #{k} flag {_flag} is outside the safe custom band [{_flags.FIRST_SAFE_FLAG}, "
                f"{_flags.SAFE_CUSTOM_END}) -- pick an index there (or a named [[flag]]) so it can't "
                f"collide with FF9's Mognet locks ([{_flags.MOGNET_LOCK_LO}, {_flags.MOGNET_LOCK_HI}]) or other state.")
        elif isinstance(_flag, int) and not isinstance(_flag, bool) and _flags.is_reserved(_flag):
            _r = _flags.bit_region(_flag)
            problems.append(
                f"[[chest]] #{k} flag {_flag} is inside '{_r.name}' ({_r.lo}-{_r.hi}), a region the kit keeps "
                f"for itself -- {_r.meaning.split('.')[0]}. A chest's bit there is overwritten by that owner, "
                f"or overwrites it. Pick a free index below {_flags.KIT_STANDING_FLOOR}.")
    for k, p in enumerate(project.raw.get("prop", [])):
        _plabel = f"[[prop]] {p.get('prop', p.get('name', '#' + str(k)))!r}"
        _validate_gate_exclusive(p, _plabel, problems)
        problems += _shadow.problems(p.get("shadow"), _plabel)
        if p.get("attach_to") is not None and p.get("shadow") not in (None, False):
            # a HELD item never casts (content.shadow): stock disables 139 of its 140 held objects, and the
            # engine takes an attached object's quad height from its bone-local offset (GetShadowCurrentPos)
            problems.append(f"{_plabel} shadow: a held prop (attach_to) casts no shadow -- stock disables it "
                            f"on its held items, and the engine mis-places a held item's blob; drop the key")
    for k, co in enumerate(project.raw.get("coop", [])):
        _validate_gate_exclusive(co, f"[[coop]] gate {co.get('name', '#' + str(k))!r}", problems)
        _co_bit = _bit_of(co.get("set_flag")) if isinstance(co, dict) else None
        if _co_bit is not None and _co_bit in _roll_edges():
            problems.append(f"[[coop]] gate {co.get('name', '#' + str(k))!r} writes roll edge flag "
                            f"{_roll_edges()[_co_bit]!r} (bit {_co_bit}) -- a gate is polled every frame "
                            f"(mode = \"hold\" rewrites its level each frame; mode = \"once\" latches ON the flag, "
                            f"so the roll's clear re-arms it), so the roll would draw once per TICK while the "
                            f"plate is held; raise the edge from a press ([[event]] trigger = \"action\", a "
                            f"[[choice]] row) instead")
    # [start_inventory] / [[equipment]] -- new-game starting state (mod-global CSV deltas on the entry field)
    si = project.raw.get("start_inventory")
    if si is not None:
        items_list = si.get("items") if isinstance(si, dict) else None
        if not isinstance(items_list, list) or not items_list:
            problems.append('[start_inventory] needs items = [["Potion", 10], ...] (the full starting bag)')
        else:
            for it in items_list:
                try:
                    _items.resolve(it[0] if isinstance(it, (list, tuple)) else it)
                except (ValueError, IndexError, TypeError) as e:
                    problems.append(f"[start_inventory] item: {e}")
    if project.raw.get("equipment"):
        from .content import equipment as _eqp
        for q, eq in enumerate(project.raw["equipment"]):
            if not isinstance(eq, dict):
                problems.append(f"[[equipment]] #{q} must be a table (character = \"steiner\", weapon = ...)")
                continue
            try:
                _eqp.resolve_set_id(eq.get("character"))
            except (ValueError, TypeError) as e:
                problems.append(f"[[equipment]] #{q}: {e}")
            for slot in _eqp.SLOTS:
                if slot in eq and str(eq[slot]).strip().lower() not in ("", "none", "-1"):
                    try:
                        _items.resolve(eq[slot])
                    except (ValueError, TypeError) as e:
                        problems.append(f"[[equipment]] #{q} {slot}: {e}")
    # [[battle_action]] / [[status]] -- mod-global CSV-delta rebalancing (structural lint; name->id + value
    # resolution happens at build, which has the install to read the base row).
    if project.raw.get("battle_action") or project.raw.get("status"):
        from .battle import actiondelta as _adelta
        for q, ba in enumerate(project.raw.get("battle_action", [])):
            problems += [f"[[battle_action]] #{q}: {p}" for p in _adelta.validate_entry(ba, kind="battle_action")]
        for q, st in enumerate(project.raw.get("status", [])):
            problems += [f"[[status]] #{q}: {p}" for p in _adelta.validate_entry(st, kind="status")]
    if project.raw.get("status_set"):                                # [[status_set]] -> StatusSets.csv (the bundles
        from .battle import actiondelta as _adelta                   # status_index points at; offline, no base read)
        problems += [f"[[status_set]]: {p}" for p in _adelta.validate_status_sets(project.raw.get("status_set"))]
    if project.raw.get("magic_sword_set"):                           # [[magic_sword_set]] -> MagicSwordSets.csv
        from .battle import actiondelta as _adelta                   # (combo unlocks; offline, no base read)
        problems += [f"[[magic_sword_set]]: {p}"
                     for p in _adelta.validate_magic_sword_sets(project.raw.get("magic_sword_set"))]
    # [[battle_patch]] / [[battle_enemy]] / [[battle_attack]] -- the BattlePatch.txt by-name enemy/attack/scene
    # tuner (structural + range/encoder/selector checks; all install-free since names/ids are the author's).
    if project.raw.get("battle_patch") or project.raw.get("battle_enemy") or project.raw.get("battle_attack"):
        from .battle import battlepatch as _bp
        problems += _bp.validate_blocks(project.raw.get("battle_patch", []),
                                        project.raw.get("battle_enemy", []),
                                        project.raw.get("battle_attack", []))
    # [[character]] / [[leveling]] / [[ability_gem]] -- player-side balance CSV deltas (structural + range;
    # name->id + base-row read happen at build, which has the install). BaseStats/AbilityGems per-id partial;
    # Leveling whole-file (99 rows).
    def _aslist(v):
        return v if isinstance(v, list) else [v]                       # never traceback on a malformed block
    if project.raw.get("character") or project.raw.get("leveling") or project.raw.get("ability_gem"):
        from .battle import characterdelta as _cdelta
        for q, c in enumerate(_aslist(project.raw.get("character", []))):
            problems += [f"[[character]] #{q}: {p}" for p in _cdelta.validate_character(c)]
        for q, lv in enumerate(_aslist(project.raw.get("leveling", []))):
            problems += [f"[[leveling]] #{q}: {p}" for p in _cdelta.validate_leveling(lv)]
        for q, ag in enumerate(_aslist(project.raw.get("ability_gem", []))):
            problems += [f"[[ability_gem]] #{q}: {p}" for p in _cdelta.validate_ability_gem(ag)]
    if project.raw.get("character_param") or project.raw.get("command_set"):
        from .battle import characterdelta as _cdelta
        for q, cp in enumerate(_aslist(project.raw.get("character_param", []))):
            problems += [f"[[character_param]] #{q}: {p}" for p in _cdelta.validate_character_param(cp)]
        for q, cs in enumerate(_aslist(project.raw.get("command_set", []))):
            problems += [f"[[command_set]] #{q}: {p}" for p in _cdelta.validate_command_set(cs)]
    if project.raw.get("learn"):
        from .battle import characterdelta as _cdelta
        for q, ln in enumerate(project.raw.get("learn") if isinstance(project.raw.get("learn"), list)
                               else [project.raw.get("learn")]):
            problems += [f"[[learn]] #{q}: {p}" for p in _cdelta.validate_learn(ln)]
    if project.raw.get("ability_feature"):                        # [[ability_feature]] -> AbilityFeatures.txt (the
        from .battle import abilityfeatures as _af                # ability-effect DSL; structural -- AA-by-name id
        problems += _af.validate_blocks(project.raw.get("ability_feature", []))   # resolution defers to build)
    for la in project.raw.get("ladder", []):
        extra = sorted(set(la) - _LADDER_KEYS)
        if extra:                                    # THE EXPLICIT DISCRIMINANT: refuse, never fall through
            for k in extra:
                near = _difflib.get_close_matches(k, sorted(_LADDER_KEYS), n=1, cutoff=0.6)
                problems.append(f"[[ladder]] unknown key {k!r}" + (f" (did you mean {near[0]!r}?)" if near else "")
                                + " -- a ladder's keys select its mechanism (navigable / top+bottom / zone+climb"
                                " / zone+to), so an unknown one is refused rather than silently picking another")
            continue
        if la.get("navigable"):                      # NAVIGABLE (FF9's real ladder mechanism, recreated)
            rungs = la.get("rungs")
            if rungs is not None:                    # MULTI-RUNG (bent vine): rungs replace bottom/top
                if not (isinstance(rungs, (list, tuple)) and len(rungs) >= 2
                        and all(isinstance(p, (list, tuple)) and len(p) == 3 for p in rungs)):
                    problems.append("[[ladder]] navigable: rungs must be >=2 world points [x, z, y] (bottom..top)")
                elif rungs[0][2] == rungs[-1][2]:
                    problems.append("[[ladder]] navigable: rungs top and bottom must differ in height (y)")
            else:
                for k in ("bottom", "top"):
                    v = la.get(k)
                    if not (isinstance(v, (list, tuple)) and len(v) == 3):
                        problems.append(f"[[ladder]] navigable: {k} must be [x, z, y] (a world point WITH height)")
                b, t = la.get("bottom"), la.get("top")
                if (isinstance(b, (list, tuple)) and len(b) == 3
                        and isinstance(t, (list, tuple)) and len(t) == 3 and b[2] == t[2]):
                    problems.append("[[ladder]] navigable: top and bottom must differ in height (y)")
            z = la.get("zone")
            if z is not None and len(z) not in (3, 4, 5):
                problems.append(f"[[ladder]] navigable: zone (optional) must have 3-5 points, got {len(z)}")
            ta = la.get("top_action", "floor")
            if ta not in ("floor", "field", "worldmap"):
                problems.append(f"[[ladder]] navigable: top_action must be floor/field/worldmap, got {ta!r}")
            if ta == "field" and "top_field" not in la:
                problems.append('[[ladder]] navigable: top_action="field" needs top_field (the destination field id)')
            elif ta == "field" and not isinstance(la["top_field"], int):
                problems.append(f"[[ladder]] navigable: top_field = {la['top_field']!r} must be a field id (int)")
            if ta == "field" and la.get("top_field") == project.raw.get("field", {}).get("id"):
                problems.append('[[ladder]] navigable: top_field cannot be this field\'s own id -- a self-loop '
                                'Field() is a no-op (it falls through to TerminateEntry and crashes). Warp to a DIFFERENT field.')
            if ta == "worldmap" and "top_worldmap" not in la:
                problems.append('[[ladder]] navigable: top_action="worldmap" needs top_worldmap (the world-map entry)')
            continue
        if "top" in la or "bottom" in la:           # EMULATED BIDIRECTIONAL (from-scratch, no real climb)
            for k in ("top", "bottom"):
                v = la.get(k)
                if not (isinstance(v, (list, tuple)) and len(v) in (2, 3)):
                    problems.append(f"[[ladder]] {k} must be [x, z] (or [x, z, y]) for a bidirectional "
                                    "ladder (a trigger zone + landing point at each end)")
            continue
        if "arc_from" in la or "arc_to" in la:      # RETIRED 2026-07-17 (never in FORMAT.md, zero users found)
            problems.append("[[ladder]] arc_from/arc_to was retired: use navigable=true with bottom/top "
                            "(FF9's real held-d-pad climb) or top/bottom with a height "
                            "(the animated bidirectional hop-arc)")
            continue
        z = la.get("zone", [])
        if len(z) not in (3, 4, 5):
            problems.append(f"[[ladder]] zone must have 3-5 points (the base trigger), got {len(z)}")
        climb = la.get("climb")
        if climb:                                   # FAITHFUL: a real ladder's climb (from import)
            if not project.path(climb).is_file():
                problems.append(f"[[ladder]] climb function file not found: {climb}")
        else:                                       # EMULATED one-way: teleport/hop to a destination
            t = la.get("to", [])
            if not (isinstance(t, (list, tuple)) and len(t) in (2, 3)):
                problems.append('[[ladder]] needs to = [x, z] (one-way), or top=+bottom= (bidirectional), '
                                'or climb = "<file>" (a real ladder\'s climb, from import)')
    for jp in project.raw.get("jump", []):              # navigable ledge/gap jumps (Ice Cavern style)
        z = jp.get("zone", [])
        if not isinstance(z, (list, tuple)) or len(z) not in (3, 4, 5):   # a scalar zone would len()-crash the lint
            problems.append(f"[[jump]] zone must have 3-5 points (the take-off trigger), got {_zone_desc(z)}")
        jb, jto = jp.get("jump"), jp.get("to")
        if (jb is None) == (jto is None):
            problems.append('[[jump]] needs exactly one of jump = "<file>" (a real arc, from '
                            '`ff9mapkit import`) or to = [x, z(, y)] (a generated from-scratch arc)')
        elif jb is not None and not project.path(jb).is_file():
            problems.append(f"[[jump]] arc file not found: {jb}")
        elif jto is not None:
            hops = [list(p) for p in jp.get("via", [])] + [jto]
            for pt in hops:
                if not (isinstance(pt, (list, tuple)) and len(pt) in (2, 3)
                        and all(isinstance(c, (int, float)) for c in pt)):
                    problems.append(f"[[jump]] to/via points must be [x, z] or [x, z, y], got {pt!r}")
            st = jp.get("steps", _jump.JUMP_STEPS_DEFAULT)
            st_list = list(st) if isinstance(st, (list, tuple)) else [st]
            if isinstance(st, (list, tuple)) and len(st_list) != len(hops):
                problems.append(f"[[jump]] steps list has {len(st_list)} entries for {len(hops)} hop(s)")
            for s in st_list:
                if not (isinstance(s, int) and 1 <= s <= 255):
                    problems.append(f"[[jump]] steps must be 1-255 frames per hop, got {s!r}")
        trig = jp.get("trigger", "action")
        if trig not in ("action", "tread"):
            problems.append(f'[[jump]] trigger must be "action" (press) or "tread" (auto), got {trig!r}')
    for pf in project.raw.get("platform", []):          # carry platforms (Pandemonium-elevator ride)
        entry_mode = bool(pf.get("entry"))              # entry=true: on-arrival rise (no zone, just rise)
        land = pf.get("land")
        rise = pf.get("rise")
        if entry_mode:
            if not (isinstance(rise, int) and rise != 0):
                problems.append(f"[[platform]] entry = true needs rise = <units> (the shaft depth below the floor, nonzero), got rise={rise!r}")
            if not (isinstance(land, (list, tuple)) and len(land) == 3):
                problems.append(f"[[platform]] entry = true needs land = [x, z, y] (the let-off floor you ride up TO), got {land!r}")
        else:
            z = pf.get("zone", [])
            if not isinstance(z, (list, tuple)) or len(z) not in (3, 4, 5):   # a scalar zone would len()-crash the lint
                problems.append(f"[[platform]] zone must have 3-5 points (the boarding trigger), got {_zone_desc(z)}")
            if land is not None:
                if not (isinstance(land, (list, tuple)) and len(land) in (2, 3)):
                    problems.append(f"[[platform]] land must be [x, z] or [x, z, y] (the landing floor), got {land!r}")
            elif not (isinstance(rise, int) and rise != 0):
                problems.append(f"[[platform]] needs land = [x, z, y] (ride to a floor) OR rise = <units> (nonzero), got rise={rise!r}")
        dur = pf.get("duration", _platform.DEFAULT_DURATION)
        if not (isinstance(dur, int) and dur > 0):
            problems.append(f"[[platform]] duration must be a positive integer (ride frames), got {dur!r}")
        trig = pf.get("trigger", "action")
        if trig not in ("action", "tread"):
            problems.append(f'[[platform]] trigger must be "action" (press) or "tread" (auto), got {trig!r}')
        wt = pf.get("warp_to")
        if wt is not None and not isinstance(wt, int):
            problems.append(f"[[platform]] warp_to must be a field id (int) if set, got {wt!r}")
        if pf.get("prop") is not None and pf.get("model") is not None:
            problems.append('[[platform]] takes prop = "<archetype>" OR model = "<id/GEO name>", not both')
        mo = pf.get("model_offset", 0)
        if not isinstance(mo, int) or mo < 0:
            problems.append(f"[[platform]] model_offset must be a non-negative integer (world units the "
                            f"model's origin sits below the player's feet), got {mo!r}")
        mp = pf.get("model_pos")
        if mp is not None and not (isinstance(mp, (list, tuple)) and len(mp) in (2, 3)
                                   and all(isinstance(c, (int, float)) for c in mp)):
            problems.append(f"[[platform]] model_pos must be [x, z] or [x, z, y] (the model's rest spot), got {mp!r}")
        if mp is not None and pf.get("prop") is None and pf.get("model") is None:
            problems.append("[[platform]] model_pos/model_offset need a prop = or model = to place")
    _n_pmodels = sum(1 for pf in project.raw.get("platform", [])
                     if pf.get("prop") is not None or pf.get("model") is not None)
    if _n_pmodels > _platform.PLATFORM_MAX_PER_FIELD:
        problems.append(f"[[platform]] at most {_platform.PLATFORM_MAX_PER_FIELD} visible-model platforms "
                        f"per field (the reserved ride-bit band), got {_n_pmodels}")
    su = project.raw.get("startup")                     # story-state presets ([startup]: assert the beat)
    if su is not None:
        if not isinstance(su, dict):
            problems.append("[startup] must be a table (scenario = N|\"area\", flags = [{flag, value}], "
                            "words = [{byte, value}] (16-bit), and/or bytes = [{byte, value}] (single byte))")
        else:
            _validate_story_writes(su, "[startup]", story_names, problems, words_key="words", bytes_key="bytes",
                                   markers_key="reveal_markers")
    oe = project.raw.get("on_entry")                     # field-load beats ([[on_entry]]: gated, once)
    if oe is not None:
        try:                                             # so `levels` can name a [[playable]] custom character
            _oe_reg = _playable.registry(_playable.parse_all(project.raw.get("playable")))
        except _playable.PlayableError:
            _oe_reg = None                               # the [[playable]] check below reports the problem
        _validate_on_entry(oe, story_names, problems, _oe_reg)
    play_reg = {}                                        # 13th+ character definition ([[playable]])
    if project.raw.get("playable") is not None:
        _pl = project.raw.get("playable")
        for q, pb in enumerate(_pl if isinstance(_pl, list) else [_pl]):
            problems += [f"[[playable]] #{q}: {p}" for p in _playable.validate_playable(pb)]
        try:                                             # a registry so [party] can add a custom char by name
            play_reg = _playable.registry(_playable.parse_all(_pl))
        except _playable.PlayableError:
            pass                                         # the per-block errors above already report the problem
    pty = project.raw.get("party")                       # party membership ([party]: add/remove members)
    if pty is not None:
        _validate_party(pty, problems, play_reg)
    dif = project.raw.get("difficulty")                  # [difficulty]: enemy scaling via the Overload hub
    if dif is not None:
        from .battle import difficulty as _difficulty
        try:
            _difficulty.parse_table(dif, name_map=story_names)
        except _difficulty.DifficultyError as e:
            problems.append(str(e))
    reb = project.raw.get("rebalance")                    # [rebalance]: HP-damage multiplier via the Overload hub
    if reb is not None:
        from .battle import rebalance as _rebalance
        try:
            _rebalance.parse_table(reb, name_map=story_names)
        except _rebalance.RebalanceError as e:
            problems.append(str(e))
    dr = project.raw.get("deathrules")                    # [deathrules]: game-over rules via the Overload hub
    if dr is not None:
        from .battle import deathrules as _deathrules
        try:
            _deathrules.parse_table(dr, name_map=story_names)
        except _deathrules.DeathRulesError as e:
            problems.append(str(e))
    lh = project.raw.get("lowhp")                         # [lowhp]: LowHP threshold via the Overload hub
    if lh is not None:
        from .battle import lowhp as _lowhp
        try:
            _lowhp.parse_table(lh, name_map=story_names)
        except _lowhp.LowHPError as e:
            problems.append(str(e))
    # Each barrel_pop save point needs its OWN transient rendezvous pair (MAP state byte + handshake bit);
    # the kit reserves a small band, so refuse past it rather than wrap into a neighbouring reserved var.
    _n_barrel = sum(1 for sp in project.raw.get("savepoint", [])
                    if sp.get("reveal_style") == "barrel_pop")
    if _n_barrel > _savepoint.REVEAL_MAX_PER_FIELD:
        problems.append(f'{_n_barrel} [[savepoint]] blocks set reveal_style = "barrel_pop", but the kit '
                        f"reserves only {_savepoint.REVEAL_MAX_PER_FIELD} reveal rendezvous var pairs per "
                        f"field (each cask/moogle pair needs its own transient MAP state byte + reopen "
                        f"flag, or they cross-talk) -- split them across fields")
    # a save MOOGLE's menu is a cycle on a transient MAP bit of its own (MAP.Bit[336 + its row index]); the
    # band holds MENU_REOPEN_MAX of them, so a moogle save point past that row has no bit to loop on
    _sps = project.raw.get("savepoint", [])
    _late = [k for k, sp in enumerate(_sps if isinstance(_sps, list) else [])
             if isinstance(sp, dict) and sp.get("moogle", True) and sp.get("dialogue", True)
             and k >= _savepoint.MENU_REOPEN_MAX]
    if _late:
        problems.append(f"[[savepoint]] #{_late[0]}: a field holds at most {_savepoint.MENU_REOPEN_MAX} save "
                        f"points before a save MOOGLE's (each moogle's menu loops on its own transient bit, "
                        f"MAP.Bit[{_savepoint.MENU_REOPEN_BIT}+row]) -- move this one to another field, or put "
                        f"the moogle-less ones (`moogle = false`) last")
    for sp in project.raw.get("savepoint", []):         # synthesized save point (press -> Menu(4,0))
        problems += _shadow.problems(sp.get("shadow"), "[[savepoint]]")
        z = sp.get("zone", [])
        if not isinstance(z, (list, tuple)) or len(z) not in (4, 5):     # a scalar zone would len()-crash the lint
            problems.append(f"[[savepoint]] zone must have 4 or 5 points (the press area), got {_zone_desc(z)}")
        p = sp.get("pos")
        if p is not None and (not isinstance(p, (list, tuple)) or len(p) != 2):
            problems.append(f"[[savepoint]] pos must be [x, z] (the visible moogle's spot), got {p!r}")
        # An unknown or mistyped key used to be silently ignored -- `moggle = false` or `dialog = false`
        # would build a save point that behaves nothing like the author asked for, with no diagnostic.
        _reveal_keys = {"reveal_style", "reveal_from", "reveal_height",
                       "reveal_steps", "reveal_sfx", "reveal_container"}
        _sp_keys = {"zone", "pos", "moogle", "bubble", "dialogue", "latch", "prompt", "confirm",
                    "save_row", "cancel_row", "yes_row", "no_row", "speaker", "tail", "mognet",
                    "tent", "tent_row", "tent_prompt", "tent_yes", "tent_no", "no_tent",
                    "shop", "shop_row", "party", "party_row", "party_min", "party_locked",
                    "act", "act_text", "act_hop_to", "menu_pos", "shadow", "home", *_reveal_keys}
        for k in sorted(set(sp) - _sp_keys):
            problems.append(f"[[savepoint]] unknown key {k!r} -- expected one of {', '.join(sorted(_sp_keys))}")
        for k in ("moogle", "bubble", "dialogue", "latch", "tent", "party", "act", "home"):
            if k in sp and not isinstance(sp[k], bool):
                problems.append(f"[[savepoint]] {k} must be true or false, got {sp[k]!r}")
        for k in ("prompt", "confirm", "save_row", "cancel_row", "yes_row", "no_row", "speaker",
                  "tent_row", "tent_prompt", "tent_yes", "tent_no", "no_tent", "shop_row", "party_row",
                  "act_text"):
            if k in sp and not isinstance(sp[k], str):
                problems.append(f"[[savepoint]] {k} must be a string, got {sp[k]!r}")
        # the act rides the moogle's talk body (choreography needs an actor); an explicit act with no
        # moogle -- or with dialogue off (the act fires on the confirmed Yes) -- is a contradiction
        if sp.get("act") and not sp.get("moogle", True):
            problems.append("[[savepoint]] act = true needs the moogle (the act is its choreography); "
                            "remove `moogle = false` or the act")
        if sp.get("act") and not sp.get("dialogue", True):
            problems.append("[[savepoint]] act = true needs dialogue (the act plays on the confirmed "
                            "Yes); remove `dialogue = false` or the act")
        mp = sp.get("menu_pos")
        if mp is not None and not (mp == "stock" or mp is False or mp in ("none", "off")
                                   or (isinstance(mp, (list, tuple)) and len(mp) == 2
                                       and all(isinstance(v, int) and not isinstance(v, bool) for v in mp))):
            problems.append(f'[[savepoint]] menu_pos must be "stock" (the default -- FF9\'s own '
                            f"moogle-menu placement), [x, y], or false to let the engine place the "
                            f"window, got {mp!r}")
        ht = sp.get("act_hop_to")
        if ht is not None and (not isinstance(ht, (list, tuple)) or len(ht) not in (2, 3)
                               or not all(isinstance(v, int) and not isinstance(v, bool) for v in ht)):
            problems.append(f"[[savepoint]] act_hop_to must be [x, z] or [x, z, y] (the hop's landing "
                            f"spot, world units), got {ht!r}")
        # the moogle's pre-interaction REVEAL (docs/SAVEPOINT.md "The cask reveal"). `reveal_style`
        # defaults to "instant" (today's behaviour, unchanged); every `reveal_*` key is a no-op -- and
        # therefore a lint ERROR, not a silent drop -- unless `reveal_style = "barrel_pop"` is also set.
        rs = sp.get("reveal_style")
        if rs is not None and rs not in _savepoint.REVEAL_STYLES:
            problems.append(f"[[savepoint]] reveal_style must be one of {sorted(_savepoint.REVEAL_STYLES)}, "
                            f"got {rs!r}")
        elif rs != "barrel_pop":
            stray = sorted(k for k in (_reveal_keys - {"reveal_style"}) if k in sp)
            if stray:
                problems.append(f"[[savepoint]] {', '.join(stray)} set but reveal_style is not "
                                f'"barrel_pop" (reveal_* keys are no-ops otherwise) -- set '
                                f'reveal_style = "barrel_pop" or remove them')
        else:
            # NOTE: there is deliberately NO required landing coordinate. The donor's pop is a VERTICAL
            # hop onto the container (field 407: cask at x/z, landing the same x/z raised 360), so the
            # destination is derived, not authored. An earlier pass made a hand-placed `reveal_jump_to`
            # mandatory, which was both wrong and unauthorable.
            if not sp.get("moogle", True):
                problems.append('[[savepoint]] reveal_style = "barrel_pop" needs the moogle (it IS the '
                                "barrel moogle); remove `moogle = false` or the reveal_style")
            if not sp.get("dialogue", True):
                # `dialogue = false` drops the dispatch to the bare save_dispatch() shape, which has no
                # menu to cycle -- and the reveal's whole point IS the menu cycle (pop -> menu -> save or
                # cancel -> stow). Left unchecked this passed validate() and then crashed the build in
                # reveal_menu_cycle's tail guard.
                problems.append('[[savepoint]] reveal_style = "barrel_pop" needs the dialogue flow: the '
                                "reveal is the menu cycle (pop, menu, then save-and-reopen or "
                                "cancel-and-stow). Remove `dialogue = false` or the reveal_style")
            if sp.get("act", True) and sp.get("dialogue", True) and "act_hop_to" not in sp:
                # THIS is where a hand-placed coordinate genuinely belongs (unlike the pop, which is
                # vertical and derived). The donor performs the save on the FLOOR: it leaps off the cask
                # to a ground spot, opens the book there, and leaps back up. Without a spot the act would
                # play on top of the container -- and the act's own SetPathing(1) then drops the moogle
                # off its perch mid-flourish. Refuse rather than ship that.
                problems.append('[[savepoint]] reveal_style = "barrel_pop" with the act needs act_hop_to '
                                "-- the ground spot the moogle leaps to for the save (it performs the "
                                "flourish on the floor, then hops back onto the container). Give [x, z] "
                                "clear of the container; the height is taken from reveal_from")
            v = sp.get("reveal_from")
            if v is not None and (not isinstance(v, (list, tuple)) or len(v) not in (2, 3)
                                  or not all(isinstance(x, int) and not isinstance(x, bool) for x in v)):
                problems.append(f"[[savepoint]] reveal_from must be [x, z] or [x, z, y] (the container's own spot), got {v!r}")
            h = sp.get("reveal_height")
            if h is not None and (not isinstance(h, int) or isinstance(h, bool) or h <= 0):
                problems.append(f"[[savepoint]] reveal_height must be a positive integer (how far above the container the moogle stands; the donor cask is 360), got {h!r}")
            if "reveal_steps" in sp and (not isinstance(sp["reveal_steps"], int)
                                        or isinstance(sp["reveal_steps"], bool)):
                problems.append(f"[[savepoint]] reveal_steps must be an integer, got {sp['reveal_steps']!r}")
            if "reveal_sfx" in sp:
                sfx = sp["reveal_sfx"]
                if not (sfx is False or (isinstance(sfx, int) and not isinstance(sfx, bool))):
                    problems.append(f"[[savepoint]] reveal_sfx must be an integer sound id or false, "
                                    f"got {sfx!r}")
            if "reveal_container" in sp and not isinstance(sp["reveal_container"], bool):
                problems.append(f"[[savepoint]] reveal_container must be true or false, "
                                f"got {sp['reveal_container']!r}")
        # the extra menu rows (docs/SAVEPOINT.md). A row only appears when its feature is configured,
        # so a mistyped `tent`/`party` would silently drop the row -- hence the type checks above.
        if sp.get("shop") is not None:
            sid = sp["shop"]
            if not isinstance(sid, int) or isinstance(sid, bool) or not 0 <= sid <= _shop.MAX_SHOP_ID:
                problems.append(f"[[savepoint]] shop must be a shop id 0..{_shop.MAX_SHOP_ID} (the Menu "
                                f"sub-id the Mogshop row opens), got {sid!r}")
            elif not any(int(x.get("id", -1)) == sid for x in project.raw.get("shop", [])):
                problems.append(f"[[savepoint]] shop = {sid} has no [[shop]] with that id in this field -- "
                                f"the Mogshop row would open an inventory the mod never ships")
        for k in ("party_min", "party_locked"):
            if k in sp and (not isinstance(sp[k], int) or isinstance(sp[k], bool)):
                problems.append(f"[[savepoint]] {k} must be an integer, got {sp[k]!r}")
        if "party_min" in sp and not 0 <= sp.get("party_min", 0) <= 4:
            problems.append(f"[[savepoint]] party_min must be 0..4 (the minimum party size), "
                            f"got {sp['party_min']!r}")
        problems.extend(_validate_savepoint_mognet(project, sp))
    problems.extend(_validate_beds(project))               # [[bed]]: a free (or paid) full rest
    for i, sh in enumerate(project.raw.get("shop", [])):   # custom shop ([[shop]]: inventory CSV + opener)
        sid = sh.get("id")
        if not isinstance(sid, int) or isinstance(sid, bool):
            problems.append(f"[[shop]] #{i} needs an integer id (the shop slot, >= {_shop.FIRST_CUSTOM_SHOP})")
            continue
        if not (0 <= sid <= _shop.MAX_SHOP_ID):
            problems.append(f"[[shop]] id {sid} out of range 0..{_shop.MAX_SHOP_ID} "
                            f"(it is also the Menu sub-id, a single byte)")
        sells = sh.get("sells")
        if not sells:
            problems.append(f"[[shop]] id {sid} has no `sells` items (a shop needs an inventory)")
        elif not isinstance(sells, (list, tuple)):          # a bare string iterates char-by-char -> guard first
            problems.append(f"[[shop]] id {sid} sells must be a list of items (got {type(sells).__name__})")
        else:
            resolved = []
            for it in sells:
                try:
                    resolved.append(_items.resolve(it))
                except (ValueError, IndexError, TypeError) as e:
                    problems.append(f"[[shop]] id {sid} sells: {e}")
            # all entries resolve to NoItem (255) -> shop_rows drops them -> an empty shop (validate's raw
            # `not sells` check above passes a non-empty list of 255s). Catch it here, post-resolution.
            if resolved and all(r == _shop.NO_ITEM for r in resolved):
                problems.append(f"[[shop]] id {sid} sells only NoItem (255) -- a shop needs at least one real item")
        z = sh.get("zone")
        if z is not None and (not isinstance(z, (list, tuple)) or len(z) not in (4, 5)):
            problems.append(f"[[shop]] id {sid} zone must have 4 or 5 points (the press area), got {_zone_desc(z)}")
    # custom synthesis shop ([[synthesis]]: a Synthesis.csv recipe delta + the same Menu(2, id) opener as a shop).
    shop_ids_local = {sh["id"] for sh in project.raw.get("shop", [])
                      if isinstance(sh.get("id"), int) and not isinstance(sh.get("id"), bool)}
    for i, b in enumerate(project.raw.get("synthesis", [])):
        sid = b.get("shop")
        if not isinstance(sid, int) or isinstance(sid, bool):
            problems.append(f"[[synthesis]] #{i} needs an integer `shop` id (the synth-shop slot, "
                            f">= {_synthesis.FIRST_SYNTH_SHOP})")
            continue
        if not (_synthesis.FIRST_SYNTH_SHOP <= sid <= _synthesis.MAX_SHOP_ID):
            problems.append(f"[[synthesis]] shop {sid} out of range {_synthesis.FIRST_SYNTH_SHOP}.."
                            f"{_synthesis.MAX_SHOP_ID} -- ids 0-{_synthesis.FIRST_SYNTH_SHOP - 1} are base BUY "
                            f"shops (in ShopItems.csv) and never open as Synthesis")
        if sid in shop_ids_local:
            problems.append(f"[[synthesis]] shop {sid} is also a [[shop]] id -- a shop id present in ShopItems.csv "
                            f"opens as a BUY shop, so its synthesis recipes would not show (use a different id)")
        recipes = b.get("recipes")
        if not recipes:
            problems.append(f"[[synthesis]] shop {sid} has no `recipes` (a synth shop needs at least one recipe)")
        else:
            for j, r in enumerate(recipes):
                if not isinstance(r, dict):
                    problems.append(f"[[synthesis]] shop {sid} recipe #{j} must be a table "
                                    f"(result = ..., ingredients = [...], price = N)")
                    continue
                if "result" not in r:
                    problems.append(f"[[synthesis]] shop {sid} recipe #{j} needs a `result` item")
                else:
                    try:
                        if _items.resolve(r["result"]) == _synthesis.NO_ITEM:
                            problems.append(f"[[synthesis]] shop {sid} recipe #{j} result is NoItem (255)")
                    except (ValueError, IndexError, TypeError) as e:
                        problems.append(f"[[synthesis]] shop {sid} recipe #{j} result: {e}")
                ingr = r.get("ingredients")
                if not ingr:
                    problems.append(f"[[synthesis]] shop {sid} recipe #{j} needs `ingredients` (items consumed)")
                elif not isinstance(ingr, (list, tuple)):   # a bare string iterates char-by-char -> guard first
                    problems.append(f"[[synthesis]] shop {sid} recipe #{j} ingredients must be a list of items")
                else:
                    resolved = []
                    for it in ingr:
                        try:
                            resolved.append(_items.resolve(it))
                        except (ValueError, IndexError, TypeError) as e:
                            problems.append(f"[[synthesis]] shop {sid} recipe #{j} ingredients: {e}")
                    if resolved and all(x == _synthesis.NO_ITEM for x in resolved):
                        problems.append(f"[[synthesis]] shop {sid} recipe #{j} ingredients are all NoItem (255)")
                price = r.get("price", 0)
                if isinstance(price, bool) or not isinstance(price, int):
                    problems.append(f"[[synthesis]] shop {sid} recipe #{j} price must be an integer, got {price!r}")
                elif price < 0:
                    problems.append(f"[[synthesis]] shop {sid} recipe #{j} price cannot be negative")
        z = b.get("zone")
        if z is not None and (not isinstance(z, (list, tuple)) or len(z) not in (4, 5)):
            problems.append(f"[[synthesis]] shop {sid} zone must have 4 or 5 points (the press area)")
    # vanilla-recipe edits ([[synthesis_edit]]: retune/remove a base Synthesis.csv recipe via whole-row override).
    # The selector check against the base file is best-effort (needs the install, like itemstats); the value
    # checks are offline.
    synth_edit_blocks = project.raw.get("synthesis_edit", [])
    _synth_base = _synthesis.install_base_rows() if synth_edit_blocks else None
    for i, b in enumerate(synth_edit_blocks):
        if not isinstance(b, dict):
            problems.append(f"[[synthesis_edit]] #{i} must be a table (recipe = ..., then "
                            f"price/ingredients/result/shops or remove = true)")
            continue
        sel = b.get("recipe")
        label = f"[[synthesis_edit]] #{i}"
        if sel is None or isinstance(sel, bool) or not isinstance(sel, (int, str)):
            problems.append(f"{label} needs `recipe` -- the base recipe's RESULT item name, or its integer Id")
        else:
            label = f"[[synthesis_edit]] recipe {sel!r}"
            if isinstance(sel, str):
                try:
                    _items.resolve(sel)                     # the item NAME resolves offline
                except (ValueError, IndexError, TypeError) as e:
                    problems.append(f"{label}: {e}")
                else:
                    if _synth_base is not None:
                        m = _synthesis.resolve_recipe_selector(sel, _synth_base)
                        if not m:
                            problems.append(f"{label} matches no base recipe (no vanilla recipe produces it)")
                        elif len(m) > 1:
                            problems.append(f"{label} is ambiguous (base recipe ids {', '.join(map(str, m))} "
                                            f"all produce it) -- select by integer Id")
            else:
                if sel < 0:
                    problems.append(f"{label}: a recipe Id cannot be negative")
                elif _synth_base is not None and sel not in _synth_base:
                    problems.append(f"{label} is not a base recipe Id (the base file has "
                                    f"0..{max(_synth_base, default=-1)}; an integer selects the recipe's Id, "
                                    f"a string its RESULT item's name)")
        edits_present = [k for k in ("price", "ingredients", "result", "shops") if k in b]
        rm = b.get("remove")
        if rm is not None and not isinstance(rm, bool):
            problems.append(f"{label} remove must be true/false, got {rm!r}")
        if rm is True and edits_present:
            problems.append(f"{label}: remove = true is exclusive -- drop {', '.join(edits_present)} "
                            f"(a removed recipe's other cells are irrelevant)")
        if not edits_present and not rm:
            problems.append(f"{label} has nothing to change -- set price/ingredients/result/shops, "
                            f"or remove = true")
        price = b.get("price")
        if price is not None:
            if isinstance(price, bool) or not isinstance(price, int):
                problems.append(f"{label} price must be an integer, got {price!r}")
            elif price < 0:
                problems.append(f"{label} price cannot be negative")
        if "result" in b:
            try:
                if _items.resolve(b["result"]) == _synthesis.NO_ITEM:
                    problems.append(f"{label} result is NoItem (255) -- use remove = true to retire the recipe")
            except (ValueError, IndexError, TypeError) as e:
                problems.append(f"{label} result: {e}")
        ingr = b.get("ingredients")
        if ingr is not None:
            if not isinstance(ingr, (list, tuple)):         # a bare string iterates char-by-char -> guard first
                problems.append(f"{label} ingredients must be a list of items")
            elif not ingr:
                problems.append(f"{label} ingredients cannot be empty (a recipe needs >= 1 real ingredient)")
            else:
                resolved = []
                for it in ingr:
                    try:
                        resolved.append(_items.resolve(it))
                    except (ValueError, IndexError, TypeError) as e:
                        problems.append(f"{label} ingredients: {e}")
                if resolved and all(x == _synthesis.NO_ITEM for x in resolved):
                    problems.append(f"{label} ingredients are all NoItem (255)")
        shops = b.get("shops")
        if shops is not None:
            if not isinstance(shops, (list, tuple)):
                problems.append(f"{label} shops must be a list of synth-shop ids")
            elif not shops:
                problems.append(f"{label} shops = [] unlists the recipe everywhere -- say remove = true instead")
            else:
                for s in shops:
                    if isinstance(s, bool) or not isinstance(s, int) \
                            or not (_synthesis.FIRST_SYNTH_SHOP <= s <= _synthesis.MAX_SHOP_ID):
                        problems.append(f"{label} shops entry {s!r} must be a shop id "
                                        f"{_synthesis.FIRST_SYNTH_SHOP}..{_synthesis.MAX_SHOP_ID} "
                                        f"(0-{_synthesis.FIRST_SYNTH_SHOP - 1} are base BUY shops and never "
                                        f"open as Synthesis)")
                    elif s in shop_ids_local:
                        problems.append(f"{label} shops entry {s} is also a [[shop]] id -- it opens as a BUY "
                                        f"shop, so the recipe would not show there")
    choice_npcs = {ch["npc"] for ch in project.raw.get("choice", []) if "npc" in ch}
    for i, n in enumerate(project.raw.get("npc", [])):     # a shopkeeper NPC ([[npc]] opens_shop = id)
        os_ = n.get("opens_shop")
        if os_ is None:
            continue
        if not isinstance(os_, int) or isinstance(os_, bool) or not (0 <= os_ <= _shop.MAX_SHOP_ID):
            problems.append(f"[[npc]] {n.get('name', '#' + str(i))!r} opens_shop must be a shop id "
                            f"0..{_shop.MAX_SHOP_ID}, got {os_!r}")
        # both a [[choice]] AND opens_shop on one NPC: build's talk-body selection takes the choice and
        # SILENTLY drops the shop opener (the `elif`). Flag it so the conflict isn't a hidden no-op.
        if n.get("name") in choice_npcs:
            problems.append(f"[[npc]] {n.get('name')!r} has both a [[choice]] and opens_shop -- only one talk "
                            f"action is possible; the shop opener would be dropped (remove one)")
    # item-data tuning ([[weapon]]/[[armor]]/[[item]]: a partial CSV delta). The item must resolve + be the right
    # type (the type check is best-effort -- it needs the install's CSVs, like itemstats); values are range-checked.
    from .battle import battlecsv as _battlecsv          # for the status_index -> StatusSets.csv range-guard
    # NB: this reads the BASE install's Data/Battle/StatusSets.csv only (no folder stacking). The kit ships no
    # StatusSets emitter, so the only way to reach a false positive is a hand-added stacked row (id >= 39).
    _status_sets_ok = None                               # lazy: probed only when a [[weapon]] sets status_index
    for kind, col_map in (("weapon", _itemdata._WEAPON_COLS), ("armor", _itemdata._ARMOR_COLS),
                          ("item", _itemdata._ITEM_COLS)):
        for i, b in enumerate(project.raw.get(kind, [])):
            nm = b.get("name")
            if nm is None:
                problems.append(f"[[{kind}]] #{i} needs a `name` (the item to tune)")
                continue
            try:
                iid = _items.resolve(nm)
            except ValueError as e:
                problems.append(f"[[{kind}]] {nm!r}: {e}")
                continue
            edited = [k for k in col_map if k in b]
            has_equip = kind == "item" and "equippable_by" in b   # [[item]] equippable_by rewrites the 12 char bits
            has_teaches = kind == "item" and "teaches" in b       # [[item]] teaches rewrites the AbilityIds cell
            if not edited and not has_equip and not has_teaches:
                fields = ", ".join(col_map) + ("/equippable_by/teaches" if kind == "item" else "")
                problems.append(f"[[{kind}]] {nm!r} sets no editable field (one of {fields})")
            st = _itemstats.for_id(iid)                  # best-effort type check (needs the install)
            if st is not None and kind == "weapon" and not st.is_weapon:
                problems.append(f"[[weapon]] {nm!r} is not a weapon (it has no weapon stats)")
            if st is not None and kind == "armor" and not st.is_armor:
                problems.append(f"[[armor]] {nm!r} is not an armor (it has no defence stats)")
            for k in edited:
                v = b[k]
                if k == "elements":
                    try:
                        _itemdata.encode_elements(v)
                    except ValueError as e:
                        problems.append(f"[[weapon]] {nm!r} elements: {e}")
                elif k == "category":
                    try:
                        _itemdata.encode_category(v)
                    except ValueError as e:
                        problems.append(f"[[weapon]] {nm!r} category: {e}")
                elif k == "model":                     # a GEO_WEP name (string) or a mint table -- the deep
                    if isinstance(v, str):             # checks run fail-loud at build (resolve_weapon_models)
                        if not v.upper().startswith("GEO_WEP_"):
                            problems.append(f"[[weapon]] {nm!r} model {v!r} is not a weapon model "
                                            f"(GEO_WEP_* -- battle weapons are static type-6 meshes)")
                    elif isinstance(v, dict):
                        mid = v.get("id")
                        if not isinstance(mid, int) or isinstance(mid, bool) or not 6000 <= mid <= 32767:
                            problems.append(f"[[weapon]] {nm!r} model.id must be an int in the mint band "
                                            f"6000..32767, got {mid!r}")
                        elif v.get("hue") is None and v.get("tint") is None and not v.get("textures"):
                            problems.append(f"[[weapon]] {nm!r} model id={mid} does nothing -- give at "
                                            f"least one of hue / tint / textures")
                    else:
                        problems.append(f"[[weapon]] {nm!r} model must be a GEO_WEP name or a mint table "
                                        f"{{ id = ..., hue/tint/textures = ... }}, got {v!r}")
                elif isinstance(v, bool) or not isinstance(v, int):
                    problems.append(f"[[{kind}]] {nm!r} {k} must be an integer, got {v!r}")
                elif v < 0:
                    problems.append(f"[[{kind}]] {nm!r} {k} cannot be negative")
                elif k == "status_index":
                    if _status_sets_ok is None:          # only touch the install's battle CSVs if actually needed
                        _status_sets_ok = _battlecsv.available()
                    if _status_sets_ok and _battlecsv.status_set(v) is None:
                        problems.append(f"[[weapon]] {nm!r} status_index {v} references no row in "
                                        f"Data/Battle/StatusSets.csv (it indexes the status-set table)")
            if has_equip:
                if st is not None and not st.is_equippable:   # mirror the [[weapon]]/[[equip_bonus]] type guards
                    problems.append(f"[[item]] {nm!r} equippable_by has no effect -- {nm!r} is not equipment "
                                    f"(its equip-by-character bits are inert for a non-equippable item)")
                try:
                    _itemdata.encode_characters(b["equippable_by"])
                except ValueError as e:
                    problems.append(f"[[item]] {nm!r} equippable_by: {e}")
            if has_teaches:                                   # [[item]] teaches -> the AbilityIds cell (AA:/SA: tokens)
                if st is not None and not st.is_equippable:   # the engine reads AbilityIds only for EQUIPPED gear
                    problems.append(f"[[item]] {nm!r} teaches has no effect -- {nm!r} is not equipment "
                                    f"(the engine reads an item's taught abilities only while it is equipped)")
                t = b["teaches"]
                if not isinstance(t, (list, tuple)):
                    problems.append(f"[[item]] {nm!r} teaches must be a list of ability names or AA:X / SA:X tokens")
                else:
                    for e in t:
                        # a token/id resolves with no install; a NAME needs the live pools -> only check it then
                        if _abilities.is_token(e) or _abilities.available():
                            try:
                                _abilities.resolve(None, e)
                            except ValueError as ex:
                                problems.append(f"[[item]] {nm!r} teaches: {ex}")
    # equip stat bonuses ([[equip_bonus]] -> Stats.csv/ItemStats): the level-up-growth + affinity lever. The item
    # must resolve + be equippable (best-effort, needs the install); stats are non-negative ints, elements valid.
    for i, b in enumerate(project.raw.get("equip_bonus", [])):
        nm = b.get("name")
        if nm is None:
            problems.append(f"[[equip_bonus]] #{i} needs a `name` (the equippable item to tune)")
            continue
        try:
            iid = _items.resolve(nm)
        except ValueError as e:
            problems.append(f"[[equip_bonus]] {nm!r}: {e}")
            continue
        set_keys = [k for k in _itemdata.EQUIP_BONUS_KEYS if k in b]
        if not set_keys:
            problems.append(f"[[equip_bonus]] {nm!r} sets no editable field "
                            f"(one of {', '.join(_itemdata.EQUIP_BONUS_KEYS)})")
        st = _itemstats.for_id(iid)                       # best-effort equippable check (needs the install)
        if st is not None and not st.is_equippable:
            problems.append(f"[[equip_bonus]] {nm!r} is not equippable -- a stat bonus only applies to "
                            f"equipment (weapon/wrist/head/body/accessory/gem)")
        for k in set_keys:
            v = b[k]
            if k in _itemdata._EQUIP_BONUS_ELEMS:
                try:
                    _itemdata.encode_elements(v)
                except ValueError as e:
                    problems.append(f"[[equip_bonus]] {nm!r} {k}: {e}")
            elif isinstance(v, bool) or not isinstance(v, int):
                problems.append(f"[[equip_bonus]] {nm!r} {k} must be an integer, got {v!r}")
            elif v < 0:
                problems.append(f"[[equip_bonus]] {nm!r} {k} cannot be negative")
    # consumable use-effects ([[item_effect]] -> ItemEffects.csv): tune what a Potion/Phoenix Down/etc. DOES. The
    # item must resolve + be usable (best-effort, needs the install); power/rate non-neg ints, element/status valid.
    for i, b in enumerate(project.raw.get("item_effect", [])):
        nm = b.get("name")
        if nm is None:
            problems.append(f"[[item_effect]] #{i} needs a `name` (the usable item to tune)")
            continue
        try:
            iid = _items.resolve(nm)
        except ValueError as e:
            problems.append(f"[[item_effect]] {nm!r}: {e}")
            continue
        set_keys = [k for k in _itemdata.EFFECT_KEYS if k in b]
        if not set_keys:
            problems.append(f"[[item_effect]] {nm!r} sets no editable field "
                            f"(one of {', '.join(_itemdata.EFFECT_KEYS)})")
        st = _itemstats.for_id(iid)                       # best-effort: does it HAVE a use-effect to tune? (install)
        if st is not None and not st.is_consumable:
            problems.append(f"[[item_effect]] {nm!r} has no use-effect to tune (EffectId < 0 -- e.g. a plain "
                            f"weapon/armor; an item_effect applies to consumables, Tents, gems, etc.)")
        for k in set_keys:
            v = b[k]
            if k == "element":
                try:
                    _itemdata.encode_elements(v)
                except ValueError as e:
                    problems.append(f"[[item_effect]] {nm!r} element: {e}")
            elif k == "status":
                try:
                    _itemdata.encode_statuses(v)
                except ValueError as e:
                    problems.append(f"[[item_effect]] {nm!r} status: {e}")
            elif k == "for_dead":
                if not isinstance(v, bool):
                    problems.append(f"[[item_effect]] {nm!r} for_dead must be true/false, got {v!r}")
            elif isinstance(v, bool) or not isinstance(v, int):
                problems.append(f"[[item_effect]] {nm!r} {k} must be an integer, got {v!r}")
            elif v < 0:
                problems.append(f"[[item_effect]] {nm!r} {k} cannot be negative")
    # item NAME/DESCRIPTION text ([[item_text]] -> TextPatch.txt >DATABASE find/replace). The item must resolve
    # (RegularItem space); at least one of display_name/description; strings only. All checks are install-free.
    if project.raw.get("item_text"):
        from .content import itemtext as _itemtext
        problems += _itemtext.validate_blocks(project.raw.get("item_text", []))
    for sm in project.raw.get("save_moogle", []):       # a carried (imported) save Moogle (docs/SAVEPOINT.md)
        if sm.get("carried"):                           # the cluster lives in the [[object]]/[[player_func]] blocks
            if not project.raw.get("object"):
                problems.append("[[save_moogle]] carried=true needs its cluster -- the [[object]] blocks from "
                                "`import --save-moogle` (the hidden Moogle + book/feather/tent)")
            if not project.raw.get("player_func"):
                problems.append("[[save_moogle]] carried=true needs the Moogle's pose funcs -- the [[player_func]] "
                                "blocks from `import --save-moogle` (tags 13/14/15)")
    obj_donor_idx = {ob.get("donor_idx") for ob in project.raw.get("object", [])}
    for ob in project.raw.get("object", []):            # faithful object carry (verbatim .eb entry graft)
        binref = ob.get("bin")
        if not binref:
            problems.append('[[object]] needs bin = "<file>" (a verbatim entry sidecar, from `ff9mapkit import`)')
        elif not project.path(binref).is_file():
            problems.append(f"[[object]] entry sidecar not found: {binref}")
        elif not project.path(binref).read_bytes()[:2]:
            problems.append(f"[[object]] entry sidecar is empty: {binref}")
        # STARTSEQ-helper closure (docs/OBJECT_CARRY.md S2 v1.5): each carried helper must exist, be a benign
        # self-contained type-1 Seq, and NOT also be armed as an [[object]] (a double-append). The kit's own
        # emit is always consistent; these guard a hand-edited project.
        for h in (ob.get("seqs") or []):
            sb = h.get("bin")
            if not sb:
                problems.append('[[object]] seqs entry needs bin = "<file>" (a STARTSEQ helper sidecar)')
                continue
            if not project.path(sb).is_file():
                problems.append(f"[[object]] seqs helper sidecar not found: {sb}")
                continue
            why = _seq_helper_problem(project.path(sb).read_bytes())
            if why:
                problems.append(f"[[object]] seqs helper {sb}: {why}")
            if h.get("entry") in obj_donor_idx:
                problems.append(f"[[object]] seqs helper entry {h.get('entry')} is also a carried [[object]] "
                                f"(double-append) -- it must be either armed OR Seq-launched, not both")
    pf_tags = {0, 1}                                     # the fork player's own tags + the grafted donor tags
    for pf in project.raw.get("player_func", []):        # player-function graft (carried-object interactions)
        binref = pf.get("bin")
        if not binref:
            problems.append('[[player_func]] needs bin = "<file>" (a player-func body, from import --graft-player-funcs)')
        elif not project.path(binref).is_file():
            problems.append(f"[[player_func]] body sidecar not found: {binref}")
        if "donor_tag" not in pf:
            problems.append("[[player_func]] needs donor_tag = <int> (the donor player function tag it grafts)")
        else:
            pf_tags.add(int(pf["donor_tag"]))
    # dangling-tag guard (the softlock case): a carried object that RunScripts the PLAYER at a tag NOT being
    # grafted (nor 0/1) would dispatch into a nonexistent func -> freeze. Decode each object's verbatim entry
    # and flag any player-call tag outside pf_tags. (The kit's own emit is consistent; this catches hand-edits.)
    for ob in project.raw.get("object", []):
        binref, dpe = ob.get("bin"), ob.get("donor_player_entry")
        if not binref or not project.path(binref).is_file():
            continue
        for tag in _entry_player_call_tags(project.path(binref).read_bytes(), dpe, ob.get("carry_tags")):
            if tag not in pf_tags:
                problems.append(f"[[object]] {binref}: RunScripts player tag {tag} but no [[player_func]] grafts "
                                f"it (would dangle/softlock) -- import with --graft-player-funcs, or it stays init_only")
    ct = project.raw.get("carry_text")                  # faithful text carry (import --carry-text)
    if ct:
        binref = ct.get("bin")
        if not binref:
            problems.append('[carry_text] needs bin = "<file>" (a carry sidecar, from `ff9mapkit import --carry-text`)')
        elif not project.path(binref).is_file():
            problems.append(f"[carry_text] sidecar not found: {binref}")
        else:
            try:
                plan = project.carry_text_plan()
            except (ValueError, KeyError, OSError) as e:
                problems.append(f"[carry_text] sidecar {binref} is malformed: {e}")
                plan = []
            from .content import textcarry as _textcarry
            for e in plan:
                if not (_textcarry.CARRY_BASE_TXID <= e.new_txid <= 0xFFFF):
                    problems.append(f"[carry_text] carried txid {e.new_txid} out of the safe band "
                                    f"[{_textcarry.CARRY_BASE_TXID}, 65535] (would collide with base/authored text)")
    for m in project.raw.get("marker", []):
        # a marker is a named POINT (pos) or a named ROUTE (path) -- the behavior
        # compiler and the archetype stamps mint path markers, so the old pos-only
        # check flagged every patrol beat (caught by the HANGOUT bench's lint)
        if "name" not in m or ("pos" not in m and "path" not in m):
            problems.append("[[marker]] needs a 'name' and pos = [x, z] (a point) or "
                            "path = [[x, z], ...] (a route)")
    # [[text_table]] banks + every [TEXT=<name>,slot] reference to one. Reported here as well as
    # enforced in collect_text because the in-game symptom of a bad bank is String.Empty -- a blank
    # line, no error, no log (ETb.cs:270-283) -- so it must surface in `lint`/Check with the authored
    # key that carries it, not only as a build traceback.
    problems.extend(_texttable.validate(project.raw))
    # [[numeric_input]] steppers (the Treno-bid substrate, content.numinput): validate each block and
    # collect the names the option-level `input =` key may reference.
    ni_names = set()
    _modal_results = []                          # (ctx, result byte) of every modal's Int16 landing word
    ni_blocks = project.raw.get("numeric_input", []) or []
    for ii, blk in enumerate(ni_blocks):
        try:
            sp = _numinput.from_raw(blk, ii)
        except _numinput.NumericInputError as e:
            problems.append(str(e))
            continue
        if sp.name in ni_names:
            problems.append(f"[[numeric_input]] duplicate name {sp.name!r}")
        ni_names.add(sp.name)
        _modal_results.append((f"[[numeric_input]] {sp.name!r}", sp.result))
        # gMesValue is ONE 8-slot bank: the stepper's digits live in slots 8-digits..7 and the submit
        # echo loads slot 0, while a [[behavior.hud]] row drives slots 0..len(values)-1 -- any live
        # strip would fight the stepper for slot 0 (and big strips for the digit slots too).
        for hi, hrow in _behaviortoml.hud_lines(project.raw):
            if len(hrow.get("values", []) or []) >= 1:
                problems.append(f"[[numeric_input]] {sp.name!r} and [[behavior.hud]] #{hi} share the "
                                f"8-slot gMesValue bank (the stepper owns slots {8 - sp.digits}..7 + "
                                f"the echo slot 0) -- a field can't carry both yet")
                break
    if ni_blocks and "verbatim_eb" in project.raw:
        problems.append("[[numeric_input]] is not supported on a verbatim fork yet -- its entry "
                        "seating is synthesize-path only")
    # [[qte]] blocks (the Blank-duel reaction game, content.qte)
    qte_names = set()
    qte_blocks = project.raw.get("qte", []) or []
    for qi, blk in enumerate(qte_blocks):
        try:
            qs = _qte.from_raw(blk, qi)
        except _qte.QteError as e:
            problems.append(str(e))
            continue
        if qs.name in qte_names:
            problems.append(f"[[qte]] duplicate name {qs.name!r}")
        qte_names.add(qs.name)
        _modal_results.append((f"[[qte]] {qs.name!r}", qs.result))
    # A modal `result` word vs the project's OWN story flags: the result home (bytes 1998-2005) is
    # deliberately UNRESERVED in flags.py, so each side's own validator passes -- an authored [[flag]]
    # (or any gate index) landing inside a result word's 16 bits is clobbered whole-word on every
    # submit/bout, and the flag write corrupts the score right back. Only HERE are both channels known.
    if _modal_results:
        _authored = _flags.collect_safe_flag_indices(project.raw)
        for _ctx, _rb in _modal_results:
            _hits = sorted(b for b in range(_rb * 8, _rb * 8 + 16) if b in _authored)
            if _hits:
                problems.append(f"{_ctx}: result {_rb} -- the Int16 word (bytes {_rb}-{_rb + 1} = bits "
                                f"{_rb * 8}-{_rb * 8 + 15}) overlaps this project's own story flag(s) "
                                f"{_hits}: every submit/bout writes the whole word, silently clobbering "
                                f"the flag -- move the result word or the flag index.")
    if qte_blocks:
        if "verbatim_eb" in project.raw:
            problems.append("[[qte]] is not supported on a verbatim fork yet -- its entry "
                            "seating is synthesize-path only")
        if project.raw.get("behavior"):
            problems.append("[[qte]] and [behavior] can't share a field yet -- the game's "
                            "scratch (gEventGlobal bytes 2018-2031) sits inside the behavior "
                            "blackboard's headroom band")
    # [[gauge]] tile bars (the tiles-as-sprites substrate, content.gauge): validate each block; the
    # daemon's state is ENTRY LOCALS (no global scratch), so [behavior] coexistence is fine.
    g_names = set()
    g_blocks = project.raw.get("gauge", []) or []
    g_overlay_cells = 0
    for gi, blk in enumerate(g_blocks):
        try:
            gs = _gauge.from_raw(blk, gi, resolve_item=_items.resolve)
        except _gauge.GaugeError as e:
            problems.append(str(e))
            continue
        if gs.name in g_names:
            problems.append(f"[[gauge]] duplicate name {gs.name!r}")
        g_names.add(gs.name)
        g_overlay_cells += gs.segments + 1
    if g_blocks:
        if "verbatim_eb" in project.raw:
            problems.append("[[gauge]] is not supported on a verbatim fork yet -- its daemon "
                            "seating is synthesize-path only")
        if project.field.get("bgs"):
            # own-scene hybrid: the base counts come from the field's own .bgs header
            try:
                from .scene import bgs as _bgs_mod
                _hdr = _bgs_mod.parse_header(project.path(project.field["bgs"]).read_bytes())
                if _hdr.overlayCount + g_overlay_cells > 255:
                    problems.append(f"[[gauge]] overlay budget: native scene {_hdr.overlayCount} "
                                    f"+ gauge {g_overlay_cells} states > 255")
            except (OSError, ValueError, KeyError) as e:
                problems.append(f"[[gauge]] could not read the native scene's .bgs header "
                                f"(needed for the appended overlay/anim indices): {e}")
        elif project.field.get("borrow_bg"):
            counts = project.field.get("borrow_scene_counts")
            if not (isinstance(counts, list) and len(counts) == 2
                    and all(isinstance(c, int) and 0 <= c <= 255 for c in counts)):
                problems.append(
                    "[[gauge]] on a BG-borrow field needs [field] borrow_scene_counts = "
                    "[<overlayCount>, <animCount>] -- the donor scene's own block counts, so "
                    "the appended USE_BASE_SCENE overlays/anims land at known indices. Read "
                    "them from the donor's .bgs header (ff9mapkit.scene.bgs.parse_header on "
                    "the extracted <FBG>.bgs.bytes).")
            else:
                if counts[0] + g_overlay_cells > 255:
                    problems.append(f"[[gauge]] overlay budget: donor {counts[0]} + gauge "
                                    f"{g_overlay_cells} states > 255 (overlay index is a byte)")
    if not (project.field.get("bgs") or project.field.get("borrow_bg")):
        problems += _novel_overlay_problems(project, g_overlay_cells)
    # [[prop]] motion (content.motion): the key/range rules, the prop co-rules and THE NOVEL-FIELD LAW -- the same
    # texts the build's arm() raises, so validate, lint and build agree
    problems += _motion.problems(project.raw, donor=donor_field_id(project.raw))
    # [photo] (content.photo): the buttons, the hide targets, the scope and the pan boxes -- the same texts arm() raises
    problems += _photo.problems(project.raw, donor=donor_field_id(project.raw))
    # [siege] (content.siege): validated against the surface the author WROTE; the desugared
    # [behavior]/[[npc]]/[[choice]] blocks below get the full downstream validation for free.
    if project.raw.get("siege"):
        if project.raw.get("_siege_conflict"):
            problems.append("[siege] owns the field's [behavior] table -- remove the "
                            "hand-written [behavior] (per-unit overrides belong in the "
                            "[siege] block; drop to raw [behavior] authoring for anything "
                            "it cannot express)")
        else:
            try:
                _siege.from_raw(project.raw["siege"])
            except _siege.SiegeError as e:
                problems.append(str(e))
        if project.raw.get("_siege_error"):
            problems.append(f"[siege]: {project.raw['_siege_error']}")
        if "verbatim_eb" in project.raw:
            problems.append("[siege] is not supported on a verbatim fork -- it synthesizes "
                            "the field's whole behavior layer")
    problems += project.raw.get(_hometoml.ERRORS) or []    # [journey_menu], `journey` rows and the ways home
    # [household] (content.household): validated against the surface the author WROTE; the desugared
    # blocks get the full downstream validation for free.
    problems += _household.problems(project.raw)
    # dialogue choices: talk to an NPC -> pick an option -> branch. v1 attaches to an NPC by name.
    # THE FERRY LANE -- validated against the surface the author WROTE ([[ferry]]), before the desugared
    # [[choice]] rules below see the generated rows. See _desugar_ferries for the shape + why the decline
    # arm is mandatory (CANCEL/B picks the last row, so without it a mis-press sails you somewhere).
    npc_names = {n.get("name") for n in project.raw.get("npc", [])}
    for fi, f in enumerate(project.raw.get("ferry", []) or []):
        dests = f.get("destination") or []
        if not dests:
            problems.append(f"[[ferry]] #{fi} needs at least one [[ferry.destination]] "
                            f"(a ferry with nowhere to sail is just an NPC)")
        if "decline" not in f:
            problems.append(f"[[ferry]] #{fi} needs decline = \"<text>\" -- the stay-ashore row. It is "
                            f"appended LAST because the engine's CANCEL (B) returns the last row; "
                            f"without it a cancelled menu would sail to the final destination")
        if ("npc" in f) == ("zone" in f):
            problems.append(f"[[ferry]] #{fi} needs exactly one of npc = \"<name>\" or zone = [...]")
        if "npc" in f and f["npc"] not in npc_names:
            problems.append(f"[[ferry]] #{fi} npc {f['npc']!r} is not a defined [[npc]] name")
        if "prompt" not in f:
            problems.append(f"[[ferry]] #{fi} needs a prompt (the \"Where to?\" line above the rows)")
        # THE DEPARTURE ARMS (scene-ladder rung 2b): a depart_code arm lands at the ferry's STAGE
        # and hands the journey to the overworld's departure director -- without a stage the code
        # rides to the DESTINATION and the scene plays a map away from its camera.
        codes = [d.get("depart_code") for d in dests if "depart_code" in d]
        if codes and "stage_arrive" not in f:
            problems.append(f"[[ferry]] #{fi} has depart_code arms but no stage_arrive = [x, z] "
                            f"(the home-quay landing where the departure scene stages)")
        for d in dests:
            c = d.get("depart_code")
            if c is not None and not (isinstance(c, int) and 1 <= c <= 255):
                problems.append(f"[[ferry]] #{fi} destination {d.get('name', '?')!r}: depart_code "
                                f"must be an int in 1-255 (0 means no pending departure)")
        if len(codes) != len(set(codes)):
            problems.append(f"[[ferry]] #{fi} has duplicate depart_code values -- each departure arm "
                            f"needs a distinct port code")
        # A ferry REPLACES its NPC's talk window (build's talk-body selection takes the choice), so a
        # `dialogue` on the same NPC is allocated a txid and then never shown -- silently dead text that
        # reads, in the toml, as if the player would see it. Say so instead of letting it rot.
        if "npc" in f:
            host = next((n for n in project.raw.get("npc", []) if n.get("name") == f["npc"]), None)
            if host is not None and "dialogue" in host:
                problems.append(f"[[ferry]] #{fi} npc {f['npc']!r} also has dialogue = \"...\" -- the ferry "
                                f"prompt REPLACES the talk window, so that line would never be shown. "
                                f"Fold it into the ferry's prompt and remove dialogue.")
        for di, d in enumerate(dests):
            if not d.get("name"):
                problems.append(f"[[ferry]] #{fi} destination {di} needs a name (the menu row)")
            arr = d.get("arrive")
            if not (isinstance(arr, (list, tuple)) and len(arr) == 2
                    and all(isinstance(v, (int, float)) for v in arr)):
                problems.append(f"[[ferry]] #{fi} destination {di} needs arrive = [x, z] "
                                f"(the overworld landing) -- got {arr!r}")
            fc = d.get("arrive_face", 0)
            if not (isinstance(fc, int) and 0 <= fc <= 255):
                problems.append(f"[[ferry]] #{fi} destination {di} arrive_face {fc!r} must be a raw "
                                f"facing byte 0..255 (0=south 64=west 128=north 192=east)")
    # dialogue choices: talk to an NPC -> pick an option -> branch. v1 attaches to an NPC by name.
    for c, ch in enumerate(project.raw.get("choice", [])):
        has_npc, has_zone = "npc" in ch, "zone" in ch
        if has_npc == has_zone:                  # need exactly one trigger
            problems.append(f"[[choice]] #{c} needs exactly one of npc = \"<name>\" (talk) "
                            f"or zone = [...4 corners] (walk-in)")
        if has_npc and ch["npc"] not in npc_names:
            problems.append(f"[[choice]] #{c} npc {ch['npc']!r} is not a defined [[npc]] name")
        if has_zone and len(ch.get("zone") or []) not in (4, 5):
            problems.append(f"[[choice]] #{c} zone must have 4 or 5 points "
                            f"(got {len(ch.get('zone') or [])})")
        if has_zone and ch.get("trigger", "action") not in ("action", "walk"):
            problems.append(f"[[choice]] #{c} trigger must be \"action\" (press) or \"walk\" "
                            f"(auto-pop), got {ch.get('trigger')!r}")
        if not str(ch.get("prompt", "")).strip():
            problems.append(f"[[choice]] #{c} needs a 'prompt' (the question text)")
        if "instant" in ch and not isinstance(ch["instant"], bool):
            problems.append(f"[[choice]] #{c} instant must be true/false (pops the menu with no type-on)")
        opts = ch.get("options", [])
        if not isinstance(opts, list) or len(opts) < 2:
            problems.append(f"[[choice]] #{c} needs at least 2 options")
        else:
            for oi, o in enumerate(opts):
                if not str(o.get("text", "")).strip():
                    problems.append(f"[[choice]] #{c} option {oi} needs 'text' (the menu row)")
                for key in ("give_item", "remove_item", "set_flag"):
                    if key in o and (not isinstance(o[key], list) or len(o[key]) < 1):
                        problems.append(f"[[choice]] #{c} option {oi} {key} must be a list, "
                                        f"e.g. [\"Potion\", 1]")
                for key in ("give_item", "remove_item"):
                    if isinstance(o.get(key), list) and o[key]:
                        try:
                            _items.resolve(o[key][0])
                        except (ValueError, TypeError) as e:
                            problems.append(f"[[choice]] #{c} option {oi} {key}: {e}")
                if "requires_flag" in o and "requires_flag_clear" in o:
                    problems.append(f"[[choice]] #{c} option {oi} can't have BOTH requires_flag and "
                                    f"requires_flag_clear -- pick one (shown when SET vs when CLEAR).")
                if "warp" in o and not (isinstance(o["warp"], int) and o["warp"] > 0):
                    problems.append(f"[[choice]] #{c} option {oi} warp {o['warp']!r} must be a field id "
                                    f"(a positive int), or \"hub\" / \"end\" (back to the hub the story was started at)")
                if "set_scenario" in o and not (isinstance(o["set_scenario"], int) and 0 <= o["set_scenario"] <= 32767):
                    problems.append(f"[[choice]] #{c} option {oi} set_scenario {o['set_scenario']!r} must be "
                                    f"a ScenarioCounter value 0..32767")
                # the full hub-side story seed: flags / save-backed words / party roster
                if "set_flags" in o:
                    sf = o["set_flags"]
                    if not isinstance(sf, list) or not all(
                            isinstance(p, dict) and isinstance(p.get("flag"), int)
                            and int(p.get("value", 1)) in (0, 1) for p in sf):
                        problems.append(f"[[choice]] #{c} option {oi} set_flags must be a list of "
                                        f"{{flag = <bit index>, value = 0|1}}")
                if "set_words" in o:
                    sw = o["set_words"]
                    if not isinstance(sw, list) or not all(
                            isinstance(w, dict) and isinstance(w.get("byte"), int)
                            and 0 <= w["byte"] <= _startup.WORD_BYTE_MAX
                            and isinstance(w.get("value"), int)
                            and 0 <= w["value"] <= _startup.WORD_VALUE_MAX for w in sw):
                        problems.append(f"[[choice]] #{c} option {oi} set_words must be a list of "
                                        f"{{byte = 0..{_startup.WORD_BYTE_MAX}, "
                                        f"value = 0..{_startup.WORD_VALUE_MAX}}}")
                if "rename" in o:
                    from .content import party as _party_mod
                    try:
                        _party_mod.resolve_rename(o["rename"])
                    except ValueError as e:
                        problems.append(f"[[choice]] #{c} option {oi} {e}")
                for pk in ("party_add", "party_remove"):
                    if pk in o:
                        from .content import party as _party_mod
                        for n in (o[pk] if isinstance(o[pk], list) else [o[pk]]):
                            try:
                                _party_mod.resolve_member(n)
                            except ValueError as e:
                                problems.append(f"[[choice]] #{c} option {oi} {pk}: {e}")
                if "input" in o and (not isinstance(o["input"], str) or o["input"] not in ni_names):
                    problems.append(f"[[choice]] #{c} option {oi} input {o.get('input')!r} is not a "
                                    f"defined [[numeric_input]] name")
                if "recall" in o and (not isinstance(o["recall"], str) or o["recall"] not in ni_names):
                    problems.append(f"[[choice]] #{c} option {oi} recall {o.get('recall')!r} is not a "
                                    f"defined [[numeric_input]] name")
                if "qte" in o and (not isinstance(o["qte"], str) or o["qte"] not in qte_names):
                    problems.append(f"[[choice]] #{c} option {oi} qte {o.get('qte')!r} is not a "
                                    f"defined [[qte]] name")
                if "qte" in o and "input" in o:
                    problems.append(f"[[choice]] #{c} option {oi}: one modal game per row -- "
                                    f"qte and input can't share an option")
                # THE COVERAGE RULE runs on EVERY option, OUTSIDE the `values` guard below, because
                # the shape it exists to catch has no `values` key at all: a reply carrying [NUMB=n]
                # and nothing to fill it renders the last field's leftover slot vector. Nested under
                # `if VALUES_KEY in o` it could only fire for rows that had already opted in, so the
                # original defect validated clean. One rulebook, shared with the emitter that refuses
                # it: content/choice.py:reply_slot_problems.
                for _tail in _choice.reply_slot_problems(o):
                    problems.append(f"[[choice]] #{c} option {oi} {_tail}")
                # ★ THE BROADCAST-CONFIRM LAW, ★ THE SYNC-HOLD SOFTLOCK RULE and ★ THE POLLED-PAGE
                # RULES used to live HERE, in the [[choice]] option loop. They do not any more --
                # they all run in THE WINDOW-ATTRIBUTE SWEEP below (`_check_window_attrs`, the
                # `window_close=` lane), for two independent reasons:
                #   * `hold`/`no_focus` are keys of EVERY dialogue-bearing block and `polled` is
                #     READ on every one of them (content.text.window_polled runs from dress_window),
                #     so a rule scoped to choice replies left `[[npc]] no_focus = true` -- the same
                #     unconditional gCur.wait == 254 hang -- validating clean and shipping;
                #   * the `[ate]` menu is a SECOND lane into content.choice.option_body (see
                #     `_apply_ate`), so a rule that walks only [[choice]] misses half its own
                #     emitter. It joins them at the sweep rather than getting a copy.
                # `values` -- the LIVE NUMBERS lane (content/choice.py:option_values_body). Same
                # rulebook as [[behavior.hud]]'s `values`, reached through the SAME validator
                # (behavior.hud_expr_tokens / hud_text_table_slots), because both publish into the
                # one Int32[8] gMesValue array through the same 0x66 emitter.
                if _choice.VALUES_KEY in o:
                    from .content import behavior as _behavior
                    try:
                        vals = _choice.option_values(o)
                    except ValueError as e:
                        problems.append(f"[[choice]] #{c} option {oi}: {e}")
                        vals = []
                    if not vals:
                        problems.append(f"[[choice]] #{c} option {oi} values must name at least one "
                                        f"'expr:<RPN tokens>' source (slot i is values[i])")
                    elif len(vals) > _choice.MES_VALUE_SLOTS:
                        # ETb.SetMesValue clamps scriptID to 0..7 against Int32[8] (ETb.cs:230-234):
                        # a 9th value overwrites slot 7 in-game instead of failing.
                        problems.append(
                            f"[[choice]] #{c} option {oi} has {len(vals)} values > the engine's "
                            f"{_choice.MES_VALUE_SLOTS} gMesValue slots (ETb.SetMesValue clamps "
                            f"scriptID 0..7 against Int32[8], ETb.cs:230-234)")
                    for vi, v in enumerate(vals):
                        s = str(v)
                        if not s.startswith(_behavior.HUD_EXPR_PREFIX):
                            problems.append(
                                f"[[choice]] #{c} option {oi} values[{vi}] {v!r} must be an "
                                f"'{_behavior.HUD_EXPR_PREFIX}<RPN tokens>' source")
                            continue
                        try:
                            _behavior.hud_expr_tokens(s, label=f"[[choice]] #{c} option {oi} "
                                                               f"values[{vi}]")
                        except Exception as e:                # BehaviorError (a ValueError)
                            problems.append(str(e))
                    reply = str(o.get("reply") or "")
                    if not reply.strip():
                        problems.append(
                            f"[[choice]] #{c} option {oi}: values needs a `reply` to render into -- "
                            f"gMesValue persists across field loads, so publishing with no window of "
                            f"this row's own only changes the NEXT field's numbers")
                    for mk in ("input", "recall", "qte"):
                        if mk in o:
                            # the stepper's submit/recall loads gMesValue slot 0 for its echo
                            # (content/numinput.py:413); `values` is emitted after it and starts at
                            # slot 0, so the echo would be silently overwritten.
                            problems.append(
                                f"[[choice]] #{c} option {oi}: values can't share a row with "
                                f"{mk!r} -- that modal loads gMesValue slot 0 with its own echo and "
                                f"values[0] would overwrite it")
                    # (the [NUMB=]/[TEXT=] coverage scan that used to live here is the hoisted
                    # `reply_slot_problems` call above -- nested here it could not see a reply whose
                    # tags had NO `values` key behind them at all, which was the shipped defect)
        if isinstance(opts, list) and opts:
            n = len(opts)
            d = ch.get("default")
            if d is not None and not (isinstance(d, int) and 0 <= d < n):
                problems.append(f"[[choice]] #{c} default {d!r} must be an option index 0..{n-1}")
            cv = ch.get("cancel")
            if cv is not None and not (isinstance(cv, int) and -1 <= cv < n):
                problems.append(f"[[choice]] #{c} cancel {cv!r} must be an option index -1..{n-1} "
                                f"(-1 = last row)")
            if all(o.get("disabled") for o in opts):
                problems.append(f"[[choice]] #{c} has every option disabled (nothing selectable)")
            if n > _choice.MASK_ROWS and _choice.can_hide(opts):
                problems.append(f"[[choice]] #{c} has {n} rows and can leave some of them out (disabled, requires_flag). "
                                f"The game never shows the rows after the first {_choice.MASK_ROWS} of such a menu. "
                                f"Split it into two menus.")
            for oi, o in enumerate(opts):
                # `entrance` rides a warp row (event.warp writes D8:2 before the Field()) -- it was
                # consumed by the emitter but invisible to the schema harvest until this probe
                oe = o.get("entrance")
                if oe is not None and "warp" not in o:
                    problems.append(f"[[choice]] #{c} option {oi}: entrance needs warp (it is the "
                                    f"arrival-entrance the warp sets before Field())")
                elif oe is not None and not (isinstance(oe, int) and not isinstance(oe, bool)
                                             and 0 <= oe <= 0x7FFF):
                    problems.append(f"[[choice]] #{c} option {oi}: entrance must be 0..32767 "
                                    f"(got {oe!r})")
    # THE WINDOW-ATTRIBUTE SWEEP -- tail + the shared presentation keys (style/window/actor/instant/
    # speed/duration/window_pos/box), validated UNIFORMLY across every dialogue-bearing block. One
    # sweep, one rulebook: the per-block tail checks it replaces covered only 4 of the 11 blocks, so
    # a typo'd tail on the others silently shipped as a dead [TAIL=...] tag.
    _wa_npc_names = {n.get("name") for n in project.raw.get("npc", []) if n.get("name")}
    _wa_verbatim = bool(project.raw.get("verbatim_eb"))
    def _check_window_attrs(label: str, src: dict, *, actor: str = "no",
                            opcode_side: bool = True, text_side: bool = True,
                            allow_dim: bool = True, lock: str = "no", lock_default=True,
                            window_close: str = "sync", default_body: str = ""):
        # actor: "no" (key unsupported here) | "yes" | "player-only" (verbatim: slots assigned later)
        # | "cast" (a cutscene cast step -- its actor names the performer, validated elsewhere).
        # opcode_side/text_side=False: the block does NOT wire those keys, so DON'T probe them --
        # a validate probe would register them in the harvested schema as accepted-but-inert
        # (the unknown-key lint then covers strays there instead).
        # lock: "no" | "yes" (lock + lock_menu wired) | "lock-only" ([[on_entry]]: no menu pair).
        # lock_default = what an absent `lock` resolves to (differs per block/trigger).
        # window_close -- HOW THIS BLOCK'S WINDOW ENDS, which is what decides whether a
        # FlagButtonInh tag is a feature or a hang. THREE lanes, and every dialogue-bearing block
        # is exactly one of them:
        #   "sync"   the default and the common case: a BLOCKING WindowSync (0x1F) with no script
        #            close after it ([[npc]], [[prop]], [[event]], [[on_entry]], [[coop]], a
        #            [[choice]] prompt, a cutscene `say`). `hold`/`no_focus` hang it forever and
        #            `polled` is not wired -> both refused (content.text.sync_hold_problems /
        #            polled_lane_problem).
        #   "async"  the script opens it and closes it itself -- a cutscene `open` step, whose
        #            matching `close` the window ledger (_validate_window_scene) already enforces.
        #            A hold is LOAD-BEARING there (THE BROADCAST-CONFIRM LAW: an un-held async hint
        #            is taken down by the next window's dismissal), so the softlock rule stays out.
        #   "polled" an option row that MAY opt into the async poll shape: [[choice.options]] and
        #            [ate] options, the two lanes that reach content.choice.option_body. With
        #            `polled = true` it is the async primitive (holds required, polled rulebook
        #            scored on the emitted entry); without it, it is a plain "sync" reply.
        # [behavior] branch `announce` / [behavior.hud] strips are NOT in this sweep and are not a
        # gap: both emit WindowAsync (content/behavior.py:3687, :2871), i.e. the "async" lane, so
        # the softlock rule is a no-op on them by construction.
        # default_body -- the line this block still opens a window for when it authored none. Only
        # [[npc]] has one: a dialogue-less NPC keeps its talk func and gets a minted "..." entry
        # (_npc_needs_default_talk), so a hold key on it is a real window, not a dead key.
        if lock != "no":
            lv = src.get("lock")
            if lv is not None and not isinstance(lv, bool):
                problems.append(f"{label} lock must be true/false (hold player control for the "
                                f"body -- stock's talk-handler law; got {lv!r})")
            if lock == "yes":
                lm = src.get("lock_menu")
                if lm is not None and not isinstance(lm, bool):
                    problems.append(f"{label} lock_menu must be true/false (got {lm!r})")
                elif lm and not src.get("lock", lock_default):
                    problems.append(f"{label}: lock_menu needs the lock (the DisableMenu pair "
                                    f"lives inside the DisableMove bracket) -- drop lock = false "
                                    f"or lock_menu")
            elif src.get("lock_menu") is not None:
                problems.append(f"{label}: lock_menu is not wired on this block (it lives on "
                                f"[[npc]], [[event]] and [cutscene])")
            # THE CONTROLLER-DEACTIVATION LAW (content/movement.unmask_pad; traced from bench
            # 30602 round 1). A movement mask makes the player's controller deactivate ITSELF,
            # and only `EnableMove` revives it -- so an UNLOCKED body that masks and never
            # unmasks strands the player permanently with nothing in the field able to undo it
            # (a locked body is self-healing: its closing EnableMove revives the controller).
            # The kit now emits the revive automatically for an unlocked `unmask_buttons`, so
            # mask+unmask in one unlocked body is fine; masking with NO unmask is the trap.
            if (lv is False and src.get("mask_buttons") is not None
                    and src.get("unmask_buttons") is None):
                problems.append(
                    f"{label}: mask_buttons with lock = false and no unmask_buttons strands the "
                    f"player -- a movement mask deactivates the actor controller and only "
                    f"EnableMove revives it, which an unlocked body never emits. Add "
                    f"unmask_buttons to this body (the kit then emits the revive), or drop "
                    f"lock = false so the bracket's own EnableMove closes it.")
        elif src.get("lock") is not None or src.get("lock_menu") is not None:
            problems.append(f"{label}: the control keys (lock / lock_menu) are not supported on "
                            f"this block -- they live on [[npc]], [[event]], [[on_entry]] and "
                            f"[cutscene]. (A [[choice]] is ALWAYS locked: without the bracket "
                            f"the d-pad would move the character under the menu.)")
        t = src.get("tail")
        if t is not None and t not in _text.TAIL_CODES:
            problems.append(f"{label} tail {t!r} is not a valid TAIL code "
                            f"({', '.join(sorted(_text.TAIL_CODES))})")
        flags = None
        if opcode_side:
            try:
                flags = _text.resolve_style(src.get("style"))
            except ValueError as e:
                problems.append(f"{label} {e}")
            w = src.get("window")
            if w is not None and (isinstance(w, bool) or not isinstance(w, int) or not 0 <= w <= 7):
                problems.append(f"{label} window must be 0..7 (the script window ids; got {w!r})")
            if allow_dim:
                try:
                    _dim_style = _event.resolve_dim(src.get("dim"))
                except ValueError as e:
                    _dim_style = None
                    problems.append(f"{label} {e}")
                dt = src.get("dim_tint")
                if dt is not None and not (isinstance(dt, (list, tuple)) and len(dt) == 3
                                           and all(isinstance(v, int) and 0 <= v <= 255 for v in dt)):
                    problems.append(f"{label} dim_tint must be [r, g, b] with 0..255 components")
                elif dt is not None and _dim_style is None and not src.get("dim"):
                    problems.append(f"{label} dim_tint needs dim (it overrides a bracket's in-fade "
                                    f"colour; there is no bracket without dim)")
            elif src.get("dim"):
                problems.append(f"{label}: `dim` (the stock reading fade brackets) is not wired on "
                                f"this block -- it lives on [[npc]], [[event]], [[on_entry]] and "
                                f"cutscene say steps")
        if text_side:
            src.get("instant")      # no value check (any truthiness works) -- the probe registers the
                                    # key in the harvested schema for blocks only this sweep reads
            d = src.get("duration")
            if d is not None and (isinstance(d, bool) or not isinstance(d, int) or d < 1):
                problems.append(f"{label} duration must be an int >= 1 (frames until the window "
                                f"auto-closes; got {d!r})")
            sp = src.get("speed")
            if sp is not None and (isinstance(sp, bool) or not isinstance(sp, int)
                                   or not 1 <= sp <= 255):
                problems.append(f"{label} speed must be 1..255 (typewriter [SPED]; got {sp!r})")
            wp = src.get("window_pos")
            if wp is not None and not (isinstance(wp, (list, tuple)) and len(wp) == 2):
                problems.append(f"{label} window_pos must be [x, y] (the window's top-left, y down)")
            elif wp is not None and t is not None:
                problems.append(f"{label}: window_pos PINS the window and the engine draws no tail "
                                f"on a pinned window -- drop tail or window_pos")
            bx = src.get("box")
            if bx is not None and not (isinstance(bx, (list, tuple)) and len(bx) == 2
                                       and all(isinstance(v, int) and v >= 0 for v in bx)):
                problems.append(f"{label} box must be [width, lines] (the [STRT] geometry)")
            sg = src.get("signal")
            if sg is not None and not (sg is True or (isinstance(sg, str) and sg.strip() == "+")
                                       or (isinstance(sg, int) and not isinstance(sg, bool))):
                problems.append(f"{label} signal must be \"+\" (increment -> [INCS]) or an int "
                                f"(set -> [SIGL=n]); got {sg!r}")
            hd = src.get("hold")
            if hd is not None and not isinstance(hd, bool):
                problems.append(f"{label} hold must be true/false (undismissable [TIME=-1]; "
                                f"got {hd!r})")
            if hd and d is not None:
                problems.append(f"{label}: hold and duration are the same engine tag with opposite "
                                f"meanings ([TIME=-1] holds forever, [TIME=n] auto-closes after n "
                                f"frames) -- keep one.")
            nf = src.get("no_focus")
            if nf is not None and not isinstance(nf, bool):
                problems.append(f"{label} no_focus must be true/false (emit [NFOC]: FlagButtonInh "
                                f"+ FlagResetChoice = false, so ONLY the script can close this "
                                f"window; got {nf!r})")
            # ★ THE TURBO-CONFIRM LAW at the call site (content/text.py:NO_TURBO_TAG).
            # dress_window turbo-proofs a READOUT window automatically, so the only way to ship one
            # that a turbo session eats is to opt OUT on purpose -- and an opt-out of a law has to be
            # LOUD. Owner playtest, bench 30801: a page "opens, and when it's finished with the
            # opening animation and the text shows, it immediately does the closing animation and
            # exits the entire dialogue tree", with no input.
            nt = src.get("no_turbo")
            if nt is not None and not isinstance(nt, bool):
                problems.append(f"{label} no_turbo must be true/false (emit [NTUR] so a turbo "
                                f"session's synthesized confirm cannot close this window; "
                                f"got {nt!r})")
            elif nt is False:
                _body = _text.body_text(src)
                if _text.renders_live_value(_body) and not _text.window_inhibited(src, _body):
                    problems.append(
                        f"{label}: no_turbo = false on a READOUT window (it renders [NUMB=]/"
                        f"[TEXT=]/[ITEM=]). With TurboDialog on -- Memoria.ini's default -- and the "
                        f"F9 TurboKey latched (or RightBumper/Shift held), UIKeyTrigger.cs:834 "
                        f"synthesizes a confirm EVERY FRAME with no input, DialogManager.cs:334-340 "
                        f"fans it to every open window and Dialog.cs:789-796 hides this one the "
                        f"instant it finishes typing -- the player never reads the number. Drop "
                        f"no_turbo = false, or hold the window with duration = n (auto-close). NB "
                        f"hold/no_focus block the PLAYER's confirm too, so on a blocking window "
                        f"they hang the script on wait == 254 -- a page that must survive a latched "
                        f"F9 wants `polled = true`, not an inhibitor.")
            # ---- THE THREE WINDOW-LIFETIME RULES, at the ONE chokepoint every dialogue-bearing
            # block passes. They were scoped to the [[choice]] option loop and therefore missed
            # [[npc]]/[[prop]]/[[event]]/cutscene `say` (where the same keys are legal to WRITE)
            # and the whole [ate] lane.
            #
            # THE BODY IS WHAT DECIDES WHETHER THERE IS A WINDOW AT ALL -- a [[prop]] with no
            # `dialogue` or an [[event]] that only gives an item opens nothing, so a hold key there
            # is inert, not a hang, and calling it a SOFTLOCK would be a false refusal. On an OPTION
            # row the window is its `reply` specifically: `text` is the MENU ROW label (and it is in
            # BODY_KEYS for [[coop]]'s sake), so `body_text` would read the label as a body and
            # report a reply-less polled row as if it had one. Elsewhere `body_text` is right, and
            # it is a plain copy -- asking an [[npc]] about `reply` harvests nothing.
            if window_close == "polled":
                _body = str(src.get("reply") or "")
            else:
                _body = _text.body_text(src) or default_body
            # `polled` is PROBED only where it is wired (so it stays in those blocks' harvested
            # VOCAB) and read through a plain copy everywhere else (so a refusal does not bless it
            # as a legal key of every block). Either way the VALUE is live -- that is the defect.
            if window_close == "polled":
                _polled = bool(src.get(_text.POLLED_KEY))
            else:
                _polled = _text.window_polled(src)
                if _polled:
                    problems.append(_text.polled_lane_problem(label))
                    _polled = False          # refused -> score the rest as the sync window it is
            # ★ THE SYNC-HOLD SOFTLOCK RULE (content.text.sync_hold_problems).
            if str(_body).strip() and (window_close == "sync"
                                       or (window_close == "polled" and not _polled)):
                for _tail in _text.sync_hold_problems(src, _body):
                    problems.append(f"{label}{_tail}")
            if window_close == "polled" and str(_body).strip():
                # ★ THE BROADCAST-CONFIRM LAW (studies/messages/SURVEY.md §7a).
                # DialogManager.OnKeyConfirm (DialogManager.cs:335-341) fans a confirm press out to
                # EVERY active window with no filter, and Dialog.OnKeyConfirm (Dialog.cs:789) closes
                # a window that has FINISHED TYPING and is not `ignoreInputFlag`. An option reply is
                # opened BY a confirm press -- the one that picked the row -- so an instant-popped
                # reply is already finished when that press fans out and dismisses itself on arrival.
                # Owner playtest, bench 30801: the page "immediately does the closing animation and
                # exits the entire dialogue tree". A typewriter reply is safe (a mid-type press SKIPS
                # to full text), and so is one that sets ignoreInputFlag -- but only on a `polled`
                # reply, because on the blocking WindowSync those same tags are the softlock above.
                # NOTE this is about the OPTION's reply, never the choice block's own `instant` --
                # an instant SELECTOR is proven fine (studies/messages/bench/winstyle.field.toml:127).
                if (bool(src.get("instant")) or "[IMME]" in _body) and not _text.hold_sources(src, _body):
                    problems.append(
                        f"{label} has an INSTANT reply -- the confirm press "
                        f"that selects this row fans out to every open window (DialogManager.cs:335-341) "
                        f"and closes any that has finished typing (Dialog.cs:789), so an instant reply "
                        f"dismisses itself the moment it opens and the dialogue tree exits. Drop "
                        f"`instant`/[IMME] from the option (a typewriter reply survives -- a mid-type "
                        f"press skips to full text), or make it a `polled` page (async open + script "
                        f"poll + script close) if it must not be dismissable -- holding a BLOCKING "
                        f"reply is a softlock. The choice block's own `instant` is unaffected.")
            # ★ THE POLLED-PAGE RULES (content/text.polled_window_problems). Scored on the EMITTED
            # .mes entry, not on the authored string: the [NTUR]/[NFOC] halves come from
            # `dress_window` and the poll loop from `content/event.polled_window`, two lanes that
            # meet only at build -- so no single emitter can make these unrepresentable, and a
            # missing tag is invisible until a latched F9 eats the page in-game.
            if _polled:
                if not str(_body).strip():
                    problems.append(f"{label}: polled needs a `reply` -- there is no window to "
                                    f"open, hold, poll and close without one")
                else:
                    try:
                        _dressed = _text.dress_window(src, _body)[0]
                    except (TypeError, ValueError):
                        # a malformed speed/duration/box/style -- the type rules above name it
                        # precisely; re-raising here would replace an actionable message with a
                        # traceback out of the emitter
                        _dressed = None
                    if _dressed is not None:
                        for _tail in _text.polled_window_problems(src, _dressed):
                            problems.append(f"{label} {_tail}")
        a = src.get("actor") if opcode_side else None
        if a is not None and actor != "cast":      # "cast": the step's actor IS the performer
            if actor == "no":
                problems.append(f"{label}: `actor` is not supported on this block (it exists on "
                                f"[[event]], [[on_entry]] and zone [[choice]]; a cutscene attributes "
                                f"lines via its cast)")
            elif not isinstance(a, str) or (a != "player" and a not in _wa_npc_names):
                problems.append(f"{label} actor {a!r} must be \"player\" or a named [[npc]]")
            elif actor == "player-only" and a != "player":
                problems.append(f"{label}: a named-NPC actor is not supported on a verbatim fork yet "
                                f"(NPC slots are assigned after this window emits) -- only \"player\"")
            elif flags is not None and not flags & 128:
                problems.append(f"{label}: actor needs a bubble-family style (the engine drops the "
                                f"attribution unless the 128 bit is set) -- use bubble / bubble_nopan "
                                f"/ bubble_notail / bubble_transparent")
    _wa_ev_actor = "player-only" if _wa_verbatim else "yes"
    _wa_choice_npcs = {ch.get("npc") for ch in project.raw.get("choice", []) if ch.get("npc")}
    for i, n in enumerate(project.raw.get("npc", [])):
        _check_window_attrs(f"[[npc]] {n.get('name') or '#' + str(i)}", n, lock="yes",
                            default_body=_text.DEFAULT_SILENT_TALK)
        if n.get("lock") is False and n.get("name") in _wa_choice_npcs:
            problems.append(f"[[npc]] {n.get('name')!r}: lock = false with an attached [[choice]] "
                            f"-- a choice menu NEEDS the lock (the d-pad would move the character "
                            f"under the menu; stock wraps every choice). Drop lock = false.")
    for j, ev in enumerate(project.raw.get("event", [])):
        # the lock default is trigger-shaped: a press body locks (stock's 100.0% talk-handler
        # law), a tread body stays free (the toast idiom = stock's passive banners)
        _check_window_attrs(f"[[event]] #{j}", ev, actor=_wa_ev_actor, lock="yes",
                            lock_default=((ev.get("trigger") or "walk") == "action"))
    def _entrance_vals(v):
        vals = [v] if isinstance(v, int) and not isinstance(v, bool) else v
        if not (isinstance(vals, list) and vals
                and all(isinstance(e, int) and not isinstance(e, bool) and 0 <= e <= 0x7FFF
                        for e in vals)):
            return None
        return [int(e) for e in vals]
    for k, h in enumerate(project.raw.get("on_entry", [])):
        if isinstance(h, dict):
            _check_window_attrs(f"[[on_entry]] #{k}", h, actor=_wa_ev_actor, lock="lock-only")
            if h.get("entrance") is not None and _entrance_vals(h["entrance"]) is None:
                problems.append(f"[[on_entry]] #{k} entrance must be an entrance id (0..32767) or "
                                f"a list of them -- the arrival D8:2 values this beat fires for")
    # [player] locked_entrances -- arrive-locked entry (stock's entrance-gated grant). The grant
    # is withheld for these entrance ids, so for EVERY one of them some story-UNGATED [[on_entry]]
    # hook (whose own `entrance` gate is absent or covers it) must carry the grant tail -- else
    # the player arrives frozen forever. Prefer an entrance-gated hook: an ungated one also fires
    # on plain entries, where its lock bracket interleaves with a load [cutscene]'s (the first
    # EnableMove frees the player mid-scene -- the WINSTYLE intro-dim leak). Synth-only.
    _le = (project.raw.get("player") or {}).get("locked_entrances")
    if _le is not None:
        _le_vals = _entrance_vals(_le) if isinstance(_le, list) else None
        if _le_vals is None:
            problems.append("[player] locked_entrances must be a non-empty list of entrance ids "
                            "(0..32767) -- the General_FieldEntrance values that arrive locked")
        elif _wa_verbatim:
            problems.append("[player] locked_entrances is synth-only -- a verbatim fork ships the "
                            "donor's own grant logic (gate a donor arrival with [[logic_edit]] "
                            "instead)")
        else:
            for e in _le_vals:
                def _covers(h):
                    he = h.get("entrance")
                    hv = _entrance_vals(he) if he is not None else None
                    return (isinstance(h, dict) and h.get("requires_flag") is None
                            and h.get("requires_scenario") is None
                            and (he is None or (hv is not None and e in hv)))
                if not any(_covers(h) for h in project.raw.get("on_entry", [])):
                    problems.append(f"[player] locked_entrances: entrance {e} has no [[on_entry]] "
                                    f"hook to hand control back (needs one with no "
                                    f"requires_flag/requires_scenario whose `entrance` is absent "
                                    f"or covers {e}) -- without it the player arrives frozen "
                                    f"forever.")
    for c, ch in enumerate(project.raw.get("choice", [])):
        _check_window_attrs(f"[[choice]] #{c}", ch, allow_dim=False,
                            actor=("no" if ch.get("npc") else _wa_ev_actor))
        if ch.get("bubble") and ("zone" not in ch or (ch.get("trigger") or "action") != "action"):
            problems.append(f"[[choice]] #{c} bubble (the \"!\" press prompt) needs a zone choice "
                            f"with trigger = \"action\"")
        if ch.get("npc") and ch.get("actor") is not None:
            problems.append(f"[[choice]] #{c}: an NPC-attached choice already attributes its window "
                            f"to that NPC -- drop `actor`")
        for oi, o in enumerate(ch.get("options", [])):
            _check_window_attrs(f"[[choice]] #{c} option {oi}", o, allow_dim=False,
                                window_close="polled")
    # [ate] -- the SECOND lane into content.choice.option_body (_apply_ate -> option_body), so its
    # rows honour `window`/`style`/`polled` exactly like a [[choice]] row and get exactly the same
    # rules from the same function. Before this they got NONE: a polled ATE reply shipped with
    # neither [NTUR] nor [NFOC] and validate said nothing, or -- with the default bubble style --
    # raised a bare ValueError out of content/event.polled_window in the middle of build_mod.
    # The [ate] TABLE itself is deliberately not swept: it wires only speaker/prompt/tail/options
    # (collect_text), so probing the presentation keys here would harvest them as accepted-but-inert.
    _ate_block = project.raw.get("ate")
    if isinstance(_ate_block, dict):
        _ate_rows = [o for o in _ate_block.get("options", []) or [] if isinstance(o, dict)]
        if len(_ate_rows) > _choice.MASK_ROWS and _choice.can_hide(_ate_rows):
            problems.append(f"[ate] has {len(_ate_rows)} rows and can leave some of them out (disabled, requires_flag). "
                            f"The game never shows the rows after the first {_choice.MASK_ROWS} of such a menu.")
        for oi, o in enumerate(_ate_block.get("options", []) or []):
            if isinstance(o, dict):
                _check_window_attrs(f"[ate] option {oi}", o, allow_dim=False,
                                    window_close="polled")
                if "warp" in o and not (isinstance(o["warp"], int) and o["warp"] > 0):
                    problems.append(f"[ate] option {oi} warp {o['warp']!r} must be a field id (a positive int), or "
                                    f"\"hub\" / \"end\" (back to the hub the story was started at)")
                # ...and its gift, as a [[choice]] option's (the same option_body compiles both): Check
                # said nothing here, so a bare "236" reached the build, which used to give item 2 x3
                for k in ("give_item", "remove_item"):
                    if k in o:
                        try:
                            _items.resolve(_event.item_pair(o[k])[0])
                        except (ValueError, IndexError, TypeError) as e:
                            problems.append(f"[ate] option {oi} {k}: {e}")
    for k, co in enumerate(project.raw.get("coop", [])):
        _check_window_attrs(f"[[coop]] #{k}", co, opcode_side=False)
    for k, p in enumerate(project.raw.get("prop", [])):
        if p.get("dialogue") is not None and not _wa_verbatim:
            # a readable prop is only WIRED on a verbatim fork (_verbatim_prop_messages /
            # _inject_verbatim_props); the synthesize call site passes no dialogue_text_id,
            # so the authored text would be dropped SILENTLY -- refuse with the true reason
            # instead of sweeping window attrs on a window that will never exist (the
            # turbo-page re-verify caught the sweep false-refusing exactly this shape).
            problems.append(
                f"[[prop]] #{k}: `dialogue` is only wired on a VERBATIM fork ([verbatim_eb]) "
                f"-- the synthesized field drops it silently, so this text would never "
                f"appear in-game. Move the line to an [[npc]] (a talkable actor), or fork "
                f"the donor --verbatim, where a readable prop ships a real tag-3 WindowSync.")
            continue
        _check_window_attrs(f"[[prop]] #{k}", p, opcode_side=False)
    for k, ch in enumerate(project.raw.get("chest", [])):
        _check_window_attrs(f"[[chest]] #{k}", ch, opcode_side=False, text_side=False)
    for k, sp in enumerate(project.raw.get("savepoint", [])):
        _check_window_attrs(f"[[savepoint]] #{k}", sp, opcode_side=False, text_side=False)
    _cs_blocks = _cutscene.blocks(project.raw.get("cutscene"))
    for _ci, cs in enumerate(_cs_blocks):
        # the ONE owner of a cutscene step's tail/style/window keys, cast or narration; labelled like
        # the per-scene rules below (plain "[cutscene]" for one scene, "[cutscene] #k" in a dispatch)
        _cs_lbl = "[cutscene]" if len(_cs_blocks) == 1 else f"[cutscene] #{_ci}"
        for _sk, s in enumerate(cs.get("steps") or []):
            if _cutscene.step_text(s) is not None:
                # a `say` step is a BLOCKING message (content/cutscene.py:365 -> event.message);
                # an `open` step is the ASYNC lane the multi-window verbs drive (:374), where a
                # hold is load-bearing and the window ledger already owns the missing-close case
                _check_window_attrs(f"{_cs_lbl} step {_sk}", s,
                                    actor=("cast" if cs.get("actors") else "no"),
                                    window_close=("async" if "open" in s else "sync"))
            elif cs.get("actors") and isinstance(s, dict) and s.get("tail") is not None:
                # a cast step that shows no window (walk/wait/close...): the tail code is still
                # judged, as the conductor rule this sweep replaced judged it on every cast step
                t = s["tail"]
                if not isinstance(t, str) or t not in _text.TAIL_CODES:
                    problems.append(f"{_cs_lbl} step {_sk} tail {t!r} is not a valid TAIL code "
                                    f"({', '.join(sorted(_text.TAIL_CODES))})")
    for _ci, cs in enumerate(_cs_blocks):
        # the [[cutscene]] DISPATCH (#13 v2): several scenes per field, each validated alone. A singleton
        # keeps the plain "[cutscene]" label (identical messages); plural blocks are labelled by index.
        lbl = "[cutscene]" if len(_cs_blocks) == 1 else f"[cutscene] #{_ci}"
        # the STORY-EVENT DIRECTOR keys (#13): beat gate (requires_*) + end-of-scene story advance (set_*) --
        # common to all three flavors (narration / actor / conductor), so validated before the flavor split.
        _validate_story_writes(cs, lbl, story_names, problems,
                               scenario_key="set_scenario", flags_key="set_flags")
        rs = cs.get("requires_scenario")
        if isinstance(rs, str):
            try:
                _flags.resolve_scenario(rs)
            except ValueError as e:
                problems.append(f"{lbl} requires_scenario: {e}")
        elif rs is not None and (isinstance(rs, bool) or not isinstance(rs, int)
                                 or not (0 <= rs <= _startup.SCENARIO_MAX)):
            problems.append(f"{lbl} requires_scenario must be 0..{_startup.SCENARIO_MAX} or an area "
                            f"name (got {rs!r})")
        if cs.get("after_battle") not in (None, True, False):
            problems.append(f"{lbl} after_battle takes true or false (got {cs.get('after_battle')!r})")
        elif cs.get("after_battle") and not _starts_battles(project.raw):
            problems.append(f"{lbl} after_battle = true, but nothing in this room starts a battle (an [encounter] "
                            f"or a [behavior] battle action): the scene would only ever play on entry")
        if cs.get("requires_flag") is not None and cs.get("requires_flag_clear") is not None:
            problems.append(f"{lbl} set requires_flag OR requires_flag_clear, not both (stack a second "
                            "condition on requires_scenario instead)")
        lm = cs.get("lock_menu")
        if lm is not None and not isinstance(lm, bool):
            problems.append(f"{lbl} lock_menu must be true/false (hold the main menu shut for the "
                            f"scene, the stock macro's DisableMenu pair; got {lm!r})")
        elif lm and cs.get("owns_control", True) is False:
            problems.append(f"{lbl}: lock_menu needs the control bracket -- drop owns_control = "
                            f"false or lock_menu (the menu pair lives inside the DisableMove "
                            f"bracket)")
        sl = cs.get("stay_locked")
        if sl is not None and not isinstance(sl, bool):
            problems.append(f"{lbl} stay_locked must be true/false (end the scene with the player "
                            f"still locked + the one-way stay-locked latch; got {sl!r})")
        elif sl:
            if cs.get("owns_control", True) is False:
                problems.append(f"{lbl}: stay_locked needs the control bracket -- drop owns_control "
                                f"= false or stay_locked (there is no lock to keep)")
            if cs.get("then_warp") is not None and _hometoml.WAY not in cs:   # home it warps only for who came from there
                problems.append(f"{lbl}: stay_locked with then_warp is redundant -- a warp already "
                                f"leaves without re-granting (the destination owns control); drop one")
        for rk in ("requires_flag", "requires_flag_clear"):
            rv = cs.get(rk)
            if rv is not None and (isinstance(rv, bool) or not isinstance(rv, int)):
                problems.append(f"{lbl} {rk} must be a gEventGlobal bit index or a [[flag]] name "
                                f"(got {rv!r})")
        # MIGRATION (#13 v3 -- the ONE actor mechanism, beta breaking change): the old type-overloaded
        # `actor` key (string = the removed loop-splice flavor; list = the conductor) is gone. One key,
        # one type: `actors = ["name", ...]`. Old step key `anim` -> `animation`; `exit_warp` -> `then_warp`.
        _migr = False
        if "actor" in cs:
            old = cs["actor"]
            hint = (f'actors = ["{old}"]' if isinstance(old, str)
                    else "actors = [" + ", ".join(f'"{a}"' for a in old) + "]" if isinstance(old, list)
                    else 'actors = ["<npc name>", ...]')
            problems.append(f"{lbl} `actor` was replaced by `actors` (a list -- the cast). Write {hint}; with "
                            f"a cast of one, steps need no per-step actor tag (they default to it).")
            _migr = True
        if "exit_warp" in cs:
            problems.append(f"{lbl} `exit_warp` was renamed `then_warp` (one end-warp key for every flavor).")
            _migr = True
        _steps_raw = cs.get("steps") if isinstance(cs.get("steps"), list) else []
        for _sk, s in enumerate(_steps_raw):
            if isinstance(s, dict) and "anim" in s:
                problems.append(f"{lbl} step {_sk}: `anim` was renamed `animation` "
                                f"(one gesture key for every flavor).")
                _migr = True
        if _migr:
            continue                                       # migration errors first; skip deeper checks
        cast = cs.get("actors")
        if cast is not None and (not isinstance(cast, list) or not cast
                                 or not all(isinstance(a, str) for a in cast)):
            problems.append(f"{lbl} actors must be a non-empty list of names -- "
                            f"actors = [\"<npc name or 'player'>\", ...]")
            continue
        if "trigger" in cs:
            _validate_talk_trigger(project, cs, problems, lbl=lbl, cast=cast)
        if cast:
            _validate_conductor(project, cs, problems, lbl=lbl)   # the cast scene (the conductor)
        else:
            steps = cs.get("steps")                        # narration: say / wait / set_flag only
            global_keys = ("say", "wait", "set_flag") + _cutscene.WINDOW_STEP_KINDS + _cutscene.EFFECT_STEP_KINDS
            actor_keys = ("walk", "path", "teleport", "animation", "turn", "face_player", "hide", "show", "stand",
                          "draw", "sheathe")
            if not isinstance(steps, list) or not steps:
                problems.append(f"{lbl} needs a non-empty steps = [ {{say=...}}, {{wait=...}}, ... ] list")
            else:
                for k, s in enumerate(steps):
                    present = [key for key in global_keys + actor_keys if key in s]
                    if len(present) != 1:
                        problems.append(f"{lbl} step {k} needs exactly one action ({' / '.join(global_keys)})")
                    elif present[0] not in global_keys:
                        problems.append(f"{lbl} step {k} uses {present[0]!r}, which needs a cast -- add "
                                        f"actors = [\"<npc name>\"] (the step then runs on that actor).")
                    else:
                        _effect_step_problems(s, present[0], f"{lbl} step {k}", problems, project)
                    # (step tail/style/window are checked by the window-attribute sweep above)
        # the multi-window ledger is conductor-level, so it runs for BOTH flavors
        _validate_window_scene(cs, problems, lbl=lbl)
        if "ate_mode" in cs and not cs.get("ate"):
            problems.append(f"{lbl} ate_mode is set but ate is not true -- set ate = true to style "
                            "this cutscene as a compulsory ATE (or drop ate_mode).")
        if cs.get("ate"):
            m = cs.get("ate_mode", _cutscene.ATE_DEFAULT_MODE)
            if not isinstance(m, int) or isinstance(m, bool) or not (0 <= m <= 255):
                problems.append(f"{lbl} ate_mode {m!r} must be an int 0..255 "
                                f"(1 = quiet no-icon auto-ATE, 6 = grey UNSKIPPABLE; ATE 0xD7 mode).")
        if "then_warp" in cs:
            tw = cs["then_warp"]
            if not (isinstance(tw, int) and not isinstance(tw, bool) and tw > 0):
                problems.append(f"{lbl} then_warp {tw!r} must be a field id (a positive int), the field to "
                                f"auto-return to when the scene ends (Field warp), or \"hub\" / \"end\" (back to "
                                f"the hub the story was started at).")
        te = cs.get("then_entrance")                       # which way in that warp arrives by (event.warp's entrance)
        if te is not None and "then_warp" not in cs:
            problems.append(f"{lbl} then_entrance needs then_warp -- it says by which entrance the party arrives "
                            f"in the field the scene ends in.")
        elif te is not None and not (isinstance(te, int) and not isinstance(te, bool) and 0 <= te <= 0x7FFF):
            problems.append(f"{lbl} then_entrance must be 0..32767 (got {te!r}) -- the entrance number of a "
                            f"[[player.arrival]] row in the field then_warp names.")
    if len(_cs_blocks) > 1:
        # the DISPATCH rule: several scenes on one field must be a real beat dispatch -- pairwise-DISTINCT
        # story gates, else two control-locking scenes fire on the same load. (Several CAST scenes are fine:
        # the shared tag-state continues each actor's tag numbering across blocks.)
        _gates = {}
        for _ci, cs in enumerate(_cs_blocks):
            if "trigger" in cs:                            # a talk-started scene never fires on the load
                continue
            key = (cs.get("requires_scenario"), cs.get("requires_flag"), cs.get("requires_flag_clear"))
            if key in _gates:
                what = "both UNGATED" if key == (None, None, None) else f"the same gate {key}"
                problems.append(f"[cutscene] #{_gates[key]} and #{_ci} have {what} -- a [[cutscene]] dispatch "
                                f"needs pairwise-distinct requires_scenario / requires_flag gates (else both "
                                f"scenes fire, and lock control, on the same load).")
            else:
                _gates[key] = _ci
        problems += cutscene_once_flag_problems(project)

    # [[mint]] -- a NEW additive GEO model id. resolve_mint() carries the full rule set (band >= 6000,
    # from XOR fbx, novel non-real name, valid group->type); surface its errors as build problems, and
    # catch a within-field id collision (two mints / a mint vs a real id the field also SetModels).
    mint_ids = []
    for i, mb in enumerate(project.raw.get("mint", []) or []):
        try:
            from .models import mint as _mint
            man = _mint.resolve_mint(mb)
            if man["id"] in mint_ids:
                problems.append(f"[[mint]] #{i}: id {man['id']} is declared twice in this field")
            mint_ids.append(man["id"])
            if man["source"] is None and man.get("fbx") and project.toml_path is not None:
                # the build reads this file; lint said "OK" and the build then died on a FileNotFoundError
                # traceback (boletta, before its generator script has run)
                fp = Path(man["fbx"])
                fp = fp if fp.is_absolute() else Path(project.toml_path).parent / fp
                if not fp.is_file():
                    problems.append(f"[[mint]] #{i}: fbx not found: {fp} -- put the model there first (or run "
                                    f"the script that generates it)")
        except Exception as e:
            problems.append(f"[[mint]] #{i}: {e}")
    return [_hometoml.as_written(project.raw, p) for p in problems]


def cutscene_once_flag_problems(project, names=None, pair="[cutscene] #{} and #{}") -> list[str]:
    """THE SHARED ONCE-FLAG RULE: two play-once [[cutscene]] blocks compiled on the SAME once-flag --
    whichever plays first sets the bit and the other never plays. Judged on the flag each block is
    compiled with (build_script's own resolution): a pinned ``flag`` (an int, or a [[flag]] / campaign
    NAME resolved through ``names`` + the field's [[flag]] table, as the load resolves it), else
    ``_FlagAlloc.cutscene(k)``. A replaying block (``once = false``) is compiled with NO once-flag, so it
    never shares one. A flag that does not resolve is another rule's error and is not judged here; a
    verbatim fork wires at most one scene, so it has no pair. ``pair`` words the two scenes (the
    Workspace tab says ``scene #a and scene #b``). Read-only over ``project.raw``."""
    raw = project.raw
    blocks = _cutscene.blocks(raw.get("cutscene"))
    once = [(k, cs) for k, cs in enumerate(blocks) if cs.get("once", True)]
    if "verbatim_eb" in raw or len(once) < 2 or not any("flag" in cs for _k, cs in once):
        return []                                  # auto picks never collide with each other
    name_map = dict(names or {})
    try:
        name_map.update(_flags.collect_flag_defs(raw))
    except (ValueError, TypeError):
        pass                                       # a broken [[flag]] table is load's error
    pinned = {}
    for k, cs in once:
        if "flag" in cs:
            try:
                pinned[k] = _flags.resolve(cs["flag"], name_map)
            except ValueError:
                continue
    alloc = _FlagAlloc.for_project(project)
    # the load resolves names before the allocator reads the project, so a pinned bit is reserved there
    alloc = _FlagAlloc(alloc.base, alloc.reserved | {f for f in pinned.values() if _flags.is_safe_custom(f)},
                       more=alloc.starts[1:], width=alloc.width)
    # a campaign member allows ONE auto scene (_FlagAlloc.cutscene), so there the advice is a pin
    fix = ("Give the later scene a flag of its own (flag = N) in this member's free band."
           if alloc.base is not None else
           "Give one of them a flag of its own (flag = N), or remove a pinned flag so the build "
           "picks one.")
    out, first = [], {}
    for k, cs in once:
        if "flag" in cs:
            if k not in pinned:
                continue
            idx = pinned[k]
        else:
            try:
                idx = alloc.cutscene(k)
            except BuildError:                     # a campaign member's 2nd+ auto scene: refused elsewhere
                continue
        if idx in first:
            out.append(f"{pair.format(first[idx], k)} play once on the same once-flag {idx} -- "
                       f"whichever plays first sets it, and the other never plays. {fix}")
        else:
            first[idx] = k
    return out


# Synthesize-path CONTENT blocks (build_script injects these). A VERBATIM fork ([verbatim_eb]) runs the
# donor's real .eb and BYPASSES build_script, so any of these authored on one is silently DROPPED at build --
# a verbatim fork already ships the donor's own NPCs/doors/cutscenes. ([encounter] is handled separately: on a
# verbatim fork it still feeds the battle BGM, it just doesn't inject the SetRandomBattles trigger. [[npc]],
# [[gateway]] and [[event]] are NOT here: a NEW self-contained NPC / exit / chest-trigger IS added to a verbatim
# fork -- seated below the donor's party-character band -- by _inject_verbatim_{npcs,gateways,events}.)
_VERBATIM_IGNORED_BLOCKS = {
    "marker": "[[marker]]",
    "ladder": "[[ladder]]", "jump": "[[jump]]", "platform": "[[platform]]", "savepoint": "[[savepoint]]",
    "ate": "[[ate]]", "object": "[[object]]", "bed": "[[bed]]",
}   # The content blocks whose injectors are called ONLY from inside build_script (an AST census of every
    # raw.get("<block>") read in this module, scout F10). Deliberately absent: [[qte]] / [[numeric_input]] /
    # [siege] / [behavior] (validate() REFUSES them on a verbatim fork), [shop] / [synthesis] (warned in
    # build_field), and [[sps]] / [encounter] / a cast [cutscene] / the field-load hooks (wired on BOTH paths).
    # NOT here: [music] REPLACES the donor BGM in place; a [[choice]] with `npc =` is wired to that NPC's talk
    # (a zone [[choice]] with no `npc` is still unwired -- warned separately in lint_logic). A MULTI-ACTOR
    # [cutscene] (actor = [...]) IS wired (a below-band conductor, _inject_verbatim_conductor) -- only a
    # single-actor / narration cutscene stays unwired (warned below in lint_logic). [[bed]] is listed whole:
    # unlike a [[choice]], an NPC-offered bed is NOT wired on a verbatim fork -- that NPC keeps its plain talk.


def lint_logic(project: FieldProject) -> list[str]:
    """What :func:`_lint_logic` finds, in the words of the file: a ``[journey_menu]`` is compiled as a ``[[choice]]``."""
    return [_hometoml.as_written(project.raw, note) for note in _lint_logic(project)]


def _lint_logic(project: FieldProject) -> list[str]:
    """Story/flag sanity checks on the merged project -- catch logic/content that silently can't work as rooms
    grow. Advisory (returned as build warnings; the `lint` CLI exits non-zero on any). Checks:
      * synthesize-path content authored on a VERBATIM fork (silently dropped -- the donor's real .eb runs);
      * a `requires_flag` (appears/fires when SET) that NO event ever sets -> dead content;
      * an explicit flag index that collides with an auto-allocated `once`-event flag (base 200+);
      * two solid rows standing closer than their collision reaches allow (:mod:`ff9mapkit.crowding`);
      * duplicate entity names (the scene<->field merge key would be ambiguous)."""
    raw = project.raw
    out = list(raw.get(_hometoml.NOTES) or [])             # [journey_menu], `journey` rows and the ways home
    menus_of: dict = {}
    for c, ch in enumerate(raw.get("choice", []) or []):
        if isinstance(ch, dict) and ch.get("npc"):
            menus_of.setdefault(ch["npc"], []).append(f"[[choice]] #{c}")
    for who, mine in menus_of.items():
        if len(mine) > 1:
            out.append(f"NPC {who!r} has {len(mine)} menus ({', '.join(mine)}): only {mine[-1]} opens when the player "
                       f"talks to them. Put the rows into one, or give the other to somebody else.")
    for j, ev in enumerate(raw.get("event", []) or []):
        if ev.get("message") == "..." and not (ev.get("received") and "give_item" in ev):
            out.append(f"[[event]] {ev.get('name') or '#' + str(j)}: message is still the drawn-zone "
                       f"placeholder '...' -- it ships as a literal '...' popup. Word it (the Editor "
                       f"form, or right-click the quad -> Set message...), or make it a received item "
                       f"box (give_item + received). (advisory)")
    _su_donor = startup_rewrites_story(raw)         # [startup] is right at the fork's own id, harm in place
    if _su_donor is not None:
        out.append(f"[startup] sets the story beat every time the room loads: keep it for a deploy at this fork's own "
                   f"id, and remove it before deploying in place on field {_su_donor}, where it would rewrite the story "
                   f"progress of every save that enters. (advisory)")
    if "verbatim_eb" in raw:                       # a verbatim fork runs the donor's real .eb (build_script,
        dropped = [lbl for key, lbl in _VERBATIM_IGNORED_BLOCKS.items() if raw.get(key)]   # which injects these,
        if dropped:                                                                        # is bypassed)
            out.append("verbatim fork: " + ", ".join(dropped) + (" is" if len(dropped) == 1 else " are")
                       + " ignored -- the field runs the donor's real .eb, so the synthesize path that would "
                       "inject them is skipped. Author them on a synthesized / re-authorable field (a verbatim "
                       "fork already carries the donor's own NPCs / doors / cutscenes).")
        # a CAST cutscene (actors = [...]) IS wired on verbatim (the conductor); narration blocks are not,
        # and the verbatim channel wires only the FIRST cast block (its appended-.mes txid math is single-scene).
        _vb_cs = _cutscene.blocks(raw.get("cutscene"))
        if any(not _b.get("actors") for _b in _vb_cs):
            out.append("verbatim fork: a narration [cutscene] (no actors) is ignored -- only a CAST scene "
                       "(actors = [\"a\", \"b\", ...]) is wired on a verbatim fork; the donor's real .eb "
                       "carries its own cutscenes.")
        if sum(1 for _b in _vb_cs if _b.get("actors")) > 1:
            out.append("verbatim fork: only the FIRST cast [[cutscene]] is wired (the verbatim appended-text "
                       "channel carries one scene); later cast blocks are ignored here.")
        if raw.get("encounter"):
            out.append("verbatim fork: [encounter] does NOT add random battles here -- the SetRandomBattles "
                       "trigger is injected only on the synthesize path (bypassed by a verbatim fork). The "
                       "donor's own encounters still play; on a verbatim fork [encounter] only sets the battle "
                       "BGM. Fork re-authorable (or author a synthesized field) to ADD encounters.")
        npc_names = {n.get("name") for n in (raw.get("npc", []) or []) if n.get("name")}
        for c, ch in enumerate(raw.get("choice", []) or []):   # a ZONE [[choice]] (no npc=) isn't wired on verbatim;
            if ch.get("npc") not in npc_names:                 # an NPC-attached one IS (talk -> menu -> branch)
                out.append(f"verbatim fork: [[choice]] #{c} is a ZONE choice (no `npc =` naming an added [[npc]]) "
                           "-- only an NPC-attached [[choice]] is wired on a verbatim fork. Attach it to an "
                           "[[npc]] (set `npc = \"<name>\"`), or author the zone trigger on a synthesized field.")
    for i, n in enumerate(raw.get("npc", []) or []):   # a bare NPC (no model/preset/archetype) CLONES the player
        if isinstance(n, dict) and not any(n.get(k) not in (None, "")
                                           for k in ("model", "preset", "archetype")):
            who = n.get("name") or f"#{i}"
            out.append(f"NPC {who!r} has no model/preset -- it will CLONE THE PLAYER model (e.g. Zidane). "
                       f"Set preset = \"<character>\" or model = <id> for a different character. (Often a "
                       f"spatial marker placed in Blender whose [[npc]] logic was never authored.)")
    out += _lint_rotating_cast(raw.get("npc", []) or [])
    # two solid rows whose collision reaches overlap jam -- each reach read off the size the built script
    # gives that row (crowding.py, the one owner; the Workspace's Inspector draws the same pairs)
    out += [_crowding.lint_words(c) for c in _crowding.crowded(raw, base=project.base_dir)]
    enc = raw.get("encounter")                     # a model-bucket [encounter] scene crashes in-game (the picker
    # `scene` is the key that ARMS the block: _encounter_armed tests it alone, so a block
    # carrying only the tuning keys injects nothing. `scenes` counts as a tuning key here -- a pool with no
    # `scene` was silently inert with no warning at all (the pool feeds SetRandomBattles' 4 slots, it does
    # not stand in for `scene`), which is the same quiet-nothing as a bare freq.
    _tuning = ("freq", "battle_music", "scenes", "requires_flag", "requires_flag_clear")
    if isinstance(enc, dict) and enc.get("scene") is None and any(enc.get(k) is not None for k in _tuning):
        _inert = ", ".join(k for k in _tuning if enc.get(k) is not None)
        out.append(f"[encounter] has {_inert} but no scene -- it does nothing (scene is the battle this "
                   f"field runs; the others only tune it, and `scenes` does NOT substitute for it). Set a "
                   f"Battle scene id (or name), or clear the section.")
    if isinstance(enc, dict) and (enc.get("scene") is not None                # hides these, but a hand-authored
                                  or enc.get("scenes") is not None):          # id can still slip)
        from . import catalog as _cat
        try:                                       # the PLURAL pool is checked too -- one bad slot in `scenes`
            _sid, _pool = resolve_encounter_scenes(enc)                       # is the same in-game null-ref
        except ValueError:
            pass                                   # an unresolvable name is a validate() PROBLEM (fatal), not a
        else:                                      # warning -- reported there with the field + the key
            _spell = enc.get("scenes") or []        # report the author's own spelling, judge the resolved id
            for _key, _val, _rid in ([("scene", enc.get("scene"), _sid)] if _sid is not None else []) + \
                                    [(f"scenes[{_k}]", _spell[_k], _r) for _k, _r in enumerate(_pool or [])]:
                if _cat.is_model_bucket_scene(_rid):
                    out.append(f"[encounter] {_key} {_val!r} -> {_cat.scene_name(_rid)} is a MODEL-BUCKET id "
                               f"(BSC_B3_*), not a fightable encounter -- it crashes in-game (InitBattleScene "
                               f"null-ref). Pick a real battle scene (the encounter picker hides the model bucket).")
    _auto = _FlagAlloc.for_project(project)    # mirror build_script's auto-allocation EXACTLY

    # flags that can ever become SET: event set_flag targets + each once-event's guard flag.
    settable, auto_once, explicit = set(), set(), set()
    counter = 0
    for ev in raw.get("event", []):
        if "set_flag" in ev:
            settable.add(int(ev["set_flag"][0])); explicit.add(int(ev["set_flag"][0]))
        if ev.get("once", True):                       # mirror build_script's auto-allocation exactly
            if "flag" in ev:
                settable.add(int(ev["flag"])); explicit.add(int(ev["flag"]))
            else:
                auto_once.add(_auto.event(counter))
            counter += 1
    # A CHEST LATCHES ITS OPENED-FLAG WHEN IT IS LOOTED, so it is a setter like any once-event, and its flag
    # is an authored one. It was in neither set: the documented pair (a chest sets the flag, an NPC appears on
    # it) warned "nothing here sets it", and a chest whose flag IS an automatic once-flag was never seen.
    chest_latch = {}                               # flag -> the chests that latch it
    for _k, _ch in enumerate(raw.get("chest", []) or []):
        _f = _ch.get("flag") if isinstance(_ch, dict) else None
        if isinstance(_f, int) and not isinstance(_f, bool):
            settable.add(_f); explicit.add(_f)
            chest_latch.setdefault(_f, []).append(f"[[chest]] #{_k}")
    for _ck, cs in enumerate(_cutscene.blocks(raw.get("cutscene"))):   # a cutscene also sets flags
        for step in cs.get("steps", []):                               # (set_flag steps + its own once-flag)
            if "set_flag" in step:
                settable.add(int(step["set_flag"][0])); explicit.add(int(step["set_flag"][0]))
        if cs.get("once", True):
            if "flag" in cs:
                settable.add(int(cs["flag"])); explicit.add(int(cs["flag"]))
            else:                                  # an AUTOMATIC flag, like an event's. It used to be filed
                auto_once.add(_auto.cutscene(_ck))  # under `explicit`, so an authored flag landing on it (a
                #                                     campaign member's block starts on it) raised no clash
        for p in cs.get("set_flags", []) or []:    # end-of-scene story advance (#13 director) sets bits too
            if isinstance(p, dict) and "flag" in p:
                settable.add(int(p["flag"])); explicit.add(int(p["flag"]))
    choice_counter = 0
    for ch in raw.get("choice", []):           # a choice option can set a story flag too
        for o in ch.get("options", []):
            if "set_flag" in o:
                settable.add(int(o["set_flag"][0])); explicit.add(int(o["set_flag"][0]))
        if "zone" in ch and (ch.get("trigger") or "action") == "walk":   # only walk-trigger uses a gate flag
            if "flag" in ch:
                settable.add(int(ch["flag"])); explicit.add(int(ch["flag"]))
            else:
                auto_once.add(_auto.choice(choice_counter))
                choice_counter += 1
    for gw in raw.get("gateway", []):          # a gateway's on-exit set_flags SETS story flags (#3 advance)
        for p in gw.get("set_flags", []) or []:
            if isinstance(p, dict) and isinstance(p.get("flag"), int) and int(p.get("value", 1)):
                settable.add(int(p["flag"])); explicit.add(int(p["flag"]))
    for co in raw.get("coop", []):             # a [[coop]] gate's whole OUTPUT is its set_flag (once latch
        if isinstance(co.get("set_flag"), int):  # or hold level -- either way it's the setter)
            settable.add(int(co["set_flag"])); explicit.add(int(co["set_flag"]))
    su = raw.get("startup")                    # [startup] presets a flag SET unconditionally at field load
    if isinstance(su, dict):
        for p in su.get("flags", []) or []:
            if isinstance(p, dict) and isinstance(p.get("flag"), int) and int(p.get("value", 1)):
                settable.add(int(p["flag"])); explicit.add(int(p["flag"]))
    for k, h in enumerate(raw.get("on_entry", [])):   # [[on_entry]] sets flags on entry + has a once-flag
        if not isinstance(h, dict):
            continue
        for p in h.get("set_flags", []) or []:
            if isinstance(p, dict) and isinstance(p.get("flag"), int) and int(p.get("value", 1)):
                settable.add(int(p["flag"])); explicit.add(int(p["flag"]))
        if h.get("once", True):
            if isinstance(h.get("flag"), int):
                settable.add(int(h["flag"])); explicit.add(int(h["flag"]))
            elif _auto.base is None:                   # campaign members need an explicit flag (build enforces)
                auto_once.add(_auto.on_entry(k))
    settable |= auto_once
    # THE BEHAVIOR TICKER IS A SETTER TOO. A [behavior] field's compiled ticker publishes
    # its own flags every pass -- the public_flags an author declares, and each pool's
    # `hireable` gate that a hire row's requires_flag reads. They are written by compiled
    # `.eb`, not by an [[event]], so without this every generated hire menu (i.e. EVERY
    # [siege]) false-positives as "nothing here sets it".
    from .content import behaviortoml as _bt
    settable |= _bt.published_flags(raw)        # already exception-safe
    # ... and so is a battle's `after` table: the story flags its dispatch body writes when the battle returns
    for _af, _av, _aw in _bt.battle_after_flags(raw):
        if _av:
            settable.add(_af); explicit.add(_af)

    # everything that READS a flag (require SET needs a setter; require CLEAR is fine by default).
    need_set = []
    for coll, label in (("npc", "NPC"), ("gateway", "gateway"), ("event", "event"), ("coop", "coop gate"),
                        ("bed", "[[bed]]")):
        for i, e in enumerate(raw.get(coll, [])):
            if not isinstance(e, dict):
                continue
            gf, gs = _gate_of(e)
            if gf is None:
                continue
            explicit.add(gf)
            who = e.get("name") or _gateway_to(e) or f"#{i}"
            if gs:
                need_set.append((gf, f"{label} {who!r}"))
    for _gi, _i, _row in _flags.gateway_later_rows(raw):   # a door's later destinations. No setter is asked for:
        if isinstance(_row.get("requires_flag"), int):     # until the flag is set the door leads to its own `to`,
            explicit.add(int(_row["requires_flag"]))       # so nothing is out of reach, and the setter is mostly a
    #                                                        scene in another room (lint_campaign does ask)
    out.extend(_lint_gateway_later(raw))
    for c, ch in enumerate(raw.get("choice", [])):     # a choice option hidden until its flag is SET
        for oi, o in enumerate(ch.get("options", [])):
            if "requires_flag" in o:
                explicit.add(int(o["requires_flag"]))
                story = _hometoml.story_of(o, project)     # (its row stands there twice: with the finished mark and without)
                who = f"choice #{c}, the row of story {story.id!r}" if story else f"choice #{c} option {oi}"
                if (int(o["requires_flag"]), who) not in need_set:
                    need_set.append((int(o["requires_flag"]), who))
    for k, h in enumerate(raw.get("on_entry", [])):    # an on_entry beat gated on a flag being SET
        if isinstance(h, dict) and isinstance(h.get("requires_flag"), int):
            explicit.add(int(h["requires_flag"]))
            if h.get("requires_set", True):
                need_set.append((int(h["requires_flag"]), f"on_entry #{k}"))
    if isinstance(raw.get("encounter"), dict):         # random battles switched by a story flag: requires_flag
        gf, gs = _gate_of(raw["encounter"])            # (battles only once SET) needs a setter, like a gate
        if gf is not None:
            explicit.add(gf)
            if gs:
                need_set.append((gf, "[encounter] random battles"))

    # flags a SIBLING campaign member sets (threaded by build_campaign): a cross-field gate -- one field's
    # cutscene opens another field's door -- is the campaign norm, and the campaign-tier lint owns the
    # true dangling check; without this the member-scoped check false-positives every cross-member gate.
    settable |= project.external_settable
    # a [[mechanism]] SETS its flag when pulled -- from its own press zone or a [[choice]] / [ate] option that names it
    _pulled = {ref for _w, ref, _o in _mechanism_refs(raw) if isinstance(ref, str)}
    for _m in raw.get("mechanism") if isinstance(raw.get("mechanism"), list) else []:
        if (isinstance(_m, dict) and isinstance(_m.get("flag"), int)
                and (_m.get("zone") or (isinstance(_m.get("name"), str) and _m["name"] in _pulled))):
            settable.add(int(_m["flag"]))
    _preset = {p.get("flag") for p in ((raw.get("startup") or {}).get("flags") or [])
               if isinstance(p, dict) and p.get("value", 1) not in (0, False)} if isinstance(raw.get("startup"), dict) else set()
    for _m in raw.get("mechanism") if isinstance(raw.get("mechanism"), list) else []:
        if (isinstance(_m, dict) and isinstance(_m.get("flag"), int) and not isinstance(_m.get("flag"), bool)
                and int(_m["flag"]) not in settable and _m["flag"] not in _preset):
            out.append(f"[[mechanism]] {_m.get('name')!r}: nothing pulls it (no zone, no option names it) and nothing "
                       f"sets its flag {_m['flag']} -- it never changes. Give it a zone or a [[choice]] option, or set "
                       f"the flag from another field (a campaign member). (advisory)")
    out.extend(_lint_mechanism_flags(raw))
    if project.member is not None and any(flag not in settable for flag, _who in need_set):
        settable |= project.member.settable                # a room that is checked by itself: read the others now
    if project.ask_settable is not None and any(flag not in settable for flag, _who in need_set):
        settable |= project.ask_settable()
    for flag, who in need_set:
        if flag not in settable:
            out.append(f"{who} requires flag {flag}, but nothing here sets it -- it can never appear/fire. "
                       f"Set it with a chest (flag = {flag}), an event, a choice option or a cutscene step "
                       f"(set_flag = [{flag}, 1]), or fix the flag index.")
    # The allocator already SKIPS flags the reservation net collects (flags.collect_safe_flag_indices);
    # this catches the lanes outside that net (e.g. a [[coop]] gate's set_flag) landing in an auto band.
    clash = sorted(explicit & auto_once)
    if clash:
        _from = (f"this member's flag block starts at {_auto.base}" if _auto.base is not None
                 else f"the auto bands start at {_event.EVENT_FLAG_BASE}")
        out.append(f"flag index(es) {clash} are used explicitly AND auto-allocated for a defaulted "
                   f"'once' block ({_from}) -- they will "
                   f"clash. Put an explicit `flag = N` on the defaulted blocks, or move the explicit "
                   f"flags out of the auto bands.")
    # ONE LATCH, ONE ROW. Two chests on one opened-flag open together: looting one leaves the other open and
    # empty. A chest sharing its flag with another row's once-flag couples the two the same way. Advisory:
    # "pick one of these two chests" is a real design, and it is built exactly like this.
    _once_rows = []
    for _j, _ev in enumerate(raw.get("event", []) or []):
        if isinstance(_ev, dict) and _ev.get("once", True) and "flag" in _ev:
            _once_rows.append((int(_ev["flag"]), f"event {(_ev.get('name') or '#' + str(_j))!r}"))
    for _j, _cs in enumerate(_cutscene.blocks(raw.get("cutscene"))):
        if _cs.get("once", True) and "flag" in _cs:
            _once_rows.append((int(_cs["flag"]), f"[[cutscene]] #{_j}"))
    for _j, _h in enumerate(raw.get("on_entry", []) or []):
        if isinstance(_h, dict) and _h.get("once", True) and isinstance(_h.get("flag"), int):
            _once_rows.append((int(_h["flag"]), f"[[on_entry]] #{_j}"))
    for _f, _whos in sorted(chest_latch.items()):
        if len(_whos) > 1:
            out.append(f"{' and '.join(_whos)} share opened-flag {_f} -- looting one leaves the other open "
                       f"and empty. Give each chest its own flag, unless picking one of them is the point. "
                       f"(advisory)")
        _also = [w for g, w in _once_rows if g == _f]
        if _also:
            out.append(f"{_whos[0]} uses opened-flag {_f}, which is also the once-flag of "
                       f"{', '.join(_also)} -- when either happens the other counts as done. Give the "
                       f"chest its own flag. (advisory)")
    for coll, label in (("npc", "NPC"), ("gateway", "gateway"), ("event", "event")):
        counts = {}
        for e in raw.get(coll, []):
            if e.get("name"):
                counts[e["name"]] = counts.get(e["name"], 0) + 1
        for nm, c in sorted(counts.items()):
            if c > 1:
                out.append(f"duplicate {label} name {nm!r} ({c}x) -- the scene<->field merge by name "
                           f"will be ambiguous; give each a unique name.")

    # #2 (FORK_FIDELITY.md): two doors on ONE spot -- a real if(flag){Field(A)}else{Field(B)} door written out as
    # 2+ [[gateway]] rows. Gates do not help: TreadQuad hands the tread to the first region that holds the player,
    # open or shut, so every row but one is dead (this used to ADVISE gating each). `later` is the form that works.
    for group in _gw.one_spot_groups(raw.get("gateway")):
        tos = ", ".join(str(_gateway_to(g)) for _i, g in group)
        dead = "the other is" if len(group) == 2 else "the others are"
        out.append(f"{len(group)} gateways share one zone (exits to {tos}) -- the game asks only one door per spot, "
                   f"whether its gate is open or shut, so {dead} dead and opposite requires_flag / "
                   f"requires_flag_clear gates do not help. Write one [[gateway]]: `to` is where it leads first, and "
                   f"later = [{{ requires_flag = <flag>, to = <field id> }}] where it leads once a flag is set. "
                   f"(FORK_FIDELITY.md #2)")

    # #5 (FORK_FIDELITY.md): a carried TALKABLE object whose donor dialogue isn't carried -> WRONG/missing
    # text in the fork. A plain import (no --carry-text) keeps a self-contained talk handler (a bare
    # WindowSync) but doesn't ship its words, so the WindowSync points at the donor txid. (The build remaps a
    # carried window to the [carry_text] band; an UN-carried one keeps the donor txid.) That txid still shows
    # the donor's line when the fork's text block IS the donor's real block and the fork's own .mes does not
    # write it (_donor_text_served) -- the base game serves it. The dangling-PLAYER-tag softlock half of #5 is
    # already a build-blocking validate() problem.
    objs = raw.get("object", [])
    if objs:
        try:
            carried = {e.donor_txid for e in project.carry_text_plan()}
        except Exception:
            carried = set()
        served, written = _donor_text_served(project)
        for ob in objs:
            binref = ob.get("bin")
            if not binref or not project.path(binref).is_file():
                continue
            shown = _entry_window_txids(project.path(binref).read_bytes(), ob.get("carry_tags"))
            uncarried = sorted(t for t in shown if t not in carried)
            if not served and uncarried:
                out.append(f"[[object]] {binref} ({ob.get('kind', 'object')}) shows dialogue the fork doesn't "
                           f"carry (donor txid {uncarried}) -- it will render WRONG/missing text in-game. Import "
                           f"with --carry-text (ships the donor's lines + remaps the windows), or author the line.")
            clobbered = [t for t in uncarried if t in written] if served else []
            if clobbered:
                out.append(f"[[object]] {binref} ({ob.get('kind', 'object')}) shows donor txid {clobbered}, which "
                           f"this field's own dialogue writes over on text_block {project.text_block} -- it will "
                           f"render WRONG/missing text in-game. Import with --carry-text (moves the donor's lines "
                           f"to their own txids + remaps the windows).")

    # #11 (FORK_FIDELITY.md): a VERBATIM-carried story-gated door (a [[gateway_carry]] entry) may open its own
    # window (e.g. "It's locked" -- 2 real fields: 352, 552). Its bytes ship verbatim, so the window keeps the
    # DONOR txid -- and the carry-text remap only touches [[object]]/[[player_func]] windows, not gateway
    # entries, so --carry-text can't fix it. Warn (don't silently ship wrong text); the faithful answer is
    # --verbatim (it ships the whole donor .mes, so the donor txid resolves) or authoring the line.
    for gc in raw.get("gateway_carry", []):
        binref = gc.get("bin")
        if not binref or not project.path(binref).is_file():
            continue
        shown = _entry_window_txids(project.path(binref).read_bytes())   # whole entry (grafted verbatim)
        if shown:
            out.append(f"[[gateway_carry]] {binref} (a story-gated door) shows its own dialogue (donor txid "
                       f"{sorted(shown)}) that a carry-text fork can't remap -- it will render WRONG/missing text. "
                       f"Use --verbatim (ships the whole donor .mes) or author the message.")

    out.extend(_lint_on_entry_learn(raw))
    # (a --verbatim fork now fires BOTH [startup] and [[on_entry]] -- state-advances AND narration messages
    # (the message is appended to the donor .mes above its txids, build._verbatim_on_entry_messages) -- so
    # there is no longer a verbatim-specific on_entry limitation to warn about.)

    # pre-choose: a choice's `default` can't sit at/after a greyed (`disabled`) row. The engine
    # (SetChooseParam) converts the absolute default into the AVAILABLE-row index, but Dialog then reads
    # it as ABSOLUTE -- so a default past a disabled row falls back to the first available row instead of
    # the one you meant. (Confirmed by an in-engine probe.) Warn rather than silently mis-highlight.
    for c, ch in enumerate(raw.get("choice", [])):
        d = ch.get("default")
        if isinstance(d, int) and d > 0:
            bad = [i for i, o in enumerate(ch.get("options", []))
                   if (o.get("disabled") or "requires_flag" in o or "requires_flag_clear" in o) and i <= d]
            if bad:
                out.append(f"[[choice]] #{c} default = {d} can't be honored: option(s) {bad} at/before it "
                           f"can be hidden, so FF9 highlights the first available row instead. Use default = 0 "
                           f"or don't hide rows before the default (engine limitation).")

    # dialogue that won't fit on screen. With wrapping ON, only an unbreakable over-wide word can
    # still overflow; with wrapping OFF, any hand-written line over the budget will run off-screen.
    wrap = _wrap_width(project)
    texts, authored = [], []          # (label, EXPANDED line) for width; (label, RAW) for markup
    for n in raw.get("npc", []):
        if "dialogue" in n:
            texts.append((f"NPC {n.get('name', '?')!r}", _text.with_speaker(n.get("speaker"), n["dialogue"])))
            authored.append((f"NPC {n.get('name', '?')!r}", n["dialogue"]))
    for ev in raw.get("event", []):
        if "message" in ev:
            texts.append((f"event {ev.get('name', '?')!r}", _text.with_speaker(ev.get("speaker"), ev["message"])))
            authored.append((f"event {ev.get('name', '?')!r}", ev["message"]))
    for _ck, _cb in enumerate(_cutscene.blocks(raw.get("cutscene"))):
        for k, s in enumerate(_cb.get("steps", [])):
            _line = _cutscene.step_text(s)
            if _line is not None:
                _lbl = f"cutscene #{_ck} say #{k}" if _ck else f"cutscene say #{k}"
                texts.append((_lbl, _text.with_speaker(s.get("speaker"), _line)))
                authored.append((_lbl, _line))
    for c, ch in enumerate(raw.get("choice", [])):
        authored.append((f"choice #{c} prompt", ch.get("prompt", "")))
        for o, opt in enumerate(ch.get("options", []) or []):
            authored.append((f"choice #{c} option #{o}", opt.get("text", "")))
            if opt.get("reply"):
                authored.append((f"choice #{c} option #{o} reply", opt["reply"]))
    # colour markup is checked on the RAW line -- by the time it reaches `texts` it is already expanded
    for who, src in authored:
        for prob in _text.markup_problems(src):
            out.append(f"{who}: {prob}")
        for prob in _text.space_after_glyph_problems(src):
            out.append(f"{who}: {prob}")
    for who, t in texts:
        if wrap is None:                       # wrapping disabled: every over-budget line overflows
            for ln in t.replace("[PAGE]", "\n").split("\n"):
                if _text.measure(ln) > _text.DEFAULT_WRAP_WIDTH:
                    out.append(f"{who} dialogue line is wider than the screen and [dialogue] wrap is "
                               f"off -- add line breaks (\\n) or enable wrapping. Line: {ln!r}")
        else:
            for ln in _text.overflow_lines(t, wrap):
                out.append(f"{who} has a word too wide to fit one line ({ln!r}) -- it will overflow; "
                           f"shorten it or raise [dialogue] wrap.")
    # DEPRECATION: `[cutscene] ate = true` is the OLD, unfaithful forced-ATE model -- a grey banner held over
    # THIS in-place cutscene. A real grey ATE WARPS you to a dedicated scene and back (verified vs 6 real grey
    # ATEs; see project-ff9-ate-system). Steer to the faithful trigger; the held-banner still builds (not an error).
    if any(_b.get("ate") for _b in _cutscene.blocks(raw.get("cutscene"))):
        out.append("[cutscene] ate = true is the OLD held-banner ATE styling (a grey banner over this in-place "
                   "cutscene) -- NOT how a real grey ATE works (it WARPS you to a scene, plays it, and warps you "
                   "back). For a faithful forced ATE use `[[gateway]] ate = true` (the warp-in trigger: banner "
                   "warning + centered title window, then the warp) + a plain [cutscene] + then_warp on the "
                   "destination field. This held-banner flavor still builds, but it isn't faithful.")

    # reference-data sanity (Info Hub): an [[npc]] model id / animation id the engine won't recognise.
    # A model NAME is handled by validate() (fatal); here we WARN on a raw id outside the known tables
    # (it may be valid -- the tables aren't a hard whitelist -- but a typo usually isn't).
    def _is_raw_int(v):
        return (isinstance(v, int) and not isinstance(v, bool)) or (isinstance(v, str) and v.strip().lstrip("-").isdigit())
    from .models.anim import _NEW_ANIM_KEY_BASE, _NEW_ANIM_KEY_MAX      # lazy: models.anim imports catalog
    mint_ids = {int(mb["id"]) for mb in (raw.get("mint", []) or []) if "id" in mb and _is_raw_int(mb["id"])}
    _own_clips: dict = {}                     # model id -> every id naming one of its clips (memo: the
                                              # join sweeps the whole ANH table, and blocks repeat models)

    def _playable_ids(mid):
        if mid not in _own_clips:
            ids = set()
            for a in (_catalog.animations_for_model(mid) or {}).values():
                ids.update(_catalog.animation_aliases(a))
            _own_clips[mid] = ids
        return _own_clips[mid]

    for i, n in enumerate(raw.get("npc", [])):
        who = f"[[npc]] {n.get('name', '#' + str(i))!r}"
        mv = n.get("model")
        if mv is not None and _is_raw_int(mv) and int(mv) not in mint_ids and _catalog.model(int(mv)) is None:
            out.append(f"{who} model id {int(mv)} isn't in the model table "
                       f"-- it may not render. Run `ff9mapkit models` to find a valid id/name.")
        # what THIS block's rig can play, so a wrong-model clip is caught offline (not as a frozen NPC).
        # strict=False: a half-typed model is validate()'s fatal, not this pass's business.
        rig = None
        if n.get("anims"):
            _rid = _blockmodel.resolve_block_model(n, strict=False).model
            rig = _catalog.model(_rid) if _rid is not None else None
        playable = _playable_ids(rig.id) if rig else set()
        for slot, aid in (n.get("anims") or {}).items():
            # the MINT BAND is registered at launch by a DictionaryPatch `3DModelAnimation` line, so it is
            # deliberately absent from the baked AnimationDB -- warning on it false-positives every minted clip
            if _is_raw_int(aid) and _NEW_ANIM_KEY_BASE <= int(aid) <= _NEW_ANIM_KEY_MAX:
                continue
            if _catalog.animation_name(aid) is None:
                out.append(f"{who} anims[{slot!r}] = {aid!r} isn't a known "
                           f"animation id. Run `ff9mapkit models <name>` to list a model's gestures.")
            elif playable and int(aid) not in playable:
                out.append(f"{who} anims[{slot!r}] = {_catalog.animation_name(aid)} ({int(aid)}) is not one of "
                           f"{rig.name}'s own clips -- a foreign rig's clip binds by bone name and can pose "
                           f"the model wrong. Run `ff9mapkit models {rig.name}` to list what it can play.")
    # [[prop]] pose: a held pose is a ONE-SHOT, so it belongs to the model's OWN form. A name only the
    # any-form join answers still builds (backward compat) -- but it plays a different skeleton's clip.
    for i, p in enumerate(raw.get("prop", [])):
        pv = p.get("pose")
        if not isinstance(pv, str) or pv.strip().isdigit():
            continue
        if p.get("prop") and _prop_archetypes.is_composite(p["prop"]):
            continue                               # a composite ships its parts' baked poses; pose= is inert
        try:
            pmid = _prop_archetypes.resolve(p["prop"])[0] if p.get("prop") else resolve_npc_model(p.get("model"))
        except (ValueError, KeyError, TypeError):
            continue                               # an unresolvable prop model is validate()'s problem
        if pmid is None:
            continue
        own = _catalog.own_form_gestures(pmid)
        cross = _catalog.animations_for_model(pmid)
        if pv not in own and pv in cross:
            rig = _catalog.model(pmid)
            out.append(f"[[prop]] {p.get('prop') or p.get('name') or '#' + str(i)!r} pose {pv!r} is a "
                       f"CROSS-FORM clip ({_catalog.animation_name(cross[pv])}) -- a different form code is a "
                       f"different skeleton, so a one-shot pose from it can twist the model. "
                       f"{rig.name if rig else pmid}'s own-form poses: {', '.join(sorted(own)) or 'none'}.")
    for _cb in _cutscene.blocks(raw.get("cutscene")):
        for k, s in enumerate(_cb.get("steps", [])):
            a = s.get("animation")
            if _is_raw_int(a) and _catalog.animation_name(int(a)) is None:
                out.append(f"[cutscene] step {k} animation id {a} isn't a known animation id "
                           f"(run `ff9mapkit models <character>` to list gestures).")
    return out


def lint_flag_bands(project: FieldProject) -> list[str]:
    """Warn when a RAW story-flag index lands in a reserved ``gEventGlobal`` region -- the Mognet lock
    band (8376-8511), the read-mail payload bytes (8512-8711), the byte-23 menu handshake, the
    worldmap-unlock bits, or the choice-mask scratch -- where a WRITE corrupts real save/engine state
    and a READ is meaningless. Named ``[[flag]]``s
    are already validated into the safe custom band (``flags.resolve_project_flags``); this catches the
    literal indices that bypass that path (``set_flag = [N, 1]`` / a hand-written once ``flag = N`` /
    ``requires_flag = N`` / a ``[[qte]]`` finale ``flag`` or ``result`` word). Lint-only -- NOT run
    during the build, so the golden output is byte- AND warning-identical."""
    raw = project.raw
    out: list[str] = []

    # THE PUBLIC-FLAG EXCEPTION: a [behavior] public_flag is DESIGNED to be written from
    # outside the compiled system (its docstring names a [[choice]] row's set_flag as the
    # intended writer -- the BTWAR/BTPOOL lever idiom), and it allocates inside the
    # blackboard band. Recompute this field's own public-flag indices through the same
    # deterministic allocation the bench generators rely on (slot numbers don't feed the
    # blackboard order) and sanction exactly those; any OTHER raw index in a reserved
    # band keeps the full warning. Best-effort: a raw that can't build falls back to
    # warning on everything, never crashing the lint.
    sanctioned: set[int] = set()
    _b = raw.get("behavior") or {}
    if _b.get("public_flags"):
        try:
            from .content import behaviortoml as _bt
            _fb = _bt.build(raw, npc_slots=_bt.placeholder_slots(raw),
                            npc_txids_by_name={n.get("name"): 0
                                               for n in raw.get("npc", []) or []},
                            behavior_txids={})
            if _fb is not None:
                sanctioned = {_fb.bb.flag(str(n)) for n in _b["public_flags"]}
                sanctioned.update(getattr(_fb, "pool_flags", {}).values())
        except Exception:                     # noqa: BLE001 -- validate owns refusals
            pass

    def _flag_index(v):
        """The flag index from a ``set_flag`` value -- ``[idx, val]`` (the documented shape) or a bare
        ``idx`` -- or None for an empty/odd value. Defensive so a malformed toml never crashes the lint."""
        if isinstance(v, (list, tuple)):
            return v[0] if v else None
        return v

    def _write(idx, who, own=False):
        try:
            idx = int(idx)
        except (TypeError, ValueError):
            return
        if idx in sanctioned:
            return                            # this field's own declared lever flag
        if own and idx < _flags.FIRST_SAFE_FLAG and not _flags.is_reserved(idx):
            # a field's OWN once-flag (a cutscene's or event's "has this run" bit) below the safe band is
            # probably a real story flag the game writes too -- SHOWCASE shipped `flag = 8100` and lint said
            # nothing. Writing a real story bit on purpose stays a plain set_flag, which this leaves alone.
            out.append(f"{who} keeps its once-flag at {idx}, below the custom band -- that bit may be a real "
                       f"story flag the game sets too, so the {who} could be skipped or re-fire. Use a named "
                       f"[[flag]] or an index >= {_flags.FIRST_SAFE_FLAG}. (advisory)")
            return
        if _flags.is_reserved(idx):
            r = _flags.bit_region(idx)
            if r.name == "siege_request_flags" and raw.get("siege"):
                # [siege]'s own war council: the kit reserves this lane FOR it, and desugar writes these
                # rows. The shipped siege example was warned of "save corruption" by its own output.
                return
            out.append(f"{who} writes story flag {idx}, inside FF9's reserved '{r.name}' region "
                       f"({r.meaning}) -- writing here corrupts real save/engine state. Use a named "
                       f"[[flag]] (auto-allocated into the safe band) or an index >= "
                       f"{_flags.FIRST_SAFE_FLAG}.")

    def _read(idx, who):
        try:
            idx = int(idx)
        except (TypeError, ValueError):
            return
        if _flags.MOGNET_LOCK_LO <= idx <= _flags.MOGNET_LOCK_HI:
            out.append(f"{who} gates on flag {idx}, in FF9's Mognet lock band (bits "
                       f"{_flags.MOGNET_LOCK_LO}-{_flags.MOGNET_LOCK_HI}) -- those are the letter one-shot "
                       f"locks set by every moogle field, so gating on them couples your logic to the "
                       f"player's Mognet progress. Gate on a named [[flag]] instead. (advisory)")

    for k, ev in enumerate(raw.get("event", [])):
        who = f"event {ev.get('name', '#' + str(k))!r}"
        if "set_flag" in ev:
            _write(_flag_index(ev["set_flag"]), who)
        if "flag" in ev and ev.get("once", True):
            _write(ev["flag"], who, own=True)
        gf, _gs = _gate_of(ev)
        if gf is not None:
            _read(gf, who)
    for _af, _av, _aw in _behaviortoml.battle_after_flags(raw):    # a battle's `after` story writes
        _write(_af, _aw)
    for k, co in enumerate(raw.get("coop", [])):
        who = f"[[coop]] gate {co.get('name', '#' + str(k))!r}"
        if "set_flag" in co:
            _write(_flag_index(co["set_flag"]), who)
        gf, _gs = _gate_of(co)
        if gf is not None:
            _read(gf, who)
    for k, n in enumerate(raw.get("npc", [])):
        gf, _gs = _gate_of(n)
        if gf is not None:
            _read(gf, f"NPC {n.get('name', '#' + str(k))!r}")
    for p in raw.get("prop", []):                 # props gate exactly like NPCs (same _gate_of read path)
        gf, _gs = _gate_of(p)
        if gf is not None:
            _read(gf, f"prop {p.get('prop', p.get('name', '?'))!r}")
    for k, bd in enumerate(raw.get("bed", []) or []):   # a bed's gate reads a flag (it writes none)
        if isinstance(bd, dict):
            gf, _gs = _gate_of(bd)
            if gf is not None:
                _read(gf, f"[[bed]] {bd.get('name', '#' + str(k))!r}")
    for gw in raw.get("gateway", []):
        gf, _gs = _gate_of(gw)
        if gf is not None:
            _read(gf, f"gateway -> {_gateway_to(gw)}")
        for _g, _i, row in _flags.gateway_later_rows({"gateway": [gw]}):
            _read(row.get("requires_flag"), f"gateway -> {_gateway_to(gw)} later -> {_gateway_to(row)}")
        for i, p in enumerate(gw.get("set_flags", []) or []):   # on-exit story advance (set/clear bits)
            if isinstance(p, dict) and "flag" in p:
                _write(p["flag"], f"gateway -> {_gateway_to(gw)} set_flags #{i}")
    if isinstance(raw.get("encounter"), dict):           # the random battles' story-flag switch reads a flag
        gf, _gs = _gate_of(raw["encounter"])
        if gf is not None:
            _read(gf, "[encounter]")
    for _ck, cs in enumerate(_cutscene.blocks(raw.get("cutscene"))):
        for j, s in enumerate(cs.get("steps", [])):
            if "set_flag" in s:
                _write(_flag_index(s["set_flag"]), f"cutscene step #{j}")
        if "flag" in cs and cs.get("once", True):
            _write(cs["flag"], "cutscene", own=True)
        for i, p in enumerate(cs.get("set_flags", []) or []):   # end-of-scene story advance (#13 director)
            if isinstance(p, dict) and "flag" in p:
                _write(p["flag"], f"cutscene set_flags #{i}")
    for c, ch in enumerate(raw.get("choice", [])):
        if "flag" in ch and (ch.get("trigger") or "action") == "walk":
            _write(ch["flag"], f"choice #{c}")
        for oi, o in enumerate(ch.get("options", [])):
            if "set_flag" in o:
                _write(_flag_index(o["set_flag"]), f"choice #{c} option {oi}")
            if "requires_flag" in o:
                _read(o["requires_flag"], f"choice #{c} option {oi}")
    _mrows = raw.get("mechanism")
    for k, m in enumerate(_mrows if isinstance(_mrows, list) else []):     # a lever's state bit: the pull writes it
        if isinstance(m, dict) and "flag" in m:
            _write(m["flag"], f"[[mechanism]] {m.get('name', '#' + str(k))!r}")
    su = raw.get("startup")                            # [startup] presets assert real flags by design, but
    if isinstance(su, dict):                           # a preset into a RESERVED region still corrupts state
        for i, p in enumerate(su.get("flags", []) or []):
            if isinstance(p, dict) and "flag" in p:
                _write(p["flag"], f"[startup] preset #{i}")
    for k, h in enumerate(raw.get("on_entry", [])):    # [[on_entry]] beats write (set_flags / once-flag)
        if not isinstance(h, dict):                     # + read (requires_flag) story flags
            continue
        for i, p in enumerate(h.get("set_flags", []) or []):
            if isinstance(p, dict) and "flag" in p:
                _write(p["flag"], f"[[on_entry]] #{k} set_flags #{i}")
        if "flag" in h and h.get("once", True):
            _write(h["flag"], f"[[on_entry]] #{k} once-flag")
        if "requires_flag" in h:
            _read(h["requires_flag"], f"[[on_entry]] #{k}")
    for k, q in enumerate(raw.get("qte", []) or []):   # [[qte]] finale writes: the flag bit + the result Int16
        if not isinstance(q, dict):
            continue
        who = f"[[qte]] {q.get('name', '#' + str(k))!r}"
        if "flag" in q:
            _write(q["flag"], f"{who} finale flag")
        try:
            r = int(q.get("result"))
        except (TypeError, ValueError):
            continue
        # the result Int16 spans bits r*8..r*8+15 -- flag ANY overlap with a reserved region
        hit = next((b for b in range(r * 8, r * 8 + 16) if _flags.is_reserved(b)), None)
        if hit is not None:
            reg = _flags.bit_region(hit)
            out.append(f"{who} result word (bytes {r}-{r + 1}) overlaps FF9's reserved "
                       f"'{reg.name}' region ({reg.meaning}) -- an Int16 write here corrupts "
                       f"real save/engine state. Pick a clear byte offset.")
    return out


def region_overlap_pairs(raw: dict) -> list[tuple]:
    """The TREADQUAD-LAW judge over a field's raw dict: every pair of tread-class zones whose
    bounding boxes genuinely overlap (shared edges are fine -- abutting zones are a normal
    layout). Each side of a pair is ``(kind, index, label)`` so a live canvas can mark the
    exact row; :func:`lint_region_overlaps` formats the same pairs into lint messages -- ONE
    owner of the judgment for both."""
    boxes: list = []          # ((kind, index, label), x1, z1, x2, z2)

    def _add_quad(key, pts):
        try:
            xs = [float(p[0]) for p in pts]
            zs = [float(p[1]) for p in pts]
        except (TypeError, ValueError, IndexError):
            return                                       # malformed zones are validate()'s problem
        if xs and zs:
            boxes.append((key, min(xs), min(zs), max(xs), max(zs)))

    def _add_rect(key, rect):
        try:
            x1, z1, x2, z2 = (float(v) for v in rect)
        except (TypeError, ValueError):
            return
        boxes.append((key, min(x1, x2), min(z1, z2), max(x1, x2), max(z1, z2)))

    for i, gw in enumerate(raw.get("gateway", [])):
        if "zone" in gw:
            _add_quad(("gateway", i, f"gateway -> {_gateway_to(gw) or '#' + str(i)}"), gw["zone"][:4])
    for i, ev in enumerate(raw.get("event", [])):
        if "zone" in ev:
            _add_quad(("event", i, f"event {ev.get('name', '#' + str(i))!r}"), ev["zone"][:4])
    for i, ch in enumerate(raw.get("choice", [])):
        if "zone" in ch and (ch.get("trigger") or "action") == "walk":   # action = tag-3, a separate class
            _add_quad(("choice", i, f"walk-choice #{i}"), ch["zone"][:4])
    for i, co in enumerate(raw.get("coop", [])):
        if str(co.get("mode", "once")).lower() == "hold":
            continue                                     # holds are looping CODE entries, not regions
        who = f"[[coop]] gate {co.get('name', '#' + str(i))!r}"
        if "zone" in co:
            _add_rect(("coop", i, f"{who} zone"), co["zone"])
        else:
            for key in ("plate_a", "plate_b"):
                if key in co:
                    _add_rect(("coop", i, f"{who} {key}"), co[key])

    out: list[tuple] = []
    for a in range(len(boxes)):
        for b in range(a + 1, len(boxes)):
            ka, ax1, az1, ax2, az2 = boxes[a]
            kb, bx1, bz1, bx2, bz2 = boxes[b]
            if ax1 < bx2 and bx1 < ax2 and az1 < bz2 and bz1 < az2:      # strict: shared edges OK
                out.append((ka, kb))
    return out


def lint_region_overlaps(project: FieldProject) -> list[str]:
    """THE TREADQUAD LAW (in-game 2026-07-12): ``EventEngine.TreadQuad`` returns the FIRST active
    region whose quad contains the player -- the engine delivers exactly ONE tread event per frame,
    so overlapping tread regions (gateways, walk-events, walk-choices, [[coop]] plates/zones)
    silently STARVE each other: whichever arms earlier in the scan wins every frame it contains the
    player. Advisory + lint-only; the judgment itself is :func:`region_overlap_pairs` (shared with
    the Workspace's live region canvas). Two gateways on exactly ONE spot are :func:`lint_logic`'s finding,
    which says what to write instead, so they are not reported a second time here."""
    one_spot = [{i for i, _gw_row in group} for group in _gw.one_spot_groups(project.raw.get("gateway"))]
    out = []
    for ka, kb in region_overlap_pairs(project.raw):
        doors = ka[0] == kb[0] == "gateway"
        if doors and any({ka[1], kb[1]} <= spot for spot in one_spot):
            continue
        fix = ("Separate the zones -- or, for one door that leads elsewhere once a flag is set, write one "
               "[[gateway]] with `later`." if doors else "Separate the zones.")
        out.append(f"{ka[2]} and {kb[2]} OVERLAP -- the engine fires ONE tread region per frame "
                   f"(first active match wins), so the later-armed one is silently starved "
                   f"wherever they overlap. {fix}")
    return out


def lint_edited_lines(project: FieldProject) -> list[str]:
    """A saved ``[[logic_edit]]`` that rewrites a DIFFERENT character's line in another language
    (:func:`logic_edit.mislanded_text_edits`): the Workspace wrote these before it paired line numbers per
    language, and nothing about one looks wrong -- its ``old`` guard was read from the wrong line too."""
    edits = [e for e in project.logic_edits() if isinstance(e, dict)]
    if not any(e.get("kind") == "text" for e in edits) or "verbatim_eb" not in project.raw:
        return []
    from .content import verbatim as _vb
    from .logic_edit import mislanded_text_edits
    try:
        bad = mislanded_text_edits(edits, _vb.lang_txid_maps(project))
    except Exception:                                      # noqa: BLE001 -- an unreadable script is validate()'s
        return []
    langs: dict = {}
    for e in bad:
        langs.setdefault(e["txid"], []).append(e["lang"])
    return [f"[[logic_edit]] your change to line {t} also overwrites another character's line in {', '.join(ls)}: "
            f"the line has a different number there. Change the line again in Script (verbatim .eb) and save, which "
            f"puts this right. (advisory)" for t, ls in sorted(langs.items())]


def _donor_doors(project: FieldProject) -> list[dict]:
    """The donor's own doors a fork ships as CODE, which no block in the file shows: ``[{"region", "to"}]``, one per
    door, ``region`` its SetRegion points and ``to`` ``{donor destination: where it leads now}`` (a story-gated door
    can have several). A ``[verbatim_eb]`` fork's come from its script, a re-authorable fork's from its
    ``[[gateway_carry]]`` sidecars. A door a ``[[logic_edit]]`` reaches into is left out: the author changed it, and
    what it does now is not read here. A file that is missing or unreadable is validate()'s problem: no doors."""
    from . import eventscan as _es
    from .content import object as _object
    from .eb.disasm import iter_code
    raw = project.raw
    doors: dict = {}

    def _table(v) -> dict:
        try:
            return {int(k): int(n) for k, n in (v or {}).items()}
        except (TypeError, ValueError, AttributeError):
            return {}

    spec = raw.get("verbatim_eb")
    if isinstance(spec, dict) and isinstance(spec.get("bin"), str):
        try:
            rows = _es.scan_gateways(project.path(spec["bin"]).read_bytes())
        except Exception:                                  # noqa: BLE001 -- an unreadable script has no doors to show
            rows = []
        edited = {e.get("entry") for e in project.logic_edits() if isinstance(e, dict)}
        moved = _table(spec.get("retarget"))
        for r in rows:
            if r["entry"] not in edited:
                d = doors.setdefault(("verbatim", r["entry"]), {"region": r["region"], "to": {}})
                d["to"][r["to"]] = moved.get(r["to"], r["to"])
    for n, gc in enumerate(_toml_rows(raw, "gateway_carry")):
        try:
            blob = _read_donor_code(project, "gateway_carry", "bin", gc["bin"])
            code = [i for _tag, s, e in _object.entry_blob_funcs(blob) for i in iter_code(blob, s, e)]
        except Exception:                                  # noqa: BLE001 -- as above
            continue
        moved = _table(gc.get("retarget"))
        region = next((pts for i in code if i.op == _es.SETREGION_OP
                       for pts in [_es._region_points(i)] if len(pts) >= 3), None)
        tos = [i.imm(0) for i in code if i.op == _es.FIELD_OP and i.imm(0) is not None]
        if region and tos:
            doors[("carry", n)] = {"region": region, "to": {int(x): moved.get(int(x), int(x)) for x in tos}}
    return list(doors.values())


def lint_donor_door_overlaps(project: FieldProject) -> list[str]:
    """THE TREADQUAD LAW against the DONOR's doors: an authored gateway, walk-on event or walk-on choice whose zone
    overlaps a door the fork still carries. :func:`region_overlap_pairs` compares only the rows in the file, and a
    donor door is not one -- its zone often starts well before the doorway it is drawn at, so a gateway put "at the
    doorway" never fires and the player lands in the real game (field 1911's door to 1907, played 2026-12-21).
    A door that leads where the gateway does is no loss and is not reported."""
    from . import floorplan as _floorplan
    doors = _donor_doors(project)
    if not doors:
        return []
    raw, out = project.raw, []
    rows = [("gateway", f"gateway -> {_gateway_to(gw)}", gw) for gw in _toml_rows(raw, "gateway")]
    rows += [("event", f"event {ev.get('name', '#' + str(i))!r}", ev)
             for i, ev in enumerate(_toml_rows(raw, "event"))]
    rows += [("choice", f"walk-choice #{i}", ch) for i, ch in enumerate(_toml_rows(raw, "choice"))
             if (ch.get("trigger") or "action") == "walk"]
    for kind, label, row in rows:
        zone = _zone_corners(row.get("zone"))
        if zone is None:
            continue
        for d in doors:
            if kind == "gateway" and set(d["to"].values()) == _gateway_dests(row):
                continue
            if not _floorplan.polys_overlap(zone, _hull([tuple(p) for p in d["region"]])):
                continue
            where = " / ".join(f"field {a}" if a == b else f"field {b} (retargeted from {a})"
                               for a, b in sorted(d["to"].items()))
            fix = ("Move the zone clear of it, or send that door to your room with retarget instead"
                   if kind == "gateway" else "Move the zone clear of it")
            out.append(f"{label} overlaps the original room's own door to {where} -- that door still works, and it "
                       f"can take the player first. {fix}. (advisory)")
    return out


def _zone_corners(zone):
    """A row's zone as distinct ``(x, z)`` corners in order round it, or None when it is not a readable polygon."""
    try:
        pts = list(dict.fromkeys((float(p[0]), float(p[1])) for p in zone))
    except (TypeError, ValueError, IndexError):
        return None
    return _hull(pts) if len(pts) >= 3 else None


def _hull(points) -> list:
    """The convex hull, counter-clockwise: a zone typed (or stored by the donor) in a crossed order still covers
    this area for the engine's corner-triangle test, near enough for an advisory overlap."""
    pts = sorted(set(points))

    def half(seq):
        h: list = []
        for p in seq:
            while len(h) >= 2 and ((h[-1][0] - h[-2][0]) * (p[1] - h[-2][1])
                                   - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0])) <= 0:
                h.pop()
            h.append(p)
        return h[:-1]
    return half(pts) + half(reversed(pts))


def lint_standing_in_gateways(project: FieldProject) -> list[str]:
    """An ``[[npc]]`` or ``[[chest]]`` standing inside a ``[[gateway]]`` zone: the player has to walk up to it to
    use it, and the exit takes them out of the room on the way. Not reported when the two are never there together
    (opposite states of one flag), nor for an exit that is always closed (``blocked`` with no flag or beat window:
    it turns the player back, and a guard in a closed doorway is a layout authors want)."""
    from .content.doorface import region_contains
    raw, out = project.raw, []
    names = _crowding._flag_names(raw)
    stood = [s for s in _crowding.standers(raw, base=project.base_dir)
             if not s.stock and s.key.split(":")[0] in ("npc", "chest")]
    for gw in _toml_rows(raw, "gateway"):
        zone = _zone_corners(gw.get("zone"))
        if zone is None:
            continue
        gate = _crowding._gate(gw, names)
        window = gw.get("blocked_scenario_min") is not None or gw.get("blocked_scenario_max") is not None
        if gw.get("blocked") and gate is None and not window:
            continue
        for s in stood:
            if gate and s.gate and gate[0] == s.gate[0] and gate[1] != s.gate[1]:
                continue
            if gw.get("blocked") and window and s.window is not None:
                continue                                   # both follow the story: they may well take turns
            if region_contains(s.xz[0], s.xz[1], gw["zone"]):       # the engine's own test, on the row's own order
                out.append(f"{s.label} stands inside the zone of gateway -> {_gateway_to(gw)} -- walking up to it "
                           f"can send the player out of the room. Move one of them. (advisory)")
    return out


@dataclass
class LintReport:
    """Every offline check in one structured pass (the ``ff9mapkit lint`` command). ``errors`` are fatal
    schema problems (a build can't proceed); the rest are advisory warnings grouped by what they're about.
    ``source`` notes how the walkmesh was resolved (custom scene / BG-borrow / not resolvable)."""
    errors: list = _dc_field(default_factory=list)        # validate(): schema / structural (build-blocking)
    logic: list = _dc_field(default_factory=list)         # lint_logic(): story flags, dialogue, dup names
    flags: list = _dc_field(default_factory=list)         # lint_flag_bands(): reserved-band flag use
    placement: list = _dc_field(default_factory=list)     # verify_walkmesh(): geometry/placement/layer/cutscene
    camera: list = _dc_field(default_factory=list)         # camera pitch outside the supported range
    unknown: list = _dc_field(default_factory=list)        # lint_unknown_keys(): typo'd keys the build ignores
    source: str = "?"

    @property
    def tagged(self) -> list:
        """The advisory slots in print order, each with its label -- THE one seam ``ff9mapkit lint`` and the
        deploy pre-flight iterate (a slot added to this class is printed by both, or by neither; each loop
        once carried its own tuple and the deploy one had silently dropped ``unknown``)."""
        return [("schema", self.unknown), ("logic", self.logic), ("flags", self.flags),
                ("placement", self.placement), ("camera", self.camera)]

    @property
    def warnings(self) -> list:
        return [w for _tag, items in self.tagged for w in items]

    @property
    def ok(self) -> bool:
        return not self.errors and not self.warnings


def _lint_scripts_toolchain(project: FieldProject, out: list) -> None:
    """Scripts-DLL toolchain gate: a ``[[playable]]`` custom ability with ``script = {template/body}`` mints a
    battle FORMULA that must be COMPILED into ``Memoria.Scripts.<Mod>.dll`` at build time, so it needs a C#
    compiler (``csc``). Surface a MISSING compiler at LINT (early + actionable) instead of letting the build die
    mid-compile (``_emit_scripts`` -> ``ScriptCompileError``). Only fires when the channel is actually used -- no
    scripted ability -> the whole thing is inert -> no requirement. This is a deliberate departure from lint's
    "install-free" rule (unlike the FF9 install, which lint never requires so you can author on a machine without
    the game): the compiler probe is cheap (a few dir globs) and the whole point is to fail early. Reported as a
    build-blocking error (a scripted field genuinely cannot build here). project-ff9-scripts-dll.
    ``[difficulty]`` compiles into the same DLL (the Overload hub), so it trips the same gate."""
    consumers = []                                        # what needs the compiler, for the error message
    pl = project.raw.get("playable")
    if pl is not None:
        try:
            specs = _playable.parse_all(pl)
            scripts = (_playable.script_seeds(specs) + _playable.field_script_seeds(specs)
                       + _playable.status_script_seeds(specs))
        except _playable.PlayableError:
            scripts = []                                  # a broken [[playable]] is already reported by validate()
        if scripts:
            names = ", ".join(sorted({str(s.get("name", "?")) for s in scripts}))
            consumers.append(f"scripted custom ability ({names})")
    if project.raw.get("difficulty") is not None:
        consumers.append("[difficulty] enemy scaling")
    if project.raw.get("rebalance") is not None:
        consumers.append("[rebalance] damage scaling")
    if project.raw.get("deathrules") is not None:
        consumers.append("[deathrules] game-over rules")
    if project.raw.get("lowhp") is not None:
        consumers.append("[lowhp] threshold")
    if not consumers:
        return                                            # the Scripts-DLL channel is inert on this field
    from .battle import scriptcompile as _scomp
    if _scomp.toolchain_available():
        return
    out.append(
        f"{' + '.join(consumers)} needs a C# compiler (csc) to build the mod scripts DLL "
        f"(Memoria.Scripts.<Mod>.dll), but none was found -- the build would fail at compile time. "
        f"Install Visual Studio Build Tools (Roslyn csc) or point $FF9_CSC at a csc.exe (the always-present .NET "
        r"Framework csc at C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe works too).")


def _player_model_problems(project: FieldProject) -> list:
    """``[player] model`` must resolve on a synthesized field, by the SAME call the build spends it through
    (:func:`build_script` -> :func:`resolve_npc_model`, which refuses an unknown name). Before this, validate
    never read the key: ``lint`` said OK on ``model = "freya"`` and only ``build`` refused it. A verbatim fork
    never reads the key at all (:func:`lint_player_arrivals` warns it is ignored), so it is not judged there."""
    pm = (project.raw.get("player") or {}).get("model")
    if pm is None or "verbatim_eb" in project.raw:
        return []
    try:
        resolve_npc_model(pm)
    except ValueError as e:
        return [f"[player] model: {e}{_player_model_hint(pm)}"]
    return []


def _player_model_hint(value) -> str:
    """A name the model table does not know but the archetype table does (``"freya"``, ``"moogle"``) -> the
    model to write instead. ``[player] model`` takes a model id or GEO name, like ``[[npc]] model``; the
    friendly names are ``[[npc]] preset``'s vocabulary."""
    try:
        mid = _archetypes.resolve(str(value).strip().lower())[0]
    except (ValueError, TypeError):
        return ""
    if mid is None:                                       # "zidane": the cloned avatar already is him
        return " -- the player is Zidane by default: leave model out"
    geo = getattr(_catalog.model(mid), "name", None)
    return (f" -- {str(value).strip()!r} is an archetype name; [player] model takes its model: "
            f"model = \"{geo}\" (or {mid})")


def lint_player_arrivals(project: FieldProject) -> list:
    """Field-LOCAL ``[[player.arrival]]`` checks (the cross-field inbound audit lives in
    ``campaign.lint_campaign`` (g2), which sees the whole edge graph):

    - ``[player] face`` / ``[[player.arrival]]`` on a VERBATIM fork are dead weight -- the verbatim
      composition ships the donor ``.eb`` whole (its own real arrival table) and never reads them.
    - a SELF-LOOP gateway (``to`` = this field's own id, the ARRTEST test-field idiom) whose ``entrance``
      has no arrival row silently falls through to the default spawn -- almost always a typo when the
      field bothered to author rows at all.
    - a SCENE that ends in this very room and names an entrance (``then_entrance``) no row serves: naming one
      is deliberate, so this one is reported even where there are no rows at all."""
    out = []
    player = project.raw.get("player") or {}
    rows = player.get("arrival") or []
    if "verbatim_eb" in project.raw:
        dead = [lbl for lbl, v in (("[[player.arrival]]", rows or None), ("[player] face", player.get("face")))
                if v is not None]
        if dead:
            out.append(f"{' + '.join(dead)} are IGNORED on a verbatim fork -- the donor .eb carries its own "
                       f"real per-door arrival table (use [[logic_edit]] to move a donor arrival)")
        steps = [f"[player] {k}" for k in ("footstep", "footstep_alt") if player.get(k) is not None]
        if steps:
            out.append(f"{' + '.join(steps)} {'is' if len(steps) == 1 else 'are'} IGNORED on a verbatim fork -- its "
                       f"player is the donor's own, with the donor's footstep sounds (re-registered by the donor's "
                       f"own after-battle code)")
        if player.get("model") is not None:              # build_script's re-skin is the synth path's alone
            out.append("[player] model is IGNORED on a verbatim fork -- its player is the donor's own; re-skin a "
                       "verbatim fork's player at import time with `ff9mapkit import <field> --swap-player <char>`")
        return out
    fid = project.field.get("id")
    covered = {int(r["entrance"]) for r in rows if isinstance(r, dict) and r.get("entrance") is not None}
    if rows and fid is not None:
        ways = []
        for gw in _toml_rows(project.raw, "gateway"):
            own = gw.get("entrance", 0)
            ways += [(r.get("to"), r.get("entrance", own)) for r in
                     [gw, *(r for _g, _i, r in _flags.gateway_later_rows({"gateway": [gw]}))] if _hometoml.WAY not in r]
        for to, ent in ways:
            try:
                ent = int(ent or 0)
            except (TypeError, ValueError):
                continue                                   # malformed entrance is validate()'s problem
            if isinstance(to, int) and to == int(fid) and ent not in covered:
                out.append(f"self-loop gateway (to = {to}, entrance {ent}) has no [[player.arrival]] row -- "
                           f"re-entering through it lands on the default [player] spawn. (advisory)")
    for cs in _cutscene.blocks(project.raw.get("cutscene")):
        ent = cs.get("then_entrance")
        if fid is not None and cs.get("then_warp") == int(fid) and isinstance(ent, int) and ent not in covered:
            out.append(f"the scene that ends in this room again (then_warp = {fid}, then_entrance {ent}) has no "
                       f"[[player.arrival]] row for it -- the party lands on the default [player] spawn. (advisory)")
    return out


def lint_entry_settle(project: FieldProject) -> list:
    """Field-local ``entry_settle`` honesty checks (the black-hold that hides the smooth-cam warp-in ease,
    ``content.entry_settle``):

    - on a VERBATIM fork the key is dead weight -- the verbatim composition ships the donor ``.eb`` whole
      (its own entry sequence already fills the pre-reveal time; forks don't need a settle).
    - ``"auto"`` is legal (the computed hold) -- report what it resolves to; any OTHER non-integer /
      a negative value is silently treated as off -- say so.
    - several ``[[camera]]`` multicam blocks with DIFFERENT nonzero values: the build applies the first
      (the settle is a Main_Init-wide hold, not per-camera)."""
    out = []
    cam_raw = project.raw.get("camera")
    blocks = ([cam_raw] if isinstance(cam_raw, dict)
              else [c for c in cam_raw if isinstance(c, dict)] if isinstance(cam_raw, list) else [])
    vals = [c.get("entry_settle") for c in blocks if c.get("entry_settle") is not None]
    if not vals:
        return out
    if "verbatim_eb" in project.raw:
        out.append("[camera] entry_settle is IGNORED on a verbatim fork -- the donor .eb carries its own "
                   "entry sequence (title/cast beats fill the pre-reveal time), so a fork needs no settle")
        return out
    for v in vals:
        if isinstance(v, bool):
            out.append(f"[camera] entry_settle = {str(v).lower()} is a boolean -- use a FRAME COUNT "
                       f"(true would hold ~1 frame = hides nothing; ~45 = the proven hub hold) or \"auto\"")
        elif _entry_settle.is_auto(v):
            try:                                       # surface what "auto" computes (informational)
                camera = resolve_camera(project)
                spawn = (project.raw.get("player") or {}).get("spawn") or (0, 0)
                n = _entry_settle.estimate_entry_settle(camera, spawn)
                d = _entry_settle.warp_in_delta_px(camera, spawn)
                out.append(f'[camera] entry_settle = "auto" resolves to {n} frames (warp-in delta '
                           f'{d:.0f}px, CameraStabilizer {_entry_settle.DEFAULT_STABILIZER}) (advisory)')
            except Exception:
                out.append(f'[camera] entry_settle = "auto": the camera is not resolvable offline -- '
                           f'the build will fall back to the proven default '
                           f'{_entry_settle.DEFAULT_ENTRY_SETTLE} (advisory)')
        elif not isinstance(v, int):
            out.append(f"[camera] entry_settle = {v!r} is not an integer frame count -- use whole "
                       f"frames (~45 = the proven hub hold) or \"auto\" (computed from the warp-in "
                       f"delta); any other string is skipped")
        elif v < 0:
            out.append(f"[camera] entry_settle = {v} is negative -- treated as OFF (0 disables)")
    good = [("auto" if _entry_settle.is_auto(v) else v) for v in vals
            if (isinstance(v, int) and not isinstance(v, bool) and v > 0) or _entry_settle.is_auto(v)]
    if len(set(good)) > 1:
        out.append(f"[[camera]] blocks carry different entry_settle values "
                   f"{sorted(set(good), key=str)} -- the settle is one field-wide hold, and the "
                   f"build applies the FIRST nonzero ({good[0]})")
    return out


def ships_field_mes(project: FieldProject) -> bool:
    """Would :func:`build_field` write ``field/<text_block>.mes`` for this project? Mirrors its two branches
    without building. A composed VERBATIM ``.eb`` (``[verbatim_eb] bin``) ships the donor's whole text as its
    base plus every appended channel, so it counts as a writer (the loud side). A synthesized field writes one
    exactly when :func:`collect_text` yields a body or a ``[carry_text]`` plan carries donor lines, or when it is on a
    block of its own (:data:`NO_LINES`); ``_write_field_mes`` skips any other empty body. Offline: no templates, no install. ``tests/test_lint.py`` pins
    it against what real builds write."""
    spec = project.raw.get("verbatim_eb")
    if spec and spec.get("bin"):
        return True
    return project.sole_text_block or bool(collect_text(project)[0]) or bool(project.carry_text_plan())


def _donor_text_served(project: FieldProject) -> tuple:
    """``(served, written)`` for a fork's un-carried donor windows. ``served``: does a donor txid still resolve to
    the DONOR's line? It does when ``text_block`` is the donor's real block, because the base game is always in
    the engine's text merge. ``written`` is the set of txids the field's own ``.mes`` puts on that block
    (:func:`collect_text`'s body plus the ``[carry_text]`` band); a donor window on one of those shows the
    field's line instead.

    The donor's block is known exactly when the project records a donor (:func:`donor_field_id`: a native,
    ``--editable`` or BG-borrow fork's ``source_field``, a verbatim one's ``[verbatim_eb] donor``). A
    BG-borrow or ``--editable`` toml written before import began to record it has none, so a REAL
    ``text_block`` is taken as the donor's: ``import`` sets it to the donor's block, or to the fork's own id
    when the donor can't be resolved. Anything unreadable gives ``(False, set())``, the loud side. (Only the
    synthesized path grafts ``[[object]]``s -- ``build_script`` -- so its ``collect_text`` layout is the one that
    matters here.)"""
    tb = project.text_block
    if not is_real_text_block(tb):
        return False, set()
    donor = _verbatim_donor_id(project)
    if donor is not None and _deploystack.EVENT_ID_TO_MES.get(donor) != tb:
        return False, set()                         # a recorded donor on some OTHER block: its lines are not here
    try:
        from .dialogue import parse_mes
        written = set(parse_mes(collect_text(project)[0])) | {e.new_txid for e in project.carry_text_plan()}
    except Exception:                               # noqa: BLE001 -- lint's never-crash contract: unknown is loud
        return False, set()
    return True, written


def lint_text_block(project: FieldProject) -> list:
    """OFFLINE finding (list[str]): does this field write dialogue onto a REAL FF9 location's ``text_block``?

    Needs NO game install -- it is a lookup in the bundled ``EVENT_ID_TO_MES`` table -- which is why it belongs
    in ``lint`` rather than only at deploy time. The base game is part of the engine's cumulative per-txid text
    merge, so custom text on a real block overwrites that location's own dialogue for the whole playthrough,
    with no stacked mod folder involved.

    A FORK is exempt: it carries its DONOR's text on the donor's own block, which is required rather than
    merely permitted (voice-acting clips resolve off the same mesID, and ``UniversalTextId``'s dual-language
    remap is keyed by a table of real mesIDs). So is a field whose build writes no ``.mes`` at all
    (:func:`ships_field_mes`): it only READS the block. That is a fork import without ``--carry-text``
    that records no donor key (an older BG-borrow or ``--editable`` toml) but keeps its donor's block. The deploy-time guard in :mod:`deploystack` is the AUTHORITATIVE one -- only it can see the live
    FolderNames stack, the cross-folder axis and the files a deploy really copies; this half needs none of them."""
    tb = project.text_block
    if not is_real_text_block(tb):
        return []
    donor = _verbatim_donor_id(project)
    if donor is not None and _deploystack.EVENT_ID_TO_MES.get(donor) == tb:
        return []                                   # a fork on its OWN donor's block -- correct, and required
    try:
        writes = ships_field_mes(project)
    except Exception:                               # noqa: BLE001 -- lint's never-crash contract: unknown is loud
        writes = True
    if not writes:
        return []                                   # nothing of this field enters the merge; it only reads the block
    return [f"[field] text_block {tb} is a REAL FF9 text block ({_deploystack.describe_vanilla(tb)}): the base "
            f"game is part of the engine's cumulative text merge, so this field's dialogue is written OVER that "
            f"location's own for the whole playthrough. Drop the key to derive it from [field] id "
            f"({project.id}) and register it automatically, or -- if this IS a fork of one of those fields -- "
            f"record its donor so the check can tell."]


def lint_unknown_keys(project: FieldProject) -> list:
    """OFFLINE findings (list[str]): keys in the AUTHORED field.toml that no consumer ever reads --
    a typo'd key is not an error to the build, it is silently ignored, which is the whole bug class.

    Checks the file as TYPED (re-read from ``toml_path``: pre scene-merge, pre desugar) so findings
    point at the author's own surface, never at generated keys. The vocabulary is HARVESTED from the
    code's own reads (:mod:`ff9mapkit.fieldschema` -- probes recorded while the real pipeline runs
    over the bundled examples), NOT scraped from authored files: usage isn't a schema, and only
    sections whose consumers provably ran end-to-end are enforced at all. A project constructed
    from a dict (tests, generated members) has no authored file and returns []."""
    if getattr(project, "toml_path", None) is None:
        return []
    from . import fieldschema
    try:
        return fieldschema.check_path(project.toml_path)
    except Exception as e:                    # noqa: BLE001 -- lint's never-crash contract
        return [f"unknown-key check failed: {type(e).__name__}: {e}"]


def lint_behavior_compile(project: FieldProject) -> list[str]:
    """A ``[behavior]`` table that VALIDATES can still refuse to COMPILE: the compiler's own errors (a
    blackboard band exhausted, an unroutable auto route, ...) live past :func:`validate`, and until now the
    first thing that ran the compiler was the build itself. The same dry compile ``behavior compile`` and the
    Workspace scan run (:func:`behaviortoml.dry_compile`: placeholder slots, zero txids), with the autoroute
    plan resolved first when the field asks for one -- so this runs AFTER the walkmesh resolve. A refusal is
    build-blocking (the build would raise there). Never crashes: any failure IS the finding."""
    raw = project.raw
    if not _behaviortoml.table(raw) or "verbatim_eb" in raw:      # (verbatim: validate refuses [behavior])
        return []
    try:
        plan = {}
        if _behaviortoml.wants_autoroute(raw):
            plan = _behaviortoml.autoroute_plan(raw, behavior_walkmesh(project))
        floors = behavior_floor_table(project)
        if floors is not None:
            ferrs, _fw = _behaviortoml.floor_problems(raw, floors)
            if ferrs:
                return [f"[behavior] {e}" for e in ferrs]
        _behaviortoml.dry_compile(raw, routed=plan, floors=floors)
    except Exception as e:                    # noqa: BLE001 -- lint's never-crash contract
        return [f"[behavior] does not compile: {e}"]
    return []


def _motion_floor_notes(project: FieldProject) -> list:
    """[[prop]] motion's ``height`` is ABSOLUTE (0 = the y-0 plane, the flat floor rung 1 proved): a mover whose path
    runs over walkmesh that is NOT at height 0 is untested -- it may float or sink. An advisory, sampled at 16 points
    of each mover's path over its own period plus the anchor when the prop stands on it (a shuttle's start, a bob's
    spot -- never an orbit's centre, which the prop circles and never crosses); off-mesh points are skipped (a
    pathing-off prop needs no floor). The walkmesh y is up-NEGATIVE, so it is printed as ``height`` = -y, the
    number the author would write. Never raises (lint's contract)."""
    if not _motion.any_motion(project.raw):
        return []
    try:
        idx = _WalkIndex(behavior_walkmesh(project))
    except Exception:                                   # noqa: BLE001 -- no walkmesh resolved: nothing to sample
        return []
    out = []
    for i, p in enumerate(project.raw.get("prop") or []):
        if not isinstance(p, dict) or p.get("motion") is None:
            continue
        try:
            spec = _motion.parse(p, i)
        except _motion.MotionError:
            continue                                   # problems() reports it
        if spec is None or not spec.moves:
            continue
        per = spec.period or 1
        anchor = [] if spec.path == "orbit" else [spec.pos]
        pts = anchor + [(q.x, q.z) for q in (_motion.pose(spec, n * per // 16) for n in range(16))]
        hs = sorted({-round(h) for x, z in pts for _t, h in idx.at(x, z)})
        off = [h for h in hs if h != 0]
        if off:
            out.append(f"{spec.label} motion runs over walkmesh at height {off[:4]} (up-positive, the motion height "
                       f"that sits on it) -- motion height is ABSOLUTE (0 = the y-0 plane) and only a flat height-0 "
                       f"floor is proven in-game; check the prop in-game before relying on it")
    return out


def _motion_bob_notes(project: FieldProject) -> list:
    """[[prop]] motion bobs that will not READ as a bob (motion.bob_note, THE BOB-READING LAW), judged through
    EVERY camera of the field that shows the mover (cam.canvas_projector == cam.to_canvas, the kit's exact
    field-canvas map, plus the signed depth and the canvas size, so a fix never sends a prop behind a camera or off
    its canvas) -- a [[camera]] field shows a prop through whichever camera its zone selects. ONE note per mover,
    naming the cameras it fails on when there is more than one, with fixes that read on all of them and never take
    the field past CLOCKS_MAX, even with every note applied. Owner-observed on bench 30946's cask, then measured (the drawn height itself IS the
    0xAD height: bench 30948). A camera or a mover that cannot be projected is skipped, never fatal (lint's
    contract)."""
    if not _motion.any_motion(project.raw):
        return []
    try:
        cfgs, scrolling = camera_cfgs(project), is_scrolling(project)
    except Exception:                                   # noqa: BLE001 -- no camera: nothing to project through
        return []
    views = []
    for ci, c in enumerate(cfgs):
        try:
            rc = _resolve_one_camera(project, c, scrolling)
            views.append(_motion.View(f"camera {ci}" if len(cfgs) > 1 else "", cam.canvas_projector(rc, depth=True),
                                      (float(rc.range[0]), float(rc.range[1]))))
        except Exception:                               # noqa: BLE001 -- e.g. an unextracted borrow .bgx
            continue
    specs = []
    for i, p in enumerate(project.raw.get("prop") or []):
        if not isinstance(p, dict) or p.get("motion") is None:
            continue
        try:
            spec = _motion.parse(p, i)
        except _motion.MotionError:
            continue                                   # problems() reports it
        if spec is not None:
            specs.append(spec)
    running = [q for s2 in specs for q in s2.periods]   # every clock the field runs now: none assumed freed
    out, planned = [], []                               # new periods earlier notes name: later notes share them
    for spec in specs:
        try:
            note, named = _motion.bob_advice(spec, views, clocks=running, planned=planned)
        except Exception:                               # noqa: BLE001 -- one mover's note never costs the others
            continue
        if note:
            out.append(note)
        if named is not None and named not in planned:
            planned.append(named)
    return out


def lint_all(project: FieldProject) -> LintReport:
    """Run EVERY offline validator in one pass and return a :class:`LintReport`: schema (:func:`validate`),
    story/flag logic (:func:`lint_logic` + :func:`lint_flag_bands`), walkmesh geometry + content placement +
    layer art + cutscene movement (:func:`verify_walkmesh`), and camera pitch range. Degrades gracefully --
    a project whose camera/walkmesh can't resolve still returns the schema + logic results, with the resolve
    failure recorded as an error (so one broken section never masks the others). This is the single source
    of truth behind the ``lint`` CLI; a clean ``lint_all`` is what a clean build expects."""
    from .campaignbattles import notes_of_room
    # validate() raises on some hostile inputs (a traversal '..' asset ref, a non-numeric id field
    # deep in a block) rather than collecting them -- correct for build_field (refuse loudly), but a
    # LINTER must never traceback on bad input, so here a crash degrades to a single honest error.
    try:
        _errors = validate(project)
    except Exception as e:                        # noqa: BLE001 -- never-crash contract (see below)
        _errors = [f"validate could not finish: {type(e).__name__}: {e}"]
    _fld = project.raw.get("field")
    if not isinstance(_fld, dict) or "id" not in _fld:
        # Every other lane keys off the field's id (its text block, flag windows, names): a snippet pasted
        # without its [field] block tracebacked `KeyError: 'id'` here instead of saying what is missing.
        return LintReport(errors=list(_errors) or ["[field] id is required -- a field.toml needs a [field] "
                                                   "block with an id and a name"], source="not resolvable")
    later = [e for e in _errors if _GET_IT in e]          # not here yet, and nothing the author has to do
    rep = LintReport(errors=[e for e in _errors if e not in later], logic=lint_logic(project),
                     flags=lint_flag_bands(project), unknown=lint_unknown_keys(project))
    rep.logic.extend(f"{e}. A deploy does that by itself" for e in later)
    rep.logic.extend(lint_region_overlaps(project))       # the TreadQuad law: overlapping tread regions starve
    rep.logic.extend(lint_edited_lines(project))          # a line edit that lands on somebody else's line abroad
    rep.logic.extend(lint_donor_door_overlaps(project))   # ...and against the donor's doors, which no row shows
    rep.logic.extend(lint_standing_in_gateways(project))  # an NPC / chest the player cannot reach without leaving
    rep.logic.extend(lint_player_arrivals(project))       # verbatim dead-keys + uncovered self-loop entrances
    rep.logic.extend(lint_entry_settle(project))          # settle honesty: verbatim dead-key / bad value / multicam
    rep.logic.extend(lint_text_block(project))            # a REAL location's block -> its dialogue is overwritten
    rep.logic.extend(_summon.lint_notes(project.raw.get("summon", []), project.raw))  # no ability casts it + ignored cross-lane keys
    try:                                                  # a battle of its own that nothing brings into the game with it
        rep.logic.extend(notes_of_room(project))
    except Exception as e:                                # noqa: BLE001 -- lint never raises
        rep.logic.append(f"the battles this room starts could not be checked: {type(e).__name__}: {e}")
    for hook in (lambda: _motion.lint_notes(project.raw),  # a mover faster than the smoother interpolates
                 lambda: _motion_floor_notes(project),      # a mover over a floor that is not at height 0
                 lambda: _motion_bob_notes(project)):       # a bob a camera folds into the path (no bob seen)
        try:                                              # lint never raises, and one hook never hides another
            rep.logic.extend(hook())
        except Exception as e:                            # noqa: BLE001
            rep.logic.append(f"[[prop]] motion lint could not finish: {type(e).__name__}: {e}")
    try:                                                  # [photo]: ACTIONABLE notes only -- lint exits 1 on any note, so
        rep.logic.extend(_photo.lint_notes(project.raw))  # what is merely true of the field (its pan box, a pinned X)
    except Exception as e:                                # noqa: BLE001 -- is in the build's report instead
        rep.logic.append(f"[photo] lint could not finish: {type(e).__name__}: {e}")
    _lint_scripts_toolchain(project, rep.errors)          # a scripted ability needs a C# compiler -> fail at lint, not mid-build
    # `lint` runs against arbitrary user TOML + (for forks) game-derived binaries, so resolving the
    # camera/walkmesh can fail in many ways (a missing borrow .bgx -> FileNotFoundError, a malformed quad
    # -> TypeError, a truncated .bgi -> struct.error, ...). A linter must NEVER traceback on bad input --
    # any resolve failure is itself a finding -- so both resolve blocks catch broadly and report instead.
    try:
        wm = verify_walkmesh(project)
        rep.source = wm.get("source", "?")
        # the "no walkmesh to verify" note (a BG-borrow without a custom walkmesh) is informational, not a
        # problem -- the engine uses the real field's mesh -- so it folds into the source, not the warnings.
        # a shipped mesh the BUILD refuses (a non-floor-major [walkmesh] bgi) is an ERROR here too, so lint and
        # the deploy dry-run fail where the build would -- verify still printed its floor table
        rep.errors.extend(wm.get("refused", []))
        rep.placement = [w for w in wm.get("warnings", [])
                         if "no walkmesh to verify" not in w and w not in wm.get("refused", [])]
        if any("no walkmesh to verify" in w for w in wm.get("warnings", [])):
            rep.source += " (no custom walkmesh -- geometry/placement checks skipped)"
    except Exception as e:                    # noqa: BLE001 -- never-crash contract (see comment above)
        rep.source = "not resolvable"
        rep.errors.append(f"couldn't resolve the camera/walkmesh to run geometry checks: "
                          f"{type(e).__name__}: {e}")
    try:
        cams = resolve_cameras(project)
        for ci, c in enumerate(cams):
            w = cam.pitch_warning(cam.pitch_deg(c))
            if w:
                rep.camera.append((f"camera #{ci}: " if len(cams) > 1 else "") + w)
    except Exception:                         # noqa: BLE001 -- the same resolve failure is already an error
        pass                                  # (reported by validate() and/or the geometry block above)
    if not rep.errors:                        # the compiler's own refusals -- one root cause, reported once
        rep.errors.extend(lint_behavior_compile(project))
        try:                                  # the floor sensor's ADVISORIES (a one-floor mesh, a floor_N name
            _ft = behavior_floor_table(project)   # that is another built floor) -- the errors went above
            if _ft is not None and not rep.errors:
                rep.logic.extend(f"[behavior] {w}" for w in _behaviortoml.floor_problems(project.raw, _ft)[1])
        except Exception:                     # noqa: BLE001 -- lint's never-crash contract
            pass
    return rep


def resolve_npc_model(value):
    """Resolve an ``[[npc]] model`` value to the numeric model id ``SetModel`` takes.

    Accepts a raw id (int / digit string -> passed through unchanged, so existing fields and the golden
    builds stay byte-identical) OR an exact GEO model name ('GEO_NPC_F0_BAR', from `ff9mapkit models`)
    resolved via :mod:`ff9mapkit.catalog`. ``None`` -> ``None`` (keep the cloned player's model). Raises
    ValueError with near-miss suggestions on an unknown name (``validate`` surfaces this cleanly before
    the build runs). A raw id outside the model table passes through here and is flagged as a lint
    warning. (For a playable character by friendly name use ``preset = "vivi"`` instead.)

    The rule itself lives in :func:`ff9mapkit.blockmodel.resolve_model_value` -- the GUI resolves the
    same values off the same code, so a picker can never scope itself to a different model than the
    build ships."""
    return _blockmodel.resolve_model_value(value)


def resolve_encounter_scenes(enc) -> tuple:
    """An ``[encounter]`` block's ``scene`` + optional 4-slot ``scenes`` pool as numeric ids.

    Both keys take a battle-scene NAME as well as a raw id (``scene = "BSC_CA_E013"``), exactly like
    ``[[npc]] model`` takes a GEO name -- the Info Hub picker hands out ids, but ``lint_logic`` has always
    resolved a name to report on it, so a name lints clean and must therefore BUILD. Every consumer goes
    through here: the two that didn't (the ``SetRandomBattles`` injection and the BattlePatch
    ``Battle:``/``Music:`` line) each did a bare ``int()``, so a name that passed lint died mid-build as
    `invalid literal for int() with base 10` with no field, no key and no suggestion.

    Raises ValueError naming the KEY (``validate`` prefixes the field and blocks the build before any
    bytes are written). A raw id passes through unchanged, so every shipped numeric example stays
    byte-identical."""
    if not isinstance(enc, dict):
        return None, None
    scene = enc.get("scene")
    if scene is not None:
        try:
            scene = _catalog.resolve_scene(scene)
        except ValueError as e:
            raise ValueError(f"[encounter] scene: {e}") from None
    pool = enc.get("scenes")
    if pool is not None:
        if isinstance(pool, (str, bytes)) or not isinstance(pool, (list, tuple)):
            raise ValueError(f"[encounter] scenes must be a list of 4 battle scene ids/names, "
                             f"got {pool!r} -- use `scene` for a single encounter table")
        ids = []
        for k, v in enumerate(pool):
            try:
                ids.append(_catalog.resolve_scene(v))
            except ValueError as e:
                raise ValueError(f"[encounter] scenes[{k}]: {e}") from None
        pool = ids
    return scene, pool


def resolve_battle_bgm_row(row, q=0) -> tuple:
    """One ``[[battle_bgm]]`` row -> ``(scene_id, song)``, resolving a battle-scene NAME the way
    :func:`resolve_encounter_scenes` does.

    ``scene`` names the SAME thing here as in ``[encounter]``, so it takes the same values -- the two used to
    disagree inside one file (``scene = "BSC_CA_E013"`` built under ``[encounter]`` and failed lint under
    ``[[battle_bgm]]``). ``song`` stays integers-only on purpose: an akao song-play id has no name catalog.

    Raises ValueError naming the row index ``q`` -- the only handle a reader has on an inline table. Both
    ``validate`` and the ``Music:`` emitter go through here, so a name cannot lint clean and die mid-build."""
    try:
        scene = _catalog.resolve_scene(row["scene"])
    except ValueError as e:
        raise ValueError(f"[[battle_bgm]] #{q}: scene: {e}") from None
    try:
        song = int(row["song"])
    except (TypeError, ValueError):
        raise ValueError(f"[[battle_bgm]] #{q}: song must be an integer, got {row['song']!r}") from None
    return scene, song


def resolve_battle_bgm(rows) -> list:
    """Every ``[[battle_bgm]]`` row as ``[(scene_id, song), ...]`` (see :func:`resolve_battle_bgm_row`)."""
    return [resolve_battle_bgm_row(b, q) for q, b in enumerate(rows or [])]


def _npc_model_kwargs(n) -> dict:
    """``{model, animset, anims}`` for one ``[[npc]]`` block (both the synthesized-field and
    verbatim-fork injectors call it), straight off :func:`ff9mapkit.blockmodel.resolve_block_model`.

    A named ``archetype``/``preset`` resolves the MODEL, but an explicit ``anims=``/``animset=`` on the
    block keeps the last word on clips -- silently dropping the override shipped an untested clip set on
    the stolen-ember innkeeper (the A/B the user thought they ran never reached the game). A bare
    ``model=`` resolves missing anims from the Info Hub join (:func:`ff9mapkit.catalog.npc_anims`).
    That precedence is ONE function, shared with every surface that has to show what a block wears."""
    r = _blockmodel.resolve_block_model(n)
    return {"model": r.model, "animset": r.animset, "anims": r.anims}


def _resolve_prop_pose(mid, pose):
    """A ``[[prop]] pose`` -> the animation id the prop is held at. ``pose`` may be an action NAME
    ('close', 'save_open' -- resolved via the model->anim catalog), a raw id, or None. When omitted we
    pick a sensible *resting* pose, preferring a real idle/closed state over the 'b'/'p' bind pose (the
    bind pose reads as an OPEN chest / a bare moogle feather -- the in-game-verified gotcha).

    A held pose is a ONE-SHOT, so it resolves through the model's OWN form first (THE CROSS-FORM CLIP
    TRAP: a different form code is a different skeleton -- ``animations_for_model``'s any-form join is
    an allowance the five movement slots earned, not one a held pose can borrow). A name only the
    cross-form join can answer still resolves, so every existing toml keeps building; ``lint_logic``
    names the trap and the own-form alternatives when that happens."""
    own = _catalog.own_form_gestures(mid) if mid is not None else {}
    actions = _catalog.animations_for_model(mid) if mid is not None else {}
    if isinstance(pose, str):
        if pose.strip().isdigit():
            return int(pose)                       # a raw clip id as a string (e.g. a real SetStandAnimation id)
        for table in (own, actions):
            if pose in table:
                return table[pose]
        raise ValueError(f"[[prop]] pose {pose!r} isn't an action of this model "
                         f"(have: {', '.join(sorted(actions)) or 'none'})")
    if pose is not None:
        return int(pose)
    for table in (own, actions):
        for cand in ("idle", "close", "stand", "save_open", "b", "p"):   # resting-state preference
            if cand in table:
                return table[cand]
    for table in (own, actions):
        if table:
            return table[sorted(table)[0]]
    return 0


def _resolve_held_model(value):
    """A ``[[npc]] holds`` entry -> the held prop's model id. ``value`` is a prop-archetype name
    ('cup', 'sword', 'glass') or a model id / GEO name ('GEO_ACC_F0_GRS')."""
    if _prop_archetypes.is_prop_archetype(value):
        return _prop_archetypes.resolve(value)[0]
    return resolve_npc_model(value)


# --------------------------------------------------------------------------- scene assembly

def camera_cfgs(project: FieldProject) -> list:
    """The field's camera config dict(s). ``[camera]`` (a table) -> one; ``[[camera]]`` (an array of
    tables, for a MULTI-camera field) -> N, in index order (camera 0 is the default at load)."""
    c = project.raw.get("camera")
    if isinstance(c, list):
        return c
    return [c] if c else []


def is_scrolling(project: FieldProject) -> bool:
    """True if the field is a larger-than-screen scrolling room ([camera.scroll] enabled)."""
    cfgs = camera_cfgs(project)
    return bool(cfgs and cfgs[0].get("scroll", {}).get("enabled"))


def _resolve_one_camera(project: FieldProject, c: dict, scrolling: bool) -> cam.Cam:
    if "borrow" in c:
        cams = cam.parse_bgx_cameras(str(project.path(c["borrow"])))
        if not cams:
            raise BuildError(f"no CAMERA in borrowed scene {c['borrow']}")
        return cams[0]
    range_wh = tuple(c.get("range", (384, 448)))
    # viewport: explicit wins; else auto scroll bounds (span the painting) for a scrolling field;
    # else the static single-screen default.
    if "viewport" in c:
        viewport = tuple(c["viewport"])
    elif scrolling:
        viewport = cam.scroll_bounds(range_wh)
    else:
        viewport = guide.DEFAULT_VIEWPORT
    common = dict(
        yaw_deg=float(c.get("yaw", 0)), range_wh=range_wh,
        depth_offset=int(c.get("depth_offset", guide.DEFAULT_DEPTH_OFFSET)),
        viewport=viewport, center_offset=tuple(c.get("center_offset", (0, 0))),
    )
    pitch, dist = float(c["pitch"]), float(c.get("distance", 4500))
    # focal length: an explicit `proj` wins; else FOV measured at `window_width` (the visible screen
    # width for a scrolling field — default = the painting width, so normal fields are unchanged).
    # This decouples the focal length from a wide Range (a 768-wide painting must not double the FOV).
    if "proj" in c:
        return guide.make_camera(pitch, dist, proj=int(c["proj"]), **common)
    fov = float(c.get("fov", 42.2))
    win_w = int(c.get("window_width", range_wh[0]))
    if win_w != range_wh[0]:
        return guide.make_camera(pitch, dist, proj=guide.proj_from_fov_x(fov, win_w), **common)
    return guide.make_camera(pitch, dist, fov_x_deg=fov, **common)


def resolve_cameras(project: FieldProject) -> list:
    """All of the field's cameras (one for a single ``[camera]``, N for ``[[camera]]``). Camera 0 is
    the active one at load; a multi-camera field switches between them via ``[[camera_zone]]``."""
    cfgs = camera_cfgs(project)
    scrolling = is_scrolling(project)
    return [_resolve_one_camera(project, c, scrolling) for c in cfgs]


def resolve_camera(project: FieldProject) -> cam.Cam:
    """The primary (index-0) camera -- drives the walkmesh frame, movement, content guidance."""
    cams = resolve_cameras(project)
    if not cams:
        raise BuildError("[camera] section is required")
    return cams[0]


def _read_links(links_path):
    """Parse a walkmesh.links.toml adjacency sidecar -> (seams, header). Seams in the shape
    `BgiWalkmesh.apply_seams` expects: (a_floor, a_edge, b_floor, b_edge), each edge a sorted pair of
    (x,y,z) tuples (matching the WORLD-position keys extract_seams emits)."""
    with open(links_path, "rb") as fh:
        d = tomllib.load(fh)
    seams = []
    for s in d.get("seam", []):
        a = tuple(sorted(tuple(int(c) for c in p) for p in s["a_edge"]))
        b = tuple(sorted(tuple(int(c) for c in p) for p in s["b_edge"])) if s.get("b_edge") else None
        seams.append((int(s["a_floor"]), a, int(s.get("b_floor", s["a_floor"])), b))
    return seams, d.get("header", {})


def _donor_floor_map(obj_path):
    """``{donor floor: built floor}`` for a reshaped ``walkmesh.obj`` whose rebuild RENUMBERED the donor's
    floors, or None when it kept every index. ``bgi.build`` numbers floors in first-seen face order, so
    deleting or reordering an ``o floor_N`` block shifts the floors after it; the ``floor_<donor index>``
    names both exporters write (:func:`bgi.obj_built_floor_donors`) are what survives. Anything keyed by a
    donor floor -- the MCF's per-floor lights, the links sidecar's seams -- is re-keyed through this. The
    unedited round-trip is the identity (None) on every shipping field walkmesh (census: 674 of 674).

    An .obj that names NO floor ``floor_<N>`` is None too: it is not an exporter's re-export but an authored
    mesh (``o ground`` / ``o terrace``), whose sidecar -- if it has one -- is numbered by its own BUILT floors,
    so there is nothing to translate. (An empty map there dropped every seam and every per-floor light.)"""
    donors = bgi.obj_built_floor_donors(str(obj_path))
    if all(d is None for d in donors) or all(d == i for i, d in enumerate(donors)):
        return None
    return {d: i for i, d in enumerate(donors) if d is not None}


def _apply_links(mesh, links_path, warnings, floor_map=None):
    """Reconcile cross-floor seams (+ restore header) onto a freshly (re)built multi-floor walkmesh.
    The sidecar numbers its seams by the DONOR's floors; ``floor_map`` (:func:`_donor_floor_map`)
    translates them onto a rebuild that renumbered those floors."""
    seams, header = _read_links(links_path)
    linked, missing, misses = mesh.apply_seams(seams, floor_map)
    if "active_floor" in header:
        mesh.activeFloor = int(header["active_floor"])
    if "active_tri" in header:
        at = int(header["active_tri"])
        sf = getattr(mesh, "source_face", None)
        if getattr(mesh, "regrouped", False) and sf and 0 <= at < len(sf):
            at = sf.index(at)        # the header names an OBJ FACE: follow it through the floor-major regroup
        mesh.activeTri = at
    cp = header.get("char_pos")
    if cp and len(cp) == 3:
        mesh.charPos = bgi.Vec3(int(cp[0]), int(cp[1]), int(cp[2]))
    if missing and warnings is not None:
        fa, a_edge, fb, _ = misses[0]
        known = set(floor_map) if floor_map is not None else set(range(len(mesh.floors)))
        gone = sorted({f for (a, _e, b, _b) in misses for f in (a, b)} - known)   # its whole floor left the .obj
        warnings.append(
            f"walkmesh: {missing} of {linked + missing} cross-floor seam(s) couldn't be matched "
            f"(a connecting edge was moved/deleted, e.g. floor {fa}<->{fb} near {a_edge[0]}). "
            + (f"No `o floor_<N>` in the .obj names donor floor(s) {gone} any more -- deleted or renamed. "
               if gone else "")
            + "Re-anchor it in the .obj or restore [walkmesh] bgi (docs/WALKMESH_EDITING.md).")


def _png_size(path):
    """(width, height) from a PNG's IHDR header, or None -- no PIL dependency (build stays stdlib)."""
    try:
        with open(path, "rb") as fh:
            head = fh.read(24)
    except OSError:
        return None
    if head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", head[16:24])


_OPPOSITE_EDGE = {"left": "right", "right": "left", "top": "bottom", "bottom": "top"}


def _layer_wrap_lines(img_path, size, position, range_wh) -> list:
    """Where a ``[[layers]]`` PNG will draw THE OPPOSITE-EDGE LINE: ``[(edge, game_px, ring_texels), ...]``.

    The engine loads each layer's PNG as ONE texture with Unity's defaults, bilinear AND wrap mode REPEAT
    (Memoria's ``AssetManager.LoadTextureGeneric`` sets neither), so a texel on one edge of the PNG is blended
    with the texel on the OPPOSITE edge. A layer opaque along one edge (a front piece the frame cuts) and clear
    along the other draws a 1-px line of the opaque edge's colour down the clear one. Proven in-game by the
    Hollowmere art pass (``studies/village-cave-campaign/README.md``, *In the game*: 288-598 dark pixels down
    one screen column of the Root Stair); its fix is a CLEAR RING one game px wide round the piece.

    An ``edge`` is reported when, in some row (left/right) or column (top/bottom), the opposite edge's ring is
    opaque and this edge's ring is clear, AND this edge lies inside the canvas (``range_wh``): an edge ON the
    canvas border draws its line along the frame, where the picture ends anyway. Opaque against opaque (a
    plate) blends two colours, not a line over the floor, and is left alone; so is a clear ring all round. The
    ring is one game px of this PNG (4 texels at the usual size x4). ``game_px`` = how far along the edge.
    Opaque = alpha > 0. A blend-shader layer is not judged here (its light is in the RGB, not the alpha).
    Never raises: an unreadable image returns ``[]`` (validate() reports a missing one)."""
    try:
        from PIL import Image  # noqa: PLC0415 - only the layer-art check needs PIL (a hard dependency)
        with Image.open(img_path) as im:
            alpha = im.convert("RGBA").getchannel("A")
    except Exception:                                   # noqa: BLE001 -- lint's never-crash contract
        return []
    lo, hi = alpha.getextrema()
    if lo > 0 or hi == 0:
        return []                                       # opaque all over, or clear all over: every pair matches
    pw, ph = alpha.size
    sw, sh = int(size[0]), int(size[1])
    if min(sw, sh) <= 0:
        return []
    rx = max(1, min(round(pw / sw), pw // 2))           # one game px of THIS png, across and down
    ry = max(1, min(round(ph / sh), ph // 2))

    def opaque_lines(box, transpose=False):             # per row of the box: any texel with alpha > 0
        b = alpha.crop(box)
        if transpose:
            b = b.transpose(Image.Transpose.TRANSPOSE)
        w, data = b.size[0], b.tobytes()
        return [any(data[i * w:(i + 1) * w]) for i in range(b.size[1])]

    left, right = opaque_lines((0, 0, rx, ph)), opaque_lines((pw - rx, 0, pw, ph))
    top, bottom = opaque_lines((0, 0, pw, ry), True), opaque_lines((0, ph - ry, pw, ph), True)
    x0, y0 = int(position[0]), int(position[1])
    rw, rh = int(range_wh[0]), int(range_wh[1])
    found = []
    for edge, here, there, at, span, ring in (
            ("left", left, right, x0, rw, rx), ("right", right, left, x0 + sw, rw, rx),
            ("top", top, bottom, y0, rh, ry), ("bottom", bottom, top, y0 + sh, rh, ry)):
        n = sum(1 for a, b in zip(here, there) if b and not a)    # clear here, opaque across the wrap
        if n and 0 < at < span:                         # the line lands inside the picture
            found.append((edge, -(-n // ring), ring))
    return found


def _validate_tile_animations(project: FieldProject, problems: list) -> None:
    """``[[tile_animation]]``: the rows' own shape (content.tile_animation.problems), then their pictures -- each must
    exist, and no two different pictures of the field may share a file name (the build copies them side by side into the
    field's folder, so one would replace the other) -- and the scene's overlay count."""
    bad = _tile_animation.problems(project.raw)
    problems += bad
    if bad or not project.raw.get("tile_animation"):
        return
    layers = [ly for ly in project.raw.get("layers", []) or [] if isinstance(ly, dict) and "image" in ly]
    owner = {Path(ly["image"]).name: ly["image"] for ly in layers}
    for t in _tile_animation.resolve(project.raw):
        for image in t.art:
            if not project.path(image).is_file():
                problems.append(f"[[tile_animation]] {t.name!r} image not found: {image}")
            if project.path(owner.setdefault(Path(image).name, image)) != project.path(image):
                problems.append(f"[[tile_animation]] {t.name!r}: {image} and {owner[Path(image).name]} have one file "
                                f"name -- they ship into one folder, so one would replace the other; rename one")


def _novel_overlay_problems(project: FieldProject, gauge_states: int) -> list:
    """A novel scene's overlay count against the engine's limit. The overlay number is ONE BYTE
    (``BGOVERLAY_DEF.indnum``): the 257th overlay is number 0 again and silently replaces the first, the plate."""
    layers = len(project.raw.get("layers", []) or [])
    try:
        pictures = sum(len(t.art) for t in _tile_animation.resolve(project.raw))
    except ValueError:                                      # its own problems are reported already
        pictures = 0
    total = layers + pictures + gauge_states
    if total <= _tile_animation.MAX_OVERLAYS:
        return []
    parts = [f"{layers} [[layers]]"] + ([f"{pictures} [[tile_animation]] pictures"] if pictures else []) \
        + ([f"{gauge_states} [[gauge]] states"] if gauge_states else [])
    return [f"overlay budget: {' + '.join(parts)} = {total}, and a scene holds {_tile_animation.MAX_OVERLAYS} -- the "
            f"next one would replace the first layer (the engine numbers overlays in one byte)"]


def _validate_layer_art(project: FieldProject, range_wh, warnings: list) -> None:
    """Warn when a layer's PNG aspect doesn't match its `size` -- the engine maps the texture onto a
    `size`-logical quad (BGSCENE overlay mesh), so a repaint at the wrong aspect is STRETCHED /
    misaligned in-game. `size` defaults to the camera canvas (range); the convention is PNG = size x4.
    Also warn when a layer will draw THE OPPOSITE-EDGE LINE (:func:`_layer_wrap_lines`) -- the build ships
    the author's PNG verbatim, so the fix (a clear ring) is the art's to make, and every authoring path (the
    form editor, Blender, a paint program, image-to-field, an editable fork) meets this one check. A
    ``[[tile_animation]]``'s pictures are overlays too and are judged the same way."""
    rw, rh = int(range_wh[0]), int(range_wh[1])
    pictures = [] if _tile_animation.problems(project.raw) else _tile_animation_rows(project)   # validate owns a bad row
    for layer in list(project.raw.get("layers", [])) + pictures:
        img = project.path(layer["image"])
        dims = _png_size(img)
        if dims is None:
            continue                                       # missing/non-PNG: validate() handles missing
        pw, ph = dims
        size = layer.get("size", [rw, rh])
        sw, sh = int(size[0]), int(size[1])
        if min(pw, ph, sw, sh) <= 0:
            continue
        name = Path(layer["image"]).name
        if abs(pw / ph - sw / sh) > 0.01:                  # aspect mismatch => non-uniform stretch
            warnings.append(
                f"layer {name!r} is {pw}x{ph}px (aspect {pw / ph:.2f}) but its "
                f"size {sw}x{sh} expects aspect {sw / sh:.2f} -- it'll be stretched / misaligned. "
                f"Repaint at {sw * 4}x{sh * 4} (size x4) or keep the aspect ratio.")
        if layer.get("shader", bgx.DEFAULT_SHADER) != bgx.DEFAULT_SHADER:
            continue                                       # a light layer: see _layer_wrap_lines
        lines = _layer_wrap_lines(img, (sw, sh), layer.get("position", [0, 0]), (rw, rh))
        if lines:
            where = " and ".join(f"its {e} edge ({n} game px of it, where the {_OPPOSITE_EDGE[e]} edge is opaque)"
                                 for e, n, _r in lines)
            warnings.append(
                f"layer {name!r} will draw a 1-px line along {where}: the engine samples a layer's PNG with "
                f"wrap mode REPEAT, so each edge blends with the opposite one. Keep a clear ring 1 game px "
                f"({lines[0][2]} texels) wide round the PNG -- erase it in the art.")


def _borrow_walkmesh(project: FieldProject):
    """The real walkmesh a BG-borrow fork runs on, for content validation ONLY (never shipped). Uses
    `[walkmesh] reference` if set, else the sibling `walkmesh.bgi` the importer wrote next to the
    field.toml. Returns a BgiWalkmesh, or None if neither is present (hand-written borrow toml)."""
    ref = project.raw.get("walkmesh", {}).get("reference")
    p = project.path(ref) if ref else (project.base_dir / "walkmesh.bgi")
    return bgi.BgiWalkmesh.from_bytes(p.read_bytes()) if p.is_file() else None


# THE DONOR-CODE LANES -- every place the build carries DONOR bytecode VERBATIM onto a fork from a sidecar the import
# wrote next to the toml. ONE list: the build's readers of these bytes go through _read_donor_code (which refuses an
# unregistered lane), and _donor_code_sites -- the fork walkmesh-literal lint's scan set -- dispatches on every
# registered lane (an unhandled one raises). A TRIPWIRE, not a proof: tests/test_fork_walkmesh_lint.py fails on a
# bare `.read_bytes()` in build.py outside an allowlist of whole FUNCTIONS -- a new carry added inside an
# allowlisted function, or in a content/*.py module, would still slip past it. ``form``: "eb" = a whole .eb, "entry" = one entry blob (type + func table + bodies), "body" = one
# function body. ``[verbatim_eb] bin`` is read by content.verbatim.verbatim_eb (the lint calls that same reader).
@dataclass(frozen=True)
class _DonorLane:
    block: str
    key: str
    form: str


DONOR_CODE_LANES = (
    _DonorLane("verbatim_eb", "bin", "eb"),            # the donor's WHOLE .eb (content/verbatim.py)
    _DonorLane("object", "bin", "entry"),              # a carried object entry (its carry_tags subset ships)
    _DonorLane("object", "seqs", "entry"),             # ...+ the STARTSEQ helper entries it launches (same loader)
    _DonorLane("player_func", "bin", "body"),          # a donor player func grafted onto the fork player
    _DonorLane("ladder", "climb", "body"),             # a faithful ladder climb
    _DonorLane("ladder", "climb.seq", "entry"),        # ...+ its STARTSEQ '<stem>.seq<N>.bin' helper entries
    _DonorLane("jump", "jump", "body"),                # a faithful jump arc
    _DonorLane("gateway_carry", "bin", "entry"),       # a story-gated door entry carried verbatim
    _DonorLane("save_moogle", "director", "body"),     # the save-sequence director (donor entry-0 tag-1)
)
_DONOR_LANE_KEYS = frozenset((ln.block, ln.key) for ln in DONOR_CODE_LANES)


def _read_donor_code(project: FieldProject, block: str, key: str, ref) -> bytes:
    """The bytes of a DONOR-CODE sidecar (``DONOR_CODE_LANES``) -- the ONE reader the build's carry code uses, so a
    lane the fork walkmesh-literal lint does not scan cannot be read without registering it first."""
    if (block, key) not in _DONOR_LANE_KEYS:
        raise KeyError(f"internal: donor-code lane [{block}] {key} is not in DONOR_CODE_LANES -- register it so "
                       f"the fork walkmesh-literal lint (_donor_code_sites) scans the bytes it carries")
    return project.path(ref).read_bytes()


def _graftable_player_safeties(project: FieldProject) -> tuple:
    """The ``[[player_func]] safety`` values the build GRAFTS (the rest stay refused). Text carry un-refuses "text"
    player funcs: their window TXIDs are remapped + the words shipped, so the func is graft-safe. Without carry,
    only "clean" funcs graft (a stray "text" stays refused). "walk" (gesture + scripted-walk ops) is door-lane-only:
    the import emits it solely for a [[gateway_carry]] player_calls door (#3), so it grafts unconditionally (refusing
    it would dangle the carried door's RunScript -> the exact softlock the dangling-tag validator exists to block).
    Shared by build_script and the fork walkmesh-literal lint (which scans only what ships)."""
    _has_carry = bool(project.raw.get("carry_text", {}).get("bin"))
    return ("clean", "walk", "text") if _has_carry else ("clean", "walk")


def _toml_rows(raw, block) -> list:
    """The dict rows of a toml block -- an ``[[array]]`` of tables, or a single ``[table]`` as one row."""
    v = (raw or {}).get(block)
    if isinstance(v, dict):
        return [v]
    return [r for r in v if isinstance(r, dict)] if isinstance(v, list) else []


def _donor_code_sites(project: FieldProject) -> list:
    """The fork walkmesh-literal lint's SCAN SET: ``[(label, blob, start, end), ...]`` -- every function of donor
    bytecode this project CARRIES verbatim, one per ``DONOR_CODE_LANES`` lane (dispatched on the registry; an
    unregistered/unhandled lane raises, so the list and the scan cannot drift). Scans what SHIPS: an object's
    ``carry_tags`` subset (dropped warp-directors skipped), only graftable player funcs, only the ladder rows the
    build reads a climb for. A sidecar that cannot be read is skipped -- validate()/the build own that error."""
    raw = project.raw
    sites: list = []

    def _read(block, key, ref):
        try:
            return _read_donor_code(project, block, key, ref)
        except OSError:
            return None

    def _entry(label, blob):
        for tag, s, e in _object.entry_blob_funcs(blob):
            sites.append((f"{label} tag {tag}", blob, s, e))

    for lane in DONOR_CODE_LANES:
        lk = (lane.block, lane.key)
        rows = _toml_rows(raw, lane.block)
        if lk == ("verbatim_eb", "bin"):
            from .content import verbatim as _verbatim
            spec = rows[0] if rows else {}
            try:
                eb = _verbatim.verbatim_eb(project)
            except OSError:
                eb = None
            if eb:
                for e in EbScript.from_bytes(eb).entries:
                    for f in e.funcs:
                        sites.append((f"[verbatim_eb] {spec.get('bin')} entry {e.index} tag {f.tag}",
                                      eb, f.abs_start, f.abs_end))
        elif lk == ("object", "bin"):
            for o in rows:
                b = _read(*lk, o["bin"]) if o.get("bin") else None
                kept = _object.carried_object_entry(o, b) if b else None
                if kept:
                    _entry(f"[[object]] {o['bin']}", kept)
        elif lk == ("object", "seqs"):
            for o in rows:
                # a STARTSEQ helper ships only with an object the graft KEEPS (graft_objects appends seqs after
                # dropping refused specs and warp directors) -- a dropped object's helpers never reach the fork
                ob = _read("object", "bin", o["bin"]) if o.get("bin") else None
                if not (ob and _object.carried_object_entry(o, ob)):
                    continue
                for h in (o.get("seqs") or []):
                    b = _read(*lk, h["bin"]) if isinstance(h, dict) and h.get("bin") else None
                    if b:
                        _entry(f"[[object]] {h['bin']}", b)
        elif lk == ("player_func", "bin"):
            ok = _graftable_player_safeties(project)
            for p in rows:
                b = _read(*lk, p["bin"]) if p.get("bin") and p.get("safety", "clean") in ok else None
                if b:
                    sites.append((f"[[player_func]] {p['bin']}", b, 0, len(b)))
        elif lk in (("ladder", "climb"), ("ladder", "climb.seq")):
            for lad in rows:                          # build_script's branch order: only these rows read a climb
                if lad.get("navigable") or ("top" in lad and "bottom" in lad) or not lad.get("climb"):
                    continue
                b = _read("ladder", "climb", lad["climb"])
                if not b:
                    continue
                if lane.key == "climb":
                    sites.append((f"[[ladder]] {lad['climb']}", b, 0, len(b)))
                    continue
                try:
                    seqs = _ladder_sequences(project, lad["climb"], b) or {}
                except (OSError, ValueError):
                    seqs = {}
                stem = lad["climb"][:-len(".climb.bin")] if lad["climb"].endswith(".climb.bin") else lad["climb"]
                for ei in sorted(seqs):
                    _entry(f"[[ladder]] {stem}.seq{ei}.bin", seqs[ei])
        elif lk == ("jump", "jump"):
            for jp in rows:
                b = _read(*lk, jp["jump"]) if jp.get("jump") else None
                if b:
                    sites.append((f"[[jump]] {jp['jump']}", b, 0, len(b)))
        elif lk == ("gateway_carry", "bin"):
            for gc in rows:
                b = _read(*lk, gc["bin"]) if gc.get("bin") else None
                if b:
                    _entry(f"[[gateway_carry]] {gc['bin']}", b)
        elif lk == ("save_moogle", "director"):
            for sm in rows:
                b = _read(*lk, sm["director"]) if sm.get("director") else None
                if b:
                    sites.append((f"[[save_moogle]] {sm['director']}", b, 0, len(b)))
        else:
            raise KeyError(f"internal: DONOR_CODE_LANES lane [{lane.block}] {lane.key} has no scan in "
                           f"_donor_code_sites -- the fork walkmesh-literal lint would skip it")
    return sites


def _ladder_sequences(project: FieldProject, climb_ref, climb_bytes):
    """Load the STARTSEQ-referenced sequence sidecars for a FAITHFUL ladder climb (the concurrent
    helper entries the climb launches, e.g. the SetPitchAngle forward-lean). The climb references them
    by entry index via STARTSEQ (0x43); `ff9mapkit import` wrote each as '<climb-stem>.seq<index>.bin'
    next to the climb sidecar. Returns {index: bytes}, or None for a simple (no-STARTSEQ) climb."""
    idxs = sorted({i.args[0] for i in iter_code(climb_bytes, 0, len(climb_bytes))
                   if i.op == _ladder.STARTSEQ and i.args})
    if not idxs:
        return None
    if not climb_ref.endswith(".climb.bin"):
        raise ValueError(f"[[ladder]] climb {climb_ref!r} launches STARTSEQ sequences; name its sidecar "
                         f"'<name>.climb.bin' so the '.seq<N>.bin' helpers can be located")
    stem = climb_ref[:-len(".climb.bin")]
    seqs = {}
    for ei in idxs:
        p = project.path(f"{stem}.seq{ei}.bin")
        if not p.is_file():
            raise FileNotFoundError(
                f"[[ladder]] climb launches STARTSEQ entry {ei} but its sidecar {stem}.seq{ei}.bin is "
                f"missing -- regenerate the fork with `ff9mapkit import`")
        seqs[ei] = _read_donor_code(project, "ladder", "climb.seq", f"{stem}.seq{ei}.bin")
    return seqs


def _point_on_rungs(rungs, frac):
    """The world point at ``frac`` of the total HEIGHT along a multi-rung (bent) vine -- for the re-entry
    spawn, which must sit ON the bent path, not the straight bottom->top chord."""
    pts = [[int(c) for c in p] for p in rungs]
    by, ty = pts[0][2], pts[-1][2]
    wy = by + frac * (ty - by)
    for (px, pz, py), (qx, qz, qy) in zip(pts, pts[1:]):
        lo, hi = (py, qy) if py <= qy else (qy, py)
        if qy != py and lo <= wy <= hi:
            t = (wy - py) / (qy - py)
            return round(px + t * (qx - px)), round(pz + t * (qz - pz)), round(wy)
    return pts[-1][0], pts[-1][1], round(wy)


def _validate_content_placement(project: FieldProject, wmesh, warnings: list) -> None:
    """Warn when authored content sits OFF the walkable area -- the recurring in-game mistake (an NPC
    floats / the player can't reach a trigger / spawns off the floor). Top-down XZ point-in-walkmesh
    test. Custom-scene only (where the kit has the walkmesh); a warning, never a hard error.

    Also an ADVISORY near-edge check for NPCs + the player spawn: content on the mesh but within the
    player COLLISION_RADIUS_W of a wall, which the point-in-walkmesh test passes but the player's
    centre can't actually reach (it stops ~that far from any wall). NOT applied to gateways -- an
    exit zone is edge-placed by design, so that would false-positive on every door."""
    R = cam.COLLISION_RADIUS_W
    def off(x, z):
        return wmesh.point_on_walkmesh(int(round(x)), int(round(z))) is None

    def near_edge(x, z):
        """Distance to the nearest wall if on-mesh AND within the collision radius, else None."""
        d = wmesh.distance_to_boundary(int(round(x)), int(round(z)))
        return d if (d is not None and d < R) else None

    # An off-mesh NPC is only a real problem if the player can't reach talking range. NPCs are placed by a
    # world transform and render regardless of the walkmesh -- a normal FF9 NPC stands against the BACK
    # WALL, just past the floor edge, and the player talks to it from the adjacent floor (proven by the
    # in-game-verified hut oracle: Vivi sits ~100u beyond the floor's back edge and works). So we only HARD
    # warn when an NPC is GROSSLY off -- farther than talk reach (~2x the object-collision radius) outside
    # the floor's bounding box, i.e. a clear misplacement -- and treat a near-footprint NPC as intentional.
    wv = wmesh.world_verts()
    if wv:
        _minx, _maxx = min(v[0] for v in wv), max(v[0] for v in wv)
        _minz, _maxz = min(v[2] for v in wv), max(v[2] for v in wv)
    else:
        _minx = _maxx = _minz = _maxz = 0.0
    NPC_REACH = 2.0 * cam.OBJECT_COLLISION_W          # an NPC this close to the floor footprint is reachable

    def gross_off(x, z):
        """The point lies farther than talk reach from the walkable floor. Measured to the floor itself
        (the nearest wall edge), not its bounding box: a point in the empty corner of an L-shaped room's
        box used to pass -- tutorials 01/C1/C2 shipped an NPC ~600u off the floor that lint called fine.
        A mesh with no walls falls back to the box."""
        d = wmesh.distance_to_mesh(int(round(x)), int(round(z)))
        if d is None:
            dx, dz = max(_minx - x, x - _maxx, 0.0), max(_minz - z, z - _maxz, 0.0)
            d = (dx * dx + dz * dz) ** 0.5
        return d > NPC_REACH

    # POOLED behavior units are PARKED off-play on purpose (the ARMOURY idiom): they never
    # boot-spawn, and the ticker moves them to the player's feet when hired, so their seat
    # coordinates are bookkeeping, not placement. Warning about them would fire on every
    # generated hire pool (every [siege]) and train authors to ignore this whole check.
    try:
        from .content import behaviortoml as _bt
        _parked = _bt.pooled_npcs(project.raw)
    except Exception:                                 # noqa: BLE001
        _parked = set()

    for i, n in enumerate(project.raw.get("npc", [])):
        p = n.get("pos")
        if not p or n.get("name") in _parked:
            continue
        label = f"NPC {n.get('name', f'#{i}')!r} at ({int(p[0])}, {int(p[1])})"
        if off(p[0], p[1]):
            if gross_off(p[0], p[1]):                 # far outside the floor footprint -- a misplacement
                warnings.append(f"{label} is far off the walkmesh (well outside the floor footprint) -- "
                                f"it will render in empty space and the player can't reach it. Put it on, "
                                f"or just behind, the walkable floor.")
            # else: a back-wall NPC just past the floor edge -- normal placement, no warning.
        else:
            d = near_edge(p[0], p[1])
            if d is not None:
                warnings.append(f"{label} is only ~{d:.0f}u from a walkmesh edge (< the ~{R:.0f}u "
                                f"player collision radius) -- the player may not be able to walk up "
                                f"to it. Move it inward, or extend the walkmesh past it. (advisory)")
    sp = project.raw.get("player", {}).get("spawn")
    if sp:
        if off(sp[0], sp[1]):
            warnings.append(f"player spawn ({int(sp[0])}, {int(sp[1])}) is off the walkmesh -- "
                            f"you'll start off the floor.")
        else:
            d = near_edge(sp[0], sp[1])
            if d is not None:
                warnings.append(f"player spawn ({int(sp[0])}, {int(sp[1])}) is only ~{d:.0f}u from a "
                                f"walkmesh edge (< the ~{R:.0f}u collision radius) -- the engine will "
                                f"shove you inward on entry. Move it toward the floor centre. (advisory)")
    for a in project.raw.get("player", {}).get("arrival") or []:
        p = a.get("pos") if isinstance(a, dict) else None
        if not (isinstance(p, (list, tuple)) and len(p) >= 2):
            continue                                  # malformed rows are the build's error, not a placement warning
        if off(p[0], p[1]):
            warnings.append(f"[[player.arrival]] entrance {a.get('entrance')}: pos ({int(p[0])}, {int(p[1])}) "
                            f"is off the walkmesh -- arriving through that door starts you off the floor.")
        else:
            d = near_edge(p[0], p[1])
            if d is not None:
                warnings.append(f"[[player.arrival]] entrance {a.get('entrance')}: pos ({int(p[0])}, "
                                f"{int(p[1])}) is only ~{d:.0f}u from a walkmesh edge (< the ~{R:.0f}u "
                                f"collision radius) -- the engine will shove you inward on entry. (advisory)")
    for gw in project.raw.get("gateway", []):
        zone = gw.get("zone", [])
        if zone:
            cx, cz = sum(p[0] for p in zone) / len(zone), sum(p[1] for p in zone) / len(zone)
            if off(cx, cz):
                warnings.append(
                    f"gateway -> field {_gateway_to(gw)}: zone centre ({int(cx)}, {int(cz)}) is off the "
                    f"walkmesh -- the player may not be able to reach the trigger.")
    for k, ev in enumerate(project.raw.get("event", [])):
        zone = ev.get("zone", [])
        if zone:
            cx, cz = sum(p[0] for p in zone) / len(zone), sum(p[1] for p in zone) / len(zone)
            if off(cx, cz):
                warnings.append(
                    f"event #{k}: zone centre ({int(cx)}, {int(cz)}) is off the walkmesh -- "
                    f"the player may not be able to walk into it.")
    # a chest is a solid object the player walks up to (like an NPC, it may sit just past the floor's back
    # edge), so only HARD-warn when it's grossly off -- well outside the floor footprint = the player can't
    # reach it to press X. A near-edge chest is fine (it has its own collision box).
    for k, ch in enumerate(project.raw.get("chest", [])):
        p = ch.get("pos")
        if p and off(p[0], p[1]) and gross_off(p[0], p[1]):
            warnings.append(
                f"[[chest]] #{k} at ({int(p[0])}, {int(p[1])}) is far off the walkmesh (well outside the "
                f"floor footprint) -- the player won't be able to reach it. Put it on, or just behind, the floor.")
    for j, lad in enumerate(project.raw.get("ladder", [])):
        if not lad.get("navigable"):
            continue                                         # the 2-tag bidirectional path lands on its own zones
        bottom = lad.get("bottom") or []
        top = lad.get("top") or []
        fl = lad.get("floor_landing") or (bottom[:2] if len(bottom) >= 2 else None)
        if fl and off(fl[0], fl[1]):                         # the bottom always dismounts onto a floor
            warnings.append(
                f"ladder #{j}: floor_landing ({int(fl[0])}, {int(fl[1])}) is off the walkmesh -- "
                f"you'll dismount off the floor at the bottom.")
        if lad.get("top_action", "floor") == "floor":        # a gateway/worldmap top has no floor to land on
            tl = lad.get("top_landing") or (top[:2] if len(top) >= 2 else None)
            if tl and off(tl[0], tl[1]):
                warnings.append(
                    f"ladder #{j}: top_landing ({int(tl[0])}, {int(tl[1])}) is off the walkmesh -- "
                    f"you'll dismount into a non-navigable area at the top. Put it on the walkable "
                    f"floor, or use a gateway/worldmap top_action if there's no floor up there.")
    _validate_cutscene_movement(project, wmesh, warnings)    # an actor cutscene's walks must not stall


def _validate_walkmesh_geometry(project: FieldProject, wmesh, warnings: list) -> None:
    """Reachability + degenerate-tri warnings for a (re)BUILT walkmesh (obj/quad/auto). A verbatim
    [walkmesh] bgi is the authoritative original and is SKIPPED -- some real fields legitimately reach
    floors by script, not on foot (e.g. UDFT: 9 of 23 walk-reachable), so checking it cries wolf."""
    if project.raw.get("walkmesh", {}).get("bgi"):
        return
    stranded = wmesh.all_floors() - wmesh.reachable_floors()
    if stranded:
        warnings.append(
            f"walkmesh: floor(s) {sorted(stranded)} not walk-reachable from the start "
            f"({len(stranded)} of {len(wmesh.all_floors())} floors stranded). A multi-floor "
            f"[walkmesh] obj whose floors have disjoint vertex sets (every stock field) loses its "
            f"cross-floor links -- rebuild_neighbors links only edges that SHARE vertex indices -- "
            f"ship the original with [walkmesh] bgi, or declare seams (docs/WALKMESH_EDITING.md).")
    degen = wmesh.degenerate_tris()
    if degen:
        warnings.append(
            f"walkmesh: {len(degen)} zero-area triangle(s) {degen[:5]}"
            f"{'...' if len(degen) > 5 else ''} -- collinear verts make a dead zone in the "
            f"engine's IsInQuad test (the player can't stand there); fix them in the .obj.")


class _WalkIndex:
    """World-space lookups over one BgiWalkmesh for the fork walkmesh-literal lint. Kept LOCAL (scene/bgi.py owns
    the engine-facing queries): tri -> floor by MEMBERSHIP (the floorList position -- what B_BGIFLOOR returns and
    EnablePath indexes), each tri's 3D world centroid, and every tri whose XZ projection holds a point together
    with its height there (a coarse bbox grid + ``bgi._pt_in_tri_xz``)."""

    def __init__(self, m):
        self.ntris, self.nfloors = len(m.tris), len(m.floors)
        wv = m.world_verts()
        nv = len(wv)
        self.floor_of: dict = {}
        for fi, fl in enumerate(m.floors):
            for t in fl.tri_ndx_list:
                self.floor_of.setdefault(int(t), fi)
        self.pts = [((wv[t.vtx[0]], wv[t.vtx[1]], wv[t.vtx[2]])
                     if all(0 <= int(i) < nv for i in t.vtx) else None) for t in m.tris]
        self.vset = [frozenset(int(i) for i in t.vtx) for t in m.tris]   # the face's vertex INDICES
        live = [p for p in self.pts if p]
        xs = [v[0] for p in live for v in p] or [0]
        zs = [v[2] for p in live for v in p] or [0]
        self.x0, self.z0 = min(xs), min(zs)
        n = max(1, int(len(live) ** 0.5))
        self.cs = max(max(xs) - self.x0, max(zs) - self.z0, 1) / n
        self.grid: dict = {}
        for ti, p in enumerate(self.pts):
            if not p:
                continue
            i0, i1 = self._cell(min(v[0] for v in p), self.x0), self._cell(max(v[0] for v in p), self.x0)
            j0, j1 = self._cell(min(v[2] for v in p), self.z0), self._cell(max(v[2] for v in p), self.z0)
            for i in range(i0, i1 + 1):
                for j in range(j0, j1 + 1):
                    self.grid.setdefault((i, j), []).append(ti)

    def _cell(self, v, o):
        return int((v - o) // self.cs)

    def centroid(self, t):
        p = self.pts[t] if 0 <= t < self.ntris else None
        return tuple(sum(v[k] for v in p) / 3.0 for k in range(3)) if p else None

    def at(self, x, z) -> list:
        """``[(tri, height), ...]`` -- every tri whose XZ projection holds (x, z), with its plane height there."""
        out = []
        for ti in self.grid.get((self._cell(x, self.x0), self._cell(z, self.z0)), ()):
            a, b, c = self.pts[ti]
            if not bgi._pt_in_tri_xz(x, z, a, b, c):
                continue
            den = (b[2] - c[2]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[2] - c[2])
            if den == 0:
                out.append((ti, float(a[1])))
                continue
            wa = ((b[2] - c[2]) * (x - c[0]) + (c[0] - b[0]) * (z - c[2])) / den
            wb = ((c[2] - a[2]) * (x - c[0]) + (a[0] - c[0]) * (z - c[2])) / den
            out.append((ti, wa * a[1] + wb * b[1] + (1.0 - wa - wb) * c[1]))
        return out

    def level(self, x, y, z, max_dy=None) -> list:
        """The tris a point at (x, y, z) stands on: those at (x, z) on the LEVEL nearest height ``y`` (ties kept).
        The level pick is what tells XZ-stacked floors apart (a balcony over the ground floor): swapping two stacked
        floors' faces keeps every tri id over the same XZ, and only the height says the id changed level.
        ``max_dy``: none when even the nearest level is farther than that from ``y`` (a mesh with ONE level there
        would otherwise call any height its own)."""
        hits = self.at(x, z)
        if not hits:
            return []
        best = min(abs(h - y) for _t, h in hits)
        if max_dy is not None and best > max_dy:
            return []
        return [t for t, h in hits if abs(h - y) <= best + 1.0]


# THE TRIANGLE ATTRIBUTE BYTE -- the high byte of a walkmesh triangle's u16 triFlags (Memoria Global/BGI.cs:103-119).
# Only three of its bits have an engine reader: STEP2 picks the actor's alternate footstep sound (FF9Snd.cs:1356-1360,
# unmasked); CPC closes the triangle to the CONTROLLED actor and NPC closes it to every other actor (WalkMesh.cs:
# 1144-1170), both ANDed with the field-wide mask SetTriangleFlagMask (0x27) sets -- 0 at every field load. STEP1 has no
# reader (stock's common 0x2001 behaves as 0x0001). The LOW byte is the engine's own state (bit 0 = active, toggled by
# EnablePath/EnablePathTriangle; 0x80 = a runtime "visited" scratch mark), so the kit authors and carries only the
# attribute byte and always ships the low byte as 0x01.
TRI_ATTR_CPC = 0x80            # closed to the player
TRI_ATTR_NPC = 0x40            # closed to everyone else
TRI_ATTR_STEP1 = 0x20          # the normal-footstep marker (no engine reader)
TRI_ATTR_STEP2 = 0x10          # the alternate footstep
TRI_LOW_ACTIVE = 0x01


def tri_attr(flags: int) -> int:
    """The attribute byte of a triFlags word."""
    return (int(flags) >> 8) & 0xFF


def _carry_tri_attributes(mesh, donor, built_floor_donors=None, named=None, trace=None) -> dict:
    """THE ATTRIBUTE CARRY: give each triangle of a REBUILT fork walkmesh (``[walkmesh] obj``) the attribute byte of
    the donor triangle it came from -- alternate footsteps and door strips -- instead of ``bgi.build``'s uniform 0x0001.
    Without it a reshaped fork silently loses every footstep surface and door strip its donor had.

    ``built_floor_donors[f]`` is the donor floor built floor ``f`` came from (:func:`bgi.obj_built_floor_donors`; None
    when unknown); ``named[f]`` says that came from an explicit ``o floor_<N>`` name rather than the one-unnamed-floor
    convention (which reads any single unnamed floor as donor floor 0, true only of a single-floor donor). Per built
    triangle ``u`` on floor ``f`` with donor floor ``d``:

    * ``d`` NAMED -- the name is the author's word (both exporters keep it through every edit). A UNIFORM donor floor
      (stock authored these bits per floor: 1989 of the 2018 floors of the 674 stock walkmeshes) gives its attribute
      to every face named into it, wherever the face moved and whatever it now lies over -- a door strip pulled in
      with its wall stays a strip, and a face added to the room over a deleted strip stays room (FLOOR). On a MIXED
      donor floor: the donor triangle with the same vertex-index set if it is on ``d`` and the face still stands on it
      or moved RIGIDLY (every vertex by one vector: a wall pulled in with its strip; a renumbering coincidence under
      the same indices is not rigid) (FACE) -- else the floor-``d`` donor triangles under the built centroid when they
      agree (POSITION); never another floor's.
    * ``d`` unknown or only by convention -- the same face (FACE), else the donor triangles under the centroid when
      they agree (POSITION), else, with no donor evidence at all, a uniform conventional floor's attribute (FLOOR).
    * Otherwise the triangle keeps the default (no attribute) and is counted ``unresolved`` (the build warns).

    THE SAME FACE otherwise is the donor triangle with the same vertex-index set (the editable re-export writes the
    donor's vertices in donor order, so an unedited or vertex-moved face keeps it), accepted only if the two still
    stand on each other AT THEIR LEVEL (either one's centroid is on the other, within _CARRY_LEVEL_DY of its height): a mesh
    another tool RE-NUMBERED shares index sets by coincidence -- with a floor stacked over it, even straight overhead --
    and a coincidence must not carry a door strip. Gate (studies/walkmesh-attrs/carry_gate.py): every stock walkmesh
    unedited, renumbered, nudged, unnamed, with an attribute floor moved 250u, or with floor 0 deleted -- 0 wrong.

    The low byte is always 0x01 (see the TRI_ATTR block): a donor's inactive walkmesh-animation frames (fields 404
    and 2930) load ACTIVE, as every rebuilt triangle did before. Mutates ``mesh`` in place and returns the counts
    ``{"floor", "face", "position", "unresolved", "tris", "donor_attrs"}`` (donor_attrs = the set of attribute bytes
    the donor uses). A donor with no attribute on any triangle (every kit-built mesh) has nothing to carry: the
    rebuild's default already matches it, and no geometry is indexed. ``trace`` (a list) receives each triangle's
    rule ("floor" / "face" / "position" / None) in order -- the stock gate's per-triangle receipt."""
    d_attr = [tri_attr(t.tri_flags) for t in donor.tris]
    if not any(d_attr):
        return {"floor": 0, "face": 0, "position": 0, "unresolved": 0, "tris": len(mesh.tris), "donor_attrs": {0}}
    D, B = _WalkIndex(donor), _WalkIndex(mesh)
    dwv, bwv = donor.world_verts(), mesh.world_verts()

    def stands(t, u, c) -> bool:
        """Do donor tri ``t`` and built tri ``u`` stand on each other AT THEIR LEVEL (within _CARRY_LEVEL_DY)?"""
        dc = D.centroid(t)
        return bool(c and dc and (t in D.level(*c, max_dy=_CARRY_LEVEL_DY) or u in B.level(*dc, max_dy=_CARRY_LEVEL_DY)))

    def rigid(t, u) -> bool:
        """Is built tri ``u`` donor tri ``t`` moved rigidly -- every shared vertex index shifted by one vector? A moved
        face is; a renumbering coincidence (unrelated positions under the same indices) is not."""
        ks = list(B.vset[u])
        if not all(0 <= k < len(dwv) and k < len(bwv) for k in ks):
            return False
        ds = [tuple(bwv[k][i] - dwv[k][i] for i in range(3)) for k in ks]
        return all(abs(a - b) <= 2 for dv in ds[1:] for a, b in zip(dv, ds[0]))
    floor_vals: dict = {}
    for t, fi in D.floor_of.items():
        floor_vals.setdefault(fi, set()).add(d_attr[t])
    uniform = {fi: next(iter(v)) for fi, v in floor_vals.items() if len(v) == 1}
    by_vset: dict = {}
    for t, vs in enumerate(D.vset):
        by_vset[vs] = None if vs in by_vset else t          # a duplicated face is ambiguous: never match it
    stats = {"floor": 0, "face": 0, "position": 0, "unresolved": 0, "tris": len(mesh.tris),
             "donor_attrs": set(d_attr)}
    bfd, nmd = list(built_floor_donors or ()), list(named or ())

    for u, tri in enumerate(mesh.tris):
        f = B.floor_of.get(u)
        d = bfd[f] if f is not None and f < len(bfd) else None
        if d is not None and d not in floor_vals:
            d = None                                       # a floor_<N> the donor never had: no word at all
        is_named = d is not None and f < len(nmd) and bool(nmd[f])
        c = B.centroid(u)
        t_idx = by_vset.get(B.vset[u])                    # the same-index face, unguarded
        t_face = t_idx if t_idx is not None and stands(t_idx, u, c) else None   # ...kept if they stand on each other
        pos = D.level(*c) if c else []
        attr, how = None, None
        if is_named:
            if d in uniform:
                attr, how = uniform[d], "floor"
            elif t_idx is not None and D.floor_of.get(t_idx) == d and (t_face is not None or rigid(t_idx, u)):
                attr, how = d_attr[t_idx], "face"          # index set AND name agree, and it overlaps or moved rigidly
            else:
                vals = {d_attr[t] for t in pos if D.floor_of.get(t) == d}
                if len(vals) == 1:
                    attr, how = vals.pop(), "position"
        else:
            if t_face is not None:
                attr, how = d_attr[t_face], "face"
            else:
                vals = {d_attr[t] for t in pos}
                if len(vals) == 1:
                    attr, how = vals.pop(), "position"
                elif not pos and d is not None and d in uniform:
                    attr, how = uniform[d], "floor"         # no donor evidence: a face added to the conventional floor
        if trace is not None:
            trace.append(how)
        if attr is None:
            stats["unresolved"] += 1
            continue
        tri.tri_flags = (attr << 8) | TRI_LOW_ACTIVE
        stats[how] += 1
    return stats


SURFACE_FOOTSTEP = {"alt": (TRI_ATTR_STEP2, TRI_ATTR_STEP1), "normal": (TRI_ATTR_STEP1, TRI_ATTR_STEP2)}   # (set, clear)
SURFACE_BLOCKS = {"player": (TRI_ATTR_CPC, TRI_ATTR_NPC), "npc": (TRI_ATTR_NPC, TRI_ATTR_CPC),
                  "both": (TRI_ATTR_CPC | TRI_ATTR_NPC, 0), "none": (0, TRI_ATTR_CPC | TRI_ATTR_NPC)}


_SURFACE_ON_BGI = ("[[surface]] cannot change a `[walkmesh] bgi`: that file ships byte for byte, as the donor wrote "
                   "it. Build the walkmesh from its .obj (`[walkmesh] obj = \"walkmesh.obj\"`, which `import "
                   "--editable` writes; the donor's footstep surfaces and door strips are carried onto it) and the "
                   "rows apply there.")


def _validate_surfaces(project: FieldProject, problems: list) -> None:
    """OFFLINE check of the ``[[surface]]`` rows (their shape, and a walkmesh they can apply to) and of the
    ``[player] footstep`` / ``footstep_alt`` sound ids."""
    pl = project.raw.get("player") or {}
    for key in ("footstep", "footstep_alt"):
        v = pl.get(key)
        if v is not None and not (isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 0xFFFF):
            problems.append(f"[player] {key} = {v!r}: a sound id 0-65535 (`ff9mapkit sfx-list`; stock footsteps "
                            f"use 907, 912, 914, 915, 923)")
    rows = project.raw.get("surface")
    if rows is None:
        return
    if not isinstance(rows, list):
        problems.append("[[surface]] must be an array of tables ([[surface]] rows)")
        return
    for i, row in enumerate(rows):
        problems.extend(_surface_problems(row, i))
    home = surface_home_problem(project.raw)
    if rows and home:
        problems.append(home)


def surface_home_problem(raw) -> "str | None":
    """Why this field has no walkmesh a ``[[surface]]`` row can mark (a BG-borrow field runs the real one; a
    ``[walkmesh] bgi`` ships byte for byte), or None. The one owner: the offline check and the Workspace's
    Surface editors both ask here."""
    if (raw.get("field") or {}).get("borrow_bg"):
        return ("[[surface]]: a BG-borrow field ships no walkmesh of its own (it runs the real one), so there "
                "is nothing to mark")
    if (raw.get("walkmesh") or {}).get("bgi"):
        return _SURFACE_ON_BGI
    return None


def surface_picks(floor, zone, tris, tri_floors) -> tuple:
    """THE ``[[surface]]`` triangle pick -- one owner for the build (:func:`_apply_surfaces`) and the Workspace's
    Place canvas, which highlights what a row marks.

    ``tris``: per triangle, its three world points ``(x, y, z)`` (only x and z are read, so the render frame's
    flipped y is fine); ``tri_floors``: per triangle, its floor index (None = on no floor: never picked);
    ``floor``: the row's RESOLVED floor index, or None for every floor; ``zone``: the row's world-XZ polygon, or
    None. A triangle is in when its CENTROID is -- it takes the surface whole. Returns ``(picked triangle
    indices, how many of them the zone cuts through)``."""
    poly = [(float(x), float(z)) for x, z in zone] if zone else None
    picked, cut = [], 0
    for ti, (pts, fi) in enumerate(zip(tris, tri_floors)):
        if fi is None or (floor is not None and fi != floor):
            continue
        if poly is not None:
            cx, cz = sum(p[0] for p in pts) / 3.0, sum(p[2] for p in pts) / 3.0
            if not _pathfind._in_poly(cx, cz, poly):
                continue
            # a corner ON the zone's edge is inside (a zone drawn along the triangle edges cuts nothing);
            # the even-odd test alone calls half of those boundary corners outside
            cut += not all(_pathfind.poly_gap(p[0], p[2], poly) <= 1.0 for p in pts)
        picked.append(ti)
    return picked, cut


def alt_footstep_inaudible(raw) -> "int | None":
    """The sound id an alternate-footstep triangle would play AND the floor too -- the surface is inaudible -- or
    None. Judged on what the build ships: the template's pair (``eventscan.TEMPLATE_FOOTSTEPS``, 912 / 912) unless
    ``[player] footstep`` / ``footstep_alt`` say otherwise. None for a verbatim fork (the donor's own player) or a
    field grafting ``[[player_func]]`` rows (their donor footstep rows are spliced in and decide)."""
    from . import eventscan as _eventscan
    if "verbatim_eb" in raw or raw.get("player_func"):
        return None
    pl = raw.get("player") or {}
    normal = pl.get("footstep", _eventscan.TEMPLATE_FOOTSTEPS[0])
    alt = pl.get("footstep_alt", _eventscan.TEMPLATE_FOOTSTEPS[1])
    return alt if normal == alt else None


def _surface_problems(row, i) -> list:
    """Offline shape check of one ``[[surface]]`` row (the build refuses what this reports)."""
    p, where = [], f"[[surface]] #{i + 1}"
    if not isinstance(row, dict):
        return [f"{where}: must be a table"]
    if row.get("footstep") is None and row.get("blocks") is None:
        p.append(f"{where}: sets nothing -- give it `footstep` (\"alt\" / \"normal\") and/or `blocks` "
                 f"(\"player\" / \"npc\" / \"both\" / \"none\")")
    if row.get("footstep") is not None and row["footstep"] not in SURFACE_FOOTSTEP:
        p.append(f"{where}: footstep = {row['footstep']!r} -- use \"alt\" (the alternate footstep sound) or \"normal\"")
    if row.get("blocks") is not None and row["blocks"] not in SURFACE_BLOCKS:
        p.append(f"{where}: blocks = {row['blocks']!r} -- use \"player\", \"npc\", \"both\" or \"none\"")
    fl = row.get("floor")
    if fl is not None and not (isinstance(fl, str) or (isinstance(fl, int) and not isinstance(fl, bool) and fl >= 0)):
        p.append(f"{where}: floor = {fl!r} -- a floor index (0, 1, ...) or the floor's `o` name in the .obj")
    zone = row.get("zone")
    if zone is not None:
        ok = isinstance(zone, list) and len(zone) >= 3 and all(
            isinstance(pt, (list, tuple)) and len(pt) == 2 and all(isinstance(c, (int, float)) for c in pt)
            for pt in zone)
        if not ok:
            p.append(f"{where}: zone must be 3 or more [x, z] world points (a polygon on the floor)")
    return p


def _apply_surfaces(project: FieldProject, mesh, floor_names, warnings) -> int:
    """Apply the field's ``[[surface]]`` rows, in file order, to a built walkmesh: each row picks triangles by
    ``floor`` (a built floor index, or the floor's ``o`` name in the .obj) and/or ``zone`` (a world-XZ polygon: a
    triangle is in when its CENTROID is -- it takes the surface whole), every triangle when it gives neither, and
    sets their attribute byte -- ``footstep`` = "alt" / "normal", ``blocks`` = "player" / "npc" / "both" / "none".
    Other attribute bits are kept. Returns how many rows applied; warns for a row that picks no triangle or whose
    zone cuts through triangles."""
    rows = project.raw.get("surface") or []
    if not rows:                                   # every walkmesh build passes here: no rows, no work
        return 0
    names = list(floor_names or ())
    wv = mesh.world_verts()
    tri_pts = [tuple(wv[v] for v in t.vtx) for t in mesh.tris]
    tri_floor = {ti: fi for fi, floor in enumerate(mesh.floors) for ti in floor.tri_ndx_list}
    tri_floors = [tri_floor.get(ti) for ti in range(len(mesh.tris))]
    for i, row in enumerate(rows):
        probs = _surface_problems(row, i)
        if probs:
            raise BuildError(probs[0])
        fl, zone = row.get("floor"), row.get("zone")
        if isinstance(fl, str):
            if fl not in names:
                raise BuildError(f"[[surface]] #{i + 1}: floor = {fl!r} names no floor of the walkmesh (its floors: "
                                 f"{', '.join(repr(n) for n in names if n) or 'unnamed'}) -- use the `o` name or an index")
            fl = names.index(fl)
        picked_ix, cut = surface_picks(fl, zone, tri_pts, tri_floors)
        picked = [mesh.tris[ti] for ti in picked_ix]
        if fl is not None and fl >= len(mesh.floors):
            raise BuildError(f"[[surface]] #{i + 1}: floor = {fl} but the walkmesh has {len(mesh.floors)} floor(s)")
        set_bits = clear_bits = 0
        for key, table in (("footstep", SURFACE_FOOTSTEP), ("blocks", SURFACE_BLOCKS)):
            if row.get(key) is not None:
                s, c = table[row[key]]
                set_bits, clear_bits = set_bits | s, clear_bits | c
        for tri in picked:
            attr = (tri_attr(tri.tri_flags) & ~clear_bits) | set_bits
            tri.tri_flags = (attr << 8) | TRI_LOW_ACTIVE
        if warnings is not None:
            if not picked:
                warnings.append(f"[[surface]] #{i + 1}: picks no triangle (no triangle's centre is inside its zone"
                                f"{' on that floor' if fl is not None else ''}) -- it changes nothing")
            elif cut:
                warnings.append(f"[[surface]] #{i + 1}: its zone cuts through {cut} triangle(s); each takes the surface "
                                f"whole (its centre is inside). Split the walkmesh where the surface changes for an "
                                f"exact edge.")
    return len(rows)


# --------------------------------------------------------------------------- [[mechanism]]
# A lever / lamp / bell that changes the room visibly (tile layers, a donor tile animation) and physically (walkmesh
# triangles) and keeps the end state on every later entry. The emitters are content/mechanism.py; this resolves the
# toml (layer names -> overlay indices, walkmesh pickers -> triangle ids, the donor scene's frame counts and load state,
# all range-checked: the engine checks no index and a bad one THROWS in-game) and the build wires the replay into
# Main_Init and the after-battle handler.
_MECH_PICKS = ("open", "close")


def _xz_points_ok(pts, n_min: int, *, i16: bool = False) -> bool:
    """A list of at least ``n_min`` ``[x, z]`` FINITE numeric points (a NaN picks arbitrary triangles and crashes the
    lints); ``i16`` also bounds them to the int16 a region's SetRegion stores (a larger one raises in the encoder)."""
    def ok(c):
        return (isinstance(c, (int, float)) and not isinstance(c, bool) and math.isfinite(c)
                and (not i16 or -32768 <= c <= 32767))
    return isinstance(pts, list) and len(pts) >= n_min and all(
        isinstance(pt, (list, tuple)) and len(pt) == 2 and all(ok(c) for c in pt) for pt in pts)


def _mechanism_problems(raw: dict, i: int, row) -> list:
    """Offline shape check of one ``[[mechanism]]`` row (no walkmesh or scene needed). A closed key set: the schema
    harvest lists every key ``flags`` looks for on a flag section's rows (requires_flag, set_flag, ...), none of which
    a mechanism reads -- accepted silently they would be a gate that never gates."""
    p, where = [], f"[[mechanism]] #{i + 1}"
    if not isinstance(row, dict):
        return [f"{where}: must be a table"]
    if not isinstance(row.get("name"), str) or not row["name"]:
        p.append(f"{where}: needs a `name` (what a [[choice]] option's `mechanism = ...` names)")
    else:
        where = f"[[mechanism]] {row['name']!r}"
    extra = sorted(set(row) - set(_mechanism.KEYS))
    if extra:
        p.append(f"{where}: {', '.join(map(repr, extra))} {'is not a key' if len(extra) == 1 else 'are not keys'} of "
                 f"[[mechanism]] (it takes {', '.join(_mechanism.KEYS)}) -- to gate a lever, gate the [[choice]] "
                 f"option that pulls it")
    fl = row.get("flag")
    if isinstance(fl, bool) or not isinstance(fl, int):
        p.append(f"{where}: needs a `flag` -- a [[flag]] name or an index: the save bit that holds its state")
    elif not 0 <= fl < 2048 * 8:
        p.append(f"{where}: flag = {fl} is not a gEventGlobal bit (0-16383)")
    if row.get("mode", "once") not in _mechanism.MODES:
        p.append(f"{where}: mode = {row.get('mode')!r} -- \"once\" (default) or \"toggle\"")
    zone = row.get("zone")
    if zone is not None and not (_xz_points_ok(zone, 4, i16=True) and len(zone) == 4):
        p.append(f"{where}: zone must be 4 [x, z] corners (the press region, like an [[event]] zone; -32768..32767)")
    if "bubble" in row and not isinstance(row["bubble"], bool):
        p.append(f"{where}: bubble = {row['bubble']!r} -- true or false")
    elif row.get("bubble") and zone is None:
        p.append(f"{where}: bubble needs a zone -- the \"!\" shows in the mechanism's own press zone")
    for key in ("show", "hide"):
        v = row.get(key, [])
        if not isinstance(v, list) or not all(
                isinstance(x, str) or (isinstance(x, int) and not isinstance(x, bool) and x >= 0) for x in v):
            p.append(f"{where}: {key} must be a list of [[layers]] images (\"bridge.png\") or overlay indices")
    if all(isinstance(row.get(k, []), list) for k in ("show", "hide")):
        both = [x for x in row.get("show", []) if x in row.get("hide", [])]
        if both:
            p.append(f"{where}: {both[0]!r} is in both show and hide -- an overlay is visible in one state")
    anims = row.get("anim", [])
    if not isinstance(anims, list):
        p.append(f"{where}: anim must be a list of {{ name = ... }} or {{ index, range = [first, last] }} tables")
        anims = []
    fld = raw.get("field") if isinstance(raw.get("field"), dict) else {}
    donor = "verbatim_eb" in raw or bool(fld.get("bgs") or fld.get("borrow_bg"))   # it draws the game's scene, not ours
    for a in anims:
        rng = a.get("range") if isinstance(a, dict) else None
        if isinstance(a, dict) and "name" in a:
            p += [f"{where}: {why}" for why in _own_anim_problems(raw, a, donor)]
        elif not (isinstance(a, dict) and isinstance(a.get("index"), int) and not isinstance(a.get("index"), bool)
                and a["index"] >= 0 and isinstance(rng, list) and len(rng) == 2
                and all(isinstance(x, int) and not isinstance(x, bool) and 0 <= x <= 255 for x in rng)):
            p.append(f"{where}: anim rows are {{ name = <a [[tile_animation]]> }} in a room with its own art, or "
                     f"{{ index = <anim>, range = [first, last] }} (frames 0-255) for the donor's on a --native fork")
            continue
        bad = sorted(set(a) - set(_mechanism.ANIM_KEYS))
        if bad:
            p.append(f"{where}: anim key(s) {', '.join(map(repr, bad))} -- an anim row takes "
                     f"{', '.join(_mechanism.ANIM_KEYS)}")
        sp = a.get("speed", _mechanism.DEFAULT_SPEED)
        if isinstance(sp, bool) or not isinstance(sp, int) or not _mechanism.MIN_SPEED <= sp <= _mechanism.MAX_SPEED:
            p.append(f"{where}: anim speed = {sp!r} -- {_mechanism.MIN_SPEED} to {_mechanism.MAX_SPEED} (256 = one frame "
                     f"a tick; faster steps over the frame the animation must stop on, slower can stall outright under "
                     f"the speed booster -- either way it never stops; stock plays at 80-256)")
        st = a.get("settle", "last")
        if st not in _mechanism.SETTLES and not (isinstance(st, int) and not isinstance(st, bool) and 0 <= st <= 255):
            p.append(f"{where}: anim settle = {st!r} -- \"last\", \"hidden\" or a frame number")
    idx = [a["index"] for a in anims if isinstance(a, dict) and isinstance(a.get("index"), int)]
    if len(idx) != len(set(idx)):
        p.append(f"{where}: anim {sorted({i for i in idx if idx.count(i) > 1})} listed twice -- the second play "
                 f"replaces the first, whose stop marker is never read")
    named_anims = [a["name"] for a in anims if isinstance(a, dict) and isinstance(a.get("name"), str)]
    if len(named_anims) != len(set(named_anims)):
        p.append(f"{where}: anim {sorted({n for n in named_anims if named_anims.count(n) > 1})} listed twice -- the "
                 f"second play replaces the first, whose stop marker is never read")
    for key in _MECH_PICKS:
        pk = row.get(key)
        if pk is None:
            continue
        if not isinstance(pk, dict) or not (set(pk) & {"floor", "zone", "tris"}) or set(pk) - {"floor", "zone", "tris"}:
            p.append(f"{where}: {key} = {{ floor = ..., zone = [[x, z], ...] }} or {{ tris = [...] }} -- the walkmesh "
                     f"triangles it {'opens' if key == 'open' else 'closes'}")
            continue
        if "tris" in pk and not (isinstance(pk["tris"], list) and pk["tris"]
                                 and all(isinstance(t, int) and not isinstance(t, bool) and t >= 0 for t in pk["tris"])):
            p.append(f"{where}: {key}.tris must be a list of triangle ids")
        pf = pk.get("floor")
        if pf is not None and not (isinstance(pf, str) or (isinstance(pf, int) and not isinstance(pf, bool) and pf >= 0)):
            p.append(f"{where}: {key}.floor = {pf!r} -- a floor index or its `o` name in the .obj")
        if "tris" in pk and ("floor" in pk or "zone" in pk):
            p.append(f"{where}: {key} takes `tris` OR a floor / zone picker, not both")
        if "zone" in pk and not _xz_points_ok(pk["zone"], 3):
            p.append(f"{where}: {key}.zone must be 3 or more finite [x, z] points")
    if not any(row.get(k) for k in ("show", "hide", "anim", "open", "close")):
        p.append(f"{where}: changes nothing -- give it show / hide / anim / open / close")
    sfx = row.get("sfx")
    if sfx is not None and (isinstance(sfx, bool) or not isinstance(sfx, int) or not 0 <= sfx <= 0xFFFF):
        p.append(f"{where}: sfx = {sfx!r} -- a sound id 0-65535 (`ff9mapkit sfx-list`)")
    if "verbatim_eb" in raw:
        p.append(f"{where}: a verbatim fork ships the donor's script whole -- not supported yet (fork it --native "
                 f"or --editable)")
    if any(isinstance(a, dict) and "index" in a and "name" not in a for a in anims) and not fld.get("bgs"):
        p.append(f"{where}: anim = {{ index = ... }} plays a DONOR tile animation, which only a --native fork's scene "
                 f"carries; a room with its own art names one of its [[tile_animation]] rows: {{ name = ... }}")
    named = [x for k in ("show", "hide") for x in (row.get(k) or []) if isinstance(x, str)] \
        if all(isinstance(row.get(k, []), list) for k in ("show", "hide")) else []
    if named and (fld.get("borrow_bg") or fld.get("bgs")):
        p.append(f"{where}: {named[0]!r} -- a {'BG-borrow' if fld.get('borrow_bg') else '--native'} field runs the "
                 f"donor's scene, whose overlays are not [[layers]]: name them by overlay index")
    numbered = [x for k in ("show", "hide") for x in (row.get(k) or []) if isinstance(x, int)] \
        if all(isinstance(row.get(k, []), list) for k in ("show", "hide")) else []
    counts = fld.get("borrow_scene_counts")
    if numbered and fld.get("borrow_bg") and not (
            isinstance(counts, list) and len(counts) == 2
            and all(isinstance(c, int) and not isinstance(c, bool) and c >= 0 for c in counts)):
        p.append(f"{where}: an overlay index on a BG-borrow field needs [field] borrow_scene_counts = [<overlays>, "
                 f"<anims>] (the donor .bgs header's counts) to range-check it -- ShowTile throws past the end")
    return p


def _own_anim_problems(raw: dict, a: dict, donor: bool) -> list:
    """What is wrong with ``anim = { name = ... }``: the room's own ``[[tile_animation]]``, played once by the mechanism."""
    name = a["name"]
    if not isinstance(name, str) or not name:
        return [f"anim name = {name!r} -- the `name` of one of the room's [[tile_animation]] rows"]
    p = [f"anim {name!r} takes a name OR an index, not both"] if "index" in a else []
    if donor:
        return p + [f"anim {name!r}: this field draws the game's own scene, which has no [[tile_animation]] of yours -- "
                    f"give the donor's animation by index"]
    rows = raw.get("tile_animation")
    row = next((r for r in rows if isinstance(r, dict) and r.get("name") == name), None) if isinstance(rows, list) else None
    if row is None:
        return p + [f"anim {name!r} names no [[tile_animation]]"]
    n = len(row["images"]) if isinstance(row.get("images"), list) else 0     # its own shape is reported there
    rng = a.get("range", [0, n - 1])
    if not (isinstance(rng, list) and len(rng) == 2 and all(isinstance(x, int) and not isinstance(x, bool) for x in rng)):
        return p + [f"anim {name!r}: range = [first, last], two of its pictures (left out: all of them, in order)"]
    st = a.get("settle", "last")
    out = [v for v in rng + ([st] if isinstance(st, int) and not isinstance(st, bool) else []) if n and not 0 <= v < n]
    if out:
        p.append(f"anim {name!r}: picture {out[0]} -- it has {n}, 0 to {n - 1} (the engine reads past the list unchecked "
                 f"and throws)")
    return p


def _mechanism_refs(raw: dict) -> list:
    """``(where, name, row)`` for everything that pulls a mechanism: [[choice]] and [ate] options, and a scene's
    ``{ mechanism = "<name>" }`` step. Never
    raises on a malformed table (lint's never-crash contract): a non-list ``options`` is skipped, a non-string name is
    returned as is for :func:`_validate_mechanisms` to report."""
    def opts(tbl):
        o = tbl.get("options") if isinstance(tbl, dict) else None
        return o if isinstance(o, list) else []
    out = []
    choices = raw.get("choice")
    for ci, ch in enumerate(choices if isinstance(choices, list) else []):
        for oi, opt in enumerate(opts(ch)):
            if isinstance(opt, dict) and "mechanism" in opt:
                out.append((f"[[choice]] #{ci} option {oi}", opt["mechanism"], opt))
    for oi, opt in enumerate(opts(raw.get("ate"))):
        if isinstance(opt, dict) and "mechanism" in opt:
            out.append((f"[ate] option {oi}", opt["mechanism"], opt))
    for ci, cs in enumerate(_cutscene.blocks(raw.get("cutscene"))):
        steps = cs.get("steps")
        for si, s in enumerate(steps if isinstance(steps, list) else []):
            if isinstance(s, dict) and "mechanism" in s:
                out.append((f"[[cutscene]] #{ci} step {si}", s["mechanism"], s))
    return out


def _resolve_mechanism_steps(steps, bodies: dict) -> list:
    """A scene's ``{ mechanism = "<name>" }`` steps with that mechanism's own bytes in them (``_code``): what pulling it
    from a menu or its press zone runs, in the scene's locked entry."""
    return [{**s, "_code": bodies[s["mechanism"]]} if isinstance(s, dict) and s.get("mechanism") in bodies else s
            for s in steps]


def _option_flag_writes(opt: dict) -> dict:
    """``{flag: value}`` an option's own ``set_flag`` / ``set_flags`` WRITE (resolved ints; anything else skipped)."""
    out = {}
    sf = opt.get("set_flag")
    if isinstance(sf, (list, tuple)) and sf and isinstance(sf[0], int) and not isinstance(sf[0], bool):
        out[int(sf[0])] = sf[1] if len(sf) > 1 else 1
    sfs = opt.get("set_flags")
    for p in sfs if isinstance(sfs, list) else []:
        if isinstance(p, dict) and isinstance(p.get("flag"), int) and not isinstance(p.get("flag"), bool):
            out[int(p["flag"])] = p.get("value", 1)
    return out


def _validate_mechanisms(project: FieldProject, problems: list) -> None:
    rows = project.raw.get("mechanism")
    if rows is not None and not isinstance(rows, list):
        problems.append("[[mechanism]] must be an array of tables ([[mechanism]] rows)")
        rows = []
    rows = rows or []
    seen = set()
    for i, row in enumerate(rows):
        problems.extend(_mechanism_problems(project.raw, i, row))
        nm = row.get("name") if isinstance(row, dict) else None
        if isinstance(nm, str):
            if nm in seen:
                problems.append(f"[[mechanism]] {nm!r}: two mechanisms share the name")
            seen.add(nm)
    flag_of = {r["name"]: r.get("flag") for r in rows if isinstance(r, dict) and isinstance(r.get("name"), str)}
    for where, ref, opt in _mechanism_refs(project.raw):   # runs with no rows too: the build would raise on it
        if not isinstance(ref, str):
            problems.append(f"{where}: mechanism = {ref!r} -- the name of one [[mechanism]] (a string)")
        elif ref not in seen:
            problems.append(f"{where}: mechanism = {ref!r} names no [[mechanism]]")
        elif flag_of.get(ref) in _option_flag_writes(opt):
            if _option_flag_writes(opt)[flag_of[ref]] in (0, False):
                problems.append(f"{where}: clears flag {flag_of[ref]} AND pulls [[mechanism]] {ref!r}, whose state that "
                                f"flag is -- the clear lands first, so every pick pulls it from OFF (a once lever "
                                f"plays again each time). Drop the set_flag: the pull owns the flag")
            else:
                problems.append(f"{where}: writes flag {flag_of[ref]} AND pulls [[mechanism]] {ref!r}, whose state that "
                                f"flag is -- the write lands first, so the pull sees it already set and never runs. "
                                f"Drop the set_flag: the pull sets it")
    for ci, cs in enumerate(_cutscene.blocks(project.raw.get("cutscene"))):
        written = set()                                    # flags this scene has already set by the time it pulls
        for si, s in enumerate(cs.get("steps") if isinstance(cs.get("steps"), list) else []):
            if not isinstance(s, dict):
                continue
            ref = s.get("mechanism")
            if isinstance(ref, str) and flag_of.get(ref) in written:
                problems.append(f"[[cutscene]] #{ci} step {si}: pulls [[mechanism]] {ref!r}, but an earlier step sets flag "
                                f"{flag_of[ref]}, which is its state -- the pull sees it already set and nothing moves. "
                                f"Drop that set_flag: the pull sets it")
            written |= set(_option_flag_writes(s))
    choices = project.raw.get("choice")
    for ci, ch in enumerate(choices if isinstance(choices, list) else []):
        if not isinstance(ch, dict) or (ch.get("trigger") or "action") != "walk" or "flag" not in ch:
            continue
        opts = ch.get("options") if isinstance(ch.get("options"), list) else []
        for ref in {o.get("mechanism") for o in opts if isinstance(o, dict) and isinstance(o.get("mechanism"), str)}:
            if ref in flag_of and flag_of[ref] == ch["flag"]:
                problems.append(f"[[choice]] #{ci}: its once flag {ch['flag']} is the state of [[mechanism]] {ref!r}, "
                                f"which an option pulls -- the walk trigger sets it before the menu, so the pull "
                                f"never runs. Give the [[choice]] its own flag")
    by_anim = {}
    for r in rows:
        if isinstance(r, dict) and isinstance(r.get("anim"), list):
            for a in r["anim"]:
                key = (a["name"] if isinstance(a.get("name"), str) else a.get("index")) if isinstance(a, dict) else None
                if isinstance(key, (str, int)):
                    by_anim.setdefault(key, []).append(str(r.get("name")))
    for idx, names in sorted(by_anim.items(), key=lambda kv: str(kv[0])):
        if len(set(names)) > 1:
            problems.append(f"[[mechanism]] {', '.join(map(repr, sorted(set(names))))} all play anim {idx!r} -- one "
                            f"animation has one resting frame and one stop marker; give it to one mechanism")


def _native_scene(project: FieldProject):
    """A --native fork's donor scene, read from its .bgs: ``overlays`` / ``cameras`` (counts), ``frames`` (per
    animation, its ``(target, hold)`` frames -- the bound the animation ops index unchecked) and ``load_hidden`` (the
    overlays the scene loads hidden: neither Active in the .bgs nor an animation's frame 0)."""
    from types import SimpleNamespace
    from .scene import bgs as _bgs
    data = project.path(project.field["bgs"]).read_bytes()
    hdr = _bgs.parse_header(data)
    return SimpleNamespace(overlays=int(hdr.overlayCount), cameras=int(hdr.cameraCount),
                           frames=_bgs.parse_anim_frames(data),
                           load_hidden=frozenset(set(range(hdr.overlayCount)) - _bgs.overlays_visible_at_load(data)))


def _mechanism_overlay(project: FieldProject, ref, where: str, scene=None) -> int:
    """A ``show`` / ``hide`` entry -> the scene's overlay index, range-checked (ShowTile does no bounds check). A string
    is a ``[[layers]]`` image (its position in [[layers]] is its overlay -- a novel or --editable field only); an int is
    the overlay itself -- below a --native fork's .bgs overlay count (``scene``), a BG-borrow field's pinned
    ``borrow_scene_counts``, or the layer count."""
    layers = project.raw.get("layers", []) or []
    if isinstance(ref, str):
        hits = [i for i, ly in enumerate(layers) if ly.get("image") == ref or Path(str(ly.get("image"))).name == ref]
        if len(hits) != 1:
            raise BuildError(f"{where}: {ref!r} {'names no' if not hits else 'names more than one'} [[layers]] image")
        return hits[0]
    if scene is not None:
        count = scene.overlays
    elif project.field.get("borrow_bg"):
        counts = project.field.get("borrow_scene_counts")
        if not counts:
            raise BuildError(f"{where}: overlay {ref} on a BG-borrow field needs [field] borrow_scene_counts = "
                             f"[overlays, anims] (the donor .bgs header) to range-check it")
        count = int(counts[0])
    else:
        count = len(layers)
    if not 0 <= int(ref) < min(count, 256):
        raise BuildError(f"{where}: overlay {ref} is out of range (the scene has {count}) -- ShowTile would throw")
    return int(ref)


def _mechanism_walkmesh(project: FieldProject):
    """The walkmesh a mechanism's triangle ids index: the built one, or a BG-borrow field's real one."""
    if project.field.get("borrow_bg"):
        return _borrow_walkmesh(project)
    return bgi.BgiWalkmesh.from_bytes(resolve_walkmesh(project, resolve_camera(project), []))


def resolve_mechanisms(project: FieldProject, wmesh=None) -> list:
    """Every ``[[mechanism]]`` resolved to a :class:`content.mechanism.Mechanism` against ``wmesh`` (resolved here when
    None): layer images -> overlay indices, ``open`` / ``close`` pickers -> triangle ids on the BUILT mesh (a ``floor`` /
    ``zone`` picks by centroid exactly as [[surface]] does; ``tris`` are ids, checked against the mesh), donor animations
    checked against a --native .bgs (index, every frame of the range, a frame ``settle``), the room's own by their
    ``[[tile_animation]]`` name (its id from :func:`tile_animation_layout`), and the scene's load state.
    Raises BuildError on anything the engine would throw on."""
    rows = project.raw.get("mechanism") or []
    if not rows:
        return []
    probs = []
    for i, row in enumerate(rows):
        probs.extend(_mechanism_problems(project.raw, i, row))
    if probs:
        raise BuildError(probs[0])
    mesh = wmesh if wmesh is not None else _mechanism_walkmesh(project)
    names = []
    wm_cfg = project.raw.get("walkmesh", {}) or {}
    if wm_cfg.get("obj") and not wm_cfg.get("bgi"):
        names = bgi.obj_floor_names(str(project.path(wm_cfg["obj"])))
    tri_pts = tri_floors = None
    if mesh is not None:
        wv = mesh.world_verts()
        tri_pts = [tuple(wv[v] for v in t.vtx) for t in mesh.tris]
        tf = {ti: fi for fi, floor in enumerate(mesh.floors) for ti in floor.tri_ndx_list}
        tri_floors = [tf.get(ti) for ti in range(len(mesh.tris))]
    scene = _native_scene(project) if project.field.get("bgs") else None
    load_hidden = (scene.load_hidden if scene is not None
                   else None if project.field.get("borrow_bg") else frozenset())
    load_closed = (frozenset(i for i, t in enumerate(mesh.tris) if not t.tri_flags & 1) if mesh is not None
                   else frozenset())
    own = {t.name: (i, len(t.frames)) for t, i, _base in tile_animation_layout(project)}
    out = []
    for row in rows:
        where = f"[[mechanism]] {row['name']!r}"
        picks = {}
        for key in _MECH_PICKS:
            pk = row.get(key)
            if not pk:
                picks[key] = []
                continue
            if mesh is None:
                raise BuildError(f"{where}: {key} needs the walkmesh, and this field has none to read "
                                 f"(a BG-borrow toml without its sibling walkmesh.bgi)")
            if "tris" in pk:
                bad = [t for t in pk["tris"] if not 0 <= t < len(mesh.tris)]
                if bad:
                    raise BuildError(f"{where}: {key}.tris {bad} are not triangles of the walkmesh (it has "
                                     f"{len(mesh.tris)}) -- EnablePathTriangle would throw")
                picks[key] = sorted(set(int(t) for t in pk["tris"]))
                continue
            fl = pk.get("floor")
            if isinstance(fl, str):
                if fl not in names:
                    raise BuildError(f"{where}: {key}.floor = {fl!r} names no floor of the walkmesh .obj")
                fl = names.index(fl)
            if fl is not None and not 0 <= int(fl) < len(mesh.floors):
                raise BuildError(f"{where}: {key}.floor = {fl} but the walkmesh has {len(mesh.floors)} floor(s)")
            picked, _cut = surface_picks(fl, pk.get("zone"), tri_pts, tri_floors)
            picks[key] = sorted(picked)
        anims = []
        for a in row.get("anim", []) or []:
            if "name" in a:
                idx, n = own[a["name"]]
                first, last = (int(v) for v in a.get("range", (0, n - 1)))
                anims.append(_mechanism.Anim(idx, first, last, int(a.get("speed", _mechanism.DEFAULT_SPEED)),
                                             a.get("settle", "last"), own=True))
                continue
            idx, (first, last) = int(a["index"]), (int(a["range"][0]), int(a["range"][1]))
            hold = 1
            if scene is not None:
                if not 0 <= idx < len(scene.frames):
                    raise BuildError(f"{where}: anim {idx} is out of range (the scene has {len(scene.frames)}) -- "
                                     f"RunTileAnimationEx would throw")
                n = len(scene.frames[idx])
                st = a.get("settle", "last")
                for what, fr in (("range", first), ("range", last), ("settle", st if isinstance(st, int) else 0)):
                    if not 0 <= fr < n:
                        raise BuildError(f"{where}: anim {idx} {what} frame {fr} is past its {n} frame(s) (0-{n - 1}) "
                                         f"-- the engine indexes the frame list unchecked and throws")
                lo, hi = min(first, last), max(first, last)
                hold = max([1] + [int(h) for _t, h in scene.frames[idx][lo:hi + 1]])
                ends = (int(scene.frames[idx][first][1]), int(scene.frames[idx][last][1]))
            else:
                ends = (1, 1)
            anims.append(_mechanism.Anim(idx, first, last, int(a.get("speed", _mechanism.DEFAULT_SPEED)),
                                         a.get("settle", "last"), hold, first_hold=ends[0], last_hold=ends[1]))
        show = [_mechanism_overlay(project, r, where, scene) for r in row.get("show", []) or []]
        hide = [_mechanism_overlay(project, r, where, scene) for r in row.get("hide", []) or []]
        if set(show) & set(hide):
            raise BuildError(f"{where}: overlay {sorted(set(show) & set(hide))[0]} is in both show and hide (by name "
                             f"and by index) -- an overlay is visible in one state")
        if scene is not None:
            for a in anims:
                drawn = sorted({t for t, _h in scene.frames[a.index]} & (set(show) | set(hide)))
                if drawn:
                    raise BuildError(f"{where}: overlay {drawn[0]} is a frame of anim {a.index}, which this mechanism "
                                     f"plays -- the animation draws its own frames (use its `settle`), so a show / "
                                     f"hide of one would end the pull and the replay differently")
        out.append(_mechanism.Mechanism(
            name=row["name"], flag=int(row["flag"]), mode=row.get("mode", "once"),
            show=show, hide=hide,
            anims=anims, open_tris=picks["open"], close_tris=picks["close"], sfx=row.get("sfx"),
            zone=[list(p) for p in row["zone"]] if row.get("zone") else None, bubble=bool(row.get("bubble")),
            load_hidden=load_hidden, load_closed=load_closed))
    return out


def _zone_meets_tri(zone, a, b, c) -> bool:
    """Does polygon ``zone`` (``[(x, z), ...]``) overlap the XZ triangle ``a, b, c`` (a corner of either inside the other,
    or crossing edges)? Exact -- a sampled test called a wide zone over open floor 'unreachable'."""
    tri = (a, b, c)
    if any(_pathfind._in_poly(p[0], p[1], zone) for p in tri):
        return True
    if any(bgi._pt_in_tri_xz(p[0], p[1], (a[0], 0, a[1]), (b[0], 0, b[1]), (c[0], 0, c[1])) for p in zone):
        return True
    n = len(zone)
    return any(_pathfind._crosses(tri[i], tri[(i + 1) % 3], zone[j], zone[(j + 1) % n])
               for i in range(3) for j in range(n))


def _lint_mechanisms(project: FieldProject, wmesh, warnings: list, refused: list | None = None) -> None:
    """Warnings for a mechanism that defeats itself or the field (the engine is silent about all of them):

    * an index the build REFUSES (an overlay / triangle / animation frame out of range, a floor the .obj lacks, a picker
      on a borrow with no walkmesh): reported here too, into ``refused`` -- `walkmesh verify` and lint must not read
      clean on a toml the build rejects (a SHAPE problem is validate's, reported once there);
    * an ``open`` / ``close`` picker that picks no triangle;
    * the player's spawn, an arrival or an NPC on a triangle a mechanism holds closed in either state -- he can step off
      it but never back on. Judged per floor (a shared edge with an open neighbour is not stranded; a stacked floor
      is judged on its own);
    * the mechanism's own press zone: off the walkmesh, or overlapping no triangle the player can stand on in a state
      it is pulled from (a once lever: OFF; a toggle: both) -- the mechanism's own closures, the walkmesh's load state
      and door strips counted, other mechanisms not (a chained puzzle opens the way);
    * a stock save bit (below the safe band) as the state -- legitimate only with its stock meaning;
    * on a --native fork: a ``hide`` overlay the donor loads hidden (the OFF state SHOWS it, which the donor never does
      at load -- 704's bell frames 21 / 22), a ``close`` triangle the walkmesh ships closed (the OFF state opens it),
      and a toggle's animation whose donor shows more than its first frame at load (the way back ends on that frame
      alone, a reload shows the donor's set);
    * a multi-camera field: the engine keeps a walkmesh copy per camera and a triangle op reaches only the current one
      (walking still reads the shared table; an NPC's PathTo and click-to-move read the copy)."""
    rows = project.raw.get("mechanism") or []
    if not rows or not isinstance(rows, list):
        return
    if any(_mechanism_problems(project.raw, i, r) for i, r in enumerate(rows)):
        return
    try:
        mechs = resolve_mechanisms(project, wmesh)
    except BuildError as e:
        msg = f"{e} (the build refuses this)"
        warnings.append(msg)
        if refused is not None:
            refused.append(msg)
        return
    if wmesh is None:
        return
    scene = _native_scene(project) if project.field.get("bgs") else None
    for row, m in zip(rows, mechs):
        for key, tris in (("open", m.open_tris), ("close", m.close_tris)):
            if row.get(key) and not tris:
                warnings.append(f"[[mechanism]] {m.name!r}: its {key} picks no triangle -- it changes nothing there")
        if m.flag < _flags.FIRST_SAFE_FLAG:
            warnings.append(f"[[mechanism]] {m.name!r}: flag {m.flag} is a stock save bit (below "
                            f"{_flags.FIRST_SAFE_FLAG}) -- right only with its stock meaning (a fork's own door)")
        stripped = sorted(t for t in set(m.open_tris) | set(m.close_tris)
                          if tri_attr(wmesh.tris[t].tri_flags) & TRI_ATTR_CPC)
        if stripped:
            warnings.append(f"[[mechanism]] {m.name!r}: triangle(s) {stripped} are a door strip closed to the player "
                            f"([[surface]] blocks, or the donor's) -- EnablePathTriangle cannot lift that, so he never "
                            f"walks them in either state")
        shipped_shut = sorted(set(m.close_tris) & m.load_closed)
        if shipped_shut:
            warnings.append(f"[[mechanism]] {m.name!r}: close triangle(s) {shipped_shut} ship CLOSED in this walkmesh, so "
                            f"the OFF state OPENS them, which the walkmesh never does at load")
        if scene is not None:
            for o in m.hide:
                if o in scene.load_hidden:
                    warnings.append(f"[[mechanism]] {m.name!r}: hide overlay {o} loads HIDDEN in the donor scene, so "
                                    f"the OFF state shows it, which the donor never does at load -- list only the "
                                    f"overlays the donor shows (an animation's frames past 0 load hidden)")
            if m.mode == "toggle":
                for a in (a for a in m.anims if a.first == 0):        # first != 0: rest(False) draws it
                    shown = {t for t, _h in scene.frames[a.index]} - scene.load_hidden
                    if shown - {scene.frames[a.index][a.first][0]}:
                        warnings.append(f"[[mechanism]] {m.name!r}: anim {a.index} shows overlays {sorted(shown)} at "
                                        f"load; a toggle's way back ends on frame {a.first} alone, so a reload "
                                        f"looks different from the moment after the pull")
    closed = set().union(*(_mechanism.closed_in(m, True) | _mechanism.closed_in(m, False) for m in mechs))
    if closed:
        floor_of = {ti: fi for fi, fl in enumerate(wmesh.floors) for ti in fl.tri_ndx_list}

        def shut(x, z) -> str | None:
            """None when the point is not stranded; else "" (every floor under it is closed there) or a note naming
            the closed floor and the open one(s) it is ALSO over (a pos has no floor: the lint cannot tell which)."""
            by_floor = {}
            for t in wmesh.tris_at(int(round(x)), int(round(z))):
                by_floor.setdefault(floor_of.get(t), []).append(t)
            shut_fl = [f for f, ts in by_floor.items() if all(t in closed for t in ts)]
            if not shut_fl:
                return None
            open_fl = sorted(f for f in by_floor if f not in shut_fl)
            return (f" (on floor {shut_fl[0]}; the point is also over open floor(s) {open_fl} -- if it stands on floor "
                    f"{shut_fl[0]})") if open_fl else ""

        pl = project.raw.get("player") or {}
        sp = pl.get("spawn")
        if sp and (why := shut(sp[0], sp[1])) is not None:
            warnings.append(f"player spawn ({int(sp[0])}, {int(sp[1])}) is on a triangle a [[mechanism]] closes{why} -- "
                            f"he can walk off it but never back on")
        for a in pl.get("arrival") or []:
            p = a.get("pos") if isinstance(a, dict) else None
            if isinstance(p, (list, tuple)) and len(p) >= 2 and (why := shut(p[0], p[1])) is not None:
                warnings.append(f"[[player.arrival]] entrance {a.get('entrance')}: pos ({int(p[0])}, {int(p[1])}) is "
                                f"on a triangle a [[mechanism]] closes{why}")
        for i, n in enumerate(project.raw.get("npc", []) or []):
            p = n.get("pos")
            if p and len(p) >= 2 and (why := shut(p[0], p[1])) is not None:
                warnings.append(f"NPC {n.get('name', f'#{i}')!r} at ({int(p[0])}, {int(p[1])}) stands on a triangle "
                                f"a [[mechanism]] closes{why}")
    wv = wmesh.world_verts()
    for m in mechs:
        if not m.zone:
            continue
        zone = [tuple(p) for p in m.zone]
        touched = [ti for ti in range(len(wmesh.tris))
                   if _zone_meets_tri(zone, *((wv[v][0], wv[v][2]) for v in wmesh.tris[ti].vtx))]
        if not touched:
            warnings.append(f"[[mechanism]] {m.name!r}: its press zone is off the walkmesh -- the player can never "
                            f"stand in it")
            continue
        for on in ((False,) if m.mode == "once" else (False, True)):
            walk = set(m.open_tris if on else m.close_tris)
            stand = _pathfind.PlayerWalkmesh(wmesh, opened=walk & m.load_closed,      # only what the state activates:
                                             closed=(m.close_tris if on else m.open_tris))   # a strip stays a strip
            if all(ti in stand.closed for ti in touched):
                warnings.append(f"[[mechanism]] {m.name!r}: its press zone lies on triangles closed while it can be "
                                f"pulled ({'ON' if on else 'OFF'}) -- the player may never reach it")
                break
    cams = len(camera_cfgs(project))
    if scene is not None:
        cams = max(cams, scene.cameras)
    if cams > 1 and closed:
        warnings.append("[[mechanism]] on a multi-camera field: the engine keeps a walkmesh copy per camera and a "
                        "triangle op reaches only the current camera's -- walking stays right (it reads the shared "
                        "table), but an NPC's PathTo / click-to-move on another camera may not see the change")


def _lint_mechanism_flags(raw: dict) -> list:
    """Logic notes on a mechanism's flag (no walkmesh needed): two mechanisms on ONE flag replay each other's ON state
    (pulling either shows both on the next entry), and another writer of the flag (an [[event]], a [[choice]] option's
    set_flag, a [[chest]], a cutscene step) changes the room only on the NEXT entry -- the replay draws it, but nothing
    plays the change now. Pull the mechanism from a [[choice]] option instead (`mechanism = "<name>"`), or from the scene itself (a ``mechanism``
    step); a scene that does so may name the flag as its own too."""
    out, by_flag = [], {}
    rows = raw.get("mechanism")
    for row in rows if isinstance(rows, list) else []:
        if isinstance(row, dict) and isinstance(row.get("flag"), int) and not isinstance(row.get("flag"), bool):
            by_flag.setdefault(int(row["flag"]), []).append(str(row.get("name")))
    for f, names in by_flag.items():
        if len(names) > 1:
            out.append(f"[[mechanism]] {', '.join(map(repr, names))} share flag {f}: pulling one replays every one of "
                       f"them ON on the next entry (advisory)")
    if not by_flag:
        return out

    def flag_of(v):
        if isinstance(v, (list, tuple)) and v and isinstance(v[0], int) and not isinstance(v[0], bool):
            return int(v[0])
        return int(v) if isinstance(v, int) and not isinstance(v, bool) else None

    def rows_of(key):
        v = raw.get(key)
        return [r for r in v if isinstance(r, dict)] if isinstance(v, list) else []

    def set_flags_of(d, who):
        v = d.get("set_flags")
        return [(flag_of(q.get("flag")), f"{who} set_flags") for q in (v if isinstance(v, list) else [])
                if isinstance(q, dict) and q.get("value", 1) not in (0, False)]

    writers = []
    for k, ev in enumerate(rows_of("event")):
        who = f"[[event]] {ev.get('name', '#' + str(k))!r}"
        writers += [(flag_of(ev.get("set_flag")), who)]
        if ev.get("once", True):
            writers += [(flag_of(ev.get("flag")), who)]
    pulls = {id(opt) for _w, _r, opt in _mechanism_refs(raw)}     # validate owns an option that pulls AND writes
    for c, ch in enumerate(rows_of("choice")):
        if (ch.get("trigger") or "action") == "walk":
            writers += [(flag_of(ch.get("flag")), f"[[choice]] #{c} (its walk trigger's once flag)")]
        for oi, o in enumerate(ch.get("options") if isinstance(ch.get("options"), list) else []):
            if isinstance(o, dict) and id(o) not in pulls:
                writers += [(flag_of(o.get("set_flag")), f"[[choice]] #{c} option {oi}")]
                writers += set_flags_of(o, f"[[choice]] #{c} option {oi}")
    for k, chest in enumerate(rows_of("chest")):
        writers += [(flag_of(chest.get("flag")), f"[[chest]] #{k}")]
    state_of = {str(r["name"]): r.get("flag") for r in rows if isinstance(r, dict) and isinstance(r.get("name"), str)}
    for cs in _cutscene.blocks(raw.get("cutscene")):
        steps = [st for st in (cs.get("steps") if isinstance(cs.get("steps"), list) else []) if isinstance(st, dict)]
        here = {state_of.get(st["mechanism"]) for st in steps if isinstance(st.get("mechanism"), str)}   # it pulls them
        for j, st in enumerate(steps):
            writers += [(flag_of(st.get("set_flag")), f"cutscene step #{j}")]
        ends = [(flag_of(cs.get("flag")), "cutscene (its once flag)")] if cs.get("once", True) else []
        writers += [w for w in ends + set_flags_of(cs, "cutscene") if w[0] not in here]
    for k, h in enumerate(rows_of("on_entry")):
        writers += set_flags_of(h, f"[[on_entry]] #{k}")
        if h.get("once", True):
            writers += [(flag_of(h.get("flag")), f"[[on_entry]] #{k} (its once flag)")]
    for k, co in enumerate(rows_of("coop")):
        writers += [(flag_of(co.get("set_flag")), f"[[coop]] gate {co.get('name', '#' + str(k))!r}")]
    for gw in rows_of("gateway"):
        writers += set_flags_of(gw, f"gateway -> {_gateway_to(gw)}")
    for f, who in writers:
        if f in by_flag:
            out.append(f"{who} writes flag {f}, the state of [[mechanism]] {by_flag[f][0]!r}: the room changes only on "
                       f"the next entry (nothing plays the change now) -- pull it with a [[choice]] option's "
                       f"`mechanism = {by_flag[f][0]!r}` instead (advisory)")
    return out


def _lint_tri_attributes(project: FieldProject, wmesh, warnings: list) -> None:
    """Warnings for content the walkmesh's triangle attributes defeat (silent until something reads them):

    * the player's spawn / an arrival on a triangle closed to him -- he can step off it but never back on;
    * a gateway zone with no point on a triangle open to him -- the exit cannot be reached by walking;
    * an NPC standing on a triangle closed to NPCs;
    * alternate-footstep triangles on a field whose player plays the SAME sound on them as on the floor -- judged on
      what the build ships: the template's pair (``eventscan.TEMPLATE_FOOTSTEPS``, 912 / 912) unless ``[player]
      footstep`` / ``footstep_alt`` say otherwise (an import writes the donor Zidane's own pair there). Not said for
      a verbatim fork (the donor's own player) or a field grafting ``[[player_func]]`` rows (their donor footstep
      rows are spliced in and decide).

    The door-strip checks assume the mask the template grants control with (255)."""
    attrs = {tri_attr(t.tri_flags) for t in wmesh.tris}
    if not _tri_attr_meaningful(attrs):
        return
    player = _pathfind.PlayerWalkmesh(wmesh)
    npcs = _pathfind.npc_view(wmesh)

    def on_raw(x, z):
        return wmesh.point_on_walkmesh(int(round(x)), int(round(z))) is not None

    def closed_to(view, x, z):
        return on_raw(x, z) and view.point_on_walkmesh(int(round(x)), int(round(z))) is None

    pl = project.raw.get("player") or {}
    sp = pl.get("spawn")
    if sp and closed_to(player, sp[0], sp[1]):
        warnings.append(f"player spawn ({int(sp[0])}, {int(sp[1])}) is on a triangle closed to the player (a door "
                        f"strip: [[surface]] blocks, or a carried donor strip) -- he can walk off it but never back on")
    for a in pl.get("arrival") or []:
        p = a.get("pos") if isinstance(a, dict) else None
        if isinstance(p, (list, tuple)) and len(p) >= 2 and closed_to(player, p[0], p[1]):
            warnings.append(f"[[player.arrival]] entrance {a.get('entrance')}: pos ({int(p[0])}, {int(p[1])}) is on "
                            f"a triangle closed to the player -- he can walk off it but never back on")
    wv = wmesh.world_verts()

    def meets(zone, ti) -> bool:
        """Does gateway polygon ``zone`` overlap triangle ``ti`` in XZ (exact: :func:`_zone_meets_tri`)?"""
        return _zone_meets_tri(zone, *((wv[v][0], wv[v][2]) for v in wmesh.tris[ti].vtx))

    for gw in project.raw.get("gateway", []) or []:
        zone = [tuple(pt[:2]) for pt in (gw.get("zone") or []) if isinstance(pt, (list, tuple)) and len(pt) >= 2]
        if len(zone) < 3:
            continue
        touched = [ti for ti in range(len(wmesh.tris)) if meets(zone, ti)]
        if touched and all(ti in player.closed for ti in touched):
            warnings.append(f"gateway {gw.get('name', gw.get('to', '?'))!r}: its zone lies only on triangles closed to "
                            f"the player -- he cannot walk into it. Move the zone off the door strip, or open the "
                            f"strip ([[surface]] blocks = \"none\").")
    for i, n in enumerate(project.raw.get("npc", []) or []):
        p = n.get("pos")
        if p and len(p) >= 2 and closed_to(npcs, p[0], p[1]):
            warnings.append(f"NPC {n.get('name', f'#{i}')!r} at ({int(p[0])}, {int(p[1])}) stands on a triangle "
                            f"closed to NPCs -- it can walk off it but never back on")
    if any(a & TRI_ATTR_STEP2 for a in attrs):
        alt = alt_footstep_inaudible(project.raw)
        if alt is not None:
            n = sum(1 for t in wmesh.tris if tri_attr(t.tri_flags) & TRI_ATTR_STEP2)
            warnings.append(f"walkmesh: {n} alternate-footstep triangle(s), but the player plays sound {alt} on them "
                            f"AND on the floor -- the surface is inaudible. Set [player] footstep_alt (stock pairs "
                            f"912 with 907, 914 or 923; a fork imported now gets its donor's own pair written there).")


def _tri_attr_meaningful(attrs) -> bool:
    """Does a set of attribute bytes include anything the engine reads (STEP2 / CPC / NPC)?"""
    return any(a & (TRI_ATTR_STEP2 | TRI_ATTR_CPC | TRI_ATTR_NPC) for a in attrs)


_CARRY_LEVEL_DY = 120.0       # the carry's "same level" height tolerance: above a slope's centroid noise, below any
                              # stacked floor (a walker stands between two levels)
_FORK_WALK_LINES = 12          # the lint's output cap (plus one "... and N more" line)


def _lint_fork_walkmesh_ids(project: FieldProject, wmesh, warnings: list) -> None:
    """THE FORK WALKMESH-LITERAL LINT -- WARN (never rewrite: the verbatim law remaps only ``Field()``) when donor
    code keys on walkmesh TRIANGLE ids / FLOOR indices as literals and this fork ships a rebuilt walkmesh that moved
    them. 210 of the 818 stock scripts do (census): ``B_BGIFLOOR``/``B_BGIID`` compares and switches (47 / 1 --
    field 116's plank loop keys on ``B_PTR(21) B_BGIID``), ``EnablePathTriangle`` 0x9A (91) and ``EnablePath`` 0xCB
    (109, a floor index) immediates; and the
    custom engine's own C# hotfixes toggle hard-coded tris on a fork through ``EffectiveFieldId``. Ids are GLOBAL
    .bgi file order and a floor is its floorList position (walkmesh-sensor rung 0), so an add/delete/reorder of
    faces, or a floor reassigned, silently re-points every one of them.

    Early-outs, in order: BG-borrow (the engine runs the real mesh); no donor at all -- neither a recorded donor id
    (``donor_field_id``) nor a donor reference mesh (an ``--editable`` toml written before import recorded
    ``source_field`` has no id, but its sibling ``walkmesh.bgi`` and carried sidecars make it a fork all the same); no donor reference mesh
    (``[walkmesh] reference`` / the sibling ``walkmesh.bgi`` every import writes -- then a NOTE if donor code reads
    ids at all); the shipped mesh IS the donor mesh (byte-equal through the codec).

    SCAN SET: donor-derived code only (``_donor_code_sites`` over ``DONOR_CODE_LANES``) + ``[field]
    walkmesh_tri_toggles`` + the donor's engine hotfix ``fork_tris`` (only with a recorded donor id: the engine
    fires it through ForkDonorPatch, which deploy emits from that id) -- never kit emission, so the kit's own floor
    mirrors cannot false-positive.

    STABILITY (a donor tri keeps its identity; a pure vertex-move reshape passes, an add/delete/reorder fails):
    tri ``t`` is stable iff it is not a donor tri, or it still exists, sits on the same floor (membership), and
    EITHER is the same FACE (the same vertex-index set: the editable OBJ re-export writes the donor's vertex list and
    faces in order and ``bgi.build`` keeps them, so however far a vertex moved an unedited face keeps its id, while
    an add/delete/reorder shifts which face lands on it) OR is the built triangle a point at donor tri ``t``'s 3D
    centroid stands on (XZ containment + the nearest level, which tells XZ-stacked floors apart -- the test for a
    mesh another tool re-indexed). Floor ``k`` is stable iff it is not a donor floor, or it still exists and every
    donor floor-``k`` tri still on the mesh -- by the same face, else by its centroid -- is on built floor ``k``
    (and at least one is).
    One warning per (lane label, kind, subject) whose literals include an unstable id; an advisory per label whose
    reads are stored/derived (untraceable) when anything moved at all; capped at 12 lines + "... and N more"."""
    if project.field.get("borrow_bg"):
        return
    donor = donor_field_id(project.raw)
    fork = f"fork of {donor}" if donor is not None else "fork"
    try:
        ref = _borrow_walkmesh(project)
    except Exception as e:                            # noqa: BLE001 -- a malformed reference mesh is a finding, not a crash
        if donor is not None:
            warnings.append(f"{fork}: the donor walkmesh.bgi could not be read ({type(e).__name__}: {e}) -- "
                            f"cannot verify your walkmesh keeps the donor's triangle/floor ids")
        return
    if donor is None and ref is None:
        return                                        # nothing says this is a fork (a novel field)
    if ref is not None and wmesh.to_bytes() == ref.to_bytes():
        return                                        # the shipped mesh IS the donor mesh -- every id holds

    # (label, kind, subject, role, literals) for every donor-derived walkmesh-id use
    uses: list = []
    try:
        sites = _donor_code_sites(project)
    except (ValueError, IndexError, struct.error) as ex:     # a malformed sidecar: its own validator names it
        warnings.append(f"{fork}: the carried donor code could not be decoded for walkmesh-id reads "
                        f"({type(ex).__name__}: {ex}) -- not checked")
        sites = []
    for label, blob, s, e in sites:
        try:
            reads = _disasm.walkmesh_reads(blob, s, e)
        except (IndexError, ValueError, struct.error) as ex:
            warnings.append(f"{fork}: {label} could not be decoded for walkmesh-id reads ({ex}) -- "
                            f"not checked")
            continue
        uses += [(label, r.kind, r.subject, r.role, r.literals) for r in reads]
    tog = [t for t in (project.field.get("walkmesh_tri_toggles") or [])
           if isinstance(t, (list, tuple)) and t and isinstance(t[0], int) and not isinstance(t[0], bool)]
    if tog:
        uses.append(("[field] walkmesh_tri_toggles", "enable", "", "immediate",
                     tuple(int(t[0]) for t in tog if int(t[0]) >= 0)))
    hf = _walkmesh_hotfixes.info(donor) if donor is not None else None
    if hf is not None and hf.fork_tris:
        carried_toggles = {x for (_l, k, _s, _r, lits) in uses if k == "enable" for x in lits}
        if hf.kind == "collision":            # FieldMapActorController reads the tri the actor stands on
            uses.append(("engine hotfix (Memoria C# collision rule, fires on forks)", "tri", hf.source, "immediate",
                         tuple(hf.fork_tris)))
        elif hf.kind == "opcode_augment":     # acts only when the fork's OWN script toggles the trigger tri,
            added = tuple(t for t in hf.fork_tris if t not in hf.trigger_tris)   # and adds only these (the
            if added and carried_toggles & set(hf.trigger_tris):                  # trigger is in the .eb scan)
                uses.append((f"engine hotfix (Memoria C#, fires beside the carried EnablePathTriangle"
                             f"{list(hf.trigger_tris)})", "enable", hf.source, "immediate", added))
        else:
            when = "fires on forks" if hf.kind == "load_time" else "fires on a fork when its trigger runs"
            uses.append((f"engine hotfix (Memoria C#, {when})", "enable", hf.source, "immediate",
                         tuple(hf.fork_tris)))
    if not uses:
        return
    if ref is None:
        warnings.append(f"{fork}: the donor code reads walkmesh ids but no donor walkmesh.bgi sits next to "
                        f"the toml -- cannot verify your walkmesh keeps them (re-import, or point [walkmesh] "
                        f"reference at the donor's .bgi)")
        return

    D, B = _WalkIndex(ref), _WalkIndex(wmesh)
    tri_memo: dict = {}
    floor_memo: dict = {}

    def tri_check(t):
        """None if donor tri ``t`` kept its identity, else the phrase saying where it went."""
        if t not in tri_memo:
            c = D.centroid(t)
            if c is None:
                why = None                            # not a donor tri -- not this lint's concern
            elif t >= B.ntris:
                why = f"tri {t} no longer exists"
            elif B.floor_of.get(t) == D.floor_of.get(t) and (B.vset[t] == D.vset[t] or t in B.level(*c)):
                why = None
            else:
                bc = B.centroid(t)
                where = f"({round(bc[0])},{round(bc[2])})" if bc else "(?)"
                why = f"tri {t} is now the triangle at {where} floor {B.floor_of.get(t)}"
            tri_memo[t] = why
        return tri_memo[t]

    def floor_check(k):
        """None if donor floor ``k`` still covers its donor area, else the phrase saying what changed."""
        if k not in floor_memo:
            if not 0 <= k < D.nfloors:
                why = None                            # not a donor floor
            elif k >= B.nfloors:
                why = f"floor {k} no longer exists"
            else:
                on_k = moved = 0
                others: set = set()
                for t in ref.floors[k].tri_ndx_list:
                    t = int(t)
                    if t < B.ntris and B.vset[t] == D.vset[t]:
                        fls = {B.floor_of.get(t)}     # the same FACE, however far its vertices moved
                    else:
                        c = D.centroid(t)
                        lv = B.level(*c) if c else []
                        if not lv:
                            continue                  # off the rebuilt mesh: ignored
                        fls = {B.floor_of.get(u) for u in lv}
                    if k in fls:
                        on_k += 1
                    else:
                        moved += 1
                        others |= fls
                if moved == 0 and on_k > 0:
                    why = None
                elif on_k == moved == 0:
                    why = f"floor {k} no longer covers any of its donor area"
                else:
                    why = (f"floor {k} is now elsewhere ({moved} of {moved + on_k} of its donor triangles stand on "
                           f"floor {sorted(f for f in others if f is not None)})")
            floor_memo[k] = why
        return floor_memo[k]

    _TRI_KINDS = ("tri", "enable")
    groups: dict = {}                                 # (label, kind, subject) -> [literal set, role set]
    for label, kind, subject, role, lits in uses:
        g = groups.setdefault((label, kind, subject), [set(), set()])
        g[0].update(lits)
        g[1].add(role)
    lines, advise = [], []
    any_moved: dict = {}

    def _moved_any(kind):                             # did the rebuild move ANY donor tri / floor at all?
        tk = kind in _TRI_KINDS
        if tk not in any_moved:
            any_moved[tk] = (any(tri_check(t) for t in range(D.ntris)) if tk
                             else any(floor_check(k) for k in range(D.nfloors)))
        return any_moved[tk]

    for (label, kind, subject), (lits, roles) in groups.items():
        noun = "triangle" if kind in _TRI_KINDS else "floor"
        check = tri_check if kind in _TRI_KINDS else floor_check
        bad = [w for w in (check(x) for x in sorted(lits)) if w]
        if bad:
            verb = "toggles" if kind in ("enable", "floor_enable") else "reads"
            shown = sorted(lits)
            keys = (f"{shown[:16]}"[:-1] + ", ...]") if len(shown) > 16 else f"{shown}"
            moved = "; ".join(bad[:6]) + (f"; +{len(bad) - 6} more" if len(bad) > 6 else "")
            lines.append(
                f"{fork}: {label} {verb} the walkmesh {noun}{f' ({subject})' if subject else ''} and keys "
                f"on {keys}; your rebuilt walkmesh moved them ({moved}) -- the donor logic keyed on them now fires "
                f"elsewhere (or never). Keep the donor mesh ([walkmesh] bgi = \"walkmesh.bgi\"), or reshape without "
                f"adding, deleting or reordering faces (the editable OBJ round trip preserves every id).")
        if roles & {"store", "other"} and _moved_any(kind):
            advise.append(f"{fork}: {label} stores/derives the walkmesh {noun} -- its uses cannot be "
                          f"traced; check them by hand")
    out = lines + list(dict.fromkeys(advise))
    if len(out) > _FORK_WALK_LINES:
        out = out[:_FORK_WALK_LINES] + [f"{fork}: ... and {len(out) - _FORK_WALK_LINES} more walkmesh-id "
                                        f"warning(s)"]
    warnings.extend(out)


def _walkmesh_stats(wmesh, names=None) -> dict:
    """Geometry summary of a BgiWalkmesh for the `walkmesh verify` report. ``names`` (the built-order
    floor names of a ``[walkmesh] obj``, :func:`bgi.obj_floor_names`) labels the floor table.

    ``floor_table`` rows are ``(floor, name_or_None, first_tri, last_tri, count)``: the LOWEST and HIGHEST
    triangle id the floor lists (``None`` for an empty floor) -- so ``last - first + 1 != count`` exposes a
    gap even in a shuffled list. On a floor-major mesh each floor is exactly
    tris first..last, so the table IS the triangle-id map ``B_BGIID`` reports. ``floor_major`` is THE
    FLOOR-MAJOR LAW (:func:`bgi.floor_order_problems`)."""
    floors = sorted(wmesh.all_floors())
    reach = sorted(wmesh.reachable_floors())
    wv = wmesh.world_verts()
    xs, zs = [v[0] for v in wv], [v[2] for v in wv]
    names = list(names or ())
    table = []
    for fi, fl in enumerate(wmesh.floors):
        lst = fl.tri_ndx_list
        table.append((fi, names[fi] if fi < len(names) else None,
                      min(lst) if lst else None, max(lst) if lst else None, len(lst)))
    return {"floors": floors, "reachable": reach, "stranded": sorted(set(floors) - set(reach)),
            "degenerate": wmesh.degenerate_tris(), "seams": len(wmesh.extract_seams()),
            "tris": len(wmesh.tris), "verts": len(wmesh.verts),
            "bounds": {"x": [min(xs), max(xs)], "z": [min(zs), max(zs)]} if wv else None,
            "floor_table": table, "floor_major": not bgi.floor_order_problems(wmesh),
            "attributes": _tri_attr_counts(wmesh)}


def _tri_attr_counts(wmesh) -> dict:
    """How many triangles carry each attribute the engine reads -- the `walkmesh verify` receipt for a fork's carry
    and a field's [[surface]] rows."""
    a = [tri_attr(t.tri_flags) for t in wmesh.tris]
    return {"alt_footstep": sum(1 for x in a if x & TRI_ATTR_STEP2),
            "closed_to_player": sum(1 for x in a if x & TRI_ATTR_CPC),
            "closed_to_npcs": sum(1 for x in a if x & TRI_ATTR_NPC)}


def verify_walkmesh(project: FieldProject) -> dict:
    """Run the walkmesh + content-placement checks for a project WITHOUT building the mod (the
    `walkmesh verify` CLI). Resolves the walkmesh exactly as build does -- a custom scene's
    obj/quad/bgi, or a BG-borrow fork's reference/sibling walkmesh -- then returns
    {**stats, source, warnings}. Same checks build_field runs, so a clean verify == a clean build."""
    warnings: list = []
    refused: list = []           # what the BUILD refuses (lint_all makes these errors, never mere advisories)
    names = None
    if project.field.get("borrow_bg"):
        wmesh = _borrow_walkmesh(project)
        source = f"BG-borrow ({project.field['borrow_bg']})"
        if wmesh is None:
            warnings.append("no walkmesh to verify -- a BG-borrow fork without a [walkmesh] reference or a sibling "
                            "walkmesh.bgi (hand-written borrow toml). The engine uses the real field's walkmesh.")
            _lint_mechanisms(project, None, warnings, refused)      # its overlay range checks need no walkmesh
            return {"source": source, "warnings": warnings, "refused": refused}
        _validate_content_placement(project, wmesh, warnings)     # content only (borrowed mesh is authoritative)
        _lint_tri_attributes(project, wmesh, warnings)            # its real door strips / footstep floor
        _lint_mechanisms(project, wmesh, warnings, refused)
    else:
        camera = resolve_camera(project)
        wm_cfg = project.raw.get("walkmesh", {}) or {}
        try:
            wmesh = bgi.BgiWalkmesh.from_bytes(resolve_walkmesh(project, camera, warnings))
        except BuildError as e:              # a shipped [walkmesh] bgi the build refuses: verify still reports
            if not wm_cfg.get("bgi"):        # its table (floor-major: NO) -- the refusal is the first warning
                raise
            wmesh = bgi.BgiWalkmesh.from_bytes(project.path(wm_cfg["bgi"]).read_bytes())
            warnings.append(str(e))
            refused.append(str(e))
        source = "custom scene"
        wm_cfg = project.raw.get("walkmesh", {}) or {}
        if wm_cfg.get("obj") and not wm_cfg.get("bgi"):          # names exist only for a built obj
            names = bgi.obj_floor_names(str(project.path(wm_cfg["obj"])))
        _validate_content_placement(project, wmesh, warnings)
        _validate_layer_art(project, camera.range, warnings)
        _validate_walkmesh_geometry(project, wmesh, warnings)
        _lint_fork_walkmesh_ids(project, wmesh, warnings)      # donor walkmesh-id literals vs a rebuilt mesh
        _lint_tri_attributes(project, wmesh, warnings)         # door strips vs content; inaudible alt footsteps
        _lint_mechanisms(project, wmesh, warnings, refused)
    return {"source": source, **_walkmesh_stats(wmesh, names), "warnings": warnings, "refused": refused}


def _reopened_floors_note(obj_ref: str, obj_path, mesh) -> str:
    """The warning for an OBJ whose floors `bgi.build` had to regroup (``mesh.regrouped``): names each
    REOPENED floor -- a built floor whose source faces are not one contiguous run -- and how many
    triangle ids moved."""
    names = bgi.obj_floor_names(str(obj_path))
    sf = mesh.source_face
    reopened = []
    for fi, fl in enumerate(mesh.floors):
        src = [sf[t] for t in fl.tri_ndx_list]
        if src and src[-1] - src[0] + 1 != len(src):          # stable sort: ascending, so a gap = reopened
            nm = names[fi] if fi < len(names) else None
            reopened.append(f"{nm!r} (floor {fi})" if nm else f"floor {fi}")
    moved = sum(1 for t, s in enumerate(sf) if t != s)
    return (f"walkmesh: {obj_ref} reopens floor(s) {', '.join(reopened)} (their faces are not contiguous) "
            f"-- the build regrouped the triangles floor by floor (the engine requires it); triangle ids "
            f"now follow floor order, not face order ({moved} of {len(sf)} moved). walkmesh verify prints "
            f"the new ranges; re-check any hand-written triangle ids ([field] walkmesh_tri_toggles, "
            f"expr: rows).")


def _obj_donor_floors(obj_path) -> tuple:
    """``(donors, named)`` per BUILT floor of a walkmesh .obj: the donor floor it came from
    (:func:`bgi.obj_built_floor_donors`) and whether an explicit ``o floor_<N>`` name says so -- the carry trusts a
    name, not the one-unnamed-floor-reads-as-0 convention."""
    names = bgi.obj_floor_names(str(obj_path))
    return (bgi.obj_built_floor_donors(str(obj_path)),
            [bool(n) and bgi._DONOR_FLOOR_NAME.match(n) is not None for n in names])


def _carry_donor_tri_attributes(project: FieldProject, mesh, obj_path, warnings) -> dict | None:
    """Run :func:`_carry_tri_attributes` on a ``[walkmesh] obj`` rebuild when the project has a donor reference
    mesh (``[walkmesh] reference`` / the sibling ``walkmesh.bgi`` every import writes). A novel field has none and
    keeps the uniform default. Warns when donor attributes the engine reads (alternate footsteps, door strips)
    could not be placed on some triangles. Returns the carry counts, or None when nothing was carried."""
    try:
        donor = _borrow_walkmesh(project)
    except Exception as e:                            # noqa: BLE001 -- a malformed reference is a finding, not a crash
        if warnings is not None:
            warnings.append(f"walkmesh: the donor reference mesh could not be read ({type(e).__name__}: {e}), so "
                            f"its footstep surfaces and door strips were not carried onto the rebuilt walkmesh")
        return None
    if donor is None or not donor.tris:
        return None
    st = _carry_tri_attributes(mesh, donor, *_obj_donor_floors(obj_path))
    if st["unresolved"] and warnings is not None and _tri_attr_meaningful(st["donor_attrs"]):
        warnings.append(
            f"walkmesh: {st['unresolved']} of {st['tris']} rebuilt triangle(s) match no donor triangle, so they have "
            f"no footstep surface or door strip (the donor has some). Keep the `o floor_<N>` names, or mark them "
            f"with `usemtl ff9_tri_<hex>` (docs/WALKMESH_EDITING.md).")
    return st


def resolve_walkmesh(project: FieldProject, camera: cam.Cam, warnings=None) -> bytes:
    wm = project.raw.get("walkmesh", {})
    if wm.get("bgi"):
        # ship a pre-built .bgi verbatim (e.g. an imported real field's walkmesh). This PRESERVES its
        # exact floors + neighbor/edge connectivity -- a multi-floor obj->build would rebuild links by
        # shared vertex index and disconnect floors that use disjoint vertex sets (stairs/tunnels).
        # THE FLOOR-MAJOR LAW is checked, never repaired: the bytes ship unchanged or not at all.
        if project.raw.get("surface"):
            raise BuildError(_SURFACE_ON_BGI)
        data = project.path(wm["bgi"]).read_bytes()
        probs = bgi.floor_order_problems(bgi.BgiWalkmesh.from_bytes(data))
        if probs:
            raise BuildError(
                f"[walkmesh] bgi {wm['bgi']}: not floor-major ({probs[0]}) -- the "
                f"engine indexes its triangle list by triangle id (WalkMesh.cs:573/618; the edge hysteresis "
                f"compares list positions against ids), so neighbour walking would silently use the wrong "
                f"triangles. Every stock .bgi is floor-major (674/674); re-author it as a [walkmesh] obj (the "
                f"editable import writes one for a real field), which the build regroups floor by floor.")
        return data
    # All authored walkmeshes are in TRUE WORLD coords (org=0): the player renders at its world
    # position (= to_canvas), so the walkmesh IS the painted floor -- no character offset (MEASURED
    # in-game Session 18; the old org=(0,0,300) + character_offset=298 double-count is gone). The
    # `frame` and `character_offset` keys are accepted-but-ignored for back-compat.
    if wm.get("obj"):
        obj_path = project.path(wm["obj"])
        verts, faces, floor_ids = bgi.load_obj_floors(str(obj_path))
        mesh = bgi.build(verts, faces, floor_ids=floor_ids)    # regroups floor by floor (floor-major)
        if mesh.regrouped and warnings is not None:
            warnings.append(_reopened_floors_note(wm["obj"], obj_path, mesh))
        if wm.get("links"):
            # reconcile the imported field's cross-floor connectivity onto the edited geometry, its seams
            # re-keyed through any floor renumbering the reshape caused. rebuild_neighbors links ANY edge whose
            # two triangles share both vertex INDICES, on any floor -- but stock floors use DISJOINT per-floor
            # vertex sets, so their seams have no shared indices and only this sidecar re-links them.
            # v2 -- see docs/WALKMESH_EDITING.md.
            _apply_links(mesh, project.path(wm["links"]), warnings, _donor_floor_map(obj_path))
        _carry_donor_tri_attributes(project, mesh, obj_path, warnings)
        bgi.apply_face_flags(mesh, bgi.load_obj_face_flags(str(obj_path)))   # an author's tag beats the carry
        _apply_surfaces(project, mesh, bgi.obj_floor_names(str(obj_path)), warnings)   # ...and a [[surface]] row both
        return mesh.to_bytes()
    if wm.get("quad"):
        corners = [(c[0], 0, c[1]) if len(c) == 2 else tuple(c) for c in wm["quad"]]
        mesh = bgi.build(corners, [(0, 1, 2), (0, 2, 3)])
        _apply_surfaces(project, mesh, None, warnings)
        return mesh.to_bytes()
    # auto: frame the floor from the camera; the frame corners ARE world coords (via to_canvas).
    _cfgs = camera_cfgs(project)
    fr = (_cfgs[0].get("frame", {}) if _cfgs else {})
    try:
        frame = guide.frame_floor(camera, back_canvas_y=float(fr.get("back", 205)),
                                  front_canvas_y=float(fr.get("front", 432)))
    except ValueError as e:
        raise BuildError(f"[camera.frame] {e}") from e
    corners = [(x, 0, z) for (x, z) in guide.walkmesh_corners(frame)]
    mesh = bgi.build(corners, [(0, 1, 2), (0, 2, 3)])
    _apply_surfaces(project, mesh, None, warnings)
    return mesh.to_bytes()


def build_overlays(project: FieldProject, range_wh=(384, 448)) -> list:
    return _overlays_of(project.raw.get("layers", []), range_wh)


def _overlays_of(rows, range_wh) -> list:
    overlays = []
    for layer in rows:
        pos = layer.get("position", [0, 0])
        overlays.append(bgx.Overlay(
            image=Path(layer["image"]).name,
            position=(int(pos[0]), int(pos[1]), int(layer["z"])),
            # a full-cover layer defaults to the painted canvas size (the camera Range), so a
            # larger-than-screen scrolling painting isn't clipped to a single 384x448 screen.
            size=tuple(layer.get("size", (int(range_wh[0]), int(range_wh[1])))),
            shader=layer.get("shader", bgx.DEFAULT_SHADER),
            # which camera shows this layer (multi-camera fields paint a backdrop per camera).
            camera_id=int(layer.get("camera", 0)),
        ))
    return overlays


def _tile_animation_rows(project) -> list:
    """Every ``[[tile_animation]]`` picture as a ``[[layers]]`` row, in overlay order."""
    return [row for t in _tile_animation.resolve(project.raw) for row in t.rows()]


def tile_animation_layout(project: FieldProject) -> list:
    """Every ``[[tile_animation]]`` as ``(spec, anim_id, overlay_base)`` -- the ONE index authority the scene emitter
    (which writes the OVERLAY / ANIMATION blocks) and the script emitter (which starts those ids) share. The pictures
    follow the ``[[layers]]`` and the animations are the scene's first; ``[[gauge]]`` comes after both."""
    out, base = [], len(project.raw.get("layers", []) or [])
    for i, t in enumerate(_tile_animation.resolve(project.raw)):
        out.append((t, i, base))
        base += len(t.art)
    return out


def gauge_layout(project: FieldProject):
    """Resolve every ``[[gauge]]`` to ``(spec, anim_id, overlay_base)`` + the donor FBG name
    (None on a novel scene) -- the ONE index authority shared by the scene emitter (which
    appends the OVERLAY/ANIMATION blocks at those indices) and the script emitter (whose
    daemon drives those ids), so the two sides cannot drift.

    Novel scene: gauge overlays append after the ``[[layers]]`` and the ``[[tile_animation]]``
    pictures, and their anims after the tile animations' (ids 0.. when there are none).
    BG-borrow: ``USE_BASE_SCENE`` appends after the DONOR's own overlay/anim counts, pinned by
    ``[field] borrow_scene_counts = [overlays, anims]`` (from the donor ``.bgs`` header --
    ``scene.bgs.parse_header``).
    Assumes validate() vetted the blocks; raises GaugeError on a raw build."""
    blocks = project.raw.get("gauge", []) or []
    if not blocks:
        return [], None
    specs = [_gauge.from_raw(b, i, resolve_item=_items.resolve) for i, b in enumerate(blocks)]
    borrow = project.field.get("borrow_bg")
    native = project.field.get("bgs")
    donor_fbg = None
    if native:
        # own-scene USE_BASE_SCENE hybrid: the field ships its own .bgs+atlas, so the base
        # counts come straight from that header -- offline, no pinning key, scene-private.
        from .scene import bgs as _bgs
        hdr = _bgs.parse_header(project.path(native).read_bytes())
        ov_base, anim_base = int(hdr.overlayCount), int(hdr.animCount)
    elif borrow:
        donor_fbg = f"FBG_N{int(project.field.get('area', 0)):02d}_{borrow}"
        counts = project.field.get("borrow_scene_counts") or [0, 0]
        ov_base, anim_base = int(counts[0]), int(counts[1])
    else:
        ov_base = len(project.raw.get("layers", []) or []) + len(_tile_animation_rows(project))
        anim_base = len(project.raw.get("tile_animation") or [])
    out = []
    for i, gs in enumerate(specs):
        out.append((gs, anim_base + i, ov_base))
        ov_base += gs.segments + 1
    return out, donor_fbg


# --------------------------------------------------------------------------- script assembly

def resolve_control_value(project: FieldProject, camera: cam.Cam) -> int:
    """The SetControlDirection (TWIST) value that makes WASD match the camera.

    Explicit ``[camera] control_direction`` wins; otherwise it is derived from the camera's yaw so a
    yawed/orbited camera still moves "up = up the screen". A front-facing camera yields -1 (the kit
    default = 0 deg), so front-facing fields are byte-identical to before."""
    cfgs = camera_cfgs(project)
    c = cfgs[0] if cfgs else {}
    if "control_direction" in c:
        return int(c["control_direction"])
    return _movement.control_value_for_angle(cam.yaw_deg(camera))


def _gate_of(d: dict):
    """(flag_index, require_set) from a content item's flag condition, or (None, True). ``requires_flag``
    = active when that GlobBool is SET; ``requires_flag_clear`` = active when it is CLEAR."""
    if "requires_flag" in d:
        return int(d["requires_flag"]), True
    if "requires_flag_clear" in d:
        return int(d["requires_flag_clear"]), False
    return None, True


def _lint_rotating_cast(npcs) -> list[str]:
    """Advisory checks on a rotating cast (NPCs sharing a spot, gated by ``scenario_min``/``scenario_max``) --
    the two ways a hand-authored roster misbehaves in-game:

    * OVERLAP -- two windows at one spot both cover a beat -> both NPCs spawn there = a STACKED PAIR (the
      exact #13 bug the analyzer catches on a fork). Half-open windows ``[a,b)`` + ``[b,c)`` do NOT overlap.
    * GAP -- consecutive windows leave a beat with NOBODY at the spot (usually a typo in the tiling bound).

    Groups by rounded (x, z). Only fires for a spot with >=2 windowed NPCs (a lone gated NPC is fine -- its
    'gap' is intentional: it's simply absent outside its beat). An unbounded lower/upper end is treated as
    -inf / +inf. Returns warning strings (advisory)."""
    by_spot: dict = {}
    for i, n in enumerate(npcs):
        if not isinstance(n, dict) or "pos" not in n:
            continue
        try:
            smin, smax = _scenario_window_of(n)
        except (ValueError, KeyError):
            continue                                   # a malformed window is a validate() error, not a lint
        if smin is None and smax is None:
            continue                                   # not a windowed NPC
        try:
            key = (round(float(n["pos"][0])), round(float(n["pos"][1])))
        except (TypeError, ValueError, IndexError):
            continue
        lo = smin if smin is not None else -1
        hi = smax if smax is not None else _startup.SCENARIO_MAX + 1
        by_spot.setdefault(key, []).append((lo, hi, n.get("name") or f"#{i}"))
    out = []
    for key, members in by_spot.items():
        if len(members) < 2:
            continue
        members.sort()
        spot = f"[{key[0]}, {key[1]}]"
        for a in range(len(members)):
            lo_a, hi_a, na = members[a]
            for b in range(a + 1, len(members)):
                lo_b, hi_b, nb = members[b]
                if lo_b < hi_a and lo_a < hi_b:        # half-open overlap
                    out.append(f"rotating cast at {spot}: NPC {na!r} and {nb!r} have OVERLAPPING beat windows "
                               f"-- both appear where the windows meet, so they STACK (two NPCs on one spot). "
                               f"Windows are half-open [min, max); make them adjacent (e.g. [_, N) then [N, _)).")
        cover = sorted((lo, hi) for lo, hi, _ in members)
        reach = cover[0][1]
        for lo, hi in cover[1:]:
            if lo > reach:
                out.append(f"rotating cast at {spot}: a GAP in beat coverage around ScenarioCounter "
                           f"{reach}..{lo} -- NO NPC is present there. If that spot should always be staffed, "
                           f"tile the windows (one member's scenario_max = the next's scenario_min).")
            reach = max(reach, hi)
    return out


def _scenario_window_of(d: dict):
    """(scenario_min, scenario_max) from an NPC's beat-window keys, or (None, None). ``scenario_min`` is
    INCLUSIVE, ``scenario_max`` EXCLUSIVE -> the NPC appears while ``min <= ScenarioCounter < max`` (a story
    beat). Either bound may be a raw int OR an area name (resolved via :func:`flags.resolve_scenario`). This is
    the rotating-cast idiom: NPCs at one spot with adjacent half-open windows swap by story progress."""
    def _res(v):
        if v is None:
            return None
        return _flags.resolve_scenario(v) if isinstance(v, str) else int(v)
    return _res(d.get("scenario_min")), _res(d.get("scenario_max"))


def _npc_coexists_at_beat(n: dict, beat) -> bool:
    """False when a scene firing at ``beat`` can NEVER meet NPC ``n`` on the field: a ``[[cutscene]]``'s
    ``requires_scenario`` gate is an exact ScenarioCounter match, and ``n``'s rotating-cast window
    (``scenario_min`` inclusive, ``scenario_max`` exclusive) excludes that beat -- the two are never live
    together, so the NPC can't block the scene's movement (the rotating-cast idiom puts the shift-mates
    at ONE spot, which would otherwise always false-positive the collision checks). ``beat`` ``None``
    (an ungated scene) or an unresolvable window keeps the NPC as an obstacle (fail-safe: warn)."""
    if beat is None:
        return True
    try:
        lo, hi = _scenario_window_of(n)
    except (ValueError, KeyError):
        return True
    if lo is not None and beat < lo:
        return False
    if hi is not None and beat >= hi:
        return False
    return True


def _scene_beat(cs: dict):
    """The exact ScenarioCounter a ``[[cutscene]]`` fires at (its ``requires_scenario``, name-resolved),
    or ``None`` for an ungated scene (may fire at any beat -> every NPC is a potential obstacle)."""
    sc = cs.get("requires_scenario")
    if sc is None:
        return None
    try:
        return _flags.resolve_scenario(sc) if isinstance(sc, str) else int(sc)
    except (ValueError, KeyError):
        return None


def _gateway_on_exit_body(gw: dict, names: dict) -> bytes:
    """The story-state advance a ``[[gateway]]`` applies when the player TAKES this exit: the raw
    ``set_var`` bytes from ``set_scenario`` (ScenarioCounter) + ``set_flags`` (gEventGlobal bits), built
    with the shared :func:`ff9mapkit.content.startup.startup_body`. ``b""`` when the gateway has neither
    (so the build is byte-identical to a gateway without on-exit writes). (NB ``ate = true`` is NOT handled
    here -- a forced-ATE warp-in routes to :func:`cutscene.inject_forced_ate` instead, because the banner +
    timed warp must run in a RunScript'd player func, not inline in the region, or the region's Wait freezes.)"""
    sc = gw.get("set_scenario")
    if isinstance(sc, str):
        sc = _flags.resolve_scenario(sc)
    presets = [(_flags.resolve(p["flag"], names), int(p.get("value", 1))) for p in gw.get("set_flags", [])]
    if sc is None and not presets:
        return b""
    return _startup.startup_body(presets, sc)


#: the keys that SHAPE a closed exit's turn-back. They do nothing without ``blocked = true`` -- the one switch,
#: so the Workspace's checkbox (which omits ``blocked`` when unticked) really opens the exit again and keeps
#: the line for later.
GATEWAY_BLOCK_KEYS = ("blocked_say", "blocked_back", "blocked_scenario_min", "blocked_scenario_max")


def _gateway_is_worldmap(gw: dict) -> bool:
    return str(gw.get("to")).strip().lower() == "worldmap"


def _gateway_to(gw: dict):
    """Where a ``[[gateway]]``, or a row of its ``later``, leads, as its file says it: a field id, or "hub"."""
    return gw.get(_hometoml.WAY) or gw.get("to")


def _gateway_blocked(gw: dict) -> bool:
    """True when this ``[[gateway]]`` turns the player back while it is closed: ``blocked = true``."""
    return gw.get("blocked") is True


def _gateway_later(gw: dict) -> list:
    """A ``[[gateway]]``'s later destinations for :func:`content.gateway.inject_gateway`: ``[(flag index, field id,
    entrance), ...]`` in the author's story order (the last row whose flag is set wins). A row without an
    ``entrance`` arrives by the door's own: a room that comes back changed is entered by the same door. A row that
    leads home counts while the story was started at the hub, and not at all where there is none."""
    own, out = int(gw.get("entrance", 0)), []
    for r in gw.get("later") or []:
        if r.get(_hometoml.NO_HUB):
            continue
        flags = [int(r["requires_flag"])] if "requires_flag" in r else []
        if _hometoml.WAY in r:
            flags.append(_home.AWAY_FLAG)
        out.append((flags[0] if len(flags) == 1 else tuple(flags), int(r["to"]), int(r.get("entrance", own))))
    return out


def _gateway_to_gate(gw: dict) -> bytes:
    """What shuts a door that leads home (:func:`content.gateway.inject_gateway`'s ``to_gate``) while the story was not
    started at the hub: ``b""`` for every other door."""
    if _hometoml.WAY not in gw:
        return b""
    return opcodes.RETURN if gw.get(_hometoml.NO_HUB) else _region.flag_gate(_region.GLOB_BOOL, _home.AWAY_FLAG)


def _gateway_dests(gw: dict) -> set:
    """Everywhere a ``[[gateway]]`` can lead: its ``to`` and its later rows'."""
    return {gw.get("to")} | {r.get("to") for _g, _i, r in _flags.gateway_later_rows({"gateway": [gw]})}


def _validate_gateway_later(gw: dict, problems: list) -> None:
    """``later`` -- where a door leads instead once a story flag is set: rows of ``requires_flag`` + ``to`` + an
    optional ``entrance``, on an ordinary field door (a world exit and a forced ATE own their transition)."""
    if "later" not in gw:
        return
    lbl = "[[gateway]]" + (f" {gw['name']!r}" if gw.get("name") else f" -> {_gateway_to(gw)}")
    rows = gw["later"]
    if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) for r in rows):
        problems.append(f"{lbl} later must be a list of rows, in story order -- "
                        f"later = [{{ requires_flag = \"<flag>\", to = <field id>, entrance = <n> }}]")
        return
    if gw.get("ate"):
        problems.append(f"{lbl} a forced-ATE exit (ate = true) leads to one scene, so it can't take later "
                        f"destinations. Drop one of the two.")
    for i, r in enumerate(rows):
        row = f"{lbl} later #{i}"
        to = r.get("to")
        if to is None:
            problems.append(f"{row} needs a `to` -- the field id the door leads to once the flag is set.")
        elif not isinstance(to, int) or isinstance(to, bool) or not (0 < to <= 32767):
            problems.append(f"{row} to = {to!r} must be a field id, 1..32767, or \"hub\" / \"end\" (only the door's own "
                            f"`to` can be \"worldmap\"): no other destination ever loads, so the door would black-screen.")
        rf = r.get("requires_flag")
        if "requires_flag_clear" in r:
            problems.append(f"{row} takes requires_flag, not requires_flag_clear: a later destination is where the "
                            f"door leads once a flag is SET. What it leads to until then is the door's own `to`.")
        elif rf is None and _hometoml.WAY in r:
            pass                                       # it waits for the story to be started at the hub
        elif rf is None:
            problems.append(f"{row} needs requires_flag -- the story flag (a name or an index) that turns the door "
                            f"to field {to}.")
        elif not isinstance(rf, int) or isinstance(rf, bool):
            problems.append(f"{row} requires_flag must be a gEventGlobal bit index or a [[flag]] name (got {rf!r})")
        ent = r.get("entrance")
        if ent is not None and not (isinstance(ent, int) and not isinstance(ent, bool) and 0 <= ent <= 0x7FFF):
            problems.append(f"{row} entrance must be 0..32767 (got {ent!r}); left out, it is the door's own.")


def _lint_gateway_later(raw: dict) -> list[str]:
    """A destination nobody can reach by its door: a later row on the flag that SHUTS the door, a ``to`` behind a
    door that opens on the very flag that turns it, a row whose flag a later row waits for too (the last wins)."""
    out = []
    for gw in _toml_rows(raw, "gateway"):
        # a row that leads home waits for the hub as well, so it takes nothing from a row that doesn't
        rows = [(r["requires_flag"], _gateway_to(r), _hometoml.WAY in r)
                for _g, _i, r in _flags.gateway_later_rows({"gateway": [gw]}) if isinstance(r.get("requires_flag"), int)]
        if not rows:
            continue
        who = f"gateway {gw['name']!r}" if gw.get("name") else f"gateway -> {_gateway_to(gw)}"
        for k, (flag, to, home) in enumerate(rows):
            if any(f == flag and (home or not h) for f, _t, h in rows[k + 1:]):
                out.append(f"{who}: two later rows wait for flag {flag}, and the last one wins -- it never leads to "
                           f"{to}. Give each row its own flag.")
        gate, when_set = _gate_of(gw)
        hit = [to for flag, to, home in rows if flag == gate and (not when_set or _hometoml.WAY in gw or not home)]
        if hit and not when_set:
            out.append(f"{who} shuts when flag {gate} is set (requires_flag_clear), and that is the flag that would "
                       f"turn it to {hit[-1]} -- nobody gets there by it. Drop requires_flag_clear: `later` already "
                       f"says where the door leads once the flag is set.")
        elif hit and hit[-1] == _gateway_to(gw):
            out.append(f"{who} opens when flag {gate} is set (requires_flag), and a later row turns it by the same flag "
                       f"to {hit[-1]}, where it leads anyway. That row does nothing: take it out.")
        elif hit:
            out.append(f"{who} opens when flag {gate} is set (requires_flag), and the same flag turns it to "
                       f"{hit[-1]} -- it never leads to {_gateway_to(gw)}. Make {hit[-1]} its `to`, or use two flags.")
    return out


def _gateway_block_window(gw: dict):
    """``(min, max)`` of a closed exit's beat window (``blocked_scenario_min`` inclusive, ``_max`` exclusive,
    int or area name), each ``None`` when absent."""
    def _res(v):
        if v is None:
            return None
        return _flags.resolve_scenario(v) if isinstance(v, str) else int(v)
    return _res(gw.get("blocked_scenario_min")), _res(gw.get("blocked_scenario_max"))


def _validate_gateway_blocked(project, gw: dict, problems: list) -> None:
    """The closed-exit keys (``blocked`` + :data:`GATEWAY_BLOCK_KEYS`): their types, the beat window's order,
    and the two lanes that cannot take them."""
    lbl = "[[gateway]]" + (f" {gw['name']!r}" if gw.get("name") else "")
    if "blocked" in gw and not isinstance(gw["blocked"], bool):
        problems.append(f"{lbl} blocked = {gw['blocked']!r} must be true or false (the line goes in "
                        f"blocked_say = \"...\").")
    if "blocked_say" in gw and (not isinstance(gw["blocked_say"], str) or not gw["blocked_say"].strip()):
        problems.append(f"{lbl} blocked_say must be a non-empty string (what the player says as he turns back).")
    bb = gw.get("blocked_back")
    if bb is not None and (not isinstance(bb, (list, tuple)) or len(bb) != 2
                           or not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in bb)):
        problems.append(f"{lbl} blocked_back must be [x, z] -- the floor point the player walks back to.")
    try:
        smin, smax = _gateway_block_window(gw)
    except (ValueError, KeyError, TypeError) as e:
        problems.append(f"{lbl} blocked_scenario_min / blocked_scenario_max: {e}")
    else:
        if smin is not None and smax is not None and smin >= smax:
            problems.append(f"{lbl} blocked_scenario_min ({smin}) must be < blocked_scenario_max ({smax}) -- the "
                            f"window is half-open [min, max), so this one never closes the exit.")
    if not _gateway_blocked(gw):
        return
    if gw.get("ate"):
        problems.append(f"{lbl} a forced-ATE exit (ate = true) can't also be blocked -- it warps the moment it "
                        f"fires. Drop one of the two.")
    if project.raw.get("verbatim_eb"):
        problems.append(f"{lbl} blocked is not supported on a VERBATIM fork yet (its text rides the donor's "
                        f".mes per language). Use it on an --editable / --native fork or a new field.")


def _gateway_block_branches(gw: dict) -> list:
    """WHEN a closed ``[[gateway]]`` turns the player back, as branches for :func:`content.gateway.blocked_prologue`
    (each a list of condition exprs that must all hold; the player is turned back when ANY branch holds):

    * the exit's own flag gate (``requires_flag`` / ``requires_flag_clear``) is shut -- so a locked door
      SAYS so instead of doing nothing;
    * the ScenarioCounter is inside ``[blocked_scenario_min, blocked_scenario_max)`` (stock Dali's shape);
    * the exit leads home and the story was not started at the hub, or there is none, and no later row turns it
      elsewhere;
    * none of them given: always -- the exit is simply closed, no story state involved.

    ``[]`` for an open exit (the build is then byte-identical to a gateway without the keys)."""
    if not _gateway_blocked(gw):
        return []
    branches = []
    if not _gateway_is_worldmap(gw):                    # a world exit takes no flag gate (validate refuses it)
        gf, gs = _gate_of(gw)
        if gf is not None:
            shut = (_region.cond_not(_region.GLOB_BOOL, gf) if gs
                    else _region.cond_truthy(_region.GLOB_BOOL, gf))
            branches.append([shut])
    smin, smax = _gateway_block_window(gw)
    if smin is not None or smax is not None:
        branches.append([c for c, _proceed in _startup.scenario_window_conds(smin, smax)])
    if _hometoml.WAY in gw:
        shut = [] if gw.get(_hometoml.NO_HUB) else [_region.cond_not(_region.GLOB_BOOL, _home.AWAY_FLAG)]
        branches.append(shut + [_region.cond_not(_region.GLOB_BOOL, int(r["requires_flag"]))
                                for r in gw.get("later") or [] if _hometoml.WAY not in r])
    if not branches:
        branches.append([])
    return branches


def _warn_once(warnings: list, msg: str) -> None:
    """Append ``msg`` unless already there -- build_script runs once per language, so a per-field finding
    raised inside it would otherwise be reported once per shipped language."""
    if msg not in warnings:
        warnings.append(msg)


def _gateway_back_point(project, gw: dict, zone, walkmesh, warnings: list, label: str):
    """Where a closed exit walks the player to: ``blocked_back``, else :func:`content.gateway.auto_back_point`
    (behind the zone, on the floor). Warns when the point would leave the player stuck -- off the floor (the
    walk never arrives and the field softlocks) or still inside the zone (the turn-back fires again at once).
    Raises when no floor point can be found automatically."""
    if gw.get("blocked_back") is not None:
        back = (int(round(float(gw["blocked_back"][0]))), int(round(float(gw["blocked_back"][1]))))
        if walkmesh is not None and walkmesh.point_on_walkmesh(*back) is None:
            _warn_once(warnings, f"{label} blocked_back {list(back)} is off the walkmesh -- the player can't "
                                 f"reach it and the field softlocks when the exit turns him back. Aim at a floor point.")
    else:
        back = _gw.auto_back_point(zone, walkmesh)
        if back is None:
            raise BuildError(f"field {project.name}: {label} is blocked but no floor point was found behind its "
                             f"zone to walk the player back to -- set blocked_back = [x, z] (a floor point "
                             f"just outside the zone).")
    from .content.doorface import region_contains
    if region_contains(back[0], back[1], zone):
        _warn_once(warnings, f"{label} the walk-back point {list(back)} is INSIDE the exit's own zone -- the "
                             f"player is turned back again the moment he arrives. Put blocked_back outside the zone.")
    return back


def _scene_end(cs: dict) -> dict:
    """Where a ``[cutscene]`` leads when it is over, for the two scene builders. ``then_entrance`` None = its warp writes
    none, and the party arrives where the last door they used points. A scene that leads home does that when the story was
    started at the hub; else it ends like one without a warp."""
    return {"then_warp": int(cs["then_warp"]) if cs.get("then_warp") else None,
            "then_entrance": None if cs.get("then_entrance") is None else int(cs["then_entrance"]),
            "then_if": _region.cond_truthy(_region.GLOB_BOOL, _home.AWAY_FLAG) if _hometoml.WAY in cs else b""}


def _cutscene_story_bits(cs: dict) -> tuple:
    """``(story_conds, gate, end_writes)`` for a ``[cutscene]``'s STORY-EVENT DIRECTOR keys (fork-fidelity
    #13 -- the beat-dispatched, story-advancing scene): ``requires_scenario`` (ScenarioCounter ``== N``,
    int or area name) / ``requires_flag`` / ``requires_flag_clear`` gate the scene to its beat;
    ``set_scenario`` / ``set_flags`` advance the story at scene end (inside the once-gate, so exactly once,
    only when the scene played). ``story_conds`` = cond expressions for the ACTOR path's nested if-blocks
    (a LOOP prepend must not RETURN); ``gate`` = the same conds as an early-return PROLOGUE for the
    narration/conductor code entry. Flag NAMES are already ints here (``flags.resolve_project_flags`` at
    load covers ``[cutscene]``); the writes reuse the shared ``startup_body`` (byte-parity with
    ``[startup]`` / the gateway on-exit advance). All-empty -> ``((), b"", b"")`` = byte-identical."""
    conds = []
    rs = cs.get("requires_scenario")
    if rs is not None:
        v = _flags.resolve_scenario(rs) if isinstance(rs, str) else int(rs)
        conds.append(_region.cond_eq(_region.GLOB_UINT16, _startup.SCENARIO_BYTE, v))
    rf = cs.get("requires_flag")
    if rf is not None:
        conds.append(_region.cond_truthy(_region.GLOB_BOOL, int(rf)))
    rfc = cs.get("requires_flag_clear")
    if rfc is not None:
        conds.append(_region.cond_not(_region.GLOB_BOOL, int(rfc)))
    gate = b"".join(_cutscene.early_return_unless(c) for c in conds)
    sc = cs.get("set_scenario")
    if isinstance(sc, str):
        sc = _flags.resolve_scenario(sc)
    presets = [(int(p["flag"]), int(p.get("value", 1))) for p in cs.get("set_flags", []) or []]
    end = _startup.startup_body(presets, sc) if (sc is not None or presets) else b""
    return tuple(conds), gate, end


# Per-member event-flag reserve inside a campaign member's K-wide block (see _FlagAlloc). With the
# default flags_per_field=64: cutscene at base+0, events base+1..+31, choices base+32..+63.
EVENTS_PER_FIELD = 31


class _FlagAlloc:
    """Auto once-flag allocator. ``base is None`` (single-field build): each category allocates from
    its own safe-band auto band (``flags.AUTO_*_BASE`` -- event/cutscene/choice/on_entry/[ate], all in
    [KIT_STANDING_FLOOR, SAFE_CUSTOM_END)), SKIPPING any index the project itself references
    (``reserved``, from :func:`flags.collect_safe_flag_indices`) so a defaulted block never aliases an
    authored story flag. The per-category index is a pure function of ``(i, reserved)`` -- order-
    independent, so :func:`lint_logic` mirrors :func:`build_script` regardless of which allocates
    first. When a campaign assigns a per-member ``flag_base``, the field's auto once-flags pack into
    that member's own block via a FIXED sub-partition instead, keeping every member's once-flags
    disjoint from its siblings' -- the fix for the per-field-counter-resets-per-build aliasing bug.
    (Pre-b18 the single-field bands were event 8000+/cutscene 8100+/choice 8200+/on_entry+ate 8300+ --
    below FIRST_SAFE_FLAG, with 8300+ inside the stock Mognet MAILBOX slot bytes: a save-corrupter.)

    A member's block has ``width`` flags (``[campaign] flags_per_field``), and a member can have further blocks of that
    width, which start at ``more``. The sub-partition runs through them one after the other, so a member that gets
    another block keeps every number it has."""

    def __init__(self, base: int | None, reserved=(), *, more=(), width=None):
        self.base = base
        self.reserved = frozenset(reserved)
        self.width = max(1, int(width or 64))
        self.starts = () if base is None else (base, *more)

    @property
    def spans(self) -> list:
        """``[(first, last)]`` of the member's blocks."""
        return [(lo, lo + self.width - 1) for lo in self.starts]

    @property
    def most_events(self) -> int:
        """How many auto-flagged ``[[event]]`` once-flags FIT in this member's blocks.

        Two ceilings, and only one of them is the constant. Events take the slots ``1 .. n`` (:meth:`event`), so the
        last of them must stay inside the blocks. ``EVENTS_PER_FIELD`` caps it further so events can never reach the
        choice sub-band behind them.

        Both overflow guards used to test the CONSTANT alone, which is the answer for 64 flags and wrong below it:
        the sibling walk-choice guard read the width correctly, so this was an inconsistency rather than a policy. At
        the live opening campaign's 16 it let auto events 16..31 write into the NEXT member's block, and at the
        ``stolen-ember`` example's 8, events 8..31 -- silently, with build, both lints and the build stamp all green,
        because the stamp records where a block IS, not what is written into it. The bits are save-persistent, so the
        sibling's cutscene simply never plays again."""
        return max(0, min(EVENTS_PER_FIELD, self.width * len(self.starts) - 1))

    @property
    def most_choices(self) -> int:
        """How many auto-flagged walk-``[[choice]]`` flags fit behind the events' slots."""
        return max(0, self.width * len(self.starts) - 1 - EVENTS_PER_FIELD)

    def _slot(self, n: int) -> int:
        """The member's flag number ``n``, counted through its blocks from 0."""
        b = min(n // self.width, len(self.starts) - 1)
        return self.starts[b] + n - b * self.width

    @classmethod
    def for_project(cls, project) -> "_FlagAlloc":
        """The allocator every build/lint site must construct, so all of them skip the SAME authored
        flags. Campaign members (``flag_base`` set) don't skip -- their window partition is validated
        campaign-side and must stay byte-stable."""
        base = getattr(project, "flag_base", None)
        reserved = ()
        if base is None:
            try:
                reserved = set(_flags.collect_safe_flag_indices(project.raw))
                # [[logic_add]] sits outside the collector's section walk (its `flag`/`guard` keys are
                # int-only, never name-resolved) -- reserve its explicit indices here so a defaulted
                # block can't alias a verbatim fork's authored once-guard or set_flag target.
                for it in project.raw.get("logic_add", []) or []:
                    if isinstance(it, dict):
                        for key in ("guard", "flag"):
                            v = it.get(key)
                            if isinstance(v, int) and not isinstance(v, bool) and _flags.is_safe_custom(v):
                                reserved.add(v)
                # [[qte]] is outside the walk too: reserve its explicit finale `flag` bit AND the
                # 16-bit span of its `result` Int16 (a BYTE offset -- a safe-band result word overlaps
                # 16 bit-flags, which a defaulted block must not land inside).
                for it in project.raw.get("qte", []) or []:
                    if isinstance(it, dict):
                        v = it.get("flag")
                        if isinstance(v, int) and not isinstance(v, bool) and _flags.is_safe_custom(v):
                            reserved.add(v)
                        r = it.get("result")
                        if isinstance(r, int) and not isinstance(r, bool):
                            reserved.update(b for b in range(r * 8, r * 8 + 16) if _flags.is_safe_custom(b))
            except Exception:                    # noqa: BLE001 -- flag collection must never break the build
                reserved = ()
        return cls(base, reserved, more=getattr(project, "more_flags", ()), width=getattr(project, "flags_per_field", None))

    def _band(self, band_base: int, i: int, what: str) -> int:
        """The (i+1)-th index in ``[band_base, band_base + AUTO_BAND_WIDTH)`` not claimed by the
        project's authored flags. Raises (rather than silently spilling into the next lane's band or
        an unsafe region) when the band is exhausted."""
        idx, remaining = band_base, i
        while idx < band_base + _flags.AUTO_BAND_WIDTH:
            if idx not in self.reserved:
                if remaining == 0:
                    return idx
                remaining -= 1
            idx += 1
        raise BuildError(
            f"too many auto-flagged {what} blocks (or too many authored flags inside this lane's auto "
            f"band [{band_base}, {band_base + _flags.AUTO_BAND_WIDTH})) -- give later blocks an "
            f"explicit `flag = N` in [{_flags.FIRST_SAFE_FLAG}, {_flags.SAFE_CUSTOM_END}).")

    def event(self, i: int) -> int:
        return self._band(_event.EVENT_FLAG_BASE, i, "[[event]]") if self.base is None else self._slot(1 + i)

    def cutscene(self, k: int = 0) -> int:
        """Auto once-flag for the k-th ``[[cutscene]]`` block. Single-field: the k-th free index of the
        cutscene auto band. Campaign member: only the FIRST block has a reserved slot (the member's
        K-wide partition allocates exactly one cutscene flag) -- later blocks need an explicit
        ``flag = N`` (same policy as ``[[on_entry]]``)."""
        if self.base is None:
            return self._band(_cutscene.DEFAULT_CUTSCENE_FLAG, k, "[[cutscene]]")
        if k == 0:
            return self._slot(0)
        raise BuildError(
            "a second (or later) [[cutscene]] block in a campaign member needs an explicit `flag = N` -- "
            "the per-member flag block reserves exactly ONE cutscene slot, so an auto once-flag would "
            "alias a sibling member. Pick an index in this member's free band or use a shared [[flag]].")

    def choice(self, i: int) -> int:
        return self._band(_choice.CHOICE_FLAG_BASE, i, "walk-[[choice]]") if self.base is None \
            else self._slot(1 + EVENTS_PER_FIELD + i)

    def on_entry(self, i: int) -> int:
        """Auto once-flag for an ``[[on_entry]]`` hook. Single-field only -- a campaign member's
        K-wide block is already fully partitioned (cutscene/events/choices), so an on_entry hook there
        needs an explicit ``flag = N`` (build_script raises a clear error rather than alias a sibling)."""
        if self.base is None:
            return self._band(_onentry.ONENTRY_FLAG_BASE, i, "[[on_entry]]")
        raise BuildError(
            "an [[on_entry]] hook in a campaign member needs an explicit `flag = N` -- the per-member "
            "flag block is fully reserved for cutscene/events/choices, so an auto once-flag would alias "
            "a sibling member. Pick an index in this member's free band or use a shared [[flag]].")

    def ate(self) -> int:
        """The ``[ate]`` availability flag. Single-field only -- like ``on_entry``, a campaign member's
        block has no slot for it (and the pre-b18 behavior of a FIXED shared index would alias every
        sibling member's [ate] onto one bit)."""
        if self.base is None:
            return self._band(_ate.ATE_FLAG_BASE, 0, "[ate]")
        raise BuildError(
            "an [ate] block in a campaign member needs an explicit `flag = N` -- the per-member flag "
            "block is fully reserved for cutscene/events/choices, so an auto availability flag would "
            "alias a sibling member. Pick an index in this member's free band or use a shared [[flag]].")


#: How a room of a campaign gets more story flags than it has, for a message.
_MORE_FLAGS = "give the room another block of them (`ff9mapkit write-numbers <campaign.toml>` does)"


def auto_flag_slots(raw: dict, alloc: "_FlagAlloc") -> dict:
    """``{flag index: the row it goes to}`` for every AUTOMATIC once-flag ``alloc`` hands this field's rows
    -- the rows that carry no explicit ``flag``. Rows are counted the way :func:`build_script` counts them (an
    event's slot is its place among the once-events, explicit ones included; a walk-choice's is its place
    among the unflagged ones; a cutscene block's is its index), so the answer is what the built script
    writes. ``tests/test_flag_ownership.py`` holds it to the built bytes, because a second count that drifts
    from the build's is worse than none.

    Three callers need exactly this and must agree: the campaign lint (does an authored flag in ANY member
    land on one?), the Workspace's next-free pick, and validate's suggestion. A campaign member's caps are
    the build's (:attr:`_FlagAlloc.most_events`, ``most_choices``): a row past them gets no slot here because the
    build refuses it (:func:`rows_without_a_flag`). Never raises -- an exhausted band is the build's to say."""
    out: dict = {}
    for row in unnumbered_rows(raw, alloc):
        if row.slot is not None:
            out.setdefault(row.slot, row.who)
    return out


class Unnumbered(NamedTuple):
    """A row that the save has to remember and that doesn't say its number (:attr:`key`)."""
    table: str              # "event", "cutscene", "choice", "on_entry", "ate", "logic_add"
    at: int                 # its place among the rows of that table
    slot: "int | None"      # the story flag that the build gives it; None = none, and the build refuses the row
    who: str                # what a message calls it

    @property
    def key(self) -> str:
        """The key of the row that says it."""
        return "guard" if self.table == "logic_add" else "flag"


def unnumbered_rows(raw: dict, alloc: "_FlagAlloc") -> list:
    """The rows of a field that say no number though the save has to remember them, counted as the build counts them. The
    one count behind :func:`auto_flag_slots` and :func:`rows_without_a_flag`."""
    from . import logic_add as _la
    out = _once_rows(raw, alloc)
    if raw.get("logic_add"):                             # a list; anything else is the build's to refuse
        out += [Unnumbered("logic_add", i, guard, f"[[logic_add]] #{i}")
                for i, guard in _la.automatic_guards(raw["logic_add"], **_guard_params(raw, alloc))]
    return out


def flags_needed(raw: dict) -> int:
    """How many story flags a campaign's room needs for its rows that say none: those it has, counted from its first."""
    rows = unnumbered_rows(raw, _FlagAlloc(0, width=1024))
    used = {r.slot for r in rows if r.slot is not None}
    for _guard in (r for r in rows if r.table == "logic_add"):      # they take what the others leave
        used.add(next(i for i in itertools.count() if i not in used))
    return max(used, default=0) + 1


def _once_rows(raw: dict, alloc: "_FlagAlloc") -> list:
    """:func:`unnumbered_rows` as :func:`build_script` counts them; the once-guards of a ``[[logic_add]]`` keep clear of
    these (:func:`_guard_params`)."""
    in_member = alloc.base is not None
    #: how many rows of a table a campaign's room has a slot for; the hooks and the [ate] have none there
    fit = {"event": alloc.most_events, "cutscene": 1, "choice": alloc.most_choices} if in_member else {}
    out: list = []

    def add(table, at, n, who):
        slot = None
        if not in_member or n < fit.get(table, 0):
            try:
                slot = int(alloc.ate() if table == "ate" else getattr(alloc, table)(n))
            except BuildError:                         # the band of a field in no campaign is full
                pass
        out.append(Unnumbered(table, at, slot, who))

    n, copied = 0, "verbatim_eb" in raw
    for j, ev in enumerate(raw.get("event", []) or []):
        if not (isinstance(ev, dict) and ev.get("once", True)) or (copied and "zone" not in ev):    # (skipped there)
            continue
        if "flag" not in ev:
            add("event", j, n, f"[[event]] {ev.get('name') or '#' + str(j)}")
        n += 1
    for j, cs in enumerate(_cutscene.blocks(raw.get("cutscene"))):
        if cs.get("once", True) and "flag" not in cs:
            add("cutscene", j, j, f"[[cutscene]] #{j}")
    n = 0
    for j, ch in enumerate(raw.get("choice", []) or []):
        if (isinstance(ch, dict) and "zone" in ch and (ch.get("trigger") or "action") == "walk"
                and "flag" not in ch):
            add("choice", j, n, f"walk-[[choice]] #{j}")
            n += 1
    for j, h in enumerate(raw.get("on_entry", []) or []):
        if isinstance(h, dict) and h.get("once", True) and "flag" not in h:
            add("on_entry", j, j, f"[[on_entry]] #{j}")
    if isinstance(raw.get("ate"), dict) and "flag" not in raw["ate"]:
        add("ate", 0, 0, "[ate]")
    return out


def rows_without_a_flag(raw: dict, alloc: "_FlagAlloc") -> list:
    """What to call the rows of a campaign's room that the build refuses, for they say no ``flag`` and there is none that
    it could give them: a room has a slot for its first scene, for as many events as fit into its story flags, and in more
    than 32 of them for some walk-on choices."""
    return [] if alloc.base is None else [r.who for r in _once_rows(raw, alloc) if r.slot is None]


def _suggest_free_flag(project) -> "int | None":
    """A free flag index to NAME in a message (never applied): clear of every number the field writes down
    and of the automatic once-flags its rows are handed. A campaign member is offered a bit from its own
    blocks, and nothing when they are full -- the build cannot see the other members from here."""
    try:
        alloc = _FlagAlloc.for_project(project)
        taken = _flags.authored_flag_indices(project.raw) | set(auto_flag_slots(project.raw, alloc))
        if alloc.base is None:
            return _flags.pick_free_flag(taken)
        return _flags.pick_free_flag(taken, window=alloc.spans, floor=_flags.KIT_STANDING_FLOOR)
    except Exception:                              # noqa: BLE001 -- a hint must never break validate
        return None


_ONCE_LANE = {"event": "AUTO_EVENT_BASE", "cutscene": "AUTO_CUTSCENE_BASE", "choice": "AUTO_CHOICE_BASE"}


def stored_once_flag(raw: dict, kind: str, *, also_taken=(), skip=None) -> "int | None":
    """A number to WRITE DOWN as the once-flag of a NEW ``[[event]]`` / ``[[cutscene]]`` / walk-``[[choice]]``
    row of a field in NO campaign -- or None (another kind, the lane is full, a broken file).

    WHY WRITE IT DOWN. A row with no ``flag`` is numbered at every build from its place in the file, so
    deleting or inserting an earlier row moves it, and a saved game then remembers the wrong row as done.
    A stored number stays put.

    WHICH NUMBER. The lowest bit of that row type's OWN automatic band that sits above every automatic flag
    the build hands out there today, and that nothing in the file writes down:
    * it is where the build would have put the row anyway (a field's first event still gets
      AUTO_EVENT_BASE), so nothing moves down into the campaign lane, where another project's member
      blocks live;
    * the single-field allocator gives the i-th automatic row the i-th index the file does NOT write down,
      so a written-down number BELOW an automatic one would push that row up by one. Above them all it
      moves nothing -- ``tests/test_flag_ownership.py`` builds both and compares.

    ``skip = (kind, index)``: a row ALREADY in ``raw`` that is the new one (a duplicated scene, a choice
    that has just become a walk trigger); its own automatic number is not another row's. A campaign
    member is not numbered here: its lane is its own flag block (:func:`campaign.pick_member_flag`)."""
    from types import SimpleNamespace
    name = _ONCE_LANE.get(kind)
    if name is None or not isinstance(raw, dict):
        return None
    base = getattr(_flags, name)
    top = base + _flags.AUTO_BAND_WIDTH
    try:
        view = raw
        if skip is not None:
            sk, sj = skip
            rows = list(_cutscene.blocks(raw.get(sk))) if sk == "cutscene" else list(raw.get(sk) or [])
            rows[sj] = {**rows[sj], "flag": -1}        # not automatic, and no real bit
            view = {**raw, sk: rows}
        alloc = _FlagAlloc.for_project(SimpleNamespace(raw=view, flag_base=None))
        handed = [s for s in auto_flag_slots(view, alloc) if base <= s < top]
        taken = _flags.authored_flag_indices(view) | {t for t in also_taken
                                                      if isinstance(t, int) and not isinstance(t, bool)}
        for i in range(max(handed, default=base - 1) + 1, top):
            if i not in taken:
                return i
    except Exception:                              # noqa: BLE001 -- a pick must never break an add
        return None
    return None


def _deathrules_prologue(raw: dict) -> bytes:
    """The ``[deathrules] on_defeat`` wipe-warp check (:func:`ff9mapkit.battle.deathrules.field_prologue`) this
    field's tag-10 must run first -- ``b""`` for no block, no ``on_defeat``, or a broken block (validate()
    reports that one). The ONE derivation behind every tag-10 the kit writes: the synthesized handler
    (:func:`_install_after_battle`) and a verbatim donor's (:func:`_apply_wipe_warp`)."""
    dr = raw.get("deathrules")
    if dr is None:
        return b""
    from .battle import deathrules as _dr
    try:
        return _dr.field_prologue(_dr.parse_table(dr, name_map=_flags.collect_flag_defs(raw)))
    except _dr.DeathRulesError:
        return b""


def _encounter_armed(raw: dict) -> bool:
    """An ``[encounter]`` that actually fires random battles: ``scene`` is the key that ARMS the block (a
    block carrying only tuning keys injects nothing -- see the inert-block lint in validate())."""
    enc = raw.get("encounter")
    return isinstance(enc, dict) and enc.get("scene") is not None


def _encounter_gate(raw: dict):
    """``(flag index, require_set)`` -- an armed ``[encounter]``'s story-flag switch, read by :func:`_gate_of`
    exactly as every other gated row's ``requires_flag`` / ``requires_flag_clear`` is: ``requires_flag_clear``
    = battles run while the flag is CLEAR, ``requires_flag`` = only once it is SET. None: no switch, or a block
    that is not armed (no ``scene`` -> nothing is injected for the switch to gate)."""
    if not _encounter_armed(raw):
        return None
    gf, gs = _gate_of(raw["encounter"])
    return None if gf is None else (gf, gs)


def _encounter_rate_gate(raw: dict) -> bytes:
    """The after-battle half of the ``[encounter]`` story-flag switch: the rate for the flag's state at the
    return (:func:`ff9mapkit.content.encounter.rate_gate`). A battle return restores the PRE-battle rate with
    the rest of the context, so a flag set before the fight is applied here. b"" without a switch."""
    gate = _encounter_gate(raw)
    if gate is None:
        return b""
    return _enc.rate_gate(gate[0], gate[1], int(raw["encounter"].get("freq", 255)))


def _starts_battles(raw: dict) -> bool:
    """True when a synthesized field can START a battle -- an armed ``[encounter]`` (random battles) or a
    ``[behavior]`` ``battle`` action -- i.e. exactly when :func:`build_script` installs the after-battle
    handler. The mod-level ``[deathrules] on_defeat`` coverage lint reads the same predicate, so "this field
    needs the wipe-warp check" and "this field got a tag-10" cannot disagree."""
    return _encounter_armed(raw) or _behaviortoml.fires_battle(raw) or _scene_fires_battle(raw)


def _scene_fires_battle(raw: dict) -> bool:
    """A ``[[cutscene]]`` with a ``battle`` step starts a fight too, and needs the after-battle handler."""
    return any(isinstance(s, dict) and "battle" in s
               for cs in _cutscene.blocks(raw.get("cutscene")) for s in (cs.get("steps") or []))


def _install_after_battle(eb: bytes, project: "FieldProject", cam_restore, scene_state: bytes = b"",
                          rearm: bytes = b"") -> bytes:
    """Install a synthesized field's after-battle handler -- the entry-0 tag-10 Main_Reinit. After ANY battle
    the engine runs tag-10 (not Main_Init), and ``EnterBattleEnd`` keeps every object suspended until tag-10
    returns at level 0. ONE installer for every battle source (an ``[encounter]``'s random battles, a
    ``[behavior]`` ``battle`` action), so what a battle return runs cannot depend on which lane started it:
      * the ``[deathrules] on_defeat`` wipe-warp prologue, first in the body (it may ``Field()`` away);
      * the field-BGM resume (``[music] song``);
      * a multi-camera field's camera restore (``cam_restore`` from the ``[[camera_zone]]`` injection): the
        zone flag survives the battle, so re-apply the camera + movement the player was on;
      * what the battle's field reload WIPES (as stock's Main_Reinit restores it): the player's footstep
        registrations (a player tag-11 copy of the Init's rows) and the walkmesh's triangle mask, so footsteps
        are heard and door strips hold after a fight (content.reinit);
      * an ``[encounter]`` story-flag switch's rate for the flag as it stands at the return, before control
        comes back (:func:`_encounter_rate_gate`);
      * ``rearm``: an ``InitCode`` for every ``[[cutscene]] after_battle = true``. A scene's director is armed in
        Main_Init, which a battle's return does not run, so a scene whose gate the fight itself opens (the
        battle's ``after`` table) would wait for the next visit. Armed again here it checks its gate as on any
        load and, open, plays as the room comes back (Highgale's Roost, 31708: the scene after the Stormroc)."""
    eb, footsteps = _reinit.add_footstep_restore(eb)
    footsteps += bytes(rearm)
    # [[tile_animation]] starts and [[mechanism]] end states, replayed as stock's Main_Reinit does -- after a Wait(2)
    # (704 / 302 both wait before their tile ops; the scene was just rebuilt)
    if scene_state:
        footsteps += opcodes.wait(2) + scene_state
    eb = _reinit.add_reinit(eb, with_fade=True, prologue=_deathrules_prologue(project.raw),
                            restore=_encounter_rate_gate(project.raw) + footsteps)
    song = (project.raw.get("music") or {}).get("song")
    if song is not None:
        eb = _music.add_music_to_reinit(eb, int(song))
    if cam_restore is not None:
        used_cams, cvs = cam_restore
        eb = _camera.add_camera_restore(eb, used_cams, cvs)
    return eb


def _apply_wipe_warp(project, eb: bytes) -> bytes:
    """Inject the ``[deathrules] on_defeat`` wipe-warp check into a VERBATIM fork's **existing** tag-10
    Main_Reinit (prepend at body offset 0 -- always safe per :func:`ff9mapkit.eb.edit.insert_in_function`,
    even over a jump table). The synthesize path gets the same check from :func:`_install_after_battle`;
    this is its verbatim twin, so a fork's donor-native random battles are covered too. A donor without an
    entry-0 tag-10 has no after-battle re-entry (no battles) -> nothing to inject; no ``on_defeat`` (or a
    broken block -- validate() reports it) -> byte-identical."""
    pro = _deathrules_prologue(project.raw)
    if not pro:
        return eb
    from .eb import EbScript
    from .eb import edit as _ebedit
    if EbScript.from_bytes(eb).entry(0).func_by_tag(10) is None:
        return eb
    return _ebedit.insert_in_function(eb, 0, 10, 0, pro)


def _apply_startup(project: FieldProject, eb: bytes) -> bytes:
    """Prepend the ``[startup]`` presets (ScenarioCounter + gEventGlobal story bits) to Main_Init so every
    gate evaluated afterwards sees the asserted beat. Shared by :func:`build_script` (synthesize path) AND
    the verbatim-`.eb` path in :func:`build_field` (which bypasses build_script, so it would otherwise drop
    ``[startup]`` entirely -- the pairing the docs promise). Also carries the ``[field] outpost = true``
    registration (the [deathrules] on_defeat "last outpost visited": an unconditional every-entry word
    write of this field's id into the kit-reserved outpost var -- last-write-wins; riding this shared
    path means VERBATIM forks register too). Nothing to write -> unchanged (byte-identical)."""
    su = project.raw.get("startup")
    outpost = bool(project.field.get("outpost"))
    if not su and not outpost:
        return eb
    su = su or {}
    names = _flags.collect_flag_defs(project.raw)
    sc = su.get("scenario")
    if isinstance(sc, str):
        sc = _flags.resolve_scenario(sc)
    presets = [(_flags.resolve(p["flag"], names), int(p.get("value", 1))) for p in su.get("flags", [])]
    # [ff9mapkit] reveal_markers = [...] -> the overworld minimap discovery bits (736+locId); a plain GLOB-bit
    # set, exactly what the game's own exit cascade emits (opE4(736+locId)=1). See world.navimap.
    from .world import navimap as _navimap
    presets += _navimap.marker_presets(su.get("reveal_markers"))
    words = [(int(w["byte"]), int(w["value"])) for w in su.get("words", [])]
    byte_writes = [(int(b["byte"]), int(b["value"])) for b in su.get("bytes", [])]
    once = su.get("once")
    if once is not None:
        once = _flags.resolve(once, names)
        if not _flags.is_safe_custom(once) or _flags.named_word_at(once) is not None:
            raise BuildError(
                f"[startup] once = {once} is a stock story bit, a reserved band or a named engine word -- "
                f"pick a sentinel bit at or above {_flags.FIRST_SAFE_FLAG} (the safe custom band); a stock "
                f"bit either never stamps (the game already set it) or is corrupted by the stamp")
    always_words = []
    if outpost:
        from .battle import deathrules as _dr
        always_words.append((_dr.OUTPOST_BYTE, int(project.field["id"])))
    return _startup.inject_startup(eb, presets, sc, words, byte_writes, once, always_words)


def _apply_journey_start(project: FieldProject, eb: bytes) -> bytes:
    """The journey's starting state at the very top of Main_Init, run ONCE per save (``flags.JOURNEY_START_FLAG``).

    Only for New Game straight into a journey's first room (``project.journey_start``). Every other way in passes the
    hub, whose menu row sets the same state before its warp -- so this compiles that row's own keys, and runs before
    anything the room does, its own ``[startup]`` included, exactly as if the menu had been there. ONCE, because the
    room is also walked back into: an unguarded start there puts the story back to its first beat at every return."""
    if not project.journey_start:
        return eb
    from .eb import edit as _ebedit
    body = _choice.option_body(project.journey_start)
    return _ebedit.insert_in_function(eb, 0, 0, 0, _startup.once_body(body, _flags.JOURNEY_START_FLAG))


def _is_home(project: FieldProject, place) -> bool:
    """Whether the room is the hub's, or another one that offers the stories: whoever gets in has left theirs."""
    return project.id == place.hub or place.at_home or _hometoml.offers_stories(project.raw)


def _apply_things(project: FieldProject, eb: bytes) -> bytes:
    """Where every story has its own levels, gear, items and gil: put the trade into a room whose menu asks for it, and give
    the player's own things back at every way out of the hub (:mod:`ff9mapkit.things`). Any other room -> unchanged."""
    place = project.home
    if place is None or not place.own_things or not _is_home(project, place):
        return eb
    return _things.seat(_things.guard_exits(eb, place.inside), [s.things for s in place.stories if s.things is not None],
                        reserve_party_band="verbatim_eb" in project.raw)


def _apply_home(project: FieldProject, eb: bytes) -> bytes:
    """A room of a story remembers that the player is in it, and the first one starts the story; every room of the hub, and
    every other one that offers the stories, puts away the one the player comes from (:mod:`ff9mapkit.home`). At the very top
    of Main_Init, like the start above. A room that has to do with none -> unchanged (byte-identical)."""
    place = project.home
    if place is None:
        return eb
    if not place.stories:
        body = b""
    elif _is_home(project, place):                       # at whatever id it is built
        body = _home.arrival_body(place.stories)
    else:
        body = _home.room_body(place, project.id, ending=_hometoml.ending_room(project.raw, place))
    body = _home.alone_body(place) + body
    if not body:
        return eb
    from .eb import edit as _ebedit
    return _ebedit.insert_in_function(eb, 0, 0, 0, body)


def _apply_shut_in(project: FieldProject, eb: bytes) -> bytes:
    """In a room that nobody can walk out of (:func:`ff9mapkit.hometoml.ending_room`): go home at once when none of its
    scenes can take the player out any more. Every other room -> unchanged (byte-identical)."""
    if not _hometoml.ending_room(project.raw, project.home):
        return eb
    auto, ways = _FlagAlloc.for_project(project), []
    for k, cs in enumerate(_cutscene.blocks(project.raw.get("cutscene"))):
        if not cs.get("then_warp"):
            continue
        conds = list(_cutscene_story_bits(cs)[0])
        # it leads out when it plays, but for an entry scene to another field: that warps at every visit
        if cs.get("once", True) and (_hometoml.WAY in cs or "trigger" in cs):
            conds.append(_region.cond_not(_region.GLOB_BOOL, int(cs["flag"]) if "flag" in cs else auto.cutscene(k)))
        ways.append(conds)
    body = _home.shut_in_body(project.home, ways)
    if not body:
        return eb
    from .eb import edit as _ebedit
    return _ebedit.insert_in_function(eb, 0, 0, 0, body)


def _savepoint_menu(project: FieldProject, sp: dict) -> tuple:
    """``(rows, setup, tag)`` of a ``[[savepoint]]``'s menu: its row keys, what runs before each opening of its window, and
    what stands in front of its text. The script and the text both ask here, so they can't count differently."""
    rows = _savepoint.menu_rows(sp, home=_hometoml.save_leads_home(sp, project.home))
    return rows, *_savepoint.menu_config(rows, {"home": _home.AWAY_FLAG})


def _menu_body(project: FieldProject, ch: dict, ct: dict, *, who: str, npc_slots=None, **acts) -> bytes:
    """What one ``[[choice]]`` runs, without a RETURN: its window, then what the picked row does. ``ct`` = where its
    texts are (:func:`collect_text`), ``acts`` = what :func:`content.choice.option_body` needs beside the row."""
    rows, replies = ch.get("options", []), ct.get("replies", {})
    window, flags, uid = _window_attrs(ch, npc_slots, label=who)
    stories = _story_windows(project, ch)
    bodies = []
    for oi, o in enumerate(rows):
        if _hometoml.STORY in o:
            story, windows = stories[o[_hometoml.STORY]]
            opens = windows, ct["stories"][o[_hometoml.STORY]]
            look = {"window": window, "flags": flags, "actor": uid, "before": acts.get("pre_warp", b"")}
            bodies.append(_home.pick_body(story, *opens, **look) if story else _home.original_body(
                *opens, **look, own_things=project.home is not None and project.home.own_things))
        else:
            bodies.append(_choice.option_body(o, replies.get(oi), **acts))
    setup, _ = _choice.pre_choose(ch)
    if stories or any("input" in o or "qte" in o for o in rows):
        # such a row opens windows of its own -> the nested-window sysvar-9 law: dispatch via the ONE-READ switch, not
        # the re-reading per-row branch
        return _choice.switch_body(ct["prompt"], bodies, setup=setup, window=window, flags=flags, actor_uid=uid,
                                   share=bool(stories))
    return _choice.region_body(ct["prompt"], bodies, setup=setup, window=window, flags=flags, actor_uid=uid)


def _story_windows(project: FieldProject, ch: dict) -> dict:
    """``{number: (Story, {name: window})}`` of the stories on a ``[[choice]]``: the windows a pick opens, each written
    like a ``[[choice]]`` (:func:`ff9mapkit.home.pick_windows`) and dressed like the menu it is opened from. 0 is the
    original game, and its Story None."""
    numbers = dict.fromkeys(o[_hometoml.STORY] for o in ch.get("options", []) if _hometoml.STORY in o)
    if not numbers:
        return {}
    look = {k: ch[k] for k in ("speaker", "tail", "style", "window_pos", "box", "instant") if k in ch}
    stories = {s.number: s for s in project.home.stories} if any(numbers) else {}
    says = _hometoml.words(project.home)
    return {n: (stories.get(n), {name: {**look, **win} for name, win in (
        _home.pick_windows(stories[n], says) if n else _home.original_windows(says)).items()}) for n in numbers}


def _apply_party(project: FieldProject, eb: bytes, warnings: list | None = None) -> bytes:
    """Prepend the ``[party]`` add/remove sequence to Main_Init (party MEMBERSHIP -- who's in the menu/battle;
    decoupled from who you control). Shared by :func:`build_script` (synthesize) AND the verbatim-`.eb` path in
    :func:`build_field` (which bypasses build_script). No ``[party]`` -> unchanged (byte-identical). On a
    verbatim fork whose Main_Init rebuilds the roster (``SetPartyReserve`` 0xB4, which runs AFTER our prepend
    and can wipe the add), warn (``warnings`` is in scope only on the verbatim path)."""
    pty = project.raw.get("party") or {}
    try:                                              # a [[playable]] recruit = true joins at this field's load
        specs = _playable.parse_all(project.raw.get("playable"))
    except _playable.PlayableError:
        specs = []                                    # a broken [[playable]] is reported by validate(); don't crash here
    reg = _playable.registry(specs)
    adds = [_party.resolve_member(m, reg) for m in pty.get("add", [])]
    removes = [_party.resolve_member(m, reg) for m in pty.get("remove", [])]
    for rid in _playable.recruit_ids(specs):          # recruit = true -> add the custom id (dedup vs explicit adds)
        if rid not in adds:
            adds.append(rid)
    if not adds and not removes:
        return eb
    if warnings is not None and (adds or removes) and _party.field_resets_party(eb):
        warnings.append("[party]: this field rebuilds the party roster (SetPartyReserve, 0xB4) at load, which "
                        "runs AFTER the [party] op(s) and can override them -- the add(s)/remove(s) may not "
                        "stick. The reset can be partial or scenario-gated, so verify in-game; or use a field "
                        "that doesn't reset the party.")
    return _party.inject_party(eb, adds, removes)


def _resolve_playable_battle(bspec, *, game=None):
    """A ``[[playable]]`` custom-battle-model spec (from :func:`playable.custom_serial_specs`) -> ``(mint_block,
    battle_params_row, anim_plan)``: the donor's battle GEO minted at a new id, a new BattleParameters serial row
    that references that minted GEO by name, and (when ``custom_anims``) the plan to give the minted model its OWN
    independent animset (else ``None``). Both the mint's ``3DModel`` directive and the BattleParameters ModelId
    cell are derived from the SAME **canonical** (uppercased + validated) GEO name, so ``GetGEOID`` resolves them
    (a lowercase ``battle_model_from`` would otherwise mismatch the directive). The donor's battle GEO + the
    serial-to-clone (for the 34 anims/avatar/bones) come from the install by default, or from explicit
    ``battle_model_from`` / ``battle_borrow_serial`` overrides (which let a scenario-formula donor be used).
    Raises :class:`BuildError` on an unresolvable donor / unknown GEO."""
    from .battle import characterdelta as _cd
    from .models import mint as _mint, extract as _extract
    model_from = bspec.get("model_from")
    borrow_serial = bspec.get("borrow_serial")
    custom_model = bspec.get("custom_model")
    custom_anims = bspec.get("custom_anims")
    donor_geo = donor_serial = None
    # need the donor's serial (to clone the row) unless overridden; need its battle GEO only when minting a model.
    if borrow_serial is None or (custom_model and model_from is None):
        try:
            donor_serial, donor_geo = _cd.resolve_donor_battle(bspec["borrow_id"], game=game)
        except _cd.CharacterDeltaError as ex:
            raise BuildError(str(ex))
    serial_to_clone = borrow_serial if borrow_serial is not None else donor_serial
    mint_block = None
    anim_plan = None
    bp_row = {"id": bspec["serial"], "borrow": serial_to_clone, "comment": bspec["name"]}
    if custom_model:                                         # mint an independent model + point the row's ModelId at it
        src_geo = model_from or donor_geo
        try:                                                # canonicalize (uppercase + validate) -> matches the mint
            canonical_geo = _extract.resolve_geo(src_geo)[0]
        except (ValueError, KeyError, FileNotFoundError, OSError, RuntimeError) as ex:
            raise BuildError(f"[[playable]] battle model source {src_geo!r} is not a known GEO model ({ex})")
        minted_name = _mint.derive_mint_name(canonical_geo, bspec["model_id"])
        mint_block = {"id": bspec["model_id"], "from": canonical_geo}
        bp_row["model"] = minted_name
        bp_row["trance_model"] = minted_name
        if custom_anims:                                    # give the minted model its OWN normal animset
            try:
                anim_plan = _cd.plan_battle_animset(serial_to_clone, minted_name, bspec["model_id"], game=game)
            except _cd.CharacterDeltaError as ex:
                raise BuildError(str(ex))
            if anim_plan["names"]:                          # re-point the row's normal anim cells to the mint names
                bp_row["anim_names_remap"] = anim_plan["names"]
    if bspec.get("avatar"):                                  # custom portrait -> the row's AvatarSprite
        bp_row["avatar"] = bspec["avatar"]
    return mint_block, bp_row, anim_plan


def resolve_playable_animset(field, *, name=None, game=None) -> dict:
    """Resolve the Blender-edit-loop parameters for a field's ``custom_battle_anims`` ``[[playable]]``:
    ``{name, source_geo, src_geo_id, dest_geo_id, clips, key_count}``. ``source_geo`` is the DONOR battle model
    to export for editing (``model-gltf <source_geo> --anims all``); ``clips`` = ``[(src_geo_id, src_key,
    dst_key)]`` routes the edited clips onto the character's OWN minted animset (:func:`ff9mapkit.models.anim.
    deploy_battle_animset_edits`). ``field`` is a field.toml path or a :class:`FieldProject`; ``name``
    disambiguates when several playables use ``custom_battle_anims``."""
    proj = field if isinstance(field, FieldProject) else FieldProject.load(field)
    try:
        specs = _playable.parse_all(proj.raw.get("playable"))
    except _playable.PlayableError as ex:
        raise BuildError(str(ex))
    cands = [s for s in _playable.custom_serial_specs(specs) if s.get("custom_anims")]
    if name:
        cands = [s for s in cands if s["name"].lower() == str(name).lower()]
    if not cands:
        raise BuildError("no [[playable]] with custom_battle_anims = true in this field"
                         + (f" named {name!r}" if name else "")
                         + " (needs custom_battle_model = true + custom_battle_anims = true)")
    if len(cands) > 1:
        raise BuildError(f"{len(cands)} playables use custom_battle_anims -- pass --name to pick one "
                         f"({', '.join(s['name'] for s in cands)})")
    _mb, _bp, plan = _resolve_playable_battle(cands[0], game=game)
    if not plan or not plan.get("clips"):
        raise BuildError(f"[[playable]] {cands[0]['name']!r}: no re-pointable battle animset "
                         f"(the donor serial has no resolvable AnimationId clips)")
    from .models import extract as _extract
    src_geo_id = next(iter({sg for sg, _sk, _dk in plan["clips"]}))
    return {"name": cands[0]["name"], "source_geo": _extract.MODELS.get(src_geo_id), "src_geo_id": src_geo_id,
            "dest_geo_id": plan["mint_id"], "clips": plan["clips"], "key_count": len(plan["clips"]),
            "serial": plan.get("serial")}


def _apply_walkmesh_hotfix(project: FieldProject, eb: bytes) -> bytes:
    """Prepend ``[field] walkmesh_tri_toggles`` to Main_Init -- reproduce a real field's LOAD-TIME engine
    walkmesh hotfix (``BGI_triSetActive`` keyed on the real ``fldMapNo``, which the engine won't apply to this
    fork's custom id; see :mod:`ff9mapkit.walkmesh_hotfixes`). Each ``[tri, state]`` becomes an
    ``EnablePathTriangle(tri, state)`` (opcode 0x9A == the engine's ``BGI_triSetActive``). Shared by the
    synthesize path (:func:`build_script`) AND the verbatim-`.eb` path. Absent -> unchanged (byte-identical);
    ``import`` auto-emits the key for the donors whose hotfix is statically reproducible."""
    toggles = project.raw.get("field", {}).get("walkmesh_tri_toggles")
    if not toggles:
        return eb
    return _walkmesh_hotfix.apply_tri_toggles(eb, [(int(t[0]), int(t[1])) for t in toggles])


def _field_load_inject(label: str, field_name: str, fn):
    """Run a field-load injection (``_apply_startup`` / ``_apply_party`` / ``_apply_walkmesh_hotfix`` /
    ``_apply_on_entry``), converting the byte inserter's opaque "0x06 jump table" ``ValueError`` into a clear
    :class:`BuildError`. Every field-load lever PREPENDS to Main_Init (``insert_in_function`` at ``rel_off == 0``)
    or appends a code entry + ``InitCode`` -- BOTH are always safe, even on the ~11% of fields whose Main_Init
    opens with a 0x06 scenario jump table (e.g. the interactive-ATE hub field 206): the engine is uniformly
    IP-relative, so moving the whole body wholesale keeps every case offset valid (see
    :func:`ff9mapkit.eb.edit.insert_in_function`). So this conversion is now a DEFENSIVE net --
    ``insert_in_function`` only refuses a MID-function insert into a jump table, which these levers never do.
    Kept so a future mid-insert lever would fail closed with a clear message instead of an opaque mid-build
    traceback. (The original prepend-REFUSAL this once guarded was lifted by the ``rel_off == 0`` fix.)"""
    try:
        return fn()
    except ValueError as e:
        if "jump table" in str(e):
            raise BuildError(
                f"field {field_name}: a field-load injection ({label}) hit a 0x06 jump-table refusal during a "
                f"MID-function insert. The field-load levers prepend (always safe, even past a Main_Init scenario "
                f"jump table), so this is unexpected -- fork this field WITHOUT {label}, or report it.") from e
        raise


def _apply_on_entry(project: FieldProject, eb: bytes, on_entry_txids: dict, auto,
                    *, drop_messages: bool = False, warnings: list | None = None,
                    npc_slots: dict | None = None) -> bytes:
    """Arm the ``[[on_entry]]`` hooks (gated, once field-LOAD beats) into ``eb`` -- each a code entry run by
    an ``InitCode`` in Main_Init (the declarative entry-beat hook, FORK_FIDELITY.md #10). Shared by
    :func:`build_script` (synthesize path) AND the verbatim-`.eb` path in :func:`build_field` (which bypasses
    build_script, so it would otherwise drop ``[[on_entry]]`` -- the same gap ``[startup]`` had). ``auto`` is
    the field's :class:`_FlagAlloc` (for an unflagged hook's auto once-flag). ``drop_messages`` (verbatim): a
    verbatim fork ships the DONOR's `.mes` (index-implicit txids), with no channel for an authored narration
    line, so a ``message`` beat is dropped (and warned) while its gated state-advance still fires. No
    ``[[on_entry]]`` -> unchanged (byte-identical)."""
    on_entry = project.raw.get("on_entry") or []
    if not on_entry:
        return eb
    oe_names = _flags.collect_flag_defs(project.raw)
    try:                                              # a [[playable]] custom character can be levelled by name
        oe_playables = _playable.registry(_playable.parse_all(project.raw.get("playable")))
    except _playable.PlayableError:
        oe_playables = None                           # a broken [[playable]] is reported by validate()
    hooks = []
    for k, h in enumerate(on_entry):
        sc = h.get("set_scenario")
        if isinstance(sc, str):
            sc = _flags.resolve_scenario(sc)
        rsc = h.get("requires_scenario")
        if isinstance(rsc, str):
            rsc = _flags.resolve_scenario(rsc)
        pairs = [(_flags.resolve(p["flag"], oe_names), int(p.get("value", 1)))
                 for p in h.get("set_flags", [])]
        rf = h.get("requires_flag")
        rf = _flags.resolve(rf, oe_names) if rf is not None else None
        once_flag = None
        if h.get("once", True):
            if "flag" in h:
                once_flag = int(h["flag"])
            else:
                # single-field: the safe-band on_entry auto band, skipping authored flags (the
                # allocator raises on band exhaustion); campaign: raises -> explicit flag
                once_flag = auto.on_entry(k)
        txid = on_entry_txids.get(k)
        if drop_messages and txid is not None:
            txid = None                                 # no authored-text channel in a verbatim fork
            if warnings is not None:
                warnings.append(f"[[on_entry]] #{k}: narration message dropped in a verbatim fork (the donor "
                                f".mes ships verbatim, with no slot for authored text); the gated state-advance "
                                f"still fires.")
        level_pairs = [(_party.resolve_member(who, oe_playables), int(level))
                       for who, level in (h.get("levels") or {}).items()]
        learn_pairs = []
        for who, abilities in (h.get("learn") or {}).items():
            char_id = _party.resolve_member(who, oe_playables)
            for ability in abilities:
                try:
                    learn_pairs.append((char_id, _abilities.resolve(_ability_preset(char_id), ability)))
                except ValueError as e:
                    raise BuildError(f"field {project.name}: [[on_entry]] #{k} learn: {who}: {e}") from None
        equip_triples = [(_party.resolve_member(who, oe_playables), _onentry.EQUIP_SLOTS[slot], _items.resolve(item))
                         for who, slots in (h.get("equip") or {}).items() for slot, item in slots.items()]
        _w, _f, _uid = _window_attrs(h, npc_slots, label=f"[[on_entry]] #{k}")
        hooks.append({"message_txid": txid, "set_flag_pairs": pairs,
                      "scenario": sc, "item_pairs": _on_entry_items(h.get("items")), "gil": h.get("gil"),
                      "level_pairs": level_pairs, "equip_triples": equip_triples, "learn_pairs": learn_pairs,
                      "take_pairs": _on_entry_items(h.get("remove_items")), "top_up": bool(h.get("top_up")),
                      "once_flag": once_flag, "requires_flag": rf,
                      "requires_set": bool(h.get("requires_set", True)), "requires_scenario": rsc,
                      "message_window": _w, "message_flags": _f, "message_actor_uid": _uid,
                      "message_dim": h.get("dim", False), "message_dim_tint": h.get("dim_tint"),
                      "message_lock": bool(h.get("lock", True)),
                      "entrance": h.get("entrance")})
    # [player] locked_entrances: the entry grant is entrance-gated away, so for EVERY locked
    # entrance some hook must hand control back (grant_control -- outside its once block). A hook
    # qualifies for entrance e when it has no requires gate (a story-gated hook can early-return
    # before any tail) and its own `entrance` gate is absent or covers e. The first qualifying hook
    # per entrance gets the tail (validate guarantees coverage). NOTE the unlock hook should
    # normally BE entrance-gated: an ungated one also fires on plain entries, where its lock
    # bracket + grant interleave with a load [cutscene]'s bracket and free the player mid-scene
    # (the WINSTYLE intro-dim leak, in-game 2026-08-03).
    _locked = (project.raw.get("player") or {}).get("locked_entrances") or []
    for e in _locked:
        for hk, h in zip(hooks, on_entry):
            he = h.get("entrance")
            covers = he is None or (int(e) in ([he] if isinstance(he, int) else list(he)))
            if h.get("requires_flag") is None and h.get("requires_scenario") is None and covers:
                hk["grant_control"] = True
                break
    return _onentry.inject_on_entries(eb, hooks)


def _apply_sps_triggers(project: FieldProject, eb: bytes, *, warnings: list | None = None) -> bytes:
    """Inject the ``RunSPSCode`` create+place trigger for each ``[[sps]]`` (Tier-2 from-scratch effect) into
    ``eb`` -- one ``InitCode`` code-entry so the effects spawn at field load (the same arming as ``[[on_entry]]``).
    Shared by the synthesize path (:func:`build_script`) and the verbatim path (:func:`compose_verbatim_eb`). The
    bin + tcb are written separately by :func:`_write_authored_sps`. No ``[[sps]]`` -> unchanged (byte-identical)."""
    blocks = project.sps_blocks()
    if not blocks:
        return eb
    from .sps import author as _author
    from .content import sps_trigger as _spstrig
    taken = {b["slot"] for b in blocks if isinstance(b.get("slot"), int)}
    nxt = _author.DEFAULT_SLOT
    specs = []
    try:
        for b in blocks:
            slot = b.get("slot")
            if not isinstance(slot, int) or isinstance(slot, bool):
                while nxt in taken and nxt >= 0:            # auto-assign a distinct slot, top-down
                    nxt -= 1
                slot, _ = nxt, taken.add(nxt)
                nxt -= 1
            specs.append(_author.trigger_spec(b, slot=slot))
    except _author.SpsAuthorError as ex:                    # validate() should have caught this already
        raise BuildError(f"[[sps]] in {project.name}: {ex}")
    return _spstrig.inject_sps_triggers(eb, specs)


def _write_authored_sps(project: FieldProject, layout: "ModLayout", fbg: str, *,
                        game=None, warnings: list | None = None) -> None:
    """Write each ``[[sps]]`` block's authored ``<id>.sps.bytes`` (codec.build/copy_from) + supply its
    ``spt.tcb`` into ``FieldMaps/<fbg>/`` -- the asset half of the Tier-2 creator (the trigger half is
    :func:`_apply_sps_triggers`). Route A only: the tcb is REUSED (the field already carries one) or BORROWED
    from a donor field. No ``[[sps]]`` -> no-op. Install-gated borrows degrade to a warning (the effect won't
    draw without its texture, but the build still produces the bin)."""
    blocks = project.sps_blocks()
    if not blocks:
        return
    from .sps import author as _author, codec as _spscodec, catalog as _spscat
    fm = layout.fieldmap_dir(fbg)
    fm.mkdir(parents=True, exist_ok=True)
    warns = warnings if warnings is not None else []
    borrowed: dict = {}                                     # donor token -> tcb bytes (read once)
    loader = _author.make_donor_loader(project.path("sps"))   # field=None -> clone a carried effect
    for b in blocks:
        sid = b["id"]
        try:
            model = _author.build_sps_from_block(b, donor_loader=loader)
        except (_author.SpsAuthorError, _spscodec.SpsCodecError) as ex:
            raise BuildError(f"[[sps]] id={sid} in {project.name}: {ex}")
        (fm / f"{sid}.sps.bytes").write_bytes(_spscodec.serialize(model))
        mode, token = _author.tcb_source(b)
        tcb_path = fm / "spt.tcb.bytes"
        if mode == "reuse":
            if not tcb_path.is_file():
                warns.append(f"[[sps]] id={sid}: texture=reuse but the field carries no spt.tcb -- the effect "
                             "won't draw. Use copy_from / texture.borrow_tcb, or fork the field with --native.")
        else:                                              # borrow a donor's tcb
            if token not in borrowed:
                borrowed[token] = _spscat.load_tcb(token, game=game)
            tcb = borrowed[token]
            if tcb is None:
                warns.append(f"[[sps]] id={sid}: could not read donor {token!r}'s spt.tcb (no install / unknown "
                             "field) -- the bin is written but the effect won't draw until the tcb is present.")
            elif not tcb_path.is_file():                   # the field carries no tcb yet -> install the borrowed one
                tcb_path.write_bytes(tcb)
            else:                                          # the field ALREADY carries its OWN tcb -> a hard conflict
                warns.append(f"[[sps]] id={sid}: this field already carries its OWN spt.tcb, so the borrowed "
                             f"texture from {token!r} can't be installed (the engine loads ONE texture per scene) "
                             "-- a template / cross-field copy_from will sample the WRONG pixels and likely not "
                             "render. Clone one of THIS field's carried effects instead: copy_from = { sps = <id> } "
                             "(see `ff9mapkit sps <this field>` for its effect ids).")


def _apply_ate(project: FieldProject, eb: bytes, ate_txids: dict, auto: "_FlagAlloc",
               mechanisms: dict | None = None) -> bytes:
    """Synthesize the field's ``[ate]`` block (an Active Time Event) into ``eb``: a SELECT-polling menu
    code-entry (opened by the real ``usercontrol AND avail AND B_KEYON(SELECT)`` gate) + the Main_Init
    wiring (the ``ATE(mode)`` prompt + the avail flag + ``InitCode``). Each menu row's body reuses the
    choice action vocabulary (``reply`` line / ``warp`` to the cutscene field / ``set_flag`` / ...). The
    ATE owns its OWN availability flag (default :data:`content.ate.ATE_FLAG_BASE`, override with
    ``[ate] flag = N``), so the prompt is offered unconditionally -- no real-beat narrative state needed.
    No ``[ate]`` (or no rows) -> ``eb`` unchanged (byte-identical). See ``docs/ATE_SYSTEM.md``."""
    a = project.raw.get("ate")
    if not isinstance(a, dict) or not a.get("options") or not ate_txids:
        return eb
    replies = ate_txids.get("replies", {})
    # an [ate] row's `warp` is a field exit too -- on a [behavior] timer field it must disarm the
    # countdown HUD first (THE COUNTDOWN EXIT LAW, see build_script) or the clock rides along.
    from .content import behavior as _behavior
    _timer_disarm = (_behavior.TIMER_DISARM
                     if (_behaviortoml.table(project.raw) or {}).get("timer") is not None else b"")
    opt_bodies = [_choice.option_body(o, replies.get(oi), pre_warp=_timer_disarm, mechanisms=mechanisms,
                                      lane="[ate]")
                  for oi, o in enumerate(a["options"])]
    setup, _ = _choice.pre_choose(a)
    avail_idx = int(a["flag"]) if "flag" in a else auto.ate()
    mode = int(a.get("mode", _ate.MODE_BLUE))
    return _ate.inject_ate(eb, ate_txids["prompt"], opt_bodies, avail_idx=avail_idx, mode=mode, setup=setup)


def _appended_txid_base(project: FieldProject, langs) -> int:
    """The first txid SAFE to append above a verbatim donor's `.mes`: ``max(donor max + 1, CARRY_BASE_TXID)``
    across all languages. :data:`content.textcarry.CARRY_BASE_TXID` (1000) is the unconditionally-safe floor
    above real-field text; a donor whose own text reaches it pushes the base higher. Shared by the on-entry-
    message and logic-add-message appenders so their appended lines occupy DISJOINT id ranges (no collision
    with the donor's index-txids or with each other). This is the append-and-resolve trick ``--carry-text``
    uses, so the donor's verbatim text stays untouched."""
    from .content import verbatim as _verbatim, textcarry as _textcarry
    from . import dialogue as _dialogue
    max_txid = 0
    for lang in langs:
        body = _verbatim.verbatim_mes(project, lang) or ""
        ids = _dialogue.parse_mes(body) if body else {}
        if ids:
            max_txid = max(max_txid, max(ids))
    # When several members SHARE a text_block, they fork the SAME donor `.mes` so this base is IDENTICAL
    # across them -- their appended on_entry/logic_add lines would land on the same txids and collide in the
    # one shared file. build_mod hands each such member a disjoint `suffix_txid_offset` window so both the
    # appended `.mes` line AND the `.eb` WindowSync (which read this base together) stay in sync and disjoint.
    return max(max_txid + 1, _textcarry.CARRY_BASE_TXID) + getattr(project, "suffix_txid_offset", 0)


def _on_entry_message_count(project: FieldProject) -> int:
    """How many ``[[on_entry]]`` hooks carry a narration ``message`` (the size of the on-entry appended-text
    block, so the logic-add block can sit above it)."""
    return sum(1 for h in (project.raw.get("on_entry") or [])
               if isinstance(h, dict) and h.get("message"))


def _verbatim_on_entry_messages(project: FieldProject, langs) -> tuple[dict, dict]:
    """For a verbatim fork's ``[[on_entry]]`` narration MESSAGE hooks: give each message a txid ABOVE the
    donor `.mes`'s max (so it can't collide with the donor's index-txids) and the `.mes` lines to APPEND to
    each language's donor body. The verbatim `.eb`'s ``WindowSync`` then resolves into the appended entry, so
    the message SHOWS instead of being dropped. Returns ``(txid_by_hook, suffix_by_lang)`` -- ``({}, {})`` when
    the fork has no message hook (a state-only verbatim fork is then unchanged). The authored message is
    single-block: the SAME text for every language (like the synthesize path), appended at the same txid in
    each language's body. The txid base is the max over EVERY language's `.mes`, so the one txid is free in all
    seven and each language's own composed `.eb` resolves into it."""
    msg_hooks = [(k, h) for k, h in enumerate(project.raw.get("on_entry") or [])
                 if isinstance(h, dict) and h.get("message")]   # skip malformed (validate() flags it loudly)
    if not msg_hooks:
        return {}, {}
    base = _appended_txid_base(project, langs)
    wrap = _wrap_width(project)
    lines, tails, strts, txid_by_hook = [], [], [], {}
    for i, (k, h) in enumerate(msg_hooks):
        line = _text.with_speaker(h.get("speaker"), h["message"])
        if wrap is not None:
            line = _text.wrap_text(line, wrap)[0]
        line, strt, tail = _text.dress_window(h, line)
        lines.append(line)
        tails.append(tail)
        strts.append(strt)
        txid_by_hook[k] = base + i
    suffix, _ = _text.build_mes(lines, start_txid=base, tails=tails, strts=strts)
    return txid_by_hook, {lang: suffix for lang in langs}


def _logic_add_message_plan(project: FieldProject, langs) -> tuple[dict, dict]:
    """For a verbatim fork's ``[[logic_add]]`` MESSAGES (a ``show_line``, or any add with ``message =``):
    give each a txid ABOVE the donor `.mes` AND above the ``[[on_entry]]`` message block (so every appended
    line stays disjoint), plus the per-language `.mes` lines to append. The inserted ``WindowSync`` (emitted
    by :func:`logic_add.apply_logic_adds` for that add) then resolves into the appended entry, so the line
    SHOWS. Returns ``(txid_by_add_idx, suffix_by_lang)`` -- ``({}, {})`` when no add shows a message. The key
    is the NORMALIZED add index (:func:`logic_add.plan_messages`), the SAME index ``apply_logic_adds``
    enumerates, so the build/Check hand it matching ids. Single-block: the same text for every language
    (the txid is free in every language's ``.mes``, so each language's composed ``.eb`` resolves into it)."""
    from . import logic_add as _logic_add
    plan = _logic_add.plan_messages(project.logic_adds())
    if not plan:
        return {}, {}
    base = _appended_txid_base(project, langs) + _on_entry_message_count(project)  # above the on-entry block
    wrap = _wrap_width(project)
    lines, tails, txid_by_idx = [], [], {}
    for j, (idx, message, speaker, tail) in enumerate(plan):
        line = _text.with_speaker(speaker, message)
        if wrap is not None:
            line = _text.wrap_text(line, wrap)[0]
        lines.append(line)
        tails.append(tail)
        txid_by_idx[idx] = base + j
    suffix, _ = _text.build_mes(lines, start_txid=base, tails=tails)
    return txid_by_idx, {lang: suffix for lang in langs}


def _npc_needs_default_talk(project: FieldProject, n: dict) -> bool:
    """True when this ``[[npc]]`` keeps the DEFAULT ``WindowSync`` talk func with no authored text behind
    it: no ``dialogue``, no author-directed ``text_id``, and nothing REPLACING the plain talk (no attached
    ``[[choice]]``, no ``opens_shop``). Such an NPC must be allocated its OWN `.mes` line
    (:data:`content.text.DEFAULT_SILENT_TALK`) -- pointing its talk at the raw allocation base instead
    made it render whichever entry allocated that txid first (the fort-condor swarm bench: 40 silent NPCs
    all opened the [[choice]] prompt, dead menu rows included, with no GetChoose dispatch behind them).
    Shared by the synth (:func:`collect_text`) and verbatim (:func:`_verbatim_npc_messages`) channels so
    both allocate identically."""
    if "dialogue" in n or n.get("text_id") is not None or n.get("opens_shop") is not None:
        return False
    name = n.get("name")
    # a [[bed]] offered by this NPC replaces its talk too -- on the synthesize path only: a verbatim fork does
    # not wire a bed (lint_logic says so), so there the NPC keeps the plain talk and needs its own line
    bed_talk = "verbatim_eb" not in project.raw and any(isinstance(bd, dict) and bd.get("npc") == name
                                                        for bd in (project.raw.get("bed") or []))
    return not (name and (bed_talk or any(ch.get("npc") == name for ch in (project.raw.get("choice") or []))))


def _verbatim_voiced_npcs(project: FieldProject) -> tuple[list, list]:
    """``(voiced, silent)`` -- ``(index, npc)`` lists -- ONE owner of the NPC block's selection, for the
    messages loop AND the count (the :func:`_event_shows_text` pattern: a count that re-derives its
    twin's predicate shifts every block above it when they drift). ``voiced`` = has dialogue; ``silent`` = a
    dialogue-less default-talk NPC (:func:`_npc_needs_default_talk`), appended AFTER the voiced block so an
    existing fork's voiced txids stay byte-stable. The two are disjoint by construction."""
    npcs = project.raw.get("npc", []) or []
    voiced = [(i, n) for i, n in enumerate(npcs) if n.get("dialogue")]
    silent = [(i, n) for i, n in enumerate(npcs) if _npc_needs_default_talk(project, n)]
    return voiced, silent


def _verbatim_npc_message_count(project: FieldProject) -> int:
    """How many `.mes` lines the verbatim NPC appended-text block holds (one per voiced NPC + one per
    default-talk NPC's silent line -- :func:`_verbatim_voiced_npcs`, the same selection the messages loop
    walks) -- so the ``[[event]]`` block can sit above it."""
    voiced, silent = _verbatim_voiced_npcs(project)
    return len(voiced) + len(silent)


def _event_shows_text(ev: dict) -> bool:
    """Whether an ``[[event]]`` appends a text entry: an authored message, OR a ``received``
    item-get box (which needs NO message — the canonical "Received <item>!" is its own text).
    ONE owner for the voiced filter and the count, so the txid blocks above/below never skew."""
    return bool(ev.get("message")) or bool(ev.get("received") and "give_item" in ev)


def _verbatim_event_messages(project: FieldProject, langs) -> tuple[dict, dict]:
    """For a verbatim fork's authored ``[[event]]`` texts: give each a txid ABOVE the donor `.mes`
    + the on_entry/logic_add/npc blocks (all disjoint), plus the per-language `.mes` lines to
    append. A ``received`` event's entry is the CANONICAL item-get box (:func:`_event_received_box`
    — [STRT] auto-centering + DEFT, one owner with chests; the first cut re-styled the author's
    message at the dialogue default (10,1)+UPR — a tiny box pinned TOP-RIGHT, the rung-4 playtest
    report). Returns ``(txid_by_event_index, suffix_by_lang)`` keyed by the index into
    ``project.raw['event']``; ``({}, {})`` when no event shows text."""
    voiced = [(j, ev) for j, ev in enumerate(project.raw.get("event", []) or [])
              if _event_shows_text(ev)]
    if not voiced:
        return {}, {}
    base = (_appended_txid_base(project, langs) + _on_entry_message_count(project)
            + _logic_add_message_count(project) + _verbatim_npc_message_count(project))
    wrap = _wrap_width(project)
    lines, tails, strts, txid_by_idx = [], [], [], {}
    for k, (j, ev) in enumerate(voiced):
        if ev.get("received") and "give_item" in ev:
            text, strt, tail = _event_received_box(ev)   # pre-formatted: never wrapped
            lines.append(text)
            tails.append(ev.get("tail") or tail)
            strts.append(strt)
        else:
            line = _text.with_speaker(ev.get("speaker"), ev["message"])
            if wrap is not None:
                line = _text.wrap_text(line, wrap)[0]
            line, strt, tail = _text.dress_window(ev, line)
            lines.append(line)
            tails.append(tail)
            strts.append(strt)
        txid_by_idx[j] = base + k
    suffix, _ = _text.build_mes(lines, start_txid=base, tails=tails, strts=strts)
    return txid_by_idx, {lang: suffix for lang in langs}


def _verbatim_event_message_count(project: FieldProject) -> int:
    """How many ``[[event]]`` append a text entry (so the ``[[chest]]`` block can sit above them)."""
    return sum(1 for ev in (project.raw.get("event", []) or []) if _event_shows_text(ev))


def _chest_received_box(ch: dict) -> tuple[str, tuple, str]:
    """The real FF9 item-get window a ``[[chest]]`` shows when opened, as ``(text, strt, tail)`` -- byte-grounded
    on fields 200/407 (item txid 51, gil txid 53). The ``[STRT=width,lines]`` geometry is what FF9 uses to
    AUTO-CENTER a system window; ``mes_entry``'s dialogue default ``(10, 1)`` + ``TAIL=UPR`` instead pin the box
    to the TOP-RIGHT corner (the reported bug). ``TAIL=DEFT`` matches the real boxes. Text = ``[WDTH=...][IMME]``
    + a leading/trailing newline (the box's 3 lines) + the item/gil tag (``[ITEM=0]``/gold ``[NUMB=0] Gil``),
    rendered from text slot 0 which the chest's ``SetTextVariable(0, payload)`` binds at open time; pre-formatted,
    so callers must NOT wrap it. An author ``message`` is used VERBATIM (they own the codes) with the item
    geometry by default -- override the centering with ``box = [width, lines]``. Shared by the synth
    (:func:`collect_text`) and verbatim (:func:`_verbatim_chest_messages`) channels so both render an identical box."""
    if ch.get("message"):
        box = ch.get("box") or (69, 3)
        return ch["message"], (int(box[0]), int(box[1])), "DEFT"
    if "gil" in ch:
        return "[WDTH=0,86,64,0,-1][IMME]\n Received [C8B040][HSHD][NUMB=0] Gil[C8C8C8][HSHD]! \n", (86, 3), "DEFT"
    return "[WDTH=0,69,14,0,-1][IMME]\n Received [ITEM=0]! \n", (69, 3), "DEFT"


CHEST_FULL_KEY = "full"     # chest_txids[CHEST_FULL_KEY] = the field's one "Cannot carry" line (item chests share it)


def _chest_full_box() -> tuple[str, tuple, str]:
    """The box an item ``[[chest]]`` shows when the bag cannot take what it holds, as ``(text, strt, tail)``
    -- stock's own line (Dali/Storage 407 txid 55, the same ``[ITEM=0]`` bound by the chest's
    ``SetTextVariable(0, item)``). ONE line per field serves every item chest, as in stock."""
    return "[WDTH=0,139,14,0,-1][IMME]\n Cannot carry another [ITEM=0]. \n", (139, 3), "DEFT"


def _has_item_chest(project: FieldProject) -> bool:
    """Whether any ``[[chest]]`` holds an item -- the only kind that needs the "Cannot carry" line."""
    return any("item" in ch for ch in (project.raw.get("chest", []) or []))


def _chest_item_count(ch: dict) -> int:
    """How many of its item a ``[[chest]]`` gives: ``item = [name, n]`` or ``item = name`` + ``count``."""
    it = ch.get("item")
    return int(it[1]) if isinstance(it, list) and len(it) > 1 else int(ch.get("count", 1))


def _event_item_count(ev: dict) -> int:
    """How many of its item an ``[[event]]`` gives (``give_item = [name, n]``; 1 when absent)."""
    gi = ev.get("give_item")
    return int(gi[1]) if isinstance(gi, list) and len(gi) > 1 else 1


def _event_item(project, ev: dict, key: str):
    """``(item, count)`` of an ``[[event]]``'s ``give_item`` / ``remove_item``, or None when the key is absent:
    the compile's one reader (:func:`content.event.item_pair`). The build does not run validate, so any other
    shape is a clean BuildError here -- a bare ``"236"`` used to compile, silently, as item 2, three of them."""
    if key not in ev:
        return None
    try:
        return _event.item_pair(ev[key])
    except ValueError as e:
        raise BuildError(f"field {project.name}: [[event]] {key} {e}") from None


def _event_received_box(ev: dict) -> tuple[str, tuple, str]:
    """A ``received`` ``[[event]]``'s item-get window: the chest's own canonical box (ONE owner —
    :func:`_chest_received_box`), narrowed to the ITEM form (an event's separate ``gil`` key must
    not flip it to the gil box). The Place tab's drawn-zone placeholder message ("...") does not
    count as authored box text — the canonical "Received <item>!" shows instead."""
    msg = ev.get("message")
    return _chest_received_box({"message": None if msg == "..." else msg, "box": ev.get("box")})


def _verbatim_chest_messages(project: FieldProject, langs) -> tuple[dict, dict]:
    """For a verbatim fork's ``[[chest]]`` blocks: every chest shows a window-7 "Received X" box, so each
    gets a txid ABOVE the donor `.mes` + the on_entry/logic_add/npc/event blocks (all disjoint), plus the
    per-language `.mes` lines to append. The box (text + auto-centering ``[STRT]`` geometry + ``DEFT`` tail)
    comes from :func:`_chest_received_box` (the same centered box the synth path uses). A field with an
    item chest appends ONE more line after them, the shared "Cannot carry" box (:func:`_chest_full_box`),
    handed out as ``txid_by_chest_index[CHEST_FULL_KEY]``. Returns ``(txid_by_chest_index, suffix_by_lang)``."""
    chests = project.raw.get("chest", []) or []
    if not chests:
        return {}, {}
    base = (_appended_txid_base(project, langs) + _on_entry_message_count(project)
            + _logic_add_message_count(project) + _verbatim_npc_message_count(project)
            + _verbatim_event_message_count(project))
    lines, tails, strts, txid_by_idx = [], [], [], {}
    for k, ch in enumerate(chests):
        text, strt, tail = _chest_received_box(ch)
        lines.append(text)
        tails.append(ch.get("tail") or tail)
        strts.append(strt)
        txid_by_idx[k] = base + k
    if _has_item_chest(project):
        text, strt, tail = _chest_full_box()
        txid_by_idx[CHEST_FULL_KEY] = base + len(lines)
        lines.append(text)
        tails.append(tail)
        strts.append(strt)
    suffix, _ = _text.build_mes(lines, start_txid=base, tails=tails, strts=strts)
    return txid_by_idx, {lang: suffix for lang in langs}


def _verbatim_chest_message_count(project: FieldProject) -> int:
    """How many ``[[chest]]`` lines the verbatim channel appends (so the NPC-choice block sits above): one
    Received-X box per chest, and the one shared "Cannot carry" box when any chest holds an item."""
    return len(project.raw.get("chest", []) or []) + (1 if _has_item_chest(project) else 0)


def _verbatim_npc_choices(project: FieldProject) -> list:
    """``(index, choice)`` for every ``[[choice]]`` attached by ``npc`` to a named ``[[npc]]`` -- ONE owner
    of the NPC-choice block's selection, for the messages loop AND the count (a zone choice is not wired on
    verbatim)."""
    npc_names = {n.get("name") for n in (project.raw.get("npc", []) or []) if n.get("name")}
    return [(c, ch) for c, ch in enumerate(project.raw.get("choice", []) or []) if ch.get("npc") in npc_names]


def _choice_replies(ch: dict) -> list:
    """``(option index, option)`` for every option carrying a ``reply`` line -- the lines that follow the
    prompt entry; ONE owner for the messages loop and the count."""
    return [(oi, o) for oi, o in enumerate(ch.get("options", [])) if o.get("reply")]


def _choice_entry(ch: dict, wrap) -> tuple:
    """A menu's one text entry, prompt and rows together, as ``(line, tail, strt)``. The question is wrapped, the rows
    are not (a row is short by design), but they do take colour markup: the prompt gets it by with_speaker, so without
    this the two halves of one entry disagree."""
    q = _text.with_speaker(ch.get("speaker"), ch.get("prompt", ""))
    if wrap is not None:
        q = _text.wrap_text(q, wrap)[0]
    opts = [_text.apply_markup(str(o.get("text", ""))) for o in ch.get("options", [])]
    pre_tag = _choice.pre_choose(ch)[1]   # [PCHC]/[PCHM] config tag (default/cancel/disabled); "" if none
    # stock's tag order is [MPOS][PCHC/PCHM]...: a window_pos pin leads the entry (and, like every pinned window, ships
    # tail-less unless an explicit tail insists -- the engine draws none anyway)
    line = (_text.menu_pos_tag(ch.get("window_pos")) + pre_tag + q + _text.CHOICE_OPEN
            + ("\n" + _text.CHOICE_INDENT).join(opts))
    if _text.choice_instant(ch):          # [IMME] = pop the menu fully drawn, no type-on (stock: every one)
        line += _text.CHOICE_IMME
    return line, _text.default_tail(ch), tuple(int(v) for v in ch["box"]) if ch.get("box") is not None else None


def _verbatim_choice_messages(project: FieldProject, langs) -> tuple[dict, dict]:
    """For a verbatim fork's NPC-attached ``[[choice]]`` menus: build each choice's PROMPT entry (the
    ``[CHOO]`` prompt + option rows, prefixed with the pre_choose ``[PCHM]``/``[PCHC]`` tag) + each option's
    optional ``reply`` line, at txids ABOVE the donor `.mes` + the on_entry/logic_add/npc/event/chest blocks
    (all disjoint). Only a choice whose ``npc`` names an injected ``[[npc]]`` is built (a zone choice is not
    wired on verbatim). Returns ``(choice_txids, suffix_by_lang)`` with ``choice_txids[c] = {"prompt": id,
    "replies": {oi: id}}`` keyed by the index into ``project.raw['choice']`` -- the same shape the synthesize path hands
    to :func:`_menu_body`, with the windows of its stories if it has any. ``({}, {})`` when no NPC choice is present. The script side (pre_choose mask +
    branch) is byte-identical to the synth path; only the TEXT routes through the appended channel here."""
    voiced = _verbatim_npc_choices(project)                  # the ONE selection the count reads too
    if not voiced:
        return {}, {}
    base = (_appended_txid_base(project, langs) + _on_entry_message_count(project)
            + _logic_add_message_count(project) + _verbatim_npc_message_count(project)
            + _verbatim_event_message_count(project) + _verbatim_chest_message_count(project))
    wrap = _wrap_width(project)
    lines, tails, strts, choice_txids = [], [], [], {}
    def add(line, tail, strt):
        lines.append(line)
        tails.append(tail)
        strts.append(strt)
        return base + len(lines) - 1                         # build_mes assigns base + line-index, in order

    for c, ch in voiced:
        prompt_txid = add(*_choice_entry(ch, wrap))
        replies = {}
        for oi, o in _choice_replies(ch):                    # the ONE reply selection the count reads too
            line = _text.with_speaker(o.get("speaker"), o["reply"])
            if wrap is not None:
                line = _text.wrap_text(line, wrap)[0]
            line, strt, tail = _text.dress_window(o, line)
            replies[oi] = add(line, tail, strt)
        choice_txids[c] = {"prompt": prompt_txid, "replies": replies}
        stories = _story_windows(project, ch)
        if stories:
            choice_txids[c]["stories"] = {n: {name: add(*_choice_entry(win, wrap)) for name, win in windows.items()}
                                          for n, (_story, windows) in stories.items()}
    suffix, _ = _text.build_mes(lines, start_txid=base, tails=tails, strts=strts)
    return choice_txids, {lang: suffix for lang in langs}


def _verbatim_choice_message_count(project: FieldProject) -> int:
    """Number of `.mes` lines the NPC-choice block appends (1 prompt + 1 per option with a ``reply`` + the windows of
    the stories on it, per NPC-attached choice) -- so a block stacked above it (prop dialogue) sits at a disjoint
    window."""
    return sum(1 + len(_choice_replies(ch)) + sum(len(w) for _s, w in _story_windows(project, ch).values())
               for _c, ch in _verbatim_npc_choices(project))


def _verbatim_voiced_props(project: FieldProject) -> list:
    """``(index, prop)`` for every readable ``[[prop]]`` the verbatim channel seats -- has ``dialogue``, a
    ``pos``, and no ``attach_to`` (what ``_inject_verbatim_props`` actually injects, so no orphan `.mes` line
    is emitted for a prop that never injects); ONE owner for the messages loop and the count. Keyed by the
    RAW index (the injector looks up the same one), so a skipped earlier prop can't misalign a later one."""
    return [(j, p) for j, p in enumerate(project.raw.get("prop", []) or [])
            if p.get("dialogue") and "pos" in p and p.get("attach_to") is None]


def _verbatim_prop_messages(project: FieldProject, langs) -> tuple[dict, dict]:
    """For a verbatim fork's readable ``[[prop]]`` (a prop with ``dialogue``): give each a txid ABOVE the
    donor `.mes` + the on_entry/logic_add/npc/event/chest/choice blocks (all disjoint), plus the per-language
    `.mes` lines to append. The prop's tag-3 ``WindowSync`` resolves into the appended entry, so it reads.
    Returns ``(txid_by_prop_index, suffix_by_lang)`` keyed by the index into ``project.raw['prop']``;
    ``({}, {})`` when no prop carries dialogue. Single-block (the same text for every language)."""
    voiced = _verbatim_voiced_props(project)                 # the ONE selection the count reads too
    if not voiced:
        return {}, {}
    base = (_appended_txid_base(project, langs) + _on_entry_message_count(project)
            + _logic_add_message_count(project) + _verbatim_npc_message_count(project)
            + _verbatim_event_message_count(project) + _verbatim_chest_message_count(project)
            + _verbatim_choice_message_count(project))
    wrap = _wrap_width(project)
    lines, tails, strts, txid_by_idx = [], [], [], {}
    for k, (j, p) in enumerate(voiced):
        line = _text.with_speaker(p.get("speaker"), p["dialogue"])
        if wrap is not None:
            line = _text.wrap_text(line, wrap)[0]
        line, strt, tail = _text.dress_window(p, line)
        lines.append(line)
        tails.append(tail)
        strts.append(strt)
        txid_by_idx[j] = base + k
    suffix, _ = _text.build_mes(lines, start_txid=base, tails=tails, strts=strts)
    return txid_by_idx, {lang: suffix for lang in langs}


def _verbatim_prop_message_count(project: FieldProject) -> int:
    """How many readable ``[[prop]]`` dialogue lines the verbatim channel appends (so the cutscene block sits above)."""
    return len(_verbatim_voiced_props(project))


def _verbatim_conductor_block(project: FieldProject):
    """The FIRST cast (``actors = [...]``) block of the ``[[cutscene]]`` dispatch, or ``None``. The verbatim
    channel wires one cast scene (its appended-.mes txid math is single-scene; lint warns on extras)."""
    return next((b for b in _cutscene.blocks(project.raw.get("cutscene"))
                 if isinstance(b.get("actors"), list) and b.get("actors")), None)


def _verbatim_cutscene_messages(project: FieldProject, langs) -> tuple[list, dict]:
    """For a verbatim fork's MULTI-ACTOR ``[cutscene]`` conductor: each ``say`` step's line, at txids ABOVE the
    donor `.mes` + every other appended block (on_entry/logic_add/npc/event/chest/choice/prop -- all disjoint).
    Returns ``(txids, suffix_by_lang)`` where ``txids`` is a LIST in say-step order (what the conductor's
    ``compile_steps`` consumes positionally). ``([], {})`` when there are no say steps."""
    cs = _verbatim_conductor_block(project)
    if cs is None:
        return [], {}
    say_steps = _cutscene.text_steps(cs.get("steps"))
    if not say_steps:
        return [], {}
    base = (_appended_txid_base(project, langs) + _on_entry_message_count(project)
            + _logic_add_message_count(project) + _verbatim_npc_message_count(project)
            + _verbatim_event_message_count(project) + _verbatim_chest_message_count(project)
            + _verbatim_choice_message_count(project) + _verbatim_prop_message_count(project))
    wrap = _wrap_width(project)
    lines, tails, strts, txids = [], [], [], []
    for s in say_steps:
        line = _text.with_speaker(s.get("speaker"), _cutscene.step_text(s))
        if wrap is not None:
            line = _text.wrap_text(line, wrap)[0]
        line, strt, tail = _text.dress_window(s, line)
        txids.append(base + len(lines))
        lines.append(line)
        tails.append(tail)
        strts.append(strt)
    suffix, _ = _text.build_mes(lines, start_txid=base, tails=tails, strts=strts)
    return txids, {lang: suffix for lang in langs}


def _inject_chests(project: FieldProject, eb: bytes, chest_txids: dict, *,
                   reserve_party_band: bool, warnings=None, shadows: bool = False, mcf: bool = False) -> bytes:
    """Inject each authored ``[[chest]]`` (a real openable, savable treasure chest) into the field's ``.eb``.
    Each chest is ONE object whose Init pose is gated on a save-persistent opened-flag (the chest stays open
    across saves) and whose press handler animates the lid, gives the item/gil, shows the Received box, and
    latches the flag (:func:`ff9mapkit.content.chest.inject_chest`). Every chest REQUIRES a defined opened-flag
    -- a named ``[[flag]]`` (resolved name->int at load) or a safe-band index; ``validate()`` enforces it is
    present + in the safe band (no positional auto bit, no FF9-real-chest-bit collision -- the resilient choice).
    Exactly one of ``item``/``gil`` per chest.

    Shared by BOTH paths: ``reserve_party_band=True`` seats each chest BELOW the donor's reserved party-
    character band (the verbatim fork); ``False`` appends it (the synthesize path, which has no such band).
    ``validate()`` guarantees ``pos`` + exactly-one-payload up front, so the defensive guards here only fire
    on a programmatic caller; ``warnings`` (optional) collects a skipped pos-less chest. ``shadows`` casts
    each chest's stock blob shadow (``[[chest]] shadow``, :mod:`ff9mapkit.content.shadow`) -- the synthesize
    path passes :func:`_casts_stock_shadows`; the verbatim path leaves it off, byte-identical. ``mcf`` (the
    field ships MapConfigData, either path) honours a chest's ``shadow = false`` with stock's DisableShadow and
    emits nothing else (content.shadow.mcf_ops). Returns new
    bytes."""
    chests = project.raw.get("chest", []) or []
    if not chests:
        return eb
    from .content import chest as _chest
    for k, ch in enumerate(chests):
        if "pos" not in ch:
            if warnings is not None:
                warnings.append(f"[[chest]] #{k} has no pos -- skipped.")
            continue
        has_item, has_gil = "item" in ch, "gil" in ch
        if has_item == has_gil:
            raise BuildError(f"[[chest]] #{k} in {project.name} needs exactly one of item= or gil=.")
        flag = ch.get("flag")
        if not (isinstance(flag, int) and not isinstance(flag, bool)):    # validate() enforces this up front;
            raise BuildError(f"[[chest]] #{k} in {project.name} needs a defined flag (the opened-state save "
                             f"bit -- a named [[flag]] or a safe-band index).")    # belt-and-suspenders here
        flag_idx = int(flag)
        txid = chest_txids.get(k, _text.DEFAULT_BASE_TXID)
        # an item chest checks the bag before it gives (stock's full-bag arm); a gil chest needs no check
        full_txid = chest_txids.get(CHEST_FULL_KEY, _text.DEFAULT_BASE_TXID) if has_item else None
        pos = ch["pos"]
        kw = ({"item": ch["item"][0] if isinstance(ch["item"], list) else ch["item"],
               "count": _chest_item_count(ch)} if has_item else {"gil": int(ch["gil"])})
        gf, gs = _gate_of(ch)                          # an OPTIONAL appearance gate (requires_flag[_clear])
        eb = _chest.inject_chest(eb, int(pos[0]), int(pos[1]), flag_idx=flag_idx, received_text_id=txid,
                                 model=ch.get("model") or "F0", face=int(ch.get("face", 0)),
                                 gate=(gf, gs) if gf is not None else None,
                                 reserve_party_band=reserve_party_band,
                                 shadow=(ch.get("shadow", True) if shadows or mcf else None), mcf=mcf,
                                 full_text_id=full_txid, **kw)
    return eb


def _inject_verbatim_events(project: FieldProject, eb: bytes, event_txids: dict, *, warnings) -> bytes:
    """Inject each authored ``[[event]]`` (chest / gil / story-flag / trigger) into a VERBATIM fork, every
    region seated BELOW the donor's party-character band (:func:`ff9mapkit.content.event.inject_events` with
    ``reserve_party_band``). Mirrors the synthesize-path event loop (give/remove item, gil, set_flag, an
    optional ``message`` + the ``received`` item box, ``once`` dedup-flag, ``requires_flag`` gate,
    ``require_space`` chest guard). Auto ``once`` flags come from the same per-category band ``_FlagAlloc``
    the synth path uses (disjoint from the on_entry/choice bands). NOT carried (v1): the live reveal of a
    flag-gated ``[[npc]]`` (it still updates on field re-entry). Returns the new bytes."""
    events = project.raw.get("event", []) or []
    if not events:
        return eb
    auto = _FlagAlloc.for_project(project)
    specs, flag_counter = [], 0
    for j, ev in enumerate(events):
        if "zone" not in ev:
            warnings.append(f"[[event]] #{j} has no zone -- skipped on the verbatim fork.")
            continue
        parts = []
        # the lock resolves EARLY here: an UNLOCKED body that unmasks a movement bit must emit its
        # own EnableMove to revive the deactivated controller (THE CONTROLLER-DEACTIVATION LAW,
        # content/movement.unmask_pad); a locked body's closing bracket already does it.
        _ev_locked = bool(ev.get("lock", (ev.get("trigger") or "walk") == "action"))
        if "mask_buttons" in ev:                          # partial control: buttons stop arriving FIRST,
            parts.append(_movement.mask_pad(ev["mask_buttons"]))   # before any window (the tutorial idiom)
        gift = _event_item(project, ev, "give_item")      # a bare value refuses here: never indexed
        item_id = _items.resolve(gift[0]) if gift else None
        if gift:
            parts.append(_event.give_item(item_id, int(gift[1])))
        if "give_folklore" in ev:                         # a Folklore codex discovery (silent key-item grant)
            try:
                parts.append(_event.give_folklore(ev["give_folklore"], project.raw.get("folklore", [])))
            except (ValueError, TypeError) as e:          # build doesn't run validate -> a clean BuildError,
                raise BuildError(f"field {project.name}: [[event]] give_folklore: {e}")   # not a traceback
        take = _event_item(project, ev, "remove_item")
        if take:
            parts.append(_event.take_item(take[0], int(take[1])))
        if "gil" in ev:
            parts.append(_event.give_gil(int(ev["gil"])))
        if "set_flag" in ev:
            sf = ev["set_flag"]
            parts.append(_event.set_flag(int(sf[0]), int(sf[1]) if len(sf) > 1 else 1))
        if j in event_txids:
            if ev.get("received") and item_id is not None:
                parts.append(opcodes.set_text_variable(0, item_id))
                parts.append(_event.message(event_txids[j], window=7, flags=0))
            else:
                # verbatim path: NPC slots aren't assigned yet here, so `actor` supports "player"
                # only (a named-NPC actor is refused by validate on a verbatim fork)
                _w, _f, _uid = _window_attrs(ev, None, label=f"[[event]] #{j}")
                parts.append(_event.message(event_txids[j], window=_w, flags=_f, actor_uid=_uid,
                                            dim=ev.get("dim", False),
                                            dim_tint=ev.get("dim_tint")))
        if "unmask_buttons" in ev:                        # ...and re-arrive LAST (after any window)
            parts.append(_movement.unmask_pad(ev["unmask_buttons"], revive=not _ev_locked))
        once_flag = None
        if ev.get("once", True):
            if auto.base is not None and "flag" not in ev and flag_counter >= auto.most_events:
                raise BuildError(f"field {project.name}: more than {auto.most_events} auto-flagged 'once' [[event]]s "
                                 f"overflow the {auto.width * len(auto.starts)} story flags of this campaign member "
                                 f"-- set flag = N on some, or {_MORE_FLAGS}.")
            once_flag = int(ev["flag"]) if "flag" in ev else auto.event(flag_counter)
            flag_counter += 1
        gf, gs = _gate_of(ev)
        space_item = item_id if ev.get("require_space") and item_id is not None else None
        _act = (ev.get("trigger") or "walk") == "action"
        specs.append({"zone": [tuple(p) for p in ev["zone"][:4]], "body": b"".join(parts),
                      "once_flag": once_flag, "requires_flag": gf, "requires_set": gs,
                      "space_item": space_item, "space_count": _event_item_count(ev),
                      "action": _act,
                      # stock's law: a press body ALWAYS locks (1,108/1,108 talk handlers); a tread
                      # body's default stays free (the kit's proven toast idiom = stock's passive
                      # banners). `lock` overrides either way; a locked tread delegates (inject_events).
                      "lock": bool(ev.get("lock", _act)),
                      "lock_menu": bool(ev.get("lock_menu")),
                      "bubble": bool(ev.get("bubble"))})
    return _event.inject_events(eb, specs, reserve_party_band=True) if specs else eb


def _logic_add_message_count(project: FieldProject) -> int:
    """How many ``[[logic_add]]`` adds show an appended `.mes` line (so the ``[[npc]]`` talk-text block can
    sit above them -- every appended id stays disjoint)."""
    from . import logic_add as _logic_add
    return len(_logic_add.plan_messages(project.logic_adds()))


def _verbatim_npc_messages(project: FieldProject, langs) -> tuple[dict, dict]:
    """For a verbatim fork's authored ``[[npc]]`` talk text: give each voiced NPC's dialogue line -- and
    each dialogue-less default-talk NPC's silent line (:func:`_npc_needs_default_talk`) -- a txid ABOVE the
    donor `.mes` + the ``[[on_entry]]`` and ``[[logic_add]]`` message blocks (all disjoint), plus the
    per-language `.mes` lines to append. The injected NPC's ``_SpeakBTN`` ``WindowSync`` resolves into the
    appended entry, so it speaks (a silent NPC shows its own "..."). Returns ``(txid_by_npc_index,
    suffix_by_lang)`` keyed by the index into ``project.raw['npc']``; ``({}, {})`` when no ``[[npc]]`` needs a
    line. Single-block (the same text for every language, like the other appenders -- the txid is free in
    every language's `.mes`, so each language's composed `.eb` resolves into it)."""
    # a dialogue-less DEFAULT-TALK NPC rides the same channel (its own silent line), appended AFTER the
    # voiced block so an existing fork's voiced txids stay byte-stable. The old fallback (txid 500)
    # landed INSIDE the donor's own `.mes` band (real donor text reaches 863) = a random donor line.
    voiced, silent = _verbatim_voiced_npcs(project)          # the ONE selection the count reads too
    if not (voiced or silent):
        return {}, {}
    base = (_appended_txid_base(project, langs) + _on_entry_message_count(project)
            + _logic_add_message_count(project))
    wrap = _wrap_width(project)
    lines, tails, strts, txid_by_idx = [], [], [], {}
    for j, (i, n) in enumerate(voiced + silent):
        line = _text.with_speaker(n.get("speaker"), n.get("dialogue") or _text.DEFAULT_SILENT_TALK)
        if wrap is not None:
            line = _text.wrap_text(line, wrap)[0]
        line, strt, tail = _text.dress_window(n, line)
        lines.append(line)
        tails.append(tail)
        strts.append(strt)
        txid_by_idx[i] = base + j
    suffix, _ = _text.build_mes(lines, start_txid=base, tails=tails, strts=strts)
    return txid_by_idx, {lang: suffix for lang in langs}


# Two engine maps special-case a specific object uid in a hardcoded hotfix (EventEngine.DoEventCode.cs:150/159
# -- obj.uid == 14 / == 20). Seating an NPC below the party band shifts those uids by one, desyncing the
# hotfix -- so warn when a [[npc]] is added to a fork of one of these donors.
_UID_HOTFIX_DONORS = frozenset((900, 2803))


def startup_rewrites_story(raw) -> "int | None":
    """The real field a fork's ``[startup]`` would rewrite the story on if it were deployed IN PLACE: the donor id
    of a fork of a REAL field (below the custom band) whose ``[startup]`` sets anything (a beat -- 0 included --,
    flags, words or bytes). ``None`` otherwise. ``[startup]`` runs unconditionally at the top of every load (the
    composed .eb's first instruction sets ScenarioCounter), which is the point at a fork's own id and harm in place:
    there the room is reached in ordinary play, and every save that enters has its story progress overwritten.
    One reader for the three voices -- lint's advisory, the deploy's warning and the Build tab's destination line."""
    su = (raw or {}).get("startup")
    if not isinstance(su, dict) or all(su.get(k) in (None, "", [], {}) for k in ("scenario", "flags", "words", "bytes")):
        return None
    from .pack import CUSTOM_ID_MIN
    d = donor_field_id(raw)
    return d if isinstance(d, int) and d < CUSTOM_ID_MIN else None


def startup_in_place_warning(donor) -> str:
    """What an in-place deploy of a fork with a ``[startup]`` does to players (:func:`startup_rewrites_story`)."""
    return (f"this fork's Startup beat sets the story every time the room loads. In place on field {donor}, every "
            f"save that enters the real room gets its story progress rewritten. Remove [startup] for an in-place "
            f"deploy (the save's own progress picks the beat), or deploy at the fork's own id.")


def donor_field_id(raw) -> "int | None":
    """Best-effort donor field id of ANY fork (verbatim OR native/synth) from a parsed field.toml dict.
    The import records it as ``[verbatim_eb] donor`` (verbatim) or ``[field] source_field`` (native/editable/
    BG-borrow); ``borrow_field`` is the World Hub's form. ``None`` when an older fork's toml lacks it (pre-record forks
    need a hand-added line). Pure -- the Workspace Place tab resolves an OPEN doc's donor through this
    same reader, so the deploy-time ForkDonorPatch mapping and the GUI can never disagree."""
    for blk, key in (("verbatim_eb", "donor"), ("field", "source_field"), ("field", "borrow_field")):
        v = ((raw or {}).get(blk) or {}).get(key)
        if isinstance(v, bool):
            continue
        if isinstance(v, int):
            return v
        if isinstance(v, str) and v.isdigit():
            return int(v)
    return None


def _verbatim_donor_id(project: FieldProject):
    """:func:`donor_field_id` over a loaded project (engine-hotfix warnings + the deploy-time emit)."""
    return donor_field_id(project.raw)


def _inject_verbatim_npcs(project: FieldProject, eb: bytes, npc_txids: dict, *, choice_txids=None, warnings):
    """Inject each authored ``[[npc]]`` into a VERBATIM fork's `.eb`, seated BELOW the donor's reserved
    party-character band (:func:`ff9mapkit.content.object.insert_entry_before_band` shifts the 9 character
    slots up one and remaps every reference to them). Talk text rides the appended-`.mes` channel
    (``npc_txids``). Model/animset/anims resolve exactly as on the synthesize path. ``opens_shop`` IS wired (a
    shopkeeper talk body: optional greeting -> ``Menu(2, id)``; may point at a vanilla shop 0-31). A dialogue
    ``[[choice]]`` (``npc =`` this NPC) IS wired -- talk -> menu -> branch, its prompt/reply text on the appended
    `.mes` channel (``_verbatim_choice_messages``). Features that still need the synthesize machinery (``holds``)
    are NOT wired on a verbatim fork -- warned + skipped.

    Returns ``(new_bytes, npc_slots)`` -- ``npc_slots`` maps each injected NPC name -> its below-band entry slot
    (== its runtime uid; each insert sits at ``entry_count - PARTY_BAND_SIZE`` and earlier inserts stay put), so
    the multi-actor cutscene conductor can address its actors by uid."""
    npcs = project.raw.get("npc", []) or []
    npc_slots: dict = {}
    if not npcs:
        return eb, npc_slots
    donor = _verbatim_donor_id(project)
    if donor in _UID_HOTFIX_DONORS:
        warnings.append(f"[[npc]] on a fork of field {donor}: this donor has an engine uid-keyed hotfix "
                        "(DoEventCode); seating an NPC below the party band shifts character uids and may "
                        "desync it. Verify in-game.")
    choice_txids = choice_txids or {}
    # NPC-attached [[choice]]s with a built prompt entry (the verbatim text channel) -> a talk-to-branch body
    choice_by_npc = {ch["npc"]: (c, ch) for c, ch in enumerate(project.raw.get("choice", []) or [])
                     if ch.get("npc") and c in choice_txids}
    _vb_mcf = bool(project.field.get("mapconfig"))      # the donor MCF shadows every actor, kit NPCs included
    for i, n in enumerate(npcs):
        name = n.get("name") or f"#{i}"
        if "pos" not in n:
            warnings.append(f"[[npc]] '{name}' has no pos -- skipped on the verbatim fork.")
            continue
        if n.get("holds") is not None:
            warnings.append(f"[[npc]] '{name}' holds= (a held prop on the NPC's bone) is NOT wired on a "
                            "verbatim fork (the held item's uid is its slot, fixed before the band insert) "
                            "-- skipped.")
        kwargs: dict = _npc_model_kwargs(n)               # archetype/model + the anims= override precedence
        gf, gs = _gate_of(n)
        smin, smax = _scenario_window_of(n)
        txid = npc_txids.get(i, int(n.get("text_id", _text.DEFAULT_BASE_TXID)))
        # talk body: a dialogue [[choice]] (talk -> menu -> branch) OR opens_shop (talk -> Menu(2,id)) REPLACES
        # the plain WindowSync (validate forbids both on one NPC). Else the default WindowSync(dialogue) is used.
        sb = None
        if name in choice_by_npc:
            c, ch = choice_by_npc[name]
            sb = _menu_body(project, ch, choice_txids[c], who=f"[[choice]] npc={name!r}") + opcodes.RETURN
        elif n.get("opens_shop") is not None:
            # the greeting is this NPC's own `dialogue` line (txid above); no dialogue -> straight to the shop.
            sb = _shop.shop_speak_body(int(n["opens_shop"]),
                                       greeting_txid=txid if n.get("dialogue") else None,
                                       lock=n.get("lock", True), lock_menu=bool(n.get("lock_menu")))
        pos = n["pos"]
        slot = EbScript.from_bytes(eb).entry_count - _object.PARTY_BAND_SIZE   # the slot this insert will take
        _nw, _nf, _ = _window_attrs(n, None, label=f"[[npc]] {name}")
        if n.get("hidden"):                                # starts out of view (stock's flags 14) until a scene shows it
            kwargs = {**kwargs, "init_tail": bytes(kwargs.get("init_tail") or b"")
                      + opcodes.encode(0x93, _conductor.HIDDEN_FLAGS)}
        eb = _npc.inject_npc(eb, int(pos[0]), int(pos[1]), facing=int(n.get("face") or 0),
                             talk_text_id=txid, gate_flag=gf,
                             gate_require_set=gs, appears_scenario_min=smin, appears_scenario_max=smax,
                             speak_body=sb, reserve_party_band=True,
                             talk_window=_nw, talk_flags=_nf, talk_dim=n.get("dim", False),
                             talk_dim_tint=n.get("dim_tint"),
                             talk_lock=n.get("lock", True), talk_lock_menu=bool(n.get("lock_menu")),
                             # no kit shadow ops on a verbatim fork; under its donor MCF, `false` switches it off
                             shadow=(n.get("shadow", True) if _vb_mcf else None), mcf=_vb_mcf,
                             **kwargs)
        if n.get("name"):
            npc_slots[n["name"]] = slot                                       # name -> uid (stable below the band)
    return eb, npc_slots


def _gen_conductor_step_tags(project: FieldProject, eb: bytes, steps, npc_slots, *, tag_state=None,
                             held_slots=None):
    """Shared by the synth + verbatim conductor wiring: add the per-actor choreography tags a cast scene's
    TAG-KIND beats need (walk / path / teleport / face_player -- ops that must EXECUTE in the actor's own
    context; the conductor ``RunScript``s into each). A ``walk`` gets :func:`conductor.walk_tag_body` (a
    routed walk -- ``path`` after :func:`_autoroute_steps` -- gets ``path_tag_body``); a ``teleport`` /
    ``face_player`` its instant body. For each actor that walks/paths inside a PARALLEL group (``with_prev``),
    also ONE bare-RETURN join tag. ``add_function`` grows an entry but keeps slot INDICES stable, so the
    conductor's by-uid refs (and any later band insert) stay valid. Returns ``(eb, tag_calls, join_tags)``.

    ``tag_state`` (the ``[[cutscene]]`` dispatch): a dict carried ACROSS blocks -- per-actor next-tag
    counters + the placed-join-tag set -- so a SECOND cast scene's tags continue where the first stopped
    instead of colliding at ``WALK_TAG_BASE`` (the collision that used to force the one-conductor rule).

    The PLAYER moves too: ``"player"`` -> the tag goes on the player's OWN entry (``DefinePlayerCharacter``,
    located by :func:`ff9mapkit.content.player.find_player_entry`), but the conductor addresses it by the
    control-char sentinel uid 250 (``GetObjUID(250)`` -> the control character) -- so its add-target entry and
    its conductor uid differ (an NPC's are the same, slot == uid). Same recipe the ladder uses for the player."""
    tag_calls, join_tags = {}, {}
    kinds = _conductor.TAG_STEP_KINDS                     # walk / path / teleport / face_player / hide / show
    if not any(any(k in s for k in kinds) for s in steps):
        return eb, tag_calls, join_tags
    from .eb import edit as _eb_edit
    from .content import player as _player
    tag_state = tag_state if tag_state is not None else {}
    next_tag = tag_state.setdefault("next_tag", {})        # actor name -> next free tag (shared across blocks)
    joined = tag_state.setdefault("joined", set())         # actors whose join tag is already placed
    move_reg = _position_registry(project)
    # the player entry index is stable across add_function (slot indices don't move), so resolve it once
    player_entry = (_player.find_player_entry(EbScript.from_bytes(eb))
                    if any(s.get("actor") == "player" and any(k in s for k in kinds) for s in steps) else None)

    def _tag_target(actor):
        """(entry index to add the tag to, uid the conductor addresses). Player: its own entry, uid 250."""
        if actor == "player":
            return player_entry, _conductor.PLAYER_UID
        slot = npc_slots.get(actor)                        # an NPC: entry index == runtime uid
        return slot, slot

    def _body(s):
        if "walk" in s and s.get("out_of"):                # steps OUT of a character: the reverse of `into`
            lead = str(s["out_of"]).lstrip("@")
            luid = _conductor.PLAYER_UID if lead in ("player", "spawn") else npc_slots.get(lead)
            pt = _resolve_point(s["walk"], move_reg)
            return _conductor.walk_out_tag_body(_tag_target(s["actor"])[1], luid, pt[0], pt[1], s.get("speed"))
        if "walk" in s:
            if s.get("follow"):                            # a walk to a LIVE object -> the engine follow
                fuid = (_conductor.PLAYER_UID if s["follow"] == "player"
                        else npc_slots.get(s["follow"]))   # (ends ON CONTACT with the target: un-blockable)
                if fuid is not None:
                    if s.get("through"):                   # walk INTO it: stock's flags-7 walk, ends on arrival
                        return _conductor.walk_into_tag_body(fuid, s.get("speed"))
                    return _conductor.follow_tag_body(fuid, s.get("speed"))
            pt = _resolve_point(s["walk"], move_reg)
            return _conductor.walk_tag_body(pt[0], pt[1], s.get("speed"))
        if "path" in s:
            legs = [tuple(_resolve_point(p, move_reg)) for p in s["path"]]
            return _conductor.path_tag_body(legs, s.get("speed"))
        if "teleport" in s:
            pt = _resolve_point(s["teleport"], move_reg)
            return _conductor.teleport_tag_body(pt[0], pt[1])
        if "hide" in s or "show" in s:                    # SetObjectFlags writes the EXECUTING object only
            return _conductor.visibility_tag_body("show" in s)
        if "stand" in s:                                  # SetStandAnimation writes the EXECUTING object only
            return _conductor.stand_tag_body(int(s["stand"]), s.get("via"))
        if "draw" in s or "sheathe" in s:                 # runs in the HELD PROP's context (see below)
            return opcodes.encode(0x93, 7 if "draw" in s else 14) + opcodes.RETURN
        return _conductor.face_player_tag_body()           # face_player

    for i, s in enumerate(steps):
        if not any(k in s for k in kinds):
            continue
        actor = s.get("actor")
        entry_idx, uid = _tag_target(actor)
        if "draw" in s or "sheathe" in s:                  # the tag goes on what the actor holds, not on the actor
            entry_idx = uid = (held_slots or {})[actor][0]
            actor = ("held", actor)
        t = next_tag.get(actor, _conductor.WALK_TAG_BASE)
        next_tag[actor] = t + 1
        eb = _eb_edit.add_function(eb, entry_idx, t, _body(s))
        tag_calls[i] = (uid, t)
    # actors that walk/path inside a parallel group (>1 member) need a join tag (async-fork + sync-drain)
    parallel_actors = set()
    for g in _conductor.group_parallel(steps):
        if len(g) > 1:
            parallel_actors |= {s.get("actor") for _i, s in g
                                if ("walk" in s or "path" in s) and s.get("actor")}
    for actor in sorted(parallel_actors):
        entry_idx, uid = _tag_target(actor)
        if entry_idx is None:
            continue
        if actor not in joined:                            # once per actor, across the whole dispatch
            eb = _eb_edit.add_function(eb, entry_idx, _conductor.PARALLEL_JOIN_TAG, _conductor.join_tag_body())
            joined.add(actor)
        join_tags[uid] = _conductor.PARALLEL_JOIN_TAG
    return eb, tag_calls, join_tags


def _inject_verbatim_conductor(project: FieldProject, eb: bytes, npc_slots: dict, cutscene_txids, *, warnings) -> bytes:
    """Inject a MULTI-ACTOR ``[cutscene]`` conductor into a VERBATIM fork: ONE director code entry, seated
    BELOW the donor's party band (so the 9 characters stay the top slots), that drives the additive ``[[npc]]``
    actors -- by their below-band uids in ``npc_slots`` -- and the player (250) via the ``*Ex`` opcodes. say /
    turn / anim / walk are all wired; a ``walk`` beat adds a walk tag to the actor's below-band entry (same as
    the synthesize path, but the entries sit below the band) and the conductor RunScripts into it. The conductor
    is injected LAST, after every other additive block, so the actor uids are settled. Returns the new bytes."""
    cs = _verbatim_conductor_block(project)
    if cs is None:
        return eb
    cast = [str(a) for a in (cs.get("actors") or [])]
    steps = _resolve_conductor_steps(cs["steps"], project, cast=cast,   # no walkmesh -> no autoroute (verbatim)
                                     beat=_scene_beat(cs))
    # tag-kind beats -> a choreography tag on the actor's below-band entry, RunScript'd by the conductor (the
    # synth path's mechanism; here the actor entries sit below the band); a parallel walk also gets a join tag.
    eb, tag_calls, join_tags = _gen_conductor_step_tags(project, eb, steps, npc_slots)
    auto = _FlagAlloc.for_project(project)     # campaign-safe once-flag (matches the other verbatim blocks)
    c_fclass, c_fidx = _cutscene.once_flag_for(cs)
    if "flag" not in cs and cs.get("once", True):
        c_fidx = auto.cutscene()               # single-field: safe-band auto (skips authored flags);
                                               # campaign: pack into this member's flag block
    _, cs_gate, cs_end = _cutscene_story_bits(cs)            # the director gate + story advance (#13)
    _ate_mode = (int(cs.get("ate_mode", _cutscene.ATE_DEFAULT_MODE)) if cs.get("ate") else None)
    _wd = None
    if cs.get("owns_control", True):                         # the shared control watchdog (late-grant re-lock)
        eb = _conductor.inject_watchdog(eb, reserve_party_band=True)
        _wd = _conductor.WATCHDOG_MAP_FLAG
    return _conductor.inject_conductor(
        eb, steps, npc_slots, cutscene_txids,
        once_flag=(c_fidx if cs.get("once", True) else None), flag_class=c_fclass,
        warmup=int(cs.get("warmup", _cutscene.DEFAULT_WARMUP)),
        owns_control=bool(cs.get("owns_control", True)),
        lock_menu=bool(cs.get("lock_menu")), stay_locked=bool(cs.get("stay_locked")),
        **_scene_end(cs), ate_mode=_ate_mode,
        tag_calls=tag_calls, join_tags=join_tags, reserve_party_band=True,
        gate=cs_gate, end_writes=cs_end, watchdog_flag=_wd)


def _inject_verbatim_props(project: FieldProject, eb: bytes, prop_txids=None, *, warnings) -> bytes:
    """Inject each authored ``[[prop]]`` (static set-dressing: a chest / barrel / sign / save-moogle model,
    head-tracking OFF) into a VERBATIM fork, seated BELOW the donor's party-character band. The visible
    half of a real chest (pair with an ``[[event]]`` trigger zone for the reward). Resolves a named prop
    archetype (single or composite) or a raw ``model`` + ``pose`` exactly as the synthesize path. A readable
    ``dialogue`` prop IS wired (a tag-3 ``WindowSync`` into the appended-`.mes` channel via
    ``_verbatim_prop_messages``; on a composite the dialogue rides the ANCHOR part). NOT wired on verbatim:
    an ``attach_to`` held item (its uid is its slot, fixed before the band insert) -- warned + skipped.
    Returns the new bytes."""
    props = project.raw.get("prop", []) or []
    if not props:
        return eb
    prop_txids = prop_txids or {}
    mcf = bool(project.field.get("mapconfig"))          # the donor MCF shadows every actor, props included
    for j, p in enumerate(props):
        if "pos" not in p:
            warnings.append(f"[[prop]] {p.get('prop') or p.get('model') or '?'} has no pos -- skipped on the "
                            "verbatim fork.")
            continue
        if p.get("attach_to") is not None:
            warnings.append("[[prop]] attach_to= (a held item bound to an NPC's bone) is NOT wired on a "
                            "verbatim fork -- skipped.")
            continue
        pos = p["pos"]
        x, z, face = int(pos[0]), int(pos[1]), p.get("face")
        gf, gs = _gate_of(p)
        dtxid = prop_txids.get(j) if p.get("dialogue") else None   # a readable prop -> a tag-3 WindowSync
        name = p.get("prop")
        if name is not None and _prop_archetypes.is_composite(name):
            parts = _prop_archetypes.resolve_composite(name)
        elif name is not None:
            mid, pose = _prop_archetypes.resolve(name)
            if p.get("pose") is not None:
                pose = _resolve_prop_pose(mid, p["pose"])
            parts = [(mid, pose, 0, 0)]
        else:
            mid = resolve_npc_model(p.get("model"))
            parts = [(mid, _resolve_prop_pose(mid, p.get("pose")), 0, 0)]
        for pi, (mid, pose, dx, dz) in enumerate(parts):     # the dialogue rides the ANCHOR part (pi == 0) only
            # a verbatim fork casts no kit shadow ops; with its donor MCF, a part stock disables is switched off
            eb = _prop.inject_prop(eb, x + dx, z + dz, model=mid, pose=pose, face=face,
                                   dialogue_text_id=(dtxid if pi == 0 else None),
                                   gate_flag=gf, gate_require_set=gs, reserve_party_band=True,
                                   collision=bool(p.get("collision", True)),
                                   shadow=(_shadow.set_piece_value(p.get("shadow"), mid) if mcf else None),
                                   mcf=mcf)
    return eb


def _inject_verbatim_gateways(project: FieldProject, eb: bytes, *, warnings) -> bytes:
    """Inject each authored ``[[gateway]]`` (a new exit/door) into a VERBATIM fork, seated BELOW the
    donor's party-character band (:func:`ff9mapkit.content.gateway.inject_gateway` with
    ``reserve_party_band``). Adds a brand-new region the donor didn't have -- the kit authors the whole
    warp logic, so there is no #14-style entanglement. Useful for stitching custom content into a forked
    base-game field (a door from a real room into your own field). ``gate_flag`` / ``set_scenario`` /
    ``set_flags`` / ``later`` work as on the synthesize path. Returns the new bytes."""
    gateways = project.raw.get("gateway", []) or []
    if not gateways:
        return eb
    names = _story_names(project)
    for gw in gateways:
        zone = gw["zone"]
        if len(zone) == 4:
            zone = _gw.quad_zone(zone)
        if gw.get("ate"):                               # a forced-ATE warp-in, seated below the party band
            eb = _cutscene.inject_forced_ate(eb, [tuple(p) for p in zone], int(gw["to"]),
                                             mode=int(gw.get("ate_mode", _cutscene.ATE_DEFAULT_MODE)),
                                             reserve_party_band=True)
            continue
        gf, gs = _gate_of(gw)
        eb = _gw.inject_gateway(eb, int(gw["to"]), entrance=int(gw.get("entrance", 0)),
                                zone=[tuple(p) for p in zone], gate_flag=gf, gate_require_set=gs,
                                on_exit_body=_gateway_on_exit_body(gw, names), reserve_party_band=True,
                                later=_gateway_later(gw), to_gate=_gateway_to_gate(gw))
    return eb


def compose_verbatim_eb(project: FieldProject, *, langs=None, warnings=None, lang: str = "us"):
    """The verbatim fork's ``.eb`` exactly as the ``[[logic_edit]]`` applier sees it: the donor bytes with the
    ``[verbatim_eb] retarget`` Field-remap (``verbatim.verbatim_eb``) + the field-load inserts
    (``[startup]`` / ``[party]`` / ``[field] walkmesh_tri_toggles`` / ``[[on_entry]]``) applied, but BEFORE the
    in-place ``[[logic_edit]]`` pass. Returns ``(eb_bytes, oe_suffix_by_lang)`` -- ``(None, {})`` for a
    non-verbatim project. This is the SINGLE source of truth shared by :func:`build_field`,
    :func:`_validate_logic_edits`, and the Workspace edit panel, so logic-edit discovery, the GUI dry-run,
    Check, and the build all agree on one byte stream (else a ``field`` warp's ``old`` or a flag/item ``nth``
    drifts between the donor and what the build actually edits). ``lang`` picks which language's donor is
    composed -- the bytecode is per-language (``content.verbatim``); Check and the edit panel read ``us``, and
    the build composes every language it ships (:func:`_verbatim_ebs_by_lang`)."""
    from .content import verbatim as _verbatim
    eb = _verbatim.verbatim_eb(project, lang)
    if eb is None:
        return None, {}
    warnings = warnings if warnings is not None else []
    langs = langs or LANGS
    eb = _field_load_inject("[startup]", project.name, lambda: _apply_startup(project, eb))
    eb = _field_load_inject("[party]", project.name, lambda: _apply_party(project, eb, warnings=warnings))
    eb = _field_load_inject("[field] walkmesh_tri_toggles", project.name,
                            lambda: _apply_walkmesh_hotfix(project, eb))
    oe_msg_txids, oe_suffix = _verbatim_on_entry_messages(project, langs)
    eb = _field_load_inject("[[on_entry]]", project.name,
                            lambda: _apply_on_entry(project, eb, oe_msg_txids,
                                                    _FlagAlloc.for_project(project),
                                                    warnings=warnings))
    eb = _field_load_inject("[[sps]]", project.name,
                            lambda: _apply_sps_triggers(project, eb, warnings=warnings))
    # [deathrules] on_defeat: the wipe-warp check into the donor's EXISTING tag-10 (the verbatim twin of
    # the synthesize path's add_reinit prologue) -- covers the donor's native random battles.
    eb = _field_load_inject("[deathrules] on_defeat", project.name, lambda: _apply_wipe_warp(project, eb))
    return eb, oe_suffix


class _VerbatimComposed(NamedTuple):
    """One language's composed verbatim ``.eb`` + the per-language text riding with it
    (:func:`_compose_verbatim_build`)."""
    eb: bytes
    edits: list                  # the [[logic_edit]]s applied (incl. [chocobo]'s); their dialogue rewrites run per lang
    menu_row_plan: list          # [[logic_add]] menu_row .mes row splices, planned from THIS language's bytes
    suffix: dict                 # lang -> the appended .mes lines (on_entry, logic_add, npc, event, chest, ...)
    edit_footprint: tuple = ()   # where the [[logic_edit]]/[[logic_add]]s landed (:func:`_edit_footprint`)


def _func_or_none(script, entry: int, tag: int):
    """``script``'s function ``(entry, tag)``, or ``None`` when the slot is out of range, empty, or lacks it."""
    if not (0 <= entry < script.entry_count):
        return None
    e = script.entry(entry)
    return None if e.empty else e.func_by_tag(tag)


def _edit_footprint(before: bytes, after: bytes, edits) -> tuple:
    """Where authored ``[[logic_edit]]``/``[[logic_add]]``s land, structurally: for each function they address
    ``(entry, tag)``, its SHAPE before the edits (op + length of every instruction) and the ordinals of the
    instructions the ``[[logic_edit]]`` pass rewrote (``before`` -> ``after``). An edit is located by op + old
    value (+ ``nth``) inside its function, and an add by an op ordinal or a switch, so on a language whose
    function differs either could land on a DIFFERENT instruction that happens to match -- two languages with
    equal footprints took the same edits at the same instructions. Operand VALUES may still differ (window
    geometry, pacing constants): that is the per-language logic the fork carries. ``()`` when nothing is
    addressed."""
    keys = sorted({(e["entry"], e["tag"]) for e in edits if isinstance(e, dict)
                   and isinstance(e.get("entry"), int) and isinstance(e.get("tag"), int)})
    if not keys:
        return ()
    b, a = EbScript.from_bytes(before), EbScript.from_bytes(after)
    out = []
    for key in keys:
        fb, fa = _func_or_none(b, *key), _func_or_none(a, *key)
        if fb is None or fa is None:
            out.append((key, None))
            continue
        ib, ia = list(b.instrs(fb)), list(a.instrs(fa))
        shape = tuple((i.op, i.length) for i in ib)
        changed = tuple(k for k, (x, y) in enumerate(zip(ib, ia))
                        if before[x.off:x.end] != after[y.off:y.end])
        out.append((key, (shape, changed, len(ia))))
    return tuple(out)


def _compose_verbatim_build(project: FieldProject, langs, warnings: list, lang: str = "us"):
    """``lang``'s whole verbatim ``.eb`` exactly as :func:`build_field` ships it -- :func:`compose_verbatim_eb`
    (that language's donor + the retarget + the field-load inserts), then ``[music]``, ``[chocobo]`` /
    ``[[logic_edit]]``, ``[[logic_add]]`` and the additive ``[[npc]]``/``[[prop]]``/``[[gateway]]``/``[[event]]``/
    ``[[chest]]``/``[cutscene]`` seatings, each re-linted (a broken pass raises :class:`BuildError`). Every pass
    self-locates on the bytes it is handed, so the same authored blocks compose onto each language's own
    layout. The appended-text plans depend only on the project + ``langs`` (never the bytes), so every
    language's ``.eb`` resolves into the same txids. ``None`` for a non-verbatim project."""
    verbatim_bytes, oe_suffix = compose_verbatim_eb(project, langs=langs, warnings=warnings, lang=lang)
    if verbatim_bytes is None:
        return None
    verbatim_edits = project.logic_edits()
    la_suffix: dict = {}                                        # [[logic_add]] show_line / message lines (per lang)
    npc_suffix: dict = {}                                       # [[npc]] talk lines added to a verbatim fork (per lang)
    event_suffix: dict = {}                                     # [[event]] message lines added to a verbatim fork (per lang)
    chest_suffix: dict = {}                                     # [[chest]] Received-X lines added to a verbatim fork (per lang)
    choice_suffix: dict = {}                                    # [[npc]]-attached [[choice]] prompt/reply lines (per lang)
    prop_suffix: dict = {}                                      # readable [[prop]] dialogue lines (per lang)
    cutscene_suffix: dict = {}                                  # multi-actor [cutscene] conductor say lines (per lang)
    _verbatim_npc_slots: dict = {}                              # injected NPC name -> below-band uid (for the conductor)
    menu_row_plan: list = []                                    # [[logic_add]] menu_row .mes row splices (per lang)
    # [music] song -- REPLACE the donor's field BGM in place (a length-preserving operand swap), so a fork can
    # re-score its room. Unlike the synthesize path (which APPENDS a play), a verbatim fork already carries the
    # donor's RunSoundCode(0, song) in Main_Init (+ any tag-10 resume), so we OVERWRITE it -- the new track
    # replaces, never stacks. Runs first (pristine donor bytes); same eblint gate as the additive blocks below.
    _msong = (project.raw.get("music") or {}).get("song")
    if _msong is not None:
        from . import eblint as _eblint
        verbatim_bytes, _n_music, _old_song = _music.replace_field_music(verbatim_bytes, int(_msong))
        if _n_music == 0 and _old_song is None:
            raise BuildError(
                f"[music] song in {project.name}: the donor field has no replaceable field BGM (no immediate "
                f"RunSoundCode(0, song) -- it is silent or sets its BGM by a computed value). On a verbatim "
                f"fork [music] REPLACES the donor's track; to ADD music to a silent room, author a synthesized "
                f"field.")
        _ms_errs = _eblint.errors(_eblint.lint_eb(verbatim_bytes))
        if _ms_errs:
            raise BuildError(f"[music] broke the composed .eb of {project.name}: {[str(e) for e in _ms_errs]}")
    # Phase-2 in-place value edits ([[logic_edit]]): run LAST -- the applier self-locates by entry/tag/op +
    # the old value (re-decoding the FINAL bytes), so the field-load inserts above don't invalidate it. Each
    # edit is length-preserving, so the composed .eb is re-validated by the Phase-3 linter; a broken edit
    # fails the build (BuildError), never ships.
    if project.chocobo():
        # [chocobo] (the Hot & Cold dig prize/timer lane) resolves into expr_literal edits against the
        # CURRENT composed stream and rides the same apply + lint gate as the author's own [[logic_edit]].
        from .content.chocobo import ChocoboError as _ChocoErr
        try:
            verbatim_edits = list(verbatim_edits) + _chocobo_edits(project, verbatim_bytes)
        except _ChocoErr as ex:
            raise BuildError(f"[chocobo] in {project.name}: {ex}")
    _pre_edit = verbatim_bytes                                   # for the per-language landing check (footprint)
    if verbatim_edits:
        from . import eblint as _eblint
        from . import logic_edit as _logic_edit
        try:
            verbatim_bytes = _logic_edit.apply_logic_edits(verbatim_bytes, verbatim_edits)
        except _logic_edit.LogicEditError as ex:     # match Check: a clean failure, not a raw traceback
            raise BuildError(f"[[logic_edit]] in {project.name}: {ex}")
        _le_errs = _eblint.errors(_eblint.lint_eb(verbatim_bytes))
        if _le_errs:
            raise BuildError(f"[[logic_edit]] broke the composed .eb of {project.name}: "
                             f"{[str(e) for e in _le_errs]}")
    # Phase-4a length-changing ADDITIONS ([[logic_add]]): a guarded PREPEND of an effect into a routine,
    # AFTER the value edits (so the edits' donor-based coordinates aren't shifted by an inserted instr).
    # The only primitive is the always-safe rel_off=0 prepend; the composed .eb is re-linted (a broken
    # add fails the build, never ships). Guard params (member window + the project's authored flags) match
    # Check exactly via _logic_guard_params, so an add that passes Check builds (and vice-versa).
    verbatim_adds = project.logic_adds()
    edit_footprint = _edit_footprint(_pre_edit, verbatim_bytes, list(verbatim_edits) + list(verbatim_adds or []))
    if verbatim_adds:
        from . import eblint as _eblint
        from . import logic_add as _logic_add
        try:
            # a show_line / message add gets a txid above the donor `.mes` + the [[on_entry]] block; its
            # appended line ships in la_suffix below, and the inserted WindowSync resolves into it.
            _la_txids, la_suffix = _logic_add_message_plan(project, langs)
            # a menu_row's .mes row-label splice (leg C) -- planned from the PRE-add bytes (so its row index
            # matches the dispatch arm) and applied to each language's donor body in the text loop below.
            menu_row_plan = _logic_add.menu_row_text_plan(verbatim_bytes, verbatim_adds)
            verbatim_bytes = _logic_add.apply_logic_adds(verbatim_bytes, verbatim_adds, message_txids=_la_txids,
                                                        warnings=warnings, **_logic_guard_params(project))
        except _logic_add.LogicAddError as ex:       # match Check: a clean failure, not a raw traceback
            raise BuildError(f"[[logic_add]] in {project.name}: {ex}")
        _la_errs = _eblint.errors(_eblint.lint_eb(verbatim_bytes))
        if _la_errs:
            raise BuildError(f"[[logic_add]] broke the composed .eb of {project.name}: "
                             f"{[str(e) for e in _la_errs]}")
    # [[npc]] -- add NEW self-contained NPCs to the verbatim fork. Runs LAST (after [[logic_edit]]/
    # [[logic_add]], which locate by donor slot/entry index) so those passes see the donor's original
    # layout; the band-aware insert then shifts the 9 character slots up one + remaps refs. Talk text
    # rides the appended-.mes channel (above the on_entry/logic_add blocks). The composed .eb is re-linted
    # (a broken insertion fails the build, never ships).
    if project.raw.get("npc"):
        from . import eblint as _eblint
        _npc_txids, npc_suffix = _verbatim_npc_messages(project, langs)
        _choice_txids, choice_suffix = _verbatim_choice_messages(project, langs)   # NPC [[choice]] menu text
        verbatim_bytes, _verbatim_npc_slots = _inject_verbatim_npcs(
            project, verbatim_bytes, _npc_txids, choice_txids=_choice_txids, warnings=warnings)
        _npc_errs = _eblint.errors(_eblint.lint_eb(verbatim_bytes))
        if _npc_errs:
            raise BuildError(f"[[npc]] broke the composed .eb of {project.name}: "
                             f"{[str(e) for e in _npc_errs]}")
    # [[prop]] -- add NEW static set-dressing (chest/barrel/sign models) to the verbatim fork (object
    # entries below the band, like [[npc]] but no talk/turn). The visible half of a real chest. A prop
    # with `dialogue` is READABLE (a tag-3 WindowSync into the appended-.mes channel).
    if project.raw.get("prop"):
        from . import eblint as _eblint
        _prop_txids, prop_suffix = _verbatim_prop_messages(project, langs)
        verbatim_bytes = _inject_verbatim_props(project, verbatim_bytes, _prop_txids, warnings=warnings)
        _pr_errs = _eblint.errors(_eblint.lint_eb(verbatim_bytes))
        if _pr_errs:
            raise BuildError(f"[[prop]] broke the composed .eb of {project.name}: "
                             f"{[str(e) for e in _pr_errs]}")
    # [[gateway]] -- add NEW exits/doors to the verbatim fork (same below-band seating as [[npc]]).
    if project.raw.get("gateway"):
        from . import eblint as _eblint
        verbatim_bytes = _inject_verbatim_gateways(project, verbatim_bytes, warnings=warnings)
        _gw_errs = _eblint.errors(_eblint.lint_eb(verbatim_bytes))
        if _gw_errs:
            raise BuildError(f"[[gateway]] broke the composed .eb of {project.name}: "
                             f"{[str(e) for e in _gw_errs]}")
    # [[event]] -- add NEW chests / gil / story-flag triggers to the verbatim fork (region entries below
    # the band; message text via the appended-.mes channel, above the npc block).
    if project.raw.get("event"):
        from . import eblint as _eblint
        _ev_txids, event_suffix = _verbatim_event_messages(project, langs)
        verbatim_bytes = _inject_verbatim_events(project, verbatim_bytes, _ev_txids, warnings=warnings)
        _ev_errs = _eblint.errors(_eblint.lint_eb(verbatim_bytes))
        if _ev_errs:
            raise BuildError(f"[[event]] broke the composed .eb of {project.name}: "
                             f"{[str(e) for e in _ev_errs]}")
    # [[chest]] -- add NEW openable, savable treasure chests (one object per chest: flag-gated open/closed
    # pose Init + a press-to-open handler that animates the lid, gives item/gil, and latches a save flag).
    if project.raw.get("chest"):
        from . import eblint as _eblint
        _ch_txids, chest_suffix = _verbatim_chest_messages(project, langs)
        verbatim_bytes = _inject_chests(project, verbatim_bytes, _ch_txids,
                                        reserve_party_band=True, warnings=warnings,
                                        mcf=bool(project.field.get("mapconfig")))
        _ch_errs = _eblint.errors(_eblint.lint_eb(verbatim_bytes))
        if _ch_errs:
            raise BuildError(f"[[chest]] broke the composed .eb of {project.name}: "
                             f"{[str(e) for e in _ch_errs]}")
    # [cutscene] -- a MULTI-ACTOR conductor (one director code entry below the band) that drives the additive
    # [[npc]] actors (by their below-band uids in _verbatim_npc_slots) + the player (250). Injected LAST so the
    # actor uids are settled; say lines ride the appended-.mes channel (the topmost block). say/turn/anim are
    # wired -- walk is deferred on verbatim (skipped with a warning). (project-ff9-cutscene-multiactor)
    if _verbatim_conductor_block(project) is not None:
        from . import eblint as _eblint
        _cs_txids, cutscene_suffix = _verbatim_cutscene_messages(project, langs)
        verbatim_bytes = _inject_verbatim_conductor(project, verbatim_bytes, _verbatim_npc_slots,
                                                    _cs_txids, warnings=warnings)
        _cs_errs = _eblint.errors(_eblint.lint_eb(verbatim_bytes))
        if _cs_errs:
            raise BuildError(f"[cutscene] conductor broke the composed .eb of {project.name}: "
                             f"{[str(e) for e in _cs_errs]}")
    suffix = {L: (oe_suffix.get(L, "") + la_suffix.get(L, "")   # appended [[on_entry]]/[[logic_add]]
                  + npc_suffix.get(L, "")                       # + [[npc]] talk lines
                  + event_suffix.get(L, "")                     # + [[event]] message lines
                  + chest_suffix.get(L, "")                     # + [[chest]] Received-X lines
                  + choice_suffix.get(L, "")                    # + NPC [[choice]] prompt/reply lines
                  + prop_suffix.get(L, "")                      # + readable [[prop]] dialogue lines
                  + cutscene_suffix.get(L, ""))                 # + multi-actor [cutscene] say lines
              for L in langs}
    return _VerbatimComposed(verbatim_bytes, list(verbatim_edits), menu_row_plan, suffix, edit_footprint)


def _verbatim_ebs_by_lang(project: FieldProject, langs, warnings: list) -> dict:
    """``{lang: _VerbatimComposed}`` for every language the build ships -- ``{}`` for a non-verbatim project.

    The bytecode is NOT language-identical (dialogue-window operands, text pacing and voice sound ids differ;
    some fields even differ in length -- ``content.verbatim``), so each language composes onto its OWN donor.
    ``us`` composes first and raises like any build step; its warnings are the build's. Another language
    falls back to the ``us`` composition, with a warning, when (a) the fork carries no donor for it (an
    older import, or the install lacked it), (b) composing onto its donor failed -- e.g. a ``[[logic_edit]]``
    whose ``old`` value differs in that language -- or (c) an authored edit/add would land on a different
    instruction than it does in ``us`` (:func:`_edit_footprint`: the function it addresses differs there, so a
    same-valued instruction elsewhere could be patched silently). Every fallback ships what every language
    shipped before, and the build says which languages did. A donor byte-identical to ``us`` reuses the ``us``
    composition."""
    from .content import verbatim as _verbatim
    base = _compose_verbatim_build(project, langs, warnings)
    if base is None:
        return {}
    us_donor = _verbatim.verbatim_eb(project)
    by_lang: dict = {}
    absent: list = []
    failed: list = []
    for lang in langs:
        if lang == _verbatim.BASE_LANG:
            by_lang[lang] = base
            continue
        if not _verbatim.has_lang_donor(project, lang):
            absent.append(lang)
            by_lang[lang] = base
            continue
        if _verbatim.verbatim_eb(project, lang) == us_donor:
            by_lang[lang] = base
            continue
        lang_warnings: list = []
        try:
            comp = _compose_verbatim_build(project, langs, lang_warnings, lang=lang)
        except Exception as ex:          # any pass: the fallback is exactly what this language shipped before
            failed.append(f"{lang} ({type(ex).__name__}: {ex})")
            by_lang[lang] = base
            continue
        if comp.edit_footprint != base.edit_footprint:
            # an edit located on this language's own bytes landed somewhere else than on us's (its function
            # differs here) -- a silent mis-patch unless refused
            us_fp, lang_fp = dict(base.edit_footprint), dict(comp.edit_footprint)
            where = ", ".join(f"entry {e} tag {t}" for (e, t) in sorted(set(us_fp) | set(lang_fp))
                              if us_fp.get((e, t)) != lang_fp.get((e, t)))
            failed.append(f"{lang} (the [[logic_edit]]/[[logic_add]] in {where} would not land on the same "
                          f"instruction as in us: that function differs in {lang}'s donor)")
            by_lang[lang] = base
            continue
        by_lang[lang] = comp
        warnings.extend([w for w in dict.fromkeys(lang_warnings) if w not in warnings])
    if absent:
        bin_rel = project.raw["verbatim_eb"]["bin"]
        warnings.append(
            f"verbatim fork {project.name}: no {', '.join(absent)} donor .eb beside {bin_rel} -- "
            f"{'that language ships' if len(absent) == 1 else 'those languages ship'} the us donor's logic "
            "(its dialogue-window geometry, text pacing and voice ids; the bytecode is per-language). Re-import "
            "the fork, or `ff9mapkit fetch-assets --force` a campaign, to carry each language's own .eb.")
    if failed:
        warnings.append(
            f"verbatim fork {project.name}: composing onto the per-language donor failed for "
            f"{'; '.join(failed)} -- shipped the us composition there instead (the edits land, but on the us "
            "donor's logic). Check that each authored edit also matches that language's .eb (`ff9mapkit "
            "disasm` on its donor).")
    return by_lang


def build_script(project: FieldProject, lang: str, dialogue_txids: dict,
                 control_value: int = -1, event_txids: dict | None = None,
                 cutscene_txids: list | None = None, walkmesh=None,
                 choice_txids: dict | None = None, on_entry_txids: dict | None = None,
                 ate_txids: dict | None = None, chest_txids: dict | None = None,
                 gateway_txids: dict | None = None, coop_txids: dict | None = None,
                 savepoint_txids: dict | None = None, behavior_txids: dict | None = None,
                 numinput_txids: dict | None = None, warnings: list | None = None) -> bytes:
    """Build one language's .eb by applying the project's content to the blank field. ``warnings``
    (optional, the ``compose_verbatim_eb`` convention) collects non-fatal build findings -- e.g. a
    requested ``entry_settle`` that could not be inserted."""
    _auto = _FlagAlloc.for_project(project)
    # THE COUNTDOWN EXIT LAW: a field whose [behavior] arms `timer =` (every [siege]) must DISARM
    # the countdown HUD on every transition this build compiles. ShowTimer/RunTimer write the
    # SAVE-PERSISTED `_ff9.timerDisplay/timerControl` mirrors and the engine re-stamps TimerUI from
    # them on EVERY map load (EventEngine.StartEvents) -- an exit without the disarm carries the
    # clock onto the overworld and every later field (the fort-condor bench leak). Battle is exempt
    # BY DESIGN: real battle AI reads the clock (B_SYSVAR[17], the clock-coupled battle law) and
    # Main_Reinit returns to this same field. b"" on a no-timer field = byte-identical builds.
    from .content import behavior as _behavior
    _timer_disarm = (_behavior.TIMER_DISARM
                     if (_behaviortoml.table(project.raw) or {}).get("timer") is not None else b"")
    event_txids = event_txids or {}
    cutscene_txids = cutscene_txids or []
    choice_txids = choice_txids or {}
    gateway_txids = gateway_txids or {}
    on_entry_txids = on_entry_txids or {}
    ate_txids = ate_txids or {}
    chest_txids = chest_txids or {}
    coop_txids = coop_txids or {}
    savepoint_txids = savepoint_txids or {}
    numinput_txids = numinput_txids or {}
    # a choice attached to an NPC (choice.npc == npc.name) replaces that NPC's talk with a branch.
    choice_by_npc = {ch["npc"]: (c, ch) for c, ch in enumerate(project.raw.get("choice", []))
                     if "npc" in ch}
    # a [[bed]] offered by an NPC (bed.npc == npc.name) replaces that NPC's talk with the rest offer.
    bed_by_npc = {bd["npc"]: (k, bd) for k, bd in enumerate(project.raw.get("bed", []) or [])
                  if isinstance(bd, dict) and bd.get("npc")}

    def _bed_parts(k: int, bd: dict):
        """``(prompt_txid, no_gil_txid, gate)`` for bed ``k``, or None when its question was not collected
        (build_script called without the text dicts): a bed never opens a window the .mes does not carry."""
        tx = {key[2]: t for key, t in numinput_txids.items()
              if len(key) == 3 and key[0] == "bed" and key[1] == k}
        if "prompt" not in tx:
            return None
        gf, gs = _gate_of(bd)
        return tx["prompt"], tx.get("no_gil"), ((gf, gs) if gf is not None else None)
    # THE AMBIENT CLEAR (content.ambient), FIRST: the blank's provenance patch dropped stock's report/clear tail
    # with its window, so an arriving Byte[13]/[14] 2 (ambient still playing) became a 9 and stayed. Restore the
    # clear, without the window, before `set MAP159 = 1` -- every later pass anchors by pattern after it. Called
    # through the module attribute (a test patches it there).
    eb = _ambient.restore_clear(_data.blank_field_bytes(lang))
    # movement control-direction first (shift-free, before any appends that move bytecode)
    if control_value != -1:
        eb = _movement.set_control_direction(eb, control_value)
    # story-state presets ([startup]): assert the beat the forked field represents (ScenarioCounter +
    # gEventGlobal story bits), prepended to Main_Init so every gate evaluated afterwards sees the
    # asserted state. Absent -> no injection, so the build is byte-identical to before.
    # [[mechanism]] (content.mechanism): the end state of every lever / lamp / bell, REPLAYED on entry -- the scene and
    # walkmesh load with every overlay visible and every triangle open, so the replay hides and closes what its flag
    # says. Prepended here, BEFORE [startup] in build order: a later offset-0 prepend runs first, so the replay reads
    # the flag AFTER [startup] presets it. Absent -> byte-identical.
    _mechs = resolve_mechanisms(project, walkmesh) if project.raw.get("mechanism") else []
    if _mechs:
        from .eb import edit as _mech_edit
        eb = _mech_edit.insert_in_function(eb, 0, 0, 0, b"".join(_mechanism.replay_block(m) for m in _mechs))
    _mech_bodies = {m.name: _mechanism.fire_body(m) for m in _mechs}
    # [[tile_animation]] (content.tile_animation): a flag, a fire -- started here and again after a battle, whose return
    # rebuilds the scene without running Main_Init. Absent -> byte-identical.
    _tile_starts = b"".join(_t.ops(_ta) for _t, _ta, _tb in tile_animation_layout(project))
    if _tile_starts:
        from .eb import edit as _tile_edit
        eb = _tile_edit.insert_in_function(eb, 0, 0, 0, _tile_starts)
    eb = _apply_shut_in(project, eb)                        # runs after [startup]: a scene may wait for what that sets
    eb = _apply_startup(project, eb)
    # party membership ([party]): add/remove existing playable characters at field load (B_PARTYADD /
    # RemoveParty), prepended to Main_Init. Decoupled from [startup] (party state, not story flags). A
    # synthesized field's Main_Init never rebuilds the roster, so no wipe warning is needed here.
    eb = _apply_party(project, eb)
    # walkmesh engine-hotfix ([field] walkmesh_tri_toggles): reproduce a load-time BGI_triSetActive the engine
    # would apply by real fldMapNo but skips on a custom id (e.g. Gulug's broken-wall block). Prepended to
    # Main_Init; absent -> byte-identical.
    eb = _apply_walkmesh_hotfix(project, eb)
    # [[numeric_input]] steppers (the Treno-bid substrate, content.numinput): each block seats its own
    # parked code entry FIRST -- appends only, so the slot is fixed before any NPC/region injection --
    # and a [[choice]] option's `input = "<name>"` dispatches it by that slot. Absent -> byte-identical.
    input_slots: dict = {}
    input_specs: dict = {}
    qte_slots: dict = {}
    if project.raw.get("numeric_input") or project.raw.get("qte"):
        from .eb import edit as _ni_edit
        for _ii, _blk in enumerate(project.raw.get("numeric_input", []) or []):
            _sp = _numinput.from_raw(_blk, _ii)           # validate() already vetted; raises on a raw build
            _tx = {k[1]: t for k, t in numinput_txids.items()
                   if len(k) == 2 and k[0] == _ii}
            eb, _slot = _object.seat_entry(eb, _numinput.entry_bytes(_sp, _tx))
            eb = _ni_edit.activate_block(eb, opcodes.init_code(_slot, 0))
            input_slots[_sp.name] = _slot
            input_specs[_sp.name] = _sp                   # recall rows need the result var
        for _qi, _blk in enumerate(project.raw.get("qte", []) or []):
            _qs = _qte.from_raw(_blk, _qi)
            _tx = {k[2]: t for k, t in numinput_txids.items()
                   if len(k) == 3 and k[0] == "qte" and k[1] == _qi}
            eb, _slot = _object.seat_entry(eb, _qte.entry_bytes(_qs, _tx))
            eb = _ni_edit.activate_block(eb, opcodes.init_code(_slot, 0))
            qte_slots[_qs.name] = _slot
    # [[gauge]] tile bars: ONE looping daemon entry for all gauges (the behavior-ticker shape),
    # seated with loc=2 (stock field 64's `allocate 2` -- Instance.Byte shade + phase counter) and
    # armed from the activate block. The anim/overlay ids come from gauge_layout -- the SAME
    # authority the scene emitter used, so the .bgx blocks and the daemon cannot drift.
    if project.raw.get("gauge"):
        from .eb import edit as _g_edit
        _g_resolved, _g_donor = gauge_layout(project)
        eb, _g_slot = _object.seat_entry(eb, _gauge.entry_bytes(_g_resolved), loc=_gauge.LOC_BYTES)
        eb = _g_edit.activate_block(eb, opcodes.init_code(_g_slot, 0))
    # scene is optional in the form (blank = no random battles): an [encounter] with no scene is inert
    # (nothing to fire / no BGM / no reinit), so gate on the scene actually being present.
    has_encounter = _encounter_armed(project.raw)

    # larger-than-screen scrolling: enable the field's camera services (Active flag) so the engine's
    # 3D scroll follows the player. The wide Range + scroll Viewport come from the camera/scene.
    _cfgs = camera_cfgs(project)
    sc = _cfgs[0].get("scroll", {}) if _cfgs else {}
    if sc.get("enabled"):
        eb = _camera.enable_camera_services(eb, frame_count=int(sc.get("frame_count", 0)),
                                            scroll_type=int(sc.get("scroll_type", 0)))

    # PLURAL [[cutscene]] (the story-event DISPATCH, #13): several scenes per field, each gated to its own
    # beat -- normalized to a list (the legacy [cutscene] singleton = the one-block case, byte-identical).
    # ONE actor mechanism (#13 v3): a scene with a cast (`actors = [...]`) is a CONDUCTOR -- a central
    # director code entry that drives every cast member by uid (the old single-actor loop-splice flavor is
    # REMOVED; a one-name cast expresses it through the conductor). A castless scene is narration.
    # cutscene_txids is FLAT in block-then-step order (build_field registers say lines the same way), so each
    # block consumes its own SLICE. Auto once-flags are per-block (the cutscene auto band +k / MAP 80+k; campaign k>0 needs an
    # explicit flag). Validate enforces the dispatch rule (pairwise-distinct gates).
    cs_blocks = _cutscene.blocks(project.raw.get("cutscene"))
    _after_battle_rearm = b""                             # InitCodes for [[cutscene]] after_battle (Main_Reinit)
    _cs_slices, _cs_off = [], 0
    for _b in cs_blocks:
        _n_say = len(_cutscene.text_steps(_b.get("steps")))
        _cs_slices.append(cutscene_txids[_cs_off:_cs_off + _n_say])
        _cs_off += _n_say

    def _cs_ate(cs):
        # compulsory / auto-advance ATE styling (the forced flavor, e.g. field 956 / the grey mode-6 fields):
        # bracket the body ATE(mode)..ATE(0) + caption its windows winATE. `ate=true` -> mode 6; `ate_mode`
        # overrides. See content/cutscene.py + docs/ATE_SYSTEM.md Flavor A.
        mode = (int(cs.get("ate_mode", _cutscene.ATE_DEFAULT_MODE)) if cs.get("ate") else None)
        return mode, (_cutscene.ATE_CAPTION_FLAG if mode is not None else 128)

    # TALK-STARTED scenes: each NPC whose talk starts one gets the arm at the head of its talk function (one
    # preempt per scene, author order: the first scene WAITING wins the talk); the conductor below waits on the
    # same bit pair (triggered_scenes owns the numbering).
    _talk = triggered_scenes(cs_blocks)
    _talk_bits = {k: bits for k, _trig, bits in _talk}
    _talk_preempts: dict = {}
    for k, trig, bits in _talk:
        if "npc" in trig:
            _talk_preempts[trig["npc"]] = _talk_preempts.get(trig["npc"], b"") + _conductor.talk_preempt(
                *bits, lock_menu=bool(cs_blocks[k].get("lock_menu")))
    for k, trig, bits in _talk:                            # a ZONE trigger: its own region arms the scene
        if "zone" in trig:
            eb = _conductor.inject_zone_trigger(eb, trig["zone"], bits, press=(trig.get("on") == "press"),
                                                bubble=bool(trig.get("bubble")),
                                                lock_menu=bool(cs_blocks[k].get("lock_menu")))

    # NPCs (cloned from the player object) first, so their cloned positions are independent.
    gated_npc_slots = {}     # flag index -> [npc entry slots] (for live reveal when an event flips it)
    npc_slots = {}           # npc name -> entry slot (so a [[prop]] can attach_to it)
    held_slots = {}          # npc name -> [held prop entry slots] (a scene's draw / sheathe steps)
    _held_reattach = b""     # AttachObject for every held prop, run again after a battle (stock's Main_Reinit)
    _pooled_bh = _behaviortoml.pooled_npcs(project.raw)   # pooled behavior units: seat DORMANT
    _stock_shadows = _casts_stock_shadows(project, warnings)
    for i, n in enumerate(project.raw.get("npc", [])):
        pos = n["pos"]
        txid = dialogue_txids.get(i, int(n.get("text_id", _text.DEFAULT_BASE_TXID)))
        kwargs = _npc_model_kwargs(n)                     # archetype/model + the anims= override precedence
        # held items resolved EARLY (before injecting the NPC): each held prop's (model, bone, held pose)
        # AND the HOLDER's own holding pose, from HELD_POSES per (this holder's model, prop). We re-pose
        # the holder to hold -- else it idles and the prop looks wrong (a sword held backwards). A pairing
        # not in the catalog falls back to bone 11 + the prop's resting pose with no holder re-pose.
        carrier_model = kwargs.get("model")
        _holds = n.get("holds")
        _holds = _holds if isinstance(_holds, list) else ([_holds] if _holds is not None else [])
        holds_specs, holder_pose = [], None
        for hv in _holds:
            pmid = _resolve_held_model(hv)
            bp = HELD_POSES.get((carrier_model, pmid))
            hbone, hpose, hcpose = bp if bp else (11, _resolve_prop_pose(pmid, None), None)
            holds_specs.append((pmid, hbone, hpose))
            if holder_pose is None and hcpose:
                holder_pose = hcpose
        if holder_pose and not n.get("anims") and not n.get("sheathed") and isinstance(kwargs.get("anims"), dict):
            kwargs["anims"] = {**kwargs["anims"], "stand": holder_pose}   # pose the holder to hold
        gf, gs = _gate_of(n)
        smin, smax = _scenario_window_of(n)
        slot = EbScript.from_bytes(eb).first_free_slot()
        # a dialogue choice on this NPC: talk -> menu -> branch (replaces the plain WindowSync)
        sb = None
        if n.get("name") in choice_by_npc:
            c, ch = choice_by_npc[n["name"]]
            sb = _menu_body(project, ch, choice_txids.get(c, {}), who=f"[[choice]] npc={n.get('name')!r}",
                            input_slots=input_slots, input_specs=input_specs, qte_slots=qte_slots,
                            pre_warp=_timer_disarm, mechanisms=_mech_bodies) + opcodes.RETURN
        elif n.get("opens_shop") is not None:
            # a shopkeeper: talk -> (optional greeting window ->) open the shop (Menu(2, id)). The greeting
            # is this NPC's own `dialogue` line (txid assigned above); no dialogue -> straight to the shop.
            sb = _shop.shop_speak_body(int(n["opens_shop"]),
                                       greeting_txid=txid if n.get("dialogue") else None,
                                       lock=n.get("lock", True), lock_menu=bool(n.get("lock_menu")))
        _nw, _nf, _ = _window_attrs(n, None, label=f"[[npc]] {n.get('name') or '#' + str(i)}")
        if sb is None and n.get("name") in bed_by_npc:
            # a bed offered on talk (content.bed): the question, then the rest. While the bed's gate is
            # closed the NPC says its own `dialogue` line instead (or nothing, without one).
            _bk, _bd = bed_by_npc[n["name"]]
            _parts = _bed_parts(_bk, _bd)
            if _parts is not None:
                _closed = (opcodes.window_sync(_nw, _nf, txid)
                           if n.get("dialogue") and _parts[2] is not None else b"")
                sb = _bed.npc_talk_body(_parts[0], price=_bed.price_of(_bd), no_gil_txid=_parts[1],
                                        gate=_parts[2], closed_line=_closed)
        # shadow: an absent key casts the census for ANY model. An [[npc]] does NOT follow STOCK_CASTS the way a
        # [[prop]] does: it always stands on the walkmesh, where stock's objects cast (2141 of 2191), and the
        # models STOCK_CASTS disables are disabled perched, flying, walkmesh-unbound or hidden, not standing.
        # studies/actor-shadow/NPC-STOCK-CASTS.md; pinned by tests/test_shadow_npc_default.py
        if n.get("hidden"):                                # starts out of view (stock's flags 14) until a scene shows it
            kwargs = {**kwargs, "init_tail": bytes(kwargs.get("init_tail") or b"")
                      + opcodes.encode(0x93, _conductor.HIDDEN_FLAGS)}
        eb = _npc.inject_npc(eb, int(pos[0]), int(pos[1]), facing=int(n.get("face") or 0),
                             talk_text_id=txid, slot=slot,
                             gate_flag=gf, gate_require_set=gs, appears_scenario_min=smin,
                             appears_scenario_max=smax, speak_body=sb,
                             boot_spawn=(n.get("name") not in _pooled_bh),
                             talk_window=_nw, talk_flags=_nf, talk_dim=n.get("dim", False),
                             talk_dim_tint=n.get("dim_tint"),
                             talk_lock=n.get("lock", True), talk_lock_menu=bool(n.get("lock_menu")),
                             shadow=n.get("shadow", True), mcf=not _stock_shadows,
                             talk_preempt=_talk_preempts.get(n.get("name"), b""),
                             **kwargs)
        if gf is not None and n.get("name") not in _pooled_bh:
            gated_npc_slots.setdefault(gf, []).append(slot)
        if n.get("name") is not None:
            npc_slots[n["name"]] = slot
        # attach the held prop(s) to this NPC's bone (resolved above, before the holder was injected)
        for pmid, hbone, hpose in holds_specs:
            hslot = EbScript.from_bytes(eb).first_free_slot()
            eb = _prop.inject_prop(eb, int(pos[0]), int(pos[1]), model=pmid, pose=hpose,
                                   slot=hslot, attach_to=slot, bone=hbone, mcf=not _stock_shadows,
                                   hidden=bool(n.get("sheathed")))
            if n.get("name") is not None:
                held_slots.setdefault(n["name"], []).append(hslot)
            # the return from a battle rebuilds the room's objects and loses every attachment: stock attaches
            # again in Main_Reinit (field 554: AttachObject(2, 15, 16), the same call as the sword's Init)
            _held_reattach += opcodes.encode(0x4C, hslot, slot, hbone)

    # props (static set-dressing: SetModel + a fixed pose + EnableHeadFocus(0) -- a non-character object
    # that does NOT turn to face the player, the real FF9 prop recipe). Same gating as an NPC.
    _mo_seats: list = []                               # (prop, model, slot) per seated part -- [[prop]] motion
    for p in project.raw.get("prop", []):
        pos = p["pos"]
        x, z, face = int(pos[0]), int(pos[1]), p.get("face")
        gf, gs = _gate_of(p)
        name = p.get("prop")
        # resolve to a list of (model, pose) PARTS -- a composite is several parts at the same (x, z)
        # (the way shipping fields build e.g. a save point: moogle + book + feather + letter co-located).
        if name is not None and _prop_archetypes.is_composite(name):
            parts = _prop_archetypes.resolve_composite(name)
        elif name is not None:                              # a single named prop archetype (model + pose)
            mid, pose = _prop_archetypes.resolve(name)
            if p.get("pose") is not None:                   # explicit pose still overrides the baked one
                pose = _resolve_prop_pose(mid, p["pose"])
            parts = [(mid, pose, 0, 0)]
        else:                                               # a raw model + optional pose
            mid = resolve_npc_model(p.get("model"))
            parts = [(mid, _resolve_prop_pose(mid, p.get("pose")), 0, 0)]
        at = p.get("attach_to")                             # bind the prop to a named NPC's bone (held item)
        attach_slot = npc_slots.get(at) if at is not None else None
        if at is not None and attach_slot is None:
            raise ValueError(f"[[prop]] attach_to {at!r} is not a defined [[npc]] name")
        bone = int(p.get("bone", 11))
        for mid, pose, dx, dz in parts:                     # a composite may offset a part from the anchor
            slot = EbScript.from_bytes(eb).first_free_slot()
            # the stock shadow, PER PART: an absent key casts only for a model stock lets cast (a composite
            # save point's moogle does, its book does not); inject_prop drops it on a held (attach_to) prop.
            # On an MCF field the MCF casts, and a part that must not gets stock's DisableShadow instead.
            eb = _prop.inject_prop(eb, x + dx, z + dz, model=mid, pose=pose, face=face, slot=slot,
                                   attach_to=attach_slot, bone=bone, gate_flag=gf, gate_require_set=gs,
                                   collision=bool(p.get("collision", True)),
                                   shadow=_shadow.set_piece_value(p.get("shadow"), mid),
                                   mcf=not _stock_shadows)
            _mo_seats.append((p, mid, slot))

    # gateways
    gw_names = _story_names(project)                    # [[flag]] name -> index, for set_flags resolution
    _gw_warn = warnings if warnings is not None else []
    for gi, gw in enumerate(project.raw.get("gateway", [])):
        zone = gw["zone"]
        if len(zone) == 4:
            zone = _gw.quad_zone(zone)
        if gw.get("ate"):                               # a forced-ATE warp-in: grey banner WARNING + title, then warp
            eb = _cutscene.inject_forced_ate(eb, [tuple(p) for p in zone], int(gw["to"]),
                                             mode=int(gw.get("ate_mode", _cutscene.ATE_DEFAULT_MODE)),
                                             title_txid=gateway_txids.get(gi),
                                             pre_warp=_timer_disarm)
            continue
        # a CLOSED exit (blocked / blocked_*): stock Dali's turn-back -- the same region speaks and walks the
        # player back out while it is closed, then warps as usual once it opens (content.gateway)
        blocked_body = b""
        _branches = _gateway_block_branches(gw)
        if _branches:
            _lbl = f"[[gateway]] #{gi}" + (f" {gw['name']!r}" if gw.get("name") else "")
            _back = _gateway_back_point(project, gw, [tuple(p) for p in zone], walkmesh, _gw_warn, _lbl)
            from .content.player import PlayerTagAllocator as _PTA   # (build_script binds _player locally later)
            _tag = _PTA(eb).take("gateway")[0]
            eb = _gw.inject_turn_back(eb, _tag, _back, gateway_txids.get(("blocked", gi)))
            blocked_body = _gw.blocked_prologue(_tag, _branches)
        if str(gw.get("to")).strip().lower() == "worldmap":
            # the WORLDMAP exit: [D8:2 = region key] + the verbatim shared exit
            # cascade (content/worldexit.py) -- the walk-out region returns the
            # player to the world map at the story-correct wldMapNo (default key
            # 62 -> 9009, the all-vehicle superset, in every SC band)
            from .content import worldexit as _wx
            arr = gw.get("arrive")
            body = _wx.worldmap_exit_body(
                region_key=int(gw.get("region_key", _wx.REGION_KEY_RETURN)),
                arrive=(tuple(float(v) for v in arr) if arr else None),
                arrive_face=int(gw.get("arrive_face", 0)),
                on_exit_body=_gateway_on_exit_body(gw, gw_names) + _timer_disarm,
                world=(int(gw["world"]) if gw.get("world") is not None else None))
            eb, _slot = _region.inject_region(eb, [tuple(p) for p in zone], body)
            if blocked_body:
                eb = _region.prepend_range_gate(eb, _slot, blocked_body)
            continue
        gf, gs = _gate_of(gw)
        eb = _gw.inject_gateway(eb, int(gw["to"]), entrance=int(gw.get("entrance", 0)),
                                zone=[tuple(p) for p in zone], gate_flag=gf, gate_require_set=gs,
                                on_exit_body=_gateway_on_exit_body(gw, gw_names) + _timer_disarm,
                                blocked_body=blocked_body, later=_gateway_later(gw), to_gate=_gateway_to_gate(gw))

    # multi-camera switch zones (area model): each zone owns the floor area where its camera is
    # active; crossing into it cuts the active background camera + re-tunes movement for that camera's
    # yaw. Scales to N cameras (flag = current camera index prevents re-fire; non-overlapping zones
    # can't flap). cam_restore is stashed for the after-battle handler's camera restore (below) -- any
    # battle source, [encounter] or [behavior].
    cam_restore = None
    zones = project.raw.get("camera_zone", [])
    if zones:
        cams = resolve_cameras(project)
        cvs = [_movement.control_value_for_angle(cam.yaw_deg(c)) for c in cams]
        zspecs = [(int(z["to_camera"]), [tuple(p) for p in z["zone"][:4]]) for z in zones]
        eb = _camera.inject_camera_zones(eb, zspecs, cvs)
        cam_restore = ({tc for tc, _ in zspecs}, cvs)

    # events: walk-in triggers (message / give item / gil / set flag), optionally once. All N events
    # are armed by ONE shared init entry (so they don't each eat a Main_Init Wait filler).
    events = project.raw.get("event", [])
    if events:
        specs, flag_counter = [], 0
        for j, ev in enumerate(events):
            parts = []
            # see the twin site above: an UNLOCKED unmask of a movement bit carries its own
            # EnableMove (THE CONTROLLER-DEACTIVATION LAW, content/movement.unmask_pad)
            _ev_locked = bool(ev.get("lock", (ev.get("trigger") or "walk") == "action"))
            if "mask_buttons" in ev:                      # partial control: buttons stop arriving FIRST,
                parts.append(_movement.mask_pad(ev["mask_buttons"]))   # before any window (the tutorial idiom)
            gift = _event_item(project, ev, "give_item")  # the twin site: a bare value refuses, never indexed
            item_id = _items.resolve(gift[0]) if gift else None
            if gift:
                parts.append(_event.give_item(item_id, int(gift[1])))
            if "give_folklore" in ev:                     # a Folklore codex discovery (silent key-item grant)
                try:
                    parts.append(_event.give_folklore(ev["give_folklore"], project.raw.get("folklore", [])))
                except (ValueError, TypeError) as e:      # build doesn't run validate -> a clean BuildError
                    raise BuildError(f"field {project.name}: [[event]] give_folklore: {e}")
            take = _event_item(project, ev, "remove_item")   # the symmetric take-item lever (a trade / consume)
            if take:
                parts.append(_event.take_item(take[0], int(take[1])))
            if "gil" in ev:
                parts.append(_event.give_gil(int(ev["gil"])))
            # Apply the EFFECTS (item/gil already above, now the flag) BEFORE the acknowledgement
            # message. An event does NOT lock movement, so the effect must land the instant you trigger
            # it -- not only when you close the window (you could walk off first). "You found X" then
            # reads as an acknowledgement of what already happened (the chest/found-item convention).
            if "set_flag" in ev:
                sf = ev["set_flag"]
                fidx = int(sf[0])
                parts.append(_event.set_flag(fidx, int(sf[1]) if len(sf) > 1 else 1))
                # live reveal: re-init any NPC gated on this flag so it appears/vanishes immediately
                # (its Init re-checks the gate with the flag's new value), not just on field re-entry.
                for npc_slot in gated_npc_slots.get(fidx, []):
                    parts.append(_event.reveal_object(npc_slot))
            if j in event_txids:
                if ev.get("received") and item_id is not None:
                    # the canonical FF9 item-get window (type 7) showing "Received <item>!": set text
                    # slot 0 to the item so the [ITEM=0] tag renders its name, then the window-7 message.
                    parts.append(opcodes.set_text_variable(0, item_id))
                    parts.append(_event.message(event_txids[j], window=7, flags=0))
                else:
                    _w, _f, _uid = _window_attrs(ev, npc_slots, label=f"[[event]] #{j}")
                    parts.append(_event.message(event_txids[j], window=_w, flags=_f, actor_uid=_uid,
                                                dim=ev.get("dim", False),
                                                dim_tint=ev.get("dim_tint")))
            if "unmask_buttons" in ev:                    # ...and re-arrive LAST (after any window)
                parts.append(_movement.unmask_pad(ev["unmask_buttons"], revive=not _ev_locked))
            once_flag = None
            if ev.get("once", True):
                if _auto.base is not None and "flag" not in ev and flag_counter >= _auto.most_events:
                    raise BuildError(
                        f"field {project.name}: more than {_auto.most_events} auto-flagged 'once' events overflow the "
                        f"{_auto.width * len(_auto.starts)} story flags of this campaign member -- "
                        f"{_MORE_FLAGS}, set an explicit flag = N on some events, or split the "
                        f"field. (Auto event flags would alias the choice sub-band, or in a small "
                        f"block the NEXT MEMBER's -> save corruption.)")
                once_flag = int(ev["flag"]) if "flag" in ev else _auto.event(flag_counter)
                flag_counter += 1
            gf, gs = _gate_of(ev)
            # chest space-check: skip the reward (and don't set the once-flag) if the bag is full
            space_item = item_id if ev.get("require_space") and item_id is not None else None
            _act = (ev.get("trigger") or "walk") == "action"
            specs.append({"zone": [tuple(p) for p in ev["zone"][:4]],
                          "body": b"".join(parts), "once_flag": once_flag,
                          "requires_flag": gf, "requires_set": gs, "space_item": space_item,
                          "space_count": _event_item_count(ev),
                          "action": _act,
                          # stock's law: a press body ALWAYS locks (1,108/1,108 talk handlers); a
                          # tread body's default stays free (the toast idiom = stock's passive
                          # banners). `lock` overrides; a locked tread delegates via the player entry.
                          "lock": bool(ev.get("lock", _act)),
                          "lock_menu": bool(ev.get("lock_menu")),
                          "bubble": bool(ev.get("bubble"))})
        eb = _event.inject_events(eb, specs)
    # [[mechanism]] press zones: a locked PRESS region per lever (a `once` lever's zone retires once its flag is set)
    _mech_specs = [sp for sp in (_mechanism.trigger_spec(m) for m in _mechs) if sp]
    if _mech_specs:
        eb = _event.inject_events(eb, _mech_specs)

    # treasure chests: an openable, savable chest (one object -- a save-flag-gated open/closed pose Init + a
    # press-to-open handler that animates the lid, gives the item/gil, shows the centered "Received X" box,
    # and latches the opened-flag). Self-contained objects with no cross-refs, so appended (no party-band
    # reserve on the synthesize path -- a from-scratch field has no reserved character band). Absent -> none.
    eb = _inject_chests(project, eb, chest_txids, reserve_party_band=False, shadows=_stock_shadows,
                        mcf=not _stock_shadows)

    # zone-triggered choices: a region the player triggers for a choice menu (a lever / sign).
    #   trigger="action" (default): press-action-in-quad (tag 3). Edge-triggered by the button, so it
    #     NEVER loops, needs no gate flag, and is re-usable -- "decline" is non-destructive. The body
    #     is the full choice func (speak_body). Optional requires_flag gates it (e.g. a one-shot lever
    #     whose "pull" option sets a flag the choice is gated CLEAR on).
    #   trigger="walk": auto-pops on tread (tag 2) -- LEVEL-triggered, so it needs the event-style flag
    #     gate to be loop-safe (a synchronous menu would re-pop every frame). once=true persists (once
    #     ever); once=false resets in Init (once per visit). GLOB flag only (the 80-byte MAP array
    #     can't hold a high index -> crash). NOTE: a "walk" decline still consumes it for that arming.
    choice_flag_counter = 0
    zone_choice_slots = {}   # raw choice index -> region entry slot (behavior hire pollers)
    for c, ch in enumerate(project.raw.get("choice", [])):
        if "zone" not in ch:
            continue
        menu = _menu_body(project, ch, choice_txids.get(c, {}), who=f"[[choice]] #{c}", npc_slots=npc_slots,
                          input_slots=input_slots, input_specs=input_specs, qte_slots=qte_slots,
                          pre_warp=_timer_disarm, mechanisms=_mech_bodies)
        zone = [tuple(p) for p in ch["zone"][:4]]
        gf, gs = _gate_of(ch)
        if (ch.get("trigger") or "action") == "action":
            # one-shot lever = requires_flag_clear + a "consume" option that sets that flag. When the
            # flag ends up set (consume picked), TerminateEntry the region so its interaction prompt
            # vanishes -- but AFTER EnableMove (region_body's last op), so the player keeps control;
            # a terminate inside the option body (before EnableMove) would kill the entry early and
            # leave the player frozen. The Init only sets the quad while the flag is clear, so a spent
            # lever shows no prompt on later visits either.
            one_shot = gf is not None and not gs
            if one_shot:
                body = (menu + _region.if_block(_region.cond_truthy(_region.GLOB_BOOL, gf),
                                                opcodes.terminate_entry(255)) + opcodes.RETURN)
                body = _region.flag_gate(_region.GLOB_BOOL, gf, require_set=gs) + body
                init_body = _region.gated_set_region(zone, _region.GLOB_BOOL, gf)
            else:
                body = menu + opcodes.RETURN
                if gf is not None:
                    body = _region.flag_gate(_region.GLOB_BOOL, gf, require_set=gs) + body
                init_body = None
            eb, _slot = _region.inject_region(eb, zone, body, tag=_region.INTERACT_TAG,
                                              init_body=init_body, bubble=bool(ch.get("bubble")))
            zone_choice_slots[c] = _slot
        else:
            if _auto.base is not None and "flag" not in ch and choice_flag_counter >= _auto.most_choices:
                raise BuildError(
                    f"field {project.name}: too many auto-flagged walk-choices overflow the "
                    f"{_auto.width * len(_auto.starts)} story flags of this campaign member -- set an explicit "
                    f"flag = N, or {_MORE_FLAGS}. "
                    f"(Auto choice flags would alias the next member's block -> save corruption.)")
            fidx = int(ch["flag"]) if "flag" in ch else _auto.choice(choice_flag_counter)
            if "flag" not in ch:
                choice_flag_counter += 1
            rb = _event.event_range_body(menu, fidx, flag_class=_region.GLOB_BOOL, requires_flag=gf, requires_set=gs)
            reset = b"" if ch.get("once", True) else _region.set_var(_region.GLOB_BOOL, fidx, 0)
            eb, _slot = _region.inject_region(eb, zone, rb, init_extra=reset)
            zone_choice_slots[c] = _slot

    # [[coop]] gates (netsync V2, engine s37): field content designed for TWO players, compiled to
    # regions reading the engine-broadcast peer presence/position cells. mode="once" (default) =
    # the two-plate gate (plate_a/plate_b, symmetric) or the gather gate (zone -- both in one zone),
    # latching set_flag; mode="hold" = the held-plate LEVEL flag (1 while the peer stands in plate).
    # requires_flag/_clear arms any of them (sequencing). The flags then gate other content through
    # the existing vocabulary (a gateway requires_flag = <hold flag> is THE co-op door). Fail-safe
    # on a stock engine: the presence cell is never 1, so nothing ever fires. See content/coop.py.
    for k, co in enumerate(project.raw.get("coop", [])):
        who = f"[[coop]] gate {co.get('name', '#' + str(k))!r}"
        if "set_flag" not in co:
            raise BuildError(f"field {project.name}: {who} needs set_flag = N -- the gate's whole "
                             f"output is that flag (gate doors/events/cutscenes on it)")
        gf, gs = _gate_of(co)
        mode = str(co.get("mode", "once")).lower()
        # live reveal (same as the [[event]] lane): a once-gate's fire re-inits every NPC gated on
        # its set_flag, so the appearance/vanish lands the moment the gate fires, not on re-entry.
        reveal = b"".join(_event.reveal_object(s)
                          for s in gated_npc_slots.get(int(co["set_flag"]), []))
        try:
            if mode == "hold":
                if "plate" not in co:
                    raise BuildError(f"field {project.name}: {who} mode='hold' needs plate = "
                                     f"[x1, z1, x2, z2] (the plate the PEER must stand on)")
                if co.get("text"):
                    raise BuildError(f"field {project.name}: {who} mode='hold' can't take text -- "
                                     f"its body runs every frame (a message would spam). Put the "
                                     f"text on whatever consumes the flag instead.")
                eb = _coop.inject_hold(eb, _coop.normalize_rect(co["plate"], f"{who} plate"),
                                       int(co["set_flag"]), requires_flag=gf, requires_set=gs)
            elif mode == "once":
                if "zone" in co:
                    eb = _coop.inject_gather(eb, _coop.normalize_rect(co["zone"], f"{who} zone"),
                                             int(co["set_flag"]), coop_txids.get(k),
                                             requires_flag=gf, requires_set=gs, reveal=reveal)
                else:
                    if "plate_a" not in co or "plate_b" not in co:
                        raise BuildError(f"field {project.name}: {who} needs plate_a and plate_b "
                                         f"([x1, z1, x2, z2] each), or a single shared zone = [...]")
                    eb = _coop.inject_gate(eb, _coop.normalize_rect(co["plate_a"], f"{who} plate_a"),
                                           _coop.normalize_rect(co["plate_b"], f"{who} plate_b"),
                                           int(co["set_flag"]), coop_txids.get(k),
                                           requires_flag=gf, requires_set=gs, reveal=reveal)
            else:
                raise BuildError(f"field {project.name}: {who} unknown mode {mode!r} -- "
                                 f"use 'once' (default) or 'hold'")
        except ValueError as e:
            raise BuildError(f"field {project.name}: {e}")

    # CAST cutscenes (`actors = [...]`, #13 v3 -- the ONE actor mechanism): each is a CONDUCTOR -- a central
    # director code entry that drives every cast member BY UID (== its [[npc]] entry slot; player = 250) via
    # the *Ex opcodes; walk/path/teleport/face_player run as per-actor tags RunScript'd in the actor's own
    # context -- FF9's faithful idiom (memory project-ff9-cutscene-multiactor). Injected here, AFTER the NPC
    # loop, so npc_slots (name -> uid) is populated. Several cast scenes coexist (the dispatch): the shared
    # `_cs_tag_state` continues each actor's tag numbering across blocks (no WALK_TAG_BASE collision).
    # The control WATCHDOG (in-game diagnosed 2026-07-12, the stolen-ember brick): one shared concurrent
    # entry that re-locks a LATE engine/Main_Init control grant within a frame while any scene runs --
    # without it a slow field entry outlives the conductor's spin cap and the player can wander into an
    # actor's synchronous walk path (which then stalls forever). Injected once, before the first conductor.
    _wd_flag = None
    if any(cs.get("owns_control", True) for cs in cs_blocks):
        # cast AND narration scenes share the one watchdog: the narration lane's reorder-wait lost
        # the entry-grant race (the player-init grant is model-load-timed -- the WINSTYLE walkable
        # countdown, 2026-08-03), so it now runs the conductor's grant-spin + watchdog machinery.
        eb = _conductor.inject_watchdog(eb)
        _wd_flag = _conductor.WATCHDOG_MAP_FLAG
    _cs_tag_state: dict = {}
    for _k, cs in enumerate(cs_blocks):
        cast = cs.get("actors")
        if not (isinstance(cast, list) and cast):
            continue
        c_steps = _resolve_conductor_steps(cs["steps"], project, cast=[str(a) for a in cast],
                                           walkmesh=walkmesh, beat=_scene_beat(cs))
        c_steps = _resolve_mechanism_steps(c_steps, _mech_bodies)
        c_fclass, c_fidx = _cutscene.once_flag_for(cs, _k)     # GLOB (once ever) or MAP (per-visit)
        if "flag" not in cs and cs.get("once", True):
            c_fidx = _auto.cutscene(_k)        # single-field: safe-band auto (skips authored flags);
                                               # campaign: pack into this member's flag block
        cs_ate_mode, cs_say_flags = _cs_ate(cs)
        eb, tag_calls, join_tags = _gen_conductor_step_tags(project, eb, c_steps, npc_slots,
                                                            tag_state=_cs_tag_state, held_slots=held_slots)
        _, cs_gate, cs_end = _cutscene_story_bits(cs)          # the director gate + story advance (#13)
        if cs.get("after_battle"):                             # armed again on the return from a battle
            _after_battle_rearm += opcodes.init_code(EbScript.from_bytes(eb).first_free_slot(), 0)
        eb = _conductor.inject_conductor(
            eb, c_steps, npc_slots, _cs_slices[_k],
            once_flag=(c_fidx if cs.get("once", True) else None), flag_class=c_fclass,
            warmup=int(cs.get("warmup", _cutscene.DEFAULT_WARMUP)),
            owns_control=bool(cs.get("owns_control", True)),
            lock_menu=bool(cs.get("lock_menu")), stay_locked=bool(cs.get("stay_locked")),
            **_scene_end(cs), say_flags=cs_say_flags, ate_mode=cs_ate_mode,
            tag_calls=tag_calls, join_tags=join_tags,
            gate=cs_gate, end_writes=cs_end, watchdog_flag=_wd_flag, talk_bits=_talk_bits.get(_k))

    # cutscene (narration, no cast): an ordered, control-locked sequence on entry (once), run as a
    # standalone director code entry. Steps = say / wait / set_flag. Each narration block is its own
    # InitCode'd entry -- the [[cutscene]] dispatch arms them all, and the pairwise-distinct gates
    # (validate) mean at most one plays per load.
    for _k, cs in enumerate(cs_blocks):
        if cs.get("actors"):
            continue
        cs_ate_mode, cs_say_flags = _cs_ate(cs)
        cs_once_flag = None
        if cs.get("once", True):
            cs_once_flag = int(cs["flag"]) if "flag" in cs else _auto.cutscene(_k)
        steps = [_cutscene.compile_steps(_resolve_mechanism_steps(_resolve_camera_steps(cs["steps"], project),
                                                                  _mech_bodies), _cs_slices[_k],
                                          say_flags=cs_say_flags)]
        _, cs_gate, cs_end = _cutscene_story_bits(cs)      # the director gate + story advance (#13)
        if cs.get("after_battle"):                         # armed again on the return from a battle
            _after_battle_rearm += opcodes.init_code(EbScript.from_bytes(eb).first_free_slot(), 0)
        eb = _cutscene.inject_cutscene(eb, steps, once_flag=cs_once_flag, ate_mode=cs_ate_mode,
                                       **_scene_end(cs), gate=cs_gate, end_writes=cs_end,
                                       owns_control=bool(cs.get("owns_control", True)),
                                       lock_menu=bool(cs.get("lock_menu")),
                                       stay_locked=bool(cs.get("stay_locked")),
                                       grant_spin=bool(cs.get("owns_control", True)),
                                       watchdog_flag=_wd_flag)

    # on-entry beats ([[on_entry]]): a gated, once field-load hook -- a narration message and/or a
    # story-state write (set_scenario / set_flags), fired the moment the player enters but ONLY when
    # requires_flag / requires_scenario match. Re-authors an entry cutscene for a SYNTHESIZE fork (a
    # verbatim fork carries the real one in the donor .eb; docs/FORK_FIDELITY.md #10). Each hook is
    # a code entry armed by InitCode in Main_Init. Absent -> no injection (byte-identical).
    eb = _apply_on_entry(project, eb, on_entry_txids, _auto, npc_slots=npc_slots)
    eb = _apply_sps_triggers(project, eb)                   # [[sps]] Tier-2 create+place triggers (synth path)

    # [ate]: synthesize an Active Time Event -- the blinking "Active Time Event" prompt + a SELECT-opened
    # winATE menu that branches to each row's body (a reply line / warp). A menu code-entry (the SELECT
    # poll) + the ATE(mode)/avail-flag/InitCode wiring prepended to Main_Init. Absent -> byte-identical.
    eb = _apply_ate(project, eb, ate_txids, _auto, mechanisms=_mech_bodies)

    # ladders: FF9's real ladder mechanism -- walk to the base ("!" prompt via tread Bubble) + press
    # action to climb (the region's action func RunScriptSyncs the player's climb function, which runs
    # in the player's own context so it moves the player). Each ladder gets a distinct climb tag.
    # FAITHFUL (climb = "<file>", what import emits): graft the real ladder's exact climb (perspective-
    # correct jump arcs). EMULATED (to = [x, z, y]): a generic teleport to the destination.
    # BIDIRECTIONAL (top=+bottom=): a from-scratch ladder with no real climb -- a zone at each end,
    # each teleporting to the other (consumes two climb tags). A running tag counter keeps multiple
    # ladders (and the two-tag bidirectional ones) from colliding.
    tag = _ladder.FIRST_CLIMB_TAG
    for lad in project.raw.get("ladder", []):
        if lad.get("navigable"):                     # NAVIGABLE: the real FF9 ladder, recreated from 2 endpoints
            zone = None
            if lad.get("zone"):
                z = lad["zone"]
                zone = [tuple(p) for p in (_gw.quad_zone(z) if len(z) == 4 else z)]
            kw = {}
            for k in ("step", "up_mask", "down_mask", "mount_steps", "mount_anim",
                      "top_mount_anim", "top_mount_steps",                # two-way mount: the TOP arc
                      "climb_anim", "climb_frames", "face_angle",
                      "top_field", "top_entrance", "top_worldmap"):
                if k in lad:
                    kw[k] = int(lad[k])
            for k in ("dismount_anim", "dismount_steps"):   # scalar OR [bottom, top] per-end (e.g. CPMP)
                if k in lad:
                    v = lad[k]
                    kw[k] = [int(v[0]), int(v[1])] if isinstance(v, (list, tuple)) else int(v)
            if lad.get("two_way_mount"):                    # mount from EITHER floor (needs top_zone)
                kw["two_way_mount"] = True
            if lad.get("right_alias"):
                kw["right_alias"] = True
            if "dirs" in lad:                            # explicit input bindings: [[mask,"up"|"down"], ...]
                kw["dirs"] = [(int(m), str(d)) for m, d in lad["dirs"]]
            if "top_action" in lad:
                kw["top_action"] = str(lad["top_action"])
            rungs_pts = lad.get("rungs")
            if rungs_pts:                                # MULTI-RUNG (bent vine): rungs override bottom/top
                kw["rungs"] = [[int(c) for c in p] for p in rungs_pts]
                bot, topp = list(rungs_pts[0]), list(rungs_pts[-1])
            else:
                bot, topp = lad["bottom"], lad["top"]
            if kw.get("top_action") in ("field", "worldmap"):
                kw["pre_warp"] = _timer_disarm            # a cross-field ladder top is an exit too
            eb, _ = _ladder.inject_navigable_ladder(
                eb, bottom=bot, top=topp,
                floor_landing=lad.get("floor_landing"), top_landing=lad.get("top_landing"),
                zone=zone, top_zone=lad.get("top_zone"),               # two-way: 2nd trigger at the top floor
                radius=int(lad.get("zone_radius", 200)), climb_tag=tag, **kw)
            # re-entry on-vine spawn: returning via reentry_entrance puts you HIGH on the vine (climb down)
            if "reentry_entrance" in lad:
                frac = float(lad.get("reentry_frac", 0.85))      # how far up the vine you return (0..1)
                if rungs_pts:
                    rx, rz, ry = _point_on_rungs(kw["rungs"], frac)   # ON the bent path, not the chord
                else:
                    bx, bz, by = [int(v) for v in bot]
                    tx, tz, ty = [int(v) for v in topp]
                    rx, rz, ry = round(bx + frac * (tx - bx)), round(bz + frac * (tz - bz)), round(by + frac * (ty - by))
                eb, _ = _ladder.inject_reentry_spawn(
                    eb, int(lad["reentry_entrance"]), rx, rz, ry, climb_tag=tag,
                    face=int(lad.get("face_angle", 0)), climb_anim=int(lad.get("climb_anim", _ladder.CLIMB_ANIM)))
            tag += 1
            continue
        if "top" in lad and "bottom" in lad:
            eb, tag = _ladder.inject_bidirectional_ladder(
                eb, lad["top"], lad["bottom"], radius=int(lad.get("zone_radius", 150)),
                rungs=int(lad.get("rungs", 4)), steps=int(lad.get("steps", 6)),
                animation=lad.get("animation"), first_tag=tag)
            continue
        zone = lad["zone"]
        if len(zone) == 4:
            zone = _gw.quad_zone(zone)
        climb_ref = lad.get("climb")
        climb_bytes = _read_donor_code(project, "ladder", "climb", climb_ref) if climb_ref else None
        sequences = _ladder_sequences(project, climb_ref, climb_bytes) if climb_bytes else None
        eb, _ = _ladder.inject_ladder(eb, [tuple(p) for p in zone],
                                      None if climb_bytes is not None else lad["to"],
                                      climb_bytes=climb_bytes, sequences=sequences,
                                      climb_tag=tag, animation=lad.get("animation"))
        tag += 1

    # jumps: FF9's navigable ledge/gap hops (Ice Cavern etc.) -- a region the player triggers ("!"+press
    # for trigger="action", auto on walk-in for "tread") that RunScriptSyncs the player's jump arc.
    # FAITHFUL (jump = "<file>"): the perspective-tuned SetupJump/Jump parabola copied byte-for-byte
    # from import. GENERATED (to = [x, z, y]): jump_arc_body emits the census-modal Ice Cavern hop
    # template from the landing point(s) -- the from-scratch lane. The arc's RunJumpAnimation needs a
    # clip, so splice the player's jump animation in once (Zidane's, the blank field's player). Each
    # jump gets a distinct tag, clear of the ladder climb tags above.
    jumps = project.raw.get("jump", [])
    if jumps:
        eb = _jump.ensure_jump_animation(eb)
        jtag = _jump.FIRST_JUMP_TAG
        for jp in jumps:
            jz = jp["zone"]
            if len(jz) == 4:
                jz = _gw.quad_zone(jz)
            jbytes = _read_donor_code(project, "jump", "jump", jp["jump"]) if jp.get("jump") else None
            eb, _ = _jump.inject_jump(eb, [tuple(p) for p in jz], jbytes, to=jp.get("to"),
                                      via=jp.get("via", ()), steps=jp.get("steps"), jump_tag=jtag,
                                      trigger=jp.get("trigger", "action"), bubble=jp.get("bubble", True))
            jtag += 1

    # carry platforms: FF9's Pandemonium-elevator mechanism -- a region the player boards ("!"+press for
    # trigger="action", auto on walk-in for "tread") that RunScriptSyncs a ride function grafted onto the
    # player, carrying him frame-by-frame (MoveInstantXZY) from board -> arrive, then handing control back
    # (or, with warp_to, fading + Field()-ing to the destination floor = an inter-floor elevator). The
    # carry is the navigable ladder climb minus the d-pad; each platform gets a distinct tag, clear of the
    # ladder/jump climb tags above. `model`/`prop` binds a VISIBLE platform driven in lockstep (a per-
    # platform MAP ride-bit + a tracker loop pinning the model to the player's live position -- see
    # content/platform.py "THE VISIBLE PLATFORM"). project memory: moving-platforms-elevators.
    platforms = project.raw.get("platform", [])
    if platforms:
        ptag = _platform.FIRST_PLATFORM_TAG
        pbit_k = 0                                    # ride-bit indices: only model-carrying blocks consume one
        for pf in platforms:
            rbit = None
            pname = pf.get("prop") or pf.get("model")
            if pname is not None:
                rbit = _platform.platform_ride_bit(pbit_k)
                pbit_k += 1
                if pf.get("prop") is not None:
                    mid, ppose = _prop_archetypes.resolve(pf["prop"])
                else:
                    mid = resolve_npc_model(pf["model"])
                    ppose = _resolve_prop_pose(mid, pf.get("pose"))
                panimset = _npc._npc_object_params(mid, None)[0]
                if pf.get("model_pos") is not None:
                    rest = tuple(int(v) for v in pf["model_pos"])
                elif pf.get("entry"):                 # entry mode: rest at the hole bottom under the let-off
                    _l = pf["land"]
                    rest = (int(_l[0]), int(_l[1]),
                            (int(_l[2]) if len(_l) > 2 else 0) - abs(int(pf["rise"])))
                else:                                 # zone modes: rest at the boarding zone's centroid
                    _zpts = pf["zone"]
                    rest = (round(sum(p[0] for p in _zpts) / len(_zpts)),
                            round(sum(p[1] for p in _zpts) / len(_zpts)))
                eb, _ = _platform.inject_platform_model(
                    eb, model=mid, animset=panimset, pose=ppose, rest=rest, ride_bit=rbit,
                    model_offset=int(pf.get("model_offset", 0)))
            if pf.get("entry"):                       # ON-ARRIVAL rise: plays at field load, no zone/press
                eb = _platform.inject_entry_rise(
                    eb, land=pf["land"], rise=int(pf["rise"]), ride_tag=ptag,
                    duration=int(pf.get("duration", _platform.DEFAULT_DURATION)),
                    animation=pf.get("animation"), ride_bit=rbit)
                ptag += 1
                continue
            pz = pf["zone"]
            if len(pz) == 4:
                pz = _gw.quad_zone(pz)
            eb, _ = _platform.inject_platform(
                eb, [tuple(p) for p in pz],
                rise=(int(pf["rise"]) if "rise" in pf else None), land=pf.get("land"),
                speed=int(pf.get("speed", _platform.DEFAULT_SPEED)),
                ride_tag=ptag, duration=int(pf.get("duration", _platform.DEFAULT_DURATION)),
                animation=pf.get("animation"), trigger=pf.get("trigger", "action"),
                bubble=pf.get("bubble", True), warp_to=pf.get("warp_to"),
                warp_entrance=int(pf.get("warp_entrance", 0)), ride_bit=rbit,
                pre_warp=_timer_disarm)                   # an elevator warp_to is an exit too
            ptag += 1

    # save points: a press-to-interact region that opens the SAVE menu (Menu(4,0) -> OpenSaveMenu), the
    # functional core of FF9's save moogle. PLUS -- by default -- a VISIBLE save MOOGLE at the zone centre
    # whose TALK opens the same menu (FF9's actual idiom: you talk to the moogle to save; requested in-game
    # 2026-07-12 -- an invisible zone reads as "no save point here"). `moogle = false` opts out; `pos`
    # overrides the centre. docs/SAVEPOINT.md.
    # Since rung 2 the interact runs the FAITHFUL flow -- an option menu, then a Yes/No confirm, then the
    # GLOB(184)-latched Menu(4,0) -- because every real save point in FF9 asks before it saves (both the
    # moogle family and the moogle-less Memoria family). `dialogue = false` restores the bare pre-rung-2
    # jump-straight-to-the-menu body. A save point whose text was skipped (no txids) also falls back.
    savepoints = project.raw.get("savepoint", [])
    if savepoints:
        sps = [{"zone": _gw.quad_zone(sp["zone"]) if len(sp["zone"]) == 4 else sp["zone"],
                "bubble": sp.get("bubble", True)} for sp in savepoints]

        def _mognet_body(mg, t):
            """The Mognet row's body -- the full letter act (guard + status box + arrivals +
            accept/read-mail/give/nothing, docs/SAVEPOINT.md). give_to_id and the read-mail row/arrival
            metadata were resolved against the install roster at text time; their absence means the
            corresponding lane was not authored."""
            from .content import mognet as _mognet
            give = None
            if isinstance(mg.get("give"), dict) and "give_to_id" in t:
                give = (int(mg["give"]["variant"]), int(t["give_to_id"]))
            acc_variants, acc_letters = _mognet.normalize_accept(mg.get("accept", []))
            rows = [tuple(r) for r in (t.get("read_rows_meta") or [])]
            received = [tuple(r) for r in (t.get("received_meta") or [])]
            lv = set(acc_letters) | {r[0] for r in received}
            return _mognet.mognet_interaction_body(
                accept_variants=acc_variants, give=give,
                accept_prompt_txid=t["accept_prompt"], thanks_txid=t.get("thanks"),
                give_prompt_txid=t.get("give_prompt"), give_txid=t.get("give_line"),
                nothing_txid=t.get("nothing"), erase_txid=t.get("erase"),
                letter_txids={v: t[f"letter{v}"] for v in lv if f"letter{v}" in t},
                status_txids=[t[f"status{i}"] for i in range(4)] if "status0" in t else None,
                read_rows=rows, received=received,
                menu_prompt_txid=t.get("menu_prompt"), read_prompt_txid=t.get("read_prompt"),
                arrive_txid=t.get("arrive"),
                announce_txids={v: t[f"announce{v}"] for v, *_ in received if f"announce{v}" in t})

        def _speaks_as_roster(sp):
            """True when this save point's windows speak as a Mognet ROSTER identity (`[TEXT=0,0]`),
            which is stock's own idiom and needs `SetTextVariable(0, <id>)` before the first window.
            A network moogle takes it by default; an explicit `speaker` opts back out."""
            mg = sp.get("mognet")
            return bool(mg and str(mg.get("name", "")) and not sp.get("speaker"))

        def _menu_cycles(sp):
            """True when this save point's menu comes BACK after a row is done, and only Cancel ends the
            talk -- the save MOOGLE's own cycle. Stock field 300 (Ice Cavern/Entrance, the stamped moogle
            template) entry 3 tag 3: every row -- the save itself, a declined "Save, kupo?", the tent,
            Mognet, the shop, the party screen -- ends in a jump to the tail's `Instance.Byte[9] < 128`
            test and from there back to the menu window; only the switch's default arm (Cancel) sets
            bit 128 and falls out. The moogle-LESS family (field 2919, Memoria) is the opposite after a
            save: its Yes arm sets the exit byte, so that menu closes -- which is what a `moogle = false`
            save point already does. A barrel_pop moogle has its own cycle (reveal_menu_cycle: it must
            also stow him on Cancel), so it is not wrapped a second time here."""
            return bool(sp.get("moogle", True)) and sp.get("reveal_style") != "barrel_pop"

        def _dispatch(k, sp, save_body=None, reopen=b""):
            # `save_body` swaps the confirmed-Yes body: the moogle's TALK dispatch passes the ACT
            # (savepoint.act_save_body -- choreography needs gExec to be the moogle); the press REGION
            # always passes None (a type-1 region has no model to animate -- the donor's moogle-less
            # family saves with zero clips, and so does our region path).
            t = (savepoint_txids or {}).get(k)
            if not sp.get("dialogue", True) or not t:
                return _savepoint.save_dispatch()
            mg = sp.get("mognet")
            rows, setup, _tag = _savepoint_menu(project, sp)
            # seed the roster identity into text var 0 when the windows speak as `[TEXT=0,0]`
            prologue = b""
            if _speaks_as_roster(sp):
                from .content import mognet as _mg2
                prologue = opcodes.set_text_variable(0, _mg2.NEW_MOOGLE_ID)
            if len(rows) > 2 or (mg and "accept_prompt" in t):
                # ANY configured extra row (tent / mognet / shop / party / home) -> the row-driven menu
                bodies = {"save": _savepoint.save_confirm_body(t["confirm"], latch=sp.get("latch", True),
                                                               save_body=save_body)}
                if "tent" in rows and "tent_prompt" in t:
                    bodies["tent"] = _savepoint.tent_dispatch(t["tent_prompt"], t["tent_none"])
                if "shop" in rows:
                    bodies["shop"] = _savepoint.shop_dispatch(int(sp["shop"]))
                if "party" in rows:
                    # no `party_min` -> the runtime clamp (never softlocks); explicit -> that literal
                    bodies["party"] = _savepoint.party_dispatch(
                        min_size=(int(sp["party_min"]) if "party_min" in sp else None),
                        locked=int(sp.get("party_locked", _savepoint.DEFAULT_PARTY_LOCKED)))
                if "mognet" in rows and "accept_prompt" in t:
                    bodies["mognet"] = _mognet_body(mg, t)
                if "home" in rows:
                    bodies["home"] = _home.leave_body(
                        project.home, _home.leave_windows(project.home.story, project.home.texts), t, before=_timer_disarm,
                        window=_savepoint.CHOICE_WINDOW, flags=_savepoint.CHOICE_FLAGS)
                if reopen:
                    bodies = {key: (body or b"") + reopen for key, body in bodies.items()}
                # Mognet is a SUBMENU of the save menu (the donor cycle, playtest 2026-07-22):
                # completing or cancelling it returns to the moogle's menu, never ends the talk.
                # On a save MOOGLE every row does (_menu_cycles): the save, the tent, the shop, the party
                return _savepoint.save_dispatch_menu(t["prompt"], rows, bodies, prologue=prologue,
                                                     reopen_rows=(tuple(bodies) if _menu_cycles(sp)
                                                                  else ("mognet",) if "mognet" in bodies
                                                                  else ()), reopen_index=k, setup=setup)
            if _menu_cycles(sp):
                # the two-row menu (Save / Cancel) of a save MOOGLE: the same cycle -- after the save, or
                # a declined confirm, his menu is back, and Cancel ends the talk
                return _savepoint.save_dispatch_menu(
                    t["prompt"], rows,
                    {"save": _savepoint.save_confirm_body(t["confirm"], latch=sp.get("latch", True),
                                                          save_body=save_body)},
                    prologue=prologue, reopen_rows=("save",), reopen_index=k)
            inner = save_body
            if reopen:
                inner = (save_body if save_body is not None
                         else _savepoint.save_act(latch=sp.get("latch", True))) + reopen
            return _savepoint.save_dispatch_prompted(t["prompt"], t["confirm"],
                                                     latch=sp.get("latch", True), save_body=inner,
                                                     prologue=prologue)

        # Each barrel_pop save point gets its OWN rendezvous var pair, indexed by its position among the
        # barrel_pop save points only (NOT by k -- an "instant" save point must not burn a slot in the
        # small reserved band). A single shared pair made multiple casks cross-talk: pressing one popped
        # every moogle and deadened the rest. content/savepoint.py's REVEAL_MAX_PER_FIELD note has it.
        _reveal_idx, _n_rev = {}, 0
        for k, sp in enumerate(savepoints):
            if sp.get("reveal_style") == "barrel_pop":
                _reveal_idx[k] = _n_rev
                _n_rev += 1
        # The press-ZONE is gated until the moogle has popped -- otherwise the player saves from the zone
        # with the moogle still in the cask and the reveal gates nothing (the moogle's own TALK path needs
        # no gate: SetObjectFlags(14) carries the disable-talk bit while it is hidden).
        def _zone_dispatch(k, sp):
            body = _dispatch(k, sp)
            if k in _reveal_idx:
                body = _savepoint.gate_until_revealed(body, _reveal_idx[k])
            return body
        eb, _ = _savepoint.inject_savepoints(eb, sps, dispatches=[_zone_dispatch(k, sp)
                                                                 for k, sp in enumerate(savepoints)])
        from . import archetypes as _arch
        for k, sp in enumerate(savepoints):
            if not sp.get("moogle", True):
                continue
            zpts = sp["zone"]
            pos = sp.get("pos") or [sum(p[0] for p in zpts) // len(zpts),
                                    sum(p[1] for p in zpts) // len(zpts)]
            m_model, m_animset, m_anims, _h = _arch.resolve("moogle")
            # THE CASK REVEAL (`reveal_style = "barrel_pop"`, default "instant" = unchanged): the moogle
            # spawns hidden in a cask and pops out on a press. Injected FIRST (before the ACT cluster
            # below), because inject_barrel_pop_reveal's own cask consumes an entry slot -- the ACT
            # cluster's first_free_slot() prediction for the moogle must see that slot already taken, or
            # the two collide. content/savepoint.py's "THE CASK REVEAL" section has the full decode.
            reveal_tail, reveal_loop, reveal_cpos = None, None, None
            if sp.get("reveal_style") == "barrel_pop":
                # the container's own spot (default: the moogle's pos), in KIT coords (y up-positive)
                cfrom = sp.get("reveal_from")
                reveal_cpos = ((tuple(int(v) for v in cfrom) + (0, 0))[:3] if cfrom
                               else (int(pos[0]), int(pos[1]), 0))
                eb, reveal_tail = _savepoint.inject_barrel_pop_reveal(
                    eb, container_pos=reveal_cpos,
                    height=int(sp.get("reveal_height", _savepoint.REVEAL_CONTAINER_HEIGHT)),
                    steps=sp.get("reveal_steps"), sfx=sp.get("reveal_sfx"),
                    container=sp.get("reveal_container", True), index=_reveal_idx[k],
                    # the cask casts by the [[prop]] rule (stock's casks do); `shadow = false` on the
                    # save point turns off BOTH its shadows, a table only sizes the moogle's
                    shadow=(sp.get("shadow") is not False and _shadow.stock_casts(_savepoint.cask_model())),
                    mcf=not _stock_shadows)
                # the moogle's tag 1 becomes the state loop OUTRIGHT (see reveal_state_loop): a one-shot
                # intro splice could pop him out but never put him back, which is half the real cycle.
                reveal_loop = _savepoint.reveal_state_loop(
                    container_pos=reveal_cpos,
                    height=int(sp.get("reveal_height", _savepoint.REVEAL_CONTAINER_HEIGHT)),
                    steps=(sp.get("reveal_steps") or _savepoint.REVEAL_STEPS_DEFAULT),
                    sfx=sp.get("reveal_sfx"), index=_reveal_idx[k])
            # THE ACT (default ON, `act = false` opts out): the census-invariant save choreography --
            # hop 6503, the book+feather props snapping in, the 4645 book-open around Menu(4,0), the hop
            # back, and the player watching via two grafted player tags. The cluster (props + player
            # funcs) is injected FIRST; the moogle then seats at the exact slot the cluster's grafts
            # reference (inject_npc(slot=...) forces it). Needs dialogue (the act fires on the confirmed
            # Yes -- the donor's decline law) -- content/savepoint.py's ACT section has the full decode.
            save_body, m_init_tail, m_slot = None, None, None
            t_act = (savepoint_txids or {}).get(k) or {}
            if sp.get("act", True) and sp.get("dialogue", True) and t_act:
                eb, cl = _savepoint.inject_act_cluster(eb, int(pos[0]), int(pos[1]))
                hop_to = sp.get("act_hop_to")
                # With a barrel_pop reveal the moogle's REST spot is the container's TOP, not the floor --
                # that is where it stands when the menu is open, and where the act must return it to
                # (step 6 of the real cycle: "jumps back up on the barrel").
                act_rest = ((reveal_cpos[0], reveal_cpos[1],
                             reveal_cpos[2] + int(sp.get("reveal_height",
                                                         _savepoint.REVEAL_CONTAINER_HEIGHT)))
                            if reveal_cpos is not None else (int(pos[0]), int(pos[1])))
                if reveal_cpos is not None and hop_to is not None:
                    # A barrel moogle performs the save on the GROUND, not on its perch: the donor leaps
                    # from the cask top out to a floor spot, does the book there, and leaps back up
                    # (field 407 tag 3 -- the outbound lerp ends at rawY -2 = ground, the return lerp at
                    # rawY -362 = the cask top). So an `act_hop_to` given as [x, z] takes the CONTAINER's
                    # own ground height, not the perch height and not 0.
                    _h = tuple(int(v) for v in hop_to)
                    hop_to = _h if len(_h) >= 3 else (_h[0], _h[1], reveal_cpos[2])
                save_body = _savepoint.act_save_body(
                    book_uid=cl.book, feather_uid=cl.feather,
                    pose_tag=cl.pose_tag, release_tag=cl.release_tag,
                    act_txid=t_act.get("act"), rest=act_rest,
                    hop_to=(tuple(int(v) for v in hop_to) if hop_to else None),
                    latch=sp.get("latch", True),
                    # under an MCF a `shadow = false` moogle's hops must not switch its shadow back on
                    keep_shadow_off=(not _stock_shadows and sp.get("shadow") is False))
                m_init_tail = _savepoint.moogle_act_init_tail()   # the load-bearing hop-clip preload
                m_slot = cl.moogle_slot
            # flag write FIRST, donor order (field115 @3850/3856, field253 @4114/4120) -- the reveal's
            # own SetObjectFlags(14) hidden-tail composes AHEAD of the act's SetJumpAnimation preload.
            if reveal_tail is not None:
                m_init_tail = reveal_tail + (m_init_tail or b"")
            talk = _dispatch(k, sp, save_body=save_body,
                             reopen=(_savepoint.reveal_reopen_mark(_reveal_idx[k])
                                     if reveal_loop is not None else b""))
            if reveal_loop is not None:
                # steps 6-7: an action reopens the menu; Cancel stows the moogle again.
                talk = _savepoint.reveal_menu_cycle(talk, index=_reveal_idx[k])
            # resolve the moogle's seat BEFORE injecting: with the act on it is forced to the act
            # cluster's own prediction; otherwise inject_npc seats at first_free_slot, so read it now
            # rather than trying to recover it afterwards.
            m_here = m_slot if m_slot is not None else EbScript.from_bytes(eb).first_free_slot()
            # the moogle's stock shadow at its Init tail, after the reveal/act preloads -- 58 of 58 stock save
            # moogles keep theirs (the act's verbatim DisableShadow/EnableShadow hop pair now has one to hide)
            eb = _npc.inject_npc(eb, int(pos[0]), int(pos[1]), model=m_model, animset=m_animset,
                                 anims=dict(m_anims or {}), speak_body=talk,
                                 init_tail=m_init_tail, slot=m_slot,
                                 shadow=sp.get("shadow", True), mcf=not _stock_shadows)
            if reveal_loop is not None:
                # replace tag 1 outright -- the moogle's whole loop IS the state machine (donor shape)
                from .eb import edit as _rv_edit
                eb = _rv_edit.replace_function_body(eb, m_here, 1, reveal_loop)

    # shops: a [[shop]] with a `zone` mints a standalone press-region opener (Menu(2, id), the save-point
    # shape). Shops opened from an NPC instead (via opens_shop) carry no zone and are skipped here; the
    # inventory CSV is written mod-global at the build_mod stage. docs/FORMAT.md.
    shops = [sh for sh in project.raw.get("shop", []) if sh.get("zone")]
    if shops:
        shs = [{"id": int(sh["id"]),
                "zone": _gw.quad_zone(sh["zone"]) if len(sh["zone"]) == 4 else sh["zone"],
                "bubble": sh.get("bubble", True)} for sh in shops]
        eb, _ = _shop.inject_shop_regions(eb, shs)

    # synthesis: a [[synthesis]] with a `zone` mints the SAME Menu(2, id) press-region opener as a shop (the
    # engine routes the id to the Synthesis UI because it isn't in ShopItems.csv). Recipes are written mod-global
    # at build_mod. Synth shops opened from an NPC (opens_shop = the synth id) carry no zone and are skipped here.
    synth_zones = [b for b in project.raw.get("synthesis", []) if b.get("zone")]
    if synth_zones:
        shs = [{"id": int(b["shop"]),
                "zone": _gw.quad_zone(b["zone"]) if len(b["zone"]) == 4 else b["zone"],
                "bubble": b.get("bubble", True)} for b in synth_zones]
        eb, _ = _shop.inject_shop_regions(eb, shs)

    # beds: a [[bed]] with a `zone` mints a press region that asks, then rests the party (content.bed, the
    # stock inn's rest sequence). Beds offered by an [[npc]] were wired into that NPC's talk above.
    for k, bd in enumerate(project.raw.get("bed", []) or []):
        if not isinstance(bd, dict) or not bd.get("zone"):
            continue
        _parts = _bed_parts(k, bd)
        if _parts is None:
            continue
        _z = _gw.quad_zone(bd["zone"]) if len(bd["zone"]) == 4 else bd["zone"]
        eb, _ = _bed.inject_bed_zone(eb, _z, _parts[0], price=_bed.price_of(bd), no_gil_txid=_parts[1],
                                     gate=_parts[2], bubble=bd.get("bubble", True))

    # player-function graft: carry the donor PLAYER funcs a carried object RunScripts onto the fork player,
    # so the interactions fire (the cask EXAMINE turn, the box gestures) -- docs/PLAYER_GRAFT.md. The tag
    # allocator is built AFTER the ladder/jump grafts above, so it sees their tags as used and the object
    # band (64+) never collides. graft_player_funcs splices the donor anim packs + adds each func; the
    # resulting tag map then drives the object graft's RunScript(player, T) remap. No-op without [[player_func]].
    player_funcs = project.raw.get("player_func", [])
    player_tag_remap = None
    _graftable = _graftable_player_safeties(project)       # "clean"/"walk" (+ "text" under text carry)
    if player_funcs:
        from .content import player as _player
        pf_specs = [{"donor_tag": int(p["donor_tag"]), "safety": p.get("safety", "clean"),
                     "body": _read_donor_code(project, "player_func", "bin", p["bin"]),
                     "donor_init_packs": p.get("donor_init_packs", [])} for p in player_funcs
                    if p.get("safety", "clean") in _graftable]
        fork_tags = _player.PlayerTagAllocator(eb).take("object", len(pf_specs))
        player_tag_remap = {s["donor_tag"]: ft for s, ft in zip(pf_specs, fork_tags)}
        eb = _player.graft_player_funcs(eb, pf_specs, player_tag_remap, graftable_safeties=_graftable)

    # objects: FAITHFUL carry of the real field's persistent NPCs/props -- graft each donor object's
    # VERBATIM .eb entry at a free slot + arm it from Main_Init (docs/OBJECT_CARRY.md). The authored
    # [[npc]]/[[prop]] blocks (below) are the player-clone synthesis; this is the import-only verbatim
    # graft (renders byte-identical, not "Zidane in a barrel skin"). No-op without [[object]].
    objects = project.raw.get("object", [])
    object_slot_map = {}
    if objects:
        eb = _object.graft_objects(eb, [dict(o) for o in objects],
                                   # ONE loader for the entry `bin` AND its `seqs` helpers (both registered lanes)
                                   load=lambda ref: _read_donor_code(project, "object", "bin", ref),
                                   player_tag_remap=player_tag_remap, out_slot_map=object_slot_map)
        # a grafted player func may TurnTowardObject a CARRIED sibling (the save Moogle's 13/14/15 turn toward
        # the Moogle); now that the object graft placed each sibling at its fork slot, remap those uids (a
        # same-length 1-byte patch). No-op without carried siblings (docs/SAVEPOINT.md).
        if player_tag_remap:
            from .content import player as _player
            eb = _player.remap_player_func_siblings(eb, player_tag_remap, object_slot_map)

    # save-Moogle DIRECTOR (docs/SAVEPOINT.md): the carried Moogle is a PUPPET driven by the donor field's
    # entry-0 tag-1 loop (it advances the Moogle's state via shared MAP vars). The object carry misses it
    # (it's main-loop logic, not an object), so graft it into the fork's empty entry-0 tag-1 -- then the
    # Moogle + cask + director reconstitute the source state machine (lower-in-barrel, pop-out, flourish,
    # save). No-op without [[save_moogle]] director. Runs after the object graft so the cluster exists.
    for sm in project.raw.get("save_moogle", []):
        d = sm.get("director")
        if d:
            eb = _savepoint.graft_director(eb, _read_donor_code(project, "save_moogle", "director", d))

    # #2b (docs/FORK_FIDELITY.md): STORY-GATED doors carried VERBATIM. A real story-gated door is a complex
    # GLOB-flag conditional the declarative inject_gateway can't reproduce; graft the entry whole + retarget
    # its Field() destinations, so the conditional logic survives (its GLOB conditions read the [startup]
    # story state). No-op without [[gateway_carry]].
    for gc in project.raw.get("gateway_carry", []):
        retarget = {int(k): int(v) for k, v in (gc.get("retarget") or {}).items()}
        pcalls = gc.get("player_calls") or []
        if pcalls:
            # #3: a PLAYER-CALL door -- remap its RunScript(player, T) walk-through calls to the grafted
            # fork-player tags (player_tag_remap, built above) via the object-carry ref machinery. Runs
            # after the player + object grafts, so both maps exist. Legacy blocks (no player_calls) take
            # the plain path below, byte-identical.
            dpe = gc.get("donor_player_entry")
            eb, _ = _gw.graft_gateway_entry(
                eb, _read_donor_code(project, "gateway_carry", "bin", gc["bin"]), retarget=retarget or None,
                donor_entry=gc.get("donor_entry"),
                donor_player_entry=(tuple(dpe) if isinstance(dpe, list) else dpe),
                donor2new=object_slot_map or None, player_tag_remap=player_tag_remap)
        else:
            eb, _ = _gw.graft_gateway_entry(eb, _read_donor_code(project, "gateway_carry", "bin", gc["bin"]),
                                            retarget=retarget or None)

    # faithful TEXT CARRY (docs/TEXT_CARRY.md): the grafted objects' windows + grafted text player funcs
    # still name the DONOR's .mes txids; remap each to the carried band (>=1000) -- a same-length 2-byte
    # in-place patch -- so they resolve to the verbatim text shipped in the per-language .mes (build_field).
    # No-op without [[carry_text]] (import --carry-text). Runs AFTER both grafts so the fork slots/tags exist.
    carry_plan = project.carry_text_plan()
    if carry_plan:
        from .content import player as _player
        from .content import textcarry as _textcarry
        txid_map = {e.donor_txid: e.new_txid for e in carry_plan}
        if object_slot_map:
            eb = _textcarry.remap_object_windows(eb, [dict(o) for o in objects], object_slot_map, txid_map)
        if player_tag_remap:
            pe = _player.find_player_entry(EbScript.from_bytes(eb))
            eb = _textcarry.remap_player_func_windows(eb, pe, player_tag_remap, txid_map)

    # player spawn (order-independent w.r.t. the appends above)
    if "player" in project.raw and "spawn" in project.raw["player"]:
        sp = project.raw["player"]["spawn"]
        eb = _npc.set_player_spawn(eb, int(sp[0]), int(sp[1]))
    # [player] face= + [[player.arrival]]: the destination-side half of the entrance contract. Every kit
    # warp already WRITES the entrance index (gateway/choice/ladder `entrance=` -> D8:2 before Field());
    # real fields READ it in the player Init and place the player per door. `face` patches the template's
    # D9(6) spawn-facing const (the [[npc]]/chest compass byte); the arrival rows compile the real
    # per-entrance dispatch, so a synthesized field stops landing every door on the one [player] spawn.
    # See content.npc.set_player_facing / inject_player_arrivals.
    if "player" in project.raw and project.raw["player"].get("face") is not None:
        _f = int(project.raw["player"]["face"])
        if not 0 <= _f <= 255:
            raise ValueError(f"[player] face must be 0-255 (0=south, 64=west, 128=north, 192=east), got {_f}")
        eb = _npc.set_player_facing(eb, _f)
    _arr = project.raw.get("player", {}).get("arrival") or []
    if _arr:
        _seen = set()
        for _a in _arr:
            if not isinstance(_a, dict) or "entrance" not in _a or "pos" not in _a:
                raise ValueError("[[player.arrival]] rows need entrance = <int> and pos = [x, z]")
            _e = int(_a["entrance"])
            if _e < 0 or _e in _seen:
                raise ValueError(f"[[player.arrival]] entrance {_e} is "
                                 f"{'negative' if _e < 0 else 'duplicated'} -- one row per entrance, "
                                 f"matching the [[gateway]]/warp entrance= that routes here")
            _seen.add(_e)
            _p = _a["pos"]
            if not (isinstance(_p, (list, tuple)) and len(_p) == 2):
                raise ValueError(f"[[player.arrival]] entrance {_e}: pos must be [x, z]")
            if _a.get("face") is not None and not 0 <= int(_a["face"]) <= 255:
                raise ValueError(f"[[player.arrival]] entrance {_e}: face must be 0-255")
        eb = _npc.inject_player_arrivals(eb, _arr)
    # [player] locked_entrances: arrive with control WITHHELD at these entrance ids -- stock's
    # entrance-gated grant (the movement census's race-free arrive-locked mechanism; both template
    # grant sites are gated). The unlock is the first ungated [[on_entry]] hook's grant_control
    # tail (wired in _apply_on_entry; validate guarantees it exists). Synth-only -- entrylock
    # raises on a non-template player/Main_Init.
    _locked = project.raw.get("player", {}).get("locked_entrances")
    if _locked:
        eb = _entrylock.gate_grant_on_entrances(eb, _locked)
    # [player] model= : re-skin the player avatar (the World-Hub Moogle PC, Freya, any model). Resolved like an
    # [[npc]] model (GEO name/id -> movement clips via the Info Hub join); validate refuses what this would
    # (_player_model_problems). A kit [cutscene] resolves the player's gestures against this model
    # (_resolve_actor_animation); only a forked stock scene's donor gestures would glitch (--swap-player's caveat).
    if "player" in project.raw and project.raw["player"].get("model") is not None:
        pm = resolve_npc_model(project.raw["player"]["model"])
        eb = _npc.set_player_model(eb, pm, _catalog.npc_anims(pm) or None)
    # [player] footstep / footstep_alt : the sounds the player's footfalls play on an ordinary triangle and on an
    # alternate-footstep one ([[surface]] footstep = "alt", or a fork's carried 0x1000 triangles). The template
    # registers 912 for both, so an alternate surface is silent-as-the-floor until footstep_alt differs.
    _pl = project.raw.get("player") or {}
    if _pl.get("footstep") is not None or _pl.get("footstep_alt") is not None:
        try:
            eb = _npc.set_player_footsteps(eb, normal=_pl.get("footstep"), alt=_pl.get("footstep_alt"))
        except ValueError as e:
            raise BuildError(str(e)) from e
    # The blank player template carries a stale RunSoundCode(4616,912) sound-bank preload from its source
    # field; that bank isn't loaded in a custom field, so it throws "Music Id 912 not found" every frame --
    # a per-frame KeyNotFoundException = lag (seen on the hut, field 4000). Neutralise it on EVERY
    # synthesized field's player (no-op if absent; animation is untouched -- only the offending sound op is
    # jumped over; NOT zero-filled, which made the Init yield 48 ticks before DefinePlayerCharacter). See
    # content.npc.neutralize_player_audio_cruft.
    eb = _npc.neutralize_player_audio_cruft(eb)

    # Entry camera-settle (opt-in): hold the screen black for N frames before Main_Init's reveal fade so the
    # engine's per-frame smooth-camera follower (FieldMap.CenterCameraOnPlayer, scaled by Memoria.ini
    # CameraStabilizer) converges UNSEEN -- else a large-delta warp-in (e.g. the World Hub via a New-Game/debug-warp
    # warp) visibly eases the camera to rest over a few seconds. Engine-independent (no DLL). [camera]
    # entry_settle = <frames>; ABSENT = "auto" (the synthesized-field DEFAULT, owner 2026-08-03 --
    # the scaffold/import already emit it, this covers hand-authored tomls; auto resolves to 0 =
    # byte-identical when the camera doesn't drift); explicit 0/false = off. A [[camera]] MULTICAM
    # field reads it from any of its blocks (first nonzero wins -- the settle is a Main_Init-wide
    # hold, not per-camera; it used to be silently SKIPPED on multicam, the exact scrolling class
    # that needs it most). See content.entry_settle.
    _settle = _camera_entry_settle(project.raw.get("camera"))   # [camera] dict or [[camera]] multicam list
    if _settle is None:
        _settle = "auto"
    if _settle:
        if _entry_settle.is_auto(_settle):         # "auto" = compute the hold from the warp-in delta (rung 7)
            _n = _auto_settle_frames(project, warnings)
        else:
            try:
                _n = int(_settle)
            except (TypeError, ValueError):        # any other string -- lint_entry_settle explains it; don't crash
                _n = 0
        _pre_settle = eb
        # on the template the hold sits before Main_Init's `set MAP159 = 1`, so the template's own
        # (entrylock-gated) handshake grants; elsewhere the settle closes with its own EnableMove, which must
        # not re-grant on an arrive-locked entrance (the on_entry hook owns that grant) -- gate it on the ids
        eb = _entry_settle.add_entry_settle(eb, _n, locked_entrances=_locked or ())
        if eb is _pre_settle and _n > 0 and warnings is not None:
            _msg = (f"[camera] entry_settle = {_n}: NOT applied -- Main_Init has no plain reveal "
                    f"fade to hide the wait behind (the entry will show the camera settle)")
            if _msg not in warnings:               # build_script runs once per language -- warn once
                warnings.append(_msg)

    # Area-title autohide (opt-in): a synthesized field that BG-borrows a real "area-title" room (Ice
    # Cavern, Mognet Central, ...) inherits that room's localized title OVERLAY -- which is Active by
    # default, and with no donor .eb to retire it, sits there statically claiming to be that place. The
    # World Hub borrows Mognet Central's room but is NOT Mognet Central, so `[field] hide_area_title = true`
    # hides those overlays from frame 1 (ShowTile off). The overlay range comes from `area_title_overlays`
    # (resolved at gen time, so the build never re-reads the 590 MB resources.assets); falls back to a live
    # manifest lookup keyed on the borrowed FBG. No-op if the borrow has no area title. See content.areatitle.
    if project.field.get("hide_area_title"):
        _ov = project.field.get("area_title_overlays")
        if not _ov and project.field.get("borrow_bg"):
            from . import areatitle as _at
            _rng = _at.title_range(f"FBG_N{int(project.field.get('area', 0)):02d}_{project.field['borrow_bg']}")
            _ov = list(_rng) if _rng else None
        if _ov:
            from .content import areatitle as _ati
            eb = _ati.hide(eb, min(_ov), max(_ov))

    # encounter (its after-battle handler is installed below, with every other battle source's)
    if has_encounter:
        e = project.raw["encounter"]
        # scene/scenes accept a catalog NAME as well as an id -- resolve_encounter_scenes owns that
        # (a bare int() here used to kill a name the lint had already blessed).
        _e_scene, _e_pool = resolve_encounter_scenes(e)
        # requires_flag / requires_flag_clear: the story-flag switch (content.encounter's module docstring);
        # its after-battle half is in _install_after_battle
        eb = _enc.inject_encounter(eb, scene=int(_e_scene), freq=int(e.get("freq", 255)),
                                   pattern=int(e.get("pattern", 1)),
                                   scenes=_e_pool, gate=_encounter_gate(project.raw))

    # [music] stop -- force-STOP whatever field/battle BGM is resident on room entry, unconditionally.
    # Prepended LAST among Main_Init's rel_off=0 inserts (after [startup]/[party]/the walkmesh hotfix
    # above), so its RunSoundCode(265, 0xFFFF) becomes the literal FIRST instruction Main_Init runs --
    # no earlier code can let a carried-in resident song (from the previous field, or a battle) survive
    # into this one. See content.music.add_stop_current_music for the byte-census grounding.
    if project.raw.get("music", {}).get("stop"):
        eb = _music.add_stop_current_music(eb)

    # field music (song is optional -- a [music] section with no song = no field music, skip it)
    if project.raw.get("music", {}).get("song") is not None:
        song = int(project.raw["music"]["song"])
        eb = _music.add_field_music(eb, song)

    # the after-battle handler (entry-0 tag-10 Main_Reinit): ONE install for every battle source -- an
    # armed [encounter] and a [behavior] `battle` action alike get the [deathrules] on_defeat wipe-warp
    # prologue, the field-BGM resume and the multi-camera restore (see _install_after_battle). Decided
    # from the RAW tree because the behavior compiles later; the [behavior] block below refuses a
    # compiled tree that disagrees.
    if _starts_battles(project.raw):
        eb = _install_after_battle(eb, project, cam_restore,
                                   _tile_starts + b"".join(_mechanism.replay_block(m) for m in _mechs),
                                   rearm=_held_reattach + _after_battle_rearm)

    # [behavior] -- compile the field's behavior trees (content.behavior) and install them
    # LAST: each unit's tag-1 standby becomes its duty walk, dispatch/nudge bodies are added
    # (slot indices stay stable), the central ticker is seated + activated, and Main_Init
    # gains the blackboard reset. Installed after every other injection so nothing later
    # reshapes the unit entries. Each language build constructs the SAME FieldBehavior
    # (identical order -> identical GLOB allocation -> identical bytes across languages).
    if _behaviortoml.table(project.raw):
        from .content import behavior as _behavior
        # The WIDE-band belt (campaign lint (e2b) is the primary guard; this catches any path that
        # assigns a per-member flag window without passing lint_campaign): wide allocations (flags
        # 9520-9759 + bytes 1220-1989) live inside the campaign lane, so compiling them for a member
        # with a flag window corrupts SIBLING members' once-flags. Runs post-desugar, so a [siege]
        # member (which generates byte_band = "wide") is caught here too.
        if project.flag_base is not None and \
                (project.raw.get("behavior") or {}).get("byte_band") == "wide":
            raise BuildError(f'[behavior] byte_band = "wide" on a campaign member (flag window base '
                             f'{project.flag_base}): the wide Blackboard band overlaps the campaign '
                             f'per-member flag windows -- wide-band behavior/[siege] fields are '
                             f'STANDALONE-only (content/behavior.py).')
        try:
            routed = None
            if _behaviortoml.wants_autoroute(project.raw):
                # route = "auto" is the ONLY case behavior needs a walkmesh; a field
                # without the key never resolves one (byte-identical builds)
                try:
                    bh_wmesh = behavior_walkmesh(project)
                except Exception as e:
                    raise BuildError(f"[behavior]: route = \"auto\" needs a resolvable "
                                     f"walkmesh ({e})") from e
                routed = _behaviortoml.autoroute_plan(project.raw, bh_wmesh)
                if warnings is not None:
                    for line in _behaviortoml.describe_autoroute(routed, project.raw):
                        warnings.append(f"[behavior] {line}")
            floors = behavior_floor_table(project)
            if floors is not None:
                ferrs, fwarns = _behaviortoml.floor_problems(project.raw, floors)
                if ferrs:
                    raise BuildError("[behavior]: " + "; ".join(ferrs))
                if warnings is not None:
                    warnings.extend(f"[behavior] {w}" for w in fwarns)
            fb = _behaviortoml.build(
                project.raw, npc_slots=npc_slots,
                npc_txids_by_name={n.get("name"): dialogue_txids[i]
                                   for i, n in enumerate(project.raw.get("npc", []))
                                   if n.get("name") and i in dialogue_txids},
                behavior_txids=behavior_txids, routed=routed, floors=floors)
            if fb.floor_placeholder:
                raise BuildError("[behavior]: internal -- floor verbs compiled without the walkmesh floor table")
            # a behavior Battle action needs the after-battle handler, which was installed
            # above from the RAW scan (fires_battle) -- enforce here that the compiled tree
            # agrees, or a Battle would ship with no tag-10 (every object stays suspended
            # after the fight) or a battle-less field would carry a stray one
            if fb.has_battle_actions() != _behaviortoml.fires_battle(project.raw):
                raise BuildError(
                    f"[behavior]: the compiled trees {'fire a' if fb.has_battle_actions() else 'fire no'} "
                    f"battle but the raw scan (behaviortoml.fires_battle) says otherwise -- the "
                    f"after-battle handler was decided from the scan, so the two must agree")
            # button pools: resolve each pool's PARKED hire [[choice]] (matched by the
            # option that set_flags its request flag) to the region slot injected above
            pool_choice_slots = {}
            for pname, ps in fb.pool_specs.items():
                if ps.button is None:
                    continue
                ci, n = _behaviortoml.pool_menu_choice(project.raw, fb.pool_flags[pname])
                if ci is None or n != 1 or ci not in zone_choice_slots:
                    raise BuildError(f"[behavior] pool {pname!r}: expected exactly one "
                                     f"injected zone [[choice]] setting request flag "
                                     f"{fb.pool_flags[pname]} (found {n})")
                pool_choice_slots[pname] = zone_choice_slots[ci]
            eb = fb.install(eb, choice_slots=pool_choice_slots)
            if warnings is not None:
                pf = [f"{nm} -> flag {fb.bb.flag(nm)}"
                      for nm in (project.raw["behavior"].get("public_flags") or [])]
                if pf:
                    warnings.append("[behavior] public flags (wire your [[choice]] "
                                    "set_flag rows to these): " + ", ".join(pf))
                pl = [f"{nm} -> flag {idx}" for nm, idx in fb.pool_flags.items()]
                if pl:
                    warnings.append("[behavior] pool spawn-request flags (a [[choice]] "
                                    "set_flag row spawns the next pooled unit at the "
                                    "player): " + ", ".join(pl))
                pt = [f"{nm} -> vector {fb.tables[nm][0]} (guard "
                      f"{fb.tables[nm][0] + _behavior.PERSIST_GUARD_OFFSET}, check word {w})"
                      for nm, w in fb.persist_words.items() if nm not in fb._stream_keys]
                if pt:
                    warnings.append("[behavior] persistent tables (SAVE identity -- keep id, "
                                    "name and length stable or every player's copy re-seeds): "
                                    + ", ".join(pt))
                sw = fb.streams_warning()
                if sw:
                    warnings.append(sw)
                fs = fb.floor_sensors_warning()
                if fs:
                    warnings.append(fs)
        except (_behaviortoml.BehaviorTomlError, _behavior.BehaviorError) as e:
            raise BuildError(f"[behavior]: {e}") from e

    # the player's stock blob shadow (content.shadow) -- LAST, so it is sized for the model the player
    # finally wears ([player] model re-skin) and no later pass has to step around it. [[npc]]s, [[prop]]s,
    # [[chest]]s and the save points' moogles + casks got theirs at injection, above.
    _pshadow = (project.raw.get("player") or {}).get("shadow", True)
    if _stock_shadows:
        eb = _shadow.cast_player_shadow(eb, _pshadow)
    elif _pshadow is False:                     # an MCF field: off at Init, and again after every jump/climb
        eb = _shadow.keep_player_shadow_off(eb)

    # [[prop]] motion -- LAST: the daemon is armed in Main_Init right after the last mover's InitObject and THE
    # ORDER LAW is proved on these final bytes (content.motion.arm). A field with no motion never gets here.
    if _motion.any_motion(project.raw):
        try:
            eb, _mo_slot, _mo_lines = _motion.arm(eb, project.raw, _mo_seats, donor=donor_field_id(project.raw))
        except _motion.MotionError as e:
            raise BuildError(str(e)) from e
        if warnings is not None:
            for ln in _mo_lines:                     # build_script runs once per language: report once
                if ln not in warnings:
                    warnings.append(ln)
    # [photo] -- after motion: its hide functions are seated on the targets' own entries, the daemon is armed in
    # Main_Init right after the last target's InitObject, and THE ORDER LAW + the whole-script laws (CAMERA-OWNER,
    # E-POLL) are proved on these final bytes (content.photo.arm). A field with no [photo] never gets here.
    if _photo.any_photo(project.raw):
        try:
            eb, _ph_slot, _ph_lines = _photo.arm(eb, project.raw, prop_seats=_mo_seats, npc_slots=npc_slots,
                                                 donor=donor_field_id(project.raw), lang=lang)
        except _photo.PhotoError as e:
            raise BuildError(str(e)) from e
        if warnings is not None:
            for ln in _ph_lines:
                if ln not in warnings:
                    warnings.append(ln)
    return eb


def _casts_stock_shadows(project: FieldProject, warnings: list | None = None) -> bool:
    """Whether a synthesized field's actors get the stock blob shadow from the SCRIPT (content.shadow):
    true unless the field ships MapConfigData (``[field] mapconfig``: a native, editable or BG-borrow fork
    carries its donor's) -- that MCF's per-model service already shadows every actor, grafted donor objects included,
    and would overwrite a script value on the first frame, so those builds carry no size/amplifier ops and an
    ``shadow`` there has one lever, OFF (content.shadow.mcf_ops): ``false`` takes effect (stock's DisableShadow)
    and ``true`` is the MCF's own shadow, so only a ``{ size, intensity }`` table -- whose values the MCF
    overwrites -- is reported as having no effect."""
    if not project.field.get("mapconfig"):
        return True
    raw = project.raw
    def table(d):
        return isinstance((d or {}).get("shadow"), dict)
    authored = (["[player]"] if table(raw.get("player")) else []) + \
        [f"[[npc]] {n.get('name', '#' + str(i))!r}" for i, n in enumerate(raw.get("npc", [])) if table(n)] + \
        [f"[[prop]] {p.get('prop', p.get('name', '#' + str(i)))!r}" for i, p in enumerate(raw.get("prop", []))
         if table(p)] + \
        [f"[[chest]] #{i}" for i, ch in enumerate(raw.get("chest", [])) if table(ch)] + \
        [f"[[savepoint]] #{i}" for i, sp in enumerate(raw.get("savepoint", [])) if table(sp)]
    if authored and warnings is not None:
        msg = (f"{', '.join(authored)} shadow: size/intensity ignored -- this field ships MapConfigData "
               f"([field] mapconfig), whose per-model shadow service sets every actor's size and intensity "
               f"itself (`shadow = false` still switches a shadow off)")
        if msg not in warnings:                    # build_script runs once per language -- warn once
            warnings.append(msg)
    return False


def mapconfig_bytes(project: FieldProject, warnings: list | None = None):
    """The MapConfigData the build ships as ``EVT_<name>.bytes``, or None when the field declares none.

    ``[field] mapconfig`` VERBATIM -- unless the walkmesh is a reshaped ``.obj`` whose rebuild RENUMBERED the
    donor's floors. The MCF's per-floor lights key on the BGI floor index the actor stands on
    (``fldmcf.ff9fieldMCFGetLightByCharFloor`` <- ``FieldMapActorController.activeFloor``), and
    ``bgi.build`` numbers floors in first-seen face order: delete ``o floor_1`` of three and ``floor_2``
    becomes floor 1, lit with floor 1's colour and shadow. So the lights are re-keyed through the floor
    NAMES both exporters write (``o floor_<donor index>``). The unedited round-trip is the identity on all
    816 shipping walkmeshes -- shipped verbatim, byte for byte -- as is a ``[walkmesh] bgi`` (verbatim).
    A BG-borrow fork ships verbatim whatever its ``[walkmesh]`` says: it ships no walkmesh, the engine runs
    it on the borrowed donor's own ``.bgi``, so every floor index is the donor's."""
    mc = project.field.get("mapconfig")
    if not mc:
        return None
    data = project.path(mc).read_bytes()
    if project.field.get("borrow_bg") and not project.field.get("bgs"):   # build_field's order: bgs wins
        return data
    wm = project.raw.get("walkmesh", {}) or {}
    if wm.get("bgi") or not wm.get("obj"):                # resolve_walkmesh's own order: bgi ships verbatim
        return data
    floor_map = _donor_floor_map(project.path(wm["obj"]))
    if floor_map is None:
        return data
    lost = sorted(_mapconfig.lit_floors(data) - set(floor_map))
    if lost and warnings is not None:
        msg = (f"[field] mapconfig: donor floor(s) {lost} have their own light but no floor in the reshaped "
               f"walkmesh.obj any more -- their light is dropped; floors not named `floor_<donor index>` "
               f"take the room's default light")
        if msg not in warnings:
            warnings.append(msg)
    return _mapconfig.remap_light_floors(data, floor_map)


def behavior_floor_table(project: FieldProject):
    """The SHIPPED walkmesh's floors, for resolving ``[behavior]`` on_floor values -- ``None`` unless the field
    uses the floor sensor (``behaviortoml.wants_floors``), so no other build ever reads its walkmesh for this
    (byte identity). Follows :func:`resolve_walkmesh`'s precedence: a borrow runs the donor's mesh (its floor
    count from the sibling ``walkmesh.bgi`` / ``[walkmesh] reference`` when present), ``[walkmesh] bgi`` ships
    its file, ``[walkmesh] obj`` names its floors by the o/g lines (BUILT order: first appearance among faces),
    and a quad / auto mesh is one nameless floor."""
    if not _behaviortoml.wants_floors(project.raw):
        return None
    wm = project.raw.get("walkmesh", {}) or {}
    if project.field.get("borrow_bg"):
        m = _borrow_walkmesh(project)
        if m is None:                                # a hand-written borrow: the extract cache next to its
            cb = (project.raw.get("camera") or {}).get("borrow")    # [camera] borrow .bgx holds the donor mesh
            try:
                p = project.path(cb).parent / "walkmesh.bgi" if isinstance(cb, str) and cb else None
            except (BuildError, ValueError):         # an unresolvable camera path (PathTraversalError): no mesh
                p = None
            if p is not None and p.is_file():
                m = bgi.BgiWalkmesh.from_bytes(p.read_bytes())
        return _behaviortoml.FloorTable({}, len(m.floors) if m is not None else None,
                                        f"the borrowed walkmesh of {project.field['borrow_bg']}")
    if wm.get("bgi"):
        m = bgi.BgiWalkmesh.from_bytes(project.path(wm["bgi"]).read_bytes())
        return _behaviortoml.FloorTable({}, len(m.floors), f"[walkmesh] bgi {wm['bgi']}")
    if wm.get("obj"):
        names = bgi.obj_floor_names(project.path(wm["obj"]))
        return _behaviortoml.FloorTable({n: i for i, n in enumerate(names) if n is not None}, len(names),
                                        f"[walkmesh] obj {wm['obj']}")
    return _behaviortoml.FloorTable({}, 1, "[walkmesh] quad" if wm.get("quad") else "the auto walkmesh")


def behavior_walkmesh(project: FieldProject):
    """The walkmesh ``[behavior]`` ``route = "auto"`` routes over — the field's own
    ``[walkmesh] bgi``/``reference`` when it ships one, else the resolved built
    walkmesh. ONE resolver shared by the build and ``behavior lint`` so what's
    checked == what's compiled."""
    from .scene import bgi as _bgi
    wm_cfg = project.raw.get("walkmesh", {}) or {}
    ref = wm_cfg.get("bgi") or wm_cfg.get("reference")
    wm_bytes = (project.path(ref).read_bytes() if ref
                else resolve_walkmesh(project, resolve_cameras(project)[0]))
    return _bgi.BgiWalkmesh.from_bytes(wm_bytes)


def _actor_token(actor_npc):
    """The animation-catalog model token for a cutscene actor NPC (its ``preset``), or ``None`` when the
    actor is not one of the 8 playable characters -- then :func:`_resolve_actor_animation` falls through
    to the actor's MODEL."""
    preset = (actor_npc.get("preset") or actor_npc.get("archetype")) if actor_npc else None
    return preset if preset in _animations.TOKENS else None


def _actor_model(project, who, actor_npc):
    """The MODEL a cutscene actor wears, through the ONE precedence the build already spends
    (:func:`ff9mapkit.blockmodel.resolve_block_model`): an ``[[npc]]``'s archetype/preset/model, or --
    for ``who == "player"`` -- the ``[player] model``, whose absence means the cloned stock avatar
    (Zidane). ``strict=False``: an unresolvable model name is ``validate``'s fatal, not this
    resolver's, and it must not turn a gesture lookup into a stack trace."""
    if who == "player":
        return _blockmodel.resolve_block_model(project.raw.get("player") or {}, kind="player",
                                               strict=False).model
    if actor_npc is None:
        return None
    return _blockmodel.resolve_block_model(actor_npc, strict=False).model


def _resolve_model_gesture(mid, action):
    """A gesture NAME on a plain MODEL actor (no playable preset) -> the clip id it plays.

    OWN-FORM clips first (THE CROSS-FORM CLIP TRAP: a different form code is a different skeleton, and a
    one-shot played across forms twists the model in-game), then the five MOVEMENT slots
    (:func:`ff9mapkit.catalog.npc_anims`), which are the one place the any-form join is proven. A name
    only the cross-form join could answer is REFUSED, naming the own-form alternatives -- silently
    playing it is exactly the defect ``[[prop]] pose`` was carrying."""
    key = _animations.normalize_action(action)         # THE ONE alias table (animations.CORE)
    own = _catalog.own_form_gestures(mid)
    if key in own:
        return own[key]
    slot = next((s for s, act in _catalog.NPC_SLOT_ACTION.items() if act == key), None)
    mv = _catalog.npc_anims(mid) or {}
    if slot is not None and slot in mv:
        return mv[slot]
    rig = _catalog.model(mid)
    name = rig.name if rig else str(mid)
    cross = _catalog.animations_for_model(mid)
    if key in cross:
        raise ValueError(
            f"animation {action!r} is a CROSS-FORM clip for {name} "
            f"({_catalog.animation_name(cross[key])}) -- a different form code is a different skeleton, "
            f"so a one-shot played across forms poses the model wrong in-game. Own-form gestures: "
            f"{', '.join(sorted(own)) or 'none'}.")
    hints = _difflib.get_close_matches(key, own, n=6, cutoff=0.4)
    extra = (f" Did you mean: {', '.join(hints)}?" if hints else
             f" Run `ff9mapkit models {name}` to list what it can play.")
    raise ValueError(f"unknown animation {action!r} for {name}.{extra}")


def _resolve_actor_animation(project, who, actor_npc, action):
    """One cutscene ``animation`` NAME -> a clip id, for EITHER kind of actor. Shared by the build and
    :func:`_validate_conductor`, so what lints is what compiles.

    A playable-PRESET actor resolves exactly as it always did (``animations.resolve`` on the character
    token), so every shipped scene stays byte-identical. Anything else -- a plain model NPC, an
    archetype NPC, or ``"player"`` -- now resolves through the model that actor WEARS instead of
    erroring; that limitation was FORMAT.md's documented gap."""
    token = _actor_token(actor_npc)
    if token is not None:
        return _animations.resolve(token, action)
    mid = _actor_model(project, who, actor_npc)
    if mid is None:
        raise ValueError(f"cutscene animation {action!r} is a name, but actor {who!r} has neither a "
                         f"playable preset nor a model to resolve it against -- use a numeric anim id, "
                         f"or give that block a preset / model.")
    return _resolve_model_gesture(mid, action)


def _validate_window_scene(cs, problems, lbl="[cutscene]"):
    """Validate the MULTI-WINDOW verbs of one cutscene block (either flavor -- they are conductor-level).

    An async window is a resource the script owns, and the two ways to leak it are both silent in a
    build: a window left open outlives the scene on screen, and a HELD (``[TIME=-1]``) window left open
    can never be dismissed by the player at all. So the ledger here is the window-side twin of the
    lock-hygiene lint: walk the steps, track which ids are live, and report what is still live at the
    end. A ``wait_window`` counts as a close (it blocks until the window goes, so past it the id is
    gone), and re-issuing an id replaces rather than stacks."""
    steps = [s for s in (cs.get("steps") or []) if isinstance(s, dict)]
    live, held = {}, {}                      # window id -> step index that opened it / held it
    for k, s in enumerate(steps):
        if "open" in s:
            w = s.get("window", 1)
            if not isinstance(w, int) or isinstance(w, bool) or not 0 <= w <= 7:
                continue                     # the attribute sweep already reported the bad id
            live[w] = k
            if s.get("hold"):
                held[w] = k
            else:
                held.pop(w, None)
        elif "close" in s or "wait_window" in s:
            w = s.get("close", s.get("wait_window"))
            if isinstance(w, int) and not isinstance(w, bool):
                if w not in live and 0 <= w <= 7:
                    verb = "close" if "close" in s else "wait_window"
                    problems.append(f"{lbl} step {k}: {verb} = {w} but this scene never opens window "
                                    f"{w} -- a stray close is a no-op, and a stray wait_window returns "
                                    f"immediately (so it does NOT hold the scene the way it reads).")
                if "wait_window" in s and w in held:
                    problems.append(f"{lbl} step {k}: wait_window = {w} on a window opened with "
                                    f"hold = true HANGS -- `hold` inhibits the dismiss button, so the "
                                    f"window the wait is waiting for can never be dismissed. Use "
                                    f"{{ close = {w} }}, or drop hold so the player can dismiss it.")
                live.pop(w, None)
                held.pop(w, None)
        # ★ THE BROADCAST-CONFIRM LAW (bench 30603 round 1, traced to DialogManager.cs:335-341). A
        # confirm press is delivered to EVERY active dialog -- `foreach (Dialog d in activeDialogList)
        # d.OnKeyConfirm(go)` -- there is no focused or topmost window. Each one then closes itself
        # unless `ignoreInputFlag` is set, and that field IS `FlagButtonInh`, which ONLY the [TIME]
        # and [NFOC] tags ever write. So an unheld async window does not survive the next dismissal
        # of ANY other window: the press that advances the dialogue takes the hint down with it.
        blocking = ("say" in s) or ("wait_window" in s)
        if blocking:
            waited = s.get("wait_window")
            for w, ok in sorted(live.items()):
                if w in held or w == waited:
                    continue
                verb = "say" if "say" in s else f"wait_window = {waited}"
                problems.append(
                    f"{lbl} step {k}: window {w} (opened at step {ok}) is still up when this "
                    f"{verb} waits for a dismissal, and it is not held -- a confirm press goes to "
                    f"EVERY open window at once, so the press that advances this line also closes "
                    f"window {w}. Add hold = true to the step-{ok} open (it is already closed later, "
                    f"or the ledger will say so).")
    for w, k in sorted(held.items()):
        problems.append(f"{lbl} step {k}: open ... hold = true on window {w} is never closed -- "
                        f"`hold` sets [TIME=-1], which INHIBITS the dismiss button, so nothing in the "
                        f"game can take that window off the screen. Add {{ close = {w} }} later in "
                        f"the scene (stock's unison closes both windows itself), or drop hold.")
    for w, k in sorted(live.items()):
        if w in held:
            continue                          # already reported above, and more precisely
        problems.append(f"{lbl} step {k}: window {w} is opened and never closed -- an async window "
                        f"outlives the scene and stays on screen. Add {{ close = {w} }} or "
                        f"{{ wait_window = {w} }} (the player's dismissal), or use `say` instead, "
                        f"which opens and waits in one blocking op.")
    # A signal wait spins for its whole timeout unless something raises the signal. Sources: an [INCS]
    # or [SIGL=n] inside a say/open line in this scene, or a set_signal step. A source in ANOTHER
    # object is legitimate (stock's unison has each speaker's own entry open its own window), so this
    # can only be a warning-shaped message, never a refusal.
    waits = [(k, s["wait_signal"]) for k, s in enumerate(steps) if "wait_signal" in s]
    if waits:
        def _reach_before(stop):
            """The signal value this scene's own steps can have reached by step ``stop``. Only the
            steps BEFORE the wait count -- stock's own cleanup re-zeroes the signal AFTER each
            handshake, and folding that in would read as 'no source' on a correct scene."""
            v, seen = 0, False
            for s in steps[:stop]:
                sg = s.get("signal")
                if "set_signal" in s and isinstance(s["set_signal"], int):
                    v, seen = s["set_signal"], True
                elif sg is True or (isinstance(sg, str) and sg.strip() == "+"):
                    v, seen = v + 1, True
                elif isinstance(sg, int) and not isinstance(sg, bool):
                    v, seen = (sg if sg >= 0 else v + 1), True
            return v, seen
        for k, target in waits:
            reach, has_source = _reach_before(k)
            if not isinstance(target, int) or isinstance(target, bool):
                problems.append(f"{lbl} step {k}: wait_signal must be an int (the signal value to "
                                f"wait for); got {target!r}")
            elif not has_source:
                problems.append(f"{lbl} step {k}: wait_signal = {target} but no line in this scene "
                                f"carries a `signal` tag and no step sets one, so this wait can only "
                                f"end by timing out. Add signal = \"+\" to the say/open lines it is "
                                f"waiting on (or drop the wait).")
            elif reach < target:
                problems.append(f"{lbl} step {k}: wait_signal = {target} but this scene's own lines "
                                f"only reach {reach} -- unless another object raises it, the wait "
                                f"will burn its full timeout before continuing.")
        for k, s in enumerate(steps):
            to = s.get("timeout")
            if "wait_signal" in s and to is not None and (isinstance(to, bool)
                                                          or not isinstance(to, int) or to < 1):
                problems.append(f"{lbl} step {k}: timeout must be a positive frame count "
                                f"(stock seeds every guarded signal wait to "
                                f"{_cutscene.SIGNAL_GUARD_FRAMES}); got {to!r}")


def triggered_scenes(cs_blocks) -> list:
    """The scenes of a field that WAIT for the player instead of playing on entry -- ``trigger = { npc = "<name>" }``
    (a talk) or ``trigger = { zone = [...] }`` (a floor zone, walked into or pressed in) -- in author order, as
    ``(block_index, trigger, (waiting_bit, go_bit))``: the j-th one takes :func:`conductor.talk_scene_bits` (j).
    One owner of the numbering: the arm (talk preempt or zone region) and the conductor's wait read the same pair."""
    out = []
    for k, cs in enumerate(cs_blocks):
        trig = cs.get("trigger")
        if (isinstance(trig, dict) and cs.get("actors")
                and (isinstance(trig.get("npc"), str) or isinstance(trig.get("zone"), list))):
            out.append((k, trig, _conductor.talk_scene_bits(len(out))))
    return out


def _validate_talk_trigger(project, cs, problems, lbl="[cutscene]", cast=None):
    """``trigger = { npc = "<name>" }``: the scene waits for the player to talk to that NPC instead of playing on
    entry. Rules: a cast scene (the conductor owns the handshake), an existing [[npc]] (not "player"), a scene that
    holds control, a synthesized field, and at most MAX_TALK_SCENES per field."""
    trig = cs.get("trigger")
    shape = (f"{lbl} trigger must be {{ npc = \"<npc name>\" }} (a talk starts the scene) or {{ zone = [[x, z], "
             f"...] }} (a floor zone does; add on = \"press\" for the action button)")
    if not isinstance(trig, dict) or (("npc" in trig) == ("zone" in trig)):
        problems.append(f"{shape} -- got {trig!r}")
        return
    if "npc" in trig:
        extra = set(trig) - {"npc"}
        if extra or not isinstance(trig.get("npc"), str):
            problems.append(f"{shape} -- a talk trigger takes only npc (got {trig!r})")
            return
        name = trig["npc"]
        if name not in {n.get("name") for n in project.raw.get("npc", [])}:
            problems.append(f"{lbl} trigger npc {name!r} is not a defined [[npc]] name -- the scene starts when the "
                            f"player talks to that NPC")
        hint = f'actors = ["{name}", ...]'
    else:
        extra = set(trig) - {"zone", "on", "bubble"}
        z = trig.get("zone")
        if extra:
            problems.append(f"{shape} -- a zone trigger takes zone, on and bubble (got {sorted(extra)})")
        if (not isinstance(z, list) or len(z) not in (4, 5)
                or not all(isinstance(p, list) and len(p) == 2
                           and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in p) for p in z)):
            problems.append(f"{lbl} trigger zone must be 4 or 5 [x, z] points (the floor area), got {z!r}")
        on = trig.get("on", "walk")
        if on not in ("walk", "press"):
            problems.append(f"{lbl} trigger on must be \"walk\" (stepping into the zone starts the scene, the "
                            f"default) or \"press\" (the action button in it does), got {on!r}")
        if "bubble" in trig and (on != "press" or not isinstance(trig["bubble"], bool)):
            problems.append(f"{lbl} trigger bubble = true shows the \"!\" over a press zone -- it needs "
                            f"on = \"press\" and a true/false value")
        hint = 'actors = ["player", ...]'
    if not cast:
        problems.append(f"{lbl} trigger needs a cast scene -- add {hint}; a line with nothing else is an "
                        f"[[npc]]'s dialogue or an [[event]] message")
    if not cs.get("owns_control", True):
        problems.append(f"{lbl} trigger needs owns_control (the default) -- the talk locks the player for the "
                        f"scene; a scene that plays with the player free can't start from a talk")
    if project.raw.get("verbatim_eb"):
        problems.append(f"{lbl} trigger is not built for a verbatim fork yet -- the donor's own talk functions "
                        f"run whole there; a synthesized field only")
    n_talk = sum(1 for b in _cutscene.blocks(project.raw.get("cutscene")) if "trigger" in b)
    if n_talk > _conductor.MAX_TALK_SCENES:
        problems.append(f"{lbl} a field holds at most {_conductor.MAX_TALK_SCENES} talk-started scenes "
                        f"(this one has {n_talk})")


def _validate_conductor(project, cs, problems, lbl="[cutscene]"):
    """Validate a CAST cutscene (``actors = [...]``, the conductor -- #13 v3's one actor mechanism): each
    cast name = an ``[[npc]]`` or ``"player"``; steps = ``say`` / ``wait`` / ``set_flag`` (conductor-level;
    ``say`` with an ``actor`` tag is attributed) + ``walk`` / ``path`` / ``teleport`` / ``face_player`` /
    ``animation`` / ``turn`` (actor steps -- each needs an ``actor`` tag, except a cast of ONE, where an
    untagged actor step defaults to the sole member)."""
    cast = [str(a) for a in (cs.get("actors") or [])]
    npc_names = {n.get("name") for n in project.raw.get("npc", [])}
    for nm in cast:
        if nm != "player" and nm not in npc_names:
            problems.append(f"{lbl} cast member {nm!r} is not a defined [[npc]] name -- add an [[npc]] "
                            f"named {nm!r}, or take it out of the cast (actors); \"player\" is always "
                            f"allowed")
    known = set(cast) | {"player"}
    sole = cast[0] if len(cast) == 1 else None
    cast_words = ", ".join(cast)
    global_keys = ("say", "wait", "set_flag") + _cutscene.WINDOW_STEP_KINDS + _cutscene.EFFECT_STEP_KINDS
    actor_keys = ("walk", "path", "teleport", "face_player", "animation", "turn", "hide", "show", "stand",
                  "draw", "sheathe")
    npc_by_name = {n.get("name"): n for n in project.raw.get("npc", [])}
    move_reg = _position_registry(project)
    steps = cs.get("steps")
    if not isinstance(steps, list) or not steps:
        problems.append(f"{lbl} has no steps -- add at least one "
                        f"(steps = [ {{actor = \"...\", say = \"...\"}}, ... ])")
        return
    for k, s in enumerate(steps):
        present = [key for key in global_keys + actor_keys if key in s]
        if not present:
            problems.append(f"{lbl} step {k} has no action -- give it exactly one: "
                            f"{', '.join(global_keys + actor_keys)}")
            continue
        if len(present) > 1:
            problems.append(f"{lbl} step {k} has more than one action ({', '.join(present[:-1])} and "
                            f"{present[-1]}) -- a step does exactly one thing; split it into separate "
                            f"steps")
            continue
        act, who = present[0], s.get("actor", sole if present[0] in actor_keys else None)
        # say/open take an OPTIONAL actor (it attributes the window -- WindowSyncEx/WindowAsyncEx);
        # only validate the name when one is given, since an unattributed line is legitimate narration.
        if (act in actor_keys or (act in _cutscene.TEXT_STEP_KINDS and who is not None)):
            if who is None:
                problems.append(f"{lbl} step {k} ({act}) needs to say who does it -- set actor = "
                                f"\"<name>\" to a cast member ({cast_words}) or \"player\"; only a "
                                f"cast of one can leave it out")
            elif who not in known:
                problems.append(f"{lbl} step {k}: {who!r} is not in the cast ({cast_words}) -- add "
                                f"{who!r} to the cast (actors), or give the step to a cast member or "
                                f"\"player\"")
        _effect_step_problems(s, act, f"{lbl} step {k}", problems, project)
        if act in _conductor.VISIBILITY_STEP_KINDS and s.get(act) is not True:
            problems.append(f"{lbl} step {k}: {act} takes no value -- write {act} = true "
                            f"(got {act} = {s.get(act)!r})")
        if act in _conductor.HELD_STEP_KINDS:              # draw / sheathe: what the actor holds
            _h = (npc_by_name.get(who) or {}).get("holds")
            if s.get(act) is not True:
                problems.append(f"{lbl} step {k}: {act} takes no value -- write {act} = true")
            elif _h is None or (isinstance(_h, list) and len(_h) != 1):
                problems.append(f"{lbl} step {k}: {act} shows or hides what {who!r} holds, so {who!r} must be an "
                                f"[[npc]] with holds = one prop (holds = \"sword\"); add sheathed = true to "
                                f"have it start out of sight. The player holds nothing a scene can draw")
        for _clip in (("animation",) if act == "animation" else ("stand", "via") if act == "stand" else ()):
            a = s.get(_clip)
            if isinstance(a, str) and not a.strip().isdigit():
                try:                                       # the SAME resolver the build runs, so a name
                    _resolve_actor_animation(project, who,  # that lints clean cannot die mid-build
                                             npc_by_name.get(who), a)
                except ValueError as e:
                    problems.append(f"{lbl} step {k}: {e}")
        if s.get("out_of") is not None:                    # steps OUT of a character (the reverse of into)
            lead = str(s["out_of"]).lstrip("@")
            tname = s.get("walk")
            tname = tname.lstrip("@") if isinstance(tname, str) else None
            if act != "walk" or lead not in _object_names(project) or lead == who:
                problems.append(f"{lbl} step {k}: out_of goes on a walk and names the character the actor steps "
                                f"out of (out_of = \"player\" or another [[npc]])")
            elif tname in _object_names(project) or s.get("into"):
                problems.append(f"{lbl} step {k}: a walk out_of a character goes to a point or a marker, not to "
                                f"another character")
        into = s.get("into")                               # walk INTO a character (stock's flags-7 walk)
        if into is not None:
            tname = s.get("walk")
            tname = (tname[1:] if tname.startswith("@") else tname) if isinstance(tname, str) else None
            if into not in (True, False):
                problems.append(f"{lbl} step {k}: into takes true or false (got {into!r})")
            elif into and (act != "walk" or tname not in _object_names(project)):
                problems.append(f"{lbl} step {k}: into = true goes on a walk to a character (walk = "
                                f"\"@player\" or an [[npc]] name): the actor walks INTO that character's "
                                f"own spot and vanishes there")
            elif into and tname == who:
                problems.append(f"{lbl} step {k}: {who!r} cannot walk into itself")
        for mk in ("walk", "teleport"):                    # a named move target must resolve to a point
            if mk == act and isinstance(s.get(mk), str):
                try:
                    _resolve_point(s[mk], move_reg)        # [x, z] or a known marker/NPC name
                except ValueError as e:
                    problems.append(f"{lbl} step {k}: {e}")
        if act == "path":
            if not isinstance(s.get("path"), list) or not s["path"]:
                problems.append(f"{lbl} step {k}: path needs at least one waypoint")
            else:
                for elem in s["path"]:
                    if isinstance(elem, str):
                        try:
                            _resolve_point(elem, move_reg)
                        except ValueError as e:
                            problems.append(f"{lbl} step {k}: {e}")
        # (a step's tail/style/window are validate()'s window-attribute sweep's -- one owner)
    # parallel beats (with_prev): a step marked with_prev runs together with the preceding beat. Only
    # walk/path/animation/turn can run in parallel (say/wait/set_flag/teleport/face_player are sequential),
    # the group leader must be one of those too, and no actor may act twice in a group (one execution context).
    if steps[0].get("with_prev"):
        problems.append(f"{lbl} step 0 can't run together with the previous step (with_prev) -- there "
                        f"isn't one; turn it off")
    _par_ok = PARALLEL_STEP_KINDS

    def _kind(s):                                          # "(say)" -- the step's one action, if it has one
        acts = [key for key in global_keys + actor_keys if key in s]
        return f" ({acts[0]})" if len(acts) == 1 else ""
    for g in _conductor.group_parallel(steps):
        for k, s in g:                                     # a following camera needs its walker beside it
            if "camera" in s and s.get("follow"):
                who = str(s["camera"]).strip().lstrip("@") if isinstance(s["camera"], str) else None
                if who is None or not any(m.get("actor", sole) == who and ("walk" in m or "path" in m)
                                          and not m.get("into") for _, m in g):
                    problems.append(f"{lbl} step {k}: a camera that follows (follow = true) names a cast member "
                                    f"who walks in the same moment -- put it with_prev beside {who or 'an actor'!s}'s "
                                    f"walk or path (a walk to a character, or into one, cannot be followed)")
        if len(g) < 2:
            continue
        lead_k, lead_s = g[0]
        lead_act = next((key for key in _par_ok if key in lead_s), None)
        if lead_act is None:
            problems.append(f"{lbl} step {lead_k}{_kind(lead_s)} can't have the next step run together "
                            f"with it (with_prev on step {g[1][0]}) -- only walk, path, animation, "
                            f"turn and camera can run together; make step {lead_k} one of those, or turn it off on "
                            f"step {g[1][0]}")
        seen = {lead_s.get("actor", sole): lead_k} if lead_act and lead_act != "camera" else {}
        for k, s in g[1:]:
            act = next((key for key in _par_ok if key in s), None)
            if act is None:
                problems.append(f"{lbl} step {k}{_kind(s)} can't run together with the previous step "
                                f"(with_prev) -- only walk, path, animation, turn and camera can; turn it off "
                                f"on this step")
                continue
            if act == "camera":                            # the view, not an actor: never "acts twice"
                continue
            who = s.get("actor", sole)
            if who is None:                                # "needs to say who does it" covers it
                continue
            if who in seen:
                problems.append(f"{lbl} step {k}: {who!r} already acts in this moment (step {seen[who]}) "
                                f"-- one actor can't do two things at once; turn off \"runs together "
                                f"with the previous step\" (with_prev) here, or give the step to "
                                f"another cast member")
            seen.setdefault(who, k)


def _effect_step_problems(s: dict, act: str, where: str, problems: list, project=None) -> None:
    """The value rules of a ``shake`` / ``sound`` / ``flash`` / ``camera`` step (both scene flavors); ``strength``
    only on a shake, ``back`` and ``color`` only on a flash, ``frames`` and ``height`` only on a camera."""
    def _int(v):
        return isinstance(v, int) and not isinstance(v, bool)
    if act == "battle":
        v = s.get("battle")
        if not _int(v) or not 1 <= v <= 32767:
            problems.append(f"{where}: battle = a battle scene's id (1-32767; a forked scene's own id, or a stock "
                            f"one from `ff9mapkit scenes`), got {v!r}")
    for sub in ("frames", "height"):
        if sub in s and act != "camera":
            problems.append(f"{where}: {sub} belongs to a camera step, not {act}")
    if act == "camera":
        v = s.get("camera")
        n = s.get("frames", _cutscene.CAMERA_DEFAULT_FRAMES)
        if not _int(n) or not 1 <= n <= _cutscene.CAMERA_MAX_FRAMES:
            problems.append(f"{where}: frames = how long the camera takes to get there, 1-"
                            f"{_cutscene.CAMERA_MAX_FRAMES} (30 is a second), got {n!r}")
        if "height" in s and (not _int(s["height"]) or _camera_is_home(v)):
            problems.append(f"{where}: height = how far above the floor to look, in world units (an integer), and only "
                            f"on a camera that pans to a place, got {s['height']!r}")
        if _camera_is_home(v):
            pass
        elif isinstance(v, (list, tuple)):
            if len(v) != 2 or not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v):
                problems.append(f"{where}: camera = a place: a marker or NPC name, or [x, z]; \"player\" glides back to "
                                f"the player -- got {v!r}")
        elif isinstance(v, str) and project is not None:
            try:
                _resolve_point(v, _position_registry(project))
            except ValueError as e:
                problems.append(f"{where}: camera {e}")
        elif not isinstance(v, str):
            problems.append(f"{where}: camera = a place: a marker or NPC name, or [x, z]; \"player\" glides back to the "
                            f"player -- got {v!r}")
    if "strength" in s and act != "shake":
        problems.append(f"{where}: strength belongs to a shake step (how far the screen moves), not {act}")
    for sub in ("back", "color"):
        if sub in s and act != "flash":
            problems.append(f"{where}: {sub} belongs to a flash step, not {act}")
    if act == "flash":
        fm = _cutscene.FLASH_MAX_FRAMES
        for key, v in (("flash", s.get("flash")), ("back", s.get("back", s.get("flash")))):
            if not _int(v) or not 1 <= v <= fm:
                problems.append(f"{where}: {key} = how many frames the screen takes to "
                                f"{'light up' if key == 'flash' else 'come back'}, 1-{fm} (8 is quick, 24 the "
                                f"game's usual), got {v!r}")
        c = s.get("color", list(_cutscene.FLASH_WHITE))
        if not (isinstance(c, list) and len(c) == 3 and all(_int(x) and 0 <= x <= 255 for x in c)):
            problems.append(f"{where}: color = the flash's colour as [red, green, blue], each 0-255 (default "
                            f"[255, 255, 255], white), got {c!r}")
    if act == "shake":
        v = s.get("shake")
        if not _int(v) or not 1 <= v <= _cutscene.SHAKE_MAX_FRAMES:
            problems.append(f"{where}: shake = how many frames the screen shakes, 1-{_cutscene.SHAKE_MAX_FRAMES} "
                            f"(30 frames is one second), got {v!r}")
        st = s.get("strength", _cutscene.SHAKE_DEFAULT_STRENGTH)
        if not _int(st) or not 1 <= st <= _cutscene.SHAKE_MAX_STRENGTH:
            problems.append(f"{where}: strength = how many pixels the screen moves each way, "
                            f"1-{_cutscene.SHAKE_MAX_STRENGTH} (default {_cutscene.SHAKE_DEFAULT_STRENGTH}, "
                            f"stock's own), got {st!r}")
    elif act == "sound":
        v = s.get("sound")
        if not _int(v) or not 0 <= v <= 0xFFFF:
            problems.append(f"{where}: sound = a sound effect id 0-65535 (`ff9mapkit sfx-list` lists them), "
                            f"got {v!r}")


# Which step kinds may run IN PARALLEL with the preceding beat (`with_prev = true`). say/wait/set_flag are
# sequential barriers by definition; teleport/face_player are instantaneous, so parallelizing them is
# meaningless. Module-level (not a local) so an AUTHORING surface can enable its with_prev control from the
# compiler's own rule instead of a copy that drifts -- `editor.forms.PARALLEL_STEPS` is fenced against this.
PARALLEL_STEP_KINDS = ("walk", "path", "animation", "turn", "camera")

_ACTOR_STEP_KINDS = ("walk", "path", "teleport", "face_player", "animation", "turn",
                     "hide", "show", "stand", "draw", "sheathe")                        # need an actor
_MOVE_STEP_KINDS = ("walk", "path", "teleport", "face_player")                          # tag-called kinds


def _pseudo_player_npc(project):
    """A minimal npc-shaped dict for the ``"player"`` cast member, so the shared movement resolvers (which
    key on ``actor_npc['pos']``) can chain the player's position from the spawn."""
    sp = project.raw.get("player", {}).get("spawn")
    return {"name": "player", "pos": [int(sp[0]), int(sp[1])]} if sp else None


def _resolve_conductor_steps(steps, project, cast=(), walkmesh=None, beat=None):
    """Resolve a cast cutscene's steps for the conductor (#13 v3 -- the ONE actor mechanism):

    * a cast of ONE: an actor step (walk/path/teleport/face_player/animation/turn) missing its ``actor``
      tag defaults to the sole cast member -- so a migrated single-actor scene needs no per-step edits;
    * ``animation`` names -> numeric ids via THAT step's actor model (per-step, a cast names actors per step);
    * movement targets (markers / ``@player`` / npc names, with the walk-up-to approach offset) resolved and
      blocked walks AUTO-ROUTED per actor: each actor's movement steps are extracted as an ordered sublist,
      run through the same :func:`_resolve_move_steps` + :func:`_autoroute_steps` pipeline the single-actor
      lane used (positions chain per actor), and spliced back in place. A routed walk becomes a ``path``.

    ``beat`` = the scene's exact firing ScenarioCounter (:func:`_scene_beat`): NPCs whose rotating-cast
    window excludes it never coexist with the scene and are not routing obstacles."""
    npc_by_name = {n.get("name"): n for n in project.raw.get("npc", [])}
    out = _resolve_camera_steps(steps, project)            # camera targets -> canvas points (the room's camera)
    if len(cast) == 1:                                     # the sole-actor default (migration ergonomics)
        out = [({**s, "actor": cast[0]} if (any(k in s for k in _ACTOR_STEP_KINDS) and "actor" not in s)
                else s) for s in out]
    for i, s in enumerate(out):                            # animation names -> ids (per-step actor model)
        for key in ("animation", "stand", "via"):          # (a `stand` pose and its `via` are clips of the same catalog)
            a = s.get(key)
            if a is not None and not isinstance(a, bool) and not isinstance(a, int) and not str(a).strip().isdigit():
                who = s.get("actor")
                s = out[i] = {**s, key: _resolve_actor_animation(project, who, npc_by_name.get(who), a)}
    # per-actor movement resolution + autoroute (the proven single-actor pipeline, applied per cast member)
    for name in dict.fromkeys(s.get("actor") for s in out if s.get("actor")):
        actor_npc = _pseudo_player_npc(project) if name == "player" else npc_by_name.get(name)
        idxs = [i for i, s in enumerate(out)
                if s.get("actor") == name and any(k in s for k in _MOVE_STEP_KINDS)]
        if not idxs or actor_npc is None:
            continue
        sub = [out[i] for i in idxs]
        sub = _resolve_move_steps(sub, project, actor_npc)
        sub = _autoroute_steps(sub, project, walkmesh, actor_npc, beat)
        for i, s in zip(idxs, sub):
            out[i] = s
    return _resolve_camera_follow(out, project)


#: What an actor's ``Walk`` covers a tick when no ``speed`` is given: the engine's own actor default (measured in
#: the game, Highgale's Cloister 31701: 7,643 units of path in 248 ticks, the turns cut a little short).
ACTOR_WALK_SPEED = 30


def _resolve_camera_follow(steps, project):
    """``{ camera = "<actor>", follow = true, with_prev = true }`` beside that actor's ``walk`` / ``path``: the view
    keeps WITH the walker instead of gliding to where he will end. The engine's field camera follows only the
    controlled character (``FieldMap.playerController``), so stock does this with timed pans; this is that, worked
    out by the build: one LINEAR ``MoveCamera`` per leg of the resolved route (after auto-routing), to the leg's
    end, lasting the leg's length over the walk speed. A leg over 255 ticks is cut into equal pans. The step gets
    ``_cam_chain`` = ``[(canvas x, canvas y, ticks), ...]`` and holds on the last (``_cam``). Positions chain per
    actor from its ``pos`` (the player's spawn), like the walk checks. Raises ValueError when no such walk runs
    beside it; :func:`_validate_conductor` reports that first."""
    if not any(isinstance(s, dict) and "camera" in s and s.get("follow") for s in steps):
        return steps
    out = list(steps)
    c = resolve_camera(project)
    lox, hix, loy, hiy = (int(v) for v in c.viewport)
    try:
        wm = behavior_walkmesh(project)
    except Exception:                                   # noqa: BLE001 -- no walkmesh to read: aim at y = 0
        wm = None

    def canvas(x, z, height):
        fh = wm.height_at(int(x), int(z)) if wm is not None else None
        cx, cy = cam.to_canvas((float(x), (-float(fh) if fh is not None else 0.0) + float(height), float(z)), c)
        return min(max(cx, lox), hix), min(max(cy, loy), hiy)

    pos = dict(_position_registry(project))
    for group in _conductor.group_parallel(out):
        for i, s in group:
            if not ("camera" in s and s.get("follow")):
                continue
            who = str(s["camera"]).strip().lstrip("@")
            mover = next((m for _, m in group if m.get("actor") == who and ("walk" in m or "path" in m)), None)
            if mover is None or mover.get("follow") or who not in pos:
                raise ValueError(f"camera step {s!r}: follow needs {who!r} to walk (a walk to a point or a path) "
                                 f"in the same moment (with_prev)")
            start = pos[who]
            if mover.get("out_of"):                        # he steps out of a character: the walk starts THERE
                lead = str(mover["out_of"]).lstrip("@")
                start = pos.get("player" if lead == "spawn" else lead, start)
            pts = [start] + ([tuple(mover["walk"])] if "walk" in mover else [tuple(w) for w in mover["path"]])
            speed = float(mover.get("speed") or ACTOR_WALK_SPEED)
            chain, height = [], float(s.get("height", 0))
            for a, b in zip(pts, pts[1:]):
                ticks = max(1, int(round(((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5 / speed)))
                cuts = -(-ticks // 255)
                for k in range(1, cuts + 1):
                    cx, cy = canvas(a[0] + (b[0] - a[0]) * k / cuts, a[1] + (b[1] - a[1]) * k / cuts, height)
                    chain.append((int(round(cx)), int(round(cy)), max(1, ticks // cuts)))
            out[i] = {**s, "_cam": chain[-1][:2], "_cam_chain": chain}
        for _, m in group:                                 # where each mover is after this moment
            who = m.get("actor")
            if who is None or m.get("follow"):
                continue
            if "teleport" in m or "walk" in m:
                pos[who] = tuple(int(v) for v in (m.get("teleport") or m["walk"])[:2])
            elif "path" in m and m["path"]:
                pos[who] = tuple(int(v) for v in m["path"][-1][:2])
    return out


def _position_registry(project: FieldProject) -> dict:
    """name -> (x, z) for movement references in cutscenes: ``player`` / ``spawn`` (the player spawn),
    each ``[[npc]]`` by name, and each ``[[marker]]`` by name. Markers are build-time-only named points
    (placed in Blender / typed in the toml) so a cutscene can ``walk = "fountain"`` instead of raw coords."""
    reg = {}
    sp = project.raw.get("player", {}).get("spawn")
    if sp:
        reg["player"] = reg["spawn"] = (int(sp[0]), int(sp[1]))
    for n in project.raw.get("npc", []):
        if n.get("name") and n.get("pos"):
            reg[n["name"]] = (int(n["pos"][0]), int(n["pos"][1]))
    for m in project.raw.get("marker", []):
        if m.get("name") and m.get("pos"):
            reg[m["name"]] = (int(m["pos"][0]), int(m["pos"][1]))
    return reg


def _camera_is_home(v) -> bool:
    """``camera = "player"`` (or ``"@player"``): the release -- the view glides back to following the player."""
    return isinstance(v, str) and v.strip().lstrip("@") == "player"


def _resolve_camera_steps(steps, project):
    """Resolve each ``camera`` step's target to the canvas point MoveCamera scrolls the view centre to: the target's
    floor point (a marker / NPC / spawn name, or ``[x, z]``) at the walkmesh's floor height there (the engine negates
    walkmesh Y before the GTE -- imagefield.mesh_world_tris -- so the projection frame's floor is ``-height_at``; a
    room built at another height, like Highgale's tower at 1400, is 168 canvas px off at y = 0; off the mesh, 0),
    raised ``height`` world units, through the room's camera 0
    (``cam.to_canvas`` -- canvas px, MoveCamera's own space), CLAMPED to that camera's viewport box (the engine never
    clamps a scripted Y). ``camera = "player"`` resolves to the release (``_cam`` None). Returns a new list; steps
    without a camera are returned as they are."""
    steps = list(steps or [])
    if not any(isinstance(s, dict) and "camera" in s for s in steps):
        return steps
    c = resolve_camera(project)
    reg = _position_registry(project)
    lox, hix, loy, hiy = (int(v) for v in c.viewport)
    try:
        wm = behavior_walkmesh(project)
    except Exception:                                   # noqa: BLE001 -- no walkmesh to read: aim at y = 0
        wm = None
    out = []
    for s in steps:
        if not (isinstance(s, dict) and "camera" in s):
            out.append(s)
            continue
        if _camera_is_home(s["camera"]):
            out.append({**s, "_cam": None})
            continue
        x, z = _resolve_point(s["camera"], reg)
        fh = wm.height_at(int(x), int(z)) if wm is not None else None
        floor = -float(fh) if fh is not None else 0.0     # the projection frame's floor (+y is up in it)
        cx, cy = cam.to_canvas((float(x), floor + float(s.get("height", 0)), float(z)), c)
        out.append({**s, "_cam": (min(max(int(round(cx)), lox), hix), min(max(int(round(cy)), loy), hiy))})
    return out


def _resolve_point(value, reg: dict):
    """A walk/teleport target -> (x, z). A ``[x, z]`` list passes through; a string is a marker / NPC /
    player name (a leading ``@`` is optional). Raises ValueError (listing names) on an unknown name."""
    if isinstance(value, (list, tuple)):
        return (int(value[0]), int(value[1]))
    key = str(value).strip()
    key = key[1:] if key.startswith("@") else key
    if key in reg:
        return reg[key]
    raise ValueError(f"movement target {value!r} isn't a [x, z] or a known marker/NPC name. "
                     f"Known: {', '.join(sorted(reg)) or '(none)'} (define a [[marker]] or use [x, z]).")


def _object_names(project: FieldProject) -> set:
    """Names that refer to a LIVE in-game object with a collision box (the player + each NPC) -- as
    opposed to a phantom ``[[marker]]`` point. A walk TO one of these must stop short of its box."""
    names = {"player", "spawn"}
    names.update(n["name"] for n in project.raw.get("npc", []) if n.get("name"))
    return names


# stop a walk-to-an-object this far OUTSIDE the collision box (the walker and the object collide closer than
# the SUM of their reaches -- crowding: EventCollision.cs; + this margin so the closest approach stays clear).
_APPROACH_MARGIN = 40.0


def _object_reach(project: FieldProject, name) -> float:
    """The collision reach, world units, of the live object a cutscene names: the player's for ``player`` /
    ``spawn``, else its ``[[npc]]`` row's model's -- what the built script's ``SetObjectLogicalSize`` gives it
    (``crowding.reach``). A name that matches no row takes the player's, the largest a character reaches."""
    if name in (None, "player", "spawn"):
        return _crowding.PLAYER_REACH
    row = next((n for n in project.raw.get("npc", []) if isinstance(n, dict) and n.get("name") == name), None)
    return _crowding.reach("npc", row) if row is not None else _crowding.PLAYER_REACH


def _walk_obstacles(project: FieldProject, exclude_actor, beat=None, at=None) -> list:
    """The live objects a walk by ``exclude_actor`` must keep clear of, ``[(label, (x, z), reach)]``: the
    player at the spawn -- unless the player IS the walker (its own start never blocks it) --, every other
    NPC that can coexist with a scene firing at ``beat`` (:func:`_npc_coexists_at_beat`), and every SOLID
    ``[[prop]]`` and ``[[chest]]`` (``crowding.standers``: a held or walk-through prop takes no room). A
    flag-gated row stays in, as a flag-gated NPC always has: the flags a scene fires under are not known
    here (fail-safe: a detour round a chest that is not there costs nothing; a walk into one stalls the
    scene). The walker is stopped closer than its reach PLUS the object's (:func:`_object_reach`); the judge
    (:func:`_object_collisions`, :func:`_segment_hits_object`), the planner (:func:`_obstacle_points`) and the
    Workspace's cutscene drag guide all read this one list.

    ``at`` (the walk checks, :func:`_validate_cutscene_movement`): where the scene has PUT its cast by the moment
    of this walk, ``{name: (x, z)}``, ``"player"`` for the player; ``None`` for one it has hidden, who stops
    nobody. Without it everyone counts at the room's own spot, and a walker told to stop on another's line
    goes unseen (Highgale's Bell Loft, 31703: Steiner walked to a mark on Freya's way to the arch)."""
    out = []
    at = at or {}
    sp = project.raw.get("player", {}).get("spawn")
    if sp and exclude_actor not in ("player", "spawn"):
        if "player" not in at:
            out.append(("the player's spawn", (sp[0], sp[1]), _crowding.PLAYER_REACH))
        elif at["player"] is not None:
            out.append(("the player", tuple(at["player"]), _crowding.PLAYER_REACH))
    for n in project.raw.get("npc", []):
        if n.get("name") != exclude_actor and n.get("pos") and _npc_coexists_at_beat(n, beat):
            xz = at.get(n["name"], None if n.get("hidden") else (n["pos"][0], n["pos"][1]))
            if xz is not None:
                out.append((f"NPC {n['name']!r}", (xz[0], xz[1]), _crowding.reach("npc", n)))
    for s in _crowding.standers(project.raw):            # solid props and chests stop a walker too
        if s.key.split(":")[0] in ("prop", "chest"):
            out.append((s.label, s.xz, s.reach))
    return out


def _approach_offset(start, target, stop):
    """Pull ``target`` toward ``start`` so the actor stops ``stop`` short of it -- just outside the target
    object's collision box (walking onto a live object stalls the synchronous walk). Returns ``start`` if
    already inside."""
    dx, dz = target[0] - start[0], target[1] - start[1]
    d = (dx * dx + dz * dz) ** 0.5
    if d <= stop:
        return (int(start[0]), int(start[1]))
    f = (d - stop) / d
    return (int(round(start[0] + dx * f)), int(round(start[1] + dz * f)))


def _resolve_move_steps(steps, project: FieldProject, actor_npc=None):
    """Resolve named ``walk`` / ``teleport`` targets (markers / ``@player`` / NPC names) to ``[x, z]``.
    Coord lists pass through. A ``walk`` to a live OBJECT (player/NPC) auto-stops SHORT of its collision
    box (walk *up to* it), tracking the actor's position through the steps. Raises on an unknown name."""
    reg = _position_registry(project)
    objs = _object_names(project)
    pos = (int(actor_npc["pos"][0]), int(actor_npc["pos"][1])) if (actor_npc and actor_npc.get("pos")) else None
    walker = _object_reach(project, actor_npc.get("name") if actor_npc else None)
    def _one(v, offset):
        """Resolve one walk/path target to (x, z); offset @object refs short of their box if `offset`."""
        nonlocal pos
        if isinstance(v, str):
            name = v[1:] if v.startswith("@") else v
            tgt = _resolve_point(v, reg)
            if offset and name in objs and pos is not None:      # stop adjacent, not inside the object's box
                tgt = _approach_offset(pos, tgt, walker + _object_reach(project, name) + _APPROACH_MARGIN)
            tgt = (int(tgt[0]), int(tgt[1]))
        else:
            name = None
            tgt = (int(v[0]), int(v[1]))
        pos = tgt
        return [tgt[0], tgt[1]], name

    out = []
    for s in steps:
        s2 = s
        for mk in ("walk", "teleport"):
            if mk in s:
                if s2 is s:
                    s2 = dict(s)
                into = mk == "walk" and bool(s.get("into"))
                if into and not (isinstance(s[mk], str) and (s[mk][1:] if s[mk].startswith("@") else s[mk]) in objs):
                    raise BuildError(f"[cutscene] a walk with into = true must name a character (\"@player\" or "
                                     f"an [[npc]]), not {s[mk]!r}: it walks INTO that character's own spot")
                s2[mk], _name = _one(s[mk], offset=(mk == "walk" and not into))
                if into:                                   # no stop-short: the follow below runs under
                    s2["through"] = True                   # collision-exempt flags and ends on the object's spot
                if mk == "walk" and _name in objs:
                    # a walk to a LIVE object compiles as an engine FOLLOW (WalkTowardObject: walks to the
                    # target's live position, ends ON CONTACT) -- un-blockable by the target itself. The
                    # resolved coords above stay for validation / position chaining only.
                    s2["follow"] = "player" if _name in ("player", "spawn") else _name
        if "path" in s:                                  # a route: each leg resolves like a walk
            if s2 is s:
                s2 = dict(s)
            s2["path"] = [_one(elem, offset=True)[0] for elem in s["path"]]
        out.append(s2)
    return out


def _segment_leaves_floor(wmesh, a, b) -> bool:
    """True if the straight segment a->b, ONCE on the walkmesh, later leaves it (a wall/gap crossing).
    Samples ~every collision radius. Tolerant of an off-mesh START (a walk-in from off-screen) -- the
    path just has to stay on the floor once it's entered. A field walk is straight-line + synchronous,
    so a path that leaves the floor presses into the wall forever and hangs the scene."""
    dx, dz = b[0] - a[0], b[1] - a[1]
    dist = (dx * dx + dz * dz) ** 0.5
    n = max(2, int(dist / max(1.0, cam.COLLISION_RADIUS_W)) + 1)
    on = False
    for i in range(n + 1):
        t = i / n
        here = wmesh.point_on_walkmesh(int(round(a[0] + dx * t)), int(round(a[1] + dz * t))) is not None
        if here:
            on = True
        elif on:
            return True
    return False


def _object_collisions(project: FieldProject, point, exclude_actor, beat=None, at=None):
    """Labels of OTHER live objects (the player, NPCs, solid props, chests) whose collision box ``point``
    lands inside -- a walk there presses into the box and stalls. The box is the walker's reach plus the object's
    (:func:`_walk_obstacles`). ``beat``: the scene's exact firing ScenarioCounter -- an NPC whose
    rotating-cast window excludes it is never on the field with the scene and doesn't count."""
    walker = _object_reach(project, exclude_actor)
    return [label for label, p, r in _walk_obstacles(project, exclude_actor, beat, at)
            if ((point[0] - p[0]) ** 2 + (point[1] - p[1]) ** 2) ** 0.5 < walker + r]


def _point_segment_dist(p, a, b) -> float:
    """Exact min distance from point ``p`` to segment ``a``->``b`` (clamped to the segment)."""
    dx, dz = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dz * dz
    t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / l2))
    cx, cz = a[0] + dx * t, a[1] + dz * t
    return ((p[0] - cx) ** 2 + (p[1] - cz) ** 2) ** 0.5


def _segment_hits_object(project: FieldProject, a, b, exclude_actor, beat=None, at=None):
    """The first OTHER object whose collision box the straight path ``a``->``b`` passes THROUGH (exact
    point-to-segment distance < the collision box). A walk that grazes a standing character is blocked
    there and stalls -- even if both endpoints are clear. Returns the object label or None.
    ``beat``: see :func:`_object_collisions` -- a window-excluded NPC never coexists and can't block."""
    walker = _object_reach(project, exclude_actor)
    for label, p, r in _walk_obstacles(project, exclude_actor, beat, at):
        if _point_segment_dist(p, a, b) < walker + r:
            return label
    return None


#: A walk that clears a standing character's box by less than this, world units, is warned about: the
#: game's walker does not hold the straight line the build judges (in the Lift Landing, Freya's scripted
#: walk off a narrow jetty ran 29 off it and stopped against a box the line cleared by 4). The same 40
#: a walk TO a live object stops short by.
WALK_GRAZE_MARGIN = 40.0
#: The auto-router's extra allowance on top of WALK_GRAZE_MARGIN: its waypoints are whole units and its legs are
#: string-pulled tangent to a disc, so a route held exactly the margin clear can measure a fraction under it.
_GRAZE_ROUNDING = 4.0


def _segment_grazes_object(project: FieldProject, a, b, exclude_actor, beat=None, at=None):
    """``(label, clearance)`` of the OTHER object the straight path ``a``->``b`` passes closest to, when it
    clears that object's collision box by less than :data:`WALK_GRAZE_MARGIN`; else None. Only asked once
    :func:`_segment_hits_object` and :func:`_object_collisions` have passed the leg."""
    walker = _object_reach(project, exclude_actor)
    best = None
    for label, p, r in _walk_obstacles(project, exclude_actor, beat, at):
        clear = _point_segment_dist(p, a, b) - (walker + r)
        if 0.0 <= clear < WALK_GRAZE_MARGIN and (best is None or clear < best[1]):
            best = (label, clear)
    return best


def _obstacle_points(project: FieldProject, exclude_actor, beat=None):
    """``(x, z, r)`` discs of the live characters a walk must avoid (:func:`_walk_obstacles`), each ``r`` the
    walker's reach plus that object's -- exactly what :func:`_segment_hits_object` judges the routed path by
    (``pathfind.route`` keeps each disc its own ``r`` clear)."""
    walker = _object_reach(project, exclude_actor)
    return [(int(p[0]), int(p[1]), walker + r) for _label, p, r in _walk_obstacles(project, exclude_actor, beat)]


def _autoroute_steps(steps, project: FieldProject, wmesh, actor_npc, beat=None):
    """Auto-pathing: replace a blocked straight ``walk`` (path crosses a wall or a character) with a
    computed route (a ``path``) around the obstacles. A clear walk is left UNTOUCHED (byte-identical);
    ``path`` / ``teleport`` steps are left as authored. No-op without a walkmesh. Used by both the
    builder and the validator so what's checked == what's compiled. ``beat`` = the scene's firing
    ScenarioCounter (window-excluded NPCs aren't obstacles)."""
    if wmesh is None or actor_npc is None or not actor_npc.get("pos"):
        return steps
    actor = actor_npc.get("name")
    if actor != "player":                               # an NPC-closed strip is a wall to an NPC (identity without one);
        wmesh = _pathfind.npc_view(wmesh)                 # the engine bars the controlled player on 0x80 only, which the
                                                          # conductor's walk bracket lifts (mask 127)
    obstacles = _obstacle_points(project, actor, beat)
    wide = [(x, z, r + WALK_GRAZE_MARGIN + _GRAZE_ROUNDING) for (x, z, r) in obstacles]
    pos = (int(actor_npc["pos"][0]), int(actor_npc["pos"][1]))
    out = []
    for s in steps:
        if "walk" in s:
            tgt = (int(s["walk"][0]), int(s["walk"][1]))
            if s.get("follow") or s.get("out_of"):         # an engine follow tracks the LIVE target and ends
                pos = tgt                                  # on contact -- never rewrite it into a static path
                out.append(s)                              # (a walk out_of a character starts from that character,
                continue                                   # not from this actor's own spot: nothing to route from)
            target_ok = (wmesh.point_on_walkmesh(tgt[0], tgt[1]) is not None
                         and not _object_collisions(project, tgt, actor, beat))
            blocked = (_segment_leaves_floor(wmesh, pos, tgt)
                       or _segment_hits_object(project, pos, tgt, actor, beat))
            if target_ok and blocked:
                # Route WALK_GRAZE_MARGIN wider than the collision discs first, so the detour clears every
                # character by the margin _check_walk_leg asks of a leg (a route hugging the bare disc grazed
                # by ~4u, and the build then warned about its own route). Where that is too tight to pass, the
                # bare discs still find the route the build always made, and the graze warning says so.
                wps = (_pathfind.route(wmesh, pos, tgt, wide)
                       or _pathfind.route(wmesh, pos, tgt, obstacles))
                if wps and len(wps) > 1:                 # an actual detour, not just the target
                    s = {k: v for k, v in s.items() if k != "walk"}
                    s["path"] = [[int(x), int(z)] for (x, z) in wps]
            pos = tgt
        elif "path" in s:
            if s.get("path"):
                pos = (int(s["path"][-1][0]), int(s["path"][-1][1]))
        elif "teleport" in s:
            pos = (int(s["teleport"][0]), int(s["teleport"][1]))
        out.append(s)
    return out


def _check_walk_leg(project, wmesh, k, frm, tgt, actor, warnings, beat=None, lbl="[cutscene]", at=None) -> None:
    """One straight walk leg ``frm``->``tgt``: warn if it would stall (target off the floor / inside a
    character's box, or the path crosses a wall / through a character). Shared by ``walk`` + ``path``.
    ``beat`` = the scene's firing ScenarioCounter (window-excluded NPCs can't block). ``lbl`` names the
    dispatch block (``[cutscene] #2``) so "step 3" is unambiguous when a field carries several scenes --
    same convention validate() uses."""
    if wmesh.point_on_walkmesh(tgt[0], tgt[1]) is None:
        warnings.append(f"{lbl} step {k}: walk target {tgt} is off the walkmesh -- the actor "
                        f"can't reach it and the scene will stall. Aim at a floor point / marker.")
        return
    hits = _object_collisions(project, tgt, actor, beat, at)
    blocker = _segment_hits_object(project, frm, tgt, actor, beat, at)
    if hits:
        warnings.append(f"{lbl} step {k}: walk target {tgt} is inside {hits[0]}'s collision box -- "
                        f"the actor presses into it and the scene stalls. Walk to @<that object> "
                        f"(auto-stops adjacent), or aim beside it.")
    elif blocker:
        warnings.append(f"{lbl} step {k}: the walk from {frm} to {tgt} passes through {blocker}'s "
                        f"collision box -- the actor is blocked mid-path and the scene stalls. Route "
                        f"around it via an intermediate marker / a path.")
    elif _segment_leaves_floor(wmesh, frm, tgt):
        warnings.append(f"{lbl} step {k}: the walk from {frm} to {tgt} crosses off the walkmesh -- "
                        f"the actor presses into the wall and the scene hangs. Route around it via an "
                        f"intermediate marker / a path.")
    elif wmesh.point_on_walkmesh(frm[0], frm[1]) is not None and not _pathfind._steps_linked(wmesh, frm, tgt):
        # floor under every sample is not enough: a ramp's side or a ledge has floor on BOTH sides of an edge
        # the two triangles do not share, and the game's walker stops against it (Highgale's Cloister, 31701)
        warnings.append(f"{lbl} step {k}: the walk from {frm} to {tgt} crosses an edge the floor does not join "
                        f"(the side of a stair or ramp, a ledge) -- there is floor on both sides, but the actor "
                        f"stops against the edge and the scene stalls. Go by the stair's ends: route via a "
                        f"marker / a path.")
    else:
        graze = _segment_grazes_object(project, frm, tgt, actor, beat, at)
        if graze:
            warnings.append(f"{lbl} step {k}: the walk from {frm} to {tgt} clears {graze[0]}'s collision "
                            f"box by only {graze[1]:.0f} units -- the game's walker drifts off the straight "
                            f"line and can stop against it, which stalls the scene. Keep "
                            f"{WALK_GRAZE_MARGIN:.0f} clear: move the target or route via a marker / a path.")


def _validate_cutscene_movement(project: FieldProject, wmesh, warnings: list) -> None:
    """Warn when an ACTOR cutscene's walk would STALL in-game (a field walk is synchronous + straight-
    line, so a blocked leg softlocks the scene). Validates the FINAL resolved targets (with @object
    auto-approach applied), for ``walk`` AND each ``path`` leg. Turns a runtime hang into a build warning."""
    npc_by_name = {n.get("name"): n for n in project.raw.get("npc", [])}
    _blocks = _cutscene.blocks(project.raw.get("cutscene"))
    for _ci, cs in enumerate(_blocks):
        lbl = "[cutscene]" if len(_blocks) == 1 else f"[cutscene] #{_ci}"   # same labels as validate()
        cast = [str(a) for a in (cs.get("actors") or [])]
        if not cast:
            continue                          # narration has no movement
        beat = _scene_beat(cs)                # window-excluded NPCs never coexist with this scene
        try:
            steps = _resolve_conductor_steps(cs.get("steps", []), project, cast=cast, walkmesh=wmesh,
                                             beat=beat)
        except ValueError:
            continue     # an unresolved name/animation -- validate() already reports it
        # Everyone counts where the scene has put them by the moment of each walk: the cast's spots chain through
        # the steps; whoever walks in the SAME moment (with_prev) counts where that walk ends; one the scene has
        # hidden (hide, or a walk INTO a character) stops nobody.
        here = {}
        for name in cast:
            actor_npc = _pseudo_player_npc(project) if name == "player" else npc_by_name.get(name)
            if actor_npc and actor_npc.get("pos"):
                here[name] = (None if actor_npc.get("hidden")       # starts out of view: stops nobody
                              else (int(actor_npc["pos"][0]), int(actor_npc["pos"][1])))

        _zone = (cs.get("trigger") or {}).get("zone") if isinstance(cs.get("trigger"), dict) else None
        if "player" in here and isinstance(_zone, list) and len(_zone) >= 3:
            try:                                           # a zone-started scene finds the player IN its zone,
                here["player"] = (int(sum(p[0] for p in _zone) / len(_zone)),   # not at the room's spawn: judge
                                  int(sum(p[1] for p in _zone) / len(_zone)))  # her from the zone's middle
            except (TypeError, IndexError):
                pass

        def _end(s):
            if "teleport" in s:
                return (int(s["teleport"][0]), int(s["teleport"][1]))
            if "walk" in s:
                return (int(s["walk"][0]), int(s["walk"][1]))
            if s.get("path"):
                return (int(s["path"][-1][0]), int(s["path"][-1][1]))
            return None

        for group in _conductor.group_parallel(steps):
            ends = {s["actor"]: _end(s) for _, s in group if s.get("actor") in here and _end(s) is not None}
            for k, s in group:
                name = s.get("actor")
                if name in here and "walk" in s and s.get("out_of"):
                    # steps out of a character under collision-exempt flags: only the floor can stop it, from
                    # where that character stands (the player's spot is the room's spawn: a guess, as ever)
                    lead = str(s["out_of"]).lstrip("@")
                    lead = "player" if lead == "spawn" else lead
                    frm = here.get(lead) or _position_registry(project).get(lead)
                    if frm is not None:
                        _check_walk_leg(project, wmesh if name == "player" else _pathfind.npc_view(wmesh), k,
                                        frm, _end(s), name, warnings, beat, lbl,
                                        {n: None for n in list(here) + ["player"]})
                    continue
                if name not in here or here[name] is None:
                    continue
                at = {**here, **{n: e for n, e in ends.items() if n != name and here.get(n) is not None}}
                # judge each leg on the walkmesh as THIS actor may walk it -- the router's own view
                # (_autoroute_steps): an NPC-closed strip is a wall to an NPC, even under the conductor's 127 mask
                leg_mesh = wmesh if name == "player" else _pathfind.npc_view(wmesh)
                pos = here[name]
                if "walk" in s and not s.get("follow"):   # an engine follow ends ON CONTACT with its target
                    _check_walk_leg(project, leg_mesh, k, pos, _end(s), name, warnings, beat, lbl, at)
                elif "path" in s:
                    for wp in s["path"]:
                        tgt = (int(wp[0]), int(wp[1]))
                        _check_walk_leg(project, leg_mesh, k, pos, tgt, name, warnings, beat, lbl, at)
                        pos = tgt
            for _, s in group:
                name = s.get("actor")
                if name not in here:
                    continue
                if s.get("hide") or s.get("through"):
                    here[name] = None
                elif s.get("show") and here[name] is None:
                    actor_npc = _pseudo_player_npc(project) if name == "player" else npc_by_name.get(name)
                    here[name] = (int(actor_npc["pos"][0]), int(actor_npc["pos"][1]))   # last known is lost: its spot
                elif _end(s) is not None and (here[name] is not None or s.get("out_of")):
                    here[name] = _end(s)


def _wrap_width(project: FieldProject):
    """The dialogue auto-wrap budget (width units) from ``[dialogue] wrap``, or ``None`` if disabled
    (``wrap = false`` / ``0``). Default :data:`content.text.DEFAULT_WRAP_WIDTH` (wrapping ON)."""
    w = project.raw.get("dialogue", {}).get("wrap", _text.DEFAULT_WRAP_WIDTH)
    if w is False or w == 0:
        return None
    if w is True:
        return _text.DEFAULT_WRAP_WIDTH
    return float(w)


def _window_attrs(src: dict, npc_slots: dict | None = None, *, default_flags: int = 128,
                  label: str = "dialogue block"):
    """Resolve a dialogue block's OPCODE-side window keys -- ``style`` (a :data:`content.text.STYLE_NAMES`
    name or raw flags byte), ``window`` (0-7), ``actor`` (an [[npc]] name or "player" -> the window is
    attributed to that object via WindowSyncEx) -- to ``(window, flags, actor_uid)``. Every key absent
    -> ``(1, default_flags, None)``, byte-identical to the pre-key emitters. ``validate`` reports these
    problems up front; the raises here are the can't-continue backstop."""
    flags = _text.resolve_style(src.get("style"), default=default_flags)
    window = int(src.get("window", 1))
    actor_uid = None
    a = src.get("actor")
    if a is not None:
        actor_uid = _cutscene.PLAYER_UID if a == "player" else (npc_slots or {}).get(a)
        if actor_uid is None:
            raise BuildError(f"{label}: actor {a!r} names no [[npc]] (validate should have caught this)")
    return window, flags, actor_uid


def collect_text(project: FieldProject):
    """Return (mes_body, npc_txids, event_txids, cutscene_txids, choice_txids, on_entry_txids, ate_txids,
    chest_txids, gateway_txids, coop_txids, savepoint_txids, behavior_txids, numinput_txids). All field
    text (NPC dialogue, event messages, cutscene 'say'
    lines, choice prompts + replies, on-entry messages, the ATE menu, chest "Received X" boxes, forced-ATE
    gateway titles, [[coop]] gate fire messages) shares one .mes block, in that order
    (so a field with no events/cutscene/choices/on_entry/ate/chests/coop is byte-identical to the old layout).
    ``cutscene_txids`` is a list (one per 'say' step); ``choice_txids[c]`` = ``{"prompt": id, "replies":
    {opt_index: id}}``, and in a menu with stories ``"stories": {number: {window: id}}`` too; ``on_entry_txids[k]`` = the txid of hook ``k``'s message (only for hooks that have
    one); ``chest_txids[k]`` = the txid of chest ``k``'s Received box, and ``chest_txids[CHEST_FULL_KEY]``
    the field's one "Cannot carry" box when any chest holds an item. A dialogue-less default-talk
    ``[[npc]]`` (:func:`_npc_needs_default_talk`) allocates its OWN silent line, added LAST -- its talk
    never points at the bare allocation base (which rendered whichever entry allocated txid 500 first).

    Lines are auto-wrapped to fit the screen (FF9 doesn't wrap; see content.text) unless
    ``[dialogue] wrap = false``; a line that already fits is left byte-identical."""
    lines, tails, strts = [], [], []          # strts: per-line [STRT] window geometry (None -> default (10,1))
    npc_pos, ev_pos, cs_pos = {}, {}, []
    oe_pos = {}                               # on_entry hook idx -> message line
    ch_prompt_pos, ch_reply_pos = {}, {}      # choice idx -> prompt line; (choice, opt) -> reply line
    wrap = _wrap_width(project)

    def _add(src, text):
        # apply the optional `speaker` prefix + per-line `tail`, then auto-wrap; record where it landed.
        # dress_window applies the shared window-attribute keys (window_pos/speed/instant/duration/box)
        # -- every key absent leaves (line, None, tail) byte-identical to the pre-key layout.
        line = _text.with_speaker(src.get("speaker"), text)
        if wrap is not None:
            line = _text.wrap_text(line, wrap)[0]
        line, strt, tail = _text.dress_window(src, line)
        lines.append(line)
        tails.append(tail)
        strts.append(strt)
        return len(lines) - 1

    def _add_raw(line, tail, strt=None):
        lines.append(line)                    # pre-assembled (e.g. a choice prompt) -- added verbatim
        tails.append(tail)
        strts.append(strt)                    # a system window (chest box) passes its real centering geometry
        return len(lines) - 1

    for i, n in enumerate(project.raw.get("npc", [])):
        if "dialogue" in n:
            npc_pos[i] = _add(n, n["dialogue"])
    for j, ev in enumerate(project.raw.get("event", [])):
        if ev.get("received") and "give_item" in ev:
            # the CANONICAL item-get box, one owner with [[chest]] (_chest_received_box): the
            # [WDTH][IMME] framing + [STRT=69,3] auto-CENTERING + DEFT tail. The first cut showed
            # "Received [ITEM=0]!" (or the author's message) at the dialogue-default (10,1)+UPR --
            # a tiny box PINNED TO THE TOP-RIGHT corner (the rung-4 playtest report; the same bug
            # chests had). Added verbatim -- pre-formatted, must not wrap.
            text, strt, tail = _event_received_box(ev)
            ev_pos[j] = _add_raw(text, ev.get("tail") or tail, strt=strt)
        elif "message" in ev:
            ev_pos[j] = _add(ev, ev["message"])
    # [[cutscene]] dispatch: say lines register in BLOCK-then-STEP order -- the same flat order build_script
    # slices per block, so each block's compile consumes exactly its own txids.
    for _cb in _cutscene.blocks(project.raw.get("cutscene")):
        for step in _cb.get("steps", []):
            _line = _cutscene.step_text(step)
            if _line is not None:
                cs_pos.append(_add(step, _line))
    # choices: the prompt + option rows are ONE entry (prompt[CHOO][MOVE]opt0\n[MOVE]opt1...); each
    # option's optional `reply` is its own entry.
    for c, ch in enumerate(project.raw.get("choice", [])):
        ch_prompt_pos[c] = _add_raw(*_choice_entry(ch, wrap))
        for oi, o in enumerate(ch.get("options", [])):
            if o.get("reply"):
                ch_reply_pos[(c, oi)] = _add(o, o["reply"])
    # on-entry beats: a hook's narration message. Added LAST so a field without [[on_entry]] is
    # byte-identical to the previous layout (no existing line shifts).
    for k, h in enumerate(project.raw.get("on_entry", [])):
        if isinstance(h, dict) and "message" in h:
            oe_pos[k] = _add(h, h["message"])
    # the [ate] menu: ONE [CHOO] entry (prompt[CHOO]row0\nrow1...) like a choice, + per-option reply
    # text. Added LAST so a field without [ate] keeps the previous layout byte-identical.
    ate = project.raw.get("ate")
    ate_prompt_pos, ate_reply_pos = None, {}
    if isinstance(ate, dict) and ate.get("options"):
        q = _text.with_speaker(ate.get("speaker"), ate.get("prompt", ""))
        if wrap is not None:
            q = _text.wrap_text(q, wrap)[0]
        opts = [str(o.get("text", "")) for o in ate["options"]]
        pre_tag = _choice.pre_choose(ate)[1]
        ate_prompt_pos = _add_raw(pre_tag + q + _text.CHOICE_OPEN + ("\n" + _text.CHOICE_INDENT).join(opts)
                                  + (_text.CHOICE_IMME if _text.choice_instant(ate) else ""),
                                  ate.get("tail"))
        for oi, o in enumerate(ate["options"]):
            if o.get("reply"):
                ate_reply_pos[oi] = _add(o, o["reply"])
    # treasure chests: each [[chest]] shows the real FF9 item-get box (its own .mes entry). Added LAST (after
    # ate) so a field with no chest keeps the previous layout byte-identical. Pre-formatted ([WDTH]/[IMME]), so
    # added VERBATIM (NOT auto-wrapped). Its (width, lines) STRT geometry + DEFT tail AUTO-CENTER the box --
    # mes_entry's dialogue default (10,1)/UPR would pin it to the top-right corner.
    ch_pos = {}
    for k, ch in enumerate(project.raw.get("chest", [])):
        text, strt, tail = _chest_received_box(ch)
        ch_pos[k] = _add_raw(text, ch.get("tail") or tail, strt=strt)
    if _has_item_chest(project):                # one "Cannot carry another X." box for every item chest
        text, strt, tail = _chest_full_box()
        ch_pos[CHEST_FULL_KEY] = _add_raw(text, tail, strt=strt)
    # forced-ATE gateway titles: the winATE-captioned, CENTERED "title window" a `[[gateway]] ate = true` shows
    # as it warps. Geometry verified vs real grey ATEs 956/2211: `[STRT=W,1][IMME][CENT=W]title` -- the engine
    # auto-centers a system window from its [STRT] width (like the chest box) + [CENT] centers the text + [IMME]
    # pops it fully drawn. W ~ the rendered text width (real STRT ~= text.measure * 7.2). The default dialogue
    # geometry (10,1)+TAIL=UPR pins it TOP-RIGHT (the reported bug). Added LAST (after chests) -> byte-identical
    # for a field without one.
    gw_pos = {}
    for gi, gw in enumerate(project.raw.get("gateway", [])):
        if gw.get("ate") and gw.get("ate_title"):
            _title = str(gw["ate_title"])
            _w = max(8, round(_text.measure(_title) * 7.2))   # ~ the FF9 STRT width of the rendered title
            gw_pos[gi] = _add_raw(f"[IMME][CENT={_w}]{_title}", "", strt=(_w, 1))   # NO tail -> the real ATE's true centre
    # [[coop]] gate fire messages: ordinary dialogue lines, one per gate that has `text`. Added LAST
    # (after gateway titles) so a field with no [[coop]] keeps the previous layout byte-identical.
    co_pos = {}
    for k, co in enumerate(project.raw.get("coop", [])):
        if co.get("text"):
            co_pos[k] = _add(co, co["text"])
    # [[savepoint]] dialogue: the option menu + the Yes/No confirm every real save point asks before it
    # saves (docs/SAVEPOINT.md). TWO [CHOO] entries per save point, both 2-row. Added LAST (after coop) so
    # a field with no [[savepoint]] -- and any field that opts out with `dialogue = false` -- keeps the
    # previous text layout byte-identical.
    sp_pos = {}
    mg_pos = {}
    act_pos = {}                                 # the act's WindowAsync(1,128,·) save line, per savepoint
    leave_pos = {}                               # what the row that leads home asks, per savepoint
    mognet_roster = None                         # fetched once, only when a network moogle exists
    for k, sp in enumerate(project.raw.get("savepoint", [])):
        if not sp.get("dialogue", True):
            continue
        mg = sp.get("mognet")
        yn = (str(sp.get("yes_row", _savepoint.DEFAULT_YES_ROW)),
              str(sp.get("no_row", _savepoint.DEFAULT_NO_ROW)))
        from .content import mognet as _mognet
        # WHO SPEAKS. A network moogle speaks as its ROSTER identity ([TEXT=0,0], resolved at runtime
        # from the text var the dispatch seeds) -- stock's own idiom, and it keeps the name in step
        # with the roster row. An explicit `speaker` overrides it; a plain save point has no roster
        # row, so it just uses `speaker` as before.
        spk = sp.get("speaker") or (_mognet.VAR_SPEAKER if (mg and str(mg.get("name", ""))) else None)

        # [MPOS] placement -- ON by default with FF9's own pair (the option list and the sub-windows
        # are pinned separately in stock). `menu_pos = false`/"none" restores the engine's
        # auto-placement; an [x, y] pins every window there. A pinned window draws no tail (the
        # engine's absolute branch never places one), so those entries ship tail-less like stock's.
        _mp = sp.get("menu_pos", "stock")
        if _mp is False or _mp in ("none", "off"):
            _mp_main = _mp_sub = None
        elif _mp == "stock":
            _mp_main, _mp_sub = _text.MENU_POS_STOCK
        else:
            _mp_main = _mp_sub = tuple(_mp)
        # a pinned entry carries no [TAIL]; an unpinned one keeps the author's (or the default)
        _tail_main = "" if _mp_main else sp.get("tail")
        _tail_sub = "" if _mp_sub else sp.get("tail")

        def _menu(text_line, *, feeds=True, speaker=spk):
            """A save-moogle WINDOW body: attribute, wrap, then dress in stock's menu shape ([WDTH]
            when the speaker is a variable, [IMME], and the [FEED] indents on a choice window). The
            [MPOS] pin leads the whole entry (before [PCHC]) -- composed at the call sites, per
            stock's own tag order."""
            s = _text.with_speaker(speaker, str(text_line))
            if wrap is not None:
                s = _text.wrap_text(s, wrap)[0]
            return _text.menu_style(s, speaker=speaker, feeds=feeds)

        def _bubble(text_line, *, speaker=spk):
            """The moogle's own SPEECH BUBBLE -- the donor txid-19 shape ("I want mail!  Kupo!"),
            invariant across every donor block checked (1865/407/300/115: `[WDTH=0,0,6,0,-1]` + the
            speaker form, NO [IMME], un-pinned -> the engine places it at the speaking moogle with a
            tail). The 2026-07-22 playtest law: the no-mail line is spoken BY the moogle, never shown
            in the pinned menu spot."""
            s = _text.with_speaker(speaker, str(text_line))
            if wrap is not None:
                s = _text.wrap_text(s, wrap)[0]
            return ("[WDTH=0,0,6,0,-1]" if (speaker and "[TEXT=" in str(speaker)) else "") + s

        _pin_main, _pin_sub = _text.menu_pos_tag(_mp_main), _text.menu_pos_tag(_mp_sub)

        # cancel is the LAST row in every menu: B backs out of the option list AND out of the confirm.
        prompt = _menu(sp.get("prompt", _savepoint.DEFAULT_PROMPT))
        confirm = _menu(sp.get("confirm", _savepoint.DEFAULT_CONFIRM))
        # the menu rows this save point shows, in the real moogle's order (savepoint.menu_rows) -- the
        # [CHOO] list and the dispatch both derive from it, so they cannot drift out of step
        row_keys, _setup, tag = _savepoint_menu(project, sp)
        _label = {"save": sp.get("save_row", _savepoint.DEFAULT_SAVE_ROW),
                  "tent": sp.get("tent_row", _savepoint.DEFAULT_TENT_ROW),
                  "mognet": (mg or {}).get("mognet_row", _mognet.DEFAULT_MOGNET_ROW),
                  "shop": sp.get("shop_row", _savepoint.DEFAULT_SHOP_ROW),
                  "party": sp.get("party_row", _savepoint.DEFAULT_PARTY_ROW),
                  "home": project.home.texts["home"] if "home" in row_keys else "",
                  "cancel": sp.get("cancel_row", _savepoint.DEFAULT_CANCEL_ROW)}
        rows = tuple(str(_label[k]) for k in row_keys)
        sp_pos[k] = (
            _add_raw(_pin_main + tag + prompt + _text.CHOICE_OPEN
                     + ("\n" + _text.CHOICE_INDENT).join(rows), _tail_main),
            _add_raw(_pin_sub + "[PCHC=2,1]" + confirm + _text.CHOICE_OPEN
                     + ("\n" + _text.CHOICE_INDENT).join(yn), _tail_sub))
        if sp.get("tent"):
            tp = _menu(sp.get("tent_prompt", _savepoint.DEFAULT_TENT_PROMPT))
            # the no-tents line is a PLAIN window in stock (field 300 txid 6): [IMME] + the [WDTH]
            # hint, but no [FEED] indents -- those ride the choice windows only
            tn = _menu(sp.get("no_tent", _savepoint.DEFAULT_NO_TENT), feeds=False)
            tyn = (str(sp.get("tent_yes", _savepoint.DEFAULT_TENT_YES)),
                   str(sp.get("tent_no", _savepoint.DEFAULT_TENT_NO)))
            # the donor shows the live remaining count in the prompt: (Tent(s) Remaining=[NUMB=7]),
            # text var 7 loaded by savepoint.tent_dispatch just before the window. It is a second
            # dialogue LINE, so it carries the same [FEED] indent stock gives it (field 300 txid 5).
            _count = f"[FEED={_text.MENU_FEED_LINE}](Tent(s) Remaining=[NUMB=7])"
            sp_pos[k] += (
                _add_raw(_pin_sub + "[PCHC=2,1]" + tp + chr(10) + _count + _text.CHOICE_OPEN
                         + (chr(10) + _text.CHOICE_INDENT).join(tyn), _tail_sub),
                _add_raw(_pin_sub + tn, _tail_sub))
        if mg and str(mg.get("name", "")):
            # the Mognet act's texts + the give-recipient resolution (docs/SAVEPOINT.md). The roster --
            # the 41 real names -- enters ONLY from the user's install (provenance); fetched once.
            from .content import mognet as _mognet
            if mognet_roster is None:
                mognet_entry0 = _mognet.roster_from_install()
                mognet_roster = _mognet.roster_names(mognet_entry0)
            self_name = str(mg.get("name", ""))
            give = mg.get("give")
            give_to_id, give_to_name = None, None
            if isinstance(give, dict) and "to" in give and "variant" in give:
                full = list(mognet_roster) + [self_name]
                give_to_id = _mognet.resolve_moogle_id(give["to"], full, self_name=self_name)
                give_to_name = full[give_to_id]
            else:
                give = None
            c2 = "[PCHC=2,1]"
            ap = str(mg.get("accept_prompt", _mognet.DEFAULT_ACCEPT_PROMPT))
            ayn = (str(mg.get("accept_yes", _mognet.DEFAULT_ACCEPT_YES)),
                   str(mg.get("accept_no", _mognet.DEFAULT_ACCEPT_NO)))
            gp = str(mg.get("give_prompt", _mognet.DEFAULT_GIVE_PROMPT)).replace("{to}", give_to_name or "")
            gyn = (str(mg.get("give_yes", _mognet.DEFAULT_GIVE_YES)),
                   str(mg.get("give_no", _mognet.DEFAULT_GIVE_NO)))
            # every one of the moogle's own windows takes the same speaker (`spk` -- its roster
            # identity by default) and the same stock menu dress; the letter-answer lines are PLAIN
            # windows (no [FEED]), the two confirms are choice windows.
            mg_pos[k] = {
                "accept_prompt": _add_raw(_pin_sub + c2 + _menu(ap) + _text.CHOICE_OPEN
                                          + ("\n" + _text.CHOICE_INDENT).join(ayn), _tail_sub),
                "thanks": _add_raw(_pin_sub + _menu(mg.get("thanks", _mognet.DEFAULT_THANKS), feeds=False),
                                   _tail_sub),
                # the donor-invariant bubble geometry (txid 19 in every donor block: STRT 116,2 +
                # TAIL=UPR) rides with it -- ship it verbatim, not the pinned menu position
                "nothing": _add_raw(_bubble(mg.get("nothing", _mognet.DEFAULT_NOTHING)),
                                    "UPR", strt=(116, 2)),
                "erase": _add_raw(str(mg.get("erase", _mognet.DEFAULT_ERASE)), ""),
            }
            if give:
                mg_pos[k]["give_prompt"] = _add_raw(_pin_sub + c2 + _menu(gp) + _text.CHOICE_OPEN
                                                    + ("\n" + _text.CHOICE_INDENT).join(gyn), _tail_sub)
                mg_pos[k]["give_line"] = _add_raw(
                    _pin_sub + _menu(mg.get("give_line", _mognet.DEFAULT_GIVE_LINE), feeds=False),
                    _tail_sub)
                mg_pos[k]["give_to_id"] = give_to_id       # not a text position -- resolved id, passed through
            # authored LETTER content per accept variant: one frameless-letter entry each (the stock
            # header template + the body; author-controlled line breaks -> added raw, never wrapped)
            _, mg_letters = _mognet.normalize_accept(mg.get("accept", []))
            for lv, lbody in sorted(mg_letters.items()):
                mg_pos[k][f"letter{lv}"] = _add_raw(_mognet.letter_entry_text(lbody), "")
            # READ-MAIL: titled accept letters + `received` auto-arrivals form the menu rows, in
            # authored order (row index is static, like every stock field's). Senders resolve through
            # the install roster + our own name; the row/arrival metadata rides savepoint_txids as
            # pass-through values (like give_to_id), so the injection needn't re-fetch the roster.
            _full = list(mognet_roster) + [self_name]
            _rows_meta, _titles = [], []
            for it in (mg.get("accept") or []):
                if isinstance(it, dict) and it.get("title") and it.get("from") is not None:
                    _sid = _mognet.resolve_moogle_id(it["from"], _full, self_name=self_name,
                                                     field_label="accept.from")
                    _rows_meta.append((int(it["variant"]), _sid))
                    _titles.append(str(it["title"]))
            _rec_meta = []
            for _re in _mognet.normalize_received(mg.get("received", [])):
                _sid = _mognet.resolve_moogle_id(_re["from"], _full, self_name=self_name,
                                                 field_label="received.from")
                _rows_meta.append((int(_re["variant"]), _sid))
                _titles.append(str(_re["title"]))
                _rec_meta.append((int(_re["variant"]), _sid, _re.get("requires_flag"),
                                  _re.get("requires_scenario")))
                mg_pos[k][f"letter{_re['variant']}"] = _add_raw(
                    _mognet.letter_entry_text(_re["letter"]), "")
                if _re.get("announce"):                        # the letter's own arrival line
                    mg_pos[k][f"announce{_re['variant']}"] = _add_raw(
                        _pin_sub + _menu(_re["announce"], feeds=False), _tail_sub)
            if _rows_meta:
                _crow = str(mg.get("cancel_row", _mognet.DEFAULT_MENU_CANCEL))
                # the 3-row "What can I do for you" submenu -- [PCHM] applies the runtime mask, so
                # an unavailable lane's row vanishes from navigation (stock's SetupChooseMask law)
                _arow = str(mg.get("accept_row", _mognet.DEFAULT_ACCEPT_ROW)).replace("{name}", self_name)
                _rrow = str(mg.get("read_row", _mognet.DEFAULT_READ_ROW))
                _mprompt = _menu(mg.get("menu_prompt", _mognet.DEFAULT_MENU_PROMPT))
                mg_pos[k]["menu_prompt"] = _add_raw(
                    _pin_sub + "[PCHM=3,2]" + _mprompt + _text.CHOICE_OPEN
                    + ("\n" + _text.CHOICE_INDENT).join((_arow, _rrow, _crow)), _tail_sub)
                # the "which letter" list: stock's FIXED 16-line shape -- the authored titles, then
                # "Letter NN" dead filler (permanently masked, never renders), Cancel at row 15 with
                # its mask bit hardcoded 0x8000 -- uniform across all 58 donor fields
                _rprompt = _menu(mg.get("read_prompt", _mognet.DEFAULT_READ_PROMPT))
                _fill = [_mognet.read_row_filler(i)
                         for i in range(len(_rows_meta), _mognet.READ_MENU_ROWS - 1)]
                mg_pos[k]["read_prompt"] = _add_raw(
                    _pin_sub + f"[PCHM={_mognet.READ_MENU_ROWS},{_mognet.READ_MENU_CANCEL}]"
                    + _rprompt + _text.CHOICE_OPEN
                    + ("\n" + _text.CHOICE_INDENT).join(_titles + _fill + [_crow]), _tail_sub)
                if _rec_meta:
                    mg_pos[k]["arrive"] = _add_raw(
                        _pin_sub + _menu(mg.get("arrive_line", _mognet.DEFAULT_ARRIVE), feeds=False),
                        _tail_sub)
                mg_pos[k]["read_rows_meta"] = _rows_meta       # pass-through, not text positions
                mg_pos[k]["received_meta"] = _rec_meta
            # the mail-STATUS box (the persistent bottom-left "You have a letter from X to Y"): four
            # entries, 0..3 letters held; structural templates, only the no-mail wording is authorable.
            # The stock [STRT] + [TAIL=LOL] geometry ships WITH each entry -- the tail code is what pins
            # the box lower-left; the dialogue defaults would center it (the chest-box lesson, again).
            for si, (st, st_strt, st_tail) in enumerate(_mognet.status_entry_texts(
                    mg.get("status_none", _mognet.DEFAULT_STATUS_NONE))):
                mg_pos[k][f"status{si}"] = _add_raw(st, st_tail, strt=st_strt)
        # the ACT's save line (WindowAsync(1,128,·) while the book opens): stock's own entry (field 300
        # txid 7) is `[IMME]Let's save, kupo![TIME=20]` -- NO speaker, NO quotes, immediate display,
        # auto-dismiss after 20 -- so ours mirrors that shape exactly (the speaker key deliberately
        # does not apply here). Act-on + moogle-on only; added at the end of the savepoint's own
        # entries so an act = false field keeps the previous text layout byte-identical.
        if sp.get("moogle", True) and sp.get("act", True):
            al = str(sp.get("act_text", _savepoint.DEFAULT_ACT_LINE))
            if wrap is not None:
                al = _text.wrap_text(al, wrap)[0]
            act_pos[k] = _add_raw("[IMME]" + al + "[TIME=20]", sp.get("tail"))
        if "home" in row_keys:
            leave = _home.leave_windows(project.home.story, project.home.texts)["leave"]
            leave_pos[k] = _add_raw(_pin_sub + "[PCHC=2,1]" + _menu(leave["prompt"]) + _text.CHOICE_OPEN
                                    + ("\n" + _text.CHOICE_INDENT).join(o["text"] for o in leave["options"]), _tail_sub)
    # dialogue-less [[npc]] default talk: an NPC with NO dialogue (and nothing replacing the plain talk --
    # no attached [[choice]], no opens_shop, no explicit text_id) still keeps a WindowSync talk func, and
    # that WindowSync needs a txid the NPC OWNS. Pointing it at the allocation BASE (500) rendered whichever
    # entry allocated 500 first (the fort-condor swarm bench: 40 silent NPCs all opened the [[choice]]
    # prompt, dead menu rows included). Each gets its own silent "..." line instead. Added LAST so a field
    # with none keeps the previous text layout byte-identical.
    for i, n in enumerate(project.raw.get("npc", [])):
        if i not in npc_pos and _npc_needs_default_talk(project, n):
            npc_pos[i] = _add(n, _text.DEFAULT_SILENT_TALK)
    # [behavior] announce lines: each `do = { announce = "..." }` mints its own dialogue
    # entry (unit-then-branch order -- behaviortoml.build consumes the same keys). Added
    # LAST so a field with no [behavior] keeps the previous text layout byte-identical.
    bh_pos = {}
    for _ui, _bi, _br in _behaviortoml.announce_lines(project.raw):
        bh_pos[(_ui, _bi)] = _add(_br, _br["do"]["announce"])
    # [behavior] hud strips mint their line the same way, keyed ("hud", i) in
    # the same dict (announce keys are (int, int) -- no collision); [IMME] is
    # prepended when absent so a live strip never types in
    for _hi, _h in _behaviortoml.hud_lines(project.raw):
        bh_pos[("hud", _hi)] = _add(_h, _behaviortoml.hud_mes_text(_h))
    # [[numeric_input]] windows (the Treno-stepper substrate): each block mints its value
    # window, per-digit pink cursor overlays, optional button legend + submit echo -- all
    # RAW lines (pinned windows, no speaker/tail; the value/cursor [MPOS] pairs must land
    # byte-exact for the overlay alignment). Keyed (block index, part name).
    ni_pos = {}
    for _ii, _blk in enumerate(project.raw.get("numeric_input", []) or []):
        try:
            _sp = _numinput.from_raw(_blk, _ii)
        except _numinput.NumericInputError:
            continue                                     # validate() reports it; keep minting sane
        for _part, _txt, _strt in _numinput.mes_texts(_sp):
            # tail "" = explicitly NO [TAIL] tag -- every stepper window is pinned ([MPOS])
            # or a system ack; stock's own entries (909's 203-208) carry no tail at all
            ni_pos[(_ii, _part)] = _add_raw(_txt, "", strt=_strt)
    # [[qte]] texts ride the SAME dict under ("qte", i, part) keys (numinput keys are
    # (int, str) pairs -- no collision), so the tuple shape stays put. Stock-verbatim
    # prompt glyph lines + verdicts/score/payout; tail-less system windows all.
    for _qi, _blk in enumerate(project.raw.get("qte", []) or []):
        try:
            _qs = _qte.from_raw(_blk, _qi)
        except _qte.QteError:
            continue
        for _part, _txt, _strt in _qte.mes_texts(_qs):
            ni_pos[("qte", _qi, _part)] = _add_raw(_txt, "", strt=_strt)
    # [[bed]] questions ride the same dict under ("bed", k, part) keys, as [[qte]] does. Each bed mints its
    # Yes/No [CHOO] entry ([PCHC=2,1]: the cancel button answers No, the savepoint confirm's tag) and, when it
    # has a price, the not-enough-gil line. Read straight from the bed's own keys (never through dress_window,
    # which would make every window key a legal [[bed]] key). Added here, after every other window entry, so a
    # field with no [[bed]] keeps the previous text layout byte-identical.
    for _bk, _bd in enumerate(project.raw.get("bed", []) or []):
        if not isinstance(_bd, dict):
            continue
        _q = _text.with_speaker(_bd.get("speaker"), _bed.prompt_text(_bd))
        if wrap is not None:
            _q = _text.wrap_text(_q, wrap)[0]
        _rows = [_text.apply_markup(str(_bd.get("yes_row", _bed.DEFAULT_YES_ROW))),
                 _text.apply_markup(str(_bd.get("no_row", _bed.DEFAULT_NO_ROW)))]
        ni_pos[("bed", _bk, "prompt")] = _add_raw("[PCHC=2,1]" + _q + _text.CHOICE_OPEN
                                                 + ("\n" + _text.CHOICE_INDENT).join(_rows)
                                                 + _text.CHOICE_IMME, None)
        if _bed.price_of(_bd):
            _ng = _text.with_speaker(_bd.get("speaker"), str(_bd.get("no_gil", _bed.DEFAULT_NO_GIL)))
            if wrap is not None:
                _ng = _text.wrap_text(_ng, wrap)[0]
            ni_pos[("bed", _bk, "no_gil")] = _add_raw(_ng, None)
    # the windows a story opens when it is picked on a hub's menu. After every window above, so a field without such a
    # menu keeps the previous text layout byte-identical.
    st_pos = {(c, n): {name: _add_raw(*_choice_entry(win, wrap)) for name, win in windows.items()}
              for c, ch in enumerate(project.raw.get("choice", []))
              for n, (_story, windows) in _story_windows(project, ch).items()}
    # [[text_table]] banks: this field's own [TBLE] string tables, one .mes entry each (rows are
    # \n-separated after the tag -- DialogBoxSymbols.cs:35-38). Added LAST, after every window entry,
    # so a field with no [[text_table]] keeps the previous text layout byte-identical. Tail-less,
    # default (10,1) geometry: a bank is DATA, never opened as a window -- the same shape the Mognet
    # roster entry already ships.
    tt_pos = {}
    for _tt in _texttable.blocks(project.raw):
        tt_pos[_tt.name] = _add_raw(_texttable.entry_text(_tt.rows), "")
    # a closed [[gateway]]'s line (blocked_say): the player's own bubble as he turns back. Added LAST so a
    # field with no blocked exit keeps the previous text layout byte-identical; keyed ("blocked", gi) in
    # the gateway txid map beside the forced-ATE titles (keyed by bare gi).
    for gi, gw in enumerate(project.raw.get("gateway", [])):
        if _gateway_blocked(gw) and isinstance(gw.get("blocked_say"), str) and gw["blocked_say"].strip():
            gw_pos[("blocked", gi)] = _add({}, gw["blocked_say"])
    if not lines:
        return "", {}, {}, [], {}, {}, {}, {}, {}, {}, {}, {}, {}
    # ⚠ THE BACK-SUBSTITUTION, and why it happens HERE and not in the authored TOML. A `[TEXT=bank,slot]`
    # bank is a TXID (FF9TextTool.GetTableText, FF9TextTool.cs:650-659) and txids are assigned BY
    # POSITION, so the id is not knowable until every line is allocated -- which is now. The banks come
    # from `text.txid_map`, the SAME function `build_mes` derives its mapping from, so the substituted id
    # cannot be off by one from the id the entry actually lands on. Run unconditionally: a named bank with
    # no [[text_table]] must fail LOUDLY here (`texttable.resolve` raises), because the in-game symptom is
    # `String.Empty` -- a blank line, no error, which reads as a bug. A line with no named reference is
    # returned byte-identical, so this pass is a no-op for every field that does not use the lane.
    _banks = {_n: _text.txid_map(len(lines))[_p] for _n, _p in tt_pos.items()}
    lines = [_texttable.resolve(_ln, _banks) for _ln in lines]
    body, mapping = _text.build_mes(lines, start_txid=_text.DEFAULT_BASE_TXID, tails=tails, strts=strts)
    # a network moogle's field also ships text entry 0 = the ROSTER (install names + the new identity),
    # at its donor-fixed LOW txid -- legal only in this field's own minted block (validate enforces it)
    if mognet_roster is not None:
        from .content import mognet as _mognet
        names = [str(sp["mognet"]["name"]) for sp in project.raw.get("savepoint", [])
                 if sp.get("mognet") and str(sp.get("mognet", {}).get("name", ""))]
        roster_entry = _mognet.roster_extend(mognet_entry0, names[:1])   # v1: ONE network moogle per field
        body = _text.build_mes_fixed([(0, roster_entry)], tails={0: ""}) + body
    npc_txids = {i: mapping[p] for i, p in npc_pos.items()}
    event_txids = {j: mapping[p] for j, p in ev_pos.items()}
    cutscene_txids = [mapping[p] for p in cs_pos]
    choice_txids = {c: {"prompt": mapping[p],
                        "replies": {oi: mapping[ch_reply_pos[(cc, oi)]]
                                    for (cc, oi) in ch_reply_pos if cc == c}}
                    for c, p in ch_prompt_pos.items()}
    for (c, n), windows in st_pos.items():
        choice_txids[c].setdefault("stories", {})[n] = {name: mapping[p] for name, p in windows.items()}
    on_entry_txids = {k: mapping[p] for k, p in oe_pos.items()}
    ate_txids = ({"prompt": mapping[ate_prompt_pos],
                  "replies": {oi: mapping[p] for oi, p in ate_reply_pos.items()}}
                 if ate_prompt_pos is not None else {})
    chest_txids = {k: mapping[p] for k, p in ch_pos.items()}
    gateway_txids = {gi: mapping[p] for gi, p in gw_pos.items()}   # forced-ATE title-window txids (by gw index)
    coop_txids = {k: mapping[p] for k, p in co_pos.items()}        # [[coop]] gate fire messages (by gate index)
    # {savepoint index: {"prompt": txid, "confirm": txid}} -- the two [CHOO] menus per save point; a
    # network moogle adds its Mognet-act txids + the resolved give_to_id (NOT a txid -- passed through
    # so the injection needn't re-fetch the roster to re-resolve a recipient name)
    savepoint_txids = {}
    for k, pos in sp_pos.items():
        d = {"prompt": mapping[pos[0]], "confirm": mapping[pos[1]]}
        if len(pos) > 2:                                   # the tent row's confirm + no-tents line
            d["tent_prompt"], d["tent_none"] = mapping[pos[2]], mapping[pos[3]]
        savepoint_txids[k] = d
    _passthrough = {"give_to_id", "read_rows_meta", "received_meta"}   # resolved values, not text positions
    for k, d in mg_pos.items():
        savepoint_txids.setdefault(k, {}).update(
            {key: (v if key in _passthrough else mapping[v]) for key, v in d.items()})
    for k, p in act_pos.items():                          # the act's save-line txid
        savepoint_txids.setdefault(k, {})["act"] = mapping[p]
    for k, p in leave_pos.items():
        savepoint_txids[k]["leave"] = mapping[p]
    behavior_txids = {k: mapping[p] for k, p in bh_pos.items()}   # (unit, branch) -> announce txid
    numinput_txids = {k: mapping[p] for k, p in ni_pos.items()}   # (block, part) -> stepper txid
    return (body, npc_txids, event_txids, cutscene_txids, choice_txids, on_entry_txids, ate_txids,
            chest_txids, gateway_txids, coop_txids, savepoint_txids, behavior_txids, numinput_txids)


# --------------------------------------------------------------------------- the build

@dataclass
class FieldResult:
    dict_line: str
    battle: tuple | None = None     # (scene, music) for the [encounter] random primary scene, or None
    battle_bgm: list = _dc_field(default_factory=list)   # extra (scene, song) pairs from [[battle_bgm]]
    fbg: str = ""
    warnings: list = _dc_field(default_factory=list)
    name: str = ""                  # the member name (for shared-text_block reconcile error messages)
    text_block: int = 1073          # the field's mesID -- the `field/<text_block>.mes` key (may be SHARED)
    register_text_block: bool = False   # custom mesID -> emit a MessageFile line so the FieldScene gate passes
    sole_text_block: bool = False       # the block is this field's alone -> it ships a .mes even without a line
    location_line: str | None = None    # authored `LocationName <id> <title>` directive ([field] location)
    mint_lines: list = _dc_field(default_factory=list)   # `3DModel <id> <name>` directives for [[mint]] ids
    # per-language .mes pieces, written by build_mod (NOT build_field) so members that SHARE a text_block
    # merge instead of last-writer-wins clobbering: {lang: (base, inplace, suffix)} where `base` is the
    # donor/synth body, `inplace` is base with its in-place rewrites (logic_edit text / menu_row), and
    # `suffix` is its APPENDED lines (on_entry / logic_add show_line / textcarry). See _reconcile_mes.
    mes_parts: dict = _dc_field(default_factory=dict)


def _autofill_ladder_landing_y(project: FieldProject, wmesh) -> None:
    """Fill an OMITTED navigable-ladder dismount-floor Y from the walkmesh height, so the dismount lands
    at the floor's real height instead of arcing to Y=0 then snapping up (the fall+slingshot on elevated
    floors -- e.g. CPMP). The SetupJump dest's height is -worldY, so the landing Y = -height_at(x,z). A
    flat floor (height 0) is left unchanged, so flat rooms stay byte-identical. Only fills [x, z] landings
    (no explicit Y); an author-supplied Y is respected."""
    if wmesh is None:
        return
    for lad in project.raw.get("ladder", []):
        if not lad.get("navigable"):
            continue
        for key in ("floor_landing", "top_landing"):
            p = lad.get(key)
            if p and len(p) == 2:                      # (x, z) with no Y -> look up the floor height
                h = wmesh.height_at(int(p[0]), int(p[1]))
                if h:                                  # elevated floor (non-zero / on-mesh)
                    lad[key] = [int(p[0]), int(p[1]), -int(h)]


def _autoground_sps(project: FieldProject, wmesh, warnings: list | None = None) -> None:
    """Fill an OMITTED ``[[sps]]`` effect height from the walkmesh, so an author can write ``pos = [x, z]``
    and the kit drops the effect onto the floor at (x, z). The SPS POS op double-negates (engine ``pos.y =
    -Arg1`` AND the render frame negates the walkmesh Y), so the block ``y`` that lands ON the floor is
    ``+height_at(x, z)`` (positive) -- the in-game-proven rule. Only fills a 2-element ``pos`` with no explicit
    ``y``; an author-supplied ``y`` (or a 3-element ``pos``) is respected. Off-mesh / no walkmesh -> a warning
    (the effect would float at y=0)."""
    blocks = project.raw.get("sps") or []
    for b in blocks:
        if not isinstance(b, dict):
            continue
        pos = b.get("pos")
        if not (isinstance(pos, list) and len(pos) == 2) or "y" in b:
            continue                                        # explicit y or a full [x,y,z] -> respect it
        h = wmesh.height_at(int(pos[0]), int(pos[1])) if wmesh is not None else None
        if h is not None:                                   # a real floor height (INCLUDING a flat floor at 0)
            b["y"] = int(h)                                 # +floorY (the SPS double-negation rule)
        elif warnings is not None:
            warnings.append(f"[[sps]] id={b.get('id')}: pos {pos} is off the walkmesh (or no walkmesh) -- "
                            "could not auto-ground; the effect floats at y=0. Give an explicit y, or a "
                            "pos = [x, y, z].")


def build_field(project: FieldProject, layout: ModLayout, *, langs=LANGS) -> FieldResult:
    """Write one field's assets into the mod ``layout``. Returns its registration info."""
    problems = validate(project)
    if problems:
        # name the field: in a campaign build-all the bare words never said WHICH member failed. A borrowed
        # camera/walkmesh that isn't there yet is the fresh-clone case -- the member's assets come from the
        # install, fetched by `fetch-assets` (the stolen-ember first run printed only "camera.bgx not found").
        where = f" {project.toml_path.name}" if project.toml_path is not None else ""
        hint = ""
        if any("borrow scene not found" in p or "reference not found" in p for p in problems):
            one = "fetch-assets <its .field.toml>" if project.field.get("borrow_bg") else "extract-field <id>"
            hint = ("\n  (a fork's camera and walkmesh are read from your install: for a campaign run "
                    f"`ff9mapkit fetch-assets <campaign.toml>` first; for one field, `ff9mapkit {one}`)")
        raise BuildError(f"invalid field project{where}:\n  - " + "\n  - ".join(problems) + hint)

    fbg = project.fbg
    layout.ensure_dirs(fbg, langs=langs)

    # [[mint]] -- ADDITIVE custom model ids (a NEW GEO id, not an override). For each: stage the loose FBX
    # into Models/<type>/<id>/ (re-export a `from` model, or copy an author's `fbx`) + collect its
    # `3DModel <id> <name>` DictionaryPatch directive (DLL-free: DataPatchers registers the id at launch).
    # Pre-fill a placement's animset from the mint so `[[npc]]/[[prop]] model = <mintId>` borrows the
    # source's gestures with no manual `anims`. Must run BEFORE build_script (which reads those anims). mint.py
    mint_lines: list = []
    mint_blocks = list(project.raw.get("mint", []) or [])
    # [[playable]] custom_battle_model -> synthesize a mint of the donor's battle model (so editing it never
    # touches the donor). The matching BattleParameters serial row is emitted mod-globally in _emit_character_data.
    try:
        _pspecs_b = _playable.parse_all(project.raw.get("playable"))
    except _playable.PlayableError:
        _pspecs_b = []                                  # a broken [[playable]] is reported by validate()
    _anim_plans: list = []                              # custom_battle_anims -> (mint) independent-animset plans
    _anim_warnings: list = []
    for _bspec in _playable.custom_serial_specs(_pspecs_b):
        _mb, _bp, _plan = _resolve_playable_battle(_bspec)
        if _mb is not None:                             # a portrait-only spec has no model to mint
            mint_blocks.append(_mb)
        if _plan is not None:
            _anim_warnings.extend(_plan.get("warnings", []))
            if _plan.get("clips"):
                _plan["anim_edits"] = _bspec.get("anim_edits")   # [[playable]] anim_edits = a Blender-edited .glb
                _anim_plans.append(_plan)
    if mint_blocks:
        from .models import mint as _mint
        mints = [_mint.resolve_mint(b) for b in mint_blocks]
        mints_by_id = {m["id"]: m for m in mints}
        for blk in (project.raw.get("npc", []) or []) + (project.raw.get("prop", []) or []):
            mid = blk.get("model")
            mid_int = mid if isinstance(mid, int) else (
                int(mid) if isinstance(mid, str) and mid.strip().isdigit() else None)
            man = mints_by_id.get(mid_int)
            if man and not blk.get("anims") and man.get("anims"):
                blk["anims"] = dict(man["anims"])
        for blk, man in zip(mint_blocks, mints):
            _mint.stage_mint(blk, layout.model_dir(man["type_int"], man["id"]), base_dir=project.base_dir)
            mint_lines.append(man["directive"])
    if _anim_plans:                                     # ship each minted model's OWN animset + register the names
        from .models import anim as _anim
        for _plan in _anim_plans:
            _edits = _plan.get("anim_edits")             # [[playable]] anim_edits -> ship the EDITED animset (persists)
            try:                                         # fail loud rather than ship an incomplete (freezing) set
                if _edits:
                    _glb = Path(_edits)
                    if not _glb.is_absolute() and project.base_dir is not None:
                        _glb = Path(project.base_dir) / _glb
                    if not _glb.is_file():
                        raise BuildError(f"[[playable]] anim_edits: file not found: {_glb} (a Blender-edited .glb "
                                         f"from `playable-anims --export`)")
                    _lbls = {}
                    try:                                 # route by Action NAME (Blender drops the ff9_anim_key stamp)
                        from .battle import characterdelta as _cd_lbl
                        _lbls = {v.lower(): k for k, v in _cd_lbl.battle_motion_labels(_plan["serial"]).items()}
                    except Exception:   # noqa: BLE001  -- catalog/install optional; the numeric-name route still works
                        pass
                    _res = _anim.deploy_battle_animset_edits(_plan["clips"], _plan["mint_id"], str(_glb),
                                                             layout.root, label_keys=_lbls)
                    _written = _res["written"]
                    _anim_warnings.extend(_res.get("warnings", []))
                    if not _res["edited"]:               # a declared edit file that changed nothing -> surface it
                        _anim_warnings.append(f"[[playable]] anim_edits {_edits!r}: 0 motions differ from the donor "
                                              f"(no pose change detected / wrong donor exported)")
                else:
                    _written = _anim.deploy_battle_animset(_plan["mint_id"], _plan["clips"], layout.root)
            except _anim.AnimsetError as ex:
                raise BuildError(str(ex))
            if len(_written) != len(_plan["clips"]):     # every re-pointed name MUST have a shipped clip (else freeze)
                raise BuildError(f"custom_battle_anims: shipped {len(_written)}/{len(_plan['clips'])} clips for "
                                 f"mint {_plan['mint_id']} -- refusing to register motions with no clip")
            mint_lines.extend(_plan["directives"])       # `3DModelAnimation <key> <name>` (rides with `3DModel`)

    camera = resolve_camera(project)
    warnings = list(lint_logic(project))          # story/flag sanity (dangling requires, collisions, dup names)
    warnings += _anim_warnings                     # custom_battle_anims: no-op / shared-clip notices
    pw = cam.pitch_warning(cam.pitch_deg(camera))
    if pw:
        warnings.append(pw)

    # [music] file = "theme.ogg" -- ship a CUSTOM field theme (not a swap of an existing track): add it to the songs under
    # the room's number + deploy the OGG into the mod (DLL-free), then wire the field to play it via music.song =
    # <that number> (build_script/verbatim both read it). Runs BEFORE build_script. A minted new id needs NO
    # PriorityToOGG (no bundled .akb to lose to), so we don't touch the game ini. Needs the FF9 install
    # (reads the stock manifest to extend) + ffmpeg.
    try:
        _theme = _music.mint_field_theme(project.raw.get("music"), project.base_dir, layout.root, field_id=project.id)
    except Exception as e:                                # noqa: BLE001
        raise BuildError(f"[music] file: {e}")
    if _theme is not None:
        project.raw["music"]["song"] = _theme["song_id"]  # wire the field to the minted id
        warnings.append(f"[music] file: this room's own track is song {_theme['song_id']} in the game")

    # BG-borrow (import mode): the DictionaryPatch points the BG lookup at a REAL base-game field
    # (areaID + borrow_bg mapid), so the engine renders that field's art + walkmesh + camera while
    # running OUR script. We ship only the .eb (no custom scene). The borrowed `camera.bgx` still
    # drives movement/scroll derivation + content guidance. Proven path (Session 4). Otherwise build
    # a full custom scene (camera + walkmesh + overlays -> .bgx / .bgi / PNGs).
    borrow_bg = project.field.get("borrow_bg")
    native_bgs = project.field.get("bgs")       # NATIVE custom scene (Moguri/vanilla path): own .bgs + atlas
    cutscene_wmesh = None                       # walkmesh used to auto-route cutscene walks (custom or borrow)
    if native_bgs:
        # Ship atlas.png + <FBG>.bgs.bytes + the custom <FBG>.bgi.bytes and NO .bgx, so the engine's
        # BGSCENE_DEF.LoadResources takes the NATIVE branch (LoadAtlasAndEBG, not ReadMemoriaBGS): a
        # point-sampled atlas + per-tile-depth quads = NO seams + faithful occlusion (the .bgs already
        # carries per-tile depth -- unlike a .bgx, which pins one depth per overlay PNG). This is exactly
        # how Moguri ships (vanilla .bgs + a high-res atlas, no .bgx). Repaint = swap atlas.png / the
        # Memoria PSD pipeline. Area is remapped >= 10 by the importer so the FBG lookup doesn't black-screen.
        bgi_bytes = resolve_walkmesh(project, camera, warnings)
        wmesh = bgi.BgiWalkmesh.from_bytes(bgi_bytes)
        cutscene_wmesh = wmesh
        _validate_content_placement(project, wmesh, warnings)
        _validate_walkmesh_geometry(project, wmesh, warnings)
        _lint_fork_walkmesh_ids(project, wmesh, warnings)      # donor walkmesh-id literals vs a rebuilt mesh
        _lint_tri_attributes(project, wmesh, warnings)         # door strips vs content; inaudible alt footsteps
        _lint_mechanisms(project, wmesh, warnings)
        fm = layout.fieldmap_dir(fbg)
        shutil.copyfile(project.path(native_bgs), fm / f"{fbg}.bgs.bytes")
        if project.field.get("atlas"):
            shutil.copyfile(project.path(project.field["atlas"]), fm / "atlas.png")
        (fm / f"{fbg}.bgi.bytes").write_bytes(bgi_bytes)
        # [[gauge]] on a native scene: the OWN-SCENE USE_BASE_SCENE hybrid -- a <fbg>.bgx that
        # first re-loads THIS field's shipped .bgs+atlas (so per-tile depth is untouched), then
        # appends the gauge fill-state overlays + selector anims after the header's own counts
        # (gauge_layout read them from the same .bgs). Scene-private: fbg is ours, nothing shared.
        _g_resolved, _ = gauge_layout(project)
        if _g_resolved:
            _g_ovls, _g_anims = [], []
            for _gs, _ga, _gb in _g_resolved:
                _g_ovls += _gauge.overlay_blocks(_gs)
                _g_anims.append(_gauge.animation_block(_gs, _gb))
                for _gn, _gpng in _gauge.art_pngs(_gs):
                    (fm / _gn).write_bytes(_gpng)
            _g_text = bgx.build(None, _g_ovls, base_scene=fbg, animations=_g_anims,
                                header_comment=f"{project.name} [[gauge]] blocks (own-scene hybrid)")
            (fm / f"{fbg}.bgx").write_text(_g_text, encoding="utf-8", newline="\n")
        # carry the field's SPS effect bins + spt.tcb (per-scene fire / smoke / magic; they load by the
        # RUNNING scene name, so a fork must ship them under its OWN FBG folder -- else RunSPSCode finds no
        # bin and the effect never draws). The importer staged them in <member>/sps/. -> project-ff9-sps-fork.
        sps_src = project.path("sps")
        if sps_src.is_dir():
            # Tier-1 re-skin: an [[sps_edit]] transforms a donor effect bin IN FLIGHT (recolour/tint/scale/
            # reposition) before it lands in FieldMaps/<FBG>/. spt.tcb + any unmatched .sps pass through
            # verbatim. validate() already dry-ran these, so this is the belt-and-suspenders apply. -> sps.edit.
            sps_edits = project.sps_edits()
            from .sps import edit as _sps_edit
            for sf in sorted(sps_src.iterdir()):
                if not sf.is_file():
                    continue
                dst = fm / sf.name
                if sps_edits and sf.name.endswith(".sps.bytes"):
                    try:
                        sid = int(sf.name[: -len(".sps.bytes")])
                    except ValueError:
                        sid = None
                    if sid is not None:
                        try:
                            edited = _sps_edit.apply_sps_edits(sf.read_bytes(), sps_edits, sps_id=sid)
                        except _sps_edit.SpsEditError as ex:
                            raise BuildError(f"[[sps_edit]] in {project.name} sps {sid}: {ex}")
                        dst.write_bytes(edited)
                        continue
                shutil.copyfile(sf, dst)
    elif not borrow_bg:
        bgi_bytes = resolve_walkmesh(project, camera, warnings)
        wmesh = bgi.BgiWalkmesh.from_bytes(bgi_bytes)
        cutscene_wmesh = wmesh
        # content placement: warn when an NPC / spawn / gateway sits OFF the walkable area -- the
        # recurring in-game mistake (an NPC floats, the player can't reach a trigger). Always checked.
        _validate_content_placement(project, wmesh, warnings)
        # art: warn when a (repainted) layer's PNG aspect won't match its size quad (stretch/misalign).
        _validate_layer_art(project, camera.range, warnings)
        _validate_walkmesh_geometry(project, wmesh, warnings)
        _lint_fork_walkmesh_ids(project, wmesh, warnings)      # donor walkmesh-id literals vs a rebuilt mesh
        _lint_tri_attributes(project, wmesh, warnings)         # door strips vs content; inaudible alt footsteps
        _lint_mechanisms(project, wmesh, warnings)
        overlays = build_overlays(project, range_wh=tuple(camera.range))
        # [[tile_animation]] pictures, then their ANIMATION blocks (tile_animation_layout is the index authority the
        # script side starts them by). No Loop / FrameRate: BG_init would wipe them, the script sets both.
        _t_layout = tile_animation_layout(project)
        overlays += _overlays_of(_tile_animation_rows(project), tuple(camera.range))
        _t_anims = [bgx.Animation(overlays=_t.targets(_tb), camera_id=_t.camera) for _t, _ta, _tb in _t_layout]
        # [[gauge]] fill-state overlays + their SingleFrame ANIMATION selectors append AFTER the
        # layers (gauge_layout is the shared index authority with the script daemon).
        _g_resolved, _ = gauge_layout(project)
        _g_anims = []
        for _gs, _ga, _gb in _g_resolved:
            overlays += _gauge.overlay_blocks(_gs)
            _g_anims.append(_gauge.animation_block(_gs, _gb))
        # multi-camera: write all N CAMERA blocks (overlays carry their camera_id); single-camera
        # fields pass one Cam and are byte-identical to before.
        cameras = resolve_cameras(project)
        scene_cam = cameras if len(cameras) > 1 else camera
        bgx_text = bgx.build(scene_cam, overlays, header_comment=project.field.get("title", project.name),
                             animations=(_t_anims + _g_anims) or None)

        fm = layout.fieldmap_dir(fbg)
        (fm / f"{fbg}.bgx").write_text(bgx_text, encoding="utf-8", newline="\n")
        (fm / f"{fbg}.bgi.bytes").write_bytes(bgi_bytes)
        for layer in project.raw.get("layers", []) + _tile_animation_rows(project):
            src = project.path(layer["image"])
            shutil.copyfile(src, fm / Path(layer["image"]).name)
        for _gs, _ga, _gb in _g_resolved:
            for _gn, _gpng in _gauge.art_pngs(_gs):
                (fm / _gn).write_bytes(_gpng)
    else:
        # BG-borrow ships no walkmesh (the engine uses the borrowed field's real one), but we can still
        # validate content placement against it: [walkmesh] reference (or the sibling walkmesh.bgi the
        # importer wrote). Makes the off-walkmesh guard universal -- borrow forks are the common case.
        ref = _borrow_walkmesh(project)
        cutscene_wmesh = ref
        if ref is not None:
            _validate_content_placement(project, ref, warnings)
            _lint_tri_attributes(project, ref, warnings)          # the borrowed mesh's real strips + footstep floor
            _lint_mechanisms(project, ref, warnings)
        # [[gauge]] on a borrow: ship a USE_BASE_SCENE .bgx under the DONOR scene's name -- the
        # engine loads the donor atlas+EBG first, then appends our fill-state overlays + selector
        # anims at indices after the donor's own counts ([field] borrow_scene_counts pins them).
        # ⚠ scene-name keyed: every field borrowing this donor sees the .bgx; the gauge overlays
        # sit at the authored canvas pos even there, so keep borrow gauges to scratch benches or
        # park them off-canvas until v1.1 grows a per-field guard.
        _g_resolved, _g_donor = gauge_layout(project)
        if _g_resolved:
            _gfm = layout.fieldmap_dir(_g_donor)
            _gfm.mkdir(parents=True, exist_ok=True)
            _g_ovls, _g_anims = [], []
            for _gs, _ga, _gb in _g_resolved:
                _g_ovls += _gauge.overlay_blocks(_gs)
                _g_anims.append(_gauge.animation_block(_gs, _gb))
                for _gn, _gpng in _gauge.art_pngs(_gs):
                    (_gfm / _gn).write_bytes(_gpng)
            _g_text = bgx.build(None, _g_ovls, base_scene=_g_donor, animations=_g_anims,
                                header_comment=f"{project.name} [[gauge]] blocks on {_g_donor}")
            (_gfm / f"{_g_donor}.bgx").write_text(_g_text, encoding="utf-8", newline="\n")

    # the field's 3D-model LIGHTING (MapConfigData: per-floor lights + shadows + per-model colours), shipped
    # under the fork's event name so the engine lights the models like the real field. Loaded by the SAME
    # event name as the .eb (MapConfiguration.LoadMapConfigData, HonoluluFieldMain) whatever the scene is
    # -- native, editable (.bgx) or borrow -- so it ships from any of them -> EVT_<name>.bytes.
    _mcf = mapconfig_bytes(project, warnings)
    if _mcf is not None:
        dst = layout.mapconfig_path(f"EVT_{project.name}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(_mcf)

    # [[sps]] Tier-2 from-scratch effects: auto-ground any pos=[x,z] from the walkmesh (so authors needn't
    # hand-compute floor heights), then write each authored <id>.sps.bytes + supply its tcb into the FBG folder
    # (path-agnostic -- works on native / custom-scene / borrow). The RunSPSCode triggers are emitted separately
    # into the .eb (synth: build_script; verbatim: compose_verbatim_eb). No [[sps]] -> no-op.
    _autoground_sps(project, cutscene_wmesh, warnings)
    _write_authored_sps(project, layout, fbg, warnings=warnings)

    _autofill_ladder_landing_y(project, cutscene_wmesh)   # elevated dismount floors get their real Y
    # --- dialogue + per-language script ---
    mes_body, txids, event_txids, cutscene_txids, choice_txids, on_entry_txids, ate_txids, chest_txids, gateway_txids, coop_txids, savepoint_txids, behavior_txids, numinput_txids = collect_text(project)
    control_value = resolve_control_value(project, camera)
    # faithful text carry: the donor's referenced dialogue, shipped VERBATIM per language and APPENDED after
    # the authored block (its own [TXID=>=1000] re-index keeps it disjoint -- authored text + the hut golden
    # are byte-identical). build_script remaps the grafted windows to these txids. Empty plan -> no change.
    carry_plan = project.carry_text_plan()
    from .content import verbatim as _verbatim                  # verbatim_mes() is read per-language below
    # Verbatim-.eb fork (docs/FORK_FIDELITY.md, the entry-0 carry): ship the donor's WHOLE event script
    # (entry-0 + all objects + all gateways, layout intact, Field() destinations remapped) instead of
    # synthesizing one -- the field runs its real logic. Empty unless the project has a [verbatim_eb] block.
    # the verbatim .eb bypasses build_script, so the field-load hooks ([startup], [[on_entry]], ...) and the
    # additive blocks are applied by _compose_verbatim_build -- else the documented "pair with [startup] to
    # boot a beat" is a silent no-op (the fork would boot at scenario-zero). The bytecode is PER-LANGUAGE, so
    # each language composes onto its own donor (_verbatim_ebs_by_lang); a language with no captured donor
    # ships the us composition and is warned. An [[on_entry]] narration MESSAGE is given a text channel by
    # APPENDING it to the donor `.mes` above the donor's txids (the suffix, added per-language below); its
    # WindowSync resolves into that appended entry. The field-load hooks PREPEND, which is safe even on the
    # ~11% of fields whose Main_Init opens with a 0x06 scenario jump table (edit.insert_in_function moves the
    # body wholesale, IP-relative -- so e.g. a field-206 fork carries its [startup]/[[on_entry]] beats fine).
    # The us composition is shared verbatim with Check + the GUI edit panel (compose_verbatim_eb).
    verbatim_by_lang = _verbatim_ebs_by_lang(project, langs, warnings)
    verbatim_edits = project.logic_edits()
    if verbatim_by_lang:
        # a STANDALONE [[shop]]/[[synthesis]] `zone` opener (a press-region) is synthesized in build_script,
        # which the verbatim path bypasses -- so it is NOT injected here. (An [[npc]] opens_shop IS wired, above
        # by _inject_verbatim_npcs.) The inventory/recipe CSV still ships (mod-write stage). Warn so the zone
        # opener isn't a silent no-op; use an [[npc]] opens_shop instead, or author the zone on a synthesized field.
        _shop_openers = ([s for s in project.raw.get("shop", []) if s.get("zone")]
                         + [b for b in project.raw.get("synthesis", []) if b.get("zone")])
        if _shop_openers:
            warnings.append("a standalone [[shop]]/[[synthesis]] `zone` opener (a press-region) is NOT injected into "
                            "a verbatim fork -- the donor's own .eb ships instead; the inventory/recipe CSV is still "
                            "written. Use an [[npc]] opens_shop (which IS wired), or author the zone on a synthesized "
                            "field.")
    elif verbatim_edits or project.logic_adds():            # [verbatim_eb] present but no `bin` -> nothing composed
        warnings.append(f"[[logic_edit]]/[[logic_add]] on {project.name} were NOT applied -- no verbatim .eb was "
                        "composed ([verbatim_eb] is missing its `bin`). Add the fork's .eb bin or remove the edits.")
    # per-language .mes is composed in pieces here but WRITTEN by build_mod (_write_field_mes), so members
    # that share a text_block (the donor's real mesID -- common in a campaign: e.g. the whole Lindblum Castle
    # is one shared message file 22) merge their edits instead of last-writer-wins clobbering each other's
    # `field/<text_block>.mes`. base = the donor/synth body; inplace = base + in-place rewrites; suffix = the
    # appended lines (their own high txids).
    mes_parts: dict = {}
    if verbatim_by_lang and project.raw.get("coop"):
        warnings.append(f"[[coop]] on {project.name} was NOT applied -- co-op gates are synthesize-path "
                        "only for now (a verbatim fork keeps the donor's whole script). Author the gate "
                        "on a non-verbatim field, or ask for the verbatim seating rung.")
    _shipped_ebs = []
    for lang in langs:
        if verbatim_by_lang:
            comp = verbatim_by_lang[lang]
            eb = comp.eb
            # the donor's WHOLE text (index-txids); base is shared across every member of this text_block
            base = _verbatim.verbatim_mes(project, lang) or ""
            inplace = base
            if comp.edits:                                      # Phase-2 dialogue-string rewrites (per language)
                from . import logic_edit as _logic_edit
                inplace = _logic_edit.apply_logic_text_edits(inplace, comp.edits, lang)
            if comp.menu_row_plan:                              # [[logic_add]] menu_row: splice the row label in
                from . import logic_add as _logic_add
                # ORDER MATTERS: the menu row is spliced into the donor's index-implicit body BEFORE the
                # [[on_entry]]/[[logic_add]] message suffixes -- those carry [TXID=] markers, which
                # verified_mes_splice rejects. Keep the splice in `inplace`, ahead of the `suffix` append.
                try:
                    inplace = _logic_add.apply_menu_row_text(
                        inplace, comp.menu_row_plan, lang, warnings=warnings,
                        own_txids=_verbatim.lang_txid_maps(project).get(lang))
                except _logic_add.LogicAddError as ex:          # match Check: a clean failure, not a traceback
                    raise BuildError(f"[[logic_add]] menu_row in {project.name}: {ex}")
            suffix = comp.suffix.get(lang, "")                 # the appended [[on_entry]]/[[npc]]/... lines
        else:
            eb = build_script(project, lang, txids, control_value, event_txids=event_txids,
                              cutscene_txids=cutscene_txids, walkmesh=cutscene_wmesh,
                              choice_txids=choice_txids, on_entry_txids=on_entry_txids,
                              ate_txids=ate_txids, chest_txids=chest_txids, gateway_txids=gateway_txids,
                              coop_txids=coop_txids, savepoint_txids=savepoint_txids,
                              behavior_txids=behavior_txids, numinput_txids=numinput_txids,
                              warnings=warnings)
            base = mes_body or ""
            inplace = base
            suffix = ""
            if carry_plan:
                from .content import textcarry as _textcarry
                suffix = _textcarry.carried_mes_body(carry_plan, lang)
        eb = _apply_journey_start(project, eb)                  # LAST, so it runs FIRST (both paths meet here)
        eb = _apply_things(project, _apply_home(project, eb))
        layout.eb_path(lang, f"EVT_{project.name}.eb.bytes").write_bytes(eb)
        mes_parts[lang] = (base, inplace, suffix)
        _shipped_ebs.append(eb)
    # the field's EventAnimation clip list (eventanim): a battle return rebuilds every model and re-adds only
    # this list + the five locomotion slots -- without it the player's inactive fidget (and any other clip
    # outside the slots) is gone, and the first frame it plays throws in Memoria's frame smoother.
    _evanim = _eventanim.event_animation_text(_shipped_ebs)
    if _evanim is not None:
        _ea = layout.eventanimation_path(f"EVT_{project.name}")
        _ea.parent.mkdir(parents=True, exist_ok=True)
        _ea.write_text(_evanim, encoding="utf-8", newline="\n")      # no BOM: the parser tests StartsWith

    bg_mapid = borrow_bg if borrow_bg else project.name
    dict_line = f"FieldScene {project.id} {project.area} {bg_mapid} {project.name} {project.text_block}"
    # [field] location = "Prima Vista/Cargo Room" -> the menu/title LOCATION place-name. The engine's loc_name.mes
    # is keyed by the REAL field id, so a custom/forked id is blank without this; the `LocationName <id> <title>`
    # DictionaryPatch directive authors it (and OVERRIDES a fork's inherited donor title). Engine: DataPatchers
    # CustomLocationNames -> FF9TextTool.FieldLocationName. One line; newlines stripped (line-based patch file).
    location_line = None
    _loc_title = project.field.get("location")
    if _loc_title is not None and str(_loc_title).strip():
        _loc_title = " ".join(str(_loc_title).split())   # collapse whitespace/newlines to single spaces
        location_line = f"LocationName {project.id} {_loc_title}"
    battle = None
    e = project.raw.get("encounter")
    if isinstance(e, dict) and e.get("scene") is not None:   # scene is optional (blank = no encounter)
        # a NAME resolves here too -- the Music: line is scene-KEYED, so a name that reached the .eb as an
        # id but stayed a name here would emit a `Battle: BSC_...` the scene-keyed dedupe can't match.
        battle = (int(resolve_encounter_scenes(e)[0]), int(e.get("battle_music", 0)))
    # [[battle_bgm]]: extra scene-keyed battle songs (a verbatim fork's carried scripted/boss battles -- the
    # custom fldMapNo loses the engine's (field, scene) lookup, so the build reproduces each via Music:).
    bgm_pairs = resolve_battle_bgm(project.raw.get("battle_bgm", []))
    # the script is compiled once per language, and each pass appends the same [behavior] notes: the siege
    # example printed its one warning 7 times. Keep each distinct line once, in order.
    warnings = list(dict.fromkeys(warnings))
    return FieldResult(dict_line=dict_line, battle=battle, battle_bgm=bgm_pairs, fbg=fbg, warnings=warnings,
                       name=project.name, text_block=project.text_block, mes_parts=mes_parts,
                       register_text_block=project.register_text_block, sole_text_block=project.sole_text_block,
                       location_line=location_line,
                       mint_lines=mint_lines)


def _field_name(project) -> str:
    return str((project.raw.get("field") or {}).get("name", "?"))


def _blocks_of(projects, key: str) -> list:
    """Every ``[[key]]`` block of the projects, in turn. A lone ``[key]`` table is one block, as it is for the checks."""
    out: list = []
    for p in projects:
        b = p.raw.get(key) or []
        out += b if isinstance(b, list) else [b]
    return out


def _emit_battle_data(projects, layout) -> list:
    """Emit the mod-GLOBAL battle-data CSV deltas from every project's ``[[battle_action]]`` / ``[[status]]``
    blocks -> ``Data/Battle/Actions.csv`` / ``StatusData.csv``. These are always-on global data (NOT
    new-game/entry-restricted), so they aggregate across ALL fields and battles in the build. Reads the base CSVs from the
    install (whole-row replacement); raises BuildError if the install can't be read or an entry is invalid."""
    actions, statuses = _blocks_of(projects, "battle_action"), _blocks_of(projects, "status")
    status_sets, magic_sword_sets = _blocks_of(projects, "status_set"), _blocks_of(projects, "magic_sword_set")
    # [playable.abilities] inline CUSTOM abilities -> NEW Actions.csv rows, MERGED into the same delta as the
    # [[battle_action]] retunes (Actions.csv has one writer -> a minted ability can't clobber a retune, or vice versa).
    playables = _blocks_of(projects, "playable")
    try:
        _specs = _playable.parse_all(playables)
    except _playable.PlayableError as ex:
        raise BuildError(str(ex))
    new_actions = _playable.action_seeds(_specs)
    # a custom ability's `status = [...]` auto-mints a StatusSets row -> MERGE it with any author [[status_set]] (one
    # StatusSets.csv writer; a minted action's status_index points at one of these, so they ride the same build).
    status_sets = status_sets + _playable.status_set_seeds(_specs)
    # a custom ability's `status = [{template/body}]` mints a NEW StatusData row (id 33-63) so the engine can inflict
    # the custom status -> MERGE it into the same StatusData.csv delta as the [[status]] retunes (one writer). (P7)
    new_statuses = _playable.status_data_seeds(_specs)
    if not (actions or statuses or status_sets or magic_sword_sets or new_actions or new_statuses):
        return []
    from .battle import actiondelta as _adelta
    try:
        return _adelta.write_battle_data(layout, actions=actions, statuses=statuses, status_sets=status_sets,
                                         magic_sword_sets=magic_sword_sets, new_actions=new_actions,
                                         new_statuses=new_statuses)
    except _adelta.ActionDeltaError as ex:
        raise BuildError(str(ex))


def _emit_character_data(projects, layout) -> list:
    """Emit the mod-GLOBAL player-side balance CSVs from every project's ``[[character]]`` (BaseStats.csv, per-id
    partial delta) / ``[[leveling]]`` (Leveling.csv, WHOLE-FILE 99 rows) blocks. Always-on global data,
    aggregated across ALL fields and battles. Reads the base CSVs from the install; raises BuildError on a bad entry."""
    characters = _blocks_of(projects, "character")
    levelings = _blocks_of(projects, "leveling")
    ability_gems = _blocks_of(projects, "ability_gem")
    character_params = _blocks_of(projects, "character_param")
    command_sets = _blocks_of(projects, "command_set")
    learns = _blocks_of(projects, "learn")
    playables = _blocks_of(projects, "playable")        # [[playable]] -- a genuine NEW (13th+) character
    if not (characters or levelings or ability_gems or character_params or command_sets or learns or playables):
        return []
    from .battle import characterdelta as _cdelta
    try:
        specs = _playable.parse_all(playables)
    except _playable.PlayableError as ex:
        raise BuildError(str(ex))
    # custom battle look / portrait -> a new BattleParameters serial row per character (the mint of a custom model
    # is staged in build_field; here we emit the serial row that binds the minted GEO + custom AvatarSprite).
    battle_params = [_resolve_playable_battle(b)[1] for b in _playable.custom_serial_specs(specs)]
    try:
        return _cdelta.write_character_data(layout, characters=characters, levelings=levelings,
                                            ability_gems=ability_gems, character_params=character_params,
                                            command_sets=command_sets, learns=learns,
                                            new_basestats=_playable.basestats_seeds(specs),
                                            new_params=_playable.params_seeds(specs),
                                            battle_params=battle_params,
                                            command_set_new_rows=_playable.command_set_seeds(specs),
                                            learns_new=_playable.learn_seeds(specs),
                                            new_commands=_playable.command_seeds(specs),
                                            new_actions=_playable.action_seeds(specs))
    except _cdelta.CharacterDeltaError as ex:
        raise BuildError(str(ex))


def _emit_portraits(projects, layout) -> list:
    """Emit the loose **Face Atlas** override (a custom menu portrait) from every ``[[playable]] portrait``. Reads
    each portrait PNG relative to its field.toml, packs them into one atlas + an append tpsheet (mod-global; the
    character's AvatarSprite cell was pointed at the sprite name in _resolve_playable_battle)."""
    from .content import portrait as _portrait
    portraits, warnings, seen = [], [], set()
    for p in projects:
        pl = p.raw.get("playable")
        if pl is None:
            continue
        try:
            specs = _playable.parse_all(pl)
        except _playable.PlayableError:
            continue                                        # validate() reports a bad [[playable]]
        for s in _playable.custom_serial_specs(specs):
            if not s.get("portrait") or s["avatar"] in seen:
                continue
            try:
                img, w = _portrait.load_portrait(s["portrait"], base_dir=getattr(p, "base_dir", None))
            except _portrait.PortraitError as ex:
                raise BuildError(str(ex))
            portraits.append({"name": s["avatar"], "image": img})
            warnings += w
            seen.add(s["avatar"])
    if portraits:
        try:
            warnings += _portrait.write_face_atlas(layout, portraits)
        except _portrait.PortraitError as ex:              # the packed sheet is too wide for a texture
            raise BuildError(str(ex))
    return warnings


def _emit_item_equip_patch(projects, layout, *, base_equip=None) -> list:
    """Emit the mod-GLOBAL ``Data/Items/ItemEquipPatch.txt`` that lets each custom ``[[playable]]`` character equip
    gear (content/itemequip.py): by default everything its ``borrow`` can, as this mod's ``[[item]] equippable_by``
    rewrites leave that character. Stock Items.csv has no column for an id 12+, so without it the character keeps
    its starting gear and the Equip screen offers nothing. ``base_equip`` is a test seam (``{item_id: [names]}``);
    by default it is read from the install, and no install -> warn + skip (like the other item deltas)."""
    from .content import itemequip as _ie
    from .content import itemdata as _itemdata
    play_blocks = [b for p in projects for b in
                   (p.raw.get("playable") if isinstance(p.raw.get("playable"), list)
                    else ([p.raw["playable"]] if p.raw.get("playable") else []))]
    if not play_blocks:
        return []
    try:
        specs = _playable.parse_all(play_blocks)
    except _playable.PlayableError:
        return []                                          # validate() reports a bad [[playable]]
    if not any(s.get("equip_like") is not None or s.get("equip_add") for s in specs):
        return []
    rewrites = {}                                          # [[item]] equippable_by -> the item's new canon set
    for p in projects:
        for b in p.raw.get("item", []):
            if "equippable_by" not in b or b.get("name") is None:
                continue
            try:
                rewrites[_items.resolve(b["name"])] = _itemdata.encode_characters(b["equippable_by"])
            except ValueError:
                continue                                   # validate() reports a bad [[item]]
    try:
        table = base_equip if base_equip is not None else _ie.base_equip_table()
        text = _ie.build_patch(specs, table, rewrites)
    except _ie.ItemEquipError as ex:
        return [f"custom-character equipment skipped: {ex} -- the character keeps only its starting gear"]
    if not text:
        return []
    path = layout.item_equip_patch_txt
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return ["[[playable]] equipment -> Data/Items/ItemEquipPatch.txt (read at LAUNCH -> RELAUNCH to apply)"]


def _emit_rename_screen(projects, layout) -> list:
    """Emit what the rename screen shows for every custom ``[[playable]]`` character (content/renamescreen.py): a
    background sprite ``FF9_Data/EmbeddedAsset/UI/Sprites/name<id>`` (``rename_art``, else composed from the
    ``portrait``, else a light panel) and its ``CharacterProfile<id>`` line in ``LocalizationPatch.txt``. Without them
    the screen a ``rename`` choice row opens is black, with the raw key for a profile. Images are read relative to the
    field.toml that defines the character."""
    from .content import renamescreen as _rs
    specs_all, warns = [], []
    for p in projects:
        pl = p.raw.get("playable")
        if pl is None:
            continue
        try:
            specs = _playable.parse_all(pl)
        except _playable.PlayableError:
            continue                                        # validate() reports a bad [[playable]]
        for s in specs:
            try:
                png, w = _rs.background(rename_art=s.get("rename_art"), portrait=s.get("portrait"),
                                        base_dir=getattr(p, "base_dir", None))
            except _rs.RenameScreenError as ex:
                raise BuildError(str(ex))
            warns += w
            layout.rename_screen_dir.mkdir(parents=True, exist_ok=True)
            (layout.rename_screen_dir / _rs.sprite_name(s["id"])).write_bytes(png)
            specs_all.append(s)
    text = _rs.localization_patch(specs_all)
    if not text:
        return warns
    layout.localization_patch_txt.parent.mkdir(parents=True, exist_ok=True)
    layout.localization_patch_txt.write_text(text, encoding="utf-8", newline="\n")
    return warns


def _emit_bench_flags(projects, layout) -> list:
    """Emit the mod-GLOBAL ``Data/Characters/BenchFlags.txt``: one ``<CharacterId> <story flag>`` line per custom
    ``[[playable]]`` character with an ``available_when``. The custom engine (patch s172) puts that character on the
    bench exactly when the flag is set -- at field load, after the story's party resets, and when the Party menu or
    a shop opens. Stock Memoria ignores the file, so the warning says the feature needs the custom engine."""
    from .content import benchflags as _bf
    play_blocks = [b for p in projects for b in
                   (p.raw.get("playable") if isinstance(p.raw.get("playable"), list)
                    else ([p.raw["playable"]] if p.raw.get("playable") else []))]
    if not play_blocks:
        return []
    try:
        specs = _playable.parse_all(play_blocks)
    except _playable.PlayableError:
        return []                                          # validate() reports a bad [[playable]]
    text = _bf.build_file(specs)
    if not text:
        return []
    path = layout.bench_flags_txt
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    warns = ["[[playable]] available_when -> Data/Characters/BenchFlags.txt: needs the custom engine (patch s172; "
             "stock Memoria ignores it), read at LAUNCH -> RELAUNCH to apply"]
    # `recruit = true` puts the character in the active party but sets no flag: with the flag clear, the character
    # leaves the bench the first time it leaves the party. Say so unless something in the mod sets the flag.
    for s in specs:
        bit = s.get("available_when")
        if s.get("recruit") and bit is not None and not any(_bf.sets_flag(p.raw, bit) for p in projects):
            warns.append(f"[[playable]] {s['name']} (id {s['id']}): recruit = true does not set its available_when "
                         f"flag {bit}, and nothing in this build does -- set it from a script ([startup] flags, a "
                         f"set_flag), or {s['name']} leaves the bench the first time it leaves the active party")
    return warns


def _emit_ability_features(projects, layout) -> list:
    """Emit the mod-GLOBAL ``AbilityFeatures.txt`` from every project's ``[[ability_feature]]`` blocks (the
    no-DLL ability-effect DSL). Always-on global data, aggregated across ALL fields and battles; a PARTIAL file (only the
    changed abilities) merged per-ability over the base. Raises BuildError on a bad block."""
    from .battle import abilityfeatures as _af
    feats = [b for p in projects for b in _af._as_list(p.raw.get("ability_feature"))]   # tolerate a single [ability_feature] table (dict)
    # + a custom ability's `effect` -> a minted [[ability_feature]] block keyed on its custom AA id (MERGED with the
    # author blocks; one AbilityFeatures.txt writer). parse_all is deterministic, so the id matches the Actions.csv row.
    try:
        feats = feats + _playable.feature_seeds(_playable.parse_all(_blocks_of(projects, "playable")))
    except _playable.PlayableError as ex:
        raise BuildError(str(ex))
    if not feats:
        return []
    try:
        return _af.write_ability_features(layout, feats)          # game defaults to the configured install
    except _af.AbilityFeatureError as ex:
        raise BuildError(str(ex))


def _emit_scripts(projects, layout, mod_name) -> list:
    """Emit + compile the mod scripts DLL (``Memoria.Scripts.<mod_name>.dll``, the Scripts-DLL channel,
    project-ff9-scripts-dll) from every ``[[playable]]`` custom ability that carries ``script =
    {template/body}`` PLUS the mod-global ``[difficulty]`` block (the Overload channel's declarative enemy
    scaling, project-ff9-overload-hooks). Nothing scripted -> a NO-OP (the whole channel is inert, so a
    normal build never touches a compiler). ``parse_all`` is deterministic, so each script's
    ``[BattleScript(id)]`` matches the Actions.csv ``scriptId`` cell repointed in :func:`_emit_battle_data`.
    All sources compile through :func:`overload.compile_tree` (regenerates the single ``IOverload*`` hub --
    the engine registers ONE implementer per interface per DLL). The DLL loads once at the title screen
    -> a RELAUNCH is required (a menu reload won't reload it); the caller/deploy surfaces that. Compiles against the
    INSTALLED engine (version-coupled), so it needs the FF9 install + a C# compiler; raises BuildError if
    either is missing."""
    playables = []
    for p in projects:
        b = p.raw.get("playable", [])
        playables += b if isinstance(b, list) else [b]
    try:
        specs = _playable.parse_all(playables)
    except _playable.PlayableError as ex:
        raise BuildError(str(ex))
    from .battle import deathrules as _deathrules, difficulty as _difficulty, lowhp as _lowhp, \
        rebalance as _rebalance
    try:
        _dif = _difficulty.collect(projects)              # the mod's ONE [difficulty] spec (or None)
    except _difficulty.DifficultyError as ex:
        raise BuildError(str(ex))
    try:
        _reb = _rebalance.collect(projects)               # the mod's ONE [rebalance] spec (or None)
    except _rebalance.RebalanceError as ex:
        raise BuildError(str(ex))
    try:
        _dr = _deathrules.collect(projects)               # the mod's ONE [deathrules] spec (or None)
    except _deathrules.DeathRulesError as ex:
        raise BuildError(str(ex))
    try:
        _lh = _lowhp.collect(projects)                    # the mod's ONE [lowhp] spec (or None)
    except _lowhp.LowHPError as ex:
        raise BuildError(str(ex))
    dif_spec = _dif[0] if _dif else None
    reb_spec = _reb[0] if _reb else None
    dr_spec = _dr[0] if _dr else None
    lh_spec = _lh[0] if _lh else None
    scripts = _playable.script_seeds(specs)
    field_scripts = _playable.field_script_seeds(specs)   # paired [FieldAbilityScript] effects (P7), same DLL + scriptId
    status_scripts = _playable.status_script_seeds(specs)  # custom [StatusScript] behaviours (P7), same DLL
    if (not scripts and not field_scripts and not status_scripts and dif_spec is None and reb_spec is None
            and dr_spec is None and lh_spec is None):
        # de-scripted rebuild: drop any stale Scripts tree (a prior build's .cs + Memoria.Scripts.<Mod>.dll) so a
        # PERSISTENT out dir (campaign/journey/GUI dist) doesn't ship an orphaned formula DLL after the last scripted
        # ability is removed. A fresh tmp build dir has no Scripts/ -> a harmless no-op.
        import shutil as _sh
        _sh.rmtree(layout.scripts_dir, ignore_errors=True)
        return []
    from .battle import scriptsource as _ssrc, scriptcompile as _scomp, overload as _ovl
    try:
        warnings = list(_ssrc.write_scripts(layout, scripts, field_scripts, status_scripts))   # ONE wipe -> all .cs
        _difficulty.write_source(layout, dif_spec)        # emit or REMOVE (build-owned, like Sources/Battle)
        _rebalance.write_source(layout, reb_spec)         # emit or REMOVE (build-owned)
        _deathrules.write_source(layout, dr_spec)         # emit or REMOVE (build-owned)
        _lowhp.write_source(layout, lh_spec)              # emit or REMOVE (build-owned)
        _ovl.compile_tree(layout, mod_name)               # hub regenerated + everything compiled together
    except (_ssrc.ScriptSourceError, _scomp.ScriptCompileError) as ex:
        raise BuildError(str(ex))
    made = ", ".join(
        ([f"{len(scripts)} battle formula(s)"] if scripts else [])
        + ([f"{len(field_scripts)} field effect(s)"] if field_scripts else [])
        + ([f"{len(status_scripts)} status behaviour(s)"] if status_scripts else [])
        + (["[difficulty] enemy scaling"] if dif_spec is not None else [])
        + (["[rebalance] damage scaling"] if reb_spec is not None else [])
        + (["[deathrules] game-over rules"] if dr_spec is not None else [])
        + (["[lowhp] threshold"] if lh_spec is not None else []))
    warnings.append(f"scripted content: built Memoria.Scripts.{mod_name}.dll ({made}). "
                    f"The scripts DLL loads ONCE at the title screen -- RELAUNCH FF9 (~ Reload won't pick it up).")
    if dr_spec is not None and dr_spec.warp_to is not None:
        # the on_defeat DLL half is mod-GLOBAL, but the field half (the tag-10 wipe-warp check) only lands
        # on fields carrying the [deathrules] block -- a wipe in an uncovered battle field revives+flees
        # but does NOT warp and leaves the marker set (the NEXT battle in a covered field would then warp
        # spuriously). Name the gaps: every field build_script gives an after-battle handler -- an armed
        # [encounter] OR a [behavior] `battle` action (_starts_battles, the build's own predicate).
        uncovered = [str((p.raw.get("field") or {}).get("name", "?")) for p in projects
                     if isinstance(p.raw, dict) and _starts_battles(p.raw)
                     and p.raw.get("deathrules") is None]
        if uncovered:
            warnings.append(
                f"[deathrules] on_defeat: battle field(s) {', '.join(uncovered)} (an [encounter] or a "
                f"[behavior] battle) carry no [deathrules] block, so their after-battle handler lacks the "
                f"wipe-warp check -- a wipe there won't warp and leaves the marker bit set. Repeat the "
                f"IDENTICAL [deathrules] block on them.")
        # verbatim members: their battles are the DONOR's (no kit [encounter] to detect), so name any
        # member lacking the block as a softer maybe-gap -- if its donor has battles, the same hole applies.
        verb_uncovered = [str((p.raw.get("field") or {}).get("name", "?")) for p in projects
                          if isinstance(p.raw, dict) and p.raw.get("verbatim_eb") is not None
                          and p.raw.get("deathrules") is None]
        if verb_uncovered:
            warnings.append(
                f"[deathrules] on_defeat: verbatim member(s) {', '.join(verb_uncovered)} carry no "
                f"[deathrules] block -- if their DONOR has battles, a wipe there won't warp (the check "
                f"injects into a verbatim tag-10 only when the block is present). Battle-less donors can "
                f"ignore this.")
    return warnings


def _emit_battle_patch(projects) -> tuple:
    """Aggregate every project's ``[[battle_patch]]`` (scene-scoped) + ``[[battle_enemy]]`` / ``[[battle_attack]]``
    (global by-name) blocks -> (battle_patch_lines, warnings). Mod-GLOBAL reflection patches (always-on, not
    new-game-scoped), so they aggregate across ALL built fields -- the same model as ``[[battle_action]]``.
    Pure/offline (names are the author's; masks come from the committed tables); raises BuildError on a bad
    block. Returns ([], []) when no field carries one (no BattlePatch contribution)."""
    scene_patches = [b for p in projects for b in p.raw.get("battle_patch", [])]
    enemies = [b for p in projects for b in p.raw.get("battle_enemy", [])]
    attacks = [b for p in projects for b in p.raw.get("battle_attack", [])]
    if not (scene_patches or enemies or attacks):
        return [], []
    from .battle import battlepatch as _bp
    try:
        return _bp.build_lines(scene_patches, enemies, attacks)
    except _bp.BattlePatchError as ex:
        raise BuildError(str(ex))


def _emit_start_state(projects, layout, entry_project=None) -> list:
    """Emit the mod-GLOBAL new-game CSV deltas ONCE into the mod root, from the ENTRY field's blocks:
    ``[start_inventory]`` -> ``Data/Items/InitialItems.csv`` (the FULL starting bag, highest-priority-wins) and
    ``[[equipment]]`` -> ``Data/Characters/DefaultEquipment.csv`` (a partial per-character delta, merged by the
    engine). These are mod-global files (not field ``.eb`` bytes), so they're written at the mod-write stage,
    not during eb-synthesis. Returns warnings (the non-entry-field lint + the shadow-hazard note).

    ``entry_project`` (a campaign's entry member) makes the non-entry lint PRECISE: a block on ANY non-entry
    member is warned + ignored, and the emit reads the entry member's block. For a single-field / plain build
    (``entry_project`` None) the sole block-carrier IS the de-facto entry, and >1 carriers is warned."""
    from .content import equipment as _eqp
    from .content import inventory as _inv
    warnings: list = []
    inv_fields = [p for p in projects if p.raw.get("start_inventory")]
    eqp_fields = [p for p in projects if p.raw.get("equipment")]

    def _pick(fields, block):
        """The authoritative carrier of a mod-GLOBAL block (exactly one), plus the non-entry/duplicate lint."""
        if entry_project is not None:                       # campaign: precise -- only the entry member is authoritative
            for p in fields:
                if p is not entry_project:
                    warnings.append(f"{block} is on a NON-entry field ({_field_name(p)}) -- it is mod-global; "
                                    f"put it on the entry field ({_field_name(entry_project)}) only (ignored)")
            return entry_project if entry_project in fields else None
        if len(fields) > 1:                                 # plain build: the first block-carrier is the de-facto entry
            warnings.append(f"{block} is mod-GLOBAL but is on {len(fields)} fields "
                            f"({', '.join(_field_name(p) for p in fields)}) -- only the ENTRY field should carry "
                            f"it; using {_field_name(fields[0])}, ignoring the rest")
        return fields[0] if fields else None

    inv_src = _pick(inv_fields, "[start_inventory]")
    eqp_src = _pick(eqp_fields, "[[equipment]]")
    if inv_src is not None:
        _inv.write_initial_items(layout, inv_src.raw["start_inventory"].get("items", []))
        warnings.append("[start_inventory] -> InitialItems.csv is HIGHEST-priority-wins: it REPLACES the base "
                        "starting bag, a stacked mod folder's InitialItems.csv would SHADOW it, and it only "
                        "affects a true New Game (not a debug-warp/campaign mid-game entry)")
    if eqp_src is not None:
        _eqp.write_default_equipment(layout, eqp_src.raw["equipment"])
    return warnings


def _emit_shops(projects, layout) -> list:
    """Emit the mod-GLOBAL custom-shop inventory delta (``Data/Items/ShopItems.csv``) from EVERY built field's
    ``[[shop]]`` blocks. Unlike the new-game state, shops are NOT entry-restricted -- the engine merges them by
    id, so any field may define its own shops; only their ids must be unique across the mod (a duplicate id is
    warned + last-wins). No ``[[shop]]`` anywhere -> no file written (no base clobber). Returns warnings."""
    warnings: list = []
    shops, seen = [], {}
    for p in projects:
        for sh in p.raw.get("shop", []):
            try:                                            # build doesn't run validate(); don't crash on a bad id
                sid = int(sh["id"])
            except (KeyError, TypeError, ValueError):
                warnings.append(f"[[shop]] on {_field_name(p)} has a missing/invalid id {sh.get('id')!r} -- "
                                f"skipped (run `ff9mapkit lint` for the precise error)")
                continue
            # the two checks are INDEPENDENT (a vanilla id defined twice is both a dup AND an override)
            if sid in seen:
                warnings.append(f"[[shop]] id {sid} is defined twice ({seen[sid]} and {_field_name(p)}) -- the "
                                f"later one wins (the engine merges shops by id)")
            if sid < _shop.FIRST_CUSTOM_SHOP:
                warnings.append(f"[[shop]] id {sid} OVERRIDES vanilla shop {sid} (base shops are "
                                f"0-{_shop.FIRST_CUSTOM_SHOP - 1}); use id >= {_shop.FIRST_CUSTOM_SHOP} for a net-new shop")
            seen[sid] = _field_name(p)
            shops.append(sh)
    # a shopkeeper NPC (opens_shop) pointing at a CUSTOM id (>= 32) that no [[shop]] defines opens an empty
    # shop -- usually a typo or a forgotten [[shop]] block. A vanilla id (0-31) is fine (it's in the base CSV),
    # and a [[synthesis]] shop id is fine too (opens_shop = a synth id opens the SYNTHESIS shop, not a buy shop).
    synth_ids = {int(b["shop"]) for p in projects for b in p.raw.get("synthesis", [])
                 if isinstance(b.get("shop"), int) and not isinstance(b.get("shop"), bool)}
    for p in projects:
        for n in p.raw.get("npc", []):
            ref = n.get("opens_shop")
            if isinstance(ref, int) and not isinstance(ref, bool) \
                    and ref >= _shop.FIRST_CUSTOM_SHOP and ref not in seen and ref not in synth_ids:
                warnings.append(f"[[npc]] {n.get('name', '?')!r} opens_shop = {ref}, but no [[shop]] or "
                                f"[[synthesis]] defines shop {ref} -- it will be empty (define a [[shop]] id = {ref} "
                                f"or a [[synthesis]] shop = {ref})")
    if shops:
        _shop.write_shop_items(layout, shops)
    return warnings


def _emit_synthesis(projects, layout) -> list:
    """Emit the mod-GLOBAL synthesis-recipe delta (``Data/Items/Synthesis.csv``) from every built field's
    ``[[synthesis]]`` + ``[[synthesis_edit]]`` blocks. New recipes are minted above the base max; an edited
    VANILLA recipe re-emits its base row with the changed cells (whole-row-wins merge by id). A synth shop id
    (``Menu(2, id)``) must NOT also be a ``[[shop]]`` buy id -- an id present in ShopItems.csv opens as a BUY
    shop, so the recipes would not show; warned. No blocks anywhere -> no file written. Reads the install's
    base ``Synthesis.csv``; no install -> warn + skip. Returns warnings."""
    warnings: list = []
    shop_ids = set()
    for p in projects:
        for sh in p.raw.get("shop", []):
            try:
                shop_ids.add(int(sh["id"]))
            except (KeyError, TypeError, ValueError):
                pass
    blocks = []
    for p in projects:
        for b in p.raw.get("synthesis", []):
            try:                                            # build doesn't run validate(); don't crash on a bad id
                sid = int(b["shop"])
            except (KeyError, TypeError, ValueError):
                warnings.append(f"[[synthesis]] on {_field_name(p)} has a missing/invalid shop id "
                                f"{b.get('shop')!r} -- skipped (run `ff9mapkit lint` for the precise error)")
                continue
            if sid in shop_ids:
                warnings.append(f"[[synthesis]] shop {sid} is ALSO a [[shop]] buy id -- a shop id present in "
                                f"ShopItems.csv opens as a BUY shop, so the recipes would NOT show (use a free id)")
            blocks.append(b)
    edit_blocks = [b for p in projects for b in p.raw.get("synthesis_edit", []) if isinstance(b, dict)]
    if blocks or edit_blocks:
        notes: list = []                                    # edit-side skip/merge notes -> build warnings
        try:
            _synthesis.write_synthesis(layout, blocks, edit_blocks=edit_blocks, notes=notes)
        except ValueError as e:                             # e.g. no install to read the base Synthesis.csv
            warnings.append(f"synthesis recipes skipped: {e}")
        warnings.extend(notes)
    return warnings


def _emit_item_data(projects, layout) -> tuple:
    """Emit the mod-GLOBAL item-stat deltas (``Data/Items/{Weapons,Armors,Items,Stats,ItemEffects}.csv``) from every
    built field's ``[[weapon]]`` / ``[[armor]]`` / ``[[item]]`` / ``[[equip_bonus]]`` / ``[[item_effect]]`` blocks.
    The engine merges these by id (whole-row), so any field may tune any item; the same item tuned in several blocks
    merges (later overrides per field) -- warned for visibility. Reads the install's base rows (a delta carries the
    full base row); no install -> warn + skip. No blocks anywhere -> nothing written. Returns
    ``(warnings, mint_directives)`` -- a ``[[weapon]] model`` mint's `3DModel` lines join the build's mint_lines."""
    from .content import itemdata as _itemdata
    warnings: list = []
    directives: list = []
    buckets = {"weapon": [], "armor": [], "item": [], "equip_bonus": [], "item_effect": []}
    seen: dict = {}
    for kind in buckets:
        for p in projects:
            for b in p.raw.get(kind, []):
                nm = b.get("name")
                if nm is None:
                    warnings.append(f"[[{kind}]] on {_field_name(p)} has no name -- skipped "
                                    f"(run `ff9mapkit lint` for the precise error)")
                    continue
                key = (kind, str(nm).strip().lower())
                if key in seen:
                    warnings.append(f"[[{kind}]] {nm!r} is tuned in two blocks ({seen[key]} and "
                                    f"{_field_name(p)}) -- edits merge (later overrides per field)")
                seen[key] = _field_name(p)
                buckets[kind].append(b)
    if not any(buckets.values()):
        return warnings, directives
    try:
        directives, wmodel_warns = _itemdata.write_item_data(
            layout, buckets["weapon"], buckets["armor"], buckets["item"],
            buckets["equip_bonus"], buckets["item_effect"])
        warnings += wmodel_warns
    except ValueError as e:                                # e.g. unknown item name / not-a-weapon / no install
        warnings.append(f"item-data patch skipped: {e}")
    return warnings, directives


def _emit_journal_patch(layout) -> list:
    """Emit the mod-GLOBAL ``JournalPatch.txt`` -- the completion-Journal catalog sidecar the s81+
    JournalUI menu reads (the FolklorePatch idiom: every mod folder's copy, low->high). Generated
    from the SHIPPED ``data/journal_catalog.toml`` (:func:`journalcatalog.render_patch`), never
    from field content -- the journal is mod-global, so every built mod carries the current
    catalog and authoring iterates with zero engine rebuilds. Warn-and-skip on failure (the
    _emit_folklore discipline): a catalog problem is `journalcatalog.lint_catalog`'s job to
    REPORT precisely; the build must not crash a whole mod over the journal sidecar."""
    try:
        from . import journalcatalog as _jc
        layout.journal_patch.write_text(_jc.render_patch(), encoding="utf-8", newline="\n")
        return []
    except Exception as e:                                 # noqa: BLE001
        return [f"JournalPatch.txt skipped: {e}"]


def _emit_folklore(projects, layout) -> list:
    """Emit the mod-GLOBAL Folklore codex text -- the three cumulative KeyItem ``.mes`` overlays
    (``FF9_Data/embeddedasset/text/<lang>/keyitem/{imp_name,imp_help,imp_skin}.mes``) from every built
    field's ``[[folklore]]`` blocks. Discovery is by PATH (the engine's cumulative importer probes each
    mod folder) -- no DictionaryPatch registration. Same text across all 7 languages (the kit's
    convention for non-localized custom content). Written UTF-8 no-BOM (the engine reads these via
    ``File.ReadAllText`` = UTF-8 -- NOT cp1252, which would garble curly quotes / accents).

    Also emits the ``FolklorePatch.txt`` registry sidecar (categories + an optional third ``display``
    token per entry, resolved via :func:`ff9mapkit.content.folklore.resolve_display` -- an unresolvable
    ``display`` warns and drops ONLY that token, never the entry -- and an optional 4th ``idle``
    token, resolved via :func:`ff9mapkit.content.folklore.resolve_idle`, meaningful only alongside
    ``display``: an unresolvable ``idle``, or an ``idle`` with no ``display``, warns and drops ONLY
    the idle token).

    Build does NOT run ``validate()`` -> warn-and-skip a bad block, never crash (the recurring lesson);
    ``lint`` reports the precise error via ``_validate_folklore``. Returns warnings."""
    from .content import folklore as _folklore
    warnings: list = []
    blocks: list = []
    seen: dict = {}                                        # id -> field name (dup = later wins + warn)
    for p in projects:
        for b in p.raw.get("folklore", []):
            if not isinstance(b, dict) or "id" not in b:
                warnings.append(f"[[folklore]] on {_field_name(p)} has no id -- skipped "
                                f"(run `ff9mapkit lint` for the precise error)")
                continue
            try:
                iid = _folklore.resolve(b["id"])           # STRICT on the raw value: band 80-254, and a
                #   bool/float/string id REPORTS instead of flooring (the review's silent-truncation find)
                _folklore.render_overlays([b])             # per-block dry-run: name/help/lore must be REAL
                #   strings (never str()-coerced into shipped text) + the [ENDN]/[TXID= structural walls
            except (TypeError, ValueError) as e:
                warnings.append(f"[[folklore]] on {_field_name(p)}: {e} -- skipped")
                continue
            if not isinstance(b.get("name"), str) or not b["name"].strip():
                warnings.append(f"[[folklore]] id {iid} on {_field_name(p)} has no name -- skipped "
                                "(a nameless entry renders a BLANK Key Items row)")
                continue
            if iid in seen:
                warnings.append(f"[[folklore]] id {iid} is defined twice ({seen[iid]} and "
                                f"{_field_name(p)}) -- the later one wins (the earlier block's "
                                "display/idle, if any, drop with it)")
                blocks = [x for x in blocks if int(x["id"]) != iid]
            seen[iid] = _field_name(p)
            # over-budget text still RENDERS (just clips) -> warn-and-ship here; lint ERRORS precisely
            if isinstance(b.get("lore"), str):
                est = _folklore.lore_lines_estimate(b["lore"])
                if est > _folklore.LORE_MAX_LINES:
                    warnings.append(f"[[folklore]] id {iid} lore is ~{est} wrapped lines and WILL CLIP "
                                    f"in-game (the skin popup fits ~{_folklore.LORE_MAX_LINES}; trim to "
                                    f"<= ~{_folklore.LORE_MAX_LINES * _folklore.LORE_CHARS_PER_LINE} chars)")
            if isinstance(b.get("help"), str) and len(b["help"]) > _folklore.HELP_MAX_CHARS:
                warnings.append(f"[[folklore]] id {iid} help is {len(b['help'])} chars and may clip "
                                f"(vanilla max {_folklore.HELP_MAX_CHARS})")
            # THE displayRef LANE (s46 rung 4): resolve now so a bad ref never reaches render_patch_lines
            # -- warn and drop the display ONLY. The entry itself is NEVER skipped for a bad portrait (it
            # still ships its two-token line + full text) -- one notch finer than the warn-and-skip above.
            if b.get("display") is not None:
                try:
                    _folklore.resolve_display(b["display"])
                except (TypeError, ValueError) as e:
                    warnings.append(f"[[folklore]] id {iid} display {b['display']!r} on "
                                    f"{_field_name(p)}: {e} -- shipped without a portrait (text-only pane)")
                    b = dict(b)
                    b.pop("display", None)
            # THE idle LANE: meaningful only alongside display -- same fail-soft law, one notch finer
            # (a bad/orphaned idle drops the IDLE TOKEN ONLY; the entry -- and its display, if any --
            # ships regardless).
            if b.get("idle") is not None:
                if b.get("display") is None:
                    warnings.append(f"[[folklore]] id {iid} idle {b['idle']!r} on {_field_name(p)} has "
                                    "no display -- idle is meaningless without a portrait, dropped")
                    b = dict(b)
                    b.pop("idle", None)
                else:
                    try:
                        _folklore.resolve_idle(b["display"], b["idle"])
                    except (TypeError, ValueError) as e:
                        warnings.append(f"[[folklore]] id {iid} idle {b['idle']!r} on "
                                        f"{_field_name(p)}: {e} -- shipped with the default idle clip")
                        b = dict(b)
                        b.pop("idle", None)
            blocks.append(b)
    if not blocks:
        return warnings
    overlays = _folklore.render_overlays(blocks)
    from .config import LANGS as _LANGS
    path_fns = {"imp_name": layout.keyitem_name_mes, "imp_help": layout.keyitem_help_mes,
                "imp_skin": layout.keyitem_skin_mes}
    for stem, body in overlays.items():
        if not body:                                       # no entry supplies this channel -> no file
            continue
        for lang in _LANGS:
            path = path_fns[stem](lang)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body, encoding="utf-8", newline="\n")
    # the codex registry sidecar (categories + the Key-Items filter set for the s45 engine screen)
    try:
        patch_lines = _folklore.render_patch_lines(blocks)
    except (TypeError, ValueError) as e:                   # a bad category on an otherwise-shipped block
        warnings.append(f"FolklorePatch.txt skipped: {e}")
        patch_lines = []
    if patch_lines:
        layout.folklore_patch.write_text(
            "# ff9mapkit [[folklore]] codex registry -- <keyItemId> <category>\n"
            + "\n".join(patch_lines) + "\n", encoding="utf-8", newline="\n")
    return warnings


def _emit_item_text(projects) -> tuple:
    """Aggregate every built field's ``[[item_text]]`` blocks -> (text_patch_lines, warnings). Item text is a
    mod-GLOBAL ``TextPatch.txt`` (``>DATABASE`` find/replace), so it aggregates across ALL built fields -- the
    same model as ``[[battle_patch]]``. Pure/offline (the strings are the author's, the id resolves by name);
    raises BuildError on a bad block. Returns ([], []) when no field carries one. Dedup-warns the same item's
    name/description set twice (later wins, like the item-data CSV deltas)."""
    from .content import itemtext as _itemtext
    blocks = [b for p in projects for b in p.raw.get("item_text", [])]
    if not blocks:
        return [], []
    warnings: list = []
    seen: dict = {}
    for p in projects:
        for b in p.raw.get("item_text", []):
            nm = b.get("name")
            if nm is None:
                continue                                   # render_block_lines raises the precise error below
            try:                                           # key on the RESOLVED id so name/id aliases of the same
                ident = _items.resolve(nm)                 # item collide (Hi-Potion vs "hi potion" vs 237); an
            except (ValueError, TypeError):                # unresolvable name falls back to its raw form --
                ident = str(nm).strip().lower()            # render_block_lines raises the precise error anyway
            for key in ("display_name", "description"):
                if b.get(key) is None:
                    continue
                sk = (ident, key)
                prev = seen.get(sk)
                if prev is not None:
                    where = (f"twice on {prev}" if prev == _field_name(p)
                             else f"in two fields ({prev} and {_field_name(p)})")
                    warnings.append(f"[[item_text]] {nm!r} {key} is set {where} -- the later one wins")
                seen[sk] = _field_name(p)
    try:
        return _itemtext.render_block_lines(blocks), warnings
    except _itemtext.ItemTextError as ex:
        raise BuildError(str(ex))


_SHARED_SUFFIX_STRIDE = 256     # per-member disjoint window for appended on_entry/logic_add txids on a SHARED
#   text_block (far above any field's message count; base ~1000 + N*256 stays well under the u16 txid ceiling)


def _reconcile_mes(text_block: int, lang: str, members: list) -> str:
    """Compose ONE ``field/<text_block>.mes`` for ``lang`` from every member that SHARES this mesID.

    A field loads its dialogue by ``text_block`` (the 6th DictionaryPatch token), so several members of one
    campaign legitimately share a block -- the whole Lindblum Castle is message file 22. The old per-member
    write (build_field -> ``mes_path``) had each member overwrite that single file, so the LAST-written member
    won and a sibling's plain copy silently CLOBBERED an edited member's ``[[logic_edit]]`` / ``[[on_entry]]``
    text (the regression this fixes). Every member of a real shared block forks the SAME donor message file,
    so plain members are byte-identical to the shared ``base`` and an edited member diverges only at the txids
    it touched. This reconciles them: the shared base + the union of in-place rewrites + the union of appended
    suffixes. It raises :class:`BuildError` on a true conflict (two members rewrite the same line differently,
    members carry different base text for the block, or two appends collide on a txid) -- never silently drops
    an edit. ``members`` = ``[(name, base, inplace, suffix)]``."""
    from .dialogue import parse_mes
    from . import logic_edit as _logic_edit
    members = [m for m in members if (m[1] or m[2] or m[3])]            # drop fully-empty contributors
    if not members:
        return ""
    bases = {b for _n, b, _i, _s in members if b}
    if len(bases) > 1:                                                 # not the same donor message file
        names = ", ".join(sorted(n for n, b, _i, _s in members if b))
        raise BuildError(f"members ({names}) share text_block {text_block} but carry DIFFERENT base dialogue "
                         f"({lang}) -- one shared .mes can't hold both, so one would silently overwrite the "
                         f"other. This happens with verbatim members forked from different message files, or "
                         f"two SYNTHESIZED fields that each author dialogue while keeping the kit-default "
                         f"text_block 1073. Give them distinct text_blocks (a member ships its own .mes only "
                         f"when its textid is a distinct real MesDB key).")
    base = next(iter(bases)) if bases else members[0][2]               # all-synth members have base==""
    base_entries = parse_mes(base)
    merged = base
    owner: dict = {}                                                   # txid -> (member, new_text) applied
    for name, _b, inplace, _s in members:                             # in-place rewrites of donor txids
        if not inplace or inplace == base:
            continue                                                  # a plain member (no divergence)
        for txid, ent in parse_mes(inplace).items():
            be = base_entries.get(txid)
            if be is None:
                raise BuildError(f"member {name}: an in-place .mes edit on text_block {text_block} ({lang}) "
                                 f"adds a new txid {txid} -- expected only rewrites of existing donor lines.")
            if ent.text == be.text:
                continue                                              # this txid unchanged by this member
            if txid in owner:
                if owner[txid][1] != ent.text:
                    raise BuildError(f"members {owner[txid][0]} and {name} both rewrite txid {txid} of shared "
                                     f"text_block {text_block} ({lang}) to different text -- consolidate the "
                                     f"edits onto one member or split the block.")
                continue                                              # identical rewrite -> apply once
            merged = _logic_edit.verified_mes_splice(merged, txid, ent.text, lang=lang)
            owner[txid] = (name, ent.text)
    # appended lines (on_entry / logic_add / textcarry): union, dedup identical, guard txid collisions. Each
    # member gets a DISJOINT suffix-txid window (build_mod's suffix_txid_offset), so order-independence is
    # real: sort the deduped suffixes by their first appended txid -> the merged bytes don't depend on the
    # project list order (deterministic output).
    seen_suffix: set = set()
    suffix_owner: dict = dict.fromkeys(parse_mes(merged), None)       # txid -> member (None = the donor body)
    pending = []                                                      # (min_txid, suffix) to append, sorted
    for name, _b, _i, suffix in members:
        if not suffix or suffix in seen_suffix:
            continue                                                  # dedup an identical append
        seen_suffix.add(suffix)
        stxids = list(parse_mes(suffix))
        for txid in stxids:
            if txid in suffix_owner and suffix_owner[txid] != name:
                other = suffix_owner[txid] or "the donor body"
                raise BuildError(f"member {name}: an appended .mes line txid {txid} on text_block {text_block} "
                                 f"({lang}) collides with {other} -- appended lines on a shared text_block "
                                 f"need unique txids (build_mod assigns disjoint windows; a collision here means "
                                 f"a hand-set text_block or txid).")
            suffix_owner[txid] = name
        pending.append((min(stxids) if stxids else 0, suffix))
    tail = "".join(s for _t, s in sorted(pending, key=lambda p: p[0]))
    return merged + tail


def _assign_suffix_offsets(projects) -> None:
    """Give each member that SHARES a text_block a disjoint ``suffix_txid_offset`` window, so their appended
    on_entry/logic_add lines occupy non-overlapping txid ranges in the single shared ``.mes`` (their
    donor-derived :func:`_appended_txid_base` is otherwise identical -> a collision). Members on a UNIQUE block
    (the common case) keep offset 0 -> byte-identical output. Mutates ``projects`` in place (set before build)."""
    by_block: dict = {}
    for p in projects:
        by_block.setdefault(p.text_block, []).append(p)
    for members in by_block.values():
        if len(members) > 1:
            for i, p in enumerate(members):
                p.suffix_txid_offset = i * _SHARED_SUFFIX_STRIDE


#: The .mes of a room in which nobody says anything: one empty line. The game loads a room's text on every visit, and a block
#: without a single line is an error to it ("Failed to load embaded resources" in output_log.txt), which breaks its loader off
#: half way. An empty FILE would not do: the engine skips it.
NO_LINES = "_[TXID=0][STRT=0,1][ENDN]"


def _write_field_mes(results: list, layout, langs) -> None:
    """Write each field's ``field/<text_block>.mes`` ONCE per language, reconciling members that share a
    text_block (:func:`_reconcile_mes`). A block with a single contributing member takes a fast path that
    writes its exact bytes (``inplace + suffix``) -- so every non-shared field is byte-identical to the old
    per-member write (no golden-test churn); only genuinely shared blocks go through the merge. A field without a line
    ships :data:`NO_LINES` if the block is its own (``sole_text_block``). On a block that others may have lines on it ships
    nothing, because a deploy of that one room would put its file in the place of theirs."""
    alone = {r.text_block for r in results if r.sole_text_block}
    groups: dict = {}                                                 # (text_block, lang) -> [(name, parts)]
    for r in results:
        for lang, parts in r.mes_parts.items():
            groups.setdefault((r.text_block, lang), []).append((r.name, parts))
    for (text_block, lang), members in groups.items():
        if len(members) == 1:
            _name, (_base, inplace, suffix) = members[0]
            body = inplace + suffix
        else:
            body = _reconcile_mes(text_block, lang, [(n, b, i, s) for n, (b, i, s) in members])
        if not body and text_block in alone:
            body = NO_LINES
        if body:
            layout.mes_path(lang, text_block).write_text(body, encoding="utf-8", newline="\n")


def _dictionary_lines(results, extra_directives=()) -> list:
    """The DictionaryPatch lines for a built mod: a ``MessageFile <block> <name>`` registration for each distinct
    CUSTOM text block (``register_text_block``), THEN the per-field ``FieldScene`` lines. A custom mesID must be
    registered or DataPatchers SKIPS the FieldScene (`if (!MesDB.ContainsKey(mesID)) continue;` -> "invalid
    message file ID" -> the field never loads); the name is just a MesDB label (the field text loads by NUMERIC
    mesID via field/<block>.mes). Base blocks (e.g. the default 1073) are already in MesDB and ship no line. This
    is what lets every room have a block of its own (default_text_block; in a journey campaign._own_text_blocks).
    ``extra_directives`` are mod-global directive lines (e.g. ``[[playable]]`` ->
    ``CharacterDefaultName <id> <SYM> <name>``) that ride the same drop-in DictionaryPatch. A line that is there already
    is not written again."""
    mes_reg = sorted({r.text_block for r in results if getattr(r, "register_text_block", False)})
    field_lines: list[str] = []
    mint_lines: list[str] = []
    for r in results:
        field_lines.append(r.dict_line)
        if getattr(r, "location_line", None):    # [field] location -> the LocationName <id> <title> directive
            field_lines.append(r.location_line)
        for ml in getattr(r, "mint_lines", []) or []:   # [[mint]] -> `3DModel <id> <name>` (dedup across members)
            if ml not in mint_lines:
                mint_lines.append(ml)
    directives = list(dict.fromkeys([*mint_lines, *extra_directives]))
    return [f"MessageFile {b} MES_DWIX_{b}" for b in mes_reg] + directives + field_lines


def _foreign_registrations(dict_patch, new_lines, own=()) -> list:
    """``FieldScene`` and ``BattleScene`` ids an EXISTING DictionaryPatch registers that ``new_lines`` does not -- i.e. the
    fields and battles a wholesale rewrite of that file would unregister. Empty for a fresh/absent file, and empty
    when the build is a superset (a re-build of the same set, or of more). ``own`` = ``(kind, id)`` of those that are
    this build's own to drop."""
    try:
        old = dict_patch.read_text(encoding="utf-8-sig").splitlines()   # -sig: a Notepad BOM must not hide line 1
    except (OSError, UnicodeDecodeError):
        return []                                        # absent/unreadable -> nothing to lose

    def ids(lines):
        # (kind, id) -> name, across BOTH scene directives. A campaign ships fields AND battles into one
        # folder, so a BattleScene line here is a registration this build would silently unregister exactly
        # like a foreign FieldScene. Keyed by KIND too: the custom field band and a minted battle-scene id
        # can overlap, and a FieldScene must never satisfy a BattleScene of the same number.
        out = {}
        for ln in lines:
            p = ln.split()
            if len(p) >= 5 and p[0] == "FieldScene":
                out[("FieldScene", p[1])] = p[4]         # FieldScene <id> <area> <mapid> <NAME> <block> (the emitter at build_field)
            elif len(p) >= 4 and p[0] == "BattleScene":
                out[("BattleScene", p[1])] = p[2]        # BattleScene <id> <NAME> <BBG>
        return out

    keep = {*ids(new_lines), *((kind, str(i)) for kind, i in own)}
    return [f"{i} ({n})" if k == "FieldScene" else f"{k} {i} ({n})"
            for (k, i), n in sorted(ids(old).items()) if (k, i) not in keep]


def _merge_foreign_registrations(dict_patch, new_lines) -> list:
    """``new_lines``, with the existing DictionaryPatch's FOREIGN registrations kept in front -- the
    lines belonging to fields this build does not emit. Lines this build DOES own (its FieldScene ids,
    and any MessageFile block it re-registers) are dropped from the kept set so the new ones replace
    them rather than duplicating. Foreign lines keep their original relative order, so each
    ``MessageFile`` still precedes the ``FieldScene`` that uses it."""
    try:
        old = dict_patch.read_text(encoding="utf-8-sig").splitlines()   # -sig: a Notepad BOM must not hide line 1
    except (OSError, UnicodeDecodeError):
        return list(new_lines)
    mine_fields, mine_blocks, mine_scenes = set(), set(), set()
    for ln in new_lines:
        p = ln.split()
        if len(p) >= 5 and p[0] == "FieldScene":
            mine_fields.add(p[1]); mine_blocks.add(p[5] if len(p) > 5 else None)
        elif len(p) >= 2 and p[0] == "MessageFile":
            mine_blocks.add(p[1])
        elif len(p) >= 4 and p[0] == "BattleScene":
            mine_scenes.add(p[1])

    def mine(ln):
        p = ln.split()
        if len(p) >= 2 and p[0] in ("FieldScene", "LocationName"):
            return p[1] in mine_fields
        if len(p) >= 2 and p[0] == "MessageFile":
            return p[1] in mine_blocks
        # A BattleScene THIS build re-emits must be dropped from the kept set so the new line replaces it;
        # without this the merge kept the stale one and the battle build appended a duplicate registration.
        if len(p) >= 2 and p[0] == "BattleScene":
            return p[1] in mine_scenes
        return False

    keep = [ln for ln in old if ln.strip() and not mine(ln) and ln not in new_lines]
    return keep + list(new_lines)


def _foreign_donor_lines(fork_donor_patch, new_lines) -> list:
    """An existing ForkDonorPatch's FOREIGN ``<forkId> <donorRealId>`` rows -- the mappings belonging to
    forks this build does not emit. The DictionaryPatch twin of ``_merge_foreign_registrations``: the file
    is rewritten wholesale, so installing one fork into a folder that already holds another would drop the
    other's donor mapping and silently switch its fork-gated behaviors off. Comments + blank lines are
    dropped (the header is regenerated); a row this build re-emits is dropped so the new one replaces it."""
    try:
        old = Path(fork_donor_patch).read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError):
        return []                                        # absent/unreadable -> nothing to keep
    mine = {ln.split()[0] for ln in new_lines}
    keep = []
    for ln in old:
        s = ln.strip()
        if not s or s.startswith(("#", ";")):
            continue
        if s.split()[0] not in mine and s not in keep:
            keep.append(s)
    return keep


def _build_battles(battles, layout: ModLayout) -> list:
    """Build a campaign's battles into the mod of its rooms: their :class:`ff9mapkit.battle.build.BattleResult`."""
    from .battle.build import BattleBuildError, build_battlemap
    out = []
    for b in battles:
        try:
            out.append(build_battlemap(b, layout))
        except BattleBuildError as ex:
            raise BuildError(f"battle {b.label}: {ex}") from ex
    return out


def _stamp_battles(results, layout: ModLayout) -> list:
    """What the record of a build says of its battles: what they are registered as, and their files."""
    return [{"id": r.scene_id, "name": r.name, "bbg": r.bbg,
             "files": sorted({f.relative_to(layout.root).as_posix() for f in r.written})} for r in results]


def _remove_leftover_battles(layout: ModLayout, last: "dict | None", now, registered) -> None:
    """:func:`_remove_leftovers` for the battles: the files that the last build made for them and this one did not. A model
    that a battle was skinned with stays where something else in this build (``registered``, its lines) goes on using it."""
    from .dictpatch import mint_model_ids
    models = mint_model_ids(registered)
    from .stamp import battles_of
    keep = {f for b in now for f in b["files"]}
    for b in battles_of(last):
        for rel in b.get("files", []):
            f = layout.root / rel
            if rel in keep or f.parent.name in models or layout.root not in f.resolve().parents:
                continue
            f.unlink(missing_ok=True)
            for d in f.parents:                          # ... and the folders that are empty now
                if d == layout.root or not d.is_dir() or any(d.iterdir()):
                    break
                d.rmdir()


def _remove_leftover_songs(layout: ModLayout, last: "dict | None", mine) -> list:
    """Take the songs out of a build folder that no room has any more: of rooms that are gone, or that lost their
    ``[music] file`` (``mine`` = the ids of the rooms that have one in this build), and the ones that older kits numbered from
    1000 up, a new one for each build. Of those, one that something in this mod plays stays, since somebody may have added
    it by hand. A list that has no added song left goes too: it would hide those of the mods below. Returns what to say."""
    from . import sound
    from .deploystack import songs_played
    added, rooms = sound.songs_at(layout.root), {m.get("id") for m in (last or {}).get("members", [])}
    if last is None or not added:
        return []
    played, gone, nameless = None, [], []
    for e in added:
        room = sound.room_of(e)
        if room is not None and room in rooms and room not in mine:
            gone.append(e)
        elif room is None and e["resource_id"] == f"Sounds01/BGM_/custom{e['id']}":
            played = songs_played(layout.root) if played is None else played
            if ("music", e["id"]) not in played:
                nameless.append(e)
    if not (out := [*gone, *nameless]):
        return []
    for e in out:
        ogg = layout.root / sound.override_rel_path(e["resource_id"])
        for f in (ogg, ogg.with_name(ogg.stem + ".akb.bytes")):
            f.unlink(missing_ok=True)
    path = sound.manifest_override_path(layout.root)
    ids = {e["id"] for e in out}
    if left := [e for e in added if e["id"] not in ids]:
        stock = [e for e in sound.parse_manifest(path.read_text(encoding="utf-8")) if e["id"] < sound.MINT_ID_BASE["music"]]
        path.write_text(sound.serialize_manifest([*stock, *left]), encoding="utf-8", newline="\n")
    else:
        path.unlink()
    return ([f"took out song{'s'[:len(nameless) != 1]} {', '.join(str(e['id']) for e in nameless)}, which nothing in this mod "
             f"plays: earlier builds left {'it' if len(nameless) == 1 else 'them'}"] if nameless else [])


def _remove_leftovers(layout: ModLayout, last: "dict | None", projects) -> None:
    """Delete the files that the LAST build of this folder (``last``, its stamp) made for a room or a dialogue block
    this one no longer has. The game finds a room's files by NAME and its dialogue by number, registered or not: a room
    renamed because another campaign had its name still shipped the old files, which went on hiding the other's."""
    names, blocks = {p.name.lower() for p in projects}, {p.text_block for p in projects}
    for m in (last or {}).get("members", []):
        name, block = str(m.get("name", "")), m.get("text_block")
        if name.lower() not in names and Path(name).name == name:
            files = [layout.eb_path(lang, f"EVT_{name}.eb.bytes") for lang in LANGS]
            for f in (*files, layout.mapconfig_path(f"EVT_{name}"), layout.eventanimation_path(f"EVT_{name}")):
                f.unlink(missing_ok=True)
            for d in layout.fieldmaps_dir.glob("FBG_N*"):
                if d.name.split("_", 2)[2:] == [name]:                      # FBG_N<area>_<name>
                    shutil.rmtree(d)
        if block not in blocks:
            for lang in LANGS:
                layout.mes_path(lang, block).unlink(missing_ok=True)


def build_mod(projects, out_root, *, mod_name="FF9CustomMap", author="", description="",
              langs=LANGS, entry_project=None, preserve_existing=False,
              allow_reflow=False, battles=(), stamp_source=None, stamp_context="standalone") -> dict:
    """Build one or more fields into a mod at ``out_root``; write the registration files. ``entry_project``
    (a campaign's entry member) makes the mod-global new-game-state lint precise -- see :func:`_emit_start_state`.
    ``battles`` (:class:`ff9mapkit.battle.build.BattleProject`) are built into the same mod: a campaign's own.

    ``preserve_existing`` keeps registrations already in ``out_root``'s DictionaryPatch that this build
    does not emit -- for INSTALLING into a shipping mod folder that holds other fields. Without it, a
    build that would drop foreign registrations refuses (see the rule at the write site).

    ``allow_reflow`` accepts a build that MOVES an existing member's story-flag window
    (:mod:`ff9mapkit.stamp`). Without it such a build REFUSES, because those bits are save-persistent and
    the window is derived from a member's position rather than stored -- so it moves silently. The diff is
    computed against ``out_root``'s previous ``.ff9build.json`` BEFORE anything is written, so a refusal
    leaves nothing half-built. ``stamp_source`` records what the stamp was built from."""
    from . import stamp as _stamp
    layout = ModLayout(Path(out_root).resolve())
    # Within-build distinct-identity guard: a field's .eb / FBG scene / mapconfig are keyed by its `name`
    # (EVT_<name>, FBG_N<area>_<name>) and its registration by `id`, both written once per member -- two
    # members sharing either would silently clobber. Fail loud (the cross-FOLDER case is deploystack's job;
    # this is the within-ONE-build case for a hand-authored campaign).
    _dup_names = sorted({p.name for p in projects if [q.name for q in projects].count(p.name) > 1})
    if _dup_names:
        raise BuildError(f"two campaign members share the field name(s) {_dup_names} -- their EVT_<name>.eb / "
                         f"FBG scene / mapconfig would clobber each other. Rename one.")
    _dup_ids = sorted({p.id for p in projects if [q.id for q in projects].count(p.id) > 1})
    if _dup_ids:
        raise BuildError(f"two campaign members share the field id(s) {_dup_ids} -- their DictionaryPatch "
                         f"registration would clobber. Give each a distinct id.")
    if battles:
        from .campaignbattles import clashes
        if wrong := clashes([(b.label, b) for b in battles], [(p.id, f"room {p.name}") for p in projects]):
            raise BuildError("\n".join(wrong))
    # THE STAMP DIFF, BEFORE A SINGLE BYTE IS WRITTEN. A member's flag window is derived from its POSITION
    # and recorded nowhere, so it slides silently on a delete/reorder/flags_per_field change; the bits are
    # save-persistent. Computing the stamp here (it is pure over `projects`) means a build that would move
    # one REFUSES instead of being reported after the fact.
    _new_stamp = _stamp.compute(projects, mod_name=mod_name, source=stamp_source, context=stamp_context)
    _last_stamp = _stamp.read(layout.root)
    _stamp_diff = _stamp.diff(_last_stamp, _new_stamp)
    if _stamp_diff.blocking and not allow_reflow:
        raise BuildError(_stamp_diff.refusal(there=layout.root))
    _assign_suffix_offsets(projects)                    # disjoint on_entry/logic_add txid windows on shared blocks
    results = [build_field(p, layout, langs=langs) for p in projects]
    _write_field_mes(results, layout, langs)            # shared-text_block-safe .mes (was per-member in build_field)
    fights = _build_battles(battles, layout)

    # [[playable]] -> mod-global CharacterDefaultName directive lines (the 13th+ character's menu/battle name,
    # per language). Aggregated across members (a duplicate id is caught here); parse errors fail the build.
    _play_blocks = [b for p in projects for b in
                    (p.raw.get("playable") if isinstance(p.raw.get("playable"), list)
                     else ([p.raw["playable"]] if p.raw.get("playable") else []))]
    try:
        _pspecs = _playable.parse_all(_play_blocks)
    except _playable.PlayableError as ex:
        raise BuildError(str(ex))
    charname_lines = _playable.name_directive_lines(_pspecs)
    status_icon_lines = _playable.status_icon_directive_lines(_pspecs)   # BuffIcon/DebuffIcon for custom statuses (P7)
    # Crash guard: a bare `[party] add = [12]` for a custom-band id (12-63) that NO [[playable]] defines anywhere
    # in the mod would emit B_PARTYADD(12) but allocate no PLAYER -> partyadd() null-derefs at field load. The
    # recruit=true / add-by-name paths can't hit this (they carry/require a definition); only a raw numeric id
    # can, so validate it here where the whole mod's [[playable]] set is known (mirrors the opens_shop guard).
    _defined_playable_ids = {s["id"] for s in _pspecs}
    for p in projects:
        _pty = p.raw.get("party")
        _adds = _pty.get("add") if isinstance(_pty, dict) else None
        for m in (_adds if isinstance(_adds, list) else []):
            if (isinstance(m, int) and not isinstance(m, bool)
                    and _party.CUSTOM_MIN <= m <= _party.CUSTOM_MAX and m not in _defined_playable_ids):
                raise BuildError(f"[party] add = [{m}] recruits a custom 13th+ character (id {m}) that no "
                                 f"[[playable]] block defines -- add a [[playable]] with id = {m} (or use "
                                 f"recruit = true on it). Without a definition the game crashes when the field "
                                 f"loads (no PLAYER is allocated for id {m}).")

    # THE FOREIGN-REGISTRATION RULE. `build` emits a WHOLE mod, so it writes its output folder's
    # DictionaryPatch wholesale -- correct for a fresh dist/, destructive for a LIVE folder other fields
    # already share: it silently unregisters every field this build doesn't emit. Their .eb/.mes survive,
    # so nothing looks wrong until the engine black-screens on the field whose FieldScene line vanished
    # (observed 2026-07-18: an "Install to game" left three fields' assets in place and dropped two
    # fields' registrations). `preserve_existing` KEEPS those foreign lines -- the right behaviour when
    # installing one field INTO a shipping folder; without it a net loss is refused, not silently done.
    # In the build folder of a campaign, what its last build registered is the campaign's own: a room that is
    # gone by now was taken out of it, and refusing would leave no way to build it again.
    _own = ({*(("FieldScene", m.get("id")) for m in _stamp.rows_of(_last_stamp)),
             *(("BattleScene", b.get("id")) for b in _stamp.battles_of(_last_stamp))}
            if stamp_source and Path(stamp_source).resolve().parent in layout.root.parents else ())
    item_warns, weapon_mint_lines = _emit_item_data(projects, layout)     # (a weapon's own model has a line to register, too)
    _battle_lines = [ln for r in fights for ln in ([r.dict_line] if r.dict_line else []) + r.extra_dict_lines]
    _new = _dictionary_lines(results, [*charname_lines, *status_icon_lines, *weapon_mint_lines, *_battle_lines])
    _lost = _foreign_registrations(layout.dictionary_patch, _new, _own)
    if _lost and preserve_existing:
        _new = _merge_foreign_registrations(layout.dictionary_patch, _new)
    elif _lost:
        raise BuildError(
            f"refusing to overwrite {layout.dictionary_patch}: it registers {len(_lost)} field(s) or battle(s) this "
            f"build does not emit -- {', '.join(_lost[:4])}{' ...' if len(_lost) > 4 else ''}. A `build` "
            f"writes a WHOLE mod, so it would unregister them (their files would stay on disk, and the "
            f"engine would black-screen on them). Pass --preserve-existing to install alongside them, "
            f"build to a fresh --out, or use `tools/deploy_field.py <field.toml> --id <n>` (reversible).")
    layout.dictionary_patch.write_text("\n".join(_new) + "\n", encoding="utf-8", newline="\n")

    # BattlePatch.txt = the per-encounter BGM block (Battle:/Music:) + the Phase-4 by-name enemy/attack/scene
    # tuning blocks ([[battle_patch]] / [[battle_enemy]] / [[battle_attack]]). Both are mod-global reflection
    # patches that coexist in one file -- each Battle:/AnyEnemyByName: selector opens an independent patch.
    # Battle:/Music: is SCENE-keyed (BtlBgmPatcherMapper) and mod-GLOBAL, so emit each scene ONCE -- the
    # [encounter] primary scene + every [[battle_bgm]] pair, first occurrence wins (a later dup would just
    # restate the same scene's song).
    bp_lines: list[str] = []
    seen_songs: dict = {}                              # scene -> the first-wins song already emitted for it
    bgm_conflicts: list[str] = []
    for r in results:
        for scene, mus in (([r.battle] if r.battle else []) + list(r.battle_bgm)):
            if scene in seen_songs:
                if seen_songs[scene] != mus:           # one scene, two different songs -> only one can win
                    bgm_conflicts.append(
                        f"battle scene {scene} has conflicting songs ({seen_songs[scene]} vs {mus}); keeping "
                        f"{seen_songs[scene]} (the Music: override is scene-keyed + mod-global -- one song per "
                        f"scene). Auto-imported forks never hit this (FF9's scene->song is consistent); it means "
                        f"a hand-authored [encounter] battle_music / [[battle_bgm]] disagrees with the donor.")
                continue
            seen_songs[scene] = mus
            bp_lines += [f"Battle: {scene}", f"Music: {mus}"]
    tune_lines, bp_warnings = _emit_battle_patch(projects)
    bp_warnings = list(bp_warnings) + bgm_conflicts
    bp_lines += tune_lines
    bp_text = "\n".join(bp_lines) + "\n" if bp_lines else ""
    for b, r in zip(battles, fights):                   # each battle's lines in a block of its own, which
        from .battle import battlepatch as _bp, build as _battle      # `battle-deploy` finds again and replaces
        try:
            owner, lines, warns = _battle.patch_block(b, r)
        except _battle.BattleBuildError as ex:
            raise BuildError(f"battle {b.label}: {ex}") from ex
        bp_text = _bp.merge_battle_patch(bp_text, lines, owner)
        bp_warnings += [f"battle {b.label}: {w}" for w in (*r.warnings, *warns)]
    if bp_text:
        layout.battle_patch.write_text(bp_text, encoding="utf-8", newline="\n")
    elif layout.battle_patch.exists() and not preserve_existing:
        # OWN this file the way we own DictionaryPatch. build writes a WHOLE mod but never cleans out_root
        # (the only rmtree is scripts_dir), so a bare `if bp_lines:` left the PREVIOUS build's BattlePatch
        # behind once the author dropped their last battle block -- still patching a scene the mod no longer
        # mentions, and (once a campaign co-builds battles) a stale file for the battle build to append into.
        # `preserve_existing` = installing INTO a shipping folder, where another deploy's sentinel-marked
        # block legitimately lives (battlepatch.merge_battle_patch) -- never delete there.
        layout.battle_patch.unlink()

    # TextPatch.txt = item NAME/DESCRIPTION overrides ([[item_text]] -> >DATABASE find/replace). Mod-global,
    # same drop-in mechanism as the dictionary/battle patches; read once at startup -> a change needs a RELAUNCH.
    text_lines, text_warnings = _emit_item_text(projects)
    if text_lines:
        layout.text_patch.write_text("\n".join(text_lines) + "\n", encoding="utf-8", newline="\n")

    # ForkDonorPatch.txt = the fork-fidelity donor map (one `<forkId> <donorRealId>` per FORKED member), so
    # the s24-s33 behaviors gated on a real fldMapNo -- off-mesh exemptions, the name-keyed overlay-occlusion
    # offsets, scroll player-binds -- still fire for the custom id. A fork missing this file builds, boots and
    # looks subtly wrong with NO error anywhere (most visibly: character-vs-overlay occlusion breaks for the
    # whole donor field). Emitted HERE because `build --out` ships a COMPLETE standalone mod: it was previously
    # written only at deploy time (tools/deploy_field.py), so a fork INSTALLED rather than deployed from the
    # repo lost every fork-donor behavior. NOVEL fields have no donor -> no file (same non-empty guard as the
    # battle/text patches above). build_campaign writes its own copy AFTER this one -- deliberately, and it
    # must stay: its plan.members carry a real_id for every member, including a member toml written before
    # import recorded a donor, so campaign's set is a SUPERSET of what _verbatim_donor_id can see here.
    donor_lines = []
    for p in projects:
        donor = _verbatim_donor_id(p)
        if donor and p.id is not None and donor != p.id:
            donor_lines.append(f"{p.id} {donor}")
    if donor_lines:
        if preserve_existing:      # installing INTO a shipping folder -> keep the OTHER forks' mappings
            donor_lines = _foreign_donor_lines(layout.fork_donor_patch, donor_lines) + donor_lines
        layout.fork_donor_patch.write_text(
            "# ff9mapkit fork-fidelity: <forkId> <donorRealId>\n" + "\n".join(donor_lines) + "\n",
            encoding="utf-8", newline="\n")

    # mod-global new-game starting state (CSV deltas, written once into the mod root -- not field bytes)
    start_warnings = _emit_start_state(projects, layout, entry_project)
    start_warnings += _emit_shops(projects, layout)
    start_warnings += _emit_synthesis(projects, layout)
    start_warnings += _emit_folklore(projects, layout)
    start_warnings += _emit_journal_patch(layout)
    start_warnings += item_warns
    start_warnings += _emit_battle_data([*projects, *battles], layout)       # (these three tables are one file each for
    start_warnings += _emit_character_data([*projects, *battles], layout)    # the whole mod, and a battle can tune them too)
    start_warnings += _emit_portraits(projects, layout)
    start_warnings += _emit_item_equip_patch(projects, layout)
    start_warnings += _emit_bench_flags(projects, layout)
    start_warnings += _emit_rename_screen(projects, layout)
    start_warnings += _emit_ability_features([*projects, *battles], layout)
    start_warnings += _emit_scripts(projects, layout, mod_name)
    start_warnings += bp_warnings
    start_warnings += text_warnings

    # Cross-field lock hygiene (movement survey Tier-2): a member that warps into a SIBLING whose script
    # never grants control ships a guaranteed arrival softlock -- the one lock bug no single-field
    # validator can see. Literal Field() targets only; destinations outside this build are out of scope.
    if len(projects) > 1:
        from . import eblint as _eblint_x
        _eb_by_id = {}
        for p in projects:
            if p.id is None:
                continue
            try:
                _eb_by_id[p.id] = layout.eb_path(langs[0], f"EVT_{p.name}.eb.bytes").read_bytes()
            except OSError:
                continue
        start_warnings += [str(i) for i in _eblint_x.lint_warp_grants(_eb_by_id)]

    layout.mod_description.write_text(
        "<Mod>\n"
        f"    <Name>{mod_name}</Name>\n"
        f"    <Author>{author}</Author>\n"
        f"    <InstallationPath>{mod_name}</InstallationPath>\n"
        "    <Category></Category>\n"
        f"    <Description>{description}</Description>\n"
        "</Mod>\n",
        encoding="utf-8", newline="\n")

    from . import sound as _sound
    _made = _stamp_battles(fights, layout)
    if not preserve_existing:                           # (a shipping folder holds other builds' rooms too)
        _remove_leftovers(layout, _last_stamp, projects)
        _remove_leftover_battles(layout, _last_stamp, _made, _new)
        start_warnings += _remove_leftover_songs(layout, _last_stamp, {
            p.id for p in projects if (p.raw.get("music") or {}).get("song") == _sound.room_song(p.id)["id"]})

    # LAST, so the stamp only ever describes a build that actually completed: an exception above leaves the
    # PREVIOUS stamp in place, and the next run diffs against the last good build rather than a phantom.
    # `finalize` adds the content digest here rather than in `compute` -- the resolution table has to be
    # derivable BEFORE the build (that is what lets the diff refuse one), but hashes can only exist after
    # the bytes do. This is what makes `ff9mapkit verify-build` able to answer "is what is installed still
    # what the build produced", which the resolution table alone cannot.
    _new_stamp = _stamp.finalize({**_new_stamp, **({"battles": _made} if _made else {})}, layout.root)
    _stamp.write(layout.root, _new_stamp)

    return {"root": str(layout.root), "fields": [r.fbg for r in results],
            # the battles built with the rooms: [{"id", "name", "bbg", "files"}], as the record has them
            "battles": _made,
            "stamp": _new_stamp, "stamp_diff": _stamp_diff,
            "dictionary": [r.dict_line for r in results],
            # `MessageFile <block> MES_DWIX_<block>` for every CUSTOM (non-real) mesID this build registers.
            # NOT folded into "dictionary" (the one-FieldScene-line-per-field view whose [0] callers summarize).
            # deploy_field.py MUST append these: an unregistered block fails DataPatchers' MesDB gate, which
            # SKIPS the whole FieldScene -> the field never registers -> black screen.
            "message_file_lines": [f"MessageFile {b} MES_DWIX_{b}"
                                   for b in sorted({r.text_block for r in results
                                                    if getattr(r, "register_text_block", False)})],
            # extra per-field DictionaryPatch directive lines (currently `LocationName <id> <title>` from
            # [field] location) -- NOT folded into "dictionary" (which is the one-FieldScene-line-per-field view
            # used for field counts / [0] summaries). deploy_field.py / deploy_campaign append these too.
            "location_lines": [r.location_line for r in results if r.location_line],
            # [[mint]] `3DModel <id> <name>` directives (order-preserving dedup) -- deploy_field.py /
            # deploy_campaign append these to DictionaryPatch AND the staged Models/<type>/<id>/ FBX ships.
            "mint_lines": list(dict.fromkeys([ml for r in results
                                              for ml in (getattr(r, "mint_lines", []) or [])]
                                             + weapon_mint_lines)),
            # [[playable]] `CharacterDefaultName <id> <SYM> <name>` directives (the 13th+ character's name, per
            # language) -- mod-global; deploy_field.py merges them by (id, lang) so a re-deploy replaces cleanly.
            "charname_lines": list(charname_lines),
            # custom-status `BuffIcon`/`DebuffIcon <statusId> <spriteIndex>` directives (P7) -- mod-global; ride the
            # same DictionaryPatch, registered at launch so the icon shows in every status display.
            "status_icon_lines": list(status_icon_lines),
            "warnings": [w for r in results for w in r.warnings] + start_warnings}
