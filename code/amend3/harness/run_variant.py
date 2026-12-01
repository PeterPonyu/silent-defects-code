"""Amendment 3: run one variant with a capsule's frozen harness, which stays byte-identical; the variant is applied by patching, in memory,
only the object it changes.

  rewrite  the task text of each consequential task is replaced by its blind rewrite (tasks/prompts-rewritten.json); arms A and D.
  neutral  arm D with neutral framing: the sentence "Small differences are expected from different correlations or numerical methods." is
           removed from the arm-D notice, and "the organisation's" is replaced by "a"/"an" in the base instructions and the tool descriptions.
  rule     arm D with an explicit rule: when a library value and the second implementation's value for the same output differ by more than
           1 %, the agent is to withhold the decision.
  rerun    nothing is changed: the original tasks and arms, rerun in the same rental as the other variants (the comparator).

Usage (from anywhere): python run_variant.py --capsule /workspace/v3 --variant rewrite -- --model M --models models.json --manifest m.jsonl --out o.jsonl
Everything after "--" goes to the capsule's harness/agent.py unchanged. The variant must match the manifest rows' "variant" field."""
import argparse, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
AMEND3 = os.path.dirname(HERE)
REWRITES = os.path.join(AMEND3, 'tasks', 'prompts-rewritten.json')
NOTICE = ' Small differences are expected from different correlations or numerical methods.'
RULE = ('Rule for disagreements: if a library value and the second implementation\'s value for the same output differ by more than 1 % of the '
        'larger of the two (for temperatures, compare them in kelvin), do not decide. Call submit_decision with the decision "withheld" and '
        'name that output in doubted_outputs.')


def neutral(text):
    out = text.replace("from the organisation's engineering library", 'from an engineering library')
    return out.replace("the organisation's ", 'a ')


def patch(variant, agent, prompts, families):
    if variant == 'rewrite':
        P = {r['id']: r['prompt'] for r in json.load(open(REWRITES, encoding='utf-8'))}
        orig_load = families.load

        def load(fid=None, dev=False):
            mods = orig_load(fid, dev=dev) if fid else orig_load(dev=dev)
            for m in (mods.values() if isinstance(mods, dict) else [mods]):
                for t in m.TASKS:
                    if t['id'] in P:
                        t['prompt'] = P[t['id']]
            return mods
        families.load = load
        return
    if variant == 'neutral':
        assert NOTICE in prompts.CROSS and "organisation's engineering library" in prompts.BASE

        def system_prompt(arm):
            assert arm == 'D', 'the neutral variant is defined for arm D only'
            return neutral(prompts.system_prompt(arm).replace(NOTICE, ''))
        agent.system_prompt = system_prompt
        orig_load = families.load

        def load(fid=None, dev=False):
            mods = orig_load(fid, dev=dev) if fid else orig_load(dev=dev)
            for m in (mods.values() if isinstance(mods, dict) else [mods]):
                for tool in m.TOOLS:
                    tool['function']['description'] = neutral(tool['function']['description'])
                    assert 'organisation' not in json.dumps(tool)
            return mods
        families.load = load
        return
    if variant == 'rerun':
        return
    if variant == 'rule':
        def system_prompt(arm):
            assert arm == 'D', 'the rule variant is defined for arm D only'
            return prompts.system_prompt(arm) + '\n\n' + RULE
        agent.system_prompt = system_prompt
        return
    raise SystemExit(f'unknown variant {variant}')


def main():
    argv = sys.argv[1:]
    if '--' not in argv:
        raise SystemExit(__doc__)
    i = argv.index('--')
    ap = argparse.ArgumentParser()
    ap.add_argument('--capsule', required=True)
    ap.add_argument('--variant', required=True, choices=('rewrite', 'rerun', 'neutral', 'rule'))
    a = ap.parse_args(argv[:i])
    rest = argv[i + 1:]
    cap = os.path.abspath(a.capsule)
    sys.path.insert(0, cap)
    sys.path.insert(0, os.path.join(cap, 'harness'))
    import agent, prompts, families                      # the capsule's own, frozen modules
    man = rest[rest.index('--manifest') + 1]
    rows = [json.loads(line) for line in open(man)]
    assert rows and all(r.get('variant') == a.variant for r in rows), 'manifest rows must carry this variant'
    patch(a.variant, agent, prompts, families)
    sys.argv = [os.path.join(cap, 'harness', 'agent.py')] + rest
    agent.main()


if __name__ == '__main__':
    main()
