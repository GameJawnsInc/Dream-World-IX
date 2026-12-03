"""Give the Odd Jobs Guild their own battle colours: tint the MINTED copies of their borrows' battle models.

`custom_battle_model = true` mints an independent copy of the donor's battle model per character
(Models/2/<mint id>/, its textures named after the donor's GEO id). The kit has no build-time tint, so this
script recolours those copies AFTER the deploy. The donors (Freya, Quina, Amarant) are never touched -- only the
minted folders. A re-deploy of the bench rewrites the textures back to faithful copies; run this again after it.

    py tint_battle_models.py --preview OUT_DIR      # render original | tinted for each character (no writes)
    py tint_battle_models.py --apply                # back up, then tint the LIVE FF9CustomMap copies

The textures come from the user's own install and stay there: nothing here is committed but the code.
"""
from __future__ import annotations

import argparse
import colorsys
import shutil
import sys
import time
from pathlib import Path

KIT = Path(__file__).resolve().parents[3] / "ff9mapkit"
sys.path.insert(0, str(KIT))

from PIL import Image  # noqa: E402

# mint id -> (character, donor battle GEO id, tint)
CHARACTERS = {
    6114: ("Pell", 192, "teal"),        # Freya rig: the red courier coat goes marsh teal
    6128: ("Grumbol", 273, "moss"),     # Quina rig: the whole gourmand goes swamp green
    6151: ("Kestrel", 509, "ledger"),   # Amarant rig: the outfit goes dark burgundy, the skin stays
}


def _is_skin(h, s, v):
    return h * 360 <= 50 and 0.15 <= s <= 0.6 and v >= 0.35


def _shift(rgb, mode):
    r, g, b = (c / 255 for c in rgb)
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    if mode == "teal":
        if s > 0.3 and not _is_skin(h, s, v):
            h = (h + 0.5) % 1.0
    elif mode == "moss":
        if s > 0.1:
            h = 0.28 + 0.15 * (((h + 0.5) % 1.0) - 0.5)
            s, v = s * 0.7, v * 0.85                       # moss, not neon
    elif mode == "ledger":
        if s > 0.25 and not _is_skin(h, s, v):
            h, s, v = 0.97, min(1.0, s * 1.1), v * 0.6
    r, g, b = colorsys.hsv_to_rgb(h, s, v)
    return int(r * 255 + 0.5), int(g * 255 + 0.5), int(b * 255 + 0.5)


def tint(img: Image.Image, mode: str) -> Image.Image:
    """Recolour one texture, keeping its size, mode and alpha."""
    src = img.convert("RGBA")
    out = Image.new("RGBA", src.size)
    cache: dict = {}
    px = []
    data = src.get_flattened_data() if hasattr(src, "get_flattened_data") else src.getdata()
    for r, g, b, a in data:
        key = (r, g, b)
        if key not in cache:
            cache[key] = _shift(key, mode)
        px.append(cache[key] + (a,))
    out.putdata(px)
    return out.convert(img.mode)


def _live_models():
    from ff9mapkit.config import find_game_path, ModLayout
    return ModLayout(find_game_path() / "FF9CustomMap").root / "StreamingAssets" / "assets" / "resources" / "Models" / "2"


def preview(out_dir: Path) -> None:
    from ff9mapkit.models import extract, preview as pv
    out_dir.mkdir(parents=True, exist_ok=True)
    for mint, (name, donor, mode) in CHARACTERS.items():
        c = extract._collect(str(donor), None)
        stems = {f"{donor}_0", f"{donor}_1"}
        tex = extract._read_textures(c["bundle"], c["prefab_id"], stems)
        frames = []
        for t in (tex, {k: tint(v, mode) for k, v in tex.items()}):
            frames.append(pv.render_model(pv._skinned_struct(str(donor), collected=c, textures=t), size=320))
        sheet = Image.new("RGBA", (640, 320), (40, 40, 48, 255))
        for i, f in enumerate(frames):
            sheet.alpha_composite(f, (i * 320, 0))
        p = out_dir / f"{name.lower()}_tint.png"
        sheet.save(p)
        print(p)


def apply() -> None:
    models = _live_models()
    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup = Path(r"C:\gd\Dream-World-IX\backups") / f"oddjobs-tint-{stamp}"
    for mint, (name, donor, mode) in CHARACTERS.items():
        d = models / str(mint)
        pngs = sorted(d.glob("*.png"))
        if not pngs:
            raise SystemExit(f"{name}: no textures in {d} -- deploy the bench first")
        (backup / str(mint)).mkdir(parents=True, exist_ok=True)
        for p in pngs:
            shutil.copy2(p, backup / str(mint) / p.name)
            tint(Image.open(p), mode).save(p)
        print(f"{name}: tinted {len(pngs)} texture(s) in {d}  (backup: {backup / str(mint)})")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--preview", type=Path, metavar="OUT_DIR")
    g.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    preview(a.preview) if a.preview else apply()
