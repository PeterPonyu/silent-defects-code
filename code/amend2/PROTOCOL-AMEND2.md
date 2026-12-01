# Amendment 2: reasoning depth within models, and two added model families (declared before any of its runs)

Status: frozen with `AMEND2-SHA256.txt` before any of its runs. Requested by the user on 2026-11-16 (the reasoning-depth variants, and
"more vendors and architectures like Mistral, Microsoft Phi"). The main study (`../PROTOCOL-V3.md`, amendment 1) and the extension
(`../ext/PROTOCOL-EXT.md`) are unchanged; their runs are inputs here, not re-analysed.

## 1. Questions

1. Within one model, does the depth of its reasoning change how often an agent delivers the wrong decision when its library is defective?
   This is a manipulation within a model, so model identity is held fixed.
2. Do the main findings hold for two further model families from other vendors?

## 2. Conditions and models

- Reasoning variants: the same weights and serving as the main study; only the request's reasoning setting changes.
  - gpt-oss-120b at reasoning effort low and high (the main study ran medium, the model's default);
  - Qwen3.6-35B-A3B and Gemma-4-26B-A4B with thinking off (the main study ran with thinking on).
- Added models (revisions, files, sizes and checksums pinned in `box/model-files.json`):
  - Ministral 3 14B Instruct 2512 (Mistral AI; FP8; Apache-2.0), served with its documented flags (Mistral tokenizer, configuration and
    weight formats; the `mistral` tool-call parser);
  - Phi-4-mini-instruct (Microsoft; 3.8B; MIT), served with vLLM's `phi4_mini_json` tool-call parser and its tool chat template.
    Microsoft's 14B phi-4 documents no function calling, so it cannot run in this harness.
  - Serving otherwise as in the main study: vLLM 0.32.0, context 65,536 tokens, the model's own generation configuration, 12,000
    output tokens per turn (`box/serve_new.sh` is the frozen serving script with two new model cases).
- Tool-calling gate for the added models, the main study's (`box/gate.py`): on the 48 development runs (family D28, never scored), at
  least 90 % must end with a valid decision and under 10 % in an error. A model that fails is reported and not run further.

## 3. Manifests

- Variants: arms A and D, the main and extension families, three repeats: 432 + 252 = 684 runs per variant, with run keys and seeds
  identical to the main study's and the extension's (`manifest-main-AD.jsonl`, `manifest-ext-AD.jsonl`); 2,736 runs in all.
- Added models: the full design (arms A to D) on the main manifest (864 runs) and the extension manifest (504): 1,368 runs per model.
- Runs that end in an error get one more pass.

## 4. Scoring and analysis (`harness/analysis_amend2.py`; the amendment-1 building blocks unchanged)

Scoring as before: the frozen scorer's replay for exposure, then amendment-1 scoring (`score_v2.py` for the main families,
`score_ext.py` for the extension families). Default-setting runs come from the main study and the extension.

1. Primary, two tests with Holm: on the 19 families, consequential tasks with the defective library, arm A, family as the unit:
   - RD1: thinking on minus thinking off, Qwen3.6 and Gemma 4 pooled (family value: the mean of the two models);
   - RD2: gpt-oss-120b high minus low reasoning effort.
   Exact two-sided sign-flip tests; family bootstrap, t and library-clustered 95 % intervals. No direction is predicted.
2. Secondary: the same contrasts in arm D; gpt-oss medium minus low and high minus medium; each thinking model alone; D - A within
   every setting; clean-work cost (corrected library, share of runs not correct) for each reasoning contrast in arms A and D.
3. Added models, each alone: the amendment-1 analysis on the main families and the extension analysis on the extension families, as for
   the original models. Arm rates of every model and setting are compared descriptively; there is no test across models.

Interpretation: switching thinking off also changes output length and turn structure, so the contrasts estimate the effect of the
setting as deployed, not of reasoning in the abstract.

## 5. Box

The extension's box (instance [id removed], A100 SXM4 80 GB, machine [id removed]), right after the extension run; no new rental. The main study's
environments are rebuilt from its locks and its 108 reference values re-checked on the box within 1e-6; any mismatch stops the run before
a model is served. Downloads: 23.4 GB for the two added models. Estimated 2.5 to 3 hours. The laptop watchdog caps the box at [amount removed] and 6.5
hours from its start (14:22 UTC) and stops it, never destroying it; the user approved destroying it once the outputs are verified on the
laptop. `box/amend2.sh` runs the stage; from the variants on, a failure is recorded in `box-out/errors.txt` and the stage goes on.

## 6. Deviations

Any change after the freeze is recorded as a dated note before the affected outcomes are examined.
