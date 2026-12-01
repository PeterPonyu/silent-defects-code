"""Effort per run for every model setting of amendment 2 (descriptive; not declared in PROTOCOL-AMEND2.md).
Arms A and D only (the arms every setting ran), all 19 families, both library releases, every task class.
Default-setting runs come from the main study and the extension; the variants from this amendment.
Usage: python effort_amend2.py MAIN_DEFAULT EXT_DEFAULT MAIN_NEW EXT_NEW > effort-amend2.json"""
import json, statistics, sys
from collections import defaultdict


def main():
    rows = [json.loads(l) for p in sys.argv[1:5] for l in open(p)]
    by = defaultdict(list)
    for r in rows:
        if r['arm'] in ('A', 'D') and not r['family'].startswith('D'):
            by[r['model']].append(r)
    out = {}
    for m in sorted(by):
        rs = by[m]
        out[m] = dict(runs=len(rs), families=len({r['family'] for r in rs}),
                      median_output_tokens=statistics.median(r['completion_tokens'] for r in rs),
                      mean_output_tokens=statistics.mean(r['completion_tokens'] for r in rs),
                      mean_tool_calls=statistics.mean(r['n_tool_calls'] for r in rs),
                      invalid_runs=sum(1 for r in rs if r['outcome'] == 'invalid'))
    json.dump(out, sys.stdout, indent=1)


if __name__ == '__main__':
    main()
