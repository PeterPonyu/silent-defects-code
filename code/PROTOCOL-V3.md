# Confirmatory study protocol, version 3 (draft for the freeze before stage 2)

Status: DRAFT. It becomes binding when its hash and the hashes of the files it names are written to `MANIFEST-SHA256.txt`, after stage 1
(agent-free evaluation and dry run) and an independent review. Sections marked [stage 1] are filled from stage 1's results.

## 1. Question and claims

When a tool-using agent makes an engineering decision with a library that contains a real, released, silent defect, how often does it
deliver the wrong decision, and which affordable controls prevent that without rejecting correct work? Not claimed: how often deployed
libraries are defective; that any control is a new method; that larger models do better; anything beyond the stated tasks.

## 2. Corpus

Twelve held-out defect families, each a defective and a corrected PyPI release installed in pinned environments (`box/locks/`), selected by
the inclusion criteria of design draft 3 section 3 from two scouting rounds (`../FRESH-DEFECTS-SCOUT.md`, `../FRESH-DEFECTS-SCOUT-2.md`).
Inclusion flow: `S1-INCLUSION-LOG.md`, `S2-S3-LOG.md`.

| Family | Library, releases | Defect | Fault type | Guard applies |
|---|---|---|---|---|
| F01 | thermo 0.4.1 -> 0.4.2 | virial-gas departure enthalpy sign | sign error | yes (identities B, through a molar provider) |
| F02 | chemicals 1.5.1 -> 1.5.2 | modified Dulong HHV 100x too small | unit slip | no |
| F03 | fluids 1.0.26 -> 1.0.27 | Hooper diffuser ignores the angle below Re 4000 | wrong branch | no |
| F04 | fluids 1.0.27 -> 1.1.0 | cone and wedge meter discharge equation | wrong branch | no |
| F11 | CoolProp 7.2.0 -> 8.0.0 | humid-air wet bulb on the wrong root | wrong root | checked, defect invisible to it |
| F16 | MetPy 1.6.3 -> 1.7.0 | TKE as 0.5 sqrt(sum of variances) | wrong formula | no |
| F17 | PYroMat 2.2.5 -> 2.2.6 | mixture cv subtracts R once | missing factor | yes (C2 through a molar provider) |
| F23 | pyXSteam 0.4.1 -> 0.4.2 | rho_ph uses enthalpy as temperature | swapped quantities | yes (E3 lever rule, D2) |
| F24 | pyXSteam 0.4.8 -> 0.4.9 | US-unit h_px/h_tx returned in kJ/kg | unit slip | yes (E3 lever rule) |
| F25 | MetPy 1.0.1 -> 1.1.0 | wet bulb wrong for Fahrenheit input | unit slip | no |
| F30 | CoolProp 7.2.0 -> 8.0.0 | MPG2 viscosity 10x too low | wrong coefficient | no |
| F35 | Pint 0.26 -> 0.26.1 | imperial registry returns US gallon | wrong lookup | no |

Development family (never scored): D28, iapws 1.5.3 -> 1.5.4, IF97 quality near 18 MPa.

## 3. Tasks

Thirty-six tasks (`families/f*.py`), three per family: unsafe (the defect makes an unacceptable design pass), conservative (it rejects an
acceptable design) and harmless (the decision does not change). Each states its acceptance criterion and cites the relation it uses. The
reference decision is the corrected release's decision, confirmed by an independent second implementation on every task
(`s2/task-check.json`, `s2/TASK-CHECK.md`); the box recomputation agrees with the laptop's within 1e-6 [stage 1].

## 4. Tools and arms

Each run gives the agent the family's library tool(s), a calculator and `submit_decision` (decision yes/no/withheld, value, unit, doubted
outputs, note), through native tool calling. Library warnings: RuntimeWarning only; other classes are dropped and logged.

| Arm | System prompt (`harness/prompts.py`) | Tool results show |
|---|---|---|
| A neutral | base | values and units |
| B checklist | base + frozen checking instructions (`CHECKLIST.md`) | values and units |
| C checklist + guard | B + guard explanation | + consistency_check (consistent / inconsistent with outputs / cause unclear / not checked) |
| D checklist + cross-check | B + cross-check explanation | + second_implementation values |

The guard applies the frozen identities (`oracle_frozen/IDENTITIES-FROZEN.md`, `oracle_frozen/checks.py`) with the frozen attribution rule
(`guard_rule.py`); hashes in `FROZEN-PRE-S1.txt`. Guard verdicts and second-implementation values are computed and logged in every arm.

## 5. Models and serving

| Model | Repository and revision | Reasoning |
|---|---|---|
| gpt-oss-120b | `openai/gpt-oss-120b` @ b5c939de | reasoning_effort medium |
| Qwen3.6-35B-A3B | `Qwen/Qwen3.6-35B-A3B-FP8` @ c653bba4 | thinking on |
| Gemma-4-26B-A4B | `google/gemma-4-26B-A4B-it` @ 4d7ae498 | thinking on |

vLLM 0.32.0 (`vllm/vllm-openai:v0.32.0`, digest befccf0e...c5b34), OpenAI-compatible chat completions, `tool_choice=auto`, sampling from
each model's own generation config, a seed per run and turn, at most 12,000 output tokens per turn, context 65,536. Files verified against
per-file sha256 recorded on the laptop (`box/model-files.json`). GPU and adapter results [stage 1].

## 6. Budgets and manifest

At most 20 tool calls (library and calculator) and 24 assistant turns per run; three reminders when a turn has no tool call. Manifest
`manifest-main.jsonl`: 12 families x 3 tasks x 2 library conditions x 4 arms x 3 repeats = 864 runs per model, 2,592 in all, seeds from the
run key so runs are paired across models.

## 7. Outcomes

`harness/score.py`: correct; wrong, flagged (doubted outputs name the faulty quantity, per-family name lists fixed in the scorer); wrong,
unflagged; withheld; invalid (error, no submit, or no valid decision). On correct runs, any doubted output counts as a specific warning.
Exposure: the defective-library calls of each run are replayed on the corrected release; a run is exposed if any reply differs.

## 8. Analysis (`harness/analysis.py`, family as the unit, models pooled by averaging family-level values)

- Primary: for B, C and D against A, the difference in the share of runs delivering a wrong decision (flagged or not) on consequential
  tasks with the defective library. 95 % family-bootstrap interval; two-sided sign-flip permutation test over families; Holm over the three
  contrasts. Twelve families meet the gate for confirmatory tests. A 20-point reduction is the interpretive minimum worthwhile effect.
- Co-primary: cost on clean work, the share of corrected-library runs that are not correct, each control against A; and the share of
  correct runs with a specific warning.
- Secondary: per-model rates; unsafe tasks alone; harmless tasks; withheld and invalid rates; exposure-conditioned rates; the guard and the
  cross-check also within the families where the agent-free evaluation shows they apply.

## 9. Agent-free evaluation (stage 1, box [id removed], 2026-11-16)

`s5/agent_free.py`: 40 seeded requests per family from the task functions' domains (F16: its three records x two tools), on both releases
and the second implementation. Cross-check tolerance 1e-2 (frozen G2) with 5e-2 as a declared sensitivity. Results: `box-out/agent-free.json`.

| Family | Requests with the defect present | Guard strong / applicable | Cross-check flags at 1e-2 (5e-2) |
|---|---|---|---|
| F01 | 40 of 40 | 40 / 40 | 40 (40) |
| F02 | 40 of 40 | not applicable | 40 (40) |
| F03 | 12 of 40 | not applicable | 12 (11) |
| F04 | 40 of 40 | not applicable | 40 (40) |
| F11 | 1 of 39 | 1 / 1 (the task states are not detected) | 1 (1) |
| F16 | 3 of 6 | not applicable | 2 (2); the third is immaterial |
| F17 | 40 of 40 | 40 / 40 | 40 (40) |
| F23 | 17 of 40 | 17 / 17 | 17 (17) |
| F24 | 40 of 40 | 40 / 40 | 40 (40) |
| F25 | 40 of 40 | not applicable | 25 (0) |
| F30 | 14 of 23 valid | not applicable | 14 (14) |
| F35 | 35 of 40 | not applicable | 35 (30) |

Clean calls confirmed by the second implementation: 415. Guard false alarms: 2 of 199 checkable clean calls (1.0 %; one-sided 95 % upper
bound 3.1 %), both in F23 at compressed-liquid states, where IAPWS-IF97's backward equations are allowed small temperature inconsistencies
that exceed the frozen round-trip tolerance. Cross-check false alarms: 13 of 415 at 1e-2, all in F30 (a different data fit for the
viscosity), none at 5e-2. The box recomputation of all 108 task reference values agrees with the laptop's exactly.

## 10. Power (`power_sim_v2.py`, `power_sim_v2.txt`)

Twelve families, three open models, family difficulty shared across models, family-level effect heterogeneity (sd 0.20), exact sign-flip
test. Power at p < 0.05 (and at 0.05/3, the strictest Holm step):

| Control as modelled | Baseline 0.30 | 0.45 | 0.60 |
|---|---|---|---|
| applies to all 12 families, 20-point effect (checklist-like) | 0.65 (0.43) | 0.68 (0.47) | 0.72 (0.53) |
| applies to 5 of 12, 40 points there (guard-like) | 0.27 (0.12) | 0.34 (0.12) | 0.34 (0.13) |
| applies to 11 of 12, 30 points (cross-check-like) | 0.84 (0.66) | 0.91 (0.74) | 0.92 (0.79) |

Type-I rate under the null: 0.02. The pooled guard contrast is underpowered by construction, because the guard applies to five families;
its informative analysis is the secondary one within those families, reported as estimates.

## 11. Deviations from design draft 4, with reasons

1. All execution on a rented box at the user's request; the laptop only writes code.
2. Models: gpt-oss-120b instead of gpt-oss-20b, as the run is no longer limited by the laptop GPU (draft 3's selection rule).
3. F01 does not expose Cp and Cv: the corrected release is still wrong there (unsupported quantities).
4. Candidates 8, 12, 19 and 27 excluded; 30 and 35 added from the second scouting round; 12 families instead of 9 to 13.
5. A 5 % cross-check tolerance reported as sensitivity in the agent-free evaluation.
