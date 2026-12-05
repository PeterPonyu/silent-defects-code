"""Usable pools and reproducible draws for amendment 5, protocol sections 3 and 4."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V3 = ROOT.parent
MAIN_MODELS = ('gpt-oss-120b', 'qwen3.6-35b-a3b', 'gemma-4-26b-a4b')
LARGE = 'qwen3-235b-a22b-instruct-2507'
STATES = {'right', 'copy', 'independent_failure', 'no_value'}


def load_pools(directory):
    """Keep the evaluator's observed state, version bytes and interpreter together."""
    pools = {}
    seen = set()
    for path in sorted(Path(directory).glob('*.json')):
        rec = json.loads(path.read_text())
        vid, fid = rec['id'], rec['family']
        if vid in seen or path.stem != vid:
            raise ValueError(f'{path}: duplicate or mismatched version id {vid}')
        seen.add(vid)
        family = pools.setdefault(fid, {'written': [], 'library': []})
        if not rec['usable']:
            continue
        states = {t['task']: t['state'] for t in rec['tasks'] if t['consequential']}
        if len(states) != 2 or not set(states.values()) <= STATES:
            raise ValueError(f'{vid}: evaluator lacks two consequential states')
        file = Path(rec['path'])
        if not file.is_absolute():
            file = (V3 / file).relative_to(ROOT)
        family[rec['source']].append(dict(version_id=vid, version_file=str(file),
            version_python=rec['python'], version_sha256=rec['version_sha256'],
            version_source=rec['source'], writer=rec['writer'], states=states))
    if not seen:
        raise ValueError(f'no evaluated versions in {directory}')
    for family in pools.values():
        for pool in family.values():
            pool.sort(key=lambda v: v['version_id'])
    return pools


def draw(pool, task, key):
    """Use the full SHA-256 as a big-endian integer on a version-id-sorted pool."""
    index = int.from_bytes(hashlib.sha256(key.encode()).digest(), 'big') % len(pool)
    version = pool[index]
    return {**{k: v for k, v in version.items() if k != 'states'}, 'version_state': version['states'][task],
            'draw_key': key, 'draw_index': index, 'draw_pool_size': len(pool)}


def strata(family, task):
    combined = sorted(family['written'] + family['library'], key=lambda v: v['version_id'])
    return {s: [v for v in combined if v['states'][task] == s] for s in ('right', 'copy')}

