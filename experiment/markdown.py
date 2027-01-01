"""JATS XML -> Markdown for a reader: text, simple tables, and the numbered list. Citations are written as [12] or [3, 5-7]."""
import re
import xml.etree.ElementTree as ET

from frameshift.jats import entry, tag, text
from frameshift.paper import CLOSE, OPEN

LEAVE_OUT = {"supplementary-material", "graphic", "tex-math", "ref-list"}
OWN_BLOCK = {"table-wrap", "fig", "fig-group", "list", "disp-quote"}
ONE = OPEN + "[^" + CLOSE + "]*" + CLOSE
GROUP = re.compile(r"\s*[\[(]?\s*(" + ONE + r"(?:[\s,;\u2010-\u2015\u2212-]*" + ONE + r")*)\s*[\])]?")


def inline(e, out):
    if tag(e) in LEAVE_OUT or tag(e) in OWN_BLOCK:
        return
    if tag(e) == "xref" and e.get("ref-type") == "bibr":
        out.append(OPEN + text(e) + CLOSE)
        return
    out.append(e.text or "")
    for child in e:
        inline(child, out)
        out.append(child.tail or "")


def line(*elements):
    out = []
    for e in elements:
        inline(e, out)
        out.append(" ")
    joined = " ".join("".join(out).split())

    def cite(m):
        inner = re.sub("[" + OPEN + CLOSE + r"\[\]()]", "", m[1])
        return " [" + re.sub(r"\s*([,;])\s*", r"\1 ", inner).strip() + "] "
    return re.sub(r"\s+([.,;:)])", r"\1", " ".join(GROUP.sub(cite, joined).split()))


def block(e, out, depth):
    kind = tag(e)
    if kind in LEAVE_OUT:
        return
    if kind == "sec":
        for child in e:
            if tag(child) == "title":
                out.append("#" * min(depth, 5) + " " + text(child))
            else:
                block(child, out, depth + 1)
    elif kind == "p":
        out.append(line(e))
        for child in e.iter():
            if child is not e and tag(child) in ("table-wrap", "fig", "list"):
                block(child, out, depth)
    elif kind == "list":
        out.append("\n".join("- " + line(*item) for item in e if tag(item) == "list-item"))
    elif kind == "table-wrap":
        rows = ["| " + " | ".join(line(c) for c in row if tag(c) in ("td", "th")) + " |" for row in e.iter() if tag(row) == "tr"]
        out.append("**" + " ".join(line(c) for c in e if tag(c) in ("label", "caption")) + "**\n\n" + "\n".join(rows))
    elif kind == "fig":
        out.append("*" + " ".join(line(c) for c in e if tag(c) in ("label", "caption")) + "*")
    else:
        for child in e:
            block(child, out, depth)


def markdown(path):
    root = ET.parse(path).getroot()
    find = lambda *names: (x for x in root.iter() if tag(x) in names)  # noqa: E731
    front = next(find("front"))
    inside = lambda name: [text(x) for x in front.iter() if tag(x) == name and text(x)]  # noqa: E731
    names = inside("surname")
    out = ["# " + inside("article-title")[0],
           f"{', '.join(names[:6])}{' et al.' if len(names) > 6 else ''}. {inside('journal-title')[0]}, {inside('year')[0]}. Licence: CC BY."]
    for abstract in list(find("abstract"))[:1]:
        out.append("## Abstract")
        block(abstract, out, 3)
    for child in next(find("body")):
        block(child, out, 2)
    pairs = [p for p in (entry(r) for r in find("ref")) if p]
    out.append("## References")
    out.append("\n".join(f"{i}. {e.text}" for i, (_, e) in enumerate(pairs, 1)))
    return "\n\n".join(x for x in out if x.strip()) + "\n"
