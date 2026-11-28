"""Unnamed field.toml rows survive a Blender re-export (the editable-fork gateway bug).

`ff9mapkit import --editable` writes every exit as an UNNAMED `[[gateway]]` (to + entrance + zone inline).
Import Field re-created them as markers; Export wrote them back into the scene.toml as zone-only rows with no
join key, and the build joined scene rows by `name` alone -- so it KEPT the field.toml's gateways and APPENDED
the scene's: Dali (350) failed with "[[gateway]] needs a 'to'" x8. Unnamed NPCs and events were quieter and
worse: Import invented the names "NPC"/"event", which joined nothing, so the build appended a second copy
that still built (a player-clone NPC, an action-less event).

The fix: a scene row joins an unnamed field row by `row = <its index>` (scene/entityjoin.py, vendored into the
add-on, so Import Field and the build pair rows the same way). These tests drive the add-on's bpy-free halves
-- merge_import_entities -> the props Import stamps -> the keys Export reads -> scene_toml -- into the build.
"""

from __future__ import annotations

import sys
import tomllib
from pathlib import Path

import pytest

BLENDER = Path(__file__).resolve().parents[1]
KIT_ROOT = BLENDER.parent
sys.path.insert(0, str(BLENDER))
sys.path.insert(0, str(KIT_ROOT))

from ff9mapkit_blender import bridge                  # noqa: E402
from ff9mapkit_blender.vendor import bgx              # noqa: E402
from ff9mapkit import build                           # noqa: E402
from ff9mapkit.build import BuildError, FieldProject, build_mod   # noqa: E402
from ff9mapkit.config import ModLayout               # noqa: E402
from ff9mapkit.scene import bgi                       # noqa: E402

# The exits `ff9mapkit import 350 --editable` writes for Dali, in order, scaled into a small test walkmesh:
# no names, and rows 2 and 3 are the donor's two doors to 353 on ONE zone (so a zone can't identify a row).
TWIN = [[-300, 1500], [-100, 1500], [-100, 1700], [-300, 1700]]
DALI_EXITS = [
    {"to": 351, "entrance": 1, "zone": [[100, 100], [300, 100], [300, 300], [100, 300]]},
    {"to": 354, "entrance": 1, "zone": [[-300, 100], [-100, 100], [-100, 300], [-300, 300]]},
    {"to": 353, "entrance": 1, "zone": TWIN},
    {"to": 353, "entrance": 1, "zone": TWIN},
    {"to": 356, "entrance": 1, "zone": [[-300, 1100], [-100, 1100], [-100, 1300], [-300, 1300]]},
    {"to": 355, "entrance": 1, "zone": [[100, 1100], [300, 1100], [300, 1300], [100, 1300]]},
    {"to": 358, "entrance": 22, "zone": [[100, 1500], [300, 1500], [300, 1700], [100, 1700]]},
    {"to": 450, "entrance": 1, "zone": [[100, 1800], [300, 1800], [300, 1950], [100, 1950]]},
]
SCENE_BODY = '[camera]\nborrow = "camera.bgx"\n'


def _blender_round_trip(field_cfg, scene_cfg=None, *, edit=None, reverse=False):
    """Import Field -> markers -> Export Field, minus bpy: each marker gets exactly the props
    `_import_content` stamps, `_collect_markers` reads its keys back with `marker_join_keys`, and the scene
    is what `_write_split_files` writes beside an EXISTING field.toml. ``reverse`` flips the collection
    order (Blender sorts markers by object name, which need not be the toml's order). Returns the parsed
    scene.toml and the collected markers."""
    collected = {}
    for kind in build._ENTITY_LISTS:
        spatial = "zone" if kind in ("gateway", "event") else "pos"
        rows = []
        for e in bridge.merge_import_entities(field_cfg, scene_cfg, kind):
            if not e.get(spatial):
                continue                                   # Import skips a row it cannot place
            props = bridge.marker_key_props(e)             # what Import stamps on the marker
            d = {spatial: e[spatial], **bridge.marker_join_keys(props)}   # what Export reads back
            if kind == "gateway":
                d.update(to=int(e.get("to", 100)), entrance=int(e.get("entrance", 0)))
            rows.append(d)
        collected[kind] = rows[::-1] if reverse else rows
    if edit:
        edit(collected)
    return tomllib.loads(_scene_text(collected)), collected


def _scene_text(collected):
    return bridge.scene_toml("ROOM", SCENE_BODY, collected["npc"], collected["gateway"], None,
                             events=collected["event"], markers=collected["marker"])


# --------------------------------------------------------------------------- the reported bug
@pytest.mark.parametrize("reverse", [False, True])
def test_imported_unnamed_gateways_round_trip_intact(reverse):
    field = {"gateway": [dict(g) for g in DALI_EXITS]}
    scene, _ = _blender_round_trip(field, reverse=reverse)
    assert sorted(g["row"] for g in scene["gateway"]) == list(range(8))
    assert all("name" not in g and "to" not in g for g in scene["gateway"])   # the scene stays spatial
    merged = build._merge_scene(field, scene)["gateway"]
    assert merged == DALI_EXITS                         # 8 rows, each with its own to + entrance + zone


def test_a_moved_zone_lands_on_its_own_row():
    # Move ONE of the twin 353 doors in Blender: only that row moves, and every door keeps its target.
    moved = [[-300, 1750], [-100, 1750], [-100, 1900], [-300, 1900]]

    def move_row_3(c):
        next(g for g in c["gateway"] if g.get("row") == 3)["zone"] = moved
    field = {"gateway": [dict(g) for g in DALI_EXITS]}
    scene, _ = _blender_round_trip(field, edit=move_row_3, reverse=True)
    merged = build._merge_scene(field, scene)["gateway"]
    assert [g["to"] for g in merged] == [g["to"] for g in DALI_EXITS]
    assert merged[3]["zone"] == moved and merged[2]["zone"] == TWIN
    # ...and Blender's next Import shows the move on the same marker (the join is the build's own)
    again = bridge.merge_import_entities(field, scene, "gateway")
    assert [g["zone"] for g in again] == [g["zone"] for g in merged] and again[3]["row"] == 3


def test_unnamed_npcs_and_events_are_not_doubled():
    field = {"npc": [{"preset": "vivi", "pos": [0, 400], "dialogue": "hi"},
                     {"name": "Guard", "pos": [200, 400], "dialogue": "Halt."}],
             "event": [{"zone": [[0, 0], [50, 0], [50, 50], [0, 50]], "message": "ding"}],
             "marker": [{"name": "spot", "pos": [5, 5]}]}
    scene, collected = _blender_round_trip(field)
    assert collected["npc"][0] == {"pos": [0, 400], "row": 0}          # no invented "NPC" name
    assert collected["event"][0]["row"] == 0 and "name" not in collected["event"][0]
    merged = build._merge_scene(field, scene)
    assert merged["npc"] == field["npc"] and merged["event"] == field["event"]
    assert merged["marker"] == field["marker"]


def test_a_named_gateway_keeps_its_name_through_export():
    # The add-on's gateway collector once dropped `name`, so even a NAMED door came back as a second one.
    field = {"gateway": [{"name": "door", "to": 100, "entrance": 0}]}
    scene = {"gateway": [{"name": "door", "zone": [[0, 0], [100, 0], [100, 100], [0, 100]]}]}
    out, _ = _blender_round_trip(field, scene)
    assert out["gateway"] == scene["gateway"]
    merged = build._merge_scene(field, out)["gateway"]
    assert merged == [{"name": "door", "to": 100, "entrance": 0, "zone": scene["gateway"][0]["zone"]}]


def test_a_fresh_stub_and_its_scene_agree():
    # No field.toml on disk: Export writes the stub AND the scene. A marker's stale row (from an import
    # whose field.toml was since deleted) must not survive -- the stub's own index is the key.
    gws = [{"to": 200, "entrance": 1, "zone": [[0, 0], [10, 0], [10, 10], [0, 10]], "row": 5},
           {"to": 201, "entrance": 2, "zone": [[20, 0], [30, 0], [30, 10], [20, 10]]},
           {"name": "door", "to": 202, "entrance": 3, "zone": [[40, 0], [50, 0], [50, 10], [40, 10]], "row": 1}]
    keyed = bridge.stub_row_keys(gws)
    assert [g.get("row") for g in keyed] == [0, 1, None]
    meta = {"field_id": 4011, "field_name": "ROOM", "area": 21, "text_block": 4011}
    field = tomllib.loads(bridge.field_logic_stub(meta, gateways=keyed))
    scene = tomllib.loads(bridge.scene_toml("ROOM", SCENE_BODY, gateways=keyed))
    merged = build._merge_scene(field, scene)["gateway"]
    assert [(g["to"], g["entrance"], g["zone"]) for g in merged] == [(g["to"], g["entrance"], g["zone"])
                                                                     for g in gws]
    assert bridge.stub_row_keys([{"name": "spot", "pos": [1, 2], "row": 4}], in_stub=False) == \
        [{"name": "spot", "pos": [1, 2]}]


# --------------------------------------------------------------------------- scenes written before the fix
def test_a_legacy_keyless_scene_pairs_in_order():
    # An add-on before 0.9.32 wrote the imported gateways as zone-only rows with NO key. An untouched round
    # trip keeps the toml's order, so the same count pairs in order -- an already-exported fork builds as-is.
    legacy = {"gateway": [{"zone": g["zone"]} for g in DALI_EXITS]}
    legacy["gateway"][0]["zone"] = [[110, 100], [300, 100], [300, 300], [110, 300]]   # a Blender move
    field = {"gateway": [dict(g) for g in DALI_EXITS]}
    merged = build._merge_scene(field, legacy)["gateway"]
    assert len(merged) == 8 and [g["to"] for g in merged] == [g["to"] for g in DALI_EXITS]
    assert merged[0]["zone"] == legacy["gateway"][0]["zone"]
    # Import Field reads it the same way, so the next export carries row keys for the moved zones too
    out, _ = _blender_round_trip(field, legacy)
    assert build._merge_scene(field, out)["gateway"] == merged


def test_a_legacy_count_mismatch_pairs_nothing():
    # A door deleted in Blender left 7 keyless rows for 8 unnamed field rows. Pairing in order would shift
    # every later door's target by one, silently; instead nothing pairs and the build says so.
    field = {"gateway": [dict(g) for g in DALI_EXITS]}
    legacy = {"gateway": [{"zone": g["zone"]} for g in DALI_EXITS[1:]]}
    merged = build._merge_scene(field, legacy)["gateway"]
    assert merged[:8] == DALI_EXITS and len(merged) == 15
    assert sum("to" not in g for g in merged) == 7


# --------------------------------------------------------------------------- the join rules
def test_join_rules():
    J = build._merge_entities
    base = [{"to": 1}, {"name": "a", "to": 2}, {"to": 3}]
    # row joins by index (named or not), the scene wins per key, and `row` never reaches the merged row
    assert J(base, [{"row": 2, "zone": "z2"}, {"row": 1, "zone": "z1"}]) == \
        [{"to": 1}, {"name": "a", "to": 2, "zone": "z1"}, {"to": 3, "zone": "z2"}]
    # name join is unchanged; a scene-only named row is appended (placed in Blender, no logic yet)
    assert J(base, [{"name": "a", "zone": "za"}, {"name": "b", "pos": [1, 2]}]) == \
        [{"to": 1}, {"name": "a", "to": 2, "zone": "za"}, {"to": 3}, {"name": "b", "pos": [1, 2]}]
    # a row with no field row to join is appended without its key
    assert J(base, [{"row": 9, "zone": "z9"}])[-1] == {"zone": "z9"}
    # once a scene carries ANY row key it is not a legacy scene: a keyless row is a new, unjoined one
    assert J([{"to": 1}, {"to": 3}], [{"row": 0, "zone": "z0"}, {"zone": "new"}]) == \
        [{"to": 1, "zone": "z0"}, {"to": 3}, {"zone": "new"}]
    # an invalid row value is not a key, and it still marks the scene as non-legacy
    assert J([{"to": 1}], [{"row": "x", "zone": "zx"}]) == [{"to": 1}, {"zone": "zx"}]
    assert J([], []) == [] and J(None, None) == []


# --------------------------------------------------------------------------- the real build
def _project(root, field_text, scene_text=None):
    """A buildable fork-shaped project: one floor, a real camera, the field.toml (+ a scene.toml)."""
    root.mkdir()
    verts = [(-500, 0, 0), (500, 0, 0), (500, 0, 2000), (-500, 0, 2000)]
    (root / "walkmesh.bgi").write_bytes(bgi.build(verts, [(0, 1, 2), (0, 2, 3)], floor_ids=[0, 0]).to_bytes())
    eye = (0.0, -3000.0, 3000.0)
    c = bridge.blender_cam_to_ff9(eye, bridge.look_at_blender(eye, (0.0, 0.0, 1000.0)),
                                  bridge.H_to_lens(497, bridge.DEFAULT_SENSOR, 384))
    (root / "camera.bgx").write_text(bgx.build(c, []), encoding="utf-8")
    (root / "room.field.toml").write_text(field_text, encoding="utf-8")
    if scene_text is not None:
        (root / "room.scene.toml").write_text(scene_text, encoding="utf-8")
    return FieldProject.load(root / "room.field.toml")


# `control_direction = 0` is the donor's WASD twist, as `import` records it. Blender's scene [camera] (borrow
# only) replaced the field's wholesale and dropped it, so the round trip shipped a different .eb.
FIELD_TEXT = ('[field]\nid = 4011\nname = "ROOM"\narea = 21\ntext_block = 4011\n\n'
              '[camera]\nborrow = "camera.bgx"\ncontrol_direction = 0\n\n[walkmesh]\nbgi = "walkmesh.bgi"\n\n'
              '[player]\nspawn = [0, 800]\n\n'
              + "\n".join(f"[[gateway]]\nto = {g['to']}\nentrance = {g['entrance']}\nzone = {g['zone']}\n"
                          for g in DALI_EXITS))


def test_an_imported_fork_builds_identically_after_a_blender_round_trip(tmp_path):
    """The reported failure end to end: before the fix this build raised "[[gateway]] needs a 'to'" x8.
    After it, the round trip ships the SAME .eb as the field.toml alone -- no gateway doubled or lost, and the
    camera's control_direction kept."""
    _, collected = _blender_round_trip(tomllib.loads(FIELD_TEXT), reverse=True)

    def ship(name, scene_text):
        out = tmp_path / f"mod_{name}"
        build_mod([_project(tmp_path / name, FIELD_TEXT, scene_text)], out, mod_name="FF9CustomMap")
        return ModLayout(out).eb_path("us", "EVT_ROOM.eb.bytes").read_bytes()

    assert ship("roundtrip", _scene_text(collected)) == ship("cli", None)


def test_the_keyless_scene_a_mismatch_leaves_still_fails_loudly(tmp_path):
    legacy = "\n".join(f"[[gateway]]\nzone = {g['zone']}\n" for g in DALI_EXITS[1:])
    proj = _project(tmp_path / "p", FIELD_TEXT, legacy)
    assert sum("needs a 'to'" in p for p in build.validate(proj)) == 7
    with pytest.raises(BuildError, match="needs a 'to'"):
        build_mod([proj], tmp_path / "mod", mod_name="FF9CustomMap")

