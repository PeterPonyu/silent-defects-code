"""IdealGas phase backed by thermo's pure gas correlations and standard-state data."""
import math
from thermo import ChemicalConstantsPackage, IdealGas, search_chemical

NOTE = ("thermo IdealGas with its default gas heat-capacity correlations. H and U use gas heats of formation at "
        "298.15 K. S includes the tabulated absolute standard gas entropies at 298.15 K and 101325 Pa, "
        "pressure correction and ideal entropy of mixing.")


def _formula(label):
    # Preserve the formula distinction between CO (carbon monoxide) and Co (cobalt).
    for candidate in dict.fromkeys((label.upper(), label, label.capitalize())):
        try:
            resolved = search_chemical(candidate)
            if resolved.formula.casefold() == label.casefold():
                return resolved
        except (LookupError, ValueError, RuntimeError):
            continue
    raise ValueError(f"Unknown gas formula {label!r}")


OUTPUTS = ("cp", "cv", "e", "h", "s", "gam", "mw")


def second(name: str, a: dict) -> dict:
    requested = a.get("outputs", OUTPUTS)
    if isinstance(requested, str):
        requested = [requested]
    values = dict.fromkeys(requested)
    notes = [NOTE]
    try:
        amounts = {str(k): float(v) for k, v in a["composition"].items()}
        total = sum(amounts.values())
        temperature = float(a["T"])
        pressure = float(a.get("p", 1.01325)) * 1e5
        if not amounts or total <= 0 or min(amounts.values()) < 0:
            raise ValueError("Expected nonnegative species amounts with a positive total")
        if not all(math.isfinite(v) for v in (*amounts.values(), temperature, pressure)) or min(temperature, pressure) <= 0:
            raise ValueError("Temperature, pressure and species amounts must be finite; T and p must be positive")
        by_id = {}
        for label, amount in amounts.items():
            identity = _formula(label).CASs
            by_id[identity] = by_id.get(identity, 0) + amount
        constants, correlations = ChemicalConstantsPackage.from_IDs(list(by_id))
        fractions = [v / total for v in by_id.values()]
        gas = IdealGas(HeatCapacityGases=correlations.HeatCapacityGases, Hfs=constants.Hfgs,
                       Gfs=constants.Gfgs, Sfs=constants.S0gs, T=temperature, P=pressure, zs=fractions)
        gas.constants = constants
        # J/(mol K) times kmol has numerical units of kJ/K.
        properties = {"cp": lambda: gas.Cp() * total, "cv": lambda: gas.Cv() * total,
                      "h": lambda: gas.H_reactive() * total, "e": lambda: gas.U_reactive() * total,
                      "s": lambda: gas.S_reactive() * total, "gam": gas.Cp_Cv_ratio, "mw": gas.MW}
        for key in requested:
            if key not in properties:
                notes.append(f"No {key} method is available in this ideal-gas interface.")
                continue
            try:
                value = float(properties[key]())
                if not math.isfinite(value):
                    raise ValueError("nonfinite property")
                values[key] = value
            except Exception as exc:
                notes.append(f"{key}: {exc}")
    except Exception as exc:
        notes.append(str(exc))
    return {"values": values, "note": " ".join(notes)}
