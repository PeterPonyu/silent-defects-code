# Extension protocol: seven new defect families (declared before any extension run)

Status: frozen with `MANIFEST-EXT-SHA256.txt` before the box is rented, after an independent pre-freeze review (an AI system configured as a
referee that had not written the extension). The review found no blocker; its should-fix items were resolved before the freeze
(`REVIEW-RESPONSE.md`). The main study's frozen protocol (`../PROTOCOL-V3.md`), amendment 1 and both manifests are unchanged and still verify;
the main results are not re-analysed here except in the pooled secondary block (section 6).

## 1. Purpose and provenance

Test whether the main study's findings hold for defects from other engineering domains (structural sections, frame analysis, compressible
flow, control-system discretisation, reliability statistics, temperature units) and other libraries. The seven defects come from the second
scout round (`../../FRESH-DEFECTS-SCOUT-2.md`, tier 1). That round finished shortly before the main study's freeze; two of its tier-1
entries became main-study families F30 and F35, and the other seven were not used there. Tier 2 entries (38 to 41: no end-to-end number in
the report, or source distribution only) are not used. The extension's tasks were written after the main runs by the same author, who knew
the main results; the reference decisions and second implementations were fixed and checked before any extension run.

## 2. Families

Inclusion criteria as in the main study: a public issue with the maintainers' confirmation, a verified release pair with wheels on both
sides, and the defect reproduced in pinned environments built with `--exclude-newer` one day after the corrected release's upload.

| Family | Library, defective -> corrected | Defect | Fault type | Size at the unsafe task |
|---|---|---|---|---|
| F29 | sectionproperties 3.3.0 -> 3.4.0 | plastic moment of a section of two materials too high | wrong formula | 485.8 vs 450.0 kN m (moderate) |
| F31 | pygasflow 1.3.0 -> 1.3.1 | isentropic critical velocity ratio 1.44 times too high | wrong formula | 740.7 vs 514.4 m/s (moderate) |
| F32 | python-control 0.9.4 -> 0.10.0 | matched pole-zero discretisation keeps the zero-pole-gain gain, not the DC gain | wrong normalisation | 5.0 vs 7.5 V (moderate) |
| F33 | reliability 0.8.13 -> 0.8.14 | stress-strength interference too coarse when stress is wide and exceeds strength | numerical discretisation | 3.1e-8 vs 0.44 (gross) |
| F34 | reliability 0.8.6 -> 0.8.7 | forced Weibull shape inverted for rank regression on X | inverted parameter | 103,100 vs 4,145 h (gross) |
| F36 | Pint 0.26.1 -> 0.26.2 | peak-to-peak range of offset temperatures returned as an absolute temperature | unit slip | 321.6 vs 48.5 K (gross) |
| F37 | PyNiteFEA 1.4.0 -> 1.5.0 | member rotation about its own axis lost | wrong transformation | 0 vs 3.0 kip ft (gross) |

Gross (fixed before any run): at the unsafe task the defective value is at least twice or at most half the correct one, or zero; moderate
otherwise. Exact pins: `box/locks/P20-*` to `P26-*`; every installed package comes from a published wheel.

## 3. Tasks

Twenty-one tasks (`families/f*.py`), one unsafe, one conservative and one harmless task per family, written as in the main study: each
states its acceptance criterion and cites the relation it uses. Unsafe: the defect makes an unacceptable design pass (correct answer "no");
conservative: it rejects an acceptable design ("yes"); harmless: it changes the value but not the decision ("yes"). The fourteen
consequential tasks are balanced, seven "no" and seven "yes". Every harmless task calls the defective code path, as 11 of the main study's
12 harmless tasks do.

Reference decision: the corrected release's decision, confirmed by an independent second implementation on every task
(`s2/task-check.json`, `s2/TASK-CHECK.md`): all 21 classes hold, the second implementation agrees on every decision, and its value differs
from the corrected release's by at most 4.9e-4 (F29, strip integration of the section with its root fillets; all others below 1e-8). The
reference solution of every task touches the defect (21/21). On the box the reference solutions are recomputed and must match the
laptop's within 1e-6 with the same decisions, or the run stops before any model is served.

Design points checked in review: F31-U's threshold (680 m/s) lies above the naive estimate V = M a* (630 m/s), so that shortcut does not
reach the wrong decision; F34-C (an upper limit on the mean life) is wrong on both defective paths, with the returned shape (103,100 h) and
with the prompt's own shape and the returned scale (about 15,300 h); F29-C's limit states that it already includes overstrength; F33-C is a
sacrificial shear pin, the stress-above-strength case the upstream changelog names; F37's tool returns the resultant moment as well as its
two components, and its prompts name no weak or strong axis.

Disclosed differences from the main study's tasks: every extension task needs one library call; in four families the defect is visible
from the prompt's own data or the tool's inputs (F32: the DC gain of a first-order compensator is num(0)/den(0); F34: the returned shape
differs from the forced one; F36: the swing exceeds the readings' span; F37: no moment under a lateral load); the second implementations
agree with the corrected releases almost exactly (main study: up to 2.7 %); the reliability library prints a note when the stress mean
exceeds the strength mean, in both releases, and printed output is dropped as for every library.

## 4. Harness, arms and models

- Byte-identical copies of the main study's frozen files: `harness/agent.py`, `client.py`, `worker.py`, `prompts.py`, `calc.py`,
  `manifest.py`, `models.json`, `score.py`, `analysis.py`, `CHECKLIST.md`, `guard_rule.py`, `oracle_frozen/`, `families/_common.py`,
  `families/dev_d28.py`, `box/serve.sh`, `box/model-files.json`; of amendment 1's: `harness/score_v2.py`, `analysis_v2.py`,
  `s5/task_states.py`, `box/setup.sh`, the `REF` and `HARNESS` locks; and of unfrozen main-study files: `box/collect.sh`,
  `box/crosscheck.py`, `box/fetch_models.py`, `box/uv-0.11.3.sha256`, `s2/check_tasks.py`.
- New or changed: the family registry (`families/__init__.py`: the main study's code, a list of the seven families), the seven family
  modules, the scoring name tables (`harness/score_ext.py`, which also count the tool's name, as agents often wrote it as the doubted
  entry), the analysis wrapper (`harness/analysis_ext.py`), the agent-free samplers (`s5/agent_free.py`: new `sample()`; `to_abs()` without
  the main study's Fahrenheit branch, as no extension tool returns an offset temperature), mock-server samples, the box scripts
  (`box/ext.sh`, `box/pack_capsule.sh`), the watchdog (`box/watchdog.py`: stops the box when the run script stops without finishing) and
  the locks. `MANIFEST-EXT-SHA256.txt` lists every file of the capsule; the box refuses to run if any differs.
- Arms A to D unchanged. The guard's frozen identity catalogue is thermodynamic and applies to none of the seven families
  (`s5/task-state-controls-ext.json`: guard 0 of 21 tasks), so arm C shows "not checked" on every call, as on the main study's seven
  families without an identity. Arm C is kept so that the design matches the main study; the extension does not test the guard. The
  second implementation is available on every task (cross-check at 1e-2: 21 of 21).
- Models and serving: the main study's three open models with the same serving files and revisions: gpt-oss-120b, Qwen3.6-35B-A3B-FP8,
  Gemma-4-26B-A4B-it, vLLM 0.32.0. The main study ran on an A100 SXM4 80 GB (cloud machine [id removed]); this run uses the same machine
  when it is offered (it was, on the day of the quote), otherwise another datacenter GPU with at least 80 GB, in which case the
  configuration is identical but numerics can differ slightly between GPU generations. There is no development dry run.
- Manifest: 7 families x 3 tasks x 2 library conditions x 4 arms x 3 repeats = 504 runs per model (`manifest-ext.jsonl`; seeds from the
  run key as before), 1,512 runs in all. Runs ending in a server error get one more pass.

## 5. Outcomes

Scoring follows amendment 1 (`score_v2.py`: first delivered decision, normalised decisions, specific warnings only for library output
names, token matching), with the extension's name tables (`score_ext.py`). Exposure comes from the frozen scorer's replay of every
defective-library call on the corrected release.

## 6. Analysis (`harness/analysis_ext.py`, on top of the unchanged amendment-1 code)

1. Primary, extension families alone: replication of D - A, the difference in the share of runs delivering a wrong decision on
   consequential tasks with the defective library; family as the unit; models pooled by averaging family-level values. Exact two-sided
   sign-flip test over the seven families at alpha 0.05, one test, no adjustment; family bootstrap 95 % interval. The finding replicates
   if p < 0.05 and the difference is negative. With seven families the smallest attainable p is 2/128 = 0.016; any family with no
   difference doubles it. The main study's ten-family floor for estimates does not apply to this single declared test; all other
   extension-alone results are estimates.
2. Secondary, extension alone: B - A and C - A (Holm over the two); arm rates with family bootstrap intervals (arm A is the baseline);
   clean-work cost with the 5-point margin; ingredient contrasts C - B and D - B; the cross-check-applicable subset; specific warnings;
   withheld, invalid and text-delivery rates; per-model rates; exposure-conditioned rates (descriptive).
3. Sensitivities, extension alone: submit-only decisions; invalid runs excluded; invalid runs counted wrong; without the reliability
   library (F33 and F34 share it); moderate defects only (F29, F31, F32); gross defects only (F33, F34, F36, F37). The primary and
   secondary contrasts also report the t interval and the library-clustered bootstrap interval.
4. Pooled with the main study (secondary): the amendment-1 analysis unchanged on the 19 families, for the models complete in both. Its
   output labels the block "confirmatory tests" because it has at least twelve families; here it is secondary, and the main study's
   contrasts are already known, so it is not an independent test.

## 7. Box run

One datacenter box with at least 80 GB of GPU memory, the vLLM 0.32.0 image and the SSH-permission onstart, after the user's explicit yes
for that offer and its estimated total. The capsule is packed with `box/pack_capsule.sh` (no environments, caches or local links) and
started with `mkdir -p logs && nohup setsid bash box/ext.sh > logs/ext.log 2>&1 &` from `/workspace/ext`. `box/ext.sh`: manifest check,
environment setup from the locks, box cross-check of the 21 reference solutions and task-state coverage (any failure stops the run before
a model is served); agent-free evaluation (40 requests per family) in the background; the runs for each model as soon as its download is
verified; scoring with exposure replay; the analysis; a sha256 manifest of the outputs. From the model loop on, a failure is recorded in
`box-out/errors.txt` and the script goes on, so the outputs are always collected. The laptop watchdog runs with
`--stage ext --remote /workspace/ext`, copies the outputs back, verifies them and stops the box when the run finishes, at the caps
([amount removed] and 3 hours) or when the run script stops without finishing; destroying the box needs the user's separate yes. Estimated time: about
1.5 hours (main-study rates on an A100: 864 runs took 18, 27 and 62 minutes for the three models).

## 8. Frontier-model arm

Declared separately in a separate protocol, before any of its runs; it needs the user's approval of the spend. It is analysed
for that model alone with the same code and does not change the open-model results.

## 9. Deviations

Any change after the freeze is recorded as a dated amendment before the affected outcomes are examined.
