"""Score both completed agent stages on the laptop with the two capsules' frozen scorers.

--main-runs and --large-runs point to the collected box-out directories for G and H.
The merged directory supplies --runs, --scored and --jobs to analysis_amend5.py.
"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
V3 = ROOT.parent
sys.path.insert(0,str(ROOT/'harness'))
from make_jobs5 import jobs


def check_part(part, collected, manifests, complete):
    expected = {r['run_key']: r for r in map(json.loads, (manifests/part['manifest']).read_text().splitlines())}
    log = collected/part['out']
    keys = set()
    if log.exists():
        with log.open() as stream:
            for line in stream:
                row = json.loads(line)
                assigned = expected.get(row['run_key'])
                if assigned is None or any(row.get(k) != v for k, v in assigned.items()):
                    raise ValueError(f"{log.name}: run {row['run_key']} differs from its assignment")
                keys.add(row['run_key'])
    if complete and keys != expected.keys():
        raise ValueError(f'{log.name}: a completed block lacks {len(expected.keys() - keys)} assigned runs')
    return log


def score(stages, manifests, dest):
    dest = Path(dest)
    if dest.exists():
        raise ValueError(f'choose a new scored output directory: {dest}')
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        out = Path(tmp)/'scored'
        out.mkdir()
        for phase, collected in stages.items():
            if (collected/'phase.txt').read_text().strip() != phase or not (collected/'AMEND5-DONE').exists():
                raise ValueError(f'{collected}: missing completed stage {phase}')
            subprocess.run(['sha256sum','--quiet','-c','OUT-SHA256-amend5.txt'],cwd=collected,check=True)
            if phase == 'H' and (collected/'scale-disposition.json').is_file():
                for name in ('scale-disposition.json', 'H-closure-decision.txt'):
                    shutil.copy2(collected/name, out/name)
                shutil.copytree(collected/'H-evidence', out/'H-evidence')
            queue = collected/('queue-'+phase)
            expected = {b['id']: b for b in jobs(manifests,phase)}
            terminal = [p for state in ('done','failed','skipped') for p in (queue/state).glob('*.json')]
            if (any((queue/'pending').glob('*.json')) or any((queue/'running').glob('*.json'))
                    or len(terminal) != len(expected) or {p.stem for p in terminal} != expected.keys()):
                raise ValueError(f'{phase} still has outstanding blocks; finish or record terminal missing blocks first')
            logs = set()
            for file in terminal:
                block = json.loads(file.read_text())
                planned = expected[file.stem]
                # The dispatcher replaces the requested GPU count with the actual device ids on a completed attempt.
                width = block['gpus'] if isinstance(block['gpus'], int) else len(block['gpus'])
                if width != planned['gpus'] or any(block.get(k) != v for k,v in planned.items() if k != 'gpus'):
                    raise ValueError(f'{file.name}: completed queue describes different work')
                state = file.parent.name
                sub = out/('queue-'+phase)/state
                sub.mkdir(parents=True, exist_ok=True)
                shutil.copy2(file,sub/file.name)
                for part in block['parts']:
                    log = check_part(part, collected, manifests, state == 'done')
                    if log.is_file():
                        logs.add(log)
            if logs != set(collected.glob('*-runs-*.jsonl')):
                raise ValueError(f'{phase} includes an unexpected run log')
            for file in sorted(logs):
                if (out/file.name).exists():
                    raise ValueError(f'duplicate stage log {file.name}')
                shutil.copy2(file,out/file.name)
        for cap,sub,amended in [('main',V3,'score_v2.py'),('ext',V3/'ext','score_ext.py')]:
            for variant in ('rerun','llm','lib','gatellm','strat'):
                files = sorted(out.glob(f'{cap}-runs-{variant}-*.jsonl'))
                if not files:
                    continue
                py = str(sub/'s1/envs/HARNESS/bin/python')
                frozen = out/f'scored-{cap}-{variant}-frozen.jsonl'
                common = [*files,'--checks',sub/'s2/task-check.json']
                subprocess.run([py,'-B',sub/'harness/score.py',*common,'--out',frozen,'--replay'],check=True)
                subprocess.run([py,'-B',sub/'harness'/amended,*common,'--exposure',frozen,
                                '--out',out/f'scored-{cap}-{variant}.jsonl'],check=True)
        out.rename(dest)


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--main-runs',type=Path,required=True)
    p.add_argument('--large-runs',type=Path,required=True)
    p.add_argument('--manifests',type=Path,default=ROOT/'manifests')
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    score({'G':a.main_runs,'H':a.large_runs},a.manifests,a.out)

