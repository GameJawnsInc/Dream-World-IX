"""The plate: the road and all that stands on it, in front of nothing (the skies are other layers).

It is drawn twice from one scene. ``key``: the lamp of the waking world, the warm light from the left, the lit things. ``sky``:
only the light that falls from the sky on the road's back, in white; the game lays it over the plate as three pictures whose
colours come and go, so the light on the quilt wanders the way the dyes above do.
"""
from __future__ import annotations

import bpy

import bed
import hand
import hats
import kit
import layout as L
import loose
import quilt as Q
import road
import sewing
import thread

PARTS = "road bedL bedR hats sewing hand loose thread".split()
FROM_SKY = (0.55, 0.42, 0.78)


def build(fine=True, parts=PARTS, name="plate", steps=None):
    Q.SWIRLS[:] = hats.swirls()
    st = kit.Stage(name)
    st.sky((.52, .50, .80), (.20, .30, .42), 0.5)
    st.key = [st.sun((-0.62, 0.70, -0.42), (1.0, .93, .82), 3.0, 5)]
    st.back = [st.sun(FROM_SKY, (1.0, 1.0, 1.0), 2.3, 12)]
    if "road" in parts:
        road.build(st, *(steps or ((9.0, 1.15) if fine else (18.0, 2.6))))
    if "bedL" in parts:
        bed.build(st, L.BED_L, True, False)
    if "bedR" in parts:
        bed.build(st, L.BED_R, False, True)
    for m in (hats, sewing, hand, loose, thread):
        if m.__name__ in parts:
            m.build(st)
    light(st, "key")
    return st


def light(st, which):
    """``key``: everything but the light from the sky; ``sky``: that light alone."""
    key = which == "key"
    for ob in bpy.data.objects:
        if ob.type == "LIGHT":
            ob.hide_render = (ob in st.back) if key else (ob not in st.back)
    if not hasattr(st, "shine"):
        st.shine = []
        for m in bpy.data.materials:
            if not m.use_nodes:
                continue
            for n in m.node_tree.nodes:
                if n.type == "EMISSION":
                    st.shine.append((n.inputs["Strength"], n.inputs["Strength"].default_value))
                elif n.type == "BSDF_PRINCIPLED" and n.inputs["Emission Strength"].default_value:
                    st.shine.append((n.inputs["Emission Strength"], n.inputs["Emission Strength"].default_value))
        w = [n for n in st.world.node_tree.nodes if n.type == "BACKGROUND"]
        st.shine += [(n.inputs["Strength"], n.inputs["Strength"].default_value) for n in w]
    for sock, v in st.shine:
        sock.default_value = v if key else 0.0
