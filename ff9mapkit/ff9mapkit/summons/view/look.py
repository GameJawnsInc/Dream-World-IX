r"""THE LOOK -- what each prop face WEARS in the cast: its texture page and CLUT, its uv, its stored colour and the
class Memoria draws it in, read off the packets the game drew. R5c of ``studies/summon-viewing-export/PLAN.md``.

This module is the look's PLAN (:func:`plan` -> :class:`LookPlan`): per written prop face what it wears, per binding
its page decoded once, the counts, guards and disclosures -- and its WRITER (:class:`PropLook`, ``LookPlan.look()``),
which spends the plan in the cast ``.glb`` through ``props.Look``'s seam (THE GLB below).

THE EXACT-TIE LAW (:func:`exact_ties`)
-------------------------------------
A tie (``props.Draw.ties``: face -> packet, matched within 1 px by THE TIE ORDER) is binding truth only when the
packet's corners EQUAL the kit's integer projection of the face (``props.project``), corner for corner, on a KEY
row (a draw a track shows). Draw.ties is not changed; exactness is a filter. Exact ties are 97.2-100% of ties on the
nine; the inexact (1 px) ones carry a non-dominant binding 4,294 of 4,789 times on ef251 and 5,844 of 7,539 on Ark,
and a modal over ALL ties binds 182 faces from 1 px ties alone (ef251 6, Ark 176) -- so they are counted, never read.

THE GATE-EXACT FALLBACK (the writer's half of the S1 gate rule)
---------------------------------------------------------------
A face with NO exact tie on any shown draw, whose corners nonetheless EQUAL a polygon packet of the draw's row
(the whole row, as the gate's exact test reads it, every corner in front of the eye), takes its look from those
matches -- unless it is an ALIAS: a single-sided face whose screen winding is back (y-down cross of its first three
corners <= 0) is culled by the plugin, so a packet at its corners is another face's (THE ALIAS RULE, gate_look).
The game DREW such a face exactly -- a coincident face claimed the packet in Draw.ties (each packet is claimed once)
-- and the look gate's G5g-grey (a) fails a writer that leaves a face the game drew exactly unbound. ONE packet per
face-draw (THE OWN-WINDOW RULE, R5c review): of the coincident packets, the draw's own window's first (by arena
offset) where it holds one, else the row's first -- a packet of another GEOM's draw at the same corners is that
draw's (Ark's 0x119b4c face 165, a textured FT3, wore 0x132d50's untextured ADD127 G3 packet: the whole-row read took
both, counted the draw twice and the arena offset broke the 2-2 tie). Counted apart (``faces.fallback``,
``face_draws.fallback``); the exact ties alone decide every other face.

THE MODAL LAW
-------------
A face wears the modal ``(tpage & 0x19F, CLUT, depth, uv per corner, raw, drawn class)`` over its exact face-draws
(the fallback's where it has none). Ties break by the earliest key row, then the lowest arena offset. Off-modal
face-draws are counted per attribute (``face_draws.off_modal``) and disclosed. Measured on the gate's instrument,
grey faces set apart: binding 99.839-100%, uv 99.839-100%, drawn class 96.870-100%; raw 0 on the nine.

THE COLLAPSED-DRAW RULE (R5c S4, :func:`_live`): a COLLAPSED face-draw -- every triangle the GPU draws of it of zero
area, so it draws no pixel (the GTE's clamp folds a face far off screen onto one point) -- equals the projection of
any face collapsed there, so its exactness vouches for nothing. The modal is taken over a face's LIVE face-draws; only
a face with none falls back to its collapsed ones (``faces.collapsed_only``, disclosed: ef186 4, Ark 19 -- 6 on
exact ties, 13 bound by THE GATE-EXACT FALLBACK -- 0 elsewhere). Collapsed exact face-draws are counted
(``face_draws.collapsed``: 984 / 375 / 0 / 300 / 828 / 264 / 1,729 / 0 / 23,829 in the nine's order, ef211 ... Ark)
and still count as off-modal where they differ. Measured: it moves ONE face's modal on the nine -- Ark 0x113c30's
face 19, drawn once collapsed on the 15bpp page 0x116 (row 1071, all four corners on (1023, -1024)) and once live
on 0x96 / 0x3f00 (row 1072): the earliest-row tie-break wrote it 15bpp, which no gate-exact sighting backs (S3's
open item: Ark's 15bpp faces 65 on the writer's basis against 64 on the gate's); it now wears the page it was
SEEN on, and Ark writes the gate's 64.

THE DRAWN-CLASS LAW and THE WALK STATE (:func:`drawn_classes`, the Memoria port)
------------------------------------------------------------------------------
A face's class is the one Memoria DRAWS, not the packet's own: Memoria batches every primitive into one mesh per
KEY (page + CLUT + ADD/SUB + filter bits, never the add abr), and a mesh takes the alpha of the FIRST primitive that
made it (``SFXMesh.Setup``), so a semi prim draws at the alpha of the first prim of its key this push: abr 0/1/3 ADD
at 63/127/31 (:data:`ABR_ALPHA`), abr 2 SUB, opaque 128 (:data:`OPA_ALPHA`). The meshes reset at each frame and at
every DR_AREA (0xE4) and DR_MOVE (0xE7), which push them. An untextured prim's abr is THE WALK STATE: the DR_TPAGE
(0xE1) page and abr in walk order over ``cap.prims``, persisting across rows (static in ``SFXKey``, never reset);
textured prims never change it (``SFXKey.GetABRTex`` reads the prim's own tpage). Untextured semi prims before any
E1 are counted (``guards.untextured_before_e1``). The packet's own class reads 78.29% on Shiva against the drawn
one; 1,005 (ef227), 6,204 (ef038) and 6,671 (Ark) semi packets are drawn at another abr's alpha. The gap-word
reading (the 8-byte E1 tail before a packet) finds 0 of ef227's 536 SUB face-draws; the walk state finds all 536.

THE SUB LAW
-----------
A face whose MODAL class is SUB carries ``sub``: ``first`` when most of its exact face-draws fall on frames whose sub
order is 0 (SUB flushed before OPA and ADD: it subtracts from the battle scene alone, which the cast lacks), else
``after``. The add-on hides ``first`` and draws ``after`` as the stand-in B(1-F). A SUB face-draw on a face of
another modal class is OFF-modal: the face is drawn in its modal class there, counted in ``sub.off_modal`` (first /
after by its own frame's order) and disclosed. The sub order is the effect's (:func:`play_settings`), Ark's swapped
mid-cast (:data:`ARK_SUB_SWAP`, :func:`sub_order_at`). On the nine no face is SUB-modal: ef227's 536 SUB face-draws
fall on 160 untextured ADD127 faces, Ark's 25,804 on 832 faces (25,492 sub-first) -- the branch is CI-only.

THE GREY LAW (:func:`route_of`)
------------------------------
A face no exact packet vouches for keeps R5b's grey body, ``unbound`` (never drawn exactly, or within 1 px only:
``faces.inexact_only``). EVERY face whose modal binding is 15bpp (depth 2, or the reserved 3) stays grey too,
``15bpp``, its ``route`` naming what Memoria samples there (``SFXMesh.GetTexture`` by way of
:mod:`~ff9mapkit.summons.render_target`): ``BLUR`` when the page x < ``render_target.BLUR_X``; otherwise
``render_target.cell_route``'s verdict -- NEVER_VRAM: the census reads' kinds (``GENERATED``, ``BACKGROUND``, joined
by ``+``); READS_VRAM: ``VRAM``; ``MIXED``, ``UNREAD``, ``UNPORTED``, ``UNMEASURED`` as named. No route is decoded
here: a VRAM or MIXED route stays grey and says so (R6 decodes it). A binding whose decode raises
:class:`~ff9mapkit.summons.texture.TextureError` (Memoria's IndexOutOfRange) greys its faces as ``unbound`` and counts
them (``guards.decode_error``). On the nine every 15bpp face is GENERATED: ef227 64 faces / 4,522 exact face-draws,
ef429 72 / 4,176, ef251 143 / 9,295, Ark 64 / 2,956 (one of Ark's 15bpp face-draws collapsed, on a face THE
COLLAPSED-DRAW RULE wears on the 8bpp page it was seen on).

THE PAGE IMAGE and THE REFERENCE-FRAME LAW
------------------------------------------
One whole 256x256 RGBA page per binding ``(tpage & 0x19F, CLUT)``, decoded by :func:`texture.vram_page_rgba`
(Memoria's flat addressing and its ``<< 3`` codec) ONCE, from :func:`vram.replay`'s end-of-row VRAM at the row of
the binding's FIRST exact face-draw on a face wearing it (its frame is declared on the image). Per binding, over its
SIGHTINGS: its ``span`` (first to last), and over the key rows of the span, inside the union of the wearing faces'
uv boxes, how often the page ``changes`` and how many ``versions`` it shows; its ``face_draws`` and how many of them
are ``frozen`` (the replay at their row differs from the image inside their face's uv box; a sighting before the
frame is judged once the page is decoded). Animated texels are shown frozen (R8): 54.4% of the nine's face-draws
overall.

THE SIGHTINGS (R5c S5, :func:`_sightings`): a binding's face-draws are every shown draw's face WEARING it whose
integer corners EQUAL a textured packet of the row carrying the binding -- the WHOLE row, as the look gate's exact
test reads it, so a coincident packet another face claimed in Draw.ties counts -- every corner in front of the eye,
never an ALIAS; its exact ties are among them. Measured: the exact ties alone started Ark's 0097_3d80 / 0097_3d40 at
frames 228 / 230 where the game drew them on a wearing face's corners from 226 (G5f-anim's span not covered: S4); on
the sightings both start at 226, and 16 images of the nine count more face-draws (ef251 0x9a_3e00 76,795 -> 81,034;
Ark 0x97_3d40 20,155 -> 20,637) -- no frame, frozen share past 0.6 pp, or other count moves.

THE STORED COLOUR and THE ARITY RULE
------------------------------------
A face's colour is the container face's own per corner (flat ``rgb``, or the gouraud colour-pool words; the
creature's container), at the FACE's arity whatever arity its packets are drawn at: a flat face writes its one
colour at every corner, a gouraud face its pool words. Face-draws whose packet arity differs are counted
(``face_draws.arity_mismatch``: ef227 37, ef186 17, Ark 7,107, 0 elsewhere) and disclosed.

THE SCALE (:func:`vscale`) and THE CUTOUT (:data:`THRESHOLD`)
------------------------------------------------------------
A material's vertex scale is ``COLOR_DATA[col_intensity] x a_eff / 255``: ``a_eff`` the mesh alpha a raw or
untextured prim keeps and a modulated textured prim doubles (``SFXMesh.GetShadeAlpha``) -- so raw is in the material
key. The opaque shader discards a texel whose alpha is under the effect's ``_Threshold``: 0.0295, or 0.05 when the
effect's ``col_threshold`` is set (id 86 alone).

THE KNEE (a disclosed viewer difference)
----------------------------------------
Memoria saturates each VERTEX's colour, ``clip(rgb x _Color x a)``, then interpolates; a viewer clamps the
interpolated attribute. ``face_draws.knee`` counts the exact gouraud face-draws whose centroid differs by more than
:data:`KNEE_MAX` /255 (their packet's own colours, their drawn alpha, their own raw bit): ef211 929, ef227 1,720,
ef186 645, ef179 140, ef251 24,196, ef261 651, Ark 48,052; 0 on ef038 and ef429.

THE FADE LAW (R5c S8, :func:`fade_runs`; ``plan(..., fade=True)``, the default -- the export writes it)
----------------------------------------------------------------------------------------------------
The game fades and flashes a prop per DRAW: its packets carry the stored colour times one factor. Per shown draw, k =
the median of packet / stored over its exact ties' channels whose STORED value is at least :data:`FADE_MIN_CHANNEL`
(a dark channel's ratio is noise), both sides at the face's corners (THE ARITY RULE: a flat packet's word 0 at every
corner, a gouraud face's pool words); permille = round(1000 k), clamped to 0 .. :data:`FADE_MAX`. A draw with no
qualifying channel HOLDS its node's previous k (1000 at the node's first key). Per node the shown keys' permille are
written as change-only ``[frame, permille]`` runs, the node's first shown key always (``props.look.fade``, keyed by
the node's name as the document names it), which the add-on keys CONSTANT on the object that renders the node and
multiplies into each look material's vertex factor. The colour stays the STORED colour in COLOR_0 (THE STORED
COLOUR): a plain glTF viewer shows it unfaded. Measured ([C], k per draw over all ties): the +-1 share of packet
channels from the stored colour alone to one k per draw, ef227 18.7 -> 94.5%, ef429 6.9 -> 100%, ef038 67.7 -> 96.8%,
Ark 52.4 -> 66.4%; change-only keys 295 / 1,205 / 55 / 116 / 51 / 168 / 665 / 7 / 3,082 in the nine's order.
``counts["fade"]`` holds the plan's own numbers (nodes, shown node-keys, faded ones, the keys written, the draws that
held, and over the look faces' exact face-draws how many match their drawn colour within one byte on every channel
at their draw's written k): disclosure 7 tells them.

THE FOLD WEIGHT LAW (R5c S9, :class:`FoldPlan`; ``plan(..., fold=True)``, the default -- the export writes it)
------------------------------------------------------------------------------------------------------------
The plugin culls a quad on its FIRST triangle (``c0 c1 c2``) and the GPU then draws the SECOND (``c1 c3 c2``)
unculled, so where a non-planar culled quad folds on screen a viewer that culls each triangle shows a half the game
did not draw (an A event: the quad untied, its second triangle front -- its first back or edge-on) or hides one it
drew (a B event: the quad tied, its second triangle back). Per shown draw, through the kit's integer GTE, a culled
quad of its family in view (every corner in front of the eye, its box on the PSX plane) with an A or a B event on
any key of a track of that family mesh -- (family, MIRRORED) -- is a FOLD QUAD there (``|cross| >=``
``props.INFORMATIVE_CROSS`` on the second triangle; ``tied`` is ``Draw.ties``, the 1 px tie). ``props._family_mesh``
writes its second triangle on its material's double-sided ``|fold`` twin on a copy ``c3'`` of ``c3``, with one
POSITION morph target moving ``c3'`` onto ``c1`` (``fold_q<face>``); each track keys that target's weight STEP: 1 on
a shown key whose draw does not tie the quad (collapsed: nothing shown), 0 where it ties it (the second triangle
shown either side, as the GPU draws it); hidden keys hold. NEVER in a family whose mesh carries snapshot targets
(plain or exploded): a collapse delta is not snapshot-invariant, so R5b's fold split stands there, counted in
``fold.refused_families`` / ``refused_quads`` (disclosure 11); a multi-bone quad whose ``c1`` and ``c3`` lie on two
bones is refused the same way (no morph collapses it). Measured ([F], the kit's integer GTE): fold quads -- the
targets -- 7 / 33 / 8 / 18 / 470 / 19 / 330 on ef227 / 186 / 179 / 038 / 251 / 261 / Ark, at most 70 on one mesh,
none refused (no exploded family and no plain mesh with snapshot targets holds one). Its price, disclosed: R1'S
LEFTOVER, quads the game drew while the kit's integer first triangle is back or edge-on (ef251 1,390, Ark 263 [F]) --
the viewer shows their second triangle alone where it has area and is shown (a fold quad's two-sided twin, any other
quad's single-sided triangle only front), else nothing (the R5c review: ef227's 27 all edge-on both ways;
``leftover_shown`` / ``leftover_nothing``). ``counts["fold"]`` holds the plan's own numbers; the sidecar's
``props.look.fold`` its five counts.

THE COUNTS (:meth:`LookPlan.block`, the sidecar's ``props.look``)
---------------------------------------------------------------
``faces`` by kind (``fallback``: bound by THE GATE-EXACT FALLBACK; ``unbound`` includes ``inexact_only`` and a
failed decode's faces; ``collapsed_only``: THE COLLAPSED-DRAW RULE's); ``routes`` (15bpp faces by route);
``face_draws`` on the exact ties of shown draws (``exact``, ``inexact``, ``collapsed``, ``15bpp`` packets, ``classes``
drawn -- every one of :data:`CLASS_NAMES`, zeros included --, ``arity_mismatch``, ``knee``; ``fallback`` the
fallback's own; ``nocull_back_undrawn``, THE FLAG RULE's no-cull faces in view shown back by their integer winding and
tied to no packet: [B]'s 234 / 11 / 63 on ef179 / ef251 / Ark) and
``off_modal`` per attribute on the look materials (vram / none), the fallback's included (``off_modal_fallback`` its
part: never under-disclose); ``sub`` (SUB-modal faces first / after, their ``minority``, and the ``off_modal`` SUB
face-draws); ``lacking`` (textured packets in unidentified windows on key rows, on a binding no written face wears,
and how many bindings: R7); ``guards`` -- ``raw`` (exact raw textured face-draws), ``stp_clear`` (texels inside the
semi-transparent faces' uv triangles at each page's frame whose colour word is non-zero with STP clear: a PSX GPU
draws them opaque, Memoria blends them), ``untextured_before_e1``, ``mesh_overflow`` (exact face-draws on a prim a
batch overflow keeps from being drawn), ``misfit_draws`` (shown draws none of whose exact face-draws on a vram face
wear that face's binding: ef211 row 151, ef038 row 246, Ark row 587 and 40 more), ``decode_error`` (faces greyed by
a failed decode), ``blur_point`` (exact ties on the blur / point-filtered quads 0x44 / 0x48 / 0x4C, left out: none on
the nine), ``replay_diverged`` (pages decoded on a row where the replay's sha is not the run's: G5b holds it 0).

THE GLB (:class:`PropLook`, the writer: R5c S4)
----------------------------------------------
``props.attach`` spends the plan through THE LOOK SEAM. :meth:`PropLook.begin` appends, AFTER the creature's (its
image, texture, material and sampler indices hold), one whole-page PNG per binding (Pillow, the creature's path),
named :data:`IMAGE_NAME` with extras ``ff9_tpage`` / ``ff9_clut`` / ``ff9_depth`` / ``ff9_frame``, one texture
each, and ONE sampler, :data:`SAMPLER` (LINEAR / CLAMP_TO_EDGE: Memoria filters every prop code bilinearly), at
``len(samplers)`` -- never a fixed index: a camera-only cast has no sampler 0. Each corner is keyed ``(u, v, r, g,
b)`` (``vram``), ``(r, g, b)`` (``none``) or ``()`` (grey), so THE FIRST-KEY LAW copies a vertex only where its
corners differ; its TEXCOORD_0 is ``((u + 0.5) / 256, (v + 0.5) / 256)`` (``texture.uv_texcoord``; Memoria's
TexParam), its COLOR_0 the STORED colour / 255 with alpha 1 (FLOAT VEC4), and a grey or unused vertex white at uv
0 (the importer multiplies COLOR_0 into Base Color). One material per :meth:`FaceLook.material_key`, named
``ff9_prop_`` + the key: ``doubleSided`` the no-cull flag; metallic 0, roughness 1, the page as
``baseColorTexture``; alphaMode by THE CUTOUT (textured OPA MASK 0.5 -- depth order for plain viewers; the add-on
rebuilds alpha-over with ``ff9_alpha_cut`` -- untextured OPA OPAQUE, ADD / SUB BLEND); a grey face R5b's grey body
(``ff9_placeholder``); extras ``ff9_look`` 1, ``ff9_texture``, ``ff9_route``, ``ff9_blend``, ``ff9_alpha``,
``ff9_textured``, ``ff9_raw``, ``ff9_vscale``, ``ff9_alpha_cut``, ``ff9_sub``, ``ff9_colour_space`` "gamma" (every
key on every look material, None where it does not apply). Every refusal is a :class:`LookError`, which
``cast.export_cast`` names ``--no-look`` for.

THE MEMORIA PORT (the owner's decision 1: "Port with MIT notice")
----------------------------------------------------------------
THE DRAWN-CLASS LAW's batching (:func:`drawn_classes`), THE WALK STATE, the PLAY_PARAM entries and the settings
SFX.Play reads (:data:`PLAY_PARAM`, :func:`play_settings`), and Ark's sub-order swap are ported from Memoria's
``Assembly-CSharp`` (revision 6b8bb2d5; every rule is cited inline by file and line AT THAT REVISION -- the local
clone's working tree carries our s48 probe in SFXRender.cs, 7 lines from Add on, and is not what is cited):
``Global/SFXRender/SFXRender.cs`` (Update, Add, GetMesh, DR_TPAGE / DR_AREA / DR_MOVE, PushCommandBuffer),
``Global/SFXKey.cs`` (the mesh key), ``Global/SFXMesh/SFXMesh.cs`` (Setup, GetShadeAlpha, AbrAlphaData, ColorData,
_Threshold, the array limits) and ``Global/SFX/SFX.cs`` (playParam, Play, UpdatePlugin's Ark swap). Memoria's licence
(its ``LICENSE``, shipped as ``LICENSES/Memoria.txt``):

    The MIT License (MIT)

    Copyright (c) 2017 Albeoris

    Permission is hereby granted, free of charge, to any person obtaining a copy
    of this software and associated documentation files (the "Software"), to deal
    in the Software without restriction, including without limitation the rights
    to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
    copies of the Software, and to permit persons to whom the Software is
    furnished to do so, subject to the following conditions:

    The above copyright notice and this permission notice shall be included in all
    copies or substantial portions of the Software.

    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
    FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
    AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
    LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
    OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
    SOFTWARE.

The study's ``studies/custom-summons/headless/raster.py`` (FrameBuilder) is the same path ported line for line, and
the look gate's oracle; this port is held equal to it on every claimed prop packet of the nine (R5c S3's proof).

Provenance: committable CODE. It reads a capture of the user's own run; decoded pages are Square-Enix content and
reach only the local cast. Pure Python, stdlib only (Pillow is the writer's, for the PNG).
"""
from __future__ import annotations

import hashlib
import struct
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from statistics import median
from typing import Callable, Dict, List, Mapping, Optional, Sequence, Set, Tuple

from ...models._gltf_io import FLOAT
from .. import container as EC
from .. import render_target as RT
from .. import texture as T
from . import props as P
from . import vram as V

__all__ = [
    "ABR_ALPHA", "OPA_ALPHA", "COLOR_DATA", "THRESHOLD", "PLAY_PARAM", "PLAY_PARAM_LEN", "PLAY_BITS", "FIRE_MULTI",
    "DEFAULT_SUB_ORDER", "DEFAULT_COL_INTENSITY", "EF_ARK", "EF_STOP", "ARK_SUB_SWAP", "MESH_MAX", "KNEE_MAX",
    "PLANE", "SCOPE", "IMAGE_NAME", "KINDS", "GREY_FACE", "SAMPLER", "MATERIAL_EXTRAS", "LookError", "play_settings",
    "sub_order_at", "PacketLook", "packet_look", "Drawn", "drawn_classes", "exact_ties", "FaceLook", "route_of", "vscale", "knee",
    "stored_colours", "Binding", "LookPlan", "PropLook", "plan", "FADE_MIN_CHANNEL", "FADE_MAX", "FADE_ONE",
    "fade_ratios", "fade_permille", "fade_fits", "fade_runs", "FOLD_COUNTS", "FoldPlan", "fold_event",
]

# ================================================================ the Memoria constants (THE MEMORIA PORT)
#: ``SFXMesh.AbrAlphaData`` (SFXMesh.cs:941-946): a semi-transparent mesh's vertex alpha, by the abr of the prim that
#: made it -- abr 0/1/3 draw ADD at 63/127/31, abr 2 SUB at 127
ABR_ALPHA = (63, 127, 127, 31)
#: ``SFXMesh.Setup`` (SFXMesh.cs:90-93): an opaque mesh's alpha
OPA_ALPHA = 128
#: ``SFXMesh.ColorData`` (SFXMesh.cs:52-55): the shader's ``_Color``, by ``SFX.colIntensity``
COLOR_DATA = (1.0, 1.5, 2.0)
#: the opaque shader's ``_Threshold`` (SFXMesh.cs:267): by ``SFX.colThreshold`` 0 / 1
THRESHOLD = (0.0295, 0.05)

# SFX's static constructor (SFX.cs:19-28): the playParam terms. Memoria's own comments name A1 the add order and O1
# the threshold, but SFX.Play reads bit 29 as colThreshold and bit 28 as addOrder (SFX.cs:1958-1959) -- the code is
# what runs, so A1 sets the 0.05 threshold (id 86) and O1 the add order (id 490). M1 (bit 30) is "Unused": no reader.
_S1, _S2, _S3 = 1, 2, 3                         # the sub order, + 1 (0 = the default, 2: SUB last)
_C1, _C2, _C3 = 4, 8, 12                        # the colour intensity, + 1, << 2 (0 = the default, 2: x 2.0)
_M1 = 1 << 30
_A1 = 1 << 29
_O1 = 1 << 28

#: ``SFX.playParam`` (SFX.cs:29-542), every non-zero entry of Memoria's 511-entry table as Memoria writes it (an id
#: absent here is 0). SFX.Play reads bits 0-1 (sub order), 2-3 (colour intensity), 28 (add order) and 29 (threshold):
#: :data:`PLAY_BITS`; the study's ``raster.PLAY_PARAM`` holds those bits alone, and the look gate compares the two.
# generated-from: Memoria@6b8bb2d5 by hand
PLAY_PARAM: Dict[int, int] = {
    0: _C1 + _S1, 2: _C1 + _S1, 4: _C1, 6: _C1, 7: _C1 + _S1, 11: _M1 + _S3, 14: _S3, 26: _S3, 42: _M1 + _S3,
    56: _S3, 57: _M1, 62: _C1, 70: _C1 + _S1, 71: _C1 + _S1, 72: _C1 + _S1, 76: _M1, 77: _C1, 78: _S3, 79: _S3,
    86: _A1, 125: _S3, 127: _S3, 134: _C1 + _S1, 140: _S3, 150: _M1 + _C2, 151: _C1, 152: _C1, 159: _C1 + _S1,
    178: _M1, 179: _S2, 184: _M1, 186: _M1, 188: _S1, 205: _M1, 211: _M1, 212: _C1 + _S1, 213: _C1 + _S1,
    214: _C1 + _S1, 218: _C1, 219: _C1, 220: _C1, 227: _S1, 228: _S2, 231: _M1 + _C1, 233: _M1, 237: _M1,
    381: _M1 + _C2 + _S1, 406: _S1, 420: _C1 + _S1, 421: _M1, 424: _S1, 446: _M1 + _S2, 447: _M1, 490: _O1 + _S2,
    502: _M1, 510: _M1,
}
#: the length of Memoria's table: SFX.Play plays an id at or past it as Fire__Multi (SFX.cs:1939-1940)
PLAY_PARAM_LEN = 511
#: ``SpecialEffect.Fire__Multi`` (Memoria/Data/Battle/SpecialEffect.cs:9)
FIRE_MULTI = 70
#: the playParam bits SFX.Play reads (SFX.cs:1946-1959)
PLAY_BITS = 0x3000000F
#: ``SFX.defaultSubOrder`` / ``SFX.defaultColIntensity`` (SFX.cs:544-546)
DEFAULT_SUB_ORDER, DEFAULT_COL_INTENSITY = 2, 2
#: ``SpecialEffect.Ark__Full`` / ``Stop`` (SpecialEffect.cs:101, 29)
EF_ARK, EF_STOP = 381, 149
#: ``SFX.UpdatePlugin`` (SFX.cs:607-613): Ark's sub order is set to 2 at frame 1004 and back to 0 at 1193
ARK_SUB_SWAP: Tuple[Tuple[int, int], ...] = ((1004, 2), (1193, 0))

# SFXKey.cs:97-113: the mesh-key bits
_HAS_TEXTURE = 0x8000
_ABR_ADD = 0x800000
_ABR_SUB = 0x1000000
_FILTER_POINT = 0x2000000
_FILTER_BILINEAR = 0x4000000
_LINE_POLYGON = 0x8000000
_FULL_BLUR = 0x20000000
#: ``SFXRender.MESH_MAX`` (SFXRender.cs:791): the meshes one frame can make
MESH_MAX = 64
# SFXMesh.cs:987-991: a mesh's index / vertex arrays and the frame's shared position / uv / colour arrays
_INDICES_MAX, _VERTICES_MAX = 21000, 14000
_POS_MAX, _TEX_MAX, _COL_MAX = 22000, 19300, 10000

# SFXRender.Add (SFXRender.cs:210-293), per ``code & 0xFC``: (how the key is made, the tpage word -- the CLUT is
# word 2's high half throughout -- the filter bits, vertices, indices, colour words, uv words). How: "tex"
# GetABRTex (the prim's own tpage), "sprite" GetCurrentABRTex (the walk-state page), "flat" GetCurrentABR, "line"
# GetCurrentABR | LINE_POLYGON. The counts are what SFXMesh's Poly*/Line*/Sprite/Tile append (SFXMesh.cs:340-930)
_ADD: Dict[int, Tuple[str, int, int, int, int, int, int]] = {
    0x20: ("flat", 0, 0, 3, 3, 1, 0),                               # POLY_F3   (SFXRender.cs:212-218)
    0x24: ("tex", 4, 0, 3, 3, 1, 3),                                # POLY_FT3  (219-221, 340-345)
    0x28: ("flat", 0, 0, 4, 6, 1, 0),                               # POLY_F4   (223-227, 331-337)
    0x2C: ("tex", 4, 0, 4, 6, 1, 4),                                # POLY_FT4  (228-230, 362-368)
    0x30: ("flat", 0, 0, 3, 3, 3, 0),                               # POLY_G3   (231-237)
    0x34: ("tex", 5, 0, 3, 3, 3, 3),                                # POLY_GT3  (238-240, 333-338)
    0x38: ("flat", 0, 0, 4, 6, 4, 0),                               # POLY_G4   (241-245, 324-330)
    0x3C: ("tex", 5, 0, 4, 6, 4, 4),                                # POLY_GT4  (246-249, 354-360)
    0x40: ("line", 0, 0, 2, 2, 1, 0),                               # LINE_F2   (250-256)
    0x44: ("tex", 4, _FILTER_BILINEAR | _FULL_BLUR, 4, 6, 1, 4),    # PolyBFT4  (257-259, 370-376)
    0x48: ("tex", 5, _FILTER_BILINEAR | _FULL_BLUR, 4, 6, 4, 4),    # PolyBGT4  (260-262, 378-384)
    0x4C: ("tex", 4, _FILTER_POINT, 4, 6, 1, 4),                    # POLY_FT4, point-filtered (263-265)
    0x50: ("line", 0, 0, 2, 2, 2, 0),                               # LINE_G2   (266-272)
    0x60: ("flat", 0, 0, 4, 6, 1, 0),                               # TILE      (273-275, 405-426)
    0x64: ("sprite", 0, _FILTER_BILINEAR, 4, 6, 1, 4),              # SPRT      (276-278, 386-403)
    0x68: ("flat", 0, 0, 4, 6, 1, 0),                               # TILE_1    (279-281)
    0x70: ("flat", 0, 0, 4, 6, 1, 0),                               # TILE_8    (282-284)
    0x74: ("sprite", 0, _FILTER_BILINEAR, 4, 6, 1, 4),              # SPRT_8    (285-287)
    0x78: ("flat", 0, 0, 4, 6, 1, 0),                               # TILE_16   (288-290)
    0x7C: ("sprite", 0, _FILTER_BILINEAR, 4, 6, 1, 4),              # SPRT_16   (291-293)
}
_DR_TPAGE, _DR_AREA, _DR_MOVE = 0xE1, 0xE4, 0xE7

# ================================================================ the look's own constants
#: THE KNEE: a gouraud face-draw is counted when its centroid differs by more than this many /255
KNEE_MAX = 16
#: THE FADE LAW: a draw's k reads the channels whose STORED value is at least this (packet / stored of a dark channel
#: is noise) ...
FADE_MIN_CHANNEL = 16
#: ... and a run's permille lies in 0 .. FADE_MAX (k up to 4: the sidecar validator's bound, ``manifest._FADE_MAX``)
FADE_MAX = 4000
#: ... an unfaded key (k = 1), the permille a node holds before its first qualifying draw
FADE_ONE = 1000
#: the PSX plane the plugin draws on (px): THE FLAG RULE's count reads a face in view on it ([B]'s survey)
PLANE = (320, 240)
#: THE FOLD WEIGHT LAW's sidecar counts (``props.look.fold``; ``manifest._FOLD_COUNTS``)
FOLD_COUNTS = ("quads", "targets", "weighted_tracks", "refused_families", "refused_quads")
#: the look's measured scope (disclosure 15): the casts its laws and bars were measured on
SCOPE = {"roll": 0, "caster": "player"}
#: a prop page image's name: its binding (tpage & 0x19F, CLUT)
IMAGE_NAME = "ff9_prop_page_%04x_%04x"
#: a face's look kinds (``FaceLook.kind``): ``vram`` (a decoded page), ``none`` (untextured), ``15bpp`` and
#: ``unbound`` (grey placeholders: THE GREY LAW)
KINDS = ("vram", "none", "15bpp", "unbound")
#: the classes' names (``Drawn.name``) the counts use
CLASS_NAMES = ("OPA", "ADD63", "ADD127", "ADD31", "SUB")
#: THE PAGE IMAGE's sampler: LINEAR / CLAMP_TO_EDGE (Memoria filters every prop code bilinearly but the point-filtered
#: 0x4C, which no tied prop packet uses), appended at ``len(samplers)`` (the creature's NEAREST / REPEAT is untouched)
SAMPLER = {"magFilter": 9729, "minFilter": 9729, "wrapS": 33071, "wrapT": 33071}
#: every look material's extras, in order (each present on every look material, None where it does not apply)
MATERIAL_EXTRAS = ("ff9_look", "ff9_texture", "ff9_route", "ff9_blend", "ff9_alpha", "ff9_textured", "ff9_raw",
                   "ff9_vscale", "ff9_alpha_cut", "ff9_sub", "ff9_colour_space")
#: the route words of a NEVER_VRAM cell's census reads, in the order a route joins them
_ROUTE_KINDS = ("GENERATED", "BACKGROUND", "BLUR")
_VERDICT_ROUTE = {RT.READS_VRAM: "VRAM", RT.MIXED: "MIXED", RT.UNREAD: "UNREAD", RT.UNPORTED_VERDICT: "UNPORTED",
                  RT.UNMEASURED: "UNMEASURED"}


class LookError(P.LookRefusal):
    """Every refusal of the look (a ``ValueError``; ``cast.py`` re-raises it naming ``--no-look``)."""


# ================================================================ the settings (SFX.Play)
def play_settings(effect: int) -> dict:
    """``SFX.Play`` (SFX.cs:1937-1959): the render-order and colour settings one effect runs under -> ``{sub_order,
    col_intensity, col_threshold, add_order}``. An id at or past the table's end plays as Fire__Multi (SFX.cs:1939-1940);
    a sub order or colour intensity of 0 in the table is the default (2 / 2)."""
    effect = int(effect)
    if effect < 0:
        raise LookError("effect %d: a special effect id is never negative" % effect)
    p = PLAY_PARAM.get(FIRE_MULTI if effect >= PLAY_PARAM_LEN else effect, 0)
    sub, col = p & 3, (p >> 2) & 3
    return {"sub_order": DEFAULT_SUB_ORDER if sub == 0 else sub - 1,
            "col_intensity": DEFAULT_COL_INTENSITY if col == 0 else col - 1,
            "col_threshold": (p >> 29) & 1, "add_order": (p >> 28) & 1}


def sub_order_at(effect: int, frame: int) -> int:
    """The sub order Memoria pushes ``effect``'s frame ``frame`` under: the effect's own (:func:`play_settings`), Ark's
    swapped mid-cast (:data:`ARK_SUB_SWAP`, SFX.cs:607-613). 0 flushes SUB first (SFXRender.cs:469-485)."""
    so = play_settings(effect)["sub_order"]
    if int(effect) == EF_ARK:
        for f, s in ARK_SUB_SWAP:
            if frame >= f:
                so = s
    return so


# ================================================================ the packets
@dataclass(frozen=True, slots=True)
class PacketLook:
    """One polygon packet's look (codes 0x20-0x3C): its code bits, its OWN abr (a textured packet's tpage bits 5-6;
    -1 untextured: THE WALK STATE decides), its tpage / CLUT words, its texture ``depth`` (the tpage's mode, bits 7-8:
    0 4bpp, 1 8bpp, 2 15bpp, 3 reserved; -1 untextured), uv per corner, and colour per corner -- a flat packet's word
    0 at every corner, a gouraud packet's words before each corner (``gouraud`` says which: THE ARITY RULE)."""
    code: int
    textured: bool
    gouraud: bool
    semi: bool
    raw: bool
    abr: int
    tpage: int
    clut: int
    depth: int
    uv: Tuple[Tuple[int, int], ...]
    colours: Tuple[Tuple[int, int, int], ...]

    @property
    def binding(self) -> Optional[Tuple[int, int]]:
        """``(tpage & 0x19F, CLUT)`` -- the CLUT 0 at 15bpp, where no palette is read -- or None untextured."""
        if not self.textured:
            return None
        return (self.tpage & 0x19F, 0 if self.depth == 2 else self.clut)


def _rgb(w: int) -> Tuple[int, int, int]:
    return (w & 0xFF, (w >> 8) & 0xFF, (w >> 16) & 0xFF)


def packet_look(body: bytes) -> Optional[PacketLook]:
    """A returned packet body -> its :class:`PacketLook`, or None for anything but a polygon 0x20-0x3C (the blur and
    point-filtered quads 0x44 / 0x48 / 0x4C carry no look the cast writes: ``guards.blur_point``). The layout: the
    screen corners at ``props.PACKET_XY``; the uv word after each corner, the CLUT in the first uv word's high half
    and the tpage in the second's (word 2 / word 4 FT, word 5 GT); a gouraud colour in the word before each corner,
    a flat one in word 0."""
    if len(body) < 4:
        return None
    code = body[3]
    base = code & 0xFC
    if base > 0x3C or base not in P.PACKET_XY:
        return None
    xy = P.PACKET_XY[base]
    tex = bool(code & 4)
    n = len(body) // 4
    if max(xy) + (1 if tex else 0) >= n:
        return None
    w = struct.unpack_from("<%dI" % n, body)
    gour = bool(code & 0x10)
    if tex:
        uvw = [x + 1 for x in xy]
        uv = tuple((w[i] & 0xFF, (w[i] >> 8) & 0xFF) for i in uvw)
        clut, tpage = w[uvw[0]] >> 16, w[uvw[1]] >> 16
        depth, abr = (tpage >> 7) & 3, (tpage >> 5) & 3
    else:
        uv, clut, tpage, depth, abr = (), 0, 0, -1, -1
    cols = tuple(_rgb(w[x - 1]) for x in xy) if gour else (_rgb(w[0]),) * len(xy)
    return PacketLook(code, tex, gour, bool(code & 2), bool(code & 1) and tex, abr, tpage, clut, depth, uv, cols)


# ================================================================ THE DRAWN-CLASS LAW (the Memoria port)
@dataclass(frozen=True, slots=True)
class Drawn:
    """The class Memoria draws a prim in: the mesh it lands in (textured, blend OPA / ADD / SUB, its alpha)."""
    textured: bool
    blend: str
    alpha: int

    @property
    def name(self) -> str:
        """``OPA`` / ``SUB`` / ``ADD<alpha>`` (the counts' class names, :data:`CLASS_NAMES`)."""
        return self.blend if self.blend != "ADD" else "ADD%d" % self.alpha


_DRAWN: Dict[Tuple[bool, str, int], Drawn] = {}


def _drawn(textured: bool, blend: str, alpha: int) -> Drawn:
    k = (textured, blend, alpha)
    d = _DRAWN.get(k)
    if d is None:
        d = _DRAWN[k] = Drawn(textured, blend, alpha)
    return d


def _page_bits(tpage: int) -> int:
    """``((tpage & 0x1F) | (tpage >> 2 & 0x60)) << 16`` (SFXKey.cs:7, 34): page x / y in bits 16-20, depth 21-22."""
    return ((tpage & 0x1F) | ((tpage >> 2) & 0x60)) << 16


def drawn_classes(cap, effect: int, *, rows: Optional[Dict[int, List[int]]] = None
                  ) -> Tuple[Dict[int, Drawn], Dict[str, int]]:
    """THE DRAWN-CLASS LAW over a whole capture: one walk over every row's ``cap.prims`` in capture order (the order
    ``SFX_GetPrim`` handed them back) -> ``(prim index -> Drawn, guards)`` for every polygon prim (``props.PACKET_XY``)
    a mesh draws. The guards: ``untextured_before_e1`` (untextured semi prims before any DR_TPAGE: THE WALK STATE's
    default 0, or a previous cast's), ``overflow_rows`` (frames whose batch overflows the 64-mesh pool or a mesh /
    frame array: the C# throws out of ``SFXRender.Update``, so the rest of the frame and every mesh not yet pushed is
    never drawn -- those prims get no class), ``overflow_prims`` (the polygon prims that lost their class so).
    ``rows`` (row -> its ``cap.prims`` indices in order) spares the walk building it again."""
    effect = int(effect)
    out: Dict[int, Drawn] = {}
    guards = {"untextured_before_e1": 0, "overflow_rows": 0, "overflow_prims": 0}
    page = abr = 0                                  # SFXKey.currentTexPage / currentTexABR: statics (SFXKey.cs:121-123)
    seen_e1 = False
    if rows is None:
        rows = defaultdict(list)
        for i, (row, _otz, _body) in enumerate(cap.prims):
            rows[row].append(i)
    for row in sorted(rows):
        meshes: Dict[int, list] = {}                # SFXRender.Update: fresh mesh lists every frame (SFXRender.cs:61-70)
        made = 0                                    # ... and the 64-mesh pool, refilled only there (58-60)
        gpos = gtex = gcol = 0                      # SFXMesh.GPosIndex / GTexIndex / GColIndex (71-73)
        unpushed: List[int] = []
        for at, i in enumerate(rows[row]):
            body = cap.prims[i][2]
            code = body[3] if len(body) >= 4 else 0
            spec = _ADD.get(code & 0xFC)
            if spec is None:
                if code == _DR_TPAGE:               # SFXRender.cs:297-301 -> 421-424: SFXKey.SetCurrentTPage
                    tp = struct.unpack_from("<I", body)[0] & 0xFFFF
                    page, abr = _page_bits(tp), (tp >> 5) & 3
                    seen_e1 = True
                elif code in (_DR_AREA, _DR_MOVE):  # SFXRender.cs:432-434, 448-456: PushCommandBuffer
                    meshes, unpushed = {}, []
                continue
            how, tpw, flt, nv, ni, ncol, ntex = spec
            n = len(body) // 4
            if how in ("tex", "sprite") and max(2, tpw) >= n:
                continue                            # a body too short for its own layout: nothing to batch
            if how == "tex":                        # SFXKey.GetABRTex (SFXKey.cs:32-45): the prim's own tpage
                clut, tp = struct.unpack_from("<I", body, 8)[0] >> 16, struct.unpack_from("<I", body, 4 * tpw)[0] >> 16
                tmp = (tp >> 5) & 3
                key = _page_bits(tp) | clut | _HAS_TEXTURE | flt   # `num >> 5 == 2` never holds: the CLUT is in
            elif how == "sprite":                   # SFXKey.GetCurrentABRTex (19-30) | FILTER_BILINEAR (SFXRender.cs:393)
                tmp = abr
                key = page | (struct.unpack_from("<I", body, 8)[0] >> 16) | _HAS_TEXTURE | flt
            else:                                   # SFXKey.GetCurrentABR (11-17): THE WALK STATE
                tmp = abr
                key = _LINE_POLYGON if how == "line" else 0
                if code & 2 and not seen_e1:
                    guards["untextured_before_e1"] += 1
            if code & 2:
                key |= _ABR_SUB if tmp == 2 else _ABR_ADD
            m = meshes.get(key)                     # SFXRender.GetMesh (559-604): this push's mesh of the key ...
            fault = False
            if m is None:
                if made == MESH_MAX:                # ... else one from the pool: meshEmpty runs dry (598-599)
                    fault = True
                else:
                    made += 1
                    tex = bool(key & _HAS_TEXTURE)
                    blend = ("OPA", "ADD", "SUB")[min((key >> 23) & 3, 2)]
                    if code & 2 and effect == EF_STOP and key == 0xD78000:
                        blend = "SUB"               # SFXMesh.Setup (SFXMesh.cs:87-88): Stop's black sprite, SFX_SUB_GT
                    alpha = ABR_ALPHA[tmp] if code & 2 else OPA_ALPHA     # SFXMesh.Setup (83-93): the FIRST prim's
                    m = meshes[key] = [_drawn(tex, blend, alpha), 0, 0]
            if not fault:                           # the arrays SFXMesh appends to (SFXMesh.cs:987-991)
                fault = (m[1] + nv > _VERTICES_MAX or m[2] + ni > _INDICES_MAX or gpos + nv > _POS_MAX
                         or gtex + ntex > _TEX_MAX or gcol + ncol > _COL_MAX)
            if fault:                               # the C# throws out of Update: no final push (SFXRender.cs:88)
                guards["overflow_rows"] += 1
                guards["overflow_prims"] += len(unpushed)
                for j in unpushed:
                    del out[j]
                guards["overflow_prims"] += sum(1 for j in rows[row][at:]
                                                if len(cap.prims[j][2]) >= 4 and (cap.prims[j][2][3] & 0xFC) in P.PACKET_XY)
                break
            m[1] += nv
            m[2] += ni
            gpos, gtex, gcol = gpos + nv, gtex + ntex, gcol + ncol
            if (code & 0xFC) in P.PACKET_XY:
                out[i] = m[0]
                unpushed.append(i)
    return out, guards


# ================================================================ THE EXACT-TIE LAW
def _scr(cap, pl, d, memo: Optional[dict]) -> List[Tuple[int, int, int]]:
    """A draw's vertices through the kit's integer GTE (``props.project``), memoised per row in ``memo``."""
    fam = pl.families[d.family]
    return P._memo_project(cap.camera[d.row], d.block, fam, pl.positions[d.record], memo, d.record)


def exact_ties(cap, pl, d, cache: Optional[dict] = None) -> Dict[int, int]:
    """THE EXACT-TIE LAW: the subset of ``d.ties`` (face -> ``cap.prims`` index) whose packet corners EQUAL the
    kit's integer projection of the face, corner for corner. ``cache`` is a projection memo for ``d``'s row."""
    fam = pl.families[d.family]
    scr = _scr(cap, pl, d, cache)
    out = {}
    for fi, pi in d.ties.items():
        if P.packet_corners(cap.prims[pi][2]) == tuple((scr[v][0], scr[v][1]) for v in fam.corners[fi]):
            out[fi] = pi
    return out


# ================================================================ a face's look
@dataclass(frozen=True)
class FaceLook:
    """What one prop face wears. ``kind`` (:data:`KINDS`): ``vram`` -- page ``tpage`` (& 0x19F) through ``clut``,
    texture ``depth`` (the tpage's mode: 0 4bpp, 1 8bpp), ``uv`` per corner; ``none`` -- untextured; ``15bpp`` -- grey,
    ``route`` naming what Memoria samples (THE GREY LAW); ``unbound`` -- grey, no exact packet vouches for it. The
    drawn class (``textured``, ``blend``, ``alpha``) and ``raw`` are the modal packet's; ``sub`` is THE SUB LAW's
    (``first`` / ``after`` on a SUB-modal face, else None); ``fallback`` says THE GATE-EXACT FALLBACK bound it."""
    kind: str
    tpage: int = 0
    clut: int = 0
    depth: int = -1
    uv: Tuple[Tuple[int, int], ...] = ()
    blend: str = ""
    alpha: int = 0
    textured: bool = False
    raw: bool = False
    sub: Optional[str] = None
    route: Optional[str] = None
    fallback: bool = False

    @property
    def grey(self) -> bool:
        return self.kind in ("15bpp", "unbound")

    @property
    def cls(self) -> str:
        """The drawn class's name (``OPA`` / ``ADD<alpha>`` / ``SUB``), or ``-`` on an unbound face."""
        if not self.blend:
            return "-"
        return self.blend if self.blend != "ADD" else "ADD%d" % self.alpha

    @property
    def binding(self) -> Optional[Tuple[int, int]]:
        return (self.tpage, self.clut) if self.kind in ("vram", "15bpp") else None

    def material_key(self, no_cull: bool) -> str:
        """The material this face wears: ``<cull>|<kind>|<class>|<raw>|<tpage>|<clut>|<sub>`` -- raw ``raw`` / ``mod``
        (THE SCALE: a raw and a modulated face never share one vertex scale); a 15bpp key carries its route in place
        of the CLUT; ``-`` where a field does not apply (an untextured face's page, an unbound face's all)."""
        cull = "nocull" if no_cull else "cull"
        if self.kind == "unbound":
            return "|".join((cull, "unbound", "-", "-", "-", "-", "-"))
        tex = self.kind in ("vram", "15bpp")
        return "|".join((cull, self.kind, self.cls, "raw" if self.raw else "mod",
                         "%04x" % self.tpage if tex else "-",
                         (self.route or "-") if self.kind == "15bpp" else "%04x" % self.clut if tex else "-",
                         self.sub or "-"))


#: an unbound face's look
GREY_FACE = FaceLook("unbound")


def route_of(effect: int, tpage: int) -> str:
    """THE GREY LAW's route for a 15bpp page: ``BLUR`` left of ``render_target.BLUR_X`` (``SFXKey.IsBlurTexture``,
    SFXKey.cs:82-85: render_target rule 1, the previous frame's screen, never the target); otherwise from
    ``render_target.cell_route`` at the page origin -- NEVER_VRAM: its census reads' kinds joined by ``+``
    (GENERATED, BACKGROUND), READS_VRAM: ``VRAM``, MIXED / UNREAD / UNPORTED / UNMEASURED as named."""
    x, y = (tpage & 0xF) * 64, ((tpage >> 4) & 1) * 256
    if x < RT.BLUR_X:
        return "BLUR"
    cr = RT.cell_route(effect, (x, y))
    if cr.verdict != RT.NEVER_VRAM:
        return _VERDICT_ROUTE[cr.verdict]
    kinds = {r.kind for r in cr.reads}
    return "+".join([k for k in _ROUTE_KINDS if k in kinds] + sorted(kinds - set(_ROUTE_KINDS)))


def vscale(color: float, textured: bool, alpha: int, raw: bool) -> float:
    """THE SCALE: ``color x a_eff / 255``, ``a_eff`` the mesh alpha a raw or untextured prim keeps and a modulated
    textured prim doubles, at most 255 (``SFXMesh.GetShadeAlpha``, SFXMesh.cs:931-939)."""
    a = alpha if (raw or not textured) else min(255, alpha << 1)
    return color * a / 255.0


def knee(colours: Sequence[Tuple[int, int, int]], scale: float) -> float:
    """THE KNEE at a face-draw's centroid, in /255: the mean of the per-vertex clipped colour (Memoria saturates each
    vertex, then interpolates) against the clipped mean (a viewer clamps after interpolating), worst channel."""
    n = len(colours)
    worst = 0.0
    for ch in range(3):
        v = [c[ch] / 255.0 * scale for c in colours]
        worst = max(worst, abs(sum(min(1.0, x) for x in v) / n - min(1.0, sum(v) / n)) * 255.0)
    return worst


def fade_ratios(stored: Sequence[Tuple[int, int, int]], packet: Sequence[Tuple[int, int, int]]) -> List[float]:
    """THE FADE LAW's evidence of one exact face-draw: packet / stored per channel whose STORED value is at least
    :data:`FADE_MIN_CHANNEL`, corner by corner -- both sides at the FACE's corners (THE ARITY RULE: ``stored_colours``
    and ``PacketLook.colours`` already are: a flat side's one colour at every corner)."""
    return [p[c] / s[c] for s, p in zip(stored, packet) for c in range(3) if s[c] >= FADE_MIN_CHANNEL]


def fade_permille(k: float) -> int:
    """THE FADE LAW's integer: round(1000 k), clamped to 0 .. :data:`FADE_MAX`."""
    return max(0, min(FADE_MAX, int(round(1000.0 * k))))


def fade_fits(stored: Sequence[Tuple[int, int, int]], packet: Sequence[Tuple[int, int, int]], permille: int) -> bool:
    """Whether a face-draw's packet colour is its stored colour at ``permille`` within one byte on every channel of
    every corner (min(255, round(stored x k)): the packet is a byte)."""
    k = permille / 1000.0
    return all(abs(p[c] - min(255, round(s[c] * k))) <= 1 for s, p in zip(stored, packet) for c in range(3))


def fade_runs(keys: Sequence[Tuple[int, Optional[int]]]) -> List[Tuple[int, int]]:
    """THE FADE LAW's runs of one node: its SHOWN keys in order as ``(frame, permille)`` -- permille None where the
    draw has no qualifying channel: it HOLDS the node's previous permille (:data:`FADE_ONE` at its first key) -> the
    change-only ``(frame, permille)`` runs, the node's first shown key always written."""
    out: List[Tuple[int, int]] = []
    held = FADE_ONE
    for frame, pm in keys:
        pm = held if pm is None else int(pm)
        if not out or pm != out[-1][1]:
            out.append((int(frame), pm))
        held = pm
    return out


def _in_view(pts: Sequence[Sequence[int]]) -> bool:
    """A face in view through the kit's integer GTE (THE FOLD WEIGHT LAW's, [F]'s survey): every corner in front of the
    eye and its box meeting the PSX plane."""
    if any(p[2] <= 0 for p in pts):
        return False
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return not (max(xs) < 0 or min(xs) >= PLANE[0] or max(ys) < 0 or min(ys) >= PLANE[1])


def fold_event(pts: Sequence[Sequence[int]], tied: bool) -> Optional[str]:
    """THE FOLD WEIGHT LAW's event of one culled quad at one shown draw -- its four corners through the kit's integer
    GTE ``(x, y, z)`` in face order, whether the draw ties it -> ``"A"`` (untied, its second triangle ``c1 c3 c2``
    front by at least ``props.INFORMATIVE_CROSS``, its first back or edge-on: a culling viewer shows a half the game
    did not draw), ``"B"`` (tied, its second triangle back by at least that: a culling viewer hides a half the game
    drew), or None -- also for a quad out of view (:func:`_in_view`)."""
    if not _in_view(pts):
        return None
    c2 = P._cross((pts[1], pts[3], pts[2]))
    if tied:
        return "B" if c2 <= -P.INFORMATIVE_CROSS else None
    return "A" if c2 >= P.INFORMATIVE_CROSS and P._cross(pts) <= 0 else None


@dataclass(frozen=True)
class FoldPlan:
    """THE FOLD WEIGHT LAW of one family mesh (``Placement.families`` index, MIRRORED or not): its fold ``quads`` (face
    indices, ascending) -- each one morph target, ``fold_q<face>``, in this order (``props._family_mesh``)."""
    quads: Tuple[int, ...]

    def weights(self, d) -> Tuple[float, ...]:
        """A SHOWN draw's weight per fold quad: 1.0 (collapsed) where the draw does not tie the quad, 0.0 where it
        does (``Draw.ties``)."""
        return tuple(0.0 if q in d.ties else 1.0 for q in self.quads)


def stored_colours(container: bytes, fam: P.Family) -> List[Tuple[Tuple[int, int, int], ...]]:
    """THE STORED COLOUR, per face of ``fam`` per corner, at the FACE's arity (THE ARITY RULE): a flat face's ``rgb``
    at every corner, a gouraud face's colour-pool words (``& 0xFFFFFF``) corner by corner."""
    g = EC.parse_geom(container, fam.geom)
    out = []
    for f in fam.faces:
        if "col" in f:
            o = g.base + g.meshes[f["mesh"]].p_colors
            out.append(tuple(tuple(container[o + 4 * k:o + 4 * k + 3]) for k in f["col"]))
        else:
            out.append((tuple(f["rgb"]),) * len(f["v"]))
    return out


@dataclass(frozen=True)
class Binding:
    """One decoded page (THE PAGE IMAGE): ``(tpage, clut)`` with its ``depth`` in bits per texel (4 / 8), the ``row``
    and ``frame`` it was decoded at (THE REFERENCE-FRAME LAW: its first exact face-draw on a face wearing it), its
    ``span`` (first and last frame of its SIGHTINGS), and over the span's keys inside the wearing faces' uv boxes how
    often the page ``changes`` and how many ``versions`` it shows; its ``face_draws`` (sightings) and how many are
    ``frozen``; its image ``name``."""
    tpage: int
    clut: int
    depth: int
    row: int
    frame: int
    span: Tuple[int, int]
    changes: int
    versions: int
    face_draws: int
    frozen: int
    name: str


@dataclass
class LookPlan:
    """THE PLAN (:func:`plan`): per written family (``Placement.families`` index) each face's :class:`FaceLook` and
    its stored colour per corner; the decoded :class:`Binding` list and their pages (``images``: name -> 256 * 256 *
    4 RGBA bytes, row 0 = VRAM line TY); the effect's ``settings``; the ``counts`` (:meth:`block`'s sections);
    the ``disclosures`` (one sentence per count this cast has) and ``notes``; ``families``: each written family's
    ``Family.key`` (GEOM base, exploded) -> its index, how :class:`PropLook` finds a family's faces; ``fade`` (THE FADE
    LAW, R5c S8): each track's name (``PropTrack.name``, unstamped) -> its change-only ``(frame, permille)`` runs, None
    when the plan was made without it; ``folds`` (THE FOLD WEIGHT LAW, R5c S9): each family mesh ``(Placement.families
    index, MIRRORED)`` with a fold -> its :class:`FoldPlan`, None when the plan was made without it."""
    faces: Dict[int, List[FaceLook]]
    stored: Dict[int, List[Tuple[Tuple[int, int, int], ...]]]
    bindings: List[Binding]
    images: Dict[str, bytes]
    settings: dict
    counts: dict
    disclosures: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    fade: Optional[Dict[str, List[Tuple[int, int]]]] = None      # S8: THE FADE LAW
    folds: Optional[Dict[Tuple[int, bool], FoldPlan]] = None     # S9: THE FOLD WEIGHT LAW
    families: Dict[Tuple[int, bool], int] = field(default_factory=dict)

    def look(self) -> "PropLook":
        """The writer of this plan: ``props.attach(..., look=plan.look())`` (THE GLB)."""
        return PropLook(self)

    @property
    def look_materials(self) -> int:
        """Faces wearing a look material (``vram`` or ``none``): THE GAMMA CAST's test."""
        f = self.counts["faces"]
        return f["vram"] + f["none"]

    @property
    def view_transform(self) -> str:
        """THE GAMMA CAST: ``Raw`` on a look cast with at least one look material, ``Standard`` otherwise (an
        all-grey look cast -- ef429 -- imports as R5b's did)."""
        return "Raw" if self.look_materials > 0 else "Standard"

    def block(self, names: Optional[Mapping[str, str]] = None) -> dict:
        """The sidecar's ``props.look`` block (validated by ``manifest`` from R5c S5). ``names``: each track's name ->
        its node's name in the document (``props.manifest_block`` passes the view-only stamped names): the ``fade``
        runs are keyed by it, as ``props.nodes`` and the add-on read them (None: the plan's own track names)."""
        c = self.counts
        images = {b.name: {"tpage": "%#x" % b.tpage, "clut": "%#06x" % b.clut, "depth": b.depth, "frame": b.frame,
                           "span": list(b.span), "changes": b.changes, "versions": b.versions,
                           "face_draws": b.face_draws, "frozen": b.frozen} for b in self.bindings}
        out = {"version": 1, "settings": dict(self.settings), "images": images,
               "faces": dict(c["faces"]), "routes": dict(c["routes"]),
               "face_draws": {k: (dict(v) if isinstance(v, dict) else v) for k, v in c["face_draws"].items()},
               "sub": {k: (dict(v) if isinstance(v, dict) else v) for k, v in c["sub"].items()},
               "lacking": dict(c["lacking"]), "guards": dict(c["guards"])}
        if self.fade is not None:                       # THE FADE LAW (S8): node -> change-only [frame, permille]
            fade = {}
            for node, runs in self.fade.items():
                if names is not None and node not in names:
                    raise LookError("the fade names node %s, which the document does not hold" % node)
                fade[names[node] if names is not None else node] = [[int(f), int(p)] for f, p in runs]
            out["fade"] = fade
        if self.folds is not None:                      # THE FOLD WEIGHT LAW (S9): its five counts
            out["fold"] = {k: int(c["fold"][k]) for k in FOLD_COUNTS}
        return out


# ================================================================ THE GLB: the writer (props.Look's seam)
def _png(rgba: bytes) -> bytes:
    """A 256 x 256 RGBA page -> PNG bytes through Pillow's default ``save(format="PNG")`` (the creature's path,
    ``models/gltf.py``); row 0 is the page's v 0 (glTF's v runs down: no flip)."""
    import io

    from PIL import Image
    bio = io.BytesIO()
    Image.frombytes("RGBA", (256, 256), bytes(rgba)).save(bio, format="PNG")
    return bio.getvalue()


def _class_of(name: str) -> Tuple[str, int]:
    """A class name (:data:`CLASS_NAMES`) -> (blend, the mesh alpha): OPA 128, ADD<alpha>, SUB at abr 2's 127."""
    if name == "OPA":
        return "OPA", OPA_ALPHA
    if name == "SUB":
        return "SUB", ABR_ALPHA[2]
    if name.startswith("ADD") and name[3:].isdigit():
        return "ADD", int(name[3:])
    raise LookError("a look material key names no drawn class: %r" % name)


class PropLook(P.Look):
    """THE GLB (module docstring): ``props.Look``'s seam spent on a :class:`LookPlan` -- its page images (once,
    :meth:`begin`), each corner's key (``(u, v, r, g, b)`` / ``(r, g, b)`` / ``()``: THE FIRST-KEY LAW copies a
    vertex only where its corners differ), each face's material (:meth:`FaceLook.material_key`; the material is a
    function of the key alone) and the vertices' TEXCOORD_0 and COLOR_0. Every refusal is a :class:`LookError`."""

    def __init__(self, lp: LookPlan):
        self.lp = lp
        self.color = float(lp.settings["color"])
        self.threshold = float(lp.settings["threshold"])
        self._tex: Dict[Tuple[int, int], int] = {}          # binding -> its texture index in this document
        self._fam: Dict[int, int] = {}                      # id(Family) -> its index in the plan

    # ---- the plan's faces, by the Family object props hands the seam
    def _index(self, fam: P.Family) -> int:
        fi = self._fam.get(id(fam))
        if fi is None:
            fi = self.lp.families.get(fam.key)
            if fi is None or fi not in self.lp.faces:
                raise LookError("the look holds no plan for family %#x%s" % (fam.geom, " (exploded)" if fam.exploded
                                                                            else ""))
            if len(self.lp.faces[fi]) != len(fam.faces) or len(self.lp.stored[fi]) != len(fam.faces):
                raise LookError("the look's plan of family %#x holds %d faces; the family has %d"
                                % (fam.geom, len(self.lp.faces[fi]), len(fam.faces)))
            self._fam[id(fam)] = fi
        return fi

    def begin(self, gltf: dict, buf) -> None:
        """THE PAGE IMAGE: one PNG bufferView per binding, appended AFTER every image already there (the creature's),
        one texture each, and ONE :data:`SAMPLER` at ``len(samplers)``. A plan without a binding appends nothing (no
        empty array: glTF's ``images`` / ``textures`` / ``samplers`` hold at least one item)."""
        self._tex = {}
        if not self.lp.bindings:
            return
        try:
            pngs = [(b, _png(self.lp.images[b.name])) for b in self.lp.bindings]
        except (KeyError, OSError, ValueError) as e:
            raise LookError("a prop page image could not be written: %s" % e) from e
        images = gltf.setdefault("images", [])
        textures = gltf.setdefault("textures", [])
        samplers = gltf.setdefault("samplers", [])
        si = len(samplers)
        samplers.append(dict(SAMPLER))
        for b, png in pngs:
            images.append({"name": b.name, "bufferView": buf._view(png), "mimeType": "image/png",
                           "extras": {"ff9_tpage": "%#x" % b.tpage, "ff9_clut": "%#06x" % b.clut,
                                      "ff9_depth": b.depth, "ff9_frame": b.frame}})
            textures.append({"source": len(images) - 1, "sampler": si})
            self._tex[(b.tpage, b.clut)] = len(textures) - 1

    def corner_key(self, fam: P.Family, face_i: int, corner: int) -> tuple:
        """``(u, v, r, g, b)`` on a ``vram`` face, ``(r, g, b)`` on a ``none`` face (its stored colour), ``()`` on a
        grey one (white at uv 0 whatever its stored colour)."""
        fi = self._index(fam)
        fl = self.lp.faces[fi][face_i]
        if fl.grey:
            return ()
        rgb = tuple(self.lp.stored[fi][face_i][corner])
        if fl.kind == "vram":
            return tuple(fl.uv[corner]) + rgb
        return rgb

    def material_key(self, fam: P.Family, face_i: int) -> str:
        return self.lp.faces[self._index(fam)][face_i].material_key(bool(fam.faces[face_i].get("no_cull")))

    def fold(self, fam_index: int, mirrored: bool) -> Optional[FoldPlan]:
        """THE FOLD WEIGHT LAW's plan of one family mesh, or None (no fold there, or a plan made without it)."""
        return (self.lp.folds or {}).get((fam_index, bool(mirrored)))

    def material(self, key: str) -> dict:
        """The material of a :meth:`FaceLook.material_key` (module docstring, THE GLB); a ``|fold`` twin (THE FOLD
        WEIGHT LAW: a fold quad's second triangle) is that material double-sided, named ``..._fold``, ``ff9_fold``
        true -- its every other extra the same."""
        if key.endswith(P.FOLD_SUFFIX):
            mat = self.material(key[:-len(P.FOLD_SUFFIX)])
            mat["name"] += P.FOLD_SUFFIX.replace("|", "_")
            mat["doubleSided"] = True
            mat["extras"]["ff9_fold"] = True
            return mat
        parts = key.split("|")
        if len(parts) != 7:
            raise LookError("not a look material key: %r" % key)
        cull, kind, cls, raw, tpage, clut, sub = parts
        if cull not in ("cull", "nocull") or kind not in KINDS:
            raise LookError("not a look material key: %r" % key)
        ex: Dict[str, object] = dict.fromkeys(MATERIAL_EXTRAS)
        ex.update(ff9_look=1, ff9_texture=kind, ff9_colour_space="gamma")
        mat = {"name": "ff9_prop_" + key.replace("|", "_"), "doubleSided": cull == "nocull"}
        if kind != "unbound":
            blend, alpha = _class_of(cls)
            textured, is_raw = kind in ("vram", "15bpp"), raw == "raw"
            ex.update(ff9_blend=blend, ff9_alpha=alpha, ff9_textured=textured, ff9_raw=is_raw,
                      ff9_vscale=vscale(self.color, textured, alpha, is_raw),
                      ff9_alpha_cut=self.threshold if textured and blend == "OPA" else None,
                      ff9_sub=None if sub == "-" else sub)
        if kind in ("unbound", "15bpp"):                        # THE GREY LAW: R5b's grey body
            if kind == "15bpp":
                ex["ff9_route"] = clut
            mat["pbrMetallicRoughness"] = {"baseColorFactor": list(P.GREY), "metallicFactor": 0.0,
                                           "roughnessFactor": 1.0}
            mat["extras"] = dict(ex, ff9_placeholder=True)
            return mat
        pbr = {"baseColorFactor": [1.0, 1.0, 1.0, 1.0], "metallicFactor": 0.0, "roughnessFactor": 1.0}
        if kind == "vram":
            try:
                t = self._tex[(int(tpage, 16), int(clut, 16))]
            except (KeyError, ValueError) as e:
                raise LookError("no page image for the look material %r (begin() first)" % key) from e
            pbr["baseColorTexture"] = {"index": t, "texCoord": 0}
        mat["pbrMetallicRoughness"] = pbr
        if ex["ff9_blend"] != "OPA":                            # THE CUTOUT: ADD / SUB blend
            mat["alphaMode"] = "BLEND"
        elif kind == "vram":                                    # textured OPA: alpha-over with depth -> MASK 0.5
            mat["alphaMode"], mat["alphaCutoff"] = "MASK", 0.5
        else:
            mat["alphaMode"] = "OPAQUE"
        mat["extras"] = ex
        return mat

    def attributes(self, keys: Sequence[Optional[tuple]]) -> Dict[str, Tuple[list, int, str]]:
        """TEXCOORD_0 (FLOAT VEC2) and COLOR_0 (FLOAT VEC4, alpha 1) per written vertex: a ``vram`` key's texel
        centre and stored colour, a ``none`` key's uv 0 and stored colour, a grey or unused vertex's uv 0 and white."""
        uv: List[float] = []
        col: List[float] = []
        for k in keys:
            if not k:                                           # grey (()) or unused (None): white at uv 0
                uv += (0.0, 0.0)
                col += (1.0, 1.0, 1.0, 1.0)
            elif len(k) == 5:
                uv += T.uv_texcoord(k[0] | k[1] << 8, page_w=256, page_h=256)
                col += (k[2] / 255.0, k[3] / 255.0, k[4] / 255.0, 1.0)
            elif len(k) == 3:
                uv += (0.0, 0.0)
                col += (k[0] / 255.0, k[1] / 255.0, k[2] / 255.0, 1.0)
            else:
                raise LookError("not a look vertex key: %r" % (k,))
        return {"TEXCOORD_0": (uv, FLOAT, "VEC2"), "COLOR_0": (col, FLOAT, "VEC4")}


# ================================================================ the plan
def _box(uv: Sequence[Tuple[int, int]]) -> Tuple[int, int, int, int]:
    """A face's uv box ``(v0, v1, u0, u1)``, inclusive."""
    us, vs = [c[0] for c in uv], [c[1] for c in uv]
    return (min(vs), max(vs), min(us), max(us))


def _runs(boxes) -> List[Tuple[int, int, int]]:
    """The union of uv boxes as ``(v, u0, u1)`` runs (inclusive), row by row: a mask to digest a page under."""
    cols: Dict[int, Set[int]] = defaultdict(set)
    for v0, v1, u0, u1 in boxes:
        for v in range(v0, v1 + 1):
            cols[v].update(range(u0, u1 + 1))
    out = []
    for v in sorted(cols):
        us = sorted(cols[v])
        start = prev = us[0]
        for u in us[1:]:
            if u != prev + 1:
                out.append((v, start, prev))
                start = u
            prev = u
        out.append((v, start, prev))
    return out


def _masked(rgba: Optional[bytes], runs) -> Optional[bytes]:
    if rgba is None:
        return None
    h = hashlib.blake2b(digest_size=16)
    for v, u0, u1 in runs:
        h.update(rgba[4 * (v * 256 + u0):4 * (v * 256 + u1 + 1)])
    return h.digest()


def _crop_equal(a: bytes, b: bytes, box) -> bool:
    v0, v1, u0, u1 = box
    return all(a[4 * (v * 256 + u0):4 * (v * 256 + u1 + 1)] == b[4 * (v * 256 + u0):4 * (v * 256 + u1 + 1)]
               for v in range(v0, v1 + 1))


def _crop(a: bytes, box) -> bytes:
    """A page's texels inside a uv box ``(v0, v1, u0, u1)``, row by row."""
    v0, v1, u0, u1 = box
    return b"".join(a[4 * (v * 256 + u0):4 * (v * 256 + u1 + 1)] for v in range(v0, v1 + 1))


def _row_index(cap, prims: Sequence[int]) -> Dict[Tuple[int, int, int], List[Tuple[tuple, int]]]:
    """A row's polygon packets by their first corner and corner count: the whole row, as the gate's exact test reads
    it."""
    out: Dict[Tuple[int, int, int], List[Tuple[tuple, int]]] = defaultdict(list)
    for pi in prims:
        c = P.packet_corners(cap.prims[pi][2])
        if c is not None:
            out[(c[0][0], c[0][1], len(c))].append((c, pi))
    return out


def _flag_back(scr, cs) -> bool:
    """THE FLAG RULE's test ([B]'s survey): a face in view (a corner in front of the eye, its box on the PSX plane, no
    corner on the GTE clamp), informative, and shown BACK by its integer screen winding."""
    pts = [scr[v] for v in cs]
    if all(p[2] <= 0 for p in pts):
        return False
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    if max(xs) < 0 or min(xs) >= PLANE[0] or max(ys) < 0 or min(ys) >= PLANE[1]:
        return False
    c = P._informative_cross(pts)
    return c is not None and c < 0


def _sightings(cap, pl, shown, faces, evidence, mks, by_row, look_of) -> Tuple[Dict[tuple, list], Dict[str, int]]:
    """THE SIGHTINGS (R5c S5): per binding, every face-draw at which the game drew the binding's page at a face
    WEARING it -- on a shown draw, the face's integer corners EQUAL a textured packet of the row carrying the binding
    (the WHOLE row, as the gate's exact test reads it: a coincident packet another face claimed counts), every corner
    in front of the eye, never an ALIAS (a single-sided face whose screen winding is back) -- one per shown draw and
    face, its exact ties and THE GATE-EXACT FALLBACK's matches included. A binding's span, face_draws and frozen count
    are taken over them. The same projection counts THE FLAG RULE's no-cull faces shown back that the game did not
    draw (:func:`_flag_back`, untied) -> (binding -> [(row, (family, face))] in shown order, {"whole_row",
    "ties_only", "nocull_back_undrawn"} counts)."""
    wearing: Dict[int, List[int]] = defaultdict(list)       # family -> its vram faces
    for fi, fls in faces.items():
        for k, fl in enumerate(fls):
            if fl.kind == "vram":
                wearing[fi].append(k)
    no_cull = {fi: [k for k, f in enumerate(pl.families[fi].faces) if f.get("no_cull")] for fi in faces}
    got: Dict[tuple, Set[Tuple[int, int, int]]] = defaultdict(set)   # binding -> {(shown index, family, face)}
    flag = 0
    cur_row, memo, rows = None, {}, {}
    for di, d in enumerate(shown):
        ks, ncs = wearing.get(d.family), no_cull.get(d.family)
        if not ks and not ncs:
            continue
        if d.row != cur_row:
            cur_row, memo, rows = d.row, {}, None
        fam = pl.families[d.family]
        scr = _scr(cap, pl, d, memo)
        for k in ncs or ():                             # THE FLAG RULE: double-sided where the game drew nothing
            flag += k not in d.ties and _flag_back(scr, fam.corners[k])
        if ks and rows is None:
            rows = _row_index(cap, by_row.get(d.row, ()))
        for k in ks or ():
            cs = fam.corners[k]
            if any(scr[v][2] <= 0 for v in cs):
                continue
            corners = tuple((scr[v][0], scr[v][1]) for v in cs)
            hits = rows.get((corners[0][0], corners[0][1], len(cs)))
            if not hits or (not fam.faces[k].get("no_cull") and P._cross(corners) <= 0):
                continue                                    # nothing there, or THE ALIAS RULE: the plugin culls it
            b = faces[d.family][k].binding
            for c, pi in hits:
                lk = look_of(pi) if c == corners else None
                if lk is not None and lk.textured and lk.binding == b:
                    got[b].add((di, d.family, k))
                    break
    whole = sum(len(v) for v in got.values())
    for fi, ks in wearing.items():                         # the exact ties (and fallback matches) are sightings too
        for k in ks:
            b = faces[fi][k].binding
            for _row, _o, mi, di, _lv in evidence[(fi, k)]:
                if mks[mi][0] == b:
                    got[b].add((di, fi, k))
    out = {b: [(shown[di].row, (fi, k)) for di, fi, k in sorted(s)] for b, s in got.items()}
    return out, {"whole_row": whole, "ties_only": sum(len(v) for v in got.values()) - whole,
                 "nocull_back_undrawn": flag}


def _source(mem, tpage: int, clut: int) -> bytes:
    """What :func:`texture.vram_page_rgba` reads for ``(tpage, clut)``, digested: the page's halfword rows (flat, as
    Memoria addresses them) and its CLUT run -- equal sources decode equal pages, so a page is decoded only when they
    move."""
    depth = (tpage >> 7) & 3
    tx, ty = (tpage & 0xF) * 64, ((tpage >> 4) & 1) * 256
    per = 4 if depth == 0 else 2
    hw = 256 // per
    mv = memoryview(mem).cast("B")
    h = hashlib.blake2b(digest_size=16)
    for v in range(256):
        o = 2 * ((ty + v) * T.VRAM_W + tx)
        h.update(mv[o:o + 2 * hw])
    base = 2 * (((clut >> 6) & 0x1FF) * T.VRAM_W + (clut & 0x3F) * 16)
    h.update(mv[base:base + 2 * (16 if depth == 0 else 256)])
    return h.digest()


def _live(corners: Sequence[Tuple[int, int]]) -> bool:
    """THE COLLAPSED-DRAW RULE's test: whether a face-draw at these screen corners draws a pixel -- some triangle the
    GPU draws of it (``c0 c1 c2``, and a quad's ``c1 c2 c3``) has a non-zero area. A COLLAPSED one (every triangle
    of zero area: Ark's 15bpp face-draw on row 1071 has all four corners on the GTE's clamp point, (1023, -1024))
    equals the projection of ANY face collapsed there, so an exact tie cannot vouch for its look."""
    tris = [(0, 1, 2)] if len(corners) == 3 else [(0, 1, 2), (1, 2, 3)]
    return any((corners[b][0] - corners[a][0]) * (corners[c][1] - corners[a][1])
               != (corners[b][1] - corners[a][1]) * (corners[c][0] - corners[a][0]) for a, b, c in tris)


def _tri_texels(uv: Sequence[Tuple[int, int]]) -> Set[Tuple[int, int]]:
    """The texel centres inside a face's uv triangles (a Z-order quad: c0 c1 c2 and c1 c3 c2), edges included."""
    tris = [(0, 1, 2)] if len(uv) == 3 else [(0, 1, 2), (1, 3, 2)]
    out: Set[Tuple[int, int]] = set()
    for a, b, c in tris:
        (u0, v0), (u1, v1), (u2, v2) = uv[a], uv[b], uv[c]
        d = (u1 - u0) * (v2 - v0) - (v1 - v0) * (u2 - u0)
        if d == 0:
            continue
        for v in range(min(v0, v1, v2), max(v0, v1, v2) + 1):
            for u in range(min(u0, u1, u2), max(u0, u1, u2) + 1):
                px, py = u + 0.5, v + 0.5
                wa = ((u1 - px) * (v2 - py) - (v1 - py) * (u2 - px)) / d
                wb = ((u2 - px) * (v0 - py) - (v2 - py) * (u0 - px)) / d
                if wa >= 0 and wb >= 0 and 1 - wa - wb >= 0:
                    out.add((u, v))
    return out


def _stp_clear(mem, tpage: int, clut: int, texels) -> int:
    """How many of ``texels`` read a non-zero colour word with bit 15 (STP) CLEAR: a PSX GPU draws those opaque on a
    semi-transparent prim, Memoria blends every non-zero texel (``guards.stp_clear``)."""
    depth = (tpage >> 7) & 3
    tx, ty = (tpage & 0xF) * 64, ((tpage >> 4) & 1) * 256
    base = ((clut >> 6) & 0x1FF) * T.VRAM_W + (clut & 0x3F) * 16
    n = len(mem) // 2
    out = 0
    for u, v in texels:
        if depth == 0:
            i = (ty + v) * T.VRAM_W + tx + u // 4
            idx = (struct.unpack_from("<H", mem, 2 * i)[0] >> (4 * (u & 3))) & 0xF if i < n else 0
        else:
            i = (ty + v) * T.VRAM_W + tx + u // 2
            idx = (struct.unpack_from("<H", mem, 2 * i)[0] >> (8 * (u & 1))) & 0xFF if i < n else 0
        w = struct.unpack_from("<H", mem, 2 * (base + idx))[0] if base + idx < n else 0
        out += bool(w) and not w & 0x8000
    return out


def _route_text(route: str) -> str:
    """A route in render_target's own words (``KIND_TEXT``), for the grey disclosure."""
    words = {"BLUR": RT.KIND_TEXT["BLUR"], "GENERATED": RT.KIND_TEXT["GENERATED"],
             "BACKGROUND": RT.KIND_TEXT["BACKGROUND"], "VRAM": "VRAM (not decoded until R6)",
             "MIXED": "VRAM on some frames (not decoded until R6)", "UNREAD": "a page the census never saw read",
             "UNPORTED": "a special-cased texture the port does not model",
             "UNMEASURED": "a page no census measured"}
    return " + ".join(words.get(k, k) for k in route.split("+"))


def plan(cap, pl, trs, key_frames: Sequence[int], *, effect: int, fade: bool = True, fold: bool = True,
         progress: Optional[Callable[[int, int], None]] = None) -> LookPlan:
    """THE PLAN of a capture's look (module docstring): ``pl`` its placement (``props.place``), ``trs`` its tracks on
    ``key_frames`` (``props.tracks``), ``effect`` the effect id its settings are read for -> a :class:`LookPlan`. One
    projection of every shown draw, one walk of the prims (THE DRAWN-CLASS LAW), one VRAM replay (THE PAGE IMAGE).
    ``progress(done, total)`` is called per shown draw. ``fade`` (R5c S8, ON by default: the export writes it): THE
    FADE LAW's per-node runs (``LookPlan.fade``); False plans the stored colour alone. ``fold`` (R5c S9, ON by default:
    the export writes it): THE FOLD WEIGHT LAW's fold quads per family mesh (``LookPlan.folds``); False writes every
    culled quad as R5b did (THE FOLD SPLIT stands)."""
    effect = int(effect)
    settings = play_settings(effect)
    color = COLOR_DATA[settings["col_intensity"]]
    threshold = THRESHOLD[settings["col_threshold"]]
    rk = P.key_rows(pl, key_frames)
    frame_of = [int(r["frame"]) for r in cap.camera]
    first_of = [sub_order_at(effect, f) == 0 for f in frame_of]     # THE SUB LAW: the row's SUB is flushed first
    by_row: Dict[int, List[int]] = defaultdict(list)
    for i, (r, _o, _b) in enumerate(cap.prims):
        by_row[r].append(i)
    drawn, wguards = drawn_classes(cap, effect, rows=by_row)
    fams_written = sorted({t.family for t in trs})
    shown_ids = {id(d) for t in trs for d in t.draws if d is not None}
    shown = [d for d in pl.draws if id(d) in shown_ids]       # place() lists each row's draws in arena order
    stored = {fi: stored_colours(cap.container, pl.families[fi]) for fi in fams_written}

    # ---- pass 1: every shown draw's ties (THE EXACT-TIE LAW) -> per face, its exact face-draws as (row, arena offset,
    # modal-key index, shown-draw index); the counts the writer's basis measures ([R] kit_measure)
    mk_index: Dict[tuple, int] = {}
    mks: List[tuple] = []

    def mk_of(lk: PacketLook, dr: Drawn) -> int:
        k = (lk.binding, lk.depth, lk.uv, lk.raw, dr)
        i = mk_index.get(k)
        if i is None:
            i = mk_index[k] = len(mks)
            mks.append(k)
        return i
    ev: Dict[Tuple[int, int], List[Tuple[int, int, int, int]]] = defaultdict(list)
    evx: Dict[Tuple[int, int], List[Tuple[int, int, int, int]]] = defaultdict(list)
    inexact: Set[Tuple[int, int]] = set()
    fd: Counter = Counter()
    classes: Counter = Counter()
    looks: Dict[int, Optional[PacketLook]] = {}

    def look_of(pi: int) -> Optional[PacketLook]:
        """A packet's look, kept for the passes that read a packet more than once (each tie's packet is read once)."""
        lk = looks.get(pi, False)
        if lk is False:
            lk = looks[pi] = packet_look(cap.prims[pi][2])
        return lk
    # THE FADE LAW: each shown draw's permille (None: no qualifying channel -- it holds, resolved per node below); per
    # face, its exact face-draws [within one byte at their draw's permille, all]; an unqualified draw's face-draws wait
    pm_of: List[Optional[int]] = [None] * len(shown)
    fit: Dict[Tuple[int, int], List[int]] = defaultdict(lambda: [0, 0])
    held_draws: Dict[int, list] = {}

    def fit_draw(pairs, pm: int) -> None:
        for key, st, pc in pairs:
            f = fit[key]
            f[0] += fade_fits(st, pc, pm)
            f[1] += 1
    # THE FOLD WEIGHT LAW: per family mesh (family, MIRRORED) the culled quads with an A or a B event on a shown draw;
    # R1'S LEFTOVER, quads tied in view while the kit's integer first triangle is back or edge-on (0: edge-on)
    culled_quads = {fi: [k for k, cs in enumerate(pl.families[fi].corners)
                         if len(cs) == 4 and not pl.families[fi].faces[k].get("no_cull")] for fi in fams_written}
    fold_q: Dict[Tuple[int, bool], Set[int]] = defaultdict(set)
    fz_n: Counter = Counter()
    left: List[Tuple[Tuple[int, bool], int, int]] = []     # R1'S LEFTOVER: (family mesh, quad, its second cross)
    memo: dict = {}
    cur_row = None
    for di, d in enumerate(shown):
        if d.row != cur_row:
            cur_row, memo = d.row, {}
        fam = pl.families[d.family]
        scr = _scr(cap, pl, d, memo)
        if fold and culled_quads[d.family]:
            fk = (d.family, P.mirrored(d))
            for q in culled_quads[d.family]:
                pts = [scr[v] for v in fam.corners[q]]
                tied = q in d.ties
                e = fold_event(pts, tied)
                if e is not None:
                    fold_q[fk].add(q)
                    fz_n["events_" + e] += 1
                if tied and _in_view(pts):
                    c1 = P._cross(pts)
                    if c1 <= 0:
                        fz_n["leftover"] += 1
                        fz_n["leftover_edge"] += c1 == 0
                        left.append((fk, q, P._cross((pts[1], pts[3], pts[2]))))
        pairs: list = []                                # THE FADE LAW's evidence: (face, stored, packet colours)
        for fi, pi in d.ties.items():
            corners = tuple((scr[v][0], scr[v][1]) for v in fam.corners[fi])
            if P.packet_corners(cap.prims[pi][2]) != corners:
                inexact.add((d.family, fi))
                fd["inexact"] += 1
                continue
            lk = packet_look(cap.prims[pi][2])
            if lk is None:
                fd["blur_point"] += 1
                continue
            if fade:
                pairs.append(((d.family, fi), stored[d.family][fi], lk.colours))
            dr = drawn.get(pi)
            if dr is None:
                fd["overflow"] += 1
                continue
            live = _live(corners)
            ev[(d.family, fi)].append((d.row, cap.prim_off[pi], mk_of(lk, dr), di, live))
            fd["exact"] += 1
            fd["collapsed"] += not live
            classes[dr.name] += 1
            if lk.textured and lk.depth in (2, 3):
                fd["15bpp"] += 1
            if lk.raw:
                fd["raw"] += 1
            if lk.gouraud != ("col" in fam.faces[fi]):
                fd["arity_mismatch"] += 1
            if lk.gouraud and knee(lk.colours, vscale(color, lk.textured, dr.alpha, lk.raw)) > KNEE_MAX:
                fd["knee"] += 1
        if pairs:                                       # THE FADE LAW: one k per draw, the median of its channels
            r = [x for _k, st, pc in pairs for x in fade_ratios(st, pc)]
            if r:
                pm_of[di] = fade_permille(median(r))
                fit_draw(pairs, pm_of[di])
            else:
                held_draws[di] = pairs
        if progress is not None:
            progress(di + 1, len(shown))

    # ---- pass 2, THE GATE-EXACT FALLBACK: a written face with no exact tie anywhere, against its draws' rows' packets
    # (the whole row, as the gate's exact test reads it), every corner in front of the eye, never an ALIAS
    need: Dict[int, List[int]] = {}
    for fi in fams_written:
        ks = [k for k in range(len(pl.families[fi].faces)) if (fi, k) not in ev]
        if ks:
            need[fi] = ks
    row_index: Dict[Tuple[int, int, int], List[Tuple[tuple, int]]] = {}
    cur_row = None
    for di, d in enumerate(shown):
        ks = need.get(d.family)
        if not ks:
            continue
        if d.row != cur_row:
            cur_row, memo, row_index = d.row, {}, _row_index(cap, by_row.get(d.row, ()))
        fam = pl.families[d.family]
        scr = _scr(cap, pl, d, memo)
        own = set(pl.windows.get((d.row, d.off), ()))
        for fi in ks:
            cs = fam.corners[fi]
            if any(scr[v][2] <= 0 for v in cs):
                continue
            corners = tuple((scr[v][0], scr[v][1]) for v in cs)
            got = row_index.get((corners[0][0], corners[0][1], len(cs)))
            if not got:
                continue
            if not fam.faces[fi].get("no_cull") and P._cross(corners) <= 0:
                continue                                # THE ALIAS RULE: the plugin culls it there
            hits = [pi for c, pi in got if c == corners and look_of(pi) is not None and drawn.get(pi) is not None]
            if not hits:
                continue
            # THE OWN-WINDOW RULE (R5c review): ONE packet per face-draw -- the draw's own window's first where it holds
            # one (another GEOM's coincident packet is that GEOM's draw: Ark's 0x119b4c face 165 wore 0x132d50's
            # untextured ADD127 packet beside its own textured one, the arena offset breaking the 2-2 tie), else the
            # row's first (the whole row, as the gate reads it)
            pi = min((p for p in hits if p in own), default=None, key=cap.prim_off.__getitem__)
            if pi is None:
                pi = min(hits, key=cap.prim_off.__getitem__)
            evx[(d.family, fi)].append((d.row, cap.prim_off[pi], mk_of(look_of(pi), drawn[pi]), di, _live(corners)))

    # ---- the faces: THE MODAL LAW, THE GREY LAW, THE SUB LAW
    faces: Dict[int, List[FaceLook]] = {}
    evidence: Dict[Tuple[int, int], List[Tuple[int, int, int, int, bool]]] = {}
    nf = Counter()
    routes = Counter()
    sub = Counter()
    sub_off_faces: Set[Tuple[int, int]] = set()
    off = Counter()
    off_x = Counter()
    for fi in fams_written:
        fam = pl.families[fi]
        out: List[FaceLook] = []
        for k in range(len(fam.faces)):
            key = (fi, k)
            recs = ev.get(key)
            fallback = False
            if not recs:
                recs = evx.get(key)
                fallback = bool(recs)
            if not recs:
                out.append(GREY_FACE)
                nf["unbound"] += 1
                nf["inexact_only"] += key in inexact
                continue
            # THE COLLAPSED-DRAW RULE: a face-draw that draws no pixel is evidence only for a face with no other
            live = [r for r in recs if r[4]] or recs
            nf["collapsed_only"] += live is recs and not recs[0][4]
            cnt: Counter = Counter()
            first: Dict[int, Tuple[int, int]] = {}
            for row, aoff, mi, _di, _lv in live:
                cnt[mi] += 1
                if mi not in first or (row, aoff) < first[mi]:
                    first[mi] = (row, aoff)
            top = max(cnt.items(), key=lambda kv: (kv[1], (-first[kv[0]][0], -first[kv[0]][1])))[0]
            evidence[key] = recs
            b, depth, uv, raw, dr = mks[top]
            if b is None:
                kind = "none"
            elif depth in (2, 3):
                kind = "15bpp"
            else:
                kind = "vram"
            s = None
            if dr.blend == "SUB":                       # THE SUB LAW
                n0 = sum(1 for row, _o, _m, _d, _lv in recs if first_of[row])
                s = "first" if 2 * n0 > len(recs) else "after"
                sub["faces_" + s] += 1
            route = route_of(effect, b[0]) if kind == "15bpp" else None
            if route is not None:
                routes[route] += 1
            out.append(FaceLook(kind, b[0] if b else 0, b[1] if b else 0, depth, uv if kind == "vram" else (),
                                dr.blend, dr.alpha, dr.textured, raw, s, route, fallback))
            nf[kind] += 1
            nf["fallback"] += fallback
            # off-modal face-draws, per attribute, on the look materials (vram / none)
            tally = off_x if fallback else off
            for row, _o, mi, _d, _lv in recs:
                b2, _dp, uv2, _r2, dr2 = mks[mi]
                if kind in ("vram", "none"):
                    tally["binding"] += b2 != b
                    tally["uv"] += kind == "vram" and uv2 != uv
                    tally["class"] += dr2 != dr
                if dr2.blend == "SUB":
                    if dr.blend == "SUB":
                        sub["minority"] += first_of[row] != (s == "first")
                    else:                               # OFF-modal SUB: drawn in the face's modal class there
                        sub["off_face_draws"] += 1
                        sub["off_first" if first_of[row] else "off_after"] += 1
                        sub_off_faces.add(key)
            if fallback:
                fd["fallback"] += len(recs)
        faces[fi] = out

    # ---- misfit draws: a shown draw none of whose exact face-draws on a vram face agree with that face's binding
    agree: Dict[int, List[int]] = defaultdict(lambda: [0, 0])
    for key, recs in ev.items():
        fl = faces[key[0]][key[1]]
        if fl.kind != "vram":
            continue
        for _row, _o, mi, di, _lv in recs:
            a = agree[di]
            a[0] += 1
            a[1] += mks[mi][0] == fl.binding
    misfit_rows = sorted({shown[di].row for di, (n, ok) in agree.items() if n and not ok})
    misfit = sum(1 for n, ok in agree.values() if n and not ok)

    # ---- the bindings and their pages (THE PAGE IMAGE, THE REFERENCE-FRAME LAW): one replay
    wear: Dict[Tuple[int, int], List[Tuple[int, int]]] = defaultdict(list)   # binding -> faces wearing it
    for fi, fls in faces.items():
        for k, fl in enumerate(fls):
            if fl.kind == "vram":
                wear[fl.binding].append((fi, k))
    sight, sight_n = _sightings(cap, pl, shown, faces, evidence, mks, by_row, look_of)
    key_row_set = set(rk)
    bplans = []
    for b in sorted(wear):
        boxes = {fk: _box(faces[fk[0]][fk[1]].uv) for fk in wear[b]}
        # THE REFERENCE-FRAME LAW: the page's row is its first exact face-draw's (the fallback's, for a face with none)
        r_f = min(row for fk in wear[b] for row, _o, mi, _d, _lv in evidence[fk] if mks[mi][0] == b)
        fdr: Dict[int, List[Tuple[int, int, int, int]]] = defaultdict(list)   # row -> boxes of its SIGHTINGS
        for row, fk in sight[b]:
            fdr[row].append(boxes[fk])
        rows_fd = sorted(fdr)
        r0, r1 = rows_fd[0], rows_fd[-1]
        bplans.append({"b": b, "faces": wear[b], "fdr": fdr, "row": r_f, "span_rows": (r0, r1),
                       "rows": [r for r in range(r0, r1 + 1) if r in key_row_set],
                       "runs": _runs(boxes.values()), "image": None, "src_f": None, "error": None, "digests": [],
                       "frozen": 0, "fd": len(sight[b]), "last": None, "last_src": None, "last_rgba": None,
                       "stp": 0, "early": [],
                       "semi": [faces[fk[0]][fk[1]].uv for fk in wear[b] if faces[fk[0]][fk[1]].blend != "OPA"]})
    at_row: Dict[int, List[dict]] = defaultdict(list)
    for bp in bplans:
        for r in bp["rows"]:
            at_row[r].append(bp)
    op_rows = Counter(op[1] for op in (cap.vram_ops or ()))
    ops_upto = []
    acc = 0
    for r in range(len(cap.camera)):
        acc += op_rows.get(r, 0)
        ops_upto.append(acc)

    def on_row(row: int, vram) -> None:
        for bp in at_row.get(row, ()):
            mem = vram.mem
            tp, cl = bp["b"]
            fresh = bp["last"] is None or ops_upto[row] != ops_upto[bp["last"]]
            src = _source(mem, tp, cl) if fresh else bp["last_src"]
            if src != bp["last_src"] or bp["last"] is None:
                try:
                    rgba = T.vram_page_rgba(mem, tp, cl)
                except T.TextureError as e:
                    rgba = None
                    if row == bp["row"]:
                        bp["error"] = str(e)
                bp["last_rgba"] = rgba
            rgba = bp["last_rgba"]
            bp["last"], bp["last_src"] = row, src
            if row == bp["row"]:
                bp["image"], bp["src_f"] = rgba, src
                if rgba is not None and bp["semi"]:
                    tex = set()
                    for uv in bp["semi"]:
                        tex |= _tri_texels(uv)
                    bp["stp"] = _stp_clear(mem, tp, cl, tex)
            bp["digests"].append(_masked(rgba, bp["runs"]))
            img = bp["image"]
            for box in bp["fdr"].get(row, ()):
                if row < bp["row"]:                     # a sighting before the page's frame: judged once it is decoded
                    bp["early"].append((box, src, None if rgba is None else _crop(rgba, box)))
                    continue
                bp["frozen"] += not (src == bp["src_f"] or (rgba is not None and img is not None
                                                            and _crop_equal(rgba, img, box)))
    shas = V.replay(cap, on_row=on_row) if bplans else []
    for bp in bplans:
        img = bp["image"]
        for box, src, crop in bp["early"]:
            bp["frozen"] += not (src == bp["src_f"] or (crop is not None and img is not None
                                                        and crop == _crop(img, box)))
    bindings: List[Binding] = []
    images: Dict[str, bytes] = {}
    decode_error = 0
    diverged = 0
    for bp in bplans:
        tp, cl = bp["b"]
        if bp["image"] is None:                         # THE GREY LAW: the decode failed at the frame -- unbound
            for fi, k in bp["faces"]:
                faces[fi][k] = GREY_FACE
            decode_error += len(bp["faces"])
            nf["vram"] -= len(bp["faces"])
            nf["unbound"] += len(bp["faces"])
            continue
        if cap.vram_sha is not None and shas and shas[bp["row"]] != cap.vram_sha[bp["row"]]:
            diverged += 1
        dg = bp["digests"]
        name = IMAGE_NAME % (tp, cl)
        r0, r1 = bp["span_rows"]
        bindings.append(Binding(tp, cl, 4 if (tp >> 7) & 3 == 0 else 8, bp["row"], frame_of[bp["row"]],
                                (frame_of[r0], frame_of[r1]), sum(1 for a, c in zip(dg, dg[1:]) if a != c),
                                len(set(dg)), bp["fd"], bp["frozen"], name))
        images[name] = bp["image"]

    # ---- lacking: textured packets in unidentified windows on key rows, on a binding no written face wears
    worn = {fl.binding for fls in faces.values() for fl in fls if fl.binding is not None}
    lack_n, lack_b = 0, set()
    for m in pl.misses:
        if m["row"] not in rk:
            continue
        for pi in pl.windows.get((m["row"], m["off"]), ()):
            lk = look_of(pi)
            if lk is not None and lk.textured and lk.binding not in worn:
                lack_n += 1
                lack_b.add(lk.binding)

    # ---- THE FADE LAW: per node, its shown keys' permille -- a draw with no qualifying channel holding the node's
    # previous one (FADE_ONE at its first) -- written as change-only runs; the fit over the look faces' face-draws
    fade_out: Optional[Dict[str, List[Tuple[int, int]]]] = None
    fz: Optional[dict] = None
    if fade:
        di_of = {id(d): di for di, d in enumerate(shown)}
        fade_out = {}
        node_keys = faded = held_n = 0
        for t in trs:
            seq: List[Tuple[int, Optional[int]]] = []
            held = FADE_ONE
            for kk, d in enumerate(t.draws):
                if d is None:
                    continue
                di = di_of[id(d)]
                pm = pm_of[di]
                if pm is None:                          # no qualifying channel: the node's previous k holds
                    held_n += 1
                    pm = held
                    if di in held_draws:
                        fit_draw(held_draws[di], pm)
                held = pm
                node_keys += 1
                faded += pm != FADE_ONE
                seq.append((int(key_frames[kk]), pm))
            fade_out[t.name] = fade_runs(seq)
        on_looks = [fit[(fi, k)] for fi, fls in faces.items() for k, fl in enumerate(fls)
                    if fl.kind in ("vram", "none") and (fi, k) in fit]
        fz = {"nodes": len(fade_out), "node_keys": node_keys, "faded": faded,
              "keys": sum(len(r) for r in fade_out.values()), "held": held_n,
              "face_draws": sum(f[1] for f in on_looks), "within_one": sum(f[0] for f in on_looks)}

    # ---- THE FOLD WEIGHT LAW: each family mesh's fold quads -- never in an exploded family, nor one whose mesh carries
    # snapshot targets (a record its tracks draw whose positions are not the base: props._family_mesh's snapshots), nor
    # a multi-bone quad whose c1 and c3 lie on two bones; those keep R5b's fold split, counted (disclosure 11)
    folds_out: Optional[Dict[Tuple[int, bool], FoldPlan]] = None
    fo: Optional[dict] = None
    if fold:
        folds_out = {}
        recs_of: Dict[Tuple[int, bool], Set[int]] = defaultdict(set)
        tracks_of: Counter = Counter()
        for t in trs:
            tracks_of[(t.family, t.mirrored)] += 1
            recs_of[(t.family, t.mirrored)].update(d.record for d in t.draws if d is not None)
        refused_fams = refused_quads = 0
        for fk in sorted(fold_q):
            fam = pl.families[fk[0]]
            qs = sorted(fold_q[fk])
            base = tuple(pl.bases[fk[0]])
            if fam.exploded or any(tuple(pl.positions[r]) != base for r in recs_of[fk]):
                refused_fams += 1
                refused_quads += len(qs)
                continue
            keep = [q for q in qs if fam.bones == 1 or fam.bone_of[fam.corners[q][1]] == fam.bone_of[fam.corners[q][3]]]
            if len(keep) < len(qs):
                refused_fams += 1
                refused_quads += len(qs) - len(keep)
            if keep:
                folds_out[fk] = FoldPlan(tuple(keep))
        changes = 0
        for t in trs:                                   # the weights' key changes over the shown keys, per track
            fp = folds_out.get((t.family, t.mirrored))
            if fp is None:
                continue
            ws = [fp.weights(d) for d in t.draws if d is not None]
            changes += sum(sum(a != b for a, b in zip(x, y)) for x, y in zip(ws, ws[1:]))
        # R1'S LEFTOVER, what the viewer shows of each: the second triangle alone where it has area and is shown -- a
        # fold quad's two-sided twin (weight 0 on a tied draw) whatever its winding, any other quad's single-sided
        # triangle only front (the R5c review: the disclosure said every one showed it; ef227's 27 show nothing)
        shown2 = sum(1 for fk, q, c2 in left
                     if (c2 != 0 if fk in folds_out and q in folds_out[fk].quads else c2 > 0))
        fo = {"quads": len({(fk[0], q) for fk, fp in folds_out.items() for q in fp.quads}),
              "targets": sum(len(fp.quads) for fp in folds_out.values()),
              "weighted_tracks": sum(tracks_of[fk] for fk in folds_out),
              "refused_families": refused_fams, "refused_quads": refused_quads,
              "meshes": len(folds_out), "targets_max": max((len(fp.quads) for fp in folds_out.values()), default=0),
              "events_A": fz_n["events_A"], "events_B": fz_n["events_B"], "weight_changes": changes,
              "leftover": fz_n["leftover"], "leftover_edge": fz_n["leftover_edge"], "leftover_shown": shown2,
              "leftover_nothing": fz_n["leftover"] - shown2}

    counts = {
        "faces": {"vram": nf["vram"], "none": nf["none"], "unbound": nf["unbound"],
                  "inexact_only": nf["inexact_only"], "15bpp": nf["15bpp"], "fallback": nf["fallback"],
                  "collapsed_only": nf["collapsed_only"]},
        "routes": dict(sorted(routes.items())),
        "face_draws": {"exact": fd["exact"], "inexact": fd["inexact"], "fallback": fd["fallback"],
                       "collapsed": fd["collapsed"],
                       "15bpp": fd["15bpp"],
                       "off_modal": {"binding": off["binding"] + off_x["binding"], "uv": off["uv"] + off_x["uv"],
                                     "class": off["class"] + off_x["class"]},
                       "off_modal_fallback": dict(off_x),
                       "classes": dict({c: 0 for c in CLASS_NAMES}, **classes),     # all five, zeros included
                       "arity_mismatch": fd["arity_mismatch"], "knee": fd["knee"],
                       "nocull_back_undrawn": sight_n["nocull_back_undrawn"]},
        "sub": {"faces_first": sub["faces_first"], "faces_after": sub["faces_after"], "minority": sub["minority"],
                "off_modal": {"face_draws": sub["off_face_draws"], "faces": len(sub_off_faces),
                              "first": sub["off_first"], "after": sub["off_after"]}},
        "lacking": {"packets": lack_n, "bindings": len(lack_b)},
        "guards": {"raw": fd["raw"], "stp_clear": sum(bp["stp"] for bp in bplans if bp["image"] is not None),
                   "untextured_before_e1": wguards["untextured_before_e1"],
                   "mesh_overflow": fd["overflow"], "misfit_draws": misfit, "decode_error": decode_error,
                   "blur_point": fd["blur_point"], "replay_diverged": diverged},
    }
    if fz is not None:                                  # the plan's own (the sidecar carries the runs alone)
        counts["fade"] = fz
    if fo is not None:                                  # the plan's own (the sidecar carries FOLD_COUNTS)
        counts["fold"] = fo
    settings_out = {"color": color, "col_intensity": settings["col_intensity"], "sub_order": settings["sub_order"],
                    "add_order": settings["add_order"], "threshold": threshold,
                    "sub_swaps": [list(s) for s in ARK_SUB_SWAP] if effect == EF_ARK else []}
    notes = []
    if wguards["overflow_rows"]:
        notes.append("%d frame(s) overflow Memoria's mesh batch: %d polygon prim(s) are never drawn"
                     % (wguards["overflow_rows"], wguards["overflow_prims"]))
    if misfit_rows:
        notes.append("misfit draws on rows %s" % ", ".join(str(r) for r in misfit_rows[:12]))
    notes.extend("page %s not decoded at row %d: %s" % (IMAGE_NAME % bp["b"], bp["row"], bp["error"])
                 for bp in bplans if bp["image"] is None and bp["error"])
    lp = LookPlan(faces, stored, bindings, images, settings_out, counts, notes=notes, fade=fade_out, folds=folds_out,
                  families={pl.families[fi].key: fi for fi in fams_written})
    pc = pl.counts
    m = cap.manifest or {}
    lp.disclosures = _disclosures(lp, {
        "with_polys": pc["draws"].get("with_polys", 0), "identified": pc["draws"]["identified"],
        "placed": pc["claims"]["props"], "unplaced": pc["unidentified"]["window_prims"],
        "roll": int(m.get("roll") or 0), "caster": m.get("caster") or "player",
        "multi_bone": sum(1 for fi in fams_written if pl.families[fi].bones > 1)})
    return lp


def _disclosures(lp: LookPlan, ctx: dict) -> List[str]:
    """The look's disclosures (the design's 1-15; 11, THE FOLD, from R5c S9), each only when its count is > 0; the
    grey-kinds line first (THE DISCLOSURE SWAP: on a look cast it takes R5b's placeholder line's place,
    ``props.manifest_block``). ``ctx``: what the plan read beside the look -- the placement's coverage counts
    (``with_polys``, ``identified``, the ``placed`` / ``unplaced`` polygon packets), the capture's ``roll`` and
    ``caster``, the written ``multi_bone`` families."""
    c = lp.counts
    f, fd, sub, g = c["faces"], c["face_draws"], c["sub"], c["guards"]
    say = []
    grey = f["unbound"] + f["15bpp"]
    if grey:
        parts = []
        never = f["unbound"] - g["decode_error"]
        if never:
            un = "%d never drawn exactly" % never
            if f["inexact_only"]:
                un += " (%d of them only within 1 px)" % f["inexact_only"]
            parts.append(un)
        if g["decode_error"]:
            parts.append("%d whose page could not be decoded (past VRAM's end)" % g["decode_error"])
        if f["15bpp"]:
            parts.append("%d 15bpp (they sample %s, not VRAM; R6)"
                         % (f["15bpp"], "; ".join(_route_text(r) for r in sorted(c["routes"]))))
        say.append("%d prop face(s) stay grey placeholders: %s" % (grey, ", ".join(parts)))
    tot = sum(b.face_draws for b in lp.bindings)
    fro = sum(b.frozen for b in lp.bindings)
    if fro:
        say.append("animated texels are shown frozen at each page's frame: %d of %d textured face-draws (%.1f%%) "
                   "drew other texels (R8)" % (fro, tot, 100.0 * fro / tot))
    om = fd["off_modal"]
    if om["binding"] or om["uv"] or om["class"]:
        say.append("each face shows its most-drawn look: %d face-draw(s) drew another page, %d other uv, %d another "
                   "blend class (R8)" % (om["binding"], om["uv"], om["class"]))
    if g["misfit_draws"]:
        say.append("%d draw(s) wear another GEOM's page as drawn (misfit draws)" % g["misfit_draws"])
    if f["collapsed_only"]:
        say.append("%d face(s) were drawn only collapsed (no pixel: folded onto one screen point): their look rests "
                   "on packets that drew nothing" % f["collapsed_only"])
    so = sub["off_modal"]
    if so["face_draws"]:
        say.append("%d subtractive face-draw(s) on %d face(s) whose most-drawn class is another are drawn in that class "
                   "(%d of them subtract from the battle scene alone, %d after other effects): the viewer adds or "
                   "covers where the game subtracts (R8)" % (so["face_draws"], so["faces"], so["first"], so["after"]))
    if sub["faces_first"] or sub["faces_after"]:
        say.append("subtractive faces: %d drawn first are hidden (they subtract from the battle scene alone), %d drawn "
                   "after other effects use the B(1-F) stand-in" % (sub["faces_first"], sub["faces_after"]))
    looks = f["vram"] + f["none"]                      # faces wearing a look material
    if looks and lp.fade is None:                       # 7: the stored colour, unfaded (a plan made with fade=False)
        say.append("each of the %d look face(s) shows its stored colour on every key: the game fades and flashes it per "
                   "draw, which the cast does not show (R5c S8); Blender keeps COLOR_0 as bytes, up to about one byte "
                   "off on 33 of 256 values" % looks)
    elif looks:                                         # 7: THE FADE LAW's clause, its own fit
        fz = c.get("fade") or {}
        n, hit = fz.get("face_draws", 0), fz.get("within_one", 0)
        say.append("each of the %d look face(s) shows its stored colour times its node's fade on each key (THE FADE "
                   "LAW: one factor per draw, the median of its packets' colour over the stored; %d of %d shown "
                   "node-keys faded): %d of %d look face-draw(s) (%.1f%%) match the colour the game drew within "
                   "one byte on every channel, the rest unexplained (R8); a viewer other than the add-on shows the "
                   "unfaded stored colour; Blender keeps COLOR_0 as bytes, up to about one byte off on 33 of 256 values"
                   % (looks, fz.get("faded", 0), fz.get("node_keys", 0), hit, n, 100.0 * hit / n if n else 100.0))
    if fd["arity_mismatch"]:
        say.append("%d face-draw(s) are drawn at another colour arity than their face (flat as gouraud or back): the "
                   "face's own stored colours are shown" % fd["arity_mismatch"])
    if fd["knee"]:
        say.append("THE KNEE: %d gouraud face-draw(s) saturate differently at their centre (the game clips each vertex "
                   "before interpolating, the viewer after)" % fd["knee"])
    if lp.bindings:                                     # 8
        say.append("prop pages use Memoria's codec (5-bit << 3, white 248); the creature keeps its * 255 // 31")
    if f["vram"]:                                       # 9: the viewer
        text = ("viewer differences on the %d textured face(s): Blender maps textures perspective-correct where the "
                "game draws them affine; EEVEE averages a texture drawn smaller than its texels over mipmaps Memoria's "
                "PSX textures do not have (THE MIP); Cycles ignores backface culling" % f["vram"])
        # THE DITHER: a textured opaque face renders DITHERED (the add-on's THE DEPTH LAW: the only EEVEE method that
        # keeps its depth and draws before every blend, as Memoria's opaque pass does), so a cutout edge's fractional
        # bilinear alpha is dithered where Memoria blends it -- BLENDER-R measured noise within 0.027 at 64 samples
        dither = sum(1 for fls in lp.faces.values() for fl in fls if fl.kind == "vram" and fl.blend == "OPA")
        if dither:
            text += ("; EEVEE dithers the partly transparent edge texels of the %d textured opaque face(s) where the "
                     "game blends them (THE DITHER: the only render method that keeps their depth), noise of up to "
                     "about 0.03 at 64 render samples and more at fewer" % dither)
        say.append(text)
    plain = sum(1 for fls in lp.faces.values() for fl in fls
                if fl.kind in ("vram", "none") and (fl.blend != "OPA" or fl.textured))
    if plain:
        say.append("%d face(s) blend as only the add-on draws them: a plain glTF viewer cuts textured opaque props at "
                   "alpha 0.5 and draws additive and subtractive ones as alpha blends" % plain)
    if lp.view_transform == "Raw":                      # 10: THE GAMMA CAST
        say.append("the cast is gamma-space (THE GAMMA CAST): shown under Blender's Raw view with its images Non-Color, "
                   "which changes the creature's lit look away from unit lighting; another view transform breaks the "
                   "blends' fidelity")
    fo = c.get("fold")
    if fo and (fo["quads"] or fo["refused_quads"]):     # 11: THE FOLD WEIGHT LAW
        text = []
        if fo["quads"]:
            text.append("THE FOLD: %d culled quad(s) the game culls by their first triangle and then draws whole show "
                        "their second triangle two-sided on a shape key of its own (%d on %d node(s)), collapsed on the "
                        "keys the game did not draw the quad" % (fo["quads"], fo["targets"], fo["weighted_tracks"]))
        if fo["refused_quads"]:
            text.append("%d culled quad(s) of %d mesh(es) with snapshot targets, exploded or skinned across two bones "
                        "keep a viewer's per-triangle culling (THE FOLD SPLIT: a half shown or hidden apart from the "
                        "game's)" % (fo["refused_quads"], fo["refused_families"]))
        if fo["leftover"]:
            shown = [("%d show their second triangle alone" % fo["leftover_shown"]) if fo["leftover_shown"] else "",
                     ("%d show nothing (their second triangle culled or edge-on too)" % fo["leftover_nothing"])
                     if fo["leftover_nothing"] else ""]
            text.append("%d quad-draw(s) the game drew while the kit's integer first triangle is back or edge-on (%d "
                        "edge-on): %s" % (fo["leftover"], fo["leftover_edge"], ", ".join(x for x in shown if x)))
        say.append("; ".join(text))
    if c["lacking"]["packets"]:                         # 12
        say.append("%d textured packet(s) in unidentified draws use %d page(s) no written prop wears (R7)"
                   % (c["lacking"]["packets"], c["lacking"]["bindings"]))
    if fd.get("nocull_back_undrawn"):                   # 13: THE FLAG RULE
        say.append("%d no-cull face-draw(s) shown back were not drawn by the game: the face flag writes no-cull faces "
                   "double-sided, so the viewer shows them (unexplained)" % fd["nocull_back_undrawn"])
    wp, ide, placed, unplaced = ctx["with_polys"], ctx["identified"], ctx["placed"], ctx["unplaced"]
    if wp and (ide < wp or unplaced):                   # 14: coverage
        say.append("coverage: %d of %d prop draws that emitted polygons are identified (%.1f%%; THE SPLIT LAW's own "
                   "count of heads with a polygon packet, carried from R5b and not recounted natively: R7), %d of %d "
                   "of their polygon packets placed (%.1f%%)"
                   % (ide, wp, 100.0 * ide / wp, placed, placed + unplaced,
                      100.0 * placed / (placed + unplaced) if placed + unplaced else 100.0))
    if (ctx["roll"], ctx["caster"]) != (SCOPE["roll"], SCOPE["caster"]):    # 15: the measured scope
        say.append("the look's laws were measured on roll %d with the %s caster only; this cast is roll %d, %s caster"
                   % (SCOPE["roll"], SCOPE["caster"], ctx["roll"], ctx["caster"]))
    if ctx["multi_bone"]:
        say.append("%d multi-bone prop(s): their look is exercised by synthetic tests only (no multi-bone prop on the "
                   "nine measured effects)%s" % (ctx["multi_bone"], "; their fade is keyed on the mesh objects their "
                                                 "armature skins" if lp.fade is not None else ""))
    if g["stp_clear"]:
        say.append("%d texel(s) of semi-transparent props have STP clear: a PSX draws them opaque, Memoria blends "
                   "them" % g["stp_clear"])
    if g["mesh_overflow"]:
        say.append("%d face-draw(s) fall in a frame that overflows Memoria's mesh batch and are never drawn"
                   % g["mesh_overflow"])
    if g["blur_point"]:
        say.append("%d face-draw(s) are blur or point-filtered quads the look leaves out" % g["blur_point"])
    if g["replay_diverged"]:
        say.append("%d page(s) were decoded at a frame where the VRAM replay differs from the run's"
                   % g["replay_diverged"])
    return say
