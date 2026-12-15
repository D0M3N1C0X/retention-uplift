# Data request: stay-plan pilot

**To:** HRIS / payroll · **From:** people analytics · **Needed by:** ______

One row per eligible employee, as of the pilot's start date (snapshot), plus the outcome a year later. Send it as
CSV, UTF-8, comma-separated. Pseudonymise the employee ID; keep the key separately.

| Column | Example | Notes |
|---|---|---|
| employee_id | `E01234` | pseudonymised, stable across the two pulls |
| country, department, job_level | `IT`, `Sales`, `L3` | |
| gender | `F` / `M` / other | for the group check only; never a model input |
| age, contract_type, work_model | `34`, `Permanent`, `Hybrid` | |
| base_salary_eur, compa_ratio | `41200`, `0.88` | compa-ratio = salary / midpoint of the band |
| tenure_months, months_since_promotion | `52`, `31` | at the snapshot date |
| performance_rating | `3` | last completed cycle |
| engagement_score | `62` | team or individual, as the survey notice allows |
| offered | `1` / `0` | from the randomisation list |
| took_up | `1` / `0` | conversation held and plan written |
| left_12m | `1` / `0` | voluntary resignation within the window; second pull only |

Do not include names, contact details, health data or reasons for leaving in free text.
