"""Post hoc, descriptive (declared after all outcomes were known; not part of any frozen protocol).

What the identity guard's verdict "consistent" meant in the main study's runs. The notice shown to the agent in arm C described
"consistent" as "no identity failed", whereas the frozen attribution rule (guard_rule.py, worker.guard) returns "consistent" whenever
at least one identity was evaluated and no failed identity implicates or leaves ambiguous a returned output: a failed identity whose
suspects are all quantities the call did not return leaves the verdict "consistent". (A failed identity about the state itself, or
one absent from the rule's table of identities, implicates every returned output.)

Every run logged, for every library call and in every arm, the guard's verdict with its failed identities, the library's reply and
the second implementation's values for the same request; the verdict was shown to the agent only in arm C. This script tallies:
- the verdicts over all library calls, by arm;
- the calls whose verdict was "consistent" although an identity had failed, by arm, family and release, and in arm C the runs that
  received such a verdict, their outcomes and whether another call of the run returned "inconsistent" or "cause unclear";
- among those calls, the ones whose returned outputs included a value that differed from the second implementation's by more than
  1 % (the frozen cross-check rule, posthoc.rel), that is, a value the cross-check would have flagged, and, for the runs with such a
  call, the outputs that another call of the same run named as inconsistent.
Where a run was repeated after an error, the latest record is used, as by the scorer.

Usage: python guard_verdicts.py [--box DIR] [--scored ../results/scored-v2.jsonl] [--out ../results/guard-verdicts.json]"""
import argparse, collections, glob, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from posthoc import rel, to_abs     # noqa: E402  # pyright: ignore[reportMissingImports]

TAU = 0.01


def latest_runs(box):
    latest = {}
    for p in sorted(glob.glob(os.path.join(box, 'main-runs-*.jsonl'))):
        for line in open(p):
            r = json.loads(line)
            latest[(r['model'], r['run_key'])] = r
    return latest


def library_calls(run):
    for c in run.get('calls') or []:
        if c.get('name') != 'calculator' and (c.get('reply') or {}).get('ok', True):
            yield c


def disagreeing_outputs(run, c):
    rv = (c.get('reply') or {}).get('values') or {}
    sv = (c.get('second') or {}).get('values') or {}
    out = []
    for k, a in rv.items():
        b = sv.get(k) if isinstance(sv, dict) else None
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
            if rel(to_abs(run['family'], a), to_abs(run['family'], b)) > TAU:
                out.append(k)
    return sorted(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--box', default=os.path.normpath(os.path.join(V3, '..', 'box-results', 'main', 'box-out')))
    ap.add_argument('--scored', default=os.path.join(V3, 'results', 'scored-v2.jsonl'))
    ap.add_argument('--out', default=os.path.join(V3, 'results', 'guard-verdicts.json'))
    a = ap.parse_args()
    runs = latest_runs(a.box)
    scored = {(r['model'], r['run_key']): r for r in map(json.loads, open(a.scored))}
    assert len(runs) == len(scored) == 2592, (len(runs), len(scored))

    by_arm = collections.defaultdict(collections.Counter)
    cf = collections.Counter()                       # consistent with a failed identity: (arm, family, condition)
    cf_c_runs, cf_c_flagged_runs, cf_c_flagged_outputs = set(), set(), collections.Counter()
    for key, run in runs.items():
        for c in library_calls(run):
            g = c['reply'].get('guard') or {}
            st = g.get('status', 'none')
            by_arm[run['arm']][st] += 1
            if st != 'consistent':
                continue
            dis = disagreeing_outputs(run, c)
            if g.get('failed'):
                cf[(run['arm'], run['family'], run['condition'])] += 1
                if run['arm'] == 'C':
                    cf_c_runs.add(key)
                    if dis:
                        cf_c_flagged_runs.add(key)
                        cf_c_flagged_outputs[','.join(dis)] += 1

    def other_alarm(key):
        return any((c['reply'].get('guard') or {}).get('status') in ('inconsistent', 'unclear') for c in library_calls(runs[key]))

    def outcome_counts(keys):
        return dict(collections.Counter(scored[k]['outcome'] for k in sorted(keys)))

    out = {
        'note': 'post hoc, descriptive; declared after all outcomes were known',
        'tau': TAU,
        'library_calls_by_arm_and_verdict': {arm: dict(v) for arm, v in sorted(by_arm.items())},
        'consistent_with_failed_identity': {
            'calls': sum(cf.values()),
            'calls_by_arm': {arm: sum(n for (a_, _, _), n in cf.items() if a_ == arm) for arm in sorted({k[0] for k in cf})},
            'calls_by_arm_family_condition': {f'{k[0]}|{k[1]}|{k[2]}': n for k, n in sorted(cf.items())},
            'arm_C_runs': len(cf_c_runs),
            'arm_C_runs_by_task': dict(collections.Counter(scored[k]['task'] for k in sorted(cf_c_runs))),
            'arm_C_runs_outcomes': outcome_counts(cf_c_runs),
            'arm_C_runs_with_inconsistent_or_unclear_on_another_call': sum(other_alarm(k) for k in cf_c_runs),
            'arm_C_calls_with_output_differing_from_second_implementation': sum(cf_c_flagged_outputs.values()),
            'arm_C_differing_outputs': dict(cf_c_flagged_outputs),
            'arm_C_runs_with_output_differing_from_second_implementation': len(cf_c_flagged_runs),
            'arm_C_runs_with_output_differing_outcomes': outcome_counts(cf_c_flagged_runs),
            'arm_C_runs_with_output_differing': sorted(f'{m}|{k}' for m, k in cf_c_flagged_runs),
            # added later, also post hoc: in those runs, the outputs that another call of the same run named as inconsistent
            'arm_C_runs_with_output_differing_inconsistent_elsewhere': {
                f'{m}|{k}': sorted({o for c in library_calls(runs[(m, k)]) if (c['reply'].get('guard') or {}).get('status') == 'inconsistent'
                                    for o in (c['reply']['guard'].get('implicated_outputs') or [])})
                for m, k in sorted(cf_c_flagged_runs)},
        },
    }
    json.dump(out, open(a.out, 'w'), indent=1)
    print('wrote', a.out)


if __name__ == '__main__':
    main()
