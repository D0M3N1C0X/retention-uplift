"""The public API promised in docs/api.md: names, sign convention, a toy pilot end to end."""

from __future__ import annotations

import random
import unittest

import retention_uplift as ru


def toy(n: int = 1200, seed: int = 3):
    """Segment-shaped toy: the plan works only for the disengaged (engagement below 50)."""
    rng = random.Random(seed)
    X, t, y = [], [], []
    for _ in range(n):
        engagement = rng.uniform(20, 95)
        row = [rng.uniform(0.8, 1.15), engagement, rng.uniform(3, 120), rng.uniform(0, 48)]
        ti = int(rng.random() < 0.5)
        p = 0.22 if engagement < 50 else 0.08
        if ti and engagement < 50:
            p = 0.10
        X.append(row)
        t.append(ti)
        y.append(int(rng.random() < p))
    return X, t, y


class TestPublicApi(unittest.TestCase):
    def test_promised_names_exist(self):
        for name in ru.__all__:
            self.assertTrue(hasattr(ru, name), name)

    def test_average_effect_is_negative_when_the_plan_works(self):
        _, t, y = toy()
        effect, se, lo, hi = ru.diff_ci(t, y)
        self.assertLess(effect, 0)
        self.assertLess(lo, effect)
        self.assertLess(effect, hi)

    def test_recommended_rule_beats_treating_nobody(self):
        X, t, y = toy()
        scores = ru.cross_fit(ru.RiskTimesResponse, X, t, y)
        policy = ru.treat_top(scores, 0.20)
        prevented, _se = ru.ipw_prevented(policy, t, y)
        self.assertGreater(prevented, 0)

    def test_generic_learners_fit_and_score(self):
        X, t, y = toy(n=400)
        for make in (ru.TLearner, ru.XLearner, ru.SegmentLearner):
            scores = make().fit(X, t, y).effect(X)
            self.assertEqual(len(scores), len(X))
        risk = ru.RiskModel().fit(X, t, y).risk(X)
        self.assertTrue(all(0.0 <= p <= 1.0 for p in risk))

    def test_break_even_arithmetic(self):
        self.assertAlmostEqual(ru.break_even_effect(42000), 600 / (0.21 * 42000))


if __name__ == "__main__":
    unittest.main()
