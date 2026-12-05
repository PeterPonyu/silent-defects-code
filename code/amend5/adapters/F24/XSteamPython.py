"""Water and steam properties from the assigned library."""
import math
from XSteamPython import XSteamPython as xs

xs.useSI()

NOTE = "XSteamPython IF97, kPa and °C internally. US output uses the International Table Btu."


def _property(label):
    return {"tsat": "t", "psat": "p"}.get(label, label.rstrip("LV"))


PSI_PA = 6894.757293168361
BTU_KJ_KG = 2.326  # International Table Btu/lb
FT3_LB = 0.028316846592 / 0.45359237


def _to_metric(key, value):
    if key == "p":
        return value * PSI_PA / 100000  # bar
    if key == "t":
        return (value - 32) * 5 / 9
    if key == "h":
        return value * BTU_KJ_KG
    if key == "s":
        return value * BTU_KJ_KG * 9 / 5
    return value


def _from_metric(key, value):
    if key == "t":
        return value * 9 / 5 + 32
    scales = {"p": 100000 / PSI_PA, "h": 1 / BTU_KJ_KG, "u": 1 / BTU_KJ_KG,
              "s": 5 / (9 * BTU_KJ_KG), "rho": FT3_LB, "v": 1 / FT3_LB,
              "w": 1 / 0.3048, "x": 1}
    return value * scales[key]


FUNCTIONS = {func.lower(): func for func in vars(xs) if callable(getattr(xs, func))}


def _evaluate(prop, pair, state):
    args = [v * 100 if k == "p" else v for k, v in state.items()]  # bar -> kPa
    if prop == "x":
        p, given = args
        endpoints = ("hL_p", "hV_p") if pair == "ph" else ("sL_p", "sV_p")
        lower, upper = (getattr(xs, fn)(p) for fn in endpoints)
        if xs.Constants._errorValue in (lower, upper) or not lower <= given <= upper:
            raise ValueError("Quality is defined only on or within the saturation dome")
    if prop.startswith("rho"):
        # This library implements rho as reciprocal v. Check v for the library's error sentinel first.
        prop = prop.replace("rho", "v", 1)
        reciprocal = True
    else:
        reciprocal = False
    method = FUNCTIONS[(prop + "_" + pair).lower()]
    value = getattr(xs, method)(*args)
    if value is None or value == xs.Constants._errorValue:
        raise ValueError(f"XSteamPython returned its unavailable-state sentinel from {method}")
    if reciprocal:
        return 1 / value
    return value / 100 if prop == "psat" else value


def second(name: str, a: dict) -> dict:
    try:
        prop, pair = name.split("_")
        state = {k: _to_metric(k, float(a[f"arg{i}"])) for i, k in enumerate(pair, 1)}
        if not all(math.isfinite(v) for v in state.values()):
            raise ValueError("Steam state requires finite inputs")
        if "p" in state and state["p"] <= 0:
            raise ValueError("Absolute pressure must be positive")
        if "x" in state and not 0 <= state["x"] <= 1:
            raise ValueError("Steam quality must lie in [0, 1]")
        value = _evaluate(prop, pair, state)
        if not math.isfinite(value):
            raise ValueError("The library did not return a finite property")
        return {"values": {name: _from_metric(_property(prop), value)}, "note": NOTE}
    except Exception as exc:
        return {"values": {name: None}, "note": f"{NOTE} {exc}"}
