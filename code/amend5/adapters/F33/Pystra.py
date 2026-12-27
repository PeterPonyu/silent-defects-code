"""Pystra first-order reliability solution for independent stress and strength."""
import math
import numpy as np
import pystra as ps


def _distribution(label, spec):
    family = spec["family"].lower()
    if family == "weibull":
        scale, shape = float(spec["alpha"]), float(spec["beta"])
        if min(scale, shape) <= 0:
            raise ValueError("Weibull scale and shape must be positive")
        return ps.Weibull(label, scale, shape, input_type="parameters")
    mu, sigma = float(spec["mu"]), float(spec["sigma"])
    if sigma <= 0:
        raise ValueError("Standard deviation must be positive")
    if family == "normal":
        return ps.Normal(label, mu, sigma)
    if family == "lognormal":
        return ps.Lognormal(label, mu, sigma, input_type="parameters")
    raise ValueError(f"Unknown distribution {family!r}")


def second(name: str, a: dict) -> dict:
    try:
        model = ps.StochasticModel()
        for label in ("stress", "strength"):
            model.addVariable(_distribution(label, a[label]))
        limit = ps.LimitState(lambda stress, strength: strength - stress)
        analysis = ps.Form(stochastic_model=model, limit_state=limit)
        analysis.run()
        probability = float(np.asarray(analysis.getFailure()).item())
        if not math.isfinite(probability) or not 0 <= probability <= 1:
            raise ValueError("Pystra did not yield a finite failure probability")
        return {"values": {name: probability}, "note": "Dimensionless first-order reliability estimate (FORM), independent marginals."}
    except Exception as exc:
        return {"values": {name: None}, "note": str(exc)}
