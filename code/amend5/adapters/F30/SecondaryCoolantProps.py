"""Melinder aqueous glycol properties, with concentration measured by mass."""
from scp.ethylene_glycol import EthyleneGlycol
from scp.propylene_glycol import PropyleneGlycol

FLUIDS = {"MPG2": PropyleneGlycol, "MEG2": EthyleneGlycol}
PROPERTIES = {"V": "viscosity", "D": "density", "C": "specific_heat",
              "L": "conductivity", "PRANDTL": "prandtl"}


def second(name: str, a: dict) -> dict:
    key = a["output"]
    try:
        fraction = float(a["mass_fraction"])
        if not 0 <= fraction <= 0.6:
            raise ValueError("Glycol mass fraction must be in [0, 0.6]")
        fluid = FLUIDS[a["fluid"]](fraction)
        temperature = float(a["T"]) - 273.15
        if not fluid.t_min <= temperature <= fluid.t_max:
            raise ValueError("Temperature is outside this fluid's liquid correlation range")
        value = getattr(fluid, PROPERTIES[key])(temperature)
        return {"values": {key: float(value)}, "note": "Melinder correlations use °C and mass fraction; pressure-independent."}
    except Exception as exc:
        return {"values": {key: None}, "note": str(exc)}
