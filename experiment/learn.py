"""Learn the evidence table from the building set: python experiment/learn.py FOLDER_WITH_XML"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from experiment.common import papers  # noqa: E402
from frameshift.evidence import Fit, learn  # noqa: E402

table = learn([Fit(p) for _, p in papers(sys.argv[1])])
out = Path(__file__).parents[1] / "frameshift" / "table.json"
out.write_text("[\n" + ",\n".join(json.dumps([*k, v]) for k, v in sorted(table.items())) + "\n]\n", encoding="utf-8", newline="\n")
print(len(table), "kinds of agreement learned")
