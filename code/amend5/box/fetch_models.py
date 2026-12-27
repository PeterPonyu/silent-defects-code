"""Get the pinned revision of each writer's weights on the box and verify it, or check a download that was verified before
(amendment 5, step E). The conventions of amend4/box/fetch_models.py: the file list recorded on the laptop (box/model-files.json:
the five writers' entries, copied unchanged from the main study's box/model-files.json and amendment 4's), every file's size and,
for LFS files, its sha256 checked after the download, <dir>/<model>/.verified written on success, at most 4 parallel downloads, run
with the tools venv (huggingface_hub). Added: every entry's revision must be the one pinned in OPEN-MODELS.md; files outside LFS whose
git blob id is recorded (the three agent models: configurations, chat templates, generation_config.json) are checked against it; and
a model marked verified is checked again before it is served:
its marker must name the pinned repository, revision and file count, and every file must be present at its recorded size.
Usage: <tools-venv>/bin/python box/fetch_models.py MODEL [MODEL ...] [--dir /workspace/models]   (exit 1 at the first failure)"""
import argparse, hashlib, json, os, re, sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
AMEND5 = os.path.dirname(HERE)


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 24), b''):
            h.update(b)
    return h.hexdigest()


def git_blob(path):
    """The git blob id of a file (the hub's blob id of a file that is not in LFS; for an LFS file it is the pointer's)."""
    h = hashlib.sha1(b'blob %d\0' % os.path.getsize(path))
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 24), b''):
            h.update(b)
    return h.hexdigest()


def pinned():
    """{repository: pinned revision} from the table of OPEN-MODELS.md."""
    pins = {}
    for line in open(os.path.join(AMEND5, 'OPEN-MODELS.md')):
        m = re.match(r'\|[^|]*\|\s*`([^`]+)`\s*\|\s*`([0-9a-f]{7,40})`\s*\|', line)
        if m:
            pins[m.group(1)] = m.group(2)
    return pins


def problems(dest, spec, hashes):
    bad = []
    for f in spec['files']:
        p = os.path.join(dest, f['path'])
        if not os.path.exists(p) or (f['size'] and os.path.getsize(p) != f['size']):
            bad.append((f['path'], 'missing or not of the recorded size'))
        elif not f['sha256'] and f.get('blob') and git_blob(p) != f['blob']:
            bad.append((f['path'], 'git blob id'))
        elif hashes and f['sha256'] and sha256(p) != f['sha256']:
            bad.append((f['path'], 'sha256'))
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('models', nargs='+')
    ap.add_argument('--dir', default=os.path.join(os.environ.get('WORK', '/workspace'), 'models'))
    a = ap.parse_args()
    files = json.load(open(os.path.join(HERE, 'model-files.json')))
    pins = pinned()
    for m in a.models:
        s = files.get(m)
        if s is None:
            print(m, 'is not a writer of model-files.json'); sys.exit(1)
        if not s['revision'].startswith(pins.get(s['repo'], '#')):
            print(m, 'REVISION NOT PINNED:', s['repo'], s['revision'], 'OPEN-MODELS.md pins', pins.get(s['repo'])); sys.exit(1)
        dest = os.path.join(a.dir, m)
        marker = os.path.join(dest, '.verified')
        if os.path.exists(marker):
            mk = json.load(open(marker))
            if (mk.get('repo'), mk.get('revision'), mk.get('files')) != (s['repo'], s['revision'], len(s['files'])):
                print(m, 'MARKER DOES NOT NAME THE PINNED REVISION:', mk); sys.exit(1)
            bad = problems(dest, s, hashes=False)
            if bad:
                print(m, 'CHECK FAILED', bad); sys.exit(1)
            print(m, 'verified at download; marker, file sizes and recorded git blob ids checked again:', s['repo'], s['revision'], flush=True)
            continue
        from huggingface_hub import hf_hub_download
        os.makedirs(dest, exist_ok=True)

        def get(f):
            return hf_hub_download(s['repo'], f['path'], revision=s['revision'], local_dir=dest)
        with ThreadPoolExecutor(max_workers=4) as ex:
            list(ex.map(get, s['files']))
        bad = problems(dest, s, hashes=True)
        if bad:
            print(m, 'VERIFICATION FAILED', bad); sys.exit(1)
        open(marker, 'w').write(json.dumps(dict(repo=s['repo'], revision=s['revision'], files=len(s['files']))))
        print(m, 'downloaded and verified', s['repo'], s['revision'], flush=True)


if __name__ == '__main__':
    main()
