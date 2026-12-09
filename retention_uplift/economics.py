"""
Does keeping them pay? Resignations prevented, in euros, against the cost of the stay plans.

Two assumptions carry the whole calculation, so both are parameters and the report shows a grid over them:

- ``replacement_share``: what one resignation costs, as a share of the leaver's annual base salary. The default,
  0.21, is the typical figure in Boushey and Glynn (2012, Center for American Progress), who reviewed 30 case
  studies: about a fifth of salary for most jobs, more for senior and specialised roles, less for low-paid ones.
- ``plan_cost``: the cost of one stay plan in euros - manager and HR time and the small budget of the pay review.

A plan pays for itself for a person when ``-effect * replacement_share * salary > plan_cost``.
"""

from __future__ import annotations

REPLACEMENT_SHARE = 0.21
PLAN_COST = 600.0


def net_value(policy: list[int], effect: list[float], salary: list[float],
              replacement_share: float = REPLACEMENT_SHARE, plan_cost: float = PLAN_COST) -> float:
    """Savings minus cost of a policy, in euros, given each person's (true or estimated) effect."""
    total = 0.0
    for pi, e, s in zip(policy, effect, salary, strict=True):
        if pi:
            total += -e * replacement_share * s - plan_cost
    return total


def ipw_net_value(policy: list[int], t: list[int], y: list[int], salary: list[float],
                  replacement_share: float = REPLACEMENT_SHARE, plan_cost: float = PLAN_COST) -> float:
    """The same, estimated from the randomised pilot alone (inverse probability weighting), scaled to the
    whole population the pilot stands for."""
    e = sum(t) / len(t)
    saved = 0.0
    for pi, ti, yi, s in zip(policy, t, y, salary, strict=True):
        if not pi:
            continue
        cost_of_exit = replacement_share * s
        # resignations without the plan (control arm, weighted) minus with it (treated arm, weighted)
        saved += cost_of_exit * ((yi / (1 - e)) if not ti else -(yi / e))
    return saved - plan_cost * sum(policy)


def break_even_effect(salary: float, replacement_share: float = REPLACEMENT_SHARE,
                      plan_cost: float = PLAN_COST) -> float:
    """Reduction in the probability of resigning a plan must achieve for this salary to pay back (positive number)."""
    return plan_cost / (replacement_share * salary)
