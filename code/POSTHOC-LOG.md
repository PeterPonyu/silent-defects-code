# Post hoc analyses

Analyses added after the outcomes they use were known. None belongs to a protocol; each uses the run logs and scored outcomes
unchanged and is labelled post hoc wherever it is reported.

- `harness/posthoc.py` -> `results/posthoc.json`: replay of a deterministic gate in the tool layer at tolerances of 1, 5 and 10 %;
  the main study without all five families whose defects match examples in the checking instructions; wrong decisions by task class.
- `coding/` (codebook fixed before coding): coding of the 42 runs in arm D that delivered a wrong decision after being shown a
  disagreeing value, by two coders and a reconciler, all instances of an AI assistant, and a recheck from untruncated transcripts;
  `coding/agreement.py` -> `coding/coding-summary.json`.
- `harness/value_audit.py` -> `results/value-audit.json` (2026-11-27): for every run scored correct, whether the value submitted
  with the decision is within 5 % of the corrected release's value at the task state; units are not converted, so a value in
  another unit counts as differing. Descriptive; no outcome is rescored.
- `harness/guard_verdicts.py` -> `results/guard-verdicts.json` (2026-11-18): what the guard's verdict "consistent" meant in the main
  study's runs. The notice in arm C described "consistent" as "no identity failed", whereas the attribution rule returns
  "consistent" when no failed identity implicates or leaves ambiguous a returned output. The script counts the library calls whose
  verdict was "consistent" although an identity had failed, the arm-C runs that received such a verdict, and the calls among them
  whose returned values differed from the second implementation's by more than 1 %.
- `harness/shared_failure.py` -> `results/shared-failure.json` (2026-11-18): a sensitivity model of failures shared between the
  library and the second implementation. Beta is the share of all runs on consequential tasks with the defective release, the same
  in every family, that are given the outcome assumed for a second implementation that carries the library's defect; the share of
  wrong decisions is modelled as (1 - beta) times arm D's plus beta times an assumed share (arm B's, arm A's or one), per family,
  pooled as in the confirmatory analysis with its bootstrap seed and draw order. The output gives the largest beta at which the
  reduction against arm A is still 20 points, the beta at which the share equals arm B's, a grid, the number of arm-D runs in which
  the agent never received a defective value, and how many bootstrap resamples lie at the bounds 0 and 1. A model, not a
  measurement: no run showed an agent two agreeing wrong values.
- `amend3/harness/posthoc_amend3.py` -> `amend3/results/posthoc-amend3.json`: replay of the withholding rule's condition over the run
  logs of the final experiment, and its runs counted by outcome (see `amend3/DEVIATIONS.md`).

Two figure scripts were added with these analyses and estimate nothing: `harness/figures_amend3.py` plots numbers read from
`amend3/results/analysis-amend3.json` and `amend3/results/posthoc-amend3.json`, and `harness/figure_design.py` draws the schematic
of the study design.
