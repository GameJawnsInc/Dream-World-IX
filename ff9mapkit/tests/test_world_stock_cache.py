"""THE STOCK CACHE (S1, ``world/extract.py``): the stock world on disk, so a World-tab job never imports UnityPy.

Every card's Check and Accept imported UnityPy (about 1 s) and opened p0data3.bin only to read block meshes and the
bundle's container keys. ``_worldmap_env`` now answers from a pack of them when the hinted bundle is cached; a miss
is the bundle's own path, exactly as before, which then writes the pack. The fences here:

  * the decoder split: the pure builder, fed by the bundle's object or by a pack entry, against the decoder as it
    was (``_OLD_DECODE``, verbatim) -- NaN (quiet and signalling), -0.0, odd strides, 16/32-bit indices, the two
    refusals and an odd index buffer -- and nothing read past a refusal;
  * a hit against a miss, field for field, through the REAL ``_worldmap_env``/``read_block`` over a fake bundle
    held in the field extractor's own env cache (no install needed), plus every container scan;
  * a job with a primed pack never imports UnityPy (a subprocess: ``world-extract`` and ``--list``);
  * a corrupt, truncated, stale or foreign pack is a miss, and is written again;
  * a double on any collaborator, or ``FF9MAPKIT_NO_STOCK_CACHE=1``, means the bundle's path;
  * concurrent writers leave one whole pack;
  * (the review of S1) a prime killed mid-write leaves no temp pack past the next prime, nor past a stale age; a pack
    another version of the code wrote is a miss (the package copied and edited); a broken UnityPy dependency refuses
    as it does without the cache; a probe that walks the bundle through a view is told the switch.

Every pack goes to a per-test tmp root through the one seam ``_stock_cache_root`` (the suite turns the cache off in
conftest; these tests turn it back on for themselves). The real-install identity (every part of discs 1 and 4, every
card's Check and Accept, old against new) is ``studies/overworld-editor/perf/stock_cache_identity.py``.
"""
from __future__ import annotations

import json
import math
import os
import struct
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from ff9mapkit import extract as FX
from ff9mapkit.world import discmirror as DM
from ff9mapkit.world import extract as X

KIT = Path(X.__file__).resolve().parents[2]


# --------------------------------------------------------------------------- the decoder as it was (d81349fd)
def _OLD_DECODE(mesh_pptr, *, disc, x, y, lod):
    """``world.extract._decode_world_mesh`` at d81349fd, verbatim: the oracle the split is held to."""
    md = mesh_pptr.read()
    vd = md.m_VertexData
    raw = bytes(vd.m_DataSize)
    vcount = int(vd.m_VertexCount)
    if not raw:
        raise ValueError(f"block[{x}][{y}] terrain: vertex data is streamed (m_DataSize empty) -- "
                         f"streamed-mesh decode not implemented yet")
    chans = vd.m_Channels
    channels, stride = {}, 0
    for ci, c in enumerate(chans):
        if c.dimension:
            channels[ci] = (int(c.offset), int(c.dimension))   # format 0 == float32
            stride = max(stride, int(c.offset) + int(c.dimension) * 4)
    if vcount * stride != len(raw):
        raise ValueError(f"block[{x}][{y}] vertex stride mismatch (v{vcount} * s{stride} != {len(raw)})")

    try:
        import numpy as np
    except ImportError:
        np = None
    f = None
    if np is not None and stride % 4 == 0 and all(off % 4 == 0 for off, _dim in channels.values()):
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

    ib = bytes(md.m_IndexBuffer)
    use32 = getattr(md, "m_IndexFormat", None) == 1 or getattr(md, "m_Use16BitIndices", 1) in (0, False)
    ent = 4 if use32 else 2
    flat = list(struct.unpack("<%d%s" % (len(ib) // ent, "I" if use32 else "H"), ib))
    submeshes = [(int(s.firstByte), int(s.indexCount)) for s in md.m_SubMeshes]
    tris = [[flat[i], flat[i + 1], flat[i + 2]] for i in range(0, len(flat) - 2, 3)]
    return X.BlockMesh(name=md.m_Name, disc=disc, x=x, y=y, lod=lod, vcount=vcount, stride=stride,
                       channels=channels, chan_arrays=chan_arrays, flat_index=flat, tris=tris,
                       raw_vbuf=raw, raw_ibuf=ib, use32=use32, submeshes=submeshes)


def _fingerprint(bm) -> tuple:
    """Field for field: the dataclass repr (every field, the raw bytes included) and every channel value's float64
    bits (a NaN's payload and -0.0 included, which a repr does not show)."""
    bits = {ci: b"".join(struct.pack("<%dd" % len(row), *row) for row in arr) for ci, arr in bm.chan_arrays.items()}
    return repr(bm), bits, [type(s) for s in bm.submeshes], {ci: type(v) for ci, v in bm.channels.items()}


# --------------------------------------------------------------------------- a fake UnityPy mesh
class _Chan:
    def __init__(self, offset=0, dimension=0):
        self.offset, self.dimension = offset, dimension


class _Md:
    """A UnityPy Mesh as the decoder reads it; ``forbid`` names attributes whose read is a test failure."""

    def __init__(self, name, raw, vcount, chans, ib, subs, fmt=None, use16=None, forbid=()):
        self.__dict__["_forbid"] = set(forbid)
        self.m_Name = name
        self.m_VertexData = SimpleNamespace(m_DataSize=raw, m_VertexCount=vcount, m_Channels=chans)
        self.m_IndexBuffer = ib
        self.m_SubMeshes = [SimpleNamespace(firstByte=a, indexCount=b) for a, b in subs]
        if fmt is not None:
            self.m_IndexFormat = fmt
        if use16 is not None:
            self.m_Use16BitIndices = use16

    def __getattribute__(self, item):
        if item in object.__getattribute__(self, "__dict__").get("_forbid", ()):
            raise AssertionError(f"read {item} past a refusal")
        return object.__getattribute__(self, item)


class _Pptr:
    def __init__(self, md):
        self.md = md

    def read(self):
        return self.md


def _channels(layout, n=14):
    """Unity's 14 channel slots, ``layout`` = {ci: (offset, dimension)}."""
    return [_Chan(*layout[ci]) if ci in layout else _Chan() for ci in range(n)]


def _mesh(name="Block[1][2] Terrain", *, verts=None, nan=None, neg_zero=False, use32=False, idx_mode="format",
          stride_layout=None, extra_index_byte=False, streamed=False, mismatch=False, no_index=False, forbid=()):
    """A small valid mesh (pos/nrm/uv/tan at 0/12/24/32, stride 48) and its variants."""
    layout = stride_layout or {0: (0, 3), 1: (12, 3), 3: (24, 2), 7: (32, 4)}
    stride = max(off + dim * 4 for off, dim in layout.values())
    verts = verts or 6
    vals = [float((v * 7 + k) % 11) - 5.0 for v in range(verts) for k in range(stride // 4)]
    if neg_zero:
        vals[1] = -0.0
    raw = bytearray(struct.pack("<%df" % len(vals), *vals))
    if stride % 4:
        raw = bytearray(bytes(raw) + bytes(verts * stride - len(raw)))[:verts * stride]
    if nan == "quiet":
        raw[4:8] = struct.pack("<I", 0x7FC00000)
    elif nan == "signalling":
        raw[4:8] = struct.pack("<I", 0x7F800001)
    idx = [] if no_index else list(range(verts))
    ib = struct.pack("<%d%s" % (len(idx), "I" if use32 else "H"), *idx) + (b"\x00" if extra_index_byte else b"")
    kw = {}
    if use32:
        kw = {"fmt": 1} if idx_mode == "format" else {"use16": False if idx_mode == "false" else 0}
    if streamed:
        raw = b""
    if mismatch:
        raw = bytes(raw) + b"\x00\x00\x00\x00"
    return _Pptr(_Md(name, bytes(raw), verts, _channels(layout), ib, [(0, verts)], forbid=forbid, **kw))


CASES = {
    "plain": dict(),
    "neg_zero": dict(neg_zero=True),
    "quiet_nan": dict(nan="quiet"),
    "signalling_nan": dict(nan="signalling"),
    "use32_format": dict(use32=True, idx_mode="format"),
    "use32_flag_false": dict(use32=True, idx_mode="false"),
    "use32_flag_zero": dict(use32=True, idx_mode="zero"),
    "odd_stride": dict(stride_layout={0: (0, 3), 3: (14, 2)}),      # stride 22, offset 14: the struct path
    "one_vertex": dict(verts=1),
    "no_index": dict(no_index=True),
}


def _entry_mesh(bm):
    """``bm`` through a pack entry and back: what a cache hit hands the builder."""
    blob = X._stock_entry(bm)
    assert blob is not None
    (mlen,) = struct.unpack_from("<I", blob)
    meta = json.loads(blob[4:4 + mlen])
    nv = meta["nv"]
    return X._StoredMesh(meta["name"], meta["vcount"], meta["layout"], blob[4 + mlen:4 + mlen + nv],
                         blob[4 + mlen + nv:], meta["use32"], meta["submeshes"])


@pytest.mark.parametrize("case", sorted(CASES))
def test_the_split_decoder_is_the_old_decoder_and_a_pack_entry_rebuilds_it(case):
    p = _mesh(**CASES[case])
    old = _OLD_DECODE(p, disc=1, x=1, y=2, lod="0_1")
    new = X._decode_world_mesh(p, disc=1, x=1, y=2, lod="0_1")
    hit = X._build_block_mesh(_entry_mesh(new), disc=1, x=1, y=2, lod="0_1")
    assert _fingerprint(new) == _fingerprint(old)
    assert _fingerprint(hit) == _fingerprint(old)
    if case == "signalling_nan":                       # struct kept the signalling bit (numpy would quiet it)
        assert struct.pack("<d", old.chan_arrays[0][0][1]) == struct.pack("<d", hit.chan_arrays[0][0][1])
        assert math.isnan(hit.chan_arrays[0][0][1])


@pytest.mark.parametrize("kw, forbid", [
    (dict(streamed=True), ("m_IndexBuffer", "m_SubMeshes", "m_Name")),
    (dict(mismatch=True), ("m_IndexBuffer", "m_SubMeshes", "m_Name")),
    (dict(extra_index_byte=True), ("m_SubMeshes", "m_Name")),
])
def test_a_refused_mesh_is_refused_the_same_way_and_nothing_is_read_past_it(kw, forbid):
    def outcome(fn, p):
        try:
            fn(p, disc=1, x=4, y=5, lod="0_1")
        except Exception as e:                         # noqa: BLE001 -- the very exception is the point
            return type(e), str(e)
        return None
    old = outcome(_OLD_DECODE, _mesh(**kw, forbid=forbid))
    new = outcome(X._decode_world_mesh, _mesh(**kw, forbid=forbid))
    assert old is not None and old[0] is not AssertionError
    assert new == old


def test_a_field_of_an_unexpected_type_is_never_packed():
    bm = X._decode_world_mesh(_mesh(), disc=1, x=1, y=2, lod="0_1")
    assert X._stock_entry(bm) is not None
    for field, bad in (("use32", 1), ("vcount", True), ("name", b"x"), ("submeshes", [[0, 6]]),
                       ("channels", {0: [0, 3]})):
        assert X._stock_entry(X.BlockMesh(**{**bm.__dict__, field: bad})) is None, field


# --------------------------------------------------------------------------- a fake bundle, the real env layer
def ContainerHelper(pairs):                            # noqa: N802 -- UnityPy's own class (the pure tests above
    pytest.importorskip("UnityPy")                    # need no UnityPy; everything below does)
    from UnityPy.helpers.ContainerHelper import ContainerHelper as CH
    return CH(pairs)


class _Obj:
    def __init__(self, container, md, typ):
        self.container, self._md, self.type = container, md, typ

    def read(self):
        return self._md


class _FakeEnv:
    """A bundle as the kit reads it: ``.objects`` (Mesh and other objects, each ``.type``/``.container``/``.read``)
    and ``.container`` (UnityPy's own ContainerHelper, so its iteration is the real one)."""

    def __init__(self, items, other=2):
        mesh = X._class_id_mesh()
        from UnityPy.enums import ClassIDType
        self.objects = [_Obj(c, md, mesh) for c, md in items]
        self.objects[1:1] = [_Obj(f"assets/resources/other/thing{i}.asset", None, ClassIDType.Texture2D)
                             for i in range(other)]
        self._pairs = [(o.container, SimpleNamespace(asset=SimpleNamespace(path_id=i)))
                       for i, o in enumerate(self.objects)]

    @property
    def container(self):
        return ContainerHelper(list(self._pairs))


_PFX = "assets/resources/WorldMap"


def _items():
    """Disc-1 and disc-4 parts on two blocks (a prefix pair among them), a streamed mesh, a 0_2 part."""
    out = []
    for disc in (1, 4):
        for (bx, by), parts in (((3, 5), ("Terrain", "Sea4", "Sea4f", "Object")), ((7, 17), ("Terrain", "Beach1"))):
            for part in parts:
                c = f"{_PFX}/Disc{disc}/0_1/r{by}/Block[{bx}][{by}] {part}.asset"
                out.append((c, _mesh(f"Block[{bx}][{by}] {part}", verts=3 + len(part), use32=part == "Sea4").md))
    out.append((f"{_PFX}/Disc1/0_1/r9/Block[2][9] Terrain.asset", _mesh("Block[2][9] Terrain", streamed=True).md))
    out.append((f"{_PFX}/Disc1/0_2/r5/Block[3][5] Terrain.asset", _mesh("Block[3][5] Terrain", nan="quiet").md))
    return out


def _stamp(FX, X, game):
    """What a real load leaves behind for the fake env placed in the field extractor's cache: ``_load_env``'s stamp of
    the bundle file, and ``_unitypy()``'s import time (C37 review: a pack is written only from what was loaded)."""
    import time as _time
    b = X._streaming_assets(game) / "p0data3.bin"
    st = os.stat(b)
    FX._STREAM_ENV_STAT[os.path.abspath(str(b))] = (st.st_size, st.st_mtime_ns)
    FX._UNITYPY_IMPORT_NS = _time.time_ns()


@pytest.fixture
def bundle(tmp_path, monkeypatch):
    """A game root whose p0data3.bin the field extractor's own env cache already holds (so ``_load_env``, as
    defined, answers with the fake env and UnityPy never parses a file), the hint naming it for discs 1 and 4,
    the pack root pinned under tmp, every process memo emptied, the cache switched on."""
    pytest.importorskip("UnityPy")
    game = tmp_path / "game"
    sa = game / "StreamingAssets"
    sa.mkdir(parents=True)
    (sa / "p0data3.bin").write_bytes(b"not a real bundle")
    (sa / "p0data7.bin").write_bytes(b"nor this")
    (sa / X._WM_BUNDLE_HINT).write_text(json.dumps({"1": "p0data3.bin", "4": "p0data3.bin"}), encoding="utf-8")
    env = _FakeEnv(_items())
    sa_real = X._streaming_assets(game)
    from collections import OrderedDict
    monkeypatch.setattr(FX, "_STREAM_ENV_CACHE", OrderedDict())          # (whatever a scan loads stays here)
    FX._STREAM_ENV_CACHE[os.path.abspath(str(sa_real / "p0data3.bin"))] = env
    monkeypatch.setattr(FX, "_STREAM_ENV_STAT", {})
    monkeypatch.setattr(FX, "_UNITYPY_IMPORT_NS", None)
    _stamp(FX, X, game)                                                 # as a real load of the bundle leaves it
    root = tmp_path / "stock"
    monkeypatch.setattr(X, "_stock_cache_root", lambda: root)
    monkeypatch.setattr(X, "_WM_ENV_MEMO", {})
    monkeypatch.setattr(X, "_STOCK_VIEWS", {})
    monkeypatch.setattr(X, "_BLOCK_PARTS", {})
    monkeypatch.delenv(X._STOCK_OFF_ENV, raising=False)
    return SimpleNamespace(game=game, sa=sa_real, env=env, root=root, tmp=tmp_path)


def _fresh(monkeypatch):
    """A new process's memos: the next _worldmap_env call goes to the disk again."""
    monkeypatch.setattr(X, "_WM_ENV_MEMO", {})
    monkeypatch.setattr(X, "_STOCK_VIEWS", {})
    monkeypatch.setattr(X, "_BLOCK_PARTS", {})


QUERIES = [(d, lod, bx, by, part) for d in (1, 4, 9) for lod in ("0_1", "0_2") for bx, by in ((3, 5), (7, 17), (2, 9))
           for part in ("terrain", "Terrain", "sea4", "sea4f", "sea", "object", "beach1", "river")]


def _answers(game):
    """Every answer the stock layer gives over the fake bundle: each read (its fingerprint, or its exception)
    and each container scan (its repr, so its ORDER too, and this process's own hash order is the same for both)."""
    out = {}

    def put(key, fn):
        try:
            out[key] = fn()
        except Exception as e:                         # noqa: BLE001 -- the very exception is an answer too
            out[key] = (type(e), str(e))
    for d, lod, bx, by, part in QUERIES:
        put(("read", d, lod, bx, by, part),
            lambda: _fingerprint(X.read_block(bx, by, disc=d, lod=lod, part=part, game=game)))
    for d in (1, 4):
        for lod in ("0_1", "0_2", "0_1|"):            # (a lod is put in the pattern raw: '|' is an alternation)
            put(("real_parts", d, lod), lambda: repr(DM._real_parts(d, lod, game=game)))
            put(("objects", d, lod), lambda: repr(X.list_object_blocks(disc=d, lod=lod, game=game)))
            put(("blocks", d, lod), lambda: repr(X.list_blocks(disc=d, lod=lod, game=game)))
            put(("parts", d, lod), lambda: repr(X.block_parts(disc=d, lod=lod, game=game)))
            for beach in (True, False):
                put(("donors", d, lod, beach),
                    lambda: repr(X.list_coastal_donors(disc=d, lod=lod, game=game, beach_only=beach)))
    return out


def test_a_hit_answers_exactly_what_the_bundle_answers(bundle, monkeypatch):
    monkeypatch.setenv(X._STOCK_OFF_ENV, "1")
    miss = _answers(bundle.game)                       # the bundle itself, every answer
    assert isinstance(X._WM_ENV_MEMO[(str(bundle.sa), 4)][0], _FakeEnv)
    assert not bundle.root.exists()
    monkeypatch.delenv(X._STOCK_OFF_ENV)
    _fresh(monkeypatch)
    assert isinstance(X._worldmap_env(1, game=bundle.game), _FakeEnv)    # cold: the bundle, and the pack written
    assert len(list(bundle.root.glob("*.pack"))) == 1
    _fresh(monkeypatch)
    hit = _answers(bundle.game)
    assert isinstance(X._WM_ENV_MEMO[(str(bundle.sa), 1)][0], X._StockView)
    assert isinstance(X._WM_ENV_MEMO[(str(bundle.sa), 4)][0], X._StockView)
    assert X._WM_ENV_MEMO[(str(bundle.sa), 1)][0] is X._WM_ENV_MEMO[(str(bundle.sa), 4)][0]   # one per bundle
    assert hit.keys() == miss.keys()
    diff = [k for k in miss if hit[k] != miss[k]]
    assert diff == []
    # the answers are not vacuous: reads hit, absent parts and disc 9 refuse, the streamed mesh refuses
    assert miss[("read", 1, "0_1", 3, 5, "sea4")][0].startswith("BlockMesh(name='Block[3][5] Sea4'")
    assert miss[("read", 4, "0_1", 3, 5, "sea4f")][0].startswith("BlockMesh(name='Block[3][5] Sea4f'")
    assert miss[("read", 1, "0_1", 3, 5, "river")][1].endswith("mesh not found (looked for container "
                                                               "'worldmap/disc1/0_1/r5/block[3][5] river')")
    assert miss[("read", 1, "0_1", 2, 9, "terrain")][1].startswith("block[2][9] terrain: vertex data is streamed")
    assert "no worldmap terrain meshes (container 'worldmap/disc9/0_1/')" in miss[("read", 9, "0_1", 3, 5,
                                                                                   "terrain")][1]


def test_a_decode_failure_is_not_packed_and_still_refuses_from_the_bundle(bundle, monkeypatch):
    X._worldmap_env(1, game=bundle.game)
    _fresh(monkeypatch)
    view = X._worldmap_env(1, game=bundle.game)
    entries = {m[0]: len(m) for m in view._meshes}
    assert entries[f"{_PFX}/Disc1/0_1/r9/Block[2][9] Terrain.asset".lower()] == 1     # the streamed mesh: no entry
    assert sum(1 for n in entries.values() if n == 4) == len(entries) - 1
    assert view._env is None
    with pytest.raises(ValueError, match="vertex data is streamed"):
        X.read_block(2, 9, disc=1, game=bundle.game)
    assert view._env is bundle.env                     # decoded (and refused) from the bundle itself


def test_read_block_on_a_hit_returns_independent_copies_through_its_memo(bundle, monkeypatch):
    X._worldmap_env(1, game=bundle.game)
    _fresh(monkeypatch)
    reads = []
    real = X._stock_read_entry
    monkeypatch.setattr(X, "_stock_read_entry", lambda *a: reads.append(a) or real(*a))
    a = X.read_block(3, 5, disc=1, game=bundle.game)
    a.chan_arrays[X.CH_POS][0][1] += 100.0
    a.tris[0][0] = 99
    b = X.read_block(3, 5, disc=1, game=bundle.game)
    assert b.chan_arrays[X.CH_POS][0][1] != a.chan_arrays[X.CH_POS][0][1] and b.tris[0][0] != 99
    assert len(reads) == 1                             # the second read was the memo's


# --------------------------------------------------------------------------- the pack: corrupt, stale, foreign
def _pack(bundle):
    packs = list(bundle.root.glob("*.pack"))
    assert len(packs) == 1, packs
    return packs[0]


def _flip(path, at):
    b = bytearray(path.read_bytes())
    b[at] ^= 0x40
    path.write_bytes(bytes(b))


def _is_view(bundle, disc=1):
    return isinstance(X._worldmap_env(disc, game=bundle.game), X._StockView)


@pytest.mark.parametrize("damage", ["header", "trailer", "magic", "truncate", "empty", "garbage"])
def test_a_damaged_pack_is_a_miss_and_is_written_again(bundle, monkeypatch, damage):
    X._worldmap_env(1, game=bundle.game)
    p = _pack(bundle)
    good = p.read_bytes()
    size = len(good)
    if damage == "header":
        _flip(p, size - X._STOCK_TRAILER.size - 10)
    elif damage == "trailer":
        _flip(p, size - 12)
    elif damage == "magic":
        _flip(p, 0)
    elif damage == "truncate":
        p.write_bytes(good[:size // 2])
    elif damage == "empty":
        p.write_bytes(b"")
    else:
        p.write_bytes(os.urandom(size))
    _fresh(monkeypatch)
    assert not _is_view(bundle)                        # a miss: the bundle itself
    assert p.read_bytes() == good                      # ...which wrote the pack again, the same bytes
    _fresh(monkeypatch)
    assert _is_view(bundle)


def test_a_corrupt_entry_is_read_from_the_bundle_and_the_pack_written_again(bundle, monkeypatch):
    X._worldmap_env(1, game=bundle.game)
    _fresh(monkeypatch)
    want = _fingerprint(X.read_block(7, 17, disc=4, part="beach1", game=bundle.game))
    p = _pack(bundle)
    good = p.read_bytes()
    _fresh(monkeypatch)
    view = X._worldmap_env(4, game=bundle.game)
    m = next(m for m in view._meshes if m[0].endswith("disc4/0_1/r17/block[7][17] beach1.asset"))
    _flip(p, m[1] + m[2] - 1)                          # the entry's last raw byte
    assert _fingerprint(X.read_block(7, 17, disc=4, part="beach1", game=bundle.game)) == want
    assert view._bad and view._env is bundle.env
    assert p.read_bytes() == good                      # rewritten whole
    o = next(o for o in bundle.env.objects if o.container.lower().endswith("disc4/0_1/r5/block[3][5] terrain.asset"))
    assert _fingerprint(X.read_block(3, 5, disc=4, part="terrain", game=bundle.game)) == _fingerprint(
        _OLD_DECODE(o, disc=4, x=3, y=5, lod="0_1"))   # the rest of this process reads the bundle


def test_a_stale_bundle_or_a_foreign_pack_is_a_miss(bundle, monkeypatch):
    X._worldmap_env(1, game=bundle.game)
    p = _pack(bundle)
    head = X._stock_open(p, X._stock_identity(bundle.sa, "p0data3.bin"))
    assert head is not None
    # stale: the bundle changed (its size and mtime are its identity) -> another pack path, a miss, then a new pack
    os.utime(bundle.sa / "p0data3.bin", ns=(1, 1_000_000_000))
    _fresh(monkeypatch)
    assert not _is_view(bundle)
    # C37 review: the env this process holds was loaded from the file BEFORE it changed, so no pack comes from it
    # (it would key the old values on the new file) ...
    assert len(list(bundle.root.glob("*.pack"))) == 1
    _stamp(FX, X, bundle.game)                         # ... a process that loads the bundle as it is now writes one
    _fresh(monkeypatch)
    assert not _is_view(bundle)
    assert len(list(bundle.root.glob("*.pack"))) == 2
    _fresh(monkeypatch)
    assert _is_view(bundle)
    # foreign: a whole pack at the right path whose identity is another bundle's
    q = X._stock_pack_path(X._stock_identity(bundle.sa, "p0data3.bin"))
    other = dict(X._stock_identity(bundle.sa, "p0data3.bin"), bundle="p0data7.bin")
    hb = json.dumps({"identity": other, "container": head["container"], "meshes": [[m[0]] for m in head["meshes"]]},
                    separators=(",", ":")).encode("ascii")
    import zlib
    q.write_bytes(X._STOCK_MAGIC + hb + X._STOCK_TRAILER.pack(len(X._STOCK_MAGIC), len(hb), zlib.crc32(hb),
                                                                X._STOCK_MAGIC))
    _fresh(monkeypatch)
    assert not _is_view(bundle)
    # another format: a miss
    monkeypatch.setattr(X, "_STOCK_FORMAT", X._STOCK_FORMAT + 1)
    _fresh(monkeypatch)
    assert not _is_view(bundle)


def test_no_hint_no_view_and_the_slow_path_is_unchanged(bundle, monkeypatch):
    X._worldmap_env(1, game=bundle.game)
    (bundle.sa / X._WM_BUNDLE_HINT).write_text("[1, 2]", encoding="utf-8")   # not a dict: the slow path raises
    _fresh(monkeypatch)
    with pytest.raises(AttributeError):
        X._worldmap_env(1, game=bundle.game)
    (bundle.sa / X._WM_BUNDLE_HINT).write_text(json.dumps({"1": "p0data3.bin"}), encoding="utf-8")
    _fresh(monkeypatch)
    assert _is_view(bundle, 1)
    assert not isinstance(X._worldmap_env(4, game=bundle.game), X._StockView)   # disc 4 has no hint: the scan


# --------------------------------------------------------------------------- doubles and the switch
@pytest.mark.parametrize("seam", ["_load_env", "_decode_world_mesh", "_find_block_part", "_mesh_index",
                                  "_unitypy", "_class_id_mesh", "_build_block_mesh", "FX._load_env",
                                  "FX._unitypy", "FX._bundles"])
def test_a_double_on_any_collaborator_means_the_bundle(bundle, monkeypatch, seam):
    X._worldmap_env(1, game=bundle.game)
    _fresh(monkeypatch)
    assert _is_view(bundle)                            # primed and answering
    mod, name = (FX, seam[3:]) if seam.startswith("FX.") else (X, seam)
    real = getattr(mod, name)

    def double(*a, **k):
        return real(*a, **k)
    monkeypatch.setattr(mod, name, double)
    assert not X._stock_usable()
    assert not _is_view(bundle)                        # the memoized view is not handed out past the double
    _fresh(monkeypatch)
    assert not _is_view(bundle)


def test_a_wrapped_field_extractor_function_is_a_double(bundle, monkeypatch):
    import functools
    real = FX._load_env
    monkeypatch.setattr(FX, "_load_env", functools.wraps(real)(lambda p: real(p)))
    assert not X._stock_usable()


def test_a_patched_worldmap_env_is_honoured(bundle, monkeypatch):
    X._worldmap_env(1, game=bundle.game)
    _fresh(monkeypatch)
    fake = SimpleNamespace(container=["assets/resources/worldmap/disc1/0_1/r1/block[1][1] terrain.asset"])
    monkeypatch.setattr(X, "_worldmap_env", lambda disc=1, game=None: fake)
    assert X.list_blocks(disc=1, game=bundle.game) == [(1, 1)]
    assert dict(DM._real_parts(1, game=bundle.game)) == {(1, 1): {"terrain"}}


def test_the_switch_turns_it_off(bundle, monkeypatch):
    monkeypatch.setenv(X._STOCK_OFF_ENV, "1")
    X._worldmap_env(1, game=bundle.game)
    assert list(bundle.root.glob("*")) == []           # nothing written
    monkeypatch.delenv(X._STOCK_OFF_ENV)
    _fresh(monkeypatch)
    X._worldmap_env(1, game=bundle.game)               # primes
    _fresh(monkeypatch)
    assert _is_view(bundle)
    monkeypatch.setenv(X._STOCK_OFF_ENV, "1")
    assert not _is_view(bundle)                        # the memo's view is not handed out either
    monkeypatch.setenv(X._STOCK_OFF_ENV, "0")
    _fresh(monkeypatch)
    assert _is_view(bundle)


def test_an_unwritable_root_costs_no_decode(bundle, monkeypatch):
    blocker = bundle.tmp / "blocker"
    blocker.write_bytes(b"a file where the root's parent should be")
    monkeypatch.setattr(X, "_stock_cache_root", lambda: blocker / "stock")
    reads = []
    real = _Obj.read
    monkeypatch.setattr(_Obj, "read", lambda self: reads.append(self.container) or real(self))
    assert isinstance(X._worldmap_env(1, game=bundle.game), _FakeEnv)   # the prime cannot make its temp file
    assert reads == [] and blocker.is_file()


def test_a_root_with_no_bundles_still_refuses_first(tmp_path, monkeypatch):
    """K4 with the cache on: the no-bundle refusal comes before the cache is asked, and nothing is written."""
    (tmp_path / "StreamingAssets").mkdir()
    monkeypatch.setattr(X, "_stock_cache_root", lambda: tmp_path / "stock")
    monkeypatch.setattr(X, "_WM_ENV_MEMO", {})
    monkeypatch.delenv(X._STOCK_OFF_ENV, raising=False)
    with pytest.raises(ValueError, match=r"no worldmap terrain meshes \(container 'worldmap/disc4/0_1/'\)"):
        X._worldmap_env(4, game=tmp_path)
    assert not (tmp_path / "stock").exists()


# --------------------------------------------------------------------------- the container mirror
@pytest.mark.parametrize("keys", [
    [f"k{i}" for i in range(50)],
    ["b", "a", "b", "c", "a"],                         # duplicates, as a multidict container may hold
    [],
])
def test_the_container_iterates_as_unitypys_own(keys):
    pairs = [(k, SimpleNamespace(asset=SimpleNamespace(path_id=i))) for i, k in enumerate(keys)]
    assert list(X._StockContainer(list(keys))) == list(ContainerHelper(pairs))


# --------------------------------------------------------------------------- processes: no UnityPy, concurrency
_JOB = r'''
import json, sys
from pathlib import Path
from ff9mapkit.world import extract as X
X._stock_cache_root = lambda: Path(sys.argv[1])
from ff9mapkit import cli
rc = cli.main(sys.argv[2:])
print("@@" + json.dumps({"rc": rc, "unitypy": "UnityPy" in sys.modules}))
'''


def _job(root, argv):
    env = {k: v for k, v in os.environ.items() if k != X._STOCK_OFF_ENV}
    env["PYTHONPATH"] = str(KIT)
    r = subprocess.run([sys.executable, "-c", _JOB, str(root)] + [str(a) for a in argv], cwd=str(KIT), env=env,
                       capture_output=True, text=True, timeout=300)
    tail = [ln for ln in r.stdout.splitlines() if ln.startswith("@@")]
    assert tail, r.stderr[-2000:]
    return json.loads(tail[-1][2:]), "".join(ln + "\n" for ln in r.stdout.splitlines() if not ln.startswith("@@"))


def test_a_job_with_a_primed_pack_never_imports_unitypy(bundle, monkeypatch, tmp_path, capsys):
    """``world-extract`` (a block's mesh to .obj/.json) and ``--list`` in a fresh process: the same files and
    lines as the bundle's own path in this one, and UnityPy never imported there."""
    from ff9mapkit import cli
    out_slow, out_fast = tmp_path / "slow", tmp_path / "fast"
    monkeypatch.setenv(X._STOCK_OFF_ENV, "1")         # the reference: the bundle's own path
    assert cli.main(["--game", str(bundle.game), "world-extract", "--block", "3", "5", "--out", str(out_slow)]) == 0
    assert cli.main(["--game", str(bundle.game), "world-extract", "--list", "--disc", "4"]) == 0
    slow_text = capsys.readouterr().out
    monkeypatch.delenv(X._STOCK_OFF_ENV)
    _fresh(monkeypatch)
    X._worldmap_env(1, game=bundle.game)               # prime
    assert list(bundle.root.glob("*.pack"))
    got, text1 = _job(bundle.root, ["--game", bundle.game, "world-extract", "--block", "3", "5", "--out", out_fast])
    assert got == {"rc": 0, "unitypy": False}
    got2, text2 = _job(bundle.root, ["--game", bundle.game, "world-extract", "--list", "--disc", "4"])
    assert got2 == {"rc": 0, "unitypy": False}
    assert (text1 + text2).replace(str(out_fast), "<out>") == slow_text.replace(str(out_slow), "<out>")
    assert "block[3][5] 'Block[3][5] Terrain'" in slow_text and "disc4: 2 terrain block(s)" in slow_text
    for name in ("block_3_5.obj", "block_3_5.mapids.json"):
        assert (out_fast / name).read_bytes() == (out_slow / name).read_bytes()


_PRIME = r'''
import json, os, sys
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, sys.argv[3])
import test_world_stock_cache as T
from ff9mapkit import extract as FX
from ff9mapkit.world import extract as X
game = Path(sys.argv[2])
X._stock_cache_root = lambda: Path(sys.argv[1])
FX._STREAM_ENV_CACHE[os.path.abspath(str(X._streaming_assets(game) / "p0data3.bin"))] = T._FakeEnv(T._items())
T._stamp(FX, X, game)
X._worldmap_env(1, game=game)
X._WM_ENV_MEMO.clear(); X._STOCK_VIEWS.clear()
print("@@" + json.dumps({"view": isinstance(X._worldmap_env(1, game=game), X._StockView)}))
'''


def test_concurrent_writers_leave_one_whole_pack(bundle):
    env = {k: v for k, v in os.environ.items() if k != X._STOCK_OFF_ENV}
    env["PYTHONPATH"] = str(KIT)
    procs = [subprocess.Popen([sys.executable, "-c", _PRIME, str(bundle.root), str(bundle.game),
                               str(Path(__file__).parent)], cwd=str(KIT), env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True) for _ in range(4)]
    outs = [p.communicate(timeout=300) for p in procs]
    for (o, e), p in zip(outs, procs):
        assert p.returncode == 0, e[-2000:]
        assert '@@{"view": true}' in o, (o[-500:], e[-1500:])
    assert [p.suffix for p in bundle.root.iterdir()] == [".pack"]      # one pack, no temp file left behind
    assert X._stock_open(_pack(bundle), X._stock_identity(bundle.sa, "p0data3.bin")) is not None


def test_a_pack_held_open_elsewhere_is_left_standing(bundle, monkeypatch):
    X._worldmap_env(1, game=bundle.game)
    p = _pack(bundle)
    good = p.read_bytes()
    with open(p, "rb"):                                # Windows: a replace over an open file is refused
        X._stock_prime(bundle.sa, bundle.sa / "p0data3.bin", bundle.env, force=True)
    assert p.read_bytes() == good
    assert [q.suffix for q in bundle.root.iterdir()] == [".pack"]


# --------------------------------------------------------------------------- a killed prime (review of S1)
_STALL = r'''
import json, os, sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[3])
import test_world_stock_cache as T
from ff9mapkit import extract as FX
from ff9mapkit.world import extract as X
game = Path(sys.argv[2])
X._stock_cache_root = lambda: Path(sys.argv[1])
FX._STREAM_ENV_CACHE[os.path.abspath(str(X._streaming_assets(game) / "p0data3.bin"))] = T._FakeEnv(T._items())
T._stamp(FX, X, game)
real = T._Obj.read
def stall(self):                                       # the prime's first mesh decode: its temp pack is open
    print("@@STALLED", flush=True)
    time.sleep(600)
T._Obj.read = stall
X._worldmap_env(1, game=game)
'''


def test_a_killed_prime_leaves_no_temp_pack_behind(bundle, monkeypatch):
    """The Workspace kills a running Check when a handle moves (QProcess.kill: TerminateProcess, so the prime's
    ``finally`` never runs). The temp pack it was writing must not outlive the next prime."""
    env = {k: v for k, v in os.environ.items() if k != X._STOCK_OFF_ENV}
    env["PYTHONPATH"] = str(KIT)
    for _round in range(2):                            # two killed primes: two orphans
        p = subprocess.Popen([sys.executable, "-c", _STALL, str(bundle.root), str(bundle.game),
                              str(Path(__file__).parent)], cwd=str(KIT), env=env, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True)
        try:
            line = p.stdout.readline()
            assert line.strip() == "@@STALLED", (line, p.stderr.read()[-2000:] if p.poll() is not None else "")
        finally:
            p.kill()                                   # TerminateProcess on Windows, SIGKILL elsewhere
            p.communicate(timeout=60)
    orphans = [q.name for q in bundle.root.iterdir()]
    assert len(orphans) == 2 and all(n.endswith(".tmp") for n in orphans), orphans    # what a kill leaves
    assert isinstance(X._worldmap_env(1, game=bundle.game), _FakeEnv)                 # the next job: cold, primes
    assert [q.suffix for q in bundle.root.iterdir()] == [".pack"], list(bundle.root.iterdir())
    _fresh(monkeypatch)
    assert _is_view(bundle)


def test_a_stale_temp_pack_is_swept_by_the_first_open_and_a_live_one_is_kept(bundle, monkeypatch):
    """A prime killed after another process's prime already wrote the pack: no later prime comes to remove it, so the
    first process to open the pack removes every temp pack untouched for _STOCK_STALE_S -- never a young one (a live
    prime's, on a system that lets an open file be removed), nor any other file."""
    import time
    X._worldmap_env(1, game=bundle.game)
    p = _pack(bundle)
    old = time.time() - 3600
    made = {}
    for name, stale in ((f"{p.name}.111-aaaaaaaa.tmp", True), (f"{p.name}.222-bbbbbbbb.tmp", False),
                        ("0123-other.pack.333-cccccccc.tmp", True), ("0123-other.pack.444-dddddddd.tmp", False),
                        ("notes.tmp", True), ("readme.txt", True)):
        q = bundle.root / name
        q.write_bytes(b"partial")
        if stale:
            os.utime(q, (old, old))
        made[name] = stale
    _fresh(monkeypatch)
    assert _is_view(bundle)
    left = sorted(q.name for q in bundle.root.iterdir())
    assert left == sorted([p.name, f"{p.name}.222-bbbbbbbb.tmp", "0123-other.pack.444-dddddddd.tmp", "notes.tmp",
                           "readme.txt"]), left


@pytest.mark.parametrize("how", ["imported-elsewhere", "reinstalled-after-import", "another-unitypy-file"])
def test_no_pack_is_written_from_a_unitypy_other_than_the_keyed_one(bundle, monkeypatch, how):
    """C37 review: a pack's key is read from the files on disk, its values come from the UnityPy THIS process loaded. A
    long-lived Workspace that loaded UnityPy before a reinstall (or that got it from an import elsewhere, with no
    stamp) must write no pack -- the jobs after it would read the old code's values under the new key."""
    if how == "imported-elsewhere":
        monkeypatch.setattr(FX, "_UNITYPY_IMPORT_NS", None)
    elif how == "reinstalled-after-import":
        monkeypatch.setattr(FX, "_UNITYPY_IMPORT_NS", 1)                 # every file on disk is newer than the import
    else:
        import sys as _sys
        monkeypatch.setattr(_sys.modules["UnityPy"], "__file__", str(bundle.tmp / "elsewhere" / "__init__.py"))
    want = _answers(bundle.game)
    assert not _is_view(bundle)
    assert not list(bundle.root.glob("*.pack")) and not list(bundle.root.glob("*.tmp"))
    _fresh(monkeypatch)
    assert _answers(bundle.game) == want and not _is_view(bundle)        # (the bundle answers, as before)


def test_a_new_pack_prunes_its_install_s_older_packs_to_the_newest_two(bundle, monkeypatch):
    """C37: every kit upgrade or decoder edit writes a new ~56 MB pack. A written pack keeps its install's two newest
    (itself and the one before) and removes the older ones; another install's packs, temp packs and other files stay."""
    import time
    X._worldmap_env(1, game=bundle.game)
    p = _pack(bundle)
    site = p.name.split("-", 1)[0]
    now = time.time()
    for name, age in ((f"{site}-old1.pack", 300), (f"{site}-old2.pack", 200), (f"{site}-old3.pack", 100),
                      ("0123456789ab-other.pack", 900), (f"{site}-old0.pack.555-eeeeeeee.tmp", 10), ("notes.txt", 900)):
        q = bundle.root / name
        q.write_bytes(b"x")
        os.utime(q, (now - age, now - age))
    p.unlink()                                         # the next process primes again: a new pack is written
    _fresh(monkeypatch)
    assert not _is_view(bundle) and p.is_file()        # (the miss reads the bundle, then writes the pack)
    left = sorted(q.name for q in bundle.root.iterdir())
    assert left == sorted([p.name, f"{site}-old3.pack", "0123456789ab-other.pack",
                           f"{site}-old0.pack.555-eeeeeeee.tmp", "notes.txt"]), left
    _fresh(monkeypatch)
    assert _is_view(bundle)


# --------------------------------------------------------------------------- what the pack is keyed on (review of S1)
def test_a_pack_records_what_unitypys_import_resolved_to_and_a_change_is_a_miss(bundle, monkeypatch):
    X._worldmap_env(1, game=bundle.game)
    p = _pack(bundle)
    ident = X._stock_identity(bundle.sa, "p0data3.bin")
    head = X._stock_open(p, ident)
    names = [d[0] for d in head["deps"]]
    assert {"UnityPy", "attrs", "lz4"} <= set(names), names
    import zlib
    raw = p.read_bytes()
    hoff, hlen, _crc, _m = X._STOCK_TRAILER.unpack(raw[-X._STOCK_TRAILER.size:])
    for k in range(len(head["deps"])):                 # each recorded file moved on: the pack is a miss
        h = json.loads(raw[hoff:hoff + hlen])
        h["deps"][k][3] = (h["deps"][k][3] or 0) + 1
        hb = json.dumps(h, separators=(",", ":")).encode("ascii")
        p.write_bytes(raw[:hoff] + hb + X._STOCK_TRAILER.pack(hoff, len(hb), zlib.crc32(hb), X._STOCK_MAGIC))
        assert X._stock_open(p, ident) is None, h["deps"][k]
    p.write_bytes(raw)
    assert X._stock_open(p, ident) is not None


_BROKEN = r'''
import importlib.abc, json, sys
from pathlib import Path
root, how, shadow = sys.argv[1], sys.argv[2], sys.argv[3]
if how == "blocked":                                   # the import machinery cannot find it: as if uninstalled
    class Block(importlib.abc.MetaPathFinder):
        def find_spec(self, name, path=None, target=None):
            if name in ("attr", "attrs") or name.startswith(("attr.", "attrs.")):
                raise ImportError(f"No module named {name!r}")
            return None
    sys.meta_path.insert(0, Block())
else:                                                  # another attrs, broken, ahead of the real one
    sys.path.insert(0, shadow)
from ff9mapkit.world import extract as X
X._stock_cache_root = lambda: Path(root)
from ff9mapkit import cli
rc = cli.main(sys.argv[4:])
print("@@" + json.dumps({"rc": rc, "unitypy": "UnityPy" in sys.modules}))
'''


@pytest.mark.parametrize("how", ["shadowed", "blocked"])
def test_a_broken_unitypy_dependency_refuses_as_it_does_without_the_cache(bundle, tmp_path, how):
    """UnityPy's own __init__ unchanged, one of its dependencies broken (a ``pip uninstall attrs``, a broken
    reinstall): the bundle's path refuses ("extraction needs UnityPy", rc 2), so a warm pack must too."""
    X._worldmap_env(1, game=bundle.game)               # the pack, primed by a healthy process
    assert list(bundle.root.glob("*.pack"))
    shadow = tmp_path / "shadow"
    (shadow / "attrs").mkdir(parents=True)
    (shadow / "attrs" / "__init__.py").write_text("raise ImportError('a broken attrs')\n", encoding="utf-8")
    argv = ["--game", str(bundle.game), "world-extract", "--block", "3", "5", "--out", str(tmp_path / "o")]

    def job(off):
        env = {k: v for k, v in os.environ.items() if k != X._STOCK_OFF_ENV}
        env["PYTHONPATH"] = str(KIT)
        if off:
            env[X._STOCK_OFF_ENV] = "1"
        r = subprocess.run([sys.executable, "-c", _BROKEN, str(bundle.root), how, str(shadow)] + argv, cwd=str(KIT),
                           env=env, capture_output=True, text=True, timeout=300)
        tail = [ln for ln in r.stdout.splitlines() if ln.startswith("@@")]
        assert tail, r.stderr[-2000:]
        return json.loads(tail[-1][2:]), [ln for ln in r.stdout.splitlines() if not ln.startswith("@@")], r.stderr
    off = job(True)
    assert off[0]["rc"] == 2 and "extraction needs UnityPy" in off[2], off
    assert job(False) == off


_CODE = r'''
import json, os, sys
from pathlib import Path
kit, tests, root, game = sys.argv[1], sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4])
sys.path.insert(0, kit)
sys.path.insert(1, tests)
import ff9mapkit
assert Path(ff9mapkit.__file__).resolve().is_relative_to(Path(kit).resolve()), ff9mapkit.__file__
import test_world_stock_cache as T
from ff9mapkit import extract as FX
from ff9mapkit.world import extract as X
X._stock_cache_root = lambda: root
FX._STREAM_ENV_CACHE[os.path.abspath(str(X._streaming_assets(game) / "p0data3.bin"))] = T._FakeEnv(T._items())
T._stamp(FX, X, game)
from ff9mapkit import cli
rc = cli.main(sys.argv[5:])
print("@@" + json.dumps({"rc": rc, "view": isinstance(X._WM_ENV_MEMO.get((str(X._streaming_assets(game)), 1),
                                                                         (None,))[0], X._StockView)}))
'''


def test_a_pack_another_version_of_the_code_wrote_is_a_miss(bundle, tmp_path):
    """A checkout pulls a commit that changes what the pack stores (here the decoder's name read), _STOCK_FORMAT not
    bumped: a warm pack must not hand the old code's values to the new code. The package copied, primed, edited,
    then the same job with the cache on and off: the same answer."""
    import shutil
    kit = tmp_path / "kit"
    shutil.copytree(KIT / "ff9mapkit", kit / "ff9mapkit", ignore=shutil.ignore_patterns("__pycache__"))
    tests = str(Path(__file__).parent)

    def job(argv, off=False):
        env = {k: v for k, v in os.environ.items() if k not in (X._STOCK_OFF_ENV, "PYTHONPATH")}
        if off:
            env[X._STOCK_OFF_ENV] = "1"
        r = subprocess.run([sys.executable, "-c", _CODE, str(kit), tests, str(bundle.root), str(bundle.game)]
                           + [str(a) for a in argv], cwd=str(kit), env=env, capture_output=True, text=True,
                           timeout=300)
        tail = [ln for ln in r.stdout.splitlines() if ln.startswith("@@")]
        assert tail, r.stderr[-3000:]
        return json.loads(tail[-1][2:]), [ln for ln in r.stdout.splitlines() if not ln.startswith("@@")]
    ext = ["--game", bundle.game, "world-extract", "--block", "3", "5", "--out"]
    first = job(ext + [tmp_path / "o0"])               # cold: the pack written by this code
    assert first[0] == {"rc": 0, "view": False} and list(bundle.root.glob("*.pack"))
    assert job(ext + [tmp_path / "o1"])[0] == {"rc": 0, "view": True}      # the same code: a hit
    f = kit / "ff9mapkit" / "world" / "extract.py"
    src = f.read_text(encoding="utf-8")
    assert src.count("        return self.md.m_Name\n") == 1
    f.write_text(src.replace("        return self.md.m_Name\n", "        return self.md.m_Name.upper()\n"),
                 encoding="utf-8")
    on = job(ext + [tmp_path / "on"])
    off = job(ext + [tmp_path / "off"], off=True)
    assert "block[3][5] 'BLOCK[3][5] TERRAIN'" in off[1][0], off
    assert on[0]["rc"] == off[0]["rc"] == 0
    assert [ln.replace(str(tmp_path / "on"), "<o>") for ln in on[1]] == [ln.replace(str(tmp_path / "off"), "<o>")
                                                                      for ln in off[1]]
    for name in ("block_3_5.obj", "block_3_5.mapids.json"):
        assert (tmp_path / "on" / name).read_bytes() == (tmp_path / "off" / name).read_bytes()


# --------------------------------------------------------------------------- a probe that walks the bundle (review)
def test_a_view_tells_a_probe_that_walks_the_bundle_how_to_get_it(bundle, monkeypatch):
    X._worldmap_env(1, game=bundle.game)
    _fresh(monkeypatch)
    view = X._worldmap_env(1, game=bundle.game)
    assert isinstance(view, X._StockView)
    for walk in (lambda: view.objects, lambda: X._mesh_index(view)):
        with pytest.raises(AttributeError, match=r"FF9MAPKIT_NO_STOCK_CACHE=1 for the bundle itself"):
            walk()
    assert getattr(view, "_ff9mapkit_anything", 7) == 7
    monkeypatch.setenv(X._STOCK_OFF_ENV, "1")         # the switch the message names: the bundle, walkable
    env = X._worldmap_env(1, game=bundle.game)
    assert env is bundle.env and len(X._mesh_index(env)) == len(_items())
