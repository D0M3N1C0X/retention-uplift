"""
A randomised retention pilot on a synthetic organisation, with the answer hidden.

The people are the 3,443 employees active on 30 June 2026 in the synthetic organisation shared by this
portfolio (see data/README.md). On top of them this module simulates one thing: a *stay plan* - a structured
stay conversation with the manager, a written development plan and a pay review - offered at random to half of
them in July 2026, and who resigned in the twelve months that followed.

Every person carries two potential outcomes: whether they would resign without the stay plan and whether they
would resign with it. Only one is ever observed. The generator writes the observed pilot to ``pilot.csv`` and the
truth - both probabilities, the individual effect and the segment it implies - to ``truth.csv``. Models read the
first file only; the tests and the report use the second to check what the models found.

What is planted, on the log-odds scale (documented in data/README.md):

- **Baseline risk** rises with pay below 0.92 of the band, low engagement, more than 30 months since the last
  promotion, short tenure, a fixed-term contract and Customer Service, plus an unobserved outside option.
- **The stay plan helps most the stuck performers**: rated 3 or better and more than 30 months since promotion.
- **It helps the underpaid a little**, because the pay review inside it is small.
- **It does nothing for people already gone** in their heads (engagement below 45), and keeps only a quarter of
  its effect for people with a strong outside option - an offer in hand - which no HR file records.
- **It backfires on settled, engaged veterans** (engagement 75 or more, four years or more): the conversation
  prompts them to look at the market. This is the "sleeping dog" a risk score cannot see.

The planted lesson: the people a risk model ranks first are disproportionately the ones the plan cannot keep.
"""

from __future__ import annotations

import csv
import math
import random
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SNAPSHOT = DATA / "org_snapshot.csv"

SEED = 2026
TARGET_BASE_RATE = 0.14  # the organisation's voluntary turnover is 13.6% in hr-people-analytics

# Log-odds effects on the baseline risk of resigning within 12 months.
BASE = {
    "per_10pp_below_092": 0.9,     # pay gap below 0.92 compa-ratio, capped at 20 points
    "per_engagement_point": -0.035,  # centred at 60
    "stuck_over_30m": 0.5,
    "tenure_under_18m": 0.6,
    "tenure_over_84m": -0.4,
    "fixed_term": 0.5,
    "customer_service": 0.3,
    "outside_option_sd": 0.8,      # unobserved: no model can see it
}

# Log-odds effects of the stay plan (negative = fewer resignations).
EFFECT = {
    "everyone": -0.15,
    "stuck_performer": -1.10,      # performance >= 3 and > 30 months since promotion
    "underpaid": -0.50,            # compa-ratio below 0.92
    "sleeping_dog": 0.70,          # engagement >= 75 and tenure >= 48 months
    "noise_sd": 0.15,
}
LOST_CAUSE_ENGAGEMENT = 45         # below this the plan has no effect at all
OFFER_IN_HAND = 1.0                # outside option above this (in sd): the plan keeps only a quarter of its effect
OFFER_ATTENUATION = 0.25

SEGMENTS = ("persuadable", "sure_thing", "lost_cause", "sleeping_dog")

PILOT_COLUMNS = ["employee_id", "country", "department", "job_level", "gender", "age", "contract_type",
                 "work_model", "base_salary_eur", "compa_ratio", "tenure_months", "months_since_promotion",
                 "performance_rating", "engagement_score", "treated", "left_12m"]
TRUTH_COLUMNS = ["employee_id", "p_without", "p_with", "effect", "segment", "mechanism"]


@dataclass(frozen=True)
class Person:
    row: dict
    p_without: float
    p_with: float
    left_without: int
    left_with: int
    treated: int
    mechanism: str
    logit_without: float = 0.0   # hidden: the baseline log-odds including the unobserved outside option
    outside: float = 0.0         # hidden: the unobserved outside option

    @property
    def effect(self) -> float:
        """Change in the probability of resigning caused by the stay plan (negative = it keeps people)."""
        return self.p_with - self.p_without

    @property
    def segment(self) -> str:
        """Which of the four uplift segments the two potential outcomes put this person in."""
        if self.left_without and not self.left_with:
            return "persuadable"
        if not self.left_without and self.left_with:
            return "sleeping_dog"
        return "lost_cause" if self.left_without else "sure_thing"

    @property
    def left(self) -> int:
        return self.left_with if self.treated else self.left_without


def sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-max(-35.0, min(35.0, x))))


def load_snapshot(path: Path = SNAPSHOT) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def baseline_logit(r: dict, outside: float) -> float:
    """Log-odds of resigning within 12 months without the stay plan, before the intercept."""
    compa = float(r["compa_ratio"])
    tenure = int(r["tenure_months"])
    gap = min(max(0.92 - compa, 0.0), 0.20)
    x = BASE["per_10pp_below_092"] * gap / 0.10
    x += BASE["per_engagement_point"] * (float(r["engagement_score"]) - 60)
    x += BASE["stuck_over_30m"] * (int(r["months_since_promotion"]) > 30)
    x += BASE["tenure_under_18m"] * (tenure < 18) + BASE["tenure_over_84m"] * (tenure > 84)
    x += BASE["fixed_term"] * (r["contract_type"] == "Fixed-term")
    x += BASE["customer_service"] * (r["department"] == "Customer Service")
    return x + BASE["outside_option_sd"] * outside


def effect_logit(r: dict, noise: float, outside: float = 0.0) -> tuple[float, str]:
    """Log-odds shift the stay plan causes for this person, and the mechanism that drives it."""
    engagement = float(r["engagement_score"])
    if engagement < LOST_CAUSE_ENGAGEMENT:
        return 0.0, "already gone"
    stuck = int(r["performance_rating"]) >= 3 and int(r["months_since_promotion"]) > 30
    underpaid = float(r["compa_ratio"]) < 0.92
    sleeping = engagement >= 75 and int(r["tenure_months"]) >= 48
    x = EFFECT["everyone"] + noise
    x += EFFECT["stuck_performer"] * stuck + EFFECT["underpaid"] * underpaid + EFFECT["sleeping_dog"] * sleeping
    if outside > OFFER_IN_HAND:
        x *= OFFER_ATTENUATION
    mechanism = ("settled veteran" if sleeping else "stuck performer" if stuck
                 else "underpaid" if underpaid else "general")
    return x, mechanism


def _intercept(logits: list[float], target: float) -> float:
    """Intercept that makes the average baseline probability equal the target (bisection)."""
    lo, hi = -10.0, 10.0
    for _ in range(80):
        mid = (lo + hi) / 2
        mean = sum(sigmoid(mid + v) for v in logits) / len(logits)
        lo, hi = (mid, hi) if mean < target else (lo, mid)
    return (lo + hi) / 2


def simulate(rows: list[dict] | None = None, seed: int = SEED, treat_share: float = 0.5,
             base_rate: float = TARGET_BASE_RATE, effect_scale: float = 1.0) -> list[Person]:
    """Simulate the pilot. ``effect_scale`` multiplies every planted effect (0 = the plan does nothing)."""
    rows = load_snapshot() if rows is None else rows
    rng = random.Random(seed)
    outside = [rng.gauss(0, 1) for _ in rows]
    noise = [rng.gauss(0, EFFECT["noise_sd"]) for _ in rows]
    uniform = [rng.random() for _ in rows]   # one draw per person couples the two potential outcomes

    raw = [baseline_logit(r, u) for r, u in zip(rows, outside, strict=True)]
    b0 = _intercept(raw, base_rate)

    # Complete randomisation within department, so every department is split as evenly as possible.
    order = list(range(len(rows)))
    rng.shuffle(order)
    treated = [0] * len(rows)
    by_dept: dict[str, list[int]] = {}
    for i in order:
        by_dept.setdefault(rows[i]["department"], []).append(i)
    for members in by_dept.values():
        for i in members[: round(len(members) * treat_share)]:
            treated[i] = 1

    people = []
    for i, r in enumerate(rows):
        shift, mechanism = effect_logit(r, noise[i], outside[i])
        p0 = sigmoid(b0 + raw[i])
        p1 = sigmoid(b0 + raw[i] + effect_scale * shift)
        people.append(Person(r, p0, p1, int(uniform[i] < p0), int(uniform[i] < p1), treated[i], mechanism,
                             b0 + raw[i], outside[i]))
    return people


def observable_effect(people: list[Person], draws: int = 400, seed: int = 99, effect_scale: float = 1.0) -> list[float]:
    """The best any model could do: each person's effect averaged over what no HR file records.

    The outside option and the effect noise are drawn again ``draws`` times; everything a model can see is kept.
    Ranking by this is the ceiling for targeting on observed data, below the oracle that knows everything.
    """
    rng = random.Random(seed)
    zs = [(rng.gauss(0, 1), rng.gauss(0, EFFECT["noise_sd"])) for _ in range(draws)]
    out = []
    for p in people:
        known = p.logit_without - BASE["outside_option_sd"] * p.outside
        total = 0.0
        for u, e in zs:
            lw = known + BASE["outside_option_sd"] * u
            shift, _ = effect_logit(p.row, e, u)
            total += sigmoid(lw + effect_scale * shift) - sigmoid(lw)
        out.append(total / draws)
    return out


def write(people: list[Person], out: Path = DATA) -> tuple[Path, Path]:
    out.mkdir(parents=True, exist_ok=True)
    pilot, truth = out / "pilot.csv", out / "truth.csv"
    with open(pilot, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(PILOT_COLUMNS)
        for p in people:
            w.writerow([p.row[c] for c in PILOT_COLUMNS[:-2]] + [p.treated, p.left])
    with open(truth, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(TRUTH_COLUMNS)
        for p in people:
            w.writerow([p.row["employee_id"], f"{p.p_without:.5f}", f"{p.p_with:.5f}", f"{p.effect:.5f}",
                        p.segment, p.mechanism])
    return pilot, truth


if __name__ == "__main__":
    from . import takeup

    _people = simulate()
    for path in (*write(_people), *takeup.write(_people)):
        print(f"wrote {path.relative_to(ROOT)}")
