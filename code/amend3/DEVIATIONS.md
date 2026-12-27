# Amendment 3: deviations and notes after the freeze

## 2026-11-17T10:37Z: tool-state files in the digest list (no effect on the study)

Recorded after the analysis script was run and before any of its outcomes were examined. Re-checking `AMEND3-SHA256.txt`
after the runs showed one mismatch, in an editor state file. The digest list had included seven such files, which an
editor tool writes while it works in a folder;
they change with tool use and are not tasks, code, manifests, inputs or outputs of the study. Every other listed file matches its digest,
including the protocol, the harness, the analysis script, the manifests, the rewritten tasks and the original scored runs. The box had
verified the full list with no failure before any run. These files are not part of the released materials.

## 2026-11-17T11:19Z: post hoc replay of the withholding rule's condition (added after the outcomes were known)

After the frozen analysis had been examined, `harness/posthoc_amend3.py` was added to count how often the agents complied
with the rule. It applies the largest-disagreement function of the main study's post hoc gate
replay (`../harness/posthoc.py`) to the logged library calls of the rule runs and of the rerun of arm D and counts the runs on
consequential tasks by release, by whether the disagreement exceeded 1 % and by outcome (`results/posthoc-amend3.json`). It is
descriptive and labelled post hoc wherever it is reported; the frozen analysis and its output are unchanged.

## 2026-11-18T02:24Z: outcome accounting and run quality added to the post hoc script (after the outcomes were known)

So that the rule's effect is reported with the decisions it withheld, and run quality beyond errors,
`harness/posthoc_amend3.py` now also writes, to the same `results/posthoc-amend3.json`, the runs on
consequential tasks of every condition and arm by release and outcome (correct, wrong, withheld, invalid); the share of the runs
meeting the rule's condition that were withheld; the wrong decisions of arm D in runs whose largest disagreement stayed within 1 %;
and run-quality counts (errors, invalid runs and why, runs with at least one malformed tool call, runs with at least one turn stopped
at the output-token limit). The earlier output under `arm_D` is unchanged. All of it is descriptive and post hoc.
