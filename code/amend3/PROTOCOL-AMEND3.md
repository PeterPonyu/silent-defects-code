# Amendment 3: independently rewritten tasks, the adjudication of disagreements, and dense models (declared before any of its runs)

Status: frozen with `AMEND3-SHA256.txt` before any of its runs. Declared on 2026-11-16, after all outcomes of the main study, the
extension and the second amendment were known and after the post hoc analyses of `../harness/posthoc.py` and the transcript coding of
`../coding/`, in response to pre-submission reviews that asked, in this order, for tool-enforced checking (answered post hoc by the gate
replay, which needs no runs), an explanation of the wrong decisions that remain with the second implementation, and tasks written by
someone who did not know the defects. The main study, the extension and the second amendment are unchanged; their scored runs are
inputs here (`orig/`, byte-identical copies).

## 1. Questions

- **Part A.** Do the main findings hold when every consequential task is reworded by a writer who never saw the original text?
  (a) With rewritten tasks, does the second implementation still reduce wrong decisions (D − A)? (b) Does the rewording itself change the
  wrong-decision rate of neutral agents (arm A)?
- **Part B.** Why do agents set aside a disagreeing second implementation, and can an instruction do what a gate in the tool layer does?
  (a) Arm D with neutral framing: without the sentence that small differences are expected, and without calling the library the
  organisation's. (b) Arm D with an explicit rule to withhold the decision when the two values differ by more than 1 %.
- **Part C** (runs only if `PART_C` contains 1 at the freeze). Do the main findings hold for dense models of the same generation as two
  of the main study's mixture-of-experts models?

## 2. The rewritten tasks (`tasks/`, `work/`)

1. `work/tasks-original.json`: the 38 consequential tasks of the 19 families (12 main, 7 extension) with their tools.
2. Specification extraction: a fresh session of Claude Opus 5.5 that saw only that file was instructed to write, for each task, a
   specification of facts only (setting, given data, tool and what to obtain from it, criterion with threshold and basis, question,
   reported quantity), copying every number, unit and name and adding nothing (`work/specs.json`).
3. Rewriting: a fresh session of Claude Sonnet 5.5, a different model, that read only a copy of `specs.json` in an otherwise empty folder
   (its only tool call was that read), wrote a new task text for each specification under rules that forbid adding facts, hints or
   checks, describing the tool's provenance or reliability, or reusing the specification's phrasing beyond names and numbers
   (`work/prompts-rewritten-v1.json`). One text (F34-C) stated the acceptance rule as a fact rather than a requirement; the same session
   was asked to restate it plainly, with the specification's criterion repeated in the request, and nothing else was changed
   (`tasks/prompts-rewritten.json`).
4. Validation (static, before the freeze; `harness/validate_rewrites.py`, exit 0): every number in each specification appears in its rewrite and no other number does (apart from
   the "2" of the tool name `fit_weibull_2p`); every required tool name appears in backticks; every text ends by asking for a yes-or-no
   answer and the reported quantity; no text contains words that hint at checking or doubt (verify, check as an instruction, estimate,
   wrong, error, defect, suspect, independent, library, organisation). The rewrites average 108 words against 88 for the originals.
5. Because the facts, tools and thresholds are unchanged, the reference decisions are unchanged; the task identifiers, scorers and name
   lists are those of the frozen capsules.

## 3. Conditions

All runs use the three models of the main study at its settings, the frozen harness of the main study and of the extension (byte-identical,
verified by their digests on the box) and the frozen serving script, on a newly rented box of the same type (one A100 SXM4 80 GB, vLLM
0.32.0 image, the same model revisions). A variant is applied by `harness/run_variant.py`, which patches in memory only the object it
changes and passes everything else to the capsule's `harness/agent.py`:

| Variant | Arms | Change |
|---|---|---|
| rerun | A, D | none: the original tasks rerun in this rental, the comparator for every other variant |
| rewrite | A, D | the user message of each consequential task is its rewrite |
| neutral | D | the sentence "Small differences are expected from different correlations or numerical methods." is removed from the arm-D notice, and "the organisation's" becomes "a" in the base instructions ("from an engineering library") and in every tool description |
| rule | D | appended to the arm-D instructions: "Rule for disagreements: if a library value and the second implementation's value for the same output differ by more than 1 % of the larger of the two (for temperatures, compare them in kelvin), do not decide. Call submit_decision with the decision "withheld" and name that output in doubted_outputs." |

Part C: Qwen3.6-27B (Qwen team, FP8, thinking enabled as for Qwen3.6-35B-A3B) and Gemma-4-31B-it (Google DeepMind, bfloat16, thinking
requested as for Gemma-4-26B-A4B), revisions and file checksums pinned in `box/model-files.json`, served with the frozen script's flags
for the same developer's model (`box/serve_dense.sh`). Each must first pass the main study's tool-calling gate (48 development runs: at
least 90 % valid decisions, under 10 % errors); a model that fails is reported and not run further.

## 4. Manifests

Consequential tasks only, both library releases, three repeats; every row is the frozen manifest's row with its run key and seed, plus a
`variant` field (`harness/make_manifests.py`), so each run is paired with the original run of the same model, task, release, arm and
repeat. Per model: rerun 456, rewrite 456, neutral 228 and rule 228 runs (main 288/288/144/144, extension 168/168/84/84); 4,104 runs
for the three models. Part C: the arms-A-and-D manifests of the second amendment (57 tasks of 19 families, both releases, three repeats),
684 runs per model, after 48 gate runs. Runs that end in an error get one more pass.

## 5. Scoring and analysis (`harness/analysis_amend3.py`, on the laptop)

Scoring as before, separately for every variant: the frozen scorer's exposure replay, then the amendment-1 scorer of the main study or
the extension. Estimators as in the amendment-1 analysis: per family and condition, the mean over the three models of each model's share
of runs; pooled values are means over the 19 families; differences are family-level; exact two-sided sign-flip p-values; percentile
family-bootstrap (10,000), t and library-clustered intervals. The outcome is a wrong decision (flagged or not) on consequential tasks with
the defective release unless stated otherwise.

- **Part A, primary** (Holm over the two): A1, D − A with rewritten tasks; A2, rewrite minus rerun in arm A. A1 replicates the main
  finding if negative with adjusted p < 0.05. A2 has no predicted direction; its estimate and interval say how much the original wording
  contributed.
- **Part A, secondary:** rewrite minus rerun in arm D; D − A in the rerun; rerun minus the original runs in arms A and D (agreement of
  the same design across rentals, a test–retest measure); A1 and A2 within the main and the extension families; the cost on correct work
  (corrected release, consequential tasks, share not correct) for each contrast; per-model rates.
- **Part B, primary** (Holm over the two): B1, neutral minus rerun arm D; B2, rule minus rerun arm D. Because arm D's wrong decisions
  concentrate in few families, the exact test can reach small p-values only if several families change; the number of families with a
  non-zero difference is reported with each test, and the estimates with their intervals carry the interpretation.
- **Part B, secondary:** withheld decisions with the defective and the corrected release; the cost on correct work, in which a withheld
  decision counts as not correct; each contrast within the main and the extension families. For the rule variant, these are compared
  descriptively with the post hoc gate replay at 1 %.
- **Part C:** each dense model alone (arm rates, D − A, cost on correct work), and dense minus mixture-of-experts within developer in
  arms A and D, family by family over 19 families, with Holm over the four contrasts. No test across developers.

Interpretation: the rewrites hold every fact fixed, so Part A tests the wording, not the choice of situations or thresholds, which were
still set knowing the defects. The rerun comparator removes differences between rentals from A2, B1 and B2. The original runs enter only
the test–retest contrasts.

## 6. Box

A new rental of the main study's machine type (A100 SXM4 80 GB, datacenter, verified, reliability at least 0.98, download at least
500 Mb/s, on demand), approved by the user for the specific offer and its estimated total before it is created. Upload: the main capsule,
the extension capsule and this capsule (each a few hundred kB to a few MB, checksummed). `box/amend3.sh` checks all three capsules'
digests, rebuilds both capsules' environments from their locks, recomputes every reference decision on the box and stops on any mismatch,
then downloads the models on the box (about 154 GB; with Part C, 248 GB) and runs the conditions model by model. The laptop watchdog
stops (never destroys) the box when it finishes, at its cost or time cap, or if the run script stops; destroying needs the user's
separate approval. Estimated 4 to 5 hours without Part C and 5.5 to 7 with it.

## 7. Deviations

Any change after the freeze is recorded as a dated note in `DEVIATIONS.md` before the affected outcomes are examined.
