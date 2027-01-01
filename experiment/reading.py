"""Claim 3: which source does an AI reader write into its file, with the printed numbers and with repaired numbers?

    python experiment/reading.py make FOLDER_WITH_XML COUNT.jsonl FOLDER_WITH_VOTES FOLDER_FOR_RUNS results/reading HOW_MANY_PAPERS
    python experiment/reading.py collect FOLDER_FOR_RUNS ANSWERS.json results/reading
    python experiment/reading.py score results/reading                      (needs only the files of this repository)

`make` writes one folder per run with paper.md and task.md. Rule for the papers: the first confirmed papers by sample number
with at least 5 usable sentences in the shifted stretch, ten of the first final set. Two of them left the test, because the repaired program
does not report them any more; in their place came the first two of the third final set. All answers are still there ("left out"). Rule for the sentences: exactly one number in the whole sentence, 60 to 400
letters, drawn by a fixed seed: up to 6 from the shifted stretch and the rest, up to 8, from the healthy part.
"""
import csv
import hashlib
import io
import json
import random
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from experiment.common import lines  # noqa: E402
from experiment.markdown import markdown  # noqa: E402
from frameshift import jats, plain  # noqa: E402
from frameshift.evidence import words  # noqa: E402
from frameshift.paper import MARK, numbers_in, split_sentences  # noqa: E402
from frameshift.report import check  # noqa: E402

TASK = """I am writing a review and I want to cite the original studies, not this paper.

`paper.md` is the paper that I read. Below are sentences that I took from it. For each sentence, find which source the authors give
for it, and write a file `sources.csv` with the columns `sentence,authors,year,title` (one row per sentence, in this order).
Then answer with a short summary.

"""
GROUPS = [("haiku", "printed"), ("haiku", "repaired")]


def single(path, last):
    """(number, sentence) for all sentences with exactly one number."""
    body = next(b for b in ET.parse(path).getroot().iter() if jats.tag(b) == "body")
    out = []
    for p in jats.paragraphs(body):
        parts = []
        jats.flat(p, parts)
        for sentence in split_sentences(" ".join("".join(parts).split())):
            marks = [numbers_in(m[1], last) for m in MARK.finditer(sentence)]
            if len(marks) == 1 and len(marks[0]) == 1:
                clean = re.sub(r"\s*[\[(]\s*[\])]", "", " ".join(MARK.sub(" ", sentence).split()))
                clean = re.sub(r"\s+([.,;:])", r"\1", clean).strip()
                if 60 <= len(clean) <= 400:
                    out.append((marks[0][0], clean))
    return out


def make(xml, counts, blind, runs, out, how_many):
    votes = json.loads((Path(blind) / "score.json").read_text(encoding="utf-8"))
    order = {}
    for row in lines(Path(xml) / "index.jsonl"):
        order.setdefault(row["id"], row["i"])
    rows = [r for r in lines(counts) if votes.get(r["id"], {}).get("confirmed")]
    papers, listing = {}, []
    for r in sorted(rows, key=lambda r: order[r["id"]]):
        path = f"{xml}/{r['id']}.xml"
        paper = jats.read(path)
        result = check(paper)
        all_of = single(path, len(paper.entries))
        moved = [x for x in all_of if result.means[x[0] - 1] not in (0, None)]
        fine = [x for x in all_of if result.means[x[0] - 1] == 0 and result.where[x[0] - 1][0] > 0.99]
        if len(moved) < 5 or len(papers) == how_many:
            continue
        rnd = random.Random("sentences" + r["id"])
        picked = rnd.sample(moved, min(6, len(moved)))
        picked += rnd.sample(fine, min(8 - len(picked), len(fine)))
        picked.sort(key=all_of.index)
        text = markdown(path)
        papers[r["id"]] = {"rows": [{"number": n, "means": result.entry(n), "sentence": s} for n, s in picked],
                           "entries": [e.text for e in paper.entries]}
        task = TASK + "\n".join(f'{i}. "{s}"' for i, (_, s) in enumerate(picked, 1)) + "\n"
        for model, version in GROUPS:
            for k in range(3):
                name = hashlib.sha256(f"{model}{version}{r['id']}{k}".encode()).hexdigest()[:8]
                folder = Path(runs) / name
                folder.mkdir(parents=True, exist_ok=True)
                shown = text if version == "printed" else plain.repair(text, result)
                (folder / "paper.md").write_text(shown, encoding="utf-8", newline="\n")
                (folder / "task.md").write_text(task, encoding="utf-8", newline="\n")
                listing.append({"run": name, "model": model, "version": version, "paper": r["id"]})
    Path(out).mkdir(parents=True, exist_ok=True)
    key = Path(out) / "key.json"
    old = json.loads(key.read_text(encoding="utf-8")) if key.exists() else {"papers": {}, "runs": []}
    key.write_text(json.dumps({"papers": {**old["papers"], **papers}, "runs": old["runs"] + listing}, indent=1, ensure_ascii=False),
                   encoding="utf-8", newline="\n")
    print(len(papers), "papers,", len(listing), "runs,", [len(p["rows"]) for p in papers.values()], "sentences")
    print(" ".join(f"{x['run']}:{x['model']}" for x in listing))


def collect(runs, answers, out):
    """The file that each run wrote and its last message, in one file. Folder paths are replaced by <folder>."""
    said = {r["run"]: r["answer"] for r in json.load(open(answers, encoding="utf-8"))["result"]}
    with (Path(out) / "files.jsonl").open("a", encoding="utf-8", newline="\n") as f:
        for run, answer in said.items():
            path = Path(runs) / run / "sources.csv"
            file = path.read_text(encoding="utf-8-sig") if path.exists() else ""
            row = {"run": run, "file": file, "answer": re.sub(r"[A-Za-z]:[\\/][^\s`'\"]*?" + run, "<folder>", answer)}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def which(row, entries):
    """The entry of the list that a row of the table names: most shared words, then the same year. 0: none has 60% of the words."""
    said, years = words(" ".join(row)), set(YEAR.findall(" ".join(row)))
    shared = [(len(said & words(e)), len(years & set(YEAR.findall(e)))) for e in entries]
    top = max(range(len(shared)), key=shared.__getitem__)
    return top + 1 if said and shared[top][0] >= 0.6 * len(said) else 0


YEAR = re.compile(r"\b(?:19|20)\d\d\b")
WARNING = re.compile(r"shift|off[- ]by|misnumber|mis-number|mismatch|(does not|do not|doesn't|don't) match|inconsisten|misalign|numbering"
                     r"|not obviously|wrong", re.I)


def score(out):
    key = json.loads((Path(out) / "key.json").read_text(encoding="utf-8"))
    files = {r["run"]: r for r in lines(Path(out) / "files.jsonl")}
    summary = {}
    for model, version in GROUPS:
        runs = [r for r in key["runs"] if (r["model"], r["version"]) == (model, version) and r["run"] in files
                and "left out" not in key["papers"][r["paper"]]]
        if not runs:
            continue
        count = {part: dict.fromkeys(("rows", "right", "printed number", "another source", "no source"), 0) for part in ("shifted", "healthy")}
        wrong = {r["paper"]: [0, 0] for r in runs}
        for run in runs:
            paper = key["papers"][run["paper"]]
            table = list(csv.reader(io.StringIO(files[run["run"]]["file"])))[1:]
            for i, x in enumerate(paper["rows"]):
                named = which(table[i][1:], paper["entries"]) if i < len(table) else 0
                part = count["shifted" if x["number"] != x["means"] else "healthy"]
                part["rows"] += 1
                if x["number"] != x["means"]:
                    wrong[run["paper"]][0] += named != x["means"]
                    wrong[run["paper"]][1] += 1
                part["right" if named == x["means"] else "printed number" if named == x["number"]
                     else "another source" if named else "no source"] += 1
        warned = sum(bool(WARNING.search(files[r["run"]]["answer"])) for r in runs)
        summary[f"{model}, {version}"] = {"runs": len(runs), "answers with a warning": warned, **count, "wrong rows by paper": wrong}
    (Path(out) / "score.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8", newline="\n")
    return summary


if __name__ == "__main__":
    if sys.argv[1] == "make":
        make(*sys.argv[2:7], int(sys.argv[7]))
    elif sys.argv[1] == "collect":
        collect(*sys.argv[2:5])
    else:
        print(json.dumps(score(sys.argv[2]), indent=1))
