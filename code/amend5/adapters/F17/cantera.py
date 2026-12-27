"""Extensive ideal-gas properties from Cantera's NASA-polynomial species."""
import math
import cantera as ct

GRI = {species.name.casefold(): species for species in ct.Species.list_from_file("gri30.yaml")}
NASA = {species.name.casefold(): species for species in ct.Species.list_from_file("nasa_gas.yaml")}
NOTE = ("Cantera ideal gas, GRI-Mech 3.0 species where present and NASA gas data otherwise. "
        "Formation enthalpies and third-law standard entropies use the species reference pressure (1 atm); "
        "entropy includes ideal mixing, and internal energy uses Cantera's enthalpy reference.")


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
        species = {}
        mole_amounts = {}
        for label, amount in amounts.items():
            key = label.casefold()
            model = GRI.get(key) or NASA.get(key)
            if model is None:
                raise ValueError(f"Unknown Cantera species {label!r}")
            species[model.name] = model
            mole_amounts[model.name] = mole_amounts.get(model.name, 0.0) + amount
        gas = ct.Solution(thermo="ideal-gas", species=list(species.values()))
        gas.TPX = temperature, pressure, mole_amounts
        scale = total / 1000  # J/kmol times kmol -> kJ
        properties = {"cp": lambda: gas.cp_mole * scale, "cv": lambda: gas.cv_mole * scale,
                      "h": lambda: gas.enthalpy_mole * scale, "e": lambda: gas.int_energy_mole * scale,
                      "s": lambda: gas.entropy_mole * scale, "gam": lambda: gas.cp_mole / gas.cv_mole,
                      "mw": lambda: gas.mean_molecular_weight}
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
