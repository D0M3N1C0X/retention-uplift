"""
When not everyone offered the plan takes it up: what the pilot can still say, and what it must not.

Three readings of the same follow-up (data/takeup.csv), only one of them right:

- **Intention to treat** (offered against not offered): unbiased for the *offer*, the thing a company decides on, but
  diluted by everyone who declined.
- **Per protocol** (those who took it up against the control arm): the tempting one, and biased, because the people
  who take a plan up are not like the people who do not. Here they are more engaged and less often holding an offer,
  so they would have stayed more often anyway.
- **Effect on those who take it up** (complier average causal effect): the intention-to-treat effect divided by the
  take-up rate. Randomisation makes the offer a valid instrument; nobody in the control arm can get the plan, so
  there are no always-takers or defiers and the ratio is the effect on compliers (Angrist, Imbens and Rubin, 1996).

The truth (data/takeup_truth.csv) says which offered and non-offered people are compliers, so the evaluation can
check each estimate against the real effect on compliers.
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

from .simulate import DATA

Z = 1.959963984540054


def load(path: Path = DATA / "takeup.csv") -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["treated"], r["took_up"], r["left_12m"] = int(r["treated"]), int(r["took_up"]), int(r["left_12m"])
        r["exit_month"] = int(r["exit_month"]) if r["exit_month"] else None
    return rows


def _rate(ys: list[int]) -> float:
    return sum(ys) / len(ys)


def _diff(a: list[int], b: list[int]) -> dict:
    pa, pb = _rate(a), _rate(b)
    se = math.sqrt(pa * (1 - pa) / len(a) + pb * (1 - pb) / len(b))
    d = pa - pb
    return {"effect": d, "se": se, "ci": [d - Z * se, d + Z * se], "rate_a": pa, "rate_b": pb}


def wald(rows: list[dict]) -> dict:
    """Complier average causal effect with a delta-method standard error.

    CACE = ITT / take-up. With one-sided non-compliance the take-up rate in the control arm is zero, so its own
    variance enters only through the offered arm.
    """
    off = [r for r in rows if r["treated"]]
    ctl = [r for r in rows if not r["treated"]]
    itt = _diff([r["left_12m"] for r in off], [r["left_12m"] for r in ctl])
    pi = _rate([r["took_up"] for r in off])
    se_pi = math.sqrt(pi * (1 - pi) / len(off))
    cace = itt["effect"] / pi
    # Delta method: Var(a/b) ~ Var(a)/b^2 + a^2 Var(b)/b^4, plus the covariance of the outcome and take-up in the
    # offered arm, which share the same people.
    cov = (sum((r["left_12m"] - itt["rate_a"]) * (r["took_up"] - pi) for r in off) / (len(off) - 1)) / len(off)
    var = itt["se"] ** 2 / pi ** 2 + itt["effect"] ** 2 * se_pi ** 2 / pi ** 4 - 2 * itt["effect"] * cov / pi ** 3
    se = math.sqrt(var)
    return {"effect": cace, "se": se, "ci": [cace - Z * se, cace + Z * se], "takeup": pi, "takeup_se": se_pi}


def run(people_truth: list[dict], tau: list[float], rows: list[dict] | None = None) -> dict:
    """Every estimate the report quotes, with the truth beside it.

    ``people_truth`` is takeup_truth.csv in pilot order; ``tau`` the individual effects from truth.csv.
    """
    rows = load() if rows is None else rows
    off = [r for r in rows if r["treated"]]
    ctl = [r for r in rows if not r["treated"]]
    takers = [r for r in off if r["took_up"]]
    decliners = [r for r in off if not r["took_up"]]
    complier = [int(t["complier"]) for t in people_truth]

    itt = _diff([r["left_12m"] for r in off], [r["left_12m"] for r in ctl])
    per_protocol = _diff([r["left_12m"] for r in takers], [r["left_12m"] for r in ctl])
    as_treated = _diff([r["left_12m"] for r in takers], [r["left_12m"] for r in ctl + decliners])
    cace = wald(rows)
    true_cace = sum(e for e, c in zip(tau, complier, strict=True) if c) / sum(complier)
    true_itt = sum(e * c for e, c in zip(tau, complier, strict=True)) / len(tau)

    # Who takes it up: by engagement band, among those offered (what the HR team sees)
    bands = [("below 45", 0, 45), ("45-59", 45, 60), ("60-74", 60, 75), ("75 and over", 75, 101)]
    by_band = []
    eng = {r["employee_id"]: float(r["engagement_score"]) for r in _pilot_rows()}
    for label, lo, hi in bands:
        sel = [r for r in off if lo <= eng[r["employee_id"]] < hi]
        by_band.append({"band": label, "offered": len(sel), "takeup": _rate([r["took_up"] for r in sel])})
    return {
        "n": len(rows), "offered": len(off), "took_up": len(takers), "takeup": len(takers) / len(off),
        "itt": itt, "per_protocol": per_protocol, "as_treated": as_treated, "cace": cace,
        "true_cace": true_cace, "true_itt": true_itt,
        "true_complier_share": sum(complier) / len(complier),
        "decliners_rate": _rate([r["left_12m"] for r in decliners]),
        "takers_rate": _rate([r["left_12m"] for r in takers]),
        "control_rate": _rate([r["left_12m"] for r in ctl]),
        "takeup_by_engagement": by_band,
    }


def _pilot_rows() -> list[dict]:
    with open(DATA / "pilot.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))
