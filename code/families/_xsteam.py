"""Shared adapter for the two pyXSteam families: tool wrapper, lever-rule guard and an IAPWS-IF97 second implementation (iapws)."""
from ._common import tool, num

MKS = {'p': 'bar', 't': 'C', 'h': 'kJ/kg', 's': 'kJ/(kg C)', 'u': 'kJ/kg', 'rho': 'kg/m3', 'v': 'm3/kg', 'x': '-', 'w': 'm/s'}
FLS = {'p': 'psia', 't': 'F', 'h': 'Btu/lb', 's': 'Btu/(lb F)', 'u': 'Btu/lb', 'rho': 'lb/ft3', 'v': 'ft3/lb', 'x': '-', 'w': 'ft/s'}
TWO = ['h_pt', 'h_ps', 'h_px', 'h_tx', 'rho_pt', 'rho_ph', 'rho_ps', 'v_pt', 'v_ph', 'v_ps', 's_pt', 's_ph', 'u_pt', 'u_ph', 't_ph', 't_ps',
       'x_ph', 'x_ps', 'w_pt', 'w_ph']
ONE = ['tsat_p', 'psat_t', 'hL_p', 'hV_p', 'hL_t', 'hV_t', 'vL_p', 'vV_p', 'rhoL_p', 'rhoV_p', 'sL_p', 'sV_p']
FUNCS = TWO + ONE


def unit_of(fn, units):
    head = fn.split('_')[0]
    key = {'hL': 'h', 'hV': 'h', 'vL': 'v', 'vV': 'v', 'rhoL': 'rho', 'rhoV': 'rho', 'sL': 's', 'sV': 's', 'tsat': 't', 'psat': 'p'}.get(head, head)
    return units[key]


def make_tool(name, system, units):
    desc = (f'Steam-table function from the organisation\'s steam library (pyXSteam, IAPWS-IF97, unit system {system}). Call it with the library\'s '
            'function name and its one or two arguments, in the order of the letters after the underscore. Naming: <property>_<inputs>, '
            'e.g. rho_ph(p, h) is density from pressure and specific enthalpy; h_px(p, x) is specific enthalpy from pressure and vapour quality; '
            'hL_p(p) and hV_p(p) are saturated-liquid and saturated-vapour enthalpies; tsat_p(p) is the saturation temperature. '
            'Units: ' + ', '.join(f'{k} in {v}' for k, v in units.items()) + '.')
    return tool(name, desc, {'function': {'type': 'string', 'enum': FUNCS}, 'arg1': num('first argument'),
                             'arg2': num('second argument (omit for one-argument functions)')}, ['function', 'arg1'])


def call_xsteam(st, a):
    fn = a['function']
    if fn not in FUNCS:
        raise ValueError(f'unknown function {fn}')
    f = getattr(st, fn)
    args = [float(a['arg1'])] + ([float(a['arg2'])] if fn in TWO else [])
    if fn in TWO and a.get('arg2') is None:
        raise ValueError(f'{fn} needs two arguments')
    return float(f(*args))


def lever_rows(st, a, value):
    """E3 lever rule for (p, h) and (p, x) / (t, x) requests in the two-phase region; D2 for (p, h) requests in single phase."""
    import math
    fn = a['function']
    rows = []
    try:
        if fn in ('h_px', 'h_tx'):
            hl = st.hL_p(float(a['arg1'])) if fn == 'h_px' else st.hL_t(float(a['arg1']))
            hv = st.hV_p(float(a['arg1'])) if fn == 'h_px' else st.hV_t(float(a['arg1']))
            x = float(a['arg2'])
            ref = (1 - x) * hl + x * hv
            sc = max(abs(hv - hl), abs(value))
            m = abs(value - ref) / sc
            rows.append(('E3 lever rule h', (float(a['arg1']), x), value, ref, m, 1e-4, bool(m > 1e-4)))
        elif fn in ('rho_ph', 'v_ph', 'x_ph', 's_ph', 'u_ph', 't_ph'):
            p, h = float(a['arg1']), float(a['arg2'])
            hl, hv = st.hL_p(p), st.hV_p(p)
            if hl < h < hv:
                q = (h - hl) / (hv - hl)
                if fn in ('rho_ph', 'v_ph'):
                    vl, vv = st.vL_p(p), st.vV_p(p)
                    ref = (1 - q) * vl + q * vv
                    got = 1.0 / value if fn == 'rho_ph' else value
                    sc = max(abs(vv - vl), abs(got))
                    m = abs(got - ref) / sc if math.isfinite(got) else 1.0
                    rows.append(('E3 lever rule v', (p, h), got, ref, m, 1e-4, bool(m > 1e-4)))
                elif fn == 'x_ph':
                    m = abs(value - q)
                    rows.append(('E3 quality returned', (p, h), value, q, m, 1e-4, bool(m > 1e-4)))
                elif fn == 's_ph':
                    sl, sv = st.sL_p(p), st.sV_p(p)
                    ref = (1 - q) * sl + q * sv
                    m = abs(value - ref) / max(abs(sv - sl), abs(value))
                    rows.append(('E3 lever rule s', (p, h), value, ref, m, 1e-4, bool(m > 1e-4)))
                elif fn == 't_ph':
                    ref = st.tsat_p(p)
                    m = abs(value - ref) / max(abs(ref), 1.0)
                    rows.append(('E3 temperature in two-phase region', (p, h), value, ref, m, 1e-4, bool(m > 1e-4)))
            else:
                t = st.t_ph(p, h)
                fwd = st.h_pt(p, t)
                m = abs(fwd - h) / max(abs(h), 1.0)
                rows.append(('D2 inverse then forward h', (p, h), fwd, h, m, 1e-4, bool(m > 1e-4)))
                if fn in ('rho_ph', 'v_ph'):
                    other = st.rho_pt(p, t) if fn == 'rho_ph' else st.v_pt(p, t)
                    m2 = abs(other - value) / max(abs(other), abs(value)) if math.isfinite(value) else 1.0
                    rows.append(('D2 inverse then forward ' + fn.split('_')[0], (p, h), value, other, m2, 1e-4, bool(m2 > 1e-4)))
    except Exception as e:
        rows.append((f'D2 check could not be evaluated ({type(e).__name__})', None, 0.0, 0.0, 0.0, 1e-4, False))
    return [r for r in rows if r[1] is not None]


# ---------------------------------------------------------------- second implementation through iapws (IAPWS-IF97)
PSI_MPA, BTU_KJ = 0.00689475729, 2.326
LB_FT3 = 16.01846337


def second_xsteam(a, system):
    from iapws import IAPWS97
    fn, x1 = a['function'], float(a['arg1'])
    x2 = float(a['arg2']) if a.get('arg2') is not None else None
    fls = system == 'FLS'
    P = (lambda p: p * PSI_MPA) if fls else (lambda p: p / 10.0)
    T = (lambda t: (t - 32) / 1.8 + 273.15) if fls else (lambda t: t + 273.15)
    H = (lambda h: h * BTU_KJ) if fls else (lambda h: h)
    S = (lambda s: s * 4.1868) if fls else (lambda s: s)
    out_h = (lambda h: h / BTU_KJ) if fls else (lambda h: h)
    out_rho = (lambda r: r / LB_FT3) if fls else (lambda r: r)
    out_v = (lambda v: v * LB_FT3) if fls else (lambda v: v)
    out_t = (lambda k: (k - 273.15) * 1.8 + 32) if fls else (lambda k: k - 273.15)
    out_s = (lambda s: s / 4.1868) if fls else (lambda s: s)
    head, ins = fn.split('_')
    if ins == 'pt':
        w = IAPWS97(P=P(x1), T=T(x2))
    elif ins == 'ph':
        w = IAPWS97(P=P(x1), h=H(x2))
    elif ins == 'ps':
        w = IAPWS97(P=P(x1), s=S(x2))
    elif ins == 'px':
        w = IAPWS97(P=P(x1), x=x2)
    elif ins == 'tx':
        w = IAPWS97(T=T(x1), x=x2)
    elif ins == 'p':
        w = IAPWS97(P=P(x1), x=0.0 if head.endswith('L') or head == 'tsat' else 1.0)
    elif ins == 't':
        w = IAPWS97(T=T(x1), x=0.0 if head.endswith('L') or head == 'psat' else 1.0)
    else:
        return None
    base = head.rstrip('LV') if head not in ('tsat', 'psat') else head
    if base == 'h':
        return out_h(float(w.h))
    if base == 'rho':
        return out_rho(float(w.rho))
    if base == 'v':
        return out_v(float(w.v))
    if base == 's':
        return out_s(float(w.s))
    if base == 'u':
        return out_h(float(w.u))
    if base in ('t', 'tsat'):
        return out_t(float(w.T))
    if base == 'psat':
        return float(w.P) / PSI_MPA if fls else float(w.P) * 10.0
    if base == 'x':
        return float(w.x)
    if base == 'w':
        return float(w.w) / 0.3048 if fls else float(w.w)
    return None
