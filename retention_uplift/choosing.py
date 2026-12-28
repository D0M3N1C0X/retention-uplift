"""
What happens to a team that runs six methods on its pilot and keeps the one that looks best?

Plays that choice on many simulated pilots, with the same people, encoding and segments as ``power.py``. On each pilot
the six methods of ``compare.py`` are scored exactly as the browser page does, the one with the most resignations
prevented at 20% of offers is kept, and the truth says what it would really deliver. Numbers and sizes of the pilots
are fixed in advance.

Slow (minutes, on every processor): reports/choosing.json is committed and read by the browser page and the documents,
not recomputed in CI.
"""

from __future__ import annotations

import json
import random
import statistics
from concurrent.futures import ProcessPoolExecutor

from .compare import METHODS, compare_methods, score_methods
from .evaluate import treat_top, true_exits
from .features import encode
from .learners import exit_reason_segment
from .simulate import ROOT, load_snapshot, simulate

OUT = ROOT / "reports" / "choosing.json"
SIZES = {1000: 100, 3443: 100, 10000: 20}   # pilot size: number of simulated pilots, fixed in advance
SHARE = 0.20
NAMED = "rule"                               # the method the case study names before the pilot


def one_pilot(job: tuple[int, int]) -> dict:
    n, seed = job
    base = load_snapshot()
    rng = random.Random(20_000 + seed)
    rows = base if n == len(base) else [rng.choice(base) for _ in range(n)]
    people = simulate(rows, seed=50_000 + seed)
    X = [encode(p.row) for p in people]
    t, y = [p.treated for p in people], [p.left for p in people]
    p0, p1 = [p.p_without for p in people], [p.p_with for p in people]
    nobody = true_exits([0] * n, p0, p1)
    scores = score_methods(X, [exit_reason_segment(x) for x in X], t, y)
    seen = compare_methods(X, [], t, y, shares=[SHARE], scores=scores)
    return {m: {"pilot": seen[m]["shares"][0]["prevented"], "p_holm": seen[m]["shares"][0]["p_holm"],
                "gain": seen[m]["shares"][0]["gain"],
                "true": nobody - true_exits(treat_top(scores[m], SHARE), p0, p1)} for m in METHODS}


def summarise(pilots: list[dict]) -> dict:
    mean = lambda values: round(statistics.mean(values) * 1000, 2)   # resignations prevented per 1,000 people
    kept = [max(METHODS, key=lambda m: p[m]["pilot"]) for p in pilots]
    clear = [(p, m) for p in pilots for m in METHODS if p[m]["p_holm"] < 0.05 and p[m]["gain"] > 0]
    return {
        "pilots": len(pilots),
        "kept_promised": mean(p[m]["pilot"] for p, m in zip(pilots, kept, strict=True)),
        "kept_delivered": mean(p[m]["true"] for p, m in zip(pilots, kept, strict=True)),
        "kept_was_best": sum(p[m]["true"] == max(v["true"] for v in p.values()) for p, m in zip(pilots, kept, strict=True)),
        "named_promised": mean(p[NAMED]["pilot"] for p in pilots),
        "named_delivered": mean(p[NAMED]["true"] for p in pilots),
        "named_better_than_kept": sum(p[NAMED]["true"] > p[m]["true"] for p, m in zip(pilots, kept, strict=True)),
        "named_same_as_kept": sum(p[NAMED]["true"] == p[m]["true"] for p, m in zip(pilots, kept, strict=True)),
        "clear_wins": len(clear),
        "clear_wins_true": sum(p[m]["true"] > p["risk"]["true"] for p, m in clear),
        "methods": {m: {"kept": kept.count(m), "delivered": mean(p[m]["true"] for p in pilots)} for m in METHODS},
    }


def run(sizes: dict[int, int] = SIZES) -> dict:
    out: dict = {"share": SHARE, "named": NAMED, "sizes": {}}
    with ProcessPoolExecutor() as pool:
        for n, reps in sizes.items():
            out["sizes"][str(n)] = summarise(list(pool.map(one_pilot, [(n, seed) for seed in range(reps)])))
    return out


def main() -> None:
    OUT.write_text(json.dumps(run(), indent=2) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
