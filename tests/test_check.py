"""From a paper to the verdict: the right place, the right words, and no alarm where there is nothing."""
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from frameshift.evidence import BAND, Fit, learn, words
from frameshift.paper import CLOSE, OPEN, Entry, Paper
from frameshift.report import LIMIT, check, in_words, spans, table
from tests.helpers import double, lose, made_up


def fake(rows, together=1):
    """A paper of which only the bits count. So many numbers stand together in one sentence."""
    return mock.Mock(matrix=lambda _: rows, near={n: {f"sentence{(n - 1) // together}"} for n in range(1, len(rows) + 1)})


class Verdict(unittest.TestCase):
    def test_healthy_paper(self):
        r = check(made_up())
        self.assertEqual(r.verdict, "no shift found")
        self.assertEqual(r.stretches, [])
        self.assertEqual(r.entry(17), 17)

    def test_lost_entry_is_found_at_its_place(self):
        r = check(lose(made_up(), 20))
        self.assertEqual([(s.first, s.last, s.offset) for s in r.stretches], [(20, 20, None), (21, 39, -1)])
        self.assertIsNone(r.entry(20))
        self.assertEqual(r.entry(21), 20)
        self.assertIn("[21] to the end: 1 place too high. [21] means entry 20.", in_words(r))
        self.assertIn("[20]: no entry in the list belongs to this number.", in_words(r))

    def test_three_lost_entries(self):
        r = check(lose(made_up(), 11, 3))
        self.assertEqual([(s.first, s.last, s.offset) for s in r.stretches], [(11, 13, None), (14, 37, -3)])

    def test_doubled_entry(self):
        r = check(double(made_up(), 15, 2))
        last = r.stretches[-1]
        self.assertEqual((last.offset, last.last), (2, 40))
        self.assertIn(last.first, (15, 16, 17))         # both copies fit the numbers 15 and 16
        self.assertEqual(r.entry(30), 32)

    def test_list_without_titles_says_cannot_tell(self):
        paper = lose(made_up(), 20)
        for e in paper.entries:
            e.title, e.names = "", []
        self.assertEqual(check(paper).verdict, "cannot tell")

    def test_entry_without_a_title_says_nothing(self):
        paper = made_up()
        paper.entries[9].title = ""
        for row, n in zip(Fit(paper).matrix(table()), range(1, 41)):
            if abs(10 - n) <= BAND:
                self.assertEqual(row[BAND + 10 - n], 0.0)

    def test_text_in_another_language_is_no_alarm(self):
        paper = made_up()
        paper.cites = {n: [("qqqq wwww", "qqqq wwww rrrr", 1)] for n in paper.cites}
        self.assertEqual(check(paper).verdict, "cannot tell")

    def test_badly_fitting_list_without_clear_sentences_is_no_slip(self):
        """Many weak hints for one shift add up, but nobody can say with a good conscience which entries are meant."""
        rows = [[None if not 0 <= n + s < 40 else 1.4 if s == 1 and n >= 12 else -1.5 for s in range(-BAND, BAND + 1)] for n in range(40)]
        weak = fake(rows)
        r = check(None, weak)
        self.assertGreater(r.score, LIMIT)
        self.assertEqual((r.verdict, r.stretches), ("cannot tell", []))
        self.assertIn("too few sentences say clearly", in_words(r)[0])
        rows[20][BAND + 1], rows[5][BAND] = 3.0, 8.0                    # a clear sentence of a number that did not slip is no witness
        rows[30][BAND + 1] = 2.9
        self.assertEqual(check(None, weak).verdict, "cannot tell")
        rows[30][BAND + 1] = 3.0
        self.assertEqual(check(None, weak).verdict, "shifted")
        rows[30][BAND + 1], rows[21][BAND + 1] = 2.9, 3.0
        self.assertEqual([check(None, fake(rows, together)).verdict for together in (1, 2)], ["shifted", "cannot tell"])    # [21, 22]: one witness

    def test_limit(self):
        def paper(bits):
            rows = [[None if not 0 <= n + s < 40 else bits if s == 1 and n >= 36 else -1.5 for s in range(-BAND, BAND + 1)] for n in range(40)]
            return check(None, fake(rows))
        bits = next(b / 100 for b in range(300, 800) if paper(b / 100).score >= 3.0)
        self.assertLess(paper(bits).score, 3.1)
        self.assertEqual((paper(bits).verdict, paper(bits - 0.01).verdict), ("shifted", "cannot tell"))

    def test_both_planted_shifts_must_be_found(self):
        for found in ((9, 1), (1, 9)):
            with mock.patch("frameshift.report.score", side_effect=found):
                self.assertEqual(check(made_up()).verdict, "cannot tell")

    def test_planted_shift_needs_clear_sentences_too(self):
        """The self-test must ask for the same as the test: a score above the limit and two clear sentences."""
        rows = [[None if not 0 <= n + s < 40 else (2.9 if n else 8.0) if s == 0 else -1.5 for s in range(-BAND, BAND + 1)] for n in range(40)]
        self.assertEqual(check(None, fake(rows)).verdict, "cannot tell")
        for row in rows:
            row[BAND] = 3.0
        self.assertEqual(check(None, fake(rows)).verdict, "no shift found")

    def test_slip_at_the_edge_is_not_repaired(self):
        r = check(double(made_up(60), 15, BAND))
        self.assertEqual(r.stretches[-1].offset, BAND)
        self.assertIsNone(r.entry(40))
        self.assertIn("12 places or more too low", in_words(r)[-2] + in_words(r)[-1])

    def test_unsure_numbers_are_named(self):
        r = check(lose(made_up(), 20))
        self.assertEqual(r.unsure, [n for n, p in enumerate(r.where, 1) if max(p.values()) < 0.9])
        self.assertIn(20, r.unsure)
        self.assertIn("Less than 90% sure about [20].", in_words(r))
        self.assertEqual(check(made_up()).unsure, [])
        self.assertEqual(spans([9, 10, 17, 18, 19, 25]), "[9], [10], [17] to [19], [25]")

    def test_same_score_in_every_run(self):
        """Two parts of a name may be equally long. Python orders sets by chance, the program must not."""
        code = ("from frameshift.evidence import Fit; from frameshift.paper import Entry, Paper; "
                "print(Fit(Paper([Entry('t', ['Garcia Marcos Lopezz']), Entry('u', ['Abcd Efgh Ijkl'])])).first)")
        said = {subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True, cwd=Path(__file__).parents[1],
                               env={**os.environ, "PYTHONHASHSEED": str(seed)}).stdout for seed in range(4)}
        self.assertEqual(said, {"['garcia', 'abcd']\n"})


class Evidence(unittest.TestCase):
    def test_one_sentence_with_many_numbers_counts_like_three(self):
        many = made_up(size=40, together=20)
        fit = Fit(many)
        self.assertAlmostEqual(sum(fit.trust[n] for n in range(1, 21)), 3.0)
        self.assertEqual(set(Fit(made_up(together=3)).trust.values()), {1.0})
        full = table()[fit.features(5, 5)]
        self.assertAlmostEqual(fit.matrix(table())[4][BAND], full * 3 / 20)

    def test_precise_place_is_preferred(self):
        paper = made_up(size=30)
        paper.cites[5].append(("a sentence about everything", "a sentence about everything", 25))
        self.assertNotIn("everyt", Fit(paper).near[5])

    def test_rest_of_the_sentence_is_evidence(self):
        paper = made_up(size=30)
        told, title = paper.cites[5][0][0], paper.entries[4].title
        paper.cites[5] = [("nothing here", f"nothing here {title}", 1)]
        self.assertTrue(Fit(paper).features(5, 5)[2], told)

    def test_no_word_counts_twice(self):
        fit = Fit(made_up(size=30))
        self.assertFalse(any(fit.rest[n] & fit.near[n] for n in fit.numbers))

    def test_what_the_table_learns_from(self):
        """Number n with entry n is a true pair, with an entry 3 to 12 places away a wrong one. Rows of numbers say nothing."""
        asked = []
        fit = mock.Mock(numbers=[20, 21], trust={20: 1.0, 21: 0.5}, size=40, features=lambda n, m: asked.append((n, m)) or (n == m,))
        learned = learn([fit])
        self.assertEqual(sorted(set(asked)), [(20, m) for m in range(8, 33) if m == 20 or abs(m - 20) > 2])
        self.assertEqual(sorted(learned), [(False,), (True,)])
        many = learn([mock.Mock(numbers=range(1, 401), trust=dict.fromkeys(range(1, 401), 1.0), size=400, features=lambda n, m: (n == m,))])
        self.assertEqual(many, {(True,): 8.0, (False,): -4.0})

    def test_no_entry_outside_the_list(self):
        rows = Fit(made_up()).matrix(table())
        self.assertEqual([x is None for x in rows[0]], [True] * BAND + [False] * (BAND + 1))

    def test_words(self):
        self.assertEqual(words("Müller's HIV-positive p53 study of the 2019 cohorts"), {"muller", "hiv", "positi", "hiv-po", "p53", "cohort"})

    def test_author_name_is_evidence(self):
        paper = Paper([Entry("Alpha beta gamma delta", ["Riddell"]), Entry("Kappa lambda omicron sigma", ["Weijs"])])
        paper.add_sentence("As Weijs et al. " + OPEN + "2" + CLOSE + " wrote.")
        fit = Fit(paper)
        self.assertGreater(table()[fit.features(2, 2)], table()[fit.features(2, 1)] + 3)


if __name__ == "__main__":
    unittest.main()
