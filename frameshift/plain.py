"""Read a paper or a report as Markdown or plain text: citations like [12] or [3, 5-7], then a numbered list of sources."""
import re

from .paper import CLOSE, DASH, OPEN, Entry, NotNumbered, Paper, split_sentences

HEADING = re.compile(r"^\s*(?:#+\s*|\*\*)?(?:\d+\.?\s+)?(references?|bibliography|literature(?: cited)?|sources|works cited)\b[\s:*#]*$", re.I)
ITEM = re.compile(r"^\s*(?:\[(\d{1,4})\]|(\d{1,4})[.)])\s+(\S.*)$")
BRACKET = re.compile(r"\[(\d{1,4}(?:\s*(?:" + DASH + r"|,|;)\s*\d{1,4})*)\](?!\()")                       # [7](link) is a link
OTHER = re.compile(r"\[(?:see |cf\. )?\s*\d{1,4}\b(?=\s*(?:[,;:\]]|pp?\.))[^\]\n]{0,80}\](?!\()")                                         # [12, p. 5] is not repaired, but named
RAISED = re.compile(r"(?:<sup>|\^)(\d[\d,;\s\u2010-\u2015-]*)(?:</sup>|\^)")
CODE = re.compile(r"(^ *```.*?^ *```|^ *~~~.*?^ *~~~|`[^`\n]+`|^ *\[\d+\]:.*?$)", re.S | re.M)              # code, and [7]: link
MARK = (r"(?:[ \t>]*(?:[-*+|#\u2022\u2023\u2043\u25a0-\u25ff\u00b7]|\(?(?:\d{1,3}|[a-z]|[ivx]{1,4})[.)]\s)"        # an item, a row of a table, a heading
        r"|\s*<(?:li|tr|p|br|div|h\d)\b)")
FIRST = re.compile(r"[\s>\u2013\u2014]*(?:\[[\d?][^\]\n]*\][\s,;]*)+(?=[^\s.,;:)!?*\[])")                                 # a line that opens with its citation
NUMBER = re.compile(r"\A[ \t>]*\(?(?:\d{1,3}|[a-z]|[ivx]{1,4})[.)]\s+(?=\[)")                                        # "1. [1] Name": the stop behind 1 ends no sentence
WIDE = 40                                                                                             # [1-300] is no citation


def split(text):
    """(text before the list, the entries, text behind the list). The list is 1, 2, 3 ... under the last fitting heading."""
    lines = text.splitlines(keepends=True)

    def goes_on(i, number):
        return any(m and int(m[1] or m[2]) == number for m in map(ITEM.match, lines[i:]))

    for start in reversed([i for i, line in enumerate(lines) if HEADING.match(line)]):
        items, end = [], len(lines)
        for i in range(start + 1, len(lines)):
            m, line = ITEM.match(lines[i]), lines[i].strip()
            number = int(m[1] or m[2]) if m else 0
            if number == len(items) + 1:
                items.append(m[3].strip())
            elif items and m and len(items) <= number <= len(items) + 3:
                raise NotNumbered(f"in the list of sources, {number} comes after {len(items)}")
            elif items and line:
                new = line.startswith("#") or not lines[i - 1].strip() and not lines[i][:1].isspace()
                if new and not goes_on(i, len(items) + 1):              # a heading, or a new paragraph: the list is over
                    end = i
                    break
                items[-1] += " " + line                                 # an entry that goes on in the next line
        if len(items) >= 2:
            return "".join(lines[:start]), items, "".join(lines[end:])
    raise NotNumbered("no numbered list 1, 2, 3 ... under a heading such as 'References' (one line for each: '1. ...' or '[1] ...')")


def style(text):
    """The way this text cites. With [12] in it, a raised number is an exponent."""
    return BRACKET if BRACKET.search(CODE.sub(" ", text)) else RAISED


def entry(line):
    who = re.split(r"[,;(]|\bet al\b", line, maxsplit=1)[0][:60]
    year = re.search(r"\b(?:19|20)\d\d\b", line)
    return Entry(title=line, names=[who], year=year[0] if year else "", text=line[:600])


def blocks(body):
    """Paragraphs, items of lists and rows of tables. An item that opens with its citation must not lend it to the item before."""
    for part in re.split(r"\n[\s>]*\n|\n(?=" + MARK + ")", body):
        part = NUMBER.sub("", part.strip())
        lines = part.splitlines()
        opens = [bool(FIRST.match(x)) for x in lines]
        if len(lines) > 2 and all("|" in x or "\t" in x.strip() for x in lines[1:]):                  # a table without outer lines
            yield from lines
        elif sum(opens) >= max(2, min(3, len(lines) - 1), len(lines) / 3):                            # too many for lines that were only wrapped
            starts = [i for i, yes in enumerate(opens) if yes]
            yield from ("\n".join(lines[i:j]) for i, j in zip([0, *starts], [*starts, len(lines)]) if i < j)
        else:
            yield part


def read(text):
    before, items, behind = split(text)
    paper = Paper(entries=[entry(x) for x in items])
    heading = re.search(r"^#\s+(.+)$", before, re.M)
    paper.title = heading[1].strip() if heading else ""
    body = CODE.sub(" ", before + "\n\n" + behind)
    cite = style(body)
    for block in blocks(body):
        line = cite.sub(lambda m: OPEN + m[1] + CLOSE, " ".join(block.split()))
        for sentence in split_sentences(line):
            paper.add_sentence(sentence)
    if not paper.cites:
        raise NotNumbered("no citations such as [12] in the text")
    return paper


def repair(text, result):
    """(the same text with repaired numbers, how many places were changed, the places that were left as printed).

    A number whose entry is lost becomes [?]. The list itself, code and links stay as they are.
    """
    changed, left = 0, []
    if result.verdict != "shifted":
        return text, changed, left
    before, items, behind = split(text)

    def fix(m):
        nonlocal changed
        if re.search(r"\[[^\]]*[^\d\s,;\]\u2010-\u2015-][^\]]*\]$", m.string[max(0, m.start() - 300):m.start()]):
            return m[0]                                                 # [the docs][25] is a link
        ranges = [[int(x) for x in re.findall(r"\d+", part)] for part in re.split(r"[,;]", m[1])]
        ranges = [(r[0], r[-1]) for r in ranges]
        if any(not 1 <= a <= b <= a + WIDE or b > result.reach for a, b in ranges):
            left.append(m[0])                                           # [0, 1], [2019] or [1-300]: no citation
            return m[0]
        new = []
        for a, b in ranges:
            whole = [result.entry(n) for n in range(a, b + 1)]
            if a < b and None not in whole and whole == list(range(whole[0], whole[0] + len(whole))):
                new.append(f"{whole[0]}-{whole[-1]}")
            else:
                new += ["?" if n is None else str(n) for n in whole]
        out = m[0].replace(m[1], ", ".join(new))
        if re.findall(r"\d+", out) == re.findall(r"\d+", m[0]):
            return m[0]                                                 # the same numbers: not even a dash is changed
        changed += 1
        return out

    def mend(part):
        left.extend(m[0] for piece in CODE.split(part)[::2] for m in OTHER.finditer(piece) if not BRACKET.match(m[0]))
        return "".join(piece if i % 2 else BRACKET.sub(fix, piece) for i, piece in enumerate(CODE.split(part)))

    listed = text[len(before):len(text) - len(behind)]
    return mend(before) + listed + mend(behind), changed, left
