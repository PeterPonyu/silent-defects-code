#!/usr/bin/env python3
"""Rebuild the study's working layout from the code and data records, rerun the analyses and compare their outputs with the deposited results.

    python3 reproduce.py --data DATA --out DIR [--transcripts] [--rescore] [--figures] [--digests] [--python PY]
    python3 reproduce.py --list                 print the commands without running anything

--data DATA     folder of the data record (it holds results/ and, for --transcripts, the run-log archives); not needed when results/
                and transcripts/ lie beside this script
--out DIR       new folder for the working copy (DIR/work), the outputs (DIR/outputs) and the report (DIR/report.txt, DIR/report.json)
--transcripts   also run the analyses that replay the logged library calls (they read the run transcripts)
--rescore       also rescore the run transcripts with the amendment-1 scorers and compare with the deposited scored outcomes (needs --transcripts)
--figures       also redraw the figures and compare their source data (needs matplotlib; the figures use Arial if it is installed)
--digests       also check the digests recorded at each freeze and by the GPU servers against the rebuilt layout

The code and the data are two records. This script is part of the code record; the scored outcomes, the analysis outputs and the run
logs are in the data record (README.md, "Getting the data").

The study's scripts are run unchanged. They expect the layout in which they were written: the study folder (v3/) with its results next
to the code, and the GPU servers' output folders under box-results/. FILE-ORIGINS.tsv records where every deposited file sat in that
layout; this script copies (and decompresses) each file back to its place under DIR/work and checks it against the recorded SHA-256.
Nothing in either record is changed. Requires Python 3.10 or later with numpy and scipy."""
import argparse, glob, gzip, hashlib, json, math, os, re, subprocess, sys, tarfile, time

DEPOSIT = os.path.dirname(os.path.abspath(__file__))
DATA = DEPOSIT                                       # folder of the data record; set by --data
DATA_TOPS = ('results/', 'materials/', 'transcripts/')   # deposit paths that belong to the data record


def dep_path(rel):
    """Where a deposited file lies: data files under the data folder, everything else beside this script."""
    if not rel.startswith(DATA_TOPS):
        return os.path.join(DEPOSIT, rel)
    path = os.path.join(DATA, rel)
    if rel.startswith('transcripts/') and not os.path.exists(path):     # archives downloaded one by one: transcripts-NAME.tar.gz
        name = rel[len('transcripts/'):]
        for alt in (os.path.join(DATA, 'transcripts-' + name), os.path.join(DATA, name)):
            if os.path.exists(alt):
                return alt
    return path
MAIN_BOX = 'box-results/main/box-out'
EXT_BOX = 'box-results/extension/box-out'
A2_BOX = 'box-results/extension/box-out-amend2'
A3_BOX = 'box-results/rewriting/box-out'
A4_BOX = 'box-results/failure-modes/box-out'
POL_BOX = 'box-results/polarity/box-out'
A5_BOX = 'box-results/amend5/G/box-out'              # run logs and digests of the agent runs with model-written versions
A5_SCORED = 'box-results/amend5/scored'              # their scored outcomes and job records, as the analysis reads them

# Each step: working folder (relative to DIR/work), command, where its output goes, and the deposited file it is compared with.
# "{out}" is DIR/outputs, "{work}" is DIR/work, "{py}" the Python interpreter. "stdout" captures a script that prints its result;
# "produced" maps files a script writes into its own folder to the output folder.
MAIN_FIGS = ('fig-contrasts', 'fig-family-map', 'fig-reasoning', 'fig-rewriting', 'fig-pair-states', 'fig-tradeoffs')  # Figs 2-5, 7, 8
POL_A5_CSV = tuple(f'data-polarity-{x}.csv' for x in ('a', 'b', 'families')) + \
    tuple(f'data-agent-runs-{x}.csv' for x in ('a', 'b', 'c', 'd', 'families'))
STEPS = [
    dict(group='scored', name='Main study: amendment-1 analysis', cwd='v3',
         cmd=['{py}', 'harness/analysis_v2.py', 'results/scored-v2.jsonl', '--coverage', 's5/task-state-controls.json',
              '--out', '{out}/main/analysis-v2.json'],
         compare={'{out}/main/analysis-v2.json': 'results/main/analysis-v2.json'}),
    dict(group='scored', name='Main study: pre-specified secondary analyses', cwd='v3',
         cmd=['{py}', 'harness/secondary_v2.py', 'results/scored-v2.jsonl', '--out', '{out}/main/secondary-v2.json'],
         compare={'{out}/main/secondary-v2.json': 'results/main/secondary-v2.json'}),
    dict(group='scored', name='Extension: analysis (alone and pooled with the main study)', cwd='v3/ext',
         cmd=['{py}', 'harness/analysis_ext.py', 'results/scored-ext.jsonl', '--coverage', 's5/task-state-controls-ext.json',
              '--main-scored', 'main/scored-v2.jsonl', '--main-coverage', 'main/task-state-controls.json',
              '--out', '{out}/extension/analysis-ext.json'],
         compare={'{out}/extension/analysis-ext.json': 'results/extension/analysis-ext.json'}),
    dict(group='scored', name='Amendment 2: analysis', cwd='v3/amend2',
         env={'AMEND2_MAIN_HARNESS': '{work}/v3/harness', 'AMEND2_EXT_HARNESS': '{work}/v3/ext/harness'},
         cmd=['{py}', 'harness/analysis_amend2.py', '--main-default', '../results/scored-v2.jsonl',
              '--ext-default', '../ext/results/scored-ext.jsonl', '--main-new', 'results/scored-main-amend2.jsonl',
              '--ext-new', 'results/scored-ext-amend2.jsonl', '--cov-main', '../s5/task-state-controls.json',
              '--cov-ext', '../ext/s5/task-state-controls-ext.json', '--out', '{out}/amendment2/analysis-amend2.json'],
         compare={'{out}/amendment2/analysis-amend2.json': 'results/amendment2/analysis-amend2.json'}),
    dict(group='scored', name='Amendment 2: effort per run', cwd='v3/amend2',
         cmd=['{py}', 'harness/effort_amend2.py', '../results/scored-v2.jsonl', '../ext/results/scored-ext.jsonl',
              'results/scored-main-amend2.jsonl', 'results/scored-ext-amend2.jsonl'],
         stdout='{out}/amendment2/effort-amend2.json',
         compare={'{out}/amendment2/effort-amend2.json': 'results/amendment2/effort-amend2.json'}),
    dict(group='scored', name='Nineteen-family contrasts: exact sign-flip tests and t intervals', cwd='v3/harness',
         cmd=['{py}', 'exact_19.py'], stdout='{out}/main/exact-19-families.json',
         compare={'{out}/main/exact-19-families.json': 'results/main/exact-19-families.json'}),
    dict(group='scored', name='Amendment 3: analysis', cwd='v3/amend3',
         cmd=['{py}', 'harness/analysis_amend3.py', '--scored', '{work}/' + A3_BOX, '--orig-main', 'orig/scored-v2.jsonl',
              '--orig-ext', 'orig/scored-ext.jsonl', '--out', '{out}/amendment3/analysis-amend3.json'],
         compare={'{out}/amendment3/analysis-amend3.json': 'results/amendment3/analysis-amend3.json'}),
    dict(group='scored', name='Transcript coding: agreement and code counts', cwd='v3/coding',
         cmd=['{py}', 'agreement.py'], produced={'v3/coding/coding-summary.json': '{out}/coding/coding-summary.json'},
         compare={'{out}/coding/coding-summary.json': 'results/coding/coding-summary.json'}),
    dict(group='scored', name='Main study and extension: post hoc sensitivity model of shared failures', cwd='v3/harness',
         optional='shared_failure.py', cmd=['{py}', 'shared_failure.py'], stdout='{out}/main/shared-failure.json',
         compare={'{out}/main/shared-failure.json': 'results/main/shared-failure.json'}),
    dict(group='scored', name='Main study and extension: post hoc audit of the values reported with correct decisions', cwd='v3/harness',
         optional='value_audit.py', cmd=['{py}', 'value_audit.py'], produced={'v3/results/value-audit.json': '{out}/main/value-audit.json'},
         compare={'{out}/main/value-audit.json': 'results/main/value-audit.json'}),
    dict(group='transcripts', name='Main study and extension: post hoc gate replay and secondary contrasts', cwd='v3/harness',
         cmd=['{py}', 'posthoc.py'], stdout='{out}/main/posthoc.json',
         compare={'{out}/main/posthoc.json': 'results/main/posthoc.json'}),
    dict(group='transcripts', name='Main study: guard verdicts over all library calls', cwd='v3/harness', optional='guard_verdicts.py',
         cmd=['{py}', 'guard_verdicts.py', '--box', '{work}/' + MAIN_BOX, '--scored', '../results/scored-v2.jsonl',
              '--out', '{out}/main/guard-verdicts.json'],
         compare={'{out}/main/guard-verdicts.json': 'results/main/guard-verdicts.json'}),
    dict(group='transcripts', name="Amendment 3: replay of the withholding rule's condition", cwd='v3/amend3',
         cmd=['{py}', 'harness/posthoc_amend3.py', '--box', '{work}/' + A3_BOX, '--out', '{out}/amendment3/posthoc-amend3.json'],
         compare={'{out}/amendment3/posthoc-amend3.json': 'results/amendment3/posthoc-amend3.json'}),
    dict(group='transcripts', name='Amendment 4: analysis (with the tool-layer counts from the run transcripts)', cwd='v3/amend4',
         cmd=['{py}', 'harness/analysis_amend4.py', '--scored', '{work}/' + A4_BOX, '--runs', '{work}/' + A4_BOX,
              '--jobs', '{work}/' + A4_BOX + '/queue/done', '--out', '{out}/amendment4/analysis-amend4.json'],
         compare={'{out}/amendment4/analysis-amend4.json': 'results/amendment4/analysis-amend4.json'}),
    dict(group='transcripts', name='Polarity experiment: analysis (with the wording check over the run transcripts)', cwd='v3/polarity',
         cmd=['{py}', 'harness/analysis_polarity.py', '--dir', '{work}/' + POL_BOX, '--runs', '{work}/' + POL_BOX,
              '--out', '{out}/polarity/analysis-polarity.json'],
         compare={'{out}/polarity/analysis-polarity.json': 'results/polarity/analysis-polarity.json'}),
    dict(group='transcripts', name='Amendment 5: analysis of the agent runs (gate reasons and replayed rules from the run transcripts)',
         cwd='v3/amend5',
         cmd=['{py}', 'harness/analysis_amend5.py', '--scored', '{work}/' + A5_SCORED, '--runs', '{work}/' + A5_BOX,
              '--jobs', '{work}/' + A5_SCORED, '--out', '{out}/amendment5/analysis-amend5.json'],
         compare={'{out}/amendment5/analysis-amend5.json': 'results/amendment5/analysis-amend5.json',
                  '{out}/amendment5/analysis-amend5.txt': 'results/amendment5/analysis-amend5.txt'}),
    dict(group='rescore', name='Main study: amendment-1 scoring of the run transcripts', cwd='v3',
         cmd=['{py}', 'harness/score_v2.py', '{glob:' + MAIN_BOX + '/main-runs-*.jsonl}', '--checks', 's2/task-check.json',
              '--exposure', '{work}/' + MAIN_BOX + '/scored-main.jsonl', '--out', '{out}/rescore/scored-v2.jsonl'],
         compare={'{out}/rescore/scored-v2.jsonl': 'results/main/scored-v2.jsonl.gz'}),
    dict(group='rescore', name='Extension: scoring of the run transcripts', cwd='v3/ext',
         cmd=['{py}', 'harness/score_ext.py', '{glob:' + EXT_BOX + '/ext-runs-*.jsonl}', '--checks', 's2/task-check.json',
              '--exposure', '{work}/' + EXT_BOX + '/scored-ext-frozen.jsonl', '--out', '{out}/rescore/scored-ext.jsonl'],
         compare={'{out}/rescore/scored-ext.jsonl': 'results/extension/scored-ext.jsonl.gz'}),
    dict(group='rescore', name='Amendment 2: scoring of the main-family run transcripts', cwd='v3',
         cmd=['{py}', 'harness/score_v2.py', '{glob:' + A2_BOX + '/main-runs-*.jsonl}', '--checks', 's2/task-check.json',
              '--exposure', '{work}/' + A2_BOX + '/scored-main-frozen.jsonl', '--out', '{out}/rescore/scored-main-amend2.jsonl'],
         compare={'{out}/rescore/scored-main-amend2.jsonl': 'results/amendment2/scored-main-amend2.jsonl.gz'}),
    dict(group='rescore', name='Amendment 2: scoring of the extension-family run transcripts', cwd='v3/ext',
         cmd=['{py}', 'harness/score_ext.py', '{glob:' + A2_BOX + '/ext-runs-*.jsonl}', '--checks', 's2/task-check.json',
              '--exposure', '{work}/' + A2_BOX + '/scored-ext-frozen.jsonl', '--out', '{out}/rescore/scored-ext-amend2.jsonl'],
         compare={'{out}/rescore/scored-ext-amend2.jsonl': 'results/amendment2/scored-ext-amend2.jsonl.gz'}),
] + [
    dict(group='rescore', name=f"Amendment 3: scoring of the {'main-family' if study == 'main' else 'extension-family'} run transcripts, variant {v}",
         cwd='v3' if study == 'main' else 'v3/ext',
         cmd=['{py}', 'harness/score_v2.py' if study == 'main' else 'harness/score_ext.py',
              '{glob:' + A3_BOX + f'/{study}-runs-{v}-*.jsonl}}', '--checks', 's2/task-check.json',
              '--exposure', '{work}/' + A3_BOX + f'/scored-{study}-{v}-frozen.jsonl', '--out', f'{{out}}/rescore/scored-{study}-{v}.jsonl'],
         compare={f'{{out}}/rescore/scored-{study}-{v}.jsonl': f'results/amendment3/box-out/scored-{study}-{v}.jsonl.gz'})
    for study in ('main', 'ext') for v in ('rerun', 'rewrite', 'neutral', 'rule')
] + [
    dict(group='rescore', name=f"Amendment 4: scoring of the {'main-family' if study == 'main' else 'extension-family'} run transcripts, variant {v}",
         cwd='v3' if study == 'main' else 'v3/ext',
         cmd=['{py}', 'harness/score_v2.py' if study == 'main' else 'harness/score_ext.py',
              '{glob:' + A4_BOX + f'/{study}-runs-{v}-*.jsonl}}', '--checks', 's2/task-check.json',
              '--exposure', '{work}/' + A4_BOX + f'/scored-{study}-{v}-frozen.jsonl', '--out', f'{{out}}/rescore/amend4-scored-{study}-{v}.jsonl'],
         compare={f'{{out}}/rescore/amend4-scored-{study}-{v}.jsonl': f'results/amendment4/box-out/scored-{study}-{v}.jsonl.gz'})
    for study in ('main', 'ext') for v in ('rerun', 'shared', 'swap', 'gate', 'gateshared', 'gateswap')
] + [
    dict(group='rescore', name=f"Polarity experiment: scoring of the {'main-family' if study == 'main' else 'extension-family'} run "
                               f"transcripts, {v} wording",
         cwd='v3' if study == 'main' else 'v3/ext',
         cmd=['{py}', 'harness/score_v2.py' if study == 'main' else 'harness/score_ext.py',
              '{glob:' + POL_BOX + f'/{study}-runs-{v}-*.jsonl}}', '--checks',
              ('s2/task-check.json' if v == 'rerun' else
               ('' if study == 'main' else '../') + f'polarity/tasks/task-check-inverted-{study}.json'),
              '--exposure', '{work}/' + POL_BOX + f'/scored-{study}-{v}-frozen.jsonl', '--out', f'{{out}}/rescore/polarity-scored-{study}-{v}.jsonl'],
         compare={f'{{out}}/rescore/polarity-scored-{study}-{v}.jsonl': f'results/polarity/box-out/scored-{study}-{v}.jsonl.gz'})
    for study in ('main', 'ext') for v in ('rerun', 'inverted')
] + [
    dict(group='rescore', name=f"Amendment 5: scoring of the {'main-family' if study == 'main' else 'extension-family'} run transcripts, variant {v}",
         cwd='v3' if study == 'main' else 'v3/ext',
         cmd=['{py}', 'harness/score_v2.py' if study == 'main' else 'harness/score_ext.py',
              '{glob:' + A5_BOX + f'/{study}-runs-{v}-*.jsonl}}', '--checks', 's2/task-check.json',
              '--exposure', '{work}/' + A5_SCORED + f'/scored-{study}-{v}-frozen.jsonl', '--out', f'{{out}}/rescore/amend5-scored-{study}-{v}.jsonl'],
         compare={f'{{out}}/rescore/amend5-scored-{study}-{v}.jsonl': f'results/amendment5/scored/scored-{study}-{v}.jsonl.gz'})
    for study in ('main', 'ext') for v in ('rerun', 'llm', 'lib', 'gatellm', 'strat') if not (study == 'ext' and v == 'strat')
] + [
    dict(group='figures', name='Figure 1 (study design schematic; pure SVG, converted to PDF/PNG when Inkscape is installed)',
         cwd='v3/harness', cmd=['{py}', 'figure_design.py'],
         produced={'v3/results/fig-design.svg': '{out}/figures/fig-design.svg'},
         compare={'{out}/figures/fig-design.svg': 'results/main/fig-design.svg'}),
    dict(group='figures', name='Figures 2 to 5, 7 and 8 of the article (vector SVG, PDF, PNG, and figure-source-paper.csv)',
         cwd='v3/harness', cmd=['{py}', 'figures_paper.py'],
         produced={f'v3/results/{n}': '{out}/figures/' + n for n in
                   ('figure-source-paper.csv',) + tuple(f'{f}.{e}' for f in MAIN_FIGS for e in ('svg', 'pdf', 'png'))},
         compare=dict({'{out}/figures/figure-source-paper.csv': 'results/main/figure-source-paper.csv'},
                      **{'{out}/figures/' + f + '.png': 'results/main/' + f + '.png' for f in MAIN_FIGS})),
    dict(group='figures', name='Figures 6 and 10 of the article (polarity; agent runs with model-written versions) and their source data',
         cwd='v3/harness', cmd=['{py}', 'figure_agent_polarity.py'],
         produced=dict({f'v3/results/{f}.{e}': f'{{out}}/figures/{f}.{e}' for f in ('fig-polarity', 'fig-agent-versions')
                        for e in ('svg', 'pdf', 'png')},
                       **{f'v3/results/source-data/{n}': '{out}/figures/' + n for n in POL_A5_CSV}),
         compare=dict({'{out}/figures/' + n: 'results/main/source-data/' + n for n in POL_A5_CSV},
                      **{f'{{out}}/figures/{f}.png': f'results/main/{f}.png' for f in ('fig-polarity', 'fig-agent-versions')})),
    dict(group='figures', name='Figure 9 of the article (agent-free audit of the model-written versions) and its source data',
         cwd='v3/harness', cmd=['{py}', 'figure_second_versions.py'],
         produced={f'v3/results/{n}': '{out}/figures/' + n for n in
                   ('figure-source-second-versions.csv',) + tuple(f'fig-second-versions.{e}' for e in ('svg', 'pdf', 'png'))},
         compare={'{out}/figures/figure-source-second-versions.csv': 'results/main/figure-source-second-versions.csv',
                  '{out}/figures/fig-second-versions.png': 'results/main/fig-second-versions.png'}),
]


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def read_origins():
    rows = []
    with open(os.path.join(DEPOSIT, 'FILE-ORIGINS.tsv'), encoding='utf-8') as f:
        header = f.readline().rstrip('\n').split('\t')
        for line in f:
            if line.strip():
                rows.append(dict(zip(header, line.rstrip('\n').split('\t'))))
    return rows


def deposited_bytes(rel):
    data = open(dep_path(rel), 'rb').read()
    return gzip.decompress(data) if rel.endswith('.gz') else data


def safe_target(work, original):
    norm = os.path.normpath(original)
    if os.path.isabs(norm) or norm.startswith('..'):
        raise SystemExit(f'unsafe path in FILE-ORIGINS.tsv: {original}')
    return os.path.join(work, norm)


def rebuild(work, rows, with_transcripts, log):
    """Copy every deposited file back to its original place under work/; returns counts and problems."""
    done, problems, archives = 0, [], {}
    for r in rows:
        if r['how'] == 'archive-member':
            archives.setdefault(r['deposit_path'], []).append(r)
            continue
        target = safe_target(work, r['original_path'])
        os.makedirs(os.path.dirname(target), exist_ok=True)
        data = deposited_bytes(r['deposit_path'])
        with open(target, 'wb') as f:
            f.write(data)
        done += 1
        if r['how'] in ('copy', 'gzip') and sha256_bytes(data) != r['original_sha256']:
            problems.append(f"{r['original_path']}: rebuilt file does not match its recorded SHA-256")
    log(f'rebuilt {done} files from code/ and results/ under {work}')
    if with_transcripts:
        for arc, members in sorted(archives.items()):
            path = dep_path(arc)
            name = arc[len('transcripts/'):]
            parts = next((found for base in (os.path.join(DATA, arc), os.path.join(DATA, 'transcripts-' + name), os.path.join(DATA, name))
                          if (found := sorted(glob.glob(base + '.part*')))), [])
            if not os.path.exists(path) and parts:          # an archive split for size: join the parts in the output folder
                path = os.path.join(work, '..', os.path.basename(arc))
                with open(path, 'wb') as out:
                    for p in parts:
                        out.write(open(p, 'rb').read())
            if not os.path.exists(path):
                problems.append(f'{arc}: transcript archive not found in {DATA} (put the archives of the data record there)')
                continue
            want = {m['original_path']: m['original_sha256'] for m in members}
            with tarfile.open(path, 'r:*') as tar:
                for m in tar.getmembers():
                    if not m.isfile() or m.name not in want:
                        continue
                    target = safe_target(work, m.name)
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    data = tar.extractfile(m).read()
                    with open(target, 'wb') as f:
                        f.write(data)
                    if sha256_bytes(data) != want.pop(m.name):
                        problems.append(f'{m.name}: extracted file does not match its recorded SHA-256')
            problems += [f'{arc}: member {n} missing' for n in sorted(want)]
            log(f'extracted {len(members) - len(want)} run transcripts from {arc}')
    return problems


def expand(arg, ctx):
    m = re.fullmatch(r'\{glob:(.+)\}', arg)
    if m:
        return sorted(glob.glob(os.path.join(ctx['work'], m.group(1))))
    return [arg.format(**ctx)]


def flat_json_diff(a, b, path='', out=None):
    out = [] if out is None else out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b), key=str):
            if k not in a or k not in b:
                out.append((f'{path}/{k}', 'only in one file', None))
            else:
                flat_json_diff(a[k], b[k], f'{path}/{k}', out)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append((path, f'list lengths {len(a)} and {len(b)}', None))
        for i, (x, y) in enumerate(zip(a, b)):
            flat_json_diff(x, y, f'{path}[{i}]', out)
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        if a != b and not (isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b)):
            out.append((path, f'{a!r} vs {b!r}', abs(a - b)))
    elif a != b:
        out.append((path, f'{str(a)[:60]!r} vs {str(b)[:60]!r}', None))
    return out


def compare(produced, deposited_rel):
    if not os.path.exists(produced):
        return 'MISSING', 'the step did not write this file'
    if not os.path.exists(dep_path(deposited_rel)):
        return 'NOT DEPOSITED', deposited_rel
    a, b = open(produced, 'rb').read(), deposited_bytes(deposited_rel)
    if a == b:
        return 'IDENTICAL', f'{len(a)} bytes'
    if produced.endswith('.jsonl'):
        la, lb = sorted(a.decode().splitlines()), sorted(b.decode().splitlines())
        if la == lb:
            return 'SAME RECORDS', 'same lines in a different order'
        ra = sorted(json.dumps(json.loads(x), sort_keys=True) for x in la)
        rb = sorted(json.dumps(json.loads(x), sort_keys=True) for x in lb)
        if ra == rb:
            return 'SAME RECORDS', 'same records, different formatting or order'
        return 'DIFFERS', f'{len(set(ra) ^ set(rb))} records differ ({len(ra)} vs {len(rb)} records)'
    if produced.endswith('.json'):
        try:
            ja, jb = json.loads(a), json.loads(b)
        except ValueError:
            return 'DIFFERS', 'not valid JSON'
        if ja == jb:
            return 'SAME VALUES', 'formatting differs'
        d = flat_json_diff(ja, jb)
        nums = [x[2] for x in d if x[2] is not None]
        detail = f'{len(d)} values differ' + (f', largest absolute difference {max(nums):.3g}' if nums else '')
        return 'DIFFERS', detail + '; first: ' + '; '.join(f'{p} ({w})' for p, w, _ in d[:3])
    if produced.endswith(('.png', '.pdf')):
        return 'DIFFERS', 'binary image differs (fonts and library versions change the bytes; compare the source data instead)'
    la, lb = a.decode(errors='replace').splitlines(), b.decode(errors='replace').splitlines()
    return 'DIFFERS', f'{sum(1 for x, y in zip(la, lb) if x != y) + abs(len(la) - len(lb))} lines differ'


def run_step(step, ctx, log):
    cmd = [x for arg in step['cmd'] for x in expand(arg, ctx)]
    cwd = os.path.join(ctx['work'], step['cwd'])
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', MPLBACKEND='Agg')
    env.update({k: v.format(**ctx) for k, v in step.get('env', {}).items()})
    for dst in list(step.get('compare', {})) + [step.get('stdout', '')]:
        if dst:
            os.makedirs(os.path.dirname(dst.format(**ctx)), exist_ok=True)
    for src in step.get('produced', {}):            # keep the deposited copy aside, so the comparison sees what the step wrote
        p = os.path.join(ctx['work'], src)
        if os.path.exists(p):
            os.replace(p, p + '.deposited')
    t0 = time.time()
    stdout = open(step['stdout'].format(**ctx), 'wb') if step.get('stdout') else subprocess.PIPE
    proc = subprocess.run(cmd, cwd=cwd, env=env, stdout=stdout, stderr=subprocess.PIPE)
    if step.get('stdout'):
        stdout.close()
    for src, dst in step.get('produced', {}).items():
        p, d = os.path.join(ctx['work'], src), dst.format(**ctx)
        if os.path.exists(p):
            os.makedirs(os.path.dirname(d), exist_ok=True)
            with open(p, 'rb') as f, open(d, 'wb') as g:
                g.write(f.read())
    shown = ' '.join(os.path.relpath(c, ctx['work']) if os.path.isabs(c) and c.startswith(ctx['work']) else c for c in cmd)
    res = dict(name=step['name'], group=step['group'], cwd=step['cwd'], command=shown, exit=proc.returncode,
               seconds=round(time.time() - t0, 1), stderr_tail=proc.stderr.decode(errors='replace')[-1500:], comparisons=[])
    for produced, deposited in step.get('compare', {}).items():
        status, detail = compare(produced.format(**ctx), deposited)
        res['comparisons'].append(dict(output=os.path.relpath(produced.format(**ctx), ctx['outroot']), deposited=deposited,
                                       status=status, detail=detail))
    log(f"[{'ok' if proc.returncode == 0 else 'exit ' + str(proc.returncode)}] {step['name']} ({res['seconds']} s)")
    for c in res['comparisons']:
        log(f"      {c['status']:<13} {c['deposited']}  {c['detail']}")
    if proc.returncode:
        log('      ' + res['stderr_tail'].strip().replace('\n', '\n      ')[-800:])
    return res


DIGEST_LINE = re.compile(r'^([0-9a-f]{64})\s+\*?(.+?)\s*$')
FROZEN_LINE = re.compile(r'^(\S+) sha256 ([0-9a-f]{64})\s*$')


def check_digests(work, log):
    """Verify every recorded digest list in the rebuilt layout; a path that is not in the deposit is looked up by content."""
    by_hash = {}
    for root, _, files in os.walk(work):
        for n in files:
            p = os.path.join(root, n)
            by_hash.setdefault(sha256_file(p), []).append(os.path.relpath(p, work))
    lists = sorted(set(glob.glob(os.path.join(work, 'v3', '**', '*SHA256*.txt'), recursive=True)
                       + glob.glob(os.path.join(work, 'v3', '**', 'FROZEN*.txt'), recursive=True)
                       + glob.glob(os.path.join(work, 'box-results', '**', 'OUT-SHA256-*.txt'), recursive=True)
                       + glob.glob(os.path.join(work, 'box-results', '**', 'capsule', '*', '*SHA256*.txt'), recursive=True)))
    report = []
    for lst in lists:
        base, counts, notes = os.path.dirname(lst), dict(ok=0, mismatch=0, elsewhere=0, absent=0), []
        for line in open(lst, encoding='utf-8', errors='replace'):
            m, f = DIGEST_LINE.match(line), FROZEN_LINE.match(line)
            if m:
                digest, rel = m.group(1), m.group(2)
            elif f:
                rel, digest = f.group(1), f.group(2)
            else:
                continue
            p = os.path.normpath(os.path.join(base, rel))
            if os.path.isfile(p):
                if sha256_file(p) == digest:
                    counts['ok'] += 1
                else:
                    counts['mismatch'] += 1
                    notes.append(f'MISMATCH {rel}')
            elif digest in by_hash:
                counts['elsewhere'] += 1
                notes.append(f'{rel}: identical copy at {by_hash[digest][0]}')
            else:
                counts['absent'] += 1
                notes.append(f'not in the deposit: {rel}')
        rel_list = os.path.relpath(lst, work)
        report.append(dict(list=rel_list, **counts, notes=notes))
        log(f"  {rel_list}: {counts['ok']} ok, {counts['elsewhere']} found as identical copies, {counts['mismatch']} mismatched, "
            f"{counts['absent']} not in the deposit")
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out')
    ap.add_argument('--data', help='folder of the data record (default: the folder of this script)')
    ap.add_argument('--transcripts', action='store_true')
    ap.add_argument('--rescore', action='store_true')
    ap.add_argument('--figures', action='store_true')
    ap.add_argument('--digests', action='store_true')
    ap.add_argument('--python', default=sys.executable)
    ap.add_argument('--list', action='store_true', help='print the commands without running anything')
    ap.add_argument('--list-markdown', action='store_true', help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.list or a.list_markdown:
        for s in STEPS:
            cmd = ' '.join(c.replace('{py}', 'python3').replace('{work}/', '../' * s['cwd'].count('/') + '../').replace('{out}', 'OUTPUTS')
                           if not c.startswith('{glob:') else
                           ('../' * (s['cwd'].count('/') + 1)) + c[6:-1] for c in s['cmd'])
            env = ' '.join(f"{k}={v.replace('{work}/', '../' * (s['cwd'].count('/') + 1))}" for k, v in s.get('env', {}).items())
            line = f"cd {s['cwd']} && {env + ' ' if env else ''}{cmd}" + (f" > {s['stdout'].replace('{out}', 'OUTPUTS')}" if s.get('stdout') else '')
            written = [os.path.relpath(p, s['cwd']) for p in s.get('produced', {}) if not p.endswith(('.pdf', '.png'))]
            figs = ' and the figure files' if any(p.endswith(('.pdf', '.png')) for p in s.get('produced', {})) else ''
            flag = {'scored': '', 'transcripts': ' (with --transcripts)', 'rescore': ' (with --rescore)', 'figures': ' (with --figures)'}
            if a.list_markdown:
                note = (' (writes ' + ', '.join(f'`{w}`' for w in written) + figs + ' in place)') if written else ''
                print(f"- {s['name']}{flag[s['group']]}:\n  `{line}`{note}")
            else:
                note = (' (writes ' + ', '.join(written) + figs + ' in place)') if written else ''
                print(f"# {s['name']}{flag[s['group']]}{note}\n{line}\n")
        return 0
    if not a.out:
        ap.error('--out DIR is required (a new folder)')
    if a.rescore and not a.transcripts:
        ap.error('--rescore needs --transcripts')
    global DATA
    DATA = os.path.abspath(a.data) if a.data else DEPOSIT
    if not os.path.isdir(os.path.join(DATA, 'results')):
        raise SystemExit(f'no results/ folder in {DATA}: download and unpack the data record (README.md, "Getting the data") and '
                         'give its folder with --data')
    outroot = os.path.abspath(a.out)
    work, outputs = os.path.join(outroot, 'work'), os.path.join(outroot, 'outputs')
    if os.path.exists(work) or os.path.exists(outputs):
        raise SystemExit(f'{outroot} already holds a working copy; choose a new --out folder')
    os.makedirs(work)
    os.makedirs(outputs)
    lines = []

    def log(msg):
        print(msg, flush=True)
        lines.append(msg)

    log(f'code record: {DEPOSIT}\ndata record: {DATA}\nPython: {a.python}')
    problems = rebuild(work, read_origins(), a.transcripts, log)
    for p in problems:
        log('  PROBLEM ' + p)
    ctx = dict(py=a.python, work=work, out=outputs, outroot=outroot)
    groups = {'scored'} | ({'transcripts'} if a.transcripts else set()) | ({'rescore'} if a.rescore else set()) \
        | ({'figures'} if a.figures else set())
    results = []
    for step in STEPS:
        if step['group'] not in groups:
            continue
        if step.get('optional') and not os.path.exists(os.path.join(work, step['cwd'], step['optional'])):
            log(f"[skip] {step['name']}: {step['optional']} is not in this deposit")
            continue
        results.append(run_step(step, ctx, log))
    digests = None
    if a.digests:
        log('recorded digests:')
        digests = check_digests(work, log)
    comps = [c for r in results for c in r['comparisons']]
    bad = [c for c in comps if c['status'] not in ('IDENTICAL', 'SAME VALUES', 'SAME RECORDS')
           and not (c['deposited'].endswith('.png') and c['status'] == 'DIFFERS')]
    failed = [r for r in results if r['exit']]
    log(f'\n{len(results)} steps run, {len(failed)} failed; {len(comps)} outputs compared: '
        f"{sum(c['status'] == 'IDENTICAL' for c in comps)} identical, "
        f"{sum(c['status'] in ('SAME VALUES', 'SAME RECORDS') for c in comps)} same values or records, {len(bad)} different or missing"
        + (f"; {sum(c['status'] == 'DIFFERS' for c in comps if c['deposited'].endswith('.png'))} figure images differ in their bytes"
           if a.figures else ''))
    json.dump(dict(python=a.python, python_version=subprocess.run([a.python, '-c', 'import sys; print(sys.version.split()[0])'],
                                                                   capture_output=True, text=True).stdout.strip(),
                   rebuild_problems=problems, steps=results, digests=digests),
              open(os.path.join(outroot, 'report.json'), 'w'), indent=1)
    open(os.path.join(outroot, 'report.txt'), 'w').write('\n'.join(lines) + '\n')
    return 1 if (bad or failed or problems) else 0


if __name__ == '__main__':
    sys.exit(main())
