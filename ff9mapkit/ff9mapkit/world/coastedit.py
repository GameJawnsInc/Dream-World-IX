"""Coast morphs as the overworld editor drives them (rung C5): a real block's lawful morph windows, clickable, with
each verb's depth ceiling as the handle's stop, and the ONE place the editor's ``world-transplant --in-place`` command
is built.

THE CLI STAYS THE ORACLE: Check runs :func:`command` with ``--dry-run`` and Accept without, and both read the verdict
``--report-json`` writes.

THE WINDOWS are ``coastscan.scan_block``: a block's beach waterline runs and cliff base runs, each verb probed down a
depth ladder by the real builders and certified by an in-place dry run, so a ceiling is a depth the verb deploys
(``world-morphs`` prints the same catalog). A scan reads stock and takes a few seconds per block, so :func:`windows`
keeps each block's in the kit's cache. They are STOCK's windows: a block a folder of the stack (or the draft)
already overrides is morphed from those bytes instead, so the editor offers no window there (:func:`edited`).

THE DRAFT'S DISC-4 HALF, as for the sink (``world.sinkedit``): ``world-transplant --in-place`` replays the morph on
disc 4's own ground where disc 4 differs; a draft cannot mirror, so Accept runs the morph on disc 1 and then the same
morph on disc 4 (``--disc 4 --skip-mirror``, the replay's own call).

A MINTED ISLAND'S COAST (rung C38, the card side; the second half of this module): the coast of an island the draft's
own recipe minted is not a stock window, and the stock morphs never touch minted bytes. It is shaped by the ISLAND's
command -- ``world-island ... --coast-edit X,Z:WIDTH:DEPTH``, the island step's row with one more edit -- so an Accept
is an edit of the island step (the World tab's recipe bar lifts it and the steps after it, the card writes the island
with its new edit list in its place, and the later steps go back on top). See :func:`island_at`.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np

from .forestedit import CENTRE_STEP, SoupIndex, fmt_num, read_verdict   # noqa: F401  (the tools' shared kit)

VERBS = ("cliff-bump", "cliff-headland", "cliff-bay", "beach-bump", "beach-reshape", "beach-slide")
DEPTH_STEP = 0.5                   # every probe ladder's rung spacing
RIBBON_Y = 1.0                     # the window's ribbon height above the sea (a cliff base sits near it)
PREFER_TIE = 0.05                  # the held window keeps a click this near as near as the nearest (a centre is 0.01u)


def _cache_file(game, disc: int, cell) -> Path:
    from ..provision import cache_dir
    key = hashlib.sha256(str(Path(game).resolve()).lower().encode()).hexdigest()[:12]
    return Path(cache_dir()) / "world-coast" / f"windows-disc{disc}-{key}-{cell[0]}_{cell[1]}.json"


def _jsonable(o):
    if isinstance(o, tuple):
        return list(o)
    if isinstance(o, dict):
        return {k: _jsonable(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_jsonable(v) for v in o]
    return o


def windows(game, cell, *, disc: int = 1, refresh: bool = False, scan=None) -> list:
    """Block ``cell``'s lawful morph windows (``coastscan.scan_block``), from the cache when it holds them; ``scan``
    is the test seam."""
    path = _cache_file(game, disc, cell)
    if not refresh:
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
            if doc.get("version") == 1:
                return doc["windows"]
        except (OSError, ValueError, KeyError):
            pass
    if scan is None:
        from . import coastscan as CS
        ws = CS.scan_block(int(cell[0]), int(cell[1]), disc=disc, game=game)
    else:
        ws = scan(int(cell[0]), int(cell[1]), disc=disc, game=game)
    ws = _jsonable(ws)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"version": 1, "cell": list(cell), "disc": disc, "windows": ws}), encoding="utf-8")
    tmp.replace(path)
    return ws


def edited(cell, folders, *, disc: int = 1, game=None) -> list:
    """The folders (of ``folders``: the draft first, then the stack) that already override block ``cell``: a morph
    there would read their bytes, not the stock the windows were scanned on."""
    from . import mesh as M
    out = []
    for fo in folders:
        for d in (disc, 4):
            if M.existing_overrides([tuple(cell)], str(fo), disc=d, game=game):
                out.append(Path(str(fo)).name)
                break
    return out


def lawful(window) -> dict:
    """``{verb: (lo, hi)}``: each verb's lawful depth range in this window (a cliff verb ``(step, ceiling)``; a beach
    verb from its landward ceiling, negative, to its seaward one). Verbs with no lawful rung are left out."""
    out = {}
    for verb, pr in (window.get("probes") or {}).items():
        if window["kind"] == "cliff":
            if pr.get("depth"):
                out[verb] = (DEPTH_STEP, float(pr["depth"]))
        else:
            sea, land = pr.get("seaward"), pr.get("landward")
            if sea is not None or land is not None:
                out[verb] = (float(land) if land is not None else DEPTH_STEP,
                             float(sea) if sea is not None else -DEPTH_STEP)
    return out


def span(window, verb) -> tuple:
    """The verb's own window ends ``((x0, z0), (x1, z1))`` (a cliff verb may have trimmed the run)."""
    pr = (window.get("probes") or {}).get(verb) or {}
    w = pr.get("window") or (window["start"], window["end"])
    return tuple(float(v) for v in w[0]), tuple(float(v) for v in w[1])


def _on_run(w, x: float, z: float):
    """``(distance, point)``: the point of window ``w``'s run nearest ``(x, z)``."""
    p = np.array([float(x), float(z)])
    pts = np.asarray(w.get("run") or [w["start"], w["end"]], dtype=np.float64)
    a, b = pts[:-1], pts[1:]
    if not len(a):
        return float(np.hypot(*(pts[0] - p))), pts[0]
    e = b - a
    t = np.clip(((p - a) * e).sum(axis=1) / ((e * e).sum(axis=1) + 1e-12), 0.0, 1.0)
    q = a + t[:, None] * e
    d = np.sqrt(((q - p) ** 2).sum(axis=1))
    i = int(d.argmin())
    return float(d[i]), q[i]


def nearest(ws, x: float, z: float, *, reach: float = 12.0, prefer=None):
    """The window (with at least one lawful verb) whose run passes nearest ``(x, z)``, within ``reach``; else None.
    ``prefer`` (the window the card holds) wins a tie, so a handle that moves nothing never swaps the window. It is
    found in ``ws`` by value too: every read of a block's windows is a fresh JSON load, equal windows as new dicts
    (review of C12: an edit's held window lost to its own twin and its depth reset to the ceiling)."""
    best, bd = None, reach
    for w in ws:
        if not lawful(w):
            continue
        d = _on_run(w, x, z)[0]
        if d < bd:
            best, bd = w, d
    held = None if prefer is None else (next((w for w in ws if w is prefer), None)
                                        or next((w for w in ws if w == prefer), None))
    if held is not None and best is not held and lawful(held) and _on_run(held, x, z)[0] <= bd + PREFER_TIE:
        best = held                                      # a nearer window listed before it does not take the tie
    return best


def anchor(window, verb) -> tuple:
    """A point on the window's run by the middle of the verb's span: where the card puts its centre when it opens on a
    placed morph, so the window it holds is the nearest one there."""
    (x0, z0), (x1, z1) = span(window, verb)
    q = _on_run(window, (x0 + x1) / 2.0, (z0 + z1) / 2.0)[1]
    return float(q[0]), float(q[1])


def row_spec(row) -> str:
    """A ``[[morph]]`` row's window and depth in :func:`spec`'s spelling (the card matches a window by it)."""
    (x0, z0), (x1, z1) = row["window"]
    return f"{float(x0):.4f},{float(z0):.4f}:{float(x1):.4f},{float(z1):.4f}:{float(row['depth']):g}"


def verdict(window, verb, depth, *, edited_by=()) -> dict:
    """The cheap laws for this window, verb and depth: ``{"ok", "why", "where"}``."""
    if edited_by:
        return {"ok": False, "why": f"this block is already edited in {', '.join(edited_by)} (the windows are stock's)",
                "where": []}
    if window is None:
        return {"ok": False, "why": "no lawful coast window here", "where": []}
    rng = lawful(window).get(verb)
    mid = tuple(np.mean(np.asarray(span(window, verb)), axis=0)) if verb in VERBS else None
    if rng is None:
        pr = (window.get("probes") or {}).get(verb) or {}
        why = pr.get("binding") or pr.get("seaward_binding") or pr.get("landward_binding") or "no lawful depth"
        return {"ok": False, "why": f"{verb} has no lawful depth here ({why})", "where": [mid] if mid else []}
    lo, hi = min(rng), max(rng)
    if not (lo - 1e-9 <= float(depth) <= hi + 1e-9) or abs(float(depth)) < 1e-9:
        return {"ok": False, "why": f"depth {depth:g} is outside the window's lawful {lo:g}..{hi:g}", "where": [mid]}
    return {"ok": True, "why": "", "where": []}


def ghost(window, verb):
    """``(tris, rim)``: the verb's window as a raised ribbon along its run (the rim the morph moves)."""
    (x0, z0), (x1, z1) = span(window, verb)
    run = np.asarray(window.get("run") or [window["start"], window["end"]], dtype=np.float64)
    keep = [p for p in run if min(x0, x1) - 0.01 <= p[0] <= max(x0, x1) + 0.01
            and min(z0, z1) - 0.01 <= p[1] <= max(z0, z1) + 0.01] if window["kind"] == "cliff" else []
    pts = np.array(keep if len(keep) >= 2 else [(x0, z0), (x1, z1)], dtype=np.float64)
    rim = np.c_[pts[:, 0], np.full(len(pts), RIBBON_Y), pts[:, 1]]
    tris = []
    for a, b in zip(rim[:-1], rim[1:]):
        lo_a, lo_b = a - (0, 0.6, 0), b - (0, 0.6, 0)
        tris += [[a, b, lo_b], [a, lo_b, lo_a]]
    return np.array(tris, dtype=np.float64).reshape(-1, 3, 3), rim


def spec(window, verb, depth) -> str:
    (x0, z0), (x1, z1) = span(window, verb)
    return f"{x0:.4f},{z0:.4f}:{x1:.4f},{z1:.4f}:{float(depth):g}"


def command(mod_folder, cell, verb, spec_str, *, disc: int = 1, skip_mirror: bool = False, allow_entrances: bool = False,
            dry_run: bool = True, report=None) -> list:
    """The ``world-transplant --in-place`` argv (after ``python -m ff9mapkit``) for one morph."""
    if verb not in VERBS:
        raise ValueError(f"{verb} is not a coast morph the editor offers ({', '.join(VERBS)})")
    c = f"{int(cell[0])},{int(cell[1])}"
    argv = ["world-transplant", "--mod-folder", str(mod_folder), "--cell", c, "--donor", c, "--in-place",
            f"--{verb}", spec_str]
    if disc != 1:
        argv += ["--disc", str(int(disc))]
    if allow_entrances:
        argv.append("--allow-entrances")
    if skip_mirror:
        argv.append("--skip-mirror")
    if dry_run:
        argv.append("--dry-run")
    if report is not None:
        argv += ["--report-json", str(report)]
    return argv


def commands(mod_folder, cell, verb, spec_str, *, allow_entrances: bool = False, report=None, report4=None) -> list:
    """Accept's two calls into a draft: the disc-1 morph, then the same morph on disc 4 (module docstring)."""
    return [command(mod_folder, cell, verb, spec_str, allow_entrances=allow_entrances, dry_run=False, report=report),
            command(mod_folder, cell, verb, spec_str, disc=4, skip_mirror=True, allow_entrances=allow_entrances,
                    dry_run=False, report=report4)]


# ==================================================================== a minted island's coast (rung C38, the card)
#
# The card's half of rung C38. Stage 1 gave ``world-island --coast-edit`` (``sketch.apply_coast_edits`` through the
# mint, the rest of the island kept as it was); here is everything the coast card needs to offer it on an island the
# draft's recipe minted: which island step a click names, which of its placed edits, the coast point an edit takes,
# the ghost of the stretch that moves, the cheap laws, and the island's own command with the new edit list. Nothing
# here writes, and nothing reads the install.
#
# NEVER THE STOCK MORPHS ON MINTED BYTES: the map measured that only the 2.5u bump survives there, and it re-opens the
# cell-clipped lip. A minted coast is shaped by its own mint, judged by its own gates.

MINTED_REACH = 12.0       # a click this near an island's coast picks the island (the stock windows' own reach)
PICK_EDIT = 8.0           # ...and this near a placed edit's point on the coast picks that edit, not a new one
NEW_WIDTH, NEW_DEPTH = 40.0, 4.0     # a new edit's handles
WIDTH_STEP, MOVE_STEP = 4.0, 0.5
#: the [[island]] keys the card can write back with another edit list: the island card's own handles
CARRIED = ("table", "center", "sketch", "seed", "radius", "lobes", "height", "ground", "coast_edits")
#: a key the card cannot carry, in words (a fuse row may hold them: the recipe was written by hand)
_NOT_CARRIED = {"relief_amp": "rolling relief", "relief_seed": "rolling relief", "rim_run": "a wall run of its own",
                "patches": "its own count of meadow patches", "flat": "no meadow patches",
                "prefab_frame": "a prefab frame", "coastnav": "its own boat rules",
                "coastnav_policy": "its own boat rules", "cell": "a block to stand on in place of a centre"}
_RINGS = {}               # (row key, edits) -> ring: a drag asks for the same rings every frame


def island_steps(steps) -> list:
    """``[(k, row)]``: the island steps among ``steps`` (the draft's applied history steps; ``k`` 0-based)."""
    return [(k, s["row"]) for k, s in enumerate(steps) if (s.get("row") or {}).get("table") == "island"]


def _row_key(row):
    return json.dumps({k: row[k] for k in sorted(row) if k != "coast_edits"}, sort_keys=True, default=str)


def _edits(row) -> list:
    return [tuple(float(v) for v in e) for e in (row.get("coast_edits") or ())]


def island_kw(row) -> dict:
    """The island row's handles as ``islandedit.outline`` / ``islandedit.command`` take them."""
    sketch = [(float(p[0]), float(p[1])) for p in row["sketch"]] if row.get("sketch") else None
    center = None if sketch else tuple(float(v) for v in row["center"])
    return {"center": center, "sketch": sketch, "seed": float(row["seed"]), "radius": float(row.get("radius", 24.0)),
            "lobes": int(row.get("lobes", 1)), "height": float(row.get("height", 3.2))}


def ring(row, edits=None) -> np.ndarray:
    """The island's coast, ``(n, 2)`` world ``(x, z)``, with ``edits`` (default: the row's own) -- the mint's own
    outline call (``islandedit.outline``). Raises ``sketch.CoastEditRefused`` (a ValueError) for edits the laws
    refuse."""
    from . import islandedit as IE
    edits = _edits(row) if edits is None else [tuple(float(v) for v in e) for e in edits]
    key = (_row_key(row), tuple(edits))
    got = _RINGS.get(key)
    if got is None:
        kw = island_kw(row)
        got = IE.outline(kw["center"], radius=kw["radius"], seed=kw["seed"], lobes=kw["lobes"], sketch=kw["sketch"],
                         coast_edits=edits or None, height=kw["height"])
        if len(_RINGS) > 96:
            _RINGS.clear()
        _RINGS[key] = got
    return got


def carried(row):
    """None when the card can write this island step again with another edit list (its keys are the island card's
    handles, every placed stretch is one its handles can say, and its command says the row back exactly); else why
    not, in words. One judge for the click, the Check and the bar's Edit: a row the click took and only the lifted
    Accept refused failed every Accept after a passing Check (review of C38's card)."""
    from . import recipe as RC
    from . import sketch as SK
    if row.get("table") != "island":
        return "it is not an island step"
    odd = sorted({_NOT_CARRIED.get(k, "a setting the cards do not make") for k in row if k not in CARRIED})
    if odd:
        return f"its island step has {' and '.join(odd)}, which the coast card cannot write back"
    if not (row.get("center") or row.get("sketch")):
        return "its island step names no place"
    try:
        eds = _edits(row)
    except (TypeError, ValueError):
        return "its coast's stretches are not numbers the card can read"
    for n, e in enumerate(eds, 1):                       # (the Width handle holds whole units, Move tenths: a
        if len(e) != 4 or not (SK.EDIT_WIDTH[0] <= e[2] <= SK.EDIT_WIDTH[1]      # stretch it cannot say would be
                               and SK.EDIT_DEPTH[0] <= e[3] <= SK.EDIT_DEPTH[1]  # rewritten by a pick it never
                               and e[2] == int(e[2])):                           # moved)
            what = f" ({e[2]:g} u wide, moved {e[3]:+g} u)" if len(e) == 4 else ""
            return f"its coast's stretch {n} is shaped past what the card's handles can say{what}"
    try:
        back = RC.row_for(island_command(row, _edits(row), "-", dry_run=False))
    except (ValueError, KeyError, TypeError):
        back = None
    if back is None or RC.canon(back) != RC.canon(row):
        return "the card would not write its island step back as it is"
    return None


def _wrap_to(ring_, x):
    mid = float(np.mean(np.asarray(ring_, dtype=np.float64)[:, 0]))
    return mid + ((float(x) - mid + 768.0) % 1536.0 - 768.0)


def coast_distance(ring_, x, z) -> float:
    """The distance from ``(x, z)`` (folded onto the ring's side of the seam) to the closed coast."""
    r = np.asarray(ring_, dtype=np.float64)
    p = np.array([_wrap_to(r, x), float(z)])
    a, b = r, np.roll(r, -1, axis=0)
    e = b - a
    t = np.clip(((p - a) * e).sum(axis=1) / ((e * e).sum(axis=1) + 1e-12), 0.0, 1.0)
    q = a + t[:, None] * e
    return float(np.sqrt(((q - p) ** 2).sum(axis=1)).min())


def _inside(ring_, x, z) -> bool:
    from .forestedit import _pip
    r = np.asarray(ring_, dtype=np.float64)
    return bool(_pip(np.array([[_wrap_to(r, x), float(z)]]), r)[0])


def island_at(steps, x, z, *, reach: float = MINTED_REACH):
    """The minted island a click at ``(x, z)`` names, among ``steps`` (the draft's applied history steps), or None:
    ``{"k", "row", "ring", "d", "on_coast", "why"}``. The island step whose coast (with its placed edits) passes
    nearest the click within ``reach`` is ``on_coast``; failing that, one whose land holds the click is named with
    ``on_coast`` False (the card asks for a click on its coast). ``why`` says, in words, why the card cannot shape it
    (a row it cannot write back), else None. A prefab's island (a ``[[prefab]]`` step whose block holds the click) is
    named with its ``why``: its land is held to its catalog."""
    from .frames import world_to_block, wrap_world_xz
    best = None
    for k, row in island_steps(steps):
        if not (row.get("center") or row.get("sketch")):
            continue
        try:
            r = ring(row)
        except (ValueError, KeyError, TypeError):
            continue
        d = coast_distance(r, x, z)
        rank = (0 if d <= reach else 1 if _inside(r, x, z) else 2, d)
        if rank[0] < 2 and (best is None or rank < best[0]):
            best = (rank, {"k": k, "row": row, "ring": r, "d": d, "on_coast": d <= reach, "why": carried(row)})
    if best is not None:
        return best[1]
    blk = tuple(world_to_block(*wrap_world_xz(x, z)))
    for k, s in enumerate(steps):
        if (s.get("row") or {}).get("table") == "prefab" and blk in {tuple(c) for c in s.get("cells") or ()}:
            return {"k": k, "row": s["row"], "ring": None, "d": None, "on_coast": False,
                    "why": "this land came in a prefab, which is held to its catalog: the card shapes the coast of an "
                           "island added with Add an island"}
    return None


def snap(ring_, x, z) -> tuple:
    """The coast point a click at ``(x, z)`` names: the ring point nearest it (the one the mint's edit will pick),
    on the command's 0.1u grid."""
    from . import sketch as SK
    pts = [tuple(p) for p in np.asarray(ring_, dtype=np.float64)]
    i = SK.nearest_vertex(pts, _wrap_to(ring_, x), float(z))
    return (round(float(pts[i][0]), 1), round(float(pts[i][1]), 1))


def placed_points(row) -> list:
    """Each placed edit's point on the coast AS IT STANDS NOW: the ring point the edit picked (on the coast the edits
    before it left), where all the edits left it -- so a pushed-out stretch's marker stands on its new coast."""
    from . import sketch as SK
    eds = _edits(row)
    if not eds:
        return []
    final = ring(row)
    out = []
    for k, e in enumerate(eds):
        before = [tuple(p) for p in ring(row, eds[:k])]
        i0 = SK.nearest_vertex(before, _wrap_to(before, e[0]), e[1])
        out.append((float(final[i0][0]), float(final[i0][1])))
    return out


def pick_edit(row, x, z, *, reach: float = PICK_EDIT):
    """The index of the placed edit whose point (as it stands now, or as it was named) is nearest ``(x, z)`` within
    ``reach``, else None (a click there starts a new edit)."""
    best = None
    for k, (p, e) in enumerate(zip(placed_points(row), _edits(row))):
        for qx, qz in (p, e[:2]):
            d = math.hypot((float(x) - qx + 768.0) % 1536.0 - 768.0, float(z) - qz)
            if d <= reach and (best is None or d < best[0]):
                best = (d, k)
    return None if best is None else best[1]


def edits_with(row, *, pick=None, edit=None, remove: bool = False) -> list:
    """The island's edit list with one change: ``edit`` (``(x, z, width, depth)``) appended (``pick`` None), or in
    place of placed edit ``pick``, or placed edit ``pick`` taken out (``remove``)."""
    eds = _edits(row)
    if pick is None:
        return eds + ([tuple(float(v) for v in edit)] if edit is not None else [])
    if remove:
        return eds[:pick] + eds[pick + 1:]
    return eds[:pick] + [tuple(float(v) for v in edit)] + eds[pick + 1:]


def carry_later(row, pick, eds) -> tuple:
    """``(eds, carried)``: ``eds`` -- the row's edit list with placed edit ``pick`` moved, retuned or taken out
    (:func:`edits_with`) -- with every edit AFTER it kept where it stands along the coast.

    An edit's point names the ring point nearest it on the coast the edits before it left (the mint applies them in
    order), so a stretch placed on the coast an earlier one pushed out stands on that one's land: change the earlier
    one and the later point names another ring point, or none at all (too far off the new coast -- a Remove the laws
    refused in words that made no sense for it, review of C38's card). So each later edit keeps its RING POINT, the
    same point round the coast wherever the change leaves it, and its own width and move: its point is that ring point
    on the coast the edits before it now leave (on the command's 0.1u grid). A later edit whose ring point did not
    move keeps its point exactly as written. ``carried``: the indices, in the row's own list, of the later edits whose
    point moved with the coast under it."""
    from . import sketch as SK
    old = _edits(row)
    eds = [tuple(float(v) for v in e) for e in eds]
    if pick is None or not 0 <= pick < len(old):
        return eds, []
    gone = len(eds) < len(old)
    out = eds[:pick if gone else pick + 1]
    carried = []
    for j in range(pick + 1, len(old)):
        e = old[j]
        try:
            was, now = ring(row, old[:j]), ring(row, out)
        except ValueError:                               # the laws refuse an edit before it: the rest as written
            return out + old[j:], carried                # (the preview says why)
        i = SK.nearest_vertex([tuple(p) for p in was], _wrap_to(was, e[0]), e[1])
        pts = [tuple(p) for p in now]
        if float(np.hypot(*(now[i] - was[i]))) <= 1e-9 and SK.nearest_vertex(pts, _wrap_to(now, e[0]), e[1]) == i:
            out.append(e)                                # (its ring point stands where it stood: as written)
            continue
        q = (round(float(now[i][0]), 1), round(float(now[i][1]), 1), e[2], e[3])
        if SK.nearest_vertex(pts, q[0], q[1]) != i:      # (the grid names a neighbour: as written, the laws judge)
            out.append(e)
            continue
        out.append(q)
        carried.append(j)
    return out, carried


def edit_base(row, pick=None) -> np.ndarray:
    """The coast an edit is placed on: for a new edit the coast as it stands (every placed edit), for placed edit
    ``pick`` the coast the edits before it left (the mint applies them in order)."""
    eds = _edits(row)
    return ring(row, eds if pick is None else eds[:pick])


def change(row, edits, base=None) -> dict:
    """What a new edit list does to the island's coast: ``{"before", "after", "runs", "why", "where"}`` -- the coast
    as it stands (or with the edit list ``base``) and with ``edits`` (``after`` None, with ``why`` and ``where``, when
    the laws refuse them), and the runs of ring points whose place changes (each a list of indices, in ring order)."""
    try:
        before = ring(row) if base is None else ring(row, base)
    except ValueError as e:                              # (a base list the laws refuse: no band to draw)
        return {"before": ring(row), "after": None, "runs": [], "why": str(e), "where": list(getattr(e, "where", []))}
    try:
        after = ring(row, edits)
    except ValueError as e:
        return {"before": before, "after": None, "runs": [], "why": str(e), "where": list(getattr(e, "where", []))}
    n = len(before)
    diff = np.hypot(*(after - before).T) > 1e-9
    runs = []
    if diff.any() and not diff.all():
        start = int(np.argmin(diff))                     # an unmoved point: every run starts after one
        cur = []
        for s in range(1, n + 1):
            i = (start + s) % n
            if diff[i]:
                cur.append(i)
            elif cur:
                runs.append(cur)
                cur = []
    elif diff.all():
        runs = [list(range(n))]
    return {"before": before, "after": after, "runs": runs, "why": "", "where": []}


def band(before, after, run, height: float):
    """``(tris, rim)`` for one run of moved coast: the band between the coast as it stands and the coast after, at the
    island's ``height`` (the land an edit adds or takes), and its outline -- the stretch's new coast out, its coast now
    back -- as one closed ring of ``(x, y, z)`` (the ghost's rim, the drag's hold)."""
    n = len(before)
    seq = [(run[0] - 1) % n] + list(run) + [(run[-1] + 1) % n]
    y = float(height)
    tris = []
    for p, q in zip(seq, seq[1:]):
        b0, b1 = (before[p][0], y, before[p][1]), (before[q][0], y, before[q][1])
        a0, a1 = (after[p][0], y, after[p][1]), (after[q][0], y, after[q][1])
        tris += [[b0, b1, a1], [b0, a1, a0]]
    out = [(after[i][0], y, after[i][1]) for i in seq] + [(before[i][0], y, before[i][1]) for i in seq[-2:0:-1]]
    return np.asarray(tris, dtype=np.float64).reshape(-1, 3, 3), np.asarray(out, dtype=np.float64)


def own_blocks(row, cells=()) -> set:
    """The blocks the island holds (its coast's footprint, wrapped) and ``cells`` (its step's own): a coast edit may
    reach any of them, and no other block an edit holds."""
    from . import islandedit as IE
    return {(bx % 24, by) for bx, by in IE.footprint(ring(row))} | {(int(c[0]) % 24, int(c[1])) for c in cells}


def preview(row, edits, *, land, occupied) -> dict:
    """The cheap laws for the island with ``edits``: ``{"ok", "why", "where", "blocks"}`` -- the card can write the
    step back (:func:`carried`), the coast laws the mint runs first (``islandedit.coast_laws``: the island's own, then
    each edit's -- its point on the coast, its width and depth in range, what it does to the coast), and the edited
    coast's blocks free (``islandedit.preview``: no real land or coast, no block another edit holds -- ``occupied``
    leaves out the island's own blocks)."""
    from . import islandedit as IE
    why = carried(row)
    if why:
        return {"ok": False, "why": why, "where": [], "blocks": []}
    kw = island_kw(row)
    cl = IE.coast_laws(kw["center"], radius=kw["radius"], seed=kw["seed"], lobes=kw["lobes"], height=kw["height"],
                       sketch=kw["sketch"], coast_edits=list(edits) or None)
    if not cl["ok"]:
        return {"ok": False, "why": cl["why"], "where": cl["where"], "blocks": [], "edit": True}
    return IE.preview(ring(row, edits), land=land, occupied=occupied)


def island_command(row, edits, target, *, dry_run: bool, report=None, allow_overwrite: bool = False) -> list:
    """The island step's own ``world-island`` argv with the edit list ``edits`` (``islandedit.command``: the row's
    handles, one ``--coast-edit`` per edit). ``allow_overwrite``: the Check of an island still in the draft (its own
    blocks hold it; the card's :func:`preview` keeps every other block free)."""
    from . import islandedit as IE
    kw = island_kw(row)
    return IE.command(target, kw["center"], seed=kw["seed"], radius=kw["radius"], lobes=kw["lobes"],
                      height=kw["height"], ground=row.get("ground", "grass"), dry_run=dry_run, report=report,
                      sketch=kw["sketch"], coast_edits=list(edits) or None, allow_overwrite=allow_overwrite)


def step_cells(row, edits) -> list:
    """The blocks the edited island's step may write (its Accept snapshots them first): both coasts' footprints and the
    ring of blocks round them, wrapped."""
    from . import islandedit as IE
    from .recipe import _ring
    foot = set(IE.footprint(ring(row)))
    try:
        foot |= set(IE.footprint(ring(row, edits)))
    except ValueError:
        pass
    return sorted(_ring({(bx % 24, by) for bx, by in foot}))
