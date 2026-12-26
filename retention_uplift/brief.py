"""
The one-page brief for the head of HR: deliverables/brief.html.

One decision on the table: whether to roll out the stay plan, to whom, and what to check first. Every figure comes
from reports/results.json, power.json and followup.json, so the brief cannot disagree with the report. Built for A4
and one page: tools/render_brief.py renders the PDF and refuses to write it if it runs longer.
"""

from __future__ import annotations

import html
import json

from .simulate import ROOT

OUT = ROOT / "deliverables" / "brief.html"
REPORTS = ROOT / "reports"
SITE_URL = "https://d0m3n1c0x.github.io/retention-uplift/"
REPO_URL = "https://github.com/D0M3N1C0X/retention-uplift"


def pct(x: float, d: int = 0) -> str:
    return f"{x * 100:.{d}f}%"


def pts(x: float, d: int = 1) -> str:
    return f"{x * 100:+.{d}f}".replace("-", "−") + " pts"


def eur(x: float, d: int = 1) -> str:
    sign = "−" if x < 0 else ""
    return f"{sign}€{abs(x) / 1e6:.{d}f}M" if abs(x) >= 1e6 else f"{sign}€{abs(x) / 1e3:.0f}k"


def build() -> str:
    r = json.loads((REPORTS / "results.json").read_text(encoding="utf-8"))
    p = json.loads((REPORTS / "power.json").read_text(encoding="utf-8"))
    fu = json.loads((REPORTS / "followup.json").read_text(encoding="utf-8"))
    m = {x["model"]: x for x in r["models"]}
    risk, rule, orc = m["Risk model"], m["Risk x segment response"], m["Oracle (truth)"]
    small = p["sizes"]["3443"]["models"]
    big_key = max(p["sizes"], key=int)
    eco = r["economics"]
    segs = r["segments_true"]
    lo, hi = r["effect_ci"]

    pick_rows = "\n".join(
        f"<tr><td>{html.escape(name)}</td><td>{x['top20_segments_true']['persuadable']}</td>"
        f"<td>{x['top20_segments_true']['lost_cause']}</td><td>{pct(x['share_of_oracle_20'])}</td>"
        f"<td>{pct(small[key]['mean']) if key in small else '100%'}</td></tr>"
        for name, x, key in (("Risk model: highest risk first", risk, "Risk model"),
                             ("Risk × segment response", rule, "Risk x segment response"),
                             ("Perfect knowledge (oracle)", orc, "Oracle")))
    grid = {(g["replacement_share"], g["plan_cost"]): g for g in eco["grid"]}
    money_rows = "\n".join(
        f"<tr><td>{pct(s)} of salary</td>" + "".join(
            f"<td>{eur(grid[(s, c)]['net_true'])}</td><td>{eur(grid[(s, c)]['net_all_true'])}</td>"
            for c in (300.0, 1200.0)) + "</tr>"
        for s in (0.1, 0.21, 0.4))
    take = {round(k["take_up"], 2): k for k in fu["by_take_up"]}

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Who to keep, not who will leave: one-page brief</title>
<style>
@page {{ size: A4; margin: 10mm 12mm; }}
:root {{ --ink:#1d1d1f; --soft:#424245; --muted:#6e6e73; --line:#d2d2d7; --wash:#f5f5f7; --accent:#0066cc;
  --flag:#c4000f; --flagwash:#fdeceb; }}
* {{ box-sizing: border-box; }}
html {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
body {{ margin: 0 auto; max-width: 186mm; color: var(--ink); background: #fff; padding: 0 3mm;
  font: 8.8pt/1.36 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; }}
header {{ display: flex; justify-content: space-between; align-items: baseline; border-bottom: 2px solid var(--ink);
  padding-bottom: 2mm; margin-bottom: 3mm; gap: 4mm; }}
h1 {{ font-size: 15.5pt; margin: 0; letter-spacing: -.01em; }}
.meta {{ color: var(--muted); font-size: 8pt; text-align: right; }}
.kpis {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 2mm; margin-bottom: 2.4mm; }}
.kpi {{ background: var(--wash); border-radius: 2mm; padding: 2mm 2.5mm; }}
.kpi b {{ display: block; font-size: 13pt; letter-spacing: -.01em; }}
.kpi span {{ color: var(--soft); font-size: 7.6pt; }}
h2 {{ font-size: 10.5pt; margin: 2.4mm 0 1mm; display: flex; gap: 2mm; align-items: baseline; }}
h2 .no {{ background: var(--ink); color: #fff; border-radius: 50%; width: 5mm; height: 5mm; font-size: 8pt;
  display: inline-flex; align-items: center; justify-content: center; flex: none; }}
p {{ margin: 0 0 1.4mm; }}
.do {{ border-left: 3px solid var(--accent); padding-left: 2.5mm; margin-top: 2mm; }}
.do ol {{ margin: .6mm 0 0; padding-left: 4.5mm; }}
.flag {{ background: var(--flagwash); border-left: 3px solid var(--flag); padding: 1.6mm 2.5mm;
  border-radius: 0 2mm 2mm 0; margin-top: 2mm; }}
.cols {{ display: grid; grid-template-columns: 1fr 1fr; gap: 5mm; }}
table {{ border-collapse: collapse; width: 100%; font-size: 8pt; margin: .8mm 0 1.4mm; }}
th, td {{ padding: .45mm 1.2mm; border-bottom: 1px solid var(--line); text-align: right; white-space: nowrap; }}
th:first-child, td:first-child {{ text-align: left; }}
th {{ color: var(--muted); font-weight: 600; font-size: 7.3pt; white-space: normal; vertical-align: bottom; }}
.cant {{ background: var(--wash); border-radius: 2mm; padding: 1.6mm 3mm; margin-top: 2mm; }}
.cant ul {{ margin: .6mm 0 0; padding-left: 4mm; }}
footer {{ margin-top: 2.6mm; padding-top: 1.6mm; border-top: 1px solid var(--line); color: var(--muted); font-size: 7.2pt; }}
a {{ color: var(--accent); text-decoration: none; }}
@media (max-width: 700px) {{ .kpis {{ grid-template-columns: repeat(2, 1fr); }} .cols {{ grid-template-columns: 1fr; }}
  header {{ display: block; }} .meta {{ text-align: left; margin-top: 1mm; }} table {{ display: block; overflow-x: auto; }} }}
</style>
</head>
<body>
<main>
<header>
  <h1>Who to keep, not who will leave</h1>
  <div class="meta">{r['n']:,} employees in 4 countries · stay-plan pilot, July 2026<br>For the head of HR</div>
</header>

<div class="kpis">
  <div class="kpi"><b>{pts(r['effect_estimate'])}</b><span>resignations with the stay plan, {pct(r['rate_control'], 1)} → {pct(r['rate_treated'], 1)} in the pilot</span></div>
  <div class="kpi"><b>{eur(eco['treat_all_true'])}</b><span>a year if every employee is offered the plan</span></div>
  <div class="kpi"><b>{segs['persuadable']:,}</b><span>people the plan actually keeps: {pct(segs['persuadable'] / r['n'], 1)} of the workforce</span></div>
  <div class="kpi"><b>{pct(rule['share_of_oracle_20'])}</b><span>of the best possible result with the proposed rule, {pct(risk['share_of_oracle_20'])} by risk alone</span></div>
  <div class="kpi"><b>{fu['confirmed']} / {fu['waves']}</b><span>simulated follow-up waves that confirm the effect at today's size</span></div>
</div>

<div class="cols">
<section>
  <h2><span class="no">1</span>The risk list is the wrong list</h2>
  <p>The stay plan works: in the randomised pilot it cut resignations from {pct(r['rate_control'], 1)} to
  {pct(r['rate_treated'], 1)} (95% interval {pts(lo)} to {pts(hi)}). But it works on few people. Offered to everyone
  it costs {eur(-eco['treat_all_true'])} more than it saves, because the median salary needs a cut of
  {eco['break_even_effect_at_median'] * 100:.1f} points to pay back. Ranking by risk sends
  {risk['top20_segments_true']['lost_cause']} of {round(r['n'] * 0.2):,} plans to people who leave whatever happens.</p>
  <h2><span class="no">2</span>The proposal: risk × response</h2>
  <p>Each person's risk, from the existing model, times the share of resignations the plan prevented in their
  segment, named before the pilot (time since promotion, pay against band, engagement). Gender is never an input.
  Plans go to the top 20%.</p>
  <table>
  <thead><tr><th>Who gets the 20%</th><th>Kept by the plan</th><th>Leave anyway</th><th>Share of best, this pilot</th><th>Over {p['sizes']['3443']['pilots']} pilots</th></tr></thead>
  <tbody>
{pick_rows}
  </tbody>
  </table>
  <p>A machine-learning uplift model does not beat it at this size: {pct(small['Uplift forest']['mean'])} over the same
  pilots. It needs about {int(big_key):,} people to pull ahead ({pct(p['sizes'][big_key]['models']['Uplift forest']['mean'])}).</p>
</section>
<section>
  <h2><span class="no">3</span>When targeting pays</h2>
  <p>Net value a year of the proposed rule / of offering the plan to everyone, by the cost of a resignation and of
  one plan:</p>
  <table>
  <thead><tr><th>Cost of a resignation</th><th>Rule, plan €300</th><th>Everyone, €300</th><th>Rule, plan €1,200</th><th>Everyone, €1,200</th></tr></thead>
  <tbody>
{money_rows}
  </tbody>
  </table>
  <h2><span class="no">4</span>Before any rollout: confirm</h2>
  <p>Measured on the people it picked, the pilot reads the plan's effect as {pts(fu['first_pilot_reading']['effect'])};
  the truth is {pts(fu['true_effect_received'])}. A second wave on the rule's {fu['chosen']:,} picks, with
  {pct(fu['take_up_assumed'])} take-up, confirms the effect in only {fu['confirmed']} of {fu['waves']} simulations;
  80% power needs {fu['people_needed_per_arm']:,} per arm ({take[0.9]['people_needed_per_arm']:,} at 90% take-up).</p>
</section>
</div>

<div class="do"><b>Decide:</b>
<ol>
<li>Do not offer the stay plan to everyone, and do not offer it by risk alone.</li>
<li>Fund a confirmatory wave on a wider group than the rule's picks, and work on take-up first: a plan nobody receives prevents nothing.</li>
<li>Adopt the rule only once that wave confirms it; record the decision and rerun the group check (women: {pct(rule['top20_women_share'])} of those chosen, {pct(r['population_women_share'])} of staff).</li>
</ol></div>

<div class="flag"><b>The number to check first.</b> The cost of a resignation, set at {pct(eco['replacement_share'])} of
salary. At 40% with plans at €300 offering everyone beats targeting; at 10% almost nothing pays. Agree it with finance
before the pilot is read.</div>

<div class="cant"><b>What the data cannot say</b>
<ul>
<li>Why people leave: an offer in hand is invisible to every HR file, and caps what any rule can do ({pct(small['Information ceiling']['mean'])} of the oracle).</li>
<li>Whether managers deliver the plan as well in a second year as in a pilot.</li>
<li>Whether the effects here hold anywhere: they are simulated, to test the method against a known answer.</li>
</ul></div>

<footer>Synthetic employees and a simulated pilot; not HR or legal advice.
<a href="{REPO_URL}/blob/master/reports/findings.md">Full report</a> ·
<a href="{REPO_URL}/blob/master/docs/model_card.md">model card</a> ·
<a href="{SITE_URL}tool/">run it on your own pilot</a> · <a href="{REPO_URL}">github.com/D0M3N1C0X/retention-uplift</a></footer>
</main>
</body>
</html>
"""


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(build(), encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
