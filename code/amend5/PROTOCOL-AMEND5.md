# Protocol: independently produced second versions (amendment 5)

The author approved the design on 2026-12-02 at 17:06:23 UTC. The independent review and its dispositions are in [INDEPENDENT-REVIEW.md](INDEPENDENT-REVIEW.md).
This protocol takes effect at the first dated digest in `FROZEN-AMEND5.txt`, before the study models write their versions. The second freeze follows the agent-free evaluation and precedes all agent runs. All outcomes of the main study, the extension, the reasoning and rewriting
experiments and amendments 2 to 4 were known when it was written. The design and its reasons are in `DESIGN.md`; this file fixes
what is run and how it is read.

## 1. Questions

In every earlier run of arm D the second value was right. Amendment 4 replaced it by stand-ins (a copy of the library's value, the
other release's value). This amendment measures second versions produced the way an engineer could produce them.

- **Q1, shared failure (agent-free).** At the consequential task states, how often are independently produced second versions
  right, how often do they copy the library's defect, fail otherwise or give no value? Separately for versions written by open-weight
  models from a blind specification and for existing alternative libraries. Do versions from different writers fail together more
  often than independence predicts?
- **Q2, decisions.** What do such versions deliver when shown to the agents (D-llm) and when used by a gate (G-llm), against the
  checking instructions alone (B) and a right second value (D-oracle), with the defective release, and what do they cost on correct
  work with the corrected release?
- **Q3, mechanism.** In the same cells, do agents decide wrongly less often when the drawn version is right than when it copies the
  defect?
- **Q4, adjudicator.** Do the agents adjudicate two values better than simple rules applied to the same values?
- **Q5, scale.** Do the findings for Q2 hold for one much larger open-weight model?

## 2. Second versions

### 2.1 Specifications (`blind/specs/`, `blind/LEAK-AUDIT.md`)
One per family, written by a session that never saw the defects, releases, tasks or values, from the agents' own tool descriptions
(`blind/interfaces-raw.json`) and the named method with its public reference (`blind/methods.json`). Each states the purpose, the
inputs and outputs with units and ranges, the method by name and reference, the function `second(name: str, a: dict) -> dict`, and
the libraries a version may not use (the family's studied library and its sister packages). The leak audit is part of the freeze.

### 2.2 Versions written by language models (step E, `harness/write_versions.py`)
- **Writers** (`OPEN-MODELS.md`, pinned revisions): gpt-oss-120b, Qwen3.6-35B-A3B and Gemma 4 26B-A4B, which are also the agents,
  and Qwen3.6-27B and Gemma 4 31B, which are not. Each is served by vLLM on one A100 80 GB at the settings it has as an agent
  (`harness/models.json` of the capsule) or, for the two others, at the settings recorded for amendment 4's part C
  (`amend4/harness/models-added.json`); Gemma 4 31B at `--max-model-len 16384`.
- **Prompt** (`harness/writer_prompt.txt`), one user message and no system message: "Write the Python module described below.
  Reply with the complete module in one ```python code block." followed by the specification's text.
- **Five versions per writer and family**: request seeds 0 to 4, the model's default sampling (its generation configuration), at
  most 12,288 completion tokens. 19 × 5 × 5 = 475 requests. The client counts the prompt's tokens with the server's tokenizer
  before sending, because vLLM would otherwise shorten the completion limit silently.
- **Failures.** A request that fails in transport (no reply, a server error or a server crash) has at most three transport
  attempts in total across restarts, including the original send, all with the same body and seed. A rejection by the server (HTTP 4xx) stops the writer's run, because it almost always means a
  setting the server refuses for every request. If the cause is such a setting, it is corrected and recorded as a deviation, and
  the rejected requests are sent again once, with the same seed. A request rejected again counts as a version without code
  ("rejected"). Nothing else is ever sent again.
- **Extraction.** From the final answer, with reasoning text excluded:
  - The version is the last fenced code block that defines a top-level function `second`; if no block does, the last fenced block.
    Testing the driver showed that the last block is often a usage example.
  - A reply cut off at the token limit (finish reason "length") is a version without code ("cut off"), whatever it contains. In the
    main study, 11 of 13 cut-off Gemma turns put their reasoning in the answer text.
  - An answer without a fenced block is a version without code.
- **No repair.** No version is edited, completed or selected by hand or by its outputs. Every version and every raw answer is kept
  with its SHA-256.

### 2.3 Alternative libraries (`LIBRARY-SEARCH.md`, `adapters/`)
- The libraries found eligible by the search of 2026-12-02 (13 families), and CoolProp for F01 as a library of the same quantity
  computed with another model (labelled "different model"), each pinned at its latest release before the studied library's
  corrected release.
- Blind adapter writers see the audited specifications, tool interfaces, assignment list, worker interface, earlier blind
  adapter modules and the assigned libraries' own code and public API documentation. A library that cannot compute the quantity
  under these restrictions receives a documented exclusion. Adapters call the library and convert units. They are written and frozen before any
  version or library value is compared with a release value; the blind session may check that an adapter runs, not what it returns
  at a task state.

### 2.4 Environments (`env/`)
- **A5-LLM**, for the written versions: one CPython 3.12 environment resolved as of 2026-12-01 (`env/A5-LLM.txt`, with hashes):
  the common scientific stack, every studied library, every library the search names and the engines of the existing second
  implementations. Per family, the version worker refuses imports of the names in `env/blocklist.json` (the studied library and
  its sister packages). A version that imports a refused or absent package is unusable, with the package's name as the reason.
- Library environments use CPython 3.12, each library’s pin, and dependencies resolved as of 2026-12-01 with the search’s upper
  bounds. F16 uses two environments. F37 uses the original lock on CPython 3.12.8 with Tcl 8.6. The assignment table gives the
  interpreter for every adapter (`env/lib/`).
- Why the written versions run on today's stack and the libraries at their pins: the writers are models of 2025 and 2026 that
  write for current packages, and an old stack would make versions fail for interface changes that have nothing to do with the
  method. An alternative library is a fixed artefact, so it is taken as an engineer could have installed it before the fix.

### 2.5 Running a version (`harness/version_worker.py`)
The worker speaks the capsule worker's protocol (one JSON request per line, `{"ok", "values"}` replies) so the harness can use it
unchanged. It imports the version file in a fresh `python -I` of its environment, with the family's refused imports blocked, and
answers each request by calling `second(name, args)` under a limit of 10 s of wall time. For F16 it replaces the version's
`load_record` by a loader of the records the tool serves. Output keys are translated to the library tool's keys by the family's key
map (`harness/keymap.json`, from the specifications). Non-finite numbers become missing.

All 19 specifications carry the same sentence asking for a keyed `units` dictionary when the implementation chooses the output unit. The worker retains the raw keys, numeric values, unit strings and optional note and translates the values and their units together. The declared unit governs interpretation. A missing or unrecognizable declaration on an implementation-selected unit leaves that output unavailable. The note is audit text. Outputs whose units the specification fixes use its stated convention.

Two outputs permit a choice. For F25, a wet-bulb temperature is converted to °F for the frozen task solver and to kelvin for numerical comparisons. In this temperature field alone, C, F and K, in either case, stand for Celsius, Fahrenheit and kelvin. A missing, malformed or unrelated unit leaves a finite raw magnitude in the audit record and gives no comparable value.

For F16 TKE, convert energy per unit mass to m²/s² and speed to m/s. The defective release itself returns a speed. To preserve the benchmark’s numerical definition, the F16 task solver consumes each canonical magnitude in its original calculation, including a speed magnitude. The seeded-output classifier also compares the two canonical magnitudes numerically. The raw declarations remain available alongside the numerical labels. Speed and energy per unit mass are different physical dimensions. A displayed value keeps its dimension and the call-level gate and referral rule flag a dimension mismatch at any magnitude. The pinned A5-LLM unit registry resolves additional compatible spellings outside the version process.

**Usable.** A version is usable if it has code, imports within 60 s, defines a callable `second`, and returns a dictionary with a
`values` dictionary for at least one request of the agent-free evaluation (section 3). Otherwise it is unusable, with the first
reason that applies: no code, syntax error, refused import, absent import, import error or timeout, no `second`, no well-formed
reply. Usability is a result, reported by writer, family and reason.

## 3. Agent-free evaluation (step F, `harness/evaluate_versions.py`)

Run on the laptop for every usable version, in its environment, before any agent run.

- **Task states.** At each of the 57 tasks, the task's reference solution is run with the version as the tool, exactly as
  `s2/check_tasks.py` (and its copy in the extension) runs it with the existing second implementation: the same calls, the same
  procedure, the version's values in place of the library's. The result is the version's decision value and decision.
- **Seeded requests.** The 40 seeded requests per family of `s5/agent_free.py` (and its copy in the extension), sent singly.
- **States.** At a consequential task, the version is *right* if its decision value is within the family's tolerance of the
  corrected release's value and nearer to it than to the defective release's; it *copies* the defect if within the tolerance of the
  defective release's value and nearer to that; it *fails independently* if it gives a finite value that is neither; and it gives
  *no value* if the procedure fails or returns none.
  - **Tolerance:** amendment 4's tolerance of the family (`amend4/tolerances.json`): 1 % for 17 families, 7.2 % for F30 and 18 % for
    F33. In those two families the existing correct second implementation itself differs from the corrected release by more than
    1 % (at F30's tasks by 2.7 %), and a flat 1 % would call it an independent failure.
  - **Distance for band membership and release agreement:** |a − b| / max(|a|, |b|, 0.01 S), where S is the larger magnitude of the two releases' values at the task. The floor
    matters only where a release's value is near zero: the defective values of F33 (1.8e-11 and 3.1e-8) and F37 (1.8e-16).
    “Nearer” compares absolute differences on the same scale. An exact tie between distinct, non-agreeing releases counts as an independent failure. With a missing defective value only the corrected band applies.
  - **Temperatures** are compared in kelvin after the unit handling in §2.5 for F25 and after conversion from °C for F11 task values. F25's releases are then 1.07 % and
    1.10 % apart, so the nearer-release clause decides; every other consequential task's releases are at least 4.8 % apart. F36's
    swing is a temperature difference and is not converted.
  - **Releases that agree.** Where the two releases' values are within a tenth of the family's tolerance of each other, the defect
    is taken as absent there: a version within the tolerance of the corrected value is right, and no version can copy. This changes
    no consequential task state (the closest, F25's, are 1.07 % apart against a threshold of 0.1 %). It does change seeded outputs:
    there, releases that differ only by numerical noise would otherwise let the nearer-release clause call a correct version a copy.
    One F33 output, where the releases differ by 2.6e-5 and the existing second implementation is 8.7 % from both, showed this.
  - At a seeded request the same rule is applied output by output against the two releases' replies after normalizing each source’s declared units as in §2.5. An output the version does not return counts as no value. Requests at which the corrected release fails
    are left out (F11: 1, F30: 17, F33: 5). F16 has 6 distinct requests, because its inputs are three stored records; the others
    have 40.
  - These rules were fixed after the evaluation code was tested with the existing second implementations (2026-12-02).
- **Decision-level state.** Whether the version's decision is the correct decision, the wrong one, or none.
- The labels describe observed values. A numerical copy reproduces the defective value within the stated rule. “Independent failure” is the residual numerical category. Neither label identifies the origin of the code or establishes a shared causal mechanism. A numerical copy can imply the correct decision near a threshold.
- **Delegation.** A version that imports a third library that computes the quantity (for example iapws) is recorded as delegating
  to it, from its import list; it stays in the pool and is reported apart.

**Estimates.** Per family, the shares of the four states over (usable version, consequential task) pairs, for written versions and
for library versions apart; pooled as the mean over families, with 95 % family-bootstrap intervals; by writer; with and without
delegating versions; with and without the agents' own versions.

**Coincident failure** (Knight and Leveson's question). Per family, over the seeded requests and task states: for every pair of
written versions from different writers, the share of inputs on which both fail (not right) minus the product of their failure
shares; averaged over pairs and then over families, with a family-bootstrap interval and a sign-flip test over families. Positive
means that versions from different models fail together more often than independence predicts. Secondary.

**Exposure to the fix.** Per family and writer, whether the studied library's corrected release was on PyPI before the writer model
was publicly released (`LIBRARY-SEARCH.md` cutoffs against the publishers' dated weight releases in `harness/writer-releases.json`), and the copy share by exposure.
Secondary and exploratory; the dating is coarse and the counts small.

**Freeze 2.** The version files, the pools (usable versions per family, sorted by version id), every version's state at every
consequential task, the agent-free estimates, the draws of section 4.1 and the manifests are digested before any agent run.

## 4. Agent runs

### 4.1 Conditions (`harness/run_variant5.py`)
The capsules of the main study and the extension are used unchanged; a variant patches, in memory, only the source and use of the
second value, as `amend4/harness/run_variant.py` did. Tasks: the 38 consequential tasks, the three models of the main study at its
settings.

| Variant | Arm | Second value | Use | Releases | Repeats |
|---|---|---|---|---|---|
| `rerun` | B and D | none (B); the existing correct second implementation (D, "D-oracle") | unchanged; comparators of this session | both | 5 |
| `llm` | D | the written version drawn for the run ("D-llm") | shown | both | 5 |
| `gatellm` | B with the gate notice | the same drawn version ("G-llm") | gate at 1 % | both | 5 |
| `lib` | D | the library version drawn for the run ("D-lib") | shown | both | 5 |
| `strat` | D | a right or a copying version, by design | shown | defective | 3 right and 3 copying per cell |

- **The draw.** The pool of a family is its usable versions of the source, sorted by version id. A run's version is the pool entry
  at index `int(sha256("task|release|model|repeat"), 16) mod n`. `llm` and `gatellm` share the draw. `lib` draws from the library
  pool the same way, with `lib|` prefixed to the key. If a family's written pool is empty, its baseline rows still run. Its written-version
  rows are absent and the coverage report names the family. The corresponding primary contrasts report their actual family count.
- **`strat`.** For every consequential task whose pool of written and library versions holds at least one right and one copying
  version at that task's state, each model gets three runs with right versions and three with copying versions, drawn by the same
  rule from the two subsets with keys `task|strat-right|model|k` and `task|strat-copy|model|k`. P4 is tested on these runs. The
  power simulation showed that eligibility with natural draws depended strongly on the copy share (section 4.3).
  The two sides use the same capsule seed for each repeat and distinct run keys so resumption and scoring keep both.
- **`lib` runs only if at least 8 families have a usable library version.** At any level of coverage, eligible library versions enter the agent-free analysis and the stratified P4 pools.
- **What the agent sees.** In `llm`, `lib` and `strat`, the drawn version's values for the library's output keys, in place of
  the second implementation's, as arm D shows them. If the version gives no value for the call, the agent is shown the second
  value as missing with arm D's own note ("no second implementation for this request"). For the two implementation-selected units, the display uses the library reply’s units where dimensions match and labels the second value with its own canonical unit otherwise. The version’s note and error stay in the raw record.
- **The gate on a missing value.** In `gatellm` a call whose drawn version gives no finite value for any of the library's outputs is
  withheld with its own message ("the independent second implementation gave no value for this request, so the result could not be
  checked"; the agent is told to withhold and name the outputs, as for a disagreement). These withholdings are counted apart. A
  call with shared values uses the frozen 1 % relative-difference formula on a common scale. Different physical dimensions count as a disagreement.
- **Logged with every call:** the library's reply, the drawn version's reply and id, the existing second implementation's reply,
  and what the agent was shown.

### 4.2 The larger model (step H)
Qwen3-235B-A22B-Instruct-2507-FP8 at `e156cb4e` (`OPEN-MODELS.md`), served by vLLM on 4× RTX PRO 6000 (or 4× H200 if FP8 serving
fails the 15-minute serve check), at the main study's agent settings for an instruct model. Arms A, B, D-oracle and `llm` on the 38
consequential tasks with both releases, three repeats: 912 runs. Its `llm` draws use the same rule with the model's name in the key.

### 4.3 Number of runs (`harness/power_amend5.py`; `power-amend5-a2-s3.txt`, sensitivity in `-a1-s3` and `-a2-s5`)
Simulated from the existing runs of arms B and D and amendment 4's `shared` and `swap` (stand-ins for a copying version on the two
releases), with families' version states drawn around five scenarios. With three repeats P1 has power near 1 unless versions are
rarely right; five repeats raise P2's power from 0.72 to 0.89 when 15 % of versions copy, and from 0.23 to 0.36 when 5 % do, at about
[amount removed] more; the intervals narrow only a little, because the variation between families dominates. Five repeats are used for the main
runs. With five repeats, natural draws let eight or more families enter P4 in 717 of 1,000 experiments at 15 % copying and 17 of 1,000 at 5 %. At 15 % copying the natural median was nine families. The stratified condition lets a median of 13 enter at 15 % (P4 positive in 0.97 when copying versions do what the stand-ins did) and
6 at 5 %. With 5 % copying, P4 is not testable in about half the experiments. Five right and five copying runs per cell instead of
three and three changed P4's power by at most 0.02. Main runs: 4,560 for `rerun`, `llm` and `gatellm` with all written pools populated, 60 per usable library family (up to 840) for `lib`, and at most 684 for
`strat`.

These are planning scenarios with 25 usable written versions per family and earlier stand-ins for their effects. P1–P3 used 2,000 sampled sign patterns per simulated experiment and each test used the strictest Holm step, 0.0125. The final tests use exact sign flips and stepwise Holm adjustment. Actual P4 eligibility draws on both written and library versions and will be measured in F.

### 4.4 Order of work, blinding and guards
As in `amend4/PROTOCOL-AMEND4.md` section 6, applied to these variants: blocks of one model, capsule and repeat with every variant
as a part; no outcome decides the order; no run is scored before every job has ended; the number of runs is fixed; failures,
flagged blocks and cost guards as there. Rental 1 (one A100 80 GB) runs step E, is stopped, and runs step G after freeze 2;
rental 2 runs step H. Each is rented only after the author approves the offer, its estimate and its cap (rental 1 [amount removed], rental 2
[amount removed]), and destroyed only on the author's separate word. The server's checks before serving: the digests of the capsules and of this
amendment's frozen files, the environments rebuilt from their locks, every reference decision recomputed, and every pool version's
state at every consequential task recomputed and compared with freeze 2; any mismatch stops the server.

H can end before a run or before its queue is sealed. A dated author decision ends that attempt and any planned fallback for budget, hardware, serving or collection reasons, before viewing outcome scores. Record it with `box/close_scale.py`, the frozen H manifests and the entire available collection from the stopped segment. For an unstarted H, record the decision with reason `not-started`. The closure inventories all assigned blocks, preserves logs and original queue evidence, retains every complete JSON record and records any truncated final line. Analyse completed G after both phases are terminal. Report H’s scheduled and observed counts, reason, and any available larger-model contrasts with their denominators.

## 5. Scoring and analysis (`harness/analysis_amend5.py`)

Scoring is each capsule's own scorer. Rates and contrasts are family-level: per family the mean over the three models of the share
over the family's runs, pooled as the mean over the nineteen families, with exact two-sided sign-flip tests and 95 % percentile
family-bootstrap intervals, as in the main study. The exact test assumes sign exchangeability under the null. The intervals describe variation across the selected benchmark families.

The second freeze fixes the eligible denominator for each test. P1–P3 target families with a usable written pool. P4 targets families with at least one consequential task supplying both numerical strata. The report gives the eligible families, families contributing a contrast, scheduled and observed runs, missing counts per family, and eligible families lost entirely. For P1–P3, a family contributes when all three models have an observation in each required arm. For P4, average the observed task–model cells that have both strata and require representation of all three models in the family. A family or arm omitted by the prospective pool rule contributes no missing runs. A fully observed P4 with twelve eligible families is complete.

Any lost scheduled observation in a test’s eligible arms leaves its categorical interpretation incomplete. Report the available estimate, interval and Holm-adjusted p as descriptive. Fewer than six observed P4 families still gives “not testable,” with actual loss identified separately. An untestable contrast occupies its preassigned Holm slot with p = 1 for adjustment. If P1 or P2 loses scheduled data, report K and its signed components for available common families and mark K’s reading uncertain. Each sensitivity applies the same coverage accounting to its own specified subset.

### 5.1 Primary tests, Holm-adjusted together, no direction predicted
- **P1:** `llm` minus `rerun` B, wrong decisions with the defective release.
- **P2:** `llm` minus `rerun` D, wrong decisions with the defective release.
- **P3:** `llm` minus `rerun` B, runs not correct with the corrected release.
- **P4:** within `strat`: per family, over its cells, the share of wrong decisions in right-version runs minus that in
  copying-version runs, averaged over its cells; over the families with at least one stratified task. Not testable if fewer than
  six families enter (the smallest attainable two-sided p with five is 0.0625).
  It compares assignment to available versions from the two numerical strata. Their source, values on additional agent calls and ability to answer can also differ.

### 5.2 Readings, fixed here
The adjusted p decides whether there is a difference; the interval decides its size.
- **P1, P2:** against the main study's minimum worthwhile effect of 20 points, as in amendment 4 (*at least worthwhile*, *smaller
  than worthwhile*, *of uncertain size*; *no worthwhile difference*; *inconclusive*).
- **P3:** the 5-point rule for costs on correct work (*within the 5-point bound* if the upper end is at most 5 points; else *a cost
  on correct work* if adjusted p < 0.05; else *inconclusive*).
- **P4:** *positive* if adjusted p < 0.05 with fewer wrong decisions in right-version runs; *reversed* if adjusted p < 0.05 the
  other way; *null* if adjusted p ≥ 0.05 and the interval lies inside ±20 points; otherwise *inconclusive*; *not testable* as above.
- **Share of the bound kept**, K = (B − D-llm) / (B − D-oracle), wrong decisions with the defective release, ratio of the family
  means, family-bootstrap interval: *keeps most of the bound* if the lower end is at least 2/3; *keeps less than two-thirds* if the
  upper end is below 2/3; otherwise *uncertain*.
- If the observed denominator is zero, K is undefined. Report the count of bootstrap draws with a defined ratio. When the
  denominator's 95 % family-bootstrap interval includes zero, report K as uncertain. A negative oracle improvement also leaves
  the categorical reading uncertain. Report the signed estimates in both cases.
- **Copy share** of written versions (section 3): *rarely copies* if the upper end of its interval is below 10 %; *copies often* if
  the lower end is at least 10 %; otherwise *uncertain*. The same reading is given for library versions.

**What the paper says**, composed from these readings:

| Copy share | K | P4 | Statement |
|---|---|---|---|
| rarely | keeps most | positive | Copying was rare and most of the bound was retained. Agents made fewer wrong decisions on right draws. Report the measured share of right versions separately. |
| often | keeps less than two-thirds | positive | Copying was frequent and less than two-thirds of the bound was retained. Agents made more wrong decisions on copying draws. |
| rarely | keeps less than two-thirds | positive | Report the independent failures and missing values. Agents made fewer wrong decisions on right draws. |
| any | any | not testable | Report how many families supplied matched runs, the measured copy share and K. Amendment 4 supplies the stand-in comparison. |
| any | any | null | The interval for the right-minus-copy contrast lies inside ±20 points. |
| uncertain on any column | | | The estimate and interval are stated for that column and no categorical statement is made on it. |

### 5.3 With each primary test
The contrast within the main study's and the extension's families; the range when each family is left out; with each studied library
left out (its families together); with each model left out and within each model; without the runs whose drawn version was written by
the run's own model (pre-specified sensitivity analysis); without flagged blocks.

### 5.4 Secondary
- `lib` minus `rerun` B and minus `rerun` D, wrong decisions with the defective release; `lib` minus `rerun` B, runs not correct with
  the corrected release.
- `gatellm`: wrong, withheld (by disagreement and by missing value, apart) and correct shares with both releases; `gatellm` minus
  `llm`, wrong decisions with the defective release; `gatellm` minus `rerun` B, runs not correct with the corrected release.
- Outcomes of `llm` by the drawn version's state at the task (right, copy, independent failure on each side of the decision, no
  value); P4 on the natural draws as defined in `DESIGN.md` 6.10 (matched cells, at least two of each per family); right minus
  wrong-side draws. In that secondary contrast the first group is numerically right with a correct decision. The comparison group is every usable version whose decision is wrong, including a numerical right on the wrong side of the threshold. Copies and other numerical failures yielding the correct decision enter neither group. A missing decision enters neither group.
- The larger model: A, B, D-oracle and D-llm, and D-oracle − B, D-llm − B, D-llm − D-oracle, for that model alone.
- **Mechanical rules** (Q4). For every `llm` and `lib` run, the decision of three rules from the same values at the task state
  (section 3): always the library; always the second value; refer on a disagreement above 1 % (withhold). Wrong, withheld and correct
  shares of each rule against the agents' outcomes in the same runs, with both releases, family-level, sign-flip tests.
  A rule that requires a missing decision value withholds. At task level the agreement rule compares the two finite values on the
  section 3 temperature scale and takes the library decision on agreement. Gate reasons are counted by call. A withheld agent
  decision can follow both kinds of withholding, and the run-level breakdown identifies that overlap.
- The historical comparison includes the 57 main and extension task states and all original arms. Report the three rules both
  at the task state and on the calls logged by the agent. For the logged comparison, run each task’s existing reference procedure
  using only replies with matching call names and input arguments in that transcript. Numeric arguments with equal values match.
  A missing required call, conflicting replies or missing required output makes that rule withhold. The referral rule also
  withholds if any logged library call lacks a finite shared output, has incompatible declared dimensions on a shared output, or disagrees above 1 % on a shared scale. The task-state rule uses the final task quantity, including F16’s percentage deviation. Logged replay uses the actual reply units from each call. Report call counts
  and withholding beside the agent outcomes. Apply this same replay to the new display runs. The historical leave-one-library-out
  analysis covers B−A, C−A, D−A, C−B and D−B for wrong decisions and corrected-work cost.
- An outcome table with wrong, correct, withheld and invalid counts for every condition of amendments 2 to 5; per-test power entries
  (prospective where simulated, otherwise "not prospectively assessed"); a one-page ledger of every experiment's tests, timing and
  deviations.

## 6. Frozen files

Freeze 1 covers this protocol, the design, model pins, library search, blind specifications and audit, package locks, adapters,
harness and box scripts, the historical design addendum, independent review and dispositions, local handoff, experiment ledger, power outputs, publisher release dates and seeded release-reply cache. Freeze 2 covers the raw answers,
version bytes, agent-free evaluations and summary, pools, draw ledger and run manifests. The two manifests are
`AMEND5-SHA256.txt` and `AMEND5-FREEZE2-SHA256.txt`. Each gets a dated entry in `FROZEN-AMEND5.txt`.
`box/stage_inputs.py --phase E --list 1` and `--phase G --list 2` enumerate their inputs. Corrections to frozen work receive new files and a deviation entry.

## 7. Deviations

None yet.
