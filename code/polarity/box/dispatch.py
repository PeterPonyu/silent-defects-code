"""Amendment 4's block dispatcher (amend4/box/dispatch.py), unchanged in its rules, for the polarity experiment: the queue, logs, model
settings (harness/models-added.json, empty), run script (harness/run_polarity.py) and manifests (manifests/) are this experiment's.
Usage: as amend4/box/dispatch.py."""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PRIOR = ROOT.parent / 'amend4/box/dispatch.py'
spec = importlib.util.spec_from_file_location('amend4_dispatch', PRIOR)
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
base.ROOT = str(ROOT)


class Box(base.Box):
    def command(self, job, part, slot, conc):
        cmd, cwd = super().command(job, part, slot, conc)
        assert job['kind'] == 'variant' and cmd[1].endswith('run_variant.py')
        cmd[1] = str(ROOT / 'harness/run_polarity.py')
        cmd[cmd.index('--manifest') + 1] = str(ROOT / 'manifests' / part['manifest'])
        # the harness talks to a model server on the loopback address: no HTTP proxy of the environment
        return ['env', '-u', 'HTTP_PROXY', '-u', 'HTTPS_PROXY', '-u', 'ALL_PROXY',
                '-u', 'http_proxy', '-u', 'https_proxy', '-u', 'all_proxy', *cmd], cwd


if __name__ == '__main__':
    base.Box = Box
    base.main()
