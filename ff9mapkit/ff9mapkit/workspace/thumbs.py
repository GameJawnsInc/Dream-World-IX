"""Field background THUMBNAILS for the Workspace -- the first place the GUI shows the actual art.

A tiny service with a strict contract:

- ``cached(member)`` -- the ready thumbnail PNG path (or None), instant, GUI-thread safe.
- ``request(member, project_toml, real_id)`` -- returns the cached path if fresh, else enqueues a build on
  the ONE worker thread and returns None; ``ready(member, png)`` fires (queued) when a build lands.

Source fallback chain (mirrors what import modes leave on disk -- see extract.py):

1. the project's own ``background.png`` (BG-borrow / editable / lightweight projects write it) -- game-free;
2. an install-side composite of the donor real field (``extract.compose_background``, camera 0, no
   footprint) -- needs the game + UnityPy; the first-ever call may build the field index (~1-2 min), so it
   NEVER runs on the GUI thread, and the in-process bundle cache keeps later fields cheap.

Native/verbatim projects have no ``background.png`` (their atlas.png is tile-packed -- unusable raw), so
they resolve via their donor id (tier 2). Thumbs are scaled to :data:`THUMB_W` and disk-cached under
``provision.cache_dir()/thumbs`` (per-user / gitignored -- composited PNGs are SE-derived art and must
never land in a shareable project folder). Every failure is swallowed into an in-memory MISS so a machine
without the game degrades to no-image, and never retries in a click loop.

Disable with ``FF9MAPKIT_NO_THUMBS=1`` (the smoke does -- no worker threads in headless self-tests).
"""

from __future__ import annotations

import collections
import hashlib
import os
import queue
import tempfile
import threading
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from .. import provision

THUMB_W = 360                                   # cached thumbnail width (px) -- Inspector-sized; Map scales down


def enabled() -> bool:
    return os.environ.get("FF9MAPKIT_NO_THUMBS", "") not in ("1", "true", "yes")


def _cache_dir() -> Path:
    return provision.cache_dir() / "thumbs"


def _project_background(project_toml) -> Path | None:
    """The project-local composite an import wrote beside ``project_toml`` (best-effort everywhere it's
    written, so it may legitimately not exist)."""
    if not project_toml:
        return None
    p = Path(project_toml).parent / "background.png"
    return p if p.is_file() else None


def _key_for(source_png: Path | None, real_id) -> str | None:
    """The cache-file stem: a project PNG keys on its identity+mtime+size (repaints refresh); a real-field
    composite keys on the id (the game art is static)."""
    if source_png is not None:
        st = source_png.stat()
        h = hashlib.sha1(str(source_png.resolve()).encode("utf-8")).hexdigest()[:12]
        return f"proj_{h}_{st.st_mtime_ns}_{st.st_size}"
    if real_id is not None:
        return f"real_{int(real_id)}"
    return None


def _scale_to_cache(src_png: Path, out_png: Path) -> Path:
    """Down-scale ``src_png`` to :data:`THUMB_W` and write the cache PNG (atomic-ish: tmp then replace)."""
    from PIL import Image
    im = Image.open(src_png).convert("RGB")
    if im.width > THUMB_W:
        im = im.resize((THUMB_W, max(1, round(im.height * THUMB_W / im.width))), Image.LANCZOS)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_png.with_suffix(".tmp.png")
    im.save(tmp, "PNG", optimize=True)
    tmp.replace(out_png)
    return out_png


def build_thumb(project_toml, real_id) -> Path | None:
    """Synchronously produce (or reuse) the cached thumbnail for a field. Pure worker logic -- no Qt.
    Returns the PNG path, or None when no source is available (no project art + no id / no install)."""
    src = _project_background(project_toml)
    key = _key_for(src, real_id)
    if key is None:
        return None
    out = _cache_dir() / f"{key}.png"
    if out.is_file():
        return out
    if src is not None:
        png = _scale_to_cache(src, out)
        stale_prefix = key.rsplit("_", 2)[0]       # proj_<hash> -- older mtime/size variants of the SAME
        for old in _cache_dir().glob(f"{stale_prefix}_*.png"):     # source are dead weight: prune them
            if old != out:
                try:
                    old.unlink()
                except OSError:
                    pass
        return png
    # install-side composite of the real/donor field (slow-once; bundle cache keeps siblings cheap).
    # env_lock serializes against any GUI-thread reader of the same cached UnityPy environments (the SPS
    # detail preview) -- their SerializedFile readers are stateful and not thread-safe.
    from .. import extract
    with tempfile.TemporaryDirectory(prefix="ff9-thumb-") as td:
        full = Path(td) / "full.png"
        # camera 0 keeps multi-camera fields clean (index None jams every overlay onto one canvas)
        with extract.env_lock:
            ok = extract.compose_background(str(int(real_id)), full, draw_footprint=False, camera_index=0)
        if ok is None:
            return None
        return _scale_to_cache(full, out)


def cached_thumb_fast(project_toml, real_id) -> Path | None:
    """The cached thumbnail PNG if the DISK already has it -- a key derivation + one stat, no PIL, no
    compose, GUI-thread safe. The services' warm fast path: without it a disk-cached thumb still paid a
    worker round-trip per session (enqueue -> build_thumb's is_file -> queued signal) before any icon
    showed. Returns None on anything less than a ready file (the worker owns the slow path)."""
    try:
        key = _key_for(_project_background(project_toml), real_id)
        if key is None:
            return None
        out = _cache_dir() / f"{key}.png"
        return out if out.is_file() else None
    except OSError:
        return None


# ---------------------------------------------------------------- 3D model previews (the Models tab)
# The pure cache/render logic is Qt-free in models/thumbcache.py (the Info Hub + the catalog pickers
# read the cache tk-free); re-exported here so the Workspace side keeps one import site.
from ..models.thumbcache import (MODEL_THUMB, build_model_thumb, cached_png,   # noqa: F401,E402
                                 model_thumb_meta, model_thumb_paths)

_GEO_IDS = None                                  # lazy {GEO name -> id} for the model services' disk reads


def _geo_id(name):
    """GEO name -> id via ONE lazily-built map (catalog.model(name) is a linear scan -- per-row lookups
    from a 2000-row refill would be O(n^2))."""
    global _GEO_IDS
    if _GEO_IDS is None:
        from .. import catalog
        _GEO_IDS = {m.name: m.id for m in catalog.all_models()}
    return _GEO_IDS.get(name)


class ThumbService(QObject):
    """The Workspace-side async wrapper: one daemon worker drains a queue of (member, toml, real_id) and
    emits ``ready(member, png_path)`` for each success. Failures are remembered as misses (no re-try storm);
    ``invalidate()`` clears the misses (e.g. after F5 / a re-import).

    A second, lower-priority BULK lane (:meth:`request_many`) is the field card picker's "Render all":
    the worker takes from it only when nobody is waiting on an interactive request -- the same lane,
    and the same contract, as :class:`ModelThumbService`'s."""

    ready = Signal(str, str)
    missed = Signal(str)                         # (member) -- a build landed as a MISS (queued); lets a
                                                 # bulk-progress line tick on the fields that have no art

    _WAKE = object()                             # a queue sentinel: "the bulk lane has work, stop waiting"

    def __init__(self, parent=None):
        super().__init__(parent)
        self._q = queue.Queue()
        self._bulk = collections.deque()         # (member, toml, real_id) jobs; _bulk_set is the truth
        self._bulk_set = set()                   # (a promoted or cancelled member's deque entry is skipped)
        self._done = {}                          # member -> png path (str)
        self._miss = set()                       # members that resolved to no-source/no-install
        self._pending = set()
        self._gen = 0                            # bumped by invalidate(): in-flight results older than the
        self._lock = threading.Lock()            # bump are DROPPED (they may have read pre-refresh art)
        self._worker = None
        self._holds = 0                          # hold()/release() depth -- builds pause while > 0
        self._gate = threading.Event()           # cleared while held; _drain blocks on it between builds
        self._gate.set()

    # ---- GUI-thread API ----
    def cached(self, member) -> str | None:
        return self._done.get(member)

    def hold(self):
        """Pause BUILDS (counted -- pair with :meth:`release`). While held, request() still answers warm
        cache hits instantly and still enqueues cold members, but the worker neither starts nor picks up
        the next build -- so a long GUI-thread interval (a journey/campaign open) is not taxed for the
        GIL by UnityPy/PIL work on this thread. An already-IN-FLIGHT build finishes (bounded: one)."""
        with self._lock:
            self._holds += 1
            self._gate.clear()

    def release(self):
        """Undo one hold(); at depth 0 resume builds, starting the worker if requests queued meanwhile.
        A hold with no matching release parks the queue forever -- callers pair via a timer they own."""
        with self._lock:
            self._holds = max(0, self._holds - 1)
            if self._holds == 0:
                self._gate.set()
                if not self._q.empty() or self._bulk_set:
                    self._start_worker_locked()

    def request(self, member, project_toml, real_id) -> str | None:
        """The cached path (instant) or None; a None ENQUEUES a background build unless it's a known miss."""
        if not enabled():
            return None
        png = self._done.get(member)
        if png:
            return png
        # warm disk fast path: a previously-built thumb answers with one stat, no worker round-trip
        # (campaign open used to enqueue EVERY member and wait for the queued ready() burst).
        fast = cached_thumb_fast(project_toml, real_id)
        if fast is not None:
            with self._lock:
                self._done[member] = str(fast)
            return str(fast)
        # enqueue + worker liveness under ONE lock: the worker only retires (sets _worker = None) under the
        # same lock after a final empty-queue check, so a put can never be stranded by a dying worker.
        with self._lock:
            if member in self._bulk_set:         # waiting in the bulk lane -> somebody wants it NOW
                self._bulk_set.discard(member)
            elif member in self._miss or member in self._pending:
                return None
            self._pending.add(member)
            self._q.put((member, str(project_toml) if project_toml else None, real_id))
            self._start_worker_locked()
        return None

    def request_many(self, jobs) -> int:
        """Queue background builds for MANY ``(member, project_toml, real_id)`` jobs behind every
        interactive :meth:`request` -> how many were actually queued. Already-built (memory or warm
        disk), known-miss and already-pending members are skipped. The field card picker's "Render
        all": a cold composite is seconds each, so this is minutes of work, done once per checkout."""
        if not enabled():
            return 0
        fresh = []
        for member, toml, real_id in jobs:
            if member in self._done:
                continue
            fast = cached_thumb_fast(toml, real_id)
            if fast is not None:                 # warm on disk: answered, nothing to build
                with self._lock:
                    self._done[member] = str(fast)
                continue
            fresh.append((member, str(toml) if toml else None, real_id))
        added = 0
        with self._lock:
            for job in fresh:
                member = job[0]
                if member in self._miss or member in self._pending:
                    continue
                self._pending.add(member)
                self._bulk_set.add(member)
                self._bulk.append(job)
                added += 1
            if added:
                self._q.put(self._WAKE)          # a worker parked in get(timeout) must not sit it out
                self._start_worker_locked()
        return added

    def bulk_pending(self) -> int:
        """How many bulk-lane builds are still waiting (0 = the warm-up is finished or was never run)."""
        with self._lock:
            return len(self._bulk_set)

    def cancel_bulk(self) -> int:
        """Drop everything still waiting in the bulk lane -> how many were dropped. The build in
        flight finishes (bounded: one); interactive requests are untouched."""
        with self._lock:
            n = len(self._bulk_set)
            self._pending -= self._bulk_set
            self._bulk_set.clear()
            self._bulk.clear()
        return n

    def invalidate(self, member=None):
        """Forget results/misses/pendings (one member, or all) so the next request re-resolves -- F5's
        analogue. Bumps the generation so an IN-FLIGHT build (which may have read the old art) is dropped
        instead of landing stale over the fresh state."""
        with self._lock:
            self._gen += 1
            if member is None:
                self._done.clear()
                self._miss.clear()
                self._pending.clear()
                self._bulk_set.clear()
                self._bulk.clear()
            else:
                self._done.pop(member, None)
                self._miss.discard(member)
                self._pending.discard(member)
                self._bulk_set.discard(member)

    # ---- worker ----
    def _start_worker_locked(self):
        """Start the worker if none is alive and nothing holds it (caller holds ``_lock``). Held:
        :meth:`release` starts it instead."""
        if self._worker is None and self._holds == 0:
            self._worker = threading.Thread(target=self._drain, name="ff9-thumbs", daemon=True)
            self._worker.start()

    def _next_job(self):
        """The next ``(member, toml, real_id)`` to build, or None to retire. INTERACTIVE FIRST: the bulk
        lane is only read when the queue is empty, and only blocked on when both are."""
        while True:
            try:
                job = self._q.get_nowait()
            except queue.Empty:
                job = None
            if job is None:
                with self._lock:
                    while self._bulk:
                        cand = self._bulk.popleft()
                        if cand[0] in self._bulk_set:     # not promoted, not cancelled
                            self._bulk_set.discard(cand[0])
                            job = cand
                            break
            if job is None:
                try:
                    job = self._q.get(timeout=2.0)
                except queue.Empty:
                    with self._lock:              # retire ATOMICALLY vs request(): re-check under the lock
                        if self._q.empty() and not self._bulk_set:
                            self._worker = None   # published before death -> the next request starts fresh
                            return None
                    continue                      # a put landed in the gap -> keep draining
            if job is self._WAKE:
                continue
            return job

    def _drain(self):
        while True:
            job = self._next_job()
            if job is None:
                return
            member, toml, real_id = job
            self._gate.wait()                     # held (a project open in progress) -> pause between
            with self._lock:                      # builds; gen snapshots AFTER the wait, so an invalidate
                gen = self._gen                   # during the pause still yields a fresh-enough build
                if member not in self._pending:   # cancelled (or invalidated) while it waited its turn
                    continue
            try:
                png = build_thumb(toml, real_id)
            except Exception:   # noqa: BLE001  (no install / bad art / anything) -> a remembered miss
                png = None
            with self._lock:
                if gen != self._gen:              # invalidated mid-build: the result may be stale -> drop
                    self._pending.discard(member)
                    continue
                self._pending.discard(member)
                if png is None:
                    self._miss.add(member)
                else:
                    self._done[member] = str(png)
            try:
                if png is not None:
                    self.ready.emit(member, str(png))   # queued into the GUI thread
                else:
                    self.missed.emit(member)
            except RuntimeError:                  # the service's C++ half died (app exit) -- stop quietly
                return


class ModelThumbService(QObject):
    """Async 3D-model preview renders for the Models tab -- the same contract + locking discipline as
    :class:`ThumbService` (cached/request/ready/invalidate, one daemon worker, remembered misses,
    generation-dropped in-flight results), keyed by GEO NAME. The worker keeps the p0data bundles +
    the p0data5 env alive between renders (``self._ctx``, worker-thread-confined), so a browse session
    pays the bundle load once. A model whose prefab isn't on disc (the model DB lists some ids the
    install never shipped) lands as a remembered miss -- the list shows it un-thumbnailed."""

    ready = Signal(str, str)                     # (geo name, png path)
    missed = Signal(str)                         # (geo name) -- a build landed as a MISS (queued); the
                                                 # Models tab checks the sidecar for the no-geometry filter

    _WAKE = object()                             # a queue sentinel: "the bulk lane has work, stop waiting"
    _THREAD = "ff9-model-thumbs"                 # the worker thread's name (a subclass names its own)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._q = queue.Queue()
        # THE BULK LANE ("render every preview"): names the worker takes ONLY when the interactive
        # queue is empty, so a 400-model warm-up never sits in front of the model somebody just
        # clicked. _bulk_set is the truth (a promoted or cancelled name leaves the set and its stale
        # deque entry is skipped on pop).
        self._bulk = collections.deque()
        self._bulk_set = set()
        self._done = {}                          # geo name -> png path (str)
        self._miss = set()
        self._pending = set()
        self._disk_miss = set()                  # names whose DISK probe came back empty (skip re-stats)
        self._gen = 0
        self._lock = threading.Lock()
        self._worker = None
        self._holds = 0                          # hold()/release() depth -- builds pause while > 0
        self._gate = threading.Event()           # cleared while held; _drain blocks on it between builds
        self._gate.set()
        self._ctx = {}                           # p0data bundle cache; touched ONLY by the worker thread

    # ---- GUI-thread API ----
    def hold(self):
        """Pause RENDERS (counted -- same contract as :meth:`ThumbService.hold`). The one that matters
        most here: the Models tab enqueues its top-of-list batch at Workspace CONSTRUCTION, so on a cold
        cache the first render's UnityPy import + p0data bundle loads (~2s of GIL-heavy work) used to
        race the startup journey open and inflate it ~3x."""
        with self._lock:
            self._holds += 1
            self._gate.clear()

    def release(self):
        """Undo one hold(); at depth 0 resume renders (same contract as :meth:`ThumbService.release`)."""
        with self._lock:
            self._holds = max(0, self._holds - 1)
            if self._holds == 0:
                self._gate.set()
                if self._worker is None and not self._q.empty():
                    self._worker = threading.Thread(target=self._drain, name=self._THREAD,
                                                    daemon=True)
                    self._worker.start()

    def cached(self, name) -> str | None:
        """The ready preview path -- in-memory, or the WARM DISK cache (one stat, memoized both ways).
        Without the disk read, every prior session's renders re-queued through the worker before a
        single list icon showed; now a warm cache paints on the first refill."""
        png = self._done.get(name)
        if png:
            return png
        if not enabled() or name in self._disk_miss:
            return None
        disk = self._disk_png(name)
        with self._lock:
            if disk:
                self._done[name] = disk
            else:
                self._disk_miss.add(name)
        return disk

    # ---- the two hooks a sibling service overrides (BattleCardService: same queue, other art) ----
    def _disk_png(self, name) -> str | None:
        """The WARM DISK cache's PNG for ``name`` (a stat, GUI-thread safe), or None."""
        gid = _geo_id(name)
        return cached_png(gid) if gid is not None else None

    def _build(self, name) -> str | None:
        """Render ``name`` on the WORKER thread (``self._ctx`` is the worker's own) -> its PNG path, or None."""
        return build_model_thumb(name, self._ctx)

    def request(self, name) -> str | None:
        """The cached path (instant) or None; a None ENQUEUES a background render unless it's a known
        miss. Same worker-liveness discipline as ThumbService.request (enqueue + start under one lock)."""
        if not enabled():
            return None
        png = self.cached(name)
        if png:
            return png
        with self._lock:
            if name in self._bulk_set:           # waiting in the bulk lane -> somebody wants it NOW
                self._bulk_set.discard(name)
            elif name in self._miss or name in self._pending:
                return None
            self._pending.add(name)
            self._q.put(name)
            if self._worker is None and self._holds == 0:   # held: release() starts the worker instead
                self._worker = threading.Thread(target=self._drain, name=self._THREAD, daemon=True)
                self._worker.start()
        return None

    def request_many(self, names) -> int:
        """Queue background renders for MANY models behind every interactive :meth:`request` -> how
        many were actually queued (already-cached, known-miss and already-pending names are skipped).
        The warm-the-whole-catalog lane: ~0.2s a model, a few minutes for all of them, once."""
        if not enabled():
            return 0
        fresh = [n for n in names if self.cached(n) is None]
        added = 0
        with self._lock:
            for name in fresh:
                if name in self._miss or name in self._pending:
                    continue
                self._pending.add(name)
                self._bulk_set.add(name)
                self._bulk.append(name)
                added += 1
            if added:
                self._q.put(self._WAKE)          # a worker parked in get(timeout) must not sit it out
                if self._worker is None and self._holds == 0:
                    self._worker = threading.Thread(target=self._drain, name=self._THREAD,
                                                    daemon=True)
                    self._worker.start()
        return added

    def bulk_pending(self) -> int:
        """How many bulk-lane renders are still waiting (0 = the warm-up is finished or was never run)."""
        with self._lock:
            return len(self._bulk_set)

    def cancel_bulk(self) -> int:
        """Drop everything still waiting in the bulk lane -> how many were dropped. The render in
        flight finishes (bounded: one); interactive requests are untouched."""
        with self._lock:
            n = len(self._bulk_set)
            self._pending -= self._bulk_set
            self._bulk_set.clear()
            self._bulk.clear()
        return n

    def invalidate(self, name=None):
        with self._lock:
            self._gen += 1
            if name is None:
                self._done.clear()
                self._miss.clear()
                self._pending.clear()
                self._disk_miss.clear()
                self._bulk_set.clear()
                self._bulk.clear()
            else:
                self._done.pop(name, None)
                self._miss.discard(name)
                self._pending.discard(name)
                self._disk_miss.discard(name)

    # ---- worker ----
    def _next_job(self):
        """The next name to render, or None to retire. INTERACTIVE FIRST: the bulk lane is only read
        when the queue is empty, and only blocked on when both are."""
        while True:
            try:
                name = self._q.get_nowait()
            except queue.Empty:
                name = None
            if name is None:
                with self._lock:
                    while self._bulk:
                        cand = self._bulk.popleft()
                        if cand in self._bulk_set:        # not promoted, not cancelled
                            self._bulk_set.discard(cand)
                            name = cand
                            break
            if name is None:
                try:
                    name = self._q.get(timeout=2.0)
                except queue.Empty:
                    with self._lock:
                        if self._q.empty() and not self._bulk_set:
                            self._worker = None
                            return None
                    continue
            if name is self._WAKE:
                continue
            return name

    def _drain(self):
        while True:
            name = self._next_job()
            if name is None:
                return
            self._gate.wait()                     # held (a project open in progress) -> pause between
            with self._lock:                      # renders; gen snapshots AFTER the wait (see ThumbService)
                gen = self._gen
                if name not in self._pending:     # cancelled (or invalidated) while it waited its turn
                    continue
            try:
                png = self._build(name)
            except Exception:   # noqa: BLE001  (no install / no prefab on disc / anything) -> a miss
                png = None
            with self._lock:
                if gen != self._gen:
                    self._pending.discard(name)
                    continue
                self._pending.discard(name)
                if png is None:
                    self._miss.add(name)
                else:
                    self._done[name] = str(png)
            try:
                if png is not None:
                    self.ready.emit(name, str(png))   # queued into the GUI thread
                else:
                    self.missed.emit(name)            # the no-geometry filter reads the sidecar on this
            except RuntimeError:                  # the service's C++ half died (app exit) -- stop quietly
                return


class BattleCardService(ModelThumbService):
    """Async battle CARDS for the Fork-a-battle pickers (:mod:`.battlecards`) and the Battle tab's previews --
    the model service's queue, lanes, holds and signals, over :mod:`ff9mapkit.battle.cardart`. Members:

    * ``bbg:BBG_B013`` -- a real background's card; ``scene:EF_R007`` -- a real scene's card;
    * ``proj:<battle.toml path>`` -- the card of the battle a project builds (its own .fbx + PNGs + forked
      enemies). Its cache name follows its inputs' mtimes, so it is never memoized: every ask re-reads the
      disk (a few stats), and a re-export or a repaint is simply asked for again;
    * ``plan:<battle.toml path>`` -- the project's floor plan for the formation view (never memoized either);
    * ``geo:GEO_MON_B3_001`` -- one model's preview (the Models tab's own cache), for an enemy slot.

    ONE service, one worker, one ``ctx`` for every kind, so p0data2 is loaded once whoever asks first."""

    _THREAD = "ff9-battle-cards"

    def _forget(self, name):
        """Drop what the service REMEMBERS about a project card (its last path, its last miss) -- never the
        generation, which would discard every other render in flight."""
        with self._lock:
            self._done.pop(name, None)
            self._miss.discard(name)
            self._disk_miss.discard(name)

    _FOLLOWS_INPUTS = ("proj:", "plan:")       # members whose cache name follows the project's files

    def cached(self, name) -> str | None:
        if name.startswith(self._FOLLOWS_INPUTS):
            self._forget(name)
        return super().cached(name)

    def request(self, name) -> str | None:
        if name.startswith(self._FOLLOWS_INPUTS):
            self._forget(name)
        return super().request(name)

    def _disk_png(self, name) -> str | None:
        from ..battle import cardart
        kind, _sep, what = name.partition(":")
        if kind == "bbg":
            return cardart.cached_bbg_card(what)
        if kind == "scene":
            return cardart.cached_scene_card(what)
        if kind == "proj":
            return cardart.cached_project_card(what)
        if kind == "plan":
            from ..battle import formation
            hit = formation.cached_map(what)
            return hit[0] if hit else None
        if kind == "geo":
            gid = _geo_id(what)
            return cached_png(gid) if gid is not None else None
        return None

    def _build(self, name) -> str | None:
        from ..battle import cardart
        kind, _sep, what = name.partition(":")
        if kind == "bbg":
            return cardart.build_bbg_card(what, self._ctx)
        if kind == "scene":
            return cardart.build_scene_card(what, self._ctx)
        if kind == "proj":
            return cardart.build_project_card(what, self._ctx)
        if kind == "plan":
            from ..battle import formation
            return formation.build_map(what, self._ctx)
        if kind == "geo":
            return build_model_thumb(what, self._ctx.setdefault("models", {}))
        return None
