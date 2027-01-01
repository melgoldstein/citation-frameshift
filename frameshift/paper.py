"""A paper as two sequences: the sentences that cite, ordered by the printed number, and the reference list."""
import re
from dataclasses import dataclass, field

OPEN, CLOSE = "\x01", "\x03"
MARK = re.compile(OPEN + "([^" + CLOSE + "]*)" + CLOSE)
DASH = r"[-\u2010-\u2015\u2212]"
# A sentence ends at . ! ? before a capital letter. Citations behind the stop belong to the words before them: "... was found. [12] We then",
# "Zingiber officinale L. [12], an extract". Only a citation that goes on in lower case opens a new sentence: "[12] showed that".
SHORT = "".join(rf"(?<!\b{w}\.)" for w in """al e\\.g i\\.e vs cf etc approx Fig Figs fig figs Ref Refs ref refs Eq eq No no Dr Prof St Jr
sp spp nov var subsp ssp [A-Z]""".split())
CITED = r"(?:[\[(]\s*)?" + OPEN + "[^" + CLOSE + "]*" + CLOSE                  # no free spaces in front: two ways to read one space, 30 citations
GAP = r"[\s,;\])\u2010-\u2015-]*"                                              # in a row, and the search would never end
END = re.compile(r"(?<=[.!?])" + SHORT + r"(\s*(?:" + CITED + GAP + r")*)(?<=\s)"
                 + r"(?=(?!" + CITED + r")[A-Z(\[]|(?:" + CITED + r"[\s\])\u2010-\u2015-]*)+[a-z])")
WORD = re.compile(r"[^\W\d_]{4,}")


class NotNumbered(ValueError):
    """The paper does not cite with plain numbers, so its numbers cannot be shifted."""


@dataclass
class Entry:
    title: str
    names: list = field(default_factory=list)
    year: str = ""
    text: str = ""


def numbers_in(printed, last):
    """'[9-11, 14]' -> [9, 10, 11, 14]. Empty when it is no plain list of numbers from 1 to last."""
    s = printed.strip().strip("[]().,; ")
    if not re.fullmatch(r"\d{1,4}(?:\s*(?:" + DASH + r"|,|;)\s*\d{1,4})*", s):
        return []
    out = []
    for part in re.split(r"[,;]", s):
        ends = [int(x) for x in re.findall(r"\d+", part)]
        if ends[-1] < ends[0] or ends[-1] - ends[0] > 40:
            return []
        out += range(ends[0], ends[-1] + 1)
    return out if out and min(out) >= 1 and max(out) <= last else []


def split_sentences(line):
    """Cut a paragraph into sentences. Citations behind the full stop stay with their sentence."""
    out, start = [], 0
    for m in END.finditer(line):
        out.append(line[start:m.end(1)].rstrip())
        start = m.end()
    return out + [line[start:]]


@dataclass
class Paper:
    entries: list
    title: str = ""
    # printed number -> list of (words right before the number, whole sentence, how many numbers stand there together)
    cites: dict = field(default_factory=dict)
    spots: dict = field(default_factory=dict)       # the same places for a quote: (text before, the printed citation, text behind)
    beyond: set = field(default_factory=set)        # cited numbers that the list does not have

    def add_sentence(self, sentence):
        """Store the sentence under every number that it cites."""
        size = len(self.entries)
        marks = [(m, numbers_in(m[1], size)) for m in MARK.finditer(sentence)]
        self.beyond |= {n for m, _ in marks for n in numbers_in(m[1], 9999) if n > size}
        if not marks:
            return
        whole = " ".join(MARK.sub(" ", sentence).split())
        groups, last_end, previous = [], 0, None                # group: [words before it, its numbers, the mark of each]
        for m, numbers in marks:
            gap = sentence[last_end:m.start()]
            if not groups or len(WORD.findall(gap)) >= 2:       # new words, so a new group of citations starts here
                groups.append([" ".join(gap.split()) if len(WORD.findall(gap)) >= 2 else whole, [], []])
            if previous and numbers and re.fullmatch(r"\s*" + DASH + r"\s*", gap) and 0 < numbers[0] - previous < 40:
                numbers = list(range(previous + 1, numbers[0])) + numbers        # a range printed as two citations
            groups[-1][1] += numbers
            groups[-1][2] += [m] * len(numbers)
            previous, last_end = (numbers[-1] if numbers else None), m.end()
        for before, numbers, places in groups:
            for n, m in zip(numbers, places):
                self.cites.setdefault(n, []).append((before[-600:], whole[:1200], len(numbers)))
                self.spots.setdefault(n, []).append((MARK.sub(r"\1", sentence[:m.start()]), m[1], MARK.sub(r"\1", sentence[m.end():])))
