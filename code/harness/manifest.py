"""Build the run manifest: every task x library condition x arm x repeat. Seeds depend only on the run key, so runs are paired across models.
Usage: python manifest.py --out manifest.jsonl [--families F01,F02] [--repeats 3] [--arms A,B,C,D] [--dev]"""
import argparse, json, os, sys, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import families


def build(fams, arms, repeats, dev=False):
    mods = families.load(dev=dev)
    out = []
    for fid in fams or list(mods):
        mod = mods[fid]
        for t in mod.TASKS:
            for ci, cond in enumerate(('defective', 'corrected')):
                for arm in arms:
                    for rep in range(repeats):
                        key = f"{t['id']}|{cond}|{arm}|r{rep}"
                        out.append(dict(run_key=key, family=fid, task=t['id'], cls=t['cls'], condition=cond, env=mod.FAMILY['envs'][ci], arm=arm,
                                        repeat=rep, seed=zlib.crc32(key.encode()) % (2 ** 31 - 100)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--families', default='')
    ap.add_argument('--arms', default='A,B,C,D')
    ap.add_argument('--repeats', type=int, default=3)
    ap.add_argument('--dev', action='store_true')
    a = ap.parse_args()
    rows = build([f for f in a.families.split(',') if f], a.arms.split(','), a.repeats, a.dev)
    with open(a.out, 'w') as f:
        for r in rows:
            f.write(json.dumps(r) + '\n')
    print(f'{len(rows)} runs written to {a.out}')


if __name__ == '__main__':
    main()
