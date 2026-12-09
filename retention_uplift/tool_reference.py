"""
Python's answers for the browser page, on its sample file, so tests/js/check_engine.mjs can hold web/engine.js to
them. Same encoding, same deterministic folds (within each arm, the i-th person in file order goes to fold i mod 5),
same penalised logistic regression (learners.Logit), same estimators (evaluate.ipw_prevented, economics).
"""

from __future__ import annotations

import csv
import json
import math
import sys
from collections import Counter

from . import economics
from .evaluate import ipw_prevented, treat_top
from .learners import Logit
from .simulate import ROOT

SAMPLE = ROOT / "web" / "sample_pilot.csv"
CONFIG = {
    "treated": "treated", "left": "left_12m", "salary": "base_salary_eur",
    "features": ["compa_ratio", "engagement_score", "tenure_months", "months_since_promotion", "performance_rating",
                 "department", "contract_type"],
    "segments": ["months_since_promotion", "compa_ratio"],
    "replacementShare": 0.21, "planCost": 600,
}
SHARES = [round(0.1 * i, 1) for i in range(1, 11)]
PRIOR = 30


def is_numeric(values: list[str]) -> bool:
    ok = 0
    for v in values:
        try:
            float(v)
            ok += 1
        except ValueError:
            pass
    return ok >= 0.9 * len(values)


def spec(rows, col):
    vals = [r[col] for r in rows if r[col].strip()]
    if is_numeric(vals):
        return {"col": col, "type": "numeric"}
    counts = Counter(vals)
    levels = [k for k, _ in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]
    return {"col": col, "type": "categorical", "levels": levels[:12], "base": levels[0]}


def encode(r, specs):
    out = []
    for s in specs:
        if s["type"] == "numeric":
            out.append(float(r[s["col"]]))
        else:
            out += [1.0 if r[s["col"]] == lv else 0.0 for lv in s["levels"] if lv != s["base"]]
    return out


def segmenter(rows, specs):
    cuts = {}
    for s in specs:
        if s["type"] == "numeric":
            v = sorted(float(r[s["col"]]) for r in rows)
            cuts[s["col"]] = (v[len(v) // 3], v[(2 * len(v)) // 3])

    def key(r):
        parts = []
        for s in specs:
            x = float(r[s["col"]])
            a, b = cuts[s["col"]]
            parts.append(0 if x < a else 1 if x < b else 2)
        return tuple(parts)
    return key


def diff_ci(t, y):
    nt = sum(t)
    nc = len(t) - nt
    a = sum(yi for yi, ti in zip(y, t, strict=True) if ti) / nt
    b = sum(yi for yi, ti in zip(y, t, strict=True) if not ti) / nc
    se = math.sqrt(a * (1 - a) / nt + b * (1 - b) / nc)
    return {"effect": a - b, "se": se, "p": math.erfc(abs((a - b) / se) / math.sqrt(2)) if se else 1.0}


def run() -> dict:
    with open(SAMPLE, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    c = CONFIG
    t = [int(r[c["treated"]]) for r in rows]
    y = [int(r[c["left"]]) for r in rows]
    sal = [float(r[c["salary"]]) for r in rows]
    fspecs = [spec(rows, col) for col in c["features"]]
    X = [encode(r, fspecs) for r in rows]
    seg = segmenter(rows, [spec(rows, col) for col in c["segments"]])
    keys = [seg(r) for r in rows]

    seen = [0, 0]
    fold = []
    for ti in t:
        fold.append(seen[ti] % 5)
        seen[ti] += 1

    risk = [0.0] * len(rows)
    score = [0.0] * len(rows)
    for k in range(5):
        train = [i for i in range(len(rows)) if fold[i] != k]
        test = [i for i in range(len(rows)) if fold[i] == k]
        control = [i for i in train if not t[i]]
        model = Logit(1.0).fit([X[i] for i in control], [y[i] for i in control])
        cells: dict = {}
        for i in train:
            s = cells.setdefault(keys[i], [0, 0, 0, 0])
            s[0 if t[i] else 2] += 1
            s[1 if t[i] else 3] += y[i]
        tr_t = [t[i] for i in train]
        tr_y = [y[i] for i in train]
        rt = sum(yi for yi, ti in zip(tr_y, tr_t, strict=True) if ti) / sum(tr_t)
        rc = sum(yi for yi, ti in zip(tr_y, tr_t, strict=True) if not ti) / (len(tr_t) - sum(tr_t))
        rel = {}
        for key, s in cells.items():
            pt = (s[1] + PRIOR * rt) / (s[0] + PRIOR)
            pc = (s[3] + PRIOR * rc) / (s[2] + PRIOR)
            rel[key] = (pt - pc) / pc if pc > 0 else 0.0
        fallback = (rt - rc) / rc if rc else 0.0
        for i, p in zip(test, model.predict([X[i] for i in test]), strict=True):
            risk[i] = p
            score[i] = p * rel.get(keys[i], fallback)

    curve = []
    for share in SHARES:
        pr = treat_top([-v for v in risk], share)
        ps = treat_top(score, share)
        a, ase = ipw_prevented(pr, t, y)
        b, bse = ipw_prevented(ps, t, y)
        curve.append({"share": share, "risk": a, "risk_se": ase, "rule": b, "rule_se": bse,
                      "netRule": economics.ipw_net_value(ps, t, y, sal, c["replacementShare"], c["planCost"])})
    return {"config": c, "overall": diff_ci(t, y), "risk_first10": risk[:10], "score_first10": score[:10],
            "curve": curve}


def main() -> None:
    json.dump(run(), sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main()
