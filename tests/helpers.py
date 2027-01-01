"""A made-up paper with clear words, so that the tests know what is right."""
import random

from frameshift.paper import CLOSE, OPEN, Entry, Paper

SYLLABLES = "bar den fol gim hal jor kel lum mor nip pol quin ras sel tav ulm vex wim yar zet".split()


def word(rnd):
    return "".join(rnd.choice(SYLLABLES) for _ in range(3))


def made_up(size=40, seed=1, together=1):
    """Every entry has a title of five rare words; the sentence that cites it repeats three of them."""
    rnd = random.Random(seed)
    titles = [[word(rnd) for _ in range(5)] for _ in range(size)]
    names = [word(rnd).capitalize() for _ in range(size)]
    paper = Paper([Entry(" ".join(t), [who], "2001", f"{who} (2001). {' '.join(t)}.") for t, who in zip(titles, names)], "Made up")
    for start in range(0, size, together):
        numbers = range(start + 1, min(size, start + together) + 1)
        told = " and ".join(" ".join(titles[n - 1][:3]) for n in numbers)
        marks = ", ".join(OPEN + str(n) + CLOSE for n in numbers)
        paper.add_sentence(f"Earlier work looked at {told} [{marks}].")
    return paper


def lose(paper, place, how_many=1):
    """Entries fall out of the list, the text stays as it is."""
    entries = paper.entries[:place - 1] + paper.entries[place - 1 + how_many:]
    return Paper(entries, paper.title, dict(paper.cites), dict(paper.spots))


def double(paper, place, how_many=1):
    """Entries stand in the list twice, the text stays as it is."""
    twice = paper.entries[place - 1:place - 1 + how_many]
    return Paper(paper.entries[:place - 1] + twice + paper.entries[place - 1:], paper.title, dict(paper.cites), dict(paper.spots))
