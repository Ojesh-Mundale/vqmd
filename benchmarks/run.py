"""Write measurements only, excluding source text and file paths above the root."""

import csv
import json
import re
import sys
from pathlib import Path

from vqmd.compare import compare, evidence, microsoft


def words(s):
    return set(re.findall("[a-z]{4,}", s.lower()))


def run(root, dest):
    refs = json.loads((root / "refs.json").read_text())
    microsoft()
    with dest.open("w", newline="") as output:
        writer = csv.DictWriter(
            output,
            fieldnames=[
                "file",
                "method",
                "status",
                "ms",
                "tokens",
                "found",
                "expected",
            ],
        )
        writer.writeheader()
        for group in ["clip", "photo", "pdf", "screen", "recording"]:
            for path in sorted((root / group).iterdir()):
                name = path.relative_to(root).as_posix()
                target = words(refs.get(name, ""))
                for row in compare(path):
                    hits = target & words(evidence(row))
                    del row["content"]
                    writer.writerow(
                        dict(
                            file=name,
                            **row,
                            found=len(hits) if target else "",
                            expected=len(target) or "",
                        )
                    )
                output.flush()
                print(name, flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
