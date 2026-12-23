import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from examples.benchmark import fixture
from vqmd import VQMD, Event, Result, parse
from vqmd.format import counter, pack
from vqmd.web import app


class Tests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.path = self.root / "input.png"
        Image.new("RGB", (180, 180), "red").save(self.path)
        self.rows = [
            Event(str(i), "text", s)
            for i, s in enumerate(["hello", "long " * 55, "नमस्ते", "timeout"])
        ]

    def test_budget(self):
        for unit in ("bytes", "cl100k_base"):
            for size in (40, 80, 150, 500):
                r = pack("document", self.rows, 4, [], size, encoding=unit)
                self.assertEqual(counter(unit)(r.text), r.tokens)
                self.assertLessEqual(r.tokens, size)
                self.assertEqual(len(parse(r.text)) + r.omitted, 4)

    def test_focus_and_repack(self):
        r = pack("document", self.rows, 4, [], encoding="bytes")
        self.assertEqual(
            parse(r.select(max_tokens=40, focus="timeout", encoding="bytes").text),
            self.rows[-1:],
        )

    def test_checks(self):
        r = pack(
            "document",
            self.rows,
            4,
            [],
            40,
            checks=["timeout", "absent"],
            encoding="bytes",
        )
        self.assertEqual(r.missing, ["absent"])
        self.assertIn("timeout", r.text)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            parse("not vqmd")
        with self.assertRaises(ValueError):
            pack("document", self.rows, 4, [], 1)
        with self.assertRaises(ValueError):
            VQMD().convert(self.path, fps=0)

    def test_unicode(self):
        row = Event("0", "ocr", 'नमस्ते "test"\n- 4 speech <|endoftext|>')
        self.assertEqual(parse(pack("image", [row], 1, []).text), [row])

    def test_image(self):
        r = VQMD().convert(self.path, ocr=False, people=True)
        self.assertIn("#ff0000 100%", r.text)
        r.export(self.root / "output.md")
        r.index(self.root / "index.json")
        self.assertTrue((self.root / "index.json").exists())
        self.assertEqual(Result.load(self.root / "index.json").select().text, r.text)

    def test_video(self):
        path = self.root / "v.mp4"
        fixture(path)
        r = VQMD().convert(path, ocr=False)
        self.assertEqual(r.samples, 12)
        self.assertEqual(
            [float(e.at) for e in r.events if e.kind == "track"], [0, 4, 8]
        )
        self.assertTrue(VQMD().convert(path, ocr=False, limit=2).warnings)

    def test_optional_caption(self):
        with patch("vqmd.core.caption", return_value="Red panel"):
            self.assertIn(
                "Red panel", VQMD().convert(self.path, ocr=False, model="test").text
            )

    def test_docx(self):
        from docx import Document

        doc = Document()
        doc.add_paragraph("Hello")
        doc.save(self.root / "file.docx")
        self.assertIn("Hello", VQMD().convert(self.root / "file.docx").text)

    def test_cli(self):
        cmd = [
            sys.executable,
            "-m",
            "vqmd",
            str(self.path),
            "--no-ocr",
            "--encoding",
            "bytes",
        ]
        subprocess.run(cmd, capture_output=True, check=True)
        self.assertTrue(self.path.with_suffix(".vqmd").is_file())
        self.assertNotEqual(
            subprocess.run(cmd, capture_output=True, check=False).returncode, 0
        )

    def test_web(self):
        client = TestClient(app)
        self.assertIn("VQMD", client.get("/").text)
        files = {"file": ("a.png", self.path.read_bytes())}
        res = client.post("/convert", files=files, data={"ocr": "false"})
        self.assertEqual(res.status_code, 200)
        self.assertIn("#ff0000", res.json()["text"])
        self.assertEqual(
            client.post("/convert", files={"file": ("a.exe", b"")}).status_code, 415
        )
        self.assertEqual(
            client.post(
                "/convert", files=files, headers={"origin": "https://example.org"}
            ).status_code,
            403,
        )
