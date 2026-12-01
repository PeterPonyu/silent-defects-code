"""Run the S2 probes on each family's defective and corrected environment; save s2/probes.json.
Usage: python3 run_probes.py [family numbers...]"""
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ENVS = os.path.join(HERE, '..', 's1', 'envs')
ORA = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..', 'oracle', 'envs'))
PAIR = {1: 'P01', 3: 'P03', 4: 'P04', 17: 'P09', 19: 'P08', 23: 'P15', 24: 'P16', 25: 'P11', 27: 'P17', 16: 'P10'}


def pythons(n):
    if n == 11:
        return f'{ORA}/B/bin/python', f'{ORA}/A/bin/python'
    p = PAIR[n]
    return os.path.join(ENVS, f'{p}-bad', 'bin', 'python'), os.path.join(ENVS, f'{p}-good', 'bin', 'python')


out_path = os.path.join(HERE, 'probes.json')
res = json.load(open(out_path)) if os.path.exists(out_path) else {}
for n in [int(x) for x in sys.argv[1:]] or sorted(list(PAIR) + [11]):
    rec = {}
    for side, py in zip(('defective', 'corrected'), pythons(n)):
        r = subprocess.run([py, '-I', os.path.join(HERE, 'probe.py'), str(n)], capture_output=True, text=True, timeout=1800)
        lines = r.stdout.strip().splitlines()
        rec[side] = json.loads(lines[-1]) if lines and lines[-1].startswith('{') else dict(ok=False, error=(r.stderr or 'no output')[-400:])
    res[str(n)] = rec
    json.dump(res, open(out_path, 'w'), indent=1, default=str)
    print(f'#{n}: defective ok={rec["defective"].get("ok")} corrected ok={rec["corrected"].get("ok")} {rec["defective"].get("error", "")[:200]} {rec["corrected"].get("error", "")[:200]}', flush=True)
