"""A mod's own fights on the world map: the ``Encounters.txt`` that engine patch s176 reads.

Stock picks an overworld fight from the AREA bits of the tile the party walks on: area -> one of 25 zones, and each
zone is a fixed slice of the 355-record table (``world/worldpack.py``), matched by the tile's topograph (its ground
kind) and the mist. Every zone is owned by stock land, so a mod's land could only borrow a stock region's fights by
taking its area -- and with it the region's name in the menu and save slot, its camera and its rate. Land minted on
open sea carries area 14, whose zone has no record for any ground the kit makes: the safe road, no fights at all.

Memoria-patch s176 (``memoria-patches/s176-world-own-fights.patch``) reads
``<mod>/StreamingAssets/Data/World/Encounters.txt`` on every world load, from every folder the game loads, lowest
priority first, so a higher folder's line for a name wins::

    Encounter <name> [Cells=<cz>:<cx0>-<cx1>,...;...] [Scenes=a,b,c,d] [Pattern=0-3] [Topographs=t,...]
                     [Rate=0-255] [Music=<song>] [World=main|blank] [Condition=<NCalc>]
    Encounter <name> Clear

* ``Cells`` -- the land, as the world's 48 x 40 cells of 32 units (``x / 32``, ``-z / 32``). :func:`land` finds a
  landmass's cells from the folder's own ground: every cell, joined to the clicked one, that holds a walkable
  triangle of the folder's Terrain overrides.
* ``Scenes`` -- one to four battle scenes. Four with ``Pattern`` is a stock record exactly: :func:`stock_sets` lists
  the game's own, by region and ground, with their monsters named. Fewer share the draws about evenly.
* ``Topographs`` -- the ground kinds the fights happen on: the land's own walkable kinds, so the sea in the same
  cells keeps the game's rules.
* ``Rate`` -- how often: the step roll's encounter ratio. Battles come about as often as its square root, so
  :data:`RATES` gives 4 / 16 / 36 / 64 for half / the usual / half again / twice as often (stock zones run 11-32).
* ``World`` -- ``main`` (discs 1-4) or ``blank`` (the blank world, 9013).

The engine reads the file at every world load, so a change needs no relaunch: re-enter the world map.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path

from .. import config

ENCOUNTERS_REL = "StreamingAssets/Data/World/Encounters.txt"
ENGINE_PATCH = "s176"
CELL = 32.0
CELLS_X, CELLS_Z = 48, 40
WORLD_W, WORLD_H = 1536.0, 1280.0
BLOCK = 64.0
#: the most cells one land may have: a drawn island tops out near 900 units (``sketch.MAX_SPAN``), ~800 cells
MAX_CELLS = 1200
#: how often, as the step roll's encounter ratio: battles come about as often as its square root (the
#: ``world-encounter-frequency`` measurement), so these are half / the usual / half again / twice as often
RATES = {"rarely": 4, "normal": 16, "often": 36, "very-often": 64}
RATE_WORDS = {"rarely": "half as often as usual", "normal": "as often as the game's own plains",
              "often": "half again as often as usual", "very-often": "twice as often as usual"}
#: ground kinds by topograph, for words only (the encounter table's own keys)
GROUND_WORDS = {0: "grass", 1: "grass", 2: "grass", 3: "grass", 4: "plain", 5: "plain", 6: "plain", 7: "snowfield",
                10: "brush", 11: "brush", 12: "brush", 13: "grass", 16: "grass", 17: "desert", 18: "desert",
                27: "snow", 28: "snow", 30: "beach", 31: "beach", 32: "rock", 33: "rock", 34: "rock",
                35: "rock", 36: "forest", 37: "forest", 38: "forest", 41: "grass", 42: "swamp",
                45: "ash", 46: "ash"}
CANOPY = frozenset({36, 37, 38})
HEADER = ("# A mod's own fights on the world map (Dream World IX, engine patch s176). Each line: Encounter <name> "
          "[Cells=cz:cx0-cx1,...;...] [Scenes=a,b,c,d] [Pattern=n] [Topographs=t,...] [Rate=n] [World=main|blank]")
_LINE = re.compile(r"^Encounter\s+(\S+)(.*)$")
_TOKEN = re.compile(r"\[(\w+)=([^\]]*)\]")
_NAME = re.compile(r"^[A-Za-z0-9_.-]{1,40}$")
_BATTLE_SCENE = re.compile(r"^BattleScene\s+(\d+)\b", re.M)


class FightsRefused(ValueError):
    """Fights that cannot be set as asked; the message says why."""


# ------------------------------------------------------------------------------------------------ cells
def cell_of(x: float, z: float) -> tuple:
    """The world cell ``(cx, cz)`` of a point, wrapped as the engine's position readout wraps it."""
    x = math.fmod(float(x), WORLD_W)                  # C#'s remainder keeps the dividend's sign, as fmod does
    if x < 0:
        x += WORLD_W
    z = math.fmod(float(z), WORLD_H)
    if z > 0:
        z -= WORLD_H
    return int(x / CELL), int(-z / CELL)


def cells_token(cells) -> str:
    """``cz:x0-x1,x2-x3;cz:...`` -- each row's cells as runs, rows in order (the engine's ``[Cells=...]``)."""
    rows = {}
    for cx, cz in cells:
        rows.setdefault(cz, []).append(cx)
    parts = []
    for cz in sorted(rows):
        xs = sorted(set(rows[cz]))
        runs, start, prev = [], xs[0], xs[0]
        for x in xs[1:] + [None]:
            if x is not None and x == prev + 1:
                prev = x
                continue
            runs.append(f"{start}" if start == prev else f"{start}-{prev}")
            if x is not None:
                start = prev = x
        parts.append(f"{cz}:{','.join(runs)}")
    return ";".join(parts)


def parse_cells(token: str) -> set:
    """The inverse of :func:`cells_token`."""
    out = set()
    for row in token.split(";"):
        row = row.strip()
        if not row:
            continue
        cz, runs = row.split(":", 1)
        for run in runs.split(","):
            a, _, b = run.strip().partition("-")
            for cx in range(int(a), int(b or a) + 1):
                out.add((cx, int(cz)))
    return out


def _terrain_files(mod_folder: str, *, disc: int, game=None) -> dict:
    root = config.find_game_path(game) / mod_folder / "FF9_Data" / "WorldMap" / f"Disc{disc}" / "0_1"
    out = {}
    pat = re.compile(r"^Block\[(\d+)\]\[(\d+)\] Terrain\.ff9mesh$")
    if root.is_dir():
        for p in root.glob("r*/Block*Terrain.ff9mesh"):
            m = pat.match(p.name)
            if m:
                out[(int(m.group(1)), int(m.group(2)))] = p
    return out


def ground_cells(mod_folder: str, *, disc: int = 1, game=None) -> dict:
    """``{(cx, cz): Counter(topograph -> walkable triangles)}`` over every Terrain override ``mod_folder`` ships for
    ``disc`` (1 = the main world, 9 = the blank world): a triangle counts for the cell its middle lies in when its
    ground is walkable on foot (``placement.WALK_OK``, less 52, where the engine never rolls)."""
    from .extract import decode_id
    from .mesh import WALK_SKIP_IDS, read_ff9mesh
    from .placement import WALK_OK
    walk = set(WALK_OK) - {52}
    out: dict = {}
    for (bx, by), path in sorted(_terrain_files(mod_folder, disc=disc, game=game).items()):
        d = read_ff9mesh(path)
        verts, tan, idx = d["verts"], d["tangents"], d["indices"]
        if tan is None:
            continue
        for t in range(0, len(idx) - 2, 3):
            a, b, c = idx[t], idx[t + 1], idx[t + 2]
            idall = int(round(tan[a][0]))
            if idall in WALK_SKIP_IDS:
                continue
            topo = decode_id(idall)["topograph"]
            if topo not in walk:
                continue
            x = (verts[a][0] + verts[b][0] + verts[c][0]) / 3.0 + BLOCK * bx
            z = (verts[a][2] + verts[b][2] + verts[c][2]) / 3.0 - BLOCK * by
            out.setdefault(cell_of(x, z), Counter())[topo] += 1
    return out


def land(mod_folder: str, at, *, disc: int = 1, game=None, grounds: dict | None = None) -> dict:
    """The landmass under world point ``at``: every cell joined to its cell (8 ways, wrapping across x = 0/1536) that
    holds walkable ground of ``mod_folder``'s own Terrain overrides. Refuses a point with none (fights go on land
    the folder made) or land past :data:`MAX_CELLS` (the folder's overrides run on over stock land).
    Returns ``{"cells", "topographs", "ground", "name", "start", "at"}``: ``topographs`` its walkable kinds,
    ``ground`` its commonest kind outside the forest canopy (the key a stock region's fights are matched on)."""
    x, z = float(at[0]), float(at[1])
    grounds = ground_cells(mod_folder, disc=disc, game=game) if grounds is None else grounds
    start = cell_of(x, z)
    if start not in grounds:
        near = [c for c in grounds if abs(c[0] - start[0]) <= 1 and abs(c[1] - start[1]) <= 1]
        if not near:
            raise FightsRefused(f"no land of {mod_folder}'s at world ({x:.0f}, {z:.0f}) (cell {start[0]}, "
                                f"{start[1]}): fights go on walkable ground the folder made")
        start = min(near, key=lambda c: (c[0] - start[0]) ** 2 + (c[1] - start[1]) ** 2)
    seen, todo = {start}, [start]
    while todo:
        cx, cz = todo.pop()
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                n = ((cx + dx) % CELLS_X, cz + dz)
                if n not in seen and n in grounds:
                    seen.add(n)
                    todo.append(n)
        if len(seen) > MAX_CELLS:
            raise FightsRefused(f"the land at world ({x:.0f}, {z:.0f}) runs on past {MAX_CELLS} cells in "
                                f"{mod_folder}'s overrides: that is stock land the folder reshaped, not land it made")
    kinds = Counter()
    for c in seen:
        kinds.update(grounds[c])
    ground = next((t for t, _ in kinds.most_common() if t not in CANOPY), None)
    if ground is None:
        ground = kinds.most_common(1)[0][0]
    first = min(seen, key=lambda c: (c[1], c[0]))
    return {"cells": sorted(seen, key=lambda c: (c[1], c[0])), "topographs": sorted(kinds), "ground": ground,
            "kinds": dict(kinds), "name": f"land-{first[0]}-{first[1]}", "start": start, "at": (x, z)}


def ground_words(topographs) -> str:
    words = []
    for t in topographs:
        w = GROUND_WORDS.get(int(t), f"ground {t}")
        if w not in words:
            words.append(w)
    return ", ".join(words)


# ------------------------------------------------------------------------------------------------ the game's fights
def _cache_path() -> Path:
    from .. import provision
    return provision.cache_dir() / "worldfights" / "places.json"


def place_names(game=None, *, lang: str = "us") -> dict:
    """``{area: name}``: the world map's own location names (``ETC/worldloc.mes``, the title the menu and save slot
    show), read from the install once and cached (never committed)."""
    path = _cache_path()
    try:
        gp = str(config.find_game_path(game))
    except config.ConfigError:
        return {}
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        if doc.get("game") == gp and doc.get("lang") == lang:
            return {int(k): v for k, v in doc["names"].items()}
    except (OSError, ValueError, KeyError):
        pass
    from ..battle.extract import _ff9_data_dir, _unitypy
    from ..extract import _raw_bytes
    from ..dialogue import strip_tags
    U = _unitypy()
    data_dir = _ff9_data_dir(game)
    env = U.load(str(data_dir / "mainData"), str(data_dir / "resources.assets"))
    rm = next((o.read() for o in env.objects if getattr(getattr(o, "type", None), "name", "") == "ResourceManager"),
              None)
    names = {}
    if rm is not None:
        want = f"embeddedasset/text/{lang}/etc/worldloc.mes"
        for p, ptr in rm.m_Container:
            if str(p).lower() == want:
                raw = _raw_bytes(ptr.read())
                if raw:
                    for i, s in enumerate(raw.decode("utf-8", "replace").split("[ENDN]")):
                        s = strip_tags(s).strip()
                        if s:
                            names[i] = s
                break
    if names:
        from ..fsutil import atomic_write_text
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(path, json.dumps({"game": gp, "lang": lang, "names": names}, indent=1))
    return names


def monsters(scene_id, game=None) -> str:
    """A scene's enemies in words, e.g. ``"Python, Goblin"`` (the battle-location census), else its catalog name."""
    from .. import catalog
    try:
        from ..battle import locate
        names = locate.monster_names(int(scene_id), game=game)
    except Exception:                                              # noqa: BLE001 -- words only, never a refusal
        names = None
    if names:
        uniq = []
        for n in names:
            if n and n not in uniq:
                uniq.append(n)
        if uniq:
            return ", ".join(uniq)
    return catalog.scene_name(int(scene_id)) or f"scene {int(scene_id)}"


def stock_sets(game=None, *, disc: int = 1) -> list:
    """The game's own overworld fights, one row per zone and ground kind (the clear-sky record; the mist twin
    differs only near the Mist): ``{"zone", "areas", "place", "topograph", "ground", "scenes", "pattern",
    "friendly", "index"}``. A record's fourth slot is a Friendly Monster in stock while its sidequest is open; a
    copy lives outside that quest, so ``scenes`` puts the record's third slot there and ``friendly`` names who left."""
    from . import worldpack as WP
    dm = WP.load_discmr(disc, game=game)
    info = WP.zone_info()

    def zone_of(i):
        i = i - 254 if i >= 254 else i
        return next((z for z in range(WP.ZONE_COUNT) if info[z] <= i < info[z + 1]), None)
    special = set()                                    # (zone, topograph) a Friendly Monster row points at
    for row in dm.specials:
        for k in row:
            if k != WP.SPECIAL_EMPTY and 0 < k <= len(dm.encounters):
                special.add((zone_of(k - 1), dm.encounters[k - 1].topograph))
    names = place_names(game)
    out = []
    for zone in range(WP.ZONE_COUNT):
        areas = WP.zone_areas(zone)
        place = []
        for a in areas:
            n = names.get(a)
            if n and n not in place:
                place.append(n)
        for i in WP.zone_slice(zone):
            r = dm.encounters[i]
            if r.fog:
                continue
            scenes = list(r.scene)
            friendly = None
            if (zone, r.topograph) in special and scenes[3] != scenes[2]:
                friendly = scenes[3]
                scenes[3] = scenes[2]
            out.append({"zone": zone, "areas": areas, "place": " / ".join(place[:2]) or f"zone {zone}",
                        "topograph": r.topograph, "ground": GROUND_WORDS.get(r.topograph, f"ground {r.topograph}"),
                        "scenes": scenes, "pattern": r.pattern & 3, "friendly": friendly, "index": i})
    return out


def like_options(the_land: dict, game=None, *, disc: int = 1) -> list:
    """The stock fights a land can take: every region's record for the land's own ground kind, most common first
    in the table (so the first is a fair default)."""
    ground = the_land["ground"]
    return [s for s in stock_sets(game, disc=disc) if s["topograph"] == ground]


def stock_set_for(area: int, topograph: int, game=None, *, disc: int = 1) -> dict:
    from . import worldpack as WP
    zone = WP.area_to_zone(int(area))
    for s in stock_sets(game, disc=disc):
        if s["zone"] == zone and s["topograph"] == int(topograph):
            return s
    kinds = sorted({s["topograph"] for s in stock_sets(game, disc=disc) if s["zone"] == zone})
    raise FightsRefused(f"area {area} (zone {zone}) has no fights on {GROUND_WORDS.get(int(topograph), 'ground')} "
                        f"(topograph {topograph}); its fights are on {ground_words(kinds)} "
                        f"(topographs {', '.join(str(k) for k in kinds)}): name one with --like {area}:T")


def known_scenes(game=None) -> set:
    """Every battle scene id the game knows: the stock catalog's, and each ``BattleScene`` a loaded folder registers."""
    from .._scenedb import SCENES
    ids = set(int(v) for v in SCENES.values())
    try:
        root = config.find_game_path(game)
        from .landmark import stack
        for folder in stack(game):
            p = root / folder / "DictionaryPatch.txt"
            if p.is_file():
                ids.update(int(m.group(1)) for m in _BATTLE_SCENE.finditer(p.read_text(encoding="utf-8",
                                                                                           errors="replace")))
    except config.ConfigError:
        pass
    return ids


# ------------------------------------------------------------------------------------------------ a line
def fight_line(name: str, cells, scenes, *, pattern: int | None = None, topographs=None, rate: int | None = None,
               music: int | None = None, world: str = "main", condition: str | None = None) -> str:
    if not _NAME.match(name or ""):
        raise FightsRefused(f"a fight set's name is letters, digits, '-', '_' or '.', at most 40 (got {name!r})")
    scenes = [int(s) for s in scenes]
    if not 1 <= len(scenes) <= 4 or any(not 0 < s < 65536 for s in scenes):
        raise FightsRefused("fights need 1 to 4 battle scenes (ids 1-65535)")
    if pattern is not None and (len(scenes) != 4 or not 0 <= int(pattern) <= 3):
        raise FightsRefused("a slot pattern (0-3) needs exactly 4 scenes")
    if not cells:
        raise FightsRefused("fights need land: no cells")
    if len(set(cells)) > MAX_CELLS:
        raise FightsRefused(f"at most {MAX_CELLS} cells")
    if any(not (0 <= cx < CELLS_X and 0 <= cz < CELLS_Z) for cx, cz in cells):
        raise FightsRefused(f"a cell is off the world (0-{CELLS_X - 1}, 0-{CELLS_Z - 1})")
    if rate is not None and not 0 <= int(rate) <= 255:
        raise FightsRefused("the rate is 0-255")
    if world not in ("main", "blank"):
        raise FightsRefused("the world is main or blank")
    if condition is not None and "]" in condition:
        raise FightsRefused("a condition cannot hold ']'")
    out = f"Encounter {name} [Cells={cells_token(cells)}] [Scenes={','.join(str(s) for s in scenes)}]"
    if pattern is not None:
        out += f" [Pattern={int(pattern)}]"
    if topographs:
        out += f" [Topographs={','.join(str(int(t)) for t in sorted(set(topographs)))}]"
    if rate is not None:
        out += f" [Rate={int(rate)}]"
    if music is not None:
        out += f" [Music={int(music)}]"
    if world != "main":
        out += f" [World={world}]"
    if condition:
        out += f" [Condition={condition}]"
    return out


def rate_value(rate) -> tuple:
    """``(ratio, words)`` for a :data:`RATES` name or a number 0-255."""
    if isinstance(rate, str) and rate in RATES:
        return RATES[rate], RATE_WORDS[rate]
    try:
        n = int(rate)
    except (TypeError, ValueError):
        raise FightsRefused(f"how often: one of {', '.join(RATES)}, or a ratio 0-255 (got {rate!r})") from None
    if not 0 <= n <= 255:
        raise FightsRefused("the rate is 0-255")
    return n, ("never" if n == 0 else f"about {math.sqrt(n / 16):.2g} times as often as usual (ratio {n})")


def plan(mod_folder: str, at, *, like=None, scenes=None, rate="normal", name: str | None = None, disc: int = 1,
         game=None, grounds: dict | None = None) -> dict:
    """What :func:`put` would write for fights on the land at ``at``: ``like`` = an area (``N``) or ``N:T`` (an
    area's fights on topograph T; default T = the land's own ground) to copy a stock region's, or ``scenes`` = 1-4
    battle scene ids of your own. Returns ``{"land", "name", "scenes", "pattern", "rate", "line", "words", ...}``."""
    if (like is None) == (not scenes):
        raise FightsRefused("name the fights: --like AREA (a region's own) or --scenes A,B,.. (your own), one of them")
    the_land = land(mod_folder, at, disc=disc, game=game, grounds=grounds)
    ratio, rate_words = rate_value(rate)
    pattern, source, friendly = None, None, None
    if like is not None:
        area, _, topo = str(like).partition(":")
        try:
            area_i, topo_i = int(area), int(topo) if topo else the_land["ground"]
        except ValueError:
            raise FightsRefused(f"--like is an area 0-63, or AREA:TOPOGRAPH (got {like!r})") from None
        if not 0 <= area_i <= 63:
            raise FightsRefused("--like takes an area 0-63 (the debug menu's 'area' where those fights are)")
        s = stock_set_for(area_i, topo_i, game, disc=1 if disc == 9 else disc)
        scenes, pattern, friendly = s["scenes"], s["pattern"], s["friendly"]
        source = f"like the {s['ground']} of {s['place']} (area {area_i}, zone {s['zone']}, topograph {s['topograph']})"
    else:
        scenes = [int(s) for s in scenes]
        unknown = [s for s in scenes if s not in known_scenes(game)]
        if unknown:
            raise FightsRefused(f"battle scene{'s' if len(unknown) > 1 else ''} {', '.join(map(str, unknown))}: not one "
                                f"the game or a loaded folder knows (`ff9mapkit battle-list --scenes`)")
        source = "your own pick"
    the_name = name or the_land["name"]
    line = fight_line(the_name, the_land["cells"], scenes, pattern=pattern, topographs=the_land["topographs"],
                      rate=ratio, world="blank" if disc == 9 else "main")
    who = []
    for s in scenes:
        w = monsters(s, game)
        if w not in who:
            who.append(w)
    words = [f"the land at world ({the_land['at'][0]:.0f}, {the_land['at'][1]:.0f}): {len(the_land['cells'])} cells "
             f"of {ground_words(the_land['topographs'])}",
             f"fights {source}: {'; '.join(who)}"]
    if friendly:
        words.append(f"the region's Friendly Monster ({monsters(friendly, game)}) is left out: it belongs to its "
                     f"sidequest")
    words.append(f"how often: {rate_words}")
    return {"land": the_land, "name": the_name, "scenes": list(scenes), "pattern": pattern, "rate": ratio,
            "line": line, "words": words, "source": source, "friendly": friendly}


# ------------------------------------------------------------------------------------------------ the file
def path_for(mod_folder: str, game=None) -> Path:
    return config.find_mod_root(config.find_game_path(game), mod_folder) / ENCOUNTERS_REL


def read_lines(path: Path) -> list:
    return path.read_text(encoding="utf-8").splitlines() if path.is_file() else []


def parse(lines) -> dict:
    """``{name: {"line", "cells", "scenes", "pattern", "topographs", "rate", "world", "clear"}}`` for every
    ``Encounter`` line, the last for a name winning, as the engine reads one file."""
    out = {}
    for line in lines:
        m = _LINE.match(line.strip())
        if not m:
            continue
        name, rest = m.group(1), m.group(2)
        toks = {k: v.strip() for k, v in _TOKEN.findall(rest)}

        def ints(key):
            try:
                return [int(p) for p in toks[key].split(",") if p.strip()]
            except (KeyError, ValueError):
                return None
        try:
            cells = parse_cells(toks["Cells"]) if "Cells" in toks else set()
        except ValueError:
            cells = set()
        out[name] = {"line": line, "cells": cells, "scenes": ints("Scenes") or [],
                     "pattern": (ints("Pattern") or [None])[0], "topographs": ints("Topographs"),
                     "rate": (ints("Rate") or [None])[0], "world": toks.get("World", "main"),
                     "clear": rest.strip().startswith("Clear")}
    return out


def sets(mod_folder: str, game=None) -> dict:
    """The fight sets ``mod_folder``'s own Encounters.txt defines (``{}`` without one)."""
    try:
        return parse(read_lines(path_for(mod_folder, game)))
    except config.ConfigError:
        return {}


def set_at(mod_folder: str, at, *, game=None, world: str = "main") -> str | None:
    """The name of the set whose land holds world point ``at``, or None."""
    c = cell_of(float(at[0]), float(at[1]))
    for name, s in sets(mod_folder, game).items():
        if not s["clear"] and s["world"] == world and c in s["cells"]:
            return name
    return None


def _write(path: Path, lines, *, dry_run: bool) -> str:
    from ..fsutil import atomic_write_text
    if not any(_LINE.match(ln.strip()) for ln in lines):
        if path.is_file():
            if not dry_run:
                path.unlink()
            return "deleted"
        return "none"
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(path, "\n".join(lines) + "\n", newline="\n")
    return "written"


def put(mod_folder: str, the_plan: dict, *, game=None, dry_run: bool = False) -> dict:
    """Write the plan's line into ``mod_folder``'s Encounters.txt, in place of any line for the same name; a line of
    another name whose land overlaps it is refused (one land, one set). Returns ``{"path", "line", "replaced",
    "done"}``."""
    path = path_for(mod_folder, game)
    lines = read_lines(path)
    mine = set(map(tuple, the_plan["land"]["cells"]))
    world = "blank" if "[World=blank]" in the_plan["line"] else "main"
    for other, s in parse(lines).items():
        if other != the_plan["name"] and not s["clear"] and s["world"] == world and s["cells"] & mine:
            raise FightsRefused(f"set '{other}' already holds {len(s['cells'] & mine)} of this land's cells: take it "
                                f"out first (world-fights --remove --name {other})")
    out, replaced, placed = [], None, False
    for ln in lines:
        m = _LINE.match(ln.strip())
        if m and m.group(1) == the_plan["name"]:
            if not placed:
                out.append(the_plan["line"])
                placed = True
            replaced = ln if replaced is None else replaced
            continue
        out.append(ln)
    if not placed:
        if not out:
            out.append(HEADER)
        out.append(the_plan["line"])
    done = _write(path, out, dry_run=dry_run) if out != lines else "unchanged"
    return {"path": str(path), "line": the_plan["line"], "replaced": replaced, "done": done}


def drop(mod_folder: str, name: str, *, game=None, dry_run: bool = False) -> dict:
    """Take set ``name``'s line(s) out of ``mod_folder``'s Encounters.txt; a file left with none is deleted."""
    path = path_for(mod_folder, game)
    lines = read_lines(path)
    out, removed = [], []
    for ln in lines:
        m = _LINE.match(ln.strip())
        if m and m.group(1) == name:
            removed.append(ln)
            continue
        out.append(ln)
    done = _write(path, out, dry_run=dry_run) if removed else "none"
    return {"path": str(path), "removed": removed, "done": done}


def scene_choices(game=None, *, disc: int = 1) -> list:
    """Every battle the "pick the fights" list offers: each scene the game's own world map fights (with its monsters
    and the places that fight it), then each battle a loaded folder registers (``BattleScene`` in its
    DictionaryPatch). ``[{"scene", "monsters", "where"}]``."""
    seen: dict = {}
    for s in stock_sets(game, disc=disc):
        for sc in s["scenes"]:
            seen.setdefault(sc, [])
            if s["place"] not in seen[sc]:
                seen[sc].append(s["place"])
    out = [{"scene": sc, "monsters": monsters(sc, game), "where": " / ".join(places[:2])}
           for sc, places in seen.items()]
    out.sort(key=lambda r: (r["monsters"].lower(), r["scene"]))
    own = sorted(known_scenes(game) - set(seen) - _stock_ids())
    for sc in own:
        out.append({"scene": sc, "monsters": monsters(sc, game), "where": "a battle of your own"})
    return out


def _stock_ids() -> set:
    from .._scenedb import SCENES
    return set(int(v) for v in SCENES.values())
