"""Every number in the first part of the README is counted again from the files in results/, and must stand in the README."""
import collections
import json
import math
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from experiment import blind, common, opponents, reading
from frameshift.evidence import BAND
from frameshift.report import LIMIT, table

ROOT = Path(__file__).parents[1]
README = re.sub(r"\]\([^)]*\)", "", (ROOT / "README.md").read_text(encoding="utf-8").replace("**", ""))        # without links
README = " ".join(README.replace("[pilot", "pilot").split())
LAST = "fourth-final-set"


def lines(path):
    return common.lines(ROOT / "results" / path)


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def wilson(yes, n, z=1.96):
    """95% range for a share, after Wilson."""
    p, half = yes / n, z * math.sqrt(yes * (n - yes) / n ** 3 + z * z / (4 * n * n))
    return tuple((p + z * z / (2 * n) + sign * half) / (1 + z * z / n) for sign in (-1, 1))


def other_papers(wrong, rows):
    """95% range for the share of wrong rows if other papers had been drawn: every way to draw as many papers again, with putting back."""
    ways, papers = collections.Counter({(0, 0): 1}), list(zip(wrong, rows))
    for _ in papers:
        ways = sum((collections.Counter({(w + a, r + b): c for (w, r), c in ways.items()}) for a, b in papers), collections.Counter())
    total, seen, ends = sum(ways.values()), 0, []
    for share, count in sorted((w / r, c) for (w, r), c in ways.items()):
        seen += count
        if len(ends) == 0 and seen >= 0.025 * total or len(ends) == 1 and seen >= 0.975 * total:
            ends.append(share)
    return ends


class Results(unittest.TestCase):
    def says(self, text):
        self.assertIn(text, README)

    def votes(self, folder):
        """Counted again from the answers of the readers, not taken from score.json."""
        with tempfile.TemporaryDirectory() as copy:
            for name in ("papers.jsonl", "answers.jsonl"):
                shutil.copy(ROOT / "results" / folder / name, copy)
            return blind.score(copy)

    def lists(self):
        """(the votes, what the program reports, as many of the best ones of the simple loop) of the last sample"""
        votes, rows = self.votes(f"{LAST}/blind-sets"), lines(f"{LAST}/count.jsonl")
        shifted = {r["id"] for r in rows if r["verdict"] == "shifted"}
        loop = {r["id"] for r in blind.best_of_the_loop(rows, len(shifted))}
        for ids, kinds in ((shifted, ("both", "program")), (loop, ("both", "loop"))):
            self.assertEqual(ids, {p for p, v in votes.items() if v["kind"] in kinds})
        return votes, shifted, loop

    def test_count_of_the_last_sample(self):
        rows = lines(f"{LAST}/count.jsonl")
        votes, shifted, loop = self.lists()
        yes = {p for p, v in votes.items() if v["confirmed"]}
        healthy = [p for p, v in votes.items() if v["kind"] == "healthy"]
        n, k, simple = len(rows), len(yes & shifted), len(yes & loop)
        self.says(f"In a random sample of {n:,} open-access papers with numbered sources, {k} have slipped numbers ({100 * k / n:.1f}%)")
        low, high = wilson(k, n)
        self.says(f"{n:,} numbered papers, {len(shifted)} reported, {k} confirmed: {100 * k / n:.2f}% (95% range {100 * low:.2f} to {100 * high:.2f}%)")
        self.says(f"for {k} of {len(shifted)} reported papers and for {len(yes & set(healthy))} of {len(healthy)} healthy papers")
        self.says(f"The program reported {len(shifted)} papers, and the readers confirmed {k} of them: {100 * k / len(shifted):.0f}%, the pass mark was 80%")
        self.says(f"of its {len(shifted)} best papers {simple} are confirmed")
        self.assertLess(k / len(shifted), 0.8)
        self.assertLess(k / simple, 1.25)
        self.assertEqual({len(v["votes"]) for p, v in votes.items() if v["votes"]}, {2})
        one = sum("meant" in v["votes"].values() for p, v in votes.items() if p in shifted)
        self.says(f"Under the old rule it could have been at most {one} of {len(shifted)}")
        self.says(f"Confirmed: {simple} of its {len(shifted)}, {k} of {len(shifted)} for the program. Two papers of the loop and one of the program had too few usable places to be shown "
                  f"and count as not confirmed. For the {len(shifted & loop)} papers that both name, the readers saw the sources that the program means, so this compares which "
                  f"papers are found, not who repairs them better. {len(yes & shifted & loop)} confirmed papers are in both "
                  f"lists, {len(yes & (shifted | loop))} in at least one")
        self.says(f"For {100 * sum(r['verdict'] == 'cannot tell' for r in rows) / n:.0f}% of the papers the answer is \"cannot tell\"")
        articles = load("results/samples.json")[LAST]["articles"]
        self.says(f"({100 * n / articles:.0f}% of the sampled articles)")

    def test_demo_shows_the_confirmed_papers(self):
        votes, shifted, _ = self.lists()
        confirmed = {p for p in shifted if votes[p]["confirmed"]}
        self.assertEqual({p["id"] for p in load("frameshift/found.json")}, confirmed)
        self.says(f"the {len(confirmed)} slipped papers that were found and confirmed")
        credits = (ROOT / "CREDITS.md").read_text(encoding="utf-8")
        for paper in confirmed:
            self.assertIn(paper, credits)
        kinds = collections.Counter(v["class"] for p, v in load(f"results/{LAST}/pdf.json").items() if p in confirmed)
        self.says(f"Of the {len(confirmed)} confirmed papers, {kinds['same shift']} have the same slip in the publisher's PDF, "
                  f"{kinds['only in the XML']} only in the XML, for {len(confirmed) - kinds['same shift'] - kinds['only in the XML']}")
        steps = [abs(s) for p in load("frameshift/found.json") for s in [max((x for x in p["stretches"] if x[2]), key=lambda x: x[1] - x[0])[2]]]
        self.says(f"In the longest slipped part the numbers are off by one place in {steps.count(1)} of them, in the others by up to {max(steps)}")
        noted = {p["id"] for p in load("frameshift/found.json") if "note" in p}        # the page must say when the PDF does not show the slip
        self.assertEqual(noted, {p for p, v in load(f"results/{LAST}/pdf.json").items() if p in confirmed and v["class"] != "same shift"})
        self.assertNotIn("`*`", credits)

    def test_planted_slips(self):
        found = load(f"results/{LAST}/planted.json")
        lost, added = "found when an entry is lost", "found when an entry is added"
        def of(name, alarms="no false alarm"):
            return [round(100 * found["methods"][name][alarms][kind]) for kind in (lost, added)]
        self.says(f"{found['papers']} papers, entry lost and entry added")
        for alarms in ("no false alarm", "1% false alarms"):
            ours, simple = of("sum over all walks", alarms), max((of(name, alarms) for name in opponents.ALL), key=sum)
            self.assertEqual(simple, of("one loop over offsets", alarms))
            self.says(f"{ours[0]}% and {ours[1]}%, the loop {simple[0]}% and {simple[1]}%")
        shipped = found["program as it is"]
        self.assertEqual(shipped["limit"], LIMIT)
        self.says(f"finds {100 * shipped[lost]:.0f}% and {100 * shipped[added]:.0f}%")
        few, more = (found["program as it is, by cited numbers after the place"][k] for k in ("0 to 4", "5 to 9"))
        self.says(f"it found {few[0]} of {few[1]} planted slips, with 5 to 9 numbers {more[0]} of {more[1]}")

    def test_borders(self):
        found = load(f"results/{LAST}/borders.json")
        begin, sure = found["begin of the slip, distance in numbers"], found["right numbers by the probability that the program gives"]
        self.says(f"is off by at most {begin['half of them at most']:.0f}, in nine of ten by at most {begin['nine of ten at most']:.0f} numbers")
        high, low = ([sum(sure[k][i] for k in keys) for i in (0, 1)] for keys in (("from 0.9", "from 0.99"), ("from 0.0", "from 0.5", "from 0.7")))
        self.says(f"{100 * high[0] / high[1]:.1f}% of the numbers that it is sure about are right, and {100 * low[0] / low[1]:.0f}% of the others")

    def test_what_the_reader_wrote(self):
        with tempfile.TemporaryDirectory() as copy:
            for name in ("key.json", "files.jsonl"):
                shutil.copy(ROOT / "results" / "reading" / name, copy)
            result = reading.score(copy)
        printed, repaired = result["haiku, printed"], result["haiku, repaired"]
        wrong = [part["shifted"]["rows"] - part["shifted"]["right"] for part in (printed, repaired)]
        rows, fine = printed["shifted"]["rows"], printed["healthy"]["rows"]
        self.assertEqual((printed["runs"], repaired["runs"], repaired["shifted"]["rows"]), (30, 30, rows))
        self.assertEqual([part["healthy"]["right"] for part in (printed, repaired)], [fine, fine])
        self.says(f"wrote {wrong[0]} of {rows} of them down wrong. After the repair: {wrong[1]} of {rows}")
        by_paper = list(printed["wrong rows by paper"].values())
        low, high = other_papers(*zip(*by_paper))
        self.says(f"{wrong[0]} of {rows} (range {100 * low:.0f} to {100 * high:.0f}% if other papers had been drawn) and {wrong[1]} of {rows}")
        self.says(f"The {fine} rows from the healthy parts of the same papers were all right in both versions")
        self.says(f"finds a warning in {printed['answers with a warning']} of the 30 answers with printed numbers "
                  f"and in {repaired['answers with a warning']} of the 30 with repaired numbers")
        self.assertEqual({r["run"] for r in lines("reading/recordings.jsonl")}, {r["run"] for r in lines("reading/files.jsonl")})

    def test_order_check_of_another_tool(self):
        found = load("results/order_check.json")
        self.says(f"for {found['slipped papers']['something reported']} of {found['slipped papers']['papers']} slipped papers "
                  f"and for {found['healthy papers']['something reported']} of {found['healthy papers']['papers']} healthy ones")

    def test_earlier_samples(self):
        def shifted(folder):
            return sum(r["verdict"] == "shifted" for r in lines(f"{folder}/count.jsonl"))
        first, second = (sum(v["confirmed"] for v in self.votes(f"{d}-final-set/blind-sets").values() if v["kind"] == "reported") for d in ("first", "second"))
        self.assertEqual((shifted("first-final-set"), shifted("second-final-set"), first, second), (29, 20, 28, 19))
        third, loop = self.votes("third-final-set/blind-sets"), self.votes("third-final-set/blind-loop")
        yes = {p for p, v in {**third, **loop}.items() if v["confirmed"]}
        named = {r["id"] for r in lines("third-final-set/count.jsonl") if r["opponents"]["one loop over offsets"] > 1.556}
        self.says(f"confirmed {sum(v['confirmed'] for v in third.values())} of {shifted('third-final-set')} papers. But the simple loop was as good: {len(yes & named)} of {len(named)}")
        key = {k["q"]: k for k in lines("first-final-set/blind-single/questions.jsonl")}
        votes = collections.defaultdict(collections.Counter)
        for run in lines("first-final-set/blind-single/answers.jsonl"):
            for q, choice in run["answers"]:
                votes[key[q]["paper"], key[q]["kind"]][choice == key[q]["printed"] if choice in "AB" else "?"] += 1
        yes = sum(v[False] + v[True] >= 4 and v[False] >= 0.75 * (v[False] + v[True]) for (_, kind), v in votes.items() if kind == "reported")
        self.says(f"confirmed only {yes} of {sum(kind == 'reported' for _, kind in votes)} papers")
        self.says(f"confirmed {second} of {shifted('second-final-set')} papers")

    def test_pilot(self):
        opus = [r for r in lines("pilot.jsonl") if "opus" in r["model"]]
        told = sum("reference list" in r["answer"] or "printed in the paper" in r["answer"] for r in opus)
        self.says(f"Claude Opus 5.6 did in {told} of {len(opus)} pilot runs")

    def test_small_numbers(self):
        self.says(f"{len(table())} numbers in [`table.json`")
        self.says(f"up to {BAND} places in each direction")
        length = len((ROOT / "frameshift" / "align.py").read_text(encoding="utf-8").splitlines())
        self.says(f"exactly and in {length} lines")
        time = load("results/time.json")
        self.says(f"{math.ceil(100 * time['seconds per paper']) / 100:.2f} seconds each")


if __name__ == "__main__":
    unittest.main()
