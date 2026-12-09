# Data

All synthetic. No real employee appears anywhere in this repository.

| File | Rows | What it is | Who may read it |
|---|---:|---|---|
| `org_snapshot.csv` | 3,443 | The employees active on 30 June 2026 in the synthetic organisation of [hr-people-analytics](https://github.com/D0M3N1C0X/hr-people-analytics) (commit `e525ba3`, `data/employees.csv`), with the columns a retention model may use | Everyone |
| `pilot.csv` | 3,443 | The same people, who was offered the stay plan at random in July 2026 (`treated`) and who resigned in the following twelve months (`left_12m`) | Models |
| `truth.csv` | 3,443 | What no real pilot shows: each person's probability of resigning without and with the plan, the effect, the segment and the mechanism | Tests, evaluation, report - never models |

Regenerate with `python3 -m retention_uplift.simulate` (seed `2026`, fixed before any result was seen). The output is
byte-identical on every run; a test checks it.

## The stay plan

A structured stay conversation with the manager, a written development plan and a pay review, offered to half the
people in each department at random. Twelve-month voluntary resignation is the outcome.

## What is planted

Baseline risk of resigning within twelve months, on the log-odds scale, with an intercept set so that the average is
**14%** (the organisation's voluntary turnover is 13.6%):

| Driver | Effect |
|---|---:|
| Each 10 points of compa-ratio below 0.92 (capped at 20) | +0.9 |
| Each engagement point above 60 | −0.035 |
| More than 30 months since the last promotion | +0.5 |
| Tenure under 18 months / over 84 months | +0.6 / −0.4 |
| Fixed-term contract | +0.5 |
| Customer Service | +0.3 |
| Unobserved outside option, standard deviation | 0.8 |

Effect of the stay plan on the same scale (negative = fewer resignations):

| Who | Effect | Why |
|---|---:|---|
| Everyone | −0.15 | A conversation helps a little |
| Stuck performers: rated 3 or better and more than 30 months since promotion | −1.10 more | The development plan answers what they are missing |
| Underpaid: compa-ratio below 0.92 | −0.50 more | The pay review helps, but its budget is small |
| Settled veterans: engagement 75 or more and four years or more | +0.70 | The conversation prompts them to look at the market |
| Already gone: engagement below 45 | none at all | Nothing in the plan changes a decision already taken |
| Anyone whose outside option is above one standard deviation | a quarter of the above | An offer in hand, which no HR file records |
| Individual noise, standard deviation | 0.15 | |

The two potential outcomes share one random draw per person, which is what lets `truth.csv` name each person's
segment: **persuadable** (leaves without the plan, stays with it), **sure thing** (stays either way), **lost cause**
(leaves either way) and **sleeping dog** (stays without the plan, leaves because of it).

On this seed the average effect is **−2.9 points** (14.0% to 11.1%). The pilot's own difference between the arms is
**−3.7 points** (14.6% against 11.0%), with a standard error of 1.1: the pilot reads the effect about two thirds of a
standard error too strong. That is what one pilot looks like, and the report shows the spread over many.

All these numbers are invented to make the problem realistic. They are not estimates of any real programme.
