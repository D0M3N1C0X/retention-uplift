# Method

How every number in the report is produced, in the order the pipeline runs (`python3 -m retention_uplift all`).
Standard library only; every random draw has a seed fixed before any result was seen.

## 1. The organisation

`data/org_snapshot.csv` is the 3,443 employees active on 30 June 2026 in the synthetic organisation of
[hr-people-analytics](https://github.com/D0M3N1C0X/hr-people-analytics) (commit `e525ba3`), with the columns a
retention model may use. It is shared with the rest of the portfolio, so pay, levels and engagement agree with the
attrition model, the pay-transparency kit and the workforce plan.

## 2. The pilot and its hidden truth (`simulate.py`)

Each person gets two potential outcomes, resigning within twelve months without and with the stay plan, from one
uniform draw, so the two are coupled as they would be in a real person. Baseline risk and the plan's effect are
written on the log-odds scale; the planted drivers and effects are in [data/README.md](../data/README.md). The
intercept is set by bisection so that average baseline risk is 14%.

The plan is offered to half of each department by complete randomisation. `pilot.csv` holds what a real team would
see; `truth.csv` holds the two probabilities, the effect, the segment (persuadable, sure thing, lost cause, sleeping
dog) and the mechanism. **Models never read `truth.csv`**; tests, the evaluation and the report do.

## 3. The six rules (`learners.py`)

| Rule | Fitted on | Score |
|---|---|---|
| Risk model | control arm, ridge-penalised logistic regression (Newton) | probability of resigning |
| T-learner | one logistic regression per arm | difference of the two |
| X-learner | imputed effects per arm, ridge regression, blended by the share treated (Künzel et al., 2019) | blended effect |
| Uplift forest | honest trees: splits on one half, effects on the other (Wager and Athey, 2018) | mean leaf effect |
| Pre-named segments | effect per segment named before the pilot, shrunk to the mean with a prior of 30 | segment effect |
| Risk x segment response | risk model times the segment's relative effect | resignations prevented |

The segments come from last year's exit reasons (career progression, pay, engagement) with round cut-offs a team
would choose: two years since promotion, 0.90 of band, engagement below 50 and 75 or above. They are deliberately
not the generator's own thresholds, which no real team would know.

## 4. Scoring a rule (`evaluate.py`, `analysis.py`)

Every rule is cross-fitted in five folds stratified by arm: nobody is scored by a model that saw them. A rule treats
the share of people with the highest score (20% in the headline).

- **From the pilot**, as a real team can: resignations prevented against treating nobody, by inverse probability
  weighting, with the standard error of a mean of per-person contributions; the Qini curve and coefficient.
- **Against the truth**, as only a simulation can: expected resignations under the rule from the true
  probabilities, as a share of what the oracle (ranking by true effect) prevents; Spearman agreement with the true
  effect; how many persuadables and lost causes it picks.

## 5. Economics (`economics.py`)

A plan pays for a person when the reduction in their probability of resigning times the cost of a resignation exceeds
the plan's cost. The cost of a resignation is 21% of salary (Boushey and Glynn, 2012) and a plan costs €600; both are
assumptions, and the report shows a grid of three by three.

## 6. Pilot size (`power.py`)

The whole exercise is repeated on simulated pilots of 1,000, 3,443, 10,000 and 30,000 people (30, 30, 12 and 6
pilots, fixed in advance), drawn with replacement from the organisation. The *information ceiling* ranks people by
their effect averaged over what no file records (outside option and effect noise, 100 draws): the best any rule on HR
data can do. Slow, so `reports/power.json` is committed and not recomputed in CI.

**Keeping the winner (`choosing.py`).** On further simulated pilots of 1,000, 3,443 and 10,000 people (100, 100 and 20,
fixed in advance, with seeds of their own), all six rules are scored at 20% of offers as the browser tool scores them,
and the one with the most resignations prevented *on the pilot* is kept. The truth then says what it delivers, against
the rules named beforehand. Also slow, so `reports/choosing.json` is committed.

## 7. The confirmatory wave (`followup.py`)

The rule is fitted once on the whole first pilot and picks its 20%. A second wave offers the plan to half of those
people at random; each person offered takes it up with probability 0.73 (an assumption; 0.60 and 0.90 are shown too),
and the plan acts only on those who do. Outcomes are drawn again with seeds 2027 to 2226, fixed before any wave was
run.

- **Intention to treat**: resignations among those offered minus those not offered, with a normal-approximation
  interval. A wave *confirms* the plan when the upper end of that interval is below zero.
- **Complier effect**: intention to treat divided by the share of those offered who took the plan up (Wald
  estimator). With random offers and no effect on those who decline, it is the effect of receiving the plan.
- **People needed**: per arm, for 80% power at 5% two-sided, from the mean rates over the waves.

The first pilot's reading of the effect among the rule's own picks is reported next to the waves: the same data chose
the people and measured them, which is why it overstates.

## 8. Take-up in the first pilot (`takeup.py`, `compliance.py`)

`takeup.follow` (seed 2027, its own generator, so the pilot's draws are untouched) gives each person a take-up type
from a logistic model, so that, unlike the confirmatory wave's random 73%, those who decline differ from those who
accept (engagement, stuck performer, offer in hand). Nobody in the control arm can get the plan:
one-sided non-compliance. `compliance.run` reports four readings:

| Reading | Formula | What it estimates |
|---|---|---|
| Intention to treat | rate(offered) − rate(not offered) | The effect of the offer |
| Per protocol | rate(took it up) − rate(not offered) | Nothing causal: takers are selected |
| As treated | rate(took it up) − rate(everyone else) | Nothing causal, and the decliners' higher risk is added |
| Complier average causal effect | intention to treat ÷ take-up rate | The effect on those who take it up (Angrist, Imbens and Rubin, 1996) |

The interval of the ratio is the delta method (`compliance.wald`): `Var(a/b) ≈ Var(a)/b² + a² Var(b)/b⁴ −
2a Cov(a, b)/b³`, with the covariance of outcome and take-up in the offered arm. A test checks its coverage on 200
simulated trials.

## 9. Timing (`timing.py`)

`takeup.follow` also gives each leaver a month: `1 + floor(12 u^2.5)` with an offer in hand, `1 + floor(12 u^1.2)`
otherwise. A lost cause who takes the plan up leaves up to three months later in proportion to the plan's effect on
them; a sleeping dog leaves in months 2 to 12. `timing.run` reads the observed months: cumulative exits by month per
arm (nobody is censored before month 12), restricted mean months employed out of twelve (a leaver in month *m* counts
*m* − 0.5), their difference between the arms with a bootstrap interval (1,000 resamples within arm, seed 7), and its
split into exits prevented (difference in exit rates × the control leavers' average months lost) and exits delayed
(the rest).

## 10. Fairness (`fairness.py`)

`fairness.run` reads gender, which is never a model input, and age, which is one: age is a known driver of leaving, and the
audit shows what using it does to the people it leaves out. The browser tool leaves age out by default. For each rule and group: the share chosen, and the
share of the group's true persuadables chosen (equal opportunity, Hardt, Price and Srebro, 2016). For the risk model
and the recommended rule, a parity version chooses the same share of every group by ranking within it
(`fairness.top_within`), and the change in true resignations prevented is its price.

## 11. The model card and the brief (`model_card.py`, `brief.py`)

Both are generated from the three JSON files and the pilot, so they cannot disagree with the report. The brief is
rendered to a one-page A4 PDF by `tools/render_brief.py` (Playwright and Chromium, run by hand); the SHA-256 of the
HTML it was rendered from is committed beside it and a test fails if they drift apart.

## 12. The browser tool (`web/`)

The page runs the six rules on a team's own pilot file, in the browser, with the segments the team names. `compare.py`
is its Python twin:

- **Folds without a draw**: within each arm, in file order, the i-th person goes to fold i mod 5.
- **The yardstick is highest risk first.** Each other rule is compared with it person by person, so the noise they share
  cancels; the five p-values at a share are Holm-adjusted. Intervals treat the scores as given, as in section 4.
- **Net value** is the annual pay of the resignations prevented times the cost of one, minus the offers.
- **Were the groups alike?** Every column known before the pilot is compared between the arms (a z-test per number or
  category, Holm-adjusted). A difference beyond chance means the offer was not random or the column came after it.
- **Who would be chosen**: averages and shares among the chosen against everyone, groups under ten left out. The page and
  its workbook never list or rank people.

`web/learners.js` draws its random numbers as Python does (Mersenne Twister, `random.sample`), so the forest has the same
trees. `tests/js/check_engine.mjs` checks about 4,000 numbers between the two on every change, and
`tests/js/check_report.mjs` the Excel workbook. What the page quotes from the simulations is `web/evidence.json`,
written from `reports/power.json` and `reports/choosing.json`.

## 13. What CI checks

Lint, the unit tests on Python 3.10, 3.12 and 3.13, the browser engine against Python, then the whole pipeline from
the seed, failing if any committed output in `data/`, `reports/`, `docs/model_card.md` or `deliverables/brief.html`
changes. Results are rounded to ten significant digits because Python 3.12 changed how `sum()` adds floats.
