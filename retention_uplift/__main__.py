"""Command line: python3 -m retention_uplift [simulate | analyse | followup | power | report | all]."""

from __future__ import annotations

import sys

from . import analysis, brief, choosing, followup, model_card, power, report, simulate, takeup, tool_reference

USAGE = """usage: python3 -m retention_uplift COMMAND

  simulate   regenerate data/pilot.csv, truth.csv and the take-up files from the fixed seeds
  analyse    fit every model on the pilot, write reports/results.json
  followup   play the confirmatory wave forward 200 times, write reports/followup.json
  power      repeat on many simulated pilots of several sizes (minutes), write reports/power.json
  choosing   play "keep the best-looking method" on simulated pilots (minutes), write reports/choosing.json
  report     write the report and its figures, docs/model_card.md, deliverables/brief.html and web/evidence.json
  all        simulate, analyse, follow up and report (power and choosing are kept from their last run)
"""


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    cmd = args[0] if args else "all"
    if cmd == "simulate":
        people = simulate.simulate()
        for path in (*simulate.write(people), *takeup.write(people)):
            print(f"wrote {path.relative_to(simulate.ROOT)}")
    elif cmd in ("analyse", "analyze"):
        analysis.main()
    elif cmd == "followup":
        followup.main()
    elif cmd == "power":
        power.main()
    elif cmd == "choosing":
        choosing.main()
    elif cmd == "report":
        report.main()
        model_card.main()
        brief.main()
        tool_reference.write_evidence()
    elif cmd == "all":
        main(["simulate"])
        main(["analyse"])
        main(["followup"])
        main(["report"])
    else:
        print(USAGE, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
