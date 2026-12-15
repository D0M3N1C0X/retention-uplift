"""
Every number the report quotes about the pilot, computed in one place and written to reports/results.json.

Reads pilot.csv for everything a real HR team could compute, and truth.csv only for the columns marked "true".
"""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

from . import compliance, economics, fairness, timing
from .evaluate import cross_fit, ipw_exits, ipw_prevented, qini, qini_coefficient, spearman, treat_top, true_exits
from .features import load_pilot, matrix
from .learners import RiskModel, RiskTimesResponse, SegmentLearner, TLearner, UpliftForest, XLearner
from .simulate import DATA, OFFER_IN_HAND, ROOT, simulate

OUT = ROOT / "reports" / "results.json"
SHARES = [0.1, 0.2, 0.3, 0.4, 0.5]
HEADLINE_SHARE = 0.2

MODELS = [
    ("Risk model", RiskModel, "risk"),
    ("T-learner", TLearner, "effect"),
    ("X-learner", XLearner, "effect"),
    ("Uplift forest", UpliftForest, "effect"),
    ("Pre-named segments", SegmentLearner, "effect"),
    ("Risk x segment response", RiskTimesResponse, "effect"),
]


def diff_ci(t: list[int], y: list[int]) -> tuple[float, float, float, float]:
    """Treated minus control resignation rate, its standard error and a 95% interval."""
    yt = [yi for yi, ti in zip(y, t, strict=True) if ti]
    yc = [yi for yi, ti in zip(y, t, strict=True) if not ti]
    a, b = sum(yt) / len(yt), sum(yc) / len(yc)
    se = math.sqrt(a * (1 - a) / len(yt) + b * (1 - b) / len(yc))
    d = a - b
    return d, se, d - 1.96 * se, d + 1.96 * se


def load_truth(rows: list[dict]) -> list[dict]:
    with open(DATA / "truth.csv", newline="", encoding="utf-8") as f:
        truth = {r["employee_id"]: r for r in csv.DictReader(f)}
    return [truth[r["employee_id"]] for r in rows]


def run(pilot: Path = DATA / "pilot.csv") -> dict:
    rows = load_pilot(pilot)
    X, t, y = matrix(rows)
    truth = load_truth(rows)
    p0 = [float(r["p_without"]) for r in truth]
    p1 = [float(r["p_with"]) for r in truth]
    tau = [float(r["effect"]) for r in truth]
    salary = [float(r["base_salary_eur"]) for r in rows]
    n = len(rows)

    d, se, lo, hi = diff_ci(t, y)
    out: dict = {
        "n": n, "treated": sum(t), "resigned": sum(y),
        "rate_treated": sum(yi for yi, ti in zip(y, t, strict=True) if ti) / sum(t),
        "rate_control": sum(yi for yi, ti in zip(y, t, strict=True) if not ti) / (n - sum(t)),
        "effect_estimate": d, "effect_se": se, "effect_ci": [lo, hi],
        "true_rate_without": sum(p0) / n, "true_rate_with": sum(p1) / n, "true_effect": sum(tau) / n,
    }

    # Who is who, in truth
    segs: dict[str, int] = {}
    for r in truth:
        segs[r["segment"]] = segs.get(r["segment"], 0) + 1
    out["segments_true"] = segs
    mech: dict[str, dict] = {}
    for r, a, e in zip(truth, p0, tau, strict=True):
        m = mech.setdefault(r["mechanism"], {"n": 0, "risk": 0.0, "effect": 0.0})
        m["n"] += 1
        m["risk"] += a
        m["effect"] += e
    for m in mech.values():
        m["risk"] /= m["n"]
        m["effect"] /= m["n"]
    out["mechanisms_true"] = mech

    # Pre-named segments: the pilot's effect in each, with an interval
    cells: dict[str, tuple[list[int], list[int]]] = {}
    labels = {0: "engagement < 50", 1: "engagement 50-74", 2: "engagement 75+"}
    for r, row, ti, yi in zip(X, rows, t, y, strict=True):
        stuck, under, band = SegmentLearner.segment(r)
        key = (f"{'> 2 years' if stuck else '<= 2 years'} since promotion, "
               f"{'below' if under else 'at or above'} 0.90 of band, {labels[band]}")
        c = cells.setdefault(key, ([], []))
        c[0].append(ti)
        c[1].append(yi)
        _ = row
    seg_rows = []
    for key, (tt, yy) in sorted(cells.items()):
        if sum(tt) < 10 or len(tt) - sum(tt) < 10:
            continue
        sd, sse, slo, shi = diff_ci(tt, yy)
        ids = [i for i, r in enumerate(X) if _seg_key(r, labels) == key]
        seg_rows.append({"segment": key, "n": len(tt), "rate_control": sum(yi for yi, ti in zip(yy, tt, strict=True) if not ti) / (len(tt) - sum(tt)),
                         "effect": sd, "ci": [slo, shi],
                         "true_effect": sum(tau[i] for i in ids) / len(ids)})
    out["named_segments"] = seg_rows

    # Models: out-of-fold scores, then policies
    scores: dict[str, list[float]] = {}
    for name, make, method in MODELS:
        s = cross_fit(make, X, t, y, method=method)
        scores[name] = [-v for v in s] if method == "risk" else s
    risk_scores = [-v for v in scores["Risk model"]]
    out["risk_vs_true_risk_spearman"] = spearman(risk_scores, p0)
    scores["Oracle (truth)"] = tau

    nobody_true = true_exits([0] * n, p0, p1)
    oracle_20 = nobody_true - true_exits(treat_top(tau, HEADLINE_SHARE), p0, p1)
    model_rows = []
    for name, s in scores.items():
        row = {"model": name, "spearman_true_effect": spearman(s, tau),
               "qini": qini_coefficient(qini(s, t, y)), "qini_curve": qini(s, t, y), "by_share": []}
        for share in SHARES:
            pol = treat_top(s, share)
            est, est_se = ipw_prevented(pol, t, y)
            true_prev = nobody_true - true_exits(pol, p0, p1)
            row["by_share"].append({
                "share": share, "prevented_estimate": est, "prevented_se": est_se, "prevented_true": true_prev,
                "net_value_true": economics.net_value(pol, tau, salary),
                "net_value_estimate": economics.ipw_net_value(pol, t, y, salary),
            })
        pol = treat_top(s, HEADLINE_SHARE)
        row["share_of_oracle_20"] = (nobody_true - true_exits(pol, p0, p1)) / oracle_20
        treated_truth = [r for r, p in zip(truth, pol, strict=True) if p]
        row["top20_segments_true"] = {k: sum(1 for r in treated_truth if r["segment"] == k) for k in segs}
        row["top20_women_share"] = sum(1 for r, p in zip(rows, pol, strict=True) if p and r["gender"] == "F") / sum(pol)
        row["top20_by_country"] = {c: sum(1 for r, p in zip(rows, pol, strict=True) if p and r["country"] == c) / sum(pol)
                                   for c in ("IT", "PL", "DE", "ES")}
        model_rows.append(row)
    out["models"] = model_rows
    out["population_women_share"] = sum(1 for r in rows if r["gender"] == "F") / n
    out["drivers_by_gender"] = {g: {
        "below_092": sum(1 for r in rows if r["gender"] == g and float(r["compa_ratio"]) < 0.92) / sum(1 for r in rows if r["gender"] == g),
        "customer_service": sum(1 for r in rows if r["gender"] == g and r["department"] == "Customer Service") / sum(1 for r in rows if r["gender"] == g),
    } for g in ("F", "M")}
    out["population_by_country"] = {c: sum(1 for r in rows if r["country"] == c) / n for c in ("IT", "PL", "DE", "ES")}

    # Economics: treat everyone, nobody, and the best rule at each share; break-even at the median salary
    med = sorted(salary)[n // 2]
    out["economics"] = {
        "replacement_share": economics.REPLACEMENT_SHARE, "plan_cost": economics.PLAN_COST,
        "median_salary": med, "break_even_effect_at_median": economics.break_even_effect(med),
        "treat_all_true": economics.net_value([1] * n, tau, salary),
        "treat_all_estimate": economics.ipw_net_value([1] * n, t, y, salary),
        "grid": [],
    }
    best = scores["Risk x segment response"]
    for share_r in (0.1, 0.21, 0.4):
        for cost in (300.0, 600.0, 1200.0):
            pol = treat_top(best, HEADLINE_SHARE)
            out["economics"]["grid"].append({"replacement_share": share_r, "plan_cost": cost,
                                             "net_true": economics.net_value(pol, tau, salary, share_r, cost),
                                             "net_all_true": economics.net_value([1] * n, tau, salary, share_r, cost)})
    out["ipw_check"] = {"treat_none": ipw_exits([0] * n, t, y), "treat_all": ipw_exits([1] * n, t, y)}

    # The pilot as a real one records it: take-up that depends on who people are, and the month of each exit
    tu = compliance.load()
    tu_truth = load_takeup_truth(rows)
    out["compliance"] = compliance.run(tu_truth, tau, tu)
    out["timing"] = timing.run(tu)
    out["timing"]["true_months_per_1000"] = 1000 * timing.true_months(tu_truth, [int(x["complier"]) for x in tu_truth])
    people = simulate()
    early = [p for p, f in zip(people, tu_truth, strict=True)
             if not p.treated and f["month_without"] and int(f["month_without"]) <= 3]
    out["timing"]["true_early_offer_in_hand"] = sum(p.outside > OFFER_IN_HAND for p in early) / len(early)
    out["fairness"] = fairness.run(scores, rows, truth, p0, p1, HEADLINE_SHARE, treat_top)
    return out


def load_takeup_truth(rows: list[dict]) -> list[dict]:
    with open(DATA / "takeup_truth.csv", newline="", encoding="utf-8") as f:
        truth = {r["employee_id"]: r for r in csv.DictReader(f)}
    return [truth[r["employee_id"]] for r in rows]


def _seg_key(r: list[float], labels: dict[int, str]) -> str:
    stuck, under, band = SegmentLearner.segment(r)
    return (f"{'> 2 years' if stuck else '<= 2 years'} since promotion, "
            f"{'below' if under else 'at or above'} 0.90 of band, {labels[band]}")


def tidy(x):
    """Round floats to ten significant digits, so the file is the same on every Python version.

    Python 3.12 made sum() of floats compensated, which changes the last digits against 3.10 and 3.11.
    """
    if isinstance(x, float):
        return float(f"{x:.10g}")
    if isinstance(x, dict):
        return {k: tidy(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [tidy(v) for v in x]
    return x


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(tidy(run()), indent=2) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
