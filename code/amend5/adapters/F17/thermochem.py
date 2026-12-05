"""Thermochem's bundled Burcat polynomial database, without network access."""
import math
from thermochem.burcat import Elementdb, Mixture

DB = Elementdb()
GASES = {}
for species in DB.db:
    for phase in species.findall("phase"):
        if phase.findtext("phase") == "G":
            label = phase.findtext("formula")
            if label and label.strip():
                GASES.setdefault(label.split()[0].casefold(), []).append(label)

NOTE = ("Burcat NASA polynomials, tabulated ho enthalpy reference. The database has gas heat capacity and "
        "enthalpy, but no Cv, internal energy, gamma or entropy with both pressure and ideal mixing.")


def _species(label):
    choices = GASES.get(label.casefold(), [])
    exact = [n for n in choices if n.casefold() == label.casefold()]
    reference = [n for n in choices if "REF ELEMENT" in n or n.strip().endswith("RRHO")]
    selected = exact or reference or choices
    if len(selected) != 1:
        raise ValueError(f"Unknown or ambiguous Burcat gas formula {label!r}")
    return DB.getelementdata(selected[0])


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
        mixture = Mixture(config="vol")
        species = []
        for label, amount in amounts.items():
            gas = _species(label)
            if amount > 0:
                mixture.add(gas, amount)
                species.append((gas, amount))
        properties = {"cp": lambda: mixture.cp_(temperature) * mixture.mm * total,
                      "h": lambda: sum(n * gas.ho(temperature) for gas, n in species),
                      "mw": lambda: mixture.mm * 1000}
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
