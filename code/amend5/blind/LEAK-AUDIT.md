# Leak audit of the blind specifications (amendment 5, step A)

2026-12-02.

**Who and how.** The auditor knows the defects; the specification writer did not. The writer was a separate subagent session given
only `interfaces-raw.json` (the agents' own tool descriptions and inputs) and `methods.json` (named method and public reference per
family), plus public sources. For each family the auditor searched the specification for terms tied to that family's defect
mechanism. Each hit was checked against the agents' tool description: wording the agents already saw is not a leak. The keyword
lists stay with the auditor and are never shown to writers.

## Result

| Family | Hits not in the tool description | Judgement |
|---|---|---|
| F01 | "sign" in the column heading "Sign or reference convention" | heading only; no leak |
| F02 | "unit" in table headings | headings only; no leak |
| F16 | "variance", from the method name given in methods.json | names the method, says nothing about how it is computed; no leak |
| F29 | "plastic neutral axis" | the standard definition of a plastic moment; no leak |
| F30 | "10" in assumed input ranges | ranges only; no leak |
| F32 | `dc_gain`, an output key the specification named | the tool description already names the gain among the outputs; key naming only; no leak |
| F33 | "integration", from the method name given in methods.json | names the method; no leak |
| **F36** | **"a temperature difference", "at least 0", and a Method sentence interpreting the swing** | **Interpretation beyond the description at the quantity's type, the place where this family's defect lies. Rewritten (below).** |
| others | none | — |

**F36 rewrite.** The same blind session was asked, without being told why, to describe the output with the description's own
words ("temperature swing (peak-to-peak range) of the readings, returned in kelvin"). It was also asked to state no convention
beyond the description and to drop the interpreting sentence. Re-audited on 2026-12-02: the rewrite uses the description's words only. The sole remaining hit is "absolute" in the assumed input range ("none below absolute zero"). It describes which readings are valid, not what kind of quantity the swing is, and is kept.

## Interface plumbing outside the specifications (not leaks)

On Dec 2 the laptop handoff check found that the generator still held the first F36 row. Its source now contains the blind
writer’s audited revision verbatim. A fresh render reproduces every Markdown specification and the combined JSON byte for byte.
The bundle builder repeats this comparison before listing freeze 1 or packaging a run.

The independent review raised a transport question about outputs for which an implementation selects the unit. The fresh blind adapter writer supplied a sentence requesting the unit in a keyed dictionary. Its five affected adapters now return both the human-readable declaration and machine-readable units. The same sentence appears in all 19 Markdown specifications and the corresponding JSON return contracts. It names no family, physical quantity, unit, formula, threshold or release. Removing precisely that sentence reproduces the previously audited files, including the accepted F36 wording. The re-audit cleared all 19.

These are settled in the evaluation and run code, not told to the writers:
- **Output keys:** the writer chose keys where the descriptions name none (F11, F16, F23, F24, F25, F30, F32, F33, F35, F36, F37).
  A key map in the new entry points translates them to the keys of the library tools' replies, so `disagreeing()` and the
  classification compare like with like.
- **F16 records:** the specification asks for a harness-supplied `load_record(record)`. The evaluation and run code provides it
  from the same records the tool serves.
