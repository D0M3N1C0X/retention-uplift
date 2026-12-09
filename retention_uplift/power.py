"""
How big must a pilot be before a model can learn *who* to treat?

Repeats the whole exercise on many simulated pilots of several sizes. Each pilot draws its people with replacement
from the organisation (organisations like this one, of that size), simulates a fresh pilot with its own seed,
cross-fits every model and scores the rule "treat the 20% with the largest estimated benefit" against the truth.

The score is the share of the oracle's prevented resignations a rule achieves: 100% is a rule that knows every
person's true effect; the information ceiling is the best possible rule on what an HR file records.

Slow (minutes): the result is written to reports/power.json and read by the report, not recomputed in CI.
"""

from __future__ import annotations

import json
import random
import statistics
import sys
import time

from .evaluate import cross_fit, treat_top, true_exits
from .features import encode
from .learners import RiskModel, RiskTimesResponse, SegmentLearner, TLearner, UpliftForest, XLearner
from .simulate import ROOT, load_snapshot, observable_effect, simulate

OUT = ROOT / "reports" / "power.json"
SIZES = {1000: 30, 3443: 30, 10000: 12, 30000: 6}   # pilot size: number of simulated pilots, fixed in advance
SHARE = 0.20

MODELS = [
    ("Risk model", RiskModel, "risk"),
    ("T-learner", TLearner, "effect"),
    ("X-learner", XLearner, "effect"),
    ("Uplift forest", UpliftForest, "effect"),
    ("Pre-named segments", SegmentLearner, "effect"),
    ("Risk x segment response", RiskTimesResponse, "effect"),
]


def one_pilot(base: list[dict], n: int, seed: int, share: float = SHARE) -> dict[str, float]:
    rng = random.Random(10_000 + seed)
    rows = base if n == len(base) else [rng.choice(base) for _ in range(n)]
    people = simulate(rows, seed=seed)
    X = [encode(p.row) for p in people]
    t = [p.treated for p in people]
    y = [p.left for p in people]
    p0 = [p.p_without for p in people]
    p1 = [p.p_with for p in people]
    nobody = true_exits([0] * n, p0, p1)
    oracle = nobody - true_exits(treat_top([b - a for a, b in zip(p0, p1, strict=True)], share), p0, p1)
    out = {"Information ceiling": (nobody - true_exits(treat_top(observable_effect(people, draws=100), share),
                                                          p0, p1)) / oracle}
    for name, make, method in MODELS:
        scores = cross_fit(make, X, t, y, method=method)
        if method == "risk":
            scores = [-s for s in scores]   # highest risk first
        out[name] = (nobody - true_exits(treat_top(scores, share), p0, p1)) / oracle
    return out


def run(sizes: dict[int, int] = SIZES) -> dict:
    base = load_snapshot()
    result = {"share_treated": SHARE, "sizes": {}}
    for n, reps in sizes.items():
        started = time.time()
        pilots = [one_pilot(base, n, seed) for seed in range(reps)]
        summary = {}
        for name in pilots[0]:
            vals = [p[name] for p in pilots]
            summary[name] = {
                "mean": statistics.mean(vals),
                "sd": statistics.stdev(vals) if len(vals) > 1 else 0.0,
                "beats_risk": sum(p[name] > p["Risk model"] for p in pilots),
            }
        result["sizes"][str(n)] = {"pilots": reps, "models": summary}
        print(f"n={n}: {reps} pilots in {time.time() - started:.0f}s", file=sys.stderr)
    return result


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(run(), indent=2) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
