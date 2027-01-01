"""How much processor time does one numbered paper take?     python experiment/time_it.py FOLDER_WITH_XML results/time.json"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from experiment.common import papers  # noqa: E402
from frameshift.report import check  # noqa: E402

if __name__ == "__main__":
    start, count = time.process_time(), 0
    for _, paper in papers(sys.argv[1]):
        check(paper)
        count += 1
        if count == 200:
            break
    found = {"papers": count, "seconds per paper": round((time.process_time() - start) / count, 4)}
    Path(sys.argv[2]).write_text(json.dumps(found) + "\n", encoding="utf-8", newline="\n")
    print(found)
