r"""THE LOOK GATES -- R5c's G5f / G5g / G5c-b / G5d on a written cast (PLAN.md R5c; the design's "The gate side").

Run through ``view_gates.py g5`` (every cast whose sidecar holds props v2, and LOOK_CONTROL once per run) and
``view_gates.py g5look`` (S1: R5b's written GREY casts judged, the gate's own cast built and judged, every control).
Like ``gate_props`` it reads the WRITTEN glb (through ``gate_props.PropsWritten``, ``MeshMap`` and its
``corner_vertex``) and sidecar, and the RAW capture and container; never ``look.py``, a ``Placement`` or
``Draw.ties``. ``raster.FrameBuilder`` and raster's texture decode are imported BY PATH from
``studies/custom-summons/headless`` and never moved into the kit.

THE INSTRUMENT. Per shown node-key the written pose is re-quantised to fp12 words and run through the gate's own
integer GTE (``gate_props.Shot``: ``iscr``). A face-draw is EXACT when a row packet equals its integer corners at
0 px (``EXACT_TOL``, one matcher: :func:`exact_pairs`), corner-ordered; a face's exact packets are its packet set S,
and written attribute values are compared with S's packet values as SETS (no tie order enters). The instrument's
face-draws are the exact G5c-p candidates (``cand``, not divergent at 1 px); G5f, G5c-b, G5d-c and G5g-grey (a) read
the GATE-EXACT faces without candidacy (THE GATE-EXACT FALLBACK below). Packet words
come from the gate's own layout (``gate_props.XY``): uv = xy + 1, CLUT = the first uv word's high half, tpage =
the second's, colour = xy - 1 (gouraud) or word 0. Attributes are read on the written copy each corner uses
(``MeshMap.corner_vertex``).

THE POPULATIONS, chosen NATIVELY. Per face (GEOM, exploded, face) the gate takes its OWN modal packet binding over
its exact face-draws. A face whose gate-modal binding is 15bpp (depth 2 or 3) is GREY-NATIVE: scored only by
G5g-grey (b) and G5g-colour (against white). Every other face with an exact face-draw is in the LOOK population:
``vram`` (gate-modal packet textured) or ``none`` (untextured). A face written grey (``unbound``, ``15bpp``, R5b's
placeholder, or no look material at all) INSIDE the look population scores 0 on every one of its face-draws: a
writer cannot shrink its own population, and LOOK_CONTROL's grey cast fails rather than going n/a. An empty
population is n/a, never a pass (ef429: all 72 faces 15bpp-native). A face whose top bindings TIE (coincident packets
of two bindings on every face-draw: co-located duplicates the gate cannot part -- S1: Ark 382 faces, 17,230
face-draws) reports the first seen, and a part its kind decides (G5g-uv, G5g-grey (b), G5f's coverage) accepts any
tied kind the writer chose. Drawn classes tie the same way: a face is SUB-MODAL only where SUB wins outright (Ark's
264 ADD127 / SUB127 ties are not), so THE SUB LAW's population stays empty on the nine, as the writer measures it.
THE GATE-EXACT FALLBACK: a face with no instrument face-draw but a gate-exact one (no candidacy, no alias) takes its
native kind from its modal over those (:meth:`Native.modal_x`): no part of bind / uv / class, but a writer may not
leave it unbound (G5g-grey (a)) and a 15bpp one is 15bpp-native (G5g-grey (b)) -- S1: ef227 138 faces, ef186 448,
ef179 335, ef038 52, ef251 242, ef261 23, Ark 994, ef211 / ef429 0.

THE PARTS (each with its must-fail controls, :data:`CONTROLS`; bars are per-effect regression pins with their
measured basis beside them, never oracles -- the owner's check is the look's only oracle):

instrument  the exact share of G5c-p candidates >= its pin (G1 - 1 pp, floor 90%); +1 px in x <= 1%. It judges
            the GATE: a drifted instrument only shrinks the populations, so every verdict takes it
            (:func:`gate_problems`) -- under its pin or with the +1 px control matching, the cast FAILS whatever its
            parts say (a drift is loud); with no candidate at all the cast is n/a, never a pass.
G5g-bind    the written binding (material -> texture -> image extras; "none" for an untextured material) in S's
            bindings, on the look population: >= 99.5%. Controls: CLUT one row down; the grey cast.
G5g-uv      TEXCOORD_0 -> round(s * 256 - 0.5) (integral within 1e-3) per corner in S's uv tuples, on the
            ``vram`` faces: >= 99.5%. Controls: uv rotated one corner; no +0.5; v flipped.
G5g-class   (textured, blend, alpha) in FrameBuilder's drawn classes of S (one walk over every row): >= 96%;
            ``ff9_vscale`` = COLOR_DATA[col_intensity] x shade_alpha / 255 with the PACKET's raw bit, 100%;
            ``ff9_alpha_cut`` = raster's threshold on every textured OPA face, 100%; ``ff9_sub`` by face majority.
            The ``ff9_sub`` part, the raw half of vscale and the 0.05 alpha_cut branch are :data:`CI_ONLY` (empty
            native populations on the nine). Controls: the packet's OWN class (walk-state untextured abr; n/a
            natively where no exact packet's own class differs from its drawn one); ADD<->OPA swapped; alpha_cut 0.5.
G5g-colour  COLOR_0 x 255 integral within 1e-4 and EQUAL to the gate's own stored colour per corner (THE ARITY
            RULE: a flat face's one colour at every corner, a gouraud face's pool words), grey faces against white:
            100%. Controls: COLOR_0 from the face's first packet (n/a natively where it equals stored); bytes + 1.
G5g-colour-p THE ANCHOR: per NODE-KEY the gate's own k = the median of packet / written over the channels with
            written >= 16 of every exact face-draw (both sides at the face's corners), every channel within +-1 of
            min(255, round(written k)): share >= the S1 pin. Control: the colour-pool index shifted one word must
            fall >= 10 pp below the pin on >= 1 effect.
G5g-fade    [S8] THE FADE LAW as the viewer shows it: the WRITTEN colour times the SIDECAR's k at each node-key
            (``props.look.fade``'s runs read as CONSTANT keys: the last run at or before the key, the first before it,
            1 for a node without runs) against each exact face-draw's first packet, every channel within +-1 of
            min(255, round(written k)): share >= the G5g-colour-p pin. Controls: the sidecar's k from
            :data:`FADE_EARLIER` keys earlier on the same node (must fall below the pin, and >= 10 pp below it on >= 1
            effect of the run -- RUN-LEVEL, between the two it HOLDS: ef251's sparse fade falls 9.52 pp); k = 1
            (must fall below it) -- each n/a NATIVELY (:func:`fade_capacity`, decided before scoring) where fewer than
            :data:`FADE_CAPACITY` of the face-draws have a native k (THE ANCHOR's) predicting bytes beyond +-1 of the
            control k's. THE GATE'S OWN CAST carries THE GATE'S OWN FADE (:func:`gate_fade`).
G5g-grey    (a) faces written unbound (or R5b's placeholder) with any GATE-EXACT face-draw (an alias none) <= 0.1% of
            them; (b) 15bpp-native (THE GATE-EXACT FALLBACK included) <=> written ``15bpp``, and every 15bpp exact
            face-draw's (the instrument's; a fallback face's gate-exact ones, :meth:`Native.routes_x`) raster kind
            (:func:`raster_route`, decided as raster's renderer decides it: page x < 384
            BLUR; once an ``rt_end`` has run GENERATED; else IMAGE) in its face's written route: 100%. Controls: a
            15bpp face bound to an image; a GENERATED face's route written BLUR.
G5g-dev     the sidecar's off-modal counts (binding, uv, class; SUB face-draws drawn in another class) >= the gate's
            own. Controls: off_modal zeroed; sub.off_modal zeroed.
G5f         per written image: (a) its extras = the modal binding over its wearing faces' instrument face-draws
            (ties accepted; S1: ef038's shard 18 ties 1,183 / 1,183 with its co-located twin, whose packets its
            non-candidate gate-exact matches also land on); (b) all
            65,536 texels = raster's decode of the replay at its frame (sha re-checked); THE FRAME RULE -- F a key
            frame, MEMBERSHIP (a wearing face gate-exact on F's row to a packet of the binding) and THE TEXEL TEST
            (at every earlier key the gate sees the binding exactly on a wearing face, the decode inside the union
            of the wearing faces' uv boxes equals the PNG there); every gate-modal binding of a look ``vram`` face
            has an image. THE ALIAS RULE: a gate-exact match on a face the view writes single-sided and its winding
            shows BACK is no sighting (the plugin culls it; the packet at its corners is another face's). Controls:
            CLUT one row down; page one column right; the kit codec ``bgr555_rgba``; F one key late on an animated
            binding; F = key 0.
G5f-anim    per image: changes and versions over the declared span inside the union of the uv boxes EQUAL, the span
            covers the gate's exact span, each of its ends past the gate's on a key whose row draws the page (THE
            DRAWN-END RULE, :func:`undrawn_ends`; R5c S5's review), and the frozen count in THE BLIND INTERVAL
            (:func:`blind_interval`: at least the gate's face-draws, frozen between the gate's and the gate's plus the
            face-draws it cannot see, 1% slack -- the 1 pp share rule where the populations are equal; R5c S5), the
            sidecar's face-draws at most THE NATIVE CEILING (:func:`fd_ceiling`, the R5c review: the shown node-keys
            whose row draws the page, times their wearing faces). Controls: span cut short; span stretched to a key
            that draws no packet of the page; changes + 1; frozen zeroed; every face-draw frozen (the frozen ones n/a
            natively: the gate's own count within the slack); face-draws and frozen doubled (n/a natively where no
            ceiling is under twice the gate's own face-draws).
G5c-b       per shown node-key, faces whose FIRST written triangle (the one the plugin culls on) is on a
            single-sided primitive and shown BACK by the written winding, in view, informative, not divergent
            (``C_B_DIV_MAX``: the gate's own filter, its basis beside it -- a FLIP is front to the game's integer
            winding; the set-aside faces are reported by class, never scored):
            those with a gate-exact packet <= 0.1% -- a packet another written face explains there (a no-cull face, or
            one shown front) is an ALIAS, never a hit (S1: ef038's 1,035 of 1,041 such faces lie exactly on a
            co-located no-cull shard's drawn back face; 6 of 11,669 left, [B]'s per-draw count 3). An empty population
            is n/a, never a pass (ef227, ef429). Control: every primitive's doubleSided flipped.
G5d-a       sum ff9_draws = shown node-keys = draws.written; identified = written + off_keys. Controls: a node
            deleted; identified + 1.
G5d-b       (carry) the look sidecar's ``draws`` block = the ``--no-look`` sidecar's: a labelled REGRESSION PIN, n/a
            until a ``--no-look`` sidecar exists; one that is no R5b block (props version 2, or a look) FAILS.
            Controls: with_polys + 1; with_packets in place of with_polys.
G5d-c       textured key-row polygon packets explained exactly by no written prop face nor (within 1 px) a creature
            face, on a binding no written material carries: sidecar ``lacking.packets`` <= the gate's. Control:
            sidecar = gate + 1.
G5h         [S9] THE FOLD WEIGHT LAW as the viewer shows it, per fold quad (gate_props' FOLD READING of the WRITTEN
            mesh: a target moving one copy from a culled quad's c3 onto its c1, used by that face's second triangle
            alone) and shown node-key: the gate's integer-GTE corners of the quad (its ORIGINAL c3), matched within 1 px
            corner-ordered against ALL the row's packets, is DRAWN where its spot holds more packets than the other
            written faces within 1 px of them (THE ALIAS COUNT, :func:`fold_drawn`; CONTESTED, set apart and reported,
            where it holds no more: the gate reads no claim -- Shiva's culled crystal on its no-cull twin, a stacked
            draw, two faces of one GEOM on one spot); the written weight is collapsed (>= 0.5) exactly where it is not
            drawn, and where it is drawn with an informative second triangle the viewer shows that triangle
            (doubleSided, or its written winding front): 100% of the INFORMATIVE quad-keys (``|cross| >=
            INFORMATIVE`` on either integer triangle, every corner in front of the eye), SLIVERS (both triangles at
            most ``FLIP_HEIGHT_MAX`` px tall) set apart and reported. The look's instrument leaves out a fold quad a
            viewer shows by its second triangle alone (THE ALIAS RULE: its first single-sided and back). Its n/a is
            NATIVE (the R5c review, :func:`fold_native`): with no fold quad written it is n/a only where the gate itself
            finds no quad-key a culling viewer splits from the game (ef211, ef429: none to fold, [F]) -- a writer that
            drops the fold elsewhere FAILS. Controls: the weights read one key late; inverted; every fold triangle
            single-sided (where a drawn quad's second triangle is back) -- each n/a NATIVELY where it moves no scored
            quad-key.

THE GATE'S OWN CAST (:func:`standin`): the look the gate itself would accept -- every face its gate-modal values,
its stored colour, its images decoded at the first gate-exact key -- built WITHOUT any export. On it every part
passes by construction (the bars' measured basis) and every control is exercised. Until the writer exists (S1-S3)
it is what the controls perturb; from S4 the controls perturb the written cast itself.
"""
from __future__ import annotations

import hashlib
import io
import itertools
import json
import math
import struct
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from pathlib import Path
from statistics import median

import numpy as np

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO / "ff9mapkit"))
import ff9mapkit

# study scripts silently import the MAIN repo's kit unless pinned (memory: project-ff9-study-scripts-pin-main-repo)
assert Path(ff9mapkit.__file__).resolve().is_relative_to(_REPO), ff9mapkit.__file__

from ff9mapkit.models import _gltf_io
from ff9mapkit.summons import container as EC
from ff9mapkit.summons.view import vram as V

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gate_props as GP

#: raster.py is the oracle, imported BY PATH from its study and never moved into the kit
RASTER_DIR = _REPO / "studies" / "custom-summons" / "headless"
if str(RASTER_DIR) not in sys.path:
    sys.path.insert(0, str(RASTER_DIR))
import raster as R

assert Path(R.__file__).resolve().is_relative_to(_REPO), R.__file__

# ================================================================ bars: per-effect regression pins, basis beside each
#: THE INSTRUMENT (G1, gate-first's ``calib_exact`` on R5b's nine written casts): the exact share of G5c-p
#: candidates -- 40,285/40,295 ef211, 42,011/42,745 ef227, 4,175/4,175 ef429, 15,906/16,005 ef186, 34,074/36,332
#: ef179 (the gate blind to 6.21%), 25,216/25,235 ef038, 109,234/111,706 ef251, 1,167/1,167 ef261, 473,592/476,438
#: Ark. The pin is G1 less INSTRUMENT_DROP, never under INSTRUMENT_FLOOR (an effect without a G1 takes the floor).
INSTRUMENT_G1 = {211: 0.9998, 227: 0.9828, 429: 1.0, 186: 0.9938, 179: 0.9379, 38: 0.9992, 251: 0.9779,
                 261: 1.0, 381: 0.9940}
INSTRUMENT_DROP, INSTRUMENT_FLOOR = 0.01, 0.90
#: EXACT: a packet's integer corners EQUAL the gate's, every corner, in order -- 0 px. ONE constant, spent by ONE
#: matcher (:func:`exact_pairs`) for the instrument, the gate-exact test and the +1 px control alike, so the control
#: sees the instrument's tolerance (a 1 px instrument would pass every pin: they are floors)
EXACT_TOL = 0
#: ... its control, every candidate's integer corners +1 px in x: at most this exact (G1: 0-0.08%, ef251 88/111,706)
NUDGE_EXACT_MAX = 0.01
#: G5g-bind / G5g-uv on the LOOK population ([R] gate_g2 with the gate's own modal standing in for the written
#: kind: binding 99.839 / 100 / n/a / 100 / 100 / 100 / 100 / 100 / 99.957%; uv on ``vram`` faces 99.839 / 100 /
#: n/a / 100 / 99.968 / 100 / 99.971 / 100 / 99.988%; ef211 the thinnest, its 65 off-modal face-draws)
BIND_MIN, UV_MIN = 0.995, 0.995
#: G5g-class ([R]: drawn class 100 / 98.908 / n/a / 100 / 100 / 99.869 / 100 / 100 / 96.870%; Ark 0.87 pp over)
CLASS_MIN = 0.96
#: the written floats' tolerances: TEXCOORD_0 x 256 - 0.5 integral, COLOR_0 x 255 integral, vscale, alpha_cut
UV_TOL, COLOUR_TOL, VSCALE_TOL, ALPHA_CUT_TOL = 1e-3, 1e-4, 1e-6, 1e-9
#: THE ANCHOR (G5g-colour-p): the gate's own share, k per node-key under THE ARITY RULE with its own stored colour,
#: measured at S1 on R5b's nine written casts over the LOOK population (grey-native faces are G5g-grey's and
#: G5g-colour's alone): 71.59 / 97.13 / n/a / 85.80 / 95.01 / 98.50 / 94.46 / 100 / 83.40% (ef429 an empty
#: population). Over EVERY exact face-draw, [R] anchor2's basis, the same instrument reproduces [R] to the hundredth:
#: 71.59 / 97.37 / 100 / 85.80 / 95.01 / 98.50 / 94.89 / 100 / 83.47%. The pin is the share less ANCHOR_DROP; an effect
#: without a measured share takes ANCHOR_FLOOR.
ANCHOR_SHARE = {211: 0.7159, 227: 0.9713, 186: 0.8580, 179: 0.9501, 38: 0.9850, 251: 0.9446, 261: 1.0,
                381: 0.8340}
ANCHOR_DROP, ANCHOR_FLOOR = 0.03, 0.65
#: ... its pool-shift control must fall at least this far below the pin on at least one effect of a run (S1: 46.1 /
#: 68.1 / n/a / 73.1 / 86.7 / 85.2 / 51.1 / 24.7 / 65.3% -- >= 10 pp below on six effects; ef186 9.7 pp, ef179 5.3 pp)
ANCHOR_CTL_DROP = 0.10
#: the anchor reads channels whose written value is at least this (packet / written of a dark channel is noise)
ANCHOR_MIN_CHANNEL = 16
#: G5g-grey (a): faces written unbound that the gate sees drawn exactly, at most this share of them
GREY_A_MAX = 0.001
#: G5c-b: culled faces shown back by the written winding that the game drew exactly ([B]: 0 on eight effects,
#: ef038 3 of 11,817; the doubleSided-flipped control 2,224/2,224 ... 121,380/121,581)
C_B_MAX = 0.001
#: G5c-b's population is the faces NOT DIVERGENT: every integer corner within this many px of the floored float one
#: (``Shot``'s ``div``; inf where the integer winding turns -- the FLIP class -- or a corner falls behind the eye).
#: The design's population names no such filter; it is the gate's, and load-bearing: a FLIP face shown back by the
#: float winding is front in the integer GTE the game culls by, so the game draws it while the plugin culls it --
#: R5b's own G5c-p candidacy exclusion, and S9's territory, never a back face the writer wound wrong. Measured on the
#: nine grey casts (S1 review, re-measured by :func:`part_cb`'s own ``set_aside``; hits / n, the alias rule kept):
#: WITHOUT it ef211 2/403, ef227 0/5, ef186 41/5,271, ef179 4/1,076, ef038 86/11,813, ef251 636/66,480, ef261 0/321,
#: Ark 812/130,644 -- over the 0.1% bar on six; WITH it 0/380, n/a, 0/5,228, 0/1,068, 6/11,669 (1,035 aliased),
#: 0/65,586, 0/321, 0/129,364 (4,329 aliased). Set aside, faces / would-be hits: FLIP 2/2, -, 41/41, 4/4, 101/80,
#: 651/636, -, 986/812; finite > 1 px 21/0, 5/0, 2/0, 4/0, 43/0, 243/0, -, 294/0 -- every would-be hit is a FLIP.
C_B_DIV_MAX = 1
#: G5f-anim: THE BLIND INTERVAL's slack, a share of the larger population ([T]'s frozen shares: 94.9 / 17.4 / 0 /
#: 70.9 / 42.6 / 78.2 / 9.1 / 0 / 66.3%; S4's per-image gaps under 0.11 pp on eight effects, Ark 12.7 pp from the
#: instrument's blindness alone -- :func:`blind_interval`)
FROZEN_TOL = 0.01

#: THE CI-ONLY PARTS: a native population EMPTY on the nine ([R][X]: no face is SUB-modal, no exact face-draw is raw,
#: every effect runs at _Threshold 0.0295). Each is reported ``ci_only`` (neither pass nor n/a) and is excused from
#: "every control exercised" ONLY because ``test_gate_look.py`` runs it and its must-fail control on synthetic casts
#: (its ``CI_CASES``; ``view_gates`` fails a run whose study tests do not name one). On a capture where such a part
#: DOES have a population it is scored like any other.
CI_ONLY = ("G5g-class.sub", "G5g-class.vscale_raw", "G5g-class.alpha_cut_005")
#: ... and their controls
CI_ONLY_CONTROLS = ("G5g-class.sub_swapped", "G5g-class.vscale_raw_as_mod", "G5g-class.alpha_cut_005_as_0295")

#: [S8] G5g-fade: the k control read this many keys earlier on the same node must fall below the G5g-colour-p pin on
#: every effect it is scored on, and at least FADE_CTL_DROP below it on >= 1 effect of the run (between the two it
#: HOLDS, reported: a RUN-LEVEL control); k = 1 must fall below the pin ...
#: Measured (S8, the nine): >= 10 pp below on ef227 (57.3 pp), ef186 19.0, ef038 16.0, ef211 12.1, Ark 17.5; ef251
#: 9.52 pp below (81.94% against its pin 91.46%: 12.34 pp under its own faithful share 94.29%, 19.4% of its
#: face-draws moved -- a sparse fade, 625 of 5,639 node-keys) -- the design's per-effect 10 pp margin taken across the
#: run as the pool shift's is, the per-effect bar kept at the pin
FADE_EARLIER = 6
FADE_CTL_DROP = 0.10
#: ... and each control is n/a NATIVELY where fewer than this share of the LOOK population's exact face-draws have a
#: native k (THE ANCHOR's) whose predicted bytes differ from the control k's beyond +-1 (:func:`fade_capacity`) --
#: expected n/a: ef179 (43 of 501 node-keys faded [C]) and ef261 (0 of 151)
FADE_CAPACITY = 0.10

PARTS = ("instrument", "G5g-bind", "G5g-uv", "G5g-class", "G5g-colour", "G5g-colour-p", "G5g-fade", "G5g-grey",
         "G5g-dev", "G5f", "G5f-anim", "G5c-b", "G5d-a", "G5d-b", "G5d-c", "G5h")
#: the parts a look cast is judged by (``instrument`` judges the gate itself: :func:`gate_problems`, which EVERY
#: verdict -- :func:`look_passes`, :func:`look_control_verdict`, :func:`grey_expect` -- takes and enforces)
LOOK_PARTS = PARTS[1:]
#: LOOK_CONTROL: the grey (``--no-look``) cast must FAIL these and PASS those -- on an effect whose look population
#: AND G5c-b population are both non-empty (a PASS there must be able to fail: never ef227 or ef429, S1)
LOOK_CONTROL_FAIL = ("G5g-bind", "G5g-uv", "G5g-class", "G5g-colour", "G5g-grey", "G5f")
LOOK_CONTROL_PASS = ("G5c-b", "G5d-a")
#: every control, by the part it must fail
CONTROLS = {
    "instrument.nudge": "instrument", "G5g-bind.clut_down": "G5g-bind",
    "G5g-uv.rotated": "G5g-uv", "G5g-uv.no_half": "G5g-uv", "G5g-uv.v_flipped": "G5g-uv",
    "G5g-class.own_class": "G5g-class", "G5g-class.add_opa": "G5g-class", "G5g-class.alpha_cut_mask": "G5g-class",
    "G5g-colour.first_packet": "G5g-colour", "G5g-colour.bytes_plus_one": "G5g-colour",
    "G5g-colour-p.pool_shift": "G5g-colour-p", "G5g-fade.six_earlier": "G5g-fade", "G5g-fade.k_one": "G5g-fade",
    "G5g-grey.bound_15bpp": "G5g-grey", "G5g-grey.generated_as_blur": "G5g-grey",
    "G5g-dev.zeroed": "G5g-dev", "G5g-dev.sub_zeroed": "G5g-dev",
    "G5f.clut_down": "G5f", "G5f.page_right": "G5f", "G5f.codec": "G5f", "G5f.frame_late": "G5f",
    "G5f.frame_zero": "G5f", "G5f-anim.span_short": "G5f-anim", "G5f-anim.span_undrawn": "G5f-anim",
    "G5f-anim.changes_plus_one": "G5f-anim", "G5f-anim.frozen_zeroed": "G5f-anim", "G5f-anim.frozen_all": "G5f-anim",
    "G5f-anim.draws_doubled": "G5f-anim",
    "G5c-b.flipped": "G5c-b", "G5d-a.node_deleted": "G5d-a", "G5d-a.identified_plus_one": "G5d-a",
    "G5d-b.with_polys_plus_one": "G5d-b", "G5d-b.with_packets": "G5d-b", "G5d-c.plus_one": "G5d-c",
    "G5h.weights_late": "G5h", "G5h.inverted": "G5h", "G5h.single_sided": "G5h",
}
#: the controls judged ACROSS the run: each must fail on >= 1 effect, and where it cannot cross the bar it HOLDS
#: (reported). The pool shift (>= 10 pp below the pin, the design's own rule) and the packet's OWN class -- n/a
#: natively where no exact packet's own class differs from its drawn one; on ef227 its 1,127 differing face-draws
#: of 38,556 keep it at 97.08%, over the 96% bar (S1), so the run must show it fail on ef038 or Ark
RUN_LEVEL_CONTROLS = ("G5g-colour-p.pool_shift", "G5g-class.own_class", "G5g-fade.six_earlier")

PASS, FAIL, NA, CI = "pass", "FAIL", "n/a", "ci_only"
#: a RUN-LEVEL control (:data:`RUN_LEVEL_CONTROLS`) that does not cross its bar on this effect: reported, and the run
#: must show it fail on another effect
HOLDS = "holds"
WHITE = (255, 255, 255)
BLENDS = ("OPA", "ADD", "SUB")
GREY_KINDS = ("unbound", "15bpp", "placeholder", "missing", "split")
LOOK_KINDS = ("vram", "none")


# ================================================================ the packets, by the gate's own layout
@dataclass(frozen=True)
class Pk:
    """One polygon packet (codes 0x20-0x3C) read by the gate's own layout."""
    code: int
    n: int
    textured: bool
    gouraud: bool
    semi: bool
    raw: bool
    tpage: int
    clut: int
    depth: int
    binding: object                      # (tpage & 0x19F, clut -- 0 at 15bpp) or "none"
    uv: tuple                            # per corner (u, v); () untextured
    colours: tuple                       # per corner (r, g, b): word 0 repeated (flat), xy - 1 (gouraud)


def _rgb(w: int) -> tuple:
    return (w & 0xFF, (w >> 8) & 0xFF, (w >> 16) & 0xFF)


def packet(body: bytes) -> Pk | None:
    """The gate's read of one returned packet body -> :class:`Pk`, or None for no polygon (codes 0x40+ included:
    the blur and point-filtered quads carry no prop binding the look writes)."""
    if len(body) < 4:
        return None
    code = body[3]
    c = code & 0xFC
    xy = GP.XY.get(c)
    if xy is None or c >= 0x40:
        return None
    n = len(body) // 4
    w = struct.unpack_from(f"<{n}I", body)
    tex = bool(code & 4)
    if max(xy) + (1 if tex else 0) >= n:
        return None
    gour = bool(code & 0x10)
    if tex:
        uvw = [x + 1 for x in xy]
        uv = tuple((w[i] & 0xFF, (w[i] >> 8) & 0xFF) for i in uvw)
        clut = w[uvw[0]] >> 16
        tp = w[uvw[1]] >> 16
        depth = (tp >> 7) & 3
        binding = (tp & 0x19F, 0 if depth == 2 else clut)
    else:
        uv, clut, tp, depth, binding = (), 0, 0, -1, "none"
    cols = tuple(_rgb(w[x - 1]) for x in xy) if gour else (_rgb(w[0]),) * len(xy)
    return Pk(code, len(xy), tex, gour, bool(code & 2), bool(code & 1) and tex, tp, clut, depth, binding, uv, cols)


def exact_pairs(ix, pts):
    """THE gate's exact matcher (``EXACT_TOL``): integer corners against one row's packet index -> (query index,
    packet position) of every packet equal to them, corner for corner. The instrument, the gate-exact test and the
    +1 px control all match through here."""
    fa, pa, _d = ix.pairs(pts, EXACT_TOL)
    return fa, pa


def _kind(binding) -> str:
    """A binding's population kind: ``none`` (untextured), ``grey15`` (15bpp: depth 2 or 3), else ``vram``."""
    return "none" if binding == "none" else "grey15" if is_15bpp(binding) else "vram"


def written_kind(wf) -> str:
    """A written face's kind on the populations' scale: ``vram`` / ``none`` / ``grey15`` (written ``15bpp``), else
    ``grey`` (unbound, R5b's placeholder, no look material)."""
    if wf is None:
        return "grey"
    return wf.kind if wf.kind in ("vram", "none") else "grey15" if wf.kind == "15bpp" else "grey"


def depth_of(binding) -> int:
    return -1 if binding == "none" else (binding[0] >> 7) & 3


def is_15bpp(binding) -> bool:
    return depth_of(binding) in (2, 3)


def binding_text(b) -> str:
    return "none" if b == "none" else f"{b[0]:04x}_{b[1]:04x}"


# ================================================================ THE WALK: FrameBuilder over every row, once
class Walk:
    """One walk of ``raster.FrameBuilder`` over every row's prims in capture order -> per prim: the DRAWN class
    (the mesh it lands in: textured, blend, alpha -- THE DRAWN-CLASS LAW), its OWN class (its own tpage abr, an
    untextured semi prim's abr the DR_TPAGE walk state -- THE WALK STATE), and for a 15bpp textured prim raster's
    own per-draw route kind, decided as raster's renderer decides it, when the prim's mesh command executes
    (:func:`raster_route`: page x < 384 BLUR; once an ``rt_end`` -- a DR_AREA back to the screen -- has run, this
    frame or earlier, GENERATED; else IMAGE: a 15bpp prim drawn INTO the cast's first target is IMAGE); per row the
    sub order FrameBuilder ran (Ark's swap included)."""

    def __init__(self, cap, effect: int):
        keys = R.KeyState()
        self.settings = R.play_settings(effect)
        self.effect = effect
        fb = R.FrameBuilder(effect, self.settings, keys)
        self.drawn, self.own, self.route, self.sub_of_row = {}, {}, {}, {}
        self.faults = 0
        st = {"gi": None, "m15": defaultdict(list)}
        #: raster's ``Renderer.gen_created`` (PSXTextureMgr.isCreateGenTexture): set by the first ``rt_end`` the
        #: command buffers execute, and kept from frame to frame
        gen = {"created": False}
        orig_mesh = fb._mesh

        def rec(key, code):
            m = orig_mesh(key, code)
            gi = st["gi"]
            if gi is not None:
                tex = R.is_texture(key)
                self.drawn[gi] = (bool(tex), BLENDS[min(R.blend_mode(key), 2)], m.alpha if code & 2 else 128)
                if tex and R.texture_mode(key) == 2:
                    st["m15"][id(m)].append(gi)          # routed when its mesh RENDERS (raster's texture_for)
            return m
        fb._mesh = rec
        rows = defaultdict(list)
        for i, (row, _otz, _body) in enumerate(cap.prims):
            rows[row].append(i)
        frame_of = {r: cap.camera[r]["frame"] for r in range(len(cap.camera))}
        for row in sorted(rows):
            idx = rows[row]
            prims = [(cap.prims[i][2][3], cap.prims[i][2], cap.prims[i][1]) for i in idx]
            add = fb._add

            def add_i(code, body, _idx=idx, _add=add):
                gi = st["gi"] = _idx[fb.index]
                if code & 2 and (code & 0xFC) in GP.XY:
                    if code & 4:
                        pk = packet(body)
                        abr = (pk.tpage >> 5) & 3 if pk is not None else 0
                    else:
                        abr = keys.cur_abr                       # THE WALK STATE, before this prim's own add
                    self.own[gi] = (bool(code & 4), "SUB" if abr == 2 else "ADD", R.ABR_ALPHA[abr])
                elif (code & 0xFC) in GP.XY:
                    self.own[gi] = (bool(code & 4), "OPA", 128)
                _add(code, body)
            fb._add = add_i
            st["m15"] = defaultdict(list)
            cmds, faults = fb.build(prims, frame_index=frame_of.get(row, 0))
            fb._add = add
            # THE ROUTE, raster's own (Renderer.render + texture_for): a 15bpp mesh's kind is decided when its
            # command executes -- BLUR below page x 384, GENERATED once an rt_end has run (this frame or any earlier),
            # else IMAGE; a mesh a fault kept out of the buffer never renders and takes no route
            for c in cmds:
                if c.kind == "rt_end":
                    gen["created"] = True
                elif c.kind == "mesh":
                    for gi in st["m15"].get(id(c.mesh), ()):
                        self.route[gi] = raster_route(c.mesh.key, gen["created"], effect)
            self.faults += len(faults)
            self.sub_of_row[row] = fb.sub_order
        st["gi"] = None


def raster_route(key: int, gen_created: bool, effect: int) -> str:
    """``raster.Renderer.texture_for``'s kind for a 15bpp mesh key (texture mode 2) at render time: BLUR (the page
    x < 384, ``is_blur_texture``), Stop's own VRAM page (IMAGE), GENERATED once the cast's target exists, else IMAGE.
    (raster's BACKGROUND -- a key on the battle-ground capture -- needs the host's capture call, which no ff9cast
    records: not modelled, as R5c's grey route does not read it.)"""
    tkey = key & R.TEX_KEY_MASK
    if R.is_blur_texture(tkey):
        return "BLUR"
    if effect == R.EF_STOP and tkey == 0x578000:
        return "IMAGE"
    return "GENERATED" if gen_created else "IMAGE"


def route_text(kinds) -> str:
    """The written route that names these raster kinds (``ff9_route``): BLUR, GENERATED, or VRAM for IMAGE."""
    return "+".join(sorted({"IMAGE": "VRAM"}.get(k, k) for k in kinds))


def route_holds(kind: str, route) -> bool:
    """A 15bpp face-draw's raster kind lies in its face's written route: BLUR -> ``BLUR``; GENERATED -> a route
    holding GENERATED; IMAGE -> ``VRAM`` or ``MIXED``."""
    if not isinstance(route, str):
        return False
    parts = set(route.split("+"))
    if kind == "BLUR":
        return route == "BLUR"
    if kind == "GENERATED":
        return "GENERATED" in parts
    return bool(parts & {"VRAM", "MIXED"})


def vscale(colour: float, textured: bool, alpha: int, raw: bool) -> float:
    """THE SCALE: COLOR_DATA[col_intensity] x a_eff / 255, a_eff the mesh alpha a raw or untextured prim keeps and
    a modulated textured prim doubles (``raster.Mesh.shade_alpha``)."""
    a = alpha if (raw or not textured) else min(255, alpha << 1)
    return colour * a / 255.0


# ================================================================ the NATIVE side of one cast
class Native:
    """The gate's own reading of one written cast's GEOMETRY against its raw capture: the instrument's exact
    face-draws, THE POPULATIONS, each packet's values and drawn class, and the gate-exact faces G5f / G5c-b / G5d-c
    read. It reads the written glb only for the pose (as G5c does) -- never its look."""

    def __init__(self, cap, glb_path, *, effect: int | None = None, progress=None):
        t0 = time.time()
        self.cap, self.glb = cap, Path(glb_path)
        self.effect = int(cap.effect if effect is None else effect)
        pg = self.pg = GP.PropGates(cap, glb_path, controls=False)
        pw = self.pw = pg.pw
        W = self.W = pg.W
        self.walk = Walk(cap, self.effect)
        self.settings = self.walk.settings
        self.threshold = 0.05 if self.settings["col_threshold"] else 0.0295
        self.colour = R.COLOR_DATA[self.settings["col_intensity"]]
        self.t_walk = round(time.time() - t0, 1)
        self.mm_of = {}
        for n in pw.nodes:
            mm = pg.mm(n)
            if mm.geom is not None:
                self.mm_of.setdefault(n.mesh, mm)
        self.refused = sorted({m.refused for m in pg.maps.values() if m.refused})
        self._pk: dict[int, Pk | None] = {}
        self._stored = {}
        self.frames = list(pw.frames)
        self.rows = [pg.row_of[f] for f in self.frames]
        self.nk = []                          # node-key -> (node index, key)
        self.fd_nk, self.fd_mf, self.fd_S = [], [], []
        #: key -> [(node-key, (mesh, face), packets, front)]: every GATE-EXACT face (no candidacy), with whether the
        #: written winding shows it front
        self.allx = defaultdict(list)
        #: G5c-b: per back-shown face (seen, informative) -> ((mesh, face), node-key, per exact packet the OTHER
        #: written faces matching it exactly at that key ((mesh, face), front), its divergence ``div`` (px; inf for a
        #: FLIP or a corner behind the eye), its class: "" / "flip" / "behind" / "div") -- :func:`part_cb` scores
        #: ``div <= C_B_DIV_MAX`` and reports the rest
        self.back = []
        self.unexplained = {}                 # key -> textured packets no written prop or creature face explains
        self.creature_bindings = set()        # the bindings of packets the creature's written faces explain
        #: [S9] G5h: per fold quad (THE FOLD READING, gate_props) and shown node-key, :meth:`_fold_records`' record
        self.fold_recs = []
        self.stat = Counter()
        cre = GP.CreatureFaces(W, cap)
        for i, f in enumerate(self.frames):
            row = self.rows[i]
            cam = W.camera(i)
            eye = np.asarray(cam[0], float)
            crow = cap.camera[row]
            shots = [GP.Shot(pw, n, i, pg.mm(n), cam, eye, crow) for n in pw.nodes
                     if pg.mm(n).geom is not None and pw.shown(n, i)]
            pk = GP.Packets(cap, pg.prims_of.get(row, ()))
            explained = set()
            owners = defaultdict(list)                       # packet -> [(node-key, (mesh, face), front)]
            backs = []
            #: [S9] G5h's ALIAS COUNT: each four-corner packet -> the written faces within 1 px of it, corner-ordered
            #: ((node-key, face), whether the viewer shows the face there) -- read once every shot of the key is in
            cover = defaultdict(list)
            folded = []
            for s in shots:
                nki = len(self.nk)
                self.nk.append((s.n.index, i))
                mi = s.n.mesh
                for k, fk in s.f.items():
                    if k == 4:                               # [S9] G5h's NATIVE fold evidence, A-like (the review)
                        self.stat["fold_native_split"] += int(fk["fold"].sum())
                    ix = pk.k.get(k)
                    if ix is None or not len(ix.ids):
                        continue
                    ipts = s.iscr[fk["cw"]]
                    fids = fk["fids"]
                    okz = np.nonzero((s.iz[fk["cw"]] > 0).all(1))[0]
                    if k == 4 and any(x.mm.fold_face for x in shots):
                        f1, p1, _d1 = ix.pairs(ipts[okz], 1)
                        shown = fk["shown"] | fk["shown2"]
                        for a, b in zip(okz[f1].tolist(), ix.ids[p1].tolist()):
                            cover[b].append(((nki, int(fids[a])), bool(shown[a])))
                    fa, pa = exact_pairs(ix, ipts[okz])
                    sall = defaultdict(list)
                    for a, b in zip(fa.tolist(), ix.ids[pa].tolist()):
                        sall[int(okz[a])].append(b)
                    if k == 4:                               # ... B-like: see _native_b
                        self.stat["fold_native_drawn_back"] += self._native_b(s, fk, ipts, sall)
                    for a, ps in sall.items():
                        explained.update(ps)
                        mf, front = (mi, int(fids[a])), bool(s.face_front[fids[a]])
                        self.allx[i].append((nki, mf, tuple(sorted(ps)), front))
                        for q in ps:
                            owners[q].append((nki, mf, front))
                    back = fk["seen"] & fk["big"] & ~s.face_front[fids]
                    for a in np.nonzero(back)[0].tolist():
                        d = float(fk["div"][a])
                        why = ("flip" if fk["flip"][a] else "behind" if math.isinf(d) else "div" if d > 1 else "")
                        backs.append(((mi, int(fids[a])), nki, tuple(sall.get(a, ())), d, why))
                    # THE ALIAS RULE on the instrument (R5c S9): a fold quad a viewer shows by its second triangle
                    # alone (``fold_second``: its first single-sided and back) is no sighting -- its exact packets may
                    # be a co-located face's (Shiva's no-cull twins) -- so the look's populations stay S8's
                    cand = fk["cand"] & (fk["div"] <= 1) & ~fk.get("fold_second", np.zeros(len(fids), bool))
                    sel = np.nonzero(cand)[0]
                    if not len(sel):
                        continue
                    self.stat["cand"] += len(sel)
                    fi0, pi0 = exact_pairs(ix, ipts[sel])
                    ctl = ipts[sel].copy()
                    ctl[..., 0] += 1
                    fic, _pic = exact_pairs(ix, ctl)
                    self.stat["nudge_exact"] += len(set(fic.tolist()))
                    S = defaultdict(list)
                    for a, b in zip(fi0.tolist(), ix.ids[pi0].tolist()):
                        S[a].append(b)
                    self.stat["exact"] += len(S)
                    for a, ps in S.items():
                        ps = sorted(p for p in ps if self.pk(p) is not None)
                        if not ps:
                            self.stat["exact_no_polygon"] += 1
                            continue
                        self.fd_nk.append(nki)
                        self.fd_mf.append((mi, int(fids[sel[a]])))
                        self.fd_S.append(tuple(ps))
                if s.mm.fold_face:                           # [S9] G5h's quad-keys, once the key's cover is in
                    folded.append((s, nki))
            for s, nki in folded:
                self._fold_records(s, nki, i, pk, cover)
            for mf, nki, ps, d, why in backs:
                self.back.append((mf, nki, tuple((q, tuple((omf, ofr) for onk, omf, ofr in owners[q]
                                                           if (onk, omf) != (nki, mf))) for q in ps), d, why))
            # G5d-c: textured key-row polygon packets no written prop face explains exactly, nor a creature face
            lack = [p for p in pg.prims_of.get(row, ()) if p not in explained and (self.pk(p) or _NOPK).textured]
            if lack and cre.ok:
                lk = set(lack)
                for k, pts in cre.faces(i, row).items():
                    ix = pk.k.get(k)
                    if ix is None or not len(pts):
                        continue
                    _fi, pi, _d = ix.pairs(pts, 1)
                    got = set(ix.ids[pi].tolist())
                    lk -= got
                    self.creature_bindings.update((self.pk(p) or _NOPK).binding for p in got)
                lack = sorted(lk)
            self.unexplained[i] = lack
            if progress is not None:
                progress(i + 1, len(self.frames))
        self.t_pass = round(time.time() - t0, 1)
        self._populations()
        self.seconds = round(time.time() - t0, 1)

    # -------------------------------------------------- [S9] G5h: THE FOLD WEIGHT LAW as the gate sees it
    @staticmethod
    def _native_b(s, fk, ipts, sall) -> int:
        """G5h's NATIVE fold evidence, its B half (the R5c review: G5h's population was the WRITER's fold quads alone, so
        a writer that folded nothing left it n/a): at one shot, the culled quads NOT written as folds, every corner in
        front of the eye, gate-exact on a row packet, whose integer second triangle is BACK by >= INFORMATIVE on a
        single-sided primitive -- a half the game drew that a viewer culls. The gate reads no claim, so a co-located
        face's packet counts too: this half OVER-counts (measured beside the written folds: ef227 144, ef261 25, Ark
        4,436 quad-keys), which only ever turns an n/a into a FAIL -- it decides G5h's n/a and nothing else. The A half
        is the shot's fold split (``fk["fold"]``: a culled quad shown by its second triangle alone, the plugin deciding
        it on the first)."""
        if not sall:
            return 0
        mm = s.mm
        fids = fk["fids"]
        at = np.array(sorted(sall), np.int64)
        c2 = GP._xcross(ipts[at], 1, 3, 2)
        t2 = mm.rep2_tri[fids[at]]
        ds2 = np.where(t2 >= 0, mm.mesh.double_sided[np.maximum(t2, 0)], False)
        hit = ~fk["nc"][at] & ~fk["folded"][at] & (c2 <= -GP.INFORMATIVE) & ~ds2
        return int(hit.sum())

    def _fold_records(self, s, nki: int, i: int, pk, cover: dict) -> None:
        """G5h's quad-keys of one shot: per fold quad of the node's mesh (gate_props' FOLD READING: the face, its target,
        its fold triangle), the gate's OWN integer-GTE corners of the quad -- its ORIGINAL c3, the pool vertex (the
        re-quantised written pose, as the instrument reads it) -- matched corner-ordered within 1 px against ALL the
        row's packets, DRAWN by THE ALIAS COUNT (:func:`fold_drawn` over ``cover``), each triangle's integer cross and
        height, the written weight at this key and the key before, the fold triangle's primitive's doubleSided and its
        written winding's front with c3' at rest (the triangle as drawn at weight 0)."""
        mm, n = s.mm, s.n
        mesh = mm.mesh
        w_now = self.pw.weights(n, i)
        w_prev = self.pw.weights(n, max(i - 1, 0))
        ix = pk.k.get(4)
        V, eye, flip, bone = s.V, s.eye, s.flip, s.bone
        for fid, j in sorted(mm.fold_face.items()):
            cw = mm.vert_pad[fid]
            ipts = s.iscr[cw]
            behind = bool((s.iz[cw] <= 0).any())
            matched = []
            if ix is not None and len(ix.ids) and not behind:
                _fa, pa, _d = ix.pairs(ipts[None], 1)
                matched = ix.ids[pa].tolist()
            drawn, n_pk, n_other = fold_drawn(matched, cover, (nki, int(fid)))
            c1 = int(GP._xcross(ipts[None], 0, 1, 2)[0])
            c2 = int(GP._xcross(ipts[None], 1, 3, 2)[0])

            def height(a, b, c, cr):
                e = [np.hypot(*(ipts[q] - ipts[p]).astype(float)) for p, q in ((a, b), (b, c), (c, a))]
                return abs(cr) / max(max(e), 1.0)
            tri = [int(x) for x in mesh.tris[mm.rep2_tri[fid]]]
            c3c = int(mm.fold_c3[fid])
            rest = [int(cw[3]) if x == c3c else x for x in tri]        # the fold triangle with c3' at its rest
            a, b, c = V[rest[0]], V[rest[1]], V[rest[2]]
            front2 = bool(((np.cross(b - a, c - a) * (eye - a)).sum() > 0) ^ flip[bone[rest[0]]])
            self.fold_recs.append({
                "nki": nki, "key": i, "node": n.index, "mf": (n.mesh, int(fid)), "target": int(j),
                "drawn": drawn, "packets": n_pk, "others": n_other, "behind": behind, "c1": c1, "c2": c2,
                # off the PSX plane (its box meets no pixel of it), or a corner on the GTE clamp (-1024 / 1023: the
                # saturated corner no packet need repeat) -- set apart: the viewer shows nothing there worth a verdict
                "unseen": bool(ipts[:, 0].max() < 0 or ipts[:, 0].min() >= GP.SCREEN_W or ipts[:, 1].max() < 0
                               or ipts[:, 1].min() >= GP.SCREEN_H),
                "clamped": bool(((ipts == -1024) | (ipts == 1023)).any()),
                "sliver": height(0, 1, 2, c1) <= GP.FLIP_HEIGHT_MAX and height(1, 3, 2, c2) <= GP.FLIP_HEIGHT_MAX,
                "w": float(w_now[j]) if j < len(w_now) else math.nan,
                "w_prev": float(w_prev[j]) if j < len(w_prev) else math.nan,
                "ds2": bool(mesh.double_sided[mm.rep2_tri[fid]]), "front2": front2})

    # -------------------------------------------------- packets
    def pk(self, p: int) -> Pk | None:
        got = self._pk.get(p, _MISS)
        if got is _MISS:
            got = self._pk[p] = packet(self.cap.prims[p][2])
        return got

    # -------------------------------------------------- the faces' keys, stored colour
    def fkey(self, mf) -> tuple:
        mm = self.mm_of[mf[0]]
        return (mm.geom.base, mm.exploded, mf[1])

    def corners(self, mf) -> int:
        return len(self.mm_of[mf[0]].geom.faces[mf[1]])

    def stored(self, base: int, fid: int, shift: int = 0) -> tuple:
        """The container face's own colour per corner, at the FACE's arity expanded to its corners: a flat face's
        ``rgb`` at every corner, a gouraud face's colour-pool words (``shift``: the pool index moved, a control)."""
        fl = self._stored.get((base, shift))
        if fl is None:
            blob = self.cap.container
            g = EC.parse_geom(blob, base)
            fl = []
            for m in g.meshes:
                for f in EC.iter_primitives(blob, g, m):
                    n = len(f["v"])
                    if "rgb" in f:
                        fl.append((tuple(f["rgb"]),) * n)
                    else:
                        o = g.base + m.p_colors
                        fl.append(tuple(tuple(blob[o + 4 * (k + shift):o + 4 * (k + shift) + 3]) for k in f["col"]))
            self._stored[(base, shift)] = fl
        return fl[fid]

    def stored_mf(self, mf, shift: int = 0) -> tuple:
        b, _e, fid = self.fkey(mf)
        return self.stored(b, fid, shift)

    # -------------------------------------------------- THE POPULATIONS and the per-face groups
    def _values(self, S) -> tuple:
        """One exact face-draw's packet values, as SETS over its packets S: (bindings, uvs, drawn classes, own classes,
        raw bits, 15bpp route kinds, any SUB drawn)."""
        walk = self.walk
        pks = [self.pk(p) for p in S]
        return (tuple(dict.fromkeys(q.binding for q in pks)),
                tuple(dict.fromkeys(q.uv for q in pks if q.textured)),
                tuple(dict.fromkeys(walk.drawn.get(p) for p in S)),
                tuple(dict.fromkeys(walk.own.get(p) for p in S)),
                tuple(dict.fromkeys(q.raw for q in pks if q.textured)) or (False,),
                tuple(dict.fromkeys(walk.route[p] for p, q in zip(S, pks) if is_15bpp(q.binding)
                                    and p in walk.route)),
                any((walk.drawn.get(p) or ("", "", 0))[1] == "SUB" for p in S))

    @staticmethod
    def _per():
        return defaultdict(lambda: {"bind": Counter(), "uv": Counter(), "cls": Counter(), "own": Counter(),
                                    "raw": Counter(), "route": Counter(), "fds": 0, "order0": 0, "sub_n": 0})

    def _add_per(self, pf, vals, row) -> None:
        bset, uvset, cset, oset, rset, routes, sub = vals
        pf["fds"] += 1
        for name, vs in (("bind", bset), ("uv", uvset), ("cls", cset), ("own", oset), ("raw", rset),
                         ("route", routes)):
            for v in vs:
                pf[name][v] += 1
        pf["sub_n"] += sub
        pf["order0"] += self.walk.sub_of_row.get(row, 2) == 0           # THE SUB LAW reads every face-draw's frame

    @staticmethod
    def _modal_of(per) -> dict:
        """Per face key, the gate's own modal values over its face-draws (``per``)."""
        modal = {}
        for fk, pf in per.items():
            mb, top = pf["bind"].most_common(1)[0]
            # a TIE at the top (coincident packets of two bindings on every face-draw: co-located duplicates the gate
            # cannot part) leaves the face's kind open between the tied bindings' kinds: the first seen is reported,
            # and a part a kind decides accepts any tied kind the writer chose
            kinds = frozenset(_kind(b) for b, n in pf["bind"].items() if n == top)
            kind = _kind(mb)
            # the drawn class the same way: a tie at the top is open between its classes, and a face is SUB-MODAL only
            # where SUB wins outright -- Ark's 264 faces whose every face-draw holds a coincident ADD127 and SUB127
            # packet (8,110 face-draws) are tied, not SUB-modal (THE SUB LAW's population stays empty on the nine, as
            # the writer's basis measures it); the class reported prefers a tied non-SUB class
            ctop = pf["cls"].most_common(1)[0][1]
            ctied = [c for c, n in pf["cls"].items() if n == ctop]
            cls = next((c for c in ctied if c is not None and c[1] != "SUB"), ctied[0])
            law = "first" if 2 * pf["order0"] > pf["fds"] else "after"
            modal[fk] = {
                "kind": kind, "kinds": kinds, "binding": mb, "fds": pf["fds"],
                "uv": pf["uv"].most_common(1)[0][0] if pf["uv"] else None,
                "cls": cls, "cls_tied": frozenset(ctied), "own": pf["own"].most_common(1)[0][0],
                "raw": pf["raw"].most_common(1)[0][0],
                "route": route_text(pf["route"]) if pf["route"] else None,
                "sub": law if cls is not None and cls[1] == "SUB" else None, "sub_law": law,
                "sub_fds": pf["sub_n"]}
        return modal

    def _populations(self):
        per = self._per()
        self.g = defaultdict(lambda: {"bind": Counter(), "uv": Counter(), "cls": Counter(), "raw": Counter(),
                                      "route": Counter(), "sub": 0, "n": 0})
        for nki, mf, S in zip(self.fd_nk, self.fd_mf, self.fd_S):
            vals = self._values(S)
            bset, uvset, cset, _oset, rset, routes, sub = vals
            row = self.rows[self.nk[nki][1]]
            self._add_per(per[self.fkey(mf)], vals, row)
            gm = self.g[mf]
            gm["n"] += 1
            gm["bind"][frozenset(bset)] += 1
            gm["uv"][frozenset(uvset)] += 1
            gm["cls"][frozenset(cset)] += 1
            gm["raw"][frozenset(rset)] += 1
            if routes:
                gm["route"][frozenset(routes)] += 1
            gm["sub"] += sub
        self.modal = self._modal_of(per)
        self.kind_of_mf = {mf: self.modal[self.fkey(mf)]["kind"] for mf in self.g}
        self.kinds_of_mf = {mf: self.modal[self.fkey(mf)]["kinds"] for mf in self.g}
        fd_kind = Counter(self.kind_of_mf[mf] for mf in self.fd_mf)
        self.pop = {"faces": dict(Counter(m["kind"] for m in self.modal.values())),
                    "face_draws": dict(fd_kind),
                    "look_face_draws": fd_kind["vram"] + fd_kind["none"], "grey_face_draws": fd_kind["grey15"],
                    "tied_faces": sum(1 for m in self.modal.values() if len(m["kinds"]) > 1),
                    "tied_face_draws": sum(m["fds"] for m in self.modal.values() if len(m["kinds"]) > 1)}
        self._by_ds = {}

    # -------------------------------------------------- the GATE-EXACT evidence on a view (THE ALIAS RULE)
    @staticmethod
    def seen(view, mf, front: bool) -> bool:
        """THE ALIAS RULE: a gate-exact match on a face counts unless the view writes the face single-sided and its
        written winding shows it BACK at that key -- the plugin culls it, so a packet at its corners is another face's
        (Shiva's co-located shards: a culled shard's back face lies exactly on the no-cull shard's drawn packet)."""
        if front:
            return True
        wf = view.faces.get(mf) if view is not None else None
        return wf is not None and bool(wf.ds)

    def _ds_cache(self, view) -> dict:
        """The alias-dependent readings of a view, cached by what they depend on: which faces it writes double-sided
        (every control view of one cast shares them)."""
        key = None if view is None else frozenset(mf for mf, wf in view.faces.items() if wf.ds)
        got = self._by_ds.get(key)
        if got is None:
            got = self._by_ds[key] = {}
        return got

    def sightings(self, view) -> tuple:
        """G5f's GATE-EXACT evidence on a view -> (binding -> key -> faces, face -> Counter of bindings, per face-draw),
        every exact face counted but an ALIAS (:meth:`seen`)."""
        c = self._ds_cache(view)
        if "sight" not in c:
            sight = defaultdict(lambda: defaultdict(set))
            ax = defaultdict(Counter)
            for i, recs in self.allx.items():
                for _nki, mf, ps, front in recs:
                    if not self.seen(view, mf, front):
                        continue
                    for b in dict.fromkeys(q.binding for q in (self.pk(p) for p in ps) if q is not None and q.textured):
                        sight[b][i].add(mf)
                        ax[mf][b] += 1
            c["sight"] = (sight, ax)
        return c["sight"]

    def exact_faces(self, view) -> dict:
        """Every face with a GATE-EXACT face-draw (integer GTE, ``EXACT_TOL``, no candidacy) that is no alias
        (:meth:`seen`) -> its number of such face-draws: the faces the game drew exactly (G5g-grey (a)'s basis)."""
        c = self._ds_cache(view)
        if "exact" not in c:
            n = Counter()
            for recs in self.allx.values():
                for _nki, mf, _ps, front in recs:
                    if self.seen(view, mf, front):
                        n[mf] += 1
            c["exact"] = dict(n)
        return c["exact"]

    def modal_x(self, view) -> dict:
        """THE GATE-EXACT FALLBACK: per face key with NO instrument face-draw (none of its faces a G5c-p candidate drawn
        exactly), the gate's own modal values over its gate-exact, non-alias face-draws -- the faces the game drew
        exactly that the scored populations leave out (S1: ef227 138 faces, ef186 448, ef179 335 ...). They are no part
        of bind / uv / class; a writer must still not leave them unbound (G5g-grey (a)), and a 15bpp one is
        15bpp-native (G5g-grey (b))."""
        c = self._ds_cache(view)
        if "modal_x" not in c:
            per = self._per()
            for i, recs in self.allx.items():
                row = self.rows[i]
                for _nki, mf, ps, front in recs:
                    fk = self.fkey(mf)
                    if fk in self.modal or not self.seen(view, mf, front):
                        continue
                    S = tuple(p for p in ps if self.pk(p) is not None)
                    if S:
                        self._add_per(per[fk], self._values(S), row)
            c["modal_x"] = self._modal_of(per)
        return c["modal_x"]

    def native(self, mf, view) -> dict | None:
        """A face's native modal: the instrument's (THE POPULATIONS), else THE GATE-EXACT FALLBACK's, else None."""
        fk = self.fkey(mf)
        m = self.modal.get(fk)
        return m if m is not None else self.modal_x(view).get(fk)

    def routes_x(self, view) -> dict:
        """THE GATE-EXACT FALLBACK's routes: per face with NO instrument face-draw (``mf`` not in :attr:`g`), a Counter
        of its gate-exact, non-alias face-draws' 15bpp raster kinds (as sets) -- the face-draws G5g-grey (b) checks
        against the face's written route where the instrument has none (S1 review: ef227's 8 and Ark's 20 15bpp
        faces that enter 15bpp-native through the fallback)."""
        c = self._ds_cache(view)
        if "routes_x" not in c:
            walk = self.walk
            out = defaultdict(Counter)
            for recs in self.allx.values():
                for _nki, mf, ps, front in recs:
                    if mf in self.g or not self.seen(view, mf, front):
                        continue
                    ks = tuple(dict.fromkeys(walk.route[p] for p in ps if p in walk.route
                                             and is_15bpp((self.pk(p) or _NOPK).binding)))
                    if ks:
                        out[mf][frozenset(ks)] += 1
            c["routes_x"] = dict(out)
        return c["routes_x"]

    def face_routes(self, mf, view) -> dict:
        """A face's 15bpp face-draws' raster kinds -> Counter of kind sets: the instrument's face-draws where it has
        any, else its gate-exact ones (:meth:`routes_x`)."""
        return self.g[mf]["route"] if mf in self.g else self.routes_x(view).get(mf, {})

    # -------------------------------------------------- helpers over the face keys
    def look_mfs(self, kinds=LOOK_KINDS):
        return [mf for mf, k in self.kind_of_mf.items() if k in kinds]

    def all_faces(self):
        for mi, mm in sorted(self.mm_of.items()):
            for fid in range(len(mm.geom.faces)):
                yield (mi, fid)

    def instrument(self) -> dict:
        st = self.stat
        g1 = INSTRUMENT_G1.get(self.effect)
        pin = max(INSTRUMENT_FLOOR, (g1 - INSTRUMENT_DROP) if g1 is not None else INSTRUMENT_FLOOR)
        share = st["exact"] / st["cand"] if st["cand"] else math.nan
        nudge = st["nudge_exact"] / st["cand"] if st["cand"] else math.nan
        ok = st["cand"] > 0 and share >= pin
        return {"verdict": (PASS if ok else FAIL) if st["cand"] else NA, "cand": st["cand"], "exact": st["exact"],
                "share": share, "pin": pin, "g1": g1, "nudge": nudge, "nudge_exact": st["nudge_exact"],
                "nudge_verdict": NA if not st["cand"] else "fails" if nudge <= NUDGE_EXACT_MAX else "PASSES",
                "no_polygon": st["exact_no_polygon"], "walk_faults": self.walk.faults}


_MISS = object()
_NOPK = Pk(0, 0, False, False, False, False, 0, 0, -1, "none", (), ())


# ================================================================ the WRITTEN side: a look view
@dataclass(frozen=True)
class WFace:
    """One written face's look, read off its first triangle's material and its corners' written copies -- a quad's
    SECOND triangle held to it (the R5c review): the same material (a fold quad's: its ``|fold`` twin, the same in all
    but its name, sidedness and ``ff9_fold``), and c1 / c2 as it uses them carrying the first triangle's TEXCOORD_0 and
    COLOR_0 -- else the face is ``split`` (no one look a viewer shows: scored like a face with no look material)."""
    kind: str                                  # vram | none | unbound | 15bpp | placeholder | missing | split
    binding: object = None                     # (tpage & 0x19F, clut) for vram, "none" for none
    image: str | None = None
    uvf: tuple | None = None                # per corner (s, t), TEXCOORD_0
    col: tuple | None = None                # per corner (r, g, b, a) x 255, COLOR_0
    cls: tuple | None = None                # (textured, blend, alpha)
    raw: bool | None = None
    vscale: float | None = None
    alpha_cut: float | None = None
    sub: str | None = None
    route: str | None = None
    ds: bool | None = None                  # the first triangle's primitive doubleSided


@dataclass
class Img:
    name: str
    binding: tuple                             # (tpage & 0x19F, clut)
    tpage: int
    clut: int
    depth: int                                 # 4 | 8
    frame: int | None
    rgba: np.ndarray | None                 # (256, 256, 4) uint8, the PNG read back
    wearing: frozenset = frozenset()


@dataclass
class View:
    """A written look: per (mesh, face) its :class:`WFace`, its images, and the sidecar's props block."""
    faces: dict
    images: dict
    props: dict | None
    nodes: list                                # (name, ff9_draws, shown node-keys)
    source: str = "glb"
    no_look_draws: dict | None = None       # G5d-b: the --no-look sidecar's draws block
    no_look_why: str | None = None          # ... and why it is no --no-look sidecar (a props v2 block, or a look)

    @property
    def look(self) -> dict | None:
        return (self.props or {}).get("look") if isinstance(self.props, dict) else None


def uv_int(st) -> tuple | None:
    """A corner's (s, t) -> its packet (u, v): round(s x 256 - 0.5), integral within UV_TOL, inside the page."""
    if st is None:
        return None
    out = []
    for s in st:
        u = s * 256.0 - 0.5
        r = round(u)
        if abs(u - r) > UV_TOL or not 0 <= r <= 255:
            return None
        out.append(r)
    return tuple(out)


def face_uv(wf: WFace) -> tuple | None:
    if wf.uvf is None:
        return None
    got = tuple(uv_int(c) for c in wf.uvf)
    return None if any(c is None for c in got) else got


def face_col(wf: WFace) -> tuple | None:
    """COLOR_0 x 255 per corner -> its bytes (r, g, b), integral within COLOUR_TOL, alpha 255; None otherwise."""
    if wf.col is None:
        return None
    out = []
    for c in wf.col:
        r = [round(x) for x in c]
        if any(abs(x - y) > COLOUR_TOL for x, y in zip(c, r)) or any(not 0 <= y <= 255 for y in r):
            return None
        if len(r) > 3 and r[3] != 255:
            return None
        out.append(tuple(r[:3]))
    return tuple(out)


def _png_rgba(data: bytes) -> np.ndarray:
    from PIL import Image
    return np.asarray(Image.open(io.BytesIO(data)).convert("RGBA"), np.uint8)


def read_view(N: Native, glb_path, sidecar_path=None, no_look_sidecar=None) -> View:
    """The WRITTEN look of a cast: each face's material (its first named triangle's), its corners' TEXCOORD_0 and
    COLOR_0 on the copies they use (``MeshMap.corner_vertex``), the images its materials name, and the sidecar."""
    g, blob = _gltf_io.read_glb(glb_path)
    mats = g.get("materials") or []
    tex = g.get("textures") or []
    imgs = g.get("images") or []
    images = {}

    def image_of(ti):
        if ti is None or not 0 <= ti < len(tex) or "source" not in tex[ti]:
            return None
        src = tex[ti]["source"]
        if not 0 <= src < len(imgs):
            return None
        im = imgs[src]
        name = im.get("name") or f"image_{src}"
        if name not in images:
            ex = im.get("extras") or {}
            try:
                tp, cl = int(ex["ff9_tpage"], 16), int(ex["ff9_clut"], 16)
            except (KeyError, TypeError, ValueError):
                tp = cl = -1
            rgba = None
            if "bufferView" in im:
                bv = g["bufferViews"][im["bufferView"]]
                o = bv.get("byteOffset", 0)
                try:
                    rgba = _png_rgba(bytes(blob[o:o + bv["byteLength"]]))
                except (OSError, ValueError):                       # an image Pillow cannot read: no texels
                    rgba = None
            images[name] = Img(name, (tp & 0x19F, cl) if tp >= 0 else (-1, -1), tp, cl, ex.get("ff9_depth"),
                               ex.get("ff9_frame") if isinstance(ex.get("ff9_frame"), int) else None, rgba)
        return name

    def mat_look(mi):
        if mi is None or not 0 <= mi < len(mats):
            return {"kind": "missing"}
        m = mats[mi]
        ex = m.get("extras") or {}
        if ex.get("ff9_look") != 1:
            return {"kind": "placeholder" if ex.get("ff9_placeholder") else "missing"}
        kind = ex.get("ff9_texture")
        if kind not in ("vram", "none", "unbound", "15bpp"):
            return {"kind": "missing"}
        out = {"kind": kind, "ex": ex}
        if kind == "vram":
            ti = ((m.get("pbrMetallicRoughness") or {}).get("baseColorTexture") or {}).get("index")
            name = image_of(ti)
            out["image"] = name
            out["binding"] = images[name].binding if name is not None else None
        elif kind == "none":
            out["binding"] = "none"
        return out

    def same_look(m1, m2) -> bool:
        """A quad's second triangle's material ``m2`` against its first's ``m1``: the same, or ``m1``'s fold twin."""
        if m1 == m2:
            return True
        if m1 is None or m2 is None or not (0 <= m1 < len(mats) and 0 <= m2 < len(mats)):
            return False
        a, b = mats[m1], mats[m2]
        ea, eb = dict(a.get("extras") or {}), dict(b.get("extras") or {})
        if eb.pop("ff9_fold", None) != 1:
            return False
        drop = ("name", "doubleSided", "extras")
        return ea == eb and {k: v for k, v in a.items() if k not in drop} == {k: v for k, v in b.items()
                                                                              if k not in drop}

    def same_values(arr, a, b) -> bool:
        return arr is None or bool(np.allclose(arr[a], arr[b], rtol=0.0, atol=1e-6))

    looks = {}
    faces = {}
    for mi, mm in sorted(N.mm_of.items()):
        mesh = N.pw.meshes[mi]
        a0 = g["meshes"][mi]["primitives"][0]["attributes"]
        uvs = GP.accessor(g, blob, a0["TEXCOORD_0"]) if "TEXCOORD_0" in a0 else None
        cols = GP.accessor(g, blob, a0["COLOR_0"]) * 255.0 if "COLOR_0" in a0 else None
        for fid in range(len(mm.geom.faces)):
            t = int(mm.rep_tri[fid]) if mm.rep_tri is not None else -1
            mat = int(mesh.tri_material[t]) if t >= 0 else None
            if mat not in looks:
                looks[mat] = mat_look(mat)
            lk = looks[mat]
            cv = mm.corner_vertex[fid, :mm.face_k[fid]] if mm.corner_vertex is not None else None
            ok = cv is not None and (cv >= 0).all()
            # the R5c review: a quad's SECOND triangle -- its material and its c1 / c2 copies -- held to the first
            t2 = int(mm.rep2_tri[fid]) if mm.rep2_tri is not None and mm.face_k[fid] == 4 else -1
            if t2 >= 0 and t >= 0:
                c2v = mm.corner_vertex2[fid] if mm.corner_vertex2 is not None else None
                if not same_look(mat, int(mesh.tri_material[t2])) or (
                        ok and c2v is not None and (c2v >= 0).all()
                        and not all(same_values(arr, c2v[j], cv[j + 1]) for arr in (uvs, cols) for j in (0, 1))):
                    lk = {"kind": "split"}
            uvf = tuple(tuple(float(x) for x in uvs[v]) for v in cv) if ok and uvs is not None else None
            col = tuple(tuple(float(x) for x in cols[v]) + ((255.0,) if cols.shape[1] == 3 else ())
                        for v in cv) if ok and cols is not None else None
            ex = lk.get("ex") or {}
            blend = ex.get("ff9_blend")
            cls = ((bool(ex.get("ff9_textured")), blend, ex.get("ff9_alpha")) if lk["kind"] in LOOK_KINDS else None)
            faces[(mi, fid)] = WFace(
                kind=lk["kind"], binding=lk.get("binding"), image=lk.get("image"), uvf=uvf, col=col, cls=cls,
                raw=ex.get("ff9_raw"), vscale=ex.get("ff9_vscale"), alpha_cut=ex.get("ff9_alpha_cut"),
                sub=ex.get("ff9_sub"), route=ex.get("ff9_route"),
                ds=bool(mesh.double_sided[t]) if t >= 0 else None)
    wearing = defaultdict(set)
    for mf, wf in faces.items():
        if wf.kind == "vram" and wf.image is not None:
            wearing[wf.image].add(mf)
    for name, im in images.items():
        im.wearing = frozenset(wearing.get(name, ()))
    props = no_look = no_look_why = None
    if sidecar_path is not None and Path(sidecar_path).is_file():
        props = json.loads(Path(sidecar_path).read_text(encoding="utf-8")).get("props")
    if no_look_sidecar is not None and Path(no_look_sidecar).is_file():
        nlp = json.loads(Path(no_look_sidecar).read_text(encoding="utf-8")).get("props") or {}
        no_look = nlp.get("draws")
        if nlp.get("version") != 1 or "look" in nlp:      # a look cast's own sidecar carries nothing: G5d-b FAILS
            no_look_why = (f"the --no-look sidecar is props version {nlp.get('version')!r}"
                           f"{' holding a look' if 'look' in nlp else ''}, not R5b's version 1 without one")
    return View(faces=faces, images=images, props=props, nodes=_nodes(N), source="glb", no_look_draws=no_look,
                no_look_why=no_look_why)


def _nodes(N: Native) -> list:
    pw = N.pw
    return [(n.name, n.draws, sum(pw.shown(n, i) for i in range(len(pw.frames)))) for n in pw.nodes]


# ================================================================ THE GATE'S OWN CAST
def image_name(b) -> str:
    return f"ff9_prop_page_{b[0]:04x}_{b[1]:04x}"


def standin(N: Native, grey: View | None = None) -> View:
    """THE GATE'S OWN CAST: the look the gate itself would accept, built from its own natives and never from an
    export -- every look-population face its gate-modal binding, uv and drawn class (vscale, alpha_cut and sub as
    the laws give them) and its stored colour, a face the game drew exactly outside the instrument's population the
    same from THE GATE-EXACT FALLBACK (:meth:`Native.modal_x`); grey-native faces ``15bpp`` with the route raster's
    kinds name; faces no gate-exact face-draw vouches for ``unbound``; grey faces white at uv 0. One image per gate-modal ``vram`` binding,
    framed at the binding's first gate-exact key on a face wearing it (decoded by :func:`products`). Its sidecar
    holds the gate's own counts (filled by :func:`fill_standin_sidecar`). The geometry, nodes and draws are the
    written cast's (``grey``), so G5c-b / G5d-a read it as they read the written file."""
    faces = {}
    ds = {mf: wf.ds for mf, wf in (grey.faces.items() if grey is not None else ())}
    by_binding = defaultdict(set)
    for mf in N.all_faces():
        m = N.native(mf, grey)                   # the instrument's modal, else THE GATE-EXACT FALLBACK's
        n = N.corners(mf)
        white = ((255.0, 255.0, 255.0, 255.0),) * n
        uv0 = ((0.5 / 256, 0.5 / 256),) * n
        if m is None:
            faces[mf] = WFace("unbound", uvf=uv0, col=white, ds=ds.get(mf))
            continue
        if m["kind"] == "grey15":
            faces[mf] = WFace("15bpp", uvf=uv0, col=white, route=m["route"], ds=ds.get(mf))
            continue
        tex, blend, alpha = m["cls"]
        raw = bool(m["raw"]) if tex else False
        col = tuple(tuple(float(x) for x in c) + (255.0,) for c in N.stored_mf(mf))
        uvf = (tuple(((u + 0.5) / 256, (v + 0.5) / 256) for u, v in m["uv"]) if m["kind"] == "vram" and m["uv"]
               else uv0)
        b = m["binding"]
        name = image_name(b) if m["kind"] == "vram" else None
        if name is not None:
            by_binding[b].add(mf)
        faces[mf] = WFace(m["kind"], binding=b, image=name, uvf=uvf, col=col, cls=(tex, blend, alpha), raw=raw,
                          vscale=vscale(N.colour, tex, alpha, raw),
                          alpha_cut=N.threshold if (tex and blend == "OPA") else None,
                          sub=m["sub"], ds=ds.get(mf))
    images = {}
    sight, _ax = N.sightings(grey)
    for b, wear in by_binding.items():
        seen = sorted(i for i, mfs in sight.get(b, {}).items() if mfs & wear)
        f = N.frames[seen[0]] if seen else None
        images[image_name(b)] = Img(image_name(b), b, b[0], b[1], 4 if depth_of(b) == 0 else 8, f, None,
                                    frozenset(wear))
    props = dict(grey.props) if grey is not None and grey.props else {}
    return View(faces=faces, images=images, props=props, nodes=grey.nodes if grey is not None else _nodes(N),
                source="standin", no_look_draws=(grey.props or {}).get("draws") if grey is not None else None)


# ================================================================ THE REPLAY: G5f / G5f-anim's texels
def _decoder(mem):
    flat = np.frombuffer(mem, "<u2")
    return R.TextureCache(flat.reshape(512, 1024))


def decode(tc, tpage: int, clut: int) -> np.ndarray | None:
    """raster's own decode (``TextureCache.decode``: Memoria's flat addressing, << 3, alpha 0 only for 0x0000) of
    page ``tpage`` through ``clut`` -> (256, 256, 4) uint8, or None past VRAM's end (Memoria's IndexOutOfRange)."""
    try:
        return tc.decode((tpage >> 7) & 3, (tpage >> 4) & 1, tpage & 0xF, (clut >> 6) & 0x1FF, clut & 0x3F)
    except R.RasterFault:
        return None


def decode_kit_codec(mem, tpage: int, clut: int) -> np.ndarray | None:
    """THE CODEC CONTROL: the same halfwords through the kit's creature codec ``bgr555_rgba`` (x 255 // 31)."""
    flat = np.frombuffer(mem, "<u2").astype(np.int64)
    tp, ty, tx = (tpage >> 7) & 3, (tpage >> 4) & 1, tpage & 0xF
    rows = ((ty << 8) + np.arange(256))[:, None] * 1024 + (tx << 6)
    per = {0: 4, 1: 2}.get(tp, 1)
    idx = rows + np.arange(256 // per)[None, :]
    if idx.max() >= flat.size:
        return None
    hw = flat[idx]
    if tp in (0, 1):
        base = ((clut & 0x3F) << 4) + (((clut >> 6) & 0x1FF) << 10)
        nib = (np.stack([(hw >> s) & 0xF for s in (0, 4, 8, 12)], -1) if tp == 0 else
               np.stack([hw & 0xFF, hw >> 8], -1)).reshape(256, 256)
        if (base + nib).max() >= flat.size:
            return None
        hw = flat[base + nib]
    out = np.empty((256, 256, 4), np.uint8)
    out[..., 0] = (hw & 0x1F) * 255 // 31
    out[..., 1] = ((hw >> 5) & 0x1F) * 255 // 31
    out[..., 2] = ((hw >> 10) & 0x1F) * 255 // 31
    out[..., 3] = np.where(hw != 0, 255, 0)
    return out


def _box(wf: WFace) -> tuple | None:
    uv = face_uv(wf)
    if uv is None:
        return None
    us, vs = [c[0] for c in uv], [c[1] for c in uv]
    return (min(vs), max(vs), min(us), max(us))


def image_mask(view: View, im: Img) -> np.ndarray:
    m = np.zeros((256, 256), bool)
    for mf in im.wearing:
        b = _box(view.faces[mf])
        if b is not None:
            m[b[0]:b[1] + 1, b[2]:b[3] + 1] = True
    return m


def _digest(a: np.ndarray) -> bytes:
    return hashlib.blake2b(np.ascontiguousarray(a).tobytes(), digest_size=12).digest()


def products(N: Native, view: View, *, progress=None) -> dict:
    """ONE replay of the capture's VRAM (``summons.view.vram.replay``) for a view's images -> per image: decodes at
    the rows THE FRAME RULE and the controls read (its frame F, the next key, key 0, every earlier gate-exact
    sighting), the VRAM at F (the controls' re-decodes), each declared-span key's masked digest (G5f-anim), and the
    frozen count over its gate-exact face-draws; plus the replay sha per row (re-checked against the capture's)."""
    t0 = time.time()
    key_of_row = {r: i for i, r in enumerate(N.rows)}
    nsight, _ax = N.sightings(view)
    lk = view.look or {}
    plan = {}
    need = defaultdict(set)                      # row -> images to decode there and keep
    for name, im in view.images.items():
        if im.frame is None or im.frame not in N.pw.W.key_of:
            plan[name] = None
            continue
        fi = N.pw.W.key_of[im.frame]
        sight = sorted(i for i, mfs in nsight.get(im.binding, {}).items() if mfs & im.wearing)
        keep = {fi, min(fi + 1, len(N.frames) - 1), 0} | {i for i in sight if i < fi + 2}
        for i in keep:
            need[N.rows[i]].add(name)
        ent = (lk.get("images") or {}).get(name) if isinstance(lk.get("images"), dict) else None
        span = ent.get("span") if isinstance(ent, dict) else None
        if not (isinstance(span, list) and len(span) == 2) and view.source == "standin" and sight:
            span = [N.frames[sight[0]], N.frames[sight[-1]]]
        anim_rows = {N.rows[i] for i, f in enumerate(N.frames) if isinstance(span, list) and len(span) == 2
                     and span[0] <= f <= span[1]}
        boxes = defaultdict(list)                # row -> [(box, wearing face)] of the image's gate-exact face-draws
        for i in sight:
            for _nki, mf, ps, front in N.allx[i]:
                if not front and not view.faces[mf].ds:
                    continue
                if mf in im.wearing and any((N.pk(p) or _NOPK).binding == im.binding for p in ps):
                    b = _box(view.faces[mf])
                    if b is not None:
                        boxes[N.rows[i]].append(b)
        plan[name] = {"fi": fi, "sight": sight, "keep": keep, "span": span, "anim_rows": anim_rows,
                      "boxes": boxes, "mask": image_mask(view, im), "dec": {}, "digests": [], "frozen": 0, "fd": 0,
                      "vram_f": None, "frozen_pending": []}
    rows_needed = set(need) | {r for p in plan.values() if p for r in p["anim_rows"]} | \
        {r for p in plan.values() if p for r in p["boxes"]}

    def on_row(row, vram):
        if row not in rows_needed:
            return
        tc = None
        cache = {}
        for name, p in plan.items():
            if p is None:
                continue
            want = name in need.get(row, ()) or row in p["anim_rows"] or row in p["boxes"]
            if not want:
                continue
            im = view.images[name]
            if tc is None:
                tc = _decoder(vram.mem)
            key = (im.tpage, im.clut)
            if key not in cache:
                cache[key] = decode(tc, im.tpage, im.clut)
            d = cache[key]
            if name in need.get(row, ()):
                p["dec"][key_of_row[row]] = None if d is None else d.copy()
                if key_of_row[row] == p["fi"]:
                    p["vram_f"] = bytes(vram.mem)
            if row in p["anim_rows"]:
                p["digests"].append((N.frames[key_of_row[row]], None if d is None else _digest(d[p["mask"]])))
            for b in p["boxes"].get(row, ()):
                p["fd"] += 1
                p["frozen_pending"].append((b, None if d is None else _digest(d[b[0]:b[1] + 1, b[2]:b[3] + 1])))
    shas = V.replay(N.cap, on_row=on_row)
    out = {}
    for name, p in plan.items():
        if p is None:
            out[name] = None
            continue
        im = view.images[name]
        if im.rgba is None and view.source == "standin":         # THE GATE'S OWN CAST: decoded at its frame
            im.rgba = p["dec"].get(p["fi"])
        ref = im.rgba
        frozen = 0
        for b, dg in p["frozen_pending"]:
            frozen += dg is None or ref is None or dg != _digest(ref[b[0]:b[1] + 1, b[2]:b[3] + 1])
        p["frozen"] = frozen
        # the replay's sha at every kept key re-checked against the capture's (G5b's own test, at the frames read)
        p["sha_ok_at"] = {i: bool(N.cap.vram_sha is not None and shas[N.rows[i]] == N.cap.vram_sha[N.rows[i]])
                          for i in p["keep"]}
        del p["frozen_pending"]
        out[name] = p
    out["_seconds"] = round(time.time() - t0, 1)
    if progress is not None:
        progress(1, 1)
    return out


def fill_standin_sidecar(N: Native, view: View, prod: dict) -> None:
    """THE GATE'S OWN CAST's sidecar: its look block holds the gate's own counts on it (off-modal, SUB off-modal,
    lacking packets, each image's span / changes / versions / face_draws / frozen), so it passes by construction
    and every control is a perturbation of a passing cast."""
    dev = gate_dev(N, view)
    imgs = {}
    for name, im in view.images.items():
        p = prod.get(name)
        a = anim_numbers(N, im, p, view)
        imgs[name] = {"tpage": f"0x{im.tpage:x}", "clut": f"0x{im.clut:04x}", "depth": im.depth,
                      "frame": im.frame, "span": a["gate_span"], "changes": a["changes"], "versions": a["versions"],
                      "face_draws": a["fd"], "frozen": a["frozen"]}
    view.props = dict(view.props or {}, version=2, look={
        "version": 1, "images": imgs,
        "face_draws": {"off_modal": {"binding": dev["binding"], "uv": dev["uv"], "class": dev["class"]}},
        "sub": {"off_modal": {"face_draws": dev["sub"]}},
        "lacking": {"packets": gate_lacking(N, view)}, "fade": gate_fade(N, view)})


def gate_fade(N: Native, view: View) -> dict:
    """THE GATE'S OWN FADE (THE GATE'S OWN CAST's runs): per node, THE ANCHOR's k at each shown node-key on the view's
    written colour, as change-only ``[frame, permille]`` runs -- a node-key without a LOOK face-draw holding the node's
    previous permille (1000 at its first)."""
    nat = native_k(N, _look_col(view))
    name_of = {n.index: n.name for n in N.pw.nodes}
    per = defaultdict(list)
    for nki, (ni, i) in enumerate(N.nk):
        per[ni].append((i, nki))
    out = {}
    for ni, keys in per.items():
        runs, held = [], 1000
        for i, nki in sorted(keys):
            k = nat.get(nki)
            pm = held if k is None else max(0, min(4000, round(1000 * k)))
            if not runs or pm != runs[-1][1]:
                runs.append([N.frames[i], pm])
            held = pm
        out[name_of[ni]] = runs
    return out


# ================================================================ THE PARTS
def _verdict(n: int, ok: bool) -> str:
    return NA if not n else PASS if ok else FAIL


def _score(N: Native, attr: str, mfs, value_of) -> tuple[int, int]:
    """Face-draws whose written value (``value_of(mf)``, None scores 0) lies in S's packet values, over ``mfs``."""
    hit = tot = 0
    for mf in mfs:
        wv = value_of(mf)
        for s, n in N.g[mf][attr].items():
            tot += n
            if wv is not None and wv in s:
                hit += n
    return hit, tot


def _bind_of(view):
    def f(mf):
        wf = view.faces.get(mf)
        return wf.binding if wf is not None and wf.kind in LOOK_KINDS else None
    return f


def _cls_of(view):
    def f(mf):
        wf = view.faces.get(mf)
        return wf.cls if wf is not None and wf.kind in LOOK_KINDS else None
    return f


def _uv_of(view):
    def f(mf):
        wf = view.faces.get(mf)
        return face_uv(wf) if wf is not None and wf.kind == "vram" else None
    return f


def _ambiguous(N: Native, mf) -> bool:
    mm = N.mm_of[mf[0]]
    return bool(len(mm.ambiguous_faces) and mm.ambiguous_faces[mf[1]])


def part_bind(N, view) -> dict:
    hit, tot = _score(N, "bind", N.look_mfs(), _bind_of(view))
    rate = hit / tot if tot else math.nan
    return {"verdict": _verdict(tot, rate >= BIND_MIN), "n": tot, "hit": hit, "rate": rate, "bar": BIND_MIN}


def part_uv(N, view) -> dict:
    # a face whose kind is TIED (vram with none or grey15) is scored only where the writer chose vram
    mfs = [mf for mf in N.look_mfs(("vram",)) if not _ambiguous(N, mf)
           and (len(N.kinds_of_mf[mf]) == 1 or written_kind(view.faces.get(mf)) == "vram")]
    hit, tot = _score(N, "uv", mfs, _uv_of(view))
    rate = hit / tot if tot else math.nan
    return {"verdict": _verdict(tot, rate >= UV_MIN), "n": tot, "hit": hit, "rate": rate, "bar": UV_MIN,
            "ambiguous_faces": sum(_ambiguous(N, mf) for mf in N.look_mfs(("vram",)))}


def part_class(N, view) -> dict:
    mfs = N.look_mfs()
    hit, tot = _score(N, "cls", mfs, _cls_of(view))
    rate = hit / tot if tot else math.nan
    # THE SCALE: the written vscale against the written class's alpha and the PACKET's raw bit
    vs = {"mod": [0, 0], "raw": [0, 0]}
    for mf in mfs:
        wf = view.faces.get(mf)
        for rset, n in N.g[mf]["raw"].items():
            half = "raw" if True in rset else "mod"
            vs[half][1] += n
            if wf is None or wf.kind not in LOOK_KINDS or wf.cls is None or not isinstance(wf.vscale, (int, float)):
                continue
            tex, _blend, alpha = wf.cls
            if not isinstance(alpha, int):
                continue
            if any(abs(wf.vscale - vscale(N.colour, tex, alpha, r)) <= VSCALE_TOL for r in rset):
                vs[half][0] += n
    # THE CUTOUT: every face written textured OPA carries raster's threshold
    ac = [0, 0]
    branch = "0.05" if N.threshold == 0.05 else "0.0295"
    for mf, wf in view.faces.items():
        if wf.kind in LOOK_KINDS and wf.cls is not None and wf.cls[0] and wf.cls[1] == "OPA":
            ac[1] += 1
            ac[0] += isinstance(wf.alpha_cut, (int, float)) and abs(wf.alpha_cut - N.threshold) <= ALPHA_CUT_TOL
    # THE SUB LAW: a SUB-modal face's ff9_sub by its face-draws' frames (most on sub-order-0 frames -> "first");
    # a face written SUB must be SUB-modal, or tied with SUB, and carry the law's word too
    sb = [0, 0]
    for mf in mfs:
        m = N.modal[N.fkey(mf)]
        wf = view.faces.get(mf)
        written_sub = wf is not None and wf.cls is not None and wf.cls[1] == "SUB"
        gate_sub = m["cls"] is not None and m["cls"][1] == "SUB"
        if not gate_sub and not written_sub:
            continue
        may = gate_sub or any(c is not None and c[1] == "SUB" for c in m["cls_tied"])
        sb[1] += m["fds"]
        sb[0] += m["fds"] * (wf is not None and may and wf.sub == m["sub_law"])
    parts = {
        "class": {"verdict": _verdict(tot, rate >= CLASS_MIN), "n": tot, "hit": hit, "rate": rate, "bar": CLASS_MIN},
        "vscale_mod": {"verdict": _verdict(vs["mod"][1], vs["mod"][0] == vs["mod"][1]), "n": vs["mod"][1],
                       "hit": vs["mod"][0]},
        "vscale_raw": {"verdict": (_verdict(vs["raw"][1], vs["raw"][0] == vs["raw"][1]) if vs["raw"][1] else CI),
                       "n": vs["raw"][1], "hit": vs["raw"][0]},
        "alpha_cut": {"verdict": (_verdict(ac[1], ac[0] == ac[1]) if branch == "0.0295" else NA), "n": ac[1],
                      "hit": ac[0], "threshold": N.threshold},
        "alpha_cut_005": {"verdict": (_verdict(ac[1], ac[0] == ac[1]) if branch == "0.05" else CI), "n": ac[1],
                          "hit": ac[0]},
        "sub": {"verdict": _verdict(sb[1], sb[0] == sb[1]) if sb[1] else CI, "n": sb[1], "hit": sb[0]}}
    scored = [p["verdict"] for p in parts.values() if p["verdict"] in (PASS, FAIL)]
    verdict = NA if parts["class"]["verdict"] == NA else FAIL if FAIL in scored else PASS
    return {"verdict": verdict, "n": tot, "hit": hit, "rate": rate, "bar": CLASS_MIN, "parts": parts}


def part_colour(N, view, expect=None) -> dict:
    """Every written face: COLOR_0 x 255 integral and EQUAL to the stored colour per corner (look faces), white
    (grey-native or grey-written faces)."""
    hit = tot = amb = 0
    bad = []
    for mf in N.all_faces():
        if _ambiguous(N, mf):
            amb += 1
            continue
        wf = view.faces.get(mf)
        tot += 1
        want = expect(mf, wf) if expect is not None else _colour_want(N, mf, wf)
        got = face_col(wf) if wf is not None else None
        ok = got is not None and got == want
        hit += ok
        if not ok and len(bad) < 3:
            bad.append((mf, got, want))
    return {"verdict": _verdict(tot, hit == tot), "n": tot, "hit": hit, "rate": hit / tot if tot else math.nan,
            "ambiguous_faces": amb, "bad": bad}


def _colour_want(N, mf, wf) -> tuple:
    grey = wf is None or wf.kind not in LOOK_KINDS or N.kind_of_mf.get(mf) == "grey15"
    return (WHITE,) * N.corners(mf) if grey else N.stored_mf(mf)


def _anchor_recs(N: Native, every: bool = False) -> dict:
    """Per node-key, each exact face-draw's (face, its FIRST packet's colours at the face's corners): the LOOK
    population (``every``: every exact face-draw, grey-native too)."""
    by_nk = defaultdict(list)
    for nki, mf, S in zip(N.fd_nk, N.fd_mf, N.fd_S):
        if not every and N.kind_of_mf[mf] not in LOOK_KINDS:
            continue
        by_nk[nki].append((mf, N.pk(S[0]).colours))
    return by_nk


def _rows(recs, colour_of, cache) -> list:
    """A node-key's face-draws -> [(written colours per corner or None, packet colours per corner)]."""
    rows = []
    for mf, pc in recs:
        wc = cache.get(mf, _MISS)
        if wc is _MISS:
            wc = cache[mf] = colour_of(mf)
        rows.append((wc, pc))
    return rows


def _native_k(rows) -> float:
    """THE ANCHOR's k of one node-key: the median of packet / written over the channels written >= 16, both sides at
    the face's corners (1 where none qualifies)."""
    ratios = [b[c] / a[c] for wc, pc in rows if wc is not None for a, b in zip(wc, pc) for c in range(3)
              if a[c] >= ANCHOR_MIN_CHANNEL]
    return median(ratios) if ratios else 1.0


def _hits(rows, k: float) -> tuple[int, int]:
    """(channels within +-1 of min(255, round(written k)), channels) over a node-key's face-draws -- a face written
    with no look colour scores 0 on its channels."""
    hit = tot = 0
    for wc, pc in rows:
        tot += 3 * len(pc)
        if wc is None or len(wc) != len(pc):
            continue
        for a, b in zip(wc, pc):
            for c in range(3):
                hit += abs(b[c] - min(255, round(k * a[c]))) <= 1
    return hit, tot


def anchor(N: Native, colour_of, *, every: bool = False) -> dict:
    """THE ANCHOR: per node-key the gate's own k (median of packet / written over channels with written >= 16, both
    sides at the face's corners, the face-draw's FIRST packet), every channel within +-1 of min(255, round(written
    k)) -> the share. ``every``: over every exact face-draw (grey-native too: [R] anchor2's basis); else the LOOK
    population (grey-native faces are G5g-grey's and G5g-colour's alone)."""
    hit = tot = 0
    cache = {}
    by_nk = _anchor_recs(N, every)
    for recs in by_nk.values():
        rows = _rows(recs, colour_of, cache)
        h, t = _hits(rows, _native_k(rows))
        hit, tot = hit + h, tot + t
    return {"n": tot, "hit": hit, "share": hit / tot if tot else math.nan, "node_keys": len(by_nk)}


def native_k(N: Native, colour_of) -> dict:
    """THE ANCHOR's k per node-key of the LOOK population (node-key index -> k): the gate's own fade, from the
    written colour (``colour_of``) and the packets alone."""
    cache = {}
    return {nki: _native_k(_rows(recs, colour_of, cache)) for nki, recs in _anchor_recs(N).items()}


def anchor_pin(effect: int) -> float:
    s = ANCHOR_SHARE.get(effect)
    return ANCHOR_FLOOR if s is None else s - ANCHOR_DROP


def _look_col(view):
    """A view's written look colour per face (COLOR_0 bytes per corner), None for a face written with no look."""
    def col(mf):
        wf = view.faces.get(mf)
        return face_col(wf) if wf is not None and wf.kind in LOOK_KINDS else None
    return col


def part_colour_p(N, view) -> dict:
    a = anchor(N, _look_col(view))
    pin = anchor_pin(N.effect)
    return dict(a, verdict=_verdict(a["n"], a["share"] >= pin), pin=pin)


# ---------------------------------------------------------------- [S8] G5g-fade: THE FADE LAW as the viewer shows it
def fade_runs(view) -> dict:
    """The sidecar's ``props.look.fade`` (THE FADE LAW's runs) -> node (base name, the view-only mark off) -> sorted
    ``[(frame, permille)]``; {} where the look carries none (every node then shows k 1: ``ff9_fade`` 1.0)."""
    lk = view.look if isinstance(view.look, dict) else None
    fade = (lk or {}).get("fade")
    out = {}
    if isinstance(fade, dict):
        for name, runs in fade.items():
            try:
                out[GP._base_name({"name": name})] = sorted((int(f), int(p)) for f, p in runs)
            except (TypeError, ValueError):
                continue
    return out


def fade_k(runs, frame: int) -> float:
    """A node's k at ``frame`` as the viewer evaluates its CONSTANT keys: the last run at or before the frame -- before
    the first, the first's (an f-curve's constant extrapolation) -- / 1000; 1 without runs (``ff9_fade`` 1.0)."""
    if not runs:
        return 1.0
    pm = runs[0][1]
    for f, p in runs:
        if f > frame:
            break
        pm = p
    return pm / 1000.0


def sidecar_k(N: Native, view, back: int = 0):
    """The sidecar's k per node-key (node-key index -> k), read ``back`` keys earlier (the control) on the same node."""
    runs = fade_runs(view)
    name_of = {n.index: n.name for n in N.pw.nodes}

    def k_of(nki):
        ni, i = N.nk[nki]
        return fade_k(runs.get(name_of.get(ni)), N.frames[max(0, i - back)])
    return k_of


def fade_share(N: Native, colour_of, k_of) -> dict:
    """Every channel of every LOOK-population exact face-draw (its first packet) within +-1 of min(255, round(written
    x k_of(its node-key))) -> {n, hit, share, node_keys}."""
    hit = tot = 0
    cache = {}
    by_nk = _anchor_recs(N)
    for nki, recs in by_nk.items():
        h, t = _hits(_rows(recs, colour_of, cache), k_of(nki))
        hit, tot = hit + h, tot + t
    return {"n": tot, "hit": hit, "share": hit / tot if tot else math.nan, "node_keys": len(by_nk)}


def part_fade(N, view) -> dict:
    """[S8] G5g-fade: the WRITTEN colour times the SIDECAR's k at each node-key (THE FADE LAW's runs, CONSTANT, as the
    add-on keys them) against the exact packets, every channel within +-1: share >= the G5g-colour-p pin."""
    r = fade_share(N, _look_col(view), sidecar_k(N, view))
    pin = anchor_pin(N.effect)
    runs = fade_runs(view)
    return dict(r, verdict=_verdict(r["n"], r["share"] >= pin), pin=pin, nodes=len(runs),
                keys=sum(len(v) for v in runs.values()))


def fade_capacity(N: Native, colour_of, nat: dict, k_of) -> dict:
    """THE NATIVE CAPACITY of a G5g-fade control: the LOOK population's exact face-draws whose native k (THE ANCHOR's,
    ``nat``) and the control's k (``k_of``) predict bytes more than 1 apart on some channel of the written colour --
    the face-draws the control can move. Decided before the control is scored (never from its outcome)."""
    moved = tot = 0
    cache = {}
    for nki, recs in _anchor_recs(N).items():
        kn, kc = nat.get(nki, 1.0), k_of(nki)
        for wc, _pc in _rows(recs, colour_of, cache):
            tot += 1
            moved += wc is not None and any(abs(min(255, round(kn * a[c])) - min(255, round(kc * a[c]))) > 1
                                            for a in wc for c in range(3))
    return {"face_draws": tot, "moved": moved, "share": moved / tot if tot else 0.0}


# ---------------------------------------------------------------- [S9] G5h: THE FOLD WEIGHT LAW as the viewer shows it
def fold_drawn(matched, cover: dict, me) -> tuple:
    """THE ALIAS COUNT, G5h's drawn test of one fold quad at one key: ``matched`` the row's four-corner packets within 1
    px of its integer corners (corner-ordered), ``cover`` each packet -> the written faces within 1 px of it at this key
    (with whether the viewer shows them: reported), ``me`` the quad's own (node-key, face) -> (DRAWN, packets, other
    faces): False with no packet; True where the spot holds MORE packets than the OTHER written faces that could claim
    them (each face owns one: a packet is left for the quad); None -- CONTESTED -- where it holds no more packets than
    those faces: the gate, reading geometry and no claim, cannot say whose they are, and G5h sets the quad-key apart
    (reported, with what the writer chose). Measured: Shiva's culled crystal sits exactly on its no-cull twin of another
    GEOM, drawn whatever the twin's winding (ef038: a bare 1 px test read 319 of 684 quad-keys drawn where the kit's
    tie and the plugin's cull say not); a draw STACKED on another at the same matrix shares one packet (ef038 row 246);
    two faces of one GEOM land within a pixel of one packet, the kit's projection and the gate's re-quantised one a
    pixel apart (ef251 4)."""
    others = {o for p in matched for o, _shown in cover.get(p, ()) if o != me}
    if not matched:
        return False, 0, len(others)
    if len(matched) > len(others):
        return True, len(matched), len(others)
    return None, len(matched), len(others)


def fold_score(N: Native, *, weight: str = "w", invert: bool = False, single_sided: bool = False) -> dict:
    """G5h over the gate's fold quad-keys (:meth:`Native._fold_records`): on every INFORMATIVE quad-key (``|cross| >=
    INFORMATIVE`` on either of the gate's integer triangles, every corner in front of the eye) that is neither
    CONTESTED (:func:`fold_drawn`: its spot's packets no more than the other written faces that could claim them) nor a
    SLIVER (both triangles at most ``FLIP_HEIGHT_MAX`` px tall) -- each set apart, reported, as is a quad-key off the
    PSX plane or with a corner on the GTE clamp -- the written weight says
    collapsed (>= 0.5) exactly where the gate finds the quad NOT drawn (no row packet within 1 px of its corners, in
    order), and where it is drawn with an informative second triangle the viewer SHOWS that triangle (its primitive
    doubleSided, or its written winding front at rest). ``weight``: the record's ``w`` or ``w_prev`` (the key before: a control),
    ``invert``: 1 - w (a control), ``single_sided``: every fold triangle read single-sided (a control)."""
    st = Counter()
    off = []
    for r in N.fold_recs:
        if r["behind"]:
            st["behind"] += 1
            continue
        if r.get("unseen") or r.get("clamped"):
            st["unseen" if r.get("unseen") else "clamped"] += 1
            continue
        if abs(r["c1"]) < GP.INFORMATIVE and abs(r["c2"]) < GP.INFORMATIVE:
            st["uninformative"] += 1
            continue
        if r["drawn"] is None:                                 # CONTESTED: whose packets, the gate cannot say
            st["contested"] += 1
            st["contested_collapsed"] += r["w"] >= 0.5
            continue
        if r["sliver"]:
            st["sliver"] += 1
            st["sliver_off"] += (r["w"] >= 0.5) == r["drawn"]
            continue
        w = r[weight]
        w = 1.0 - w if invert else w
        ok = (w >= 0.5) == (not r["drawn"])
        shown_needed = ok and r["drawn"] and abs(r["c2"]) >= GP.INFORMATIVE
        if shown_needed:
            st["drawn_second"] += 1
            st["drawn_second_back"] += not r["front2"]
            ok = (r["ds2"] and not single_sided) or r["front2"]
        st["n"] += 1
        st["hit"] += ok
        st["drawn"] += r["drawn"]
        st["moved_late"] += r["w_prev"] != r["w"]
        if not ok and len(off) < 8:
            off.append({k: r[k] for k in ("key", "node", "mf", "target", "drawn", "c1", "c2", "w", "ds2", "front2")})
    n = st["n"]
    return {"n": n, "hit": st["hit"], "rate": st["hit"] / n if n else math.nan, "drawn": st["drawn"],
            "drawn_second": st["drawn_second"], "drawn_second_back": st["drawn_second_back"],
            "moved_late": st["moved_late"],
            "set_aside": {k: st[k] for k in ("behind", "unseen", "clamped", "uninformative", "contested", "sliver")},
            "contested_collapsed": st["contested_collapsed"],
            "sliver_off": st["sliver_off"], "quads": len({(r["mf"], r["node"]) for r in N.fold_recs}),
            "off": off}


def fold_native(N: Native) -> dict:
    """G5h's NATIVE fold evidence (the R5c review): quad-keys where a viewer that culls each triangle splits a culled
    quad from the game -- A-like, shown by its second triangle alone (the fold split), and B-like, drawn whole by the
    game with its second triangle back on a single-sided primitive (:meth:`Native._native_b`) -- over the quads NOT
    written as folds. Read off the gate's own pass, never the writer's fold quads."""
    a, b = N.stat["fold_native_split"], N.stat["fold_native_drawn_back"]
    return {"split": a, "drawn_back": b, "n": a + b}


def part_fold(N: Native, view=None) -> dict:
    """[S9] G5h: THE FOLD WEIGHT LAW against the packets, 100% of the scored quad-keys. Its n/a is NATIVE (the R5c
    review): with no fold quad written, G5h is n/a only where the gate finds no native fold evidence (:func:`fold_native`:
    ef211 and ef429, none to fold [F]) -- a writer that drops the fold where the game splits culled quads FAILS (S8's
    ef261 cast: 75 split quad-keys, 90 halves culled). Never a pass on an empty population."""
    r = fold_score(N)
    nat = fold_native(N)
    if not N.fold_recs and nat["n"] and getattr(view, "source", None) == "standin":
        # THE GATE'S OWN CAST is built on the grey cast's mesh, which carries no fold: G5h judges a WRITER's fold
        return dict(r, verdict=NA, bar=1.0, native=nat, why="THE GATE'S OWN CAST writes no fold (the grey mesh)")
    if not N.fold_recs and nat["n"]:
        return dict(r, verdict=FAIL, bar=1.0, native=nat,
                    why=f"no fold quad written, while the gate finds {nat['n']} quad-key(s) a culling viewer splits from "
                        f"the game ({nat['split']} shown by the second triangle alone, {nat['drawn_back']} drawn whole "
                        f"with the second triangle back)")
    return dict(r, verdict=_verdict(r["n"], r["hit"] == r["n"]), bar=1.0, native=nat)


def part_grey(N, view) -> dict:
    # (a) faces written unbound (or carrying no look at all: R5b's placeholder) with ANY gate-exact face-draw -- the
    # gate-exact test, no candidacy (the design's "any gate-exact face-draw"), an alias no sighting
    unb = [mf for mf, wf in view.faces.items() if wf.kind in ("unbound", "placeholder", "missing", "split")]
    seen = N.exact_faces(view)
    drawn = sum(1 for mf in unb if seen.get(mf, 0))
    a_ok = not unb or drawn <= GREY_A_MAX * len(unb)
    # (b) 15bpp-native <=> written 15bpp; every 15bpp exact face-draw's raster kind in its face's written route. A
    # face's native kind is its instrument modal's, else THE GATE-EXACT FALLBACK's (a 15bpp face the game drew exactly
    # outside the instrument's population is 15bpp-native too)
    nat = {mf: N.native(mf, view) for mf in N.all_faces()}
    native15 = {mf for mf, m in nat.items() if m is not None and m["kind"] == "grey15"}
    written15 = {mf for mf, wf in view.faces.items() if wf.kind == "15bpp"}
    pop = native15 | written15
    # 15bpp-native <=> written 15bpp; a face TIED between grey15 and a look kind accepts either
    iff = sum(1 for mf in pop if (mf in native15) == (mf in written15) or
              (nat.get(mf) is not None and "grey15" in nat[mf]["kinds"]
               and written_kind(view.faces.get(mf)) in nat[mf]["kinds"]))
    # the routes: a face's instrument face-draws, else (THE GATE-EXACT FALLBACK) its gate-exact ones
    rt_hit = rt_tot = rt_x = 0
    kinds_n = Counter()
    for mf in pop:
        wf = view.faces.get(mf)
        for kinds, n in N.face_routes(mf, view).items():
            rt_tot += n
            rt_x += n * (mf not in N.g)
            rt_hit += n * (wf is not None and wf.kind == "15bpp" and all(route_holds(k, wf.route) for k in kinds))
            for k in kinds:
                kinds_n[k] += n
    b_ok = iff == len(pop) and rt_hit == rt_tot
    va = _verdict(len(unb), a_ok)
    vb = _verdict(len(pop), b_ok)
    scored = [v for v in (va, vb) if v != NA]
    return {"verdict": NA if not scored else FAIL if FAIL in scored else PASS,
            "a": {"verdict": va, "unbound": len(unb), "drawn": drawn,
                  "share": drawn / len(unb) if unb else math.nan, "bar": GREY_A_MAX},
            "b": {"verdict": vb, "faces": len(pop), "iff": iff, "native": len(native15), "written": len(written15),
                  "routes": rt_tot, "routes_hit": rt_hit, "routes_fallback": rt_x, "kinds": dict(kinds_n)}}


def gate_dev(N, view) -> dict:
    """The gate's own off-modal counts on look-written faces in the look population: face-draws whose packet values
    do not hold the written one, per attribute; among them the SUB face-draws on faces written another class."""
    out = Counter()
    for mf in N.look_mfs():
        wf = view.faces.get(mf)
        if wf is None or wf.kind not in LOOK_KINDS:
            continue
        g = N.g[mf]
        for attr, wv in (("binding", wf.binding), ("class", wf.cls)):
            out[attr] += sum(n for s, n in g["bind" if attr == "binding" else "cls"].items() if wv not in s)
        if wf.kind == "vram":
            uv = face_uv(wf)
            out["uv"] += sum(n for s, n in g["uv"].items() if uv not in s)
        if wf.cls is None or wf.cls[1] != "SUB":
            out["sub"] += g["sub"]
    return {k: out[k] for k in ("binding", "uv", "class", "sub")}


def part_dev(N, view, gate=None) -> dict:
    gate = gate_dev(N, view) if gate is None else gate
    lk = view.look
    if not isinstance(lk, dict):
        return {"verdict": FAIL, "why": "the sidecar holds no props.look block", "gate": gate}
    om = ((lk.get("face_draws") or {}).get("off_modal") or {})
    so = (((lk.get("sub") or {}).get("off_modal") or {}).get("face_draws"))
    side = {"binding": om.get("binding"), "uv": om.get("uv"), "class": om.get("class"), "sub": so}
    bad = [k for k in gate if not (isinstance(side[k], int) and side[k] >= gate[k])]
    return {"verdict": FAIL if bad else PASS, "gate": gate, "sidecar": side, "under": bad}


def gate_lacking(N, view) -> int:
    """G5d-c's gate count: textured key-row packets no written prop face explains exactly (nor a creature face within
    1 px), on a binding no written material carries -- a prop image's, or the creature's (the bindings of the packets
    its written faces explain somewhere in the cast)."""
    carried = {im.binding for im in view.images.values()} | N.creature_bindings
    return sum(1 for lk in N.unexplained.values() for p in lk if (N.pk(p) or _NOPK).binding not in carried)


def part_lacking(N, view) -> dict:
    gate = gate_lacking(N, view)
    lk = view.look
    side = ((lk or {}).get("lacking") or {}).get("packets") if isinstance(lk, dict) else None
    ok = isinstance(side, int) and side <= gate
    return {"verdict": PASS if ok else FAIL, "gate": gate, "sidecar": side,
            "why": None if isinstance(lk, dict) else "the sidecar holds no props.look block"}


def part_cb(N, view, flip: bool = False) -> dict:
    """G5c-b: per node-key, culled faces (the first written triangle's primitive single-sided) shown BACK by the
    written winding, in view, informative, not divergent: those the game drew exactly. An EMPTY population is n/a,
    never a pass (S1: ef227 -- 446 single-sided faces shown back, 5 seen and informative, every one divergent -- and
    ef429, which writes no single-sided face)."""
    def ds(mf):
        wf = view.faces.get(mf)
        return None if wf is None or wf.ds is None else wf.ds != flip
    tot = hit = aliased = 0
    aside = defaultdict(lambda: [0, 0])                 # the divergent faces set aside: class -> [faces, would-be hits]
    for mf, _nki, packets, d, why in N.back:
        if ds(mf) is not False:              # double-sided (written; flipped by the control): not this population
            continue
        own = [q for q, others in packets if not any(ofr or ds(omf) for omf, ofr in others)]
        if not d <= C_B_DIV_MAX:             # DIVERGENT (a FLIP, behind the eye, or > C_B_DIV_MAX px): set aside
            aside[why or "div"][0] += 1
            aside[why or "div"][1] += bool(own)
            continue
        tot += 1
        hit += bool(own)
        aliased += bool(packets) and not own
    return {"verdict": _verdict(tot, hit <= C_B_MAX * tot), "n": tot, "hit": hit, "aliased": aliased,
            "rate": hit / tot if tot else math.nan, "bar": C_B_MAX,
            "set_aside": {k: {"faces": v[0], "hits": v[1]} for k, v in sorted(aside.items())}}


def part_da(N, view, *, drop_node: bool = False, identified_plus: int = 0) -> dict:
    nodes = view.nodes[1:] if drop_node else view.nodes
    draws = (view.props or {}).get("draws") or {}
    s_draws = sum(d for _n, d, _s in nodes if isinstance(d, int))
    shown = sum(s for _n, _d, s in nodes)
    written, ident, off = draws.get("written"), draws.get("identified"), draws.get("off_keys")
    ident = ident + identified_plus if isinstance(ident, int) else ident
    ok = (isinstance(written, int) and s_draws == shown == written and isinstance(ident, int)
          and isinstance(off, int) and ident == written + off)
    return {"verdict": PASS if ok else FAIL, "ff9_draws": s_draws, "shown": shown, "written": written,
            "identified": ident, "off_keys": off}


def part_db(N, view, *, mutate=None) -> dict:
    """G5d-b (carry): a labelled REGRESSION PIN -- the look sidecar's ``draws`` block equal, key for key, to the
    ``--no-look`` sidecar's (itself sha-pinned to R5b's at S4). n/a until a ``--no-look`` sidecar exists; a "--no-look"
    sidecar that is no R5b block (props version 2, or holding a look: the look cast's own, carried from itself)
    FAILS."""
    if view.no_look_why:
        return {"verdict": FAIL, "why": view.no_look_why}
    if view.no_look_draws is None:
        return {"verdict": NA, "why": "no --no-look sidecar to carry from (S4 writes one)"}
    look = dict((view.props or {}).get("draws") or {})
    if mutate == "with_polys_plus_one":
        look["with_polys"] = look.get("with_polys", 0) + 1
    elif mutate == "with_packets":
        look["with_polys"] = look.get("with_packets")
    diff = sorted(k for k in set(look) | set(view.no_look_draws) if look.get(k) != view.no_look_draws.get(k))
    return {"verdict": FAIL if diff else PASS, "differ": diff, "with_polys": look.get("with_polys")}


# ---------------------------------------------------------------- G5f / G5f-anim
def g5f_image(N: Native, view: View, im: Img, p: dict | None, *, rgba=None, frame=None) -> dict:
    """G5f on one image (``rgba`` / ``frame``: a control's image and frame in place of the written ones): (a) its
    extras against the modal binding of its wearing faces, (b) its texels against raster's decode of the replay at its
    frame (the replay's sha there re-checked against the capture's), THE FRAME RULE's membership and texel test."""
    rgba = im.rgba if rgba is None else rgba
    frame = im.frame if frame is None else frame
    nsight, ax = N.sightings(view)
    sight = sorted(i for i, mfs in nsight.get(im.binding, {}).items() if mfs & im.wearing)
    if not sight and not any(ax.get(mf) for mf in im.wearing):
        return {"verdict": NA, "why": "no gate-exact face-draw on any face wearing it"}
    # (a) the modal binding over the wearing faces' INSTRUMENT face-draws (THE POPULATIONS' basis: exact G5c-p
    # candidates, each binding counted once per face-draw), ties accepted -- coincident packets of a co-located
    # duplicate put two bindings on every face-draw (ef038's shard 18: 1,183 / 1,183); the non-candidate gate-exact
    # matches are no evidence of a binding there (ef038's shard 18 adds 244 front face-draws on its twin's binding
    # alone, all non-candidates). Where no wearing face has an instrument face-draw, the gate-exact ones decide.
    modal = Counter()
    for mf in im.wearing:
        for bs, n in N.g.get(mf, {}).get("bind", {}).items():
            for b in bs:
                if b != "none":
                    modal[b] += n
    basis = "instrument"
    if not modal:
        basis = "gate-exact"
        for mf in im.wearing:
            modal.update(ax.get(mf, {}))
    top = max(modal.values())
    tied = {b for b, n in modal.items() if n == top}
    a_ok = im.binding in tied and im.depth in (4, 8) and {4: 0, 8: 1}.get(im.depth) == depth_of(im.binding)
    out = {"binding": binding_text(im.binding), "modal": "/".join(sorted(binding_text(b) for b in tied)), "a": a_ok,
           "a_basis": basis}
    W = N.pw.W
    if frame is None or frame not in W.key_of or p is None:
        return dict(out, verdict=FAIL, why=f"frame {frame!r} is no key frame")
    fi = W.key_of[frame]
    dec = p["dec"]
    want = dec.get(fi)
    b_ok = rgba is not None and want is not None and rgba.shape == want.shape and bool((rgba == want).all())
    b_diff = None if rgba is None or want is None or rgba.shape != want.shape else int((rgba != want).any(-1).sum())
    member = fi in nsight.get(im.binding, {}) and bool(nsight[im.binding][fi] & im.wearing)
    mask = p["mask"]
    texel_bad = []
    for i in sight:
        if i >= fi:
            break
        d = dec.get(i)
        if d is None or rgba is None or not bool((d[mask] == rgba[mask]).all()):
            texel_bad.append(N.frames[i])
    sha = p.get("sha_ok_at", {}).get(fi, False)
    ok = a_ok and b_ok and member and not texel_bad and sha
    return dict(out, verdict=PASS if ok else FAIL, b=b_ok, b_texels_differ=b_diff, member=member,
                texel_bad=texel_bad[:4], sha=sha, frame=frame, sight=len(sight))


def part_g5f(N: Native, view: View, prod: dict | None) -> dict:
    wanted = {N.modal[N.fkey(mf)]["binding"] for mf in N.look_mfs(("vram",)) if len(N.kinds_of_mf[mf]) == 1}
    have = {im.binding for im in view.images.values()}
    missing = sorted(binding_text(b) for b in wanted - have)
    per = {}
    for name, im in view.images.items():
        per[name] = g5f_image(N, view, im, (prod or {}).get(name))
    judged = [r for r in per.values() if r["verdict"] != NA]
    if not wanted and not view.images:
        return {"verdict": NA, "why": "no look vram face and no image", "images": per, "missing": missing}
    ok = not missing and judged and all(r["verdict"] == PASS for r in judged)
    return {"verdict": PASS if ok else FAIL, "images": per, "missing": missing[:8], "n_missing": len(missing),
            "judged": len(judged), "na": len(per) - len(judged)}


def blind_interval(fd_gate: int, frozen_gate: int, fd_side: int, frozen_side: int,
                   ceiling: int | None = None) -> dict:
    """G5f-anim's frozen count, THE BLIND INTERVAL (R5c S5): the gate's instrument is BLIND to face-draws the writer
    sees exactly (the re-quantised written pose; S5's probe on Ark 0019_3d00: 8,398 of the writer's 32,618 sightings,
    every one unfrozen, while the frozen ones agree 12,000 / 11,991 -- the 1 pp share rule read 36.8% against 49.5%
    and failed a writer that was right). So the sidecar must count at least the gate's face-draws, and its frozen
    count must lie between the gate's and the gate's plus every face-draw the gate cannot see -- each end widened by
    FROZEN_TOL of the larger population. Where the two populations are equal this is the 1 pp share rule. Its upper
    end is NATIVE (the R5c review: it grew with the writer's own count, so a writer counting each face-draw twice, or
    inflating its count to claim frozen texels the gate never sees, passed): ``ceiling`` (:func:`fd_ceiling`) bounds the
    sidecar's face-draws, and the blind face-draws are at most ``ceiling`` less the gate's."""
    slack = FROZEN_TOL * max(fd_gate, fd_side)
    blind = max(0, (fd_side if ceiling is None else min(fd_side, ceiling)) - fd_gate)
    lo, hi = frozen_gate - slack, frozen_gate + blind + slack
    ok_fd = fd_side >= fd_gate - slack and (ceiling is None or fd_side <= ceiling)
    return {"ok": bool(ok_fd and lo <= frozen_side <= hi), "fd": (fd_side, fd_gate), "frozen": (frozen_side,
            frozen_gate), "blind": blind, "range": (round(lo, 2), round(hi, 2)), "fd_ok": ok_fd, "ceiling": ceiling}


def fd_ceiling(N: Native, im: Img, span=None) -> int:
    """THE BLIND INTERVAL's native ceiling (the R5c review): every face-draw the game COULD have drawn an image's binding
    on at a wearing face -- each shown node-key (the gate's own, ``Native.nk``) inside ``span`` (all keys without one)
    whose row draws a textured packet of the binding, times the wearing faces on that node's mesh. One face-draw per
    face per draw: a sidecar counting more counts some twice (measured: the faithful writer within it on ef211 5 / 5
    and Ark 26 / 26 images, several equal; the doubled count over it on 31 of 32)."""
    per_mesh = Counter(mf[0] for mf in im.wearing)
    if not per_mesh:
        return 0
    mesh_of = N.__dict__.setdefault("_mesh_of_node", {n.index: n.mesh for n in N.pw.nodes})
    lo, hi = (span[0], span[1]) if (isinstance(span, list) and len(span) == 2
                                     and all(isinstance(x, int) and not isinstance(x, bool) for x in span)) \
        else (-math.inf, math.inf)
    total = 0
    for ni, i in N.nk:
        w = per_mesh.get(mesh_of.get(ni))
        if w and lo <= N.frames[i] <= hi and im.binding in bindings_drawn(N, i):
            total += w
    return total


def bindings_drawn(N: Native, i: int) -> frozenset:
    """The bindings of every textured polygon packet the game drew on key ``i``'s row (anywhere on it), memoised."""
    c = N.__dict__.setdefault("_drawn_bindings", {})
    if i not in c:
        c[i] = frozenset(q.binding for q in (N.pk(p) for p in N.pg.prims_of.get(N.rows[i], ()))
                         if q is not None and q.textured)
    return c[i]


def undrawn_ends(N: Native, im: Img, span, gate_span) -> list:
    """THE DRAWN-END RULE (R5c S5's review): each end of a declared ``span`` past the gate's own exact span (the
    ends are the writer's first and last SIGHTINGS) must fall on a key whose row holds a textured packet of the
    image's binding -- a sighting needs the game to have drawn the page there, whatever the gate's instrument can see
    (THE BLIND INTERVAL lets the writer count face-draws the gate is blind to; this bounds where they can lie). The
    measured case: a writer that took ANOTHER binding's packet at a wearing face's corners for a sighting stretched
    ef211's 0019_3d08 span from [47, 122] to [47, 152], and its row 151 draws no packet of 0019_3d08 at all
    (build/S5fix span_probe: 69 wearing faces seen exactly there, every one on 0019_3d0d); BLIND INTERVAL and
    ``covers`` both passed it. -> the offending ends (frames), empty where the rule holds."""
    if not (isinstance(span, list) and len(span) == 2):
        return []
    out = []
    for f in dict.fromkeys(span):
        if gate_span is not None and isinstance(f, int) and gate_span[0] <= f <= gate_span[1]:
            continue
        i = N.pw.W.key_of.get(f) if isinstance(f, int) and not isinstance(f, bool) else None
        if i is None or im.binding not in bindings_drawn(N, i):
            out.append(f)
    return out


def undrawn_after(N: Native, im: Img, frame) -> int | None:
    """The first key frame after ``frame`` whose row draws no textured packet of ``im``'s binding (G5f-anim's
    ``span_undrawn`` control stretches a declared span to it), or None."""
    i0 = N.pw.W.key_of.get(frame) if isinstance(frame, int) else None
    if i0 is None:
        return None
    for i in range(i0 + 1, len(N.frames)):
        if im.binding not in bindings_drawn(N, i):
            return N.frames[i]
    return None


def anim_numbers(N: Native, im: Img, p: dict | None, view: View | None = None) -> dict:
    nsight, _ax = N.sightings(view)
    sight = sorted(i for i, mfs in nsight.get(im.binding, {}).items() if mfs & im.wearing)
    gate_span = [N.frames[sight[0]], N.frames[sight[-1]]] if sight else None
    if p is None:
        return {"gate_span": gate_span, "changes": None, "versions": None, "fd": 0, "frozen": 0}
    dg = [d for _f, d in sorted(p["digests"], key=lambda x: x[0])]
    changes = sum(1 for a, b in itertools.pairwise(dg) if a != b)
    return {"gate_span": gate_span, "changes": changes, "versions": len(set(dg)), "fd": p["fd"],
            "frozen": p["frozen"]}


def part_anim(N: Native, view: View, prod: dict | None, *, mutate=None) -> dict:
    lk = view.look
    if not view.images:
        wanted = N.look_mfs(("vram",))
        return {"verdict": FAIL if wanted else NA,
                "why": "no image for the look's vram faces" if wanted else "no image and no look vram face"}
    ents = (lk or {}).get("images") if isinstance(lk, dict) else None
    per = {}
    for name, im in view.images.items():
        a = anim_numbers(N, im, (prod or {}).get(name), view)
        e = dict(ents.get(name)) if isinstance(ents, dict) and isinstance(ents.get(name), dict) else None
        if e is None:
            per[name] = {"verdict": FAIL, "why": "no look.images entry", "gate": a}
            continue
        if mutate == "span_short" and a["gate_span"]:
            e["span"] = [e["span"][0], N.frames[max(0, N.pw.W.key_of[a["gate_span"][1]] - 1)]]
        elif mutate == "span_undrawn" and isinstance(e.get("span"), list) and len(e["span"]) == 2:
            f = undrawn_after(N, im, e["span"][1])
            if f is not None:
                e["span"] = [e["span"][0], f]
        elif mutate == "changes_plus_one" and isinstance(e.get("changes"), int):
            e["changes"] += 1
        elif mutate == "frozen_zeroed" and isinstance(e.get("frozen"), int):
            e["frozen"] = 0
        elif mutate == "frozen_all" and isinstance(e.get("face_draws"), int):
            e["frozen"] = e["face_draws"]
        elif mutate == "draws_doubled" and isinstance(e.get("face_draws"), int) and isinstance(e.get("frozen"), int):
            e["face_draws"], e["frozen"] = 2 * e["face_draws"], 2 * e["frozen"]     # each face-draw counted twice
        sp = e.get("span")
        covers = (a["gate_span"] is None or isinstance(sp, list) and len(sp) == 2
                  and sp[0] <= a["gate_span"][0] and sp[1] >= a["gate_span"][1])
        fd_s, fz_s = e.get("face_draws"), e.get("frozen")
        counts_ok = all(isinstance(v, int) and not isinstance(v, bool) and v >= 0 for v in (fd_s, fz_s)) \
            and fz_s <= fd_s
        fr_gate = a["frozen"] / a["fd"] if a["fd"] else 0.0
        fr_side = (fz_s / fd_s if fd_s else 0.0) if counts_ok else None
        frozen = (blind_interval(a["fd"], a["frozen"], fd_s, fz_s, ceiling=fd_ceiling(N, im, sp)) if counts_ok
                  else {"ok": False})
        undrawn = undrawn_ends(N, im, sp, a["gate_span"])          # THE DRAWN-END RULE
        ok = (covers and not undrawn and e.get("changes") == a["changes"] and e.get("versions") == a["versions"]
              and frozen["ok"])
        per[name] = {"verdict": PASS if ok else FAIL, "covers": covers, "undrawn_ends": undrawn,
                     "changes": (e.get("changes"), a["changes"]), "versions": (e.get("versions"), a["versions"]),
                     "frozen": (fr_side, fr_gate), "interval": frozen, "span": (sp, a["gate_span"])}
    ok = all(r["verdict"] == PASS for r in per.values())
    return {"verdict": PASS if ok else FAIL, "images": per,
            "frozen_share": (sum(prod[n]["frozen"] for n in per if prod and prod.get(n)) /
                             max(1, sum(prod[n]["fd"] for n in per if prod and prod.get(n)))) if prod else None}


# ================================================================ judging and the controls
def judge(N: Native, view: View, prod: dict | None = None) -> dict:
    """Every look part on one view -> {part: result} (``verdict`` pass / FAIL / n/a, with ``ci_only`` sub-parts)."""
    return {
        "G5g-bind": part_bind(N, view), "G5g-uv": part_uv(N, view), "G5g-class": part_class(N, view),
        "G5g-colour": part_colour(N, view), "G5g-colour-p": part_colour_p(N, view), "G5g-fade": part_fade(N, view),
        "G5g-grey": part_grey(N, view),
        "G5g-dev": part_dev(N, view), "G5f": part_g5f(N, view, prod), "G5f-anim": part_anim(N, view, prod),
        "G5c-b": part_cb(N, view), "G5d-a": part_da(N, view), "G5d-b": part_db(N, view),
        "G5d-c": part_lacking(N, view), "G5h": part_fold(N, view)}


def _with_faces(view: View, fn) -> View:
    return replace(view, faces={mf: fn(mf, wf) for mf, wf in view.faces.items()})


def _ctl(verdict_of_part: str) -> str:
    """A control's verdict from the part it perturbs: it must FAIL ("fails", good), a pass is "PASSES" (bad)."""
    return NA if verdict_of_part in (NA, CI) else "fails" if verdict_of_part == FAIL else "PASSES"


def controls(N: Native, view: View, prod: dict | None) -> dict:
    """Every control (:data:`CONTROLS`) on ``view`` (the written look cast, or THE GATE'S OWN CAST before S4): each
    perturbs one thing and the part it names must FAIL. n/a where the perturbation has nothing to move natively."""
    out = {}
    ins = N.instrument()
    out["instrument.nudge"] = {"verdict": ins["nudge_verdict"], "share": ins["nudge"]}
    # ---- G5g-bind: the CLUT one row down
    v = _with_faces(view, lambda mf, wf: replace(wf, binding=(wf.binding[0], (wf.binding[1] + 0x40) & 0xFFFF))
                    if wf.kind == "vram" and isinstance(wf.binding, tuple) else wf)
    r = part_bind(N, v)
    vram_n = _score(N, "bind", N.look_mfs(("vram",)), _bind_of(view))[1]
    out["G5g-bind.clut_down"] = {"verdict": _ctl(r["verdict"]) if vram_n else NA, "rate": r["rate"]}
    # ---- G5g-uv: rotated one corner / no +0.5 / v flipped
    for name, fn in (("rotated", lambda c: c[1:] + c[:1]),
                     ("no_half", lambda c: tuple((s - 0.5 / 256, t - 0.5 / 256) for s, t in c)),
                     ("v_flipped", lambda c: tuple((s, 1.0 - t) for s, t in c))):
        v = _with_faces(view, lambda mf, wf, fn=fn: replace(wf, uvf=fn(wf.uvf)) if wf.kind == "vram" and wf.uvf
                        else wf)
        r = part_uv(N, v)
        out["G5g-uv." + name] = {"verdict": _ctl(r["verdict"]), "rate": r["rate"]}
    # ---- G5g-class: the packet's OWN class written (n/a natively where no packet's own class differs from its
    # drawn one); ADD<->OPA swapped; alpha_cut written 0.5 (the MASK cutoff)
    differs = sum(1 for p, d in N.walk.drawn.items() if N.walk.own.get(p) not in (None, d))
    own_n = 0
    for mf in N.look_mfs():
        own_n += sum(n for s, n in N.g[mf]["cls"].items() if N.modal[N.fkey(mf)]["own"] not in s)
    v = _with_faces(view, lambda mf, wf: replace(wf, cls=N.modal[N.fkey(mf)]["own"]) if wf.kind in LOOK_KINDS
                    and N.fkey(mf) in N.modal else wf)
    r = part_class(N, v)
    # judged across the run (it must fail on >= 1 effect): where the own class moves too few face-draws to cross the
    # bar it HOLDS there, reported, never a pass of the gate
    out["G5g-class.own_class"] = {"verdict": NA if not own_n else "fails" if r["parts"]["class"]["verdict"] == FAIL
                                  else HOLDS, "rate": r["rate"], "own_differs_face_draws": own_n,
                                  "own_differs_prims": differs}
    swap = {"ADD": ("OPA", 128), "OPA": ("ADD", 127)}
    v = _with_faces(view, lambda mf, wf: replace(wf, cls=(wf.cls[0], *swap[wf.cls[1]])) if wf.cls is not None
                    and wf.cls[1] in swap else wf)
    r = part_class(N, v)
    out["G5g-class.add_opa"] = {"verdict": _ctl(r["parts"]["class"]["verdict"]), "rate": r["rate"]}
    v = _with_faces(view, lambda mf, wf: replace(wf, alpha_cut=0.5) if wf.alpha_cut is not None else wf)
    r = part_class(N, v)
    key = "alpha_cut" if N.threshold != 0.05 else "alpha_cut_005"
    out["G5g-class.alpha_cut_mask"] = {"verdict": _ctl(r["parts"][key]["verdict"]), "n": r["parts"][key]["n"]}
    # the CI-ONLY controls (scored like any other wherever their part has a population; ``ci_only`` where not):
    # ff9_sub first <-> after; a raw face's vscale written as if modulated; the 0.05 cutoff written 0.0295
    cp = part_class(N, view)["parts"]
    flip_sub = {"first": "after", "after": "first"}
    raw_faces = {mf for mf in N.look_mfs() if any(True in rs for rs in N.g[mf]["raw"])}
    for name, part, fn in (
            ("G5g-class.sub_swapped", "sub",
             lambda mf, wf: replace(wf, sub=flip_sub.get(wf.sub, wf.sub)) if wf.sub in flip_sub else wf),
            ("G5g-class.vscale_raw_as_mod", "vscale_raw",
             lambda mf, wf: replace(wf, vscale=vscale(N.colour, True, wf.cls[2], False))
             if mf in raw_faces and wf.cls is not None and wf.cls[0] and isinstance(wf.cls[2], int) else wf),
            ("G5g-class.alpha_cut_005_as_0295", "alpha_cut_005",
             lambda mf, wf: replace(wf, alpha_cut=0.0295) if wf.alpha_cut is not None else wf)):
        if cp[part]["verdict"] == CI:
            out[name] = {"verdict": CI}
            continue
        r = part_class(N, _with_faces(view, fn))
        out[name] = {"verdict": _ctl(r["parts"][part]["verdict"]), "n": r["parts"][part]["n"]}
    # ---- G5g-colour: the face's first packet's colours; the stored bytes + 1
    first = {}
    for mf, S in zip(N.fd_mf, N.fd_S):
        first.setdefault(mf, N.pk(S[0]).colours)
    moved = sum(1 for mf, pc in first.items() if N.kind_of_mf[mf] in LOOK_KINDS and pc != N.stored_mf(mf))
    v = _with_faces(view, lambda mf, wf: replace(wf, col=tuple(tuple(float(x) for x in c) + (255.0,)
                                                                  for c in first[mf]))
                    if mf in first and wf.kind in LOOK_KINDS else wf)
    r = part_colour(N, v)
    out["G5g-colour.first_packet"] = {"verdict": _ctl(r["verdict"]) if moved else NA, "faces_moved": moved,
                                      "rate": r["rate"]}
    v = _with_faces(view, lambda mf, wf: replace(wf, col=tuple(tuple(float((x + 1) % 256) for x in c[:3]) + (255.0,)
                                                                  for c in wf.col)) if wf.col else wf)
    r = part_colour(N, v)
    out["G5g-colour.bytes_plus_one"] = {"verdict": _ctl(r["verdict"]), "rate": r["rate"]}
    # ---- G5g-colour-p: the colour-pool index shifted by one word (judged across the run: >= 10 pp below the pin)
    a = anchor(N, lambda mf: N.stored_mf(mf, shift=1) if N.kind_of_mf.get(mf) in LOOK_KINDS else None)
    pin = anchor_pin(N.effect)
    out["G5g-colour-p.pool_shift"] = {"verdict": NA if not a["n"] else
                                      "fails" if a["share"] <= pin - ANCHOR_CTL_DROP else HOLDS,
                                      "share": a["share"], "pin": pin, "drop": pin - a["share"] if a["n"] else None}
    # ---- [S8] G5g-fade: the sidecar's k read FADE_EARLIER keys earlier on the same node (must fall below the pin here,
    # and FADE_CTL_DROP below it on >= 1 effect of the run: between the two it HOLDS); k = 1 everywhere (must fall
    # below the pin) -- each n/a NATIVELY where it can move fewer than FADE_CAPACITY of the face-draws
    # (:func:`fade_capacity`: the gate's own k against the control's, before scoring)
    col = _look_col(view)
    nat = native_k(N, col)
    for name, k_of, margin in (("six_earlier", sidecar_k(N, view, back=FADE_EARLIER), FADE_CTL_DROP),
                               ("k_one", lambda nki: 1.0, 0.0)):
        capacity = fade_capacity(N, col, nat, k_of)
        r = fade_share(N, col, k_of)
        s = r["share"]
        moves = r["n"] and capacity["share"] >= FADE_CAPACITY
        verdict = (NA if not moves else "PASSES" if s >= pin else "fails" if not margin or s <= pin - margin
                   else HOLDS)
        out["G5g-fade." + name] = {"verdict": verdict, "share": s, "pin": pin, "drop": pin - s if r["n"] else None,
                                   "capacity": capacity["share"], "moved": capacity["moved"],
                                   "face_draws": capacity["face_draws"]}
    # ---- G5g-grey: a 15bpp face bound to an image; a GENERATED face's route written BLUR
    n15 = N.look_mfs(("grey15",))
    v = _with_faces(view, lambda mf, wf: replace(wf, kind="vram", binding=N.modal[N.fkey(mf)]["binding"])
                    if mf in set(n15) else wf)
    r = part_grey(N, v)
    out["G5g-grey.bound_15bpp"] = {"verdict": _ctl(r["b"]["verdict"]) if n15 else NA}
    gen = [mf for mf in n15 if any("GENERATED" in ks for ks in N.g[mf]["route"])]
    v = _with_faces(view, lambda mf, wf: replace(wf, route="BLUR") if wf.kind == "15bpp" else wf)
    r = part_grey(N, v)
    out["G5g-grey.generated_as_blur"] = {"verdict": _ctl(r["b"]["verdict"]) if gen else NA}
    # ---- G5g-dev: the sidecar's off-modal zeroed; its SUB off-modal zeroed
    gd = gate_dev(N, view)
    lk = view.look if isinstance(view.look, dict) else None
    if lk is not None:
        z = json.loads(json.dumps(lk))
        z.setdefault("face_draws", {})["off_modal"] = {"binding": 0, "uv": 0, "class": 0}
        r = part_dev(N, replace(view, props=dict(view.props, look=z)), gd)
        out["G5g-dev.zeroed"] = {"verdict": _ctl(r["verdict"]) if any(gd[k] for k in ("binding", "uv", "class"))
                                 else NA, "gate": gd}
        z = json.loads(json.dumps(lk))
        z.setdefault("sub", {})["off_modal"] = dict((z.get("sub") or {}).get("off_modal") or {}, face_draws=0)
        r = part_dev(N, replace(view, props=dict(view.props, look=z)), gd)
        out["G5g-dev.sub_zeroed"] = {"verdict": _ctl(r["verdict"]) if gd["sub"] else NA, "gate_sub": gd["sub"]}
        z = json.loads(json.dumps(lk))
        z.setdefault("lacking", {})["packets"] = gate_lacking(N, view) + 1
        r = part_lacking(N, replace(view, props=dict(view.props, look=z)))
        out["G5d-c.plus_one"] = {"verdict": _ctl(r["verdict"])}
    else:
        for name in ("G5g-dev.zeroed", "G5g-dev.sub_zeroed", "G5d-c.plus_one"):
            out[name] = {"verdict": NA, "why": "no look block to perturb"}
    # ---- G5f: the image's texels re-decoded wrong, or framed wrong
    out.update(_g5f_controls(N, view, prod))
    # ---- G5f-anim
    # n/a NATIVELY where the perturbation has nothing to move past THE BLIND INTERVAL's slack: the gate's own frozen
    # count within the slack of none (zeroed) or of every face-draw (all) on every image -- read off the gate's
    # products, never the sidecar's numbers (the slack is the interval's, the larger population's share); and
    # span_undrawn where no image has a key past its declared span whose row lacks its page
    ents = (lk or {}).get("images") if isinstance(lk, dict) else None
    ents = ents if isinstance(ents, dict) else {}
    gp = []
    for name, im in view.images.items():
        q = (prod or {}).get(name)
        fd_s = (ents.get(name) or {}).get("face_draws") if isinstance(ents.get(name), dict) else None
        if q is not None:
            gp.append((q["fd"], q["frozen"], FROZEN_TOL * max(q["fd"], fd_s if isinstance(fd_s, int) else 0)))
    ends = [(im, (ents.get(n) or {}).get("span")) for n, im in view.images.items() if isinstance(ents.get(n), dict)]
    # draws_doubled: n/a natively where no image's native ceiling is under twice the gate's own face-draws
    moves = {"frozen_zeroed": any(fz > slack for _fd, fz, slack in gp),
             "frozen_all": any(fd - fz > slack for fd, fz, slack in gp),
             "draws_doubled": any((q := (prod or {}).get(n)) is not None and q["fd"] and fd_ceiling(
                 N, im, (ents.get(n) or {}).get("span") if isinstance(ents.get(n), dict) else None) < 2 * q["fd"]
                 for n, im in view.images.items()),
             "span_undrawn": any(isinstance(sp, list) and len(sp) == 2 and undrawn_after(N, im, sp[1]) is not None
                                 for im, sp in ends)}
    for name in ("span_short", "span_undrawn", "changes_plus_one", "frozen_zeroed", "frozen_all", "draws_doubled"):
        r = part_anim(N, view, prod, mutate=name) if view.images and moves.get(name, True) else {"verdict": NA}
        out["G5f-anim." + name] = {"verdict": _ctl(r["verdict"])}
    # ---- G5c-b: every primitive's doubleSided flipped
    r = part_cb(N, view, flip=True)
    out["G5c-b.flipped"] = {"verdict": _ctl(r["verdict"]) if r["n"] else NA, "rate": r["rate"], "n": r["n"]}
    # ---- G5d-a / G5d-b
    out["G5d-a.node_deleted"] = {"verdict": _ctl(part_da(N, view, drop_node=True)["verdict"]) if view.nodes else NA}
    out["G5d-a.identified_plus_one"] = {"verdict": _ctl(part_da(N, view, identified_plus=1)["verdict"])}
    dr = (view.props or {}).get("draws") or {}
    for name in ("with_polys_plus_one", "with_packets"):
        r = part_db(N, view, mutate=name)
        moves = name != "with_packets" or dr.get("with_packets") != dr.get("with_polys")
        out["G5d-b." + name] = {"verdict": _ctl(r["verdict"]) if moves else NA}
    # ---- [S9] G5h: the written weights read one key late; inverted; every fold triangle single-sided -- each n/a
    # NATIVELY where it moves no scored quad-key (no weight changes between keys; no drawn quad-key whose second
    # triangle the written winding shows back)
    base = fold_score(N)
    for name, kw, moves in (("weights_late", {"weight": "w_prev"}, base["moved_late"]),
                            ("inverted", {"invert": True}, base["n"]),
                            ("single_sided", {"single_sided": True}, base["drawn_second_back"])):
        r = fold_score(N, **kw)
        out["G5h." + name] = {"verdict": (NA if not moves else "fails" if r["hit"] < r["n"] else "PASSES"),
                              "rate": r["rate"], "n": r["n"], "moves": moves}
    return out


def _g5f_controls(N: Native, view: View, prod: dict | None) -> dict:
    out = {}
    if not view.images or not prod:
        return {k: {"verdict": NA, "why": "no image"} for k in CONTROLS if k.startswith("G5f.")}
    res = defaultdict(list)
    animated = 0
    for name, im in view.images.items():
        p = prod.get(name)
        if p is None or p.get("vram_f") is None or im.rgba is None:
            continue
        tc = _decoder(p["vram_f"])
        nxt = p["dec"].get(min(p["fi"] + 1, len(N.frames) - 1))
        perturbed = {
            "clut_down": decode(tc, im.tpage, (im.clut + 0x40) & 0xFFFF),
            "page_right": decode(tc, (im.tpage & ~0xF) | ((im.tpage + 1) & 0xF), im.clut),
            "codec": decode_kit_codec(p["vram_f"], im.tpage, im.clut)}
        for k, rgba in perturbed.items():
            if rgba is None:                                       # past VRAM's end: an image that cannot be right
                res[k].append("FAIL")
                continue
            if bool((rgba == im.rgba).all()):
                res[k].append("same")                              # the perturbation moves nothing here
                continue
            res[k].append(g5f_image(N, view, im, p, rgba=rgba)["verdict"])
        m = p["mask"]
        if nxt is not None and p["fi"] + 1 < len(N.frames) and not bool((nxt[m] == im.rgba[m]).all()):
            animated += 1
            res["frame_late"].append(g5f_image(N, view, im, p, rgba=nxt, frame=N.frames[p["fi"] + 1])["verdict"])
        if p["fi"] != 0:
            res["frame_zero"].append(g5f_image(N, view, im, p, rgba=p["dec"].get(0), frame=N.frames[0])["verdict"])
    for k in ("clut_down", "page_right", "codec", "frame_late", "frame_zero"):
        v = [x for x in res.get(k, ()) if x != "same"]
        out["G5f." + k] = {"verdict": NA if not v else "fails" if FAIL in v else "PASSES",
                           "images": len(v), "failed": v.count(FAIL)}
    out["G5f.frame_late"]["animated"] = animated
    return out


# ================================================================ the verdicts
def summary(parts: dict) -> dict:
    return {k: r["verdict"] for k, r in parts.items()}


#: :func:`gate_problems`' word for an instrument with no G5c-p candidate: the cast is n/a, never a pass
INSTRUMENT_NA = "instrument n/a"


def gate_problems(ins: dict) -> list:
    """THE INSTRUMENT judges the gate itself, so every verdict on a cast stands on it -> what is wrong ([] = it
    holds): ``instrument`` (the exact share under its pin: the gate went blind), ``instrument.nudge`` (the +1 px
    control matched more than ``NUDGE_EXACT_MAX``: the tolerance drifted loose), :data:`INSTRUMENT_NA` (no candidate
    at all: nothing to calibrate on). A drifted instrument only SHRINKS the populations -- every part would still say
    pass on what is left -- so it is enforced HERE, at every verdict, never left to a printed line."""
    if ins.get("verdict") == NA:
        return [INSTRUMENT_NA]
    out = []
    if ins.get("verdict") != PASS:
        out.append("instrument")
    if ins.get("nudge_verdict") != "fails":
        out.append("instrument.nudge")
    return out


def look_passes(parts: dict, ctl: dict, *, ins: dict) -> tuple[bool, list, list]:
    """A look cast's verdict: the instrument holds (:func:`gate_problems`), every part with a population passes and
    no control passes -> (ok, failed parts -- the instrument's problems first -- controls that passed)."""
    bad = gate_problems(ins) + [k for k, r in parts.items() if r["verdict"] == FAIL]
    passed = [k for k, r in ctl.items() if r["verdict"] == "PASSES"]
    return not bad and not passed, bad, passed


def look_control_verdict(parts: dict, *, ins: dict) -> tuple[bool, list, list]:
    """LOOK_CONTROL's grey cast -> (as it must be, look parts that did NOT fail, LOOK_CONTROL_PASS parts that did
    not pass -- the instrument's problems among them: a control judged by a drifted gate proves nothing). G5g-grey
    must fail by its part (a) -- faces written unbound (R5b's placeholders) drawn exactly."""
    not_failed = [k for k in LOOK_CONTROL_FAIL if parts[k]["verdict"] != FAIL]
    if "G5g-grey" not in not_failed and parts["G5g-grey"].get("a", {}).get("verdict") != FAIL:
        not_failed.append("G5g-grey(a)")
    not_passed = gate_problems(ins) + [k for k in LOOK_CONTROL_PASS if parts[k]["verdict"] != PASS]
    return not not_failed and not not_passed, not_failed, not_passed


def grey_expect(parts: dict, effect: int, empty_look: bool, *, ins: dict) -> tuple[bool, list]:
    """S1's control on a grey (R5b) cast: the instrument holds (:func:`gate_problems`), every look part FAILS
    (bind/uv/class n/a only where the look population is empty, G5f / G5f-anim n/a where no look vram face exists,
    G5d-b n/a until a --no-look sidecar exists), and G5c-b and G5d-a PASS -- G5c-b n/a only where its own population
    is empty (n/a, never a pass: the run must show it pass on another effect) -> (as it must be, the parts that are
    not)."""
    off = gate_problems(ins)
    for k, r in parts.items():
        v = r["verdict"]
        if k in LOOK_CONTROL_PASS:
            if v != PASS and not (k == "G5c-b" and v == NA and not r.get("n")):
                off.append(k)
        elif k in ("G5d-b", "G5h") or (empty_look and k in ("G5g-bind", "G5g-uv", "G5g-class", "G5g-colour-p",
                                                            "G5g-fade", "G5f", "G5f-anim")):
            if v not in (NA, FAIL):
                off.append(k)
        elif v != FAIL:
            off.append(k)
    return not off, off


# ================================================================ one cast, end to end
def run(cap, glb_path, *, sidecar=None, no_look_sidecar=None, mode: str = "look", progress=None) -> dict:
    """gate_look on one written cast. ``mode``: ``look`` (a v2 sidecar: judge the written look, its controls on it),
    ``grey`` (S1: R5b's grey cast judged -- every look part must fail -- and THE GATE'S OWN CAST judged and
    controlled), ``control`` (LOOK_CONTROL: the grey cast judged alone)."""
    t0 = time.time()
    glb_path = Path(glb_path)
    sidecar = Path(sidecar) if sidecar is not None else glb_path.with_name(glb_path.stem + ".view.json")
    N = Native(cap, glb_path, progress=progress)
    W = read_view(N, glb_path, sidecar, no_look_sidecar)
    ins = N.instrument()
    gp = gate_problems(ins)
    out = {"ef": N.effect, "mode": mode, "glb": str(glb_path), "instrument": ins,
           "gate": {"ok": not gp, "na": gp == [INSTRUMENT_NA], "problems": gp},
           "populations": N.pop, "refused": N.refused, "walk_faults": N.walk.faults,
           "settings": N.settings, "threshold": N.threshold}
    empty_look = not N.look_mfs()
    out["empty_look"] = empty_look
    if mode == "look":
        prod = products(N, W)
        parts = judge(N, W, prod)
        ctl = controls(N, W, prod)
        ok, bad, passed = look_passes(parts, ctl, ins=ins)
        out.update(parts=parts, controls=ctl, passed=ok, failed=bad, controls_passed=passed)
        lists = (bad, passed)
    elif mode == "control":
        parts = judge(N, W, None)
        ok, nf, np_ = look_control_verdict(parts, ins=ins)
        out.update(parts=parts, passed=ok, not_failed=nf, not_passed=np_)
        lists = (nf, np_)
    else:
        parts = judge(N, W, None)
        ok_g, off = grey_expect(parts, N.effect, empty_look, ins=ins)
        S = standin(N, W)
        prod = products(N, S)
        fill_standin_sidecar(N, S, prod)
        sparts = judge(N, S, prod)
        ctl = controls(N, S, prod)
        ok_s, bad, passed = look_passes(sparts, ctl, ins=ins)
        out.update(parts=parts, grey_ok=ok_g, grey_off=off, standin=sparts, standin_ok=ok_s, standin_failed=bad,
                   controls=ctl, controls_passed=passed, replay_s=prod.get("_seconds"),
                   anchor_every=anchor(N, lambda mf: N.stored_mf(mf), every=True),
                   anchor_look=anchor(N, lambda mf: N.stored_mf(mf) if N.kind_of_mf.get(mf) in LOOK_KINDS else None))
        out["passed"] = ok_g and ok_s
        lists = (off, bad, passed)
    # the verdict WITHOUT the instrument's own problems: what an n/a instrument leaves (view_gates: n/a, exit 2, where
    # this holds -- never a pass)
    out["gate"]["parts_ok"] = not any(x for lst in lists for x in lst if x not in gp)
    out["seconds"] = round(time.time() - t0, 1)
    out["native_s"] = N.seconds
    return out


def jsonable(x):
    """A result made JSON-safe: tuples to lists, numpy scalars to Python, NaN kept as None."""
    if isinstance(x, dict):
        return {str(k): jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set, frozenset)):
        return [jsonable(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if math.isnan(float(x)) else float(x)
    if isinstance(x, np.ndarray):
        return None
    if isinstance(x, bytes):
        return x.hex()
    return x


__all__ = [
    "CI_ONLY",
    "CI_ONLY_CONTROLS",
    "CONTROLS",
    "LOOK_CONTROL_FAIL",
    "LOOK_CONTROL_PASS",
    "PARTS",
    "Img",
    "Native",
    "Pk",
    "View",
    "WFace",
    "Walk",
    "anchor",
    "controls",
    "exact_pairs",
    "fill_standin_sidecar",
    "gate_problems",
    "judge",
    "packet",
    "products",
    "raster_route",
    "read_view",
    "run",
    "standin",
]
