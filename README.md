<a href="https://d0m3n1c0x.github.io/retention-uplift/tool/"><img src="site-assets/cover.svg" alt="Whom would a stay plan keep? 115 of 3,443 people leave without it and stay with it." width="100%"></a>

# Who to keep, not who will leave

<p align="center">
  <a href="reports/findings.md"><b>Read the report</b></a> ·
  <a href="deliverables/brief.pdf">One-page brief</a> ·
  <a href="https://d0m3n1c0x.github.io/retention-uplift/tool/">Run it on your own pilot</a> ·
  <a href="docs/model_card.md">Model card</a> ·
  <a href="data/README.md">What the generator hides</a>
</p>

<p align="center">
  <a href="https://github.com/D0M3N1C0X/retention-uplift/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/D0M3N1C0X/retention-uplift/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://github.com/D0M3N1C0X/retention-uplift/actions/workflows/codeql.yml"><img alt="CodeQL" src="https://github.com/D0M3N1C0X/retention-uplift/actions/workflows/codeql.yml/badge.svg"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-0071e3">
  <img alt="No dependencies" src="https://img.shields.io/badge/dependencies-none-5e5ce6">
  <img alt="MIT licence" src="https://img.shields.io/badge/licence-MIT-6e6e73">
</p>

<p align="center"><sub>Runs on <b>Velatura</b>, the fictional company this portfolio's HR projects share: 4,000 people in Milan, Kraków, Munich and Barcelona, one employee file, one org chart (<a href="https://github.com/D0M3N1C0X/hr-people-analytics/tree/main/data#org---the-organisation-the-portfolio-shares">the register</a>). <a href="https://d0m3n1c0x.github.io/cases/one-organisation.html">Read them as one story</a>.</sub></p>

An attrition model answers *who will leave*. A retention budget needs a different answer: **for whom does an
intervention change the outcome**. The people most likely to resign are often the ones nothing will keep, and a
conversation can unsettle someone who was staying. This repository builds that second answer end to end, uplift
modelling on a randomised pilot, and checks every model against a truth that only a simulation can hold.

> **The data is synthetic.** A randomised *stay plan* pilot is simulated on the 3,443 active employees of the
> synthetic organisation in [hr-people-analytics](https://github.com/D0M3N1C0X/hr-people-analytics). Each person's
> true response is hidden in `data/truth.csv`; the models never read it.

<!-- portfolio-status:start · generated from d0m3n1c0x.github.io/map/portfolio.json by tools/map.py; edit there, not here -->
> **Status: synthetic demo.** Every model is scored against an effect known only because it is simulated. It has not been run on a real pilot, and it is not meant to decide about one person. Last checked: 21 December 2026.
<!-- portfolio-status:end -->

## Install and quickstart

```bash
pip install retention-uplift
```

The public API is the learners and the evaluation arithmetic, re-exported from
`retention_uplift`: [docs/api.md](docs/api.md) is the contract, and
[docs/quickstart.md](docs/quickstart.md) goes from a pilot CSV to a verdict in
five minutes. The simulation and report modules are the case study, not a
promised interface.

## What it finds

| | |
|---|---|
| **The plan cuts resignations from 14.6% to 11.0%** in the pilot (−3.7 points, 95% interval −5.9 to −1.4); the true effect is −2.9. | **Offering it to everyone loses about €1.2 million**: at 21% of salary per resignation and €600 per plan, the average effect is far below the 7.9 points the median salary needs. |
| **Only 115 of 3,443 people are persuadable**: they leave without the plan and stay with it. 373 leave whatever happens. | **The risk model sends 147 of its 689 plans to lost causes** and finds 44 persuadables; a rule that knew everyone's effect would find 79. |
| **At this organisation's size, uplift models lose to the risk score.** Over 30 simulated pilots: risk model 55% of the oracle, uplift forest 46%, T-learner 45%. | **Risk times the response of a few pre-named segments wins** (57%, better than risk in 20 of 30 pilots), and the uplift forest only overtakes everything at 30,000 people (66%). |
| **The information is there**: the best rule on what an HR file records reaches 90% of the oracle. A single pilot is too small to learn it. | **This pilot flatters every rule**, the oracle included: it estimates 31 resignations prevented per 1,000 where the truth is 20. Confirm before scaling. |
| **The pilot oversells its own picks**: among the 689 people the rule chooses it reads the effect as −11.4 points; the truth is −6.2. | **A confirmatory wave of those 689, with 73% take-up, confirms the effect in only 52 of 200 simulations.** 80% power needs 1,817 people per arm: confirm wider, and raise take-up first. |
| **Comparing those who took the plan up with the control arm reads −4.9 points; the truth is −3.0.** When take-up depends on who people are (73% here), takers would have stayed more often anyway. The offer's effect divided by take-up reads −3.3. | **The plan delays exits as well as preventing them**: 0.21 more months worked per person offered (truth 0.19), a fifth of it from resignations that still happen, later. Without it, 44% of resignations come in the first three months: offer it early. |
| **Keeping the method that looks best on the pilot backfires**: over 100 simulated pilots the winner of six promises 14.7 resignations prevented per 1,000 and delivers 10.1; naming risk x segment beforehand delivers 10.9. | **Plain risk is hard to beat at this size**: 10.8 per 1,000 against 10.9 for risk x segment. In those 100 pilots a method beat it clearly once, and that win was false. |
| **Choosing the same share of women and men costs nothing**: the recommended rule prevents 1.5% more resignations with parity than without. | **Risk-led rules pass over older people the plan would keep**, but there are only 12 of them: an audit by group needs groups large enough to read. |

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
before), choose up to three segments and a method named in advance, and get:

- whether the two groups were alike before the offer, as random assignment should give;
- the average effect, and the effect by segment with Holm-adjusted p-values;
- **the six methods compared** at any share of offers, each with its interval and tested against simply starting from the
  highest risk, and what the simulations say about pilots of that size;
- resignations prevented and net value for each share, and who the method would choose, by sex and age too;
- **an Excel workbook** of all of it, where changing the two costs updates every net value. Group figures only: it never
  lists or ranks people.

The file never leaves the computer. The page's engine gives the Python package's answers, down to the same hundred trees
in the forest, and CI checks it on every change. Open it locally with
`python3 -m http.server -d web` and go to `localhost:8000`.

## What is in the repository

| For | Read |
|---|---|
| The head of HR | [`deliverables/brief.pdf`](deliverables/brief.pdf): the decision on one page |
| A people analyst | [`reports/findings.md`](reports/findings.md), [`docs/method.md`](docs/method.md), the package in [`retention_uplift/`](retention_uplift/) |
| Whoever answers for the system under the AI Act | [`docs/model_card.md`](docs/model_card.md), generated from the code |
| The team that runs it next | [`docs/playbook.md`](docs/playbook.md) and the [`templates/`](templates/): protocol, data request, manager guide, decision record |

## Run it

```bash
python3 -m unittest discover -s tests   # 61 tests, a few seconds
node tests/js/check_engine.mjs          # the browser engine against Python
node tests/js/check_report.mjs          # the Excel workbook
python3 -m retention_uplift all         # simulate, analyse, follow up, report: under a minute
python tools/render_brief.py            # the brief's PDF (needs Playwright and Chromium)
python3 -m retention_uplift power       # the pilot-size Monte Carlo: about ten minutes
python3 -m retention_uplift choosing    # what keeping the best-looking method costs: about five minutes
```

No dependencies. Python 3.10 or later. Every number in the report, the model card and the brief is read from
the JSON files in `reports/`; CI regenerates everything and fails if a
committed output changes.

## Limits

The effects are invented to make the problem realistic, not estimated from any real programme. One intervention,
one twelve-month horizon; full take-up in the first pilot and an assumed 73% in the confirmatory wave. The cost of a resignation and of a plan are assumptions, shown as a grid.
See the [report](reports/findings.md#limits).

## Licence

MIT. Synthetic data, free to reuse.

<!-- portfolio-map:start · generated from d0m3n1c0x.github.io/map/portfolio.json by tools/map.py; edit there, not here -->
## Part of one system

<a href="https://d0m3n1c0x.github.io/map/#map-retention-uplift"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://d0m3n1c0x.github.io/map/img/retention-uplift-dark.svg">
  <img alt="Map of the portfolio with retention-uplift highlighted: takes from hr-people-analytics; gives to nothing, it is where the chain ends." src="https://d0m3n1c0x.github.io/map/img/retention-uplift-light.svg" width="100%">
</picture></a>

**On its own:** Uplift modelling on a simulated randomised pilot, checked against a truth only a simulation holds: which rule picks the people a stay plan changes, what one pilot overstates, and how large the confirmatory wave must be.
**In the system:** It takes the 3,443 active people of the shared organisation and turns the attrition study's question, who leaves, into the one a budget needs: whom an intervention keeps.

| | |
|---|---|
| **Takes from** | [hr-people-analytics](https://github.com/D0M3N1C0X/hr-people-analytics) (employee file) |
| **Gives to** | the reader: it is where the chain ends |

[See the whole map →](https://d0m3n1c0x.github.io/map/) · every arrow checked against the code
<!-- portfolio-map:end -->
