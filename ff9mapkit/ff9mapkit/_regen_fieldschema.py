"""Regenerate ``_fieldschema.py`` -- the HARVESTED field.toml key schema.

Runs the REAL pipeline (load -> validate -> lint -> build-to-tempdir) over the bundled examples
(plus targeted stubs grafted onto a vivi-hut copy) with the raw tree wrapped in the recording dict
(:mod:`ff9mapkit.fieldschema`), and emits every key the consumers PROBED, per normalized path.
Probes are not usage: one ``[[npc]]`` in the corpus harvests the whole npc vocabulary the code
asks about, present or not. Enforcement is stricter than vocabulary: a path is enforced only if it
occurred in a corpus item whose FULL pipeline completed, so a section whose consumers never all
ran is recorded but never enforced against a user.

The editor form specs are merged in as seeds: the editor WRITES those keys, so they are legal by
construction even where the build never reads them (documentation-only keys like ``[field]
title``) -- and seeding keeps the two curated surfaces from ever disagreeing.

Run from the kit root:  ``py -m ff9mapkit._regen_fieldschema``  (``--check`` re-harvests and exits
nonzero on drift instead of writing). In a fresh worktree the extract cache is empty and
BG-borrow examples cannot build; point ``$FF9MAPKIT_DATA`` at a checkout whose cache is populated,
or accept the demotion (the sanity gate refuses an emit that lost core coverage, so a crippled run
cannot silently ship a crippled schema).
"""

from __future__ import annotations

import argparse

from ._regen_stamp import stamp_line
import contextlib
import io
import runpy
import shutil
import sys
import tempfile
import tomllib
from pathlib import Path

from . import fieldschema

_DEST = Path(__file__).resolve().parent / "_fieldschema.py"
_EXAMPLES = Path(__file__).resolve().parents[1] / "examples"

# Sections the bundled examples don't author, grafted (data-only, offline-buildable) onto a copy of
# vivi-hut so their consumers run end-to-end and the paths reach ENFORCED. Each stub must only ADD
# sections vivi-hut lacks (a repeated [table] is a TOML parse error; a repeated [[array]] is fine).
# Grouped so one stub failing to build demotes only its own sections. Coordinates sit inside
# vivi-hut's walkmesh quad (x -1400..1400, z -2400..-800); placement WARNINGS don't demote.
_STUBS: "list[tuple[str, str]]" = [
    ("content", """
[dialogue]
wrap = 26

[[flag]]
name = "stub_chest"
index = 8790

[[flag]]
name = "stub_seen"
index = 8791

[[marker]]
name = "stub_mark"
pos = [-600, -1500]

[[prop]]
name = "stub_barrel"
prop = "barrel"
pos = [900, -2100]
face = 64

[[chest]]
pos = [-900, -2100]
gil = 150
flag = "stub_chest"
face = 128

[[npc]]
name = "Asker"
preset = "vivi"
pos = [600, -1200]

[[choice]]
npc = "Asker"
prompt = "A stub question?"
options = [
  { text = "Yes", reply = "Good.", set_flag = ["stub_seen", 1] },
  { text = "No", reply = "Fine." },
]
"""),
    ("ferry", """
[[npc]]
name = "Purser"
preset = "vivi"
pos = [-600, -1200]

[[ferry]]
npc = "Purser"
prompt = "Where shall we sail?"
decline = "Stay ashore."
decline_reply = "Very well."

[[ferry.destination]]
name = "Ashvale"
arrive = [60.0, -1168.0]
arrive_face = 192
reply = "Casting off."
"""),
    ("behavior", """
[[marker]]
name = "post"
pos = [-600, -1500]

[[marker]]
name = "ring"
pos = [-600, -1500]
path = [[-600, -1500], [-200, -1500], [-200, -1100], [-600, -1100]]
closed = true

[[marker]]
name = "lane"
pos = [600, -1500]
path = [[600, -1500], [200, -1800], [-200, -2000]]

[[npc]]
name = "guard"
preset = "vivi"
pos = [0, -1000]
dialogue = "Halt!"

[[npc]]
name = "beast"
preset = "vivi"
pos = [500, -1900]
dialogue = "Grr."

[[npc]]
name = "drifter"
preset = "vivi"
pos = [-900, -1900]

[behavior]
warmup = 30
public_flags = ["go", "stub_draw"]
counters = ["stub_ct", "stub_pick", "stub_low"]

# a roll stream + its edge-consumed roll + a seeded wander (do-option vocabulary is harvested from usage)
[[behavior.stream]]
name = "stub_rs"
seed = 3

[[behavior.alternators]]
name = "shift"
frames = 300

[[behavior.table]]
name = "stub_need"
values = [80]

# the pick lane: argmin of a table into a counter (its row keys are only probed when a row exists)
[[behavior.pick]]
name = "stub_lowest"
table = "stub_need"
into = "stub_low"
mode = "min"

# the numeric-write lane: a drift row + a branch `adjust` + walk_to (all three were
# invisible to the harvest until used here -- do-verb vocabulary is usage-derived)
[[behavior.drift]]
table = "stub_need"
index = 0
by = -1
clamp = [0, 100]
every = 90
flag = "shift"

[[behavior.unit]]
npc = "guard"
hp = 5
speed = 40
branch = [
  { when = [ { hp_le = 0 } ], do = { die = true } },
  { when = [ { flag = "go" }, { hp_le = 1 } ], do = { battle = 35 } },
  { when = [ { flag = "stub_draw" } ], roll = { stream = "stub_rs", counter = "stub_pick", range = [1, 6] }, clear_flags = ["stub_draw"], do = { hold = "post" } },
  { when = [ { flag = "alarm" }, { active = "beast" }, { near = ["beast", 300] } ], do = { swing_at = "beast", damage = 2 } },
  { when = [ { any_near = [["beast"], 700] } ], do = { chase = "beast", standoff = 180, speed = 65 }, raise_flags = ["alarm"] },
  { when = [ { flag = "shift" } ], do = { patrol = "ring" } },
  { when = [ { table_le = ["stub_need", 0, 40] } ], do = { walk_to = "post", speed = 45 }, adjust = { table = "stub_need", index = 0, by = 2, clamp = [0, 100], every = 8 } },
  { when = [ { table_ge = ["stub_need", 0, 95] }, { table_eq = ["stub_need", 0, 100] } ], do = { hold = "post" } },
  { do = { hold = "post" } },
]

[[behavior.unit]]
npc = "beast"
hp = 3
branch = [
  { when = [ { hp_le = 0 } ], do = { die = true } },
  { when = [ { flag = "go" }, { near_point = ["post", 250] } ], do = { announce_npc = "beast" }, once = "gloat" },
  { when = [ { flag = "go" } ], do = { march = "lane", arrive_r = 200 } },
  { when = [ { counter_ge = ["stub_low", 1] } ], do = { hold_ground = true, anim = 2380, freeze = true } },   # a raw id: preset NPCs carry no model to resolve a name
  { when = [ { counter_le = ["stub_ct", 3] } ], do = { wander = [500, -1900], radius = 300, every = 90, speed = 30 }, adjust = { counter = "stub_ct", by = 1, clamp = [0, 10] } },
  { do = { wander = [500, -1900], radius = 300, every = 90, speed = 30 } },
]

[[behavior.unit]]
npc = "drifter"
branch = [
  { do = { wander = [-900, -1900], radius = 200, every = 60, seed = 5 } },
]
"""),
    ("sps", """
[[sps]]
id = 5001
template = "fire"
pos = [0, -1200]
"""),
    # [[text_table]] -- a field's own [TBLE] string bank plus a [TEXT=<name>,slot] reference to it.
    # Grafted rather than left to a real example because the ONLY shipping consumer is the completion
    # dashboard bench (studies/), which is not in the harvest corpus: without this stub the section
    # would be recorded nowhere and `lint` would warn "unknown section [[text_table]]" on a correct
    # field. The reference rides a [[choice]] reply with its own `values`, which is the real shape --
    # the reply's [TEXT=] slot is the one content/choice.py auto-clamps.
    ("text-table", """
[[text_table]]
name = "stub_ranks"
rows = ["H", "G", "F"]

[[npc]]
name = "Ranker"
preset = "vivi"
pos = [900, -1200]

[[choice]]
npc = "Ranker"
prompt = "Read the ladder?"
options = [
  { text = "Yes", reply = "Rank  [TEXT=stub_ranks,0]", values = ["expr:const(1)"] },
  { text = "No" },
]
"""),
    # The CONDUCTOR (a CAST cutscene, actors = [...]): the bundled examples only author narration
    # cutscenes, so without this stub group_parallel/_validate_conductor never run and the whole
    # conductor step vocabulary (with_prev, speed, follow, ...) is invisible to the harvest -- lint
    # then false-positives on an in-game-proven key.
    ("conductor", """
[[npc]]
name = "Stagehand"
preset = "vivi"
pos = [-500, -1300]

[[npc]]
name = "Runner"
preset = "vivi"
pos = [500, -1300]

[[cutscene]]                             # a zone-started scene (harvests cutscene.trigger zone / on / bubble)
actors = ["Runner"]
trigger = { zone = [[-200, -900], [200, -900], [200, -1100], [-200, -1100]], on = "press", bubble = true }
flag = 8795
steps = [ { say = "Over here!" } ]

[[cutscene]]
actors = ["Stagehand", "Runner", "player"]
trigger = { npc = "Stagehand" }          # a talk-started scene (harvests cutscene.trigger)
once = true
flag = 8794
steps = [
  { actor = "Stagehand", say = "Places, everyone!", speaker = "[HAND]" },
  { actor = "Runner", teleport = [900, -2200] },
  { actor = "Stagehand", walk = [-700, -1600] },
  { actor = "Runner", walk = [700, -1600], with_prev = true },
  { actor = "player", turn = 128, with_prev = true },
  { wait = 20 },
  { actor = "Stagehand", animation = "glad" },
  { actor = "Runner", turn = 0, with_prev = true },
  { actor = "Stagehand", face_player = true },
  { actor = "Runner", hide = true },
  { sound = 1230 },
  { shake = 20, strength = 3 },
  { flash = 4, back = 24, color = [255, 220, 160] },
  { camera = "Stagehand", frames = 40, height = 100 },
  { actor = "Stagehand", walk = [-600, -1500] },
  { camera = "Runner", with_prev = true },
  { camera = "player", frames = 20 },
  { actor = "Runner", show = true },
  { set_flag = [8794, 1] },
]
"""),
    # [[prop]] motion (content/motion.py, the sine kit): no bundled example moves a prop, so without this stub
    # `prop.motion` / `prop.motion.bob` never OCCUR in a built item and a typo there ('raduis') would pass lint
    # silently. Two movers carry every key between them (radius and to are exclusive; reverse needs an orbit;
    # swing needs turn = "swing"): an airborne reversed orbit with a travel facing and a phased bob, and a
    # swinging shuttle at floor height. vivi-hut is NOVEL (id 4002: no donor, no [field] mapconfig), the only
    # place motion builds; the co-rules (collision = false on a position mover, shadow = false airborne) hold.
    ("motion", """
[[prop]]
prop = "balloon"
pos = [-600, -1600]
collision = false
shadow = false
motion = { radius = 200, period = 128, phase = 0.25, reverse = true, height = 150, turn = "travel", bob = { amp = 40, period = 256, phase = 0.5 } }

[[prop]]
prop = "fish"
pos = [600, -1600]
face = 128
collision = false
motion = { to = [900, -1600], period = 150, turn = "swing", swing = 32 }
"""),
    # [photo] (content/photo.py, photo mode): no bundled example has one, so without this stub a typo in the table
    # ('hide_buton') would pass lint silently. Every key, on vivi-hut (NOVEL, 384 wide: photo mode pans Y there, X is
    # pinned under widescreen -- a lint note, not a refusal); its ungated NPC "Vivi" is a lawful hide target, and
    # open_button l2 collides with nothing vivi-hut polls.
    ("photo", """
[photo]
open_button = "l2"
close_button = "cancel"
hide_button = "r1"
grade_button = "l1"
hide = ["player", "Vivi", "all"]
grade = true
"""),
    # [[mechanism]] (content.mechanism, switch-driven world state): no bundled example authors one. A toggle lever with
    # its own press zone, a layer it hides and walkmesh it opens/closes on vivi-hut's quad, plus a [[choice]] option
    # that pulls it. (`anim` needs a --native fork's donor animations, so it cannot run here: its row keys stay
    # vocabulary-only, never enforced against an author.)
    ("mechanism", """
[[flag]]
name = "stub_lever"
index = 8792

[[mechanism]]
name = "stub_bridge"
flag = "stub_lever"
mode = "toggle"
zone = [[-200, -1500], [200, -1500], [200, -1300], [-200, -1300]]
bubble = true
hide = [0]
open = { zone = [[-1400, -2400], [1400, -2400], [1400, -1700], [-1400, -1700]] }
close = { tris = [0] }
sfx = 1312

[[npc]]
name = "Lever"
preset = "vivi"
pos = [600, -1200]

[[choice]]
npc = "Lever"
prompt = "Pull it?"
options = [
  { text = "Pull", mechanism = "stub_bridge" },
  { text = "Leave it" },
]
"""),
    # [[bed]] (content.bed, a full rest -- the stock inn's sequence): no bundled example authors one. A free zone
    # bed with its wording, and a priced bed offered by an NPC behind a named story flag, so every key's consumer
    # (validate, collect_text, build_script, lint) runs.
    ("bed", """
[[flag]]
name = "stub_bed_closed"
index = 8793

[[npc]]
name = "Innkeeper"
preset = "vivi"
pos = [600, -1200]
dialogue = "No rooms tonight."

[[bed]]
name = "stub_cot"
zone = [[-200, -1500], [200, -1500], [200, -1300], [-200, -1300]]
bubble = true
prompt = "Rest?"
yes_row = "Rest"
no_row = "Leave"

[[bed]]
npc = "Innkeeper"
price = 20
no_gil = "Not enough gil."
speaker = "Innkeeper"
requires_flag_clear = "stub_bed_closed"
"""),
    # [[surface]] (walkmesh triangle attributes, build._apply_surfaces): no bundled example authors one. vivi-hut's
    # walkmesh is a 2-triangle quad, so a zone picks whole triangles by centre -- one row by zone, one by floor index.
    ("surface", """
[[surface]]
zone = [[-1400, -2400], [1400, -2400], [1400, -1700], [-1400, -1700]]
footstep = "alt"

[[surface]]
floor = 0
blocks = "none"
"""),
    # [[gateway]] later (content.gateway.later_exits, a door that leads elsewhere once a flag is set): no bundled
    # example has one, so without this stub `gateway.later` never OCCURS in a built item and a typo in a row
    # ('entrence') would pass lint silently. Two rows, one of them without its own entrance.
    ("later", """
[[flag]]
name = "stub_burnt"
index = 8796

[[flag]]
name = "stub_rebuilt"
index = 8797

[[gateway]]
name = "stub_yard"
to = 31703
entrance = 1
zone = [[-1300, -2300], [-1000, -2300], [-1000, -2000], [-1300, -2000]]
later = [
  { requires_flag = "stub_burnt", to = 31715 },
  { requires_flag = "stub_rebuilt", to = 31716, entrance = 2 },
]
"""),
]

# Standalone stub projects (whole tomls, no vivi-hut base) -- for paths a vivi-hut graft can't
# reach because the base already owns the section. The auto-frame stub ships NO walkmesh, so
# resolve_walkmesh takes the [camera.frame] auto path (vivi-hut's quad short-circuits it).
_STANDALONE_STUBS: "list[tuple[str, str]]" = [
    ("autoframe", """
[field]
id = 31999
name = "AUTOFRAME"
area = 11

[camera]
pitch = 48
distance = 4500
fov = 42.2

[camera.frame]
back = 205
front = 432

[player]
spawn = [0, -1350]

[[gateway]]
to = "worldmap"
region_key = 62
arrive = [60.0, -1168.0]
arrive_face = 192
zone = [[-1100, -2400], [1100, -2400], [1100, -1750], [-1100, -1750]]
"""),
    # a room that offers the journeys of the journeys.toml beside it (_STUB_FILES)
    ("journeys", """
[field]
id = 31997
name = "STUBHOME"
area = 11

[camera]
pitch = 48
distance = 4500
fov = 42.2

[walkmesh]
quad = [[-1400, -2400], [1400, -2400], [1400, -800], [-1400, -800]]

[player]
spawn = [0, -1350]

[[npc]]
name = "Keeper"
preset = "vivi"
pos = [600, -1200]

[[npc]]
name = "Asker"
preset = "vivi"
pos = [-600, -1200]

[journey_menu]
npc = "Keeper"
original_game = true

[[choice]]
npc = "Asker"
prompt = "A stub question?"
options = [{ journey = "tale" }, { text = "No" }]
"""),
]

# What a stub needs beside its field.toml: {stub: {path: text}}.
_STUB_FILES: "dict[str, dict[str, str]]" = {
    "journeys": {
        "journeys.toml": '[hub]\nroom = "journeys.field.toml"\n\n[[journey]]\nid = "tale"\ncampaigns = ["TALE"]\n',
        "TALE/campaign.toml": """
[campaign]
name = "Tale"
mod_folder = "FF9CustomMap-stub-tale"
id_base = 31995
entry_field = "TALEROOM"

[journey]
name = "A tale"
blurb = "Once upon a time."

[[field]]
name = "TALEROOM"
id = 31995
toml = "TALEROOM/TALEROOM.field.toml"
""",
        # ... and a room of that journey, with every way home
        "TALE/TALEROOM/TALEROOM.field.toml": """
[field]
id = 31995
name = "TALEROOM"
area = 11

[camera]
pitch = 48
distance = 4500
fov = 42.2

[walkmesh]
quad = [[-1400, -2400], [1400, -2400], [1400, -800], [-1400, -800]]

[player]
spawn = [0, -1350]

[[npc]]
name = "Asker"
preset = "vivi"
pos = [-600, -1200]

[[gateway]]
to = "hub"
later = [{ requires_flag = 8800, to = "end", entrance = 1 }, { to = "hub" }]
zone = [[-1400, -2400], [-900, -2400], [-900, -2100], [-1400, -2100]]

[[choice]]
npc = "Asker"
prompt = "A stub question?"
options = [{ text = "Go home", warp = "hub" }, { text = "No" }]

[[savepoint]]
zone = [[300, -1100], [700, -1100], [700, -900], [300, -900]]
moogle = false
home = true

[cutscene]
steps = [{ say = "The end of a stub." }]
then_warp = "end"
""",
    },
}

# Examples whose [[mint]]-style payload is GENERATED by the example's own script and gitignored
# ("the scripts are the source of truth"), so the in-place item can never build in a plain checkout
# and its sections never reach ENFORCED. Each is corpused via a tmp COPY with its generator run
# first (in-process runpy: the copy sits outside the repo, so the script's own kit-root sys.path
# fallback can't fire; this process already imports ff9mapkit). dir name -> generator script.
_GENERATED_EXAMPLES = {"boletta": "make_creature.py"}

# Examples PROVISIONED from TRACKED repo files: toolkit-test's gitignored inputs are deploy-derived
# but from OUR OWN novel interior (zero SE bytes -- which is why their sources are committable):
# the painted art AND the interior's kit-built camera .bgx are tracked at art/hut/ (the .bgx moved
# there from the release bundle in the 2026-08 provenance audit -- the bundle's BUILT .eb files embed
# the SE-derived blank-field template, but the synthesized camera is the kit's own bytes).
# The corpus stages a buildable tmp copy from them, fully offline.
# example dir -> [(repo-root-relative source, example-relative dest), ...]
_PROVISIONED_EXAMPLES: "dict[str, list[tuple[str, str]]]" = {
    "toolkit-test": [
        ("art/hut/walls.png", "art/walls.png"),
        ("art/hut/floor.png", "art/floor.png"),
        ("art/hut/FBG_N11_HUT_INT.bgx", "camera-ref.bgx"),
    ],
}

# Paths whose keys the CONSUMER validates itself against a constant table (playable.parse_playable:
# `for k in stats: if k not in _cd.CHARACTER_FIELDS: raise` -- iteration + constant-set membership,
# which the recorder cannot see as probes). A typo there is already a lint ERROR (build.validate ->
# validate_playable, offline), STRONGER than the schema warn -- so the drop from enforcement is the
# designed state, not lost coverage. Do NOT seed these: the schema warn's "the build never reads it,
# so it is silently ignored" text would be false right next to the parse error that reads it.
_PARSE_OWNED = {"playable.stats", "playable.params", "playable.names"}

# Corpus items allowed to report [partial] (by example DIR name). Everything else must BUILD: a
# partial item still records its load/validate/lint probes, but silently loses its BUILD-stage
# vocabulary -- the drift class that shipped the schema without [[choice]] option `entrance` and
# [field] area_title_overlays (both probed only in the borrow-build branch). Currently EMPTY --
# every example builds (boletta generated, toolkit-test provisioned from tracked files, BG-borrow
# via the warmed cache; see the refusal message). Add a dir name only with a documented reason.
_EXPECTED_PARTIAL: "set[str]" = set()

# The emit is refused unless these paths came out enforced -- a run whose corpus could not build
# (empty extract cache, missing install) must fail loudly, not ship a schema with checking off.
# This is the won ground: every path here HAS built end-to-end from the examples + stubs, so a
# regen that loses one has lost corpus coverage, not gained flexibility.
_REQUIRED_ENFORCED = {"", "field", "camera", "walkmesh", "layers", "player", "npc", "gateway",
                      "event", "chest", "prop", "prop.motion", "prop.motion.bob", "photo", "marker", "flag", "choice",
                      "choice.options", "cutscene", "cutscene.steps", "dialogue", "encounter", "music", "party",
                      "startup", "ferry", "ferry.destination", "behavior", "behavior.unit", "mint",
                      "gateway.later"}


def _corpus(extra=()) -> list[Path]:
    # generated/provisioned examples run from their staged tmp copy (_stub_items), not in place --
    # the in-place item would only ever report [partial] on the missing gitignored payload
    items = [p for p in sorted(_EXAMPLES.rglob("*.field.toml"))
             if p.parent.name not in _GENERATED_EXAMPLES
             and p.parent.name not in _PROVISIONED_EXAMPLES]
    for e in extra:
        p = Path(e)
        items += sorted(p.rglob("*.field.toml")) if p.is_dir() else [p]
    return items


def _stub_items(tmp: Path) -> list[Path]:
    src = _EXAMPLES / "vivi-hut"
    out = []
    for name, extra_toml in _STUBS:
        d = tmp / f"stub-{name}"
        shutil.copytree(src, d)
        f = d / "hut_int.field.toml"
        f.write_text(f.read_text(encoding="utf-8") + "\n" + extra_toml, encoding="utf-8")
        out.append(f)
    for name, toml_text in _STANDALONE_STUBS:
        d = tmp / f"stub-{name}"
        d.mkdir()
        f = d / f"{name}.field.toml"
        f.write_text(toml_text, encoding="utf-8")
        for rel, text in _STUB_FILES.get(name, {}).items():
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            (d / rel).write_text(text, encoding="utf-8")
        out += sorted(d.rglob("*.field.toml"))
    for name, gen in _GENERATED_EXAMPLES.items():
        d = tmp / f"gen-{name}"
        shutil.copytree(_EXAMPLES / name, d)
        try:                                              # generator output stays out of the report
            with contextlib.redirect_stdout(io.StringIO()):
                runpy.run_path(str(d / gen), run_name="__main__")
        except Exception as e:                            # noqa: BLE001 -- the item then reports partial
            print(f"  generator {name}/{gen} failed: {type(e).__name__}: {e}", file=sys.stderr)
        out += sorted(d.rglob("*.field.toml"))
    repo = Path(__file__).resolve().parents[2]
    for name, files in _PROVISIONED_EXAMPLES.items():
        d = tmp / f"prov-{name}"
        shutil.copytree(_EXAMPLES / name, d)
        for src_rel, dest_rel in files:
            src = repo / src_rel
            if src.is_file():                             # a missing source -> partial -> the gate refuses
                (d / dest_rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, d / dest_rel)
            else:
                print(f"  provision {name}: tracked source missing: {src_rel}", file=sys.stderr)
        out += sorted(d.rglob("*.field.toml"))
    return out


def _run_item(path: Path, rec: fieldschema.Recorder) -> "tuple[bool, list[str]]":
    """One corpus item through the pipeline. True = the FULL pipeline completed (validate clean +
    build succeeded); lint always runs for its probes but its warnings don't demote the item --
    a warning doesn't stop a consumer from reading its keys."""
    from . import build, config
    notes: list[str] = []
    try:
        with fieldschema.harvesting(rec):
            proj = build.FieldProject.load(path)     # raw stays wrapped for the stages below
    except Exception as e:                        # noqa: BLE001 -- a bad item demotes, never aborts
        return False, [f"load failed: {type(e).__name__}: {e}"]
    try:
        problems = build.validate(proj)
    except Exception as e:                        # noqa: BLE001 -- e.g. a traversal '..' asset ref
        problems = [f"validate crashed: {type(e).__name__}: {e}"]
    build.lint_all(proj)                          # never raises (its own contract); run for the probes
    if problems:
        notes.append(f"validate: {len(problems)} problem(s): {problems[0]}")
        return False, notes
    with tempfile.TemporaryDirectory() as td:
        try:
            build.build_field(proj, config.ModLayout(Path(td)))
        except Exception as e:                    # noqa: BLE001 -- any failure just demotes the item
            notes.append(f"build failed: {type(e).__name__}: {e}")
            return False, notes
    return True, notes


def _occurring_paths(data: dict) -> set[str]:
    """Every normalized dict-node path in an authored tree (list-of-tables shares its key's path)."""
    out = {""}

    def walk(node: dict, path: str) -> None:
        for k, v in node.items():
            child = f"{path}.{k}" if path else k
            if isinstance(v, dict):
                out.add(child)
                walk(v, child)
            elif isinstance(v, list):
                for e in v:
                    if isinstance(e, dict):
                        out.add(child)
                        walk(e, child)

    walk(data, "")
    return out


def _seed_vocab() -> "dict[str, set[str]]":
    from .editor import forms
    spec_paths = {
        "field": forms.FIELD_SPEC, "npc": forms.NPC_SPEC, "gateway": forms.GATEWAY_SPEC,
        "event": forms.EVENT_SPEC, "chest": forms.CHEST_SPEC, "prop": forms.PROP_SPEC,
        "sps": forms.SPS_SPEC, "encounter": forms.ENCOUNTER_SPEC, "music": forms.MUSIC_SPEC,
        "party": forms.PARTY_SPEC, "playable": forms.PLAYABLE_SPEC, "startup": forms.STARTUP_SPEC,
        "cutscene": forms.CUTSCENE_SPEC, "marker": forms.MARKER_SPEC, "flag": forms.FLAG_SPEC,
        "choice": forms.CHOICE_SPEC, "choice.options": forms.CHOICE_OPTION_SPEC,
        "dialogue": forms.DIALOGUE_SPEC, "player": forms.PLAYER_SPEC, "surface": forms.SURFACE_SPEC,
    }
    seeds = {p: {f.key for f in spec} for p, spec in spec_paths.items()}
    seeds["cutscene.steps"] = set(forms.STEP_KIND) | {"actor"}
    # A walk/path step's DOCUMENTED `speed` (FORMAT.md "Optional speed = N") is read only AFTER
    # _resolve_conductor_steps/_resolve_move_steps rebuild the step dicts (`dict(s)` / `{**s}` copies
    # shed the recording wrapper), so no probe can ever harvest it. (`follow` is NOT seeded: the build
    # derives it internally in _resolve_move_steps -- authors write `walk = "@player"`.)
    seeds["cutscene.steps"].add("speed")
    seeds["cutscene.steps"].add("into")                   # walk INTO a character: read off the same copies
    seeds["cutscene.steps"].add("stand")                  # a held pose (SetStandAnimation), same reason
    seeds["cutscene.steps"].add("via")                    # ... and the clip that takes the actor into it
    seeds["cutscene.steps"].add("out_of")                 # a walk OUT of a character, same reason
    seeds["cutscene.steps"].update(("draw", "sheathe"))    # what the actor holds, shown / hidden
    seeds["cutscene.steps"].add("battle")                 # a fight in the middle of a scene
    seeds["cutscene.steps"].add("follow")                 # a camera step keeping with a walker (read off a copy too)
    # [scene] file is probed on the PRE-merge base (before the harvest seam) -- seed it explicitly.
    seeds[""] = {"scene"}
    seeds["scene"] = {"file"}
    # DOCUMENTED accepted-but-ignored back-compat keys (build.resolve_walkmesh's comment): older
    # projects and the Blender editable-fork export carry them, and the build reads NEITHER -- so no
    # probe can ever harvest them. Seeding is what keeps a legal legacy toml from false-positiving.
    seeds["walkmesh"] = {"frame", "character_offset"}
    # Keys consumed GENERICALLY (an items() filter against a key table) never probe, so they're
    # seeded from the code's OWN tables -- the same objects the consumers filter with, so the two
    # can't drift. A custom ability row's tuning overrides are actiondelta._CUSTOM_ACTION_OVERRIDES
    # (playable._parse_custom_ability: "everything else is an ACTION_FIELDS override"); a learn row
    # is "{ ability, ap }" (playable.parse_playable's own error text).
    from .battle import actiondelta
    for cmd in ("command1", "command2"):
        seeds.setdefault(f"playable.abilities.{cmd}.abilities", set()).update(
            actiondelta._CUSTOM_ACTION_OVERRIDES)
    seeds.setdefault("playable.abilities.learn", set()).update({"ability", "ap"})
    # [[npc]] anims: _complete_anims copies the authored dict (`dict(anims or {})`) and reads slots
    # off the COPY, so no probe reaches the wrapped tree -- and an unknown slot key really IS
    # silently dropped (the slot falls back to `stand`), so the schema warn is the only diagnostic.
    # Seed from the code's own slot table.
    from .content import npc as _npc
    seeds["npc.anims"] = set(_npc.ANIM_ORDER)
    # The fork carry trio: written into a fork's [field] by `import --native` (all three) and
    # `--editable` / a plain (BG-borrow) `import` (mapconfig), and consumed on paths no offline corpus item reaches (build's
    # native bgs/atlas ship, build.mapconfig_bytes for any scene, repaint-native's atlas_tile_size),
    # since forks stage game-derived assets the repo can't carry.
    seeds.setdefault("field", set()).update({"atlas", "atlas_tile_size", "mapconfig"})
    return seeds


def harvest(extra=()) -> "tuple[dict[str, set[str]], set[str], list[str], list[str]]":
    rec = fieldschema.Recorder()
    report: list[str] = []
    enforced: set[str] = set()
    unexpected_partial: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        items = _corpus(extra) + _stub_items(Path(tmp))
        for f in items:
            ok, notes = _run_item(f, rec)
            tag = "ok      " if ok else "partial "
            label = f"{f.parent.name}/{f.name}"
            report.append(f"  [{tag}] {label}" + (f"  ({'; '.join(notes)})" if notes else ""))
            if ok:
                with f.open("rb") as fh:
                    enforced |= _occurring_paths(tomllib.load(fh))
            elif f.parent.name not in _EXPECTED_PARTIAL:
                unexpected_partial.append(f"  {label}: {'; '.join(notes) or '(no notes)'}")
    vocab = {p: set(keys) for p, keys in rec.probes.items()}
    for p, keys in _seed_vocab().items():
        vocab.setdefault(p, set()).update(keys)
    # never enforce a path whose vocabulary came out empty -- it would flag EVERY key there
    dropped = {p for p in enforced if not vocab.get(p)}
    enforced -= dropped
    for p in sorted(dropped):
        if p in _PARSE_OWNED:
            report.append(f"  [parse-owned] {p!r}: its consumer validates keys itself (a lint ERROR, "
                          f"not a schema warn) -- enforcement intentionally off")
        else:
            report.append(f"  [dropped] {p!r} occurred in the corpus but no consumer probed it")
    return vocab, enforced, report, unexpected_partial


_HEADER = '''"""AUTO-GENERATED by _regen_fieldschema.py -- DO NOT EDIT BY HAND.

The harvested field.toml key schema: ``VOCAB`` maps a normalized dotted path (a list-of-tables
shares its key's path) to every key the pipeline's consumers PROBED there while the bundled
examples ran end-to-end, merged with the editor form-spec seeds; ``ENFORCED`` is the subset of
paths where lint's unknown-key check is ON (the path occurred in a corpus item whose full offline
pipeline completed). See ff9mapkit/fieldschema.py; regenerate with
``py -m ff9mapkit._regen_fieldschema``.
"""
'''


def _emit(vocab: "dict[str, set[str]]", enforced: "set[str]", *, stamp: str) -> str:
    lines = [_HEADER + stamp + "\n\nVOCAB = {"]
    for p in sorted(vocab):
        keys = sorted(vocab[p])
        if not keys:
            continue
        body = ", ".join(repr(k) for k in keys)
        lines.append(f"    {p!r}: ({body},)," if len(keys) == 1 else f"    {p!r}: ({body}),")
    lines.append("}")
    lines.append("")
    lines.append("ENFORCED = frozenset({")
    for p in sorted(enforced):
        lines.append(f"    {p!r},")
    lines.append("})")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="re-harvest and exit 2 if the shipped _fieldschema.py differs (write nothing)")
    ap.add_argument("--extra", nargs="*", default=(),
                    help="extra corpus files/dirs (rglob *.field.toml) beyond the bundled examples")
    ap.add_argument("--out", default=None, help=f"destination (default {_DEST})")
    args = ap.parse_args(argv)

    vocab, enforced, report, unexpected_partial = harvest(args.extra)
    print("corpus:")
    for line in report:
        print(line)
    vocab_only = sorted(p for p in vocab if p not in enforced)
    print(f"harvest: {len(vocab)} paths with vocabulary, {len(enforced)} enforced")
    if vocab_only:
        print("vocabulary-only (recorded, NOT enforced): " + ", ".join(repr(p) for p in vocab_only))

    missing = _REQUIRED_ENFORCED - enforced
    if missing:
        print(f"REFUSING to emit: core paths not enforced: {sorted(missing)} -- the corpus could not "
              f"build (empty extract cache? missing install?). Fix the corpus, don't ship a schema "
              f"with checking off.", file=sys.stderr)
        return 1
    if unexpected_partial:
        print("REFUSING to emit: corpus items that must BUILD reported partial -- a partial item "
              "silently loses its BUILD-stage vocabulary (the drift that once hid [[choice]] option "
              "`entrance` + [field] area_title_overlays). For the BG-borrow items, warm the cache and "
              "place the hub cameras:\n"
              "    py -m ff9mapkit extract-field 2800 950 1463 1908\n"
              "    copy .ff9mapkit-cache/fields/950/camera.bgx  examples/world_hub/camera_hub.bgx\n"
              "    copy .ff9mapkit-cache/fields/1463/camera.bgx examples/world_hub/camera_j1.bgx\n"
              "    copy .ff9mapkit-cache/fields/1908/camera.bgx examples/world_hub/camera_j2.bgx",
              file=sys.stderr)
        for u in unexpected_partial:
            print(u, file=sys.stderr)
        return 1

    text = _emit(vocab, enforced, stamp=stamp_line("examples", "_regen_fieldschema.py"))
    dest = Path(args.out) if args.out else _DEST
    if args.check:
        current = dest.read_text(encoding="utf-8") if dest.is_file() else ""
        if current != text:
            print(f"DRIFT: {dest.name} does not match a fresh harvest -- regenerate it "
                  f"(py -m ff9mapkit._regen_fieldschema)", file=sys.stderr)
            return 2
        print(f"{dest.name} is fresh.")
        return 0
    from . import fsutil
    fsutil.atomic_write_text(dest, text, encoding="utf-8", newline="\n")
    print(f"wrote {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
