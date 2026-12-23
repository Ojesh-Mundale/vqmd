"""Build a local corpus. Never publish media, browser output or source text."""

import importlib
import json
import os
import pydoc
import re
import shutil
import sys
from importlib.metadata import distribution
from pathlib import Path

from playwright.sync_api import sync_playwright

PDF = [
    "abc",
    "argparse",
    "array",
    "ast",
    "asyncio",
    "base64",
    "binascii",
    "bisect",
    "calendar",
    "cmd",
    "codecs",
    "collections",
    "colorsys",
    "configparser",
    "contextlib",
    "copy",
    "csv",
    "dataclasses",
    "datetime",
    "decimal",
    "difflib",
    "dis",
    "email",
    "enum",
    "fnmatch",
    "fractions",
    "functools",
    "glob",
    "gzip",
    "html",
    "http",
    "inspect",
    "io",
    "itertools",
    "json",
    "keyword",
    "linecache",
    "locale",
    "logging",
    "math",
]
SHOTS = [
    "mimetypes",
    "multiprocessing",
    "numbers",
    "operator",
    "os",
    "pathlib",
    "pickle",
    "platform",
    "pprint",
    "queue",
    "random",
    "re",
    "selectors",
    "shelve",
    "shlex",
    "shutil",
    "signal",
    "socket",
    "sqlite3",
    "ssl",
    "statistics",
    "string",
    "struct",
    "subprocess",
    "sys",
    "tempfile",
    "textwrap",
    "threading",
    "time",
    "timeit",
    "tokenize",
    "traceback",
    "types",
    "typing",
    "unicodedata",
    "urllib",
    "uuid",
    "warnings",
    "weakref",
    "zipfile",
]
CLIPS = ["json", "pathlib", "datetime", "argparse", "csv", "logging", "random", "math"]


def render(tab, name):
    doc = pydoc.HTMLDoc().docmodule(importlib.import_module(name))
    # Remove local paths before capture. Keep the original documentation text.
    doc = re.sub(r'<td class="extra">.*?</td>', "", doc, flags=re.DOTALL)
    tab.set_content(
        """<!doctype html><meta charset=utf-8><style>
    body{margin:30px;font:18px/1.4 sans-serif;color:#15275a}
    .title{font-size:30px}table{max-width:100%;overflow-wrap:anywhere}
    .code{font-family:monospace;font-size:16px}a{color:#145b87}
    </style>"""
        + doc
    )
    return tab.evaluate("""() => {
    const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
    const r=document.createRange(),out=[];
    while(w.nextNode()){
      const n=w.currentNode;
      for (const m of n.data.matchAll(/[A-Za-z]{4,}/g)) {
        r.setStart(n,m.index); r.setEnd(n,m.index+m[0].length);
        const b=r.getBoundingClientRect();
        if(b.width && b.left>=0 && b.right<=innerWidth && b.top>=0 && b.bottom<=innerHeight) out.push(m[0]);
      }
      if(out.length>300) break;
    }
    return out.join(' ');
    }""")


def build(root):
    root.mkdir(parents=True, exist_ok=True)
    for group in ["pdf", "screen", "recording", "photo", "clip"]:
        (root / group).mkdir(exist_ok=True)
    for name in [
        "astronaut.png",
        "brick.png",
        "camera.png",
        "cell.png",
        "chelsea.png",
        "clock_motion.png",
        "coffee.png",
        "coins.png",
        "grass.png",
        "gravel.png",
        "hubble_deep_field.jpg",
        "moon.png",
        "motorcycle_left.png",
        "page.png",
        "rocket.jpg",
        "text.png",
    ]:
        shutil.copyfile(
            distribution("scikit-image").locate_file("skimage/data/" + name),
            root / "photo" / name,
        )
    for name in ["bikes.mp4", "bigbuckbunny.mp4", "carphone_pristine.mp4"]:
        shutil.copyfile(
            distribution("scikit-video").locate_file("skvideo/datasets/data/" + name),
            root / "clip" / name,
        )
    size = {"width": 960, "height": 640}
    refs = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
        print(browser.version, flush=True)
        tab = browser.new_page(viewport=size)
        for group, modules in [("pdf", PDF), ("screen", SHOTS)]:
            for name in modules:
                evidence = render(tab, name)
                key = f"{group}/{name}." + ("pdf" if group == "pdf" else "png")
                if group == "pdf":
                    tab.emulate_media(media="screen")
                    tab.pdf(
                        path=root / key, width="960px", height="640px", page_ranges="1"
                    )
                else:
                    tab.screenshot(path=root / key)
                refs[key] = evidence
            (root / "refs.json").write_text(json.dumps(refs))
            print(group, len(modules), flush=True)
        for i, name in enumerate(CLIPS):
            ctx = browser.new_context(
                viewport=size, record_video_dir=root / "temp", record_video_size=size
            )
            page = ctx.new_page()
            titles = []
            for offset in [0, 1, 2]:
                title = CLIPS[(i + offset) % len(CLIPS)]
                render(page, title)
                titles.append(title)
                page.wait_for_timeout(2250)
            video = page.video
            ctx.close()
            key = f"recording/{name}.webm"
            video.save_as(root / key)
            video.delete()
            refs[key] = " ".join(titles)
            (root / "refs.json").write_text(json.dumps(refs))
            print(key, flush=True)
        browser.close()


if __name__ == "__main__":
    build(Path(sys.argv[1]))
