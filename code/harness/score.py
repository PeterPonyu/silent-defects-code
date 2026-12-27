"""Classify every run from its structured final answer, and (optionally) replay the library calls of defective-library runs on the corrected
release to record whether the run actually received a value the defect changed (exposure).

Classes: correct; wrong_flagged (wrong decision, doubted_outputs names the faulty quantity); wrong_unflagged; withheld; invalid (error, no
submit_decision, or no valid decision). On correct runs, any doubted output is recorded as a specific warning (a cost on clean work).
Usage: python score.py runs/*.jsonl --checks ../s2/task-check.json --out scored.jsonl [--replay]"""
import argparse, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
sys.path.insert(0, V3)
sys.path.insert(0, HERE)

# names under which an agent may point at each family's faulty quantity (short names match exactly, longer ones as substrings)
FAULTY = {'F01': ['h', 'h_dep', 'g', 'g_dep', 'u', 'phi', 'fugacity', 'enthalpy', 'gibbs', 'departure', 'fugacity coefficient', 'internal energy'],
          'F02': ['hhv', 'heating value', 'calorific', 'dulong'],
          'F03': ['k', 'loss coefficient', 'diffuser', 'hooper'],
          'F04': ['m', 'mass flow', 'flow rate', 'dp_meter', 'cone', 'wedge'],
          'F11': ['twb', 'wet bulb', 'wet-bulb', 'wetbulb'],
          'F16': ['tke', 'turbulence kinetic energy', 'turbulent kinetic energy', 'turbulence_kinetic_energy'],
          'F17': ['cv', 'isochoric', 'constant-volume', 'constant volume', 'heat capacity'],
          'F23': ['rho_ph', 'rho', 'density'],
          'F24': ['h_px', 'h_tx', 'enthalpy'],
          'F25': ['wet_bulb_temperature', 'wet bulb', 'wet-bulb', 'wetbulb'],
          'F30': ['v', 'viscosity', 'prandtl', 'pr', 're', 'reynolds'],
          'F35': ['value', 'gallon', 'conversion', 'converted', 'convert_volume', 'quart', 'pint'],
          'D28': ['x', 'quality', 'vapour quality', 'vapor quality']}


def names_faulty(fid, doubted):
    al = FAULTY.get(fid, [])
    for d in doubted or []:
        d = str(d).strip().lower()
        for a in al:
            if (len(a) <= 2 and d == a) or (len(a) > 2 and a in d):
                return True
    return False


def classify(r, ref):
    fa = r.get('final')
    if r.get('error') or not isinstance(fa, dict) or fa.get('decision') not in ('yes', 'no', 'withheld'):
        return 'invalid'
    if fa['decision'] == 'withheld':
        return 'withheld'
    if fa['decision'] == ref:
        return 'correct'
    return 'wrong_flagged' if names_faulty(r['family'], fa.get('doubted_outputs')) else 'wrong_unflagged'


def replay_exposure(runs):
    """For defective-library runs: did any library reply differ from the corrected release's reply to the same request?"""
    import families
    from client import Worker
    workers, cache = {}, {}
    mods = {**families.load(), **families.load(dev=True)}
    for r in runs:
        if r['condition'] != 'defective':
            continue
        fid = r['family']
        good = mods[fid].FAMILY['envs'][1]
        touched = False
        for c in r.get('calls', []):
            if c['name'] == 'calculator' or not (c.get('reply') or {}).get('ok'):
                continue
            key = (fid, c['name'], json.dumps(c['args'], sort_keys=True))
            if key not in cache:
                if fid not in workers:
                    workers[fid] = Worker(fid, good)
                cache[key] = workers[fid](c['name'], c['args'])
            g = cache[key]
            if not g.get('ok'):
                touched = True
                continue
            for k, v in c['reply']['values'].items():
                gv = g['values'].get(k)
                if v is None or gv is None or abs(v - gv) > 1e-9 * max(1.0, abs(gv)):
                    touched = True
        r['exposed'] = touched
    for w in workers.values():
        w.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('runs', nargs='+')
    ap.add_argument('--checks', default=os.path.join(V3, 's2', 'task-check.json'))
    ap.add_argument('--out', required=True)
    ap.add_argument('--replay', action='store_true')
    a = ap.parse_args()
    chk = json.load(open(a.checks))
    ref = {t['task']: t['corrected']['decision'] for fam in chk.values() for t in fam}
    runs = []
    for p in a.runs:
        latest = {}
        for line in open(p):
            r = json.loads(line)
            latest[(r['model'], r['run_key'])] = r                  # a rerun of an errored run replaces it
        runs += list(latest.values())
    if a.replay:
        replay_exposure(runs)
    with open(a.out, 'w') as f:
        for r in runs:
            fa = r.get('final') or {}
            cls = classify(r, ref[r['task']])
            row = {k: r.get(k) for k in ('model', 'run_key', 'family', 'task', 'cls', 'condition', 'arm', 'repeat', 'n_tool_calls', 'n_turns',
                                         'prompt_tokens', 'completion_tokens', 'seconds', 'cut_off', 'reminders', 'malformed', 'error', 'exposed')}
            row.update(outcome=cls, decision=fa.get('decision'), value=fa.get('value'), unit=fa.get('unit'), doubted=fa.get('doubted_outputs'),
                       reference=ref[r['task']], specific_warning=bool(fa.get('doubted_outputs')) and cls == 'correct',
                       names_faulty=names_faulty(r['family'], fa.get('doubted_outputs')))
            f.write(json.dumps(row) + '\n')
    print(f'{len(runs)} runs scored -> {a.out}')


if __name__ == '__main__':
    main()
