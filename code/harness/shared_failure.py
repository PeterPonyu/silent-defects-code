"""Post hoc sensitivity analysis: how much shared failure between the library and the second implementation would erase arm D's benefit
(declared after all outcomes were known; not part of any frozen protocol; no new runs; reads the scored outcomes unchanged).

In the study every second implementation was correct and disagreed with every defect, so arm D measured the best case of a
one-out-of-two arrangement adjudicated by the agent. A second implementation chosen in practice can fail together with the library.
The model is a uniform replacement over the whole cohort of runs: beta is the share of ALL runs on consequential tasks with the
defective release, the same in every family and model, in which the second implementation is supposed to carry the library's defect,
so that its values agree with the library's wherever the library is wrong. It is a share of runs, not of the runs in which the agent
actually received a defective value: in some arm-D runs the agent never did (counted in the output as arm_D_runs), and the model
replaces their outcomes like the others. In a replaced run in which the agent receives a defective value, it sees two agreeing
values, a situation the study did not run; in a run that is not replaced it sees what it saw in arm D. For family f, with a_f, b_f, d_f the shares of runs that delivered a wrong decision on
consequential tasks with the defective release in arms A, B and D (models pooled by averaging, as in the confirmatory analysis),
the modelled share of wrong decisions is

    w_f(beta) = (1 - beta) * d_f + beta * c_f,

where c_f is the unmeasured share of wrong decisions in runs in which the second implementation carries the defect. With c_f taken
from arm B or arm A the replacement is like for like only approximately: those shares also cover all runs of their arm, but the
arms need not have the same share of runs without a defective value; with c_f = 1 the runs
without a defective value are counted as wrong too, which overstates the loss. Three assumptions are reported:
    as_arm_B      c_f = b_f   the agent does as it did with the checking instructions alone (arm D's instructions without a
                              disagreement to see); optimistic if agreement reassures the agent
    as_arm_A      c_f = a_f   the agent does as it did with neutral instructions
    always_wrong  c_f = 1     every such decision is wrong; the upper bound
Reported, for the main study, the extension and all nineteen families:
  - the pooled shares in arms A, B and D (as published);
  - w(beta) and the differences w(beta) - A and w(beta) - B on a grid of beta, with family-bootstrap 95 % intervals;
  - beta_20: the largest beta at which the modelled reduction against arm A is still at least the pre-specified minimum worthwhile
    effect of 20 points, beta_20 = (A - D - 0.20) / (C - D) clipped to [0, 1], with a family-bootstrap 95 % interval;
  - beta_B: the beta at which the modelled share equals arm B's (no gain over the checking instructions alone);
  - for both thresholds, how many of the bootstrap resamples gave a value at the bounds 0 and 1, where the thresholds are clipped
    (an interval ending at 1.00 ends at the bound of the parameter).
The intervals describe the sampling of families under each assumption only: they carry no uncertainty about the assumed behaviour
c_f, and none about shared failures concentrated in particular families. The model leaves out failures of the second implementation
on demands where the library is right, for which the study has no data.
Usage: python shared_failure.py > ../results/shared-failure.json"""
import json, os, random, statistics, sys

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import analysis_v2 as V          # noqa: E402

MODELS = ['gemma-4-26b-a4b', 'gpt-oss-120b', 'qwen3.6-35b-a3b']
CONSEQ = ('unsafe', 'conservative')
GRID = (0.0, 0.01, 0.02, 0.05, 0.10, 0.20, 0.30, 0.50, 1.0)
MWE = 0.20
N_BOOT = 10000
SEED = 20261116          # the confirmatory analysis's seed and draw order, so the interval at beta = 0 equals the published one
ASSUMPTIONS = {'as_arm_B': lambda a, b: b, 'as_arm_A': lambda a, b: a, 'always_wrong': lambda a, b: 1.0}


def rows_of(path):
    return [r for r in map(json.loads, open(path)) if not r['family'].startswith('D') and r['model'] in MODELS]


def family_rates(rows):
    tab = V.table(rows, lambda r: r['condition'] == 'defective' and r['cls'] in CONSEQ, lambda r: r['outcome'] in V.WRONG, models=MODELS)
    fams = sorted(tab)
    assert all(tab[f][x] == tab[f][x] for f in fams for x in 'ABD'), 'empty cell'
    return [(tab[f]['A'], tab[f]['B'], tab[f]['D']) for f in fams], fams


def clip(x):
    return max(0.0, min(1.0, x))


def stats(trip, c_of):
    """Pooled quantities for a list of family triples (a, b, d) under one assumption about c."""
    A = statistics.mean(t[0] for t in trip)
    B = statistics.mean(t[1] for t in trip)
    D = statistics.mean(t[2] for t in trip)
    C = statistics.mean(c_of(t[0], t[1]) for t in trip)
    out: dict = {'w': {}, 'w_minus_A': {}, 'w_minus_B': {}}
    for beta in GRID:
        w = (1 - beta) * D + beta * C
        out['w'][beta], out['w_minus_A'][beta], out['w_minus_B'][beta] = w, w - A, w - B
    # if the assumed share does not exceed arm D's, sharing never worsens the model: the threshold is 1 if the gain is there at all
    out['beta_20'] = clip((A - D - MWE) / (C - D)) if C > D else (1.0 if A - D >= MWE else 0.0)
    out['beta_B'] = clip((B - D) / (C - D)) if C > D else (1.0 if B > D else 0.0)
    return out


def interval(vals):
    vals = sorted(vals)
    return [vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]]


def at_bounds(vals):
    return dict(resamples_at_0=sum(v <= 0.0 for v in vals), resamples_at_1=sum(v >= 1.0 for v in vals))


def analyse(rows):
    trip, fams = family_rates(rows)
    arm_d = [r for r in rows if r['condition'] == 'defective' and r['cls'] in CONSEQ and r['arm'] == 'D']
    assert all(r['exposed'] is not None for r in arm_d), 'exposure not recorded'
    res = {'families': len(fams),
           'arm_D_runs': dict(all=len(arm_d), never_received_defective_value=sum(not r['exposed'] for r in arm_d)),
           'pooled_rates': {x: statistics.mean(t[i] for t in trip) for i, x in enumerate('ABD')},
           'per_family': {f: dict(A=t[0], B=t[1], D=t[2]) for f, t in zip(fams, trip)}}
    rng = random.Random(SEED)
    draws = [[rng.choice(trip) for _ in trip] for _ in range(N_BOOT)]      # the same resamples for every assumption
    for name, c_of in ASSUMPTIONS.items():
        est = stats(trip, c_of)
        bs = [stats(d, c_of) for d in draws]
        block = {k: dict(estimate=est[k], ci95_bootstrap=interval([b[k] for b in bs]), **at_bounds([b[k] for b in bs]))
                 for k in ('beta_20', 'beta_B')}
        block['grid'] = {}
        for beta in GRID:
            block['grid'][f'{beta:g}'] = {k: dict(estimate=est[k][beta], ci95_bootstrap=interval([b[k][beta] for b in bs]))
                                          for k in ('w', 'w_minus_A', 'w_minus_B')}
        res[name] = block
    return res


def main():
    main_rows = rows_of(os.path.join(V3, 'results', 'scored-v2.jsonl'))
    ext_rows = rows_of(os.path.join(V3, 'ext', 'results', 'scored-ext.jsonl'))
    out = {'note': 'post hoc; declared after all outcomes were known; a model-based sensitivity analysis, not a measurement',
           'minimum_worthwhile_effect': MWE, 'bootstrap': dict(resamples=N_BOOT, seed=SEED, unit='family'),
           'runs': {'main': len(main_rows), 'extension': len(ext_rows)},
           'main': analyse(main_rows), 'extension': analyse(ext_rows), 'nineteen': analyse(main_rows + ext_rows)}
    json.dump(out, sys.stdout, indent=1)


if __name__ == '__main__':
    main()
