r"""ONE CONTAINER, ONE THROW-AWAY PROCESS -- the parent that launches the plugin's child, and the child.

The plugin is native code that asserts, crashes or loops on some containers (the HIRAISHI self-loop
class), so it never runs in the caller's process. :func:`run` starts a child, hands it the container over
stdin, relays its progress lines, and turns whatever happens into a verdict (``core.classify``: ok /
assert / timeout / crash / error, plus ``refused`` when the HOST declined to run -- a changed staged copy,
an unpinned build, a foreign kit -- so a refusal is never reported as a plugin crash) instead of a dead
caller. The timeout covers the child's whole life, including delivering the container.

THE CHILD IMPORTS THE PARENT'S KIT. It runs as ``python -I -c <bootstrap>``: ``-I`` keeps a user's
site-packages and ``PYTHONPATH`` out, and the bootstrap puts the PARENT's package root first on
``sys.path`` and asserts the imported ``ff9mapkit`` is that one -- a plain ``-I`` relaunch would silently
import an installed kit instead (the study-scripts pin trap).

THE CHILD CANNOT OUTLIVE ITS PARENT. On Windows the child is placed in a Job Object with
``JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE``: when the parent closes the job (done, timed out, or killed --
the Workspace's Stop kills only its direct child) every process in it ends.

The child computes the plugin's sha256 from the very file it loads (it never trusts the parent's word)
and checks the loaded image against the pin before reading anything (``memory.PinnedImage``).
Nothing here writes a file: the container arrives over stdin and the result leaves over stdout.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Callable, Optional

from . import core
from .stage import PLUGIN, Staged, sha256_file

__all__ = ["run", "child_main", "PROGRESS_TAG", "REFUSED_TAG", "REFUSED_RC"]

PROGRESS_TAG = "SFXHOST-PROGRESS "
RESULT_TAG = core.RESULT_TAG
#: the child declined to run (stderr line prefix + exit code). 64 cannot collide with a native exit: the
#: CRT's abort() is 3, an access violation 0xC0000005, a Python exception 1.
REFUSED_TAG = "SFXHOST-REFUSED "
REFUSED_RC = 64

# The child's entry: argv[1] is the JSON argument block. Kept free of anything the -I interpreter lacks.
_BOOTSTRAP = (
    "import json, sys\n"
    "from pathlib import Path\n"
    "a = json.loads(sys.argv[1])\n"
    "sys.path.insert(0, a['root'])\n"
    "import ff9mapkit\n"
    "here = Path(ff9mapkit.__file__).resolve().parent\n"
    "if here != Path(a['pkg']).resolve():\n"
    "    sys.stderr.write('%simported ff9mapkit from %s, not the parent kit %s\\n' % (" + repr(REFUSED_TAG) + ", "
    "here, a['pkg']))\n"
    "    sys.exit(" + str(REFUSED_RC) + ")\n"
    "from ff9mapkit.sfxhost import child\n"
    "sys.exit(child.child_main(a))\n"
)


def _encode_prims(res: dict) -> None:
    """The child's side: a row's packed primitive records travel over stdout as base64."""
    for r in res.get("rows") or ():
        if isinstance(r.get("prim_records"), (bytes, bytearray)):
            r["prim_records"] = base64.b64encode(r["prim_records"]).decode("ascii")


def _decode_prims(res: dict) -> None:
    """The parent's side of :func:`_encode_prims` (a malformed field is a ValueError: no result)."""
    for r in res.get("rows") or ():
        if isinstance(r.get("prim_records"), str):
            r["prim_records"] = base64.b64decode(r["prim_records"].encode("ascii"), validate=True)


def _refused(err: str) -> Optional[str]:
    """The child's refusal reason, if it refused."""
    for line in err.splitlines():
        if line.startswith(REFUSED_TAG):
            return line[len(REFUSED_TAG):]
    return None


# ============================================================== the Job Object (Windows)
def _job_for(proc) -> Optional[int]:
    """Put ``proc`` in a new KILL_ON_JOB_CLOSE job; return the job handle (None off Windows or on failure)."""
    if sys.platform != "win32":
        return None
    import ctypes as C
    from ctypes import wintypes as W

    class _Basic(C.Structure):
        _fields_ = [("PerProcessUserTimeLimit", C.c_int64), ("PerJobUserTimeLimit", C.c_int64),
                    ("LimitFlags", W.DWORD), ("MinimumWorkingSetSize", C.c_size_t),
                    ("MaximumWorkingSetSize", C.c_size_t), ("ActiveProcessLimit", W.DWORD),
                    ("Affinity", C.c_size_t), ("PriorityClass", W.DWORD), ("SchedulingClass", W.DWORD)]

    class _Io(C.Structure):
        _fields_ = [(n, C.c_uint64) for n in ("ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                                              "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

    class _Ext(C.Structure):
        _fields_ = [("BasicLimitInformation", _Basic), ("IoInfo", _Io), ("ProcessMemoryLimit", C.c_size_t),
                    ("JobMemoryLimit", C.c_size_t), ("PeakProcessMemoryUsed", C.c_size_t),
                    ("PeakJobMemoryUsed", C.c_size_t)]

    k32 = C.WinDLL("kernel32", use_last_error=True)
    k32.CreateJobObjectW.restype = W.HANDLE
    k32.CreateJobObjectW.argtypes = [C.c_void_p, W.LPCWSTR]
    k32.SetInformationJobObject.argtypes = [W.HANDLE, C.c_int, C.c_void_p, W.DWORD]
    k32.AssignProcessToJobObject.argtypes = [W.HANDLE, W.HANDLE]
    job = k32.CreateJobObjectW(None, None)
    if not job:
        return None
    info = _Ext()
    info.BasicLimitInformation.LimitFlags = 0x2000          # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    ok = k32.SetInformationJobObject(job, 9, C.byref(info), C.sizeof(info))   # JobObjectExtendedLimitInformation
    if not ok or not k32.AssignProcessToJobObject(job, int(proc._handle)):
        k32.CloseHandle(W.HANDLE(job))
        return None
    return job


def _close_job(job: Optional[int]) -> None:
    if job:
        import ctypes as C
        from ctypes import wintypes as W
        C.windll.kernel32.CloseHandle(W.HANDLE(job))           # KILL_ON_JOB_CLOSE ends anything left in it


# ============================================================== the parent
def run(blob: bytes, effnum: int, staged: Staged, *, mode: str = "rework", caster: str = "player",
        roll: int = 0, vram_fill: int = 0, motion_frames: int = 1, max_frames: int = 8000,
        timeout: float = 120.0, progress: Optional[Callable[[int], None]] = None,
        python: Optional[str] = None, bone_count: Optional[int] = None, keep_prims: bool = False) -> dict:
    """Play ``blob`` as effect ``effnum`` in a child process on the ``staged`` plugin. Returns the study
    host's summary (plus ``rows``, the per-frame table) with ``outcome`` / ``returncode`` / ``seconds`` /
    ``plugin_sha256`` / ``stderr_tail``. ``progress(frame_index)`` is called as the child reports.
    ``bone_count`` / ``keep_prims`` are ``stepper.play``'s creature and primitive opt-ins."""
    if caster not in core.CASTERS:
        raise ValueError("caster must be one of %s, not %r" % (sorted(core.CASTERS), caster))
    if mode not in ("rework", "legacy"):
        raise ValueError("mode must be 'rework' or 'legacy', not %r" % mode)
    import ff9mapkit
    pkg = Path(ff9mapkit.__file__).resolve().parent
    args = {"root": str(pkg.parent), "pkg": str(pkg), "bin": str(staged.dir), "sha": staged.sha256,
            "effnum": int(effnum), "mode": mode, "caster": caster, "roll": int(roll),
            "vram_fill": int(vram_fill), "motion_frames": int(motion_frames), "max_frames": int(max_frames),
            "bone_count": None if bone_count is None else int(bone_count), "keep_prims": bool(keep_prims)}
    rc, out_lines, err, timed_out, seconds = _launch(args, blob, timeout=timeout, progress=progress,
                                                     python=python)
    result = None
    for line in out_lines:
        if line.startswith(RESULT_TAG):
            try:
                result = json.loads(line[len(RESULT_TAG):])
                _decode_prims(result)
            except (ValueError, TypeError, AttributeError):    # cut off by a kill mid-write: no result
                result = None
    res = result or {"effect": effnum, "container_sha256": hashlib.sha256(blob).hexdigest()}
    refused = _refused(err)
    outcome = "refused" if refused is not None and rc == REFUSED_RC else \
        core.classify(rc, err, timed_out, result is not None)
    res.update(outcome=outcome, returncode=rc, seconds=seconds, plugin_sha256=staged.sha256,
               stderr_tail=[ln for ln in err.splitlines() if ln.strip()][-3:])
    if outcome == "refused":
        res["refused"] = refused
    return res


def _launch(args: dict, blob: bytes, *, timeout: float, progress=None, python: Optional[str] = None,
            script: str = _BOOTSTRAP):
    """Start ``python -I -c script json(args)`` in a kill-on-close job, feed ``blob`` on stdin, relay progress
    lines, wait at most ``timeout`` s. -> ``(returncode | None, stdout lines, stderr, timed_out, seconds)``."""
    t0 = time.time()
    proc = subprocess.Popen([python or sys.executable, "-I", "-c", script, json.dumps(args)],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    job = _job_for(proc)
    out_lines, err_chunks = [], []

    def _pump_out():
        for raw in proc.stdout:
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            if line.startswith(PROGRESS_TAG):
                if progress is not None:
                    try:
                        progress(int(line[len(PROGRESS_TAG):]))
                    except Exception:                          # a progress sink must never kill the run
                        pass
            else:
                out_lines.append(line)

    def _pump_err():
        err_chunks.append(proc.stderr.read().decode("utf-8", "replace"))

    def _feed():
        try:
            proc.stdin.write(blob)
            proc.stdin.close()
        except (OSError, ValueError):                          # the child died (or was killed) before reading
            pass

    # the container is fed from a thread so the deadline below covers a child that never reads it
    threads = [threading.Thread(target=f, daemon=True) for f in (_pump_out, _pump_err, _feed)]
    for t in threads:
        t.start()
    timed_out = False
    try:
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            proc.kill()
            proc.wait()
    finally:
        _close_job(job)
    for t in threads:
        t.join(timeout=10)
    rc = None if timed_out else proc.returncode
    return rc, out_lines, "".join(err_chunks), timed_out, round(time.time() - t0, 2)


# ============================================================== the child
def _install_no_dialog(bin_dir: Path) -> None:
    """Route the plugin's CRT asserts/aborts to stderr. MUST run before the plugin loads (the CRT's
    default is a modal dialog on the user's desktop)."""
    import ctypes as C
    os.add_dll_directory(str(bin_dir))
    C.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)
    crt = C.CDLL(str(bin_dir / "msvcr120.dll"))
    crt._set_error_mode(1)                                   # _OUT_TO_STDERR
    crt._set_abort_behavior(0, 0x1 | 0x2)                    # no abort message box, no WER report


def _refuse(reason: str) -> int:
    sys.stderr.write(REFUSED_TAG + reason + "\n")
    sys.stderr.flush()
    return REFUSED_RC


def child_main(a: dict) -> int:
    """The child: read the container from stdin, check the staged plugin, load it, check the loaded image,
    play, print the result. Every check that fails is a REFUSAL (``REFUSED_TAG`` + exit ``REFUSED_RC``)."""
    import ctypes as C
    from .. import sfxplugin
    from . import memory, stepper
    blob = sys.stdin.buffer.read()
    bin_dir = Path(a["bin"])
    sha = sha256_file(bin_dir / PLUGIN)                       # the file THIS process loads, hashed here
    if sha != a["sha"]:
        return _refuse("the staged plugin changed since it was staged (%s != %s)" % (sha[:16], a["sha"][:16]))
    pin = sfxplugin.PINNED_BUILDS.get(sha)
    if pin is None or pin["arch"] != "x64":                   # checked BEFORE LoadLibrary runs its DllMain
        return _refuse("the staged plugin %s... is not a pinned x64 build" % sha[:16])
    _install_no_dialog(bin_dir)
    dll = C.CDLL(str(bin_dir / PLUGIN))
    try:
        image = memory.PinnedImage(memory.ProcessMemory(), dll._handle, sha)
    except memory.PinError as e:
        return _refuse(str(e))

    def _progress(f):
        print(PROGRESS_TAG + str(f), flush=True)

    if a.get("bone_count") is not None and not image.creature_pins:
        return _refuse("the pinned build has no measured creature offsets (sfxplugin host pins)")
    res = stepper.play(dll, blob, a["effnum"], image=image, mode=a["mode"], caster=a["caster"],
                       motion_frames=a["motion_frames"], max_frames=a["max_frames"], roll=a["roll"],
                       vram_fill=a["vram_fill"], progress=_progress, bone_count=a.get("bone_count"),
                       keep_prims=bool(a.get("keep_prims")))
    _encode_prims(res)
    print(RESULT_TAG + json.dumps(res, default=list), flush=True)
    return 0
