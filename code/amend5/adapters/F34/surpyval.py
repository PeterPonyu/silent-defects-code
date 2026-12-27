"""Use SurPyval's two-parameter Weibull fit and plotting positions."""
import numpy as np
from surpyval import Weibull


def second(name: str, a: dict) -> dict:
    values = {"alpha": None, "beta": None}
    try:
        method = a["method"].upper()
        failures = np.asarray(a["failures"], dtype=float)
        if failures.ndim != 1 or len(failures) < 2 or not np.all(np.isfinite(failures) & (failures > 0)):
            raise ValueError("Expected at least two positive finite failure times")
        shape = a.get("force_beta")
        if shape is not None:
            shape = float(shape)
            if not np.isfinite(shape) or shape <= 0:
                raise ValueError("force_beta must be a finite positive shape")
            values["beta"] = shape
        if method == "MLE":
            fixed = None if shape is None else {"beta": shape}
            model = Weibull.fit(failures, how="MLE", fixed=fixed)
            note = "Complete-data maximum likelihood; plotting positions do not enter this fit."
        elif method in ("RRX", "RRY"):
            if shape is not None:
                return {"values": values, "note": "SurPyval's MPP fitter ignores fixed beta, so only the supplied shape is available."}
            model = Weibull.fit(failures, how="MPP", rr=method[-1].lower(), heuristic="Median")
            note = "SurPyval Median plotting positions (i - 0.3)/(n + 0.4); regression on the requested axis."
        else:
            raise ValueError(f"Unknown method {method!r}")
        values.update(alpha=float(model.params[0]), beta=float(model.params[1]))
        if not all(np.isfinite(v) and v > 0 for v in values.values()):
            raise ValueError("Weibull fit returned a nonpositive or nonfinite parameter")
        return {"values": values, "note": note}
    except Exception as exc:
        return {"values": {"alpha": None, "beta": values["beta"] if a.get("force_beta") is not None else None}, "note": str(exc)}
