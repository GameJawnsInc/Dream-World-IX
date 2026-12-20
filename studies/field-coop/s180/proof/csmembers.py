"""s179 offline proof: a tiny C# member splitter (enough for the decompiled Memoria tree).

split_class(text, class_name) -> (header_line, [Member]) for the FIRST top-level-or-nested class/struct of that name.
Member: .names (declared identifiers), .text (verbatim source incl. leading comments/attributes), .kind.
"""
import re

_ID = r"[A-Za-z_][A-Za-z0-9_]*"


def _skip_string(t, i):
    """t[i] starts a string/char literal (possibly with $ / @ prefixes already consumed by caller). Returns index after it."""
    # caller passes i at the opening quote; prefix flags looked up behind
    j = i - 1
    interp = verbatim = False
    while j >= 0 and t[j] in "$@":
        if t[j] == "$":
            interp = True
        else:
            verbatim = True
        j -= 1
    q = t[i]
    i += 1
    if q == "'":
        while i < len(t):
            if t[i] == "\\":
                i += 2
                continue
            if t[i] == "'":
                return i + 1
            i += 1
        return i
    depth = 0
    while i < len(t):
        c = t[i]
        if interp and depth > 0:
            if c == '"' or c == "'":
                k = i - 1
                # nested string inside a hole
                i = _skip_string(t, i)
                continue
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
            i += 1
            continue
        if verbatim:
            if c == '"':
                if i + 1 < len(t) and t[i + 1] == '"':
                    i += 2
                    continue
                return i + 1
        else:
            if c == "\\":
                i += 2
                continue
            if c == '"':
                return i + 1
        if interp:
            if c == "{":
                if i + 1 < len(t) and t[i + 1] == "{":
                    i += 2
                    continue
                depth = 1
            elif c == "}" and i + 1 < len(t) and t[i + 1] == "}":
                i += 2
                continue
        i += 1
    return i


def code_mask(t):
    """Same-length string where comments and literals are blanked (newlines kept) -- structural scanning only."""
    out = list(t)
    i = 0
    n = len(t)
    while i < n:
        c = t[i]
        if c == "/" and i + 1 < n and t[i + 1] == "/":
            j = t.find("\n", i)
            j = n if j < 0 else j
            for k in range(i, j):
                out[k] = " "
            i = j
            continue
        if c == "/" and i + 1 < n and t[i + 1] == "*":
            j = t.find("*/", i + 2)
            j = n if j < 0 else j + 2
            for k in range(i, j):
                if out[k] != "\n":
                    out[k] = " "
            i = j
            continue
        if c == '"' or (c == "'" ):
            j = _skip_string(t, i)
            for k in range(i, j):
                if out[k] != "\n":
                    out[k] = " "
            i = j
            continue
        i += 1
    return "".join(out)


class Member:
    def __init__(self, text, code, kind, names):
        self.text, self.code, self.kind, self.names = text, code, kind, names

    def __repr__(self):
        return f"<{self.kind} {self.names}>"


_TYPE_RE = re.compile(r"\b(class|struct|enum|interface)\s+(" + _ID + r")")
_DELEGATE_RE = re.compile(r"\bdelegate\b[^;(]*?\b(" + _ID + r")\s*(?:<[^>]*>)?\s*\(")


def find_class_body(t, m, name):
    """returns (start_of_decl_line, body_open_index, body_close_index) of class/struct `name`."""
    for mm in re.finditer(r"\b(class|struct|interface|enum)\s+" + re.escape(name) + r"\b", m):
        o = m.find("{", mm.end())
        semi = m.find(";", mm.end())
        if o < 0 or (0 <= semi < o and "where" not in m[mm.end():o]):
            continue
        d = 0
        for k in range(o, len(m)):
            if m[k] == "{":
                d += 1
            elif m[k] == "}":
                d -= 1
                if d == 0:
                    ls = m.rfind("\n", 0, mm.start()) + 1
                    return ls, o, k
    raise KeyError(name)


def split_members(t, m, o, c):
    """members between body braces o..c of an already-masked text."""
    members = []
    i = o + 1
    start = i
    d = 0
    paren = 0
    while i < c:
        ch = m[i]
        if ch == "(":
            paren += 1
        elif ch == ")":
            paren -= 1
        elif ch == "{":
            d += 1
        elif ch == "}":
            d -= 1
            if d == 0 and paren == 0:
                # end of a braced member unless followed by `;` / initializer continuation (property with initializer `{ get; } = x;`)
                rest = m[i + 1:c]
                nxt = rest.lstrip()
                if nxt.startswith("=") or nxt.startswith(";") and _is_init_member(m[start:i + 1]):
                    pass
                else:
                    members.append(_mk(t, m, start, i + 1))
                    start = i + 1
        elif ch == ";" and d == 0 and paren == 0:
            members.append(_mk(t, m, start, i + 1))
            start = i + 1
        i += 1
    return [x for x in members if x is not None]


def _is_init_member(seg):
    return "=" in seg or "new" in seg


def _mk(t, m, a, b):
    seg_code = m[a:b]
    if not seg_code.strip():
        return None
    text = t[a:b]
    # leading text (comments) belongs to this member; trim a leading newline run to the first line
    code = seg_code
    # attributes ([DllImport(...)], [Flags], ...) are not part of the declarator
    code = re.sub(r"^(\s*\[[^\[\]]*(?:\[[^\[\]]*\][^\[\]]*)*\])+", lambda mm: " " * len(mm.group(0)), code)
    head = code.split("{", 1)[0] if "{" in code else code
    tm = _TYPE_RE.search(head)
    if tm and "(" not in head[:tm.start()] and "=" not in head[:tm.start()]:
        return Member(text, code, tm.group(1), [tm.group(2)])
    dm = _DELEGATE_RE.search(head)
    if dm:
        return Member(text, code, "delegate", [dm.group(1)])
    # method / ctor / operator: the identifier before the first '(' at depth 0 when no '=' before it
    eq = _top_eq(head)
    par = head.find("(")
    if par >= 0 and (eq < 0 or par < eq):
        pre = head[:par].rstrip()
        pre = re.sub(r"<[^<>]*>$", "", pre).rstrip()   # generic method
        im = re.search(r"(" + _ID + r")$", pre)
        if "operator" in pre.split()[-2:] if pre.split() else False:
            return Member(text, code, "operator", ["operator" + pre.split()[-1]])
        return Member(text, code, "method", [im.group(1) if im else "?"])
    # field(s) / const / event / property / indexer
    if eq >= 0 and (par < 0 or eq < par):
        names = _declarator_names(code)
        kind = "const" if re.search(r"\bconst\b", head) else "field"
        if "=>" in head[eq:eq + 2]:
            kind = "property"
        return Member(text, code, kind, names)
    if "{" in code:
        pre = code.split("{", 1)[0].rstrip()
        im = re.search(r"(" + _ID + r")$", pre)
        return Member(text, code, "property", [im.group(1) if im else "?"])
    names = _declarator_names(code)
    return Member(text, code, "field", names)


def _top_eq(s):
    d = 0
    for k, ch in enumerate(s):
        if ch in "(<[":
            d += 1
        elif ch in ")>]":
            d -= 1
        elif ch == "=" and d <= 0:
            if k + 1 < len(s) and s[k + 1] in "=>":
                if s[k + 1] == ">":
                    return k
                continue
            if k > 0 and s[k - 1] in "=!<>+-*/%&|^":
                continue
            return k
    return -1


def _declarator_names(code):
    """names of a field/const declaration with possibly several declarators: `T a = 1, b = 2;`"""
    body = code.strip().rstrip(";")
    # split at top-level commas
    parts, d, cur = [], 0, ""
    for ch in body:
        if ch in "([{<":
            d += 1
        elif ch in ")]}>":
            d -= 1
        if ch == "," and d == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    names = []
    first = parts[0]
    lhs = first.split("=", 1)[0].rstrip()
    im = re.search(r"(" + _ID + r")\s*$", lhs)
    if im:
        names.append(im.group(1))
    for p in parts[1:]:
        lhs = p.split("=", 1)[0].strip()
        if re.fullmatch(_ID, lhs):
            names.append(lhs)
    return names


def class_members(path, class_name):
    t = open(path, encoding="utf-8-sig").read()
    m = code_mask(t)
    ls, o, c = find_class_body(t, m, class_name)
    header = t[ls:o + 1]
    return t, header, split_members(t, m, o, c)
