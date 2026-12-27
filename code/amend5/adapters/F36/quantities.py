"""Temperature intervals converted to kelvin by quantities."""
import numpy as np
import quantities as pq


def _unit(raw):
    text = str(raw).strip().lower().replace("°", "deg").replace("_", "").replace(" ", "")
    for initial, label in (("k", "kelvin"), ("c", "celsius"), ("f", "fahrenheit"), ("r", "rankine")):
        if text in (initial, label, "deg" + initial, "degree" + label, "degrees" + label, label + "s"):
            return initial
    raise ValueError(f"Unknown temperature unit {raw!r}")


def second(name: str, a: dict) -> dict:
    try:
        readings = np.asarray(a["readings"], dtype=float)
        if readings.ndim != 1 or readings.size == 0 or not np.isfinite(readings).all():
            raise ValueError("Expected a nonempty sequence of finite temperatures")
        unit = _unit(a["unit"])
        units = {"k": pq.K, "c": pq.degC, "f": pq.degF, "r": pq.degR}
        temperatures = pq.Quantity(readings, units[unit])
        difference = (temperatures.max() - temperatures.min()).rescale(pq.K).magnitude
        return {"values": {name: float(difference)}, "note": "Peak-to-peak temperature interval in kelvin."}
    except Exception as exc:
        return {"values": {name: None}, "note": str(exc)}
