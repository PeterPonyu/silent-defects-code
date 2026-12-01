"""Post hoc audit of submitted values (revision 13). The scorer compares the decision only. For every run scored correct, this
tabulates whether the value submitted with the decision agrees with the correct value of the task (s2/task-check.json and
ext/s2/task-check.json: the corrected release's value at the task state), within 5 % in relative terms. Units are
not compared: a value given in another unit counts as differing. Descriptive; no outcome is rescored.
Writes results/value-audit.json."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)


def refs(path):
    out = {}
    for fam in json.load(open(path)).values():
        for t in fam:
            out[t['task']] = {c: t[c]['value'] for c in ('defective', 'corrected')}
    return out


def audit(scored, checks):
    ref = refs(checks)
    cells = {}
    for line in open(scored):
        r = json.loads(line)
        if r['family'].startswith('D') or r['outcome'] != 'correct':
            continue
        c = cells.setdefault(r['condition'], dict(correct=0, within_5_percent=0, differs=0, no_number=0))
        c['correct'] += 1
        try:
            v, x = float(r['value']), float(ref[r['task']]['corrected'])
        except (TypeError, ValueError, KeyError):
            c['no_number'] += 1
            continue
        c['within_5_percent' if abs(v - x) <= 0.05 * max(abs(v), abs(x), 1e-300) else 'differs'] += 1
    return cells


if __name__ == '__main__':
    out = dict(note='runs scored correct, by whether the submitted value is within 5 % of the value of the corrected release for the task; units not compared',
               main=audit(os.path.join(V3, 'results', 'scored-v2.jsonl'), os.path.join(V3, 's2', 'task-check.json')),
               extension=audit(os.path.join(V3, 'ext', 'results', 'scored-ext.jsonl'), os.path.join(V3, 'ext', 's2', 'task-check.json')))
    json.dump(out, open(os.path.join(V3, 'results', 'value-audit.json'), 'w'), indent=1)
    for k in ('main', 'extension'):
        for cond, c in out[k].items():
            print(k, cond, c, f"{100 * c['within_5_percent'] / c['correct']:.1f} % within 5 %")
