"""Regenerate ``_npcparams.py`` -- the per-model NPC OBJECT params (animset / head-focus / logical-size /
movement clips) that :func:`ff9mapkit.content.npc.build_npc_init` uses to emit a byte-faithful standing NPC
for ANY model, not just moogles.

We scan every real field's ``.eb`` for non-player object entries (those WITHOUT ``DefinePlayerCharacter``),
read each one's Init -- ``SetModel`` (model + animset), ``SetObjectLogicalSize``, ``SetHeadFocusMask``, and
the five movement-anim setters (ops 0x33/0x34/0x35/0x7A/0x7B) -- and bake, per model, the MODAL (most common)
value of each. Only ``GEO_NPC_*`` / ``GEO_MON_*`` models with a COMPLETE set (animset + head-focus +
logical-size + five clips) are kept: those are the real standing-NPC/creature rigs. Party (``GEO_MAIN``) and
accessory (``GEO_ACC``) models are excluded -- party characters are the player's job and accessories are
props (their own ``inject_prop`` path), so they must not drive generic NPC synthesis.

THE SECOND TABLE, ``HEAD_HEIGHTS``, is the head height alone (``SetModel``'s second argument, which hangs the
speech window) for every model a built-in preset names (``archetypes.names()``), party members and named
characters included. Here the PLAYER's entries vote too, since a party member mostly appears as the player. It
holds nothing else on purpose: head focus, collision size or clips for these models would change walks and
poses in rooms that are already built.

Provenance: the output is DERIVED METADATA (model ids + small ints only -- no Square-Enix bytes), exactly
like ``_modeldb`` / ``_animdb``. Run with the install reachable (``$FF9_GAME_PATH`` or run from the game dir):

    python -m ff9mapkit._regen_npcparams
"""
from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path

from ._regen_stamp import stamp_line

# op -> the movement-clip slot it sets (the from-scratch Init's five setters, in ANIM_ORDER)
_ANIM_OPS = {0x33: "stand", 0x34: "walk", 0x35: "run", 0x7A: "left", 0x7B: "right"}
_SLOTS = ("stand", "walk", "run", "left", "right")


def _field_scripts() -> list:
    """Every real field's parsed ``.eb``, in field-table order."""
    from . import extract
    from .eb import EbScript

    bundle = extract.EventBundle()
    out = []
    for fid in extract.ID_TO_FBG:
        eb_bytes = bundle.eb_for_id(fid)
        if not eb_bytes:
            continue
        try:
            out.append(EbScript.from_bytes(eb_bytes))
        except Exception:                                  # noqa: BLE001 -- a field we can't parse: skip
            continue
    return out


def _preset_models() -> set:
    """The model id of every built-in preset (``zidane`` has none of its own: it keeps the player's)."""
    from . import archetypes
    return {int(m) for m in (archetypes.resolve(n)[0] for n in archetypes.names()) if m is not None}


def _head_votes(scripts, models) -> dict:
    """``{model: Counter(head height)}`` over the object Inits of ``scripts``, the player's included. An object
    votes once for each literal (model, height) its Init sets; a computed argument is no vote."""
    votes: dict = defaultdict(Counter)
    for eb in scripts:
        for e in eb.entries:
            f0 = None if e.empty else e.func_by_tag(0)
            if f0 is None:
                continue
            seen = {(i.imm(0), i.imm(1)) for i in eb.instrs(f0) if i.op == 0x2F}
            for model, height in seen:
                if height is not None and model in models:
                    votes[int(model)][int(height)] += 1
    return votes


def _modal_height(c: Counter) -> int:
    """The most common head height; a tie goes to the TALLER one, which keeps the window off the face."""
    return max(c.items(), key=lambda kv: (kv[1], kv[0]))[0]


def _scan(scripts) -> dict:
    """``{model: {animset, head_focus, logical_size, anims}}`` -- the modal real-NPC params per model."""
    from ._modeldb import MODELS

    acc: dict = defaultdict(lambda: {"animset": Counter(), "hf": Counter(), "ls": Counter(), "anims": Counter()})
    for eb in scripts:
        for e in eb.entries:
            if e.empty:
                continue
            f0 = e.func_by_tag(0)
            if f0 is None:
                continue
            ins = list(eb.instrs(f0))
            if any(i.op == 0x2C for i in ins):             # the player (DefinePlayerCharacter) -- not an NPC
                continue
            sm = next((i for i in ins if i.op == 0x2F), None)
            if sm is None:
                continue
            model, animset = int(sm.args[0]), int(sm.args[1])
            a = acc[model]
            a["animset"][animset] += 1
            ls = next((tuple(i.args) for i in ins if i.op == 0x4B), None)
            if ls:
                a["ls"][ls] += 1
            hf = next((tuple(i.args) for i in ins if i.op == 0x8B), None)
            if hf:
                a["hf"][hf] += 1
            clips = {}
            for i in ins:
                if i.op in _ANIM_OPS and _ANIM_OPS[i.op] not in clips:
                    clips[_ANIM_OPS[i.op]] = int(i.args[0])
            if len(clips) == 5:
                a["anims"][tuple(clips[s] for s in _SLOTS)] += 1

    out = {}
    for model, c in acc.items():
        name = MODELS.get(model, "")
        if not (name.startswith("GEO_NPC") or name.startswith("GEO_MON")):
            continue                                       # only real NPC / creature rigs (no party / accessory)
        if not (c["animset"] and c["hf"] and c["ls"] and c["anims"]):
            continue                                       # incomplete -> the defaults in npc.py cover it
        anims = c["anims"].most_common(1)[0][0]
        out[model] = {
            "animset": c["animset"].most_common(1)[0][0],
            "head_focus": tuple(c["hf"].most_common(1)[0][0]),
            "logical_size": tuple(c["ls"].most_common(1)[0][0]),
            "anims": {s: anims[i] for i, s in enumerate(_SLOTS)},
        }
    return out


def _render(params: dict, heads: dict, *, stamp: str) -> str:
    from ._modeldb import MODELS
    L = ['"""Auto-generated per-model NPC OBJECT params -- the canonical (modal) animset / head-focus /',
         "logical-size / movement clips real standing NPCs use, so ``content.npc.build_npc_init`` emits a",
         "byte-faithful NPC for any GEO_NPC_* / GEO_MON_* model (not just moogles). ``HEAD_HEIGHTS`` is the",
         "modal head height alone for every built-in preset's model, the player's own entries counted too.",
         "",
         "DO NOT EDIT BY HAND. Regenerate with:  python -m ff9mapkit._regen_npcparams",
         "Provenance: derived metadata (model ids + small ints), no Square-Enix bytes.",
         '"""',
         stamp,
         "",
         "NPC_PARAMS = {"]
    for model in sorted(params):
        p = params[model]
        a = p["anims"]
        L.append(f"    {model}: {{  # {MODELS.get(model, '?')}")
        L.append(f"        \"animset\": {p['animset']}, \"head_focus\": {p['head_focus']}, "
                 f"\"logical_size\": {p['logical_size']},")
        L.append(f"        \"anims\": {{\"stand\": {a['stand']}, \"walk\": {a['walk']}, \"run\": {a['run']}, "
                 f"\"left\": {a['left']}, \"right\": {a['right']}}},")
        L.append("    },")
    L.append("}")
    L += ["",
          "# model id: head height    # name, objects with that height of all objects wearing the model",
          "HEAD_HEIGHTS = {"]
    for model in sorted(heads):
        c = heads[model]
        height = _modal_height(c)
        L.append(f"    {model}: {height},    # {MODELS.get(model, '?')}, {c[height]} of {sum(c.values())}")
    L.append("}")
    L.append("")
    return "\n".join(L)


def main() -> int:
    from ._modeldb import MODELS
    scripts = _field_scripts()
    params = _scan(scripts)
    models = _preset_models()
    heads = _head_votes(scripts, models)
    dest = Path(__file__).resolve().parent / "_npcparams.py"
    dest.write_text(_render(params, heads, stamp=stamp_line("install", "_regen_npcparams.py")), encoding="utf-8", newline="\n")
    print(f"wrote {dest}  ({len(params)} models, {len(heads)} head heights)")
    for m in sorted(models - set(heads)):
        print(f"  no field script gives {MODELS.get(m, m)} a head height: its preset keeps the fallback")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
