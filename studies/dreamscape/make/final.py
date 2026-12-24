"""The plate's full-size pictures, one after another from one scene: python3 final.py [spp] [what ...]

    key    everything but the light that falls from the sky (4 texels a game px)
    sky    that light alone, white
    where  the world point and the object behind every texel, for the cutter
    eyes   the places with eyes, once half shut and once shut
    breath the last bed with the one asleep in it, BREATHS times from breathed out to breathed in
    night  what is different in the night when all is asleep: one hat more, and half the night gone from the thimble
Everything goes to out/F_*.npy; a second run of one part leaves the others alone.
"""
from __future__ import annotations

import json
import sys

import bpy
import numpy as np

import bed
import hats
import kit
import layout as L
import plate
import road
import sewing

S = float(L.S)
BREATHS = 8
SLEEP_BOX = None                                                # filled in below: where on the canvas the lump moves


def eye_boxes():
    """(name, (x0, y0, x1, y1)) in game px round every pair of eyes, whole px, with room for a feather."""
    out = []
    for k, h in enumerate(hats.HATS):
        if h[8]:
            out.append((f"hat{k}", hats.eyes_at(h)))
    for nm, side in (("L", L.BED_L), ("R", L.BED_R)):
        e = bed.eyes_under(side)
        out += [(f"bed{nm}0", e[:2]), (f"bed{nm}1", e[2:])]
    boxes = []
    for name, two in out:
        c = np.array([L.canvas(*e[0])[:2] for e in two])
        rx = max(e[1] for e in two) / L.PX + 4
        ry = max(e[2] for e in two) / L.PX + 4
        boxes.append((name, (int(np.floor(c[:, 0].min() - rx)), int(np.floor(c[:, 1].min() - ry)),
                             int(np.ceil(c[:, 0].max() + rx)), int(np.ceil(c[:, 1].max() + ry)))))
    return boxes


def sleep_box():
    s = L.SLEEPER
    q = []
    for a in np.linspace(-420, 380, 30):
        for t in np.linspace(-240, 250, 20):
            for b in (0, 1):
                y = float(L.height(s["x"] + a, s["z"] + t)) + float(L.lump(s["x"] + a, s["z"] + t, b))
                q.append(L.canvas(s["x"] + a, y, s["z"] + t)[:2])
    q = np.array(q)
    return (int(np.floor(q[:, 0].min())) - 3, int(np.floor(q[:, 1].min())) - 4, int(np.ceil(q[:, 0].max())) + 3, int(np.ceil(q[:, 1].max())) + 3)


def both(st, tag, spp, box, sky_spp=None):
    out = []
    for p in ("key", "sky"):
        plate.light(st, p)
        out.append(st.render(f"{tag}_{p}", spp if p == "key" else (sky_spp or spp), S, box=box, save=False).astype(np.float16))
    return out


def save(name, **kw):
    np.savez(L.OUT / f"F_{name}.npz", **kw)
    print("saved", name, flush=True)


def shut(k):
    """Every eye at ``k`` of its height (1 open, 0 shut)."""
    for ob in bpy.data.objects:
        if ob.type != "MESH" or not (ob.name.startswith("eye") or ob.name.startswith("undereye")):
            continue
        me = ob.data
        if "open" not in ob:
            c = np.empty(len(me.vertices) * 3, np.float64)
            me.vertices.foreach_get("co", c)
            ob["open"] = c.tolist()
        c = np.array(ob["open"]).reshape(-1, 3)
        m = c.mean(0)
        c[:, 2] = m[2] + (c[:, 2] - m[2]) * max(k, .02) - (0 if k > 0 else 0)
        me.vertices.foreach_set("co", c.ravel())
        me.update()
        ob.hide_render = k <= 0


def breathe(st, b, step_x):
    """The quilt with its sleeper breathing in by b."""
    L.BREATH = b
    x = np.arange(road.X0, road.X1, step_x)
    s = np.concatenate([np.linspace(0, 0.03, 5)[:-1], np.linspace(0.03, 0.97, 132), np.linspace(0.97, 1.0, 5)[1:],
                        1 + np.linspace(0, 0.16, 9)[1:], 1 + np.linspace(0.16, 1.0, 46)[1:]])
    P, _ = road.surface(*np.meshgrid(x, s))
    me = bpy.data.objects["quilt"].data
    assert len(me.vertices) == P.shape[0] * P.shape[1], (len(me.vertices), P.shape)
    me.vertices.foreach_set("co", kit.to_bl(P.reshape(-1, 3)).ravel())
    me.update()


def night_boxes():
    x, y, z = hats.foot(hats.MAGE)
    c0, r0, _ = L.canvas(x, y, z)
    r1 = L.canvas(x, y + hats.MAGE[2], z)[1]
    col, T, tall, r = sewing.THIMBLE
    t = L.at(col, T)
    c, up, _ = L.canvas(t[0], t[1] + tall, t[2])
    w = r / L.PX
    return dict(hat=(int(c0) - 30, int(r1) - 10, int(c0) + 66, int(r0) + 10), thimble=(int(c - w) - 6, int(up - w * .5) - 6, int(c + w) + 6, int(up + w * .5) + 6))


def night(st, spp):
    plate.light(st, "key")
    del st.shine                                                 # the new things shine too: count again
    before = set(bpy.data.objects)
    hats.hat(st, hats.MAGE, 22, hats.materials())
    for ob in set(bpy.data.objects) - before:
        if ob.type == "LIGHT":
            bpy.data.objects.remove(ob)
        elif ob.name.startswith("eye"):
            ob.hide_render = True                                # it is asleep
    old = bpy.data.objects["night"]
    sky = old.data.materials[0]
    for n in ("night", "thimblein"):
        bpy.data.objects.remove(bpy.data.objects[n])
    col, T, tall, r = sewing.THIMBLE
    c = L.at(col, T, 4)
    st.lathe("thimblein", [(r * .80, tall * .36), (r * .86, tall * .5), (r * .90, tall - 64), (r * .92, tall - 30), (r * .96, tall - 3), (r * 1.0, tall - 3)], c,
             kit.metal("silverin2", sewing.K.oklch(.56, .05, 285), .40), 96)
    q, a = np.linspace(0, 1, 24), np.linspace(0, 2 * np.pi, 64, endpoint=False)
    P = np.stack([np.stack([k * r * .855 * np.cos(a), np.full(64, tall * .47) + 4 * np.sin(k * 15), k * r * .855 * np.sin(a)], -1) for k in q]) + c
    uv = np.stack([np.stack([.5 + .46 * k * np.cos(a), .5 + .46 * k * np.sin(a)], -1) for k in q])
    idx = np.arange(24 * 64).reshape(24, 64)
    nx = np.roll(idx, -1, 1)
    st.mesh("night2", P.reshape(-1, 3), np.stack([idx[:-1].ravel(), nx[:-1].ravel(), nx[1:].ravel(), idx[1:].ravel()], 1)[:, ::-1], sky, uv.reshape(-1, 2))
    out = {}
    for n, b in night_boxes().items():
        plate.light(st, "key")
        w = st.where("night_" + n, S, box=b)
        new = [k for k, v in st.names.items() if v.endswith("22") or "22_" in v]
        out[f"{n}_id"] = np.isin(w[..., 3].astype(int), new)
        out[f"{n}_key"], out[f"{n}_sky"] = both(st, "n", spp, b)
        out[f"{n}_box"] = np.array(b)
    save("night", **out)


if __name__ == "__main__":
    spp = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    what = sys.argv[2:] or ["key", "sky", "where", "eyes", "breath"]
    st = plate.build(fine=True, name="F")
    if "where" in what:
        plate.light(st, "key")
        st.where("w", S)
        json.dump({str(k): v for k, v in st.names.items()}, open(L.OUT / "F_names.json", "w"))
        print("saved where", flush=True)
    if "eyes" in what:
        for k, tag in ((.42, "half"), (0, "shut")):
            shut(k)
            save(f"eyes_{tag}", **{f"{n}_{p}": a for n, b in eye_boxes() for p, a in zip(("key", "sky"), both(st, "e", spp, b))})
        shut(1)
    if "breath" in what:
        box = sleep_box()
        ims = []
        for k in range(BREATHS):
            breathe(st, .5 - .5 * np.cos(np.pi * k / (BREATHS - 1)), 9.0)
            ims.append(both(st, "b", spp, box))
        save("breath", key=np.stack([a for a, _ in ims]), sky=np.stack([b for _, b in ims]), box=np.array(box))
        breathe(st, 0.0, 9.0)
    if "night" in what:
        night(st, spp)
    for p in ("key", "sky"):
        if p in what:
            plate.light(st, p)
            st.render(p, spp if p == "key" else max(20, spp * 6 // 10), S)
