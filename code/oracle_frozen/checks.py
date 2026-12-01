"""Textbook thermodynamic identities applied to a property provider (see IDENTITIES-FROZEN.md).

A provider exposes, in SI mass-based units:
  name                     label
  bounds                   (Tmin, Tmax, pmin, pmax), critical (Tc, pc)
  single(T, p)  -> dict    keys among T p v u h s g a cp cv w alpha kT ks muJT dhdp_T gamma
                           plus optional blocks, e.g. ideal-gas values under 'ideal'
  psat(T) -> p or None
  sat(T) -> (liquid dict, vapour dict, p) or None
  twophase(T, x) -> dict or None
  flash(pair, a, b) -> (T, p) or None       pair in {'ph','ps','hs','Trho','rhou'}
  extra(T, p) -> list of (identity, label, lhs, rhs)   provider-specific documented quantities
Every check returns rows (identity, state, lhs, rhs, mismatch, tolerance, flagged).
"""
import math, warnings
import numpy as np
warnings.filterwarnings('ignore')

TOL_ALG, TOL_FD, FD_K, TOL_X1, TOL_X2 = 1e-6, 1e-3, 10.0, 1e-2, 5e-2
N_STATES, SEED = 200, 20261110


def rel(a, b, scale=None):
    s = max(abs(a), abs(b)) if scale is None else scale
    return abs(a - b) / s if s > 0 else abs(a - b)


def safe(f, *a):
    try:
        r = f(*a)
        return r
    except Exception:
        return None


def states(prov, n=N_STATES, seed=SEED, margin=True):
    """Random single-phase states: T uniform, p log-uniform, away from saturation and the critical point."""
    rng = np.random.default_rng(seed)
    t0, t1, p0, p1 = prov.bounds
    tc, pc = prov.critical
    if not (np.isfinite(t1) and t1 > t0):          # library reports no usable upper temperature
        t1 = max(2 * tc, t0 + 50)
    if not (np.isfinite(p1) and p1 > p0 > 0):       # library reports no usable pressure range
        p0, p1 = min(1e3, 0.01 * pc), 10 * pc
    out, tries = [], 0
    while len(out) < n and tries < 50 * n:
        tries += 1
        t = rng.uniform(t0, t1)
        p = math.exp(rng.uniform(math.log(p0), math.log(p1)))
        if abs(t / tc - 1) < 0.02 and abs(p / pc - 1) < 0.02:
            continue
        if t < tc and margin:
            lo, hi = safe(prov.psat, t - 0.5), safe(prov.psat, t + 0.5)
            if lo is None or hi is None or (min(lo, hi) * 0.999 <= p <= max(lo, hi) * 1.001):
                continue
        if safe(prov.single, t, p) is None:
            continue
        out.append((t, p))
    return out


def fd(f, x, h):
    """Central difference with Richardson extrapolation; returns (value, error estimate) or None."""
    try:
        d1 = (f(x + h) - f(x - h)) / (2 * h)
        d2 = (f(x + h / 2) - f(x - h / 2)) / h
    except Exception:
        return None
    if not (np.isfinite(d1) and np.isfinite(d2)):
        return None
    return (4 * d2 - d1) / 3, abs(d2 - d1)


def row(identity, state, lhs, rhs, tol, err=0.0, scale=None):
    if lhs is None or rhs is None or not (np.isfinite(lhs) and np.isfinite(rhs)):
        return None
    m = rel(lhs, rhs, scale)
    s = max(abs(lhs), abs(rhs)) if scale is None else scale
    allowed = tol + (FD_K * err / s if s > 0 else 0.0)
    return (identity, state, float(lhs), float(rhs), float(m), float(allowed), bool(m > allowed))


def algebraic(prov, pts):
    rows = []
    for t, p in pts:
        d = safe(prov.single, t, p)
        if d is None:
            rows.append(('D3 state valid earlier now fails', (t, p), 0.0, 0.0, 1.0, 0.5, True))
            continue
        g = d.get
        st = (t, p)
        blocks = [('', d)] + [(k + ':', v) for k, v in d.items() if isinstance(v, dict)]
        for tag, b in blocks:
            q = b.get
            pv = (q('p') if q('p') is not None else p) * q('v') if q('v') is not None else None
            escale = max(abs(x) for x in (q('h'), q('u'), pv, 1.0) if x is not None) if q('h') is not None else None
            if q('h') is not None and q('u') is not None and pv is not None:
                rows.append(row(tag + 'A1 h=u+pv', st, q('h'), q('u') + pv, TOL_ALG, scale=escale))
            if q('g') is not None and q('h') is not None and q('s') is not None:
                rows.append(row(tag + 'A2 g=h-Ts', st, q('g'), q('h') - t * q('s'), TOL_ALG, scale=max(abs(q('h')), abs(t * q('s')), 1.0)))
            if q('a') is not None and q('u') is not None and q('s') is not None:
                rows.append(row(tag + 'A3 a=u-Ts', st, q('a'), q('u') - t * q('s'), TOL_ALG, scale=max(abs(q('u')), abs(t * q('s')), 1.0)))
            if q('cp') is not None and q('cv') is not None and q('R') is not None:
                rows.append(row(tag + 'G1 cp-cv=R', st, q('cp') - q('cv'), q('R'), TOL_ALG))
            if q('w') is not None and q('cp') is not None and q('cv') is not None and q('R') is not None:
                rows.append(row(tag + 'C4 w2=gamma R T (ideal)', st, q('w') ** 2, q('cp') / q('cv') * q('R') * t, TOL_ALG))
        v, cp, cv, al, kt, ks, w = g('v'), g('cp'), g('cv'), g('alpha'), g('kT'), g('ks'), g('w')
        if None not in (cp, cv, v, al, kt):
            rows.append(row('C2 cp-cv=Tv alpha^2/kT', st, cp - cv, t * v * al ** 2 / kt, TOL_ALG, scale=cp))
        if None not in (kt, ks, cp, cv):
            rows.append(row('C3 kT/ks=cp/cv', st, kt / ks, cp / cv, TOL_ALG))
        if None not in (w, v, ks):
            rows.append(row('C4 w^2=v/ks', st, w ** 2, v / ks, TOL_ALG))
        if None not in (g('muJT'), v, al, cp):
            rows.append(row('C5 muJT=v(T alpha-1)/cp', st, g('muJT'), v * (t * al - 1) / cp, TOL_ALG, scale=max(abs(g('muJT')), v / cp)))
        if None not in (g('dhdp_T'), g('muJT'), cp):
            rows.append(row('C6 dhdp_T=-muJT cp', st, g('dhdp_T'), -g('muJT') * cp, TOL_ALG, scale=max(abs(g('dhdp_T')), v)))
        if None not in (g('dhdp_T'), v, al):
            rows.append(row('B7 dhdp_T=v(1-T alpha)', st, g('dhdp_T'), v * (1 - t * al), TOL_ALG, scale=max(abs(g('dhdp_T')), v)))
        if None not in (g('gamma'), w, v):
            rows.append(row('C7 isentropic exponent=w^2/(pv)', st, g('gamma'), w ** 2 / (p * v), TOL_ALG))
        for key, cond in (('cp', cp is not None and cv is not None and not (cp > cv > 0)), ('kT', kt is not None and not kt > 0),
                          ('ks', ks is not None and not ks > 0), ('w', w is not None and not w > 0)):
            present = {'cp': cp is not None and cv is not None, 'kT': kt is not None, 'ks': ks is not None, 'w': w is not None}[key]
            if present:
                rows.append(('C8 sign ' + key, st, 0.0, 0.0, 1.0 if cond else 0.0, 0.5, bool(cond)))
        for ident, label, lhs, rhs in (safe(prov.extra, t, p) or []):
            rows.append(row(f'{ident} {label}', st, lhs, rhs, TOL_ALG))
    return [r for r in rows if r]


def derivative(prov, pts):
    rows = []
    for t, p in pts:
        d = safe(prov.single, t, p)
        if d is None:
            rows.append(('D3 state valid earlier now fails', (t, p), 0.0, 0.0, 1.0, 0.5, True))
            continue
        st = (t, p)
        ht, hp = 1e-3 * t * 0.2, 1e-4 * p

        def at(key, tt=None, pp=None):
            x = prov.single(t if tt is None else tt, p if pp is None else pp)
            return x[key]

        def dT(key):
            return fd(lambda x: at(key, tt=x), t, ht) if d.get(key) is not None else None

        def dP(key):
            return fd(lambda x: at(key, pp=x), p, hp) if d.get(key) is not None else None

        cp, cv, v, s, al, kt = (d.get(k) for k in ('cp', 'cv', 'v', 's', 'alpha', 'kT'))
        for ident, der, ref, scale in (
                ('B1 dh/dT_p=cp', dT('h'), cp, None), ('B2 ds/dT_p=cp/T', dT('s'), None if cp is None else cp / t, None),
                ('B5 dg/dT_p=-s', dT('g'), None if s is None else -s, None), ('B6 dg/dp_T=v', dP('g'), v, None),
                ('C1 alpha=dv/dT_p/v', dT('v'), None if None in (al, v) else al * v, None),
                ('C1 kT=-dv/dp_T/v', dP('v'), None if None in (kt, v) else -kt * v, None)):
            if der is not None and ref is not None:
                rows.append(row(ident, st, der[0], ref, TOL_FD, der[1], scale))
        dsdp, dvdt = dP('s'), dT('v')
        if dsdp is not None and dvdt is not None:
            rows.append(row('B8 Maxwell ds/dp_T=-dv/dT_p', st, dsdp[0], -dvdt[0], TOL_FD, dsdp[1] + dvdt[1]))
        dhdp = dP('h')
        if dhdp is not None and dvdt is not None and v is not None:
            rows.append(row('B7 dh/dp_T=v-T dv/dT_p', st, dhdp[0], v - t * dvdt[0], TOL_FD, dhdp[1] + t * dvdt[1], scale=max(abs(dhdp[0]), v)))
        if dhdp is not None and d.get('dhdp_T') is not None:
            rows.append(row('C6 dhdp_T reported=dh/dp_T', st, d['dhdp_T'], dhdp[0], TOL_FD, dhdp[1], scale=max(abs(dhdp[0]), v or 0)))
        dht = dT('h')
        if d.get('muJT') is not None and dhdp is not None and dht is not None and dht[0] != 0:
            mu = -dhdp[0] / dht[0]                       # (dT/dp)_h = -(dh/dp)_T/(dh/dT)_p
            err = (dhdp[1] + abs(mu) * dht[1]) / abs(dht[0])
            rows.append(row('C5 muJT=(dT/dp)_h', st, d['muJT'], mu, TOL_FD, err, scale=max(abs(mu), (v or 0) / (cp or 1))))
        # constant-volume derivatives through the chain rule: (dX/dT)_v = (dX/dT)_p + (dX/dp)_T (dp/dT)_v, (dp/dT)_v = alpha/kT
        dvdp = dP('v')
        if dvdt is not None and dvdp is not None and dvdp[0] != 0:
            dpdt_v = -dvdt[0] / dvdp[0]
            for key, ref, ident in (('u', cv, 'B3 du/dT_v=cv'), ('s', None if cv is None else cv / t, 'B4 ds/dT_v=cv/T')):
                a, b = dT(key), dP(key)
                if a is not None and b is not None and ref is not None:
                    err = a[1] + abs(dpdt_v) * b[1] + abs(b[0]) * (dvdt[1] / abs(dvdp[0]) + abs(dpdt_v) * dvdp[1] / abs(dvdp[0]))
                    rows.append(row(ident, st, a[0] + b[0] * dpdt_v, ref, TOL_FD, err))
    return [r for r in rows if r]


def roundtrip(prov, pts):
    rows = []
    for t, p in pts:
        d = safe(prov.single, t, p)
        if d is None:
            rows.append(('D3 state valid earlier now fails', (t, p), 0.0, 0.0, 1.0, 0.5, True))
            continue
        st = (t, p)
        rho = 1 / d['v'] if d.get('v') else None
        for pair, a, b in (('ph', p, d.get('h')), ('ps', p, d.get('s')), ('hs', d.get('h'), d.get('s')), ('Trho', t, rho), ('rhou', rho, d.get('u'))):
            if a is None or b is None:
                continue
            try:
                r = prov.flash(pair, a, b)
            except Exception:
                rows.append((f'D1 inverse call refused {pair} (not a flag)', st, 0.0, 0.0, 0.0, 1.0, False))
                continue                                   # refusing an inverse call is allowed
            if r is None:
                continue
            if r == 'error':
                rows.append((f'D1 round trip {pair}', st, 0.0, 0.0, 1.0, 0.5, True))
                continue
            t2, p2 = r
            m = max(rel(t2, t), rel(p2, p))
            rows.append((f'D1 round trip {pair}', st, float(t2), float(t), float(m), 1e-4, bool(m > 1e-4)))
    return rows


def saturation(prov, n=60, seed=SEED):
    rows = []
    rng = np.random.default_rng(seed)
    t0, tc = prov.bounds[0], prov.critical[0]
    for t in rng.uniform(max(t0, 0.45 * tc), 0.98 * tc, n):
        r = safe(prov.sat, t)
        if not r:
            continue
        l, v, ps = r
        st = (float(t), float(ps))
        if l.get('g') is not None and v.get('g') is not None:
            rows.append(row('E1 g_l=g_v', st, l['g'], v['g'], TOL_ALG, scale=max(abs(l['h'] - v['h']), 1.0) if l.get('h') is not None else None))
        der = fd(lambda x: prov.sat(x)[2], t, 1e-3 * t * 0.2)
        if der and None not in (l.get('s'), v.get('s'), l.get('v'), v.get('v')):
            rows.append(row('E2 Clapeyron', st, der[0], (v['s'] - l['s']) / (v['v'] - l['v']), TOL_FD, der[1]))
        for x in rng.uniform(0.02, 0.98, 3):
            m = safe(prov.twophase, t, x)
            if not m:
                continue
            for key in ('h', 's', 'v', 'u'):
                if m.get(key) is not None and l.get(key) is not None and v.get(key) is not None:
                    rows.append(row(f'E3 lever rule {key}', st + (float(x),), m[key], (1 - x) * l[key] + x * v[key], TOL_ALG,
                                    scale=max(abs(v[key] - l[key]), abs(m[key]))))
            if m.get('x') is not None:
                rows.append(row('E3 quality returned', st + (float(x),), m['x'], x, TOL_ALG, scale=1.0))
            if None not in (m.get('h'), m.get('v'), l.get('h'), v.get('h'), l.get('v'), v.get('v')):
                xh = (m['h'] - l['h']) / (v['h'] - l['h'])
                xv = (m['v'] - l['v']) / (v['v'] - l['v'])
                rows.append(row('E4 quality from h and v agree', st + (float(x),), xh, xv, 1e-5, scale=1.0))
        # states inside the dome addressed through (T, p) or (p, h) must report a quality consistent with the lever rule
        q = safe(prov.quality_ph, ps, 0.5 * (l['h'] + v['h'])) if hasattr(prov, 'quality_ph') and l.get('h') is not None else None
        if q is not None:
            rows.append(row('E3 quality from (p,h) at mid-dome', st, q, 0.5, 1e-4, scale=1.0))
    return [r for r in rows if r]


def cross(pa, pb, pts, keys=('v', 'h_rel', 's_rel', 'cp', 'cv', 'w', 'alpha', 'kT', 'ks', 'muJT', 'dhdp_T', 'gamma')):
    """Agreement of two providers for the same fluid. Enthalpy and entropy are compared as differences from a reference state."""
    rows = []
    ref = pts[0]
    ra, rb = pa.single(*ref), pb.single(*ref)
    for t, p in pts[1:]:
        a, b = safe(pa.single, t, p), safe(pb.single, t, p)
        if not a or not b:
            continue
        if rel(a['v'], b['v']) > 0.2:          # different phase reported next to saturation: not a like-for-like state
            continue
        for k in keys:
            if k.endswith('_rel'):
                kk = k[0]
                if None in (a.get(kk), b.get(kk), ra.get(kk), rb.get(kk)):
                    continue
                x, y = a[kk] - ra[kk], b[kk] - rb[kk]
                rows.append(row(f'G2 {pa.name} vs {pb.name}: {kk}', (t, p), x, y, TOL_X1, scale=max(abs(x), abs(y), a['cp'] * 1.0 if kk == 'h' else a['cp'] / t)))
            elif a.get(k) is not None and b.get(k) is not None:
                tol = TOL_X1 if k in ('v', 'cp', 'cv', 'w') else TOL_X2
                sc = None
                if k in ('muJT', 'dhdp_T'):
                    sc = max(abs(a[k]), abs(b[k]), a['v'] / (a['cp'] if k == 'muJT' else 1.0))
                rows.append(row(f'G2 {pa.name} vs {pb.name}: {k}', (t, p), a[k], b[k], tol, scale=sc))
    return [r for r in rows if r]


def summarise(rows):
    """Per identity: states checked, states flagged, median and worst mismatch, one example."""
    out = {}
    for ident, st, lhs, rhs, m, tol, flag in rows:
        o = out.setdefault(ident, {'n': 0, 'flagged': 0, 'mism': [], 'example': None})
        o['n'] += 1
        o['mism'].append(m)
        if flag:
            o['flagged'] += 1
            if o['example'] is None or m > o['example'][3]:
                o['example'] = (st, lhs, rhs, m, tol)
    for o in out.values():
        mm = np.array(o.pop('mism'))
        o['median'], o['max'] = float(np.median(mm)), float(mm.max())
    return out
