"""Tolerances of the per-family gate (variant gateq), fixed before the runs from correct releases only.
For each family, the corrected release and the independent second implementation are compared on the seeded requests of the agent-free
evaluation (same sampler, seeds and number of requests). The family's tolerance is twice the largest relative difference found, and
never less than the cross-check's 1 %; it is rounded up to two significant figures. No defective release and no agent run is used.
Usage: <capsule>/s1/envs/HARNESS/bin/python calibrate_tolerances.py --capsule ../.. --capsule ../../ext [--out FILE]   (default ../tolerances.json)"""
import argparse, importlib, json, math, os, random, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
AMEND4 = os.path.dirname(HERE)
FLOOR, FACTOR, N = 0.01, 2.0, 40


def one_capsule(cap):
    """Runs in a subprocess per capsule, so that each capsule's own modules are imported."""
    code = r'''
import json, random, sys, os
cap = sys.argv[1]
sys.path.insert(0, cap); sys.path.insert(0, os.path.join(cap, 'harness')); sys.path.insert(0, os.path.join(cap, 's5'))
import families, agent_free as AF
from client import Worker
out = {}
for i, (fid, mod) in enumerate(families.load().items()):
    r = random.Random(20261116 + i)
    good, second = Worker(fid, mod.FAMILY['envs'][1]), Worker(fid, 'REF', mode='second')
    worst, n, where = 0.0, 0, None
    for name, args in AF.sample(fid, r, int(sys.argv[2])):
        g, s = good(name, args), second(name, args)
        if not (g.get('ok') and s.get('ok') and isinstance(s.get('values'), dict)):
            continue
        for k, a in g['values'].items():
            b = s['values'].get(k)
            if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
                a2, b2 = AF.to_abs(fid, k, a), AF.to_abs(fid, k, b)
                d = AF.rel(a2, b2); n += 1
                if d > worst: worst, where = d, dict(tool=name, output=k)
    good.close(); second.close()
    out[fid] = dict(compared_values=n, largest_difference=worst, at=where)
print(json.dumps(out))
'''
    py = os.path.join(cap, 's1', 'envs', 'HARNESS', 'bin', 'python')
    res = subprocess.run([py, '-c', code, cap, str(N)], capture_output=True, text=True, check=True)
    return json.loads(res.stdout.strip().split('\n')[-1])


def round_up(x, sig=2):
    e = math.floor(math.log10(x)) - (sig - 1)
    return round(math.ceil(x / 10 ** e - 1e-9) * 10 ** e, 12)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--capsule', action='append', required=True)
    ap.add_argument('--out', default=os.path.join(AMEND4, 'tolerances.json'))
    a = ap.parse_args()
    spread = {}
    for cap in a.capsule:
        spread.update(one_capsule(os.path.abspath(cap)))
    tol = {f: max(FLOOR, round_up(FACTOR * v['largest_difference'])) if v['largest_difference'] > 0 else FLOOR for f, v in spread.items()}
    out = dict(rule=f'max({FLOOR}, {FACTOR} x largest relative difference between the corrected release and the second implementation '
                    f'over {N} seeded requests of the agent-free evaluation), rounded up to two significant figures',
               spread=spread, tolerance=tol)
    json.dump(out, open(a.out, 'w'), indent=1)
    for f in sorted(tol):
        print(f, 'largest difference', f"{spread[f]['largest_difference']:.4g}", 'values', spread[f]['compared_values'], '-> tolerance', tol[f])


if __name__ == '__main__':
    main()
