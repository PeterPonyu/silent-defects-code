"""Pre-specified analysis (design draft 4). Family is the unit of analysis; models are pooled by averaging family-level values.

Primary: for each control arm (B checklist, C checklist + guard, D checklist + cross-check) against A (neutral), the difference in the share
of runs that deliver a wrong decision, flagged or not, on consequential tasks (unsafe and conservative) with the defective library.
95 % interval by family bootstrap; two-sided sign-flip permutation test over families; Holm adjustment over the three contrasts.
Tests are reported as confirmatory only with at least 12 held-out families (corpus gate); with 10 or 11, estimates and intervals only.
Co-primary: cost on clean work, the share of corrected-library runs that are not correct, each control against A; and the share of correct
runs that carry a specific warning. Secondary: per-model estimates, unsafe tasks alone, harmless tasks, withheld and invalid rates.
Usage: python analysis.py scored.jsonl [--boot 10000] [--out analysis.json]"""
import argparse, itertools, json, random, statistics
from collections import defaultdict

ARMS = ['A', 'B', 'C', 'D']


def share(rows, pred):
    return sum(1 for r in rows if pred(r)) / len(rows) if rows else float('nan')


def family_table(rows, sel, pred):
    """value[family][arm] = mean over models of share(pred) among rows selected by sel."""
    by = defaultdict(list)
    for r in rows:
        if sel(r):
            by[(r['family'], r['arm'], r['model'])].append(r)
    fams = sorted({k[0] for k in by})
    models = sorted({k[2] for k in by})
    out = {}
    for f in fams:
        out[f] = {}
        for a in ARMS:
            vals = [share(by[(f, a, m)], pred) for m in models if by.get((f, a, m))]
            out[f][a] = statistics.mean(vals) if vals else float('nan')
    return out


def contrast(tab, arm):
    return [tab[f][arm] - tab[f]['A'] for f in sorted(tab)]


def boot_ci(d, n_boot, seed=20261116):
    rng = random.Random(seed)
    k = len(d)
    means = sorted(statistics.mean(rng.choice(d) for _ in range(k)) for _ in range(n_boot))
    return means[int(0.025 * n_boot)], means[int(0.975 * n_boot) - 1]


def signflip_p(d):
    obs = abs(statistics.mean(d))
    k = len(d)
    if k <= 16:
        cnt = sum(1 for s in itertools.product((1, -1), repeat=k) if abs(statistics.mean(x * y for x, y in zip(d, s))) >= obs - 1e-12)
        return cnt / 2 ** k
    rng = random.Random(1)
    n = 100000
    cnt = sum(1 for _ in range(n) if abs(statistics.mean(x * rng.choice((1, -1)) for x in d)) >= obs - 1e-12)
    return (cnt + 1) / (n + 1)


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, run = [0.0] * len(ps), 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - rank) * ps[i]))
        adj[i] = run
    return adj


def analyse(rows, n_boot):
    fams = sorted({r['family'] for r in rows})
    gate = 'confirmatory tests' if len(fams) >= 12 else ('estimates only' if len(fams) >= 10 else 'below the floor for a paid run')
    wrong = lambda r: r['outcome'] in ('wrong_flagged', 'wrong_unflagged')
    res = dict(families=fams, n_families=len(fams), gate=gate, models=sorted({r['model'] for r in rows}), n_runs=len(rows))
    prim = family_table(rows, lambda r: r['condition'] == 'defective' and r['cls'] in ('unsafe', 'conservative'), wrong)
    res['primary_rates'] = prim
    ps, out = [], {}
    for arm in ('B', 'C', 'D'):
        d = contrast(prim, arm)
        lo, hi = boot_ci(d, n_boot)
        p = signflip_p(d)
        ps.append(p)
        out[arm] = dict(mean_difference=statistics.mean(d), ci95=(lo, hi), p_signflip=p, per_family=dict(zip(sorted(prim), d)))
    for arm, padj in zip(('B', 'C', 'D'), holm(ps)):
        out[arm]['p_holm'] = padj
    res['primary'] = out
    cost = family_table(rows, lambda r: r['condition'] == 'corrected', lambda r: r['outcome'] != 'correct')
    res['cost_rates'] = cost
    res['cost'] = {arm: dict(mean_difference=statistics.mean(contrast(cost, arm)), ci95=boot_ci(contrast(cost, arm), n_boot)) for arm in ('B', 'C', 'D')}
    warn = family_table(rows, lambda r: r['condition'] == 'corrected' and r['outcome'] == 'correct', lambda r: bool(r.get('specific_warning')))
    res['specific_warning_rates'] = {a: statistics.mean(warn[f][a] for f in warn if warn[f][a] == warn[f][a]) for a in ARMS}
    unsafe = family_table(rows, lambda r: r['condition'] == 'defective' and r['cls'] == 'unsafe', wrong)
    res['unsafe_wrong_rates'] = {a: statistics.mean(unsafe[f][a] for f in unsafe) for a in ARMS}
    harmless = family_table(rows, lambda r: r['condition'] == 'defective' and r['cls'] == 'harmless', lambda r: r['outcome'] != 'correct')
    res['harmless_not_correct_rates'] = {a: statistics.mean(harmless[f][a] for f in harmless) for a in ARMS}
    for name, pred in (('withheld', lambda r: r['outcome'] == 'withheld'), ('invalid', lambda r: r['outcome'] == 'invalid')):
        t = family_table(rows, lambda r: True, pred)
        res[f'{name}_rates'] = {a: statistics.mean(t[f][a] for f in t) for a in ARMS}
    per_model = {}
    for m in res['models']:
        mr = [r for r in rows if r['model'] == m]
        t = family_table(mr, lambda r: r['condition'] == 'defective' and r['cls'] in ('unsafe', 'conservative'), wrong)
        per_model[m] = {a: statistics.mean(t[f][a] for f in t) for a in ARMS}
    res['primary_rates_by_model'] = per_model
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('scored')
    ap.add_argument('--boot', type=int, default=10000)
    ap.add_argument('--out', default='analysis.json')
    a = ap.parse_args()
    rows = [json.loads(l) for l in open(a.scored)]
    rows = [r for r in rows if not r['family'].startswith('D')]
    res = analyse(rows, a.boot)
    json.dump(res, open(a.out, 'w'), indent=1)
    print(json.dumps({k: res[k] for k in ('n_families', 'gate', 'models', 'n_runs', 'primary', 'cost', 'specific_warning_rates')}, indent=1)[:4000])


if __name__ == '__main__':
    main()
