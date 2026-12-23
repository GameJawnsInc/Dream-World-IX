"""The boletta example (a from-scratch creature) stays coherent -- struct-valid, emit-clean, and
wired consistently between its generator scripts and its field.toml. No install needed: the
winding calibration is bypassed with its known fallback (+1)."""
import math
import sys
import tomllib
from pathlib import Path

EXAMPLE = Path(__file__).parents[1] / "examples" / "boletta"
sys.path.insert(0, str(EXAMPLE))

import make_creature  # noqa: E402
import make_creature_anims  # noqa: E402


def test_build_model_struct_is_sane():
    model = make_creature.build_model(wind=1)
    mesh = model["meshes"][0]
    nv = len(mesh["verts"])
    assert nv > 100 and len(mesh["submeshes"][0]["tris"]) > 200
    assert len(mesh["normals"]) == nv == len(mesh["uvs"]) == len(mesh["weights"])
    nbones = len(model["bones"])
    for infl in mesh["weights"]:
        assert 1 <= len(infl) <= 4
        assert all(0 <= b < nbones for b, _ in infl)
        assert abs(sum(w for _, w in infl) - 1.0) < 1e-6
    assert all(0.0 <= u <= 1.0 and 0.0 <= v <= 1.0 for u, v in mesh["uvs"])
    # Y-down space: everything at/above the ground plane, head into negative y
    ys = [v[1] for v in mesh["verts"]]
    assert max(ys) <= 0.0 and min(ys) < -250.0
    assert str(model["geo_id"]) in model["textures"]


def _painted(model, colour):
    """The world-space centres of the triangles whose texture centre has this exact colour."""
    img = model["textures"][str(model["geo_id"])].convert("RGB")
    mesh, out = model["meshes"][0], []
    for tri in mesh["submeshes"][0]["tris"]:
        u, v = (sum(mesh["uvs"][i][k] for i in tri) / 3 for k in (0, 1))
        if img.getpixel((min(255, int(u * 256)), min(255, int((1 - v) * 256)))) == colour:
            out.append(tuple(sum(mesh["verts"][i][k] for i in tri) / 3 for k in range(3)))
    return out


def test_the_front_points_to_minus_z():
    """`face = 0` turns an NPC's -Z side to the camera, so the eyes and the toes belong there."""
    model = make_creature.build_model(wind=1)
    eyes = _painted(model, (42, 30, 28))
    assert eyes and all(z < 0 for _x, _y, z in eyes)
    assert min(x for x, _y, _z in eyes) < 0 < max(x for x, _y, _z in eyes)
    assert dict(make_creature.PREVIEWS)["front"] == 0.0            # the renderer shows -Z at yaw 0
    mesh = model["meshes"][0]
    for bone, side in ((3, 1), (4, -1)):                            # her own left foot is at +X
        foot = [v for v, w in zip(mesh["verts"], mesh["weights"]) if w == [(bone, 1.0)]]
        assert abs(min(v[2] for v in foot)) > max(v[2] for v in foot)
        assert all(v[0] * side > 0 for v in foot)
        rest = model["bones"][bone]["pos"]
        assert rest[0] * side > 0 and rest[2] < 0


def test_the_cap_does_not_hide_her_eyes_from_the_fields_camera():
    """The field looks down at its own pitch, and the cap is twice as wide as the stem: with the face high up
    the player saw a smile and no eyes."""
    doc = tomllib.loads((EXAMPLE / "boletta.field.toml").read_text(encoding="utf-8"))
    down = math.tan(math.radians(doc["camera"]["pitch"]))
    model = make_creature.build_model(wind=1)
    img, verts = model["textures"][str(model["geo_id"])].convert("RGB"), model["meshes"][0]["verts"]
    rim_r = max(math.hypot(x, z) for x, _y, z in verts)
    (rim_y,) = {round(y, 6) for x, y, z in verts if math.hypot(x, z) > rim_r - 0.01}
    seen = {(42, 30, 28): [], (255, 255, 255): []}                            # the eyes, the glints in them
    for col, row in ((c, r) for r in range(138) for c in range(128) if img.getpixel((c, r)) in seen):
        turn = 2.0 * math.pi * (1.0 - ((col + 0.5) / 256 - 0.02) / 0.46)      # the stem's own u and v, backwards
        y = -20.0 - 192.0 * (0.52 - (row + 0.5) / 256) / 0.50
        x, z = 57.0 * math.sin(turn), 57.0 * math.cos(turn)
        shadow = rim_y + (z + math.sqrt(rim_r ** 2 - x ** 2)) * down          # the cap hides the stem above this
        seen[img.getpixel((col, row))].append(y > shadow)
    eyes, glints = seen.values()
    assert glints and all(glints) and all(eyes)                              # a covered top edge reads as a scowl


def test_the_mesh_winds_outward():
    """Every triangle's cross product points out of the part it belongs to, as stock models wind."""
    mesh = make_creature.build_model(wind=1)["meshes"][0]
    checked = 0
    for tri in mesh["submeshes"][0]["tris"]:
        a, b, c = (mesh["verts"][i] for i in tri)
        p, q = [b[k] - a[k] for k in range(3)], [c[k] - a[k] for k in range(3)]
        n = (p[1] * q[2] - p[2] * q[1], p[2] * q[0] - p[0] * q[2], p[0] * q[1] - p[1] * q[0])
        mid = [(a[k] + b[k] + c[k]) / 3 for k in range(3)]
        if a[1] == b[1] == c[1]:                                    # the gills face the ground
            assert n[1] > 0
        elif mesh["weights"][tri[0]][0][0] in (3, 4):               # a foot: away from its own middle
            foot = 46.0 if mesh["weights"][tri[0]][0][0] == 3 else -46.0
            assert n[0] * (mid[0] - foot) + n[1] * (mid[1] + 14.0) + n[2] * (mid[2] + 16.0) > 0
        else:
            assert n[0] * mid[0] + n[2] * mid[2] > 0
        checked += 1
    assert checked > 400


def test_no_triangle_squeezes_the_texture_across_the_seam():
    """The stem's strip wraps once: no single segment may run back through the whole strip. The seam
    is at her back, and the strip reads left to right as you look at her face."""
    mesh = make_creature.build_model(wind=1)["meshes"][0]
    stem = [t for t in mesh["submeshes"][0]["tris"]
            if all(mesh["uvs"][i][0] < 0.5 and mesh["verts"][i][1] <= -20.0
                   and mesh["weights"][i][0][0] in (0, 1) for i in t)]
    assert len(stem) == 4 * 2 * make_creature.SEG
    for t in stem:
        us = [mesh["uvs"][i][0] for i in t]
        assert max(us) - min(us) < 2 * 0.46 / make_creature.SEG
    edges = [mesh["verts"][i] for t in stem for i in t if mesh["uvs"][i][0] in (0.02, 0.48)]
    assert edges and all(abs(x) < 1e-6 and z > 0 for x, _y, z in edges)
    front = [(mesh["verts"][i][0], mesh["uvs"][i][0]) for t in stem for i in t if mesh["verts"][i][2] < -1]
    assert all((x > 1) <= (u > 0.25) and (x < -1) <= (u < 0.25) for x, u in front)


def test_the_cap_is_red_and_closed():
    """The gills have their own patch of the texture (it once bit a cream notch out of the cap's disc),
    and the cap's rim meets the gills, so there is no slit to see through."""
    model = make_creature.build_model(wind=1)
    img, mesh = model["textures"][str(model["geo_id"])].convert("RGB"), model["meshes"][0]
    for deg in range(0, 360, 3):                                    # just inside the cap disc's edge
        r = math.radians(deg)
        px = img.getpixel((int(192 + 58 * math.sin(r)), int(66.5 + 58 * math.cos(r))))
        assert px in ((196, 44, 40), (246, 240, 228)), (deg, px)
    gills = _painted(model, (226, 202, 158))
    assert len(gills) == 2 * make_creature.SEG and len({y for _x, y, _z in gills}) == 1
    rim = max(math.hypot(v[0], v[2]) for v in mesh["verts"])
    at_rim = {(round(v[0], 3), round(v[1], 3), round(v[2], 3)): set() for v in mesh["verts"]
              if math.hypot(v[0], v[2]) > rim - 0.01}
    assert len(at_rim) == make_creature.SEG                         # one shared ring, not two


def test_emit_skinned_fbx_accepts_the_creature():
    from ff9mapkit.models import fbx_skin
    model = make_creature.build_model(wind=1)
    text, meta = fbx_skin.emit_skinned_fbx(model)       # self-validates against the engine tokenizer
    assert meta["euler_max_err"] < 1e-9                 # rest rig is identity rotations
    for b in model["bones"]:
        assert f'"Model::{b["name"]}"' in text
    assert '"Model::Armature"' in text                  # the root-bone NRE guard node


def test_idle_clip_keys_the_full_skeleton_and_loops():
    clip = make_creature_anims.build_idle_clip()
    assert len(clip["bones"]) == len(make_creature.BONES)          # statics fill the unkeyed bones
    assert clip["length"] == 2.0
    for entry in clip["bones"].values():
        assert set(entry) >= {"rot", "pos", "scale"}
        for chan in ("rot", "pos", "scale"):
            first, last = entry[chan][0][1], entry[chan][-1][1]
            assert all(abs(a - b) < 1e-9 for a, b in zip(first, last))   # clean loop


def test_the_field_uses_the_key_step_3_prints_in_a_fresh_folder(tmp_path, capsys):
    assert make_creature_anims.main(["make_creature_anims.py", str(tmp_path)]) == 0
    doc = tomllib.loads((EXAMPLE / "boletta.field.toml").read_text(encoding="utf-8"))
    key = doc["npc"][0]["anims"]["stand"]
    assert f"[[npc]] anims = {{ stand = {key} }}" in capsys.readouterr().out
    page = (EXAMPLE.parents[1] / "docs" / "tutorials" / "12-creature-from-scratch.md").read_text(encoding="utf-8")
    assert f"key {key}\n" in page and f"stand = {key} }}" in page


def test_field_toml_wires_the_same_ids_as_the_scripts():
    doc = tomllib.loads((EXAMPLE / "boletta.field.toml").read_text(encoding="utf-8"))
    (mint,) = doc["mint"]
    assert mint["id"] == make_creature.GEO_ID and mint["name"] == make_creature.GEO_NAME
    assert mint["fbx"] == f"creature/{make_creature.GEO_ID}.fbx"
    (npc,) = doc["npc"]
    assert npc["model"] == make_creature.GEO_ID
    assert npc["speaker"] and npc["dialogue"]
    assert 60_000 <= npc["anims"]["stand"] <= 65_535               # a 16-bit field-band key
    assert (EXAMPLE / "art" / "back.png").is_file() and (EXAMPLE / "art" / "floor.png").is_file()
