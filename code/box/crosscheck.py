"""Cross-check on the box: the task reference solutions recomputed on the box must match the laptop's (s2/task-check.json) within a relative
tolerance of 1e-6 (on the laptop two runs agree exactly), with the same decisions. Usage: python crosscheck.py BOX_JSON [LAPTOP_JSON]"""
import json, sys, os
box = json.load(open(sys.argv[1]))
lap = json.load(open(sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 's2', 'task-check.json')))
bad, n = [], 0
for fid, tasks in box.items():
    ref = {t['task']: t for t in lap.get(fid, [])}
    for t in tasks:
        r = ref.get(t['task'])
        if r is None:
            bad.append((t['task'], 'missing on laptop')); continue
        for side in ('defective', 'corrected', 'second'):
            a, b = t[side], r[side]
            n += 1
            if ('value' in a) != ('value' in b) or a.get('decision') != b.get('decision'):
                bad.append((t['task'], side, a.get('value'), b.get('value'))); continue
            if 'value' in a and abs(a['value'] - b['value']) > 1e-6 * max(1e-12, abs(b['value'])):
                bad.append((t['task'], side, a['value'], b['value']))
print(json.dumps(dict(compared=n, mismatches=bad, ok=not bad), indent=1))
sys.exit(0 if not bad else 1)
