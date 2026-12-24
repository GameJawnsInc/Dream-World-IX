"""A stretch of the road without its colours, for the showcase page: python3 clay.py x0 y0 x1 y1 [spp]   (canvas px) -> out/clay.npz

The same scene as the finals, every surface in one plain pale stuff, both lights on. Four texels a game px, at the canvas's rows.
"""
from __future__ import annotations

import sys

import bpy
import numpy as np

import kit
import layout as L
import plate


def main(x0, y0, x1, y1, spp=48):
    st = plate.build(name="clay")
    for ob in bpy.data.objects:
        if ob.type == "LIGHT":
            ob.hide_render = False
    m = bpy.data.materials.new("clay")
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (.70, .66, .60, 1)
    b.inputs["Roughness"].default_value = .85
    st.sc.view_layers[0].material_override = m
    a = st.render("clay", spp, float(L.S), box=(x0, y0, x1, y1), save=False)
    a = kit.squeeze(a, (y1 - y0) * L.S)
    np.savez_compressed(L.OUT / "clay.npz", a=a.astype(np.float16), box=np.array([x0, y0, x1, y1]))
    print("clay", a.shape, flush=True)


if __name__ == "__main__":
    main(*map(int, sys.argv[1:]))
