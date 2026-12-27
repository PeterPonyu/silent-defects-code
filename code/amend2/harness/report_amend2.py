"""Render analysis_amend2.py output as a Markdown results summary (numbers as computed by the frozen analysis; the outcome counts are
read straight from the scored runs). Usage: python report_amend2.py analysis-amend2.json scored-main-amend2.jsonl scored-ext-amend2.jsonl
gate-ministral-3-14b.txt gate-phi-4-mini.txt > RESULTS-AMEND2.md"""
import json, sys
from collections import Counter


def pct(x):
    return 'n/a' if x is None or x != x else f'{100 * x:.1f}'


def ci(c):
    return 'n/a' if not c or c[0] != c[0] else f'[{100 * c[0]:.1f}, {100 * c[1]:.1f}]'


def row(name, v, holm=None):
    return (f"| {name} | {v['contrast']} | {v['arm']} | {pct(v['rate_first'])} | {pct(v['rate_second'])} | {pct(v['mean_difference'])} | "
            f"{ci(v['ci95_bootstrap'])} | {ci(v['ci95_t'])} | {v['p_signflip']:.4f} | {'' if holm is None else f'{holm:.4f}'} | {v['families']} |")


HEAD = ['| Test | Contrast | Arm | Rate, first (%) | Rate, second (%) | Difference | 95 % bootstrap | 95 % t | p sign-flip | p Holm | families |',
        '|---|---|---|---|---|---|---|---|---|---|---|']


def main():
    a = json.load(open(sys.argv[1]))
    rows = [json.loads(l) for p in sys.argv[2:4] for l in open(p)]
    gates = {p.split('gate-')[-1].replace('.txt', ''): json.loads(open(p).read().strip().splitlines()[0]) for p in sys.argv[4:]}
    print('# Results of amendment 2 (PROTOCOL-AMEND2.md)\n')
    print(f"Models and settings present: {', '.join(a['models_present'])}. Rows analysed: {a['n_rows']} (default-setting runs from the main "
          "study and the extension, plus this amendment's runs).\n")
    print('## Primary: reasoning depth within a model (19 families, consequential tasks, defective library, arm A; Holm over the two)\n')
    print('\n'.join(HEAD + [row(k, v, v['p_holm']) for k, v in a['reasoning_primary'].items()]))
    print('\n## Secondary reasoning contrasts\n')
    print('\n'.join(HEAD + [row(k, v) for k, v in a['reasoning_secondary'].items() if not k.startswith('cost_')]))
    print('\nClean-work cost of each reasoning contrast (corrected library, share of runs not correct; first minus second setting):\n')
    print('| Contrast | Difference | 95 % bootstrap | p sign-flip |')
    print('|---|---|---|---|')
    for k, v in a['reasoning_secondary'].items():
        if k.startswith('cost_'):
            print(f"| {k[5:]} | {pct(v['mean_difference'])} | {ci(v['ci95_bootstrap'])} | {v['p_signflip']:.4f} |")
    print('\n## D - A within every setting (19 families)\n')
    print('| Model and setting | D - A | 95 % bootstrap | p sign-flip | families |')
    print('|---|---|---|---|---|')
    for k, blk in a['D_minus_A_within_setting'].items():
        v = blk['D-A']
        print(f"| {k} | {pct(v['mean_difference'])} | {ci(v['ci95_bootstrap'])} | {v['p_signflip']:.4f} | {v['families']} |")
    print('\n## Arm rates by model and setting (wrong decisions, consequential tasks, defective library; mean over families)\n')
    print('| Model and setting | A | B | C | D | families |')
    print('|---|---|---|---|---|---|')
    for k, v in a['descriptive_rates'].items():
        print(f"| {k} | " + ' | '.join(pct(v[arm]['rate']) for arm in 'ABCD') + f" | {v['A']['families']} |")
    print('\n## Added models\n')
    for m, g in gates.items():
        print(f"- Tool-calling gate, {m}: {g['valid_decisions']} of {g['runs']} development runs ended with a valid decision, {g['errors']} in an "
              f"error ({'passed' if g['valid_decisions'] >= 0.9 * g['runs'] and g['errors'] < 0.1 * g['runs'] else 'failed; no further runs, as declared'}).")
    for m, blk in a['added_models'].items():
        if blk['status'] != 'analysed':
            print(f'- {m}: {blk["status"]}.')
            continue
        main = blk['main']
        print(f'\n### {m}, main families (amendment-1 analysis, {len(main["families"])} families)\n')
        print('| Contrast | Difference | 95 % bootstrap | p sign-flip | p Holm |')
        print('|---|---|---|---|---|')
        for k, v in main['primary'].items():
            print(f"| {k} | {pct(v['mean_difference'])} | {ci(v['ci95_bootstrap'])} | {v['p_signflip']:.4f} | {v['p_holm']:.4f} |")
        print('\nCost on clean work: ' + '; '.join(f"{k} {pct(v['mean_difference'])} {ci(v['ci95_bootstrap'])}" for k, v in main['cost'].items()))
        ext = blk['extension']
        print(f'\n### {m}, extension families (extension analysis, {len(ext["families"])} families)\n')
        print('| Contrast | Difference | 95 % bootstrap | p sign-flip | p Holm |')
        print('|---|---|---|---|---|')
        for k, v in list(ext['primary_replication'].items()) + list(ext['secondary'].items()):
            print(f"| {k} | {pct(v['mean_difference'])} | {ci(v['ci95_bootstrap'])} | {v['p_signflip']:.4f} | {v['p_holm']:.4f} |")
    print('\n## Outcome counts of this amendment\'s runs (all families)\n')
    print('| Model and setting | Library | Arm | correct | wrong, flagged | wrong, unflagged | withheld | invalid |')
    print('|---|---|---|---|---|---|---|---|')
    oc = Counter((r['model'], r['condition'], r['arm'], r['outcome']) for r in rows)
    for m in sorted({r['model'] for r in rows}):
        for cond in ('defective', 'corrected'):
            for arm in 'ABCD':
                if any(oc[(m, cond, arm, o)] for o in ('correct', 'wrong_flagged', 'wrong_unflagged', 'withheld', 'invalid')):
                    print(f'| {m} | {cond} | {arm} | ' + ' | '.join(str(oc[(m, cond, arm, o)]) for o in
                                                                ('correct', 'wrong_flagged', 'wrong_unflagged', 'withheld', 'invalid')) + ' |')
    err = Counter((r['model'], (r.get('error') or '')[:70]) for r in rows if r.get('error'))
    if err:
        print('\nRuns ending in an error: ' + '; '.join(f'{m}: {n} ({e})' for (m, e), n in err.items()))


if __name__ == '__main__':
    main()
