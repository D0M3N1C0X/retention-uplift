# Who to keep, not who will leave

<p align="center">
  <a href="reports/findings.md"><b>Read the report</b></a> ·
  <a href="data/README.md">What the generator hides</a> ·
  <a href="retention_uplift/">The package</a>
</p>

<p align="center">
  <a href="https://github.com/D0M3N1C0X/retention-uplift/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/D0M3N1C0X/retention-uplift/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-0071e3">
  <img alt="No dependencies" src="https://img.shields.io/badge/dependencies-none-5e5ce6">
  <img alt="MIT licence" src="https://img.shields.io/badge/licence-MIT-6e6e73">
</p>

An attrition model answers *who will leave*. A retention budget needs a different answer: **for whom does an
intervention change the outcome**. The people most likely to resign are often the ones nothing will keep, and a
conversation can unsettle someone who was staying. This repository builds that second answer end to end, uplift
modelling on a randomised pilot, and checks every model against a truth that only a simulation can hold.

> **The data is synthetic.** A randomised *stay plan* pilot is simulated on the 3,443 active employees of the
> synthetic organisation in [hr-people-analytics](https://github.com/D0M3N1C0X/hr-people-analytics). Each person's
> true response is hidden in `data/truth.csv`; the models never read it.

## What it finds

| | |
|---|---|
| **The plan cuts resignations from 14.6% to 11.0%** in the pilot (−3.7 points, 95% interval −5.9 to −1.4); the true effect is −2.9. | **Offering it to everyone loses about €1.2 million**: at 21% of salary per resignation and €600 per plan, the average effect is far below the 7.9 points the median salary needs. |
| **Only 115 of 3,443 people are persuadable**: they leave without the plan and stay with it. 373 leave whatever happens. | **The risk model sends 147 of its 689 plans to lost causes** and finds 44 persuadables; a rule that knew everyone's effect would find 79. |
| **At this organisation's size, uplift models lose to the risk score.** Over 30 simulated pilots: risk model 55% of the oracle, uplift forest 46%, T-learner 45%. | **Risk times the response of a few pre-named segments wins** (57%, better than risk in 20 of 30 pilots), and the uplift forest only overtakes everything at 30,000 people (66%). |
| **The information is there**: the best rule on what an HR file records reaches 90% of the oracle. A single pilot is too small to learn it. | **One pilot overstates what any rule will deliver**, the oracle included: it estimates 31 resignations prevented per 1,000 where the truth is 20. Confirm before scaling. |

**On a real trial** ([Trip.com's hybrid-work experiment](https://doi.org/10.1038/s41586-024-07500-2), 1,612
people, published subgroup results): offering hybrid work to non-managers only would have prevented as many quits as
offering it to everyone, but none of the three subgroup findings survives a Holm correction. With about 97 quits, the
paper's few pre-named groups are the right method; a forest would have nothing to learn from.

![A model learns who to treat only when the pilot is large](reports/figures/02_pilot_size.svg)

## The models

All standard library, all cross-fitted (nobody is scored by a model that saw them):

| Model | What it is |
|---|---|
| Risk model | Penalised logistic regression on the control arm: the usual attrition score |
| T-learner | One logistic regression per arm; effect = difference |
| X-learner | Künzel et al. (2019): imputed individual effects, regressed per arm and blended |
| Uplift forest | Honest causal forest after Wager and Athey (2018): splits chosen on one half, effects estimated on the other |
| Pre-named segments | The pilot's effect in segments named before it from exit reasons, shrunk to the mean |
| Risk x segment response | Individual risk times the segment's relative effect |

Each is judged two ways: by inverse probability weighting on the pilot (what a real HR team can compute) and against
the generator's truth (what only a simulation can). A Monte Carlo over pilots of 1,000 to 30,000 people shows when a
flexible model becomes worth it.

## Try it on your own pilot

[`web/`](web/) is a page an HR team opens in the browser: load the pilot (offered 1/0, resigned 1/0, anything known
before), choose up to three segments named in advance, and get the average effect, the effect by segment with
Holm-adjusted p-values, and resignations prevented and net value for each share of offers. The file never leaves the
computer; the page's engine is held to the Python package's answers on every change. Open it locally with
`python3 -m http.server -d web` and go to `localhost:8000`.

## Run it

```bash
python3 -m unittest discover -s tests   # 27 tests, under a second
node tests/js/check_engine.mjs          # the browser engine against Python
python3 -m retention_uplift all         # simulate, analyse, report: a few seconds
python3 -m retention_uplift power       # the pilot-size Monte Carlo: about ten minutes
```

No dependencies. Python 3.10 or later. Every number in the report is read from `reports/results.json` and
`reports/power.json`; CI regenerates everything and fails if a committed output changes.

## Limits

The effects are invented to make the problem realistic, not estimated from any real programme. One intervention,
one twelve-month horizon, perfect compliance. The cost of a resignation and of a plan are assumptions, shown as a grid.
See the [report](reports/findings.md#limits).

## Licence

MIT. Synthetic data, free to reuse.
