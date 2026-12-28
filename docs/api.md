# Public API

`pip install retention-uplift`, Python 3.10+, no dependencies. Everything below
is re-exported from `retention_uplift` and covered by `tests/test_api.py`.
Anything not listed here (simulation, report, brief, model card generation) is
internal to the case study and may change in any release.

## The data contract

- `X`: a list of rows, each row a list of floats, one per feature, measured
  **before** the pilot. Encode categories yourself; the learners see numbers.
- `t`: 1 if the person was offered the plan, 0 otherwise. Randomised, with a
  known share: the evaluation arithmetic assumes it.
- `y`: 1 if the person resigned inside the horizon, 0 otherwise.

Effects are differences in resignation probability, treated minus control, so a
**negative** effect is good: the plan prevents resignations. Rules therefore
treat the *lowest* scores first (`treat_top(..., ascending=True)`, the default).

## Learners

Each has `fit(X, t, y)` returning itself, then `effect(X)` (or `risk(X)` for the
risk model), one score per row.

| Name | What it is |
|---|---|
| `RiskModel(l2=1.0)` | Penalised logistic regression on the control arm: who will leave. `risk(X)`, not `effect(X)`. |
| `TLearner(l2=1.0)` | One logistic regression per arm; effect is the difference. |
| `XLearner(l2=1.0, l2_effect=50.0)` | Kunzel et al. (2019): imputed individual effects, regressed per arm and blended. |
| `UpliftForest(n_trees=100, max_depth=4, min_leaf=40, n_bins=12, mtry=None, prior=10.0, seed=7)` | Honest causal forest after Wager and Athey (2018). |
| `SegmentLearner(prior=30.0, segment=None)` | The pilot's effect in pre-named segments, shrunk to the mean. Feature contract below. |
| `RiskTimesResponse(l2=1.0, prior=30.0, segment=None)` | Individual risk times the segment's relative effect: the rule this repository recommends at pilot scale. Feature contract below. |

**Feature contract for the segment rules.** Pass `segment`, a function from a row
to a segment (any hashable value), to use your own. Without it `SegmentLearner` and
`RiskTimesResponse` read the first four columns as `compa_ratio`,
`engagement_score` (0-100), `tenure_months`, `months_since_promotion`, in that
order, and cut segments at two years since promotion, 0.90 of band, and
engagement below 50 / 50-74 / 75+. Name your segments before looking at
outcomes.

## Evaluation

| Name | What it returns |
|---|---|
| `cross_fit(make, X, t, y, k=5, seed=11, method="effect")` | Out-of-fold scores: nobody is scored by a model that saw them. `make` is a zero-argument factory. Use `method="risk"` for `RiskModel`. |
| `compare_methods(X, segments, t, y, salary=None, shares=...)` | The six methods on one pilot, cross-fitted: for each, its Qini coefficient and, per share of offers, resignations prevented (`prevented`, `se`), the paired difference from highest risk first (`gain`, `gain_se`, `p`, `p_holm`) and the annual pay of the resignations prevented (`pay`, `pay_se`). `segments` is one hashable value per person. What the browser tool runs. |
| `folds(t, k=5, seed=11)` | Fold number per person, stratified by arm. |
| `treat_top(scores, share, ascending=True)` | 1/0 policy treating the top `share` by score (lowest first by default). |
| `ipw_prevented(policy, t, y)` | Resignations prevented per person against treating nobody, and its standard error, estimated from the randomised pilot alone. |
| `ipw_exits(policy, t, y, share_treated=None)` | Estimated resignation rate under the policy. |
| `qini(scores, t, y, points=20, ascending=True)` | Qini curve: cumulative prevented per head by share treated. |
| `qini_coefficient(curve)` | Area between the curve and random targeting. |
| `diff_ci(t, y)` | Average effect of the offer: estimate, standard error, 95% interval. |
| `holm(pvalues)` | Holm-adjusted p-values, for the segments you named in advance. |

## Economics

| Name | What it returns |
|---|---|
| `break_even_effect(salary, replacement_share=0.21, plan_cost=600.0)` | The reduction in resignation probability a plan must achieve for that salary to pay back. |
| `net_value(policy, effect, salary, replacement_share=0.21, plan_cost=600.0)` | Savings minus cost of a policy, given each person's effect. |
| `ipw_net_value(policy, t, y, salary, ...)` | The same, estimated from the pilot alone. |

The defaults are assumptions, not constants of nature: a resignation at 21% of
salary (Boushey and Glynn 2012) and a plan at 600 euros. Pass your own, and
show the grid.

## Versioning

Semantic versioning from 0.4.0. The names above, their signatures and the sign
convention are the promise; a breaking change to them is a major version (or,
while 0.x, a minor version called out in the changelog). Internal modules carry
no promise.
