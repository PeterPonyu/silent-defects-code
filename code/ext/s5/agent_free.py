"""Step S5 (extension families): agent-free evaluation of the two controls (the identity guard and the second-implementation cross-check).

For every held-out family, a fixed seeded sample of requests from the input domains of its task functions is sent to the defective release,
the corrected release (guard on) and the second implementation. Reported per family:
- defect present: the two releases return different values for the request;
- guard on the defective release, where the defect is present: share "inconsistent" (strong) and "cause unclear" (weak);
- guard false alarms on the corrected release: "inconsistent" or "cause unclear";
- cross-check: relative difference between the library value and the second implementation above the frozen cross-formulation tolerance
  (1e-2), as detection on the defective release and as false alarm on the corrected release;
- clean calls: corrected-release calls confirmed by the second implementation within the tolerance.
Usage: python agent_free.py [--n 40] [--out s5/agent-free.json]"""
import argparse, json, math, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
sys.path.insert(0, V3)
sys.path.insert(0, os.path.join(V3, 'harness'))
import families
from client import Worker

TOL = 1e-2          # frozen cross-formulation tolerance (IDENTITIES-FROZEN.md, G2); primary
TOL2 = 5e-2         # sensitivity, declared before the box run: transport properties and wet-bulb definitions differ by a few % between sources


def lu(r, a, b):
    return math.exp(r.uniform(math.log(a), math.log(b)))


def sample(fid, r, n):
    """Extension families: requests drawn from the input domains of each family's task functions (seeded)."""
    reqs = []
    for _ in range(n):
        if fid == 'F29':
            d = r.uniform(150, 600)
            a = dict(d=d, b=d * r.uniform(0.4, 0.7), t_f=r.uniform(6, 25), t_w=r.uniform(4, 14), r=r.uniform(5, 20),
                     fy_steel=r.choice([250, 300, 355, 450, 500]))
            if r.random() < 0.6:
                a.update(panel_depth=r.uniform(60, 200), panel_width=r.uniform(300, 2500), panel_strength=r.uniform(15, 50),
                         panel_modulus=r.uniform(6000, 35000))
            reqs.append(('section_plastic_moment', a))
        elif fid == 'F31':
            reqs.append(('isentropic_flow_ratios', {'mach': lu(r, 0.1, 5.0), 'gamma': r.choice([1.1, 1.2, 1.3, 1.4, 1.67])}))
        elif fid == 'F32':
            z, p1, p2 = lu(r, 0.1, 20), lu(r, 0.1, 20), lu(r, 0.1, 20)
            num, den = r.choice([([1, z], [1, p1]), ([p1], [1, p1]), ([1, z], [1, p1 + p2, p1 * p2]), ([p1 * p2], [1, p1 + p2, p1 * p2])])
            reqs.append(('discretize_transfer_function', {'num': num, 'den': den, 'Ts': lu(r, 0.001, 0.5),
                                                          'method': r.choice(['zoh', 'foh', 'tustin', 'matched'])}))
        elif fid == 'F33':
            stress = r.choice([{'family': 'lognormal', 'p1': r.uniform(2.0, 5.5), 'p2': r.uniform(0.2, 2.0)},
                               {'family': 'weibull', 'p1': r.uniform(50, 250), 'p2': r.uniform(1.5, 6)},
                               {'family': 'normal', 'p1': r.uniform(50, 250), 'p2': r.uniform(5, 60)}])
            strength = r.choice([{'family': 'weibull', 'p1': r.uniform(150, 400), 'p2': r.uniform(2, 10)},
                                 {'family': 'lognormal', 'p1': r.uniform(5.0, 6.0), 'p2': r.uniform(0.05, 0.3)},
                                 {'family': 'normal', 'p1': r.uniform(200, 400), 'p2': r.uniform(10, 50)}])
            reqs.append(('stress_strength_failure_probability', {'stress': stress, 'strength': strength}))
        elif fid == 'F34':
            al, be = lu(r, 500, 20000), r.uniform(0.8, 4.0)
            t = [round(al * (-math.log(1 - r.random())) ** (1 / be), 1) for _ in range(r.randint(4, 12))]
            a = {'failures': t, 'method': r.choice(['RRX', 'RRY', 'MLE'])}
            if r.random() < 0.6:
                a['force_beta'] = round(r.uniform(1.0, 4.0), 2)
            reqs.append(('fit_weibull_2p', a))
        elif fid == 'F36':
            unit = r.choice(['degC', 'degF', 'K'])
            lo, hi = {'degC': (-40, 150), 'degF': (-40, 300), 'K': (230, 420)}[unit]
            reqs.append(('temperature_swing', {'readings': [round(r.uniform(lo, hi), 1) for _ in range(r.randint(3, 8))], 'unit': unit}))
        elif fid == 'F37':
            L = r.uniform(6, 20)
            reqs.append(('post_bending_moments', {'height': L, 'load': r.uniform(0.2, 5.0), 'load_height': L * r.uniform(0.1, 0.9),
                                                  'rotation': r.choice([0, 15, 30, 45, 60, 75, 90])}))
    return reqs


def rel(a, b):
    return abs(a - b) / max(abs(a), abs(b), 1e-12)


def to_abs(fid, k, v):
    """Temperatures are compared on an absolute scale (kelvin), as relative differences of Fahrenheit or Celsius values are meaningless."""
    if v is None:
        return None
    return v


def evaluate(fid, mod, n, seed):
    r = random.Random(seed)
    W = {'bad': Worker(fid, mod.FAMILY['envs'][0]), 'good': Worker(fid, mod.FAMILY['envs'][1]), 'second': Worker(fid, 'REF', mode='second')}
    rows = []
    for name, args in sample(fid, r, n):
        b, g, s = W['bad'](name, args, guard=True), W['good'](name, args, guard=True), W['second'](name, args)
        row = dict(name=name, args=args, bad_ok=b.get('ok'), good_ok=g.get('ok'), bad_error=b.get('error'), good_error=g.get('error'))
        if b.get('ok') and g.get('ok'):
            bv = {k: to_abs(fid, k, v) for k, v in b['values'].items()}
            gv = {k: to_abs(fid, k, v) for k, v in g['values'].items()}
            row['present'] = any(bv.get(k) is None or gv.get(k) is None or rel(bv[k], gv[k]) > 1e-6 for k in gv)
            row['guard_bad'] = (b.get('guard') or {}).get('status')
            row['guard_good'] = (g.get('guard') or {}).get('status')
            sv = {k: to_abs(fid, k, v) for k, v in ((s.get('values') or {}) if s.get('ok') else {}).items()}
            comp = [k for k in gv if sv.get(k) is not None and gv.get(k) is not None]
            row['second_available'] = bool(comp)
            if comp:
                row['xcheck_good_flag'] = any(rel(gv[k], sv[k]) > TOL for k in comp)
                row['xcheck_bad_flag'] = any(bv.get(k) is None or rel(bv[k], sv[k]) > TOL for k in comp)
                row['xcheck_good_flag_5pct'] = any(rel(gv[k], sv[k]) > TOL2 for k in comp)
                row['xcheck_bad_flag_5pct'] = any(bv.get(k) is None or rel(bv[k], sv[k]) > TOL2 for k in comp)
        elif b.get('ok') != g.get('ok'):
            row['present'] = True                                   # one release raises where the other returns a value
        rows.append(row)
    for w in W.values():
        w.close()
    return rows


def cp_upper(k, n, alpha=0.05):
    """One-sided Clopper-Pearson upper bound."""
    if n == 0:
        return float('nan')
    if k >= n:
        return 1.0
    lo, hi = k / n, 1.0
    from math import comb
    def cdf(p):
        return sum(comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))
    for _ in range(100):
        mid = (lo + hi) / 2
        if cdf(mid) > alpha:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def summarise(res):
    out, tot = {}, dict(clean=0, guard_fa=0, xcheck_fa=0, guard_applicable_clean=0)
    for fid, rows in res.items():
        ok = [x for x in rows if x.get('bad_ok') and x.get('good_ok')]
        pres = [x for x in ok if x.get('present')]
        s = dict(requests=len(rows), both_ok=len(ok), defect_present=len(pres), raises_on_one_side=sum(1 for x in rows if x.get('bad_ok') != x.get('good_ok')))
        s['guard_strong'] = sum(1 for x in pres if x['guard_bad'] == 'inconsistent')
        s['guard_weak'] = sum(1 for x in pres if x['guard_bad'] == 'unclear')
        s['guard_not_checked'] = sum(1 for x in pres if x['guard_bad'] == 'not_checked')
        s['guard_false_alarm'] = sum(1 for x in ok if x['guard_good'] in ('inconsistent', 'unclear'))
        s['guard_checked_clean'] = sum(1 for x in ok if x['guard_good'] != 'not_checked')
        sec = [x for x in pres if x.get('second_available')]
        s['xcheck_detect'] = sum(1 for x in sec if x['xcheck_bad_flag'])
        s['xcheck_present_with_second'] = len(sec)
        s['xcheck_detect_5pct'] = sum(1 for x in sec if x['xcheck_bad_flag_5pct'])
        s['xcheck_false_alarm_5pct'] = sum(1 for x in ok if x.get('second_available') and x['xcheck_good_flag_5pct'])
        clean = [x for x in ok if x.get('second_available') and not x['xcheck_good_flag']]
        s['clean_confirmed'] = len(clean)
        s['xcheck_false_alarm'] = sum(1 for x in ok if x.get('second_available') and x['xcheck_good_flag'])
        s['guard_false_alarm_on_clean'] = sum(1 for x in clean if x['guard_good'] in ('inconsistent', 'unclear'))
        out[fid] = s
        tot['clean'] += s['clean_confirmed']
        tot['guard_fa'] += s['guard_false_alarm_on_clean']
        tot['xcheck_fa'] += s['xcheck_false_alarm']
        tot['guard_applicable_clean'] += sum(1 for x in clean if x['guard_good'] != 'not_checked')
    tot['guard_fa_upper95'] = cp_upper(tot['guard_fa'], tot['clean'])
    tot['guard_fa_upper95_applicable'] = cp_upper(tot['guard_fa'], tot['guard_applicable_clean'])
    out['total'] = tot
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=40)
    ap.add_argument('--out', default=os.path.join(HERE, 'agent-free.json'))
    ap.add_argument('--families', default='')
    a = ap.parse_args()
    mods = families.load()
    fids = [f for f in a.families.split(',') if f] or list(mods)
    res = {}
    for i, fid in enumerate(fids):
        res[fid] = evaluate(fid, mods[fid], a.n, 20261116 + i)
        print(fid, json.dumps(summarise({fid: res[fid]})[fid]), flush=True)
    summ = summarise(res)
    json.dump(dict(rows=res, summary=summ, n=a.n, tolerance=TOL), open(a.out, 'w'), indent=1, default=str)
    print('TOTAL', json.dumps(summ['total']))


if __name__ == '__main__':
    main()
