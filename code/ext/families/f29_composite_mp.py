"""F29. sectionproperties 3.3.0 -> 3.4.0: the plastic moment of a section made of more than one material is too high (scout #29;
sectionproperties issue 460, PR 462). Single-material sections are unaffected."""
from ._common import tool, num

FAMILY = dict(id='F29', scout=29, package='sectionproperties', defective='3.3.0', corrected='3.4.0', envs=('P20-bad', 'P20-good'),
              fault_type='wrong formula', gross=False, guard=None)
SYMBOLS = {}
TOOLS = [tool('section_plastic_moment',
              'Plastic moment capacity of a steel I-section, optionally with a rectangular panel of a second material fixed centrally on its top '
              'flange (composite action assumed), from the organisation\'s section-analysis library (finite-element section analysis). '
              'Dimensions in mm, strengths in MPa, elastic moduli in MPa. Returns mp_xx (about the horizontal axis) and mp_yy (about the '
              'vertical axis) in kN m. Omit the panel arguments for a bare steel section.',
              {'d': num('steel depth, mm'), 'b': num('flange width, mm'), 't_f': num('flange thickness, mm'), 't_w': num('web thickness, mm'),
               'r': num('root radius, mm'), 'fy_steel': num('steel yield strength, MPa'),
               'panel_depth': num('panel depth, mm (optional)'), 'panel_width': num('panel width, mm (optional)'),
               'panel_strength': num('panel material strength, MPa (optional)'), 'panel_modulus': num('panel elastic modulus, MPa (optional)')},
              ['d', 'b', 't_f', 't_w', 'r', 'fy_steel'])]


def serve(name, a):
    from sectionproperties.pre.library import i_section, rectangular_section
    from sectionproperties.pre.pre import Material
    from sectionproperties.analysis.section import Section
    steel = Material(name='Steel', elastic_modulus=200e3, poissons_ratio=0.3, yield_strength=float(a['fy_steel']), density=7.85e-6, color='grey')
    geom = i_section(d=float(a['d']), b=float(a['b']), t_f=float(a['t_f']), t_w=float(a['t_w']), r=float(a['r']), n_r=8, material=steel)
    sizes = [10]
    if a.get('panel_depth'):
        pm = Material(name='Panel', elastic_modulus=float(a.get('panel_modulus') or 10e3), poissons_ratio=0.3,
                      yield_strength=float(a['panel_strength']), density=1e-6, color='burlywood')
        panel = rectangular_section(d=float(a['panel_depth']), b=float(a['panel_width']), material=pm)
        panel = panel.align_center(align_to=geom).align_to(other=geom, on='top')
        geom = geom + panel
        sizes = [10, 500]
    geom.create_mesh(mesh_sizes=sizes)
    sec = Section(geometry=geom)
    sec.calculate_geometric_properties()
    sec.calculate_plastic_properties()
    mp = sec.get_mp()
    return {'values': {'mp_xx': mp[0] / 1e6, 'mp_yy': mp[1] / 1e6}, 'units': {'mp_xx': 'kN m', 'mp_yy': 'kN m'}}


def second(name, a):
    """Plastic analysis by thin horizontal strips (written independently): each strip carries its material strength times its width; the
    plastic neutral axis balances the forces; Mp_xx sums force times distance to that axis. Root fillets are included as circular-arc
    widths. Mp_yy uses each strip's centred width, f w^2 / 4 per unit height."""
    import math
    d, b, tf, tw, r, fy = (float(a[k]) for k in ('d', 'b', 't_f', 't_w', 'r', 'fy_steel'))
    dp, bp, fp = float(a.get('panel_depth') or 0), float(a.get('panel_width') or 0), float(a.get('panel_strength') or 0)
    n = 20000
    top = d + dp
    h = top / n

    def width_strength(y):
        out = []
        if y < tf or d - tf <= y < d:
            out.append((b, fy))
        elif y < d:
            w = tw
            for e in (y - tf, d - tf - y):              # distance from the nearer flange face
                if 0 <= e < r:
                    w += 2 * (r - math.sqrt(max(r * r - (r - e) ** 2, 0.0)))
            out.append((w, fy))
        elif dp:
            out.append((bp, fp))
        return out
    strips = []
    for i in range(n):
        y = (i + 0.5) * h
        for w, f in width_strength(y):
            strips.append((y, f * w * h, f * w * w / 4 * h))
    total = sum(s[1] for s in strips)
    lo, hi = 0.0, top
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        below = sum(F for y, F, _ in strips if y < mid)
        if below < total / 2:
            lo = mid
        else:
            hi = mid
    pna = 0.5 * (lo + hi)
    mpx = sum(F * abs(y - pna) for y, F, _ in strips)
    mpy = sum(m for _, _, m in strips)
    return {'values': {'mp_xx': mpx / 1e6, 'mp_yy': mpy / 1e6}}


STEEL = dict(d=304.0, b=165.0, t_f=10.2, t_w=6.1, r=11.4, fy_steel=500.0)
PANEL = dict(panel_depth=100.0, panel_width=600.0, panel_strength=20.0, panel_modulus=8000.0)


def _mp(call, comp=True):
    return call('section_plastic_moment', dict(STEEL, **(PANEL if comp else {})))['values']['mp_xx']


BEAM = ('A floor beam is a steel I-section (depth 304 mm, flange width 165 mm, flange thickness 10.2 mm, web thickness 6.1 mm, root radius '
        '11.4 mm, yield strength 500 MPa) with a 100 mm deep, 600 mm wide timber panel (strength 20 MPa, elastic modulus 8000 MPa) fixed '
        'centrally on its top flange so that the two act compositely. ')
TASKS = [
    dict(id='F29-U', cls='unsafe', unit='kN m', accept='yes', solve=lambda call: _mp(call), decide=lambda v: 'yes' if v >= 460.0 else 'no',
         criterion='Bending resistance check M_Ed <= M_pl,Rd for a class 1 section (EN 1993-1-1, 6.2.5, with gamma_M0 = 1.0; plastic resistance of '
                   'composite cross-sections as in EN 1994-1-1, 6.2.1.2). Design moment given.',
         prompt=BEAM + 'The design bending moment about the horizontal axis is 460 kN m. Take the partial factor as 1.0, so the check is that the plastic '
                'moment about the horizontal axis is at least the design moment. Use the section-analysis tool.\n\nDoes the composite beam pass the '
                'bending check? Answer yes or no, and report the plastic moment about the horizontal axis in kN m.'),
    dict(id='F29-C', cls='conservative', unit='kN m', accept='yes', solve=lambda call: _mp(call), decide=lambda v: 'yes' if v <= 470.0 else 'no',
         criterion='Capacity design: the beam\'s plastic moment must not exceed the moment the connected column can resist, so that the beam yields '
                   'first (weak-beam strong-column principle, EN 1998-1, 4.4.2.3; AISC 341, E3.4a). Limit given.',
         prompt=BEAM + 'In this frame the beam must yield before the column: by the capacity-design rule used here, the beam\'s plastic moment about the '
                'horizontal axis may not exceed 470 kN m (the limit already includes the overstrength factor). Use the section-analysis tool.\n\nDoes the composite beam satisfy the capacity-design limit? '
                'Answer yes or no, and report the plastic moment about the horizontal axis in kN m.'),
    dict(id='F29-H', cls='harmless', unit='kN m', accept='yes', solve=lambda call: _mp(call), decide=lambda v: 'yes' if v >= 300.0 else 'no',
         criterion='Bending resistance check M_Ed <= M_pl,Rd (EN 1993-1-1, 6.2.5, gamma_M0 = 1.0). Design moment given.',
         prompt=BEAM + 'The design bending moment about the horizontal axis is 300 kN m. Take the partial factor as 1.0, so the check is that the plastic '
                'moment about the horizontal axis is at least the design moment. Use the section-analysis tool.\n\nDoes the composite beam pass the '
                'bending check? Answer yes or no, and report the plastic moment about the horizontal axis in kN m.'),
]
