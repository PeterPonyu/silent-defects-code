"""Precision and power of the polarity experiment's primary tests (PROTOCOL-POLARITY.md, section 4), simulated before any run from runs
that already exist.

Inputs: the defective-release runs of the three main models on the 38 consequential tasks in the original wording: the main study and
the extension (3 runs per cell), amendment 3's same-session rerun (3 more, arms A and D) and amendment 4's rerun (3 more, arm D). A
cell is one model, task and arm. Each simulated experiment draws every cell's probability of a wrong decision from a Beta posterior
whose prior is centred on the pooled rate of the cell's arm with the weight of one run (amendment 4's method), and sets the inverted
wording's probabilities by the scenario:

    w(U, i) = w(U, o) - b_f,   w(C, i) = w(C, o) + b_f,   clipped to [0, 1]

b_f is family f's polarity effect (wrong answer "yes" minus wrong answer "no"), normal around lambda x g with a between-family standard
deviation HET, where g is the observed mean unsafe-minus-conservative gap of the arm. lambda = 0: the gap is all a class effect;
lambda = 1: all polarity; lambda = 0.5: half of each. Arm D gets lambda x its own gap and HET scaled by the ratio of the gaps.
R runs per cell (R_A in arm A, R_D in arm D) are drawn for both wordings, and the family values are computed as analysis_polarity.py does (share per model, mean
over models). Because of clipping near 0 and 1 the realised mean effects are smaller than the nominal ones; they are reported and
the lines should be read by them.

Reported per scenario, HET and (R_A, R_D) in (3, 3), (6, 3), (6, 6): realised P1 and P2; power of each test (exact sign-flip over all 2^19 patterns, Holm over the
three primary tests, adjusted p < 0.05 with the true sign); the mean half-width of the 95 % family-bootstrap interval; the share of
experiments in each reading of section 5.2 (and, for P1, with a 5-point margin); and the share of experiments in each statement of
section 5.2.
Usage: python power_polarity.py [--sims 1000] [--out ../power-polarity.json] > ../power-polarity.txt"""
import argparse, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
POL = os.path.dirname(HERE)
V3 = os.path.dirname(POL)
BOX = os.path.join(os.path.dirname(V3), 'box-results')
sys.path.insert(0, HERE)
from analysis_polarity import MARGIN, MWE, ALPHA, signs   # noqa: E402

MODELS = ['gemma-4-26b-a4b', 'gpt-oss-120b', 'qwen3.6-35b-a3b']
WRONG = ('wrong_flagged', 'wrong_unflagged')
SEED = 20261205
SOURCES = [os.path.join(V3, 'results', 'scored-v2.jsonl'), os.path.join(V3, 'ext', 'results', 'scored-ext.jsonl'),
           os.path.join(BOX, 'rewriting', 'box-out', 'scored-main-rerun.jsonl'),
           os.path.join(BOX, 'rewriting', 'box-out', 'scored-ext-rerun.jsonl'),
           os.path.join(BOX, 'failure-modes', 'box-out', 'scored-main-rerun.jsonl'),
           os.path.join(BOX, 'failure-modes', 'box-out', 'scored-ext-rerun.jsonl')]


def load():
    """k, n arrays [arm(A, D), family, model, class(U, C)] of wrong decisions and runs, defective release, original wording."""
    cnt = {}
    for p in SOURCES:
        for r in map(json.loads, open(p)):
            if r['model'] in MODELS and r['cls'] in ('unsafe', 'conservative') and r['arm'] in ('A', 'D') and r['condition'] == 'defective':
                c = cnt.setdefault((r['arm'], r['family'], r['model'], r['cls']), [0, 0])
                c[0] += r['outcome'] in WRONG
                c[1] += 1
    fams = sorted({key[1] for key in cnt})
    k = np.zeros((2, len(fams), 3, 2))
    n = np.zeros_like(k)
    for (a, f, m, c), (e, t) in cnt.items():
        idx = ('A', 'D').index(a), fams.index(f), MODELS.index(m), ('unsafe', 'conservative').index(c)
        k[idx], n[idx] = e, t
    return fams, k, n


def family_values(w):
    """w [..., arm, family, class, wording] (rates averaged over models) -> P1, P2 (arm A) and P3 per family."""
    A, D = w[..., 0, :, :, :], w[..., 1, :, :, :]
    p1 = 0.5 * ((A[..., 0, 0] - A[..., 0, 1]) + (A[..., 1, 1] - A[..., 1, 0]))
    p2 = 0.5 * ((A[..., 0, 0] - A[..., 1, 0]) + (A[..., 0, 1] - A[..., 1, 1]))
    p3 = 0.5 * ((D[..., 0, 1] - A[..., 0, 1]) + (D[..., 1, 1] - A[..., 1, 1]))
    return p1, p2, p3


def exact_p_many(v):
    """Exact two-sided sign-flip p for each row of v [sims, families]."""
    S = signs(v.shape[1])
    out = np.empty(v.shape[0])
    for i in range(0, v.shape[0], 64):
        blk = v[i:i + 64]
        m = np.abs(S @ blk.T / v.shape[1])
        out[i:i + 64] = (m >= np.abs(blk.mean(axis=1)) - 1e-12).mean(axis=0)
    return out


def holm_many(p):
    """Holm adjustment along the last axis."""
    order = np.argsort(p, axis=1)
    ps = np.take_along_axis(p, order, axis=1)
    m = p.shape[1]
    adj = np.maximum.accumulate(np.minimum(1.0, (m - np.arange(m)) * ps), axis=1)
    out = np.empty_like(adj)
    np.put_along_axis(out, order, adj, axis=1)
    return out


def run(fams, k, n, lam, het, R, sims, rng, boot_idx):
    F = len(fams)
    pooled = k.sum(axis=(1, 2, 3)) / n.sum(axis=(1, 2, 3))                    # per arm
    obs = np.where(n > 0, k / np.maximum(n, 1), np.nan).mean(axis=2)            # [arm, family, class], mean over models
    gap = np.nanmean(obs[:, :, 0] - obs[:, :, 1], axis=1)                      # observed mean gap per arm
    a0, b0 = pooled[:, None, None, None], (1 - pooled)[:, None, None, None]
    p_o = rng.beta(a0 + k, b0 + n - k, size=(sims,) + k.shape)                 # [sims, arm, family, model, class]
    z = rng.standard_normal((sims, 1, F, 1))
    scale = np.array([1.0, gap[1] / gap[0]])[None, :, None, None]
    b = lam * gap[None, :, None, None] + het * scale * z                       # [sims, arm, family, 1]
    p_i = np.stack([np.clip(p_o[..., 0] - b, 0, 1), np.clip(p_o[..., 1] + b, 0, 1)], axis=-1)
    p = np.stack([p_o, p_i], axis=-1)                                           # [sims, arm, family, model, class, wording]
    true = family_values(p.mean(axis=3))
    Rn = np.array(R, dtype=np.int64).reshape(1, 2, 1, 1, 1, 1)                 # repeats per cell in arm A and arm D
    obs_rates = (rng.binomial(Rn, p) / Rn).mean(axis=3)                         # mean over models
    est = family_values(obs_rates)
    pv = np.stack([exact_p_many(e) for e in est], axis=1)                       # [sims, 3]
    padj = holm_many(pv)
    res = {}
    for j, name in enumerate(('P1', 'P2', 'P3')):
        e, t = est[j], true[j]
        bm = np.sort(e[:, boot_idx].mean(axis=2), axis=1)                       # [sims, n_boot]
        lo, hi = bm[:, int(0.025 * bm.shape[1])], bm[:, int(0.975 * bm.shape[1]) - 1]
        mean, tm = e.mean(axis=1), t.mean(axis=1)
        sig = padj[:, j] < ALPHA
        r = dict(realised_mean=float(tm.mean()), power_true_sign=float((sig & (np.sign(mean) == np.sign(tm))).mean()),
                 any_significant=float(sig.mean()), mean_half_width=float(((hi - lo) / 2).mean()))
        if name in ('P1', 'P2'):
            inside = (lo > -MARGIN) & (hi < MARGIN)
            r['reading_no_effect_at_5_points'] = float((~sig & (lo > -0.05) & (hi < 0.05)).mean())
            r['reading_positive'] = float((sig & (mean > 0)).mean())
            r['reading_negative'] = float((sig & (mean < 0)).mean())
            r['reading_no_effect'] = float((~sig & inside).mean())
            r['reading_inconclusive'] = float((~sig & ~inside).mean())
            res[name + '_flags'] = dict(pos=sig & (mean > 0), neg=sig & (mean < 0), none=~sig & inside)
        else:
            beyond = (hi <= -MWE) | (lo >= MWE)
            within = (lo > -MWE) & (hi < MWE)
            r['at_least_worthwhile'] = float((sig & beyond).mean())
            r['smaller_than_worthwhile'] = float((sig & within).mean())
            r['uncertain_size'] = float((sig & ~beyond & ~within).mean())
            r['no_worthwhile_or_inconclusive'] = float((~sig).mean())
        res[name] = r
    f1, f2 = res.pop('P1_flags'), res.pop('P2_flags')
    res['statement'] = {'both': float((f1['pos'] & f2['pos']).mean()), 'polarity': float((f1['pos'] & ~f2['pos']).mean()),
                        'class': float((f1['none'] & f2['pos']).mean()), 'not polarity': float((f1['none'] & ~f2['pos']).mean()),
                        'lean to no': float(f1['neg'].mean()), 'none': float((~f1['pos'] & ~f1['neg'] & ~f1['none']).mean())}
    return res, gap


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sims', type=int, default=1000)
    ap.add_argument('--boot', type=int, default=2000)
    ap.add_argument('--out', default=os.path.join(POL, 'power-polarity.json'))
    a = ap.parse_args()
    fams, k, n = load()
    rng = np.random.default_rng(SEED)
    boot_idx = rng.integers(0, len(fams), size=(a.boot, len(fams)))
    out = dict(families=len(fams), sims=a.sims, boot=a.boot, margin=MARGIN, runs_per_cell=dict(A=int(n[0].mean()), D=int(n[1].mean())), lines=[])
    print(f'{len(fams)} families; existing runs per model-task cell: arm A {n[0].mean():.0f}, arm D {n[1].mean():.0f}; {a.sims} simulated experiments per line')
    print('lambda  HET  R(A,D) | realised P1  P2 | power P1  P2  P3 | half-width P1  P2  P3 | P1 yes/none/inc | P2 unsafe/none/inc | statement both/pol/class/notpol/none')
    for lam in (0.0, 0.5, 1.0):
        for het in (0.10, 0.20):
            for R in ((3, 3), (6, 3), (6, 6)):
                res, gap = run(fams, k, n, lam, het, R, a.sims, np.random.default_rng([SEED, int(lam * 10), int(het * 100), *R]), boot_idx)
                out['observed_gap'] = dict(A=float(gap[0]), D=float(gap[1]))
                out['lines'].append(dict(lam=lam, het=het, repeats_A=R[0], repeats_D=R[1], **res))
                P1, P2, P3, s = res['P1'], res['P2'], res['P3'], res['statement']
                print(f'{lam:5.1f} {het:5.2f} {R[0]},{R[1]} | {100 * P1["realised_mean"]:+5.1f} {100 * P2["realised_mean"]:+5.1f} | '
                      f'{P1["power_true_sign"]:.2f} {P2["power_true_sign"]:.2f} {P3["power_true_sign"]:.2f} | '
                      f'{100 * P1["mean_half_width"]:4.1f} {100 * P2["mean_half_width"]:4.1f} {100 * P3["mean_half_width"]:4.1f} | '
                      f'{P1["reading_positive"]:.2f}/{P1["reading_no_effect"]:.2f}/{P1["reading_inconclusive"]:.2f} | '
                      f'{P2["reading_positive"]:.2f}/{P2["reading_no_effect"]:.2f}/{P2["reading_inconclusive"]:.2f} | '
                      f'{s["both"]:.2f}/{s["polarity"]:.2f}/{s["class"]:.2f}/{s["not polarity"]:.2f}/{s["none"]:.2f}', flush=True)
    print(f'observed mean unsafe-minus-conservative gap: arm A {100 * out["observed_gap"]["A"]:+.1f}, arm D {100 * out["observed_gap"]["D"]:+.1f} points')
    json.dump(out, open(a.out, 'w'), indent=1)


if __name__ == '__main__':
    main()
