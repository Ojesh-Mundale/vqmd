"""Rebuild the report from per-input measurements."""

import csv
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median


def report(path):
    groups = defaultdict(list)
    with path.open() as f:
        for row in csv.DictReader(f):
            groups[(row["file"].split("/")[0], row["method"])].append(row)
    print(
        "| Group | Method | Outputs / files | Total tokens | Median ms | Matched words |"
    )
    print("|---|---|---:|---:|---:|---:|")
    for (group, method), rows in groups.items():
        ok = [r for r in rows if r["status"] == "ok"]
        total = sum(int(r["tokens"]) for r in ok) if ok else "—"
        ms = round(median(float(r["ms"]) for r in rows), 1)
        n = sum(int(r["expected"] or 0) for r in rows)
        m = sum(int(r["found"] or 0) for r in rows)
        score = f"{m}/{n}" if n and ok else "—"
        print(
            f"| {group} | {method} | {len(ok)}/{len(rows)} | {total} | {ms} | {score} |"
        )


if __name__ == "__main__":
    report(Path(sys.argv[1]))
