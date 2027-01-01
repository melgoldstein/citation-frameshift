"""Command line.

    python -m frameshift                        open the page with the shifted papers that were found (no network)
    python -m frameshift check paper.md         check a Markdown or text file with citations like [12]
    python -m frameshift check paper.xml        check a paper in JATS XML
    python -m frameshift check PMC8154877       fetch an open paper from PubMed Central and check it
        --page out.html                         also write a page with the picture
        --repair fixed.md                       also write the text with repaired numbers (.md or .txt with [12], not raised numbers)

Exit code of a check: 0 nothing found, 1 the numbers are shifted, 2 the paper cannot be read or checked.
"""
import argparse
import http.client
import re
import sys
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

from . import jats, page, plain
from .paper import NotNumbered
from .report import check, in_words, spans

BUCKET = "https://pmc-oa-opendata.s3.amazonaws.com/"


def fetch(pmc):
    """JATS XML of an open paper, straight from the public bucket. Without a version the first one is taken."""
    name = pmc if "." in pmc else pmc + ".1"
    with urllib.request.urlopen(f"{BUCKET}{name}/{name}.xml", timeout=60) as r:
        return r.read()


def load(what):
    if re.fullmatch(r"PMC\d+(\.\d+)?", what):
        return jats.read(fetch(what)), None
    path = Path(what)
    if path.suffix.lower() in (".xml", ".nxml"):
        return jats.read(str(path)), None
    text = path.read_bytes().decode("utf-8-sig")            # not read_text: it would change the ends of the lines
    return plain.read(text), text


def save(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="")
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(prog="frameshift", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command")
    demo = commands.add_parser("demo", help="open the page with the papers that were found")
    demo.add_argument("--out", default="out/frameshift.html")
    demo.add_argument("--no-browser", action="store_true")
    one = commands.add_parser("check", help="check one paper")
    one.add_argument("paper")
    one.add_argument("--page")
    one.add_argument("--repair")
    args = parser.parse_args(argv if argv or argv is None else ["demo"])
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")            # a Windows console cannot print every letter
    try:
        return run(args)
    except OSError as why:
        print("Cannot write", why.filename or "", "-", why.strerror or why)
        return 2


def run(args):
    if args.command != "check":
        out = page.write(getattr(args, "out", "out/frameshift.html"), page.found())
        print("wrote", out)
        if not getattr(args, "no_browser", False):
            webbrowser.open(out.resolve().as_uri())
        return 0
    files = [Path(f).resolve() for f in (args.paper, args.page, args.repair) if f]
    if len(set(files)) < len(files):
        print("Nothing was done: the paper, the page and the repaired text need different file names.")
        return 2
    try:
        paper, text = load(args.paper)
    except NotNumbered as why:
        print("Cannot check this paper:", why)
        return 2
    except (OSError, ValueError, SyntaxError, LookupError, RecursionError, http.client.HTTPException) as why:    # no file, no XML ...
        print("Cannot read", args.paper, "-", why)
        return 2
    result = check(paper)
    print(f"{paper.title or args.paper}\n{len(paper.entries)} entries, {len(paper.cites)} of the numbers are cited.\n")
    print("\n".join(in_words(result)))
    if paper.beyond:
        print(f"Not in the list: {spans(sorted(paper.beyond))}.")
    if args.page:
        print("wrote", page.write(args.page, [page.describe(paper, result, name=args.paper)]))
    if args.repair:
        if text is None or plain.style(text) is not plain.BRACKET:
            print("--repair needs a .md or .txt file with citations like [12]. Raised numbers can be exponents, so they are not changed.")
            return 2
        fixed, changed, left = plain.repair(text, result)
        print(f"wrote {save(args.repair, fixed)}: {changed} places changed. Look at them: an interval such as [21, 30] looks like a citation.")
        if left:
            print("Left as printed, look at them yourself:", ", ".join(left[:20]), "..." if len(left) > 20 else "")
    return 1 if result.verdict == "shifted" else 0


if __name__ == "__main__":
    sys.exit(main())
