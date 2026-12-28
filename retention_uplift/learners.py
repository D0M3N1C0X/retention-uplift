"""
The four models, standard library only.

- ``RiskModel``: the usual attrition model. A penalised logistic regression fitted on the people who did not get
  the stay plan, so it estimates the risk of resigning *without* it. It answers "who will leave?".
- ``TLearner``: two logistic regressions, one per arm; the effect is the difference of their predictions.
- ``XLearner``: Künzel et al. (2019). Imputes each person's effect from the other arm's model, regresses those
  imputed effects per arm and blends the two. Usually better than the T-learner when effects are simpler than
  the risk surface.
- ``UpliftForest``: an honest causal forest in the spirit of Wager and Athey (2018). Each tree chooses its splits
  on one half of a subsample, to make the estimated effect differ as much as possible between the two sides,
  and estimates the effect in each leaf on the other half, so the split never sees the outcomes it is judged on.

Every uplift model returns the estimated change in the probability of resigning caused by the stay plan:
negative means it keeps the person.
"""

from __future__ import annotations

import math
import random

# --------------------------------------------------------------------------
# Small linear algebra and a penalised logistic regression
# --------------------------------------------------------------------------


def solve(a: list[list[float]], b: list[float]) -> list[float]:
    """Solve a x = b by Gaussian elimination with partial pivoting."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(m[r][col]))
        if abs(m[piv][col]) < 1e-12:
            raise ValueError("singular system")
        m[col], m[piv] = m[piv], m[col]
        for r in range(col + 1, n):
            f = m[r][col] / m[col][col]
            if f:
                for c in range(col, n + 1):
                    m[r][c] -= f * m[col][c]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        x[r] = (m[r][n] - sum(m[r][c] * x[c] for c in range(r + 1, n))) / m[r][r]
    return x


def sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-max(-35.0, min(35.0, x))))


class Standardiser:
    def __init__(self, X: list[list[float]]):
        k = len(X[0])
        n = len(X)
        self.mu = [sum(r[j] for r in X) / n for j in range(k)]
        sd = [math.sqrt(sum((r[j] - self.mu[j]) ** 2 for r in X) / n) for j in range(k)]
        self.sd = [s if s > 1e-12 else 1.0 for s in sd]

    def __call__(self, row: list[float]) -> list[float]:
        return [1.0] + [(v - m) / s for v, m, s in zip(row, self.mu, self.sd, strict=True)]


class Logit:
    """Ridge-penalised logistic regression on standardised inputs (intercept not penalised), by Newton steps."""

    def __init__(self, l2: float = 1.0, max_iter: int = 30):
        self.l2, self.max_iter = l2, max_iter

    def fit(self, X: list[list[float]], y: list[int], weights: list[float] | None = None) -> Logit:
        self.std = Standardiser(X)
        Z = [self.std(r) for r in X]
        w = weights or [1.0] * len(Z)
        k = len(Z[0])
        beta = [0.0] * k
        ybar = sum(wi * yi for wi, yi in zip(w, y, strict=True)) / sum(w)
        beta[0] = math.log(max(ybar, 1e-6) / max(1 - ybar, 1e-6))
        for _ in range(self.max_iter):
            hess = [[0.0] * k for _ in range(k)]
            grad = [0.0] * k
            for z, yi, wi in zip(Z, y, w, strict=True):
                mu = sigmoid(sum(b * v for b, v in zip(beta, z, strict=True)))
                h = wi * max(mu * (1 - mu), 1e-9)
                r = wi * (yi - mu)
                for i in range(k):
                    grad[i] += z[i] * r
                    hz = h * z[i]
                    for j in range(i, k):
                        hess[i][j] += hz * z[j]
            for i in range(k):
                for j in range(i):
                    hess[i][j] = hess[j][i]
                if i:
                    hess[i][i] += self.l2
                    grad[i] -= self.l2 * beta[i]
            step = solve(hess, grad)
            beta = [b + s for b, s in zip(beta, step, strict=True)]
            if max(abs(s) for s in step) < 1e-7:
                break
        self.beta = beta
        return self

    def predict(self, X: list[list[float]]) -> list[float]:
        return [sigmoid(sum(b * v for b, v in zip(self.beta, self.std(r), strict=True))) for r in X]


class Ridge:
    """Ridge regression on standardised inputs, for the X-learner's second stage."""

    def __init__(self, l2: float = 10.0):
        self.l2 = l2

    def fit(self, X: list[list[float]], y: list[float]) -> Ridge:
        self.std = Standardiser(X)
        Z = [self.std(r) for r in X]
        k = len(Z[0])
        a = [[0.0] * k for _ in range(k)]
        b = [0.0] * k
        for z, yi in zip(Z, y, strict=True):
            for i in range(k):
                b[i] += z[i] * yi
                for j in range(i, k):
                    a[i][j] += z[i] * z[j]
        for i in range(k):
            for j in range(i):
                a[i][j] = a[j][i]
            if i:
                a[i][i] += self.l2
        self.beta = solve(a, b)
        return self

    def predict(self, X: list[list[float]]) -> list[float]:
        return [sum(b * v for b, v in zip(self.beta, self.std(r), strict=True)) for r in X]


# --------------------------------------------------------------------------
# The models
# --------------------------------------------------------------------------


def _split(X, t, y):
    tr = [i for i, ti in enumerate(t) if ti]
    co = [i for i, ti in enumerate(t) if not ti]
    return ([X[i] for i in tr], [y[i] for i in tr]), ([X[i] for i in co], [y[i] for i in co])


class RiskModel:
    name = "Risk model"

    def __init__(self, l2: float = 1.0):
        self.l2 = l2

    def fit(self, X, t, y) -> RiskModel:
        _, (Xc, yc) = _split(X, t, y)
        self.model = Logit(self.l2).fit(Xc, yc)
        return self

    def risk(self, X) -> list[float]:
        return self.model.predict(X)


class TLearner:
    name = "T-learner"

    def __init__(self, l2: float = 1.0):
        self.l2 = l2

    def fit(self, X, t, y) -> TLearner:
        (Xt, yt), (Xc, yc) = _split(X, t, y)
        self.m1 = Logit(self.l2).fit(Xt, yt)
        self.m0 = Logit(self.l2).fit(Xc, yc)
        return self

    def effect(self, X) -> list[float]:
        return [a - b for a, b in zip(self.m1.predict(X), self.m0.predict(X), strict=True)]


class XLearner:
    name = "X-learner"

    def __init__(self, l2: float = 1.0, l2_effect: float = 50.0):
        self.l2, self.l2_effect = l2, l2_effect

    def fit(self, X, t, y) -> XLearner:
        (Xt, yt), (Xc, yc) = _split(X, t, y)
        m1 = Logit(self.l2).fit(Xt, yt)
        m0 = Logit(self.l2).fit(Xc, yc)
        d1 = [yi - p for yi, p in zip(yt, m0.predict(Xt), strict=True)]  # treated: observed minus counterfactual
        d0 = [p - yi for yi, p in zip(yc, m1.predict(Xc), strict=True)]  # control: counterfactual minus observed
        self.tau1 = Ridge(self.l2_effect).fit(Xt, d1)
        self.tau0 = Ridge(self.l2_effect).fit(Xc, d0)
        self.share_treated = len(yt) / (len(yt) + len(yc))   # constant propensity in a randomised pilot
        return self

    def effect(self, X) -> list[float]:
        g = self.share_treated
        return [g * a + (1 - g) * b for a, b in zip(self.tau0.predict(X), self.tau1.predict(X), strict=True)]


class UpliftForest:
    """Honest uplift forest. Splits maximise the spread of the estimated effect; leaves are estimated on held-out rows."""

    name = "Uplift forest"

    def __init__(self, n_trees: int = 100, max_depth: int = 4, min_leaf: int = 40, n_bins: int = 12,
                 mtry: int | None = None, prior: float = 10.0, seed: int = 7):
        self.n_trees, self.max_depth, self.min_leaf, self.n_bins = n_trees, max_depth, min_leaf, n_bins
        self.mtry, self.prior, self.seed = mtry, prior, seed

    # Each feature is cut into at most n_bins quantile bins once, on the training data.
    def _cuts(self, X):
        cuts = []
        for j in range(len(X[0])):
            vals = sorted(r[j] for r in X)
            cs = sorted({vals[int(len(vals) * q / self.n_bins)] for q in range(1, self.n_bins)})
            cuts.append([c for c in cs if c > vals[0]])
        return cuts

    def _bin(self, row):
        out = []
        for v, cs in zip(row, self.cuts, strict=True):
            b = 0
            while b < len(cs) and v >= cs[b]:
                b += 1
            out.append(b)
        return out

    def fit(self, X, t, y) -> UpliftForest:
        rng = random.Random(self.seed)
        self.cuts = self._cuts(X)
        B = [self._bin(r) for r in X]
        k = len(X[0])
        mtry = self.mtry or max(3, round(math.sqrt(k) * 1.5))
        nt = sum(t)
        self.rate_t = sum(yi for yi, ti in zip(y, t, strict=True) if ti) / max(nt, 1)
        self.rate_c = sum(yi for yi, ti in zip(y, t, strict=True) if not ti) / max(len(t) - nt, 1)
        self.trees = []
        idx = list(range(len(X)))
        for _ in range(self.n_trees):
            sample = rng.sample(idx, len(idx) // 2)
            half = len(sample) // 2
            grow, est = sample[:half], sample[half:]
            tree = self._grow(grow, B, t, y, 0, rng, mtry, k)
            self._estimate(tree, est, B, t, y)
            self.trees.append(tree)
        return self

    def _grow(self, rows, B, t, y, depth, rng, mtry, k):
        node = {"leaf": True}
        if depth >= self.max_depth:
            return node
        best = None
        for j in rng.sample(range(k), min(mtry, k)):
            nb = len(self.cuts[j]) + 1
            if nb < 2:
                continue
            st = [[0, 0, 0, 0] for _ in range(nb)]   # treated n, treated left, control n, control left
            for i in rows:
                s = st[B[i][j]]
                if t[i]:
                    s[0] += 1
                    s[1] += y[i]
                else:
                    s[2] += 1
                    s[3] += y[i]
            tot = [sum(s[c] for s in st) for c in range(4)]
            left = [0, 0, 0, 0]
            for b in range(nb - 1):
                for c in range(4):
                    left[c] += st[b][c]
                right = [tot[c] - left[c] for c in range(4)]
                if min(left[0], left[2], right[0], right[2]) < self.min_leaf:
                    continue
                tl = left[1] / left[0] - left[3] / left[2]
                tr = right[1] / right[0] - right[3] / right[2]
                nl, nr = left[0] + left[2], right[0] + right[2]
                gain = nl * nr * (tl - tr) ** 2 / (nl + nr)
                if best is None or gain > best[0]:
                    best = (gain, j, b)
        if best is None:
            return node
        _, j, b = best
        lrows = [i for i in rows if B[i][j] <= b]
        rrows = [i for i in rows if B[i][j] > b]
        return {"leaf": False, "feature": j, "bin": b,
                "left": self._grow(lrows, B, t, y, depth + 1, rng, mtry, k),
                "right": self._grow(rrows, B, t, y, depth + 1, rng, mtry, k)}

    def _route(self, node, bins):
        while not node["leaf"]:
            node = node["left"] if bins[node["feature"]] <= node["bin"] else node["right"]
        return node

    def _estimate(self, tree, rows, B, t, y):
        stats: dict[int, list[int]] = {}
        leaves: dict[int, dict] = {}
        for i in rows:
            leaf = self._route(tree, B[i])
            s = stats.setdefault(id(leaf), [0, 0, 0, 0])
            leaves[id(leaf)] = leaf
            if t[i]:
                s[0] += 1
                s[1] += y[i]
            else:
                s[2] += 1
                s[3] += y[i]
        a = self.prior
        for key, leaf in leaves.items():
            s = stats[key]
            leaf["effect"] = (s[1] + a * self.rate_t) / (s[0] + a) - (s[3] + a * self.rate_c) / (s[2] + a)

    def effect(self, X) -> list[float]:
        base = self.rate_t - self.rate_c
        out = []
        for r in X:
            bins = self._bin(r)
            out.append(sum(self._route(tr, bins).get("effect", base) for tr in self.trees) / len(self.trees))
        return out


def segment_responses(keys, t, y, prior: float = 30.0) -> dict:
    """The plan's effect in each segment, both arms' rates shrunk to the average with ``prior`` people.

    ``effect`` is the change in the probability of resigning, ``relative`` the same as a share of the segment's own
    resignations; the defaults are the averages, for a segment never seen in training.
    """
    cells: dict = {}
    for key, ti, yi in zip(keys, t, y, strict=True):
        s = cells.setdefault(key, [0, 0, 0, 0])   # treated n, treated left, control n, control left
        s[0 if ti else 2] += 1
        s[1 if ti else 3] += yi
    nt, nc = sum(t), len(t) - sum(t)
    rt = sum(yi for yi, ti in zip(y, t, strict=True) if ti) / nt
    rc = sum(yi for yi, ti in zip(y, t, strict=True) if not ti) / nc
    a = prior
    effect, relative = {}, {}
    for key, s in cells.items():
        pt = (s[1] + a * rt) / (s[0] + a)
        pc = (s[3] + a * rc) / (s[2] + a)
        effect[key] = pt - pc
        relative[key] = (pt - pc) / pc if pc > 0 else 0.0
    return {"effect": effect, "relative": relative, "effect_default": rt - rc,
            "relative_default": (rt - rc) / rc if rc else 0.0}


def exit_reason_segment(row: list[float]) -> tuple:
    """The case study's segments. Positions follow features.NUMERIC: compa_ratio, engagement_score, tenure_months,
    months_since_promotion."""
    compa, engagement, _, since_promo = row[0], row[1], row[2], row[3]
    band = 0 if engagement < 50 else 2 if engagement >= 75 else 1
    return (since_promo > 24, compa < 0.90, band)


class SegmentLearner:
    """The pilot's effect inside a handful of segments an HR team would name before looking at the outcomes.

    The segments come from last year's exit reasons in hr-people-analytics - career progression, pay and
    engagement - with round cut-offs an HR team would pick (two years since promotion, 0.90 of band, engagement
    below 50 or 75 and above), not the generator's own thresholds, which a real team would never know. Each segment's effect is the difference in resignation rates between the
    arms, shrunk towards the overall effect when the segment is small.
    """

    name = "Pre-named segments"

    segment = staticmethod(exit_reason_segment)

    def __init__(self, prior: float = 30.0, segment=None):
        self.prior = prior
        if segment:
            self.segment = segment

    def fit(self, X, t, y) -> SegmentLearner:
        r = segment_responses([self.segment(x) for x in X], t, y, self.prior)
        self.effects, self.default = r["effect"], r["effect_default"]
        return self

    def effect(self, X) -> list[float]:
        return [self.effects.get(self.segment(r), self.default) for r in X]


class RiskTimesResponse:
    """Individual risk from the risk model times the relative effect the pilot measured in the person's segment.

    The risk model is precise (it learns from every resignation); the segment's relative effect - the share of
    its resignations the plan prevented - is coarse but causal. Their product ranks people by resignations
    prevented, and drops whole segments where the plan did nothing or harm.
    """

    name = "Risk x segment response"

    segment = staticmethod(exit_reason_segment)

    def __init__(self, l2: float = 1.0, prior: float = 30.0, segment=None):
        self.l2, self.prior = l2, prior
        if segment:
            self.segment = segment

    def fit(self, X, t, y) -> RiskTimesResponse:
        self.risk = RiskModel(self.l2).fit(X, t, y)
        r = segment_responses([self.segment(x) for x in X], t, y, self.prior)
        self.relative, self.default = r["relative"], r["relative_default"]
        return self

    def effect(self, X) -> list[float]:
        return [p * self.relative.get(self.segment(r), self.default)
                for r, p in zip(X, self.risk.risk(X), strict=True)]
