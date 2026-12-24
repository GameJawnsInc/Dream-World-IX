#!/usr/bin/env python3
"""journey.merge_dists -- the single-folder journey deploy: union built campaign dists (+ the hub) into ONE
mod folder. The journey's id/FBG/EVT/text-block disjointness makes the per-field assets union cleanly; the
root DictionaryPatch/BattlePatch are concatenated verbatim (NOT deduped); the fixed-path start-state CSVs
collide, so the entry campaign wins. Pure/offline.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from ff9mapkit import campaign as C
from ff9mapkit import journey as J
from ff9mapkit import deploy as D
from ff9mapkit import sound as S
from ff9mapkit.editor import jobs


def test_single_folder_marker_recognizes_own_redeploy(tmp_path):
    # The wholesale-replace guard must NOT false-abort when re-deploying the SAME journey whose ids changed (a
    # re-fork): the `.ff9journey` marker identifies the folder as ours. Mirrors the FF9Playthrough s_gate re-fork.
    man = SimpleNamespace(journeys=[SimpleNamespace(id="ff9_playthrough")])
    root = tmp_path / "FF9CustomMap-ff9playthrough"
    root.mkdir()
    assert not D._folder_is_ours(root, man)                              # no marker -> treated as a foreign mod
    (root / D._JOURNEY_MARKER).write_text(D._journey_signature(man), encoding="utf-8")
    assert D._folder_is_ours(root, man)                                  # our marker -> ours (overwrite is safe)
    assert not D._folder_is_ours(root, SimpleNamespace(journeys=[SimpleNamespace(id="other")]))  # different journey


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


def test_deploy_journey_argv_single_folder_flag():
    a = jobs.deploy_journey_argv("/repo", "j.toml", apply=True, single_folder=True)
    assert "--single-folder" in a and "--apply" in a
    b = jobs.deploy_journey_argv("/repo", "j.toml", apply=True, single_folder=False)
    assert "--single-folder" not in b
    # single_folder is gated under --apply (a dry-run never merges)
    c = jobs.deploy_journey_argv("/repo", "j.toml", single_folder=True)
    assert "--single-folder" not in c and "--apply" not in c


# ---- one song list per journey -------------------------------------------------------------------------------
@pytest.fixture
def musical(tmp_path, monkeypatch):
    """Two campaigns whose rooms each ship a track. The build is faked down to its real song mint, the only part
    under test; ``rooms`` is what each campaign's rooms are, ``played`` the song id each built room plays."""
    from ff9mapkit.content import music
    monkeypatch.setattr(S, "read_manifest", lambda kind="music", game=None: [
        {"id": 0, "resource_id": "Sounds01/BGM_/music006", "type": "Music"}])
    monkeypatch.setattr(S, "ini_volume", lambda kind, game=None: None)

    def fake_encode(src, dest, **kw):
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(src.read_bytes())
    monkeypatch.setattr(S, "encode_ogg", fake_encode)
    rooms, played = {"one": [6000, 6001], "two": [6200]}, {}

    def fake_build(campaign_path, *, out, **kw):
        for fid in rooms[campaign_path.parent.name]:
            track = tmp_path / f"{fid}.wav"
            track.write_bytes(b"track %d" % fid)
            played[fid] = music.mint_field_theme({"file": track.name}, tmp_path, out, field_id=fid)["song_id"]
        (out / "DictionaryPatch.txt").write_text(
            "".join(f"FieldScene {f} 11 N{f} N{f} 20000\n" for f in rooms[campaign_path.parent.name]), encoding="utf-8")
    monkeypatch.setattr(C, "build_campaign", fake_build)
    monkeypatch.setattr(J, "manifest_flag_names", lambda m: {})
    steps = [SimpleNamespace(folder=f, campaign_path=tmp_path / f / "campaign.toml", flag_base=8712, seed_blocks=None,
                             text_block_base=None, mod_folder=f"FF9CustomMap-{f}", id_lo=lo, id_hi=lo + 99)
             for f, lo in (("one", 6000), ("two", 6200))]
    plan = SimpleNamespace(campaign_steps=steps, hub_field_id=4600, entry_field_id=None, links=[])
    return SimpleNamespace(plan=plan, rooms=rooms, played=played, said=[], build=fake_build)


def _build(m, live_roots=()):
    return D._build_journey_campaigns(None, m.plan, live_roots=live_roots, allow_reflow=False, out=m.said.append,
                                      err=m.said.append)


def _songs(root):
    rows = S.parse_manifest(S.manifest_override_path(root).read_text(encoding="utf-8"))
    assert rows[0]["id"] == 0, "the override REPLACES the stock table, so it must carry it"
    return {r["id"]: r["resource_id"].rsplit("/", 1)[-1] for r in rows if r["id"] >= 1000}


def test_a_journeys_campaigns_share_one_song_list(tmp_path, musical):
    """Each campaign numbered its songs from 1000 on its own. Every dist now carries the WHOLE list: stacked as
    several folders, whichever manifest the game reads must give each id the one right song."""
    built = _build(musical)
    want = {1000: "field6000", 1001: "field6001", 1002: "field6200"}
    assert musical.played == {6000: 1000, 6001: 1001, 6200: 1002}
    assert [_songs(d) for d in built.values()] == [want, want]


def test_a_journey_redeploy_keeps_the_ids_the_game_has(tmp_path, musical):
    import shutil
    built = _build(musical)
    live = tmp_path / "live"
    J.merge_dists(list(built.values()), out=live, folder_name="x")
    for d in built.values():
        shutil.rmtree(d)                                                  # a fresh checkout: only the game knows
    musical.rooms["one"] = [6000, 6001, 6002]                             # a new track, in the FIRST campaign
    _build(musical, [live])
    assert musical.played == {6000: 1000, 6001: 1001, 6002: 1003, 6200: 1002}


def test_campaigns_that_were_built_alone_are_renumbered_apart(tmp_path, musical):
    for s in musical.plan.campaign_steps:                                 # each dist from its own build-all
        musical.build(s.campaign_path, out=s.campaign_path.parent / "dist")
    assert musical.played[6000] == musical.played[6200] == 1000
    _build(musical)
    assert len(set(musical.played.values())) == 3
    assert not [w for w in musical.said if "!!" in w], "a room's own song is renumbered, not lost"


def test_a_song_added_by_hand_is_kept_or_its_clash_is_named(tmp_path, musical):
    wav = tmp_path / "hand.wav"
    wav.write_bytes(b"hand")
    one, two = (s.campaign_path.parent / "dist" for s in musical.plan.campaign_steps)
    S.mint_song(wav, one, new_id=1500, set_priority=False)
    S.mint_song(wav, two, new_id=1500, resource_id="Sounds01/BGM_/other", set_priority=False)
    built = _build(musical)
    assert _songs(built["two"])[1500] == "custom1500"
    assert any("song 1500 (Sounds01/BGM_/other) clashes" in w for w in musical.said)


def test_a_failed_campaign_build_leaves_its_old_song_list(tmp_path, musical, monkeypatch):
    built = _build(musical)
    before = S.manifest_override_path(built["two"]).read_bytes()
    musical.rooms["one"].append(6002)

    def fail_on_two(campaign_path, **kw):
        if campaign_path.parent.name == "two":
            raise C.CampaignError("broken")
        musical.build(campaign_path, **kw)
    monkeypatch.setattr(C, "build_campaign", fail_on_two)
    assert _build(musical) is None and "two does not build" in musical.said[-1]
    assert S.manifest_override_path(built["two"]).read_bytes() == before


def test_a_single_folder_journey_installs_every_campaigns_songs(tmp_path, musical, monkeypatch):
    from ff9mapkit import build as B
    game = tmp_path / "game"
    game.mkdir()
    monkeypatch.setattr(J, "generate_hub", lambda *a, **k: None)
    monkeypatch.setattr(B.FieldProject, "load", classmethod(lambda cls, p: None))
    monkeypatch.setattr(B, "build_mod", lambda projs, out, **k: out.mkdir(parents=True))
    monkeypatch.setattr(D, "_run_links", lambda *a, **k: (None, True))
    man = SimpleNamespace(journeys=[SimpleNamespace(id="j")], hub={"name": "H"}, path=tmp_path / "journeys.toml")
    for _ in range(2):
        rc, _rev = D._apply_journey_single(man, musical.plan, game=game, newgame="none", single_folder="J",
                                           allow_collision=False, hub_out=None, backups_dir=tmp_path / "b",
                                           reverts_dir=tmp_path / "r", out=musical.said.append, err=musical.said.append)
        assert rc == 0, musical.said
        live = game / "FF9CustomMap-J"
        assert _songs(live) == {1000: "field6000", 1001: "field6001", 1002: "field6200"}
        for fid in (6000, 6001, 6200):
            assert (live / S.override_rel_path(f"Sounds01/BGM_/field{fid}")).read_bytes() == b"track %d" % fid


def test_merge_dists_pools_the_song_lists_and_refuses_a_shared_id(tmp_path):
    def dist(name, *rows):
        p = S.manifest_override_path(tmp_path / name)
        p.parent.mkdir(parents=True)
        p.write_text(S.serialize_manifest([{"id": 0, "resource_id": "stock"}]
                                          + [{"id": i, "resource_id": r} for i, r in rows]), encoding="utf-8")
        return tmp_path / name
    a, b, c = dist("a", (1000, "x/A")), dist("b", (1001, "x/B")), dist("c", (1000, "x/C"))
    J.merge_dists([a, b], out=tmp_path / "ab", folder_name="m", entry_dist=a)
    assert _songs(tmp_path / "ab") == {1000: "A", 1001: "B"}
    with pytest.raises(J.JourneyError, match="1000"):
        J.merge_dists([a, c], out=tmp_path / "ac", folder_name="m")
