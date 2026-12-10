"""The story-review page (``ff9mapkit story review``, ff9mapkit/storyreview.py): its data, its colours, its escaping,
the room text it reads, and the verb. The page's look and its buttons were checked in a browser (light, dark, phone)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from ff9mapkit import cli, storyfile, storyreview

from .test_storyfile import CAMPAIGN, GOOD, MEMBERS

ROOM_TOML = {
    "HG_LIFT": '[field]\nname = "HG_LIFT"\nid = 31700\ntitle = "The Lift Landing"\n\n[[npc]]\nname = "Old_Pell"\n'
               'dialogue = "Up you come.[PAGE]Mind your feet."\n\n[[event]]\nname = "winch"\ntrigger = "action"\n'
               'message = "A great wooden wheel."\n',
    "HG_CLOISTER": '[field]\nname = "HG_CLOISTER"\nid = 31701\ntitle = "The Cloister"\n\n[[npc]]\nname = "Corvin"\n'
                   'dialogue = "Freya."\nrequires_flag = "arrived"\n\n[[choice]]\nnpc = "Corvin"\nprompt = "Go?"\n'
                   'options = [{text = "Yes", reply = "Good."}, {text = "No"}]\n',
}


@pytest.fixture
def campaign_dir(tmp_path):
    (tmp_path / "campaign.toml").write_text(CAMPAIGN, encoding="utf-8")
    (tmp_path / "story.toml").write_text(GOOD, encoding="utf-8")
    for name, text in ROOM_TOML.items():
        (tmp_path / name).mkdir()
        (tmp_path / name / f"{name.lower()}.field.toml").write_text(text, encoding="utf-8")
    return tmp_path


def data(**kw):
    story, probs = storyfile.parse(GOOD)
    return storyreview.page_data(story, storyfile.lint(story, members=MEMBERS), **kw)


def page_json(html: str) -> dict:
    m = re.search(r"const D=(\{.*?\});\n", html, re.S)
    return json.loads(m.group(1).replace("<\\/", "</"))


# --------------------------------------------------------------------------- words
def test_starts_and_gates_in_a_readers_words():
    d = {s["id"]: s for s in data()["scenes"]}
    assert d["S01"]["start"] == "On entry, until `arrived`"
    assert d["S02"]["start"] == "Straight after S01"
    assert d["S03"]["start"] == "Talking to Lotte, after `bells_armed`"
    assert storyreview.describe_start({"starts": "press", "zone": "pulley", "ambient": True}) == \
        "Pressing at `pulley`; the player can walk"
    assert storyreview.describe_start({"starts": "step", "zone": "gust"}) == "Stepping onto `gust`"


def test_rooms_are_labelled_by_short_code_title_and_planned():
    d = data(rooms=[{"name": "HG_LIFT", "id": 31700, "title": "The Lift Landing", "npcs": [], "events": [],
                     "choices": []}])
    s = {x["id"]: x for x in d["scenes"]}
    assert s["S01"]["parts"][0]["room_label"] == "M1 · The Lift Landing"
    assert [p["room_label"] for p in s["S02"]["parts"]] == ["HG_TOWER", "HG_YARD_H · the yard with the airship "
                                                                       "landed (planned)"]
    assert s["S02"]["rooms_short"] == "HG_TOWER / HG_YARD_H"
    planned = [r for r in d["rooms"] if r["name"] == "HG_YARD_H"]
    assert planned and planned[0]["id"] is None and planned[0]["title"].endswith("(planned)")


def test_summary_counts_what_the_page_shows():
    assert data()["summary"] == ("3 scenes in 2 acts, 1 optional ATE, 1 conversation along the path and "
                                 "3 lines and examine texts that change.")


def test_anchors_keep_the_first_pages_links():
    assert storyreview.anchor("S01") == "s01" and storyreview.anchor("ATE-A") == "ate-a"


# --------------------------------------------------------------------------- colour
@pytest.mark.parametrize("color", ["#86b4e6", "#f08a80", "#ffffff", "#000000", "#777777", "#ffff00", "#2f5f8f"])
def test_every_side_colour_reads_on_both_papers(color):
    light = storyreview.readable(color, (storyreview.LIGHT_PAPER, "#fbfaf7"))
    dark = storyreview.readable(color, (storyreview.DARK_PAPER, storyreview.NIGHT))
    for c, grounds in ((light, (storyreview.LIGHT_PAPER, "#fbfaf7")), (dark, (storyreview.DARK_PAPER, storyreview.NIGHT))):
        assert all(storyreview.contrast(c, g) >= storyreview.TEXT_FLOOR for g in grounds), (color, c)


def test_a_readable_colour_is_left_as_it_is():
    assert storyreview.readable("#86b4e6", (storyreview.DARK_PAPER,)) == "#86b4e6"
    assert storyreview.readable("#86b4e6", (storyreview.LIGHT_PAPER,)) != "#86b4e6"


def test_sides_and_characters_reach_the_page():
    d = data()
    assert [s["name"] for s in d["sides"]] == ["Burmecian", "Alexandrian"]
    assert d["chars"] == {"Freya": 0, "Steiner": 1, "Pell": 0}            # Lotte has no side: the "others" colour


# --------------------------------------------------------------------------- the page
def test_render_inlines_the_data_and_escapes_what_could_break_out():
    story, _ = storyfile.parse(GOOD)
    story["story"]["title"] = 'Tom & "Jerry" <b>'
    story["scene"][0]["part"][0]["lines"][0]["say"] = "</script><script>alert(1)</script>"
    html = storyreview.render(storyreview.page_data(story))
    assert html.count("</script>") == 1                                    # only the page's own
    assert "<title>Tom &amp; &quot;Jerry&quot; &lt;b&gt; script review</title>" in html
    back = page_json(html)
    assert back["scenes"][0]["parts"][0]["lines"][0]["say"] == "</script><script>alert(1)</script>"


def test_every_data_key_the_page_reads_is_written():
    """The template reads D.<key>; a key page_data stopped writing would render as nothing, silently."""
    page = storyreview.template()
    used = set(re.findall(r"\bD\.(\w+)", page))
    assert used and used <= set(data().keys()), used - set(data().keys())


def test_the_page_fetches_nothing():
    page = storyreview.template()
    assert not re.search(r"""(?:src|href)\s*=\s*["']https?:""", page)
    assert "@import" not in page and "fonts.googleapis" not in page


def test_the_template_ships_in_the_wheel():
    py = (Path(storyreview.__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    section = py.split("[tool.setuptools.package-data]", 1)[1].split("\n[", 1)[0]
    assert '"data/story_review.html"' in section


# --------------------------------------------------------------------------- write + the verb
def test_write_reads_each_rooms_standing_text(campaign_dir):
    out, d = storyreview.write(campaign_dir)
    assert out == campaign_dir / "story-review.html" and out.is_file()
    rooms = {r["name"]: r for r in d["rooms"]}
    assert rooms["HG_LIFT"]["npcs"] == [{"name": "Old_Pell", "text": "Up you come.[PAGE]Mind your feet."}]
    assert rooms["HG_LIFT"]["events"][0]["name"] == "winch" and rooms["HG_LIFT"]["key"] == "M1"
    assert rooms["HG_CLOISTER"]["npcs"][0]["requires_flag"] == "arrived"
    assert rooms["HG_CLOISTER"]["choices"][0]["options"] == [{"text": "Yes", "reply": "Good."},
                                                            {"text": "No", "reply": ""}]
    assert rooms["HG_TOWER"]["npcs"] == [] and rooms["HG_TOWER"]["title"] == "HG_TOWER"   # no field.toml yet
    assert d["problems"] == [] and d["source"].endswith("/story.toml")
    assert page_json(out.read_text(encoding="utf-8"))["title"] == "Test Heights"


def test_write_lists_the_lints_problems(campaign_dir):
    path = campaign_dir / "story.toml"
    path.write_text(GOOD.replace('requires = ["bells_armed"]\nroom', 'requires = ["bells_rung"]\nroom'),
                    encoding="utf-8")
    _, d = storyreview.write(path, campaign_dir / "x.html")
    assert [p["level"] for p in d["problems"]] == ["error"] and "bells_rung" in d["problems"][0]["text"]


def test_cli_story_review_writes_the_page(campaign_dir, capsys, tmp_path):
    pre = tmp_path / "pre.md"
    pre.write_text("**When.** After the war.\n\n- one\n- two\n", encoding="utf-8")
    out = tmp_path / "page.html"
    assert cli.main(["story", "review", str(campaign_dir), "--out", str(out), "--preface", str(pre)]) == 0
    assert "3 scenes in 2 acts" in capsys.readouterr().out
    assert page_json(out.read_text(encoding="utf-8"))["preface"].startswith("**When.**")


def test_cli_story_review_without_a_story(tmp_path, capsys):
    assert cli.main(["story", "review", str(tmp_path)]) == 2
    assert "no story file here" in capsys.readouterr().err
