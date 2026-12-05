"""The history's pending step in ONE file (C37, lane P): a wide step's before-images go into ``before.pack`` (step.json's
``images``: each one's sha-256, and ``pack``: its offset and length) instead of one file each, and every law the
history was hardened with still holds on it.

* THE COMMITTED HISTORY IS WHAT IT WAS: twin drafts of one source, one stepped with every snapshot packed and one with
  one file per image (the format before the pack), hold the same draft, history.json and committed step folders
  after every operation -- steps, an abort, undo, redo, an edit replayed and finished, an edit cancelled;
* a pending folder an OLDER KIT wrote (one file per image, no ``pack``) is aborted and taken back as it always was;
* a packed pending folder an older kit meets (this change reverted, an older checkout of the main repo) is REFUSED by
  that kit, the draft held as it is -- never dropped as a trimmed step with the half step's writes left in it;
* a pack cut short, overwritten or gone never writes a byte back: it refuses, loudly, the draft as it was;
* a CRASH or a REFUSAL at every write begin_step, commit_step and abort_step make leaves the draft back as it was or
  the step recorded whole, once the next abort has run;
* every history law test of the kit, run again with every step packed (:data:`LAWS`).

Nothing here reads or writes the install: every game, source and draft is made under ``tmp_path``.
"""
from __future__ import annotations

import hashlib
import importlib
import inspect
import json
import os
import re
import shutil
import time
from pathlib import Path

import pytest

from ff9mapkit.world import draft as D

from .test_world_forestedit import _game, _mod, _no_real_install  # noqa: F401
from .test_world_river_move import river  # noqa: F401  (the law tests' own fixtures, LAWS)
from .test_world_sink import world  # noqa: F401

ROW = {"table": "forest", "center": [1.0, -1.0], "donor": "15,15"}
WIDE = tuple((bx, by) for by in (0, 1) for bx in range(6))          # 12 cells, 3 files each: 36 >= PACK_MIN
FILES, PACKED = 10 ** 9, 0                                          # PACK_MIN for one file per image / every step packed


def _t(bx, by, part="Terrain", disc=1):
    return f"FF9_Data/WorldMap/Disc{disc}/0_1/r{by}/Block[{bx}][{by}] {part}.ff9mesh"


def _source(tmp_path, cells=WIDE):
    """A game and a source folder whose world files span ``cells`` on both discs: a Terrain deployed through the seam
    on disc 1 (so the ledger has rows), an Object beside it and the Terrain's disc-4 twin."""
    game = _game(tmp_path)
    src = _mod(game, "Src", cells)
    for bx, by in cells:
        (src / _t(bx, by, "Object")).write_bytes(f"object {bx},{by}".encode())
        (src / _t(bx, by, disc=4)).parent.mkdir(parents=True, exist_ok=True)
        (src / _t(bx, by, disc=4)).write_bytes((src / _t(bx, by)).read_bytes() + b" on disc 4")
    return game, src


def _wide(tmp_path, cells=WIDE, root="drafts"):
    game, src = _source(tmp_path, cells)
    return game, src, D.ensure_draft(src, game=game, root=tmp_path / root)


def _aged(d, seconds=60):
    """Every file of the draft's world last written ``seconds`` ago (a draft in use, not one copied this instant)."""
    then = time.time_ns() - seconds * 10 ** 9
    for p in (Path(d) / "FF9_Data").rglob("*"):
        if p.is_file():
            os.utime(p, ns=(then, then))


_NS_DIR = re.compile(r"(history/\d{4})-\d+")


def _no_utc(obj):
    if isinstance(obj, dict):
        return {k: _no_utc(v) for k, v in obj.items() if k != "utc"}
    if isinstance(obj, list):
        return [_no_utc(v) for v in obj]
    return obj


def _state(d, *, pending=False) -> dict:
    """Every file of the draft, ``rel -> bytes``: history.json with its wall-clock ``utc`` stamps dropped, a step
    folder's time suffix (an undone step's name held) as ``-<ns>``, draft.json (its own making time) and -- unless
    ``pending`` -- the pending step's folder (the format this lane changes) left out."""
    out = {}
    for p in sorted(Path(d).rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(d).as_posix()
        if rel == D.DRAFT_FILE or (not pending and rel.startswith(f"{D.HISTORY_DIR}/{D._PENDING}/")):
            continue
        data = p.read_bytes()
        if rel == D.HISTORY:
            data = _NS_DIR.sub(r"\1-<ns>", json.dumps(_no_utc(json.loads(data)), sort_keys=True)).encode()
        out[_NS_DIR.sub(r"\1-<ns>", rel)] = data
    return out


def _world(d) -> dict:
    """The draft's world files and its ledger (what a step writes), ``rel -> bytes``."""
    out = {p.relative_to(d).as_posix(): p.read_bytes() for p in (Path(d) / "FF9_Data").rglob("*") if p.is_file()}
    led = Path(d) / D.LEDGER
    out[D.LEDGER] = led.read_bytes() if led.is_file() else None
    return out


def _write(d, writes):
    for rel, data in writes.items():
        p = Path(d) / rel
        if data is None:
            p.unlink()
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)


def _ledgered(d, label):
    with open(Path(d) / D.LEDGER, "a", encoding="utf-8") as f:   # a verb ledgers what it wrote
        f.write(f'{{"label": "{label}"}}\n')


def _pend(d) -> Path:
    return Path(d) / D.HISTORY_DIR / D._PENDING


# ---------------------------------------------------------------- the pack, and what a commit makes of it
def test_a_wide_step_snapshots_into_one_pack_and_commits_the_folder_it_always_did(tmp_path):
    """A sink step snapshots all 480 cells and keeps one: its pending folder holds ONE pack (and the ledger), no file
    per image, and the committed folder holds the kept cells' images one file each and no pack -- the folder a step
    has always left, which undo, redo and an edit read unchanged."""
    _g, src, d = _wide(tmp_path)
    assert len(D._cell_files(d, D.all_cells())) >= D.PACK_MIN
    s0 = _world(d)
    D.begin_step(d, D.all_cells())
    pend = _pend(d)
    step = json.loads((pend / "step.json").read_text(encoding="utf-8"))
    assert (pend / D._PACK).is_file() and set(step["pack"]) == set(step["images"]) and "before" not in step
    assert sorted(p.relative_to(pend).as_posix() for p in pend.rglob("*") if p.is_file()) == \
        sorted(["step.json", D._PACK, f"before/{D.LEDGER}"])
    _write(d, {_t(1, 0): b"the forest", _t(1, 0, "Sea1"): b"its sea"})
    rec = D.commit_step(d, ROW, "forest")
    home = d / rec["dir"]
    assert rec["cells"] == [[1, 0]] and not pend.exists() and not (home / D._PACK).exists()
    assert sorted(p.relative_to(home / "before").as_posix() for p in (home / "before").rglob("*") if p.is_file()) == \
        sorted([_t(1, 0), _t(1, 0, "Object"), _t(1, 0, disc=4), D.LEDGER])
    for rel in (_t(1, 0), _t(1, 0, "Object"), _t(1, 0, disc=4)):
        assert (home / "before" / rel).read_bytes() == (src / rel).read_bytes()
    assert (home / "step.json").read_text(encoding="utf-8") == json.dumps({"cells": step["cells"],   # (byte for byte)
                                                                          "before": step["images"]})
    D.undo(d)
    assert _world(d) == s0
    D.redo(d)
    assert (d / _t(1, 0)).read_bytes() == b"the forest" and (d / _t(1, 0, "Sea1")).read_bytes() == b"its sea"


def test_a_narrow_step_keeps_one_file_per_image(tmp_path):
    """Below PACK_MIN a step keeps the snapshot it always made: a narrow step keeps most of what it snapshots, and a
    pack would only move those images' files from begin to commit."""
    _g, _s, d = _wide(tmp_path)
    D.begin_step(d, [(1, 0)])
    step = json.loads((_pend(d) / "step.json").read_text(encoding="utf-8"))
    assert "pack" not in step and not (_pend(d) / D._PACK).exists()
    assert all((_pend(d) / "before" / rel).is_file() for rel in step["before"])
    D.abort_step(d)


def _walk(d):
    """The same operations on a draft, a name yielded after each: steps over the whole map and over two cells, an
    abort of a half write, undo and redo, a step after an undo (dropping the undone one), an edit put back by replay
    and finished, an edit cancelled, every step undone and redone."""
    D.begin_step(d, D.all_cells())
    yield "begin A"
    _write(d, {_t(0, 0): b"A"})
    _ledgered(d, "A")
    D.commit_step(d, ROW, "A")
    yield "commit A"
    D.begin_step(d, D.all_cells())
    _write(d, {_t(1, 0): b"B", _t(2, 0, "Object"): None, _t(3, 1, "Sea1"): b"B's sea"})
    _ledgered(d, "B")
    D.commit_step(d, ROW, "B")
    yield "commit B"
    D.begin_step(d, [(4, 0), (5, 0)])
    _write(d, {_t(4, 0): b"C"})
    _ledgered(d, "C")
    D.commit_step(d, ROW, "C")
    yield "commit C"
    D.begin_step(d, D.all_cells())
    _write(d, {_t(5, 1): b"half", _t(0, 1, "Beach1"): b"half a beach", _t(2, 1, "Object"): None})
    _ledgered(d, "half")
    D.abort_step(d)
    yield "abort"
    D.undo(d)
    yield "undo C"
    D.undo(d)
    yield "undo B"
    D.redo(d)
    yield "redo B"
    D.begin_step(d, D.all_cells())
    _write(d, {_t(5, 0): b"D"})
    _ledgered(d, "D")
    D.commit_step(d, ROW, "D")
    yield "commit D (C dropped)"
    e = D.begin_edit(d, 1)
    yield "edit B: open"
    D.begin_step(d, D.all_cells())
    _write(d, {_t(1, 0): b"B moved"})
    D.commit_step(d, ROW, "B moved")
    yield "edit B: its new shape"
    assert D.replay(d, e["lifted"][1])
    yield "edit B: D replayed"
    D.finish_edit(d)
    yield "edit B: finished"
    D.begin_edit(d, 0)
    D.begin_step(d, D.all_cells())
    _write(d, {_t(0, 0): b"A moved"})
    D.commit_step(d, ROW, "A moved")
    yield "edit A: its new shape"
    D.cancel_edit(d)
    yield "edit A: cancelled"
    while D.history(d)["cursor"]:
        D.undo(d)
        yield "undo"
    while D.history(d)["cursor"] < len(D.history(d)["steps"]):
        D.redo(d)
        yield "redo"


def test_twin_drafts_one_packed_hold_the_same_bytes_after_every_operation(tmp_path, monkeypatch):
    """THE IDENTITY, in the suite (the harness holds the real package before the pack to it on real data:
    studies/overworld-editor/perf/step_pack_identity.py): the same operations on twin drafts of one source, one
    with every snapshot one file per image, one with every snapshot packed. After each, every file of the two
    drafts but the pending folder -- the world, the ledger, history.json, every committed step folder -- is the same."""
    game, src = _source(tmp_path)
    files = D.ensure_draft(src, game=game, root=tmp_path / "files")
    packed = D.ensure_draft(src, game=game, root=tmp_path / "packed")
    walks, names = (_walk(files), _walk(packed)), []
    while True:
        got = []
        for w, pack_min in zip(walks, (FILES, PACKED)):
            monkeypatch.setattr(D, "PACK_MIN", pack_min)
            got.append(next(w, None))
        assert got[0] == got[1]
        if got[0] is None:
            break
        names.append(got[0])
        a, b = _state(files), _state(packed)
        assert sorted(a) == sorted(b), got[0]
        assert [k for k in a if a[k] != b[k]] == [], got[0]
        assert not [p for p in (packed / D.HISTORY_DIR).rglob(D._PACK) if D._PENDING not in p.parts], got[0]
    assert len(names) > 20 and names.count("undo") == names.count("redo") == 3


# ---------------------------------------------------------------- a pending folder an older kit wrote
def _old_pending(d, cells, writes, *, stat=True, trimmed=()):
    """The pending step a kit from before the pack left: one file per image under ``before/``, step.json without
    ``pack`` (and, ``stat`` False, without the stat and time an older kit still did not keep), written here by hand
    as that begin_step wrote it; then the step's half write ``writes``. ``trimmed``: images a pre-H2 commit had
    already deleted before its rename failed."""
    pend = _pend(d)
    pend.mkdir(parents=True)
    cells = sorted({(int(bx) % 24, int(by)) for bx, by in cells})
    files, at = D._cell_files(d, cells, D.draft_discs(d)), time.time_ns()
    stats = {rel: [os.stat(p).st_size, os.stat(p).st_mtime_ns] for rel, p in files.items()}
    before = {}
    for rel, p in sorted(files.items()):
        data = p.read_bytes()
        (pend / "before" / rel).parent.mkdir(parents=True, exist_ok=True)
        (pend / "before" / rel).write_bytes(data)
        before[rel] = hashlib.sha256(data).hexdigest()
    shutil.copy2(d / D.LEDGER, pend / "before" / D.LEDGER)
    step = {"cells": [list(c) for c in cells], "before": before}
    if stat:
        step.update(stat=stats, at=at)
    (pend / "step.json").write_text(json.dumps(step), encoding="utf-8")
    for rel in trimmed:
        (pend / "before" / rel).unlink()
    _write(d, writes)
    _ledgered(d, "half")


@pytest.mark.parametrize("stat", [True, False], ids=["with its stat", "an older kit's, no stat"])
def test_an_older_kit_s_pending_step_is_taken_back_as_it_always_was(tmp_path, stat):
    """A Workspace that died mid-step under a kit from before the pack, opened again under this one: its pending
    folder (one file per image, a wide step's too) is taken back byte for byte by the next abort, as before."""
    _g, _s, d = _wide(tmp_path)
    _aged(d)
    before = _world(d)
    _old_pending(d, D.all_cells(), {_t(1, 0): b"half", _t(2, 1, "Sea1"): b"a new sea", _t(3, 0, "Object"): None},
                 stat=stat)
    D.begin_step(d, [(1, 0)])                                        # the next step finishes it first (F2)
    assert _world(d) == before
    D.abort_step(d)
    assert _world(d) == before and not _pend(d).exists()


def test_an_older_kit_s_trimmed_pending_step_is_dropped_not_half_replayed(tmp_path):
    """H2 on a wide step: a pending folder a pre-H2 commit trimmed before its rename failed holds only part of its
    images; its writes are in the draft (the card said so) and it is dropped, nothing written back."""
    _g, _s, d = _wide(tmp_path)
    _old_pending(d, D.all_cells(), {_t(1, 0): b"forest"}, trimmed=[_t(4, 1)])
    now = _world(d)
    D.abort_step(d)
    assert _world(d) == now and not _pend(d).exists()
    D.begin_step(d, D.all_cells())                                   # and the draft goes on
    D.abort_step(d)
    assert _world(d) == now


# ---------------------------------------------------------------- a packed pending folder an OLDER kit meets
#: The abort of the kit before the pack (d81349fd), verbatim: what a revert of this change, or an older checkout of
#: the main repo (whose drafts live in that checkout's cache, whatever branch it holds), runs on the next step, Undo,
#: Redo, Edit, Promote or Revert. Its H2 rule drops a pending step whose before/<rel> are not all there.
_OLDER_KIT = '''
def abort_step(draft):
    owed = Path(draft) / HISTORY_DIR / _OWED_BACK
    if owed.is_file():
        try:
            folder = Path(draft) / json.loads(owed.read_text(encoding="utf-8"))["dir"]
        except (ValueError, KeyError, TypeError):
            folder = None
        if folder is not None and (folder / "step.json").is_file():
            _take_back(draft, folder)
        elif folder is not None:
            shutil.rmtree(folder, ignore_errors=True)
        owed.unlink()
    pend = Path(draft) / HISTORY_DIR / _PENDING
    if not (pend / "step.json").is_file():
        return
    _take_back(draft, pend)


def _take_back(draft, folder):
    step = json.loads((folder / "step.json").read_text(encoding="utf-8"))
    if any(not (folder / "before" / rel).is_file() for rel in step["before"]):
        shutil.rmtree(folder)
        return
    stat, at = step.get("stat", {}), step.get("at")
    _restore(draft, step["before"], folder / "before", [tuple(c) for c in step["cells"]],
             unmoved=lambda rel, p: _unmoved(p, stat.get(rel), at))
    _put_ledger(draft, folder / "before")
    shutil.rmtree(folder)


def _restore(draft, files, snap, cells, unmoved=None):
    for rel in sorted(set(files) | set(_cell_files(Path(draft), cells, draft_discs(draft)))):
        p = Path(draft) / rel
        if rel in files and unmoved is not None and unmoved(rel, p):
            continue
        if rel in files:
            p.parent.mkdir(parents=True, exist_ok=True)
            data = (snap / rel).read_bytes()
            _retry(lambda p=p, data=data: p.write_bytes(data))
        elif p.is_file():
            _retry(p.unlink)
'''


def _older_kit_abort(d):
    ns = dict(vars(D))                                               # (its helpers are this module's, unchanged)
    exec(_OLDER_KIT, ns)                                             # noqa: S102 -- the older kit's own source
    ns["abort_step"](d)


def _left_pending(d, shape, monkeypatch):
    """A wide step left pending by THIS kit in ``shape``: ``half write`` (the Workspace died mid-step), ``commit
    refused`` (its history write refused, its folder back to pending: R4-1) or ``take-back owed`` (that rename back
    refused too and the take-back as well: history/take-back.json names the step's folder, R5-4)."""
    D.begin_step(d, D.all_cells())
    _write(d, {_t(1, 0): b"half", _t(2, 1, "Sea1"): b"a new sea", _t(3, 0, "Object"): None,
               _t(4, 1, disc=4): b"half on disc 4"})
    _ledgered(d, "half")
    if shape == "half write":
        return
    with monkeypatch.context() as m:
        m.setattr(D, "_retry", lambda fn, **k: fn())
        m.setattr(D, "_write_history", lambda *a: (_ for _ in ()).throw(PermissionError(5, "history held")))
        if shape == "take-back owed":
            real_rename = type(d).rename

            def rename(self, target):
                if Path(target).name == D._PENDING:
                    raise PermissionError(5, "a handle is open in it")
                return real_rename(self, target)
            m.setattr(type(d), "rename", rename)
            m.setattr(D, "_restore", lambda *a, **k: (_ for _ in ()).throw(PermissionError(32, "in use")))
        with pytest.raises(PermissionError):
            D.commit_step(d, ROW, "half")
    owed = (d / D.HISTORY_DIR / D._OWED_BACK).is_file()
    assert owed == (shape == "take-back owed") and _pend(d).is_dir() == (shape != "take-back owed")


SHAPES = ["half write", "commit refused", "take-back owed"]


@pytest.mark.parametrize("shape", SHAPES)
def test_an_older_kit_refuses_a_packed_pending_step_and_holds_the_draft(tmp_path, monkeypatch, shape):
    """THE DOWNGRADE (review of lane P): a packed pending step's step.json holds no ``before``, so the kit before the
    pack, which reads it, raises on it -- before any write -- instead of finding none of its before/<rel> and dropping
    the step as a trimmed one (H2), the half step's writes left in the draft unrecorded for a Promote to ship. Every
    file of the draft stays as it was, the pending folder too, and this kit then takes the step back whole."""
    _g, _s, d = _wide(tmp_path)
    _aged(d)
    s0 = _world(d)
    _left_pending(d, shape, monkeypatch)
    held = _state(d, pending=True)
    assert _world(d) != s0
    for _ in range(2):                                               # (every later call of it: the same refusal)
        with pytest.raises(KeyError, match="before"):
            _older_kit_abort(d)
        assert _state(d, pending=True) == held
    D.abort_step(d)                                                  # this kit: back as before the step
    assert _world(d) == s0 and not _pend(d).exists()
    assert [p.name for p in (d / D.HISTORY_DIR).iterdir()] == []


def test_an_older_kit_still_takes_back_a_narrow_pending_step(tmp_path):
    """A narrow step's pending folder is the format before the pack, byte for byte: the older kit takes it back."""
    _g, _s, d = _wide(tmp_path)
    _aged(d)
    s0 = _world(d)
    D.begin_step(d, [(1, 0), (2, 1)])
    assert "before" in json.loads((_pend(d) / "step.json").read_text(encoding="utf-8"))
    _write(d, {_t(1, 0): b"half", _t(2, 1, "Sea1"): b"a new sea"})
    _ledgered(d, "half")
    _older_kit_abort(d)
    assert _world(d) == s0 and not _pend(d).exists()


# ---------------------------------------------------------------- a damaged pack refuses
def _damage(pend, how, rel):
    step = json.loads((pend / "step.json").read_text(encoding="utf-8"))
    off, n = step["pack"][rel]
    pack = pend / D._PACK
    if how == "cut short":
        with open(pack, "r+b") as f:
            f.truncate(off + n // 2)
    elif how == "a byte changed":
        data = bytearray(pack.read_bytes())
        data[off] ^= 0xFF
        pack.write_bytes(bytes(data))
    elif how == "gone":
        pack.unlink()
    elif how == "its record garbled":
        step["pack"][rel] = [off, 10 ** 12]
        (pend / "step.json").write_text(json.dumps(step), encoding="utf-8")
    elif how == "its record gone":
        del step["pack"][rel]
        (pend / "step.json").write_text(json.dumps(step), encoding="utf-8")
    elif how == "the images' record gone":                          # (step.json no longer says what the pack holds)
        del step["images"]
        (pend / "step.json").write_text(json.dumps(step), encoding="utf-8")


DAMAGE = ["cut short", "a byte changed", "gone", "its record garbled", "its record gone", "the images' record gone"]


@pytest.mark.parametrize("how", DAMAGE)
def test_a_damaged_pack_writes_nothing_back_and_says_so(tmp_path, how):
    """A pack that is not the bytes step.json records never restores a guess: the abort refuses before writing
    anything (the half step's files stay, its new file is not deleted), names the damage, and so does every step
    after it (each finishes the abort first: the draft held as it is) -- an OSError, so every bar path that meets
    the disk says so. Discard is the way out."""
    _g, _s, d = _wide(tmp_path)
    _aged(d)
    D.begin_step(d, D.all_cells())
    _write(d, {_t(1, 0): b"half", _t(2, 1, "Sea1"): b"a new sea", _t(3, 0, "Object"): None})
    _damage(_pend(d), how, _t(1, 0))
    half = _state(d, pending=True)
    for act in (D.abort_step, lambda d: D.begin_step(d, [(0, 0)]), D.redo):
        with pytest.raises(D.SnapshotDamaged, match="nothing was written back") as err:
            act(d)
        assert isinstance(err.value, OSError)
        assert _state(d, pending=True) == half
    D.discard(d, root=tmp_path / "drafts")
    assert not d.exists()


@pytest.mark.parametrize("how", ["cut short", "a byte changed"])
def test_a_commit_whose_kept_image_is_damaged_records_nothing_and_leaves_the_step_whole(tmp_path, how):
    """The commit takes the kept cells' images out of the pack, checked: one that does not match refuses before the
    rename, the history as it was and the pending step whole -- what a refused commit has always left."""
    _g, _s, d = _wide(tmp_path)
    D.begin_step(d, D.all_cells())
    _write(d, {_t(1, 0): b"forest"})
    _damage(_pend(d), how, _t(1, 0, "Object"))                       # a kept cell's image the step did not move
    h0 = D.history(d)
    with pytest.raises(D.SnapshotDamaged):
        D.commit_step(d, ROW, "forest")
    assert D.history(d) == h0 and (_pend(d) / "step.json").is_file()
    assert not [p for p in (d / D.HISTORY_DIR).iterdir() if p.name != D._PENDING]


def test_an_image_no_write_needs_is_never_read(tmp_path):
    """Only the images a take-back writes are read (and checked): a damaged image of a file the step left alone, in
    a cell it did not keep, costs neither the commit nor the abort."""
    _g, src, d = _wide(tmp_path)
    _aged(d)
    before = _world(d)
    D.begin_step(d, D.all_cells())
    _write(d, {_t(1, 0): b"forest"})
    _damage(_pend(d), "a byte changed", _t(4, 1))
    rec = D.commit_step(d, ROW, "forest")
    assert rec["cells"] == [[1, 0]]
    D.begin_step(d, D.all_cells())
    _write(d, {_t(2, 0): b"half"})
    _damage(_pend(d), "a byte changed", _t(4, 1))
    D.abort_step(d)
    D.undo(d)
    assert _world(d) == before


# ---------------------------------------------------------------- a crash or a refusal at every write
class Crash(BaseException):
    """The process dying: no handler of the history runs."""


class _Writes:
    """Every write the history makes to the disk, counted while armed; the ``n``-th fails with ``exc``."""

    def __init__(self, n, exc):
        self.n, self.exc, self.count, self.armed, self.events = n, exc, 0, False, []

    def tick(self, what, *, harmless=False):
        if not self.armed:
            return
        self.count += 1
        self.events.append(what)
        if self.count == self.n and not (harmless and self.exc is not Crash):
            raise Crash(what) if self.exc is Crash else PermissionError(13, f"refused: {what}")


class _Counted:
    def __init__(self, f, w):
        self._f, self._w = f, w

    def write(self, data):
        self._w.tick(f"write into {Path(self._f.name).name}")
        return self._f.write(data)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return self._f.__exit__(*a)

    def __getattr__(self, name):
        return getattr(self._f, name)


def _arm(monkeypatch, d, w):
    """Count every write the history module makes: a file written, opened for writing, renamed, replaced, deleted,
    a folder made, a ledger copied, a folder deleted (an ``ignore_errors`` delete never refuses)."""
    P = type(Path(d))
    for name in ("write_bytes", "write_text", "rename", "replace", "unlink", "mkdir"):
        real = getattr(P, name)

        def wrapped(self, *a, _real=real, _name=name, **k):
            w.tick(f"{_name} {self.name}")
            return _real(self, *a, **k)
        monkeypatch.setattr(P, name, wrapped)
    for name in ("copy2", "rmtree"):
        real = getattr(shutil, name)

        def wrapped(*a, _real=real, _name=name, **k):
            w.tick(f"{_name} {Path(a[0]).name}", harmless=bool(k.get("ignore_errors")))
            return _real(*a, **k)
        monkeypatch.setattr(shutil, name, wrapped)

    def opener(file, mode="r", *a, **k):
        if any(c in mode for c in "wax+"):
            w.tick(f"open {Path(file).name}")
            return _Counted(open(file, mode, *a, **k), w)
        return open(file, mode, *a, **k)
    monkeypatch.setattr(D, "open", opener, raising=False)
    real_retry = D._retry
    monkeypatch.setattr(D, "_retry", lambda fn, **k: real_retry(fn, wait=0))


def _outcome(d, s0, h0, s1):
    """What the draft holds once the next abort ran: ``back`` (as before the step, the history as it was),
    ``recorded`` (the step's bytes, recorded: an undo takes them back to ``s0``), or ``orphan`` (the step's bytes, a
    folder renamed in, the history as it was: a process that died between the rename and the history write)."""
    assert not (_pend(d) / "step.json").exists()
    h, now = D.history(d), _world(d)
    if h["cursor"] == h0["cursor"] + 1:
        assert now == s1
        D.undo(d)
        assert _world(d) == s0
        D.redo(d)
        return "recorded"
    assert h == h0
    if now == s0:
        return "back"
    assert now == s1, "the draft holds neither the step nor what was before it"
    assert [p for p in (d / D.HISTORY_DIR).iterdir() if p.name not in (D._PENDING, "0000")]
    return "orphan"


@pytest.mark.parametrize("pack_min", [PACKED, FILES], ids=["packed", "one file per image"])
@pytest.mark.parametrize("exc", [Crash, PermissionError], ids=["a crash", "a refusal"])
def test_a_crash_or_a_refusal_at_every_write_of_a_step_leaves_it_back_or_recorded(tmp_path, monkeypatch, exc,
                                                                                      pack_min):
    """Each write begin_step and commit_step make, in turn, fails -- the process dying there (no handler runs) or
    the disk refusing it -- and then whatever runs next runs its abort first (F2). The draft is then back as it was
    before the step, or holds the step recorded whole. A refusal is never left unrecorded (R4-1, R5-4). A crash
    leaves the step unrecorded in one window only, between its folder's rename and the history write, and the
    format before the pack has that window too (a commit's rename and history write are not one act)."""
    monkeypatch.setattr(D, "PACK_MIN", pack_min)
    seen, n = {}, 0
    while True:
        n += 1
        root = tmp_path / f"n{n}"
        game, src = _source(root, cells=((0, 0), (1, 0), (2, 1)))
        d = D.ensure_draft(src, game=game, root=root / "drafts")
        D.begin_step(d, [(2, 1)])                                    # one step recorded already (history/0000)
        _write(d, {_t(2, 1): b"first"})
        D.commit_step(d, ROW, "first")
        s0, h0 = _world(d), D.history(d)
        w = _Writes(n, exc)
        with monkeypatch.context() as m:
            _arm(m, d, w)
            w.armed, began = True, True
            try:
                D.begin_step(d, D.all_cells())
            except (Crash, PermissionError):
                began = False
            w.armed = False
            if began:
                _write(d, {_t(0, 0): b"forest", _t(1, 0, "Sea1"): b"its sea", _t(1, 0, "Object"): None})
                _ledgered(d, "forest")
                w.armed = True
                try:
                    D.commit_step(d, ROW, "forest")
                except (Crash, PermissionError):
                    pass
                w.armed = False
        s1 = _world(d) if began else s0
        if w.count < n:                                              # no write left to fail: every one was tried
            assert _outcome(d, s0, h0, s1) == "recorded"
            break
        D.abort_step(d)                                              # what the next step, undo or edit runs first
        got = _outcome(d, s0, h0, s1)
        failed = w.events[-1]
        seen[n] = (failed, got)
        if got == "orphan":
            assert exc is Crash, (n, failed)
            renamed = [i for i, e in enumerate(w.events) if e == f"rename {D._PENDING}"]
            assert renamed and renamed[0] < len(w.events) - 1, (n, failed)   # after the rename went through...
            assert failed.startswith(("write_text history.json.tmp", "open history.json.tmp",
                                      "write into history.json.tmp", "replace history.json.tmp")), (n, failed)
        D.begin_step(d, [(0, 0)])                                    # and the draft goes on
        D.abort_step(d)
    assert len(seen) > 8 and {"back", "recorded"} <= {g for _f, g in seen.values()}, seen


@pytest.mark.parametrize("exc", [Crash, PermissionError], ids=["a crash", "a refusal"])
def test_a_take_back_cut_off_at_any_write_is_finished_by_the_next_abort(tmp_path, monkeypatch, exc):
    """An abort of a packed step stopped at each of its writes in turn -- a file written back, one deleted, the ledger
    put back, step.json deleted, the folder deleted -- is finished by the next abort, byte for byte: step.json goes
    only once every image is back, so a folder half deleted after it is no step to take back again."""
    monkeypatch.setattr(D, "PACK_MIN", PACKED)
    n = 0
    while True:
        n += 1
        root = tmp_path / f"n{n}"
        game, src = _source(root, cells=((0, 0), (1, 0), (2, 1)))
        d = D.ensure_draft(src, game=game, root=root / "drafts")
        s0 = _world(d)
        D.begin_step(d, D.all_cells())
        _write(d, {_t(0, 0): b"half", _t(1, 0, "Sea1"): b"a new sea", _t(2, 1, "Object"): None})
        _ledgered(d, "half")
        w = _Writes(n, exc)
        with monkeypatch.context() as m:
            _arm(m, d, w)
            w.armed = True
            try:
                D.abort_step(d)
            except (Crash, PermissionError):
                pass
            w.armed = False
        if w.count < n:
            assert _world(d) == s0 and not _pend(d).exists()
            break
        D.abort_step(d)
        assert _world(d) == s0 and not (_pend(d) / "step.json").exists(), (n, w.events[-1])
        D.begin_step(d, [(0, 0)])
        D.abort_step(d)
        assert _world(d) == s0 and not _pend(d).exists()
    assert n > 6


def test_a_take_back_whose_folder_is_half_deleted_is_not_taken_back_again(tmp_path, monkeypatch):
    """The images are back and the folder's delete stops part way, the pack gone and the rest held (a reader in it):
    the step.json went first, so the next abort finds no step -- not a step whose pack is gone, refused as damaged
    every time, the draft held for good -- and the next step clears what is left."""
    monkeypatch.setattr(D, "PACK_MIN", PACKED)
    _g, _s, d = _wide(tmp_path)
    s0 = _world(d)
    D.begin_step(d, D.all_cells())
    _write(d, {_t(1, 0): b"half", _t(2, 1, "Sea1"): b"a new sea"})
    real = shutil.rmtree

    def held(path, *a, **k):
        (Path(path) / D._PACK).unlink(missing_ok=True)
        raise PermissionError(32, "a reader holds a file in it")
    monkeypatch.setattr(shutil, "rmtree", held)
    with pytest.raises(PermissionError):
        D.abort_step(d)
    monkeypatch.setattr(shutil, "rmtree", real)
    assert _world(d) == s0 and _pend(d).is_dir() and not (_pend(d) / D._PACK).exists()
    D.abort_step(d)
    D.begin_step(d, [(1, 0)])
    D.abort_step(d)
    assert _world(d) == s0 and not _pend(d).exists()


# ---------------------------------------------------------------- every history law, every step packed
#: The kit's history law tests (each the fence of a review round's fix), run again with every step packed: the recipe
#: bar's, the edit's, the cards' (the sink card's: the packed step of real use) and the river's ledger undo. The one
#: test of an older kit's trimmed pending folder is left out: it builds that folder from begin_step's own files, which
#: a packed step does not make (its law, on a wide step, is test_an_older_kit_s_trimmed_pending_step_is_dropped...).
LAWS = [("test_worldrecipe", n) for n in (
    "test_undo_and_redo_walk_the_steps_byte_for_byte",
    "test_undo_refuses_a_step_whose_files_moved_and_abort_puts_the_cells_back",
    "test_a_step_reads_and_writes_back_only_the_files_that_moved",
    "test_a_file_written_the_instant_before_a_step_is_read_again",
    "test_a_promote_fences_undo_and_its_revert_lifts_the_fence",
    "test_a_step_is_recorded_while_the_window_reads_the_history",
    "test_an_abort_that_failed_is_finished_by_the_next_step_or_edit",
    "test_an_opened_recipe_says_when_a_row_s_abort_fails",
    "test_a_closing_workspace_starts_no_row_whose_snapshot_was_still_running",
    "test_a_pending_abort_is_finished_before_an_undo_or_redo_rewrites_its_cells",
    "test_a_commit_whose_rename_fails_leaves_a_step_an_abort_can_finish",
    "test_an_edit_whose_lift_fails_leaves_the_draft_and_its_history_as_they_were",
    "test_an_edit_over_a_step_whose_record_is_gone_refuses_before_anything_moves",
    "test_a_pending_abort_is_finished_before_a_revert_rebases_the_draft",
    "test_an_opened_recipe_row_whose_step_cannot_be_recorded_is_taken_back",
    "test_an_undo_or_redo_the_disk_refuses_says_so",
    "test_a_cancel_whose_put_back_fails_runs_again_and_loses_nothing",
    "test_a_cancel_waits_out_a_handle_held_a_moment_in_a_lifted_folder",
    "test_an_undo_or_redo_the_disk_refuses_part_way_leaves_the_step_as_it_was",
    "test_a_commit_whose_history_write_fails_is_taken_back_whole",
    "test_a_put_back_whose_step_cannot_be_recorded_cancels_the_edit_and_says_so",
    "test_a_cancel_whose_redo_the_disk_refuses_runs_again_and_finishes",
    "test_a_commit_whose_take_back_is_refused_too_is_finished_by_the_next_abort",
    "test_a_finish_the_disk_refuses_leaves_every_record_for_the_cancel",
    "test_a_cancel_over_a_record_already_gone_refuses_before_anything_moves",
    "test_an_edit_whose_close_the_disk_refuses_is_cancelled_and_says_so",
    "test_a_cancel_whose_redo_the_draft_refuses_closes_with_the_rest_undone",
)] + [("test_worldedit", n) for n in (
    "test_cancel_puts_the_draft_back_exactly",
    "test_an_edit_replays_the_steps_it_cannot_have_touched_and_re_runs_the_rest",
    "test_replay_refuses_when_its_files_or_its_ledger_moved",
    "test_an_edit_refuses_a_promoted_step_and_promote_refuses_an_open_edit",
    "test_an_undo_that_refuses_on_the_way_down_leaves_the_draft_as_it_was",
    "test_a_deleted_step_leaves_the_recipe_without_it",
    "test_a_step_that_refuses_on_the_new_ground_leaves_the_draft_as_it_was",
    "test_an_undo_waits_for_a_reader_that_holds_a_file_open",
    # (the bar's refusals and holds, each over a pending step: review of lane P listed them unpacked)
    "test_closing_the_card_cancels_the_edit_and_a_promoted_step_says_it_is_in_the_game",
    "test_a_second_revert_refusing_puts_the_first_back_into_the_game",
    "test_a_cancel_that_cannot_undo_the_draft_never_promotes_it",
    "test_an_edit_or_delete_that_the_disk_refuses_says_so",
    "test_a_cancel_the_disk_refuses_holds_the_draft_until_cancel_edit_closes_it",
    "test_a_cancel_refused_once_is_never_retried_in_the_same_click",
    "test_a_launch_whose_owed_cancel_the_disk_refuses_holds_the_draft",
    "test_a_cancel_the_draft_refuses_holds_the_draft_and_offers_discard",
)] + [("test_worldforest", n) for n in (
    "test_an_accept_records_its_step_off_the_window_s_thread",
    "test_closing_a_card_mid_snapshot_waits_for_the_whole_accept",
    "test_a_refused_accept_whose_abort_fails_keeps_its_refusal",
    "test_a_job_that_died_without_a_verdict_is_never_called_unchanged",
    "test_an_accept_whose_step_cannot_be_recorded_is_taken_back_and_says_so",
    "test_a_take_back_refused_in_an_open_edit_names_the_way_out_it_has",
)] + [("test_worldsink", n) for n in (                  # the sink card: THE packed step of real use (all 480 cells)
    "test_a_disc4_call_that_died_is_never_called_a_refusal",
    "test_a_sink_s_two_call_accept_is_never_cut_between_its_calls",
    "test_a_sink_edited_through_the_recipe_bar_writes_what_world_fuse_writes",
    "test_an_edit_whose_disc4_call_died_says_so_in_the_bar",
)] + [("test_world_river_move", n) for n in (
    "test_undo_and_redo_put_the_ledger_back_with_the_bytes",
)]
_GUI = {"test_worldforest", "test_worldsink"}


@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6", reason="GUI extra not installed")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("module,name", LAWS, ids=[f"{m}::{n}" for m, n in LAWS])
def test_every_history_law_holds_with_every_step_packed(module, name, request, monkeypatch):
    """The law tests ran with the drafts they build, a few files each: below PACK_MIN, one file per image. Here they
    run again with PACK_MIN 0, every step packed, and each checks again what its review round paid for."""
    if module in _GUI:
        pytest.importorskip("PySide6", reason="GUI extra not installed")
    fn = getattr(importlib.import_module(f"{__package__}.{module}"), name)
    if getattr(fn, "pytestmark", None):
        for mark in fn.pytestmark:
            if mark.name == "skipif" and mark.args and mark.args[0]:
                pytest.skip(mark.kwargs.get("reason", "skipped where it is defined"))
    monkeypatch.setattr(D, "PACK_MIN", PACKED)
    packs = []
    real = D._pack
    monkeypatch.setattr(D, "_pack", lambda dest, files: packs.append(dest) or real(dest, files))
    fn(**{a: request.getfixturevalue(a) for a in inspect.signature(fn).parameters})
    assert packs, "no step of it was packed"
