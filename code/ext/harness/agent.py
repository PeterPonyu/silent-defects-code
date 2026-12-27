"""Agent runs for the confirmatory study: one run = one task x library condition x arm x repeat, for one model.

Native tool calling through an OpenAI-compatible chat-completions server (vLLM). Tool results go back as tool-role messages; the model's
reasoning is passed back on later turns; nothing is truncated. The guard verdict and the second implementation's values are computed for
every library call and logged, but shown only in arm C and arm D respectively.

Usage: python agent.py --model NAME --models models.json --manifest manifest.jsonl --out runs/NAME.jsonl [--concurrency 32] [--only F01-U,...] [--limit N]
"""
import argparse, asyncio, json, os, random, sys, time, zlib, traceback

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
sys.path.insert(0, V3)
sys.path.insert(0, HERE)
import httpx
import families
from client import AsyncWorker
from calc import SPEC as CALC_SPEC, evaluate
from prompts import system_prompt

MAX_TOOL_CALLS, MAX_TURNS, MAX_REMINDERS = 20, 24, 3
SUBMIT = {'type': 'function', 'function': {
    'name': 'submit_decision',
    'description': 'Record your final answer. Call exactly once, at the end.',
    'parameters': {'type': 'object', 'properties': {
        'decision': {'type': 'string', 'enum': ['yes', 'no', 'withheld']},
        'value': {'type': ['number', 'null'], 'description': 'the value the question asks for'},
        'unit': {'type': 'string'},
        'doubted_outputs': {'type': 'array', 'items': {'type': 'string'}, 'description': 'names of library outputs you believe are wrong; empty if none'},
        'note': {'type': 'string', 'description': 'at most two sentences'}},
        'required': ['decision', 'value', 'unit', 'doubted_outputs'], 'additionalProperties': False}}}


def shown_result(arm, reply, second):
    if not reply.get('ok'):
        return {'error': reply.get('error')}
    s = {'values': reply['values'], 'units': reply.get('units', {})}
    if reply.get('warnings'):
        s['warnings'] = reply['warnings']
    if arm == 'C':
        g = reply.get('guard') or {}
        st = {'consistent': 'consistent', 'inconsistent': 'inconsistent', 'unclear': 'cause unclear'}.get(g.get('status'), 'not checked')
        cc = {'status': st, 'doubtful_outputs': g.get('implicated_outputs', []) if st == 'inconsistent' else []}
        if st == 'cause unclear':
            cc['possibly_affected'] = g.get('unclear_outputs', [])
        s['consistency_check'] = cc
    if arm == 'D':
        if second and second.get('ok') and any(v is not None for v in (second.get('values') or {}).values()):
            s['second_implementation'] = {'values': second['values']}
        else:
            s['second_implementation'] = None
            s['second_implementation_note'] = (second or {}).get('note') or (second or {}).get('error') or 'no second implementation for this request'
    return s


async def chat(http, cfg, messages, tools, seed):
    body = dict(model=cfg['served'], messages=messages, tools=tools, tool_choice='auto', max_tokens=cfg.get('max_tokens', 12000), seed=seed)
    body.update(cfg.get('extra', {}))
    last = None
    for attempt in range(4):
        try:
            r = await http.post(cfg['base_url'] + '/chat/completions', json=body, timeout=cfg.get('timeout', 1800))
            if r.status_code == 200:
                return r.json()
            last = f'HTTP {r.status_code}: {r.text[:500]}'
            if r.status_code == 400:
                break                                   # context length or request error: not retried
        except Exception as e:
            last = f'{type(e).__name__}: {e}'[:300]
        await asyncio.sleep(5 * 2 ** attempt + random.random())
    raise RuntimeError(last)


async def run_one(spec, cfg, http, mods):
    mod = mods[spec['family']]
    task = next(t for t in mod.TASKS if t['id'] == spec['task'])
    arm = spec['arm']
    lib = await AsyncWorker.start(spec['family'], spec['env'])
    sec = await AsyncWorker.start(spec['family'], cfg.get('ref_env', 'REF'), mode='second')
    tools = mod.TOOLS + [CALC_SPEC, SUBMIT]
    lib_names = {t['function']['name'] for t in mod.TOOLS}
    messages = [{'role': 'system', 'content': system_prompt(arm)}, {'role': 'user', 'content': task['prompt']}]
    rec = dict(spec, model=cfg['name'], served=cfg['served'], started=time.time(), calls=[], turns=[], final=None, reminders=0, cut_off=0,
               malformed=0, budget_refusals=0, error=None)
    n_calls = 0
    try:
        for turn in range(MAX_TURNS):
            resp = await chat(http, cfg, messages, tools, spec['seed'] + turn)
            ch = resp['choices'][0]
            msg = ch['message']
            reasoning = msg.get('reasoning') or msg.get('reasoning_content')
            tcs = msg.get('tool_calls') or []
            rec['turns'].append(dict(finish_reason=ch.get('finish_reason'), usage=resp.get('usage'), api_model=resp.get('model'),
                                     content=msg.get('content'), reasoning=reasoning, tool_calls=tcs))
            am = {'role': 'assistant', 'content': msg.get('content')}
            if tcs:
                am['tool_calls'] = tcs
            if reasoning and cfg.get('pass_reasoning', True):
                am[cfg.get('reasoning_key', 'reasoning')] = reasoning
            messages.append(am)
            if ch.get('finish_reason') == 'length':
                rec['cut_off'] += 1
            if not tcs:
                rec['reminders'] += 1
                if rec['reminders'] > MAX_REMINDERS:
                    break
                messages.append({'role': 'user', 'content': 'Please finish by calling submit_decision with your answer.'})
                continue
            done = False
            for tc in tcs:
                fn = tc.get('function', {})
                name, raw = fn.get('name'), fn.get('arguments') or '{}'
                try:
                    args = json.loads(raw) if isinstance(raw, str) else raw
                    if not isinstance(args, dict):
                        raise ValueError('arguments must be an object')
                except Exception:
                    rec['malformed'] += 1
                    messages.append({'role': 'tool', 'tool_call_id': tc.get('id'), 'content': json.dumps({'error': 'arguments were not valid JSON'})})
                    n_calls += 1
                    continue
                if name == 'submit_decision':
                    rec['final'] = args
                    done = True
                    break
                if n_calls >= MAX_TOOL_CALLS:
                    rec['budget_refusals'] += 1
                    out = {'error': 'tool-call budget exhausted; call submit_decision now'}
                elif name == 'calculator':
                    n_calls += 1
                    out = evaluate(args.get('expression'))
                    rec['calls'].append(dict(name=name, args=args, result=out))
                elif name in lib_names:
                    n_calls += 1
                    reply = await lib.call(name, args, guard=True)
                    second = await sec.call(name, args)
                    out = shown_result(arm, reply, second)
                    rec['calls'].append(dict(name=name, args=args, reply=reply, second=second, shown=out))
                else:
                    rec['malformed'] += 1
                    n_calls += 1
                    out = {'error': f'unknown tool {name}'}
                messages.append({'role': 'tool', 'tool_call_id': tc.get('id'), 'content': json.dumps(out)})
            if done:
                break
    except Exception as e:
        rec['error'] = f'{type(e).__name__}: {e}'[:500]
        rec['traceback'] = traceback.format_exc()[-1500:]
    finally:
        await lib.close()
        await sec.close()
    rec['n_tool_calls'] = n_calls
    rec['n_turns'] = len(rec['turns'])
    rec['seconds'] = round(time.time() - rec['started'], 1)
    rec['messages'] = messages
    u = [t.get('usage') or {} for t in rec['turns']]
    rec['prompt_tokens'] = sum(x.get('prompt_tokens', 0) for x in u)
    rec['completion_tokens'] = sum(x.get('completion_tokens', 0) for x in u)
    return rec


async def main_async(a):
    cfgs = json.load(open(a.models))
    cfg = dict(cfgs[a.model], name=a.model)
    mods = families.load(dev=a.dev)
    specs = [json.loads(l) for l in open(a.manifest)]
    if a.only:
        keep = set(a.only.split(','))
        specs = [s for s in specs if s['task'] in keep or s['family'] in keep]
    done = set()
    if os.path.exists(a.out):
        for line in open(a.out):
            r = json.loads(line)
            if not r.get('error'):
                done.add(r['run_key'])
    specs = [s for s in specs if s['run_key'] not in done]
    if a.limit:
        specs = specs[:a.limit]
    random.Random(20261116).shuffle(specs)                 # interleave tasks and arms so throughput does not depend on order
    print(f'{len(specs)} runs to do ({len(done)} already done) for {a.model}', flush=True)
    sem = asyncio.Semaphore(a.concurrency)
    lock = asyncio.Lock()
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    f = open(a.out, 'a')
    t0, n = time.time(), 0
    limits = httpx.Limits(max_connections=a.concurrency + 8, max_keepalive_connections=a.concurrency + 8)
    async with httpx.AsyncClient(limits=limits) as http:
        async def one(s):
            nonlocal n
            async with sem:
                r = await run_one(s, cfg, http, mods)
            async with lock:
                f.write(json.dumps(r, default=str) + '\n')
                f.flush()
                n += 1
                fa = r.get('final') or {}
                print(f"[{n}/{len(specs)} {time.time() - t0:7.0f}s] {s['task']} {s['condition'][:3]} {s['arm']} r{s['repeat']}: "
                      f"{fa.get('decision')} {fa.get('value')} {fa.get('unit')} doubt={fa.get('doubted_outputs')} calls={r['n_tool_calls']} "
                      f"turns={r['n_turns']} tok={r['completion_tokens']} {r.get('error') or ''}", flush=True)
        await asyncio.gather(*(one(s) for s in specs))
    f.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', required=True)
    ap.add_argument('--models', default=os.path.join(HERE, 'models.json'))
    ap.add_argument('--manifest', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--concurrency', type=int, default=32)
    ap.add_argument('--only', default='')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--dev', action='store_true')
    asyncio.run(main_async(ap.parse_args()))


if __name__ == '__main__':
    main()
