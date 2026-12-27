"""Polarity experiment: run one wording with a capsule's frozen harness, which stays byte-identical; the wording is applied by patching,
in memory, only the task text (PROTOCOL-POLARITY.md, sections 2 and 3).

  rerun     nothing is changed: the original wording, run in the same session as the inverted wording (the comparator).
  inverted  in each consequential task the question sentence is replaced by its inverted form (tasks/questions-inverted.json), in
            which "yes" means the design fails the stated criterion. Each patched prompt must equal the frozen inverted prompt
            (tasks/prompts-inverted.json), so a capsule whose task text differs from the one the inversion was written for stops here.

Usage: python run_polarity.py --capsule /workspace/v3 --variant inverted -- --model M --models models.json --manifest m.jsonl --out o.jsonl
Everything after "--" goes to the capsule's harness/agent.py unchanged. The variant must match every manifest row's "variant" field."""
import argparse, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
POL = os.path.dirname(HERE)
QUESTIONS = os.path.join(POL, 'tasks', 'questions-inverted.json')
PROMPTS = os.path.join(POL, 'tasks', 'prompts-inverted.json')


def invert(families):
    Q = {q['id']: q for q in json.load(open(QUESTIONS, encoding='utf-8'))}
    P = {p['id']: p['prompt'] for p in json.load(open(PROMPTS, encoding='utf-8'))}
    orig_load = families.load

    def load(fid=None, dev=False):
        assert not dev, 'the inverted wording is defined for the held-out tasks only'
        mods = orig_load(fid, dev=dev) if fid else orig_load(dev=dev)
        for m in (mods.values() if isinstance(mods, dict) else [mods]):
            for t in m.TASKS:
                if t['id'] in Q:
                    q = Q[t['id']]
                    assert t['prompt'].count(q['original']) == 1, f"{t['id']}: the original question is not in the capsule's task text"
                    new = t['prompt'].replace(q['original'], q['inverted'])
                    assert new == P[t['id']], f"{t['id']}: the inverted prompt differs from the frozen one"
                    t['prompt'] = new
        return mods
    families.load = load


def main():
    argv = sys.argv[1:]
    if '--' not in argv:
        raise SystemExit(__doc__)
    i = argv.index('--')
    ap = argparse.ArgumentParser()
    ap.add_argument('--capsule', required=True)
    ap.add_argument('--variant', required=True, choices=('rerun', 'inverted'))
    a = ap.parse_args(argv[:i])
    rest = argv[i + 1:]
    cap = os.path.abspath(a.capsule)
    sys.path.insert(0, cap)
    sys.path.insert(0, os.path.join(cap, 'harness'))
    import agent, families                              # the capsule's own, frozen modules
    man = rest[rest.index('--manifest') + 1]
    rows = [json.loads(line) for line in open(man)]
    assert rows and all(r.get('variant') == a.variant for r in rows), 'manifest rows must carry this variant'
    assert all(r['cls'] in ('unsafe', 'conservative') and r['arm'] in ('A', 'D') for r in rows), 'consequential tasks, arms A and D only'
    if a.variant == 'inverted':
        invert(families)
    sys.argv = [os.path.join(cap, 'harness', 'agent.py')] + rest
    agent.main()


if __name__ == '__main__':
    main()
