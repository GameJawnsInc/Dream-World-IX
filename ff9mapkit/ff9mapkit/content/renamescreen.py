"""The rename screen for a custom ``[[playable]]`` character -- its background art and profile text (DLL-free).

A choice row's ``rename`` opens stock's rename sequence, ``Menu(1, 12 + id)`` (content/party.py), and the screen
renames the right character on stock Memoria. What it SHOWS is looked up per id, and nothing exists past 11:

  * the background is the sprite ``EmbeddedAsset/UI/Sprites/name<id:D2>`` (NameSettingUI.GetBackgroundSpritePath).
    Without one the screen is black, and its dark name field and Confirm button vanish on it. Memoria loads that bare
    path from each mod folder's ``FF9_Data/`` (AssetManager.LoadMultiple, no extension added) and decodes PNG/JPG;
  * the profile at the top right is the localization key ``CharacterProfile<id>``. Without one the raw key shows.
    Memoria merges ``StreamingAssets/Data/Text/LocalizationPatch.txt`` from every mod folder (LanguageMap.LoadModText).

Both proven in game by hand before this was written (studies/playable-characters/bench/renamecheck.py). So the build
writes, for every custom character: a background composed like the canon art -- ``rename_art`` if given, else the
``portrait`` on the left fading into a light panel behind the text, else the light panel alone -- and its
``profile`` line (blank by default, so the raw key never shows).
"""
from __future__ import annotations

import io
from pathlib import Path

# the screen's background widget, as drawn at 1280x720 (x 115-1163, full height): art of another size is stretched
SCREEN_W, SCREEN_H = 1048, 720
PANEL = (244, 244, 242)                  # the light panel the canon art fades into, behind the dark text
FADE_FROM = 0.62                         # the portrait starts fading into the panel at this fraction of its width
LANGS_HEADER = "KEY,English(US),English(UK),Japanese,Spanish,French,German,Italian"   # Memoria's own patch header


class RenameScreenError(ValueError):
    pass


def sprite_name(char_id: int) -> str:
    """The sprite NameSettingUI asks for: ``name{id:D2}`` (custom ids are all two digits)."""
    return f"name{int(char_id):02d}"


def _load(path, base_dir):
    from PIL import Image
    p = Path(path)
    if not p.is_absolute() and base_dir is not None:
        p = Path(base_dir) / p
    if not p.is_file():
        raise RenameScreenError(f"[[playable]] image not found: {p}")
    try:
        return Image.open(p).convert("RGB"), p
    except Exception as ex:                                # noqa: BLE001 -- any decoder failure is the same error
        raise RenameScreenError(f"[[playable]] {p}: could not read the image ({ex})")


def background(*, rename_art=None, portrait=None, base_dir=None) -> "tuple[bytes, list]":
    """The rename-screen background as PNG bytes, and warnings. ``rename_art`` is used as given (scaled to the
    screen); otherwise the ``portrait`` fills the left at full height and fades into the panel; otherwise the panel."""
    from PIL import Image
    warns = []
    if rename_art:
        img, p = _load(rename_art, base_dir)
        if img.size != (SCREEN_W, SCREEN_H):
            warns.append(f"[[playable]] rename_art {p.name} is {img.width}x{img.height}; the screen shows "
                         f"{SCREEN_W}x{SCREEN_H}, so it is stretched to that (keep the right ~40% light: the name "
                         f"field and buttons are dark)")
            img = img.resize((SCREEN_W, SCREEN_H), Image.LANCZOS)
    else:
        img = Image.new("RGB", (SCREEN_W, SCREEN_H), PANEL)
        if portrait:
            face, _p = _load(portrait, base_dir)
            w = max(1, round(face.width * SCREEN_H / face.height))
            face = face.resize((w, SCREEN_H), Image.LANCZOS)
            mask = Image.new("L", (w, SCREEN_H), 255)
            start = int(w * FADE_FROM)
            for x in range(start, w):                      # a linear fade on the portrait's right edge
                mask.paste(round(255 * (w - x) / max(1, w - start)), (x, 0, x + 1, SCREEN_H))
            img.paste(face, (0, 0), mask)
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue(), warns


def _csv(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def localization_patch(specs) -> str:
    """``CharacterProfile<id>`` lines for every custom character (the same text in all seven languages), under
    Memoria's header. A quoted value may span lines; a profile left out is written blank."""
    rows = []
    for s in sorted(specs, key=lambda s: s["id"]):
        text = s.get("profile") or ""
        rows.append(f"CharacterProfile{s['id']}," + ",".join([_csv(text)] * 7))
    return (LANGS_HEADER + "\n" + "\n".join(rows) + "\n") if rows else ""
