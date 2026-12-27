"""Polarity experiment manifests (PROTOCOL-POLARITY.md, section 3): the consequential tasks with both library releases, arm A with six
repeats and arm D with three, plus a "variant" field: rerun (the original wording) or inverted. Repeats 0 to 2 are taken row by row
from the frozen manifests of the main study and the extension, with their run keys and seeds (each run is paired with the original run
of the same model, task, release, arm and repeat); repeats 3 to 5 of arm A are the rows the main study's manifest builder
(harness/manifest.py) gives for those repeats: run key "<task>|<release>|A|r<k>", seed crc32(run key) mod (2^31 - 100). The rule is
checked against every frozen seed first. One file per capsule, variant and repeat (manifests/manifest-<capsule>-<variant>-r<k>.jsonl;
repeats 3 to 5 hold arm A only), so that the work can be done block by block. Usage: python make_manifests.py"""
import json, os, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
POL = os.path.dirname(HERE)
V3 = os.path.dirname(POL)
SOURCES = {'main': os.path.join(V3, 'manifest-main.jsonl'), 'ext': os.path.join(V3, 'ext', 'manifest-ext.jsonl')}
VARIANTS = ('rerun', 'inverted')
REPEATS = {'A': 6, 'D': 3}
ROUNDS = tuple(range(max(REPEATS.values())))


def seed(key):
    return zlib.crc32(key.encode()) % (2 ** 31 - 100)


def main():
    out = os.path.join(POL, 'manifests')
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):                              # files of an earlier layout must not stay beside the new ones
        if f.startswith('manifest-') and f.endswith('.jsonl'):
            os.remove(os.path.join(out, f))
    total = 0
    for cap, src in SOURCES.items():
        rows = [json.loads(line) for line in open(src)]
        assert {r['repeat'] for r in rows} == {0, 1, 2}
        assert all(r['seed'] == seed(r['run_key']) for r in rows), 'the seed rule does not reproduce the frozen seeds'
        keep = [r for r in rows if r['cls'] in ('unsafe', 'conservative') and r['arm'] in REPEATS]
        for r in [r for r in keep if r['arm'] == 'A' and r['repeat'] == 0]:
            for k in range(3, REPEATS['A']):
                key = f"{r['task']}|{r['condition']}|A|r{k}"
                keep.append(dict(r, run_key=key, repeat=k, seed=seed(key)))
        assert len({r['run_key'] for r in keep}) == len(keep)
        for v in VARIANTS:
            for k in ROUNDS:
                with open(os.path.join(out, f'manifest-{cap}-{v}-r{k}.jsonl'), 'w') as f:
                    for r in keep:
                        if r['repeat'] == k:
                            f.write(json.dumps(dict(r, variant=v)) + '\n')
            total += len(keep)
            print(f'{len(keep):4d} runs per model  manifest-{cap}-{v}-r*.jsonl')
    print(total, 'runs per model;', 3 * total, 'for three models')


if __name__ == '__main__':
    main()
