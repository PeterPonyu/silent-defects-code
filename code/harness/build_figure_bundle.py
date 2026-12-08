"""Export source-data CSVs (mechanical replay, leave-one-library-out, agent-free audit of the model-written versions)
and build the author's local, self-contained HTML viewer embedding all 10 vector SVG figures inline.

Writes:
  v3/results/source-data/data-mechanical-replay.csv
  v3/results/source-data/data-leave-one-library-out.csv
  v3/results/source-data/data-second-versions-summary.csv
  v3/results/source-data/data-second-versions-families.csv
  v3/results/source-data/data-second-versions-usability.csv
  v3/results/source-data/README.md
  manuscript/figures-full-paper.html   (the author's local viewer; kept out of the data record)
"""
import csv
import html
import json
import re
from pathlib import Path

from figures import NAMES
from figures_ext import EXT_NAMES

HERE = Path(__file__).resolve().parent
V3 = HERE.parent
RES = V3 / 'results'
SD = RES / 'source-data'
MS = V3.parent / 'manuscript'
ALL_NAMES = {**NAMES, **EXT_NAMES}

FIGURES = [
    (1, 'fig-design',
     'Study design: defect families, decision tasks, one agent run and the experimental programme',
     'Defect families with their release pairs and second implementation (a), decision tasks and the acceptance '
     'threshold (b), one agent run with the four control arms and the gate (c), and the seven experiments grouped '
     'by what they test, with the break-even rule (d).'),
    (2, 'fig-contrasts',
     'Effect, cost, and sensitivity of checking instructions, identity guard, and second implementation',
     'Defective-release wrong decisions across arms A–D in the 12 main and 7 extension families with per-model rates '
     'and exact counts (a), primary and ingredient contrasts with Holm-adjusted sign-flip p-values (b), clean-work cost '
     'against the 5-point bound (c), and robustness across 14 sensitivity analyses plus the 13-library leave-one-library-out range (d).'),
    (3, 'fig-family-map',
     'Family-level fault propagation, task-class warnings, exposure, and retrospective mechanical-rule benchmarks',
     'Wrong-decision heatmap for all 19 families across arms A–D with guard coverage markers (a), unsafe vs conservative '
     'rates split into unflagged and flagged errors for both cohorts (b), rates among exposed runs (c), and a retrospective '
     'benchmark of fixed mechanical decision rules on the 513 arm-D runs per release across all 57 tasks (d).'),
    (4, 'fig-reasoning',
     'Reasoning depth, token budget, and the added model Ministral-3-14B-Instruct',
     'Wrong decisions in arms A and D by reasoning effort in gpt-oss-120b and thinking toggle in Qwen3.6-35B-A3B and '
     'Gemma-4-26B-A4B across 19 families (a), median output tokens per run and invalid counts (b), and defective vs '
     'corrected error rates and contrasts for Ministral-3-14B-Instruct across arms A–D (c).'),
    (5, 'fig-rewriting',
     'Task rewriting, arm-D framing and withholding variants, and coded justifications for overrides',
     'Per-model wrong-decision rates across original, rerun, rewritten, neutral-framing, and withholding-rule conditions (a), '
     'primary contrasts grouped by prespecified Holm pair (b), full four-category outcome counts in arm D and its variants (c), '
     'and coded stated justifications in the 42 erroneous arm-D runs comparing reconciled and untruncated rechecks (d).'),
    (6, 'fig-polarity',
     'Polarity-inverted replication',
     'Wrong decisions by task class and wording in arms A and D (a), polarity and class contrasts with secondary '
     'estimates (b), and the second value under both wordings (c).'),
    (7, 'fig-pair-states',
     'Imposed failure modes of a redundant pair, tool-layer gating, and subgroup/secondary contrasts',
     'Full outcome composition across five imposed states of the two channels with exact W/H/I/C counts of 342 runs (a), '
     'the four Holm-adjusted primary tests with Main, Extension, and 13-family exact-agreement subgroup markers (b), '
     'key unadjusted secondary contrasts across 19 families (c), and agent behaviour after the gate withheld at least one result (d).'),
    (8, 'fig-tradeoffs',
     'Operational trade-offs: stop-and-refer tolerance replay and assumed identical-copy sensitivity curves',
     'Post hoc stop-and-refer replay over logged main-study calls showing residual wrong decisions not escalated (a) and '
     'escalation shares on defective vs corrected releases across 1 %, 5 %, and 10 % tolerances (b), alongside assumed '
     'identical-copy sensitivity curves over copy share β under three replacement assumptions (c; modelled scenarios, not measured rates).'),
    (9, 'fig-second-versions',
     'Audit of 284 blindly generated model-written modules and 33 alternative-library adapters',
     'Usable module yield and token cut-offs across five open-weight writers and 33 library adapters (a), family-averaged '
     'numerical and standalone decision accuracy with 95 % family-bootstrap intervals (b), per-family stacked classification '
     'across all 19 families with alternative-library and copy counts (c), cross-writer coincident failure excess per family '
     '(+2.02 pp, exact p = 0.0078; d), and exploratory comparison by public fix timing relative to writer release (e).'),
    (10, 'fig-agent-versions',
     'Agent runs with model-written versions, alternative libraries and a 1 % gate',
     'Outcome composition with both releases for arm B, arm D with the correct second implementation, a drawn written '
     'version, a drawn library version, and the gate (a), primary tests with main and extension estimates (b), '
     'secondary contrasts (c), and wrong decisions by the state of the drawn written version (d).'),
]


def export_new_csvs():
    SD.mkdir(parents=True, exist_ok=True)
    H10 = json.loads((RES / 'historical-replay-lolo.json').read_text())
    AF = json.loads((V3 / 'amend5/results/agent-free-summary.json').read_text())

    # 1. Mechanical replay on the 4,104 original runs (8,499 library calls)
    with (SD / 'data-mechanical-replay.csv').open('w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow([
            'arm', 'release', 'runs', 'library_calls', 'disagreement_calls', 'missing_comparison_calls',
            'input_source', 'rule', 'agent_wrong_pct', 'agent_withheld_pct', 'agent_correct_pct',
            'rule_wrong_pct', 'rule_withheld_pct', 'rule_correct_pct',
        ])
        for arm in 'ABCD':
            for side in ('defective', 'corrected'):
                m = H10['mechanical'][f'{arm}|{side}']
                calls = m['calls']
                for src in ('rules', 'logged_rules'):
                    for rule in ('always_library', 'always_second', 'refer_on_disagreement'):
                        c = m[src][rule]
                        w.writerow([
                            arm, side, m['runs'],
                            calls.get('library_calls', 0), calls.get('disagreement', 0), calls.get('missing_comparison', 0),
                            'prescribed_inputs' if src == 'rules' else 'recorded_calls', rule,
                            f"{100 * c['wrong']['agent']:.2f}", f"{100 * c['withheld']['agent']:.2f}", f"{100 * c['correct']['agent']:.2f}",
                            f"{100 * c['wrong']['rule']:.2f}", f"{100 * c['withheld']['rule']:.2f}", f"{100 * c['correct']['rule']:.2f}",
                        ])

    # 2. Leave-one-library-out across 13 libraries
    with (SD / 'data-leave-one-library-out.csv').open('w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(['scope', 'contrast', 'release', 'omitted_library', 'families_remaining', 'mean_diff_pp', 'ci95_low_pp', 'ci95_high_pp'])
        for key, libs in sorted(H10['leave_one_library_out'].items()):
            scope, contrast, rel = key.split('|')
            for lib, vals in sorted(libs.items()):
                ci = vals.get('ci95') or [None, None]
                w.writerow([
                    scope, contrast, rel, lib, vals.get('families', ''),
                    f"{100 * vals['mean']:.2f}" if vals.get('mean') is not None else '',
                    f"{100 * ci[0]:.2f}" if ci[0] is not None else '',
                    f"{100 * ci[1]:.2f}" if ci[1] is not None else '',
                ])

    # 3. Amendment 5 agent-free pooled summary (sources, sensitivities, per-writer, timing)
    with (SD / 'data-second-versions-summary.csv').open('w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow([
            'group', 'subgroup', 'families', 'versions', 'comparisons',
            'right_pct', 'right_ci_low', 'right_ci_high',
            'copy_pct', 'copy_ci_low', 'copy_ci_high',
            'independent_failure_pct', 'no_value_pct',
            'decision_correct_pct', 'decision_wrong_pct', 'decision_none_pct',
        ])

        def write_st(group, sub, st):
            p = st.get('pooled')
            if not p:
                return
            w.writerow([
                group, sub, st['families'], st['versions'], st['pairs'],
                f"{100 * p['right']['mean']:.2f}", f"{100 * p['right']['ci95'][0]:.2f}", f"{100 * p['right']['ci95'][1]:.2f}",
                f"{100 * p['copy']['mean']:.2f}", f"{100 * p['copy']['ci95'][0]:.2f}", f"{100 * p['copy']['ci95'][1]:.2f}",
                f"{100 * p['independent_failure']['mean']:.2f}", f"{100 * p['no_value']['mean']:.2f}",
                f"{100 * p['decision_correct']['mean']:.2f}", f"{100 * p['decision_wrong']['mean']:.2f}",
                f"{100 * p['decision_none']['mean']:.2f}",
            ])

        for sk in ('written', 'library', 'written_without_agent_writers', 'written_agent_writers_only',
                   'written_without_delegating', 'written_delegating_only'):
            write_st('source_or_sensitivity', sk, AF['states'][sk])
        for wk, wst in sorted(AF['states']['written_by_writer'].items()):
            write_st('writer', wk, wst)
        for tk, tst in sorted(AF['exposure_to_fix']['states_by_timing'].items()):
            write_st('release_timing', tk, tst)

    # 4. Amendment 5 per-family audit & coincident failure excess
    pf_w = AF['states']['written']['per_family']
    pf_l = AF['states']['library']['per_family']
    cf = AF['coincident_failure']['per_family']
    with (SD / 'data-second-versions-families.csv').open('w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow([
            'family_id', 'family_name', 'cohort',
            'written_versions', 'written_pairs', 'written_right_pct', 'written_copy_pct',
            'written_ind_fail_pct', 'written_no_value_pct', 'written_dec_correct_pct',
            'library_versions', 'library_pairs', 'library_right_pct', 'library_copy_pct', 'library_dec_correct_pct',
            'coincident_writers', 'coincident_pairs', 'coincident_excess_pp',
        ])
        for fid in sorted(ALL_NAMES):
            cohort = 'main' if fid in NAMES else 'extension'
            dw = pf_w[fid]
            dl = pf_l.get(fid)
            dc = cf[fid]
            w.writerow([
                fid, ALL_NAMES[fid], cohort,
                dw['versions'], dw['pairs'],
                f"{100 * dw['right']:.2f}", f"{100 * dw['copy']:.2f}",
                f"{100 * dw['independent_failure']:.2f}", f"{100 * dw['no_value']:.2f}",
                f"{100 * dw['decision_correct']:.2f}",
                dl['versions'] if dl else 0, dl['pairs'] if dl else 0,
                f"{100 * dl['right']:.2f}" if dl else '', f"{100 * dl['copy']:.2f}" if dl else '',
                f"{100 * dl['decision_correct']:.2f}" if dl else '',
                dc['writers'], dc['pairs'], f"{100 * dc['excess']:.3f}",
            ])

    # 5. Amendment 5 writer usability breakdown
    with (SD / 'data-second-versions-usability.csv').open('w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(['source', 'writer_or_group', 'requests', 'usable', 'cut_off', 'import_error', 'no_well_formed_reply'])
        for wk, u in sorted(AF['usability']['written']['by_writer'].items()):
            r = u['unusable_by_reason']
            w.writerow(['written', wk, u['versions'], u['usable'], r.get('cut off', 0), r.get('import error', 0), r.get('no well-formed reply', 0)])
        lu = AF['usability']['library']['all']
        w.writerow(['library', 'all_14_families', lu['versions'], lu['usable'], 0, 0, 0])

    # Update source-data/README.md cleanly (human-readable index)
    readme = """# Source data for figures and archived tables

These UTF-8 CSV files hold the source data of every numerical figure panel in the article and the detailed numerical tables behind the supplement.

## Main-paper and figure source files

| File | Contents | Linked exhibit |
|---|---|---|
| `../figure-source-paper.csv` | Every data point, 95 % family-bootstrap interval, and count plotted in Figures 2–5, 7 and 8 | Figs. 2–5, 7–8 |
| `../figure-source-second-versions.csv` | Every plotted value in the agent-free audit of the model-written versions | Fig. 9 |
| `table-1a.csv`, `table-1b.csv` | The 12 main-study and 7 extension defect families, library releases, defects, and second calculations | Table 1 |
| `table-S1.csv` | Acceptance thresholds and reference values for all 57 decision tasks | Table S1 |
| `table-S2.csv` | Open-weight models, repository revisions, quantisation, and serving configuration | Table S2 |

## Archived full numerical tables (integrated visually in Figures 2–10)

| File | Contents | Visualised in |
|---|---|---|
| `data-main-a.csv` – `data-main-e.csv` | Main-study rates by model, primary & ingredient contrasts, clean-work cost, warnings, and task-class splits | Figs. 2–3, Table S4 |
| `data-extension-a.csv` – `data-extension-d.csv` | Extension rates, contrasts, clean-work cost, and 19-family pooled contrasts | Figs. 2–3, Table S4 |
| `data-reasoning-a.csv` – `data-reasoning-c.csv` | Reasoning effort and thinking contrasts, clean-work cost, and median output tokens | Fig. 4, Table S4 |
| `data-ministral.csv` | Ministral-3-14B-Instruct full contrasts and clean-work error shifts (Main & Extension) | Fig. 4c |
| `data-copy-scenarios.csv` | Assumed identical-copy sensitivity scenarios (modelled β thresholds, not measured failure rates) | Fig. 8c |
| `data-sensitivity-main.csv`, `data-sensitivity-extension.csv`, `data-posthoc-a.csv` | Pre-specified and post hoc sensitivity contrasts for B−A, C−A, and D−A | Fig. 2d |
| `data-rewriting-a.csv` – `data-rewriting-g.csv` | Complete task-rewriting and arm-D variant tables by model and release | Fig. 5, Table S4 |
| `data-coding.csv` | Primary reasoning codes and behavioural flags for the 42 erroneous arm-D runs | Fig. 5d |
| `data-failure-modes-a.csv` – `data-failure-modes-e.csv` | Primary, subgroup, secondary, and post-gate contrasts for the failure-mode experiment | Fig. 7, Table S4 |
| `data-gate-replay-a.csv` – `data-gate-replay-c.csv` | Post hoc stop-and-refer replay across 1 %, 5 %, and 10 % tolerances | Fig. 8a–b |
| `data-mechanical-replay.csv` | Retrospective replay of three fixed decision rules across all 4,104 original runs (8,499 library calls) | Fig. 3d |
| `data-leave-one-library-out.csv` | Leave-one-library-out contrasts across all 13 studied Python libraries | Fig. 2d |
| `data-second-versions-summary.csv`, `data-second-versions-families.csv`, `data-second-versions-usability.csv` | Agent-free audit of 475 writer requests (284 usable modules), 33 alternative-library adapters, coincident-failure excess, and release timing | Fig. 9 |
| `data-releases.csv`, `data-posthoc-b.csv`, `data-posthoc-c.csv` | Release metadata; extension and pooled 19-family task-class breakdowns (`Unsafe` vs `Conservative`; value-accuracy and guard-verdict audits are in `../value-audit.json` and `../guard-verdicts.json`) | Fig. 3b, Notes S1, S3, S4 |
| `data-agent-runs-a.csv` – `data-agent-runs-d.csv`, `data-agent-runs-families.csv`, `data-breakeven.csv` | Agent runs with model-written versions, library versions and the gate: outcome counts, primary tests with main and extension estimates, secondary contrasts, outcomes by drawn version state, per-family primary values | Fig. 10, Table 2, Table S4, Note S6 |
| `data-polarity-a.csv`, `data-polarity-b.csv`, `data-polarity-families.csv` | Polarity-inverted replication: cell rates by class, wording and arm with per-model rates, primary and secondary contrasts, per-family primary values | Fig. 6, Table S4, Note S4 |
"""
    (SD / 'README.md').write_text(readme, encoding='utf-8')
    print('exported 5 new source-data CSVs and updated source-data/README.md')


def strip_xml_decl(svg_text, fig_num):
    """Strip XML/DOCTYPE preamble and namespace IDs inside each inline SVG so multiple SVGs coexist cleanly."""
    s = re.sub(r'<\?xml[^>]*\?>', '', svg_text).strip()
    s = re.sub(r'<!DOCTYPE[^>]*>', '', s, flags=re.S).strip()
    # Prefix all id="..." and url(#...) and href="#..." with f{fig_num}_ to prevent SVG clipPath/marker ID collisions!
    ids = set(re.findall(r'\bid="([^"]+)"', s))
    for old_id in sorted(ids, key=len, reverse=True):
        new_id = f'fig{fig_num}_{old_id}'
        s = s.replace(f'id="{old_id}"', f'id="{new_id}"')
        s = s.replace(f'url(#{old_id})', f'url(#{new_id})')
        s = s.replace(f'xlink:href="#{old_id}"', f'xlink:href="#{new_id}"')
        s = s.replace(f'href="#{old_id}"', f'href="#{new_id}"')
    # Make responsive width inside HTML container while keeping exact aspect ratio via viewBox
    s = re.sub(r'(<svg\b[^>]*?)\s+width="[^"]+"', r'\1 width="100%"', s, count=1)
    s = re.sub(r'(<svg\b[^>]*?)\s+height="[^"]+"', r'\1 height="auto"', s, count=1)
    return s


def build_html():
    cards_html = []
    nav_buttons = ['<button class="tab active" data-target="all">All Figures (1–8)</button>']
    for num, stem, title, caption in FIGURES:
        svg_raw = (RES / f'{stem}.svg').read_text(encoding='utf-8')
        svg_inline = strip_xml_decl(svg_raw, num)
        nav_buttons.append(f'<button class="tab" data-target="fig-{num}">Fig. {num}</button>')
        cards_html.append(f"""
<article class="fig-card" id="fig-{num}" data-fig="{num}">
  <header class="fig-head">
    <div>
      <span class="fig-badge">Figure {num}</span>
      <h2>{html.escape(title)}</h2>
    </div>
    <div class="fig-actions">
      <button class="btn-dl" onclick="downloadSvg({num}, '{stem}.svg')">Download SVG</button>
    </div>
  </header>
  <div class="svg-stage">
    <div class="svg-inner" id="svg-wrap-{num}">
      {svg_inline}
    </div>
  </div>
  <p class="fig-cap"><strong>Figure {num}.</strong> {html.escape(caption)}</p>
</article>""")

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>Figures 1–10 — Silent Defects in Engineering Libraries and Tool-Using Agents</title>
<style>
  :root {{
    --ink: #1a2433; --muted: #4b5563; --bg: #f1f5f9; --card: #ffffff;
    --border: #cbd5e1; --navy: #1e3a5f; --teal: #0f8a6e; --coral: #d94826; --blue: #2563eb;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif;
    background: var(--bg); color: var(--ink); line-height: 1.5;
  }}
  .hero {{
    background: linear-gradient(135deg, #162a45 0%, #1e3a5f 60%, #134e4a 100%);
    color: #fff; padding: 28px 24px 22px; border-bottom: 3px solid var(--teal);
  }}
  .hero-inner {{ max-width: 1120px; margin: 0 auto; }}
  .hero h1 {{ margin: 0 0 8px; font-size: 1.38rem; font-weight: 700; letter-spacing: -0.01em; }}
  .hero .meta {{ font-size: 0.88rem; color: #cbd5e1; margin: 0 0 16px; }}
  .hero .meta a {{ color: #93c5fd; text-decoration: none; }}
  .hero .meta a:hover {{ text-decoration: underline; }}
  .kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr)); gap: 10px; }}
  .kpi {{
    background: rgba(255,255,255,0.10); border: 1px solid rgba(255,255,255,0.18);
    border-radius: 8px; padding: 10px 12px;
  }}
  .kpi .val {{ font-size: 1.15rem; font-weight: 700; color: #fff; }}
  .kpi .lbl {{ font-size: 0.74rem; color: #e2e8f0; margin-top: 2px; }}
  .toolbar {{
    position: sticky; top: 0; z-index: 20; background: rgba(255,255,255,0.96);
    backdrop-filter: blur(8px); border-bottom: 1px solid var(--border); padding: 10px 18px;
  }}
  .toolbar-inner {{
    max-width: 1120px; margin: 0 auto; display: flex; flex-wrap: wrap;
    align-items: center; justify-content: space-between; gap: 10px;
  }}
  .tabs {{ display: flex; flex-wrap: wrap; gap: 5px; }}
  .tab {{
    border: 1px solid var(--border); background: #f8fafc; color: var(--ink);
    padding: 5px 11px; border-radius: 6px; font-size: 0.80rem; font-weight: 600; cursor: pointer;
    transition: all 0.15s ease;
  }}
  .tab:hover {{ border-color: var(--navy); color: var(--navy); }}
  .tab.active {{ background: var(--navy); border-color: var(--navy); color: #fff; }}
  .zoom-box {{ display: flex; align-items: center; gap: 8px; font-size: 0.80rem; color: var(--muted); }}
  .zoom-box input {{ width: 110px; accent-color: var(--navy); }}
  main {{ max-width: 1120px; margin: 22px auto 56px; padding: 0 18px; display: flex; flex-direction: column; gap: 24px; }}
  .fig-card {{
    background: var(--card); border: 1px solid var(--border); border-radius: 10px;
    box-shadow: 0 2px 10px rgba(15,23,42,0.05); overflow: hidden;
  }}
  .fig-card.hidden {{ display: none; }}
  .fig-head {{
    display: flex; justify-content: space-between; align-items: flex-start; gap: 14px;
    padding: 14px 18px; background: #f8fafc; border-bottom: 1px solid var(--border);
  }}
  .fig-badge {{
    display: inline-block; font-size: 0.72rem; font-weight: 700; text-transform: uppercase;
    letter-spacing: 0.05em; color: #fff; background: var(--navy); padding: 2px 8px; border-radius: 999px; margin-bottom: 5px;
  }}
  .fig-head h2 {{ margin: 0; font-size: 1.02rem; font-weight: 700; color: var(--ink); }}
  .btn-dl {{
    border: 1px solid var(--navy); background: #fff; color: var(--navy);
    padding: 5px 10px; border-radius: 6px; font-size: 0.76rem; font-weight: 600; cursor: pointer; white-space: nowrap;
  }}
  .btn-dl:hover {{ background: var(--navy); color: #fff; }}
  .svg-stage {{ padding: 18px; overflow-x: auto; background: #fff; text-align: center; }}
  .svg-inner {{ display: inline-block; width: 100%; max-width: 920px; transition: max-width 0.15s ease; }}
  .svg-inner svg {{ display: block; width: 100%; height: auto; }}
  .fig-cap {{
    margin: 0; padding: 12px 18px 16px; font-size: 0.84rem; color: var(--muted);
    background: #fcfcfd; border-top: 1px solid #e2e8f0;
  }}
  .fig-cap strong {{ color: var(--ink); }}
  footer {{ text-align: center; font-size: 0.78rem; color: var(--muted); padding: 0 18px 36px; }}
  @media print {{
    .toolbar, .fig-actions {{ display: none !important; }}
    body {{ background: #fff; }}
    .fig-card {{ break-inside: avoid; box-shadow: none; border: none; margin-bottom: 24px; }}
  }}
</style>
</head>
<body>
<section class="hero">
  <div class="hero-inner">
    <h1>Silent defects in engineering libraries and wrong decisions by tool-using language-model agents</h1>
    <p class="meta">
      Zeyu Fu · Figures 1–10 ·
      Data: <a href="https://doi.org/10.6084/m9.figshare.35168209.v3">figshare</a> ·
      Code: <a href="https://doi.org/10.5281/zenodo.24722937">Zenodo</a> &amp;
      <a href="https://github.com/PeterPonyu/silent-defects-code">GitHub</a>
    </p>
    <div class="kpis">
      <div class="kpi"><div class="val">19 families · 13 libs</div><div class="lbl">12 main + 7 extension (57 tasks)</div></div>
      <div class="kpi"><div class="val">63.9 % → 13.0 %</div><div class="lbl">Arm A → Arm D (−35.6 pp vs Arm B)</div></div>
      <div class="kpi"><div class="val">15,732 scored runs</div><div class="lbl">five experiments; 5,490 runs with model-written versions</div></div>
      <div class="kpi"><div class="val">284 LLM + 33 libs</div><div class="lbl">1.4 % copy · 65.3 % correct decision</div></div>
    </div>
  </div>
</section>

<nav class="toolbar">
  <div class="toolbar-inner">
    <div class="tabs">{''.join(nav_buttons)}</div>
    <div class="zoom-box">
      <label for="zoomRange">Width:</label>
      <input id="zoomRange" type="range" min="600" max="1500" step="50" value="920"/>
      <span id="zoomVal">920 px</span>
    </div>
  </div>
</nav>

<main>
{''.join(cards_html)}
</main>

<footer>
  Self-contained single-file viewer of the vector SVG figures (works offline).
</footer>

<script>
const tabs = document.querySelectorAll('.tab');
const cards = document.querySelectorAll('.fig-card');
tabs.forEach(btn => {{
  btn.addEventListener('click', () => {{
    tabs.forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    const target = btn.dataset.target;
    cards.forEach(c => {{
      c.classList.toggle('hidden', target !== 'all' && c.id !== target);
    }});
    window.scrollTo({{ top: 0, behavior: 'smooth' }});
  }});
}});
const slider = document.getElementById('zoomRange');
const label = document.getElementById('zoomVal');
slider.addEventListener('input', () => {{
  label.textContent = slider.value + ' px';
  document.querySelectorAll('.svg-inner').forEach(el => {{ el.style.maxWidth = slider.value + 'px'; }});
}});
function downloadSvg(num, filename) {{
  const svg = document.querySelector('#svg-wrap-' + num + ' svg');
  if (!svg) return;
  const blob = new Blob([new XMLSerializer().serializeToString(svg)], {{ type: 'image/svg+xml;charset=utf-8' }});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = filename; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}}
</script>
</body>
</html>
"""
    for out in (MS / 'figures-full-paper.html',):
        out.write_text(page, encoding='utf-8')
        print(f'wrote {out} ({out.stat().st_size / 1024:.1f} KB)')


if __name__ == '__main__':
    export_new_csvs()
    build_html()
