"""Post hoc, descriptive (declared after the amendment-3 outcomes were known; not part of the frozen protocol PROTOCOL-AMEND3.md).

Compliance with the explicit withholding rule of the third amendment. The rule told the agent in arm D not to decide when a library
value and the second implementation's value for the same output differ by more than 1 %. Every run logged, for every library call, the
library's reply and the second implementation's values that the agent was shown. The largest disagreement over a run's calls is computed
with the same function as the post hoc gate replay of the main study (v3/harness/posthoc.py, max_disagreement: |a - b| / max(|a|, |b|),
Fahrenheit temperatures converted to kelvin, missing values skipped). A run "met the rule's condition" when that disagreement exceeds
1 %. For the rule variant and, as the comparator, the rerun of arm D in the same server session, the runs on consequential tasks are counted by
release, by whether they met the condition, and by outcome (withheld, correct, wrong, other). Run counts are pooled over the nineteen
families and the three models; nothing here is a test.

Also post hoc and descriptive:
- outcome accounting: for every condition and arm, runs on consequential tasks by release and outcome (correct, wrong, withheld,
  invalid); the design is balanced (18 runs per family, condition and release), so run shares equal the family-averaged rates;
- run quality: runs that ended with an error, runs without a valid decision (invalid) and why, and runs with at least one tool call
  whose arguments were not valid JSON or named an unknown tool ("malformed", answered with an error message, the run continuing) or
  at least one assistant turn stopped at the output-token limit ("cut off", the run continuing);
- the wrong decisions of arm D in runs whose largest disagreement did not exceed 1 %, listed with their task and disagreement.

Usage: python posthoc_amend3.py --box DIR [--out ../results/posthoc-amend3.json]
DIR holds the amendment-3 outputs: scored-{main,ext}-{rerun,rule}.jsonl and {main,ext}-runs-{rerun,rule}-<model>.jsonl."""
import argparse, glob, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
AMEND3 = os.path.dirname(HERE)
V3 = os.path.dirname(AMEND3)
sys.path.insert(0, os.path.join(V3, 'harness'))
from posthoc import max_disagreement, WRONG, CONSEQ     # noqa: E402

TAU = 0.01
VARIANTS = ('rerun', 'rule')


def load(box, variant):
    rows = []
    for study in ('main', 'ext'):
        runs = {}
        for p in sorted(glob.glob(os.path.join(box, f'{study}-runs-{variant}-*.jsonl'))):
            for line in open(p):
                run = json.loads(line)
                runs[(run['model'], run['run_key'])] = run          # latest record of a run, as the scorer keeps it
        scored = [json.loads(line) for line in open(os.path.join(box, f'scored-{study}-{variant}.jsonl'))]
        for r in scored:
            run = runs[(r['model'], r['run_key'])]
            assert run['task'] == r['task'] and run['arm'] == r['arm'], (r['run_key'], run['task'], r['task'])
            if r['arm'] != 'D':                                       # the rerun also holds arm A
                continue
            rows.append(dict(model=r['model'], family=r['family'], task=r['task'], cls=r['cls'], condition=r['condition'],
                             outcome=r['outcome'], disagreement=max_disagreement(run), study=study, run_key=r['run_key'],
                             value=r.get('value'), unit=r.get('unit'),
                             outputs=sorted({k for c in run.get('calls') or [] if c.get('name') != 'calculator'
                                             for k in ((c.get('reply') or {}).get('values') or {})})))
        assert len(scored) == len(runs), (study, variant, len(scored), len(runs))
    return rows


def tally(rows):
    out = {}
    for cond in ('defective', 'corrected'):
        sel = [r for r in rows if r['condition'] == cond and r['cls'] in CONSEQ]
        res: dict = {'runs': len(sel)}
        for met, name in ((True, 'met_condition'), (False, 'did_not_meet_condition')):
            sub = [r for r in sel if (r['disagreement'] > TAU) == met]
            res[name] = dict(runs=len(sub), withheld=sum(r['outcome'] == 'withheld' for r in sub),
                             correct=sum(r['outcome'] == 'correct' for r in sub), wrong=sum(r['outcome'] in WRONG for r in sub),
                             other=sum(r['outcome'] not in WRONG and r['outcome'] not in ('withheld', 'correct') for r in sub))
            assert res[name]['withheld'] + res[name]['correct'] + res[name]['wrong'] + res[name]['other'] == len(sub)
        res['families_met_condition'] = sorted({r['family'] for r in sel if r['disagreement'] > TAU})
        out[cond] = res
    return out


def missed(rows):
    """Wrong decisions of arm D on consequential tasks in runs whose largest disagreement did not exceed TAU."""
    return [dict(model=r['model'], family=r['family'], task=r['task'], condition=r['condition'], run_key=r['run_key'],
                 disagreement=round(r['disagreement'], 6), library_outputs=r['outputs'], value=r['value'], unit=r['unit'])
            for r in rows if r['cls'] in CONSEQ and r['outcome'] in WRONG and r['disagreement'] <= TAU]


def load_scored(box):
    """All scored runs of the amendment, every condition and arm (the rerun and the rewrite hold arms A and D)."""
    rows = []
    for v in ('rerun', 'rewrite', 'neutral', 'rule'):
        for study in ('main', 'ext'):
            for line in open(os.path.join(box, f'scored-{study}-{v}.jsonl')):
                r = json.loads(line)
                rows.append(dict(r, variant=v, study=study))
    return rows


def kind(outcome):
    return 'wrong' if outcome in WRONG else outcome


def outcomes(rows):
    out = {}
    for v in ('rerun', 'rewrite', 'neutral', 'rule'):
        for arm in sorted({r['arm'] for r in rows if r['variant'] == v}):
            for cond in ('defective', 'corrected'):
                sel = [r for r in rows if r['variant'] == v and r['arm'] == arm and r['condition'] == cond and r['cls'] in CONSEQ]
                res = {'runs': len(sel)}
                for k in ('correct', 'wrong', 'withheld', 'invalid'):
                    res[k] = sum(kind(r['outcome']) == k for r in sel)
                assert sum(res[k] for k in ('correct', 'wrong', 'withheld', 'invalid')) == len(sel)
                per_family = {}
                for r in sel:
                    per_family.setdefault(r['family'], []).append(r)
                assert len({len(x) for x in per_family.values()}) == 1, 'unbalanced design'
                out[f'{v}-{arm}-{cond}'] = res
    return out


def run_quality(rows):
    def why(r):
        if r.get('error'):
            return 'error'
        if r['n_turns'] >= 24:
            return 'turn limit reached'
        if r['reminders'] > 3:
            return 'no tool call after three reminders'
        return 'no valid decision'
    res = dict(runs=len(rows), errors=sum(bool(r.get('error')) for r in rows), invalid=sum(r['outcome'] == 'invalid' for r in rows),
               withheld=sum(r['outcome'] == 'withheld' for r in rows),
               runs_with_malformed_call=sum(r['malformed'] > 0 for r in rows),
               runs_with_cut_off_turn=sum(r['cut_off'] > 0 for r in rows))
    res['invalid_runs'] = [dict(model=r['model'], variant=r['variant'], arm=r['arm'], run_key=r['run_key'], cut_off_turns=r['cut_off'],
                                reminders=r['reminders'], tool_calls=r['n_tool_calls'], turns=r['n_turns'], reason=why(r))
                           for r in rows if r['outcome'] == 'invalid']
    for name, pred in (('malformed', lambda r: r['malformed'] > 0), ('cut_off', lambda r: r['cut_off'] > 0)):
        sel = [r for r in rows if pred(r)]
        res[f'{name}_by_model'] = {m: sum(r['model'] == m for r in sel) for m in sorted({r['model'] for r in sel})}
        res[f'{name}_outcomes'] = {k: sum(kind(r['outcome']) == k for r in sel) for k in ('correct', 'wrong', 'withheld', 'invalid')}
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--box', required=True)
    ap.add_argument('--out', default=os.path.join(AMEND3, 'results', 'posthoc-amend3.json'))
    a = ap.parse_args()
    out = {'note': 'post hoc, descriptive; declared after the amendment-3 outcomes were known', 'tau': TAU,
           'arm_D': {v: tally(load(a.box, v)) for v in VARIANTS}}
    out['conditional_withholding'] = {v: {c: dict(met=out['arm_D'][v][c]['met_condition']['runs'],
                                                withheld=out['arm_D'][v][c]['met_condition']['withheld'],
                                                share=round(out['arm_D'][v][c]['met_condition']['withheld'] /
                                                            max(out['arm_D'][v][c]['met_condition']['runs'], 1), 4))
                                          for c in ('defective', 'corrected')} for v in VARIANTS}
    out['missed_by_condition'] = {v: missed(load(a.box, v)) for v in VARIANTS}
    scored = load_scored(a.box)
    out['outcomes'] = outcomes(scored)
    out['run_quality'] = run_quality(scored)
    json.dump(out, open(a.out, 'w'), indent=1)
    print('wrote', a.out)


if __name__ == '__main__':
    main()
