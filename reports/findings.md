# Who to keep, not who will leave

*Synthetic data throughout: a simulated, randomised stay-plan pilot on the 3,443 active employees of the synthetic
organisation in [hr-people-analytics](https://github.com/D0M3N1C0X/hr-people-analytics). The generator hides each
person's true response; the models never see it, and this report uses it to check them.*

## The question

An attrition model ranks people by how likely they are to resign. A retention budget needs a different ranking: by
how many resignations an intervention *prevents*. The two differ wherever the people most likely to leave are the
ones nothing will keep, or where the conversation itself unsettles someone who was staying.

The pilot: half of each department was offered a **stay plan** (a stay conversation with the manager, a development
plan and a pay review) at random in July 2026; resignations were counted over the following twelve months.

## What the pilot shows on average

Resignations were **11.0%** with the stay plan and **14.6%** without:
**-3.7 points**, 95% interval -5.9 points to -1.4 points. The true average
effect in the generator is **-2.9 points**, inside the interval: this pilot reads the effect about
0.7 standard errors too strong, which is ordinary luck.

Treating everyone does not pay. At 21% of salary per resignation and
€600 per plan, offering the plan to all 3,443 people costs **€1,217,448** more
than it saves. The median salary needs the plan to cut the probability of resigning by
**7.9 points** to pay back; the average cut is
2.9. Whether the plan is worth running depends entirely on who receives it.

## Who is who, in truth

| Segment | People | What it means |
|---|---:|---|
| Sure thing | 2,949 | Stays with or without the plan |
| Lost cause | 373 | Leaves with or without it |
| Persuadable | 115 | Leaves without it, stays with it |
| Sleeping dog | 6 | Stays without it, leaves because of it |

Only persuadables are worth a plan, and they are 3.3% of the organisation. A
rule is good to the extent that it finds them and avoids the lost causes.

![Who gets the stay plan](figures/01_who_gets_the_plan.svg)

The risk model does what it is built for: its ranking agrees with the true risk (Spearman
0.57). That is the problem. Asked to pick 20%, it sends **147**
plans to lost causes and finds **44** persuadables; the oracle, which knows
each person's effect, finds 79.

## Six rules, one pilot

Each rule ranks people by out-of-fold scores (five-fold cross-fitting: nobody is scored by a model that saw them) and
treats the top 20%. "Share of oracle" is the share of the oracle's prevented resignations the rule achieves.

| Rule | Share of oracle | Rank agreement with true effect | Prevented per 1,000, estimated from the pilot | Prevented per 1,000, true | Persuadables chosen | Lost causes chosen |
|---|---:|---:|---:|---:|---:|---:|
| Risk model | 55% | 0.37 | 20.9 ± 7.6 | 11.2 | 44 | 147 |
| T-learner | 48% | 0.25 | 18.0 ± 6.6 | 9.7 | 40 | 109 |
| X-learner | 46% | 0.30 | 13.4 ± 6.4 | 9.4 | 37 | 102 |
| Uplift forest | 59% | 0.43 | 15.1 ± 7.2 | 12.0 | 53 | 125 |
| Pre-named segments | 60% | 0.51 | 17.5 ± 7.3 | 12.1 | 53 | 128 |
| Risk x segment response | 61% | 0.46 | 18.0 ± 7.3 | 12.3 | 45 | 136 |
| Oracle (truth) | 100% | 1.00 | 31.4 ± 6.8 | 20.2 | 79 | 89 |

On this pilot, the honest uplift forest (59%), the pre-named segments
(60%) and the risk score combined with the segments' response
(61%) edge out the risk model (55%); the T-learner
(48%) and X-learner (46%) do worse than the risk model.
One pilot cannot rank rules that close, which is why the next section repeats the exercise on many.

![This pilot overstates what every rule prevents](figures/03_pilot_says_truth_says.svg)

Every estimate from the pilot sits above the truth.
Most of it is this pilot's luck: even the oracle, whose ranking owes nothing to the pilot, is estimated at
31 prevented per 1,000 against a true 20. Every
interval is wide, about ±14 per 1,000, so a team that reads the point estimate will
scale up a programme that looks better than it is, and one that learns a rule and measures it on the same pilot adds
selection on top of luck. **A targeting rule chosen on one pilot needs a second, confirmatory wave before it is
rolled out.**

## How large must a pilot be?

The same exercise on simulated pilots of several sizes, drawn from organisations like this one. The *information
ceiling* is the best any rule can do with what an HR file records: everyone's true effect averaged over what no file
holds (an offer in hand, individual noise).

![A model learns who to treat only when the pilot is large](figures/02_pilot_size.svg)

| Pilot size | Pilots | Risk model | T-learner | Uplift forest | Pre-named segments | Risk x segment | Information ceiling | Forest beats risk | Risk x segment beats risk |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 30 | 49% | 41% | 35% | 48% | 48% | 90% | 0 / 30 | 17 / 30 |
| 3,443 | 30 | 55% | 45% | 46% | 56% | 57% | 90% | 3 / 30 | 20 / 30 |
| 10,000 | 12 | 57% | 49% | 56% | 58% | 60% | 90% | 6 / 12 | 10 / 12 |
| 30,000 | 6 | 58% | 57% | 66% | 60% | 63% | 90% | 6 / 6 | 6 / 6 |

At this organisation's size, **30 simulated pilots** give the risk model
55% of the oracle on average, the uplift forest 46%
and the risk score times the segments' response 57%, against a ceiling
of 90%. The information is in the data; a pilot of 3,443 people with
roughly 441 resignations is too small for a flexible model to find it. At
30,000 people the forest reaches 66%.

**What that means in practice.** A single organisation of a few thousand should not train a black-box uplift model on
one pilot. It should keep its risk model, name a few segments before the pilot from what exit interviews already
say (here: time since promotion, pay against band, engagement), measure the plan's effect in each, and drop the
segments where the plan does nothing. Pooling pilots across years or entities is what makes a forest worth it.

## The segments, as the pilot measures them

| Segment, named before the pilot | People | Resignations without the plan | Effect, pilot | 95% interval | Effect, true |
|---|---:|---:|---:|---:|---:|
| <= 2 years since promotion, below 0.90 of band, engagement 50-74 | 329 | 32.5% | -14.1 points | -23.4 points to -4.8 points | -7.9 points |
| <= 2 years since promotion, below 0.90 of band, engagement < 50 | 127 | 35.7% | -13.2 points | -29.1 points to +2.7 points | -5.2 points |
| > 2 years since promotion, at or above 0.90 of band, engagement < 50 | 182 | 22.3% | -8.7 points | -19.8 points to +2.4 points | -4.0 points |
| <= 2 years since promotion, at or above 0.90 of band, engagement < 50 | 53 | 20.0% | -7.0 points | -26.8 points to +12.9 points | -3.2 points |
| > 2 years since promotion, below 0.90 of band, engagement < 50 | 60 | 30.0% | -6.7 points | -29.0 points to +15.6 points | -5.3 points |
| > 2 years since promotion, at or above 0.90 of band, engagement 50-74 | 827 | 13.6% | -4.8 points | -9.0 points to -0.5 points | -4.7 points |
| <= 2 years since promotion, at or above 0.90 of band, engagement 50-74 | 1,272 | 10.7% | -1.8 points | -5.1 points to +1.5 points | -1.1 points |
| > 2 years since promotion, at or above 0.90 of band, engagement 75+ | 58 | 0.0% | +3.6 points | -3.3 points to +10.4 points | -2.2 points |
| <= 2 years since promotion, at or above 0.90 of band, engagement 75+ | 514 | 5.7% | +3.6 points | -0.9 points to +8.1 points | +0.0 points |

2 of 9 segments have an interval that excludes zero: <= 2 years since promotion, below 0.90 of band, engagement 50-74 (-14.1 points); > 2 years since promotion, at or above 0.90 of band, engagement 50-74 (-4.8 points). The highly engaged lean the other way (+3.6 points, +3.6 points), with intervals that include zero. The
pilot also overstates the effect in most segments, the same luck seen in the average. A segment table from one pilot
is a short list of hypotheses, not a verdict.

## Does targeting make it pay?

Net value of treating 20% with the risk x segment rule, against treating everyone (true values), for three
replacement costs and three plan costs:

| Cost of a resignation | Plan at €300 | Plan at €600 | Plan at €1,200 |
|---|---:|---:|---:|
| 10% of salary | −€61,018 / −€628,923 | −€267,718 / −€1,661,823 | −€681,118 / −€3,727,623 |
| 21% of salary | €99,231 / −€184,548 | −€107,469 / −€1,217,448 | −€520,869 / −€3,283,248 |
| 40% of salary | €376,026 / €583,009 | €169,326 / −€449,891 | −€244,074 / −€2,515,691 |

Treating everyone loses money in 8 of 9 cells, and targeting beats it in 8. The
targeted rule saves money only when plans are cheap or resignations expensive; when a resignation costs 40% of salary
and a plan €300, treating everyone is the better buy, because almost anyone kept is worth more than the plan. The calculation ignores what money cannot count: a stay conversation is also good management.

## Who is chosen

| Rule | Women among those chosen | IT | PL | DE | ES |
|---|---:|---:|---:|---:|---:|
| Population | 50% | 31% | 34% | 22% | 14% |
| Risk model | 58% | 26% | 37% | 21% | 16% |
| Uplift forest | 56% | 30% | 33% | 21% | 15% |
| Risk x segment response | 59% | 27% | 35% | 22% | 16% |
| Oracle (truth) | 52% | 30% | 33% | 24% | 13% |

Every rule driven by risk chooses more women than their share of the organisation, while the oracle stays close to
it. Gender is never a model input; it enters through the drivers of risk, which fall more often on women here
(paid below 0.92 of band: 24% of women, 18% of men; Customer Service: 32% against 26%). Gender is kept for this
check only. A rule that allocates a benefit at work must be
explainable to the people it leaves out. The pre-named segments are; a forest needs the effort of a model card. Under
the EU AI Act, systems used to make decisions affecting work relationships are high-risk (Annex III, point 4); see the
[AI Act HR readiness kit](https://github.com/D0M3N1C0X/ai-act-hr-readiness-kit) for the questions a deployer has to
answer.

## Limits

- The effects are invented. The generator decides that stuck performers respond and engaged veterans do not; a real
  programme may work differently, which is the reason to run a pilot at all.
- One intervention, one horizon. Twelve-month resignation ignores when people leave and what the plan costs in
  manager time beyond the fixed figure.
- Randomisation is assumed perfect: everyone offered the plan received it, nobody left the pilot early.
- The cost figures are assumptions; the grid above is the only defence against them.
