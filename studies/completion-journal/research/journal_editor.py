"""journal_editor.py -- a local browser editor for the journal's walkthrough strings.

Run it, and your browser opens on one page per walkthrough section: the game's own story steps
(with the dialogue around each), the section's rewards and rooms on one side, and the strings you
write on the other -- the section objective, a NOW-banner line per story step, each reward's
detail line -- with the 26-unit budget measured as you type. Save writes them straight into
``ff9mapkit/ff9mapkit/data/journal_catalog.toml``. It replaces reading the Markdown worksheets
(``worksheets.py``) and pasting TOML by hand; it reads the same data.

    py studies/completion-journal/research/journal_editor.py            # opens http://127.0.0.1:8765
    py studies/completion-journal/research/journal_editor.py --rescan   # re-read the install first
    py studies/completion-journal/research/journal_editor.py --no-browser --port 8800

The first start reads every field script from the install (about 30 seconds; the reward atlas,
if missing, about a minute more) and keeps the result in ``editor_reference.json`` beside this
file, so later starts are instant. That file QUOTES the game's dialogue: it is gitignored
(``research/*.json``) and checked to be before it is written. The page itself ships no game text --
it fetches it from this local server.

What a save does, in order:
  1. refuses if the catalog changed on disk since the page loaded it (reload, your edits are kept);
  2. edits only the lines that change (``catalog_text.py``: comments, alignment and line endings
     stay as they were);
  3. re-reads the result with the kit's own loader and refuses unless it is exactly the old
     catalog plus your changes (``catalog_text.verify``) -- nothing is written otherwise;
  4. keeps the previous file in ``studies/completion-journal/editor-backups/`` (gitignored, last 30);
  5. regenerates the bench field (``bench/journal_dash.field.toml``), which carries the objective
     ladder, so the bench drift test stays green;
  6. runs the catalog lint (the kit's eight laws, the atlas join, measured beats) and shows it.

Nothing is committed: the catalog is a normal file in your checkout -- review and commit it as usual.
In-game, the Journal reads its catalog at deploy time and once per game session: deploy, then restart.

The server listens on 127.0.0.1 only, and a save must carry the per-run token the page was served
with, so another web page cannot write to the catalog through it.
"""
from __future__ import annotations

import argparse
import collections
import dataclasses
import datetime
import hashlib
import http.server
import json
import os
import secrets
import subprocess
import sys
import tempfile
import threading
import webbrowser
from pathlib import Path
from urllib.parse import urlparse

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import worksheets as WS                                     # noqa: E402  (path setup + package pin)
import catalog_text as CT                                   # noqa: E402
import seed_section                                         # noqa: E402
from ff9mapkit import journalcatalog as JC                  # noqa: E402
from ff9mapkit.content import text as _text                 # noqa: E402

PAGE = _HERE / "journal_editor.html"
CACHE = _HERE / "editor_reference.json"
BACKUPS = WS._STUDY / "editor-backups"
BENCH = WS._STUDY / "bench" / "journal_dash.field.toml"
KEEP_BACKUPS = 30
CACHE_VERSION = 1


# ====================================================== the reference =====
def _sha(data) -> str:
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode("utf-8")).hexdigest()


def _scan_fingerprint() -> str:
    """The cache is stale when the scanner changes (worksheets.py) or the cache format does."""
    return _sha((_HERE / "worksheets.py").read_bytes() + f"v{CACHE_VERSION}".encode())


def _ignored(path: Path) -> bool:
    r = subprocess.run(["git", "-C", str(WS._REPO), "check-ignore", "-q", str(path)],
                       capture_output=True)
    return r.returncode == 0


def ensure_atlas() -> None:
    if WS.ATLAS.exists():
        return
    print("building the reward atlas from the install (treasure_join.py, about a minute) ...",
          file=sys.stderr)
    r = subprocess.run([sys.executable, str(_HERE / "treasure_join.py")], cwd=str(WS._PKG_ROOT))
    if r.returncode != 0 or not WS.ATLAS.exists():
        raise SystemExit("treasure_join.py failed -- run it from ff9mapkit/ to see why")


def load_reference(rescan: bool = False) -> dict:
    """``{sites, rooms, gated, battles_note, stamp}`` -- read from the cache, or scanned."""
    fp = _scan_fingerprint()
    if CACHE.exists() and not rescan:
        try:
            ref = json.loads(CACHE.read_text(encoding="utf-8"))
            if ref.get("fingerprint") == fp:
                return ref
            print("the scanner changed since the last read; reading the install again ...",
                  file=sys.stderr)
        except (OSError, ValueError):
            pass
    if not _ignored(CACHE):
        raise SystemExit(f"{CACHE} is NOT gitignored -- refusing to write game text there")
    print("reading field scripts and text from the install (about 30 seconds) ...", file=sys.stderr)
    sites, rooms, gated = WS.scan_fields(WS.load_manifest())
    note = WS.add_battles(rooms)
    ref = {"fingerprint": fp, "stamp": datetime.datetime.now().isoformat(timespec="minutes"),
           "sites": [dataclasses.asdict(s) for s in sites],
           "rooms": [dataclasses.asdict(r) for r in rooms.values()],
           "gated": [list(g) for g in gated], "battles_note": note}
    CACHE.write_text(json.dumps(ref, ensure_ascii=False), encoding="utf-8")
    return ref


class Reference:
    """The install-derived half, fixed for the server's life (the catalog half is re-read per request)."""

    def __init__(self, ref: dict):
        self.stamp = ref["stamp"]
        self.battles_note = ref.get("battles_note")
        self.sites = [WS.Site(**d) for d in ref["sites"]]
        self.rooms = {r["field"]: WS.Room(**r) for r in ref["rooms"]}
        self.sites_by_value = collections.defaultdict(list)
        for s in self.sites:
            self.sites_by_value[s.value].append(s)
        self.values = sorted(self.sites_by_value)
        self.gated = WS.anchor_gated([tuple(g) for g in ref["gated"]], self.values)
        self.room_names = WS.load_manifest()
        atlas = json.loads(WS.ATLAS.read_text(encoding="utf-8"))
        self.atlas = atlas
        self.events = atlas["events"]
        self.events_by_bit = {ev["bit"]: ev for ev in self.events}

    def emit_row(self, bit: int, section: str) -> str:
        ev = self.events_by_bit.get(bit)
        if ev is None:
            raise CT.CatalogFormatError(f"bit {bit} is not in the reward atlas")
        return seed_section.emit(ev, section)


# ======================================================== the catalog =====
def read_catalog_text() -> str:
    return WS.CATALOG.read_bytes().decode("utf-8")      # bytes: keep CRLF exactly


def load_text(text: str) -> tuple:
    """``journalcatalog.load_catalog`` over a string (the kit's own loader, so a save is judged by
    the reader the build uses)."""
    fd, tmp = tempfile.mkstemp(suffix=".toml")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        return JC.load_catalog(tmp)
    finally:
        os.unlink(tmp)


def lint(ref: Reference, catalog: tuple) -> list:
    sections, entries, deferred = catalog
    probs = list(JC.lint_catalog(sections, entries, deferred))
    probs += JC.lint_against_atlas(entries, ref.atlas, deferred)
    probs += WS.gate_beats(sections, ref.values)
    return probs


def _entry_json(e) -> dict:
    return {"id": e.id, "section": e.section, "category": e.category, "title": e.title,
            "detail": e.detail, "latch": e.latch, "item": e.item, "gil": e.gil, "th": e.th,
            "missable": e.missable, "verify": e.verify, "provenance": e.provenance,
            "manual": e.manual, "counter": e.counter, "inventory": e.inventory,
            "window": list(e.window) if e.window else None, "source": e.source}


def build_state(ref: Reference) -> dict:
    """Everything the page shows, from the cached reference plus the catalog as it is NOW."""
    raw = read_catalog_text()
    catalog = load_text(raw)
    sections, entries, deferred = catalog
    mains = WS.main_sections(sections)
    placements = WS.place_rewards(ref.events, sections, entries, ref.sites, ref.room_names, deferred)
    visits = WS.visit_rooms(ref.rooms, ref.sites, mains, ref.room_names)
    entries_by_sec = collections.defaultdict(list)
    for e in entries:
        entries_by_sec[e.section].append(e)
    rooms = ref.rooms

    def room_ref(f):
        return [f, rooms[f].name if f in rooms else ref.room_names.get(f, "?")]

    rewards = {}
    for bit, p in placements.items():
        ev = ref.events_by_bit[bit]
        notes = []
        if ev.get("story_gate_suspect"):
            notes.append("may be a story gate")
        rewards[bit] = {
            "bit": bit, "label": "; ".join(WS.reward_label(r) for r in ev["rewards"]),
            "category": seed_section.category_of(ev),
            "rooms": [room_ref(f) for f in sorted(set(ev["fields"]))],
            "th": ev.get("th", 0), "primary": p.primary, "others": p.others, "how": p.how,
            "deferred_from": p.deferred_from, "catchup": bit in JC.CATCHUP_BITS, "notes": notes}

    out_secs = []
    for sec in sections:
        values = [] if sec.side else [v for v in ref.values if sec.id in WS.section_of_value(v, mains)]
        sec_fields = set(visits.get(sec.id, ()))
        steps = []
        for v in values:
            vsites = ref.sites_by_value[v]
            rooms_here = sorted({(s.field, s.room) for s in vsites})
            sec_fields.update(f for f, _ in rooms_here)
            groups = {}
            for s in sorted(vsites, key=lambda s: (s.field, s.entry, s.func, s.off)):
                g = groups.setdefault((s.field, s.entry, s.func, tuple(s.before), tuple(s.after)),
                                      {"field": s.field, "room": s.room, "entry": s.entry,
                                       "tag": s.tag, "conds": [], "before": s.before,
                                       "after": s.after})
                cond = (", ".join(s.guards) if s.guards else "no condition proven") + \
                       (" (when the handler was set up)" if s.armed else "")
                if cond not in g["conds"]:
                    g["conds"].append(cond)
            here = sorted(ref.gated.get(v, ()), key=lambda t: (t[3] - t[2], t[0]))
            sec_fields.update(t[0] for t in here[:WS.GATED_LINES])
            steps.append({"value": v, "rooms": [list(r) for r in rooms_here],
                          "groups": list(groups.values()),
                          "gated": [{"field": f, "room": n, "lo": lo, "hi": hi, "line": q}
                                    for f, n, lo, hi, q in here]})
        mine = [p for p in placements.values() if p.primary == sec.id]
        order = {e.latch: i for i, e in enumerate(entries_by_sec.get(sec.id, ()))}
        mine.sort(key=lambda p: (order.get(p.bit, 1 << 20), ref.events_by_bit[p.bit]["fields"][0], p.bit))
        for p in mine:
            sec_fields.update(ref.events_by_bit[p.bit]["fields"])
        defer_out = [{"bit": d.bit, "to": placements[d.bit].primary, "why": d.why}
                     for d in deferred if d.bit in placements
                     and placements[d.bit].deferred_from == sec.id]
        out_secs.append({
            "id": sec.id, "disc": sec.disc, "title": sec.title, "side": sec.side,
            "enter": sec.sc_enter, "leave": sec.sc_leave, "objective": sec.objective,
            "beats": [list(b) for b in sec.beats], "steps": steps,
            "rewards": [p.bit for p in mine], "defer_out": defer_out,
            "rows": [e.id for e in entries_by_sec.get(sec.id, ())],
            "rooms": [{"field": f, "name": rooms[f].name, "windows": rooms[f].windows,
                       "scripted": rooms[f].scripted, "random": rooms[f].random}
                      for f in sorted(sec_fields) if f in rooms]})

    return {
        "catalog_path": str(WS.CATALOG), "sha": _sha(raw), "reference_stamp": ref.stamp,
        "battles_note": ref.battles_note,
        "sections": out_secs,
        "entries": {e.id: _entry_json(e) for e in entries},
        "deferred": {str(d.bit): d.why for d in deferred},
        "rewards": {str(b): r for b, r in rewards.items()},
        "unplaced": sorted(b for b, p in placements.items() if p.primary is None),
        "lint": lint(ref, catalog),
        "measure": {"glyphs": _text._GLYPH_W, "default": _text._DEFAULT_GLYPH_W,
                    "name_tags": sorted(_text._NAME_TAGS),
                    "budget": JC.DETAIL_BUDGET, "title_budget": JC.TITLE_BUDGET},
    }


# =========================================================== saving =====
class SaveRefused(Exception):
    def __init__(self, status: int, message: str, problems=()):
        super().__init__(message)
        self.status, self.message, self.problems = status, message, list(problems)


def regenerate_bench() -> str:
    """Rewrite the bench field from the saved catalog in a FRESH interpreter -- ``journalfield``
    reads the objective ladder once, at import, so this process's copy is stale after a save."""
    if not BENCH.exists():
        return "not in this checkout"
    code = ("import sys, ff9mapkit, pathlib; "
            "p = pathlib.Path(ff9mapkit.__file__).resolve(); "
            f"assert p.is_relative_to(pathlib.Path({str(WS._PKG_ROOT)!r}).resolve()), p; "
            "from ff9mapkit import journalfield as JF; "
            "sys.stdout.buffer.write(JF.bench_toml().encode('utf-8'))")
    r = subprocess.run([sys.executable, "-c", code], cwd=str(WS._PKG_ROOT), capture_output=True)
    if r.returncode != 0:
        return "FAILED: " + r.stderr.decode("utf-8", "replace").strip().splitlines()[-1]
    new = r.stdout.decode("utf-8")
    old = BENCH.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in old else "\n"
    if old.replace("\r\n", "\n") == new:
        return "unchanged"
    BENCH.write_bytes(new.replace("\n", eol).encode("utf-8"))
    return "regenerated"


def _backup(raw: str) -> Path:
    BACKUPS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    dest = BACKUPS / f"journal_catalog.{stamp}.toml"
    dest.write_bytes(raw.encode("utf-8"))
    olds = sorted(BACKUPS.glob("journal_catalog.*.toml"))
    for p in olds[:-KEEP_BACKUPS]:
        p.unlink()
    return dest


_SAVE_LOCK = threading.Lock()


def save(ref: Reference, sha: str, changes: dict) -> dict:
    with _SAVE_LOCK:
        raw = read_catalog_text()
        if _sha(raw) != sha:
            raise SaveRefused(409, "The catalog changed on disk since this page loaded it.")
        before = load_text(raw)
        try:
            new = CT.apply_changes(raw, changes, ref.emit_row)
        except (CT.CatalogFormatError, KeyError, ValueError, TypeError) as exc:
            raise SaveRefused(422, f"Could not apply the changes: {exc}")
        if new == raw:
            return {"written": False, "bench": "unchanged", "backup": None}
        try:
            after = load_text(new)
        except Exception as exc:                            # noqa: BLE001 -- report, never write
            raise SaveRefused(422, f"The edited catalog would not load: {exc}")
        probs = CT.verify(before, after, changes)
        if probs:
            raise SaveRefused(422, "The edited catalog did not re-read as exactly your changes; "
                                   "nothing was written.", probs)
        if not _ignored(BACKUPS / "probe.toml"):
            raise SaveRefused(500, f"{BACKUPS} is not gitignored; refusing to write backups there")
        backup = _backup(raw)
        tmp = WS.CATALOG.with_name(WS.CATALOG.name + ".saving")
        tmp.write_bytes(new.encode("utf-8"))
        os.replace(tmp, WS.CATALOG)
        bench = regenerate_bench()
        return {"written": True, "bench": bench, "backup": str(backup)}


# =========================================================== serving =====
class Handler(http.server.BaseHTTPRequestHandler):
    ref: Reference = None
    token: str = ""
    hosts: set = set()

    def log_message(self, fmt, *args):            # quiet: one line per save, nothing per GET
        pass

    def _send(self, status: int, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _host_ok(self) -> bool:
        # a DNS-rebinding page arrives with ITS host name; only our own address is served
        return self.headers.get("Host", "") in self.hosts

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, {"error": "unknown host"})
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            html = PAGE.read_text(encoding="utf-8").replace("__EDITOR_TOKEN__", self.token)
            return self._send(200, html.encode("utf-8"), "text/html; charset=utf-8")
        if path == "/api/state":
            try:
                return self._send(200, build_state(self.ref))
            except Exception as exc:                        # noqa: BLE001
                return self._send(500, {"error": f"could not read the catalog: {exc}"})
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        if not self._host_ok() or self.headers.get("X-Editor-Token") != self.token:
            return self._send(403, {"error": "this page is not the one the editor served"})
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except ValueError:
            return self._send(400, {"error": "bad JSON"})
        path = urlparse(self.path).path
        if path == "/api/measure":
            return self._send(200, {"widths": [_text.measure(str(t)) for t in body.get("texts", ())]})
        if path == "/api/save":
            try:
                res = save(self.ref, body.get("sha", ""), body.get("changes") or {})
            except SaveRefused as exc:
                return self._send(exc.status, {"error": exc.message, "problems": exc.problems})
            stamp = datetime.datetime.now().strftime("%H:%M:%S")
            print(f"[{stamp}] saved {WS.CATALOG.name}" if res["written"] else f"[{stamp}] no change",
                  f"(bench {res['bench']})", file=sys.stderr)
            res["state"] = build_state(self.ref)
            return self._send(200, res)
        return self._send(404, {"error": "not found"})


def serve(ref: Reference, port: int, open_browser: bool) -> None:
    server = None
    for p in ([port] + list(range(port + 1, port + 11)) if port else [0]):
        try:
            server = http.server.ThreadingHTTPServer(("127.0.0.1", p), Handler)
            break
        except OSError:
            continue
    if server is None:
        raise SystemExit(f"no free port from {port} to {port + 10}; pass --port")
    real = server.server_address[1]
    Handler.ref = ref
    Handler.token = secrets.token_urlsafe(24)
    Handler.hosts = {f"127.0.0.1:{real}", f"localhost:{real}"}
    url = f"http://127.0.0.1:{real}/"
    print(f"journal editor: {url}  (editing {WS.CATALOG})", file=sys.stderr)
    print("stop it with Ctrl+C", file=sys.stderr)
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=8765, help="first port to try (0 = any free port)")
    ap.add_argument("--rescan", action="store_true", help="re-read the install instead of the cache")
    ap.add_argument("--no-browser", action="store_true", help="do not open a browser tab")
    a = ap.parse_args(argv)
    ensure_atlas()
    ref = Reference(load_reference(rescan=a.rescan))
    build_state(ref)                                        # fail now, not on the first page load
    serve(ref, a.port, not a.no_browser)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
