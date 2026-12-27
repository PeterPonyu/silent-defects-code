"""UQpy first-order reliability solution for independent stress and strength."""
import math
import UQpy as uq
from UQpy.run_model.model_execution.PythonModel import PythonModel


class Interference(PythonModel):
    """In-memory UQpy model with scalar safety margin strength minus stress."""

    def __init__(self, signs):
        self.model_is_class = False
        self.signs = signs

    def execute_single_sample(self, index, sample):
        stress, strength = sample[0] * self.signs
        return strength - stress


def _distribution(spec):
    family = spec["family"].lower()
    if family == "weibull":
        scale, shape = float(spec["alpha"]), float(spec["beta"])
        if min(scale, shape) <= 0:
            raise ValueError("Weibull scale and shape must be positive")
        # UQpy's type-III extreme-value distribution describes minus a positive Weibull variate.
        reflected = uq.GeneralizedExtreme(c=1 / shape, loc=-scale, scale=scale / shape)
        return reflected, -1
    mu, sigma = float(spec["mu"]), float(spec["sigma"])
    if sigma <= 0:
        raise ValueError("Standard deviation must be positive")
    if family == "normal":
        return uq.Normal(loc=mu, scale=sigma), 1
    if family == "lognormal":
        return uq.Lognormal(s=sigma, scale=math.exp(mu)), 1
    raise ValueError(f"Unknown distribution {family!r}")


def second(name: str, a: dict) -> dict:
    try:
        distributions, signs = zip(*(_distribution(a[label]) for label in ("stress", "strength")))
        solver = uq.FORM(list(distributions), uq.RunModel(Interference(signs)), seed_u=[0., 0.])
        if not solver.iterations or solver.iterations[-1] >= solver.n_iterations:
            raise ValueError("UQpy FORM failed to converge")
        probability = float(solver.failure_probability[-1])
        if not math.isfinite(probability) or not 0 <= probability <= 1:
            raise ValueError("UQpy did not yield a finite failure probability")
        return {"values": {name: probability}, "note": "Dimensionless first-order reliability estimate (FORM), independent marginals."}
    except Exception as exc:
        return {"values": {name: None}, "note": str(exc)}
