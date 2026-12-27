"""Amendment 3 manifests, taken row by row from the frozen manifests of the main study and the extension: consequential tasks only, both
library releases, three repeats, with the original run keys and seeds (so every variant run is paired with the original run of the same
model, task, release, arm and repeat), plus a "variant" field. Usage: python make_manifests.py"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
AMEND3 = os.path.dirname(HERE)
V3 = os.path.dirname(AMEND3)
SOURCES = {'main': os.path.join(V3, 'manifest-main.jsonl'), 'ext': os.path.join(V3, 'ext', 'manifest-ext.jsonl')}
VARIANTS = {'rewrite': ('A', 'D'), 'rerun': ('A', 'D'), 'neutral': ('D',), 'rule': ('D',)}


def main():
    for study, src in SOURCES.items():
        rows = [json.loads(line) for line in open(src)]
        for variant, arms in VARIANTS.items():
            keep = [dict(r, variant=variant) for r in rows if r['cls'] in ('unsafe', 'conservative') and r['arm'] in arms]
            out = os.path.join(AMEND3, f'manifest-{study}-{variant}.jsonl')
            with open(out, 'w') as f:
                for r in keep:
                    f.write(json.dumps(r) + '\n')
            print(f'{len(keep):4d} runs per model  {os.path.basename(out)}')


if __name__ == '__main__':
    main()
