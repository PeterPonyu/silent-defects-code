"""Water and steam properties from the assigned library."""
import math
import seuif97 as sf

NOTE = "SEUIF97 uses MPa, °C and kJ/kg. US output uses the International Table Btu."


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


OUTPUT_IDS = {"t": 1, "rho": 2, "v": 3, "h": 4, "s": 5, "u": 7, "w": 10, "x": 15}


def _evaluate(prop, pair, state):
    args = [v / 10 if k == "p" else v for k, v in state.items()]  # bar -> MPa
    if prop in ("tsat", "psat") or prop.endswith(("L", "V")):
        saturated = getattr(sf, pair + "x")
        quality = float(prop.endswith("V"))
        if saturated(args[0], quality, 16) < 0:
            raise ValueError("seuif97 reports no saturation state")
        if prop == "tsat":
            return saturated(args[0], quality, 1)
        if prop == "psat":
            return 10 * saturated(args[0], quality, 0)
        return saturated(args[0], quality, OUTPUT_IDS[prop[:-1]])
    else:
        if prop == "x":
            p, given = args
            identifier = OUTPUT_IDS[pair[-1]]
            lower, upper = (sf.px(p, quality, identifier) for quality in (0, 1))
            if sf.px(p, 0.5, 16) < 0 or lower >= upper or not lower <= given <= upper:
                raise ValueError("Quality is defined only on or within the saturation dome")
        method = getattr(sf, pair)
        if method(*args, 16) < 0:
            raise ValueError("seuif97 reports an invalid thermodynamic region")
        value = method(*args, OUTPUT_IDS[prop])
    if value in (-1000.0, -9999.0) or (value < 0 and prop in ("tsat", "psat", "rho", "v", "w")):
        raise ValueError("State is outside seuif97's supported region")
    return value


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
