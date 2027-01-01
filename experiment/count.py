"""Claim 1, first half: check every numbered paper of a folder once.

    python experiment/count.py FOLDER_WITH_XML results.jsonl

One line per paper: verdict, score, stretches, the score of the coin-flip control and the scores of the opponents.
Papers that are in the file already are skipped, so it can go on after a break.
"""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from experiment.common import lines, papers  # noqa: E402
from experiment.opponents import ALL  # noqa: E402
from frameshift.align import flipped, score  # noqa: E402
from frameshift.evidence import Fit  # noqa: E402
from frameshift.report import check  # noqa: E402


def row(pmc, paper):
    fit = Fit(paper)
    result = check(paper, fit)
    control = score(flipped(result.rows, random.Random("coin" + pmc)))
    return {"id": pmc, "entries": len(paper.entries), "cited": len(fit.numbers), "verdict": result.verdict,
            "score": round(result.score, 2), "control": round(control, 2),
            "stretches": [[s.first, s.last, s.offset] for s in result.stretches],
            "opponents": {name: round(f(fit), 3) for name, f in ALL.items()}}


if __name__ == "__main__":
    out = Path(sys.argv[2])
    done = {row["id"] for row in lines(out)} if out.exists() else set()
    with out.open("a", encoding="utf-8", newline="\n") as f:
        for pmc, paper in papers(sys.argv[1]):
            if pmc not in done:
                f.write(json.dumps(row(pmc, paper)) + "\n")
                f.flush()
    print("done")
