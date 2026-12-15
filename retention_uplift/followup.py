"""
After the pilot: the confirmatory wave the report recommends, run many times, with take-up below 100%.

The report ends on a rule - risk x segment response, learned on the July 2026 pilot - and a warning: a rule chosen
on one pilot reads better on that pilot than it is. This module plays the next year forward. The rule picks its 20%
once, from the first pilot. A second wave then offers the stay plan to half of those people, at random, and counts
resignations over twelve months.

Two things change from the first pilot, both fixed here before any result was seen:

- **Take-up.** Not everyone offered a stay plan takes it: managers miss conversations, people decline. Each person
  offered takes it up with probability ``TAKE_UP`` (0.73, an assumption, not a measured rate); the plan acts only on
  those who do. The wave measures the effect of *offering* the plan (intention to treat) and, divided by the share
  who took it up, the effect of *receiving* it (the complier effect, Wald estimator).
- **A fresh draw.** Outcomes are drawn again with seeds ``FIRST_SEED`` onwards: the same people a year later, with
  new outside options and new luck. ``WAVES`` waves show the spread a single confirmatory wave can land in.

Models never read truth.csv here either: the rule is fitted on pilot.csv. The truth of each wave is used only to
score the estimates.
"""

from __future__ import annotations

import json
import math
import random
import statistics
from pathlib import Path

from .evaluate import treat_top
from .features import load_pilot, matrix
from .learners import RiskTimesResponse
from .simulate import DATA, ROOT, load_snapshot, simulate

OUT = ROOT / "reports" / "followup.json"
RULE = "Risk x segment response"
SHARE = 0.20
TAKE_UP = 0.73
TAKE_UP_RANGE = (0.60, 0.73, 0.90)   # the report shows the answer under each; fixed with TAKE_UP
FIRST_SEED = 2027     # the first pilot used 2026; fixed before any wave was run
WAVES = 200
Z, Z_POWER = 1.96, 0.8416   # two-sided 5% test, 80% power


def diff(y: list[int], arm: list[int]) -> tuple[float, float]:
    """Offered minus not offered resignation rate, and its standard error."""
    a = [yi for yi, ai in zip(y, arm, strict=True) if ai]
    b = [yi for yi, ai in zip(y, arm, strict=True) if not ai]
    pa, pb = sum(a) / len(a), sum(b) / len(b)
    return pa - pb, math.sqrt(pa * (1 - pa) / len(a) + pb * (1 - pb) / len(b))


def chosen_by_rule(pilot: Path = DATA / "pilot.csv") -> tuple[list[int], dict]:
    """Fit the rule on the whole first pilot and pick the 20% of the organisation it ranks first.

    Also returns the first pilot's own reading of the effect among those it picks: the number a team would be
    tempted to quote, measured on the same data that chose them.
    """
    rows = load_pilot(pilot)
    X, t, y = matrix(rows)
    rule = RiskTimesResponse().fit(X, t, y)
    org = load_snapshot()
    by_id = {r["employee_id"]: i for i, r in enumerate(org)}
    scores = [0.0] * len(org)
    for r, s in zip(rows, rule.effect(X), strict=True):
        scores[by_id[r["employee_id"]]] = s
    chosen = treat_top(scores, SHARE)
    picked = {r["employee_id"] for r, c in zip(org, chosen, strict=True) if c}
    yy = [yi for r, yi in zip(rows, y, strict=True) if r["employee_id"] in picked]
    tt = [ti for r, ti in zip(rows, t, strict=True) if r["employee_id"] in picked]
    est, se = diff(yy, tt)
    return chosen, {"n": len(yy), "effect": est, "se": se}


def one_wave(chosen: list[int], seed: int, take_up: float = TAKE_UP, org: list[dict] | None = None) -> dict:
    """One confirmatory wave: half the chosen are offered the plan at random; some of them take it up."""
    people = simulate(org, seed=seed)
    rng = random.Random(seed * 7919)
    idx = [i for i, c in enumerate(chosen) if c]
    order = idx[:]
    rng.shuffle(order)
    offered = set(order[: len(order) // 2])
    arm, took, y = [], [], []
    for i in idx:
        o = int(i in offered)
        k = int(o and rng.random() < take_up)
        p = people[i]
        arm.append(o)
        took.append(k)
        y.append(p.left_with if k else p.left_without)
    itt, se = diff(y, arm)
    take = sum(took) / sum(arm)
    true_effect = statistics.fmean(people[i].effect for i in idx)
    return {
        "seed": seed, "n": len(idx), "offered": sum(arm), "took_up": sum(took), "take_up": take,
        "rate_offered": sum(yi for yi, a in zip(y, arm, strict=True) if a) / sum(arm),
        "rate_not_offered": sum(yi for yi, a in zip(y, arm, strict=True) if not a) / (len(arm) - sum(arm)),
        "itt": itt, "itt_se": se, "itt_ci": [itt - Z * se, itt + Z * se],
        # nobody took it up: the offer did nothing, and there is no effect of receiving it to recover
        "complier_effect": itt / take if take else None,
        "complier_ci": [(itt - Z * se) / take, (itt + Z * se) / take] if take else None,
        "true_effect_received": true_effect,
    }


def people_needed(itt: float, rate_not_offered: float) -> int:
    """People per arm for 80% power to detect ``itt`` at 5%, two-sided (normal approximation)."""
    p0, p1 = rate_not_offered, rate_not_offered + itt
    return math.ceil((Z + Z_POWER) ** 2 * (p0 * (1 - p0) + p1 * (1 - p1)) / itt ** 2)


def run(waves: int = WAVES) -> dict:
    org = load_snapshot()
    chosen, first = chosen_by_rule()
    results = [one_wave(chosen, FIRST_SEED + w, org=org) for w in range(waves)]
    true_received = statistics.fmean(r["true_effect_received"] for r in results)
    mean_itt = statistics.fmean(r["itt"] for r in results)
    mean_control = statistics.fmean(r["rate_not_offered"] for r in results)
    out = {
        "rule": RULE, "share": SHARE, "take_up_assumed": TAKE_UP, "first_seed": FIRST_SEED, "waves": waves,
        "chosen": sum(chosen),
        "first_pilot_reading": first,
        "true_effect_received": true_received,
        "true_effect_offered": true_received * TAKE_UP,
        "mean_itt": mean_itt,
        "mean_complier_effect": statistics.fmean(r["complier_effect"] for r in results),
        "sd_itt": statistics.stdev(r["itt"] for r in results),
        "mean_rate_not_offered": mean_control,
        "confirmed": sum(r["itt_ci"][1] < 0 for r in results),
        "wrong_sign": sum(r["itt"] > 0 for r in results),
        "first_reading_above": sum(r["itt"] > first["effect"] for r in results),
        "people_needed_per_arm": people_needed(mean_itt, mean_control),
        "people_needed_full_take_up": people_needed(true_received, mean_control),
        "example": results[0],
        "itt_quantiles": [statistics.quantiles([r["itt"] for r in results], n=20)[k] for k in (0, 9, 18)],
        "by_take_up": [],
    }
    for k in TAKE_UP_RANGE:
        rs = results if k == TAKE_UP else [one_wave(chosen, FIRST_SEED + w, k, org) for w in range(waves)]
        itt = statistics.fmean(r["itt"] for r in rs)
        out["by_take_up"].append({
            "take_up": k, "mean_itt": itt, "confirmed": sum(r["itt_ci"][1] < 0 for r in rs),
            "people_needed_per_arm": people_needed(itt, statistics.fmean(r["rate_not_offered"] for r in rs)),
        })
    return out


def main() -> None:
    from .analysis import tidy

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(tidy(run()), indent=2) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

