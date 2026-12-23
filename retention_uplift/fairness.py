"""
Who a targeting rule chooses, and what a fairer choice would cost.

A rule that decides who is offered a benefit at work must be explainable to the people it leaves out, and it must
not leave out one group for reasons that have nothing to do with the benefit. Gender is never a model input;
age is one, so the audit by age band shows what using it does. Three questions, each answered for every rule against the truth:

- **Offer rate**: the share of each group the rule chooses.
- **Persuadables reached**: of the people the plan would actually keep, the share of each group the rule chooses
  (equal opportunity, in the language of Hardt, Price and Srebro, 2016).
- **The price of parity**: the same rule made to choose the same share of women and men (and of each age band),
  by taking the best-ranked people within each group, and the true resignations prevented it gives up.
"""

from __future__ import annotations

from .evaluate import true_exits

AGE_BANDS = [("under 30", 0, 30), ("30-44", 30, 45), ("45 and over", 45, 200)]


def age_band(age: float) -> str:
    return next(label for label, lo, hi in AGE_BANDS if lo <= age < hi)


def group_of(row: dict, attr: str) -> str:
    return row["gender"] if attr == "gender" else age_band(float(row["age"]))


def top_within(scores: list[float], groups: list[str], share: float) -> list[int]:
    """Choose the best-ranked ``share`` of every group (lowest score first, as treat_top does)."""
    chosen = [0] * len(scores)
    for g in sorted(set(groups)):
        members = sorted((i for i, x in enumerate(groups) if x == g), key=lambda i: (scores[i], i))
        for i in members[: round(len(members) * share)]:
            chosen[i] = 1
    return chosen


def audit(policy: list[int], rows: list[dict], segments: list[str], attr: str) -> dict:
    out = {}
    for g in sorted({group_of(r, attr) for r in rows}):
        idx = [i for i, r in enumerate(rows) if group_of(r, attr) == g]
        pers = [i for i in idx if segments[i] == "persuadable"]
        dogs = [i for i in idx if segments[i] == "sleeping_dog"]
        out[g] = {"n": len(idx), "offer_rate": sum(policy[i] for i in idx) / len(idx),
                  "persuadables": len(pers),
                  "persuadables_reached": sum(policy[i] for i in pers) / len(pers) if pers else None,
                  "sleeping_dogs_woken": sum(policy[i] for i in dogs) / len(dogs) if dogs else None}
    return out


def run(scores: dict[str, list[float]], rows: list[dict], truth: list[dict], p0: list[float], p1: list[float],
        share: float, treat_top) -> dict:
    segments = [t["segment"] for t in truth]
    nobody = true_exits([0] * len(rows), p0, p1)
    out: dict = {"rules": {}, "parity": {}}
    for name, s in scores.items():
        pol = treat_top(s, share)
        out["rules"][name] = {"gender": audit(pol, rows, segments, "gender"),
                              "age": audit(pol, rows, segments, "age")}
    for name in ("Risk model", "Risk x segment response"):
        s = scores[name]
        free = nobody - true_exits(treat_top(s, share), p0, p1)
        row = {"unconstrained": free}
        for attr in ("gender", "age"):
            groups = [group_of(r, attr) for r in rows]
            pol = top_within(s, groups, share)
            prevented = nobody - true_exits(pol, p0, p1)
            row[attr] = {"prevented": prevented, "cost_share": 1 - prevented / free,
                         "audit": audit(pol, rows, segments, attr)}
        out["parity"][name] = row
    return out
