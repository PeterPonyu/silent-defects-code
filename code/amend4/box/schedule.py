"""The order of work on a server, as pure functions shared by the dispatcher (box/dispatch.py) and the cost planner
(box/plan_rental.py), so the plan simulates the rule that will run. A job is one model, one variant (or one added-model step) and one
capsule; "sec" is its estimated work in seconds on one A100, used only to order work. "round" is the repeat a job holds: within a model the
lowest round goes first, so that work cut short leaves whole rounds, each with every variant, and not whole variants. Stdlib only."""


def ready(job, verified, done):
    return job['model'] in verified and all(d in done for d in job.get('after', []))


def choose(pending, slot_model, serving, verified, done):
    """The next single-GPU job for a free GPU, or None. Jobs of the model this GPU already serves come first (no reload), largest
    first. Otherwise the GPU takes the model with the most remaining work per GPU that would then serve it. serving: model -> number of
    other GPUs serving it now."""
    cand = [j for j in pending if j.get('gpus', 1) == 1 and ready(j, verified, done)]
    if not cand:
        return None
    same = [j for j in cand if j['model'] == slot_model]
    if not same:
        rem = {}
        for j in cand:
            rem[j['model']] = rem.get(j['model'], 0.0) + j['sec']
        model = max(sorted(rem), key=lambda m: rem[m] / (serving.get(m, 0) + 1))
        same = [j for j in cand if j['model'] == model]
    first = min(j.get('round', 0) for j in same)            # a round holds every variant once; rounds are finished in order
    same = [j for j in same if j.get('round', 0) == first]
    return max(sorted(same, key=lambda j: j['id']), key=lambda j: j['sec'])


def wide_job(pending, verified, done, n_gpus):
    """A job that needs several GPUs, to run once no single-GPU job is left that could still run here."""
    cand = [j for j in pending if 1 < j.get('gpus', 1) <= n_gpus and ready(j, verified, done)]
    if not cand:
        return None
    first = min(j.get('round', 0) for j in cand)
    return max(sorted((j for j in cand if j.get('round', 0) == first), key=lambda j: j['id']), key=lambda j: j['sec'])


def download_order(pending, verified, failed, model_gb, n_gpus):
    """Models still to download, most work per gigabyte first, so GPUs get work early; models that need several GPUs come last."""
    work, wide = {}, set()
    for j in pending:
        m = j['model']
        if m in verified or m in failed or j.get('gpus', 1) > n_gpus:
            continue
        work[m] = work.get(m, 0.0) + j['sec']
        if j.get('gpus', 1) > 1:
            wide.add(m)
    return sorted(work, key=lambda m: (m in wide, -work[m] / model_gb.get(m, 1.0), m))
