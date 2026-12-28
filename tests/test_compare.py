"""The six methods on one pilot: arithmetic, the paired comparison, the checks on the groups, the committed study."""

from __future__ import annotations

import json
import random
import unittest

from retention_uplift import choosing, compare, tool_reference
from retention_uplift.evaluate import ipw_prevented, treat_top
from retention_uplift.learners import RiskTimesResponse, SegmentLearner


def pilot(n: int = 4000, seed: int = 5):
    """People who resign most are lost causes; the plan works only on the calmer half."""
    rng = random.Random(seed)
    X, t, y = [], [], []
    for _ in range(n):
        persuadable, other, ti = rng.random() < 0.5, rng.gauss(0, 1), rng.random() < 0.5
        p = (0.05 if ti else 0.30) if persuadable else 0.45
        X.append([float(persuadable), other])
        t.append(int(ti))
        y.append(int(rng.random() < p))
    return X, t, y


class TestCompare(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.X, cls.t, cls.y = pilot()
        cls.segments = [x[0] for x in cls.X]
        cls.scores = compare.score_methods(cls.X, cls.segments, cls.t, cls.y)
        cls.result = compare.compare_methods(cls.X, cls.segments, cls.t, cls.y, scores=cls.scores)

    def test_folds_spread_each_arm_evenly(self):
        f = compare.ordered_folds(self.t)
        for arm in (0, 1):
            sizes = [sum(1 for a, b in zip(f, self.t, strict=True) if a == k and b == arm) for k in range(5)]
            self.assertLessEqual(max(sizes) - min(sizes), 1)

    def test_prevented_is_the_ipw_estimate(self):
        policy = treat_top(self.scores["forest"], 0.3)
        m, se = ipw_prevented(policy, self.t, self.y)
        row = self.result["forest"]["shares"][2]
        self.assertAlmostEqual(row["prevented"], m, places=12)
        self.assertAlmostEqual(row["se"], se, places=12)

    def test_effect_methods_beat_risk_when_the_riskiest_are_lost_causes(self):
        for m in ("t", "x", "forest", "segments", "rule"):
            row = self.result[m]["shares"][3]
            self.assertGreater(row["gain"], 0, m)
            self.assertLess(row["p_holm"], 0.001, m)
            self.assertGreater(self.result[m]["qini"], self.result["risk"]["qini"], m)

    def test_offering_it_to_everyone_leaves_nothing_to_choose(self):
        last = [self.result[m]["shares"][-1] for m in compare.METHODS]
        self.assertEqual({r["prevented"] for r in last}, {last[0]["prevented"]})
        self.assertTrue(all(r["p_holm"] == 1.0 for r in last))

    def test_balance_notices_an_offer_that_was_not_random(self):
        fair = compare.balance([[x[1] for x in self.X]], self.t)[0]
        self.assertGreater(fair["p_holm"], 0.01)
        tilted = compare.balance([[x[1] for x in self.X]], [int(x[1] > 0.5) for x in self.X])[0]
        self.assertLess(tilted["p_holm"], 1e-6)

    def test_profile_describes_the_chosen(self):
        row = compare.profile([self.segments], treat_top(self.scores["segments"], 0.2))[0]
        self.assertEqual(row["chosen"], 1.0)
        self.assertGreater(row["gap"], 0.9)

    def test_segments_can_be_your_own(self):
        for make in (SegmentLearner, RiskTimesResponse):
            effect = make(segment=lambda row: row[0]).fit(self.X, self.t, self.y).effect([[1.0, 0.0], [0.0, 0.0]])
            self.assertLess(effect[0], effect[1])


class TestChoosing(unittest.TestCase):
    def test_the_winner_promises_more_than_it_delivers(self):
        for size, c in json.loads(choosing.OUT.read_text(encoding="utf-8"))["sizes"].items():
            self.assertEqual(c["pilots"], choosing.SIZES[int(size)])
            self.assertGreater(c["kept_promised"], c["kept_delivered"])
            self.assertEqual(sum(m["kept"] for m in c["methods"].values()), c["pilots"])

    def test_the_page_quotes_the_committed_simulations(self):
        self.assertEqual(json.loads(tool_reference.EVIDENCE.read_text(encoding="utf-8")), tool_reference.evidence())


if __name__ == "__main__":
    unittest.main()
