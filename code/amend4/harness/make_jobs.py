"""The jobs of this experiment for a server's queue. A job is a block: one model, one capsule and one repeat ("round"), with every
variant of that round as a part. The parts of a block run side by side against one model server, so all conditions of a block meet
the same server, GPU and time, and work cut short leaves whole blocks. A block can run on any GPU of any server that holds the
capsules, and each part resumes from its own output file. Part B: the six variants with the three main models. Parts C and D:
for each added model the tool-calling check on the development runs, then arms A and D (harmless tasks with the defective release
left out), block by block, which run only if the check passes.
"sec" is the job's estimated work in seconds on one A100 (box/throughput.json); it orders work and is not an outcome.
Usage: python make_jobs.py --parts "B C" [--queue DIR]   (writes DIR/pending/<id>.json; without --queue prints a summary only)"""
import argparse, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
AMEND4 = os.path.dirname(HERE)
T = json.load(open(os.path.join(AMEND4, 'box', 'throughput.json')))
MAIN_MODELS = ('gpt-oss-120b', 'qwen3.6-35b-a3b', 'gemma-4-26b-a4b')
ADDED = {'C': ('qwen3.6-27b', 'gemma-4-31b'), 'D': ('beam-1.0',)}
VARIANTS = ('rerun', 'shared', 'swap', 'gate', 'gateshared', 'gateswap')
ROUNDS = (0, 1, 2)
DEV_RUNS = 48


def sec(model, arms):
    """Estimated A100 seconds for runs with these arms."""
    tok = T['generated_tokens_per_run'][model]
    return sum(tok[a] for a in arms) / T['generated_tokens_per_second_a100'][model]['value']


def jobs(parts):
    out = []
    base = lambda m: dict(model=m, gpus=T['gpus'].get(m, 1), concurrency=T['concurrency'][m])
    if 'B' in parts:
        for m in MAIN_MODELS:
            for cap in ('main', 'ext'):
                for k in ROUNDS:
                    ps, total = [], 0.0
                    for v in VARIANTS:
                        man = f'manifest-{cap}-{v}-r{k}.jsonl'
                        arms = [json.loads(line)['arm'] for line in open(os.path.join(AMEND4, man))]
                        if arms:
                            ps.append(dict(variant=v, manifest=man, out=f'{cap}-runs-{v}-{m}-r{k}.jsonl', runs=len(arms)))
                            total += sec(m, arms)
                    out.append(dict(base(m), id=f'B-{m}-{cap}-r{k}', part='B', kind='variant', capsule=cap, round=k, parts=ps,
                                    runs=sum(p['runs'] for p in ps), sec=round(total, 1)))
    for part, models in ADDED.items():
        if part not in parts:
            continue
        for m in models:
            check = f'{part}-{m}-check'
            out.append(dict(base(m), id=check, part=part, kind='check', capsule='main', round=0, runs=DEV_RUNS,
                            parts=[dict(out=f'gate-runs-{m}.jsonl', runs=DEV_RUNS)], sec=round(sec(m, ['A', 'D'] * (DEV_RUNS // 2)), 1)))
            for cap in ('main', 'ext'):
                for k in ROUNDS:
                    man = f'manifest-{cap}-AD-r{k}.jsonl'
                    arms = [json.loads(line)['arm'] for line in open(os.path.join(AMEND4, man))]
                    out.append(dict(base(m), id=f'{part}-{m}-added-{cap}-r{k}', part=part, kind='added', capsule=cap, round=k, runs=len(arms),
                                    parts=[dict(manifest=man, out=f'{cap}-runs-added-{m}-r{k}.jsonl', runs=len(arms))],
                                    sec=round(sec(m, arms), 1), after=[check]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--parts', required=True)
    ap.add_argument('--queue', default=None)
    a = ap.parse_args()
    js = jobs(a.parts.split())
    if a.queue:
        states = ('pending', 'running', 'done', 'failed', 'skipped', 'moved')     # moved: handed to another server by box/fleet.py
        for d in states:
            os.makedirs(os.path.join(a.queue, d), exist_ok=True)
        known = {f for d in states for f in os.listdir(os.path.join(a.queue, d))}
        known |= {f[7:] for f in os.listdir(a.queue) if f.startswith('moving-')}
        for j in js:
            if j['id'] + '.json' not in known:               # never re-queues a job the queue holds in any state or has handed on
                json.dump(j, open(os.path.join(a.queue, 'pending', j['id'] + '.json'), 'w'))
    by = {}
    for j in js:
        b = by.setdefault((j['part'], j['model']), [0, 0, 0.0])
        b[0] += 1
        b[1] += j['runs']
        b[2] += j['sec']
    for (part, m), (n, runs, s) in by.items():
        print(f'part {part}  {m:18} {n:3d} jobs {runs:5d} runs  about {s / 60:5.0f} min on one A100')
    print(f'{len(js)} jobs, {sum(j["runs"] for j in js)} runs, about {sum(j["sec"] for j in js) / 3600:.1f} h of work on one A100 (single-GPU jobs only: '
          f'{sum(j["sec"] for j in js if j["gpus"] == 1) / 3600:.1f} h)')


if __name__ == '__main__':
    main()
