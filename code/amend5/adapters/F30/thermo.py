"""Single-phase liquid mixture properties returned by thermo.Mixture."""
from thermo import Mixture

GLYCOL = {"MPG2": "propylene glycol", "MEG2": "ethylene glycol"}
PROPERTIES = {"V": "mul", "D": "rhol", "C": "Cpl", "L": "kl", "PRANDTL": "Prl"}


def second(name: str, a: dict) -> dict:
    key = a["output"]
    try:
        fraction = float(a["mass_fraction"])
        if not 0 <= fraction <= 0.6:
            raise ValueError("Glycol mass fraction must be in [0, 0.6]")
        mixture = Mixture(["water", GLYCOL[a["fluid"]]], ws=[1 - fraction, fraction],
                          T=float(a["T"]), P=float(a["P"]))
        value = getattr(mixture, PROPERTIES[key])
        if value is None:
            raise ValueError(f"thermo has no liquid-mixture value for {key} at this state")
        return {"values": {key: float(value)}, "note": "thermo liquid-phase mixing rules in SI; methods are the library defaults."}
    except Exception as exc:
        return {"values": {key: None}, "note": str(exc)}
