"""What does each deployed FORK do when you warp into it? An A/B instrument, not a pass/fail test.

    py tools/play.py studies/memoria-rebase/fork_probe.py --instance C:\\gd\\ff9-inst\\host      # the current engine
    py studies/memoria-rebase/engine_root.py play --mods -- studies/memoria-rebase/fork_probe.py   # the rebased one
    py studies/memoria-rebase/fork_probe.py <run dir A> <run dir B>                              # compare the two

A fork runs its donor's real script, so on a debug warp it may hand over control, hold a scene, or do something stock
does at scenario zero: none of that is right or wrong by itself. What matters for an engine change is that the SAME
steps give the SAME observations on both engines. So every step records what the engine published (the field, its
name, control, the player's position, the objects with their models and positions, any open text) to
``fork_probe.json`` in the run directory, takes a frame, and asserts only that the field it asked for loaded.
The comparison is the verdict, and it prints every difference.
"""
import json
import sys
from pathlib import Path

# The Dali chain (studies/narrative-state): verbatim forks of 351, 312, 350, 352-359, in registration order.
FORKS = (30831, 30832, 30833, 30834, 30835, 30836, 30837, 30838, 30839, 30840, 30841)
SETTLE_FRAMES = 150
WALK_FRAMES = 40


def _objects(st):
    out = []
    for o in (st.objects or []):
        out.append({k: o.get(k) for k in ("uid", "sid", "x", "y", "z", "shown", "solid", "talk", "range") if k in o})
    return sorted(out, key=lambda o: (o.get("uid", 0), o.get("sid", 0)))


def _observe(g, tag):
    st = g.state
    return {"tag": tag, "field": st.field_id, "name": st.field_name, "ui": st.ui_state, "control": bool(st.control),
            "scenario": st.scenario, "pos": [st.player_x, st.player_y, st.player_z], "objects": _objects(st),
            "texts": list(st.texts or [])}


def run(g):
    g.note("fork_probe: warp into each deployed fork and record what the engine publishes")
    g.newgame()
    rows = []
    for fid in FORKS:
        row = {"fork": fid}
        try:
            g.warp(fid, timeout=45)
        except Exception as err:                       # a fork that holds a scene never becomes "playable": recorded
            row["warp"] = f"{type(err).__name__}: {str(err)[:160]}"
        g.wait_frames(SETTLE_FRAMES)
        row["arrive"] = _observe(g, "arrive")
        g.check(row["arrive"]["field"] == fid, f"fork {fid} loaded", f"{row['arrive']['name']} control={row['arrive']['control']}")
        g.shot(f"fork-{fid}")
        if row["arrive"]["control"] and row["arrive"]["ui"] == "FieldHUD" and row["arrive"]["field"] == fid:
            try:
                g.walk("up", WALK_FRAMES)
                g.wait_frames(20)
                row["walked"] = _observe(g, "walked")
            except Exception as err:
                row["walk"] = f"{type(err).__name__}: {str(err)[:160]}"
        rows.append(row)
        if g.state.ui_state not in ("FieldHUD",):      # a scene, a window or a field change: page out, then go on
            for _ in range(12):
                if g.state.ui_state == "FieldHUD" and g.state.control:
                    break
                g.press("confirm")
                g.wait_frames(20)
    out = Path(g.run_dir) / "fork_probe.json"
    out.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print(f"[fork_probe] {len(rows)} forks recorded -> {out}")


def _near(a, b, tol):
    if a is None or b is None:
        return a == b
    return abs(a - b) <= tol


def compare(dir_a, dir_b, tol=2.0) -> int:
    a = json.loads((Path(dir_a) / "fork_probe.json").read_text(encoding="utf-8"))
    b = json.loads((Path(dir_b) / "fork_probe.json").read_text(encoding="utf-8"))
    diffs = []
    for ra, rb in zip(a, b):
        fid = ra["fork"]
        if ("warp" in ra) != ("warp" in rb):
            diffs.append(f"{fid}: warp outcome differs: A={ra.get('warp', 'playable')!r} B={rb.get('warp', 'playable')!r}")
        for stage in ("arrive", "walked"):
            oa, ob = ra.get(stage), rb.get(stage)
            if (oa is None) != (ob is None):
                diffs.append(f"{fid} {stage}: present on one side only")
                continue
            if oa is None:
                continue
            for k in ("field", "name", "ui", "control", "scenario", "texts"):
                if oa[k] != ob[k]:
                    diffs.append(f"{fid} {stage}.{k}: A={oa[k]!r} B={ob[k]!r}")
            if not all(_near(x, y, tol) for x, y in zip(oa["pos"], ob["pos"])):
                diffs.append(f"{fid} {stage}.pos: A={oa['pos']} B={ob['pos']}")
            ka = [(o.get("uid"), o.get("sid"), o.get("shown"), o.get("talk"), o.get("range")) for o in oa["objects"]]
            kb = [(o.get("uid"), o.get("sid"), o.get("shown"), o.get("talk"), o.get("range")) for o in ob["objects"]]
            if ka != kb:
                diffs.append(f"{fid} {stage}.objects: A has {len(ka)}, B has {len(kb)}; only A {sorted(set(ka) - set(kb))[:6]} "
                             f"only B {sorted(set(kb) - set(ka))[:6]}")
    print(f"compared {len(a)} forks (A) with {len(b)} (B): {len(diffs)} difference(s)")
    for d in diffs:
        print("  ", d)
    summary = [(r["fork"], r["arrive"]["name"], r["arrive"]["control"], len(r["arrive"]["objects"]), "walked" in r) for r in a]
    for fid, name, control, n, walked in summary:
        print(f"   A {fid} {name} control={control} objects={n} walked={walked}")
    return 1 if diffs or len(a) != len(b) else 0


if __name__ == "__main__":
    sys.exit(compare(sys.argv[1], sys.argv[2]))
