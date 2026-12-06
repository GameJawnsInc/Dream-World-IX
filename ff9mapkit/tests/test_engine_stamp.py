"""[s173] The engine stamp: the Dream World IX identity ``tools/build_memoria.py`` writes into Assembly-CSharp.dll's
ProductVersion and the Memoria launcher reads back to show its DWIX badge.

Two languages hold the contract -- the kit formats and parses it here, the launcher parses it in C#
(``Memoria.Launcher/Launcher/DwixEngineMarker.cs``, shipped as ``memoria-patches/s173-dwix-engine-marker.patch``) -- so
the two patterns are pinned to each other from the patch bytes: a stamp one side writes, the other side must read.
"""
from __future__ import annotations

import pathlib
import re
import sys
from datetime import date

import pytest

from ff9mapkit import memoria

REPO = pathlib.Path(__file__).resolve().parents[2]
S173 = REPO / "memoria-patches" / "s173-dwix-engine-marker.patch"


def test_format_and_parse_round_trip():
    stamp = memoria.format_engine_stamp("1.0.0b23", "s173", date(2026, 11, 9))
    assert stamp == "DWIX 1.0.0b23 (s173) on Memoria 2026.11.09"
    assert memoria.parse_engine_stamp(stamp) == {"version": "1.0.0b23", "top_patch": "s173", "base": "2026.11.09"}
    assert memoria.parse_engine_stamp(memoria.format_engine_stamp("dev")) == \
        {"version": "dev", "top_patch": None, "base": None}


@pytest.mark.parametrize("version", ["1.0;b23", "1.0,b23", "", "dev build", "$(x)"])
def test_format_refuses_a_stamp_the_launcher_could_not_read(version):
    with pytest.raises(ValueError):
        memoria.format_engine_stamp(version, "s173", date(2026, 11, 9))


@pytest.mark.parametrize("text", [None, "", "1.1.9833.34135", "dwix dev", "DWIX ", "Memoria DWIX dev"])
def test_parse_rejects_anything_that_is_not_a_stamp(text):
    # "1.1.9833.34135" is what a STOCK engine's ProductVersion reads (measured on the live install, 2026-12-05)
    assert memoria.parse_engine_stamp(text) is None


def test_the_launcher_parses_the_same_pattern():
    """The C# regex in the s173 patch is the kit's, group syntax aside: a drift here is a stamp the build writes and
    the launcher silently ignores (no badge, no error)."""
    added = "\n".join(ln[1:] for ln in S173.read_text(encoding="utf-8").splitlines() if ln.startswith("+"))
    m = re.search(r'@"(\^DWIX [^"]+)"', added)
    assert m, "the s173 patch lost DwixEngineMarker's StampPattern -- re-point this test"
    csharp = m.group(1).replace("(?<", "(?P<")
    assert csharp == memoria.ENGINE_STAMP_RE.pattern
    assert 'Groups["version"]' in added and 'Groups["top"]' in added and 'Groups["base"]' in added


def test_the_engine_csproj_turns_the_property_into_the_product_version():
    text = S173.read_text(encoding="utf-8")
    assert "DwixEngineStamp" in text and "AssemblyInformationalVersionAttribute" in text
    assert "Condition=\"'$(DwixEngineStamp)' != ''\"" in text      # no property, no stamp: as stock


@pytest.mark.skipif(sys.platform != "win32", reason="the version resource is read through version.dll")
def test_read_product_version_reads_a_real_version_resource(tmp_path):
    # calibrate the reader on a PE we know has one (this interpreter) before trusting a None from it
    got = memoria.read_product_version(sys.executable)
    assert got and got[0].isdigit(), got
    junk = tmp_path / "Assembly-CSharp.dll"
    junk.write_bytes(b"not a PE file")
    assert memoria.read_product_version(junk) is None
    assert memoria.read_engine_stamp(junk) is None
    assert memoria.read_product_version(tmp_path / "missing.dll") is None
