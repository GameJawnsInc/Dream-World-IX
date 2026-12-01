"""Stock census of switch-driven world state in the 817 HW field-script exports.

Read-only. Parses only the FIRST language section of each export.
Usage: py census.py <test2_dir> <manifest.tsv>
"""
import collections
import json
import os
import re
import sys

D = sys.argv[1]
MAN = sys.argv[2]
N = 15  # instruction window for "near"

VIS_CORE = {"ShowTile", "RunTileAnimation", "RunTileAnimationEx", "ResetTileAnimation",
            "SetTileAnimationFrame", "SetTilePosition", "SetTilePositionEx", "ActivateTileAnimation"}
VIS_AUX = {"SetTileAnimationSpeed", "SetTileAnimationFlags", "SetTileColor", "SetTileAnimationPause"}
PATH = {"EnablePath", "EnablePathTriangle"}
OPRE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\(\s*(.*?)\s*\)\s*(//.*)?$")
SETRE = re.compile(r"^\s*set\s+(VARL?_Gen[A-Za-z0-9]+_\d+|VARL?_Glob[A-Za-z0-9]+_\d+|General_[A-Za-z]+)\s*(\^=|\|=|&=|=|\+\+|--|\+=|-=)")
VARRE = re.compile(r"\b(VARL?_Gen[A-Za-z]+\d*_\d+|VARL?_Glob[A-Za-z]+\d*_\d+|VAR_Loc[A-Za-z]+\d*_\d+|General_ScenarioCounter|GetTimerTime)\b")

def varclass(v):
    if v.startswith(("VAR_Gen", "VARL_Gen")):
        return "GEN"
    if v.startswith(("VAR_Glob", "VARL_Glob")):
        return "GLOB"
    if v == "General_ScenarioCounter":
        return "SCN"
    if v == "GetTimerTime":
        return "TIMER"
    return "LOC"

def first_lang_lines(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = f.read().split("\n")
    out, seen = [], 0
    for i, ln in enumerate(lines):
        if ln.startswith("#HW language ") :
            seen += 1
            if seen == 2:
                break
        out.append((i + 1, ln))
    return out

def parse(path):
    """-> fid, name, list of functions {name, entry, instrs:[(lineno, text, op, args, conds)]}"""
    lines = first_lang_lines(path)
    fid, fname = None, ""
    funcs, cur, stack, entry = [], None, [], None
    for no, ln in lines:
        s = ln.strip()
        if s.startswith("#HW fileid"):
            m = re.match(r"#HW fileid (\d+)\s*//\s*(.*)", s)
            if m:
                fid, fname = int(m.group(1)), m.group(2)
            continue
        if s.startswith("#HW newentry"):
            entry = int(s.split()[2]); continue
        if s.startswith("#HW"):
            continue
        if s.startswith("Function "):
            cur = {"name": s.split()[1], "entry": entry, "instrs": []}
            funcs.append(cur); stack = []; continue
        if cur is None or not s:
            continue
        # structure
        if s.startswith("} else {"):
            if stack:
                c = stack.pop(); stack.append(("else", c[1]))
            continue
        if s.startswith("} while"):
            if stack: stack.pop()
            continue
        if s == "}":
            if stack: stack.pop()
            continue
        m = re.match(r"^(if|ifnot|while)\s*\((.*)\)\s*\{\s*(//.*)?$", s)
        if m:
            stack.append((m.group(1), m.group(2)));
            cur["instrs"].append((no, s, "__" + m.group(1), m.group(2), tuple(stack[:-1])))
            continue
        if re.match(r"^(switch|switchex)\b.*\{", s):
            stack.append(("switch", s)); continue
        if s.startswith("do {"):
            stack.append(("do", "")); continue
        if s.startswith("case ") or s.startswith("default:") or s in ("break", "loop", "return"):
            cur["instrs"].append((no, s, "__" + s.split()[0].rstrip(":"), "", tuple(stack)))
            continue
        m = SETRE.match(s)
        if m:
            cur["instrs"].append((no, s, "__set", m.group(1) + " " + m.group(2), tuple(stack)))
            continue
        m = OPRE.match(s)
        if m:
            cur["instrs"].append((no, s, m.group(1), m.group(2), tuple(stack)))
            continue
        cur["instrs"].append((no, s, "__other", "", tuple(stack)))
    return fid, fname, funcs

def args_of(a):
    return [x.strip() for x in a.split(",")] if a else []

def cond_vars(conds):
    vs = []
    for kind, c in conds:
        if kind in ("if", "ifnot", "else"):
            vs += VARRE.findall(c)
    return vs

def role(fn):
    n = fn["name"]
    if fn["entry"] == 0 and n.endswith("_Init") and n.startswith("Main"):
        return "Main_Init"
    if n == "Main_Reinit":
        return "Main_Reinit"
    return "runtime"

files = sorted(f for f in os.listdir(D) if f.startswith("test2_") and f.endswith(".txt"))
stats = collections.Counter()
fn_couple = collections.Counter()
files_couple = collections.defaultdict(set)
replay_gate = collections.Counter()
replay_fields = collections.defaultdict(set)
reinit_parity = collections.Counter()
rtae_ranges = collections.Counter()
rtae_speed = collections.Counter()
reset_arg = collections.Counter()
ep_args = collections.Counter()
showtile_init = collections.Counter()
closed_loop = []
trigger_feats = collections.Counter()
replay_kind_for_anim = collections.Counter()
op_files = collections.defaultdict(set)
op_uses = collections.Counter()
runtime_writes_near = collections.Counter()

for fn_ in files:
    fid, fname, funcs = parse(os.path.join(D, fn_))
    byrole = collections.defaultdict(list)
    for f in funcs:
        byrole[role(f)].append(f)
    # per-op totals
    for f in funcs:
        for (no, s, op, a, conds) in f["instrs"]:
            if op in VIS_CORE | VIS_AUX | PATH:
                op_files[op].add(fn_); op_uses[op] += 1
    # A: vis+path coupling within N
    for f in funcs:
        ins = f["instrs"]
        vi = [i for i, x in enumerate(ins) if x[2] in VIS_CORE]
        pi = [i for i, x in enumerate(ins) if x[2] in PATH]
        if vi and pi and any(abs(a - b) <= N for a in vi for b in pi):
            fn_couple[role(f)] += 1
            files_couple[role(f)].add(fn_)
    # B: Main_Init gated replay
    def gated_ops(f):
        res = []
        for (no, s, op, a, conds) in f["instrs"]:
            if op in VIS_CORE | PATH:
                vs = cond_vars(conds)
                res.append((op, a, tuple(sorted(set(vs))), no))
        return res
    init_ops = [x for f in byrole["Main_Init"] for x in gated_ops(f)]
    reinit_ops = [x for f in byrole["Main_Reinit"] for x in gated_ops(f)]
    gen_gated_init = [x for x in init_ops if any(varclass(v) == "GEN" for v in x[2])]
    for x in init_ops:
        cls = sorted({varclass(v) for v in x[2]}) or ["UNGATED"]
        replay_gate["+".join(cls)] += 1
        replay_fields["+".join(cls)].add(fn_)
        if x[0] == "ShowTile" and x[2]:
            showtile_init[args_of(x[1])[-1] if args_of(x[1]) else "?"] += 1
    if gen_gated_init:
        stats["fields_init_gen_gated_tile_or_path"] += 1
        if byrole["Main_Reinit"]:
            a = collections.Counter((o, ar, g) for o, ar, g, _ in gen_gated_init)
            b = collections.Counter((o, ar, g) for o, ar, g, _ in reinit_ops)
            if not (a - b):
                reinit_parity["reinit_has_all"] += 1
            elif a & b:
                reinit_parity["reinit_partial"] += 1
            else:
                reinit_parity["reinit_none"] += 1
        else:
            reinit_parity["no_reinit_fn"] += 1
    # D: operands
    for f in funcs:
        ins = f["instrs"]
        for i, (no, s, op, a, conds) in enumerate(ins):
            ar = args_of(a)
            if op == "RunTileAnimationEx" and len(ar) == 3:
                try:
                    fst, lst = int(ar[1]), int(ar[2])
                    rtae_ranges["fwd" if lst > fst else ("rev" if lst < fst else "same")] += 1
                    rtae_ranges[f"({fst},{lst})"] += 1
                except ValueError:
                    rtae_ranges["computed"] += 1
                # speed right after
                for j in range(i + 1, min(i + 3, len(ins))):
                    if ins[j][2] == "SetTileAnimationSpeed":
                        sa = args_of(ins[j][3])
                        if len(sa) == 2 and sa[0] == ar[0]:
                            rtae_speed[sa[1]] += 1
                        break
                else:
                    rtae_speed["(none adjacent)"] += 1
            if op == "ResetTileAnimation" and len(ar) == 2:
                reset_arg[f"{role(f)}:{ar[1]}"] += 1
            if op == "EnablePath" and len(ar) == 2:
                ep_args[f"{role(f)}:arg2={ar[1]}"] += 1
    # C: closed loop -- a GEN var written at runtime within N of a tile/path op, and the same var
    # gates a tile/path op in Main_Init.
    init_gate_vars = {v for x in init_ops for v in x[2] if varclass(v) == "GEN"}
    reinit_gate_vars = {v for x in reinit_ops for v in x[2] if varclass(v) == "GEN"}
    for f in byrole["runtime"]:
        ins = f["instrs"]
        tp = [i for i, x in enumerate(ins) if x[2] in VIS_CORE | PATH]
        if not tp:
            continue
        for i, x in enumerate(ins):
            if x[2] != "__set":
                continue
            var = x[3].split()[0]
            if varclass(var) != "GEN":
                continue
            if not any(abs(i - t) <= N for t in tp):
                continue
            runtime_writes_near["GEN write near tile/path op"] += 1
            if var in init_gate_vars:
                ops_near = sorted({ins[t][2] for t in tp if abs(i - t) <= N})
                body = " ".join(y[1] for y in ins)
                feats = []
                if "GetDialogChoice" in body: feats.append("choice")
                if "RemoveItem" in body or "GetItemCount" in body: feats.append("item")
                if "SpeakBTN" in f["name"]: feats.append("speakbtn-direct")
                if "_Range" in f["name"]: feats.append("range")
                if "MoveCamera" in body: feats.append("camera")
                if "RunSoundCode" in body: feats.append("sound")
                if "DisableMove" in body: feats.append("disablemove-in-fn")
                if "IsButton" in body: feats.append("button-poll")
                closed_loop.append({"file": fn_, "fid": fid, "name": fname, "fn": f["name"], "line": x[0],
                                    "var": var, "op": x[3].split()[1], "ops_near": ops_near,
                                    "reinit_replays": var in reinit_gate_vars, "feats": feats})
                for ft in feats or ["(none)"]:
                    trigger_feats[ft] += 1
    # E: for each anim played at runtime with RunTileAnimationEx, what does Main_Init do to it?
    rt_anims = set()
    for f in byrole["runtime"]:
        for x in f["instrs"]:
            if x[2] in ("RunTileAnimationEx",):
                ar = args_of(x[3])
                if ar: rt_anims.add(ar[0])
    for a_ in rt_anims:
        kinds = set()
        for x in init_ops:
            ar = args_of(x[1])
            if x[0] in ("ResetTileAnimation", "SetTileAnimationFrame", "RunTileAnimationEx", "RunTileAnimation",
                        "ActivateTileAnimation") and ar and ar[0] == a_:
                kinds.add(x[0] + ("[gated]" if x[2] else "[ungated]"))
        replay_kind_for_anim["+".join(sorted(kinds)) or "(no anim op in Main_Init)"] += 1

# dedupe closed loops per (file,var)
cl = {}
for c in closed_loop:
    cl.setdefault((c["file"], c["var"]), c)
closed = list(cl.values())
out = {
    "files": len(files),
    "op_files_uses": {k: [len(op_files[k]), op_uses[k]] for k in sorted(op_uses)},
    "fn_vis_path_within_N": dict(fn_couple),
    "files_vis_path_within_N": {k: len(v) for k, v in files_couple.items()},
    "files_any_role_coupled": len(set().union(*files_couple.values())),
    "init_tile_path_ops_by_gate": dict(replay_gate.most_common()),
    "init_fields_by_gate": {k: len(v) for k, v in replay_fields.items()},
    "fields_init_GEN_gated": stats["fields_init_gen_gated_tile_or_path"],
    "reinit_parity_of_GEN_gated_init": dict(reinit_parity),
    "closed_loops_(file,var)": len(closed),
    "closed_loop_fields": len({c["file"] for c in closed}),
    "closed_loop_reinit_replays": sum(1 for c in closed if c["reinit_replays"]),
    "closed_loop_write_op": dict(collections.Counter(c["op"] for c in closed)),
    "closed_loop_ops_near": dict(collections.Counter(o for c in closed for o in c["ops_near"]).most_common()),
    "closed_loop_trigger_feats(per write)": dict(trigger_feats.most_common()),
    "closed_loop_fn_kind": dict(collections.Counter(
        ("Region*_SpeakBTN" if re.match(r"Region\d+_SpeakBTN", c["fn"]) else
         "*_SpeakBTN" if c["fn"].endswith("SpeakBTN") else
         "Region*_Range" if re.match(r"Region\d+_Range", c["fn"]) else
         "*_Loop" if c["fn"].endswith("_Loop") else "other fn") for c in closed).most_common()),
    "RunTileAnimationEx_range": dict(rtae_ranges.most_common(14)),
    "RunTileAnimationEx_then_speed": dict(rtae_speed.most_common(14)),
    "ResetTileAnimation_arg2_by_role": dict(reset_arg.most_common()),
    "EnablePath_arg2_by_role": dict(ep_args.most_common()),
    "Init_gated_ShowTile_arg2": dict(showtile_init.most_common()),
    "init_replay_of_runtime_RTAE_anims": dict(replay_kind_for_anim.most_common()),
}
print(json.dumps(out, indent=1))
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "closed_loops.json"), "w") as f:
    json.dump(closed, f, indent=1)
