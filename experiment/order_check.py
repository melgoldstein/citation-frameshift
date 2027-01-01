"""The nearest existing check: does RefChecker's test of the citation order notice slipped numbers?

    python experiment/order_check.py REFCHECKER/backend/inline_citation_checker.py results/order_check.json FOLDER_OF_THE_LAST_SET FOLDER ...

RefChecker (https://github.com/markrussinovich/refchecker, MIT) looks for entries that nobody cites, numbers beyond the list, and
numbers that first appear in the wrong order. Its file needs only the standard library, so it can run alone. It gets the same text
and list as the AI readers (`markdown.py`): all confirmed papers and the 600 untouched papers of `plant.py`.
"""
import collections
import importlib.util
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from experiment.markdown import markdown  # noqa: E402
from experiment.plant import planted_papers  # noqa: E402
from frameshift import page  # noqa: E402

ROOT = Path(__file__).parents[1]


def main(checker, out, *folders):
    spec = importlib.util.spec_from_file_location("order_check", checker)
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)

    def report(name):
        path = next(p for p in (Path(f) / f"{name}.xml" for f in folders) if p.exists())
        body, entries = markdown(path).rsplit("\n\n## References\n\n", 1)
        listed = [{"index": i, "title": line.split(". ", 1)[-1]} for i, line in enumerate(entries.splitlines(), 1)]
        result = tool.inline_citation_report(body, listed)
        return "no answer" if result["abstained"] else "something reported" if result["issues"] else "nothing reported", result["counts"]

    healthy = [name for name, *_ in planted_papers(folders[0], ROOT / "results/fourth-final-set/count.jsonl", names=True)]
    found = {}
    for group, names in (("slipped papers", [p["id"] for p in page.found()]), ("healthy papers", healthy)):
        rows = [report(name) for name in names]
        found[group] = {"papers": len(rows), **collections.Counter(r[0] for r in rows),
                        "median number of reported places": sorted(r[1].get("issues", 0) for r in rows)[len(rows) // 2]}
    Path(out).write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(found, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
