"""Generate the pools, draw ledger and model-specific JSONL manifests in one directory.

python make_manifests5.py --results results/agent-free --out manifests
An identical directory can be verified by rerunning the command.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import tempfile
import zlib

from draws import ROOT, V3, LARGE, MAIN_MODELS, draw, load_pools, strata


def base_rows():
    for capsule, source in (('main', V3 / 'manifest-main.jsonl'), ('ext', V3 / 'ext/manifest-ext.jsonl')):
        for line in source.read_text().splitlines():
            row = json.loads(line)
            if row['repeat'] == 0 and row['cls'] in ('unsafe', 'conservative') and row['arm'] in ('A', 'B', 'D'):
                yield capsule, row


def runs(pools):
    libraries = sum(bool(family['library']) for family in pools.values()) >= 8
    for cap, base in base_rows():
        task, fid, release, arm = (base[k] for k in ('task', 'family', 'condition', 'arm'))
        if fid not in pools:
            raise ValueError(f'missing evaluation records for {fid}')
        family = pools[fid]
        subsets = strata(family, task)
        for model in (*MAIN_MODELS, LARGE):
            large = model == LARGE
            if arm == 'A' and not large:
                continue
            for k in range(3 if large else 5):
                run_key = f'{task}|{release}|{arm}|r{k}'
                row = dict(base, run_key=run_key, repeat=k, seed=zlib.crc32(run_key.encode()) % (2**31 - 100),
                           model=model, capsule=cap)
                yield dict(row, variant='rerun')
                key = f'{task}|{release}|{model}|{k}'
                if family['written'] and (arm == 'D' or (arm == 'B' and not large)):
                    yield dict(row, variant='llm' if arm == 'D' else 'gatellm', **draw(family['written'], task, key))
                if arm != 'D' or large:
                    continue
                if libraries and family['library']:
                    yield dict(row, variant='lib', **draw(family['library'], task, 'lib|' + key))
                if release == 'defective' and k < 3 and all(subsets.values()):
                    for state, pool in subsets.items():
                        key = f'{task}|strat-{state}|{model}|{k}'
                        # Pair the model seed across the two sides, with distinct resume/scoring keys.
                        yield dict(row, variant='strat', stratum=state, run_key=f'{run_key}|strat-{state}',
                                   **draw(pool, task, key))


def generate(directory, results):
    pools = load_pools(results)
    parts = defaultdict(list)
    ledger = {}
    for row in runs(pools):
        name = 'manifest-{capsule}-{variant}-{model}-r{repeat}.jsonl'.format(**row)
        parts[name].append(row)
        if 'draw_key' in row:
            chosen = {k: row[k] for k in ('version_id', 'version_state', 'draw_pool_size', 'draw_index')}
            old = ledger.setdefault(row['draw_key'], chosen)
            if chosen != old:
                raise ValueError(f"inconsistent shared draw {row['draw_key']}")
    directory = Path(directory)
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory.parent) as build:
        stage = Path(build) / 'manifests'
        stage.mkdir()
        def save(name, obj):
            (stage / name).write_text(json.dumps(obj, indent=1, sort_keys=True) + '\n')
        save('pools.json', pools)
        save('draws.json', ledger)
        for name, rows in parts.items():
            if len({r['run_key'] for r in rows}) != len(rows):
                raise ValueError(f'duplicate run key in {name}')
            (stage / name).write_text(''.join(json.dumps(r, sort_keys=True) + '\n' for r in rows))
        counts = Counter((r['variant'] if r['model'] != LARGE else 'larger/' + r['variant'])
                         for rows in parts.values() for r in rows)
        report = dict(runs=dict(sorted(counts.items())), usable_library_families=sum(bool(p['library']) for p in pools.values()),
                      empty_written=sorted(f for f, p in pools.items() if not p['written']))
        save('coverage.json', report)
        if directory.exists():
            if {p.name for p in directory.iterdir()} != {p.name for p in stage.iterdir()} or any(
                    (directory / p.name).read_bytes() != p.read_bytes() for p in stage.iterdir()):
                raise ValueError(f'{directory} already contains different manifests, choose an empty new destination')
        else:
            stage.rename(directory)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, default=ROOT / 'results/agent-free')
    parser.add_argument('--out', type=Path, default=ROOT / 'manifests')
    args = parser.parse_args()
    print(json.dumps(generate(args.out, args.results), indent=1))

