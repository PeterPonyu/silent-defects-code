"""Analyse completed, scored amendment 5 blocks using the protocol's family-level estimands.

python analysis_amend5.py --scored DIR --runs DIR --jobs QUEUE --agent-free DIR --summary FILE --out FILE
Run only after the run stages end. The scored files have the capsules' amended outcomes. Raw logs supply
assignment identity and gate reasons even when an agent made no library call. Rates are fractions.
"""
import argparse
from collections import Counter, defaultdict
from functools import lru_cache
import json
from pathlib import Path
from statistics import fmean
import sys

import numpy as np

from draws import LARGE, MAIN_MODELS, ROOT, V3
from rules import logged_outcomes, outcomes, task_functions

sys.path.insert(0, str(V3 / 'amend4/harness'))
import analysis_amend4 as previous
from exact_19 import holm

FAMILIES = tuple(sorted(previous.ALL))
MODELS = tuple(sorted(MAIN_MODELS))
VARIANTS = ('rerun', 'llm', 'gatellm', 'lib', 'strat')
CATEGORIES = ('wrong', 'correct', 'withheld', 'invalid')
SEED = previous.SEED


def rate(values):
    return fmean(values) if values else None


def category(row):
    value = row['outcome']
    if value in previous.WRONG:
        return 'wrong'
    if value not in CATEGORIES:
        raise ValueError(f'unknown outcome {value}')
    return value


def read_rows(path):
    with path.open() as stream:
        for line in stream:
            yield json.loads(line)


def block_flags(jobs):
    flags = {}
    for path in sorted(jobs.glob('**/*.json')):
        if 'H-evidence' in path.relative_to(jobs).parts:
            continue
        j = json.loads(path.read_text())
        if isinstance(j, dict) and j.get('kind') == 'variant':
            key = (j['capsule'], j['model'], j['round'])
            flags[key] = flags.get(key, False) or bool(j.get('flagged') or j.get('carried_from') or j.get('server_restarts')
                    or j.get('many_errors') or j.get('attempts', 1) > 1)
    return flags


def planned_rows(manifests, flags):
    """Project the frozen assignments onto the analysis cells before looking at outcomes."""
    rows = []
    for path in sorted(manifests.glob('manifest-*.jsonl')):
        for r in read_rows(path):
            rows.append(dict(r, category=None, state=r.get('version_state'), writer=r.get('writer'),
                             flagged=flags.get((r['capsule'], r['model'], r['repeat']), False)))
    if not rows:
        raise ValueError(f'no frozen run manifests in {manifests}')
    return rows


def read_data(scored, runs, evaluations, jobs):
    references = {}
    for cap in (V3, V3 / 'ext'):
        for tasks in json.loads((cap / 's2/task-check.json').read_text()).values():
            references.update((t['task'], t) for t in tasks)
    versions = {}
    for file in sorted(evaluations.glob('*.json')):
        v = json.loads(file.read_text())
        if v['id'] in versions:
            raise ValueError(f"duplicate version {v['id']}")
        versions[v['id']] = (v, {t['task']: t for t in v['tasks']})
    flags = block_flags(jobs)
    result = []
    for cap in ('main', 'ext'):
        for variant in VARIANTS:
            scorefile = scored / f'scored-{cap}-{variant}.jsonl'
            if not scorefile.exists():
                if any(runs.glob(f'{cap}-runs-{variant}-*.jsonl')):
                    raise ValueError(f'run logs without the corresponding scores: {scorefile.name}')
                continue
            # A resumed part can append an earlier run again. Both capsule scorers keep the last attempt.
            logs = {}
            for file in sorted(runs.glob(f'{cap}-runs-{variant}-*.jsonl')):
                for row in read_rows(file):
                    key = row['model'], row['run_key']
                    reasons = [call['second'].get('gate_reason') for call in row.get('calls', []) if call.get('second')]
                    if any(c['second'].get('version_id') != row.get('version_id') for c in row.get('calls', []) if c.get('second') and variant != 'rerun'):
                        raise ValueError(f'{key}: call and manifest version identities differ')
                    replay = None
                    if variant in ('llm', 'lib'):
                        replay = logged_outcomes(row['family'], task_functions(cap)[row['task']],
                                                 references[row['task']]['corrected']['decision'], row.get('calls') or [])
                    logs[key] = (row.get('version_id'), row.get('version_state'), row.get('stratum'),
                                 Counter(r for r in reasons if r), replay)
            seen = set()
            for row in read_rows(scorefile):
                key = row['model'], row['run_key']
                if key in seen or key not in logs:
                    raise ValueError(f'{scorefile}: duplicate score or absent run log for {key}')
                seen.add(key)
                block = cap, row['model'], row['repeat']
                if block not in flags:
                    raise ValueError(f'no job provenance for observed block {block}')
                vid, scheduled, stratum, reasons, replay = logs[key]
                row.update(study=cap, variant=variant, category=category(row), writer=None, flagged=flags[block],
                           gate_calls=dict(reasons), state=None, decision_state=None)
                if variant != 'rerun':
                    v, tasks = versions[vid]
                    t = tasks[row['task']]
                    if not v['usable'] or v['family'] != row['family'] or t['state'] != scheduled or (variant == 'strat' and stratum != scheduled):
                        raise ValueError(f'{key}: draw differs from evaluated version {vid}')
                    row.update(version_id=vid, writer=v['writer'], state=t['state'], decision_state=t['decision_state'],
                               rules=outcomes(row['family'], row['condition'], references[row['task']], t))
                if replay is not None:
                    row['logged_rules'], row['call_counts'] = replay
                result.append(row)
            if set(logs) != seen:
                raise ValueError(f'{scorefile}: {len(set(logs)-seen)} logged runs lack a score')
    if not result:
        raise ValueError(f'no scored runs in {scored}')
    return result


def family_rates(rows, models, value):
    cells = defaultdict(list)
    for row in rows:
        cells[row['family'], row['model']].append(value(row))
    return {f: fmean(fmean(cells[f, m]) for m in models) for f in FAMILIES if all((f, m) in cells for m in models)}


def contrast(left, right):
    return {f: left[f] - right[f] for f in sorted(left.keys() & right.keys())}


def subsums(values):
    sums = np.array([0.0])
    for x in values:
        sums = np.concatenate((sums + x, sums - x))
    return sums


def exact(values):
    # Meet in the middle counts both tails including ties, with the capsule's 1e-12 tolerance on the mean.
    limit = abs(sum(values)) - 1e-12 * len(values)
    if limit <= 0:
        return 1.0
    mid = len(values) // 2
    a, b = subsums(values[:mid]), np.sort(subsums(values[mid:]))
    upper = len(b) - np.searchsorted(b, limit - a, side='left')
    return min(1.0, float(2 * upper.sum() / (len(a) * len(b))))


@lru_cache(maxsize=64)
def samples(n, boot):
    return np.random.default_rng(SEED).integers(0, n, size=(boot, n))


def interval(values):
    # Same ordered percentile endpoints as the capsule's family bootstrap.
    values = np.sort(values)
    return [float(values[int(.025 * len(values))]), float(values[max(0, int(.975 * len(values)) - 1)])]


def describe(d, boot, test=True):
    if not d:
        return dict(families=0, per_family={}, mean=None, ci95=None, p_exact=None)
    values = np.array(list(d.values()), dtype=float)
    out = dict(families=len(d), per_family=d, mean=float(values.mean()),
               ci95=interval(values[samples(len(d), boot)].mean(axis=1)), p_exact=exact(values) if test else None)
    return out


def condition(rows, models, name, release, event):
    variant, arm = name
    return family_rates((r for r in rows if (r['variant'], r['arm'], r['condition']) == (variant, arm, release)), models, event)


def measure(rows, models, left, right, release, event):
    return contrast(condition(rows, models, left, release, event), condition(rows, models, right, release, event))


def wrong(row):
    return row['category'] == 'wrong'


def cost(row):
    return row['category'] != 'correct'


def matched(rows, models, variant, wrong_side=False):
    cells = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r['model'] not in models or (r['variant'], r['condition']) != (variant, 'defective'):
            continue
        side = r['state']
        if wrong_side:
            if r['decision_state'] == 'wrong':
                side = 'copy'  # comparison side for this secondary contrast only
            elif side != 'right' or r['decision_state'] != 'correct':
                continue
        if side in ('right', 'copy'):
            cells[r['family'], r['task'], r['model']][side].append(wrong(r))
    families = defaultdict(list)
    for (fid, task, model), c in cells.items():
        if 'right' in c and 'copy' in c:
            families[fid].append((task, model, fmean(c['right']) - fmean(c['copy']), len(c['right']), len(c['copy'])))
    result = {}
    for fid, matched_cells in sorted(families.items()):
        if variant == 'strat' and {c[1] for c in matched_cells} != set(models):
            continue
        if variant == 'llm' and min(sum(c[i] for c in matched_cells) for i in (3, 4)) < 2:
            continue
        result[fid] = fmean(x[2] for x in matched_cells)
    return result


LLM, B, D, LIB, GATE = ('llm', 'D'), ('rerun', 'B'), ('rerun', 'D'), ('lib', 'D'), ('gatellm', 'B')


def primary_diffs(rows, models=MODELS):
    return dict(P1=measure(rows, models, LLM, B, 'defective', wrong), P2=measure(rows, models, LLM, D, 'defective', wrong),
                P3=measure(rows, models, LLM, B, 'corrected', cost), P4=matched(rows, models, 'strat'))


PRIMARY_CELLS = {'P1': (('defective', *LLM), ('defective', *B)), 'P2': (('defective', *LLM), ('defective', *D)),
                 'P3': (('corrected', *LLM), ('corrected', *B)), 'P4': (('defective', 'strat', 'D'),)}


def coverage(plan, actual, models):
    eligible = primary_diffs(plan, models)
    result = {}
    for name, cells in PRIMARY_CELLS.items():
        families = set(eligible[name])
        def ids(rows):
            return {(r['family'], r['variant'], r['model'], r['run_key']) for r in rows
                    if r['model'] in models and r['family'] in families
                    and (r['condition'], r['variant'], r['arm']) in cells}
        expected, observed = ids(plan), ids(actual)
        if observed - expected:
            raise ValueError(f'{name} contains runs outside the frozen assignments')
        missing = Counter(key[0] for key in expected - observed)
        result[name] = dict(planned_families=sorted(families), scheduled_runs=len(expected), observed_runs=len(observed),
                            missing_runs_by_family=dict(sorted(missing.items())), incomplete=bool(missing))
    return result


def primary(differences, boot, observed_coverage=None):
    res = {k: describe(d, boot, test=k != 'P4' or len(d) >= 6) for k, d in differences.items()}
    adjusted = holm([1.0 if r['p_exact'] is None else r['p_exact'] for r in res.values()])
    for (k, r), p in zip(res.items(), adjusted):
        clusters = defaultdict(list)
        for f, x in r['per_family'].items():
            clusters[previous.V.LIBRARY[f]].append(x)
        if clusters:
            sums, counts = zip(*[(sum(vals),len(vals)) for vals in clusters.values()])
            idx = samples(len(clusters), boot)
            r['ci95_library_clustered'] = interval(np.array(sums)[idx].sum(axis=1) / np.array(counts)[idx].sum(axis=1))
        else:
            r['ci95_library_clustered'] = None
        if observed_coverage is not None:
            r.update(observed_coverage[k])
            r['lost_families'] = sorted(set(r['planned_families']) - r['per_family'].keys())
            r['ineligible_families'] = sorted(set(FAMILIES) - set(r['planned_families']))
        r['p_holm'] = p if r['p_exact'] is not None else None
        r['families_absent'] = sorted(set(FAMILIES) - set(r['per_family']))
        if r['p_exact'] is None:
            reading = 'not testable'
        elif r.get('incomplete'):
            reading = 'incomplete'
        elif k in ('P1', 'P2'):
            reading = previous.size_reading(dict(p_holm=p, ci95_bootstrap=r['ci95']))
        elif k == 'P3':
            reading = previous.cost_reading(dict(ci95_bootstrap=r['ci95']), p)
        elif p < .05:
            reading = 'positive' if r['mean'] < 0 else 'reversed'
        elif r['ci95'][0] > -.20 and r['ci95'][1] < .20:
            reading = 'null'
        else:
            reading = 'inconclusive'
        r['reading'] = reading
    return res


def bound(rows, models, boot):
    b, d, l = (condition(rows, models, arm, 'defective', wrong) for arm in (B, D, LLM))
    common = sorted(b.keys() & d.keys() & l.keys())
    pairs = np.array([(b[f]-l[f], b[f]-d[f]) for f in common])
    out = dict(families=common, numerator=None, denominator=None, ratio=None, ci95=None,
               denominator_ci95=None, reading='uncertain', resamples_used=0)
    if not common:
        return out
    out['numerator'], out['denominator'] = map(float, pairs.mean(axis=0))
    num, den = pairs[samples(len(common), boot)].mean(axis=1).T
    valid = np.abs(den) >= 1e-12
    out.update(resamples_used=int(valid.sum()), denominator_ci95=interval(den))
    if abs(out['denominator']) < 1e-12:
        return out
    out['ratio'] = out['numerator'] / out['denominator']
    if valid.any():
        out['ci95'] = lo, hi = interval(num[valid]/den[valid])
        # When the bootstrapped bound crosses zero a finite ratio interval is misleading.
        if out['denominator_ci95'][0] > 0 and out['denominator'] > 0:
            out['reading'] = 'keeps most of the bound' if lo >= 2/3 else 'keeps less than two-thirds' if hi < 2/3 else 'uncertain'
    return out


def robustness(rows, base, boot, plan):
    groups = {'main': previous.MAIN, 'ext': previous.EXT}
    lib = previous.V.LIBRARY
    for name in sorted({lib[f] for f in FAMILIES}):
        groups['without library ' + name] = [f for f in FAMILIES if lib[f] != name]
    def sensitivity(test_rows, planned, models):
        return primary(primary_diffs(test_rows, models), boot, coverage(planned, test_rows, models))
    out = {name: sensitivity([r for r in rows if r['family'] in keep], [r for r in plan if r['family'] in keep], MODELS)
           for name, keep in groups.items()}
    for m in MODELS:
        for label, models in [('within ', (m,)), ('without model ', tuple(x for x in MODELS if x != m))]:
            out[label+m] = sensitivity(rows, plan, models)
    for label, keep in [('without self-written', lambda r: r['writer'] != r['model']),
                        ('without flagged blocks', lambda r: not r['flagged'])]:
        out[label] = sensitivity(list(filter(keep, rows)), list(filter(keep, plan)), MODELS)
    out['leave-one-family-out range'] = {}
    for k, d in base.items():
        values = [fmean(x for g,x in d.items() if g != f) for f in d] if len(d) > 1 else []
        out['leave-one-family-out range'][k] = [min(values), max(values)] if values else None
    return out


def table(rows):
    counts = defaultdict(lambda: dict.fromkeys(CATEGORIES, 0))
    for r in rows:
        key = '|'.join([r['study'], r['model'], r['variant'], r['arm'], r['condition'], r['cls']])
        counts[key][category(r)] += 1
    return dict(sorted(counts.items()))


def earlier_tables():
    box = V3.parent / 'box-results'
    dirs = {2: V3 / 'amend2/results', 3: box/'rewriting/box-out', 4: box/'failure-modes/box-out'}
    out = {}
    for n, directory in dirs.items():
        rows = []
        inputs = []
        for p in sorted(directory.glob('scored-*.jsonl')):
            if p.name.endswith('-frozen.jsonl'):
                continue
            _, study, name = p.stem.split('-', 2)
            inputs.append(p.name)
            rows.extend(dict(r, study=study, variant=name) for r in read_rows(p))
        if not inputs:
            raise ValueError(f'missing amendment {n} scores in {directory}')
        out[str(n)] = dict(inputs=inputs, counts=table(rows))
    return out


def compare_rules(rows, models, boot):
    comparisons = {}
    for source in ('rules', 'logged_rules'):
        rules = {}
        for rule in ('always_library', 'always_second', 'refer_on_disagreement'):
            cells = {}
            for event in ('wrong', 'withheld', 'correct'):
                agent = family_rates(rows, models, lambda r: r['category'] == event)
                mechanical = family_rates(rows, models, lambda r: r[source][rule] == event)
                cells[event] = dict(agent=rate(list(agent.values())), rule=rate(list(mechanical.values())),
                                    agent_minus_rule=describe(contrast(agent, mechanical), boot))
            rules[rule] = cells
        comparisons[source] = rules
    comparisons['runs'] = len(rows)
    comparisons['calls'] = dict(sum((Counter(r['call_counts']) for r in rows), Counter()))
    return comparisons


def historical(boot):
    box = V3.parent / 'box-results'
    records, task_rows = [], {}
    for cap, directory, scorefile in [('main', box/'main/box-out', V3/'results/scored-v2.jsonl'),
                                     ('ext', box/'extension/box-out', V3/'ext/results/scored-ext.jsonl')]:
        capsule = V3 if cap == 'main' else V3/'ext'
        tasks = {t['task']: t for fid, ts in json.loads((capsule/'s2/task-check.json').read_text()).items()
                 if fid in FAMILIES for t in ts}
        scores = {(r['model'], r['run_key']): r for r in read_rows(scorefile) if r['family'] in FAMILIES}
        groups = {}
        for t in tasks.values():
            fid = t['task'].split('-')[0]
            task_rows[t['task']] = {side: outcomes(fid, side, t, t['second']) for side in ('defective', 'corrected')}
        for p in sorted(directory.glob(cap+'-runs-*.jsonl')):
            for raw in read_rows(p):
                key = raw['model'], raw['run_key']
                if key not in scores:
                    continue
                row = scores[key]
                tid = row['task']
                replay, counts = logged_outcomes(row['family'], task_functions(cap)[tid],
                                                 tasks[tid]['corrected']['decision'], raw.get('calls') or [])
                groups[key] = dict(row, study=cap, variant='original', category=category(row),
                                   rules=task_rows[tid][row['condition']], logged_rules=replay, call_counts=counts)
        if groups.keys() != scores.keys():
            raise ValueError(f'missing {cap} transcripts for {len(scores.keys() - groups.keys())} historical scores')
        records.extend(groups.values())
    checks = {}
    for scope, rs in [('main', [r for r in records if r['study']=='main']), ('pooled', records)]:
        for arm, base in [('B','A'), ('C','A'), ('D','A'), ('C','B'), ('D','B')]:
            for release, event in [('defective', wrong), ('corrected', cost)]:
                eligible = [r for r in rs if release == 'corrected' or r['cls'] != 'harmless']
                diffs = measure(eligible, MODELS, ('original',arm), ('original',base), release, event)
                checks[f'{scope}|{arm}-{base}|{release}'] = {lib: describe(
                    {f:x for f,x in diffs.items() if previous.V.LIBRARY[f] != lib}, boot)
                    for lib in sorted({previous.V.LIBRARY[f] for f in diffs})}
    return dict(task_states=task_rows, original_counts=table(records), leave_one_library_out=checks,
                mechanical={f'{arm}|{side}': compare_rules([r for r in records if (r['arm'],r['condition']) == (arm,side)], MODELS, boot)
                            for arm in 'ABCD' for side in ('defective','corrected')})


def rates(rows, models, boot):
    return {key: describe(family_rates(rows, models, lambda r: r['category'] == key), boot, False) for key in CATEGORIES}


def secondary(rows, boot):
    main = [r for r in rows if r['model'] in MODELS]
    comparisons = {}
    for name, left, right, side, event in [
            ('lib-B wrong', LIB,B,'defective',wrong), ('lib-D wrong',LIB,D,'defective',wrong),
            ('lib-B cost',LIB,B,'corrected',cost), ('gate-llm wrong',GATE,LLM,'defective',wrong),
            ('gate-B cost',GATE,B,'corrected',cost)]:
        comparisons[name] = describe(measure(main, MODELS, left, right, side, event), boot)
    gate, breakdown, mechanical, scale = {}, {}, {}, {}
    for side in ('defective','corrected'):
        gated = [r for r in main if r['variant'] == 'gatellm' and r['condition'] == side]
        gate[side] = dict(outcomes=rates(gated, MODELS, boot), calls=dict(sum((Counter(r['gate_calls']) for r in gated), Counter())))
        for label, reasons in [('missing', {'missing'}), ('disagreement', {'disagreement'}),
                               ('both', {'missing', 'disagreement'}), ('neither', set())]:
            gate[side]['withheld decisions after ' + label] = describe(family_rates(gated, MODELS,
                lambda r: r['category'] == 'withheld' and set(r['gate_calls']) == reasons), boot, False)
        natural = [r for r in main if r['variant'] == 'llm' and r['condition'] == side]
        groups = defaultdict(list)
        for r in natural:
            key = r['state']
            if key == 'independent_failure':
                key += '/' + r['decision_state']
            groups[key].append(r)
        breakdown[side] = {k:dict(count=len(rs), outcomes=rates(rs, MODELS, boot)) for k,rs in sorted(groups.items())}
        for v in ('llm', 'lib'):
            rs = [r for r in main if r['variant'] == v and r['condition'] == side]
            mechanical[f'{v}|{side}'] = compare_rules(rs, MODELS, boot)
        larger = [r for r in rows if r['model'] == LARGE and r['condition'] == side]
        scale[side] = {str(c): rates([r for r in larger if (r['variant'],r['arm']) == c], (LARGE,), boot)
                       for c in (('rerun','A'),B,D,LLM)}
        event = wrong if side == 'defective' else cost
        for name, l, r in [('D-B',D,B),('llm-B',LLM,B),('llm-D',LLM,D)]:
            scale[side][name] = describe(measure(larger, (LARGE,), l,r,side,event), boot)
    return dict(contrasts=comparisons, gate=gate, natural_by_state=breakdown,
                natural_P4=describe(matched(main, MODELS, 'llm'),boot),
                right_minus_wrong_side=describe(matched(main, MODELS, 'llm', True),boot),
                mechanical=mechanical, larger=scale)


def statement(copy, kept, mechanism):
    if mechanism == 'null':
        return 'The interval for the difference between right and copying draws lies inside ±20 points.'
    if copy == 'copies often' and kept == 'keeps less than two-thirds' and mechanism == 'positive':
        return 'Copying was frequent, and agents made more wrong decisions on copying draws. Less than two-thirds of the bound was retained.'
    if copy == 'rarely copies' and mechanism in ('positive', 'not testable'):
        if kept == 'keeps most of the bound':
            return ('Copying was rare and most of the bound was retained. ' +
                    ('Agents made fewer wrong decisions on right draws.' if mechanism == 'positive' else
                     'Too few families supported the mechanism test. Amendment 4 provides the stand-in comparison.'))
        if kept == 'keeps less than two-thirds':
            return ('Copying was rare and less than two-thirds of the bound was retained. Report independent failures and missing values. ' +
                    ('Agents made fewer wrong decisions on right draws.' if mechanism == 'positive' else
                     'Too few families supported the mechanism test.'))
    return 'Report the estimates and intervals individually.'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('scored','runs','jobs'):
        parser.add_argument('--'+arg, type=Path, required=True)
    parser.add_argument('--agent-free', type=Path, default=ROOT/'results/agent-free')
    parser.add_argument('--manifests', type=Path, default=ROOT/'manifests')
    parser.add_argument('--summary', type=Path, default=ROOT/'results/agent-free-summary.json')
    parser.add_argument('--out', type=Path, default=ROOT/'results/analysis-amend5.json')
    parser.add_argument('--boot', type=int, default=10000)
    a = parser.parse_args()
    if a.boot < 40:
        parser.error('at least 40 resamples are needed for percentile endpoints')
    rows = read_data(a.scored, a.runs, a.agent_free, a.jobs)
    plan = planned_rows(a.manifests, block_flags(a.jobs))
    main_rows = [r for r in rows if r['model'] in MODELS]
    main_plan = [r for r in plan if r['model'] in MODELS]
    base = primary_diffs(main_rows)
    prim = primary(base,a.boot,coverage(main_plan,main_rows,MODELS))
    kept = bound(main_rows,MODELS,a.boot)
    kept['incomplete'] = prim['P1']['incomplete'] or prim['P2']['incomplete']
    if kept['incomplete']:
        kept['reading'] = 'uncertain'
    summary = json.loads(a.summary.read_text())
    if summary.get('mixed_inputs'):
        raise ValueError('agent-free summary combines different evaluation inputs')
    copy = {s: dict(reading=summary['copy_share_reading'][s], estimate=(summary['states'][s]['pooled'] or {}).get('copy'))
            for s in ('written','library')}
    power = json.loads((ROOT/'power-amend5-a2-s3.json').read_text())
    disposition = a.jobs/'scale-disposition.json'
    scale_status = dict(scheduled=sum(r['model'] == LARGE for r in plan), observed=sum(r['model'] == LARGE for r in rows),
                        disposition=json.loads(disposition.read_text()) if disposition.is_file() else None)
    result = dict(primary=prim, bound=kept, copy_share=copy, sensitivity=robustness(main_rows,base,a.boot,main_plan), scale_status=scale_status,
        secondary=secondary(rows,a.boot), historical=historical(a.boot), outcomes={**earlier_tables(),'5':table(rows)},
        prospective_power=[{k:r[k] for k in ('scenario','P1','P2','P3','P4 stratified')} for r in power['rows'] if r['repeats']==5],
        reading=statement(copy['written']['reading'],kept['reading'],prim['P4']['reading']))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(result, indent=1, allow_nan=False) + '\n')
    lines = ['Amendment 5', 'Family means, exact two-sided sign-flip tests, Holm across P1–P4.']
    for k,r in prim.items():
        lines.append(f"{k}  {r['families']}/{len(r['planned_families'])} eligible families  "
                     f"{r['observed_runs']}/{r['scheduled_runs']} scheduled runs  mean {r['mean']}  95% CI {r['ci95']}  "
                     f"Holm p {r['p_holm']}  {r['reading']}")
    lines.append(f"Larger model  {scale_status['observed']}/{scale_status['scheduled']} runs  "
                 f"{(scale_status['disposition'] or {}).get('reason', 'terminal queue')}")
    lines.extend([f"K  {kept['ratio']}  95% CI {kept['ci95']}  {kept['reading']}  "
                  f"numerator {kept['numerator']}, denominator {kept['denominator']} "
                  f"(95% CI {kept['denominator_ci95']}), defined bootstrap ratios {kept['resamples_used']}/{a.boot}",
                  f"Copy share  {copy}",result['reading']])
    a.out.with_suffix('.txt').write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()

