"""The front door for an enterable place on the world map: a point, a destination and a name.

``world-entrance`` can author every kind of overworld entrance, and its thirty flags show it: a 32u cell where every
other world verb takes a world point, three destination flags for two routes, two superseded nameplate lanes beside
the live one, a dispatch case to pick by hand from a band whose free slots only a census knows, and a raw IDALL
(``--building-idall 4078``) without which a building on a donor-backed cell turns into invisible walls.
:func:`plan` asks only what the place IS and picks the lanes the studies proved:

* **where** -- a world point ``(x, z)``, as the debug menu and the 3D view read it. The cell is the one that holds
  it; the trigger tiles are a cluster round the point, pulled inside the cell (a tile over the cell's edge packs
  another cell's tag and fires nothing).
* **what it enters** -- a field id. A place the stock map already enters (Ice Cavern, Dali...) rides the game's own
  dispatch case, its own nameplate and all. A CUSTOM field goes direct -- and must be REGISTERED in a folder the
  game loads (a ``FieldScene`` line in its DictionaryPatch): a warp to an unregistered id is a black screen, so that
  is refused here, in words, before anything is written.
* **its name** -- a custom place's nameplate ("Lamplight", then "Enter with [X]"). The plate needs a dispatch
  case of its own in THE VIRGIN BAND (61-155 but the vehicle trio 91-93; no stock byte is touched there), and
  :func:`free_case` finds the lowest one this folder's name table has not given out -- or the one this very name
  already holds, so a re-run is the same landmark, not a second one. Without a name the place still waits for
  Confirm under the "!" bubble, as stock towns do; ``walk_on`` is the auto-warp for a scripted threshold.
* **its building** -- an OBJ. It is seated on the ground and its footprint blocked; when the block's prefab already
  owns an Object (a real town's block, or a carried / minted one, which rides a donor prefab) the model is stamped
  render-only (IDALL 4078), the law the long flag stood for.

ONE FOLDER OWNS THE WORLD'S SCRIPTS. The dispatcher ``.eb`` files and the name table (text block 68) are whole-file
overrides: the first folder in ``FolderNames`` that ships one hides every other folder's. A landmark written into a
second folder would either vanish or erase the first folder's entrances, so :func:`plan` refuses when another
folder of the stack already holds them and names the folder to use.

:func:`place` runs the plan through ``entrance.author_entrance`` -- the one writer; nothing here writes a byte.
:func:`deployed` reads a folder's landmarks back out of its dispatchers.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

from .. import config

CELL = 32.0
TRIGGER_RADIUS = 14.0             # the trigger cluster's radius when the point leaves it room (the verb's default)
TRIGGER_LEAST = 8.0               # ...and the smallest one worth laying: a 4u tile and its neighbours
RENDER_ONLY_IDALL = 4078          # WMPhysics skips it: a model on a block whose prefab owns an Object collides not
_FIELD_SCENE = re.compile(r"^\s*FieldScene\s+(\d+)\b", re.M)
_EB_WORLD = "StreamingAssets/assets/resources/commonasset/eventengine/eventbinary/world"


class LandmarkRefused(ValueError):
    """A landmark that cannot be placed as asked; the message says what to change."""


def cell_for(at) -> tuple:
    """The 32u world cell holding world point ``at = (x, z)``."""
    from .frames import wrap_world_xz
    x, z = wrap_world_xz(float(at[0]), float(at[1]))
    return int(math.floor(x / CELL)), int(math.floor(-z / CELL))


def trigger_for(at, *, want: float = TRIGGER_RADIUS, least: float = TRIGGER_LEAST) -> tuple:
    """``(centre, radius, moved)``: the trigger cluster for a landmark at ``at`` -- centred on the point when a
    cluster of at least ``least`` fits between it and the cell's edge (as wide as fits, up to ``want``), else
    pulled toward the cell's middle until one does. ``moved`` is how far the centre went."""
    from .frames import wrap_world_xz
    x, z = wrap_world_xz(float(at[0]), float(at[1]))
    cx, cz = cell_for((x, z))
    x0, z1 = cx * CELL, -cz * CELL                       # the cell spans x0..x0+32, z1-32..z1
    tx = min(max(x, x0 + least), x0 + CELL - least)
    tz = min(max(z, z1 - CELL + least), z1 - least)
    room = min(tx - x0, x0 + CELL - tx, z1 - tz, tz - (z1 - CELL))
    return (tx, tz), float(min(want, room)), math.hypot(tx - x, tz - z)


def stack(game=None) -> list:
    """The folders the game loads, highest priority first (Memoria.ini's FolderNames)."""
    from .river import stack_folders
    return list(stack_folders(game))


def registered_fields(game=None) -> dict:
    """``{field id: folder}``: every ``FieldScene`` line in the DictionaryPatch of a folder the game loads (the
    first folder that registers an id wins, as the engine reads them)."""
    try:
        root = config.find_game_path(game)
    except config.ConfigError:
        return {}
    out = {}
    for folder in stack(game):
        patch = root / folder / "DictionaryPatch.txt"
        if not patch.is_file():
            continue
        for m in _FIELD_SCENE.finditer(patch.read_text(encoding="utf-8", errors="replace")):
            out.setdefault(int(m.group(1)), folder)
    return out


def _mes_path(mod_folder, game) -> Path:
    from .navimap import WORLD_TEXT_BLOCK
    root = config.find_mod_root(config.find_game_path(game), mod_folder)
    return Path(config.ModLayout(root).mes_path("us", WORLD_TEXT_BLOCK))


def name_table(mod_folder: str, game=None) -> list:
    """The world's location names as the plate reads them, ``names[case]``: this folder's deployed table (text
    block 68, txid 0), else the stock one. ``[]`` when neither can be read (no install)."""
    from .. import dialogue
    from .navimap import WORLD_TEXT_BLOCK
    try:
        p = _mes_path(mod_folder, game)
        body = p.read_text(encoding="utf-8") if p.is_file() else \
            dialogue.extract_field_mes(9000, lang="us", game=game, zone_id=WORLD_TEXT_BLOCK)
    except (config.ConfigError, OSError, ValueError):
        return []
    if not body:
        return []
    t0 = dialogue.parse_mes(body).get(0)
    if t0 is None or not t0.text:
        return []
    text = t0.text
    if text.startswith("[TBLE="):
        text = text[text.find("]") + 1:]
    return text.split("\n")


def virgin_cases() -> list:
    """The cases a custom nameplate can take, lowest first: 61-155 without the vehicle HUD's 91-93."""
    from .entrance import RESERVED_VIRGIN_CASES, VIRGIN_CASE_MAX
    return [c for c in range(61, VIRGIN_CASE_MAX + 1) if c not in RESERVED_VIRGIN_CASES]


def free_case(names, name: str, *, taken=()) -> tuple:
    """``(case, reused)`` for a landmark called ``name``, given the name table ``names``: the case that already
    carries this very name (a re-run of the same landmark), else the lowest virgin case whose slot is empty or the
    '?' placeholder and that no deployed trigger summons (``taken``)."""
    from .navimap import EXTEND_PLACEHOLDER
    blank = {"", "?", EXTEND_PLACEHOLDER.strip()}
    cases = virgin_cases()
    for c in cases:
        if c < len(names) and names[c].strip() == name.strip():
            return c, True
    for c in cases:
        if c in taken:
            continue
        if c >= len(names) or names[c].strip() in blank:
            return c, False
    raise LandmarkRefused(f"every nameplate case is given out ({len(cases)} of them, 61-155): a world holds that "
                          "many named custom places and no more")


def _owner_conflict(mod_folder: str, game=None) -> list:
    """Other folders of the stack that already ship the world's dispatchers or its name table."""
    try:
        root = config.find_game_path(game)
    except config.ConfigError:
        return []
    out = []
    for folder in stack(game):
        if folder.lower() == str(mod_folder).lower():
            continue
        has_eb = any((root / folder / _EB_WORLD / "us").glob("*.eb.bytes")) \
            if (root / folder / _EB_WORLD / "us").is_dir() else False
        try:
            has_names = _mes_path(folder, game).is_file()
        except (config.ConfigError, OSError):
            has_names = False
        if has_eb or has_names:
            out.append((folder, has_eb, has_names))
    return out


def _donor_backed(block, mod_folder: str, *, disc: int, game=None) -> str | None:
    """Why this block's prefab already owns an Object (so a model there must be stamped render-only), or None for
    a bare block: a stock Object part, or a ``Donor.txt`` in any folder the game loads."""
    from . import extract as W
    from . import mesh as M
    bx, by = block
    try:
        W.read_block(bx, by, disc=disc, part="object", game=game)
        return "the block ships a stock Object"
    except (ValueError, FileNotFoundError):
        pass
    try:
        root = config.find_game_path(game)
    except config.ConfigError:
        return None
    rel = M.donor_sidecar_relpath(disc, bx, by)
    for folder in dict.fromkeys([str(mod_folder)] + stack(game)):
        if (root / folder / rel).is_file():
            return f"the block rides a donor prefab ({folder}'s Donor.txt)"
    return None


def _obj_has_uvs(path) -> bool:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return any(line.startswith("vt ") for line in fh)
    except OSError:
        return True


def plan(at, enters: int, *, mod_folder: str, name: str | None = None, building: str | None = None,
         building_at=None, walk_on: bool = False, route: str = "auto", case: int | None = None,
         allow_shadow: bool = False, disc: int = 1, game=None) -> dict:
    """The landmark as ``author_entrance`` arguments, with the reasons in words: ``{"kwargs", "words",
    "warnings", "route", "cell", "at", "case", "name"}``. Raises :class:`LandmarkRefused` for a landmark that would
    not work (module docstring). Writes nothing."""
    from . import entrance as EN
    from .frames import wrap_world_xz
    x, z = wrap_world_xz(float(at[0]), float(at[1]))
    cell = cell_for((x, z))
    block = EN.cell_to_block(*cell)
    words, warnings = [], []
    words.append(f"at world ({x:g}, {z:g}): cell {cell}, block {tuple(block)}")

    # ---- one folder owns the world's scripts ----
    owners = _owner_conflict(mod_folder, game)
    if owners and not allow_shadow:
        folder, has_eb, has_names = owners[0]
        what = " and ".join(w for w, on in (("world scripts", has_eb), ("the world's name table", has_names)) if on)
        raise LandmarkRefused(
            f"{folder} already ships {what}, and the game reads those whole from the first folder that has them: a "
            f"landmark written into {mod_folder} would hide {folder}'s entrances or be hidden by them. Place it with "
            f"--mod-folder {folder} (or pass --allow-shadow if {mod_folder} is meant to replace them).")

    # ---- what it enters ----
    enters = int(enters)
    stock = None
    if route in ("auto", "stock"):
        try:
            stock = EN.resolve_destination(field=enters, game=game)
        except ValueError:
            if route == "stock":
                raise LandmarkRefused(f"field {enters} is not a place the stock world map enters (world-locate "
                                      "lists them)") from None
    kwargs = {"cell": cell, "mod_folder": mod_folder, "disc": disc, "game": game}
    the_case = None
    if stock is not None and route != "direct":
        if name:
            raise LandmarkRefused(f"field {enters} is a stock place: it shows the game's own name on its plate. Drop "
                                  "--name, or enter a custom field of your own.")
        if walk_on:
            raise LandmarkRefused("a stock place is entered the game's own way (stand on it, press Confirm): "
                                  "--walk-on is for a custom field")
        kwargs["field"] = enters
        the_case = stock["case"]
        how = "stock"
        words.append(f"enters field {enters} the game's own way (dispatch case {the_case}): its own nameplate, "
                     "Confirm to enter")
    else:
        reg = registered_fields(game)
        if enters not in reg:
            where = ", ".join(stack(game)) or "no Memoria.ini found"
            raise LandmarkRefused(
                f"field {enters} is not registered in any folder the game loads ({where}): a warp to it is a black "
                f"screen. Deploy it first (tools/deploy_field.py <field.toml> --id {enters}), then place the landmark.")
        kwargs["direct_field"] = enters
        how = "direct"
        if name:
            name = " ".join(str(name).split())
            if not name or "\n" in name:
                raise LandmarkRefused("a landmark's name is one line of text")
            names = name_table(mod_folder, game)
            if case is not None:
                the_case = int(case)
                if the_case not in virgin_cases():
                    raise LandmarkRefused(f"case {the_case} is not a nameplate case a custom place can take (61-155 "
                                          "without 91-93)")
                reused = the_case < len(names) and names[the_case].strip() == name
            else:
                taken = {d["case"] for d in deployed(mod_folder, game=game) if d.get("case")}
                the_case, reused = free_case(names, name, taken=taken)
            kwargs.update(nameplate_name=name, nameplate_case=the_case)
            words.append(f"enters custom field {enters} (registered by {reg[enters]}) under the nameplate "
                         f"\"{name}\": case {the_case}"
                         + (", the one this name already holds (the same landmark again)" if reused
                            else ", the lowest free one")
                         + "; shows \"?\" until the first visit, then the name; Confirm to enter")
        elif walk_on:
            words.append(f"enters custom field {enters} (registered by {reg[enters]}) the moment the party steps on "
                         "it (walk-on)")
            warnings.append("a walk-on entrance has no Confirm to wait for: in co-op a guest who steps on it enters "
                            "alone. Give it a --name, or drop --walk-on, unless it is a scripted threshold.")
        else:
            kwargs["prompt"] = True
            words.append(f"enters custom field {enters} (registered by {reg[enters]}): a \"!\" over the party on "
                         "its tiles, Confirm to enter. Give it a --name for a nameplate.")

    # ---- the trigger tiles ----
    centre, radius, moved = trigger_for((x, z))
    kwargs.update(trigger_at=centre, trigger_radius=radius)
    words.append(f"trigger tiles within {radius:g}u of ({centre[0]:g}, {centre[1]:g})"
                 + (f" (pulled {moved:.1f}u into the cell: tiles over its edge would fire nothing)" if moved > 0.05
                    else ""))

    # ---- the building ----
    if building:
        if not Path(building).is_file():
            raise LandmarkRefused(f"the building's OBJ is not a file: {building}")
        b = {"obj": str(building), "at": tuple(building_at) if building_at else (x, z), "seat": True,
             "keep_block": True, "topograph": 59, "idall": None, "texture": False, "tile": None, "tile_uv": None}
        why = _donor_backed(block, mod_folder, disc=disc, game=game)
        if why:
            b["idall"] = RENDER_ONLY_IDALL
            words.append(f"building {Path(building).name}: seated on the ground, its footprint blocked, the model "
                         f"render-only ({why}, so the engine would otherwise walk on the model itself)")
        else:
            words.append(f"building {Path(building).name}: seated on the ground, its footprint blocked (a bare "
                         "block: the engine renders the model and collides only with the ground)")
        if not _obj_has_uvs(building):
            b["texture"] = True
            words.append("  its faces carry no UVs: stock atlas tiles are stamped on them (keep faces near 1-2u "
                         "panels, or the tile smears)")
        kwargs["building"] = b
    elif building_at:
        raise LandmarkRefused("--building-at places a --building: give the OBJ too")
    return {"kwargs": kwargs, "words": words, "warnings": warnings, "route": how, "cell": cell,
            "at": (x, z), "case": the_case, "name": name if how == "direct" else None, "enters": enters}


def place(at, enters: int, *, mod_folder: str, dry_run: bool = False, skip_mirror: bool = False, **kw) -> dict:
    """Plan the landmark and write it (``entrance.author_entrance``): ``{"plan", "info"}``."""
    from . import entrance as EN
    p = plan(at, enters, mod_folder=mod_folder, **kw)
    info = EN.author_entrance(dry_run=dry_run, skip_mirror=skip_mirror, **p["kwargs"])
    return {"plan": p, "info": info}


# ---------------------------------------------------------------- what a folder already holds
_FIELD_OP = re.compile(rb"\x2b\x00(..)", re.S)


def deployed(mod_folder: str, *, game=None) -> list:
    """The landmarks ``mod_folder``'s world dispatchers hold, read back from its own files: every object-0 function
    under a cell tag that stock's dispatcher does not have. Each ``{"cell", "event", "at", "block", "enters",
    "case", "name", "route", "worlds"}`` (``at`` = the cell's middle; ``name`` from this folder's name table)."""
    from ..eb.model import EbScript
    from . import entrance as EN
    try:
        root = config.find_game_path(game)
    except config.ConfigError:
        return []
    eb_dir = root / mod_folder / _EB_WORLD / "us"
    if not eb_dir.is_dir():
        return []
    stock = EN.load_all_dispatchers(game)
    names = name_table(mod_folder, game)
    try:
        from .locate import case_to_fields
        a2f = case_to_fields(game=game)
    except Exception:                                    # noqa: BLE001 -- the listing still names the case
        a2f = {}
    found = {}
    for path in sorted(eb_dir.glob("*.eb.bytes")):
        disp = path.name.split(".")[0].lower()
        base = (stock.get(disp) or {}).get("us")
        try:
            mine = EbScript.from_bytes(path.read_bytes()).entry(0)
            theirs = {f.tag for f in EbScript.from_bytes(base).entry(0).funcs} if base else set()
        except Exception:                                # noqa: BLE001 -- a file that does not parse lists nothing
            continue
        data = path.read_bytes()
        for f in mine.funcs:
            cell = EN.unpack_cell_tag(f.tag)
            if cell is None or f.tag in theirs:
                continue
            body = data[f.abs_start:f.abs_end]
            row = found.setdefault(f.tag, {"cell": (cell[0], cell[1]), "event": cell[2],
                                           "at": EN.cell_world_center(cell[0], cell[1]),
                                           "block": tuple(EN.cell_to_block(cell[0], cell[1])), "worlds": []})
            row["worlds"].append(disp.replace("evt_world_", ""))
            case = EN.byte39_value(body)
            hits = _FIELD_OP.findall(body)
            if hits:                                     # the trigger warps itself: a custom field
                row["enters"] = int.from_bytes(hits[-1], "little")
                row["case"] = case if case and case >= 61 else None
                row["route"] = "direct"
                row["name"] = names[case].strip() if case and 61 <= case < len(names) else None
            else:                                        # the game's own dispatch case
                row["case"] = case
                row["route"] = "stock"
                fields = [fld for cond, fld in a2f.get(case, ()) if cond == "default" and fld is not None]
                row["enters"] = fields[0] if fields else None
                row["name"] = names[case].strip() if case is not None and case < len(names) else None
    return [found[t] for t in sorted(found, key=lambda t: (found[t]["cell"][1], found[t]["cell"][0]))]
