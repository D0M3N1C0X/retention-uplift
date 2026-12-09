"""Turning a pilot row into model inputs. The same encoding is used by every learner and by the browser app."""

from __future__ import annotations

import csv
from pathlib import Path

NUMERIC = ["compa_ratio", "engagement_score", "tenure_months", "months_since_promotion", "performance_rating",
           "age", "level"]
CATEGORICAL = {
    "country": ["PL", "DE", "ES"],                       # base: IT
    "department": ["Customer Service", "Operations", "Sales", "Finance", "HR"],  # base: Tech
    "work_model": ["Hybrid", "Remote"],                  # base: Onsite
    "contract_type": ["Fixed-term"],                     # base: Permanent
}
# Never model inputs: they are kept for the fairness audit only.
PROTECTED = ["gender"]


def feature_names() -> list[str]:
    names = list(NUMERIC)
    for col, levels in CATEGORICAL.items():
        names += [f"{col}={lv}" for lv in levels]
    return names


def encode(row: dict) -> list[float]:
    values = []
    for col in NUMERIC:
        if col == "level":
            values.append(float(str(row["job_level"]).lstrip("L")))
        else:
            values.append(float(row[col]))
    for col, levels in CATEGORICAL.items():
        values += [1.0 if row[col] == lv else 0.0 for lv in levels]
    return values


def load_pilot(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["treated"] = int(r["treated"])
        r["left_12m"] = int(r["left_12m"])
    return rows


def matrix(rows: list[dict]) -> tuple[list[list[float]], list[int], list[int]]:
    """Inputs, treatment flags and outcomes of a list of pilot rows."""
    return [encode(r) for r in rows], [int(r["treated"]) for r in rows], [int(r["left_12m"]) for r in rows]
