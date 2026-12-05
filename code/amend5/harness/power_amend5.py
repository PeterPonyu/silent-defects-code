"""Precision and power of the primary tests of amendment 5 (DESIGN.md 6.7), simulated before any run from runs that already exist.

Inputs: scored runs of the three main models on the 38 consequential tasks. A cell is one model, task and library release.
  B  arm B: main study and extension (3 runs per cell), amendment 4's rerun (3)                                   6 runs per cell
  D  arm D, a correct second value: main study and extension (3), amendment 3's rerun (3), amendment 4's rerun (3)  9 runs per cell
  S  amendment 4's "shared" variant: arm D shown the library's own value, defective release                        3 runs per cell
     (what a version that copies the defect shows the agent on the defective release)
  W  amendment 4's "swap" variant: arm D shown the other release's value, corrected release                        3 runs per cell
     (on the corrected release, the other release's value is the defective value: what a copying version shows)
Each simulated experiment draws every cell's probability from a Beta posterior centred on the pooled rate of its source and
release with the weight of one run, as power_amend4.py did.

A D-llm run. Each family has a pool of 25 usable versions. At each of its two tasks a version is right, copies the defect, fails
independently or gives no value. A run draws one version uniformly from the pool; its probability of the event is the cell's
probability under the stand-in that matches the drawn version's state:
  defective release: right -> D; copy -> S; independent failure -> (D + S) / 2 (its value lies on either side of the threshold);
                     no value -> B (the agent is told the second value is missing)
  corrected release: right -> D; copy -> W; independent failure -> (D + W) / 2; no value -> B
A scenario gives the mean shares of the four states. Each family's shares are Dirichlet around that mean with concentration ALPHA,
so families differ: some never copy, some copy often. The pool's states are multinomial from the family's shares.

Planning tests use the final family-level estimands. Each model contributes its rate across its tasks and the models are averaged.
P1 to P3 use 2,000 sampled sign patterns per experiment. The 95 % intervals resample families and each test uses the strictest
Holm threshold of 0.05/4. The final analysis enumerates sign patterns exactly and applies Holm stepwise.
  P1  D-llm - B, wrong decisions, defective release
  P2  D-llm - D-oracle, wrong decisions, defective release
  P3  D-llm - B, runs not correct, corrected release, read against the 5-point bound
  K   share of the bound kept: (B - D-llm) / (B - D-oracle), ratio of the family means; "keeps most" needs its lower limit >= 2/3
  P4  within D-llm, defective release: per family, over the (model, task) cells that hold both a right and a copying draw, the
      share of wrong decisions among right draws minus that among copying draws, averaged over those cells. A family enters with
      at least two right and two copying draws in those cells. Natural draws are the main runs; the stratified condition gives
      every cell of a task whose pool holds both kinds three right and three copying runs.
      Readings: positive (Holm-significant, right draws fewer wrong); null (not significant and the interval inside +-20 points);
      inconclusive; not testable (fewer than MIN_P4 families enter).
  Agent-free: the share of copying versions (mean over families of the family's share over its pool and two tasks), with its
      family-bootstrap interval; "rarely copies" needs the upper limit below 10 %, "often" the lower limit at or above 10 %.
Usage: python power_amend5.py [--sims 1000] [--alpha 2] > ../power-amend5.txt"""
import argparse, itertools, json, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
AMEND5 = os.path.dirname(HERE)
V3 = os.path.dirname(AMEND5)
BOX = os.path.join(os.path.dirname(V3), 'box-results')
MODELS = ['gemma-4-26b-a4b', 'gpt-oss-120b', 'qwen3.6-35b-a3b']
CONSEQ = ('unsafe', 'conservative')
WRONG = ('wrong_flagged', 'wrong_unflagged')
SEED = 20261202
POOL = 25
MWE = 0.20
COST = 0.05
KEEP = 2 / 3
RARE = 0.10
STEP = 0.05 / 4
MIN_P4 = 6
STRAT = 3                      # right runs and copying runs per cell in the stratified condition (--strat)
SCENARIOS = [                  # mean shares of the version states: right, copy, independent failure, no value
    ('mostly right', (0.80, 0.05, 0.10, 0.05), {}),
    ('some copying', (0.65, 0.15, 0.10, 0.10), {}),
    ('copies often', (0.45, 0.35, 0.10, 0.10), {}),
    ('fails other ways', (0.40, 0.05, 0.45, 0.10), {}),
    ('rarely right', (0.15, 0.45, 0.30, 0.10), {}),
    ('P4 null: copies act as right', (0.65, 0.15, 0.10, 0.10), {'p4null': True}),
    ('P1 null: no value ever', (0.0, 0.0, 0.0, 1.0), {}),
]


def load():
    """counts[(source, release)][family][(model, task)] = [events, runs]; the event is a wrong decision with the defective
    release and a run that is not correct with the corrected release."""
    out = os.path.join(BOX, 'failure-modes', 'box-out')
    srcs = [('arm', os.path.join(V3, 'results', 'scored-v2.jsonl')), ('arm', os.path.join(V3, 'ext', 'results', 'scored-ext.jsonl'))]
    srcs += [('arm', os.path.join(BOX, 'rewriting', 'box-out', f'scored-{s}-rerun.jsonl')) for s in ('main', 'ext')]
    srcs += [('arm', os.path.join(out, f'scored-{s}-rerun.jsonl')) for s in ('main', 'ext')]
    srcs += [('S', os.path.join(out, f'scored-{s}-shared.jsonl')) for s in ('main', 'ext')]
    srcs += [('W', os.path.join(out, f'scored-{s}-swap.jsonl')) for s in ('main', 'ext')]
    counts = {}
    for tag, p in srcs:
        for r in map(json.loads, open(p)):
            if r['model'] not in MODELS or r['cls'] not in CONSEQ:
                continue
            if tag == 'arm':
                if r['arm'] not in ('B', 'D'):
                    continue
                src = r['arm']
            else:
                assert r['arm'] == 'D' and r['condition'] == ('defective' if tag == 'S' else 'corrected'), (tag, r['run_key'])
                src = tag
            ev = r['outcome'] in WRONG if r['condition'] == 'defective' else r['outcome'] != 'correct'
            c = counts.setdefault((src, r['condition']), {}).setdefault(r['family'], {}).setdefault((r['model'], r['task']), [0, 0])
            c[0] += int(ev)
            c[1] += 1
    return counts


def arrays(counts, key, fams):
    k = np.zeros((len(fams), len(MODELS), 2))
    n = np.zeros_like(k)
    for i, f in enumerate(fams):
        tasks = sorted({t for (_, t) in counts[key][f]})
        assert len(tasks) == 2, (key, f, tasks)
        for j, m in enumerate(MODELS):
            for t, task in enumerate(tasks):
                k[i, j, t], n[i, j, t] = counts[key][f][(m, task)]
    return k, n


SIGNS = {}


def signflip_p(d, rng):
    """Two-sided sign-flip p-value of the mean of d: exact up to 16 values, else 20,000 random sign assignments."""
    n = len(d)
    if n == 0:
        return 1.0
    if n <= 16:
        if n not in SIGNS:
            SIGNS[n] = np.array(list(itertools.product((1.0, -1.0), repeat=n)))
        s = SIGNS[n]
    else:
        s = rng.choice([-1.0, 1.0], size=(20000, n))
    return float((np.abs(s @ d) >= abs(d.sum()) - 1e-12).mean())


def signflip_batch(d, rng, flips=2000):
    """Sign-flip p-values for a batch d[sim, family] (19 families, random assignments)."""
    obs = np.abs(d.sum(1))
    ge = np.zeros(d.shape[0])
    for _ in range(flips // 500):
        s = rng.choice([-1.0, 1.0], size=(500, 1, d.shape[1]))
        ge += (np.abs((s * d[None]).sum(2)) >= obs[None] - 1e-12).sum(0)
    return ge / (flips // 500 * 500)


def boot(x, idx):
    """2.5 % and 97.5 % points of the family-bootstrap means of x[sim, family] over the resamples idx[b, family]."""
    bm = np.sort(x[:, idx].mean(2), axis=1)
    return bm[:, int(0.025 * idx.shape[0])], bm[:, int(0.975 * idx.shape[0]) - 1]


def classes(share, R, rng):
    """State of the version drawn by each run, [sim, family, model, task, repeat], from the pools' shares [sim, family, task, 4]."""
    cum = np.cumsum(share, axis=-1)
    u = rng.random(share.shape[:2] + (len(MODELS),) + share.shape[2:3] + (R,))
    return np.minimum((u[..., None] > cum[:, :, None, :, None, :]).sum(-1), 3)


def runs(stack, cls, rng):
    """Events of runs whose states are cls, given per-state probabilities stack[sim, family, model, task, 4]."""
    p = np.take_along_axis(np.broadcast_to(stack[:, :, :, :, None, :], cls.shape + (4,)), cls[..., None], axis=-1)[..., 0]
    return rng.random(p.shape) < p


def rate(ev):
    """Family-level rate [sim, family] from run events [sim, family, model, task, repeat]."""
    return ev.mean(axis=(3, 4)).mean(axis=2)


def p4_read(diffs, rng):
    """Reading of P4 in one simulated experiment, from the differences of the families that enter."""
    n = len(diffs)
    if n < MIN_P4:
        return 'not testable', 1.0
    p = signflip_p(diffs, rng)
    if p < STEP:
        return ('positive' if diffs.mean() < 0 else 'reversed'), p
    idx = rng.integers(0, n, size=(400, n))
    bm = np.sort(diffs[idx].mean(1))
    return ('null' if bm[9] > -MWE and bm[389] < MWE else 'inconclusive'), p


def experiment(post, mean, opts, R, S, alpha, rng):
    F = post['F']
    pB, pD, pS = post[('B', 'defective')](), post[('D', 'defective')](), post[('S', 'defective')]()
    pBc, pDc, pWc = post[('B', 'corrected')](), post[('D', 'corrected')](), post[('W', 'corrected')]()
    if opts.get('p4null'):
        pS = pD                                  # agents do as well with a copying version as with a right one
    m = np.asarray(mean, float)
    if (m > 0).sum() == 1:
        pi = np.broadcast_to(m, (S, F, 4))
    else:
        pi = rng.dirichlet(alpha * np.where(m > 0, m, 1e-9), size=(S, F))
    pool = rng.multinomial(POOL, np.repeat(pi[:, :, None, :], 2, axis=2))     # [sim, family, task, 4]
    share = pool / POOL
    # main runs
    cls_d = classes(share, R, rng)
    ev_d = runs(np.stack([pD, pS, (pD + pS) / 2, pB], -1), cls_d, rng)
    cls_c = classes(share, R, rng)
    ev_c = runs(np.stack([pDc, pWc, (pDc + pWc) / 2, pBc], -1), cls_c, rng)
    fam = lambda p: (rng.binomial(R, p).sum(3) / (R * 2)).mean(2)
    wB, wD, wL = fam(pB), fam(pD), rate(ev_d)
    cB, cL = fam(pBc), rate(ev_c)
    true = dict(P1=float((wL - wB).mean()), P2=float((wL - wD).mean()), P3=float((cL - cB).mean()))
    idx = rng.integers(0, F, size=(400, F))
    res = {}
    for name, d, kind in (('P1', wL - wB, 'benefit'), ('P2', wL - wD, 'loss'), ('P3', cL - cB, 'cost')):
        pv = signflip_batch(d, rng)
        lo, hi = boot(d, idx)
        sig = pv < STEP
        if kind == 'cost':
            read = {'within 5-point bound': hi <= COST, 'cost': (hi > COST) & sig, 'inconclusive': (hi > COST) & ~sig}
        else:
            inside = (lo > -MWE) & (hi < MWE)
            read = {'significant': sig, 'not significant, within 20 points': ~sig & inside, 'inconclusive': ~sig & ~inside}
        res[name] = dict(est=float(d.mean()), holm=float(sig.mean()), half=float(((hi - lo) / 2).mean()),
                         reading={k: float(v.mean()) for k, v in read.items()})
    # share of the bound kept
    def kept(i):
        return (wB[:, i].mean(-1) - wL[:, i].mean(-1)) / (wB[:, i].mean(-1) - wD[:, i].mean(-1))
    kb = np.sort(np.stack([kept(i) for i in idx], 1), axis=1)
    klo, khi, k0 = kb[:, 9], kb[:, 389], kept(np.arange(F))
    res['K'] = dict(est=float(np.median(k0)), half=float(np.median((khi - klo) / 2)),
                    reading={'keeps most (lower limit >= 2/3)': float((klo >= KEEP).mean()),
                             'keeps less than 2/3 (upper limit < 2/3)': float((khi < KEEP).mean()),
                             'uncertain': float(((klo < KEEP) & (khi >= KEEP)).mean())})
    # P4 with natural draws
    right, copy = cls_d == 0, cls_d == 1
    nr, nc = right.sum(-1), copy.sum(-1)
    wr, wc = (ev_d & right).sum(-1), (ev_d & copy).sum(-1)
    matched = (nr >= 1) & (nc >= 1)
    cell = np.where(matched, wr / np.maximum(nr, 1) - wc / np.maximum(nc, 1), 0.0)
    nm = matched.sum((2, 3))
    fd = cell.sum((2, 3)) / np.maximum(nm, 1)
    enter = (np.where(matched, nr, 0).sum((2, 3)) >= 2) & (np.where(matched, nc, 0).sum((2, 3)) >= 2)
    # P4 with the stratified condition
    both = (pool[..., 0] >= 1) & (pool[..., 1] >= 1)                         # [sim, family, task]
    sr = rng.binomial(STRAT, pD) / STRAT
    sc = rng.binomial(STRAT, pS) / STRAT
    bm = np.broadcast_to(both[:, :, None, :], sr.shape)
    sfd = np.where(bm, sr - sc, 0.0).sum((2, 3)) / np.maximum(bm.sum((2, 3)), 1)
    senter = both.any(2)
    srun = both.sum((1, 2)) * len(MODELS) * 2 * STRAT
    reads = {'natural': [], 'stratified': [], 'rule': []}
    for s in range(S):
        rn = p4_read(fd[s, enter[s]], rng)[0]
        rs = p4_read(sfd[s, senter[s]], rng)[0]
        reads['natural'].append(rn)
        reads['stratified'].append(rs)
        reads['rule'].append(rn if enter[s].sum() >= 8 else rs)
    labels = ('positive', 'null', 'inconclusive', 'not testable', 'reversed')
    for k, v in reads.items():
        res['P4 ' + k] = {lab: v.count(lab) / S for lab in labels}
    res['P4 counts'] = dict(natural_median=float(np.median(enter.sum(1))), natural_ge8=float((enter.sum(1) >= 8).mean()),
                            stratified_median=float(np.median(senter.sum(1))), stratified_ge6=float((senter.sum(1) >= MIN_P4).mean()),
                            stratified_runs_median=float(np.median(srun)), rule_stratifies=float((enter.sum(1) < 8).mean()))
    # agent-free share of copying versions
    cf = pool[..., 1].sum(2) / (POOL * 2)
    clo, chi = boot(cf, idx)
    res['copy share'] = dict(est=float(np.median(cf.mean(1))), half=float(np.median((chi - clo) / 2)),
                             reading={'rarely (upper < 10 %)': float((chi < RARE).mean()), 'often (lower >= 10 %)': float((clo >= RARE).mean()),
                                      'uncertain': float(((chi >= RARE) & (clo < RARE)).mean())})
    res['true'] = true
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sims', type=int, default=1000)
    ap.add_argument('--alpha', type=float, default=2.0, help='Dirichlet concentration of the families\' state shares')
    ap.add_argument('--strat', type=int, default=3, help='right runs and copying runs per cell in the stratified condition')
    a = ap.parse_args()
    global STRAT
    STRAT = a.strat
    rng = np.random.default_rng(SEED)
    counts = load()
    fams = sorted(counts[('B', 'defective')])
    assert len(fams) == 19
    S = a.sims
    post: dict = {'F': len(fams)}
    print('Precision and power of the primary tests of amendment 5, simulated from existing runs (three models, 19 families, two')
    print(f'consequential tasks each). {S} simulated experiments per line; pools of {POOL} versions per family; Dirichlet concentration of')
    print(f'the families\' state shares {a.alpha:g}; stratified condition {STRAT} right and {STRAT} copying runs per cell; Holm taken at its strictest step (0.05/4); seed {SEED}.\n')
    for key in (('B', 'defective'), ('D', 'defective'), ('S', 'defective'), ('B', 'corrected'), ('D', 'corrected'), ('W', 'corrected')):
        k, n = arrays(counts, key, fams)
        pooled = k.sum() / n.sum()
        post[key] = (lambda k=k, n=n, m=pooled: rng.beta(k + m, n - k + 1 - m, size=(S,) + k.shape))
        fr = (k.sum(2) / n.sum(2)).mean(1)
        print(f'existing data {key[0]}, {key[1]}: family mean {fr.mean():.3f}, families at 0: {(fr == 0).sum()}, runs per cell {int(n.min())}-{int(n.max())}')
    print()
    rows = []
    for R in (3, 5):
        for name, mean, opts in SCENARIOS:
            if opts and R == 5:
                continue
            r = experiment(post, mean, opts, R, S, a.alpha, rng)
            rows.append(dict(scenario=name, shares=mean, repeats=R, **r))
            t = r['true']
            print(f'== {name}: mean shares right/copy/independent/no value {mean}; {R} repeats')
            print(f'   realised effects P1 {t["P1"]:+.3f}, P2 {t["P2"]:+.3f}, P3 {t["P3"]:+.3f}')
            for k in ('P1', 'P2', 'P3', 'K', 'copy share'):
                x = r[k]
                rd = '; '.join(f'{lab} {v:.2f}' for lab, v in x['reading'].items() if v >= 0.005)
                hp = f'Holm-step power {x["holm"]:.2f}, ' if 'holm' in x else ''
                print(f'   {k:10} estimate {x["est"]:+.3f}, {hp}mean half-width {x["half"]:.3f}; {rd}')
            c = r['P4 counts']
            print(f'   P4 families entering: natural median {c["natural_median"]:.0f} (>= 8 in {c["natural_ge8"]:.2f}), stratified median '
                  f'{c["stratified_median"]:.0f} (>= {MIN_P4} in {c["stratified_ge6"]:.2f}), stratified runs median {c["stratified_runs_median"]:.0f}; '
                  f'the rule stratifies in {c["rule_stratifies"]:.2f}')
            for k in ('natural', 'stratified', 'rule'):
                x = r['P4 ' + k]
                print(f'   P4 {k:10} ' + '; '.join(f'{lab} {v:.2f}' for lab, v in x.items() if v >= 0.005))
            print()
    json.dump(dict(seed=SEED, sims=S, alpha=a.alpha, pool=POOL, rows=rows), open(os.path.join(AMEND5, f'power-amend5-a{a.alpha:g}-s{STRAT}.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
