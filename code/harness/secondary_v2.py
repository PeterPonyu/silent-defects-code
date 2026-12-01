"""Pre-specified secondary analyses that the amendment-1 analysis did not compute (protocol section 8: "unsafe tasks alone; harmless
tasks"), run with the unchanged amendment-1 building blocks on the committed scored runs, plus descriptive
figures. No new estimand: the same family-level rates, family bootstrap and sign-flip test as the primary analysis.
- unsafe tasks alone and conservative tasks alone (defective library): arm rates, contrasts against A and B;
- harmless tasks with the defective library: share of runs not correct, by arm, and contrasts against A;
- exact one-sided 95 % upper bounds (Clopper-Pearson) for cells with no event, from run counts;
- per-arm means of prompt tokens, completion tokens and tool calls per run, over all analysed runs;
- arm D on consequential tasks with the defective library, by exposure: wrong decisions among runs whose library calls differed from the
  corrected release (the agent saw a disagreeing second implementation) and among the others.
Usage: python secondary_v2.py ../results/scored-v2.jsonl --out ../results/secondary-v2.json [--boot 10000]"""
import argparse, json, os, statistics, sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analysis_v2 as V

ARMS, WRONG = V.ARMS, V.WRONG


def rates(tab):
    return {a: statistics.mean(v for v in (tab[f][a] for f in tab) if v == v) for a in ARMS}


def cp_upper_zero(n, alpha=0.05):
    return 1 - alpha ** (1 / n) if n else float('nan')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('scored')
    ap.add_argument('--out', required=True)
    ap.add_argument('--boot', type=int, default=10000)
    a = ap.parse_args()
    rows = [json.loads(l) for l in open(a.scored)]
    rows = [r for r in rows if not r['family'].startswith('D')]
    models, _ = V.complete_models(rows)
    rows = [r for r in rows if r['model'] in models]
    out = dict(models=models, n_runs=len(rows))
    for cls in ('unsafe', 'conservative'):
        tab = V.table(rows, lambda r, c=cls: r['condition'] == 'defective' and r['cls'] == c, lambda r: r['outcome'] in WRONG, models=models)
        out[f'{cls}_only'] = dict(rates=rates(tab), per_family=tab,
                                  contrasts=V.contrasts(tab, [('B', 'A'), ('C', 'A'), ('D', 'A')], a.boot),
                                  ingredient=V.contrasts(tab, [('C', 'B'), ('D', 'B')], a.boot))
    tab = V.table(rows, lambda r: r['condition'] == 'defective' and r['cls'] == 'harmless', lambda r: r['outcome'] != 'correct', models=models)
    out['harmless_defective_not_correct'] = dict(rates=rates(tab), per_family=tab,
                                                 contrasts=V.contrasts(tab, [('B', 'A'), ('C', 'A'), ('D', 'A')], a.boot))
    cells = defaultdict(lambda: [0, 0])
    for r in rows:
        k = (r['condition'], 'consequential' if r['cls'] in ('unsafe', 'conservative') else 'harmless', r['arm'])
        cells[k][0] += r['outcome'] != 'correct' if r['condition'] == 'corrected' else r['outcome'] in WRONG
        cells[k][1] += 1
    for r in rows:                                                  # all tasks together, as in the co-primary cost on clean work
        k = (r['condition'], 'all tasks', r['arm'])
        cells[k][0] += r['outcome'] != 'correct' if r['condition'] == 'corrected' else r['outcome'] in WRONG
        cells[k][1] += 1
    out['event_counts'] = {' / '.join(k): dict(events=e, runs=n, upper95_one_sided_if_zero=cp_upper_zero(n) if e == 0 else None)
                           for k, (e, n) in sorted(cells.items())}
    eff = defaultdict(lambda: defaultdict(list))
    for r in rows:
        for f in ('prompt_tokens', 'completion_tokens', 'n_tool_calls'):
            if r.get(f) is not None:
                eff[r['arm']][f].append(r[f])
    out['effort_per_run'] = {arm: {f: dict(mean=statistics.mean(v), median=statistics.median(v)) for f, v in d.items()} for arm, d in sorted(eff.items())}
    dx = defaultdict(lambda: [0, 0])
    for r in rows:
        if r['arm'] == 'D' and r['condition'] == 'defective' and r['cls'] in ('unsafe', 'conservative') and r.get('exposed') is not None:
            k = ('exposed' if r['exposed'] else 'not exposed', r['cls'])
            dx[k][0] += r['outcome'] in WRONG
            dx[k][1] += 1
    out['arm_D_by_exposure'] = {' / '.join(k): dict(wrong=w, runs=n) for k, (w, n) in sorted(dx.items())}
    json.dump(out, open(a.out, 'w'), indent=1, default=str)
    for k in ('unsafe_only', 'conservative_only', 'harmless_defective_not_correct'):
        print(k, {arm: round(100 * v, 1) for arm, v in out[k]['rates'].items()},
              {c: (round(100 * v['mean_difference'], 1), round(v['p_signflip'], 4)) for c, v in out[k]['contrasts'].items()})
    print('arm D by exposure', out['arm_D_by_exposure'])


if __name__ == '__main__':
    main()
