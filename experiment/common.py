"""Shared helpers of the experiment scripts."""
import json
import xml.etree.ElementTree as ET
from pathlib import Path

from frameshift import jats
from frameshift.paper import NotNumbered


def papers(folder):
    """(PMC id, Paper) for every paper of a folder that cites with plain numbers, in the order of the file names."""
    for path in sorted(Path(folder).glob("*.xml")):
        try:
            yield path.stem, jats.read(str(path))
        except (NotNumbered, ET.ParseError):
            continue


def lines(path):
    """All rows of a .jsonl file."""
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").split("\n") if line]
