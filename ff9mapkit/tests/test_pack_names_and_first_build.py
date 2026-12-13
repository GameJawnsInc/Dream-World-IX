"""Small truths the S7 / 04 walks caught in the output a user reads.

* A mod zipped (or installed) under another folder name kept "FF9CustomMap" in its ModDescription.xml, so the
  Memoria launcher listed it by the old name.
* The first build into an empty folder said "unchanged since the last build" -- there was no last build.
"""
from __future__ import annotations

import zipfile

from ff9mapkit import pack, stamp

_MD = ("<Mod>\n    <Name>FF9CustomMap</Name>\n    <Author>me</Author>\n"
       "    <InstallationPath>FF9CustomMap</InstallationPath>\n    <Category></Category>\n"
       "    <Description>d</Description>\n</Mod>\n")


def test_renamed_mod_description_sets_both_names_and_keeps_the_rest():
    out = pack.renamed_mod_description(_MD, "MyCampaign")
    assert "<Name>MyCampaign</Name>" in out and "<InstallationPath>MyCampaign</InstallationPath>" in out
    assert "<Author>me</Author>" in out and "<Description>d</Description>" in out


def test_a_zip_names_its_mod_for_the_folder_it_ships_as(tmp_path):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "ModDescription.xml").write_text(_MD, encoding="utf-8")
    (dist / "DictionaryPatch.txt").write_text("FieldScene 4200 20 X X 4200\n", encoding="utf-8")
    z = pack.pack_mod(dist, tmp_path / "m.zip", name="MyCampaign")
    with zipfile.ZipFile(z) as zf:
        md = zf.read("MyCampaign/ModDescription.xml").decode("utf-8")
        assert zf.read("MyCampaign/DictionaryPatch.txt").startswith(b"FieldScene 4200")
    assert "<InstallationPath>MyCampaign</InstallationPath>" in md


def test_a_first_build_is_called_a_first_build():
    d = stamp.diff(None, {"members": [{"name": "A"}, {"name": "B"}]})
    assert d.render() == "first build of this folder (2 members)" and not d.changed and not d.blocking
