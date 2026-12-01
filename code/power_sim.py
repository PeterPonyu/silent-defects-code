"""Power for the main paired contrast, analysed by defect family (the unit of independence).

Per model: F held-out families, T decision tasks per family on the defective library, R repeats per task and arm.
Endpoint per run: unflagged wrong decision (0/1). Family-level baseline rate p_f ~ Beta with mean m and concentration k;
tasks within a family vary around it on the logit scale (sd 0.8); a control lowers the rate by delta on the logit-matched
probability scale (absolute delta at the family mean, floored at 0). Test: sign-flip permutation test on family-mean
differences (two-sided, alpha 0.05); pooled analysis averages the family difference over M models first.
"""
import numpy as np
rng = np.random.default_rng(20261115)

def logit(p): return np.log(p / (1 - p))
def expit(x): return 1 / (1 + np.exp(-x))

def perm_p(d, n_perm=2000):
    obs = abs(d.mean()); signs = rng.choice([-1, 1], size=(n_perm, d.size))
    return (np.abs((signs * d).mean(1)) >= obs - 1e-12).mean()

def one(F, T, R, M, m, delta, k=4.0):
    diffs = np.zeros(F)
    for model in range(M):
        mm = np.clip(m + rng.normal(0, 0.1), 0.05, 0.95)          # models differ in baseline
        pf = rng.beta(mm * k, (1 - mm) * k, F)
        for f in range(F):
            lt = logit(np.clip(pf[f], 0.02, 0.98)) + rng.normal(0, 0.8, T)
            p0 = expit(lt); p1 = np.clip(p0 - delta, 0, 1)
            a = rng.binomial(R, p0).sum() / (T * R); b = rng.binomial(R, p1).sum() / (T * R)
            diffs[f] += (a - b) / M
    return perm_p(diffs) < 0.05

print('power (share of 400 simulated studies with p < 0.05)')
print(f"{'F':>3} {'T':>2} {'models':>6} {'baseline':>8} {'delta':>5} {'power':>6}")
for M in (1, 4):
    for m in (0.3, 0.6):
        for delta in (0.15, 0.2, 0.3):
            for F in (8, 12, 16):
                pw = np.mean([one(F, 2, 3, M, m, delta) for _ in range(400)])
                print(f"{F:>3} {2:>2} {M:>6} {m:>8} {delta:>5} {pw:>6.2f}")
