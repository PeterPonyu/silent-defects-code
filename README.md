# Silent defects in engineering libraries and wrong decisions by tool-using language-model agents: code and study materials

What does a language-model agent decide when the engineering library it calls returns a wrong value and gives no warning? This
folder holds the code and the materials of a study of that question.

Three open-weight models (gpt-oss-120b, Qwen3.6-35B-A3B and Gemma-4-26B-A4B) worked through engineering decision tasks by calling
Python engineering libraries. Each task was run twice: with a release that has a real defect, and with the release that corrected
it. The defects are ones that were actually shipped. They return wrong values with no error and no warning.

The agents worked under four conditions, which the study calls arms:

| Arm | What the agent had |
|---|---|
| A | Neutral instructions |
| B | Checking instructions |
| C | Checking instructions, and a guard that tests the library's results against physical identities |
| D | Checking instructions, and the values of a second implementation written separately from the library |

Here you will find the defects, the tasks, the second implementations, the guard, the software that ran the agents, the protocols
and the analysis code. The results are kept in a separate data record.

The tasks, the second implementations, the protocols and the code were written by an AI assistant (Claude, Anthropic) under the
author's direction. Section 2.1 of the article and the declaration at its end say who did what.

## The two records

The study is released in two parts, and each cites the other.

| Record | Where | What is in it |
|---|---|---|
| Code (this one) | Zenodo, https://doi.org/10.5281/zenodo.24722937. The same files are kept at GitHub: https://github.com/PeterPonyu/silent-defects-code | Source code and documents only: `code/` (scripts, protocols, logs, environment lock files) and `reproduce.py` |
| Data | figshare, https://doi.org/10.6084/m9.figshare.35168209.v3 | Every data file: `results/` (the scored outcome of every run, the analysis outputs, the figures and their source data, the transcript coding), `materials/` (the data files of the study folder: run manifests, task checks, evaluation outputs, task texts) and the full run transcripts (`transcripts-*.tar.gz`) |

This record holds no data files. The JSON and JSONL files that the scripts read or wrote (for example the run manifests and
`task-check.json`) are in the data record under `materials/`, at the same path they have in `code/`. `reproduce.py` puts every file of
both records back in its place, so the scripts find them. The only JSON files kept here are the model settings that the harness
imports (`harness/models*.json`).

## Quick start

You need Python 3.10 or later with numpy and scipy, and matplotlib if you want the figures.

1. Unpack this record. It makes the folder `silent-defects-code/`.
2. Download `silent-defects-data.zip` from the data record and unpack it beside this folder. It makes `silent-defects-data/`.
3. From `silent-defects-code/`, run:

```
python3 reproduce.py --data ../silent-defects-data --out ../check
```

This recomputes every analysis that needs only the scored outcomes, compares each output with the file in the data record, and
writes what it found to `../check/report.txt`. It changes nothing in either record.

Some analyses replay the library calls recorded in the run transcripts. For those, also download the `transcripts-*.tar.gz` files
into `silent-defects-data/`, leave them packed, and run the full check:

```
python3 reproduce.py --data ../silent-defects-data --out ../check-all --transcripts --rescore --figures --digests
```

Neither command runs a model. They recompute the analyses from the saved runs. Running the models again needs a GPU server, as
described under "How the runs were produced", and new runs would not repeat these answers word for word.

## Parts of the study

The article calls the three later parts the reasoning, rewriting and failure-mode experiments. The folders and files keep their
working names: `amend2`, `amend3` and `amend4`.

| Part | Protocol (in `code/`) | Runs | Results (data record) |
|---|---|---|---|
| Main study: 12 defect families, arms A to D | `PROTOCOL-V3.md`, `MANIFEST-SHA256.txt`; amendment 1 (scoring and analysis): `AMENDMENT-1.md`, `AMENDMENT-1-SHA256.txt` | 2,592 | `results/main/` |
| Extension: 7 further families, arms A to D | `ext/PROTOCOL-EXT.md`, `ext/MANIFEST-EXT-SHA256.txt`, `ext/FROZEN-EXT.txt` | 1,512 | `results/extension/` |
| Reasoning experiment (amendment 2): reasoning settings within models, and added models (Ministral 3 14B; Phi-4-mini, which failed the tool-calling gate) | `amend2/PROTOCOL-AMEND2.md`, `amend2/AMEND2-SHA256.txt`, `amend2/FROZEN-AMEND2.txt` | 4,104 | `results/amendment2/` |
| Rewriting experiment (amendment 3): blindly rewritten tasks; arm D with neutral framing and with an explicit withholding rule | `amend3/PROTOCOL-AMEND3.md`, `amend3/AMEND3-SHA256.txt`, `amend3/FROZEN-AMEND3.txt` | 4,104 | `results/amendment3/` |
| Failure-mode experiment (amendment 4, part B): arm D with a second value that shares the library's defect (`shared`) or is the other release's value (`swap`), a tool-layer gate at 1 % (`gate`, `gateshared`, `gateswap`), and a rerun of arms B and D | `amend4/PROTOCOL-AMEND4.md` (draft as run, not frozen), `amend4/AMEND4-SHA256.txt` (digests made at the capsule build), `amend4/PARTS` | 3,420 | `results/amendment4/` |

**What was fixed in advance.** Every protocol up to amendment 3 was frozen before the runs it governs, and the digests of its files
were recorded at that moment. For the main study, the amendment on scoring and analysis was frozen before any outcome was looked
at. Later changes are written down as dated deviations. None of the protocols was registered publicly.

**The exception.** Amendment 4 ran on its protocol as drafted. `amend4/PROTOCOL-AMEND4.md` still says DRAFT and was never formally
frozen. The digests of its files (`amend4/AMEND4-SHA256.txt`) were recorded when the server's capsule was built in draft mode,
before the runs. Only part B was run; parts C and D of that protocol were not. Amendment 4 has no deviation record.

**Where to look for changes and later analyses.** Deviations after a freeze are in `ext/DEVIATIONS.md`, `amend2/DEVIATIONS.md` and
`amend3/DEVIATIONS.md`. Analyses added after the outcomes were known are listed in `POSTHOC-LOG.md` (main study and extension)
and `amend3/DEVIATIONS.md` (amendment 3). Their scripts and outputs say post hoc: `harness/posthoc.py`,
`harness/guard_verdicts.py`, `harness/value_audit.py`, `harness/shared_failure.py`, `amend3/harness/posthoc_amend3.py`, and the transcript coding in
`coding/`.

## Folder map

`code/` is the study's working folder, laid out as it was when the protocols were frozen. That way the recorded digests and the
relative paths inside the scripts still hold. Files named below with the ending `.json` or `.jsonl`, and the printed outputs of the power simulations (`power*.txt`), are in the
data record, under `materials/` at the same path, unless they are in a `harness/` folder.

| Path in `code/` | Contents |
|---|---|
| `PROTOCOL-V3.md`, `AMENDMENT-1.md`, `*SHA256*.txt`, `FROZEN-PRE-S1.txt` | Frozen protocol of the main study, its amendment, and the digests recorded at the freezes |
| `POSTHOC-LOG.md` | Record of the post hoc analyses of the main study and the extension |
| `CHECKLIST.md` | The checking instructions given in arms B, C and D |
| `guard_rule.py`, `oracle_frozen/` | The guard's attribution rule, and the frozen identities (`IDENTITIES-FROZEN.md`) with their implementation (`checks.py`) |
| `families/`, `ext/families/` | Defect families: the library tools, the three tasks of each family with their acceptance criteria and cited relations, the second implementations, and the guard's providers |
| `S1-INCLUSION-LOG.md`, `S2-S3-LOG.md`, `s1/` | Reproduction of every candidate defect on both releases (`s1/reproduce.py`, `s1/s1-results.json`), the environment build (`s1/build_envs.py`, `s1/pairs.json`) and the package list of every environment built (`s1/envs/*/freeze.txt`) |
| `s2/`, `ext/s2/` | Reference computations of every task on both releases and the second implementation (`check_tasks.py`, `task-check.json`, `TASK-CHECK.md`) |
| `s5/`, `ext/s5/` | Agent-free evaluation of the guard and the second implementation, and their coverage at the task states |
| `harness/` | The agent harness (`agent.py`, `client.py`, `worker.py`, `calc.py`, `prompts.py`, `models.json`), the scorers (`score.py` frozen, `score_v2.py` amendment 1), the analyses, figures and reports |
| `manifest-main.jsonl`, `ext/manifest-ext.jsonl`, `amend2/manifest-*.jsonl`, `amend3/manifest-*.jsonl`, `amend4/manifest-*.jsonl` | Run manifests: one row per run with its task, library release, arm, repeat and seed |
| `box/`, `ext/box/`, `amend2/box/`, `amend3/box/`, `amend4/box/` | Scripts run on the GPU servers, the environment lock files (`locks/`) and the per-file digests of the model weights (`model-files.json`) |
| `amend3/work/`, `amend3/tasks/` | Amendment 3: the original task texts, the fact specifications, the first and the final rewritten texts |
| `amend4/harness/`, `amend4/tolerances.json`, `amend4/power-amend4*` | Amendment 4: the variants (`run_variant.py`), manifests and job lists (`make_manifests.py`, `make_jobs.py`), the per-family tolerances and their calibration, the power analysis and the analysis (`analysis_amend4.py`); `amend4/box/dispatch.py` and `schedule.py` ran the server's job queue |
| `coding/` | Codebook of the post hoc transcript coding (`CODEBOOK.md`, with its digest) and its scripts |
| `power_sim*.py` | Power simulations (their printed outputs, `power_sim*.txt`, are in the data record under `materials/`) |

Beside `code/`, at the top level:

| File | Contents |
|---|---|
| `reproduce.py` | Reruns the analyses and compares them with the data record |
| `BOX.md` | Hardware and software of the GPU servers |
| `THIRD-PARTY.md` | What comes from other people: equations, coefficients, and the licences of the libraries under test |
| `LICENSE` | The MIT licence of this record |
| `FILE-ORIGINS.tsv` | For every file of both records, its path in the study's working layout and the SHA-256 of the original |
| `MANIFEST-SHA256.txt` | SHA-256 of every file in this record |
| `CITATION.cff`, `.zenodo.json` | How to cite, and the record's metadata |

`results/` and the run transcripts are in the data record. Its README describes them and the format of the scored outcomes.

## Reproducing the analyses

The two commands under "Quick start" are all you need. This section says what they do.

The check before release used Python 3.13.5, numpy 2.2.6, scipy 1.16.3 and matplotlib 3.10.8. The bootstrap resampling is seeded,
so your outputs should match the deposited files exactly. The report of that check is published beside this record's archive as
`reproduction-receipt.txt`, with the SHA-256 of each archive it was made on.

The first command reruns every analysis that reads only the scored outcomes. The second adds four things:

- `--transcripts` runs the analyses that replay the logged library calls: the post hoc gate replay, the guard verdicts, the replay
  of the withholding rule's condition, and the amendment-4 analysis, whose counts of what the tool layer did come from the run
  transcripts.
- `--rescore` scores every run transcript again with the amendment-1 scorers.
- `--figures` redraws the figures.
- `--digests` checks every digest recorded at the freezes and by the GPU servers.

How it works: the script copies each file back to its place in the study's working layout under `DIR/work`, where `DIR` is the
folder you gave with `--out`, and checks each copy against the SHA-256 in `FILE-ORIGINS.tsv`. It then runs the study's own scripts
unchanged, writes their outputs to `DIR/outputs`, compares them with the files of the data record and writes `DIR/report.txt`.

These are the commands it runs. Each starts in the named folder of `DIR/work`, and `OUTPUTS` stands for `DIR/outputs`:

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
- Figure 1 (study design; a drawing that reads no data; SVG, converted by Inkscape when installed) (with --figures):
  `cd v3/harness && python3 figure_design.py` (writes `../results/fig-design.svg` in place)
- Figures 2 to 5 of the article (with --figures):
  `cd v3/harness && python3 figures_paper.py` (writes `../results/figure-source-paper.csv` and the figure files in place)
- Supplementary Figures S1 to S3 (drawn from the CSV source data) (with --figures):
  `cd v3/harness && python3 figures_supp.py`

The figures use Arial when it is installed. With another font the images differ in their bytes, but their source data
(`figure-source*.csv`) do not.

Which file is which figure of the article: `fig-design` is Figure 1, `fig-contrasts` Figure 2, `fig-family-map` Figure 3,
`fig-reasoning-rewriting` Figure 4 and `fig-pair-states` Figure 5; `fig-supp-robustness`, `fig-supp-disagreement` and `fig-supp-failure-modes` are
Supplementary Figures S1 to S3. `figure-source-paper.csv` holds every number plotted in Figures 2 to 5,
and the supplementary figures are drawn from the CSV files in `source-data/`.

## How the runs were produced

**Library environments.** Each defective and each corrected release was installed in its own virtual environment. uv resolved the
packages with an `--exclude-newer` date one day after the corrected release, so the two environments of a pair differ only where
the two releases' own requirements differ. The lock files (`code/box/locks/*.txt`, `code/ext/box/locks/*.txt`) give every package
version, with the resolution date in their first line; `pythons.txt` gives the Python version of each environment.

**On the GPU server.** The stage script did four things:

- It rebuilt the environments from the locks and stopped on any difference (`box/setup.sh`).
- It recomputed every task's reference values and compared them with the recorded ones (`s2/check_tasks.py`, `box/crosscheck.py`).
- It downloaded the model weights at their pinned revisions and checked every file against its recorded SHA-256
  (`box/fetch_models.py`).
- It served each model in turn with vLLM (`box/serve.sh`).

**The runs.** The harness (`harness/agent.py`) ran every row of the manifest against the server through the OpenAI-compatible chat
interface with native tool calling. The agent had the family's library tool or tools, a calculator and `submit_decision`. Each
library call was answered by a worker process inside the pinned environment of the release under test (`harness/worker.py`). In
every arm the second implementation's values and the guard's verdict were computed and logged, but only arm D was shown the
values and only arm C the verdict. Runs that ended in a server error were run once more.

**Scoring.** The frozen scorer (`harness/score.py --replay`) replayed every defective-library call on the corrected release to mark
the runs that were exposed to the defect. The amendment-1 scorers (`harness/score_v2.py`, `ext/harness/score_ext.py`) produced the
scored outcomes.

**Scripts.** The stage scripts are `box/stage1.sh`, `box/chain.sh` and `box/stage2.sh` (main study), `ext/box/ext.sh`,
`amend2/box/amend2.sh`, `amend3/box/amend3.sh` and `amend4/box/amend4.sh`. Amendments 3 and 4 applied their variants through
`amend3/harness/run_variant.py` and `amend4/harness/run_variant.py`. `BOX.md` records the hardware and software.

**If you want to run the experiments again,** you need one GPU with 80 GB of memory, the vLLM 0.32.0 container image, network
access to PyPI and Hugging Face, and the steps above. Your runs will not repeat these answers word for word, because the models
sample their outputs. The run transcripts record the answers of these runs.

## Verifying the files

`sha256sum -c MANIFEST-SHA256.txt` checks every file of this record. The data record has its own list.

`python3 reproduce.py --data DATA --out DIR --digests` checks the digests recorded at each freeze and by each GPU server against
the rebuilt working layout. Some files named in those lists were left out of the records, and the check reports them as not
deposited:

- seven editor state files named in `amend3/AMEND3-SHA256.txt` (see `amend3/DEVIATIONS.md`; their paths are removed from the list);
- three working files named in `ext/MANIFEST-EXT-SHA256.txt`: a cost watchdog, a packing script and a working note;
- six scripts named in `amend4/AMEND4-SHA256.txt` that rent, plan, guard or pack the servers (`box/rent.py`, `box/watchdog.py`,
  `box/fleet.py`, `box/plan_rental.py`, `box/guard.sh`, `box/build_capsule.py`);
- logs, markers and hardware dumps named in the servers' own lists (`OUT-SHA256-*.txt`).

The two oracle files named in `FROZEN-PRE-S1.txt` lie outside the study folder. Their identical frozen copies are in
`oracle_frozen/`.

## Changed copies

A few files differ from the originals. These are all of them:

- **Folder names of the server outputs.** In `code/amend4/harness/power_amend4.py`, `code/coding/make_cases.py`, `code/harness/guard_verdicts.py` and `code/harness/posthoc.py`, the folders that hold the GPU servers' outputs are named by the part of the study they belong to (`box-results/main/`, `extension/`, `rewriting/` and `failure-modes/`). Nothing else was changed.
- **Rental details removed.** Server instance and machine numbers, server host names, the provider's name, money amounts and the paths of editor state files were removed from `code/PROTOCOL-V3.md`, `code/amend2/PROTOCOL-AMEND2.md`, `code/amend3/AMEND3-SHA256.txt` and `code/ext/PROTOCOL-EXT.md`. Where a digest list covers one of these files, the file no longer matches its recorded digest. The author keeps the unredacted originals and can give them to editors and reviewers who want to check those digests.

## What is not included, and why

- **The library releases and their dependencies.** They are public on PyPI. Reinstall them at the pinned versions from the lock
  files, for example `uv venv -p 3.12 env && uv pip install -p env/bin/python -r code/box/locks/P01-bad.txt` (the Python version
  of each environment is in `pythons.txt`).
- **The model weights.** They are public on Hugging Face. Download them at the revisions listed in `BOX.md`;
  `code/box/fetch_models.py` checks every file against `model-files.json`.
- **The local virtual environments** (several gigabytes). `code/s1/envs/*/freeze.txt` records the packages of each.
- **Server-side logs.** The inference-server logs and metrics, GPU diagnostic dumps, container mount tables, download logs,
  archived copies of the logs, run markers and hardware dumps (summarised in `BOX.md`). No analysis uses them, and some hold
  network addresses or device identifiers. Copies of files that are kept elsewhere in the records are left out too.
- **Working notes,** and tests of the pipeline against a scripted stand-in server that were run before the freeze. They contain no
  model outputs.
- **Two build logs of step S1** that contain absolute local paths. What they record is in the environments' `freeze.txt` files and
  in `s1/build_envs.py`.
- **The design drafts and the two scouting reports** that `PROTOCOL-V3.md` and `S1-INCLUSION-LOG.md` cite as files one folder up
  (`../DESIGN-DRAFT-3.md`, `../FRESH-DEFECTS-SCOUT.md`, `../FRESH-DEFECTS-SCOUT-2.md`).
- **The manuscript.**

## Licence and citation

Licence of this record: MIT (the full text is in `LICENSE`). The libraries under test, the models and the serving software are not
part of this record and keep their own licences; `THIRD-PARTY.md` lists them.

DOI of this record: https://doi.org/10.5281/zenodo.24722937

DOI of the data record: https://doi.org/10.6084/m9.figshare.35168209.v3

If you use this code, please cite this record as `CITATION.cff` describes, the data record by its own DOI, and the article once
it is published.
