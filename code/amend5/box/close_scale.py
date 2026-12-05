"""Record an outcome-blind terminal disposition for an unstarted or interrupted H.

Supply the author's dated decision to end H and the complete available collection
from the stopped segment. Writes a new directory acceptable to score_runs.py.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

from score_runs import ROOT, check_part, jobs


def close(manifests, reason, decision, partial, dest):
    if (reason == 'not-started') != (partial is None):
        raise ValueError('an interrupted H requires its collected directory; not-started has no collection')
    if not decision.read_text().strip() or dest.exists():
        raise ValueError('supply a dated closure decision and a new destination')
    blocks = {b['id']: b for b in jobs(manifests, 'H')}
    if not blocks:
        raise ValueError('missing frozen H assignments')
    if partial is not None:
        if not partial.is_dir() or (partial/'AMEND5-DONE').exists():
            raise ValueError('use the collected incomplete H directory; score a sealed H directly')
        marker = partial/'phase.txt'
        if marker.exists() and marker.read_text().strip() != 'H':
            raise ValueError('collection belongs to another phase')
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        out = Path(tmp)/'box-out'
        out.mkdir()
        evidence = out/'H-evidence'
        if partial is None:
            evidence.mkdir()
        else:
            shutil.copytree(partial, evidence)
        shutil.copy2(decision, out/'H-closure-decision.txt')
        records = {}
        for state in ('pending', 'running', 'done', 'failed', 'skipped', 'moved'):
            for file in (evidence/'queue-H'/state).glob('*.json'):
                if file.stem not in blocks or file.stem in records:
                    raise ValueError(f'ambiguous or unexpected queue record {file.name}')
                block = json.loads(file.read_text())
                planned = blocks[file.stem]
                if any(block.get(k) != v for k,v in planned.items() if k != 'gpus'):
                    raise ValueError(f'queue record differs from the assignment: {file.name}')
                records[file.stem] = (state, block)
        expected_logs = {part['out'] for b in blocks.values() for part in b['parts']}
        if any(p.name not in expected_logs for p in evidence.glob('*-runs-*.jsonl')):
            raise ValueError('the collection contains a log outside the H assignments')
        states, observed, fragments = Counter(), 0, {}
        for bid, planned in blocks.items():
            state, block = records.get(bid, ('unqueued', planned))
            observed_block = 0
            for part in planned['parts']:
                raw = evidence/part['out']
                log = out/part['out']
                if raw.exists():
                    retained = []
                    for i, line in enumerate(raw.read_bytes().splitlines(keepends=True)):
                        try:
                            json.loads(line)
                        except (ValueError, UnicodeError):
                            if line.endswith(b'\n') or state == 'done':
                                raise ValueError(f'invalid completed JSONL record in {raw.name}, line {i+1}')
                            fragments[raw.name] = {'line': i+1, 'bytes': len(line)}
                            continue
                        retained.append(line)
                    if retained:
                        log.write_bytes(b''.join(retained))
                check_part(part, out, manifests, state == 'done')
                if log.exists():
                    observed_block += len({json.loads(line)['run_key'] for line in log.read_text().splitlines()})
            terminal = state if state in ('done','failed','skipped') else 'failed' if observed_block or state == 'running' else 'skipped'
            entry = dict(block, closure_reason=reason, collection_state=state, observed_runs=observed_block,
                         flagged=block.get('flagged', False) or terminal != 'done')
            folder = out/'queue-H'/terminal
            folder.mkdir(parents=True, exist_ok=True)
            (folder/(bid+'.json')).write_text(json.dumps(entry, sort_keys=True)+'\n')
            observed += observed_block
            states[terminal] += 1
        when = datetime.now(timezone.utc).isoformat()
        report = dict(phase='H', reason=reason, recorded_utc=when, scheduled_runs=sum(b['runs'] for b in blocks.values()),
                      observed_runs=observed, blocks=dict(states), trailing_fragments=fragments,
                      decision_file='H-closure-decision.txt', collection_supplied=partial is not None)
        (out/'scale-disposition.json').write_text(json.dumps(report, indent=2)+'\n')
        (out/'phase.txt').write_text('H\n')
        files = sorted(p for p in out.rglob('*') if p.is_file())
        (out/'OUT-SHA256-amend5.txt').write_text(''.join(
            f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(out)}\n' for p in files))
        (out/'AMEND5-DONE').write_text(when+'\n')
        out.rename(dest)
    return report


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifests', type=Path, default=ROOT/'manifests')
    p.add_argument('--reason', choices=['not-started', 'budget', 'hardware', 'serve-failure', 'collection-interrupted'], required=True)
    p.add_argument('--decision', type=Path, required=True)
    p.add_argument('--partial', type=Path)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    print(json.dumps(close(a.manifests, a.reason, a.decision, a.partial, a.out), indent=2))
