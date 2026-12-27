"""Second-version worker of amendment 5 (PROTOCOL-AMEND5.md 2.5): serves one version, a written module or a library adapter, with the
protocol of the capsule's worker, so that the harness and the agent-free evaluation can use it in place of the second implementation.

Run as:  <env>/bin/python -I version_worker.py --family F11 --version FILE [--capsule DIR] [--blocklist FILE] [--keymap FILE]
First line:  {"ready": true, "family", "version_sha256", "python"}
         or  {"ready": false, "unusable": <reason>, "error": <text>}   (the worker then exits)
Request:     {"id", "name", "args"}            (other fields are ignored)
Reply:       {"id", "ok": true, "values", "units", "raw_keys", "raw_values", "raw_units", optional "note"}
         or  {"id", "ok": false, "error": <text>}

Rules: imports of the family's refused packages (blocklist) fail, also when another package makes them; sockets cannot connect; the
version is imported within 60 s and each call answers within 10 s of wall time; output keys are translated by the family's key map;
a value that is not a finite real number (bool excluded) becomes None. second() gets the tool name as its name, except where the
specification says otherwise (F23, F24: the tool's function argument; keymap.json call_name_from_arg). For F16 the version's load_record is replaced by a loader of
the records the tool serves (the generator of the capsule's family module). Reasons for an unusable version: syntax error, refused
import, absent import, import error, import timeout, no second."""
import argparse, hashlib, importlib.abc, importlib.util, json, math, numbers, os, signal, socket, sys, tempfile, types

HERE = os.path.dirname(os.path.abspath(__file__))
AMEND5 = os.path.dirname(HERE)
REAL_OUT = sys.stdout
sys.stdout = sys.stderr                       # versions print; keep the reply channel clean
IMPORT_S, CALL_S = 60, 10


class Refused(ImportError):
    pass


class Timeout(BaseException):
    pass


class Block(importlib.abc.MetaPathFinder):
    def __init__(self, names):
        self.names = {n.lower() for n in names}

    def find_spec(self, fullname, path=None, target=None):
        top = fullname.split('.')[0]
        if top.lower() in self.names:
            raise Refused(f'refused import: {top}', name=top)
        return None


def no_network():
    def refuse(*a, **k):
        raise OSError('network access is disabled for second versions')
    socket.socket.connect = refuse
    socket.socket.connect_ex = refuse
    socket.create_connection = refuse
    socket.getaddrinfo = refuse


def alarm(seconds):
    def handler(signum, frame):
        raise Timeout()
    signal.signal(signal.SIGALRM, handler)
    signal.setitimer(signal.ITIMER_REAL, seconds)


def disarm():
    signal.setitimer(signal.ITIMER_REAL, 0)


def number(x):
    if isinstance(x, bool):
        return None
    try:
        if isinstance(x, numbers.Real) or getattr(x, 'shape', None) == ():
            v = float(x)
            return v if math.isfinite(v) else None
    except Exception:
        pass
    return None


def translate(fid, args, result, keymap):
    m = keymap.get(fid, {})
    keys, aliases = m.get('keys', {}), m.get('arg_aliases', {})
    raw_values = {str(k): number(v) for k, v in result['values'].items()}
    supplied = result.get('units')
    raw_units = {str(k): v for k, v in supplied.items() if isinstance(v, str)} if isinstance(supplied, dict) else {}
    values, units = {}, {}
    for k, v in raw_values.items():
        if k in aliases and isinstance(args.get(aliases[k]), str):
            k2 = args[aliases[k]]
        else:
            k2 = keys.get(k, k)
        if k2 not in values:
            values[k2] = v
            if k in raw_units:
                units[k2] = raw_units[k]
    reply = dict(values=values, units=units, raw_keys=list(raw_values), raw_values=raw_values, raw_units=raw_units)
    if isinstance(result.get('note'), str):
        reply['note'] = result['note']
    return reply


def f16_loader(capsule):
    """The record generator of the capsule's F16 module, loaded without the capsule's package (whose other modules need libraries)."""
    pkg = types.ModuleType('families')
    pkg.__path__ = []
    common = types.ModuleType('families._common')
    common.tool = lambda *a, **k: None
    sys.modules.setdefault('families', pkg)
    sys.modules.setdefault('families._common', common)
    spec = importlib.util.spec_from_file_location('families.f16_tke', os.path.join(capsule, 'families', 'f16_tke.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return lambda record: tuple(mod.record(record))


def say(obj):
    REAL_OUT.write(json.dumps(obj, default=str) + '\n')
    REAL_OUT.flush()


def load(path, fid, blocked):
    """Import the version; returns (module, None) or (None, (reason, error text))."""
    src = open(path, encoding='utf-8', errors='replace').read()
    try:
        compile(src, path, 'exec')
    except SyntaxError as e:
        return None, ('syntax error', f'{e.msg} (line {e.lineno})')
    sys.meta_path.insert(0, Block(blocked))
    spec = importlib.util.spec_from_file_location(f'second_version_{fid.lower()}', path)
    mod = importlib.util.module_from_spec(spec)
    try:
        alarm(IMPORT_S)
        spec.loader.exec_module(mod)
    except Timeout:
        return None, ('import timeout', f'no import within {IMPORT_S} s')
    except Refused as e:
        return None, ('refused import', str(e))
    except ModuleNotFoundError as e:
        return None, ('absent import', f'absent import: {e.name}')
    except BaseException as e:
        return None, ('import error', f'{type(e).__name__}: {e}'[:400])
    finally:
        disarm()
    if not callable(getattr(mod, 'second', None)):
        return None, ('no second', 'the module defines no callable second')
    return mod, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--family', required=True)
    ap.add_argument('--version', required=True)
    ap.add_argument('--capsule', default=os.path.dirname(AMEND5))
    ap.add_argument('--blocklist', default=os.path.join(AMEND5, 'env', 'blocklist.json'))
    ap.add_argument('--keymap', default=os.path.join(HERE, 'keymap.json'))
    a = ap.parse_args()
    fid = a.family
    sha = hashlib.sha256(open(a.version, 'rb').read()).hexdigest()
    blocked = json.load(open(a.blocklist)).get(fid, []) if os.path.exists(a.blocklist) else []
    keymap = json.load(open(a.keymap))
    loader = f16_loader(a.capsule) if fid == 'F16' else None
    path = os.path.abspath(a.version)
    os.chdir(tempfile.mkdtemp(prefix='a5-version-'))           # a version that writes files writes them here
    no_network()
    mod, bad = load(path, fid, blocked)
    if bad:
        say({'ready': False, 'family': fid, 'version_sha256': sha, 'unusable': bad[0], 'error': bad[1]})
        return
    if loader is not None:
        mod.load_record = loader
    say({'ready': True, 'family': fid, 'version_sha256': sha, 'python': sys.version.split()[0], 'blocked': blocked})
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = {}
        try:
            req = json.loads(line)
            args = req.get('args') or {}
            call_arg = keymap.get(fid, {}).get('call_name_from_arg')
            name = args[call_arg] if call_arg and isinstance(args.get(call_arg), str) else req['name']
            try:
                alarm(CALL_S)
                out = mod.second(name, json.loads(json.dumps(args)))
            finally:
                disarm()
            if not isinstance(out, dict) or not isinstance(out.get('values'), dict):
                raise ValueError('reply is not a dict with a "values" dict')
            reply = dict(ok=True, **translate(fid, args, out, keymap))
        except Timeout:
            reply = {'ok': False, 'error': f'no reply within {CALL_S} s'}
        except BaseException as e:
            reply = {'ok': False, 'error': f'{type(e).__name__}: {e}'[:400]}
        reply['id'] = req.get('id')
        say(reply)


if __name__ == '__main__':
    main()
