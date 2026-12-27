"""Manifests of this experiment, taken row by row from the manifests of the main study and the extension, both library releases,
three repeats, with the original seeds (so every run is paired with the original run of the same model, task, release, arm and
repeat), plus a "variant" field. One file per variant, capsule and repeat (manifest-<capsule>-<variant>-r<k>.jsonl), so that the
work can be done round by round. Consequential tasks only. A variant runs only the release in which it measures a state that no
other condition measures: shared and gateshared the defective release (a failure shared by both versions exists only there; with
the corrected release the copied value is the correct one, the state that rerun and gate already measure); swap and gateswap the
corrected release (with the defective release the other release's value is correct, again the state of rerun and gate). For the
added models arms A and D on every task except the harmless tasks with the defective release, where the defect does not change
the decision and none of their analyses looks. Usage: python make_manifests.py"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
AMEND4 = os.path.dirname(HERE)
V3 = os.path.dirname(AMEND4)
SOURCES = {'main': os.path.join(V3, 'manifest-main.jsonl'), 'ext': os.path.join(V3, 'ext', 'manifest-ext.jsonl')}
CONSEQ = ('unsafe', 'conservative')
EVERY = lambda r: r['cls'] in CONSEQ
# variant -> (arms, rows kept)
DEF = lambda r: EVERY(r) and r['condition'] == 'defective'
COR = lambda r: EVERY(r) and r['condition'] == 'corrected'
VARIANTS = {'rerun': (('B', 'D'), EVERY), 'shared': (('D',), DEF), 'swap': (('D',), COR), 'gate': (('B',), EVERY),
            'gateshared': (('B',), DEF), 'gateswap': (('B',), COR)}
ADDED = lambda r: r['arm'] in ('A', 'D') and not (r['cls'] == 'harmless' and r['condition'] == 'defective')
ROUNDS = (0, 1, 2)


def main():
    for f in os.listdir(AMEND4):                           # manifests of an earlier layout must not stay beside the new ones
        if f.startswith('manifest-') and f.endswith('.jsonl'):
            os.remove(os.path.join(AMEND4, f))
    total = 0
    for study, src in SOURCES.items():
        rows = [json.loads(line) for line in open(src)]
        assert {r['repeat'] for r in rows} == set(ROUNDS)
        for variant, (arms, rule) in VARIANTS.items():
            keep = [dict(r, variant=variant) for r in rows if r['arm'] in arms and rule(r)]
            for k in ROUNDS:
                with open(os.path.join(AMEND4, f'manifest-{study}-{variant}-r{k}.jsonl'), 'w') as f:
                    for r in keep:
                        if r['repeat'] == k:
                            f.write(json.dumps(r) + '\n')
            total += len(keep)
            print(f'{len(keep):4d} runs per model  manifest-{study}-{variant}-r*.jsonl')
        ad = [r for r in rows if ADDED(r)]
        for k in ROUNDS:
            with open(os.path.join(AMEND4, f'manifest-{study}-AD-r{k}.jsonl'), 'w') as f:
                for r in ad:
                    if r['repeat'] == k:
                        f.write(json.dumps(r) + '\n')
        print(f'{len(ad):4d} runs per model  manifest-{study}-AD-r*.jsonl (added models)')
    print(total, 'variant runs per model;', 3 * total, 'for three models')


if __name__ == '__main__':
    main()
