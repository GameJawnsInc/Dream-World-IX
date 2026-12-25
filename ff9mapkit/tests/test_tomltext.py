"""The kit's one way to change a TOML file as text (:mod:`ff9mapkit.tomltext`): what an edit does not touch keeps its
bytes, and an edit a file's layout defeats is refused. The line reader itself is held against the real parser over every
TOML file of the repo in ``test_journeyconvert.py``."""
from __future__ import annotations

import tomllib

import pytest

from ff9mapkit.tomltext import Doc, changed_lines, edited, fmt

FILE = """# the whole file
top = 1

[a]   # a table
x = 1            # how many
                 # (counted twice)
# the names
names = [
    "one",       # the first
    "two",
]

# about the parts
[[a.part]]
n = 1
# after the parts

# about b
[b]
x = "2 # 3"      # not a number
"""


def _set(table, key, value, text=FILE, nth=0):
    doc, want = Doc(text), tomllib.loads(text)
    at = want
    for name in table:
        at = at[name] if not isinstance(at[name], list) else at[name][nth]
    at.pop(key, None)
    at.update({} if value is None else {key: value})
    doc.set(table, key, value, nth=nth)
    return edited(doc, want)


def _lost(after, before=FILE):
    return [ln for ln in before.splitlines() if ln.strip() and ln not in after.splitlines()]


def test_another_value_keeps_the_comment_and_every_other_line():
    after = _set(("a",), "x", 7)
    assert "x = 7   # how many\n                 # (counted twice)\n# the names\n" in after
    assert _lost(after) == ["x = 1            # how many"] and after.count("\n") == FILE.count("\n")
    after = _set(("b",), "x", "4 # 5")
    assert 'x = "4 # 5"   # not a number\n' in after
    after = _set(("a",), "names", ["three"])
    assert 'names = ["three"]\n' in after and tomllib.loads(after)["a"]["part"] == [{"n": 1}]


def test_a_value_that_goes_takes_what_is_said_about_it():
    after = _set(("a",), "names", None)
    assert _lost(after) == ["# the names", "names = [", '    "one",       # the first', '    "two",', "]"]
    assert "# (counted twice)\n\n# about the parts\n" in after
    after = _set(("a",), "x", None)
    assert _lost(after) == ["x = 1            # how many", "                 # (counted twice)"]


def test_a_new_value_goes_under_the_tables_own_keys():
    after = _set(("a",), "new", True)
    assert "]\nnew = true\n\n# about the parts\n" in after and _lost(after) == []
    after = _set(("b",), "new", 1)
    assert after == FILE + "new = 1\n"
    assert _set(("b",), "new", 1, text=FILE.rstrip("\n")) == FILE + "new = 1\n", "a last line without its end gets one"
    crlf = FILE.replace("\n", "\r\n")
    assert _set(("a",), "new", True, text=crlf) == _set(("a",), "new", True).replace("\n", "\r\n")


def test_a_key_above_every_table():
    for text, then in (("[a]\nx = 1\n", "format = 2\n\n[a]\nx = 1\n"),
                       ("# mine\n\n[a]\n", "# mine\n\nformat = 2\n\n[a]\n"),
                       ("# about a\n[a]\n", "format = 2\n\n# about a\n[a]\n"),
                       ("# mine\nb = 1   # one\n\n[a]\n", "# mine\nb = 1   # one\nformat = 2\n\n[a]\n"),
                       ("format = 1   # old\n[a]\nformat = 5\n", "format = 2   # old\n[a]\nformat = 5\n"),
                       ("", "format = 2\n"), ("# mine", "# mine\n\nformat = 2\n")):
        doc = Doc(text)
        doc.set_top("format", 2)
        assert edited(doc, {**tomllib.loads(text), "format": 2}) == then


def test_the_second_of_several_rows():
    rows = "[[r]]\nx = 1\n[r.in]\ny = 1\n\n# the second\n[[r]]\nx = 2\n[r.in]\ny = 2\n"
    after = _set(("r",), "z", 3, text=rows, nth=1)
    assert tomllib.loads(after)["r"] == [{"x": 1, "in": {"y": 1}}, {"x": 2, "z": 3, "in": {"y": 2}}]
    after = _set(("r",), "x", 9, text=rows, nth=0)
    assert tomllib.loads(after)["r"][0]["x"] == 9 and after.endswith(rows[rows.index("# the second"):])


def test_what_a_file_says_about_something():
    doc = Doc(FILE)
    lines = [ln.strip() for i, ln in enumerate(FILE.splitlines()) if i in doc.lines_about("a", "part")]
    assert lines == ["# about the parts", "[[a.part]]", "n = 1", "# after the parts"]
    assert min(doc.lines_about("a", "part", above=False)) == FILE.splitlines().index("[[a.part]]")
    lines = [ln.strip() for i, ln in enumerate(FILE.splitlines()) if i in doc.lines_about("a")]
    assert lines[0] == "[a]   # a table" and lines[-1] == "# after the parts" and "# about b" not in lines
    doc.drop(doc.about("a", "part")[1])
    assert [t.path for t in doc.about("a", "part")] == [("a", "part")], "what is taken out is no longer there"


def test_an_edit_that_came_out_as_something_else_is_refused():
    doc = Doc(FILE)
    assert edited(doc, tomllib.loads(FILE)) is FILE, "it says so already, so nothing changes"
    want = tomllib.loads(FILE)
    want["b"]["x"] = 5
    with pytest.raises(ValueError, match="can't be edited safely here .the result would say something else.*Nothing was"):
        edited(doc, want)
    doc.insert(len(doc.lines), ["[b]"])                                          # a table twice: no TOML any more
    with pytest.raises(ValueError, match="can't be edited safely here"):
        edited(doc, want)
    with pytest.raises(ValueError, match=r"\[a.b\] has no header of its own"):
        Doc("a.b.c = 1\n").set(("a", "b"), "d", 2)


def test_every_kind_of_value_reads_back_as_itself():
    values = {"text": 'a "b" \\ c', "yes": True, "n": -3, "half": 0.5, "some": [1, "two"], "rows": [{"flag": "x", "value": 1}],
              "in": {"a": 1, "b": "c"}}
    assert tomllib.loads("".join(f"{k} = {fmt(v)}\n" for k, v in values.items())) == values


def test_a_value_that_stands_in_several_lines_is_replaced_as_a_whole():
    text = "[t]\na.b = 1\nd = 3\na.c = 2\n\n[u]\n"
    doc = Doc(text)
    doc.set(("t",), "a", 5)
    assert edited(doc, {"t": {"d": 3, "a": 5}, "u": {}}) == "[t]\nd = 3\na = 5\n\n[u]\n"


# ---------------------------------------------------------------- other numbers in a value that has lines of its own
STEPS = """[[scene]]
steps = [                                    # 8802 is the bell
  { say = "Room 8802, please." },            # not a number
  { set_flag = [8802, 1] },   # it rings
  { set_flag = [0x2262, 0] },
  { wait = 8.5, flag = 8810 },
]
n = 1
"""


def _told(text, change):
    want = tomllib.loads(text)
    change(want)
    doc = Doc(text)
    doc.tell(want)
    return edited(doc, want)


def test_other_numbers_leave_the_lines_and_their_comments():
    """8802 becomes 8810 and 8810 becomes 8820: each number is changed once."""
    def change(raw):
        steps = raw["scene"][0]["steps"]
        steps[1]["set_flag"][0], steps[3]["flag"] = 8810, 8820
    assert _told(STEPS, change) == STEPS.replace("[8802, 1]", "[8810, 1]").replace("flag = 8810", "flag = 8820")


@pytest.mark.parametrize("text, value, after", [
    ("x = [1_000, -3, +4,   # some\n  { a = 5, '6' = 6 }]\n", [2000, -7, 4, {"a": 8, "6": 9}],
     "x = [2000, -7, +4,   # some\n  { a = 8, '6' = 9 }]\n"),
    ("x = [0x2262, 0b1,    # some\n  0o17]\n", [8803, 1, 15], "x = [8803, 0b1,    # some\n  0o17]\n"),
    ('x = [\n  """5 "or" 6\n7""",   # a text\n  5, \'\'\'8\n9\'\'\',\n]\n', ['5 "or" 6\n7', 6, "8\n9"],
     'x = [\n  """5 "or" 6\n7""",   # a text\n  6, \'\'\'8\n9\'\'\',\n]\n'),
])
def test_a_number_that_is_written_in_another_way(text, value, after):
    """Another one is written plainly in its place. The rest goes on as its author wrote it."""
    assert _told(text, lambda raw: raw.update(x=value)) == after


@pytest.mark.parametrize("before, value, after", [
    ("x = 5   # five\n", 6, "x = 6   # five\n"),
    ("x = [5, 5]\n", [5, 6], "x = [5, 6]\n"),
    ("x = [1.5, 2]\n", [1.5, 3], "x = [1.5, 3]\n"),
    ("x = [2026-01-02, 2]\n", None, "x = [2026-01-02, 3]\n"),
    ('x = ["2", 2]\n', ["2", 3], 'x = ["2", 3]\n'),
    ("x = [1, 2]\n", [1], "x = [1]\n"),
])
def test_numbers_of_every_kind(before, value, after):
    def change(raw):
        raw["x"] = [raw["x"][0], 3] if value is None else value
    assert _told(before, change) == after


def test_every_line_that_changes_is_shown(tmp_path):
    a, b = tmp_path / "a" / "x.toml", tmp_path / "new.toml"
    shown = changed_lines([(a, "one = 1\ntwo = 2\n", "one = 1\ntwo = 3\n"), (b, None, "n = 1\n")], tmp_path)
    assert shown.splitlines() == ["", "--- a/x.toml", "+++ a/x.toml", "@@ -1,2 +1,2 @@", " one = 1", "-two = 2", "+two = 3",
                                  "", "--- (new)", "+++ new.toml", "@@ -0,0 +1 @@", "+n = 1"]
