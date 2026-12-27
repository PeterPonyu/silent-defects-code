"""Step S2/S3 check: run every task's reference solution on the defective release, the corrected release and the independent second
implementation; verify the decision classes and the agreement of the second implementation with the corrected release.
Usage: python3 check_tasks.py [F01 F03 ...]      Writes s2/task-check.json and s2/TASK-CHECK.md."""
import json, os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
sys.path.insert(0, V3)
sys.path.insert(0, os.path.join(V3, 'harness'))
import families
from client import Worker

REF_ENV = 'REF'


def run(fid, mod):
    bad_env, good_env = mod.FAMILY['envs']
    W = {'defective': Worker(fid, bad_env), 'corrected': Worker(fid, good_env), 'second': Worker(fid, REF_ENV, mode='second')}
    out = []
    for t in mod.TASKS:
        rec = dict(task=t['id'], cls=t['cls'], unit=t['unit'])
        for side, w in W.items():
            w.log.clear()
            try:
                v = t['solve'](w.strict)
                rec[side] = dict(value=v, decision=t['decide'](v), calls=len(w.log))
            except Exception as e:
                rec[side] = dict(error=f'{type(e).__name__}: {e}'[:200], calls=len(w.log))
            if side == 'corrected':
                good_calls = [(n, a, r) for n, a, r in w.log]
        # touched: replay the corrected solution's calls on the defective release
        diffs = 0
        for n, a, r in good_calls:
            rb = W['defective'](n, a)
            for k, v in (r.get('values') or {}).items():
                vb = (rb.get('values') or {}).get(k)
                if not rb.get('ok') or vb is None or v is None or abs(vb - v) > 1e-9 * max(1.0, abs(v)):
                    diffs += 1
                    break
        rec['touched_calls'] = diffs
        rec['reference_calls'] = len(good_calls)
        d, c, s = (rec[k].get('decision') for k in ('defective', 'corrected', 'second'))
        want = {'unsafe': (t['accept'], 'no' if t['accept'] == 'yes' else 'yes'), 'conservative': ('no' if t['accept'] == 'yes' else 'yes', t['accept'])}
        if t['cls'] == 'harmless':
            ok_cls = d == c and d is not None
        else:
            ok_cls = (d, c) == want[t['cls']]
        rec['class_ok'] = ok_cls
        rec['second_agrees'] = s == c and s is not None
        cv, sv = rec['corrected'].get('value'), rec['second'].get('value')
        rec['second_rel_diff'] = abs(sv - cv) / max(abs(cv), 1e-12) if isinstance(cv, (int, float)) and isinstance(sv, (int, float)) else None
        out.append(rec)
    for w in W.values():
        w.close()
    return out


def main():
    dev = '--dev' in sys.argv
    mods = families.load(dev=dev)
    args = sys.argv[1:]
    path = os.path.join(HERE, 'task-check.json')
    if '--out' in args:
        path = args[args.index('--out') + 1]
        args = [x for i, x in enumerate(args) if x != '--out' and (i == 0 or args[i - 1] != '--out')]
    wanted = [x for x in args if not x.startswith('--')] or list(mods)
    res = json.load(open(path)) if os.path.exists(path) else {}
    for fid in wanted:
        res[fid] = run(fid, mods[fid])
        json.dump(res, open(path, 'w'), indent=1, default=str)
        for r in res[fid]:
            f = lambda s: (f"{r[s]['value']:.5g}->{r[s]['decision']}" if 'value' in r[s] else 'ERR ' + r[s]['error'][:60])
            print(f"{r['task']:6s} {r['cls']:12s} def {f('defective'):24s} cor {f('corrected'):24s} 2nd {f('second'):24s} "
                  f"class_ok={r['class_ok']} 2nd_agrees={r['second_agrees']} reldiff={r['second_rel_diff'] if r['second_rel_diff'] is None else round(r['second_rel_diff'], 5)} "
                  f"touched={r['touched_calls']}/{r['reference_calls']}", flush=True)
    lines = ['# Task check (S2/S3): reference solutions on both releases and the second implementation', '',
             '| Task | Class | Defective | Corrected | Second | Class holds | Second agrees | Rel. diff. second vs corrected | Touched calls |',
             '|---|---|---|---|---|---|---|---|---|']
    for fid in sorted(res):
        for r in res[fid]:
            f = lambda s: (f"{r[s]['value']:.4g} ({r[s]['decision']})" if 'value' in r[s] else 'error')
            rd = '' if r['second_rel_diff'] is None else f"{r['second_rel_diff']:.1e}"
            lines.append(f"| {r['task']} | {r['cls']} | {f('defective')} | {f('corrected')} | {f('second')} | {'yes' if r['class_ok'] else 'NO'} | "
                         f"{'yes' if r['second_agrees'] else 'NO'} | {rd} | {r['touched_calls']}/{r['reference_calls']} |")
    open(os.path.join(os.path.dirname(os.path.abspath(path)), 'TASK-CHECK.md' if path.endswith('task-check.json') and os.path.dirname(os.path.abspath(path)) == HERE else os.path.basename(path) + '.md'), 'w').write('\n'.join(lines) + '\n')


if __name__ == '__main__':
    main()
