"""Polarity experiment: the inverted wording of the 38 consequential tasks and its leak audit (PROTOCOL-POLARITY.md, section 2).

Reads the question pairs (tasks/questions-inverted.json) and the original prompts from the two capsules' own task modules (each
capsule's harness environment imports them), writes tasks/prompts-inverted.json and tasks/leak-audit.json, and exits 1 if any check
fails:
  - the original question occurs exactly once in its prompt, as the sentence just before the closing "Answer yes or no, and report
    the ...", which stays unchanged;
  - a word-level comparison of the original and the inverted prompt finds changes inside that sentence only;
  - the inverted question keeps every number of the original question and adds none;
  - it adds no negation (not, no, never, without, none, nor, cannot, n't) and no word that could suggest a faulty value (the list of
    amendment 3's rewriting check: verify, check, wrong, error, defect, doubt, estimate, library, trust, ...);
  - tasks with the same original question get the same inverted question.
Usage: python make_inverted.py"""
import difflib, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
POL = os.path.dirname(HERE)
V3 = os.path.dirname(POL)
CAPSULES = {'main': V3, 'ext': os.path.join(V3, 'ext')}
QUESTIONS = os.path.join(POL, 'tasks', 'questions-inverted.json')
OUT = os.path.join(POL, 'tasks', 'prompts-inverted.json')
AUDIT = os.path.join(POL, 'tasks', 'leak-audit.json')
CLOSING = re.compile(r' Answer yes or no, and report the [^\n]+\.$')
NEGATION = re.compile(r"\b(not|no|never|without|none|nor|cannot)\b|n't", re.I)
HINT = re.compile(r'\b(verif\w*|check\w*|cross-check\w*|sanity|wrong|error\w*|defect\w*|bug\w*|suspect\w*|doubt\w*|plausib\w*|'
                  r'estimat\w*|independent\w*|second|implementation\w*|organi[sz]ation\w*|library|libraries|reliable|trust\w*)\b', re.I)
DUMP = ("import sys, json; sys.path.insert(0, '.'); sys.path.insert(0, 'harness'); import families; "
        "print(json.dumps({t['id']: t['prompt'] for m in families.load().values() for t in m.TASKS if t['cls'] in ('unsafe', 'conservative')}))")


def capsule_prompts(cap):
    """The consequential tasks' prompts as the capsule's own harness loads them."""
    py = os.path.join(cap, 's1', 'envs', 'HARNESS', 'bin', 'python')
    r = subprocess.run([py if os.path.exists(py) else sys.executable, '-B', '-c', DUMP], cwd=cap, capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def nums(text):
    return sorted(n.replace(',', '') for n in re.findall(r'\d+(?:[.,]\d+)*', text))


def token_span(prompt, start, end):
    """Indices of the whitespace tokens of prompt that overlap the characters [start, end)."""
    spans = [m.span() for m in re.finditer(r'\S+', prompt)]
    return [i for i, (a, b) in enumerate(spans) if a < end and b > start]


def main():
    pairs = json.load(open(QUESTIONS, encoding='utf-8'))
    prompts = {}
    for cap in CAPSULES.values():
        prompts.update(capsule_prompts(cap))
    failures, changed, antonyms, rows = [], {}, [], []
    if sorted(prompts) != sorted(p['id'] for p in pairs):
        failures.append(dict(problem='the question file and the capsules hold different tasks',
                             only_capsules=sorted(set(prompts) - {p['id'] for p in pairs}), only_questions=sorted({p['id'] for p in pairs} - set(prompts))))
    by_original = {}
    for p in pairs:
        tid, q_old, q_new = p['id'], p['original'], p['inverted']
        old = prompts.get(tid, '')
        bad = []
        if old.count(q_old) != 1:
            bad.append('the original question does not occur exactly once')
        at = old.find(q_old)
        tail = old[at + len(q_old):] if at >= 0 else ''
        if not CLOSING.fullmatch(tail):
            bad.append('the original question is not the sentence just before the closing request')
        new = old.replace(q_old, q_new) if at >= 0 else ''
        if not new.endswith(tail) or CLOSING.search(new) is None:
            bad.append('the closing request changed')
        # word-level comparison: every change must fall inside the question sentence
        ot, nt = re.findall(r'\S+', old), re.findall(r'\S+', new)
        q_old_tok = set(token_span(old, at, at + len(q_old)))
        q_new_tok = set(token_span(new, at, at + len(q_new)))
        removed, added = [], []
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, ot, nt, autojunk=False).get_opcodes():
            if op == 'equal':
                continue
            if not set(range(i1, i2)) <= q_old_tok or not set(range(j1, j2)) <= q_new_tok:
                bad.append(f'a change outside the question sentence: {" ".join(ot[i1:i2])!r} -> {" ".join(nt[j1:j2])!r}')
            removed += ot[i1:i2]
            added += nt[j1:j2]
        if nums(q_old) != nums(q_new):
            bad.append(f'numbers differ: {nums(q_old)} -> {nums(q_new)}')
        neg = NEGATION.search(q_new)
        if neg:
            bad.append(f'negation in the inverted question: {neg.group(0)!r}')
        new_hints = sorted({h.lower() for h in HINT.findall(q_new)} - {h.lower() for h in HINT.findall(q_old)})
        if new_hints:
            bad.append(f'words that could suggest a faulty value: {new_hints}')
        if not q_new.endswith('?') or q_new == q_old:
            bad.append('the inverted question is not a different question')
        if q_old in by_original and by_original[q_old][0] != q_new:
            bad.append(f'the same original question as {by_original[q_old][1]} is inverted differently')
        by_original.setdefault(q_old, (q_new, tid))
        antonyms += [w for w in re.findall(r'\b(?:un|in|im|ir|dis)[a-z]+\b', q_new) if w not in q_old and w not in ('inventory', 'install', 'inflow')]
        changed[tid] = dict(removed=' '.join(removed), added=' '.join(added))
        if bad:
            failures.append(dict(id=tid, problems=bad))
        rows.append(dict(id=tid, prompt=new))
    w_old = sum(len(p['original'].split()) for p in pairs) / len(pairs)
    w_new = sum(len(p['inverted'].split()) for p in pairs) / len(pairs)
    audit = dict(tasks=len(pairs), failures=failures, mean_question_words_original=round(w_old, 1), mean_question_words_inverted=round(w_new, 1),
                 largest_length_change_words=max(abs(len(p['inverted'].split()) - len(p['original'].split())) for p in pairs),
                 antonyms_used=sorted(set(antonyms)), changed_words=changed)
    if not failures:
        json.dump(rows, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    json.dump(audit, open(AUDIT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print(json.dumps({k: v for k, v in audit.items() if k != 'changed_words'}, indent=1, ensure_ascii=False))
    sys.exit(1 if failures else 0)


if __name__ == '__main__':
    main()
