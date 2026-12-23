"""Reproducible timeline compression experiment. Run after installing VQMD."""

import tempfile
from pathlib import Path

import cv2
import numpy as np

from vqmd import VQMD, parse
from vqmd.format import counter


def fixture(path):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 10, (640, 320))
    if not writer.isOpened():
        raise RuntimeError("MP4 encoder unavailable")
    try:
        for state, x in [("BUILD", 40), ("TEST", 250), ("READY", 450)]:
            frame = np.full((320, 640, 3), 255, dtype=np.uint8)
            cv2.putText(
                frame, state, (36, 110), cv2.FONT_HERSHEY_SIMPLEX, 2.5, (16, 16, 16), 5
            )
            cv2.rectangle(frame, (x, 165), (x + 120, 240), (0, 0, 220), -1)
            for _ in range(40):
                writer.write(frame)
    finally:
        writer.release()


def benchmark(path):
    fixture(path)
    result = VQMD().convert(path, checks=["BUILD", "TEST", "READY"])
    # Expand the extracted state at each sampled second for a like-for-like text baseline.
    state = {}
    lines = ["# VQMD/1 video"]
    for sec in range(12):
        for e in result.events:
            if float(e.at) == sec:
                state[e.kind] = e
        lines.extend(e.line().replace(e.at, f"{sec:.3f}", 1) for e in state.values())
    baseline = counter(result.unit)("\n".join(lines) + "\n")
    print(result.text)
    print(
        f"Expanded {baseline}, compact {result.tokens} tokens, reduction {1 - result.tokens / baseline:.1%}"
    )
    assert result.samples == 12 and not result.missing and not result.omitted
    assert [(float(e.at), e.value) for e in parse(result.text) if e.kind == "ocr"] == [
        (0, "BUILD"),
        (4, "TEST"),
        (8, "READY"),
    ]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        benchmark(Path(d) / "build.mp4")
