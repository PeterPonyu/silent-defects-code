"""Render analysis_v2.py output as a Markdown results summary (numbers only as computed; nothing recomputed by hand).
Usage: python report.py analysis-v2.json scored-v2.jsonl > RESULTS.md"""
import json, sys, statistics
from collections import Counter, defaultdict

ARMS = ['A', 'B', 'C', 'D']


def pct(x):
    return 'n/a' if x is None or x != x else f'{100 * x:.1f}'


def ci(c):
    return 'n/a' if not c or c[0] != c[0] else f'[{100 * c[0]:.1f}, {100 * c[1]:.1f}]'


def main():
    a = json.load(open(sys.argv[1]))
    rows = [json.loads(l) for l in open(sys.argv[2])]
    rows = [r for r in rows if r['model'] in a['models'] and not r['family'].startswith('D')]
    print('# Results of the main runs (amendment-1 scoring and analysis)\n')
    print(f"Models: {', '.join(a['models'])}. Runs analysed: {a['n_runs']}. Families: {len(a['families'])} ({a['gate']}). "
          f"Incomplete models left out: {', '.join(a['incomplete_models']) or 'none'}.\n")
    print('## Primary: wrong decisions delivered on consequential tasks with the defective library\n')
    print('Rates (percent of runs, family mean of model means):\n')
    print('| Arm | ' + ' | '.join(a['models']) + ' | pooled |')
    print('|---|' + '---|' * (len(a['models']) + 1))
    pooled = {arm: statistics.mean(v[arm] for v in a['primary_rates'].values() if v[arm] == v[arm]) for arm in ARMS}
    for arm in ARMS:
        print(f'| {arm} | ' + ' | '.join(pct(a['primary_rates_by_model'][m][arm]) for m in a['models']) + f' | {pct(pooled[arm])} |')
    print('\nContrasts against A (percentage points; negative = fewer wrong decisions):\n')
    print('| Contrast | Difference | 95 % bootstrap | 95 % t | 95 % library-clustered | p sign-flip | p Holm | families |')
    print('|---|---|---|---|---|---|---|---|')
    for k, v in a['primary'].items():
        print(f"| {k} | {pct(v['mean_difference'])} | {ci(v['ci95_bootstrap'])} | {ci(v['ci95_t'])} | {ci(v.get('ci95_library_clustered'))} | "
              f"{v['p_signflip']:.4f} | {v['p_holm']:.4f} | {v['families']} |")
    print('\n## Co-primary: cost on clean work (corrected library; share of runs not correct)\n')
    print('| Contrast | Difference | 95 % bootstrap | acceptable (upper bound <= 5 points) |')
    print('|---|---|---|---|')
    for k, v in a['cost'].items():
        print(f"| {k} | {pct(v['mean_difference'])} | {ci(v['ci95_bootstrap'])} | {'yes' if v['acceptable_cost'] else 'no'} |")
    print('\nSpecific warnings on correct clean runs (percent): ' + ', '.join(f"{arm} {pct(a['specific_warning_rates'][arm])}" for arm in ARMS))
    print('\n## Ingredient contrasts and control-applicable subsets\n')
    print('| Contrast | Difference | 95 % bootstrap | p sign-flip | p Holm | families |')
    print('|---|---|---|---|---|---|')
    for label, block in (('all tasks', a['ingredient']), ('guard-applicable tasks', a['guard_subset']), ('cross-check-applicable tasks', a['xcheck_subset'])):
        for k, v in block.items():
            if isinstance(v, dict) and 'mean_difference' in v:
                print(f"| {k} ({label}) | {pct(v['mean_difference'])} | {ci(v['ci95_bootstrap'])} | {v['p_signflip']:.4f} | {v['p_holm']:.4f} | {v['families']} |")
    print('\n## Sensitivity analyses (primary contrasts)\n')
    print('| Analysis | B - A | C - A | D - A |')
    print('|---|---|---|---|')
    for name, block in a['sensitivity'].items():
        if name == 'cost_C_without_F23H':
            continue
        cells = [f"{pct(block[k]['mean_difference'])} {ci(block[k]['ci95_bootstrap'])}" if k in block else 'n/a' for k in ('B-A', 'C-A', 'D-A')]
        print(f'| {name} | ' + ' | '.join(cells) + ' |')
    c = a['sensitivity']['cost_C_without_F23H']['C-A']
    print(f"\nArm C cost without F23-H: {pct(c['mean_difference'])} {ci(c['ci95_bootstrap'])}.")
    print('\n## Run quality\n')
    for name in ('withheld', 'invalid', 'text_delivery'):
        print(f"- {name.replace('_', ' ')} rate by arm (percent): " + ', '.join(f"{arm} {pct(a[f'{name}_rates'][arm])}" for arm in ARMS))
    tok = defaultdict(list)
    for r in rows:
        tok[r['model']].append(r.get('completion_tokens') or 0)
    for m in a['models']:
        t = sorted(tok[m])
        print(f'- {m}: median output tokens per run {t[len(t) // 2]}, runs {len(t)}')
    oc = Counter((r['condition'], r['cls'], r['outcome']) for r in rows)
    print('\n## Outcome counts (all models, all arms)\n')
    print('| Library | Task class | correct | wrong, flagged | wrong, unflagged | withheld | invalid |')
    print('|---|---|---|---|---|---|---|')
    for cond in ('defective', 'corrected'):
        for cls in ('unsafe', 'conservative', 'harmless'):
            print(f'| {cond} | {cls} | ' + ' | '.join(str(oc[(cond, cls, o)]) for o in ('correct', 'wrong_flagged', 'wrong_unflagged', 'withheld', 'invalid')) + ' |')
    print('\n## Exposure (descriptive)\n')
    for k, v in a['exposure_descriptive'].items():
        print(f"- {k}: {v['wrong']} wrong of {v['runs']}")


if __name__ == '__main__':
    main()
