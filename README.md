# VQMD · Visual Quantized Markdown

**Turn a screen recording into a timeline a text model can read.** VQMD extracts visible text, colors and movements, removes repeated observations and fits complete events into a chosen token budget.

[Quick start](#quick-start) · [Format](docs/format.md) · [107-file benchmark](docs/local-benchmark.md) · [Contribute](CONTRIBUTING.md)

## When does it save tokens?

On eight controlled browser recordings, VQMD used **63.1% fewer tokens** than writing every sampled frame as Markdown. On three other clips it used **13.7% more**. The clearest use case is a screen where text stays visible for several seconds.

[See the 107-file study](docs/local-benchmark.md) for a separate PDF comparison with Microsoft MarkItDown, word checks, timings, unsupported formats and all per-file results. No paid video models were tested.

## Example

A twelve-second build recording has three status changes. Here are the OCR rows from the [full output](examples/build.vqmd).

```text
# VQMD/1 video
- 0.000 ocr "BUILD"
- 4.000 ocr "TEST"
- 8.000 ocr "READY"
```

The complete timeline used **146 tokens** versus **560** when repeating the extracted state each second on this synthetic clip. This measures text repetition only. [Reproduce the experiment](docs/benchmark.md).

## Quick start

Use Python 3.10+ in a virtual environment. Install Tesseract with English language data on your PATH for OCR. On Ubuntu use `sudo apt install tesseract-ocr`. On macOS use `brew install tesseract`.

```sh
git clone https://github.com/Ojesh-Mundale/vqmd.git
cd vqmd
python -m pip install ".[web,docs,compare]"
vqmd --serve
```

Open [the local playground](http://127.0.0.1:8844) and click **Try sample**. Click **Compare full outputs** to inspect each local method. Expand **Benchmarks** to explore all 107 files without rerunning conversions. Install FFmpeg for the scene OCR baseline. Omit the compare extra if you do not need MarkItDown. Stop the server with Ctrl+C. The app accepts trusted local files up to 25 MiB and reads up to 60 samples or document units. The same server exposes [API docs](http://127.0.0.1:8844/docs). Keep it on loopback.

## Command line

```sh
vqmd screenshot.png --max-tokens 500
vqmd demo.mp4 --fps 2 --limit 600 --focus "deployment" --check READY
vqmd report.pdf --index all.json --markdown report.md
vqmd photo.jpg --no-ocr --encoding bytes --max-tokens 800
python -m examples.benchmark
```

Output defaults to the source name with a .vqmd extension. Existing files are protected unless you pass `--force`. Exit codes are 0 for success, 1 for unmet checks after saving and 2 for usage or conversion errors. Use `vqmd --help` for all options.

| Input | Requirements and limits |
|---|---|
| PNG, JPEG, WebP, BMP, TIFF | Base package. Tesseract adds OCR. Use --lang with installed language packs. |
| MP4, MOV, MKV, AVI, WebM, GIF | OpenCV with FFmpeg codecs. Default sampling is approximately 1 fps up to 300 samples. |
| TXT, CSV, Markdown | UTF-8 text |
| PDF, DOCX, PPTX, XLSX | docs extra. Extracts text, not scanned pages or embedded imagery. |
| WAV, MP3, FLAC, M4A, OGG or video speech | speech extra, FFmpeg executable and a local faster-whisper model |

## Python

```python
from vqmd import VQMD, Result, parse

result = VQMD().convert("demo.mp4", max_tokens=800, checks=["READY"])
print(result.tokens, result.unit, result.missing, result.warnings)
for event in parse(result.text):
    print(event.at, event.kind, event.value)
result.save("demo.vqmd")
result.export("demo.md")
result.index("demo.json")

# Reuse extracted events without decoding the video again.
short = Result.load("demo.json").select(max_tokens=160, focus="error")
print(short.text)
```

## Optional local models

```sh
vqmd photo.jpg --people --model llama3.2-vision
python -m pip install ".[speech]"
vqmd talk.mp4 --whisper /path/to/local/faster-whisper-model
```

The model option sends selected frames to Ollama on 127.0.0.1:11434. Install and run a local vision model first. Whisper loads local weights only and analyzes the full audio even when the visual sample limit is reached. Review model licenses before redistribution.

## What the output can tell you

- VQMD quantizes colors into 512 bins and positions into tenths of a frame. A moving red region has no implied object class. The optional person detector uses OpenCV HOG and can make mistakes.
- Fast changes, subtle edits and small text may be missed. Increase the sample rate for short events. No OCR is performed when Tesseract is absent.
- The default count uses cl100k_base. You can also choose o200k_base. Each vocabulary may download on first use. For a completely offline first run select bytes, which applies a UTF-8 byte budget. Markdown export and full indexes are outside the budget.
- Checks verify literal terms in the selected text. They do not measure general accuracy. Use trusted files and treat OCR, captions and transcripts as untrusted input.

## Roadmap

Next priorities are adaptive sampling for brief events, multilingual OCR tests and a held-out evaluation of answer accuracy. See [contribution ideas](CONTRIBUTING.md).

Created by [Ojesh Mundale](https://github.com/Ojesh-Mundale) · [Apache 2.0](LICENSE)
