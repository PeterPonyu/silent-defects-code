"""Run a server's queue of jobs on its GPUs (PROTOCOL-AMEND4.md, section 6). One process per server, standard library only.

  queue/pending/<id>.json   jobs waiting (harness/make_jobs.py writes them; a job file may be added or taken away while this runs,
                            which is how work moves between servers)
  queue/running, done, failed, skipped   where a job file goes

Each GPU is a slot with its own model server on its own port. A free slot takes the next job by box/schedule.py: jobs of the model it
already serves first (lowest round first), otherwise the model with the most work left per GPU serving it. A job that needs several
GPUs runs once no single-GPU job is left that could still run; the other slots stop their servers for it. Models are downloaded and
verified one at a time, most work per gigabyte first, while GPUs work on the models already there.

A job is a block of parts (harness/make_jobs.py): the variants of one model, capsule and repeat, which run side by side against the
slot's model server, each with a share of the model's concurrency in proportion to its runs. A part whose runs ended in an error is
run a second time, and every part resumes from its own output file, so a job that is interrupted or moved loses nothing that was
written. Safeguards:
  - before every job the slot's model server must answer; if it does not, it is started again;
  - a job in which more than a fifth of the runs still end in an error is run once more behind a fresh server, and is then kept with
    a flag (an added model's check is exempt: the check itself judges errors);
  - while a job runs the server is asked every 30 seconds; if it stops answering, the job's processes are stopped, the server is
    started again and the job resumes (three times at most);
  - a GPU on which a model's server fails to start twice leaves that model to the other GPUs, and is taken out of service when
    two different models would not start on it; a model is given up when its server has failed to start on two GPUs (twice, on a
    server with one GPU), and its jobs go to failed;
  - a model whose job lost its server or stood still three times is left to the other GPUs, and is given up on a server with
    one GPU or when a second job of it ends that way;
  - a job that waits for another job which is in no state of this queue goes to failed, as do the jobs waiting for a failed job;
  - an added model that fails the tool-calling check has its runs skipped;
  - a download that adds no bytes for half an hour (longer for a very large model, whose verification alone can take that long) or
    exceeds a time limit set by the model's size is stopped and counts as a failed download (two and the model is given up);
  - a job that writes no record for half an hour is treated like a job whose server died; a model that no GPU still in service
    would start is given up; and when nothing at all moves for 45 minutes (no record, no downloaded byte, no event, no server
    being started) the queue is closed with the remaining jobs left in pending, so that the server goes on to scoring and stops
    instead of billing to its cap.

This script never reads a decision or a score. Its status file (box-out/dispatch-status.json) and event log
(box-out/dispatch-events.jsonl) hold counts of runs and errors, times, machine and model names only. The one reader of decisions
is the main study's tool-calling check (box/gate.py), which counts valid decisions of an added model's development runs.

Usage: python3 box/dispatch.py --main /workspace/v3 --ext /workspace/ext [--queue queue] [--out box-out]
       [--slots "0;1;2;3"] [--port-base 8000] [--serve "bash box/serve_added.sh"] [--wait-for FILE] [--no-download]"""
import argparse, json, os, shlex, socket, subprocess, sys, threading, time, traceback, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import schedule                                            # noqa: E402

LOCK = threading.RLock()
STATES = ('pending', 'running', 'done', 'failed', 'skipped')
ERROR_SHARE = 0.2                                          # above this share of runs with an error a job is run once more
QUIET_EVENTS = {'slot-exception', 'slot-died', 'download-exception', 'queue-stalled', 'late-job', 'server-not-answering'}


def now():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())


def is_dispatcher(pid):
    try:
        return b'dispatch.py' in open(f'/proc/{pid}/cmdline', 'rb').read()
    except OSError:
        return False


class Box:
    def __init__(self, a):
        self.a = a
        self.q = os.path.abspath(a.queue)
        self.out = os.path.abspath(a.out)
        self.work = os.environ.get('WORK', '/workspace')
        self.caps = {'main': os.path.abspath(a.main), 'ext': os.path.abspath(a.ext)}
        self.T = json.load(open(os.path.join(HERE, 'throughput.json')))
        for d in STATES:
            os.makedirs(os.path.join(self.q, d), exist_ok=True)
        os.makedirs(self.out, exist_ok=True)
        os.makedirs(os.path.join(ROOT, 'logs'), exist_ok=True)
        lock = os.path.join(self.q, 'dispatch.pid')
        if os.path.exists(lock):
            try:
                other = int(open(lock).read().strip())
            except ValueError:
                other = 0
            if other and other != os.getpid() and is_dispatcher(other):
                sys.exit(f'another dispatcher (pid {other}) is running on this queue; two would run the same jobs twice')
        open(lock, 'w').write(str(os.getpid()))
        groups = [g.split(',') for g in a.slots.split(';')] if a.slots else [[g] for g in self.gpu_ids()]
        self.slots = [dict(i=i, gpus=g, port=a.port_base + i, model=None, width=0, job=None, idle=True, served=0, fails=[], avoid=set(), retired=False,
                           crashes=0)
                      for i, g in enumerate(groups)]
        self.n_gpus = sum(len(s['gpus']) for s in self.slots)
        self.failed_models, self.start_failures, self.fetching = set(), {}, None
        self.wide_owner = None
        self.stopping = False
        self.progress = time.time()                        # last sign of work: an event, a new record, a downloaded byte
        self.starting = 0                                  # model servers being started now (each start has its own time limit)
        self.abandoned = False
        if os.path.exists(os.path.join(self.q, 'closed')):  # the mark of an earlier dispatcher that had ended
            os.remove(os.path.join(self.q, 'closed'))
        self.job_crashes, self.lost_jobs, self.done_lines = {}, {}, {}
        self.t0 = time.time()
        self.host = socket.gethostname()
        self.gpu_name = self.gpu_model()
        self.main_models = set(json.load(open(os.path.join(self.caps['main'], 'box', 'model-files.json'))))
        # what an interrupted dispatcher left behind: harness processes still writing to this folder, model servers on the slots'
        # ports, and jobs in running/ (they resume from their output files)
        # (matched by the model-settings file that only this dispatcher's harness processes are given: the server script's own
        # checks also write to this folder and must not be touched)
        subprocess.run(['pkill', '-f', '--', f'--models {self.out}/models-'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for s in self.slots:
            subprocess.run(shlex.split(a.serve) + ['stop'], env=self.serve_env(s, s['gpus']), cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for f in os.listdir(os.path.join(self.q, 'running')):
            os.rename(os.path.join(self.q, 'running', f), os.path.join(self.q, 'pending', f))
        self.event('start', host=self.host, gpu=self.gpu_name, slots=[s['gpus'] for s in self.slots], queue=self.count())

    @staticmethod
    def gpu_ids():
        try:
            out = subprocess.run(['nvidia-smi', '--query-gpu=index', '--format=csv,noheader'], capture_output=True, text=True, timeout=60).stdout
            ids = [x.strip() for x in out.splitlines() if x.strip()]
        except Exception:
            ids = []
        return ids or ['0']

    @staticmethod
    def gpu_model():
        try:
            out = subprocess.run(['nvidia-smi', '--query-gpu=name', '--format=csv,noheader'], capture_output=True, text=True, timeout=60).stdout
            return sorted({x.strip() for x in out.splitlines() if x.strip()})
        except Exception:
            return []

    # ---------------------------------------------------------------- queue
    def jobs(self, state):
        out = []
        d = os.path.join(self.q, state)
        for f in sorted(os.listdir(d)):
            if f.endswith('.json'):
                try:
                    out.append(json.load(open(os.path.join(d, f))))
                except Exception:                              # a file being written or taken away by the laptop
                    pass
        return out

    def count(self):
        return {s: len([f for f in os.listdir(os.path.join(self.q, s)) if f.endswith('.json')]) for s in STATES}

    def ids(self, *states):
        return {f[:-5] for s in states for f in os.listdir(os.path.join(self.q, s)) if f.endswith('.json')}

    def move(self, job, src, dst, **extra):
        """Move a job file between states. The rename is the claim: it is atomic, so a job taken away meanwhile (moved to another
        server) is simply not there, and nothing is run twice. The contents are rewritten only after the rename."""
        a, b = (os.path.join(self.q, s, job['id'] + '.json') for s in (src, dst))
        try:
            os.rename(a, b)
        except FileNotFoundError:
            return False
        if extra:
            json.dump(dict(job, **extra), open(b + '.tmp', 'w'))
            os.replace(b + '.tmp', b)
        return True

    def verified(self):
        d = os.path.join(self.work, 'models')
        return {m for m in (os.listdir(d) if os.path.isdir(d) else []) if os.path.exists(os.path.join(d, m, '.verified'))} | \
            ({'mock'} if self.a.no_download else set())

    def can_still_run(self, job):
        return job['model'] not in self.failed_models and job.get('gpus', 1) <= self.n_gpus

    def event(self, what, **kw):
        if what not in QUIET_EVENTS:                          # a fault that repeats must not look like work
            self.progress = time.time()
        with LOCK:
            open(os.path.join(self.out, 'dispatch-events.jsonl'), 'a').write(json.dumps(dict(t=now(), event=what, **kw)) + '\n')
        print(now(), what, json.dumps(kw), flush=True)

    def orphans(self):
        """Jobs that wait for a job which is in no state of this queue can never start here. Called with the lock held."""
        # a job that the laptop is moving away (queue/moving-<id>.json) still counts: the jobs that wait for it are moved with it
        known = self.ids(*STATES) | {f[7:-5] for f in os.listdir(self.q) if f.startswith('moving-') and f.endswith('.json')}
        for j in self.jobs('pending'):
            missing = [d for d in j.get('after', []) if d not in known]
            if missing and self.move(j, 'pending', 'failed', reason=f'waits for {", ".join(missing)}, which this queue does not hold'):
                self.event('job-orphaned', id=j['id'], missing=missing)

    def unservable(self):
        """Work that nothing here can still serve would keep the queue open until the cost cap: a model that every GPU still in
        service leaves to the others is given up, and a job that needs more GPUs than are still in service fails. Called with the
        lock held."""
        live = [s for s in self.slots if not s['retired']]
        if not live:
            return
        gpus = sum(len(s['gpus']) for s in live)
        for j in self.jobs('pending'):
            if j['model'] in self.failed_models:
                continue
            if j.get('gpus', 1) == 1 and all(j['model'] in s['avoid'] for s in live):
                self.give_up(j['model'], 'no GPU still in service would start its server')
            elif j.get('gpus', 1) > gpus and self.move(j, 'pending', 'failed', reason=f'needs {j["gpus"]} GPUs and {gpus} are still in service'):
                self.event('job-too-wide', id=j['id'], gpus_in_service=gpus)
                self.skip_dependents(j, f'{j["id"]} failed')

    # ---------------------------------------------------------------- downloads
    def downloader(self):
        tries = {}
        while not self.stopping:
            m, t, rc = None, time.time(), 1
            try:
                with LOCK:
                    order = schedule.download_order(self.jobs('pending') + self.jobs('running'), self.verified(), self.failed_models,
                                                    self.T['model_gb'], self.n_gpus)
                if not order:
                    time.sleep(15)
                    continue
                m = order[0]
                script = os.path.join(self.caps['main'], 'box', 'fetch_models.py') if m in self.main_models else os.path.join(HERE, 'fetch_models.py')
                self.fetching = m
                self.event('download-start', model=m)
                gb = self.T['model_gb'].get(m, 50)
                limit = 3600 + gb * 8000.0 / self.a.min_mbps  # the whole download and its verification
                # no new byte for this long; verifying adds none, so a large model gets longer (its checksums at 0.05 GB/s, a slow
                # disk, for the default limit: 98 minutes for 294 GB)
                quiet = max(self.a.stall * 60, gb / 0.05 * self.a.stall / 30)
                cmd = shlex.split(self.a.fetch) if self.a.fetch else [os.path.join(self.work, 'tools', 'bin', 'python'), script]
                with open(os.path.join(ROOT, 'logs', 'fetch_models.log'), 'a') as log:
                    proc = subprocess.Popen(cmd + [m], stdout=log, stderr=subprocess.STDOUT)
                    size, grew, why = -1, time.time(), None
                    while proc.poll() is None:
                        time.sleep(min(self.a.check_every, 30))
                        n = self.model_bytes(m)
                        if n != size:
                            size, grew = n, time.time()
                            self.progress = time.time()
                        if time.time() - grew > quiet:
                            why = f'no new bytes for {quiet / 60:.0f} minutes'
                        elif time.time() - t > limit:
                            why = f'longer than the limit of {limit / 3600:.1f} h for {gb:.0f} GB'
                        if why:
                            proc.terminate()
                            try:
                                proc.wait(timeout=30)
                            except subprocess.TimeoutExpired:
                                proc.kill()
                            self.event('download-stopped', model=m, reason=why, bytes=size)
                            break
                    rc = proc.wait()
                    if why:
                        rc = rc or 1
            except Exception as e:                            # e.g. the tools environment is missing: counted as a failed download
                self.event('download-exception', model=m, error=f'{type(e).__name__}: {e}'[:300])
                time.sleep(20)
            self.fetching = None
            if m is None:
                continue
            self.event('download-end', model=m, rc=rc, seconds=round(time.time() - t))
            if rc != 0:
                tries[m] = tries.get(m, 0) + 1
                if tries[m] >= 2:
                    self.give_up(m, 'download failed twice')

    def model_bytes(self, model):
        n = 0
        for d, _, files in os.walk(os.path.join(self.work, 'models', model)):
            for f in files:
                try:
                    n += os.path.getsize(os.path.join(d, f))
                except OSError:
                    pass
        return n

    def give_up(self, model, why):
        with LOCK:
            self.failed_models.add(model)
            for j in self.jobs('pending'):
                if j['model'] == model:
                    self.move(j, 'pending', 'failed', reason=why)
            for s in self.slots:                              # a GPU that failed only on models now given up goes back into service
                s['avoid'] -= self.failed_models
                if s['retired'] and not s.get('dead') and len(s['avoid']) < 2:
                    s['retired'] = False
        self.event('model-given-up', model=model, reason=why)

    def skip_dependents(self, job, why):
        for j in self.jobs('pending'):
            if job['id'] in j.get('after', []):
                self.move(j, 'pending', 'skipped', reason=why)

    def fail(self, job, why, **info):
        """A running job that will not be tried again; the jobs that wait for it are skipped. Called with the lock held."""
        self.move(job, 'running', 'failed', reason=why, **info)
        self.skip_dependents(job, f'{job["id"]} failed')

    # ---------------------------------------------------------------- servers
    def models_file(self, cap, port):
        """The capsule's model settings plus the added models', with this slot's port."""
        p = os.path.join(self.out, f'models-{cap}-{port}.json')
        if not os.path.exists(p):
            cfg = json.load(open(os.path.join(self.caps[cap], 'harness', 'models.json')))
            cfg.update(json.load(open(os.path.join(ROOT, 'harness', 'models-added.json'))))
            for m, c in cfg.items():
                if m != 'mock' or self.a.no_download:
                    c['base_url'] = f'http://127.0.0.1:{port}/v1'
            json.dump(cfg, open(p, 'w'), indent=1)
        return p

    def serve_env(self, slot, gpus):
        return dict(os.environ, PORT=str(slot['port']), CUDA_VISIBLE_DEVICES=','.join(gpus), TP=str(len(gpus)), WORK=self.work)

    def answers(self, slot):
        try:
            urllib.request.urlopen(f'http://127.0.0.1:{slot["port"]}/v1/models', timeout=20).read()
            return True
        except Exception:
            return False

    def stop_server(self, slot):
        if slot['model'] is None:
            return
        self.save_metrics(slot)
        subprocess.run(shlex.split(self.a.serve) + ['stop'], env=self.serve_env(slot, slot['gpus']), cwd=ROOT,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.event('server-stop', slot=slot['i'], model=slot['model'])
        slot['model'], slot['width'] = None, 0

    def save_metrics(self, slot):
        try:
            body = urllib.request.urlopen(f'http://127.0.0.1:{slot["port"]}/metrics', timeout=20).read()
            slot['served'] += 1
            open(os.path.join(self.out, f'vllm-metrics-{slot["model"]}-gpu{slot["i"]}-{slot["served"]}.txt'), 'wb').write(body)
        except Exception:
            pass

    def start_server(self, slot, model, gpus):
        self.stop_server(slot)
        t = time.time()
        log = os.path.join(ROOT, 'logs', f'serve-{model}-gpu{slot["i"]}.log')
        # the serve script gives up after START_TRIES x 10 s: 20 minutes for a model on one GPU, 40 for one on several
        env = dict(self.serve_env(slot, gpus), START_TRIES='120' if len(gpus) == 1 else '240')
        with LOCK:
            self.starting += 1
        try:
            with open(log, 'a') as f:
                rc = subprocess.run(shlex.split(self.a.serve) + [model], env=env, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT,
                                    timeout=3000 if len(gpus) == 1 else 7200).returncode
        except subprocess.TimeoutExpired:                      # the serve script's own limit did not hold
            rc = 124
        finally:
            with LOCK:
                self.starting -= 1
        self.event('server-start', slot=slot['i'], model=model, gpus=gpus, rc=rc, seconds=round(time.time() - t))
        if rc == 0:
            slot['model'], slot['width'] = model, len(gpus)
            return True
        subprocess.run(shlex.split(self.a.serve) + ['stop'], env=self.serve_env(slot, gpus), cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with LOCK:
            slot['fails'].append(model)
            on = self.start_failures.setdefault(model, [])
            on.append(slot['i'])
            several = len(self.slots) > 1 and len(gpus) == 1
            # a model is given up when it failed on two GPUs (or twice where it has no other GPU to try)
            lost = len(on) >= 2 and (len(set(on)) >= 2 or not several)
            if several and slot['fails'].count(model) >= 2:
                slot['avoid'].add(model)                      # this GPU leaves the model to the others
                if len(slot['avoid'] - self.failed_models - ({model} if lost else set())) >= 2:
                    slot['retired'] = True                    # two different models would not start here: the GPU is at fault
                    self.event('gpu-out-of-service', slot=slot['i'], gpus=slot['gpus'], failed_on=sorted(slot['avoid']))
        if lost:
            self.give_up(model, 'the model server failed to start on two GPUs' if several else 'the model server failed to start twice')
        return False

    # ---------------------------------------------------------------- jobs
    def command(self, job, part, slot, conc):
        cap = self.caps[job['capsule']]
        py = os.path.join(cap, 's1', 'envs', 'HARNESS', 'bin', 'python') if not self.a.python else self.a.python
        common = ['--model', job['model'], '--models', self.models_file(job['capsule'], slot['port']), '--out', os.path.join(self.out, part['out']),
                  '--concurrency', str(conc)]
        if job['kind'] == 'variant':
            return [py, os.path.join(ROOT, 'harness', 'run_variant.py'), '--capsule', cap, '--variant', part['variant'], '--'] + common + \
                ['--manifest', os.path.join(ROOT, part['manifest'])], ROOT
        if job['kind'] == 'check':
            return [py, 'harness/agent.py', '--dev', '--manifest', os.path.join(self.out, 'manifest-dev.jsonl')] + common, cap
        return [py, 'harness/agent.py', '--manifest', os.path.join(ROOT, part['manifest'])] + common, cap

    def latest(self, part):
        """The latest record of every run of a part, as raw lines keyed by run key, with whether it ended in an error. Reads the run
        key and the error field only."""
        rec = {}
        p = os.path.join(self.out, part['out'])
        if os.path.exists(p):
            for line in open(p):
                try:
                    r = json.loads(line)
                    rec[r['run_key']] = (line, bool(r.get('error')))
                except Exception:
                    pass
        return rec

    def lines(self, job):
        """Records in a job's output files, counted without reading them (a redone run adds a record)."""
        n = 0
        for part in job['parts']:
            p = os.path.join(self.out, part['out'])
            if os.path.exists(p):
                with open(p, 'rb') as f:
                    for chunk in iter(lambda: f.read(1 << 22), b''):
                        n += chunk.count(b'\n')
        return n

    def trim(self, part):
        """A process stopped in mid-write leaves half a record at the end of its file; cut it off, so that the harness and the
        scorers read whole records only. The run it belonged to has no record then and is done again."""
        p = os.path.join(self.out, part['out'])
        if not os.path.exists(p) or os.path.getsize(p) == 0:
            return
        with open(p, 'rb+') as f:
            data = f.read()
            if not data.endswith(b'\n'):
                f.truncate(data.rfind(b'\n') + 1)
                self.event('half-record-removed', file=part['out'])

    def run(self, job, slot):
        parts, total = job['parts'], sum(p['runs'] for p in job['parts'])
        for part in parts:
            self.trim(part)
        full = job.get('concurrency', 32)
        conc = {p['out']: full if len(parts) == 1 else max(2, round(full * p['runs'] / total)) for p in parts}
        t = time.time()
        self.event('job-start', id=job['id'], slot=slot['i'], model=job['model'], runs=job['runs'], parts=len(parts))
        rc, todo, rec = 0, parts, {}
        for _ in (1, 2):                                      # the second pass redoes only the parts that still have runs in error
            procs = []
            for part in todo:
                cmd, cwd = self.command(job, part, slot, conc[part['out']])
                log = open(os.path.join(ROOT, 'logs', f'job-{job["id"]}-{part.get("variant") or "runs"}.log'), 'a')
                procs.append((subprocess.Popen(cmd, cwd=cwd, stdout=log, stderr=subprocess.STDOUT), log))
            misses, checked, seen, fresh, hung = 0, time.time(), self.lines(job), time.time(), False
            while any(pr.poll() is None for pr, _ in procs):
                time.sleep(min(self.a.poll, 5))
                if time.time() - checked >= self.a.check_every:   # a server that dies in mid-job would turn every later run into an error
                    checked = time.time()
                    misses = 0 if self.answers(slot) else misses + 1
                    n = self.lines(job)
                    if n != seen:
                        seen, fresh = n, time.time()
                        self.progress = time.time()
                    hung = time.time() - fresh > self.a.stall * 60    # the server answers but no run ends
                    if misses >= 2 or hung:
                        misses = max(misses, 2)
                        for pr, _ in procs:
                            pr.terminate()
                        break
            for pr, log in procs:
                try:
                    code = pr.wait(timeout=60 if misses >= 2 else None)
                except subprocess.TimeoutExpired:
                    pr.kill()
                    code = pr.wait()
                rc = max(rc, abs(code)) if misses < 2 else rc
                log.close()
            if misses >= 2:
                # the runs written stay; those that ended in an error are redone when the job is taken again behind a fresh server
                n = job.get('server_restarts', 0) + 1
                self.event('job-stalled' if hung else 'server-died-in-job', id=job['id'], slot=slot['i'], model=job['model'], restarts=n)
                with LOCK:
                    if n >= 3:
                        self.fail(job, 'the model server died or the job stood still three times')
                        # the model's other jobs would each cost the same three waits: this GPU leaves the model to the others,
                        # and the model is given up where there is no other GPU or when a second job ends this way
                        self.lost_jobs[job['model']] = self.lost_jobs.get(job['model'], 0) + 1
                        if len(self.slots) > 1 and job.get('gpus', 1) == 1 and self.lost_jobs[job['model']] < 2:
                            slot['avoid'].add(job['model'])
                        else:
                            self.give_up(job['model'], 'its jobs lose the server or stand still')
                    else:
                        self.move(job, 'running', 'pending', server_restarts=n)
                self.stop_server(slot)
                return
            rec = {part['out']: self.latest(part) for part in parts}
            todo = [part for part in parts if len(rec[part['out']]) < part['runs'] or any(e for _, e in rec[part['out']].values())]
            if rc != 0 or not todo:
                break
        written = sum(len(r) for r in rec.values())
        errors = sum(e for r in rec.values() for _, e in r.values())
        passed = None
        if rc == 0 and job['kind'] == 'check':
            # the check is judged on each run's latest record, so an error that the second pass repaired is not counted twice
            final = os.path.join(self.out, parts[0]['out'][:-6] + '-latest.jsonl')
            open(final, 'w').writelines(line for line, _ in rec[parts[0]['out']].values())
            with open(os.path.join(self.out, f'gate-{job["model"]}.txt'), 'w') as g:
                passed = subprocess.run([sys.executable, os.path.join(self.caps['main'], 'box', 'gate.py'), final],
                                        stdout=g, stderr=subprocess.STDOUT).returncode == 0
        info = dict(started=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(t)), ended=now(), seconds=round(time.time() - t), slot=slot['i'],
                    gpus=slot['gpus'] if job.get('gpus', 1) == 1 else [g for s in self.slots for g in s['gpus']][:job['gpus']], rc=rc,
                    host=self.host, gpu=self.gpu_name, runs_written=written, runs_with_error=errors, attempts=job.get('attempts', 0) + 1)
        many_errors = rc == 0 and job['kind'] != 'check' and written > 0 and errors > ERROR_SHARE * written
        again = (rc != 0 or many_errors) and info['attempts'] < 2
        with LOCK:
            if again:
                self.move(job, 'running', 'pending', attempts=info['attempts'])
            elif rc != 0:
                self.fail(job, 'the harness stopped with an error twice', **info)
            else:
                self.move(job, 'running', 'done', check_passed=passed, many_errors=many_errors or None, **info)
                if passed is False:
                    self.skip_dependents(job, 'the model failed the tool-calling check')
        self.event('job-end', id=job['id'], check_passed=passed, again=again, many_errors=many_errors, **info)
        if again:
            self.stop_server(slot)                            # the next attempt starts behind a fresh server

    # ---------------------------------------------------------------- scheduling
    def finished(self):
        with LOCK:
            if self.jobs('running'):
                return False
            return self.abandoned or all(s['retired'] for s in self.slots) or not any(self.can_still_run(j) for j in self.jobs('pending'))

    def take(self, slot):
        """(job, gpus) for this slot now, (None, 'release') when it must give its several-GPU server back, or (None, None).
        Called with the lock held."""
        if self.abandoned:
            return None, ('release' if self.wide_owner == slot['i'] else None)
        if self.wide_owner is not None and self.wide_owner != slot['i']:
            return None, None
        self.orphans()
        self.unservable()
        pending = [j for j in self.jobs('pending') if self.can_still_run(j)]
        verified, done = self.verified(), self.ids('done')
        if self.wide_owner is None:
            if slot['retired']:
                return None, None
            serving = {}
            for s in self.slots:
                if s is not slot and s['model']:
                    serving[s['model']] = serving.get(s['model'], 0) + 1
            job = schedule.choose([j for j in pending if j['model'] not in slot['avoid']], slot['model'], serving, verified, done)
            if job:
                return job, slot['gpus']
            if any(j.get('gpus', 1) == 1 for j in pending) or any(j.get('gpus', 1) == 1 for j in self.jobs('running')):
                return None, None                             # single-GPU work is still coming (download or check under way)
        job = schedule.wide_job(pending, verified, done, self.n_gpus)
        if not job:
            # the owner keeps the GPUs until its several-GPU server is stopped (slot_loop does that, then gives them back)
            return None, ('release' if self.wide_owner == slot['i'] else None)
        self.wide_owner = slot['i']
        if not all(s['idle'] and s['model'] is None for s in self.slots if s is not slot):
            return None, None                                 # wait until the other GPUs are free
        return job, [g for s in self.slots for g in s['gpus']][:job['gpus']]

    def slot_loop(self, slot):
        while self.a.wait_for and not os.path.exists(self.a.wait_for):   # downloads run meanwhile; no model is served before the checks pass
            if self.abandoned:
                return
            time.sleep(self.a.poll)
        while True:
            job = None
            try:
                with LOCK:
                    job, gpus = self.take(slot)
                    if job and not self.move(job, 'pending', 'running'):
                        job = None
                    slot['job'] = job and job['id']
                    yield_gpu = job is None and self.wide_owner is not None and self.wide_owner != slot['i']
                    slot['idle'] = job is None and (not yield_gpu or slot['model'] is None)
                if job is None:
                    if yield_gpu or gpus == 'release' or slot['retired'] or self.finished():
                        self.stop_server(slot)
                        with LOCK:
                            slot['idle'] = True
                            if gpus == 'release':
                                self.wide_owner = None
                    if self.finished():
                        return
                    time.sleep(self.a.poll)
                    continue
                up = slot['model'] == job['model'] and slot['width'] == len(gpus) and self.answers(slot)
                if not up:
                    if slot['model'] == job['model'] and slot['width'] == len(gpus):
                        self.event('server-not-answering', slot=slot['i'], model=job['model'])
                    if not self.start_server(slot, job['model'], gpus):
                        with LOCK:
                            if job['model'] in self.failed_models:
                                self.fail(job, 'the model server could not be started')
                            else:
                                self.move(job, 'running', 'pending')
                        time.sleep(self.a.poll)
                        continue
                self.run(job, slot)
            except Exception as e:                            # never let a slot die with a job in running/ and the queue waiting for it
                slot['crashes'] += 1
                self.event('slot-exception', slot=slot['i'], job=job and job['id'], error=f'{type(e).__name__}: {e}'[:300],
                           trace=traceback.format_exc()[-800:])
                with LOCK:
                    if job:
                        n = self.job_crashes[job['id']] = self.job_crashes.get(job['id'], 0) + 1
                        if n >= 3:
                            self.fail(job, 'the dispatcher failed on this job three times')
                        else:
                            self.move(job, 'running', 'pending')
                    elif slot['crashes'] >= 20 and len(self.slots) > 1:
                        slot['retired'] = slot['dead'] = True  # it fails without a job in hand: leave the work to the other GPUs
                    slot['job'], slot['idle'] = None, True
                if self.abandoned:                            # the queue was closed after a standstill: a slot that only fails ends here
                    return
                time.sleep(max(self.a.poll, 5))

    def slot_thread(self, slot):
        """A slot's loop, and what must hold if the loop itself dies (an error inside its own error handling, a full disk): the job
        it held goes back to waiting and the GPU is out of service, so the other GPUs and the end of the queue do not wait for it."""
        try:
            self.slot_loop(slot)
        except BaseException as e:
            try:
                with LOCK:
                    slot['retired'] = slot['dead'] = True
                    jid, slot['job'], slot['idle'] = slot['job'], None, True
                    if jid and os.path.exists(os.path.join(self.q, 'running', jid + '.json')):
                        os.rename(os.path.join(self.q, 'running', jid + '.json'), os.path.join(self.q, 'pending', jid + '.json'))
                    if self.wide_owner == slot['i']:
                        self.wide_owner = None
                self.event('slot-died', slot=slot['i'], job=jid, error=f'{type(e).__name__}: {e}'[:300])
            except BaseException:
                pass

    def run_queue(self, between=None):
        """Run the slots until the queue is finished, then mark it closed. The mark (queue/closed) tells the laptop that no job put
        into pending from now on would run (box/fleet.py takes such a job back); a job that arrived between the last look of the
        slots and the mark is seen here, and the slots start again for it. between: called after the slots have ended (tests)."""
        closed = os.path.join(self.q, 'closed')
        while True:
            threads = [threading.Thread(target=self.slot_thread, args=(s,), name=f'slot{s["i"]}') for s in self.slots]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            if between:
                between()
            open(closed, 'w').write(now())
            if self.finished():
                return
            os.remove(closed)
            self.event('late-job', queue=self.count())

    def status(self):
        while True:
            try:
                with LOCK:
                    js = {s: self.jobs(s) for s in STATES}
                    for j in js['done']:                      # a finished job's files no longer change: count them once
                        if j['id'] not in self.done_lines:
                            self.done_lines[j['id']] = self.lines(j)
                    written = sum(self.lines(j) for j in js['running']) + sum(self.done_lines[j['id']] for j in js['done'])
                    # a server being started, a download under way (its checksums add no bytes) and the checks before the queue
                    # have their own time limits (the serve script's, the downloader's and the server script's): they count as work
                    waiting = bool(self.a.wait_for) and not os.path.exists(self.a.wait_for)
                    if written != getattr(self, 'written', None) or self.starting or self.fetching or waiting:
                        self.written, self.progress = written, time.time()
                    quiet = (time.time() - self.progress) / 60
                    if quiet > 1.5 * self.a.stall and not self.abandoned and not self.stopping and not self.finished():
                        self.abandoned = True                 # nothing moves: close the queue, leave the rest in pending
                        self.event('queue-stalled', minutes_without_progress=round(quiet, 1), queue=self.count())
                    st = dict(t=now(), epoch=round(time.time()), last_progress_epoch=round(self.progress),
                              minutes_without_progress=round((time.time() - self.progress) / 60, 1), stalled=self.abandoned,
                              host=self.host, gpu=self.gpu_name, hours=round((time.time() - self.t0) / 3600, 3),
                              queue={s: len(v) for s, v in js.items()}, sec_done=round(sum(j['sec'] for j in js['done']), 1),
                              sec_left=round(sum(j['sec'] for j in js['pending'] + js['running'] if self.can_still_run(j)), 1),
                              runs_planned=sum(j['runs'] for v in js.values() for j in v),
                              records_written=written,
                              runs_with_error_in_finished_jobs=sum(j.get('runs_with_error', 0) for j in js['done']),
                              slots=[dict(gpus=s['gpus'], model=s['model'], job=s['job'], out_of_service=s['retired']) for s in self.slots],
                              downloading=self.fetching, models_ready=sorted(self.verified()), models_given_up=sorted(self.failed_models),
                              jobs={s: [j['id'] for j in v] for s, v in js.items()}, finished=self.finished())
                json.dump(st, open(os.path.join(self.out, 'dispatch-status.json.tmp'), 'w'), indent=1)
                os.replace(os.path.join(self.out, 'dispatch-status.json.tmp'), os.path.join(self.out, 'dispatch-status.json'))
            except Exception:
                pass
            if self.stopping:                                 # written once more after the last job, then the thread ends
                return
            for _ in range(int(max(2, self.a.poll * 3))):
                if self.stopping:
                    break
                time.sleep(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--main', required=True)
    ap.add_argument('--ext', required=True)
    ap.add_argument('--queue', default=os.path.join(ROOT, 'queue'))
    ap.add_argument('--out', default=os.path.join(ROOT, 'box-out'))
    ap.add_argument('--slots', default='', help='GPU ids per slot, slots separated by ";" (default: one slot per GPU)')
    ap.add_argument('--port-base', type=int, default=8000)
    ap.add_argument('--serve', default='bash ' + os.path.join(HERE, 'serve_added.sh'))
    ap.add_argument('--python', default='', help='interpreter for the harness (default: each capsule\'s own environment)')
    ap.add_argument('--no-download', action='store_true', help='dry run: models are taken as present')
    ap.add_argument('--wait-for', default='', help='serve no model until this file exists (downloads start at once)')
    ap.add_argument('--poll', type=float, default=10)
    ap.add_argument('--stall', type=float, default=30, help='minutes without a new record (a job) or a new byte (a download) before it is stopped; '
                    'one and a half times this without any progress at all closes the queue')
    ap.add_argument('--check-every', type=float, default=30, help='seconds between checks of a running job and of a download')
    ap.add_argument('--min-mbps', type=float, default=150, help='a download slower than this on average is stopped at its time limit')
    ap.add_argument('--fetch', default='', help='download command, the model name is appended (default: the capsules\' fetch_models.py)')
    a = ap.parse_args()
    box = Box(a)
    if not a.no_download:
        threading.Thread(target=box.downloader, name='download', daemon=True).start()
    st = threading.Thread(target=box.status, name='status', daemon=True)
    st.start()
    box.run_queue()
    for s in box.slots:
        box.stop_server(s)
    left = box.count()
    box.event('end', queue=left, hours=round((time.time() - box.t0) / 3600, 3))
    box.stopping = True
    st.join(timeout=60)
    os.remove(os.path.join(box.q, 'dispatch.pid'))
    sys.exit(0 if left['failed'] == 0 and left['pending'] == 0 else 3)


if __name__ == '__main__':
    main()
