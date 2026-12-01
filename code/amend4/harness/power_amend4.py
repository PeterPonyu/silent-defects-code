"""Precision and power of the primary tests of PROTOCOL-AMEND4.md, simulated before any run from runs that already exist.

Inputs (existing scored runs of the three main models on the 38 consequential tasks): arm B from the main study and the extension
(3 runs per cell), arm D from those and from the rerun of the final experiment (6 runs per cell). A cell is one model, task and
library release. Each simulated experiment draws every cell's probability from a Beta posterior whose prior is centred on the pooled
rate of the cell's arm and release with the weight of one run (so cells without an event stay near the low pooled rate), sets the
probability of the new condition by the scenario, draws R runs per cell for the comparator and the new condition, and computes the
family-level contrast exactly as analysis_amend4.py does (share per model, mean over models, difference per family).

Scenarios
  P1, G2  shared D (or the gate passing a shared failure) minus arm B, wrong decisions, defective release: probability = arm B's + d_f
  P2      swap D minus arm D, runs not correct, corrected release:                                      probability = arm D's + d_f
  G1      gate minus arm D, wrong decisions, defective release:                                         probability = arm D's x (1 - k_f)
with d_f (or k_f) normal around the scenario's mean with a between-family standard deviation HET, also when the mean is 0 (except
for P2, whose comparator is near zero, so that a scatter around no effect would be clipped into a cost), and probabilities clipped
to [0, 1]; the realised mean effect is therefore reported and is what the lines should be read by (near a
bound, clipping moves it away from the nominal value).

Reported per scenario and number of repeats R: the realised mean effect; power of the two-sided sign-flip test at 0.05 and at 0.05/4
(the strictest Holm step for four primary tests); the mean half-width of the 95 % family-bootstrap interval; and the share of
experiments in each reading of the protocol, taking 0.05/4 for the adjusted p (conservative). Also the width of the interval of
beta*.
Usage: python power_amend4.py [--sims 1000] [--het 0.20] > ../power-amend4.txt"""
import argparse, json, os
import numpy as np
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
AMEND4 = os.path.dirname(HERE)
V3 = os.path.dirname(AMEND4)
MODELS = ['gemma-4-26b-a4b', 'gpt-oss-120b', 'qwen3.6-35b-a3b']
CONSEQ = ('unsafe', 'conservative')
WRONG = ('wrong_flagged', 'wrong_unflagged')
SEED = 20261118
MWE = 0.20
COST = 0.05
STEP = 0.05 / 4


def load(rerun_dir):
    """counts[(arm, condition)][family][(model, task)] = [events, runs] with the event 'wrong decision' for the defective release and
    'not correct' for the corrected release."""
    srcs = [os.path.join(V3, 'results', 'scored-v2.jsonl'), os.path.join(V3, 'ext', 'results', 'scored-ext.jsonl')]
    srcs += [os.path.join(rerun_dir, f'scored-{s}-rerun.jsonl') for s in ('main', 'ext')]
    counts = {}
    for p in srcs:
        for r in map(json.loads, open(p)):
            if r['model'] not in MODELS or r['cls'] not in CONSEQ or r['arm'] not in ('B', 'D'):
                continue
            ev = r['outcome'] in WRONG if r['condition'] == 'defective' else r['outcome'] != 'correct'
            c = counts.setdefault((r['arm'], r['condition']), {}).setdefault(r['family'], {}).setdefault((r['model'], r['task']), [0, 0])
            c[0] += int(ev)
            c[1] += 1
    return counts


def arrays(counts, key, fams):
    """k and n as arrays [family, model, task-in-family]."""
    k = np.zeros((len(fams), len(MODELS), 2))
    n = np.zeros_like(k)
    for i, f in enumerate(fams):
        tasks = sorted({t for (_, t) in counts[key][f]})
        assert len(tasks) == 2, (f, tasks)
        for j, m in enumerate(MODELS):
            for t, task in enumerate(tasks):
                k[i, j, t], n[i, j, t] = counts[key][f][(m, task)]
    return k, n


def signflip_p(d, rng, flips):
    """Two-sided sign-flip p-values for a batch of experiments d[sim, family] from random sign assignments (the analysis is exact)."""
    obs = np.abs(d.mean(1))
    ge = np.zeros(d.shape[0])
    for _ in range(flips // 500):
        s = rng.choice([-1.0, 1.0], size=(500, 1, d.shape[1]))
        ge += (np.abs((s * d[None]).mean(2)) >= obs[None] - 1e-12).sum(0)
    return ge / (flips // 500 * 500)


def family_rate(p, R, rng):
    """Simulated family-level rates [sim, family]: share per model over its tasks' runs, mean over models."""
    x = rng.binomial(R, p)                                  # [sim, family, model, task]
    return (x.sum(3) / (R * p.shape[3])).mean(2)


def simulate(base, new_p, R, rng, flips, kind):
    """base, new_p: functions -> probabilities [sim, family, model, task] for the comparator and the new condition."""
    p0 = base()
    p1 = new_p(p0)
    d = family_rate(p1, R, rng) - family_rate(p0, R, rng)
    F = d.shape[1]
    pv = signflip_p(d, rng, flips)
    idx = rng.integers(0, F, size=(400, F))
    bm = np.sort(d[:, idx].mean(2), axis=1)                # 400 family-bootstrap means per experiment
    lo, hi = bm[:, 9], bm[:, 389]
    sig = pv < STEP
    if kind == 'cost':                                      # P2: a cost on correct work, read against the 5-point bound
        read = {'within 5-point bound': hi <= COST, 'cost': (hi > COST) & sig, 'inconclusive': (hi > COST) & ~sig}
    else:
        beyond = (lo > MWE) | (hi < -MWE)
        inside = (lo > -MWE) & (hi < MWE)
        read = {'at least worthwhile': sig & beyond, 'smaller than worthwhile': sig & inside, 'uncertain size': sig & ~beyond & ~inside,
                'no worthwhile difference': ~sig & inside, 'inconclusive': ~sig & ~inside}
    return dict(true=float((p1 - p0).mean()), est=float(d.mean()), power05=float((pv < 0.05).mean()), power_holm=float(sig.mean()),
                half=float(((hi - lo) / 2).mean()), reading={k: float(v.mean()) for k, v in read.items()})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--rerun-dir', default=os.path.join(os.path.dirname(V3), 'box-results', 'rewriting', 'box-out'))
    ap.add_argument('--sims', type=int, default=1000)
    ap.add_argument('--flips', type=int, default=2000)
    ap.add_argument('--het', type=float, default=0.20, help='between-family standard deviation of the effect')
    a = ap.parse_args()
    HET = a.het
    rng = np.random.default_rng(SEED)
    counts = load(a.rerun_dir)
    fams = sorted(counts[('B', 'defective')])
    assert len(fams) == 19
    S = a.sims

    def posterior(key):
        k, n = arrays(counts, key, fams)
        m = k.sum() / n.sum()                              # pooled rate of this arm and release: the prior's centre, weight one run
        return lambda: rng.beta(k + m, n - k + 1 - m, size=(S,) + k.shape)
    shift = lambda d: (lambda p0: np.clip(p0 + rng.normal(d, HET, size=(S, len(fams), 1, 1)), 0, 1))
    # a cost measured from a rate near zero cannot scatter around no effect (clipping would turn the scatter into a cost)
    shift_cost = lambda d: (shift(d) if d else (lambda p0: p0))
    scale = lambda k: (lambda p0: np.clip(p0 * (1 - rng.normal(k, HET, size=(S, len(fams), 1, 1))), 0, 1))

    print('Precision and power of the primary tests, simulated from existing runs (three models, 19 families, 2 consequential tasks each).')
    print(f'{S} simulated experiments per line; between-family standard deviation of the effect {HET}; seed {SEED}.')
    print('Read each line by its realised effect ("true"), not by the nominal d or k.\n')
    for key in (('B', 'defective'), ('D', 'defective'), ('B', 'corrected'), ('D', 'corrected')):
        k, n = arrays(counts, key, fams)
        fr = (k.sum(2) / n.sum(2)).mean(1)
        sim = posterior(key)().mean()
        print(f'existing data, arm {key[0]}, {key[1]} release: pooled {fr.mean():.3f} (simulated cells average {sim:.3f}), families at 0: '
              f'{(fr == 0).sum()}, at 1: {(fr == 1).sum()}, runs per cell {int(n.min())}')
    for R in (2, 3, 4):
        r = simulate(posterior(('D', 'defective')), lambda p0: p0, R, rng, a.flips, 'benefit')
        print(f'retest of arm D (the same probabilities twice), R={R}: half-width of the 95 % interval {r["half"]:.3f}, p<.05 in {r["power05"]:.3f}')
    print()
    print(f'{"test":7} {"scenario":46} {"R":>2} {"true":>6} {"est.":>6} {"p<.05":>6} {"Holm":>6} {"half":>6}  share of experiments by reading')
    rows = []
    for name, key, label, effects, mk, kind in (
            ('P1, G2', ('B', 'defective'), 'shared - B, wrong, defective', (0.0, 0.10, 0.15, 0.20, 0.30), shift, 'benefit'),
            ('P2', ('D', 'corrected'), 'swap D - D, not correct, corrected', (0.0, 0.05, 0.10, 0.20, 0.40), shift_cost, 'cost'),
            ('G1', ('D', 'defective'), 'gate - D, wrong, defective', (0.0, 0.5, 0.9), scale, 'benefit')):
        for e in effects:
            for R in (2, 3, 4):
                r = simulate(posterior(key), mk(e), R, rng, a.flips, kind)
                tag = f'{label}, {"k" if mk is scale else "d"}={e:g}'
                rd = '; '.join(f'{k} {v:.2f}' for k, v in r['reading'].items() if v >= 0.005)
                print(f'{name:7} {tag:46.46} {R:>2} {r["true"]:>6.3f} {r["est"]:>6.3f} {r["power05"]:>6.2f} {r["power_holm"]:>6.2f} {r["half"]:>6.3f}  {rd}')
                rows.append(dict(test=name, effect=e, repeats=R, **r))
    # beta*: width of the family-bootstrap interval when shared failures raise wrong decisions above arm B's by d
    print('\nbeta* = (w_B - w_D) / (w_shared - w_D): median estimate and median width of its 95 % family-bootstrap interval (300 experiments, 500 resamples)')
    kB, nB = arrays(counts, ('B', 'defective'), fams)
    kD, nD = arrays(counts, ('D', 'defective'), fams)
    for d in (0.0, 0.10, 0.20):
        for R in (2, 3, 4):
            est, width = [], []
            for _ in range(300):
                mB, mD = kB.sum() / nB.sum(), kD.sum() / nD.sum()
                pB = rng.beta(kB + mB, nB - kB + 1 - mB)
                pD = rng.beta(kD + mD, nD - kD + 1 - mD)
                pS = np.clip(pB + rng.normal(d, HET, size=(len(fams), 1, 1)), 0, 1)
                fB, fD, fS = (family_rate(p[None], R, rng)[0] for p in (pB, pD, pS))

                def bstar(i):
                    den = fS[i].mean() - fD[i].mean()
                    gain = fB[i].mean() - fD[i].mean()
                    return float(np.clip(gain / den, 0, 1)) if den > 0 else (1.0 if gain > 0 else 0.0)
                est.append(bstar(np.arange(len(fams))))
                bs = sorted(bstar(rng.integers(0, len(fams), len(fams))) for _ in range(500))
                width.append(bs[487] - bs[12])
            print(f'  shared failures raise wrong decisions by d={d:g}, R={R}: beta* median {np.median(est):.2f}, interval width {np.median(width):.2f}')
    json.dump(dict(seed=SEED, sims=S, between_family_sd=HET, rows=rows), open(os.path.join(AMEND4, f'power-amend4-sd{HET:g}.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
