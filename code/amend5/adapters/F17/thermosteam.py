"""Ideal gas phase stream properties for one hour of specified kmol throughput."""
import math
import thermosteam as tmo

NOTE = ("thermosteam IdealMixture, gaseous Stream. Extensive outputs use one hour at the specified kmol/h. "
        "Hnet includes formation enthalpy at the default 298.15 K chemical reference. S uses the library's "
        "absolute pure-component reference, standard pressure 101325 Pa, and IdealEntropyModel mixing term. "
        "The Stream interface provides no gas Cv, internal energy or Cp/Cv ratio.")


def _formula(label):
    # Preserve the formula distinction between CO (carbon monoxide) and Co (cobalt).
    for candidate in dict.fromkeys((label.upper(), label, label.capitalize())):
        try:
            resolved = tmo.Chemical(candidate)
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
        species = {}
        by_id = {}
        for label, amount in amounts.items():
            chemical = _formula(label)
            by_id[chemical.CAS] = by_id.get(chemical.CAS, 0) + amount
            species[chemical.CAS] = chemical
        package = tmo.Thermo(list(species.values()), skip_checks=True)
        stream = tmo.Stream(None, flow=list(by_id.values()), thermo=package, phase="g",
                            T=temperature, P=pressure, units="kmol/hr")
        properties = {"cp": lambda: stream.C, "h": lambda: stream.Hnet,
                      "s": lambda: stream.S, "mw": lambda: stream.MW}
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
