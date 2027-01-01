"""How well does a citing sentence fit an entry of the reference list? The answer is a number in bits.

Nobody labels anything. In a collection of papers nearly every printed number is right, so "number n with entry n"
is an example of a true pair, and "number n with an entry a few lines away" is an example of a wrong pair.
For each kind of agreement (see `features`) the table holds log2(share among true pairs / share among wrong pairs).
Both entries come from the same paper, so common words of its topic do not count as evidence.
"""
import collections
import math
import re
import unicodedata
from functools import lru_cache

BAND = 12               # a printed number may be off by up to this many places
GROUP = 3               # one sentence that cites [20-60] is one piece of evidence, not forty: it counts like three
STOP = frozenset("""also although among analysis because been before being between both clinical could data different
does during each effect effects from have having however human important international into journal many medicine method
methods model more most much nature number only other over paper recent recently report reported reports research results
review reviews science sciences several should showed shown since some such studies study than that their them then there
therefore these they this those through thus under used using various very were what when where whereas which while will
with within without would""".split())


@lru_cache(300_000)
def plain(s):
    """Without accents, so that 'Müller' equals 'Muller'."""
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


@lru_cache(300_000)
def stem(w):
    return w[:6] if len(w) > 6 else w.rstrip("s")


def words(s):
    """The telling words of a text: at least four letters, or short with a digit or in capitals (HIV, p53)."""
    out = set()
    for w in re.findall(r"[^\W_][^\W_-]*(?:-[^\W_-]+)*", plain(s)):
        for v in {w, *w.split("-")}:
            low = v.lower()
            if v.isdigit() or low in STOP:
                continue
            if len(v) >= 4 or (len(v) >= 2 and (v.isupper() or any(c.isdigit() for c in v))):
                out.add(stem(low))
    return out


def surnames(s):
    return set(re.findall(r"[^\W\d_][^\W\d_'’-]{2,}", plain(s).lower()))


class Fit:
    """All that is needed to compare any citing sentence of one paper with any entry of its list."""

    def __init__(self, paper):
        self.size = len(paper.entries)
        self.titles = [words(e.title) for e in paper.entries]
        seen = collections.Counter(w for t in self.titles for w in t)
        self.weight = {w: math.log2((self.size + 1) / c) for w, c in seen.items()}     # a rare word tells more
        self.full = [sum(self.weight[w] for w in t) or 1.0 for t in self.titles]
        self.first = [min(surnames(e.names[0]), key=lambda w: (-len(w), w), default="") if e.names else "" for e in paper.entries]
        self.numbers = sorted(n for n in paper.cites if n <= self.size)
        self.near, self.rest, self.named, self.trust = {}, {}, {}, {}
        for n in self.numbers:
            fewest = min(p[2] for p in paper.cites[n])
            places = [p for p in paper.cites[n] if p[2] <= max(GROUP, fewest)]      # prefer the precise places
            near = " ".join(p[0] for p in places)
            self.near[n] = words(near)
            self.rest[n] = words(" ".join(p[1] for p in places)) - self.near[n]
            self.named[n] = surnames(near)
            self.trust[n] = min(1.0, GROUP / fewest)

    def features(self, n, m):
        """Kind of agreement between the sentences that cite number n and entry m (both count from 1)."""
        title = self.titles[m - 1]
        if not title:
            return None                                                 # a list without titles: nothing to compare
        near = sum(self.weight[w] for w in self.near[n] & title)
        rest = sum(self.weight[w] for w in self.rest[n] & title)
        share = near / self.full[m - 1]
        return (0 if near <= 0 else 1 + min(5, int(near / 3)),
                0 if share < 0.12 else 1 if share < 0.3 else 2 if share < 0.5 else 3,
                0 if rest <= 0 else 1 if rest < 5 else 2,
                1 if self.first[m - 1] and self.first[m - 1] in self.named[n] else 0)

    def matrix(self, table):
        """One row per printed number 1..size, one column per offset -BAND..BAND. None: there is no such entry."""
        rows = []
        for n in range(1, self.size + 1):
            if n in self.near:
                rows.append([table.get(self.features(n, n + s), 0.0) * self.trust[n] if 1 <= n + s <= self.size else None
                             for s in range(-BAND, BAND + 1)])
            else:                                                       # never cited: says nothing
                rows.append([0.0 if 1 <= n + s <= self.size else None for s in range(-BAND, BAND + 1)])
        return rows


def learn(fits):
    """Table of evidence in bits, from many papers and without any label."""
    true, wrong = collections.Counter(), collections.Counter()
    for fit in fits:
        for n in fit.numbers:
            if fit.trust[n] < 1:
                continue
            true[fit.features(n, n)] += 1
            for m in range(max(1, n - BAND), min(fit.size, n + BAND) + 1):
                if abs(m - n) > 2:
                    wrong[fit.features(n, m)] += 1
    del true[None], wrong[None]
    all_true, all_wrong = sum(true.values()), sum(wrong.values())
    out = {}
    for k in set(true) | set(wrong):
        bits = math.log2((true[k] + 0.5) / (all_true + 1) / ((wrong[k] + 0.5) / (all_wrong + 1)))
        out[k] = round(max(-4.0, min(8.0, bits)), 3)
    return out
