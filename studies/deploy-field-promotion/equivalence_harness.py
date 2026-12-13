"""Byte-equivalence harness: OLD tools/deploy_field.py (git HEAD) vs the NEW shim over ff9mapkit.deployfield.

Each side gets its own fake repo (tools/ + a junction to the worktree kit, so backups/ + scroll_out land in the
fake repo -- git cannot answer there, so main_repo_root falls back to it) and its own fake game (a minimal
Memoria.ini + a COPY of StreamingAssets/Data; no junction into the real install), seeded with foreign content.
The same deploy sequence runs on both sides; the trees are then compared, then every revert runs and the trees
are compared again.

usage: py harness.py <worktree> <out_dir>
"""
import difflib, hashlib, os, re, shutil, subprocess, sys
from pathlib import Path

WT = Path(sys.argv[1]).resolve()
S = Path(sys.argv[2]).resolve()
REAL_GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX")
FOLDER = "FF9CustomMap-eq"
sys.path.insert(0, str(WT / "ff9mapkit"))


def sh(*a, **k):
    return subprocess.run(list(a), check=True, **k)


def make_repo(side, script_text):
    r = S / f"{side}repo"
    (r / "tools").mkdir(parents=True)
    (r / "tools" / "deploy_field.py").write_text(script_text, encoding="utf-8", newline="\n")
    shutil.copyfile(WT / "tools" / "repo_root.py", r / "tools" / "repo_root.py")
    sh("cmd", "/c", "mklink", "/J", str(r / "ff9mapkit"), str(WT / "ff9mapkit"), stdout=subprocess.DEVNULL)
    return r


def make_game(side):
    from ff9mapkit.battle import battlepatch as BP
    from ff9mapkit.content import itemtext as IT
    g = S / f"game_{side}"
    (g / "StreamingAssets").mkdir(parents=True)
    shutil.copytree(REAL_GAME / "StreamingAssets" / "Data", g / "StreamingAssets" / "Data")
    (g / "Memoria.ini").write_text(f'[Mod]\nFolderNames = "{FOLDER}"\nPriorities = "{FOLDER}"\n', encoding="utf-8")
    m = g / FOLDER
    m.mkdir()
    (m / "ModDescription.xml").write_text("<Mod><Name>eq</Name></Mod>\n", encoding="utf-8")
    (m / "DictionaryPatch.txt").write_text("FieldScene 30999 11 10 FOREIGN 30999\n3DModel 6001 GEO_FOREIGN\n",
                                          encoding="utf-8")
    (m / "BattlePatch.txt").write_text(BP.merge_battle_patch("", ["Battle: 30055", "BackAttack 1"], 30998),
                                       encoding="utf-8")
    tp = IT.merge_text_patch("", [">DATABASE", "foreign line"], 30998)
    (m / "TextPatch.txt").write_text(tp, encoding="utf-8")
    (m / "ForkDonorPatch.txt").write_text("# ff9mapkit fork-fidelity: <forkId> <donorRealId>\n30997 100\n",
                                          encoding="utf-8")
    return g


def snapshot(root):
    out = {}
    for p in sorted(Path(root).rglob("*")):
        if p.is_file() and not p.name.endswith((".lock", ".ff9lock")):
            out[p.relative_to(root).as_posix()] = p.read_bytes()
    return out


def norm(b, side):
    """Normalise a text blob: the per-side repo/game paths and the claimed STAMPs."""
    try:
        t = b.decode("utf-8")
    except UnicodeDecodeError:
        return b
    for s in (str(S / f"{side}repo"), str(S / f"game_{side}")):
        t = t.replace(s, "<" + ("REPO" if "repo" in s[-8:] else "GAME") + ">")
        t = t.replace(s.replace("\\", "\\\\"), "<" + ("REPO" if "repo" in s[-8:] else "GAME") + ">")
    t = re.sub(r"\d{8}-\d{6}(?:-\d{6})?(?:-\d+)?", "<STAMP>", t)
    t = re.sub(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?", "<TIME>", t)
    return t.encode("utf-8")


def compare(label, a, b, side_a="old", side_b="new"):
    ka = {re.sub(r"\d{8}-\d{6}(?:-\d{6})?(?:-\d+)?", "<STAMP>", k): v for k, v in a.items()}
    kb = {re.sub(r"\d{8}-\d{6}(?:-\d{6})?(?:-\d+)?", "<STAMP>", k): v for k, v in b.items()}
    bad = []
    for k in sorted(set(ka) | set(kb)):
        if k not in ka or k not in kb:
            bad.append(f"  only in {'new' if k not in ka else 'old'}: {k}")
            continue
        va, vb = norm(ka[k], side_a), norm(kb[k], side_b)
        if va != vb:
            d = "".join(difflib.unified_diff(va.decode("utf-8", "replace").splitlines(True),
                                             vb.decode("utf-8", "replace").splitlines(True), k, k, n=1))
            bad.append(f"  DIFFERS: {k}\n{d[:3000]}")
    print(f"[{label}] {len(ka)} vs {len(kb)} files -> {'IDENTICAL' if not bad else f'{len(bad)} difference(s)'}")
    for x in bad:
        print(x)
    return not bad


def run(side, repo, game, *args):
    env = dict(os.environ, FF9_GAME_PATH=str(game))
    env.pop("FF9_MOD_FOLDER", None)
    p = subprocess.run([sys.executable, str(repo / "tools" / "deploy_field.py"), *args, "--mod-folder", FOLDER],
                       env=env, capture_output=True, text=True, cwd=str(S))
    return p.returncode, norm(p.stdout.encode(), side).decode(), norm(p.stderr.encode(), side).decode()


def run_revert(side, repo, game, fid):
    env = dict(os.environ, FF9_GAME_PATH=str(game))
    p = subprocess.run([sys.executable, str(repo / "tools" / "scroll_out" / f"revert_deploy_{fid}.py")],
                       env=env, capture_output=True, text=True, cwd=str(S))
    return p.returncode, norm(p.stdout.encode(), side).decode(), norm(p.stderr.encode(), side).decode()


def main():
    if S.exists():
        raise SystemExit(f"{S} exists -- use a fresh out dir")
    S.mkdir(parents=True)
    old_src = subprocess.run(["git", "-C", str(WT), "show", "HEAD:tools/deploy_field.py"], capture_output=True,
                             text=True, check=True, encoding="utf-8").stdout
    # the SAME old script with only its band check bypassed -- the reference for the in-place case it refused
    old_inplace_src = old_src.replace('    _pack.check_custom_id(FID, what="deploy slot id")',
                                      '    pass  # band check bypassed (harness)')
    assert old_inplace_src != old_src
    new_src = (WT / "tools" / "deploy_field.py").read_text(encoding="utf-8")
    repos = {"old": make_repo("old", old_src), "new": make_repo("new", new_src),
             "oldip": make_repo("oldip", old_inplace_src)}
    games = {k: make_game(k) for k in repos}
    seed = snapshot(games["new"])

    fields = S / "fields"
    fields.mkdir()
    items = (WT / "ff9mapkit" / "examples" / "items-equipment" / "items_equipment.field.toml").read_text(encoding="utf-8")
    (fields / "itemsbp.field.toml").write_text(
        items + "\n[[battle_patch]]\nscene = 30055\nback_attack = true\n", encoding="utf-8")
    fork_src = Path(r"C:\gd\Dream-World-IX\.harness-runs\story-trace-archive\scratchpad\forks\F0\T0_DL_INN")
    shutil.copytree(fork_src, fields / "T0_DL_INN")
    fork = fields / "T0_DL_INN" / "T0_DL_INN.field.toml"
    from ff9mapkit._fieldtext import EVENT_ID_TO_MES
    tb351 = EVENT_ID_TO_MES.get(351, 47)

    seq = [
        ("items+battle_patch @30990", [str(fields / "itemsbp.field.toml"), "--id", "30990"]),
        ("items+battle_patch @30990 again (prelude revert)", [str(fields / "itemsbp.field.toml"), "--id", "30990"]),
        ("fork @30992 (ForkDonorPatch merge)", [str(fork), "--id", "30992"]),
        ("fork @30992 again, own name", [str(fork), "--id", "30992", "--name", "T0_DL_INN"]),
        ("in place @351", [str(fork), "--id", "351", "--name", "T0_DL_INN", "--text-block", str(tb351)]),
    ]
    ok = True
    for label, args in seq:
        res = {}
        for side in ("old", "new", "oldip"):
            res[side] = run(side, repos[side], games[side], *args)
        print(f"\n### {label}")
        for side, (rc, out, err) in res.items():
            print(f"  {side}: rc={rc}")
        ref = "oldip" if "in place" in label else "old"
        if label.startswith("in place"):
            print("  old (band check on) stderr:", res["old"][2].strip()[:300])
        if res[ref][0] != res["new"][0] or res[ref][1] != res["new"][1] or res[ref][2] != res["new"][2]:
            ok = False
            print(f"  TRANSCRIPT DIFFERS ({ref} vs new):")
            for i, nm in ((1, "stdout"), (2, "stderr")):
                d = "".join(difflib.unified_diff(res[ref][i].splitlines(True), res["new"][i].splitlines(True),
                                                 f"{ref} {nm}", f"new {nm}", n=1))
                if d:
                    print(d[:4000])
        else:
            print(f"  transcript identical ({ref} vs new), {len(res['new'][1].splitlines())} stdout lines")
        if res["new"][0]:
            print("  new stderr:", res["new"][2][-2000:])
        for side in ("old", "oldip") if not label.startswith("in place") else ("oldip",):
            ok &= compare(f"{label}: game {side} vs new", snapshot(games[side]), snapshot(games["new"]), side, "new")
            ok &= compare(f"{label}: repo {side} vs new (backups + reverts)",
                          {k: v for k, v in snapshot(repos[side]).items() if not k.startswith(("ff9mapkit/", "tools/deploy_field.py"))},
                          {k: v for k, v in snapshot(repos["new"]).items() if not k.startswith(("ff9mapkit/", "tools/deploy_field.py"))},
                          side, "new")

    print("\n### reverts (newest first)")
    for fid in (351, 30992, 30990):
        for side in ("oldip", "new") + (("old",) if fid != 351 else ()):
            rc, out, err = run_revert(side, repos[side], games[side], fid)
            print(f"  revert {fid} {side}: rc={rc} {out.strip().splitlines()[-1] if out.strip() else ''} {err.strip()[-300:]}")
        for side in ("oldip",) + (("old",) if fid != 351 else ()):
            ok &= compare(f"after revert {fid}: game {side} vs new", snapshot(games[side]), snapshot(games["new"]),
                          side, "new")
    after = snapshot(games["new"])
    print("\n### new game after all reverts vs its seed (ledger + bootstrap leftovers expected)")
    compare("seed vs reverted", seed, after, "new", "new")
    print("\nRESULT:", "EQUIVALENT" if ok else "DIFFERENCES FOUND")


main()
