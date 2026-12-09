"""The Highgale Heights pre-blockout checks, in the game (README.md here, the plan's "Checks before the blockout").

    py tools/deploy_field.py studies/aerie-campaign/checks/freya_room.field.toml   --id 31730
    py tools/deploy_field.py studies/aerie-campaign/checks/steiner_room.field.toml --id 31731
    py tools/deploy_field.py studies/aerie-campaign/checks/tall_room.field.toml    --id 31732
    py tools/play.py studies/aerie-campaign/checks/check_rooms.py

CHECK 1 -- Freya and Steiner, a party of two, the leader per room.
  A  Room A (31730) removes Zidane and adds Freya + Steiner; the player wears Freya. Its entry scene has a
     Steiner NPC walk in and speak, and the re-skinned player turn, play a Freya gesture BY NAME, speak and walk.
     A sampler reads the player's body and clip all through the scene: every clip must come from Freya's own
     rig (a foreign clip is the T-pose / twisted-model failure the plan worried about).
  B  A battle from room A: the roster is Freya and Steiner, nobody else; after it, the player still wears Freya.
  C  The north door to room B (31731): the player wears Steiner there, a Freya NPC's scene plays the same way,
     and a second battle shows the party carried across the door untouched (room B has no [party] block).
CHECK 2 -- a room taller than the screen (31732, 384 x 896).
  D  Frames at the south end, the middle and the north end. The back layer is numbered bands every 64 canvas
     rows, so each frame says which rows are on screen; the view scrolls up if the numbers change.

Writes out/check_rooms.json (gitignored) with every reading and the frame each part took.
"""
import json
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "ff9mapkit"))          # THIS worktree's kit, not an installed one

from ff9mapkit.content.pathfind import region_goal   # noqa: E402
from ff9mapkit.scene.bgi import BgiWalkmesh           # noqa: E402

FREYA_ROOM, STEINER_ROOM, TALL_ROOM = 31730, 31731, 31732
NAMES = {f: f"TEST{f}" for f in (FREYA_ROOM, STEINER_ROOM, TALL_ROOM)}   # deploy_field names a slot TEST<id>
BODY = {FREYA_ROOM: (192, "FRJ"), STEINER_ROOM: (5489, "STN")}      # model id, the rig's form token
DOOR_A = [[-300, -100], [300, -100], [300, -350], [-300, -350]]     # room A's north door -> B entrance 1
DOOR_B = [[-300, -2100], [300, -2100], [300, -1850], [-300, -1850]] # room B's south door -> A entrance 1
BATTLE = 67                                                         # a lone Goblin a new party can beat
OUT = HERE / "out" / "check_rooms.json"


class Sampler:
    """Reads the published state on its own thread (a pure read of state.json -- it sends nothing) and keeps
    the player's body and clip, so a whole cutscene can be judged afterwards."""

    def __init__(self, g):
        self.g, self.rows, self._stop = g, [], threading.Event()
        self._t = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        while not self._stop.is_set():
            try:
                st = self.g.channel.state()
            except Exception:                                  # noqa: BLE001 -- a torn read; the next one lands
                st = None
            if st is not None:
                try:
                    self.rows.append({"field": st.field_id, "control": bool(st.control),
                                      "model": st.player_model, "geo": st.player_geo,
                                      "clip": st.player_clip, "clip_geo": st.player_anim_geo,
                                      "playing": st.player_clip_playing})
                except Exception:                              # noqa: BLE001
                    pass
            time.sleep(0.05)

    def __enter__(self):
        self._t.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._t.join(timeout=2.0)


def bgi_of(g, fid):
    n = NAMES[fid]
    p = (Path(g.game_path) / "FF9CustomMap" / "StreamingAssets" / "assets" / "resources" / "FieldMaps"
         / f"FBG_N11_{n}" / f"FBG_N11_{n}.bgi.bytes")
    return BgiWalkmesh.from_file(p)


def enter_into_scene(g, fid, entrance=-1):
    """A room whose entry STARTS a scene: wait for the room, not for control (warp() waits for control)."""
    g.send(f"warp {int(fid)} {int(entrance)} -1")
    return g.wait_for(lambda s: s.field_id == int(fid), timeout=60.0, what=f"field {fid} to load")


def judge_scene(g, fid, rows, lines, want_lines, tag, report):
    """The body and every clip through the scene must be the room's own character's."""
    model, form = BODY[fid]
    here = [r for r in rows if r["field"] == fid and r["model"] not in (None, 65535)]
    # The field id flips a few frames before the new room's player object exists: those samples still carry the
    # LAST room's body with no clip folder. Judge from the first sample wearing this room's body on; count the rest.
    first = next((i for i, r in enumerate(here) if r["model"] == model), len(here))
    transition, here = here[:first], here[first:]
    models = sorted({r["model"] for r in here})
    clips = sorted({(r["clip"], r["clip_geo"]) for r in here if r["clip"]}, key=str)
    foreign = [c for c in clips if not (c[1] and form in c[1])]
    report[tag] = {"samples": len(here), "transition": [(r["model"], r["clip"], r["clip_geo"]) for r in transition],
                   "models": models, "clips": clips, "lines": lines}
    g.check(len(here) >= 20, f"{tag}: the sampler saw the scene", f"{len(here)} samples in {fid}")
    g.check(models == [model], f"{tag}: the player wears model {model} all through the room", f"models {models}")
    g.check(bool(clips) and not foreign, f"{tag}: every clip the player played is {form}'s own",
            f"foreign {foreign}; all {clips}")
    non_move = [c for c in clips if not any(k in (c[0] or "").upper() for k in ("IDLE", "WALK", "RUN", "TURN"))]
    g.check(bool(non_move), f"{tag}: the player played a gesture (a clip other than idle/walk/run/turn)",
            f"{clips}")
    text = " | ".join(str(x) for x in lines)
    for w in want_lines:
        g.check(w in text, f"{tag}: the scene said {w!r}", text[:300])


def battle_roster(g, tag, report, home):
    epoch = g.state.battle_epoch
    g.start_battle(BATTLE)
    g.wait_for(lambda s: s.in_battle and len(s.units(player=True)) > 0, timeout=60.0, what="the party in battle")
    g.wait_frames(120)
    names = sorted((u.get("name") or "").strip() for u in g.state.units(player=True))
    report[tag] = {"party": names, "shot": str(g.shot(f"{tag}-battle"))}
    g.check(names == ["Freya", "Steiner"], f"{tag}: the battle party is Freya and Steiner", f"{names}")
    result = g.fight()
    g.check(result in (1, 2), f"{tag}: the party wins", f"result {result}")
    st = g.wait_for(lambda s: s.field_id == home and s.control and not s.in_battle and s.battle_epoch != epoch,
                    timeout=90.0, what="the return to the room")
    g.wait_frames(60)
    st = g.state
    model = BODY[home][0]
    report[tag]["after"] = {"model": st.player_model, "clip": st.player_clip, "clip_geo": st.player_anim_geo,
                            "shot": str(g.shot(f"{tag}-after"))}
    g.check(st.player_model == model, f"{tag}: after the battle the player still wears {model}",
            f"model {st.player_model}")


def prior_of(g, fid):
    """The PREDICTED button->world basis for a deployed kit room, from its own script's SetControlDirection --
    Session.key_prior does this for stock fields only. route_cross(basis="prior") still judges the first move."""
    from ff9mapkit import eventscan
    from ff9mapkit.content import movement
    eb = (Path(g.game_path) / "FF9CustomMap" / "StreamingAssets" / "assets" / "resources" / "commonasset"
          / "eventengine" / "eventbinary" / "field" / "us" / f"EVT_{NAMES[fid]}.eb.bytes").read_bytes()
    twist = eventscan.scan_control_twist(eb)
    return movement.key_move_basis(None if twist is None else twist[g._key_twist_operand()])


def cross(g, src, zone, dst, tag, report, handoff=False):
    wm = bgi_of(g, src)
    goal = region_goal(wm, zone)
    walk = g.route_cross(goal[0], goal[1], expect=None if handoff else dst, walkmesh=wm, zone=zone, smooth=True, unstick=True, basis="prior",
                         prior=prior_of(g, src), handoff=handoff,
                         timeout=40.0)
    g.wait_for(lambda s: s.field_id == dst, timeout=30.0, what=f"field {dst}")
    report[tag] = {"walk": {k: walk.get(k) for k in ("reached", "inside", "landed", "changed_to")}}


def run(g):
    report = {}
    g.newgame()
    g.no_encounters(True)

    # ---- A: room A's scene, Freya leading --------------------------------------------------------------
    with Sampler(g) as sa:
        enter_into_scene(g, FREYA_ROOM)
        lines = g.watch_cutscene(timeout=120.0, choices="default")
        g.wait_control(timeout=20.0)
        g.wait_frames(30)
    judge_scene(g, FREYA_ROOM, sa.rows, lines, ["strip the plate", "hold on to it"], "A", report)
    report["A"]["shot"] = str(g.shot("A-after-scene"))

    # ---- B: the party in battle -------------------------------------------------------------------------
    battle_roster(g, "B", report, FREYA_ROOM)

    # ---- C: through the door, Steiner leading ------------------------------------------------------------
    with Sampler(g) as sc:
        cross(g, FREYA_ROOM, DOOR_A, STEINER_ROOM, "C-door", report, handoff=True)   # B's entry scene holds control
        lines = g.watch_cutscene(timeout=120.0, choices="default")
        g.wait_control(timeout=20.0)
        g.wait_frames(30)
    judge_scene(g, STEINER_ROOM, sc.rows, lines, ["this high", "Nor I"], "C", report)
    report["C"]["shot"] = str(g.shot("C-after-scene"))
    battle_roster(g, "C-battle", report, STEINER_ROOM)
    cross(g, STEINER_ROOM, DOOR_B, FREYA_ROOM, "C-back", report)
    st = g.wait_control(timeout=20.0)
    report["C-back"]["model"] = st.player_model
    report["C-back"]["shot"] = str(g.shot("C-back-in-A"))
    g.check(st.player_model == BODY[FREYA_ROOM][0], "C: back in room A the player wears Freya again",
            f"model {st.player_model}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")

    # ---- D: the tall room --------------------------------------------------------------------------------
    g.warp(TALL_ROOM)
    g.wait_frames(90)
    rows = {}
    for tag, z in (("south", None), ("middle", 1200), ("north", 5600)):
        if z is not None:
            try:
                g.walk_to(0, z, tolerance=200.0, max_bursts=40)
            except Exception as err:                           # noqa: BLE001 -- a short walk is still a reading
                g._log(f"tall walk to {z}: {err!r}")
            g.wait_frames(90)
        st = g.state
        rows[tag] = {"z": st.player_z, "shot": str(g.shot(f"D-tall-{tag}"))}
    report["D"] = rows
    g.check(rows["north"]["z"] is not None and rows["north"]["z"] > 4000, "D: the player reached the north end",
            f"z {rows['north']['z']}")
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
