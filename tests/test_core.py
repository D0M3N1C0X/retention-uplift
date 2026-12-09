"""Offline tests: the generator, the learners on problems with a known answer, the evaluation arithmetic."""

from __future__ import annotations

import csv
import io
import random
import unittest

from retention_uplift import economics, evaluate, features, learners, simulate


def toy(n: int = 3000, seed: int = 1):
    """Two features; the treatment cuts resignations from 30% to 10% only when the first is positive."""
    rng = random.Random(seed)
    X, t, y, tau = [], [], [], []
    for _ in range(n):
        a, b = rng.gauss(0, 1), rng.gauss(0, 1)
        ti = rng.random() < 0.5
        p0 = 0.30
        p1 = 0.10 if a > 0 else 0.30
        X.append([a, b])
        t.append(int(ti))
        y.append(int(rng.random() < (p1 if ti else p0)))
        tau.append(p1 - p0)
    return X, t, y, tau


class TestGenerator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.people = simulate.simulate()

    def test_base_rate_matches_the_organisation(self):
        mean = sum(p.p_without for p in self.people) / len(self.people)
        self.assertAlmostEqual(mean, simulate.TARGET_BASE_RATE, places=3)

    def test_plan_reduces_resignations_on_average(self):
        ate = sum(p.effect for p in self.people) / len(self.people)
        self.assertLess(ate, -0.01)

    def test_deterministic(self):
        again = simulate.simulate()
        self.assertEqual([p.left for p in again], [p.left for p in self.people])
        self.assertEqual([p.treated for p in again], [p.treated for p in self.people])

    def test_roughly_half_treated_in_every_department(self):
        by: dict[str, list[int]] = {}
        for p in self.people:
            by.setdefault(p.row["department"], []).append(p.treated)
        for flags in by.values():
            self.assertLessEqual(abs(sum(flags) - len(flags) / 2), 1)

    def test_no_effect_when_scaled_to_zero(self):
        null = simulate.simulate(effect_scale=0.0)
        self.assertTrue(all(abs(p.effect) < 1e-12 for p in null))
        self.assertTrue(all(p.segment in ("sure_thing", "lost_cause") for p in null))

    def test_segments_follow_potential_outcomes(self):
        for p in self.people[:500]:
            if p.segment == "persuadable":
                self.assertEqual((p.left_without, p.left_with), (1, 0))
            if p.segment == "sleeping_dog":
                self.assertEqual((p.left_without, p.left_with), (0, 1))

    def test_lost_causes_get_no_effect(self):
        gone = [p for p in self.people if float(p.row["engagement_score"]) < simulate.LOST_CAUSE_ENGAGEMENT]
        self.assertTrue(gone)
        self.assertTrue(all(abs(p.effect) < 1e-12 for p in gone))

    def test_pilot_file_hides_the_truth(self):
        self.assertFalse(set(simulate.PILOT_COLUMNS) & {"p_without", "p_with", "effect", "segment", "mechanism"})

    def test_committed_data_is_reproducible(self):
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(simulate.PILOT_COLUMNS)
        for p in self.people:
            w.writerow([p.row[c] for c in simulate.PILOT_COLUMNS[:-2]] + [p.treated, p.left])
        with open(simulate.DATA / "pilot.csv", encoding="utf-8") as f:
            self.assertEqual(f.read(), buf.getvalue())


class TestLinearAlgebra(unittest.TestCase):
    def test_solve(self):
        x = learners.solve([[2.0, 1.0], [1.0, 3.0]], [3.0, 5.0])
        self.assertAlmostEqual(x[0], 0.8)
        self.assertAlmostEqual(x[1], 1.4)

    def test_logit_recovers_a_slope(self):
        rng = random.Random(3)
        X = [[rng.gauss(0, 1)] for _ in range(4000)]
        y = [int(rng.random() < learners.sigmoid(-1 + 1.5 * r[0])) for r in X]
        m = learners.Logit(l2=0.0).fit(X, y)
        slope = m.beta[1] / m.std.sd[0]
        self.assertAlmostEqual(slope, 1.5, delta=0.15)


class TestLearners(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.X, cls.t, cls.y, cls.tau = toy()

    def _check(self, model):
        est = model.fit(self.X, self.t, self.y).effect(self.X)
        pos = [e for e, r in zip(est, self.X, strict=True) if r[0] > 0]
        neg = [e for e, r in zip(est, self.X, strict=True) if r[0] <= 0]
        self.assertLess(sum(pos) / len(pos), sum(neg) / len(neg) - 0.08)
        self.assertGreater(evaluate.spearman(est, self.tau), 0.5)

    def test_t_learner(self):
        self._check(learners.TLearner())

    def test_x_learner(self):
        self._check(learners.XLearner())

    def test_uplift_forest(self):
        self._check(learners.UpliftForest(n_trees=30))

    def test_risk_model_ignores_the_treated(self):
        m = learners.RiskModel().fit(self.X, self.t, self.y)
        risk = m.risk(self.X)
        self.assertAlmostEqual(sum(risk) / len(risk), 0.30, delta=0.03)

    def test_segment_learner_names_round_cut_offs(self):
        row = [0.85, 80, 60, 36] + [0] * 14
        self.assertEqual(learners.SegmentLearner.segment(row), (True, True, 2))


class TestEvaluation(unittest.TestCase):
    def test_folds_are_balanced_by_arm(self):
        t = [i % 2 for i in range(100)]
        f = evaluate.folds(t, 5)
        for k in range(5):
            self.assertEqual(sum(1 for fi, ti in zip(f, t, strict=True) if fi == k and ti), 10)

    def test_ipw_treat_all_and_none_are_arm_rates(self):
        t = [1, 1, 0, 0]
        y = [1, 0, 1, 1]
        self.assertAlmostEqual(evaluate.ipw_exits([1] * 4, t, y), 0.5)
        self.assertAlmostEqual(evaluate.ipw_exits([0] * 4, t, y), 1.0)

    def test_ipw_matches_truth_on_average(self):
        X, t, y, tau = toy(20000, seed=5)
        policy = [int(r[0] > 0) for r in X]
        m, se = evaluate.ipw_prevented(policy, t, y)
        self.assertAlmostEqual(m, 0.10, delta=3 * se)   # half the people, 20 points each

    def test_treat_top_counts(self):
        self.assertEqual(evaluate.treat_top([3, 1, 2, 0], 0.5), [0, 1, 0, 1])

    def test_qini_better_with_good_scores(self):
        X, t, y, tau = toy(6000, seed=8)
        good = evaluate.qini_coefficient(evaluate.qini(tau, t, y))
        rng = random.Random(0)
        bad = evaluate.qini_coefficient(evaluate.qini([rng.random() for _ in t], t, y))
        self.assertGreater(good, bad)
        self.assertGreater(good, 0)

    def test_spearman(self):
        self.assertAlmostEqual(evaluate.spearman([1, 2, 3], [10, 20, 30]), 1.0)
        self.assertAlmostEqual(evaluate.spearman([1, 2, 3], [3, 2, 1]), -1.0)


class TestEconomics(unittest.TestCase):
    def test_break_even(self):
        self.assertAlmostEqual(economics.break_even_effect(30000, 0.2, 600), 0.1)

    def test_net_value(self):
        self.assertAlmostEqual(economics.net_value([1, 0], [-0.2, -0.5], [30000, 30000], 0.2, 600), 600)


class TestFeatures(unittest.TestCase):
    def test_encoding_width(self):
        row = {"compa_ratio": "0.9", "engagement_score": "60", "tenure_months": "12", "months_since_promotion": "12",
               "performance_rating": "3", "age": "30", "job_level": "L2", "country": "PL",
               "department": "Sales", "work_model": "Remote", "contract_type": "Permanent"}
        self.assertEqual(len(features.encode(row)), len(features.feature_names()))


if __name__ == "__main__":
    unittest.main()


class TestPublicTrial(unittest.TestCase):
    def test_holm(self):
        from retention_uplift.public_trial import holm
        self.assertEqual([round(x, 3) for x in holm([0.026, 0.017, 0.062])], [0.052, 0.051, 0.062])

    def test_published_overall_effect(self):
        from retention_uplift.public_trial import summary
        s = summary()
        self.assertAlmostEqual(s["relative_reduction"], 1 / 3, places=3)
        self.assertAlmostEqual(s["two_sided_p_from_ci"], 0.043, delta=0.002)
