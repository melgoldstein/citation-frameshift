"""How exact is the place of a slip, and what is the probability worth that the program gives for each number?

    python experiment/borders.py FOLDER_WITH_XML results/third-final-set/count.jsonl results/third-final-set/borders.json LIMIT_OF_THE_LOOP

The same 600 papers with the same planted slips as in plant.py, so the true meaning of every number is known. Only the papers
that the program reports are looked at. "After the repair": the same for the program and for the simple loop, in the papers that both
report. No pass mark: see PLAN.md.
"""
import collections
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from experiment.opponents import stretch  # noqa: E402
from experiment.plant import planted_papers  # noqa: E402
from frameshift.evidence import Fit  # noqa: E402
from frameshift.report import check  # noqa: E402

STEPS = (0.0, 0.5, 0.7, 0.9, 0.99)


def main(xml, counts, out, loop_limit):
    early, sure, papers = [], collections.defaultdict(lambda: [0, 0]), 0
    after = {"papers": 0, "numbers": 0, "wrong before": 0, "wrong after the program": 0, "wrong after the loop": 0}
    for _, place, versions in planted_papers(xml, counts):
        for kind, paper in versions.items():
            fit = Fit(paper)
            result, (loop, a, b, offset) = check(paper, fit), stretch(fit)
            if result.verdict != "shifted":
                continue
            papers += 1
            true = {n: 0 if n < place else 1 if kind == "added" else None if n == place else -1 for n in paper.cites}
            for n in paper.cites:
                p = result.where[n - 1][result.means[n - 1]]
                step = max(s for s in STEPS if p >= s)
                sure[step][0] += result.means[n - 1] == true[n]
                sure[step][1] += 1
            early.append(next(n for n, s in enumerate(result.means, 1) if s != 0) - place)
            if loop > float(loop_limit):
                after["papers"] += 1
                after["numbers"] += len(true)
                after["wrong before"] += sum(t != 0 for t in true.values())
                after["wrong after the program"] += sum(result.means[n - 1] != t for n, t in true.items())
                after["wrong after the loop"] += sum((offset if a <= n <= b else 0) != t for n, t in true.items())
    q = statistics.quantiles([abs(e) for e in early], n=10)
    found = {"papers with a found slip": papers,
             "begin of the slip, distance in numbers": {"half of them at most": statistics.median(abs(e) for e in early),
                                                        "nine of ten at most": round(q[8], 1), "too early": sum(e < 0 for e in early),
                                                        "exact": sum(e == 0 for e in early), "too late": sum(e > 0 for e in early)},
             "right numbers by the probability that the program gives": {f"from {s}": sure[s] for s in STEPS},
             "after the repair, papers that both report": after}
    Path(out).write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(found, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:5])
