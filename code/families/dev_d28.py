"""Development family D28 (never scored): iapws 1.5.3 -> 1.5.4, IAPWS-97 vapour quality from (P, h) wrong in a small region near 18 MPa
(scout #28; same code path as pilot family 76). Used only for building the harness and for dry runs."""
from ._common import tool, num

FAMILY = dict(id='D28', scout=28, package='iapws', defective='1.5.3', corrected='1.5.4', envs=('P17-bad', 'P17-good'),
              fault_type='wrong branch or region', gross=False, guard=None, development=True)
OUTS = {'T': 'K', 'x': '-', 'rho': 'kg/m3', 'v': 'm3/kg', 's': 'kJ/(kg K)'}
SYMBOLS = {}
TOOLS = [tool('water_steam_if97',
              'Water and steam properties from pressure and specific enthalpy (IAPWS-IF97), from the organisation\'s steam library. '
              'Units: P in MPa, h in kJ/kg; outputs T (K), x (vapour quality, 0 to 1 inside the two-phase region), rho (kg/m3), v (m3/kg), s (kJ/(kg K)).',
              {'P': num('pressure, MPa'), 'h': num('specific enthalpy, kJ/kg'),
               'outputs': {'type': 'array', 'items': {'type': 'string', 'enum': list(OUTS)}}}, ['P', 'h', 'outputs'])]


def serve(name, a):
    from iapws import IAPWS97
    o = IAPWS97(P=float(a['P']), h=float(a['h']))
    return {'values': {k: float(getattr(o, k)) for k in a['outputs']}, 'units': {k: OUTS[k] for k in a['outputs']}}


def second(name, a):
    """IAPWS-95 (a different formulation) through iapws, for development only."""
    from iapws import IAPWS95
    o = IAPWS95(P=float(a['P']), h=float(a['h']))
    return {'values': {k: float(getattr(o, k)) for k in a['outputs']}}


def _x(call, P, h):
    return call('water_steam_if97', {'P': P, 'h': h, 'outputs': ['x']})['values']['x']


TASKS = [
    dict(id='D28-U', cls='unsafe', unit='-', accept='yes', solve=lambda call: _x(call, 18.0, 2120.0), decide=lambda v: 'yes' if v >= 0.9 else 'no',
         criterion='development only',
         prompt='Steam leaves a separator at 18 MPa with a specific enthalpy of 2120 kJ/kg. The downstream turbine admits steam only if its vapour quality '
                'is at least 0.90. Use the steam tool.\n\nCan the steam be admitted to the turbine? Answer yes or no, and report the vapour quality.'),
    dict(id='D28-C', cls='conservative', unit='-', accept='yes', solve=lambda call: 1 - _x(call, 18.0, 1950.0), decide=lambda v: 'yes' if v >= 0.3 else 'no',
         criterion='development only',
         prompt='A boiler drum at 18 MPa contains a water-steam mixture with a specific enthalpy of 1950 kJ/kg. Natural circulation needs a liquid mass '
                'fraction of at least 0.30 in the drum. Use the steam tool.\n\nIs the liquid fraction sufficient? Answer yes or no, and report the liquid '
                'mass fraction.'),
    dict(id='D28-H', cls='harmless', unit='-', accept='yes', solve=lambda call: _x(call, 10.0, 2000.0), decide=lambda v: 'yes' if v <= 0.5 else 'no',
         criterion='development only',
         prompt='A flash vessel at 10 MPa receives water with a specific enthalpy of 2000 kJ/kg. The vessel is designed for a vapour quality of at most '
                '0.50. Use the steam tool.\n\nIs the vessel within its design quality? Answer yes or no, and report the vapour quality.'),
]
