"""
The same question on a real randomised trial: Trip.com's hybrid working experiment.

Bloom, Han and Liang (2024), "Hybrid working from home improves retention without damaging performance", Nature
630, 920-925, doi:10.1038/s41586-024-07500-2. 1,612 engineers, marketing and finance staff in Shanghai; employees
with odd birthdays were offered two days a week at home from August-September 2021, the others kept working in the
office; quits were counted until 23 January 2022.

The individual records are public (Harvard Dataverse, doi:10.7910/DVN/6X4ZZL) but not reachable from where this
repository is built, so this module works from the subgroup results the paper publishes (its Figure 2), copied to
``data/public/tripcom_hybrid_quits.csv``. That is enough for the question this repository asks: who should the
programme be offered to, and how sure can one be from a trial of this size?
"""

from __future__ import annotations

import csv
import math

from .simulate import DATA

SOURCE = DATA / "public" / "tripcom_hybrid_quits.csv"


def load(path=SOURCE) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["n"] = int(r["n"])
        for k in ("quit_control_pct", "quit_treated_pct", "diff_pct", "ci_low_pct", "ci_high_pct", "p_value"):
            r[k] = float(r[k]) if r[k] else None
        r["se_pct"] = (r["ci_high_pct"] - r["ci_low_pct"]) / (2 * 1.96)
    return rows


def holm(pvalues: list[float]) -> list[float]:
    """Holm-Bonferroni adjusted p-values, in the input order."""
    m = len(pvalues)
    order = sorted(range(m), key=lambda i: pvalues[i])
    adjusted = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvalues[i]))
        adjusted[i] = running
    return adjusted


def policies(rows: list[dict]) -> list[dict]:
    """Quits prevented per 1,000 employees if the programme went only to one group, against nobody.

    Offering it to a group that is a share s of the workforce prevents s x (that group's reduction) quits per head.
    The standard error scales the same way. Shares come from the paper's group sizes (1,612 employees; the commute
    question was answered by 1,259).
    """
    total = {"all": 1612, "role": 1612, "gender": 1612, "commute": 1259}
    out = []
    for r in rows:
        share = r["n"] / total[r["dimension"]]
        out.append({"offer_to": r["group"], "share_of_workforce": share,
                    "prevented_per_1000": share * r["diff_pct"] * 10,
                    "se_per_1000": share * r["se_pct"] * 10})
    return out


def summary() -> dict:
    rows = load()
    favourable = [r for r in rows if r["group"] in ("Non-managers", "Women", "Commute above 1.5 hours")]
    adj = holm([r["p_value"] for r in favourable])
    return {
        "rows": rows,
        "policies": policies(rows),
        "holm": {r["group"]: a for r, a in zip(favourable, adj, strict=True)},
        "quits_total_approx": round(sum(
            r["n"] / 2 * (r["quit_control_pct"] + r["quit_treated_pct"]) / 100 for r in rows if r["group"] == "All employees")),
        "relative_reduction": rows[0]["diff_pct"] / rows[0]["quit_control_pct"],
        "z_overall": rows[0]["diff_pct"] / rows[0]["se_pct"],
        "two_sided_p_from_ci": math.erfc(abs(rows[0]["diff_pct"] / rows[0]["se_pct"]) / math.sqrt(2)),
    }
