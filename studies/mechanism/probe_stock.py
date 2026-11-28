"""READ-ONLY probe: stock .bgs overlay Active bits + anim frame targets, and .bgi tri active bits.

Usage: py probe_stock.py <field_id> [<field_id> ...]   (run from the worktree's ff9mapkit/ dir)
"""
import struct
import sys

from ff9mapkit import extract
from ff9mapkit.scene import bgs as _bgs
from ff9mapkit.scene import bgi as _bgi

OVL = struct.Struct("<I2H14hIIIII")  # buf, w,h, 14 i16, buf2, loc, prm, sprt, tpage  (BGOVERLAY_DEF.ReadData)


def overlays(data):
    h = _bgs.parse_header(data)
    out = []
    off = h.overlayOffset
    for i in range(h.overlayCount):
        f = OVL.unpack_from(data, off)
        off += OVL.size
        buf, buf2 = f[0], f[17]
        out.append(dict(i=i, flags=buf & 0xFF, cam=buf2 & 0xFF))
    return h, out


def anims(data, h):
    res = []
    off = h.animOffset
    for i in range(h.animCount):
        a, b = struct.unpack_from("<II", data, off)
        rate, counter, foff = struct.unpack_from("<hHI", data, off + 8)
        off += 16
        fcount = (a >> 8) & 0xFFFFFF
        cam = b & 0xFF
        targets = []
        fo = foff
        for j in range(fcount):
            tgt, val = struct.unpack_from("<Bb", data, fo)
            fo += 2  # BGANIMFRAME_DEF.ReadData: target byte, value sbyte
            targets.append((tgt, val))
        res.append(dict(i=i, flags=a & 0xFF, frames=fcount, cam=cam, raw_frames=targets))
    return res


for arg in sys.argv[1:]:
    fid = int(arg)
    path, folder, roles, env = extract.find_field(str(fid))
    data = extract._raw_bytes(env.container[roles["bgs"]].read())
    h, ovs = overlays(data)
    inactive = [o["i"] for o in ovs if not (o["flags"] & 2)]
    print(f"== {fid} {folder}: overlays={h.overlayCount} anims={h.animCount} cams={h.cameraCount}")
    print("   overlays with Active bit CLEAR in file:", inactive)
    for a in anims(data, h):
        print("   anim", a["i"], "flags", a["flags"], "frames", a["frames"], "cam", a["cam"],
              "frames(target,wait)", a["raw_frames"][:10])
    if "bgi" in roles:
        w = extract.stock_walkmesh(fid)
        off = [i for i, t in enumerate(w.tris) if not (t.tri_flags & 1)]
        print(f"   bgi: tris={len(w.tris)} floors={len(w.floors)} anms={len(w.anms)} tris with active bit CLEAR={off[:40]}")
