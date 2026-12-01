"""Dump a stock field's .bgs tile-animation table (read-only, from the install).
Usage (from ff9mapkit/): py bganims.py 704 702 302 1418 2214
Per anim: frameCount and each frame's (target overlay, wait value); per target overlay: its
initial Active flag and spriteCount (0 sprites = a blank frame)."""
import struct
import sys

from ff9mapkit import extract
from ff9mapkit.scene import bgs

for fid in sys.argv[1:]:
    _p, folder, roles, env = extract.find_field(fid)
    data = extract._raw_bytes(env.container[roles["bgs"]].read())
    h = bgs.parse_header(data)
    _h, ovs = bgs.parse_overlays(data)
    flags = []
    for i in range(h.overlayCount):
        buf = struct.unpack_from("<I", data, h.overlayOffset + i * bgs._OVERLAY.size)[0]
        flags.append(buf & 0xFF)
    print(f"== {fid} {folder}: anims={h.animCount} overlays={h.overlayCount}")
    off = h.animOffset
    for a in range(h.animCount):
        w0, w1, rate, cnt, foff = struct.unpack_from("<IIhHI", data, off)
        off += 16
        fc = w0 >> 8
        frames = [struct.unpack_from("<Bb", data, foff + 2 * j) for j in range(fc)]
        desc = " ".join(
            f"{t}{'*' if flags[t] & 2 else ''}[{ovs[t].spriteCount}]w{v}" for t, v in frames)
        print(f"  anim {a}: frames={fc} cam={w1 & 0xFF} :: {desc}")
