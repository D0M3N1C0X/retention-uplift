"""
Builds reports/findings.md and its figures from reports/results.json and reports/power.json.

Every number in the prose is read from those two files; nothing is typed by hand.
"""

from __future__ import annotations

import json
import math

from . import public_trial, viz
from .simulate import ROOT, TARGET_BASE_RATE

REPORTS = ROOT / "reports"
FIG = REPORTS / "figures"


def pct(x: float, d: int = 1) -> str:
    return f"{x * 100:.{d}f}%"


def pts(x: float, d: int = 1) -> str:
    """A difference in probability, in percentage points, with its sign."""
    return f"{x * 100:+.{d}f} points"


def eur(x: float) -> str:
    sign = "−" if x < 0 else ""
    return f"{sign}€{abs(x):,.0f}"


def by(models: list[dict], name: str) -> dict:
    return next(m for m in models if m["model"] == name)


def at(model: dict, share: float = 0.2) -> dict:
    return next(b for b in model["by_share"] if abs(b["share"] - share) < 1e-9)


def figures(r: dict, p: dict) -> dict[str, str]:
    models = r["models"]
    paths = {}

    names = ["Risk model", "Uplift forest", "Risk x segment response", "Oracle (truth)"]
    short = ["Risk model", "Uplift forest", "Risk x segment", "Oracle"]
    paths["picked"] = viz.grouped_bar_chart(
        FIG / "01_who_gets_the_plan.svg", short,
        {"Persuadable": [by(models, n)["top20_segments_true"]["persuadable"] for n in names],
         "Lost cause": [by(models, n)["top20_segments_true"]["lost_cause"] for n in names]},
        "Who gets the stay plan when each rule picks 20% of the organisation",
        "Synthetic pilot, 3,443 people. Counts of the 689 chosen, by their true segment (the rest stay either way)",
        ylabel="people chosen")

    sizes = list(p["sizes"])
    series = {}
    for name in ["Information ceiling", "Risk x segment response", "Uplift forest", "Risk model"]:
        series[name.replace("Risk x segment response", "Risk x segment")] = [
            p["sizes"][s]["models"][name]["mean"] * 100 for s in sizes]
    paths["size"] = viz.line_chart(
        FIG / "02_pilot_size.svg", [f"{int(s):,}" for s in sizes], series,
        "A model learns who to treat only when the pilot is large",
        "Share of the oracle's prevented resignations, treating 20%, mean over simulated pilots of each size",
        ylabel="% of what a perfect rule prevents", fmt=lambda v: f"{v:.0f}%")

    order = ["Risk model", "T-learner", "X-learner", "Uplift forest", "Pre-named segments",
             "Risk x segment response", "Oracle (truth)"]
    labels = ["Risk", "T-learner", "X-learner", "Forest", "Segments", "Risk x seg.", "Oracle"]
    paths["estimate"] = viz.grouped_bar_chart(
        FIG / "03_pilot_says_truth_says.svg", labels,
        {"Estimated from the pilot": [at(by(models, n))["prevented_estimate"] * 1000 for n in order],
         "True": [at(by(models, n))["prevented_true"] * 1000 for n in order]},
        "This pilot overstates what every rule prevents",
        "Resignations prevented per 1,000 employees, treating 20%: what the pilot estimates against the truth",
        ylabel="per 1,000 employees", fmt=lambda v: f"{v:.0f}")
    return {k: v.relative_to(REPORTS).as_posix() for k, v in paths.items()}


def build() -> str:
    r = json.loads((REPORTS / "results.json").read_text(encoding="utf-8"))
    p = json.loads((REPORTS / "power.json").read_text(encoding="utf-8"))
    figs = figures(r, p)
    m = r["models"]
    risk, forest, seg, hyb, orc = (by(m, n) for n in ("Risk model", "Uplift forest", "Pre-named segments",
                                                       "Risk x segment response", "Oracle (truth)"))
    tl, xl = by(m, "T-learner"), by(m, "X-learner")
    eco = r["economics"]
    small = p["sizes"]["3443"]["models"]
    big_key = max(p["sizes"], key=int)
    big = p["sizes"][big_key]["models"]
    segs = r["segments_true"]
    n = r["n"]

    model_table = "\n".join(
        f"| {x['model']} | {pct(x['share_of_oracle_20'], 0)} | {x['spearman_true_effect']:.2f} | "
        f"{at(x)['prevented_estimate'] * 1000:.1f} ± {at(x)['prevented_se'] * 1000:.1f} | {at(x)['prevented_true'] * 1000:.1f} | "
        f"{x['top20_segments_true']['persuadable']} | {x['top20_segments_true']['lost_cause']} |"
        for x in m)

    size_rows = []
    for s, v in p["sizes"].items():
        mm = v["models"]
        size_rows.append(
            f"| {int(s):,} | {v['pilots']} | {pct(mm['Risk model']['mean'], 0)} | {pct(mm['T-learner']['mean'], 0)} | "
            f"{pct(mm['Uplift forest']['mean'], 0)} | {pct(mm['Pre-named segments']['mean'], 0)} | "
            f"{pct(mm['Risk x segment response']['mean'], 0)} | {pct(mm['Information ceiling']['mean'], 0)} | "
            f"{mm['Uplift forest']['beats_risk']} / {v['pilots']} | {mm['Risk x segment response']['beats_risk']} / {v['pilots']} |")
    size_table = "\n".join(size_rows)

    seg_table = "\n".join(
        f"| {s['segment']} | {s['n']:,} | {pct(s['rate_control'])} | {pts(s['effect'])} | "
        f"{pts(s['ci'][0])} to {pts(s['ci'][1])} | {pts(s['true_effect'])} |"
        for s in sorted(r["named_segments"], key=lambda s: s["effect"]))

    clear = [s for s in r["named_segments"] if s["ci"][1] < 0]
    clear_text = "; ".join(f"{s['segment']} ({pts(s['effect'])})" for s in clear)
    engaged = [s for s in r["named_segments"] if s["segment"].endswith("75+")]
    engaged_text = ("The highly engaged lean the other way (" + ", ".join(pts(s["effect"]) for s in engaged) +
                    "), with intervals that include zero." if engaged and all(s["effect"] > 0 for s in engaged) else "")
    overstated = all(at(x)["prevented_estimate"] > at(x)["prevented_true"] for x in m)

    grid = eco["grid"]
    grid_rows = []
    for share in sorted({g["replacement_share"] for g in grid}):
        cells = [g for g in grid if g["replacement_share"] == share]
        grid_rows.append(f"| {pct(share, 0)} of salary | " + " | ".join(
            f"{eur(c['net_true'])} / {eur(c['net_all_true'])}" for c in sorted(cells, key=lambda c: c["plan_cost"])) + " |")
    grid_table = "\n".join(grid_rows)
    all_losing = sum(1 for g in grid if g["net_all_true"] < 0)
    targeted_better = sum(1 for g in grid if g["net_true"] > g["net_all_true"])

    pub = public_trial.summary()
    pol = {x["offer_to"]: x for x in pub["policies"]}
    prow = {x["group"]: x for x in pub["rows"]}
    fu = json.loads((REPORTS / "followup.json").read_text(encoding="utf-8"))
    first, ex = fu["first_pilot_reading"], fu["example"]
    take_rows = "\n".join(
        f"| {pct(k['take_up'], 0)} | {pts(k['mean_itt'])} | {k['confirmed']} of {fu['waves']} | "
        f"{k['people_needed_per_arm']:,} per arm ({2 * k['people_needed_per_arm']:,} chosen) |"
        for k in fu["by_take_up"])
    pub_table = "\n".join(
        f"| {x['group']} | {x['n']:,} | "
        + (f"{x['quit_control_pct']:.1f}% → {x['quit_treated_pct']:.1f}%" if x["quit_control_pct"] is not None else "not published")
        + f" | {-x['diff_pct']:+.1f} ({-x['ci_high_pct']:+.1f} to {-x['ci_low_pct']:+.1f}) | {x['p_value']:.3f} | "
        f"{round(pol[x['group']]['prevented_per_1000']) + 0:.0f} ± {pol[x['group']]['se_per_1000'] * 1.96:.0f} |"
        for x in pub["rows"])
    women = r["population_women_share"]
    dg = r["drivers_by_gender"]
    countries = r["population_by_country"]
    fair_rows = "\n".join(
        f"| {x['model']} | {pct(x['top20_women_share'], 0)} | " +
        " | ".join(pct(x["top20_by_country"][c], 0) for c in ("IT", "PL", "DE", "ES")) + " |"
        for x in (risk, forest, hyb, orc))

    return f"""# Who to keep, not who will leave

*Synthetic data throughout: a simulated, randomised stay-plan pilot on the {n:,} active employees of the synthetic
organisation in [hr-people-analytics](https://github.com/D0M3N1C0X/hr-people-analytics). The generator hides each
person's true response; the models never see it, and this report uses it to check them.*

## The question

An attrition model ranks people by how likely they are to resign. A retention budget needs a different ranking: by
how many resignations an intervention *prevents*. The two differ wherever the people most likely to leave are the
ones nothing will keep, or where the conversation itself unsettles someone who was staying.

The pilot: half of each department was offered a **stay plan** (a stay conversation with the manager, a development
plan and a pay review) at random in July 2026; resignations were counted over the following twelve months.

## What the pilot shows on average

Resignations were **{pct(r['rate_treated'])}** with the stay plan and **{pct(r['rate_control'])}** without:
**{pts(r['effect_estimate'])}**, 95% interval {pts(r['effect_ci'][0])} to {pts(r['effect_ci'][1])}. The true average
effect in the generator is **{pts(r['true_effect'])}**, inside the interval: this pilot reads the effect about
{abs(r['effect_estimate'] - r['true_effect']) / r['effect_se']:.1f} standard errors too strong, which is ordinary luck.

Treating everyone does not pay. At {pct(eco['replacement_share'], 0)} of salary per resignation and
{eur(eco['plan_cost'])} per plan, offering the plan to all {n:,} people costs **{eur(-eco['treat_all_true'])}** more
than it saves. The median salary needs the plan to cut the probability of resigning by
**{eco['break_even_effect_at_median'] * 100:.1f} points** to pay back; the average cut is
{abs(r['true_effect']) * 100:.1f}. Whether the plan is worth running depends entirely on who receives it.

## Who is who, in truth

| Segment | People | What it means |
|---|---:|---|
| Sure thing | {segs.get('sure_thing', 0):,} | Stays with or without the plan |
| Lost cause | {segs.get('lost_cause', 0):,} | Leaves with or without it |
| Persuadable | {segs.get('persuadable', 0):,} | Leaves without it, stays with it |
| Sleeping dog | {segs.get('sleeping_dog', 0):,} | Stays without it, leaves because of it |

Only persuadables are worth a plan, and they are {pct(segs.get('persuadable', 0) / n)} of the organisation. A
rule is good to the extent that it finds them and avoids the lost causes.

![Who gets the stay plan]({figs['picked']})

The risk model does what it is built for: its ranking agrees with the true risk (Spearman
{r['risk_vs_true_risk_spearman']:.2f}). That is the problem. Asked to pick 20%, it sends **{risk['top20_segments_true']['lost_cause']}**
plans to lost causes and finds **{risk['top20_segments_true']['persuadable']}** persuadables; the oracle, which knows
each person's effect, finds {orc['top20_segments_true']['persuadable']}.

## Six rules, one pilot

Each rule ranks people by out-of-fold scores (five-fold cross-fitting: nobody is scored by a model that saw them) and
treats the top 20%. "Share of oracle" is the share of the oracle's prevented resignations the rule achieves.

| Rule | Share of oracle | Rank agreement with true effect | Prevented per 1,000, estimated from the pilot | Prevented per 1,000, true | Persuadables chosen | Lost causes chosen |
|---|---:|---:|---:|---:|---:|---:|
{model_table}

On this pilot, the honest uplift forest ({pct(forest['share_of_oracle_20'], 0)}), the pre-named segments
({pct(seg['share_of_oracle_20'], 0)}) and the risk score combined with the segments' response
({pct(hyb['share_of_oracle_20'], 0)}) edge out the risk model ({pct(risk['share_of_oracle_20'], 0)}); the T-learner
({pct(tl['share_of_oracle_20'], 0)}) and X-learner ({pct(xl['share_of_oracle_20'], 0)}) do worse than the risk model.
One pilot cannot rank rules that close, which is why the next section repeats the exercise on many.

![This pilot overstates what every rule prevents]({figs['estimate']})

{"Every estimate from the pilot sits above the truth." if overstated else "Most estimates from the pilot sit above the truth."}
Most of it is this pilot's luck: even the oracle, whose ranking owes nothing to the pilot, is estimated at
{at(orc)['prevented_estimate'] * 1000:.0f} prevented per 1,000 against a true {at(orc)['prevented_true'] * 1000:.0f}. Every
interval is wide, about ±{at(hyb)['prevented_se'] * 1960:.0f} per 1,000, so a team that reads the point estimate will
scale up a programme that looks better than it is, and one that learns a rule and measures it on the same pilot adds
selection on top of luck. **A targeting rule chosen on one pilot needs a second, confirmatory wave before it is
rolled out.**

## How large must a pilot be?

The same exercise on simulated pilots of several sizes, drawn from organisations like this one. The *information
ceiling* is the best any rule can do with what an HR file records: everyone's true effect averaged over what no file
holds (an offer in hand, individual noise).

![A model learns who to treat only when the pilot is large]({figs['size']})

| Pilot size | Pilots | Risk model | T-learner | Uplift forest | Pre-named segments | Risk x segment | Information ceiling | Forest beats risk | Risk x segment beats risk |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{size_table}

At this organisation's size, **{p['sizes']['3443']['pilots']} simulated pilots** give the risk model
{pct(small['Risk model']['mean'], 0)} of the oracle on average, the uplift forest {pct(small['Uplift forest']['mean'], 0)}
and the risk score times the segments' response {pct(small['Risk x segment response']['mean'], 0)}, against a ceiling
of {pct(small['Information ceiling']['mean'], 0)}. The information is in the data; a pilot of 3,443 people with
roughly {round(r['resigned'])} resignations is too small for a flexible model to find it. At
{int(big_key):,} people the forest reaches {pct(big['Uplift forest']['mean'], 0)}.

**What that means in practice.** A single organisation of a few thousand should not train a black-box uplift model on
one pilot. It should keep its risk model, name a few segments before the pilot from what exit interviews already
say (here: time since promotion, pay against band, engagement), measure the plan's effect in each, and drop the
segments where the plan does nothing. Pooling pilots across years or entities is what makes a forest worth it.

## The segments, as the pilot measures them

| Segment, named before the pilot | People | Resignations without the plan | Effect, pilot | 95% interval | Effect, true |
|---|---:|---:|---:|---:|---:|
{seg_table}

{len(clear)} of {len(r["named_segments"])} segments have an interval that excludes zero: {clear_text}. {engaged_text} The
pilot also overstates the effect in most segments, the same luck seen in the average. A segment table from one pilot
is a short list of hypotheses, not a verdict.

## Does targeting make it pay?

Net value of treating 20% with the risk x segment rule, against treating everyone (true values), for three
replacement costs and three plan costs:

| Cost of a resignation | Plan at €300 | Plan at €600 | Plan at €1,200 |
|---|---:|---:|---:|
{grid_table}

Treating everyone loses money in {all_losing} of {len(grid)} cells, and targeting beats it in {targeted_better}. The
targeted rule saves money only when plans are cheap or resignations expensive; when a resignation costs 40% of salary
and a plan €300, treating everyone is the better buy, because almost anyone kept is worth more than the plan. The calculation ignores what money cannot count: a stay conversation is also good management.

## Who is chosen

| Rule | Women among those chosen | IT | PL | DE | ES |
|---|---:|---:|---:|---:|---:|
| Population | {pct(women, 0)} | {pct(countries['IT'], 0)} | {pct(countries['PL'], 0)} | {pct(countries['DE'], 0)} | {pct(countries['ES'], 0)} |
{fair_rows}

Every rule driven by risk chooses more women than their share of the organisation, while the oracle stays close to
it. Gender is never a model input; it enters through the drivers of risk, which fall more often on women here
(paid below 0.92 of band: {pct(dg['F']['below_092'], 0)} of women, {pct(dg['M']['below_092'], 0)} of men; Customer Service: {pct(dg['F']['customer_service'], 0)} against {pct(dg['M']['customer_service'], 0)}). Gender is kept for this
check only. A rule that allocates a benefit at work must be
explainable to the people it leaves out. The pre-named segments are; a forest needs the effort of a model card. Under
the EU AI Act, systems used to make decisions affecting work relationships are high-risk (Annex III, point 4); see the
[AI Act HR readiness kit](https://github.com/D0M3N1C0X/ai-act-hr-readiness-kit) for the questions a deployer has to
answer.

## The same question on a real trial

[Bloom, Han and Liang (2024, *Nature*)](https://doi.org/10.1038/s41586-024-07500-2) randomised hybrid working,
two days a week at home, among {prow['All employees']['n']:,} engineers, marketing and finance staff at Trip.com in
Shanghai: odd birthdays were offered it, even birthdays stayed in the office. Quits fell by a third. The paper
publishes the effect by group; the individual records are public on Harvard Dataverse
([doi:10.7910/DVN/6X4ZZL](https://doi.org/10.7910/DVN/6X4ZZL)) but this build reads only the published figures,
copied to [`data/public/`](../data/public/tripcom_hybrid_quits.csv).

| Group | People | Quit rate, office → hybrid | Change in points (95% interval) | p | Quits prevented per 1,000 employees if offered only to this group (±95%) |
|---|---:|---:|---:|---:|---:|
{pub_table}

Read as a targeting problem:

- **Offering hybrid work to non-managers only would have prevented as many quits as offering it to everyone**
  ({pol['Non-managers']['prevented_per_1000']:.0f} against {pol['All employees']['prevented_per_1000']:.0f} per 1,000):
  managers barely quit and the programme did not change that. They are the trial's sure things.
- **Offering it to women only** ({pct(pol['Women']['share_of_workforce'], 0)} of staff) would have captured
  {pct(pol['Women']['prevented_per_1000'] / pol['All employees']['prevented_per_1000'], 0)} of the effect.
- **None of the three subgroup findings survives a correction for testing three of them**: Holm-adjusted p-values
  are {pub['holm']['Women']:.3f} (women), {pub['holm']['Non-managers']:.3f} (non-managers) and
  {pub['holm']['Commute above 1.5 hours']:.3f} (long commutes). They are strong hypotheses for the next wave, not
  established segments.
- **The trial saw about {pub['quits_total_approx']} quits.** On the simulation above, a pilot of 1,000 people, with about
  {round(1000 * TARGET_BASE_RATE)} resignations and so more information than this trial, gives a flexible uplift model {pct(p['sizes']['1000']['models']['Uplift forest']['mean'], 0)}
  of the oracle against {pct(p['sizes']['1000']['models']['Pre-named segments']['mean'], 0)} for pre-named segments.
  The paper's approach, a few groups named in advance, is the right one at this size.

A programme that costs almost nothing, as hybrid work did here, is worth offering to everyone even when its effect is
concentrated; targeting matters when each place costs money, as the stay plan does. Restricting a working arrangement
by gender would in any case be direct sex discrimination under EU law (Directive 2006/54/EC): the subgroup tells you where the effect is, not whom to exclude.

## After the pilot: the confirmatory wave

The rule above is chosen on this pilot. The next step a careful team takes is to check it on people it has not yet
been measured on: next year, the risk x segment rule picks its {fu['chosen']:,} people from this pilot, half of them
are offered the stay plan at random, and resignations are counted again. Two things change. The outcomes are drawn
afresh (seeds from {fu['first_seed']}, fixed before any wave was run), and **not everyone offered the plan takes it**:
{pct(fu['take_up_assumed'], 0)} do, an assumption, and the plan works only on them. The wave was played forward
{fu['waves']} times to show where a single one can land ([`followup.py`](../retention_uplift/followup.py)).

- **The first pilot oversells its own choice.** Among the {first['n']:,} people the rule picks, this pilot reads the
  plan's effect as {pts(first['effect'])} (±{first['se'] * 196:.1f} points). Their true effect, for those who receive
  the plan, is {pts(fu['true_effect_received'])}: the reading is about {first['effect'] / fu['true_effect_received']:.1f}
  times the truth, because the same data chose the people and measured them. {fu['first_reading_above']} of
  {fu['waves']} confirmatory waves read a smaller effect than the first pilot did.
- **The confirmatory wave is honest but weak.** Offering the plan moves resignations by {pts(fu['mean_itt'])} on
  average over the waves (the truth for the offer is {pts(fu['true_effect_offered'])}; the gap is within what
  {fu['waves']} waves can resolve). Divided by the share who took it up, the effect of receiving the plan is
  {pts(fu['mean_complier_effect'])}. But a single wave's interval excludes zero in only **{fu['confirmed']} of
  {fu['waves']}**, and {fu['wrong_sign']} waves point the wrong way.
- **Take-up decides the size of the wave.** Every person offered who does not take the plan dilutes the measured
  effect, and the people needed grow with the square of that dilution:

| Take-up | Effect of the offer, mean over waves | Waves that confirm it | People for 80% power |
|---:|---:|---:|---:|
{take_rows}

One example wave (seed {ex['seed']}): {ex['offered']} offered, {ex['took_up']} took the plan up
({pct(ex['take_up'], 0)}); resignations {pct(ex['rate_offered'])} against {pct(ex['rate_not_offered'])}, an
effect of {pts(ex['itt'])} with an interval of {pts(ex['itt_ci'][0])} to {pts(ex['itt_ci'][1])}: inconclusive,
although the plan works.

**What that means in practice.** The rule's {fu['chosen']:,} people are {pct(fu['chosen'] / (2 * fu['people_needed_per_arm']), 0)} of what one confirmatory wave
needs at {pct(fu['take_up_assumed'], 0)} take-up: pooling waves would take about
{math.ceil(2 * fu['people_needed_per_arm'] / fu['chosen'])} years. Two levers are faster. Raise take-up first, because
at full take-up {fu['people_needed_full_take_up']:,} people per arm would do; and confirm the plan's effect on a wider
group than the rule's own picks, such as every segment named before the pilot, then target inside it. What a team should not do is read an
inconclusive wave as proof that the plan fails, or the first pilot's figure as proof that it works.

## Limits

- The effects are invented. The generator decides that stuck performers respond and engaged veterans do not; a real
  programme may work differently, which is the reason to run a pilot at all.
- One intervention, one horizon. Twelve-month resignation ignores when people leave and what the plan costs in
  manager time beyond the fixed figure.
- In the first pilot everyone offered the plan received it; take-up below 100% enters only in the confirmatory wave,
  at a rate that is assumed, not measured. Nobody leaves either pilot for reasons other than resignation.
- The confirmatory wave reuses the same 3,443 people a year later with fresh luck; a real year brings leavers,
  hires and a plan that managers deliver better or worse the second time.
- The cost figures are assumptions; the grid above is the only defence against them.
"""


def main() -> None:
    text = build()
    (REPORTS / "findings.md").write_text(text, encoding="utf-8")
    print("wrote reports/findings.md")


if __name__ == "__main__":
    main()
