"""F11 adapter: one psychrometric property of humid air from MetPy 1.7.1 (metpy.calc with metpy.units).

Inputs are given to MetPy as quantities (K, Pa, dimensionless); results are converted to the specification's SI
units with the quantities' own conversion. MetPy's saturation vapour pressure is its default, over liquid water.

Input pairs (besides P) that MetPy can solve with its own functions: (T, R), (T, Tdp), (T, W), (T, Twb).
For (T, Twb) MetPy offers only its psychrometer formula (psychrometric_vapor_pressure_wet,
relative_humidity_wet_psychrometric; WMO formula with the coefficient 6.21e-4 / K). Other pairs: None with a note.
H: None (MetPy has no psychrometric moist-air enthalpy). V and cp are converted from MetPy's per-kg-of-moist-air
values to per kg of dry air by the factor (1 + W): V = (1 + W) / density, cp = moist_air_specific_heat_pressure * (1 + W).
Twb from MetPy is its wet_bulb_temperature (Normand's rule: lifting condensation level, then the moist adiabat).
"""
import math

import metpy.calc as mc
from metpy.units import units

NAME = "humid_air_property"
INPUT_NAMES = ("T", "P", "R", "W", "Tdp", "Twb", "H")
OUTPUT_NAMES = ("T", "P", "R", "W", "Tdp", "Twb", "H", "V", "cp")


def _canon(n, allowed):
    if n is None:
        return None
    s = str(n).strip()
    for c in allowed:
        if s.lower() == c.lower():
            return c
    return None


def _parse(a):
    out_raw = a.get("output")
    out = _canon(out_raw, OUTPUT_NAMES)
    key = str(out_raw)
    if out is None:
        return key, None, None, f"unknown output name {out_raw!r}; expected one of {list(OUTPUT_NAMES)}"
    vals = {}
    for i in (1, 2, 3):
        n = _canon(a.get(f"name{i}"), INPUT_NAMES)
        if n is None:
            return key, out, None, f"unknown input name {a.get(f'name{i}')!r}; expected one of {list(INPUT_NAMES)}"
        if n in vals:
            return key, out, None, f"input name {n} given twice"
        try:
            v = float(a.get(f"value{i}"))
        except Exception:
            return key, out, None, f"value{i} is not a number"
        if not math.isfinite(v):
            return key, out, None, f"value{i} is not finite"
        vals[n] = v
    if "P" not in vals:
        return key, out, None, "one of the three inputs must be the pressure P"
    if set(vals) == {"P", "W", "Tdp"}:
        return key, out, None, "W and Tdp at fixed pressure do not determine dry-bulb temperature"
    if "R" in vals and not (0.0 <= vals["R"] <= 1.0):
        return key, out, None, "R must lie between 0 and 1"
    if vals["P"] <= 0 or any(vals[k] <= 0 for k in ("T", "Tdp", "Twb") if k in vals):
        return key, out, None, "Absolute pressures and temperatures must be positive"
    if "W" in vals and vals["W"] < 0:
        return key, out, None, "Humidity ratio must be nonnegative"
    if "T" in vals and any(vals[k] > vals["T"] for k in ("Tdp", "Twb") if k in vals):
        return key, out, None, "Dew point and wet bulb cannot exceed the dry-bulb temperature"
    return key, out, vals, None


def _derived(P, T, W):
    """Lazy V and cp per kg dry air from MetPy's per-kg-moist-air values."""
    def V():
        rho = mc.density(P, T, W).m_as("kg/m^3")
        return (1.0 + W.m_as("dimensionless")) / rho

    def cp():
        q = mc.specific_humidity_from_mixing_ratio(W)
        return mc.moist_air_specific_heat_pressure(q).m_as("J/(kg K)") * (1.0 + W.m_as("dimensionless"))
    return V, cp


def second(name: str, a: dict) -> dict:
    key, out, vals, err = _parse(a)
    if err:
        return {"values": {key: None}, "note": err}
    if out in vals:
        return {"values": {key: vals[out]}, "note": "the requested output is one of the inputs; returned as given"}
    if out == "H":
        return {"values": {key: None}, "note": "MetPy 1.7.1 has no psychrometric enthalpy of moist air"}
    pair = frozenset(k for k in vals if k != "P")
    P = units.Quantity(vals["P"], "Pa")
    try:
        if "T" not in pair or pair & {"H"}:
            return {"values": {key: None},
                    "note": f"MetPy 1.7.1 has no function that solves the state from P with {sorted(pair)}"}
        T = units.Quantity(vals["T"], "K")
        if pair == {"T", "R"}:
            R = units.Quantity(vals["R"], "dimensionless")
            W = lambda: mc.mixing_ratio_from_relative_humidity(P, T, R)
            Tdp = lambda: mc.dewpoint_from_relative_humidity(T, R)
            Rf = lambda: R
        elif pair == {"T", "Tdp"}:
            td = units.Quantity(vals["Tdp"], "K")
            W = lambda: mc.mixing_ratio_from_specific_humidity(mc.specific_humidity_from_dewpoint(P, td))
            Tdp = lambda: td
            Rf = lambda: mc.relative_humidity_from_dewpoint(T, td)
        elif pair == {"T", "W"}:
            w = units.Quantity(vals["W"], "dimensionless")
            W = lambda: w
            Tdp = lambda: mc.dewpoint(mc.vapor_pressure(P, w))
            Rf = lambda: mc.relative_humidity_from_mixing_ratio(P, T, w)
        elif pair == {"T", "Twb"}:
            tw = units.Quantity(vals["Twb"], "K")
            e = lambda: mc.psychrometric_vapor_pressure_wet(P, T, tw)
            W = lambda: mc.mixing_ratio(e(), P)
            Tdp = lambda: mc.dewpoint(e())
            Rf = lambda: mc.relative_humidity_wet_psychrometric(P, T, tw)
        else:
            return {"values": {key: None},
                    "note": f"MetPy 1.7.1 has no function that solves the state from P with {sorted(pair)}"}
        if out == "W":
            value = W().m_as("dimensionless")
        elif out == "R":
            value = Rf().m_as("dimensionless")
        elif out == "Tdp":
            value = Tdp().m_as("K")
        elif out == "Twb":
            if pair == {"T", "Twb"}:
                value = vals["Twb"]
            else:
                value = mc.wet_bulb_temperature(P, T, Tdp()).m_as("K")
        elif out == "T":
            value = vals["T"]
        elif out in ("V", "cp"):
            V, cp = _derived(P, T, W())
            value = V() if out == "V" else cp()
        else:
            return {"values": {key: None}, "note": f"output {out} is not available from MetPy"}
        if not math.isfinite(float(value)):
            raise ValueError("The library returned a nonfinite property")
    except Exception as e:
        return {"values": {key: None}, "note": f"MetPy raised {type(e).__name__}: {e}"}
    note = "MetPy 1.7.1 metpy.calc; saturation over liquid water (MetPy default)."
    if out in ("V", "cp"):
        note += " Converted from per kg of moist air to per kg of dry air by the factor (1 + W)."
    if pair == {"T", "Twb"}:
        note += " (T, Twb) solved with MetPy's psychrometer formula (coefficient 6.21e-4 / K)."
    if out == "Twb" and pair != {"T", "Twb"}:
        note += " Twb from MetPy's wet_bulb_temperature (Normand's rule)."
    return {"values": {key: float(value)}, "note": note}
