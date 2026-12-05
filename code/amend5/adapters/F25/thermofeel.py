"""Wet-bulb temperature returned in degrees Celsius."""
import math
import thermofeel as tf


def _unit(text):
    return str(text).strip().lower().replace("°", "deg").replace("_", "").replace(" ", "")


def _celsius(value, unit):
    scales = {
        "c": (1, 0), "degc": (1, 0), "celsius": (1, 0), "degreecelsius": (1, 0), "degreescelsius": (1, 0),
        "k": (1, -273.15), "kelvin": (1, -273.15), "degk": (1, -273.15),
        "f": (5 / 9, -32 * 5 / 9), "degf": (5 / 9, -32 * 5 / 9), "fahrenheit": (5 / 9, -32 * 5 / 9),
        "degreefahrenheit": (5 / 9, -32 * 5 / 9), "degreesfahrenheit": (5 / 9, -32 * 5 / 9),
        "r": (5 / 9, -273.15), "degr": (5 / 9, -273.15), "rankine": (5 / 9, -273.15),
        "degreerankine": (5 / 9, -273.15), "degreesrankine": (5 / 9, -273.15),
    }
    if unit not in scales:
        raise ValueError(f"Unrecognized temperature unit {unit!r}")
    scale, offset = scales[unit]
    return float(value) * scale + offset


def _inputs(a):
    units = {"pa": 1, "pascal": 1, "pascals": 1, "kpa": 1000, "kilopascal": 1000, "kilopascals": 1000,
             "hpa": 100, "hectopascal": 100, "hectopascals": 100, "mbar": 100, "mb": 100,
             "millibar": 100, "millibars": 100, "bar": 100000, "bars": 100000, "mpa": 1e6,
             "atm": 101325, "atmosphere": 101325, "psi": 6894.757293168, "psia": 6894.757293168,
             "inhg": 3386.389, "torr": 101325 / 760, "mmhg": 133.322387415}
    pressure_unit = _unit(a["pressure_unit"])
    if pressure_unit not in units:
        raise ValueError(f"Unrecognized pressure unit {pressure_unit!r}")
    p = float(a["pressure"]) * units[pressure_unit]
    temp_unit = _unit(a["temperature_unit"])
    dry, dew = (_celsius(a[k], temp_unit) for k in ("temperature", "dewpoint"))
    if p <= 0 or dew > dry or not all(map(math.isfinite, (p, dry, dew))):
        raise ValueError("Expected a positive pressure and finite temperatures with dew point at or below dry bulb")
    return p, dry, dew


def second(name: str, a: dict) -> dict:
    try:
        pressure, dry, dew = _inputs(a)
        rh = tf.calculate_relative_humidity_percent(dry + 273.15, dew + 273.15)
        value = tf.calculate_wbt(dry, rh)
        value = float(value)
        if not math.isfinite(value):
            raise ValueError("The library returned a nonfinite temperature")
        return {"values": {name: value}, "units": {name: "degC"},
                "note": "thermofeel wet-bulb temperature in °C, Stull approximation at standard pressure; the library has no pressure argument."}
    except Exception as exc:
        return {"values": {name: None}, "note": str(exc)}
