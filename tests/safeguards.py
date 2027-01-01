"""Take one safeguard out of the program at a time and run the tests: each time at least one test must fail.

    python tests/safeguards.py
"""
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).parents[1]
CUTS = [
    ("an entry without a title says nothing", "evidence.py", "if not title:", "if False:"),
    ("a sentence with 40 numbers counts like three", "evidence.py", "min(1.0, GROUP / fewest)", "1.0"),
    ("the precise place is preferred", "evidence.py", "<= max(GROUP, fewest)]", "<= 9999]"),
    ("a way back to 0 is cheap", "align.py", "add(out[home], v - HOME)", "add(out[home], v - 99)"),
    ("forward and backward sum use the same jumps", "align.py", "ready = jumps([NO if row[s] is None else match[s] + row[s] for s in range(size)], size // 2, False)",
     "ready = [NO if row[s] is None else match[s] + row[s] for s in range(size)]"),
    ("a number cannot mean an entry that does not exist", "align.py", "new_match = [NO if row[s] is None else ready[s] + row[s]", "new_match = [ready[s] + (row[s] or 0.0)"),
    ("the self-test decides about 'cannot tell'", "report.py", "elif all(score(p) >= LIMIT and judge(p, fit)[3] for p in (planted(rows, 1), planted(rows, -1))):", "elif True:"),
    ("the self-test asks for clear sentences too", "report.py", "score(p) >= LIMIT and judge(p, fit)[3] for", "score(p) >= LIMIT for"),
    ("a weak score is not reported", "report.py", "if total >= LIMIT:", "if total >= -60:"),
    ("the printed number counts, not the link", "jats.py", "out.append(OPEN + text(e) + CLOSE)", "out.append(OPEN + re.sub(r'\\D', '', e.get('rid') or '') + CLOSE)"),
    ("author-year papers are refused", "jats.py", "if marks < 30 or plain < AUTHOR_YEAR * marks:", "if False:"),
    ("the list must be labelled 1, 2, 3", "jats.py", "if any(labels) and labels != ", "if False and labels != "),
    ("a journal name alone is no title", "jats.py", "if not title and not (journal and all_of(\"source\")):", "if not title:"),
    ("a number must be inside the list", "paper.py", "if out and min(out) >= 1 and max(out) <= last else []", "if out else []"),
    ("a title cannot end the script of the page", "page.py", '.replace("<", "\\\\u003c")', ""),
    ("a broken range is written out", "plain.py", "if a < b and None not in whole and whole == list(range(whole[0], whole[0] + len(whole))):", "if a < b and None not in whole:"),
    ("'et al.' ends no sentence", "paper.py", '"""al e', '"""e'),
    ("a plant 'L.' ends no sentence before its citation", "paper.py", "ssp [A-Z]", "ssp"),
    ("a citation before a comma belongs to the words before", "paper.py", '(?=(?!" + CITED + r")[A-Z(\\[]', '(?=[A-Z(\\[" + OPEN + r"]'),
    ("a citation that goes on in lower case opens a sentence", "paper.py", '[a-z])")', '[~])")'),
    ("numbers behind the list are kept", "paper.py", "if n > size}", "if False}"),
    ("two parts of a name of the same length", "evidence.py", "key=lambda w: (-len(w), w)", "key=lambda w: -len(w)"),
    ("both planted shifts must be found", "report.py", "for p in (planted(rows, 1), planted(rows, -1))", "for p in (planted(rows, 1),)"),
    ("two clear sentences are needed", "report.py", "if clear else", "if True else"),
    ("a clear sentence has 3 bits", "report.py", "STRONG = 3.0", "STRONG = 1.5"),
    ("only numbers that slipped are witnesses", "report.py", "if s and n in fit.near and", "if s is not None and n in fit.near and"),
    ("two numbers in one sentence are one witness", "report.py", "{frozenset(fit.near[n]) for n,", "{n for n,"),
    ("the limit is 3.0", "report.py", "LIMIT = 3.0", "LIMIT = 1.5"),
    ("calling numbers lost is no way out", "align.py", "LOST = 2.0", "LOST = 0.6"),
    ("a slip at the edge is not repaired", "report.py", "or abs(s) == BAND else", "else"),
    ("the text counts on behind the end of the list", "report.py", "- min(0, last or 0)", ""),
    ("the rest of the sentence is evidence", "evidence.py", "0 if rest <= 0 else 1 if rest < 5 else 2", "0"),
    ("tables and figures are skipped", "jats.py", 'SKIP = {"table-wrap", "fig", ', 'SKIP = {"x", '),
    ("sentences with a number in 40 say less", "evidence.py", " * self.trust[n]", ""),
    ("no word counts twice", "evidence.py", " - self.near[n]", ""),
    ("rows of numbers teach nothing", "evidence.py", "if fit.trust[n] < 1:", "if False:"),
    ("the next two entries are no wrong examples", "evidence.py", "if abs(m - n) > 2:", "if m != n:"),
    ("no single kind of evidence is worth more than 8 bits", "evidence.py", "max(-4.0, min(8.0, bits))", "bits"),
    ("the page writes text, never HTML", "page.html", '$("finding").textContent', '$("finding").innerHTML'),
    ("at least 30 citations", "jats.py", "marks < 30 or", ""),
    ("nine of ten citations are plain numbers", "jats.py", "AUTHOR_YEAR = 0.9", "AUTHOR_YEAR = 0.3"),
    ("a paragraph inside a paragraph is read once", "jats.py", "inside = True", "inside = False"),
    ("a paper without full text is refused", "jats.py", "if body is None:", "if False:"),
    ("a note in the list is no entry", "jats.py", "if not cites:", "if False:"),
    ("a wide range of two citations is no range", "paper.py", "0 < numbers[0] - previous < 40", "0 < numbers[0] - previous"),
    ("a link in Markdown is no citation", "plain.py", r')*)\](?!\()")', r')*)\]")'),
    ("healthy text is not touched", "plain.py", 'if result.verdict != "shifted":', "if False:"),
    ("[2019] and [0, 1] are no citations", "plain.py", "if any(not 1 <= a <= b <= a + WIDE or b > result.reach for", "if any(False for"),
    ("raised numbers are exponents when there are brackets", "plain.py", "return BRACKET if BRACKET.search(CODE.sub(\" \", text)) else RAISED", "return re.compile(BRACKET.pattern + '|' + RAISED.pattern)"),
    ("a gap in the list is refused", "plain.py", "elif items and m and len(items) <= number <= len(items) + 3:", "elif False:"),
    ("the last heading counts", "plain.py", "for start in reversed([", "for start in ([i for i in []] + ["),
    ("an entry goes on in the next line", "plain.py", 'items[-1] += " " + line', "pass"),
    ("text behind the list is repaired too", "plain.py", "return mend(before) + listed + mend(behind), changed, left", "return mend(before) + listed + behind, changed, left"),
    ("code is not repaired", "plain.py", "piece if i % 2 else BRACKET.sub(fix, piece)", "BRACKET.sub(fix, piece)"),
    ("a link with a number is not repaired", "plain.py", "return m[0]                                                 # [the docs][25] is a link", "pass"),
    ("a wide range is no citation", "plain.py", "WIDE = 40", "WIDE = 400"),
    ("a new paragraph ends the list", "plain.py", "or not lines[i - 1].strip() and not lines[i][:1].isspace()", ""),
    ("the list may go on behind a line of text", "plain.py", "if new and not goes_on(i, len(items) + 1):", "if new:"),
    ("a list has two entries", "plain.py", "if len(items) >= 2:", "if items:"),
    ("a text without citations is refused", "plain.py", "if not paper.cites:", "if False:"),
    ("paragraphs are not joined", "plain.py", r're.split(r"\n[\s>]*\n|\n(?=" + MARK + ")", body)', "[body]"),
    ("an indented item is an item", "plain.py", r'MARK = (r"(?:[ \t>]*(?:', r'MARK = (r"(?:(?:'),
    ("a), (b) and iv) are items", "plain.py", r'|\(?(?:\d{1,3}|[a-z]|[ivx]{1,4})[.)]\s)"', r'|\d{1,3}[.)]\s)"'),
    ("items in HTML are items", "plain.py", r'r"|\s*<(?:li|tr|p|br|div|h\d)\b)"', 'r")"'),
    ("rows of a table stay apart", "plain.py", 'if len(lines) > 2 and all("|" in x or "\\t" in x.strip() for x in lines[1:]):', "if False:"),
    ("lines that open with a citation are items", "plain.py", "elif sum(opens) >= max(", "elif sum(opens) >= 1e9 + max("),
    ("one line that opens with a citation is no list", "plain.py", "max(2, min(3, len(lines) - 1), len(lines) / 3)", "1"),
    ("a stop behind the citation closes the line before", "plain.py", r'(?=[^\s.,;:)!?*\[])")', '")'),
    ("[1][2] on a line of their own close the line before", "plain.py", r'(?=[^\s.,;:)!?*\[])")', r'(?=[^\s.,;:)!?*])")'),
    ("[3 weeks] is no citation", "plain.py", r'(?=\s*(?:[,;:\]]|pp?\.))', ""),
    ("[?] opens an item too", "plain.py", r'(?:\[[\d?]', r'(?:\[\d'),
    ("the number of an item ends no sentence", "plain.py", 'NUMBER.sub("", part.strip())', "part.strip()"),
    ("a right citation is not written again", "plain.py", r'if re.findall(r"\d+", out) == re.findall(r"\d+", m[0]):', "if False:"),
    ("a place that is not repaired is named", "plain.py", "if not BRACKET.match(m[0]))", "if False)"),
    ("the paper is not written over", "__main__.py", "if len(set(files)) < len(files):", "if False:"),
    ("only clear sentences are shown as proof", "page.py", "< CLEAR:", "< -99:"),
    ("only sure numbers are shown as proof", "page.py", "if n in unsure or", "if"),
    ("precise sentences are shown first", "page.py", "choice.append((together > 2, ", "choice.append((False, "),
    ("a paper that cannot be checked", "__main__.py", "except NotNumbered as why:", "except ZeroDivisionError as why:"),
    ("a file that cannot be read", "__main__.py", "except (OSError, ValueError, SyntaxError, LookupError, RecursionError, http.client.HTTPException) as why:", "except ZeroDivisionError as why:"),
    ("a broken download", "__main__.py", ", http.client.HTTPException)", ")"),
    ("the installed command prints every title", "__main__.py", 'sys.stdout.reconfigure(errors="replace")', "pass"),
    ("the ends of the lines stay", "__main__.py", 'path.read_bytes().decode("utf-8-sig")', 'path.read_text(encoding="utf-8-sig")'),
    ("raised numbers are not repaired", "__main__.py", "if text is None or plain.style(text) is not plain.BRACKET:", "if text is None:"),
    ("numbers behind the list are named", "__main__.py", "if paper.beyond:", "if False:"),
    ("a place that cannot be written", "__main__.py", "except OSError as why:", "except ZeroDivisionError as why:"),
    ("XML cannot be repaired", "__main__.py", "if text is None or plain.style(text)", "if plain.style(text or '[1]')"),
    ("a byte order mark is no text", "__main__.py", "utf-8-sig", "utf-8"),
]


def noticed(job):
    """Cut one safeguard out of a copy of the program and run the tests there."""
    folder, (name, file, old, new) = job
    copy = Path(folder) / str(CUTS.index(job[1]))
    shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".git", "__pycache__", "out", "data", "results", "docs"))
    path = copy / "frameshift" / file
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise ValueError(f"cannot cut '{name}': the line stands {text.count(old)} times in {file}")
    path.write_text(text.replace(old, new), encoding="utf-8")
    run = subprocess.run([sys.executable, "-m", "unittest", "tests.test_align", "tests.test_check", "tests.test_read", "tests.test_page", "tests.test_main"],
                         cwd=copy, capture_output=True, text=True)
    return run.returncode != 0


def main():
    bad = 0
    with tempfile.TemporaryDirectory() as folder, ThreadPoolExecutor(6) as pool:
        for cut, seen in zip(CUTS, pool.map(noticed, [(folder, cut) for cut in CUTS])):
            print("noticed    " if seen else "NOT NOTICED", cut[0], flush=True)
            bad += not seen
    print(f"{len(CUTS) - bad} of {len(CUTS)} cuts are noticed by the tests")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
