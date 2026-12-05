"""Check the version environments and the inputs needed to reproduce a frozen run.

Use --envs to compare installed packages and interpreter versions. On a fresh rental --build-envs
rebuilds from the hashed locks. --replay repeats only evaluations of the frozen usable pools.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'harness'))
from draws import V3, load_pools
from evaluate_versions import sha256
from make_manifests5 import generate
from write_versions import FAMILIES, WRITERS


def environments(build=False):
    for snapshot in sorted((ROOT/'env/freeze').glob('*.txt')):
        name = snapshot.stem
        python = V3/'s1/envs'/name/'bin/python'
        version = '3.12.8' if name.endswith('-tcl86') else '3.12.13'
        if build:
            lock = ROOT/'env/A5-LLM.txt' if name == 'A5-LLM' else ROOT/'env/lib'/(name.removeprefix('A5-LIB-').removesuffix('-tcl86')+'.txt')
            if not python.exists():
                subprocess.run(['uv','venv','--python',version,str(python.parents[1])],check=True)
            subprocess.run(['uv','pip','sync','--python',str(python),'--require-hashes','--exclude-newer',
                            '2026-12-01T00:00:00Z',str(lock)],check=True)
        actual_version = subprocess.check_output([python,'-I','-c','import platform; print(platform.python_version())'],text=True).strip()
        installed = subprocess.check_output(['uv','pip','freeze','--python',str(python)],text=True)
        if actual_version != version or sorted(installed.splitlines()) != sorted(snapshot.read_text().splitlines()):
            raise ValueError(f'{name}: interpreter or packages differ from the recorded build')
        print(f'{name}  {actual_version}  {len(installed.splitlines())} packages',flush=True)


def check_inventory(directory, versions, adapters):
    expected = {f'{f}-{w}-s{s}' for f in FAMILIES for w in WRITERS for s in range(5)}
    assignments = json.loads((ROOT/'env/lib/assignments.json').read_text())
    assigned = {adapters/r['family']/(r['library']+'.py') for r in assignments}
    if assigned != set(adapters.glob('F*/*.py')):
        raise ValueError('adapter files differ from the assignment list')
    expected |= {f'{p.parent.name}-lib-{p.stem}' for p in assigned}
    found = {p.stem for p in directory.glob('*.json')}
    if found != expected:
        raise ValueError(f'evaluation inventory: missing {sorted(expected-found)}, extra {sorted(found-expected)}')
    for vid in sorted(expected):
        rec = json.loads((directory/(vid+'.json')).read_text())
        if rec['id'] != vid:
            raise ValueError(f'{vid}: file and record ids differ')
        if rec['source'] == 'written':
            stem = versions/rec['family']/rec['writer']/f"s{rec['seed']}"
            raw = json.loads((versions/'raw'/rec['family']/rec['writer']/(stem.name+'.json')).read_text())
            file = stem.with_suffix('.nocode' if rec['nocode'] else '.py')
            if stem.with_suffix('.py' if rec['nocode'] else '.nocode').exists():
                raise ValueError(f'{vid}: competing version bytes')
            if raw['extraction']['sha256'] != rec['version_sha256'] or raw['outcome'] not in ('reply','rejected','no answer'):
                raise ValueError(f'{vid}: raw completion differs from evaluation')
        else:
            file = adapters/rec['family']/(rec['library']+'.py')
        if sha256(file) != rec['version_sha256'] or (V3/rec['path']).resolve() != file.resolve():
            raise ValueError(f'{vid}: version file differs from evaluation')
    print(f'{len(expected)} written-version and adapter records match their inputs')


def task_states(file):
    r = json.loads(file.read_text())
    return r['usable'], {t['task']:(t['state'],t['decision_state'],t['decision']) for t in r['tasks'] if t['consequential']}


def replay(directory, workers):
    pools = load_pools(directory)
    ids = sorted(v['version_id'] for family in pools.values() for source in family.values() for v in source)
    if not ids:
        print('No usable versions to replay. Baseline manifests verified.')
        return
    with tempfile.TemporaryDirectory(prefix='a5-preflight-') as tmp:
        tmp = Path(tmp)
        subprocess.run([sys.executable,'-B',str(ROOT/'harness/evaluate_versions.py'),'all','--out-dir',str(tmp),
                        '--ids',','.join(ids),'--jobs',str(workers)],check=True)
        for vid in ids:
            name = vid+'.json'
            if task_states(directory/name) != task_states(tmp/name):
                raise ValueError(f'{vid}: replay differs from the frozen consequential classifications')
    print(f'{len(ids)} pool versions reproduced their consequential task states')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--envs',action='store_true')
    group.add_argument('--build-envs',action='store_true')
    parser.add_argument('--inventory',action='store_true')
    parser.add_argument('--replay',action='store_true')
    parser.add_argument('--workers',type=int,default=8)
    a = parser.parse_args()
    if not any((a.envs,a.build_envs,a.inventory,a.replay)):
        parser.error('select --envs, --build-envs, --inventory, or --replay')
    if a.envs or a.build_envs:
        environments(a.build_envs)
    if a.inventory or a.replay:
        directory = ROOT/'results/agent-free'
        check_inventory(directory,ROOT/'versions',ROOT/'adapters')
        summary = json.loads((ROOT/'results/agent-free-summary.json').read_text())
        if summary['mixed_inputs'] or summary['versions']['files'] != len(list(directory.glob('*.json'))):
            raise ValueError('agent-free summary and evaluated inventory disagree')
        # Check the frozen manifests by regenerating in a temporary sibling and comparing bytes.
        if a.replay:
            if not (ROOT/'manifests').is_dir():
                raise ValueError('missing frozen manifests')
            generate(ROOT/'manifests',directory)
            replay(directory,a.workers)


if __name__ == '__main__':
    main()

