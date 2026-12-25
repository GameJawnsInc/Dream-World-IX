"""The tk-free build/deploy/import job layer (:mod:`ff9mapkit.editor.jobs`): argv builders + the file-kind
detector + the deploy-target reader -- the backend the Build & Deploy and Import GUIs are a view over. No
Tk, no Qt, no game install needed (these are pure path/argv shape, the part worth pinning)."""

from __future__ import annotations

import sys

import pytest

from ff9mapkit.editor import jobs


# --------------------------------------------------------------------------- import argv
def test_import_args_native_full_carry():
    a = jobs.import_args("alexandria", out="/o", field_id=4003, art="native",
                         carry_npcs=True, carry_text=True, dialogue_stubs=False, save_moogle=False)
    assert a == ["import", "alexandria", "--out", "/o", "--id", "4003", "--native",
                 "--graft-player-funcs", "--carry-text"]


def test_import_args_borrow_bare_room():
    a = jobs.import_args("100", out="/o", field_id=4003, art="borrow",
                         carry_npcs=False, carry_text=False)
    assert a == ["import", "100", "--out", "/o", "--id", "4003"]


def test_import_args_editable_with_name_and_save_moogle():
    a = jobs.import_args("grgr", out="/o", field_id=5000, name="GRGR", art="editable",
                         carry_npcs=False, carry_text=False, dialogue_stubs=True, save_moogle=True)
    assert a[:7] == ["import", "grgr", "--out", "/o", "--id", "5000", "--name"]
    assert "--editable" in a and "--graft-player-funcs" in a       # save-moogle implies the player-func graft
    assert "--dialogue" in a and "--save-moogle" in a and "--carry-text" not in a


def test_import_args_verbatim_truest_fork():
    # the recommended path: --verbatim ships the donor's whole .eb + .mes (real logic) -- a short command.
    a = jobs.import_args("100", out="/o", field_id=4003, verbatim=True)
    assert a == ["import", "100", "--out", "/o", "--id", "4003", "--verbatim"]


def test_import_args_verbatim_ignores_art_and_carry():
    # verbatim implies --native + carries everything itself, so NO art/carry flags are emitted (only --verbatim).
    a = jobs.import_args("grgr", out="/o", field_id=5000, name="GRGR", art="editable",
                         carry_npcs=True, carry_text=True, dialogue_stubs=True, save_moogle=True, verbatim=True)
    assert a == ["import", "grgr", "--out", "/o", "--id", "5000", "--name", "GRGR", "--verbatim"]
    assert not any(f in a for f in ("--native", "--editable", "--graft-player-funcs", "--carry-text",
                                    "--dialogue", "--save-moogle"))


def test_import_args_close_exits():
    # re-authorable: --close-exits rides along (every [[gateway]] written blocked = true) ...
    a = jobs.import_args("350", out="/o", field_id=4003, art="editable", carry_npcs=False,
                         carry_text=False, close_exits=True)
    assert a == ["import", "350", "--out", "/o", "--id", "4003", "--editable", "--close-exits"]
    # ... off by default, and dropped on a verbatim fork (the CLI refuses the pair -- rc 2)
    assert "--close-exits" not in jobs.import_args("350", out="/o", field_id=4003)
    assert "--close-exits" not in jobs.import_args("350", out="/o", field_id=4003, verbatim=True,
                                                   close_exits=True)


def test_import_args_verbatim_native_default_combo():
    # the EXACT combo the GUI passes (art='native' is the default + verbatim): --verbatim short-circuits BEFORE
    # the art branch, so it does NOT also emit --native (pins the early-return order against a refactor).
    a = jobs.import_args("100", out="/o", field_id=4003, art="native", verbatim=True)
    assert a == ["import", "100", "--out", "/o", "--id", "4003", "--verbatim"]


def test_import_args_swap_player_lands_before_verbatim_return():
    # --swap-player implies --verbatim in the CLI, so the swap flags must land BEFORE the verbatim short-
    # circuit (the GUI sends verbatim=True when a swap is set). --neutralize-gestures rides along.
    a = jobs.import_args("100", out="/o", field_id=4003, verbatim=True,
                         swap_player="vivi", neutralize_gestures=True)
    assert a == ["import", "100", "--out", "/o", "--id", "4003",
                 "--swap-player", "vivi", "--neutralize-gestures", "--verbatim"]


def test_import_args_swap_player_emitted_on_reauthorable_path_too():
    # a swap on the re-authorable path still emits the flags (the CLI forces verbatim there); a bare model
    # id works as WHO, and --neutralize-gestures is omitted unless ticked.
    a = jobs.import_args("100", out="/o", field_id=4003, art="native", carry_npcs=False, carry_text=False,
                         swap_player="199")
    assert a[a.index("--swap-player") + 1] == "199" and "--native" in a
    assert "--neutralize-gestures" not in a


# --------------------------------------------------------------------------- import-chain (region fork) argv
def test_import_chain_args_dryrun_default_whole_zone_verbatim():
    # no out -> the DRY-RUN (blast-radius preview); whole-zone + verbatim are the GUI defaults
    a = jobs.import_chain_args("300")
    assert a == ["import-chain", "300", "--whole-zone", "--verbatim"]
    assert "--out" not in a                                            # dry-run touches nothing


def test_import_chain_args_fork_with_options():
    a = jobs.import_chain_args("50,100,64", out="/c", id_base=6000, name_prefix="OPEN")
    assert a[:3] == ["import-chain", "50,100,64", "--whole-zone"]
    assert a[a.index("--out") + 1] == "/c"
    assert a[a.index("--id-base") + 1] == "6000" and a[a.index("--name-prefix") + 1] == "OPEN"
    assert "--fresh-ids" not in a                                      # stable ids are the default (saves survive)


def test_import_chain_args_fresh_ids_and_no_flags_off():
    # --fresh-ids only when ticked; whole_zone/verbatim togglable off
    a = jobs.import_chain_args("300", out="/c", whole_zone=False, verbatim=False, fresh_ids=True)
    assert a == ["import-chain", "300", "--out", "/c", "--fresh-ids"]


def test_import_chain_args_idbase_blank_vs_zero():
    # blank id_base (the GUI sends None) OMITS --id-base so the CLI/.ff9deploy.toml default applies;
    # id_base=0 is still emitted (the guard is `is not None`, not truthiness)
    assert "--id-base" not in jobs.import_chain_args("300", out="/c", id_base=None)
    z = jobs.import_chain_args("300", out="/c", id_base=0)
    assert z[z.index("--id-base") + 1] == "0"


def test_import_chain_args_single_toggles_and_optional_kwargs():
    # each flag is independently controlled
    assert jobs.import_chain_args("300", out="/c", whole_zone=True, verbatim=False) == \
        ["import-chain", "300", "--whole-zone", "--out", "/c"]
    assert jobs.import_chain_args("300", out="/c", whole_zone=False, verbatim=True) == \
        ["import-chain", "300", "--verbatim", "--out", "/c"]
    # the optional pass-throughs (GUI-unused today, but the contract is pinned)
    a = jobs.import_chain_args("300", out="/c", flags_per_field=16, max_fields=40, campaign_name="OPEN")
    assert a[a.index("--flags-per-field") + 1] == "16" and a[a.index("--max-fields") + 1] == "40"
    assert a[a.index("--campaign-name") + 1] == "OPEN"


def test_import_chain_args_swap_player_and_neutralize():
    # play the whole chain as one character; --neutralize-gestures rides along when ticked
    a = jobs.import_chain_args("300", out="/c", swap_player="vivi", neutralize_gestures=True)
    assert a[a.index("--swap-player") + 1] == "vivi" and "--neutralize-gestures" in a
    # no swap -> neither flag is emitted (the common case)
    b = jobs.import_chain_args("300", out="/c")
    assert "--swap-player" not in b and "--neutralize-gestures" not in b


def test_import_chain_args_ids_scopes_to_cluster():
    # ids -> --ids (a story-state cluster); it SUPPRESSES --whole-zone even if whole_zone is also True
    a = jobs.import_chain_args("100", out="/c", ids="100-117", whole_zone=True)
    assert a[a.index("--ids") + 1] == "100-117" and "--whole-zone" not in a
    # no ids -> whole_zone path (unchanged)
    b = jobs.import_chain_args("100", out="/c", ids=None, whole_zone=True)
    assert "--whole-zone" in b and "--ids" not in b


# --------------------------------------------------------------------------- deploy / revert argv
def test_build_argv_single_field():
    a = jobs.build_argv("X.field.toml", "/out")
    assert a == [sys.executable, "-m", "ff9mapkit", "build", "X.field.toml", "--out", "/out",
                 "--mod-name", "FF9CustomMap"]


def test_build_campaign_argv():
    assert jobs.build_campaign_argv("c.toml") == [sys.executable, "-m", "ff9mapkit", "build-all", "c.toml"]


def test_deploy_field_argv_runs_the_tool(tmp_path):
    a = jobs.deploy_field_argv(tmp_path, "X.field.toml")
    assert a[0] == sys.executable and a[-1] == "X.field.toml"
    assert a[1].replace("\\", "/").endswith("tools/deploy_field.py")
    # the Build tab names a slot on its radio; passing it makes the deploy land where the label says
    # (CLAUDE.md §3: ALWAYS pass --id -- without it the tool re-reads the pin, else the SHARED 4003 sandbox)
    assert jobs.deploy_field_argv(tmp_path, "X.field.toml", field_id=30004)[-3:] == ["X.field.toml", "--id", "30004"]


def test_deploy_campaign_argv_no_warp_by_default(tmp_path):
    a = jobs.deploy_campaign_argv(tmp_path, "c.toml")
    assert "--apply" in a and "--no-warp" in a
    assert jobs.deploy_campaign_argv(tmp_path, "c.toml", wire_newgame=True)[-1] == "--apply"  # warp on -> no flag


def test_deploy_campaign_argv_threads_mod_folder(tmp_path):
    # the dev/repo path must pin the campaign's DECLARED folder, else deploy_campaign.py falls back to
    # .ff9deploy.toml/FF9CustomMap and silently disagrees with the UI label (the FF9CustomMap-ow redirect bug)
    a = jobs.deploy_campaign_argv(tmp_path, "c.toml", mod_folder="FF9CustomMap-ow")
    assert a[a.index("--mod-folder") + 1] == "FF9CustomMap-ow"
    assert "--mod-folder" not in jobs.deploy_campaign_argv(tmp_path, "c.toml")  # omitted -> back-compat


def test_deploy_battle_argv_optional_trigger(tmp_path):
    assert "--trigger-field" not in jobs.deploy_battle_argv(tmp_path, "b.toml")
    a = jobs.deploy_battle_argv(tmp_path, "b.toml", trigger="4003")
    assert a[-2:] == ["--trigger-field", "4003"]


def test_revert_argv_paths(tmp_path):
    assert jobs.revert_field_argv(tmp_path)[1].replace("\\", "/").endswith("scroll_out/revert_deploy.py")
    assert jobs.revert_campaign_argv(tmp_path)[1].replace("\\", "/").endswith("scroll_out/revert_campaign.py")
    assert jobs.revert_battle_argv(tmp_path) is None                # no revert_battle_*.py -> nothing to undo


# --------------------------------------------------------------------------- detection
def test_detect_kind_field_vs_campaign_vs_battle(tmp_path):
    field = tmp_path / "x.field.toml"
    field.write_text('[field]\nid = 4003\nname = "X"\narea = 11\n', encoding="utf-8")
    assert jobs.detect_kind(field)[0] == "field"
    assert jobs.field_id_name(field) == (4003, "X")

    battle = tmp_path / "b.battle.toml"
    battle.write_text('[battlemap]\nbbg = "BBG_B001"\n', encoding="utf-8")
    assert jobs.detect_kind(battle)[0] == "battle"


def test_detect_kind_journey(tmp_path):
    # a journeys.toml ([hub] + [[journey]]) is a 4th kind -- table-disjoint from field/campaign/battle, and
    # the parsed manifest comes back as the payload (so the Build panel can show the hub/journey counts).
    j = tmp_path / "journeys.toml"
    j.write_text('[hub]\nname = "H"\nid = 4600\n\n[[journey]]\nid = "a"\nentry = 4100\n', encoding="utf-8")
    kind, manifest = jobs.detect_kind(j)
    assert kind == "journey" and manifest is not None and len(manifest.journeys) == 1
    # a field.toml must NOT be mistaken for a journey (no [hub]/[[journey]])
    field = tmp_path / "f.field.toml"
    field.write_text('[field]\nid = 4003\nname = "X"\narea = 11\n', encoding="utf-8")
    assert jobs.detect_kind(field)[0] == "field"


def test_deploy_journey_argv(tmp_path):
    base = jobs.deploy_journey_argv(tmp_path, "j.toml")
    assert base[1].replace("\\", "/").endswith("tools/deploy_journey.py") and base[-1] == "j.toml"
    assert "--apply" not in base and "--apply-links" not in base          # default = a safe dry-run
    ap = jobs.deploy_journey_argv(tmp_path, "j.toml", apply=True, wire_newgame=True)
    assert "--apply" in ap and "--wire-newgame" in ap
    lk = jobs.deploy_journey_argv(tmp_path, "j.toml", apply_links=True)
    assert "--apply-links" in lk and "--apply" not in lk
    # the 3-way New-Game landing: none (no flag) / hub / entry -> --newgame <mode>
    assert "--newgame" not in jobs.deploy_journey_argv(tmp_path, "j.toml", apply=True, newgame="none")
    hub = jobs.deploy_journey_argv(tmp_path, "j.toml", apply=True, newgame="hub")
    assert hub[-2:] == ["--newgame", "hub"]
    ent = jobs.deploy_journey_argv(tmp_path, "j.toml", apply=True, newgame="entry")
    assert ent[-2:] == ["--newgame", "entry"]
    # the dry run is the dry run of THAT deploy: it prints its steps, and refuses what it would refuse
    dry = jobs.deploy_journey_argv(tmp_path, "j.toml", newgame="hub", separate_folders=True)
    assert dry[-3:] == ["--separate-folders", "--newgame", "hub"] and "--apply" not in dry
    links = jobs.deploy_journey_argv(tmp_path, "j.toml", apply_links=True, newgame="hub", separate_folders=True)
    assert links[-1] == "--apply-links" and "--newgame" not in links and "--separate-folders" not in links
    # explicit newgame= wins over the wire_newgame alias
    both = jobs.deploy_journey_argv(tmp_path, "j.toml", apply=True, newgame="entry", wire_newgame=True)
    assert "--newgame" in both and "entry" in both and "--wire-newgame" not in both


def test_newgame_from_stock_argv_carries_the_mod_folder(tmp_path):
    """The re-wire must target the SAME folder the casualty was read from, so the folder is threaded through --
    else the wholesale deploy wipes the override in one folder and the re-wire restores it in another.
    LAW (not the number): whatever folder is passed lands on --mod-folder, in both the repo-tool and the
    installed-package variant."""
    dev = jobs.newgame_from_stock_argv(tmp_path, 6000, mod_folder="FF9CustomMap-ow")
    assert dev[-2:] == ["--mod-folder", "FF9CustomMap-ow"] and "6000" in dev
    pkg = jobs.newgame_from_stock_pkg_argv(6000, mod_folder="FF9CustomMap-ow")
    assert pkg[-2:] == ["--mod-folder", "FF9CustomMap-ow"] and "6000" in pkg
    # nothing named -> the writer picks the folder New Game's entry is read from now (newgame.entry_folder)
    assert jobs.newgame_from_stock_argv(tmp_path, 6000)[-1] == "6000"
    assert jobs.newgame_from_stock_pkg_argv(6000)[-1] == "6000"


def test_fork_command_argv(tmp_path):
    cmd = ("import-chain 300 --out ice_cavern --verbatim --id-base 6200 --name-prefix ICEC "
           "--mod-folder FF9CustomMap-icec --flags-per-field 16")
    argv = jobs.fork_command_argv(cmd, out_abs=tmp_path / "ice_cavern")
    assert argv[1:5] == ["-m", "ff9mapkit", "import-chain", "300"]
    assert argv[argv.index("--out") + 1] == str(tmp_path / "ice_cavern")   # --out -> absolute path
    assert "--verbatim" in argv and "--flags-per-field" in argv
    # without out_abs the relative --out is preserved (the literal playbook value)
    assert jobs.fork_command_argv(cmd)[argv.index("--out") + 1] == "ice_cavern"


def test_newgame_argv(tmp_path):
    # the robust path the GUI uses: CREATE the field-70 override from stock (works on a clean install)
    a = jobs.newgame_from_stock_argv(tmp_path, 6000)
    # target id is the positional arg; the folder rides on --mod-folder so a re-wire can be aimed at a
    # campaign's own folder -- see test_newgame_from_stock_argv_carries_the_mod_folder
    assert a[1].replace("\\", "/").endswith("tools/wire_newgame_from_stock.py") and a[2:] == ["6000"]
    # the patch-only twin still available
    b = jobs.newgame_retarget_argv(tmp_path, 4100)
    assert b[1].replace("\\", "/").endswith("tools/retarget_newgame_warp.py") and b[-1] == "4100"


def test_revert_newgame_picks_most_recent(tmp_path):
    # New-Game revert must undo the LAST wiring action: from-stock writes revert_newgame_from_stock.py, the
    # patch writes revert_newgame_retarget.py -- pick whichever is newer (mtime), or None if neither exists.
    import os
    scroll = tmp_path / "tools" / "scroll_out"
    scroll.mkdir(parents=True)
    assert jobs.revert_newgame_argv(tmp_path) is None and jobs.latest_newgame_revert(tmp_path) is None
    stock = scroll / "revert_newgame_from_stock.py"
    retarget = scroll / "revert_newgame_retarget.py"
    stock.write_text("# stock\n", encoding="utf-8")
    retarget.write_text("# retarget\n", encoding="utf-8")
    os.utime(stock, (1000, 1000))                                  # retarget written LAST -> it wins
    os.utime(retarget, (2000, 2000))
    assert jobs.revert_newgame_argv(tmp_path)[-1].endswith("revert_newgame_retarget.py")
    os.utime(stock, (3000, 3000))                                  # now from-stock is newest
    assert jobs.revert_newgame_argv(tmp_path)[-1].endswith("revert_newgame_from_stock.py")


def test_revert_journey_argv_picks_most_recent(tmp_path):
    # the journey revert must undo the user's LAST action: --apply writes revert_journey.py, --apply-links
    # writes revert_journey_links.py -- the GUI button picks whichever is newer (mtime), or None if neither.
    import os
    scroll = tmp_path / "tools" / "scroll_out"
    scroll.mkdir(parents=True)
    assert jobs.revert_journey_argv(tmp_path) is None              # no journey deploy -> nothing to undo
    full = scroll / "revert_journey.py"
    links = scroll / "revert_journey_links.py"
    full.write_text("# unified\n", encoding="utf-8")
    links.write_text("# links\n", encoding="utf-8")
    os.utime(full, (1000, 1000))                                   # links-only applied LAST -> it wins
    os.utime(links, (2000, 2000))
    assert jobs.revert_journey_argv(tmp_path)[-1].replace("\\", "/").endswith("scroll_out/revert_journey_links.py")
    os.utime(full, (3000, 3000))                                   # a fresh full --apply -> the unified wins again
    assert jobs.revert_journey_argv(tmp_path)[-1].replace("\\", "/").endswith("scroll_out/revert_journey.py")


def test_detect_deploy_target_reads_pin(tmp_path, monkeypatch):
    """The folder half follows config.resolve_mod_folder's documented order (explicit > $FF9_MOD_FOLDER > the
    checkout's pin > FF9CustomMap) -- the same order tools/deploy_field.py lands in, so the Build tab never
    names one folder and deploys into another. The id half is an int or None: a falsy or malformed pin used
    to read as 'pinned' on the label while `or 4003` sent the deploy to the SHARED sandbox."""
    monkeypatch.delenv("FF9_MOD_FOLDER", raising=False)
    (tmp_path / ".git").mkdir()                                            # the pin walk stops here
    assert jobs.detect_deploy_target(tmp_path) == ("FF9CustomMap", None)   # no file -> defaults
    pin = tmp_path / ".ff9deploy.toml"
    pin.write_text('mod_folder = "FF9CustomMap-ic"\nid = 30004\n', encoding="utf-8")
    assert jobs.detect_deploy_target(tmp_path) == ("FF9CustomMap-ic", 30004)
    monkeypatch.setenv("FF9_MOD_FOLDER", "FF9CustomMap-env")
    assert jobs.detect_deploy_target(tmp_path) == ("FF9CustomMap-env", 30004)   # env beats the pin, as the tool does
    monkeypatch.delenv("FF9_MOD_FOLDER")
    for raw, want in (("0", 0), ('"30005"', 30005), ('"abc"', None), ("true", None), ("30004.0", 30004)):
        pin.write_text(f'mod_folder = "FF9CustomMap-ic"\nid = {raw}\n', encoding="utf-8")
        assert jobs.detect_deploy_target(tmp_path) == ("FF9CustomMap-ic", want), raw


# ---- installed-copy deploy: the package CLI argv builders + per-user revert cache --------------------
def test_deploy_campaign_pkg_argv():
    a = jobs.deploy_campaign_pkg_argv("c.toml", mod_folder="FF9CustomMap-ow")
    assert a[1:3] == ["-m", "ff9mapkit"] and a[3] == "deploy-campaign" and a[4] == "c.toml"
    assert "--apply" in a and a[a.index("--mod-folder") + 1] == "FF9CustomMap-ow"
    assert "--no-warp" in a                                              # New Game off by default
    assert "--no-warp" not in jobs.deploy_campaign_pkg_argv("c.toml", wire_newgame=True)  # warp on -> no flag


def test_deploy_journey_pkg_argv():
    base = jobs.deploy_journey_pkg_argv("j.toml")
    assert base[3] == "deploy-journey" and base[-1] == "j.toml"
    assert "--apply" not in base and "--apply-links" not in base        # default = dry-run
    ap = jobs.deploy_journey_pkg_argv("j.toml", apply=True, newgame="hub", separate_folders=True)
    assert "--apply" in ap and "--separate-folders" in ap and ap[ap.index("--newgame") + 1] == "hub"
    assert "--newgame" not in jobs.deploy_journey_pkg_argv("j.toml", apply=True, newgame="none")
    assert jobs.deploy_journey_pkg_argv("j.toml", newgame="hub", separate_folders=True)[4:] == [
        "j.toml", "--separate-folders", "--newgame", "hub"]
    lk = jobs.deploy_journey_pkg_argv("j.toml", apply_links=True)
    assert "--apply-links" in lk and "--apply" not in lk


def test_revert_pkg_argv_reads_cache(tmp_path, monkeypatch):
    from ff9mapkit import provision
    monkeypatch.setattr(provision, "deploy_reverts_dir", lambda: tmp_path / "rv")
    assert jobs.revert_campaign_pkg_argv() is None and jobs.revert_journey_pkg_argv() is None   # empty cache
    (tmp_path / "rv").mkdir()
    (tmp_path / "rv" / "revert_campaign.py").write_text("print('x')", encoding="utf-8")
    a = jobs.revert_campaign_pkg_argv()
    assert a and a[-1].endswith("revert_campaign.py")
    assert jobs.revert_journey_pkg_argv() is None                       # journey revert still absent


def test_newgame_pkg_argv_and_revert(tmp_path, monkeypatch):
    a = jobs.newgame_from_stock_pkg_argv(6000)
    assert a[1:] == ["-m", "ff9mapkit", "newgame", "6000"]              # no folder named: the command picks it
    from ff9mapkit import provision
    monkeypatch.setattr(provision, "deploy_reverts_dir", lambda: tmp_path / "rv")
    assert jobs.revert_newgame_pkg_argv() is None                       # empty cache
    (tmp_path / "rv").mkdir()
    (tmp_path / "rv" / "revert_newgame_from_stock.py").write_text("x", encoding="utf-8")
    r = jobs.revert_newgame_pkg_argv()
    assert r and r[-1].endswith("revert_newgame_from_stock.py")


def test_resolve_dev_repo(tmp_path, monkeypatch):
    repo = tmp_path / "checkout"
    (repo / "tools").mkdir(parents=True)
    (repo / "tools" / "deploy_field.py").write_text("", encoding="utf-8")
    venv = tmp_path / "venv_lib"; venv.mkdir()             # installed-like: no tools/
    # 1) $FF9_REPO that IS a checkout wins, even when the default isn't one (and the cwd isn't either)
    monkeypatch.chdir(venv)
    monkeypatch.setenv("FF9_REPO", str(repo))
    assert jobs.resolve_dev_repo(venv).resolve() == repo.resolve()
    # 2) a bogus $FF9_REPO is ignored -> default not a repo + cwd not a repo -> default unchanged
    monkeypatch.setenv("FF9_REPO", str(tmp_path / "nope"))
    assert jobs.resolve_dev_repo(venv).resolve() == venv.resolve()
    # 3) the default already a checkout -> kept (the normal apps/ff9_workspace.pyw launch)
    monkeypatch.delenv("FF9_REPO", raising=False)
    assert jobs.resolve_dev_repo(repo).resolve() == repo.resolve()
    # 4) cwd-walk: installed default, but launched from inside a checkout subdir
    sub = repo / "a" / "b"; sub.mkdir(parents=True)
    monkeypatch.chdir(sub)
    assert jobs.resolve_dev_repo(venv).resolve() == repo.resolve()


# --------------------------------------------------------------------------- deployed-here ledger scan
def _dp(tmp_path, *fields):
    """Write a DictionaryPatch with the given (id, name) FieldScene rows (+ noise the scanner must skip)."""
    lines = ["3DModel 40 foo bar baz", "# a comment", "MessageFile 4003"]
    for fid, name in fields:
        lines.append(f"FieldScene {fid} 11 0 {name} extra")
    p = tmp_path / "DictionaryPatch.txt"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def test_scan_pairs_each_registered_id_with_its_per_id_revert(tmp_path):
    dp = _dp(tmp_path, ("4003", "TESTROOM"), ("4100", "MYFORK"))
    scroll = tmp_path / "scroll_out"; scroll.mkdir()
    (scroll / "revert_deploy_4100.py").write_text("# undo 4100\n", encoding="utf-8")   # only 4100 has a script
    rows = jobs.scan_deployed_reverts(dp, scroll)
    by_id = {r["id"]: r for r in rows if r["kind"] == "field"}
    assert by_id["4003"]["script"] is None, "an id with no revert script must be read-only informational"
    assert by_id["4100"]["script"] and by_id["4100"]["script"].endswith("revert_deploy_4100.py")
    assert by_id["4100"]["mtime"] is not None and by_id["4003"]["mtime"] is None
    assert by_id["4003"]["name"] == "TESTROOM"           # the FieldScene name is carried for the label


def test_scan_field_rows_keep_dictionarypatch_order(tmp_path):
    dp = _dp(tmp_path, ("4100", "B"), ("4003", "A"))     # order as written, NOT sorted
    rows = jobs.scan_deployed_reverts(dp, tmp_path / "none")
    assert [r["id"] for r in rows if r["kind"] == "field"] == ["4100", "4003"]


def test_scan_appends_folderwide_reverts_newest_first(tmp_path):
    import os, time
    dp = _dp(tmp_path, ("4003", "TESTROOM"))
    scroll = tmp_path / "scroll_out"; scroll.mkdir()
    camp = scroll / "revert_campaign.py"; camp.write_text("x", encoding="utf-8")
    ng = scroll / "revert_newgame_from_stock.py"; ng.write_text("x", encoding="utf-8")
    # make the New-Game revert strictly newer than the campaign one, deterministically
    t = time.time()
    os.utime(camp, (t - 100, t - 100))
    os.utime(ng, (t, t))
    rows = jobs.scan_deployed_reverts(dp, scroll)
    field = [r for r in rows if r["kind"] == "field"]
    extra = [r for r in rows if r["kind"] != "field"]
    assert [r["kind"] for r in rows][:len(field)] == ["field"], "field rows come first"
    assert [r["name"] for r in extra] == ["New Game entry", "campaign deploy"], "folder-wide reverts newest first"
    assert all(r["script"] for r in extra) and all(r["id"] is None for r in extra)


def test_scan_is_inert_without_a_dictpatch_or_scroll_dir(tmp_path):
    # no DictionaryPatch (no install found) -> no field rows; no scroll dir -> every script reads absent.
    assert jobs.scan_deployed_reverts(None, None) == []
    assert jobs.scan_deployed_reverts(tmp_path / "absent.txt", tmp_path / "absent") == []
    # a DictPatch but no scroll dir: field rows present, all read-only (no undo script reachable)
    dp = _dp(tmp_path, ("4003", "TESTROOM"))
    rows = jobs.scan_deployed_reverts(dp, None)
    assert rows and all(r["script"] is None for r in rows)


def test_scan_surfaces_the_install_revert(tmp_path):
    # Install-to-game is now reversible (whole-folder snapshot), so its revert_install.py appears as a
    # folder-wide 'Install to game' ledger row alongside the campaign / New-Game reverts.
    dp = _dp(tmp_path, ("4100", "MYFORK"))
    scroll = tmp_path / "scroll_out"; scroll.mkdir()
    (scroll / "revert_install.py").write_text("x", encoding="utf-8")
    rows = jobs.scan_deployed_reverts(dp, scroll)
    inst = [r for r in rows if r["kind"] == "install"]
    assert len(inst) == 1 and inst[0]["name"] == "Install to game" and inst[0]["script"]
    assert inst[0]["id"] is None


# --------------------------------------------------------------------------- Install-to-game backup law
def test_snapshot_mod_folder_copies_and_writes_a_restoring_revert(tmp_path):
    """The §2 backup law on Install-to-game: the WHOLE folder is snapshotted before the write, and the
    emitted revert restores it byte-for-byte (a mutated DictionaryPatch + a deleted asset both come back)."""
    import subprocess
    mod = tmp_path / "FF9CustomMap"
    (mod / "StreamingAssets").mkdir(parents=True)
    (mod / "DictionaryPatch.txt").write_text("FieldScene 4100 11 0 X extra\n", encoding="utf-8")
    (mod / "StreamingAssets" / "a.bytes").write_bytes(b"\x01\x02")
    backups, reverts = tmp_path / "backups", tmp_path / "reverts"
    rp = jobs.snapshot_mod_folder(mod, backups, reverts)
    assert rp is not None and rp.name.startswith(jobs.INSTALL_REVERT_PREFIX) and rp.is_file()   # per snapshot
    snaps = list(backups.glob("*/FF9CustomMap/DictionaryPatch.txt"))     # copied under backups/<stamp>/<name>/
    assert snaps and snaps[0].read_text(encoding="utf-8").startswith("FieldScene 4100")
    # mutate + delete, then run the revert -> the pre-install truth is restored exactly
    (mod / "DictionaryPatch.txt").write_text("CLOBBERED\n", encoding="utf-8")
    (mod / "StreamingAssets" / "a.bytes").unlink()
    subprocess.run([sys.executable, str(rp)], check=True)
    assert (mod / "DictionaryPatch.txt").read_text(encoding="utf-8").startswith("FieldScene 4100")
    assert (mod / "StreamingAssets" / "a.bytes").read_bytes() == b"\x01\x02"


def test_snapshot_of_an_absent_folder_reverts_by_removing_it(tmp_path):
    """A fresh install (no prior folder): the snapshot records the absence, and the revert removes the
    folder the install created -- restoring the true pre-install state, not an empty stub."""
    import subprocess
    mod = tmp_path / "FF9CustomMap"                                    # does NOT exist yet
    rp = jobs.snapshot_mod_folder(mod, tmp_path / "backups", tmp_path / "reverts")
    assert rp is not None
    (mod / "sub").mkdir(parents=True)                                  # the install then creates it
    (mod / "sub" / "f.bytes").write_bytes(b"x")
    subprocess.run([sys.executable, str(rp)], check=True)
    assert not mod.exists()


def test_revert_install_argv(tmp_path):
    assert jobs.revert_install_argv(tmp_path) is None                  # nothing snapshotted -> nothing to undo
    scroll = tmp_path / "tools" / "scroll_out"; scroll.mkdir(parents=True)
    (scroll / "revert_install.py").write_text("print('x')\n", encoding="utf-8")
    a = jobs.revert_install_argv(tmp_path)
    assert a and a[0] == sys.executable and a[-1].replace("\\", "/").endswith("scroll_out/revert_install.py")


def test_revert_install_pkg_argv_reads_cache(tmp_path, monkeypatch):
    from ff9mapkit import provision
    monkeypatch.setattr(provision, "deploy_reverts_dir", lambda: tmp_path / "rv")
    assert jobs.revert_install_pkg_argv() is None                      # empty cache
    (tmp_path / "rv").mkdir()
    (tmp_path / "rv" / "revert_install.py").write_text("x", encoding="utf-8")
    r = jobs.revert_install_pkg_argv()
    assert r and r[-1].endswith("revert_install.py")


# --------------------------------------------------------------------------- New-Game casualty reader
def test_current_newgame_target_reads_the_deployed_override(tmp_path, monkeypatch):
    # a deployed field-70 override under the mod folder -> current_newgame_target reads its Field() warp
    from ff9mapkit import newgame
    p = tmp_path / newgame.OVERRIDE_REL.format(lang="us")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"\x00\x01\x02")                                     # bytes present...
    monkeypatch.setattr(newgame, "newgame_target", lambda data: 6000)  # ...parsed by the real reader
    assert jobs.current_newgame_target(tmp_path) == 6000


def test_current_newgame_target_none_when_absent_or_unparseable(tmp_path):
    from ff9mapkit import newgame
    assert jobs.current_newgame_target(tmp_path) is None               # no override deployed -> None
    p = tmp_path / newgame.OVERRIDE_REL.format(lang="us")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"not a real eb file")                              # unparseable -> graceful None (no raise)
    assert jobs.current_newgame_target(tmp_path) is None


def test_current_newgame_target_round_trips_a_real_override(tmp_path):
    """No stub: build a GENUINE field-70 override from stock, remap its warp -> 6000, and read it back
    through the real ``newgame_target`` bytecode parser. The monkeypatched sibling above proves only the
    plumbing (it hard-codes the parse); this is the CI guard against a field-70 format / entry-tag drift,
    exercising the exact reader ``wire_from_stock`` self-verifies with. Game-gated: this module needs no
    install, so it SKIPS cleanly without one (a fresh public clone), and only runs where p0data is present."""
    from ff9mapkit import config, extract, newgame
    try:
        game = config.find_game_path()
    except Exception:                                                  # noqa: BLE001
        game = None
    if not game or not (game / "StreamingAssets" / "p0data2.bin").is_file():
        pytest.skip("needs the FF9 install + UnityPy (real field-70 .eb round-trip)")
    data = extract.EventBundle(game=str(game)).eb_for_id(newgame.NEWGAME_FIELD)
    assert data, "stock field 70 .eb must extract from p0data"
    stock_dest = newgame.newgame_target(data)                          # the real parser finds the warp
    assert stock_dest is not None
    out = newgame.remap_fields(data, {stock_dest: 6000})
    assert out != data, "the remap must change the warp target"
    p = tmp_path / newgame.OVERRIDE_REL.format(lang="us")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(out)                                                 # a real override on disk...
    assert jobs.current_newgame_target(tmp_path) == 6000              # ...read back with NO stub


# ------------------------------------------------- the shared undo home: MAIN repo, not the worktree
# THE REGRESSION (project-ff9-worktree-parked-backups): the deploy SCRIPTS write their backups/ +
# tools/scroll_out/ into the MAIN repo, so an undo survives the ephemeral agent worktree that made it.
# A Workspace launched from a worktree used to look in its OWN (empty) scroll_out -- the "Deployed here"
# ledger showed no undo scripts and every Revert button missed. These drive REAL git worktrees and the
# REAL tools/repo_root.py: a stubbed resolver would prove only that the plumbing calls something.
import pathlib                                                          # noqa: E402
import shutil as _shutil                                                # noqa: E402
import subprocess                                                       # noqa: E402

_REAL_RESOLVER = pathlib.Path(__file__).resolve().parents[2] / "tools" / "repo_root.py"


def _git(*args, cwd):
    return subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True)


@pytest.fixture
def main_and_worktree(tmp_path):
    """A synthetic main repo + a REAL linked git worktree, each carrying a copy of the real
    ``tools/repo_root.py`` -- so what answers here is the module the deploy scripts themselves import.
    Nothing reads or writes the developer's actual repos."""
    if not _REAL_RESOLVER.is_file():
        pytest.skip("repo-only tools/repo_root.py not present (installed-package layout)")
    if _shutil.which("git") is None:
        pytest.skip("git not available")
    main = tmp_path / "main"
    main.mkdir()
    if _git("init", cwd=main).returncode:
        pytest.skip("git init failed in tmp_path")
    _git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "--allow-empty", "-m", "init", cwd=main)
    wt = tmp_path / "wt"
    if _git("worktree", "add", "--detach", str(wt), cwd=main).returncode:
        pytest.skip("git worktree add failed")
    for root in (main, wt):
        (root / "tools").mkdir()
        _shutil.copyfile(_REAL_RESOLVER, root / "tools" / "repo_root.py")
        (root / "tools" / "deploy_field.py").write_text("# stub\n", encoding="utf-8")
    if jobs.main_repo_root(main) != main:                    # e.g. a git too old for --path-format=absolute
        pytest.skip("this git cannot answer --git-common-dir --path-format=absolute")
    return main, wt


def test_scroll_out_resolves_to_the_main_repo_even_from_a_worktree(main_and_worktree):
    main, wt = main_and_worktree
    assert jobs.main_repo_root(wt) == main
    assert jobs.scroll_out_dir(wt) == main / "tools" / "scroll_out"
    assert jobs.install_backups_dir(wt) == main / "backups"
    assert jobs.scroll_out_dir(wt) != wt / "tools" / "scroll_out", "the parked-backups trap is back"


def test_every_revert_the_gui_offers_reads_the_main_repos_scroll_out(main_and_worktree):
    """The whole ledger + Revert surface, driven from the WORKTREE: each undo artifact is written by a
    tool into MAIN, so each lookup must land there. Before the fix all six missed."""
    main, wt = main_and_worktree
    scroll = main / "tools" / "scroll_out"
    scroll.mkdir(parents=True)
    for f in ("revert_deploy_4008.py", "revert_campaign.py", "revert_install.py",
              "revert_battle_BBG_B001.py", "revert_journey.py", "revert_newgame_from_stock.py"):
        (scroll / f).write_text("# undo\n", encoding="utf-8")
    assert jobs.revert_field_argv(wt, 4008)[-1].endswith("revert_deploy_4008.py")
    for argv in (jobs.revert_field_argv(wt, 4008), jobs.revert_campaign_argv(wt),
                 jobs.revert_install_argv(wt), jobs.revert_battle_argv(wt),
                 jobs.revert_journey_argv(wt), jobs.revert_newgame_argv(wt)):
        assert argv is not None, "an undo script written by a tool must be reachable from the worktree"
        assert pathlib.Path(argv[-1]).parent == scroll


def test_the_tool_scripts_themselves_still_run_from_the_running_checkout(main_and_worktree):
    """The two roots are deliberately distinct: a worktree runs ITS OWN deploy code (that is the point of
    a worktree) while writing the undo into MAIN. Collapsing them either way is a bug."""
    _main, wt = main_and_worktree
    assert jobs.deploy_field_argv(wt, "f.toml")[1] == str(wt / "tools" / "deploy_field.py")
    assert jobs.deploy_campaign_argv(wt, "c.toml")[1] == str(wt / "tools" / "deploy_campaign.py")
    assert jobs.newgame_from_stock_argv(wt, 4008)[1] == str(wt / "tools" / "wire_newgame_from_stock.py")


def test_a_checkout_with_no_resolver_answers_itself(tmp_path):
    """A checkout too old to have tools/repo_root.py (or an installed copy with no tools/) keeps the
    pre-fix rooting -- which is exactly where ITS OWN scripts write, so the two still agree."""
    assert jobs.main_repo_root(tmp_path) == tmp_path
    assert jobs.scroll_out_dir(tmp_path) == tmp_path / "tools" / "scroll_out"


def test_an_unloadable_resolver_is_a_fallback_not_a_crash(tmp_path):
    """Break it for real (a syntax error), don't assert the except clause exists: a helper that cannot
    load must degrade to the pre-fix rooting, never take the Workspace down on tab-show."""
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "repo_root.py").write_text("def main_repo_root(  <<<\n", encoding="utf-8")
    assert jobs.main_repo_root(tmp_path) == tmp_path


def test_a_resolver_that_raises_is_a_fallback_too(tmp_path):
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "repo_root.py").write_text(
        "def main_repo_root(start=None, fallback=None):\n    raise RuntimeError('boom')\n", encoding="utf-8")
    assert jobs.main_repo_root(tmp_path) == tmp_path


def test_the_resolver_module_never_shadows_the_tools_bare_import(tmp_path):
    """The tools import it as the bare name ``repo_root``; registering our private load under that name
    in sys.modules would make a same-process tool run get whichever copy loaded first."""
    if not _REAL_RESOLVER.is_file():
        pytest.skip("repo-only tools/repo_root.py not present (installed-package layout)")
    (tmp_path / "tools").mkdir()
    _shutil.copyfile(_REAL_RESOLVER, tmp_path / "tools" / "repo_root.py")
    before = sys.modules.get("repo_root")
    jobs.main_repo_root(tmp_path)
    assert sys.modules.get("repo_root") is before


def test_detect_game_mod_follows_the_worktree_pin(tmp_path, monkeypatch):
    """The Build tab's 'Install to game' and the Models tab's 'Deploy into' target used to be a hardcoded
    <game>/FF9CustomMap: a worktree that pinned its own folder in .ff9deploy.toml still INSTALLED into the
    shared default -- the exact collision the pin exists to prevent. The target now follows the documented
    order (explicit > $FF9_MOD_FOLDER > the checkout's pin > FF9CustomMap), keyed on the repo the tab shows."""
    from ff9mapkit import config
    game = tmp_path / "game"
    game.mkdir()
    monkeypatch.setattr(config, "find_game_path", lambda explicit=None: game)
    monkeypatch.delenv("FF9_MOD_FOLDER", raising=False)
    repo = tmp_path / "wt"
    (repo / ".git").mkdir(parents=True)                       # the pin walk stops at the checkout root
    assert jobs.detect_game_mod(repo) == game / "FF9CustomMap"                    # no pin -> the default
    (repo / ".ff9deploy.toml").write_text('mod_folder = "FF9CustomMap-ic"\nid = 30004\n', encoding="utf-8")
    assert jobs.detect_game_mod(repo) == game / "FF9CustomMap-ic"                 # the pin
    monkeypatch.setenv("FF9_MOD_FOLDER", "FF9CustomMap-env")
    assert jobs.detect_game_mod(repo) == game / "FF9CustomMap-env"                # the env var beats the pin
    monkeypatch.setattr(config, "find_game_path", lambda explicit=None: (_ for _ in ()).throw(config.ConfigError("x")))
    assert jobs.detect_game_mod(repo) is None                                     # no install -> None, as before


def test_build_tab_registry_readers_tolerate_a_utf8_bom(tmp_path, monkeypatch):
    """`detect_deployed_fields` (the battle-trigger picker) and `scan_deployed_reverts` (the Deployed-here
    ledger) read the folder's DictionaryPatch like the guards do -- a BOM'd line 1 used to vanish from both."""
    from ff9mapkit import config
    mod = tmp_path / "FF9CustomMap"
    mod.mkdir()
    (mod / "DictionaryPatch.txt").write_bytes(b"\xef\xbb\xbfFieldScene 4005 11 1860 MINE 4005\n")
    monkeypatch.setattr(config, "find_game_path", lambda explicit=None: tmp_path)
    assert jobs.detect_deployed_fields("FF9CustomMap") == [("4005", "MINE")]
    rows = jobs.scan_deployed_reverts(mod / "DictionaryPatch.txt", None)
    assert [(r["id"], r["name"]) for r in rows if r["kind"] == "field"] == [("4005", "MINE")]
