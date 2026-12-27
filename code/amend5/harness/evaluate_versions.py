"""Agent-free evaluation of second versions (PROTOCOL-AMEND5.md section 3, step F). Standard library only; any CPython >= 3.9.

Commands
  seeded-cache   Re-create the seeded requests of s5/agent_free.py and ext/s5/agent_free.py exactly as their main() draws them
                 (families in the order of families.load(), seed 20261116 + index, n = 40; F16 has its six fixed requests) and get
                 both releases' replies there with the capsule's own Worker in the two release environments, as their evaluate()
                 does (guard on, which never changes a value). Writes results/seeded-release-replies.json with a check against the
                 earlier agent-free files. The cache is an input, not an outcome of the amendment.
  one FILE       Evaluate one version: a written module, a .nocode marker or a library adapter.
  all            Evaluate every version under versions/ (<fid>/<writer>/s<seed>.py or .nocode, id <fid>-<writer>-s<seed>) and
                 adapters/ (<fid>/<library>.py, id <fid>-lib-<library>): one JSON per version in results/agent-free/<id>.json.
                 Resumable (a version whose output was made from the same version file, inputs, limits and python is skipped);
                 parallel over versions (process pool); each output is deterministic (sorted keys, no times or temporary paths).
  summarize      Shares of the four states, usability, coincident failure: results/agent-free-summary.json and .txt.

One version
  The version worker (harness/version_worker.py, unchanged) runs in the version's environment: written versions with --llm-python
  (default s1/envs/A5-LLM/bin/python), library adapters with --lib-python or the python that env/lib/assignments.json gives. If the
  ready line says unusable, the reason is recorded. Otherwise every task of the family runs through its reference solution
  (module.TASKS[i]['solve']) with the version as the provider: call(name, args) returns the reply and raises if it is not ok, like
  harness/client.py Worker.strict. Then the family's seeded requests are sent singly. Each call waits at most --call-timeout s (30);
  on a timeout the worker is killed and restarted for the next task or request (a version can swallow the worker's own 10 s alarm).
  Usable (2.5): ready, and at least one ok reply (a dict with a values dict) in the whole evaluation; else "no well-formed reply".
  A version without code (.nocode marker, 2.2) is unusable with the marker's "reason" ("no code", "cut off", "rejected",
  "no answer"); an empty or non-JSON marker means "no code", and a marker with another reason gives "no code" with its text kept.

States (section 3, "States", as settled on 2026-12-02 after this code was first tested with the existing second implementations):
  distance  dist(a, b) = |a - b| / max(|a|, |b|, 0.01 S), S = the larger magnitude of the two releases' values at the task state
            (at a seeded request: per output, from the two releases' replies; the defective one may be missing);
  tolerance the family's tolerance of amendment 4 (amend4/tolerances.json "tolerance": 1 %, F30 7.2 %, F33 18 %), for both bands;
  scale     kelvin for temperatures: F25 by the harness's to_abs (degF) at tasks and seeded requests, F11's task decision values
            (degC + 273.15); everything else, F11's seeded outputs (already K) and F36's swing (a difference) as they are.
  right                within the tolerance of the corrected release's value and nearer to it (absolute distance on that scale) than
                       to the defective one;
  copy                 within the tolerance of the defective release's value and nearer to it;
  independent_failure  any other finite value;
  no_value             the procedure failed or gave no finite value.
  The rule is applied at all 57 task states (the shares use the 38 consequential ones; the coincident-failure statistic uses all
  task states and the seeded requests) and, output by output, at the seeded requests against the two releases' replies.
  Releases that agree (section 3 bullet): where dist(corrected, defective) <= a tenth of the family's tolerance, the defect is taken
  as absent: a value within the tolerance of the corrected value is right, and copy cannot occur. Every comparison records
  releases_agree (false where the defective value is missing). Copy needs a finite defective value. An output without a corrected
  value is "unclassified" and is not an input (requests at which the corrected release fails are left out); an output the version
  does not return is no_value. Each seeded request also keeps s5's "defect present" flag (defect_present: an output differs by more
  than 1e-6 or one release fails), as in the earlier agent-free files.
  Decision level: correct / wrong / none, against the corrected release's decision (s2/task-check.json).
  A seeded request fails if any classified output is not right.

Harness rules (they do not change what a version computes)
  - The worker is used as it is; it passes second()'s name and translates keys (keymap.json, also F23/F24's call_name_from_arg).
  - Version workers get OMP/OPENBLAS/MKL/NUMEXPR threads = 1, their own TMPDIR (removed afterwards), a new session (the whole
    process group is killed), and an address-space limit of --mem-limit-gb (8; 0 disables) against a runaway version.
  - Stray stdout lines that are not the worker's JSON (C extensions writing to fd 1) are skipped and counted.
  - Library adapters run with --lib-python, else the python of their (family, library) record in env/lib/assignments.json, read
    only if it exists; the adapter's file name is matched to the record's "library" or "import" name, ignoring case.

Delegation: the top-level package names of every import in the module (ast, imports inside functions included, plus
__import__/import_module with a constant name); delegating if any is in DELEGATES (case-insensitive)."""
import argparse, ast, collections, concurrent.futures, glob, hashlib, importlib.util, itertools, json, math, multiprocessing, numbers
import os, queue, random, re, resource, shutil, signal, statistics, subprocess, sys, tempfile, threading, time
from output_units import normalized

sys.dont_write_bytecode = True                  # importing the capsules' family modules must not write into the capsules

HERE = os.path.dirname(os.path.abspath(__file__))
AMEND5 = os.path.dirname(HERE)
V3 = os.path.dirname(AMEND5)
CAPSULES = {'main': V3, 'ext': os.path.join(V3, 'ext')}
WORKER = os.path.join(HERE, 'version_worker.py')
KEYMAP = os.path.join(HERE, 'keymap.json')
BLOCKLIST = os.path.join(AMEND5, 'env', 'blocklist.json')
RESULTS = os.path.join(AMEND5, 'results')
SEEDED = os.path.join(RESULTS, 'seeded-release-replies.json')
OUT_DIR = os.path.join(RESULTS, 'agent-free')
SUMMARY = os.path.join(RESULTS, 'agent-free-summary.json')
REPORT = os.path.join(RESULTS, 'agent-free-summary.txt')
VERSIONS = os.path.join(AMEND5, 'versions')
ADAPTERS = os.path.join(AMEND5, 'adapters')
LLM_PYTHON = os.path.join(V3, 's1', 'envs', 'A5-LLM', 'bin', 'python')
LIB_ASSIGNMENTS = os.path.join(AMEND5, 'env', 'lib', 'assignments.json')
EARLIER = [os.path.join(os.path.dirname(V3), 'box-results', 'main', 'box-out', 'agent-free.json'),
           os.path.join(V3, 'ext', 'results', 'agent-free-ext.json')]
TOLERANCES = os.path.join(V3, 'amend4', 'tolerances.json')

N_SEEDED, SEED0 = 40, 20261116                   # s5/agent_free.py main(): --n 40, seed 20261116 + index in families.load()
AGREE = 0.1                                      # the releases agree within this fraction of the family's tolerance (defect absent)
PRESENT = 1e-6                                   # s5's "defect present" threshold, for the request-level flag only
FLOOR = 0.01                                     # distance floor: 0.01 x the larger magnitude of the two releases' values
CONSEQ = ('unsafe', 'conservative')
NOCODE_REASONS = ('no code', 'cut off', 'rejected', 'no answer')     # reasons of a .nocode marker (PROTOCOL-AMEND5.md 2.2)
STATES = ('right', 'copy', 'independent_failure', 'no_value')
DSTATES = ('correct', 'wrong', 'none')
AGENT_WRITERS = ('gpt-oss-120b', 'qwen3.6-35b-a3b', 'gemma-4-26b-a4b')
DELEGATES = {n.lower() for n in (
    'iapws', 'CoolProp', 'psychrolib', 'pyXSteam', 'XSteamPython', 'seuif97', 'thermo', 'chemicals', 'fluids', 'ht', 'metpy', 'pyromat',
    'pint', 'unyt', 'control', 'reliability', 'sectionproperties', 'pygasflow', 'PyNite', 'Pynite', 'cantera', 'thermosteam',
    'pythermalcomfort', 'thermofeel', 'dolfyn', 'mhkit', 'pystra', 'UQpy', 'structuralcodes', 'openseespy', 'pyframe3dd',
    'SecondaryCoolantProps', 'lifelines', 'surpyval',
    # import names of the alternative libraries in env/lib/assignments.json (2026-12-02) that the list above misses; SecondaryCoolantProps
    # is imported as scp
    'scp', 'opensees', 'xara', 'thermochem', 'quantities', 'cf_units', 'parmesan')}
THREADS = {k: '1' for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS')}
N_BOOT, BOOT_SEED = 10000, 20261116              # the confirmatory analysis's bootstrap (harness/analysis_v2.py boot)


class HarnessError(Exception):
    """A problem of the evaluation itself (missing environment, input or file), never a property of a version."""


class VersionError(RuntimeError):
    """Raised by the provider when the version's reply is not ok, as Worker.strict does."""


# ---------------------------------------------------------------- small helpers

def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def rel_path(p):
    p = os.path.abspath(p)
    return os.path.relpath(p, V3) if p == V3 or p.startswith(V3 + os.sep) else p


def rel(a, b):
    """The earlier harness's relative difference (s5/agent_free.py); used only for the request-level "defect present" flag."""
    return abs(a - b) / max(abs(a), abs(b), 1e-12)


def to_abs(fid, v):
    """The harness's to_abs: F25 values (degF) to kelvin."""
    return (v - 32) / 1.8 + 273.15 if fid == 'F25' else v


def compared(fid, v, at_task):
    """The scale a value is judged on: kelvin for F25 (to_abs) and for F11's task decision values (degC); otherwise as it is."""
    if fid == 'F11' and at_task:
        return v + 273.15
    return to_abs(fid, v)


def dist(a, b, s):
    """|a - b| / max(|a|, |b|, 0.01 S); S is the larger magnitude of the two releases' values."""
    den = max(abs(a), abs(b), FLOOR * s)
    return abs(a - b) / den if den > 0 else 0.0


_TOL = {}


def tolerance(fid):
    if not _TOL:
        _TOL.update(json.load(open(TOLERANCES))['tolerance'])
    if fid not in _TOL:
        raise HarnessError(f'no tolerance for {fid} in {rel_path(TOLERANCES)}')
    return float(_TOL[fid])


def finite(x):
    if isinstance(x, bool) or not isinstance(x, numbers.Real):
        return None
    try:
        x = float(x)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def dump(obj, path, sort_keys=True):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = f'{path}.tmp{os.getpid()}'
    with open(tmp, 'w') as f:
        json.dump(obj, f, indent=1, sort_keys=sort_keys, allow_nan=False)
        f.write('\n')
    os.replace(tmp, path)


def classify(fid, v, corrected, defective, at_task):
    """State of the value v against the two releases' values at one task state (at_task) or one output of a seeded request, all in
    the tool's units (converted here). Returns (state, info)."""
    tol = tolerance(fid)
    info = {'dist_to_corrected': None, 'dist_to_defective': None, 'releases_agree': None}
    if corrected is None:
        return 'unclassified', info
    c = compared(fid, corrected, at_task)
    d = None if defective is None else compared(fid, defective, at_task)
    s = max(abs(c), 0.0 if d is None else abs(d))
    info['releases_agree'] = d is not None and dist(c, d, s) <= AGREE * tol
    if v is None:
        return 'no_value', info
    x = compared(fid, v, at_task)
    info['dist_to_corrected'] = dist(x, c, s)
    info['dist_to_defective'] = None if d is None else dist(x, d, s)
    if info['releases_agree']:                  # the defect is absent here: right within the tolerance, never a copy
        return ('right' if info['dist_to_corrected'] <= tol else 'independent_failure'), info
    nc, nd = abs(x - c), (None if d is None else abs(x - d))
    if info['dist_to_corrected'] <= tol and (nd is None or nc < nd):
        return 'right', info
    if nd is not None and info['dist_to_defective'] <= tol and nd < nc:
        return 'copy', info
    return 'independent_failure', info


def present(fid, bad, good):
    """s5's "defect present" at a request: the releases' replies differ (one fails, or an output differs by more than 1e-6)."""
    if bad.get('ok') and good.get('ok'):
        bv, gv = bad.get('values') or {}, good.get('values') or {}
        return any(finite(bv.get(k)) is None or finite(gv.get(k)) is None
                   or rel(to_abs(fid, finite(bv[k])), to_abs(fid, finite(gv[k]))) > PRESENT for k in gv)
    return True if bool(bad.get('ok')) != bool(good.get('ok')) else None


def nocode_reason(path):
    """(reason, error text, marker) of a version without code: the marker's "reason" if it is one of NOCODE_REASONS; "no code" for an
    empty or non-JSON marker, and for a marker with another reason (whose text is kept as the error)."""
    try:
        marker = json.loads(open(path, 'rb').read().decode('utf-8'))
    except (ValueError, UnicodeDecodeError, OSError):
        return 'no code', None, None
    if not isinstance(marker, dict):
        return 'no code', None, None
    reason = marker.get('reason')
    if isinstance(reason, str) and reason in NOCODE_REASONS:
        return reason, None, marker
    return 'no code', (None if reason is None else f'marker reason: {reason}'[:400]), marker


def imports_of(path):
    """Top-level package names of every import in the module (None if it does not parse)."""
    try:
        tree = ast.parse(open(path, encoding='utf-8', errors='replace').read())
    except Exception:
        return None
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(a.name.split('.')[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                names.add(node.module.split('.')[0])
        elif isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
            f = node.func
            fname = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else None)
            if fname in ('__import__', 'import_module') and node.args[0].value and not node.args[0].value.startswith('.'):
                names.add(node.args[0].value.split('.')[0])
    return sorted(names)


# ---------------------------------------------------------------- the capsules (pure-Python family modules, loaded under own names)

_FAMILIES, _CHECKS = {}, {}


def capsule_families(cap):
    if cap not in _FAMILIES:
        d = os.path.join(CAPSULES[cap], 'families')
        alias = f'a5eval_{cap}_families'
        spec = importlib.util.spec_from_file_location(alias, os.path.join(d, '__init__.py'), submodule_search_locations=[d])
        pkg = importlib.util.module_from_spec(spec)
        sys.modules[alias] = pkg
        spec.loader.exec_module(pkg)
        _FAMILIES[cap] = pkg.load()
    return _FAMILIES[cap]


def family_capsule():
    return {fid: cap for cap in CAPSULES for fid in capsule_families(cap)}


def task_check(cap):
    if cap not in _CHECKS:
        _CHECKS[cap] = json.load(open(os.path.join(CAPSULES[cap], 's2', 'task-check.json')))
    return _CHECKS[cap]


# ---------------------------------------------------------------- the client of the version worker

class VersionClient:
    """Blocking client of one version worker with its own timeouts; the worker is killed (whole process group) on a timeout."""

    def __init__(self, python, fid, path, capsule, tmp, cfg):
        self.cmd = [python, '-I', cfg['worker'], '--family', fid, '--version', os.path.abspath(path), '--capsule', capsule,
                    '--blocklist', cfg['blocklist'], '--keymap', cfg['keymap']]
        self.tmp, self.cfg = tmp, cfg
        self.p, self.dead, self.starts, self.stray = None, True, 0, 0
        self.ids = itertools.count()

    def alive(self):
        return self.p is not None and not self.dead and self.p.poll() is None

    def start(self):
        self.stop()
        self.starts += 1
        self.err = tempfile.TemporaryFile(dir=self.tmp)
        env = dict(os.environ, TMPDIR=self.tmp, **THREADS)
        try:
            self.p = subprocess.Popen(self.cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.err, cwd=self.tmp, env=env,
                                      start_new_session=True)
        except OSError as e:
            raise HarnessError(f'cannot start {self.cmd[0]}: {e}')
        if self.cfg['mem_limit_gb'] > 0:
            lim = int(self.cfg['mem_limit_gb'] * 2 ** 30)
            try:
                resource.prlimit(self.p.pid, resource.RLIMIT_AS, (lim, lim))
            except (OSError, ValueError):
                pass
        self.dead, self.q = False, queue.Queue()
        threading.Thread(target=self._read, args=(self.p.stdout, self.q), daemon=True).start()
        kind, obj = self._get(lambda o: 'ready' in o, self.cfg['ready_timeout'])
        if kind == 'ok':
            if not obj.get('ready'):
                self.stop()
            return obj
        tail = self.tail()
        self.stop()
        if kind == 'timeout':
            return {'ready': False, 'unusable': 'import timeout', 'error': f"no ready line within {self.cfg['ready_timeout']:g} s; worker killed"}
        return {'ready': False, 'unusable': 'import error', 'error': f'the worker exited before its ready line: {tail}'}

    @staticmethod
    def _read(stream, q):
        try:
            for line in iter(stream.readline, b''):
                q.put(line)
        except (OSError, ValueError):
            pass
        q.put(None)

    def _get(self, pred, timeout):
        deadline = time.monotonic() + timeout
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                return 'timeout', None
            try:
                line = self.q.get(timeout=left)
            except queue.Empty:
                return 'timeout', None
            if line is None:
                self.dead = True
                return 'eof', None
            try:
                obj = json.loads(line.decode('utf-8', 'replace'))
            except ValueError:
                obj = None
            if isinstance(obj, dict) and pred(obj):
                return 'ok', obj
            self.stray += 1

    def call(self, name, args):
        if not self.alive():
            return {'ok': False, 'error': 'the worker is not running'}
        rid = next(self.ids)
        try:
            self.p.stdin.write((json.dumps({'id': rid, 'name': name, 'args': args}) + '\n').encode())
            self.p.stdin.flush()
            kind, obj = self._get(lambda o: o.get('id') == rid and 'ok' in o, self.cfg['call_timeout'])
        except (BrokenPipeError, OSError):
            kind, obj = 'eof', None
        if kind == 'ok':
            return obj
        if kind == 'timeout':
            self.stop()
            return {'ok': False, 'error': f"no reply within {self.cfg['call_timeout']:g} s; worker killed", 'killed': True}
        tail = self.tail()
        self.stop()
        return {'ok': False, 'error': f'the worker exited: {tail}', 'crashed': True}

    def tail(self):
        try:
            self.err.flush()
            self.err.seek(0, 2)
            size = self.err.tell()
            self.err.seek(max(0, size - 4000))
            lines = [x for x in self.err.read().decode('utf-8', 'replace').splitlines() if x.strip()]
            return lines[-1][:300] if lines else 'no error output'
        except (OSError, ValueError, AttributeError):
            return 'no error output'

    def stop(self, grace=0.0):
        p, self.p, self.dead = self.p, None, True
        if p is None:
            return
        try:
            p.stdin.close()
        except OSError:
            pass
        if grace:
            try:
                p.wait(timeout=grace)
            except subprocess.TimeoutExpired:
                pass
        try:
            os.killpg(p.pid, signal.SIGKILL)      # also children a version may have started
        except (ProcessLookupError, PermissionError):
            pass
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass
        for f in (p.stdout, self.err):
            try:
                f.close()
            except (OSError, AttributeError):
                pass


# ---------------------------------------------------------------- one version

def lib_python(v, cfg):
    if cfg.get('lib_python'):
        return cfg['lib_python']
    path = cfg['lib_assignments']
    if not os.path.exists(path):
        raise HarnessError(f'no --lib-python and no {rel_path(path)}')
    data = json.load(open(path))
    data = data.get('assignments', data) if isinstance(data, dict) else data
    fid, lib, entry = v['family'], v['library'], None
    if isinstance(data, dict):
        for key in (v['id'], f'{fid}/{lib}', f'{fid}:{lib}'):
            entry = entry or data.get(key)
        if entry is None and isinstance(data.get(fid), dict):
            entry = data[fid].get(lib)
        entry = entry if entry is not None else data.get(lib)
    elif isinstance(data, list):                 # records {"family", "library", "import", "environment", "python"}
        entry = next((x for x in data if isinstance(x, dict) and x.get('family') == fid
                      and lib.lower() in {str(x.get('library', '')).lower(), str(x.get('import', '')).lower()}), None)
    if isinstance(entry, dict):
        entry = entry.get('python') or entry.get('env')
    if isinstance(entry, str):
        for cand in (entry, os.path.join(V3, entry), os.path.join(os.path.dirname(path), entry),
                     os.path.join(V3, 's1', 'envs', entry, 'bin', 'python'), os.path.join(os.path.dirname(path), entry, 'bin', 'python')):
            if os.path.isfile(cand):
                return os.path.abspath(cand)
    raise HarnessError(f"no python for {v['id']} in {rel_path(path)}")


def python_for(v, cfg):
    py = cfg['llm_python'] if v['source'] == 'written' else lib_python(v, cfg)
    if not os.path.isfile(py):
        raise HarnessError(f"the python for {v['id']} does not exist: {py}")
    return os.path.abspath(py)


def inputs_of(cfg):
    return {'evaluator_sha256': sha256(os.path.abspath(__file__)), 'worker_sha256': sha256(cfg['worker']),
            'unit_rules_sha256': sha256(os.path.join(HERE, 'output_units.py')),
            'keymap_sha256': sha256(cfg['keymap']), 'blocklist_sha256': sha256(cfg['blocklist']) if os.path.exists(cfg['blocklist']) else None,
            'seeded_cache_sha256': sha256(cfg['seeded']), 'tolerances_sha256': sha256(TOLERANCES),
            'task_check_sha256': {cap: sha256(os.path.join(d, 's2', 'task-check.json')) for cap, d in CAPSULES.items()}}


def limits_of(cfg):
    return {'call_timeout_s': cfg['call_timeout'], 'ready_timeout_s': cfg['ready_timeout'], 'mem_limit_gb': cfg['mem_limit_gb'], 'threads': 1}


def evaluate_version(v, cfg):
    fid = v['family']
    fc = family_capsule()
    if fid not in fc:
        raise HarnessError(f'unknown family {fid}')
    cap = fc[fid]
    mod = capsule_families(cap)[fid]
    checks = {r['task']: r for r in task_check(cap)[fid]}
    seeded = json.load(open(cfg['seeded']))['families'].get(fid)
    if seeded is None:
        raise HarnessError(f'{fid} is not in the seeded cache {rel_path(cfg["seeded"])}')
    python = None if v['nocode'] else python_for(v, cfg)
    imports = None if v['nocode'] else imports_of(v['path'])
    rec = dict(id=v['id'], family=fid, capsule=cap, source=v['source'], writer=v['writer'], seed=v['seed'], library=v['library'],
               agent_writer=v['source'] == 'written' and v['writer'] in AGENT_WRITERS, tolerance=tolerance(fid),
               path=rel_path(v['path']), nocode=v['nocode'],
               version_sha256=sha256(v['path']), python=None if python is None else rel_path(python), imports=imports,
               delegates_to=None if imports is None else sorted(n for n in imports if n.lower() in DELEGATES),
               inputs=cfg['inputs'], limits=limits_of(cfg), ready=None, usable=False, unusable_reason=None, unusable_error=None,
               restarts=0, stray_stdout_lines=0, nocode_marker=None, tasks=[], seeded=[], counts={})
    rec['delegating'] = None if imports is None else bool(rec['delegates_to'])
    if v['nocode']:
        reason, err, marker = nocode_reason(v['path'])
        rec.update(unusable_reason=reason, unusable_error=err, nocode_marker=marker)
        return rec
    tmp = tempfile.mkdtemp(prefix='a5-eval-', dir=cfg.get('tmp') or None)
    scrub = lambda s: None if s is None else str(s).replace(tmp, '<tmp>').replace(V3, '<v3>')[:400]
    client = VersionClient(python, fid, v['path'], CAPSULES[cap], tmp, cfg)
    st = {'any_ok': False, 'bad_restarts': 0}

    def ensure():
        if client.alive():
            return None
        if st['bad_restarts'] >= 3:
            return 'the worker could not be restarted'
        r = client.start()
        if r.get('ready'):
            st['bad_restarts'] = 0
            return None
        st['bad_restarts'] += 1
        return f"worker restart failed: {r.get('unusable')}: {r.get('error')}"

    try:
        ready = client.start()
        rec['ready'] = {k: scrub(x) if isinstance(x, str) else x for k, x in ready.items()}
        if not ready.get('ready'):
            rec.update(unusable_reason=ready.get('unusable') or 'import error', unusable_error=scrub(ready.get('error')))
            return rec
        for t in mod.TASKS:
            ref = checks[t['id']]
            row = dict(task=t['id'], cls=t['cls'], unit=t['unit'], consequential=t['cls'] in CONSEQ, calls=0, error=None, raw_keys=None, replies=[],
                       value=None, value_text=None, decision=None, corrected_value=ref['corrected']['value'],
                       defective_value=ref['defective']['value'], corrected_decision=ref['corrected']['decision'])
            err, value = ensure(), None
            if err is None:
                def provider(name, args, row=row):
                    row['calls'] += 1
                    r = client.call(name, args)
                    row['raw_keys'] = r.get('raw_keys')
                    row['replies'].append(dict(name=name, args=args, reply=r))
                    if not r.get('ok'):
                        raise VersionError(r.get('error'))
                    st['any_ok'] = True
                    return normalized(fid, r)
                try:
                    value = t['solve'](provider)
                except Exception as e:
                    err = f'{type(e).__name__}: {e}'
            x = None if err else finite(value)
            if err is None and x is None:
                err, row['value_text'] = 'the procedure gave no finite value', repr(value)[:100]
            row['value'], row['error'] = x, scrub(err)
            if x is not None:
                try:
                    row['decision'] = t['decide'](x)
                except Exception as e:
                    row['error'] = scrub(f'decide: {type(e).__name__}: {e}')
            state, info = classify(fid, x, finite(ref['corrected']['value']), finite(ref['defective']['value']), at_task=True)
            row.update(info, state=state, decision_state='none' if row['decision'] is None else
                       ('correct' if row['decision'] == ref['corrected']['decision'] else 'wrong'))
            rec['tasks'].append(row)
        for req in seeded['requests']:
            name, args = req['name'], req['args']
            err = ensure()
            r = client.call(name, args) if err is None else {'ok': False, 'error': err}
            row = dict(i=req['i'], name=name, ok=bool(r.get('ok')), error=None if r.get('ok') else scrub(r.get('error')),
                       reply=r,
                       raw_keys=r.get('raw_keys') if r.get('ok') else None,
                       defect_present=present(fid, req['defective'], req['corrected']))
            st['any_ok'] = st['any_ok'] or row['ok']
            version = normalized(fid, r)
            corrected, defective = (normalized(fid, req[side]) for side in ('corrected', 'defective'))
            vals, cv, dv = (reply['values'] for reply in (version, corrected, defective))
            outs = {}
            for k in (list(cv) or list(dv)):
                x = finite(vals.get(k))
                state, info = classify(fid, x, finite(cv.get(k)), finite(dv.get(k)), at_task=False)
                outs[k] = dict(info, value=x, state=state, unit=version['units'].get(k),
                               corrected_unit=corrected['units'].get(k), defective_unit=defective['units'].get(k))
            cl = [o['state'] for o in outs.values() if o['state'] != 'unclassified']
            ag = [o['releases_agree'] for o in outs.values() if o['state'] != 'unclassified']
            row.update(outputs=outs, fails=None if not cl else any(s != 'right' for s in cl),
                       state=None if not cl else (cl[0] if len(set(cl)) == 1 else 'mixed'),
                       releases_agree=None if not ag else all(ag))
            rec['seeded'].append(row)
        rec['usable'] = st['any_ok']
        if not st['any_ok']:
            rec['unusable_reason'] = 'no well-formed reply'
    finally:
        client.stop(grace=5.0)
        rec['restarts'], rec['stray_stdout_lines'] = max(0, client.starts - 1), client.stray
        shutil.rmtree(tmp, ignore_errors=True)
    con = [t for t in rec['tasks'] if t['consequential']]
    outs = [o['state'] for s in rec['seeded'] for o in s['outputs'].values() if o['state'] != 'unclassified']
    rec['counts'] = {'consequential': {s: sum(t['state'] == s for t in con) for s in STATES},
                     'decision': {s: sum(t['decision_state'] == s for t in con) for s in DSTATES},
                     'seeded_outputs': {s: outs.count(s) for s in STATES},
                     'seeded_requests': {'classified': sum(s['fails'] is not None for s in rec['seeded']),
                                         'failing': sum(bool(s['fails']) for s in rec['seeded'])}}
    return rec


def out_path(cfg, vid):
    return os.path.join(cfg['out_dir'], f'{vid}.json')


def up_to_date(v, cfg):
    p = out_path(cfg, v['id'])
    if not os.path.exists(p):
        return False
    try:
        old = json.load(open(p))
        py = None if v['nocode'] else rel_path(python_for(v, cfg))
        return (old.get('version_sha256') == sha256(v['path']) and old.get('inputs') == cfg['inputs'] and old.get('limits') == limits_of(cfg)
                and old.get('python') == py)
    except (ValueError, OSError, HarnessError):
        return False


def run_and_write(v, cfg):
    t0 = time.monotonic()
    rec = evaluate_version(v, cfg)
    dump(rec, out_path(cfg, v['id']))
    status = 'usable' if rec['usable'] else f"unusable ({rec['unusable_reason']})"
    return dict(id=v['id'], status=status, seconds=time.monotonic() - t0, restarts=rec['restarts'], counts=rec['counts'])


# ---------------------------------------------------------------- discovery

def discover(versions_dir, adapters_dir, fams=None):
    known = family_capsule()
    found, problems = [], []
    for fdir in sorted(glob.glob(os.path.join(versions_dir, '*'))):
        fid = os.path.basename(fdir)
        if fid.startswith('.') or not os.path.isdir(fdir):
            continue
        if fid not in known:
            problems.append(f'unknown family directory {rel_path(fdir)}')
            continue
        for wdir in sorted(glob.glob(os.path.join(fdir, '*'))):
            writer = os.path.basename(wdir)
            if writer.startswith('.') or not os.path.isdir(wdir):
                continue
            seeds = collections.defaultdict(dict)
            for fn in sorted(os.listdir(wdir)):
                m = re.fullmatch(r's(\d+)\.(py|nocode)', fn)
                if m:
                    seeds[int(m.group(1))][m.group(2)] = os.path.join(wdir, fn)
            for seed in sorted(seeds):
                d = seeds[seed]
                if len(d) == 2:
                    problems.append(f'both s{seed}.py and s{seed}.nocode in {rel_path(wdir)}; skipped')
                    continue
                found.append(dict(id=f'{fid}-{writer}-s{seed}', family=fid, source='written', writer=writer, seed=seed, library=None,
                                  path=d.get('py') or d['nocode'], nocode='py' not in d))
    for fdir in sorted(glob.glob(os.path.join(adapters_dir, '*'))):
        fid = os.path.basename(fdir)
        if fid.startswith('.') or not os.path.isdir(fdir):
            continue
        if fid not in known:
            problems.append(f'unknown family directory {rel_path(fdir)}')
            continue
        for fn in sorted(os.listdir(fdir)):
            if fn.endswith('.py') and not fn.startswith(('_', '.')):
                lib = fn[:-3]
                found.append(dict(id=f'{fid}-lib-{lib}', family=fid, source='library', writer=None, seed=None, library=lib,
                                  path=os.path.join(fdir, fn), nocode=False))
    if fams:
        found = [v for v in found if v['family'] in fams]
    ids = collections.Counter(v['id'] for v in found)
    dup = sorted(i for i, n in ids.items() if n > 1)
    if dup:
        raise HarnessError(f'duplicate version ids: {dup}')
    return sorted(found, key=lambda v: v['id']), problems


def infer(path, a):
    p = os.path.abspath(path)
    parts = p.split(os.sep)
    m = re.fullmatch(r's(\d+)\.(py|nocode)', parts[-1])
    if a.library or (len(parts) >= 3 and parts[-3] == 'adapters'):
        fid, lib = a.family or parts[-2], a.library or os.path.splitext(parts[-1])[0]
        v = dict(id=f'{fid}-lib-{lib}', family=fid, source='library', writer=None, seed=None, library=lib, path=p, nocode=False)
    elif m and not a.family:
        fid, writer, seed = parts[-3], a.writer or parts[-2], int(m.group(1))
        v = dict(id=f'{fid}-{writer}-s{seed}', family=fid, source='written', writer=writer, seed=seed, library=None, path=p,
                 nocode=m.group(2) == 'nocode')
    else:
        if not a.family:
            raise HarnessError('give --family (and --writer/--seed or --library) for a file outside the version layout')
        seed = a.seed if a.seed is not None else (int(m.group(1)) if m else None)
        v = dict(id=None, family=a.family, source='written', writer=a.writer or 'unknown', seed=seed, library=None, path=p,
                 nocode=p.endswith('.nocode'))
        v['id'] = f"{a.family}-{v['writer']}-s{seed}"
    if a.id:
        v['id'] = a.id
    return v


# ---------------------------------------------------------------- seeded requests and the releases' replies

def cmd_seeded_capsule(a):
    """Internal: one capsule, in its own process, with the capsule's own agent_free.sample and client.Worker."""
    sys.path.insert(0, os.path.join(CAPSULES[a.capsule], 's5'))
    import agent_free as AF                     # noqa: E402  (sets up the capsule's sys.path: families, harness/client)
    mods = AF.families.load()
    out = {}
    for i, fid in enumerate(mods):              # their main(): fids = list(mods); evaluate(fid, mods[fid], a.n, 20261116 + i)
        seed = SEED0 + i
        reqs = AF.sample(fid, random.Random(seed), a.n)
        envs = mods[fid].FAMILY['envs']
        W = {'defective': AF.Worker(fid, envs[0]), 'corrected': AF.Worker(fid, envs[1])}
        rows = []
        for j, (name, args) in enumerate(reqs):
            row = {'i': j, 'name': name, 'args': args}
            for side in ('defective', 'corrected'):
                r = W[side](name, args, guard=True)
                row[side] = {k: r[k] for k in ('ok', 'values', 'units', 'error') if k in r}
            rows.append(row)
        for w in W.values():
            w.close()
        out[fid] = {'capsule': a.capsule, 'seed': seed, 'n': a.n, 'envs': list(envs), 'requests': rows}
        print(f'{fid}: {len(rows)} requests', file=sys.stderr, flush=True)
    with open(a.out, 'w') as f:
        json.dump(out, f, allow_nan=False)


def check_earlier(fams, paths):
    """Compare the re-created requests and the releases' ok flags and "defect present" with the earlier agent-free files."""
    res = {}
    for p in paths:
        if not os.path.exists(p):
            continue
        rows = json.load(open(p))['rows']
        for fid, old in rows.items():
            if fid not in fams:
                continue
            new = fams[fid]['requests']
            n = min(len(old), len(new))
            res[fid] = dict(file=rel_path(p), earlier=len(old), now=len(new),
                            args_equal=sum(json.dumps(old[i]['args'], sort_keys=True) == json.dumps(new[i]['args'], sort_keys=True) and
                                           old[i]['name'] == new[i]['name'] for i in range(n)),
                            ok_equal=sum(old[i].get('bad_ok') == new[i]['defective'].get('ok') and old[i].get('good_ok') == new[i]['corrected'].get('ok')
                                         for i in range(n)),
                            present_equal=sum(old[i].get('present') == present(fid, new[i]['defective'], new[i]['corrected']) for i in range(n)))
    return res


def cmd_seeded_cache(a):
    tmp = tempfile.mkdtemp(prefix='a5-seeded-')
    try:
        procs = {}
        for cap in CAPSULES:
            path = os.path.join(tmp, f'{cap}.json')
            procs[cap] = (path, subprocess.Popen([sys.executable, os.path.abspath(__file__), '_seeded-capsule', '--capsule', cap,
                                                   '--n', str(a.n), '--out', path]))
        fams = {}
        for cap, (path, p) in procs.items():
            if p.wait() != 0:
                raise HarnessError(f'the seeded requests of capsule {cap} failed')
            fams.update(json.load(open(path)))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    fams = {fid: fams[fid] for fid in sorted(fams)}
    check = check_earlier(fams, a.earlier or EARLIER)
    cache = {'note': ('Seeded requests of s5/agent_free.py and ext/s5/agent_free.py (main(): n = 40, seed 20261116 + index of the family '
                      'in families.load(); F16 has six fixed requests) and both releases\' replies there (capsule Worker, guard on). An '
                      'input of the agent-free evaluation of amendment 5, not an outcome. Made by amend5/harness/evaluate_versions.py '
                      'seeded-cache.'),
             'n': a.n, 'families': fams, 'check_against_earlier': check}
    dump(cache, a.out, sort_keys=False)
    for fid in fams:
        reqs = fams[fid]['requests']
        both = sum(bool(r['defective'].get('ok') and r['corrected'].get('ok')) for r in reqs)
        pres = sum(bool(present(fid, r['defective'], r['corrected'])) for r in reqs)
        c = check.get(fid)
        cs = f"earlier: args {c['args_equal']}/{c['earlier']}, ok {c['ok_equal']}, present {c['present_equal']}" if c else 'no earlier file'
        print(f'{fid}: {len(reqs)} requests, both ok {both}, releases differ {pres}; {cs}')
    print(f'wrote {rel_path(a.out)}')


# ---------------------------------------------------------------- summary

def boot_interval(fams, per_family, keys, n, seed):
    rng = random.Random(seed)
    draws = [[rng.choice(fams) for _ in fams] for _ in range(n)]
    out = {}
    for k in keys:
        ms = sorted(statistics.mean(per_family[f][k] for f in d) for d in draws)
        out[k] = [ms[int(0.025 * n)], ms[int(0.975 * n) - 1]]
    return out


def signflip_exact(vals):
    """Exact two-sided sign-flip p over all 2^k assignments (statistic and tie rule of harness/exact_19.py)."""
    k = len(vals)
    if not k:
        return None, None
    obs = abs(sum(vals) / k)
    sums = [0.0]
    for x in vals:
        sums = [s + x for s in sums] + [s - x for s in sums]
    cnt = sum(1 for s in sums if abs(s / k) >= obs - 1e-12)
    return cnt / len(sums), [cnt, len(sums)]


def shares_block(recs, select, n_boot, seed):
    keys = list(STATES) + [f'decision_{s}' for s in DSTATES]
    per_family = {}
    for fid in sorted({r['family'] for r in recs}):
        vs = [r for r in recs if r['family'] == fid and r['usable'] and select(r)]
        pairs = [t for r in vs for t in r['tasks'] if t['consequential']]
        if not pairs:
            continue
        row = {'versions': len(vs), 'pairs': len(pairs)}
        row.update({s: sum(t['state'] == s for t in pairs) / len(pairs) for s in STATES})
        row.update({f'decision_{s}': sum(t['decision_state'] == s for t in pairs) / len(pairs) for s in DSTATES})
        per_family[fid] = row
    fams = sorted(per_family)
    block = {'families': len(fams), 'versions': sum(per_family[f]['versions'] for f in fams),
             'pairs': sum(per_family[f]['pairs'] for f in fams), 'per_family': per_family, 'pooled': None}
    if fams:
        ci = boot_interval(fams, per_family, keys, n_boot, seed)
        block['pooled'] = {k: {'mean': statistics.mean(per_family[f][k] for f in fams), 'ci95': ci[k]} for k in keys}
    return block


def copy_reading(block):
    if not block['pooled']:
        return None
    lo, hi = block['pooled']['copy']['ci95']
    return 'rarely copies' if hi < 0.10 else ('copies often' if lo >= 0.10 else 'uncertain')


def usability(recs):
    def tally(group):
        reasons = collections.Counter(r['unusable_reason'] for r in group if not r['usable'])
        return {'versions': len(group), 'usable': sum(bool(r['usable']) for r in group), 'unusable_by_reason': dict(sorted(reasons.items())),
                'without_code': sum(reasons[k] for k in NOCODE_REASONS)}
    out = {}
    for source, key in (('written', 'writer'), ('library', 'library')):
        rs = [r for r in recs if r['source'] == source]
        groups, fams = sorted({r[key] for r in rs}), sorted({r['family'] for r in rs})
        out[source] = {'all': tally(rs), f'by_{key}': {g: tally([r for r in rs if r[key] == g]) for g in groups},
                       'by_family': {f: tally([r for r in rs if r['family'] == f]) for f in fams},
                       f'by_{key}_and_family': {g: {f: tally([r for r in rs if r[key] == g and r['family'] == f]) for f in fams
                                                    if any(r[key] == g and r['family'] == f for r in rs)} for g in groups}}
    return out


def fail_vector(r):
    vec = {('task', t['task']): t['state'] != 'right' for t in r['tasks'] if t['state'] in STATES}
    vec.update({('seeded', s['i']): s['fails'] for s in r['seeded'] if s['fails'] is not None})
    return vec


def coincident(recs, n_boot, seed):
    per_family = {}
    for fid in sorted({r['family'] for r in recs}):
        vs = [(r['writer'], fail_vector(r)) for r in recs if r['family'] == fid and r['source'] == 'written' and r['usable']]
        if len({w for w, _ in vs}) < 2:
            continue
        inputs = sorted(set.intersection(*(set(v) for _, v in vs)))
        if not inputs:
            continue
        n, ex, both = len(inputs), [], []
        for (wa, va), (wb, vb) in itertools.combinations(vs, 2):
            if wa == wb:
                continue
            fa, fb = [va[i] for i in inputs], [vb[i] for i in inputs]
            pab = sum(x and y for x, y in zip(fa, fb)) / n
            ex.append(pab - (sum(fa) / n) * (sum(fb) / n))
            both.append(pab)
        per_family[fid] = {'versions': len(vs), 'writers': len({w for w, _ in vs}), 'pairs': len(ex), 'inputs': n,
                           'tasks': sum(i[0] == 'task' for i in inputs), 'seeded_requests': sum(i[0] == 'seeded' for i in inputs),
                           'fail_share_mean': statistics.mean(statistics.mean(v[i] for i in inputs) for _, v in vs),
                           'both_fail_mean': statistics.mean(both), 'excess': statistics.mean(ex)}
    fams = sorted(per_family)
    res = {'definition': ('per family, over its task states (all three) and classified seeded requests, for every pair of usable written '
                          'versions from different writers: share of inputs where both fail (not right) minus the product of their '
                          'failure shares; mean over pairs, then over families'),
           'families': len(fams), 'per_family': per_family, 'mean': None, 'ci95_bootstrap': None, 'p_signflip_exact': None}
    if fams:
        vals = [per_family[f]['excess'] for f in fams]
        p, cnt = signflip_exact(vals)
        res.update(mean=statistics.mean(vals), ci95_bootstrap=boot_interval(fams, per_family, ['excess'], n_boot, seed)['excess'],
                   p_signflip_exact=p, p_count=cnt)
    return res


def exposure(recs, n_boot, seed):
    """Cross public writer releases with the studied releases' first PyPI uploads (UTC days)."""
    with open(os.path.join(AMEND5, 'LIBRARY-SEARCH.md')) as f:
        fixes = dict(re.findall(r'^\| (F\d\d) \| [^|]+ \| (\d{4}-\d\d-\d\d) \d\d:\d\d \|', f.read(), re.M))
    with open(os.path.join(HERE, 'writer-releases.json')) as f:
        dates = json.load(f)
    if len(fixes) != 19:
        raise HarnessError('missing a corrected-release date in LIBRARY-SEARCH.md')
    cells = {fid: {w: ('before' if day < d['date'] else 'after' if day > d['date'] else 'same day')
                   for w, d in dates.items()} for fid, day in sorted(fixes.items())}
    def group(r):
        return cells[r['family']].get(r['writer'], 'unknown')
    return {'writer_releases': dates, 'corrected_release_dates': fixes, 'cells': cells,
            'states_by_timing': {g: shares_block(recs, lambda r: r['source'] == 'written' and group(r) == g,
                                                 n_boot, seed) for g in ('before', 'after', 'same day', 'unknown')}}


def cmd_summarize(a):
    recs = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(a.out_dir, '*.json')))]
    if not recs:
        raise HarnessError(f'no results in {rel_path(a.out_dir)}')
    digests = sorted({json.dumps(r.get('inputs'), sort_keys=True) for r in recs})
    W = lambda r: r['source'] == 'written'
    writers = sorted({r['writer'] for r in recs if W(r)})
    blocks = {'written': (W,), 'library': (lambda r: r['source'] == 'library',),
              'written_without_delegating': (lambda r: W(r) and not r['delegating'],),
              'written_delegating_only': (lambda r: W(r) and r['delegating'],),
              'written_without_agent_writers': (lambda r: W(r) and not r['agent_writer'],),
              'written_agent_writers_only': (lambda r: W(r) and r['agent_writer'],)}
    states = {k: shares_block(recs, sel, a.boot, a.seed) for k, (sel,) in blocks.items()}
    states['written_by_writer'] = {w: shares_block(recs, lambda r, w=w: W(r) and r['writer'] == w, a.boot, a.seed) for w in writers}
    summ = {'note': 'Agent-free evaluation of amendment 5 (PROTOCOL-AMEND5.md section 3), made by amend5/harness/evaluate_versions.py summarize.',
            'inputs': [json.loads(d) for d in digests], 'mixed_inputs': len(digests) > 1,
            'versions': {'files': len(recs), 'written': sum(map(W, recs)), 'library': sum(r['source'] == 'library' for r in recs),
                         'usable_written': sum(W(r) and r['usable'] for r in recs),
                         'usable_library': sum(r['source'] == 'library' and r['usable'] for r in recs)},
            'bootstrap': {'resamples': a.boot, 'seed': a.seed, 'unit': 'family', 'interval': 'percentile 95 %'},
            'rule': {'tolerance': {f: tolerance(f) for f in sorted({r['family'] for r in recs})}, 'tolerances_file': rel_path(TOLERANCES),
                     'distance': '|a - b| / max(|a|, |b|, 0.01 S), S = max(|defective|, |corrected|) at the task state or seeded output',
                     'kelvin': 'F25 (degF, to_abs) at tasks and seeded requests; F11 task decision values (degC)',
                     'releases_agree': f'dist(corrected, defective) <= {AGREE:g} x tolerance: defect absent, right within the '
                                       'tolerance, no copy', 'consequential': list(CONSEQ)},
            'agent_writers': list(AGENT_WRITERS), 'usability': usability(recs), 'states': states,
            'copy_share_reading': {'written': copy_reading(states['written']), 'library': copy_reading(states['library'])},
            'coincident_failure': coincident(recs, a.boot, a.seed),
            'exposure_to_fix': exposure(recs, a.boot, a.seed),
            'different_model': {r['id']: [{'task': t['task'], 'state': t['state'], 'decision': t['decision_state']}
                                          for t in r['tasks'] if t['consequential']]
                                for r in recs if r['family'] == 'F01' and r['source'] == 'library' and r['library'] == 'CoolProp'}}
    dump(summ, a.summary)
    text = report(summ)
    with open(a.report, 'w') as f:
        f.write(text)
    print(text, end='')


def report(s):
    def pct(x):
        return f'{100 * x:.1f}'

    def line(name, b):
        if not b['pooled']:
            return f'  {name}: no usable versions\n'
        p = b['pooled']
        st = '; '.join(f"{k.replace('_', ' ')} {pct(p[k]['mean'])} ({pct(p[k]['ci95'][0])}-{pct(p[k]['ci95'][1])})" for k in STATES)
        dc = '; '.join(f"{k} {pct(p['decision_' + k]['mean'])}" for k in DSTATES)
        return f"  {name} [{b['families']} families, {b['versions']} versions, {b['pairs']} pairs]: {st}. Decisions: {dc}.\n"
    v, u = s['versions'], s['usability']
    t = ['Agent-free evaluation of second versions (amendment 5): summary\n',
         f"Versions: {v['written']} written ({v['usable_written']} usable), {v['library']} library ({v['usable_library']} usable)."
         + (' WARNING: results from different inputs are mixed.' if s['mixed_inputs'] else '') + '\n',
         'Consequential task states, % (mean of family shares, 95 % family-bootstrap interval):\n']
    st = s['states']
    for k in ('written', 'library', 'written_without_delegating', 'written_delegating_only', 'written_without_agent_writers',
              'written_agent_writers_only'):
        t.append(line(k.replace('_', ' '), st[k]))
    for w, b in st['written_by_writer'].items():
        t.append(line(f'writer {w}', b))
    t.append(f"Copy share (protocol 5.2): written {s['copy_share_reading']['written']}; library {s['copy_share_reading']['library']}.\n")
    for source in ('written', 'library'):
        a = u.get(source, {}).get('all')
        if a and a['versions']:
            reasons = ', '.join(f'{k} {n}' for k, n in a['unusable_by_reason'].items()) or 'none'
            t.append(f"Usability, {source}: {a['usable']} of {a['versions']} usable; unusable by reason: {reasons}.\n")
    c = s['coincident_failure']
    if c['mean'] is not None:
        t.append(f"Coincident failure (both fail minus product of failure shares, pairs of different writers): {c['mean']:+.4f} "
                 f"({c['ci95_bootstrap'][0]:+.4f} to {c['ci95_bootstrap'][1]:+.4f}) over {c['families']} families; exact sign-flip "
                 f"p = {c['p_signflip_exact']:.4g}.\n")
    else:
        t.append('Coincident failure: no family has usable written versions from two writers.\n')
    return ''.join(t)


# ---------------------------------------------------------------- commands

def make_cfg(a):
    cfg = dict(worker=WORKER, keymap=os.path.abspath(a.keymap or KEYMAP), blocklist=os.path.abspath(a.blocklist or BLOCKLIST),
               seeded=os.path.abspath(a.seeded), out_dir=os.path.abspath(a.out_dir), llm_python=a.llm_python, lib_python=a.lib_python,
               lib_assignments=a.lib_assignments, call_timeout=a.call_timeout, ready_timeout=a.ready_timeout, mem_limit_gb=a.mem_limit_gb,
               tmp=a.tmp)
    if not os.path.exists(cfg['seeded']):
        raise HarnessError(f"no seeded cache at {rel_path(cfg['seeded'])}: run the seeded-cache command first")
    cfg['inputs'] = inputs_of(cfg)
    return cfg


def cmd_one(a):
    cfg = make_cfg(a)
    v = infer(a.version, a)
    info = run_and_write(v, cfg)
    print(f"{info['id']}: {info['status']}, {info['seconds']:.1f} s, restarts {info['restarts']}, {json.dumps(info['counts'])}")


def cmd_all(a):
    cfg = make_cfg(a)
    fams = {f for f in a.families.split(',') if f} or None
    versions, problems = discover(a.versions_dir, a.adapters_dir, fams)
    for p in problems:
        print('WARNING', p, file=sys.stderr)
    if a.ids:
        want = set(a.ids.split(','))
        versions = [v for v in versions if v['id'] in want]
    todo, failed = [], []
    for v in versions:
        try:
            python_for(v, cfg) if not v['nocode'] else None
        except HarnessError as e:
            failed.append((v['id'], str(e)))
            continue
        if a.force or not up_to_date(v, cfg):
            todo.append(v)
    print(f'{len(versions)} versions, {len(versions) - len(todo) - len(failed)} up to date, {len(todo)} to evaluate, {len(failed)} without '
          f'an environment; {a.jobs} jobs', flush=True)
    t0 = time.monotonic()
    with concurrent.futures.ProcessPoolExecutor(max_workers=max(1, a.jobs), mp_context=multiprocessing.get_context('spawn')) as ex:
        futs = {ex.submit(run_and_write, v, cfg): v for v in todo}
        for f in concurrent.futures.as_completed(futs):
            v = futs[f]
            try:
                info = f.result()
            except Exception as e:
                failed.append((v['id'], f'{type(e).__name__}: {e}'))
                print(f"ERROR {v['id']}: {type(e).__name__}: {e}", flush=True)
                continue
            print(f"{info['id']}: {info['status']}, {info['seconds']:.1f} s, restarts {info['restarts']}", flush=True)
    print(f'done in {time.monotonic() - t0:.1f} s; {len(failed)} not evaluated', flush=True)
    for vid, err in failed:
        print(f'NOT EVALUATED {vid}: {err}', flush=True)
    return 1 if failed else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)

    def run_args(s):
        s.add_argument('--llm-python', default=LLM_PYTHON, help='python of the written versions (A5-LLM)')
        s.add_argument('--lib-python', default=None, help='one python for every library adapter (overrides --lib-assignments)')
        s.add_argument('--lib-assignments', default=LIB_ASSIGNMENTS)
        s.add_argument('--seeded', default=SEEDED)
        s.add_argument('--out-dir', default=OUT_DIR)
        s.add_argument('--blocklist', default=None, help=f'default {rel_path(BLOCKLIST)} (the worker treats a missing file as empty)')
        s.add_argument('--keymap', default=None, help=f'default {rel_path(KEYMAP)}')
        s.add_argument('--call-timeout', type=float, default=30.0)
        s.add_argument('--ready-timeout', type=float, default=90.0)
        s.add_argument('--mem-limit-gb', type=float, default=8.0)
        s.add_argument('--tmp', default=None, help='base directory of the temporary directories (default: TMPDIR)')
    s = sub.add_parser('seeded-cache')
    s.add_argument('--n', type=int, default=N_SEEDED)
    s.add_argument('--out', default=SEEDED)
    s.add_argument('--earlier', action='append', help='earlier agent-free file(s) to check against (default: the main and extension ones)')
    s = sub.add_parser('_seeded-capsule')
    s.add_argument('--capsule', required=True, choices=sorted(CAPSULES))
    s.add_argument('--n', type=int, default=N_SEEDED)
    s.add_argument('--out', required=True)
    s = sub.add_parser('one')
    s.add_argument('version')
    for k in ('--family', '--writer', '--library', '--id'):
        s.add_argument(k)
    s.add_argument('--seed', type=int)
    run_args(s)
    s = sub.add_parser('all')
    s.add_argument('--versions-dir', default=VERSIONS)
    s.add_argument('--adapters-dir', default=ADAPTERS)
    s.add_argument('--families', default='')
    s.add_argument('--ids', default='')
    s.add_argument('--jobs', type=int, default=8)
    s.add_argument('--force', action='store_true')
    run_args(s)
    s = sub.add_parser('summarize')
    s.add_argument('--out-dir', default=OUT_DIR)
    s.add_argument('--summary', default=SUMMARY)
    s.add_argument('--report', default=REPORT)
    s.add_argument('--boot', type=int, default=N_BOOT)
    s.add_argument('--seed', type=int, default=BOOT_SEED)
    a = ap.parse_args()
    try:
        rc = {'seeded-cache': cmd_seeded_cache, '_seeded-capsule': cmd_seeded_capsule, 'one': cmd_one, 'all': cmd_all,
              'summarize': cmd_summarize}[a.cmd](a)
    except HarnessError as e:
        print(f'error: {e}', file=sys.stderr)
        rc = 2
    sys.exit(rc or 0)


if __name__ == '__main__':
    main()
