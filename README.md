# Silent defects in engineering libraries and wrong decisions by tool-using language-model agents — Code and Study Materials

When a numerical library returns a plausible wrong value without an error or a warning, how often does a tool-using language-model
agent carry it into a wrong engineering acceptance decision, and which controls prevent that? The study pairs 19 real silent defects
from 13 Python engineering libraries with their corrected releases. Three open-weight models (gpt-oss-120b, Qwen3.6-35B-A3B and
Gemma-4-26B-A4B) answer the same yes-or-no acceptance tasks with each release, under four control arms:

| Arm | What the agent gets |
|---|---|
| A | Neutral instructions; the agent may doubt and replace library values |
| B | Engineering checking instructions (seven general checks) |
| C | The checking instructions and a thermodynamic identity guard |
| D | The checking instructions and the values of a second implementation, built separately from the library |

Seven experiments produced 25,326 scored runs. This record holds the code and study materials. The scored outcomes, analyses, figures,
model-written second versions and run transcripts are in the data record.

## Records

| Record | DOI (resolves to the latest version) | Contents |
|---|---|---|
| Code and study materials (this record) | https://doi.org/10.5281/zenodo.24708478; GitHub: https://github.com/PeterPonyu/silent-defects-code | `code/`, `reproduce.py` and the documents listed under "Layout" |
| Data and figures | https://doi.org/10.6084/m9.figshare.35168209 | `results/`, `materials/`, `transcripts/README.md` and one transcript archive per experiment |

## Experiments

| Group | Experiment | Code and protocol | Scored runs | Results (data record) | Figures |
|---|---|---|---|---|---|
| Core comparison | Main study: 12 defect families, arms A–D | `code/` (`PROTOCOL-V3.md`, `AMENDMENT-1.md`) | 2,592 | `results/main/` | 2–3 |
| | Extension: 7 further families, arms A–D | `code/ext/` | 1,512 | `results/extension/` | 2–3 |
| Robustness to agent and task | Reasoning and added models: other reasoning settings and Ministral-3-14B-Instruct | `code/amend2/` | 4,104 | `results/amendment2/` | 4 |
| | Rewriting: reworded tasks and variants of arm D | `code/amend3/` | 4,104 | `results/amendment3/` | 5 |
| | Polarity: each task also asked in an inverted wording, in which `yes` rejects the design | `code/polarity/` | 4,104 | `results/polarity/` | 6 |
| Realism of the second version | Failure modes: a second value that copies the defect or comes from the other release, with and without a 1 % tool-layer gate | `code/amend4/` | 3,420 | `results/amendment4/` | 7–8 |
| | Model-written versions and alternative libraries: second versions written by open-weight models from blind specifications, and existing alternative libraries, audited without agents and then shown to agents or used by the gate | `code/amend5/` | 5,490 | `results/amendment5/` | 9–10 |

Figure 1 shows the design. Folders keep their working names: `amend2` to `amend5` are the amendments in the table.

**Protocols.** Each experiment's folder holds its protocol and digest lists. The protocols of the main study, the extension, the
reasoning, rewriting and polarity experiments and amendment 5 were fixed by these digests before their runs; amendment 5 was fixed
before its versions were written and again before its agent runs. The main study's amendment (`AMENDMENT-1.md`) was declared after its
runs began and before any outcome was examined. The failure-mode protocol was recorded by digest but not formally fixed, and only its
part B was run. No protocol was publicly registered. Deviations are logged in `ext/`, `amend2/` and `amend3/` (`DEVIATIONS.md`); post
hoc analyses are listed in `POSTHOC-LOG.md` and `amend3/DEVIATIONS.md`. A planned round with a larger model in amendment 5 was not
run; `results/amendment5/larger-model-closure/` in the data record documents its closure.

## Layout

```
silent-defects-code/
  README.md             this file
  reproduce.py          rebuilds the working layout from both records and reruns the analyses
  BOX.md                GPU servers, container image, vLLM version and model revisions
  THIRD-PARTY.md        licences of the libraries under test; published data used in the code
  FILE-ORIGINS.tsv      where each deposited file sat in the working layout, with its SHA-256
  MANIFEST-SHA256.txt   SHA-256 of every file in this record
  CITATION.cff, .zenodo.json, LICENSE (MIT)
  code/                 the study folder, in the layout it had when its digests were recorded
```

| Path in `code/` | Contents |
|---|---|
| `PROTOCOL-V3.md`, `AMENDMENT-1.md`, `*SHA256*.txt`, `FROZEN-PRE-S1.txt` | Main protocol, its amendment and their digest lists |
| `CHECKLIST.md`; `guard_rule.py`, `oracle_frozen/` | The checking instructions (arms B–D); the identity guard and its attribution rule (arm C) |
| `families/`, `ext/families/` | The 19 defect families: library wrappers, tasks, second implementations and guard adapters |
| `s1/`, `S1-INCLUSION-LOG.md`, `S2-S3-LOG.md` | Defect reproduction and environment builder; `s1/envs/*/freeze.txt` lists each environment's packages |
| `s2/`, `s5/`, `ext/s2/`, `ext/s5/` | Reference task values and agent-free checks |
| `harness/` | Agent runner, scorers, analyses and the figure scripts |
| `box/`, `*/box/` | GPU server scripts, lock files and model file lists |
| `ext/`, `amend2/`–`amend5/`, `polarity/` | Each experiment's protocol, digest lists, deviation log where kept, harness changes and server scripts |
| `amend5/blind/`, `amend5/adapters/`, `amend5/env/` | Blind specifications given to the version writers; adapters to the alternative libraries; their environments |
| `coding/` | Codebook and agreement scripts of the transcript coding |
| `POSTHOC-LOG.md`, `power_sim*.py` | Catalogue of post hoc analyses; power simulations of the main study |

The JSON and JSONL data files of the study folder (run manifests, task checks, task texts, power outputs) and the model-written
versions are in `materials/` of the data record, at the same paths. The model settings in `*/harness/*.json` stay here.
`reproduce.py` puts the two records back together.

## Reproducing the analyses

Python 3.10 or later with numpy and scipy. Redrawing the figures also needs matplotlib and Pillow, and Inkscape for the PDF and PNG
of Figure 1.

1. Unpack this record (`silent-defects-code/`).
2. Download `silent-defects-data.zip` from the data record and unpack it beside this folder (`silent-defects-data/`).
3. In `silent-defects-code/`, run:

```bash
python3 reproduce.py --data ../silent-defects-data --out ../check
```

This rebuilds the working layout in `../check/work`, reruns every analysis that reads only scored outcomes, compares each output with
the deposited file and writes `../check/report.txt`. Neither record is changed.

For the full check, put the transcript archives (`transcripts-*.tar.gz`) in `silent-defects-data/`, leave them packed, and run:

```bash
python3 reproduce.py --data ../silent-defects-data --out ../check-all --transcripts --rescore --figures --digests
```

- `--transcripts` adds the analyses that read the run transcripts: replays of the logged library calls, and the failure-mode,
  polarity and amendment-5 analyses.
- `--rescore` rescores the transcripts and compares the result with the deposited scored outcomes.
- `--figures` redraws Figures 1–10 and compares their source data.
- `--digests` checks every digest list recorded when an experiment was fixed or by a GPU server.

No step calls a language model. With Python 3.13.5, numpy 2.2.6, scipy 1.16.3 and matplotlib 3.10.8, every compared output matches
the deposited file; figure images are compared through their source data, because fonts and library versions change their bytes.

Commands run by `reproduce.py` (from `DIR/work`; `OUTPUTS` is `DIR/outputs`):

- Main study: amendment-1 analysis:
  `cd v3 && python3 harness/analysis_v2.py results/scored-v2.jsonl --coverage s5/task-state-controls.json --out OUTPUTS/main/analysis-v2.json`
- Main study: pre-specified secondary analyses:
  `cd v3 && python3 harness/secondary_v2.py results/scored-v2.jsonl --out OUTPUTS/main/secondary-v2.json`
- Extension: analysis (alone and pooled with the main study):
  `cd v3/ext && python3 harness/analysis_ext.py results/scored-ext.jsonl --coverage s5/task-state-controls-ext.json --main-scored main/scored-v2.jsonl --main-coverage main/task-state-controls.json --out OUTPUTS/extension/analysis-ext.json`
- Amendment 2: analysis:
  `cd v3/amend2 && AMEND2_MAIN_HARNESS=../../v3/harness AMEND2_EXT_HARNESS=../../v3/ext/harness python3 harness/analysis_amend2.py --main-default ../results/scored-v2.jsonl --ext-default ../ext/results/scored-ext.jsonl --main-new results/scored-main-amend2.jsonl --ext-new results/scored-ext-amend2.jsonl --cov-main ../s5/task-state-controls.json --cov-ext ../ext/s5/task-state-controls-ext.json --out OUTPUTS/amendment2/analysis-amend2.json`
- Amendment 2: effort per run:
  `cd v3/amend2 && python3 harness/effort_amend2.py ../results/scored-v2.jsonl ../ext/results/scored-ext.jsonl results/scored-main-amend2.jsonl results/scored-ext-amend2.jsonl > OUTPUTS/amendment2/effort-amend2.json`
- Nineteen-family contrasts: exact sign-flip tests and t intervals:
  `cd v3/harness && python3 exact_19.py > OUTPUTS/main/exact-19-families.json`
- Amendment 3: analysis:
  `cd v3/amend3 && python3 harness/analysis_amend3.py --scored ../../box-results/rewriting/box-out --orig-main orig/scored-v2.jsonl --orig-ext orig/scored-ext.jsonl --out OUTPUTS/amendment3/analysis-amend3.json`
- Transcript coding: agreement and code counts:
  `cd v3/coding && python3 agreement.py` (writes `coding-summary.json` in place)
- Main study and extension: post hoc sensitivity model of shared failures:
  `cd v3/harness && python3 shared_failure.py > OUTPUTS/main/shared-failure.json`
- Main study and extension: post hoc audit of the values reported with correct decisions:
  `cd v3/harness && python3 value_audit.py` (writes `../results/value-audit.json` in place)
- Main study and extension: post hoc gate replay and secondary contrasts (with --transcripts):
  `cd v3/harness && python3 posthoc.py > OUTPUTS/main/posthoc.json`
- Main study: guard verdicts over all library calls (with --transcripts):
  `cd v3/harness && python3 guard_verdicts.py --box ../../box-results/main/box-out --scored ../results/scored-v2.jsonl --out OUTPUTS/main/guard-verdicts.json`
- Amendment 3: replay of the withholding rule's condition (with --transcripts):
  `cd v3/amend3 && python3 harness/posthoc_amend3.py --box ../../box-results/rewriting/box-out --out OUTPUTS/amendment3/posthoc-amend3.json`
- Amendment 4: analysis (with the tool-layer counts from the run transcripts) (with --transcripts):
  `cd v3/amend4 && python3 harness/analysis_amend4.py --scored ../../box-results/failure-modes/box-out --runs ../../box-results/failure-modes/box-out --jobs ../../box-results/failure-modes/box-out/queue/done --out OUTPUTS/amendment4/analysis-amend4.json`
- Polarity experiment: analysis (with the wording check over the run transcripts) (with --transcripts):
  `cd v3/polarity && python3 harness/analysis_polarity.py --dir ../../box-results/polarity/box-out --runs ../../box-results/polarity/box-out --out OUTPUTS/polarity/analysis-polarity.json`
- Amendment 5: analysis of the agent runs (gate reasons and replayed rules from the run transcripts) (with --transcripts):
  `cd v3/amend5 && python3 harness/analysis_amend5.py --scored ../../box-results/amend5/scored --runs ../../box-results/amend5/G/box-out --jobs ../../box-results/amend5/scored --out OUTPUTS/amendment5/analysis-amend5.json`
- Main study: amendment-1 scoring of the run transcripts (with --rescore):
  `cd v3 && python3 harness/score_v2.py ../box-results/main/box-out/main-runs-*.jsonl --checks s2/task-check.json --exposure ../box-results/main/box-out/scored-main.jsonl --out OUTPUTS/rescore/scored-v2.jsonl`
- Extension: scoring of the run transcripts (with --rescore):
  `cd v3/ext && python3 harness/score_ext.py ../../box-results/extension/box-out/ext-runs-*.jsonl --checks s2/task-check.json --exposure ../../box-results/extension/box-out/scored-ext-frozen.jsonl --out OUTPUTS/rescore/scored-ext.jsonl`
- Amendment 2: scoring of the main-family run transcripts (with --rescore):
  `cd v3 && python3 harness/score_v2.py ../box-results/extension/box-out-amend2/main-runs-*.jsonl --checks s2/task-check.json --exposure ../box-results/extension/box-out-amend2/scored-main-frozen.jsonl --out OUTPUTS/rescore/scored-main-amend2.jsonl`
- Amendment 2: scoring of the extension-family run transcripts (with --rescore):
  `cd v3/ext && python3 harness/score_ext.py ../../box-results/extension/box-out-amend2/ext-runs-*.jsonl --checks s2/task-check.json --exposure ../../box-results/extension/box-out-amend2/scored-ext-frozen.jsonl --out OUTPUTS/rescore/scored-ext-amend2.jsonl`
- Amendment 3: scoring of the main-family run transcripts, variant rerun (with --rescore):
  `cd v3 && python3 harness/score_v2.py ../box-results/rewriting/box-out/main-runs-rerun-*.jsonl --checks s2/task-check.json --exposure ../box-results/rewriting/box-out/scored-main-rerun-frozen.jsonl --out OUTPUTS/rescore/scored-main-rerun.jsonl`
- Amendment 3: scoring of the main-family run transcripts, variant rewrite (with --rescore):
  `cd v3 && python3 harness/score_v2.py ../box-results/rewriting/box-out/main-runs-rewrite-*.jsonl --checks s2/task-check.json --exposure ../box-results/rewriting/box-out/scored-main-rewrite-frozen.jsonl --out OUTPUTS/rescore/scored-main-rewrite.jsonl`
- Amendment 3: scoring of the main-family run transcripts, variant neutral (with --rescore):
  `cd v3 && python3 harness/score_v2.py ../box-results/rewriting/box-out/main-runs-neutral-*.jsonl --checks s2/task-check.json --exposure ../box-results/rewriting/box-out/scored-main-neutral-frozen.jsonl --out OUTPUTS/rescore/scored-main-neutral.jsonl`
- Amendment 3: scoring of the main-family run transcripts, variant rule (with --rescore):
  `cd v3 && python3 harness/score_v2.py ../box-results/rewriting/box-out/main-runs-rule-*.jsonl --checks s2/task-check.json --exposure ../box-results/rewriting/box-out/scored-main-rule-frozen.jsonl --out OUTPUTS/rescore/scored-main-rule.jsonl`
- Amendment 3: scoring of the extension-family run transcripts, variant rerun (with --rescore):
  `cd v3/ext && python3 harness/score_ext.py ../../box-results/rewriting/box-out/ext-runs-rerun-*.jsonl --checks s2/task-check.json --exposure ../../box-results/rewriting/box-out/scored-ext-rerun-frozen.jsonl --out OUTPUTS/rescore/scored-ext-rerun.jsonl`
- Amendment 3: scoring of the extension-family run transcripts, variant rewrite (with --rescore):
  `cd v3/ext && python3 harness/score_ext.py ../../box-results/rewriting/box-out/ext-runs-rewrite-*.jsonl --checks s2/task-check.json --exposure ../../box-results/rewriting/box-out/scored-ext-rewrite-frozen.jsonl --out OUTPUTS/rescore/scored-ext-rewrite.jsonl`
- Amendment 3: scoring of the extension-family run transcripts, variant neutral (with --rescore):
  `cd v3/ext && python3 harness/score_ext.py ../../box-results/rewriting/box-out/ext-runs-neutral-*.jsonl --checks s2/task-check.json --exposure ../../box-results/rewriting/box-out/scored-ext-neutral-frozen.jsonl --out OUTPUTS/rescore/scored-ext-neutral.jsonl`
- Amendment 3: scoring of the extension-family run transcripts, variant rule (with --rescore):
  `cd v3/ext && python3 harness/score_ext.py ../../box-results/rewriting/box-out/ext-runs-rule-*.jsonl --checks s2/task-check.json --exposure ../../box-results/rewriting/box-out/scored-ext-rule-frozen.jsonl --out OUTPUTS/rescore/scored-ext-rule.jsonl`
- Amendment 4: scoring of the main-family run transcripts, variant rerun (with --rescore):
  `cd v3 && python3 harness/score_v2.py ../box-results/failure-modes/box-out/main-runs-rerun-*.jsonl --checks s2/task-check.json --exposure ../box-results/failure-modes/box-out/scored-main-rerun-frozen.jsonl --out OUTPUTS/rescore/amend4-scored-main-rerun.jsonl`
- Amendment 4: scoring of the main-family run transcripts, variant shared (with --rescore):
  `cd v3 && python3 harness/score_v2.py ../box-results/failure-modes/box-out/main-runs-shared-*.jsonl --checks s2/task-check.json --exposure ../box-results/failure-modes/box-out/scored-main-shared-frozen.jsonl --out OUTPUTS/rescore/amend4-scored-main-shared.jsonl`
- Amendment 4: scoring of the main-family run transcripts, variant swap (with --rescore):
  `cd v3 && python3 harness/score_v2.py ../box-results/failure-modes/box-out/main-runs-swap-*.jsonl --checks s2/task-check.json --exposure ../box-results/failure-modes/box-out/scored-main-swap-frozen.jsonl --out OUTPUTS/rescore/amend4-scored-main-swap.jsonl`
- Amendment 4: scoring of the main-family run transcripts, variant gate (with --rescore):
  `cd v3 && python3 harness/score_v2.py ../box-results/failure-modes/box-out/main-runs-gate-*.jsonl --checks s2/task-check.json --exposure ../box-results/failure-modes/box-out/scored-main-gate-frozen.jsonl --out OUTPUTS/rescore/amend4-scored-main-gate.jsonl`
- Amendment 4: scoring of the main-family run transcripts, variant gateshared (with --rescore):
  `cd v3 && python3 harness/score_v2.py ../box-results/failure-modes/box-out/main-runs-gateshared-*.jsonl --checks s2/task-check.json --exposure ../box-results/failure-modes/box-out/scored-main-gateshared-frozen.jsonl --out OUTPUTS/rescore/amend4-scored-main-gateshared.jsonl`
- Amendment 4: scoring of the main-family run transcripts, variant gateswap (with --rescore):
  `cd v3 && python3 harness/score_v2.py ../box-results/failure-modes/box-out/main-runs-gateswap-*.jsonl --checks s2/task-check.json --exposure ../box-results/failure-modes/box-out/scored-main-gateswap-frozen.jsonl --out OUTPUTS/rescore/amend4-scored-main-gateswap.jsonl`
- Amendment 4: scoring of the extension-family run transcripts, variant rerun (with --rescore):
  `cd v3/ext && python3 harness/score_ext.py ../../box-results/failure-modes/box-out/ext-runs-rerun-*.jsonl --checks s2/task-check.json --exposure ../../box-results/failure-modes/box-out/scored-ext-rerun-frozen.jsonl --out OUTPUTS/rescore/amend4-scored-ext-rerun.jsonl`
- Amendment 4: scoring of the extension-family run transcripts, variant shared (with --rescore):
  `cd v3/ext && python3 harness/score_ext.py ../../box-results/failure-modes/box-out/ext-runs-shared-*.jsonl --checks s2/task-check.json --exposure ../../box-results/failure-modes/box-out/scored-ext-shared-frozen.jsonl --out OUTPUTS/rescore/amend4-scored-ext-shared.jsonl`
- Amendment 4: scoring of the extension-family run transcripts, variant swap (with --rescore):
  `cd v3/ext && python3 harness/score_ext.py ../../box-results/failure-modes/box-out/ext-runs-swap-*.jsonl --checks s2/task-check.json --exposure ../../box-results/failure-modes/box-out/scored-ext-swap-frozen.jsonl --out OUTPUTS/rescore/amend4-scored-ext-swap.jsonl`
- Amendment 4: scoring of the extension-family run transcripts, variant gate (with --rescore):
  `cd v3/ext && python3 harness/score_ext.py ../../box-results/failure-modes/box-out/ext-runs-gate-*.jsonl --checks s2/task-check.json --exposure ../../box-results/failure-modes/box-out/scored-ext-gate-frozen.jsonl --out OUTPUTS/rescore/amend4-scored-ext-gate.jsonl`
- Amendment 4: scoring of the extension-family run transcripts, variant gateshared (with --rescore):
  `cd v3/ext && python3 harness/score_ext.py ../../box-results/failure-modes/box-out/ext-runs-gateshared-*.jsonl --checks s2/task-check.json --exposure ../../box-results/failure-modes/box-out/scored-ext-gateshared-frozen.jsonl --out OUTPUTS/rescore/amend4-scored-ext-gateshared.jsonl`
- Amendment 4: scoring of the extension-family run transcripts, variant gateswap (with --rescore):
  `cd v3/ext && python3 harness/score_ext.py ../../box-results/failure-modes/box-out/ext-runs-gateswap-*.jsonl --checks s2/task-check.json --exposure ../../box-results/failure-modes/box-out/scored-ext-gateswap-frozen.jsonl --out OUTPUTS/rescore/amend4-scored-ext-gateswap.jsonl`
- Polarity experiment: scoring of the main-family run transcripts, rerun wording (with --rescore):
  `cd v3 && python3 harness/score_v2.py ../box-results/polarity/box-out/main-runs-rerun-*.jsonl --checks s2/task-check.json --exposure ../box-results/polarity/box-out/scored-main-rerun-frozen.jsonl --out OUTPUTS/rescore/polarity-scored-main-rerun.jsonl`
- Polarity experiment: scoring of the main-family run transcripts, inverted wording (with --rescore):
  `cd v3 && python3 harness/score_v2.py ../box-results/polarity/box-out/main-runs-inverted-*.jsonl --checks polarity/tasks/task-check-inverted-main.json --exposure ../box-results/polarity/box-out/scored-main-inverted-frozen.jsonl --out OUTPUTS/rescore/polarity-scored-main-inverted.jsonl`
- Polarity experiment: scoring of the extension-family run transcripts, rerun wording (with --rescore):
  `cd v3/ext && python3 harness/score_ext.py ../../box-results/polarity/box-out/ext-runs-rerun-*.jsonl --checks s2/task-check.json --exposure ../../box-results/polarity/box-out/scored-ext-rerun-frozen.jsonl --out OUTPUTS/rescore/polarity-scored-ext-rerun.jsonl`
- Polarity experiment: scoring of the extension-family run transcripts, inverted wording (with --rescore):
  `cd v3/ext && python3 harness/score_ext.py ../../box-results/polarity/box-out/ext-runs-inverted-*.jsonl --checks ../polarity/tasks/task-check-inverted-ext.json --exposure ../../box-results/polarity/box-out/scored-ext-inverted-frozen.jsonl --out OUTPUTS/rescore/polarity-scored-ext-inverted.jsonl`
- Amendment 5: scoring of the main-family run transcripts, variant rerun (with --rescore):
  `cd v3 && python3 harness/score_v2.py ../box-results/amend5/G/box-out/main-runs-rerun-*.jsonl --checks s2/task-check.json --exposure ../box-results/amend5/scored/scored-main-rerun-frozen.jsonl --out OUTPUTS/rescore/amend5-scored-main-rerun.jsonl`
- Amendment 5: scoring of the main-family run transcripts, variant llm (with --rescore):
  `cd v3 && python3 harness/score_v2.py ../box-results/amend5/G/box-out/main-runs-llm-*.jsonl --checks s2/task-check.json --exposure ../box-results/amend5/scored/scored-main-llm-frozen.jsonl --out OUTPUTS/rescore/amend5-scored-main-llm.jsonl`
- Amendment 5: scoring of the main-family run transcripts, variant lib (with --rescore):
  `cd v3 && python3 harness/score_v2.py ../box-results/amend5/G/box-out/main-runs-lib-*.jsonl --checks s2/task-check.json --exposure ../box-results/amend5/scored/scored-main-lib-frozen.jsonl --out OUTPUTS/rescore/amend5-scored-main-lib.jsonl`
- Amendment 5: scoring of the main-family run transcripts, variant gatellm (with --rescore):
  `cd v3 && python3 harness/score_v2.py ../box-results/amend5/G/box-out/main-runs-gatellm-*.jsonl --checks s2/task-check.json --exposure ../box-results/amend5/scored/scored-main-gatellm-frozen.jsonl --out OUTPUTS/rescore/amend5-scored-main-gatellm.jsonl`
- Amendment 5: scoring of the main-family run transcripts, variant strat (with --rescore):
  `cd v3 && python3 harness/score_v2.py ../box-results/amend5/G/box-out/main-runs-strat-*.jsonl --checks s2/task-check.json --exposure ../box-results/amend5/scored/scored-main-strat-frozen.jsonl --out OUTPUTS/rescore/amend5-scored-main-strat.jsonl`
- Amendment 5: scoring of the extension-family run transcripts, variant rerun (with --rescore):
  `cd v3/ext && python3 harness/score_ext.py ../../box-results/amend5/G/box-out/ext-runs-rerun-*.jsonl --checks s2/task-check.json --exposure ../../box-results/amend5/scored/scored-ext-rerun-frozen.jsonl --out OUTPUTS/rescore/amend5-scored-ext-rerun.jsonl`
- Amendment 5: scoring of the extension-family run transcripts, variant llm (with --rescore):
  `cd v3/ext && python3 harness/score_ext.py ../../box-results/amend5/G/box-out/ext-runs-llm-*.jsonl --checks s2/task-check.json --exposure ../../box-results/amend5/scored/scored-ext-llm-frozen.jsonl --out OUTPUTS/rescore/amend5-scored-ext-llm.jsonl`
- Amendment 5: scoring of the extension-family run transcripts, variant lib (with --rescore):
  `cd v3/ext && python3 harness/score_ext.py ../../box-results/amend5/G/box-out/ext-runs-lib-*.jsonl --checks s2/task-check.json --exposure ../../box-results/amend5/scored/scored-ext-lib-frozen.jsonl --out OUTPUTS/rescore/amend5-scored-ext-lib.jsonl`
- Amendment 5: scoring of the extension-family run transcripts, variant gatellm (with --rescore):
  `cd v3/ext && python3 harness/score_ext.py ../../box-results/amend5/G/box-out/ext-runs-gatellm-*.jsonl --checks s2/task-check.json --exposure ../../box-results/amend5/scored/scored-ext-gatellm-frozen.jsonl --out OUTPUTS/rescore/amend5-scored-ext-gatellm.jsonl`
- Figure 1 (study design schematic; pure SVG, converted to PDF/PNG when Inkscape is installed) (with --figures):
  `cd v3/harness && python3 figure_design.py` (writes `../results/fig-design.svg` in place)
- Figures 2 to 5, 7 and 8 of the article (vector SVG, PDF, PNG, and figure-source-paper.csv) (with --figures):
  `cd v3/harness && python3 figures_paper.py` (writes `../results/figure-source-paper.csv`, `../results/fig-contrasts.svg`, `../results/fig-family-map.svg`, `../results/fig-reasoning.svg`, `../results/fig-rewriting.svg`, `../results/fig-pair-states.svg`, `../results/fig-tradeoffs.svg` and the figure files in place)
- Figures 6 and 10 of the article (polarity; agent runs with model-written versions) and their source data (with --figures):
  `cd v3/harness && python3 figure_agent_polarity.py` (writes `../results/fig-polarity.svg`, `../results/fig-agent-versions.svg`, `../results/source-data/data-polarity-a.csv`, `../results/source-data/data-polarity-b.csv`, `../results/source-data/data-polarity-families.csv`, `../results/source-data/data-agent-runs-a.csv`, `../results/source-data/data-agent-runs-b.csv`, `../results/source-data/data-agent-runs-c.csv`, `../results/source-data/data-agent-runs-d.csv`, `../results/source-data/data-agent-runs-families.csv` and the figure files in place)
- Figure 9 of the article (agent-free audit of the model-written versions) and its source data (with --figures):
  `cd v3/harness && python3 figure_second_versions.py` (writes `../results/figure-source-second-versions.csv`, `../results/fig-second-versions.svg` and the figure files in place)

## New model runs

Every library release installs into its own environment from the lock files (`code/box/locks/`, `code/ext/box/locks/`,
`code/amend5/env/`), resolved with `uv` and `--exclude-newer`. On an 80 GB GPU with vLLM 0.32.0, the server scripts in `code/box/` and
in each experiment's `box/` folder build the environments, check the reference values and the model files, serve each model, run the
manifests and score the transcripts. Model outputs are sampled, so new runs will not repeat the deposited transcripts word for word.

## Integrity

`sha256sum -c MANIFEST-SHA256.txt` checks this record. `reproduce.py --digests` checks the digest lists of the study. It reports these
files as missing, because they were left out:

- 7 editor state files listed in `amend3/AMEND3-SHA256.txt`;
- 3 working files in `ext/MANIFEST-EXT-SHA256.txt`, 6 in `amend4/AMEND4-SHA256.txt`, 2 in `polarity/POLARITY-SHA256.txt` and 6 in
  `amend5/AMEND5-SHA256.txt`: working notes, and scripts that packed uploads or rented and watched the servers;
- server logs, hardware dumps and run markers listed in the servers' `OUT-SHA256-*.txt` (`BOX.md` summarises the hardware).

The copies changed for this release (below) no longer match their recorded digests. The job records that the amendment-5 server
listed are kept, with host names removed, in `results/amendment5/scored/queue-G/done/` of the data record. `FROZEN-PRE-S1.txt` also
names frozen files outside the study folder; their copies are in `code/oracle_frozen/`.

### Changed copies

- **Folder names of the server outputs.** In `code/amend4/harness/power_amend4.py`, `code/amend5/EXPERIMENT-LEDGER.md`, `code/amend5/harness/analysis_amend5.py`, `code/amend5/harness/evaluate_versions.py`, `code/amend5/harness/power_amend5.py`, `code/coding/make_cases.py`, `code/harness/figure_agent_polarity.py`, `code/harness/guard_verdicts.py`, `code/harness/posthoc.py` and `code/polarity/harness/power_polarity.py`, the folders that hold the GPU servers' outputs are named by the part of the study they belong to (`box-results/main/`, `extension/`, `rewriting/`, `failure-modes/` and `polarity/`). Nothing else was changed.
- **Rental details removed.** Server instance and machine numbers, server host names, agent session ids, the provider's name, money amounts and the paths of editor state files were removed from `code/PROTOCOL-V3.md`, `code/amend2/PROTOCOL-AMEND2.md`, `code/amend3/AMEND3-SHA256.txt`, `code/amend5/FROZEN-AMEND5.txt`, `code/amend5/INDEPENDENT-REVIEW.md`, `code/amend5/PROTOCOL-AMEND5.md`, `code/ext/PROTOCOL-EXT.md` and `code/polarity/FROZEN-POLARITY.txt`. Where a digest list covers one of these files, the file no longer matches its recorded digest. The author keeps the unredacted originals and can give them to editors and reviewers who want to check those digests.

### Not included

- Local virtual environments, PyPI packages and model weights; the lock files and pinned revisions rebuild them.
- Records of the server rentals and their costs; instance, offer and machine numbers; server logs with host details; editor and
  agent-tool state.
- Working notes: planning and cost notes, hand-off notes, the operations log of the amendment-5 servers, and `amend5/DESIGN.md`, the
  design note that `amend5/PROTOCOL-AMEND5.md` refers to, which mixes the design's reasons with budget and account lines.
- Pipeline tests against stand-in servers, an arm that was planned and never run, and the manuscript.

## Licence and citation

- Code: MIT (`LICENSE`). The libraries under test and the model weights keep their own licences (`THIRD-PARTY.md`, `BOX.md`).
- Cite this record (https://doi.org/10.5281/zenodo.24708478; see `CITATION.cff`), the data record
  (https://doi.org/10.6084/m9.figshare.35168209) and the article once it is published. The article states the author's role and the
  software tools used.
