"""Loopback playground for trusted local files."""

from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, PlainTextResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .core import DOCS, IMAGES, VIDEOS, VQMD

app = FastAPI(title="VQMD", version="0.2.0")
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
)
busy = Lock()


@app.middleware("http")
async def guard(request, call_next):
    if request.method == "POST":
        if request.headers.get("origin", str(request.base_url).rstrip("/")) != str(
            request.base_url
        ).rstrip("/"):
            return PlainTextResponse("Same origin only", 403)
        size = request.headers.get("content-length", "")
        if not size.isdigit() or int(size) > 26 * 1024**2:
            return PlainTextResponse("Upload too large", 413)
    return await call_next(request)


@app.get("/", response_class=HTMLResponse)
def home():
    return Path(__file__).with_name("index.html").read_text(encoding="utf8")


@app.post("/convert")
def convert(
    file: UploadFile = File(...),  # noqa: B008
    budget: int = Form(1000, ge=32, le=10000),
    focus: str = Form("", max_length=200),
    check: str = Form("", max_length=100),
    encoding: str = Form("bytes"),
    ocr: bool = Form(True),
    comparison: bool = Form(False),
):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in IMAGES | VIDEOS | DOCS:
        raise HTTPException(415, "Unsupported file")
    if not busy.acquire(False):
        raise HTTPException(429, "Another conversion is running")
    try:
        with TemporaryDirectory() as folder:
            data = file.file.read(25 * 1024**2 + 1)
            if len(data) > 25 * 1024**2:
                raise HTTPException(413, "Choose a file under 25 MiB")
            path = Path(folder) / ("input" + ext)
            path.write_bytes(data)
            if comparison:
                from .compare import compare

                return {"results": compare(path, encoding=encoding, limit=60, ocr=ocr)}
            r = VQMD().convert(
                path,
                budget,
                focus=focus,
                checks=check.split(","),
                encoding=encoding,
                limit=60,
                ocr=ocr,
            )
            return {k: v for k, v in vars(r).items() if k != "events"}
    except HTTPException:
        raise
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            422, "Cannot decode input. Check file and optional dependencies."
        ) from exc
    finally:
        busy.release()


@app.get("/benchmarks")
def measurements():
    import csv

    with Path(__file__).with_name("results.csv").open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))
