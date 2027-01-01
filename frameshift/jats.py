"""Read a paper in JATS XML, the format of PubMed Central.

Only what is printed counts. The link behind a citation can be right while the printed number is wrong,
so the number is taken from the text, never from the link.
"""
import re
import xml.etree.ElementTree as ET

from .paper import CLOSE, OPEN, Entry, NotNumbered, Paper, numbers_in, split_sentences

SKIP = {"table-wrap", "fig", "fig-group", "disp-formula", "tex-math", "graphic", "supplementary-material", "table", "ref-list"}
AUTHOR_YEAR = 0.9                            # at least this share of the citations must be plain numbers


def tag(e):
    return e.tag.split("}")[-1] if isinstance(e.tag, str) else ""


def text(e):
    return " ".join("".join(e.itertext()).split())


def flat(e, out):
    """Text of a paragraph with every citation wrapped in marks."""
    if tag(e) in SKIP:
        return
    if tag(e) == "xref" and e.get("ref-type") == "bibr":
        out.append(OPEN + text(e) + CLOSE)
        return
    out.append(e.text or "")
    for child in e:
        flat(child, out)
        out.append(child.tail or "")


def entry(ref):
    """One entry of the reference list."""
    label = next((text(c) for c in ref if tag(c) == "label"), "")
    cites = [c for c in ref.iter() if tag(c) in ("element-citation", "mixed-citation", "citation")]
    if not cites:
        return None
    def all_of(*names):
        return [text(x) for x in cites[0].iter() if tag(x) in names]
    whole = " ".join(text(c) for c in cites)
    journal = "journal" in (cites[0].get("publication-type") or cites[0].get("citation-type") or "")
    title = " ".join(all_of("article-title", "chapter-title", "data-title"))
    if not title and not (journal and all_of("source")):            # a book, a report or one line of free text
        title = " ".join(all_of("source")) or whole
    names = [n for n in all_of("surname", "collab") if n]
    year = next((y[:4] for y in all_of("year") if y), "")
    source = " ".join(all_of("source")[:1])
    if all_of("surname") and all_of("article-title", "chapter-title", "source"):
        people = ", ".join(names[:3]) + (" et al." if len(names) > 3 else "")
        whole = f"{people} ({year}). {' '.join(all_of('article-title', 'chapter-title')) or source}. {source}"
    return label.strip("[](). \u00a0"), Entry(title=title, names=names[:20], year=year, text=whole[:600])


def paragraphs(body):
    """Paragraphs that are not inside another paragraph, in reading order."""
    def walk(e, inside):
        if tag(e) in SKIP:
            return
        if tag(e) == "p" and not inside:
            yield e
            inside = True
        for child in e:
            yield from walk(child, inside)
    yield from walk(body, False)


def read(source):
    """JATS XML (a path or bytes) -> Paper. Raises NotNumbered when the paper has no plain numbered list."""
    root = ET.fromstring(source) if isinstance(source, bytes) else ET.parse(source).getroot()
    pairs = [p for p in (entry(r) for r in root.iter() if tag(r) == "ref") if p]
    labels = [p[0] for p in pairs]
    if any(labels) and labels != [str(i + 1) for i in range(len(labels))]:
        raise NotNumbered("the reference list is not labelled 1, 2, 3 ...")
    body = next((b for b in root.iter() if tag(b) == "body"), None)
    if body is None:
        raise NotNumbered("no full text")
    paper = Paper(entries=[p[1] for p in pairs])
    paper.title = next((text(t) for t in root.iter() if tag(t) == "article-title"), "")
    plain = marks = 0
    for p in paragraphs(body):
        out = []
        flat(p, out)
        line = re.sub(r"[ \t\r\n\u00a0\u2002-\u200a\u202f]+", " ", "".join(out))
        for m in re.finditer(OPEN + "([^" + CLOSE + "]*)" + CLOSE, line):
            marks += 1
            plain += bool(numbers_in(m[1], len(paper.entries)))
        for sentence in split_sentences(line):
            paper.add_sentence(sentence)
    if marks < 30 or plain < AUTHOR_YEAR * marks:
        raise NotNumbered("fewer than 30 citations, or they are not printed as plain numbers")
    return paper
