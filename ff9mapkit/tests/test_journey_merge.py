#!/usr/bin/env python3
"""journey.merge_dists -- the single-folder journey deploy: union built campaign dists (+ the hub) into ONE
mod folder. The journey's id/FBG/EVT/text-block disjointness makes the per-field assets union cleanly; the
root DictionaryPatch/BattlePatch are concatenated verbatim (NOT deduped); the fixed-path start-state CSVs
collide, so the entry campaign wins. Pure/offline.
"""
from __future__ import annotations

from types import SimpleNamespace

from ff9mapkit import journey as J
from ff9mapkit import deploy as D
from ff9mapkit import stamp
from ff9mapkit.editor import jobs


def test_single_folder_marker_recognizes_own_redeploy(tmp_path):
    # The wholesale-replace guard must NOT false-abort when re-deploying the SAME journey whose ids changed (a
    # re-fork): the `.ff9journey` marker identifies the folder as ours. Mirrors the FF9Playthrough s_gate re-fork.
    man = SimpleNamespace(rows=[SimpleNamespace(id="ff9_playthrough")])
    root = tmp_path / "FF9CustomMap-ff9playthrough"
    root.mkdir()
    assert not D._folder_is_ours(root, man)                              # no marker -> treated as a foreign mod
    assert not D._folder_is_ours(root, SimpleNamespace(rows=[]))         # ...by a hub without stories too
    (root / D._JOURNEY_MARKER).write_text(D._journey_signature(man), encoding="utf-8")
    assert D._folder_is_ours(root, man)                                  # our marker -> ours (overwrite is safe)
    assert not D._folder_is_ours(root, SimpleNamespace(rows=[SimpleNamespace(id="other")]))  # different journey
    more = SimpleNamespace(rows=[SimpleNamespace(id="other"), *man.rows])
    assert D._folder_is_ours(root, more)                                 # a story more in the hub
    (root / D._JOURNEY_MARKER).write_text(D._journey_signature(more), encoding="utf-8")
    assert D._folder_is_ours(root, man)                                  # ...and one taken out again: said "UNRELATED mod"


def _mkdist(root, *, fields, battle, csv_marker, asset, mesid, item_text=False):
    """A minimal built mod dist mirroring the real layout: a disjoint FieldMaps asset dir + a disjoint
    <mesid>.mes dialogue block under FF9_Data (NOT StreamingAssets!), a (colliding) start-state CSV, a
    DictionaryPatch (FieldScene lines), a BattlePatch (Battle:/Music: pairs), optionally a TextPatch, a
    ModDescription."""
    fm = root / "StreamingAssets" / "assets" / "resources" / "FieldMaps" / asset
    fm.mkdir(parents=True)
    (fm / "x.bytes").write_text("a", encoding="utf-8")
    mes = root / "FF9_Data" / "embeddedasset" / "text" / "us" / "field"     # the dialogue text lives HERE
    mes.mkdir(parents=True)
    (mes / f"{mesid}.mes").write_text(f"dialogue-{mesid}", encoding="utf-8")
    csvd = root / "StreamingAssets" / "Data" / "Items"
    csvd.mkdir(parents=True)
    (csvd / "InitialItems.csv").write_text(csv_marker, encoding="utf-8")
    (root / "DictionaryPatch.txt").write_text(
        "\n".join(f"FieldScene {i} 11 N{i} N{i} 20000" for i in fields) + "\n", encoding="utf-8")
    (root / "BattlePatch.txt").write_text(
        "\n".join(f"Battle: {s}\nMusic: 0" for s in battle) + "\n", encoding="utf-8")
    # ForkDonorPatch.txt: the per-campaign fork->donor map (Dante's off-mesh exemption etc.) -- ADDITIVE
    (root / "ForkDonorPatch.txt").write_text(
        "# ff9mapkit fork-fidelity: <forkId> <donorRealId>\n"
        + "\n".join(f"{i} {i - 6000}" for i in fields) + "\n", encoding="utf-8")
    if item_text:
        (root / "TextPatch.txt").write_text(f">DATABASE find/replace {asset}\n", encoding="utf-8")
    (root / "ModDescription.xml").write_text("<Mod></Mod>", encoding="utf-8")
    return root


def test_merge_dists_unions_assets_concats_patches_entry_csv_wins(tmp_path):
    d1 = _mkdist(tmp_path / "d1", fields=[6000, 6001], battle=[336], csv_marker="CAMPAIGN_A", asset="FBG_A",
                 mesid=20000, item_text=True)
    d2 = _mkdist(tmp_path / "d2", fields=[6200, 6201], battle=[337], csv_marker="CAMPAIGN_B_ENTRY", asset="FBG_B",
                 mesid=20001, item_text=True)
    out = tmp_path / "merged"
    info = J.merge_dists([d1, d2], out=out, folder_name="FF9CustomMap-jtest", entry_dist=d2)

    base = out / "StreamingAssets" / "assets" / "resources" / "FieldMaps"
    assert (base / "FBG_A" / "x.bytes").is_file() and (base / "FBG_B" / "x.bytes").is_file()  # disjoint assets union

    # the dialogue text under FF9_Data/ (NOT StreamingAssets) must be carried -- both campaigns' blocks
    mesdir = out / "FF9_Data" / "embeddedasset" / "text" / "us" / "field"
    assert (mesdir / "20000.mes").is_file() and (mesdir / "20001.mes").is_file()

    dp = (out / "DictionaryPatch.txt").read_text(encoding="utf-8")
    assert dp.count("FieldScene") == 4 and "6000" in dp and "6201" in dp                       # all lines concatenated

    bp = (out / "BattlePatch.txt").read_text(encoding="utf-8")
    # both campaigns' battles + Music: 0 NOT deduped away (the bug a naive line-dedup would cause)
    assert "Battle: 336" in bp and "Battle: 337" in bp and bp.count("Music: 0") == 2

    tp = (out / "TextPatch.txt").read_text(encoding="utf-8")                                   # item-text concatenated
    assert "FBG_A" in tp and "FBG_B" in tp

    # ★ the Dante regression: ForkDonorPatch is ADDITIVE -> BOTH campaigns' fork->donor maps must survive
    # (entry-last-wins-copy kept only the entry's, silently breaking every other campaign's special-case gates).
    fd = (out / "ForkDonorPatch.txt").read_text(encoding="utf-8")
    assert "6000 0" in fd and "6200 200" in fd and "6201 201" in fd                            # campaign A AND B maps

    csv = out / "StreamingAssets" / "Data" / "Items" / "InitialItems.csv"
    assert csv.read_text(encoding="utf-8") == "CAMPAIGN_B_ENTRY"                                # entry dist (last) wins

    assert "FF9CustomMap-jtest" in (out / "ModDescription.xml").read_text(encoding="utf-8")
    assert info["fields"] == 4 and info["dists_merged"] == 2


def test_merge_dists_overwrites_an_existing_out_and_handles_no_battlepatch(tmp_path):
    d1 = _mkdist(tmp_path / "d1", fields=[6000], battle=[336], csv_marker="A", asset="FBG_A", mesid=20000)
    (d1 / "BattlePatch.txt").unlink()                          # a campaign with no scripted-battle BGM
    out = tmp_path / "merged"
    out.mkdir()
    (out / "stale.txt").write_text("old", encoding="utf-8")    # a prior merge that must be wiped
    J.merge_dists([d1], out=out, folder_name="FF9CustomMap-x", entry_dist=d1)
    assert not (out / "stale.txt").exists()                    # out is rebuilt, not appended to
    assert not (out / "BattlePatch.txt").exists()              # no BattlePatch when no dist has one
    assert (out / "DictionaryPatch.txt").read_text(encoding="utf-8").count("FieldScene") == 1


def _recorded(dist, *rooms, built="2026-01-01T00:00:00Z"):
    """The record that a build leaves of itself."""
    (dist / ".ff9build.json").unlink(missing_ok=True)
    members = [{"name": f"N{i}", "id": i, "text_block": i, "flag_lo": None, "flag_hi": None} for i in rooms]
    stamp.write(dist, stamp.finalize({"built_utc": built, "mod_name": dist.name, "source": f"{dist.name}/campaign.toml",
                                      "members": members}, dist))
    return dist


def test_a_merged_folder_has_the_record_of_all_its_rooms(tmp_path):
    """It kept the one of the campaign that was copied last: `verify-build` found the files of all the others wrong, and
    whoever asked which rooms the folder has got one campaign's."""
    d1 = _recorded(_mkdist(tmp_path / "d1", fields=[6000, 6001], battle=[336], csv_marker="A", asset="FBG_A", mesid=20000),
                   6000, 6001)
    d2 = _recorded(_mkdist(tmp_path / "d2", fields=[6200], battle=[337], csv_marker="B", asset="FBG_B", mesid=20001),
                   6200, built="2026-01-02T00:00:00Z")
    old = _mkdist(tmp_path / "old", fields=[6300], battle=[338], csv_marker="C", asset="FBG_C", mesid=20002)
    out = tmp_path / "merged"
    J.merge_dists([d1, d2, old], out=out, folder_name="FF9CustomMap-jtest", entry_dist=d1)
    (out / D._JOURNEY_MARKER).write_text("aerie", encoding="utf-8")           # what the deploy adds is not a change
    record = stamp.read(out)
    assert [m["id"] for m in stamp.members(out)] == [6000, 6001, 6200]
    assert (record["mod_name"], record["built_utc"], record["source"]) == \
        ("FF9CustomMap-jtest", "2026-01-02T00:00:00Z", "d2/campaign.toml, d1/campaign.toml")
    assert stamp.verify(out).clean
    J.merge_dists([old], out=out, folder_name="FF9CustomMap-jtest")
    assert stamp.read(out) is None and stamp.members(out) == []               # built by an older kit: none is made up


def test_the_journal_has_each_chapter_once(tmp_path):
    """Every build writes the kit's whole catalog, and the merge put them behind each other."""
    dists = [_mkdist(tmp_path / f"d{i}", fields=[6000 + i], battle=[336], csv_marker="A", asset=f"FBG_{i}", mesid=20000 + i)
             for i in range(3)]
    for d in dists:
        (d / "JournalPatch.txt").write_text("V\t1\nS\td1\tDisc 1\n", encoding="utf-8")
    info = J.merge_dists(dists, out=tmp_path / "merged", folder_name="M")
    assert (tmp_path / "merged" / "JournalPatch.txt").read_text(encoding="utf-8") == "V\t1\nS\td1\tDisc 1\n"
    assert info["replaced"] == []


def test_the_shops_of_two_campaigns_are_all_open(tmp_path):
    """One campaign's shops were gone: the folder had the other's table."""
    legend = "# Comment;Id;Items\n# String;Int32;Int32[]\n"
    rel = "StreamingAssets/Data/Items/ShopItems.csv"
    dists = []
    for name, rows in (("rope", "Rope;40;1\n"), ("lift", "Lift;41;2\nBoth;42;3\n"), ("cafe", "Cafe;43;4\nBoth;42;9\n")):
        d = _mkdist(tmp_path / name / "dist", fields=[6000 + len(dists)], battle=[336], csv_marker="A", asset=f"FBG_{name}",
                    mesid=20000 + len(dists))
        (d / rel).write_text(legend + rows, encoding="utf-8")
        dists.append(d)
    info = J.merge_dists(dists, out=tmp_path / "merged", folder_name="M")
    assert (tmp_path / "merged" / rel).read_text(encoding="utf-8") == legend + "Rope;40;1\nLift;41;2\nBoth;42;9\nCafe;43;4\n"
    assert info["replaced"] == [(f"{rel} (id 42)", "lift", "cafe")]           # only the shop that both have is in the way


def test_deploy_journey_argv_separate_folders_flag():
    a = jobs.deploy_journey_argv("/repo", "j.toml", apply=True, separate_folders=True)
    assert "--separate-folders" in a and "--apply" in a
    b = jobs.deploy_journey_argv("/repo", "j.toml", apply=True)              # one folder for all is what a deploy does by itself
    assert b[-1] == "--apply"
    # the dry run says what THAT deploy would do, and merges nothing
    c = jobs.deploy_journey_argv("/repo", "j.toml", separate_folders=True)
    assert "--separate-folders" in c and "--apply" not in c
