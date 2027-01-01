"""The page: works from one file, and a title cannot break out of it."""
import json
import re
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from frameshift import page
from frameshift.paper import CLOSE, OPEN
from frameshift.report import check
from tests.helpers import lose, made_up


class Page(unittest.TestCase):
    def write(self, papers):
        with tempfile.TemporaryDirectory() as folder:
            return page.write(Path(folder) / "new" / "x.html", papers).read_text(encoding="utf-8")

    def test_title_cannot_end_the_script(self):
        paper = lose(made_up(), 20)
        paper.title = "</script><script>alert(1)</script><!--"
        html = self.write([page.describe(paper, check(paper), "x")])
        self.assertEqual(html.count("<script"), 1)
        data = json.loads(re.search(r"const PAPERS = (.*);\n", html)[1])
        self.assertEqual(data[0]["title"], paper.title)

    def test_no_network(self):
        html = self.write([])
        self.assertEqual(set(re.findall(r"https?://[^\"' )]+", html)), {"http://www.w3.org/2000/svg"})

    def test_sentences_name_both_sources(self):
        paper = lose(made_up(), 20)
        shown = page.describe(paper, check(paper), "x")
        self.assertEqual(len(shown["sentences"]), 6)
        for s in shown["sentences"]:
            self.assertEqual(s["entry"], s["n"] - 1)
            self.assertEqual(s["printed"], paper.entries[s["n"] - 1].text)
            self.assertEqual(s["meant"], paper.entries[s["n"] - 2].text)
            self.assertEqual(s["cited"], str(s["n"]))

    def test_quotes_are_exact(self):
        paper, size = made_up(together=2), 40
        paper.add_sentence(f"Seen by Smith [{OPEN}31{CLOSE}] and Lee [{OPEN}32{CLOSE}] " + " ".join(e.title for e in paper.entries[30:32]) + ".")
        paper = lose(paper, 20)
        shown = page.clearest(paper, check(paper), size)
        self.assertGreater(len(shown), 8)
        for s in shown:
            printed = s["before"] + s["cited"] + s["behind"].rstrip("\u2026")
            self.assertTrue(any(printed.lstrip("\u2026") in b + c + a for b, c, a in paper.spots[s["n"]]), printed)

    def test_numbers_that_say_nothing_are_named(self):
        paper = lose(made_up(), 20)
        del paper.cites[30], paper.spots[30]
        shown = page.describe(paper, check(paper), "x")
        self.assertEqual((30 in shown["cited"], 31 in shown["cited"]), (False, True))
        self.assertIn("1 place too high", " ".join(shown["finding"]))

    def test_page_never_writes_text_as_html(self):
        self.assertNotIn("innerHTML", Path(page.__file__).with_name("page.html").read_text(encoding="utf-8"))

    def test_weak_and_unsure_numbers_are_not_shown_as_proof(self):
        paper = lose(made_up(), 20)
        result = check(paper)

        def shown(rows, unsure):
            return [s["n"] for s in page.clearest(paper, SimpleNamespace(rows=rows, unsure=unsure, entry=result.entry), 40)]
        self.assertIn(30, shown(result.rows, []))
        self.assertNotIn(30, shown(result.rows, [30]))
        self.assertNotIn(30, shown([row if n != 30 else [0.0] * len(row) for n, row in enumerate(result.rows, 1)], []))

    def test_precise_sentences_come_first(self):
        paper = lose(made_up(), 20)
        result = check(paper)
        best = page.clearest(paper, result, 1)[0]["n"]
        paper.cites[best] = [(b, w, 9) for b, w, _ in paper.cites[best]]       # now it is one number of nine in its sentence
        self.assertNotEqual(page.clearest(paper, result, 1)[0]["n"], best)

    def test_healthy_paper_shows_no_wrong_source(self):
        paper = made_up()
        shown = page.describe(paper, check(paper), "x")
        self.assertEqual((shown["stretches"], shown["sentences"], set(shown["means"])), ([], [], {0}))


if __name__ == "__main__":
    unittest.main()
