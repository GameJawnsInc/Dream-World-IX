"""Adding a beach to a real coast as the overworld editor drives it (rung C42): a block's beach sites, clickable, and
the ONE place the editor's beach command is built.

A NEW BEACH is ``world-transplant --in-place --virgin-mint "...:landable" [--bank-lower ...] [--graft-parts]`` on a
stock block: sand, foam and shallows minted on a coast that has none (a cliff, a grass edge), and the water before it
retagged the way stock's beaches are (topograph 53), so a boat can sail up and the party step off. Where the block's
prefab has no foam or shallow-water part, the command grafts them (engine patch s178).

THE CLI STAYS THE ORACLE: Check runs :func:`command` with ``--dry-run`` and Accept without, and both read the verdict
``--report-json`` writes.

THE SITES are ``beachscan.scan_block``: the block's shore cut into spans, each spelled as the command and judged by
the command's own builder and in-place gates, so a site is a command that passes. A scan reads stock and takes a few
seconds per block (seconds to half a minute), so :func:`sites` keeps each block's in the kit's cache. They are
STOCK's sites: a block a folder of the stack (or the draft) already overrides offers none (``coastedit.edited``).

THE DRAFT'S DISC-4 HALF, as for the coast morphs: ``world-transplant --in-place`` replays the beach on disc 4's own
ground where disc 4 differs; a draft cannot mirror, so Accept runs the beach on disc 1 and then the same beach on disc
4 (``--disc 4 --skip-mirror``). Disc 4's coast may refuse it; that half then keeps its stock coast and says so.

THE RECIPE ROW (``[[beach]]``) is the command's own arguments: ``cell``, ``virgin_mint``, ``bank_lower`` (when the
site lowers the bank first) and ``graft_parts`` (when it grafts) -- so ``world-fuse`` replays exactly the command.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from .coastedit import edited  # noqa: F401  (the block-held rule is the coast card's)
from .forestedit import CENTRE_STEP, SoupIndex, fmt_num, read_verdict   # noqa: F401  (the tools' shared kit)

VERSION = 1                        # the cache's version: a scan that changes what a site is bumps it
REACH = 10.0                       # a click this near a site's shore picks it
RIBBON_Y = 1.0                     # the ghost ribbon's height above the sea (the sand rises behind it)
PREFER_TIE = 0.05                  # the held site keeps a click this near as near as the nearest


def _cache_file(game, disc: int, cell) -> Path:
    from ..provision import cache_dir
    key = hashlib.sha256(str(Path(game).resolve()).lower().encode()).hexdigest()[:12]
    return Path(cache_dir()) / "world-beach" / f"sites-disc{disc}-{key}-{cell[0]}_{cell[1]}.json"


def sites(game, cell, *, disc: int = 1, refresh: bool = False, scan=None) -> list:
    """Block ``cell``'s passing beach sites (``beachscan.scan_block``), from the cache when it holds them; ``scan``
    is the test seam."""
    path = _cache_file(game, disc, cell)
    if not refresh:
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
            if doc.get("version") == VERSION:
                return doc["sites"]
        except (OSError, ValueError, KeyError):
            pass
    if scan is None:
        from . import beachscan as BS
        ss = BS.scan_block(int(cell[0]), int(cell[1]), disc=disc, game=game)
    else:
        ss = scan(int(cell[0]), int(cell[1]), disc=disc, game=game)
    ss = json.loads(json.dumps(ss))                      # tuples to lists: a cached read and a fresh one are equal
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"version": VERSION, "cell": list(cell), "disc": disc, "sites": ss}), encoding="utf-8")
    tmp.replace(path)
    return ss


def _on_run(site, x: float, z: float) -> float:
    """How far ``(x, z)`` is from the site's shore."""
    p = np.array([float(x), float(z)])
    pts = np.asarray(site.get("run") or [site["start"], site["end"]], dtype=np.float64)
    a, b = pts[:-1], pts[1:]
    if not len(a):
        return float(np.hypot(*(pts[0] - p)))
    e = b - a
    t = np.clip(((p - a) * e).sum(axis=1) / ((e * e).sum(axis=1) + 1e-12), 0.0, 1.0)
    return float(np.sqrt((((a + t[:, None] * e) - p) ** 2).sum(axis=1)).min())


def _mid(site) -> np.ndarray:
    return (np.asarray(site["start"], dtype=np.float64) + np.asarray(site["end"], dtype=np.float64)) / 2.0


def lengths_at(ss, x: float, z: float, *, reach: float = REACH) -> list:
    """The beach lengths a site offers near ``(x, z)``, shortest first."""
    return sorted({float(s["L"]) for s in ss if s.get("ok", True) and _on_run(s, x, z) <= reach})


def nearest(ss, x: float, z: float, *, length=None, reach: float = REACH, prefer=None):
    """The site near the click: of the sites whose shore passes within ``reach`` of ``(x, z)`` (of ``length`` when
    given), the one whose middle is nearest the click -- the beach centres on it; else None. ``prefer`` (the site the
    card holds, found by value: every read is a fresh JSON load) wins a tie, so a handle that moves nothing never swaps
    the site."""
    p = np.array([float(x), float(z)])
    cand = [s for s in ss if s.get("ok", True) and (length is None or abs(float(s["L"]) - float(length)) < 1e-6)
            and _on_run(s, x, z) <= reach]
    if not cand:
        return None
    best = min(cand, key=lambda s: float(np.hypot(*(_mid(s) - p))))
    held = None if prefer is None else next((s for s in cand if s == prefer), None)
    if held is not None and np.hypot(*(_mid(held) - p)) <= np.hypot(*(_mid(best) - p)) + PREFER_TIE:
        return held
    return best


def row_site(ss, row):
    """The site a ``[[beach]]`` row names (its specs and graft matched exactly), or None."""
    return next((s for s in ss if s.get("ok", True) and s.get("mint") == row.get("virgin_mint")
                 and (s.get("bank") or None) == (row.get("bank_lower") or None)
                 and bool(s.get("grafted")) == bool(row.get("graft_parts"))), None)


def anchor(site) -> tuple:
    """The middle of the site's chord: where the card puts its centre when it opens on a placed beach."""
    m = _mid(site)
    return float(m[0]), float(m[1])


def verdict(site, *, edited_by=()) -> dict:
    """The cheap laws: ``{"ok", "why", "where"}``. A cached site already passed every gate on stock."""
    if edited_by:
        return {"ok": False, "why": f"this block is already edited in {', '.join(edited_by)} (the sites are stock's)",
                "where": []}
    if site is None:
        return {"ok": False, "why": "no beach fits this stretch of coast", "where": []}
    return {"ok": True, "why": "", "where": []}


def ghost(site):
    """``(tris, rim)``: the site's shore as a raised ribbon (where the sand goes)."""
    pts = np.asarray(site.get("run") or [site["start"], site["end"]], dtype=np.float64)
    rim = np.c_[pts[:, 0], np.full(len(pts), RIBBON_Y), pts[:, 1]]
    tris = []
    for a, b in zip(rim[:-1], rim[1:]):
        lo_a, lo_b = a - (0, 0.6, 0), b - (0, 0.6, 0)
        tris += [[a, b, lo_b], [a, lo_b, lo_a]]
    return np.array(tris, dtype=np.float64).reshape(-1, 3, 3), rim


def runs(ss) -> list:
    """Every passing site's shore (``(m, 3)`` arrays at :data:`RIBBON_Y`), the longest first: where a beach can go."""
    out = []
    for s in sorted((s for s in ss if s.get("ok", True)), key=lambda s: -float(s["L"])):
        pts = np.asarray(s.get("run") or [s["start"], s["end"]], dtype=np.float64)
        out.append(np.c_[pts[:, 0], np.full(len(pts), RIBBON_Y), pts[:, 1]])
    return out


def words(site) -> str:
    """The site in words: its length, its ground, and what the engine must do for it."""
    if site is None:
        return ""
    how = (f"grafts {', '.join(site['grafted'])} (engine patch s178)" if site.get("grafted")
           else "the block's own parts")
    bank = ", the bank lowered first" if site.get("bank") else ""
    return f"a {float(site['L']):g} u beach on {site.get('ground') or 'the'} ground{bank}; {how}"


def command(mod_folder, cell, mint: str, bank=None, *, graft: bool = False, disc: int = 1,
            skip_mirror: bool = False, dry_run: bool = True, report=None) -> list:
    """The ``world-transplant --in-place`` argv (after ``python -m ff9mapkit``) for one beach."""
    c = f"{int(cell[0])},{int(cell[1])}"
    argv = ["world-transplant", "--mod-folder", str(mod_folder), "--cell", c, "--donor", c, "--in-place"]
    if bank:
        argv += ["--bank-lower", str(bank)]
    argv += ["--virgin-mint", str(mint)]
    if graft:
        argv.append("--graft-parts")
    if disc != 1:
        argv += ["--disc", str(int(disc))]
    if skip_mirror:
        argv.append("--skip-mirror")
    if dry_run:
        argv.append("--dry-run")
    if report is not None:
        argv += ["--report-json", str(report)]
    return argv


def site_command(mod_folder, site, **kw) -> list:
    """:func:`command` for a scanned site."""
    return command(mod_folder, site["block"], site["mint"], site.get("bank"), graft=bool(site.get("grafted")), **kw)


def commands(mod_folder, site, *, report=None, report4=None) -> list:
    """Accept's two calls into a draft: the disc-1 beach, then the same beach on disc 4 (module docstring)."""
    return [site_command(mod_folder, site, dry_run=False, report=report),
            site_command(mod_folder, site, disc=4, skip_mirror=True, dry_run=False, report=report4)]
