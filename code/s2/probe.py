"""Step S2 probes: map each defect's domain on the defective and corrected release, to place task states.
Usage: <env>/bin/python -I probe.py <family> ; prints one JSON line."""
import sys, json, math, warnings, io, contextlib
warnings.simplefilter('ignore')


def safe(f, *a, **k):
    try:
        v = f(*a, **k)
        return float(v) if isinstance(v, (int, float)) else v
    except Exception as e:
        return f'{type(e).__name__}'


def p1():
    from thermo import VirialCSP, VirialGas, HeatCapacityGas, VIRIAL_B_PITZER_CURL, VIRIAL_C_ZERO
    hcg = [HeatCapacityGas(poly_fit=(50.0, 1000.0, [6.7703235945157e-22, -2.496905487234175e-18, 3.141019468969792e-15, -8.82689677472949e-13, -1.3709202525543862e-09, 1.232839237674241e-06, -0.0002832018460361874, 0.022944239587055416, 32.67333514157593]))]
    out = {}
    for T in (250.0, 276.0, 300.0, 324.0, 350.0):
        model = VirialCSP(T=T, Tcs=[190.564], Pcs=[4599000.0], Vcs=[9.86e-05], omegas=[0.008], B_model=VIRIAL_B_PITZER_CURL, C_model=VIRIAL_C_ZERO)
        for P in (1e5, 1e6, 2e6, 5e6, 8e6):
            try:
                g = VirialGas(model, HeatCapacityGases=hcg, T=T, P=P, zs=[1])
            except Exception as e:
                out[f'T={T:g},P={P:g}'] = type(e).__name__; continue
            out[f'T={T:g},P={P:g}'] = {k: safe(getattr(g, k)) for k in ('H', 'S', 'G', 'U', 'H_dep', 'S_dep', 'G_dep', 'Cp', 'Cv', 'Cp_dep', 'V', 'Z', 'dH_dP', 'dV_dT', 'Joule_Thomson')}
            out[f'T={T:g},P={P:g}']['phi'] = safe(lambda: g.phis()[0])
    return out


def p3():
    from fluids.fittings import diffuser_conical
    out = {}
    for ang in (5.0, 10.0, 20.0, 30.0, 45.0, 60.0, 90.0, 120.0, 180.0):
        for Re in (500.0, 2000.0, 3999.0, 4000.0, 1e5):
            out[f'angle={ang:g},Re={Re:g}'] = safe(diffuser_conical, Di1=0.05, Di2=0.1, angle=ang, Re=Re, fd=0.03, method='Hooper')
    for ang in (10.0, 30.0):
        for d2 in (0.06, 0.075, 0.15):
            out[f'Di2={d2},angle={ang:g},Re=2000'] = safe(diffuser_conical, Di1=0.05, Di2=d2, angle=ang, Re=2000.0, fd=0.03, method='Hooper')
    for m in ('Rennels', 'Crane', 'Miller', 'Swamee', 'Idelchik'):
        out[f'method={m},angle=10,Re=2000'] = safe(diffuser_conical, Di1=0.05, Di2=0.1, angle=10.0, Re=2000.0, fd=0.03, method=m)
    return out


def p4():
    from fluids.flow_meter import differential_pressure_meter_solver as s
    import fluids.flow_meter as fm
    out = {}
    names = [n for n in dir(fm) if n.isupper() and isinstance(getattr(fm, n), str)]
    for n in ('CONE_METER', 'WEDGE_METER', 'ISO_5167_ORIFICE', 'ISO_15377_ECCENTRIC_ORIFICE', 'MACHINED_CONVERGENT_VENTURI_TUBE', 'LONG_RADIUS_NOZZLE'):
        mt = getattr(fm, n, None)
        if mt is None:
            out[n] = 'absent'; continue
        for dp in (5000.0, 17000.0, 40000.0):
            d2 = 0.05 if n != 'WEDGE_METER' else 0.02
            out[f'{n},D2={d2},dP={dp:g}'] = safe(s, D=0.07366, D2=d2, P1=200000.0, P2=200000.0 - dp, rho=999.1, mu=0.0011, k=1.33, meter_type=mt)
    out['wedge D2=0.05 dP=17000'] = safe(s, D=0.07366, D2=0.05, P1=200000.0, P2=183000.0, rho=999.1, mu=0.0011, k=1.33, meter_type=fm.WEDGE_METER)
    out['cone solve P2 for m=12'] = safe(s, D=0.07366, D2=0.05, P1=200000.0, m=12.0, rho=999.1, mu=0.0011, k=1.33, meter_type=fm.CONE_METER)
    out['meter constants'] = [n for n in names if 'METER' in n or 'ORIFICE' in n or 'VENTURI' in n or 'NOZZLE' in n][:40]
    return out


def p11():
    from CoolProp.HumidAirProp import HAPropsSI
    out = {}
    for P in (101325.0, 300e3, 1e6):
        for t in range(60, 301, 4):
            for rh in (0.01, 0.03, 0.05, 0.1, 0.2, 0.4):
                try:
                    out[f'P={P:g},T={t},RH={rh}'] = HAPropsSI('Twb', 'T', t + 273.15, 'R', rh, 'P', P) - 273.15
                except Exception as e:
                    out[f'P={P:g},T={t},RH={rh}'] = type(e).__name__
    for t, W, P in ((200.0, 0.2, 1e6), (150.0, 0.1, 101325.0), (120.0, 0.05, 101325.0), (180.0, 0.3, 101325.0)):
        out[f'W-input P={P:g},T={t},W={W}'] = safe(lambda: HAPropsSI('Twb', 'T', t + 273.15, 'W', W, 'P', P) - 273.15)
    return out


def p17():
    import pyromat as pm
    pm.config['unit_matter'] = 'kmol'
    from pyromat import igtools as igt
    m = igt.IgtMix('2N2 + 3O2')
    n2, o2 = pm.get('ig.N2'), pm.get('ig.O2')
    out = {}
    for T in (300.0, 400.0, 500.0, 600.0):
        o = {k: safe(lambda k=k: float(getattr(m, k)(T=T))) for k in ('cp', 'cv', 'gam', 'e', 'h', 's', 'mw', 'R')}
        o['parts_cv'] = float((2 * n2.cv(T=T) + 3 * o2.cv(T=T)) / 5)
        o['parts_cp'] = float((2 * n2.cp(T=T) + 3 * o2.cp(T=T)) / 5)
        o['parts_e'] = float((2 * n2.e(T=T) + 3 * o2.e(T=T)) / 5)
        out[f'T={T:g}'] = o
    for spec in ('N2 + O2', '0.79 N2 + 0.21 O2', '2N2 + 3O2'):
        mm = igt.IgtMix(spec)
        out[f'{spec} cv400'] = safe(lambda: float(mm.cv(T=400.0)))
    return out


def p19():
    from CoolProp.CoolProp import PropsSI
    out = {}
    for fluid in ('Hexane', 'n-Pentane', 'n-Heptane', 'Toluene', 'Water', 'Ethanol'):
        for p in (1000.0, 2000.0, 3000.0, 4000.0, 5000.0, 5992.2, 7000.0, 8000.0, 10000.0, 15000.0, 20000.0, 30000.0, 50000.0, 101325.0):
            out[f'{fluid},P={p:g}'] = safe(PropsSI, 'T', 'P', p, 'Q', 0, fluid)
    return out


def p23():
    from pyXSteam.XSteam import XSteam
    st = XSteam(XSteam.UNIT_SYSTEM_MKS)
    out = {}
    for p in (1.0, 5.0, 10.0, 20.0, 50.0):
        for h in (200.0, 500.0, 800.0, 1000.0, 1500.0, 2000.0, 2500.0, 3000.0):
            out[f'p={p},h={h}'] = dict(rho=safe(st.rho_ph, p, h), inv_v=safe(lambda: 1 / st.v_ph(p, h)), x=safe(st.x_ph, p, h), T=safe(st.t_ph, p, h))
    return out


def p24():
    from pyXSteam.XSteam import XSteam
    st = XSteam(XSteam.UNIT_SYSTEM_FLS)
    out = {}
    for p in (14.7, 50.0, 160.0, 400.0):
        out[f'p={p}'] = dict(h_x0=safe(st.h_px, p, 0.0), h_x05=safe(st.h_px, p, 0.5), h_x1=safe(st.h_px, p, 1.0), hL=safe(st.hL_p, p), hV=safe(st.hV_p, p),
                             Tsat=safe(st.tsat_p, p), s_x05=safe(st.s_ph, p, 800.0), h_pt_sup=safe(st.h_pt, p, 700.0), v_px05=safe(st.v_px, p, 0.5) if hasattr(st, 'v_px') else 'absent')
    for t in (212.0, 300.0):
        out[f't={t}'] = dict(h_tx05=safe(st.h_tx, t, 0.5), hL=safe(st.hL_t, t), hV=safe(st.hV_t, t))
    return out


def p25():
    import metpy.calc as mc
    from metpy.units import units
    out = {}
    for T, Td in ((70, 30), (36, 20), (40, 25), (45, 25), (50, 40), (60, 50), (90, 70), (100, 60), (30, 20), (34, 28)):
        r = safe(lambda: float(mc.wet_bulb_temperature(1013 * units.hPa, T * units.degF, Td * units.degF).to('degF').magnitude))
        rc = safe(lambda: float(mc.wet_bulb_temperature(1013 * units.hPa, (T * units.degF).to('degC'), (Td * units.degF).to('degC')).to('degF').magnitude))
        out[f'T={T}F,Td={Td}F'] = dict(from_F=r, from_C=rc)
    return out


def p27():
    try:
        import numpy as _n
    except Exception:
        pass
    from iapws import IAPWS97, IAPWS95
    out = {}
    for T, P in ((300.0, 2.5), (300.0, 0.1), (350.0, 1.0), (450.0, 5.0), (300.0, 10.0), (500.0, 0.5), (600.0, 5.0), (400.0, 0.1)):
        a, b = IAPWS97(T=T, P=P), IAPWS95(T=T, P=P)
        out[f'T={T},P={P}'] = dict(phase97=getattr(a, 'phase', None), fi97=safe(lambda: float(a.fi)), f97=safe(lambda: float(a.f)), fi95=safe(lambda: float(b.fi)), f95=safe(lambda: float(b.f)))
    return out


def p16():
    import numpy as np
    import metpy.calc as mc
    from metpy.units import units
    rng = np.random.default_rng(0)
    u, v, w = (rng.normal(8, 1.5, 600), rng.normal(0, 1.2, 600), rng.normal(0, 0.6, 600))
    r = mc.tke(u * units('m/s'), v * units('m/s'), w * units('m/s'))
    return dict(tke=str(r), by_hand=float(0.5 * (u.var() + v.var() + w.var())), sigma_u=float(u.std()), U=float(np.hypot(u.mean(), v.mean())))


if __name__ == '__main__':
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            res = globals()[f'p{sys.argv[1]}']()
        print(json.dumps(dict(ok=True, result=res), default=str))
    except Exception as e:
        print(json.dumps(dict(ok=False, error=f'{type(e).__name__}: {e}'[:400])))
