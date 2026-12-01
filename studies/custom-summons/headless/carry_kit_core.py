r"""Re-carry ``ff9mapkit/ff9mapkit/sfxhost/core.py`` from this folder's ``sfx_host.py`` -- VERBATIM, never by hand.

    py studies\custom-summons\headless\carry_kit_core.py

Run it after any change to the carried parts of ``sfx_host.py`` (``tests/test_sfxhost.py`` fails until you
do), then re-run ``kit_host_parity.py kp1`` -- the calibrated instrument is this folder's host."""
from pathlib import Path

WT = Path(__file__).resolve().parents[3]
SRC = WT / "studies" / "custom-summons" / "headless" / "sfx_host.py"
DST = WT / "ff9mapkit" / "ff9mapkit" / "sfxhost" / "core.py"
lines = SRC.read_text(encoding="utf-8").splitlines()


def span(first_marker, last_exclusive_marker):
    i = next(k for k, ln in enumerate(lines) if ln.startswith(first_marker))
    j = next(k for k, ln in enumerate(lines) if k > i and ln.startswith(last_exclusive_marker))
    return lines[i:j]


blocks = [
    span("#: A node translation beyond this is recycled-arena garbage", "def set_roll("),
    span("# ============================================================== VRAM", "# ============================================================== staging"),
    span("def h_changes(", "def load_container("),
]
# drop the trailing blank lines of each block, keep one blank line between
body = []
for b in blocks:
    while b and not b[-1].strip():
        b = b[:-1]
    body += b + ["", ""]

HEADER = '''r"""THE HOST'S PURE PARTS -- carried VERBATIM from ``studies/custom-summons/headless/sfx_host.py``.

THIS IS A CARRY, NOT A REWRITE (the ``summons/mips.py`` precedent): the plugin's request and init structs,
the start signal, the dice, the VRAM model, the stub host callback (``SFXData.BattleCallbackDummy`` /
``SFX.BattleCallback``, both transcribed from Memoria's open source), the primitive decoder and the per-run
summary are the study's own lines, written here by ``studies/custom-summons/headless/carry_kit_core.py``
and never edited by hand, so the kit host plays a container exactly as the calibrated study host does.
``tests/test_sfxhost.py`` fences the text (everything below the imports IS the study's spans, both ways);
``studies/custom-summons/headless/kit_host_parity.py`` holds the behaviour equal over the stock corpus.
The study file is left untouched (its census boards, gates and study tools patch module globals of their
own copy).

Not carried here: the study's staging, child relaunch, census and CLI (the kit's are ``stage.py`` and
``child.py``), and ``set_roll`` (the kit seeds the generator through ``memory.PinnedImage``, which re-checks
the loaded module before writing).

Pure: ``ctypes`` appears only to read and write the plugin's buffers inside the child; nothing here loads
a DLL, touches the install or writes a file.
"""
from __future__ import annotations

import ctypes as C
import hashlib
import struct
from collections import Counter, defaultdict
from typing import Dict, List, Optional, Sequence, Tuple

'''
DST.parent.mkdir(parents=True, exist_ok=True)
DST.write_text(HEADER + "\n".join(body).rstrip() + "\n", encoding="utf-8", newline="\n")
print(DST, len(body), "lines carried")
