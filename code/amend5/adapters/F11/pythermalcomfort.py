"""F11 adapter: one psychrometric property of humid air from pythermalcomfort 4.0.2 (pythermalcomfort.utilities).

pythermalcomfort takes degrees Celsius, relative humidity in percent and pressure in Pa. The adapter converts K to
degrees Celsius (minus 273.15) and back, and the fraction R to percent and back (times or divided by 100).

Library functions: psy_ta_rh(tdb, rh, p_atm) for the state from (T, R); hr_to_rh(hr, tdb, p_atm) to turn (T, W)
into (T, R); enthalpy_air(tdb, hr). Input pairs (besides P) solved: (T, R), (T, W). Other pairs: None with a note.
V and cp: None (pythermalcomfort has no specific volume or heat capacity of moist air).
"""
import math

from pythermalcomfort import utilities as ptu

NAME = "humid_air_property"
INPUT_NAMES = ("T", "P", "R", "W", "Tdp", "Twb", "H")
OUTPUT_NAMES = ("T", "P", "R", "W", "Tdp", "Twb", "H", "V", "cp")
C2K = 273.15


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


def second(name: str, a: dict) -> dict:
    key, out, vals, err = _parse(a)
    if err:
        return {"values": {key: None}, "note": err}
    if out in vals:
        return {"values": {key: vals[out]}, "note": "the requested output is one of the inputs; returned as given"}
    if out in ("V", "cp"):
        return {"values": {key: None},
                "note": f"pythermalcomfort 4.0.2 has no function for {out} of moist air"}
    pair = frozenset(k for k in vals if k != "P")
    P = vals["P"]
    if pair not in ({"T", "R"}, {"T", "W"}):
        return {"values": {key: None},
                "note": f"pythermalcomfort 4.0.2 has no function that solves the state from P with {sorted(pair)}"}
    tdb = vals["T"] - C2K
    try:
        if pair == {"T", "R"}:
            rh = vals["R"] * 100.0
        else:
            rh = float(ptu.hr_to_rh(vals["W"], tdb, P))
        if out == "R":
            value = rh / 100.0
        elif out == "H" and pair == {"T", "W"}:
            value = float(ptu.enthalpy_air(tdb, vals["W"]))
        else:
            ps = ptu.psy_ta_rh(tdb, rh, P)
            value = {"W": lambda: float(ps.hr),
                     "Twb": lambda: float(ps.wet_bulb_tmp) + C2K,
                     "Tdp": lambda: float(ps.dew_point_tmp) + C2K,
                     "H": lambda: float(ps.h)}[out]()
        if not math.isfinite(float(value)):
            raise ValueError("The library returned a nonfinite property")
    except Exception as e:
        return {"values": {key: None}, "note": f"pythermalcomfort raised {type(e).__name__}: {e}"}
    note = "pythermalcomfort 4.0.2 utilities."
    if out == "H":
        note += (" H = enthalpy_air: 1004*t + W*(2501000 + 1805*t) J per kg dry air with t in degC, i.e. zero for dry"
                 " air at 0 degC and liquid water at 0 degC.")
    if out == "Twb":
        note += " Twb from wet_bulb_tmp (Stull 2011 regression; pressure not used)."
    if out == "Tdp":
        note += " Tdp from dew_point_tmp (Magnus formula, WMO 2024 coefficients; pressure not used)."
    return {"values": {key: value}, "note": note}
