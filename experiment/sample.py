"""Fetch a random sample of open papers (JATS XML, licence CC BY) from the public bucket of PubMed Central.

    python experiment/sample.py FOLDER FIRST LAST [SECONDS]

Sample number i is a fixed random place: sha256("frameshift:i") gives an id between 6,000,000 and 13,900,000, and the
next article in the bucket is taken. Numbers below 6000 are the building set, 6000 to 14999 the first and
15000 to 23999 the second, 24000 to 32999 the third and 33000 to 41999 the fourth final set.
Articles without the licence CC BY are written into index.jsonl and skipped. Run it again to go on after a break.
"""
import hashlib
import json
import queue
import re
import sys
import threading
import time
import urllib.request
from pathlib import Path

BUCKET = "https://pmc-oa-opendata.s3.amazonaws.com/"


def get(url):
    for wait in (1, 3, None):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                return r.read()
        except OSError:
            if wait is None:
                raise
            time.sleep(wait)


def fetch(i, folder):
    start = 6_000_000 + int(hashlib.sha256(f"frameshift:{i}".encode()).hexdigest(), 16) % 7_900_000
    page = get(f"{BUCKET}?list-type=2&max-keys=1&delimiter=/&start-after=PMC{start}").decode()
    found = re.search(r"<CommonPrefixes><Prefix>(PMC\d+\.\d+)/</Prefix>", page)
    if not found:
        return {"i": i, "id": None}
    pmc = found[1]
    about = json.loads(get(f"{BUCKET}{pmc}/{pmc}.json"))
    if about.get("license_code") == "CC BY" and not about.get("is_historical_ocr") and about.get("xml_url"):
        (folder / f"{pmc}.xml").write_bytes(get(f"{BUCKET}{pmc}/{pmc}.xml"))
    return {"i": i, "id": pmc, "licence": about.get("license_code"), "citation": about.get("citation")}


def main(folder, first, last, seconds=1e9):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    index = folder / "index.jsonl"
    done = {json.loads(line)["i"] for line in index.read_text(encoding="utf-8").split("\n") if line} if index.exists() else set()
    todo, lock, end = queue.Queue(), threading.Lock(), time.time() + float(seconds)
    for i in range(int(first), int(last) + 1):
        if i not in done:
            todo.put(i)

    def work():
        while time.time() < end:
            try:
                i = todo.get_nowait()
            except queue.Empty:
                return
            try:
                row = fetch(i, folder)
            except (OSError, ValueError) as problem:
                print("number", i, "failed, run again:", problem)
                continue
            with lock, index.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")

    workers = [threading.Thread(target=work) for _ in range(16)]
    for w in workers:
        w.start()
    for w in workers:
        w.join()
    print("left:", todo.qsize())


if __name__ == "__main__":
    main(*sys.argv[1:])
