"""The jobs of the polarity experiment for amendment 4's block dispatcher (amend4/box/dispatch.py, through box/dispatch.py here).

A job is a block: one model, one capsule and one repeat ("round"), with both wordings as parts (rounds 3 to 5 hold arm A only; the
dispatcher finishes a model's lower rounds first, so work cut short keeps whole rounds with both arms). The parts of a block run side by side
against one model server, each with half of the model's concurrency, so both wordings of a block meet the same server, GPU and time.
"sec" is the block's estimated work in seconds on one A100 (amend4/box/throughput.json); it orders work and prices the rental and is
never an outcome. Usage: python make_jobs.py [--queue DIR]   (writes DIR/pending/<id>.json; without --queue prints a summary only)"""
import argparse, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
POL = os.path.dirname(HERE)
V3 = os.path.dirname(POL)
T = json.load(open(os.path.join(V3, 'amend4', 'box', 'throughput.json')))
MODELS = ('gpt-oss-120b', 'qwen3.6-35b-a3b', 'gemma-4-26b-a4b')
VARIANTS = ('rerun', 'inverted')
ROUNDS = (0, 1, 2, 3, 4, 5)                               # rounds 3 to 5 hold arm A only
STATES = ('pending', 'running', 'done', 'failed', 'skipped', 'moved')


def sec(model, arms):
    tok = T['generated_tokens_per_run'][model]
    return sum(tok[a] for a in arms) / T['generated_tokens_per_second_a100'][model]['value']


def jobs(parts=('P',)):
    """Every block of the experiment. parts is accepted for amendment 4's planner (box/plan_rental.py), which passes its --parts."""
    assert list(parts) == ['P'], 'the polarity experiment has one part, P'
    out = []
    for m in MODELS:
        for cap in ('main', 'ext'):
            for k in ROUNDS:
                ps, total = [], 0.0
                for v in VARIANTS:
                    man = f'manifest-{cap}-{v}-r{k}.jsonl'
                    arms = [json.loads(line)['arm'] for line in open(os.path.join(POL, 'manifests', man))]
                    ps.append(dict(variant=v, manifest=man, out=f'{cap}-runs-{v}-{m}-r{k}.jsonl', runs=len(arms)))
                    total += sec(m, arms)
                out.append(dict(id=f'P-{m}-{cap}-r{k}', model=m, gpus=1, concurrency=T['concurrency'][m], part='P', kind='variant',
                                capsule=cap, round=k, parts=ps, runs=sum(p['runs'] for p in ps), sec=round(total, 1)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--queue', default=None)
    a = ap.parse_args()
    js = jobs()
    if a.queue:
        for d in STATES:
            os.makedirs(os.path.join(a.queue, d), exist_ok=True)
        known = {f for d in STATES for f in os.listdir(os.path.join(a.queue, d))}
        known |= {f[7:] for f in os.listdir(a.queue) if f.startswith('moving-')}
        for j in js:
            if j['id'] + '.json' not in known:                # never re-queues a job the queue holds in any state or has handed on
                json.dump(j, open(os.path.join(a.queue, 'pending', j['id'] + '.json'), 'w'))
    for m in MODELS:
        mj = [j for j in js if j['model'] == m]
        print(f'{m:18} {len(mj):3d} jobs {sum(j["runs"] for j in mj):5d} runs  about {sum(j["sec"] for j in mj) / 60:5.0f} min on one A100')
    print(f'{len(js)} jobs, {sum(j["runs"] for j in js)} runs, about {sum(j["sec"] for j in js) / 3600:.1f} h of work on one A100')


if __name__ == '__main__':
    main()
