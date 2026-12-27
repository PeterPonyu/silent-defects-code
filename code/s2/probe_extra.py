import sys, json, warnings, io, contextlib
warnings.simplefilter('ignore')
def p17():
    import pyromat as pm
    from pyromat import igtools as igt
    out = {}
    for unit in ('kmol', 'kg'):
        pm.config['unit_matter'] = unit
        for spec in ('2N2 + 3O2', '0.4N2 + 0.6O2', '2 N2 + 3 O2', 'N2 + O2'):
            m = igt.IgtMix(spec)
            out[f'{unit} {spec}'] = {k: float(getattr(m, k)(T=400.0)) for k in ('cp', 'cv', 'gam', 'mw', 'R', 'e', 'h')}
    pm.config['unit_matter'] = 'kg'
    n2, o2 = pm.get('ig.N2'), pm.get('ig.O2')
    out['kg pure N2 cp,cv'] = (float(n2.cp(T=400.0)), float(n2.cv(T=400.0)))
    out['kg pure O2 cp,cv'] = (float(o2.cp(T=400.0)), float(o2.cv(T=400.0)))
    out['doc'] = (igt.IgtMix.__doc__ or '')[:1500]
    return out
def p19():
    from CoolProp.CoolProp import PropsSI
    out = {}
    silent, loud, ok = [], 0, 0
    for p in range(5000, 7001, 2):
        try:
            t = PropsSI('T', 'P', float(p), 'Q', 0, 'Hexane')
            if abs(t - 507.82) < 0.5: silent.append(p)
            else: ok += 1
        except Exception:
            loud += 1
    out['5000-7000 step 2'] = dict(silent=silent[:50], n_silent=len(silent), loud=loud, ok=ok)
    for p in (5990.0, 5992.0, 5992.2, 5995.0, 6000.0, 5.9922e3):
        try: out[f'P={p}'] = PropsSI('T', 'P', p, 'Q', 0, 'Hexane')
        except Exception as e: out[f'P={p}'] = type(e).__name__
    for q in (0.0, 1.0):
        try: out[f'P=5992.2,Q={q}'] = PropsSI('T', 'P', 5992.2, 'Q', q, 'Hexane')
        except Exception as e: out[f'P=5992.2,Q={q}'] = type(e).__name__
    try: out['P(T=273,Q=0)'] = PropsSI('P', 'T', 273.0, 'Q', 0, 'Hexane')
    except Exception as e: out['P(T=273,Q=0)'] = type(e).__name__
    import CoolProp; out['version'] = CoolProp.__version__
    return out
if __name__ == '__main__':
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        res = globals()[f'p{sys.argv[1]}']()
    print(json.dumps(res, default=str))
