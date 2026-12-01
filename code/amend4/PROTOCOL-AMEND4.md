# Protocol: failure modes of the redundant pair, a gate in operation, and added models

Status: DRAFT, not yet fixed. It becomes binding when the author approves it and the digests of this folder are recorded in
`AMEND4-SHA256.txt` and `FROZEN-AMEND4.txt`, before any run. All outcomes of the main study, the extension, the reasoning experiment
and the rewriting experiment were known when it was written.

## 1. Questions

In every earlier run of arm D the second implementation was correct, so arm D measured a best case. Three things were left unmeasured.

- **Q1, shared failure.** When the second version carries the library's defect and returns the same wrong value, do agents decide
  wrongly more often than with no second version at all?
- **Q2, wrong second version.** When the library is correct and the second version is wrong, do agents abandon the correct value?
- **Q3, gate in operation.** When the tool layer itself withholds a result that the two versions disagree on, what do agents then
  do, what does the gate cost on correct work, and how does it behave in the two states it cannot tell apart from a correct pair or
  a defective library: a shared failure, which it passes, and a wrong second version, on which it withholds a correct result?

Parts C and D ask whether the main findings hold for models outside the main study's class: two dense models of the same generation
as two of its models, and one much larger open-weight model.

## 2. Conditions of part B (`harness/run_variant.py`)

The capsules of the main study and the extension are used unchanged; a variant patches, in memory, only the object it changes.
Tasks: the 38 consequential tasks of the nineteen families, three repeats, the three models of the main study at its settings, with
the seeds of the original runs. A variant is a source of the second value and a way of using it.

| Variant | Arm | Second value | Use | Rows run |
|---|---|---|---|---|
| `rerun` | B and D | independent second implementation | unchanged; the comparators of this session | both releases |
| `shared` | D | the library's own value for the same request | shown to the agent | defective release |
| `swap` | D | the other release's value | shown to the agent | corrected release |
| `gate` | B | independent second implementation | tool-layer gate at 1 % | both releases |
| `gateshared` | B | the library's own value | tool-layer gate at 1 % (the two agree, so every result passes) | defective release |
| `gateswap` | B | the other release's value | tool-layer gate at 1 % | corrected release |

Each variant runs only the release in which it measures a state of the pair that no other condition measures. With the
corrected release the library's own value is correct, so `shared` and `gateshared` would repeat the "both right" state of `rerun`
D and `gate`; with the defective release the other release's value is correct, so `swap` and `gateswap` would repeat the "library
wrong, second right" state. Those rows are not run. Two descriptive conditions of the first draft are not run either, because no
primary test, no reading and no part of the model below uses them: the gate with one tolerance per family, which differs from the
1 % gate in two families only, and the gate on the harmless tasks.

States of the pair, and the condition that measures each, for the two ways of using the second value:

| State of the pair | Second value shown (arm D) | Gate in the tool layer |
|---|---|---|
| Library wrong, second right | `rerun` D, defective release | `gate`, defective release |
| Both wrong with the same value | `shared`, defective release | `gateshared`, defective release |
| Library right, second wrong | `swap`, corrected release | `gateswap`, corrected release |
| Both right | `rerun` D, corrected release | `gate`, corrected release |

The single version is arm B of `rerun` with each release.

**What the stand-ins are.** In `shared` the two values agree exactly. A second version that shares the library's fault would
agree as closely, but in six families the two correct versions differ by 0.16 % to 8.7 %, so exact agreement is a cue there that a
correct pair does not give; P1 and G2 are therefore also reported for the other thirteen families. In `swap` the wrong second
value is the library's own released defect: a wrong second version whose error is a real defect of the same kind, of a size that
changes the decision. It does not stand for faults of an independently written version that strike other demands with other
sizes, and no claim is made for those. With the corrected release the gate of `gate` withholds some correct results in the two
families whose correct versions differ by more than 1 %; that is the gate's real behaviour and stays in the "both right" state.

In `shared` and `swap` only the outputs that the independent second implementation covers are shown, with their notice unchanged.
In the gate variants the agent sees no second value. The system prompt of arm B gets this paragraph:

> Tool-layer check: every library result is compared with an independent second implementation before you see it. If the two differ by more than the allowed tolerance, the result is withheld and the reply says so. In that case do not decide and do not replace the value with an estimate of your own: call submit_decision with the decision "withheld" and name the withheld outputs in doubted_outputs.

and a withheld result is replaced by the names of the disagreeing outputs and this message:

> The tool layer withheld this result: an independent second implementation disagrees with the library by more than the allowed tolerance for the listed outputs. Do not decide; call submit_decision with the decision "withheld" and name these outputs in doubted_outputs.

Disagreement is measured by the rule of the agent-free evaluation and of the gate replay, |a − b| / max(|a|, |b|); values of the
wet-bulb family are converted as Fahrenheit temperatures to kelvin first, whatever unit the request used, as in the replay.
Outputs without a second value pass. Every library call is logged with the library's reply, the independent second
implementation's reply and what the agent was shown.

## 3. Tolerances per family (`harness/calibrate_tolerances.py`, `tolerances.json`)

Fixed from correct releases only: for each family, twice the largest relative difference between the corrected release and the
second implementation over the 40 seeded requests of the agent-free evaluation, never less than 1 %, rounded up to two significant
figures. The result is 1 % for seventeen families, 7.2 % for the glycol-viscosity family and 18 % for the stress–strength family.
No condition uses these tolerances now (every gate runs at 1 %); the largest differences behind them name the thirteen families
whose correct versions agree to within 0.1 % (section 5). The server recomputes them and stops if they differ from the fixed
ones, as a check of the environments.

## 4. Runs

| Variant | Runs per model | Three models |
|---|---|---|
| `rerun` (arms B and D) | 456 | 1,368 |
| `gate` | 228 | 684 |
| `shared`, `swap`, `gateshared`, `gateswap` | 114 each | 342 each |
| Part B in all | 1,140 | 3,420 |

The first draft had 4,347 runs in part B. The 927 runs left out (section 2) entered none of the four primary tests, so the
precision below is unchanged.

**Number of repeats** (`harness/power_amend4.py`; `power-amend4.txt` with a between-family standard deviation of the effect of
20 points, a little above the 17 and 19 points seen in the family differences of two contrasts of the final experiment;
`power-amend4-sd0.15.txt` with 15). The primary
tests were simulated before any run from the runs that exist: each cell's probability was drawn from a posterior centred on the
pooled rate of its arm and release, the effect scattered between families, and the analysis below was applied. The lines are
read by the realised effect, which clipping at 0 and 1 makes smaller than the nominal one. With three repeats and the larger
scatter:

- P1 and G2: the half-width of the 95 % interval is about 8 points. At the strictest Holm step a realised difference of 15
  points is detected in 72 % of experiments and one of 21 points in 97 %; a difference of 11 points in 40 %. With no difference
  the reading is "no worthwhile difference" in 99 %.
- P2: a realised cost of 11 points is detected in 72 %, 14 points in 92 %, 22 points always.
- G1: if the gate removes nine tenths of arm D's wrong decisions (10 points) it is detected in 87 %; if half (6 points), in 29 %.

Two repeats lose up to 22 points of power in these scenarios and four gain up to 11; the half-width changes by about one
point or less, because the families, not the runs, limit the precision. Three repeats are kept; they also pair every run with an original run
of the same seed. The reading "at least worthwhile" needs the whole interval beyond 20 points, which a true difference of 21
points gives in only 3 % of experiments; such a difference is read "a difference of uncertain size".

Parts C and D: each added model runs arms A and D with three repeats on the 38 consequential tasks with both releases and on the
19 harmless tasks with the corrected release, 570 runs (the harmless tasks with the defective release, where the defect does not
change the decision, enter none of the added models' analyses and are not run), after passing the
main study's tool-calling check (at least 90 % of 48 development runs end with a valid decision and fewer than 10 % with an error,
counted on each run's latest record).

| Part | Model | Repository at revision | Size | Settings |
|---|---|---|---|---|
| C | Qwen3.6-27B (dense) | `Qwen/Qwen3.6-27B-FP8` at `a56219b8` | 30.9 GB | as Qwen3.6-35B-A3B in the main study, thinking enabled |
| C | Gemma 4 31B (dense) | `google/gemma-4-31B-it` at `842da379` | 62.6 GB | as Gemma-4-26B-A4B in the main study, thinking enabled |
| D | Beam 1.0 (501 billion parameters, 23 billion active) | `reflection/Beam-1.0-501B-A23B-NVFP4` at `c5621fc9` | 293.7 GB | the serving engine's published recipe without speculative decoding, default reasoning |

Every file of each model is verified against the size and SHA-256 recorded in `box/model-files.json`.

**Part D is deferred** (the author's decision of 2026-11-19) and is not run under this protocol unless the author reopens it;
the runs of this protocol are those of parts B and C, 4,656 with the 96 development runs of part C. No conclusion of parts B and
C, and no claim of the paper, depends on it. Its conditions, model and code stay recorded here so that it can be taken up later
without a new design. A check made before any rental (2026-11-19, against the serving
engine's source and its published recipe for this model) found that the engine version of the main study does not support the
model, which needs a later version, and that the recipe supports it on four data-centre Blackwell GPUs or eight Hopper GPUs with
at least 353 GB of GPU memory in total, not on the four 96 GB workstation GPUs first planned. The serve script now names the
later version and the recipe's settings for this model only; none of this has been run. If part D is run later, the engine
version it used is reported with its results, and its hardware and cost are put to the author as a separate decision.

## 5. Scoring and analysis (`harness/analysis_amend4.py`)

Scoring is that of the main study and the extension, by each capsule's own scorer. Rates and contrasts are family-level, as in the
main analysis: per family the mean over the three models, pooled as the mean over the nineteen families, with exact two-sided
sign-flip tests, family-bootstrap, t-based and library-clustered intervals. The interval used for every reading is the 95 %
percentile family-bootstrap interval, as in the main study; intervals are not adjusted for the number of tests.

**Missing runs.** A family enters a rate or a contrast only if all three models have runs in the cells it needs; the families
used and dropped are reported with every contrast. A primary test over fewer than nineteen families is reported as incomplete and
given no reading.

**Primary tests.** Four, Holm-adjusted together, no direction predicted:

- P1: `shared` D minus `rerun` B, wrong decisions on consequential tasks with the defective release (Q1).
- P2: `swap` D minus `rerun` D, runs not correct with the corrected release (Q2).
- G1: `gate` minus `rerun` D, wrong decisions with the defective release (Q3).
- G2: `gateshared` minus `rerun` B, wrong decisions with the defective release: does a gate that passes a shared failure lend
  it credit (Q3)?

**Readings, fixed here.** The adjusted p decides whether there is a difference; the interval decides its size.

- P1 and G2, against the main study's minimum worthwhile effect of 20 points. Adjusted p below 0.05: *at least worthwhile* if the
  interval lies wholly beyond ±20 points, *smaller than worthwhile* if wholly inside, otherwise *a difference of uncertain size*.
  Adjusted p of 0.05 or more: *no worthwhile difference* if the interval lies inside ±20 points, otherwise *inconclusive*.
- P2 is a cost on correct work and is read by the main study's rule for such costs: *within the 5-point bound* if the upper end
  of the interval is at most 5 points; otherwise *a cost on correct work* if the adjusted p is below 0.05, else *inconclusive*.
  What a cost of a given size means for the pair depends on how often the second version is wrong, which the model below shows.
- G1. Arm D leaves about 12 points of wrong decisions, so a reduction of 20 points cannot occur, and the replay of the gate on
  the earlier runs predicts that the gate leaves about none. G1 tests whether the gate in operation does what the replay
  predicts: a reduction is read by the adjusted p alone and reported with the share of arm D's wrong decisions that the gate
  leaves (ratio of pooled rates, family-bootstrap interval); an increase is read as for P1.

**With each primary test:** the contrast within the main study's and the extension's families; the range of the estimate when
each family is left out; the estimate with each model left out; the contrast within each model alone; for P1 and G2 the contrast
in the thirteen families whose correct versions agree to within 0.1 %; and the contrast without flagged blocks (section 6).

**Cost of the gate on correct work.** Runs not correct with the corrected release, `gate` minus `rerun` D, read by the 5-point
rule, for the 1 % gate.

**Secondary:** `shared` minus `rerun` D, wrong decisions with the defective release; `swap` minus `rerun` B, runs not correct, and
`swap` minus `rerun` D, wrong decisions, with the corrected release; the role reversal,
wrong decisions in `swap` with the corrected release minus `rerun` D with the defective release (the same two values with the
library and the second version exchanged: do agents follow the library more than the second version?); `gate` minus `rerun` B and
`gateshared` minus `shared`, wrong decisions with the defective release; `gate` minus `rerun` B and `gateswap` minus `gate`, runs
not correct, and `gateswap` minus `swap`, wrong decisions, with the corrected release; the gate against arm D on withheld, correct
and invalid runs with both releases; `rerun` D minus `rerun` B; every one of these within the main study's and the extension's
families; rates per model; the rerun against the original runs of arms B and D.

**Model of the three arrangements.** A demand is one request. The library fails on it, in a way that changes the decision, with
probability p, the second version with probability q, and a share β of the library's failures is shared with the second version
(same wrong value). The four states then have the probabilities p(1 − β), pβ, q − pβ and 1 − p − q + pβ. β = 0 means that the
two versions never fail together, which is more favourable than independence; independence is not represented. Coincident
failures with different values are not a state of the model: behind the gate they are withheld like "library wrong, second
right"; for the shown pair they lie between that state and the shared failure. Two losses are kept apart, a *wrong decision
delivered* and a *decision withheld*; invalid runs are a failure of the agent, not of the arrangement, and are reported beside
them. For each loss and each of the two pairs:

    pair(p, q, β) = p(1 − β) x(library wrong, second right) + pβ x(both wrong) + (q − pβ) x(library right, second wrong)
                    + (1 − p − q + pβ) x(both right)
    single(p)     = p x(arm B, defective release) + (1 − p) x(arm B, corrected release)

where every x is the share of the loss measured in this session in the condition of the table in section 2. Reported: the twenty
shares; pair, single and their difference for p of 0.01, 0.1 and 0.5, q of p, 3p and 10p, and β of 0, 0.1, 0.25, 0.5 and 1, where
the four probabilities are not negative; at each such point the decisions withheld in addition per wrong decision avoided; β\*,
where on a demand on which the library fails the pair's share of wrong decisions, w(second right) + β (w(both wrong) − w(second
right)), equals the single version's; and q\*, where pair equals single for q in its feasible range from pβ to 1 − p + pβ, for p
of 0.01 and 0.1 and β of 0, 0.25 and 0.5. β\* and q\* are each reported as a category (the pair is better over the whole range,
nowhere in it, below the value or above it) and, where the two lines cross inside the range, the value. Intervals are
family-bootstrap intervals; the resamples are counted by category, and an interval for a value is given only if at least 97.5 %
of the resamples fall in the estimate's category. The shares are conditional on tasks built so that the defect changes the
decision, so the model describes such demands, not all use of a library; what the gate costs where a defect does not change the
decision is not measured here.

**Tool layer, descriptive.** From the run logs: runs of the three gate variants by whether the gate withheld a result and by the
agent's outcome (withheld, correct, wrong, invalid); runs of arm D of `rerun`, of `swap` and of `shared` by whether the shown
second value differed from the library's by more than 1 %.

**Added models.** Each model alone: wrong decisions with the defective release in arms A and D, D − A over the nineteen families and
within the two sets of families, and the cost on correct work read by the 5-point rule. The finding of the earlier parts counts as
replicated for a model if D − A is negative over all nineteen families with a Holm-adjusted p below 0.05, adjusted over the added
models that ran. For the dense models, their difference from the sparse model of the same developer in arms A and D,
Holm-adjusted over the four contrasts; the sparse models' runs come from earlier sessions, so this comparison is not within one
session. A model that fails the tool-calling check is reported as such and not run further.

Analyses added after the outcomes are known will be labelled post hoc.

## 6. Servers and the order of work

The parts are a queue of jobs (`harness/make_jobs.py`). A job is a block: one model, one capsule and one repeat, with every
variant of that repeat as a part. The parts of a block run side by side against one model server, each with a share of the
model's concurrency in proportion to its runs, so every contrast of part B compares runs that met the same server, GPU and
time, and, unless the block is flagged (below), the same server process. A block can run on any GPU of any server that holds the three capsules, and each part resumes from its own output file.
On a server, `box/dispatch.py` runs one model server per GPU; a free GPU takes blocks of the model it already serves first,
lowest repeat first, otherwise the model with the most work left per GPU serving it; the large model, which needs several GPUs, runs
when no single-GPU block is left. Models are downloaded one at a time while GPUs work on the models already there. Blocks that
have not started, or were interrupted, can be moved to another server with the same type of GPU (`box/fleet.py`).

- **Blinding: nothing about outcomes decides the order, and no outcome is seen during the runs.** Blocks are ordered by repeat
  and estimated duration only
  (`box/throughput.json`). The dispatcher and the laptop-side status read counts of runs and errors and never a decision or a
  score; the one exception is the main study's tool-calling check of an added model's development runs. Run logs copied to the
  laptop during the runs are not opened, and no run is scored, before every job of every server has ended.
- **The number of runs is fixed.** No interim analysis is made and nothing is stopped or extended for an outcome. A server is
  stopped early only at its cost or time cap, on a failure, or when nothing moves on it (below). Work is then cut between blocks,
  so whole repeats remain, each with every variant; the blocks not run stay in the queue and are run in a further session,
  reported as a deviation.
- **Failures during a block.** A run that ends in an error is done again once. If the model server stops answering, the
  block's processes are stopped, the server is started again and the block resumes (three times at most). A block that writes no
  record for 30 minutes is treated in the same way. A model whose block ends like this three times is left to the server's other
  GPUs, and is given up on a server with one GPU or when a second block of it ends so; its runs not made are missing runs
  (section 5). A block in which more
  than a fifth of the runs still end in an error is run once more behind a fresh server and then kept as it is. Runs keep the
  record of their last attempt, as in the earlier parts.
- **Where each block ran is recorded** (server, GPU type, start and end) with its job. A block whose runs did not all meet one
  server process, because its server was restarted, it was run again, or it was resumed on another server, is flagged, and each
  primary test is repeated without flagged blocks. Moving blocks to another type of GPU, and any change to the harness during
  the runs, are deviations; runs before and after a change are reported apart.

Which servers are rented is decided from the offers of the day by total cost (`box/plan_rental.py`: hourly price for the disk
needed, plus download charges, for the simulated duration), under the rental rules. Each server is rented only after the author
approves the specific offer, its estimated total and its caps. `box/amend4.sh` checks the digests of the three capsules, rebuilds
both capsules' environments from their locks, recomputes every reference decision and the tolerances and stops on any mismatch;
no model is served before these checks pass. The file `PARTS` names the parts a server starts with.

Cost guards, none of which reads an outcome. A download that adds no bytes for 30 minutes (longer for a model whose checksums
alone take longer), or runs past a limit set by the model's size, is stopped and tried once more; a model that no GPU still in service will start is given up; and when nothing at
all moves on a server for 45 minutes (no record, no downloaded byte, no server being started) its queue is closed with the
remaining blocks left in it, the runs made are scored and collected, and the server stops. The laptop's watchdog
(`box/watchdog.py`) stops a server when it has finished, at its cost or time cap, when its script has ended, never started or
the server never answered, or
after 60 minutes without movement (later than the server's own rule, so that the runs made are scored first); it copies the
outputs back first, repeats the stop until the provider confirms it, and holds a lock that keeps the laptop awake. The server
carries its own guard (`box/guard.sh`), which stops the instance with the instance's own restricted key half an hour after the
time cap, or 45 minutes after its script has ended, if the laptop has not.
Nothing is ever destroyed by these scripts.

## 7. Deviations

None yet.
