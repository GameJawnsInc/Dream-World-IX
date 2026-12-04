#!/usr/bin/env python3
"""Build any field.toml and deploy it to a custom field id (default 4003) reversibly. Reverts THIS id's
prior test first; OTHER ids' deploys are untouched, so multiple ids coexist in the shared install -- give
a branch/worktree its own slot:  python tools/deploy_field.py my.field.toml --id 5000

DEV LOOP (no relaunch): after deploying, press ~ (tilde) in-game to open the ff9mapkit debug menu, then
"Reload field" (re-reads the current field's mod files -- .eb / .mes / scene / walkmesh / art) or
"Warp to field" -> <id> to hop straight to this slot. So: edit field.toml -> deploy_field.py -> ~ ->
Reload/Warp. Only the FIRST use of a NEW id needs one relaunch (to register it in DictionaryPatch);
BattlePatch + engine DLL changes also need a relaunch.

Usage:  python tools/deploy_field.py <field.toml> [--id N] [--name NAME]
"""
import contextlib, hashlib, os, sys, struct, shutil, tempfile, glob
from pathlib import Path

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "ff9mapkit"))
sys.path.insert(0, KIT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # tools/ -- for repo_root (a spec-loaded run lacks it)
from repo_root import main_repo_root
from ff9mapkit import build as B
from ff9mapkit import pack as _pack
from ff9mapkit import reverttmpl as _revert
from ff9mapkit.config import find_game_path, ModLayout, LANGS
from ff9mapkit.eb import EbScript, edit, disasm
from ff9mapkit.fsutil import FileLockTimeout, atomic_write_text, locked_mod_folder, locked_sidecar

import argparse, tomllib
# Per-worktree deploy target: a gitignored .ff9deploy.toml at the repo root pins each worktree's OWN
# mod folder + slot id, so worktrees never share a DictionaryPatch.txt and can't clobber each other's
# registrations. Resolution order: CLI flag > $FF9_MOD_FOLDER > .ff9deploy.toml > defaults.
_REPO = Path(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
# TWO roots, deliberately distinct: _REPO is the RUNNING checkout (it owns the per-worktree
# .ff9deploy.toml pin and names this checkout in the deploy ledger), _MAIN is the main repo (it owns
# backups/ + tools/scroll_out). Rooting those at _REPO parked a deploy's ONLY backups + revert script
# in an ephemeral agent worktree: the live install kept the deploy while its undo evaporated with the
# tree (project-ff9-worktree-parked-backups). One shared scroll_out also lets the prelude below find a
# slot's prior revert no matter which worktree wrote it.
_MAIN = main_repo_root()
def _worktree_cfg():
    f = _REPO / ".ff9deploy.toml"
    if f.is_file():
        try:
            return tomllib.loads(f.read_text(encoding="utf-8"))
        except Exception as e:
            # A checkout that PINNED its deploy target must never silently fall back to the SHARED default
            # folder -- that clobber is the exact hazard the pin exists to prevent, and a TOML typo used to
            # cause it with zero output. Deploy is the destructive path, so this ABORTS loudly (the
            # package's config._read_deploy_config stays soft for read-only verbs, but warns now too).
            print(f"!! {f} is unreadable/malformed ({e})\n"
                  f"!! refusing to guess a deploy target -- fix the file, or delete it to accept the "
                  f"shared defaults deliberately.", file=sys.stderr)
            sys.exit(2)
    return {}
_cfg = _worktree_cfg()
_def_folder = os.environ.get("FF9_MOD_FOLDER") or _cfg.get("mod_folder") or "FF9CustomMap"
_def_id = int(_cfg.get("id", 4003))
_ap = argparse.ArgumentParser(description="Build a field.toml and deploy it reversibly to a custom field "
                                          "id, inside a per-worktree Memoria mod folder. Reach it via the "
                                          "debug menu (~)'s 'Warp to field'.")
_ap.add_argument("toml", help="path to the field.toml")
_ap.add_argument("--id", type=int, default=None,
                 help="custom field id to deploy into (e.g. 5000 to give a branch/worktree its own slot). "
                      "ALWAYS pass it explicitly: the fallback is the .ff9deploy.toml pin, else the SHARED "
                      "4003 sandbox, where another session's deploy can clobber yours.")
_ap.add_argument("--name", default=None,
                 help="internal field name (default TESTROOM for 4003, else TEST<id>)")
_ap.add_argument("--mod-folder", dest="mod_folder", default=_def_folder,
                 help="Memoria mod folder to deploy into (per-worktree isolation; default from "
                      ".ff9deploy.toml / $FF9_MOD_FOLDER / FF9CustomMap)")
_ap.add_argument("--text-block", dest="text_block", type=int, default=_cfg.get("text_block"),
                 help="override the field's dialogue .mes block (mesID). Pin a worktree-unique block in "
                      ".ff9deploy.toml (text_block = N) to avoid the shared-1073 text-shadow collision when "
                      "several worktree mod folders stack in Memoria.ini FolderNames.")
_args = _ap.parse_args()
TOML = Path(_args.toml)
FID = _args.id if _args.id is not None else _def_id
if _args.id is None:
    # "always pass --id" was a doc-only mandate (CLAUDE.md, feedback-deploy-field-default-sandbox) with no
    # enforcement at the call site -- and the silent 4003 default is a shared slot every session can clobber.
    print("  !! no --id given -> defaulting to {} {}; pass --id explicitly.".format(
              FID, "(the .ff9deploy.toml pin)" if "id" in _cfg
              else "(the SHARED 4003 sandbox -- another session's deploy can clobber it)"),
          file=sys.stderr)
# Band-check the slot BEFORE anything else: --id (and the .ff9deploy pin) override the toml's id AFTER
# its author-time checks ran, so the override itself must honor the band law -- the custom band
# 4000-32767 AND the engine-reserved 9000-9012 world-dispatcher hole, where a FieldScene clobbers the
# world scripts. check_custom_id owns the voice; build.validate would refuse too, but this fails first,
# with nothing built and nothing live touched.
try:
    _pack.check_custom_id(FID, what="deploy slot id")
except ValueError as _e:
    print(f"!! {_e}", file=sys.stderr)
    sys.exit(2)
MOD_FOLDER = _args.mod_folder
# The custom-field slot is a SANDBOX: force the test build to id FID + a fixed name so ANY field.toml
# (any id/name) tests here without colliding with a live field. Each id gets a DISTINCT name -> distinct
# FBG dir + EVT file, so multiple ids coexist in the shared install (e.g. 4003 master + 5000 a branch),
# and a field named like a live one (e.g. HUT_INT) can't overwrite the real field. 4003 stays TESTROOM
# for back-compat (the New-Game auto-warp + existing reverts).
TEST_NAME = _args.name or ("TESTROOM" if FID == 4003 else f"TEST{FID}")
OUT = _MAIN / "tools" / "scroll_out"
OUT.mkdir(parents=True, exist_ok=True)

# build FIRST, into a private tempdir -- nothing live is touched yet. The prelude revert below used to run
# before this, so ANY author error (a typo'd toml path at load, a lint refusal, a BuildError) aborted with
# the slot's prior deploy ALREADY torn down: the field un-registered and its files deleted over a build
# that never happened, and a mid-playtest ~ Reload/Warp on that id black-screened. Build failures are the
# COMMON failure of this script; they must leave the live install exactly as it was.
# The build is forced into the 4003 sandbox identity (id + name), so a field that declares id 4002 or a
# live-colliding name still tests safely. The on-disk field.toml is untouched (override is in-memory).
tmp = Path(tempfile.mkdtemp(prefix="deployfield_"))
proj = B.FieldProject.load(TOML)
_orig_id, _orig_name = proj.field.get("id"), proj.field.get("name")
proj.raw.setdefault("field", {})["id"] = FID
proj.raw["field"]["name"] = TEST_NAME
if _args.text_block is not None:                            # worktree-unique mesID (avoids the shared-1073 shadow)
    proj.raw["field"]["text_block"] = int(_args.text_block)
if (_orig_id, _orig_name) != (FID, TEST_NAME):
    print(f"sandbox: {_orig_name} (id {_orig_id}) -> {TEST_NAME} (id {FID}) for the test slot")
info = B.build_mod([proj], tmp / "mod", mod_name=MOD_FOLDER)
FBG = info["fields"][0]
name = info["dictionary"][0].split()[4]                     # script/field name (field 4: ...area MAPID NAME textid)
text_block = int(info["dictionary"][0].split()[5])          # textid (field 5) -> dialogue .mes block
tl = ModLayout(tmp / "mod")
eb0 = tl.eb_path("us", f"EVT_{name}.eb.bytes").read_bytes()
s0 = EbScript.from_bytes(eb0); f0 = s0.entry(0).func_by_tag(0)
scroll = 0x71 in [i.op for i in disasm.iter_code(eb0, f0.abs_start, f0.abs_end)]
print(f"built {FBG} | {info['dictionary'][0]} | scroll={scroll}")
for w in info["warnings"]:                # build_mod's lint_logic + placement warnings -- the 'NPC has no
    print(f"warning: {w}")                # model -> clones the PLAYER' class this script alone discarded

# revert THIS id's prior deploy only (revert_deploy_<id>.py) -- NOT another id's deploy (so deploying
# 5000 never reverts 4003) and NOT other tools' reverts (e.g. revert_alex_fast_warp.py: the Alexandria
# fast-warp points at a slot and must SURVIVE a field deploy). Runs only after a SUCCESSFUL build (above),
# and its exit code is CHECKED: a revert that crashed midway leaves the live folder half-reverted, and
# deploying on top of that both hides the damage (a stale CSV/patch line the new build no longer ships
# survives silently -> a wrong-state playtest) and OVERWRITES this script at the end -- orphaning the
# backups the old revert pointed at.
prior = OUT / f"revert_deploy_{FID}.py"
if prior.exists():
    import subprocess
    _flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0   # no console flash when called by the GUI
    # A revert pins the kit of the checkout that deployed it. Scripts written before reverttmpl learned its
    # fallback die at `import ff9mapkit` once that worktree is removed -- before touching anything -- and the
    # check below would then refuse this deploy as "possibly half-reverted". THIS kit goes on PYTHONPATH as
    # the fallback: behind the script's own sys.path pin, so a pinned kit that still exists still wins.
    _env = dict(os.environ)
    _env["PYTHONPATH"] = os.pathsep.join(p for p in (_env.get("PYTHONPATH"), KIT) if p)
    _pr = subprocess.run([sys.executable, str(prior)], creationflags=_flags, env=_env)
    if _pr.returncode:
        print(f"!! the prelude revert FAILED (exit {_pr.returncode}): {prior}\n"
              f"!! NOT deploying on top of a possibly half-reverted folder. Fix what the traceback above "
              f"names; if the mod folder was since wiped/replaced (a campaign deploy), delete the stale "
              f"revert script and re-run.", file=sys.stderr)
        shutil.rmtree(tmp, ignore_errors=True)
        sys.exit(2)

# deploy reversibly
GAME = find_game_path()
live = ModLayout(GAME / MOD_FOLDER)
# THE NOVEL-FIELD LAW where the engine decides it: [[prop]] motion's 0xAD/0x87 carry hotfix branches keyed on the
# EFFECTIVE id, and ANY stacked folder's ForkDonorPatch row for this id rewrites it (a campaign's fork of 2456 or
# 1207 left at this id -> the branch dereferences the daemon's null actor: a NullReference EVERY tick). The build
# can only see the toml's own donor, so the live rows are checked here -- after the prelude revert (which drops
# this id's OWN earlier fork row) and before anything live is touched.
# [photo] is novel-only too: a donor row would make the engine's pan box and widescreen width the donor's.
from ff9mapkit.content import motion as _motion, photo as _photo
if _motion.any_motion(proj.raw) or _photo.any_photo(proj.raw):
    from ff9mapkit.deploystack import fork_donor_rows_for
    _stale = fork_donor_rows_for(GAME, FID, extra=[MOD_FOLDER])
    if _stale:
        _what = "[[prop]] motion" if _motion.any_motion(proj.raw) else "[photo]"
        _why = ("the engine would run the motion under that donor's per-field hotfixes (two dereference the "
                "daemon's null actor)" if _what != "[photo]" else "the engine would size photo mode's pan box and "
                "widescreen width from that donor, not this field")
        print(f"!! {_what}: field {FID} is novel, but a live ForkDonorPatch row still maps it to a donor: "
              + "; ".join(f"{f}/ForkDonorPatch.txt '{r}'" for f, r in _stale)
              + f"\n!! THE NOVEL-FIELD LAW: {_why}. Remove the row (or deploy to an id no fork used), "
              f"then re-run. Nothing was touched.", file=sys.stderr)
        shutil.rmtree(tmp, ignore_errors=True)
        sys.exit(2)
# FOLDER LOCK (M8, two-level: folder THEN sidecar): hold <game>/<MOD_FOLDER>.ff9lock -- OUTSIDE the
# folder, beside Memoria.ini -- across the WHOLE live-mutation section below (bootstrap through the
# TextPatch splice). The per-file sidecar locks serialise RMW pairs, but a wholesale installer
# (deploy-campaign/journey: snapshot -> rmtree -> copytree) cannot hold a sidecar INSIDE a tree it
# deletes -- so without this lock, this deploy's LOCKED rewrites could land between that installer's
# snapshot and rmtree and be silently destroyed (invisible to its wiped-regs guard, which compares
# snapshot-time state). Entered via ExitStack (the section is 500 lines of top-level script); a sys.exit
# inside it releases the lock at process death (the OS drops fd locks with the fd). Runs AFTER the
# prelude revert above, which takes the same lock itself -- holding it across the subprocess would
# deadlock. A TIMEOUT aborts loudly -- proceeding unlocked is the one wrong answer.
_folder_lock = contextlib.ExitStack()
try:
    _folder_lock.enter_context(locked_mod_folder(live.root))
except FileLockTimeout as _lke:
    print(f"!! {_lke}\n"
          f"!! NOT deploying into {live.root} -- a wholesale campaign/journey install (or another "
          f"deploy/revert's live-mutation section) holds the folder lock. Nothing was touched; re-run "
          f"this deploy once the other operation finishes.", file=sys.stderr)
    shutil.rmtree(tmp, ignore_errors=True)
    sys.exit(2)
# bootstrap a fresh per-worktree mod folder: give it a ModDescription.xml (so Memoria's Mod Manager
# recognizes it) and an empty DictionaryPatch.txt (so the backup/read steps below have a file).
live.root.mkdir(parents=True, exist_ok=True)
if not live.mod_description.exists():
    live.mod_description.write_text(
        f"<Mod>\n    <Name>{MOD_FOLDER}</Name>\n    <Author></Author>\n"
        f"    <InstallationPath>{MOD_FOLDER}</InstallationPath>\n    <Category></Category>\n"
        f"    <Description></Description>\n</Mod>\n", encoding="utf-8", newline="\n")
if not live.dictionary_patch.exists():
    # O_EXCL: exactly one concurrent bootstrapper creates it. A plain check-then-write here could land ""
    # OVER another session's just-merged rewrite on a brand-new folder -- the same lost-line class the
    # locked merge below closes, through a different door.
    try:
        os.close(os.open(str(live.dictionary_patch), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        pass
BK = _MAIN / "backups"
BK.mkdir(parents=True, exist_ok=True)                 # gitignored -- absent in a fresh clone
# STAMP names every backup below, and the generated revert restores from exactly those names -- so it must be
# UNIQUE per deploy. It was a one-second stamp: a scripted batch landed two deploys in one second, the later one's
# backups OVERWROTE the earlier's (by then holding the earlier id's OWN FieldScene line + ForkDonorPatch row), and
# the earlier id's revert deleted its .eb but RESTORED its registration -- the null-.eb black screen (six
# story-trace rung-3 forks). claim_stamp draws a microsecond stamp and CLAIMS it by writing this first,
# unconditional backup create-exclusive; every later backup goes through _backup, which refuses to overwrite.
from ff9mapkit import deploybackup as _bkp
STAMP = _bkp.claim_stamp(BK, live.dictionary_patch, "DictionaryPatch.txt")   # -> BK/DictionaryPatch.txt.preDEPLOY.<STAMP>


def _backup(src, dst):
    """Snapshot ``src`` to ``dst`` (a ``BK/<label>.preDEPLOY.<STAMP>`` name), never over an existing file."""
    try:
        _bkp.backup_exclusive(src, dst)
    except _bkp.BackupExists as _be:
        print(f"!! {_be}\n"
              f"!! deploy of field {FID} STOPPED part-way, before writing its revert script. Re-run it: the prelude "
              f"re-runs this slot's prior revert, and the re-run claims a fresh stamp.", file=sys.stderr)
        sys.exit(2)


mes_backed = set()                                     # langs whose live .mes pre-existed (the revert restores these)
for L in LANGS:
    lm = live.mes_path(L, text_block)
    if lm.exists():
        _backup(lm, BK / f"{L}-{text_block}.mes.preDEPLOY.{STAMP}")
        mes_backed.add(L)
src_fm = tl.fieldmap_dir(FBG)
if src_fm.exists() and any(src_fm.iterdir()):          # borrow fields ship no scene -> skip
    shutil.rmtree(live.fieldmap_dir(FBG), ignore_errors=True)
    shutil.copytree(src_fm, live.fieldmap_dir(FBG))
mc_src = tl.mapconfig_path(f"EVT_{name}")              # native fork: the 3D-model LIGHTING config (optional)
if mc_src.exists():
    live.mapconfig_path(f"EVT_{name}").parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(mc_src, live.mapconfig_path(f"EVT_{name}"))
ea_src = tl.eventanimation_path(f"EVT_{name}")         # the clip list a battle return re-adds (ff9mapkit.eventanim)
if ea_src.exists():
    live.eventanimation_path(f"EVT_{name}").parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ea_src, live.eventanimation_path(f"EVT_{name}"))
# The languages whose .mes this deploy WRITES -- the text-block guard below reads this, not the textid: a
# field that ships no .mes (an --editable fork without --carry-text) only READS its block.
mes_written = []
# ...and of those, the ones written FRESH (no backup): lang -> sha256 of the bytes that landed. The revert has
# nothing to restore for these, so it DELETES them while they still hold these bytes -- left behind, a fresh .mes
# on a REAL block keeps overwriting that location's dialogue, and each redeploy's prelude revert used to let it
# survive even once the field stopped shipping it (and the guard below no longer flags a leftover it did not write).
mes_fresh = {}
for L in LANGS:
    live.ensure_dirs(FBG, langs=[L])
    shutil.copyfile(tl.eb_path(L, f"EVT_{name}.eb.bytes"), live.eb_path(L, f"EVT_{name}.eb.bytes"))
    sm = tl.mes_path(L, text_block)
    if sm.exists():                                        # dialogue: deploy the field's .mes block
        live.mes_path(L, text_block).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(sm, live.mes_path(L, text_block))
        mes_written.append(L)
        if L not in mes_backed:
            mes_fresh[L] = hashlib.sha256(live.mes_path(L, text_block).read_bytes()).hexdigest()
# [[mint]] loose-model FBX tree (NEW additive GEO ids) -- ship the whole staged Models/ (merge into live).
# Weapons (type 6, e.g. a [[weapon]] model mint) stage under BattleMap/BattleModel/ instead -- ship that too.
for _sub in (("Models",), ("BattleMap", "BattleModel")):
    src_models = tl.root.joinpath("StreamingAssets", "Assets", "Resources", *_sub)
    if src_models.is_dir():
        shutil.copytree(src_models, live.root.joinpath("StreamingAssets", "Assets", "Resources", *_sub),
                        dirs_exist_ok=True)
# [[playable]] custom_battle_anims: a minted battle model's OWN animset (loose .anim at Animations/<mintId>/<key>).
# Ships alongside its `3DModelAnimation` DictionaryPatch lines (carried in mint_lines below). RELAUNCH to register.
src_anims = tl.root / "StreamingAssets" / "Assets" / "Resources" / "Animations"
if src_anims.is_dir():
    shutil.copytree(src_anims, live.root / "StreamingAssets" / "Assets" / "Resources" / "Animations",
                    dirs_exist_ok=True)

# [[playable]] portrait: the loose Face Atlas override (a custom avatar sprite, appended non-destructively).
src_atlas = tl.face_atlas_dir
if src_atlas.is_dir() and any(src_atlas.iterdir()):
    live.face_atlas_dir.mkdir(parents=True, exist_ok=True)
    for _af in src_atlas.iterdir():
        if _af.is_file():
            shutil.copyfile(_af, live.face_atlas_dir / _af.name)
    print("  + Face Atlas override (custom menu portrait) -> RELAUNCH to apply (read at launch, not the menu reload)")

# [music] file = custom themes: ship the minted OGG(s) + the override MusicMetaData.txt (a NEW song id per
# theme). Merge the built manifest's custom (band >=1000) entries into any live override so successive
# deploys ACCUMULATE their themes. A minted new id needs no PriorityToOGG (no bundled .akb to lose to).
_src_sounds = tl.root / "StreamingAssets" / "Assets" / "Resources" / "Sounds"
if _src_sounds.is_dir():
    shutil.copytree(_src_sounds, live.root / "StreamingAssets" / "Assets" / "Resources" / "Sounds",
                    dirs_exist_ok=True)
_src_manifest = tl.root / "FF9_Data" / "EmbeddedAsset" / "Manifest" / "Sounds" / "MusicMetaData.txt"
if _src_manifest.is_file():
    from ff9mapkit import sound as _snd
    _live_manifest = live.root / "FF9_Data" / "EmbeddedAsset" / "Manifest" / "Sounds" / "MusicMetaData.txt"
    _built = _snd.parse_manifest(_src_manifest.read_text(encoding="utf-8"))
    _live_manifest.parent.mkdir(parents=True, exist_ok=True)   # the lock sidecar needs the dir too
    # LOCKED read->merge->write on <MusicMetaData.txt>.lock -- same lost-update class as the patch files:
    # deploys ACCUMULATE their minted song ids by merging into the live manifest, so two concurrent music
    # deploys into one folder can drop each other's new ids in the read-to-write window.
    try:
        with locked_sidecar(_live_manifest):
            if _live_manifest.exists():               # merge: live (stock + prior mints) + this deploy's new ids
                _base = _snd.parse_manifest(_live_manifest.read_text(encoding="utf-8"))
                _have = {e["id"] for e in _base}
                _new = [e for e in _built if e["id"] >= _snd.MINT_ID_BASE["music"] and e["id"] not in _have]
                _text = _snd.serialize_manifest(_base + _new)
            else:
                _text = _src_manifest.read_text(encoding="utf-8")
            atomic_write_text(_live_manifest, _text, newline="\n")
    except FileLockTimeout as _lke:
        print(f"!! {_lke}\n"
              f"!! NOT merging the music manifest {_live_manifest} -- the theme's song id(s) would stay "
              f"unregistered. Re-run this deploy once the other writer finishes.", file=sys.stderr)
        sys.exit(2)
    print("  + custom [music] theme(s) -> RELAUNCH to register the new song id(s) + set MusicVolume > 0")
mint_lines = info.get("mint_lines", [])
# `3DModel <id> <NAME>` register a GEO id; `3DModelAnimation <key> <ANH_NAME>` register a custom anim (custom_battle_
# anims). Drop stale registrations by the EXACT GEO id / anim key THIS deploy owns (carried in mint_lines) -- NEVER
# by the GEO middle-block an ANH name shares. A block-wide drop also wiped a FOREIGN `3DModelAnimation` line that
# merely shares a minted model's block -- e.g. a clip `ff9mapkit model-anim-new` wrote straight into DictionaryPatch
# BETWEEN deploys (the vanished key 60001 on field 30057). Exact id/key matching leaves those foreign lines intact.
from ff9mapkit import dictpatch as _dp
mint_ids = _dp.mint_model_ids(mint_lines)
mint_anim_keys = _dp.mint_anim_keys(mint_lines)
charname_lines = info.get("charname_lines", [])   # [[playable]] CharacterDefaultName <id> <SYM> <name> (per-lang)
charname_keys = {(p[1], p[2]) for p in (ln.split() for ln in charname_lines) if len(p) >= 3}   # (char-id, lang)
status_icon_lines = info.get("status_icon_lines", [])   # [[playable]] custom-status Buff/DebuffIcon <statusId> <sprite>
status_icon_ids = {p[1] for p in (ln.split() for ln in status_icon_lines) if len(p) >= 2}       # status ids being re-set
# A live DictionaryPatch line THIS deploy owns -- filtered out below and re-appended fresh, and handed to the
# foreign-drop guard as its `owned=` predicate. ONE rule, from the library, deliberately: the hand-rolled copy
# that used to sit here matched on column 2 alone, so deploying a field in the 6000s claimed another session's
# `3DModel <same number>` (mint GEO ids start at 6000, the custom field band is 4000-9899 -- they OVERLAP),
# stripped it from the rewrite AND silenced the warning about it. See dictpatch.owned_predicate.
# `MessageFile <block>` for a CUSTOM (non-real) mesID. WITHOUT this the field's FieldScene line lands but
# DataPatchers' `!FF9DBAll.MesDB.ContainsKey(mesID)` gate fails and it SKIPS the whole scene -> the field is
# never registered -> BLACK SCREEN with no in-game error (only "invalid message file ID N" in Memoria.log).
# Owned by BLOCK, not by FID: they coincide for a derived block but not for an explicit one (field 4005 sits
# on block 30110), so a redeploy replaces its own line and a foreign folder's survives.
message_file_lines = info.get("message_file_lines", [])
message_blocks = {p[1] for p in (ln.split() for ln in message_file_lines) if len(p) >= 2}
_dp_owned = _dp.owned_predicate(fid=FID, model_ids=mint_ids, anim_keys=mint_anim_keys,
                                status_icon_ids=status_icon_ids, charname_keys=charname_keys,
                                text_blocks=message_blocks)
# LOCKED read->merge->write: hold <DictionaryPatch>.lock (fsutil.locked_sidecar) across the whole window.
# ATOMIC (below) makes the rewrite all-or-nothing but does NOT serialise two rewriters -- 18+ sessions
# share this install, and a concurrent deploy/revert into the SAME folder that reads while we are between
# read and write re-writes the file WITHOUT our line (or we without theirs): a lost FieldScene line is the
# null-.eb black screen, and the foreign-drop guard cannot see it because the drop happens in the OTHER
# process's window. A lock TIMEOUT aborts LOUDLY below -- proceeding unlocked is the one wrong answer.
try:
    with locked_sidecar(live.dictionary_patch):
        _dp_before = (live.dictionary_patch.read_text(encoding="utf-8-sig").splitlines()
                      if live.dictionary_patch.exists() else [])
        dp = [ln for ln in _dp_before if ln.strip() and not _dp_owned(ln)]
        dp += message_file_lines               # `MessageFile <block>` -- MUST precede the FieldScene line
        dp += mint_lines                       # `3DModel <id> <name>` -- register minted ids (read at launch)
        dp += charname_lines                   # `CharacterDefaultName <id> <SYM> <name>` -- 13th+ char name (launch)
        dp += status_icon_lines                # `BuffIcon/DebuffIcon <statusId> <sprite>` -- custom-status HUD icon (launch)
        dp.append(info["dictionary"][0])
        dp += info.get("location_lines", [])   # [field] location -> LocationName <id> <title> (id-keyed, removed above with the FieldScene line)
        # ATOMIC: a half-written DictionaryPatch (Ctrl-C, disk-full) unregisters EVERY field in the folder at
        # the next launch -- the null-.eb black screen, folder-wide -- and this file carries OTHER sessions' lines.
        atomic_write_text(live.dictionary_patch, "\n".join(dp) + "\n", newline="\n")
except FileLockTimeout as _lke:
    print(f"!! {_lke}\n"
          f"!! NOT rewriting {live.dictionary_patch}. This slot's prior registration was already removed "
          f"by the prelude revert, so field {FID} stays UNREGISTERED (a warp to it black-screens) until a "
          f"re-run completes -- re-run this deploy once the other writer finishes.", file=sys.stderr)
    sys.exit(2)
_dropped = _dp.foreign_registrations_dropped(_dp_before, dp, owned=_dp_owned)   # a line this deploy does NOT own
if _dropped:
    print("  !! WARNING: this deploy dropped DictionaryPatch registration(s) it does not own. A foreign "
          "`FieldScene <id>` means that field id is NO LONGER REGISTERED -- the engine loads a null .eb and "
          "the field BLACK-SCREENS in game with no error. A foreign 3DModel/3DModelAnimation (e.g. a "
          "`model-anim-new` clip) is a lost model/clip. RE-ADD them now, or re-deploy the owning field:")
    for _dl in _dropped:
        print(f"       {_dl}")
_n_model = sum(1 for ml in mint_lines if ml.startswith("3DModel "))
_n_anim = sum(1 for ml in mint_lines if ml.startswith("3DModelAnimation "))
if _n_model:
    print(f"  + {_n_model} mint 3DModel line(s) + staged Models/ -> RELAUNCH to register the new id(s)")
if _n_anim:
    print(f"  + {_n_anim} 3DModelAnimation line(s) + staged Animations/ (custom_battle_anims) -> RELAUNCH to register")
if charname_lines:
    print(f"  + {len(charname_lines)} CharacterDefaultName line(s) ([[playable]]) -> RELAUNCH to apply the name")
if status_icon_lines:
    print(f"  + {len(status_icon_lines)} custom-status icon line(s) (Buff/DebuffIcon) -> RELAUNCH to apply")
if message_file_lines:
    print(f"  + {message_file_lines[0]}  -> RELAUNCH to register the custom text block "
          f"(DictionaryPatch is read once at launch, not on a menu reload)")
if info.get("location_lines"):                  # the directive is read from DictionaryPatch at LAUNCH, not on a menu reload
    print(f"  + {info['location_lines'][0]}  -> RELAUNCH to apply (DictionaryPatch is read at launch, not the menu reload)")

# ForkDonorPatch.txt: ANY fork (verbatim OR native/synth) needs its `<forkId> <donorRealId>` mapping so the
# engine's fork-donor remap suite (s24-s33: off-mesh exemptions, the NAME-keyed overlay-occlusion offsets, scroll
# binds, ...) still fires for the custom id. deploy_field historically emitted it ONLY for verbatim forks, so a
# NATIVE/SYNTH fork lost ALL fork-donor behaviors -- most visibly, character-vs-overlay OCCLUSION broke for the
# whole donor field (s31 FieldMapExtraOffset can't resolve the fork name -> donor; the recurring hand-written
# `4003 1860`). The donor is now recorded by the import (`[verbatim_eb] donor` OR `[field] source_field`) and
# read by _verbatim_donor_id, so emit for both. Merged non-clobbering, reversible. Read at LAUNCH -> RELAUNCH.
from ff9mapkit import forkdonor as _fdon
fork_revert_code = ""
_donor = B._verbatim_donor_id(proj)
_fdp = live.root / "ForkDonorPatch.txt"
if _donor and _donor != FID:
    # LOCKED read->merge->write: hold <ForkDonorPatch>.lock across the window (own sidecar per target file
    # -- the same fsutil.locked_sidecar the DictionaryPatch rewrite above holds on ITS file). merge_row is
    # a non-clobbering splice, but non-clobbering only against what it READ: a concurrent pair into the
    # same folder still drops each other's rows in the read-to-write window. The backup sits inside the
    # lock too, so it snapshots the exact state the merge read.
    try:
        with locked_sidecar(_fdp):
            if _fdp.exists():
                _backup(_fdp, BK / f"ForkDonorPatch.txt.preDEPLOY.{STAMP}")
            atomic_write_text(_fdp, _fdon.merge_row(_fdp.read_text(encoding="utf-8-sig") if _fdp.exists() else "",
                                                    FID, _donor), newline="\n")
    except FileLockTimeout as _lke:
        print(f"!! {_lke}\n"
              f"!! NOT merging the fork-donor row into {_fdp}. Field {FID} is registered but its s24-s33 "
              f"donor behaviors (occlusion, off-mesh exemptions) would stay OFF -- re-run this deploy once "
              f"the other writer finishes.", file=sys.stderr)
        sys.exit(2)
    # SURGICAL revert (forkdonor.revert_row): drop OUR row from the file as it stands AT REVERT TIME and
    # re-add the row we had pre-deploy -- never a snapshot restore/unlink, which deleted every row a LATER
    # fork's deploy added (that fork then silently lost its s24-s33 donor remap: occlusion, off-mesh).
    # LOCKED like the deploy-side splice; a timeout PROPAGATES (the deploy prelude checks the exit code).
    fork_revert_code = (
        '\nfrom ff9mapkit import forkdonor as _fdm'
        '\nfrom ff9mapkit.fsutil import atomic_write_text as _awt, locked_sidecar as _lsc'
        '\n_fdb = BK/f"ForkDonorPatch.txt.preDEPLOY.{STAMP}"'
        '\n_fdl = live.root/"ForkDonorPatch.txt"'
        '\nwith _lsc(_fdl):'
        '\n    _fdn = _fdm.revert_row(_fdl.read_text(encoding="utf-8-sig") if _fdl.exists() else "",'
        f'\n                          _fdb.read_text(encoding="utf-8-sig") if _fdb.exists() else "", {FID})'
        '\n    if _fdn: _awt(_fdl, _fdn, newline="\\n")'
        '\n    elif _fdl.exists(): _fdl.unlink()')
    print(f"  + ForkDonorPatch.txt ({FID} -> donor {_donor}; RELAUNCH to apply -- read at launch, not the menu reload)")
# Item-data CSV deltas: mod-GLOBAL files build_mod emits when the field carries [start_inventory]/[[equipment]]
# (the new-game starting bag/gear, read at NEW-GAME init) or [[shop]] (custom shop inventories, merged by id).
# Deployed only when present, each reversibly (backup pre-existing / delete a newly-created one on revert).
csv_reverts = []
for src_csv, live_csv, label in ((tl.initial_items_csv, live.initial_items_csv, "InitialItems"),
                                 (tl.default_equipment_csv, live.default_equipment_csv, "DefaultEquipment"),
                                 (tl.shop_items_csv, live.shop_items_csv, "ShopItems"),
                                 (tl.synthesis_csv, live.synthesis_csv, "Synthesis"),
                                 (tl.weapons_csv, live.weapons_csv, "Weapons"),
                                 (tl.armors_csv, live.armors_csv, "Armors"),
                                 (tl.items_csv, live.items_csv, "Items"),
                                 (tl.stats_csv, live.stats_csv, "Stats"),
                                 (tl.item_effects_csv, live.item_effects_csv, "ItemEffects"),
                                 (tl.item_equip_patch_txt, live.item_equip_patch_txt, "ItemEquipPatch"),
                                 (tl.bench_flags_txt, live.bench_flags_txt, "BenchFlags"),
                                 (tl.localization_patch_txt, live.localization_patch_txt, "LocalizationPatch"),
                                 (tl.actions_csv, live.actions_csv, "Actions"),
                                 (tl.status_data_csv, live.status_data_csv, "StatusData"),
                                 (tl.status_sets_csv, live.status_sets_csv, "StatusSets"),
                                 (tl.magic_sword_sets_csv, live.magic_sword_sets_csv, "MagicSwordSets"),
                                 (tl.base_stats_csv, live.base_stats_csv, "BaseStats"),
                                 (tl.character_parameters_csv, live.character_parameters_csv, "CharacterParameters"),
                                 (tl.battle_parameters_csv, live.battle_parameters_csv, "BattleParameters"),
                                 (tl.command_sets_csv, live.command_sets_csv, "CommandSets"),
                                 (tl.commands_csv, live.commands_csv, "Commands"),
                                 (tl.leveling_csv, live.leveling_csv, "Leveling"),
                                 (tl.ability_gems_csv, live.ability_gems_csv, "AbilityGems"),
                                 (tl.ability_features_txt, live.ability_features_txt, "AbilityFeatures")):
    if not src_csv.exists():
        continue
    ext = src_csv.suffix                                  # .csv for the deltas; .txt for AbilityFeatures
    live_csv.parent.mkdir(parents=True, exist_ok=True)
    had = live_csv.exists()
    if had:
        _backup(live_csv, BK / f"{label}{ext}.preDEPLOY.{STAMP}")
    shutil.copyfile(src_csv, live_csv)
    csv_reverts.append((label, str(live_csv), had))
    print(f"  + {label}{ext} (data delta)")
# [[learn]] -> per-preset Abilities/<Name>.csv (a FILE SET, one whole file per touched preset). Walk the staging
# Abilities dir; each preset file gets its own reversible backup/restore (joins csv_reverts).
_PRESET_STEMS = {"Zidane", "Vivi", "Garnet", "Steiner", "Freya", "Quina", "Eiko", "Amarant", "Cinna1", "Cinna2",
                 "Marcus1", "Marcus2", "Blank1", "Blank2", "Beatrix1", "Beatrix2", "StageZidane", "StageCinna",
                 "StageMarcus", "StageBlank"}
from ff9mapkit.battle import characterdelta as _cdband   # the custom preset band (one learn file per character)
_abil_dir = tl.abilities_csv("Zidane").parent
if _abil_dir.is_dir():
    for _f in sorted(_abil_dir.glob("*.csv")):
        # base preset learn files by NAME, plus a 13th-char's OWN custom preset by NUMERIC name (Abilities/20.csv,
        # the kit's custom preset band; [playable.abilities]). Skip AbilityGems.csv (handled in the main loop above).
        # WITHOUT the custom-band case the learn file never deploys -> the engine's FF9Abil_HasAp is false -> the
        # char knows EVERY pool spell (no AP gating), which is exactly the "knows all black+white magic" bug. The
        # band comes from the kit, never a literal here: a copied 20-23 silently dropped every preset past 23.
        if _f.stem not in _PRESET_STEMS and not (_f.stem.isdigit()
                                                 and _cdband._PRESET_CUSTOM_MIN <= int(_f.stem) <= _cdband._PRESET_CUSTOM_MAX):
            continue
        _live_f = live.abilities_csv(_f.stem)
        _live_f.parent.mkdir(parents=True, exist_ok=True)
        _had = _live_f.exists()
        if _had:
            _backup(_live_f, BK / f"{_f.stem}.csv.preDEPLOY.{STAMP}")
        shutil.copyfile(_f, _live_f)
        csv_reverts.append((_f.stem, str(_live_f), _had))
        print(f"  + Abilities/{_f.stem}.csv (learn list)")
# [[playable]] rename screen: one background per custom character (FF9_Data/EmbeddedAsset/UI/Sprites/name<id>, an
# extensionless PNG that NameSettingUI loads by that bare path). Each file gets its own reversible backup (joins
# csv_reverts). Read when the screen opens, so a re-deploy shows at the next rename.
_rn_dir = tl.rename_screen_dir
if _rn_dir.is_dir():
    for _f in sorted(_rn_dir.iterdir()):
        if not (_f.is_file() and _f.name.startswith("name") and _f.name[4:].isdigit()):
            continue
        _live_f = live.rename_screen_dir / _f.name
        _live_f.parent.mkdir(parents=True, exist_ok=True)
        _had = _live_f.exists()
        if _had:
            _backup(_live_f, BK / f"{_f.name}.preDEPLOY.{STAMP}")
        shutil.copyfile(_f, _live_f)
        csv_reverts.append((_f.name, str(_live_f), _had))
        print(f"  + {_f.name} (rename-screen background)")
# [playable.abilities] minted unique command -> a per-lang com_name.mes NAME overlay (FF9_Data/embeddedasset/text/
# <lang>/command/). Each lang's file gets its own reversible backup/restore (joins csv_reverts). WITHOUT this the
# Commands.csv pool + CommandSets slot deploy (the command works) but shows a blank/placeholder name, not the mint.
for _lang in LANGS:
    _src_cn = tl.command_name_mes(_lang)
    if not _src_cn.exists():
        continue
    _live_cn = live.command_name_mes(_lang)
    _live_cn.parent.mkdir(parents=True, exist_ok=True)
    _had = _live_cn.exists()
    if _had:
        _backup(_live_cn, BK / f"com_name-{_lang}.mes.preDEPLOY.{STAMP}")
    shutil.copyfile(_src_cn, _live_cn)
    csv_reverts.append((f"com_name-{_lang}", str(_live_cn), _had))
    print(f"  + text/{_lang}/command/com_name.mes (command name)")
# [playable.abilities] inline custom ability -> a per-lang aa_name.mes NAME overlay (the Actions.csv row itself rides
# the "Actions" CSV sync above). Same reversible backup/restore pattern as com_name.
for _lang in LANGS:
    _src_an = tl.ability_name_mes(_lang)
    if not _src_an.exists():
        continue
    _live_an = live.ability_name_mes(_lang)
    _live_an.parent.mkdir(parents=True, exist_ok=True)
    _had = _live_an.exists()
    if _had:
        _backup(_live_an, BK / f"aa_name-{_lang}.mes.preDEPLOY.{STAMP}")
    shutil.copyfile(_src_an, _live_an)
    csv_reverts.append((f"aa_name-{_lang}", str(_live_an), _had))
    print(f"  + text/{_lang}/ability/aa_name.mes (ability name)")
# [[folklore]] codex entries -> the three per-lang KeyItem text overlays (FF9_Data/embeddedasset/text/<lang>/
# keyitem/). Same reversible backup/restore pattern as com_name/aa_name. KeyItem text is imported ONCE at engine
# startup (KeyItemImporter.LoadInternal) -- there is NO hot-reload for it, so the first deploy AND every text
# edit need a RELAUNCH (the ~ reload re-reads only the field's .eb/.mes/scene/walkmesh).
_folk_deployed = False
for _lang in LANGS:
    for _chan, _path_fn in (("imp_name", "keyitem_name_mes"), ("imp_help", "keyitem_help_mes"),
                            ("imp_skin", "keyitem_skin_mes")):
        _src_fk = getattr(tl, _path_fn)(_lang)
        if not _src_fk.exists():
            continue
        _live_fk = getattr(live, _path_fn)(_lang)
        _live_fk.parent.mkdir(parents=True, exist_ok=True)
        _had = _live_fk.exists()
        if _had:
            _backup(_live_fk, BK / f"{_chan}-{_lang}.mes.preDEPLOY.{STAMP}")
        shutil.copyfile(_src_fk, _live_fk)
        csv_reverts.append((f"{_chan}-{_lang}", str(_live_fk), _had))
        _folk_deployed = True
# the codex registry sidecar (categories + the s45 screen's entry set + the Key-Items filter)
_src_fp = tl.folklore_patch
if _src_fp.exists():
    _live_fp = live.folklore_patch
    _had = _live_fp.exists()
    if _had:
        _backup(_live_fp, BK / f"FolklorePatch.txt.preDEPLOY.{STAMP}")
    shutil.copyfile(_src_fp, _live_fp)
    csv_reverts.append(("FolklorePatch", str(_live_fp), _had))
    _folk_deployed = True
    print("  + FolklorePatch.txt (Folklore codex registry)")
# the completion-Journal catalog sidecar (sections + entries + deferred; the s81+ menu's data --
# read once per process by JournalRegistry, so a catalog edit needs a RELAUNCH, not ~ reload)
_src_jp = tl.journal_patch
if _src_jp.exists():
    _live_jp = live.journal_patch
    _had = _live_jp.exists()
    if _had:
        _backup(_live_jp, BK / f"JournalPatch.txt.preDEPLOY.{STAMP}")
    shutil.copyfile(_src_jp, _live_jp)
    csv_reverts.append(("JournalPatch", str(_live_jp), _had))
    print("  + JournalPatch.txt (completion-Journal catalog) -> RELAUNCH to apply (loads once per process)")
if _folk_deployed:
    print("  + text/<lang>/keyitem/{imp_name,imp_help,imp_skin}.mes (Folklore codex) -> RELAUNCH to apply "
          "(KeyItem text + the FolklorePatch registry load once per process, not the ~ reload)")
    # The one config hazard: [Import] Enabled=1 makes TextImporter run the EXTERNAL combined-KeyItems.strings
    # path and skip the cumulative .mes import entirely -> the codex text would silently never load.
    _ini = Path(GAME) / "Memoria.ini"
    if _ini.exists():
        _in_import = False
        for _ln in _ini.read_text(encoding="utf-8", errors="replace").splitlines():
            _s = _ln.strip()
            if _s.startswith("["):
                _in_import = _s.lower() == "[import]"
            elif _in_import and _s.lower().replace(" ", "").startswith("enabled=1"):
                print("  !! Memoria.ini [Import] Enabled=1 -- Folklore text will NOT load (the external "
                      "text-import path skips the cumulative KeyItem .mes). Set [Import] Enabled=0.")
                break
# [playable.abilities] SCRIPTED custom ability (`script = {template/body}`) -> the minted battle-FORMULA DLL
# (Memoria.Scripts.<MOD>.dll) the engine Assembly.LoadFile's IN ADDITION to its base (project-ff9-scripts-dll).
# The DLL is the load-bearing artifact -> ship it reversibly (backup/restore/delete, like the CSVs; it joins
# csv_reverts). Its C# Sources are runtime-INERT -> copied additively for provenance + a future recompile. The
# Actions.csv scriptId repoint rides the "Actions" sync above. LOADED ONCE AT THE TITLE SCREEN -> RELAUNCH (not ~).
_src_dll = tl.scripts_dll(MOD_FOLDER)
if _src_dll.exists():
    from ff9mapkit.battle import scriptcompile as _scomp
    _live_dll = live.scripts_dll(MOD_FOLDER)
    _live_dll.parent.mkdir(parents=True, exist_ok=True)
    _had_dll = _live_dll.exists()
    if _had_dll:
        _backup(_live_dll, BK / f"{_src_dll.name}.preDEPLOY.{STAMP}")
    try:
        shutil.copyfile(_src_dll, _live_dll)
    except OSError as _dllerr:
        # A running FF9 process memory-maps its loaded Scripts DLL (Assembly.LoadFile) -> Windows refuses to
        # open it for writing (surfaces as a confusing errno, not a plain PermissionError). The backup above
        # already succeeded and nothing live was touched -- just a blocked write, not a corrupted deploy.
        print(f"\n!! could not write {_live_dll.name}: {_dllerr}\n"
              f"   FF9 is very likely still RUNNING with this DLL loaded (it stays mapped even at the title "
              f"screen). Fully QUIT the game (not just return to title), then re-run this deploy.", file=sys.stderr)
        sys.exit(2)
    csv_reverts.append((_src_dll.stem, str(_live_dll), _had_dll))    # stem+".dll" -> the revert codegen's {label}{ext}
    # carry the build stamp (which engine the DLL was compiled against) so the health check / a redeploy can WARN
    # on version drift before the game throws a MissingMemberException at cast (project-ff9-scripts-dll).
    _src_stamp, _live_stamp = _scomp._stamp_path(_src_dll), _scomp._stamp_path(_live_dll)
    if _src_stamp.exists():
        _had_stamp = _live_stamp.exists()
        if _had_stamp:
            _backup(_live_stamp, BK / f"{_live_stamp.name}.preDEPLOY.{STAMP}")
        shutil.copyfile(_src_stamp, _live_stamp)
        csv_reverts.append((_live_stamp.stem, str(_live_stamp), _had_stamp))    # stem+".json" -> revert {label}{ext}
    # Sources are runtime-INERT (the game loads only the DLL) -- shipped for provenance + live recompiles.
    # BUILD-owned dirs (Battle formulas, [difficulty], the Overload hub) are REPLACED wholesale: a stale live
    # copy of a removed feature would silently resurrect it at the next live recompile. LIVE-owned feature
    # dirs (battle telemetry) are never touched by the copy.
    from ff9mapkit.battle import overload as _ovl
    _src_srcroot = tl.scripts_dir / "Sources"
    _build_dirs = set(_ovl.build_owned_dirs())
    if _src_srcroot.is_dir():                             # anything the BUILD emitted is build-owned by definition
        _build_dirs |= {d.name for d in _src_srcroot.iterdir() if d.is_dir()}
    for _dname in sorted(_build_dirs):
        _src_d, _live_d = _src_srcroot / _dname, live.scripts_dir / "Sources" / _dname
        shutil.rmtree(_live_d, ignore_errors=True)
        if _src_d.is_dir():
            shutil.copytree(_src_d, _live_d)
    print(f"  + {_src_dll.name} (mod scripts DLL) -> RELAUNCH to load (once at title, not the menu reload)")
    # HOOK STICKINESS (generic -- one path for telemetry + whatever Overload feature comes next): the build's
    # DLL was compiled from the BUILD's sources alone, so a LIVE-owned Overload feature (battle telemetry)
    # would be silently dropped by the copy above -> regenerate the hub + recompile the live DLL from ALL
    # live sources to fold it back in (ff9mapkit.battle.overload.compile_live).
    if _ovl.has_live_extras(live):
        _names = ", ".join(f["name"] for f in _ovl.live_extras(live))
        try:
            _ovl.compile_live(live.root, game=GAME)
            print(f"  + recompiled {_live_dll.name} WITH the live Overload feature(s): {_names} (they stay on)")
        except _scomp.ScriptCompileError as _te:
            print(f"  !! could not fold the live Overload feature(s) ({_names}) back into {_live_dll.name}: {_te}")
    _drift = _scomp.engine_drift_warning(_live_dll, game=GAME)       # normally quiet (just built vs this install)
    if _drift:
        print(f"  !! {_drift}")
csv_revert_code = ""
for _label, _live, _had in csv_reverts:
    _ext = Path(_live).suffix                             # backup keeps the real extension (.csv / .txt)
    if _had:
        csv_revert_code += f'\nshutil.copyfile(BK/f"{_label}{_ext}.preDEPLOY.{{STAMP}}", Path({_live!r}))'
    else:
        csv_revert_code += f'\n_p = Path({_live!r})\nif _p.exists(): _p.unlink()'
# These CSVs are read ONCE at engine startup (static ctors: ff9weap/ff9armor/ff9item) or at New-Game init -- the
# menu Reload re-reads only the field's .eb/.mes/scene/walkmesh, NOT item/stat data -> a change needs a RELAUNCH.
_STARTUP_CSVS = {"Weapons", "Armors", "Items", "Stats", "ItemEffects", "ItemEquipPatch", "BenchFlags", "LocalizationPatch", "InitialItems", "ShopItems", "Synthesis",
                 "DefaultEquipment", "Actions", "StatusData", "StatusSets", "BaseStats", "Leveling", "AbilityGems",
                 "AbilityFeatures", "MagicSwordSets", "CharacterParameters", "BattleParameters", "CommandSets",
                 "Commands"}
if any(_l in _STARTUP_CSVS for _l, _, _ in csv_reverts):
    print("  !! item/stat CSVs load at game startup (or New-Game init) -> RELAUNCH to apply (~ Reload won't)")

# BattlePatch.txt: the field's Phase-4 enemy/attack/scene tuning ([[battle_patch]] / [[battle_enemy]] /
# [[battle_attack]]) + any per-encounter BGM. build_mod emits the COMPLETE block into the built mod; we SPLICE
# it into the live file under this field's `//` sentinel markers -- NON-clobbering (a co-deployed battle's
# BGM/repoint lines + a stacked worktree's lines survive) and reversible. The engine skips `//` lines, and
# BattlePatch is parsed once at startup -> a battle-tuning change needs a RELAUNCH (not just ~ Reload).
from ff9mapkit.battle import battlepatch as _bp
_built_block = ([ln for ln in tl.battle_patch.read_text(encoding="utf-8-sig").splitlines() if ln.strip()]
                if tl.battle_patch.exists() else [])
bp_revert_code = ""
# LOCKED read->merge->write: hold <BattlePatch>.lock across the whole window (own sidecar per target
# file, same fsutil.locked_sidecar as the DictionaryPatch rewrite above). merge_battle_patch is a
# non-clobbering splice, but only against what it READ -- a concurrent pair into the same folder still
# drops each other's blocks in the read-to-write window. The has_block trigger reads the live text, so
# the lock spans it too (deciding on a stale read reopens the same window).
# Trigger on the EXACT begin marker, never a substring: "ff9mapkit field 300" is a prefix of field 3000's
# marker, and a false trigger armed a revert for a field that owned no block at all.
try:
    with locked_sidecar(live.battle_patch):
        _live_bp_text = live.battle_patch.read_text(encoding="utf-8-sig") if live.battle_patch.exists() else ""
        if _built_block or _bp.has_block(_live_bp_text, FID):
            if live.battle_patch.exists():
                _backup(live.battle_patch, BK / f"BattlePatch.txt.preDEPLOY.{STAMP}")
            _merged = _bp.merge_battle_patch(_live_bp_text, _built_block, FID)
            if _merged:
                atomic_write_text(live.battle_patch, _merged, newline="\n")
            elif live.battle_patch.exists():
                live.battle_patch.unlink()
            # SURGICAL revert (battlepatch.revert_splice): restore OUR pre-deploy block into the file as it
            # stands AT REVERT TIME -- never a snapshot restore, which re-clobbered every block a co-deploy
            # spliced in between (a battle's tuning silently vanished on this field's next redeploy prelude).
            # LOCKED like the deploy-side splice; a timeout PROPAGATES (the prelude checks the exit code).
            bp_revert_code = (
                '\nfrom ff9mapkit.battle import battlepatch as _bpm'
                '\nfrom ff9mapkit.fsutil import atomic_write_text as _awt, locked_sidecar as _lsc'
                '\n_bpb = BK/f"BattlePatch.txt.preDEPLOY.{STAMP}"'
                '\nwith _lsc(live.battle_patch):'
                '\n    _bpn = _bpm.revert_splice(live.battle_patch.read_text(encoding="utf-8-sig") if live.battle_patch.exists() else "",'
                f'\n                             _bpb.read_text(encoding="utf-8") if _bpb.exists() else "", {FID})'
                '\n    if _bpn: _awt(live.battle_patch, _bpn, newline="\\n")'
                '\n    elif live.battle_patch.exists(): live.battle_patch.unlink()')
except FileLockTimeout as _lke:
    print(f"!! {_lke}\n"
          f"!! NOT splicing the [[battle_patch]] block into {live.battle_patch} -- the field is deployed "
          f"but its battle tuning is NOT. Re-run this deploy once the other writer finishes.", file=sys.stderr)
    sys.exit(2)
if bp_revert_code and _built_block:
    print(f"  + BattlePatch.txt (battle tuning + BGM, merged under field-{FID} markers; RELAUNCH to apply)")

# TextPatch.txt: the field's item NAME/DESCRIPTION overrides ([[item_text]] -> >DATABASE find/replace).
# Same non-clobbering splice-under-`//`-markers as BattlePatch (another field's item text + a stacked
# worktree's lines survive) and reversible. The engine skips `//` lines; TextPatch is read once at
# DataPatchers.Initialize (AssetManager bring-up) -> a text change needs a RELAUNCH (not just ~ Reload).
from ff9mapkit.content import itemtext as _itxt
_built_tp = ([ln for ln in tl.text_patch.read_text(encoding="utf-8").splitlines() if ln.strip()]
             if tl.text_patch.exists() else [])
tp_revert_code = ""
# LOCKED read->merge->write on <TextPatch>.lock -- same lost-update class + same shape as the BattlePatch
# splice above (the has_block trigger read sits inside the lock too).
try:
    with locked_sidecar(live.text_patch):
        _live_tp_text = live.text_patch.read_text(encoding="utf-8") if live.text_patch.exists() else ""
        if _built_tp or _itxt.has_block(_live_tp_text, FID):   # exact marker, same as the BattlePatch trigger
            if live.text_patch.exists():
                _backup(live.text_patch, BK / f"TextPatch.txt.preDEPLOY.{STAMP}")
            _merged_tp = _itxt.merge_text_patch(_live_tp_text, _built_tp, FID)
            if _merged_tp:
                atomic_write_text(live.text_patch, _merged_tp, newline="\n")
            elif live.text_patch.exists():
                live.text_patch.unlink()
            # SURGICAL revert (itemtext.revert_splice) -- same contract as the BattlePatch fragment above,
            # LOCKED the same way; a timeout PROPAGATES (the prelude checks the exit code).
            tp_revert_code = (
                '\nfrom ff9mapkit.content import itemtext as _itm'
                '\nfrom ff9mapkit.fsutil import atomic_write_text as _awt, locked_sidecar as _lsc'
                '\n_tpb = BK/f"TextPatch.txt.preDEPLOY.{STAMP}"'
                '\nwith _lsc(live.text_patch):'
                '\n    _tpn = _itm.revert_splice(live.text_patch.read_text(encoding="utf-8") if live.text_patch.exists() else "",'
                f'\n                             _tpb.read_text(encoding="utf-8") if _tpb.exists() else "", {FID})'
                '\n    if _tpn: _awt(live.text_patch, _tpn, newline="\\n")'
                '\n    elif live.text_patch.exists(): live.text_patch.unlink()')
except FileLockTimeout as _lke:
    print(f"!! {_lke}\n"
          f"!! NOT splicing the [[item_text]] block into {live.text_patch} -- the field is deployed but "
          f"its item text is NOT. Re-run this deploy once the other writer finishes.", file=sys.stderr)
    sys.exit(2)
if tp_revert_code and _built_tp:
    print(f"  + TextPatch.txt (item name/desc, merged under field-{FID} markers; RELAUNCH to apply)")
# last live write done -- release the folder lock before the ledger + guards (they live OUTSIDE the folder,
# and the generated revert below is only WRITTEN here, into scroll_out; it takes the lock itself when RUN).
_folder_lock.close()
print(f"deployed {name} -> field {FID} (reachable via the New-Game auto-warp)")

# deploy LEDGER (diagnostics only, never load-bearing -- record() swallows filesystem failures). Written
# beside Memoria.ini, OUTSIDE every mod folder, so a deploy_campaign rmtree can't erase the history. What
# it buys: `ff9mapkit doctor` reconciles this against the live DictionaryPatches, so a registration that
# later VANISHES names the checkout + time that put it there -- the thing the 2026-07-18 field-4003 hunt
# had no way to learn (a retired line and a lost line are the same absent line).
from ff9mapkit import deploylog as _dlog
_dlog.record(GAME, _dlog.DEPLOYED, FID, MOD_FOLDER, checkout=_REPO, note=f"{name} <- {TOML.name}")

# The generated revert script is authored by ff9mapkit.reverttmpl.build_revert_script (extracted so it is
# unit-testable): every DATA value below is injected as a repr() literal, so a path/name can never break -- let
# alone inject into -- the generated script; the *_revert_code fragments are trusted generated code spliced in
# verbatim (they dedent out of the `for L in LANGS` loop and run once after it).
revert = _revert.build_revert_script(
    kit=KIT, backup_dir=BK, stamp=STAMP, mod_folder=MOD_FOLDER, fid=FID, name=name,
    fbg=FBG, text_block=text_block, repo=_REPO,
    mint_ids=mint_ids, mint_anim_keys=mint_anim_keys, mes_blocks=message_blocks, mes_fresh=mes_fresh,
    csv_revert_code=csv_revert_code, bp_revert_code=bp_revert_code,
    tp_revert_code=tp_revert_code, fork_revert_code=fork_revert_code)
(OUT / f"revert_deploy_{FID}.py").write_text(revert, encoding="utf-8", newline="\n")    # per-id revert
(OUT / "revert_deploy.py").write_text(revert, encoding="utf-8", newline="\n")            # generic = latest deploy
shutil.rmtree(tmp, ignore_errors=True)
print(f"revert: {OUT / ('revert_deploy_%d.py' % FID)}  (or revert_deploy.py for the latest)")

# text-block guard, BOTH axes: (1) a HIGHER-priority Memoria.ini FolderNames folder also defines this field's
# .mes block -> the engine renders THAT folder's text, not ours (the shared-1073 collision); (2) the block is a
# REAL FF9 location's -> we overwrite the shipping game's own dialogue (the base game is in the engine's
# cumulative text merge, so this needs no stacking at all). A VERBATIM fork re-ships its donor's own text on the
# donor's own block, so it is exempt from (2) -- the overwrite is a byte-identical no-op. So is a deploy that
# copied no .mes for the block (mes_written empty): nothing of ours enters the merge.
try:
    from ff9mapkit.deploystack import check_text_block_shadow, shadow_warning, donor_block_for
    # The exemption is the DONOR'S OWN BLOCK, not "is a fork": a fork left on the kit default really does
    # overwrite Black Mage Village, and a --native/BG-borrow fork (recorded as source_field/borrow_field,
    # NOT verbatim_eb) is just as entitled to its donor's block as a verbatim one.
    _donor_block = donor_block_for(proj.raw)
    _warn = shadow_warning(
        check_text_block_shadow(GAME, MOD_FOLDER, text_block,
                                verbatim_blocks=() if _donor_block is None else {_donor_block},
                                writes_mes=bool(mes_written)),
        MOD_FOLDER)
    if _warn:
        print(f"\n  !! {_warn}")
except Exception as _ge:
    # a guard failure must never break a deploy -- but it must never be SILENT either: a swallowed
    # crash here disables the text-shadow warning layer forever (a check that cannot fail). The
    # check functions already handle a missing/odd Memoria.ini themselves; reaching this line means
    # the guard itself is broken.
    print(f"  (text-shadow guard unavailable -- fix it, the shadow is now UNCHECKED: {_ge})")

# id-collision guard: this field id ALSO registered (as a FieldScene/BattleScene) by another stacked FolderNames
# folder collides in the GLOBAL FF9DBAll.EventDB -> one side loads the wrong .eb -> black screen (the 30011 vs
# -bb CAMKEYS bug). A loud WARN (not abort) -- single-field test deploys are iterative.
try:
    from ff9mapkit.deploystack import check_id_collisions, id_collision_warning
    _iw = id_collision_warning(check_id_collisions(GAME, MOD_FOLDER, {FID}), MOD_FOLDER)
    if _iw:
        print(f"\n  !! {_iw}")
except Exception as _ge:
    print(f"  (id-collision guard unavailable -- fix it, collisions are now UNCHECKED: {_ge})")

# 3DModel-id guard: a minted `3DModel <id>` this deploy registers (mint_lines) that another stacked
# FolderNames folder ALSO registers collides in the GLOBAL FF9BattleDB.GEO -- a DIFFERENT DB from EventDB,
# so the guard above cannot see it (and must not: the mint band 6000+ overlaps the field band 4000-9899, so
# a 3DModel id equal to a foreign FieldScene id is routine, NOT a collision). A shared GEO id maps to ONE
# name -> the loser's [[mint]]/[[npc]]/skin loads the WRONG model. Same loud-WARN contract as above.
try:
    from ff9mapkit.deploystack import check_model_id_collisions, model_id_collision_warning
    _geo_ids = {int(i) for i in mint_ids}
    if _geo_ids:
        _mw = model_id_collision_warning(check_model_id_collisions(GAME, MOD_FOLDER, _geo_ids), MOD_FOLDER)
        if _mw:
            print(f"\n  !! {_mw}")
except Exception as _ge:
    print(f"  (3DModel-id guard unavailable -- fix it, model-id collisions are now UNCHECKED: {_ge})")

# CSV-shadow guard: the starting bag (InitialItems.csv) is read HIGHEST-PRIORITY-WINS, so deploying it into a
# folder a HIGHER-priority FolderNames folder also ships silently drops it. (ShopItems/DefaultEquipment MERGE,
# so they don't whole-file-shadow.) Only check the ones this deploy actually shipped.
try:
    from ff9mapkit.deploystack import check_csv_shadow, HIGHEST_WINS_CSVS
    for _label, _live, _had in csv_reverts:
        for _rel in HIGHEST_WINS_CSVS:
            if _rel.rsplit("/", 1)[-1].lower().startswith(_label.lower()):
                _cw = check_csv_shadow(GAME, MOD_FOLDER, _rel)
                if _cw:
                    print(f"\n  !! {_cw}")
except Exception as _ge:
    print(f"  (csv-shadow guard unavailable -- fix it, the shadow is now UNCHECKED: {_ge})")

print(f"\n=== Reach it in-game: ~ -> debug menu -> Warp to field {FID} "
      f"(or New Game, if the auto-warp targets {FID}). ===")
