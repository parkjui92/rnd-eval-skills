import csv
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "impact-claim-check"
sys.path.insert(0, str(ROOT / "scripts"))
import compare


class ComparisonTest(unittest.TestCase):
    def test_frozen_pairs(self):
        with (ROOT / "examples/expected.csv").open(encoding="utf-8-sig") as f:
            labels = {r["id"]: r["판정"] for r in csv.DictReader(f)}
        seen = set()
        for split in ("development", "evaluation"):
            cases = compare.run(ROOT / "examples" / (split + ".csv"))
            self.assertEqual(len(cases), 15)
            for r in cases:
                with self.subTest(id=r["id"]):
                    self.assertEqual(r["판정"], labels[r["id"]])
                    seen.add(r["id"])
        self.assertEqual(len(seen), 30)

    def test_no_false_pass(self):
        row = compare.run(ROOT / "examples/development.csv")[0]
        for change in [{"근거값": "1,2원"}, {"요약값": "12명"}, {"요약대상": ""},
                       {"근거값": "1.2억원", "요약기준": "인과"}, {"근거기준": "계약"}]:
            self.assertNotEqual(compare.compare({**row, **change})[0], "일치")

    def test_invalid_input(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.csv"
            for text in ["", "id,id\n1,1", "id\nA\nA", "id,사업\nx"]:
                path.write_text(text, encoding="utf-8")
                with self.assertRaises(ValueError):
                    compare.run(path)
