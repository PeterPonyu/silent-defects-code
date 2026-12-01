# Deviations from PROTOCOL-EXT.md

## 1. Pooled 19-family block reported with exact p-values (recorded 2026-11-16, after the outcomes were examined)

Section 6.4 declared the pooled analysis with the main study as "the amendment-1 analysis unchanged on the 19 families". With more
than 16 families that code estimates sign-flip p-values from 100,000 random sign assignments and uses the t quantile 2.0. The
manuscript instead reports, for this secondary block, exact p-values over all 2^19 sign assignments and t intervals with the correct
quantile for 18 degrees of freedom, computed by `../harness/exact_19.py` from the per-family differences in
`results/analysis-ext.json` (output: `../results/exact-19-families.json`). This was done so that every 19-family p-value in the
manuscript is computed the same way as those of amendment 2, which declared exact tests (`../amend2/DEVIATIONS.md`).
No conclusion changes: B - A, C - A, D - A and D - B stay below 0.0001 and C - B moves from 0.8553 to 0.8555. Means, bootstrap and
library-clustered intervals are unchanged. The extension-alone analyses (seven families) were exact as declared and are unaffected.
