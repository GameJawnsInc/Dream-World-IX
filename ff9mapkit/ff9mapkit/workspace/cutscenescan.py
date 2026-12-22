"""The Cutscene tab's Qt-free model layer (the twin of :mod:`behaviorscan` for the behavior tab):
staging checks, the rail/ladder/stage projections, the beat-indexed storyboard, and the mutation ops.

THE DEFECT THIS EXISTS TO CLOSE. :func:`ff9mapkit.build._validate_cutscene_movement` already
writes exactly the sentence a scene author needs — *"the actor presses into the wall and the
scene hangs"* — but it is reached only through ``_validate_content_placement``, which only
``lint`` / ``walkmesh verify`` call. The Workspace's Check runs ``validate`` + ``lint_logic``,
neither of which touches it, so **no GUI call site could reach it even in principle**. A
correct mechanism that no call site spends is this project's most-repeated defect.

Nothing here re-derives the geometry: it drives the BUILD'S OWN checker over the open
document, so what the panel says is what ``ff9mapkit lint`` says. The one disk read (the
walkmesh) is shared with the behavior lane's loader.

TWO TRUTHS, and the caller must say so on its face: the **mesh** comes from the SAVED file,
the **steps** from the open document. Editing steps never changes the mesh, so the split is
honest — but a just-reshaped, unsaved walkmesh is not what this checked.
"""
from __future__ import annotations

import copy
import math
import re
from dataclasses import dataclass, field

from ..editor import forms as _forms
from . import behaviorscan as _bscan

# ONE disk read, shared with the behavior lane -- both want the field's own [walkmesh]
# bgi/reference when it ships one, else the resolved built mesh (build.behavior_walkmesh).
load_walkmesh = _bscan.load_walkmesh


@dataclass
class StagingResult:
    """What the panel paints. ``error`` set => the check could not run at all."""
    error: str = ""
    warnings: list = field(default_factory=list)   # the build's own sentences, verbatim
    scenes: int = 0                                # how many [[cutscene]] blocks were considered
    cast_scenes: int = 0                           # ...of which have a cast (only those move)
    skipped: list = field(default_factory=list)    # (scene label, why) the checker could NOT walk

    def summary(self) -> str:
        if self.error:
            return self.error
        if not self.cast_scenes:
            return ("No cast scene to stage — a narration cutscene (no `actors`) has no movement "
                    "to check.")
        scope = ("1 scene" if self.cast_scenes == 1 else f"{self.cast_scenes} scenes")
        bits = []
        if self.warnings:
            n = len(self.warnings)
            bits.append(f"{n} staging problem{'' if n == 1 else 's'}")   # (the note's warn state marks it)
        # NEVER a bare tick over work that was not done. `_validate_cutscene_movement` SKIPS a scene
        # whose names it cannot resolve (a typo'd marker, an unknown gesture) -- silently, via
        # `except ValueError: continue`. Reporting "every walk reaches its target" for a scene nobody
        # walked is the false green this panel exists to prevent.
        if self.skipped:
            bits.append(f"{len(self.skipped)} scene{'' if len(self.skipped) == 1 else 's'} "
                        f"NOT checked (unresolved names — run the toolbar Check)")
        if bits:
            return " · ".join(bits) + f" across {scope}."
        return f"✓ Every walk in {scope} reaches its target."


def has_cast_scene(raw: dict) -> bool:
    """Is there anything for the staging check to do? Only a scene with a cast MOVES anyone."""
    return any(b.get("actors") for b in _blocks(raw))


def check_staging(raw: dict, base_dir, wmesh) -> StagingResult:
    """Run the build's own walk-stall check over the open document. Worker material — pure, no Qt,
    no disk (pass ``wmesh`` from :func:`load_walkmesh`). Never raises: a half-typed scene is the
    normal case here, and an unresolved name is already ``validate()``'s job to report."""
    from .. import build as _build
    blocks = _blocks(raw)
    res = StagingResult(scenes=len(blocks),
                        cast_scenes=sum(1 for b in blocks if b.get("actors")))
    if wmesh is None:
        res.error = "No walkmesh resolved — save the field first, then check the staging."
        return res
    if not res.cast_scenes:
        return res
    warnings: list = []
    try:
        # deepcopy: the checker resolves names/animations against the project and must never
        # mutate (or race) the dict the GUI is editing.
        project = _build.FieldProject(copy.deepcopy(raw), base_dir)
        res.skipped = _unwalkable(project, wmesh, blocks)
        _build._validate_cutscene_movement(project, wmesh, warnings)
    except Exception as e:                 # noqa: BLE001 -- the message is the teaching
        res.error = f"Could not check the staging — {e}"
        return res
    res.warnings = warnings
    return res


def _unwalkable(project, wmesh, blocks) -> list:
    """Which cast scenes ``_validate_cutscene_movement`` will SILENTLY SKIP, and why.

    It resolves each scene's steps and does ``except ValueError: continue`` — correct (``validate()``
    owns those messages) but invisible: a scene with one typo'd marker contributes no warnings and is
    indistinguishable from a clean one. We run the same resolution first so the panel can say a scene
    went unchecked instead of implying it passed."""
    from .. import build as _build
    out = []
    for k, b in enumerate(blocks):
        cast = [str(a) for a in (b.get("actors") or [])]
        if not cast:
            continue
        lbl = "[cutscene]" if len(blocks) == 1 else f"[cutscene] #{k}"
        try:
            _build._resolve_conductor_steps(b.get("steps", []), project, cast=cast,
                                            walkmesh=wmesh, beat=_build._scene_beat(b))
        except ValueError as e:
            out.append((lbl, str(e)))
        except Exception:                  # noqa: BLE001 -- never let the probe break the check
            pass
    return out


# ======================================================================================
# The Cutscene DOC TAB's model layer (the redesign). Everything below is pure over its
# arguments, Qt-free, and import-light at module scope (`build` / `content` load lazily,
# the check_staging idiom). Three lanes, by cost:
#
#   * PROJECTIONS  -- raw-dict only, never raise, safe per-render on the GUI thread
#     (scene_rows / ladder_rows / dispatch_problems / scene_problems / stage_model).
#   * WORKER LANES -- take the walkmesh, drive the BUILD'S OWN resolvers, never raise
#     (storyboard / stage_verdicts). Deep-copied input; run them off-thread.
#   * OPS          -- mutate the raw dict in place and RETURN THE UNDO LABEL (the
#     behaviorscan idiom: the doc never composes a label, `_checkpoint` folds no-ops).
# ======================================================================================

def _blocks(raw) -> list:
    """Every [[cutscene]] block of the open doc (a singleton comes out as one), author order.
    Hardened past ``all_blocks``: a garbage section (``cutscene = 17``) is [] here, because the
    projections' contract is NEVER RAISE over a half-typed doc."""
    cur = None
    if isinstance(raw, dict):
        cur = raw.get("cutscene")
    if cur is None or isinstance(cur, (dict, list)):
        return _forms.all_blocks(cur)
    return []


def _block(raw, k) -> dict:
    """Scene ``k``'s dict for a WRITE (singleton == index 0). IndexError on a bad index — the
    caller (the doc) owns its indices; a miss here is a programming error, not user input."""
    cur = raw.get("cutscene")
    if isinstance(cur, dict):
        if k != 0:
            raise IndexError(k)
        return cur
    return cur[k]


# --------------------------------------------------------------------- projections
def beat_place(value) -> str:
    """The part of the story a beat falls in, by the beat table's own names ("Ice Cavern" for 2500 and
    for 2550 alike), or '' when it names none: a beat before the first place, or words that are no beat.
    A scene was known only by its number ("plays at beat 2500"), which says nothing to an author who
    does not keep the table in their head."""
    from .. import flags as _flags
    try:
        v = _flags.resolve_scenario(value)
    except (ValueError, TypeError):
        return ""
    m = _flags.nearest_milestone(v)
    return m[1] if m else ""


def _beat_number(value):
    """The beat a gate holds, as its number where it can be read as one (an area name typed in its
    place reads as that place's beat); the value itself otherwise."""
    from .. import flags as _flags
    try:
        return _flags.resolve_scenario(value)
    except (ValueError, TypeError):
        return value


def gate_text(block: dict, *, places: bool = True) -> str:
    """The scene's story gate as one short line -- "always" when ungated. A beat says where in the
    story it is ("plays at beat 2500 (Ice Cavern)"); ``places=False`` leaves that out, for the rail's
    second line, which has the place on its first."""
    bits = []
    if block.get("requires_scenario") is not None:
        v = block["requires_scenario"]
        place = beat_place(v) if places else ""
        bits.append(f"plays at beat {_beat_number(v)}" + (f" ({place})" if place else ""))
    if block.get("requires_flag") is not None:
        bits.append(f"needs flag {block['requires_flag']}")
    if block.get("requires_flag_clear") is not None:
        bits.append(f"needs flag {block['requires_flag_clear']} clear")
    return " · ".join(bits) if bits else "always"


def when_text(block: dict) -> str:
    """When the scene plays, as one sentence for the scene's header: its gate, and whether it
    plays once or on every visit (``once`` defaults to true). "always" said neither."""
    once = bool(block.get("once", True))
    gate = gate_text(block)
    trig = block.get("trigger")
    if isinstance(trig, dict) and (isinstance(trig.get("npc"), str) or "zone" in trig):   # a scene that waits
        head = (f"plays when you talk to {trig['npc']}" if "npc" in trig
                else "plays when you press the action button in its zone" if trig.get("on") == "press"
                else "plays when you step into its zone")
        return head + ("" if gate == "always" else f" ({gate})") + (", once" if once else ", once a visit")
    if gate == "always":
        return ("plays the first time you enter the field" if once
                else "plays every time you enter the field")
    return gate + (", once" if once else ", on every visit")


START_KINDS = ("load", "talk", "walk", "press")   # how a scene starts: the card's choices, in its order


def start_state(block: dict) -> tuple:
    """How a scene starts, as ``(kind, npc, bubble)``: ``kind`` one of :data:`START_KINDS` ("load" =
    it plays when the room loads, no trigger), ``npc`` the talk's NPC ('' otherwise), ``bubble``
    whether a press zone shows its "!". A trigger the card cannot show (half-typed by hand) reads as
    what it most looks like; the build's own check names what is wrong with it."""
    trig = (block or {}).get("trigger")
    if not isinstance(trig, dict):
        return ("load", "", False)
    if "npc" in trig:
        return ("talk", str(trig.get("npc") or ""), False)
    if trig.get("on") == "press":
        return ("press", "", bool(trig.get("bubble")))
    return ("walk", "", False)


def start_words(block: dict) -> str:
    """How a scene starts, for the scene list's second line: '' for a scene that plays when the room
    loads, "talk to Hilde", "walk-in zone", "press zone". The list said "any time" for a scene that
    waits for a talk."""
    kind, npc, _b = start_state(block)
    return {"load": "", "talk": f"talk to {cast_words(npc) if npc else 'someone'}",
            "walk": "walk-in zone", "press": "press zone"}[kind]


def scene_name(block: dict) -> str:
    """The author's own name for the scene ('' = none): the ``name`` key, which the game never reads."""
    v = block.get("name")
    return v.strip() if isinstance(v, str) else ""


def scene_rows(raw) -> list:
    """The scene rail's model: one row per [[cutscene]] block, 0-based like the build's own lint."""
    rows = []
    for k, b in enumerate(_blocks(raw)):
        cast = ([str(a) for a in b["actors"]] if isinstance(b.get("actors"), list) else [])
        steps = b.get("steps") if isinstance(b.get("steps"), list) else []
        rows.append({
            "idx": k,
            "label": f"scene #{k}",
            "name": scene_name(b),
            "gate": gate_text(b),
            "gate_short": gate_text(b, places=False),
            "place": (beat_place(b["requires_scenario"]) if b.get("requires_scenario") is not None else ""),
            "when": when_text(b),
            "start": start_words(b),
            "cast": cast,
            "narration": not cast,
            "steps": len(steps),
            "once": bool(b.get("once", True)),
            "ate": bool(b.get("ate")),
            "then_warp": b.get("then_warp"),
        })
    return rows


def ladder_rows(raw, scene_idx: int, problems=None) -> list:
    """The step ladder's model for scene ``scene_idx`` — grouping by the COMPILER'S own parallel
    rule (:func:`content.conductor.group_parallel`), never a re-derivation. ``group`` is the beat
    ordinal: rows sharing one are one beat (`with_prev`).

    ``problems``: the doc's :func:`problem_rows`. A step one of them names says so on ITS row
    (``problem`` / ``problem_short``); a row's own who-problem, which carries the mend, wins."""
    from ..content import conductor as _conductor      # lazy -- keep module import content-free
    blocks = _blocks(raw)
    if not (0 <= scene_idx < len(blocks)):
        return []
    steps = blocks[scene_idx].get("steps")
    if not isinstance(steps, list):
        return []
    safe = [s if isinstance(s, dict) else {} for s in steps]   # indices stay AUTHORED indices
    cast = ([str(a) for a in blocks[scene_idx]["actors"]]
            if isinstance(blocks[scene_idx].get("actors"), list) else [])
    joinable = {nm for nm, _lab in cast_candidates(raw, scene_idx)}
    group_of = {}
    for g, grp in enumerate(_conductor.group_parallel(safe)):
        for i, _s in grp:
            group_of[i] = g
    rows = []
    for i, s in enumerate(safe):
        k = _forms.step_key(s)
        rows.append({
            "idx": i,
            "kind": k,
            "verb": k or "(empty)",
            "actor": s.get("actor") or "",
            "speaker": str(s.get("speaker") or ""),     # the NAME on the line (shown, not a key)
            "detail": _forms.step_value_text(s),
            "with_prev": bool(s.get("with_prev")),
            "group": group_of.get(i, i),
            "is_text": k in _forms.TEXT_STEPS,
            "valueless": _forms.STEP_KIND.get(k) == _forms.BOOL,
            **_row_words(s, k, cast, joinable),
            "extras": sorted(kk for kk in s
                             if kk not in _forms.STEP_KIND
                             and kk not in ("actor", "with_prev", "speaker")),
        })
    for p in problems or ():
        if scene_idx in p["scenes"] and p["step"] is not None and 0 <= p["step"] < len(rows):
            row = rows[p["step"]]
            if not row["problem"]:
                row["problem"], row["problem_short"] = p["plain"], p["short"]
    return rows


# What a step DOES, as the words a row says after its "who" chip -- (with somebody, with nobody).
# A row reads as a sentence ("Cid walks to altar"); the raw key stays in ``verb`` for the code.
_DOES = {
    "say": ("says", "Narration"),
    "open": ("says, in a window that stays up", "Narration, in a window that stays up"),
    "walk": ("walks to", "Walk to"),
    "path": ("walks through", "Walk through"),
    "teleport": ("appears at", "Appear at"),
    "animation": ("plays the animation", "Play the animation"),
    "turn": ("turns to face", "Turn to face"),
    "face_player": ("turns to face the player", "Turn to face the player"),
    "hide": ("vanishes from view", "Vanish from view"),
    "show": ("comes back into view", "Come back into view"),
    "draw": ("draws what they hold", "Draw what is held"),
    "sheathe": ("puts away what they hold", "Put away what is held"),
    "stand": ("holds the pose", "Hold the pose"),
    "wait": ("waits", "Wait"),
    "shake": ("The screen shakes for", "The screen shakes for"),
    "sound": ("Play the sound effect", "Play the sound effect"),
    "flash": ("The screen flashes, lighting up over", "The screen flashes, lighting up over"),
    "camera": ("The camera moves to", "The camera moves to"),
    "battle": ("A battle starts:", "A battle starts:"),
    "mechanism": ("This moves:", "This moves:"),
    "set_flag": ("Set flag", "Set flag"),
    "close": ("Close window", "Close window"),
    "wait_window": ("Wait for window", "Wait for window"),
    "raise": ("Lift the open windows above the fade", "Lift the open windows above the fade"),
    "set_signal": ("Set the text signal to", "Set the text signal to"),
    "wait_signal": ("Wait for the text signal to reach", "Wait for the text signal to reach"),
}


FRAMES_A_SECOND = 30                           # the field's script clock (forms.STEP_HELP["wait"])


def wait_words(v) -> str:
    """A wait as an author reads it: "1 second (30 frames)", "about 1.5 seconds (45 frames)". The
    frames stay beside it: they are what the step holds. '' for what is no count of frames (the
    caller shows the value as typed)."""
    if isinstance(v, str) and v.strip().isdecimal() and v.strip().isascii():
        v = int(v.strip())
    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
        return ""
    frames = f"{v} frame{'' if v == 1 else 's'}"
    if v == 0:
        return f"no time ({frames})"
    if v % FRAMES_A_SECOND == 0:
        n = v // FRAMES_A_SECOND
        return f"{n} second{'' if n == 1 else 's'} ({frames})"
    tenths = round(v * 10 / FRAMES_A_SECOND)
    if tenths == 0:
        return f"under a tenth of a second ({frames})"
    said = f"{tenths // 10}" if tenths % 10 == 0 else f"{tenths / 10:.1f}"
    return f"about {said} second{'' if tenths == 10 else 's'} ({frames})"


def moment_words(rows, step_idxs) -> str:
    """What happens in a storyboard moment nobody speaks in, as the step rows say it: "Nobody speaks.
    Cid walks to altar. Mira turns to face north (128)." (``rows``: :func:`ladder_rows`.) The strip
    said "(no line at this moment)", which told the author what was missing and not what was there."""
    want = set(step_idxs or ())
    said = []
    for r in rows or ():
        if r["idx"] not in want or r.get("is_text"):
            continue
        words = " ".join(w for w in (r.get("who") or "", r.get("does") or "", r.get("what") or "") if w)
        if words:
            said.append(words[0].upper() + words[1:] + ("" if words.endswith((".", "!", "?")) else "."))
    return " ".join(["Nobody speaks."] + said)


def speaker_note(actor, speaker, cast) -> str:
    """What the Who row says about a line that prints a NAME but is given to nobody: the name is the
    step's ``speaker`` (a line of text over the words), and the window is tied to a character only by
    ``actor`` (the build attributes the window to them, so its tail points at them). A row reads
    "Cid says ..." either way, so the editor's empty Who box looked like a mistake. '' = nothing to say."""
    name = str(speaker or "").strip()
    if not name or str(actor or "").strip():
        return ""
    return f'Shown as "{name}" (Speaker name, under More options), but the window points at nobody.'


def speaker_fix(actor, speaker, cast) -> str:
    """Who the Who row's button gives a line to (:func:`speaker_note`): the scene's member whose name
    the line prints, when nobody is behind it; '' = no button. The note used to end "pick Cid here",
    over a box the author then had to open and pick from."""
    name = str(speaker or "").strip()
    if not name or str(actor or "").strip():
        return ""
    return name if name in [str(c) for c in cast or ()] else ""


def _place_words(v) -> str:
    """A place value as a row says it: ``@player`` is "the player", a point is "x, z"."""
    if isinstance(v, str):
        return "the player" if v.strip() == "@" + PLAYER else v
    return _forms._format_point(v)


def _row_words(s, k, cast, joinable) -> dict:
    """The sentence of one ladder row and what is wrong with who does it -- the keys ``who`` (the
    name the row's chip shows: the step's actor, or the scene's only member where the build gives
    the step to them), ``who_implied`` (nobody wrote it: the build's cast-of-one rule),
    ``does`` / ``what`` (the words after the chip), ``problem`` (one sentence, '' = fine) and
    ``fix_cast`` (a character of this room who would mend it by joining the scene, or '').

    The rules are the build's own (``build._validate_conductor``): an actor step needs somebody;
    a cast of one may leave it out; a line (say / open) may go unattributed; "player" may act in
    any scene that has a cast."""
    actor = s.get("actor")
    actor = str(actor) if isinstance(actor, str) and actor else ""
    acts = k in _forms.ACTOR_STEPS
    sole = cast[0] if len(cast) == 1 else ""
    who = actor or (sole if acts else "")
    by, alone = _DOES.get(k, (k or "(empty)", k or "(empty)"))
    somebody = bool(who or s.get("speaker"))
    try:
        v = s.get(k)
        if k == "wait":
            what = wait_words(v) or _forms.step_value_text(s)
        elif k == "camera":
            what = ("the player again" if isinstance(v, str) and v.strip().lstrip("@") == "player"
                    else _place_words(v))
            if s.get("height") is not None:
                what += f", looking {s['height']} up"
        elif k == "flash":
            what = wait_words(v) or _forms.step_value_text(s)
            if s.get("back") is not None:
                what += f", back over {wait_words(s['back']) or s['back']}"
            if s.get("color") is not None:
                what += f", colour {s['color']}"
        elif k == "shake":
            what = (wait_words(v) or _forms.step_value_text(s)) + (
                f", {s['strength']} px each way" if s.get("strength") is not None else "")
        elif k == "turn":
            what = turn_name(v)
        elif k in ("walk", "teleport"):
            what = _place_words(v)
        elif k == "path" and isinstance(v, list):
            what = ", then ".join(_place_words(x) for x in v)
        elif k == "set_flag" and isinstance(v, (list, tuple)) and len(v) == 2:
            what = f"{v[0]} to {v[1]}"
        else:
            what = _forms.step_value_text(s)
    except Exception:                              # noqa: BLE001 -- a half-typed value still renders
        what = _forms.step_value_text(s) if k else ""
    problem, short, fix = "", "", ""
    if acts or (k in _forms.TEXT_STEPS and actor and cast):
        if not cast:
            problem, short = (("Nobody is in this scene to do this.", SHORT_NOBODY) if not actor else
                              (f"{cast_label(actor)} is not in this scene.", SHORT_NOT_HERE))
        elif not who:
            problem, short = "Several people are in this scene: say who does this.", SHORT_WHO
        elif who not in cast and who != PLAYER:
            problem, short = f"{cast_label(who)} is not in this scene.", SHORT_NOT_HERE
        if problem and actor in joinable:
            fix = actor
    return {"who": cast_label(who) if who else "", "who_implied": bool(who and not actor),
            "does": by if (somebody and (acts or k in _forms.TEXT_STEPS)) else alone,
            "what": what, "problem": problem, "problem_short": short, "fix_cast": fix}


#: A scene the build drops on a verbatim fork (build.validate's "verbatim fork:" advisories, per scene).
SHORT_VERBATIM = "won't play here"


def _verbatim_rows(raw) -> list:
    """The verbatim fork's two cutscene limits, as rows on the scenes they hit. The build says them only as
    lint advisories, so the tab's PROBLEMS column read "No problems" over a narration that never plays
    (walking tutorial S5: a three-line scene on the track's verbatim room, silently dropped)."""
    if not isinstance(raw, dict) or "verbatim_eb" not in raw:
        return []
    rows, cast_seen = [], False
    for k, cs in enumerate(_blocks(raw)):
        if not cs.get("actors"):
            plain = ("This scene has nobody in it, and a verbatim fork plays only a scene with someone in it. "
                     "Add someone (the player, or one of your NPCs) in the row above the steps.")
        elif cast_seen:
            plain = ("A verbatim fork plays only its first scene with people in it. Fold this one into that "
                     "scene, or make it on a re-authorable fork.")
        else:
            cast_seen = True
            continue
        rows.append({"scenes": (k,), "step": None, "short": SHORT_VERBATIM, "plain": plain, "text": plain})
    return rows


def dispatch_problems(raw) -> list:
    """The DISPATCH gate rule, mirrored from ``build.validate`` (same key, same wording) so the tab
    warns LIVE while the author sets gates instead of at the next full Check. Drift-fenced against
    the build's own output in test_cutscenescan — if the compiler's rule moves, the fence goes red."""
    blocks = _blocks(raw)
    if len(blocks) <= 1:
        return []
    problems, gates = [], {}
    for ci, cs in enumerate(blocks):
        if "trigger" in cs:                        # a scene that waits for a talk or a zone never fires
            continue                               # on the load (build.validate skips it the same way)
        key = (cs.get("requires_scenario"), cs.get("requires_flag"), cs.get("requires_flag_clear"))
        if key in gates:
            what = "both UNGATED" if key == (None, None, None) else f"the same gate {key}"
            problems.append(f"[cutscene] #{gates[key]} and #{ci} have {what} -- a [[cutscene]] dispatch "
                            f"needs pairwise-distinct requires_scenario / requires_flag gates (else both "
                            f"scenes fire, and lock control, on the same load).")
        else:
            gates[key] = ci
    return problems


def _target_names(raw) -> set:
    """Names a walk/teleport/path may reference — the raw-dict twin of the build's
    ``_position_registry`` NAME set (player/spawn need a spawn; an npc/marker needs name + pos —
    a path-only marker is deliberately absent, exactly like the registry)."""
    names = set()
    pl = (raw or {}).get("player")
    if isinstance(pl, dict) and pl.get("spawn"):
        names |= {"player", "spawn"}
    for sect in ("npc", "marker"):
        for e in (raw or {}).get(sect) or []:
            if isinstance(e, dict) and e.get("name") and e.get("pos"):
                names.add(str(e["name"]))
    return names


def scene_problems(raw, flag_names=None) -> list:
    """The always-on PROBLEMS lane: structural checks in plain sentences -- a cast scene through the
    build's own conductor validator, a narration scene through its mirrored rules (the shell's
    ``_node_problems`` speaks HTML; the instruments pane speaks text). Pass the MERGED doc — a
    scene.toml field keeps its markers/NPC positions there. 0-based ``scene #k`` prefixes on a
    dispatch, the GUI's own convention. ``flag_names`` = the campaign's shared flag names (the
    build resolves those too)."""
    out = []
    blocks = _blocks(raw)
    names = _target_names(raw)

    def _bad_name(v):
        if not isinstance(v, str):
            return False
        nm = v[1:] if v.startswith("@") else v
        return nm not in names

    for k, b in enumerate(blocks):
        tag = f"scene #{k}: " if len(blocks) > 1 else ""
        cast = ([str(a) for a in b["actors"]] if isinstance(b.get("actors"), list) else [])
        steps = b.get("steps") if isinstance(b.get("steps"), list) else []
        out += _text_window_problems(steps, tag, cast)
        if cast:
            # A CAST scene is the build's conductor: its rules (cast names, per-step actors --
            # "player" included --, with_prev groups, move targets, animation names, empty steps)
            # have ONE owner, build._validate_conductor, called here rather than re-derived.
            out += _conductor_problems(raw, b, tag)
            continue
        if not steps:                              # the narration branch of build.validate
            out.append(f"{tag}needs a non-empty steps = [ {{say=...}}, {{wait=...}}, ... ] list")
        for i, s in enumerate(steps):
            if not isinstance(s, dict):
                continue
            kk = _forms.step_key(s)
            if kk in _forms.ACTOR_STEPS and not cast:
                out.append(f"{tag}step {i} ({kk}) needs someone to do it, and nobody is in this "
                           f"scene -- pick who in the step, or add someone in the row above the steps")
            if s.get("with_prev"):
                if i == 0:
                    out.append(f"{tag}step 0 can't run together with a previous step "
                               "(there isn't one)")
                elif kk not in _forms.PARALLEL_STEPS:
                    out.append(f"{tag}step {i} ({kk}) can't run in parallel -- only "
                               f"{', '.join(_forms.PARALLEL_STEPS)} can ride with_prev")
            for mk in ("walk", "teleport"):
                if mk in s and _bad_name(s.get(mk)):
                    out.append(f'{tag}step {i} {mk} target "{s[mk]}" is not a known marker/NPC/player')
            if isinstance(s.get("path"), list):
                for j, leg in enumerate(s["path"]):
                    if _bad_name(leg):
                        out.append(f'{tag}step {i} path point {j} "{leg}" is not a known '
                                   f'marker/NPC/player')
    return (out + _once_flag_problems(raw, blocks, flag_names)
            + _flag_name_problems(raw, blocks, flag_names) + _flag_band_problems(raw, blocks))


def _once_flag_problems(raw, blocks, flag_names) -> list:
    """Two play-once scenes on the SAME once-flag: whichever plays first sets the bit and the
    other never plays. ``build.cutscene_once_flag_problems`` owns the rule (the flag each scene is
    COMPILED with, names resolved); it reads the doc, never copies it, and is handed the hardened
    block list so a garbage section cannot raise. The tab cannot know a campaign member's flag
    base, so a pin on that member's auto flag is the build's to catch."""
    from .. import build as _build
    if len(blocks) < 2:
        return []
    view = {**raw, "cutscene": [b for b in blocks if isinstance(b, dict)]}
    return _build.cutscene_once_flag_problems(_build.FieldProject(view, "."), flag_names,
                                              pair="scene #{} and scene #{}")


def _conductor_problems(raw, block, tag) -> list:
    """A cast scene through the BUILD'S OWN conductor validator, its sentences verbatim behind
    the tab's ``scene #k:`` prefix. Never raises: a half-typed scene is this lane's normal input.

    This runs on EVERY render, so it is handed a cheap view, never a deep copy of the field (the
    validator only reads): the npc/marker rows that are tables, the player, and the steps with
    an animation NAME swapped for a number. Resolving a name scans the animation catalog (tens
    of ms each, on the GUI thread); the explicit Check reports a bad name (``_unwalkable``) and
    the build refuses it. A scene the validator cannot finish still says so -- never "no
    problems" over a scene it gave up on."""
    from .. import build as _build
    raw = raw if isinstance(raw, dict) else {}

    def _tables(key):
        rows = raw.get(key)
        return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []

    def _no_name_lookup(s):
        a = s.get("animation") if isinstance(s, dict) else None
        return {**s, "animation": "0"} if isinstance(a, str) and not a.strip().isdigit() else s

    view = {"npc": _tables("npc"), "marker": _tables("marker"),
            "player": raw.get("player") if isinstance(raw.get("player"), dict) else {}}
    steps = block.get("steps")
    block = {**block, "steps": [_no_name_lookup(s) for s in steps]} \
        if isinstance(steps, list) else block
    probs = []
    try:
        _build._validate_conductor(_build.FieldProject(view, "."), block, probs, lbl="")
    except Exception:                              # noqa: BLE001 -- the render loop must survive
        probs.append("this scene could not be checked to the end -- a step or value is not in "
                     "a form the build can read yet (each step is a { key = value } table)")
    return [tag + p.strip() for p in probs]


def _text_window_problems(steps, tag, cast) -> list:
    """The two window keys of a say/open line the build's window-attribute sweep refuses: an
    unknown ``tail`` code and an unknown ``style``, on a cast scene and a narration scene alike
    (the sweep is their one owner in the build too). Each verdict comes from the rule's owner
    (``text.TAIL_CODES`` / ``text.resolve_style``), in the sweep's own sentence. Steps are picked
    as the sweep picks them (``cutscene.step_text``: any step carrying say/open), and a CAST
    scene's tail is judged on every step, as the sweep judges it."""
    from ..content import cutscene as _cutscene
    from ..content import text as _text
    out = []
    for i, s in enumerate(steps):
        if not isinstance(s, dict):
            continue
        is_text = _cutscene.step_text(s) is not None
        if not is_text and not cast:
            continue
        t = s.get("tail")
        if t is not None and (not isinstance(t, str) or t not in _text.TAIL_CODES):
            out.append(f"{tag}step {i} tail {t!r} is not a valid TAIL code "
                       f"({', '.join(sorted(_text.TAIL_CODES))})")
        if not is_text:
            continue
        try:
            _text.resolve_style(s.get("style"))
        except ValueError as e:
            out.append(f"{tag}step {i} {e}")
        except Exception:                          # noqa: BLE001 -- a half-typed doc is normal here
            pass
    return out


def _flag_name_problems(raw, blocks, flag_names) -> list:
    """A flag NAME the build cannot resolve, in the resolver's own sentence: an unknown name
    refuses the WHOLE field at load. ``flags.resolve_project_flags`` owns the rule; each scene is
    resolved on a copy so a dispatch line can say WHICH scene. A broken [[flag]] table is not a
    scene's problem -- the lane stays quiet rather than repeat it per scene."""
    from .. import flags as _flags
    try:
        names = {**(flag_names or {}), **_flags.collect_flag_defs(raw if isinstance(raw, dict) else {})}
    except (ValueError, TypeError):
        return []
    out = []
    for k, b in enumerate(blocks):
        try:
            _flags.resolve_project_flags({"cutscene": [copy.deepcopy(b)]}, names)
        except ValueError as e:
            out.append((f"scene #{k}: " if len(blocks) > 1 else "") + str(e))
        except Exception:                          # noqa: BLE001 -- a half-typed doc is normal here
            continue
    return out


def _flag_band_problems(raw, blocks) -> list:
    """Raw story-flag writes into a RESERVED ``gEventGlobal`` band, in the build's own sentence.
    ``build.lint_flag_bands`` owns the rule (its band table is ``flags.py``'s, its sanctions are
    its own); validate never runs it, so before this no GUI readout did. Run per scene so a
    dispatch line can say WHICH scene; a scene that writes no flag never pays for the lint."""
    from .. import build as _build
    out = []
    for k, b in enumerate(blocks):
        steps = b.get("steps") if isinstance(b.get("steps"), list) else []
        if not ("flag" in b or b.get("set_flags")
                or any(isinstance(s, dict) and "set_flag" in s for s in steps)):
            continue
        try:
            lines = _build.lint_flag_bands(_build.FieldProject(dict(raw, cutscene=[b]), "."))
        except Exception:                          # noqa: BLE001 -- a half-typed doc is normal here
            continue
        tag = f"scene #{k}: " if len(blocks) > 1 else ""
        out += [tag + ln for ln in lines if ln.startswith("cutscene")]
    return out


# ------------------------------------------------------------------ problems, in plain words
# A problem as a ROW says it, in two or three words (the sentence is its tooltip).
SHORT_NOBODY = "nobody to do this"
SHORT_WHO = "who?"
SHORT_NOT_HERE = "not in this scene"
SHORT_NO_PLACE = "no such place"
SHORT_TOGETHER = "can't run together"
SHORT_OTHER = "has a problem"

_AT_STEP = re.compile(r"^(?:scene #(\d+): )?step (\d+)\b")
_AT_SCENE = re.compile(r"^scene #(\d+)(?: and scene #(\d+))?\b:? ?")
_AT_PAIR = re.compile(r"^\[cutscene\] #(\d+) and #(\d+) have (both UNGATED|the same gate)")
_ADD_A_MARK = "Pick one in the step, or add a mark for it on the Editor's room."


def _plain_step(body):
    """``(short, plain)`` for what the build says about ONE step (``body``: its sentence after
    "step N"), or None when the sentence is not one this layer knows -- then the build's own
    words stand. Each pattern is fenced against the sentence the build really writes
    (test_cutscene_problems), so a reworded build turns a test red instead of quietly
    falling back."""
    m = re.match(r": movement target '(.+?)' isn't a \[x, z\] or a known marker/NPC name\. "
                 r"Known: (.*?) \(define", body)
    if m:
        known = m.group(2)
        can = ("This room has no marks or characters to go to yet." if known == "(none)"
               else f"It can go to: {known}.")
        return SHORT_NO_PLACE, f'"{m.group(1)}" is not a place in this room. {can} {_ADD_A_MARK}'
    m = (re.match(r' (?:walk|teleport) target "(.+?)" is not a known marker/NPC/player', body)
         or re.match(r' path point \d+ "(.+?)" is not a known marker/NPC/player', body))
    if m:
        return SHORT_NO_PLACE, f'"{m.group(1)}" is not a place in this room. {_ADD_A_MARK}'
    if re.match(r" \(\w+\) needs to say who does it", body):
        return SHORT_WHO, "Several people are in this scene: say who does this."
    m = re.match(r": '(.+?)' is not in the cast", body)
    if m:
        return SHORT_NOT_HERE, (f"{cast_label(m.group(1))} is not in this scene. Add them to "
                                f"the scene, or give the step to someone who is.")
    if "needs someone to do it, and nobody is in this scene" in body:
        return SHORT_NOBODY, ("Nobody is in this scene to do this. Pick who in the step, or add "
                              "someone in the row above the steps.")
    if body.startswith(" has no action"):
        return "does nothing yet", "This step does nothing yet. Open it and choose what it does."
    m = re.match(r" has more than one action \((.+?)\)", body)
    if m:
        return "does two things", (f"This step does more than one thing ({m.group(1)}). A step "
                                   f"does one thing: split it into separate steps.")
    if body.startswith(" can't run together with the previous step") and "there" in body:
        return SHORT_TOGETHER, ("The first step has nothing above it to run together with. Turn "
                                "\"Runs together\" off in this step.")
    if body.startswith(" can't run together with a previous step"):
        return SHORT_TOGETHER, ("The first step has nothing above it to run together with. Turn "
                                "\"Runs together\" off in this step.")
    m = re.match(r"(?: \(\w+\))? can't have the next step run together with it "
                 r"\(with_prev on step (\d+)\)", body)
    if m:
        return SHORT_TOGETHER, (f"Step {m.group(1)} is set to run together with this one, but only "
                                f"a walk, a route, an animation or a turn can share a moment. Turn "
                                f"\"Runs together\" off on step {m.group(1)}.")
    if re.match(r"(?: \(\w+\))? can't run (?:together with the previous step|in parallel)", body):
        return SHORT_TOGETHER, ("Only a walk, a route, an animation or a turn can run together "
                                "with the step above. Turn \"Runs together\" off on this step.")
    m = re.match(r": '(.+?)' already acts in this moment \(step (\d+)\)", body)
    if m:
        return "busy in this moment", (
            f"{cast_label(m.group(1))} is already doing something in this moment (step "
            f"{m.group(2)}). Turn \"Runs together\" off here, or give the step to someone else.")
    m = re.match(r" tail (.+?) is not a valid TAIL code", body)
    if m:
        return "unknown window tail", (f"The window tail {m.group(1)} is not one the game has. "
                                       f"Open the step's More options and pick one from its list.")
    m = re.match(r" unknown window style (.+?) -- ", body)
    if m:
        return "unknown window style", (f"The window style {m.group(1)} is not one the game has. "
                                        f"Open the step's More options and pick one from its list.")
    if body.startswith(": path needs at least one waypoint"):
        return "no route yet", "This route has no places yet. Open the step and add at least one."
    return None


def _plain_scene(body):
    """``(short, plain)`` for what the build says about a whole scene, or None (see _plain_step)."""
    m = re.match(r"cast member '(.+?)' is not a defined \[\[npc\]\] name", body)
    if m:
        who = cast_label(m.group(1))
        return "not a character here", (
            f"{who} is in this scene but is not a character of this room. Take them out of the "
            f"scene (the × beside their name), or add the character in the Editor tab.")
    if body.startswith("has no steps") or body.startswith("needs a non-empty steps"):
        return "no steps yet", "This scene has no steps yet. Add one with + Step."
    return None


def problem_rows(raw, flag_names=None) -> list:
    """Every problem of the doc's scenes as a ROW: ``scenes`` (the scenes it is about, a tuple --
    two for a pair that clash), ``step`` (the step it names, or None), ``short`` (two or three
    words, for a step's row), ``plain`` (in the author's words: what is wrong, then what to do),
    ``what`` (its first sentence alone -- the PROBLEMS column is a hand wide) and ``text`` (the
    build's own sentence, kept for the tooltip and for anyone matching the build's output). The verdicts are :func:`dispatch_problems` and :func:`scene_problems`'s --
    this layer only says WHERE each one is and says it plainly; a sentence it does not know
    keeps the build's words."""
    n = len(_blocks(raw))
    out = []
    for text in dispatch_problems(raw):
        m = _AT_PAIR.match(text)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            why = ("neither says when it plays" if m.group(3) == "both UNGATED"
                   else "both are set to play at the same point of the story")
            out.append({"scenes": (a, b), "step": None, "short": "plays with another scene",
                        "plain": (f"Scenes #{a} and #{b} would both play on the same visit: {why}. "
                                  f"Give each a different beat or flag in Settings."),
                        "text": text})
        else:
            out.append({"scenes": (), "step": None, "short": SHORT_OTHER, "plain": text,
                        "text": text})
    for text in scene_problems(raw, flag_names):
        m = _AT_STEP.match(text)
        if m:
            k = int(m.group(1)) if m.group(1) is not None else 0
            said = _plain_step(text[m.end():])
            short, plain = said or (SHORT_OTHER, text[m.end():].lstrip(": ").strip())
            out.append({"scenes": (k,), "step": int(m.group(2)), "short": short,
                        "plain": plain, "text": text})
            continue
        m = _AT_SCENE.match(text)
        scenes = (tuple(int(g) for g in m.groups() if g is not None) if m
                  else ((0,) if n == 1 else ()))
        body = text[m.end():] if m else text
        said = _plain_scene(body) if len(scenes) < 2 else None
        short, plain = said or (SHORT_OTHER, body)
        out.append({"scenes": scenes, "step": None, "short": short, "plain": plain, "text": text})
    out += _verbatim_rows(raw)
    # WHO does a step is the row's own to say (:func:`_row_words`: it knows the scene's people and
    # the build's cast-of-one rule), and the list must not say it another way: the build calls a
    # step given to somebody outside a scene with no cast "nobody is in this scene", while its
    # row -- rightly -- says "Tam is not in this scene".
    ladders = {}
    for row in out:
        if row["step"] is None or row["short"] not in (SHORT_NOBODY, SHORT_WHO, SHORT_NOT_HERE):
            continue
        k = row["scenes"][0]
        if k not in ladders:
            ladders[k] = ladder_rows(raw, k)
        if row["step"] < len(ladders[k]) and ladders[k][row["step"]]["problem"]:
            mine = ladders[k][row["step"]]
            todo = {SHORT_NOT_HERE: " Add them to the scene, or give the step to someone who is.",
                    SHORT_NOBODY: " Pick who in the step, or add someone in the row above the steps.",
                    SHORT_WHO: ""}[mine["problem_short"]]
            row["short"], row["plain"] = mine["problem_short"], mine["problem"] + todo
    for row in out:                                # a sentence this layer wrote: its first one says
        known = row["short"] != SHORT_OTHER        # what is wrong. The build's own stands whole.
        row["what"] = (row["plain"].split(". ", 1)[0].rstrip(".") + "."
                       if known and ". " in row["plain"] else row["plain"])
    return out


def problem_lead(row, n_scenes: int) -> str:
    """Where a problem is, as its line in the list starts: "Scene #1, step 3" (a field with ONE
    scene leaves the scene out), "Scene #1", or "" for a pair (its sentence names both)."""
    sc = row["scenes"]
    if len(sc) != 1:
        return ""
    at = f"Scene #{sc[0]}" if n_scenes > 1 else ""
    if row["step"] is not None:
        return f"{at}, step {row['step']}" if at else f"Step {row['step']}"
    return at


def stall_short(text) -> str:
    """A staging verdict (the build's sentence about a walk that will stall) in the two or three
    words its step's row says."""
    if "is off the walkmesh" in text:
        return "ends off the floor"
    if "is inside" in text and "collision box" in text:
        return "ends inside something"
    if "passes through" in text:
        return "something is in the way"
    if "crosses off the walkmesh" in text:
        return "walks into a wall"
    return "can't get there"


def undrawn_words(steps_place, steps_who) -> str:
    """The stage's line for the steps it could not draw (:func:`stage_model`'s ``undrawn``): which
    steps, and why -- a place the room does not have, or somebody with no spot in it."""
    steps = sorted(set(steps_place) | set(steps_who))
    if not steps:
        return ""
    names = (f"Step {steps[0]}" if len(steps) == 1 else
             "Steps " + ", ".join(str(i) for i in steps[:-1]) + f" and {steps[-1]}")
    one = len(steps) == 1
    if not steps_who:
        why = (f"{'it goes' if one else 'they go'} to a place this room does not have")
    elif not steps_place:
        why = (f"whoever does {'it' if one else 'them'} has no spot in this room")
    else:
        why = "a place or a person in them is not in this room"
    return f"{names} {'is' if one else 'are'} not drawn: {why}"


def wrap_width(raw):
    """The dialogue auto-wrap budget over the OPEN doc — the raw-dict twin of ``build._wrap_width``
    (mirror-fenced) so the storyboard's say lines wrap exactly like the game will. ``None`` = off."""
    from ..content import text as _text
    dl = (raw or {}).get("dialogue")
    w = dl.get("wrap", _text.DEFAULT_WRAP_WIDTH) if isinstance(dl, dict) else _text.DEFAULT_WRAP_WIDTH
    if w is False or w == 0:
        return None
    if w is True:
        return _text.DEFAULT_WRAP_WIDTH
    try:
        return float(w)
    except (TypeError, ValueError):            # a garbage value: validate() reports it; wrap sanely
        return _text.DEFAULT_WRAP_WIDTH


def say_as_built(speaker, text) -> str:
    """The line the BUILD hands its wrapper for a say/open step (the build's text pass:
    ``with_speaker(step.speaker, text)``, then ``wrap_text``): the speaker's name line, the curly
    quotes, ``{colour}`` markup expanded to zero-width tags. The step editor's preview and the
    storyboard strip both wrap THIS, so neither can show a line the game will not."""
    from ..content import text as _text
    return _text.with_speaker(speaker or None, "" if text is None else str(text))


# --------------------------------------------------------------------- stage / storyboard
def stage_model(raw, scene_idx: int) -> dict:
    """The CHEAP stage lane: what the canvas can draw from the raw dict alone — no walkmesh, no
    FieldProject, never raises, safe on the GUI thread per keystroke. A half-typed scene renders:
    an unresolvable movement target drops its leg and is COUNTED (``unresolved``) so the canvas
    says "2 targets unresolved" instead of lying by omission. Routing, approach offsets and
    verdicts belong to the worker lanes (:func:`storyboard` / :func:`stage_verdicts`)."""
    raw = raw or {}
    blocks = _blocks(raw)
    b = blocks[scene_idx] if 0 <= scene_idx < len(blocks) else {}
    cast = ([str(a) for a in b["actors"]] if isinstance(b.get("actors"), list) else [])

    def _xz(v):
        if isinstance(v, (list, tuple)) and len(v) >= 2:
            try:
                return (int(v[0]), int(v[1]))
            except (TypeError, ValueError):
                return None
        return None

    pl = raw.get("player")
    player = _xz(pl.get("spawn")) if isinstance(pl, dict) else None
    npcs, faces = {}, {}
    if isinstance(pl, dict):
        faces[PLAYER] = face_byte(pl.get("face"))
    for n in raw.get("npc") or []:
        if isinstance(n, dict) and n.get("name") and _xz(n.get("pos")):
            npcs[str(n["name"])] = _xz(n["pos"])
            faces[str(n["name"])] = face_byte(n.get("face"))
    markers = []
    for m in raw.get("marker") or []:
        if isinstance(m, dict) and m.get("name") and _xz(m.get("pos")):
            x, z = _xz(m["pos"])
            markers.append({"name": str(m["name"]), "x": x, "z": z})
    reg = {}
    if player:
        reg["player"] = reg["spawn"] = player
    reg.update(npcs)
    reg.update({mm["name"]: (mm["x"], mm["z"]) for mm in markers})   # markers WIN a clash (registry order)

    cast_rows = []
    for name in cast:
        p = player if name == "player" else npcs.get(name)
        cast_rows.append({"name": name, "x": (p[0] if p else None), "z": (p[1] if p else None),
                          "is_player": name == "player", "placed": p is not None,
                          "face": faces.get(name)})   # the facing they start with (None = not set)
    obstacles = [{"name": nm, "x": p[0], "z": p[1]} for nm, p in npcs.items() if nm not in cast]
    # solid props and chests: a walk must clear them too (build._walk_obstacles); crowding owns which are solid
    from .. import crowding as _crowding
    solids = [{"name": lb, "x": int(xz[0]), "z": int(xz[1])} for _k, lb, xz in _crowding.placed_solids(raw)]

    def _pt(v):
        if isinstance(v, str):
            nm = v[1:] if v.startswith("@") else v
            return reg.get(nm)
        return _xz(v)

    legs, turns, unresolved = [], [], 0
    no_place, no_who = [], []                     # the steps not drawn, by why (undrawn_words)
    steps = b.get("steps") if isinstance(b.get("steps"), list) else []
    pos = {c["name"]: (c["x"], c["z"]) for c in cast_rows if c["placed"]}
    sole = cast[0] if len(cast) == 1 else None
    for i, s in enumerate(steps):
        if not isinstance(s, dict):
            continue
        kk = _forms.step_key(s)
        if kk in ("turn", "face_player"):          # where the actor stands THEN, and the way they turn
            actor = s.get("actor") or sole
            if actor in pos:
                at = pos[actor]
                tgt = pos.get(PLAYER) or player
                face = (face_byte(s.get("turn")) if kk == "turn" else
                        facing_toward(tgt[0] - at[0], tgt[1] - at[1]) if tgt else None)
                if face is not None:
                    turns.append({"actor": actor, "step": i, "x": at[0], "z": at[1], "face": face})
            continue
        if kk not in ("walk", "path", "teleport"):
            continue
        actor = s.get("actor") or sole
        if actor not in pos:
            unresolved += 1
            no_who.append(i)
            continue
        if kk == "path":
            pts = ([_pt(x) for x in s["path"]] if isinstance(s.get("path"), list) else [])
            if pts and all(p is not None for p in pts):
                legs.append({"actor": actor, "step": i, "kind": "path", "points": [pos[actor]] + pts})
                pos[actor] = pts[-1]
            else:
                unresolved += 1
                no_place.append(i)
        else:
            p = _pt(s.get(kk))
            if p is None:
                unresolved += 1
                no_place.append(i)
                continue
            legs.append({"actor": actor, "step": i, "kind": kk, "points": [pos[actor], p]})
            pos[actor] = p
    kind, npc, _bubble = start_state(b)
    zone = None
    if kind in ("walk", "press"):
        pts = [_xz(p) for p in (b["trigger"].get("zone") or [])] if isinstance(b.get("trigger"), dict) else []
        zone = [p for p in pts if p is not None] or None
    trigger = {"kind": kind, "npc": npc or None, "zone": zone}
    return {"trigger": trigger,
            "markers": markers, "cast": cast_rows, "obstacles": obstacles, "solids": solids, "player": player,
            "legs": legs, "turns": turns, "unresolved": unresolved,
            "undrawn": {"place": no_place, "who": no_who}}


def position_before(model, actor, step) -> "tuple | None":
    """Where ``actor`` stands when step ``step`` starts, from a :func:`stage_model`: their start
    post, moved by every leg of theirs the model drew before that step. None = not placed."""
    at = next(((c["x"], c["z"]) for c in (model or {}).get("cast", [])
               if c["name"] == actor and c.get("placed")), None)
    for leg in (model or {}).get("legs", []):
        if leg["actor"] == actor and leg["step"] < step:
            at = tuple(leg["points"][-1])
    return at


# The storyboard runs on the GUI thread -- twice per edit once staging is armed (the render, then the warm
# re-judge landing) -- and resolving one animation NAME scans the whole animation catalog (~13 ms a name,
# measured). The answer is a pure function of the step's actor block and the name: the resolver
# (build._resolve_actor_animation) reads the actor's preset / archetype / model -- the [player] block for
# "player" -- and the static catalog tables, nothing else (no game path, no mod folder, no clock). So it is
# cached under exactly those inputs: another model on the actor is another key, and a refusal is kept
# with its own sentence and raised again word for word.
_ANIM_IDS: dict = {}
_ANIM_IDS_MAX = 512


def _canon(v) -> str:
    """A stable text form of a TOML value for a cache key (a dict's key order must not split a hit)."""
    if isinstance(v, dict):
        return "{" + ",".join(f"{k!r}:{_canon(x)}" for k, x in sorted(v.items(), key=lambda kv: str(kv[0]))) + "}"
    if isinstance(v, (list, tuple)):
        return "[" + ",".join(_canon(x) for x in v) + "]"
    return repr(v)


def _cached_animation_ids(steps, project, cast) -> list:
    """``steps`` with each animation NAME swapped for the clip id the build resolves it to, through
    :data:`_ANIM_IDS`. The actor is picked as :func:`build._resolve_conductor_steps` picks it (a cast of
    one tags an untagged actor step), so each name is judged against the same block. A name the build
    refuses raises its ValueError, as the build's own pass would at that step; anything else this cannot
    read stops the pass and is left to that pass, so its error stays the build's own."""
    from .. import build as _build
    npcs = project.raw.get("npc", []) if isinstance(project.raw, dict) else []
    npc_by_name = {n.get("name"): n for n in npcs if isinstance(n, dict)}
    out = list(steps)
    for i, s in enumerate(out):
        a = s.get("animation") if isinstance(s, dict) else None
        if a is None or isinstance(a, (bool, int)) or str(a).strip().isdigit():
            continue
        try:
            who = s["actor"] if "actor" in s else (cast[0] if len(cast) == 1 else None)
            npc = npc_by_name.get(who)
            key = (_canon(who), _canon(npc),
                   _canon(project.raw.get("player")) if who == "player" else "", str(a))
        except Exception:                      # noqa: BLE001 -- unreadable here: the build's pass judges it
            break
        hit = _ANIM_IDS.get(key)
        if hit is None:
            try:
                hit = ("ok", _build._resolve_actor_animation(project, who, npc, a))
            except ValueError as e:
                hit = ("refused", str(e))
            except Exception:                  # noqa: BLE001 -- not a verdict to keep: the build's pass raises it
                break
            if len(_ANIM_IDS) >= _ANIM_IDS_MAX:
                _ANIM_IDS.clear()
            _ANIM_IDS[key] = hit
        if hit[0] == "refused":
            raise ValueError(hit[1])
        out[i] = {**s, "animation": hit[1]}
    return out


def storyboard(raw, base_dir, wmesh, scene_idx: int) -> dict:
    """The BEAT-indexed storyboard (never a clock: ``say`` blocks on the player, so a seconds axis
    would be fiction — the review's §4 verdict). Worker material — deep-copies, never raises.

    Beats are the compiler's own parallel groups. Each beat carries the step indices, the first
    text line (raw — the doc wraps it for display), the movement legs, and the END-of-beat cast
    positions (chained through every earlier beat). With a walkmesh the legs are the compiler's
    routed polylines (a blocked walk becomes its real ``path``); without one they run straight,
    and the ledger says so."""
    out = {"error": "", "beats": [], "narration": False, "notes": []}
    try:
        from .. import build as _build
        from ..content import conductor as _conductor
        blocks = _blocks(raw)
        if not (0 <= scene_idx < len(blocks)):
            out["error"] = f"scene #{scene_idx} does not exist"
            return out
        b = blocks[scene_idx]
        cast = ([str(a) for a in b["actors"]] if isinstance(b.get("actors"), list) else [])
        out["narration"] = not cast
        steps = b.get("steps") if isinstance(b.get("steps"), list) else []
        project = _build.FieldProject(copy.deepcopy(raw), base_dir)
        if cast:
            try:
                steps = _cached_animation_ids(steps, project, cast)   # the names, once (GUI thread)
                steps = _build._resolve_conductor_steps(steps, project, cast=cast, walkmesh=wmesh,
                                                        beat=_build._scene_beat(b))
            except ValueError as e:            # a half-typed scene is the NORMAL case here
                out["error"] = str(e)
                return out
        npc_by_name = {n.get("name"): n for n in project.raw.get("npc", [])}
        pos, facing = {}, {}
        for name in cast:
            anpc = (_build._pseudo_player_npc(project) if name == "player"
                    else npc_by_name.get(name))
            if anpc and anpc.get("pos"):
                pos[name] = (int(anpc["pos"][0]), int(anpc["pos"][1]))
                facing[name] = face_byte(anpc.get("face"))
        _pl = _build._pseudo_player_npc(project) if "player" not in cast else None
        player_at = ((int(_pl["pos"][0]), int(_pl["pos"][1]))
                     if _pl and _pl.get("pos") else None)

        def _look(actor, a, b):                    # a walker ends up facing the way they came in
            f = facing_toward(b[0] - a[0], b[1] - a[1])
            if f is not None:
                facing[actor] = f
        safe = [s if isinstance(s, dict) else {} for s in steps]
        for gk, grp in enumerate(_conductor.group_parallel(safe)):
            say, say_who, say_spk, legs = None, "", None, []
            for i, s in grp:
                kk = _forms.step_key(s)
                if kk in _forms.TEXT_STEPS and say is None:
                    say = s.get(kk)
                    say_who = s.get("speaker") or s.get("actor") or ""
                    say_spk = s.get("speaker")     # what the build attributes the line with
                actor = s.get("actor")
                if not actor or actor not in pos:
                    continue
                if kk == "teleport" and isinstance(s.get("teleport"), (list, tuple)):
                    p = (int(s["teleport"][0]), int(s["teleport"][1]))
                    legs.append({"actor": actor, "step": i, "kind": "teleport",
                                 "points": [pos[actor], p]})
                    pos[actor] = p
                elif kk == "walk" and isinstance(s.get("walk"), (list, tuple)):
                    p = (int(s["walk"][0]), int(s["walk"][1]))
                    legs.append({"actor": actor, "step": i, "kind": "walk",
                                 "points": [pos[actor], p], "follow": bool(s.get("follow"))})
                    _look(actor, pos[actor], p)
                    pos[actor] = p
                elif kk == "path" and isinstance(s.get("path"), list) and s["path"]:
                    pts = [(int(p[0]), int(p[1])) for p in s["path"]]
                    legs.append({"actor": actor, "step": i, "kind": "path",
                                 "points": [pos[actor]] + pts})
                    _look(actor, ([pos[actor]] + pts)[-2], pts[-1])
                    pos[actor] = pts[-1]
                elif kk == "turn":
                    f = face_byte(s.get("turn"))
                    if f is not None:
                        facing[actor] = f
                elif kk == "face_player":
                    tgt = pos.get("player") or player_at
                    if tgt and actor != "player":
                        _look(actor, pos[actor], tgt)
            out["beats"].append({"k": gk, "step_idxs": [i for i, _s in grp],
                                 "say": say, "say_actor": say_who, "say_speaker": say_spk,
                                 "positions": dict(pos), "legs": legs,
                                 "facing": {n: f for n, f in facing.items() if f is not None}})
        # THE HONESTY LEDGER -- on the strip's face, not in a docstring.
        out["notes"] = [
            "One moment at a time, with no clock: a line waits for the player to close it, so "
            "seconds would be made up.",
            "A walk is drawn corner to corner along its route. In the game it is one smooth path.",
            "@player stands at the player's start here. In the game the player is wherever they "
            "walked to.",
            "A short arrow is the way someone faces after a turn or a walk. An animation can turn "
            "them too.",
        ]
        if wmesh is None and cast:
            out["notes"].insert(1, "The room's floor is not read yet, so walks are drawn straight "
                                   "(Check routes them).")
    except Exception as e:                     # noqa: BLE001 -- worker material must never raise
        out["error"] = f"Could not build the storyboard -- {e}"
    return out


def stage_verdicts(raw, base_dir, wmesh) -> list:
    """PAINTABLE staging verdicts: the same legs, the same sentences as :func:`check_staging`
    (parity-fenced), but with the leg geometry attached so the canvas can draw the failure where
    it happens — jam-style. The chaining below is ``build._validate_cutscene_movement``'s own
    (follow-skip, teleport repositioning, per-path-leg checks), driven leg by leg to capture
    ``(a, b)`` per sentence. Never raises; an unresolvable scene contributes nothing (that is
    ``StagingResult.skipped``'s job to report)."""
    if wmesh is None:
        return []
    out = []
    try:
        from .. import build as _build
        project = _build.FieldProject(copy.deepcopy(raw), base_dir)
        npc_by_name = {n.get("name"): n for n in project.raw.get("npc", [])}
        blocks = _forms.all_blocks(project.raw.get("cutscene"))
        for ci, cs in enumerate(blocks):
            lbl = "[cutscene]" if len(blocks) == 1 else f"[cutscene] #{ci}"
            cast = [str(a) for a in (cs.get("actors") or [])]
            if not cast:
                continue
            beat = _build._scene_beat(cs)
            try:
                steps = _build._resolve_conductor_steps(cs.get("steps", []), project, cast=cast,
                                                        walkmesh=wmesh, beat=beat)
            except ValueError:
                continue
            for name in cast:
                anpc = (_build._pseudo_player_npc(project) if name == "player"
                        else npc_by_name.get(name))
                if not anpc or not anpc.get("pos"):
                    continue
                pos = (int(anpc["pos"][0]), int(anpc["pos"][1]))
                for k, s in enumerate(steps):
                    if s.get("actor") != name:
                        continue
                    if "teleport" in s:
                        pos = (int(s["teleport"][0]), int(s["teleport"][1]))
                    elif "walk" in s:
                        tgt = (int(s["walk"][0]), int(s["walk"][1]))
                        if s.get("follow"):    # an engine follow ends ON CONTACT -- can't stall
                            pos = tgt
                            continue
                        w = []
                        _build._check_walk_leg(project, wmesh, k, pos, tgt, name, w, beat, lbl)
                        out.extend({"scene": ci, "step": k, "actor": name,
                                    "a": pos, "b": tgt, "text": t} for t in w)
                        pos = tgt
                    elif "path" in s:
                        for wp in s["path"]:
                            tgt = (int(wp[0]), int(wp[1]))
                            w = []
                            _build._check_walk_leg(project, wmesh, k, pos, tgt, name, w, beat, lbl)
                            out.extend({"scene": ci, "step": k, "actor": name,
                                        "a": pos, "b": tgt, "text": t} for t in w)
                            pos = tgt
    except Exception:                          # noqa: BLE001 -- the paint lane must never raise
        return []
    return out


# --------------------------------------------------------------------------- ops
# Every op mutates ``raw`` in place and returns the undo-step label (the behaviorscan idiom).
# Index errors are PROGRAMMING errors -- the doc owns its indices -- so they raise, not soften.

_SCENE_MINT = {"steps": [{"say": "A new scene."}]}   # narration, runnable as-is; add a cast to stage it


def add_scene(raw, flag=None) -> str:
    """Append a scene. Owns the dict→list promotion — a singleton [cutscene] becomes the first
    block of a [[cutscene]] dispatch the moment a second scene exists. ``flag``: the once-flag to
    write into the new scene (the shell's pick -- a stored number does not move when a scene is
    added or removed); None leaves it to the build."""
    cur = raw.get("cutscene")
    block = copy.deepcopy(_SCENE_MINT)
    if flag is not None:
        block["flag"] = int(flag)
    if cur is None:
        raw["cutscene"] = [block]              # a LIST from birth: the next add is a plain append
    elif isinstance(cur, dict):
        raw["cutscene"] = [cur, block]         # the dispatch is born here
    else:
        cur.append(block)
    return "add cutscene scene"


def duplicate_scene(raw, k: int, flag_fn=None) -> str:
    cur = raw.get("cutscene")
    if isinstance(cur, dict):
        if k != 0:
            raise IndexError(k)
        raw["cutscene"] = cur = [cur]
    dup = copy.deepcopy(cur[k])
    # a pinned once-flag is the scene's OWN bit: shared, whichever scene plays first sets it and
    # the other never plays. The copy never keeps it. ``flag_fn(index of the copy)`` (the shell's
    # pick) gives it one of its own; without one it goes without and the build numbers it.
    pinned = dup.pop("flag", None) is not None
    cur.insert(k + 1, dup)
    own = flag_fn(k + 1) if (flag_fn is not None and dup.get("once", True)) else None
    if own is not None:
        dup["flag"] = int(own)
    return (f"duplicate cutscene scene #{k}"
            + (" (the copy has a once-flag of its own)" if own is not None
               else " (the copy does not keep its once-flag)" if pinned else ""))


def delete_scene(raw, k: int) -> str:
    """Delete ONE scene (never the section behind a singular label — the A4 lesson); the emptied
    section is dropped so no bare [[cutscene]] litter survives."""
    cur = raw.get("cutscene")
    if isinstance(cur, dict):
        if k != 0:
            raise IndexError(k)
        del raw["cutscene"]
        return "delete cutscene scene #0"
    cur.pop(k)
    if not cur:
        del raw["cutscene"]
    return f"delete cutscene scene #{k}"


def apply_scene_settings(raw, k: int, entity: dict, managed) -> str:
    """Fold the settings card into scene ``k``: every ``managed`` key is authoritative from
    ``entity`` (absent = pop), everything else (steps, keys the card doesn't own) is preserved."""
    b = _block(raw, k)
    for key in managed:
        if key in entity:
            b[key] = entity[key]
        else:
            b.pop(key, None)
    return f"edit cutscene scene #{k}"


# ----------------------------------------------------------------- how a scene starts
ZONE_HALF = 150                                # a new zone: a square this far each way from its middle


def default_zone(raw) -> list:
    """Where a scene's new zone starts: a square ZONE_HALF each way around the middle of the room's
    markers and NPCs -- or, with none, a little in front of the player's start (never on it: a walk
    zone under the spot the player arrives on starts its scene as they arrive). The author drags the
    corners from there, on the stage."""
    pts = []
    for key in ("marker", "npc"):
        for e in (raw or {}).get(key) or []:
            p = e.get("pos") if isinstance(e, dict) else None
            if isinstance(p, (list, tuple)) and len(p) >= 2:
                pts.append((float(p[0]), float(p[1])))
    if pts:
        cx, cz = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    else:
        sp = ((raw or {}).get("player") or {}).get("spawn")
        cx, cz = ((float(sp[0]), float(sp[1]) + 3 * ZONE_HALF)
                  if isinstance(sp, (list, tuple)) and len(sp) >= 2 else (0.0, 0.0))
    cx, cz, h = int(round(cx)), int(round(cz)), ZONE_HALF
    return [[cx - h, cz + h], [cx + h, cz + h], [cx + h, cz - h], [cx - h, cz - h]]


def set_scene_start(raw, k: int, kind: str, npc: str = "", bubble: bool = False) -> str:
    """Scene ``k`` starts as ``kind`` (:data:`START_KINDS`): "load" takes its trigger away; "talk" waits
    for ``npc``; "walk" / "press" wait in a zone -- the zone it has, or :func:`default_zone` for one
    that had none (a zone switched between walk and press keeps its corners). ``bubble`` rides a press
    zone only. Returns the undo label."""
    if kind not in START_KINDS:
        raise ValueError(f"a scene starts as one of {START_KINDS}, not {kind!r}")
    b = _block(raw, k)
    old = b.get("trigger") if isinstance(b.get("trigger"), dict) else {}
    if kind == "load":
        b.pop("trigger", None)
    elif kind == "talk":
        b["trigger"] = {"npc": str(npc)}
    else:
        zone = old.get("zone") if isinstance(old.get("zone"), list) else default_zone(raw)
        trig = {"zone": zone}
        if kind == "press":
            trig["on"] = "press"
            if bubble:
                trig["bubble"] = True
        b["trigger"] = trig
    return f"start cutscene scene #{k}"


def set_zone_point(raw, k: int, j: int, x, z) -> str:
    """Corner ``j`` of scene ``k``'s zone moves to ``(x, z)`` (whole units, as every stage drag)."""
    zone = _block(raw, k)["trigger"]["zone"]
    zone[j] = [int(round(x)), int(round(z))]
    return f"move cutscene scene #{k} zone corner {j}"


def start_note(raw, k: int, kind: str, npc: str = "") -> tuple:
    """What the card says under "Starts", as ``(words, state)`` (state "" or "warn"): what the choice
    means, or the build's refusal of it in plain words -- a scene that waits needs a cast, a field holds
    at most 8 of them, the talk needs one of the room's NPCs."""
    from ..content import conductor as _conductor
    if kind == "load":
        return ("", "")
    blocks = _blocks(raw)
    b = blocks[k] if 0 <= k < len(blocks) else {}
    if not (isinstance(b.get("actors"), list) and b["actors"]):
        return ("A scene that waits for the player needs someone in it: add them under "
                "\"In this scene\".", "warn")
    waiting = sum(1 for i, o in enumerate(blocks) if i != k and "trigger" in o) + 1
    if waiting > _conductor.MAX_TALK_SCENES:
        return (f"A field holds at most {_conductor.MAX_TALK_SCENES} scenes that wait for the player "
                f"(this would be {waiting}).", "warn")
    if kind == "talk":
        if not npc:
            return ("Pick who the player talks to.", "warn")
        return (f"Until it plays, and once it has, {cast_words(npc)} says their own line.", "")
    if kind == "walk":
        return ("It starts the moment the player walks into its zone. Drag the zone's corners on the "
                "stage.", "")
    return ("It starts when the player presses the action button in its zone. Drag the zone's "
            "corners on the stage.", "")


# ----------------------------------------------------------------- the cast strip
PLAYER = "player"                              # the cast name that means the player's own character


def cast_label(name) -> str:
    """A cast name as the strip shows it: the magic word ``player`` reads "The player"."""
    return "The player" if str(name) == PLAYER else str(name)


def cast_words(name) -> str:
    """:func:`cast_label` for the middle of a sentence or a button ("Add the player"): the player's
    label opens with a capital that belongs only at the start of one."""
    return "the player" if name == PLAYER else cast_label(name)


def _npc_names(raw) -> list:
    """Every ``[[npc]]`` name of the doc, author order, no repeats. Pass the MERGED doc."""
    out = []
    for n in (raw or {}).get("npc") or []:
        if isinstance(n, dict) and n.get("name") and str(n["name"]) not in out:
            out.append(str(n["name"]))
    return out


def cast_rows(raw, k: int) -> list:
    """The cast strip's model for scene ``k``: one row per name the scene drives, in the order
    the file holds them. ``known`` is False for a name that is no ``[[npc]]`` of this field (the
    PROBLEMS lane says so in a sentence; the strip marks the chip). Never raises."""
    blocks = _blocks(raw)
    b = blocks[k] if 0 <= k < len(blocks) else {}
    cast = [str(a) for a in b["actors"]] if isinstance(b.get("actors"), list) else []
    npcs = set(_npc_names(raw))
    return [{"name": nm, "label": cast_label(nm), "is_player": nm == PLAYER,
             "known": nm == PLAYER or nm in npcs} for nm in cast]


def cast_candidates(raw, k: int) -> list:
    """Who can still join scene ``k``: the player first, then each ``[[npc]]`` of the field that
    is not in the scene yet -- ``[(name, label)]``. Pass the MERGED doc. Never raises."""
    have = {r["name"] for r in cast_rows(raw, k)}
    return [(nm, cast_label(nm)) for nm in [PLAYER] + _npc_names(raw) if nm not in have]


def add_cast(raw, k: int, name: str) -> str:
    """Put ``name`` into scene ``k``'s cast (at the end; a name already there is left alone)."""
    b = _block(raw, k)
    cast = b.get("actors") if isinstance(b.get("actors"), list) else []
    if name not in cast:
        b["actors"] = [*cast, name]
    return f"add {cast_label(name)} to cutscene scene #{k}"


def remove_cast(raw, k: int, name: str) -> str:
    """Take ``name`` out of scene ``k``'s cast. The last one out leaves no ``actors`` key at all
    (a narration scene), the shape the settings card always wrote for an empty cast. Steps that
    still name the actor are kept: the PROBLEMS lane lists them, and Ctrl+Z puts the actor back."""
    b = _block(raw, k)
    cast = [a for a in (b.get("actors") if isinstance(b.get("actors"), list) else [])
            if str(a) != name]
    if cast:
        b["actors"] = cast
    else:
        b.pop("actors", None)
    return f"remove {cast_label(name)} from cutscene scene #{k}"


def step_targets(raw, actor=None) -> list:
    """The places a walk / teleport / route step can name -- ``[(value, label)]`` -- in the order
    an author reaches for them: the field's marks, the other characters, the player. The names are
    exactly :func:`_target_names`' (the build's position registry), so a pick never writes a name
    the build cannot resolve. ``actor``: whose step it is; nobody walks to themself. Pass the
    MERGED doc."""
    names = _target_names(raw)
    out = []
    for m in (raw or {}).get("marker") or []:
        if isinstance(m, dict) and str(m.get("name")) in names:
            row = (str(m["name"]), f"{m['name']} (mark)")
            if row not in out:
                out.append(row)
    marks = {v for v, _lab in out}
    for nm in _npc_names(raw):
        if nm in names and nm != actor and nm not in marks:
            out.append((nm, f"{nm} (where they start)"))
    if PLAYER in names and actor != PLAYER:
        out.append(("@" + PLAYER, "The player"))
    return out


# The facing byte a turn step takes, as the eight directions an author thinks in. The byte is the
# game's own compass (0 faces the camera, growing clockwise seen from above): the laying-out
# skill's table, and forms.STEP_HELP["turn"] says the four cardinals in the same words.
TURN_CHOICES = (
    (0, "South, toward the camera (0)"), (32, "South-west (32)"), (64, "West (64)"),
    (96, "North-west (96)"), (128, "North, away from the camera (128)"),
    (160, "North-east (160)"), (192, "East (192)"), (224, "South-east (224)"),
)


_TURN_SHORT = {0: "south", 32: "south-west", 64: "west", 96: "north-west", 128: "north",
               160: "north-east", 192: "east", 224: "south-east"}


def face_byte(v) -> "int | None":
    """A facing value as the 0-255 number, or None for anything that is not one."""
    if isinstance(v, bool):
        return None
    if isinstance(v, str) and v.strip().lstrip("-").isdigit():
        v = int(v.strip())
    return int(v) % 256 if isinstance(v, int) else None


def turn_name(v) -> str:
    """A facing number as a row says it: "north (128)" for the eight directions, the bare number
    for any other, the value as typed for what is no number."""
    b = face_byte(v)
    return f"{_TURN_SHORT[b]} ({b})" if b in _TURN_SHORT else str(v if b is None else b)


def facing_vector(byte) -> tuple:
    """The world ``(dx, dz)`` unit a facing number looks along: 0 = south (-z, toward the camera),
    64 = west (-x), 128 = north (+z), 192 = east (+x) -- the laying-out skill's compass."""
    t = (int(byte) % 256) * math.tau / 256
    return (-math.sin(t), -math.cos(t))


def facing_toward(dx, dz) -> "int | None":
    """The facing number that looks along world ``(dx, dz)`` (:func:`facing_vector`'s inverse);
    None for no direction at all."""
    if not dx and not dz:
        return None
    return round(math.atan2(-dx, -dz) * 256 / math.tau) % 256


def who_choices(raw, k: int) -> list:
    """Who a step of scene ``k`` can be given to -- ``[(name, in_scene)]``: the scene's own cast
    first, then everyone else of the room (the player, each ``[[npc]]``), who joins the scene when
    a step is given to them. Pass the MERGED doc. Never raises."""
    return ([(r["name"], True) for r in cast_rows(raw, k)]
            + [(nm, False) for nm, _lab in cast_candidates(raw, k)])


# ------------------------------------------------------------- the room's outline
def floor_edges(wmesh) -> list:
    """The walls of a loaded walkmesh as ``[((x, z), (x, z)), ...]`` -- the edges a walker cannot
    cross, in the frame positions are written in (the staging check judges walks against this same
    mesh). Seams between floors are not walls and are left out (``routes.mesh_boundary_edges``).
    Never raises: a mesh it cannot read has no outline."""
    try:
        from ..scene import routes as _routes
        return [((float(a[0]), float(a[1])), (float(b[0]), float(b[1])))
                for a, b in _routes.mesh_boundary_edges(wmesh)]
    except Exception:                          # noqa: BLE001 -- no outline is the honest answer
        return []


def load_floor(toml_path, flag_names=None):
    """The stage's floor lane: read the SAVED field's walkmesh and return ``(edges, "")`` or
    ``([], why)``. Worker material, the same disk read as the staging check's (and the same two
    truths: the floor is the saved file's, the steps the open document's). Never raises."""
    try:
        wmesh, err = load_walkmesh(toml_path, flag_names)
    except Exception as e:                     # noqa: BLE001 -- the message is the teaching
        return [], str(e)
    if wmesh is None:
        return [], err
    return floor_edges(wmesh), ""


def load_floor_mesh(toml_path, flag_names=None):
    """:func:`load_floor`, keeping the walkmesh it read: ``(edges, wmesh)`` -- ``([], None)`` when
    there is none. The stage routes its walks on that mesh (:func:`routed_walks`). Never raises."""
    try:
        wmesh, _err = load_walkmesh(toml_path, flag_names)
    except Exception:                          # noqa: BLE001 -- no floor is the honest answer
        return [], None
    if wmesh is None:
        return [], None
    return floor_edges(wmesh), wmesh


def routed_walks(raw, base_dir, wmesh, scene_idx: int) -> dict:
    """``{step: [(x, z), ...]}`` for every walk of the scene the BUILD sends around something (a
    wall, somebody standing in the way): the polyline it compiles, start included. A walk it leaves
    straight is not in the dict, and neither is anything without a walkmesh or in a scene the build
    cannot resolve yet (the stage then draws its legs straight, as before).

    The storyboard's own lane (:func:`storyboard`), so the two views of a scene cannot disagree: the
    setup stage drew a walk straight through a wall the storyboard walked around. Never raises."""
    if wmesh is None:
        return {}
    board = storyboard(raw, base_dir, wmesh, scene_idx)   # (a scene it cannot resolve has no beats)
    blocks = _blocks(raw)
    steps = blocks[scene_idx].get("steps") if 0 <= scene_idx < len(blocks) else None
    steps = steps if isinstance(steps, list) else []
    out = {}
    for beat in board.get("beats") or []:
        for leg in beat.get("legs") or []:
            i = leg.get("step")
            authored = steps[i] if isinstance(i, int) and 0 <= i < len(steps) else None
            if (leg.get("kind") == "path" and len(leg.get("points") or ()) > 2
                    and isinstance(authored, dict) and "walk" in authored):
                out[i] = [(int(p[0]), int(p[1])) for p in leg["points"]]
    return out


def add_step(raw, k: int, at: int, step: dict) -> str:
    b = _block(raw, k)
    st = b.setdefault("steps", [])
    st.insert(max(0, min(int(at), len(st))), step)
    return "add cutscene step"


def update_step(raw, k: int, i: int, step: dict, managed=()) -> str:
    """Rewrite step ``i``. ``managed`` keys are authoritative from ``step`` (absent = pop, so the
    editor can CLEAR a speaker); action keys are replaced wholesale (a step has exactly one);
    everything else the editor does not know is PRESERVED — the old form's extras rule, with the
    editor now owning more keys."""
    st = _block(raw, k)["steps"]
    old = st[i] if isinstance(st[i], dict) else {}
    keep = {kk: vv for kk, vv in old.items()
            if kk not in _forms.STEP_KIND and kk not in managed}
    st[i] = {**keep, **step}
    return "edit cutscene step"


def remove_step(raw, k: int, i: int) -> str:
    _block(raw, k)["steps"].pop(i)
    return "remove cutscene step"


def move_step(raw, k: int, i: int, delta: int) -> str:
    st = _block(raw, k)["steps"]
    j = i + (1 if delta > 0 else -1)
    if not (0 <= i < len(st)) or not (0 <= j < len(st)):
        raise IndexError(j)                    # the doc disables the button at the boundary
    st[i], st[j] = st[j], st[i]
    return "reorder cutscene steps"


def move_step_to(raw, k: int, i: int, j: int) -> str:
    """Move step ``i`` so it lands at index ``j`` (a drag in the step list: one edit, one undo)."""
    st = _block(raw, k)["steps"]
    if not (0 <= i < len(st)) or not (0 <= j < len(st)):
        raise IndexError(j)
    st.insert(j, st.pop(i))
    return "reorder cutscene steps"


def duplicate_step(raw, k: int, i: int) -> str:
    st = _block(raw, k)["steps"]
    st.insert(i + 1, copy.deepcopy(st[i]))
    return "duplicate cutscene step"


def set_step_target(raw, k: int, i: int, x, z, waypoint=None) -> str:
    """The stage-drop lane: aim step ``i``'s movement target at ``(x, z)``. A NAMED target
    (marker / @player) becomes the literal coordinate — the label says so, because that edit
    changes MEANING (the step no longer tracks the name)."""
    s = _block(raw, k)["steps"][i]
    kk = _forms.step_key(s)
    x, z = int(round(x)), int(round(z))
    if waypoint is not None:
        if kk != "path":
            raise ValueError(f"step {i} is {kk!r}, not a path")
        was = s["path"][int(waypoint)]
        s["path"][int(waypoint)] = [x, z]
        lbl = f"move path point {int(waypoint)} of step {i} to ({x}, {z})"
        return lbl + (f' (was "{was}")' if isinstance(was, str) else "")
    if kk not in ("walk", "teleport"):
        raise ValueError(f"step {i} is {kk!r}, not a movement step")
    was = s[kk]
    s[kk] = [x, z]
    lbl = f"aim {kk} step {i} at ({x}, {z})"
    return lbl + (f' (was "{was}")' if isinstance(was, str) else "")


def insert_path_point(raw, k: int, i: int, j: int) -> str:
    """Insert a waypoint after point ``j`` (the midpoint toward the next point, or +64u on x at
    the tail). A NAMED point refuses with a reason — there is no midpoint toward a name."""
    pts = _block(raw, k)["steps"][i]["path"]
    p = pts[j]
    if not (isinstance(p, (list, tuple)) and len(p) >= 2):
        raise ValueError(f"path point {j} is a name ({p!r}) -- aim it at coords first, then split")
    q = pts[j + 1] if j + 1 < len(pts) else None
    if isinstance(q, (list, tuple)) and len(q) >= 2:
        np = [(int(p[0]) + int(q[0])) // 2, (int(p[1]) + int(q[1])) // 2]
    else:
        np = [int(p[0]) + 64, int(p[1])]
    pts.insert(j + 1, np)
    return f"insert a path point after {j} in step {i}"


def delete_path_point(raw, k: int, i: int, j: int) -> str:
    pts = _block(raw, k)["steps"][i]["path"]
    if len(pts) <= 1:
        raise ValueError("a path needs at least one point -- delete the step instead")
    pts.pop(j)
    return f"delete path point {j} of step {i}"
