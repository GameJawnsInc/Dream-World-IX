"""The overworld editor's document (rung C3): a ``world-fuse`` recipe.

Every edit the World tab makes into a draft is one recipe ROW, the ``[[forest]]`` / ``[[mountain]]`` table that
``world-fuse`` composes with the same verb call (``fuse.compose_layout``'s relief runner). :func:`row_for` builds the
row from the very command the tool ran (parsed by the CLI's own parser, so the row cannot say anything the command
did not), the draft's history keeps the rows in the order they were made (``world.draft.history``), and
:func:`dumps` writes them as a TOML ``world-fuse`` reads back: each row carries ``step = N``, because TOML keeps one
array per table and would otherwise lose the order a forest and a mountain were placed in (``fuse.ordered_rows``).

THE ACCEPTANCE (C3): a recipe saved by the editor, composed through the CLI onto the folder the draft was made
from, writes the bytes the editor wrote (``tests/test_worldrecipe.py``).
"""
from __future__ import annotations

import math
import re
import tomllib

#: The tables the editor writes (the rest of a recipe it composes and lists, but does not edit).
EDITOR_TABLES = ("forest", "mountain", "hill", "sink", "morph", "beach", "island", "transplant", "river", "prefab",
                 "terrain", "building2", "entrance2")
#: The tables whose placed steps a card can open again, on the row's own handles (rungs C9, C12: every table the
#: editor writes); any step can be deleted.
EDITABLE_TABLES = ("forest", "mountain", "hill", "island", "transplant", "sink", "morph", "beach", "river", "prefab",
                   "terrain", "building2", "entrance2")

HEADER = ("# Dream World IX overworld recipe, written by the World tab.\n"
          "# Compose it onto a mod folder with:  ff9mapkit world-fuse <this file> --mod-folder <folder>\n")


def _changed_flags(argv, a, *, keep) -> list:
    """The arguments of a parsed editor command ``a`` that differ from the verb's defaults, beyond ``keep``: what a
    row of its table could not say back (``--game`` and the dispatch are never the row's)."""
    from .. import cli
    base = cli.build_parser().parse_args([str(argv[0])] + _required_stub(argv[0]))
    out = []
    for k, v in sorted(vars(a).items()):
        if k in keep or k in ("func", "game", "cmd", "command"):
            continue
        if v != getattr(base, k, None):
            out.append(k)
    return out


def _required_stub(verb) -> list:
    """The fewest arguments ``verb`` parses with (its defaults are read from that parse)."""
    if verb == "world-transplant":
        return ["--mod-folder", "-", "--cell", "0,0", "--donor", "0,0"]
    return []


def row_for(argv) -> dict:
    """The recipe row (``{"table": ..., key: value}``) for an editor command (``world-forest`` / ``world-mountain``
    argv, after ``python -m ff9mapkit``, without ``--dry-run``). Defaults are left out, as the command leaves them."""
    from .. import cli
    a = cli.build_parser().parse_args([str(v) for v in argv])
    verb = argv[0]
    if verb == "world-prefab":
        if not a.name or not a.cell or a.list or a.fingerprint or a.recipe_out or a.skip_mirror or a.save:
            raise ValueError("a [[prefab]] row is one placement: a name and --cell (no --list, --fingerprint, "
                             "--recipe-out, --skip-mirror, --save)")
        row = {"table": "prefab", "name": str(a.name), "cell": [int(v) for v in a.cell.split(",")]}
        if a.turn:
            row["turn"] = int(a.turn)                     # left out at 0, as the command leaves it
        return row
    if verb == "world-island":
        sketched = getattr(a, "sketch", None)
        if a.center is None and not sketched:
            raise ValueError("an [[island]] row is placed by --center, or drawn by --sketch")
        if a.seed is None:
            raise ValueError("an [[island]] row names its --seed (the mint derives one from the centre otherwise)")
        if (a.disc != 1 or a.target_disc is not None or a.skip_mirror or a.beach or a.relief or a.flat
                or a.skip_coastnav or a.area is not None or a.allow_overwrite or a.all_sea_target):
            raise ValueError("an [[island]] row is the plain disc-1 mint the World tab makes")
        if sketched:
            from . import sketch as SK
            if sketched.startswith("@"):
                raise ValueError("an [[island]] row holds its sketch's corners (not a file of them)")
            if a.radius != 24.0 or a.lobes != 1:
                raise ValueError("a sketched [[island]] row has no radius or lobes: its corners are its shape")
            row = {"table": "island", "sketch": [[x, z] for x, z in SK.parse(sketched)], "seed": float(a.seed)}
        else:
            row = {"table": "island", "center": [float(v) for v in a.center.split(",")], "seed": float(a.seed)}
        for key, val, dflt in (("radius", a.radius, 24.0), ("lobes", a.lobes, 1), ("height", a.height, 3.2),
                               ("ground", a.ground, "grass")):
            if val != dflt:
                row[key] = val
        if a.prefab_frame:
            row["prefab_frame"] = True
        if getattr(a, "coast_edit", None):
            # THE COAST EDITS (rung C38): a key no older row carries, so every row from before replays its own bytes
            from . import sketch as SK
            if a.prefab_frame:
                raise ValueError("an [[island]] row with coast edits has no prefab frame")
            row["coast_edits"] = [list(SK.parse_coast_edit(t)) for t in a.coast_edit]
        return row
    if verb == "world-river":
        if a.remove or a.at.strip().lower() == "auto" or a.donor != "cluster-c" or a.skip_mirror or a.area is not None \
                or not a.apron:
            raise ValueError("a [[river]] row is the plain cluster-c carry at a placement (no --remove, auto, "
                             "--skip-mirror, --area, --no-apron)")
        row = {"table": "river", "at": [float(v) for v in a.at.split(",")]}
        if a.move_from:
            row["move_from"] = [float(v) for v in a.move_from.split(",")]
        return row
    if verb == "world-sink":
        if a.at is None or a.list:
            raise ValueError("a [[sink]] row names its island: --at WX WZ")
        if a.disc != 1 or a.skip_mirror or a.fresh or a.allow_overwrite:
            raise ValueError("a [[sink]] row is the disc-1 sink with its own disc-4 step (no --disc, --skip-mirror, "
                             "--fresh, --allow-overwrite)")
        row = {"table": "sink", "at": [float(v) for v in a.at]}
        if a.cluster:
            row["cluster"] = True
        if a.allow_entrances:
            row["allow_entrances"] = True
        return row
    if verb == "world-transplant" and not a.in_place:
        from .coastedit import VERBS
        extra = [v for v in VERBS if getattr(a, v.replace("-", "_"), None)]
        multi = a.size.strip().lower() != "1x1"
        # the editor's two carries: one block with shift auto, or a multi-block unit (--size) with shift 0,0
        shift_ok = a.shift.strip().lower() == ("0,0" if multi else "auto")
        if (extra or not shift_ok or a.grow_cut or a.grow_cut_z or a.disc != 1 or a.target_disc is not None
                or a.skip_mirror or a.allow_mod_overwrite or getattr(a, "ground", None)):
            raise ValueError("a [[transplant]] row is one plain carry: a single block (shift auto) or a multi-block "
                             "unit (--size, shift 0,0), no morph or growth flags")
        row = {"table": "transplant", "cell": [int(v) for v in a.cell.split(",")],
               "donor": [int(v) for v in a.donor.split(",")]}
        if multi:
            row["size"] = [int(v) for v in a.size.lower().split("x")]
        if a.rot:
            row["rot"] = int(a.rot)
        return row
    if verb == "world-transplant" and getattr(a, "virgin_mint", None):
        # A NEW BEACH (rung C42): the row is the command's own specs, so world-fuse replays exactly the command
        extra = _changed_flags(argv, a, keep={"mod_folder", "cell", "donor", "in_place", "virgin_mint", "bank_lower",
                                              "graft_parts"})
        if not a.in_place or a.cell != a.donor or extra:
            raise ValueError("a [[beach]] row is one new beach in place (--in-place, --virgin-mint, an optional "
                             "--bank-lower and --graft-parts, --cell = --donor)"
                             + (f"; not {', '.join('--' + k.replace('_', '-') for k in extra)}" if extra else ""))
        row = {"table": "beach", "cell": [int(v) for v in a.cell.split(",")], "virgin_mint": str(a.virgin_mint)}
        if a.bank_lower:
            row["bank_lower"] = str(a.bank_lower)
        if a.graft_parts:
            row["graft_parts"] = True
        return row
    if verb == "world-transplant":
        from .coastedit import VERBS
        flags = [v for v in VERBS if getattr(a, v.replace("-", "_"), None)]
        if not a.in_place or len(flags) != 1 or a.cell != a.donor:
            raise ValueError("a [[morph]] row is one coast morph in place (--in-place, one verb, --cell = --donor)")
        if a.disc != 1 or a.skip_mirror or a.fresh:
            raise ValueError("a [[morph]] row is the disc-1 morph with its own disc-4 step (no --disc, "
                             "--skip-mirror, --fresh)")
        s0, s1, sd = getattr(a, flags[0].replace("-", "_")).split(":")
        row = {"table": "morph", "cell": [int(v) for v in a.cell.split(",")], "verb": flags[0],
               "window": [[float(v) for v in s0.split(",")], [float(v) for v in s1.split(",")]], "depth": float(sd)}
        if getattr(a, "allow_entrances", False):
            row["allow_entrances"] = True
        return row
    if verb == "world-forms":
        # THE STORY CARD'S BUILDING AND ENTRANCE (rung C29): one block's form-2 building or entrance, armed on `when`
        from .forms import check_condition
        if a.when is None or not (a.building2 or a.entrance2) or a.stack or a.arm or a.disarm or a.disc != 1:
            raise ValueError("a world-forms recipe row is the story card's: --building2 or --entrance2 on disc 1, "
                             "with --when (the block armed in the same call)")
        if a.building2:
            x, y, what = a.building2
            row = {"table": "building2", "cell": [int(x), int(y)], "building": str(what),
                   "when": check_condition(a.when)}
            if a.at:
                row["at"] = [float(v) for v in a.at]
            return row
        x, y, mode = a.entrance2
        return {"table": "entrance2", "cell": [int(x), int(y)], "mode": str(mode), "when": check_condition(a.when)}
    if verb == "world-terrain":
        if a.at is None or a.ridge:
            raise ValueError("a [[terrain]] row is one disc at a point (--at), not a ridge")
        if (a.disc != 1 or a.target_disc is not None or a.skip_mirror or a.fresh or a.allow_overwrite
                or a.allow_steep or a.allow_entrances or a.seam_taper is not None):
            raise ValueError("a [[terrain]] row is the plain disc-1 reshape with its own disc-4 step (no --disc, "
                             "--target-disc, --skip-mirror, --fresh, --allow-*, --seam-taper)")
        when = getattr(a, "when", None)
        if (a.form == 2) != (when is not None):
            raise ValueError("a [[terrain]] row edits the ground a cell shows always, or (form = 2 with when) the "
                             "ground it shows once the story reaches a condition: --form 2 and --when go together")
        row = {"table": "terrain", "at": [float(v) for v in a.at], "radius": float(a.radius)}
        if when is not None:
            from .forms import check_condition
            row.update(form=2, when=check_condition(when))
        if a.flatten:
            if a.height is None:
                raise ValueError("a [[terrain]] flatten row names its --height (left out, the verb takes the mean "
                                 "under the disc, which a replay on changed ground would move)")
            row.update(op="flatten", height=float(a.height))
        elif a.raise_h is not None:
            row.update(op="raise", amount=abs(float(a.raise_h)))
        else:
            row.update(op="lower", amount=abs(float(a.lower)))
        if a.falloff != "smooth":
            row["falloff"] = str(a.falloff)
        return row
    if verb == "world-hill":
        if a.near is not None or a.center is None:
            raise ValueError("a recipe row is an exact placement (--center)")
        if a.target_disc is not None or a.disc != 1:
            raise ValueError("a recipe row is a disc-1 edit")
        from .handles import handle
        row = {"table": "hill", "center": [float(v) for v in a.center.split(",")]}
        for key in ("height", "radius"):
            if getattr(a, key) != handle("hill", key).default:
                row[key] = float(getattr(a, key))
        return row
    if verb not in ("world-forest", "world-mountain"):
        raise ValueError(f"{verb} has no recipe row")
    if a.near is not None or a.center is None:
        raise ValueError("a recipe row is an exact placement (--center)")
    table = verb.removeprefix("world-")
    row = {"table": table, "center": [float(v) for v in a.center.split(",")], "donor": str(a.donor)}
    if a.rot is not None:
        row["rot"] = float(a.rot)
    if a.spread != 1.0:
        row["spread"] = float(a.spread)
    if a.reach != 96.0:
        row["reach"] = float(a.reach)
    if table == "mountain":
        if a.rock_height != 1.0:
            row["rock_height"] = float(a.rock_height)
        if a.ground != "grass":
            row["ground"] = str(a.ground)
        if a.max_apron_lift is not None or a.foot_course or a.gblend is not None:
            raise ValueError("--max-apron-lift / --foot-course / --gblend have no [[mountain]] row key")
        if a.prefab_frame:
            row["prefab_frame"] = True
    if a.target_disc is not None or a.disc != 1:
        raise ValueError("a recipe row is a disc-1 edit")
    return row


#: Each editor table's keys that :func:`row_for` leaves out at these values (the command leaves the default out)
_ROW_DEFAULTS = {"forest": {"spread": 1.0, "reach": 96.0, "rot": 0.0},
                 "mountain": {"spread": 1.0, "reach": 96.0, "rot": 0.0, "rock_height": 1.0, "ground": "grass",
                              "prefab_frame": False},
                 "island": {"radius": 24.0, "lobes": 1, "height": 3.2, "ground": "grass", "prefab_frame": False,
                            "coast_edits": []},
                 "sink": {"cluster": False, "allow_entrances": False},
                 "morph": {"allow_entrances": False},
                 "transplant": {"rot": 0, "size": [1, 1]},
                 "prefab": {"turn": 0},
                 "terrain": {"falloff": "smooth"}}
_ANGLE_KEY = {"forest": "rot", "mountain": "rot", "transplant": "rot"}


def canon(row: dict) -> dict:
    """``row`` as the editor writes it: an angle in [0, 360), a key at its default left out (:func:`row_for`'s own
    rule). Two rows that compose the same step are equal here, a hand-written ``rot = 0.0`` and the card's row without
    it among them: THE SAID-BACK LAW compares these (review of C12: the raw rows refused such a step, though the card
    writes the same bytes)."""
    table = row.get("table")
    out = dict(row)
    key = _ANGLE_KEY.get(table)
    if isinstance(out.get(key), (int, float)) and not isinstance(out.get(key), bool):
        out[key] = out[key] % 360
    defaults = dict(_ROW_DEFAULTS.get(table, {}))
    if table == "hill":
        from .handles import handle
        defaults = {k: handle("hill", k).default for k in ("height", "radius")}
    for k, v in defaults.items():
        if k in out and out[k] == v:
            del out[k]
    return out


def label(row: dict) -> str:
    """A row in words, for the history list and the Undo button: ``mountain uaho at 190, -1228``."""
    table = row.get("table", "?")
    name = row.get("donor")
    if table == "transplant":
        d, c = row.get("donor") or (0, 0), row.get("cell") or (0, 0)
        what = f"block ({d[0]}, {d[1]})" if not row.get("size") else             f"blocks ({d[0]}, {d[1]}) {row['size'][0]}x{row['size'][1]}"
        return f"carry {what} to ({c[0]}, {c[1]})" + (f", turned {row['rot']}" if row.get("rot") else "")
    edits = (row.get("coast_edits") or ()) if table == "island" else ()
    shaped = f", its coast shaped in {len(edits)} place{'s' if len(edits) != 1 else ''}" if edits else ""
    if table == "island" and row.get("sketch"):
        c = anchor(row) or (0, 0)
        return (f"island drawn with {len(row['sketch'])} corners, seed {_num(row.get('seed', 0))} at {_num(c[0])}, "
                f"{_num(c[1])}{shaped}")
    if table == "island":
        c = row.get("center") or (0, 0)
        return (f"island r{_num(row.get('radius', 24))} seed {_num(row.get('seed', 0))} at {_num(c[0])}, "
                f"{_num(c[1])}{shaped}")
    if table == "prefab":
        c = row.get("cell") or (0, 0)
        return (f"prefab {row.get('name', '?')} on block ({c[0]}, {c[1]})"
                + (f", turned {row['turn']}" if row.get("turn") else ""))
    if table == "morph":
        c = row.get("cell") or (0, 0)
        return f"{row.get('verb', 'morph')} {_num(row.get('depth', 0))} at block ({c[0]}, {c[1]})"
    if table == "beach":
        c = row.get("cell") or (0, 0)
        m = beach_mid(row)
        at = f" at {_num(m[0])}, {_num(m[1])}" if m else ""
        return f"new beach{at} on block ({c[0]}, {c[1]})" + (", grafted" if row.get("graft_parts") else "")
    if table == "hill":
        c = row.get("center") or (0, 0)
        return (f"hill h{_num(row.get('height', 4.2))} r{_num(row.get('radius', 18))} at {_num(c[0])}, "
                f"{_num(c[1])}")
    if table == "terrain":
        c = row.get("at") or (0, 0)
        op = row.get("op", "raise")
        what = f"level to y {_num(row.get('height', 0))}" if op == "flatten" else \
            f"{op} {_num(row.get('amount', 0))}"
        return f"{what} over r{_num(row.get('radius', 12))} at {_num(c[0])}, {_num(c[1])}"
    if table in ("building2", "entrance2"):
        from .forms import describe_condition
        c = row.get("cell") or (0, 0)
        once = describe_condition(row.get("when", "?"))
        if table == "entrance2":
            what = {"only": "open the entrance only", "off": "close the entrance"}.get(
                row.get("mode"), f"entrance {row.get('mode')}")
        else:
            b = str(row.get("building", "none"))
            from pathlib import PureWindowsPath
            what = {"none": "remove the building", "keep": "keep the building"}.get(
                b, f"a building from {PureWindowsPath(b).name}")
        return f"{what} on block ({c[0]}, {c[1]}) once {once}"
    if table == "river":
        at = row.get("at") or (0, 0)
        if row.get("move_from"):
            f = row["move_from"]
            return f"move the river from {_num(f[0])}, {_num(f[1])} to {_num(at[0])}, {_num(at[1])}"
        return f"river at {_num(at[0])}, {_num(at[1])}"
    if table == "sink":
        at = row.get("at") or (0, 0)
        return f"sink the island at {_num(at[0])}, {_num(at[1])}" + (" (and its cluster)" if row.get("cluster") else "")
    if table in ("forest", "mountain") and name is not None:
        from .donors import load_donors, spec_blocks
        from .handles import handle
        klass = handle(table, "donor").catalogue
        want = spec_blocks(str(name))
        for r in load_donors():
            if r.get("class") == klass and (want == spec_blocks(r["blocks"]) or want <= spec_blocks(r["blocks"])):
                name = r["name"]
                break
    where = row.get("center") or row.get("near") or row.get("at") or row.get("cell")
    at = f" at {_num(where[0])}, {_num(where[1])}" if where else ""
    return f"{table} {name}{at}" if name is not None else f"{table}{at}"


def _num(v) -> str:
    f = float(v)
    return str(int(f)) if f == int(f) else f"{f:g}"


#: TOML's basic-string escapes: a control character other than these is written ``\uXXXX`` (TOML refuses it raw)
_ESCAPES = {"\\": "\\\\", '"': '\\"', "\b": "\\b", "\t": "\\t", "\n": "\\n", "\f": "\\f", "\r": "\\r"}
_BARE_KEY = re.compile(r"[A-Za-z0-9_-]+")


def _string(s: str) -> str:
    """``s`` as a TOML basic string: a backslash and a quote escaped, and every control character -- a newline, a
    tab, DEL -- written as its escape. Written raw, a newline (a hand-written multi-line ``when``) made a row file
    world-fuse could not parse (GUI audit batch 9 review, W1)."""
    return '"' + "".join(_ESCAPES.get(ch) or (f"\\u{ord(ch):04X}" if ord(ch) < 0x20 or ord(ch) == 0x7F else ch)
                         for ch in s) + '"'


def _key(k) -> str:
    """``k`` as a recipe writes a key: bare where TOML allows it (every key the editor makes), else quoted. Written
    bare, ``made by`` did not parse back, and ``a.b`` parsed back as a table ``a`` holding ``b``."""
    k = str(k)
    return k if _BARE_KEY.fullmatch(k) else _string(k)


def _comment(text: str) -> str:
    """``text`` fit for a TOML comment, which refuses a control character other than a tab (a folder's name)."""
    return "".join("?" if (ord(ch) < 0x20 and ch != "\t") or ord(ch) == 0x7F else ch for ch in str(text))


def _value(v) -> str:
    """``v`` as a recipe writes it. A recipe value is a finite number, text, true or false, or a list of them: never a
    date or time, a table or nan / inf, which TOML has and a recipe row never holds (refused, in words)."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        if not math.isfinite(v):
            raise ValueError(f"a recipe value cannot be {_kind(v)}")
        return repr(v)
    if isinstance(v, str):
        return _string(v)
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_value(x) for x in v) + "]"
    raise ValueError(f"a recipe value cannot be {_kind(v)}")


def _kind(v) -> str:
    """A value :func:`_value` cannot write, in a TOML author's words: a date, a table, nan."""
    import datetime as _dt
    if isinstance(v, float):
        return f"{v} (not a finite number)"
    if isinstance(v, _dt.datetime):                      # (before date: a datetime is a date too)
        return f"a date and time ({v.isoformat()})"
    if isinstance(v, _dt.date):
        return f"a date ({v.isoformat()})"
    if isinstance(v, _dt.time):
        return f"a time of day ({v.isoformat()})"
    if isinstance(v, dict):
        return "a table"
    if v is None:
        return "empty (null)"
    if isinstance(v, str):
        return f"text ({_string(v)})"
    return f"a {type(v).__name__}"


def _check_rows(doc: dict) -> None:
    """Refuse, in words, a recipe whose rows :func:`dumps` cannot write back, naming the table, the row and the key.
    The World tab composes an opened recipe one row at a time, each written out again by :func:`dumps_one`: a value
    the writer refuses raised mid-compose -- after Open had deleted the author's draft -- and wedged the bar until the
    Workspace restarted (GUI audit batch 9, W1: a hand-added ``made = 2024-05-01`` on a ``[[forest]]`` row). Checked
    here, before anything acts on the recipe. ``step`` is ``fuse.ordered_rows``' to check.

    THE ROUND TRIP: what the writer writes for each row must read back as that row -- the row world-fuse composes is
    the writer's text, not the file's. A value it cannot write is said by its kind; a key named ``table`` is refused
    (read back, it made a ``[[forest]]`` row another table's); and any row whose written text does not parse back
    equal is refused, naming the key, so no writer defect can reach a compose (review: a newline in a string and a key
    that needs quotes were written as TOML that did not parse, after the draft had gone)."""
    from . import fuse as FU
    for table in FU.COMPOSE_TABLES:
        rows = doc.get(table)
        if rows is None or table == "placement":
            continue
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            raise ValueError(f"{table} is not a list of [[{table}]] rows (each row is a [[{table}]] table)")
        for i, row in enumerate(rows, 1):
            step = row.get("step")
            at = f"[[{table}]] row {i}" + (f" (step {step})" if type(step) is int else "")
            body = {k: v for k, v in row.items() if k != "step"}
            if "table" in body:
                raise ValueError(f"{at}, key table: a row's table is its [[{table}]] heading, never a key of its own "
                                 "(read back, the row would be composed as another table's)")
            for key, v in body.items():
                try:
                    _value(v)
                except ValueError as err:
                    raise ValueError(f"{at}, key {key}: {err}. A recipe row holds numbers, text, true or false, and "
                                     "lists of them") from None
            try:                                         # THE ROUND TRIP, through the writer each compose uses
                back = tomllib.loads(dumps([{"table": table, **body}]))[table][0]
            except (ValueError, KeyError, IndexError, TypeError) as err:      # (TOMLDecodeError is a ValueError)
                raise ValueError(f"{at}: the recipe writer cannot write it as TOML that reads back ({err})") from None
            back.pop("step", None)
            if back != body:
                key = next((k for k in body if k not in back or back[k] != body[k]), None) \
                    or next(iter(set(back) - set(body)), "?")
                raise ValueError(f"{at}, key {key}: the recipe writer would write it back as another value or key, "
                                 "so the row composed would not be the row in the file")


def dumps(rows, *, base: str | None = None, target_disc: int | None = None) -> str:
    """The recipe as TOML: one ``[[table]]`` per row, in the order given, each with its ``step``. ``base`` names the
    folder it was made on (a comment: compose it onto that folder as the draft found it). ``target_disc`` (a blank
    world's 9, rung C31) heads the file with ``target_disc`` and ``all_sea_target``, which ``world-fuse`` reads: the
    rows compose into that world's namespace, every cell of it open sea, with no flag to remember."""
    out = [HEADER]
    if base:
        out.append(f"# Made on {_comment(base)}, as the draft found it.\n")
    if target_disc is not None and int(target_disc) != 1:
        out.append(f"# A blank world's recipe: world-fuse composes it into Disc{int(target_disc)}, every cell of it "
                   "open sea.\n")
        out.append(f"target_disc = {int(target_disc)}\nall_sea_target = true\n")
    for n, row in enumerate(rows, 1):
        table = row["table"]
        out.append(f"\n[[{table}]]\nstep = {n}\n")
        for k, v in row.items():
            if k in ("table", "step"):
                continue
            out.append(f"{_key(k)} = {_value(v)}\n")
    return "".join(out)


def is_layout(text: str) -> bool:
    """Whether ``text`` is a fused transplant LAYOUT (it has ``[[placement]]`` tables): what :func:`loads` refuses and
    ``world-fuse`` deploys whole. False for text that does not parse (``loads`` then says why)."""
    try:
        return bool(tomllib.loads(text).get("placement"))
    except ValueError:
        return False


def loads(text: str) -> list:
    """A recipe's rows in the order ``world-fuse`` composes them (``fuse.ordered_rows``), each with its ``table``.
    Refuses ``[[placement]]`` tables: a fused transplant layout is not an editor recipe. Refuses a row the editor
    cannot write back (:func:`_check_rows`: a date, a table, nan), naming it."""
    from . import fuse as FU
    doc = tomllib.loads(text)
    if doc.get("placement"):
        raise ValueError("this recipe has [[placement]] tables (a fused transplant layout): compose it with "
                         "world-fuse, the editor does not open it")
    _check_rows(doc)
    rows = [{"table": table, **{k: v for k, v in row.items() if k != "step"}}
            for table, _i, row in FU.ordered_rows(doc)]
    if not rows:
        raise ValueError("the recipe has no rows (" + ", ".join(f"[[{t}]]" for t in FU.COMPOSE_TABLES
                                                                  if t != "placement") + ")")
    return rows


def dumps_one(row: dict, *, target_disc: int | None = None) -> str:
    """One row as a recipe of its own (what the editor composes, one step at a time, when it opens a recipe)."""
    return dumps([row], target_disc=target_disc)


def recipe_target(text: str):
    """A recipe's ``target_disc`` (a blank world's recipe, :func:`dumps`), or None (the game's own world). Refuses, in
    words, one that is not a whole number: ``int()`` raised a TypeError on a date or a list and an OverflowError on
    inf, out of Open's slot with nothing said (GUI audit batch 9 review, W1)."""
    v = tomllib.loads(text).get("target_disc")
    if v is None:
        return None
    if type(v) is int or (isinstance(v, float) and math.isfinite(v) and v == int(v)):
        return int(v)
    if isinstance(v, bool):
        what = "true" if v else "false"
    elif isinstance(v, float) and math.isfinite(v):
        what = f"{v!r} (not a whole number)"
    else:
        what = _kind(v)
    raise ValueError(f"its target_disc is {what}: a recipe's target_disc is a whole number, the disc of the blank "
                     "world it composes into (9)")


def row_cells(row: dict) -> list:
    """The blocks a row can write, a superset (the history snapshots them before the row runs): a relief row's read
    window round its point (``read_deployed_blocks``' rect at the row's reach); any other row, the whole world."""
    from .draft import all_cells
    table = row["table"]
    if table == "prefab":                                 # its footprint, from the catalog (it writes nothing else)
        try:
            from .prefab import footprint_labels, view_for
            return (footprint_labels(view_for(str(row["name"]), row.get("turn", 0)), tuple(int(v) for v in row["cell"]))
                    or all_cells())
        except (KeyError, ValueError):
            return all_cells()
    if table in ("building2", "entrance2") and row.get("cell"):   # its own block: the verb reads and writes no other
        return [(int(row["cell"][0]) % 24, int(row["cell"][1]))]
    if table == "terrain" and row.get("at"):              # the disc's own block rect (the verb's read and write)
        from .terrainedit import blocks as _disc_blocks
        return [(bx % 24, by) for bx, by in _disc_blocks(row["at"], float(row.get("radius", 12.0)))
                if 0 <= by < 20] or all_cells()
    pt = row.get("center") or row.get("near")
    if table in ("forest", "mountain", "hill") and pt:
        if table == "hill":
            reach = max(96.0, float(row.get("radius", 18.0)) + 10.0)
        else:
            reach = float(row.get("reach", 96.0))
        if "near" in row:
            reach += 24.0                                 # a scan moves the centre (search radius + band)
        wx, wz = (float(v) for v in pt)
        bx0, bx1 = math.floor((wx - reach) / 64.0), math.floor((wx + reach) / 64.0)
        by0, by1 = math.floor(-(wz + reach) / 64.0), math.floor(-(wz - reach) / 64.0)
        return [(bx % 24, by) for by in range(max(by0, 0), min(by1, 19) + 1) for bx in range(bx0, bx1 + 1)]
    return all_cells()


def beach_mid(row: dict):
    """The middle of a ``[[beach]]`` row's chord (its ``virgin_mint`` ends), or None when the spec does not parse."""
    try:
        from .coastmorph import parse_virgin_mint_spec
        m = parse_virgin_mint_spec(str(row.get("virgin_mint") or ""))
        return ((m["start"][0] + m["end"][0]) / 2.0, (m["start"][1] + m["end"][1]) / 2.0)
    except (ValueError, KeyError, IndexError):
        return None


def anchor(row: dict):
    """The world ``(x, z)`` a row is placed at: a shape's centre, a sink's point, a carry's target rect's middle, a
    morph's block centre; None for a row that names none (a river: a click on any block it changed picks it)."""
    table = row.get("table")
    if table == "transplant" and row.get("cell"):
        from .transplantedit import tsize
        c = row["cell"]
        tw, th = tsize(tuple(row.get("size") or (1, 1)), int(row.get("rot") or 0))
        return 64.0 * c[0] + 32.0 * tw, -(64.0 * c[1] + 32.0 * th)
    if table == "beach" and beach_mid(row):
        return beach_mid(row)
    if table in ("morph", "beach", "entrance2") or (table == "building2" and not row.get("at")):
        if row.get("cell"):
            c = row["cell"]
            return 64.0 * c[0] + 32.0, -(64.0 * c[1] + 32.0)
    if table == "prefab" and row.get("cell"):
        c = tuple(int(v) for v in row["cell"])
        try:
            from .prefab import footprint_center, view_for
            return footprint_center(view_for(str(row.get("name")), row.get("turn", 0)), c)
        except (KeyError, ValueError):
            return 64.0 * c[0] + 32.0, -(64.0 * c[1] + 32.0)
    if table == "river":
        return None                    # its ``at`` is the carry's translation, not a place on the map: any block of it
    if table == "island" and row.get("sketch"):
        from . import sketch as SK     # a drawn island's place is the centre its mint grounds on
        try:
            return SK.centre(SK.dress(row["sketch"], seed=float(row.get("seed", 0.0))))
        except ValueError:
            pts = row["sketch"]
            return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
    pt = row.get("center") or row.get("at") or row.get("near")
    return (float(pt[0]), float(pt[1])) if pt else None


def step_at(steps, x: float, z: float):
    """The index of the step a click at ``(x, z)`` picks among ``steps`` (the applied history steps), or None: of the
    steps that changed the clicked block, the one placed nearest the click (the later one on a tie: it lies on top).
    A step with no place on the map (a river) is the farthest: it is picked where no placed step changed the block
    (scored 0, it took every click on its blocks, and a hill on its island could not be picked: review of C12)."""
    from .frames import world_to_block, wrap_world_xz
    blk = world_to_block(*wrap_world_xz(x, z))
    best = None
    for i, s in enumerate(steps):
        if tuple(blk) not in {tuple(c) for c in s.get("cells") or ()}:
            continue
        pt = anchor(s.get("row") or {})
        d = math.inf if pt is None else math.hypot((x - pt[0] + 768.0) % 1536.0 - 768.0, z - pt[1])
        if best is None or d <= best[0]:
            best = (d, i)
    return None if best is None else best[1]


def _ring(cells) -> set:
    """``cells`` and the eight blocks round each (columns wrap; rows stop at the map's edge)."""
    return {((bx + dx) % 24, by + dy) for bx, by in cells for dx in (-1, 0, 1) for dy in (-1, 0, 1)
            if 0 <= by + dy < 20}


def replay_window(step: dict) -> set:
    """The blocks a step's verb may have READ and written: the step replays from its record (``draft.replay``) only
    while none of them is dirty. MEASURED, not assumed (rung C11: every file opened, every existence check and every
    listing a real run makes under the folder it edits, `tests/test_worldedit.py` holding each verb to its window
    on real bytes):

    * forest, mountain, hill: the row's read window (``row_cells``: the verb's own reach) and its cells;
    * island: its footprint (the ring the mint draws for its seed) and the eight blocks round each -- the mint
      checks its neighbours, across the seam too;
    * transplant: its target rect (turned) and the ring round it -- the carry reads its neighbours' coasts;
    * sink: the blocks it changed (its island, every block of which it writes) and the ring round them;
    * coast morph: its own block, no ring (rung C13) -- the in-place morph keeps the block's frame byte for byte, so
      its neighbours weld to an unchanged edge and it never reads them (a held neighbour, measured, went unread);
    * river: the blocks it changed, no ring (C13) -- its new placement, and a move's old one; it composes from stock
      and reads the folder only at its own cells (four held neighbours, measured, went unread);
    * anything else: the whole world, so it always runs again after an edit.

    The cells the step changed are always in it."""
    row = step["row"]
    table = row.get("table")
    cells = {tuple(c) for c in step.get("cells") or ()}
    if table == "prefab":
        # world-prefab's own clear window (prefab.window_blockers): the footprint, its ring (the nav stamp reads 16u
        # past it) and every relief row's read window -- an edit dirtying any of them re-runs the step (review P3)
        try:
            from . import prefab as PF
            p = PF.view_for(str(row["name"]), row.get("turn", 0))
            c = tuple(int(v) for v in row["cell"])
            foot = set(PF.footprint_labels(p, c))
            return foot | PF._ring(foot) | PF.reads(p, c) | cells
        except (KeyError, ValueError):
            from .draft import all_cells
            return set(all_cells()) | cells
    if table in ("forest", "mountain", "hill"):
        return set(row_cells(row)) | cells
    if table == "terrain":
        # the disc's block rect is everything reshape reads (its stitch partners lie in the same rect: a vertex the
        # field moves is within the radius, so its partner's block is too); the ring is margin, not measurement
        return _ring(set(row_cells(row)) | cells)
    if table == "island" and (row.get("center") or row.get("sketch")):
        from . import islandedit as IE
        kw = dict(radius=float(row.get("radius", 24.0)), seed=float(row["seed"]), lobes=int(row.get("lobes", 1)),
                  sketch=row.get("sketch"), height=float(row.get("height", 3.2)),
                  rim_run=float(row.get("rim_run", 1.0)))        # (a fuse row's own wall run: the edit's laws read it)
        centre = tuple(row.get("center") or (0.0, 0.0))
        ring = IE.outline(centre, **kw)
        foot = set(IE.footprint(ring))
        if row.get("coast_edits"):                       # an edit can push the coast into another block: both rings
            try:
                foot |= set(IE.footprint(IE.outline(centre, coast_edits=row["coast_edits"], **kw)))
            except ValueError:
                pass                                     # (a row whose edits the mint refuses wrote nothing)
        return _ring({(bx % 24, by) for bx, by in foot} | cells)
    if table == "transplant" and row.get("cell"):
        from .transplantedit import cells as rect
        return _ring(set(rect(tuple(row["cell"]), tuple(row.get("size") or (1, 1)), int(row.get("rot") or 0)))
                     | cells)
    if table == "sink":
        return _ring(cells)
    if table in ("morph", "beach") and row.get("cell"):
        # a new beach is an in-place morph too (rung C42): its own block, no ring -- the frame stays stock's, a grafted
        # part included (the frame gate holds it off the block's border)
        return {(int(row["cell"][0]) % 24, int(row["cell"][1]))} | cells
    if table in ("building2", "entrance2") and row.get("cell"):
        # its own block only: the plan reads the block's Terrain, Object and Terrain2 and fills a building's hole
        # from the tiles round it in the same block; it never reads a neighbour (no ring)
        return {(int(row["cell"][0]) % 24, int(row["cell"][1]))} | cells
    if table == "river" and cells:
        return cells
    return set(row_cells(row)) | cells
