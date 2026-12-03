"""R5c's look gates (``gate_look``: G5f / G5g / G5c-b / G5d) on synthetic casts -- no game byte.

A capture is built by the kit's own synthetic builder (``tests/_props_synth``: packets where the plugin's integer GTE
puts each draw's faces), its packets then given textures, colours, blend bits, a DR_TPAGE walk state, a DR_AREA
target and a VRAM log of synthetic pages; the kit places and writes R5b's grey cast (``props.place`` / ``tracks`` /
``attach``). A LOOK cast is then written from a look view by this file's own writer (:func:`write_look`: the format
the design gives -- one PNG per binding, materials keyed with extras, TEXCOORD_0 / COLOR_0 on FIRST-KEY copies), its
images decoded by this file's own Memoria decoder, never the gate's. Every gate part passes on the faithful look
cast, fails on R5b's grey cast, and each must-fail control fails; the CI-ONLY parts (``gate_look.CI_ONLY``) run here
on worlds that give them a population; and the gate's mutants -- copies of ``gate_look.py`` with one rule broken --
each turn their part red. Run apart from the kit's summon tests (they share SCRATCH stagings).

R5c S9, THE FOLD: the kit's own FOLD WORLD (``tests/test_summon_view_look``: a culled bowtie quad the plugin draws
where its first triangle is front and culls where it turns away) written by the KIT (``look.plan`` -> ``props.attach``:
the writer under test is the kit's, as G5h reads it in ``view_gates g5``) -- gate_props' FOLD READING reads its fold
target (0 map failures, the fold split empty), G5h passes and each of its controls fails, the reading's own controls
(the fold triangle single-sided, the target landing elsewhere, the reading switched off) fail G5c-map, and the G5h
mutants turn it red.
"""
from __future__ import annotations

import copy
import functools
import importlib.util
import io
import json
import math
import random
import struct
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("PIL")

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO / "ff9mapkit"))
import ff9mapkit

# study tests silently import the MAIN repo's kit unless pinned (memory: project-ff9-study-scripts-pin-main-repo)
assert Path(ff9mapkit.__file__).resolve().is_relative_to(_REPO), ff9mapkit.__file__

from ff9mapkit.models import _gltf_io
from ff9mapkit.summons import container as EC
from ff9mapkit.summons.view import camera as CAM
from ff9mapkit.summons.view import glb as GLB
from ff9mapkit.summons.view import props as P
from ff9mapkit.summons.view import vram as V
from tests import _props_synth as PS
from tests import test_summon_view_props_identify as TI

_STUDY = Path(__file__).resolve().parent
sys.path.insert(0, str(_STUDY))
import gate_look as GL
import gate_props as GP

from tests import test_summon_view_look as TL                                   # noqa: E402  (THE FOLD WORLD)

#: every CI-ONLY part and control (``gate_look.CI_ONLY`` / ``CI_ONLY_CONTROLS``) -> the test here that runs it with a
#: population (and its must-fail control) -- ``view_gates`` reads this literal and fails a run whose CI-ONLY names it
#: does not hold; ``test_every_ci_only_name_has_a_case_here`` holds each name to a test of this module that asserts it
CI_CASES = {
    "G5g-class.sub": "test_ci_the_sub_law_first_and_after_and_its_swap",
    "G5g-class.sub_swapped": "test_ci_the_sub_law_first_and_after_and_its_swap",
    "G5g-class.vscale_raw": "test_ci_the_raw_half_of_the_scale_and_its_control",
    "G5g-class.vscale_raw_as_mod": "test_ci_the_raw_half_of_the_scale_and_its_control",
    "G5g-class.alpha_cut_005": "test_ci_the_005_cutout_branch_and_its_control",
    "G5g-class.alpha_cut_005_as_0295": "test_ci_the_005_cutout_branch_and_its_control"}

IDENT = PS.IDENT
ROWS = 12
#: a 4bpp page at VRAM (512, 0), abr 0 / abr 1 (the abr bits sit outside the binding: tpage & 0x19F)
TP4, TP4_ABR1 = 0x008, 0x028
#: a 15bpp page at VRAM x 640: past BLUR_X, so GENERATED once the cast's DR_AREA target has ended (raster's rule);
#: and one at x 320, below BLUR_X: the BLUR texture whatever the target
TP15, TP15_BLUR = 0x10A, 0x105
#: two CLUTs on VRAM row 480: x 0 and x 16
CLUT_A, CLUT_B = 480 << 6, (480 << 6) | 1
#: the packets carry a fade on the rows before this one (the anchor's k per node-key; a first packet that is not the
#: stored colour, the G5g-colour first-packet control's case)
FADE_UNTIL, FADE = 6, 0.75


# ================================================================ the synthetic look world
def _strip(count: int, r0: float = 600.0, r1: float = 1200.0):
    """A closed strip of ``count`` FT4 quads round a ring, each SHARING its edge with the next (quad k: inner k,
    outer k, inner k + 1, outer k + 1): 2 x count pool vertices for 4 x count corners -- the shape whose FIRST-KEY
    copies (a per-corner uv) reach the corner total exactly (a FULLY SPLIT plain mesh: THE EVIDENCE READING's case)."""
    verts = []
    for k in range(count):
        a = 2 * math.pi * k / count
        verts += [(round(r0 * math.cos(a)), round(r0 * math.sin(a)), 0),
                  (round(r1 * math.cos(a)), round(r1 * math.sin(a)), 50)]
    n = 2 * count
    return verts, [("FT4", (2 * k, 2 * k + 1, (2 * k + 2) % n, (2 * k + 3) % n), False) for k in range(count)]


def _alternating(faces):
    return [(k, (v[1], v[0], v[3], v[2]) if len(v) == 4 else (v[1], v[0], v[2]), nc) if i % 2 else (k, v, nc)
            for i, (k, v, nc) in enumerate(faces)]


def _front(cam, r9, t, verts, faces):
    scr = P.project(cam, ((*r9, *t),), [0] * len(verts), verts)
    return [i for i, (_k, v, nc) in enumerate(faces) if nc or P._cross([scr[c] for c in v]) > 0]


def _colour(g: int, k: int, j: int = 0) -> tuple:
    """GEOM ``g``'s face ``k`` corner ``j``: the stored colour the container holds (flat faces use corner 0)."""
    return ((37 * k + 11 * j + 60 * g + 40) % 200 + 30, (53 * k + 29 * j + 20) % 180 + 40, (71 * k + 7 * j + 9 * g) % 160 + 60)


def _colour_blob(blob: bytes, bases) -> bytes:
    """The container with each face's stored colour set (:func:`_colour`): a flat face's ``rgb``, a gouraud face's
    colour-pool words, in ``iter_primitives`` order (the gate's face index)."""
    out = bytearray(blob)
    for gi, base in enumerate(bases):
        g = EC.parse_geom(bytes(out), base)
        k = 0
        for m in g.meshes:
            off = g.base + m.p_primitives
            for t, (name, _code, stride, _c, _nv, _nuv, ncol, has_rgb) in enumerate(EC.PRIM_TYPES):
                f = EC.PRIM_FIELDS[name]
                for _ in range(m.counts[t]):
                    if has_rgb:
                        out[off + f["rgb"]:off + f["rgb"] + 3] = bytes(_colour(gi, k))
                    if ncol:
                        for j, o in enumerate(f["col"]):
                            idx = struct.unpack_from("<H", out, off + o)[0]
                            at = g.base + m.p_colors + 4 * idx
                            out[at:at + 3] = bytes(_colour(gi, k, j))
                    k += 1
                    off += stride
    return bytes(out)


def _tex(body: bytes, uvs, clut: int, tpage: int, cols, *, semi=False, raw=False) -> bytes:
    """A packet body given its look: uv per corner with the CLUT / tpage halves, its colour words, its code bits."""
    w = list(struct.unpack(f"<{len(body) // 4}I", body))
    code = body[3] | (2 if semi else 0) | (1 if raw else 0)
    xy = GP.XY[code & 0xFC]
    if code & 4:
        for j, x in enumerate(xy):
            u, v = uvs[j]
            w[x + 1] = u | v << 8 | (clut if j == 0 else tpage if j == 1 else 0) << 16
    if code & 0x10:
        for j, x in enumerate(xy):
            r, gg, b = cols[j]
            w[x - 1] = r | gg << 8 | b << 16
    else:
        r, gg, b = cols[0]
        w[0] = r | gg << 8 | b << 16
    w[0] = (w[0] & 0xFFFFFF) | code << 24
    return struct.pack(f"<{len(w)}I", *w)


def _dr(code: int, *words) -> bytes:
    return struct.pack(f"<{1 + len(words)}I", code << 24, *words)


def _tpage_prim(abr: int) -> bytes:
    """A DR_TPAGE (0xE1): the walk state an untextured semi prim takes its abr from."""
    return struct.pack("<I", 0xE1 << 24 | (abr << 5))


def _area_prim() -> bytes:
    """A DR_AREA (0xE4) beginning a render target (word 1's high half non-zero): raster's ``rt_begin``."""
    return _dr(0xE4, 256 << 16 | 384)


def _area_end() -> bytes:
    """A DR_AREA back to the screen (word 1's high half 0): raster's ``rt_end`` -- from here on (this frame and every
    later one) a 15bpp page past BLUR_X samples the target: GENERATED."""
    return _dr(0xE4, 0)


def _nudged(body: bytes) -> bytes:
    """A packet body with every corner one pixel right (its xy words' x + 1): no longer EXACT at 0 px."""
    w = list(struct.unpack(f"<{len(body) // 4}I", body))
    for x in GP.XY[body[3] & 0xFC]:
        w[x] = (w[x] & 0xFFFF0000) | ((w[x] + 1) & 0xFFFF)
    return struct.pack(f"<{len(w)}I", *w)


def _uv(k: int) -> tuple:
    u, v = 16 * (k % 8), 32 * (k // 8)
    return ((u, v), (u + 15, v), (u, v + 15), (u + 15, v + 15))


def _faded(c: tuple, row: int) -> tuple:
    return tuple(min(255, round(x * FADE)) for x in c) if row < FADE_UNTIL else c


def _world(*, effect: int = 999, sub_modal: bool = False, raw: bool = False, only15: bool = False,
           tied_sub: bool = False, nudge=None, blur: bool = False, inside: bool = False):
    """THE LOOK WORLD: G0 a culled closed strip of 8 FT4 quads (:func:`_strip`, every other turned away) on page TP4 --
    faces 0-3 semi (0, 1 abr 0; 2, 3 abr 1: batched into face 0's mesh, so drawn at 63 against their own 127), 6 and 7
    on CLUT_B, the rest CLUT_A -- G1 a no-cull ring of 6 untextured G4 quads, every other turned away (the game draws
    them anyway: G5c-b's flipped control), semi at the walk state's abr 1, face 0 drawn SUB on rows 3 and 4 (every row
    with ``sub_modal``) -- G2 a no-cull ring of 4 FT3 faces on the 15bpp page TP15 after a DR_AREA target begun and
    ended (raster's ``rt_end``: GENERATED). The packets carry each face's stored colour, faded x 0.75 before row 6.
    VRAM: page A, both CLUTs, and a patch of page A rewritten on row 2 (face 0's texels animate). ``raw``: G0 face 4
    raw. ``only15``: G2 alone. ``tied_sub``: G1 face 1's packet emitted twice on every row, once ADD and once SUB (a
    coincident pair, Ark's kind). ``nudge`` (geom, face): that face's packet one pixel right on every row. ``blur``:
    G2 on TP15_BLUR (page x 320: BLUR). ``inside``: on the first row G2 is drawn INTO the target (between its begin and
    end: raster routes it IMAGE, the target not yet created). -> the capture (its VRAM sha the replay's)."""
    def nud(g, k, body):
        return _nudged(body) if nudge == (g, k) else body
    v0, f0 = _strip(8)
    f0 = _alternating(f0)
    v1, f1 = PS.ring(6, kind="G4", no_cull=True, r0=300, r1=900)
    f1 = _alternating(f1)
    v2, f2 = PS.ring(4, kind="FT3", no_cull=True, r0=1300, r1=1700)
    geoms = [(v2, f2)] if only15 else [(v0, f0), (v1, f1), (v2, f2)]
    w = TI.World(geoms)
    blob = _colour_blob(w.blob, w.bases)
    w.blob = blob
    w.records = [PS.record(blob, b, enc=PS.enc_of(blob, b)) for b in w.bases]
    cams = PS.cams(ROWS)
    lay = {}
    gi15 = 0 if only15 else 2
    for row in range(1, ROWS - 1):
        items = []
        if not only15:
            t0, t1 = (60 * row, 0, 0), (-900, 80 * row, 40)
            front = _front(cams[row], IDENT, t0, v0, f0)
            faces0 = w.faces(0)
            bodies = PS.draw_packets(cams[row], [(IDENT, t0)], v0, [faces0[i] for i in front])
            pk0 = [nud(0, k, _tex(b, _uv(k), CLUT_B if k in (6, 7) else CLUT_A, TP4_ABR1 if k in (2, 3) else TP4,
                                  [_faded(_colour(0, k), row)], semi=k < 4, raw=raw and k == 4))
                   for k, b in zip(front, bodies)]
            items += [{"gap": PS.SEPARATOR}, {"matrix": TI.M(t0), "slots": [(4, 0)]}, {"packets": pk0}]
            bodies = PS.draw_packets(cams[row], [(IDENT, t1)], v1, w.faces(1))
            pk1 = [_tpage_prim(1)]
            for k, b in enumerate(bodies):
                body = nud(1, k, _tex(b, (), 0, 0, [_faded(_colour(1, k, j), row) for j in range(4)], semi=True))
                if k == 0 and (sub_modal or row in (3, 4)):
                    pk1 += [_tpage_prim(2), body, _tpage_prim(1)]
                elif k == 1 and tied_sub:
                    pk1 += [body, _tpage_prim(2), body, _tpage_prim(1)]
                else:
                    pk1.append(body)
            items += [{"gap": PS.SEPARATOR}, {"matrix": TI.M(t1), "slots": [(5, 1)]}, {"packets": pk1}]
        t2 = (40, -60 * row, 20)
        bodies = PS.draw_packets(cams[row], [(IDENT, t2)], v2, w.faces(gi15))
        p15 = [nud(2, k, _tex(b, _uv(k)[:3], 0, TP15_BLUR if blur else TP15, [_faded(_colour(gi15, k), row)]))
               for k, b in enumerate(bodies)]
        pk2 = ([_area_prim()] + p15 + [_area_end()] if inside and row == 1
               else [_area_prim(), _area_end()] + p15)
        items += [{"gap": PS.SEPARATOR}, {"matrix": TI.M(t2), "slots": [(6, gi15)]}, {"packets": pk2}]
        lay[row] = items
    cap = w.cast(lay, n=ROWS, effect=effect)
    _vram(cap)
    return cap


def _page(seed: int, n: int) -> bytes:
    rnd = random.Random(seed)
    return struct.pack(f"<{n}H", *(rnd.randrange(1, 0x10000) for _ in range(n)))


def _clut(seed: int) -> bytes:
    rnd = random.Random(seed)
    return struct.pack("<16H", 0, *(rnd.randrange(1, 0x8000) | (0x8000 if i % 5 == 0 else 0) for i in range(15)))


def _vram(cap) -> None:
    """THE SYNTHETIC VRAM LOG: page A (64 x 64 halfwords at (512, 0)), CLUT A and B on row 480, the 15bpp page's
    corner, and on row 2 a 4 x 16 patch of page A (face 0's texels) -- each as an upload; the capture's sha per row
    set to the replay's (what a real capture's G5b holds)."""
    up = [_page(1, 64 * 64), _clut(2), _clut(3), _page(4, 64 * 16), _page(5, 4 * 16)]
    cap.uploads = up
    cap.vram_ops = [(0, -1, "init", "load", (512, 0, 64, 64, 0, 0), -1, 0),
                    (1, -1, "init", "load", (0, 480, 16, 1, 0, 0), -1, 1),
                    (2, -1, "init", "load", (16, 480, 16, 1, 0, 0), -1, 2),
                    (3, -1, "init", "load", (640, 0, 64, 16, 0, 0), -1, 3),
                    (4, 2, "update", "load", (512, 0, 4, 16, 0, 0), -1, 4)]
    cap.vram_sha = V.replay(cap)


def memoria_decode(mem: bytes, tpage: int, clut: int) -> np.ndarray:
    """THIS FILE'S OWN decode of a 4/8bpp page (the test's truth, never the gate's): Memoria's flat ``(TY + y) * 1024
    + TX + x`` halfword addressing, the CLUT entry's 5-bit channels << 3, alpha 0 only for 0x0000."""
    flat = struct.unpack(f"<{len(mem) // 2}H", mem)
    tx, ty, depth = (tpage & 0xF) * 64, ((tpage >> 4) & 1) * 256, (tpage >> 7) & 3
    cx, cy = (clut & 0x3F) * 16, clut >> 6
    out = np.zeros((256, 256, 4), np.uint8)
    for v in range(256):
        for u in range(256):
            if depth == 0:
                idx = (flat[(ty + v) * 1024 + tx + u // 4] >> (4 * (u & 3))) & 0xF
            else:
                idx = (flat[(ty + v) * 1024 + tx + u // 2] >> (8 * (u & 1))) & 0xFF
            c = flat[cy * 1024 + cx + idx]
            out[v, u] = ((c & 0x1F) << 3, ((c >> 5) & 0x1F) << 3, ((c >> 10) & 0x1F) << 3, 255 if c else 0)
    return out


def _vram_at(cap, row: int) -> bytes:
    got = {}

    def on_row(r, vram):
        if r == row:
            got["mem"] = bytes(vram.mem)
    V.replay(cap, on_row=on_row)
    return got["mem"]


def _written(cap, tmp: Path, name: str = "grey"):
    """R5b's grey cast, written by the kit (``props.attach``), with its sidecar's props block."""
    keys = CAM.camera_track(cap.camera)[0]
    frames = [k.frame for k in keys]
    pl = P.place(cap)
    trs = P.tracks(pl, frames)
    gltf, blob = GLB.cast_document(keys, effect=999, props=functools.partial(P.attach, pl=pl, trs=trs,
                                                                               key_frames=frames))
    path = GLB.write(gltf, blob, tmp / f"{name}.glb")
    side = tmp / f"{name}.view.json"
    block = P.manifest_block(pl, trs, gltf)
    # one draw whose window holds packets but no polygon (as five of the nine do): with_packets > with_polys, so the
    # G5d-b control that writes with_packets in place of with_polys has something to move
    block["draws"]["with_packets"] = block["draws"].get("with_polys", 0) + 1
    side.write_text(json.dumps({"props": block}), encoding="utf-8")
    return pl, path, side


# ---------------------------------------------------------------- this file's own look writer
def write_look(N, view, src: Path, out: Path, pngs: dict) -> Path:
    """A LOOK cast from a look ``view`` (the design's format): R5b's grey glb ``src`` given, per written prop mesh,
    FIRST-KEY copies (a vertex takes the first corner key that uses it; a corner of another key appends a copy at its
    rest position, moving with it in every target), TEXCOORD_0 ((u + 0.5) / 256) and COLOR_0 (bytes / 255, alpha 1)
    on every vertex -- grey and unused ones white at uv 0 -- one primitive per material, one material per face look
    keyed with its extras, one PNG image per binding (``pngs``: this file's own decode), a LINEAR / CLAMP sampler
    appended; the sidecar's props block the view's."""
    from PIL import Image
    g, b = _gltf_io.read_glb(src)
    g = copy.deepcopy(g)
    blob = bytearray(b)

    def add(arr, comp, typ):
        return GP._add_accessor(g, blob, arr, comp, typ)
    tex_of = {}
    if view.images:
        g.setdefault("samplers", []).append({"magFilter": 9729, "minFilter": 9729, "wrapS": 33071, "wrapT": 33071})
        samp = len(g["samplers"]) - 1
        for name, im in view.images.items():
            buf = io.BytesIO()
            Image.fromarray(pngs[name], "RGBA").save(buf, format="PNG")
            data = buf.getvalue()
            blob.extend(b"\x00" * (-len(blob) % 4))
            g["bufferViews"].append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)})
            blob.extend(data)
            g.setdefault("images", []).append({
                "name": name, "bufferView": len(g["bufferViews"]) - 1, "mimeType": "image/png",
                "extras": {"ff9_tpage": f"0x{im.tpage:x}", "ff9_clut": f"0x{im.clut:04x}", "ff9_depth": im.depth,
                           "ff9_frame": im.frame}})
            g.setdefault("textures", []).append({"source": len(g["images"]) - 1, "sampler": samp})
            tex_of[name] = len(g["textures"]) - 1
    mats = {}

    def material(wf, ds) -> int:
        key = (ds, wf.kind, wf.cls, wf.raw, wf.binding, wf.image, wf.sub, wf.route, wf.vscale, wf.alpha_cut)
        if key in mats:
            return mats[key]
        ex = {"ff9_look": 1, "ff9_texture": wf.kind, "ff9_colour_space": "gamma"}
        m = {"name": f"ff9_prop_{len(mats)}", "doubleSided": bool(ds),
             "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.0, "roughnessFactor": 1.0}}
        if wf.kind in GL.LOOK_KINDS:
            tex, blend, alpha = wf.cls
            ex.update(ff9_blend=blend, ff9_alpha=alpha, ff9_textured=tex, ff9_raw=bool(wf.raw), ff9_vscale=wf.vscale,
                      ff9_alpha_cut=wf.alpha_cut, ff9_sub=wf.sub)
            if wf.kind == "vram":
                m["pbrMetallicRoughness"]["baseColorTexture"] = {"index": tex_of[wf.image], "texCoord": 0}
            m["alphaMode"] = "MASK" if (tex and blend == "OPA") else "OPAQUE" if blend == "OPA" else "BLEND"
            if m["alphaMode"] == "MASK":
                m["alphaCutoff"] = 0.5
        else:
            ex.update(ff9_placeholder=True, ff9_route=wf.route)
        m["extras"] = ex
        g["materials"].append(m)
        mats[key] = len(g["materials"]) - 1
        return mats[key]

    for mi, mm in sorted(N.mm_of.items()):
        mesh = N.pw.meshes[mi]
        gm = g["meshes"][mi]
        base = mesh.base
        targets = mesh.targets
        n = len(base)
        orig, keys = list(range(n)), [None] * n
        copies = {}
        tris = []
        for t, tri in enumerate(mesh.tris.tolist()):
            fid = int(mm.tri_face[t])
            wf = view.faces[(mi, fid)]
            k = int(mm.face_k[fid])
            corner_of = {int(mm.corner_vertex[fid, j]): j for j in range(k)}
            uvs = wf.uvf or ((0.5 / 256, 0.5 / 256),) * k
            cols = wf.col or ((255.0,) * 4,) * k
            out_t = []
            for v in tri:
                j = corner_of[v]
                key = (tuple(uvs[j]), tuple(cols[j]))
                if keys[v] is None:
                    keys[v] = key
                    out_t.append(v)
                elif keys[v] == key:
                    out_t.append(v)
                else:
                    if (v, key) not in copies:
                        copies[(v, key)] = len(orig)
                        orig.append(v)
                        keys.append(key)
                    out_t.append(copies[(v, key)])
            tris.append((material(wf, bool(mesh.double_sided[t])), out_t))
        idx = np.array(orig, np.int64)
        white = ((0.5 / 256, 0.5 / 256), (255.0, 255.0, 255.0, 255.0))
        uv = np.array([(k or white)[0] for k in keys], float)
        col = np.array([(k or white)[1] for k in keys], float) / 255.0
        pos = add(base[idx], 5126, "VEC3")
        tgt = [{"POSITION": add(t[idx], 5126, "VEC3")} for t in targets]
        a_uv, a_col = add(uv, 5126, "VEC2"), add(col, 5126, "VEC4")
        prims = []
        for mat in sorted({m for m, _t in tris}):
            ix = np.array([t for m, t in tris if m == mat], np.int64).ravel()
            p = {"attributes": {"POSITION": pos, "TEXCOORD_0": a_uv, "COLOR_0": a_col}, "mode": 4,
                 "material": mat, "indices": GP._add_accessor(g, blob, ix, 5125, "SCALAR")}
            if tgt:
                p["targets"] = tgt
            prims.append(p)
        gm["primitives"] = prims
    g["buffers"] = [{"byteLength": len(blob)}]
    out.parent.mkdir(parents=True, exist_ok=True)
    _gltf_io.write_glb(g, bytes(blob), out)
    side = out.with_name(out.stem + ".view.json")
    side.write_text(json.dumps({"props": view.props}), encoding="utf-8")
    return out


def _pngs(cap, N, view) -> dict:
    """This file's own decode of each image of ``view`` at its frame (the faithful look's PNGs)."""
    out = {}
    for name, im in view.images.items():
        out[name] = memoria_decode(_vram_at(cap, N.rows[N.pw.W.key_of[im.frame]]), im.tpage, im.clut)
    return out


def _look(cap, tmp: Path, *, name="look", fn=None):
    """THE FAITHFUL LOOK CAST: R5b's grey cast written by the kit, THE GATE'S OWN CAST built on it (its sidecar the
    gate's own counts), written to a look glb by :func:`write_look` with this file's PNGs (``fn`` perturbs the view
    first), read back and judged."""
    _pl, grey_glb, grey_side = _written(cap, tmp, "grey")
    N = GL.Native(cap, grey_glb)
    grey = GL.read_view(N, grey_glb, grey_side)
    S = GL.standin(N, grey)
    prod = GL.products(N, S)
    GL.fill_standin_sidecar(N, S, prod)
    if fn is not None:
        S = fn(N, S)
    path = write_look(N, S, grey_glb, tmp / f"{name}.glb", _pngs(cap, N, S))
    N2 = GL.Native(cap, path)
    W2 = GL.read_view(N2, path, path.with_name(path.stem + ".view.json"), grey_side)
    prod2 = GL.products(N2, W2)
    return {"N": N, "grey": grey, "S": S, "path": path, "N2": N2, "W": W2, "prod": prod2, "grey_glb": grey_glb,
            "grey_side": grey_side, "parts": GL.judge(N2, W2, prod2), "controls": GL.controls(N2, W2, prod2)}


@pytest.fixture(scope="module")
def world():
    return _world()


@pytest.fixture(scope="module")
def look(world, tmp_path_factory):
    return _look(world, tmp_path_factory.mktemp("look"))


def _v(parts) -> dict:
    return {k: r["verdict"] for k, r in parts.items()}


# ================================================================ the faithful look cast passes, the grey one fails
def test_the_world_exercises_every_population(look):
    N = look["N2"]
    pop = N.pop
    assert pop["faces"]["none"] == 6 and pop["faces"]["grey15"] == 4 and pop["faces"]["vram"] >= 4
    assert pop["face_draws"]["vram"] > 0 and pop["face_draws"]["none"] > 0 and pop["face_draws"]["grey15"] > 0
    assert N.instrument()["share"] == 1.0 and N.instrument()["nudge"] == 0.0
    assert N.walk.faults == 0
    # the walk saw the batching (own class 127 drawn at 63), the walk state's abr, the off-modal SUB and GENERATED
    drawn = set(N.walk.drawn.values())
    assert (True, "ADD", 63) in drawn and (False, "ADD", 127) in drawn and (False, "SUB", 127) in drawn
    assert any(N.walk.own[p] != d for p, d in N.walk.drawn.items() if p in N.walk.own)
    assert set(N.walk.route.values()) == {"GENERATED"}


def test_a_faithful_look_cast_passes_every_part(look):
    v = _v(look["parts"])
    assert v == {"G5g-bind": "pass", "G5g-uv": "pass", "G5g-class": "pass", "G5g-colour": "pass",
                 "G5g-colour-p": "pass", "G5g-fade": "pass", "G5g-grey": "pass", "G5g-dev": "pass", "G5f": "pass",
                 "G5f-anim": "pass", "G5c-b": "pass", "G5d-a": "pass", "G5d-b": "pass", "G5d-c": "pass",
                 "G5h": "n/a"}, v
    p = look["parts"]
    assert p["G5g-bind"]["rate"] == p["G5g-uv"]["rate"] == 1.0
    assert p["G5g-fade"]["share"] == 1.0 and p["G5g-fade"]["keys"] > p["G5g-fade"]["nodes"] > 0, \
        "THE GATE'S OWN FADE, written into the sidecar, reproduces every faded and unfaded channel"
    assert p["G5f"]["judged"] == 2 and p["G5g-grey"]["b"]["routes"] > 0 and p["G5c-b"]["n"] > 0


def test_the_written_look_reads_back_as_the_view_it_was_written_from(look):
    """read_view's every face equals the view the writer took (its kind, binding, uv, colour, class, extras), and its
    meshes still read plain (THE EVIDENCE READING) with 0 map failures, the copies moving with their vertices."""
    S, W = look["S"], look["W"]
    for mf, wf in S.faces.items():
        got = W.faces[mf]
        assert (got.kind, got.binding, got.cls, got.vscale, got.alpha_cut, got.sub, got.route) == \
            (wf.kind, wf.binding, wf.cls, wf.vscale, wf.alpha_cut, wf.sub, wf.route), mf
        assert GL.face_uv(got) == GL.face_uv(wf) and GL.face_col(got) == GL.face_col(wf), mf
    m = GP.gate_cast(look["N2"].cap, look["path"], None, controls=False)
    assert m["map"]["failures"] == 0 and m["map"]["readings"].get("exploded", 0) == 0
    assert all(m["verdict"][k] for k in ("map", "p", "o")), m["verdict"]
    # G0's strip is written FULLY SPLIT -- its pool, then a FIRST-KEY copy per further corner use: the corner total
    split = [mm for mm in look["N2"].mm_of.values() if len(mm.mesh.base) == mm.geom.n_corners != mm.geom.n_vert]
    assert len(split) == 1 and split[0].reading == "plain"


def test_r5bs_count_shortcut_would_fail_the_fully_split_look_mesh(look, monkeypatch):
    """The control on THE EVIDENCE READING: R5b's reading (the corner total exploded by count) fails the look cast's
    fully split strip in the vertex map; the evidence reading passes it."""
    monkeypatch.setattr(GP, "mesh_reading", _r5b_reading)
    m = GP.gate_cast(look["N2"].cap, look["path"], None, controls=False)
    assert m["map"]["readings"].get("exploded", 0) == 1 and m["map"]["by_kind"].get("exploded_base", 0) > 0
    assert not m["verdict"]["map"]


def test_every_control_fails_on_the_faithful_look_cast(look):
    c = look["controls"]
    assert set(c) >= set(GL.CONTROLS) - set(GL.CI_ONLY_CONTROLS)
    bad = {k: r["verdict"] for k, r in c.items() if r["verdict"] in ("PASSES", "holds")}
    assert not bad, bad
    must = {"instrument.nudge", "G5g-bind.clut_down", "G5g-uv.rotated", "G5g-uv.no_half", "G5g-uv.v_flipped",
            "G5g-class.own_class", "G5g-class.add_opa", "G5g-class.alpha_cut_mask", "G5g-colour.first_packet",
            "G5g-colour.bytes_plus_one", "G5g-colour-p.pool_shift", "G5g-fade.six_earlier", "G5g-fade.k_one",
            "G5g-grey.bound_15bpp",
            "G5g-grey.generated_as_blur", "G5g-dev.zeroed", "G5g-dev.sub_zeroed", "G5f.clut_down", "G5f.page_right",
            "G5f.codec", "G5f.frame_late", "G5f.frame_zero", "G5f-anim.span_short", "G5f-anim.span_undrawn",
            "G5f-anim.changes_plus_one",
            "G5f-anim.frozen_zeroed", "G5f-anim.frozen_all", "G5f-anim.draws_doubled", "G5c-b.flipped", "G5d-a.node_deleted", "G5d-a.identified_plus_one", "G5d-b.with_polys_plus_one",
            "G5d-c.plus_one"}
    assert {k for k, r in c.items() if r["verdict"] == "fails"} >= must, {k: c[k]["verdict"] for k in must}


def test_the_grey_cast_fails_every_look_part_and_passes_g5c_b_and_g5d_a(look):
    N, grey = look["N"], look["grey"]
    parts = GL.judge(N, grey, None)
    ok, off = GL.grey_expect(parts, N.effect, empty_look=False, ins=N.instrument())
    assert ok, (off, _v(parts))
    good, nf, np_ = GL.look_control_verdict(parts, ins=N.instrument())
    assert good, (nf, np_)
    # the populations are native: the grey faces score 0, never n/a
    assert parts["G5g-bind"]["n"] > 0 and parts["G5g-bind"]["hit"] == 0
    assert parts["G5g-class"]["n"] > 0 and parts["G5g-class"]["hit"] == 0


def test_a_written_grey_face_inside_the_look_population_scores_zero(look):
    N, S = look["N"], look["S"]
    mf = next(mf for mf in N.look_mfs(("vram",)))
    n = N.g[mf]["n"]
    G = GL._with_faces(S, lambda f, wf: replace(wf, kind="unbound") if f == mf else wf)
    a, b = GL.part_bind(N, S), GL.part_bind(N, G)
    assert a["n"] == b["n"] and a["hit"] - b["hit"] == n > 0
    assert GL.part_class(N, G)["hit"] == GL.part_class(N, S)["hit"] - n
    assert GL.part_uv(N, G)["n"] == GL.part_uv(N, S)["n"]


def test_an_all_15bpp_native_cast_is_n_a_for_bind_uv_and_class(tmp_path):
    cap = _world(only15=True)
    _pl, glb, side = _written(cap, tmp_path)
    N = GL.Native(cap, glb)
    assert not N.look_mfs() and N.pop["grey_face_draws"] > 0
    grey = GL.read_view(N, glb, side)
    parts = GL.judge(N, grey, None)
    assert parts["G5g-bind"]["verdict"] == parts["G5g-uv"]["verdict"] == parts["G5g-class"]["verdict"] == GL.NA
    # G2 is written no-cull: G5c-b's population (single-sided faces shown back) is EMPTY -- n/a, never a pass (ef429)
    assert parts["G5c-b"]["n"] == 0 and parts["G5c-b"]["verdict"] == GL.NA
    assert GL.grey_expect(parts, N.effect, empty_look=True, ins=N.instrument())[0]
    assert not GL.look_control_verdict(parts, ins=N.instrument())[0]    # ... so LOOK_CONTROL cannot run here
    S = GL.standin(N, grey)
    sp = GL.judge(N, S, None)
    assert sp["G5g-bind"]["verdict"] == GL.NA and sp["G5g-grey"]["verdict"] == GL.PASS
    assert sp["G5f"]["verdict"] == GL.NA                                # no image, never a pass
    assert sp["G5c-b"]["verdict"] == GL.NA


def test_g5c_b_on_an_empty_population_is_n_a_never_a_pass(look):
    """Every primitive written double-sided: no face of G5c-b's population (single-sided, shown back) -- n/a, never a
    pass; grey_expect takes that n/a only where the population IS empty, and LOOK_CONTROL's required PASS fails it."""
    N, W = look["N2"], look["W"]
    all_ds = GL._with_faces(W, lambda mf, wf: replace(wf, ds=True))
    r = GL.part_cb(N, all_ds)
    assert r["n"] == 0 and r["verdict"] == GL.NA
    grey = GL.judge(look["N"], look["grey"], None)
    assert grey["G5c-b"]["verdict"] == GL.PASS and grey["G5c-b"]["n"] > 0
    ins = N.instrument()
    assert GL.grey_expect(dict(grey, **{"G5c-b": r}), N.effect, empty_look=False, ins=ins)[0]
    failed = dict(grey["G5c-b"], verdict=GL.FAIL)
    assert GL.grey_expect(dict(grey, **{"G5c-b": failed}), N.effect, empty_look=False, ins=ins)[1] == ["G5c-b"]
    na_but_populated = dict(grey["G5c-b"], verdict=GL.NA)
    assert "G5c-b" in GL.grey_expect(dict(grey, **{"G5c-b": na_but_populated}), N.effect, empty_look=False,
                                      ins=ins)[1]
    good, _nf, not_passed = GL.look_control_verdict(dict(grey, **{"G5c-b": r}), ins=ins)
    assert not good and not_passed == ["G5c-b"]


def test_look_control_takes_the_first_effect_with_both_populations(tmp_path):
    """view_gates' LOOK_CONTROL: an effect whose look population is empty (ef429), or whose G5c-b population is (ef227),
    is passed over -- the control runs on the next effect, where both can be scored."""
    VG = _view_gates()
    runs = []

    def fake_run(cap, glb, *, mode):
        runs.append((cap, mode))
        n = {"empty_look": 3, "empty_cb": 0, "both": 7}[cap]
        return {"ef": cap, "empty_look": cap == "empty_look", "parts": {"G5c-b": {"n": n}}}
    fake = type("GL", (), {"run": staticmethod(fake_run)})
    glb = tmp_path / "c.glb"
    glb.write_bytes(b"")
    (tmp_path / "c.view.json").write_text(json.dumps({"props": {"version": 1}}), encoding="utf-8")
    p = {"glb": str(glb), "map": {"refused": []}}
    assert VG._look_control(429, p, "empty_look", fake) is None
    assert VG._look_control(227, p, "empty_cb", fake) is None
    assert VG._look_control(38, p, "both", fake)["ef"] == "both"
    assert runs == [("empty_look", "control"), ("empty_cb", "control"), ("both", "control")]
    (tmp_path / "c.view.json").write_text(json.dumps({"props": {"version": 2}}), encoding="utf-8")
    assert VG._look_control(38, p, "both", fake) is None               # a look cast is no grey control
    assert len(runs) == 3


# ================================================================ EXACT: one tolerance, one matcher
def test_a_packet_one_pixel_off_leaves_the_exact_set_and_the_population(look, tmp_path):
    """G1 face 2's packet one pixel right on every row: still a G5c-p candidate (candidacy is the geometry's), but no
    longer EXACT -- gone from the instrument's face-draws, from the gate-exact faces and from the look population."""
    N0 = look["N"]
    cap = _world(nudge=(1, 2))
    Nn = GL.Native(cap, _written(cap, tmp_path)[1])
    mf = next(mf for mf in N0.g if N0.fkey(mf)[2] == 2 and N0.kind_of_mf[mf] == "none")
    assert N0.g[mf]["n"] > 0 and any(r[1] == mf for recs in N0.allx.values() for r in recs)
    assert mf not in Nn.g and mf not in Nn.fd_mf
    assert not any(r[1] == mf for recs in Nn.allx.values() for r in recs)
    assert Nn.stat["cand"] == N0.stat["cand"] and Nn.stat["exact"] == N0.stat["exact"] - N0.g[mf]["n"]
    assert Nn.pop["face_draws"]["none"] == N0.pop["face_draws"]["none"] - N0.g[mf]["n"]


def test_the_nudge_control_matches_through_the_instruments_own_tolerance(look, monkeypatch):
    """The +1 px control goes through the instrument's matcher: at EXACT_TOL 1 the nudged corners match again, the
    control PASSES (bad) -- a drifted tolerance cannot hide behind the floors."""
    assert look["N"].instrument()["nudge_verdict"] == "fails"
    monkeypatch.setattr(GL, "EXACT_TOL", 1)
    ins = GL.Native(look["N"].cap, look["grey_glb"]).instrument()
    assert ins["nudge"] == 1.0 and ins["nudge_verdict"] == "PASSES"


# ================================================================ G5g-grey: (a) gate-exact, (b) the iff and the routes
def test_g5g_grey_a_reads_every_gate_exact_face_never_candidacy(look, monkeypatch):
    """With NO face a G5c-p candidate (the instrument's population empty), a face written unbound that the game drew
    exactly still counts against (a): the gate-exact test, no candidacy. THE GATE'S OWN CAST binds those faces from
    THE GATE-EXACT FALLBACK, so it passes (a) -- and a face single-sided and shown back (an alias) is no sighting."""
    monkeypatch.setattr(GP, "INFORMATIVE", 10 ** 9)
    path = look["path"]
    N = GL.Native(look["N2"].cap, path)
    assert N.stat["cand"] == 0 and not N.g
    W = GL.read_view(N, path, path.with_name(path.stem + ".view.json"), look["grey_side"])
    unb = GL._with_faces(W, lambda mf, wf: replace(wf, kind="unbound"))
    a = GL.part_grey(N, unb)["a"]
    assert a["verdict"] == GL.FAIL and a["drawn"] == len(N.exact_faces(unb)) > 0
    S = GL.standin(N, W)
    assert all(S.faces[mf].kind != "unbound" for mf in N.exact_faces(W))
    sg = GL.part_grey(N, S)
    assert sg["a"]["verdict"] in (GL.PASS, GL.NA) and sg["b"]["verdict"] == GL.PASS
    assert {m["kind"] for m in N.modal_x(W).values()} == {"vram", "none", "grey15"}
    # the alias rule: every face written single-sided sees only its FRONT face-draws (G1's turned-away no-cull faces
    # drop out)
    culled = GL._with_faces(unb, lambda mf, wf: replace(wf, ds=False))
    fronts = {r[1] for recs in N.allx.values() for r in recs if r[3]}
    assert set(N.exact_faces(culled)) == fronts and fronts < set(N.exact_faces(unb))
    assert GL.part_grey(N, culled)["a"]["drawn"] == len(fronts)


def test_g5g_grey_b_a_face_written_15bpp_that_is_not_15bpp_native_fails_the_iff(look):
    """(b)'s IFF alone: a look ``vram`` face written ``15bpp`` (route GENERATED) breaks 15bpp-native <=> written
    15bpp, while every 15bpp face-draw's route still holds."""
    N, W = look["N2"], look["W"]
    mf = next(mf for mf in N.look_mfs(("vram",)))
    v = GL._with_faces(W, lambda f, wf: replace(wf, kind="15bpp", route="GENERATED") if f == mf else wf)
    b = GL.part_grey(N, v)["b"]
    assert b["verdict"] == GL.FAIL and b["iff"] == b["faces"] - 1 and b["routes_hit"] == b["routes"] > 0


def test_a_15bpp_page_below_x_384_routes_blur(tmp_path):
    """raster's rule 1: a 15bpp page below VRAM x 384 is the BLUR texture whatever the target -- the Walk routes G2
    BLUR, THE GATE'S OWN CAST writes ``BLUR``, and the route written GENERATED fails (b)."""
    cap = _world(blur=True)
    _pl, glb, side = _written(cap, tmp_path)
    N = GL.Native(cap, glb)
    assert set(N.walk.route.values()) == {"BLUR"}
    S = GL.standin(N, GL.read_view(N, glb, side))
    assert {wf.route for wf in S.faces.values() if wf.kind == "15bpp"} == {"BLUR"}
    assert GL.part_grey(N, S)["b"]["verdict"] == GL.PASS
    v = GL._with_faces(S, lambda mf, wf: replace(wf, route="GENERATED") if wf.kind == "15bpp" else wf)
    assert GL.part_grey(N, v)["b"]["verdict"] == GL.FAIL


def test_a_15bpp_prim_drawn_into_the_first_target_routes_image_as_raster_renders_it(tmp_path):
    """raster's own route (``Renderer.render`` + ``texture_for``): GENERATED only once an ``rt_end`` has run. On the
    first row G2 is drawn INTO the target, before its end: IMAGE; every later row, after an end: GENERATED. (A rule
    keyed to the target's BEGIN would call the first row GENERATED.)"""
    cap = _world(inside=True)
    N = GL.Native(cap, _written(cap, tmp_path)[1])
    by_row = {}
    for gi, k in N.walk.route.items():
        by_row.setdefault(cap.prims[gi][0], set()).add(k)
    first = min(by_row)
    assert len(by_row) > 1 and by_row[first] == {"IMAGE"}, by_row
    assert all(by_row[r] == {"GENERATED"} for r in by_row if r != first), by_row
    # raster_route's own order: BLUR first (page index < 6), then the target, else IMAGE
    assert [GL.raster_route(x << 16, g, 999) for x, g in ((10, False), (10, True), (5, True), (5, False))] == \
        ["IMAGE", "GENERATED", "BLUR", "BLUR"]


# ================================================================ the natives PINNED to the world's own answer
# THE GATE'S OWN CAST is built from the gate's natives, so a symmetric error on the native side (a uv read (v, u), a
# CLUT read a row off, an own class from the walk state) would pass on it by construction. These pin the gate's reads
# to what :func:`_world` built -- its numbers, never the gate's.
def _packet_reads(M) -> list:
    """``M.packet`` on hand-built bodies in this file's own layout -> one tuple per body (None for no polygon): an
    FT4 semi + raw on an 8bpp page with abr 1, a GT4 on a 15bpp page, an untextured G4, a blur quad, a short body."""
    def word(*rgb):
        return rgb[0] | rgb[1] << 8 | rgb[2] << 16
    ft4 = struct.pack("<9I", 0x2F << 24 | word(10, 20, 30), 0x00050004, 1 | 2 << 8 | 0x7801 << 16, 0x00070006,
                      3 | 4 << 8 | 0x00A5 << 16, 0x00090008, 5 | 6 << 8, 0x000B000A, 7 | 8 << 8)
    gt4 = struct.pack("<12I", 0x3C << 24 | word(1, 2, 3), 0x00050004, 9 | 10 << 8 | 0x7840 << 16, word(4, 5, 6),
                      0x00070006, 11 | 12 << 8 | 0x010A << 16, word(7, 8, 9), 0x00090008, 13 | 14 << 8,
                      word(10, 11, 12), 0x000B000A, 15 | 16 << 8)
    g4 = struct.pack("<8I", 0x38 << 24 | word(21, 22, 23), 0x00050004, word(24, 25, 26), 0x00070006,
                     word(27, 28, 29), 0x00090008, word(30, 31, 32), 0x000B000A)
    blur = struct.pack("<9I", 0x44 << 24, *([0] * 8))
    out = []
    for body in (ft4, gt4, g4, blur, b"\x00\x00"):
        p = M.packet(body)
        out.append(None if p is None else (p.code, p.n, p.textured, p.gouraud, p.semi, p.raw, p.tpage, p.clut,
                                           p.depth, p.binding, p.uv, p.colours))
    return out


#: what those bodies hold: uv = xy + 1 (u the low byte), CLUT the first uv word's high half, tpage the second's, the
#: binding (tpage & 0x19F -- the abr bits outside it -- and the CLUT, 0 at 15bpp), colour = word 0 (flat) or xy - 1
PACKETS = [
    (0x2F, 4, True, False, True, True, 0xA5, 0x7801, 1, (0x85, 0x7801), ((1, 2), (3, 4), (5, 6), (7, 8)),
     ((10, 20, 30),) * 4),
    (0x3C, 4, True, True, False, False, 0x10A, 0x7840, 2, (0x10A, 0), ((9, 10), (11, 12), (13, 14), (15, 16)),
     ((1, 2, 3), (4, 5, 6), (7, 8, 9), (10, 11, 12))),
    (0x38, 4, False, True, False, False, 0, 0, -1, "none", (), ((21, 22, 23), (24, 25, 26), (27, 28, 29),
                                                               (30, 31, 32))),
    None, None]


def test_packet_reads_the_gates_own_layout():
    assert _packet_reads(GL) == PACKETS


def _geom_of(N) -> dict:
    """GEOM base -> its index in :func:`_world` (G0 8 faces, G1 6, G2 4)."""
    return {mm.geom.base: {8: 0, 6: 1, 4: 2}[len(mm.geom.faces)] for mm in N.mm_of.values()}


def _gate_natives(N) -> dict:
    """The gate's own per-face reads: (GEOM, face) -> (modal binding, modal uv, stored colour per corner)."""
    gi = _geom_of(N)
    return {(gi[b], fid): (m["binding"], m["uv"], N.stored(b, fid)) for (b, _e, fid), m in N.modal.items()}


def _want_natives() -> dict:
    """THE WORLD'S OWN ANSWER (:func:`_world`, never the gate): every face the cams show -- G0's even faces (the odd
    ones turned away and culled), on TP4 (abr bits outside the binding) with CLUT_B on face 6 and CLUT_A else, uv
    ``_uv(k)``; G1's six untextured; G2's four on TP15 (15bpp: no CLUT), uv ``_uv(k)[:3]`` -- and each face's stored
    colour (:func:`_colour`: a flat face's one colour at every corner, G1's gouraud pool per corner)."""
    out = {}
    for k in (0, 2, 4, 6):
        out[(0, k)] = ((TP4 & 0x19F, CLUT_B if k in (6, 7) else CLUT_A), _uv(k), (_colour(0, k),) * 4)
    for k in range(6):
        out[(1, k)] = ("none", None, tuple(_colour(1, k, j) for j in range(4)))
    for k in range(4):
        out[(2, k)] = ((TP15 & 0x19F, 0), _uv(k)[:3], (_colour(2, k),) * 3)
    return out


def _gate_own(N) -> Counter:
    """The Walk's OWN class per (GEOM, face) over the instrument's face-draws -> Counter of (GEOM, face, own class)."""
    gi = _geom_of(N)
    out = Counter()
    for mf, S in zip(N.fd_mf, N.fd_S):
        b, _e, fid = N.fkey(mf)
        for p in S:
            out[(gi[b], fid, N.walk.own.get(p))] += 1
    return out


def _want_own() -> Counter:
    """Each face-draw's OWN class from how the world drew it: G0 faces 0 / 2 their tpage's abr (0 -> ADD 63, 1 -> ADD
    127, whatever the DR_TPAGE walk state), 4 / 6 opaque; G1 untextured semi at the walk state's abr 1 (ADD 127) but
    face 0 on rows 3 and 4 (abr 2: SUB 127); G2 opaque. Rows 1-10, one face-draw each."""
    rows = ROWS - 2
    out = Counter({(0, 0, (True, "ADD", 63)): rows, (0, 2, (True, "ADD", 127)): rows,
                   (0, 4, (True, "OPA", 128)): rows, (0, 6, (True, "OPA", 128)): rows,
                   (1, 0, (False, "ADD", 127)): rows - 2, (1, 0, (False, "SUB", 127)): 2})
    for k in range(1, 6):
        out[(1, k, (False, "ADD", 127))] = rows
    for k in range(4):
        out[(2, k, (True, "OPA", 128))] = rows
    return out


def test_the_gates_natives_are_the_worlds(look):
    """The gate's modal binding, uv and stored colour per face, and each face-draw's OWN class, equal what the world
    built -- so THE GATE'S OWN CAST cannot hide a native read that is wrong both ways."""
    N = look["N"]
    assert _gate_natives(N) == _want_natives()
    assert _gate_own(N) == _want_own()


def _anim(M, N, view, prod) -> dict:
    return {im.binding: M.anim_numbers(N, im, prod[name], view) for name, im in view.images.items()}


def _want_anim() -> dict:
    """G5f-anim's gate numbers from the world: frames are rows + 1, rows 1-10 drawn, every image framed on row 1 (its
    first key, before the row-2 patch). CLUT_A's image is worn by G0 faces 0 / 2 / 4 (30 face-draws); the patch on row
    2 rewrites face 0's uv box alone -- 1 change, 2 versions, and face 0's 9 later face-draws no longer the image
    (frozen 9). CLUT_B's (face 6, 10 face-draws) never changes."""
    rows = ROWS - 2
    span = [2, rows + 1]
    return {(TP4, CLUT_A): {"gate_span": span, "changes": 1, "versions": 2, "fd": 3 * rows, "frozen": rows - 1},
            (TP4, CLUT_B): {"gate_span": span, "changes": 0, "versions": 1, "fd": rows, "frozen": 0}}


def test_g5f_anims_gate_numbers_are_the_worlds(look):
    assert _anim(GL, look["N2"], look["W"], look["prod"]) == _want_anim()


def _anim_off(M, N, view, prod) -> dict:
    """G5f-anim with the sidecar's versions, frozen or changes off by one -> each verdict (each must FAIL)."""
    out = {}
    name = next(n for n, im in view.images.items() if im.binding == (TP4, CLUT_A))
    for key in ("versions", "frozen", "changes"):
        lk = json.loads(json.dumps(view.look))
        lk["images"][name][key] += 1 if key != "frozen" else -lk["images"][name][key]
        out[key] = M.part_anim(N, replace(view, props=dict(view.props, look=lk)), prod)["verdict"]
    return out


def test_g5f_anim_fails_a_sidecar_whose_versions_frozen_or_changes_are_off(look):
    assert _anim_off(GL, look["N2"], look["W"], look["prod"]) == {"versions": GL.FAIL, "frozen": GL.FAIL,
                                                                  "changes": GL.FAIL}


def _anim_blind(M, look) -> dict:
    """G5f-anim on CLUT_A's image (the sidecar's 30 face-draws, 9 frozen; the gate sees all 30, its NATIVE CEILING 30):
    the gate's instrument BLIND to 10 of them (its own products lowered: 10 unfrozen, or 9 frozen among them), a
    frozen count past every blind one, under the gate's own, fewer face-draws than the gate sees, and -- the R5c review
    -- more face-draws than the ceiling (10 more, or every one counted twice) -> each verdict."""
    N, view, prod = look["N2"], look["W"], look["prod"]
    name = next(n for n, im in view.images.items() if im.binding == (TP4, CLUT_A))

    def verdict(dfd, dfz, gate_fd=0, gate_fz=0, twice=False):
        lk = json.loads(json.dumps(view.look))
        e = lk["images"][name]
        e["face_draws"] += dfd
        e["frozen"] += dfz
        if twice:
            e["face_draws"], e["frozen"] = 2 * e["face_draws"], 2 * e["frozen"]
        pr = dict(prod, **{name: dict(prod[name], fd=prod[name]["fd"] + gate_fd,
                                      frozen=prod[name]["frozen"] + gate_fz)})
        return M.part_anim(N, replace(view, props=dict(view.props, look=lk)), pr)["verdict"]
    return {"blind_unfrozen": verdict(0, 0, gate_fd=-10), "blind_frozen": verdict(0, 0, gate_fd=-10, gate_fz=-9),
            "past_blind": verdict(0, 2, gate_fd=-10, gate_fz=-9), "under_gate": verdict(0, -1),
            "fewer_draws": verdict(-10, 0), "over_ceiling": verdict(10, 0), "doubled": verdict(0, 0, twice=True)}


def test_g5f_anim_the_blind_interval(look):
    """THE BLIND INTERVAL (R5c S5): face-draws the writer sees that the gate cannot pass whether frozen or not; a frozen
    count past them, under the gate's own, or a population smaller than the gate's fails. The 1 pp share rule it
    replaced failed the first (9 / 40 against 9 / 30: 7.5 pp), as it failed Ark's writer at S4."""
    assert _anim_blind(GL, look) == {"blind_unfrozen": GL.PASS, "blind_frozen": GL.PASS, "past_blind": GL.FAIL,
                                     "under_gate": GL.FAIL, "fewer_draws": GL.FAIL, "over_ceiling": GL.FAIL,
                                     "doubled": GL.FAIL}
    assert abs(9 / 40 - 9 / 30) > GL.FROZEN_TOL, "the share rule would have failed the blind writer"
    r = GL.blind_interval(30, 9, 40, 9)
    assert r["ok"] and r["blind"] == 10 and r["range"] == (8.6, 19.4)
    assert GL.blind_interval(30, 9, 30, 9)["range"] == (8.7, 9.3), "equal populations: the 1 pp share rule"
    # the R5c review: the upper end is NATIVE -- the ceiling bounds the face-draws, and the blind ones by it
    assert GL.blind_interval(30, 9, 40, 9, ceiling=40)["ok"] and not GL.blind_interval(30, 9, 41, 9, ceiling=40)["ok"]
    assert GL.blind_interval(30, 9, 60, 18)["ok"], "without a ceiling a doubled count passed (the review's case)"
    assert not GL.blind_interval(30, 9, 60, 18, ceiling=35)["ok"]
    N, view = look["N2"], look["W"]
    for name, im in view.images.items():
        e = view.look["images"][name]
        assert e["face_draws"] <= GL.fd_ceiling(N, im, e.get("span")), (name, "the faithful writer within it")


def _frozen_ctl(N, view, prod, *, gate=None, side=None) -> dict:
    """G5f-anim's frozen controls with the GATE's own frozen counts set by ``gate(p)`` and / or the sidecar's by
    ``side(entry)`` -> {control: verdict}."""
    if gate is not None:
        prod = {n: (dict(q, frozen=gate(q)) if isinstance(q, dict) else q) for n, q in prod.items()}
    if side is not None:
        lk = json.loads(json.dumps(view.look))
        for e in lk["images"].values():
            e["frozen"] = side(e)
        view = replace(view, props=dict(view.props, look=lk))
    c = GL.controls(N, view, prod)
    return {k: c["G5f-anim." + k]["verdict"] for k in ("frozen_zeroed", "frozen_all")}


def test_the_frozen_controls_are_n_a_natively_where_they_move_nothing(look):
    """G5f-anim's frozen controls are n/a NATIVELY -- where the GATE's own frozen count leaves nothing to move past THE
    BLIND INTERVAL's slack: none frozen (ef261: 0 of 2,689) or every face-draw -- read off the gate's products, never
    the sidecar's numbers: a sidecar that writes 0 (or all) where the gate counts 9 of 30 frozen still FAILS both."""
    N, view, prod = look["N2"], look["W"], look["prod"]
    assert _frozen_ctl(N, view, prod) == {"frozen_zeroed": "fails", "frozen_all": "fails"}
    assert _frozen_ctl(N, view, prod, gate=lambda q: 0) == {"frozen_zeroed": GL.NA, "frozen_all": "fails"}
    assert _frozen_ctl(N, view, prod, gate=lambda q: q["fd"]) == {"frozen_zeroed": "fails", "frozen_all": GL.NA}
    for side in (lambda e: 0, lambda e: e["face_draws"]):
        assert _frozen_ctl(N, view, prod, side=side) == {"frozen_zeroed": "fails", "frozen_all": "fails"}, \
            "never n/a from the sidecar's own numbers"


def _drawn_end(M, look) -> dict:
    """THE DRAWN-END RULE on CLUT_A's image (drawn on rows 1-10: frames 2-11 of 12) -> each case's verdict: the faithful
    span; its end stretched to frame 12 (row 11 draws nothing) or its start to frame 1 (row 0); and the rule alone on a
    gate span narrowed to [2, 6] (the writer's end 11 past it on a row that draws the page: allowed)."""
    N, view, prod = look["N2"], look["W"], look["prod"]
    name, im = next((n, im) for n, im in view.images.items() if im.binding == (TP4, CLUT_A))

    def verdict(span):
        lk = json.loads(json.dumps(view.look))
        lk["images"][name]["span"] = span
        r = M.part_anim(N, replace(view, props=dict(view.props, look=lk)), prod)["images"][name]
        return r["verdict"], r.get("undrawn_ends")
    return {"faithful": verdict([2, 11]), "end_undrawn": verdict([2, 12]), "start_undrawn": verdict([1, 11]),
            "past_gate_drawn": M.undrawn_ends(N, im, [2, 11], [2, 6]),
            "past_gate_undrawn": M.undrawn_ends(N, im, [2, 12], [2, 6])}


def test_g5f_anim_the_drawn_end_rule(look):
    """THE DRAWN-END RULE (R5c S5's review): a declared span's end past the gate's own lies on a key whose row draws
    the page, whatever the instrument sees there -- a span stretched to a row that draws no packet of it FAILS though
    it covers the gate's span and its counts sit in THE BLIND INTERVAL (the binding-blind writer's ef211 case)."""
    assert _drawn_end(GL, look) == {"faithful": (GL.PASS, []), "end_undrawn": (GL.FAIL, [12]),
                                    "start_undrawn": (GL.FAIL, [1]), "past_gate_drawn": [],
                                    "past_gate_undrawn": [12]}
    assert look["controls"]["G5f-anim.span_undrawn"]["verdict"] == "fails"


def test_g5d_b_fails_a_no_look_sidecar_that_is_no_r5b_block(look, tmp_path):
    """G5d-b carries the look sidecar's draws from R5b's v1 block: pointed at the look cast's own sidecar (props
    version 2, with its look: its draws equal by construction) it FAILS, never passes trivially; a v1 block holding a
    look FAILS too; the grey cast's v1 sidecar is the carry."""
    N, path = look["N2"], look["path"]
    side = path.with_name(path.stem + ".view.json")
    own = GL.read_view(N, path, side, side)
    assert own.no_look_draws == (own.props or {}).get("draws") and GL.part_db(N, own)["verdict"] == GL.FAIL
    assert "props version 2" in GL.part_db(N, own)["why"]
    doc = json.loads(Path(look["grey_side"]).read_text(encoding="utf-8"))
    doc["props"]["look"] = {}
    v1_look = tmp_path / "v1_look.view.json"
    v1_look.write_text(json.dumps(doc), encoding="utf-8")
    assert GL.part_db(N, GL.read_view(N, path, side, v1_look))["verdict"] == GL.FAIL
    assert GL.part_db(N, look["W"])["verdict"] == GL.PASS


def _corner_colours(M, look) -> list:
    """G5g-colour with ONE corner of a gouraud face's COLOR_0 one byte off, each corner in turn -> the verdicts."""
    N, W = look["N2"], look["W"]
    mf = next(mf for mf in N.look_mfs(("none",)))
    out = []
    for j in range(N.corners(mf)):
        v = GL._with_faces(W, lambda f, wf, j=j: replace(wf, col=tuple(((c[0] + 1,) + tuple(c[1:])) if i == j else c
                                                                       for i, c in enumerate(wf.col)))
                           if f == mf else wf)
        out.append(M.part_colour(N, v)["verdict"])
    return out


def test_g5g_colour_compares_every_corner(look):
    assert _corner_colours(GL, look) == [GL.FAIL] * 4


# ================================================================ THE INSTRUMENT judges the gate: every verdict takes it
def test_the_instrument_under_its_pin_fails_every_verdict(look, monkeypatch):
    """The exact share under its pin (G1 2.0: pin 1.99, out of reach): every mode's cast FAILS -- the look cast, the
    LOOK_CONTROL grey cast and S1's grey + own cast -- however its parts read, and view_gates counts it a failure
    (exit 1), never n/a. A drifted instrument only shrinks the populations, so nothing else would notice."""
    VG = _view_gates()
    cap = look["N2"].cap
    monkeypatch.setitem(GL.INSTRUMENT_G1, cap.effect, 2.0)
    side = look["path"].with_name(look["path"].stem + ".view.json")
    runs = {"look": GL.run(cap, look["path"], sidecar=side, no_look_sidecar=look["grey_side"], mode="look"),
            "control": GL.run(cap, look["grey_glb"], mode="control"),
            "grey": GL.run(cap, look["grey_glb"], mode="grey")}
    for mode, r in runs.items():
        assert r["instrument"]["verdict"] == GL.FAIL and r["instrument"]["share"] == 1.0, mode
        assert r["gate"] == {"ok": False, "na": False, "problems": ["instrument"], "parts_ok": True}, (mode, r["gate"])
        assert r["passed"] is False and VG._look_verdict(r) == (False, False), mode
    assert runs["look"]["failed"] == ["instrument"] and runs["control"]["not_passed"] == ["instrument"]
    assert runs["grey"]["grey_off"] == ["instrument"] and runs["grey"]["standin_failed"] == ["instrument"]


def test_a_loose_tolerance_fails_the_gate_by_its_nudge(look, monkeypatch):
    """EXACT_TOL 1: the share still 100%, but the +1 px control now matches -- the gate drifted, LOOK_CONTROL fails."""
    monkeypatch.setattr(GL, "EXACT_TOL", 1)
    r = GL.run(look["N2"].cap, look["grey_glb"], mode="control")
    assert r["instrument"]["verdict"] == GL.PASS and r["instrument"]["nudge_verdict"] == "PASSES"
    assert r["gate"]["problems"] == ["instrument.nudge"] and not r["passed"] and "instrument.nudge" in r["not_passed"]


def test_an_instrument_without_a_candidate_leaves_the_cast_n_a(look, monkeypatch):
    """No G5c-p candidate (``INFORMATIVE`` out of reach): the instrument n/a, the cast n/a -- never a pass (view_gates:
    n/a, exit 2, where its parts hold)."""
    VG = _view_gates()
    monkeypatch.setattr(GP, "INFORMATIVE", 10 ** 9)
    side = look["path"].with_name(look["path"].stem + ".view.json")
    r = GL.run(look["N2"].cap, look["path"], sidecar=side, no_look_sidecar=look["grey_side"], mode="look")
    assert r["instrument"]["verdict"] == GL.NA and r["gate"]["na"] and r["gate"]["problems"] == [GL.INSTRUMENT_NA]
    assert r["passed"] is False and GL.INSTRUMENT_NA in r["failed"]
    assert VG._look_verdict(r) == (r["gate"]["parts_ok"], True)
    assert GL.gate_problems({"verdict": GL.PASS, "nudge_verdict": "fails"}) == []


# ================================================================ G5g-grey (b): a fallback face's routes
def test_g5g_grey_b_checks_a_fallback_faces_gate_exact_routes(look, monkeypatch):
    """No face a G5c-p candidate: every 15bpp face is 15bpp-native through THE GATE-EXACT FALLBACK, and its gate-exact
    face-draws' routes are checked against its written route -- G2's 40 GENERATED; written BLUR, (b) fails (read
    from the instrument's face-draws alone it would check none and pass on the iff)."""
    monkeypatch.setattr(GP, "INFORMATIVE", 10 ** 9)
    path = look["path"]
    N = GL.Native(look["N2"].cap, path)
    assert not N.g
    W = GL.read_view(N, path, path.with_name(path.stem + ".view.json"), look["grey_side"])
    b = GL.part_grey(N, W)["b"]
    rows = ROWS - 2
    assert b["verdict"] == GL.PASS and b["routes"] == b["routes_fallback"] == b["routes_hit"] == 4 * rows
    assert b["kinds"] == {"GENERATED": 4 * rows}
    v = GL._with_faces(W, lambda mf, wf: replace(wf, route="BLUR") if wf.kind == "15bpp" else wf)
    assert GL.part_grey(N, v)["b"]["verdict"] == GL.FAIL


# ================================================================ G5c-b: the divergent faces set aside, reported
def _cb_with_a_flip(M, look) -> tuple:
    """G5c-b with a FLIP back face the game drew exactly (no other written face explains its packet) inserted ->
    (its result, the result without it)."""
    N, W = look["N2"], look["W"]
    base = M.part_cb(N, W)
    mf, nki, _p, _d, _w = next(b for b in N.back if W.faces[b[0]].ds is False and not b[4])
    N.back.insert(0, (mf, nki, ((10 ** 9, ()),), math.inf, "flip"))
    try:
        return M.part_cb(N, W), base
    finally:
        N.back.pop(0)


def test_g5c_b_sets_a_flip_aside_and_reports_it(look, monkeypatch):
    """A FLIP (the integer winding turned: front to the game) is no back face the writer wound wrong: set aside, its
    would-be hit reported, never scored. With the filter off (``C_B_DIV_MAX`` inf) it would count as a hit."""
    r, base = _cb_with_a_flip(GL, look)
    assert base["set_aside"] == {} and base["n"] > 0
    assert (r["n"], r["hit"]) == (base["n"], base["hit"]) and r["set_aside"] == {"flip": {"faces": 1, "hits": 1}}
    monkeypatch.setattr(GL, "C_B_DIV_MAX", math.inf)
    r, base = _cb_with_a_flip(GL, look)
    assert (r["n"], r["hit"]) == (base["n"] + 1, base["hit"] + 1)


# ================================================================ the anchor: the face-draw's FIRST packet
def test_the_anchor_reads_each_face_draws_first_packet():
    """Two face-draws on one node-key, both faces written W: the first's packets (capture order) are W then W / 2, the
    second's W. The anchor reads each face-draw's FIRST packet: k = 1, every channel hits. Reading the last packet would
    put k between 0.5 and 1 and miss them all."""
    from types import SimpleNamespace
    wc = ((200, 120, 80),) * 4
    half = tuple(tuple(c // 2 for c in x) for x in wc)
    pks = {1: SimpleNamespace(colours=wc), 2: SimpleNamespace(colours=half), 3: SimpleNamespace(colours=wc)}
    N = SimpleNamespace(fd_nk=[0, 0], fd_mf=[("a", 0), ("a", 1)], fd_S=[(1, 2), (3,)],
                        kind_of_mf={("a", 0): "vram", ("a", 1): "vram"}, pk=pks.get)
    a = GL.anchor(N, lambda mf: wc)
    assert a["share"] == 1.0 and a["n"] == 24


# ================================================================ each part's must-fail mutations of the written look
@pytest.mark.parametrize("what, part", [
    ("binding", "G5g-bind"), ("uv", "G5g-uv"), ("class", "G5g-class"), ("colour", "G5g-colour"),
    ("vscale", "G5g-class"), ("alpha_cut", "G5g-class"), ("unbound_drawn", "G5g-grey"), ("route", "G5g-grey")])
def test_each_wrong_written_value_fails_its_part(look, what, part):
    N, W = look["N2"], look["W"]
    look_mf = next(mf for mf in N.look_mfs(("vram",)))
    fns = {
        "binding": lambda mf, wf: replace(wf, binding=(wf.binding[0], wf.binding[1] ^ 0x3)) if wf.kind == "vram" else wf,
        "uv": lambda mf, wf: replace(wf, uvf=tuple((s + 1 / 256, t) for s, t in wf.uvf)) if wf.kind == "vram" else wf,
        "class": lambda mf, wf: replace(wf, cls=(wf.cls[0], wf.cls[1], 31)) if wf.cls else wf,
        "colour": lambda mf, wf: replace(wf, col=((wf.col[0][0] + 1,) + tuple(wf.col[0][1:]),) + wf.col[1:])
        if mf == look_mf else wf,
        "vscale": lambda mf, wf: replace(wf, vscale=wf.vscale * 0.9) if wf.vscale else wf,
        "alpha_cut": lambda mf, wf: replace(wf, alpha_cut=0.05) if wf.alpha_cut else wf,
        "unbound_drawn": lambda mf, wf: replace(wf, kind="unbound") if mf in set(N.look_mfs()) else wf,
        "route": lambda mf, wf: replace(wf, route="VRAM") if wf.kind == "15bpp" else wf}
    v = GL._with_faces(W, fns[what])
    assert GL.judge(N, v, look["prod"])[part]["verdict"] == GL.FAIL


def test_g5g_dev_and_g5d_c_read_the_sidecar_never_under_disclosing(look):
    N, W = look["N2"], look["W"]
    gate = GL.gate_dev(N, W)
    assert gate["class"] > 0 and gate["sub"] > 0          # the batched faces and the off-modal SUB face-draws
    lk = json.loads(json.dumps(W.look))
    lk["face_draws"]["off_modal"]["class"] -= 1
    assert GL.part_dev(N, replace(W, props=dict(W.props, look=lk)))["verdict"] == GL.FAIL
    lk = json.loads(json.dumps(W.look))
    lk["face_draws"]["off_modal"]["class"] += 5                       # over-disclosing is no failure
    assert GL.part_dev(N, replace(W, props=dict(W.props, look=lk)))["verdict"] == GL.PASS
    assert GL.part_dev(N, replace(W, props={k: v for k, v in W.props.items() if k != "look"}))["verdict"] == GL.FAIL
    assert GL.part_lacking(N, replace(W, props={k: v for k, v in W.props.items() if k != "look"}))["verdict"] == GL.FAIL


# ================================================================ the anchor
def test_the_anchor_finds_each_node_keys_fade_and_its_pool_shift_falls(look, monkeypatch):
    N, W = look["N2"], look["W"]
    a = GL.part_colour_p(N, W)
    assert a["share"] == 1.0 and a["node_keys"] > 0                  # k per node-key: 1, then 0.75 from row 6
    monkeypatch.setitem(GL.ANCHOR_SHARE, N.effect, a["share"])
    c = GL.controls(N, W, look["prod"])["G5g-colour-p.pool_shift"]
    assert c["verdict"] == "fails" and c["share"] <= GL.anchor_pin(N.effect) - GL.ANCHOR_CTL_DROP
    # k must be per NODE-KEY: the same instrument with every face-draw on one node-key (one k for the whole cast)
    # cannot meet both the faded and the unfaded rows
    saved = N.fd_nk
    N.fd_nk = [0] * len(saved)
    try:
        whole = GL.anchor(N, lambda mf: GL.face_col(W.faces[mf]))
    finally:
        N.fd_nk = saved
    assert whole["share"] < 0.9 * a["share"], whole


# ================================================================ [S8] G5g-fade
def test_fade_k_reads_the_runs_as_constant_keys():
    """A node's k at a key as the viewer evaluates CONSTANT keys: the last run at or before it, the first run's before
    it (constant extrapolation), 1 without runs; the sidecar's node names read with the view-only mark off."""
    runs = [(5, 750), (9, 1000), (12, 400)]
    assert [GL.fade_k(runs, f) for f in (1, 5, 8, 9, 11, 12, 30)] == [0.75, 0.75, 0.75, 1.0, 1.0, 0.4, 0.4]
    assert GL.fade_k([], 7) == GL.fade_k(None, 7) == 1.0
    from ff9mapkit.models.gltf import VIEW_NAME_MARK
    v = GL.View(faces={}, images={}, props={"look": {"fade": {"ff9_prop_00010_00" + VIEW_NAME_MARK: [[9, 1000],
                                                                                                     [5, 750]]}}},
                nodes=[])
    assert GL.fade_runs(v) == {"ff9_prop_00010_00": [(5, 750), (9, 1000)]}
    assert GL.fade_runs(replace(v, props={"look": {}})) == {}


def _no_fade(W):
    return replace(W, props=dict(W.props, look={k: v for k, v in W.look.items() if k != "fade"}))


def _late_fade(N, W):
    """The view's fade runs each one key late (the last key's run dropped)."""
    nxt = {f: g for f, g in zip(N.frames, N.frames[1:])}
    lk = json.loads(json.dumps(W.look))
    lk["fade"] = {n: [[nxt[f], p] for f, p in runs if f in nxt] for n, runs in lk["fade"].items()}
    return replace(W, props=dict(W.props, look=lk))


def test_g5g_fade_reads_the_sidecars_k_and_its_controls_fail(look):
    """The written look carries THE GATE'S OWN FADE (k 0.75 on rows 1-5, 1 from row 6): G5g-fade reads the SIDECAR's
    k -- a look without it, or with its runs one key late, fails or falls -- and both controls are exercised and
    fail (each moves at least FADE_CAPACITY of the face-draws)."""
    N, W = look["N2"], look["W"]
    c = look["controls"]
    assert c["G5g-fade.six_earlier"]["verdict"] == c["G5g-fade.k_one"]["verdict"] == "fails", c
    assert min(c["G5g-fade.six_earlier"]["capacity"], c["G5g-fade.k_one"]["capacity"]) >= GL.FADE_CAPACITY
    assert c["G5g-fade.six_earlier"]["share"] <= GL.anchor_pin(N.effect) - GL.FADE_CTL_DROP
    assert GL.part_fade(N, _no_fade(W))["verdict"] == GL.FAIL, "k 1 on every key: the faded rows miss"
    late = GL.part_fade(N, _late_fade(N, W))
    assert late["share"] < 1.0 and late["keys"] == GL.part_fade(N, W)["keys"]


def test_the_six_keys_earlier_control_holds_between_the_pin_and_its_margin(look, monkeypatch):
    """The six-keys-earlier control is RUN-LEVEL (S8, measured: ef251's sparse fade falls 9.52 pp under its pin): under
    the pin but not FADE_CTL_DROP under it, it HOLDS (reported; the run must show it fail on another effect); at or
    over the pin it PASSES (the effect fails); k = 1 keeps the per-effect bar alone."""
    N, W = look["N2"], look["W"]
    assert "G5g-fade.six_earlier" in GL.RUN_LEVEL_CONTROLS and "G5g-fade.k_one" not in GL.RUN_LEVEL_CONTROLS
    monkeypatch.setattr(GL, "FADE_CTL_DROP", 0.99)                      # a margin no share can cross
    c = GL.controls(N, W, look["prod"])
    assert c["G5g-fade.six_earlier"]["verdict"] == GL.HOLDS and c["G5g-fade.k_one"]["verdict"] == "fails"
    assert GL.look_passes(look["parts"], c, ins=N.instrument())[2] == [], "HOLDS is no passing control"
    monkeypatch.setitem(GL.ANCHOR_SHARE, N.effect, 0.0)                   # the pin under every share: it passes
    c = GL.controls(N, W, look["prod"])
    assert c["G5g-fade.six_earlier"]["verdict"] == c["G5g-fade.k_one"]["verdict"] == "PASSES"


def test_g5g_fade_controls_are_n_a_natively_on_an_unfaded_cast(tmp_path, monkeypatch):
    """A cast the game never fades: the gate's own k is 1 everywhere, so neither control can move a byte -- both n/a
    NATIVELY (their capacity, decided before scoring), never a pass; G5g-fade itself passes."""
    monkeypatch.setitem(globals(), "FADE", 1.0)
    lk = _look(_world(), tmp_path)
    c = lk["controls"]
    assert lk["parts"]["G5g-fade"]["verdict"] == GL.PASS and lk["parts"]["G5g-fade"]["share"] == 1.0
    assert c["G5g-fade.six_earlier"]["verdict"] == c["G5g-fade.k_one"]["verdict"] == GL.NA, c
    assert c["G5g-fade.k_one"]["capacity"] == c["G5g-fade.six_earlier"]["capacity"] == 0.0


# ================================================================ G5c-b
def test_g5c_b_sees_a_culled_face_the_game_drew_and_sets_aside_a_coincident_no_cull_packet(look):
    N, W = look["N2"], look["W"]
    r = GL.part_cb(N, W)
    assert r["verdict"] == GL.PASS and r["n"] > 0 and r["hit"] == 0
    f = GL.part_cb(N, W, flip=True)
    assert f["verdict"] == GL.FAIL and f["hit"] > 0                     # no-cull back faces drew, now single-sided
    # a back face whose packet another written face explains (no-cull there) is an ALIAS, never a hit
    mf, nki, _packets, _d, _why = next(b for b in N.back if W.faces[b[0]].ds is False)
    N.back.insert(0, (mf, nki, ((10 ** 9, ((("x", 0), False),)),), 0.0, ""))
    try:
        W2 = GL._with_faces(W, lambda m, wf: wf)
        W2.faces[("x", 0)] = GL.WFace("none", ds=True)
        assert GL.part_cb(N, W2)["aliased"] == 1 + GL.part_cb(N, W)["aliased"]
    finally:
        N.back.pop(0)


# ================================================================ G5f: THE FRAME RULE, both directions
def _img(view, name=None):
    return view.images[name or min(view.images)]


def test_g5f_membership_is_the_gate_exact_test_never_candidacy(look, monkeypatch):
    """With NO face a G5c-p candidate (``INFORMATIVE`` out of reach: the instrument's population empty), the gate-exact
    test -- integer GTE, 0 px, no candidacy -- still finds every image's wearing faces on its frame's row: membership
    holds, (a) falls back to the gate-exact bindings, and every image passes."""
    monkeypatch.setattr(GP, "INFORMATIVE", 10 ** 9)
    path = look["path"]
    N = GL.Native(look["N2"].cap, path)
    assert N.stat["cand"] == 0 and not N.fd_S
    W = GL.read_view(N, path, path.with_name(path.stem + ".view.json"), look["grey_side"])
    prod = GL.products(N, W)
    for im in W.images.values():
        r = GL.g5f_image(N, W, im, prod[im.name])
        assert r["member"] and r["a_basis"] == "gate-exact" and r["verdict"] == GL.PASS, r


def test_g5f_an_earlier_gate_exact_key_passes_with_the_same_texels_and_fails_with_changed_ones(look, world):
    N, W, prod = look["N2"], look["W"], look["prod"]
    later = N.frames[4]                                         # a key after the row-2 rewrite
    for clut, animated in ((CLUT_B, False), (CLUT_A, True)):
        im = next(im for im in W.images.values() if im.binding == (TP4, clut))
        rgba = memoria_decode(_vram_at(world, N.rows[4]), im.tpage, im.clut)
        im2 = replace(im, frame=later, rgba=rgba)
        p = dict(prod[im.name], dec={i: memoria_decode(_vram_at(world, N.rows[i]), im.tpage, im.clut)
                                     for i in range(5)},
                 sha_ok_at={i: True for i in range(5)})      # the world's VRAM sha IS the replay's (_vram)
        r = GL.g5f_image(N, W, im2, p)
        assert r["b"] and r["member"]
        assert (r["verdict"] == GL.FAIL) == animated and bool(r["texel_bad"]) == animated, (clut, r)


def test_g5f_fails_where_the_replay_sha_differs_from_the_captures(look):
    """(b)'s replay is re-checked against the capture's own VRAM sha at the image's frame: a capture whose sha there
    differs (the replay no longer the run) fails G5f, every texel equal notwithstanding."""
    N, W = look["N2"], look["W"]
    im = _img(W)
    row = N.rows[N.pw.W.key_of[im.frame]]
    cap = N.cap
    saved = cap.vram_sha
    try:
        cap.vram_sha = list(saved)
        cap.vram_sha[row] = "0" * len(str(saved[row]))
        prod = GL.products(N, W)
        r = GL.g5f_image(N, W, im, prod[im.name])
    finally:
        cap.vram_sha = saved
    assert r["b"] and r["member"] and not r["sha"] and r["verdict"] == GL.FAIL, r
    assert GL.g5f_image(N, W, im, look["prod"][im.name])["verdict"] == GL.PASS


def test_g5f_an_image_without_gate_exact_evidence_is_n_a(look):
    N, W, prod = look["N2"], look["W"], look["prod"]
    im = _img(W)
    assert GL.g5f_image(N, W, replace(im, wearing=frozenset()), prod[im.name])["verdict"] == GL.NA


def test_g5f_reads_the_png_at_8_bits_and_names_the_frame(look):
    N, W, prod = look["N2"], look["W"], look["prod"]
    im = _img(W)
    off = im.rgba.copy()
    off[0, 0, 0] ^= 8                                           # one channel of one texel, one 5-bit step
    assert not GL.g5f_image(N, W, im, prod[im.name], rgba=off)["b"]
    assert GL.g5f_image(N, W, replace(im, frame=None), prod[im.name])["verdict"] == GL.FAIL
    assert GL.g5f_image(N, W, replace(im, binding=(im.binding[0], im.binding[1] + 1)), prod[im.name])["verdict"] \
        == GL.FAIL                                              # extras naming another binding: (a)


# ================================================================ the CI-ONLY parts, each with a population here
def test_ci_only_parts_are_ci_only_without_a_population(look):
    cp = look["parts"]["G5g-class"]["parts"]
    assert cp["sub"]["verdict"] == cp["vscale_raw"]["verdict"] == cp["alpha_cut_005"]["verdict"] == GL.CI
    for name in GL.CI_ONLY_CONTROLS:
        assert look["controls"][name]["verdict"] == GL.CI


def test_ci_the_sub_law_first_and_after_and_its_swap(tmp_path, monkeypatch):
    """G5g-class.sub: a SUB-MODAL face (G1 face 0 drawn SUB on every row) carries ``ff9_sub`` by its face-draws'
    frames -- the effect's sub order 0 (ef227: flushed first) -> "first", the default order -> "after"; swapped,
    the part fails (G5g-class.sub_swapped)."""
    for effect, want in ((227, "first"), (999, "after")):
        cap = _world(sub_modal=True, effect=effect)
        L = _look(cap, tmp_path / str(effect), name="sub")
        W = L["W"]
        sub = L["parts"]["G5g-class"]["parts"]["sub"]
        assert sub["verdict"] == GL.PASS and sub["n"] > 0
        assert {wf.sub for wf in W.faces.values() if wf.cls and wf.cls[1] == "SUB"} == {want}
        assert L["controls"]["G5g-class.sub_swapped"]["verdict"] == "fails"


def test_a_face_tied_between_add_and_sub_is_not_sub_modal(tmp_path):
    """A face whose every face-draw holds a coincident ADD and SUB packet (Ark's 264 faces, 8,110 face-draws) is TIED,
    not SUB-modal: the gate reports the tied non-SUB class, THE SUB LAW's population stays empty (ci_only), and a writer
    choosing either class passes G5g-class."""
    cap = _world(tied_sub=True)
    _pl, glb, side = _written(cap, tmp_path)
    N = GL.Native(cap, glb)
    tied = [m for m in N.modal.values() if len(m["cls_tied"]) > 1]
    assert tied and all(m["cls"][1] == "ADD" and {c[1] for c in m["cls_tied"]} == {"ADD", "SUB"} for m in tied)
    S = GL.standin(N, GL.read_view(N, glb, side))
    assert GL.part_class(N, S)["parts"]["sub"]["verdict"] == GL.CI
    mf = next(mf for mf in N.look_mfs() if len(N.modal[N.fkey(mf)]["cls_tied"]) > 1)
    as_sub = GL._with_faces(S, lambda f, wf: replace(wf, cls=(False, "SUB", 127), sub=N.modal[N.fkey(f)]["sub_law"])
                            if f == mf else wf)
    r = GL.part_class(N, as_sub)
    assert r["parts"]["class"]["hit"] == GL.part_class(N, S)["parts"]["class"]["hit"]
    assert r["parts"]["sub"]["verdict"] == GL.PASS and r["parts"]["sub"]["n"] > 0


def test_ci_the_raw_half_of_the_scale_and_its_control(tmp_path):
    """G5g-class.vscale_raw: a RAW textured face (G0 face 4) keeps the mesh alpha (2.0 x 128 / 255 = 1.004 at OPA, not
    2.0); written as if modulated, the raw half fails (G5g-class.vscale_raw_as_mod)."""
    L = _look(_world(raw=True), tmp_path, name="raw")
    raw = L["parts"]["G5g-class"]["parts"]["vscale_raw"]
    assert raw["verdict"] == GL.PASS and raw["n"] > 0
    assert any(wf.raw and abs(wf.vscale - 2.0 * 128 / 255) < 1e-9 for wf in L["W"].faces.values() if wf.raw)
    assert L["controls"]["G5g-class.vscale_raw_as_mod"]["verdict"] == "fails"


def test_ci_the_005_cutout_branch_and_its_control(tmp_path):
    """G5g-class.alpha_cut_005: effect 86 runs at _Threshold 0.05 (col_threshold): every textured OPA face carries
    0.05; written 0.0295, the branch fails (G5g-class.alpha_cut_005_as_0295)."""
    L = _look(_world(effect=86), tmp_path, name="cut")
    cut = L["parts"]["G5g-class"]["parts"]["alpha_cut_005"]
    assert L["N2"].threshold == 0.05 and cut["verdict"] == GL.PASS and cut["n"] > 0
    assert L["controls"]["G5g-class.alpha_cut_005_as_0295"]["verdict"] == "fails"


def test_every_ci_only_name_has_a_case_here():
    """Each CI-ONLY name maps to a test of this module (collected: a ``test_`` function here) whose body asserts that
    very name -- the part's key in ``G5g-class``'s parts, or the control's name -- so the literal view_gates reads
    cannot hold a name no test runs."""
    import inspect
    assert set(GL.CI_ONLY) | set(GL.CI_ONLY_CONTROLS) <= set(CI_CASES)
    for name, test in CI_CASES.items():
        fn = globals().get(test)
        assert test.startswith("test_") and callable(fn), (name, test)
        src = inspect.getsource(fn)
        part = name.split(".", 1)[1]
        assert (f'"{name}"' in src) if name in GL.CI_ONLY_CONTROLS else (f'["{part}"]' in src), (name, test)
    VG = _view_gates()
    assert VG._ci_cases() == set(CI_CASES) and VG._ci_uncovered(GL) == []


# ================================================================ THE EVIDENCE READING (gate_props.mesh_reading)
def _r5b_reading(ints, tris, g) -> str:
    """R5b's reading, kept here as the control: the corner total read EXPLODED by count unless the GEOM repeats."""
    n = len(ints)
    if not n == g.n_corners != g.n_vert:
        return "plain"
    if not g.repeats:
        return "exploded"
    return GP.mesh_reading(ints, tris, g)


def test_the_evidence_reading_reads_a_fully_split_plain_mesh_plain():
    """Two quads on a shared edge (6 pool vertices, 8 corners, no repeated set): written FULLY SPLIT -- the pool, then
    a copy for each further corner use -- the mesh holds the corner total. R5b's count shortcut read it exploded;
    THE EVIDENCE READING reads it plain, and an exploded mesh exploded."""
    verts = [(0, 0, 0), (400, 0, 0), (0, 400, 0), (400, 400, 0), (0, 800, 0), (400, 800, 0)]
    (g,) = GP.read_geoms(TI.World([(verts, [("FT4", (0, 1, 2, 3), False), ("FT4", (2, 3, 4, 5), False)])]).blob).values()
    assert (g.n_vert, g.n_corners, g.repeats) == (6, 8, False)
    split = np.concatenate([g.v, g.v[[2, 3]]])                          # the pool, then copies of 2 and 3
    tris = np.array([(0, 2, 1), (1, 2, 3), (6, 4, 7), (7, 4, 5)])
    assert _r5b_reading(split, tris, g) == "exploded"
    assert GP.mesh_reading(split, tris, g) == "plain"
    exploded = g.v[g.corner_pool]
    runs = np.array([(c[0], c[2], c[1]) for c in g.corners])
    assert GP.mesh_reading(exploded, runs, g) == "exploded"
    assert GP.mesh_reading(split[:5], tris, g) == "plain"


def test_corner_vertex_names_each_corners_written_copy():
    """MeshMap.corner_vertex: a face whose second triangle wears copies of c1 and c2 still names corners 0-2 by its
    first triangle and corner 3 by its second; a face repeating a corner position is counted ambiguous, set apart."""
    verts = [(0, 0, 0), (400, 0, 0), (0, 400, 0), (400, 400, 0), (0, 800, 0), (400, 800, 0)]
    blob = TI.World([(verts, [("FT4", (0, 1, 2, 3), False), ("FT4", (2, 3, 4, 5), False)])]).blob
    geoms = GP.read_geoms(blob)
    (g,) = geoms.values()

    class _M:                               # a written mesh: the pool, then copies of 2 and 3 for face 1
        joints = None
        shared = True
        base = GP.native(np.concatenate([g.v, g.v[[2, 3]]]).astype(float), 1.0 / P.F.SCALE) * 0 + \
            np.concatenate([g.v, g.v[[2, 3]]]).astype(float) * P.F.SCALE * GP.RX
        tris = np.array([(0, 2, 1), (1, 2, 3), (6, 4, 7), (7, 4, 5)])
        double_sided = np.zeros(4, bool)
        targets = ()
        n_vert = 8
        name = "m"
        index = 0
    sigs = {}
    for base, gg in geoms.items():
        sigs.setdefault((gg.signature(False), False), []).append(base)
    mm = GP.MeshMap(_M, g.base, geoms, sigs, {})
    assert mm.geom is not None and mm.failures == 0, mm.fail
    assert mm.corner_vertex[0].tolist() == [0, 1, 2, 3] and mm.corner_vertex[1].tolist() == [6, 7, 4, 5]
    assert mm.corner_ambiguous == 0


# ================================================================ THE GATE MUTANTS: copies of gate_look.py, one rule broken
MUTANTS = {
    "g5f_codec": ("        return tc.decode((tpage >> 7) & 3, (tpage >> 4) & 1, tpage & 0xF, (clut >> 6) & 0x1FF, clut & 0x3F)",
                  "        return decode_kit_codec(tc.vram.tobytes(), tpage, clut)"),
    "texel_test_skipped": ("        if d is None or rgba is None or not bool((d[mask] == rgba[mask]).all()):",
                           "        if False:"),
    "clut_read_shifted": ("        clut = w[uvw[0]] >> 16\n", "        clut = (w[uvw[0]] >> 16) + 0x40\n"),
    "population_written_kind": ('    hit, tot = _score(N, "bind", N.look_mfs(), _bind_of(view))',
                                ('    hit, tot = _score(N, "bind", [m for m in N.look_mfs() if view.faces.get(m) is '
                                 'not None and view.faces[m].kind in LOOK_KINDS], _bind_of(view))')),
    "own_abr_oracle": (("                self.drawn[gi] = (bool(tex), BLENDS[min(R.blend_mode(key), 2)], "
                        "m.alpha if code & 2 else 128)"),
                       ("                self.drawn[gi] = self.own.get(gi) or (bool(tex), "
                        "BLENDS[min(R.blend_mode(key), 2)], m.alpha if code & 2 else 128)")),
    "alpha_cut_unchecked": (("            ac[0] += isinstance(wf.alpha_cut, (int, float)) and abs(wf.alpha_cut - "
                             "N.threshold) <= ALPHA_CUT_TOL"), "            ac[0] += 1"),
    "g5d_b_with_polys_plus_one": ("if look.get(k) != view.no_look_draws.get(k))",
                                  ("if look.get(k) != (view.no_look_draws.get(k) + 1 if k == 'with_polys' else "
                                   "view.no_look_draws.get(k)))")),
    "g5c_b_container_flag": ("        return None if wf is None or wf.ds is None else wf.ds != flip",
                             "        return bool(N.mm_of[mf[0]].geom.nc[mf[1]])"),
    # the S1 review's survivors, each now caught
    "exact_tol_one": ("EXACT_TOL = 0\n", "EXACT_TOL = 1\n"),
    "sha_always_ok": ('    sha = p.get("sha_ok_at", {}).get(fi, False)\n', "    sha = True\n"),
    "grey_iff_dropped": ("    b_ok = iff == len(pop) and rt_hit == rt_tot\n", "    b_ok = rt_hit == rt_tot\n"),
    "route_no_blur": ('    if R.is_blur_texture(tkey):\n        return "BLUR"\n', '    if False:\n        return "BLUR"\n'),
    "anchor_last_packet": ("by_nk[nki].append((mf, N.pk(S[0]).colours))", "by_nk[nki].append((mf, N.pk(S[-1]).colours))"),
    "g5c_b_empty_pass": ('    return {"verdict": _verdict(tot, hit <= C_B_MAX * tot), "n": tot',
                         '    return {"verdict": PASS if hit <= C_B_MAX * tot else FAIL, "n": tot'),
    "grey_a_instrument": ("    drawn = sum(1 for mf in unb if seen.get(mf, 0))\n",
                          '    drawn = sum(1 for mf in unb if N.g.get(mf, {}).get("n", 0))\n'),
    # the second review's survivors (symmetric native errors THE GATE'S OWN CAST hid, and the instrument unenforced),
    # each now caught by a pin to the world's own numbers
    "uv_swap": ("        uv = tuple((w[i] & 0xFF, (w[i] >> 8) & 0xFF) for i in uvw)",
                "        uv = tuple(((w[i] >> 8) & 0xFF, w[i] & 0xFF) for i in uvw)"),
    "colour_first_corner": ("        ok = got is not None and got == want\n",
                            "        ok = got is not None and got[:1] == want[:1]\n"),
    "frozen_zero": ("            frozen += dg is None or ref is None or dg != _digest(ref[b[0]:b[1] + 1, b[2]:b[3] + 1])",
                    "            frozen += 0"),
    "changes_zero": ("    changes = sum(1 for a, b in itertools.pairwise(dg) if a != b)", "    changes = 0"),
    "anim_versions_unchecked": (
        '        ok = (covers and not undrawn and e.get("changes") == a["changes"] and e.get("versions") == a["versions"]',
        '        ok = (covers and not undrawn and e.get("changes") == a["changes"]'),
    "own_abr_textured_walk": ("                        abr = (pk.tpage >> 5) & 3 if pk is not None else 0",
                              "                        abr = keys.cur_abr"),
    "instrument_unenforced": ('    if ins.get("verdict") != PASS:\n        out.append("instrument")\n',
                              '    if False:\n        out.append("instrument")\n'),
    "control_ignores_instrument": (
        "    not_passed = gate_problems(ins) + [k for k in LOOK_CONTROL_PASS if parts[k][\"verdict\"] != PASS]",
        "    not_passed = [k for k in LOOK_CONTROL_PASS if parts[k][\"verdict\"] != PASS]"),
    "grey_b_routes_instrument_only": ("        for kinds, n in N.face_routes(mf, view).items():",
                                      '        for kinds, n in (N.g[mf]["route"].items() if mf in N.g else ()):'),
    "cb_div_unfiltered": ("        if not d <= C_B_DIV_MAX:", "        if False:"),
    # R5c S5: THE BLIND INTERVAL's two ends
    "blind_zero": ("    blind = max(0, (fd_side if ceiling is None else min(fd_side, ceiling)) - fd_gate)\n",
                   "    blind = 0\n"),
    "blind_fd_unchecked": ("    ok_fd = fd_side >= fd_gate - slack and (ceiling is None or fd_side <= ceiling)\n",
                           "    ok_fd = fd_side <= ceiling\n"),
    "ceiling_unchecked": ("    ok_fd = fd_side >= fd_gate - slack and (ceiling is None or fd_side <= ceiling)\n",
                          "    ok_fd = fd_side >= fd_gate - slack\n"),
    # R5c S5's review: THE DRAWN-END RULE, G5d-b's --no-look check, the frozen controls' native n/a
    "drawn_end_unchecked": ("        ok = (covers and not undrawn and ", "        ok = (covers and "),
    "no_look_any_block": ('    if view.no_look_why:\n        return {"verdict": FAIL, "why": view.no_look_why}\n', ""),
    "frozen_na_from_sidecar": ('            gp.append((q["fd"], q["frozen"], FROZEN_TOL * max(q["fd"], fd_s if '
                               'isinstance(fd_s, int) else 0)))',
                               '            gp.append((q["fd"], (ents.get(name) or {}).get("frozen", 0), 0))'),
    # R5c S8: G5g-fade reads the SIDECAR's k as CONSTANT keys, its controls' capacity and the six-keys-earlier read
    "fade_sidecar_ignored": ("    r = fade_share(N, _look_col(view), sidecar_k(N, view))",
                             "    r = fade_share(N, _look_col(view), lambda nki, _n=native_k(N, _look_col(view)): "
                             "_n.get(nki, 1.0))"),
    "fade_k_late": ("        if f > frame:\n            break\n", "        if f >= frame:\n            break\n"),
    "fade_capacity_unchecked": ('        moves = r["n"] and capacity["share"] >= FADE_CAPACITY\n',
                                '        moves = r["n"]\n'),
    "fade_earlier_ignored": ("N.frames[max(0, i - back)])", "N.frames[i])"),
    "fade_margin_dropped": ('"fails" if not margin or s <= pin - margin', '"fails" if True'),
    # R5c S9: G5h reads the weight AT the key (never the key before) and the second triangle's sidedness
    "g5h_weights_late": ("        w = r[weight]\n", '        w = r["w_prev"]\n'),
    "g5h_side_unchecked": ('            ok = (r["ds2"] and not single_sided) or r["front2"]\n', "            ok = True\n"),
    "g5h_alias_off": ("    return None, len(matched), len(others)\n", "    return True, len(matched), len(others)\n"),
    "instrument_fold_second": ("                    cand = fk[\"cand\"] & (fk[\"div\"] <= 1) & ~fk.get(\"fold_second\", "
                               "np.zeros(len(fids), bool))\n",
                               "                    cand = fk[\"cand\"] & (fk[\"div\"] <= 1)\n"),
}


def _mutant(tmp_path: Path, kind: str):
    """A copy of ``gate_look.py`` with one rule broken (``MUTANTS``), imported apart -> the module."""
    src = (_STUDY / "gate_look.py").read_text(encoding="utf-8")
    old, new = MUTANTS[kind]
    assert src.count(old) == 1, (kind, src.count(old))
    src = src.replace(old, new).replace("_REPO = Path(__file__).resolve().parents[2]", f"_REPO = Path(r'{_REPO}')")
    path = tmp_path / f"gate_look_{kind}.py"
    path.write_text(src, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(f"gate_look_{kind}", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod                       # dataclasses resolve their module while it executes
    spec.loader.exec_module(mod)
    return mod


def _judged(M, look, *, grey=False):
    cap = look["N2"].cap
    if grey:
        N = M.Native(cap, look["grey_glb"])
        v = M.read_view(N, look["grey_glb"], look["grey_side"])
        return N, v, None
    N = M.Native(cap, look["path"])
    v = M.read_view(N, look["path"], look["path"].with_name(look["path"].stem + ".view.json"), look["grey_side"])
    return N, v, M.products(N, v)


@pytest.mark.parametrize("kind", sorted(MUTANTS))
def test_each_gate_mutant_turns_its_part_red(look, tmp_path, kind, monkeypatch):
    M = _mutant(tmp_path, kind)
    W = look["W"]
    if kind == "anchor_last_packet":
        from types import SimpleNamespace
        wc = ((200, 120, 80),) * 4
        pks = {1: SimpleNamespace(colours=wc), 2: SimpleNamespace(colours=tuple(tuple(c // 2 for c in x) for x in wc)),
               3: SimpleNamespace(colours=wc)}
        N = SimpleNamespace(fd_nk=[0, 0], fd_mf=[("a", 0), ("a", 1)], fd_S=[(1, 2), (3,)],
                            kind_of_mf={("a", 0): "vram", ("a", 1): "vram"}, pk=pks.get)
        assert GL.anchor(N, lambda mf: wc)["share"] == 1.0 and M.anchor(N, lambda mf: wc)["share"] < 0.5
        return
    if kind == "g5c_b_empty_pass":
        all_ds = GL._with_faces(W, lambda mf, wf: replace(wf, ds=True))
        assert GL.part_cb(look["N2"], all_ds)["verdict"] == GL.NA
        assert M.part_cb(look["N2"], all_ds)["verdict"] == M.PASS        # an empty population passed
        return
    if kind == "grey_iff_dropped":
        mf = next(mf for mf in look["N2"].look_mfs(("vram",)))
        v = GL._with_faces(W, lambda f, wf: replace(wf, kind="15bpp", route="GENERATED") if f == mf else wf)
        assert GL.part_grey(look["N2"], v)["b"]["verdict"] == GL.FAIL
        assert M.part_grey(look["N2"], v)["b"]["verdict"] == M.PASS
        return
    if kind == "route_no_blur":
        cap = _world(blur=True)
        _pl, glb, side = _written(cap, tmp_path)
        N = GL.Native(cap, glb)
        S = GL.standin(N, GL.read_view(N, glb, side))                   # the faithful routes: BLUR
        NM = M.Native(cap, glb)
        assert "BLUR" not in set(NM.walk.route.values())
        assert GL.part_grey(N, S)["b"]["verdict"] == GL.PASS and M.part_grey(NM, S)["b"]["verdict"] == M.FAIL
        return
    if kind == "grey_a_instrument":
        monkeypatch.setattr(GP, "INFORMATIVE", 10 ** 9)                  # no candidate: the instrument empty
        path = look["path"]
        N, NM = GL.Native(look["N2"].cap, path), M.Native(look["N2"].cap, path)
        v = GL._with_faces(GL.read_view(N, path, path.with_name(path.stem + ".view.json")),
                           lambda mf, wf: replace(wf, kind="unbound"))
        assert GL.part_grey(N, v)["a"]["verdict"] == GL.FAIL and M.part_grey(NM, v)["a"]["verdict"] == M.PASS
        return
    if kind == "exact_tol_one":
        NM = M.Native(look["N2"].cap, look["path"])
        assert NM.instrument()["nudge_verdict"] == "PASSES"             # the +1 px control now matches
        return
    if kind == "sha_always_ok":
        N = look["N2"]
        im = _img(W)
        row = N.rows[N.pw.W.key_of[im.frame]]
        saved = N.cap.vram_sha
        try:
            N.cap.vram_sha = list(saved)
            N.cap.vram_sha[row] = "0" * len(str(saved[row]))
            NM = M.Native(N.cap, look["path"])
            VM = M.read_view(NM, look["path"], look["path"].with_name(look["path"].stem + ".view.json"),
                             look["grey_side"])
            pm = M.products(NM, VM)
            assert not pm[im.name]["sha_ok_at"][pm[im.name]["fi"]]
            assert M.g5f_image(NM, VM, VM.images[im.name], pm[im.name])["verdict"] == M.PASS
        finally:
            N.cap.vram_sha = saved
        return
    if kind == "uv_swap":
        assert _packet_reads(M) != PACKETS                               # the uv read (v, u)
        assert _gate_natives(M.Native(look["N"].cap, look["grey_glb"])) != _want_natives()
        return
    if kind == "colour_first_corner":
        assert _corner_colours(M, look) != [M.FAIL] * 4                  # a later corner's colour no longer read
        return
    if kind in ("blind_zero", "blind_fd_unchecked", "ceiling_unchecked"):
        assert _anim_blind(M, look) != _anim_blind(GL, look)
        return
    if kind == "drawn_end_unchecked":
        assert _drawn_end(M, look)["end_undrawn"][0] == M.PASS               # the stretched span passes
        return
    if kind == "no_look_any_block":
        path = look["path"]
        side = path.with_name(path.stem + ".view.json")
        NM = M.Native(look["N2"].cap, path)
        assert M.part_db(NM, M.read_view(NM, path, side, side))["verdict"] == M.PASS   # carried from itself
        return
    if kind == "frozen_na_from_sidecar":
        N, v, prod = _judged(M, look)
        lk = json.loads(json.dumps(v.look))
        for e in lk["images"].values():
            e["frozen"] = 0
        c = M.controls(N, replace(v, props=dict(v.props, look=lk)), prod)
        assert c["G5f-anim.frozen_zeroed"]["verdict"] == M.NA                # n/a off the sidecar's own zeros
        return
    if kind in ("frozen_zero", "changes_zero", "anim_versions_unchecked"):
        N, v, prod = _judged(M, look)
        if kind == "anim_versions_unchecked":
            assert _anim_off(M, N, v, prod)["versions"] == M.PASS
        else:
            assert _anim(M, N, v, prod) != _want_anim()
        return
    if kind == "own_abr_textured_walk":
        assert _gate_own(M.Native(look["N"].cap, look["grey_glb"])) != _want_own()
        return
    if kind in ("instrument_unenforced", "control_ignores_instrument"):
        cap = look["N2"].cap
        monkeypatch.setitem(M.INSTRUMENT_G1, cap.effect, 2.0)
        r = M.run(cap, look["grey_glb"], mode="control")
        assert r["instrument"]["verdict"] == M.FAIL and r["passed"] is True  # LOOK_CONTROL holds on a blind gate
        return
    if kind == "grey_b_routes_instrument_only":
        monkeypatch.setattr(GP, "INFORMATIVE", 10 ** 9)
        path = look["path"]
        NM = M.Native(look["N2"].cap, path)
        W2 = GL.read_view(NM, path, path.with_name(path.stem + ".view.json"), look["grey_side"])
        v = GL._with_faces(W2, lambda mf, wf: replace(wf, route="BLUR") if wf.kind == "15bpp" else wf)
        assert M.part_grey(NM, v)["b"]["verdict"] == M.PASS               # no fallback route read
        return
    if kind == "cb_div_unfiltered":
        r, base = _cb_with_a_flip(M, look)
        assert r["hit"] == base["hit"] + 1                                # the FLIP scored as a hit
        return
    if kind == "g5h_alias_off":
        for matched, cover, me, want in ALIAS_SHAPES:
            assert GL.fold_drawn(matched, cover, me)[0] is want
        assert any(M.fold_drawn(m, c, me)[0] is not w for m, c, me, w in ALIAS_SHAPES)  # an alias read as drawn
        return
    if kind == "instrument_fold_second":
        cap, path, _q = _leftover_cast(tmp_path)
        r = GP.gate_cast(cap, path, None, controls=False)
        assert r["fold_second_n"][1] > 0
        assert GL.Native(cap, path).stat["cand"] == r["stat"]["cand1"] - r["fold_second_n"][1]
        assert M.Native(cap, path).stat["cand"] == r["stat"]["cand1"]      # the second-triangle-alone quads scored
        return
    if kind.startswith("g5h_"):
        cap, path, _q = _fold_cast(tmp_path)
        N, NM = GL.Native(cap, path), M.Native(cap, path)
        assert GL.part_fold(N)["verdict"] == GL.PASS
        if kind == "g5h_weights_late":
            assert M.part_fold(NM)["verdict"] == M.FAIL                   # the faithful weights read a key late
        else:
            v = M.read_view(NM, path, path.with_name(path.stem + ".view.json"))
            assert M.controls(NM, v, None)["G5h.single_sided"]["verdict"] == "PASSES"
        return
    if kind.startswith("fade_"):
        N, v, prod = _judged(M, look)
        if kind == "fade_sidecar_ignored":
            assert GL.part_fade(look["N2"], _no_fade(look["W"]))["verdict"] == GL.FAIL
            assert M.part_fade(N, _no_fade(v))["verdict"] == M.PASS          # the gate's own k, never the cast's
        elif kind == "fade_k_late":
            assert M.part_fade(N, v)["share"] < 1.0                          # a key on its run's frame reads the last
        elif kind == "fade_margin_dropped":
            monkeypatch.setattr(M, "FADE_CTL_DROP", 0.99)                       # under the pin, not 0.99 under
            assert M.controls(N, v, prod)["G5g-fade.six_earlier"]["verdict"] == "fails"   # the margin never asked
        elif kind == "fade_capacity_unchecked":
            monkeypatch.setattr(GL, "FADE_CAPACITY", 1.01)
            monkeypatch.setattr(M, "FADE_CAPACITY", 1.01)                    # no control may move enough: n/a
            assert GL.controls(look["N2"], look["W"], look["prod"])["G5g-fade.k_one"]["verdict"] == GL.NA
            assert M.controls(N, v, prod)["G5g-fade.k_one"]["verdict"] != M.NA
        else:
            # the key's own k again: it moves no face-draw (n/a) -- the run never sees the control fail
            assert M.controls(N, v, prod)["G5g-fade.six_earlier"]["verdict"] in ("PASSES", M.NA)
        return
    if kind == "population_written_kind":
        N, v, _ = _judged(M, look, grey=True)
        parts = M.judge(N, v, None)
        assert parts["G5g-bind"]["verdict"] == M.NA                     # the grey cast's look faces left out: n/a
        assert not M.look_control_verdict(parts, ins=N.instrument())[0]  # ... so LOOK_CONTROL no longer holds
        return
    N, v, prod = _judged(M, look)
    if kind in ("g5f_codec",):
        assert M.part_g5f(N, v, prod)["verdict"] == M.FAIL              # the faithful image now fails its texels
    elif kind == "texel_test_skipped":
        assert M.controls(N, v, prod)["G5f.frame_late"]["verdict"] == "PASSES"
    elif kind == "clut_read_shifted":
        assert M.part_bind(N, v)["verdict"] == M.FAIL
    elif kind == "own_abr_oracle":
        assert M.part_class(N, v)["parts"]["class"]["verdict"] == M.FAIL
    elif kind == "alpha_cut_unchecked":
        assert M.controls(N, v, prod)["G5g-class.alpha_cut_mask"]["verdict"] == "PASSES"
    elif kind == "g5d_b_with_polys_plus_one":
        assert M.part_db(N, v)["verdict"] == M.FAIL
    elif kind == "g5c_b_container_flag":
        assert M.controls(N, v, prod)["G5c-b.flipped"]["verdict"] in ("PASSES", M.NA)
    # ... and the unmutated gate reads the same cast as it must
    assert _v(look["parts"])["G5g-bind"] == GL.PASS


# ================================================================ R5c S9: THE FOLD -- the reading, G5h and its controls
#: the fold world's rows: the bowtie drawn where it faces the camera (B: tied, its second triangle back), culled where
#: it is turned round (A: untied, its second triangle front), twice -- so its weights change from key to key
FOLD_ROWS = ((1, IDENT), (2, TL.TURNED), (3, IDENT), (4, TL.TURNED), (5, IDENT))


def _fold_cast(tmp: Path, *, rows=FOLD_ROWS, name="fold"):
    """THE FOLD WORLD written by the KIT's look (``look.plan`` -> ``props.attach``) -> (capture, glb, the bowtie's
    face); its sidecar the kit's props block."""
    w, q = TL._fold_world(rows)
    cap = w.cap()
    pl, trs, lp, _keys, g, blob = TL._look_doc(cap)
    assert lp.counts["fold"]["quads"] == 1, lp.counts["fold"]
    path = GLB.write(g, blob, tmp / f"{name}.glb")
    path.with_name(f"{name}.view.json").write_text(json.dumps({"props": P.manifest_block(pl, trs, g, look=lp)}),
                                                   encoding="utf-8")
    return cap, path, q


def _fold_glb(src: Path, out: Path, fn) -> Path:
    """A copy of a fold cast with its glTF changed by ``fn(gltf, blob)`` (its sidecar copied beside it)."""
    g, b = _gltf_io.read_glb(src)
    g = copy.deepcopy(g)
    blob = bytearray(b)
    fn(g, blob)
    g["buffers"] = [{"byteLength": len(blob)}]
    _gltf_io.write_glb(g, bytes(blob), out)
    out.with_name(out.stem + ".view.json").write_bytes(src.with_name(src.stem + ".view.json").read_bytes())
    return out


@pytest.fixture(scope="module")
def fold(tmp_path_factory):
    return _fold_cast(tmp_path_factory.mktemp("fold"))


def test_the_fold_reading_reads_the_kits_fold_and_the_split_takes_none(fold):
    """gate_props' FOLD READING on the kit's fold cast: one fold target -- moving ONE copy from the bowtie's c3 onto its
    c1, used by its second triangle alone on a doubleSided primitive -- read as a fold (CONNECTIVITY counts that
    triangle with the face's own cull flag, exempt from the snapshot reading): 0 map failures, the face's c3' its
    corner 3's written copy, and the fold split takes no fold quad."""
    cap, path, q = fold
    r = GP.gate_cast(cap, path, None, controls=False)
    assert r["map"]["failures"] == 0, r["map"]["by_kind"]
    assert r["fold_n"] == 0 and r["fold_quads"]["seen"] > 0
    pg = GP.PropGates(cap, path, controls=False)
    (mm,) = pg.maps.values()
    assert mm.fold_face == {q: 0} and mm.fold_c3[q] >= mm.geom.n_vert
    assert mm.corner_vertex[q][3] == mm.fold_c3[q] and mm.fold_tri_mask.sum() == 1
    assert bool(mm.mesh.double_sided[mm.rep2_tri[q]]) and not bool(mm.geom.nc[q])


def _fold_prim(g, glb_path):
    """The fold primitive's index in its mesh and its material (the one written ``ff9_fold``)."""
    for m in g["meshes"]:
        for i, p in enumerate(m["primitives"]):
            if (g["materials"][p["material"]].get("extras") or {}).get("ff9_fold"):
                return m, i, p
    raise AssertionError("no fold primitive in %s" % glb_path)


def test_the_fold_readings_controls_fail_the_vertex_map(fold, tmp_path, monkeypatch):
    """Each must FAIL G5c-map: the fold triangle on a SINGLE-SIDED primitive (``fold_single_sided``; still read as a fold,
    G5h's single-sided control judges it); the target landing on c2, not c1 (``fold_unmatched``); a target moving two
    vertices (no fold mesh: every target read as a snapshot, so CONNECTIVITY sees the culled quad's second triangle
    double-sided); the reading switched off (the same)."""
    cap, path, q = fold

    def single(g, blob):
        _m, _i, p = _fold_prim(g, path)
        g["materials"].append(dict(copy.deepcopy(g["materials"][p["material"]]), doubleSided=False))
        p["material"] = len(g["materials"]) - 1

    def retarget(onto):
        def fn(g, blob):
            m, _i, p = _fold_prim(g, path)
            base = GP.accessor(g, bytes(blob), p["attributes"]["POSITION"])
            ix = GP.accessor(g, bytes(blob), p["indices"]).astype(int).ravel()
            t = GP.accessor(g, bytes(blob), p["targets"][0]["POSITION"]).copy()
            moved = int(np.nonzero(np.abs(t).max(1) > 0)[0][0])
            if onto == "c2":
                t[moved] = base[ix[1]] - base[moved]
            else:
                t[ix[0]] = (5.0 * GP.F.SCALE, 0.0, 0.0)
            acc = GP._add_accessor(g, blob, t, 5126, "VEC3")
            for pp in m["primitives"]:
                pp["targets"] = [{"POSITION": acc}]
        return fn
    cases = {"fold_single_sided": single, "fold_unmatched": retarget("c2"), "double_sided": retarget("two")}
    for kind, fn in cases.items():
        r = GP.gate_cast(cap, _fold_glb(path, tmp_path / f"{kind}.glb", fn), None, controls=False)
        assert r["map"]["by_kind"].get(kind, 0) > 0 and not r["verdict"]["map"], (kind, r["map"]["by_kind"])
    monkeypatch.setattr(GP.MeshMap, "_fold_candidates", staticmethod(lambda *a: {}))
    r = GP.gate_cast(cap, path, None, controls=False)
    assert not r["verdict"]["map"] and r["map"]["by_kind"].get("connectivity", 0) > 0, r["map"]["by_kind"]


def test_g5h_passes_the_kits_fold_and_each_control_fails(fold):
    """G5h on the kit's fold cast: every informative quad-key's written weight collapsed exactly where the gate finds
    the quad undrawn (1 px against ALL the row's packets), the drawn second triangle shown -- 100%; its controls (the
    weights one key late, inverted, the fold triangle single-sided) each FAIL; the whole look judged passes."""
    cap, path, q = fold
    r = GL.run(cap, path, mode="look")
    h = r["parts"]["G5h"]
    assert h["verdict"] == GL.PASS and h["rate"] == 1.0 and h["n"] >= 5 and h["quads"] == 1, h
    assert 0 < h["drawn"] < h["n"] and h["drawn_second_back"] > 0 and h["moved_late"] > 0
    assert {k: r["controls"][k]["verdict"] for k in ("G5h.weights_late", "G5h.inverted", "G5h.single_sided")} ==         dict.fromkeys(("G5h.weights_late", "G5h.inverted", "G5h.single_sided"), "fails")
    assert not r["controls_passed"], r["controls_passed"]


def test_g5h_controls_are_n_a_natively_where_they_move_nothing(tmp_path):
    """On a B-only fold (the bowtie drawn on every key: weight 0 throughout) the weights-late control moves nothing
    (n/a, never a pass); on a cast whose drawn second triangles are all front the single-sided control is n/a."""
    cap, path, _q = _fold_cast(tmp_path, rows=((1, IDENT), (2, IDENT), (3, IDENT)), name="b_only")
    N = GL.Native(cap, path)
    c = GL.controls(N, GL.read_view(N, path, path.with_name(path.stem + ".view.json")), None)
    assert GL.part_fold(N)["verdict"] == GL.PASS
    assert c["G5h.weights_late"]["verdict"] == GL.NA and c["G5h.inverted"]["verdict"] == "fails"
    N.fold_recs = [dict(r, front2=True) for r in N.fold_recs]
    assert GL.controls(N, GL.read_view(N, path, path.with_name(path.stem + ".view.json")), None)[
        "G5h.single_sided"]["verdict"] == GL.NA


#: THE ALIAS COUNT's shapes, measured on the real casts -> (packets within 1 px, cover, the quad, drawn -- None:
#: CONTESTED): Shiva's culled crystal on its no-cull twin's one packet (ef038: whose, the gate cannot say); the crystal
#: front, both drawn (two packets for two faces: one is the quad's); a draw STACKED on another (one packet, two nodes'
#: quads: contested either way); two faces of one GEOM within a pixel of one packet (ef251); a packet no other face is
#: near (the quad's); none (not drawn)
ALIAS_SHAPES = (
    ([7], {7: [(("n", 2), False), (("twin", 2), True)]}, ("n", 2), None),
    ([7, 8], {7: [(("n", 2), True), (("twin", 2), True)], 8: [(("n", 2), True), (("twin", 2), True)]}, ("n", 2), True),
    ([7], {7: [(("n93", 0), False), (("n94", 0), True)]}, ("n93", 0), None),
    ([7], {7: [(("n93", 0), False), (("n94", 0), True)]}, ("n94", 0), None),
    ([7], {7: [(("n", 16), True), (("n", 6), False)]}, ("n", 16), None),
    ([7], {7: [(("n", 16), True)]}, ("n", 16), True),
    ([], {}, ("n", 2), False))


def test_the_alias_count_reads_whose_packet_it_is():
    """THE ALIAS COUNT (:func:`gate_look.fold_drawn`): a fold quad is DRAWN where its spot holds more packets than the
    other written faces within 1 px of them could claim, NOT drawn with none, CONTESTED (None: set apart) between --
    each shape above as measured on the real casts; G5h sets a contested quad-key apart."""
    for matched, cover, me, want in ALIAS_SHAPES:
        got = GL.fold_drawn(matched, cover, me)
        assert got[0] is want and got[1] == len(matched), (matched, cover, me, got)


def _leftover_cast(tmp: Path):
    """THE FOLD WORLD with the bowtie drawn on its TURNED row too (the plugin's cull overridden): R1's leftover -- the kit
    ties the quad while its first triangle is back, so a viewer shows it by its second triangle alone."""
    v, f, q = TL._bowtie_geom()
    w = TL.World([(v, f)])
    plug = TL._plugin_dress(q)

    def every(k, pts, r):
        return TL._pk(0x2C, pts, uv=TL._uv(k), clut=TL.CLA, tpage=TL.TPA, rgb=(TL._col(0, k),))
    for row, r9, dress in ((1, IDENT, plug), (2, TL.TURNED, every), (3, IDENT, plug), (4, TL.TURNED, plug)):
        w.draw(row, 0, dress, r9=r9)
    cap = w.cap()
    pl, trs, lp, _keys, g, blob = TL._look_doc(cap)
    path = GLB.write(g, blob, tmp / "leftover.glb")
    path.with_name("leftover.view.json").write_text(json.dumps({"props": P.manifest_block(pl, trs, g, look=lp)}),
                                                    encoding="utf-8")
    return cap, path, q


def test_r1s_leftover_is_a_g5c_p_candidate_but_no_sighting_of_the_look(tmp_path):
    """A fold quad the game drew while its first triangle is back (R1's leftover) is shown by its second triangle alone:
    G5c-p scores it (``fold_second``, on its packet), THE ALIAS RULE keeps it out of the look's instrument (its first
    triangle single-sided and back: its packets may be another face's), and G5h reads it drawn, weight 0."""
    cap, path, _q = _leftover_cast(tmp_path)
    r = GP.gate_cast(cap, path, None, controls=False)
    assert r["fold_second_n"][:2] == (1, 1) and r["map"]["failures"] == 0
    assert r["p1_before_fold"] == r["p1"] == 1.0
    N = GL.Native(cap, path)
    assert N.stat["cand"] == r["stat"]["cand1"] - 1
    h = GL.part_fold(N)
    assert h["verdict"] == GL.PASS and any(x["drawn"] and x["c1"] < 0 and x["w"] == 0.0 for x in N.fold_recs)


def test_g5h_is_n_a_without_a_fold(look):
    """A look cast without a fold quad (this file's writer folds nothing) leaves G5h n/a -- never a pass -- and its
    controls n/a: ``view_gates`` holds the run to scoring it on some effect."""
    assert look["parts"]["G5h"]["verdict"] == GL.NA
    assert all(look["controls"][k]["verdict"] == GL.NA for k in GL.CONTROLS if k.startswith("G5h."))


def test_weights_late_leaves_a_folds_weights_to_g5h(fold, tmp_path):
    """gate_props' ``weights_late`` mutation shifts SNAPSHOT weights only: a fold cast has none for it (no target),
    the fold's weights being G5h's (its own weights-late control)."""
    _cap, path, _q = fold
    assert GP.mutate(path, "weights_late", tmp_path / "wl.glb") is None


# ================================================================ view_gates' look run rules
def _view_gates():
    sys.path.insert(0, str(_STUDY))
    import view_gates as VG
    return VG


def test_the_look_run_rules_want_every_part_scored_and_every_control_failed(look, fold):
    VG = _view_gates()
    r = {"parts": look["parts"], "controls": look["controls"]}
    ok, na, why = VG._look_run_checks([(999, r)], GL)
    assert ok and na and any("G5h" in w for w in why), "a run without a fold leaves G5h never scored: n/a"
    fr = GL.run(fold[0], fold[1], mode="look")
    ok, na, why = VG._look_run_checks([(999, r), (998, fr)], GL)
    assert ok and not na, why
    c = dict(look["controls"], **{"G5f.codec": {"verdict": GL.NA}})
    ok, na, why = VG._look_run_checks([(999, {"parts": look["parts"], "controls": c})], GL)
    assert ok and na and any("G5f.codec" in w for w in why)
    p = dict(look["parts"], G5f={"verdict": GL.NA})
    ok, na, why = VG._look_run_checks([(999, {"parts": p, "controls": look["controls"]})], GL)
    assert na and any("G5f" in w for w in why)


# ================================================================ the R5c review: the second triangle, one buffer, G5h's n/a
def _second_tris(cap, path):
    """Per written mesh of a cast: its non-fold LOOK quads' second triangles, by the gate's own reading -> {mesh: [(face,
    primitive, the triangle's index in that primitive)]}, and the mesh's per-primitive triangle offsets."""
    N = GL.Native(cap, path)
    g, _b = _gltf_io.read_glb(path)
    out = {}
    for mi, mm in N.mm_of.items():
        counts = [g["accessors"][p["indices"]]["count"] // 3 for p in g["meshes"][mi]["primitives"]]
        starts = np.cumsum([0] + counts)
        rows = []
        for fid in range(len(mm.geom.faces)):
            t2 = int(mm.rep2_tri[fid])
            if mm.face_k[fid] == 4 and t2 >= 0 and fid not in mm.fold_face:
                pi = int(np.searchsorted(starts, t2, side="right") - 1)
                rows.append((fid, pi, t2 - int(starts[pi])))
        out[mi] = rows
    return out


def _move_second(g, blob, picks, change):
    """The second triangles ``picks`` ({mesh: [(face, primitive, triangle)]}) moved onto a copy of their primitive's
    material changed by ``change(material)``, in a primitive of their own on the same vertex buffer."""
    for mi, rows in picks.items():
        prims = g["meshes"][mi]["primitives"]
        by_p = {}
        for _f, pi, t in rows:
            by_p.setdefault(pi, []).append(t)
        for pi, ts in sorted(by_p.items()):
            p = prims[pi]
            ix = GP.accessor(g, blob, p["indices"]).astype(np.int64).reshape(-1, 3)
            keep = np.ones(len(ix), bool)
            keep[ts] = False
            m2 = copy.deepcopy(g["materials"][p["material"]])
            change(m2)
            g["materials"].append(m2)
            p["indices"] = GP._add_accessor(g, blob, ix[keep].ravel(), 5125, "SCALAR")
            prims.append(dict(copy.deepcopy(p), material=len(g["materials"]) - 1,
                              indices=GP._add_accessor(g, blob, ix[~keep].ravel(), 5125, "SCALAR")))


def _swap_blend(m):
    m["name"] = m.get("name", "") + "_moved"
    m["extras"]["ff9_blend"] = "ADD" if m["extras"].get("ff9_blend") != "ADD" else "OPA"


def _grey(m):
    m["name"] = m.get("name", "") + "_grey"
    m["extras"] = {"ff9_placeholder": True}
    (m.get("pbrMetallicRoughness") or {}).pop("baseColorTexture", None)


def test_a_quads_second_triangle_is_held_to_its_first(fold, tmp_path):
    """The R5c review: the look gates read a face's look off its FIRST triangle alone, so half of every quad could wear
    another class, the grey placeholder or other uv with every part green. Now a quad's second triangle must sit on
    the first's material (a fold quad's: its ``|fold`` twin, the same in all but name, sidedness and ``ff9_fold``) and
    use c1 / c2 copies carrying the first's TEXCOORD_0 / COLOR_0 -- else the face is ``split``, scored like a face with
    no look material: its look parts and G5g-grey (a) fail."""
    cap, path, q = fold
    base = GL.run(cap, path, mode="look")["parts"]
    picks = _second_tris(cap, path)
    assert sum(len(v) for v in picks.values()) >= 4, "the ring's look quads"

    def judged(fn, name):
        p = _fold_glb(path, tmp_path / f"{name}.glb", fn)
        N = GL.Native(cap, p)
        v = GL.read_view(N, p, p.with_name(p.stem + ".view.json"))
        return v, GL.judge(N, v, GL.products(N, v))
    for name, change in (("class", _swap_blend), ("grey", _grey)):
        v, parts = judged(lambda g, b, c=change: _move_second(g, b, picks, c), name)
        split = [mf for mf, wf in v.faces.items() if wf.kind == "split"]
        assert len(split) == sum(len(r) for r in picks.values()), (name, len(split))
        failed = {k for k, r in parts.items() if r["verdict"] == GL.FAIL}
        assert {"G5g-grey", "G5g-class", "G5g-bind"} <= failed, (name, failed)
    assert base["G5g-class"]["verdict"] == base["G5g-bind"]["verdict"] == GL.PASS
    assert base["G5g-grey"]["verdict"] != GL.FAIL, "the faithful cast: n/a (no grey face to judge)"
    # the fold twin made R5b's grey placeholder: the bowtie is split (its twin no longer its material's)

    def twin_grey(g, b):
        for m in g["materials"]:
            if (m.get("extras") or {}).get("ff9_fold"):
                _grey(m)
    v, _parts = judged(twin_grey, "twin")
    assert [mf for mf, wf in v.faces.items() if wf.kind == "split"] == [(mf[0], q) for mf in v.faces if mf[1] == q][:1]

    # the second triangle's c1 on a NEW copy at the same position with other TEXCOORD_0: split
    def recorner(g, b):
        mi, rows = next((mi, r) for mi, r in picks.items() if r)
        fid, pi, t = rows[0]
        N = GL.Native(cap, path)
        c1 = int(N.mm_of[mi].corner_vertex2[fid, 0])
        prims = g["meshes"][mi]["primitives"]
        a0 = prims[0]["attributes"]
        new = {}
        for name, acc in a0.items():
            arr = GP.accessor(g, b, acc)
            row = arr[c1].copy()
            if name == "TEXCOORD_0":
                row[0] += 0.25
            arr = np.vstack([arr, row[None]])
            comp = g["accessors"][acc]["componentType"]
            new[name] = GP._add_accessor(g, b, arr if comp == 5126 else arr.astype(np.int64), comp,
                                         g["accessors"][acc]["type"])
        tg = [{"POSITION": GP._add_accessor(g, b, np.vstack([GP.accessor(g, b, t0["POSITION"]), np.zeros((1, 3))]),
                                            5126, "VEC3")} for t0 in prims[0].get("targets", ())]
        n_new = len(GP.accessor(g, b, a0["POSITION"]))
        for p in prims:
            p["attributes"] = dict(new)
            if tg:
                p["targets"] = copy.deepcopy(tg)
        p = prims[pi]
        ix = GP.accessor(g, b, p["indices"]).astype(np.int64).reshape(-1, 3)
        ix[t][ix[t] == c1] = n_new
        p["indices"] = GP._add_accessor(g, b, ix.ravel(), 5125, "SCALAR")
    v, parts = judged(recorner, "corner")
    assert len([mf for mf, wf in v.faces.items() if wf.kind == "split"]) == 1
    assert parts["G5g-grey"]["verdict"] == GL.FAIL


def test_one_vertex_buffer_means_every_attribute(fold, tmp_path):
    """The R5c review: G5c-map's ONE VERTEX BUFFER compared POSITION and the targets alone, while the look gates read
    TEXCOORD_0 / COLOR_0 off primitive 0 for every face -- a primitive with its own was judged on values no viewer shows
    it with. Every attribute is held to primitive 0's accessor now (``primitives_not_one_vertex_buffer``)."""
    cap, path, _q = fold

    def own_uv(g, b):
        for m in g["meshes"]:
            prims = m["primitives"]
            if len(prims) > 1 and "TEXCOORD_0" in prims[1]["attributes"]:
                uv = GP.accessor(g, b, prims[1]["attributes"]["TEXCOORD_0"]) + 0.25
                prims[1]["attributes"] = dict(prims[1]["attributes"],
                                              TEXCOORD_0=GP._add_accessor(g, b, uv, 5126, "VEC2"))
                return
        raise AssertionError("no mesh with two primitives")
    p = _fold_glb(path, tmp_path / "own_uv.glb", own_uv)
    g, b = _gltf_io.read_glb(p)
    assert not all(GP.PropMesh(g, b, i).shared for i in range(len(g["meshes"])) if "primitives" in g["meshes"][i])
    r = GP.gate_cast(cap, p, None, controls=False)
    assert r["map"]["by_kind"].get("primitives_not_one_vertex_buffer", 0) >= 1 and not r["verdict"]["map"]
    assert GP.gate_cast(cap, path, None, controls=False)["verdict"]["map"], "the faithful cast holds it"


def test_g5h_is_n_a_only_where_the_gate_itself_finds_nothing_to_fold(tmp_path):
    """The R5c review: G5h's population was the WRITER's fold quads, so a writer that dropped the fold left G5h n/a
    (S8's ef261 cast passed every part). Its n/a is NATIVE now: THE FOLD WORLD written with the fold off has quad-keys
    the gate itself sees split (shown by the second triangle alone; drawn whole with the second back) -- G5h FAILS
    there; the same world folded passes; a cast with nothing to fold stays n/a (``test_g5h_is_n_a_without_a_fold``)."""
    w, _q = TL._fold_world(FOLD_ROWS)
    cap = w.cap()
    _c, pl, trs, frames = TL._plan_args(cap)
    lp = TL.L.plan(cap, pl, trs, frames, effect=211, fold=False)
    keys = CAM.camera_track(cap.camera)[0]
    g, blob = GLB.cast_document(keys, effect=211, props=functools.partial(
        P.attach, pl=pl, trs=trs, key_frames=frames, look=lp.look()))
    path = GLB.write(g, blob, tmp_path / "nofold.glb")
    path.with_name("nofold.view.json").write_text(json.dumps({"props": P.manifest_block(pl, trs, g, look=lp)}),
                                                  encoding="utf-8")
    N = GL.Native(cap, path)
    assert not N.fold_recs
    h = GL.part_fold(N)
    assert h["verdict"] == GL.FAIL and h["native"]["n"] > 0 and h["native"]["split"] and h["native"]["drawn_back"], h
    cap2, path2, _q2 = _fold_cast(tmp_path, name="folded")
    h2 = GL.part_fold(GL.Native(cap2, path2))
    assert h2["verdict"] == GL.PASS and h2["native"]["n"] == 0, h2["native"]


def test_the_gates_own_cast_writes_no_fold_and_leaves_g5h_n_a(tmp_path):
    """THE GATE'S OWN CAST is built on the grey cast's mesh, which carries no fold: on a world the gate natively sees
    split, G5h leaves it n/a (it judges a WRITER's fold) while the same mesh read as a written cast FAILS."""
    w, _q = TL._fold_world(FOLD_ROWS)
    cap = w.cap()
    _pl, grey_glb, grey_side = _written(cap, tmp_path, "grey")
    N = GL.Native(cap, grey_glb)
    grey = GL.read_view(N, grey_glb, grey_side)
    assert GL.part_fold(N, grey)["verdict"] == GL.FAIL and GL.fold_native(N)["n"] > 0
    S = GL.standin(N, grey)
    assert S.source == "standin" and GL.part_fold(N, S)["verdict"] == GL.NA
