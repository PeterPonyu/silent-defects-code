"""Ideal part of the HEOS mixture, with CoolProp reference states."""
import math
import re
import CoolProp.CoolProp as CP

NOTE = ("CoolProp HEOS ideal-gas contribution. H and S use CoolProp's species-specific reference states. "
        "S contains the library's mixing term and is evaluated at the ideal density for the requested pressure. "
        "HEOS has no ideal-only Cv, U or heat-capacity-ratio accessor in this version.")


def _fluids():
    result = {}
    for fluid in CP.get_global_param_string("FluidsList").split(","):
        if CP.get_fluid_param_string(fluid, "pure") != "true":
            continue
        encoded = CP.get_fluid_param_string(fluid, "formula")
        atoms = re.findall(r"([A-Z][a-z]?)_\{(\d+)\}", encoded)
        formula = "".join(atom + (count if count != "1" else "") for atom, count in atoms)
        if formula:
            result.setdefault(formula.casefold(), []).append(fluid)
    return result


FLUIDS = _fluids()


def _fluid(label):
    # The library's explicit formula aliases take precedence over ambiguous structural isomers.
    for alias in (label.upper(), label, label.capitalize()):
        try:
            if CP.get_fluid_param_string(alias, "pure") == "true":
                return CP.get_fluid_param_string(alias, "CAS")
        except (RuntimeError, ValueError):
            pass
    candidates = FLUIDS.get(label.casefold(), [])
    if len(candidates) == 1:
        return candidates[0]
    raise ValueError(f"Unknown or ambiguous CoolProp formula {label!r}")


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
        mixture = {}
        for label, amount in amounts.items():
            fluid = _fluid(label)
            mixture[fluid] = mixture.get(fluid, 0) + amount
        fluid_ids = [f for f, amount in mixture.items() if amount]
        state = CP.AbstractState("HEOS", "&".join(fluid_ids))
        state.set_mole_fractions([mixture[f] / total for f in fluid_ids])
        state.specify_phase(CP.iphase_gas)
        state.update(CP.DmolarT_INPUTS, pressure / (state.gas_constant() * temperature), temperature)
        properties = {"cp": lambda: state.cp0molar() * total,
                      "h": lambda: (state.hmolar() - state.hmolar_residual()) * total,
                      "s": lambda: (state.smolar() - state.smolar_residual()) * total,
                      "mw": lambda: state.molar_mass() * 1000}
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
