"""Commander Eisenhild's fight (HG_EISENHILD, 31721), played in the game from the Shrine (31706).

    py studies/aerie-campaign/checks/play_eisenhild.py deploy harmless      # her own HP, but she can hurt nobody
    HG_KIND=harmless py tools/play.py studies/aerie-campaign/checks/play_eisenhild.py
    py studies/aerie-campaign/checks/play_eisenhild.py deploy weak          # and 60 HP to take off: the win
    HG_KIND=weak     py tools/play.py studies/aerie-campaign/checks/play_eisenhild.py
    py studies/aerie-campaign/checks/play_eisenhild.py deploy real          # HG_EISENHILD/battle.toml as committed
    HG_KIND=real     py tools/play.py studies/aerie-campaign/checks/play_eisenhild.py

real      one enemy, named, 24,000 HP at level 26; a New Game's Zidane falls to her, and that is a Game Over.
harmless  the opening is photographed; she takes MORE THAN TEN TURNS and the fight goes on (stock closed it on the tenth).
weak      attacked until 10,000 HP are left: the fight closes as a win with nobody hurt by it, AND THE SHRINE COMES BACK (the stock
          script sent the game to field 1225).
The harness starts the battle: no scene in the room starts it yet. Writes out/play_eisenhild-<kind>.json and -.png.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ROOM, SCENE = 31706, 31721
KIND = os.environ.get("HG_KIND", "real")
HARMLESS = (("level = 26", "level = 1"), ("strength = 13", "strength = 1"), ("magic = 13", "magic = 1"),
            ("power = 28", "power = 1"), ("power = 34", "power = 1"), ("power = 52", "power = 1"))
KINDS = {"real": (), "harmless": HARMLESS, "weak": HARMLESS + (("hp = 24000", "hp = 10060"),)}


def deploy(kind):
    s = (HERE.parent / "HG_EISENHILD" / "battle.toml").read_text(encoding="utf-8")
    for a, b in KINDS[kind]:
        assert a in s, a
        s = s.replace(a, b)
    dst = HERE.parent / "out" / "eisenhild_battle" / "project" / "battle.toml"
    dst.write_text(s, encoding="utf-8", newline="\n")
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "deploy_battle.py"), str(dst)], text=True, capture_output=True)
    print(kind + ":", next((ln for ln in (r.stdout + r.stderr).splitlines() if "deployed" in ln or "rror" in ln), "?"))
    return r.returncode


def foe(st):
    return next((u for u in (st.battle.get("units") or []) if not u.get("player")), None)


def run(g):
    from PIL import Image
    rep, shots = {"kind": KIND}, []

    def shoot(tag):
        shots.append(Path(str(g.shot(f"eis-{KIND}-{len(shots):02d}-{tag}"))))
    g.newgame()
    g.no_encounters(True)
    g.send(f"warp {ROOM} 0 -1")
    g.wait_for(lambda s: s.field_id == ROOM and s.ui_state == "FieldHUD", timeout=60.0, what="the Shrine")
    g.wait_frames(60)
    g.start_battle(SCENE)
    for _ in range(10):
        shoot("open")
        g.wait_frames(16)
    g.wait_for(lambda s: foe(s) is not None, timeout=30.0, what="her unit")
    f = foe(g.state)
    rep["foe"] = f
    want = {"real": (24000, 26), "harmless": (24000, 1), "weak": (10060, 1)}[KIND]
    g.check((f.get("hp_max"), f.get("level")) == want, f"she has {want[0]} HP at level {want[1]}", f"{f}")
    g.check(f.get("atb_max") == (60 - 24) * 160, "her gauge is speed 24's", f"{f.get('atb_max')}")      # the engine's (60 - speed) * 160
    g.check("Eisenhild" in str(f.get("name")), "she is called Eisenhild", f"{f.get('name')}")

    if KIND == "real":
        t0 = time.time()
        while time.time() - t0 < 90 and g.state.in_battle and "ameOver" not in str(g.state.ui_state):
            g.wait_frames(10)
        shoot("end")
        rep["end"] = {"ui": g.state.ui_state, "result": g.state.battle_result_name}
        g.check(str(g.state.ui_state) == "GameOver", "a New Game's Zidane loses to her, and it is a Game Over", f"{rep['end']}")
    elif KIND == "harmless":
        # a turn of hers starts when her gauge falls back; she is busy until she stands idle again
        turns, low, t0, busy = [], None, time.time(), None
        tape = []                                              # every look: time, frame, her gauge, her animation, what is announced
        while len(turns) < 14 and time.time() - t0 < 300 and g.state.in_battle:
            e, now = foe(g.state) or {}, time.time()
            idle = str(e.get("anim", "")).endswith("_000")
            tape.append([round(now - t0, 3), g.state.frame, e.get("atb"), e.get("atb_max"), str(e.get("anim"))[-3:], e.get("cmd_busy"),
                         bool(g.state.battle.get("message")), [u.get("hp") for u in g.state.battle.get("units") or [] if u.get("player")]])
            if busy is None and not idle:
                busy = {"start": now, "says": None}
                if len(turns) < 8:
                    shoot(f"turn{len(turns) + 1}")
            if busy is not None:
                busy["says"] = busy["says"] or g.state.battle.get("message")
                low = (low or now) if idle else None
                if low and now - low > 0.6:                    # (she stands idle for a moment inside a move, too)
                    turns.append({"seconds": round(low - busy["start"], 1), "says": busy["says"]})
                    busy, low = None, None
            g.wait_frames(2)
        rep["turns"], rep["tape"] = turns, tape
        g.check(len(turns) >= 14 and g.state.in_battle, "she takes more than ten turns and the fight goes on", f"{turns}")
        e = foe(g.state) or {}
        g.check(e.get("hp") == 24000, "her HP is untouched: nothing closed the fight", f"{e.get('hp')}")
    else:
        hp0 = None
        for _ in range(12):
            if not g.state.in_battle:
                break
            try:
                g.wait_turn(timeout=30.0)
            except Exception as ex:  # noqa: BLE001 -- the fight closed while we waited for a turn
                rep["last_wait"] = str(ex)[:200]
                break
            hp0 = [u.get("hp") for u in g.state.battle.get("units") or [] if u.get("player")]
            g.battle_act("Attack")
            for _i in range(5):
                shoot("blow")
                g.wait_frames(20)
                if not g.state.in_battle:
                    break
        g.wait_for(lambda s: not s.in_battle, timeout=60.0, what="the fight to close")
        rep["result"] = g.state.battle_result_name
        rep["party_hp_before_the_last_blow"] = hp0
        g.wait_for(lambda s: s.ui_state == "FieldHUD" and s.field_id not in (None, 0), timeout=60.0, what="a field after the fight")
        g.wait_frames(90)
        shoot("after")
        rep["after"] = {"field": g.state.field_id}
        g.check("victory" in str(rep["result"]), "the fight closes as a win at 10,000 HP left", f"{rep['result']}")
        g.check(g.state.field_id == ROOM, "the Shrine comes back, not Alexandria Castle", f"field {g.state.field_id}")
    ims = [Image.open(p).convert("RGB").resize((640, 360)) for p in shots]
    sheet = Image.new("RGB", (640 * 4, 360 * ((len(ims) + 3) // 4)))
    for i, im in enumerate(ims):
        sheet.paste(im, ((i % 4) * 640, (i // 4) * 360))
    out = HERE / "out"
    out.mkdir(parents=True, exist_ok=True)
    sheet.save(out / f"play_eisenhild-{KIND}.png")
    (out / f"play_eisenhild-{KIND}.json").write_text(json.dumps(rep, default=str), encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "deploy" or sys.argv[2] not in KINDS:
        raise SystemExit(__doc__)
    raise SystemExit(deploy(sys.argv[2]))
