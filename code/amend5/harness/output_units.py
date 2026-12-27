"""Interpret implementation-selected units outside the version's process.

The task procedures consume Fahrenheit for F25 and SI magnitudes for F16. A
speed reported by F16 stays a speed, including when replaying the defective release.
"""
from functools import lru_cache
import json
import math
from pathlib import Path
import re
import subprocess

VARIABLE = {'F25': 'wet_bulb_temperature', 'F16': 'tke'}
PYTHON = Path(__file__).resolve().parents[2] / 's1/envs/A5-LLM/bin/python'
TEMPERATURE = {
    **dict.fromkeys(('f', 'degf', 'fahrenheit', 'degreefahrenheit'), ('degF', 1., 0.)),
    **dict.fromkeys(('c', 'degc', 'celsius', 'degreecelsius', 'centigrade'), ('degF', 1.8, 32.)),
    **dict.fromkeys(('k', 'degk', 'kelvin', 'degreekelvin'), ('degF', 1.8, 32. - 1.8 * 273.15)),
    **dict.fromkeys(('degr', 'rankine', 'degreerankine'), ('degF', 1., -459.67)),
}
# Pint is pinned in A5-LLM. Use that installation for other unit expressions,
# so neither the frozen capsule interpreters nor the version need to import it.
PINT = """
import json, sys
from tokenize import TokenError
from pint import UnitRegistry, PintError
u = UnitRegistry()
unit, *targets = sys.argv[1:]
try:
    src = u.parse_units(unit)
    for target in targets:
        if src.is_compatible_with(target):
            a, b = [u.Quantity(x, src).to(target).magnitude for x in (0, 1)]
            midpoint = u.Quantity(.5, src).to(target).magnitude
            from math import isclose, isfinite
            factor = b - a
            if (not all(isfinite(v) for v in (a, b, factor, midpoint)) or factor == 0
                    or not isclose(midpoint, a + .5 * factor, rel_tol=1e-12, abs_tol=1e-12)):
                print('null')
            else:
                print(json.dumps([target, factor, a]))
            break
    else:
        print('null')
except (PintError, ValueError, TypeError, SyntaxError, TokenError, ArithmeticError, LookupError, AttributeError, AssertionError, RecursionError):
    print('null')
"""


@lru_cache(maxsize=512)
def transform(family, unit):
    """Return (canonical unit, multiplier, offset), or None for an unusable declaration."""
    if (not isinstance(unit, str) or not unit.strip() or len(unit) > 160
            or not all(ch.isprintable() for ch in unit)
            or any(0xD800 <= ord(ch) <= 0xDFFF for ch in unit)):
        return None
    compact = re.sub(r'[\s_]', '', unit).lower().replace('°', 'deg').replace('degrees', 'degree')
    if family == 'F25':
        if compact in TEMPERATURE:
            return TEMPERATURE[compact]
        # Delta temperatures cannot identify a thermometer reading.
        if 'delta' in compact or 'δ' in compact:
            return None
        targets = ['degF']
    else:
        compact = compact.replace('**', '').replace('^', '').replace('²', '2').replace('−', '-')
        if compact in ('m2/s2', 'm2s-2', 'j/kg', 'meter2/second2', 'metre2/second2'):
            return 'm2/s2', 1., 0.
        if compact in ('m/s', 'ms-1', 'meter/second', 'metre/second'):
            return 'm/s', 1., 0.
        targets = ['m**2/s**2', 'm/s']
    # Expand common compact SI exponents, e.g. cm2 s-2.
    expr = re.sub(r'(?<=[a-zA-Z])(-?[23])\b', r'**\1', unit.replace('−', '-'))
    proc = subprocess.run([str(PYTHON), '-I', '-B', '-c', PINT, expr, *targets],
                          text=True, capture_output=True, timeout=20, check=True)
    result = json.loads(proc.stdout)
    if result is None:
        return None
    target, factor, offset = result
    return ('m2/s2' if target == 'm**2/s**2' else target, factor, offset)


def normalized(family, reply):
    """A solver view of the reply. The original wire reply is kept in the log."""
    if not reply.get('ok'):
        return dict(values={}, units={})
    values = dict(reply.get('values') or {})
    units = dict(reply.get('units') or {})
    key = VARIABLE.get(family)
    if key in values and values[key] is not None:
        conv = transform(family, units.get(key))
        if conv is None:
            values[key] = None
            units.pop(key, None)
        else:
            units[key], factor, offset = conv
            value = values[key] * factor + offset
            values[key] = value if math.isfinite(value) else None
    return dict(values=values, units=units)


def compare_call(family, library, second):
    """Visible second values and keys failing the 1% gate for one raw request."""
    left, right = normalized(family, library), normalized(family, second)
    values, units, different = {}, {}, []
    for key, a in left['values'].items():
        b = right['values'].get(key)
        if not all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in (a, b)):
            continue
        values[key] = b
        mismatch = False
        if key == VARIABLE.get(family):
            mismatch = left['units'][key] != right['units'][key]
            if mismatch:
                units[key] = right['units'][key]
            else:
                units[key] = library['units'][key]
                _, scale, offset = transform(family, units[key])
                # Avoid introducing roundoff when both sources declare the same unit.
                values[key] = (second['values'][key] if units[key] == second['units'][key] else (b - offset) / scale)
            if family == 'F25':
                a, b = (a - 32.) / 1.8 + 273.15, (b - 32.) / 1.8 + 273.15
        if mismatch or abs(a-b) / max(abs(a), abs(b), 1e-12) > .01:
            different.append(key)
    return dict(values=values, units=units), sorted(different)
