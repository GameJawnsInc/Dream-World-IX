"""Write the s179 delta of the shared clone (vs the s178 snapshot) as one byte-exact patch.

Run from anywhere: py studies/field-coop/s179/wip_patch.py
The diff runs OUTSIDE any git repo (cwd = the snapshot's parent), because inside one git applies the
repo's .gitattributes/autocrlf and rewrites every CRLF line. The patch is checked to reverse-apply.
"""
import pathlib, subprocess, sys

SNAP = pathlib.Path(r"C:\Users\skaki\AppData\Local\Temp\claude\s\464703617190\scratchpad\s178base")
LIVE = pathlib.Path(r"C:\gd\FFIX\Memoria\Assembly-CSharp")
OUT = pathlib.Path(__file__).resolve().parent / "wip" / "s179-wip.patch"
FILES = ["Global/AbilityUI.cs", "Memoria/Harness/HarnessAgent.cs", "Memoria/Netsync/NetSyncClient.cs",
         "Memoria/Netsync/NetSyncDiorama.cs", "Memoria/Netsync/NetSyncGuestMenu.cs", "Memoria/Netsync/NetSyncRelay.cs",
         "Memoria/Netsync/NetSyncSocket.cs", "Memoria/Netsync/NetSyncState.cs"]

chunks = []
for f in FILES:
    r = subprocess.run(["git", "-c", "core.autocrlf=false", "diff", "--no-index", "--no-color",
                        str(SNAP / f), str(LIVE / f)], cwd=SNAP.parent, capture_output=True)
    if r.returncode not in (0, 1):
        sys.exit(r.stderr.decode(errors="replace"))
    out = []
    for ln in r.stdout.split(b"\n"):
        p = b"Assembly-CSharp/" + f.encode()
        if ln.startswith(b"diff --git"): ln = b"diff --git a/" + p + b" b/" + p
        elif ln.startswith(b"--- "): ln = b"--- a/" + p
        elif ln.startswith(b"+++ "): ln = b"+++ b/" + p
        out.append(ln)
    chunks.append(b"\n".join(out))
OUT.parent.mkdir(exist_ok=True)
OUT.write_bytes(b"".join(chunks))
chk = subprocess.run(["git", "-c", "core.autocrlf=false", "apply", "--check", "-R", str(OUT)],
                     cwd=LIVE.parent, capture_output=True)
print(f"{OUT}: {OUT.stat().st_size} bytes; reverse-apply {'OK' if chk.returncode == 0 else 'FAILED ' + chk.stderr.decode()}")
sys.exit(chk.returncode)
