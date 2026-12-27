"""Record the pinned revision and every file of the added models (path, size and, for LFS files, sha256) from the public model hub,
so that the server can verify its downloads against values fixed beforehand. Writes ../box/model-files.json.
Usage: python record_model_files.py"""
import json, os, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = {'qwen3.6-27b': ('Qwen/Qwen3.6-27B-FP8', 'a56219b8202864dc6d3e565be5ff1eea01f54cb4'),
          'gemma-4-31b': ('google/gemma-4-31B-it', '842da3794eaa0b77d5f08bae87a17459d91ff475'),
          'beam-1.0': ('reflection/Beam-1.0-501B-A23B-NVFP4', 'c5621fc926758c3fb0a2944645760bcdc17cf084')}


def main():
    out = {}
    for name, (repo, rev) in MODELS.items():
        with urllib.request.urlopen(f'https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true', timeout=120) as r:
            d = json.load(r)
        assert d['sha'] == rev, (repo, d['sha'])
        files = [dict(path=s['rfilename'], size=s.get('size'), sha256=(s.get('lfs') or {}).get('sha256')) for s in d['siblings']]
        out[name] = dict(repo=repo, revision=rev, files=files, total_gb=round(sum(f['size'] or 0 for f in files) / 1e9, 2),
                         license=(d.get('cardData') or {}).get('license'))
        print(name, repo, rev[:12], len(files), 'files', out[name]['total_gb'], 'GB', out[name]['license'])
    json.dump(out, open(os.path.join(os.path.dirname(HERE), 'box', 'model-files.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
