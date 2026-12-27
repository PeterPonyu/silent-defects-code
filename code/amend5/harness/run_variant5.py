"""Run a manifest with its capsule's original agent and a fixed drawn second version.

python run_variant5.py --capsule DIR --variant llm -- --model NAME --manifest FILE --out FILE
"""
import argparse
import asyncio
import contextvars
import json
from pathlib import Path
import sys
import tempfile

from draws import ROOT, V3, LARGE, MAIN_MODELS
from evaluate_versions import BLOCKLIST, KEYMAP, WORKER, VersionClient, sha256
from output_units import compare_call

sys.path.insert(0, str(V3 / 'amend4/harness'))
from run_variant import GATE_NOTICE, WITHHELD

ROW = contextvars.ContextVar('manifest_row')
ARMS = {'rerun': ('A', 'B', 'D'), 'llm': ('D',), 'lib': ('D',), 'gatellm': ('B',), 'strat': ('D',)}
MISSING = ('The tool layer withheld this result: the independent second implementation gave no value for this request, '
           'so the result could not be checked. Do not decide; call submit_decision with the decision "withheld" '
           'and name these outputs in doubted_outputs.')


def check_manifest(rows, model, variant):
    if not rows or len({r['run_key'] for r in rows}) != len(rows):
        raise ValueError('empty manifest or duplicate run key')
    checked = {}
    for r in rows:
        if (r['model'] != model or r['variant'] != variant or r['arm'] not in ARMS[variant]
                or (r['arm'] == 'A' and model in MAIN_MODELS)
                or (model == LARGE and variant not in ('llm', 'rerun'))):
            raise ValueError(f"manifest does not match invocation: {r['run_key']}")
        if variant == 'rerun':
            continue
        file, py = ROOT / r['version_file'], V3 / r['version_python']
        if file not in checked:
            checked[file] = sha256(file)
        if checked[file] != r['version_sha256'] or not py.is_file():
            raise ValueError(f"version bytes or environment differ for {r['version_id']}")


class DrawnWorker:
    def __init__(self, true, row, capsule):
        self.true = true
        self.vid = row['version_id']
        self.temp = tempfile.TemporaryDirectory(prefix='a5-run-')
        self.version = VersionClient(str(V3 / row['version_python']), row['family'], str(ROOT / row['version_file']),
            str(capsule), self.temp.name, dict(worker=WORKER, blocklist=BLOCKLIST, keymap=KEYMAP, ready_timeout=90,
                                              call_timeout=30, mem_limit_gb=8))

    def version_call(self, name, args):
        if not self.version.alive():
            ready = self.version.start()
            if not ready.get('ready'):
                return {'ok': False, 'error': ready.get('error'), 'ready': ready}
        return self.version.call(name, args)

    async def call(self, name, args, **kwargs):
        original, drawn = await asyncio.gather(self.true.call(name, args), asyncio.to_thread(self.version_call, name, args))
        return dict(drawn, version_id=self.vid, true_second=original)

    async def close(self):
        try:
            await self.true.close()
        finally:
            await asyncio.to_thread(self.version.stop)
            self.temp.cleanup()


def patch(agent, prompts, capsule, variant):
    if variant == 'rerun':
        return
    original_run, original_shown, OriginalWorker = agent.run_one, agent.shown_result, agent.AsyncWorker

    async def run_one(spec, cfg, http, mods):
        token = ROW.set(spec)
        try:
            return await original_run(spec, cfg, http, mods)
        finally:
            ROW.reset(token)

    class Workers(OriginalWorker):
        @classmethod
        async def start(cls, family, env, mode='library'):
            original = await OriginalWorker.start(family, env, mode=mode)
            return DrawnWorker(original, ROW.get(), capsule) if mode == 'second' else original

    def shown_result(arm, reply, second):
        if not reply.get('ok'):
            return original_shown(arm, reply, None)
        comparison, keys = compare_call(ROW.get()['family'], reply, second or {})
        visible = dict(ok=True, values=comparison['values']) if comparison['values'] else None
        if variant == 'gatellm':
            if visible is None:
                keys = sorted(reply['values'])
            reason = 'missing' if visible is None else 'disagreement' if keys else None
            second['gate_reason'] = reason
            if reason:
                return dict(withheld=True, outputs=keys, message=MISSING if reason == 'missing' else WITHHELD)
        shown = original_shown(arm, reply, visible)
        if shown.get('second_implementation') and comparison['units']:
            shown['second_implementation']['units'] = comparison['units']
        return shown

    agent.AsyncWorker, agent.run_one, agent.shown_result = Workers, run_one, shown_result
    if variant == 'gatellm':
        agent.system_prompt = lambda arm: prompts.system_prompt(arm) + '\n\n' + GATE_NOTICE


def main():
    argv = sys.argv[1:]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--variant', choices=ARMS, required=True)
    parser.add_argument('--capsule', type=Path, required=True)
    if '--' not in argv:
        parser.parse_args(argv)
        parser.error('the agent arguments follow --')
    sep = argv.index('--')
    args, rest = parser.parse_args(argv[:sep]), argv[sep+1:]
    capsule = args.capsule.resolve()
    base = argparse.ArgumentParser(add_help=False)
    base.add_argument('--manifest', type=Path, required=True)
    base.add_argument('--model', required=True)
    invocation, _ = base.parse_known_args(rest)
    rows = [json.loads(line) for line in invocation.manifest.read_text().splitlines()]
    check_manifest(rows, invocation.model, args.variant)
    sys.path[:0] = [str(capsule / 'harness'), str(capsule)]
    import agent, prompts
    patch(agent, prompts, capsule, args.variant)
    sys.argv = [str(capsule / 'harness/agent.py'), *rest]
    agent.main()


if __name__ == '__main__':
    main()

