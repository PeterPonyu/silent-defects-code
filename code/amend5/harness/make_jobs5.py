"""Build a queue for the existing block dispatcher from amendment 5 manifests."""
import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import tempfile

from draws import ROOT, V3, LARGE

TIMING = V3 / 'amend4/box/throughput.json'
STATES = ('pending', 'running', 'done', 'failed', 'skipped', 'moved')


def jobs(manifests, phase):
    timing = json.loads(TIMING.read_text())
    blocks = defaultdict(list)
    for path in sorted(Path(manifests).glob('manifest-*.jsonl')):
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        if not rows:
            raise ValueError(f'empty manifest {path}')
        cap, model, k, variant = (rows[0][x] for x in ('capsule', 'model', 'repeat', 'variant'))
        if any((r['capsule'], r['model'], r['repeat'], r['variant']) != (cap, model, k, variant) for r in rows):
            raise ValueError(f'mixed block in {path}')
        if (phase == 'H') != (model == LARGE):
            continue
        # H has one model. The run count orders its blocks without assuming a measured throughput.
        sec = len(rows) if model == LARGE else (sum(timing['generated_tokens_per_run'][model][r['arm']] for r in rows)
                                                / timing['generated_tokens_per_second_a100'][model]['value'])
        blocks[cap, model, k].append(dict(variant=variant, manifest=path.name,
            out=f'{cap}-runs-{variant}-{model}-r{k}.jsonl', runs=len(rows), sec=sec))
    for (cap, m, k), parts in sorted(blocks.items()):
        yield dict(id=f'{phase}-{m}-{cap}-r{k}', model=m, capsule=cap, round=k, part=phase, kind='variant',
                   gpus=4 if m == LARGE else 1, concurrency=timing['concurrency'].get(m, 32), parts=parts,
                   runs=sum(p['runs'] for p in parts), sec=round(sum(p['sec'] for p in parts), 1))


def enqueue(queue, blocks):
    for state in STATES:
        (queue / state).mkdir(parents=True, exist_ok=True)
    for block in blocks:
        name = block['id'] + '.json'
        existing = [queue / state / name for state in STATES if (queue / state / name).exists()]
        if existing:
            previous = json.loads(existing[0].read_text())
            if any(previous[key] != block[key] for key in ('id', 'model', 'capsule', 'round', 'parts')):
                raise ValueError(f'{name} already queued with a different manifest')
            continue
        if (queue / ('moving-' + name)).exists():
            continue
        with tempfile.NamedTemporaryFile(dir=queue, mode='w') as staged:
            json.dump(block, staged, sort_keys=True)
            staged.flush()
            os.link(staged.name, queue / 'pending' / name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifests', type=Path, default=ROOT / 'manifests')
    parser.add_argument('--phase', choices=['G', 'H'], required=True)
    parser.add_argument('--queue', type=Path)
    args = parser.parse_args()
    blocks = list(jobs(args.manifests, args.phase))
    if not blocks:
        parser.error('no blocks for this phase')
    if args.queue:
        enqueue(args.queue, blocks)
    print(f"{len(blocks)} blocks, {sum(j['runs'] for j in blocks)} runs for step {args.phase}")

