import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from vqmd.compare import compare, evidence
from vqmd.web import app


class ComparisonTests(unittest.TestCase):
    def test_full(self):
        with tempfile.TemporaryDirectory() as d:
            doc = Path(d) / "sample.txt"
            doc.write_text("deploy successful")
            rows = compare(doc, encoding="bytes", include_microsoft=False)
            self.assertEqual([evidence(r) for r in rows], ["deploy successful"] * 2)
            self.assertTrue(rows[0]["tokens"] > rows[1]["tokens"])

    @patch("vqmd.compare.microsoft")
    def test_empty_is_not_zero(self, md):
        md.return_value.convert.return_value.text_content = " "
        client = TestClient(app)
        response = client.post(
            "/convert",
            files={"file": ("data.txt", b"hello world")},
            data={"comparison": "true", "budget": 32},
        )
        rows = response.json()["results"]
        self.assertEqual(rows[2]["status"], "empty")
        self.assertIsNone(rows[2]["tokens"])
        self.assertGreater(rows[0]["tokens"], 32)

    @patch("vqmd.compare.microsoft", side_effect=ModuleNotFoundError)
    def test_missing_backend(self, _):
        response = TestClient(app).post(
            "/convert",
            files={"file": ("data.txt", b"hello world")},
            data={"comparison": "true"},
        )
        self.assertEqual(response.json()["results"][2]["status"], "ModuleNotFoundError")

    def test_published_results(self):
        rows = TestClient(app).get("/benchmarks").json()
        self.assertEqual(len(rows), 332)
        self.assertEqual(len({r["file"] for r in rows}), 107)
        self.assertEqual(len({(r["file"], r["method"]) for r in rows}), len(rows))
        for row in rows:
            self.assertEqual(bool(row["tokens"]), row["status"] == "ok")

        def total(method):
            return sum(
                int(r["tokens"])
                for r in rows
                if r["file"].startswith("recording/") and r["method"] == method
            )

        self.assertEqual((total("VQMD"), total("Plain Markdown")), (4092, 11088))
