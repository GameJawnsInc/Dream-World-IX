"""One-off: Highgale's SCRIPT.md -> story.toml (the Script tab's rung 2, studies/story-editor/PLAN.md).

    py studies/aerie-campaign/review/script_to_story.py          -> studies/aerie-campaign/story.toml

Kept as the record of how the story file was made. SCRIPT.md's tables left it at rung 3, so it reads the
SCRIPT.md of commit 666e0efd, the last that had them: ``--from <file>`` names that text, e.g. one written by
``git show 666e0efd:studies/aerie-campaign/SCRIPT.md``. From now on story.toml is the script's source, so do not run it
again over an edited story.toml: it would write SCRIPT.md's frozen text back over the edits (it refuses when
story.toml already exists, unless given --force).

What is read, and what is written by hand here:
- **Lines** are parsed from SCRIPT.md's tables (``who | does / says``), its ATE quotes and its path-talk table: a
  leading ``*...*`` / ``*(...)*`` is what the speaker does, the rest is what they say; a speaker cell in brackets is
  a narration, blackout, ATE caption, wait or stage direction. :func:`verify` then checks every row arrived word
  for word.
- **Each scene's start, gates, flags and cast** come from :data:`SCENES`, written from the scene's bullets, because
  the bullets are prose in many shapes. The bullets themselves are kept, word for word, as the scene's ``staging``
  (and its **End:** as ``ending``), so nothing the script says is lost.
"""
from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
CAMPAIGN = HERE.parent
KIT = CAMPAIGN.parents[1] / "ff9mapkit"
sys.path.insert(0, str(KIT))
from ff9mapkit import storyfile  # noqa: E402

assert Path(storyfile.__file__).resolve().is_relative_to(KIT.resolve()), storyfile.__file__
ROOM_CODES = ["M1", "M2", "M3", "M4", "P1", "P2", "P3", "P4", "P5", "P6", "G1", "G2", "G3", "G4"]  # ids 31700..31713


# The Markdown reader the first review page used (review/build_review.py before rung 3), kept here with the
# conversion it served.
def blocks(lines: list[str]) -> list[dict]:
    """The Markdown subset the script uses -> blocks: p, ul, ol, table, quote, h (a bold label line like 'M4:')."""
    out, i = [], 0
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if not s or s == "---":
            i += 1
            continue
        if s.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in re.split(r"(?<!\\)\|", lines[i].strip())[1:-1]]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            out.append({"t": "table", "head": rows[0], "rows": rows[1:]})
            continue
        if s.startswith(">"):
            paras, cur = [], []
            while i < len(lines) and lines[i].strip().startswith(">"):
                t = lines[i].strip()[1:].strip()
                if t:
                    cur.append(t)
                elif cur:
                    paras.append(" ".join(cur))
                    cur = []
                i += 1
            if cur:
                paras.append(" ".join(cur))
            out.append({"t": "quote", "paras": paras})
            continue
        m = re.match(r"(\s*)(- |\d+\. )(.*)", ln)
        if m:
            kind = "ul" if m.group(2) == "- " else "ol"
            items = []
            while i < len(lines):
                mm = re.match(r"(\s*)(- |\d+\. )(.*)", lines[i])
                if mm and (mm.group(2) == "- ") == (kind == "ul") and len(mm.group(1)) <= len(m.group(1)):
                    items.append(mm.group(3).strip())
                    i += 1
                elif items and lines[i].startswith("  ") and lines[i].strip():
                    items[-1] += " " + lines[i].strip()
                    i += 1
                else:
                    break
            out.append({"t": kind, "items": items})
            continue
        para = []
        while i < len(lines) and lines[i].strip() and not re.match(r"\s*(\||>|- |\d+\. |---$)", lines[i]):
            para.append(lines[i].strip())
            i += 1
        text = " ".join(para)
        out.append({"t": "h" if re.fullmatch(r"[A-Z][\w ()]*:", text) else "p", "text": text})
    return out


def sections(md: str, level: str) -> list[tuple[str, list[str]]]:
    """Split Markdown at headings of exactly ``level`` ('## ' or '### ') -> [(heading, body lines)]."""
    out, cur, body = [], None, []
    for ln in md.splitlines():
        if ln.startswith(level) and not ln.startswith(level + "#"):
            if cur is not None:
                out.append((cur, body))
            cur, body = ln[len(level):].strip(), []
        elif cur is not None:
            body.append(ln)
    if cur is not None:
        out.append((cur, body))
    return out

F, S = "Freya", "Steiner"
MEMBERS = [f["name"] for f in tomllib.loads((CAMPAIGN / "campaign.toml").read_text(encoding="utf-8"))["field"]]
ROOM = dict(zip(ROOM_CODES, MEMBERS))
assert ROOM["M1"] == "HG_LIFT" and ROOM["G4"] == "HG_TOWER", ROOM

PLANNED = [("HG_YARD_H", "the Drill Yard with the airship landed (31714)"),
           ("HG_SHRINE_E", "the Offering Shrine with the bridge rebuilt (31715)"),
           ("HG_GATE_E", "the Spur Gate with the palisade half down"),
           ("HG_YARD_E", "the Drill Yard with the hull being stripped")]

SIDES = [("Burmecian", "#86b4e6"), ("Alexandrian", "#f08a80")]       # the review page's colours
CHARACTERS = [   # (name, side, npc, note) -- README *Cast* for the named; the rest from the scenes
    ("Freya", "Burmecian", None, "Party. Leads at the Bells end; brings the news of Burmecia."),
    ("Ondine", "Burmecian", None, "Mother Ondine, the Abbess (M4)."),
    ("Corvin", "Burmecian", None, "Sir Corvin, Freya's old Dragon Knight teacher (M2)."),
    ("Pell", "Burmecian", "Old_Pell", "Old Pell, the lift-keeper (M1)."),
    ("Sentry", "Burmecian", None, "The lift's sentry (M1)."),
    ("Trainee", "Burmecian", None, "A young knight on the terraces (M2)."),
    ("Mother", "Burmecian", None, "A mother on the terraces (M2)."),
    ("Child", "Burmecian", None, "Her child (M2)."),
    ("Elder", "Burmecian", None, "The Elder in the Rain Hall (M3)."),
    ("Steiner", "Alexandrian", None, "Party. Leads at the Spur end; carries Garnet's pardon."),
    ("Hilde", "Alexandrian", None, "Captain Hilde Arnholt (G3). Marched on Burmecia, deserted, cut the bridge."),
    ("Lotte", "Alexandrian", None, "The lookout (G4)."),
    ("Lotte's log", "Alexandrian", None, "Lotte's logbook, read in ATE-B."),
    ("Margit", "Alexandrian", None, "Sergeant Margit, quartermaster; runs the forge (G2)."),
    ("Konrad", "Alexandrian", None, "Sir Konrad, a Knight of Pluto from before Steiner's time (G2)."),
    ("Corporal", "Alexandrian", None, "Leads the drill (G2)."),
    ("OneArm", "Alexandrian", None, "A one-armed soldier who pegs washing (G2)."),
    ("Gate Sentry", "Alexandrian", "Sentry", "The spur gate's sentry (G1, HG_GATE_E). SCRIPT.md calls him Sentry."),
    ("Watch Sentry", "Alexandrian", "Sentry", "The sentry on the Watch Steps (P6)."),
    ("Eisenhild", "Alexandrian", None, "Commander Eisenhild, leader of the loyalist hunters; the final boss."),
    ("Mobell", None, None, "Save moogle at the Bells (M2). Writes to Mothie."),
    ("Mothie", None, None, "Save moogle at the Spur (G2)."),
]
SPEAKER = {("S11", "Sentry"): "Gate Sentry", ("S24", "Sentry"): "Gate Sentry"}

# id -> start, gates, flags and parts [(label, room, cast or None for a narration scene, player)], from the bullets.
SCENES = {
    "S01": dict(requires_clear=["arrived"], sets=["arrived"], parts=[(None, "M1", ["Pell", "Sentry", S], F)]),
    "S02": dict(requires=["arrived"], requires_clear=["corvin_met"], sets=["corvin_met"],
                parts=[(None, "M2", ["Corvin", "Trainee", "Child", "Mother", S], F)]),
    "S03": dict(requires=["corvin_met"], requires_clear=["ondine_asked"], sets=["ondine_asked"],
                parts=[(None, "M4", ["Ondine", S], F)]),
    "S04": dict(requires=["ondine_asked"], requires_clear=["drip_talk"], sets=["drip_talk"],
                parts=[(None, "M3", ["Elder", S], F)]),
    "S05": dict(starts="step", zone="gust", sets=["gust_seen"], parts=[(None, "P1", [S], F)]),
    "S06": dict(requires_clear=["shrine_seen"], sets=["shrine_seen"], parts=[(None, "P3", None, F)]),
    "S07": dict(starts="press", zone="pulley", sets=["cable_found"], parts=[(None, "P3", [S], F)]),
    "S08": dict(requires_clear=["roost_seen"], sets=["roost_seen"], parts=[(None, "P5", [S], F)]),
    "S09": dict(requires=["stormroc_down"], requires_clear=["flock_gone"], sets=["flock_gone"],
                parts=[(None, "P5", [S], F)]),
    "S10": dict(requires_clear=["lead_steiner"], sets=["lead_steiner"], parts=[(None, "P6", [F, "Watch Sentry"], S)]),
    "S11": dict(requires_clear=["gate_met"], sets=["gate_met"], parts=[(None, "G1", ["Gate Sentry", F], S)]),
    "S12": dict(requires_clear=["konrad_met"], sets=["konrad_met"], parts=[(None, "G2", ["Konrad", "Corporal", F], S)]),
    "S13": dict(starts="talk", talk_to="Hilde", requires_clear=["hilde_confessed"], sets=["hilde_confessed"],
                parts=[(None, "G3", ["Hilde", F], S)]),
    "S14": dict(requires=["hilde_confessed"], requires_clear=["peace_signal"], sets=["peace_signal"],
                parts=[(None, "G4", ["Lotte", F], S)]),
    "S15": dict(starts="after", after_scene="S14", sets=["bells_armed"],
                parts=[("M4", "M4", ["Ondine", "Corvin"], None),
                       ("M2", "M2", ["Corvin", "Trainee", "Mother", "Child"], None)]),
    "S16": dict(requires=["bells_armed"], requires_clear=["hunters_landed"], sets=["hunters_landed"],
                parts=[(None, "G4", ["Lotte", F], S)]),
    "S17": dict(parts=[(None, "HG_YARD_H", ["Eisenhild", "Hilde", "Konrad", F], S)]),
    "S18": dict(requires_clear=["evac_ordered"], sets=["evac_ordered"],
                parts=[(None, "HG_YARD_H", ["Hilde", "Konrad", "Margit", F], S)]),
    "S19": dict(requires=["evac_ordered"], requires_clear=["logbook_given"], sets=["logbook_given", "lead_freya"],
                parts=[(None, "P6", ["Lotte", F], S)]),
    "S20": dict(requires=["evac_ordered"], requires_clear=["standoff_done"], sets=["standoff_done"],
                parts=[(None, "P3", ["Corvin", "Hilde", "Konrad", "Margit", "Ondine", "Lotte", S], F)]),
    "S21": dict(starts="after", after_scene="S20",
                parts=[(None, "P3", ["Eisenhild", "Corvin", "Hilde", "Konrad", "Margit", "Ondine", "Lotte", S], F)]),
    "S22": dict(requires=["eisenhild_down"], requires_clear=["bridge_rebuilt"], sets=["bridge_rebuilt"],
                parts=[(None, "P3", ["Eisenhild", "Corvin", "Hilde", "Ondine", S], F)]),
    "S23": dict(requires_clear=["bridge_seen"], sets=["bridge_seen"],
                parts=[(None, "HG_SHRINE_E", ["Konrad", "Corvin", S], F)]),
    "S24": dict(requires_clear=["helmet_off"], sets=["helmet_off"],
                parts=[(None, "HG_GATE_E", ["Konrad", "Gate Sentry"], S)]),
    "S25": dict(requires=["bridge_rebuilt"], requires_clear=["orders_burned"], sets=["orders_burned"],
                parts=[(None, "G3", ["Hilde"], S)]),
    "S26": dict(ambient=True, parts=[(None, "HG_YARD_E", ["Margit", "OneArm", "Child"], None)]),
    "S27": dict(requires=["bridge_rebuilt"], requires_clear=["bells_rung"], sets=["bells_rung", "bells_seen"],
                parts=[("M4", "M4", ["Ondine", S], F), ("M2", "M2", ["Corvin", "Trainee", "Mother", "Child"], F)]),
    "S28": dict(requires=["bells_rung", "orders_burned", "helmet_off"], requires_clear=["named"], sets=["named"],
                parts=[(None, "HG_SHRINE_E", ["Ondine", "Hilde", "Corvin", "Konrad", "Lotte", "Pell", "Child", S],
                        F)]),
}
# S26 has no windows: its "What happens" bullet is what plays, so it becomes stage directions.
S26_LINES = [{"direction": "Two soldiers carry a plank from the hull to the gate path and back, in a loop."},
             {"direction": "Margit and a Burmecian argue over the anvil."},
             {"direction": "OneArm and the Child hang washing."}]
# The one row whose action runs past its italics.
OVERRIDE = {("S01", "Sentry", "*walks to Steiner*, stops short. Halt! That armour. That's Alexandrian plate."):
            {"who": "Sentry", "do": "walks to Steiner, stops short", "say": "Halt! That armour. That's Alexandrian plate."}}

ATES = {   # id -> (requires on the ATE, [(label, room, requires, quote paragraph indices)])
    "ATE-A": (None, [("the letter", "M2", ["ondine_asked"], [0]), ("the reply", "G2", ["konrad_met"], [1])]),
    "ATE-B": (["konrad_met"], [(None, "G2", None, [0])]),
    "ATE-C": (["cable_found"], [(None, "M2", None, [0, 1])]),
}
TALK_GATES = {"after B1": ["b1_heard"], "lever pulled": ["lever_pulled"]}
FLAGS = [("stormroc_down", "the Stormroc battle (its after table, BALANCE.md)", None),
         ("eisenhild_down", "the Eisenhild battle (its after table, BALANCE.md)", None),
         ("lever_pulled", "the lever on the Windpipe (P4), a [[mechanism]] not built yet",
          "The name is the story file's: SCRIPT.md says only \"lever pulled\".")]

# Lines that change: per table, its columns as (room, flag).
CHANGE_COLS = {"M2": [("M2", "bells_armed"), ("M2", "standoff_done"), ("M2", "bells_rung")],
               "G2": [("G2", "konrad_met"), ("G2", "hilde_confessed"), ("HG_YARD_E", "bridge_rebuilt")]}
# Cells that are notes, not lines: folded into the NPC's previous change as a note, word for word.
CHANGE_NOTES = {("Corvin", "bells_rung"): "In the epilogue (bells_rung): S27 is his last line.",
                ("Shopkeeper", "bells_rung"): "In the epilogue (bells_rung): sells Alexandrian goods as well as "
                                              "Burmecian. Shelves are BALANCE.md's"}


def room(code: str) -> str:
    return ROOM.get(code, code)


def row_line(sid: str, who: str, text: str) -> dict:
    if (sid, who, text) in OVERRIDE:
        return dict(OVERRIDE[(sid, who, text)])
    m = re.fullmatch(r"\((.*)\)", who)
    if m:
        inner = m.group(1)
        kind = {"narration": "narration", "narration, ATE caption": "caption", "blackout": "blackout"}.get(inner)
        if kind:
            return {kind: text}
        assert not text, (sid, who, text)
        w = re.fullmatch(r"wait (\d+)(?:; (.*))?", inner)
        if w:
            return {"wait": int(w.group(1)), **({"note": w.group(2)} if w.group(2) else {})}
        return {"direction": inner}
    ln = {"who": SPEAKER.get((sid, who), who)}
    m = re.match(r"\*([^*]+)\*\s*(.*)$", text)
    if m:
        do = m.group(1).strip()
        if do.startswith("(") and do.endswith(")"):
            do = do[1:-1]
        ln["do"] = do
        text = m.group(2).strip()
    if text:
        ln["say"] = text
    return ln


def bold_lines(text: str) -> list:
    """``**Steiner:** words **Freya:** words`` -> [{who, say}]."""
    return [{"who": w, "say": s.strip()} for w, s in re.findall(r"\*\*([^*]+?):\*\*\s*(.*?)(?=\s*\*\*[^*]+?:\*\*|$)", text)]


def convert(md: str) -> tuple:
    top = dict(sections(md, "## "))
    story = storyfile.empty("Highgale Heights")
    story["story"].update(
        when="After the war: Kuja is gone, Garnet is queen, and Alexandria and Burmecia are being rebuilt. About a "
             "year since Burmecia fell.",
        about="A Burmecian monastery and an Alexandrian deserters' camp at the two ends of a windy cliff above the "
              "last pool of Mist, and the path between. Freya and Steiner.")
    story["side"] = [{"name": n, "color": c} for n, c in SIDES]
    story["character"] = [{"name": n, **({"side": s} if s else {}), **({"npc": p} if p else {}), "note": note}
                          for n, s, p, note in CHARACTERS]
    story["room"] = ([{"name": m, "short": c} for c, m in ROOM.items()]
                     + [{"name": n, "planned": True, "note": note} for n, note in PLANNED])
    rows: list = []                                     # (where, who cell, text cell, line) for verify()
    for head, body in sections(md, "## "):
        am = re.match(r"Act ([IVX]+)\. (.*)", head)
        if not am:
            continue
        story["act"].append({"id": am.group(1), "title": am.group(2)})
        for sh, sb in sections("\n".join(body), "### "):
            sm = re.match(r"(S\d\d)\. (.*?) \((.*?)\)(?: — (.*))?$", sh)
            sid = sm.group(1)
            meta = SCENES[sid]
            scene = {"id": sid, "act": am.group(1), "title": sm.group(2)}
            for key in ("starts", "talk_to", "zone", "after_scene", "requires", "requires_clear", "sets", "ambient"):
                if key in meta:
                    scene[key] = meta[key]
            if sm.group(4):
                scene["note"] = sm.group(4)
            staging, ending, tables, label = [], None, {}, None
            for b in blocks(sb):
                if b["t"] == "ul":
                    for it in b["items"]:
                        if it.startswith("**End:**"):
                            ending = it[len("**End:**"):].strip()
                        else:
                            staging.append("- " + it)
                elif b["t"] == "h":
                    label = b["text"].rstrip(":")
                elif b["t"] == "table":
                    tables[label] = b["rows"]
                else:
                    staging.append(b["text"])
            if staging:
                scene["staging"] = "\n".join(staging)
            if ending:
                scene["ending"] = ending
            parts = []
            for plabel, proom, cast, player in meta["parts"]:
                part = {}
                if plabel and len(meta["parts"]) > 1:
                    part["label"] = plabel
                part["room"] = room(proom)
                if cast is not None:
                    part["cast"] = cast
                if player:
                    part["player"] = player
                trows = tables.get(plabel if len(meta["parts"]) > 1 else None, [])
                part["lines"] = []
                for who, text in trows:
                    ln = row_line(sid, who, text)
                    part["lines"].append(ln)
                    rows.append((f"{sid}" + (f"/{plabel}" if plabel else ""), who, text, ln))
                parts.append(part)
            if sid == "S26":
                parts[0]["lines"] = [dict(x) for x in S26_LINES]
            assert set(tables) == {p[0] if len(meta["parts"]) > 1 else None for p in meta["parts"]} or sid == "S26", \
                (sid, list(tables))
            scene["part"] = parts
            story["scene"].append(scene)

    # optional ATEs
    ate_blocks = blocks(top["Optional ATEs (press SELECT)"])
    for k, b in enumerate(ate_blocks):
        m = re.match(r"\*\*(ATE-\w)\. (.*?)\*\* ?(.*)", b.get("text", ""))
        if not m:
            continue
        aid = m.group(1)
        quote = ate_blocks[k + 1]
        assert quote["t"] == "quote", aid
        gate, part_specs = ATES[aid]
        ate = {"id": aid, "title": m.group(2)}
        if gate:
            ate["requires"] = gate
        if m.group(3):
            ate["note"] = m.group(3)
        ate["part"] = []
        for plabel, proom, preq, idx in part_specs:
            part = {**({"label": plabel} if plabel else {}), "room": room(proom), **({"requires": preq} if preq else {})}
            part["lines"] = [ln for i in idx for ln in bold_lines(quote["paras"][i])]
            for i in idx:
                for ln in bold_lines(quote["paras"][i]):
                    rows.append((aid, ln["who"], ln["say"], ln))
            ate["part"].append(part)
        story["ate"].append(ate)

    # conversations along the path
    table = next(b for b in blocks(top["Conversations along the path"]) if b["t"] == "table")
    for tid, where, gate, text in table["rows"]:
        code, _, place = where.partition(", ")
        talk = {"id": tid, "act": "II" if int(tid[1:]) <= 5 else "IV", "room": room(code), "where": place}
        flag = re.fullmatch(r"`(\w+)`", gate)
        talk["requires"] = [flag.group(1)] if flag else TALK_GATES[gate]
        if not flag:
            talk["note"] = f"Gate as SCRIPT.md wrote it: {gate}."
        if tid == "B1":
            talk["sets"] = ["b1_heard"]
        talk["lines"] = bold_lines(text)
        for ln in talk["lines"]:
            rows.append((tid, ln["who"], ln["say"], ln))
        story["talk"].append(talk)

    # lines that change
    changes = blocks(top["Lines that change"])
    cur = None
    for b in changes:
        if b["t"] == "p":
            m = re.match(r"\*\*(M2|G2)[,:]", b["text"])
            cur = m.group(1) if m else cur
            g3 = re.match(r'\*\*G3:\*\* Hilde after S13: "(.*)"$', b["text"])
            if g3:
                story["line_change"].append({"room": room("G3"), "npc": "Hilde", "after": "hilde_confessed",
                                             "say": g3.group(1)})
            dz = re.match(r'Two deserters stand in the courtyard from `standoff_done` \(new rows\): "(.*)"\s*/ "(.*)"$',
                          b["text"])
            if dz:
                for nm, say in (("Deserter_A", dz.group(1)), ("Deserter_B", dz.group(2))):
                    story["line_change"].append({"room": room("M2"), "npc": nm, "after": "standoff_done",
                                                 "say": say, "new": True})
        elif b["t"] == "table" and b["head"][0] == "NPC":
            for row in b["rows"]:
                npc, cells = row[0], row[1:]
                for (rcode, flag), cell in zip(CHANGE_COLS[cur], cells):
                    if cell == "(unchanged)":
                        continue
                    if (npc, flag) in CHANGE_NOTES:
                        prev = [c for c in story["line_change"] if c["npc"] == npc][-1]
                        prev["note"] = (prev.get("note", "") + " " if prev.get("note") else "") + CHANGE_NOTES[(npc, flag)]
                        continue
                    ch = {"room": room(rcode), "npc": npc, "after": flag}
                    gone = re.fullmatch(r"\((.*)\)", cell)
                    if gone:
                        ch["absent"] = True
                        ch["note"] = gone.group(1)
                    else:
                        ch["say"] = cell
                    story["line_change"].append(ch)
        elif b["t"] == "table" and b["head"][0].startswith("Room"):
            for where, after, text in b["rows"]:
                code, ev = re.fullmatch(r"(\w\d) `(\w+)`", where).groups()
                ch = {"room": room(code), "event": ev, "after": after.strip("`")}
                if text.startswith("(adds) "):
                    ch["mode"] = "add"
                    text = text[len("(adds) "):]
                ch["text"] = text
                story["examine_change"].append(ch)
    story["flag"] = [{"name": n, "set_by": s, **({"note": note} if note else {})} for n, s, note in FLAGS]
    return story, rows


def words(s) -> list:
    return re.findall(r"[\w']+", s or "")


def verify(rows) -> list:
    """Every parsed row, word for word: the row's text (and a bracketed speaker that is a direction or a wait)
    against what its story line holds."""
    bad = []
    for where, who, text, ln in rows:
        inner = re.fullmatch(r"\((.*)\)", who)
        want = words(text)
        if inner and inner.group(1) not in ("narration", "narration, ATE caption", "blackout"):
            want = words(inner.group(1)) + want
        got = (words(ln.get("do")) + words(ln.get("say")) + words(ln.get("narration")) + words(ln.get("blackout"))
               + words(ln.get("caption")) + words(ln.get("direction"))
               + (["wait", str(ln["wait"])] if "wait" in ln else []) + words(ln.get("note")))
        if want != got:
            bad.append(f"{where} {who}: {text!r} -> {ln}")
        if not inner and ln.get("who") != SPEAKER.get((where.split("/")[0], who), who):
            bad.append(f"{where}: speaker {who} -> {ln.get('who')}")
    return bad


def main(argv) -> int:
    out = CAMPAIGN / storyfile.FILE_NAME
    if out.exists() and "--force" not in argv:
        print(f"{out} exists and is the script's source now; not overwriting it (--force to)", file=sys.stderr)
        return 2
    src = Path(argv[argv.index("--from") + 1]) if "--from" in argv else CAMPAIGN / "SCRIPT.md"
    story, rows = convert(src.read_text(encoding="utf-8"))
    bad = verify(rows)
    for b in bad:
        print("MISMATCH " + b, file=sys.stderr)
    if bad:
        return 1
    storyfile.save(out, story)
    n_lines = sum(1 for _ in storyfile.all_lines(story))
    print(f"wrote {out}: {len(story['scene'])} scenes, {len(story['ate'])} ATEs, {len(story['talk'])} talks, "
          f"{n_lines} lines ({len(rows)} parsed rows checked word for word), {len(story['line_change'])} line "
          f"changes, {len(story['examine_change'])} examine changes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
