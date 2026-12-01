"""TIER W / CHANNEL D -- cast the two staged bench rows through the in-game harness, and keep the evidence.

The two casts `PLAN.md` staged for the owner on bench 30301 (rows 206 "Stock Leviathan" = ef179 and 207
"Stock Fenrir" = ef226, both on Steiniv's Rune) are mechanism questions, and the harness can take a turn
(`Session.act`, by name). So this casts them: one battle per summon, a frame captured from inside the engine
several times a second from the commit to the end of the cast, and the SFX probe's log copied out after each
cast and again at the end -- BEFORE the game closes, because the probe truncates its log on the next launch's
first write (`SfxMeshProbe.Writer`, FileMode.Create).

    py tools/play.py studies/custom-summons/tier-w/channel_d_cast.py --label channel-d-casts

It deploys nothing and edits nothing: the bench rows and the two repainted containers are already in the
install (`screen_gates.py` C8 pins them).  It refuses to cast when either container is not the staged one.

What it leaves in the run folder (`.harness-runs/<stamp>-channel-d-casts/`):
  shots/<label>-NNN.png            the frames, in order
  <label>.shots.json               each frame's wall time, engine frame and UI state
  sfxmeshprobe.after-<label>.log   the probe log as it stood when that cast's capture ended
  sfxmeshprobe.log                 the probe log at the end of the run

The verdict is not judged here.  `channel_d_verdict.py` reads the probe log (which page, depth and CLUT each
draw read, per frame) and the frames are read by eye against the offline pre-run sheets.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import time
from pathlib import Path

FIELD = 30301
#: The bench's own encounter scene (rung8.field.toml `[encounter] scene`).
SCENE = 67

#: (label, ability name, effect id, the sha-256 `screen_gates.py` C8 pins the staged container to)
CASTS = (
    ("leviathan", "Stock Leviathan", 179, "8db2eefe"),
    ("fenrir", "Stock Fenrir", 226, "467c370d"),
)

#: Seconds between frames.  A capture is a round trip plus a ReadPixels, so this is a floor, not a rate.
SHOT_GAP_S = 0.12
#: The longest a capture runs.  Leviathan's full cut is 555 headless frames (~19 s at 30 a second).
CAPTURE_CAP_S = 70.0
MAX_SHOTS = 320


def _container(g, effect: int) -> Path:
    return Path(g.game_path) / "FF9CustomMap" / "FF9_Data" / "SpecialEffects" / f"ef{effect:03d}"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _copy_probe_log(g, name: str) -> Path | None:
    """Copy the probe's log into the run folder.  The game holds it open for writing and shares reads."""
    src = Path(g.game_path) / "sfxmeshprobe.log"
    if not src.exists():
        return None
    dst = Path(g.run_dir) / name
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    return dst


def _effect_rows(log: Path, effect: int, kind: str = "MESH") -> int:
    """How many MESH rows the log holds for one effect -- the probe's own record that the cast drew.
    (``kind="PRIM"`` for an effect its sequence plays PRE-RECORDED: that path logs no mesh row.)"""
    want = f"{kind},{effect},"
    n = 0
    with open(log, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.startswith(want):
                n += 1
    return n


def _caster_slot(g, ability: str, *, timeout: float = 120.0) -> int:
    """Answer prompts until the slot that owns ``ability`` is asked; everyone else defends."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        slot = g.wait_turn(timeout=max(5.0, deadline - time.time()))
        menu = g.menus(slot)
        names = [a.get("name") for a in menu.get("abilities", [])]
        if ability in names:
            return slot
        print(f"[cast] slot {slot} does not have {ability!r} (it has {names}); it defends")
        g.act("Defend", slot=slot)
    raise RuntimeError(f"nobody who was asked for a command has {ability!r}")


def _cast(g, label: str, ability: str, effect: int, *, shot_gap: float = SHOT_GAP_S,
          max_shots: int = MAX_SHOTS, played: str = "MESH") -> dict:
    """One battle, one cast of ``ability``: frames ``shot_gap`` seconds apart from the commit to the end of the
    battle (or the caster's next prompt), the probe log copied out, the battle played out.  Shared with
    `cast_battery.py`, which wants a sparse visual record rather than a dense one."""
    g.start_battle(SCENE)
    g.shot(f"{label}-battle-up")
    roster = [(u.get("name"), u.get("hp"), u.get("mp"), bool(u.get("player"))) for u in g.state.units()]
    print(f"[cast] {label}: roster {roster}")

    slot = _caster_slot(g, ability)
    ab = g.state.ability(ability)
    g.check(ab is not None and ab.get("enabled", True), f"{ability!r} is castable from slot {slot}", f"{ab!r}")
    rec = g.act(ability, slot=slot)
    print(f"[cast] {label}: committed {rec}")
    epoch = g.state.battle_epoch

    shots: list[dict] = []
    t0 = time.time()
    ended = "cap"
    while time.time() - t0 < CAPTURE_CAP_S and len(shots) < max_shots:
        st = g.state
        if st.battle_epoch == epoch and (st.battle_result != 0 or not st.in_battle):
            ended = f"battle over ({st.battle_result_name})"
            break
        if st.turn_slot == slot and time.time() - t0 > 4.0:
            ended = "the caster is asked again"
            break
        if st.turn_slot >= 0 and st.turn_slot != slot:
            # someone else became ready before the cast took the floor: they defend, the capture goes on
            try:
                g.act("Defend", slot=st.turn_slot)
            except Exception as err:                       # the prompt can close under us; not this cast's business
                print(f"[cast] {label}: a defend did not land ({str(err)[:120]})")
        name = f"{label}-{len(shots):03d}"
        try:
            path = g.shot(name)
        except Exception as err:
            print(f"[cast] {label}: frame {name} not captured ({str(err)[:120]})")
            time.sleep(shot_gap)
            continue
        st = g.state
        shots.append({"name": path.name, "t": round(time.time() - t0, 3), "frame": st.frame, "ui": st.ui_state,
                      "turn": st.turn_slot, "result": st.battle_result})
        time.sleep(shot_gap)
    seconds = round(time.time() - t0, 2)
    print(f"[cast] {label}: {len(shots)} frames over {seconds} s; capture ended: {ended}")
    (Path(g.run_dir) / f"{label}.shots.json").write_text(
        json.dumps({"label": label, "ability": ability, "effect": effect, "ended": ended, "seconds": seconds,
                    "shots": shots}, indent=1), encoding="utf-8")

    log = _copy_probe_log(g, f"sfxmeshprobe.after-{label}.log")
    rows = _effect_rows(log, effect, played) if log else 0
    g.check(rows > 0, f"the probe logged ef{effect:03d}'s draws -- the cast played",
            f"{rows} {played} rows for effect {effect} in {log.name if log else 'no log at all'}")

    # play the battle out, so the next cast starts from a field
    st = g.state
    if st.in_battle and st.battle_result == 0:
        try:
            g.fight(timeout=240.0, finish=False)
        except Exception as err:
            print(f"[cast] {label}: the fight did not reach a result ({str(err)[:160]})")
    where = g.leave_battle()
    print(f"[cast] {label}: after the battle ui_state={where} field={g.state.field_id}")
    return {"label": label, "shots": len(shots), "seconds": seconds, "ended": ended, "mesh_rows": rows}


def run(g, field: int = FIELD):
    g.note("channel D: the two staged casts, through the harness")
    for _label, _ability, effect, pin in CASTS:
        path = _container(g, effect)
        have = _sha(path) if path.exists() else "absent"
        g.check(have.startswith(pin), f"ef{effect:03d} in the install is the staged container",
                f"sha {have[:12]}, staged {pin}")
        if not have.startswith(pin):
            raise RuntimeError(f"ef{effect:03d} is not the staged container ({have[:12]}); nothing was cast")

    g.newgame()
    g.warp(field)
    g.wait_frames(90)

    done = []
    for label, ability, effect, _pin in CASTS:
        g.wait_for(lambda s: s.ui_state == "FieldHUD", timeout=90.0, what="the field HUD, to start a battle from")
        g.wait_frames(45)
        done.append(_cast(g, label, ability, effect))

    log = _copy_probe_log(g, "sfxmeshprobe.log")
    g.check(log is not None, "the probe log is archived in the run folder before the game closes",
            str(log) if log else "no sfxmeshprobe.log in the game root")
    print(f"[cast] done: {done}")
