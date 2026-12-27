"""Step S5: agent-free evaluation of the two controls (the identity guard and the second-implementation cross-check).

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
    reqs = []
    for _ in range(n):
        if fid == 'F01':
            reqs.append(('methane_virial_properties', {'T': r.uniform(250, 400), 'P': lu(r, 1e5, 6e6), 'outputs': ['H', 'S', 'G', 'U', 'V', 'Z', 'phi', 'fugacity', 'H_dep', 'S_dep', 'G_dep']}))
        elif fid == 'F02':
            while True:
                f = {'C': r.uniform(0.55, 0.80), 'H': r.uniform(0.03, 0.06), 'O': r.uniform(0.0, 0.10), 'S': r.uniform(0.0, 0.03), 'N': r.uniform(0.005, 0.02)}
                ash = 1 - sum(f.values())
                if ash >= 0:
                    break
            reqs.append(('heating_value_modified_dulong', dict(f, Ash=ash)))
        elif fid == 'F03':
            reqs.append(('diffuser_loss_coefficient', {'Di1': 0.05, 'Di2': r.uniform(0.06, 0.15), 'angle': r.uniform(5, 60), 'method': 'Hooper', 'Re': lu(r, 300, 2e5)}))
        elif fid == 'F04':
            D = r.uniform(0.05, 0.3)
            mt = r.choice(['cone meter', 'wedge meter'])
            d2 = D * (r.uniform(0.4, 0.85) if mt == 'cone meter' else r.uniform(0.2, 0.5))
            if r.random() < 0.5:
                p1 = r.uniform(2e5, 1e6)
                reqs.append(('dp_meter_mass_flow', {'meter_type': mt, 'D': D, 'D2': d2, 'P1': p1, 'P2': p1 - r.uniform(1e3, 0.1 * p1), 'rho': p1 / (287.05 * 293.15), 'mu': 1.81e-5, 'k': 1.4}))
            else:
                p1 = r.uniform(2e5, 6e5)
                reqs.append(('dp_meter_mass_flow', {'meter_type': mt, 'D': D, 'D2': d2, 'P1': p1, 'P2': p1 - r.uniform(5e3, 5e4), 'rho': 1000.0, 'mu': 1e-3, 'epsilon_specified': 1.0}))
        elif fid == 'F11':
            # half over the whole domain, half in the documented hot, dry region near the boiling temperature at each pressure
            P = r.choice([101325.0, 3e5, 1e6])
            tsat = {101325.0: 100.0, 3e5: 133.5, 1e6: 179.9}[P]
            t = r.uniform(20, 200) if r.random() < 0.5 else r.uniform(tsat - 5, tsat + 45)
            reqs.append(('humid_air_property', {'output': 'Twb', 'name1': 'T', 'value1': t + 273.15, 'name2': 'R', 'value2': r.uniform(0.01, 0.5 if t > 90 else 0.9),
                                                'name3': 'P', 'value3': P}))
        elif fid == 'F17':
            sp = r.sample(['N2', 'O2', 'CO2', 'Ar'], r.choice([2, 3]))
            reqs.append(('ideal_gas_mixture_properties', {'composition': {s: r.uniform(0.2, 5.0) for s in sp}, 'T': r.uniform(300, 1000), 'outputs': ['cp', 'cv', 'gam']}))
        elif fid == 'F23':
            reqs.append(('steam_table', {'function': r.choice(['rho_ph', 'v_ph']), 'arg1': lu(r, 1, 150), 'arg2': r.uniform(100, 3500)}))
        elif fid == 'F24':
            if r.random() < 0.7:
                reqs.append(('steam_table_us', {'function': 'h_px', 'arg1': lu(r, 5, 1500), 'arg2': r.uniform(0, 1)}))
            else:
                reqs.append(('steam_table_us', {'function': 'h_tx', 'arg1': r.uniform(100, 600), 'arg2': r.uniform(0, 1)}))
        elif fid == 'F25':
            t = r.uniform(20, 110)
            reqs.append(('wet_bulb_temperature', {'pressure': 1013.25, 'pressure_unit': 'hPa', 'temperature': t, 'dewpoint': t - r.uniform(2, 40), 'temperature_unit': 'degF'}))
        elif fid == 'F30':
            x = r.uniform(0.1, 0.55)
            reqs.append(('secondary_coolant_property', {'output': r.choice(['V', 'D', 'C', 'L', 'PRANDTL']), 'fluid': r.choice(['MPG2', 'MPG2', 'MEG2']),
                                                        'mass_fraction': x, 'T': r.uniform(273.15 - 25 * x, 340.0), 'P': 2.0e5}))
        elif fid == 'F35':
            from_u, to_u = r.sample(['gallon', 'quart', 'pint', 'fluid_ounce', 'litre', 'millilitre', 'cubic_meter', 'cubic_foot'], 2)
            reqs.append(('convert_volume', {'value': lu(r, 1, 1e5), 'from_unit': from_u, 'to_unit': to_u}))
    if fid == 'F16':
        recs = ['MAST-A 2026-03-14 14:00', 'MAST-B 2026-03-15 09:10', 'MAST-C 2026-03-16 02:40']
        reqs = [(tname, {'record': rec}) for rec in recs for tname in ('turbulence_kinetic_energy', 'wind_record_statistics')]
    return reqs


def rel(a, b):
    return abs(a - b) / max(abs(a), abs(b), 1e-12)


def to_abs(fid, k, v):
    """Temperatures are compared on an absolute scale (kelvin), as relative differences of Fahrenheit or Celsius values are meaningless."""
    if v is None:
        return None
    if fid == 'F25':
        return (v - 32) / 1.8 + 273.15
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
