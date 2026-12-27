"""F11 adapter: one psychrometric property of humid air from PsychroLib 2.5.0 (SI mode).

PsychroLib works in degrees Celsius, Pa, kg/kg, J per kg dry air and m3 per kg dry air in its SI mode. The adapter
converts K to degrees Celsius and back with PsychroLib's own GetTCelsiusFromTKelvin / GetTKelvinFromTCelsius, and
follows the chains of PsychroLib's own CalcPsychrometrics* utilities: the second input (with T, or with W, or with
Tdp) fixes the humidity ratio W, and the property functions of (T, W, P) give the output.

Input pairs (besides P) that PsychroLib can solve with its own functions: (T, R), (T, W), (T, Tdp), (T, Twb), (T, H),
(W, H), (Tdp, H). Other pairs: None with a note (no PsychroLib function takes them). W with Tdp does not fix a
state at a given pressure. cp: None (PsychroLib has no heat capacity of moist air).
"""
import math

import psychrolib as psy

psy.SetUnitSystem(psy.SI)

NAME = "humid_air_property"
INPUT_NAMES = ("T", "P", "R", "W", "Tdp", "Twb", "H")
OUTPUT_NAMES = ("T", "P", "R", "W", "Tdp", "Twb", "H", "V", "cp")
H_NOTE = ("H is PsychroLib's moist-air enthalpy (ASHRAE Handbook Fundamentals 2017 ch. 1 eq. 30), J per kg dry air, "
          "zero for dry air at 0 degC and for liquid water at 0 degC.")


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


def _from_TW(Tc, W, P):
    """Lazy properties of the state fixed by dry-bulb temperature (degC), humidity ratio and pressure."""
    return {
        "T": lambda: psy.GetTKelvinFromTCelsius(Tc),
        "W": lambda: W,
        "R": lambda: psy.GetRelHumFromHumRatio(Tc, W, P),
        "Tdp": lambda: psy.GetTKelvinFromTCelsius(psy.GetTDewPointFromHumRatio(Tc, W, P)),
        "Twb": lambda: psy.GetTKelvinFromTCelsius(psy.GetTWetBulbFromHumRatio(Tc, W, P)),
        "H": lambda: psy.GetMoistAirEnthalpy(Tc, W),
        "V": lambda: psy.GetMoistAirVolume(Tc, W, P),
    }


def second(name: str, a: dict) -> dict:
    key, out, vals, err = _parse(a)
    if err:
        return {"values": {key: None}, "note": err}
    if out in vals:
        return {"values": {key: vals[out]}, "note": "the requested output is one of the inputs; returned as given"}
    if out == "cp":
        return {"values": {key: None}, "note": "PsychroLib 2.5.0 has no function for the heat capacity of moist air"}
    P = vals["P"]
    pair = frozenset(k for k in vals if k != "P")
    C = psy.GetTCelsiusFromTKelvin
    try:
        if pair == {"T", "W"}:
            props = _from_TW(C(vals["T"]), vals["W"], P)
        elif pair == {"T", "R"}:
            Tc = C(vals["T"])
            props = _from_TW(Tc, psy.GetHumRatioFromRelHum(Tc, vals["R"], P), P)
        elif pair == {"T", "Twb"}:
            Tc = C(vals["T"])
            props = _from_TW(Tc, psy.GetHumRatioFromTWetBulb(Tc, C(vals["Twb"]), P), P)
        elif pair == {"T", "Tdp"}:
            Tc = C(vals["T"])
            props = _from_TW(Tc, psy.GetHumRatioFromTDewPoint(C(vals["Tdp"]), P), P)
        elif pair == {"T", "H"}:
            Tc = C(vals["T"])
            props = _from_TW(Tc, psy.GetHumRatioFromEnthalpyAndTDryBulb(vals["H"], Tc), P)
        elif pair == {"W", "H"}:
            W = vals["W"]
            props = _from_TW(psy.GetTDryBulbFromEnthalpyAndHumRatio(vals["H"], W), W, P)
        elif pair == {"Tdp", "H"}:
            W = psy.GetHumRatioFromTDewPoint(C(vals["Tdp"]), P)
            props = _from_TW(psy.GetTDryBulbFromEnthalpyAndHumRatio(vals["H"], W), W, P)
        else:
            return {"values": {key: None},
                    "note": f"PsychroLib 2.5.0 has no function that solves the state from P with {sorted(pair)}"}
        value = props[out]()
        if not math.isfinite(float(value)):
            raise ValueError("The library returned a nonfinite property")
    except Exception as e:
        return {"values": {key: None}, "note": f"PsychroLib raised {type(e).__name__}: {e}"}
    note = "PsychroLib 2.5.0, SI mode (ASHRAE 2017 Fundamentals ch. 1 relations)."
    if out == "H" or "H" in pair:
        note += " " + H_NOTE
    return {"values": {key: float(value)}, "note": note}
