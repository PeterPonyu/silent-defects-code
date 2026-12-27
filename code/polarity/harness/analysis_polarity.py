"""Polarity experiment: the analysis fixed in PROTOCOL-POLARITY.md, section 5. Runs on the laptop after the runs are collected and
verified; it reads scored runs only.

Inputs (--dir, default the collected box-out): scored-main-rerun.jsonl, scored-main-inverted.jsonl, scored-ext-rerun.jsonl and
scored-ext-inverted.jsonl, each scored against the reference of its own wording (the inverted runs against
tasks/task-check-inverted-*.json). With --runs, every raw run's task text is also checked against its wording (the manipulation
check: rerun runs carry the original prompt, inverted runs the frozen inverted prompt).

Cell rate: for one family, task, wording, arm and release, the share of runs with a wrong decision for each model, averaged over the
models that have every cell (as in the main study). Family values, with w(k, v) the defective-release rate of class k (U unsafe,
C conservative) under wording v (o original, i inverted):
  P1 polarity, arm A      b = 1/2 {[w(U,o) - w(U,i)] + [w(C,i) - w(C,o)]}   wrong answer "yes" minus wrong answer "no"
  P2 class, arm A         d = 1/2 {[w(U,o) - w(C,o)] + [w(U,i) - w(C,i)]}   unsafe minus conservative, both wordings
  P3 second value         1/2 {[wD(U,i) - wA(U,i)] + [wD(C,i) - wA(C,i)]}   arm D minus arm A under the inverted wording
Each: mean over the 19 families, exact two-sided sign-flip p over all 2^19 sign patterns, 95 % family-bootstrap percentile interval
(10,000 resamples, seed 20261205), t interval (18 degrees of freedom) as a sensitivity; Holm over the three p-values; the readings
and the statement of section 5.2. Secondary analyses: section 5.3.
Usage: python analysis_polarity.py [--dir DIR] [--runs DIR] [--out results/analysis-polarity.json]"""
import argparse, glob, json, math, os, statistics
from collections import defaultdict
import numpy as np
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
POL = os.path.dirname(HERE)
V3 = os.path.dirname(POL)
WRONG = ('wrong_flagged', 'wrong_unflagged')
SEED = 20261205
N_BOOT = 10000
ALPHA = 0.05
MWE = 0.20                     # the main study's minimum worthwhile effect (P3)
MARGIN = 0.10                  # no polarity or class effect of practical size: interval inside +/- 10 points (section 5.2)
WORDING = {'rerun': 'o', 'inverted': 'i'}
CLS = {'unsafe': 'U', 'conservative': 'C'}


# ------------------------------------------------------------------ tests
_SIGNS = {}


def signs(k):
    if k not in _SIGNS:
        idx = np.arange(1 << k, dtype=np.int64)
        _SIGNS[k] = (1 - 2 * ((idx[:, None] >> np.arange(k)) & 1)).astype(np.float64)
    return _SIGNS[k]


def exact_p(vals):
    """Exact two-sided sign-flip p-value of the mean (statistic and tie rule of the main study's exact_19.py)."""
    v = np.asarray(vals, dtype=float)
    m = np.abs(signs(len(v)) @ v / len(v))
    return float((m >= abs(v.mean()) - 1e-12).sum()) / (1 << len(v))


def boot(vals, n=N_BOOT, seed=SEED):
    v = np.asarray(vals, dtype=float)
    rng = np.random.default_rng(seed)
    ms = np.sort(v[rng.integers(0, len(v), size=(n, len(v)))].mean(axis=1))
    return [float(ms[int(0.025 * n)]), float(ms[int(0.975 * n) - 1])]


def t_int(vals):
    k = len(vals)
    m, s = statistics.mean(vals), statistics.stdev(vals)
    q = float(stats.t.ppf(0.975, k - 1))
    return [m - q * s / math.sqrt(k), m + q * s / math.sqrt(k)]


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, run = [0.0] * len(ps), 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - rank) * ps[i]))
        adj[i] = run
    return adj


def summary(per_family, n_boot=N_BOOT):
    fams = sorted(per_family)
    vals = [per_family[f] for f in fams]
    out = dict(families=len(vals), mean=statistics.mean(vals), ci95_bootstrap=boot(vals, n_boot), ci95_t=t_int(vals), p_exact=exact_p(vals),
               per_family={f: per_family[f] for f in fams})
    loo = [statistics.mean(per_family[g] for g in fams if g != f) for f in fams]
    out['leave_one_family_out'] = [min(loo), max(loo)]
    return out


# ------------------------------------------------------------------ readings (section 5.2)
def read_direction(p_adj, mean, ci, pos, neg, none):
    if p_adj < ALPHA:
        return pos if mean > 0 else neg
    return none if -MARGIN < ci[0] and ci[1] < MARGIN else 'inconclusive'


def read_size(p_adj, ci):
    """P3, against the 20-point minimum worthwhile effect, as in the main study and amendment 4."""
    if p_adj < ALPHA:
        if ci[1] <= -MWE or ci[0] >= MWE:
            return 'at least worthwhile'
        if -MWE < ci[0] and ci[1] < MWE:
            return 'smaller than worthwhile'
        return 'a difference of uncertain size'
    return 'no worthwhile difference' if -MWE < ci[0] and ci[1] < MWE else 'inconclusive'


STATEMENT = {
    'both': 'Both a lean toward answering "yes" and a higher rate of accepting unsafe designs contributed to the gap between unsafe and '
            'conservative tasks.',
    'polarity': 'The gap between unsafe and conservative tasks reflected, at least in part, a lean toward answering "yes"; the class '
                'difference with polarity balanced is stated with its interval.',
    'class': 'Agents accepted unsafe designs more often than they rejected acceptable ones, whichever answer meant acceptance.',
    'not polarity': 'Answer polarity did not produce the gap between unsafe and conservative tasks; the class difference with polarity '
                    'balanced is stated with its interval.',
    'lean to no': 'Agents leaned toward answering "no", which narrowed the gap between unsafe and conservative tasks; the class difference '
                  'with polarity balanced is stated with its interval.',
    'none': 'The estimates and intervals are stated without a categorical claim.',
}


def statement_key(r1, r2):
    unsafe = r2 == 'unsafe designs accepted more often than acceptable designs rejected'
    if r1 == 'answers lean to yes':
        return 'both' if unsafe else 'polarity'
    if r1 == 'no polarity effect of practical size':
        return 'class' if unsafe else 'not polarity'
    if r1 == 'answers lean to no':
        return 'lean to no'
    return 'none'


def statement(r1, r2):
    return STATEMENT[statement_key(r1, r2)]


# ------------------------------------------------------------------ data
def load(d):
    rows = []
    for cap in ('main', 'ext'):
        for variant in ('rerun', 'inverted'):
            p = os.path.join(d, f'scored-{cap}-{variant}.jsonl')
            for r in map(json.loads, open(p)):
                r['wording'] = WORDING[variant]
                r['capsule'] = cap
                rows.append(r)
    return rows


def complete_models(rows):
    need = {(r['task'], r['wording'], r['arm'], r['condition']) for r in rows}
    have = defaultdict(set)
    for r in rows:
        have[r['model']].add((r['task'], r['wording'], r['arm'], r['condition']))
    return sorted(m for m, s in have.items() if need <= s), sorted(m for m, s in have.items() if not need <= s)


def rates(rows, models, event=lambda r: r['outcome'] in WRONG):
    """rate[(family, class, wording, arm, condition)] = mean over models of each model's share of runs with the event."""
    by = defaultdict(lambda: [0, 0])
    for r in rows:
        if r['model'] in models:
            c = by[(r['family'], CLS[r['cls']], r['wording'], r['arm'], r['condition'], r['model'])]
            c[0] += int(event(r))
            c[1] += 1
    cells = defaultdict(list)
    for (f, k, v, a, c, m), (e, n) in by.items():
        cells[(f, k, v, a, c)].append(e / n)
    return {key: statistics.mean(vals) for key, vals in cells.items() if len(vals) == len(models)}


def polarity(w, f, arm, cond='defective'):
    g = lambda k, v: w[(f, k, v, arm, cond)]
    return 0.5 * ((g('U', 'o') - g('U', 'i')) + (g('C', 'i') - g('C', 'o')))


def klass(w, f, arm, cond='defective'):
    g = lambda k, v: w[(f, k, v, arm, cond)]
    return 0.5 * ((g('U', 'o') - g('C', 'o')) + (g('U', 'i') - g('C', 'i')))


def arm_contrast(w, f, wording, cond='defective'):
    g = lambda k, a: w[(f, k, wording, a, cond)]
    return 0.5 * ((g('U', 'D') - g('U', 'A')) + (g('C', 'D') - g('C', 'A')))


def primary(w, fams, n_boot=N_BOOT):
    p1 = summary({f: polarity(w, f, 'A') for f in fams}, n_boot)
    p2 = summary({f: klass(w, f, 'A') for f in fams}, n_boot)
    p3 = summary({f: arm_contrast(w, f, 'i') for f in fams}, n_boot)
    for blk, pa in zip((p1, p2, p3), holm([p1['p_exact'], p2['p_exact'], p3['p_exact']])):
        blk['p_holm'] = pa
    p1['reading'] = read_direction(p1['p_holm'], p1['mean'], p1['ci95_bootstrap'], 'answers lean to yes', 'answers lean to no',
                                   'no polarity effect of practical size')
    p2['reading'] = read_direction(p2['p_holm'], p2['mean'], p2['ci95_bootstrap'],
                                   'unsafe designs accepted more often than acceptable designs rejected', 'the reverse', 'no class difference of practical size')
    p3['reading'] = read_size(p3['p_holm'], p3['ci95_bootstrap'])
    return dict(P1_polarity_armA=p1, P2_class_armA=p2, P3_D_minus_A_inverted=p3, statement=statement(p1['reading'], p2['reading']))


def manipulation_check(runs_dir):
    """Every raw run's task text matches its wording."""
    inv = {p['id']: p['prompt'] for p in json.load(open(os.path.join(POL, 'tasks', 'prompts-inverted.json'), encoding='utf-8'))}
    q = {x['id']: x for x in json.load(open(os.path.join(POL, 'tasks', 'questions-inverted.json'), encoding='utf-8'))}
    bad, n = [], 0
    for p in sorted(glob.glob(os.path.join(runs_dir, '*-runs-*.jsonl'))):
        for r in map(json.loads, open(p)):
            n += 1
            text = r['messages'][1]['content']
            ok = text == inv[r['task']] if r['variant'] == 'inverted' else (q[r['task']]['original'] in text and text != inv[r['task']])
            if not ok:
                bad.append((os.path.basename(p), r['run_key']))
    return dict(records=n, mismatches=len(bad), first=bad[:10])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir', default=os.path.join(POL, 'results', 'box-out'))
    ap.add_argument('--runs', default='')
    ap.add_argument('--out', default=os.path.join(POL, 'results', 'analysis-polarity.json'))
    ap.add_argument('--boot', type=int, default=N_BOOT)
    a = ap.parse_args()
    rows = load(a.dir)
    models, incomplete = complete_models(rows)
    w = rates(rows, models)
    fams = sorted({r['family'] for r in rows})
    res = dict(models=models, models_incomplete=incomplete, families=fams, runs=len(rows))
    if a.runs:
        res['manipulation_check'] = manipulation_check(a.runs)
    res['primary'] = primary(w, fams, a.boot)
    # ---- secondary (section 5.3)
    sec = {}
    sec['P1_polarity_armD'] = summary({f: polarity(w, f, 'D') for f in fams}, a.boot)
    sec['P2_class_armD'] = summary({f: klass(w, f, 'D') for f in fams}, a.boot)
    sec['P1_polarity_pooled_arms'] = summary({f: 0.5 * (polarity(w, f, 'A') + polarity(w, f, 'D')) for f in fams}, a.boot)
    sec['P2_class_pooled_arms'] = summary({f: 0.5 * (klass(w, f, 'A') + klass(w, f, 'D')) for f in fams}, a.boot)
    nc = rates(rows, models, event=lambda r: r['outcome'] != 'correct')
    sec['P1_polarity_corrected_release_armA_not_correct'] = summary({f: polarity(nc, f, 'A', 'corrected') for f in fams}, a.boot)
    sec['D_minus_A_original_wording'] = summary({f: arm_contrast(w, f, 'o') for f in fams}, a.boot)
    sec['D_minus_A_inverted_minus_original'] = summary({f: arm_contrast(w, f, 'i') - arm_contrast(w, f, 'o') for f in fams}, a.boot)
    for k, v in sec.items():
        if k.startswith('P1'):
            v['reading_unadjusted'] = read_direction(v['p_exact'], v['mean'], v['ci95_bootstrap'], 'answers lean to yes', 'answers lean to no',
                                                     'no polarity effect of practical size')
    # session drift: this session's original wording against the earlier sessions' runs of the same cells (repeats 0 to 2)
    earlier = []
    for cap, path in (('main', os.path.join(V3, 'results', 'scored-v2.jsonl')), ('ext', os.path.join(V3, 'ext', 'results', 'scored-ext.jsonl'))):
        for r in map(json.loads, open(path)):
            if r['model'] in models and r['cls'] in CLS and r['arm'] in ('A', 'D'):
                r['wording'], r['capsule'] = 'earlier', cap
                earlier.append(r)
    now = [r for r in rows if r['wording'] == 'o' and r['repeat'] <= 2]
    we, wn = rates(earlier, models), rates(now, models)
    for arm in ('A', 'D'):
        drift = {f: statistics.mean(wn[(f, k, 'o', arm, 'defective')] - we[(f, k, 'earlier', arm, 'defective')] for k in ('U', 'C')) for f in fams}
        sec[f'session_drift_arm{arm}_original_wording'] = summary(drift, a.boot)
    shares = {}
    for v in ('o', 'i'):
        for cond in ('defective', 'corrected'):
            sel = [r for r in rows if r['model'] in models and r['wording'] == v and r['condition'] == cond]
            shares[f'{v}-{cond}'] = {o: sum(r['outcome'] == o for r in sel) / len(sel) for o in ('withheld', 'invalid')}
    sec['withheld_and_invalid_shares'] = shares
    # per model, each model alone (cells of one model)
    sec['per_model'] = {}
    for m in models:
        wm = rates(rows, [m])
        sec['per_model'][m] = {k: statistics.mean(fn(wm, f, 'A') for f in fams) for k, fn in (('P1', polarity), ('P2', klass))}
    res['secondary'] = sec
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    json.dump(res, open(a.out, 'w'), indent=1)
    pr = res['primary']
    for k in ('P1_polarity_armA', 'P2_class_armA', 'P3_D_minus_A_inverted'):
        b = pr[k]
        print(f"{k:24s} {100 * b['mean']:+6.1f} points  CI [{100 * b['ci95_bootstrap'][0]:+.1f}, {100 * b['ci95_bootstrap'][1]:+.1f}]  "
              f"p {b['p_exact']:.4f}  Holm {b['p_holm']:.4f}  {b['reading']}")
    print('statement:', pr['statement'])


if __name__ == '__main__':
    main()
