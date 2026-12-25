"""An mtime+size-keyed TOML parse cache -- ONE seam for paths that re-parse the same files.

Opening a journey in the Workspace parses ~1850 tomls for ~890 distinct files (lint loads every
campaign.toml + member field.toml, the overview loads the campaigns again, the flag-name annotator
reads every field toml a third time) -- ~60% of the open interval was tomllib re-parsing identical
bytes. This module memoizes the PARSE on ``(st_mtime_ns, st_size)`` and hands every caller a fresh
structural copy, so:

- an on-disk edit is always seen (the stat signature changes -> re-parse; the GUI's F5/refresh and
  the CLI build path stay honest -- correctness > speed);
- no two consumers ever share a parsed tree. Callers MUTATE these dicts in place
  (:func:`ff9mapkit.flags.resolve_project_flags` rewrites flag names to indices,
  :func:`ff9mapkit.campaign.apply_seed_blocks` merges seed blocks) -- a shared entry would be
  poisoned by the first lint and served rewritten to the next consumer;
- errors behave exactly like ``tomllib.load(open(p, "rb"))``: OSError / TOMLDecodeError propagate
  to the caller and are NEVER cached (a broken file is re-read every call until it parses).

The signature is read with ``os.fstat`` on the very handle that is parsed, so a cached tree always
matches the bytes it was parsed from. An edit can preserve BOTH mtime_ns and size: Linux stamps inode
times from a coarse clock (a few ms), so a same-size rewrite right after a parse kept its signature and was
served stale (`lint` read a field's old id after a 6001 -> 6500 edit; caught on the release CI's Linux run).
So the cache keeps git's RACY-CLEAN rule: a tree parsed within :data:`RACY_NS` of its file's mtime is never
served from the cache -- the file is re-read until a parse lands well after its last write.
"""
from __future__ import annotations

import os
import time
import tomllib
from threading import Lock

from . import tomltext

RACY_NS = 2 * 10 ** 9   # a file written within this of its parse can be rewritten at the same size and mtime
_lock = Lock()
_cache: "dict[str, tuple[tuple[int, int], dict, int]]" = {}   # abspath -> ((mtime_ns, size), tree, parsed at ns)


def _servable(hit, sig) -> bool:
    """The cached tree still matches ``sig`` and was parsed well after the file's last write (racy-clean)."""
    return hit is not None and hit[0] == sig and sig[0] < hit[2] - RACY_NS


def _fresh(x):
    """A structural copy of a tomllib tree: dict/list containers are rebuilt, scalars (str/int/float/
    bool/datetime) are immutable and shared. Much cheaper than copy.deepcopy (no memo, no dispatch)."""
    if isinstance(x, dict):
        return {k: _fresh(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_fresh(v) for v in x]
    return x


def load_toml(path) -> dict:
    """``tomllib.load(open(path, "rb"))``, memoized on the file's ``(st_mtime_ns, st_size)``.
    Returns a private copy per call -- callers may mutate the result freely.

    A warm hit is served STAT-FIRST: one ``os.stat``, no open. At journey scale (~1850 calls per
    open, ~2/3 of them hits) the open+fstat handshake was the cache's own overhead (~80 ms/open,
    measured 2026-07-24). A missing/unreadable file still raises OSError exactly like the open would
    have. A miss (or a signature change) falls through to the open path, which re-checks the cache
    against ``os.fstat`` of the very handle it parses -- so a cached tree always matches the bytes
    it was parsed from, and the stat-first serve introduces no staleness the fstat path didn't have
    (the one stale window remains an edit preserving BOTH mtime_ns and size)."""
    if (text := tomltext.then(path)) is not None:            # a change is being worked out on one that is not made yet
        return tomllib.loads(text)
    key = os.path.abspath(os.fspath(path))
    with _lock:
        hit = _cache.get(key)
    if hit is not None:
        st = os.stat(key)
        if _servable(hit, (st.st_mtime_ns, st.st_size)):
            return _fresh(hit[1])
    with open(key, "rb") as fh:
        st = os.fstat(fh.fileno())
        sig = (st.st_mtime_ns, st.st_size)
        with _lock:
            hit = _cache.get(key)
        if _servable(hit, sig):
            return _fresh(hit[1])
        at = time.time_ns()
        data = tomllib.load(fh)
    with _lock:
        _cache[key] = (sig, data, at)
    return _fresh(data)


def clear() -> None:
    """Drop every cached parse (tests; or bounding memory in a long-lived session)."""
    with _lock:
        _cache.clear()
