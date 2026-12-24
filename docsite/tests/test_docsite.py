"""The Manual's gates, as tests. Run: py -m pytest docsite/tests -q  (from the repo root).

These are the rung-0/1 gates from studies/interactive-docs/PLAN.md: GitHub-parity slugs (the
double-hyphen trap), link/anchor validation with TEETH, the nav auto-bucket, the generated CLI
census, and search sampling. The full-corpus build runs ONCE per session (module fixture) --
the corpus is the fixture, so these tests cannot silently pass on an empty room.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import build as B  # noqa: E402


# ------------------------------------------------------------------------ GitHub-parity markdown

def test_a_list_may_follow_a_paragraph_line():
    html = B.render_markdown("**Build new places**\n- Paint\n- Walk\n")
    assert html.count("<li>") == 2 and "- Paint" not in html


def test_item_content_nests_at_the_items_own_indent():
    """Two or three spaces are enough, as on GitHub: a fence, a paragraph and a nested list all
    stay inside their item, and the numbering goes on after them."""
    html = B.render_markdown("1. One\n\n   ```toml\n   [[gateway]]\n   ```\n\n   More.\n   - sub\n"
                             "2. Two\n")
    assert html.count("<ol>") == 1 and html.count("<li>") == 3
    assert html.count('<div class="codehilite"><pre>') == 1 and "toml" not in html
    assert html.index("More.") < html.index("sub") < html.index("</ol>")


def test_the_renderer_keeps_what_the_docs_use():
    md = B.render_markdown
    assert "<dt><strong>Field</strong></dt>" in md("**Field**\n: One screen.\n")
    assert "<td><code>a|b</code></td>" in md("| h |\n|---|\n| `a\\|b` |\n")
    assert '<p class="x">' in md('<p class="x">\n<button>b</button>\n</p>\n')
    assert "<s>gone</s>" in md("~~gone~~")
    assert "&lt;id&gt;" in md("```nosuchlang\n<id>\n```\n")     # an unknown language: plain, escaped


@pytest.mark.parametrize("html,leaks", [
    ("<p>Intro\n- one\n- two</p>", 2),
    ("<p>- one</p>", 1),
    ("<ul>\n<li>outer\n  - inner</li>\n</ul>", 1),          # a tight item has no <p> to look in
    ("<p>Steps:\n2. two</p>", 1),
    ("<p><code>toml\n[[gateway]] id = 1</code></p>", 1),
    ("<ul>\n<li>one</li>\n</ul>\n<p>a - b, <code>python x.py</code></p>", 0),
    ("<pre><code>- one\n2. two</code></pre>", 0),
    ("<p><strong>bold</strong>\n-1 is a number, 1995.</p>", 0),
])
def test_list_gate_has_teeth(html, leaks):
    assert len(B.list_gate({"x.html": html})) == leaks


def test_list_gate_sees_a_fence_the_parser_read_as_inline_code():
    """Through the real renderer: a fence indented too far under a paragraph line is no fence."""
    html = B.render_markdown("Text\n      ```toml\n      [[gateway]]\n      ```\n")
    assert len(B.list_gate({"x.html": html})) == 1
    assert B.list_gate({"x.html": B.render_markdown("Run `` python x.py `` now")}) == []


# ------------------------------------------------------------------------------- slug parity

@pytest.mark.parametrize("text,slug", [
    ("Fork a field", "fork-a-field"),
    ("`[field]` (required)", "field-required"),
    # THE DOUBLE-HYPHEN TRAP: GitHub strips punctuation without collapsing the hyphens that
    # surrounding spaces become. "a / b" -> "a--b", never "a-b".
    ("deploy-campaign / deploy-journey", "deploy-campaign--deploy-journey"),
    ("7. CLI command reference", "7-cli-command-reference"),
    ("[[npc]] (optional, repeatable)", "npc-optional-repeatable"),
    ("Speaker names & the dialogue tail", "speaker-names--the-dialogue-tail"),
    ("UPPER_case_and-dashes", "upper_case_and-dashes"),
])
def test_github_slug_parity(text, slug):
    assert B.github_slug(text) == slug


def test_duplicate_headings_dedupe_like_github():
    html = "<h2>Same</h2><h2>Same</h2><h2>Same</h2>"
    out, toc, census = B.assign_heading_ids(html)
    assert [t["id"] for t in toc] == ["same", "same-1", "same-2"]
    assert 'id="same-1"' in out


def test_relpath():
    assert B._relpath("docs/FORMAT.html", "index.html") == "docs/FORMAT.html"
    assert B._relpath("index.html", "docs/tutorials/06.html") == "../../index.html"
    assert B._relpath("docs/a.html", "docs/b.html") == "a.html"


def test_a_hidden_option_stays_off_its_verb_s_page():
    """An option argparse's own --help hides (help=SUPPRESS: world-island's old --coast abbreviations, the hidden
    --game of a few verbs) is not a row of the page: it printed as '==SUPPRESS==' beside its flags."""
    import argparse
    p = argparse.ArgumentParser(prog="v")
    p.add_argument("--coastnav-policy", choices=("a", "b"), default="a", help="the shown one")
    p.add_argument("--coast", dest="coastnav_policy", choices=("a", "b"), default=argparse.SUPPRESS,
                   help=argparse.SUPPRESS)
    html = B._verb_page_html("v", p, "")
    assert "the shown one" in html and "SUPPRESS" not in html and "<code>--coast COASTNAV_POLICY" not in html


# --------------------------------------------------------------------------- the corpus build

@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("site")
    pages = B.build(out)
    return out, pages


def test_every_source_has_a_page(site):
    out, pages = site
    srcs = B.collect_sources()
    assert len(srcs) >= 45, "the docs corpus shrank drastically -- wrong repo root?"
    for src in srcs:
        rel = B.out_rel(src)
        assert rel in pages and (out / rel).is_file(), f"no page for {src}"


def test_no_built_page_leaks_a_list_or_a_fence(site):
    """The gate again, over the written files: what a reader gets, template and all."""
    out, pages = site
    assert B.list_gate({rel: (out / rel).read_text(encoding="utf-8") for rel in pages}) == []


def test_cli_reference_census_matches_the_parser(site):
    out, pages = site
    verb_pages = [r for r in pages if r.startswith("reference/cli/") and r != "reference/cli/index.html"]
    # the truth is the parser, never prose
    sys.path.insert(0, str(B.REPO / "ff9mapkit"))
    import argparse

    from ff9mapkit import cli as _cli
    argv0, sys.argv = sys.argv, ["ff9mapkit"]
    try:
        parser = _cli.build_parser()
    finally:
        sys.argv = argv0
    sub = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
    assert len(verb_pages) == len(sub.choices)
    assert len(verb_pages) > 100, "the CLI census collapsed -- partial introspection?"
    idx = (out / "reference/cli/index.html").read_text(encoding="utf-8")
    assert f"<strong>{len(verb_pages)}</strong>" in idx


def test_search_index_finds_the_sampled_terms(site):
    out, _ = site
    index = json.loads((out / "static" / "search.json").read_text(encoding="utf-8"))
    body = {e["u"]: (e["t"] + " " + " ".join(e["h"]) + " " + e["b"]).lower() for e in index}
    assert any("walkmesh" in v for v in body.values())
    assert any("gateway" in v for v in body.values())
    hits = [u for u, v in body.items() if "walkmesh" in v]
    assert "ff9mapkit/docs/FORMAT.html" in hits


def test_nav_lists_every_page_or_buckets_it(site):
    _, pages = site
    sections = B.load_nav(pages)
    listed = {r for s in sections for r in s["pages"]}
    for rel in pages:
        if rel == "index.html" or rel.startswith("reference/cli/"):
            continue
        assert rel in listed, f"{rel} fell out of the nav (auto-bucket broke)"
    assert "reference/cli/index.html" in listed


def test_nav_missing_entry_fails(tmp_path, monkeypatch, site):
    _, pages = site
    bad = tmp_path / "nav.toml"
    bad.write_text('[[section]]\ntitle = "X"\npages = ["no/such/file.md"]\n', encoding="utf-8")
    monkeypatch.setattr(B, "HERE", tmp_path)
    with pytest.raises(SystemExit):
        B.load_nav(pages)


def test_broken_link_is_a_build_error(site):
    """The validator has teeth: a synthetic page with a dead href must produce an error."""
    _, pages = site
    fake = B.Page(src=B.REPO / "README.md", rel="README.html", title="x",
                  body='<a href="ff9mapkit/docs/NO_SUCH_FILE.md">x</a>', census={})
    rw = B.LinkRewriter(pages, B.HERE / "assets" / "shots")
    rw.rewrite(fake)
    assert any("broken link" in e for e in rw.errors)


# --------------------------------------------------------------- the "What can I do?" catalog

def test_wcid_cards_are_well_formed(site):
    """Every catalog card keeps the three-part contract (what you get / how to try it / where to
    go deeper) -- a half-authored card is a test failure, not a shipped stub."""
    import re as _re
    out, pages = site
    page = pages.get("what-can-i-do.html")
    assert page is not None, "docsite/pages/what-can-i-do.md vanished"
    cards = [t for t in page.toc if t["level"] == 2]
    assert len(cards) >= 20, f"the catalog shrank to {len(cards)} cards"
    sections = _re.split(r"^## ", page.raw, flags=_re.M)[1:]
    assert len(sections) == len(cards)
    for sec in sections:
        title = sec.splitlines()[0]
        for label in ("**You get:**", "**Try it:**", "**Go deeper:**"):
            assert label in sec, f"card {title!r} is missing its {label} line"


def test_wcid_shuffle_is_wired(site):
    """The shuffle enhancement's three legs -- page buttons, the site.mjs module, the card CSS --
    must all be present; losing any one leaves a dead button or an unstyled list."""
    out, pages = site
    html = (out / "what-can-i-do.html").read_text(encoding="utf-8")
    assert 'id="wcid-shuffle"' in html and 'id="wcid-all"' in html
    mjs = (out / "static" / "site.mjs").read_text(encoding="utf-8")
    for needle in ("wcid-shuffle", "wcid-all", "wcid-card", "wcid-solo", "wcid-pick"):
        assert needle in mjs, f"site.mjs lost the shuffle hook {needle!r}"
    css = (out / "static" / "site.css").read_text(encoding="utf-8")
    for needle in (".wcid-card", "article.wcid-solo .wcid-card.wcid-pick"):
        assert needle in css, f"site.css lost the card rule {needle!r}"
