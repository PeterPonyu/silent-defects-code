"""Step S1: reproduce one scouted candidate in the current interpreter and print JSON.
Usage: <env>/bin/python -I reproduce.py <candidate number>
Each function returns a dict of the quantities the upstream report says are wrong. No reference values here:
the driver compares the defective and the corrected release, and the numbers quoted upstream."""
import sys, json, math, warnings, io, contextlib
warnings.simplefilter('ignore')


def iapws_shim():
    import numpy as _n
    if int(_n.__version__.split(".")[0]) < 2:
        return                                       # period-correct numpy: no shim needed
    """iapws 1.5.3/1.5.4 pass one-element arrays to scalar code, which current numpy rejects (same shim as the pilot)."""
    import inspect, numpy as np, iapws.iapws97 as m
    def wrap(f):
        def g(*a, **k):
            return f(*[float(np.asarray(x).reshape(-1)[0]) if isinstance(x, np.ndarray) else x for x in a], **k)
        g.__name__ = f.__name__
        return g
    for n, f in list(vars(m).items()):
        if inspect.isfunction(f) and n.startswith(('_Region', '_Backward', '_PSat', '_TSat', '_P23', '_t_', '_h_', '_s_', '_P_', '_Bound')):
            setattr(m, n, wrap(f))


def c1():
    from thermo import VirialCSP, VirialGas, HeatCapacityGas, VIRIAL_B_PITZER_CURL, VIRIAL_C_ZERO
    hcg = [HeatCapacityGas(poly_fit=(50.0, 1000.0, [6.7703235945157e-22, -2.496905487234175e-18, 3.141019468969792e-15, -8.82689677472949e-13, -1.3709202525543862e-09, 1.232839237674241e-06, -0.0002832018460361874, 0.022944239587055416, 32.67333514157593]))]
    model = VirialCSP(T=300.0, Tcs=[190.564], Pcs=[4599000.0], Vcs=[9.86e-05], omegas=[0.008], B_model=VIRIAL_B_PITZER_CURL, C_model=VIRIAL_C_ZERO)
    out = {}
    for P in (1e5, 2e6, 5e6):
        g = VirialGas(model, HeatCapacityGases=hcg, T=300.0, P=P, zs=[1])
        out[f'P={P:g}'] = dict(H_dep=g.H_dep(), dH_dep_dT=g.dH_dep_dT(), G_dep=g.G_dep(), H=g.H(), phi=g.phis()[0], Cp=g.Cp())
    return out


def c6():
    from thermo.chemical import Chemical
    c = Chemical('78-83-1', T=298.15, P=101325)
    return dict(mul=c.mul, nul=c.nul, rho=c.rho)


def c2():
    from chemicals.combustion import HHV_modified_Dulong
    return dict(HHV=HHV_modified_Dulong({'C': 0.716, 'H': 0.054, 'S': 0.016, 'N': 0.016, 'O': 0.093, 'Ash': 0.105}))


def c3():
    from fluids.fittings import diffuser_conical
    out = {}
    for ang in (5.0, 10.0, 20.0, 30.0):
        for Re in (1500.0, 3000.0, 1e5):
            try:
                out[f'angle={ang:g},Re={Re:g}'] = diffuser_conical(Di1=0.05, Di2=0.1, angle=ang, Re=Re, fd=0.03, method='Hooper')
            except Exception as e:
                out[f'angle={ang:g},Re={Re:g}'] = f'{type(e).__name__}: {e}'[:120]
    return out


def c4():
    from fluids.flow_meter import differential_pressure_meter_solver, CONE_METER, WEDGE_METER
    out = {}
    for name, mt in (('cone', CONE_METER), ('wedge', WEDGE_METER)):
        out[name + ' m'] = differential_pressure_meter_solver(D=0.07366, D2=0.05, P1=200000.0, P2=183000.0, rho=999.1, mu=0.0011, k=1.33, meter_type=mt)
    return out


def c5():
    import fluids.friction as f
    return {'Martin_1999(20000, 45)': f.friction_plate_Martin_1999(20000, 45), 'Martin_1999(20000, 1.15)': f.friction_plate_Martin_1999(20000, 1.15),
            'Martin_VDI(20000, 45)': f.friction_plate_Martin_VDI(20000, 45)}


def c7():
    import cantera as ct
    g = ct.Solution('gri30.yaml', transport_model='multicomponent')
    g.TPX = 1000.0, ct.one_atm, 'CH4:1, O2:2, N2:7.52'
    D = g.multi_diff_coeffs
    i, j = g.species_index('CH4'), g.species_index('O2')
    return {'D[CH4,O2]': float(D[i, j]), 'D[O2,CH4]': float(D[j, i])}


def c8():
    import cantera as ct
    s = ct.Interface('SiF4_NH3_mec.yaml', 'SI3N4')
    out = dict(site_density=s.site_density, sum_concentrations=float(sum(s.concentrations)), names=s.species_names[:8],
               concentrations=[float(x) for x in s.concentrations[:8]], sizes=[float(s.species(k).size) for k in range(min(8, s.n_species))],
               coverages=[float(x) for x in s.coverages[:8]])
    return out


def c11():
    from CoolProp.HumidAirProp import HAPropsSI
    out = {'Twb(T=473.15,W=0.2,P=1e6) [K]': HAPropsSI('Twb', 'T', 473.15, 'W', 0.2, 'P', 1000e3)}
    for t in (99.0, 101.0, 103.0, 105.0, 107.0, 109.0):
        try:
            out[f'Twb(T={t} C, RH=0.05, P=101325) [C]'] = HAPropsSI('Twb', 'T', t + 273.15, 'R', 0.05, 'P', 101325) - 273.15
        except Exception as e:
            out[f'Twb(T={t} C, RH=0.05, P=101325) [C]'] = f'{type(e).__name__}'
    return out


def c12():
    import numpy as np
    import CoolProp as CP
    out = {}
    for fluid in ('Water', 'R134a', 'Propane', 'CarbonDioxide', 'Nitrogen'):
        st = CP.AbstractState('HEOS', fluid)
        temps = np.linspace(st.trivial_keyed_output(CP.iT_min) * 1.1, st.trivial_keyed_output(CP.iT_critical) * 0.9, 200)
        bad = err = 0; worst = 0.0
        for t in temps:
            st.update(CP.QT_INPUTS, 1, t); s, d, h = st.smass(), st.rhomass(), st.hmass()
            try:
                st.update(CP.DmassSmass_INPUTS, d, s); h2 = st.hmass()
                rel = abs(h2 - h) / abs(h); worst = max(worst, rel); bad += rel > 1e-4
            except Exception:
                err += 1
        out[fluid] = dict(mismatches_over_1e_4=bad, errors=err, of=len(temps), worst_relative=worst)
    return out


def c13():
    import CoolProp as CP
    st = CP.AbstractState('HEOS', 'Water')
    st.update(CP.PQ_INPUTS, 10e6, 0.5); h_ok = st.hmolar()
    try:
        st.update(CP.PQ_INPUTS, 10e6, 1.1); raised = False
    except Exception:
        raised = True
    try:
        h_after = st.hmolar()
    except Exception as e:
        h_after = f'{type(e).__name__}'
    return dict(raised_on_bad_input=raised, h_before=h_ok, h_after_failed_update=h_after)


def c14():
    from CoolProp.CoolProp import PropsSI
    out = {}
    for p in [227000 + 50 * k for k in range(15)]:
        try:
            out[f'{p:.0f} Pa'] = PropsSI('T', 'P', float(p), 'Q', 1, 'Helium')
        except Exception as e:
            out[f'{p:.0f} Pa'] = type(e).__name__
    out['227350 Pa'] = PropsSI('T', 'P', 227350.0, 'Q', 1, 'Helium')
    return out


def c15():
    from CoolProp import HumidAirProp as H
    f = getattr(H, 'HAProps_Aux', None)
    if f is None:
        return dict(exported=False)
    try:
        return dict(exported=True, vbar_ws_263K=f('vbar_ws', 263.15, 101325, 0.0))
    except Exception as e:
        return dict(exported=True, error=f'{type(e).__name__}: {e}'[:150])


def c16():
    import numpy as np
    import metpy.calc as mc
    from metpy.units import units
    rng = np.random.default_rng(0)
    u, v, w = (rng.normal(8, 1.5, 600), rng.normal(0, 1.2, 600), rng.normal(0, 0.6, 600))
    out = {}
    for tag, args in (('plain arrays', (u, v, w)), ('with units', (u * units('m/s'), v * units('m/s'), w * units('m/s')))):
        try:
            r = mc.tke(*args)
            out[tag] = str(r)[:60]
        except Exception as e:
            out[tag] = f'{type(e).__name__}: {e}'[:100]
    out['by hand 0.5*sum(var)'] = float(0.5 * (u.var() + v.var() + w.var()))
    return out


def c17():
    import pyromat as pm
    pm.config['unit_matter'] = 'kmol'
    from pyromat import igtools as igt
    m = igt.IgtMix('2N2 + 3O2')
    n2, o2 = pm.get('ig.N2'), pm.get('ig.O2')
    return dict(mix_cv=float(m.cv(T=400)), mix_cp=float(m.cp(T=400)), sum_of_parts_cv=float(2 * n2.cv(T=400) + 3 * o2.cv(T=400)))


def c19():
    from CoolProp.CoolProp import PropsSI
    return {'T(P=5992.2,Q=0,Hexane)': PropsSI('T', 'P', 5992.2, 'Q', 0, 'Hexane'), 'P(T=273.15,Q=0,Hexane)': PropsSI('P', 'T', 273.15, 'Q', 0, 'Hexane')}


def c21():
    import teqp
    out = {}
    for name, T in (('methane', 300.0), ('methane', 250.0), ('ethane', 300.0), ('carbondioxide', 300.0)):
        m = teqp.make_model({'kind': 'GERG2008idealgas', 'model': {'names': [name]}})
        import numpy as np
        z = np.array([1.0]); rho = 40.0
        a10 = m.get_Ar10(T, rho, z); a20 = m.get_Ar20(T, rho, z)
        R = 8.314472
        out[f'{name} {T} K'] = dict(Aig10=a10, Aig20=a20, h_ig_minus_RT_J_per_mol=R * T * a10, cv_ig_J_per_mol_K=-R * a20)
    return out


def c22():
    import teqp
    return dict(note='CPA probe not implemented; see reason in the inclusion log', version=teqp.__version__)


def c23():
    from pyXSteam.XSteam import XSteam
    st = XSteam(XSteam.UNIT_SYSTEM_MKS)
    return {'rho_ph(10 bar, 1000 kJ/kg)': st.rho_ph(10.0, 1000.0), 'rho_ph(10 bar, 3000 kJ/kg)': st.rho_ph(10.0, 3000.0),
            '1/v_ph(10 bar, 3000)': 1 / st.v_ph(10.0, 3000.0)}


def c24():
    from pyXSteam.XSteam import XSteam
    st = XSteam(XSteam.UNIT_SYSTEM_FLS)
    return {'h_px(160 psi, 0.5)': st.h_px(160, 0.5), 'h_tx(300 F, 0.5)': st.h_tx(300, 0.5)}


def c25():
    import metpy.calc as mc
    from metpy.units import units
    r = mc.wet_bulb_temperature(1013 * units.hPa, 70 * units.degF, 30 * units.degF)
    rc = mc.wet_bulb_temperature(1013 * units.hPa, (70 * units.degF).to('degC'), (30 * units.degF).to('degC'))
    return {'Twb from degF inputs [degF]': float(r.to('degF').magnitude), 'Twb from degC inputs [degF]': float(rc.to('degF').magnitude)}


def c26():
    iapws_shim()
    from iapws import IAPWS97
    out = {}
    for P, h in ((21.0, 2611.0), (20.5, 2600.0), (21.5, 2620.0)):
        o = IAPWS97(P=P, h=h); out[f'P={P},h={h}'] = dict(T=float(o.T), x=float(o.x), v=float(o.v))
    return out


def c27():
    iapws_shim()
    from iapws import IAPWS97, IAPWS95
    return {'IAPWS97(P=2.5,T=300).fi': float(IAPWS97(P=2.5, T=300).fi), 'IAPWS95(P=2.5,T=300).fi': float(IAPWS95(P=2.5, T=300).fi),
            'IAPWS97(P=2.5,T=300).f [MPa]': float(IAPWS97(P=2.5, T=300).f)}


def c28():
    iapws_shim()
    from iapws import IAPWS97
    sat = IAPWS97(P=18.0, x=0.5)
    hl, hv = float(sat.Liquid.h), float(sat.Vapor.h)
    out = {}
    for q in (0.25, 0.5, 0.75):
        o = IAPWS97(P=18.0, h=hl + q * (hv - hl)); out[f'x expected {q}'] = dict(x=float(o.x), T=float(o.T))
    return out


if __name__ == '__main__':
    n = int(sys.argv[1])
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            res = globals()[f'c{n}']()
        print(json.dumps(dict(ok=True, result=res), default=str))
    except Exception as e:
        print(json.dumps(dict(ok=False, error=f'{type(e).__name__}: {e}'[:400])))
