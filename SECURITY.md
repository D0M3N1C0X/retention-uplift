# Security

**retention-uplift** is a portfolio project: uplift models for retention on a **synthetic**, simulated pilot, with a
report, a model card, a one-page brief and a page that runs on a team's own pilot file in the browser. It holds no
real personal data and runs no service.

## Reporting a problem

Please report it privately, not as a public issue:
**[Report a vulnerability](https://github.com/D0M3N1C0X/retention-uplift/security/advisories/new)** (the *Security*
tab). Say what you ran and what happened. It is maintained by one person: expect an answer within a week.

## What it is built to withstand

- **The browser tool keeps your pilot on your computer.** The file you load is read by the page and sent nowhere;
  the page downloads only its own files, from the same site.
- **The package reads only its own files** and makes no network requests. It has no dependencies, so there is no
  supply chain beyond Python itself.
- **Every output is rebuilt and compared in CI**, so a change in behaviour shows up as a changed file. CodeQL scans
  the Python, the JavaScript and the workflows on every change; Dependabot keeps the actions current.

## What it does not try to do

- It is not a product to run on real employees without your own review, a data protection impact assessment and,
  where required, consultation of employee representatives: the point is the method.
- It is not HR or legal advice.
