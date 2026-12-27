"""Two elastic OpenSees beam elements, with a load joint between pinned supports."""
import math
from opensees.openseespy import Model

NOTE = ("OpenSees local resisting moments of the lower element at the load joint, kip ft. The local x axis is "
        "global +Y. At zero rotation local z is global +Z; positive rotation follows the right-hand rule about "
        "local x. The two pins restrain translations, with one restraint to remove rigid torsional rotation.")


def _solve(height, load, loc, angle):
    interior = 0 < loc < height
    ordinates = [0., loc, height] if interior else [0., height]
    model = Model("basic", "-ndm", 3, "-ndf", 6)
    commands = [f"node {n} 0 {y:.17g} 0" for n, y in enumerate(ordinates, 1)]
    roll = math.radians(angle)
    commands += [
        "fix 1 1 1 1 0 1 0", f"fix {len(ordinates)} 1 1 1 0 0 0",
        f"geomTransf Linear 1 {math.sin(roll):.17g} 0 {math.cos(roll):.17g}",
    ]
    for base in range(1, len(ordinates)):
        commands.append(f"element elasticBeamColumn {base} {base} {base + 1} 1 10000 4000 1 1 1 1")
    joint = 1 if loc == 0 else 2
    commands += ["timeSeries Linear 1", f"pattern Plain 1 1 {{ load {joint} 0 0 {load:.17g} 0 0 0 }}",
                 "constraints Plain", "numberer RCM", "system BandGeneral", "algorithm Linear",
                 "integrator LoadControl 1", "analysis Static", "analyze 1"]
    result = model.eval("\n".join(commands))
    if int(result) != 0:
        raise ValueError(f"OpenSees analysis returned {result}")
    forces = [float(x) for x in model.eval("eleResponse 1 localForce").split()]
    index = 4 if loc == 0 else 10
    return forces[index], forces[index + 1]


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
