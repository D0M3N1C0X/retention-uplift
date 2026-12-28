# Quickstart: from a pilot CSV to a verdict in five minutes

You ran a randomised stay-plan pilot. This reads it and answers the budget
question: whom would the plan keep, and is treating them worth it?

```bash
pip install retention-uplift
```

Your CSV needs one row per person, measured before the pilot:

```csv
offered,resigned,compa_ratio,engagement_score,tenure_months,months_since_promotion,salary
1,0,0.94,62,38,9,42000
0,1,0.87,41,14,31,36500
```

`offered` is 1/0, `resigned` is 1/0 inside your horizon. The four middle
columns are the segment contract in [api.md](api.md); add more numeric columns
after them if you have them.

```python
import csv

from retention_uplift import RiskModel, RiskTimesResponse, cross_fit, diff_ci, ipw_prevented, treat_top

rows = list(csv.DictReader(open("pilot.csv", encoding="utf-8")))
features = ["compa_ratio", "engagement_score", "tenure_months", "months_since_promotion"]
X = [[float(r[f]) for f in features] for r in rows]
t = [int(r["offered"]) for r in rows]
y = [int(r["resigned"]) for r in rows]

# 1. Did the offer work at all, on average?
effect, se, lo, hi = diff_ci(t, y)
print(f"average effect {effect:+.3f} (95% interval {lo:+.3f} to {hi:+.3f})")

# 2. Score everyone out-of-fold: nobody is scored by a model that saw them.
scores = cross_fit(RiskTimesResponse, X, t, y)          # resignations prevented, lowest first
risk = cross_fit(RiskModel, X, t, y, method="risk")     # who will leave, highest first

# 3. If the budget covers one person in five, what does each rule deliver?
for name, policy in [
    ("risk x segment response", treat_top(scores, 0.20)),
    ("risk alone", treat_top(risk, 0.20, ascending=False)),
]:
    prevented, se = ipw_prevented(policy, t, y)
    print(f"{name}: {prevented * 1000:.1f} resignations prevented per 1,000 people (se {se * 1000:.1f})")
```

Read the result the way the [playbook](playbook.md) does:

- A negative average effect means the offer prevents resignations. If the
  interval crosses zero, the pilot is too small to tell: that is a finding,
  not a failure, and the confirmatory wave needs to be wider.
- Compare rules by prevented resignations at the share your budget covers,
  not by model scores. At pilot scale the flexible models usually lose to
  risk times segment response; this repository's simulation shows when that
  flips (around 30,000 people).
- Name the rule before you look. The best-looking of several rules on one pilot
  promises more than it delivers (14.7 against 10.1 resignations prevented per
  1,000 in our simulations). Confirm on a fresh wave before scaling, and measure
  take-up from day one: a plan nobody receives prevents nothing.

No pilot yet? The [browser tool](https://d0m3n1c0x.github.io/retention-uplift/tool/)
runs the same arithmetic on a file that never leaves your computer, and
[templates/](../templates/) has the protocol to write before you offer anyone
anything.
