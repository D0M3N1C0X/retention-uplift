# Changelog

What changed in the case and why, newest first. Figures quoted are the ones the pipeline produced at the time.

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
