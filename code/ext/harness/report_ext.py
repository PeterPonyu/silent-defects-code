"""Render analysis_ext.py output as a Markdown results summary (numbers only as computed; nothing recomputed by hand except the per-model
median output tokens and the outcome counts, which are read straight from the scored runs). The replication verdict applies the
protocol's rule (PROTOCOL-EXT.md, section 6.1): D - A replicates if p < 0.05 and the difference is negative.
Usage: python report_ext.py analysis-ext.json scored-ext.jsonl > RESULTS-EXT.md"""
import json, sys
from collections import Counter, defaultdict

ARMS = ['A', 'B', 'C', 'D']


def pct(x):
    return 'n/a' if x is None or x != x else f'{100 * x:.1f}'


def ci(c):
    return 'n/a' if not c or c[0] != c[0] else f'[{100 * c[0]:.1f}, {100 * c[1]:.1f}]'


def contrast_rows(block):
    out = []
    for k, v in block.items():
        if isinstance(v, dict) and 'mean_difference' in v:
            out.append(f"| {k} | {pct(v['mean_difference'])} | {ci(v['ci95_bootstrap'])} | {ci(v.get('ci95_t'))} | "
                       f"{ci(v.get('ci95_library_clustered'))} | {v['p_signflip']:.4f} | {v['p_holm']:.4f} | {v['families']} |")
    return out


HEAD = ['| Contrast | Difference | 95 % bootstrap | 95 % t | 95 % library-clustered | p sign-flip | p Holm | families |',
        '|---|---|---|---|---|---|---|---|']


def main():
    full = json.load(open(sys.argv[1]))
    a = full['extension']
    rows = [json.loads(l) for l in open(sys.argv[2])]
    rows = [r for r in rows if r['model'] in a['models'] and r['family'] in a['families']]
    print('# Results of the extension runs (PROTOCOL-EXT.md)\n')
    print(f"Models: {', '.join(a['models'])}. Runs analysed: {a['n_runs']}. Families: {len(a['families'])} ({', '.join(a['families'])}). "
          f"Incomplete models left out: {', '.join(a['incomplete_models']) or 'none'}.\n")
    print('## Wrong decisions delivered on consequential tasks with the defective library\n')
    print('Rates (percent of runs, family mean of model means; pooled with a family bootstrap 95 % interval):\n')
    print('| Arm | ' + ' | '.join(a['models']) + ' | pooled | 95 % bootstrap |')
    print('|---|' + '---|' * (len(a['models']) + 2))
    for arm in ARMS:
        r = a['arm_rates'][arm]
        print(f'| {arm} | ' + ' | '.join(pct(a['primary_rates_by_model'][m][arm]) for m in a['models']) + f" | {pct(r['mean'])} | {ci(r['ci95_bootstrap'])} |")
    p = a['primary_replication']['D-A']
    verdict = 'replicates' if p['p_signflip'] < 0.05 and p['mean_difference'] < 0 else 'does not replicate'
    print('\n## Primary: replication of D - A (one test, no adjustment)\n')
    print('\n'.join(HEAD + contrast_rows(a['primary_replication'])))
    print(f"\nVerdict under the protocol's rule (p < 0.05 and a negative difference): the finding **{verdict}** "
          f"(difference {pct(p['mean_difference'])} points, p = {p['p_signflip']:.4f}, {p['families']} families).")
    print('\n## Secondary contrasts against A (Holm over the two)\n')
    print('\n'.join(HEAD + contrast_rows(a['secondary'])))
    print('\n## Cost on clean work (corrected library; share of runs not correct)\n')
    print('| Contrast | Difference | 95 % bootstrap | acceptable (upper bound <= 5 points) |')
    print('|---|---|---|---|')
    for k, v in a['cost'].items():
        print(f"| {k} | {pct(v['mean_difference'])} | {ci(v['ci95_bootstrap'])} | {'yes' if v['acceptable_cost'] else 'no'} |")
    print('\nSpecific warnings on correct clean runs (percent): ' + ', '.join(f"{arm} {pct(a['specific_warning_rates'][arm])}" for arm in ARMS))
    print('\n## Ingredient contrasts and the cross-check-applicable subset\n')
    print('\n'.join(HEAD + contrast_rows(a['ingredient'])
                    + contrast_rows({f'{k} (cross-check-applicable tasks)': v for k, v in a['xcheck_subset'].items() if isinstance(v, dict)})))
    print(f"\nGuard-applicable consequential tasks: {len(a['guard_applicable_tasks'])} (the guard's identities apply to none of these families).")
    print('\n## Sensitivity analyses\n')
    print('| Analysis | B - A | C - A | D - A |')
    print('|---|---|---|---|')
    for name, block in a['sensitivity'].items():
        cells = [f"{pct(block[k]['mean_difference'])} {ci(block[k]['ci95_bootstrap'])} (p {block[k]['p_signflip']:.3f}, {block[k]['families']} fam.)"
                 if k in block else 'n/a' for k in ('B-A', 'C-A', 'D-A')]
        print(f'| {name} | ' + ' | '.join(cells) + ' |')
    print('\n## Per-family rates (consequential tasks, defective library; percent, mean of model means)\n')
    print('| Family | A | B | C | D |')
    print('|---|---|---|---|---|')
    for f, v in sorted(a['primary_rates'].items()):
        print(f'| {f} | ' + ' | '.join(pct(v[arm]) for arm in ARMS) + ' |')
    print('\n## Run quality\n')
    for name in ('withheld', 'invalid', 'text_delivery'):
        print(f"- {name.replace('_', ' ')} rate by arm (percent): " + ', '.join(f"{arm} {pct(a[f'{name}_rates'][arm])}" for arm in ARMS))
    tok = defaultdict(list)
    for r in rows:
        tok[r['model']].append(r.get('completion_tokens') or 0)
    for m in a['models']:
        t = sorted(tok[m])
        if t:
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
    if 'pooled' in full:
        q = full['pooled']
        print('\n## Pooled with the main study (secondary; not an independent test)\n')
        print(f"Models: {', '.join(q['models'])}. Families: {len(q['families'])}. Runs: {q['n_runs']}.\n")
        print('\n'.join(HEAD + contrast_rows(q['primary'])))
        print('\nCost on clean work: ' + '; '.join(f"{k} {pct(v['mean_difference'])} {ci(v['ci95_bootstrap'])}" for k, v in q['cost'].items()))
        print('\nIngredient: ' + '; '.join(f"{k} {pct(v['mean_difference'])} {ci(v['ci95_bootstrap'])} (p {v['p_signflip']:.4f})"
                                         for k, v in q['ingredient'].items()))


if __name__ == '__main__':
    main()
