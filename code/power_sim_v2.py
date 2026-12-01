"""Power for the primary contrast with the stage-1 corpus: 12 families, 3 open models, 2 consequential tasks per family, 3 repeats, family
as the unit, sign-flip test (two-sided, alpha 0.05) and Holm over three contrasts (power shown at alpha 0.05/3 as the conservative step).
Endpoint: wrong decision delivered (flagged or not). Applicability of each control from the agent-free evaluation (stage 1):
the guard detects the defect in 5 of 12 families, the cross-check in 11 of 12 (12 with partial coverage in one). Same structure as the
earlier stress test, which this replaces. Usage: python power_sim_v2.py > power_sim_v2.txt"""
import numpy as np

rng = np.random.default_rng(20261116)


def expit(x):
    return 1 / (1 + np.exp(-x))


def logit(p):
    return np.log(p / (1 - p))


def signflip_p(d):
    k = d.size
    signs = np.array(np.meshgrid(*[[1, -1]] * k)).reshape(k, -1).T          # exact: 2^12 = 4096 sign patterns
    obs = abs(d.mean())
    return (np.abs((signs * d).mean(1)) >= obs - 1e-12).mean()


def study(F=12, T=2, R=3, base=(0.45, 0.45, 0.45), corr_sd=1.2, delta=0.2, n_app=12, het_sd=0.0, jitter=0.1):
    shared = rng.normal(0, corr_sd, F)
    app = np.zeros(F, bool)
    app[rng.choice(F, n_app, replace=False)] = True
    dfam = np.where(app, delta, 0.0)
    if het_sd:
        dfam = np.where(app, np.clip(dfam + rng.normal(0, het_sd, F), -0.1, 0.9), 0.0)
    diffs = np.zeros(F)
    for m0 in base:
        m = np.clip(m0 + rng.normal(0, jitter), 0.02, 0.95)
        pf = expit(logit(m) + shared)
        for f in range(F):
            p0 = expit(logit(np.clip(pf[f], 0.02, 0.98)) + rng.normal(0, 0.8, T))
            p1 = np.clip(p0 - dfam[f], 0, 1)
            diffs[f] += (rng.binomial(R, p0).sum() - rng.binomial(R, p1).sum()) / (T * R) / len(base)
    p = signflip_p(diffs)
    return p < 0.05, p < 0.05 / 3, diffs.mean()


def run(label, n=500, **kw):
    r = np.array([study(**kw) for _ in range(n)])
    print(f'{label:<70} power p<.05 = {r[:, 0].mean():.2f}   p<.05/3 = {r[:, 1].mean():.2f}   mean estimate = {r[:, 2].mean():.3f}')


if __name__ == '__main__':
    print('Primary contrast, 12 families x 2 consequential tasks x 3 repeats, 3 open models; family difficulty shared across models (logit sd 1.2)')
    for b in (0.3, 0.45, 0.6):
        run(f'checklist-like: applies to all 12, delta .20, heterogeneity sd .20, baseline {b}', base=(b, b, b), delta=0.20, het_sd=0.20)
    for b in (0.3, 0.45, 0.6):
        run(f'guard-like: applies to 5 of 12, delta .40 there, sd .20, baseline {b}', base=(b, b, b), delta=0.40, n_app=5, het_sd=0.20)
        run(f'guard-like: applies to 5 of 12, delta .30 there, sd .20, baseline {b}', base=(b, b, b), delta=0.30, n_app=5, het_sd=0.20)
    for b in (0.3, 0.45, 0.6):
        run(f'cross-check-like: applies to 11 of 12, delta .30, sd .20, baseline {b}', base=(b, b, b), delta=0.30, n_app=11, het_sd=0.20)
    run('models differ: baselines .6/.45/.15, checklist-like delta .20 sd .20', base=(0.6, 0.45, 0.15), delta=0.20, het_sd=0.20)
    run('null (delta 0): type-I check', base=(0.45, 0.45, 0.45), delta=0.0)
