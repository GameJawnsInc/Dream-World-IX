"""A boat of your own on the world map (editor rung C44): a point on the water, a name, and the game's own way aboard.

The July custom-vehicle study (``studies/custom-vehicle/``) authored a boardable boat into one world state by hand and
proved the stock boarding flow on it in game. This is that boat as a kit verb, for every world state that can hold one:

* **The hull and its handling.** The engine drives exactly ONE ship: the actor whose ``SetObjectIndex`` is 8 (index =
  travel mode + 1; the anchor on foot is 1, the Hilda Garde 9, the Invincible 10), steered by the Blue Narciss's row of
  the vehicle table (mode 7, :mod:`.handling`). So the boat is the Narciss hull (model 321) in travel mode 7, and it
  goes into every free-roam world state whose script has no index-8 actor of its own -- all of them but 9003 and 9006,
  the game's own boat's states. Cutscene states (9001/9004/9006/9012) and 9002 (whose party anchor is not index 1)
  are left alone.
* **Aboard** (stock's protocol, decoded in the study from WORLD03 entry 3 tag 1, entry 2's ``Map.Byte[37]`` machine and
  ``ff9.w_movementGetGetoff``): within 40 units on foot the boat summons its OWN nameplate (a virgin case, the
  landmarks' lane) through a relay on object 0 (:func:`relay_text`), and Confirm boards when that plate was the last
  one summoned (``Map.Byte[39]``). THREE PLATE LAWS (:func:`loop_text`, :func:`relay_text`, C44.md): the plate byte is
  no gate, the summon must run in object 0, and a live plate is settled before entry 1 sees Confirm -- else stock's
  door path fades the screen out and writes the world's region key. Confirm or Cancel at sea asks the engine's getoff service
  (``RunWorldCode(28, 0)``): the tile ahead of the bow must read the beach wash (topograph 53) and walkable ground
  must lie round the hull, or nothing happens (the game's own answer). The party lands where the engine says, and
  the boat stays where it floats.
* **Where it waits.** While sailing the boat writes its place every frame into kit-owned save bytes
  (:data:`flags.BOAT_PARK_BYTE`, 1990-1997: X, Z, facing and a placement STAMP), and every world load puts it there
  -- across fields, world loads and saves. The stamp is the placement's: placing the boat somewhere else makes every
  older save's parked place stale, and the boat starts from its new point.
* **When it appears** (optional): ``when`` = a story flag; the world's ``Main_Init`` creates the boat only while the
  flag is set.
* **Its hull** (optional, rung C45): ``model`` = a world model minted from the Narciss (``model-mint GEO_SUB_W0_008``,
  then reshaped in Blender and brought back with ``model-import --id``). :func:`hulls` lists what the folders the game
  loads hold; :func:`hull_check` refuses in words a model the game cannot load, one on another skeleton (the boat's
  clips bind by bone name) and, on an engine known to be stock Memoria, any minted hull (its world constructor finds
  the boat by the Narciss's own name and black-screens the world without the custom engine's s51 guard).

ONE FOLDER OWNS THE WORLD'S SCRIPTS, as for landmarks (:func:`landmark._owner_conflict`): the dispatchers and the name
table are whole-file overrides. :func:`place` writes the boat into each language's own dispatcher, :func:`deployed`
reads it back, :func:`remove` takes every byte of it back out (a dispatcher left exactly as stock is deleted).
"""
from __future__ import annotations

import re
import shutil
import struct
import zlib
from pathlib import Path

from .. import config
from .. import flags as _flags

MODE = 7                          # the Blue Narciss's travel mode (gEventGlobal[190]) and handling row
OBJECT_INDEX = 8                  # the engine's ship actor: index = mode + 1
HULL = 321                        # the Blue Narciss model (GEO_SUB_W0_008), the boat's hull unless told otherwise
HULL_NAME = "GEO_SUB_W0_008"
MINT_FLOOR = 6000                 # a minted model's id (models/mint.py: clear of every real id)
NARCISS_BONES = frozenset(f"bone{i:03d}" for i in range(14))   # the hull's skeleton: the boat's clips bind by bone name
_BONE_RE = re.compile(r'"Model::(bone\d{3})", "(?:Root|LimbNode)"')
STAND_ANIM, SAIL_ANIM = 5145, 5143
SEA_Y = 200                       # the hull's height, fixed point (the stock boat's own seed value)
BOARD_REACH = 40.0                # the on-foot box round the hull that summons the plate and boards (world units)
LAND_REACH = 32.0                 # walkable ground must lie this near the hull, inside the board box with room
SNAP_TAG = 60                     # the anchor's landing function (lands it on the engine's getoff point)
HIDE_TAG = 61                     # the anchor's hide function: the party is not drawn aboard (THE RIDER LAW, below)
RELAY_TAG = 44                    # object 0's plate relay (a 1-byte tag; object 0 holds only 0/1/4/10 below 256)
CONFIRM_ON = 0x20000              # Confirm, press edge (B_KEYON) -- the quay entrances' proven gate
DISMOUNT_ON = 0x30000             # Confirm | Cancel, press edge: stock lands on Cancel; Confirm reads nothing at sea
BOAT_SET = frozenset({53, 54, 57})   # where the hull may float (the Blue Narciss's limit row)
HULL_Y = -0.703125                # the hull's height in world units (studies/overworld-editor/c43)
CUTSCENE_STATES = frozenset({1, 4, 6, 12})
DISC4_STATES = frozenset({8})     # the free-roam state disc 4 loads (9008); 9009, the debug superset, loads either
LANGS = ("us", "uk", "jp", "es", "fr", "gr", "it")
_EB_WORLD = "StreamingAssets/assets/resources/commonasset/eventengine/eventbinary/world"
X_BYTE, Z_BYTE, FACE_BYTE, STAMP_BYTE = (_flags.BOAT_PARK_BYTE, _flags.BOAT_PARK_BYTE + 3,
                                         _flags.BOAT_PARK_BYTE + 6, _flags.BOAT_PARK_BYTE + 7)
assert STAMP_BYTE == _flags.BOAT_PARK_END
_GATE_LABEL = "L60001"            # the when-gate's label in Main_Init (disassembled labels are byte offsets, far below)


class BoatRefused(ValueError):
    """The boat cannot go there (or be taken out), said in words before anything is written."""


def fp(v: float) -> int:
    """World units as the ``.eb``'s x256 fixed point, the signed const4 literal the dialect wants (26-bit range)."""
    return int(round(float(v) * 256))


def stamp(x: float, z: float) -> int:
    """The placement's stamp, 1-255: the same point always gives the same stamp (a re-run keeps saves' parked
    places), another point almost always another."""
    return 1 + zlib.crc32(f"{float(x):.2f},{float(z):.2f}".encode()) % 255


# ---------------------------------------------------------------------------------------------- the scripts


def init_text(uid: int, anchor: int, at, case: int, gen: int, model: int = HULL) -> str:
    """The boat's Init (tag 0): the study's, verbatim but for the place -- the parked one when the save's stamp is this
    placement's, else the placed point -- the hull (``model``) and the plate's explored bit (it names the boat from the
    start)."""
    from ..eb.cmdasm import disassemble_block
    from .entrance import explored_set_expr
    expl = explored_set_expr(case)
    expl_text = disassemble_block(expl, 0, len(expl)).strip()
    x, z = at
    return f"""SetObjectIndex({OBJECT_INDEX})
SetModel({model}, 100)
SetObjectFlags(5)
SetObjectLogicalSize(0, 80, 90)
op_DF(100)
SetObjectSize({uid}, 106, 106, 106)
SetStandAnimation({STAND_ANIM})
SetWalkAnimation({SAIL_ANIM})
op_35({SAIL_ANIM})
{expl_text}
SET({{Global.Byte[190] const({MODE}) B_EQ B_EXPR_END}})
JMP_IFNOT(L100)
op_22(1)
AttachObject({anchor}, {uid}, 0)
SetAnimationFlags(1, 1)
SetAnimationInOut(19, 19)
RunAnimation({SAIL_ANIM})
DisableMenu()
DefinePlayerCharacter()
EnableMove()
JMP(L200)
L100:
SetAnimationFlags(1, 1)
SetAnimationInOut(0, 0)
RunAnimation({SAIL_ANIM})
L200:
SET({{Global.Byte[{STAMP_BYTE}] const({gen}) B_EQ B_EXPR_END}})
JMP_IFNOT(L300)
MoveInstantXZY({{Global.Int24[{X_BYTE}] B_EXPR_END}}, {{const({SEA_Y}) B_EXPR_END}}, {{Global.Int24[{Z_BYTE}] B_EXPR_END}})
TurnInstant({{Global.Byte[{FACE_BYTE}] B_EXPR_END}})
RET()
L300:
MoveInstantXZY({{const4({fp(x)}) B_EXPR_END}}, {{const({SEA_Y}) B_EXPR_END}}, {{const4({fp(z)}) B_EXPR_END}})
TurnInstant({{const(0) B_EXPR_END}})
RET()
"""


def loop_text(uid: int, anchor: int, case: int, gen: int) -> str:
    """The boat's loop (tag 1): the study's v2 board/land machine, plus the parked place kept while sailing.

    THE PLATE BYTE IS NOT A BOARDING GATE (lab run c44-boat, 2026-12-16): the world script's main loop puts
    ``Map.Byte[24]`` back to 100 EVERY frame and the summon re-arms it, so it reads the boat's case+100 on alternate
    frames only -- the study's ``Byte[24] == case+100`` gate boarded on half the Confirm presses (two of four in
    the lab). Confirm boards on foot within reach when the LAST plate summoned was the boat's (``Map.Byte[39]``,
    which the main loop never resets), the landmark triggers' own lane.

    THE PLATE IS SUMMONED FROM OBJECT 0 (runs c44-boat-b and -c): entry 1's loop opens the plate windows when it sees
    ``Byte[24] >= 101`` and drops the byte to the bare case; a summon made from the boat's own loop (an object after
    entry 1) never once let it see that (the samples read only 100 and 162, never the case), so no plate showed.
    Stock's and the landmarks' summons are tile triggers run by object 0, before entry 1 in the frame: the boat asks
    object 0 to run :data:`RELAY_TAG`, stock's own summon (``Byte[24] == 100`` and on foot), every frame it is in
    reach."""
    r = fp(BOARD_REACH)
    near = (f"Global.Byte[190] B_NOT obj(uid=250).f[0] obj(uid={uid}).f[0] B_MINUS const4({r}) B_LT "
            f"obj(uid={uid}).f[0] obj(uid=250).f[0] B_MINUS const4({r}) B_LT B_ANDAND "
            f"obj(uid=250).f[2] obj(uid={uid}).f[2] B_MINUS const4({r}) B_LT "
            f"obj(uid={uid}).f[2] obj(uid=250).f[2] B_MINUS const4({r}) B_LT B_ANDAND B_ANDAND B_ANDAND")
    return f"""L0:
SET({{{near} B_EXPR_END}})
JMP_IFNOT(L500)
SET({{const4({CONFIRM_ON}) B_KEYON B_EXPR_END}})
JMP_IFNOT(L300)
SET({{Map.Byte[39] const({case}) B_EQ B_EXPR_END}})
JMP_IFNOT(L900)
SET({{Map.Byte[24] const(100) B_LET B_EXPR_END}})
DisableMove()
DisableMenu()
AttachObject({anchor}, {uid}, 0)
RunScriptSync(6, {anchor}, {HIDE_TAG})
SetAnimationFlags(1, 1)
SetAnimationInOut(19, 19)
RunAnimation({SAIL_ANIM})
SET({{Global.Byte[190] const({MODE}) B_LET B_EXPR_END}})
RunWorldCode(1, {MODE})
DefinePlayerCharacter()
op_22(8)
EnableMove()
JMP(L900)
L300:
RunScriptAsync(6, 0, {RELAY_TAG})
JMP(L900)
L500:
SET({{Global.Byte[190] const({MODE}) B_EQ const4({DISMOUNT_ON}) B_KEYON B_ANDAND B_EXPR_END}})
JMP_IFNOT(L800)
RunWorldCode(28, 0)
SET({{B_SYSVAR[196] const(10000) B_EQ B_EXPR_END}})
JMP_IF(L800)
DisableMove()
DetachObject({anchor})
RunScriptSync(6, {anchor}, {SNAP_TAG})
SET({{Global.Byte[190] const(0) B_LET B_EXPR_END}})
RunWorldCode(1, 0)
op_22(8)
EnableMove()
EnableMenu()
L800:
SET({{Global.Byte[190] const({MODE}) B_EQ B_EXPR_END}})
JMP_IFNOT(L900)
SET({{Global.Int24[{X_BYTE}] obj(uid=255).f[0] B_LET B_EXPR_END}})
SET({{Global.Int24[{Z_BYTE}] obj(uid=255).f[2] B_LET B_EXPR_END}})
SET({{Global.Byte[{FACE_BYTE}] obj(uid=255).f[3] B_LET B_EXPR_END}})
SET({{Global.Byte[{STAMP_BYTE}] const({gen}) B_LET B_EXPR_END}})
RunScriptAsync(6, {anchor}, {HIDE_TAG})
L900:
op_22(1)
JMP(L0)
"""


def relay_text(case: int) -> str:
    """Object 0's plate relay, run before entry 1 in the frame: on a Confirm press while the boat's plate was the last
    summoned it puts ``Byte[24]`` back to 100 FIRST, so entry 1's native confirm path (which wants ``Byte[24]`` in
    [1, 90): ``FadeFilter`` out, ``Global.Int16[2] = 9999`` -- the world's region key -- then the AREA switch, which
    holds no door for a virgin case: a black screen) never sees the press (run c44-boat-d boarded into exactly that).
    Otherwise stock's tile-trigger summon (WORLD03 tag 38809's gate and body) for the boat's case."""
    return f"""SET({{const4({CONFIRM_ON}) B_KEYON Map.Byte[39] const({case}) B_EQ B_ANDAND Global.Byte[190] B_NOT B_ANDAND B_EXPR_END}})
JMP_IFNOT(L5)
SET({{Map.Byte[24] const(100) B_LET B_EXPR_END}})
RET()
L5:
SET({{Map.Byte[24] const(100) B_EQ Global.Byte[190] B_NOT B_ANDAND B_EXPR_END}})
JMP_IFNOT(L9)
SET({{Map.Byte[39] const({case}) B_LET B_EXPR_END}})
RunScriptAsync(6, 1, 11)
L9:
RET()
"""


# THE RIDER LAW (2026-12-16): every vehicle attaches the party anchor to itself, and the world engine puts an attached
# actor AT its parent's origin every frame (it ignores the bone: geo.geoAttachInWorld, WMActor.LateUpdateFunction).
# Whether the party SHOWS there is the anchor's own object flag, set by script: bit 1 shows the model. The game's boat
# and airships hide it (14) -- WORLD03's anchor loop does it every frame in mode 7 -- and the chocobo never does (5:
# Zidane rides, on his own _CHO clips). None of the states this boat goes in hides the anchor in mode 7 but 9009 (which
# does it for its own empty slot 6), so the boat hides it itself: once as it attaches, then every frame aboard (a world
# loaded aboard runs the anchor's Init, which shows it). Landing shows it again (SNAP_TEXT), and so does the anchor's
# on-foot loop. Before this, Zidane's hair stood on Kestrel's cabin roof (run c44-rider-pre, the harness's stills).
HIDE_TEXT = """SetObjectFlags(14)
RET()
"""


# the anchor lands at the ENGINE's getoff point: SYSVAR[195..197] = w_frameScriptParam, as stock's landing func reads
# them (WORLD03 entry 12 tag 22 stages them through Map[49/47/52]; nothing writes them in between). Stock keeps facing.
SNAP_TEXT = """MoveInstantXZY({B_SYSVAR[195] B_EXPR_END}, {B_SYSVAR[196] B_EXPR_END}, {B_SYSVAR[197] B_EXPR_END})
SetObjectFlags(5)
RET()
"""


def _asm(text: str) -> bytes:
    from ..eb.cmdasm import assemble_block, disassemble_block
    body = assemble_block(text)
    disassemble_block(body, 0, len(body))              # the bytes must read back end to end
    return body


def build_entry(funcs, etype: int = 2) -> bytes:
    """``[etype, fc] + (tag u16, fpos u16)* + code``, 4-byte padded as stock entries are (the stock boat's etype 2)."""
    fc = len(funcs)
    table, code, fpos = b"", b"", fc * 4
    for tag, body in funcs:
        table += struct.pack("<HH", tag, fpos)
        code += body
        fpos += len(body)
    out = bytes([etype, fc]) + table + code
    if len(out) % 4:
        out += bytes(4 - len(out) % 4)
    return out


def _gate_lines(uid: int, when) -> list:
    if when is None:
        return [f"InitObject({uid}, 0)"]
    return [f"SET({{Global.Bit[{int(when)}] B_EXPR_END}})", f"JMP_IFNOT({_GATE_LABEL})", f"InitObject({uid}, 0)",
            f"{_GATE_LABEL}:"]


def _main_init(data: bytes):
    from ..eb.cmdasm import assemble_block, disassemble_block
    from ..eb.model import EbScript
    s = EbScript(data)
    f0 = s.entry(0).func_by_tag(0)
    text = disassemble_block(s.data, f0.abs_start, f0.abs_end)
    if assemble_block(text) != s.data[f0.abs_start:f0.abs_end]:
        raise BoatRefused("this world script's Main_Init does not read back to its own bytes: the boat will not "
                          "rewrite it")
    lines = text.rstrip().splitlines()
    if lines[-1].strip() != "RET()":
        raise BoatRefused(f"this world script's Main_Init does not end in RET() ({lines[-1].strip()!r})")
    return lines


def _with_init(data: bytes, uid: int, when) -> bytes:
    from ..eb import edit as E
    from ..eb.cmdasm import assemble_block
    lines = _strip_init(_main_init(data), uid)
    lines[-1:-1] = _gate_lines(uid, when)
    return E.replace_function_body(data, 0, 0, assemble_block("\n".join(lines) + "\n"))


def _strip_init(lines: list, uid: int) -> list:
    """``lines`` without the boat's own lines (either form), where they sit just before the final RET. Read by
    pattern: a disassembly names its labels by byte offset, never as they were written."""
    t = [l.strip() for l in lines]
    if len(t) >= 5 and re.fullmatch(r"SET\(\{Global\.Bit\[\d+\] B_EXPR_END\}\)", t[-5]):
        j = re.fullmatch(r"JMP_IFNOT\((L\d+)\)", t[-4])
        if j and t[-3] == f"InitObject({uid}, 0)" and t[-2] == f"{j.group(1)}:":
            return lines[:-5] + lines[-1:]
    if len(t) >= 2 and t[-2] == f"InitObject({uid}, 0)":
        return lines[:-2] + lines[-1:]
    return list(lines)


def _without_init(data: bytes, uid: int) -> bytes:
    from ..eb import edit as E
    from ..eb.cmdasm import assemble_block
    lines = _main_init(data)
    out = _strip_init(lines, uid)
    if out == lines:
        return data
    return E.replace_function_body(data, 0, 0, assemble_block("\n".join(out) + "\n"))


def _drop_entry(data: bytes, slot: int) -> bytes:
    """Empty entry slot ``slot``: its body cut out, every later body's offset moved down, the slot record made like
    the script's other empty ones -- ``append_entry``'s exact inverse when the body is the file's last."""
    from ..eb.edit import ENTRY_SLOT_SIZE, ENTRY_TABLE_OFF
    b = bytearray(data)
    so = ENTRY_TABLE_OFF + slot * ENTRY_SLOT_SIZE
    off, size = struct.unpack_from("<HH", b, so)
    if size == 0:
        return bytes(b)
    start = ENTRY_TABLE_OFF + off
    for i in range(b[3]):
        si = ENTRY_TABLE_OFF + i * ENTRY_SLOT_SIZE
        o, sz = struct.unpack_from("<HH", b, si)
        if sz and o > off:
            struct.pack_into("<H", b, si, o - size)
    empty = bytes(ENTRY_SLOT_SIZE)                       # stock's empty slots all carry one record (an offset,
    for i in range(b[3]):                                # size 0): the emptied slot takes it back
        si = ENTRY_TABLE_OFF + i * ENTRY_SLOT_SIZE
        if i != slot and struct.unpack_from("<H", b, si + 2)[0] == 0:
            empty = bytes(b[si:si + ENTRY_SLOT_SIZE])
            break
    b[so:so + ENTRY_SLOT_SIZE] = empty
    del b[start:start + size]
    return bytes(b)


# ---------------------------------------------------------------------------------------------- reading a script


def _func_text(s, entry: int, tag: int):
    from ..eb.cmdasm import disassemble_block
    f = s.entry(entry).func_by_tag(tag)
    return None if f is None else disassemble_block(s.data, f.abs_start, f.abs_end)


def anchor_of(data: bytes):
    """The party's anchor entry (``SetObjectIndex(1)``) in a world script, or None."""
    return _index_entries(data).get(1)


def _index_entries(data: bytes) -> dict:
    from ..eb.model import EbScript
    s = EbScript(data)
    out = {}
    for e in s.entries:
        if e.empty or not e.funcs:
            continue
        t = _func_text(s, e.index, 0)
        m = re.search(r"SetObjectIndex\((\d+)\)", t or "")
        if m:
            out.setdefault(int(m.group(1)), e.index)
    return out


_STAMP_RE = re.compile(r"SET\(\{Global\.Byte\[%d\] const\((\d+)\) B_EQ" % STAMP_BYTE)


def ours(data: bytes):
    """The boat this kit put in a world script: ``{slot, anchor, at, case, stamp, when, model}``, or None (a stock
    boat is never ours: it reads no stamp)."""
    from ..eb.model import EbScript
    s = EbScript(data)
    uid = _index_entries(data).get(OBJECT_INDEX)
    if uid is None:
        return None
    init = _func_text(s, uid, 0) or ""
    m = _STAMP_RE.search(init)
    hull = re.search(r"SetModel\((\d+), 100\)", init)
    if not m or not hull:
        return None
    pos = re.search(r"MoveInstantXZY\(\{const4\((-?\d+)\) B_EXPR_END\}, \{const\(\d+\) B_EXPR_END\}, "
                    r"\{const4\((-?\d+)\) B_EXPR_END\}\)", init)
    sx, sz = (int(v) / 256.0 for v in pos.groups())
    anchor = int(re.search(r"AttachObject\((\d+), %d, 0\)" % uid, init).group(1))
    loop = _func_text(s, uid, 1) or ""
    case = int(re.search(r"Map\.Byte\[39\] const\((\d+)\) B_EQ", loop).group(1))
    when = None
    main = _func_text(s, 0, 0) or ""
    g = re.search(r"SET\(\{Global\.Bit\[(\d+)\] B_EXPR_END\}\)\s*JMP_IFNOT\(L\d+\)\s*InitObject\(%d, 0\)" % uid, main)
    if g:
        when = int(g.group(1))
    return {"slot": uid, "anchor": anchor, "at": (sx, sz), "case": case, "stamp": int(m.group(1)), "when": when,
            "model": int(hull.group(1))}


def state_of(name: str) -> int:
    return int(name[-2:])


def fit(name: str, data: bytes) -> tuple:
    """``(anchor, None)`` when world script ``name`` can carry the boat, else ``(None, why)``."""
    n = state_of(name)
    if n in CUTSCENE_STATES:
        return None, "a cutscene state (no free roaming)"
    idx = _index_entries(data)
    if 1 not in idx:
        return None, "its party anchor is not the usual one (no index-1 actor)"
    if OBJECT_INDEX in idx and ours(data) is None:
        return None, "the game's own boat is here (the engine drives one ship, index 8)"
    return idx[1], None


# ---------------------------------------------------------------------------------------------- the hull


def _model_file(folder_root: Path, model: int):
    """The loose FBX a folder holds for world model ``model`` (``Models/5/<id>/<id>.fbx``), or None."""
    from ..models.export import _RES
    for res in (Path(*_RES), Path("StreamingAssets", "assets", "resources")):
        f = folder_root / res / "Models" / "5" / str(model) / f"{model}.fbx"
        if f.is_file():
            return f
    return None


def _hull_why(folder_root: Path, model: int):
    """None when the folder's model ``model`` is a hull the boat can wear, else what is wrong with it, in words."""
    f = _model_file(folder_root, model)
    if f is None:
        return f"its file is missing: the folder registers model {model} but holds no Models/5/{model}/{model}.fbx"
    try:
        bones = set(_BONE_RE.findall(f.read_text(encoding="ascii", errors="replace")))
    except OSError as e:
        return f"its file cannot be read ({e})"
    if bones != NARCISS_BONES:
        return (f"its skeleton is not the Narciss's ({len(bones)} bones; the Narciss has {len(NARCISS_BONES)}): the "
                "boat's clips move the hull by bone name, so it would not sail right. Mint it from GEO_SUB_W0_008")
    return None


def hulls(*, game=None) -> list:
    """The hulls the boat can wear, the game's own first: ``[{id, name, folder, why}]`` -- the Narciss, then every world
    model (``GEO_SUB_*``, id 6000 up) a folder the game loads registers with a ``3DModel`` line, in the folders' order
    (the first registration of an id is the one the game reads). ``why`` is None for a hull the boat can wear, else
    what is wrong with it in words."""
    from ..models.deployed import parse_mint_directives
    from .landmark import stack
    out = [{"id": HULL, "name": HULL_NAME, "folder": None, "why": None}]
    try:
        root = config.find_game_path(game)
    except config.ConfigError:
        return out
    seen = {HULL}
    for folder in stack(game):
        fr = root / folder
        for mid, name in sorted(parse_mint_directives(fr).items()):
            if mid in seen or mid < MINT_FLOOR or not name.upper().startswith("GEO_SUB_"):
                continue
            seen.add(mid)
            out.append({"id": mid, "name": name, "folder": folder, "why": _hull_why(fr, mid)})
    return out


def stock_engine(game=None) -> bool:
    """True only when the install's engine is KNOWN to be stock Memoria: installed, its version resource readable, and
    neither a Dream World IX stamp nor the fork-gate code in it (:func:`memoria.engine_report`). Unknown is not stock."""
    try:
        from .. import memoria
        r = memoria.engine_report(config.find_game_path(game))
    except Exception:                                       # noqa: BLE001 - the engine read is advisory
        return False
    return bool(r.get("memoria_installed")) and r.get("product_version") is not None and r.get("dwix_evidence") is None


def hull_check(model, *, game=None, current: bool = False) -> int:
    """``model`` as a hull the boat can wear (an int), or :class:`BoatRefused` in words. ``current``: the model is the
    boat's own (none was asked for), so a refusal says how to put the Narciss back."""
    try:
        model = int(model)
    except (TypeError, ValueError):
        raise BoatRefused(f"--model {model!r}: a hull is a model id (321, the Narciss, or a minted one, 6000 up)")
    if model == HULL:
        return model
    back = " (the boat's hull now; --model 321 puts the Narciss back)" if current else ""
    if model < MINT_FLOOR:
        from .. import catalog
        m = catalog.model(model)
        what = f"the game's own {m.name}" if m else "a real model id"
        raise BoatRefused(f"model {model} is {what}, not a hull{back}: the boat wears the Narciss (321) or a model "
                          "minted from it (model-mint GEO_SUB_W0_008 --id 6000 up)")
    row = next((h for h in hulls(game=game) if h["id"] == model), None)
    if row is None:
        raise BoatRefused(f"no folder the game loads registers model {model}{back}: mint it first (model-mint "
                          f"GEO_SUB_W0_008 --id {model} --deploy FOLDER) and relaunch, the game reads the line at "
                          "launch")
    if row["why"]:
        raise BoatRefused(f"model {model} ({row['name']}, in {row['folder']}){back}: {row['why']}")
    if stock_engine(game):
        raise BoatRefused(f"model {model} is a minted hull and this install runs stock Memoria{back}: its world "
                          "constructor finds the boat by the Narciss's own name, and a minted hull black-screens the "
                          "world. It needs the Dream World IX engine (patch s51)")
    return model


# ---------------------------------------------------------------------------------------------- the water


def water_at(at, *, disc: int = 1, game=None, stack=None) -> dict:
    """What a hull at ``at`` floats on, and the nearest ground a party on foot can stand on, as the game reads the
    world through its whole folder stack (``stack`` = folder roots, the test seam): ``{topograph, part, floats,
    land, land_at}``."""
    import math
    from . import frames as F
    from . import mesh as M
    from . import placement as P
    from . import render as R
    if stack is None:
        stack = R.game_stack(config.find_game_path(game))
    cache = {}

    def meshlist(bx, by):
        if (bx, by) not in cache:
            site = R.RenderSite(cells=((bx, by),), disc=disc, game=config.find_game_path(game), stack=stack)
            meshes = R.cell_meshes(site, bx, by, stock=True)
            cache[(bx, by)] = P.build_meshlist(dict(meshes)) if meshes else None
        return cache[(bx, by)]

    def read(wx, wz, *, sky):
        wx, wz = F.wrap_world_xz(wx, wz)
        bx, by = F.world_to_block(wx, wz)
        if not 0 <= by < M.GRID_ROWS:
            return None
        ml = meshlist(bx, by)
        if ml is None:                                   # a block with no meshes: the shared open-sea prefab
            return "MISS-SEA", 57
        lx, lz = F.world_to_block_local(wx, wz, bx, by)
        _y, part, _idall, topo = P.place(ml, lx, lz, HULL_Y if not sky else 0.0, sky=sky)
        if part == "MISS":
            return "MISS", None
        return part, topo

    x, z = at
    hit = read(x, z, sky=False)
    part, topo = hit if hit else ("off the map", None)
    land = land_at = None
    for r in [2.0 * k for k in range(1, int(LAND_REACH / 2) + 1)]:
        for a in range(0, 360, 10):
            px, pz = x + r * math.cos(math.radians(a)), z + r * math.sin(math.radians(a))
            got = read(px, pz, sky=True)
            if got and got[1] in P.WALK_OK:
                land, land_at = r, (round(px, 2), round(pz, 2))
                break
        if land is not None:
            break
    return {"topograph": topo, "part": part, "floats": topo in BOAT_SET, "land": land, "land_at": land_at}


# ---------------------------------------------------------------------------------------------- plan / place


def _dispatchers(mod_folder, game) -> dict:
    """``{name: {lang: (bytes, from_folder)}}``: the folder's own dispatcher per language where it has one, else
    the game's."""
    from .entrance import load_all_dispatchers
    root = config.find_mod_root(config.find_game_path(game), mod_folder) / _EB_WORLD
    out = {}
    for name, by_lang in load_all_dispatchers(game).items():
        row = {}
        for lang in LANGS:
            p = root / lang / f"{name.upper()}.eb.bytes"
            row[lang] = (p.read_bytes(), True) if p.is_file() else (by_lang.get(lang, by_lang["us"]), False)
        out[name] = row
    return out


def deployed(mod_folder: str, *, game=None) -> dict | None:
    """The folder's boat, read back out of its own dispatchers: ``{at, case, name, stamp, when, states}``, or None."""
    found, states = None, []
    for name, row in sorted(_dispatchers(mod_folder, game).items()):
        data, mine = row["us"]
        if not mine:
            continue
        o = ours(data)
        if o is not None:
            found = found or o
            states.append(9000 + state_of(name))
    if found is None:
        return None
    from .landmark import name_table
    names = name_table(mod_folder, game)
    found = dict(found, states=states, name=names[found["case"]] if found["case"] < len(names) else None)
    return found


def plan(at, *, mod_folder: str, name: str = "Boat", when=None, model=None, game=None, stack=None) -> dict:
    """Everything :func:`place` would do, or :class:`BoatRefused` in words: the water at ``at`` on both trees, the
    states that take the boat, the nameplate case, the stamp, the hull (``model``; None keeps the boat's own, the
    Narciss for a new boat)."""
    from .landmark import _owner_conflict, deployed as landmarks, free_case, name_table
    x, z = float(at[0]), float(at[1])
    name = (name or "").strip()
    if not name:
        raise BoatRefused("a boat needs a name: it is what its nameplate says when you walk up to it")
    if when is not None and not 0 <= int(when) < 2048 * 8:
        raise BoatRefused(f"--when {when}: a story flag is a gEventGlobal bit, 0-{2048 * 8 - 1}")
    have = deployed(mod_folder, game=game)
    if model is None:
        hull = hull_check((have or {}).get("model", HULL), game=game, current=True)
    else:
        hull = hull_check(model, game=game)
    others = _owner_conflict(mod_folder, game)
    if others:
        raise BoatRefused("another folder of the stack already holds the world's scripts or its name table ("
                          + ", ".join(f for f, *_ in others) + "): the game reads only the first, so a boat "
                          "written here would vanish or erase that folder's places. Put the boat in that folder.")
    water = {d: water_at((x, z), disc=d, game=game, stack=stack) for d in (1, 4)}
    w1 = water[1]
    if not w1["floats"]:
        raise BoatRefused(f"({x:g}, {z:g}) is not water a boat floats on: the hull reads topograph "
                          f"{w1['topograph']} ({w1['part']}); the Narciss sails on shore water, shallows and the "
                          f"deep sea (53, 54, 57)")
    if w1["land"] is None:
        raise BoatRefused(f"no ground a party on foot can stand on lies within {LAND_REACH:g} units of "
                          f"({x:g}, {z:g}): nobody could walk up to the boat to board it. Put it by a shore.")
    d4 = water[4]["floats"] and water[4]["land"] is not None
    disps = _dispatchers(mod_folder, game)
    names = name_table(mod_folder, game)
    taken = {d["case"] for d in landmarks(mod_folder, game=game) if d.get("case")}
    if have is not None:
        taken.discard(have["case"])
    case, reused = free_case(names, name, taken=taken)
    if reused and case in taken:
        raise BoatRefused(f"a landmark is already called {name!r} (nameplate case {case}): the boat and the place "
                          "would share one plate. Give the boat its own name.")
    if have is not None and names and have["case"] < len(names) and names[have["case"]].strip() != name:
        case, reused = have["case"], False                # the boat keeps its case; the name is what changes
    states, skipped = [], []
    for nm, row in sorted(disps.items()):
        data, _mine = row["us"]
        anchor, why = fit(nm, data)
        if why is None and state_of(nm) in DISC4_STATES and not d4:
            why = "disc 4's ground there is not a boat's water by a shore"
        if why is not None:
            skipped.append({"state": 9000 + state_of(nm), "why": why})
            continue
        o = ours(data)
        from ..eb.model import EbScript
        states.append({"state": 9000 + state_of(nm), "name": nm, "anchor": anchor,
                       "slot": o["slot"] if o else EbScript(data).first_free_slot(),
                       "mode": "replace" if o else "add"})
    return {"at": (x, z), "name": name, "case": case, "reused": reused, "stamp": stamp(x, z), "when": when,
            "water": water, "disc4": d4, "states": states, "skipped": skipped, "had": have, "model": hull,
            "moved": bool(have and (abs(have["at"][0] - x) > 0.01 or abs(have["at"][1] - z) > 0.01)),
            "rehulled": bool(have and have.get("model", HULL) != hull)}


def _patch(data: bytes, *, slot: int, anchor: int, at, case: int, gen: int, when, model: int = HULL) -> bytes:
    from ..eb import edit as E
    from ..eb.model import EbScript
    init, loop = _asm(init_text(slot, anchor, at, case, gen, model)), _asm(loop_text(slot, anchor, case, gen))
    s = EbScript(data)
    o = ours(data)
    if o is not None and o["slot"] != slot:
        raise BoatRefused(f"this script's boat sits in slot {o['slot']}, not {slot}")
    if o is not None:                                    # a re-run rebuilds the whole entry (stock-padded) at the end
        data = _drop_entry(data, slot)
    data = E.append_entry(data, slot, build_entry([(0, init), (1, loop)]))
    relay = _asm(relay_text(case))
    s = EbScript(data)
    if s.entry(0).func_by_tag(RELAY_TAG) is None:
        data = E.add_function(data, 0, RELAY_TAG, relay)
    else:
        data = E.replace_function_body(data, 0, RELAY_TAG, relay)
    for tag, text in ((SNAP_TAG, SNAP_TEXT), (HIDE_TAG, HIDE_TEXT)):
        body = _asm(text)
        s = EbScript(data)
        if s.entry(anchor).func_by_tag(tag) is None:
            data = E.add_function(data, anchor, tag, body)
        else:
            data = E.replace_function_body(data, anchor, tag, body)
    return _with_init(data, slot, when)


def _unpatch(data: bytes, *, slot: int, anchor: int) -> bytes:
    """``_patch``'s exact inverse: the Main_Init line, the anchor's functions, object 0's relay and the entry out. A
    boat written before the hide function (C44's first cut) has no tag 61 to take."""
    from ..eb import edit as E
    from ..eb.model import EbScript
    data = _without_init(data, slot)
    for entry, tag in ((anchor, SNAP_TAG), (anchor, HIDE_TAG), (0, RELAY_TAG)):
        if EbScript(data).entry(entry).func_by_tag(tag) is not None:
            data = E.remove_function(data, entry, tag)
    return _drop_entry(data, slot)


def place(at, *, mod_folder: str, name: str = "Boat", when=None, model=None, game=None, dry_run: bool = False,
          backup_dir=None, stack=None) -> dict:
    """Write the boat: every carrying state's dispatcher in every language, the name into the world's name table, the
    nameplate band where the case needs it. A re-run at the same point is the same boat (the same stamp: a save's
    parked place still holds), whatever hull it is given; another point moves it (the stamp changes: it starts from
    the new point)."""
    from . import navimap
    from .entrance import _timestamp, extend_nameplate_band
    p = plan(at, mod_folder=mod_folder, name=name, when=when, model=model, game=game, stack=stack)
    if not p["states"]:
        raise BoatRefused("no world state can carry the boat")
    out = dict(p, written=[], unchanged=[], backups=[], dry_run=dry_run)
    if p["case"] > 64:
        out["nameplate_band"] = extend_nameplate_band(mod_folder, game=game, dry_run=dry_run, backup_dir=backup_dir)
    disps = _dispatchers(mod_folder, game)                 # re-read: the band may have just rewritten them
    root = config.find_mod_root(config.find_game_path(game), mod_folder) / _EB_WORLD
    bkdir = Path(backup_dir) if backup_dir else Path.cwd() / "backups" / "world-boat"
    for st in p["states"]:
        nm = st["name"]
        new = {}
        for lang in LANGS:
            data, _mine = disps[nm][lang]
            anchor, why = fit(nm, data)
            if why is not None:
                raise BoatRefused(f"{nm} ({lang}): {why}")
            o = ours(data)
            from ..eb.model import EbScript
            slot = o["slot"] if o else EbScript(data).first_free_slot()
            new[lang] = _patch(data, slot=slot, anchor=anchor, at=p["at"], case=p["case"], gen=p["stamp"],
                               when=when, model=p["model"])
        if all(new[l] == disps[nm][l][0] for l in LANGS):
            out["unchanged"].append(nm)
            continue
        out["written"].append(nm)
        if dry_run:
            continue
        us = root / "us" / f"{nm.upper()}.eb.bytes"
        if us.is_file():
            bkdir.mkdir(parents=True, exist_ok=True)
            bk = bkdir / f"{nm.upper()}.us.{_timestamp()}.eb.bytes"
            shutil.copy2(us, bk)
            out["backups"].append(str(bk))
        for lang in LANGS:
            f = root / lang / f"{nm.upper()}.eb.bytes"
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(new[lang])
    if not dry_run:
        out["name_text_files"] = [str(f) for f in navimap.deploy_marker_renames(
            [{"locid": p["case"] - 1, "to": p["name"]}], mod_folder=mod_folder, game=game)]
        if p["had"] and p["had"]["case"] != p["case"]:
            from .landmark import _free_name
            _free_name(mod_folder, p["had"]["case"], game=game)
    return out


def remove(*, mod_folder: str, game=None, dry_run: bool = False, backup_dir=None) -> dict:
    """Take the folder's boat back out of every dispatcher and language (entry, landing function, Main_Init line), give
    its name slot back, and delete a dispatcher left exactly as the game ships it."""
    from .entrance import _timestamp, load_all_dispatchers
    from .landmark import _free_name
    have = deployed(mod_folder, game=game)
    if have is None:
        raise BoatRefused(f"{mod_folder} has no boat of its own to take out")
    stock = load_all_dispatchers(game)
    root = config.find_mod_root(config.find_game_path(game), mod_folder) / _EB_WORLD
    bkdir = Path(backup_dir) if backup_dir else Path.cwd() / "backups" / "world-boat"
    out = {"had": have, "written": [], "deleted": [], "backups": [], "dry_run": dry_run}
    for nm, row in sorted(_dispatchers(mod_folder, game).items()):
        if not row["us"][1] or ours(row["us"][0]) is None:
            continue
        new = {}
        for lang in LANGS:
            data, mine = row[lang]
            o = ours(data) if mine else None
            if o is None:
                new[lang] = data
                continue
            new[lang] = _unpatch(data, slot=o["slot"], anchor=o["anchor"])
        gone = all(new[l] == stock[nm].get(l, stock[nm]["us"]) for l in LANGS)
        (out["deleted"] if gone else out["written"]).append(nm)
        if dry_run:
            continue
        us = root / "us" / f"{nm.upper()}.eb.bytes"
        bkdir.mkdir(parents=True, exist_ok=True)
        bk = bkdir / f"{nm.upper()}.us.{_timestamp()}.eb.bytes"
        shutil.copy2(us, bk)
        out["backups"].append(str(bk))
        for lang in LANGS:
            f = root / lang / f"{nm.upper()}.eb.bytes"
            if gone:
                f.unlink(missing_ok=True)
            elif row[lang][1] or new[lang] != stock[nm].get(lang, stock[nm]["us"]):
                f.write_bytes(new[lang])
    if not dry_run:
        out["name_freed"] = [str(f) for f in _free_name(mod_folder, have["case"], game=game)]
    return out
