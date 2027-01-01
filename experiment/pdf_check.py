"""Is the shift printed in the publisher's PDF too, or only in the XML?   (needs: pip install pypdfium2)

    python experiment/pdf_check.py FOLDER_WITH_XML COUNT.jsonl FOLDER_FOR_PDFS OUT.json

For every reported paper and every number n of its shifted stretch, which really means entry m of the XML:
* text: do the same words in the PDF carry the same number n?
* list: which number stands in the PDF before the title of entry m? m: the PDF has the same shift. n: the PDF is right.
"""
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from experiment.common import lines  # noqa: E402
from experiment.sample import BUCKET  # noqa: E402
from frameshift import jats  # noqa: E402

LIGATURES = {"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl"}
AT_LINE_START = re.compile(r"(?:^|[\r\n])[ \t]*[\[(]?(\d{1,3})(?:[\])]\.?|\.|\s)(?=\s*\S)")


def pdf_text(path):
    import pypdfium2
    pdf = pypdfium2.PdfDocument(str(path))
    return "\n".join(page.get_textpage().get_text_range() for page in pdf)


def squeeze(s):
    """(only letters and digits in lower case, the place of each of them in s): line breaks and hyphens do not matter."""
    out, where = [], []
    for i, c in enumerate(s):
        for x in LIGATURES.get(c, c).lower():
            if x.isalnum():
                out.append(x)
                where.append(i)
    return "".join(out), where


def number_before(raw, flat, where, title):
    """The number at the start of the line with this title or shortly above, as the PDF prints it. None: not found."""
    key = squeeze(title)[0][:45]
    at = flat.rfind(key) if len(key) >= 25 else -1                       # the last place: the list stands at the end
    if at < 0:
        return None
    numbers = AT_LINE_START.findall(raw[max(0, where[at] - 450):where[at]])
    return int(numbers[-1]) if numbers else None


def look_up(paper, row, raw):
    flat, where = squeeze(raw)
    same = found = shifted = right = other = 0
    for first, last, offset in row["stretches"]:
        for n in range(first, last + 1) if offset else ():
            for before, _, together in paper.cites.get(n, []):
                words = squeeze(before)[0][-40:]
                at = flat.find(words) if len(words) >= 25 else -1
                if at >= 0:
                    found += 1
                    same += str(n) in flat[at + len(words):at + len(words) + 4 + 4 * together]
            if 1 <= n + offset <= len(paper.entries):
                printed = number_before(raw, flat, where, paper.entries[n + offset - 1].title)
                if printed is not None:
                    shifted += printed == n + offset
                    right += printed == n
                    other += printed not in (n, n + offset)
    kind = "same shift" if shifted > 3 * right and shifted >= 3 else "only in the XML" if right > 3 * shifted and right >= 3 else "not clear"
    return {"class": kind, "text: same number": [same, found], "list: same number, number of the text, another": [shifted, right, other]}


if __name__ == "__main__":
    xml, counts, pdfs, out = sys.argv[1:5]
    Path(pdfs).mkdir(parents=True, exist_ok=True)
    result = {}
    for row in lines(counts):
        if row["verdict"] != "shifted":
            continue
        path = Path(pdfs) / f"{row['id']}.pdf"
        if not path.exists():
            try:
                path.write_bytes(urllib.request.urlopen(f"{BUCKET}{row['id']}/{row['id']}.pdf", timeout=60).read())
            except urllib.error.HTTPError:
                result[row["id"]] = {"class": "no PDF"}
                continue
        result[row["id"]] = look_up(jats.read(f"{xml}/{row['id']}.xml"), row, pdf_text(path))
        print(row["id"], *result[row["id"]].values(), flush=True)
    Path(out).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
