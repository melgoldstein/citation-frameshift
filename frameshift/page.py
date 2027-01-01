"""Write the page with the ladder pictures: one file, no network, no libraries."""
import json
from pathlib import Path

from .evidence import BAND as HOME           # the column of offset 0
from .report import in_words

CLEAR = 2.0                                  # bits: a sentence is shown when it speaks at least this much for the meant entry


def clearest(paper, result, how_many=6):
    """The sentences of the shifted stretches where the meant entry fits much better than the printed one."""
    choice, unsure = [], set(result.unsure)
    for n, places in paper.cites.items():
        meant = result.entry(n)
        if n in unsure or n > len(paper.entries) or meant in (None, n):
            continue
        row = result.rows[n - 1]
        if row[HOME + meant - n] - row[HOME] < CLEAR:
            continue
        together, _, spot = min(((p[2], len(p[1]), s) for p, s in zip(places, paper.spots[n])), key=lambda p: p[:2])
        choice.append((together > 2, row[HOME] - row[HOME + meant - n], n, meant, spot))
    out = []
    for _, _, n, meant, (before, printed, behind) in sorted(sorted(choice)[:how_many], key=lambda c: c[2]):
        out.append({"n": n, "before": ("\u2026" if len(before) > 220 else "") + before[-220:], "cited": printed,
                    "behind": behind[:80] + ("\u2026" if len(behind) > 80 else ""),
                    "printed": paper.entries[n - 1].text[:230], "meant": paper.entries[meant - 1].text[:230], "entry": meant})
    return out


def describe(paper, result, name="", **about):
    """All that the page needs to know about one paper."""
    shifted = result.verdict == "shifted"
    bits = [max(0.0, max(x for x in row if x is not None)) for row in result.rows]
    return {"id": name, "title": paper.title or name, "size": len(paper.entries), "verdict": result.verdict,
            "means": result.means if shifted else [0] * len(paper.entries),
            "bits": [round(b, 1) for b in bits], "cited": sorted(n for n in paper.cites if n <= len(paper.entries)),
            "stretches": [[s.first, s.last, s.offset] for s in result.stretches], "unsure": result.unsure, "finding": in_words(result),
            "sentences": clearest(paper, result) if shifted else [], **about}


def found():
    """The confirmed papers of the experiment, stored with the program."""
    return json.loads(Path(__file__).with_name("found.json").read_text(encoding="utf-8"))


def write(path, papers):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(papers, ensure_ascii=False).replace("<", "\\u003c")      # a title must never end the script
    html = Path(__file__).with_name("page.html").read_text(encoding="utf-8").replace("/*PAPERS*/[]", data, 1)
    path.write_text(html, encoding="utf-8", newline="\n")
    return path
