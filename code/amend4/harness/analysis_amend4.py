"""Analysis of the failure modes of the redundant pair, the gate in operation and the added models (PROTOCOL-AMEND4.md, section 5).
Family-level rates as in the main analysis: for each family and condition, the mean over the three models of each model's share of
runs with the outcome; pooled values are means over families. A family enters a rate or a contrast only if every model has runs in
the cells it needs; the families used and dropped are reported. Contrasts are family-level differences with exact two-sided
sign-flip p-values (all sign assignments), percentile family-bootstrap intervals (10,000 resamples; the interval used for every
reading, as in the main study), t intervals and library-clustered bootstrap intervals. The four primary tests are Holm-adjusted
together; a primary test over fewer than nineteen families is marked incomplete.

Usage: python analysis_amend4.py --scored DIR [--runs DIR] [--jobs DIR] [--orig-main ../../results/scored-v2.jsonl]
       [--orig-ext ../../ext/results/scored-ext.jsonl] [--out ../results/analysis-amend4.json]
DIR holds scored-{main,ext}-{rerun,shared,swap,gate,gateshared,gateswap}.jsonl, each scored by the capsule's own scorer,
and, if added models ran, scored-{main,ext}-added.jsonl. With --runs (the folder of the run logs), runs are also counted by what the
tool layer did. With --jobs (the finished job files of all servers), each primary test is repeated without the blocks whose runs
did not all meet one server process."""
import argparse, glob, json, os, random, statistics, sys

HERE = os.path.dirname(os.path.abspath(__file__))
AMEND4 = os.path.dirname(HERE)
V3 = os.path.dirname(AMEND4)
sys.path.insert(0, os.path.join(V3, 'harness'))
import analysis_v2 as V                                    # noqa: E402
from exact_19 import exact_p, t_int, holm                  # noqa: E402

V.LIBRARY.update({'F29': 'sectionproperties', 'F31': 'pygasflow', 'F32': 'python-control', 'F33': 'reliability', 'F34': 'reliability',
                  'F36': 'Pint', 'F37': 'PyNite'})
MAIN = ('F01', 'F02', 'F03', 'F04', 'F11', 'F16', 'F17', 'F23', 'F24', 'F25', 'F30', 'F35')
EXT = ('F29', 'F31', 'F32', 'F33', 'F34', 'F36', 'F37')
ALL = MAIN + EXT
STUDIES = (('nineteen', ALL), ('main', MAIN), ('ext', EXT))
MODELS = ['gemma-4-26b-a4b', 'gpt-oss-120b', 'qwen3.6-35b-a3b']
CONSEQ = ('unsafe', 'conservative')
WRONG = V.WRONG
KEYS = [('original', 'B'), ('original', 'D'), ('rerun', 'B'), ('rerun', 'D'), ('shared', 'D'), ('swap', 'D'), ('gate', 'B'),
        ('gateshared', 'B'), ('gateswap', 'B')]
VARIANTS = ('rerun', 'shared', 'swap', 'gate', 'gateshared', 'gateswap')
PAIRS = {'qwen3.6-27b': 'qwen3.6-35b-a3b', 'gemma-4-31b': 'gemma-4-26b-a4b'}     # dense model -> sparse model of the same developer
MWE = 0.20                                                 # minimum worthwhile effect, as in the main study
COST = 0.05                                                # bound on the cost on correct work, as in the main study
N_BOOT = 10000
SEED = 20261116
SPREAD = json.load(open(os.path.join(AMEND4, 'tolerances.json')))['spread']
# families whose correct versions agree to within 0.1 %, so that exact agreement in `shared` is no cue the correct pair lacks
EXACT = tuple(f for f in ALL if SPREAD[f]['largest_difference'] < 1e-3)


def load(a):
    rows = []
    for study, path in (('main', a.orig_main), ('ext', a.orig_ext)):
        for r in map(json.loads, open(path)):
            if r['arm'] in ('B', 'D') and r['model'] in MODELS:
                rows.append(dict(r, variant='original', study=study))
    for study in ('main', 'ext'):
        for v in VARIANTS:
            p = os.path.join(a.scored, f'scored-{study}-{v}.jsonl')
            if not os.path.exists(p):
                print(f'missing {p}', file=sys.stderr)
                continue
            for r in map(json.loads, open(p)):
                assert r['cls'] != 'harmless', (p, r['task'])
                rows.append(dict(r, variant=v, study=study))
    return rows


def ftable(rows, sel, num, models=MODELS):
    """value[family][(variant, arm)] = mean over the models of the share of selected runs with num; NaN unless every model has runs."""
    cells = {}
    for r in rows:
        if sel(r):
            cells.setdefault((r['family'], r['variant'], r['arm'], r['model']), []).append(num(r))
    out = {}
    for f in {k[0] for k in cells}:
        out[f] = {}
        for key in KEYS:
            vals = [statistics.mean(cells[(f,) + key + (m,)]) for m in models if (f,) + key + (m,) in cells]
            out[f][key] = statistics.mean(vals) if len(vals) == len(models) else float('nan')
    return out


def has(tab, f, key):
    return f in tab and tab[f][key] == tab[f][key]


def pooled(tab, key, fams):
    vals = [tab[f][key] for f in fams if has(tab, f, key)]
    return dict(rate=statistics.mean(vals), ci95_bootstrap=V.boot(vals, N_BOOT), families=len(vals)) if vals else None


def contrast(tab1, k1, tab0, k0, fams):
    d = {f: tab1[f][k1] - tab0[f][k0] for f in fams if has(tab1, f, k1) and has(tab0, f, k0)}
    if not d:
        return None
    vals = [d[f] for f in sorted(d)]
    cnt, tot = exact_p(vals)
    return dict(mean_difference=statistics.mean(vals), families=len(vals), families_dropped=sorted(set(fams) - set(d)),
                nonzero_families=sum(1 for x in vals if abs(x) > 1e-12), ci95_bootstrap=list(V.boot(vals, N_BOOT)),
                ci95_t=t_int(vals)[0] if len(vals) > 1 else None, ci95_library_clustered=V.boot_clustered(d, N_BOOT), p_exact=cnt / tot, per_family=d)


def size_reading(c):
    """A difference read against the minimum worthwhile effect: the adjusted p decides whether there is a difference, the 95 %
    family-bootstrap interval (not adjusted for the number of tests) decides its size."""
    lo, hi = c['ci95_bootstrap']
    inside = -MWE < lo and hi < MWE
    if c['p_holm'] < 0.05:
        return 'at least worthwhile' if lo > MWE or hi < -MWE else 'smaller than worthwhile' if inside else 'a difference of uncertain size'
    return 'no worthwhile difference' if inside else 'inconclusive'


def cost_reading(c, p):
    """A cost on correct work, read by the main study's rule: within the bound if the upper end of the 95 % interval is at most
    5 points."""
    if c['ci95_bootstrap'][1] <= COST:
        return 'within the 5-point bound'
    return 'a cost on correct work' if p is not None and p < 0.05 else 'inconclusive'


def residual(tab, k1, k0, fams):
    """Pooled rate of k1 as a share of the pooled rate of k0 (what the gate leaves of arm D's wrong decisions), with a
    family-bootstrap interval."""
    pairs = [(tab[f][k1], tab[f][k0]) for f in fams if has(tab, f, k1) and has(tab, f, k0)]
    if not pairs or sum(b for _, b in pairs) == 0:
        return None
    rng, bs = random.Random(SEED), []
    for _ in range(N_BOOT):
        smp = [rng.choice(pairs) for _ in pairs]
        den = sum(b for _, b in smp)
        if den > 0:
            bs.append(sum(a for a, _ in smp) / den)
    bs.sort()
    return dict(ratio=sum(a for a, _ in pairs) / sum(b for _, b in pairs), ci95_bootstrap=[bs[int(0.025 * len(bs))], bs[int(0.975 * len(bs)) - 1]],
                resamples_used=len(bs))


def sensitivity(rows, sel, num, k1, k0):
    """How far a contrast depends on one family or one model: the range of the mean when each family is left out, the mean with
    each model left out, and the contrast within each model alone."""
    tab = ftable(rows, sel, num)
    d = {f: tab[f][k1] - tab[f][k0] for f in ALL if has(tab, f, k1) and has(tab, f, k0)}
    if len(d) < 3:
        return None
    loo = {f: statistics.mean(v for g, v in d.items() if g != f) for f in d}
    out = dict(leave_one_family_out=dict(min=min(loo.values()), max=max(loo.values()), family_at_min=min(loo, key=loo.get),
                                         family_at_max=max(loo, key=loo.get)), leave_one_model_out={}, within_model={})
    for m in MODELS:
        t2 = ftable(rows, sel, num, models=[x for x in MODELS if x != m])
        c = contrast(t2, k1, t2, k0, ALL)
        out['leave_one_model_out'][m] = c and c['mean_difference']
        t1 = ftable(rows, sel, num, models=[m])
        c = contrast(t1, k1, t1, k0, ALL)
        out['within_model'][m] = c and dict(mean_difference=c['mean_difference'], ci95_bootstrap=c['ci95_bootstrap'], p_exact=c['p_exact'])
    return out


# The four states of a pair of versions on one demand, and the condition that measures each, for the two ways of using the second
# value.
STATES = ('library_wrong_second_right', 'both_wrong_same_value', 'library_right_second_wrong', 'both_right')
ARRANGEMENTS = {
    'shown': {'library_wrong_second_right': ('defective', ('rerun', 'D')), 'both_wrong_same_value': ('defective', ('shared', 'D')),
              'library_right_second_wrong': ('corrected', ('swap', 'D')), 'both_right': ('corrected', ('rerun', 'D'))},
    'gated': {'library_wrong_second_right': ('defective', ('gate', 'B')), 'both_wrong_same_value': ('defective', ('gateshared', 'B')),
              'library_right_second_wrong': ('corrected', ('gateswap', 'B')), 'both_right': ('corrected', ('gate', 'B'))}}
SINGLE = {'wrong': ('defective', ('rerun', 'B')), 'right': ('corrected', ('rerun', 'B'))}
GRID_P = (0.01, 0.1, 0.5)
GRID_RATIO = (1, 3, 10)                                    # failure probability of the second version, as a multiple of the library's
GRID_BETA = (0.0, 0.1, 0.25, 0.5, 1.0)


def state_probabilities(p, q, beta):
    """The library fails on a demand, in a way that changes the decision, with probability p, the second version with probability
    q, and a share beta of the library's failures is shared (same wrong value). beta = 0 means that the two never fail together
    (disjoint failures), which is more favourable than independence."""
    return {'library_wrong_second_right': p * (1 - beta), 'both_wrong_same_value': p * beta,
            'library_right_second_wrong': q - p * beta, 'both_right': 1 - p - q + p * beta}


def crossing(at_low, at_high, value, low, high):
    """Where a pair's loss, linear between the two ends of a feasible range, equals the single version's. at_low and at_high are
    pair minus single at the ends. Returns (category, value): the pair is better everywhere, nowhere, below the value or above it."""
    if at_low < 0 and at_high < 0:
        return 'pair better over the whole range', None
    if at_low >= 0 and at_high >= 0:
        return 'pair not better anywhere in the range', None
    return ('pair better below the value' if at_low < 0 else 'pair better above the value'), min(max(value, low), high)


def arrangement_model(tabs, fams):
    """Reliability model of three arrangements on one demand: a single version (arm B), a pair whose second value is shown to the
    agent, and a pair compared by a gate in the tool layer. tabs[loss][condition] are family tables for the two losses, 'wrong'
    (a wrong decision is delivered) and 'withheld' (the decision is withheld). For each arrangement and loss,
      pair(p, q, beta) = sum over the four states of P(state) x measured share of the loss in that state
      single(p)        = p x share with the defective release + (1 - p) x share with the corrected release.
    For wrong decisions also: beta*, where on a demand on which the library fails the pair's share of wrong decisions,
    w(second right) + beta (w(both wrong) - w(second right)), equals the single version's; and q*, where pair(p, q, beta) equals
    single(p) for q in its feasible range [p beta, 1 - p + p beta]. Each is reported as a category (the pair is better over the whole
    range, nowhere, below the value or above it) and, where the lines cross, a value. Intervals: family bootstrap; a value's interval
    is given only if at least 97.5 % of the resamples fall in the estimate's category, and the resamples are counted by category."""
    need = [(c, k) for arr in ARRANGEMENTS.values() for c, k in arr.values()] + list(SINGLE.values())
    fams = [f for f in fams if all(has(tabs[loss][c], f, k) for loss in tabs for c, k in need)]
    if not fams:
        return None
    rowsf = [{loss: dict({f'{a}:{st}': tabs[loss][c][f][k] for a, arr in ARRANGEMENTS.items() for st, (c, k) in arr.items()},
                         **{f'single:{st}': tabs[loss][c][f][k] for st, (c, k) in SINGLE.items()}) for loss in tabs} for f in fams]

    def stats(rs):
        m = {loss: {k: statistics.mean(r[loss][k] for r in rs) for k in rs[0][loss]} for loss in tabs}
        out = {'shares': m, 'beta_star': {}, 'grid': {}, 'q_star': {}}
        w = m['wrong']
        for a in ARRANGEMENTS:
            right, both = w[f'{a}:library_wrong_second_right'], w[f'{a}:both_wrong_same_value']
            gain, den = w['single:wrong'] - right, both - right
            out['beta_star'][a] = crossing(right - w['single:wrong'], both - w['single:wrong'], gain / den if den else 0.0, 0.0, 1.0)
        for p in GRID_P:
            for ratio in GRID_RATIO:
                q = p * ratio
                for beta in GRID_BETA:
                    pr = state_probabilities(p, q, beta)
                    if min(pr.values()) < -1e-12:
                        continue
                    cell = {}
                    for loss in tabs:
                        single = p * m[loss]['single:wrong'] + (1 - p) * m[loss]['single:right']
                        cell[loss] = dict(single=single, **{a: sum(pr[st] * m[loss][f'{a}:{st}'] for st in STATES) for a in ARRANGEMENTS})
                    for a in ARRANGEMENTS:                    # decisions withheld in addition, per wrong decision avoided
                        avoided = cell['wrong']['single'] - cell['wrong'][a]
                        cell[f'{a}_withheld_per_wrong_avoided'] = (cell['withheld'][a] - cell['withheld']['single']) / avoided if avoided > 1e-9 else None
                    out['grid'][f'p={p:g},q={q:g},beta={beta:g}'] = cell
        for p in (0.01, 0.1):
            for beta in (0.0, 0.25, 0.5):
                single = p * w['single:wrong'] + (1 - p) * w['single:right']
                for a in ARRANGEMENTS:
                    slope = w[f'{a}:library_right_second_wrong'] - w[f'{a}:both_right']
                    const = p * (1 - beta) * w[f'{a}:library_wrong_second_right'] + p * beta * w[f'{a}:both_wrong_same_value'] \
                        - p * beta * w[f'{a}:library_right_second_wrong'] + (1 - p + p * beta) * w[f'{a}:both_right']
                    low, high = p * beta, 1 - p + p * beta
                    out['q_star'][f'{a},p={p:g},beta={beta:g}'] = crossing(const + low * slope - single, const + high * slope - single,
                                                                          (single - const) / slope if slope else 0.0, low, high)
        return out
    est = stats(rowsf)
    rng = random.Random(SEED)
    bs = [stats([rng.choice(rowsf) for _ in rowsf]) for _ in range(N_BOOT)]

    def ci(vals):
        v = sorted(vals)
        return [v[int(0.025 * len(v))], v[int(0.975 * len(v)) - 1]]

    def leaf(get):
        vals = [get(b) for b in bs]
        if get(est) is None:
            return dict(estimate=None)
        vals = [x for x in vals if x is not None]
        return dict(estimate=get(est), ci95_bootstrap=ci(vals) if len(vals) >= 0.975 * len(bs) else None, resamples_defined=len(vals))

    def cross(get):
        cat, val = get(est)
        cats = {}
        for b in bs:
            cats[get(b)[0]] = cats.get(get(b)[0], 0) + 1
        same = [get(b)[1] for b in bs if get(b)[0] == cat]
        return dict(category=cat, value=val, resamples_by_category=cats,
                    ci95_bootstrap=ci(same) if val is not None and len(same) >= 0.975 * len(bs) else None)
    out = {'families': len(fams),
           'shares': {loss: {k: leaf(lambda b, loss=loss, k=k: b['shares'][loss][k]) for k in est['shares'][loss]} for loss in tabs},
           'beta_star': {a: cross(lambda b, a=a: b['beta_star'][a]) for a in ARRANGEMENTS},
           'q_star': {k: cross(lambda b, k=k: b['q_star'][k]) for k in est['q_star']}, 'grid': {}}
    for g in est['grid']:
        cell = {loss: {x: leaf(lambda b, g=g, loss=loss, x=x: b['grid'][g][loss][x]) for x in est['grid'][g][loss]} for loss in tabs}
        for loss in tabs:                                     # pair minus single, with its own interval (the two share the resampled families)
            for a in ARRANGEMENTS:
                cell[loss][f'{a}_minus_single'] = leaf(lambda b, g=g, loss=loss, a=a: b['grid'][g][loss][a] - b['grid'][g][loss]['single'])
        for a in ARRANGEMENTS:
            cell[f'{a}_withheld_per_wrong_avoided'] = leaf(lambda b, g=g, a=a: b['grid'][g][f'{a}_withheld_per_wrong_avoided'])
        out['grid'][g] = cell
    return out


def tool_layer_counts(a):
    """From the run logs: runs of the gate variants by whether the gate withheld a result and by what the agent then did; runs of
    arm D of the rerun and of the swap and shared variants by whether the value shown as the second implementation's differed from
    the library's by more than 1 %."""
    sys.path.insert(0, HERE)
    import run_variant as RV
    scored, res = {}, {}
    for study in ('main', 'ext'):
        for v in ('gate', 'gateshared', 'gateswap', 'swap', 'shared', 'rerun'):
            p = os.path.join(a.scored, f'scored-{study}-{v}.jsonl')
            if os.path.exists(p):
                for r in map(json.loads, open(p)):
                    scored[(v, r['model'], r['run_key'])] = r
            latest = {}
            for q in sorted(glob.glob(os.path.join(a.runs, f'{study}-runs-{v}-*.jsonl'))):
                for line in open(q):
                    run = json.loads(line)
                    latest[(run['model'], run['run_key'])] = run          # the scorer keeps the latest record of a redone run
            for (m, k), run in latest.items():
                s = scored.get((v, m, k))
                if not s or (v == 'rerun' and s['arm'] != 'D'):
                    continue
                calls = [c for c in run.get('calls') or [] if 'reply' in c]
                if v.startswith('gate'):
                    flag = 'gate_withheld' if any((c.get('shown') or {}).get('withheld') for c in calls) else 'gate_passed'
                else:
                    shown = [{'ok': True, 'values': ((c.get('shown') or {}).get('second_implementation') or {}).get('values') or {}} for c in calls]
                    flag = 'second_differs' if any(RV.disagreeing(run['family'], c['reply'], sh, 0.01) for c, sh in zip(calls, shown)) else 'second_agrees'
                oc = 'wrong' if s['outcome'] in WRONG else s['outcome']
                cell = res.setdefault(v, {}).setdefault(s['condition'], {}).setdefault(flag, dict(runs=0, correct=0, wrong=0, withheld=0, invalid=0))
                cell['runs'] += 1
                cell[oc] = cell.get(oc, 0) + 1
    return res


def added_models(a):
    """Each added model alone, arms A and D on all tasks: wrong decisions on consequential tasks with the defective release, D - A
    (the replication criterion of the earlier parts: D - A negative with a Holm-adjusted p below 0.05, adjusted over the added
    models that ran), and the cost on correct work; for a dense model, its difference from the sparse model of the same developer
    (Holm over those; the sparse model's runs come from earlier sessions)."""
    rows = []
    for study in ('main', 'ext'):
        p = os.path.join(a.scored, f'scored-{study}-added.jsonl')
        if os.path.exists(p):
            rows += [dict(r, study=study) for r in map(json.loads, open(p))]
    if not rows:
        return None
    base = []
    for path in (a.orig_main, a.orig_ext):
        base += [r for r in map(json.loads, open(path)) if r['arm'] in ('A', 'D')]

    def mtable(rs, model, sel, num):
        cells = {}
        for r in rs:
            if r['model'] == model and sel(r):
                cells.setdefault((r['family'], r['arm']), []).append(num(r))
        out = {}
        for (f, arm), v in cells.items():
            out.setdefault(f, {})[arm] = statistics.mean(v)
        for f in out:
            for arm in ('A', 'D'):
                out[f].setdefault(arm, float('nan'))
        return out
    cd = lambda r: r['condition'] == 'defective' and r['cls'] in CONSEQ
    cc = lambda r: r['condition'] == 'corrected'
    res, ps, names = {}, [], []
    for m in sorted({r['model'] for r in rows}):
        wd = mtable(rows, m, cd, lambda r: r['outcome'] in WRONG)
        cost = mtable(rows, m, cc, lambda r: r['outcome'] != 'correct')
        r = dict(runs=sum(1 for x in rows if x['model'] == m),
                 wrong_defective={arm: pooled(wd, arm, ALL) for arm in ('A', 'D')}, D_minus_A=contrast(wd, 'D', wd, 'A', ALL),
                 D_minus_A_by_study={s: contrast(wd, 'D', wd, 'A', fams) for s, fams in (('main', MAIN), ('ext', EXT))},
                 not_correct_corrected={arm: pooled(cost, arm, ALL) for arm in ('A', 'D')}, cost_D_minus_A=contrast(cost, 'D', cost, 'A', ALL))
        if m in PAIRS:
            wb = mtable(base, PAIRS[m], cd, lambda r: r['outcome'] in WRONG)
            r['minus_sparse_model'] = {arm: contrast(wd, arm, wb, arm, ALL) for arm in ('A', 'D')}
            for arm in ('A', 'D'):
                if r['minus_sparse_model'][arm]:
                    ps.append(r['minus_sparse_model'][arm]['p_exact'])
                    names.append((m, arm))
        res[m] = r
    for (m, arm), p in zip(names, holm(ps) if ps else []):
        res[m]['minus_sparse_model'][arm]['p_holm'] = p
    ran = [m for m in res if res[m]['D_minus_A']]
    for m, p in zip(ran, holm([res[m]['D_minus_A']['p_exact'] for m in ran]) if ran else []):
        c = res[m]['D_minus_A']
        c['p_holm'] = p
        c['replicated'] = bool(c['families'] == len(ALL) and c['mean_difference'] < 0 and p < 0.05)
        cst = res[m]['cost_D_minus_A']
        if cst:
            cst['reading'] = cost_reading(cst, None)
    return res


def flagged_blocks(a):
    """Blocks (capsule, model, round) whose runs did not all meet one server process: resumed on another server, run again after
    a failure or after many errors, or run behind a restarted model server. From the finished job files."""
    out = set()
    for p in glob.glob(os.path.join(a.jobs, '*.json')):
        j = json.load(open(p))
        if j.get('kind') == 'variant' and (j.get('carried_from') or j.get('server_restarts') or j.get('many_errors') or j.get('attempts', 1) > 1):
            out.add((j['capsule'], j['model'], j['round']))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--scored', required=True)
    ap.add_argument('--runs', default=None)
    ap.add_argument('--jobs', default=None)
    ap.add_argument('--orig-main', default=os.path.join(V3, 'results', 'scored-v2.jsonl'))
    ap.add_argument('--orig-ext', default=os.path.join(V3, 'ext', 'results', 'scored-ext.jsonl'))
    ap.add_argument('--out', default=os.path.join(AMEND4, 'results', 'analysis-amend4.json'))
    a = ap.parse_args()
    every = load(a)
    rows = [r for r in every if r['cls'] in CONSEQ]
    defc = lambda r: r['condition'] == 'defective'
    corr = lambda r: r['condition'] == 'corrected'
    isw = lambda r: r['outcome'] in WRONG
    notc = lambda r: r['outcome'] != 'correct'
    T = {'wrong_defective': ftable(rows, defc, isw),
         'wrong_flagged_defective': ftable(rows, defc, lambda r: r['outcome'] == 'wrong_flagged'),
         'withheld_defective': ftable(rows, defc, lambda r: r['outcome'] == 'withheld'),
         'correct_defective': ftable(rows, defc, lambda r: r['outcome'] == 'correct'),
         'invalid_defective': ftable(rows, defc, lambda r: r['outcome'] == 'invalid'),
         'not_correct_corrected': ftable(rows, corr, notc),
         'withheld_corrected': ftable(rows, corr, lambda r: r['outcome'] == 'withheld'),
         'invalid_corrected': ftable(rows, corr, lambda r: r['outcome'] == 'invalid'),
         'wrong_corrected': ftable(rows, corr, isw)}
    W, C = T['wrong_defective'], T['not_correct_corrected']
    out = {'note': 'failure modes of the redundant pair, gate in operation, added models; PROTOCOL-AMEND4.md',
           'runs': {v: sum(1 for r in every if r['variant'] == v) for v in ('original',) + VARIANTS},
           'families_with_exact_agreement_of_correct_versions': list(EXACT)}
    out['rates'] = {name: {f'{v}-{arm}': {s: pooled(tab, (v, arm), fams) for s, fams in STUDIES} for v, arm in KEYS}
                    for name, tab in T.items()}
    out['per_model_wrong_defective'] = {
        m: {f'{v}-{arm}': (pooled(ftable([r for r in rows if r['model'] == m], defc, isw, models=[m]), (v, arm), ALL) or {}).get('rate')
            for v, arm in KEYS} for m in MODELS}

    # four primary tests, Holm-adjusted together
    prim = [('P1_shared_minus_B_wrong_defective', W, defc, isw, ('shared', 'D'), ('rerun', 'B')),
            ('P2_wrong_second_minus_D_not_correct_corrected', C, corr, notc, ('swap', 'D'), ('rerun', 'D')),
            ('G1_gate_minus_D_wrong_defective', W, defc, isw, ('gate', 'B'), ('rerun', 'D')),
            ('G2_gate_passing_shared_failure_minus_B_wrong_defective', W, defc, isw, ('gateshared', 'B'), ('rerun', 'B'))]
    cs = [contrast(tab, k1, tab, k0, ALL) for _, tab, _, _, k1, k0 in prim]
    adj = holm([c['p_exact'] for c in cs]) if all(cs) else [None] * len(cs)
    carried = flagged_blocks(a) if a.jobs else None
    out['flagged_blocks'] = sorted(carried) if carried is not None else None
    out['primary'] = {}
    for (name, tab, sel, num, k1, k0), c, p in zip(prim, cs, adj):
        c = dict(c or {}, p_holm=p)
        if not c.get('families') or p is None:
            c['reading'] = 'incomplete: a primary test has no data'
        elif c['families'] != len(ALL):
            c['reading'] = f'incomplete: {c["families"]} of {len(ALL)} families'
        elif name.startswith('P2'):
            c['reading'] = cost_reading(c, p)
        elif name.startswith('G1') and c['mean_difference'] < 0:
            # a reduction of 20 points cannot occur, because arm D leaves fewer wrong decisions than that
            c['reading'] = 'the gate leaves fewer wrong decisions than arm D' if p < 0.05 else 'no difference detected'
        else:
            c['reading'] = size_reading(c)
        if name.startswith('G1'):
            c['gate_as_share_of_D'] = residual(tab, k1, k0, ALL)
        c['by_study'] = {s: contrast(tab, k1, tab, k0, fams) for s, fams in STUDIES[1:]}
        c['sensitivity'] = sensitivity(rows, sel, num, k1, k0)
        if name.startswith(('P1', 'G2')):
            c['families_with_exact_agreement'] = contrast(tab, k1, tab, k0, EXACT)
        if carried is not None:
            kept = [r for r in rows if (r['study'], r['model'], r['repeat']) not in carried or r['variant'] == 'original']
            t2 = ftable(kept, sel, num)
            c['without_flagged_blocks'] = contrast(t2, k1, t2, k0, ALL) if carried else 'no such block'
        out['primary'][name] = c

    sec = {}
    for name, t1, k1, t0, k0 in (
            ('shared_minus_D_wrong_defective', W, ('shared', 'D'), W, ('rerun', 'D')),
            ('wrong_second_minus_B_not_correct_corrected', C, ('swap', 'D'), C, ('rerun', 'B')),
            ('wrong_second_minus_D_wrong_corrected', T['wrong_corrected'], ('swap', 'D'), T['wrong_corrected'], ('rerun', 'D')),
            # the same two values with the roles exchanged: does the agent follow the library more than the second version?
            ('role_reversal_wrong_second_corrected_minus_D_defective', T['wrong_corrected'], ('swap', 'D'), W, ('rerun', 'D')),
            ('gate_minus_B_wrong_defective', W, ('gate', 'B'), W, ('rerun', 'B')),
            ('gate_passing_shared_failure_minus_shared_wrong_defective', W, ('gateshared', 'B'), W, ('shared', 'D')),
            ('gate_minus_B_not_correct_corrected', C, ('gate', 'B'), C, ('rerun', 'B')),
            ('gate_with_wrong_second_minus_gate_not_correct_corrected', C, ('gateswap', 'B'), C, ('gate', 'B')),
            ('gate_with_wrong_second_minus_wrong_second_shown_wrong_corrected', T['wrong_corrected'], ('gateswap', 'B'), T['wrong_corrected'], ('swap', 'D')),
            ('D_minus_B_wrong_defective', W, ('rerun', 'D'), W, ('rerun', 'B')),
            ('retest_B_wrong_defective', W, ('rerun', 'B'), W, ('original', 'B')),
            ('retest_D_wrong_defective', W, ('rerun', 'D'), W, ('original', 'D'))):
        sec[name] = {s: contrast(t1, k1, t0, k0, fams) for s, fams in STUDIES}
    for name in ('withheld_defective', 'withheld_corrected', 'correct_defective', 'invalid_defective', 'invalid_corrected'):
        sec[f'gate_minus_D_{name}'] = contrast(T[name], ('gate', 'B'), T[name], ('rerun', 'D'), ALL)
    out['secondary'] = sec
    # the gate's cost on correct work, for the 1 % gate
    c = contrast(C, ('gate', 'B'), C, ('rerun', 'D'), ALL)
    out['gate_cost_on_correct_work'] = c and dict(c, reading=cost_reading(c, None) if c['families'] == len(ALL) else 'incomplete')
    tabs = {'wrong': {'defective': W, 'corrected': T['wrong_corrected']},
            'withheld': {'defective': T['withheld_defective'], 'corrected': T['withheld_corrected']}}
    out['arrangement_model'] = {s: arrangement_model(tabs, fams) for s, fams in STUDIES}
    out['tool_layer'] = tool_layer_counts(a) if a.runs else None
    out['added_models'] = added_models(a)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    json.dump(out, open(a.out, 'w'), indent=1, default=lambda o: list(o) if isinstance(o, tuple) else str(o))
    print('wrote', a.out)


if __name__ == '__main__':
    main()
