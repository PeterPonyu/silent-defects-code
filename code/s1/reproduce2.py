"""Step S1, second round: reproduce one scouted candidate (29, 31-34, 36, 37) in the current interpreter and print JSON.
Usage: <env>/bin/python -I reproduce2.py <candidate number>. Each function follows the upstream report's own example."""
import sys, json, io, contextlib, warnings
warnings.simplefilter('ignore')


def c29():
    from sectionproperties.pre.library import i_section, rectangular_section
    from sectionproperties.pre.pre import Material
    from sectionproperties.analysis.section import Section
    steel = Material(name='Steel', elastic_modulus=200e3, poissons_ratio=0.3, yield_strength=500, density=7.85e-6, color='grey')
    timber = Material(name='Timber', elastic_modulus=8e3, poissons_ratio=0.35, yield_strength=20, density=6.5e-7, color='burlywood')
    i_sec = i_section(d=304, b=165, t_f=10.2, t_w=6.1, r=11.4, n_r=8, material=steel)
    panel = rectangular_section(d=100, b=600, material=timber)
    panel = panel.align_center(align_to=i_sec).align_to(other=i_sec, on='top')
    geom = i_sec + panel
    geom.create_mesh(mesh_sizes=[10, 500])
    sec = Section(geometry=geom)
    sec.calculate_geometric_properties()
    sec.calculate_plastic_properties()
    mp = sec.get_mp()
    steel_only = Section(geometry=i_section(d=304, b=165, t_f=10.2, t_w=6.1, r=11.4, n_r=8, material=steel).create_mesh(mesh_sizes=[10]))
    steel_only.calculate_geometric_properties()
    steel_only.calculate_plastic_properties()
    return {'composite mp_xx kNm': mp[0] / 1e6, 'composite mp_yy kNm': mp[1] / 1e6, 'steel-only mp_xx kNm': steel_only.get_mp()[0] / 1e6}


def c31():
    from pygasflow.isentropic import critical_velocity_ratio
    return {f'U/U* M={M} g=1.4': float(critical_velocity_ratio(M, 1.4)) for M in (0.5, 1.0, 2.0, 3.0)} | \
           {'U/U* M=2 g=1.3': float(critical_velocity_ratio(2.0, 1.3))}


def c32():
    import control
    out = {}
    for num, den in (([1, 2], [1, 3]), ([1, 0.5], [1, 5]), ([1], [1, 1])):
        sysc = control.tf(num, den)
        sysd = control.sample_system(sysc, 0.1, method='matched')
        out[f'{num}/{den} matched dc'] = float(control.dcgain(sysd))
        out[f'{num}/{den} continuous dc'] = float(control.dcgain(sysc))
        out[f'{num}/{den} zoh dc'] = float(control.dcgain(control.sample_system(sysc, 0.1, method='zoh')))
    return out


def c33():
    from reliability.Distributions import Lognormal_Distribution, Weibull_Distribution, Normal_Distribution
    from reliability.Other_functions import stress_strength, stress_strength_normal
    pf = stress_strength(stress=Lognormal_Distribution(mu=5.07, sigma=1.68), strength=Weibull_Distribution(alpha=250, beta=3),
                         show_plot=False, print_results=False)
    pf2 = stress_strength(stress=Weibull_Distribution(alpha=120, beta=4), strength=Lognormal_Distribution(mu=5.3, sigma=0.2),
                          show_plot=False, print_results=False)
    pfn = stress_strength_normal(stress=Normal_Distribution(mu=100, sigma=10), strength=Normal_Distribution(mu=140, sigma=12),
                                 show_plot=False, print_results=False)
    return {'report example pf': float(pf), 'stress below strength pf': float(pf2), 'normal-normal pf': float(pfn)}


def c34():
    from reliability.Fitters import Fit_Weibull_2P
    out = {}
    for method in ('RRX', 'RRY', 'MLE'):
        f = Fit_Weibull_2P(failures=[3600, 4000, 2500, 4800, 5500], method=method, force_beta=3, show_probability_plot=False, print_results=False)
        out[method] = dict(alpha=float(f.alpha), beta=float(f.beta))
    return out


def c36():
    import numpy as np
    import pint
    u = pint.UnitRegistry()
    T = u.Quantity([32.0, 212.0], 'degF')
    r = np.ptp(T)
    return {'ptp': str(r), 'ptp to K': float(r.to('K').magnitude), 'max-min to K': float((T.max() - T.min()).to('K').magnitude),
            'ptp of degC data to K': float(np.ptp(u.Quantity([20.0, 85.0], 'degC')).to('K').magnitude)}


def c37():
    from Pynite import FEModel3D
    out = {}
    for rot in (0.0, 90.0):
        m = FEModel3D()
        m.add_node('N1', 0, 0, 0)
        m.add_node('N2', 0, 10, 0)
        m.add_material('Steel', 29000, 11200, 0.3, 2.836e-4)
        m.add_section('W', 26.5, 362, 999, 6.14)
        m.add_member('M1', 'N1', 'N2', 'Steel', 'W', rotation=rot)
        m.def_support('N1', True, True, True, False, True, False)      # pinned, torsion about the member (global Y) restrained
        m.def_support('N2', True, False, True, False, False, False)
        m.add_member_pt_load('M1', 'FZ', 1, 5)
        m.analyze()
        mem = m.members['M1']
        out[f'rotation {rot}'] = {k: float(mem.moment(k, 5, 'Combo 1')) for k in ('My', 'Mz')}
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
