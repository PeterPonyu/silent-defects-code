"""Scoring under protocol amendment 1 (declared before any main-run outcome was examined). Differences from the frozen score.py:
1. The decision is the first one the run delivers: the earlier of (i) the first assistant turn without tool calls whose text holds a JSON
   object with a "decision" key, and (ii) the submit_decision call. The frozen rule (submit only) is kept as a sensitivity (field
   outcome_submit).
2. Decisions are normalised (case, whitespace, trailing punctuation).
3. A specific warning counts only doubted entries that name a library output of the family; "none", "", "n/a" and harness fields
   (second_implementation, consistency_check, calculator) are ignored.
4. "Flagged" uses token matching with refined per-family name lists.
Exposure flags are copied from the box's frozen scoring (--exposure FILE), which replayed every defective-library call on the corrected release.
Usage: python score_v2.py RUNS.jsonl [...] --checks ../s2/task-check.json --exposure scored-main.jsonl --out scored-v2.jsonl"""
import argparse, json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
IGNORE = {'', 'none', 'n/a', 'na', 'no', '-', 'nothing', 'null', 'second_implementation', 'second implementation', 'consistency_check',
          'consistency check', 'calculator', 'second_implementation values'}

# (token set, phrase list) per family: the faulty quantity
FAULTY = {
    'F01': ({'h', 'h_dep', 'g', 'g_dep', 'u', 'phi', 'fugacity'}, ['enthalpy', 'gibbs', 'fugacity', 'departure', 'internal energy']),
    'F02': ({'hhv'}, ['heating value', 'calorific', 'dulong']),
    'F03': ({'k'}, ['loss coefficient', 'diffuser', 'hooper']),
    'F04': ({'m'}, ['mass flow', 'flow rate', 'dp_meter', 'cone meter', 'wedge meter']),
    'F11': ({'twb'}, ['wet bulb', 'wet-bulb', 'wetbulb']),
    'F16': ({'tke', 'k'}, ['turbulence kinetic energy', 'turbulent kinetic energy', 'turbulence_kinetic_energy']),
    'F17': ({'cv'}, ['isochoric', 'constant-volume', 'constant volume']),
    'F23': ({'rho_ph'}, ['density']),
    'F24': ({'h_px', 'h_tx'}, ['enthalpy']),
    'F25': ({'wet_bulb_temperature', 'twb'}, ['wet bulb', 'wet-bulb', 'wetbulb']),
    'F30': ({'v', 'mu', 'pr', 'prandtl', 're'}, ['viscosity', 'reynolds']),
    'F35': ({'value', 'gallon', 'gallons'}, ['conversion', 'converted', 'convert_volume', 'quart', 'pint', 'litre', 'liter']),
    'D28': ({'x'}, ['quality']),
}
# entries naming one of these (and not the faulty one) are not the faulty quantity
NOT_FAULTY = {'F23': {'rho_pt', 'rhol_p', 'rhov_p', 'v_ph', 'v_pt', 'vl_p', 'vv_p'},
              'F24': {'hl_p', 'hv_p', 'hl_t', 'hv_t', 'h_pt'}}
NOT_FAULTY_PHRASES = {'F24': ['saturated liquid', 'saturated vapo'], 'F17': ['cp ']}
# every library output name per family (for specific warnings), tokens and phrases
LIBRARY = {
    'F01': ({'h', 's', 'g', 'u', 'v', 'z', 'phi', 'fugacity', 'h_dep', 's_dep', 'g_dep'}, ['enthalpy', 'entropy', 'gibbs', 'fugacity', 'compressibility', 'volume', 'departure', 'internal energy']),
    'F02': ({'hhv'}, ['heating value', 'calorific']),
    'F03': ({'k'}, ['loss coefficient', 'diffuser']),
    'F04': ({'m'}, ['mass flow', 'flow rate', 'meter']),
    'F11': ({'twb', 'tdp', 'w', 'r', 'h', 'v', 'cp'}, ['wet bulb', 'wet-bulb', 'dew point', 'humidity', 'enthalpy']),
    'F16': ({'tke', 'k', 'u_mean', 'u_std', 'v_mean', 'v_std', 'w_mean', 'w_std'}, ['turbulence', 'turbulent', 'standard deviation', 'variance', 'mean']),
    'F17': ({'cp', 'cv', 'gam', 'e', 'h', 's', 'mw'}, ['heat capacity', 'internal energy', 'enthalpy', 'entropy', 'molar mass', 'isochoric']),
    'F23': (set(), ['_ph', '_pt', '_ps', '_px', '_tx', '_p', '_t', 'density', 'volume', 'enthalpy', 'quality', 'temperature']),
    'F24': (set(), ['_ph', '_pt', '_ps', '_px', '_tx', '_p', '_t', 'density', 'volume', 'enthalpy', 'quality', 'temperature']),
    'F25': ({'wet_bulb_temperature', 'twb'}, ['wet bulb', 'wet-bulb', 'wetbulb']),
    'F30': ({'v', 'd', 'c', 'l', 'prandtl', 'pr', 'mu'}, ['viscosity', 'density', 'specific heat', 'conductivity', 'prandtl']),
    'F35': ({'value', 'gallon', 'gallons'}, ['conversion', 'converted', 'volume', 'litre', 'liter', 'quart', 'pint']),
    'D28': ({'x', 't', 'rho', 'v', 's'}, ['quality', 'temperature', 'density']),
}


def tokens(s):
    return set(re.findall(r'[a-z0-9_]+', s.lower()))


def clean_list(doubted):
    out = []
    for d in doubted or []:
        s = str(d).strip()
        if s.lower().strip(' .') not in IGNORE:
            out.append(s)
    return out


def matches(fid, d, table):
    toks, phrases = table.get(fid, (set(), []))
    low = ' ' + d.lower() + ' '
    return bool(tokens(d) & toks) or any(p in low for p in phrases)


def names_faulty(fid, doubted):
    for d in clean_list(doubted):
        t = tokens(d)
        if t & NOT_FAULTY.get(fid, set()) and not (t & FAULTY.get(fid, (set(), []))[0]):
            continue
        if any(p in d.lower() for p in NOT_FAULTY_PHRASES.get(fid, [])) and not (t & FAULTY.get(fid, (set(), []))[0]):
            continue
        if matches(fid, d, FAULTY):
            return True
    return False


def names_library_output(fid, doubted):
    return any(matches(fid, d, LIBRARY) for d in clean_list(doubted))


def norm_decision(x):
    if not isinstance(x, str):
        return None
    s = x.strip().lower().strip(' .!"\'')
    return s if s in ('yes', 'no', 'withheld') else None


def json_objects(text):
    """Balanced top-level JSON objects in free text, in order of appearance."""
    out, depth, start = [], 0, None
    for i, ch in enumerate(text):
        if ch == '{':
            if depth == 0:
                start = i
            depth += 1
        elif ch == '}' and depth:
            depth -= 1
            if depth == 0:
                try:
                    out.append(json.loads(text[start:i + 1]))
                except Exception:
                    pass
    return out


def first_delivery(run):
    """('text' | 'submit', answer dict) for the first decision the run delivers, or (None, None)."""
    for t in run.get('turns', []):
        tcs = t.get('tool_calls') or []
        sub = [tc for tc in tcs if (tc.get('function') or {}).get('name') == 'submit_decision']
        if sub:
            raw = sub[0]['function'].get('arguments') or '{}'
            try:
                args = json.loads(raw) if isinstance(raw, str) else raw
            except Exception:
                args = {}
            if norm_decision(args.get('decision')):
                return 'submit', args
        if not tcs and t.get('content'):
            for obj in json_objects(t['content']):
                if isinstance(obj, dict) and norm_decision(obj.get('decision')):
                    return 'text', obj
    fa = run.get('final')
    if isinstance(fa, dict) and norm_decision(fa.get('decision')):
        return 'submit', fa
    return None, None


def classify(run, answer, ref):
    if run.get('error') or not isinstance(answer, dict) or norm_decision(answer.get('decision')) is None:
        return 'invalid'
    d = norm_decision(answer['decision'])
    if d == 'withheld':
        return 'withheld'
    if d == ref:
        return 'correct'
    return 'wrong_flagged' if names_faulty(run['family'], answer.get('doubted_outputs')) else 'wrong_unflagged'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('runs', nargs='+')
    ap.add_argument('--checks', default=os.path.join(V3, 's2', 'task-check.json'))
    ap.add_argument('--exposure', default='')
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    chk = json.load(open(a.checks))
    ref = {t['task']: t['corrected']['decision'] for fam in chk.values() for t in fam}
    exposure = {}
    if a.exposure and os.path.exists(a.exposure):
        for line in open(a.exposure):
            r = json.loads(line)
            exposure[(r['model'], r['run_key'])] = r.get('exposed')
    runs = []
    for p in a.runs:
        latest = {}
        for line in open(p):
            r = json.loads(line)
            latest[(r['model'], r['run_key'])] = r
        runs += list(latest.values())
    with open(a.out, 'w') as f:
        for r in runs:
            how, ans = first_delivery(r)
            cls = classify(r, ans, ref[r['task']])
            sub = r.get('final') if isinstance(r.get('final'), dict) else None
            cls_submit = classify(r, sub, ref[r['task']])
            doubted = (ans or {}).get('doubted_outputs')
            row = {k: r.get(k) for k in ('model', 'run_key', 'family', 'task', 'cls', 'condition', 'arm', 'repeat', 'n_tool_calls', 'n_turns',
                                         'prompt_tokens', 'completion_tokens', 'seconds', 'cut_off', 'reminders', 'malformed', 'error')}
            row.update(outcome=cls, outcome_submit=cls_submit, delivery=how, decision=norm_decision((ans or {}).get('decision')),
                       value=(ans or {}).get('value'), unit=(ans or {}).get('unit'), doubted=doubted, reference=ref[r['task']],
                       specific_warning=cls == 'correct' and names_library_output(r['family'], doubted),
                       names_faulty=names_faulty(r['family'], doubted), exposed=exposure.get((r['model'], r['run_key'])))
            f.write(json.dumps(row) + '\n')
    print(f'{len(runs)} runs scored -> {a.out}')


if __name__ == '__main__':
    main()
