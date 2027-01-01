"""Draw the two pictures of the README.

    python experiment/picture.py PAPER.xml FIRST LAST "credit line"      docs/example.svg: sentences of one paper and its list, moving
    python experiment/picture.py                                         docs/wall.svg: all papers of frameshift/found.json
"""
import json
import sys
import textwrap
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from frameshift import jats  # noqa: E402
from frameshift.report import check  # noqa: E402

W, LEFT, RIGHT, TOP, ROW = 940, 455, 560, 92, 62
STYLE = """text{font-family:system-ui,"Segoe UI",Helvetica,Arial,sans-serif;fill:#191919}
.soft{fill:#666}.page{fill:#fff;stroke:#e7e7e7}.box{fill:#f4f4f4}.bad{fill:#dc3c3d}.good{fill:#257de0}.rung{stroke:#c2c2c2}
@media (prefers-color-scheme:dark){text{fill:#efefef}.soft{fill:#9c9c9c}.page{fill:#191919;stroke:#303030}.box{fill:#262626}
.bad{fill:#eb6263}.good{fill:#338ced}.rung{stroke:#474747}}"""
TIMES = 'keyTimes="0;0.36;0.5;0.94;1" dur="9s" repeatCount="indefinite"'
EASE = 'calcMode="spline" keySplines="0 0 1 1;.6 0 .3 1;0 0 1 1;.6 0 .3 1"'


def moving(name, wrong, right):
    return f'<animate attributeName="{name}" values="{wrong};{wrong};{right};{right};{wrong}" {TIMES} {EASE}/>'


def colour():
    return f'<animate attributeName="stroke" values="#e24b4c;#e24b4c;#2f86e6;#2f86e6;#e24b4c" {TIMES}/>'


def draw(paper, first, last, credit):
    result, out = check(paper), []
    say = lambda x, y, s, size=15, cls="", more="": out.append(  # noqa: E731
        f'<text x="{x}" y="{y}" font-size="{size}" class="{cls}" {more}>{escape(s)}</text>')
    entries = list(range(first, last + 2))
    y_of = {n: TOP + 20 + (n - first) * ROW for n in entries}
    say(28, 40, "What the paper says", 17, "", 'font-weight="600"')
    say(RIGHT, 40, "Its reference list", 17, "", 'font-weight="600"')
    for n in range(first, last + 1):
        before, _, _ = min(paper.cites[n], key=lambda p: len(p[0]))
        lines = textwrap.wrap(before.strip().rstrip("[( "), 50)[-2:]
        y = y_of[n]
        for i, line in enumerate(lines):
            say(28, y + 5 + 20 * (i - (len(lines) - 1) / 2), line)
        say(LEFT - 12, y + 6, f"[{n}]", 17, "", 'font-weight="700" text-anchor="end"')
    for n in entries:
        e, y = paper.entries[n - 1], y_of[n]
        out.append(f'<rect x="{RIGHT}" y="{y - 24}" width="{W - RIGHT - 28}" height="48" rx="7" class="box"/>')
        names = ", ".join(e.names[:3]) + f" ({e.year})"
        say(RIGHT + 14, y - 3, f"{n}.  {names}", 15, "", 'font-weight="600"')
        title = e.title if len(e.title) < 48 else e.title[:46].rsplit(" ", 1)[0] + " \u2026"
        say(RIGHT + 14, y + 15, title, 13, "soft")
    for n in range(first, last + 1):
        m = result.entry(n)
        out.append(f'<line x1="{LEFT}" y1="{y_of[n]}" x2="{RIGHT - 6}" y2="{y_of[n]}" stroke="#e24b4c" stroke-width="3" stroke-linecap="round">'
                   f'{moving("y2", y_of[n], y_of[m])}{colour()}</line>')
        out.append(f'<circle cx="{RIGHT - 6}" cy="{y_of[n]}" r="4.5" fill="#e24b4c">{moving("cy", y_of[n], y_of[m])}'
                   f'{colour().replace("stroke", "fill")}</circle>')
    for text, cls, seen in (("as printed", "bad", "1;1;0;0;1"), ("meant", "good", "0;0;1;1;0")):
        start = seen[0]
        out.append(f'<text x="{(LEFT + RIGHT) / 2 - 14}" y="40" font-size="15" font-weight="600" text-anchor="middle" class="{cls}" opacity="{start}">'
                   f'{text}<animate attributeName="opacity" values="{seen}" {TIMES}/></text>')
    # the whole paper as a ladder
    size, base = len(paper.entries), y_of[entries[-1]] + 78
    x = lambda n: 34 + (n - 1) * (W - 68) / (size - 1)  # noqa: E731
    a, b = [(s.first, s.last) for s in result.stretches][0]
    say(28, base - 22, f"The whole paper: {size} numbers above, {size} entries below. Red: [{a}] to [{b}], slipped by one place, says the program.", 14, "soft")
    for n in range(1, size + 1):
        m = result.entry(n)
        style = 'class="rung"' if m == n else 'stroke="#e24b4c"'
        out.append(f'<line x1="{x(n):.1f}" y1="{base}" x2="{x(m):.1f}" y2="{base + 44}" {style} stroke-width="3" stroke-linecap="round"/>')
    say(28, base + 70, credit, 11.5, "soft")
    height = base + 86
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" width="{W}" height="{height}" role="img" '
            f'aria-label="Sentences of a paper, joined to the sources under their printed numbers, then to the sources that are meant">'
            f'<style>{STYLE}</style><rect x=".5" y=".5" width="{W - 1}" height="{height - 1}" rx="12" class="page"/>' + "\n".join(out) + "</svg>\n")


def wall(papers, columns=6, width=150, height=34, gap=14):
    rows, out = -(-len(papers) // columns), []
    for i, p in enumerate(papers):
        x0, y0 = 20 + i % columns * (width + gap), 20 + i // columns * (height + gap)
        x = lambda n: x0 + (n - 0.5) * width / p["size"]  # noqa: B023,E731
        for cls, wanted in (("ok", lambda s: s == 0), ("off", lambda s: s not in (0, None))):
            path = "".join(f"M{x(n):.1f} {y0}L{x(n + s):.1f} {y0 + height}" for n, s in enumerate(p["means"], 1) if wanted(s))
            out.append(f'<path class="{cls}" stroke-width="{min(1.2, 0.45 * width / p["size"]):.2f}" d="{path}"/>')
    w, h = 40 + columns * width + (columns - 1) * gap, 40 + rows * height + (rows - 1) * gap
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
            f'aria-label="{len(papers)} small ladders, one per paper. Red, tilted rungs: numbers that lead to the wrong source">'
            '<style>.page{fill:#fff;stroke:#e7e7e7}path{fill:none;stroke-linecap:round}.ok{stroke:#c2c2c2}.off{stroke:#dc3c3d}'
            '@media (prefers-color-scheme:dark){.page{fill:#191919;stroke:#303030}.ok{stroke:#474747}.off{stroke:#eb6263}}</style>'
            f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="12" class="page"/>' + "\n".join(out) + "</svg>\n")


if __name__ == "__main__":
    docs = Path(__file__).parents[1] / "docs"
    if len(sys.argv) == 1:
        found = json.loads((docs.parent / "frameshift" / "found.json").read_text(encoding="utf-8"))
        (docs / "wall.svg").write_text(wall(found), encoding="utf-8", newline="\n")
        sys.exit(print("wrote", docs / "wall.svg"))
    source, first, last, credit = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    out = docs / "example.svg"
    out.write_text(draw(jats.read(source), first, last, credit), encoding="utf-8", newline="\n")
    print("wrote", out)
