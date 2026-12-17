"""The glossary exists twice: `docs/GLOSSARY.md` and `site/glossary.html`. Both must list the same terms, in order."""

import html
import re
import unittest

from tests.helpers import ROOT

SITE = ROOT / "site"


class GlossaryTests(unittest.TestCase):
    def test_glossary_page_covers_every_docs_term(self) -> None:
        """site/glossary.html mirrors docs/GLOSSARY.md. A term added to the docs must reach the site."""
        text = html.unescape(re.sub(r"<[^>]+>", "", (SITE / "glossary.html").read_text(encoding="utf-8")))
        terms = []
        for line in (ROOT / "docs/GLOSSARY.md").read_text(encoding="utf-8").splitlines():
            if line.startswith("| ") and not line.startswith(("| ---", "| |", "|---")):
                first = line.split("|")[1].strip().replace("**", "").replace("`", "")
                if first and first not in {"Term", "Role ID", "Outcome", "Code", "TODO: UNCONFIRMED"}:
                    terms.append(first)
        self.assertGreater(len(terms), 100)
        missing = [t for t in terms if t not in text]
        self.assertEqual(
            missing,
            [],
            "terms in docs/GLOSSARY.md missing from site/glossary.html. Fix: add each term to site/glossary.html in its alphabetical place",
        )

    def test_glossary_tables_are_alphabetical(self) -> None:
        """Every glossary table is sorted by its first column, in the docs and on the site (see AGENTS.md)."""

        def sort_key(cell: str) -> str:
            text = html.unescape(re.sub(r"<[^>]+>", "", cell)).replace("**", "").replace("`", "")
            return re.sub(r"^[^0-9A-Za-z]+", "", text.strip()).casefold()

        tables: list[tuple[str, list[str]]] = []
        rows: list[str] | None = None
        for line in (ROOT / "docs/GLOSSARY.md").read_text(encoding="utf-8").splitlines():
            if line.startswith("|---"):
                rows = []
                tables.append(("docs/GLOSSARY.md", rows))
            elif line.startswith("|") and rows is not None:
                rows.append(line.split("|")[1])
            else:
                rows = None
        page = (SITE / "glossary.html").read_text(encoding="utf-8")
        for body in re.findall(r"<tbody>(.*?)</tbody>", page, re.DOTALL):
            tables.append(("site/glossary.html", re.findall(r"<tr><td>(.*?)</td>", body, re.DOTALL)))
        self.assertGreaterEqual(len(tables), 14)
        for name, cells in tables:
            keys = [sort_key(c) for c in cells]
            self.assertEqual(
                keys,
                sorted(keys),
                f"{name}: a table is not alphabetical; first column {cells}. Fix: move the new row to its sorted place in this table, in both docs/GLOSSARY.md and site/glossary.html",
            )
