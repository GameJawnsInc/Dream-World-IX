"""The ``.ff9mesh`` loose-override format (custom-overworld Path C): emit a world block mesh the custom engine
loads from a mod folder (``Memoria.World.WorldMeshOverride``), bypassing the AssetBundle pipeline.

The format is a verbatim dump of a :class:`ff9mapkit.world.extract.BlockMesh`'s channels::

    b"F9WM" | version i32 | vertexCount i32 | indexCount i32 | flags i32
    vertices v*3 f32 ; normals v*3 f32 (flags&1) ; uv v*2 f32 (flags&2) ; tangents v*4 f32 (flags&4) ; indices i*i32

The engine override search is the Resources loose-asset path: a block's file lives at
``<game>/<mod_folder>/FF9_Data/WorldMap/Disc{D}/{lod}/r{Y}/Block[{X}][{Y}] Terrain.ff9mesh`` -- the same place
``AssetManager`` looks for a Resources override (``GetResourcesAssetsPath(true)`` = ``FF9_Data``). Editing a block
= read it (``world.extract``), mutate ``chan_arrays`` (verts / tangent.x), :func:`write_ff9mesh`, :func:`deploy_override`.
"""
from __future__ import annotations

import math
import re
import struct
from pathlib import Path
from typing import TYPE_CHECKING

from .. import config

if TYPE_CHECKING:                       # the return annotation only; extract is UnityPy-heavy
    from .extract import BlockMesh

MAGIC = b"F9WM"
VERSION = 1

# THE AUTHORITATIVE OVERWORLD BLOCK GRID (single source of truth for the whole kit).
# The engine's world is a FIXED 24x20 array of 64u blocks: WMWorld.BuildBlockArray mints
# ``new WMBlock[24, 20]`` (Assembly-CSharp/Global/WM/WMWorld/WMWorld.cs:1675) and the debug
# menu's overworld teleport refuses anything off it with ``bx >= 24 || bz >= 20`` -> "outside
# the 24x20 grid (x 0..1535, z 0..-1279)" (Global/UI/UIKey/Ff9mkDebugMenu.cs:1595). Rows/cols
# outside the array are NEVER streamed, so a mesh override written there is a dead file on disk.
# terrain.py / water.py re-export GRID_X/GRID_Y from here to keep ONE literal in the codebase.
GRID_COLS, GRID_ROWS = 24, 20                            # block cols 0..23 (X), rows 0..19 (Y)
GRID_WORLD_X_MAX = GRID_COLS * 64 - 1                    # world x spans [0, 1535]  (24 * 64 = 1536)
GRID_WORLD_Z_MIN = -(GRID_ROWS * 64 - 1)                 # world z spans [-1279, 0] (20 * 64 = 1280)

# THE PER-PART VERTEX CEILING = the s34 loader's own bound: ReadMesh (WorldMeshOverride.cs:186)
# admits 1..65535 (16-bit mesh indices; Unity 5.2.3 has no 32-bit index path). PROVEN IN-GAME
# (studies/terrain-malleability/ingame/RESULTS.md §8; harness runs *-terrain-session7-under,
# *-over, *-max65535; meshes from ingame/vcap_build.py): flat Terrain overrides of 65001 and
# 65535 verts both RENDER and WALK (actor stands at y 6.0), with no "Mesh.vertices is too large"
# in output_log.txt or Memoria.log. That refutes CAP-1, the offline claim that the player refuses
# a Mesh over 65000 verts natively (FF9.exe carries that message, but it does not fire on this
# path) -- do NOT re-tighten to 65000. Under the UNINDEXED CONTRACT (vcount == icount, 3 fresh
# verts per tri) the largest part is 65535 verts = 21845 tris.
MAX_MESH_VERTS = 65535


def block_in_grid(x: int, y: int) -> bool:
    """True iff block ``(x, y)`` is inside the engine's fixed 24x20 overworld grid (cols 0..23,
    rows 0..19). The single predicate every grid-bounds gate in the kit is built on."""
    return 0 <= x < GRID_COLS and 0 <= y < GRID_ROWS


def wrap_block_col(bx: int) -> int:
    """The engine's block-column label for an UNWRAPPED column index: ``bx % 24``. The overworld
    is an x-torus (``WMWorld.Wrap`` shifts the whole world in 64u steps mod 1536; block identity
    is only ever the wrapped ``InitialX`` in [0,24), and a ``Block[24][y]``/``Block[-1][y]`` file
    is DEAD -- the engine can never build that lookup key). Build/verify geometry stays in
    CONTINUOUS unwrapped coordinates; this is the label conversion applied once, at the install
    boundary. Rows do NOT get this: z also wraps engine-side, but edged-z is kit policy -- the
    row-bounds refusal (the dunes incident) stays. (A read may wrap rows: the orphan census reads its
    context ring across both edges, ``orphangate._ring_blocks``. On the live map no land meets across
    the row edge -- 23.6u of water at the narrowest, overworld editor C15.)"""
    return bx % GRID_COLS


def require_block_in_grid(x: int, y: int, *, context: str = "") -> None:
    """Raise ``ValueError`` if block ``(x, y)`` is off the engine's fixed 24x20 overworld grid.
    The belt-and-braces gate at the lowest write layer (:func:`deploy_override` /
    :func:`deploy_donor_sidecar`): the engine never streams off-grid rows/cols, so writing an
    override there produces DEAD FILES (and any open-ocean/real-block census run off the map edge
    is VACUOUSLY clean -- there are no mesh assets because there is no map -- which is exactly how
    the 2026-07-21 dunes mint spilled onto rows 20-22 unnoticed)."""
    if not block_in_grid(x, y):
        where = f" ({context})" if context else ""
        raise ValueError(
            f"Block[{x}][{y}]{where} is OFF the {GRID_COLS}x{GRID_ROWS} overworld block grid "
            f"(cols 0..{GRID_COLS - 1}, rows 0..{GRID_ROWS - 1}; world x 0..{GRID_WORLD_X_MAX}, "
            f"z 0..{GRID_WORLD_Z_MIN}). The engine (WMWorld.BuildBlockArray = new "
            f"WMBlock[{GRID_COLS},{GRID_ROWS}]) never streams off-grid cells -- an override there "
            f"is a dead file. Shift the target so every touched block is on the map.")


def write_ff9mesh(bm, path) -> Path:
    """Serialize a :class:`~ff9mapkit.world.extract.BlockMesh` to the ``.ff9mesh`` format the engine reads.

    THE UNINDEXED CONTRACT (enforced): the engine's walk-mesh build (WMBlock.AddWalkMesh,
    WMBlock.cs:60-73) iterates ``vertices.Length / 3`` and indexes ``triangles[i*3]`` — it
    expects FULLY UNINDEXED meshes, ``vcount == index count`` (3 fresh verts per triangle,
    the layout of every stock block). vcount > icount OVERRUNS the index buffer at block
    registration and bricks the block (missing tile, stranded movement, warp brick — the
    2026-08-02 V-corner deploy); vcount < icount builds TriangleNormals short (a latent
    query-time hazard). Emit per-tri-expanded geometry; re-pack with a vertex expansion
    if an edit produced shared verts."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(ff9mesh_bytes(bm))
    return path


def validate_blockmesh(bm) -> None:
    """THE ENGINE'S OWN LOADER PREDICATES at the write seam (audit rec 10 step 1), transcribed
    from the s34 patch's ``ReadMesh`` (``memoria-patches/s34-worldmap-mesh-override
    .patch``: ``SupportedVersion = 1``; ``vcount <= 0 or vcount > 65535`` -- 16-bit mesh
    indices, :data:`MAX_MESH_VERTS`, in-game proven; ``icount < 0 or icount > vcount * 3``;
    every ``idx`` in ``[0, vcount)``), plus the
    UNINDEXED CONTRACT and a NaN/inf scan the loader can NOT catch
    (a NaN vert loads fine and renders/queries as garbage). Raises ``ValueError`` -- the
    ``require_block_in_grid`` convention, not assert -- because a runtime-rejected override
    does not fall back to ocean on a reclaimed cell: it silently becomes a DIFFERENT real
    block's walkable geometry at the wrong coordinates (the nastiest boundary failure the
    audit found), so nothing rejectable may ever reach the file. Deliberately NO
    degenerate-triangle gate: THE WALL LAW records that filter misfiring (zero-plan-area
    curtains are real content). A drift test pins the patch's literals against this copy,
    the vertex ceiling included (kit == loader)."""
    idx = bm.flat_index
    vcount, icount = bm.vcount, len(idx)
    if vcount != icount:
        raise ValueError(
            f"UNINDEXED CONTRACT violated: vcount {vcount} != index count {icount} "
            f"-- the engine (WMBlock.AddWalkMesh) iterates vertices.Length/3 over triangles[i*3]; "
            f"expand to 3 fresh verts per triangle before writing")
    # THE DUAL-TOPOLOGY COHERENCE CHECK (audit rec 18): BlockMesh carries the same topology
    # twice (tris + flat_index); a builder that edits one and forgets the other ships a mesh
    # whose census reads tris while the engine reads the flattened indices. Checked HERE at
    # the seam; converting .tris into a derived property is REJECTED -- the winding fix below
    # (~:870) legitimately mutates tris in place and re-flattens, so a property would either
    # break it or hide the very divergence this check makes loud.
    if [i for t in bm.tris for i in t] != list(idx):
        raise ValueError("tris/flat_index topology divergence: the flattened tris do not equal "
                         "flat_index -- a builder edited one representation and not the other")
    if vcount <= 0 or vcount > MAX_MESH_VERTS:
        raise ValueError(f"vertex count out of range for the engine loader: {vcount} "
                         f"(1..{MAX_MESH_VERTS}; Unity 5.2.3 has 16-bit mesh indices only -- "
                         f"unindexed, a part holds at most {MAX_MESH_VERTS // 3} tris)")
    if icount < 0 or icount > vcount * 3:
        raise ValueError(f"index count out of range for the engine loader: {icount} > vcount*3")
    for i in idx:
        if i < 0 or i >= vcount:
            raise ValueError(f"triangle index {i} out of range [0, {vcount}) -- the engine "
                             "loader rejects the whole override")
    for chan, arr in (("verts", bm.verts), ("normals", bm.normals), ("uvs", bm.uvs),
                      ("tangents", bm.tangents)):
        if not arr:
            continue
        for row in arr:
            for f in row:
                if not math.isfinite(f):
                    raise ValueError(f"non-finite value in {chan}: {row} -- loads fine, "
                                     "renders/queries as garbage; refuse at the seam")


def read_ff9mesh_header(data: bytes):
    """Parse just the 20-byte ``.ff9mesh`` header (+ channel offsets): returns
    ``(version, vcount, icount, flags)``. THE one header parser -- ``worldscan`` and
    ``coastnav`` each carried a private copy (audit rec 10 step 2)."""
    if data[:4] != MAGIC:
        raise ValueError("not a .ff9mesh (bad magic)")
    return struct.unpack_from("<iiii", data, 4)


def ff9mesh_bytes(bm) -> bytes:
    """The exact ``.ff9mesh`` serialization of ``bm`` as bytes -- :func:`write_ff9mesh`
    without the file, so callers can byte-compare against a deployed file WITHOUT writing.
    Runs :func:`validate_blockmesh` first: nothing engine-rejectable reaches any file."""
    validate_blockmesh(bm)
    verts, normals, uvs, tangents = bm.verts, bm.normals, bm.uvs, bm.tangents
    flags = (1 if normals else 0) | (2 if uvs else 0) | (4 if tangents else 0)
    idx = bm.flat_index
    out = bytearray(MAGIC)
    out += struct.pack("<iiii", VERSION, bm.vcount, len(idx), flags)
    for v in verts:
        out += struct.pack("<3f", v[0], v[1], v[2])
    if normals:
        for n in normals:
            out += struct.pack("<3f", n[0], n[1], n[2])
    if uvs:
        for u in uvs:
            out += struct.pack("<2f", u[0], u[1])
    if tangents:
        for t in tangents:
            out += struct.pack("<4f", t[0], t[1], t[2], t[3])
    out += struct.pack("<%di" % len(idx), *idx)
    return bytes(out)


def read_ff9mesh(path) -> dict:
    """Parse a ``.ff9mesh`` back into ``{version, vcount, verts, normals, uvs, tangents, indices}`` (round-trip
    check / re-import). The inverse of :func:`write_ff9mesh`."""
    data = Path(path).read_bytes()
    if data[:4] != MAGIC:
        raise ValueError("not a .ff9mesh (bad magic)")
    version, vcount, icount, flags = struct.unpack_from("<iiii", data, 4)
    if version != VERSION:
        raise ValueError(f"unsupported .ff9mesh version {version} (this kit writes/reads "
                         f"{VERSION}) -- {path}: a stale or foreign override; nothing enforced "
                         "this before, so an abandoned experiment could ride along silently")
    off = 20
    try:
        import numpy as np
    except ImportError:                              # numpy is optional for the kit: the per-vertex loop
        np = None

    def take(n, dim):
        # a channel block read whole: numpy widens float32 to a Python float as struct does, bit for bit; the
        # per-vertex unpack was most of a card's island read (PERF.md 5)
        nonlocal off
        block = None
        if np is not None and 0 <= n and off + n * dim * 4 <= len(data):   # (a file cut short: the loop's refusal,
            block = np.frombuffer(data, dtype="<f4", count=n * dim, offset=off)   # struct.error -- review, K2)
            if np.isnan(block).any():                                        # numpy quiets a signalling NaN, struct
                block = None                                                 # keeps it: the loop (review, K4)
        if block is not None:
            arr = block.reshape(n, dim).tolist()
        else:
            arr = [list(struct.unpack_from("<%df" % dim, data, off + j * dim * 4)) for j in range(n)]
        off += n * dim * 4
        return arr

    verts = take(vcount, 3)
    normals = take(vcount, 3) if flags & 1 else None
    uvs = take(vcount, 2) if flags & 2 else None
    tangents = take(vcount, 4) if flags & 4 else None
    indices = list(struct.unpack_from("<%di" % icount, data, off))
    return {"version": version, "vcount": vcount, "verts": verts, "normals": normals,
            "uvs": uvs, "tangents": tangents, "indices": indices}


def blockmesh_from_ff9mesh(path, *, disc: int, x: int, y: int, lod: str = "0_1", part: str = "terrain"):
    """Reconstruct a :class:`~ff9mapkit.world.extract.BlockMesh` from a loose ``.ff9mesh`` override (the inverse of
    :func:`deploy_override`). Lets a later edit STACK on an already-deployed override instead of re-reading the
    pristine p0data block -- e.g. a second entrance in the same block adds its event tiles / building onto the first
    one's terrain / object override rather than dropping it. The mesh is flat/unindexed, so ``tris`` regroups the
    stored index buffer in 3s; ``stride`` is nominal (the write path reads channels directly, never re-packs)."""
    from .extract import BlockMesh, CH_POS, CH_NRM, CH_UV, CH_TAN
    d = read_ff9mesh(path)
    chan = {CH_POS: [list(v) for v in d["verts"]]}
    channels = {CH_POS: (0, 3)}
    if d["normals"]:
        chan[CH_NRM] = [list(v) for v in d["normals"]]
        channels[CH_NRM] = (12, 3)
    if d["uvs"]:
        chan[CH_UV] = [list(v) for v in d["uvs"]]
        channels[CH_UV] = (24, 2)
    if d["tangents"]:
        chan[CH_TAN] = [list(v) for v in d["tangents"]]
        channels[CH_TAN] = (32, 4)
    idx = list(d["indices"])
    tris = [[idx[i], idx[i + 1], idx[i + 2]] for i in range(0, len(idx) - 2, 3)]
    return BlockMesh(name=f"Block[{x}][{y}] {part.capitalize()}", disc=disc, x=x, y=y, lod=lod, vcount=d["vcount"],
                     stride=48, channels=channels, chan_arrays=chan, flat_index=idx, tris=tris,
                     raw_vbuf=b"", raw_ibuf=b"", use32=True, submeshes=[])


def override_relpath(disc: int, x: int, y: int, lod: str = "0_1", part: str = "Terrain") -> str:
    """The mod-folder-relative path the engine's ``WorldMeshOverride`` searches for a block sub-mesh override (under
    ``FF9_Data``, mirroring ``WMWorldPrefabMaker``'s Resources path + the ``.ff9mesh`` extension). ``part`` matches
    the engine's ``transform.name`` (WMWorld.RegisterBlockComponent interpolates it into the lookup): ``"Terrain"``
    (ground + walkmesh + IDALL) or ``"Object"`` (baked buildings/structures). The s34 hook is generic over ``part``,
    so an ``Object`` override loads exactly like a ``Terrain`` one -- for a block that HAS a stock Object component."""
    return f"FF9_Data/WorldMap/Disc{disc}/{lod}/r{y}/Block[{x}][{y}] {part}.ff9mesh"


def donor_sidecar_relpath(disc: int, x: int, y: int, lod: str = "0_1") -> str:
    """The mod-folder-relative path of a cell's per-cell COASTAL DONOR sidecar (Path D faithful coast) -- mirrors
    :func:`override_relpath` but part ``Donor`` + ``.txt``. The engine (``WorldMeshOverride.TryReadDonorPath``) reads
    it to pick which REAL coastal block prefab (its Beach/Sea/foam) renders on this reclaimed cell."""
    return f"FF9_Data/WorldMap/Disc{disc}/{lod}/r{y}/Block[{x}][{y}] Donor.txt"


def deploy_donor_sidecar(donor_x: int, donor_y: int, *, mod_folder: str, disc: int, x: int, y: int,
                         lod: str = "0_1", game=None, backup: bool = True,
                         force_overwrite: bool = False) -> Path:
    """Write the per-cell donor sidecar for reclaimed cell ``(x, y)``: a one-line ``"dx,dy"`` naming the real coastal
    donor block whose beach/sea/foam sub-meshes the engine should render on this cell. Deployed next to the cell's
    ``Terrain.ff9mesh`` override; the engine's ``TryReadDonorPath`` searches the stacked ``FolderNames`` for it.

    THE SIDECAR IS LOAD-BEARING AND GETS THE SAME GUARD AS THE MESHES (2026-08-27). ``Donor.txt``
    picks the real prefab the s34 divert renders, so a foreign overwrite silently changes a cell's
    whole coastal look -- and until now this was a bare ``write_text``: no ledger, no backup, no
    refusal, on 177 live files while every mesh beside them had all three. Same contract as
    :func:`deploy_override`, ledger part ``"Donor"``: before overwriting a DIFFERING payload, if
    the ledger has rows for this cell's sidecar and the on-disk bytes match none, another session
    or a hand edit owns them -- REFUSE (``force_overwrite=True`` / ``$FF9_WORLD_FORCE_OVERWRITE``
    overrides); an empty/missing ledger stays permissive (the bootstrap case). ``backup=True``
    parks differing bytes as ``<name>.bak-<ts>`` (a suffix invisible to the disc mirror's block
    regex and to :func:`existing_overrides`' extension filter). Every write appends a ledger row."""
    import os
    require_block_in_grid(x, y, context="deploy_donor_sidecar")
    dest = config.find_game_path(game) / mod_folder / donor_sidecar_relpath(disc, x, y, lod)
    dest.parent.mkdir(parents=True, exist_ok=True)
    payload = f"{donor_x},{donor_y}".encode("utf-8")
    if dest.exists():
        cur = dest.read_bytes()
        if cur != payload:
            import hashlib
            mod_root = config.find_game_path(game) / mod_folder
            shas, last = _ledger_shas(mod_root, disc, x, y, "Donor")
            cur_sha = hashlib.sha256(cur).hexdigest()
            if shas and cur_sha not in shas and not force_overwrite \
                    and not os.environ.get("FF9_WORLD_FORCE_OVERWRITE"):
                raise ValueError(
                    f"refusing to overwrite {dest.name}: its bytes match no ledger entry -- "
                    f"another session or a hand edit owns them (last ledger write: "
                    f"{(last or {}).get('utc')} argv={(last or {}).get('argv')}). "
                    "Pass force_overwrite=True / set FF9_WORLD_FORCE_OVERWRITE to proceed.")
            if backup:
                park_backup(dest)
    dest.write_bytes(payload)
    record_ledger_write(dest, cell=(x, y), part="Donor", write_disc=disc)
    return dest


#: the parts engine patch s178 can graft onto a real block whose prefab lacks them (WorldMeshOverride.GraftableParts)
GRAFTABLE_PARTS = ("Beach1", "Sea1", "Sea2", "Sea3", "Sea4", "Sea5")


def graft_sidecar_relpath(disc: int, x: int, y: int, lod: str = "0_1") -> str:
    """The mod-folder-relative path of a cell's GRAFT sidecar (engine patch s178): the parts the block's own prefab
    lacks that the engine should host from their loose ``.ff9mesh`` files. Beside :func:`donor_sidecar_relpath`."""
    return f"FF9_Data/WorldMap/Disc{disc}/{lod}/r{y}/Block[{x}][{y}] Graft.txt"


def read_graft_sidecar(path) -> list:
    """The part names a ``Graft.txt`` holds (``[]`` for none), in the engine's reading: commas, spaces or new lines
    between names, matched case-insensitively against :data:`GRAFTABLE_PARTS`; anything else is skipped."""
    import re
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        return []
    out = []
    for raw in re.split(r"[,\s]+", text):
        name = next((g for g in GRAFTABLE_PARTS if g.lower() == raw.strip().lower()), None)
        if name and name not in out:
            out.append(name)
    return out


def deploy_graft_sidecar(parts, *, mod_folder: str, disc: int, x: int, y: int, lod: str = "0_1",
                         game=None) -> Path:
    """Write cell ``(x, y)``'s ``Graft.txt`` (engine patch s178): ``parts`` merged with what the file already names, so
    a second edit on the cell keeps the first one's grafts. One line, ``"Beach1, Sea1, Sea2"`` in
    :data:`GRAFTABLE_PARTS` order. Ledgered like the donor sidecar (part ``"Graft"``), so a revert and the disc mirror
    carry it with the meshes it names."""
    require_block_in_grid(x, y, context="deploy_graft_sidecar")
    bad = [p for p in parts if p not in GRAFTABLE_PARTS]
    if bad:
        raise ValueError(f"cannot graft {bad}: only {', '.join(GRAFTABLE_PARTS)} graft (engine patch s178)")
    dest = config.find_game_path(game) / mod_folder / graft_sidecar_relpath(disc, x, y, lod)
    dest.parent.mkdir(parents=True, exist_ok=True)
    have = set(read_graft_sidecar(dest)) | set(parts)
    payload = ", ".join(p for p in GRAFTABLE_PARTS if p in have).encode("utf-8")
    if not dest.exists() or dest.read_bytes() != payload:
        dest.write_bytes(payload)
    record_ledger_write(dest, cell=(x, y), part="Graft", write_disc=disc)
    return dest


def existing_overrides(cells, mod_folder: str, *, disc: int, lod: str = "0_1", game=None,
                       parts=None) -> list:
    """Override files ALREADY DEPLOYED at any of ``cells`` (block ``(x, y)`` tuples), as sorted paths.

    THE MOD-TREE OCCUPANCY READ. Every "is this target free?" gate in the world lane must ask THIS,
    not the stock tree: :func:`~ff9mapkit.world.transplant.world_tris` and friends answer "does the
    REAL game ship assets here", which is a different question and cannot see a prior mod deploy.
    That confusion is a named, dated incident -- THE MOD-OVERWRITE GATE (2026-07-15, the dunes-islet
    incident, ``transplant._mod_overwrite_gate``) -- and the fix was never propagated to the writers
    that had already copied the stock-only shape (``island.landmass`` says so itself: "the
    world-transplant gate, ported here 2026-07-12", i.e. three days before the fix).

    Lives here, beside :func:`deploy_override`, so there is ONE occupancy reader in the kit rather
    than one per verb. Moved verbatim from ``fuse._existing_overrides`` (which had the correct
    extension filter); ``fuse`` keeps calling it under its old private name.

    ``parts`` optionally restricts the read to those layer names (``"Terrain"``, ``"Sea4"``,
    ``"Object"``, ``"Donor"`` for the sidecar). Default ``None`` = every part, the behaviour
    ``island``/``fuse`` were built against. Scope it only when a writer legitimately SHARES a cell
    with another deploy's other layers -- ``water.deploy_island_sea`` lays sea sub-meshes around an
    island whose ``Terrain`` the caller itself just wrote, so a whole-cell read there would refuse
    on its own co-tenant."""
    game_path = config.find_game_path(game)
    want = None if parts is None else {str(n) for n in parts}
    hits = []
    for (x, y) in cells:
        d = game_path / mod_folder / "FF9_Data" / "WorldMap" / f"Disc{disc}" / lod / f"r{y}"
        if not d.is_dir():
            continue
        prefix = f"Block[{x}][{y}] "
        # extension filter (audit rec 6): the write seam parks `.bak-<ts>` copies beside a
        # deployed file, and a bare startswith would count them as deployed overrides --
        # tripping this gate forever after the first legitimate re-deploy.
        for p in sorted(d.iterdir()):
            if not (p.name.startswith(prefix) and p.suffix in (".ff9mesh", ".txt")):
                continue
            if want is not None and p.name[len(prefix):len(p.name) - len(p.suffix)] not in want:
                continue
            hits.append(str(p))
    return hits


def mod_overwrite_gate(cells, mod_folder: str, *, disc: int, lod: str = "0_1", game=None,
                       allow_overwrite: bool = False, what: str = "target footprint",
                       parts=None) -> list:
    """THE MOD-OVERWRITE GATE. Refuse to write over override files another deploy already owns at
    ``cells``, unless ``allow_overwrite``. Returns the clash list (empty = clear) so a caller can
    report it. ``disc`` MUST be the **write** disc: with Path D's ``target_disc`` (engine patch s74)
    the read and write namespaces differ, and a gate reading the wrong one looks populated and
    protects nothing.

    ONE GATE, not one per verb. The 2026-07-15 dunes-islet incident and the 2026-08-27 Aldermarch
    finding are the same defect twice: a stock-tree probe ("does the REAL game ship assets here")
    standing in for an occupancy question ("is this target free"), fixed in one lane and never
    propagated because each lane had its own copy. Callers pass ``what`` for the message noun.

    ⚠ ONLY for a writer that SYNTHESIZES or CARRIES its bytes -- one that reads nothing from the mod
    tree. A writer that READS the deployed override and writes it back (``terrain.reshape``,
    ``world-deploy``, ``world-retarget``, ``transplant.morph_in_place``, the ``interior`` relief verbs,
    ``entrance.author_entrance``) overwrites an already-deployed cell BY DESIGN and on every legitimate
    run; a refusal there is a wall, not a guard rail. Their ``fresh`` reset to stock is the one path that
    discards, and it goes through :func:`fresh_reset_gate` instead."""
    try:
        clash = existing_overrides(cells, mod_folder, disc=disc, lod=lod, game=game, parts=parts)
    except Exception:                            # noqa: BLE001 -- no install resolvable: nothing to hit
        return []
    if clash and not allow_overwrite:
        raise ValueError(
            f"{what} already holds {len(clash)} deployed override file(s) in {mod_folder} on disc "
            f"{disc} -- refusing to overwrite another deploy's content. First few: {clash[:6]}. "
            f"Re-site the target, or pass allow_overwrite=True (--allow-overwrite) if you really "
            f"mean to replace what is there.")
    return clash


def deployed_override(mod_folder: str, x: int, y: int, *, disc: int, lod: str = "0_1", part: str = "Terrain",
                      game=None):
    """The override file deployed in ``mod_folder`` for block ``(x, y)``'s ``part``, or ``None`` when there is
    none -- or no install resolves (a hermetic test, which then reads its stubbed stock)."""
    from .placement import canonical_part
    try:
        root = config.find_game_path(game)
    except config.ConfigError:
        return None
    p = root / mod_folder / override_relpath(disc, x, y, lod, canonical_part(part) or part.capitalize())
    return p if p.is_file() else None


def entrance_tags(bm) -> set:
    """``(cell_x, cell_z, event)`` for every walk-on trigger tri in ``bm`` (event bits set, walk-skip IDALLs
    excluded): the cell tags its tiles make ``WorldEvent`` fire, each one a dispatcher trigger's key."""
    from .extract import block_world_origin, decode_id
    tan = bm.tangents
    if tan is None:
        return set()
    ox, oz = block_world_origin(bm.x, bm.y)
    verts, out = bm.verts, set()
    for t in bm.tris:
        idall = int(round(tan[t[0]][0]))
        ev = decode_id(idall)["event"]
        if not ev or idall in WALK_SKIP_IDS:
            continue
        cx = sum(verts[i][0] for i in t) / 3.0 + ox
        cz = sum(verts[i][2] for i in t) / 3.0 + oz
        out.add((int(cx // 32), int(-cz // 32), ev))
    return out


def bm_tiles(bm, pre, post=None) -> list:
    """``bm``'s tris as :func:`entrance_guard` rows ``[(idall, pre_pts, post_pts)]``: ``pre``/``post`` are its WORLD
    vertex positions before and after an edit (:func:`world_positions`; ``post`` defaults to ``pre``, an unchanged
    block); IDALLs from its tangents."""
    tan = getattr(bm, "tangents", None)
    post = pre if post is None else post
    return [(int(round(tan[t[0]][0])) if tan else 0, tuple(pre[i] for i in t), tuple(post[i] for i in t))
            for t in bm.tris]


def soup_tiles(pre, post=None) -> list:
    """WORLD tri soups (``transplant.world_tris``: vertices ``(pos, normal, uv, tangent)``) as :func:`entrance_guard`
    rows, ``post`` index-aligned with ``pre`` (``None`` = unchanged; a ``None`` entry = a tri the edit dropped or
    re-cut)."""
    post = pre if post is None else post
    return [(int(round(a[0][3][0])), tuple(v[0] for v in a), None if b is None else tuple(v[0] for v in b))
            for a, b in zip(pre, post)]


def entrance_guard(blocks, *, allow: bool = False) -> list:
    """THE ENTRANCE GUARD (terrain study defect 6; one rule for world-terrain, world-deploy and the in-place morph):
    an edit may not DROP or re-cut a walk-on entrance tile. Its trigger would be gone while the dispatcher still
    routes that entrance. A tile the edit only moves, raised or lowered, still fires: reported (``tiles_moved``),
    never refused.

    Moving the ground under an entrance is safe. A field exit does store a landing height in the position record
    (WORLD09 e13 tag0 ``MoveInstantXZY``; 56 stock exits write one, :func:`ff9mapkit.world.entrance.door_arrivals`),
    but the world load then casts every actor down from the sky (``w_frameMainRoutine`` ->
    ``w_movementChrInitSlice``, ff9.cs:3700-3705). In game (terrain study round 3, ``ingame/RESULTS.md`` §16)
    Burmecia's landing raised 3.6u above its stored height stood the player on the new ground, and he walked. An
    earlier version refused raising ground more than 1.17u near a tile or a door arrival on the opposite premise (the
    July 2026 Dali freeze, cause still unknown); it refused safe edits and is gone.

    ``blocks`` = ``[(cell, tris)]``: every block the edit writes, its tris as :func:`bm_tiles` / :func:`soup_tiles`
    rows ``(idall, pre_pts, post_pts)`` (``post_pts`` None = dropped or re-cut; a tri the edit left alone is not a
    hit). Geometry the edit only ADDS is not judged here. Raises the refusal unless ``allow``; returns the hits
    ``[{"block", "areas", "tiles_dropped", "tiles_moved", "refused"}]`` per block, ``areas`` being the touched
    tiles' own area values."""
    from .extract import decode_id
    hits = []
    for cell, tris in blocks:
        dropped = moved = 0
        areas = set()
        for i, pre, post in tris:
            if i in WALK_SKIP_IDS or not decode_id(i)["event"]:
                continue
            if post is None:
                dropped += 1
            elif post != pre:
                moved += 1
            else:
                continue
            areas.add(decode_id(i)["area"])
        if dropped or moved:
            hits.append({"block": [int(cell[0]), int(cell[1])], "areas": sorted(areas),
                         "tiles_dropped": dropped, "tiles_moved": moved, "refused": bool(dropped)})
    bad = [h for h in hits if h["refused"]]
    if bad and not allow:
        rows = "; ".join(f"[{h['block'][0]}][{h['block'][1]}] {h['tiles_dropped']} tile(s)"
                         + (f" (area(s) {h['areas']})" if h["areas"] else "") for h in bad)
        raise ValueError(
            f"REFUSED: this edit drops or re-cuts walk-on entrance tile(s) -- {rows}. The dispatcher still routes that "
            f"entrance, but its trigger would be gone. Keep the tiles whole (another shape or window), or pass "
            f"allow_entrances / --allow-entrances. Raising or lowering the ground under an entrance is fine. Nothing "
            f"was written.")
    return hits


def park_backup(dest) -> Path:
    """Copy ``dest`` aside as ``<name>.bak-<YYYYmmdd-HHMMSS>`` before an overwrite, adding ``-2``, ``-3``, ... when that
    name is taken (terrain study defect 12: two writes in one wall-clock second shared a name, and the second park
    overwrote the first, losing its bytes 5/5 times). Created exclusively, so a concurrent session cannot clobber it
    either. The suffix stays invisible to the disc mirror's block regex and :func:`existing_overrides`."""
    from datetime import datetime
    dest = Path(dest)
    data = dest.read_bytes()
    base = dest.name + ".bak-" + datetime.now().strftime("%Y%m%d-%H%M%S")
    n = 1
    while True:
        cand = dest.with_name(base if n == 1 else f"{base}-{n}")
        try:
            with open(cand, "xb") as fh:
                fh.write(data)
            return cand
        except FileExistsError:
            n += 1


def fresh_reset_gate(blocks, mod_folder: str, *, disc: int, lod: str = "0_1", game=None, parts=("Terrain",),
                     allow_overwrite: bool = False) -> dict:
    """THE FRESH-RESET GATE (terrain study defects 3-4). The in-place writers stack on what the mod folder holds;
    ``fresh`` re-reads PRISTINE stock instead and so DISCARDS the deployed ``parts`` at ``blocks``. Name every such
    file (``fresh_discards`` / ``fresh_warning``), and REFUSE unless ``allow_overwrite`` when a discarded Terrain
    override carries entrance trigger tiles stock does not: erasing them leaves the world ``.eb`` trigger with no tile
    to fire it, a dead entrance nobody sees until they walk there (the study's S3: a reshape and a retarget each did
    exactly that, silently). Runs before any write. Returns ``{}`` when nothing would be discarded."""
    try:
        discards = existing_overrides(blocks, mod_folder, disc=disc, lod=lod, game=game, parts=parts)
    except config.ConfigError:
        return {}
    if not discards:
        return {}
    out = {"fresh_discards": discards,
           "fresh_warning": (f"--fresh re-reads PRISTINE stock, DISCARDING {len(discards)} deployed override(s) "
                             f"in {mod_folder}: {[Path(p).name for p in discards[:6]]}"
                             + (" ..." if len(discards) > 6 else ""))}
    if "Terrain" not in parts:
        return out
    from .extract import read_block
    lost = {}
    for (x, y) in blocks:
        dest = deployed_override(mod_folder, x, y, disc=disc, lod=lod, part="Terrain", game=game)
        if dest is None:
            continue
        mine = entrance_tags(blockmesh_from_ff9mesh(dest, disc=disc, x=x, y=y, lod=lod))
        try:
            stock = entrance_tags(read_block(x, y, disc=disc, lod=lod, part="terrain", game=game))
        except (ValueError, FileNotFoundError):
            stock = set()
        if mine - stock:
            lost[(x, y)] = sorted(mine - stock)
    if lost:
        out["fresh_lost_entrances"] = {f"{x},{y}": [list(t) for t in g] for (x, y), g in sorted(lost.items())}
        if not allow_overwrite:
            cells = "; ".join(f"block ({x},{y}) cells {[(c[0], c[1]) for c in g]}" for (x, y), g in sorted(lost.items()))
            raise ValueError(
                f"refusing --fresh: it would erase entrance trigger tiles a deploy added ({cells}). Their world .eb "
                f"triggers would stay, with no tile left to fire them: dead entrances. Drop --fresh to edit on top "
                f"of them, or pass --allow-overwrite to discard them anyway (then re-run their world-entrance).")
    return out


#: the world lane's append-only deploy ledger, one JSON line per deploy_override write,
#: living at <game>/<mod_folder>/.ff9world.jsonl. JSONL, not JSON: 18+ concurrent sessions
#: share this install, and append-only single lines avoid the read-modify-write race.
LEDGER_NAME = ".ff9world.jsonl"
_DEPLOY_ARGV: list | None = None
_LEDGER_PIPELINE: dict | None = None


def set_deploy_argv(argv) -> None:
    """Record the CLI invocation once per process; every ledger line carries it. Called by
    ``cli.main`` -- 33 deploy_override call sites read it from here instead of threading a
    parameter through all of them."""
    global _DEPLOY_ARGV
    _DEPLOY_ARGV = list(argv)


class ledger_pipeline:
    """``with ledger_pipeline("world-river", at=[dx, dz]):`` -- every ledger row written inside the block also carries
    ``"pipeline": {"verb": ..., **fields}``, the verb whose pipeline wrote it, beside the process ``argv``. A verb run
    INSIDE another (world-fuse's ``[[river]]`` row runs world-river's) is otherwise ledgered under the outer argv only,
    and the inner verb's ownership read (``river.deploy_ownership``) cannot tell its own bytes. Nesting restores the
    outer tag on exit."""

    def __init__(self, verb: str, **fields):
        self.tag = {"verb": str(verb), **fields}
        self._prev = None

    def __enter__(self):
        global _LEDGER_PIPELINE
        self._prev, _LEDGER_PIPELINE = _LEDGER_PIPELINE, self.tag
        return self

    def __exit__(self, *exc):
        global _LEDGER_PIPELINE
        _LEDGER_PIPELINE = self._prev
        return False


def _pipeline_field() -> dict:
    return {"pipeline": dict(_LEDGER_PIPELINE)} if _LEDGER_PIPELINE else {}


def _ledger_path(mod_root: Path) -> Path:
    return mod_root / LEDGER_NAME


def _ledger_shas(mod_root: Path, disc: int, x: int, y: int, part: str):
    """Every sha256 this install's ledger has recorded for the cell+part, plus the LAST
    full entry (for the refusal message). Missing/empty ledger -> (set(), None)."""
    import json
    p = _ledger_path(mod_root)
    if not p.is_file():
        return set(), None
    shas, last = set(), None
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            e = json.loads(line)
        except ValueError:
            continue                                     # a torn concurrent line never blocks
        if e.get("cell") == [x, y] and e.get("part") == part and e.get("write_disc") == disc:
            shas.add(e.get("sha256"))
            last = e
    return shas, last


def _append_ledger(mod_root: Path, dest: Path, bm, part: str, write_disc: int) -> None:
    import hashlib
    import json
    from datetime import datetime, timezone
    from .. import __version__
    if dest is None or not Path(dest).exists():
        return                                           # a stubbed writer wrote nothing to ledger
    entry = {"cell": [bm.x, bm.y], "part": part, "write_disc": write_disc,
             "read_disc": bm.disc, "sha256": hashlib.sha256(Path(dest).read_bytes()).hexdigest(),
             "kit": __version__, "utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "argv": _DEPLOY_ARGV, **_pipeline_field()}
    with open(_ledger_path(mod_root), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def record_ledger_write(dest, *, cell, part: str, write_disc: int, read_disc=None,
                        mod_root=None) -> None:
    """Ledger a legitimate byte-level rewrite that happens OUTSIDE :func:`deploy_override`
    -- the coastnav topograph stamp and the rim retile patch deployed ``.ff9mesh`` files in
    place, so the on-disk bytes matched no ledger sha and the NEXT ``deploy_override`` at
    that cell+part refused OUR OWN bytes as foreign (found live by the rec-16 compose
    smoke: island mint -> its coastnav stamp -> island re-mint refused). Same row shape as
    the deploy ledger, hashing the post-write bytes; ``mod_root`` is derived from ``dest``
    (the parent of ``FF9_Data``) when not given. A missing ``dest`` is a no-op."""
    import hashlib
    import json
    from datetime import datetime, timezone
    from .. import __version__
    dest = Path(dest)
    if not dest.exists():
        return
    if mod_root is None:
        q = dest.parent
        while q.name and q.name != "FF9_Data":
            q = q.parent
        mod_root = q.parent
    entry = {"cell": [int(cell[0]), int(cell[1])], "part": part, "write_disc": int(write_disc),
             "read_disc": int(write_disc if read_disc is None else read_disc),
             "sha256": hashlib.sha256(dest.read_bytes()).hexdigest(),
             "kit": __version__, "utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "argv": _DEPLOY_ARGV, "via": "record_ledger_write", **_pipeline_field()}
    with open(_ledger_path(Path(mod_root)), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def record_ledger_removal(mod_root, *, cell, part: str, write_disc: int, removed_sha256: str,
                          backup=None) -> None:
    """Ledger a DELETE (``world-river --remove``): the row a later reader needs to know the target is gone on purpose.
    ``sha256`` is ``None`` -- no bytes live there now -- so the removed sha cannot be read as an ownership claim on
    whatever lands there next; ``removed_sha256`` and ``backup`` (the parked copy's name) say what went where."""
    import json
    from datetime import datetime, timezone
    from .. import __version__
    entry = {"cell": [int(cell[0]), int(cell[1])], "part": part, "write_disc": int(write_disc),
             "read_disc": int(write_disc), "sha256": None, "removed_sha256": removed_sha256,
             "backup": None if backup is None else Path(backup).name, "op": "remove",
             "kit": __version__, "utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "argv": _DEPLOY_ARGV, "via": "record_ledger_removal", **_pipeline_field()}
    with open(_ledger_path(Path(mod_root)), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def read_ledger(mod_root) -> list:
    """Every row of ``<mod_root>/.ff9world.jsonl`` in file order; a torn concurrent line is skipped, a missing
    ledger is ``[]``."""
    import json
    p = _ledger_path(Path(mod_root))
    if not p.is_file():
        return []
    rows = []
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict):
            rows.append(e)
    return rows


#: a world file the ledger tracks: a block mesh or its ``Donor.txt`` sidecar anywhere under a disc tree (a parked
#: ``.bak-<ts>`` copy or a ``.promoting`` stage does not end so)
_LEDGERED_FILE = re.compile(r"Disc(\d+)/(?:[^/]+/)*Block\[(\d+)\]\[(\d+)\] (\w+)\.(?:ff9mesh|txt)$")
LEDGER_STATUSES = ("true", "stale", "foreign", "unledgered")


def ledger_audit(mod_root, *, disc: int | None = None) -> list:
    """THE LEDGER AGAINST THE BYTES, file by file: every deployed world file under ``mod_root`` (the block meshes and
    their ``Donor.txt`` sidecars, on every disc tree, or ``disc``'s only), judged by the rows of its OWN
    ``(disc, cell, part)``:
      * ``true``: its last row names its bytes -- what Promote, Revert and the ownership reads
        (``draft._ledger_tags``, ``river.deploy_ownership``) trust;
      * ``stale``: an EARLIER row names them. The file was put back behind the ledger (a backup restored by a plain
        copy: the comp20 bench's R4 revert on 2026-10-06 left 19), so the last row describes bytes that are gone,
        and a Promote would carry them under the wrong writer;
      * ``foreign``: it has rows and none names its bytes (a hand edit, another session);
      * ``unledgered``: no row at all (a pre-ledger deploy).
    Returns ``[{"rel", "disc", "cell", "part", "status", "sha256", "last", "match"}]`` sorted by path; ``last`` is the
    file's last row, ``match`` the latest earlier row naming its bytes (for ``stale``)."""
    import hashlib
    mod_root = Path(mod_root)
    rows: dict = {}
    for e in read_ledger(mod_root):
        try:
            rows.setdefault((int(e["write_disc"]), int(e["cell"][0]), int(e["cell"][1]), str(e["part"])), []).append(e)
        except (KeyError, TypeError, ValueError, IndexError):
            continue                                     # a row of another shape claims no file
    out = []
    root = mod_root / "FF9_Data" / "WorldMap"
    for p in sorted(root.rglob("Block*")) if root.is_dir() else ():
        rel = p.relative_to(mod_root).as_posix()
        m = _LEDGERED_FILE.search(rel)
        if not p.is_file() or not m or (disc is not None and int(m[1]) != disc):
            continue
        key = (int(m[1]), int(m[2]), int(m[3]), m[4])
        sha = hashlib.sha256(p.read_bytes()).hexdigest()
        rs = rows.get(key, [])
        last = rs[-1] if rs else None
        match = None
        if not rs:
            status = "unledgered"
        elif last.get("sha256") == sha:
            status = "true"
        else:
            match = next((e for e in reversed(rs[:-1]) if e.get("sha256") == sha), None)
            status = "stale" if match is not None else "foreign"
        out.append({"rel": rel, "disc": key[0], "cell": (key[1], key[2]), "part": key[3], "status": status,
                    "sha256": sha, "last": last, "match": match})
    return out


def ledger_repair(mod_root, *, disc: int | None = None, audit=None) -> list:
    """Re-ledger every ``stale`` file (:func:`ledger_audit`): append a row naming its bytes NOW, attributed to the
    writer whose bytes they are -- the earlier row's own ``argv`` and ``pipeline`` -- with ``repair`` saying who
    repaired it and which rows it rests on. ``foreign`` and ``unledgered`` files are never touched: no row says whose
    they are, and the ledger does not bless bytes it never saw. The ledger is parked first (:func:`park_backup`);
    returns the rows appended (none when nothing is stale, and then nothing is written)."""
    import json
    from datetime import datetime, timezone
    from .. import __version__
    mod_root = Path(mod_root)
    audit = ledger_audit(mod_root, disc=disc) if audit is None else audit
    stale = [a for a in audit if a["status"] == "stale"]
    if not stale:
        return []
    park_backup(_ledger_path(mod_root))
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    new = []
    for a in stale:
        m, last = a["match"], a["last"]
        entry = {"cell": [a["cell"][0], a["cell"][1]], "part": a["part"], "write_disc": a["disc"],
                 "read_disc": m.get("read_disc", a["disc"]), "sha256": a["sha256"], "kit": __version__, "utc": now,
                 "argv": m.get("argv"), "via": "ledger_repair",
                 **({"pipeline": dict(m["pipeline"])} if m.get("pipeline") else {}),
                 "repair": {"by": _DEPLOY_ARGV, "restored_to_utc": m.get("utc"),
                            "superseded_utc": (last or {}).get("utc")}}
        new.append(entry)
    with open(_ledger_path(mod_root), "a", encoding="utf-8") as fh:
        for entry in new:
            fh.write(json.dumps(entry) + "\n")
    return new


#: the top-level ``ff9mapkit`` options that take a value (``cli.build_parser``; a test pins the two): a recorded argv
#: may lead with them, so the verb is not simply its first token
_TOP_VALUE_OPTS = ("--game", "--mod-folder")


def ledger_verb(argv):
    """The verb a ledger row's ``argv`` ran (``set_deploy_argv`` records ``sys.argv[1:]``): its first token that is
    neither an option nor a top-level option's value. ``None`` when the argv is unrecorded."""
    it = iter(argv or ())
    for tok in it:
        tok = str(tok)
        if tok in _TOP_VALUE_OPTS:
            next(it, None)
        elif not tok.startswith("-"):
            return tok
    return None


def deploy_override(bm, *, mod_folder: str, game=None, lod: str = "0_1", part: str = "Terrain",
                    disc: int | None = None, backup: bool = True,
                    force_overwrite: bool = False) -> Path:
    """Write ``bm`` as a loose ``.ff9mesh`` override into ``<game>/<mod_folder>/<override_relpath>`` -- where the
    custom engine (WorldMeshOverride) picks it up at world load. ``part`` = the block layer (``"Terrain"`` default,
    or ``"Object"`` for the building mesh). The mod_folder must be a stacked ``FolderNames`` entry (e.g.
    ``FF9CustomMap``). Returns the written path.

    THE READ/WRITE DISC SPLIT (Path D). ``bm.disc`` is the disc the mesh was READ from -- the stock tree whose
    real bytes it borrows -- and for ordinary disc-1/4 authoring that is also where it belongs. A Path D world
    keeps ``currentDisc == 1`` (so every GetDisc/vehicle/asset consumer keeps working) but resolves its per-cell
    overrides against a SENTINEL namespace (engine patch s74, ``WorldDiscSpike.SentinelDisc``), so its cells cannot
    collide with real disc-1 edits at the same coords. Pass ``disc=`` to send the write there while the mesh keeps
    borrowing real bytes from ``bm.disc``. Default ``None`` == ``bm.disc`` == byte-identical to previous behaviour.

    This is deliberately THE one write seam rather than retagging ``bm`` at each call site: several builders
    re-wrap a mesh with ``dataclasses.replace(...)`` WITHOUT carrying ``disc`` (e.g. island's ``_cut_plane``), so a
    per-call retag silently loses the target on those paths.

    THE DEPLOY LEDGER + THE OWNERSHIP REFUSAL (audit rec 6; 18+ concurrent sessions share
    ONE install). Every write appends one JSON line to ``<mod_folder>/.ff9world.jsonl``
    (cell, part, discs, sha256, kit version, utc, argv). Before overwriting DIFFERING
    bytes: if the ledger has entries for this cell+part and none matches what is on disk,
    another session or a hand edit owns those bytes -- REFUSE (``force_overwrite=True`` or
    ``$FF9_WORLD_FORCE_OVERWRITE`` overrides). An empty/missing ledger is permissive (the
    bootstrap case). ``backup=True`` parks differing bytes beside the file as
    ``<name>.bak-<ts>`` first (the interior lane's proven naming; backups are invisible to
    the disc mirror and the fuse existing-overrides gate by construction). Mesh bytes are
    untouched -- deploys stay byte-deterministic."""
    import os
    require_block_in_grid(bm.x, bm.y, context=f"deploy_override {part}")
    wdisc = bm.disc if disc is None else int(disc)
    mod_root = config.find_game_path(game) / mod_folder
    dest = mod_root / override_relpath(wdisc, bm.x, bm.y, lod, part)
    if dest.exists():
        cur = dest.read_bytes()
        if cur != ff9mesh_bytes(bm):
            import hashlib
            shas, last = _ledger_shas(mod_root, wdisc, bm.x, bm.y, part)
            cur_sha = hashlib.sha256(cur).hexdigest()
            if shas and cur_sha not in shas and not force_overwrite \
                    and not os.environ.get("FF9_WORLD_FORCE_OVERWRITE"):
                raise ValueError(
                    f"refusing to overwrite {dest.name}: its bytes match no ledger entry -- "
                    f"another session or a hand edit owns them (last ledger write: "
                    f"{(last or {}).get('utc')} argv={(last or {}).get('argv')}). "
                    "Pass force_overwrite=True / set FF9_WORLD_FORCE_OVERWRITE to proceed.")
            if backup:
                park_backup(dest)
    out = write_ff9mesh(bm, dest)
    _append_ledger(mod_root, out, bm, part, wdisc)
    return out


def sample_ground_y(terrain_bm, lx: float, lz: float) -> float:
    """The terrain surface Y at block-LOCAL ``(lx, lz)`` -- the nearest terrain vertex's Y. Used to seat a placed
    building on the ground (both the Terrain and Object meshes live in the block's local frame at ``localPosition=0``,
    so their Y are directly comparable)."""
    best, by = None, 0.0
    for v in terrain_bm.verts:
        d = (v[0] - lx) ** 2 + (v[2] - lz) ** 2
        if best is None or d < best:
            best, by = d, v[1]
    return by


def _convex_hull_xz(pts):
    """2D convex hull (monotone chain) of ``(x, z)`` points, counter-clockwise, no repeated endpoint."""
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def add_solid_base(bm, *, topograph: int = 59, lift: float = 0.5):
    """Append a SOLID collision footprint (the XZ convex hull of ``bm``, fan-triangulated at its lowest Y + ``lift``,
    stamped ``topograph``) so a hollow 3D building blocks like a real town instead of leaving walk-in courtyard
    pockets you get boxed in. The hull FILLS interior gaps (a courtyard, a split between towers), so the whole
    footprint is impassable and the player stops at its edge (they trigger the entrance from OUTSIDE it). The fill
    sits just above the seated base so the engine's down-raycast hits it before the ground. Returns a new merged
    :class:`~ff9mapkit.world.extract.BlockMesh` (same channels as ``bm``)."""
    from .extract import BlockMesh, encode_id, CH_POS, CH_NRM, CH_UV, CH_TAN
    verts = bm.verts
    hull = _convex_hull_xz([(v[0], v[2]) for v in verts])
    if len(hull) < 3:
        return bm
    y = min(v[1] for v in verts) + lift
    idall = float(encode_id(event=0, area=0, topograph=topograph))
    fan_pos, fan_nrm, fan_uv, fan_tan, fan_tris, fan_flat = [], [], [], [], [], []
    vi = 0
    for k in range(1, len(hull) - 1):                     # fan: (hull0, hull_k, hull_{k+1})
        for (hx, hz) in (hull[0], hull[k], hull[k + 1]):
            fan_pos.append([hx, y, hz])
            fan_nrm.append([0.0, 1.0, 0.0])
            fan_uv.append([0.0, 0.0])
            fan_tan.append([idall, 0.0, 0.0, 1.0])
            fan_flat.append(vi); vi += 1
        fan_tris.append([vi - 3, vi - 2, vi - 1])
    off = bm.vcount
    add = {CH_POS: fan_pos, CH_NRM: fan_nrm, CH_UV: fan_uv, CH_TAN: fan_tan}
    chan = {ci: [list(v) for v in bm.chan_arrays[ci]] + [list(v) for v in add.get(ci, [])] for ci in bm.channels}
    flat = list(bm.flat_index) + [i + off for i in fan_flat]
    tris = [list(t) for t in bm.tris] + [[a + off, b + off, c + off] for (a, b, c) in fan_tris]
    return BlockMesh(name=bm.name, disc=bm.disc, x=bm.x, y=bm.y, lod=bm.lod, vcount=off + vi, stride=bm.stride,
                     channels=dict(bm.channels), chan_arrays=chan, flat_index=flat, tris=tris,
                     raw_vbuf=b"", raw_ibuf=b"", use32=True, submeshes=[])


def flat_block_mesh(*, disc: int = 1, x: int = 0, y: int = 0, seg: int = 8, topograph: int = 0,
                    height: float = 0.0, lod: str = "0_1"):
    """Build a fresh FLAT, WALKABLE terrain :class:`~ff9mapkit.world.extract.BlockMesh` filling one 64x64 block in
    LOCAL space (verts x[0,64] z[-64,0], Y=``height``) -- the primitive for RECLAIMING an OCEAN cell as land, where
    there is no stock terrain mesh to :func:`deform_radial`. (The ``s34`` engine Path-D divert routes a designated sea
    cell onto a land donor prefab so ``RegisterBlockComponent`` swaps THIS override in as its Terrain render+walkmesh.)

    ``seg`` x ``seg`` quads, two triangles each, emitted as FRESH verts per triangle (the stock world blocks are
    flat/unindexed: ``vcount == indexCount``; sharing verts would desync the index buffer -> garbage cross-cell faces).
    Every triangle's ``tangent.x`` = ``encode_id(topograph=topograph)`` so the whole cell is one walkable topograph
    (default **0** = plains, the most-common on-foot-walkable real-land face; the mask 0x0010667F/0xD8FF3CFF admits it,
    topo 49/58/59 do NOT). Stored normals are (0,1,0); UVs are [0,0] -> stamp real atlas UVs with
    :func:`ff9mapkit.world.palette.apply_palette_uvs` before deploy.

    WINDING is what makes it walkable, NOT the stored normal: the engine's up-facing walkmesh filter tests the
    GEOMETRIC triangle normal ``Cross(v1-v0, v2-v0)`` (``WMBlock.cs:70`` builds it, ``WMPhysics.cs:22`` rejects any
    tri with ``Dot(up, n) <= 0.1``). These two tris per quad wind so that geometric normal is **+Y** (verified: for a
    flat tri the normal Y = ``e1.z*e2.x - e1.x*e2.z``; both windings below give ``+step^2``)."""
    from .extract import BlockMesh, encode_id, CH_POS, CH_NRM, CH_UV, CH_TAN
    idall = float(encode_id(event=0, area=0, topograph=topograph))
    step = 64.0 / seg                                       # fixed 64u overworld block (extract.BLOCK_SIZE)
    pos, nrm, uv, tan, flat, tris = [], [], [], [], [], []
    vi = 0

    def emit(px, pz):
        nonlocal vi
        pos.append([px, height, pz]); nrm.append([0.0, 1.0, 0.0])
        uv.append([0.0, 0.0]); tan.append([idall, 0.0, 0.0, 1.0])
        flat.append(vi); vi += 1

    for i in range(seg):
        for j in range(seg):
            x0, x1 = i * step, (i + 1) * step
            z0, z1 = -j * step, -(j + 1) * step                 # z0 nearer 0, z1 more negative (grid marches -Z)
            c00, c10, c11, c01 = (x0, z0), (x1, z0), (x1, z1), (x0, z1)
            for (a, b, c) in ((c00, c11, c01), (c00, c10, c11)):   # both UP-wound (+Y geometric normal)
                base = vi
                emit(*a); emit(*b); emit(*c)
                tris.append([base, base + 1, base + 2])
    chan = {CH_POS: pos, CH_NRM: nrm, CH_UV: uv, CH_TAN: tan}
    channels = {CH_POS: (0, 3), CH_NRM: (12, 3), CH_UV: (24, 2), CH_TAN: (32, 4)}
    return BlockMesh(name=f"Block[{x}][{y}] Terrain", disc=disc, x=x, y=y, lod=lod, vcount=vi, stride=48,
                     channels=channels, chan_arrays=chan, flat_index=flat, tris=tris,
                     raw_vbuf=b"", raw_ibuf=b"", use32=True, submeshes=[])


def island_block_mesh(*, disc: int = 1, x: int = 0, y: int = 0, water_dirs, seg: int = 10, height: float = 6.0,
                       beach: float = 22.0, grass_topo: int = 0, shore_topo: int = 20, shore_frac: float = 0.30,
                       shore_dip: float = 0.0, lod: str = "0_1"):
    """Synthesize ONE block of a NATURAL island (vs :func:`flat_block_mesh`'s bare slab): a walkable GRASS plateau at
    ``Y=height`` that ramps DOWN to the waterline on each WATER-facing edge, textured GREEN GRASS (``grass_topo`` 0 --
    the atlas green tile, verified by sampling atlas pixel colors) on the flat top and TAN SAND (``shore_topo`` 20) on
    the low ring, so it reads as a grassy island with a sandy beach. Both topographs are WALKABLE (the player can walk
    the whole island down to the waterline; the surrounding stock sea is the wall). NOTE the atlas has no bright-white
    sand tile (real FF9 white beaches are a sea-side foam effect); topo 20 is the sandiest walkable land tile.

    ``water_dirs`` = the grid dirs (subset of ``{(-1,0),(1,0),(0,1),(0,-1)}``) whose neighbour is OPEN WATER for this
    cell; an INTERIOR island cell passes an EMPTY set -> a flat plateau (no beach). A vertex's Y ramps from ``shore_dip``
    (just under the sea, at a water edge) up to ``height`` over ``beach`` units inland -- so edges DIP under the water
    for a seamless blend and the top is a walkable plateau. ``shore_frac`` = the fraction of ``height`` below which a
    face is textured shore/sand (the beach band width). WINDING gives the +Y geometric normal regardless of the height
    profile (normal.y = e1.z*e2.x - e1.x*e2.z depends only on XZ), so every ramp face stays walkable + up-facing; a gentle
    ramp keeps ``Dot(up, n) > 0.1``. Call :func:`recompute_normals` after for correct slope shading."""
    from .extract import BlockMesh, encode_id, CH_POS, CH_NRM, CH_UV, CH_TAN
    wd = set(tuple(d) for d in water_dirs)
    idg, ids = float(encode_id(topograph=grass_topo)), float(encode_id(topograph=shore_topo))
    step = 64.0 / seg

    def edge_dist(lx, lz, d):                                # world-XZ distance from (lx,lz) to this cell edge
        if d == (-1, 0):
            return lx                                        # west edge local x=0
        if d == (1, 0):
            return 64.0 - lx                                 # east edge local x=64
        if d == (0, -1):
            return -lz                                       # north edge local z=0 (lz in [-64,0])
        return lz + 64.0                                     # south edge local z=-64

    def hgt(lx, lz):
        if not wd:
            return height                                    # interior cell -> flat plateau
        m = min(edge_dist(lx, lz, d) for d in wd)
        return shore_dip + (height - shore_dip) * max(0.0, min(1.0, m / beach))

    shore_y = height * shore_frac
    pos, nrm, uv, tan, flat, tris = [], [], [], [], [], []
    vi = 0

    def emit(px, pz, idall):
        nonlocal vi
        pos.append([px, hgt(px, pz), pz]); nrm.append([0.0, 1.0, 0.0])
        uv.append([0.0, 0.0]); tan.append([idall, 0.0, 0.0, 1.0])
        flat.append(vi); vi += 1

    for i in range(seg):
        for j in range(seg):
            x0, x1 = i * step, (i + 1) * step
            z0, z1 = -j * step, -(j + 1) * step
            c00, c10, c11, c01 = (x0, z0), (x1, z0), (x1, z1), (x0, z1)
            cy = 0.25 * (hgt(*c00) + hgt(*c10) + hgt(*c11) + hgt(*c01))    # quad mean height -> shore vs grass
            idall = ids if cy < shore_y else idg
            for (a, b, c) in ((c00, c11, c01), (c00, c10, c11)):           # both UP-wound (+Y geometric normal)
                base = vi
                emit(*a, idall); emit(*b, idall); emit(*c, idall)
                tris.append([base, base + 1, base + 2])
    chan = {CH_POS: pos, CH_NRM: nrm, CH_UV: uv, CH_TAN: tan}
    channels = {CH_POS: (0, 3), CH_NRM: (12, 3), CH_UV: (24, 2), CH_TAN: (32, 4)}
    bm = BlockMesh(name=f"Block[{x}][{y}] Terrain", disc=disc, x=x, y=y, lod=lod, vcount=vi, stride=48,
                   channels=channels, chan_arrays=chan, flat_index=flat, tris=tris,
                   raw_vbuf=b"", raw_ibuf=b"", use32=True, submeshes=[])
    recompute_normals(bm)                                    # slope shading (winding already gives up-facing geom normal)
    return bm


def cliff_block_mesh(*, disc: int = 1, x: int = 0, y: int = 0, cliff_dirs, seg: int = 10, land_height: float = 3.2,
                     rim_run: float = 1.0, roll_amp: float = 0.6, land_topo: int = 0, cliff_topo: int = 58,
                     profile_pow: float = 1.0, lod: str = "0_1"):
    """Synthesize ONE block of a CLIFF-walled island: a walkable rolling land top at ~``land_height`` that drops to the
    waterline (``Y=0``) via a STEEP near-vertical ROCK WALL on each cliff-facing edge -- the FAITHFUL real cliff profile
    (survey of 208 real cliffs 2026-07-06: 100% of face tris >45deg, median **72deg**; rim height median ~3.7u but the
    interior land you STAND on is median ~3.1u, hence the ``3.2`` default -- a 4u mesa reads too high). The wall angle
    is ``atan(land_height/rim_run)`` (3.2/1.0 -> ~73deg); keep ``rim_run ~ land_height/3.1`` to hold the real angle.
    NOT :func:`island_block_mesh`'s gentle grid-smeared apron (24deg over 9u -- the wrong shape).

    THE KEY: the wall is SHARP because a vertex ROW is placed EXACTLY ``rim_run`` inside each cliff border (a
    NON-UNIFORM grid), so the full drop lands in one ~1.2u band instead of smearing across a uniform 6.4u grid quad.
    ``cliff_dirs`` = the grid dirs whose neighbour is open water (subset of ``{(-1,0),(1,0),(0,1),(0,-1)}``); an EMPTY
    set = a flat-topped interior cell (no wall). The wall tris carry ``cliff_topo`` (58, on-foot BLOCKED -- the player
    stops at the rim) for :func:`ff9mapkit.world.terrain._apply_cliff_rock_uvs` to texture grey rock; the top carries
    ``land_topo`` (0 = plains). A 74deg wall's geometric normal still has ``n.y = cos(74) ~ 0.28 > 0.1`` so it survives
    the engine's up-facing walkmesh filter (renders + collides); topo 58 is what blocks foot traffic, not the slope.

    CORNERS ARE TEAR-FREE: with a grid line at ``rim_run`` on BOTH cliff axes, the corner quad has three ``Y=0`` corners
    + one raised inner corner, so its two triangles share the low->high diagonal -- no mid-quad crease to split
    inconsistently (the exact failure mode of ``island_block_mesh``'s ``min()``-sampled ramp, which put the diagonal
    crease INSIDE a quad -> the triangular gaps). ``roll_amp`` undulation fades in PAST the rim (0 at the wall top) so
    the wall top stays a clean uniform line while the interior rolls like real land. Heights are a pure function of
    world XZ (coincident corners get identical Y) -> watertight. Call sequence mirrors island_block_mesh (winding gives
    the +Y geometric normal; :func:`recompute_normals` runs at the end for slope shading)."""
    from .extract import BlockMesh, encode_id, CH_POS, CH_NRM, CH_UV, CH_TAN
    cd = set(tuple(d) for d in cliff_dirs)
    idL, idC = float(encode_id(topograph=land_topo)), float(encode_id(topograph=cliff_topo))

    def axis(lo, hi, cliff_lo, cliff_hi):                    # grid lines + a rim inset line on each cliff border
        lines = {lo + (hi - lo) * f / seg for f in range(seg + 1)}
        if cliff_lo:
            lines.add(lo + rim_run)
        if cliff_hi:
            lines.add(hi - rim_run)
        return sorted(lines)

    xs = axis(0.0, 64.0, (-1, 0) in cd, (1, 0) in cd)        # west border x=0, east x=64
    zs = axis(-64.0, 0.0, (0, 1) in cd, (0, -1) in cd)       # south border z=-64, north z=0

    def inset(lx, lz):                                       # world-XZ distance INWARD from the nearest cliff border
        ds = []
        if (-1, 0) in cd:
            ds.append(lx)                                    # from west (x=0)
        if (1, 0) in cd:
            ds.append(64.0 - lx)                             # from east (x=64)
        if (0, -1) in cd:
            ds.append(-lz)                                   # from north (z=0)
        if (0, 1) in cd:
            ds.append(lz + 64.0)                             # from south (z=-64)
        return min(ds) if ds else rim_run + 10.0

    def hgt(lx, lz):
        ins = inset(lx, lz)
        t = max(0.0, min(1.0, ins / rim_run))
        base = land_height * (t ** profile_pow)              # 0 at the border -> land_height at the rim (steep wall)
        rw = max(0.0, min(1.0, (ins - rim_run) / 6.0))       # fade the roll in past the rim (0 at the wall top)
        return base + roll_amp * math.sin(lx * 0.19 + 0.7) * math.cos(lz * 0.17 + 0.3) * rw

    pos, nrm, uv, tan, flat, tris = [], [], [], [], [], []
    vi = 0

    def emit(px, pz, idall):
        nonlocal vi
        pos.append([px, hgt(px, pz), pz]); nrm.append([0.0, 1.0, 0.0])
        uv.append([0.0, 0.0]); tan.append([idall, 0.0, 0.0, 1.0])
        flat.append(vi); vi += 1

    for ix in range(len(xs) - 1):
        for iz in range(len(zs) - 1):
            x0, x1 = xs[ix], xs[ix + 1]
            z0, z1 = zs[iz + 1], zs[iz]                       # z0 nearer 0, z1 more negative (island_block_mesh winding)
            c00, c10, c11, c01 = (x0, z0), (x1, z0), (x1, z1), (x0, z1)
            is_wall = any(inset(cx, cz) < rim_run - 1e-6 for (cx, cz) in (c00, c10, c11, c01))
            idall = idC if is_wall else idL
            for (a, b, c) in ((c00, c11, c01), (c00, c10, c11)):   # both UP-wound (+Y geometric normal)
                base = vi
                emit(*a, idall); emit(*b, idall); emit(*c, idall)
                tris.append([base, base + 1, base + 2])
    chan = {CH_POS: pos, CH_NRM: nrm, CH_UV: uv, CH_TAN: tan}
    channels = {CH_POS: (0, 3), CH_NRM: (12, 3), CH_UV: (24, 2), CH_TAN: (32, 4)}
    bm = BlockMesh(name=f"Block[{x}][{y}] Terrain", disc=disc, x=x, y=y, lod=lod, vcount=vi, stride=48,
                   channels=channels, chan_arrays=chan, flat_index=flat, tris=tris,
                   raw_vbuf=b"", raw_ibuf=b"", use32=True, submeshes=[])
    recompute_normals(bm)
    return bm


def _hash01(seed: float, k: float) -> float:
    """Deterministic pseudo-random in [0,1) (shader-style frac(sin(...))*C) -- gives each cell a distinct but
    REPRODUCIBLE blob (no RNG, which the workflow/resume sandbox forbids)."""
    v = math.sin(seed * 12.9898 + k * 78.233) * 43758.5453
    return v - math.floor(v)


def blob_outline(cx: float, cz: float, *, base_radius: float = 24.0, n: int = 96, seed: float = 0.0,
                 undulation: float = 0.11, n_corners: int = 3, corner_strength: float = 0.26):
    """A SMOOTH star-convex closed outline (a perturbed circle) tuned to FF9's measured coastline shape language:
    gentle ~25u-radius curves (44% of a real coast is <20deg/8u turns) with a FEW sharper corners (15% at 45-80deg,
    7% acute). ``R(theta) = base_radius * PROD(1 + a_f sin(f theta + p))`` over low frequencies f=2..5 (the gentle
    undulation) times a few localized angular dents (the corners). Returns ``(pts, radii)`` -- ``n`` ``(x, z)`` points
    CCW around the centre ``(cx, cz)`` + the per-angle radius. ``R`` is single-valued in theta so the outline is always
    star-convex from the centre (the polar mesh in :func:`blob_cliff_block_mesh` fans from there without fold-over).
    Deterministic per ``seed`` -> a distinct island shape per cell."""
    comps = [(f, undulation * (0.45 + 0.55 * _hash01(seed, 3 * f)) / f, 2.0 * math.pi * _hash01(seed, 3 * f + 1))
             for f in (2, 3, 4, 5)]                          # low-freq undulation (amplitude ~1/f keeps it gentle)
    corners = [(2.0 * math.pi * _hash01(seed, 50 + c), corner_strength * (0.55 + 0.45 * _hash01(seed, 60 + c)),
                0.09 + 0.05 * _hash01(seed, 70 + c)) for c in range(n_corners)]   # (angle, depth, width) dents
    pts, radii = [], []
    for i in range(n):
        th = 2.0 * math.pi * i / n
        r = base_radius
        for (f, a, p) in comps:
            r *= (1.0 + a * math.sin(f * th + p))
        for (cth, cs, cw) in corners:
            d = abs(((th - cth + math.pi) % (2.0 * math.pi)) - math.pi)     # angular distance to the corner
            r *= (1.0 - cs * math.exp(-(d / cw) ** 2))                       # a narrow dent -> a sharper turn (a corner)
        radii.append(r)
        pts.append((cx + r * math.cos(th), cz + r * math.sin(th)))
    return pts, radii


def multi_blob_outline(cx: float, cz: float, *, lobes: int = 3, base_radius: float = 26.0, spread: float = 0.55,
                       n: int = 160, seed: float = 0.0, undulation: float = 0.09, smooth: int = 2,
                       n_corners: int = 2, corner_strength: float = 0.22, ripple: float = 0.022):
    """An ASYMMETRIC multi-lobe island outline -- the union of ``lobes`` offset circles sampled radially
    from the shared centre, then gently undulated and lightly smoothed. Where :func:`blob_outline` reads
    as a regular perturbed circle (its fixed low-frequency harmonics make symmetric-looking dips), the
    lobe UNION gives what real FF9 landmasses have: elongation, bulges, concave WAISTS between lobes, and
    natural corner creases where lobe arcs meet -- while every local curve stays a gentle circular arc in
    the measured shape language (med turn 22 deg/8u, ~15%% corners). ``spread`` scales the lobe-centre
    scatter (kept under the lobe radii so the union stays star-convex from the centre -- the wall/grass
    builders need a single-valued outline). Returns ``(pts, radii)`` like :func:`blob_outline`;
    deterministic per ``seed``."""
    offs = []
    for k in range(max(1, lobes)):
        ang = 2.0 * math.pi * _hash01(seed, 100 + 7 * k)
        mag = spread * base_radius * (0.35 + 0.65 * _hash01(seed, 101 + 7 * k))
        rad = base_radius * (0.62 + 0.55 * _hash01(seed, 102 + 7 * k))
        offs.append((mag * math.cos(ang), mag * math.sin(ang), rad))
    comps = [(f, undulation * (0.45 + 0.55 * _hash01(seed, 3 * f)) / f, 2.0 * math.pi * _hash01(seed, 3 * f + 1))
             for f in (2, 3, 5)]                             # gentle wobble on top of the lobe union
    comps += [(f, ripple * (0.5 + 0.5 * _hash01(seed, 5 * f)), 2.0 * math.pi * _hash01(seed, 5 * f + 1))
              for f in (9, 13, 17)]                          # 8u-scale ripple (real med turn ~22deg; big radii need it)
    corners = [(2.0 * math.pi * _hash01(seed, 150 + c), corner_strength * (0.55 + 0.45 * _hash01(seed, 160 + c)),
                0.08 + 0.05 * _hash01(seed, 170 + c)) for c in range(max(0, n_corners))]
    radii = []
    for i in range(n):
        th = 2.0 * math.pi * i / n
        dx, dz = math.cos(th), math.sin(th)
        r = 0.0
        for (ox, oz, R) in offs:                             # farthest ray-circle exit = the union boundary
            proj = ox * dx + oz * dz
            q2 = ox * ox + oz * oz - proj * proj
            if q2 <= R * R:
                t = proj + math.sqrt(R * R - q2)
                if t > r:
                    r = t
        if r <= 0.0:                                         # centre outside every lobe: degenerate seed -> a floor
            r = 0.3 * base_radius
        for (f, a, p) in comps:
            r *= (1.0 + a * math.sin(f * th + p))
        for (cth, cs, cw) in corners:                        # a few localized dents = real 45-80deg headland corners
            d = abs(((th - cth + math.pi) % (2.0 * math.pi)) - math.pi)
            r *= (1.0 - cs * math.exp(-(d / cw) ** 2))
        radii.append(r)
    for _ in range(max(0, smooth)):                          # soften the union creases to real-corner grade
        radii = [(radii[i - 1] + 2.0 * radii[i] + radii[(i + 1) % n]) / 4.0 for i in range(n)]
    pts = [(cx + radii[i] * math.cos(2.0 * math.pi * i / n), cz + radii[i] * math.sin(2.0 * math.pi * i / n))
           for i in range(n)]
    return pts, radii


def outline_shape_stats(pts, *, step: float = 8.0) -> dict:
    """FF9's measured coastline SHAPE-LANGUAGE stats for an outline: resample the closed loop at ``step``
    arc-length, then bin the turn angles (real disc-1 coasts: med 22 deg, gentle(<20) 44%%, mild 32%%,
    corner(45-80) 15%%, acute(>=80) 7%%). Use as a gate on generated coastlines: a shape whose stats sit
    inside the real distribution reads like an FF9 landmass."""
    per = [math.hypot(pts[(i + 1) % len(pts)][0] - pts[i][0], pts[(i + 1) % len(pts)][1] - pts[i][1])
           for i in range(len(pts))]
    total = sum(per)
    res = []
    target = 0.0
    acc = 0.0
    i = 0
    while target < total and len(res) < 4096:
        while acc + per[i] < target:
            acc += per[i]
            i = (i + 1) % len(pts)
        t = (target - acc) / per[i] if per[i] > 1e-9 else 0.0
        a, b = pts[i], pts[(i + 1) % len(pts)]
        res.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
        target += step
    turns = []
    m = len(res)
    for j in range(m):
        p0, p1, p2 = res[j - 1], res[j], res[(j + 1) % m]
        a1 = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
        a2 = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
        d = abs((a2 - a1 + math.pi) % (2.0 * math.pi) - math.pi)
        turns.append(math.degrees(d))
    turns_sorted = sorted(turns)
    nT = len(turns) or 1
    return {"med_turn": turns_sorted[nT // 2] if turns else 0.0,
            "max_turn": turns_sorted[-1] if turns else 0.0,
            "gentle": sum(1 for t in turns if t < 20) / nT,
            "mild": sum(1 for t in turns if 20 <= t < 45) / nT,
            "corner": sum(1 for t in turns if 45 <= t < 80) / nT,
            "acute": sum(1 for t in turns if t >= 80) / nT,
            "perimeter": total}


def blob_cliff_block_mesh(*, disc: int = 1, x: int = 0, y: int = 0, seg_ang: int = 96, rings: int = 4,
                          land_height: float = 3.2, rim_run: float = 1.0, roll_amp: float = 0.6,
                          base_radius: float = 24.0, undulation: float = 0.11, seed=None,
                          land_topo: int = 0, cliff_topo: int = 58, submerge: bool = True,
                          submerge_topo: int = 57, submerge_y: float = -0.6, lod: str = "0_1"):
    """Synthesize a ROUNDED cliff island whose coastline is a SMOOTH ORGANIC curve (:func:`blob_outline`) instead of the
    64u CELL RECTANGLE -- the faithful move away from the axis-aligned square (real FF9 coasts are gentle ~25u-radius
    curves + occasional corners, NOT rectangles; the hard 90deg cell corners were also where the rock UVs warped). A
    POLAR mesh: a rolling walkable land top (``land_topo`` 0) fanned from the cell centre out to a rim ring inset
    ``rim_run`` inside the outline, then a STEEP rock WALL band (``cliff_topo`` 58) dropping from the rim (``land_height``)
    to the outline at the waterline (``Y=0``) -- the same ~73deg wall as :func:`cliff_block_mesh` but following the
    curve. Returns ``(bm, outline)``; the caller stamps the top via the palette then :func:`...terrain._apply_cliff_rock_uvs`
    with ``outline`` so the rock U runs along the smooth curve's ARC-LENGTH (no corner to stretch). ``seed`` defaults to
    a hash of the cell so each island is a distinct reproducible shape. Winding is auto-oriented to +Y (walkable)."""
    from .extract import BlockMesh, encode_id, CH_POS, CH_NRM, CH_UV, CH_TAN
    cx, cz = 32.0, -32.0                                     # cell centre (local frame x[0,64], z[-64,0])
    if seed is None:
        seed = float((int(x) * 73856093) ^ (int(y) * 19349663) & 0x7FFFFFFF)
    outline, radii = blob_outline(cx, cz, base_radius=base_radius, n=seg_ang, seed=float(seed), undulation=undulation)
    idL, idC = float(encode_id(topograph=land_topo)), float(encode_id(topograph=cliff_topo))

    def roll(px, pz, t):                                     # gentle undulation, faded to 0 near the rim (clean wall top)
        fade = min(1.0, max(0.0, (1.0 - t) / 0.25))
        return roll_amp * math.sin(px * 0.19 + 0.7) * math.cos(pz * 0.17 + 0.3) * fade

    def interior_xy(i, k):                                   # ring k (0=centre .. rings=rim), angle i
        th = 2.0 * math.pi * i / seg_ang
        rrim = max(0.0, radii[i] - rim_run)
        t = k / rings
        rad = rrim * t
        px, pz = cx + rad * math.cos(th), cz + rad * math.sin(th)
        return px, land_height + roll(px, pz, t), pz

    def wall_xy(i):                                          # the outline point (wall base at the waterline)
        return outline[i][0], 0.0, outline[i][1]

    pos, nrm, uv, tan, flat, tris = [], [], [], [], [], []
    vi = 0

    def emit(p, idall):
        nonlocal vi
        pos.append([p[0], p[1], p[2]]); nrm.append([0.0, 1.0, 0.0])
        uv.append([0.0, 0.0]); tan.append([idall, 0.0, 0.0, 1.0])
        flat.append(vi); vi += 1

    center = (cx, land_height + roll(cx, cz, 0.0), cz)
    for i in range(seg_ang):
        j = (i + 1) % seg_ang
        # centre fan (ring 0 is the single centre point -> triangles to ring 1)
        base = vi
        emit(center, idL); emit(interior_xy(i, 1), idL); emit(interior_xy(j, 1), idL)
        tris.append([base, base + 1, base + 2])
        # interior quad bands (ring 1 .. rings)
        for k in range(1, rings):
            a, b = interior_xy(i, k), interior_xy(i, k + 1)
            c, d = interior_xy(j, k + 1), interior_xy(j, k)
            for (p, q, r) in ((a, b, c), (a, c, d)):
                base = vi
                emit(p, idL); emit(q, idL); emit(r, idL)
                tris.append([base, base + 1, base + 2])
        # wall band: rim ring (k=rings, land_height) -> outline (Y=0), topo cliff
        a, b = interior_xy(i, rings), wall_xy(i)
        c, d = wall_xy(j), interior_xy(j, rings)
        for (p, q, r) in ((a, b, c), (a, c, d)):
            base = vi
            emit(p, idC); emit(q, idC); emit(r, idC)
            tris.append([base, base + 1, base + 2])

    # SUBMERGED sea-floor fill OUTSIDE the island (topo 57 = boat-water, just BELOW the Y=0 sea render) so the WHOLE
    # cell has Terrain: the s34 land-override gate + a walkmesh under the entire cell (robust player placement, no void)
    # -- the island pokes above; the deploy_island_sea Sea4 at Y=0 hides the floor. (The proven coast recipe: island
    # land + submerged floor + Sea4.)
    if submerge:
        idW = float(encode_id(topograph=submerge_topo))
        sub_seg = 12
        step = 64.0 / sub_seg
        two_pi = 2.0 * math.pi

        def radius_at(th):                                   # outline radius at angle th (interp the per-angle radii)
            t = (th % two_pi) / two_pi * seg_ang
            i0 = int(t) % seg_ang
            f = t - int(t)
            return radii[i0] * (1.0 - f) + radii[(i0 + 1) % seg_ang] * f

        for gi in range(sub_seg):
            for gj in range(sub_seg):
                x0, x1 = gi * step, (gi + 1) * step
                z0, z1 = -gj * step, -(gj + 1) * step
                mcx, mcz = (x0 + x1) / 2.0, (z0 + z1) / 2.0
                if math.hypot(mcx - cx, mcz - cz) < radius_at(math.atan2(mcz - cz, mcx - cx)) + 2.0:
                    continue                                 # under/near the island disk -> skip (the disk covers it)
                c00, c10, c11, c01 = (x0, z0), (x1, z0), (x1, z1), (x0, z1)
                for (p, q, r) in ((c00, c11, c01), (c00, c10, c11)):
                    base = vi
                    emit((p[0], submerge_y, p[1]), idW); emit((q[0], submerge_y, q[1]), idW); emit((r[0], submerge_y, r[1]), idW)
                    tris.append([base, base + 1, base + 2])

    # orient EVERY tri to a +Y geometric normal (walkability) -- per-tri, since the polar disk + the grid submerge fill
    # have different natural windings (an all-or-nothing flip would leave one group down-facing).
    for t in tris:
        a, b, c = pos[t[0]], pos[t[1]], pos[t[2]]
        if (b[2] - a[2]) * (c[0] - a[0]) - (b[0] - a[0]) * (c[2] - a[2]) < 0:   # Cross(e1,e2).y < 0 -> flip
            t[1], t[2] = t[2], t[1]
    flat = [i for t in tris for i in t]                     # re-flatten AFTER the flip -- tris is authoritative,
                                                              # flat_index (what write_ff9mesh serializes) must mirror it

    chan = {CH_POS: pos, CH_NRM: nrm, CH_UV: uv, CH_TAN: tan}
    channels = {CH_POS: (0, 3), CH_NRM: (12, 3), CH_UV: (24, 2), CH_TAN: (32, 4)}
    bm = BlockMesh(name=f"Block[{x}][{y}] Terrain", disc=disc, x=x, y=y, lod=lod, vcount=vi, stride=48,
                   channels=channels, chan_arrays=chan, flat_index=flat, tris=tris,
                   raw_vbuf=b"", raw_ibuf=b"", use32=True, submeshes=[])
    recompute_normals(bm)
    return bm, outline


def tri_soup_block_mesh(triangles, *, name, disc: int = 1, x: int = 0, y: int = 0, lod: str = "0_1",
                        normal=(0.0, 1.0, 0.0)):
    """Build a :class:`~ff9mapkit.world.extract.BlockMesh` from a triangle SOUP -- ``triangles`` is a list of triangles,
    each a 3-list of ``((px, py, pz), (u, v))`` (position, uv) vertex pairs in the block's LOCAL frame. Verts are
    emitted FRESH per triangle (unindexed: ``vcount == indexCount``, matching the stock world blocks -- sharing verts
    would desync the flat index buffer). Every vertex gets the fixed ``normal`` and a trivial tangent ``[1,0,0,1]`` (no
    IDALL): this is a RENDER sub-mesh (a water / decor layer), NOT the collision Terrain (whose walkability comes from
    :func:`flat_block_mesh`'s winding + topograph). The overworld water synthesizer (:mod:`ff9mapkit.world.water`) emits
    its Sea3/Sea5/Sea4 layers through this."""
    from .extract import BlockMesh, CH_POS, CH_NRM, CH_UV, CH_TAN
    nx, ny, nz = normal
    pos, nrm, uv, tan = [], [], [], []
    for tri in triangles:
        for (p, t) in tri:
            pos.append([float(p[0]), float(p[1]), float(p[2])]); nrm.append([nx, ny, nz])
            uv.append([float(t[0]), float(t[1])]); tan.append([1.0, 0.0, 0.0, 1.0])
    n = len(pos)
    return BlockMesh(name=name, disc=disc, x=x, y=y, lod=lod, vcount=n, stride=48,
                     channels={CH_POS: (0, 3), CH_NRM: (12, 3), CH_UV: (24, 2), CH_TAN: (32, 4)},
                     chan_arrays={CH_POS: pos, CH_NRM: nrm, CH_UV: uv, CH_TAN: tan},
                     flat_index=list(range(n)), tris=[[3 * k, 3 * k + 1, 3 * k + 2] for k in range(n // 3)],
                     raw_vbuf=b"", raw_ibuf=b"", use32=True, submeshes=[])


def stub_terrain_mesh(*, disc: int = 1, x: int = 0, y: int = 0, lod: str = "0_1"):
    """A provably-harmless DIVERT-ARM Terrain stub -- ONE zero-area triangle (3 identical verts),
    ``tangent.x = 4078`` (:data:`ff9mapkit.world.placement.IDALL_SKIP`, so the engine's triangle filter
    skips it before intersection), ``flags = 7`` (verts==idx==3, tangents present so WMPhysics can never
    IndexOutOfRange even if it WERE walkmeshed).

    THE DIVERT-ARM (the (11,19) water-only-cell fix, in-game proven 2026-07-20 -- coast memory
    ``project-ff9-overworld-coast-mosaic`` THE DIVERT-ARM LAW): the s34 sea->land divert fires only when
    ``WorldMeshOverride.HasLandOverride`` (a bare ``File.Exists`` on ``Block[x][y] Terrain.ff9mesh``) is
    true.  A WATER-ONLY carry (a donor with no Terrain transform) emits no Terrain override, so the divert
    never arms, the cell loads the generic ``SeaBlockPrefab`` (whose only transform is ``Sea4``), and any
    OTHER sea layer (Sea3/Sea5) is silently dropped = holes + a black/pale void.  This stub's ONLY job is
    to make ``HasLandOverride`` true and arm the divert, so the donor prefab's OWN Sea3/Sea4/Sea5
    transforms each bind their override with their own material.  It is NEVER bound as geometry: a
    water-only donor prefab has no ``TerrainForm1``, so ``LoadBlock``'s ``if (prefab.TerrainForm1)`` branch
    is false and ``TryLoad(...Terrain)`` is never called -- it is read only by ``HasLandOverride``'s
    ``File.Exists``.  Pair it with a ``Donor.txt`` naming the water-only donor block."""
    from .extract import BlockMesh, CH_POS, CH_NRM, CH_UV, CH_TAN
    v = [32.0, -100.0, -32.0]                                 # cell centre, deep Y (never hit anyway)
    return BlockMesh(name=f"Block[{x}][{y}] Terrain", disc=disc, x=x, y=y, lod=lod, vcount=3, stride=48,
                     channels={CH_POS: (0, 3), CH_NRM: (12, 3), CH_UV: (24, 2), CH_TAN: (32, 4)},
                     chan_arrays={CH_POS: [list(v), list(v), list(v)], CH_NRM: [[0.0, 1.0, 0.0]] * 3,
                                  CH_UV: [[0.0, 0.0]] * 3, CH_TAN: [[4078.0, 0.0, 0.0, 1.0]] * 3},
                     flat_index=[0, 1, 2], tris=[[0, 1, 2]], raw_vbuf=b"", raw_ibuf=b"", use32=True, submeshes=[])


def hidden_block_mesh(*, name, disc: int = 1, x: int = 0, y: int = 0, lod: str = "0_1", y_depth: float = -80.0,
                      normal=(0.0, 1.0, 0.0)):
    """A single degenerate (near-zero-area) triangle far below the world at ``y_depth`` -- deploys as a sub-mesh override
    that renders NOTHING. Used to BLANK a donor block's sub-mesh part (e.g. the coast-only Sea1/Sea2 water a deep-ocean
    donor carries) so it does not draw on a synthesized-water cell."""
    from .extract import BlockMesh, CH_POS, CH_NRM, CH_UV, CH_TAN
    nx, ny, nz = normal
    pos = [[0.0, y_depth, 0.0], [0.1, y_depth, 0.0], [0.0, y_depth, 0.1]]
    return BlockMesh(name=name, disc=disc, x=x, y=y, lod=lod, vcount=3, stride=48,
                     channels={CH_POS: (0, 3), CH_NRM: (12, 3), CH_UV: (24, 2), CH_TAN: (32, 4)},
                     chan_arrays={CH_POS: pos, CH_NRM: [[nx, ny, nz]] * 3, CH_UV: [[0.0, 0.0]] * 3,
                                  CH_TAN: [[1.0, 0.0, 0.0, 1.0]] * 3},
                     flat_index=[0, 1, 2], tris=[[0, 1, 2]], raw_vbuf=b"", raw_ibuf=b"", use32=True, submeshes=[])


#: below this Y a mesh is a below-world blanking stub (:func:`hidden_block_mesh` sits at -80, :func:`stub_terrain_mesh`
#: at -100); real overworld relief never comes near it (``orphangate.STUB_Y_FLOOR`` is the same number)
STUB_Y_FLOOR = -50.0


def is_blanking_stub(bm) -> bool:
    """True when ``bm`` is nothing but a blanking stub: every vertex far below the world. A minted block's hidden
    parts are these (:func:`hidden_block_mesh`): they exist so the donor prefab's own part draws nothing, and hold
    no geometry worth keeping."""
    from .extract import CH_POS
    pos = (getattr(bm, "chan_arrays", None) or {}).get(CH_POS)
    return bool(pos) and all(float(v[1]) < STUB_Y_FLOOR for v in pos)


def fill_missing_grid_quads(bm, *, quad: float = 4.0, x_cells=(0, 16), z_cells=(-16, 0)):
    """Fill holes in a GRID-tiled sub-mesh: any ``quad``-unit cell in the given range with no triangle gets
    a covered neighbour's tris CLONED, translated into place (same tile language; adjacent-repeat reads
    fine on deep ocean). Returns a new :class:`~ff9mapkit.world.extract.BlockMesh` (or ``bm`` if complete).

    Motivation: the REAL (12,0) deep-ocean Sea4 plane -- the game's only full-cell sea plane, the natural
    Sea4 override for a synthesized island -- is itself MISSING one quad (local (15,-12); at home something
    else covers it). Reused verbatim it leaves a void render hole that is ALSO an invisible VEHICLE WALL
    (a no-walkmesh region rejects movement -- airship-proven in-game 2026-07-07; the placement-census MISS
    gate catches it offline). See project memory ``project-ff9-overworld-placement-rules``."""
    import collections
    import math
    from .extract import BlockMesh, CH_POS, CH_NRM, CH_UV, CH_TAN
    Vs = bm.chan_arrays[CH_POS]
    Ns = bm.chan_arrays[CH_NRM]
    Us = bm.chan_arrays[CH_UV]
    Ts = bm.chan_arrays[CH_TAN]
    quadmap = collections.defaultdict(list)
    for tri in bm.tris:
        qx = math.floor(sum(Vs[i][0] for i in tri) / 3 / quad)
        qz = math.floor(sum(Vs[i][2] for i in tri) / 3 / quad)
        quadmap[(qx, qz)].append(tri)
    missing = [(i, j) for i in range(*x_cells) for j in range(*z_cells) if (i, j) not in quadmap]
    if not missing:
        return bm
    pos = [list(v) for v in Vs]
    nrm = [list(v) for v in Ns]
    uv = [list(v) for v in Us]
    tan = [list(v) for v in Ts]
    flat = list(bm.flat_index)
    tris = [list(t) for t in bm.tris]
    vi = bm.vcount
    for (qi, qj) in missing:
        src = next(((qi + di, qj + dj) for (di, dj) in ((-1, 0), (1, 0), (0, -1), (0, 1))
                    if (qi + di, qj + dj) in quadmap), None)
        if src is None:
            continue
        ddx, ddz = (qi - src[0]) * quad, (qj - src[1]) * quad
        for tri in quadmap[src]:
            base = vi
            for i in tri:
                pos.append([Vs[i][0] + ddx, Vs[i][1], Vs[i][2] + ddz])
                nrm.append(list(Ns[i]))
                uv.append(list(Us[i]))
                tan.append(list(Ts[i]))
                flat.append(vi)
                vi += 1
            tris.append([base, base + 1, base + 2])
    return BlockMesh(name=bm.name, disc=bm.disc, x=bm.x, y=bm.y, lod=bm.lod, vcount=vi, stride=48,
                     channels={CH_POS: (0, 3), CH_NRM: (12, 3), CH_UV: (24, 2), CH_TAN: (32, 4)},
                     chan_arrays={CH_POS: pos, CH_NRM: nrm, CH_UV: uv, CH_TAN: tan},
                     flat_index=flat, tris=tris, raw_vbuf=b"", raw_ibuf=b"", use32=True, submeshes=[])


def place_building(dst_object_bm, src_object_bm, *, translate=(0.0, 0.0, 0.0), set_idall=None):
    """Append ``src_object_bm``'s geometry (a copied building/structure) onto ``dst_object_bm`` (a block's existing
    Object mesh), shifted by ``translate`` (dst block-LOCAL units). Returns a NEW merged
    :class:`~ff9mapkit.world.extract.BlockMesh` (deploy it with ``deploy_override(..., part="Object")``). The mesh is
    FLAT/unindexed, so appending = concatenate every channel + offset the index buffer; UVs/normals/tangent carry over
    so the copy renders with the shared world Object atlas. ``set_idall`` (optional) forces the appended tiles'
    ``tangent.x`` IDALL (the Object mesh is added to the WALKMESH form-1, so the building is collision -- keep the
    source's solid topograph, or pass e.g. ``encode_id(0, 0, <solid topo>)`` to normalize). Requires the two meshes to
    share channels (both are stock Object meshes → they do)."""
    from .extract import BlockMesh, CH_POS, CH_TAN
    if set(dst_object_bm.channels) != set(src_object_bm.channels):
        raise ValueError(f"channel mismatch dst{sorted(dst_object_bm.channels)} vs src{sorted(src_object_bm.channels)}")
    dx, dy, dz = translate
    off = dst_object_bm.vcount
    chan = {}
    for ci in dst_object_bm.channels:
        d = [list(v) for v in dst_object_bm.chan_arrays[ci]]
        s = [list(v) for v in src_object_bm.chan_arrays[ci]]
        if ci == CH_POS:
            s = [[v[0] + dx, v[1] + dy, v[2] + dz] for v in s]
        elif ci == CH_TAN and set_idall is not None:
            s = [[float(set_idall)] + v[1:] for v in s]
        chan[ci] = d + s
    flat = list(dst_object_bm.flat_index) + [i + off for i in src_object_bm.flat_index]
    tris = [list(t) for t in dst_object_bm.tris] + [[a + off, b + off, c + off] for (a, b, c) in src_object_bm.tris]
    return BlockMesh(name=dst_object_bm.name, disc=dst_object_bm.disc, x=dst_object_bm.x, y=dst_object_bm.y,
                     lod=dst_object_bm.lod, vcount=dst_object_bm.vcount + src_object_bm.vcount,
                     stride=dst_object_bm.stride, channels=dict(dst_object_bm.channels), chan_arrays=chan,
                     flat_index=flat, tris=tris, raw_vbuf=b"", raw_ibuf=b"", use32=True, submeshes=[])


def lift_block(bm, amount: float) -> int:
    """EDIT: raise EVERY vertex of the block by ``amount`` units -- an unmistakable whole-block lift (a floating
    plateau with a sharp cliff at the block edges) to confirm the override renders. Mutates ``bm`` in place;
    tangents/ids untouched. Returns the vertex count changed."""
    for v in bm.verts:
        v[1] += amount
    return bm.vcount


def raise_vertex_near_center(bm, amount: float) -> int:
    """EDIT (first-experiment helper): raise the vertex nearest the block's XZ centre by ``amount`` units -- an
    unmistakable spike to confirm the loose override is loaded + drives render/collision. Returns the vertex index.
    Mutates ``bm`` in place (tangents/ids untouched, so collision ids stay faithful)."""
    verts = bm.verts
    cx = sum(v[0] for v in verts) / len(verts)
    cz = sum(v[2] for v in verts) / len(verts)
    bi, best = 0, None
    for i, v in enumerate(verts):
        d = (v[0] - cx) ** 2 + (v[2] - cz) ** 2
        if best is None or d < best:
            best, bi = d, i
    verts[bi][1] += amount
    return bi


# --------------------------------------------------------------------------------------------------
# Purposeful terrain reshaping (Path C step 3).
#
# The world block mesh is FLAT/UNINDEXED: coincident triangle corners are *separate* vertices, so moving
# a single vertex (like ``raise_vertex_near_center``) TEARS the surface. Every reshape below applies a Y
# delta that is a pure function of a vertex's WORLD-XZ position -- so coincident corners always get the
# identical delta and the mesh stays watertight (no seam cracks), including across block boundaries.
#
# ``world_origin=(ox, oz)`` is the block's world origin (``extract.block_world_origin``): pass it so a hill
# / ridge can span several blocks continuously (the deform reasons in world XZ). For a self-contained
# block-local edit leave it (0, 0) and the default centre is the block's own XZ centroid.
#
# AUTHORING GOTCHAS (in-game 2026-07-01, corrected by the terrain study's in-game rounds 3-4 and defect 23 -- the
# render/collision mechanism is solid; these are the real traps when reshaping the LIVE overworld):
#   * WALKABILITY IS TOPOGRAPH, plus the walk ray's reach. The overworld move gate (ff9.w_movementRoundCheck ->
#     w_movementCheckTopographID) only checks the target tile's TOPOGRAPH, and a reshape leaves tangent.x
#     (topograph) untouched. But the foot ground ray starts 2.34375u above the player (1.171875u on canopy), so an
#     edge that rises past that within a 0.4375u step is a wall he cannot climb (terrain._climb_barrier).
#   * THE SHAFT is the real trap. What froze the player at Dali in July: a hill raised the Terrain round Dali's
#     walkable town plate (an Object filling a Terrain hole; the ground query takes the first mesh its ray hits)
#     and left the plate, so walking into town dropped him to the bottom of a 21u shaft. The seam pins
#     (stitch_pins) hold that rim; lift_block / raise_vertex_near_center hold nothing, so world-deploy refuses their
#     tears unless --allow-tear. A field exit is NOT a trap: the world load casts every actor down from the sky onto
#     whatever ground is there (ff9.cs:3700-3705), whatever height the exit stored.
#   * TOWN BOWLS. Raising ground round a place lifts its entrance *tiles* but not its Object (buildings, plate):
#     with the pins the rim holds and the town sits in a bowl; without them, in the shaft above.
#   * COORDINATES. A block's edit key is its InitialX/InitialY == the mesh-file coord == the extraction coord
#     (the wrap's CurrentX/CurrentY is only screen position). To find which blocks a place occupies, trust the
#     runtime (the debug menu / a ground raycast), NOT the offline area->place decoder -- its area labels are unreliable.
# --------------------------------------------------------------------------------------------------

def _falloff(t: float, kind: str = "smooth") -> float:
    """Deform weight in ``[0, 1]``: 1 at the centre (``t=0``), 0 at/after the rim (``t>=1``), where
    ``t = distance / radius``. ``smooth`` (default) is a smoothstep dome -- C1 at the rim (zero slope), so the
    edit blends creaselessly into the untouched terrain; ``gauss`` is a rim-windowed bell (rounder peak); ``cone``
    is linear (a sharp-tipped cone)."""
    if t <= 0.0:
        return 1.0
    if t >= 1.0:
        return 0.0
    if kind == "cone":
        return 1.0 - t
    if kind == "gauss":                                  # windowed so it hits exactly 0 at the rim (no step)
        k = 2.5
        g = math.exp(-(k * t) ** 2)
        g0 = math.exp(-(k) ** 2)
        return (g - g0) / (1.0 - g0)
    s = t * t * (3.0 - 2.0 * t)                          # smoothstep 0->1
    return 1.0 - s                                       # dome: 1 at centre -> 0 at rim, flat slope both ends


def _xz_centroid(bm, ox: float = 0.0, oz: float = 0.0):
    verts = bm.verts
    cx = sum(v[0] for v in verts) / len(verts) + ox
    cz = sum(v[2] for v in verts) / len(verts) + oz
    return cx, cz


def _dist_point_segment(px, pz, ax, az, bx, bz) -> float:
    dx, dz = bx - ax, bz - az
    L2 = dx * dx + dz * dz
    if L2 <= 1e-9:
        return math.hypot(px - ax, pz - az)
    t = max(0.0, min(1.0, ((px - ax) * dx + (pz - az) * dz) / L2))
    return math.hypot(px - (ax + t * dx), pz - (az + t * dz))


def deform_radial(bm, *, amount: float, radius: float, center=None, falloff: str = "smooth",
                  world_origin=(0.0, 0.0), pinned=None, stats=None) -> int:
    """RESHAPE: raise a smooth HILL (``amount > 0``) or sink a CRATER (``amount < 0``) within ``radius`` world
    units of ``center`` (world XZ; default = the block's centroid). Tear-free across blocks (see module note), and
    across parts when ``pinned`` holds the :func:`world_key` of every vertex the mesh shares with another part
    (:func:`stitch_pins`): those stay put. ``+Y`` is up in these meshes (proven by the whole-block lift). Mutates
    ``bm`` in place (tangents/ids untouched). Returns the number of vertices moved; ``stats["held"]`` (if given)
    counts the pinned vertices the field would have moved."""
    ox, oz = world_origin
    cx, cz = center if center is not None else _xz_centroid(bm, ox, oz)
    moved = 0
    for v in bm.verts:
        w = _falloff(math.hypot(v[0] + ox - cx, v[2] + oz - cz) / radius, falloff)
        if w > 0.0:
            if _held(v, ox, oz, pinned, stats):
                continue
            v[1] += amount * w * _taper(v, ox, oz, pinned)
            moved += 1
    return moved


def deform_ridge(bm, *, p0, p1, amount: float, radius: float, falloff: str = "smooth",
                 world_origin=(0.0, 0.0), pinned=None, stats=None) -> int:
    """RESHAPE: raise a RIDGE (``amount > 0``) or carve a VALLEY (``amount < 0``) of half-width ``radius`` along the
    world-XZ segment ``p0 -> p1`` (each an ``(x, z)`` pair). Tear-free; ``pinned``/``stats`` as for
    :func:`deform_radial`. Returns the number of vertices moved."""
    ox, oz = world_origin
    (ax, az), (bx, bz) = p0, p1
    moved = 0
    for v in bm.verts:
        w = _falloff(_dist_point_segment(v[0] + ox, v[2] + oz, ax, az, bx, bz) / radius, falloff)
        if w > 0.0:
            if _held(v, ox, oz, pinned, stats):
                continue
            v[1] += amount * w * _taper(v, ox, oz, pinned)
            moved += 1
    return moved


def flatten_region(bm, *, radius: float, center=None, height=None, falloff: str = "smooth",
                   world_origin=(0.0, 0.0), pinned=None, stats=None) -> int:
    """RESHAPE: flatten toward ``height`` (default = the mean Y under the disc) within ``radius`` -- a plateau /
    clearing. Each vertex Y is blended toward ``height`` by the falloff weight (fully flat at the centre, untouched
    at the rim), so the surrounding terrain stitches in smoothly. Tear-free; ``pinned``/``stats`` as for
    :func:`deform_radial`. Returns the number of vertices moved. ⚠ The default height is THIS block's mean: a
    multi-block flatten must pass one shared ``height`` (:func:`mean_height`), or the blocks' shared border verts
    are pulled to different heights and tear."""
    ox, oz = world_origin
    cx, cz = center if center is not None else _xz_centroid(bm, ox, oz)
    if height is None:
        height = mean_height([(bm, world_origin)], center=(cx, cz), radius=radius)
    moved = 0
    for v in bm.verts:
        w = _falloff(math.hypot(v[0] + ox - cx, v[2] + oz - cz) / radius, falloff)
        if w > 0.0:
            if _held(v, ox, oz, pinned, stats):
                continue
            v[1] += (height - v[1]) * w * _taper(v, ox, oz, pinned)
            moved += 1
    return moved


def mean_height(blocks, *, center, radius: float) -> float:
    """The mean Y of every vertex within ``radius`` of world-XZ ``center`` over ``blocks`` = ``[(bm, world_origin)]``
    -- the one flatten target a multi-block flatten shares (0.0 when none lies inside)."""
    cx, cz = center
    ys = [v[1] for bm, (ox, oz) in blocks for v in bm.verts if math.hypot(v[0] + ox - cx, v[2] + oz - cz) < radius]
    return sum(ys) / len(ys) if ys else 0.0


#: every non-Terrain part a stock block carries (both discs' 0_1 trees): what a Terrain-only edit can tear against
STITCH_PARTNER_PARTS = ("object", "beach1", "beach2", "stream", "river", "riverjoint", "falls", "sea1", "sea2", "sea3",
                        "sea4", "sea4f", "sea5", "sea6", "volcanocrater", "volcanolava")
#: a weld is an exact shared vertex (stock: 0 T-junctions, 0 near-miss pairs on disc 1), keyed at 1e-4u
STITCH_DECIMALS = 4
#: a weld whose instances end more than this apart is TORN (weld_audit's tolerance; the study's C3 control: a 0.06u
#: split is a tear, 0.01u is not)
STITCH_TOL = 0.05


def world_key(v, ox: float = 0.0, oz: float = 0.0) -> tuple:
    """A block-local vertex's world position, rounded to :data:`STITCH_DECIMALS` -- the identity of a weld."""
    return (round(v[0] + ox, STITCH_DECIMALS), round(v[1], STITCH_DECIMALS), round(v[2] + oz, STITCH_DECIMALS))


def _held(v, ox, oz, pinned, stats) -> bool:
    if pinned and world_key(v, ox, oz) in pinned:
        if stats is not None:
            stats["held"] = stats.get("held", 0) + 1
        return True
    return False


def _taper(v, ox, oz, pinned) -> float:
    """The field's fade-in near the held welds (1.0 without a taper)."""
    return pinned.scale(v[0] + ox, v[2] + oz) if isinstance(pinned, StitchPins) else 1.0


class StitchPins:
    """The welds a Terrain deform holds (:func:`stitch_pins`): a set of :func:`world_key` (``key in pins``), plus an
    optional TAPER: within ``taper`` u (XZ) of a held weld the field fades in by a smoothstep, so the land ramps up
    from the seam instead of standing as a near-vertical lip against it (a held vertex 0.5u from a +3 neighbour is
    an 80-degree face, past the climb ceiling)."""

    def __init__(self, keys, taper: float = 0.0):
        self.keys = set(keys)
        self.taper = float(taper)
        self._grid = {}
        if self.taper > 0:
            for k in self.keys:
                self._grid.setdefault((math.floor(k[0] / self.taper), math.floor(k[2] / self.taper)),
                                      []).append((k[0], k[2]))

    def __contains__(self, key) -> bool:
        return key in self.keys

    def __bool__(self) -> bool:
        return bool(self.keys)

    def __len__(self) -> int:
        return len(self.keys)

    def scale(self, wx: float, wz: float) -> float:
        if self.taper <= 0 or not self._grid:
            return 1.0
        T = self.taper
        gx, gz = math.floor(wx / T), math.floor(wz / T)
        best = T
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                for px, pz in self._grid.get((gx + dx, gz + dz), ()):
                    d = math.hypot(wx - px, wz - pz)
                    if d < best:
                        best = d
        t = best / T
        return t * t * (3.0 - 2.0 * t)


def stitch_pins(partners, terrain=(), *, taper: float = 0.0) -> StitchPins:
    """The welds a Terrain deform must hold: every vertex of ``terrain`` = ``[(bm, world_origin)]`` that coincides with
    a vertex of ``partners`` = ``[(name, bm, world_origin)]`` (the non-Terrain parts around the edit), as
    :func:`world_key`. Pass it as ``pinned`` and the deform leaves each such vertex in place; with ``taper`` the field
    also fades in over that distance from them. With no ``terrain`` given, every partner vertex is held."""
    keys = {world_key(v, *o) for _n, bm, o in partners for v in bm.verts}
    if terrain:
        keys &= {world_key(v, *o) for bm, o in terrain for v in bm.verts}
    return StitchPins(keys, taper)


def stitch_gate(meshes, *, tol: float = STITCH_TOL, rewelded=None) -> dict:
    """THE STITCH GATE (terrain study defect 5; the stitch lane's change 4). ``meshes`` = ``[(name, pre, post)]``, one
    row per mesh around an edit, each a list of WORLD vertex positions, ``post`` index-aligned with ``pre`` (an
    unchanged mesh passes the same list twice). Every ``pre`` position held by two or more vertices is a WELD -- stock
    is one conforming mesh with 0 T-junctions, so every stitch between parts and blocks is an exact shared vertex.
    A weld whose ``post`` instances spread more than ``tol`` is TORN: an open slit, and a one-way wall where the
    split passes the climb ceiling. ``kit.mesh.weld_audit`` cannot see this (it flags only 0 < d < 0.05u).

    ``rewelded`` = the :func:`world_key` positions of geometry the edit ADDED (a growth cut's filler column): a weld
    it split on purpose is closed again when every separated instance lands on one of them, and is counted as
    ``rewelded``, not torn (the fill's own seams are the T-junction and census gates' to judge).

    Returns ``{"welds", "torn", "rewelded", "max_sep", "by_mesh": {name: n}, "sample": [...]}``."""
    from collections import Counter

    def _k(p):
        return (round(p[0], STITCH_DECIMALS), round(p[1], STITCH_DECIMALS), round(p[2], STITCH_DECIMALS))
    cl = {}
    for mi, (_name, pre, _post) in enumerate(meshes):
        for vi, p in enumerate(pre):
            cl.setdefault(_k(p), []).append((mi, vi))
    welds, torn, rew, max_sep, by_mesh = 0, [], 0, 0.0, Counter()
    for key, inst in cl.items():
        if len(inst) < 2:                        # (an unindexed mesh repeats its own shared verts: those count too)
            continue
        owners = {mi for mi, _ in inst}
        welds += 1
        pts = [meshes[mi][2][vi] for mi, vi in inst]
        sep = max(max(p[k] for p in pts) - min(p[k] for p in pts) for k in range(3))
        if sep > tol:
            if rewelded and all(_k(p) in rewelded for p in pts):
                rew += 1
                continue
            names = sorted({meshes[mi][0] for mi in owners})
            torn.append({"at": list(key), "sep": round(sep, 4), "meshes": names})
            by_mesh.update(names)
            max_sep = max(max_sep, sep)
    return {"welds": welds, "torn": len(torn), "rewelded": rew, "max_sep": round(max_sep, 4),
            "by_mesh": dict(by_mesh), "sample": torn[:8]}


def world_positions(bm, world_origin) -> list:
    """``bm``'s vertices in world XZ (Y unchanged) -- a :func:`stitch_gate` row."""
    ox, oz = world_origin
    return [(v[0] + ox, v[1], v[2] + oz) for v in bm.verts]


def recompute_normals(bm, *, tol: float = 1e-3) -> int:
    """Recompute smooth vertex normals after a geometry edit. NOTE: RENDER-INERT on WorldMap/Terrain --
    the engine's terrain material binds vertex+texcoord only, no normal (GROUND-JUNCTION-SYNTHESIS.md, Memoria
    trace 2026-08-02); Object/Sea materials were never verified, so the channel is kept correct, not deleted. Position-welds coincident corners (the mesh is unindexed) so a shared grid node gets ONE
    averaged normal (smooth shading, no faceting at triangle seams), and sign-aligns each welded normal to the
    group's ORIGINAL stored normal so the winding/orientation is preserved (no inside-out darkening). No-op if the
    mesh has no normal channel. Mutates ``bm.normals`` in place. Returns the vertex count updated."""
    norms = bm.normals
    if norms is None:
        return 0
    verts = bm.tris and bm.verts
    acc = [[0.0, 0.0, 0.0] for _ in range(bm.vcount)]
    for a, b, c in bm.tris:                               # area-weighted face normals -> each corner
        va, vb, vc = verts[a], verts[b], verts[c]
        ux, uy, uz = vb[0] - va[0], vb[1] - va[1], vb[2] - va[2]
        wx, wy, wz = vc[0] - va[0], vc[1] - va[1], vc[2] - va[2]
        nx, ny, nz = uy * wz - uz * wy, uz * wx - ux * wz, ux * wy - uy * wx
        for i in (a, b, c):
            acc[i][0] += nx
            acc[i][1] += ny
            acc[i][2] += nz
    groups = {}
    for i, v in enumerate(verts):
        groups.setdefault((round(v[0] / tol), round(v[1] / tol), round(v[2] / tol)), []).append(i)
    for idxs in groups.values():
        sx = sum(acc[i][0] for i in idxs)
        sy = sum(acc[i][1] for i in idxs)
        sz = sum(acc[i][2] for i in idxs)
        L = math.sqrt(sx * sx + sy * sy + sz * sz) or 1.0
        nx, ny, nz = sx / L, sy / L, sz / L
        ox = sum(norms[i][0] for i in idxs)              # original orientation of this welded node
        oy = sum(norms[i][1] for i in idxs)
        oz = sum(norms[i][2] for i in idxs)
        if nx * ox + ny * oy + nz * oz < 0.0:            # keep the artist's facing (flip if inverted)
            nx, ny, nz = -nx, -ny, -nz
        for i in idxs:
            norms[i][0], norms[i][1], norms[i][2] = nx, ny, nz
    return bm.vcount


def _point_in_polygon(px, pz, poly) -> bool:
    """Ray-cast point-in-polygon test for a world-XZ ``(x, z)`` polygon (ordered vertices)."""
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, zi = poly[i]
        xj, zj = poly[j]
        if (zi > pz) != (zj > pz) and px < (xj - xi) * (pz - zi) / (zj - zi) + xi:
            inside = not inside
        j = i
    return inside


def retarget_tiles(bm, *, event=None, area=None, topograph=None, center=None, radius=None,
                   world_origin=(0.0, 0.0), only_entrances: bool = False, exclude_box=None, only_box=None,
                   exclude_polygon=None, only_polygon=None, out_tris=None) -> int:
    """Rewrite the per-triangle IDALL (stored in ``tangent.x``) for tiles in a region. ``event`` (0=land, 1-3=
    entrance-trigger bits), ``area`` (0-63), ``topograph`` (0-63 = terrain type) each default to KEEP the tile's
    current value. Sets tangent.x on all 3 corner verts of each affected triangle (the engine reads the HIT
    triangle's first-corner tangent.x as the mapid, WMBlock.cs). ``center``+``radius`` (world XZ) limit the region;
    ``only_entrances`` restricts to tiles already carrying event bits. ``exclude_box`` (world XZ
    ``(xmin, xmax, zmin, zmax)``) SKIPS tiles whose centroid falls inside it -- used to keep entrance-trigger tiles
    OUT from under a building footprint (a tile under an impassable structure boxes the player who triggers there).
    ``only_box`` (same form) is the INVERSE -- restrict to tiles INSIDE it; with ``topograph=59`` it makes the terrain
    UNDER a building impassable so the whole footprint blocks and the player stops at its EDGE (the terrain conforms to
    the ground, so it blocks reliably where a flat floating prop base would bury/float). Geometry (verts/normals/uv) is
    UNTOUCHED. Returns the triangle count changed; ``out_tris`` (a list), if given, also receives their indices.

    WHAT THIS CONTROLS (in-game verified 2026-07-01):
      * ``topograph`` -> WALKABILITY + terrain type. The overworld move gate (``ff9.w_movementRoundCheck`` ->
        ``w_movementCheckTopographID``) reads the tile topograph from this tangent.x, so this genuinely changes
        where the player can walk / encounter rates. This is the reliable use of tile retargeting.
      * ``event``/``area`` do NOT create a working ENTRANCE on their own. An overworld entrance is a world ``.eb``
        ENTRY keyed to the CELL POSITION: walking on an event tile fires ``ff9.WorldEvent`` which packs a cell tag
        ``0x8000|(cellZ<<8)|(cellX<<2)|event`` and ``GetIP``-matches it against the world ``.eb`` entry table; NO
        matching entry -> silent no-op (PROVEN: setting event+area on a plain block warped nowhere). So the entry,
        not the tile, defines the destination. Creating/moving an entrance needs a world ``.eb`` entry for that
        cell (Lever A+ = world-.eb authoring); the tile's ``event`` is only the trigger flag.
      * ``area`` is NOT the dispatch key, but it is NOT cosmetic: it drives the encounter zone, camera place,
        area-12 lock, spawn weather, the location labels and the beach search (:func:`area_effects`). An entrance
        trigger takes its host ground's area (:func:`host_area`), as stock's do."""
    from .extract import decode_id, encode_id
    tan = bm.tangents
    if tan is None:
        raise ValueError("block mesh has no tangent channel -- no IDALL to edit")
    ox, oz = world_origin
    verts, changed = bm.verts, 0
    for k, tri in enumerate(bm.tris):
        d = decode_id(int(round(tan[tri[0]][0])))
        if only_entrances and not d["event"]:
            continue
        if any(r is not None for r in (radius if center is not None else None,
                                       exclude_box, only_box, exclude_polygon, only_polygon)):
            cx = (verts[tri[0]][0] + verts[tri[1]][0] + verts[tri[2]][0]) / 3.0 + ox
            cz = (verts[tri[0]][2] + verts[tri[1]][2] + verts[tri[2]][2]) / 3.0 + oz
            if center is not None and radius is not None and math.hypot(cx - center[0], cz - center[1]) > radius:
                continue
            if exclude_box is not None:
                xmn, xmx, zmn, zmx = exclude_box
                if xmn <= cx <= xmx and zmn <= cz <= zmx:
                    continue                                  # tile under the building -> skip (would box the player)
            if only_box is not None:
                xmn, xmx, zmn, zmx = only_box
                if not (xmn <= cx <= xmx and zmn <= cz <= zmx):
                    continue                                  # only tiles INSIDE the box (the footprint block)
            if exclude_polygon is not None and _point_in_polygon(cx, cz, exclude_polygon):
                continue                                      # tile inside the building outline -> skip (trigger)
            if only_polygon is not None and not _point_in_polygon(cx, cz, only_polygon):
                continue                                      # only tiles inside the building OUTLINE (tight block)
        idall = encode_id(d["event"] if event is None else event,
                          d["area"] if area is None else area,
                          d["topograph"] if topograph is None else topograph, d["flags"])
        for vi in tri:
            tan[vi][0] = float(idall)
        changed += 1
        if out_tris is not None:
            out_tris.append(k)
    return changed


#: the engine's walk-skip IDALLs: ``WMPhysics.Raycast`` passes straight through them, so their "area" bits are a
#: decode artifact, never ground (4078 = 0x0FEE decodes as area 15)
WALK_SKIP_IDS = frozenset({4078, 4088, 2040})
#: the canopy topographs: a block-wide host vote skips them (a forest's area need not be the road's)
CANOPY_TOPOGRAPHS = frozenset({36, 37, 38})
#: how far outside a trigger cluster :func:`host_area` reads the ground around it. Stock gives 53 of its 55
#: entrance clusters with walkable ground around them exactly that ground's area within 3u, and this function
#: recovers it from the raw Terrain mesh for the same 53 (disc 4: 33/35). The 2 exceptions are area-0 triggers on
#: topographs 55/56, which the party cannot walk on. Stock never stamps the dispatch case (0 of 51 on disc 1).
#: Evidence: the terrain study's ``gap_area_layer/stock_entrance_area.py``
HOST_RING = 3.0
#: area -> what it does beyond the encounter zone (terrain study gap_area_layer section A1): the area-12 camera lock
#: below scenario 4990 (ff9.cs:2771/3199), spawn weather (ff9.cs:8510), the beach search (EMinigame.cs:768)
AREA_LOCK = 12
AREA_WEATHER = frozenset({9, 12, 13})
AREA_BEACH = frozenset({4, 5, 13, 16, 17, 18, 19, 25, 29, 30, 31, 33, 37, 38, 46, 47, 49, 50, 51, 52, 58})


#: THE SAFE-ROAD AREA: what land minted on open sea is stamped (terrain study policy R1; the owner's pick). Area 14
#: "Lindblum Plateau": zone 6, camera place 0, no lock, weather or beach search. Zone 6 has encounter records only at
#: topographs 10 and 36, so every kit ground topograph is a table HOLE: no random battle under the s60 engine patch
#: the bundle ships (stock Memoria falls back to the zone's last record). The Southern Ring's in-game proven safe road.
SAFE_ROAD_AREA = 14


def stamp_area(bm, area: int) -> int:
    """Set the AREA bits of every event-free ground tri of ``bm`` to ``area``, keeping topograph, event and flags;
    walk-skip IDALLs and entrance tiles are left alone. Returns the tris changed."""
    from .extract import decode_id, encode_id
    tan = bm.tangents
    if tan is None:
        return 0
    n = 0
    for t in bm.tris:
        idall = int(round(tan[t[0]][0]))
        d = decode_id(idall)
        if idall in WALK_SKIP_IDS or d["event"] or d["area"] == area:
            continue
        new = float(encode_id(0, area, d["topograph"], d["flags"]))
        for i in t:
            tan[i][0] = new
        n += 1
    return n


def area_camera_place(area: int) -> int:
    """The on-foot camera PLACE an area selects every frame, with no easing (``w_cameraArea2Place``, ff9.cs:81/3117):
    0 for areas 0-26 and 46-50, 1 for 40-45, 2 for 27-39 and 51-63. Stock has no walkable seam between places."""
    if 40 <= area <= 45:
        return 1
    return 0 if area <= 26 or 46 <= area <= 50 else 2


def area_effects(area: int) -> dict:
    """What tile ``area`` (0-63) drives in the engine and the world scripts. Area is NOT the entrance dispatch key
    (that is the cell tag), but it is not cosmetic either: it picks the encounter zone (and with it the zone's
    ENCRATE), the camera place, the area-12 lock, spawn weather, the location label in the window title, main menu
    and save slot, and the beach search."""
    from .worldpack import area_to_zone
    area &= 0x3F
    return {"area": area, "zone": area_to_zone(area), "camera_place": area_camera_place(area),
            "camera_lock": area == AREA_LOCK, "weather": area in AREA_WEATHER, "beach_search": area in AREA_BEACH}


def host_area(bm, *, center, radius: float, ring: float = HOST_RING, world_origin=(0.0, 0.0),
              exclude_polygon=None) -> dict:
    """The tile AREA stock gives an entrance-trigger cluster: the dominant area of the walkable ground the player
    stands on just outside it -- the engine's ground query (:func:`ff9mapkit.world.placement.place`) at 1u samples
    in the ``ring``-wide annulus around ``center``/``radius`` (world XZ), counting only event-0 hits on a walkable
    topograph, so the trigger's own (already event-stamped) tiles and any neighbouring entrance never vote.

    When the ring has no walkable ground (a trigger cut into rock), the ring's event-0 ground of any topograph votes
    instead (``"ring-any"``); failing that, the dominant area by XZ area of the block's event-0 walkable non-canopy
    tris (``"block"``). Returns ``{"area", "source": "ring" | "ring-any" | "block" | None, "votes": {area: n}}``;
    ``area`` is ``None`` when the block has no such ground at all. Only ``bm`` is read, so a ring that crosses the
    block edge votes with its inside part.

    Over every stock disc-1 Terrain entrance cluster on walkable ground this returns the tiles' own area for 75 of 76;
    the miss, at (2,7), sits on a 43/44 area boundary where the votes are near even (``tests/test_world_entrance_area.py``)."""
    from collections import Counter
    from .extract import decode_id
    from .placement import WALK_OK, build_index, place
    ox, oz = world_origin
    cx, cz = center
    outer = radius + ring
    index = [build_index(bm)]
    votes, any_votes = Counter(), Counter()
    gx0, gz0 = math.floor(cx - outer), math.floor(cz - outer)
    for i in range(int(2 * outer) + 2):
        for j in range(int(2 * outer) + 2):
            wx, wz = gx0 + i + 0.37, gz0 + j + 0.61          # off the 4u lattice, as the stock atlas samples
            if not radius < math.hypot(wx - cx, wz - cz) <= outer:
                continue
            if exclude_polygon is not None and _point_in_polygon(wx, wz, exclude_polygon):
                continue
            _y, name, idall, topo = place([("Terrain", bm)], wx - ox, wz - oz, index=index)
            if name == "MISS":
                continue
            d = decode_id(idall)
            if d["event"] == 0:
                any_votes[d["area"]] += 1
                if topo in WALK_OK:
                    votes[d["area"]] += 1
    for source, v in (("ring", votes), ("ring-any", any_votes)):
        if v:
            return {"area": min(v, key=lambda a: (-v[a], a)), "source": source, "votes": dict(v)}
    weight = Counter()
    for a, b, c in bm.tris:
        idall = int(round(bm.tangents[a][0]))
        d = decode_id(idall)
        if idall in WALK_SKIP_IDS or d["event"] or d["topograph"] not in WALK_OK or d["topograph"] in CANOPY_TOPOGRAPHS:
            continue
        va, vb, vc = bm.verts[a], bm.verts[b], bm.verts[c]
        weight[d["area"]] += abs((vb[0] - va[0]) * (vc[2] - va[2]) - (vc[0] - va[0]) * (vb[2] - va[2])) / 2.0
    if weight:
        return {"area": min(weight, key=lambda a: (-weight[a], a)), "source": "block",
                "votes": {a: round(w, 2) for a, w in weight.items()}}
    return {"area": None, "source": None, "votes": {}}


def _hp_side(ea, eb, p):
    """Signed area x2 of (ea, eb, p) in the XZ plane -- >=0 iff p is LEFT of directed edge
    ea->eb (the CCW-hull convention: left = inside)."""
    return (eb[0] - ea[0]) * (p[2] - ea[1]) - (eb[1] - ea[1]) * (p[0] - ea[0])


def _lerp_tuple4(a, b, t):
    p = tuple(a[0][k] + t * (b[0][k] - a[0][k]) for k in range(3))
    n = tuple(a[1][k] + t * (b[1][k] - a[1][k]) for k in range(3))
    uv = tuple(a[2][k] + t * (b[2][k] - a[2][k]) for k in range(2))
    tn = tuple(a[3][k] + t * (b[3][k] - a[3][k]) for k in range(4))
    return (p, n, uv, tn)


def _clip_edge(poly, ea, eb, *, keep_left: bool, eps: float = 1e-9):
    """Sutherland-Hodgman clip of ``poly`` (a list of ``(pos, nrm, uv, tan)`` tuples, world XZ
    in ``pos``) against the half-plane of directed edge ``ea->eb``: ``keep_left=True`` keeps
    the LEFT side (CCW-hull inside), ``False`` keeps the RIGHT (outside)."""
    out = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        sa, sb = _hp_side(ea, eb, a[0]), _hp_side(ea, eb, b[0])
        da, db = (sa, sb) if keep_left else (-sa, -sb)
        if da >= -eps:
            out.append(a)
        if (da >= -eps) != (db >= -eps):
            out.append(_lerp_tuple4(a, b, da / (da - db)))
    return out


def _poly_area2_xz(poly) -> float:
    a = 0.0
    n = len(poly)
    for i in range(n):
        (x0, _, z0), (x1, _, z1) = poly[i][0], poly[(i + 1) % n][0]
        a += x0 * z1 - x1 * z0
    return abs(a)


def split_retarget_by_polygon(bm, polygon, *, topograph, event=None, area=None,
                              world_origin=(0.0, 0.0), eps: float = 1e-6) -> "BlockMesh":
    """Geometrically EXACT sibling of :func:`retarget_tiles`'s ``only_polygon`` path. A real
    donor terrain triangle can be much BIGGER than a small building footprint (measured: this
    project's transplanted highland terrain has a median tri area of ~6 sq-units against a
    36 sq-unit 6x6 tower base) -- `retarget_tiles` decides the WHOLE triangle by a single
    CENTROID-in-polygon test, so a straddling triangle either over-blocks (its far corner
    sticks out past the building) or under-blocks (its near corner falls short) by up to half
    its own size. "some collision, but not aligned" (in-game 2026-07-09).

    This SPLITS every straddling triangle instead: Sutherland-Hodgman half-plane clip against
    each edge of ``polygon`` (a CCW convex XZ hull, e.g. :func:`_building_world_hull`'s output)
    gives the exact INSIDE fragment (retargeted to ``topograph``); the OUTSIDE remainder is
    recovered as up to ``len(polygon)`` disjoint fragments via the standard BSP decomposition
    (fragment ``i`` = inside edges ``0..i-1``, outside edge ``i`` -- together with the INSIDE
    fragment these exactly partition the original triangle, no gaps, no overlaps) and keeps
    the triangle's ORIGINAL topograph. A fully-inside or fully-outside triangle takes the cheap
    single-piece path (no split). Returns a NEW BlockMesh (same channels as ``bm``); ``bm`` is
    untouched. Geometry OUTSIDE the polygon is bit-identical to the source (only clipped-and-
    rejoined pieces are new triangles -- an unaffected triangle is copied verbatim)."""
    from .extract import decode_id, encode_id, BlockMesh, CH_POS, CH_NRM, CH_UV, CH_TAN
    poly = [tuple(p) for p in polygon]
    ne = len(poly)
    ox, oz = world_origin
    V, N, U, T = bm.verts, bm.normals, bm.uvs, bm.tangents
    pos, nrm, uv, tan, flat, tris_out = [], [], [], [], [], []
    changed = 0

    def emit_tri(t3):
        base = len(pos)
        for (p, n_, u, tn) in t3:
            pos.append(list(p)); nrm.append(list(n_)); uv.append(list(u)); tan.append(list(tn))
            flat.append(len(pos) - 1)
        tris_out.append([base, base + 1, base + 2])

    def emit_fan(poly4, stamp_idall=None):
        for k in range(1, len(poly4) - 1):
            tri = [poly4[0], poly4[k], poly4[k + 1]]
            if stamp_idall is not None:
                tri = [(p, n_, u, (stamp_idall,) + tuple(tn[1:])) for (p, n_, u, tn) in tri]
            emit_tri(tri)

    for tri in bm.tris:
        t3 = [((V[i][0] + ox, V[i][1], V[i][2] + oz), tuple(N[i]) if N else (0.0, 1.0, 0.0),
              tuple(U[i]) if U else (0.0, 0.0), tuple(T[i]) if T else (1.0, 0.0, 0.0, 1.0))
              for i in tri]
        d = decode_id(int(round(t3[0][3][0])))
        new_idall = float(encode_id(d["event"] if event is None else event,
                                    d["area"] if area is None else area, topograph, d["flags"]))
        inside = t3
        for i in range(ne):
            inside = _clip_edge(inside, poly[i], poly[(i + 1) % ne], keep_left=True)
            if len(inside) < 3:
                break
        full_area = _poly_area2_xz(t3)
        inside_area = _poly_area2_xz(inside) if len(inside) >= 3 else 0.0
        if inside_area <= eps:                              # entirely outside: unchanged
            emit_fan([((p[0][0] - ox, p[0][1], p[0][2] - oz), p[1], p[2], p[3]) for p in t3])
            continue
        if inside_area >= full_area - eps:                  # entirely inside: cheap retarget
            emit_fan([((p[0][0] - ox, p[0][1], p[0][2] - oz), p[1], p[2], p[3]) for p in t3],
                     stamp_idall=new_idall)
            changed += 1
            continue
        # straddling: the exact inside fragment (retargeted) + the exact outside fragments
        # (original topo, BSP-decomposed against each hull edge)
        changed += 1
        emit_fan([((p[0][0] - ox, p[0][1], p[0][2] - oz), p[1], p[2], p[3]) for p in inside],
                 stamp_idall=new_idall)
        for i in range(ne):
            frag = t3
            for j in range(i):
                frag = _clip_edge(frag, poly[j], poly[(j + 1) % ne], keep_left=True)
                if len(frag) < 3:
                    break
            if len(frag) < 3:
                continue
            frag = _clip_edge(frag, poly[i], poly[(i + 1) % ne], keep_left=False)
            if len(frag) < 3 or _poly_area2_xz(frag) <= eps:
                continue
            emit_fan([((p[0][0] - ox, p[0][1], p[0][2] - oz), p[1], p[2], p[3]) for p in frag])

    return BlockMesh(name=bm.name, disc=bm.disc, x=bm.x, y=bm.y, lod=bm.lod, vcount=len(pos),
                     stride=bm.stride, channels=dict(bm.channels),
                     chan_arrays={CH_POS: pos, CH_NRM: nrm, CH_UV: uv, CH_TAN: tan},
                     flat_index=flat, tris=tris_out, raw_vbuf=b"", raw_ibuf=b"", use32=True,
                     submeshes=[])


def weld_audit(meshes, *, tol: float = 0.05) -> list:
    """NEAR-MISS vertex census across mesh parts -- the hairline-crack gate. Any two vertices (from any parts:
    cracks live BETWEEN parts too) closer than ``tol`` world units but not identical are a crack candidate: the
    background peeks through the sliver in-game. Stock has none, with one exception: disc 4's (18,4) Terrain+Sea3
    carries 3 (terrain study S17/defect 13; disc 1 and every other disc-4 block have 0). So an edit must mint none
    -- transplant's gate subtracts the donor's own pairs (``transplant._inherited_weld_pairs``). Every hairline seam
    of the beach-end saga traced to HAND-ROUNDED coordinates (real donor verts are
    off-lattice floats like ``x=496.046875``; never hand-type geometry, capture exact floats from the tris you
    consume). ``meshes`` = an iterable of :class:`~ff9mapkit.world.extract.BlockMesh` or ``(name, BlockMesh)``.
    Returns the offending ``(pos_a, pos_b)`` pairs (positions rounded to 6dp for identity), sorted; gate on
    ``== []``. Spatial-hashed: fine for whole-block audits."""
    return near_miss_pairs((v for m in meshes for v in ((m[1] if isinstance(m, tuple) else m).verts or [])),
                           tol=tol)


def near_miss_pairs(points, *, tol: float = 0.05) -> list:
    """:func:`weld_audit` over bare ``(x, y, z)`` positions."""
    cells: dict = {}
    for v in points:
        p = (round(v[0], 6), round(v[1], 6), round(v[2], 6))
        cells.setdefault((int(p[0] // tol), int(p[1] // tol), int(p[2] // tol)), set()).add(p)
    pairs = set()
    for (cx, cy, cz), pts in cells.items():
        cand: set = set()
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    cand |= cells.get((cx + dx, cy + dy, cz + dz), set())
        for p1 in pts:
            for p2 in cand:
                if p1 < p2 and 1e-18 < sum((a - b) ** 2 for a, b in zip(p1, p2)) < tol * tol:
                    pairs.add((p1, p2))
    return sorted(pairs)
