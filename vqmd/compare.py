"""Local comparison paths. Input must be a trusted local file."""

import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path
from time import perf_counter

import cv2

from .core import DOCS, IMAGES, VIDEOS, VQMD, documents, frames
from .format import counter, parse
from .vision import Tracker, palette, read_text


@lru_cache(maxsize=1)
def microsoft():
    from markitdown import MarkItDown

    return MarkItDown(enable_plugins=False)


def plain(path, limit, ocr):
    if path.suffix.lower() in DOCS:
        from itertools import islice

        return "\n\n".join(
            " ".join(p.split()) for p in islice(documents(path), limit) if p.strip()
        )
    tracker = Tracker()
    blocks = []
    for at, frame in frames(path, 1, limit, []):
        rows = [f"## {at}s", f"Colors: {palette(frame)}"]
        if ocr:
            content = read_text(frame, "eng")
            if content:
                rows.append("Text: " + content)
        list(tracker.update(frame))
        for key, (name, (x, y)) in tracker.last.items():
            rows.append(f"- {key} {name} at {x},{y}")
        blocks.append("\n".join(rows))
    return "\n\n".join(blocks)


def scene_ocr(path, limit):
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-loglevel",
                "error",
                "-protocol_whitelist",
                "file",
                "-t",
                str(limit),
                "-i",
                str(path),
                "-an",
                "-vf",
                r"select=eq(n\,0)+gt(scene\,0.20),scale=960:-2",
                "-vsync",
                "vfr",
                "-frames:v",
                str(limit),
                str(Path(d) / "%05d.png"),
            ],
            timeout=90,
            capture_output=True,
            check=True,
        )
        pages = sorted(Path(d).glob("*.png"))
        if not pages:
            raise ValueError("No scene frames")
        texts = (read_text(cv2.imread(str(p)), "eng") for p in pages)
        return "\n\n".join(f"## Scene {i}\n{s}" for i, s in enumerate(texts, 1) if s)


def compare(path, encoding="cl100k_base", limit=300, ocr=True, include_microsoft=True):
    path = Path(path).resolve(strict=True)
    ext = path.suffix.lower()
    if ext not in IMAGES | VIDEOS | DOCS:
        raise ValueError("Unsupported file")
    count = counter(encoding)

    def compact():
        r = VQMD().convert(path, 10**8, encoding=encoding, ocr=ocr, limit=limit)
        if r.omitted or r.warnings:
            raise ValueError("Incomplete extraction")
        return r.text

    methods = {"VQMD": compact, "Plain Markdown": lambda: plain(path, limit, ocr)}
    if include_microsoft:
        methods["MarkItDown"] = lambda: microsoft().convert(str(path)).text_content
    if ext in VIDEOS and ocr:
        methods["FFmpeg OCR"] = lambda: scene_ocr(path, limit)
    data = []
    for method, convert in methods.items():
        start = perf_counter()
        try:
            content = convert()
            elapsed = perf_counter() - start
            status = "ok" if content.strip() else "empty"
        except Exception as exc:  # noqa: BLE001
            elapsed = perf_counter() - start
            status = type(exc).__name__
            content = ""
        data.append(
            {
                "method": method,
                "status": status,
                "ms": round(1000 * elapsed, 1),
                "tokens": count(content) if status == "ok" else None,
                "content": content,
            }
        )
    return data


def evidence(row):
    if row["method"] == "VQMD" and row["status"] == "ok":
        return " ".join(
            e.value for e in parse(row["content"]) if e.kind in ("text", "ocr")
        )
    return row["content"]
