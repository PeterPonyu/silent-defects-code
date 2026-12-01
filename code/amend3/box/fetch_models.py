"""Download the pinned model revisions on the box (at most 4 parallel connections), then verify every file's size and, for LFS files, its
sha256 against the values recorded on the laptop (box/model-files.json). Writes <dir>/<model>/.verified on success.
Usage: <tools-venv>/bin/python fetch_models.py MODEL [MODEL ...] [--dir /workspace/models]"""
import argparse, hashlib, json, os, sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 24), b''):
            h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('models', nargs='+')
    ap.add_argument('--dir', default=os.path.join(os.environ.get('WORK', '/workspace'), 'models'))
    a = ap.parse_args()
    from huggingface_hub import hf_hub_download
    spec = json.load(open(os.path.join(HERE, 'model-files.json')))
    for m in a.models:
        s = spec[m]
        dest = os.path.join(a.dir, m)
        if os.path.exists(os.path.join(dest, '.verified')):
            print(m, 'already verified'); continue
        os.makedirs(dest, exist_ok=True)
        def get(f):
            return hf_hub_download(s['repo'], f['path'], revision=s['revision'], local_dir=dest)
        with ThreadPoolExecutor(max_workers=4) as ex:
            list(ex.map(get, s['files']))
        bad = []
        for f in s['files']:
            p = os.path.join(dest, f['path'])
            if not os.path.exists(p) or (f['size'] and os.path.getsize(p) != f['size']):
                bad.append((f['path'], 'size'))
            elif f['sha256'] and sha256(p) != f['sha256']:
                bad.append((f['path'], 'sha256'))
        if bad:
            print(m, 'VERIFICATION FAILED', bad); sys.exit(1)
        open(os.path.join(dest, '.verified'), 'w').write(json.dumps(dict(repo=s['repo'], revision=s['revision'], files=len(s['files']))))
        print(m, 'downloaded and verified', s['repo'], s['revision'], flush=True)


if __name__ == '__main__':
    main()
