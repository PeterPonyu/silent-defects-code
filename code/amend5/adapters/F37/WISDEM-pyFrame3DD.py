"""Simply supported post with a joint at the transverse point load."""
import math
import numpy as np
import pyframe3dd as frame

NOTE = ("Frame3DD local end moments of the lower element at the load joint, kip ft. Local x follows global "
        "+Y from base to top. At zero roll local z points along global +Z; roll uses Frame3DD's positive "
        "member convention. Translations at both pins and a single rigid torsional motion are restrained.")


def _solve(height, load, loc, angle):
    at_pin = loc == 0 or loc == height
    ordinates = np.array([0, height] if at_pin else [0, loc, height], dtype=float)
    ids = np.arange(1, len(ordinates) + 1)
    zeros = np.zeros(len(ids))
    nodes = frame.NodeData(ids, zeros, ordinates, zeros, zeros)
    fixed, free = np.ones(2), np.zeros(2)
    supports = frame.ReactionData(ids[[0, -1]], fixed, fixed, fixed, free, np.array([1., 0.]), free, rigid=1)
    element_ids = ids[:-1]
    one = np.ones(len(element_ids))
    elements = frame.ElementData(element_ids, ids[:-1], ids[1:], one, one, one, one, one, one,
                                 one * 10000, one * 4000, one * angle, one)
    model = frame.Frame(nodes, supports, elements, frame.Options(shear=False, geom=False, dx=-1.0))
    case = frame.StaticLoadCase(0, 0, 0)
    joint = 1 if loc == 0 else 2
    zero = np.zeros(1)
    case.changePointLoads(np.array([joint]), zero, zero, np.array([load]), zero, zero, zero)
    model.addLoadCase(case)
    _, forces, _, _, _, _ = model.run()
    index = 0 if loc == 0 else 1
    return float(forces.Myy[0, index]), float(forces.Mzz[0, index])


KEYS = ("My", "Mz", "M_resultant")


def second(name: str, a: dict) -> dict:
    try:
        height, load, loc, angle = (float(a[k]) for k in ("height", "load", "load_height", "rotation"))
        if not all(map(math.isfinite, (height, load, loc, angle))) or height <= 0 or not 0 <= loc <= height:
            raise ValueError("Expected finite inputs and load height between the pins")
        my, mz = _solve(height, load, loc, angle)
        if not all(map(math.isfinite, (my, mz))):
            raise ValueError("Frame analysis produced nonfinite end forces")
        return {"values": {"My": my, "Mz": mz, "M_resultant": math.hypot(my, mz)}, "note": NOTE}
    except Exception as exc:
        return {"values": dict.fromkeys(KEYS), "note": str(exc)}
