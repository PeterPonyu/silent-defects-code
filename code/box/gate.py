"""Dry-run gate for one model: pass if at least 90 % of development runs end with a valid decision and under 10 % end in an error.
Prints the counts; exit 0 = pass. Usage: python gate.py box-out/dev-runs-MODEL.jsonl"""
import json, sys, collections
rs = [json.loads(l) for l in open(sys.argv[1])]
n = len(rs)
valid = sum(1 for r in rs if isinstance(r.get('final'), dict) and r['final'].get('decision') in ('yes', 'no', 'withheld'))
err = sum(1 for r in rs if r.get('error'))
cut = sum(r.get('cut_off', 0) for r in rs)
mal = sum(r.get('malformed', 0) for r in rs)
tok = sorted(r.get('completion_tokens', 0) for r in rs)
print(json.dumps(dict(runs=n, valid_decisions=valid, errors=err, cut_off_turns=cut, malformed_calls=mal,
                      median_output_tokens=tok[n // 2] if n else None, errors_sample=[r['error'][:160] for r in rs if r.get('error')][:3])))
sys.exit(0 if n and valid >= 0.9 * n and err < 0.1 * n else 1)
