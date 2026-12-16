"""
The same pilot, followed more closely: who took the plan up, and in which month people left.

followup.py plays the *next* year forward with take-up drawn at random. This module looks back at the first pilot
and asks what a real one would have recorded: take-up that depends on who people are, and the month of each exit.

simulate.py assumes perfect compliance and records only *whether* someone resigned within twelve months. A real
pilot sees neither: some people offered the plan decline it or never get the conversation, and a resignation in
month two is not the same loss as one in month eleven. This module adds both to the same 3,443 people, without
touching anything simulate.py draws, so ``pilot.csv`` and ``truth.csv`` stay exactly as they are.

What is planted (documented in data/README.md):

- **Take-up.** Each person would take the plan up if offered with a probability that rises with engagement and is
  higher for stuck performers (the plan answers what they miss) and lower for anyone with an offer in hand. Take-up
  is a fixed trait of the person (a *complier* or a *never-taker*); nobody in the control arm can get the plan.
  Someone offered the plan who does not take it up resigns exactly as they would have without it.
- **Timing.** A leaver's month is drawn early for anyone with an offer in hand and spread over the year for the
  rest. The plan does not only prevent exits: a lost cause who takes it up leaves later, by up to three months
  when the plan's effect on them is strong. A sleeping dog leaves in the months after the conversation.

The observed follow-up goes to ``takeup.csv`` (models and the HR team may read it); the hidden type of each person
goes to ``takeup_truth.csv`` (tests, evaluation and report only).
"""

from __future__ import annotations

import csv
import random
from pathlib import Path

from .simulate import DATA, LOST_CAUSE_ENGAGEMENT, OFFER_IN_HAND, Person, sigmoid

SEED = 2027                         # its own stream, fixed before any result (followup.py also starts its waves at
                                    # 2027, in a different generator); simulate.py's draws are untouched

# Log-odds of taking the plan up if offered.
TAKEUP = {
    "intercept": 0.9,               # about 70% overall
    "per_engagement_point": 0.03,   # centred at 60
    "stuck_performer": 0.6,
    "offer_in_hand": -1.0,
}
EARLY_POWER = 2.5                   # offer in hand: months drawn as 12 * u**2.5 (half leave by month 2)
SPREAD_POWER = 1.2                  # everyone else: close to uniform over the year
MAX_DELAY = 3                       # months a lost cause who takes the plan up stays longer, at most

FOLLOWUP_COLUMNS = ["employee_id", "treated", "took_up", "left_12m", "exit_month"]
TRUTH_COLUMNS = ["employee_id", "complier", "p_takeup", "month_without", "month_with"]


def p_takeup(p: Person) -> float:
    r = p.row
    stuck = int(r["performance_rating"]) >= 3 and int(r["months_since_promotion"]) > 30
    x = TAKEUP["intercept"] + TAKEUP["per_engagement_point"] * (float(r["engagement_score"]) - 60)
    x += TAKEUP["stuck_performer"] * stuck + TAKEUP["offer_in_hand"] * (p.outside > OFFER_IN_HAND)
    return sigmoid(x)


def _month(u: float, early: bool) -> int:
    return min(12, 1 + int(12 * u ** (EARLY_POWER if early else SPREAD_POWER)))


def follow(people: list[Person], seed: int = SEED) -> list[dict]:
    """Each person's take-up type and potential exit months (None = stays the twelve months)."""
    rng = random.Random(seed)
    out = []
    for p in people:
        u_take, u_month, u_dog = rng.random(), rng.random(), rng.random()
        pt = p_takeup(p)
        early = p.outside > OFFER_IN_HAND
        m0 = _month(u_month, early) if p.left_without else None
        if not p.left_with:
            m1 = None
        elif p.left_without:            # leaves either way: the plan can only delay it
            strength = min(1.0, max(0.0, (p.p_without - p.p_with) / max(p.p_without, 1e-9)) * 2)
            if float(p.row["engagement_score"]) < LOST_CAUSE_ENGAGEMENT:
                strength = 0.0
            m1 = min(12, m0 + round(MAX_DELAY * strength))
        else:                           # a sleeping dog: starts looking after the conversation
            m1 = 2 + int(11 * u_dog)
            m1 = min(12, m1)
        out.append({"complier": int(u_take < pt), "p_takeup": pt, "month_without": m0, "month_with": m1})
    return out


def observe(p: Person, f: dict) -> dict:
    """What the follow-up records for one person."""
    took = int(p.treated and f["complier"])
    month = f["month_with"] if took else f["month_without"]
    return {"employee_id": p.row["employee_id"], "treated": p.treated, "took_up": took,
            "left_12m": int(month is not None), "exit_month": month if month is not None else ""}


def write(people: list[Person], out: Path = DATA) -> tuple[Path, Path]:
    fs = follow(people)
    obs, hidden = out / "takeup.csv", out / "takeup_truth.csv"
    with open(obs, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, FOLLOWUP_COLUMNS, lineterminator="\n")
        w.writeheader()
        for p, f in zip(people, fs, strict=True):
            w.writerow(observe(p, f))
    with open(hidden, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(TRUTH_COLUMNS)
        for p, f in zip(people, fs, strict=True):
            w.writerow([p.row["employee_id"], f["complier"], f"{f['p_takeup']:.5f}",
                        "" if f["month_without"] is None else f["month_without"],
                        "" if f["month_with"] is None else f["month_with"]])
    return obs, hidden
