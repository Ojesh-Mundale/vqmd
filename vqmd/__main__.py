import argparse
import sys
from pathlib import Path

from . import VQMD


def main():
    p = argparse.ArgumentParser(description="Visual Quantized Markdown")
    p.add_argument("input", nargs="?", type=Path)
    p.add_argument("-o", "--output", type=Path)
    p.add_argument("--max-tokens", type=int, default=1000)
    p.add_argument(
        "--encoding",
        choices=["bytes", "cl100k_base", "o200k_base"],
        default="cl100k_base",
    )
    p.add_argument("--focus", default="")
    p.add_argument("--check", action="append", default=[])
    p.add_argument("--fps", type=float, default=1)
    p.add_argument("--limit", type=int, default=300)
    p.add_argument("--lang", default="eng")
    p.add_argument("--no-ocr", action="store_true")
    p.add_argument("--people", action="store_true")
    p.add_argument("--model", help="Installed local Ollama vision model")
    p.add_argument("--whisper", help="Local faster-whisper model directory")
    p.add_argument("--index", type=Path)
    p.add_argument("--markdown", type=Path)
    p.add_argument("--serve", action="store_true")
    p.add_argument("--force", action="store_true")
    args = p.parse_args()
    if args.serve:
        import uvicorn

        uvicorn.run("vqmd.web:app", host="127.0.0.1", port=8844)
        return
    if not args.input:
        p.error("Choose an input or --serve")
    out = args.output or args.input.with_suffix(".vqmd")
    targets = [x.resolve() for x in [out, args.index, args.markdown] if x]
    if len(set(targets)) != len(targets) or args.input.resolve() in targets:
        p.error("Use separate input and output paths")
    for dest in targets:
        if dest.exists() and (not args.force or dest.samefile(args.input)):
            p.error(f"Refusing to overwrite {dest}")
    try:
        r = VQMD().convert(
            args.input,
            args.max_tokens,
            encoding=args.encoding,
            focus=args.focus,
            checks=args.check,
            fps=args.fps,
            limit=args.limit,
            lang=args.lang,
            ocr=not args.no_ocr,
            people=args.people,
            model=args.model,
            whisper=args.whisper,
        )
        r.save(out)
        if args.markdown:
            r.export(args.markdown)
        if args.index:
            r.index(args.index)
    except ImportError as e:
        p.error(f"{e}. Install the docs, web or speech extra.")
    except Exception as e:  # noqa: BLE001
        p.error(str(e))
    print(f"{out} • {r.tokens} {r.unit} • {r.samples} samples • {r.omitted} omitted")
    for msg in r.warnings:
        print(msg, file=sys.stderr)
    if r.missing:
        print("Missing: " + ", ".join(r.missing), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
