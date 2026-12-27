# Deviations from PROTOCOL-AMEND2.md

## 1. Exact sign-flip tests and t intervals over nineteen families (recorded 2026-11-16, after the outcomes were examined)

**What the protocol declared.** Section 4.1: "Exact two-sided sign-flip tests; family bootstrap, t and library-clustered 95 % intervals."

**What the frozen code did.** `harness/analysis_amend2.py` calls the amendment-1 building blocks unchanged. With more than 16
families, `analysis_v2.signflip` estimates the p-value from 100,000 random sign assignments (seed 1) instead of enumerating them.
With more than 14 families, `analysis_v2.t_interval` uses the quantile 2.0; the correct value for 18 degrees of freedom is 2.101.
Every reasoning contrast and every within-setting D - A in this amendment has 19 families, so those p-values in
`results/analysis-amend2.json` are random-draw estimates and those t intervals are about 5 % too narrow. The added model's contrasts
(12 and 7 families) were already exact, with correct t quantiles, and are unchanged. The mismatch was noticed during a later check of the manuscript, after
all outcomes had been examined.

**What was done.** `../harness/exact_19.py` takes the per-family differences written by the frozen analysis, unchanged. For each
19-family contrast it computes:
- the exact two-sided p-value over all 2^19 = 524,288 sign assignments, using the same statistic and tie rule as `signflip`;
- the Holm adjustment over the two primary tests;
- the t interval with the correct quantile (a recomputation, not an exact method).

Its output is `../results/exact-19-families.json`. Means, bootstrap intervals and library-clustered intervals are copied, not
recomputed. The manuscript reports the exact values as the declared tests. The pooled 19-family block of the extension
(`../ext/results/analysis-ext.json`) gets the same treatment so that all 19-family p-values in the manuscript are computed one way;
that change is recorded against the extension's protocol in `../ext/DEVIATIONS.md`.

**Consequence.** One conclusion changes.

| Test | Random-draw p (frozen code) | Exact p | Exact p, Holm |
|---|---|---|---|
| RD1, thinking on minus off, arm A | 0.0491 | 0.0506 (26,528 of 524,288) | 0.0506 |
| RD2, gpt-oss high minus low, arm A | 0.0001 | 0.00012 (64 of 524,288) | 0.00024 |

Under the declared exact test, RD1 is not significant at 0.05. Its library-clustered interval (−30.4 to 1.3) already crossed zero.
RD2 is unaffected. No secondary result crosses 0.05 between the two methods. The p-value for Gemma 4 alone in arm A moves from
0.0399 to 0.0418.
