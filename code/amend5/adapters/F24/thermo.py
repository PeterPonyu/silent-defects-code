"""Water and steam properties from the assigned library."""
import math
from thermo import FlashPureVLS, IAPWS95Gas, IAPWS95Liquid, iapws_constants, iapws_correlations

NOTE = "thermo FlashPureVLS uses IAPWS-95 liquid and vapor phases, triple-point water reference. US units use the International Table Btu."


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


GAS = IAPWS95Gas(T=400.0, P=101325.0, zs=[1.0])
LIQUID = IAPWS95Liquid(T=300.0, P=101325.0, zs=[1.0])
FLASH = FlashPureVLS(iapws_constants, iapws_correlations, GAS, [LIQUID], [])
MW = iapws_constants.MWs[0]  # g/mol; kJ/kg times MW -> J/mol


def _evaluate(prop, pair, state):
    kwargs = {}
    for k, v in state.items():
        if k == "p":
            kwargs["P"] = v * 1e5
        elif k == "t":
            kwargs["T"] = v + 273.15
        elif k in ("h", "s"):
            kwargs[k.upper()] = v * MW
        else:
            kwargs["VF"] = v
    if prop in ("tsat", "psat") or prop.endswith(("L", "V")):
        kwargs["VF"] = float(prop.endswith("V"))
    if prop == "x":
        fixed = {"P": kwargs["P"]}
        if fixed["P"] >= GAS.Pc:
            raise ValueError("Quality is undefined at or above critical pressure")
        key = pair[-1].upper()
        boundaries = [getattr(FLASH.flash(VF=q, **fixed), key)() for q in (0, 1)]
        if not boundaries[0] <= kwargs[key] <= boundaries[1]:
            raise ValueError("Quality is defined only on or within the saturation dome")
    result = FLASH.flash(**kwargs)
    if prop == "psat":
        return result.P / 1e5
    if prop == "tsat":
        return result.T - 273.15
    key = prop.rstrip("LV")
    getters = {"rho": result.rho_mass, "v": lambda: 1 / result.rho_mass(),
               "h": lambda: result.H_mass() / 1000, "u": lambda: result.U_mass() / 1000,
               "s": lambda: result.S_mass() / 1000, "w": result.speed_of_sound_mass,
               "t": lambda: result.T - 273.15, "x": lambda: result.VF}
    return float(getters[key]())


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
