"""Static cover for the per-id field deploy: ``ff9mapkit/deployfield.py`` (the algorithm) and its repo shim
``tools/deploy_field.py`` (the dev-loop levers: the ``.ff9deploy.toml`` pin, the ``--id`` nag, the main-repo dirs).

The deploy touches a live game install, so most of its wiring is checked by AST over the module source, the same
way ``test_deploylog.py`` checks the revert template. What matters here is not that some predicate exists but that
it is THE LIBRARY'S: the same object decides which live registrations the rewrite strips and which of those strips
deserve a warning, so a hand-rolled copy that drifts from ``dictpatch`` re-opens the silent-loss hole (see
``dictpatch.owned_predicate``). The algorithm moved out of the script into the package (PLAN.md Phase 2) so an
installed copy gets the same deploy; ``_SRC`` follows it, ``_SHIM_SRC`` pins what stays repo-side.
"""
import ast
import os
import pathlib
import sys
import tomllib

import pytest

_SRC = (pathlib.Path(__file__).resolve().parents[1] / "ff9mapkit" / "deployfield.py").read_text(encoding="utf-8")
_SHIM_SRC = (pathlib.Path(__file__).resolve().parents[2] / "tools" / "deploy_field.py").read_text(encoding="utf-8")
# The battle deploy's BODY moved into the package (ff9mapkit.battle.deploy, so an installed copy can run it);
# tools/deploy_battle.py is now a shim that keeps only the repo flavor -- its folder pin resolver.
_BATTLE_SRC = (pathlib.Path(__file__).resolve().parents[1] / "ff9mapkit" / "battle" / "deploy.py").read_text(encoding="utf-8")
_BATTLE_SHIM_SRC = (pathlib.Path(__file__).resolve().parents[2] / "tools" / "deploy_battle.py").read_text(encoding="utf-8")
_CLI_SRC = (pathlib.Path(__file__).resolve().parents[1] / "ff9mapkit" / "cli.py").read_text(encoding="utf-8")


def _assignments(name, src=None):
    """Every value node assigned to ``name`` at any depth of the deploy module (or of ``src``)."""
    return [n.value for n in ast.walk(ast.parse(_SRC if src is None else src))
            if isinstance(n, ast.Assign)
            for t in n.targets if isinstance(t, ast.Name) and t.id == name]


def test_dp_owned_is_the_library_predicate_not_a_hand_rolled_one():
    """The regression: ``_dp_owned`` was a local ``def`` whose id clause read ``ln.split()[1:2] == [str(FID)]``
    -- directive-AGNOSTIC. Mint GEO ids start at 6000 and the custom field band is 4000-9899, so deploying a
    field in that overlap claimed another session's ``3DModel <same id>``, dropped it from the rewritten file,
    and (because this predicate is handed to the foreign-drop guard as ``owned=``) suppressed the warning too.
    One ownership rule, from the library, or the two drift apart again."""
    values = _assignments("_dp_owned")
    assert len(values) == 1, "_dp_owned must be bound exactly once, from the library"
    call = values[0]
    assert isinstance(call, ast.Call), "_dp_owned must be built by dictpatch.owned_predicate, not defined here"
    assert isinstance(call.func, ast.Attribute) and call.func.attr == "owned_predicate"
    # every ownership axis the deploy re-emits must be handed over -- a forgotten kwarg silently un-owns a
    # registration class and makes the guard cry wolf on every deploy that emits it.
    # `text_blocks` is the MessageFile axis: a custom mesID is registered BY BLOCK, not by field id, so it
    # cannot be derived from `fid` here -- a derived block equals the id, an explicit one need not.
    assert {kw.arg for kw in call.keywords} == {"fid", "model_ids", "anim_keys",
                                               "status_icon_ids", "charname_keys", "text_blocks"}


def test_no_hand_rolled_field_id_column_test_survives():
    """A belt-and-braces text fence on the exact directive-agnostic construct that caused this: any line
    whose column 2 equals the field id, tested without naming a directive."""
    assert "ln.split()[1:2] == [str(FID)]" not in _SRC
    assert "ln.split()[1:2] != [str(FID)]" not in _SRC       # the pre-guard filter form


def test_foreign_drop_guard_is_still_handed_that_predicate():
    """The guard's precision is the predicate's precision; passing no ``owned`` cries wolf on every deploy,
    passing a different one goes silent. Pin that the call site spends the same object."""
    calls = [n for n in ast.walk(ast.parse(_SRC))
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
             and n.func.attr == "foreign_registrations_dropped"]
    assert len(calls) == 1
    owned = [kw.value for kw in calls[0].keywords if kw.arg == "owned"]
    assert len(owned) == 1 and isinstance(owned[0], ast.Name) and owned[0].id == "_dp_owned"


def _first_call_line(tree, pred):
    """The earliest source line of a Call node matching ``pred`` (asserts one exists)."""
    lines = [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Call) and pred(n)]
    assert lines, "expected call not found in ff9mapkit/deployfield.py"
    return min(lines)


_GUARDS = {"check_text_block_shadow", "check_id_collisions", "check_csv_shadow", "check_model_id_collisions"}


def _guard_handlers(src):
    """(guard_name, handler) pairs: every except handler wrapping a live-stack guard call."""
    out = []
    for node in ast.walk(ast.parse(src)):
        if not isinstance(node, ast.Try):
            continue
        called = {n.func.id if isinstance(n.func, ast.Name) else getattr(n.func, "attr", "")
                  for stmt in node.body for n in ast.walk(stmt) if isinstance(n, ast.Call)}
        for g in called & _GUARDS:
            out.extend((g, h) for h in node.handlers)
    return out


def test_the_live_stack_guards_are_wired_and_their_crashes_print():
    """Lane I (2026-08-24): the live-stack guards (text-block shadow / EventDB id collision / CSV
    shadow) each sat in ``except Exception: pass`` -- so a deploystack regression would disable the
    whole warning layer silently and FOREVER (the 'check that cannot fail' class), while every
    deploy kept printing a clean-looking transcript. And deploy_battle.py, which registers
    BattleScene ids in the same GLOBAL EventDB (the 30011 collision WAS FieldScene-vs-BattleScene),
    carried no id guard at all. Pin both: the guards are called, and every guard's except handler
    PRINTS (still never breaks a deploy -- the check functions handle a missing Memoria.ini
    themselves; the handler only fires when the guard itself is broken, and that must be visible).

    Extended for the GEO half of the same law: `3DModel <id>` lines register minted GEO ids in
    FF9BattleDB.GEO -- a DIFFERENT global DB from EventDB, which check_id_collisions deliberately
    does NOT parse (the mint band 6000+ overlaps the field band 4000-9899, so merging them would
    false-positive on shared numbers). Every path that ships 3DModel lines -- deploy_field's
    mint_lines merge, deploy_battle's info["dictionary"] splice, and `model-mint --deploy` in the
    CLI -- must run check_model_id_collisions under the same print-on-crash contract."""
    for src, who, want in ((_SRC, "deploy_field", _GUARDS),
                           (_BATTLE_SRC, "deploy_battle", {"check_id_collisions", "check_model_id_collisions"}),
                           (_CLI_SRC, "cli model-mint --deploy", {"check_model_id_collisions"})):
        pairs = _guard_handlers(src)
        assert {g for g, _ in pairs} >= want, f"{who}: guard call(s) missing"
        assert pairs, who
        for g, h in pairs:
            prints = [n for stmt in h.body for n in ast.walk(stmt)
                      if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print"]
            assert prints, f"{who}: the {g} guard's except handler must print, not pass silently"


def test_the_vanilla_text_axis_is_fed_by_the_mes_the_deploy_copies():
    """The false alarm (bench 30930, an `import 1607 --editable` fork on block 358): the guard judged the
    FieldScene textid, so a field that ships NO .mes -- it only READS its real block -- was told it
    "replaces that location's own dialogue". `writes_mes` must come from the one list the .mes copy itself
    appends to, so the warning fires exactly when a real block's .mes lands, and cannot drift from the copy.
    (The two outcomes of the rule are pinned behaviourally in test_deploystack.)"""
    tree = ast.parse(_SRC)
    guard = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
             and n.func.id == "check_text_block_shadow"]
    assert len(guard) == 1
    kw = [k.value for k in guard[0].keywords if k.arg == "writes_mes"]
    assert len(kw) == 1, "the guard must be told whether this deploy writes the block's .mes"
    fed_by = {n.id for n in ast.walk(kw[0]) if isinstance(n, ast.Name)} - {"bool"}
    assert len(fed_by) == 1, "writes_mes must derive from ONE recorded list, not a textid test"
    (rec,) = fed_by

    def _copies_mes(stmt):                    # shutil.copyfile(<src>, live.mes_path(...))
        return any(isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr == "copyfile"
                   and len(c.args) == 2 and isinstance(c.args[1], ast.Call)
                   and isinstance(c.args[1].func, ast.Attribute) and c.args[1].func.attr == "mes_path"
                   for c in ast.walk(stmt))

    def _appends_rec(stmt):
        return any(isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr == "append"
                   and isinstance(c.func.value, ast.Name) and c.func.value.id == rec for c in ast.walk(stmt))

    branches = [n for n in ast.walk(tree) if isinstance(n, ast.If) and any(_copies_mes(s) for s in n.body)]
    assert len(branches) == 1, "exactly one branch copies the field's .mes into the live folder"
    assert any(_appends_rec(s) for s in branches[0].body), \
        f"{rec} must be appended in the SAME branch that copies the .mes -- that is what 'writes' means"
    appends = [n for n in ast.walk(tree) if isinstance(n, ast.Expr) and _appends_rec(n)]
    assert len(appends) == 1, f"nothing but the .mes copy may record into {rec}"
    inits = _assignments(rec)
    assert len(inits) == 1 and isinstance(inits[0], ast.List) and not inits[0].elts, f"{rec} starts empty, once"


def test_the_revert_is_told_which_mes_the_deploy_wrote_fresh():
    """The leak: a .mes the deploy wrote where none stood has no backup, so the revert left it -- and on a REAL
    block that leftover keeps overwriting the location's dialogue through every later redeploy's prelude,
    unflagged (the guard above now fires only for a .mes THIS deploy writes). Pin the deploy half of the fix:
      * ``mes_fresh`` starts as one empty map and is handed to build_revert_script as ``mes_fresh=``;
      * it is filled ONLY in the branch that copies the .mes into the live folder (so it can never name a
        language the deploy did not write), and only past a test on ``mes_backed``;
      * ``mes_backed`` is filled ONLY in the branch that takes the pre-deploy ``.mes.preDEPLOY`` backup -- the
        exact file whose presence makes the revert restore instead of delete;
      * the recorded value is the sha256 hexdigest the revert compares against (its behaviour is pinned by
        running it, in test_revert_script)."""
    tree = ast.parse(_SRC)
    inits = _assignments("mes_fresh")
    assert len(inits) == 1 and isinstance(inits[0], ast.Dict) and not inits[0].keys, "mes_fresh starts empty, once"
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
             and n.func.attr == "build_revert_script"]
    assert len(calls) == 1
    kw = [k.value for k in calls[0].keywords if k.arg == "mes_fresh"]
    assert len(kw) == 1 and isinstance(kw[0], ast.Name) and kw[0].id == "mes_fresh", \
        "the revert must be told which languages were written fresh"

    def _stores_into(node, name):             # <name>[...] = ...
        return [n for n in ast.walk(node) if isinstance(n, ast.Assign) for t in n.targets
                if isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name) and t.value.id == name]

    stores = _stores_into(tree, "mes_fresh")
    assert len(stores) == 1, "mes_fresh is recorded in exactly one place"
    copy_branch = [n for n in ast.walk(tree) if isinstance(n, ast.If)
                   and any("mes_written.append" in ast.unparse(s) for s in n.body)]
    assert len(copy_branch) == 1
    assert any(s is stores[0] for s in ast.walk(copy_branch[0])), \
        "mes_fresh must be recorded inside the branch that copies the .mes into the live folder"
    guard = [n for n in ast.walk(copy_branch[0]) if isinstance(n, ast.If)
             and any(s is stores[0] for s in ast.walk(n))
             and "mes_backed" in {x.id for x in ast.walk(n.test) if isinstance(x, ast.Name)}]
    assert guard, "only a language with NO backup is fresh"
    val = ast.unparse(stores[0].value)
    assert "sha256" in val and "hexdigest" in val and "mes_path" in val, \
        "record the sha256 hexdigest of the live .mes that landed -- the revert compares exactly that"

    adds = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
            and n.func.attr == "add" and isinstance(n.func.value, ast.Name) and n.func.value.id == "mes_backed"]
    assert len(adds) == 1, "mes_backed is recorded in exactly one place"
    backup_branch = [n for n in ast.walk(tree) if isinstance(n, ast.If)
                     and any(isinstance(s, ast.Expr) and s.value is adds[0] for s in n.body)]
    assert len(backup_branch) == 1 and ".mes.preDEPLOY." in ast.unparse(backup_branch[0]), \
        "mes_backed must be recorded in the branch that writes the .mes backup the revert restores from"
    assert _SRC.index("mes_backed = set()") < _SRC.index("mes_fresh = {}"), "backups are taken before the copy"


def test_the_slot_id_is_band_checked_through_the_shared_validator_before_the_build():
    """Lane G: ``--id`` (and the .ff9deploy pin) override the toml's id AFTER its author-time checks ran,
    and 9000-9012 is the engine's world-dispatcher hole -- a FieldScene there clobbers EVT_WORLD_WORLDxx
    at the next launch. The deploy must band-check FID through the SHARED validator
    (``pack.check_custom_id``, which owns the band voice AND the hole carve-out) before ``build_mod``,
    so a bad slot fails with nothing built and nothing live touched. One helper (``check_slot``) owns the
    call, and both the deploy and its dry run spend it."""
    tree = ast.parse(_SRC)
    checks = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
              and n.func.attr == "check_custom_id"]
    assert len(checks) == 1, "FID must be validated in exactly one place, by pack.check_custom_id"
    assert isinstance(checks[0].args[0], ast.Name) and checks[0].args[0].id == "FID"
    fns = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    assert any(x is checks[0] for x in ast.walk(fns["check_slot"])), "check_slot owns the validator call"
    for fn in ("_deploy", "plan_field_at_id"):
        calls = [n for n in ast.walk(fns[fn]) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                 and n.func.id == "check_slot"]
        assert len(calls) == 1, f"{fn} must band-check its slot through check_slot"
    slot = _first_call_line(fns["_deploy"], lambda n: isinstance(n.func, ast.Name) and n.func.id == "check_slot")
    build = _first_call_line(tree, lambda n: isinstance(n.func, ast.Attribute) and n.func.attr == "build_mod")
    assert slot < build, "the band check must run BEFORE the build (fail fast, touch nothing)"


def test_the_one_lawful_real_band_slot_is_a_fork_on_its_own_donor():
    """The band check landed without build.validate's carve-out, so EVERY in-place deploy (`--id <donor>`, the
    Build tab's In-place route) was refused as "real ids are locked" for months. The exemption is exactly
    build.validate's: an id below the custom band that the field.toml records as its own donor -- nothing else."""
    from ff9mapkit.deployfield import check_slot, in_place_on_donor
    fork = {"verbatim_eb": {"donor": 351}}
    assert in_place_on_donor(351, fork)
    assert in_place_on_donor(351, {"field": {"source_field": 351}})           # a native fork records it here
    assert not in_place_on_donor(352, fork), "a fork may take only its OWN donor's id"
    assert not in_place_on_donor(351, {}), "a novel field never takes a real id"
    assert not in_place_on_donor(30351, {"verbatim_eb": {"donor": 30351}}), "custom-band ids go through the check"
    assert check_slot(351, fork) == 351
    for bad, raw in ((352, fork), (351, {}), (9005, {}), (40000, {})):
        with pytest.raises(ValueError):
            check_slot(bad, raw)
    tree = ast.parse(_SRC)
    (check,) = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and n.func.attr == "check_custom_id"]
    gate = [n for n in ast.walk(tree) if isinstance(n, ast.If) and any(x is check for x in ast.walk(n))]
    assert gate and "in_place_on_donor" in ast.unparse(gate[-1].test), \
        "the band check must be skipped ONLY through in_place_on_donor"


def test_a_bad_slot_stops_the_deploy_before_anything_is_built(tmp_path, capsys):
    """Behavioural twin of the pin above, through the real entry point: a slot in the world-dispatcher hole
    returns rc 2 with the shared voice on stderr, and nothing is written -- not even the reverts dir."""
    from ff9mapkit.deployfield import deploy_field_at_id
    toml = tmp_path / "f.field.toml"
    toml.write_text('[field]\nid = 30001\nname = "F"\narea = 11\n', encoding="utf-8")
    rep = deploy_field_at_id(toml, field_id=9005, mod_folder="MF", backups_dir=tmp_path / "bk",
                             reverts_dir=tmp_path / "rv", game=tmp_path / "game")
    assert rep["rc"] == 2 and not rep["ok"]
    assert "world-map hole" in capsys.readouterr().err
    assert not (tmp_path / "rv").exists() and not (tmp_path / "bk").exists()


def test_build_runs_before_the_prelude_revert():
    """H1 (Lane B, 2026-08): the prelude revert used to run FIRST, so any author error -- a typo'd toml path
    at FieldProject.load, a lint refusal, a BuildError -- aborted with the slot's prior deploy ALREADY torn
    down: the field un-registered and its files deleted over a build that never happened, and a mid-playtest
    ~ Reload/Warp on that id black-screened. The build touches only a private tempdir, so it must come first;
    a failed build then leaves the live install exactly as it was. (build_mod reads nothing live -- verified
    against build.py -- so the reorder has no behavioural cost.)"""
    tree = ast.parse(_SRC)
    load_ln = _first_call_line(tree, lambda n: isinstance(n.func, ast.Attribute) and n.func.attr == "load")
    build_ln = _first_call_line(tree, lambda n: isinstance(n.func, ast.Attribute) and n.func.attr == "build_mod")
    run_ln = _first_call_line(tree, lambda n: isinstance(n.func, ast.Attribute) and n.func.attr == "run"
                              and isinstance(n.func.value, ast.Name) and n.func.value.id == "subprocess")
    assert load_ln < run_ln and build_ln < run_ln, \
        "the prelude revert must run only after a successful load + build"


def test_prelude_revert_failure_aborts_the_deploy():
    """H3: the prelude's subprocess.run result used to be discarded. A revert that crashed midway (mod folder
    wiped by a campaign deploy, a moved backups/ dir) was silently swallowed; the deploy then continued on a
    half-reverted folder -- a stale CSV/patch line the new build no longer ships survives silently -- and
    finally OVERWROTE revert_deploy_<id>.py, orphaning the backups the old revert pointed at. Pin: the run
    result is bound to a name and its returncode is consulted."""
    tree = ast.parse(_SRC)
    runs = [n for n in ast.walk(tree) if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call)
            and isinstance(n.value.func, ast.Attribute) and n.value.func.attr == "run"
            and isinstance(n.value.func.value, ast.Name) and n.value.func.value.id == "subprocess"]
    assert len(runs) == 1, "the prelude subprocess.run must be BOUND so its returncode can be checked"
    (target,) = runs[0].targets
    assert isinstance(target, ast.Name)
    assert any(isinstance(n, ast.Attribute) and n.attr == "returncode"
               and isinstance(n.value, ast.Name) and n.value.id == target.id
               for n in ast.walk(tree)), "the prelude's returncode is never checked -- a crashed revert " \
                                         "would be silently deployed over"


def test_splice_reverts_are_surgical_not_snapshot_restores():
    """H2 (Lane B, 2026-08): BattlePatch/TextPatch/ForkDonorPatch deploy as non-clobbering splices, but the
    generated reverts restored the whole pre-deploy SNAPSHOT -- re-clobbering every block/row another deploy
    spliced in between. A redeploy runs its revert as the prelude, so the loss window was the whole gap
    between two deploys of an id: redeploy field 30500 and a co-deployed battle's tuning (or a later fork's
    donor row) silently vanished. The fragments must spend the library's surgical revert instead."""
    assert _SRC.count("_bpm.revert_splice") == 1 and _SRC.count("_itm.revert_splice") == 1, \
        "BattlePatch AND TextPatch revert fragments must spend the library's surgical revert"
    assert "revert_row" in _SRC, "the ForkDonorPatch revert fragment"
    assert "merge_row" in _SRC, "the deploy-side ForkDonorPatch write shares forkdonor's one rule"
    for bad in ('shutil.copyfile(BK/f"BattlePatch.txt.preDEPLOY.{STAMP}", live.battle_patch)',
                'shutil.copyfile(BK/f"TextPatch.txt.preDEPLOY.{STAMP}", live.text_patch)',
                'shutil.copyfile(BK/f"ForkDonorPatch.txt.preDEPLOY.{STAMP}"'):
        assert bad not in _SRC, f"a wholesale snapshot restore is back: {bad}"
    # and the triggers use the exact-marker helper, never a substring -- "ff9mapkit field 300" is a prefix
    # of field 3000's marker, and a false trigger armed a revert for a field that owned no block at all.
    assert 'f"ff9mapkit field {FID}" in' not in _SRC
    assert _SRC.count("has_block") >= 2


def test_live_patch_rewrites_are_atomic():
    """M6: the live DictionaryPatch/BattlePatch/TextPatch rewrites went through Path.write_text -- a
    half-written DictionaryPatch (Ctrl-C, disk-full) unregisters EVERY field in the folder at the next
    launch, and these files carry OTHER sessions' lines. fsutil.atomic_write_text is the house rule for
    load-bearing writes (2026-07 review); pin that this script spends it."""
    for bad in ("live.dictionary_patch.write_text", "live.battle_patch.write_text",
                "live.text_patch.write_text"):
        assert bad not in _SRC, f"non-atomic live rewrite is back: {bad}"
    assert "atomic_write_text" in _SRC


def test_deploy_target_resolution_is_loud():
    """M5: a malformed .ff9deploy.toml used to be swallowed (`except Exception: pass`) -- the worktree then
    silently deployed into the SHARED default folder, the exact hazard the pin exists to prevent. Deploy is
    the destructive path, so it must ABORT on a malformed pin. And "always pass --id" was a doc-only mandate
    (feedback-deploy-field-default-sandbox): the silent 4003 default is a shared slot, so defaulting must
    announce itself."""
    assert "refusing to guess a deploy target" in _SHIM_SRC     # the malformed-pin abort
    assert "except Exception:\n            pass" not in _SHIM_SRC
    assert "no --id given" in _SHIM_SRC                          # the defaulted-id warning


def test_generated_revert_fragments_compile_when_spliced():
    """The *_revert_code fragments are Python source built by string concatenation -- a stray quote or a
    bad indent in one yields a revert script that dies at PARSE time, and (H3) a crashed prelude now
    hard-blocks every redeploy of the slot. Evaluate the REAL fragment expressions out of the script's AST
    (with FID bound as in a deploy) and compile the fully spliced revert."""
    tree = ast.parse(_SRC)
    frags = {}
    for name in ("bp_revert_code", "tp_revert_code", "fork_revert_code"):
        exprs = [n.value for n in ast.walk(tree) if isinstance(n, ast.Assign)
                 for t in n.targets if isinstance(t, ast.Name) and t.id == name]
        real = [e for e in exprs if not (isinstance(e, ast.Constant) and e.value == "")]
        assert real, f"no fragment expression found for {name}"
        code = compile(ast.Expression(ast.fix_missing_locations(real[-1])), "<frag>", "eval")
        frags[name] = eval(code, {"FID": 4003})  # noqa: S307 -- evaluating our own source's literal
    from ff9mapkit.reverttmpl import build_revert_script
    src = build_revert_script(game="g", kit="k", backup_dir="b", stamp="s", mod_folder="M", fid=4003, name="T",
                              fbg="F", text_block=4003, repo="r",
                              bp_revert_code=frags["bp_revert_code"],
                              tp_revert_code=frags["tp_revert_code"],
                              fork_revert_code=frags["fork_revert_code"])
    compile(src, "<revert>", "exec")


def _is_abort(node):
    """A loud deploy abort: ``sys.exit(...)`` (a top-level script), a bare ``raise`` (the package battle deploy --
    its CLI prints + exits 2), or the package field deploy's ``_abort(...)``, which prints and raises DeployAbort
    (rc 2) -- pinned behaviourally in test_abort_prints_and_stops_the_deploy."""
    if isinstance(node, ast.Raise):
        return True
    return isinstance(node, ast.Call) and (
        (isinstance(node.func, ast.Attribute) and node.func.attr == "exit")
        or (isinstance(node.func, ast.Name) and node.func.id == "_abort"))


def test_abort_prints_and_stops_the_deploy(capsys):
    """The package never calls sys.exit (a library function would kill its caller -- the Workspace, a test);
    every abort goes through ``_abort``, which prints the reason to stderr and raises DeployAbort, and
    deploy_field_at_id turns that into rc 2."""
    from ff9mapkit import deployfield
    with pytest.raises(deployfield.DeployAbort):
        deployfield._abort("!! why it stopped")
    assert "!! why it stopped" in capsys.readouterr().err
    tree = ast.parse(_SRC)
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and n.func.attr == "exit"], "the package deploy must not sys.exit"


def _dp_write_calls(node):
    """Every ``atomic_write_text(...)`` under ``node`` whose first arg is ``<x>.dictionary_patch``."""
    return [n for n in ast.walk(node) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
            and n.func.id == "atomic_write_text" and n.args
            and isinstance(n.args[0], ast.Attribute) and n.args[0].attr == "dictionary_patch"]


@pytest.mark.parametrize("src", [_SRC, _BATTLE_SRC], ids=["deploy_field", "deploy_battle"])
def test_the_dictionary_rewrite_holds_the_sidecar_lock(src):
    """Lane C: 18+ sessions share ONE install, and two deploys into the same folder interleaving their
    DictionaryPatch read->merge->write windows silently drop each other's FieldScene/BattleScene lines --
    the null-.eb black-screen class, invisible to the foreign-drop guard because the clobber happens in the
    OTHER process's read-to-write window (atomic_write_text makes each rewrite all-or-nothing but
    serialises nothing). Pin: the read AND the write both sit INSIDE the one `with locked_sidecar(...)`
    block ON THE DICTIONARY PATCH (the splice files -- BattlePatch/TextPatch/ForkDonorPatch -- hold their
    own per-target locks, pinned in test_patchfile_locks.py), no rewrite exists outside it, and a
    FileLockTimeout aborts the deploy -- never proceeds unlocked. The lock itself is proven by
    test_fsutil's barrier concurrency test; this pins that the scripts actually SPEND it (a law in a
    docstring is a wish)."""
    tree = ast.parse(src)
    withs = [n for n in ast.walk(tree) if isinstance(n, ast.With)
             and any(isinstance(i.context_expr, ast.Call) and isinstance(i.context_expr.func, ast.Name)
                     and i.context_expr.func.id == "locked_sidecar" and i.context_expr.args
                     and isinstance(i.context_expr.args[0], ast.Attribute)
                     and i.context_expr.args[0].attr == "dictionary_patch" for i in n.items)]
    assert len(withs) == 1, "exactly one locked_sidecar block owns the DictionaryPatch rewrite"
    w = withs[0]
    reads = [n for n in ast.walk(w) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
             and n.func.attr == "read_text" and isinstance(n.func.value, ast.Attribute)
             and n.func.value.attr == "dictionary_patch"]
    assert reads, "the read must happen INSIDE the lock -- a read outside reopens the lost-update window"
    assert len(_dp_write_calls(w)) == 1, "the merged rewrite must happen INSIDE the lock"
    assert len(_dp_write_calls(tree)) == 1, "no DictionaryPatch rewrite may exist outside the locked block"
    handlers = [h for n in ast.walk(tree) if isinstance(n, ast.Try) and any(x is w for x in ast.walk(n))
                for h in n.handlers if isinstance(h.type, ast.Name) and h.type.id == "FileLockTimeout"]
    assert handlers, "a lock TIMEOUT on the DictionaryPatch rewrite must be caught by name (it is the one " \
                     "OSError that means 'another writer owns the file RIGHT NOW')..."
    assert any(_is_abort(c) for h in handlers for c in ast.walk(h)), \
        "...and abort the deploy loudly, never proceed unlocked"


def test_fresh_folder_bootstrap_is_create_exclusive():
    """The bootstrap used check-then-write ('' if missing): on a brand-new folder, the loser of that race
    could land the empty file OVER the winner's just-merged rewrite -- the same lost-line class as the
    unlocked merge, through a different door. O_CREAT|O_EXCL makes exactly one concurrent creator win."""
    assert "os.O_CREAT | os.O_EXCL" in _SRC
    assert _SRC.count("atomic_write_text(live.dictionary_patch") == 1   # only the locked merge writes it


def test_backup_and_revert_dirs_root_at_the_main_repo_not_the_checkout():
    """THE WORKTREE-PARKED-BACKUPS TRAP (project-ff9-worktree-parked-backups; it fired twice on
    2026-07-30 for other scripts): BK and OUT used to root at the checkout this script ran from, so a
    deploy from an agent worktree parked its pre-deploy backups AND its revert_deploy_<id>.py in an
    ephemeral tree -- the live install kept the deploy while its only undo evaporated, and the prelude
    of a redeploy from any OTHER tree found no prior revert to run. Both must derive from _MAIN
    (tools/repo_root.py: the common git dir's parent, falling back to this checkout without git)."""
    # the dirs are the SHIM's choice; the package spends exactly what it is handed (below)
    main_vals = _assignments("_MAIN", _SHIM_SRC)
    assert len(main_vals) == 1 and isinstance(main_vals[0], ast.Call), \
        "_MAIN must be bound exactly once, from a call"
    f = main_vals[0].func
    assert isinstance(f, ast.Name) and f.id == "main_repo_root", \
        "_MAIN must come from repo_root.main_repo_root"
    for name in ("BK", "OUT"):
        vals = _assignments(name, _SHIM_SRC)
        assert len(vals) == 1, f"{name} must be bound exactly once"
        assert any(isinstance(n, ast.Name) and n.id == "_MAIN" for n in ast.walk(vals[0])), \
            f"{name} must derive from _MAIN (the main repo), not this checkout"
    assert "backups_dir=BK, reverts_dir=OUT, kit=KIT" in _SHIM_SRC, "the shim hands its main-repo dirs over"
    # the OTHER root must NOT move with it: .ff9deploy.toml is the deliberately per-worktree deploy
    # pin (moving it to the main repo would un-isolate every session's mod folder), and the deploy
    # ledger + generated revert record which CHECKOUT acted -- that provenance is the running tree.
    assert '_REPO / ".ff9deploy.toml"' in _SHIM_SRC
    assert "checkout=_REPO" in _SHIM_SRC
    # ...and the package spends exactly what it is handed: the checkout reaches the ledger AND the revert
    assert "checkout=checkout" in _SRC and "repo=checkout" in _SRC and "kit=KIT" in _SRC


def test_message_file_line_is_carried_into_the_live_dictionary_patch():
    """THE BLACK-SCREEN REGRESSION (2026-07-18). `deploy_field` does not copy the built dist's
    DictionaryPatch -- it REBUILDS the live one from parts (mint lines, charname, status icons, the
    FieldScene line, location lines) and re-appends them. When `text_block` began defaulting to a CUSTOM
    (registered) mesID, the build emitted `MessageFile <block>` into the dist but the live merge had no
    branch for it, so the FieldScene line landed WITHOUT its registration. DataPatchers then failed
    `!FF9DBAll.MesDB.ContainsKey(mesID)` and SKIPPED the whole scene: the field never registered and
    black-screened in game, with nothing but "invalid message file ID" in Memoria.log.

    Pinned as source structure (not behaviour) for the same reason the sibling tests are: nothing else in
    the suite executes this script, and the failure is invisible until a real deploy plus a relaunch."""
    assert "message_file_lines" in _SRC, "deploy_field must read info['message_file_lines']"
    assert "dp += message_file_lines" in _SRC, "…and append them to the live DictionaryPatch"
    # ORDER MATTERS: DataPatchers reads the file top-down, so the registration must precede the FieldScene
    # line that depends on it passing the MesDB gate.
    assert _SRC.index("dp += message_file_lines") < _SRC.index('dp.append(info["dictionary"][0])')
    # and the revert must drop its OWN block (scoped by block, so a co-resident folder's line survives) --
    # that scoping now lives in ff9mapkit.reverttmpl.build_revert_script; assert on its rendered output.
    from ff9mapkit.reverttmpl import build_revert_script
    _rev = build_revert_script(game="g", kit="k", backup_dir="b", stamp="s", mod_folder="FF9CustomMap", fid=4003,
                               name="TESTROOM", fbg="FBG", text_block=1073, repo="r", mes_blocks=[1073])
    assert "_MES_BLOCKS" in _rev and "text_blocks=_MES_BLOCKS" in _rev


# ---- where a battle deploy LANDS must resolve in the same order as a field deploy --------------------
def _battle_resolver(repo):
    """``deploy_battle._mod_folder_default`` lifted out of the script (it parses argv at import time), bound
    to ``repo`` as its running-checkout root -- so the four env/pin combinations resolve WITHOUT touching a
    game install."""
    tree = ast.parse(_BATTLE_SHIM_SRC)
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_mod_folder_default")
    ns = {"REPO": repo, "os": os, "sys": sys, "tomllib": tomllib, "Path": pathlib.Path}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), "deploy_battle._mod_folder_default", "exec"), ns)
    return ns["_mod_folder_default"]


@pytest.mark.parametrize("pin, env, expect", [
    (None, None, None),                       # nobody named one: battle.deploy.folder_for looks into the game
    ("MF-pin", None, "MF-pin"),
    (None, "MF-env", "MF-env"),
    ("MF-pin", "MF-env", "MF-env"),           # env WINS: the documented order (deploy_field's, config's)
], ids=["neither", "pin", "env", "both"])
def test_deploy_battle_resolves_its_folder_in_the_documented_order(tmp_path, monkeypatch, pin, env, expect):
    """CLI flag > $FF9_MOD_FOLDER > .ff9deploy.toml -- deploy_field.py's comment and code,
    config.resolve_mod_folder's docstring, and deploy_battle's own ("Mirrors tools/deploy_field.py").
    deploy_battle read the PIN first, so with both set a field landed in the env folder and its
    BattleScene in the pinned one, silently -- and --trigger-field then repointed an encounter in one
    folder at a scene registered in another."""
    if pin:
        (tmp_path / ".ff9deploy.toml").write_text(f'mod_folder = "{pin}"\n', encoding="utf-8")
    if env:
        monkeypatch.setenv("FF9_MOD_FOLDER", env)
    else:
        monkeypatch.delenv("FF9_MOD_FOLDER", raising=False)
    assert _battle_resolver(tmp_path)() == expect


def test_deploy_battle_still_aborts_on_a_malformed_pin_even_with_the_env_set(tmp_path, monkeypatch, capsys):
    # the pin is READ before the env is consulted (deploy_field's _worktree_cfg runs unconditionally too):
    # a malformed pin is never silently stepped over, whatever else is set
    (tmp_path / ".ff9deploy.toml").write_text('mod_folder = = "x"\n', encoding="utf-8")
    monkeypatch.setenv("FF9_MOD_FOLDER", "MF-env")
    with pytest.raises(SystemExit) as ei:
        _battle_resolver(tmp_path)()
    assert ei.value.code == 2
    assert "refusing to guess a deploy target" in capsys.readouterr().err


def test_both_deploy_scripts_state_the_same_folder_order():
    # one expression each, spelled the same way, so the two cannot drift in opposite directions again
    # (after what somebody named, a room or a battle may be in the game already: both look there before FF9CustomMap)
    assert 'os.environ.get("FF9_MOD_FOLDER") or _cfg.get("mod_folder") or None' in _SHIM_SRC
    assert 'os.environ.get("FF9_MOD_FOLDER") or pinned or None' in _BATTLE_SHIM_SRC


# ---- the build's warnings must reach the human from EVERY deploy entry point ------------------------
def test_deploy_scripts_print_the_builds_warnings_before_touching_the_install():
    """build_mod returns ``"warnings"`` -- lint_logic's output, the placement warnings, and the "NPC has no
    model -> it will CLONE THE PLAYER model" class. deploy.py, cli.py's build verb and deploy_battle.py all
    print it; deploy_field.py -- the dev loop's mandated script -- computed it and threw it away (zero
    references). It prints them now, in deploy_battle's exact dialect, and BEFORE the prelude revert and
    every install-touching step, so an aborted deploy still surfaces them."""
    loop = 'for w in info["warnings"]:'
    assert loop in _SRC and 'print(f"warning: {w}")' in _SRC
    assert loop in _BATTLE_SRC and 'print(f"warning: {w}")' in _BATTLE_SRC
    assert _SRC.index(loop) < _SRC.index('revert_deploy_{FID}.py'), \
        "warnings must print before the prelude revert -- a deploy that aborts there must still show them"



def test_every_tool_side_patch_file_read_decodes_utf8_sig():
    """The deploy tools read the LIVE DictionaryPatch / BattlePatch / ForkDonorPatch and several of them
    WRITE BACK what they read (deploy_field's fork-donor merge, deploy_battle's rewrite). A plain-utf-8
    decode carries a Notepad BOM into a mid-file line -- where no BOM-aware reader ever strips it -- or
    hides line 1 from the kit's own guards. Same-line pin: a patch-file expression read with a bare
    ``encoding="utf-8")`` is refused; ``utf-8-sig`` is a strict superset for reading."""
    import re
    tools = pathlib.Path(__file__).resolve().parents[2] / "tools"
    patchy = re.compile(r"dictionary_patch|battle_patch|fork_donor_patch|ForkDonorPatch|DictionaryPatch\.txt|"
                        r"BattlePatch\.txt|\b_fd[plb]\b|\blive_dp\b|\bdist_dp\b")
    bad = []
    # + the two package deploys, which ARE tools/deploy_field.py's and tools/deploy_battle.py's bodies
    _pkg = pathlib.Path(__file__).resolve().parents[1] / "ff9mapkit"
    for f in sorted(tools.glob("*.py")) + [_pkg / "deployfield.py", _pkg / "battle" / "deploy.py"]:
        for i, ln in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if patchy.search(ln) and 'encoding="utf-8")' in ln and "read_text" in ln:
                bad.append(f"{f.name}:{i}: {ln.strip()[:100]}")
    assert not bad, "patch-file reads still decoding plain utf-8 (use utf-8-sig):\n  " + "\n  ".join(bad)


def test_a_motion_deploy_checks_the_live_fork_donor_rows_before_touching_anything():
    """[review: THE NOVEL-FIELD LAW where the engine decides it] The build sees only the toml's own donor; a live
    ForkDonorPatch row for the id (a campaign's fork left behind) would run the motion under that donor's
    null-actor hotfixes. The guard is gated on motion, runs AFTER the prelude revert (which drops this id's own old
    row) and BEFORE the folder lock (nothing live touched), and exits."""
    tree = ast.parse(_SRC)
    guard = _first_call_line(tree, lambda n: isinstance(n.func, ast.Name) and n.func.id == "fork_donor_rows_for")
    run_ln = _first_call_line(tree, lambda n: isinstance(n.func, ast.Attribute) and n.func.attr == "run"
                              and isinstance(n.func.value, ast.Name) and n.func.value.id == "subprocess")
    lock_ln = _first_call_line(tree, lambda n: isinstance(n.func, ast.Name) and n.func.id == "locked_mod_folder")
    assert run_ln < guard < lock_ln
    ifs = [n for n in ast.walk(tree) if isinstance(n, ast.If) and n.lineno < guard <= max(
        getattr(s, "end_lineno", s.lineno) for s in n.body) and "any_motion" in ast.unparse(n.test)]
    assert ifs, "the fork-donor guard must be gated on motion.any_motion"
    body = ast.unparse(ifs[0])
    assert "_abort(" in body, "the guard stops the deploy (the temp build dir is released by the caller's stack)"


def _writes_into_bk(call):
    """A call that hands a ``BK / ...`` path to anything -- i.e. writes a pre-deploy backup."""
    return any(isinstance(a, ast.BinOp) and isinstance(a.op, ast.Div) and isinstance(a.left, ast.Name)
               and a.left.id == "BK" for a in call.args)


def test_backups_claim_a_unique_stamp_and_never_overwrite():
    """THE HALF-REVERT (story-trace rung 3, six forks): STAMP was a one-second strftime, so two deploys in one
    second shared every backup name, the later one's snapshots REPLACED the earlier's (by then holding the
    earlier id's own FieldScene line + ForkDonorPatch row), and the earlier id's revert deleted its .eb but
    restored its registration -- the null-.eb black screen. Pin both layers of the fix:
      * STAMP is bound ONCE, from deploybackup.claim_stamp, which claims it by writing the DictionaryPatch
        snapshot create-exclusive -- the unconditional first backup, under the very name the revert reads;
      * every other write into BK goes through _backup (create-exclusive), none through shutil.copyfile, and
        all of them come after the claim."""
    tree = ast.parse(_SRC)
    assert 'strftime("%Y%m%d-%H%M%S")' not in _SRC, "the one-second backup stamp is back"
    vals = _assignments("STAMP")
    assert len(vals) == 1, "STAMP must be bound exactly once"
    claim = vals[0]
    assert isinstance(claim, ast.Call) and isinstance(claim.func, ast.Attribute) and claim.func.attr == "claim_stamp"
    assert [ast.unparse(a) for a in claim.args[:2]] == ["BK", "live.dictionary_patch"]
    label = claim.args[2].value
    from ff9mapkit.deploybackup import backup_name
    from ff9mapkit.reverttmpl import build_revert_script
    rev = build_revert_script(game="g", kit="k", backup_dir="b", stamp="S", mod_folder="M", fid=4003, name="T", fbg="F",
                              text_block=4003, repo="r")
    assert f'BK/f"{backup_name(label, "{STAMP}")}"' in rev, "the claimed snapshot must be the one the revert reads"
    writes = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and _writes_into_bk(n)]
    assert writes, "no backup writes found -- the check below would pass vacuously"
    stray = [ast.unparse(n) for n in writes if not (isinstance(n.func, ast.Name) and n.func.id == "_backup")]
    assert not stray, f"a backup write bypasses the create-exclusive _backup: {stray}"
    assert claim.lineno < min(n.lineno for n in writes), "the stamp must be claimed before any other backup"


def test_the_deploys_backup_refuses_to_overwrite_and_aborts_the_deploy(tmp_path, capsys):
    """Run the deploy's OWN ``_backup`` against a tmp dir: a second write to the same name must abort the deploy
    (DeployAbort -> rc 2), loudly, and leave the first snapshot intact."""
    from ff9mapkit.deployfield import DeployAbort, _backup
    src, dst = tmp_path / "ForkDonorPatch.txt", tmp_path / "ForkDonorPatch.txt.preDEPLOY.S"
    src.write_text("30831 351\n", encoding="utf-8")
    _backup(src, dst, 30832)
    src.write_text("30831 351\n30832 312\n", encoding="utf-8")
    with pytest.raises(DeployAbort):
        _backup(src, dst, 30832)
    assert dst.read_text(encoding="utf-8") == "30831 351\n", "the earlier snapshot was overwritten"
    err = capsys.readouterr().err
    assert "refusing to overwrite" in err and "30832" in err


def test_a_photo_deploy_is_gated_by_the_same_fork_donor_guard():
    """[photo] is novel-only too: a live ForkDonorPatch row would size its pan box from the donor. The guard's
    condition names photo as well as motion, so dropping either half is caught."""
    tree = ast.parse(_SRC)
    guard = _first_call_line(tree, lambda n: isinstance(n.func, ast.Name) and n.func.id == "fork_donor_rows_for")
    ifs = [n for n in ast.walk(tree) if isinstance(n, ast.If) and n.lineno < guard <= max(
        getattr(s, "end_lineno", s.lineno) for s in n.body) and "any_motion" in ast.unparse(n.test)]
    assert ifs and "any_photo" in ast.unparse(ifs[0].test)


def _kit_resolution(src):
    """The generated revert's kit-resolution lines, up to and including its ``sys.path.insert``."""
    lines = src.splitlines()
    end = next(i for i, ln in enumerate(lines) if ln.startswith("sys.path.insert("))
    return "\n".join(ln for ln in lines[:end + 1] if not ln.startswith("#!"))


def test_a_revert_whose_worktree_is_gone_imports_the_kit_beside_the_backups(tmp_path, monkeypatch):
    """A revert pins the kit of the checkout that deployed it, and worktrees are removed. The 2026-10-25
    bench revert pinned one that no longer existed: it died at ``import ff9mapkit`` before touching anything,
    and the next deploy of that slot was refused as "possibly half-reverted". The backups root at the MAIN
    repo, so the kit beside them is the fallback -- and a pinned kit that still exists must still win."""
    from ff9mapkit.reverttmpl import build_revert_script
    main = tmp_path / "main"
    (main / "backups").mkdir(parents=True)
    (main / "ff9mapkit" / "ff9mapkit").mkdir(parents=True)
    live = tmp_path / "wt" / "ff9mapkit"
    (live / "ff9mapkit").mkdir(parents=True)
    gone = tmp_path / "removed-worktree" / "ff9mapkit"

    def first_path(kit):
        src = build_revert_script(game="g", kit=kit, backup_dir=main / "backups", stamp="s", mod_folder="M", fid=4003,
                                  name="T", fbg="F", text_block=4003, repo="r")
        compile(src, "<revert>", "exec")
        monkeypatch.setattr(sys, "path", list(sys.path))
        exec(_kit_resolution(src), {})  # noqa: S102 -- our own generated kit-resolution lines, nothing else
        return pathlib.Path(sys.path[0])

    assert first_path(gone) == main / "ff9mapkit", "a removed worktree's pin must fall back to the main repo's kit"
    assert first_path(live) == live, "a pinned kit that still exists must still be the one imported"


def test_the_prelude_revert_is_handed_this_kit_as_a_fallback():
    """The older revert scripts on disk carry the bare pin, so the deploy that runs one as its prelude puts
    its OWN kit on PYTHONPATH: behind the script's ``sys.path.insert(0, ...)``, never ahead of it."""
    tree = ast.parse(_SRC)
    (run,) = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
              and n.func.attr == "run" and isinstance(n.func.value, ast.Name) and n.func.value.id == "subprocess"]
    env = {k.arg: k.value for k in run.keywords}.get("env")
    assert isinstance(env, ast.Name), "the prelude must run with an explicit env"
    writes = [n for n in ast.walk(tree) if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Subscript)
              and isinstance(n.targets[0].value, ast.Name) and n.targets[0].value.id == env.id
              and isinstance(n.targets[0].slice, ast.Constant) and n.targets[0].slice.value == "PYTHONPATH"]
    assert len(writes) == 1 and any(isinstance(n, ast.Name) and n.id == "KIT" for n in ast.walk(writes[0].value)), \
        "the prelude's PYTHONPATH must carry this deploy's own KIT"


def test_custom_preset_learn_files_use_the_kit_band_not_a_literal():
    """The regression: the learn-file copy filter read ``20 <= int(stem) <= 23`` -- the old 4-character preset
    band, copied as a literal. When the kit widened [[playable]] to ids 12-63 (presets 20-71) the build wrote
    Abilities/34.csv, 48.csv, 71.csv and the deploy silently dropped them, so those characters lost AP gating and
    knew every spell in their pools. The filter must read the band from ``characterdelta``."""
    assert "20 <= int(_f.stem) <= 23" not in _SRC
    assert "_PRESET_CUSTOM_MIN <= int(_f.stem) <= _cdband._PRESET_CUSTOM_MAX" in _SRC
    assert "from .battle import characterdelta as _cdband" in _SRC


def test_item_equip_patch_ships_with_the_item_deltas():
    """``[[playable]]`` equipment rides Data/Items/ItemEquipPatch.txt: it must be in the reversible copy list
    and flagged as a launch-time file (relaunch to apply)."""
    assert '(tl.item_equip_patch_txt, live.item_equip_patch_txt, "ItemEquipPatch")' in _SRC
    startup = _assignments("_STARTUP_CSVS")
    assert startup and any(isinstance(e, ast.Constant) and e.value == "ItemEquipPatch" for e in startup[0].elts)


def test_rename_screen_files_ship_and_revert():
    """``[[playable]]`` rename screen: the profile lines ride LocalizationPatch.txt (a launch-time file in the
    reversible copy list) and each background ``name<id>`` is copied with its own backup, joining csv_reverts."""
    assert '(tl.localization_patch_txt, live.localization_patch_txt, "LocalizationPatch")' in _SRC
    startup = _assignments("_STARTUP_CSVS")
    assert startup and any(isinstance(e, ast.Constant) and e.value == "LocalizationPatch" for e in startup[0].elts)
    assert "_rn_dir = tl.rename_screen_dir" in _SRC
    assert "csv_reverts.append((_f.name, str(_live_f), _had))" in _SRC


def test_bench_flags_ship_with_the_item_deltas():
    """``[[playable]] available_when`` rides Data/Characters/BenchFlags.txt (custom engine patch s172): reversible
    copy, and a launch-time file (relaunch to apply)."""
    assert '(tl.bench_flags_txt, live.bench_flags_txt, "BenchFlags")' in _SRC
    startup = _assignments("_STARTUP_CSVS")
    assert startup and any(isinstance(e, ast.Constant) and e.value == "BenchFlags" for e in startup[0].elts)
