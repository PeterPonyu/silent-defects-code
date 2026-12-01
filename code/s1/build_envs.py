"""Build one venv per release for every candidate pair. Both venvs of a pair are resolved with the same
--exclude-newer date (one day after the fixed release was uploaded), so the dependency sets differ only where the
two releases' own requirements differ. Records pip freeze for each venv. Usage: python3 build_envs.py"""
import json, subprocess, os, datetime, urllib.request, sys
HERE = os.path.dirname(os.path.abspath(__file__))
UV = os.path.expanduser('~/.local/bin/uv')
pairs = json.load(open(os.path.join(HERE, 'pairs.json')))
log = open(os.path.join(HERE, 'build_envs.log'), 'a')

def upload_date(pkg, ver):
    with urllib.request.urlopen(f'https://pypi.org/pypi/{pkg}/{ver}/json', timeout=60) as r:
        d = json.load(r)
    times = [u['upload_time_iso_8601'] for u in d['urls']]
    return min(times)[:10] if times else None

status = {}
for p in pairs:
    try:
        d = upload_date(p['pkg'], p['good'])
    except Exception as e:
        status[p['pair']] = f'no release date: {e}'; continue
    cutoff = (datetime.date.fromisoformat(d) + datetime.timedelta(days=1)).isoformat()
    for side in ('bad', 'good'):
        env = os.path.join(HERE, 'envs', f"{p['pair']}-{side}")
        if os.path.exists(os.path.join(env, 'freeze.txt')):
            continue
        cmds = [[UV, 'venv', '-q', '--clear', '-p', p['py'], env],
                [UV, 'pip', 'install', '-q', '-p', os.path.join(env, 'bin', 'python'), '--exclude-newer', cutoff, f"{p['pkg']}=={p[side]}"]]
        ok = True
        for c in cmds:
            r = subprocess.run(c, capture_output=True, text=True, timeout=3600)
            log.write(f"$ {' '.join(c)}\n{r.stdout[-2000:]}{r.stderr[-3000:]}\n"); log.flush()
            if r.returncode != 0:
                ok = False; status[f"{p['pair']}-{side}"] = 'install failed: ' + r.stderr.strip().splitlines()[-1][:200] if r.stderr.strip() else 'install failed'
                break
        if ok:
            fr = subprocess.run([UV, 'pip', 'freeze', '-p', os.path.join(env, 'bin', 'python')], capture_output=True, text=True)
            open(os.path.join(env, 'freeze.txt'), 'w').write(f'# exclude-newer {cutoff}\n' + fr.stdout)
            status[f"{p['pair']}-{side}"] = f'ok (exclude-newer {cutoff})'
        print(f"{p['pair']}-{side}: {status.get(p['pair'] + '-' + side)}", flush=True)
json.dump(status, open(os.path.join(HERE, 'build_status.json'), 'w'), indent=1)
