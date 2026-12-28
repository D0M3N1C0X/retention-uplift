# Changelog

What changed in the case and why, newest first. Figures quoted are the ones the pipeline produced at the time.

## [Unreleased]

Fixed:

- **Files are read by the same code in every HR tool** ([design/](https://github.com/D0M3N1C0X/d0m3n1c0x.github.io/tree/main/design)): figures, dates, women and men, countries. CI
  checks that the copy here is the original.
- `0.8` in a file with decimal commas was read as 8, and `45000,50` in a file with points as 4,500,050.

Added:

- **The page is opened in a browser in CI**: the simulated pilot, the Excel file, a phone. Playwright serves only these
  tests; the package and the page still have no dependencies.
- **Six methods compared in the browser tool**, not one: highest risk first, T-learner, X-learner, uplift forest, segment
  effect, risk x segment response. Each has its interval and a paired test against highest risk first, at any share of
  offers. The forest grows the same trees as Python's.
- **The results in Excel**: summary, methods, shares, segments, who is chosen, whether the groups were alike. Net values
  are formulas on the two costs. Group figures only.
- **Were the two groups alike?** The page warns when the offer does not look random.
- **Who would be chosen**, by sex and age too, which the page promised and did not show.
- **`choosing.py`**: keeping the method that looks best on one pilot promises 14.7 resignations prevented per 1,000 and
  delivers 10.1; naming the method beforehand delivers 10.9. New section in the report.
- `compare_methods` in the public API; `SegmentLearner` and `RiskTimesResponse` accept your own segments.

Reworded: "one pilot overstates what any rule will deliver" was too general. This pilot does; over many pilots the
figure that promises too much is that of the rule picked because it looked best.

Fixed in the browser tool; no published number changes:

- **People without a salary counted at a hidden €35,000.** When the file has a pay column with empty cells, the page used
  a figure from a field it does not show. It now uses the average of the salaries in the file.
- **A file with dates in the resigned column explained nothing.** The page said there were too few resignations; it now
  also says how many rows it left out and why, and how many empty cells it read as "no".
- **Segments too small to test were mixed with the others**: they now come last.
- **The Italian page wrote "other" and "missing"** and English numbers in segment names.
- Half a person now rounds the way the Python package does it.

## 0.4.0 · 26 December 2026: an API a colleague can install

- **Public API** (`docs/api.md`): the learners and the evaluation arithmetic are
  re-exported from `retention_uplift` with an explicit `__all__`, covered by
  `tests/test_api.py`. The simulation and report modules stay internal.
- **Quickstart** (`docs/quickstart.md`): from a pilot CSV to a verdict in five
  minutes, standard library only.
- **PyPI packaging**: project URLs, keywords and classifiers in `pyproject.toml`,
  and a trusted-publishing workflow that publishes on a GitHub release.
- Issue forms for "I ran a pilot" and "a question about the method".

No published number changes.

## 0.3.1 · 26 December 2026: corrections, no number moves

Fixed, without changing any published number:

- **Age is a model input, and the method said it was not.** The method and `fairness.py` listed age with gender as never
  used; only gender is left out. The model card now says what that means before real use.
- **The browser tool reads files as Excel saves them**: a tab-separated "Unicode text" file, a title above the columns or
  a workbook whose first sheet is a cover note stopped the page. `tests/js/check_table.mjs` checks each in CI. An empty file
  now says so instead of showing nothing.

## 0.3.0 · December 2026: the first pilot as a real one records it

- **Take-up that depends on who people are** (`takeup.py`, `compliance.py`, report *When not everyone takes it up*):
  the first pilot recorded again with 73% take-up, lower among the disengaged and those holding an offer.
  Comparing those who took the plan up with the control arm reads −4.9 points against a true
  −3.0; the offer's effect divided by take-up reads −3.3, with a delta-method interval whose
  coverage a test checks.
- **Timing** (`timing.py`, *When people leave*): the month of each resignation. The offered arm works
  0.21 more months a person (truth 0.19), about a fifth of it from exits delayed rather than
  prevented; 44% of resignations come in the first three months.
- **Fairness beyond who is chosen** (`fairness.py`, *Who is chosen*): persuadables reached by gender and age, and the
  price of choosing the same share of each group (+1.5% for gender, −0.9% for age, for the
  recommended rule).

- **For contributors and first-time readers**: a status line in the README that says how far the project has been
  tested, [CONTRIBUTING.md](CONTRIBUTING.md), issue forms and a pull request template.

## 0.2.0 · December 2026: after the pilot

- **The confirmatory wave** (report section *After the pilot*, `retention_uplift/followup.py`): the rule picks its
  689 people from the first pilot; a second wave offers the plan to half of them at random, with 73% take-up, played
  forward 200 times with seeds fixed in advance. The first pilot reads the effect among its own picks as −11.4
  points against a true −6.2; one wave confirms it in 52 of 200; 80% power needs 1,817 people per arm. Take-up of
  60% and 90% shown too.
- **Model card** (`docs/model_card.md`), generated from the code: intended use, how the rule decides segment by
  segment, accuracy against the truth, performance by group, human oversight, what counts as a significant change.
- **One-page brief** (`deliverables/brief.pdf`) for the head of HR, built from the report's own figures, with the
  SHA-256 of its source checked by a test.
- **Method, playbook and templates**: `docs/method.md`, a playbook from protocol to rollout, and four templates
  (pilot protocol, data request, stay-conversation guide for managers, decision record).
- **Repository**: security policy, CodeQL on the Python, the JavaScript and the workflows, Dependabot for actions,
  GitHub Pages for the brief and the browser tool. CI now also checks the model card and the brief are current.

## 0.1.0 · December 2026: first version

- Simulated stay-plan pilot on the 3,443 people of the shared synthetic organisation, with each person's true effect
  hidden in `data/truth.csv`.
- Six rules, cross-fitted and scored both from the pilot and against the truth; the pilot-size Monte Carlo; the
  economics grid; the group check; the Trip.com hybrid-work trial read as a targeting problem.
- Browser tool for a team's own pilot, held to the Python answers by 63 checks.
