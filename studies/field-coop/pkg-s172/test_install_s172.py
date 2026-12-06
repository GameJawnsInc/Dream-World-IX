"""Exercise install-s172.ps1 / check-s172.ps1 against a FAKE old-base laptop install (never the real game folder).

  py studies/field-coop/pkg-s172/test_install_s172.py <built package folder> <empty scratch folder> [<s168 package folder>]

The package folder is one build_package_s172.py made (any --out-dir); the current scripts are copied into it first. It
builds <scratch>/fakegame from the package's own lists plus the s168 package's DLLs and mod folders, then proves:
install + check + restore is byte-exact (a stale old-base file and a stray world file left alone, a missing FF9Coop put
back as missing); a copy failing midway rolls everything back by itself; a restore that cannot finish says so and exits 1;
a damaged package refuses before touching anything. About 5 minutes (it hashes every file several times).
"""
import hashlib, os, shutil, stat, subprocess, sys
from pathlib import Path

PKG = Path(sys.argv[1])
S = Path(sys.argv[2])
OLD = Path(sys.argv[3]) if len(sys.argv) > 3 else Path.home() / "Desktop" / "FF9Coop-laptop-update-20261108-s168"
REPO_PKG = Path(__file__).resolve().parent
FAKE = S / "fakegame"
BK = S / "bk"
SAVES = S / "fakesaves"


def tree(root):
    out = {}
    for d, dirs, files in os.walk(root):
        for f in files:
            p = Path(d) / f
            out[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def ps(script, *args):
    env = dict(os.environ, FF9PKG_SAVES=str(SAVES))
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(PKG / script), *args],
                       capture_output=True, text=True, env=env)
    return r.returncode, r.stdout + r.stderr


def make_fake():
    for p in (FAKE, BK, SAVES):
        if p.exists():
            shutil.rmtree(p, onerror=lambda f, path, e: (os.chmod(path, stat.S_IWRITE), f(path)))
    (FAKE / "x64").mkdir(parents=True)
    (FAKE / "x64" / "FF9.exe").write_bytes(b"fake exe")
    # the old engine DLLs
    for arch in ("x64", "x86"):
        m = FAKE / arch / "FF9_Data" / "Managed"
        m.mkdir(parents=True, exist_ok=True)
        for f in (OLD / "dlls" / arch).iterdir():
            shutil.copy2(f, m / f.name)
    # some Memoria files "of the old base": every 5th present with other bytes, every 7th identical, the rest absent
    rels = [l.split(" *", 1)[1] for l in (PKG / "MEMORIA-MANIFEST.txt").read_text(encoding="utf-8").splitlines() if " *" in l]
    for i, rel in enumerate(rels):
        dst = FAKE / rel
        if "Assembly-CSharp.dll" in rel or "Memoria.Prime.dll" in rel or "UnityEngine.UI.dll" in rel:
            continue
        if i % 5 == 0:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(b"old base " + rel.encode())
        elif i % 7 == 0:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(PKG / "memoria" / rel, dst)
    (FAKE / "StreamingAssets" / "OnlyOldBase.txt").write_bytes(b"stale, the patcher leaves it")
    # the old mod folders (the s168 package's), a .lock, no FF9Coop
    for f in ("FF9CustomMap-world", "FF9CustomMap-schema", "FF9CustomMap-msgs"):
        shutil.copytree(OLD / f, FAKE / f)
    (FAKE / "FF9CustomMap-world" / "x.lock").write_bytes(b"")
    # a stray world-map file in another folder
    stray = FAKE / "FF9CustomMap" / "FF9_Data" / "WorldMap" / "stray.bytes"
    stray.parent.mkdir(parents=True)
    stray.write_bytes(b"stray")
    (FAKE / "Memoria.ini").write_bytes(b'[Mod]\r\nFolderNames = "FF9CustomMap", "FF9CustomMap-world", "MoguriMain", "FF9CustomMap-schema", "FF9CustomMap-msgs", "FF9Coop"\r\n')
    (SAVES / "Steam" / "EncryptedSavedData").mkdir(parents=True)
    (SAVES / "Steam" / "EncryptedSavedData" / "SavedData_ww.dat").write_bytes(b"save")


def last_backup():
    return sorted(BK.iterdir())[-1]


def main():
    # the package must carry the CURRENT scripts
    for s in ("install-s172.ps1", "check-s172.ps1"):
        (PKG / s).write_bytes((REPO_PKG / s).read_text(encoding="ascii").replace("\r\n", "\n").replace("\n", "\r\n").encode("ascii"))
    ok = True

    # 1. the happy path: install, check, restore, byte-exact
    make_fake()
    before = tree(FAKE)
    rc, out = ps("install-s172.ps1", "-Game", str(FAKE), "-BackupRoot", str(BK))
    print("== install rc", rc); print(out[-1500:])
    ok &= rc == 0 and "INSTALLED and checked." in out
    rc, out = ps("check-s172.ps1", "-Game", str(FAKE))
    print("== check rc", rc); print(out)
    differs = [l for l in out.splitlines() if l.startswith("DIFFERS")]
    ok &= rc == 1 and len(differs) == 1 and "FF9CustomMap: 1 world-map file" in differs[0]
    ok &= (FAKE / "StreamingAssets" / "OnlyOldBase.txt").exists()
    bk = last_backup()
    ok &= (bk / "saves" / "Steam" / "EncryptedSavedData" / "SavedData_ww.dat").exists() and (bk / "Memoria.ini").exists()
    rc, out = ps("install-s172.ps1", "-Game", str(FAKE), "-Restore", str(bk))
    print("== restore rc", rc); print(out[-600:])
    after = tree(FAKE)
    same = before == after
    print("restore byte-exact:", same)
    if not same:
        a, b = set(before), set(after)
        print(" only before:", sorted(a - b)[:5], " only after:", sorted(b - a)[:5],
              " differ:", [k for k in a & b if before[k] != after[k]][:5])
    ok &= rc == 0 and same and not (FAKE / "FF9Coop").exists() and "RESTORED:" in out and "Restoring " in out

    # 2. a copy fails midway (a read-only destination): it must put everything back by itself
    make_fake()
    rels = [l.split(" *", 1)[1] for l in (PKG / "MEMORIA-MANIFEST.txt").read_text(encoding="utf-8").splitlines() if " *" in l]
    victim = next(FAKE / r for i, r in enumerate(rels) if i % 5 == 0 and i > 600 and (FAKE / r).exists())
    os.chmod(victim, stat.S_IREAD)
    before = tree(FAKE)
    rc, out = ps("install-s172.ps1", "-Game", str(FAKE), "-BackupRoot", str(BK))
    print("== failing install rc", rc); print(out[-1200:])
    after = tree(FAKE)
    same = before == after
    print("rolled back byte-exact:", same)
    ok &= rc == 1 and "NOT INSTALLED: the machine is as it was." in out and "RESTORED:" in out and same

    # 2b. a restore that cannot complete must say so and exit 1 (a read-only file it must delete... is deletable with
    # -Force, so instead: a RESTORE-LIST naming a 'changed' file whose pre-image is missing from the backup)
    bad = S / "bk-broken"
    if bad.exists():
        shutil.rmtree(bad)
    bad.mkdir()
    (bad / "RESTORE-LIST.txt").write_text("changed *x64/nothere.dll\n", encoding="utf-8")
    (FAKE / "x64" / "nothere.dll").write_bytes(b"current")
    rc, out = ps("install-s172.ps1", "-Game", str(FAKE), "-Restore", str(bad))
    print("== broken restore rc", rc); print(out[-500:])
    ok &= rc == 1 and "RESTORE INCOMPLETE" in out and "RESTORED:" not in out
    (FAKE / "x64" / "nothere.dll").unlink()
    os.chmod(victim, stat.S_IWRITE)

    # 3. a damaged package refuses before changing anything
    make_fake()
    before = tree(FAKE)
    one = PKG / "mods" / "FF9Coop" / "ModDescription.xml"
    keep = one.read_bytes()
    one.write_bytes(keep + b" ")
    try:
        rc, out = ps("install-s172.ps1", "-Game", str(FAKE), "-BackupRoot", str(BK))
        rc2, out2 = ps("check-s172.ps1", "-Game", str(FAKE))
    finally:
        one.write_bytes(keep)
    print("== damaged package: install rc", rc, out.strip().splitlines()[-1]); print("   check rc", rc2, out2.strip().splitlines()[-1])
    ok &= rc == 1 and "package is damaged" in out and tree(FAKE) == before and rc2 == 1 and "package mods" in out2

    print("ALL TESTS PASS" if ok else "TESTS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
