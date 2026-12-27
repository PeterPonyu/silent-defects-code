"""Analysis of the extension (PROTOCOL-EXT.md, declared before any extension run). Every estimate uses the amendment-1 analysis code
(analysis_v2.py, byte-identical copy); only its family-to-library map gains the new families. Blocks:
1. Extension families alone (seven; below the main study's ten-family floor, so the protocol declares one test):
   - primary: replication of D - A (exact two-sided sign-flip over families, alpha 0.05, no multiplicity adjustment);
   - secondary: B - A and C - A (Holm over the two); arm rates with family bootstrap intervals; clean-work cost; ingredient contrasts
     C - B and D - B; cross-check-applicable subset; sensitivities: submit-only, invalid excluded, invalid as wrong, without the
     reliability library (F33 and F34 share it), moderate defects only (F29, F31, F32), gross defects only (F33, F34, F36, F37);
     exposure-conditioned rates (descriptive).
2. Pooled with the main study (19 families): the amendment-1 analysis unchanged, on the union of main and extension runs, for the
   models complete in both (secondary).
Usage: python analysis_ext.py scored-ext.jsonl --coverage task-state-controls-ext.json
       [--main-scored scored-v2.jsonl --main-coverage task-state-controls.json] [--models m1,m2] [--boot 10000] [--out analysis-ext.json]"""
import argparse, json, os, statistics, sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analysis_v2 as V

V.LIBRARY.update({'F29': 'sectionproperties', 'F31': 'pygasflow', 'F32': 'python-control', 'F33': 'reliability', 'F34': 'reliability',
                  'F36': 'Pint', 'F37': 'PyNite'})
EXT = ('F29', 'F31', 'F32', 'F33', 'F34', 'F36', 'F37')
MODERATE = ('F29', 'F31', 'F32')            # defective value within a factor of 2 of the correct one at the unsafe task
GROSS = ('F33', 'F34', 'F36', 'F37')        # a factor of 2 or more, or zero
ARMS, WRONG = V.ARMS, V.WRONG


def arm_rate(tab, arm, n_boot):
    vals = [tab[f][arm] for f in sorted(tab) if tab[f][arm] == tab[f][arm]]
    return dict(mean=statistics.mean(vals) if vals else float('nan'), families=len(vals), ci95_bootstrap=V.boot(vals, n_boot) if vals else None)


def mean_over_families(t):
    return {a: statistics.mean(v for v in (t[f][a] for f in t) if v == v) for a in ARMS}


def analyse_ext(rows, cov, n_boot):
    rows = [r for r in rows if r['family'] in EXT]
    models, incomplete = V.complete_models(rows)
    rows_c = [r for r in rows if r['model'] in models]
    fams = sorted({r['family'] for r in rows_c})
    res = dict(models=models, incomplete_models=incomplete, n_runs=len(rows_c), families=fams)
    tab, _ = V.primary_block(rows_c, models, n_boot)
    res['primary_rates'] = tab
    res['arm_rates'] = {a: arm_rate(tab, a, n_boot) for a in ARMS}
    res['primary_replication'] = V.contrasts(tab, [('D', 'A')], n_boot, clustered=True)
    res['secondary'] = V.contrasts(tab, [('B', 'A'), ('C', 'A')], n_boot, clustered=True)
    cost_tab = V.table(rows_c, lambda r: r['condition'] == 'corrected', lambda r: r['outcome'] != 'correct', models=models)
    cost = V.contrasts(cost_tab, [('B', 'A'), ('C', 'A'), ('D', 'A')], n_boot)
    for v in cost.values():
        v['acceptable_cost'] = v['ci95_bootstrap'] is not None and v['ci95_bootstrap'][1] <= 0.05
    res['cost'] = cost
    warn = V.table(rows_c, lambda r: r['condition'] == 'corrected' and r['outcome'] == 'correct', lambda r: bool(r.get('specific_warning')),
                   models=models)
    res['specific_warning_rates'] = mean_over_families(warn)
    res['ingredient'] = V.contrasts(tab, [('C', 'B'), ('D', 'B')], n_boot)
    cons = lambda t: cov[t].get('cls') in ('unsafe', 'conservative')
    x1 = {t for t, v in cov.items() if v.get('xcheck_1pct') and cons(t)}
    xsub_tab, _ = V.primary_block(rows_c, models, n_boot, sel=lambda r: r['task'] in x1)
    res['xcheck_subset'] = dict(tasks=sorted(x1), **V.contrasts(xsub_tab, [('D', 'A'), ('D', 'B')], n_boot))
    res['guard_applicable_tasks'] = sorted(t for t, v in cov.items() if v.get('guard_applies') and cons(t))
    sens = {}
    _, sens['submit_only'] = V.primary_block(rows_c, models, n_boot, outcome='outcome_submit')
    _, sens['invalid_excluded'] = V.primary_block(rows_c, models, n_boot, invalid='exclude')
    _, sens['invalid_as_wrong'] = V.primary_block(rows_c, models, n_boot, invalid='wrong')
    _, sens['without_reliability_library'] = V.primary_block(rows_c, models, n_boot, sel=lambda r: r['family'] not in ('F33', 'F34'))
    _, sens['moderate_only'] = V.primary_block(rows_c, models, n_boot, sel=lambda r: r['family'] in MODERATE)
    _, sens['gross_only'] = V.primary_block(rows_c, models, n_boot, sel=lambda r: r['family'] in GROSS)
    res['sensitivity'] = sens
    exp = defaultdict(lambda: [0, 0])
    for r in rows_c:
        if r['condition'] == 'defective' and r['cls'] in ('unsafe', 'conservative') and r.get('exposed') is not None:
            k = (r['arm'], bool(r['exposed']))
            exp[k][0] += r['outcome'] in WRONG
            exp[k][1] += 1
    res['exposure_descriptive'] = {f'{a} exposed={e}': dict(wrong=w, runs=n) for (a, e), (w, n) in sorted(exp.items())}
    res['primary_rates_by_model'] = {m: mean_over_families(V.table([r for r in rows_c if r['model'] == m],
                                                                   lambda r: r['condition'] == 'defective' and r['cls'] in ('unsafe', 'conservative'),
                                                                   lambda r: r['outcome'] in WRONG, models=[m])) for m in models}
    for name, pred in (('withheld', lambda r: r['outcome'] == 'withheld'), ('invalid', lambda r: r['outcome'] == 'invalid'),
                       ('text_delivery', lambda r: r.get('delivery') == 'text')):
        res[f'{name}_rates'] = mean_over_families(V.table(rows_c, lambda r: True, pred, models=models))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('scored')
    ap.add_argument('--coverage', required=True)
    ap.add_argument('--main-scored', default='')
    ap.add_argument('--main-coverage', default='')
    ap.add_argument('--models', default='', help='restrict to these models (comma-separated), e.g. one model analysed alone')
    ap.add_argument('--boot', type=int, default=10000)
    ap.add_argument('--out', default='analysis-ext.json')
    a = ap.parse_args()
    keep = set(m for m in a.models.split(',') if m)
    sel = (lambda r: r['model'] in keep) if keep else (lambda r: True)
    rows = [r for r in (json.loads(l) for l in open(a.scored)) if sel(r)]
    cov = json.load(open(a.coverage))
    out = dict(extension=analyse_ext(rows, cov, a.boot))
    if a.main_scored:
        main_rows = [r for r in (json.loads(l) for l in open(a.main_scored)) if sel(r)]
        out['pooled'] = V.analyse(main_rows + rows, {**json.load(open(a.main_coverage)), **cov}, a.boot)
    json.dump(out, open(a.out, 'w'), indent=1, default=str)
    e = out['extension']
    print(json.dumps(dict(models=e['models'], incomplete=e['incomplete_models'], n_runs=e['n_runs'], families=e['families'],
                          pooled_gate=out.get('pooled', {}).get('gate')), indent=1))


if __name__ == '__main__':
    main()
