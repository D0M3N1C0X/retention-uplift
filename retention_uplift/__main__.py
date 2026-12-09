"""Command line: python3 -m retention_uplift [simulate | analyse | power | report | all]."""

from __future__ import annotations

import sys

from . import analysis, power, report, simulate

USAGE = """usage: python3 -m retention_uplift COMMAND

  simulate   regenerate data/pilot.csv and data/truth.csv from the fixed seed
  analyse    fit every model on the pilot, write reports/results.json
  power      repeat on many simulated pilots of several sizes (minutes), write reports/power.json
  report     write reports/findings.md and its figures from the two JSON files
  all        simulate, analyse and report (power is kept from its last run)
"""


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    cmd = args[0] if args else "all"
    if cmd == "simulate":
        for path in simulate.write(simulate.simulate()):
            print(f"wrote {path.relative_to(simulate.ROOT)}")
    elif cmd in ("analyse", "analyze"):
        analysis.main()
    elif cmd == "power":
        power.main()
    elif cmd == "report":
        report.main()
    elif cmd == "all":
        main(["simulate"])
        main(["analyse"])
        main(["report"])
    else:
        print(USAGE, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
