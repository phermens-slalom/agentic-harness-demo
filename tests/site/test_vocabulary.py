"""One vocabulary and one metaphor across the site and the project docs.

The canonical terms are in docs/tech/CONTROL_PLANE.md (section "Vocabulary"). This test fails when a retired
term appears on any site page, or in any doc outside docs/tech/comparisons/, docs/CHANGELOG.md and
docs/WORKLOG.md. Code (Markdown code spans and fences, HTML <code> and <pre>) is skipped, so file and folder
names such as app/harness/ may stay.

The metaphor's words are allowed in exactly three places: site/story.html, one paragraph on the home page that
links to the story page, and the one paragraph of docs/VISION.md that says "We build two things".
"""

from __future__ import annotations

import re
import unittest
from html.parser import HTMLParser
from pathlib import Path
from typing import ClassVar

import pytest

from tests.helpers import ROOT

# Retired everywhere (case ignored). "Agentic Harness" was the old product name.
RETIRED_TERMS = [
    "golden path",
    "paved road",
    "insurance",
    "agentic harness",
]

# The metaphor's words (case ignored, whole words, plural allowed).
CAR_WORDS = [
    "car",
    "chassis",
    "driver",
    "fleet",
    "garage",
    "mechanic",
    "number plate",
    "roadworthy",
    "toll gate",
    "transmission",
    "vehicle",
    "workshop",
]

# Where the metaphor may appear.
METAPHOR_PAGE = "site/story.html"
HOME_PAGE = "site/index.html"
VISION = "docs/VISION.md"
VISION_MARKER = "We build two things"

# Docs that are history or third-party comparisons, so not checked.
EXEMPT_DOCS = ("docs/CHANGELOG.md", "docs/WORKLOG.md", "docs/tech/comparisons/")

# The vocabulary table itself names the retired terms.
CONTROL_PLANE = "docs/tech/CONTROL_PLANE.md"


def _pattern(words: list[str], plural: bool) -> re.Pattern[str]:
    suffix = "s?" if plural else ""
    alternatives = "|".join(re.escape(w).replace(r"\ ", r"\s+") + suffix for w in words)
    return re.compile(rf"\b(?:{alternatives})\b", re.IGNORECASE)


RETIRED = _pattern(RETIRED_TERMS, plural=False)
CARS = _pattern(CAR_WORDS, plural=True)


class _Chunk:
    """A run of prose with the line it starts on and the paragraph it belongs to."""

    def __init__(self, line: int, text: str, paragraph: int) -> None:
        self.line, self.text, self.paragraph = line, text, paragraph


class _HtmlProse(HTMLParser):
    """Visible text and alt, title and aria-label values, outside <code>, <pre>, <script> and <style>."""

    SKIP: ClassVar[set[str]] = {"code", "pre", "script", "style"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.chunks: list[_Chunk] = []
        self.story_paragraphs: set[int] = set()
        self._skip = 0
        self._paragraphs: list[int] = []
        self._count = 0

    def _current(self) -> int:
        return self._paragraphs[-1] if self._paragraphs else 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: v or "" for k, v in attrs}
        if tag in self.SKIP:
            self._skip += 1
        if tag == "p":
            self._count += 1
            self._paragraphs.append(self._count)
        # Only a link inside a <p> marks a teaser: nav and footer links to the story sit outside paragraphs.
        if tag == "a" and a.get("href", "").startswith("story.html") and self._paragraphs:
            self.story_paragraphs.add(self._current())
        for key in ("alt", "title", "aria-label"):
            if a.get(key):
                self.chunks.append(_Chunk(self.getpos()[0], a[key], self._current()))

    def handle_endtag(self, tag: str) -> None:
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        if tag == "p" and self._paragraphs:
            self._paragraphs.pop()

    def handle_data(self, data: str) -> None:
        if not self._skip and data.strip():
            self.chunks.append(_Chunk(self.getpos()[0], data, self._current()))


def _html_chunks(path: Path) -> tuple[list[_Chunk], set[int]]:
    parser = _HtmlProse()
    parser.feed(path.read_text(encoding="utf-8"))
    return parser.chunks, parser.story_paragraphs


def _markdown_chunks(path: Path) -> list[_Chunk]:
    """One chunk per line, numbered by blank-line paragraph, without code fences or code spans."""
    chunks: list[_Chunk] = []
    paragraph, in_fence = 1, False
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if not line.strip():
            paragraph += 1
            continue
        chunks.append(_Chunk(number, re.sub(r"`[^`]*`", "", line), paragraph))
    return chunks


def _without_vocabulary_table(chunks: list[_Chunk], path: Path) -> list[_Chunk]:
    text = path.read_text(encoding="utf-8").splitlines()
    start = text.index("## Vocabulary") + 1
    end = next(i for i in range(start, len(text)) if text[i].startswith("#")) + 1
    return [c for c in chunks if not start <= c.line <= end]


def _site_pages() -> list[Path]:
    return sorted((ROOT / "site").glob("*.html"))


def _docs() -> list[Path]:
    docs = [ROOT / "README.md", *sorted((ROOT / "docs").rglob("*.md"))]
    return [p for p in docs if not _rel(p).startswith(EXEMPT_DOCS)]


def _rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def _offences() -> list[str]:
    found: list[str] = []
    for path in [*_site_pages(), *_docs()]:
        name = _rel(path)
        story_paragraphs: set[int] = set()
        if path.suffix == ".html":
            chunks, story_paragraphs = _html_chunks(path)
        else:
            chunks = _markdown_chunks(path)
        if name == CONTROL_PLANE:
            chunks = _without_vocabulary_table(chunks, path)

        allowed_paragraphs: set[int] = set()
        if name == VISION:
            allowed_paragraphs = {c.paragraph for c in chunks if VISION_MARKER in c.text}
        car_paragraphs: set[int] = set()

        for chunk in chunks:
            for m in RETIRED.finditer(chunk.text):
                found.append(f"{name}:{chunk.line}: retired term {m.group(0)!r}")
            if name == METAPHOR_PAGE:
                continue
            for m in CARS.finditer(chunk.text):
                if name == HOME_PAGE and chunk.paragraph in story_paragraphs:
                    car_paragraphs.add(chunk.paragraph)
                elif chunk.paragraph not in allowed_paragraphs:
                    found.append(f"{name}:{chunk.line}: metaphor word {m.group(0)!r}")
        if len(car_paragraphs) > 1:
            found.append(f"{name}: the metaphor appears in {len(car_paragraphs)} paragraphs; one teaser only")
    return found


class VocabularyTests(unittest.TestCase):
    def test_patterns_match_what_they_should(self) -> None:
        self.assertTrue(RETIRED.search("the Golden  Path"))
        self.assertTrue(CARS.search("two cars and a toll gate"))
        self.assertFalse(CARS.search("a card, a scarf and an engine"))

    def test_only_a_paragraph_link_to_the_story_marks_a_teaser(self) -> None:
        parser = _HtmlProse()
        parser.feed(
            '<nav><a href="story.html">Story</a></nav><h2>A fleet</h2><p>See <a href="story.html">it</a>.</p>'
        )
        self.assertEqual(parser.story_paragraphs, {1})
        heading = next(c for c in parser.chunks if "fleet" in c.text)
        self.assertNotIn(heading.paragraph, parser.story_paragraphs)

    # TODO: remove this marker in the last "Simplify N/5" PR to merge, once every page uses the vocabulary.
    @pytest.mark.xfail(reason="the Simplify 1/5 to 5/5 PRs clean the pages and docs", strict=False)
    def test_no_retired_terms_or_stray_metaphor(self) -> None:
        offences = _offences()
        self.assertEqual(offences, [], "\n".join(offences))


if __name__ == "__main__":
    unittest.main()
