"""F01 adapter: methane gas properties from CoolProp 6.7.0 (HEOS backend, fluid "Methane").

CoolProp does not offer the Pitzer-Curl virial equation of state named by the specification. This adapter returns
CoolProp's own answer, which comes from the multiparameter reference equation of state for methane in CoolProp
(Setzmann and Wagner 1991, full equation, no virial truncation, with that equation's own ideal-gas part).

Library calls: AbstractState("HEOS", "Methane"); update(PT_INPUTS) for the real gas at T and P; update(DmolarT_INPUTS)
at the ideal-gas density P/(R T) to place the library at the ideal gas of the same T and P (and at 298.15 K, 101325 Pa
for the reference state); hmolar, smolar, gibbsmolar, rhomolar, compressibility_factor, fugacity_coefficient,
fugacity, hmolar_residual, smolar_residual, gibbsmolar_residual, gas_constant, phase.
The ideal-gas value at a state is the library's real value there minus its residual value there (CoolProp defines
residual properties at the same T and density, so at the density P/(R T) this is the ideal gas at T and P).
"""
import math

import CoolProp.CoolProp as CP

NAME = "methane_virial_properties"
ALL = ("H", "G", "U", "S", "V", "Z", "phi", "fugacity", "H_dep", "S_dep", "G_dep")
T_REF, P_REF = 298.15, 101325.0
GAS_PHASES = {CP.iphase_gas, CP.iphase_supercritical_gas, CP.iphase_supercritical}

NOTE = ("Library: CoolProp 6.7.0, HEOS backend, Methane (Setzmann and Wagner 1991 reference equation of state); "
        "the Pitzer-Curl virial equation named by the specification is not available in CoolProp, so neither a "
        "virial truncation (in pressure or in density) nor a heat-capacity polynomial applies: the full equation of "
        "state and its own ideal-gas part are used. CoolProp's constants: Tc 190.564 K, pc 4.5992 MPa, acentric factor "
        "0.01142 (the specification's 0.008 is not used by this equation). H and S are relative to the ideal gas at "
        "298.15 K and 101325 Pa (library value minus the library's ideal-gas value there); G = H - T*S and U = H - P*V "
        "follow from these relative H and S by thermodynamic identities (so G is 0 and U is -R*298.15 J/mol for the "
        "ideal gas at the reference state). Departures are real gas minus ideal gas at the same T and P; the ideal "
        "gas is evaluated by the library at the density P/(R*T) with R = 8.31451 J/(mol K) (CoolProp's value for "
        "methane). phi and fugacity are CoolProp's fugacity_coefficient and fugacity.")


def _wanted(a):
    outs = a.get("outputs")
    if outs is None:
        return list(ALL)
    if isinstance(outs, str):
        outs = [s.strip() for s in outs.split(",") if s.strip()]
    return [str(o) for o in outs]


def _ideal(state, T, P):
    """Ideal-gas molar h, s, g at T and P: the library's real value minus its residual value at the density P/(R T)."""
    rho_ig = P / (state.gas_constant() * T)
    state.update(CP.DmolarT_INPUTS, rho_ig, T)
    h = state.hmolar() - state.hmolar_residual()
    s = state.smolar() - state.smolar_residual()
    g = state.gibbsmolar() - state.gibbsmolar_residual()
    return h, s, g


def second(name: str, a: dict) -> dict:
    wanted = _wanted(a)
    none = {k: None for k in wanted}
    try:
        T = float(a["T"])
        P = float(a["P"])
    except Exception as e:
        return {"values": none, "note": f"T and P are required as numbers ({type(e).__name__}: {e})"}
    if not (T > 0 and P > 0 and math.isfinite(T) and math.isfinite(P)):
        return {"values": none, "note": "T and P must be finite and above 0"}
    try:
        real = CP.AbstractState("HEOS", "Methane")
        real.update(CP.PT_INPUTS, P, T)
        phase = real.phase()
        if phase not in GAS_PHASES:
            label = {CP.iphase_liquid: "liquid", CP.iphase_supercritical_liquid: "supercritical liquid",
                     CP.iphase_twophase: "two-phase"}.get(phase, f"phase index {phase}")
            return {"values": none, "note": f"CoolProp gives a {label} state at T = {T} K, P = {P} Pa, not a gas; "
                                            "no gas-phase properties returned. " + NOTE}
        h, s, g = real.hmolar(), real.smolar(), real.gibbsmolar()
        V = 1.0 / real.rhomolar()
        Z = real.compressibility_factor()
        phi = real.fugacity_coefficient(0)
        fug = real.fugacity(0)
        aux = CP.AbstractState("HEOS", "Methane")
        h_ig, s_ig, g_ig = _ideal(aux, T, P)
        h_ref, s_ref, _ = _ideal(aux, T_REF, P_REF)
    except Exception as e:
        return {"values": none, "note": f"CoolProp failed: {type(e).__name__}: {e}"}
    H = h - h_ref
    S = s - s_ref
    full = {
        "H": H,
        "S": S,
        "G": H - T * S,
        "U": H - P * V,
        "V": V,
        "Z": Z,
        "phi": phi,
        "fugacity": fug,
        "H_dep": h - h_ig,
        "S_dep": s - s_ig,
        "G_dep": g - g_ig,
    }
    values, unknown = {}, []
    for k in wanted:
        if k in full:
            values[k] = full[k]
        else:
            values[k] = None
            unknown.append(k)
    note = NOTE
    if T > real.Tmax() or T < real.Tmin():
        note = (f"T = {T} K is outside the equation's stated temperature range ({real.Tmin():.2f} to "
                f"{real.Tmax():.0f} K); CoolProp extrapolates. " + note)
    if unknown:
        note = f"unknown output name(s) {unknown}: None. " + note
    return {"values": values, "note": note}
