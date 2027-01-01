"""Claim 2: how many planted shifts does each method find when nobody may raise a false alarm?

    python experiment/plant.py FOLDER_WITH_XML results/third-final-set/count.jsonl results/third-final-set/planted.json

600 papers of the last final set that the program does not report. In each one an entry is lost, or an entry of another paper is put in,
at a random place between 20% and 80% of the list. The limit of every method is its highest score on the 600 untouched papers. One strange
paper can decide this limit, so a second one is shown: the limit that lets 6 of the 600 through.
"""
import copy
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from experiment.common import lines  # noqa: E402
from experiment.opponents import ALL, best_walk  # noqa: E402
from frameshift import jats  # noqa: E402
from frameshift.align import score  # noqa: E402
from frameshift.evidence import Fit  # noqa: E402
from frameshift.report import LIMIT, check, table  # noqa: E402

NAMES = ["sum over all walks", "only the best walk", *ALL]


def scores(paper):
    fit = Fit(paper)
    rows = fit.matrix(table())
    return [score(rows), best_walk(rows), *(f(fit) for f in ALL.values())]


def plant(paper, place, foreign=None):
    """Lose the entry at this place, or put a foreign one in front of it. The text is not touched."""
    new = copy.copy(paper)
    new.entries = paper.entries[:place - 1] + ([foreign] if foreign else []) + paper.entries[place - 1 + (not foreign):]
    new.cites = {n: c for n, c in paper.cites.items() if n <= len(new.entries)}
    return new


def planted_papers(xml, counts, how_many=600, names=False):
    """(untouched paper or its name, place, {"lost": the paper without this entry, "added": the paper with a foreign entry there})"""
    rnd = random.Random("planted shifts")
    chosen = rnd.sample([r for r in lines(counts) if r["verdict"] != "shifted"], how_many)
    library = [jats.read(f"{xml}/{r['id']}.xml") for r in chosen]
    for i, (row, paper) in enumerate(zip(chosen, library)):
        size = len(paper.entries)
        place = rnd.randint(max(2, round(0.2 * size)), max(2, round(0.8 * size)))
        foreign = rnd.choice(library[(i + 1) % how_many].entries)
        yield row["id"] if names else paper, place, {"lost": plant(paper, place), "added": plant(paper, place, foreign)}


def main(xml, counts, out, how_many=600):
    clean, lost, extra, after, shipped = [], [], [], [], {"untouched": [], "lost": [], "added": []}
    for paper, place, versions in planted_papers(xml, counts, how_many):
        clean.append(scores(paper))
        lost.append(scores(versions["lost"]))
        extra.append(scores(versions["added"]))
        after.append(sum(n > place for n in paper.cites))
        for name, one in (("untouched", paper), *versions.items()):
            shipped[name].append(check(one).verdict == "shifted")
    result = {"papers": how_many, "methods": {}}
    for k, name in enumerate(NAMES):
        ranked = sorted((row[k] for row in clean), reverse=True)
        result["methods"][name] = {
            alarms: {"limit": round(limit, 3), "found when an entry is lost": sum(row[k] > limit for row in lost) / how_many,
                     "found when an entry is added": sum(row[k] > limit for row in extra) / how_many}
            for alarms, limit in (("no false alarm", ranked[0]), ("1% false alarms", ranked[how_many // 100]))}
    result["program as it is"] = {
        "limit": LIMIT, "false alarms": sum(shipped["untouched"]), "found when an entry is lost": sum(shipped["lost"]) / how_many,
        "found when an entry is added": sum(shipped["added"]) / how_many}
    result["program as it is, by cited numbers after the place"] = {
        f"{a} to {b}": [sum(group), len(group)] for a, b in ((0, 4), (5, 9), (10, 19), (20, 39), (40, 9999))
        for group in [[found for kind in ("lost", "added") for found, n in zip(shipped[kind], after) if a <= n <= b]]}
    Path(out).write_text(json.dumps(result, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4], *map(int, sys.argv[4:]))
