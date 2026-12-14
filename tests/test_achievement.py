import csv
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"impact-claim-check/scripts"))
from achievement import CSV, audit


class Rates(unittest.TestCase):
    def setUp(self):
        with CSV.open(encoding="utf-8") as f:
            self.rows=list(csv.DictReader(f))

    def test_published(self):
        rows=audit(self.rows)
        self.assertEqual([r["verdict"] for r in rows],["일치"]*10)
        self.assertEqual(sorted(r["repeat"] for r in rows),[1]+[3]*3+[6]*6)

    def test_changed(self):
        for r in self.rows:
            self.assertEqual(audit([dict(r,reported="0")])[0]["verdict"],"불일치")
            for bad in ("0","-","NaN",""):
                self.assertEqual(audit([dict(r,target=bad)])[0]["verdict"],"유보")

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            audit(self.rows*2)
