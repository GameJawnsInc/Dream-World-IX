"""A BLANK WORLD: a third overworld that starts as open sea, for land you make yourself (editor rung C31, Path D).

The custom engine boots any world id in the band 9013-9099 on a synthetic disc of 480 open-sea cells (engine patches
s71/s73, BLANK mode by s75's default), and resolves that world's per-cell overrides in a namespace of its own,
``FF9_Data/WorldMap/Disc9`` (s74's sentinel disc), so nothing written there touches the game's own world. Land comes
from the world verbs with ``--target-disc 9`` (``--all-sea-target`` where the verb reads stock ground: every cell of a
blank world is sea).

What makes the world exist is two things in a mod folder, which :func:`make` writes and :func:`remove` takes back:

* a ``WorldScene <id> <NAME>`` line in its ``DictionaryPatch.txt`` (engine patch s72): it registers the world's
  dispatcher, read at launch -- so the first time, the game needs a RELAUNCH;
* the dispatcher itself, ``EVT_WORLD_<NAME>.eb.bytes`` in every language: a byte copy of the game's own WORLD11
  dispatcher, read from the user's install (the Path D world ran on exactly this copy, rungs 3-6). Its arrival with no
  position record puts the party at WORLD11's default point, which in a blank world is open sea; a door into the world
  sets the arrival point (``[[gateway]] to = "worldmap", world = 9013, arrive = [x, z]``).

The world ids are GLOBAL across every mod folder (EventDB), so an id another folder registers is refused. A world's
land is never removed with its registration: :func:`remove` takes back only the line and the copies it can prove it
wrote (byte-identical to the template).
"""
from __future__ import annotations

import re
from pathlib import Path

BAND = (9013, 9099)                               # engine s73: the synthetic-disc band
DEFAULT_ID, DEFAULT_NAME = 9013, "WORLD13"
SENTINEL_DISC = 9                                 # engine s74: the blank world's override namespace
TEMPLATE = "evt_world_world11"                    # the dispatcher a blank world runs (Path D rungs 3-6)
SCRIPT_DIR = ("StreamingAssets", "assets", "resources", "commonasset", "eventengine", "eventbinary", "world")
_NAME = re.compile(r"^[A-Z][A-Z0-9_]{0,31}$")
_LINE = re.compile(r"^\s*WorldScene\s+(\d+)\s+(\S+)")


def in_band(world_id: int) -> bool:
    return BAND[0] <= int(world_id) <= BAND[1]


def _patch(game, folder) -> Path:
    return Path(game) / folder / "DictionaryPatch.txt"


def world_scenes(game, folder) -> list:
    """``[(id, NAME)]`` of the ``WorldScene`` lines in one mod folder's ``DictionaryPatch.txt``."""
    p = _patch(game, folder)
    if not p.is_file():
        return []
    out = []
    for line in p.read_text(encoding="utf-8-sig", errors="ignore").splitlines():
        m = _LINE.match(line)
        if m:
            out.append((int(m.group(1)), m.group(2)))
    return out


def _folders(game) -> list:
    from ..flagwriters import folders_of
    return folders_of(game)


def script_path(game, folder, name: str, lang: str) -> Path:
    return Path(game, folder, *SCRIPT_DIR, lang, f"EVT_WORLD_{name}.eb.bytes")


def status(game, folder: str) -> dict:
    """``{"folder", "registered", "id", "name", "scripts", "loaded", "elsewhere", "blocks"}``: whether ``folder``
    registers a blank world (a ``WorldScene`` line in the band), which languages hold its dispatcher, whether the game
    loads the folder at all (``FolderNames``), the blank worlds other folders register, and how many blocks of land
    its ``Disc9`` tree holds."""
    mine = [(i, n) for i, n in world_scenes(game, folder) if in_band(i)]
    wid, name = mine[0] if mine else (None, None)
    langs = sorted(p.parent.name for p in Path(game, folder, *SCRIPT_DIR).glob(f"*/EVT_WORLD_{name}.eb.bytes")) \
        if name else []
    elsewhere = [{"folder": f, "id": i, "name": n} for f in _folders(game) if f != folder
                 for i, n in world_scenes(game, f) if in_band(i)]
    d9 = Path(game, folder, "FF9_Data", "WorldMap", f"Disc{SENTINEL_DISC}")
    blocks = len({p.name.split(" ")[0] for p in d9.rglob("Block[[]*Terrain.ff9mesh")}) if d9.is_dir() else 0
    return {"folder": folder, "registered": bool(mine), "id": wid, "name": name, "scripts": langs,
            "loaded": folder in _folders(game), "elsewhere": elsewhere, "blocks": blocks}


def _template(game, dispatchers=None) -> dict:
    """``{lang: bytes}`` of the template dispatcher, from the user's own install (p0data)."""
    if dispatchers is None:
        from .entrance import load_all_dispatchers
        dispatchers = load_all_dispatchers(game)
    tpl = dispatchers.get(TEMPLATE) or {}
    if not tpl:
        raise ValueError(f"the game's {TEMPLATE.upper()} dispatcher could not be read from the install")
    return dict(tpl)


def make(game, folder: str, *, world_id: int = DEFAULT_ID, name: str = DEFAULT_NAME, dry_run: bool = False,
         dispatchers=None) -> dict:
    """Register a blank world in ``folder``: its dispatcher in every language, then its ``WorldScene`` line. Idempotent
    (a folder that already registers the same world gets any missing language back and nothing else). Refuses an id
    outside the band, an id another folder registers or uses for a field or battle, a second blank world in one
    folder, and a dispatcher file it did not write (different bytes at the path). ``{"id", "name", "line", "written",
    "already", "relaunch"}``."""
    from ..deploystack import dictionary_ids_at
    world_id, name = int(world_id), str(name).upper()
    if not in_band(world_id):
        raise ValueError(f"a blank world's id is {BAND[0]}-{BAND[1]} (the engine's synthetic-disc band), not {world_id}")
    if not _NAME.match(name):
        raise ValueError(f"the world's name is letters, digits and _ (its dispatcher is EVT_WORLD_<NAME>), not {name!r}")
    root = Path(game) / folder
    if not root.is_dir():
        raise ValueError(f"{root} is not a mod folder of this install")
    mine = [(i, n) for i, n in world_scenes(game, folder) if in_band(i)]
    if mine and mine[0] != (world_id, name):
        raise ValueError(f"{folder} already registers a blank world, {mine[0][0]} ({mine[0][1]}): one per folder")
    for f in _folders(game) + ([folder] if folder not in _folders(game) else []):
        if f == folder:
            continue
        for i, n in world_scenes(game, f):
            if i == world_id:
                raise ValueError(f"world {world_id} is registered by {f} ({n}): world ids are shared by every mod "
                                 "folder, pick another id in the band")
        if world_id in dictionary_ids_at(Path(game) / f):
            kind, nm = dictionary_ids_at(Path(game) / f)[world_id]
            raise ValueError(f"id {world_id} is {f}'s {kind} {nm}: ids are shared by every mod folder")
    tpl = _template(game, dispatchers)
    plan = []
    for lang, data in sorted(tpl.items()):
        p = script_path(game, folder, name, lang)
        if p.is_file():
            if p.read_bytes() == data:
                continue
            raise ValueError(f"{p} exists with other bytes than the game's {TEMPLATE.upper()}: it is not a copy this "
                             "command wrote, so it is left alone (move it aside to start a blank world here)")
        plan.append((p, data))
    line = f"WorldScene {world_id} {name}"
    out = {"id": world_id, "name": name, "line": line, "written": [str(p) for p, _ in plan],
           "already": bool(mine), "relaunch": not mine, "dry_run": dry_run}
    if dry_run:
        return out
    from ..fsutil import atomic_write_text, locked_sidecar
    for p, data in plan:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    if not mine:
        patch = _patch(game, folder)
        with locked_sidecar(patch):
            text = patch.read_text(encoding="utf-8-sig") if patch.is_file() else ""
            if not any(_LINE.match(ln) and int(_LINE.match(ln).group(1)) == world_id for ln in text.splitlines()):
                atomic_write_text(patch, text + ("" if not text or text.endswith("\n") else "\n") + line + "\n")
    return out


def remove(game, folder: str, *, dry_run: bool = False, dispatchers=None) -> dict:
    """Take a folder's blank world back: its ``WorldScene`` line, and each dispatcher copy that is still byte-identical
    to the template (an edited one stays, and is named). The world's land (``Disc9``) stays: it is the folder's
    content, and a later :func:`make` finds it again. ``{"id", "name", "removed", "kept", "line_removed"}``."""
    mine = [(i, n) for i, n in world_scenes(game, folder) if in_band(i)]
    if not mine:
        raise ValueError(f"{folder} registers no blank world")
    wid, name = mine[0]
    tpl = _template(game, dispatchers)
    removed, kept = [], []
    for p in sorted(Path(game, folder, *SCRIPT_DIR).glob(f"*/EVT_WORLD_{name}.eb.bytes")):
        (removed if p.read_bytes() == tpl.get(p.parent.name) else kept).append(str(p))
    out = {"id": wid, "name": name, "removed": removed, "kept": kept, "line_removed": True, "dry_run": dry_run}
    if dry_run:
        return out
    from ..fsutil import atomic_write_text, locked_sidecar
    for p in removed:
        Path(p).unlink()
    patch = _patch(game, folder)
    with locked_sidecar(patch):
        lines = patch.read_text(encoding="utf-8-sig").splitlines(keepends=True)
        keep = [ln for ln in lines if not (_LINE.match(ln) and in_band(int(_LINE.match(ln).group(1))))]
        atomic_write_text(patch, "".join(keep))
    return out
