"""Library worker: serves one family's tools from the pinned environment it runs in, one JSON request per line.

Run as:  <env>/bin/python -I worker.py --family F03 --mode library     (the family's defective or corrected release)
         <ref>/bin/python -I worker.py --family F03 --mode second      (the independent second implementation)
Request: {"id": any, "name": tool name, "args": {...}, "guard": bool}
Reply:   {"id", "ok": true, "values": {...}, "units": {...}, "warnings": [...], "dropped_warnings": [...], "guard": {...}}
         or {"id", "ok": false, "error": str}
Only numerical warnings (RuntimeWarning and its subclasses) are passed on; other classes, which can reveal the release, are dropped and logged.
The guard never changes the tool's answer: any failure inside it gives status "not_checked" with the error recorded.
"""
import sys, os, json, math, warnings, importlib, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
ORACLE = os.path.join(V3, 'oracle_frozen')            # frozen copy of oracle/checks.py (hash in FROZEN-PRE-S1.txt)
sys.path.insert(0, V3)
REAL_OUT = sys.stdout
sys.stdout = sys.stderr                       # libraries print diagnostics; keep the reply channel clean


def _clean(o):
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    return o


def guard(mod, name, args, reply):
    import guard_rule as G
    rows = []
    if hasattr(mod, 'provider'):
        sys.path.insert(0, ORACLE)
        import checks as C
        prov, state = mod.provider(args)
        rows = C.algebraic(prov, [state]) + C.derivative(prov, [state])
    elif hasattr(mod, 'guard_rows'):
        rows = mod.guard_rows(name, args, reply)
    else:
        return {'status': 'not_checked', 'reason': 'no identity applies to this library function', 'checked': 0,
                'implicated_outputs': [], 'unclear_outputs': [], 'failed': []}
    rows = [r for r in rows if r]
    implicated, ambiguous, state_fail = G.diagnose(rows)
    outs = list(reply['values'])
    sym = getattr(mod, 'SYMBOLS', {})
    wrong = sorted(o for o in outs if state_fail or set(sym.get(o, '').split()) & implicated)
    unclear = sorted(o for o in outs if o not in wrong and set(sym.get(o, '').split()) & ambiguous)
    status = 'inconsistent' if wrong else ('unclear' if unclear else ('consistent' if rows else 'not_checked'))
    failed = [dict(identity=r[0], lhs=r[2], rhs=r[3], mismatch=r[4], allowed=r[5]) for r in rows if r[6] and 'not a flag' not in r[0]]
    return {'status': status, 'checked': len(rows), 'implicated_outputs': wrong, 'unclear_outputs': unclear, 'failed': failed,
            'state_identity_failed': state_fail}


def handle(mod, mode, req):
    name, args = req['name'], req.get('args') or {}
    if name not in [t['function']['name'] for t in mod.TOOLS]:
        raise ValueError(f'unknown tool {name}')
    if mode == 'second':
        return mod.second(name, args)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        reply = mod.serve(name, args)
    passed = [f'{w.category.__name__}: {w.message}'[:300] for w in caught if issubclass(w.category, RuntimeWarning)]
    dropped = [f'{w.category.__name__}: {w.message}'[:300] for w in caught if not issubclass(w.category, RuntimeWarning)]
    reply['warnings'], reply['dropped_warnings'] = passed, dropped
    if req.get('guard'):
        try:
            reply['guard'] = guard(mod, name, args, reply)
        except Exception as e:
            reply['guard'] = {'status': 'not_checked', 'error': f'{type(e).__name__}: {e}'[:300], 'implicated_outputs': [], 'unclear_outputs': [],
                              'failed': [], 'checked': 0}
    return reply


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--family', required=True)
    ap.add_argument('--mode', choices=('library', 'second'), default='library')
    a = ap.parse_args()
    import families
    mod = importlib.import_module('families.' + families.module_name(a.family))
    REAL_OUT.write(json.dumps({'ready': True, 'family': a.family, 'mode': a.mode, 'python': sys.version.split()[0]}) + '\n')
    REAL_OUT.flush()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = {}
        try:
            req = json.loads(line)
            reply = handle(mod, a.mode, req)
            reply = dict(reply, ok=True)
        except Exception as e:
            reply = {'ok': False, 'error': f'{type(e).__name__}: {e}'[:400]}
        reply['id'] = req.get('id')
        REAL_OUT.write(json.dumps(_clean(reply), default=str) + '\n')
        REAL_OUT.flush()


if __name__ == '__main__':
    main()
