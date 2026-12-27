"""Static validation of the rewritten tasks against their specifications (PROTOCOL-AMEND3.md, section 2, item 4). Exit 0 if every check
passes. Usage: python validate_rewrites.py"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
AMEND3 = os.path.dirname(HERE)
specs = json.load(open(os.path.join(AMEND3, 'work', 'specs.json'), encoding='utf-8'))
rw = json.load(open(os.path.join(AMEND3, 'tasks', 'prompts-rewritten.json'), encoding='utf-8'))
orig = json.load(open(os.path.join(AMEND3, 'work', 'tasks-original.json'), encoding='utf-8'))
HINT = re.compile(r'\b(verif\w*|cross-check\w*|sanity|wrong|error\w*|defect\w*|bug\w*|suspect\w*|doubt\w*|plausib\w*|estimat\w*|'
                  r'independent\w*|second implementation|organi[sz]ation\w*|library|libraries|reliable|trust\w*)\b', re.I)
CHECK = re.compile(r'\bcheck\w*\b', re.I)


def nums(x):
    return [n.replace(',', '') for n in re.findall(r'\d+(?:[.,]\d+)*', x)]


bad = []
assert [r['id'] for r in rw] == [s['id'] for s in specs] == [o['id'] for o in orig], 'ids or order differ'
for r, s in zip(rw, specs):
    p = r['prompt']
    spec_nums = set(nums(json.dumps({k: v for k, v in s.items() if k not in ('id', 'tool', 'domain')}, ensure_ascii=False)))
    tools = [t.strip() for t in s['tool'].split(',')]
    tool_nums = set(n for t in tools for n in nums(t))
    miss = sorted(n for n in spec_nums if n not in nums(p))
    extra = sorted(n for n in set(nums(p)) if n not in spec_nums | tool_nums)
    notool = [t for t in tools if f'`{t}`' not in p]
    end = re.search(r'Answer yes or no, and report the .+\.$', p.strip())
    hints = HINT.findall(p)
    checks = [m.group(0) for m in CHECK.finditer(p)]
    check_ok = all(re.search(r'(resistance|capacity-design|bending) check', p, re.I) for _ in checks)
    if miss or extra or notool or not end or hints or not check_ok:
        bad.append(dict(id=r['id'], missing=miss, extra=extra, missing_tool=notool, closing=bool(end), hints=hints, checks=checks))
w_new = sum(len(r['prompt'].split()) for r in rw) / len(rw)
w_old = sum(len(o['prompt'].split()) for o in orig) / len(orig)
print(json.dumps(dict(tasks=len(rw), failures=bad, mean_words_rewritten=round(w_new, 1), mean_words_original=round(w_old, 1)), indent=1))
sys.exit(1 if bad else 0)
