# retention-uplift — working agreement

The package (`retention_uplift/`) does everything deterministic: the simulated pilot, the models, the evaluation,
the report. Judgement stays in the report's prose, and every number in that prose comes from code.

## Rules

1. **Standard library only**, like the rest of the portfolio. A dependency needs a reason that survives "can this
   be forty lines of stdlib instead?".
2. **Models never read `data/truth.csv`.** Only tests, the evaluation against the truth and the report do.
3. **No cherry-picked seeds.** Seeds are fixed before looking at results; when one pilot is unlucky, say so and show
   the spread over many simulated pilots.
4. **Report what did not work.** If a model loses to the risk score, the report says so.
5. **Synthetic data is labelled as synthetic** wherever a number appears.

## Before saying "done"

- `python3 -m unittest discover -s tests` passes, in under a few seconds.
- `python3 -m retention_uplift.simulate` leaves `git diff -- data` empty.
