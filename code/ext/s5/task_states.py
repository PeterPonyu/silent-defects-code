"""Amendment 1, item E: which controls can see the defect at each task's own reference states (agent-free, no run outcomes used).

For every held-out task, the reference solution's library calls are replayed on the defective release (guard on), the corrected release
(guard on) and the second implementation. Per task:
- guard_applies: on some call where the releases differ, the guard says "inconsistent" (strong) or "cause unclear" (weak) on the defective release;
- guard_false_alarm: on some call, the guard flags the corrected release;
- xcheck_applies (1e-2 and 5e-2): on some call where the releases differ, the defective value differs from the second implementation by more
  than the tolerance (temperatures compared in kelvin, as in the agent-free evaluation).
Usage: python task_states.py --out box-out/task-state-controls.json"""
import argparse, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
sys.path.insert(0, V3)
sys.path.insert(0, os.path.join(V3, 'harness'))
sys.path.insert(0, HERE)
import families
from client import Worker
from agent_free import to_abs, rel


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    out = {}
    for fid, mod in families.load().items():
        good = Worker(fid, mod.FAMILY['envs'][1])
        bad = Worker(fid, mod.FAMILY['envs'][0])
        sec = Worker(fid, 'REF', mode='second')
        for t in mod.TASKS:
            calls = []

            def rec(name, args):
                g = good(name, args, guard=True)
                b = bad(name, args, guard=True)
                s = sec(name, args)
                calls.append((name, args, g, b, s))
                if not g.get('ok'):
                    raise RuntimeError(g.get('error'))
                return g
            try:
                t['solve'](rec)
                err = None
            except Exception as e:
                err = f'{type(e).__name__}: {e}'[:200]
            row = dict(task=t['id'], cls=t['cls'], calls=len(calls), error=err, guard_applies=False, guard_strong=False,
                       guard_false_alarm=False, xcheck_1pct=False, xcheck_5pct=False, any_difference=False)
            for name, args, g, b, s in calls:
                if not (g.get('ok') and b.get('ok')):
                    row['any_difference'] = True
                    continue
                gv = {k: to_abs(fid, k, v) for k, v in g['values'].items()}
                bv = {k: to_abs(fid, k, v) for k, v in b['values'].items()}
                sv = {k: to_abs(fid, k, v) for k, v in ((s.get('values') or {}) if s.get('ok') else {}).items()}
                diff = any(bv.get(k) is None or gv.get(k) is None or rel(bv[k], gv[k]) > 1e-6 for k in gv)
                row['any_difference'] |= diff
                gs, bs = (g.get('guard') or {}).get('status'), (b.get('guard') or {}).get('status')
                if gs in ('inconsistent', 'unclear'):
                    row['guard_false_alarm'] = True
                if diff and bs in ('inconsistent', 'unclear'):
                    row['guard_applies'] = True
                    row['guard_strong'] |= bs == 'inconsistent'
                comp = [k for k in bv if sv.get(k) is not None and bv.get(k) is not None]
                if diff and comp:
                    row['xcheck_1pct'] |= any(rel(bv[k], sv[k]) > 1e-2 for k in comp)
                    row['xcheck_5pct'] |= any(rel(bv[k], sv[k]) > 5e-2 for k in comp)
            out[t['id']] = row
            print(json.dumps(row), flush=True)
        for w in (good, bad, sec):
            w.close()
    json.dump(out, open(a.out, 'w'), indent=1)


if __name__ == '__main__':
    main()
