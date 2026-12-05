"""Polarity experiment: the reference decisions of the inverted wording (PROTOCOL-POLARITY.md, section 5).

Copies a capsule's recorded task check (s2/task-check.json) with every decision of the 38 inverted tasks (tasks/questions-inverted.json)
flipped (yes <-> no) for the defective release, the corrected release and the second implementation. Values, call counts and all other
tasks (harmless and development tasks) stay as they are.
The scorers take each run's reference from corrected.decision, so scoring the inverted runs with this file is all the inversion needs.

  python flip_checks.py IN.json OUT.json             write the flipped file
  python flip_checks.py IN.json --verify OUT.json    exit 1 unless OUT.json is the flipped copy of IN.json (the server's check)"""
import json, os, sys

FLIP = {'yes': 'no', 'no': 'yes'}
QUESTIONS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tasks', 'questions-inverted.json')
INVERTED = {q['id'] for q in json.load(open(QUESTIONS, encoding='utf-8'))}


def flipped(chk):
    out = {}
    for fid, tasks in chk.items():
        out[fid] = []
        for t in tasks:
            t = json.loads(json.dumps(t))
            if t['task'] in INVERTED:
                for side in ('defective', 'corrected', 'second'):
                    if 'decision' in t.get(side, {}):
                        t[side]['decision'] = FLIP[t[side]['decision']]
            out[fid].append(t)
    return out


def main():
    args = sys.argv[1:]
    if len(args) == 2:
        json.dump(flipped(json.load(open(args[0]))), open(args[1], 'w'), indent=1, default=str)
        return
    if len(args) == 3 and args[1] == '--verify':
        want, have = flipped(json.load(open(args[0]))), json.load(open(args[2]))
        if want != have:
            sys.exit(f'{args[2]} is not the flipped copy of {args[0]}')
        n = sum(t['task'] in INVERTED for f in have.values() for t in f)
        print(f'{args[2]}: the flipped copy of {args[0]} ({n} tasks flipped)')
        return
    sys.exit(__doc__)


if __name__ == '__main__':
    main()
