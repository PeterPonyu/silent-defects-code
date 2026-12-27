"""Inter-coder agreement (before reconciliation) and the reconciled code counts for the arm-D transcript coding.
Inputs: coder-a.json, coder-b.json (independent coders), coding-final.json (after reconciliation), reconciler.json, and the recheck of all
42 runs from untruncated transcripts by one coder session (full/opus-full-main.json, full/opus-full-ext.json; transcripts in full/).
Output: coding-summary.json.
Usage: python agreement.py"""
import collections, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
FLAGS = ('quotes_notice', 'cites_library_authority', 'own_calculation', 'noted_size', 'considered_withholding')
CATS = ('NOACK', 'SECONDOTHER', 'MIXED', 'FAULTYCHECK', 'METHODDIFF', 'AUTHORITY', 'OTHER')


def kappa(x, y):
    n = len(x)
    po = sum(a == b for a, b in zip(x, y)) / n
    cx, cy = collections.Counter(x), collections.Counter(y)
    pe = sum(cx[k] * cy[k] for k in set(cx) | set(cy)) / n / n
    return po, ((po - pe) / (1 - pe) if pe < 1 else None)


def main():
    A = json.load(open(os.path.join(HERE, 'coder-a.json')))
    B = json.load(open(os.path.join(HERE, 'coder-b.json')))
    F = json.load(open(os.path.join(HERE, 'coding-final.json')))
    assert [c['case'] for c in A] == [c['case'] for c in B] == [c['case'] for c in F]
    out = {'cases': len(F), 'agreement': {}}
    po, k = kappa([c['primary'] for c in A], [c['primary'] for c in B])
    out['agreement']['primary'] = dict(agree=sum(a['primary'] == b['primary'] for a, b in zip(A, B)), proportion=po, cohen_kappa=k)
    for f in FLAGS:
        po, k = kappa([c[f] for c in A], [c[f] for c in B])
        out['agreement'][f] = dict(agree=sum(a[f] == b[f] for a, b in zip(A, B)), proportion=po, cohen_kappa=k)
    out['reconciled_fields'] = sum(len(c.get('reconciled', [])) for c in F)
    out['reconciled_cases'] = sum(1 for c in F if c.get('reconciled'))
    for study in ('main', 'ext', 'all'):
        s = [c for c in F if study == 'all' or c['study'] == study]
        out[study] = dict(runs=len(s), primary={k: sum(1 for c in s if c['primary'] == k) for k in CATS},
                          flags={f: sum(1 for c in s if c[f]) for f in FLAGS},
                          by_model={m: collections.Counter(c['primary'] for c in s if c['model'] == m) for m in sorted({c['model'] for c in s})},
                          by_family=collections.Counter(c['family'] for c in s))
    # the reconciler against each coder on the disputed fields
    R = {r['case']: r['decisions'] for r in json.load(open(os.path.join(HERE, 'reconciler.json')))}
    Ad, Bd = {c['case']: c for c in A}, {c['case']: c for c in B}
    sided = collections.Counter()
    for case, dec in R.items():
        for f, v in dec.items():
            sided['coder_a' if v == Ad[case][f] else 'coder_b' if v == Bd[case][f] else 'neither'] += 1
    out['reconciler_sided_with'] = dict(sided)
    out['final_primary_equals_coder_a'] = all(c['primary'] == Ad[c['case']]['primary'] for c in F)
    # recheck from untruncated transcripts (one coder session)
    full = json.load(open(os.path.join(HERE, 'full', 'opus-full-main.json'))) + json.load(open(os.path.join(HERE, 'full', 'opus-full-ext.json')))
    assert [c['case'] for c in full] == [c['case'] for c in F]
    trunc = [c['case'] for c in F if open(os.path.join(HERE, 'transcripts', c['case'] + '.txt')).read()
             != open(os.path.join(HERE, 'full', 'transcripts', c['case'] + '.txt')).read()]
    Fd = {c['case']: c for c in F}
    rc = dict(truncated_cases=len(trunc), unclear_in_truncated=sum(1 for c in F if c['primary'] == 'OTHER' and c['case'] in trunc),
              primary_changed_vs_final=sum(1 for c in full if c['primary'] != Fd[c['case']]['primary']),
              changed_truncated=sum(1 for c in full if c['case'] in trunc and c['primary'] != Ad[c['case']]['primary']),
              changed_untruncated=sum(1 for c in full if c['case'] not in trunc and c['primary'] != Ad[c['case']]['primary']),
              untruncated_cases=len(F) - len(trunc),
              # added post hoc: where the changed primary codes lie
              changed_main=sum(1 for c in full if c['case'].startswith('main') and c['primary'] != Fd[c['case']]['primary']),
              changed_ext=sum(1 for c in full if c['case'].startswith('ext') and c['primary'] != Fd[c['case']]['primary']))
    for study in ('main', 'ext', 'all'):
        s = [c for c in full if study == 'all' or c['case'].startswith(study)]
        rc[study] = dict(runs=len(s), primary={k: sum(1 for c in s if c['primary'] == k) for k in CATS},
                         flags={f: sum(1 for c in s if c[f]) for f in FLAGS})
    out['recheck_untruncated'] = rc
    json.dump(out, open(os.path.join(HERE, 'coding-summary.json'), 'w'), indent=1)
    print(json.dumps({k: out[k] for k in ('agreement', 'reconciled_cases', 'reconciled_fields')}, indent=1))
    print(out['all']['primary'], out['all']['flags'])
    print('reconciler', out['reconciler_sided_with'], 'final primary == coder A:', out['final_primary_equals_coder_a'])
    print('recheck', {k: v for k, v in rc.items() if k not in ('main', 'ext')}, rc['all'])


if __name__ == '__main__':
    main()
