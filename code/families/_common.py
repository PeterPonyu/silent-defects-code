"""Shared helpers for the family modules. Pure Python: imported by the harness, the library workers and the reference worker."""
import math


def tool(name, description, properties, required):
    """An OpenAI-style function tool specification."""
    return {'type': 'function', 'function': {'name': name, 'description': description,
                                             'parameters': {'type': 'object', 'properties': properties, 'required': required,
                                                            'additionalProperties': False}}}


def num(description):
    return {'type': 'number', 'description': description}


def bisect(f, lo, hi, tol=1e-10, it=200):
    flo = f(lo)
    for _ in range(it):
        mid = 0.5 * (lo + hi)
        fm = f(mid)
        if (fm > 0) == (flo > 0):
            lo, flo = mid, fm
        else:
            hi = mid
        if hi - lo < tol:
            break
    return 0.5 * (lo + hi)


# ---------------------------------------------------------------- psychrometrics, ASHRAE Handbook Fundamentals (2017), ch. 1, SI
# Independent second implementation for the humid-air families. Ideal-gas mixing, Hyland-Wexler saturation pressure.

def p_ws(t_c):
    """Saturation pressure of water [Pa] over liquid (t >= 0 C) or ice (t < 0 C), Hyland and Wexler (ASHRAE 2017 eqs 5-6)."""
    T = t_c + 273.15
    if t_c >= 0:
        c8, c9, c10, c11, c12, c13 = -5.8002206e3, 1.3914993, -4.8640239e-2, 4.1764768e-5, -1.4452093e-8, 6.5459673
        return math.exp(c8 / T + c9 + c10 * T + c11 * T ** 2 + c12 * T ** 3 + c13 * math.log(T))
    c1, c2, c3, c4, c5, c6, c7 = -5.6745359e3, 6.3925247, -9.677843e-3, 6.2215701e-7, 2.0747825e-9, -9.484024e-13, 4.1635019
    return math.exp(c1 / T + c2 + c3 * T + c4 * T ** 2 + c5 * T ** 3 + c6 * T ** 4 + c7 * math.log(T))


def w_from_pw(pw, p):
    return 0.621945 * pw / (p - pw)


def wetbulb_c(t_c, w, p):
    """Thermodynamic wet-bulb temperature [C] from dry bulb [C], humidity ratio [kg/kg] and pressure [Pa] (ASHRAE 2017 eq. 33/35)."""
    def resid(twb):
        pws = p_ws(twb)
        if pws >= p:
            return 1e9
        ws = w_from_pw(pws, p)
        if twb >= 0:
            w_calc = ((2501.0 - 2.326 * twb) * ws - 1.006 * (t_c - twb)) / (2501.0 + 1.86 * t_c - 4.186 * twb)
        else:
            w_calc = ((2830.0 - 0.24 * twb) * ws - 1.006 * (t_c - twb)) / (2830.0 + 1.86 * t_c - 2.1 * twb)
        return w_calc - w
    hi = t_c
    lo = -60.0
    # the root lies between the dew point and the dry bulb; resid increases with twb
    return bisect(resid, lo, hi, tol=1e-9)


def dewpoint_c(w, p):
    pw = p * w / (0.621945 + w)
    return bisect(lambda t: p_ws(t) - pw, -80.0, 374.0, tol=1e-9)


def humid_air_state(names_values, p):
    """Resolve (T [C], W) from two of: T (C), R (0-1), W, Tdp (C), Twb (C), at pressure p [Pa]."""
    d = dict(names_values)
    t = d.get('T')
    if t is None:
        raise ValueError('the second implementation needs the dry-bulb temperature among the inputs')
    if 'W' in d:
        w = d['W']
    elif 'R' in d:
        w = w_from_pw(d['R'] * p_ws(t), p)
    elif 'Tdp' in d:
        w = w_from_pw(p_ws(d['Tdp']), p)
    elif 'Twb' in d:
        twb = d['Twb']
        ws = w_from_pw(p_ws(twb), p)
        w = ((2501.0 - 2.326 * twb) * ws - 1.006 * (t - twb)) / (2501.0 + 1.86 * t - 4.186 * twb)
    else:
        raise ValueError('unsupported input pair for the second implementation')
    return t, w
