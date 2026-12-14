import runpy
import unittest
from pathlib import Path

worksheet = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                       "impact-claim-check/scripts/review_effect.py"))["worksheet"]


class TestEffect(unittest.TestCase):
    def setUp(self):
        self.r = dict(schema="policy-did/evaluation@1",gate_status="FAIL",state="blocked",
                      method="cs",outcome="y",log_outcome=False,comparison="never_treated",
                      reasons=[dict(id="G3",severity="FAIL")],estimate=None,
                      design_sha="a"*16,data_sha="b"*16,causal_claim="hold")

    def test_block(self):
        self.assertEqual(worksheet(self.r)["인과 표현"],"보류")
        with self.assertRaises(ValueError):
            worksheet(dict(self.r,estimate={"att":0}))

    def test_review(self):
        self.r.update(gate_status="WARN",state="estimated",reasons=[dict(id="G5",severity="WARN")],
                      estimate=dict(att=1,se=0.2),causal_claim="review_with_limits")
        self.assertEqual(worksheet(self.r)["인과 표현"],"연구자 검토 필요")
        for edit in (dict(reasons=[]),dict(causal_claim="approved"),dict(estimate=dict(att=1,se=-1))):
            with self.assertRaises(ValueError):
                worksheet(dict(self.r,**edit))
