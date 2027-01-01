"""From probabilities to a verdict in words: is the paper shifted, from which number on, and what does each number mean?"""
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .align import odds, planted, score
from .evidence import BAND, Fit

LIMIT = 3.0             # log2 odds. Fixed on the building set, where the best healthy paper reached 1.1
STRONG = 3.0            # bits: a sentence that points clearly to one entry
WITNESSES = 2           # so many different clear sentences must stand behind a slip. Otherwise the list fits badly, but nobody knows how
SURE = 0.9              # a single number that is less probable than this is named as not sure


@lru_cache(1)
def table():
    cells = json.loads(Path(__file__).with_name("table.json").read_text(encoding="utf-8"))
    return {tuple(c[:-1]): c[-1] for c in cells}


@dataclass
class Stretch:
    first: int
    last: int
    offset: int | None      # number n means entry n + offset; None: these numbers have no entry


@dataclass
class Result:
    score: float            # log2 odds that the paper is shifted
    means: list             # per printed number, from 1: the most probable offset, or None for "no entry"
    where: list             # per printed number: {offset: probability}
    rows: list              # per printed number: evidence in bits for each offset
    verdict: str            # "shifted", "no shift found" or "cannot tell"

    @property
    def stretches(self):
        """Runs of numbers with the same offset, without the healthy ones."""
        out = []
        if self.verdict == "shifted":
            for n, s in enumerate(self.means, 1):
                if out and out[-1].last == n - 1 and out[-1].offset == s:
                    out[-1].last = n
                elif s != 0:
                    out.append(Stretch(n, n, s))
        return out

    @property
    def unsure(self):
        """Numbers whose meaning is not clear, mostly at the borders of a slip."""
        return [n for n, (s, p) in enumerate(zip(self.means, self.where), 1) if p[s] < SURE] if self.verdict == "shifted" else []

    @property
    def reach(self):
        """The highest number that can be translated. When entries are lost, the text goes on counting beyond the list."""
        last = self.means[-1] if self.verdict == "shifted" else 0
        return len(self.means) - min(0, last or 0)

    def entry(self, n):
        """The entry that printed number n really means. None when it has none, or when it is too far away to say which."""
        s = self.means[min(n, len(self.means)) - 1] if self.verdict == "shifted" else 0
        return None if s is None or abs(s) == BAND else n + s


def check(paper, fit=None):
    """The whole test for one paper."""
    fit = fit or Fit(paper)
    rows = fit.matrix(table())
    total, means, where, clear = judge(rows, fit)
    if total >= LIMIT:
        verdict = "shifted" if clear else "cannot tell"
    elif all(score(p) >= LIMIT and judge(p, fit)[3] for p in (planted(rows, 1), planted(rows, -1))):
        verdict = "no shift found"      # the same test does find a shift by one place that is planted in this very paper
    else:
        verdict = "cannot tell"
    return Result(total, means, where, rows, verdict)


def judge(rows, fit):
    """(log2 odds, most probable offset of each number, all probabilities, do enough clear sentences stand behind the slip?)

    Numbers that are cited with the same words, [20-22], are one witness.
    """
    total, where = odds(rows)
    means = [max(p, key=p.get) for p in where]
    witnesses = {frozenset(fit.near[n]) for n, (row, s) in enumerate(zip(rows, means), 1)
                 if s and n in fit.near and row[BAND + s] is not None and row[BAND + s] >= STRONG}
    return total, means, where, len(witnesses) >= WITNESSES


def spans(numbers):
    """[9, 10, 17, 18, 19] -> '[9], [10], [17] to [19]'"""
    runs = []
    for n in numbers:
        if runs and runs[-1][1] == n - 1:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    return ", ".join(f"[{a}]" if a == b else f"[{a}], [{b}]" if b == a + 1 else f"[{a}] to [{b}]" for a, b in runs)


def in_words(result):
    """The finding as lines of plain English."""
    if result.verdict == "cannot tell" and result.score >= LIMIT:
        return ["Cannot tell: many numbers do not fit the list, but too few sentences say clearly which entries they mean."]
    if result.verdict == "cannot tell":
        return ["Cannot tell: sentences and titles share too few words. Even a planted shift would stay hidden here."]
    if result.verdict == "no shift found":
        return ["No shift found. A shift by one place, planted in the middle of this paper, would have been found.",
                "A slip of only a few numbers can stay hidden."]
    lines = []
    for s in result.stretches:
        end = "the end" if s.last == len(result.means) else f"[{s.last}]"
        span = f"[{s.first}]" if s.first == s.last else f"[{s.first}] to {end}"
        if s.offset is None:
            lines.append(f"{span}: no entry in the list belongs to {'this number' if s.first == s.last else 'these numbers'}.")
        elif abs(s.offset) == BAND:
            lines.append(f"{span}: {BAND} places or more too {'high' if s.offset < 0 else 'low'}, too far to say which entries are meant.")
        else:
            many = "place" if abs(s.offset) == 1 else "places"
            lines.append(f"{span}: {abs(s.offset)} {many} too {'high' if s.offset < 0 else 'low'}. "
                         f"[{s.first}] means entry {s.first + s.offset}.")
    if result.unsure:
        lines.append(f"Less than {SURE:.0%} sure about {spans(result.unsure)}.")
    return lines
