# Playbook: from a retention idea to a targeted, confirmed programme

For the HR team of an employer with a few thousand people that wants to spend a retention budget where it changes
the outcome. The repository runs on a synthetic company with a known answer; this is how to run the same method on
your own people. Forms for each step are in [templates/](../templates/).

## Who

| Role | Owns |
|---|---|
| HR director | The decision to pilot, to confirm and to roll out; signs the decision record |
| People analyst | Randomisation, the data pull, the analysis, the model card |
| HR business partners | Delivery with managers; the human review of every list |
| Finance partner | The cost of a resignation and of a plan, agreed before the pilot is read |
| Data protection officer | The impact assessment, the notice to employees |
| Works council or employee representatives | Information and consultation where national law requires it |

## Before the pilot (weeks 1–4)

1. **Write the protocol first** ([pilot protocol](../templates/pilot-protocol.md)): the plan, the outcome
   (voluntary resignation within twelve months), who is eligible, the share offered, the segments you will look at
   and why, the cost assumptions. Signed and dated before anyone is offered anything.
2. **Name the segments from what you already know**: exit interviews and last year's leavers. Three or four
   variables, round cut-offs. A segment chosen after looking at the pilot is a hypothesis, not a finding.
3. **Randomise within department** (or team) so every manager has people in both arms. Keep the list and the seed.
4. **Ask for the data** ([data request](../templates/data-request.md)): the snapshot on the pilot's start date and
   leavers over the following year.

## The pilot (months 1–12)

- Measure take-up from the start: who was offered, who had the conversation, who got the plan. A plan nobody receives
  prevents nothing, and low take-up is the cheapest problem to fix.
- Do not look at the outcome by segment before the year is over.

## Reading the pilot (month 13)

1. The average effect with its interval. If it includes zero, the plan may still work for some; say so plainly.
2. Treating everyone against the break-even effect at the median salary. If the average effect is below it, targeting
   is the only way the plan pays.
3. The effect by pre-named segment, with Holm-adjusted p-values (the browser tool gives both). Expect most intervals
   to include zero.
4. The rule: risk times the segment's response. A flexible uplift model is worth it only on tens of thousands of
   people, or pooled pilots.
5. The group check: who the rule picks, by gender and country, against the population.

## Confirm before rolling out (year 2)

The first pilot overstates the effect among the people its rule picks. Run a confirmatory wave, randomised again,
large enough to answer: the report's table gives the people needed at each take-up. If the rule's own picks are too
few, confirm on a wider group and target inside it. Record the result in the
[decision record](../templates/decision-record.md) whatever it says.

## Rolling out

- The list is a proposal; HR business partners can add or remove anyone with a written reason.
- Managers see that a plan is offered, never the score.
- Anyone who asks for a stay conversation gets one.
- Update the [model card](model_card.md) and rerun the group check on every refit.
