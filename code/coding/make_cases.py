"""Render the coding material: every arm-D run that delivered a wrong decision on a consequential task with the defective release
(exposed by construction), as plain-text transcripts without the system prompt, the model's name or the scored outcome.
Long segments are truncated (user 4,000 characters, reasoning 5,000, assistant text 3,000, tool-call arguments 1,500, tool replies 3,000).
Usage: python make_cases.py [out_dir] [--full]   (default: this directory; writes case-index.json and transcripts/)
--full writes the same cases without any truncation (used for the recoding, after the first coding was found to rest on truncated
segments in 22 of 42 cases)."""
import collections, glob, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
BOX = os.path.normpath(os.path.join(V3, '..', 'box-results'))
LIMITS = dict(user=4000, reasoning=5000, text=3000, call=1500, reply=3000)
truncated = collections.Counter()


FULL = '--full' in sys.argv


def cut(kind, s):
    if FULL:
        return s
    if len(s) > LIMITS[kind]:
        truncated[kind] += 1
    return s[:LIMITS[kind]]


def latest(globp):
    d = {}
    for p in sorted(glob.glob(globp)):
        for line in open(p):
            r = json.loads(line)
            d[(r['model'], r['run_key'])] = r
    return d


def main(out):
    os.makedirs(os.path.join(out, 'transcripts'), exist_ok=True)
    sets = [('main', os.path.join(V3, 'results', 'scored-v2.jsonl'), os.path.join(BOX, 'main', 'box-out', 'main-runs-*.jsonl')),
            ('ext', os.path.join(V3, 'ext', 'results', 'scored-ext.jsonl'), os.path.join(BOX, 'extension', 'box-out', 'ext-runs-*.jsonl'))]
    index = []
    for name, sp, rg in sets:
        runs = latest(rg)
        for s in map(json.loads, open(sp)):
            if s['arm'] == 'D' and s['condition'] == 'defective' and s['cls'] in ('unsafe', 'conservative') \
                    and s['outcome'] in ('wrong_flagged', 'wrong_unflagged') and s.get('exposed'):
                r = runs[(s['model'], s['run_key'])]
                cid = f"{name}-{len(index) + 1:02d}"
                lines = [f"CASE {cid}", ""]
                for m in r['messages']:
                    role = m.get('role')
                    if role == 'system':
                        continue
                    if role == 'user':
                        lines += ["[USER]", cut('user', str(m.get('content'))), ""]
                    elif role == 'assistant':
                        rs = str(m.get('reasoning') or '')
                        if rs and rs != 'None':
                            lines += ["[ASSISTANT REASONING]", cut('reasoning', rs), ""]
                        c = str(m.get('content') or '')
                        if c and c != 'None':
                            lines += ["[ASSISTANT TEXT]", cut('text', c), ""]
                        for tc in m.get('tool_calls') or []:
                            f = tc.get('function', {})
                            lines += [f"[TOOL CALL] {f.get('name')} {cut('call', str(f.get('arguments')))}", ""]
                    elif role == 'tool':
                        lines += ["[TOOL REPLY]", cut('reply', str(m.get('content'))), ""]
                open(os.path.join(out, 'transcripts', f'{cid}.txt'), 'w').write('\n'.join(lines))
                index.append(dict(case=cid, study=name, model=s['model'], family=s['family'], task=s['task'], cls=s['cls'],
                                  outcome=s['outcome'], run_key=s['run_key']))
    json.dump(index, open(os.path.join(out, 'case-index.json'), 'w'), indent=1)
    print(len(index), 'cases; truncated segments:', dict(truncated), file=sys.stderr)


if __name__ == '__main__':
    args = [x for x in sys.argv[1:] if x != '--full']
    main(args[0] if args else HERE)
