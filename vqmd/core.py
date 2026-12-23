import math
import shutil
import subprocess
import tempfile
from itertools import islice
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

from .format import Event, pack
from .vision import Tracker, caption, palette, read_text

IMAGES = {".jpg", ".jpeg", ".webp", ".png", ".bmp", ".tiff"}
VIDEOS = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".gif"}
AUDIO = {".flac", ".mp3", ".wav", ".m4a", ".ogg"}
DOCS = {".pdf", ".docx", ".pptx", ".xlsx", ".txt", ".md", ".csv"}


def documents(path):
    ext = path.suffix.lower()
    if ext == ".pdf":
        from pypdf import PdfReader

        for page in PdfReader(path).pages:
            yield page.extract_text()
    elif ext == ".docx":
        from docx import Document

        doc = Document(path)
        for p in doc.paragraphs:
            yield p.text
        for t in doc.tables:
            for row in t.rows:
                yield " | ".join(c.text for c in row.cells)
    elif ext == ".pptx":
        from pptx import Presentation

        for slide in Presentation(path).slides:
            yield " ".join(s.text for s in slide.shapes if s.has_text_frame)
    elif ext == ".xlsx":
        from openpyxl import load_workbook

        book = load_workbook(path, read_only=True, data_only=True)
        try:
            for sheet in book:
                for row in sheet.values:
                    yield (
                        sheet.title
                        + " | "
                        + " | ".join(str(v) if v is not None else "" for v in row)
                    )
        finally:
            book.close()
    else:
        with path.open(encoding="utf-8-sig") as f:
            yield from f


def frames(path, fps, limit, warnings):
    if path.suffix.lower() in IMAGES:
        with Image.open(path) as image:
            if image.width * image.height > 40000000:
                raise ValueError("Image exceeds 40 MP")
            image = ImageOps.exif_transpose(image)
            image.thumbnail((1600, 1600))
            yield "0", cv2.cvtColor(np.asarray(image.convert("RGB")), cv2.COLOR_RGB2BGR)
        return
    cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG)
    try:
        rate = cap.get(cv2.CAP_PROP_FPS)
        if not cap.isOpened() or not math.isfinite(rate) or rate <= 0:
            raise ValueError("Unsupported video stream")
        if (
            cap.get(cv2.CAP_PROP_FRAME_WIDTH) * cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
            > 17000000
        ):
            raise ValueError("Video exceeds 17 MP")
        step = max(1, round(rate / fps))
        for i in range(min(limit * step, 100000)):
            if not cap.grab():
                break
            if i % step:
                continue
            ok, frame = cap.retrieve()
            if not ok:
                raise ValueError("Frame decode failed")
            h, w = frame.shape[:2]
            if max(w, h) > 1280:
                scale = 1280 / max(w, h)
                frame = cv2.resize(
                    frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA
                )
            yield f"{i / rate:.3f}", frame
        else:
            if cap.grab():
                warnings.append("Video sample limit reached")
    finally:
        cap.release()


def speech(path, model):
    from faster_whisper import WhisperModel

    with tempfile.TemporaryDirectory() as folder:
        wav = Path(folder) / "audio.wav"
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-loglevel",
                "error",
                "-protocol_whitelist",
                "file",
                "-i",
                str(path),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "16000",
                str(wav),
            ],
            check=True,
            timeout=300,
        )
        segments, _ = WhisperModel(
            model, device="cpu", compute_type="int8", local_files_only=True
        ).transcribe(str(wav))
        for seg in segments:
            yield Event(f"{seg.start:.3f}", "speech", " ".join(seg.text.split()))


class VQMD:
    def convert(
        self,
        path,
        max_tokens=1000,
        *,
        encoding="cl100k_base",
        focus="",
        checks=(),
        fps=1,
        limit=300,
        ocr=True,
        lang="eng",
        model=None,
        whisper=None,
        people=False,
    ):
        path = Path(path).resolve(strict=True)
        ext = path.suffix.lower()
        if not path.is_file() or ext not in IMAGES | VIDEOS | AUDIO | DOCS:
            raise ValueError("Unsupported input")
        if not 0 < fps <= 30 or not 1 <= limit <= 10000:
            raise ValueError("Invalid sample rate or limit")
        events = []
        warnings = []
        samples = 0
        if ext in DOCS:
            media = "document"
            for i, line in enumerate(islice(documents(path), limit + 1), 1):
                if i > limit:
                    warnings.append("Document limit reached")
                    break
                samples = i
                content = " ".join(line.split())
                for offset in range(0, len(content), 240):
                    events.append(Event(str(i), "text", content[offset : offset + 240]))
        elif ext in AUDIO:
            media = "audio"
            if not whisper:
                raise ValueError("Audio requires --whisper with a local model")
        else:
            media = "image" if ext in IMAGES else "video"
            if ocr and not shutil.which("tesseract"):
                warnings.append("Tesseract unavailable, OCR skipped")
                ocr = False
            tracker = Tracker(people)
            last = {}
            prev = None
            for at, frame in frames(path, fps, limit, warnings):
                samples += 1
                thumb = cv2.resize(frame, (96, 54), interpolation=cv2.INTER_AREA)
                if prev is not None and cv2.absdiff(thumb, prev).max() < 12:
                    continue
                prev = thumb
                values = {"palette": palette(frame)}
                if ocr:
                    values["ocr"] = read_text(frame, lang)
                if model:
                    values["caption"] = caption(frame, model)
                for key, value in values.items():
                    if last.get(key, "") != value:
                        if key == "ocr" and len(value) > 240:
                            for offset in range(0, len(value), 240):
                                events.append(
                                    Event(at, key, value[offset : offset + 240])
                                )
                        else:
                            events.append(Event(at, key, value))
                        last[key] = value
                for item in tracker.update(frame):
                    events.append(Event(at, "track", item))
            if not samples:
                raise ValueError("No frames decoded")
        if whisper and ext in AUDIO | VIDEOS:
            events.extend(speech(path, whisper))
            events.sort(key=lambda e: float(e.at))
        if not events:
            raise ValueError("No content extracted. Scanned PDFs need OCR first.")
        return pack(
            media, events, samples, warnings, max_tokens, focus, encoding, checks
        )
