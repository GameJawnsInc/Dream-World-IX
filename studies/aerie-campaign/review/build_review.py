"""Build Highgale Heights' story-review page from story.toml, with the kit's own page (`ff9mapkit story review`).

    py studies/aerie-campaign/review/build_review.py      -> studies/aerie-campaign/review/index.html

The same page any campaign gets from ``ff9mapkit story review``, plus two things of Highgale's: the README's *The
story* shown first, and the browser key the first review page used ("hg-script-review-1"), so notes already left in
it still show. The script itself is story.toml (SCRIPT.md's tables were retired into it, Script tab rung 3).
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CAMPAIGN = HERE.parent
KIT = CAMPAIGN.parents[1] / "ff9mapkit"
sys.path.insert(0, str(KIT))
from ff9mapkit import storyreview  # noqa: E402

assert Path(storyreview.__file__).resolve().is_relative_to(KIT.resolve()), storyreview.__file__


def readme_story() -> str:
    """The README's *The story* section, as Markdown."""
    text = (CAMPAIGN / "README.md").read_text(encoding="utf-8")
    body = text.split("\n## The story\n", 1)[1]
    return body.split("\n## ", 1)[0].strip()


def main() -> None:
    out, data = storyreview.write(CAMPAIGN, HERE / "index.html", preface=readme_story(),
                                  store_key="hg-script-review-1")
    print(f"wrote {out}: {data['summary']}"
          + (f" {len(data['problems'])} problem(s) listed." if data["problems"] else ""))


if __name__ == "__main__":
    main()
