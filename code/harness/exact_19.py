"""Exact sign-flip p-values and t intervals for every nineteen-family contrast (post hoc correction; see amend2/DEVIATIONS.md).

The frozen analysis code (analysis_v2.signflip) estimates the two-sided sign-flip p-value from 100,000 random sign assignments when a
contrast has more than 16 families, and analysis_v2.t_interval uses the quantile 2.0 for more than 14 families. Amendment 2 declared exact
sign-flip tests and t intervals. This script takes the per-family differences that the frozen analyses wrote, unchanged, and computes
  - the exact two-sided p-value over all 2^k sign assignments (same statistic and tie rule as analysis_v2.signflip),
  - the Holm adjustment where the protocol declared one,
  - the t interval with the t quantile for k - 1 degrees of freedom.
Means, bootstrap and library-clustered intervals are copied from the frozen outputs, not recomputed.
Inputs: amend2/results/analysis-amend2.json, ext/results/analysis-ext.json. Output (stdout): JSON."""
import json, math, os, statistics, sys
import numpy as np
from scipy import stats

V3 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def exact_p(vals):
    v = np.asarray(vals, dtype=float)
    k = len(v)
    idx = np.arange(1 << k, dtype=np.int64)
    signs = 1 - 2 * ((idx[:, None] >> np.arange(k)) & 1)
    m = np.abs((signs * v).mean(axis=1))
    count = int((m >= abs(v.mean()) - 1e-12).sum())
    return count, 1 << k


def t_int(vals):
    k = len(vals)
    m, s = statistics.mean(vals), statistics.stdev(vals)
    q = float(stats.t.ppf(0.975, k - 1))
    return [m - q * s / math.sqrt(k), m + q * s / math.sqrt(k)], q


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, run = [0.0] * len(ps), 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - rank) * ps[i]))
        adj[i] = run
    return adj


def summarise(block):
    pf = block['per_family']
    vals = [pf[f] for f in sorted(pf)]
    count, total = exact_p(vals)
    ti, q = t_int(vals)
    return dict(families=len(vals), mean_difference=block['mean_difference'], ci95_bootstrap=block['ci95_bootstrap'],
                ci95_library_clustered=block.get('ci95_library_clustered'), ci95_t_frozen_code=block.get('ci95_t'),
                p_signflip_frozen_code=block['p_signflip'], p_exact=count / total, p_exact_count=[count, total],
                ci95_t=ti, t_quantile=q)


def main():
    a2 = json.load(open(os.path.join(V3, 'amend2', 'results', 'analysis-amend2.json')))
    ext = json.load(open(os.path.join(V3, 'ext', 'results', 'analysis-ext.json')))['pooled']
    out = {'amendment2_primary': {k: summarise(v) for k, v in a2['reasoning_primary'].items()},
           'amendment2_secondary': {k: summarise(v) for k, v in a2['reasoning_secondary'].items()},
           'amendment2_D_minus_A_within_setting': {k: summarise(v['D-A']) for k, v in a2['D_minus_A_within_setting'].items()},
           'pooled_19_families': {k: summarise(v) for blk in ('primary', 'ingredient') for k, v in ext[blk].items()},
           'pooled_19_families_cost': {k: summarise(v) for k, v in ext['cost'].items()}}
    prim = out['amendment2_primary']
    for k, p in zip(('RD1', 'RD2'), holm([prim['RD1']['p_exact'], prim['RD2']['p_exact']])):
        prim[k]['p_holm_exact'] = p
    pooled = out['pooled_19_families']
    for keys in (('B-A', 'C-A', 'D-A'), ('C-B', 'D-B')):
        for k, p in zip(keys, holm([pooled[k]['p_exact'] for k in keys])):
            pooled[k]['p_holm_exact'] = p
    json.dump(out, sys.stdout, indent=1)


if __name__ == '__main__':
    main()
