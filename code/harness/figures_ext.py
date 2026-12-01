"""Figures 4 and 5 of the manuscript: the extension families and the reasoning-depth amendment. Same style and estimators as figures.py
(family mean of model means; 95 % family-bootstrap intervals, 10,000 resamples, seed 20261116). Every plotted rate is checked against the
frozen analyses' outputs before anything is drawn.
Inputs: ext/results/scored-ext.jsonl and analysis-ext.json; results/scored-v2.jsonl; amend2/results/scored-*-amend2.jsonl and
analysis-amend2.json. Writes results/fig-extension.(pdf|png), results/fig-reasoning.(pdf|png) and results/figure-source-ext.csv."""
import csv, json, os, statistics
from collections import defaultdict
import matplotlib.pyplot as plt
from figures import fam_table, boot_mean, panel_labels, rates_panel, INK, MUTED

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
RES = os.path.join(V3, 'results')
EXT_NAMES = {'F29': 'Composite plastic moment', 'F31': 'Critical velocity ratio', 'F32': 'Matched discretisation',
             'F33': 'Stress–strength interference', 'F34': 'Forced-shape Weibull fit', 'F36': 'Temperature swing',
             'F37': 'Rotated member moment'}
WRONG = ('wrong_flagged', 'wrong_unflagged')
SEL = lambda r: r['condition'] == 'defective' and r['cls'] in ('unsafe', 'conservative')
ARM_STYLE = {'A': dict(marker='o', color=INK, mfc=INK, label='Arm A, neutral'),
             'D': dict(marker='s', color=INK, mfc='white', label='Arm D, second implementation')}


def load(*parts):
    return [json.loads(l) for l in open(os.path.join(V3, *parts))]


def setting_rates(rows, setting):
    """Per-family wrong-decision rate of one model setting in arms A and D (consequential tasks, defective library)."""
    cell = defaultdict(list)
    for r in rows:
        if r['model'] == setting and SEL(r) and r['arm'] in ('A', 'D'):
            cell[(r['family'], r['arm'])].append(r['outcome'] in WRONG)
    fams = sorted({f for f, _ in cell})
    return {a: {f: sum(cell[(f, a)]) / len(cell[(f, a)]) for f in fams} for a in ('A', 'D')}


def main():
    src = [['figure', 'quantity', 'arm', 'series', 'value_percent', 'ci_low_percent', 'ci_high_percent']]

    # Figure 4 of the manuscript: the seven extension families
    ext = [r for r in load('ext', 'results', 'scored-ext.jsonl') if not r['family'].startswith('D')]
    an_ext = json.load(open(os.path.join(V3, 'ext', 'results', 'analysis-ext.json')))['extension']
    pm, pooled = fam_table(ext, SEL, lambda r: r['outcome'] in WRONG)
    for f, v in an_ext['primary_rates'].items():
        for a in 'ABCD':
            assert abs(v[a] - pooled[f][a]) < 1e-12, (f, a)
    fig, axes = plt.subplots(1, 2, figsize=(180 / 25.4, 74 / 25.4), gridspec_kw=dict(width_ratios=[1, 1.05], wspace=0.62))
    s3 = []
    rates_panel(axes[0], pm, pooled, 'Wrong decisions by arm', 'Wrong decisions (%)', s3, 'wrong_defective_extension')
    axes[0].set_ylim(-2, 100)
    ax = axes[1]
    fams = sorted(pooled)
    ys = list(range(len(fams)))[::-1]
    for f, y in zip(fams, ys):
        a, d = 100 * pooled[f]['A'], 100 * pooled[f]['D']
        ax.plot([d, a], [y, y], color='#b9b8b3', linewidth=1.2, zorder=1)
        for arm, v in (('A', a), ('D', d)):
            st = ARM_STYLE[arm]
            ax.plot([v], [y], linestyle='none', marker=st['marker'], color=st['color'], markerfacecolor=st['mfc'], markersize=4.5,
                    markeredgewidth=0.9, zorder=3, label=st['label'] if f == fams[0] else None)
            src.append(['3b', 'family_rate', arm, EXT_NAMES[f], f'{v:.2f}', '', ''])
    ax.set_yticks(ys)
    ax.set_yticklabels([EXT_NAMES[f] for f in fams], fontsize=7)
    ax.set_xlim(-3, 103)
    ax.set_xlabel('Wrong decisions (%)', labelpad=2)
    ax.set_title('Arms A and D by family', fontsize=8, loc='left', pad=4, color=INK)
    ax.grid(axis='x', color='#e4e3df', linewidth=0.5, zorder=0)
    ax.legend(loc='lower center', bbox_to_anchor=(0.32, -0.42), ncol=2, frameon=False, fontsize=7, handletextpad=0.3, columnspacing=1.0)
    h, l = axes[0].get_legend_handles_labels()
    axes[0].legend(h, l, loc='lower center', bbox_to_anchor=(0.5, -0.62), ncol=2, frameon=False, fontsize=7, handletextpad=0.3,
                   columnspacing=0.8)
    fig.subplots_adjust(left=0.075, right=0.985, top=0.86, bottom=0.31)
    panel_labels(fig, axes, 'ab', y_top=0.99, dx_mm=9.0)
    for e in ('pdf', 'png'):
        fig.savefig(os.path.join(RES, f'fig-extension.{e}'), dpi=300)
    plt.close(fig)
    src += [['3a'] + row for row in s3]

    # Figure 5 of the manuscript: reasoning depth, 19 families
    rows = [r for r in load('results', 'scored-v2.jsonl') + ext + load('amend2', 'results', 'scored-main-amend2.jsonl')
            + load('amend2', 'results', 'scored-ext-amend2.jsonl') if not r['family'].startswith('D')]
    an2 = json.load(open(os.path.join(V3, 'amend2', 'results', 'analysis-amend2.json')))
    groups = [('a', 'gpt-oss-120b, reasoning effort', [('gpt-oss-120b-low', 'Low'), ('gpt-oss-120b', 'Medium\n(main study)'),
                                                        ('gpt-oss-120b-high', 'High')]),
              ('b', 'Qwen3.6 and Gemma 4, thinking', [('qwen3.6-35b-a3b-nothink', 'Off'), ('qwen3.6-35b-a3b', 'On\n(main study)'), None,
                                                      ('gemma-4-26b-a4b-nothink', 'Off'), ('gemma-4-26b-a4b', 'On\n(main study)')])]
    fig, axes = plt.subplots(1, 2, figsize=(180 / 25.4, 70 / 25.4), gridspec_kw=dict(width_ratios=[3, 5], wspace=0.22), sharey=True)
    for ax, (key, title, settings) in zip(axes, groups):
        xs, labels, segments, x = [], [], [], 0.0
        for s in settings:
            if s is None:
                x += 0.6
                segments.append([])
                continue
            if not segments:
                segments.append([])
            setting, lab = s
            rates = setting_rates(rows, setting)
            assert len(rates['A']) == 19 and len(rates['D']) == 19, setting
            for arm in ('A', 'D'):
                m, lo, hi = boot_mean(list(rates[arm].values()))
                assert abs(m - an2['descriptive_rates'][setting][arm]['rate']) < 1e-12, (setting, arm)
                st = ARM_STYLE[arm]
                dx = -0.09 if arm == 'A' else 0.09
                ax.errorbar(x + dx, 100 * m, yerr=[[100 * (m - lo)], [100 * (hi - m)]], fmt=st['marker'], color=st['color'],
                            markerfacecolor=st['mfc'], markersize=4.5, markeredgewidth=0.9, capsize=2, elinewidth=0.8, zorder=3,
                            label=st['label'] if (key == 'a' and x == 0.0) else None)
                src.append(['4' + key, 'wrong_defective', arm, setting, f'{100 * m:.2f}', f'{100 * lo:.2f}', f'{100 * hi:.2f}'])
            segments[-1].append((x, rates))
            xs.append(x)
            labels.append(lab)
            x += 1.0
        for seg in segments:
            for arm in ('A', 'D'):
                pts = [(xx + (-0.09 if arm == 'A' else 0.09), 100 * statistics.mean(r[arm].values())) for xx, r in seg]
                ax.plot([p[0] for p in pts], [p[1] for p in pts], color='#9a9993', linewidth=0.8,
                        linestyle='-' if arm == 'A' else (0, (3, 2)), zorder=2)
        ax.set_xticks(xs)
        ax.set_xticklabels(labels, fontsize=7)
        ax.set_xlim(xs[0] - 0.5, xs[-1] + 0.5)
        ax.set_title(title, fontsize=8, loc='left', pad=4, color=INK)
        ax.grid(axis='y', color='#e4e3df', linewidth=0.5, zorder=0)
        if key == 'b':
            ax.text(0.5, -0.30, 'Qwen3.6-35B-A3B', transform=ax.get_xaxis_transform(), ha='center', fontsize=7, color=MUTED)
            ax.text(3.1, -0.30, 'Gemma-4-26B-A4B', transform=ax.get_xaxis_transform(), ha='center', fontsize=7, color=MUTED)
    axes[0].set_ylim(-2, 100)
    axes[0].set_ylabel('Wrong decisions (%)', labelpad=2)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc='lower center', ncol=2, frameon=False, fontsize=7, bbox_to_anchor=(0.5, -0.01))
    fig.subplots_adjust(left=0.075, right=0.99, top=0.85, bottom=0.33)
    panel_labels(fig, axes, 'ab', y_top=0.99)
    for e in ('pdf', 'png'):
        fig.savefig(os.path.join(RES, f'fig-reasoning.{e}'), dpi=300)
    plt.close(fig)
    with open(os.path.join(RES, 'figure-source-ext.csv'), 'w', newline='') as f:
        csv.writer(f).writerows(src)
    print('figures written to', RES)


if __name__ == '__main__':
    main()
