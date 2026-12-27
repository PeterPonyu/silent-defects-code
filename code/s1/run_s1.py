"""Run every candidate's reproduction on its defective and corrected environment and save the results.
Usage: python3 run_s1.py [candidate numbers...]"""
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ORA = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..', 'oracle', 'envs'))
E = lambda pair, side: os.path.join(HERE, 'envs', f'{pair}-{side}', 'bin', 'python')
MAP = {1: ('P01',), 6: ('P01',), 2: ('P02',), 3: ('P03',), 4: ('P04',), 5: ('P05',), 7: ('P06',), 8: ('P06',),
       14: ('P07',), 19: ('P08',), 17: ('P09',), 16: ('P10',), 25: ('P11',), 23: ('P15',), 24: ('P16',), 21: ('P13',), 25: ('P11',),
       11: ('ORA', 'B', 'A'), 12: ('ORA', 'B', 'A'), 13: ('ORA', 'B', 'A'), 15: ('ORA', 'B', 'A'),
       26: ('P17',), 27: ('P17',), 28: ('P17',)}
out_path = os.path.join(HERE, 's1-results.json')
results = json.load(open(out_path)) if os.path.exists(out_path) else {}
wanted = [int(x) for x in sys.argv[1:]] or sorted(MAP)
for n in wanted:
    m = MAP[n]
    pys = (f'{ORA}/{m[1]}/bin/python', f'{ORA}/{m[2]}/bin/python') if m[0] == 'ORA' else (E(m[0], 'bad'), E(m[0], 'good'))
    if not all(os.path.exists(p) for p in pys):
        print(f'#{n}: environment not built yet'); continue
    rec = {}
    for side, py in zip(('defective', 'corrected'), pys):
        try:
            r = subprocess.run([py, '-I', os.path.join(HERE, 'reproduce.py'), str(n)], capture_output=True, text=True, timeout=900)
            lines = r.stdout.strip().splitlines()
            rec[side] = json.loads(lines[-1]) if lines and lines[-1].startswith('{') else dict(ok=False, error=(r.stderr or r.stdout or 'no output')[-400:])
        except subprocess.TimeoutExpired:
            rec[side] = dict(ok=False, error='timeout')
        rec[side]['python'] = py
    results[str(n)] = rec
    json.dump(results, open(out_path, 'w'), indent=1, default=str)
    print(f"#{n}:"); [print(f"   {s}: {json.dumps(rec[s].get('result', rec[s].get('error')), default=str)[:600]}") for s in ('defective', 'corrected')]
