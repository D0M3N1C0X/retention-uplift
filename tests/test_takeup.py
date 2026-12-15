"""Offline tests for the pilot as a real one records it: take-up, timing, and the fairness audit."""

from __future__ import annotations

import random
import tempfile
import unittest
from pathlib import Path

from retention_uplift import compliance, fairness, simulate, takeup, timing


class TestTakeupGenerator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.people = simulate.simulate()
        cls.f = takeup.follow(cls.people)

    def test_does_not_touch_the_pilot(self):
        again = simulate.simulate()
        self.assertEqual([p.left for p in again], [p.left for p in self.people])

    def test_committed_files_are_reproducible(self):
        with tempfile.TemporaryDirectory() as d:
            for name in takeup.write(self.people, Path(d)):
                committed = (simulate.DATA / name.name).read_text(encoding="utf-8")
                self.assertEqual(name.read_text(encoding="utf-8"), committed, name.name)

    def test_takeup_is_about_seventy_percent_and_falls_with_engagement(self):
        share = sum(x["complier"] for x in self.f) / len(self.f)
        self.assertGreater(share, 0.6)
        self.assertLess(share, 0.8)
        low = [x["p_takeup"] for p, x in zip(self.people, self.f, strict=True) if float(p.row["engagement_score"]) < 45]
        high = [x["p_takeup"] for p, x in zip(self.people, self.f, strict=True) if float(p.row["engagement_score"]) >= 75]
        self.assertLess(sum(low) / len(low), sum(high) / len(high))

    def test_decliners_resign_as_if_never_offered(self):
        for p, x in zip(self.people, self.f, strict=True):
            o = takeup.observe(p, x)
            if p.treated and not x["complier"]:
                self.assertEqual(o["left_12m"], p.left_without)
            if not p.treated:
                self.assertEqual(o["took_up"], 0)
                self.assertEqual(o["left_12m"], p.left_without)

    def test_exit_months_follow_the_potential_outcomes(self):
        for p, x in zip(self.people, self.f, strict=True):
            self.assertEqual(x["month_without"] is not None, bool(p.left_without))
            self.assertEqual(x["month_with"] is not None, bool(p.left_with))
            if p.left_without and p.left_with:
                self.assertGreaterEqual(x["month_with"], x["month_without"])   # the plan only delays
            for m in (x["month_without"], x["month_with"]):
                if m is not None:
                    self.assertTrue(1 <= m <= 12)


def _trial(n: int, p0: float, effect: float, takeup: float, seed: int = 3) -> list[dict]:
    """One-sided non-compliance with a known effect on compliers; never-takers resign at a higher rate."""
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        treated, complier = i % 2, rng.random() < takeup
        base = p0 if complier else p0 + 0.10
        p = base + effect if treated and complier else base
        rows.append({"treated": treated, "took_up": int(treated and complier), "left_12m": int(rng.random() < p),
                     "exit_month": None})
    return rows


class TestCompliance(unittest.TestCase):
    def test_wald_recovers_the_complier_effect(self):
        rows = _trial(200_000, 0.15, -0.06, 0.7)
        w = compliance.wald(rows)
        self.assertAlmostEqual(w["takeup"], 0.7, delta=0.01)
        self.assertAlmostEqual(w["effect"], -0.06, delta=3 * w["se"])

    def test_per_protocol_is_biased_when_takers_differ(self):
        rows = _trial(200_000, 0.15, -0.06, 0.7)
        off = [r for r in rows if r["treated"] and r["took_up"]]
        ctl = [r for r in rows if not r["treated"]]
        pp = sum(r["left_12m"] for r in off) / len(off) - sum(r["left_12m"] for r in ctl) / len(ctl)
        self.assertLess(pp, -0.08)   # true complier effect -0.06, plus the never-takers' 3 points left behind

    def test_wald_interval_has_its_coverage(self):
        hits = 0
        for seed in range(200):
            w = compliance.wald(_trial(2_000, 0.15, -0.06, 0.7, seed))
            hits += w["ci"][0] <= -0.06 <= w["ci"][1]
        self.assertGreater(hits, 180)   # 95% nominal: 190 expected, 180 is about three standard errors below


class TestTiming(unittest.TestCase):
    def test_survival_and_rmst(self):
        months = [None, None, 1, 6, 12]
        self.assertEqual(timing.survival(months)[0], 1.0)
        self.assertAlmostEqual(timing.survival(months)[1], 0.8)
        self.assertAlmostEqual(timing.survival(months)[12], 0.4)
        self.assertAlmostEqual(timing.rmst(months), (12 + 12 + 0.5 + 5.5 + 11.5) / 5)

    def test_no_exits_means_twelve_months(self):
        self.assertEqual(timing.rmst([None] * 10), 12)


class TestFairness(unittest.TestCase):
    def test_top_within_takes_the_same_share_of_every_group(self):
        scores = [float(i) for i in range(100)]
        groups = ["F" if i < 30 else "M" for i in range(100)]
        chosen = fairness.top_within(scores, groups, 0.2)
        self.assertEqual(sum(c for c, g in zip(chosen, groups, strict=True) if g == "F"), 6)
        self.assertEqual(sum(c for c, g in zip(chosen, groups, strict=True) if g == "M"), 14)
        self.assertTrue(all(chosen[i] for i in range(6)))     # the best-ranked within each group

    def test_audit_counts_persuadables_reached(self):
        rows = [{"gender": "F", "age": "25"}, {"gender": "F", "age": "50"}, {"gender": "M", "age": "35"}]
        a = fairness.audit([1, 0, 1], rows, ["persuadable", "persuadable", "sure_thing"], "gender")
        self.assertAlmostEqual(a["F"]["persuadables_reached"], 0.5)
        self.assertIsNone(a["M"]["persuadables_reached"])
        self.assertEqual(fairness.age_band(44.9), "30-44")


if __name__ == "__main__":
    unittest.main()
