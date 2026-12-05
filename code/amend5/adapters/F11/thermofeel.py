"""F11 adapter: one psychrometric property of humid air from thermofeel 2.2.0.

thermofeel takes temperatures in K and relative humidity in percent; it has no function that uses the pressure.
Library functions: calculate_relative_humidity_percent(t2_k, td_k), calculate_dew_point_from_relative_humidity(rh, t2_k),
calculate_wbt(t2_k, rh). The adapter converts the fraction R to percent and back (times or divided by 100).
Input pairs (besides P) solved: (T, R) and (T, Tdp); outputs R, Tdp, Twb only. W, H, V, cp: None (thermofeel has no
humidity ratio, enthalpy, specific volume or heat capacity). Other input pairs: None with a note.
"""
import math

import numpy as np
import thermofeel as tf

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


def _f(x):
    return float(np.asarray(x, dtype=float).reshape(-1)[0])


def second(name: str, a: dict) -> dict:
    key, out, vals, err = _parse(a)
    if err:
        return {"values": {key: None}, "note": err}
    if out in vals:
        return {"values": {key: vals[out]}, "note": "the requested output is one of the inputs; returned as given"}
    if out in ("W", "H", "V", "cp"):
        return {"values": {key: None}, "note": f"thermofeel 2.2.0 has no function for {out} of moist air"}
    pair = frozenset(k for k in vals if k != "P")
    if pair not in ({"T", "R"}, {"T", "Tdp"}):
        return {"values": {key: None},
                "note": f"thermofeel 2.2.0 has no function that solves the state from {sorted(pair)}"}
    T = np.array([vals["T"]])
    try:
        if pair == {"T", "R"}:
            rh = np.array([vals["R"] * 100.0])
        else:
            rh = tf.calculate_relative_humidity_percent(T, np.array([vals["Tdp"]]))
        if out == "R":
            value = _f(rh) / 100.0
        elif out == "Tdp":
            value = _f(tf.calculate_dew_point_from_relative_humidity(rh, T))
        elif out == "Twb":
            value = _f(tf.calculate_wbt(T, rh))
        else:
            return {"values": {key: None}, "note": f"output {out} is not available from thermofeel"}
        if not math.isfinite(float(value)):
            raise ValueError("The library returned a nonfinite property")
    except Exception as e:
        return {"values": {key: None}, "note": f"thermofeel raised {type(e).__name__}: {e}"}
    note = "thermofeel 2.2.0; pressure P is not used by thermofeel's functions."
    if out == "Twb":
        note += " Twb from calculate_wbt (Stull 2011 regression, fitted at 1013.25 hPa)."
    if out == "Tdp":
        note += " Tdp from calculate_dew_point_from_relative_humidity (Alduchov and Eskridge 1996)."
    if "Tdp" in pair:
        note += " R from calculate_relative_humidity_percent (Magnus-Tetens)."
    return {"values": {key: value}, "note": note}
