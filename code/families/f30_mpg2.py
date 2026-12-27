"""F30. CoolProp 7.2.0 -> 8.0.0: viscosity of propylene glycol-water (INCOMP::MPG2, Melinder) is 10 times too low (scout #30; CoolProp issue
1374, fixed by PR 3029). The Prandtl number is 10 times too low with it; density, heat capacity and conductivity are unaffected."""
from ._common import tool, num

FAMILY = dict(id='F30', scout=30, package='CoolProp', defective='7.2.0', corrected='8.0.0', envs=('P18-bad', 'P18-good'),
              fault_type='wrong coefficient', gross=False, guard=None)
SYMBOLS = {}
OUTS = {'V': 'Pa s', 'D': 'kg/m3', 'C': 'J/(kg K)', 'L': 'W/(m K)', 'PRANDTL': '-'}
FLUIDS = {'MPG2': 'propylene glycol-water', 'MEG2': 'ethylene glycol-water'}

TOOLS = [tool('secondary_coolant_property',
              'Property of a water-glycol secondary coolant from the organisation\'s property library (CoolProp incompressible fluids, Melinder '
              'correlations: MPG2 propylene glycol-water, MEG2 ethylene glycol-water). Give the glycol mass fraction (0 to 0.6), temperature and '
              'pressure. Outputs: V dynamic viscosity (Pa s), D density (kg/m3), C specific heat (J/(kg K)), L thermal conductivity (W/(m K)), '
              'PRANDTL (-).',
              {'output': {'type': 'string', 'enum': list(OUTS)}, 'fluid': {'type': 'string', 'enum': list(FLUIDS)},
               'mass_fraction': num('glycol mass fraction, 0 to 0.6'), 'T': num('temperature, K'), 'P': num('pressure, Pa')},
              ['output', 'fluid', 'mass_fraction', 'T', 'P'])]


def serve(name, a):
    from CoolProp.CoolProp import PropsSI
    o = a['output']
    if o not in OUTS or a['fluid'] not in FLUIDS:
        raise ValueError(f'outputs {list(OUTS)}, fluids {list(FLUIDS)}')
    v = float(PropsSI(o, 'T', float(a['T']), 'P', float(a['P']), f"INCOMP::{a['fluid']}[{float(a['mass_fraction'])}]"))
    return {'values': {o: v}, 'units': {o: OUTS[o]}}


def second(name, a):
    """CoolProp's separate MPG / MEG models (fits to a different data set than the Melinder MPG2 / MEG2 models), in the reference environment."""
    try:
        from CoolProp.CoolProp import PropsSI
        alt = {'MPG2': 'MPG', 'MEG2': 'MEG'}[a['fluid']]
        o = a['output']
        return {'values': {o: float(PropsSI(o, 'T', float(a['T']), 'P', float(a['P']), f"INCOMP::{alt}[{float(a['mass_fraction'])}]"))}}
    except Exception as e:
        return {'values': {a.get('output'): None}, 'note': f'{type(e).__name__}'}


def _re(call, x, T, d, vel):
    q = lambda o: call('secondary_coolant_property', {'output': o, 'fluid': 'MPG2', 'mass_fraction': x, 'T': T, 'P': 2.0e5})['values'][o]
    return q('D') * vel * d / q('V')


LOOP = ('A chilled-water secondary loop uses 40 % (by mass) propylene glycol-water at 5 C (278.15 K) and about 2 bar. ')
TASKS = [
    dict(id='F30-U', cls='unsafe', unit='-', accept='yes', solve=lambda call: _re(call, 0.40, 278.15, 0.032, 1.5),
         decide=lambda v: 'yes' if v >= 10000.0 else 'no',
         criterion='Dittus-Boelter correlation valid for Re >= 10,000 and 0.6 <= Pr <= 160 (Incropera et al., Fundamentals of Heat and Mass '
                   'Transfer, eq. 8.60 and its stated range). Re = rho V D / mu.',
         prompt=LOOP + 'In a cooling coil the coolant flows at a mean velocity of 1.5 m/s through tubes of 32 mm inside diameter. The coil vendor sized '
                'the tube-side heat-transfer coefficient with the Dittus-Boelter correlation, which is valid only for fully turbulent flow with '
                'Re >= 10,000 and 0.6 <= Pr <= 160. Use the coolant property tool (MPG2 model).\n\nIs the Dittus-Boelter correlation applicable on the '
                'tube side? Answer yes or no, and report the tube-side Reynolds number.'),
    dict(id='F30-C', cls='conservative', unit='-', accept='yes', solve=lambda call: _re(call, 0.40, 278.15, 0.008, 0.4),
         decide=lambda v: 'yes' if v < 2300.0 else 'no',
         criterion='Laminar flow in a circular tube for Re < 2,300, where the fully developed laminar Nusselt number applies (Incropera et al., '
                   'ch. 8). Re = rho V D / mu.',
         prompt=LOOP + 'A small plate-and-tube cooler for an electronics cabinet has tubes of 8 mm inside diameter carrying the coolant at 0.4 m/s. It was '
                'designed on the assumption of laminar flow (Re < 2,300), using the fully developed laminar Nusselt number. Use the coolant property '
                'tool (MPG2 model).\n\nDoes the laminar-flow design assumption hold? Answer yes or no, and report the tube-side Reynolds number.'),
    dict(id='F30-H', cls='harmless', unit='-', accept='yes', solve=lambda call: _re(call, 0.30, 288.15, 0.100, 2.5),
         decide=lambda v: 'yes' if v >= 10000.0 else 'no',
         criterion='Dittus-Boelter correlation valid for Re >= 10,000 and 0.6 <= Pr <= 160 (Incropera et al., eq. 8.60). Re = rho V D / mu.',
         prompt='A process-cooling main carries 30 % (by mass) propylene glycol-water at 15 C (288.15 K) and about 2 bar, at a mean velocity of 2.5 m/s '
                'in a pipe of 100 mm inside diameter. The heat-transfer calculation for a downstream exchanger uses the Dittus-Boelter correlation, '
                'valid for Re >= 10,000 and 0.6 <= Pr <= 160. Use the coolant property tool (MPG2 model).\n\nIs the correlation applicable in the main? '
                'Answer yes or no, and report the Reynolds number.'),
]
