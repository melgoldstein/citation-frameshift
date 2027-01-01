"""The sum over all walks must equal the slow way: write down every single walk and add them up."""
import math
import random
import unittest

from frameshift.align import HOME, LOST, MORE, NO, OPEN, flipped, odds, planted, score


def every_walk(rows):
    """Yield (weight in bits, states) for every walk. A state is (offset, lost?)."""
    size, home = len(rows[0]), len(rows[0]) // 2

    def go(i, s, lost, bits, states):
        if i == len(rows):
            yield bits, states
            return
        for t in range(size):                                       # match number i at offset t
            if rows[i][t] is None:
                continue
            price = 0 if t == s else HOME if t == home else OPEN + MORE * (abs(t - s) - 1)
            yield from go(i + 1, t, False, bits - price + rows[i][t], states + [(t - home, False)])
        if s > 0:                                                    # number i is lost, the offset falls by one
            yield from go(i + 1, s - 1, True, bits - (LOST if lost else OPEN), states + [(s - 1 - home, True)])
    yield from go(0, home, False, 0.0, [])


class AllWalks(unittest.TestCase):
    def test_equals_writing_down_every_walk(self):
        rnd = random.Random(5)
        for _ in range(25):
            size, count = rnd.choice([3, 5]), rnd.randint(1, 5)
            rows = [[rnd.uniform(-6, 9) for _ in range(size)] for _ in range(count)]
            for row in rows:
                if rnd.random() < 0.3:
                    row[rnd.choice([0, size - 1])] = None            # an entry in front of the list or behind it
            walks = list(every_walk(rows))
            total = sum(2 ** b for b, _ in walks)
            healthy = sum(2 ** b for b, st in walks if all(s == (0, False) for s in st))
            got, where = odds(rows)
            self.assertAlmostEqual(got, math.log2((total - healthy) / healthy), places=6)
            self.assertAlmostEqual(got, score(rows), places=9)
            for i, p in enumerate(where):
                for s in range(-(size // 2), size // 2 + 1):
                    slow = sum(2 ** b for b, st in walks if st[i] == (s, False)) / total
                    self.assertAlmostEqual(p[s], slow, places=8)
                self.assertAlmostEqual(p[None], sum(2 ** b for b, st in walks if st[i][1]) / total, places=8)

    def test_probabilities_add_up_to_one(self):
        rnd = random.Random(6)
        rows = [[rnd.uniform(-2, 5) for _ in range(25)] for _ in range(150)]
        for p in odds(rows)[1]:
            self.assertAlmostEqual(sum(p.values()), 1.0, places=6)

    def test_no_evidence_leaves_only_the_small_prior(self):
        self.assertAlmostEqual(score([[0.0] * 25 for _ in range(100)]), -1.90, places=2)        # 21% for 100 numbers: a careful reader asks for much more

    def test_control_keeps_the_evidence_of_every_number(self):
        rows = [[float(i * j) for j in range(5)] for i in range(50)]
        mixed = flipped(rows, random.Random(1))
        self.assertTrue(all(new in (old, old[::-1]) for new, old in zip(mixed, rows)))
        self.assertNotEqual(mixed, rows)

    def test_planted_shift_moves_only_the_second_half(self):
        rows = [[0, 1, 2, 3, 4]] * 4
        self.assertEqual(planted(rows, 1), [[0, 1, 2, 3, 4]] * 2 + [[1, 2, 3, 4, None]] * 2)
        self.assertEqual(NO, float("-inf"))


if __name__ == "__main__":
    unittest.main()
