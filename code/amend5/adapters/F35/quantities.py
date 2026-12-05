"""Convert statutory regional volume units with quantities."""
import math
import re
import quantities as pq


def _parse(raw):
    word = str(raw).strip().replace("³", "^3").replace("µ", "u").replace("μ", "u")
    compact = re.sub(r"[\s_.-]+", "", word.lower())
    regional = compact
    region = "UK"
    for mark, country in (("imperial", "UK"), ("british", "UK"), ("uk", "UK"), ("us", "US")):
        if regional.startswith(mark):
            regional, region = regional[len(mark):], country
            break
        if regional.endswith(mark):
            regional, region = regional[:-len(mark)], country
            break
    customary = {"gal": "gallon", "gallon": "gallon", "qt": "quart", "quart": "quart",
                 "pt": "pint", "pint": "pint", "floz": "fluid_ounce", "fluidounce": "fluid_ounce",
                 "fluidounces": "fluid_ounce"}
    rest = regional.removeprefix("liquid").removesuffix("s")
    if rest in customary:
        return "customary", (customary[rest], region)
    prefixes = {"": "", "m": "milli", "c": "centi", "d": "deci", "k": "kilo", "h": "hecto",
                "da": "deca", "u": "micro", "n": "nano", "p": "pico", "f": "femto", "M": "mega", "G": "giga"}
    if word[-1:] in ("l", "L") and word[:-1] in prefixes:
        return "litre", prefixes[word[:-1]]
    for root in ("litres", "litre", "liters", "liter"):
        if compact.endswith(root) and compact[:-len(root)] in prefixes.values():
            return "litre", compact[:-len(root)]
    cubic = word.replace("**3", "^3").replace("^3", "3").lower().replace("_", " ").strip()
    lengths = {"m": "m", "meter": "m", "metre": "m", "cm": "cm", "centimeter": "cm", "centimetre": "cm",
               "mm": "mm", "millimeter": "mm", "millimetre": "mm", "km": "km", "kilometer": "km",
               "kilometre": "km", "ft": "ft", "foot": "ft", "feet": "ft", "in": "inch", "inch": "inch",
               "inche": "inch", "yd": "yard", "yard": "yard"}
    if cubic.startswith("cubic ") or cubic.endswith("3") or cubic.endswith(" cubed"):
        length = cubic.removeprefix("cubic ").removesuffix(" cubed").removesuffix("3").strip().removesuffix("s")
        if length in lengths:
            return "cubic", lengths[length]
    raise ValueError(f"Unrecognized volume unit {raw!r}")


def _unit(raw):
    kind, member = _parse(raw)
    if kind == "customary":
        label, region = member
        internal = "fluid_ounce" if label == "fluid_ounce" else "liquid_" + label
        return getattr(pq, region + "_" + internal)
    if kind == "litre":
        prefix = {"deca": "deka"}.get(member, member)
        scale = getattr(pq, prefix) if member else 1.0
        return scale * pq.liter
    return getattr(pq, member) ** 3


def second(name: str, a: dict) -> dict:
    try:
        amount = float(a["value"])
        if not math.isfinite(amount):
            raise ValueError("Volume must be finite")
        src, dst = _unit(a["from_unit"]), _unit(a["to_unit"])
        value = ((amount * src) / dst).simplified.magnitude
        return {"values": {name: float(value)}, "note": "Unqualified customary volumes use the UK imperial definitions."}
    except Exception as exc:
        return {"values": {name: None}, "note": str(exc)}
