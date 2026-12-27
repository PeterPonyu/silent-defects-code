"""Step E of amendment 5 (PROTOCOL-AMEND5.md 2.2): one served writer model writes second versions of the families' modules from the
blind specifications. Standard library only (any CPython >= 3.8).

Request. One chat-completions request per family and seed to the writer's vLLM server: one user message and no system message, the
text of harness/writer_prompt.txt followed by the text of blind/specs/<fid>.md (nothing else), no tools, the request seed, at most
12,288 completion tokens, and the writer's request settings as an agent in the main study (harness/models.json; for the two writers
that are not agents, amendment 4's harness/models-added.json; both checked against their frozen digests), sent as harness/agent.py's
chat() sends them: reasoning_effort, chat_template_kwargs. No sampling field is sent, so the server samples with the model's
generation configuration (vLLM 0.32.0, started with --generation-config auto, takes every sampling field a request leaves out from
the model's generation_config.json).

Before the first request: the server must serve the writer's model, and every prompt plus 12,288 tokens must fit the server's context
length (counted by the server's /tokenize with the writer's chat-template arguments; if the server cannot count, bounded by the
prompt's UTF-8 bytes plus 512 tokens of chat template). vLLM 0.32.0 does not refuse a request that does not fit: it shortens the
completion limit, so this check is the only guard. Nothing is sent if a check fails.

Failures. A transport failure (no chat completion came back: a connection error, a timeout, a server crash, an HTTP 5xx or another
status that is not 4xx, an HTTP 200 whose body is not a chat completion) is sent again with the same body, at most three times over
all runs, counting the original send. Every attempt is logged. An interrupted send counts toward that limit. The third transport
failure produces a "no answer" marker. The first HTTP 4xx stops the writer and leaves an immutable rejected-once raw record.
After the cause has been investigated and recorded, --resend-rejected retries the identical request. A second 4xx closes it
as "rejected". A complete reply is never sent again. A stopped server leaves unsent requests for the next run.

Extraction, from the final answer, message.content (reasoning, in message.reasoning or reasoning_content, is never read):
  - a reply cut off at the token limit (finish_reason "length") is a version without code ("cut off"), whatever it contains;
  - otherwise the version is the last fenced code block that defines a top-level function second, or, if no block does, the last
    fenced block. A block defines second if the module body of its ast has a function definition (def) named second; for a block
    that does not parse, if a line starts with "def second(" (column 0);
  - an answer without a fenced block is a version without code ("no code").
The raw file records the rule that applied and, for every block, whether it defines second and how that was decided. Fences follow
CommonMark at the top level: a line of at least three backticks or tildes indented by at most three spaces opens a block (a backtick
fence's info string has no backtick), a line of the same character at least as long, indented by at most three spaces and followed
only by spaces, closes it, and a block that is never closed runs to the end of the text; up to the opening fence's indentation is
removed from each content line. Nothing is repaired.

Output (another session's evaluation reads exactly this layout; <writer> is the model's short name). Every request ends with a raw
file and one version file:
  <out>/raw/<fid>/<writer>/s<seed>.json      the request body, the attempts with their times, the outcome ("reply", "rejected", "no
                                             answer"), for a reply the full response (content, reasoning, usage, finish reason,
                                             model), for a rejection the server's reply, and the extraction
  <out>/<fid>/<writer>/s<seed>.py            the extracted module, or
  <out>/<fid>/<writer>/s<seed>.nocode        a version without code: small JSON {fid, writer, seed, reason, detail}, reason one of
                                             "no code", "cut off", "rejected", "no answer"
  <out>/attempts-<writer>.jsonl              every attempt of every run (two rows each: sent, ended)
  <out>/SHA256SUMS-<writer>.txt              digests of all of the writer's files above, rewritten at the end of every run
  <log-dir>/summary-<writer>-<time>.json     one per run: checks, settings, counts by kind of version, finish reasons, what is left
A file is never overwritten: a raw file is linked into place only if absent, and a version file that exists must equal the one made
again from its raw file.

Resumable: a request whose raw file exists is not sent; a missing version file is made again from its raw file.
Exit status: 0 every request has its raw and version file; 3 some have not (the summary says which and why); 2 a check failed and
nothing was sent.

Usage: python3 harness/write_versions.py --writer NAME [--base-url http://127.0.0.1:8000/v1] [--families F01,F02,...]
           [--seeds 0-4] [--concurrency 8] [--out amend5/versions] [--log-dir amend5/box-out/writers] [--timeout 3600]
           [--count-pending]
"""
import argparse, ast, collections, datetime, fcntl, hashlib, http.client, json, os, re, sys, threading, time, urllib.error
import urllib.request, warnings
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
AMEND5 = os.path.dirname(HERE)
SPECS = os.path.join(AMEND5, 'blind', 'specs')
PROMPT_HEAD = os.path.join(HERE, 'writer_prompt.txt')
FAMILIES = ('F01', 'F02', 'F03', 'F04', 'F11', 'F16', 'F17', 'F23', 'F24', 'F25', 'F29', 'F30', 'F31', 'F32', 'F33', 'F34', 'F35',
            'F36', 'F37')
WRITERS = ('gpt-oss-120b', 'qwen3.6-35b-a3b', 'gemma-4-26b-a4b', 'qwen3.6-27b', 'gemma-4-31b')
# the request settings, relative to the main capsule, at the digests frozen in its MANIFEST-SHA256.txt and in AMEND4-SHA256.txt
SETTINGS = (('harness/models.json', 'f8e812f4ae9b58d2e12baaf1ab19e84ea6447c6e7d199ca524d355da57876bdf'),
            ('amend4/harness/models-added.json', '50b533b156451be0ee3cf475558ae20d761feee97fa1053515d3a3dde27b823a'))
NEVER_SENT = {'temperature', 'top_p', 'top_k', 'min_p', 'repetition_penalty', 'presence_penalty', 'frequency_penalty', 'tools',
              'tool_choice', 'max_completion_tokens', 'n', 'stop'}
MAX_TOKENS = 12288
MAX_SENDS = 3                      # total transport attempts across restarts
TEMPLATE_ALLOWANCE = 512           # chat-template tokens around the prompt, for the bound used when the server cannot count
TRANSPORT = (OSError, http.client.HTTPException)        # no HTTP reply (urllib.error.URLError and timeouts are OSErrors)
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))     # the server is local: never through a proxy
OPEN_FENCE = re.compile(r'( {0,3})(`{3,}|~{3,})(.*)')
CLOSE_FENCE = re.compile(r' {0,3}(`{3,}|~{3,})[ \t]*')
DEF_SECOND = re.compile(r'^def second\(', re.M)
RULE_DEFINES, RULE_LAST = 'last block defining second', 'last block (no block defines second)'


class Check(Exception):
    pass


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def read_bytes(path):
    with open(path, 'rb') as f:
        return f.read()


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def http(url, body=None, timeout=60):
    """(status, body bytes) of a GET, or of a POST of a JSON body; raises a TRANSPORT error when no HTTP reply arrives."""
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'} if data is not None else {})
    try:
        with OPENER.open(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        try:
            return e.code, e.read()
        finally:
            e.close()


def message_of(resp):
    """choices[0].message of a chat-completions response, or None if the response has none."""
    try:
        msg = resp['choices'][0]['message']
    except (KeyError, IndexError, TypeError):
        return None
    return msg if isinstance(msg, dict) else None


def server_reply(raw):
    """The body of an error reply as JSON if it is JSON, else as text."""
    try:
        return json.loads(raw)
    except ValueError:
        return raw[:4000].decode('utf-8', 'replace')


def settings(capsule, writer):
    """The served model name and the request settings of a writer, from the frozen settings files."""
    cfg = {}
    for rel, digest in SETTINGS:
        path = os.path.join(capsule, rel)
        if not os.path.exists(path):
            raise Check(f'{path} is missing (give --capsule)')
        data = read_bytes(path)
        if sha256(data) != digest:
            raise Check(f'{path} is not the frozen version (sha256 {sha256(data)}, frozen {digest})')
        cfg.update(json.loads(data))
    return cfg[writer]['served'], cfg[writer].get('extra', {})


def prompt_head():
    head = read_bytes(PROMPT_HEAD).decode('utf-8')
    if not (head.endswith('\n\n') and head.count('\n') == 2 and head.strip()):
        raise Check(f'{PROMPT_HEAD} must hold one line followed by one blank line')
    return head


def request_body(served, extra, text, seed):
    body = dict(model=served, messages=[{'role': 'user', 'content': text}], max_tokens=MAX_TOKENS, seed=seed)
    body.update(extra)
    if set(body) & NEVER_SENT:
        raise Check(f'the writer settings would send {sorted(set(body) & NEVER_SENT)}')
    return body


def fenced_blocks(text):
    """The fenced code blocks of a Markdown text (rules in the module docstring), in order."""
    lines = re.split(r'\r\n|\r|\n', text)
    if lines and lines[-1] == '':
        lines.pop()                                    # the text ends with a line ending
    blocks, i = [], 0
    while i < len(lines):
        m = OPEN_FENCE.fullmatch(lines[i])
        if not m or (m.group(2)[0] == '`' and '`' in m.group(3)):
            i += 1
            continue
        indent, fence, j, body = len(m.group(1)), m.group(2), i + 1, []
        while j < len(lines):
            c = CLOSE_FENCE.fullmatch(lines[j])
            if c and c.group(1)[0] == fence[0] and len(c.group(1)) >= len(fence):
                break
            line = lines[j]
            body.append(line[min(indent, len(line) - len(line.lstrip(' '))):])
            j += 1
        closed = j < len(lines)
        blocks.append(dict(info=m.group(3).strip(), first_line=i + 1, last_line=j + 1 if closed else len(lines), closed=closed,
                           code=''.join(line + '\n' for line in body)))
        i = j + 1
    return blocks


def defines_second(code):
    """(whether the block defines a top-level function second, how that was decided: 'ast' or, if it does not parse, 'regex')."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            tree = ast.parse(code)
    except Exception:                                  # SyntaxError, or ValueError for a null byte, or a parser limit
        return bool(DEF_SECOND.search(code)), 'regex'
    return any(isinstance(n, ast.FunctionDef) and n.name == 'second' for n in tree.body), 'ast'


def version_of(rec):
    """(suffix, bytes, extraction record) of the version file made from a raw record (rules in the module docstring)."""
    def nocode(reason, detail, **info):
        marker = dict(fid=rec['fid'], writer=rec['writer'], seed=rec['seed'], reason=reason, detail=detail[:300])
        return '.nocode', (json.dumps(marker, sort_keys=True) + '\n').encode(), dict(rule=reason, taken=None, **info)

    outcome = rec.get('outcome', 'reply')
    if outcome == 'rejected':
        r = rec.get('server_reply')
        err = (r.get('error') if isinstance(r, dict) and isinstance(r.get('error'), dict) else r) if r is not None else ''
        msg = err.get('message', json.dumps(err)) if isinstance(err, dict) else str(err)
        return nocode('rejected', f"rejected again when sent once more: HTTP {rec.get('http_status')}: {msg}")
    if outcome == 'no answer':
        last = rec['attempts'][-1] if rec.get('attempts') else {}
        return nocode('no answer', f"{len(rec.get('attempts') or [])} sends without a reply; the last: {last.get('error')}")
    content = rec.get('content')
    text = content if isinstance(content, str) else ''
    blocks = fenced_blocks(text)
    for b in blocks:
        b['defines_second'], b['decided_by'] = defines_second(b['code'])
    listing = [{k: b[k] for k in ('info', 'first_line', 'last_line', 'closed', 'defines_second', 'decided_by')} for b in blocks]
    if rec.get('finish_reason') == 'length':
        n = (rec.get('usage') or {}).get('completion_tokens')
        return nocode('cut off', f'finish_reason "length" after {n} completion tokens; {len(blocks)} fenced blocks not read', blocks=listing)
    if not blocks:
        return nocode('no code', f'no fenced code block in the final answer ({len(text)} characters)', blocks=listing)
    defining = [k for k, b in enumerate(blocks) if b['defines_second']]
    taken = defining[-1] if defining else len(blocks) - 1
    return '.py', blocks[taken]['code'].encode('utf-8', 'surrogatepass'), dict(rule=RULE_DEFINES if defining else RULE_LAST,
                                                                               taken=taken, blocks=listing)


def raw_path(out, fid, writer, seed):
    return os.path.join(out, 'raw', fid, writer, f's{seed}.json')


def pending_path(out, fid, writer, seed):
    """The raw record of a first rejection, kept unchanged; the request is pending until it is sent once more."""
    return os.path.join(out, 'raw', fid, writer, f's{seed}.rejected-once.json')


def version_path(out, fid, writer, seed, suffix):
    return os.path.join(out, fid, writer, f's{seed}{suffix}')


def write_new(path, data):
    """Write a file that must not exist: under a temporary name beside it, then linked into place (atomic; fails if it exists)."""
    d = os.path.dirname(path)
    os.makedirs(d, exist_ok=True)
    tmp = os.path.join(d, f'.{os.path.basename(path)}.{os.getpid()}.{threading.get_ident()}.tmp')
    with open(tmp, 'wb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    try:
        os.link(tmp, path)
    except FileExistsError:
        os.unlink(tmp)
        raise
    except OSError:                                    # a file system without hard links
        if os.path.exists(path):
            os.unlink(tmp)
            raise FileExistsError(path)
        os.replace(tmp, path)
        return
    os.unlink(tmp)


def ensure_version(out, rec):
    """Make the version file of a raw record if it is missing; 'made' or 'kept'. A version file that differs stops the run."""
    suffix, data, info = version_of(rec)
    want = version_path(out, rec['fid'], rec['writer'], rec['seed'], suffix)
    other = version_path(out, rec['fid'], rec['writer'], rec['seed'], '.nocode' if suffix == '.py' else '.py')
    if os.path.exists(other):
        raise Check(f'{other} exists, but its raw file gives {os.path.basename(want)}')
    if (rec.get('extraction') or {}).get('sha256') not in (None, sha256(data)):
        raise Check(f'the version made again from {raw_path(out, rec["fid"], rec["writer"], rec["seed"])} differs from the recorded one')
    if os.path.exists(want):
        if read_bytes(want) != data:
            raise Check(f'{want} differs from the version made from its raw file')
        return 'kept'
    write_new(want, data)
    return 'made'


class Ledger:
    """Every attempt of the writer's requests over all runs: a 'sent' row before each send and an 'ended' row after it (for a reply
    or a rejection, after its raw file is written). An attempt without an ended row (a stopped run) counts as a transport failure."""

    def __init__(self, path):
        self.path, self.lock, self.rows = path, threading.Lock(), collections.defaultdict(list)
        if os.path.exists(path):
            with open(path) as f:
                for n, line in enumerate(f, 1):
                    try:
                        r = json.loads(line)
                    except ValueError:
                        raise Check(f'{path} line {n} is not JSON; look at it before running again')
                    self.rows[(r['fid'], r['seed'])].append(r)

    def add(self, **row):
        with self.lock:
            self.rows[(row['fid'], row['seed'])].append(row)
            with open(self.path, 'a') as f:
                f.write(json.dumps(row) + '\n')
                f.flush()
                os.fsync(f.fileno())

    def attempts(self, fid, seed):
        with self.lock:
            rows = list(self.rows[(fid, seed)])
        merged = {}
        for r in rows:
            merged.setdefault(r['attempt'], {}).update({k: v for k, v in r.items() if k not in ('writer', 'fid', 'seed', 'event')})
        return [merged[k] for k in sorted(merged)]

    def transport_failures(self, fid, seed):
        return sum(1 for x in self.attempts(fid, seed) if x.get('outcome') not in ('reply', 'rejected'))


class Writer:
    """One writer's requests: the settings, the prompts, the attempt ledger and the files."""

    def __init__(self, a, served, extra, texts, ledger):
        self.a, self.served, self.extra, self.texts, self.ledger = a, served, extra, texts, ledger
        self.url = a.base_url + '/chat/completions'
        self.head_sha = sha256(read_bytes(PROMPT_HEAD))
        self.max_model_len = None
        self.stop = threading.Event()
        self.rejections = []                           # this run's rejections, for the status line

    def body(self, fid, seed):
        return request_body(self.served, self.extra, self.texts[fid], seed)

    def save(self, rec):
        """The extraction recorded, the raw file written (never over an existing one); the version file follows."""
        suffix, data, info = version_of(rec)
        info.update(file=os.path.relpath(version_path(self.a.out, rec['fid'], rec['writer'], rec['seed'], suffix), self.a.out),
                    sha256=sha256(data), python=sys.version.split()[0])
        prompt_tokens = (rec.get('usage') or {}).get('prompt_tokens')
        if isinstance(prompt_tokens, int) and self.max_model_len:
            info['completion_limit'] = min(MAX_TOKENS, self.max_model_len - prompt_tokens)
        rec['extraction'] = info
        write_new(raw_path(self.a.out, rec['fid'], rec['writer'], rec['seed']), json.dumps(rec, indent=1).encode())
        return rec

    def record(self, fid, seed, attempts, outcome, **fields):
        last = attempts[-1] if attempts else {}
        return dict(fid=fid, writer=self.a.writer, seed=seed, served=self.served, url=self.url, request=self.body(fid, seed),
                    prompt_sha256=sha256(self.texts[fid].encode('utf-8')), prompt_head_sha256=self.head_sha,
                    spec_sha256=sha256(read_bytes(os.path.join(SPECS, fid + '.md'))), outcome=outcome, sent=last.get('sent'),
                    received=last.get('ended'), seconds=last.get('seconds'), attempts=attempts, **fields)

    def first_rejection(self, fid, seed):
        """What the final raw record says of a first rejection: its kept file, that file's digest, the status and server reply."""
        pp = pending_path(self.a.out, fid, self.a.writer, seed)
        if not os.path.exists(pp):
            return {}
        data = read_bytes(pp)
        first = json.loads(data)
        return dict(first_rejection=dict(file=os.path.relpath(pp, self.a.out), sha256=sha256(data), http_status=first.get('http_status'),
                                         server_reply=first.get('server_reply')))

    def close_no_answer(self, fid, seed):
        rec = self.save(self.record(fid, seed, self.ledger.attempts(fid, seed), 'no answer', http_status=None,
                                    **self.first_rejection(fid, seed)))
        ensure_version(self.a.out, rec)
        return f'no answer after {MAX_SENDS} sends', rec

    def plan(self, make=True):
        """(fresh requests to send, requests rejected once and waiting to be sent once more, the state of the others). Unless
        counting only: missing version files are made again from their raw files, and requests whose sends are used up are closed
        ("no answer")."""
        a, jobs, pending, state = self.a, [], [], {}
        for seed in a.seeds:
            for fid in a.families:
                rp, pp = raw_path(a.out, fid, a.writer, seed), pending_path(a.out, fid, a.writer, seed)
                atts = self.ledger.attempts(fid, seed)
                if os.path.exists(rp):
                    if make:
                        try:
                            rec = json.loads(read_bytes(rp))
                        except ValueError:
                            raise Check(f'{rp} is not JSON; look at it before running again')
                        state[(fid, seed)] = 'closed before' if ensure_version(a.out, rec) == 'kept' else 'closed before, version made again'
                    else:
                        state[(fid, seed)] = 'closed before'
                elif any(x.get('outcome') == 'reply' for x in atts):
                    state[(fid, seed)] = 'a reply is logged but its raw file is missing: never sent again'
                elif self.ledger.transport_failures(fid, seed) >= MAX_SENDS:
                    state[(fid, seed)] = self.close_no_answer(fid, seed)[0] if make else 'no answer (to be closed)'
                elif os.path.exists(pp):
                    first = json.loads(read_bytes(pp))
                    if first.get('request') != self.body(fid, seed):
                        raise Check(f'{pp}: the pending request body differs from this run')
                    pending.append((fid, seed))
                    state[(fid, seed)] = 'rejected once: to be sent once more'
                elif any(x.get('outcome') == 'rejected' for x in atts):
                    state[(fid, seed)] = 'a rejection is logged but its raw file is missing: never sent again'
                else:
                    jobs.append((fid, seed))
        return jobs, pending, state

    def one(self, fid, seed):
        a, ledger = self.a, self.ledger
        body, waits = self.body(fid, seed), 0
        while True:
            if self.stop.is_set():
                return 'not sent: the run stopped', None
            if ledger.transport_failures(fid, seed) >= MAX_SENDS:
                return self.close_no_answer(fid, seed)
            row = dict(writer=a.writer, fid=fid, seed=seed, attempt=len(ledger.attempts(fid, seed)) + 1, sent=now())
            ledger.add(event='sent', **row)
            t, resp, raw, end = time.monotonic(), None, b'', {}
            try:
                status, raw = http(self.url, body, a.timeout)
            except TRANSPORT as e:
                end = dict(outcome='transport', error=f'{type(e).__name__}: {e}'[:300])
            else:
                end['http_status'] = status
                if status == 200:
                    try:
                        resp = json.loads(raw)
                    except ValueError:
                        resp = None
                    if message_of(resp) is None:       # the chat completion did not arrive
                        end.update(outcome='transport', error='HTTP 200 without a chat completion: ' + raw[:200].decode('utf-8', 'replace'))
                    else:
                        end['outcome'] = 'reply'
                elif 400 <= status < 500:
                    end.update(outcome='rejected', error=f'HTTP {status}: ' + raw[:300].decode('utf-8', 'replace'))
                else:
                    end.update(outcome='transport', error=f'HTTP {status}: ' + raw[:300].decode('utf-8', 'replace'))
            row.update(ended=now(), seconds=round(time.monotonic() - t, 3), **end)
            if end['outcome'] in ('reply', 'rejected'):
                attempts = ledger.attempts(fid, seed)
                attempts[-1].update({k: v for k, v in row.items() if k not in ('writer', 'fid', 'seed')})
                first = self.first_rejection(fid, seed)
                if end['outcome'] == 'reply':
                    msg, choice = message_of(resp), resp['choices'][0]
                    rec = self.record(fid, seed, attempts, 'reply', http_status=200, model=resp.get('model'),
                                      finish_reason=choice.get('finish_reason'), content=msg.get('content'),
                                      reasoning=msg['reasoning'] if msg.get('reasoning') is not None else msg.get('reasoning_content'),
                                      usage=resp.get('usage'), response=resp, **first)
                elif not first:                        # a first rejection: kept, pending a resend; no version yet
                    rec = self.record(fid, seed, attempts, 'rejected once', http_status=status, server_reply=server_reply(raw),
                                      status='pending: sent once more, with the same body, after the cause is corrected')
                    write_new(pending_path(a.out, fid, a.writer, seed), json.dumps(rec, indent=1).encode())
                    ledger.add(event='ended', **row)
                    self.stop.set()
                    self.rejections.append(f'{fid} s{seed} rejected once ({end["error"][:160]})')
                    return f'rejected once ({end["error"][:120]}): pending a resend; the run stopped', None
                else:                                  # rejected again on the resend: a version without code
                    rec = self.record(fid, seed, attempts, 'rejected', http_status=status, server_reply=server_reply(raw), **first)
                self.save(rec)
                ledger.add(event='ended', **row)
                ensure_version(a.out, rec)
                if end['outcome'] == 'rejected':
                    self.stop.set()
                    self.rejections.append(f'{fid} s{seed} rejected again on its resend, closed as "rejected" ({end["error"][:160]})')
                    return f'rejected again ({end["error"][:120]}): closed; the run stopped', rec
                return 'answered', rec
            ledger.add(event='ended', **row)
            if ledger.transport_failures(fid, seed) >= MAX_SENDS:
                return self.close_no_answer(fid, seed)
            try:
                alive = http(a.base_url + '/models', timeout=10)[0] == 200
            except TRANSPORT:
                alive = False
            if not alive:
                self.stop.set()
                return f'not sent again: the server stopped answering ({end["error"][:120]}); the run stopped', None
            waits += 1
            if self.stop.wait(a.retry_wait * 2 ** (waits - 1)):
                return 'not sent again: the run stopped', None

    def run(self, jobs, state, first=None):
        """Send the jobs; with first, that job alone before the others (the first resend of a rejected request, so that a setting
        still refused closes one request, not as many as run at once)."""
        t0, recs, k = time.monotonic(), [], 0
        for batch in ([first], [j for j in jobs if j != first]) if first else (jobs,):
            with ThreadPoolExecutor(max_workers=self.a.concurrency) as ex:
                futs = {ex.submit(self.one, fid, seed): (fid, seed) for fid, seed in batch}
                for fut in as_completed(futs):
                    fid, seed = futs[fut]
                    try:
                        st, rec = fut.result()
                    except Exception as e:             # a local failure (disk, a version file that differs): stop the run
                        self.stop.set()
                        st, rec = f'failed here: {type(e).__name__}: {e}'[:300], None
                    state[(fid, seed)] = st
                    k += 1
                    line = f'[{k}/{len(jobs)} {time.monotonic() - t0:6.0f}s] {fid} s{seed}: {st}'
                    if rec:
                        recs.append(rec)
                        x = rec['extraction']
                        line += (f" -> {x['file'].rsplit('/', 1)[1]} ({x['rule']}) finish={rec.get('finish_reason')} "
                                 f"completion_tokens={(rec.get('usage') or {}).get('completion_tokens')} sends={len(rec['attempts'])}")
                    print(line, flush=True)
        return recs


def preflight(a, served, extra, texts):
    """The server serves the writer, and every prompt plus the completion limit fits its context length."""
    try:
        st, b = http(a.base_url + '/models', timeout=30)
    except TRANSPORT as e:
        raise Check(f'the server does not answer at {a.base_url}/models: {e}')
    cards = json.loads(b).get('data', []) if st == 200 else []
    card = next((c for c in cards if c.get('id') == served), None)
    if card is None:
        raise Check(f'the server does not serve {served} (HTTP {st}; it serves {[c.get("id") for c in cards]})')
    root = a.base_url[:-3] if a.base_url.endswith('/v1') else a.base_url
    counts, max_len, how = {}, card.get('max_model_len'), 'the server\'s /tokenize with the writer\'s chat-template arguments'
    for fid, text in texts.items():
        req = dict(model=served, messages=[{'role': 'user', 'content': text}])
        if 'chat_template_kwargs' in extra:
            req['chat_template_kwargs'] = extra['chat_template_kwargs']
        try:
            st, b = http(root + '/tokenize', req, timeout=60)
            r = json.loads(b) if st == 200 else {}
        except TRANSPORT + (ValueError,):
            r = {}
        if not isinstance(r.get('count'), int):
            counts, how = {f: len(t.encode('utf-8')) + TEMPLATE_ALLOWANCE for f, t in texts.items()}, \
                f'a bound: UTF-8 bytes of the prompt + {TEMPLATE_ALLOWANCE} (the server did not count)'
            break
        counts[fid] = r['count']
        max_len = r.get('max_model_len', max_len)
    if not isinstance(max_len, int):
        raise Check('the server does not tell its context length (max_model_len)')
    over = {f: n for f, n in counts.items() if n + MAX_TOKENS > max_len}
    if over:
        raise Check(f'prompt + {MAX_TOKENS} completion tokens exceed the context length {max_len} for {over} (counted by {how})')
    longest = max(counts, key=counts.get)
    return dict(model_card=card, max_model_len=max_len, prompt_tokens=counts, counted_by=how, longest=[longest, counts[longest]],
                completion_limit=MAX_TOKENS, room_left=max_len - counts[longest] - MAX_TOKENS)


def write_sums(out, writer):
    files = [os.path.join(out, f'attempts-{writer}.jsonl')] if os.path.exists(os.path.join(out, f'attempts-{writer}.jsonl')) else []
    for top in (os.path.join(out, 'raw'), out):
        for fid in FAMILIES:
            d = os.path.join(top, fid, writer)
            if os.path.isdir(d):
                files += [os.path.join(d, n) for n in os.listdir(d) if not n.startswith('.') and os.path.isfile(os.path.join(d, n))]
    rel = sorted(os.path.relpath(p, out) for p in files)
    path = os.path.join(out, f'SHA256SUMS-{writer}.txt')
    tmp = os.path.join(out, f'.SHA256SUMS-{writer}.txt.tmp')
    with open(tmp, 'w') as f:
        f.write(''.join(f'{sha256(read_bytes(os.path.join(out, r)))}  {r}\n' for r in rel))
    os.replace(tmp, path)
    return path, len(rel)


def kinds(out, writer, families, seeds):
    """Counts of the writer's version files: modules and versions without code by reason."""
    c = collections.Counter()
    for fid in families:
        for seed in seeds:
            if os.path.exists(version_path(out, fid, writer, seed, '.py')):
                c['module'] += 1
            elif os.path.exists(version_path(out, fid, writer, seed, '.nocode')):
                try:
                    c['no code: ' + json.loads(read_bytes(version_path(out, fid, writer, seed, '.nocode')))['reason']] += 1
                except (ValueError, KeyError):
                    c['no code: unreadable marker'] += 1
    return dict(c)


def main():
    ap = argparse.ArgumentParser(description='Step E of amendment 5: one served writer writes second versions (see the module docstring).')
    ap.add_argument('--writer', required=True, choices=WRITERS)
    ap.add_argument('--base-url', default='http://127.0.0.1:8000/v1')
    ap.add_argument('--families', default=','.join(FAMILIES))
    ap.add_argument('--seeds', default='0-4', help='"0-4" or "0,1,2"')
    ap.add_argument('--concurrency', type=int, default=8)
    ap.add_argument('--out', default=os.path.join(AMEND5, 'versions'))
    ap.add_argument('--log-dir', default='', help='default: box-out/writers beside the out directory')
    ap.add_argument('--timeout', type=float, default=3600, help='seconds to wait for one reply')
    ap.add_argument('--retry-wait', type=float, default=15, help='seconds before the first re-send; doubled for each next one')
    ap.add_argument('--capsule', default=os.path.dirname(AMEND5), help='the main capsule, which holds the settings files')
    ap.add_argument('--count-pending', action='store_true', help='print how many requests a run would send, and exit')
    ap.add_argument('--reconcile-only', action='store_true',
                    help='verify or reconstruct existing outputs and their digests without a model server')
    ap.add_argument('--resend-rejected', action='store_true',
                    help='send each request rejected once (HTTP 4xx) once more; give it only after the cause is found and corrected')
    a = ap.parse_args()
    a.base_url = a.base_url.rstrip('/')
    a.families = [f for f in a.families.split(',') if f]
    if not a.families or set(a.families) - set(FAMILIES) or len(set(a.families)) < len(a.families):
        ap.error(f'families must be distinct names among {FAMILIES}')
    try:
        lo, _, hi = a.seeds.partition('-')
        a.seeds = list(range(int(lo), int(hi) + 1)) if hi else [int(s) for s in a.seeds.split(',')]
    except ValueError:
        ap.error('seeds: "0-4" or "0,1,2"')
    if not a.seeds or len(set(a.seeds)) < len(a.seeds) or set(a.seeds) - set(range(5)) or a.concurrency < 1:
        ap.error('use distinct study seeds 0 to 4 and a positive concurrency')
    a.out = os.path.abspath(a.out)
    a.log_dir = os.path.abspath(a.log_dir or os.path.join(os.path.dirname(a.out), 'box-out', 'writers'))
    os.makedirs(a.out, exist_ok=True)
    os.makedirs(a.log_dir, exist_ok=True)
    lock = open(os.path.join(a.out, f'.write_versions-{a.writer}.lock'), 'w')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit(f'another run for {a.writer} is writing into {a.out}')
    started = now()
    summary = dict(writer=a.writer, started=started, base_url=a.base_url, out=a.out, families=a.families, seeds=a.seeds,
                   concurrency=a.concurrency, timeout_s=a.timeout, python=sys.version.split()[0], script_sha256=sha256(read_bytes(__file__)))
    sent_any, recs, state = False, [], {}
    try:
        served, extra = settings(a.capsule, a.writer)
        head = prompt_head()
        texts = {fid: head + read_bytes(os.path.join(SPECS, fid + '.md')).decode('utf-8') for fid in a.families}
        w = Writer(a, served, extra, texts, Ledger(os.path.join(a.out, f'attempts-{a.writer}.jsonl')))
        fresh, pending, state = w.plan(make=not a.count_pending)
        jobs = pending + fresh
        if a.count_pending:
            print(len(jobs))
            return 0
        if a.reconcile_only:
            unresolved = [msg for msg in state.values() if 'raw file is missing' in msg]
            if unresolved:
                raise Check(unresolved[0])
            write_sums(a.out, a.writer)
            return 0
        if pending and not a.resend_rejected:
            raise Check('A previous HTTP 4xx stopped this writer. Investigate the cause, record the deviation, '
                        'then resume with --resend-rejected. No pending or fresh requests were sent.')
        summary.update(served=served, extra=extra, max_tokens=MAX_TOKENS, prompt_head_sha256=sha256(head.encode()),
                       spec_sha256={f: sha256(read_bytes(os.path.join(SPECS, f + '.md'))) for f in a.families},
                       example_request=request_body(served, extra, '<prompt>', a.seeds[0]))
        print(f'{a.writer} ({served}): {len(jobs)} requests to send, {len(state)} closed', flush=True)
        if jobs:
            summary['preflight'] = pre = preflight(a, served, extra, texts)
            w.max_model_len = pre['max_model_len']
            print(f"checks passed: {served} is served; longest prompt {pre['longest'][0]} at {pre['longest'][1]} tokens + "
                  f"{MAX_TOKENS} <= {pre['max_model_len']} (counted by {pre['counted_by']})", flush=True)
            sent_any = True
            recs = w.run(jobs, state, first=pending[0] if pending else None)
            if w.rejections:
                summary['http_rejections'] = w.rejections
                print('HTTP 4xx stopped the writer. Investigate the cause and record any setting change before resuming.',
                      flush=True)
    except Check as e:
        print('CHECK FAILED:', e, flush=True)
        if a.count_pending:
            return 2
        summary['check_failed'] = str(e)
    left = {f'{fid} s{seed}': state.get((fid, seed), 'not planned') for seed in a.seeds for fid in a.families
            if not (os.path.exists(raw_path(a.out, fid, a.writer, seed))
                    and any(os.path.exists(version_path(a.out, fid, a.writer, seed, s)) for s in ('.py', '.nocode')))}
    sums, n_files = write_sums(a.out, a.writer)
    usage = collections.Counter()
    for r in recs:
        usage.update({k: v for k, v in (r.get('usage') or {}).items() if isinstance(v, int)})
    summary.update(ended=now(), complete=not left and 'check_failed' not in summary, left=left,
                   resend_rejected=a.resend_rejected,
                   states=dict(collections.Counter(state.values())), versions=kinds(a.out, a.writer, a.families, a.seeds),
                   this_run=dict(records=len(recs), rules=dict(collections.Counter(r['extraction']['rule'] for r in recs)),
                                 finish_reasons=dict(collections.Counter(r.get('finish_reason') for r in recs if r['outcome'] == 'reply')),
                                 usage=dict(usage)),
                   sha256sums=dict(file=os.path.relpath(sums, a.out), files=n_files))
    path = os.path.join(a.log_dir, f"summary-{a.writer}-{re.sub(r'[^0-9TZ]', '', started)}.json")
    with open(path, 'w') as f:
        json.dump(summary, f, indent=1, default=str)
    print(f"{a.writer}: {'complete' if summary['complete'] else f'{len(left)} requests without a version'}; versions "
          f"{summary['versions']}; {n_files} files in {os.path.basename(sums)}; summary {path}", flush=True)
    if 'check_failed' in summary and not sent_any:
        return 2
    return 0 if summary['complete'] else 3


if __name__ == '__main__':
    sys.exit(main())
