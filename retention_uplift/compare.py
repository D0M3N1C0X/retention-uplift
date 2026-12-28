"""
Six ways to choose who gets the offer, compared on the same pilot.

What a team can compute from its own data, with no truth to lean on: every method scores everyone out of fold, treats
the same share of people, and is judged by the same inverse probability weighting. The browser page runs this module's
twin (web/methods.js); tests/js/check_engine.mjs holds the two together.

Two habits keep the comparison honest:

- **The yardstick is the risk score**, what a team would use without a pilot. Each other method is compared with it on
  the same people, so the noise the two share cancels, and the five p-values are Holm-adjusted.
- **The method is named before looking.** The best of six on one pilot is partly the luckiest of six:
  ``choosing.py`` measures by how much.
"""

from __future__ import annotations

import math
from collections.abc import Hashable

from .evaluate import qini, qini_coefficient, treat_top
from .learners import RiskModel, TLearner, UpliftForest, XLearner, segment_responses
from .public_trial import holm

METHODS = {
    "risk": "Highest risk first",
    "t": "T-learner",
    "x": "X-learner",
    "forest": "Uplift forest",
    "segments": "Pre-named segments",
    "rule": "Risk x segment response",
}
SHARES = [round(0.1 * i, 1) for i in range(1, 11)]
FOLDS = 5


def ordered_folds(t: list[int], k: int = FOLDS) -> list[int]:
    """Within each arm, in file order, the i-th person goes to fold i mod k: no random draw to reproduce."""
    seen = [0, 0]
    out = []
    for ti in t:
        out.append(seen[ti] % k)
        seen[ti] += 1
    return out


def score_methods(X: list[list[float]], segments: list[Hashable], t: list[int], y: list[int],
                  k: int = FOLDS) -> dict[str, list[float]]:
    """Out-of-fold scores of the six methods, lowest first: whoever comes first is offered the plan first."""
    fold = ordered_folds(t, k)
    out = {m: [0.0] * len(X) for m in METHODS}
    for f in range(k):
        train = [i for i, fi in enumerate(fold) if fi != f]
        test = [i for i, fi in enumerate(fold) if fi == f]
        Xs, ts, ys = [X[i] for i in train], [t[i] for i in train], [y[i] for i in train]
        Xo = [X[i] for i in test]
        risk = RiskModel().fit(Xs, ts, ys).risk(Xo)
        seg = segment_responses([segments[i] for i in train], ts, ys)
        change = [seg["effect"].get(segments[i], seg["effect_default"]) for i in test]
        relative = [seg["relative"].get(segments[i], seg["relative_default"]) for i in test]
        scores = {
            "risk": [-p for p in risk],
            "t": TLearner().fit(Xs, ts, ys).effect(Xo),
            "x": XLearner().fit(Xs, ts, ys).effect(Xo),
            "forest": UpliftForest().fit(Xs, ts, ys).effect(Xo),
            "segments": change,
            "rule": [p * r for p, r in zip(risk, relative, strict=True)],
        }
        for m, values in scores.items():
            for i, v in zip(test, values, strict=True):
                out[m][i] = v
    return out


def contributions(policy: list[int], t: list[int], y: list[int]) -> list[float]:
    """Each person's part in the resignations a policy prevents, against offering the plan to nobody.

    People the policy leaves out count zero; the mean over everyone is ``evaluate.ipw_prevented``.
    """
    e = sum(t) / len(t)
    return [0.0 if not pi else (-yi / e if ti else yi / (1 - e)) for pi, ti, yi in zip(policy, t, y, strict=True)]


def mean_se(values: list[float]) -> tuple[float, float]:
    n = len(values)
    m = sum(values) / n
    return m, math.sqrt(sum((v - m) ** 2 for v in values) / (n - 1) / n)


def compare_methods(X: list[list[float]], segments: list[Hashable], t: list[int], y: list[int],
                    salary: list[float] | None = None, shares: list[float] = SHARES,
                    scores: dict[str, list[float]] | None = None) -> dict[str, dict]:
    """The six methods on one randomised pilot.

    For each method: its Qini coefficient and, for each share of people offered, the resignations prevented per head
    (``prevented``, ``se``), the difference from offering it to the people at highest risk (``gain``, ``gain_se``,
    ``p`` and ``p_holm`` over the five comparisons at that share), and the annual pay of the resignations prevented
    (``pay``, ``pay_se``, summed over the pilot): times the cost of a resignation, minus the offers, it is the net value.
    """
    scores = scores or score_methods(X, segments, t, y)
    pay = salary or [0.0] * len(t)
    n = len(t)
    out: dict[str, dict] = {m: {"qini": qini_coefficient(qini(s, t, y)), "shares": []} for m, s in scores.items()}
    for share in shares:
        parts = {m: contributions(treat_top(s, share), t, y) for m, s in scores.items()}
        rows = {}
        for m, c in parts.items():
            prevented, se = mean_se(c)
            gain, gain_se = mean_se([a - b for a, b in zip(c, parts["risk"], strict=True)])
            p = math.erfc(abs(gain / gain_se) / math.sqrt(2)) if gain_se else 1.0
            pm, pse = mean_se([a * s for a, s in zip(c, pay, strict=True)])
            rows[m] = {"share": share, "offers": round(n * share), "prevented": prevented, "se": se,
                       "gain": gain, "gain_se": gain_se, "p": p, "pay": pm * n, "pay_se": pse * n}
        others = [m for m in rows if m != "risk"]
        for m, p in zip(others, holm([rows[m]["p"] for m in others]), strict=True):
            rows[m]["p_holm"] = p
        rows["risk"]["p_holm"] = 1.0
        for m, row in rows.items():
            out[m]["shares"].append(row)
    return out


def _moments(values: list[float]) -> tuple[int, float, float]:
    n = len(values)
    m = sum(values) / n
    return n, m, sum((v - m) ** 2 for v in values) / (n - 1) if n > 1 else 0.0


def balance(traits: list[list[float]], t: list[int]) -> list[dict]:
    """Were the two groups alike before the offer? One entry per characteristic (a number, or 0/1 for a category).

    With random assignment every difference is chance, so a Holm-adjusted p-value below 0.05 says the offer was not
    random, or that the column was measured after it. ``gap`` is in standard deviations.
    """
    rows = []
    for values in traits:
        na, a, va = _moments([v for v, ti in zip(values, t, strict=True) if ti])
        nb, b, vb = _moments([v for v, ti in zip(values, t, strict=True) if not ti])
        se, sd = math.sqrt(va / na + vb / nb), math.sqrt((va + vb) / 2)
        p = math.erfc(abs((a - b) / se) / math.sqrt(2)) if se else float(a == b)
        rows.append({"offered": a, "not_offered": b, "gap": (a - b) / sd if sd else 0.0, "p": p})
    for r, p in zip(rows, holm([r["p"] for r in rows]), strict=True):
        r["p_holm"] = p
    return rows


def profile(traits: list[list[float]], policy: list[int]) -> list[dict]:
    """The people a policy chooses against everyone, one entry per characteristic; ``gap`` is in standard deviations."""
    rows = []
    for values in traits:
        _, everyone, var = _moments(values)
        chosen = _moments([v for v, pi in zip(values, policy, strict=True) if pi])[1]
        rows.append({"chosen": chosen, "everyone": everyone, "gap": (chosen - everyone) / math.sqrt(var) if var else 0.0})
    return rows
