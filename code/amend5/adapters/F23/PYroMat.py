"""Water and steam properties from the assigned library."""
import math
import numpy as np
import pyromat as pm

for key, value in {"unit_temperature": "K", "unit_pressure": "bar", "unit_energy": "kJ",
                   "unit_matter": "kg", "unit_volume": "m3"}.items():
    pm.config[key] = value
WATER = pm.get("mp.H2O")

NOTE = "PYroMat mp.H2O multiparameter water equation, mass basis. Temperatures in °C, pressure in bar and energies in kJ/kg."


def _scalar(value):
    return float(np.asarray(value).item())


def _evaluate(prop, pair, data):
    if prop == "w":
        raise ValueError("mp.H2O does not expose a speed-of-sound function in this release")
    primary = dict(data)
    if "t" in primary:
        primary["T"] = primary.pop("t") + 273.15
    if prop == "tsat":
        return _scalar(WATER.Ts(**primary)) - 273.15
    if prop == "psat":
        return _scalar(WATER.ps(**primary))
    if prop.endswith(("L", "V")):
        letter = prop[:-1]
        fn = {"h": WATER.hs, "v": WATER.ds, "rho": WATER.ds, "s": WATER.ss}[letter]
        val = _scalar(fn(**primary)[int(prop.endswith("V"))])
        return 1 / val if letter == "v" else val
    if pair in ("ph", "ps"):
        variable = pair[-1]
        inversion = WATER.T_h if variable == "h" else WATER.T_s
        T, quality = inversion(primary[variable], p=primary["p"], quality=True)
        T, quality = _scalar(T), _scalar(quality)
        if prop == "t":
            return T - 273.15
        wet = 0 <= quality <= 1
        if prop == "x":
            if not wet:
                raise ValueError("Quality is defined only on or within the saturation dome")
            return quality
        primary = {"p": primary["p"], "x": quality} if wet else {"p": primary["p"], "T": T}
    fn = {"h": WATER.h, "s": WATER.s, "rho": WATER.d, "v": WATER.d, "u": WATER.e}[prop]
    val = _scalar(fn(**primary))
    return 1 / val if prop == "v" else val


def second(name: str, a: dict) -> dict:
    try:
        prop, pair = name.split("_")
        state = {k: float(a[f"arg{i}"]) for i, k in enumerate(pair, 1)}
        if not all(math.isfinite(v) for v in state.values()):
            raise ValueError("Steam state requires finite inputs")
        if "p" in state and state["p"] <= 0:
            raise ValueError("Absolute pressure must be positive")
        if "x" in state and not 0 <= state["x"] <= 1:
            raise ValueError("Steam quality must lie in [0, 1]")
        value = _evaluate(prop, pair, state)
        if not math.isfinite(value):
            raise ValueError("The library did not return a finite property")
        return {"values": {name: value}, "note": NOTE}
    except Exception as exc:
        return {"values": {name: None}, "note": f"{NOTE} {exc}"}
