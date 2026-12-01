"""Amendment 3 analysis (PROTOCOL-AMEND3.md, section 5). Family-level rates as in the amendment-1 analysis: for each family and condition,
the mean over the three models of each model's share of runs with the outcome; pooled values are means over families. Contrasts are
family-level differences with exact two-sided sign-flip p-values (all sign assignments), percentile family-bootstrap intervals
(10,000 resamples), t intervals with the exact t quantile and library-clustered bootstrap intervals.

Usage: python analysis_amend3.py --scored DIR [--orig-main ../results/scored-v2.jsonl] [--orig-ext ../ext/results/scored-ext.jsonl]
       [--out analysis-amend3.json]
DIR holds scored-{main,ext}-{rewrite,rerun,neutral,rule}.jsonl, each scored by the capsule's own amendment-1 scorer, and, if Part C ran,
scored-{main,ext}-dense.jsonl."""
import argparse, json, math, os, statistics, sys

HERE = os.path.dirname(os.path.abspath(__file__))
AMEND3 = os.path.dirname(HERE)
V3 = os.path.dirname(AMEND3)
sys.path.insert(0, os.path.join(V3, 'harness'))
import analysis_v2 as V                                    # noqa: E402
from exact_19 import exact_p, t_int, holm                  # noqa: E402

V.LIBRARY.update({'F29': 'sectionproperties', 'F31': 'pygasflow', 'F32': 'python-control', 'F33': 'reliability', 'F34': 'reliability',
                  'F36': 'Pint', 'F37': 'PyNite'})       # the extension's library map (ext/harness/analysis_ext.py)
MAIN = ('F01', 'F02', 'F03', 'F04', 'F11', 'F16', 'F17', 'F23', 'F24', 'F25', 'F30', 'F35')
EXT = ('F29', 'F31', 'F32', 'F33', 'F34', 'F36', 'F37')
MODELS = ['gemma-4-26b-a4b', 'gpt-oss-120b', 'qwen3.6-35b-a3b']
CONSEQ = ('unsafe', 'conservative')
WRONG = V.WRONG
VARIANTS = ('rewrite', 'rerun', 'neutral', 'rule')
N_BOOT = 10000


def load(args):
    rows = []
    for study, path in (('main', args.orig_main), ('ext', args.orig_ext)):
        for r in map(json.loads, open(path)):
            if r['cls'] in CONSEQ and r['arm'] in ('A', 'D') and r['model'] in MODELS:
                rows.append(dict(r, variant='original', study=study))
    for study in ('main', 'ext'):
        for v in VARIANTS:
            p = os.path.join(args.scored, f'scored-{study}-{v}.jsonl')
            if not os.path.exists(p):
                print(f'missing {p}', file=sys.stderr)
                continue
            for r in map(json.loads, open(p)):
                assert r['cls'] in CONSEQ, (p, r['task'])
                rows.append(dict(r, variant=v, study=study))
    return rows


def ftable(rows, sel, num):
    """value[family][(variant, arm)] = mean over the three models of the share of selected runs with num; NaN unless all three have runs."""
    cells = {}
    for r in rows:
        if sel(r):
            cells.setdefault((r['family'], r['variant'], r['arm'], r['model']), []).append(r)
    out = {}
    for (f, v, a, m) in cells:
        out.setdefault(f, {})
    for f in out:
        for v in ('original',) + VARIANTS:
            for a in ('A', 'D'):
                vals = [sum(1 for x in cells[(f, v, a, m)] if num(x)) / len(cells[(f, v, a, m)]) for m in MODELS if (f, v, a, m) in cells]
                out[f][(v, a)] = statistics.mean(vals) if len(vals) == len(MODELS) else float('nan')
    return out


def pooled(tab, key, fams):
    vals = [tab[f][key] for f in fams if f in tab and tab[f][key] == tab[f][key]]
    if not vals:
        return None
    return dict(rate=statistics.mean(vals), ci95_bootstrap=V.boot(vals, N_BOOT), families=len(vals))


def contrast(tab, k1, k0, fams):
    d = {f: tab[f][k1] - tab[f][k0] for f in fams if f in tab and tab[f][k1] == tab[f][k1] and tab[f][k0] == tab[f][k0]}
    if not d:
        return None
    vals = [d[f] for f in sorted(d)]
    cnt, tot = exact_p(vals)
    return dict(mean_difference=statistics.mean(vals), families=len(vals), nonzero_families=sum(1 for x in vals if abs(x) > 1e-12),
                ci95_bootstrap=V.boot(vals, N_BOOT), ci95_t=t_int(vals) if len(vals) > 1 else None,
                ci95_library_clustered=V.boot_clustered(d, N_BOOT), p_exact=cnt / tot, per_family={f: d[f] for f in sorted(d)})


def mtable(rows, model, sel, num):
    """value[family][arm] = one model's share of selected runs with num (no averaging over models)."""
    cells = {}
    for r in rows:
        if r['model'] == model and sel(r):
            cells.setdefault((r['family'], r['arm']), []).append(num(r))
    out = {}
    for (f, arm), v in cells.items():
        out.setdefault(f, {})[arm] = statistics.mean(v)
    for f in out:
        for arm in ('A', 'D'):
            out[f].setdefault(arm, float('nan'))
    return out


def part_c(args, fams):
    """Dense models of the same generation as two main-study models (PROTOCOL-AMEND3.md, Part C): each model alone, and dense minus
    mixture-of-experts within developer, arms A and D, consequential tasks with the defective release; Holm over the four contrasts."""
    dense = []
    for study in ('main', 'ext'):
        p = os.path.join(args.scored, f'scored-{study}-dense.jsonl')
        if os.path.exists(p):
            dense += [dict(r, study=study) for r in map(json.loads, open(p))]
    if not dense:
        return None
    moe = []
    for path in (args.orig_main, args.orig_ext):
        moe += [r for r in map(json.loads, open(path)) if r['arm'] in ('A', 'D')]
    pairs = {'qwen3.6-27b': 'qwen3.6-35b-a3b', 'gemma-4-31b': 'gemma-4-26b-a4b'}
    cd = lambda r: r['condition'] == 'defective' and r['cls'] in CONSEQ
    cc = lambda r: r['condition'] == 'corrected'
    res, ps, names = {}, [], []
    for m, base in pairs.items():
        if not any(r['model'] == m for r in dense):
            continue
        wd, wb = mtable(dense, m, cd, lambda r: r['outcome'] in WRONG), mtable(moe, base, cd, lambda r: r['outcome'] in WRONG)
        cost = mtable(dense, m, cc, lambda r: r['outcome'] != 'correct')
        both = {f: {('d', arm): wd[f][arm] for arm in ('A', 'D')} | {('m', arm): wb[f][arm] for arm in ('A', 'D')}
                for f in fams if f in wd and f in wb}
        r = dict(wrong_defective={arm: pooled({f: {arm: wd[f][arm]} for f in wd}, arm, fams) for arm in ('A', 'D')},
                 D_minus_A=contrast(wd, 'D', 'A', fams), cost_D_minus_A=contrast(cost, 'D', 'A', fams),
                 not_correct_corrected={arm: pooled({f: {arm: cost[f][arm]} for f in cost}, arm, fams) for arm in ('A', 'D')},
                 dense_minus_moe={arm: contrast(both, ('d', arm), ('m', arm), fams) for arm in ('A', 'D')})
        for arm in ('A', 'D'):
            if r['dense_minus_moe'][arm]:
                ps.append(r['dense_minus_moe'][arm]['p_exact'])
                names.append((m, arm))
        res[m] = r
    for (m, arm), p in zip(names, holm(ps) if ps else []):
        res[m]['dense_minus_moe'][arm]['p_holm'] = p
    res['gate_runs_note'] = 'tool-calling gate results are in box-out/gate-<model>.txt'
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--scored', required=True)
    ap.add_argument('--orig-main', default=os.path.join(V3, 'results', 'scored-v2.jsonl'))
    ap.add_argument('--orig-ext', default=os.path.join(V3, 'ext', 'results', 'scored-ext.jsonl'))
    ap.add_argument('--out', default=os.path.join(AMEND3, 'results', 'analysis-amend3.json'))
    a = ap.parse_args()
    rows = load(a)
    ALL = MAIN + EXT
    defc = lambda r: r['condition'] == 'defective'
    corr = lambda r: r['condition'] == 'corrected'
    T = {
        'wrong_defective': ftable(rows, defc, lambda r: r['outcome'] in WRONG),
        'withheld_defective': ftable(rows, defc, lambda r: r['outcome'] == 'withheld'),
        'invalid_defective': ftable(rows, defc, lambda r: r['outcome'] == 'invalid'),
        'not_correct_corrected': ftable(rows, corr, lambda r: r['outcome'] != 'correct'),
        'withheld_corrected': ftable(rows, corr, lambda r: r['outcome'] == 'withheld'),
        'wrong_corrected': ftable(rows, corr, lambda r: r['outcome'] in WRONG),
    }
    W = T['wrong_defective']
    keys = [(v, arm) for v in ('original', 'rewrite', 'rerun') for arm in ('A', 'D')] + [('neutral', 'D'), ('rule', 'D')]
    out = {'note': 'amendment 3; PROTOCOL-AMEND3.md', 'runs': {v: sum(1 for r in rows if r['variant'] == v) for v in ('original',) + VARIANTS}}
    out['rates'] = {name: {f'{v}-{arm}': {s: pooled(tab, (v, arm), fams) for s, fams in (('nineteen', ALL), ('main', MAIN), ('ext', EXT))}
                           for v, arm in keys} for name, tab in T.items()}
    out['per_model_wrong_defective'] = {}
    for m in MODELS:
        sub = [r for r in rows if r['model'] == m]
        cells = {}
        for r in sub:
            if defc(r):
                cells.setdefault((r['family'], r['variant'], r['arm']), []).append(r['outcome'] in WRONG)
        out['per_model_wrong_defective'][m] = {f'{v}-{arm}': statistics.mean(
            [statistics.mean(cells[(f, v, arm)]) for f in ALL if (f, v, arm) in cells] or [float('nan')]) for v, arm in keys}

    # Part A: primary A1 and A2, Holm-adjusted as a pair
    A1 = contrast(W, ('rewrite', 'D'), ('rewrite', 'A'), ALL)
    A2 = contrast(W, ('rewrite', 'A'), ('rerun', 'A'), ALL)
    adj = holm([A1['p_exact'], A2['p_exact']]) if A1 and A2 else [None, None]
    out['part_A_primary'] = {'A1_rewrite_D_minus_A': dict(A1 or {}, p_holm=adj[0]), 'A2_rewrite_minus_rerun_arm_A': dict(A2 or {}, p_holm=adj[1])}
    sec = {}
    for name, k1, k0 in (('rewrite_minus_rerun_arm_D', ('rewrite', 'D'), ('rerun', 'D')),
                         ('rerun_D_minus_A', ('rerun', 'D'), ('rerun', 'A')),
                         ('retest_rerun_minus_original_arm_A', ('rerun', 'A'), ('original', 'A')),
                         ('retest_rerun_minus_original_arm_D', ('rerun', 'D'), ('original', 'D')),
                         ('rewrite_minus_original_arm_A', ('rewrite', 'A'), ('original', 'A')),
                         ('rewrite_minus_original_arm_D', ('rewrite', 'D'), ('original', 'D'))):
        sec[name] = {s: contrast(W, k1, k0, fams) for s, fams in (('nineteen', ALL), ('main', MAIN), ('ext', EXT))}
    sec['A1_by_study'] = {s: contrast(W, ('rewrite', 'D'), ('rewrite', 'A'), fams) for s, fams in (('main', MAIN), ('ext', EXT))}
    sec['A2_by_study'] = {s: contrast(W, ('rewrite', 'A'), ('rerun', 'A'), fams) for s, fams in (('main', MAIN), ('ext', EXT))}
    C = T['not_correct_corrected']
    sec['cost_on_correct_work'] = {name: contrast(C, k1, k0, ALL) for name, k1, k0 in (
        ('rewrite_minus_rerun_arm_A', ('rewrite', 'A'), ('rerun', 'A')), ('rewrite_minus_rerun_arm_D', ('rewrite', 'D'), ('rerun', 'D')),
        ('rerun_D_minus_A', ('rerun', 'D'), ('rerun', 'A')), ('rewrite_D_minus_A', ('rewrite', 'D'), ('rewrite', 'A')))}
    out['part_A_secondary'] = sec

    # Part B: primary B1 and B2, Holm-adjusted as a pair; comparator: arm D rerun in the same rental
    B1 = contrast(W, ('neutral', 'D'), ('rerun', 'D'), ALL)
    B2 = contrast(W, ('rule', 'D'), ('rerun', 'D'), ALL)
    adj = holm([B1['p_exact'], B2['p_exact']]) if B1 and B2 else [None, None]
    out['part_B_primary'] = {'B1_neutral_minus_D': dict(B1 or {}, p_holm=adj[0]), 'B2_rule_minus_D': dict(B2 or {}, p_holm=adj[1])}
    out['part_B_secondary'] = {
        'by_study': {name: {s: contrast(W, k1, ('rerun', 'D'), fams) for s, fams in (('main', MAIN), ('ext', EXT))}
                     for name, k1 in (('neutral_minus_D', ('neutral', 'D')), ('rule_minus_D', ('rule', 'D')))},
        'withheld_defective': {name: contrast(T['withheld_defective'], k1, ('rerun', 'D'), ALL)
                               for name, k1 in (('neutral_minus_D', ('neutral', 'D')), ('rule_minus_D', ('rule', 'D')))},
        'cost_on_correct_work': {name: contrast(C, k1, ('rerun', 'D'), ALL)
                                 for name, k1 in (('neutral_minus_D', ('neutral', 'D')), ('rule_minus_D', ('rule', 'D')))},
        'withheld_corrected': {name: contrast(T['withheld_corrected'], k1, ('rerun', 'D'), ALL)
                               for name, k1 in (('neutral_minus_D', ('neutral', 'D')), ('rule_minus_D', ('rule', 'D')))},
    }
    out['part_C'] = part_c(a, ALL)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    json.dump(out, open(a.out, 'w'), indent=1, default=lambda o: list(o) if isinstance(o, tuple) else str(o))
    print('wrote', a.out)


if __name__ == '__main__':
    main()
