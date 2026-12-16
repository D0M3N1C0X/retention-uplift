"""
When people leave, not only whether: survival over the twelve months of the pilot, by arm.

The outcome in pilot.csv is one bit per person. A resignation in month two costs ten months more of an empty seat,
or of a replacement learning the job, than one in month twelve, and a plan can delay an exit as well as prevent it.
This module reads the monthly follow-up (data/takeup.csv): a Kaplan-Meier curve per arm (every person is followed
for the full twelve months, so the curve is the share still employed at the end of each month), and the restricted
mean months employed out of twelve, whose difference between the arms counts prevented and delayed exits together.
Its interval comes from a bootstrap with a fixed seed.
"""

from __future__ import annotations

import math
import random

MONTHS = 12
BOOT = 1000
BOOT_SEED = 7


def survival(months: list[int | None]) -> list[float]:
    """Share still employed at the end of months 0..12 (no censoring before month 12)."""
    n = len(months)
    left_by = [0] * (MONTHS + 1)
    for m in months:
        if m is not None:
            left_by[m] += 1
    out, gone = [1.0], 0
    for k in range(1, MONTHS + 1):
        gone += left_by[k]
        out.append(1 - gone / n)
    return out


def rmst(months: list[int | None]) -> float:
    """Restricted mean months employed out of twelve: someone leaving in month m worked m - 1 full months and is
    counted with half of month m."""
    return sum(MONTHS if m is None else m - 0.5 for m in months) / len(months)


def run(rows: list[dict], took_up_only: bool = False) -> dict:
    off = [r["exit_month"] for r in rows if r["treated"]]
    ctl = [r["exit_month"] for r in rows if not r["treated"]]
    s_off, s_ctl = survival(off), survival(ctl)
    diff = rmst(off) - rmst(ctl)
    rng = random.Random(BOOT_SEED)
    boots = []
    for _ in range(BOOT):
        a = [off[rng.randrange(len(off))] for _ in off]
        b = [ctl[rng.randrange(len(ctl))] for _ in ctl]
        boots.append(rmst(a) - rmst(b))
    boots.sort()
    se = math.sqrt(sum((x - diff) ** 2 for x in boots) / (BOOT - 1))
    leavers_ctl = [m for m in ctl if m is not None]
    first_quarter = sum(1 for m in leavers_ctl if m <= 3) / len(leavers_ctl)
    # How much of the gain is exits prevented, how much exits delayed: months gained by the difference in the share
    # who leave at all, valued at the control leavers' average months lost
    lost_ctl = sum(MONTHS - (m - 0.5) for m in leavers_ctl) / len(leavers_ctl)
    rate_off = sum(1 for m in off if m is not None) / len(off)
    rate_ctl = len(leavers_ctl) / len(ctl)
    from_prevented = (rate_ctl - rate_off) * lost_ctl
    gap_by_month = [a - b for a, b in zip(s_off, s_ctl, strict=True)]
    return {
        "survival_offered": s_off, "survival_control": s_ctl,
        "rmst_offered": rmst(off), "rmst_control": rmst(ctl), "rmst_diff": diff, "rmst_se": se,
        "rmst_ci": [boots[int(0.025 * BOOT)], boots[int(0.975 * BOOT) - 1]],
        "months_per_1000": diff * 1000,
        "from_prevented_per_1000": from_prevented * 1000,
        "from_delayed_per_1000": (diff - from_prevented) * 1000,
        "control_leavers_first_quarter": first_quarter,
        "control_months_lost_per_leaver": lost_ctl,
        "gap_by_month": gap_by_month,
    }


def true_months(truth: list[dict], took: list[int]) -> float:
    """True restricted-mean months gained per person offered, from both potential exit months of everyone."""
    def m(x: str) -> float:
        return MONTHS if x == "" else int(x) - 0.5
    gains = [(m(t["month_with"]) - m(t["month_without"])) * c for t, c in zip(truth, took, strict=True)]
    return sum(gains) / len(gains)
