"""Convert a forked room's ``atlas.png`` between the two tile sizes the game can be set to.

The engine cuts every atlas into one grid of ``(TileSize + 4)`` cells, row by row in sprite order, ``TileSize``
being one setting for the whole game (``Memoria.ini [Graphics]``: 32, or 64 with Moguri Mod). So a room packed for
one is scrambled at the other (:func:`deploystack.native_tile_sizes`). The ``.bgs`` holds no pixel sizes: the same
scene serves both, and only the atlas has to change.

Each cell is resized on its own, never against its neighbours in the atlas, which are not its neighbours in the
picture. Halving averages 2x2 pixels inside the cell; doubling repeats pixels, so the room looks exactly as it does
at 32. Neither can open a seam between two tiles.
"""
from __future__ import annotations

import math

PAD = 4                     # the 2px margin on each side of a cell (BGSCENE_DEF.ExtractSpriteData)
STANDARD, MOGURI = 32, 64


def _cells(im, tile: int) -> int:
    """How many leading cells of the grid hold anything: the count to carry over. Not the scene's own sprite count:
    a localized title's sprites come after it, in the same atlas."""
    step = tile + PAD
    per_row, rows = im.width // step, im.height // step
    for r in range(rows - 1, -1, -1):
        if im.crop((0, r * step, per_row * step, (r + 1) * step)).getbbox() is None:
            continue
        for c in range(per_row - 1, -1, -1):
            x, y = 2 + c * step, 2 + r * step
            if im.crop((x, y, x + tile, y + tile)).getbbox() is not None:
                return r * per_row + c + 1
    return 0


def repack(im, src: int, dst: int, *, at_least: int = 0):
    """``im`` (an RGBA atlas packed at tile size ``src``) packed at ``dst``. ``at_least`` = the scene's sprite count:
    trailing empty cells are dropped, but never one the scene names."""
    from PIL import Image
    im = im.convert("RGBA")
    step, new = src + PAD, dst + PAD
    per_row = im.width // step
    n = max(_cells(im, src), at_least)
    if not n or not per_row:
        raise ValueError(f"no {src}px tiles found in a {im.width}x{im.height} atlas")
    cols = math.ceil(math.sqrt(n))
    out = Image.new("RGBA", (cols * new, math.ceil(n / cols) * new))
    how = Image.Resampling.BOX if dst < src else Image.Resampling.NEAREST
    for i in range(n):
        x, y = 2 + i % per_row * step, 2 + i // per_row * step
        cell = im.crop((x, y, x + src, y + src)).resize((dst, dst), how)
        ox, oy = i % cols * new, i // cols * new
        # the margin repeats the cell's own edge, so a sample a hair outside it reads the right tile
        out.paste(cell.crop((0, 0, dst, 1)).resize((dst, 2)), (ox + 2, oy))
        out.paste(cell.crop((0, dst - 1, dst, dst)).resize((dst, 2)), (ox + 2, oy + 2 + dst))
        out.paste(cell.crop((0, 0, 1, dst)).resize((2, dst)), (ox, oy + 2))
        out.paste(cell.crop((dst - 1, 0, dst, dst)).resize((2, dst)), (ox + 2 + dst, oy + 2))
        out.paste(cell, (ox + 2, oy + 2))
    return out


def repack_room(atlas_png: bytes, bgs_bytes: bytes, dst: int) -> bytes:
    """A room's ``atlas.png`` for tile size ``dst``; the same bytes when it is packed that way already."""
    import io

    from PIL import Image

    from ..extract import _derive_native_tile_size
    from . import bgs
    with Image.open(io.BytesIO(atlas_png)) as im:
        im.load()
        src = _derive_native_tile_size(bgs_bytes, *im.size)
        if src == dst:
            return atlas_png
        _, overlays = bgs.parse_overlays(bgs_bytes)
        out = repack(im, src, dst, at_least=sum(o.spriteCount for o in overlays))
    if _derive_native_tile_size(bgs_bytes, *out.size) != dst:
        raise ValueError(f"the converted atlas does not read back as {dst}px tiles")
    buf = io.BytesIO()
    out.save(buf, format="PNG")
    return buf.getvalue()
