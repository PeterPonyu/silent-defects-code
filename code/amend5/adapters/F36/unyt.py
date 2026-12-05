"""Temperature intervals converted to kelvin by unyt."""
import numpy as np
import unyt as u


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
        units = {"k": "K", "c": "degC", "f": "degF", "r": "R"}
        temperatures = u.unyt_array(readings, units[unit]).to("K")
        difference = (temperatures.max() - temperatures.min()).to_value("K")
        return {"values": {name: float(difference)}, "note": "Peak-to-peak temperature interval in kelvin."}
    except Exception as exc:
        return {"values": {name: None}, "note": str(exc)}
