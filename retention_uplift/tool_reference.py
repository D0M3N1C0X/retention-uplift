"""
Python's answers for the browser page, on its sample file, so tests/js/check_engine.mjs can hold web/engine.js to
them. Same encoding, same deterministic folds (within each arm, the i-th person in file order goes to fold i mod 5),
same six methods and estimators (compare.py). ``evidence`` writes what the page quotes from the simulations.
"""

from __future__ import annotations

import csv
import json
import math
import sys
from collections import Counter

from .compare import balance, compare_methods, profile, score_methods
from .evaluate import treat_top
from .simulate import ROOT

SAMPLE = ROOT / "web" / "sample_pilot.csv"
EVIDENCE = ROOT / "web" / "evidence.json"
CONFIG = {
    "treated": "treated", "left": "left_12m", "salary": "base_salary_eur",
    "features": ["compa_ratio", "engagement_score", "tenure_months", "months_since_promotion", "performance_rating",
                 "department", "contract_type"],
    "segments": ["months_since_promotion", "compa_ratio"],
    "describe": ["age", "gender", "compa_ratio", "department"],
}
# power.py's names for the methods the page calls by a key
POWER_NAMES = {"risk": "Risk model", "t": "T-learner", "x": "X-learner", "forest": "Uplift forest",
               "segments": "Pre-named segments", "rule": "Risk x segment response"}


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
    salary = [float(r[c["salary"]]) for r in rows]
    fspecs = [spec(rows, col) for col in c["features"]]
    X = [encode(r, fspecs) for r in rows]
    seg = segmenter(rows, [spec(rows, col) for col in c["segments"]])
    scores = score_methods(X, [seg(r) for r in rows], t, y)

    traits = []
    for d in (spec(rows, col) for col in c["describe"]):
        if d["type"] == "numeric":
            traits.append([float(r[d["col"]]) for r in rows])
        else:
            traits += [[float(r[d["col"]] == lv) for r in rows] for lv in (d["levels"][1:] if len(d["levels"]) == 2 else d["levels"])]

    return {"config": c, "overall": diff_ci(t, y),
            "scores": {m: v[:40] for m, v in scores.items()},
            "methods": compare_methods(X, [], t, y, salary, scores=scores),
            "balance": balance(traits, t),
            "profile": {m: profile(traits, treat_top(v, 0.2)) for m, v in scores.items()}}


def evidence() -> dict:
    """What the page quotes from the simulations: the share of the best possible result each method reaches
    (power.json), and what keeping the best-looking method delivers (choosing.json)."""
    power = json.loads((ROOT / "reports" / "power.json").read_text(encoding="utf-8"))
    choosing = json.loads((ROOT / "reports" / "choosing.json").read_text(encoding="utf-8"))
    return {"source": "reports/power.json and reports/choosing.json, simulated pilots",
            "share": power["share_treated"],
            "reached": {n: {"pilots": s["pilots"],
                            **{k: round(s["models"][name]["mean"], 3) for k, name in POWER_NAMES.items()}}
                        for n, s in power["sizes"].items()},
            "choosing": choosing["sizes"]}


def write_evidence() -> None:
    EVIDENCE.write_text(json.dumps(evidence(), indent=1) + "\n", encoding="utf-8")
    print(f"wrote {EVIDENCE.relative_to(ROOT)}")


def main() -> None:
    json.dump(run(), sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main()
