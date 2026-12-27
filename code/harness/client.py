"""Clients for the library workers: a blocking one (reference solutions, agent-free checks) and an asyncio one (agent runs)."""
import asyncio, json, os, subprocess, itertools

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
ENVS = os.path.join(V3, 's1', 'envs')
WORKER = os.path.join(HERE, 'worker.py')


def python_for(env):
    return os.path.join(ENVS, env, 'bin', 'python')


class Worker:
    """Blocking client; one subprocess per (family, environment, mode)."""

    def __init__(self, family, env, mode='library', timeout=300):
        self.p = subprocess.Popen([python_for(env), '-I', WORKER, '--family', family, '--mode', mode], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.ready = json.loads(self.p.stdout.readline())
        self.ids = itertools.count()
        self.log = []

    def __call__(self, name, args, guard=False):
        rid = next(self.ids)
        self.p.stdin.write(json.dumps({'id': rid, 'name': name, 'args': args, 'guard': guard}) + '\n')
        self.p.stdin.flush()
        reply = json.loads(self.p.stdout.readline())
        self.log.append((name, args, reply))
        return reply

    def strict(self, name, args):
        r = self(name, args)
        if not r.get('ok'):
            raise RuntimeError(r.get('error'))
        return r

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(timeout=10)
        except Exception:
            self.p.kill()


class AsyncWorker:
    """Asyncio client used inside agent runs."""

    @classmethod
    async def start(cls, family, env, mode='library'):
        self = cls()
        self.p = await asyncio.create_subprocess_exec(python_for(env), '-I', WORKER, '--family', family, '--mode', mode,
                                                      stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                                                      stderr=asyncio.subprocess.DEVNULL, limit=2 ** 24)
        self.ready = json.loads(await asyncio.wait_for(self.p.stdout.readline(), 300))
        self.ids = itertools.count()
        self.lock = asyncio.Lock()
        return self

    async def call(self, name, args, guard=False, timeout=300):
        async with self.lock:
            rid = next(self.ids)
            self.p.stdin.write((json.dumps({'id': rid, 'name': name, 'args': args, 'guard': guard}) + '\n').encode())
            await self.p.stdin.drain()
            line = await asyncio.wait_for(self.p.stdout.readline(), timeout)
            return json.loads(line)

    async def close(self):
        try:
            self.p.stdin.close()
            await asyncio.wait_for(self.p.wait(), 10)
        except Exception:
            try:
                self.p.kill()
            except Exception:
                pass
