"""Dots on the world map for a mod's own places: the ``MapLocations.txt`` that engine patch s175 reads.

The full map (Select on the world map) draws a dot for each place the party has found, from a hard-coded table of
64 locations. Slots 49-53 and 59-63 have no coordinates in it, and there is no slot past 63, so a custom place could
never have a dot. Memoria-patch s175 (``memoria-patches/s175-world-map-custom-dots.patch``) reads
``<mod>/StreamingAssets/Data/World/MapLocations.txt`` on every world load, from every folder the game loads, lowest
priority first, so a higher folder's line for an id wins::

    Location <id> [Position=x,z] [Map1=vx,vy] [Map0=vx,vy] [Condition=<NCalc>]     id 0-254
    Location <id> Clear                                                            drop a lower folder's line

* ``Position`` -- the place in world units, also where the airship's auto-pilot flies when the dot is picked.
* ``Map1`` -- its dot on the full world map, in the stock table's pixels: exactly ``x * 240/1536`` and
  ``-z * 200/1280`` (:func:`full_map_pixel`; every stock dot sits within a few pixels of it, median 0.3). The
  engine works this out itself when the line leaves it out.
* ``Map0`` -- its dot on the disc-1 Mist chart, the map shown below scenario 5990. That chart covers only the Mist
  continent (``x`` 645-1536, ``-z`` 429-1280) and its stock dots are hand placed: :func:`mist_chart_pixel` is the
  least-squares fit to them (``studies/overworld-editor/c39_navifit.py``; median error under a pixel, worst ~10).
  No ``Map0``, no dot on that chart.
* ``Condition`` -- when the dot shows, read each time the map opens. Without one, ids 0-63 show once the game's
  own discovery bit ``736 + id`` is set, and ids 64 and up always show.

THE ID IS THE NAMEPLATE CASE MINUS ONE. The full map labels location ``id`` with the world name table's entry
``id + 1``, the very slot a landmark's nameplate case reads, so a landmark on case ``c`` takes dot ``c - 1`` and its
dot is labelled with its own name. Its "visited" bit is the same save bit too: for cases 1-64 the nameplate's
explored bit IS the dot's discovery bit, and for the kit's extended cases (65-155) :func:`condition_for_case` names
the kit's own explored word. So a landmark's dot appears the first time the party enters it, as a stock town's does.

Lines this module did not write are kept as they are.
"""
from __future__ import annotations

import re
from pathlib import Path

from .. import config

MAP_LOCATIONS_REL = "StreamingAssets/Data/World/MapLocations.txt"
ENGINE_PATCH = "s175"
STOCK_COUNT = 64
MAX_ID = 254
WORLD_W, WORLD_H = 1536.0, 1280.0
FULL_MAP_SCALE = (240.0 / WORLD_W, 200.0 / WORLD_H)
#: the disc-1 Mist chart's window, as the engine maps the party's arrow onto it (``ff9.w_naviGetPos``, map 0)
MIST_WINDOW = (645.12, 428.8)                       # x from 645.12 to 1536, -z from 428.8 to 1280
#: least squares over the 26 stock Mist-chart dots against their places (c39_navifit.py): v = a * w + b
MIST_FIT = ((0.27332, -177.724), (0.27168, -135.264))
ALWAYS = "1 == 1"
SHOW_MODES = ("visited", "always", "off")
HEADER = ("# Dots on the world map (Dream World IX, engine patch s175). Each line: Location <id> [Position=x,z] "
          "[Map1=vx,vy] [Map0=vx,vy] [Condition=...]\n")
_LINE = re.compile(r"^Location\s+(\d+)\b(.*)$")
_TOKEN = re.compile(r"\[(\w+)=([^\]]*)\]")


class MapDotRefused(ValueError):
    """A dot that cannot be written as asked; the message says why."""


def full_map_pixel(x: float, z: float) -> tuple:
    """The full world map's dot pixel for world point ``(x, z)``, as the engine's default works it out."""
    return round(float(x) * FULL_MAP_SCALE[0]), round(-float(z) * FULL_MAP_SCALE[1])


def mist_chart_pixel(x: float, z: float):
    """The disc-1 Mist chart's dot pixel for ``(x, z)``, or None outside the chart's window (no dot there)."""
    x, z = float(x), float(z)
    if not (MIST_WINDOW[0] <= x < WORLD_W and MIST_WINDOW[1] <= -z < WORLD_H):
        return None
    (ax, bx), (ay, by) = MIST_FIT
    return round(ax * x + bx), round(ay * -z + by)


def discovery_bit(loc_id: int) -> int:
    """The game's own discovery bit for a stock-range location (0-63): ``736 + id``."""
    if not 0 <= int(loc_id) < STOCK_COUNT:
        raise ValueError(f"location {loc_id} has no stock discovery bit (0-{STOCK_COUNT - 1} do)")
    return 736 + int(loc_id)


def bit_condition(bit: int) -> str:
    """The NCalc condition that holds while ``gEventGlobal`` bit ``bit`` is set (the spelling the world's
    Environment.txt conditions use)."""
    bit = int(bit)
    return f"(GetEventGlobalByte({bit >> 3}) & {1 << (bit & 7)}) != 0"


def condition_for_case(case: int) -> str:
    """The condition under which a landmark on nameplate ``case`` counts as visited: the bit its plate reads to show
    its name instead of "?" (``entrance.explored_word_bit``), which the trigger sets on the first entry."""
    from .entrance import explored_word_bit
    word, bit = explored_word_bit(int(case))
    return bit_condition(word * 8 + bit)


def dot_line(loc_id: int, x: float, z: float, *, condition: str | None = None) -> str:
    """One ``Location`` line: the full-map pixel always, the Mist chart's where the point is on it."""
    loc_id = int(loc_id)
    if not 0 <= loc_id <= MAX_ID:
        raise MapDotRefused(f"location {loc_id} is outside 0-{MAX_ID}")
    x, z = float(x), float(z)
    if not (0.0 <= x < WORLD_W and -WORLD_H < z <= 0.0):
        raise MapDotRefused(f"({x:g}, {z:g}) is off the world (x 0 to 1536, z 0 to -1280)")
    vx, vy = full_map_pixel(x, z)
    parts = [f"Location {loc_id}", f"[Position={x:.2f},{z:.2f}]", f"[Map1={vx},{vy}]"]
    mist = mist_chart_pixel(x, z)
    if mist is not None:
        parts.append(f"[Map0={mist[0]},{mist[1]}]")
    if condition:
        if "]" in condition or "\n" in condition:
            raise MapDotRefused("a condition cannot hold ']' or a line break (the engine reads up to the first ']')")
        parts.append(f"[Condition={condition}]")
    return " ".join(parts)


def landmark_dot(case: int, at, *, show: str = "visited") -> dict | None:
    """The dot for a named landmark on nameplate ``case`` at world point ``at``: ``{"id", "line", "full", "mist",
    "show"}``, or None when ``show`` is "off"."""
    if show not in SHOW_MODES:
        raise MapDotRefused(f"show must be one of {', '.join(SHOW_MODES)} (got {show!r})")
    if show == "off":
        return None
    loc_id = int(case) - 1
    x, z = float(at[0]), float(at[1])
    cond = ALWAYS if show == "always" else condition_for_case(case)
    return {"id": loc_id, "line": dot_line(loc_id, x, z, condition=cond), "full": full_map_pixel(x, z),
            "mist": mist_chart_pixel(x, z), "show": show}


def describe(dot: dict) -> str:
    """The dot in words, for a plan."""
    mist = "and on the disc-1 Mist chart" if dot["mist"] is not None else "(not on the disc-1 Mist chart, which " \
        "does not reach this far)"
    when = "always" if dot["show"] == "always" else "once the party has entered it"
    return (f"a dot on the world map's full map, labelled with its name (location {dot['id']}), {mist}; shown "
            f"{when}. Needs the Dream World IX engine (patch {ENGINE_PATCH}); without it the dot file is ignored")


# ---------------------------------------------------------------- the file
def path_for(mod_folder: str, game=None) -> Path:
    return config.find_mod_root(config.find_game_path(game), mod_folder) / MAP_LOCATIONS_REL


def read_lines(path: Path) -> list:
    return path.read_text(encoding="utf-8").splitlines() if path.is_file() else []


def parse(lines) -> dict:
    """``{id: {"line", "position", "map1", "map0", "condition", "clear"}}`` for every ``Location`` line, the last
    line for an id winning, as the engine reads one file."""
    out = {}
    for line in lines:
        m = _LINE.match(line.strip())
        if not m:
            continue
        loc_id, rest = int(m.group(1)), m.group(2)
        toks = {k: v.strip() for k, v in _TOKEN.findall(rest)}

        def pair(key, cast):
            try:
                a, b = (cast(p.strip()) for p in toks[key].split(","))
                return a, b
            except (KeyError, ValueError):
                return None
        out[loc_id] = {"line": line, "position": pair("Position", float), "map1": pair("Map1", int),
                       "map0": pair("Map0", int), "condition": toks.get("Condition"),
                       "clear": rest.strip().startswith("Clear")}
    return out


def dots(mod_folder: str, game=None) -> dict:
    """The dots ``mod_folder``'s own MapLocations.txt defines (``{}`` without one)."""
    try:
        return parse(read_lines(path_for(mod_folder, game)))
    except config.ConfigError:
        return {}


def _write(path: Path, lines, *, dry_run: bool) -> str:
    """Write ``lines`` (or delete the file when no ``Location`` line is left). Returns what happened."""
    from ..fsutil import atomic_write_text
    keep = [ln for ln in lines]
    if not any(_LINE.match(ln.strip()) for ln in keep):
        if path.is_file():
            if not dry_run:
                path.unlink()
            return "deleted"
        return "none"
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(path, "\n".join(keep) + "\n", newline="\n")
    return "written"


def put(mod_folder: str, dot: dict, *, game=None, dry_run: bool = False) -> dict:
    """Write ``dot``'s line into ``mod_folder``'s MapLocations.txt, in place of any line for the same id (other lines
    are kept). Returns ``{"path", "line", "replaced", "done"}``."""
    path = path_for(mod_folder, game)
    lines = read_lines(path)
    out, replaced, placed = [], None, False
    for ln in lines:
        m = _LINE.match(ln.strip())
        if m and int(m.group(1)) == dot["id"]:
            if not placed:
                out.append(dot["line"])
                placed = True
            replaced = ln if replaced is None else replaced
            continue
        out.append(ln)
    if not placed:
        if not out:
            out.append(HEADER.rstrip("\n"))
        out.append(dot["line"])
    done = _write(path, out, dry_run=dry_run) if out != lines else "unchanged"
    return {"path": str(path), "line": dot["line"], "replaced": replaced, "done": done}


def drop(mod_folder: str, loc_id: int, *, game=None, dry_run: bool = False) -> dict:
    """Take location ``loc_id``'s line(s) out of ``mod_folder``'s MapLocations.txt; a file left with no ``Location``
    line is deleted. Returns ``{"path", "removed", "done"}``."""
    path = path_for(mod_folder, game)
    lines = read_lines(path)
    out, removed = [], []
    for ln in lines:
        m = _LINE.match(ln.strip())
        if m and int(m.group(1)) == int(loc_id):
            removed.append(ln)
            continue
        out.append(ln)
    done = _write(path, out, dry_run=dry_run) if removed else "none"
    return {"path": str(path), "removed": removed, "done": done}
