"""Use amendment 4's block scheduling, restart, blinding and missing-run rules for steps G and H."""
import importlib.util
import json
import os
from pathlib import Path
import shlex
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PRIOR = ROOT.parent / 'amend4/box/dispatch.py'
spec = importlib.util.spec_from_file_location('amend4_dispatch', PRIOR)
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
base.ROOT = str(ROOT)  # queue paths and added model settings are for this amendment


class Box(base.Box):
    def __init__(self, args):
        super().__init__(args)
        inventory = json.loads((HERE / 'model-files.json').read_text())
        self.T['model_gb'].update({model: sum(f['size'] for f in spec['files']) / 1e9
                                   for model, spec in inventory.items()})

    def command(self, job, part, slot, conc):
        cmd, cwd = super().command(job, part, slot, conc)
        cmd[1] = str(ROOT / 'harness/run_variant5.py')
        cmd[cmd.index('--manifest') + 1] = str(ROOT / 'manifests' / part['manifest'])
        # The capsule uses a loopback server. Do not inherit the laptop's external HTTP proxy.
        return ['env', '-u', 'HTTP_PROXY', '-u', 'HTTPS_PROXY', '-u', 'ALL_PROXY',
                '-u', 'http_proxy', '-u', 'https_proxy', '-u', 'all_proxy', *cmd], cwd

    def start_server(self, slot, model, gpus):
        up = super().start_server(slot, model, gpus)
        if not up and model == 'qwen3-235b-a22b-instruct-2507':
            with base.LOCK:
                # A failed scale serve check ends this rental's scale queue.
                self.give_up(model, 'failed 15-minute serve check; a fallback rental requires its own quote')
        return up


if __name__ == '__main__':
    base.Box = Box
    work = Path(os.environ.get('WORK', '/workspace'))
    sys.argv[1:1] = ['--serve', shlex.join(['bash', str(HERE/'serve_agent.sh')]),
                     '--fetch', shlex.join([str(work/'tools/bin/python'), str(HERE/'fetch_models.py')])]
    base.main()

