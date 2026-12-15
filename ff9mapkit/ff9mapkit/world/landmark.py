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
* **its dot on the world map** -- a named custom place gets one (:mod:`.mapdots`, engine patch s175): location
  ``case - 1``, which the full map labels with the nameplate's own name, shown from the first visit on (``map_dot``
  "visited", the stock towns' rule), "always", or "off".

ONE FOLDER OWNS THE WORLD'S SCRIPTS. The dispatcher ``.eb`` files and the name table (text block 68) are whole-file
overrides: the first folder in ``FolderNames`` that ships one hides every other folder's. A landmark written into a
second folder would either vanish or erase the first folder's entrances, so :func:`plan` refuses when another
folder of the stack already holds them and names the folder to use.

:func:`place` runs the plan through ``entrance.author_entrance`` -- the one writer of the entrance -- and then puts the
dot's line into the folder's ``MapLocations.txt`` (``mapdots.put``; ``mapdots.drop`` when the dot is "off").
:func:`deployed` reads a folder's landmarks back out of its dispatchers, and :func:`remove` takes one back out:
the trigger function from every dispatcher and language, the event bits from its tiles, its name from the table.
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
    mine = Path(str(mod_folder))
    for folder in stack(game):
        if folder.lower() == str(mod_folder).lower():
            continue
        try:                                             # the same folder, spelled as a path
            if mine.is_absolute() and mine.resolve() == (root / folder).resolve():
                continue
        except OSError:
            pass
        from .entrance import blank_world_of
        bw = blank_world_of(folder, game)                # a blank world's own script hides none of the game's
        own = f"EVT_WORLD_{bw['name']}.eb.bytes".lower() if bw else None
        has_eb = any(p.name.lower() != own for p in (root / folder / _EB_WORLD / "us").glob("*.eb.bytes")) \
            if (root / folder / _EB_WORLD / "us").is_dir() else False
        try:
            has_names = _mes_path(folder, game).is_file()
        except (config.ConfigError, OSError):
            has_names = False
        if has_eb or has_names:
            out.append((folder, has_eb, has_names))
    return out


def _blank_shadow(mod_folder: str, blank: dict, game=None) -> list:
    """Other folders of the stack that also ship the blank world's script (``EVT_WORLD_<NAME>``)."""
    try:
        root = config.find_game_path(game)
    except config.ConfigError:
        return []
    fname = f"EVT_WORLD_{blank['name']}.eb.bytes"
    return [f for f in stack(game) if f.lower() != Path(str(mod_folder)).name.lower()
            and (root / f / _EB_WORLD / "us" / fname).is_file()]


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
         allow_shadow: bool = False, disc: int = 1, map_dot: str = "visited", game=None) -> dict:
    """The landmark as ``author_entrance`` arguments, with the reasons in words: ``{"kwargs", "words",
    "warnings", "route", "cell", "at", "case", "name", "dot"}``. Raises :class:`LandmarkRefused` for a landmark that
    would not work (module docstring). Writes nothing."""
    from . import entrance as EN
    from . import mapdots as MD
    from .frames import wrap_world_xz
    if map_dot not in MD.SHOW_MODES:
        raise LandmarkRefused(f"map_dot is one of {', '.join(MD.SHOW_MODES)} (got {map_dot!r})")
    dot = None
    x, z = wrap_world_xz(float(at[0]), float(at[1]))
    cell = cell_for((x, z))
    block = EN.cell_to_block(*cell)
    words, warnings = [], []
    words.append(f"at world ({x:g}, {z:g}): cell {cell}, block {tuple(block)}")

    # ---- a blank world: its way out (rung C32) ----
    blank = None
    if _world_of(disc) == EN.BLANK_DISC:
        blank = EN.blank_world_of(mod_folder, game)
        if blank is None:
            raise LandmarkRefused(f"{mod_folder} registers no blank world (world-blank registers one): a landmark on "
                                  f"disc {EN.BLANK_DISC} is a blank world's way out")
        if name:
            raise LandmarkRefused("a nameplate in a blank world is not built yet: leave the name out, and the way out "
                                  "waits for Confirm under a \"!\"")
        if building or building_at:
            raise LandmarkRefused("a building in a blank world is not built yet: place the way out without one")
        if route == "stock" or case is not None:
            raise LandmarkRefused("a blank world's way out enters a field of your own: the game's own entrances "
                                  "belong to the game's own world")
        from . import mesh as M
        if M.deployed_override(mod_folder, block[0], block[1], disc=EN.BLANK_DISC, part="Terrain",
                               game=game) is None:
            raise LandmarkRefused(
                f"block {tuple(block)} of blank world {blank['id']} is open sea in {mod_folder}: a way out stands on "
                "land made there. Add an island first (and promote the draft: the World tab's land reaches the "
                "folder when it is promoted).")
        clash = _blank_shadow(mod_folder, blank, game)
        if clash and not allow_shadow:
            raise LandmarkRefused(
                f"{clash[0]} also ships EVT_WORLD_{blank['name']}, and the game reads a world's script whole from the "
                f"first folder that has it: a way out written into {mod_folder} could be hidden. Pass --allow-shadow "
                "if that is meant.")
        route = "direct"
        words.append(f"in blank world {blank['id']} ({mod_folder}): its way out, into its own script "
                     f"EVT_WORLD_{blank['name']} and its own ground (no disc-4 mirror)")

    # ---- one folder owns the world's scripts ----
    owners = _owner_conflict(mod_folder, game) if blank is None else []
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
            try:
                dot = MD.landmark_dot(the_case, (x, z), show=map_dot)
            except MD.MapDotRefused as e:
                raise LandmarkRefused(f"its dot on the world map: {e}") from None
            words.append(MD.describe(dot) if dot is not None else
                         "no dot on the world map (--map-dot off; a dot it had before is taken out)")
        elif walk_on:
            words.append(f"enters custom field {enters} (registered by {reg[enters]}) the moment the party steps on "
                         "it (walk-on)")
            warnings.append("a walk-on entrance has no Confirm to wait for: in co-op a guest who steps on it enters "
                            "alone. Give it a --name, or drop --walk-on, unless it is a scripted threshold.")
        else:
            kwargs["prompt"] = True
            words.append(f"enters custom field {enters} (registered by {reg[enters]}): a \"!\" over the party on "
                         "its tiles, Confirm to enter." + ("" if _world_of(disc) == EN.BLANK_DISC
                                                          else " Give it a --name for a nameplate (and a dot on "
                                                               "the world map, which shows the name)."))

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
            "at": (x, z), "case": the_case, "name": name if how == "direct" else None, "enters": enters,
            "world": blank["id"] if blank is not None else None, "dot": dot}


def place(at, enters: int, *, mod_folder: str, dry_run: bool = False, skip_mirror: bool = False, **kw) -> dict:
    """Plan the landmark and write it (``entrance.author_entrance``), then its dot on the world map (a named custom
    place on the game's own world): ``{"plan", "info", "dot"}``, ``dot`` = what ``mapdots.put`` (or, with the dot
    "off", ``mapdots.drop``) did, None for a place that has none."""
    from . import entrance as EN
    from . import mapdots as MD
    p = plan(at, enters, mod_folder=mod_folder, **kw)
    info = EN.author_entrance(dry_run=dry_run, skip_mirror=skip_mirror, **p["kwargs"])
    dot = None
    if p["route"] == "direct" and p.get("case") and p.get("world") is None:
        game = kw.get("game")
        dot = MD.put(mod_folder, p["dot"], game=game, dry_run=dry_run) if p.get("dot") is not None else \
            MD.drop(mod_folder, p["case"] - 1, game=game, dry_run=dry_run)
    return {"plan": p, "info": info, "dot": dot}


# ---------------------------------------------------------------- taking one back out
def _find(mod_folder, *, at=None, name=None, game=None, disc: int = 1) -> dict:
    rows = deployed(mod_folder, game=game, disc=disc)
    if name is not None:
        want = " ".join(str(name).split())
        hits = [r for r in rows if r.get("name") == want and r["route"] == "direct"]
        if not hits:
            raise LandmarkRefused(f"{mod_folder} holds no landmark named \"{want}\" (world-landmark --list shows "
                                  "what it holds)")
    else:
        cell = cell_for(at)
        hits = [r for r in rows if r["cell"] == cell]
        if not hits:
            raise LandmarkRefused(f"{mod_folder} holds no landmark in cell {cell} (world point {at[0]:g}, "
                                  f"{at[1]:g}); world-landmark --list shows what it holds")
    if len(hits) > 1:
        raise LandmarkRefused(f"{len(hits)} landmarks match ({', '.join(str(r['cell']) for r in hits)}): name the "
                              "one to remove by --at, a point in its cell")
    return hits[0]


def _free_name(mod_folder, case: int, *, game=None, dry_run: bool = False) -> list:
    """Give a nameplate case's slot back in every language's name table: the slot reads the '?' placeholder again,
    trailing placeholders past the stock table are dropped, and a table left exactly as stock ships it is DELETED
    (an override that says nothing new would only shadow another folder's). Returns the paths changed."""
    from .. import dialogue
    from ..fsutil import atomic_write_text
    from .navimap import EXTEND_PLACEHOLDER, WORLD_TEXT_BLOCK
    root = config.find_mod_root(config.find_game_path(game), mod_folder)
    layout = config.ModLayout(root)
    changed = []
    for lang in config.LANGS:
        dest = Path(layout.mes_path(lang, WORLD_TEXT_BLOCK))
        if not dest.is_file():
            continue
        body = dest.read_text(encoding="utf-8")
        t0 = dialogue.parse_mes(body).get(0)
        if t0 is None or not t0.text:
            continue
        text = t0.text
        cut = text.find("]") + 1 if text.startswith("[TBLE=") else 0
        entries = text[cut:].split("\n")
        if case >= len(entries):
            continue
        stock = dialogue.extract_field_mes(9000, lang=lang, game=game, zone_id=WORLD_TEXT_BLOCK)
        n_stock = 61
        if stock:
            s0 = dialogue.parse_mes(stock).get(0)
            if s0 is not None and s0.text:
                st = s0.text
                n_stock = len(st[st.find("]") + 1 if st.startswith("[TBLE=") else 0:].split("\n"))
        entries[case] = EXTEND_PLACEHOLDER
        while len(entries) > n_stock and entries[-1].strip() in ("", "?"):
            entries.pop()
        new_body = body.replace(text, text[:cut] + "\n".join(entries), 1)
        if new_body == body:
            continue
        changed.append(dest)
        if dry_run:
            continue
        if stock is not None and new_body == stock:
            dest.unlink()
        else:
            atomic_write_text(dest, new_body, newline="\n")
    return changed


def remove(*, mod_folder: str, at=None, name=None, keep_building: bool = False, dry_run: bool = False,
           skip_mirror: bool = False, disc: int = 1, game=None) -> dict:
    """Take a landmark back out of ``mod_folder``: its trigger function from every world dispatcher and language
    (``eb.edit.remove_function``, the inverse of the add that placed it), the event bits from its trigger tiles,
    and its name from the name table. Found by ``at`` (a world point in its cell) or by ``name``.

    * A dispatcher file left exactly as stock ships it is DELETED: a stock copy in a mod folder would only shadow
      another folder's entrances.
    * Each trigger tile goes back to stock's own IDALL where the tile is still stock's triangle (so its AREA is
      the one stock gave it), else it keeps its area and loses only the event bits. The ground's shape is never
      touched; the cleared override is written through the one writer and mirrored to disc 4.
    * The save's "visited" bit for a named place stays in the save: it is the player's history, not the mod's.

    ``disc=9`` takes the way out of the folder's BLANK WORLD (rung C32) instead: from its own dispatcher only, which
    stays (it is the world's script; a cell tag its template has gets the template's own body back), and off its
    ``Disc9`` ground, with no mirror. Each world's landmarks are its own: the other world's script is not touched.

    REFUSED: a landmark placed through ``world-entrance``'s switch surgery (a repointed stock case -- restore the
    dispatcher backups it printed); and a block that also carries a building, unless ``keep_building`` -- the
    building's footprint was cut into the ground and stamped impassable, and what stood there before is not on
    record, so the entrance can go and the building stay as scenery, but the two cannot be told apart to take
    both. Returns ``{"row", "dispatchers", "deleted", "tiles", "names", "words", "dry_run"}``."""
    from ..eb import edit as E
    from ..eb.model import EbScript
    from . import discmirror as DM
    from . import entrance as EN
    from . import extract as W
    from . import mesh as M
    if (at is None) == (name is None):
        raise LandmarkRefused("name the landmark to remove: --at WX,WZ (a point in its cell) or --name")
    row = _find(mod_folder, at=at, name=name, game=game, disc=disc)
    cell, event = row["cell"], row["event"]
    tag = EN.pack_cell_tag(cell[0], cell[1], event)
    bx, by = row["block"]
    if row["route"] == "stock" and row.get("enters") is None:
        raise LandmarkRefused(
            f"the entrance in cell {cell} rides dispatch case {row.get('case')}, which is no stock place's: it was "
            "placed through world-entrance's switch surgery, which also rewrote the dispatchers' AREA switch. "
            "Restore the dispatcher backups that placement printed (backups/world-entrance) to take it out.")
    root = config.find_game_path(game)
    # (a blank world's way out never carries a building -- placing one there is refused -- so an Object part on its
    # block is the land's own: the island card writes one. Judged on disc 1 only: rung C32's lab, whose remove this
    # refused on the island's own Object.)
    has_building = _world_of(disc) == 1 and         M.deployed_override(mod_folder, bx, by, disc=disc, part="Object", game=game) is not None
    if has_building and not keep_building:
        raise LandmarkRefused(
            f"block ({bx}, {by}) also carries a building in {mod_folder} (an Object override). Its footprint was cut "
            "into the ground and stamped impassable, and what stood there before is not on record. Pass "
            "--keep-building to remove the entrance and leave the building standing as scenery, or restore the "
            "block's files from their backups to take both.")
    words = [f"the landmark in cell {cell} (block ({bx}, {by}))"
             + (f", \"{row['name']}\"" if row.get("name") and row["route"] == "direct" else "")
             + (f", into field {row['enters']}" if row.get("enters") is not None else "")]

    # ---- the trigger function, out of every dispatcher and language ----
    stock = EN.load_all_dispatchers(game)
    eb_root = root / mod_folder / _EB_WORLD
    blank = EN.blank_world_of(mod_folder, game)
    in_world = _world_of(disc)
    written, deleted = [], []
    for lang_dir in sorted(p for p in eb_root.iterdir() if p.is_dir()) if eb_root.is_dir() else ():
        for path in sorted(lang_dir.glob("*.eb.bytes")):
            disp = path.name.split(".")[0].lower()
            in_blank = blank is not None and disp == blank["dispatcher"]
            if (EN.BLANK_DISC if in_blank else 1) != in_world:
                continue                                 # the other world's script: its landmarks are its own
            data = path.read_bytes()
            try:
                if EbScript.from_bytes(data).entry(0).func_by_tag(tag) is None:
                    continue
            except Exception:                            # noqa: BLE001 -- not a dispatcher this verb can read
                continue
            if in_blank:                                 # a blank world's script is a copy, and stays: a tag its
                tpl = (stock.get(blank["template"]) or {}).get(lang_dir.name)   # template has gets the template's
                ex = EbScript.from_bytes(tpl).entry(0).func_by_tag(tag) if tpl is not None else None   # own body
                out = E.replace_function_body(data, 0, tag, tpl[ex.abs_start:ex.abs_end]) if ex is not None \
                    else E.remove_function(data, 0, tag)
                written.append(path)
                if not dry_run:
                    path.write_bytes(out)
                continue
            out = E.remove_function(data, 0, tag)
            base = (stock.get(disp) or {}).get(lang_dir.name)
            if base is not None and out == base:
                deleted.append(path)
                if not dry_run:
                    path.unlink()
            else:
                written.append(path)
                if not dry_run:
                    path.write_bytes(out)
    words.append(f"its trigger out of {len(written) + len(deleted)} dispatcher file"
                 f"{'s' if len(written) + len(deleted) != 1 else ''}"
                 + (f" ({len(deleted)} left as stock ships them, so deleted)" if deleted else ""))
    if not dry_run:
        for lang_dir in (p for p in eb_root.iterdir() if p.is_dir()) if eb_root.is_dir() else ():
            if not any(lang_dir.iterdir()):
                lang_dir.rmdir()

    # ---- the trigger tiles ----
    tiles = 0
    dep = M.deployed_override(mod_folder, bx, by, disc=disc, part="Terrain", game=game)
    if dep is not None:
        ter = M.blockmesh_from_ff9mesh(dep, disc=disc, x=bx, y=by, lod="0_1", part="terrain")
        try:
            st = W.read_block(bx, by, disc=disc, part="terrain", game=game)
            stock_id = {tuple(sorted(tuple(round(c, 4) for c in st.verts[v]) for v in tri)):
                        float(st.tangents[tri[0]][0]) for tri in st.tris}
        except (ValueError, FileNotFoundError):
            stock_id = {}
        ox, oz = W.block_world_origin(bx, by)
        x0, z1 = cell[0] * CELL, -cell[1] * CELL
        for tri in ter.tris:
            d = W.decode_id(int(round(ter.tangents[tri[0]][0])))
            if d["event"] != event:
                continue
            cx = sum(ter.verts[v][0] for v in tri) / 3.0 + ox
            cz = sum(ter.verts[v][2] for v in tri) / 3.0 + oz
            if not (x0 <= cx <= x0 + CELL and z1 - CELL <= cz <= z1):
                continue                                 # another cell's tiles: another landmark's
            key = tuple(sorted(tuple(round(c, 4) for c in ter.verts[v]) for v in tri))
            was = stock_id.get(key)
            idall = was if was is not None and not W.decode_id(int(round(was)))["event"] else \
                float(W.encode_id(0, d["area"], d["topograph"], d["flags"]))
            for v in tri:
                ter.tangents[v][0] = idall
            tiles += 1
        if tiles and not dry_run:
            dest = M.deploy_override(ter, mod_folder=mod_folder, game=game, part="Terrain", disc=disc)
            if in_world == 1:                            # (a blank world's ground has no disc-4 twin)
                DM.auto_mirror([dest], mod_folder=mod_folder, skip_mirror=skip_mirror)
    words.append(f"the event bits off {tiles} trigger tile{'s' if tiles != 1 else ''} on block ({bx}, {by})"
                 + ("" if tiles else " (none found: the ground there was already changed)"))

    # ---- the name ----
    names = []
    if row["route"] == "direct" and row.get("case") and row.get("name"):
        names = _free_name(mod_folder, row["case"], game=game, dry_run=dry_run)
        words.append(f"its name out of the name table (case {row['case']}, {len(names)} language"
                     f"{'s' if len(names) != 1 else ''}): the case is free again")

    # ---- its dot on the world map ----
    dot = None
    if row["route"] == "direct" and row.get("case") and in_world == 1:
        from . import mapdots as MD
        dot = MD.drop(mod_folder, row["case"] - 1, game=game, dry_run=dry_run)
        if dot["removed"]:
            words.append(f"its dot off the world map (location {row['case'] - 1}"
                         + (", and the dot file with it: nothing else was in it" if dot["done"] == "deleted" else "")
                         + ")")
    if has_building:
        words.append("the building stays, with its blocked footprint, as scenery (--keep-building)")
    return {"row": row, "dispatchers": [str(p) for p in written], "deleted": [str(p) for p in deleted],
            "tiles": tiles, "names": [str(p) for p in names], "words": words, "dry_run": dry_run,
            "kept_building": has_building, "dot": dot}


def write_dots(mod_folder: str, *, show: str = "visited", dry_run: bool = False, game=None) -> list:
    """Give every named custom landmark ``mod_folder`` holds on the game's own world its dot on the world map --
    for landmarks placed before dots existed (rung C39) -- or, with ``show`` "off", take their dots out. A landmark
    that already has a dot keeps it (its line came from :func:`place`, at the exact point placed). A new dot stands
    at the landmark's CELL'S MIDDLE: the exact point a landmark was placed at is not on record, and on the full map a
    32u cell is 5 pixels across, so the dot is at most 2.5 pixels off. Returns ``[{"row", "dot", "kept"}]``."""
    from . import mapdots as MD
    have = MD.dots(mod_folder, game)
    out = []
    for row in deployed(mod_folder, game=game, disc=1):
        if row["route"] != "direct" or not row.get("case") or not row.get("name"):
            continue
        loc = row["case"] - 1
        if show == "off":
            out.append({"row": row, "dot": MD.drop(mod_folder, loc, game=game, dry_run=dry_run), "kept": False})
        elif loc in have and not have[loc]["clear"]:
            out.append({"row": row, "dot": {"line": have[loc]["line"], "done": "kept"}, "kept": True})
        else:
            d = MD.landmark_dot(row["case"], row["at"], show=show)
            out.append({"row": row, "dot": MD.put(mod_folder, d, game=game, dry_run=dry_run), "kept": False})
    return out


# ---------------------------------------------------------------- what a folder already holds
_FIELD_OP = re.compile(rb"\x2b\x00(..)", re.S)


def _world_of(disc) -> int:
    """Which world a disc is: 1 for the game's own (disc 1 and its disc-4 twin), else the blank world's disc."""
    from .entrance import BLANK_DISC
    return BLANK_DISC if int(disc) == BLANK_DISC else 1


def deployed(mod_folder: str, *, game=None, disc=None) -> list:
    """The landmarks ``mod_folder``'s world dispatchers hold, read back from its own files: every object-0 function
    under a cell tag that stock's dispatcher does not have. Each ``{"cell", "event", "at", "block", "enters",
    "case", "name", "route", "worlds", "disc", "world", "dot"}`` (``at`` = the cell's middle; ``name`` from this folder's
    name table; ``disc`` 1 for the game's own world, 9 for the folder's blank world, whose id is ``world``; ``dot`` the
    location id of its dot on the world map when this folder's MapLocations.txt has one, else None).

    A BLANK WORLD's dispatcher (rung C31) is a copy of a stock one, so it is read against THAT (its template): its
    inherited functions are the game's, not the folder's, and only a function the template lacks -- or one whose body
    differs from the template's -- is a landmark (its way out, rung C32). ``disc`` keeps one world's rows (1 or 4: the
    game's own; 9: the blank world's); None lists both."""
    from ..eb.model import EbScript
    from . import entrance as EN
    try:
        root = config.find_game_path(game)
    except config.ConfigError:
        return []
    eb_dir = root / mod_folder / _EB_WORLD / "us"
    if not eb_dir.is_dir():
        return []
    from . import mapdots as MD
    stock = EN.load_all_dispatchers(game)
    names = name_table(mod_folder, game)
    blank = EN.blank_world_of(mod_folder, game)
    have_dots = MD.dots(mod_folder, game)
    want = None if disc is None else _world_of(disc)
    try:
        from .locate import case_to_fields
        a2f = case_to_fields(game=game)
    except Exception:                                    # noqa: BLE001 -- the listing still names the case
        a2f = {}
    found = {}
    for path in sorted(eb_dir.glob("*.eb.bytes")):
        disp = path.name.split(".")[0].lower()
        in_blank = blank is not None and disp == blank["dispatcher"]
        world_disc = EN.BLANK_DISC if in_blank else 1
        if want is not None and world_disc != want:
            continue
        base = (stock.get(blank["template"] if in_blank else disp) or {}).get("us")
        try:
            data = path.read_bytes()
            mine = EbScript.from_bytes(data).entry(0)
            theirs = {f.tag: base[f.abs_start:f.abs_end] for f in EbScript.from_bytes(base).entry(0).funcs} \
                if base else {}
        except Exception:                                # noqa: BLE001 -- a file that does not parse lists nothing
            continue
        for f in mine.funcs:
            cell = EN.unpack_cell_tag(f.tag)
            if cell is None:
                continue
            body = data[f.abs_start:f.abs_end]
            if f.tag in theirs and (not in_blank or theirs[f.tag] == body):
                continue                                 # the game's own (or, in a blank world, inherited as is)
            row = found.setdefault((world_disc, f.tag), {
                "cell": (cell[0], cell[1]), "event": cell[2], "at": EN.cell_world_center(cell[0], cell[1]),
                "block": tuple(EN.cell_to_block(cell[0], cell[1])), "worlds": [], "disc": world_disc,
                "world": blank["id"] if in_blank else None, "dot": None})
            row["worlds"].append(disp.replace("evt_world_", ""))
            case = EN.byte39_value(body)
            hits = _FIELD_OP.findall(body)
            if hits:                                     # the trigger warps itself: a custom field
                row["enters"] = int.from_bytes(hits[-1], "little")
                row["case"] = case if case and case >= 61 else None
                row["route"] = "direct"
                row["name"] = names[case].strip() if case and 61 <= case < len(names) else None
                if row["case"] and not in_blank and (row["case"] - 1) in have_dots \
                        and not have_dots[row["case"] - 1]["clear"]:
                    row["dot"] = row["case"] - 1
            else:                                        # the game's own dispatch case
                row["case"] = case
                row["route"] = "stock"
                fields = [fld for cond, fld in a2f.get(case, ()) if cond == "default" and fld is not None]
                row["enters"] = fields[0] if fields else None
                row["name"] = names[case].strip() if case is not None and case < len(names) else None
    return [found[k] for k in sorted(found, key=lambda k: (k[0], found[k]["cell"][1], found[k]["cell"][0]))]
