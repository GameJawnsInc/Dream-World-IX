"""Form specs + parsers for the editor (tk-FREE, fully testable).

Each logic section is described by a list of :class:`Field` specs (key, label, kind). The UI renders a
form generically from a spec; this module converts between the form's raw widget values and the
entity dict (:func:`build_entity` / :func:`entity_to_values`) and parses the text fields. Keeping all
parsing/normalization here (not in the Tk layer) means the tricky bits are unit-tested without a
display, exactly like the Blender ``bridge`` is bpy-free.

The contract: ``build_entity(spec, entity_to_values(spec, e)) == e`` for any entity ``e`` whose keys
are covered by ``spec`` (round-trip), proven in ``tests/test_editor_forms.py``.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from .. import archetypes as _archetypes

# field kinds
STR, INT, OPTINT, BOOL, PRESET, COORD, PAIR, ZONE, ITEMCOUNT, FLAGREF, FLAGPAIR, STRLIST = (
    "str", "int", "optint", "bool", "preset", "coord", "pair", "zone", "itemcount", "flagref", "flagpair",
    "strlist")
# [startup] kinds: a scenario beat (number or area name), and the two list-of-table levers it carries
SCENARIOREF, FLAGDICTLIST, BYTEDICTLIST = "scenarioref", "flagdictlist", "bytedictlist"
ARRIVALLIST = "arrivallist"   # [[player.arrival]] rows: "entrance, x, z[, face]" per row (the dict-list idiom)
LATERLIST = "laterlist"       # [[gateway]] later rows: "flag, field id[, entrance]" per row, in story order
FLOAT = "float"        # an OPTIONAL float (e.g. battle camera tweak offsets); empty -> None, like OPTINT
# CATINT -- an Info Hub reference the BUILD resolves to a numeric id: a number -> int, a catalog NAME -> the
# name string (kept verbatim in the .toml, exactly like FLAGREF/SCENARIOREF). Its Browse picker still fills
# the ID (:func:`wants_id`), because a picker LABEL is not always a resolvable identifier -- the warm
# 'encounter' kind lists "Goblin, Fang -- Evil Forest (field 250, random)". Use it wherever the build calls a
# catalog resolver (build.resolve_encounter_scenes, build.resolve_npc_model) instead of a bare int().
CATINT = "catint"
# cutscene-step kinds: a movement target (a name OR "x, z"), a route (list of those), a gesture (name OR id)
POINT, PATH, ANIM = "point", "path", "anim"
# ANIMSET -- the five movement slots of an [[npc]] as ONE text field: "stand=560, walk=571" <-> {slot: id}.
# The only DICT-valued form kind: every other kind is a scalar or a list, and str()-ing a dict through
# entity_to_values wrote `{'stand': 560}` into the widget and back out as a parse error.
ANIMSET = "animset"
# ENUM -- one of a fixed set of words (``Field.choices``); blank omits the key. The Qt form renders a
# non-editable combo, the tk form a read-only one -- and a hand-authored value outside the set is SHOWN (and
# refused by the parser), never silently dropped by a combo that cannot display it.
ENUM = "enum"
# POLYZONE -- a world-XZ outline of 3 or more points (``[[surface]] zone``: a triangle is in when its centre is).
# The same "x z; x z; ..." text as ZONE, but ZONE is a TRIGGER quad (4 corners, or 5 with the doubled last
# one) and its parser refuses a triangle or a hexagon the build accepts here.
POLYZONE = "polyzone"
# FACING -- a facing byte: a whole number 0..255 on the game's own compass (0 = south, 64 = west, 128 = north,
# 192 = east; blank omits the key). The same number an OPTINT held, with the range the build enforces checked
# as it is typed -- and its own kind so the Qt form can draw a compass beside the box (the tk form shows the
# plain box). What a compass point looks like ON SCREEN depends on the field's camera: editor.screenframe.
FACING = "facing"
# the slots the field engine drives (content.npc.ANIM_ORDER), spelled where the form layer can see them
# without importing the .eb writer.
ANIM_SLOTS = ("stand", "walk", "run", "left", "right")
# Catalog kinds whose picker is a WORKSPACE dialog (a rendered clip preview), not the Info Hub index.
# The tk editor has no such dialog, so its form renders NO Browse for them -- a button whose picker
# cannot answer is a dead control, and the round-6 census counted six of those.
# ``beat`` is the story-beat list (flags.SCENARIO_MILESTONES): the Workspace opens its picker over
# that table; the Info Hub index has no such kind. ``battlebg`` / ``battlescene`` are the battle.toml
# form's picture-card pickers (workspace/battlecards.py).
MODEL_SCOPED_CATALOGS = frozenset({"anim", "animset"})     # their picker needs the block's MODEL
GUI_ONLY_CATALOGS = MODEL_SCOPED_CATALOGS | {"beat", "battlebg", "battlescene", "battletype"}

PRESETS = _archetypes.names()         # built-in archetype names for the combo (also accepts a custom string)
# what a blank beat box and a blank flag-list box say they take (the generic "a beat name or id" and
# "a flag name or id" were wrong for both: a beat's names are AREAS, and the list wants name, value)
BEAT_PLACEHOLDER = "a beat number or an area name"
FLAGLIST_PLACEHOLDER = "name, 1; other, 0"


@dataclass
class Field:
    key: str
    label: str
    kind: str
    help: str = ""
    default: object = None            # for BOOL: the value omitted from the file (e.g. once=True)
    catalog: str = None               # comma-separated Info Hub kinds -> render a "Browse..." picker button
    placeholder: str = None           # override the generated line-edit placeholder (:func:`placeholder_for`)
                                      # -- for a catalog whose FIRST kind's labels aren't typeable identifiers
    file: str = None                  # a QFileDialog name-filter (e.g. "Audio (*.wav *.mp3)") -> the Qt
                                      # editor renders a Browse-for-file button; the tk editor shows a
                                      # plain entry (value stays an ordinary STR either way)
    concept: str = None               # a workspace.concepts term -> the Qt form renders a "?" badge on the
                                      # label that opens the plain-language concept card (Phase 5 learnability)
    advanced: bool = False            # an expert field -> the Guided beginner mode tucks it into a per-form
                                      # 'Advanced options' drawer (Phase 7). Fields whose help starts with
                                      # "advanced" are auto-detected too; this flags the rest (e.g. the mesID).
    choices: tuple = None             # ENUM: the words the key accepts (blank = omit it). INT / OPTINT: words
                                      # the box takes in place of a number (:data:`GATEWAY_WORDS`)
    choice_labels: dict = None        # {word: what the Qt dropdown SHOWS for it}. The file still takes
                                      # the bare word; a code like UPR is not something to memorise.
    blank_label: str = None           # ENUM: the words on the dropdown's first row (the key left out) --
                                      # what the build does then, instead of a bare "(not set)"
    group: str = None                 # this field OPENS a section of the form: the Qt editor prints the
                                      # words as a heading above it, and every field after it belongs to
                                      # that section until the next one that names a group. A long form is
                                      # scanned by its headings (who / says / where / when), not read top
                                      # to bottom. Display only -- the tk editor and the parser ignore it.
    folds: str = None                 # ITEMCOUNT: a SIBLING key the build reads as the count when the value
                                      # carries none (a [[chest]]'s `item = "Potion"` + `count = 5`). The form
                                      # shows it folded into this box ("Potion, 5"); the spec OWNS it, so a
                                      # save that writes the folded list drops the sibling (:func:`owned_keys`).


# --- section specs (the editor's logic vocabulary) ---------------------------------------
# One shared explanation of the speech-bubble pointer codes -- reused across the NPC / EVENT / CHEST / CHOICE
# specs so the gloss reads identically everywhere (each spec appends its own default).
_TAIL_HELP = ("which corner the speech bubble's pointer sits at (it aims at the speaker); a "
              "'forced' row keeps that corner")
# The window-tail codes the build accepts, in the order a person reads them: the three upper corners, the
# three lower, the four forced, then the game's own placing. Spelled here, not imported, because this module
# stays import-light -- test_editor_forms holds it equal to content.text.TAIL_CODES, the build's own set.
TAIL_CHOICES = ("UPR", "UPL", "UPC", "LOR", "LOL", "LOC", "UPRF", "UPLF", "LORF", "LOLF", "DEFT")
TAIL_LABELS = {
    "UPR": "Upper right (UPR)", "UPL": "Upper left (UPL)", "UPC": "Upper center (UPC)",
    "LOR": "Lower right (LOR)", "LOL": "Lower left (LOL)", "LOC": "Lower center (LOC)",
    "UPRF": "Upper right, forced (UPRF)", "UPLF": "Upper left, forced (UPLF)",
    "LORF": "Lower right, forced (LORF)", "LOLF": "Lower left, forced (LOLF)",
    "DEFT": "Placed by the game (DEFT)",
}


def _tail_field(default="UPR", note=""):
    """The ``tail`` row of a spec: a dropdown of :data:`TAIL_CHOICES`, whose first row says what the
    build uses when the key is left out (``default`` -- UPR for a line someone speaks, DEFT for the
    centered system box a chest opens)."""
    return Field("tail", "Window tail", ENUM, _TAIL_HELP + note, choices=TAIL_CHOICES,
                 choice_labels=TAIL_LABELS, blank_label=f"Default: {TAIL_LABELS[default]}")


# WHERE AN EXIT LEADS THAT HAS NO FIELD ID: the words its box takes in place of one. Spelled here, not imported,
# because this module stays import-light -- test_editor_forms holds them equal to the build's own (hometoml).
HOME_WORDS = ("hub", "end")
GATEWAY_WORDS = HOME_WORDS + ("worldmap",)
EXIT_LABELS = {"hub": "hub: back to the hub", "end": "end: back to the hub, and the story is finished",
               "worldmap": "worldmap: out to the world map"}
_FACING_HELP = ("click the compass, or type the game's own number: 0 = south, 64 = west, 128 = north, "
                "192 = east")
# WHERE A POSITION COMES FROM. These hints used to end "usually placed in Blender", which sent the
# author out of the app for something it does with a click. The app's own surface is named first -- the
# Workspace Editor's ROOM, which sits beside this very form since the Place tab retired into it
# (direction B) -- and Blender stays, because a scene.toml still wins where it sets the same key.
_PLACE_POS = "drag it on the room beside this form, or place it in Blender"
_PLACE_ZONE = "draw it on the room beside this form (Regions), or in Blender"

FIELD_SPEC = [
    Field("id", "Field ID", INT, "a unique number for your field (use >= 4000)"),
    Field("name", "Name", STR, "short tag, e.g. MY_ROOM (letters, digits, underscore)"),
    Field("area", "Area", INT, "must be >= 10 (lower areas don't render in-game)"),
    Field("text_block", "Text block", OPTINT, "leave empty to follow the field id (registered for you); set it only to share dialogue with another field or to keep a fork's original block", concept="mes",
          advanced=True),
    Field("title", "Title", STR, "a human label for your own notes (optional)"),
    Field("location", "Location", STR, 'the in-game menu place-name (the "LOCATION" card), e.g. "Mog\'s Hut"; '
                                       "blank = a fork inherits its donor's, a new field shows none"),
    Field("borrow_bg", "Borrow BG", STR, "advanced: reuse a real field's art; leave blank otherwise",
          concept="bg-borrow"),
]
NPC_SPEC = [
    Field("name", "Name", STR, "a label (also links this NPC to its Blender marker)", group="Who it is"),
    Field("preset", "Preset", PRESET, "who it looks like (any archetype/creature)",
          catalog="archetype,creature"),
    Field("model", "Model", CATINT, "advanced: a custom model instead of a preset — an id or an exact GEO "
          "name", catalog="model"),
    Field("animset", "Animset id", OPTINT, "advanced: with a custom model (also add anims in the .toml)"),
    Field("anims", "Movement clips", ANIMSET,
          "advanced: pin the five movement clips this NPC plays — Browse previews the model's own clips; "
          "blank = resolved from the model/preset",
          catalog="animset", advanced=True, placeholder="stand=560, walk=571"),
    Field("dialogue", "Dialogue", STR, "the line shown when the player talks to it", group="What it says"),
    Field("speaker", "Speaker name", STR, "optional name before the line, e.g. Vivi (or [VIVI] for a renameable party name)"),
    _tail_field(),
    Field("pos", "Position (x, z)", COORD, "where it stands on the floor; " + _PLACE_POS,
          group="Where it stands"),
    Field("face", "Facing", FACING, "which way it stands — " + _FACING_HELP),
    Field("requires_flag", "Appears when flag set", FLAGREF,
          "story gate: show only after this flag (name or index) is set", catalog="flag",
          group="When it appears"),
    Field("requires_flag_clear", "Appears when flag clear", FLAGREF,
          "show only while this flag (name or index) is unset", catalog="flag"),
]
GATEWAY_SPEC = [
    Field("name", "Name", STR, "a label (links to its Blender marker)"),
    Field("to", "To field id", INT, "the field id to send the player to, or one of the list: back to the hub, "
          "the end of the story, the world map", choices=GATEWAY_WORDS, choice_labels=EXIT_LABELS),
    Field("entrance", "Entrance", OPTINT, "which entrance to arrive at (default 0)"),
    Field("zone", "Zone (x z; x z; ...)", ZONE, "the trigger quad; " + _PLACE_ZONE),
    Field("requires_flag", "Opens when flag set", FLAGREF, "only usable once this flag (name/idx) is set",
          catalog="flag"),
    Field("requires_flag_clear", "Opens when flag clear", FLAGREF, "only usable while this flag is unset",
          catalog="flag"),
    Field("later", "Later leads to", LATERLIST,
          "where it leads instead once a story flag is set: 'flag, field id' or 'flag, field id, entrance'. "
          "Several rows (split by ';') go in story order; the last one whose flag is set wins. hub or end can "
          "stand for the field id, and then the flag can be left out",
          placeholder="flag, field id"),
    # a CLOSED exit (build._gateway_block_branches): stock Dali's turn-back. The tick is the one switch -- the
    # three keys under it only shape what happens, so unticking really opens the exit and keeps the line.
    Field("blocked", "Closed", BOOL,
          "turn the player back here instead of warping: he says the line below and walks back out of the "
          "zone. No story flags needed. With 'Opens when flag ...' above it is closed only while that flag "
          "keeps it shut (a locked door that says so)", default=False, group="Closed exit"),
    Field("blocked_say", "Line when turned back", STR,
          "what the player says as he turns back (blank = he just walks back)"),
    Field("blocked_back", "Walk back to (x, z)", COORD,
          "advanced: the floor point he walks to; blank = just behind the zone, away from its front edge"),
    Field("blocked_scenario_min", "Closed from beat", SCENARIOREF,
          "advanced: closed only from this story beat on (a number or an area name; blank = always)"),
    Field("blocked_scenario_max", "Closed until beat", SCENARIOREF,
          "advanced: ...and only before this beat (exclusive; blank = no end)"),
]
# [[surface]] (walkmesh triangle attributes, build._apply_surfaces): the words its two keys take. Mirrors
# build.SURFACE_FOOTSTEP / SURFACE_BLOCKS (the build's own tables) and is FENCED against them in
# test_editor_forms -- spelled here so the form layer stays free of the builder's import chain.
SURFACE_FOOTSTEPS = ("alt", "normal")
SURFACE_BLOCKS = ("player", "npc", "both", "none")
SURFACE_SPEC = [
    # No `name`: the build reads none, and rows apply in FILE ORDER (a later row wins where two set the same
    # bit), so a row is its position in the list. The zone is spatial -- drawn on the room (Regions -> Surface)
    # like a gateway's; the form owns what the row DOES and the floor it is held to.
    Field("footstep", "Footstep", ENUM,
          "alt = these triangles play the alternate footstep sound (a wooden bridge, a rug — set the sound "
          "under Player & entry); normal = the ordinary sound; blank = leave them as they are",
          choices=SURFACE_FOOTSTEPS),
    Field("blocks", "Closed to", ENUM,
          "player = a door strip: the player cannot step onto it (NPCs, and the player's own cutscene walks, "
          "still can); "
          "npc = NPCs are kept off; both = everyone; none = open it again; blank = leave it as it is",
          choices=SURFACE_BLOCKS),
    Field("floor", "Floor", CATINT,
          "only this floor: its number (0, 1, ...) or its name in the walkmesh .obj (its o line); blank = "
          "every floor",
          placeholder="a floor number, or its o name"),
    Field("zone", "Zone (x z; x z; ...)", POLYZONE,
          "only the triangles whose centre is inside this outline (3 or more points) — a triangle is marked "
          "whole; draw it on the room beside this form (Regions, Surface). Blank, with no floor = every "
          "triangle"),
]
EVENT_SPEC = [
    Field("name", "Name", STR, "a label (links to its Blender marker)"),
    Field("message", "Message", STR, "text shown when the player steps in", group="What it says"),
    Field("speaker", "Speaker name", STR, "optional name before the message (blank for an unsigned popup)"),
    _tail_field(),
    # ITEMCOUNT, not PAIR: the build resolves a NAME here too (build.py's [[event]] step), and a PAIR box
    # int()-ed "Potion" -- a valid `give_item = ["Potion", 1]` mounted a page asking the author to fix it
    Field("give_item", "Give item (id/name, count)", ITEMCOUNT,
          'the item and how many, e.g. "Potion, 1" or "232, 1" (a name or an id)', group="What it does"),
    Field("received", "Item-get window", BOOL, "for Give item: show the real centered 'Received <item>!' box "
          "(needs no message; with one, your text fills the box and you own its codes)",
          default=False),
    Field("require_space", "Skip if bag full", BOOL, "for Give item: chest-style — don't fire if you can't carry it",
          default=False),
    Field("gil", "Gil", OPTINT, "gil to award"),
    Field("set_flag", "Set flag (name/idx, val)", FLAGPAIR, "raise a story flag, e.g. boss_dead, 1 (name or index)"),
    Field("once", "Fire once", BOOL, "off = fires every step you stand in it", default=True,
          group="Where and when it fires"),
    Field("flag", "Once-flag", FLAGREF, "advanced: the save flag that remembers this event has run — filled "
          "in when the event is added, so it stays put when rows are added or removed (blank = the "
          "build numbers it by its place in the file). A flag number or a named flag.",
          catalog="flag", advanced=True),
    Field("zone", "Zone (x z; x z; ...)", ZONE, "the trigger quad; " + _PLACE_ZONE),
    Field("requires_flag", "Fires when flag set", FLAGREF, "only fires after this flag (name/idx) is set",
          catalog="flag"),
    Field("requires_flag_clear", "Fires when flag clear", FLAGREF, "only fires while this flag is unset",
          catalog="flag"),
]
CHEST_SPEC = [
    Field("pos", "Position (x, z)", COORD, "where the chest sits on the floor; drag it on the room beside "
          "this form, or place it in Blender", group="The chest"),
    Field("model", "Chest model", STR, "leave blank for the default wooden chest. Advanced: F0 / F1 (two chest "
          "looks), or a raw model id (e.g. 75 / 91 / 701 / 702)"),
    Field("item", "Reward item (id/name, count)", ITEMCOUNT, 'the treasure, e.g. "Potion, 1" — 1 to 99 (set item '
          'OR gil). When the bag is too full to take it all, the chest says so and shuts again, still unopened',
          catalog="item", group="What is inside", folds="count"),
    Field("gil", "Reward gil", OPTINT, "give gil instead of an item (set item OR gil)"),
    Field("flag", "Opened-flag", FLAGREF, "the save bit that marks it looted, so it stays open across saves — filled in when the chest is added. Put a named flag here instead to read it from another row; one bit per chest.", catalog="flag"),
    Field("requires_flag", "Appears when flag set", FLAGREF,
          "story gate: the chest only appears after this flag (name or index) is set", catalog="flag",
          group="When it appears"),
    Field("requires_flag_clear", "Appears when flag clear", FLAGREF,
          "the chest only appears while this flag (name or index) is unset", catalog="flag"),
    Field("face", "Facing", FACING, "which way the chest is turned — " + _FACING_HELP,
          group="Facing and message box"),
    Field("message", "Custom box text", STR, "advanced: replace the 'Received <item>!' box (you own the "
          "[WDTH]/codes); blank = the real FF9 box"),
    Field("box", "Box size (width, lines)", PAIR, "advanced: centers a custom message, e.g. 69, 3"),
    _tail_field("DEFT", note=". Left out, a chest's box is the centered system box"),
]
PROP_SPEC = [
    # [[prop]] -- static set-dressing (docs/FORMAT.md): NOT a character, so no dialogue/turn-to-player keys.
    Field("name", "Name", STR, "a label (shows in the tree; optional)", group="What it is"),
    Field("prop", "Prop", STR, "a built-in prop archetype — chest, tent, save_book, barrel, lever, … "
          "(model + its canonical resting pose)", catalog="prop"),
    Field("model", "Model", STR, "advanced: a prop model id or exact GEO name instead of an archetype",
          catalog="model"),
    Field("pose", "Pose", STR, "advanced: a static pose — an action name or a raw clip id; blank = the "
          "archetype's resting pose", catalog="anim"),
    Field("pos", "Position (x, z)", COORD, "where it sits on the floor (on the walkmesh); " + _PLACE_POS,
          group="Where it sits"),
    Field("face", "Facing", FACING, "which way it is turned — " + _FACING_HELP),
    Field("collision", "Solid (blocks walking)", BOOL, "off = a walk-through prop (floor markers, dense "
          "scenery)", default=True),
    Field("requires_flag", "Appears when flag set", FLAGREF,
          "story gate: show only after this flag (name or index) is set", catalog="flag",
          group="When it appears"),
    Field("requires_flag_clear", "Appears when flag clear", FLAGREF,
          "show only while this flag (name or index) is unset", catalog="flag"),
    Field("attach_to", "Attach to NPC", STR, "advanced: an NPC's name — the prop binds to that NPC's "
          "bone and follows it (a held item)", advanced=True),
    Field("bone", "Attachment bone", OPTINT, "advanced: with Attach to — the bone index (default 11, the "
          "right hand)", advanced=True),
]
SPS_SPEC = [
    Field("id", "Effect ID", INT, "a unique number for this effect (use >= 5000; must not clash with a "
          "carried donor effect)"),
    Field("template", "Template", STR, 'a named preset — fire / bonfire / smoke / sparkle / embers / glimmer '
          '(Browse to pick + preview). For a field that does NOT carry its own texture (BG-borrow / synth). On '
          'a fork that ships its own effects, use "Clone carried effect" instead.', catalog="sps_template"),
    Field("clone_sps", "Clone carried effect", OPTINT, "Browse this field's own effects and preview one — clones "
          "it, reusing the field's texture (the right base on a fork). Use this or Template, not both.",
          catalog="sps"),
    Field("pos", "Position (x, z)", COORD, "where it sits on the floor; its height comes from the walkmesh "
          "(place it in open space, not behind a wall, or the scene hides it)"),
    Field("slot", "SPS slot", OPTINT, "0-15; blank = auto-assigned (top-down from 15, to dodge a fork's effects)"),
    Field("abr", "Blend mode", OPTINT, "blank = additive (the right glow for fire/smoke). 0 = 50% add · "
          "1 = add · 2 = subtract · 3 = 25% add · 15 = opaque"),
    Field("framerate", "Frame rate", OPTINT, "16 = 1x (normal ~15 fps loop); smaller = slower; blank = default"),
]
ENCOUNTER_SPEC = [
    Field("scene", "Battle scene", CATINT, "which monsters spawn: an id (e.g. 67 = Evil Forest) or a BSC_ "
          "scene name; blank = no random battles", catalog="encounter,scene",
          placeholder="a scene id, or a BSC_ name"),
    Field("freq", "Frequency (0-255)", OPTINT, "default 255"),
    Field("battle_music", "Battle music id", OPTINT, "default 0 = battle theme"),
]
JOURNEY_MENU_SPEC = [
    Field("npc", "NPC", STR, "whom the player talks to for the menu (blank where a zone in the file opens it)"),
    Field("prompt", "Prompt", STR, "the question above the journeys (blank = the hub's usual words)"),
    Field("stay", "Last row", STR, "the row for a player who wants none of them (blank = the hub's usual words)"),
    Field("journeys", "Only these journeys", STRLIST, "their ids, in the order of the menu (blank = every journey of the "
          "journeys.toml)"),
    Field("original_game", "The original game too", BOOL, "a row that starts the original game from its beginning, after "
          "asking the player: nothing there leads back to the hub", default=False),
]
MUSIC_SPEC = [
    Field("song", "Field BGM song id", OPTINT, "an existing game song, e.g. 9 = Vivi's Theme; blank = no "
                                               "field music (or make your own track with File below)",
          catalog="song"),
    Field("file", "File (custom track)", STR, "an audio file (wav/mp3/ogg/flac…, relative to this field.toml) "
                                              "made into a new song when you build (needs ffmpeg). Ignored "
                                              "when a song id is set above; hear it after restarting the game",
          file="Audio (*.wav *.mp3 *.ogg *.flac *.m4a *.opus);;All files (*)"),
    Field("loop_start", "Loop start (samples)", OPTINT,
          "with File: the loop point, in samples; blank = loop the whole track"),
    Field("loop_end", "Loop end (samples)", OPTINT, "with File: loop end in samples; blank = track end"),
]
PARTY_SPEC = [
    Field("add", "Add members", STRLIST,
          "playable characters to ADD to the party at field load (names or 0-11), e.g. Steiner, Beatrix"),
    Field("remove", "Remove members", STRLIST,
          "playable characters to remove when the field loads, e.g. Eiko"),
]
PLAYABLE_SPEC = [
    # the FLAT keys of a [[playable]] block (a custom 13th+ party member). The nested tables --
    # stats / params / names / abilities / command1 / command2 / status / script -- are deliberately
    # NOT here: the editor's save keeps unknown keys verbatim (shell._commit pops only spec keys),
    # so an ability kit authored in TOML survives a form edit untouched.
    Field("id", "Character id", OPTINT, "the new CharacterId — 12 or higher (blank = 12); give each further character its own"),
    Field("name", "Name", STR, "the menu/battle name (no ';' or '#')"),
    Field("borrow", "Borrow from", STR,
          "the base character whose kit/rig this clones — a name Zidane…Beatrix or an id 0-11"),
    Field("recruit", "Recruit at field load", BOOL, "join the party when this field loads",
          default=False),
    Field("custom_battle_model", "Custom battle model", BOOL,
          "mint an independent, Blender-editable battle model at its own id (≥ 6000)", default=False),
    Field("custom_battle_anims", "Custom battle animset", BOOL,
          "give the minted model its OWN editable animset (needs the custom battle model)",
          default=False),
    Field("anim_edits", "Animset edits (.glb)", STR,
          "a Blender-edited donor .glb the build ships onto the animset — survives re-deploys "
          "(needs the custom animset; see `ff9mapkit playable-anims`)",
          file="glTF (*.glb *.gltf);;All files (*)"),
    Field("portrait", "Portrait PNG", STR, "a 132×190 PNG for the menu/battle avatar",
          file="Images (*.png);;All files (*)"),
    Field("battle_model_from", "Battle model donor", STR,
          "mint from this GEO battle model instead of the borrow character's", catalog="model"),
    Field("battle_model_id", "Minted model id", OPTINT,
          "the minted battle model's id (blank = auto, 6100 + slot; must be ≥ 6000)"),
]
STARTUP_SPEC = [
    Field("scenario", "Scenario beat", SCENARIOREF,
          "assert the story beat this field stands for: a number (0-32767) or an area name (e.g. dali)",
          catalog="beat", placeholder=BEAT_PLACEHOLDER),
    Field("flags", "Set story flags", FLAGDICTLIST,
          'story bits to assert at load: "name, 1; other, 0" (name or index; value 0 or 1)',
          catalog="flag", placeholder=FLAGLIST_PLACEHOLDER),
    Field("words", "Word writes (advanced)", BYTEDICTLIST,
          'save-backed 16-bit writes "byte, value; ...", e.g. the ATE mask 236, 65280 (rarely needed)'),
    Field("bytes", "Byte writes (advanced)", BYTEDICTLIST,
          'save-backed single-byte writes "byte, value; ...", e.g. 361, 4 (rarely needed)'),
]
CUTSCENE_SPEC = [
    Field("name", "Scene name", STR,
          "for your own use: shown in the scene list, never read by the game"),
    Field("actors", "Cast", STRLIST, "NPC names (and/or \"player\") the scene drives; blank = narration"),
    Field("once", "Play once", BOOL, "off = it plays on every visit", default=True),
    Field("requires_scenario", "Requires beat", SCENARIOREF,
          "only plays while the story is at this beat, not before or after; blank = at any beat",
          catalog="beat", placeholder=BEAT_PLACEHOLDER),
    Field("requires_flag", "Requires flag set", FLAGREF,
          "only plays while this story flag is set (a name or a number)", catalog="flag"),
    Field("requires_flag_clear", "Requires flag clear", FLAGREF,
          "only plays while this story flag is NOT set (a name or a number)",
          catalog="flag"),
    Field("set_scenario", "Then set beat", SCENARIOREF,
          "when the scene ends, move the story on to this beat",
          catalog="beat", placeholder=BEAT_PLACEHOLDER),
    Field("set_flags", "Then set flags", FLAGDICTLIST,
          "story flags to set when the scene ends: each a name or number, then 1 or 0",
          catalog="flag", placeholder=FLAGLIST_PLACEHOLDER),
    Field("then_warp", "Then warp to field", OPTINT,
          "when the scene ends, fade out and go to this field (its id), or back to the hub",
          catalog="field", choices=HOME_WORDS, choice_labels=EXIT_LABELS),
    Field("then_entrance", "Arrive at entrance", OPTINT,
          "which entrance of that field the party comes in by; blank = wherever the last door they used points"),
    Field("flag", "Once-flag override", OPTINT,
          "advanced: the save bit that remembers this scene has played — filled in when the scene is "
          "added (blank = the build numbers it by scene order; a campaign member's 2nd+ scene needs "
          "its own). A flag number: your own flags use 8712 and up.",
          advanced=True),
    Field("warmup", "Warmup frames", OPTINT, "default 30 (let the field settle)", advanced=True),
]
MARKER_SPEC = [
    Field("name", "Name", STR, "a label; reference it in a cutscene as walk = \"<name>\""),
    Field("pos", "Position (x, z)", COORD, f"where it sits on the floor; {_PLACE_POS}"),
]
FLAG_SPEC = [
    Field("name", "Name", STR, "the story-flag name you reference in events / gateways / choices "
          "(set_flag, show-while-unset, …)"),
    Field("index", "Flag number", INT, "where the flag is kept in the save, so it lasts across saves — your own "
          "flags use 8712 to 16047; filled in when the flag is added. Story State labels a set flag with this name"),
]
CHOICE_SPEC = [
    Field("npc", "NPC", STR, "talk-triggered: the NPC's name (set NPC or Zone, not both)"),
    Field("zone", "Zone (x z; x z; ...)", ZONE, "zone trigger: 4 corners (a lever); or place in Blender"),
    Field("trigger", "Trigger (zone)", STR, "blank = action (press to use, re-usable); 'walk' = auto-pop"),
    Field("once", "Fires once ever", BOOL, "walk-trigger only: on = once ever; off = once per visit", default=True),
    Field("flag", "Once-flag (walk)", FLAGREF, "advanced: walk triggers only — the save flag that remembers "
          "the menu has shown, filled in when the choice becomes a walk trigger (blank = the build "
          "numbers it by its place in the file). A flag number or a named flag.",
          catalog="flag", advanced=True),
    Field("prompt", "Prompt", STR, "the question shown above the options"),
    Field("speaker", "Speaker name", STR, "optional name before the prompt"),
    _tail_field(),
    Field("default", "Default row", OPTINT, "option index highlighted first (0 = top; default 0)"),
    Field("cancel", "Cancel row", OPTINT, "option index B/Cancel picks (-1 or blank = last row)"),
]
CHOICE_OPTION_SPEC = [
    Field("text", "Option text", STR, "the menu row the player selects (keep it short)"),
    Field("disabled", "Hidden", BOOL, "on = always removed from the menu (cursor can't reach it)",
          default=False),
    Field("requires_flag", "Show if flag set", FLAGREF, "hide this row until this flag (name or number) is set",
          catalog="flag"),
    Field("requires_flag_clear", "Show if flag clear", FLAGREF, "hide this row once this flag is set",
          catalog="flag"),
    Field("reply", "Reply", STR, "optional line shown after choosing this option"),
    Field("give_item", "Give item", ITEMCOUNT, 'item + count, e.g. "Potion, 1" (name or id)',
          catalog="item"),
    Field("gil", "Gil", OPTINT, "gil; a negative amount charges the player (e.g. -100)"),
    Field("set_flag", "Set flag (name/idx, val)", FLAGPAIR, "raise a story flag, e.g. boss_dead, 1"),
    Field("warp", "Go to field", OPTINT, "the field this row leads to (its id), or back to the hub; blank = the "
          "party stays here", catalog="field", choices=HOME_WORDS, choice_labels=EXIT_LABELS),
    Field("entrance", "Arrive at entrance", OPTINT, "which entrance of that field the party comes in by; blank = "
          "wherever the last door they used points"),
]
DIALOGUE_SPEC = [
    Field("wrap", "Auto-wrap width", OPTINT, "max chars per line (default 28); set 0 to turn wrapping off"),
]
PLAYER_SPEC = [
    Field("spawn", "Spawn (x, z)", COORD, "where the player appears — the default arrival (a debug-menu warp, or "
          "any door without a per-door row below); click it on the room beside this form (Place, Spawn), "
          "or place it in Blender"),
    Field("face", "Spawn facing", FACING, "which way the player looks on arriving — " + _FACING_HELP),
    Field("model", "Walk-as model", FLAGREF, "change who you walk as (a model id, an exact GEO name, or an "
          "archetype name). Movement clips only — free-roam fields", catalog="archetype,creature,model"),
    Field("arrival", "Per-door arrivals", ARRIVALLIST,
          "one row per entrance — 'entrance, x, z' or 'entrance, x, z, face' (rows split by ';'). The "
          "arriving door picks its row via the entrance= its gateway wrote; no row = the spawn above. "
          "Imports fill these from the donor's real table automatically; the room beside this form (Place, "
          "Arrival) sets one with a click"),
    Field("footstep", "Footstep sound", OPTINT,
          "the sound id each footfall plays on ordinary floor (default 912, Zidane's; the Sounds tab lists "
          "every sound with its id)"),
    Field("footstep_alt", "Alternate footstep sound", OPTINT,
          "the sound id for floor marked with the alternate footstep (a Surfaces row with "
          "Footstep = alt, or a fork's own surfaces). It defaults to 912 like the floor, so set it or "
          "those spots sound the same — the game pairs 912 with 907, 914 or 923"),
]

# one-line purpose for each section, shown at the top of its form (the "what is this" cue).
SECTION_HELP = {
    "field": "The field's identity: a unique id (>= 4000), a short name, and the area (10-99).",
    "camera": "Camera / walkmesh / layers / positions are SPATIAL — author them in Blender. The one LOGIC "
              "key — entry_settle, the frames held black on entry (a count, or \"auto\" = computed) — is "
              "editable here.",
    "dialogue": "Text options. Auto-wrap breaks long dialogue lines to fit the screen (FF9 won't).",
    "encounter": "Random battles on this field (battle scene + frequency + battle music).",
    "music": "The field's background music — an existing game song (a song id), or your own audio file "
             "minted into the mod at build.",
    "party": "Who's in the party (menu + battle) on this field — add/remove playable characters at load. "
             "Separate from who you WALK as (an Import option).",
    "player": "Where (and which way) the player appears on entry. The spawn is the default landing; the "
              "per-door rows dispatch on the entrance the arriving gateway wrote, so each door can land + "
              "face the player differently (like real FF9 fields).",
    "journey_menu": "Where the player picks a story: the journeys of the journeys.toml near this room, each to begin, to "
                    "go on with or to start over.",
    "startup": "The story moment this field starts at (a forked field otherwise starts at the beginning of the "
               "story): sets the story beat and any story flags every time the field loads.",
    "cutscene": "A scripted scene. Steps run in order with control locked; a CAST (actors = [names]) lets "
                "steps walk/animate those NPCs (a step's Actor picks who; blank = the sole cast member). "
                "Gate it to a story beat (requires scenario) and advance the beat at scene end (set "
                "scenario) — the story-event director. Repeat [[cutscene]] blocks (one per beat) in the "
                "TOML for a multi-beat dispatch.",
    "npc": "People who stand in the room: a model (preset), a line of dialogue, optional story gate.",
    "gateway": "An exit zone → another field (the door the player walks into).",
    "surface": "Footstep surfaces and door strips: mark walkmesh triangles — a floor, a zone drawn on it, or "
               "both — to play the alternate footstep sound, or to close them to the player or to NPCs. Rows "
               "apply in order, after a fork's carried surfaces, and keep what they do not set: a later row "
               "wins only where two set the same thing.",
    "event": "A walk-in trigger: show a message, give an item/gil, or set a story flag.",
    "chest": "An openable, savable treasure chest: a model you PRESS to open → it gives an item/gil, shows the "
             "centered 'Received' box, and stays open across saves.",
    "marker": "Named points on the floor. A cutscene walk/path can reach them by name (no coords).",
    "choice": "Talk to an NPC → a menu → branch. Each option can reply, give item/gil, set a flag, lead to another "
              "field.",
}

# cutscene steps: each is a dict with exactly one action key.
STEP_KIND = {
    "say": STR, "wait": INT, "set_flag": FLAGPAIR,                # any cutscene
    "open": STR, "close": INT, "wait_window": INT,               # any cutscene (multi-window)
    "raise": BOOL, "set_signal": INT, "wait_signal": INT,       # any cutscene (windows + text signals)
    "walk": POINT, "path": PATH, "teleport": POINT,              # actor only (movement)
    "animation": ANIM, "turn": INT, "face_player": BOOL,        # actor only (anim/facing)
    "hide": BOOL, "show": BOOL,                                 # actor only (seen or not)
    "draw": BOOL, "sheathe": BOOL,                              # actor only (what it holds)
    "stand": ANIM,                                              # actor only (a held pose)
    "battle": INT,                                              # any cutscene (a fight mid-scene)
    "shake": INT, "sound": INT, "flash": INT,                   # any cutscene (screen and sound)
    "camera": POINT,                                            # any cutscene (the view)
    "mechanism": STR,                                           # any cutscene (a door, a lever, a lamp)
}
# What a step does, as the type box says it: an action in words. What to type for it (a frame
# count, a 0-255 angle, "name, value") is the value box's label and STEP_HELP's hint, not the name.
STEP_LABEL = {
    "say": "Say a line", "wait": "Wait", "set_flag": "Set a story flag",
    "open": "Say a line in a window that stays up", "close": "Close a window",
    "wait_window": "Wait for a window to close",
    "raise": "Lift the windows above a fade", "set_signal": "Set the text signal",
    "wait_signal": "Wait for the text signal",
    "walk": "Walk to a place", "path": "Walk a route", "teleport": "Appear at a place",
    "animation": "Play an animation", "turn": "Turn to face a direction",
    "face_player": "Turn to face the player",
    "hide": "Vanish from view", "show": "Come back into view",
    "stand": "Hold a pose", "battle": "Start a battle",
    "draw": "Draw what is held", "sheathe": "Put away what is held",
    "shake": "Shake the screen", "sound": "Play a sound effect", "flash": "Flash the screen",
    "camera": "Move the camera", "mechanism": "Work a door or a lever",
}
# The step types in the groups an author looks for them in (the Cutscene tab's type box). STEP_KIND
# keeps its own order: other lists index it. Every kind is in exactly one group (fenced).
STEP_GROUPS = (
    ("Talk", ("say", "open")),
    ("Move", ("walk", "path", "teleport", "turn", "face_player", "animation", "stand", "hide", "show", "draw", "sheathe")),
    ("Timing and story", ("wait", "set_flag", "battle", "mechanism")),
    ("Camera, screen and sound", ("camera", "shake", "flash", "sound")),
    ("Windows (advanced)", ("close", "wait_window", "raise", "set_signal", "wait_signal")),
)
# live hint shown for the selected step type (what to type in the Value box).
# In an author's words, one or two short sentences: what goes in the box and what the step then does.
# (They were the file format's: "dialogue text shown in a window (blocks until dismissed)", "the
# window id to dispose", "(no value) lift the open windows above a fade-filter panel".)
STEP_HELP = {
    "say": "What is said. The scene waits until the player closes the window.",
    "wait": "How many frames to wait (30 ≈ 1 second).",
    "set_flag": "The flag and its new value, as \"name, value\" (a flag you named) or \"number, value\". "
                "For example boss_dead, 1 or 8712, 1. Your own numbers start at 8712.",
    "open": "What is said, in a window that stays up while the scene goes on. Close it later with "
            "'Close a window'. Give it a Window number to keep two up at once.",
    "close": "The number of the window to close (the Window number it was opened with).",
    "wait_window": "The scene waits until the window with this number is gone: closed by the player, "
                   "timed out, or closed by a step.",
    "raise": "Nothing to fill in. Puts the open windows in front of a fade.",
    "set_signal": "Sets the text signal to this number. Another step can wait for it.",
    "wait_signal": "The scene waits until the text signal reaches this number (it gives up after a while).",
    "walk": "A named place, @player, or \"x, z\". Walks around walls and people.",
    "path": "A route through several places in order: \"a; b; c\" (names, or points as x z).",
    "teleport": "Appears there at once: a named place, @player, or \"x, z\".",
    "animation": "The name of an animation (for example glad, angry, nod), or its number.",
    "turn": "From 0 to 255: 0=south, 64=west, 128=north, 192=east.",
    "face_player": "Nothing to fill in. Turns to look at the player.",
    "hide": "Nothing to fill in. Vanishes: not drawn, walked through, can't be talked to, until "
            "'Come back into view' or the room loads again. For a companion who falls in behind the leader.",
    "show": "Nothing to fill in. Comes back into view: drawn, solid and can be talked to again.",
    "stand": "The animation to hold from now on (hiza_2 stays kneeling), or idle to stand normally again. "
             "In the file, via = the animation that leads into it.",
    "draw": "Nothing to fill in. Shows what this person holds (holds = \"sword\" on the NPC; sheathed = true "
            "there has it start out of sight).",
    "sheathe": "Nothing to fill in. Puts what this person holds out of sight again.",
    "battle": "The number of a battle scene. The fight starts here, and when it is won the scene goes on with "
              "its next step, everyone where they stood. A lost fight ends the game as usual.",
    "shake": "How many frames the screen shakes (30 ≈ 1 second). The scene waits until it stops. "
             "Add strength = 1-16 in the file for a harder shake (2 is the game's own).",
    "sound": "The number of a sound effect (Assets ▸ Sounds lists them). It plays and the scene goes on "
             "at once, so put it just before the line or the move it goes with.",
    "flash": "How many frames the screen takes to light up white (8 is quick, 24 the game's usual). "
             "It then fades back just as long.",
    "camera": "A named place, an NPC, or \"x, z\" to look at; player glides back to the player. It takes "
              "a second; it stays there until moved again.",
    "mechanism": "The name of a door, a lever or a lamp that this room can work. It moves here, as if it had been "
                 "pulled, and the scene waits until it has stopped. It stays that way on later visits.",
}
GLOBAL_STEPS = ("say", "wait", "set_flag", "open", "close", "wait_window",
                "raise", "set_signal", "wait_signal", "shake", "sound", "flash", "camera", "battle", "mechanism")
ACTOR_STEPS = ("walk", "path", "teleport", "animation", "turn", "face_player", "hide", "show", "stand", "draw", "sheathe")
# The kinds that carry an authored LINE, so they consume a text id and deserve the dialogue box +
# the on-screen wrap preview. Mirrors ``content.cutscene.TEXT_STEP_KINDS`` (which the build's txid
# counter reads) and is fenced against it -- a text kind the GUI treats as a plain value would put
# the author's line in a single-line box with no preview, and silently shift every later txid.
TEXT_STEPS = ("say", "open")
# Which kinds may run IN PARALLEL with the preceding beat (`with_prev`). Mirrors
# ``build.PARALLEL_STEP_KINDS`` -- the compiler's own rule -- and is fenced against it in
# test_workspace_cutscene, so the checkbox can never offer a beat the validator will reject.
PARALLEL_STEPS = ("walk", "path", "animation", "turn", "camera")


def single_block(container, section, *, create=False) -> dict:
    """The ONE dict a *single*-section form edits, for a section the toml may store either way.

    ``[cutscene]`` (one table) and ``[[cutscene]]`` (the story-event DISPATCH -- several scenes on one
    field, each gated to its own beat) both reach a form as one editable block: **index 0**. Every path
    that reads or folds a single form has to agree on that, or they disagree about the TYPE of the thing
    they are handling.

    They did disagree, in both editors:

    * **Qt** -- ``Workspace._commit`` normalized the list; ``_commit_active`` and
      ``_form_matches_baseline`` did not, so they ran ``list.pop(key, None)`` -> ``TypeError``. Because
      ``_commit_active_ck`` sits on the nav / undo / redo / refresh / Check / save boundary, mounting
      Cutscene on any ``[[cutscene]]`` field TRAPPED the editor -- silently, since there is no excepthook
      and the entry point is a ``.pyw``.
    * **Tk** -- ``app._show_cutscene`` did ``cs.get("steps", [])`` straight off the list ->
      ``AttributeError``, after ``entity_to_values`` had already drawn an all-blank form (it reads misses
      as defaults, so a list silently yields blanks rather than raising).

    Both shipped stolen-ember examples tripped both editors. One owner now, per THE CALL-SITE LAW.

    ``create=True`` materializes (the commit paths); the default reads without dirtying the doc (the
    baseline / compare / render paths, which must never materialize an empty section).
    """
    cur = container.setdefault(section, {}) if create else (container.get(section) or {})
    if not isinstance(cur, list):
        return cur
    if not cur or not isinstance(cur[0], dict):      # a plural section -> the form edits BLOCK 0
        if not create:
            return {}
        cur.insert(0, {})
    return cur[0]


def all_blocks(raw) -> list:
    """Every block of a maybe-plural section, in author order -- a singleton table comes out as the
    one-block case. The editor-side twin of :func:`ff9mapkit.content.cutscene.blocks` (the build's owner);
    kept here so the GUI does not drag in the ``content`` -> ``eb`` import chain, and FENCED against it in
    ``test_workspace_cutscene`` so the two can never disagree about what a dispatch is."""
    if raw is None:
        return []
    if isinstance(raw, dict):
        return [raw]
    return [b for b in raw if isinstance(b, dict)]


def block_count(container, section) -> int:
    """How many blocks a single-section key actually holds (1 for a singleton, N for an array-of-tables,
    0 when absent) -- what a surface needs to TELL the author it is editing one of several."""
    cur = container.get(section)
    if cur is None:
        return 0
    return len(cur) if isinstance(cur, list) else 1


# --- field rules shared by BOTH editors (Tk app.py + Qt forms_qt.py) ----------------------
# THE CALL-SITE LAW: these two were inline expressions duplicated in each editor, and they drifted --
# forms_qt's placeholder promised "a {catalog} name or id" on fields whose parser rejected every name.
# One owner each, so a new kind cannot flip a picker's behaviour by accident.
def wants_id(field) -> bool:
    """Does this field's ``Browse…`` picker hand back the entry's numeric ID instead of its name?

    True for the plain numeric kinds AND for :data:`CATINT`. A CATINT field *accepts* a typed name, but the
    picker still fills an id, because a picker LABEL is not always a typeable identifier: the warm
    ``encounter`` kind labels a scene "Goblin, Fang -- Evil Forest (field 250, random)", which no resolver
    takes. Handing back the id keeps every shipped numeric example byte-identical.

    :data:`ANIMSET` answers **False**: its picker writes a whole ``stand=…, walk=…`` LINE, not one id, and
    the ``anim`` (gesture) picker writes the action NAME the build resolves through the actor's own rig.
    Both are still id-BEARING underneath -- ``wants_id`` is about what the widget receives, not what the
    engine eats."""
    return field.kind in (INT, OPTINT, CATINT)


def tk_browsable(field) -> bool:
    """Does the TK editor's Info-Hub picker know this field's catalog? (See :data:`GUI_ONLY_CATALOGS`.)

    The tk form used to render Browse for ANY ``catalog=`` field, so a Workspace-only kind would grow a
    button whose picker indexes nothing and answers nothing."""
    kinds = [k.strip() for k in (field.catalog or "").split(",") if k.strip()]
    return any(k not in GUI_ONLY_CATALOGS for k in kinds)


def beat_words(value) -> str:
    """The story beat a beat box holds, said under the box: "Beat 2500 is Ice Cavern.", "Beat 2550 is in
    Ice Cavern (from 2500).", "Ice Cavern is beat 2500." for an area name typed in place of a number, "Beat
    100 is before Prima Vista." below the first beat, ``""`` for nothing or for words that name no beat.
    The table is ``flags.SCENARIO_MILESTONES``, the one the picker lists."""
    from .. import flags as _flags
    s = str(value if value is not None else "").strip()
    if not s:
        return ""
    try:
        v = _flags.resolve_scenario(s)
    except (ValueError, TypeError):
        return ""
    m = _flags.nearest_milestone(v)
    if m is None:
        return f"Beat {v} is before {_flags.SCENARIO_MILESTONES[min(_flags.SCENARIO_MILESTONES)]}."
    at, name = m
    if not s.lstrip("-").isdigit():
        return f"{name} is beat {v}."
    return f"Beat {v} is {name}." if at == v else f"Beat {v} is in {name} (from {at})."


def placeholder_for(field) -> str:
    """The line-edit placeholder for a catalog-backed field -- it must not promise more than the PARSER
    accepts. ``[encounter] scene`` shipped "a encounter name or id" over a parser that refused every name
    (`expected a whole number, got 'BSC_CA_E013'`); the catalogs that are still id-only (song, sps) say so.
    ``Field.placeholder`` overrides when the first catalog kind isn't the typeable one."""
    if field.placeholder:
        return field.placeholder
    if not field.catalog:
        return ""
    kind = field.catalog.split(",")[0].strip()
    art = "an" if kind[:1].lower() in "aeiou" else "a"
    if field.kind in (INT, OPTINT):                  # numeric-only: the build int()s it, a name would die
        return f"{art} {kind} id"
    return f"{art} {kind} name or id"


# --- parsers (raise ValueError with a clear message on bad input) -------------------------
def _ints(s, n, part=None):
    """``n`` whole numbers out of ``s`` (comma- or space-separated).

    The message never names the FIELD: :func:`build_entity` puts the field's label in front, and the live
    notice sits under that label -- a lead of its own ("position: ...") said the field twice (GUI audit).
    ``part`` names one piece of a multi-part value instead ("point" of a zone, "row" of a list), and quotes
    it, so the author can tell WHICH piece is wrong."""
    parts = [p for p in re.split(r"[ ,]+", str(s).strip()) if p != ""]
    lead = f"{part} {str(s).strip()!r}: " if part else ""
    if len(parts) != n:
        raise ValueError(f"{lead}expected {n} whole numbers, got {len(parts)}")
    try:
        return [int(p) for p in parts]
    except ValueError:
        raise ValueError(f"{lead}must be whole numbers" if lead else f"must be whole numbers, got {s!r}") from None


def _str(s):
    return "" if s is None else str(s)


def parse_optint(s):
    s = _str(s).strip()
    if s == "":
        return None
    try:
        return int(s)
    except ValueError:
        raise ValueError(f"expected a whole number, got {s!r}")


def parse_optfloat(s):
    s = _str(s).strip()
    if s == "":
        return None
    try:
        return float(s)
    except ValueError:
        raise ValueError(f"expected a number, got {s!r}")


def parse_coord(s):
    return None if _str(s).strip() == "" else _ints(s, 2)


def parse_pair(s):
    return None if _str(s).strip() == "" else _ints(s, 2)


def parse_zone(s):
    s = _str(s).strip()
    if s == "":
        return None
    chunks = [c for c in re.split(r"[;\n]+", s) if c.strip()]
    out = [_ints(c, 2, "point") for c in chunks]
    if len(out) not in (4, 5):
        raise ValueError(f"needs 4 or 5 points (got {len(out)})")
    return out


def _num(tok, what):
    """One coordinate token: a whole number -> int, a decimal -> float (``[[surface]] zone`` takes either)."""
    try:
        return int(tok)
    except ValueError:
        try:
            return float(tok)
        except ValueError:
            raise ValueError(f"{what} must be numbers, got {tok!r}") from None


def parse_polyzone(s):
    """``[[surface]] zone``: ``"x z; x z; x z; ..."`` -> ``[[x, z], ...]`` (3 or more points; whole numbers stay
    ints, decimals floats -- the build takes either). Empty -> None."""
    s = _str(s).strip()
    if s == "":
        return None
    out = []
    for c in (c for c in re.split(r"[;\n]+", s) if c.strip()):
        parts = [p for p in re.split(r"[ ,]+", c.strip()) if p != ""]
        if len(parts) != 2:
            raise ValueError(f"point {c.strip()!r}: expected 2 numbers (x z), got {len(parts)}")
        out.append([_num(p, f"point {c.strip()!r}: x and z") for p in parts])
    if len(out) < 3:
        raise ValueError(f"needs 3 or more points (got {len(out)})")
    return out


def parse_facing(s):
    """A FACING field: blank -> None, else a whole number 0..255 -- the range the build enforces
    (``[[npc]] face ... must be a raw facing byte 0..255``), said while it is typed, not at Check."""
    s = _str(s).strip()
    if s == "":
        return None
    try:
        v = int(s)
    except ValueError:
        raise ValueError(f"a facing is a whole number 0-255 (0 = south, 64 = west, 128 = north, "
                         f"192 = east), got {s!r}") from None
    if not 0 <= v <= 255:
        raise ValueError(f"a facing is 0-255 (0 = south, 64 = west, 128 = north, 192 = east), got {v}")
    return v


def parse_enum(s, choices):
    """An ENUM field: blank -> None, else one of ``choices`` (exactly as the build spells it)."""
    s = _str(s).strip()
    if s == "":
        return None
    if choices and s not in choices:
        raise ValueError(f"use one of {', '.join(choices)} (or leave it blank), got {s!r}")
    return s


def format_pair(v):
    return ", ".join(str(int(x)) for x in v)


def format_zone(v):
    return "; ".join(f"{int(x)} {int(z)}" for (x, z) in v)


def format_polyzone(v):
    """A ``[[surface]] zone`` as form text -- a decimal stays a decimal (the form must never round an
    authored value it then writes back). A malformed value is shown verbatim for the parser to refuse."""
    def n(c):
        return str(int(c)) if isinstance(c, (int, float)) and float(c).is_integer() else str(c)
    try:
        return "; ".join(f"{n(x)} {n(z)}" for (x, z) in v)
    except (TypeError, ValueError):
        return _str(v)


def parse_itemcount(s):
    """give_item: ``"item, count"`` -> ``[item, count]``. ``item`` is an int when numeric, else a name
    string ("Potion", "236", "Phoenix Down, 3" all work -- split on the FIRST comma so item names may
    contain spaces). ``count`` defaults to 1. Empty -> None."""
    s = _str(s).strip()
    if s == "":
        return None
    item, _, cnt = s.partition(",")
    item = item.strip()
    if item == "":
        raise ValueError("needs an item name or id")
    item_v = int(item) if item.lstrip("-").isdigit() else item
    cnt = cnt.strip()
    try:
        count = int(cnt) if cnt else 1
    except ValueError:
        raise ValueError(f"the count must be a whole number, got {cnt!r}")
    return [item_v, count]


def _count_text(n) -> str:
    """A count as form text: the number the BUILD reads (``build._chest_item_count`` / ``_event_item_count``
    take ``int()`` of it). A float (TOML ``5.0``, ``5.5``) and a boolean (``true``) read ``5`` / ``1``, as
    in the game -- showing ``5.5`` verbatim made the box refuse a chest the build takes, so editing any
    OTHER field of it could not be folded. An infinity raises (the build cannot read it either); any
    other value is shown as written, for :func:`parse_itemcount` to refuse out loud."""
    if isinstance(n, (bool, float)):
        return str(int(n))                       # OverflowError / ValueError on inf / nan: not showable
    return str(n)


def format_itemcount(v, count=None, *, bare=True):
    """An ITEMCOUNT value as form text ``"item, count"``, for EVERY shape the build accepts: ``[item, n]``,
    ``[item]`` and a bare ``item`` name or id. ``count`` is the row's SIBLING count key (a ``[[chest]]``
    ``item = "Potion"`` + ``count = 5`` -- :attr:`Field.folds`), folded in when the value carries no count of
    its own, exactly as ``build._chest_item_count`` reads it. It used to index the value blindly, so a
    scalar ``"Potion"`` showed as item ``P`` and its ``int("o")`` raised -- the Chest form mounted empty.

    ``bare`` = the build takes a bare name or id here at all. Only the chest's ``item`` does (the field that
    folds a sibling count); an ``[[event]]``'s or a choice option's ``give_item`` must be a list, and Check
    and the build refuse anything else (``content.event.item_pair``), so a bare value there raises: shown as
    ``"Potion, 1"`` the form disagreed with Check, and folding any other edit rewrote the row.

    An item that is neither a name nor an id (a table, a boolean) raises a ValueError that says so: the
    parser takes ANY text as a name, so showing such a value verbatim would save garbage back."""
    if v is None or v == "" or (isinstance(v, (list, tuple)) and not v):
        return ""
    if isinstance(v, (list, tuple)):
        item, n = v[0], (v[1] if len(v) > 1 else count)
    elif not bare:
        # the build's own rule (content.event.item_pair): Check and the build refuse a bare value here -- they
        # used to INDEX it, so "236" passed Check and built as item 2, three of them
        raise ValueError('write it as a list, e.g. ["Potion", 1]: Check and the build refuse a bare value here')
    else:
        item, n = v, count
    if isinstance(item, bool) or not isinstance(item, (str, int)):
        raise ValueError('the item must be a name or an id, e.g. "Potion" or 236')
    return f"{item}, {_count_text(1 if n is None else n)}"


def owned_keys(spec) -> list:
    """Every entity key a form built from ``spec`` writes: each field's own key, plus the sibling a field
    FOLDS into its box (:attr:`Field.folds`). A save clears these before it writes the form's entity --
    clearing only the field keys left a folded ``count = 5`` behind beside ``item = ["Potion", 3]``."""
    keys = []
    for f in spec:
        keys.append(f.key)
        if getattr(f, "folds", None):
            keys.append(f.folds)
    return keys


def number_or(words=()) -> str:
    """What a whole-number box takes, in words: ``words`` are its :attr:`Field.choices`."""
    *most, last = ("a whole number", *(words or ()))
    return f"{', '.join(most)} or {last}" if most else last


def pick_query(kind, text, words=()) -> str:
    """What a field's Browse picker SEARCHES for, given the field's current text. An ITEMCOUNT box holds
    ``"Potion, 5"``; the item catalog knows ``Potion`` and never the whole box (0 hits). ``words``: the ones the box
    takes in place of an id (``Field.choices``), which no catalog knows. Every other kind searches its whole text.
    Spent by both pickers (the Workspace's ``forms_qt.build_form`` and the tk editor's ``_pick_catalog``)."""
    text = _str(text).strip()
    if text.lower() in (words or ()):
        return ""
    if kind == ITEMCOUNT:
        return text.partition(",")[0].strip()
    if kind in (FLAGDICTLIST, SCENARIOREF):          # a LIST the pick adds to / a number or an area name:
        return ""                                    # neither is a search, so the picker opens on everything
    return text


def merge_pick(kind, text, picked) -> str:
    """A field's new text once its picker answered ``picked``. An ITEMCOUNT keeps the count its box already
    holds (``"Potion, 5"`` + Ether -> ``"Ether, 5"``); replacing the whole box reset it to 1. Every other
    kind takes the pick whole."""
    picked = _str(picked)
    if kind == ITEMCOUNT:
        _item, sep, cnt = _str(text).partition(",")
        cnt = cnt.strip()
        return f"{picked}, {cnt}" if sep and cnt else picked
    if kind == FLAGDICTLIST:                         # the pick JOINS the list, set to 1; a flag already
        rows = [r.strip() for r in _str(text).split(";") if r.strip()]     # in it is left as it stands
        if not any(r.partition(",")[0].strip() == picked for r in rows):
            rows.append(f"{picked}, 1")
        return "; ".join(rows)
    return picked


# --- file fields (Field.file) ------------------------------------------------------------
# The build reads every file field RELATIVE TO THE FIELD.TOML'S OWN FOLDER (FieldProject.base_dir): the
# [music] file (content.music.mint_field_theme), the [[playable]] portrait (content.portrait.load_portrait,
# content.renamescreen.background) and the [[playable]] anim_edits (build.py's animset-edits step). Each is a
# plain join onto that folder -- none goes through FieldProject.path's containment -- so an absolute path and
# a ``..`` path both work there too. The Browse button used to write an absolute one: it carried the Windows
# user name into a shared file and broke the field the moment its folder moved.
def file_ref(picked, base_dir, project_root=None) -> str:
    """What a file field stores for the file picked in its Browse dialog: the path RELATIVE to the
    field.toml's folder ``base_dir`` (forward slashes) when the file is inside the project -- the build
    resolves it there, so the project can move or be shared -- else the absolute path, since a file outside
    the project has nothing to be relative to. ``base_dir`` None (no file yet) keeps the path as picked.

    The project is ``base_dir`` itself, or ``project_root`` when given: an open campaign's folder, whose
    members each sit in a subfolder of it. A file anywhere under that root (a song every member shares) is
    written relative to the member's toml, ``..`` and all (``../music/theme.ogg``) -- the build reads it the
    same way and it moves with the campaign. Never a ``..`` that climbs out of the root: that breaks on a
    move exactly as an absolute path does, so a file there keeps its absolute path."""
    picked = _str(picked)
    if not picked or base_dir is None:
        return picked
    try:
        p, base = Path(picked).resolve(), Path(base_dir).resolve()
        root = Path(project_root).resolve() if project_root is not None else None
    except OSError:
        return picked
    if p.is_relative_to(base):
        return p.relative_to(base).as_posix()
    if root is not None and p.is_relative_to(root) and base.is_relative_to(root):
        return Path(os.path.relpath(p, base)).as_posix()
    return picked


def file_dialog_start(current, base_dir) -> str:
    """Where a file field's Browse dialog opens: on the file the field already names (read relative to
    the field.toml's folder, the way the build reads it -- ``..`` included), else in the folder it names,
    else in the field.toml's folder -- never the process's working folder. ``""`` when there is nothing
    to go on."""
    cur = _str(current).strip()
    if cur:
        p = Path(cur)
        if not p.is_absolute() and base_dir is not None:
            p = Path(os.path.normpath(Path(base_dir).absolute() / p))
        if p.is_absolute():                      # a relative path with no folder to read it from: skip it
            if p.is_file():
                return str(p)
            if p.parent.is_dir():
                return str(p.parent)
    return str(base_dir) if base_dir is not None else ""


def parse_flagref(s):
    """A story-flag gate: a numeric index -> int, a [[flag]] NAME -> the name string, empty -> None.
    Names resolve to indices at build time (flags.resolve_project_flags)."""
    s = _str(s).strip()
    if s == "":
        return None
    return int(s) if s.lstrip("-").isdigit() else s


def parse_flagpair(s):
    """set_flag: ``"flag, value"`` -> ``[flag, value]``. ``flag`` is an int index OR a [[flag]] NAME; the
    value defaults to 1. Empty -> None. Mirrors give_item so a name + value author the same way."""
    s = _str(s).strip()
    if s == "":
        return None
    flag, _, val = s.partition(",")
    flag = flag.strip()
    if flag == "":
        raise ValueError("needs a flag name or index")
    flag_v = int(flag) if flag.lstrip("-").isdigit() else flag
    val = val.strip()
    try:
        value = int(val) if val else 1
    except ValueError:
        raise ValueError(f"the value must be a whole number, got {val!r}")
    return [flag_v, value]


def format_flagpair(v):
    return "" if not v else f"{v[0]}, {int(v[1]) if len(v) > 1 else 1}"


def parse_strlist(s):
    """A comma/space-separated list of names or ids -> a list (a numeric token -> int, else the name
    string); empty -> None. Round-trips with :func:`format_strlist`. Used by ``[party]`` add/remove --
    each token is a character name or a 0..11 CharacterOldIndex (resolved at build, like FLAGREF)."""
    s = _str(s).strip()
    if s == "":
        return None
    toks = [t for t in re.split(r"[,\s]+", s) if t]
    if not toks:
        return None
    return [int(t) if t.lstrip("-").isdigit() else t for t in toks]


def format_strlist(v):
    # a STRLIST is normally a list, but a hand-authored TOML may give a scalar (a bare name, or a raw-int
    # escape hatch like `flags = 9`) -- show it as-is instead of iterating it (which would split a string into
    # chars / TypeError on an int).
    if not isinstance(v, (list, tuple)):
        return str(v)
    return ", ".join(str(x) for x in v)


def parse_flagdictlist(s):
    """[startup] flags: semicolon/newline rows, each ``"flag, value"`` -> a list of ``{flag, value}`` dicts
    (flag = int index or a [[flag]] NAME; value defaults to 1). Empty -> None. Round-trips with
    :func:`format_flagdictlist`; reuses :func:`parse_flagpair` per row so a bare name means value 1."""
    s = _str(s).strip()
    if s == "":
        return None
    out = []
    for row in re.split(r"[;\n]+", s):
        if not row.strip():
            continue
        try:                                        # "flag, value" -> [flag, value] (name or idx; default 1)
            pair = parse_flagpair(row)
        except ValueError as e:                     # say WHICH row (build_entity names the field)
            raise ValueError(f"row {row.strip()!r}: {e}") from None
        out.append({"flag": pair[0], "value": pair[1]})
    return out or None


def format_flagdictlist(v):
    return "; ".join(f"{d['flag']}, {int(d.get('value', 1))}" for d in v)


def parse_arrivallist(s):
    """[[player.arrival]] rows: semicolon/newline rows, each ``"entrance, x, z"`` or
    ``"entrance, x, z, face"`` -> a list of ``{entrance, pos: [x, z][, face]}`` dicts (face 0-255 compass).
    Empty -> None. Round-trips with :func:`format_arrivallist` (the [startup]-flags dict-list idiom)."""
    s = _str(s).strip()
    if s == "":
        return None
    out = []
    for row in re.split(r"[;\n]+", s):
        if not row.strip():
            continue
        parts = [p.strip() for p in row.split(",")]
        if len(parts) not in (3, 4) or not all(_is_int(p) for p in parts):
            raise ValueError(f"row {row.strip()!r}: expected 'entrance, x, z' or "
                             f"'entrance, x, z, face' (whole numbers)")
        d = {"entrance": int(parts[0]), "pos": [int(parts[1]), int(parts[2])]}
        if len(parts) == 4:
            d["face"] = int(parts[3])
        out.append(d)
    return out or None


def format_arrivallist(v):
    if not isinstance(v, (list, tuple)):
        return str(v)
    rows = []
    for d in v:
        pos = d.get("pos") if isinstance(d, dict) else None
        if not (isinstance(pos, (list, tuple)) and len(pos) >= 2):
            continue                                   # a malformed row is the build's error to explain
        rows.append(f"{d.get('entrance', 0)}, {int(pos[0])}, {int(pos[1])}"
                    + (f", {int(d['face'])}" if d.get("face") is not None else ""))
    return "; ".join(rows)


def parse_laterlist(s):
    """[[gateway]] later rows: semicolon/newline rows, each ``"flag, field id"`` or ``"flag, field id, entrance"``
    (the flag a name or a number) -> a list of ``{requires_flag, to[, entrance]}`` dicts in the same (story)
    order. A row that leads home says one of :data:`HOME_WORDS` for the field id; it needs no flag, and is then the
    word alone, or ``", hub, 2"`` with an entrance. Empty -> None. Round-trips with :func:`format_laterlist`."""
    out = []
    for row in re.split(r"[;\n]+", _str(s)):
        if not row.strip():
            continue
        parts = [p.strip() for p in row.split(",")]
        if len(parts) == 1:                             # the word alone
            parts.insert(0, "")
        flag, to, *entrance = parts if len(parts) in (2, 3) else ("", "")
        home = to.lower() in HOME_WORDS
        if not (home or (flag and _is_int(to))) or not all(_is_int(p) for p in entrance):
            raise ValueError(f"row {row.strip()!r}: expected 'flag, field id' or 'flag, field id, entrance'")
        d = {"requires_flag": parse_flagref(flag)} if flag else {}
        d["to"] = to if home else int(to)
        if entrance:
            d["entrance"] = int(entrance[0])
        out.append(d)
    return out or None


def format_laterlist(v):
    rows = []
    for d in v:
        home = _str(d["to"]).strip().lower() in HOME_WORDS
        parts = [_str(d.get("requires_flag")) if home else str(d["requires_flag"]), d["to"] if home else str(int(d["to"]))]
        if d.get("entrance") is not None:
            parts.append(str(int(d["entrance"])))
        rows.append(", ".join(parts if parts[0] or len(parts) == 3 else parts[1:]))
    return "; ".join(rows)


def parse_bytedictlist(s):
    """[startup] words/bytes: semicolon/newline rows, each ``"byte, value"`` -> a list of ``{byte, value}``
    dicts (both whole numbers). Empty -> None. Round-trips with :func:`format_bytedictlist`."""
    s = _str(s).strip()
    if s == "":
        return None
    out = []
    for row in re.split(r"[;\n]+", s):
        if not row.strip():
            continue
        nums = _ints(row, 2, "row")                 # "byte, value" -> [byte, value]
        out.append({"byte": nums[0], "value": nums[1]})
    return out or None


def format_bytedictlist(v):
    return "; ".join(f"{int(d['byte'])}, {int(d['value'])}" for d in v)


def _is_int(s):
    return bool(re.fullmatch(r"-?\d+", str(s).strip()))


def _format_point(v):
    """A movement point: ``[x, z]`` -> "x, z"; a name string -> itself."""
    return format_pair(v) if isinstance(v, (list, tuple)) else _str(v)


def parse_point(raw):
    """A movement target: "x, z" -> [x, z], or any other text -> a marker / @player / @npc name."""
    s = _str(raw).strip()
    if s == "":
        raise ValueError("needs a marker name or \"x, z\"")
    parts = [p for p in re.split(r"[ ,]+", s) if p]
    if len(parts) == 2 and _is_int(parts[0]) and _is_int(parts[1]):
        return [int(parts[0]), int(parts[1])]
    return s


def parse_path(raw):
    """A route: "a; b; c" (or newlines) -> a list of points (each a name or [x, z])."""
    chunks = [c.strip() for c in re.split(r"[;\n]+", _str(raw)) if c.strip()]
    if not chunks:
        raise ValueError("a route needs at least one waypoint, e.g. \"a; b; c\"")
    return [parse_point(c) for c in chunks]


def parse_anim(raw):
    """A gesture: a numeric id -> int, or a name (e.g. "glad") -> the name string."""
    s = _str(raw).strip()
    if s == "":
        raise ValueError("needs a gesture name or id")
    return int(s) if _is_int(s) else s


def parse_animset(raw):
    """``[[npc]] anims``: ``"stand=560, walk=571"`` -> ``{"stand": 560, "walk": 571}``. Empty -> None.

    Slot names are validated against :data:`ANIM_SLOTS` -- the .eb Init writes exactly those five setters,
    so a typo'd slot would be silently dropped by ``content.npc._complete_anims`` (it fills from ``stand``)
    and the NPC would ship the wrong clip with no error anywhere.

    Values are whole CLIP IDS, not gesture names: the anim-setter args are u16 and ``content.npc._anim16``
    ``int()``s the value, so a name typed here would die mid-build rather than at the form. The Browse
    picker fills the ids (and previews them first)."""
    s = _str(raw).strip()
    if s == "":
        return None
    out = {}
    for row in re.split(r"[,;\n]+", s):
        row = row.strip()
        if not row:
            continue
        slot, sep, val = row.partition("=") if "=" in row else row.partition(":")
        slot, val = slot.strip().lower(), val.strip()
        if not sep or not slot:
            raise ValueError(f"each entry is \"slot = id\", got {row!r} "
                             f"(slots: {', '.join(ANIM_SLOTS)})")
        if slot not in ANIM_SLOTS:
            raise ValueError(f"unknown slot {slot!r} (use {', '.join(ANIM_SLOTS)})")
        try:
            out[slot] = int(val)
        except ValueError:
            raise ValueError(f"{slot} needs a whole clip id, got {val!r}") from None
    return out or None


def format_animset(v):
    """``{'stand': 560, ...}`` -> ``"stand=560, walk=571"`` in the canonical slot order (round-trips with
    :func:`parse_animset`). A hand-authored non-dict / non-numeric value is shown VERBATIM rather than
    reformatted -- the form must never quietly rewrite something it cannot parse back."""
    if not isinstance(v, dict):
        return _str(v)
    known = [f"{slot}={v[slot]}" for slot in ANIM_SLOTS if slot in v]
    extra = [f"{k}={v[k]}" for k in v if k not in ANIM_SLOTS]
    return ", ".join(known + extra)


def _parse_field(kind, raw, choices=None):
    """Parse one widget value to its TOML value (or None to omit). Raises ValueError on bad input.
    ``choices``: the field's words (``Field.choices``)."""
    if kind == ENUM:
        return parse_enum(raw, choices)
    if kind == POLYZONE:
        return parse_polyzone(raw)
    if kind == FACING:
        return parse_facing(raw)
    if kind in (STR, PRESET):
        s = _str(raw).strip()
        return s or None
    if kind in (INT, OPTINT):
        s = _str(raw).strip()
        if s.lower() in (choices or ()):             # a word in place of the number, as it is written
            return s
        try:
            return int(s) if s else None
        except ValueError:
            raise ValueError(f"expected {number_or(choices)}, got {s!r}") from None
    if kind == FLOAT:
        return parse_optfloat(raw)
    if kind == COORD:
        return parse_coord(raw)
    if kind == PAIR:
        return parse_pair(raw)
    if kind == ZONE:
        return parse_zone(raw)
    if kind == ITEMCOUNT:
        return parse_itemcount(raw)
    if kind == FLAGREF:
        return parse_flagref(raw)
    if kind == FLAGPAIR:
        return parse_flagpair(raw)
    if kind == STRLIST:
        return parse_strlist(raw)
    if kind == SCENARIOREF:
        return parse_flagref(raw)                   # a beat number -> int, an area name -> str (resolved at build)
    if kind == CATINT:
        return parse_flagref(raw)                   # an id -> int, a catalog NAME -> str (resolved at build by
                                                    # resolve_encounter_scenes / resolve_npc_model)
    if kind == FLAGDICTLIST:
        return parse_flagdictlist(raw)
    if kind == BYTEDICTLIST:
        return parse_bytedictlist(raw)
    if kind == ARRIVALLIST:
        return parse_arrivallist(raw)
    if kind == LATERLIST:
        return parse_laterlist(raw)
    if kind == ANIMSET:
        return parse_animset(raw)
    raise ValueError(f"unknown field kind {kind!r}")


# --- entity <-> form values --------------------------------------------------------------
def build_entity(spec, values: dict) -> dict:
    """Build an entity dict from raw form values (omit empty optionals; coerce types). A BOOL equal to
    its spec default is omitted (so e.g. ``once=true`` isn't written; ``once=false`` is).

    Every ValueError it raises NAMES THE FIELD, once (``"Position (x, z): expected 2 whole numbers, got
    1"``). Only the blank-required-INT refusal used to: a parser's own message ("expected a whole number,
    got 'abc'") went out bare, so a Save refused for a field the author could not see -- one tucked in a
    collapsed drawer -- said what was wrong and never where (GUI audit). So the parsers never name the
    field themselves (that read "Position (x, z): position: ..."); a multi-part value names the PART."""
    out = {}
    for f in spec:
        if f.kind == BOOL:
            b = bool(values.get(f.key, f.default))     # a missing bool means its default
            if b != f.default:
                out[f.key] = b
            continue
        try:
            v = _parse_field(f.kind, values.get(f.key, ""), f.choices)
        except ValueError as e:
            raise ValueError(f"{f.label or f.key}: {e}") from e
        if v is None and f.kind == INT:                # INT is the REQUIRED int kind (OPTINT is the optional one):
            raise ValueError(f"{f.label or f.key}: {number_or(f.choices)} is required")   # a blank one is an error, not
        if v is not None:                              # a silent drop (the GUI callers surface this as 'fix the field')
            out[f.key] = v
    return out


def entity_to_values(spec, entity: dict) -> dict:
    """Flat widget values for a form from an entity dict (missing keys -> '' / the BOOL default).

    A value no widget can show raises ONE ValueError that names the field and the value -- never a bare
    ``int()`` / index error out of a formatter, which reached the Workspace as an empty form and nothing
    else (pythonw has no console). ``shell._mount_form`` turns it into a page that says so."""
    vals = {}
    for f in spec:
        if f.key not in entity:
            vals[f.key] = f.default if f.kind == BOOL else ""
            continue
        v = entity[f.key]
        try:
            vals[f.key] = _format_value(f, v, entity)
        # ArithmeticError: a TOML `inf` coordinate (`pos = [inf, 80]`) -- int(inf) is an OverflowError,
        # which escaped this net and _mount_form's, and mounted a page with a title and no reason
        except (ValueError, TypeError, IndexError, KeyError, AttributeError, ArithmeticError) as e:
            raise ValueError(f"{f.label or f.key}: the file holds {v!r} ({e})") from e
    return vals


def _format_value(f, v, entity):
    """One present field's widget value (see :func:`entity_to_values`)."""
    if f.kind == BOOL:
        return bool(v)
    if f.kind in (COORD, PAIR):
        return format_pair(v)
    if f.kind == ZONE:
        return format_zone(v)
    if f.kind == POLYZONE:
        return format_polyzone(v)
    if f.kind == ITEMCOUNT:                      # a [[chest]] folds its sibling `count` (Field.folds) -- and
        folds = getattr(f, "folds", None)        # only that field's build takes a bare item at all
        return format_itemcount(v, entity.get(folds) if folds else None, bare=bool(folds))
    if f.kind == FLAGPAIR:
        return format_flagpair(v)
    if f.kind == STRLIST:
        return format_strlist(v)
    if f.kind == FLAGDICTLIST:
        return format_flagdictlist(v)
    if f.kind == BYTEDICTLIST:
        return format_bytedictlist(v)
    if f.kind == ARRIVALLIST:
        return format_arrivallist(v)
    if f.kind == LATERLIST:
        return format_laterlist(v)
    if f.kind == ANIMSET:
        return format_animset(v)                 # a DICT -- str() would write "{'stand': 560}" into the widget
    return str(v)                                # FLAGREF/SCENARIOREF (int or name), STR, INT, OPTINT, PRESET


# --- cutscene steps ----------------------------------------------------------------------
def make_step(key: str, raw) -> dict:
    """One cutscene step dict from a step type + a raw value (face_player / hide / show ignore it)."""
    if key not in STEP_KIND:
        raise ValueError(f"unknown step {key!r}")
    kind = STEP_KIND[key]
    if kind == BOOL:                       # face_player / raise / hide / show
        return {key: True}
    if kind == POINT:
        return {key: parse_point(raw)}
    if kind == PATH:
        return {key: parse_path(raw)}
    if kind == ANIM:
        return {key: parse_anim(raw)}
    v = _parse_field(kind, raw)
    if v is None:
        raise ValueError(f"step '{key}' needs a value")
    return {key: v}


def step_key(step: dict) -> str:
    """The single action key of a step (the first recognized one)."""
    for k in step:
        if k in STEP_KIND:
            return k
    return next(iter(step), "")


def step_value_text(step: dict) -> str:
    """The step's value as editable text ('' for face_player)."""
    k = step_key(step)
    kind = STEP_KIND.get(k)
    if not k or kind == BOOL:
        return ""
    v = step[k]
    if kind in (COORD, PAIR):
        return format_pair(v)
    if kind == POINT:
        return _format_point(v)
    if kind == PATH:
        return "; ".join(_format_point(p) for p in v)
    if isinstance(v, list):                 # any other list value -- show, don't crash
        return ", ".join(str(p) for p in v)
    return str(v)


def step_summary(step: dict) -> str:
    """A one-line summary for the step list, e.g. ``say: "hello"``, ``guard · walk: 0, -800`` (the actor
    tag prefixes), or ``vivi · animation: glad  [with prev]`` (a parallel beat)."""
    k = step_key(step)
    if not k:
        return "(empty)"
    body = k if STEP_KIND.get(k) == BOOL else f"{k}: {step_value_text(step)}"
    a = step.get("actor")
    if a:
        body = f"{a} · {body}"
    if step.get("with_prev"):
        body += "  [with prev]"
    return body


# --- choices (npc + prompt + a list of options) ------------------------------------------
def choice_summary(ch: dict) -> str:
    """One-line label for the choice tree, e.g. ``Vivi: What'll it be? (3)`` or ``zone: Pull? (2)``."""
    who = ch.get("npc") or ("zone" if "zone" in ch else "?")
    q = (ch.get("prompt") or "").strip()
    n = len(ch.get("options", []))
    return f"{who}: {q[:28]}{'...' if len(q) > 28 else ''} ({n})"


# --- surfaces ([[surface]] rows: walkmesh triangle attributes) ------------------------------
_SURFACE_WORDS = {("footstep", "alt"): "alt footstep", ("footstep", "normal"): "normal footstep",
                  ("blocks", "player"): "door strip", ("blocks", "npc"): "closed to NPCs",
                  ("blocks", "both"): "closed to all", ("blocks", "none"): "opened"}


def surface_what(row: dict) -> str:
    """What a ``[[surface]]`` row DOES, in the author's words: ``alt footstep + door strip``; ``sets nothing``
    for a row the build refuses (neither key). An unknown word shows as written."""
    parts = []
    for key in ("footstep", "blocks"):
        v = row.get(key)
        if v is not None:
            parts.append(_SURFACE_WORDS.get((key, v), f"{key} = {v!r}"))
    return " + ".join(parts) or "sets nothing"


def surface_where(row: dict) -> str:
    """Which triangles a row picks: ``floor 1``, ``floor 'doorway'``, ``zone (4 pts)``, both, or
    ``every triangle``."""
    parts = []
    fl = row.get("floor")
    if fl is not None:
        parts.append(f"floor {fl!r}" if isinstance(fl, str) else f"floor {fl}")
    z = row.get("zone")
    if z:
        parts.append(f"zone ({len(z)} pts)" if isinstance(z, (list, tuple)) else "zone (?)")
    return ", ".join(parts) or "every triangle"


def surface_summary(row: dict) -> str:
    """One-line label for a surface row in the trees, e.g. ``alt footstep · zone (4 pts)``."""
    if not isinstance(row, dict):
        return "(not a table)"
    return f"{surface_what(row)} · {surface_where(row)}"


def chest_summary(row: dict) -> str:
    """One-line label for a chest row, by what is INSIDE it -- ``Potion x1``, ``500 gil`` -- since a
    chest has no name key. ``""`` when it holds nothing yet (the caller falls back to its position in
    the list)."""
    if not isinstance(row, dict):
        return ""
    item = row.get("item")
    if isinstance(item, (list, tuple)) and item:
        what = item[0] if isinstance(item[0], str) else f"item {item[0]}"
        return f"{what} x{item[1]}" if len(item) > 1 else str(what)
    if item not in (None, "", []):
        return item if isinstance(item, str) else f"item {item}"
    if row.get("gil") not in (None, ""):
        return f"{row['gil']} gil"
    return ""


def option_leads(o: dict):
    """Where a menu row leads: a field id, or a word for a place without one (``hometoml.place_said``). None = the
    party stays."""
    return o.get("warp", "worldmap" if "worldmap" in o else None)


def option_summary(o: dict) -> str:
    """One-line label for an option row, e.g. ``Yes  [reply, item, -100g, flag 8001]`` or ``Go home  [to the hub]``."""
    from .. import hometoml as _hometoml                # lazy: this module stays import-light
    txt = o.get("text") or (f"the story {o['journey']!r}" if o.get("journey") else
                            "the original game" if o.get("original_game") is True else "(no text)")
    tags = []
    if o.get("reply"):
        tags.append("reply")
    if o.get("give_item"):
        tags.append("item")
    if o.get("gil") is not None:
        tags.append(f"{int(o['gil']):+}g")
    if o.get("set_flag"):
        tags.append(f"flag {o['set_flag'][0]}")
    leads = option_leads(o)
    if leads is not None:
        tags.append(f"to {_hometoml.place_said(leads) or f'field {leads}'}")
    if o.get("journey") and o.get("text"):
        tags.append(f"the story {o['journey']!r}")
    if o.get("original_game") is True and o.get("text"):
        tags.append("the original game")
    return txt + (f"  [{', '.join(tags)}]" if tags else "")
