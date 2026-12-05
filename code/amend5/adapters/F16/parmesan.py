"""F16 adapter: wind-record statistics and turbulence kinetic energy from parmesan 2.1.1.

parmesan offers the turbulence kinetic energy per unit mass,
parmesan.turbulence.turbulence_kinetic_energy_per_unit_mass(u, v, w) = (var(u) + var(v) + var(w)) / 2, with the
variances taken about the mean of the series (numpy population variance inside the library); it attaches the unit
J/kg. The adapter passes the components as parmesan quantities in m/s and returns the magnitude in J/kg.

parmesan has no function for the mean, standard deviation or sample count of a series, so wind_record_statistics
returns None for all nine outputs.

Records are read only through the module-level load_record(record), which the integrator replaces at run time.
"""
import numpy as np
import parmesan.turbulence as pturb
from parmesan.units import units

STATS_KEYS = ("u_mean", "v_mean", "w_mean", "u_std", "v_std", "w_std", "u_n", "v_n", "w_n")
TKE_KEY = "turbulence_kinetic_energy"


def load_record(record):
    """Return the record's u, v, w series (m/s) as three equal-length sequences; supplied by the integrator."""
    raise RuntimeError("load_record is not available: the integrator supplies it at run time")


def second(name: str, a: dict) -> dict:
    if name == "wind_record_statistics":
        return {"values": {k: None for k in STATS_KEYS},
                "note": "parmesan 2.1.1 has no function for the mean, standard deviation or sample count of a series"}
    if name != TKE_KEY:
        return {"values": {}, "note": f"unknown tool name {name!r}"}
    try:
        u, v, w = load_record(a.get("record"))
        u, v, w = (np.asarray(x, dtype=float).ravel() for x in (u, v, w))
    except Exception as e:
        return {"values": {TKE_KEY: None}, "note": f"record could not be loaded: {type(e).__name__}: {e}"}
    if not (u.size and u.size == v.size == w.size):
        return {"values": {TKE_KEY: None}, "note": "u, v and w must be non-empty series of equal length"}
    try:
        k = pturb.turbulence_kinetic_energy_per_unit_mass(
            units.Quantity(u, "m/s"), units.Quantity(v, "m/s"), units.Quantity(w, "m/s"))
        value = float(k.m_as("J/kg"))
    except Exception as e:
        return {"values": {TKE_KEY: None}, "note": f"parmesan raised {type(e).__name__}: {e}"}
    return {"values": {TKE_KEY: value}, "units": {TKE_KEY: "J/kg"},
            "note": "unit: J/kg (= m2/s2), the unit parmesan attaches; perturbations about the record mean "
                    "(population variances), no detrending"}
