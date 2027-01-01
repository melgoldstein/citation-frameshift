"""Collect the confirmed papers of the last set into frameshift/found.json, for the demo page.

    python experiment/make_demo.py FOLDER_WITH_XML=COUNT.jsonl=SCORE.json ...      (SCORE.json: result of the blind readers)

pdf.json, beside COUNT.jsonl, says whether the publisher's PDF has the same slip. If not, the page must say so.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from experiment.common import lines  # noqa: E402
from frameshift import jats, page  # noqa: E402
from frameshift.report import check  # noqa: E402

NOTE = {"only in the XML": "In the publisher's PDF the numbers are right: only the version in PubMed Central has slipped.",
        "not clear": "We could not check this with the publisher's PDF."}


def credit(folder):
    """id -> where the article was published, for the credit line that the licence CC BY asks for."""
    out = {}
    for row in lines(Path(folder) / "index.jsonl"):
        out[row["id"]] = row.get("citation") or row.get("cit") or ""
    return out


if __name__ == "__main__":
    papers = []
    for argument in sys.argv[1:]:
        folder, counts, votes = argument.split("=")
        confirmed, credits = json.loads(Path(votes).read_text(encoding="utf-8")), credit(folder)
        pdf = json.loads((Path(counts).parent / "pdf.json").read_text(encoding="utf-8"))
        for row in lines(counts):
            if row["verdict"] == "shifted" and confirmed.get(row["id"], {}).get("confirmed"):
                paper = jats.read(f"{folder}/{row['id']}.xml")
                link = f"https://pmc.ncbi.nlm.nih.gov/articles/{row['id'].split('.')[0]}/"
                note = {"note": NOTE[kind]} if (kind := pdf[row["id"]]["class"]) in NOTE else {}
                papers.append(page.describe(paper, check(paper), row["id"], citation=credits[row["id"]] + ". CC BY.", link=link, **note))
    papers.sort(key=lambda p: -sum(1 for m in p["means"] if m != 0) / p["size"])
    out = Path(__file__).parents[1] / "frameshift" / "found.json"
    out.write_text("[\n" + ",\n".join(json.dumps(p, ensure_ascii=False) for p in papers) + "\n]\n", encoding="utf-8", newline="\n")
    print(len(papers), "papers,", out.stat().st_size // 1000, "KB")
