"""Process one full 10 Hz ensemble in instrument coordinates."""
import numpy as np
from dolfyn import VelBinner
from dolfyn.io.base import _create_dataset
from dolfyn.velocity import Velocity

STATS = [f"{axis}_{stat}" for stat in ("mean", "std", "n") for axis in "uvw"]


def load_record(record):
    raise LookupError("The worker supplies the record loader")


def second(name: str, a: dict) -> dict:
    keys = STATS if name == "wind_record_statistics" else [name]
    try:
        wind = np.asarray(load_record(a["record"]), dtype=float)
        if wind.ndim != 2 or wind.shape[0] != 3 or wind.shape[1] == 0:
            raise ValueError("Expected three equal, nonempty component series")
        if not np.isfinite(wind).all():
            raise ValueError("Record contains nonfinite wind readings")
        n = wind.shape[1]
        binner = VelBinner(n_bin=n, fs=10)
        if name == "wind_record_statistics":
            means = binner.mean(wind).ravel()
            deviations = binner.std(wind).ravel()
            values = {}
            for i, axis in enumerate("uvw"):
                values[f"{axis}_mean"] = float(means[i])
                values[f"{axis}_std"] = float(deviations[i])
                values[f"{axis}_n"] = float(n)
            return {"values": values, "note": "DOLfYN whole-bin mean and population standard deviation in m/s."}
        data = _create_dataset({
            "data_vars": {"vel": wind}, "coords": {"time": np.arange(n) / 10},
            "attrs": {}, "units": {"vel": "m s-1"}, "long_name": {}, "standard_name": {},
        })
        components = binner.calc_tke(data.vel, detrend=False)
        energy = Velocity({"tke_vec": components}).tke
        return {"values": {name: float(energy.item())}, "units": {name: energy.attrs["units"]},
                "note": "DOLfYN TKE in m²/s², demeaned over the whole record."}
    except Exception as exc:
        return {"values": dict.fromkeys(keys), "note": str(exc)}
