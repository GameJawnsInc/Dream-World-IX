"""Read FF9 WORLD-MAP block meshes out of the install's p0data, OFFLINE -- the Path-C (geometry-edit) foundation.

The overworld's per-block TERRAIN mesh is the authoritative source for RENDER **and** COLLISION/height **and**
the per-tile world-map/event id: Memoria's ``w_nwpHit`` (ff9.cs:7141) does NOT parse the legacy ``model_hm.nwp``
PSX packs -- it raycasts this Unity mesh (``WMBlock.Raycast`` -> ``WMPhysics.Raycast``) and reads the hit
triangle's id from ``tangent.x`` (``mapid = (Int32)tangents[triangles[t*3]].x``, WMBlock.cs:231). That id feeds
``m_GetIDEvent`` -> the world ``.eb`` -> ``Field()``. So extracting (and later editing) this mesh is how Path C
reshapes terrain and re-points which (forked) place a world tile reaches.

Mesh location (container, lower-cased): ``assets/resources/worldmap/disc{D}/0_1/r{Y}/block[{X}][{Y}] terrain``.
``0_1`` is the LOD that becomes the Form-1 walkmesh (``0_2`` is a far LOD). The mesh is FLAT/unindexed -- vertex
count == index count == 3*triangleCount -- so triangle ``t``'s corners are the index-buffer entries ``3t,3t+1,3t+2``
and its id is ``int(tangent.x)`` of the first corner.

Read-only on the install (everything is written to the caller's out dir). Reuses the field/battle UnityPy bundle
cache + the packed Unity-5 ``m_VertexData`` decode approach (cf. :func:`ff9mapkit.battle.extract._decode_mesh`).
"""
from __future__ import annotations

import json
import os
import struct
import zlib
from collections import Counter, OrderedDict
from dataclasses import dataclass, field as _dcfield, replace as _dc_replace
from pathlib import Path

from .. import config

# Unity-5 vertex channel indices used by these meshes.
CH_POS, CH_NRM, CH_UV, CH_TAN = 0, 1, 3, 7
_WM_BUNDLE_HINT = ".ff9mapkit-worldmap-bundle.json"

# World-map block grid frame (verified in Memoria WMWorld.cs:454-458 + the GetAbsolutePositionOf variants, and
# corroborated empirically -- every disc-1 block's local verts span x[0,64] z[-64,0], only Y differs per block):
# a block is 64x64 Unity units; its LOCAL verts are translated to world by the engine, worldVert = block_world_origin
# + localVert, with Z NEGATED (grid row y advances toward -Z). This is THE frame for cross-block (seam-continuous)
# geometry edits -- a deform must be evaluated in world XZ so coincident seam verts get the identical delta.
BLOCK_SIZE = 64


def block_world_origin(x: int, y: int) -> tuple:
    """The ``(worldX, worldZ)`` origin the engine translates block ``[x][y]``'s LOCAL verts by:
    ``worldVert = (x*64 + localX, localY, -y*64 + localZ)``. Z is negated. (Memoria ``WMWorld.cs``:
    ``transform.position.x = x*64``, ``.z = -y*64``; the mesh copy sits at ``localPosition = 0``.)"""
    return (x * BLOCK_SIZE, -y * BLOCK_SIZE)


def footprint_nearest_dist(x: int, y: int, cx: float, cz: float) -> float:
    """World-XZ distance from point ``(cx, cz)`` to the NEAREST point of block ``[x][y]``'s 64x64 world footprint
    (``x*64..x*64+64`` by ``-y*64-64..-y*64``); 0 if the point is inside. The crack-free deploy test: a reshape of
    radius ``r`` about ``(cx, cz)`` touches block ``[x][y]`` iff this <= ``r`` -- and any block it does NOT touch has
    its whole footprint (incl. shared edges) beyond ``r``, so those seams stay at zero delta on both sides."""
    fx0, fx1 = x * BLOCK_SIZE, x * BLOCK_SIZE + BLOCK_SIZE
    fz1, fz0 = -y * BLOCK_SIZE, -y * BLOCK_SIZE - BLOCK_SIZE
    ddx = max(fx0 - cx, 0.0, cx - fx1)
    ddz = max(fz0 - cz, 0.0, cz - fz1)
    return (ddx * ddx + ddz * ddz) ** 0.5


def blocks_touched(cx: float, cz: float, radius: float, blocks) -> list:
    """The subset of existing ``blocks`` (``(x, y)`` pairs, e.g. from :func:`list_blocks`) whose world footprint comes
    within ``radius`` of ``(cx, cz)`` -- the exact, crack-free set to redeploy for a radius-``radius`` reshape,
    IN THE GRID INTERIOR ONLY. THE SEAM EXCEPTION (audit rec 12): footprints are unwrapped, so within ``radius``
    of the world seam (x=0/1536 or z=0/-1280) the toroidal neighbour across the seam is NOT in this set -- a
    cross-seam edit must handle the far side itself (``terrain.reshape`` reports the drop as ``off_grid``)."""
    return sorted((x, y) for (x, y) in blocks if footprint_nearest_dist(x, y, cx, cz) <= radius)


def decode_id(idall: int) -> dict:
    """Unpack a per-triangle ``tangent.x`` value (the engine's ``IDALL``) into its bit-fields, mirroring
    ff9.cs ``m_GetIDEvent``/``m_GetIDArea``/``m_GetIDTopograph``:

      * ``event``     (bits 14-15) -- 0 = plain terrain; 1-3 = a PLACE/field ENTRANCE tile (fires the world
        ``.eb`` via ``m_GetIDEvent`` -> ``WorldEvent``; the event id is packed into the cell tag, so it must
        match the dispatcher trigger's tag low bits).
      * ``area``      (bits 8-13)  -- a REGIONAL tag (0-63) shared across whole neighbourhoods; NOT read by
        entrance dispatch (``WorldEvent`` packs the walked CELL, not these bits -- see ``world/locate.py``), but
        read by the encounter zone, camera place, area-12 lock, spawn weather, location labels and beach search
        (:func:`ff9mapkit.world.mesh.area_effects`).
      * ``topograph`` (bits 2-7)   -- terrain type (0-63): drives encounters / movement / footstep sfx.
      * ``flags``     (bits 0-1).
    """
    return {"event": (idall & 0xC000) >> 14, "area": (idall & 0x3F00) >> 8,
            "topograph": (idall & 0xFC) >> 2, "flags": idall & 3}


def encode_id(event: int = 0, area: int = 0, topograph: int = 0, flags: int = 0) -> int:
    """Pack ``{event, area, topograph, flags}`` back into an IDALL (the inverse of :func:`decode_id`) -- the
    per-triangle ``tangent.x`` value. ``event`` 0=plain land, 1-3=fires the cell's dispatcher trigger (the id is
    part of the matched tag); ``area`` 0-63 = the regional tag (NOT the dispatch case -- the destination
    comes from the world ``.eb`` object-0 trigger GetIP-keyed to the CELL -- but not cosmetic: see
    :func:`ff9mapkit.world.mesh.area_effects`); ``topograph`` 0-63 = terrain type
    (movement/encounters). Used to arm/disarm a tile's trigger bits or retype terrain (``world-retarget``)."""
    return ((event & 3) << 14) | ((area & 0x3F) << 8) | ((topograph & 0x3F) << 2) | (flags & 3)


def _unitypy():
    from ..extract import _unitypy as _u           # reuse the field extractor's lazy import + error message
    return _u()


_CLASS_ID_MESH = None


def _class_id_mesh():
    """Lazily-cached ``UnityPy.enums.ClassIDType.Mesh`` member. ``o.type`` (every object in ``env.objects``)
    is already a genuine ``ClassIDType`` (UnityPy ``ObjectReader.type``), so comparing it directly against
    this member -- instead of stringifying via ``o.type.name`` -- selects the identical object set (the
    enum's ``.name`` IS the literal string ``"Mesh"`` by construction) while skipping the ``DynamicClassAttribute``
    descriptor dispatch that dominated read_block's hot-loop profile. Import stays lazy (not at module top)
    to match :func:`_unitypy`'s deferred-install-error contract."""
    global _CLASS_ID_MESH
    if _CLASS_ID_MESH is None:
        from UnityPy.enums import ClassIDType      # noqa: PLC0415
        _CLASS_ID_MESH = ClassIDType.Mesh
    return _CLASS_ID_MESH


def _streaming_assets(game=None) -> Path:
    return config.find_game_path(game) / "StreamingAssets"


def _bundles(game=None):
    from ..extract import _bundles as _b
    return _b(game)


def _load_env(path):
    from ..extract import _load_env as _l           # bounded-LRU cache of static base-game bundles
    return _l(path)


#: per-process memo of ``_worldmap_env`` outcomes, keyed (StreamingAssets path, disc) -- POSITIVE and
#: NEGATIVE. The hint file below caches only WINNERS, so a disc with no bundle (a synthetic namespace,
#: e.g. 9) used to trigger the full ~50-bundle rescan on EVERY call: profiled at 97% of a coast-nav
#: stamp's runtime (928 UnityPy loads for one cell). A miss is now paid once per process.
_WM_ENV_MEMO: dict = {}


def _worldmap_env(disc: int = 1, game=None):
    """The loaded p0data bundle that holds the worldmap terrain meshes for ``disc``. Caches the winning bundle
    basename next to StreamingAssets so we don't rescan ~50 bundles every call (p0data3 first -- where they live).
    A disc with NO winning bundle is memoized too (see ``_WM_ENV_MEMO``) and re-raises without rescanning. A root
    with no bundle at all (a draft's parent: every world-* job into a draft attempts its disc-4 mirror there)
    refuses so without importing UnityPy, about 1 s of each such job (PERF.md 5).

    THE STOCK CACHE (S1): when the hint's bundle is in the disk cache (:func:`_stock_view`), the answer is a
    :class:`_StockView` of it -- its container keys and its meshes' decoder inputs -- and UnityPy is never imported;
    otherwise everything below runs as before, and a bundle it finds is written to the cache (:func:`_stock_prime`)."""
    sa = _streaming_assets(game)
    memo_key = (str(sa), int(disc))
    if memo_key in _WM_ENV_MEMO:
        env, err = _WM_ENV_MEMO[memo_key]
        if err is not None:
            raise ValueError(err)
        if not isinstance(env, _StockView) or _stock_usable():
            return env
        # a view memoized before a collaborator was patched or the cache turned off: the bundle itself, below
    needle = f"worldmap/disc{disc}/0_1/"
    missing = (f"no worldmap terrain meshes (container {needle!r}) found in StreamingAssets/p0data*.bin "
               f"-- is this a full FF9 install?")
    try:                                             # (a listing, not a glob: a path holding '[...]' is no set)
        has = any(n.startswith("p0data") and n.endswith(".bin") for n in os.listdir(sa))
    except OSError:
        has = False
    if not has:
        _WM_ENV_MEMO[memo_key] = (None, missing)
        raise ValueError(missing)
    hint = sa / _WM_BUNDLE_HINT

    def _has(env) -> bool:
        return any(needle in (k or "").lower() and "terrain" in (k or "").lower() for k in env.container)

    view = _stock_view(sa, hint, disc, _has)         # None: the bundle itself, exactly as before
    if view is not None:
        _WM_ENV_MEMO[memo_key] = (view, None)
        return view
    _unitypy()                                       # surface the install/UnityPy error early

    if hint.is_file():
        try:
            bn = json.loads(hint.read_text(encoding="utf-8")).get(str(disc))
            if bn and (sa / bn).is_file():
                env = _load_env(str(sa / bn))
                if _has(env):
                    _WM_ENV_MEMO[memo_key] = (env, None)
                    _stock_prime(sa, sa / bn, env)
                    return env
        except (OSError, ValueError, KeyError):
            pass
    ordered = sorted(_bundles(game), key=lambda p: (0 if "p0data3." in Path(p).name else 1, p))
    for path in ordered:
        try:
            env = _load_env(path)
        except Exception:                            # noqa: BLE001 -- a non-bundle/odd file -> skip, keep scanning
            continue
        if _has(env):
            try:
                cur = json.loads(hint.read_text(encoding="utf-8")) if hint.is_file() else {}
                cur[str(disc)] = Path(path).name
                hint.write_text(json.dumps(cur), encoding="utf-8")
            except OSError:
                pass
            _WM_ENV_MEMO[memo_key] = (env, None)
            _stock_prime(sa, Path(path), env)
            return env
    _WM_ENV_MEMO[memo_key] = (None, missing)
    raise ValueError(missing)


@dataclass
class BlockMesh:
    """One decoded world block terrain mesh + everything needed to re-encode it losslessly (the edit foundation).

    ``chan_arrays`` holds EVERY non-empty vertex channel (``ci -> [[float, ...], ...]``); ``channels`` is its
    ``ci -> (byte_offset, dimension)`` layout within the interleaved ``stride``-byte vertex. ``flat_index`` is the
    raw index buffer; ``tris`` is it grouped into triangles. ``raw_vbuf``/``raw_ibuf`` are the original bytes."""
    name: str
    disc: int
    x: int
    y: int
    lod: str
    vcount: int
    stride: int
    channels: dict
    chan_arrays: dict
    flat_index: list
    tris: list
    raw_vbuf: bytes
    raw_ibuf: bytes
    use32: bool
    submeshes: list = _dcfield(default_factory=list)

    @property
    def verts(self):
        return self.chan_arrays.get(CH_POS)

    @property
    def normals(self):
        return self.chan_arrays.get(CH_NRM)

    @property
    def uvs(self):
        return self.chan_arrays.get(CH_UV)

    @property
    def tangents(self):
        return self.chan_arrays.get(CH_TAN)


class _UnityMesh:
    """The decoder's reads of one UnityPy Mesh object, one method per plain field, each made when
    :func:`_build_block_mesh` asks for it -- the same reads, in the same order, as the decoder made inline (so a
    mesh it refuses is refused at the same read, with nothing read past it)."""

    __slots__ = ("md", "vd")

    def __init__(self, mesh_pptr):
        self.md = mesh_pptr.read()
        self.vd = self.md.m_VertexData

    def vertex_bytes(self) -> bytes:
        return bytes(self.vd.m_DataSize)

    def vertex_count(self) -> int:
        return int(self.vd.m_VertexCount)

    def channel_layout(self) -> list:
        """``[(ci, offset, dimension)]`` for every channel with a dimension, in channel order (format 0 == float32)."""
        return [(ci, int(c.offset), int(c.dimension)) for ci, c in enumerate(self.vd.m_Channels) if c.dimension]

    def index_bytes(self) -> bytes:
        return bytes(self.md.m_IndexBuffer)

    def use32(self) -> bool:
        md = self.md
        return getattr(md, "m_IndexFormat", None) == 1 or getattr(md, "m_Use16BitIndices", 1) in (0, False)

    def submeshes(self) -> list:
        return [(int(s.firstByte), int(s.indexCount)) for s in self.md.m_SubMeshes]

    def name(self) -> str:
        return self.md.m_Name


def _decode_world_mesh(mesh_pptr, *, disc: int, x: int, y: int, lod: str) -> BlockMesh:
    """Decode one block mesh: a UnityPy Mesh pointer, or a :class:`_StockRef` the disk cache resolved (its stored
    fields, or the bundle's own object when it has none). Either way the BlockMesh comes out of
    :func:`_build_block_mesh`, so a hit and a miss build it with the same code."""
    src = mesh_pptr.source() if isinstance(mesh_pptr, _StockRef) else _UnityMesh(mesh_pptr)
    return _build_block_mesh(src, disc=disc, x=x, y=y, lod=lod)


def _build_block_mesh(src, *, disc: int, x: int, y: int, lod: str) -> BlockMesh:
    """The decoder proper, PURE: the BlockMesh from a mesh's plain fields (``src``: :class:`_UnityMesh` or a
    :class:`_StoredMesh`), its numpy path, NaN fallback and refusals unchanged."""
    raw = src.vertex_bytes()
    vcount = src.vertex_count()
    if not raw:
        raise ValueError(f"block[{x}][{y}] terrain: vertex data is streamed (m_DataSize empty) -- "
                         f"streamed-mesh decode not implemented yet")
    channels, stride = {}, 0
    for ci, off, dim in src.channel_layout():
        channels[ci] = (off, dim)                    # format 0 == float32
        stride = max(stride, off + dim * 4)
    if vcount * stride != len(raw):
        raise ValueError(f"block[{x}][{y}] vertex stride mismatch (v{vcount} * s{stride} != {len(raw)})")

    try:
        import numpy as np
    except ImportError:                              # numpy is optional for the kit: the per-vertex loop
        np = None
    f = None
    if np is not None and stride % 4 == 0 and all(off % 4 == 0 for off, _dim in channels.values()):
        # the buffer read whole: float32 -> Python float is the same widening struct.unpack('<f') does, bit for bit
        # (-0.0, inf, subnormals; every mesh of discs 1 and 4) -- the per-vertex loop was 1.2 s of the first 3D view
        # and 4.5 s for every mesh of a disc (PERF.md 5). A NaN goes through the loop: numpy quiets a signalling
        # one, which struct keeps (review of the perf commits, K4)
        f = np.frombuffer(raw, dtype="<f4").reshape(vcount, stride // 4)
        if np.isnan(f).any():
            f = None
    if f is not None:
        chan_arrays = {ci: f[:, off // 4: off // 4 + dim].tolist() for ci, (off, dim) in channels.items()}
    else:
        def rd(ci, vi):
            off, dim = channels[ci]
            return list(struct.unpack_from("<%df" % dim, raw, vi * stride + off))

        chan_arrays = {ci: [rd(ci, i) for i in range(vcount)] for ci in channels}

    ib = src.index_bytes()
    use32 = src.use32()
    ent = 4 if use32 else 2
    flat = list(struct.unpack("<%d%s" % (len(ib) // ent, "I" if use32 else "H"), ib))
    submeshes = src.submeshes()
    tris = [[flat[i], flat[i + 1], flat[i + 2]] for i in range(0, len(flat) - 2, 3)]
    return BlockMesh(name=src.name(), disc=disc, x=x, y=y, lod=lod, vcount=vcount, stride=stride,
                     channels=channels, chan_arrays=chan_arrays, flat_index=flat, tris=tris,
                     raw_vbuf=raw, raw_ibuf=ib, use32=use32, submeshes=submeshes)


# ---- THE STOCK CACHE (S1): the stock world on disk, so a World-tab job never imports UnityPy -------------------
# Every World-tab card's Check and Accept imported UnityPy (about 1.0 s, nearly all of it UnityPy.classes.generated
# executing) and opened p0data3.bin, only to read block meshes and the bundle's container keys
# (studies/overworld-editor/perf/bundle_census.py). Both are written once into ONE PACK per bundle, under
# provision.cache_dir()/worldstock/, and read back without UnityPy:
#
#   * the container keys in m_Container order, iterated as UnityPy's ContainerHelper iterates them (a SET of them,
#     so the order is the process's own string-hash order -- the same order the bundle gives in that process);
#   * the Mesh containers in _mesh_index order (lowercased, the first one kept), so _suffix_map resolves a block
#     part to the same container, or to none (read_block then raises the same "mesh not found");
#   * per Mesh container, the decoder's plain fields (name, vertex count, channel layout, the raw vertex and index
#     bytes, use32, submeshes), taken from the BlockMesh the decoder built -- so a container whose decode FAILS has
#     no entry and is decoded from the bundle, raising as it always did.
#
# A hit builds the BlockMesh with _build_block_mesh, the decoder's own code: same inputs, same BlockMesh. The pack is
# keyed on everything its values come from: the bundle (the StreamingAssets path, the hinted bundle, its size and
# mtime_ns), the CODE that wrote it (_STOCK_CODE: this module's and the field extractor's source, so a pull or an
# upgrade never reads an older code's pack -- _STOCK_FORMAT is the layout's version only), the Python and UnityPy's
# own __init__ file -- and its header records the files UnityPy's import resolved to (_stock_dep_names/_state: UnityPy
# and the distributions it requires), so a broken or changed dependency is the bundle's path again, which refuses as it
# always did ("extraction needs UnityPy"). Anything missing, changed, foreign or corrupt (every entry and the header
# carry a crc32) is a miss: the bundle itself, exactly as before, and the pack is written again. It is written whole,
# to a temp file then os.replace, so concurrent jobs can only ever race to write the same bytes; the temp file of a
# prime that was killed (TerminateProcess skips its `finally`) is removed by the next prime, or by the first process
# to open the pack once it is _STOCK_STALE_S old (_stock_sweep). A patched collaborator (the test suite's doubles) or
# FF9MAPKIT_NO_STOCK_CACHE=1 turns it off: the bundle, as before.
_STOCK_FORMAT = 1
_STOCK_MAGIC = b"FF9WSTK1"
_STOCK_TRAILER = struct.Struct("<QII8s")             # header offset, header length, header crc32, magic
_STOCK_OFF_ENV = "FF9MAPKIT_NO_STOCK_CACHE"
_STOCK_STALE_S = 600                                 # a temp pack untouched this long is no live prime's (one is ~1 s)


def _stock_cache_root() -> Path:
    """Where the stock packs live: ``provision.cache_dir()/worldstock`` (a checkout's gitignored
    ``.ff9mapkit-cache/``). The one seam a test pins (never ``$FF9MAPKIT_DATA``, which also moves the templates)."""
    from .. import provision
    return provision.cache_dir() / "worldstock"


def _stock_enabled() -> bool:
    return os.environ.get(_STOCK_OFF_ENV, "") in ("", "0")


#: the functions the cache stands in for or calls through: a test double on any of them means the bundle's own
#: path, so the double is what answers. This module's are compared with themselves as defined (the snapshot at its
#: end); the field extractor's bundle layer by being its own function of that name (a double, a lambda or a wrapper
#: from anywhere else is not), so no import order can let a double into the snapshot.
_STOCK_SEAMS = ("_worldmap_env", "_load_env", "_bundles", "_unitypy", "_streaming_assets", "_decode_world_mesh",
                "_build_block_mesh", "_find_block_part", "_mesh_index", "_suffix_index", "_suffix_map",
                "_block_memo", "_copy_blockmesh", "_class_id_mesh", "_UnityMesh")
_STOCK_FX_SEAMS = ("_load_env", "_unitypy", "_bundles", "_streaming_assets")
_STOCK_PRISTINE: dict = {}                           # name -> as defined; filled at the end of the module


def _stock_usable() -> bool:
    """The cache may answer: it is on, and nothing it stands in for has been replaced."""
    if not _stock_enabled() or not _STOCK_PRISTINE:
        return False
    g = globals()
    if any(g.get(n) is not f for n, f in _STOCK_PRISTINE.items()):
        return False
    import sys
    FX = sys.modules.get(__name__.rsplit(".", 2)[0] + ".extract")
    if FX is None:                                   # never imported, so never patched (and not imported for this)
        return True
    own = vars(FX)
    for n in _STOCK_FX_SEAMS:
        f = own.get(n)
        if (getattr(f, "__globals__", None) is not own or getattr(getattr(f, "__code__", None), "co_name", None) != n
                or hasattr(f, "__wrapped__")):
            return False
    return True


def _stock_code_digest() -> str | None:
    """sha1 of the source of the code a pack's values come from, read as this module is loaded: this module (the
    decoder's field reads, the ``_mesh_index`` order and first-kept rule, the entry layout) and the field extractor
    (``_load_env``: how the bundle becomes an env), found by its spec, never imported. Part of every pack's identity,
    so a pack another version of that code wrote is another pack -- a ``git pull`` or a kit upgrade cannot hand a
    warm pack's values to new code, and nobody has to remember to bump ``_STOCK_FORMAT``. ``None`` (unreadable)
    turns the cache off."""
    try:
        import hashlib
        import importlib.util
        fx = importlib.util.find_spec(__name__.rsplit(".", 2)[0] + ".extract")
        h = hashlib.sha1()
        for p in (__file__, fx.origin):
            b = Path(p).read_bytes()
            h.update(len(b).to_bytes(8, "little"))
            h.update(b)
        return h.hexdigest()
    except Exception:                                # noqa: BLE001 -- no digest, no cache
        return None


def _stock_identity(sa: Path, bundle_name) -> dict | None:
    """What a pack is keyed on, or ``None`` when there is nothing to key it on (no such bundle file, no UnityPy, no
    code digest -- the bundle's own path then answers, or refuses, as it always did)."""
    import importlib.util
    import stat as _stat
    import sys
    if _STOCK_CODE is None:
        return None
    bp = sa / bundle_name
    st = os.stat(bp)
    if not _stat.S_ISREG(st.st_mode):
        return None
    spec = importlib.util.find_spec("UnityPy")
    if spec is None or not spec.origin:
        return None
    ust = os.stat(spec.origin)
    return {"format": _STOCK_FORMAT, "code": _STOCK_CODE, "python": sys.version,
            "streaming_assets": str(sa), "bundle": str(bundle_name), "size": st.st_size, "mtime_ns": st.st_mtime_ns,
            "unitypy": [str(spec.origin), ust.st_size, ust.st_mtime_ns]}


def _stock_dep_names() -> list | None:
    """The top-level module names of UnityPy and of every distribution it requires, recursively (extras left out),
    from the installed metadata, that are imported in this process -- the priming one, which has imported UnityPy:
    what ``import UnityPy`` resolved. ``None`` when UnityPy has no metadata (then no pack is written)."""
    import importlib.metadata as md
    import re
    import sys
    seen, todo, names = set(), ["UnityPy"], set()
    while todo:
        req = todo.pop()
        key = re.sub(r"[-_.]+", "-", req).lower()
        if key in seen:
            continue
        seen.add(key)
        try:
            dist = md.distribution(req)
        except md.PackageNotFoundError:
            if key == "unitypy":
                return None
            continue                                 # not installed, so not what UnityPy's import loaded
        tops = (dist.read_text("top_level.txt") or "").split()
        if not tops:                                 # no top_level.txt: the RECORD's top-level entries
            for f in dist.files or ():
                head = f.parts[0] if f.parts else ""
                if not head or head == ".." or head == "__pycache__" or head.endswith((".dist-info", ".data")):
                    continue
                if len(f.parts) > 1:
                    tops.append(head)
                elif head.endswith((".py", ".pyd", ".so")):
                    tops.append(head.split(".")[0])
        names.update(t for t in tops if t.isidentifier())
        for r in dist.requires or ():
            spec_, _sep, marker = r.partition(";")
            if "extra" in marker:
                continue
            m = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", spec_)
            if m:
                todo.append(m.group(1))
    return sorted(n for n in names if n in sys.modules)


def _stock_dep_state(names) -> list:
    """``[[name, origin, size, mtime_ns]]``: the file each top-level module name resolves to now (``find_spec``: no
    import, so no UnityPy) and its stat -- what a pack's header records at its prime and a reader compares, so a
    dependency since removed, shadowed or reinstalled is a miss: the bundle's own path, which imports UnityPy and
    refuses (or answers) exactly as it always did."""
    import importlib.util
    out = []
    for n in names:
        spec = importlib.util.find_spec(n)
        origin = None if spec is None else spec.origin
        try:
            st = os.stat(origin)
            out.append([n, origin, st.st_size, st.st_mtime_ns])
        except (OSError, TypeError, ValueError):
            out.append([n, origin, None, None])
    return out


_STOCK_RACY_NS = 2_000_000_000                       # a file written this close before the import is not trusted


def _stock_loaded_matches(ident: dict, deps: list, bundle) -> bool:
    """THE LOADED CODE IS THE KEYED CODE (C37 review): a pack's key is read from the files on disk, its values come from
    the UnityPy and the bundle env THIS process loaded. They are the same only when this process's own ``_unitypy()``
    did the import after every file the key names was last written, ``sys.modules["UnityPy"]`` is the keyed file, and
    the bundle env was loaded from a file still of the keyed size and time. Otherwise -- a long-lived Workspace that
    loaded UnityPy before a reinstall or a bundle before a game update, or UnityPy imported elsewhere first -- no pack
    is written here; a later job writes it from what it loaded."""
    import sys
    from .. import extract as FX
    t0 = getattr(FX, "_UNITYPY_IMPORT_NS", None)
    if t0 is None:
        return False
    lim = t0 - _STOCK_RACY_NS
    for origin, _size, mtime in [ident["unitypy"]] + [d[1:] for d in deps]:
        if origin is None:                           # (no file behind it: nothing that could have changed)
            continue
        if mtime is None or mtime >= lim:
            return False
    mod = sys.modules.get("UnityPy")
    here = getattr(mod, "__file__", None)
    if not here or os.path.normcase(os.path.abspath(here)) != os.path.normcase(os.path.abspath(ident["unitypy"][0])):
        return False
    stamp = getattr(FX, "_STREAM_ENV_STAT", {}).get(os.path.abspath(str(bundle)))
    return stamp is not None and stamp == (ident["size"], ident["mtime_ns"])


def _stock_sweep(path: Path, *, any_age: bool) -> None:
    """Remove the temp packs killed primes left beside ``path``: a job terminated while it primes (the Workspace
    kills a superseded Check: TerminateProcess skips the prime's ``finally``) leaves ``<pack>.<pid>-<hex>.tmp``.
    ``any_age`` (right after this process wrote ``path``): every temp of THIS pack; else, and for other packs, only
    one untouched for ``_STOCK_STALE_S`` -- never a live prime's (each writes for about 1 s; and on Windows a temp
    still open cannot be removed). A live writer of this pack that loses its temp only fails its replace, silently:
    the pack it would have written, byte for byte, already stands. Best effort, silent."""
    import time
    try:
        now = time.time()
        with os.scandir(path.parent) as it:
            names = [e.name for e in it]
        for n in names:
            if not n.endswith(".tmp") or ".pack." not in n:
                continue
            p = path.parent / n
            try:
                if not (any_age and n.startswith(path.name + ".")):
                    if now - os.stat(p).st_mtime < _STOCK_STALE_S:     # (os.stat: a listing lags an open file's writes)
                        continue
                p.unlink()
            except OSError:
                pass
    except OSError:
        pass


_STOCK_KEEP = 2                                      # packs kept per install: this code's and the one before it


def _stock_prune(path: Path) -> None:
    """Keep the ``_STOCK_KEEP`` newest packs of ``path``'s install (``<install>-*.pack``, ``path`` among them) and
    remove the rest: each kit upgrade or edit of the decoder writes a new ~56 MB pack, and nothing else ever removes
    the superseded ones. Two, not one, so two kits sharing a cache (an installed tool beside a venv) do not rewrite
    each other's pack on every switch. A process still reading a removed pack gets a miss: the bundle, as before.
    Other installs' packs and every other file are left alone. Best effort, silent."""
    try:
        site = path.name.split("-", 1)[0] + "-"
        packs = []
        with os.scandir(path.parent) as it:
            for e in it:
                if e.name.startswith(site) and e.name.endswith(".pack") and e.is_file():
                    packs.append((e.stat().st_mtime_ns, e.name))
        keep = {path.name} | {n for _t, n in sorted(packs, reverse=True)[:_STOCK_KEEP]}
        for _t, n in packs:
            if n not in keep:
                try:
                    (path.parent / n).unlink()
                except OSError:
                    pass
    except OSError:
        pass


def _stock_pack_path(ident: dict) -> Path:
    """``<root>/<install>-<identity>.pack``: one pack per bundle identity, its name led by the install's own hash.
    A superseded pack (a game update, a new UnityPy or kit) stays until a newer one is written: the install keeps
    its ``_STOCK_KEEP`` newest (:func:`_stock_prune`)."""
    import hashlib
    site = hashlib.sha1(ident["streaming_assets"].encode("utf-8", "surrogatepass")).hexdigest()[:12]
    full = hashlib.sha1(json.dumps(ident, sort_keys=True).encode("utf-8", "surrogatepass")).hexdigest()[:16]
    return _stock_cache_root() / f"{site}-{full}.pack"


def _stock_open(path: Path, ident: dict):
    """The pack's header (``{"identity", "deps", "container", "meshes"}``) when ``path`` is a whole, uncorrupted
    pack for exactly ``ident`` whose recorded dependencies (:func:`_stock_dep_state`) still resolve to the same
    files; else ``None``."""
    try:
        with open(path, "rb") as f:
            if f.read(len(_STOCK_MAGIC)) != _STOCK_MAGIC:
                return None
            size = f.seek(0, 2)
            if size < len(_STOCK_MAGIC) + _STOCK_TRAILER.size:
                return None
            f.seek(size - _STOCK_TRAILER.size)
            hoff, hlen, hcrc, magic = _STOCK_TRAILER.unpack(f.read(_STOCK_TRAILER.size))
            if magic != _STOCK_MAGIC or hoff < len(_STOCK_MAGIC) or hoff + hlen != size - _STOCK_TRAILER.size:
                return None
            f.seek(hoff)
            hb = f.read(hlen)
        if len(hb) != hlen or zlib.crc32(hb) != hcrc:
            return None
        h = json.loads(hb)
        if not isinstance(h, dict) or h.get("identity") != ident:
            return None
        deps = h.get("deps")
        if not isinstance(deps, list) or not deps or not all(
                isinstance(d, list) and len(d) == 4 and type(d[0]) is str for d in deps):
            return None
        if _stock_dep_state([d[0] for d in deps]) != deps:
            return None
        keys, meshes = h.get("container"), h.get("meshes")
        if not isinstance(keys, list) or not all(k is None or type(k) is str for k in keys):
            return None
        if not isinstance(meshes, list) or not all(
                isinstance(m, list) and m and type(m[0]) is str and (
                    len(m) == 1 or (len(m) == 4 and all(type(v) is int and v >= 0 for v in m[1:])))
                for m in meshes):
            return None
        return h
    except Exception:                                # noqa: BLE001 -- an unreadable pack is a miss
        return None


def _stock_entry(bm: BlockMesh) -> bytes | None:
    """One Mesh container's entry: ``<u32 meta length><meta JSON><raw vertex bytes><raw index bytes>``, from the
    BlockMesh the decoder built -- or ``None`` when a field is not of the exact type the decoder makes (then the
    container stays on the bundle's path), so the JSON round trip gives back equal values."""
    chans = list(bm.channels.items())
    if not (type(bm.name) is str and type(bm.vcount) is int and type(bm.use32) is bool
            and type(bm.raw_vbuf) is bytes and type(bm.raw_ibuf) is bytes
            and all(type(ci) is int and type(v) is tuple and len(v) == 2 and all(type(n) is int for n in v)
                    for ci, v in chans)
            and type(bm.submeshes) is list
            and all(type(s) is tuple and len(s) == 2 and all(type(n) is int for n in s) for s in bm.submeshes)):
        return None
    meta = json.dumps({"name": bm.name, "vcount": bm.vcount, "layout": [[ci, off, dim] for ci, (off, dim) in chans],
                       "use32": bm.use32, "submeshes": [list(s) for s in bm.submeshes],
                       "nv": len(bm.raw_vbuf), "ni": len(bm.raw_ibuf)}, separators=(",", ":")).encode("ascii")
    return struct.pack("<I", len(meta)) + meta + bm.raw_vbuf + bm.raw_ibuf


class _StoredMesh:
    """A pack entry's plain fields, read back as :class:`_UnityMesh` reads them off the bundle (the same types:
    tuples where the decoder makes tuples)."""

    __slots__ = ("_name", "_vcount", "_layout", "_raw", "_ib", "_use32", "_subs")

    def __init__(self, name, vcount, layout, raw, ib, use32, subs):
        if not (type(name) is str and type(vcount) is int and type(use32) is bool
                and isinstance(layout, list) and all(isinstance(t, list) and len(t) == 3
                                                     and all(type(n) is int for n in t) for t in layout)
                and isinstance(subs, list) and all(isinstance(s, list) and len(s) == 2
                                                   and all(type(n) is int for n in s) for s in subs)):
            raise ValueError("a malformed stock-cache entry")
        self._name, self._vcount, self._raw, self._ib, self._use32 = name, vcount, raw, ib, use32
        self._layout = [tuple(t) for t in layout]
        self._subs = [tuple(s) for s in subs]

    def vertex_bytes(self) -> bytes:
        return self._raw

    def vertex_count(self) -> int:
        return self._vcount

    def channel_layout(self) -> list:
        return list(self._layout)

    def index_bytes(self) -> bytes:
        return self._ib

    def use32(self) -> bool:
        return self._use32

    def submeshes(self) -> list:
        return list(self._subs)

    def name(self) -> str:
        return self._name


def _stock_read_entry(path: Path, off: int, length: int, crc: int):
    """The :class:`_StoredMesh` at ``off`` in the pack, or ``None`` when it is short, fails its crc32 or does not
    parse (a corrupt entry: the caller decodes from the bundle and writes the pack again)."""
    try:
        with open(path, "rb") as f:
            f.seek(off)
            b = f.read(length)
        if len(b) != length or zlib.crc32(b) != crc:
            return None
        (mlen,) = struct.unpack_from("<I", b)
        meta = json.loads(b[4:4 + mlen])
        nv, ni = meta["nv"], meta["ni"]
        if type(nv) is not int or type(ni) is not int or 4 + mlen + nv + ni != length:
            return None
        return _StoredMesh(meta["name"], meta["vcount"], meta["layout"], b[4 + mlen:4 + mlen + nv],
                           b[4 + mlen + nv:], meta["use32"], meta["submeshes"])
    except Exception:                                # noqa: BLE001 -- an unreadable entry is a miss
        return None


class _StockContainer:
    """A pack's container keys, iterated exactly as UnityPy's ``ContainerHelper`` iterates ``env.container``:
    ``iter(list({key for key, _ in container}))`` -- a set built from the keys in m_Container order, so its order is
    this process's own string-hash order, the one the bundle gives in this process. Only iteration is offered:
    every caller of an env's container (the ``_has`` check, ``_real_parts``, ``list_*``, ``block_parts``) iterates
    it, and anything else fails loudly rather than answering from a partial stand-in."""

    __slots__ = ("_keys",)

    def __init__(self, keys: list):
        self._keys = keys

    def __iter__(self):
        return iter(list({key for key in self._keys}))


class _StockView:
    """What :func:`_worldmap_env` answers from a pack: ``.container`` (:class:`_StockContainer`) and, for
    :func:`read_block`, :meth:`find` (the container a block part resolves to) and :meth:`source` (its decoder
    inputs). One per pack, as ``_load_env`` keeps one env per bundle, so both discs share it as they share the env.
    A container with no entry, or a corrupt one, is decoded from the bundle itself (loaded on first need), and a
    corrupt pack is written again."""

    def __init__(self, path: Path, header: dict, sa: Path, bundle: Path):
        self.container = _StockContainer(header["container"])
        self._path, self._sa, self._bundle = path, sa, bundle
        self._meshes = header["meshes"]
        self._suffix = None
        self._env = None
        self._bad = False

    def __getattr__(self, name):
        """Only what the kit reads from an env is here. A probe that walks the bundle itself (``.objects``,
        ``_mesh_index``) is told how to get it, rather than handed a stand-in (``getattr(view, n, default)`` still
        gives its default)."""
        raise AttributeError(f"{type(self).__name__!r} object has no attribute {name!r} -- the stock cache answered "
                             f"_worldmap_env; set {_STOCK_OFF_ENV}=1 for the bundle itself")

    def find(self, target: str):
        if self._suffix is None:
            self._suffix = _suffix_map((m[0], m) for m in self._meshes)
        m = self._suffix.get(target)
        return None if m is None else _StockRef(self, m)

    def source(self, m):
        corrupt = False
        if len(m) == 4 and not self._bad:
            got = _stock_read_entry(self._path, m[1], m[2], m[3])
            if got is not None:
                return got
            self._bad = corrupt = True               # this process reads the bundle from here on
        if self._env is None:
            self._env = _load_env(str(self._bundle))
        o = _mesh_index(self._env)[m[0]]
        if corrupt:
            _stock_prime(self._sa, self._bundle, self._env, force=True)
        return _UnityMesh(o)


class _StockRef:
    """One Mesh container a :class:`_StockView` resolved: :func:`_decode_world_mesh` builds from :meth:`source`."""

    __slots__ = ("view", "entry")

    def __init__(self, view: _StockView, entry: list):
        self.view, self.entry = view, entry

    def source(self):
        return self.view.source(self.entry)


_STOCK_VIEWS: dict = {}                              # pack path -> _StockView


def _stock_view(sa: Path, hint: Path, disc: int, has):
    """The :class:`_StockView` of the bundle the hint names for ``disc``, when the cache may answer, its pack is
    whole and current, and ``has(view)`` (the caller's own terrain check) holds; else ``None`` -- and the caller
    takes the bundle's own path, which reads the same hint and loads that same bundle."""
    if not _stock_usable():
        return None
    try:
        bn = json.loads(hint.read_text(encoding="utf-8")).get(str(disc))
        if not bn:
            return None
        ident = _stock_identity(sa, bn)
        if ident is None:
            return None
        path = _stock_pack_path(ident)
        view = _STOCK_VIEWS.get(str(path))
        if view is None:
            header = _stock_open(path, ident)
            if header is None:
                return None
            view = _StockView(path, header, sa, sa / bn)
            _STOCK_VIEWS[str(path)] = view
            _stock_sweep(path, any_age=False)        # a killed prime's temp the next prime never came to remove
        return view if has(view) else None
    except Exception:                                # noqa: BLE001 -- the bundle's own path answers (or refuses)
        return None


def _stock_prime(sa: Path, bundle: Path, env, *, force: bool = False) -> None:
    """Write ``env``'s pack (best effort, silent: a cache never changes what a job prints or raises): every Mesh
    container in :func:`_mesh_index` order, each with the entry of the BlockMesh :func:`_decode_world_mesh` builds
    from it, or none when that decode raises; the header records what UnityPy's import resolved to
    (:func:`_stock_dep_state`). Skipped when the cache may not answer, or (unless ``force``) when the pack is
    already whole. Holds ``env_lock`` while it reads the env (about 1 s, once per bundle). A written pack sweeps
    the temp files killed primes of it left (:func:`_stock_sweep`)."""
    tmp = None
    try:
        if not _stock_usable():
            return
        ident = _stock_identity(sa, Path(bundle).name)
        if ident is None:
            return
        path = _stock_pack_path(ident)
        if not force and _stock_open(path, ident) is not None:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{path.name}.{os.getpid()}-{os.urandom(4).hex()}.tmp")
        from ..extract import env_lock
        with open(tmp, "wb") as f, env_lock:         # the temp file first: an unwritable cache costs no decode
            f.write(_STOCK_MAGIC)
            names = _stock_dep_names()
            if not names or "UnityPy" not in names:
                return                               # no metadata for what UnityPy's import loaded: no pack
            deps = _stock_dep_state(names)
            if not _stock_loaded_matches(ident, deps, bundle):
                return                               # what this process loaded is not what the key names: no pack
            keys = [k for k, _v in env.container.container]
            if list(env.container) != list({k for k in keys}):
                return                               # not the ContainerHelper _StockContainer mirrors: no pack
            meshes = []
            for c, o in _mesh_index(env).items():
                try:
                    blob = _stock_entry(_decode_world_mesh(o, disc=0, x=0, y=0, lod=""))
                except Exception:                    # noqa: BLE001 -- a decode failure is not cached
                    blob = None
                if blob is None:
                    meshes.append([c])
                    continue
                meshes.append([c, f.tell(), len(blob), zlib.crc32(blob)])
                f.write(blob)
            head = json.dumps({"identity": ident, "deps": deps, "container": keys, "meshes": meshes},
                              separators=(",", ":")).encode("ascii")
            hoff = f.tell()
            f.write(head)
            f.write(_STOCK_TRAILER.pack(hoff, len(head), zlib.crc32(head), _STOCK_MAGIC))
        try:
            os.replace(tmp, path)
        except OSError:                              # another process holds the pack it wrote: that one stands
            return
        tmp = None
        _stock_sweep(path, any_age=True)
        _stock_prune(path)
    except Exception:                                # noqa: BLE001 -- a cache that cannot be written is no cache
        pass
    finally:
        if tmp is not None:
            try:
                tmp.unlink()
            except OSError:
                pass


# read_block() is the hot path of every worldmap sweep (world-morphs/transplant/coastmorph/island/...):
# a naive call re-scans ALL of env.objects (~18.6k) for the matching container string AND re-decodes the
# vertex buffer, even when the SAME block was just read for a neighbor/donor lookup moments ago. Both costs
# are memoized here, per env (an env is process-lifetime-cached by extract._load_env's bounded LRU, so tying
# these to it needs no separate invalidation: the source p0data*.bin bytes are static for the process, and an
# evicted+GC'd env simply takes its index/memo with it). UnityPy's Environment has no __slots__, so they're
# stashed as plain attributes rather than an external id(env)-keyed dict (which would risk id-reuse aliasing
# after an eviction). Neither ever sees a DEPLOYED mod-folder override -- those are a wholly separate,
# already-uncached loose-.ff9mesh path (mesh.blockmesh_from_ff9mesh, via entrance.read_block_stacked /
# interior.read_deployed_blocks) that never calls into read_block/_worldmap_env at all.
def _mesh_index(env) -> dict:
    """Once per env: ``{container_lower: mesh_pptr}`` over every Mesh-typed object, ``setdefault`` so a
    hypothetical duplicate container resolves to the FIRST one in ``env.objects`` order -- exactly matching
    the original per-call linear scan's semantics (no duplicates found on disc 1: 2199/2199 distinct)."""
    idx = getattr(env, "_ff9mapkit_mesh_index", None)
    if idx is None:
        idx = {}
        mesh_type = _class_id_mesh()               # enum-member compare -- no .name descriptor dispatch
        for o in env.objects:
            if o.type != mesh_type:
                continue
            c = (getattr(o, "container", None) or "").lower()
            if c:
                idx.setdefault(c, o)
        env._ff9mapkit_mesh_index = idx
    return idx


def _block_part_target(disc: int, lod: str, x: int, y: int, part: str) -> str:
    """The lowercase, extension-less container key one block part resolves by:
    ``worldmap/disc{disc}/{lod}/r{y}/block[{x}][{y}] {part}``."""
    return f"worldmap/disc{disc}/{lod}/r{y}/block[{x}][{y}] {part}".lower()


def _is_block_part_container(container: str, target: str) -> bool:
    """EXACT part match: ``container`` (lowercase, as :func:`_mesh_index` keys it) names ``target`` iff, with
    its one file extension dropped (every real block container ends ``.asset``), it IS ``target`` or ends
    ``"/" + target``. Never a substring test -- part names prefix one another on the SAME block
    (``sea4``/``sea4f`` at disc-4 (12,0); ``river``/``riverjoint`` at (19,11), (5,16), (16,15)), and the
    old ``target in container`` rule handed back whichever came first in ``env.objects`` order (D4-17,
    ``studies/terrain-malleability/disc4/verify_prefix_collision.py``)."""
    head, slash, base = container.rpartition("/")
    dot = base.rfind(".")
    if dot >= 0:                                     # part names carry no '.', so this is only the extension
        base = base[:dot]
    stem = head + slash + base
    return stem == target or stem.endswith("/" + target)


def _suffix_index(env) -> dict:
    """Once per env: every container stem (the extension dropped) and each of its suffixes after a ``/`` ->
    the FIRST Mesh object in ``env.objects`` order with that stem or suffix -- exactly the targets
    :func:`_is_block_part_container` matches (``stem == target`` or ``stem.endswith("/" + target)``), so a lookup
    is one read where it was a walk of every container (1.02M matches, 0.54 s of the first 3D view: PERF.md 5)."""
    idx = getattr(env, "_ff9mapkit_suffix_index", None)
    if idx is None:
        idx = _suffix_map(_mesh_index(env).items())
        env._ff9mapkit_suffix_index = idx
    return idx


def _suffix_map(pairs) -> dict:
    """``{stem or suffix: value}`` over ``(container_lower, value)`` pairs in order, the first one kept -- the index
    :func:`_suffix_index` builds over a bundle's Mesh objects and a :class:`_StockView` over its stored containers."""
    idx = {}
    for c, o in pairs:
        head, slash, base = c.rpartition("/")
        dot = base.rfind(".")
        if dot >= 0:                                 # the one file extension, as _is_block_part_container drops it
            base = base[:dot]
        parts = (head + slash + base).split("/")
        for k in range(len(parts)):
            idx.setdefault("/".join(parts[k:]), o)
    return idx


def _find_block_part(env, disc: int, lod: str, x: int, y: int, part: str):
    """The Mesh object holding block ``(x, y)``'s ``part`` on ``disc``/``lod``, or ``None`` if the block has
    none: the first container in ``env.objects`` order that the EXACT :func:`_is_block_part_container` rule
    matches, read from :func:`_suffix_index`, so the first hit can only lose to a true duplicate container.
    Seeks nothing itself, but builds the indexes on first use -- call it under ``env_lock``, as
    :func:`read_block` does. On a :class:`_StockView` (the disk cache) the same rule over the same container list
    answers a :class:`_StockRef`."""
    target = _block_part_target(disc, lod, x, y, part)
    if isinstance(env, _StockView):
        return env.find(target)
    return _suffix_index(env).get(target)


_BLOCK_MEMO_MAX = 512          # masters are ~0.4 MB avg; unbounded, a host that read every key would retain ~800 MB


def _block_memo(env) -> OrderedDict:
    """Once per env: ``{(disc, lod, x, y, part): BlockMesh}`` decode memo (bounded LRU, ``_BLOCK_MEMO_MAX``).
    Holds the MASTER decode only -- every :func:`read_block` call still returns its own independent copy
    (:func:`_copy_blockmesh`), so a caller that mutates its result in place (``mesh.lift_block`` and friends)
    can never corrupt a later, unrelated read of the "same" block. Bounded so a long-lived host (the Workspace,
    the test suite) stays flat; sweep locality keeps the hit rate."""
    memo = getattr(env, "_ff9mapkit_block_memo", None)
    if memo is None:
        memo = OrderedDict()
        env._ff9mapkit_block_memo = memo
    return memo


def _copy_blockmesh(master: BlockMesh) -> BlockMesh:
    """A fresh, independently-mutable ``BlockMesh`` built from the memoized ``master``. Every in-place
    mutator in ``mesh.py`` (``lift_block``, ``raise_vertex_near_center``, ``deform_radial``, ``deform_ridge``,
    ``flatten_region``, ``recompute_normals``, ``retarget_tiles``) writes into a ROW element (``v[1] +=
    amount``, ``tan[vi][0] = x``), never replaces a whole ``chan_arrays[ci]`` list -- so one level of
    row-copy fully isolates the copy. ``tris``/``flat_index``/``channels``/``submeshes`` are copied one
    level too (cheap -- their elements are immutable ints/tuples -- and it keeps the invariant uniform
    rather than a fragile per-field allowlist a future mutator could silently violate). Only the truly
    immutable fields are shared: ``raw_vbuf``/``raw_ibuf`` (``bytes``) and ``use32``."""
    return _dc_replace(master,
                       chan_arrays={ci: [row[:] for row in arr] for ci, arr in master.chan_arrays.items()},
                       tris=[t[:] for t in master.tris],
                       flat_index=master.flat_index[:],
                       channels=dict(master.channels),
                       submeshes=list(master.submeshes))


def read_block(x: int, y: int, *, disc: int = 1, lod: str = "0_1", part: str = "terrain", game=None) -> BlockMesh:
    """Decode disc ``disc`` block ``(x, y)``'s sub-mesh. ``x`` in 0..23, ``y`` in 0..19. ``part`` selects the block
    layer: ``"terrain"`` (ground + walkmesh + the tangent.x entrance IDALL) or ``"object"`` (the baked buildings /
    towns / trees + decorative geometry). Only ~63 blocks carry an ``object`` mesh (those with a structure);
    :func:`list_object_blocks` enumerates them. ``part`` names one sub-mesh EXACTLY (case-insensitive):
    ``sea4`` never answers with ``Sea4f``, nor ``river`` with ``RiverJoint`` -- a block without that part
    raises ``ValueError`` ("mesh not found")."""
    env = _worldmap_env(disc, game)
    key = (disc, lod, x, y, part)
    from ..extract import env_lock                   # decode/index seek the env's SHARED stateful reader, and a
    with env_lock:                                   # memoized race would poison the cache PERMANENTLY (extract.py:89)
        memo = _block_memo(env)
        master = memo.get(key)
        if master is None:
            o = _find_block_part(env, disc, lod, x, y, part)
            if o is None:
                target = _block_part_target(disc, lod, x, y, part)
                raise ValueError(f"disc{disc} block[{x}][{y}] {part} mesh not found (looked for container {target!r})")
            master = _decode_world_mesh(o, disc=disc, x=x, y=y, lod=lod)
            memo[key] = master
            while len(memo) > _BLOCK_MEMO_MAX:
                memo.popitem(last=False)
        else:
            memo.move_to_end(key)
        return _copy_blockmesh(master)


def list_object_blocks(*, disc: int = 1, lod: str = "0_1", game=None) -> list:
    """Every ``(x, y)`` that carries an ``object`` (building/structure) sub-mesh -- the blocks with a town/dungeon/
    landmark you can copy from or augment. (~63 of the ~260 terrain blocks on disc 1.)"""
    import re
    env = _worldmap_env(disc, game)
    pat = re.compile(rf"worldmap/disc{disc}/{lod}/r\d+/block\[(\d+)\]\[(\d+)\] object(?:\.asset)?$")
    found = set()
    for k in env.container:
        m = pat.search((k or "").lower())
        if m:
            found.add((int(m.group(1)), int(m.group(2))))
    return sorted(found)


def list_coastal_donors(*, disc: int = 1, lod: str = "0_1", game=None, beach_only: bool = True) -> dict:
    """``{(x, y): [sub-meshes]}`` for every LAND block that carries a coastal water sub-mesh -- the real COAST pieces
    a faithful reclaim (``terrain.coast`` / ``world-coast``) can copy so the reclaimed cell renders that block's
    animated beach + sea + foam (Path D). ``beach_only`` (default) keeps only blocks with a dedicated ``beach1`` mesh
    (a proper sandy beach, e.g. (18,15) -- the proven donor); set False to also include plain ``sea``-fringed coasts.
    The white sand + foam is the ``beach1``/``sea`` sub-mesh (animated ``WMRenderTextureBank``), NOT a terrain tile,
    which is why these must be CARRIED, not textured. Detected by the block's bundle sub-mesh containers."""
    import re
    env = _worldmap_env(disc, game)
    land = set(list_blocks(disc=disc, lod=lod, game=game))
    pat = re.compile(rf"worldmap/disc{disc}/{lod}/r\d+/block\[(\d+)\]\[(\d+)\] (beach1|beach2|sea\d)(?:\.asset)?$")
    found: dict = {}
    for k in env.container:
        m = pat.search((k or "").lower())
        if m:
            xy = (int(m.group(1)), int(m.group(2)))
            if xy in land:
                found.setdefault(xy, set()).add(m.group(3))
    out = {xy: sorted(subs) for xy, subs in sorted(found.items())
           if (not beach_only or any(s.startswith("beach") for s in subs))}
    return out


_BLOCK_PARTS: dict = {}


def block_parts(*, disc: int = 1, lod: str = "0_1", game=None) -> dict:
    """``{(x, y): frozenset(lowercase part names)}`` for every block of ``disc``/``lod`` -- the sub-meshes each
    block's PREFAB carries, read from the bundle containers (memoized per disc/lod/install). A block absent here
    has no prefab of its own: it is open sea (the engine's SeaBlockPrefab)."""
    import re
    key = (disc, lod, str(game))
    if key not in _BLOCK_PARTS:
        env = _worldmap_env(disc, game)
        pat = re.compile(rf"worldmap/disc{disc}/{lod}/r\d+/block\[(\d+)\]\[(\d+)\] ([a-z0-9_]+)(?:\.asset)?$")
        found: dict = {}
        for k in env.container:
            m = pat.search((k or "").lower())
            if m:
                found.setdefault((int(m.group(1)), int(m.group(2))), set()).add(m.group(3))
        _BLOCK_PARTS[key] = {xy: frozenset(ps) for xy, ps in found.items()}
    return _BLOCK_PARTS[key]


def list_blocks(*, disc: int = 1, lod: str = "0_1", game=None) -> list:
    """Every ``(x, y)`` whose terrain mesh exists for ``disc`` (sorted) -- the real grid the engine streams."""
    import re
    env = _worldmap_env(disc, game)
    pat = re.compile(rf"worldmap/disc{disc}/{lod}/r\d+/block\[(\d+)\]\[(\d+)\] terrain(?:\.asset)?$")
    found = set()
    for k in env.container:
        m = pat.search((k or "").lower())
        if m:
            found.add((int(m.group(1)), int(m.group(2))))
    return sorted(found)


def block_mapids(bm: BlockMesh) -> list:
    """Per-triangle raw ``IDALL`` (= ``int(tangent.x of index-buffer[3t])``, the engine's exact rule). Decode
    each with :func:`decode_id` for {event, area, topograph}."""
    tan = bm.tangents
    if tan is None:
        return []
    return [int(round(tan[bm.flat_index[t * 3]][0])) for t in range(len(bm.tris))]


def block_summary(bm: BlockMesh) -> dict:
    """A human read of a block: triangle count, the PLACE ENTRANCES it carries (tiles whose event bits are set
    -- these fire the world ``.eb``), the terrain TOPOGRAPHS present, and the raw id histogram."""
    ids = block_mapids(bm)
    counts = Counter(ids)
    entrances = [{"area": d["area"], "event": d["event"], "idall": i, "tris": counts[i]}
                 for i in sorted(counts) for d in (decode_id(i),) if d["event"]]
    topographs = sorted({decode_id(i)["topograph"] for i in counts})
    xs = [v[0] for v in bm.verts]
    ys = [v[1] for v in bm.verts]
    zs = [v[2] for v in bm.verts]
    return {
        "name": bm.name, "disc": bm.disc, "block": [bm.x, bm.y], "lod": bm.lod,
        "vertices": bm.vcount, "triangles": len(bm.tris),
        "place_entrances": entrances,                 # tiles with event!=0 -> a world-.eb place handler
        "place_areas": sorted({e["area"] for e in entrances}),
        "topographs": topographs,                     # terrain types present in this block
        "distinct_ids": sorted(counts),
        "id_counts": {str(k): v for k, v in sorted(counts.items())},
        "bounds": {"x": [min(xs), max(xs)], "y": [min(ys), max(ys)], "z": [min(zs), max(zs)]},
    }


def pack_vbuf(bm: BlockMesh, *, base: bytes | None = None) -> bytes:
    """Re-encode the interleaved vertex buffer from ``chan_arrays``. ``base=None`` -> from zeros (a STRICT
    round-trip: equals ``raw_vbuf`` iff every byte lives in a channel); ``base=raw_vbuf`` -> patch-in-place
    (preserves any inter-channel padding -- the safe path for editing a few values)."""
    out = bytearray(base if base is not None else bytes(len(bm.raw_vbuf)))
    for ci, (off, dim) in bm.channels.items():
        for vi, vals in enumerate(bm.chan_arrays[ci]):
            struct.pack_into("<%df" % dim, out, vi * bm.stride + off, *vals)
    return bytes(out)


def roundtrip_ok(bm: BlockMesh) -> bool:
    """True iff re-encoding the vertex buffer from the decoded channels reproduces the original bytes exactly --
    proves the decode is lossless (so a later edit can write back faithfully)."""
    return pack_vbuf(bm) == bm.raw_vbuf


def to_obj(bm: BlockMesh, path) -> Path:
    """Write the block mesh as a plain OBJ (positions + normals + faces) for visual inspection / Blender import.
    Block-local coordinates (no world placement). 1-based OBJ indices."""
    path = Path(path)
    verts, normals = bm.verts, bm.normals
    lines = [f"# ff9mapkit world block disc{bm.disc} [{bm.x}][{bm.y}] -- {bm.name}",
             f"# {bm.vcount} verts, {len(bm.tris)} tris"]
    for v in verts:
        lines.append(f"v {v[0]:.6f} {v[1]:.6f} {v[2]:.6f}")
    if normals:
        for n in normals:
            lines.append(f"vn {n[0]:.6f} {n[1]:.6f} {n[2]:.6f}")
    for a, b, c in bm.tris:
        if normals:
            lines.append(f"f {a + 1}//{a + 1} {b + 1}//{b + 1} {c + 1}//{c + 1}")
        else:
            lines.append(f"f {a + 1} {b + 1} {c + 1}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def extract_block(x: int, y: int, *, disc: int = 1, lod: str = "0_1", out_dir, game=None) -> dict:
    """Extract one block to ``out_dir``: ``block_{x}_{y}.obj`` (geometry) + ``block_{x}_{y}.mapids.json``
    (per-triangle ids + summary). Returns the summary dict (with a ``roundtrip`` flag + written paths)."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    bm = read_block(x, y, disc=disc, lod=lod, game=game)
    summ = block_summary(bm)
    summ["roundtrip"] = roundtrip_ok(bm)
    obj = out_dir / f"block_{x}_{y}.obj"
    to_obj(bm, obj)
    j = out_dir / f"block_{x}_{y}.mapids.json"
    j.write_text(json.dumps({"summary": summ, "tri_mapids": block_mapids(bm)}, indent=1), encoding="utf-8")
    summ["files"] = {"obj": str(obj), "mapids": str(j)}
    return summ


_STOCK_PRISTINE.update({n: globals()[n] for n in _STOCK_SEAMS})     # the stock cache's seams, as defined
_STOCK_CODE = _stock_code_digest()                   # this module's source (and the field extractor's) as loaded
