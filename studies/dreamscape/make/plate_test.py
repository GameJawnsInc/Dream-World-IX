"""A part of the plate, small: python3 plate_test.py <tag> <parts|all> <scale> <spp> [x0 y0 x1 y1] [key|sky|both]"""
import sys

import plate

tag, parts, sc, spp = sys.argv[1], sys.argv[2], float(sys.argv[3]), int(sys.argv[4])
box = tuple(int(v) for v in sys.argv[5:9]) if len(sys.argv) > 8 else None
what = sys.argv[9] if len(sys.argv) > 9 else "both"
st = plate.build(fine=False, parts=plate.PARTS if parts == "all" else parts.split(","))
for p in ("key", "sky"):
    if what in (p, "both"):
        plate.light(st, p)
        st.render(f"{tag}_{p}", spp, sc, box=box)
