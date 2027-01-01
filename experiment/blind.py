"""Do fresh readers, who know nothing, prefer the sources that the program says are meant?

    python experiment/blind.py make FOLDER_WITH_XML COUNT.jsonl OUT PAPERS_PER_BATCH
    python experiment/blind.py score OUT

`make` writes papers.jsonl (with the key) and one batch_NN.md per reader task (without it). A reader sees up to 8 places of one
paper and two complete sets of sources: the printed ones, and those that a method says are meant. The papers are all that the program
reports, as many of the best ones of the simple loop, and 30 healthy ones with a made-up shift: there the printed set is right. The text of a place is cut out of the printed paragraph by its length
only. It does not pass through the program's own sentence splitter, so a mistake there cannot fool the readers too.
"""
import json
import random
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from experiment.common import lines  # noqa: E402
from experiment.opponents import stretch  # noqa: E402
from frameshift import jats  # noqa: E402
from frameshift.evidence import Fit  # noqa: E402
from frameshift.paper import MARK, WORD, numbers_in  # noqa: E402

PER_PAPER, AT_LEAST, HEALTHY = 8, 4, 30
TASK = """For each paper below you see some places of its text, in their order. (*) marks where the authors cite a source; other
citations are shown as "..". Set A and set B each name one source per place: source 1 belongs to place 1, source 2 to place 2, and so on.
Only one of the two sets is the right one. Which? Judge by what the text says and what the sources are about.
Answer A or B for every paper, or ? when you cannot tell.
"""


def places(xml, size):
    """{number: the printed text around its first citation}, from paragraphs as they are. At most three citations side by side."""
    body, out = next(b for b in ET.parse(xml).getroot().iter() if jats.tag(b) == "body"), {}
    for p in jats.paragraphs(body):
        parts = []
        jats.flat(p, parts)
        line = " ".join("".join(parts).split())
        groups = []
        for m in MARK.finditer(line):
            if groups and len(WORD.findall(line[groups[-1][-1].end():m.start()])) < 2:
                groups[-1].append(m)
            else:
                groups.append([m])
        for group in groups:
            numbers = [(m, numbers_in(m[1], size)) for m in group]
            if len(group) <= 3 and all(len(n) == 1 for _, n in numbers):
                for m, (n,) in numbers:
                    before = re.sub(r"^\S*\s", "... ", line[m.start() - 350:m.start()]) if m.start() > 350 else line[:m.start()]
                    behind = re.sub(r"\s\S*$", " ...", line[m.end():m.end() + 250]) if len(line) > m.end() + 250 else line[m.end():]
                    if len(WORD.findall(before)) >= 5:
                        out.setdefault(n, MARK.sub("..", before) + "(*)" + MARK.sub("..", behind))
    return out


def usable(paper, text, first, last, offset):
    """Numbers of a stretch with a readable place in the text, and whose two entries exist."""
    return [(n, offset, text[n]) for n in range(first, last + 1) if n in text and 1 <= n + offset <= len(paper.entries)]


def best_of_the_loop(rows, how_many):
    return sorted(rows, key=lambda r: -r["opponents"]["one loop over offsets"])[:how_many]


def make(xml, counts, out, per_batch):
    rows = lines(counts)
    rnd, out = random.Random("blind readers"), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    reported = [r for r in rows if r["verdict"] == "shifted"]
    by_loop = {r["id"] for r in best_of_the_loop(rows, len(reported))}
    for r in rows:
        if r["id"] in by_loop and r["verdict"] != "shifted":
            reported.append({**r, "stretches": [stretch(Fit(jats.read(f"{xml}/{r['id']}.xml")))[1:]]})
    papers = []
    for r in reported:
        paper = jats.read(f"{xml}/{r['id']}.xml")
        text = places(f"{xml}/{r['id']}.xml", len(paper.entries))
        found = [f for a, b, s in r["stretches"] if s for f in usable(paper, text, a, b, s)]
        by = "both" if r["id"] in by_loop and r["verdict"] == "shifted" else "program" if r["verdict"] == "shifted" else "loop"
        papers.append((r["id"], by, paper, found))
    offsets = [max((s for s in r["stretches"] if s[2]), key=lambda s: s[1] - s[0])[2] for r in rnd.sample(reported, min(HEALTHY, len(reported)))]
    healthy = rnd.sample([r for r in rows if r["verdict"] == "no shift found" and r["id"] not in by_loop], 3 * len(offsets))
    for r in healthy:
        paper = jats.read(f"{xml}/{r['id']}.xml")
        found = usable(paper, places(f"{xml}/{r['id']}.xml", len(paper.entries)), 1, len(paper.entries), offsets[0]) if offsets else []
        if len(found) >= AT_LEAST:
            papers.append((r["id"], "healthy", paper, found))
            offsets.pop(0)
    rnd.shuffle(papers)
    key = []
    for i, (pmc, kind, paper, found) in enumerate(papers, 1):
        picked = sorted(rnd.sample(found, min(PER_PAPER, len(found))), key=lambda f: f[0]) if len(found) >= AT_LEAST else []
        printed = [paper.entries[n - 1].text for n, _, _ in picked]
        other = [paper.entries[n + s - 1].text for n, s, _ in picked]
        first = rnd.random() < 0.5
        key.append({"q": i, "paper": pmc, "kind": kind, "numbers": [n for n, _, _ in picked], "offsets": [s for _, s, _ in picked],
                    "printed": "A" if first else "B", "sentences": [t for _, _, t in picked],
                    "A": printed if first else other, "B": other if first else printed})
    with (out / "papers.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(k, ensure_ascii=False) + "\n" for k in key)
    asked = [k for k in key if k["numbers"]]
    for b in range(0, len(asked), per_batch):
        page = [TASK]
        for k in asked[b:b + per_batch]:
            page.append(f"# Paper {k['q']}\n\n" + "\n".join(f"Place {i}: {s}" for i, s in enumerate(k["sentences"], 1)))
            for name in "AB":
                page.append(f"\nSet {name}\n" + "\n".join(f"{i}. {e}" for i, e in enumerate(k[name], 1)))
            page.append("")
        (out / f"batch_{b // per_batch + 1:02d}.md").write_text("\n".join(page), encoding="utf-8", newline="\n")
    print(len(reported), "reported papers,", len(key) - len(reported), "healthy papers,", len(asked), "with enough sentences")


def score(folder):
    """A paper is confirmed when at least two of the three readers choose the set of the program."""
    folder = Path(folder)
    key = {k["q"]: k for k in lines(folder / "papers.jsonl")}
    votes = {q: {} for q in key}
    for run in lines(folder / "answers.jsonl"):
        for q, choice in run["answers"]:
            votes[q][run["reader"]] = "?" if choice not in "AB" else "printed" if choice == key[q]["printed"] else "meant"
    summary = {k["paper"]: {"kind": k["kind"], "votes": votes[q], "confirmed": list(votes[q].values()).count("meant") >= 2}
               for q, k in key.items()}
    (folder / "score.json").write_text(json.dumps(summary, indent=1), encoding="utf-8", newline="\n")
    return summary


def tell(summary):
    for kinds in (("both", "program"), ("both", "loop"), ("both",), ("program",), ("loop",), ("healthy",)):
        s = [v for v in summary.values() if v["kind"] in kinds]
        kind = "reported by " + " or ".join(kinds) if kinds != ("healthy",) else "healthy"
        every = [x for v in s for x in v["votes"].values()]
        print(f"{kind}: {len(s)} papers, {sum(v['confirmed'] for v in s)} confirmed; votes for the set of the program "
              f"{every.count('meant')}, for the printed set {every.count('printed')}, cannot tell {every.count('?')}")


if __name__ == "__main__":
    make(*sys.argv[2:5], int(sys.argv[5]), *map(float, sys.argv[6:])) if sys.argv[1] == "make" else tell(score(sys.argv[2]))
