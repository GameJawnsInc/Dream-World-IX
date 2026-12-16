"""How each vehicle handles on the world map: the ``TransportControls.csv`` the game reads (rung C43).

Stock Memoria replaces the world map's whole vehicle table (``ff9.w_moveCHRControl``) from
``StreamingAssets/Data/World/TransportControls.csv`` -- the first folder of the stack that has one, else the copy
Memoria installs in the game's own ``StreamingAssets`` -- at EVERY world-map load
(``WMScriptDirector.HonoAwake`` -> ``WorldConfiguration.PatchWorldCHRControl``). No engine patch, no relaunch: the
next world load picks a change up. One row per travel mode (``gEventGlobal[190]``): 0 on foot, 1-5 the chocobos on
the ground, 6 the gold chocobo flying, 7 the Blue Narciss, 8 the Hilda Garde III, 9 the Invincible; rows 10 and 11
are the game's cut rows and are kept as they are.

What this module edits, and the engine code that reads it (``Global/ff9/ff9.cs``):

* **speed** (``speed_move``) -- every vehicle. On foot and chocobo a step is ``speed / 256`` units a frame at full
  stick; the boat and the flyers settle at ``speed * 127 / 4 / 256 / 32``. The step is checked at its END only
  (``w_movementRoundCheck``), so a long step can land beyond a thin wall. :data:`SPEED_TOP` is the fastest each way
  of moving is allowed: what the game's own vehicles prove (a chocobo's 200 on the ground; an airship's 500 in the
  air) and what the harness measured (the boat).
* **turning** (``speed_rotation``) -- the boat and the flyers only: on foot and on a chocobo the party turns toward
  the stick at a fixed rate and the value is never read.
* **climb** (``speed_updown``) -- the flyers only.
* **random battles** (``encount``) -- may be switched off for any vehicle; switched ON only for one that moves on
  the ground (on foot, a chocobo): what the game does with a random battle at sea or in the air has not been
  measured.
* **ground** (``limit`` + ``flg_gake``) -- where it may go, as a stock vehicle's own set (:data:`GROUNDS`): on foot or
  on a chocobo it may take a set that holds its own, never lose ground it has (a party standing where its new set
  forbids could not move at all). The boat's and the flyers' sets are kept.
* **music** (``music``) -- one of the world's eight songs (``ff9.w_musicSet``). Not for walking or the Invincible:
  the engine sets those two rows' music itself at every world load (``ff9.cs``, by disc).

Everything else in a row is written back as it was read.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

REL = Path("StreamingAssets") / "Data" / "World" / "TransportControls.csv"
COLUMNS = ("type", "flg_gake", "speed_move", "speed_rotation", "speed_updown", "speed_roll", "speed_rollback",
           "flg_fly", "flg_upcam", "fetchdist", "music", "se", "encount", "radius", "camrot", "type_cam", "pad2",
           "limit0", "limit1")
#: each column's engine type (``ff9.s_moveCHRControl.ParseEntry``): (lowest, highest)
_RANGES = {"Byte": (0, 255), "SByte": (-128, 127), "Int16": (-32768, 32767), "UInt16": (0, 65535),
           "UInt32": (0, 2 ** 32 - 1), "Boolean": (0, 1)}
KINDS = ("Byte", "Byte", "Int16", "Byte", "Byte", "SByte", "SByte", "Boolean", "Boolean", "Byte", "Byte", "Byte",
         "Boolean", "Int16", "Boolean", "Byte", "UInt16", "UInt32", "UInt32")
MIN_ROWS = 12                      # PatchWorldCHRControl refuses fewer
KIT_MARK = "# Dream World IX: vehicle handling (world-handling)."

#: (mode, key, words) for the ten rows a vehicle rides
VEHICLES = ((0, "walking", "the party on foot"), (1, "yellow", "the yellow chocobo"), (2, "light-blue", "the light blue chocobo"),
            (3, "red", "the red chocobo"), (4, "deep-blue", "the deep blue chocobo"), (5, "gold", "the gold chocobo"),
            (6, "gold-flying", "the gold chocobo, flying"), (7, "boat", "the Blue Narciss"),
            (8, "hilda-garde", "the Hilda Garde III"), (9, "invincible", "the Invincible"))
ALIASES = {"foot": 0, "on-foot": 0, "walk": 0, "party": 0, "yellow-chocobo": 1, "light-blue-chocobo": 2,
           "red-chocobo": 3, "deep-blue-chocobo": 4, "gold-chocobo": 5, "gold-chocobo-flying": 6, "flying": 6,
           "narciss": 7, "blue-narciss": 7, "ship": 7, "hilda": 8, "hilda-garde-iii": 8, "airship": 8}
#: how each movement type moves (the input handler ``w_movementBasicOperation`` dispatches on)
MOVES = {0: "on the ground", 1: "flying", 2: "sailing"}
#: the fastest speed each way of moving may be given: the game's own fastest on the ground (the chocobos) and in
#: the air (the airships), and the boat's as the harness measured it (studies/overworld-editor/C43.md)
SPEED_TOP = {0: 200, 1: 500, 2: 480}
SPEED_WHY = {0: "the chocobos' own speed, the fastest the game moves anything on the ground: faster steps start to "
                "cross the thin cliff faces between high and low ground",
             1: "the airships' own speed, the fastest the game flies",
             2: "twice the Blue Narciss's own speed, measured in game"}
#: the ground sets a vehicle may be given: a stock vehicle's own (its limit pair and its land/water step rule)
GROUNDS = (("walking", 0, "on land: plains, forest, desert, roads and beaches"),
           ("light-blue", 2, "on land, rivers and shallow water"),
           ("red", 3, "on land, rivers, shallow water and mountains"),
           ("deep-blue", 4, "on land, rivers, mountains and the open sea"),
           ("boat", 7, "on the sea: shore, shallows and deep water"),
           ("airship", 8, "everywhere an airship flies"))
#: the world's eight songs, by the index a row's ``music`` names (``ff9.w_musicSet``); index 0 follows the story
#: (the engine swaps it for another song in some scenes and on disc 4)
SONGS = ("the world theme (it follows the story)", "Ukulele de Chocobo", "Aboard the Hilda Garde",
         "Another Nightmare", "Kuja's Theme", "Desert Palace", "Faerie Battle", "Steiner's Delusion")
SONG_KEYS = ("world", "chocobo", "hilda-garde", "another-nightmare", "kuja", "desert-palace", "faerie-battle",
             "steiner")
MUSIC_SET_BY_ENGINE = frozenset({0, 9})
EDITS = ("speed", "turn", "climb", "battles", "ground", "music")


class HandlingRefused(ValueError):
    """A handling edit the laws refuse, in words."""


@dataclass
class Row:
    values: list
    name: str = ""

    def get(self, col: str) -> int:
        return self.values[COLUMNS.index(col)]

    def set(self, col: str, v: int) -> None:
        self.values[COLUMNS.index(col)] = int(v)

    @property
    def type(self) -> int:
        return self.values[0]

    @property
    def limit(self) -> tuple:
        return (self.get("limit0"), self.get("limit1"))


@dataclass
class Table:
    rows: list
    header: list = field(default_factory=list)       # the leading comment lines
    path: Path | None = None


# ---------------------------------------------------------------------------------------------------- the file


def parse(text: str, *, path=None) -> Table:
    """A TransportControls.csv as Memoria's reader takes it: ``;``-separated, ``#`` lines skipped, a ``#`` column
    ends the row (its text kept as the row's name), booleans and numbers in decimal."""
    rows, header = [], []
    for ln in text.splitlines():
        s = ln.strip()
        if not s:
            continue
        if s.startswith("#"):
            if not rows:
                header.append(ln.rstrip())
            continue
        cells, name = [], ""
        for c in s.split(";"):
            c = c.strip()
            if c.startswith("#"):
                name = c.lstrip("#").strip()
                break
            cells.append(c)
        while cells and cells[-1] == "":
            cells.pop()
        if len(cells) < len(COLUMNS):
            raise HandlingRefused(f"{path or 'the table'}: row {len(rows)} has {len(cells)} columns, not "
                                  f"{len(COLUMNS)}")
        vals = []
        for col, kind, c in zip(COLUMNS, KINDS, cells):
            try:
                v = int(c)
            except ValueError:
                raise HandlingRefused(f"{path or 'the table'}: row {len(rows)}'s {col} is {c!r}, not a number "
                                      f"(the game reads decimal only)") from None
            lo, hi = _RANGES[kind]
            if not lo <= v <= hi:
                raise HandlingRefused(f"{path or 'the table'}: row {len(rows)}'s {col} is {v}, outside {kind}")
            vals.append(v)
        rows.append(Row(vals, name))
    return Table(rows, header, Path(path) if path else None)


def _text(path: Path) -> str:
    from .gamecam import csv_text
    return csv_text(path)


def read(path) -> Table:
    return parse(_text(Path(path)), path=path)


def format_table(t: Table, *, edited: dict | None = None) -> str:
    """The table as the file the game reads: the kit's mark and what it changed, the column header, then one row
    a line, each named after a ``#`` as stock names them."""
    out = [KIT_MARK]
    for mode, words in sorted((edited or {}).items()):
        out.append(f"#   {words}")
    out += [h for h in t.header if h.strip() and h.strip() != KIT_MARK and not h.startswith("#   ")]
    for r in t.rows:
        out.append(";".join(str(v) for v in r.values) + ";" + (f"# {r.name}" if r.name else ""))
    return "\r\n".join(out) + "\r\n"


def base_path(game=None) -> Path:
    """The table Memoria installs in the game's own StreamingAssets: the stock rows every edit is measured against."""
    from .. import config
    return Path(config.find_game_path(game)) / REL


def stock(game=None) -> Table:
    p = base_path(game)
    if not p.is_file():
        raise HandlingRefused(f"the game's own vehicle table is missing ({p}): Memoria installs it; re-run the "
                              f"Memoria patcher")
    t = read(p)
    if len(t.rows) < MIN_ROWS:
        raise HandlingRefused(f"the game's own vehicle table has {len(t.rows)} rows, not {MIN_ROWS}")
    return t


def folder_path(mod_folder: str, game=None) -> Path:
    from .. import config
    return config.find_mod_root(config.find_game_path(game), mod_folder) / REL


def stack(game=None) -> list:
    """The folder roots the game loads, highest priority first (Memoria.ini FolderNames)."""
    from .render import game_stack
    from .. import config
    return [Path(r) for r in (game_stack(config.find_game_path(game)) or ())]


def standing(mod_folder: str, game=None) -> dict:
    """Which table the game reads and where ``mod_folder`` stands: ``{"reads": path the game reads, "mine": path,
    "above": [higher folders with their own table], "below": the table under mine (what mine replaces)}``."""
    from .. import config
    mine = folder_path(mod_folder, game)
    root = mine.parents[3]
    roots = stack(game)
    try:
        at = [r.resolve() for r in roots].index(root.resolve())
    except ValueError:
        at = None
    above = [r / REL for r in (roots[:at] if at is not None else []) if (r / REL).is_file()]
    below_roots = roots[at + 1:] if at is not None else roots
    below = next((r / REL for r in below_roots if (r / REL).is_file()), None) or base_path(game)
    reads = next((r / REL for r in roots if (r / REL).is_file()), None) or base_path(game)
    return {"reads": reads, "mine": mine, "above": above, "below": below, "loaded": at is not None,
            "game": config.find_game_path(game)}


# --------------------------------------------------------------------------------------------------- the words


def vehicle(key) -> int:
    """A travel mode from a name (``boat``, ``walking``, ``hilda-garde``...) or a number 0-9."""
    s = str(key).strip().lower().replace(" ", "-").replace("_", "-")
    if s.isdigit() and int(s) in range(10):
        return int(s)
    for mode, k, _ in VEHICLES:
        if s == k:
            return mode
    if s in ALIASES:
        return ALIASES[s]
    raise HandlingRefused(f"no vehicle {key!r}: one of {', '.join(k for _, k, _ in VEHICLES)} (or 0-9)")


def vehicle_words(mode: int) -> str:
    return VEHICLES[mode][2]


def ground_of(row: Row, base: Table) -> str | None:
    """The key of the stock ground set a row's ``limit`` and land/water rule are, or None (a set of its own)."""
    for key, src, _ in GROUNDS:
        b = base.rows[src]
        if row.limit == b.limit and row.get("flg_gake") == b.get("flg_gake"):
            return key
    return None


def ground_topographs(key: str, base: Table) -> frozenset:
    src = dict((k, s) for k, s, _ in GROUNDS)[key]
    l0, l1 = base.rows[src].limit
    return frozenset([t for t in range(32) if l1 >> t & 1] + [t + 32 for t in range(32) if l0 >> t & 1])


def grounds_for(mode: int, base: Table) -> list:
    """The ground sets ``mode`` may take: its own and every stock set that holds it (on foot and the ground chocobos);
    the boat and the flyers keep theirs."""
    own = ground_of(base.rows[mode], base)
    if base.rows[mode].type != 0:
        return [own] if own else []
    mine = ground_topographs(own, base) if own else frozenset()
    return [k for k, _, _ in GROUNDS if mine <= ground_topographs(k, base)]


def song(key) -> int:
    s = str(key).strip().lower().replace(" ", "-").replace("_", "-").replace("'", "")
    if s.isdigit() and int(s) < len(SONGS):
        return int(s)
    if s in SONG_KEYS:
        return SONG_KEYS.index(s)
    raise HandlingRefused(f"no song {key!r}: one of {', '.join(SONG_KEYS)} (or 0-{len(SONGS) - 1})")


def describe(row: Row, base_row: Row, base: Table, mode: int) -> dict:
    """A row in words and numbers: ``{"speed", "turn", "climb", "battles", "ground", "music", "changed": [...]}``."""
    t = row.type
    d = {"vehicle": VEHICLES[mode][1], "words": vehicle_words(mode), "moves": MOVES.get(t, "?"),
         "speed": row.get("speed_move"), "stock_speed": base_row.get("speed_move"),
         "turn": row.get("speed_rotation") if t in (1, 2) else None,
         "climb": row.get("speed_updown") if t == 1 else None,
         "battles": bool(row.get("encount")), "ground": ground_of(row, base),
         "music": row.get("music") if mode not in MUSIC_SET_BY_ENGINE else None}
    changed = [c for c, v in zip(COLUMNS, row.values) if v != base_row.values[COLUMNS.index(c)]]
    d["changed"] = changed
    return d


def say(d: dict) -> str:
    """One vehicle's handling as a sentence."""
    bits = [f"speed {d['speed']}" + ("" if d["speed"] == d["stock_speed"] else f" (the game's own: {d['stock_speed']})")]
    if d["turn"] is not None:
        bits.append(f"turns at {d['turn']}")
    if d["climb"] is not None:
        bits.append(f"climbs at {d['climb']}")
    bits.append("random battles" if d["battles"] else "no random battles")
    g = d["ground"]
    bits.append(f"goes {dict((k, w) for k, _, w in GROUNDS)[g]}" if g else "goes on ground of its own")
    if d["music"] is not None:
        bits.append(f"plays {SONGS[d['music']] if d['music'] < len(SONGS) else SONGS[0]}")
    return f"{d['words'][0].upper()}{d['words'][1:]}: " + ", ".join(bits)


# --------------------------------------------------------------------------------------------------- the edit


def apply_edit(row: Row, base: Table, mode: int, edit: dict) -> list:
    """Change ``row`` (a copy of ``mode``'s current row) by ``edit`` (``speed``/``turn``/``climb``/``battles``/
    ``ground``/``music``), refusing in words what the laws refuse. Returns what changed, in words."""
    unknown = sorted(set(edit) - set(EDITS))
    if unknown:
        raise HandlingRefused(f"unknown edit(s) {unknown}: one of {', '.join(EDITS)}")
    t, words, said = row.type, vehicle_words(mode), []
    if t not in MOVES:
        raise HandlingRefused(f"{words}'s row moves by type {t}, which the game has no controls for")
    if "speed" in edit:
        v = edit["speed"]
        try:
            if isinstance(v, str) and v.strip().endswith("%"):
                v = round(base.rows[mode].get("speed_move") * float(v.strip().rstrip("%")) / 100.0)
            v = int(v)
        except ValueError:
            raise HandlingRefused(f"a speed is a number, or a percent of the game's own like 150% (got {v!r})") from None
        top = SPEED_TOP[t]
        if v < 1:
            raise HandlingRefused(f"{words}'s speed must be at least 1 (0 cannot move)")
        if v > top:
            raise HandlingRefused(f"{words}'s speed {v} is past {top}, the fastest a vehicle {MOVES[t]} may go: "
                                  f"{SPEED_WHY[t]}")
        row.set("speed_move", v)
        said.append(f"speed {v}")
    if "turn" in edit:
        if t not in (1, 2):
            raise HandlingRefused(f"{words} turns toward the stick at the game's fixed rate: the table's turning is "
                                  f"read only for the boat and the flyers")
        try:
            v = int(edit["turn"])
        except (TypeError, ValueError):
            raise HandlingRefused(f"{words}'s turn is a number 1-255 (got {edit['turn']!r})") from None
        if not 1 <= v <= 255:
            raise HandlingRefused(f"{words}'s turning must be 1-255 (the game's own: {base.rows[mode].get('speed_rotation')})")
        row.set("speed_rotation", v)
        said.append(f"turns at {v}")
    if "climb" in edit:
        if t != 1:
            raise HandlingRefused(f"{words} does not fly: climbing is read only for the flyers")
        try:
            v = int(edit["climb"])
        except (TypeError, ValueError):
            raise HandlingRefused(f"{words}'s climb is a number 1-255 (got {edit['climb']!r})") from None
        if not 1 <= v <= 255:
            raise HandlingRefused(f"{words}'s climb must be 1-255 (the game's own: {base.rows[mode].get('speed_updown')})")
        row.set("speed_updown", v)
        said.append(f"climbs at {v}")
    if "battles" in edit:
        on = edit["battles"]
        on = on if isinstance(on, bool) else str(on).strip().lower() in ("1", "on", "yes", "true")
        if on and t != 0:
            raise HandlingRefused(f"random battles while {MOVES[t]} have not been measured: what the game does with "
                                  f"a world battle at sea or in the air is unknown, so {words} keeps them off")
        row.set("encount", 1 if on else 0)
        said.append("random battles" if on else "no random battles")
    if "ground" in edit:
        key = str(edit["ground"]).strip().lower()
        known = [k for k, _, _ in GROUNDS]
        if key not in known:
            raise HandlingRefused(f"no ground set {key!r}: one of {', '.join(known)}")
        ok = grounds_for(mode, base)
        if key not in ok:
            if t != 0:
                raise HandlingRefused(f"{words} keeps its own ground: only a vehicle on the ground may be given "
                                      f"another's")
            raise HandlingRefused(f"{words} may not lose ground it goes on today (a party standing where its new "
                                  f"ground forbids could not move at all): one of {', '.join(ok)}")
        src = base.rows[dict((k, s) for k, s, _ in GROUNDS)[key]]
        row.set("limit0", src.get("limit0"))
        row.set("limit1", src.get("limit1"))
        row.set("flg_gake", src.get("flg_gake"))
        said.append(f"goes {dict((k, w) for k, _, w in GROUNDS)[key]}")
    if "music" in edit:
        if mode in MUSIC_SET_BY_ENGINE:
            raise HandlingRefused(f"the game sets {words}'s music itself at every world load: a table cannot change "
                                  f"it")
        v = song(edit["music"])
        row.set("music", v)
        said.append(f"plays {SONGS[v]}")
    return said


def plan(mod_folder: str, *, game=None, edits: dict | None = None, reset=(), reset_all: bool = False) -> dict:
    """What a call would write: ``edits`` = ``{mode: {edit: value}}``, ``reset`` = modes back to the game's own.
    Returns ``{"standing", "table", "text", "said": {mode: [words]}, "rows": {mode: describe()}, "to_stock"}``."""
    st = standing(mod_folder, game)
    base = stock(game)
    if st["above"] and (edits or reset or reset_all):
        raise HandlingRefused(f"{st['above'][0].parents[3].name} loads before {Path(mod_folder).name} and has its own "
                              f"vehicle table ({st['above'][0]}): the game reads that one, so an edit here would "
                              f"change nothing. Edit that folder's table, or take it out first")
    mine = st["mine"]
    cur = read(mine) if mine.is_file() else read(st["below"])
    if len(cur.rows) < MIN_ROWS:
        raise HandlingRefused(f"{mine if mine.is_file() else st['below']} has {len(cur.rows)} rows: the game needs "
                              f"{MIN_ROWS}")
    for i in range(10):
        if cur.rows[i].type != base.rows[i].type:
            raise HandlingRefused(f"{cur.path}: {vehicle_words(i)}'s row moves by type {cur.rows[i].type}, not the "
                                  f"game's {base.rows[i].type}: the kit edits a table whose vehicles move as the "
                                  f"game's do")
    if reset_all:
        cur = Table([Row(list(r.values), r.name) for r in base.rows], list(base.header), cur.path)
    said = {}
    for mode in sorted(set(int(m) for m in reset)):
        cur.rows[mode] = Row(list(base.rows[mode].values), base.rows[mode].name)
        said[mode] = ["back to the game's own"]
    for mode, edit in sorted((edits or {}).items()):
        mode = int(mode)
        if mode not in range(10):
            raise HandlingRefused(f"vehicle {mode}: only 0-9 are vehicles a party rides")
        row = Row(list(cur.rows[mode].values), cur.rows[mode].name)
        said[mode] = apply_edit(row, base, mode, edit)
        cur.rows[mode] = row
    to_stock = [r.values for r in cur.rows] == [r.values for r in base.rows]
    rows = {i: describe(cur.rows[i], base.rows[i], base, i) for i in range(10)}
    edited = {i: say(rows[i]) for i in range(10) if rows[i]["changed"]}
    return {"standing": st, "table": cur, "text": format_table(cur, edited=edited), "said": said, "rows": rows,
            "to_stock": to_stock, "base": base}


def put(mod_folder: str, *, game=None, edits: dict | None = None, reset=(), reset_all: bool = False,
        dry_run: bool = False) -> dict:
    """Write :func:`plan`'s table into ``mod_folder`` (deleted when it is the game's own again). A table the kit did
    not write is kept beside it first (``.bak-<time>``). Returns the plan plus ``{"path", "done", "backup"}``."""
    p = plan(mod_folder, game=game, edits=edits, reset=reset, reset_all=reset_all)
    path = p["standing"]["mine"]
    had = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else None
    backup = None
    if p["to_stock"]:
        done = "deleted" if had is not None else "none"
        if had is not None and not dry_run:
            if not had.startswith(KIT_MARK):
                backup = path.with_name(path.name + time.strftime(".bak-%Y%m%d-%H%M%S"))
                path.replace(backup)
            else:
                path.unlink()
    elif had is not None and had.replace("\r\n", "\n") == p["text"].replace("\r\n", "\n"):
        done = "unchanged"
    else:
        done = "written"
        if not dry_run:
            from ..fsutil import atomic_write_text
            if had is not None and not had.startswith(KIT_MARK):
                backup = path.with_name(path.name + time.strftime(".bak-%Y%m%d-%H%M%S"))
                path.replace(backup)
            path.parent.mkdir(parents=True, exist_ok=True)
            atomic_write_text(path, p["text"], newline="")
    p.update({"path": str(path), "done": done, "backup": str(backup) if backup else None})
    return p


def current(mod_folder: str, *, game=None) -> dict:
    """The handling the game reads now (the first folder's table, else the game's own) and ``mod_folder``'s
    standing: ``{"standing", "rows": {mode: describe()}, "reads"}``."""
    st = standing(mod_folder, game)
    base = stock(game)
    t = read(st["reads"])
    rows = {i: describe(t.rows[i], base.rows[i], base, i) for i in range(10)}
    return {"standing": st, "rows": rows, "reads": str(st["reads"]), "base": base, "table": t}
