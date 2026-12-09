"""
Judging a targeting rule on the pilot itself, and - because the data is synthetic - against the truth.

Out-of-fold scores: every person is scored by models that never saw them (K-fold cross-fitting, folds stratified
by arm), so the evaluation is honest without throwing away a test set.

Two views of the same question, "how many resignations does treating these people prevent?":

- **Estimated from the pilot.** Because the stay plan was assigned at random with a known probability, the
  number of resignations under any rule "treat these people, not those" is estimated without bias by inverse
  probability weighting: people the rule would treat count with the treated arm's outcomes, the others with the
  control arm's. This is what a real HR team can compute.
- **True.** From the generator's two potential probabilities. Only a simulation has this; it is how the
  repository shows that the estimates above can be trusted, and where they cannot.
"""

from __future__ import annotations

import math
import random

# --------------------------------------------------------------------------
# Cross-fitting
# --------------------------------------------------------------------------


def folds(t: list[int], k: int = 5, seed: int = 11) -> list[int]:
    """Fold number for each person, stratified by arm."""
    rng = random.Random(seed)
    out = [0] * len(t)
    for arm in (0, 1):
        members = [i for i, ti in enumerate(t) if ti == arm]
        rng.shuffle(members)
        for pos, i in enumerate(members):
            out[i] = pos % k
    return out


def cross_fit(make, X, t, y, k: int = 5, seed: int = 11, method: str = "effect") -> list[float]:
    """Out-of-fold predictions of ``method`` from a fresh ``make()`` model per fold."""
    f = folds(t, k, seed)
    out = [0.0] * len(X)
    for fold in range(k):
        train = [i for i in range(len(X)) if f[i] != fold]
        test = [i for i in range(len(X)) if f[i] == fold]
        model = make().fit([X[i] for i in train], [t[i] for i in train], [y[i] for i in train])
        preds = getattr(model, method)([X[i] for i in test])
        for i, p in zip(test, preds, strict=True):
            out[i] = p
    return out


# --------------------------------------------------------------------------
# Policy value
# --------------------------------------------------------------------------


def treat_top(scores: list[float], share: float, ascending: bool = True) -> list[int]:
    """Treat the ``share`` of people with the lowest scores (ascending) or highest (descending). Ties by position."""
    n = round(len(scores) * share)
    order = sorted(range(len(scores)), key=lambda i: (scores[i] if ascending else -scores[i], i))
    chosen = [0] * len(scores)
    for i in order[:n]:
        chosen[i] = 1
    return chosen


def ipw_exits(policy: list[int], t: list[int], y: list[int], share_treated: float | None = None) -> float:
    """Estimated resignation rate if the policy had been applied to everyone in the pilot (randomised data)."""
    e = sum(t) / len(t) if share_treated is None else share_treated
    total = 0.0
    for pi, ti, yi in zip(policy, t, y, strict=True):
        if pi and ti:
            total += yi / e
        elif not pi and not ti:
            total += yi / (1 - e)
    return total / len(t)


def ipw_prevented(policy, t, y) -> tuple[float, float]:
    """Resignations prevented per person against treating nobody, with a standard error.

    Written as the mean of a per-person contribution, so its standard error is the usual one of a mean.
    """
    e = sum(t) / len(t)
    contrib = []
    for pi, ti, yi in zip(policy, t, y, strict=True):
        # control outcome under "treat nobody" minus outcome under the policy, both IPW
        none = yi / (1 - e) if not ti else 0.0
        pol = (yi / e if ti else 0.0) if pi else (yi / (1 - e) if not ti else 0.0)
        contrib.append(none - pol)
    n = len(contrib)
    m = sum(contrib) / n
    se = math.sqrt(sum((c - m) ** 2 for c in contrib) / (n - 1) / n)
    return m, se


def true_exits(policy: list[int], p_without: list[float], p_with: list[float]) -> float:
    return sum(p1 if pi else p0 for pi, p0, p1 in zip(policy, p_without, p_with, strict=True)) / len(policy)


# --------------------------------------------------------------------------
# Qini curve
# --------------------------------------------------------------------------


def qini(scores: list[float], t: list[int], y: list[int], points: int = 20,
         ascending: bool = True) -> list[tuple[float, float]]:
    """Cumulative resignations prevented, per head of the whole population, treating the top share by score.

    Q(share) = control resignations in the top share, scaled to the treated count, minus treated resignations,
    divided by the population. The straight line from (0, 0) to (1, Q(1)) is random targeting.
    """
    order = sorted(range(len(scores)), key=lambda i: (scores[i] if ascending else -scores[i], i))
    n = len(order)
    marks = {round(n * p / points): p / points for p in range(points + 1)}
    nt = nc = yt = yc = 0
    curve = [(0.0, 0.0)]
    for pos, i in enumerate(order, start=1):
        if t[i]:
            nt += 1
            yt += y[i]
        else:
            nc += 1
            yc += y[i]
        if pos in marks and pos:
            q = (yc * nt / nc - yt) / n if nc else 0.0
            curve.append((marks[pos], q))
    return curve


def qini_coefficient(curve: list[tuple[float, float]]) -> float:
    """Area between the Qini curve and random targeting (trapezoid rule). Higher is better; 0 is random."""
    end = curve[-1][1]
    area = 0.0
    for (x0, q0), (x1, q1) in zip(curve, curve[1:], strict=False):
        area += (x1 - x0) * ((q0 - x0 * end) + (q1 - x1 * end)) / 2
    return area


# --------------------------------------------------------------------------
# Agreement with the truth
# --------------------------------------------------------------------------


def _ranks(xs: list[float]) -> list[float]:
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def pearson(a: list[float], b: list[float]) -> float:
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    cov = sum((x - ma) * (y - mb) for x, y in zip(a, b, strict=True))
    va = sum((x - ma) ** 2 for x in a)
    vb = sum((y - mb) ** 2 for y in b)
    return cov / math.sqrt(va * vb) if va and vb else 0.0


def spearman(a: list[float], b: list[float]) -> float:
    return pearson(_ranks(a), _ranks(b))
