"""Deploy a test copy of the Stormroc's fight, or put the real one back.

    py studies/aerie-campaign/checks/_fight_copy.py harmless   # she cannot hurt anyone (look_arena.py)
    py studies/aerie-campaign/checks/_fight_copy.py weak       # and falls in two blows (play_s09.py with HG_WEAK=1)
    py studies/aerie-campaign/checks/_fight_copy.py real       # HG_STORMROC/battle.toml as committed

Rewrites out/stormroc_battle/project/battle.toml from the committed file and runs tools/deploy_battle.py on it."""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SRC = HERE.parent / "HG_STORMROC" / "battle.toml"
DST = HERE.parent / "out" / "stormroc_battle" / "project" / "battle.toml"
HARMLESS = (("speed = 24", "speed = 1"), ("strength = 13", "strength = 1"), ("magic = 13", "magic = 1"),
            ("power = 32", "power = 1"), ("power = 42", "power = 1"))
WEAK = HARMLESS + (("hp = 8500", "hp = 60"), ("level = 24", "level = 1"))

kind = sys.argv[1] if len(sys.argv) > 1 else ""
if kind not in ("harmless", "weak", "real"):
    raise SystemExit(__doc__)
s = SRC.read_text(encoding="utf-8")
for a, b in {"harmless": HARMLESS, "weak": WEAK, "real": ()}[kind]:
    assert a in s, a
    s = s.replace(a, b)
DST.write_text(s, encoding="utf-8", newline="\n")
r = subprocess.run([sys.executable, str(ROOT / "tools" / "deploy_battle.py"), str(DST)], text=True, capture_output=True)
print(kind + ":", next((ln for ln in (r.stdout + r.stderr).splitlines() if "deployed" in ln or "rror" in ln), "?"))
raise SystemExit(r.returncode)
