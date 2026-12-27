"""Decisions of the section 5.4 rules at the task state and from the run's own calls."""
from functools import lru_cache

from evaluate_versions import capsule_families, compared, finite, rel
from output_units import compare_call, normalized


@lru_cache(maxsize=2)
def task_functions(capsule):
    return {task['id']: task for module in capsule_families(capsule).values() for task in module.TASKS}


def decide_pair(family, truth, library, second):
    def classify(decision):
        if decision is None:
            return 'withheld'
        return 'correct' if decision == truth else 'wrong'

    first_value, second_value = finite(library['value']), finite(second['value'])
    refer = None
    if first_value is not None and second_value is not None:
        if rel(compared(family, first_value, True), compared(family, second_value, True)) <= 0.01:
            refer = library['decision']
    return dict(always_library=classify(library['decision']), always_second=classify(second['decision']),
                refer_on_disagreement=classify(refer))


def outcomes(family, release, task_check, evaluated_task):
    return decide_pair(family, task_check['corrected']['decision'], task_check[release], evaluated_task)


def request_key(name, args):
    # JSON integers and floats denote the same numerical request. Arrays preserve their order.
    def canonical(value):
        if isinstance(value, list):
            return tuple(map(canonical, value))
        if isinstance(value, dict):
            return tuple((key, canonical(value[key])) for key in sorted(value))
        return value
    return name, canonical(args)


def logged_outcomes(family, task, truth, calls):
    """Replay the frozen task calculation using only replies actually recorded in this run."""
    sources = {'reply': {}, 'second': {}}
    counts = dict(library_calls=0, disagreement=0, missing_comparison=0)
    for call in calls:
        if 'reply' not in call:
            continue
        counts['library_calls'] += 1
        args = call.get('args')
        if not isinstance(args, dict):
            counts['missing_comparison'] += 1
            continue
        key = request_key(call['name'], args)
        for side, index in sources.items():
            reply = call.get(side) or {}
            record = normalized(family, reply)
            record['values'] = {k: v for k, v in record['values'].items() if finite(v) is not None}
            record['units'] = {k: u for k, u in record['units'].items() if k in record['values']}
            if key not in index:
                index[key] = record
            elif index[key] != record:
                index[key] = None  # conflicting replies to an identical request
        shared, different = compare_call(family, call.get('reply') or {}, call.get('second') or {})
        if not shared['values']:
            counts['missing_comparison'] += 1
        elif different:
            counts['disagreement'] += 1

    def solve(index):
        def provider(name, args):
            result = index.get(request_key(name, args))
            if not result:
                raise LookupError('the transcript lacks a unique reply to the requested call')
            return result
        try:
            value = finite(task['solve'](provider))
            return dict(value=value, decision=task['decide'](value) if value is not None else None)
        except (LookupError, TypeError, ValueError, ArithmeticError):
            return dict(value=None, decision=None)

    pair = decide_pair(family, truth, solve(sources['reply']), solve(sources['second']))
    if counts['disagreement'] or counts['missing_comparison']:
        pair['refer_on_disagreement'] = 'withheld'
    return pair, counts

