"""Figures for the manuscript, from the amendment-1 outputs (results/analysis-v2.json, results/scored-v2.jsonl).
Writes results/fig-rates.(pdf|png), results/fig-families.(pdf|png) and results/figure-source.csv (every plotted number).
Pooled rates: family mean of model means; 95 % intervals by family bootstrap (10,000 resamples, seed 20261116)."""
import csv, json, os, random, statistics
from collections import defaultdict
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(os.path.dirname(HERE), 'results')
for f in font_manager.findSystemFonts():
    if 'arial' in os.path.basename(f).lower():
        font_manager.fontManager.addfont(f)
plt.rcParams.update({'font.family': 'Arial', 'font.size': 8, 'axes.linewidth': 0.6, 'xtick.major.width': 0.6, 'ytick.major.width': 0.6,
                     'axes.spines.top': False, 'axes.spines.right': False, 'pdf.fonttype': 42, 'svg.fonttype': 'none'})
ARMS = ['A', 'B', 'C', 'D']
ARM_LABEL = {'A': 'A\nneutral', 'B': 'B\nchecking\ninstructions', 'C': 'C\n+ guard', 'D': 'D\n+ second\nimplementation'}
MINUS = '−'
GUARD_FAMILIES = {'F01', 'F11', 'F17', 'F23', 'F24'}   # guard identities apply at the task states (pre-named subset)
MODELS = [('gpt-oss-120b', 'gpt-oss-120b', '#2a78d6', 'o'), ('qwen3.6-35b-a3b', 'Qwen3.6-35B-A3B', '#eb6834', 's'),
          ('gemma-4-26b-a4b', 'Gemma-4-26B-A4B', '#1baf7a', '^')]
INK, MUTED = '#0b0b0b', '#52514e'
NAMES = {'F01': 'Virial gas enthalpy', 'F02': 'Coal heating value', 'F03': 'Diffuser loss', 'F04': 'Cone and wedge meters',
         'F11': 'Humid-air wet bulb', 'F16': 'Turbulence kinetic energy', 'F17': 'Gas-mixture heat capacity', 'F23': 'Steam density from (p, h)',
         'F24': 'Steam enthalpy, US units', 'F25': 'Wet bulb, Fahrenheit input', 'F30': 'Glycol viscosity', 'F35': 'Imperial gallon'}


def fam_table(rows, sel, num):
    by = defaultdict(list)
    for r in rows:
        if sel(r):
            by[(r['family'], r['arm'], r['model'])].append(r)
    fams = sorted({k[0] for k in by})
    per_model = {m: {f: {a: sum(1 for x in by[(f, a, m)] if num(x)) / len(by[(f, a, m)]) for a in ARMS} for f in fams} for m, *_ in MODELS}
    pooled = {f: {a: statistics.mean(per_model[m][f][a] for m, *_ in MODELS) for a in ARMS} for f in fams}
    return per_model, pooled


def boot_mean(vals, n=10000, seed=20261116):
    rng, k = random.Random(seed), len(vals)
    ms = sorted(statistics.mean(rng.choice(vals) for _ in range(k)) for _ in range(n))
    return statistics.mean(vals), ms[int(0.025 * n)], ms[int(0.975 * n) - 1]


def panel_labels(fig, axes, labels, y_top, dx_mm=6.0):
    """Panel labels in the header margin above the panel titles, a fixed distance left of each panel's left spine."""
    width_mm = fig.get_figwidth() * 25.4
    for ax, s in zip(axes, labels):
        fig.text(ax.get_position().x0 - dx_mm / width_mm, y_top, s, fontsize=10, fontweight='bold', va='top', ha='left')


def rates_panel(ax, per_model, pooled, title, ylabel, src, key):
    x = range(len(ARMS))
    for j, (m, label, color, marker) in enumerate(MODELS):
        ys = [100 * statistics.mean(per_model[m][f][a] for f in per_model[m]) for a in ARMS]
        ax.plot([i - 0.18 + 0.12 * j for i in x], ys, linestyle='none', marker=marker, markersize=4.5, color=color, label=label,
                markeredgecolor='white', markeredgewidth=0.5, zorder=3)
        for a, y in zip(ARMS, ys):
            src.append([key, a, label, f'{y:.2f}', '', ''])
    for i, a in enumerate(ARMS):
        m, lo, hi = boot_mean([pooled[f][a] for f in pooled])
        ax.errorbar(i + 0.22, 100 * m, yerr=[[100 * (m - lo)], [100 * (hi - m)]], fmt='D', color=INK, markersize=4, capsize=2, elinewidth=0.9,
                    zorder=4, label='pooled, 95 % CI' if i == 0 else None)
        src.append([key, a, 'pooled', f'{100 * m:.2f}', f'{100 * lo:.2f}', f'{100 * hi:.2f}'])
    ax.set_xticks(list(x))
    ax.set_xticklabels([ARM_LABEL[a] for a in ARMS], fontsize=7)
    ax.set_ylabel(ylabel, labelpad=2)
    ax.set_title(title, fontsize=8, loc='left', pad=4, color=INK)
    ax.grid(axis='y', color='#e4e3df', linewidth=0.5, zorder=0)
    ax.set_xlim(-0.5, len(ARMS) - 0.4)


def main():
    rows = [json.loads(l) for l in open(os.path.join(RES, 'scored-v2.jsonl'))]
    rows = [r for r in rows if not r['family'].startswith('D')]
    an = json.load(open(os.path.join(RES, 'analysis-v2.json')))
    src = [['quantity', 'arm', 'series', 'value_percent', 'ci_low_percent', 'ci_high_percent']]
    wrong = lambda r: r['outcome'] in ('wrong_flagged', 'wrong_unflagged')
    pm, pooled = fam_table(rows, lambda r: r['condition'] == 'defective' and r['cls'] in ('unsafe', 'conservative'), wrong)
    pm_c, pooled_c = fam_table(rows, lambda r: r['condition'] == 'corrected', lambda r: r['outcome'] != 'correct')
    fig, axes = plt.subplots(1, 2, figsize=(180 / 25.4, 72 / 25.4), gridspec_kw=dict(width_ratios=[1, 1], wspace=0.32))
    rates_panel(axes[0], pm, pooled, 'Defective library, consequential tasks', 'Wrong decisions (%)', src, 'wrong_defective')
    axes[0].set_ylim(-2, 100)
    rates_panel(axes[1], pm_c, pooled_c, 'Corrected library, all tasks', 'Runs not correct (%)', src, 'not_correct_corrected')
    axes[1].set_ylim(-0.15, 5)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc='lower center', ncol=4, frameon=False, fontsize=7, bbox_to_anchor=(0.5, -0.02))
    fig.subplots_adjust(left=0.08, right=0.99, top=0.85, bottom=0.30)
    panel_labels(fig, axes, 'ab', y_top=0.99)
    for ext in ('pdf', 'png'):
        fig.savefig(os.path.join(RES, f'fig-rates.{ext}'), dpi=300)
    plt.close(fig)

    fams = sorted(an['primary']['B-A']['per_family'])
    fig, axes = plt.subplots(1, 3, figsize=(180 / 25.4, 96 / 25.4), sharey=True, gridspec_kw=dict(wspace=0.16))
    titles = {'B-A': f'Checking instructions\n(B {MINUS} A)', 'C-A': f'Checking instructions\n+ guard (C {MINUS} A)',
              'D-A': f'Checking instructions + second\nimplementation (D {MINUS} A)'}
    styles = {True: dict(marker='D', color='#eb6834', markersize=4.2, label='Guard identities apply'),
              False: dict(marker='o', color='#2a78d6', markersize=4.5, label='Guard identities do not apply')}
    for ax, lab in zip(axes, ['B-A', 'C-A', 'D-A']):
        c = an['primary'][lab]
        ys = list(range(len(fams)))[::-1]
        vals = [100 * c['per_family'][f] for f in fams]
        ax.axvline(0, color=INK, linewidth=0.8, linestyle=(0, (3, 2)), zorder=1)
        for guard in (False, True):
            pts = [(v, y) for f, v, y in zip(fams, vals, ys) if (f in GUARD_FAMILIES) == guard]
            st = styles[guard]
            ax.plot([p[0] for p in pts], [p[1] for p in pts], linestyle='none', marker=st['marker'], color=st['color'],
                    markersize=st['markersize'], markeredgecolor='white', markeredgewidth=0.5, zorder=3, label=st['label'])
        m, (lo, hi) = 100 * c['mean_difference'], [100 * v for v in c['ci95_bootstrap']]
        ax.axvspan(lo, hi, color='#d9d8d4', alpha=0.6, zorder=0, linewidth=0)
        ax.axvline(m, color=INK, linewidth=1.0, zorder=2)
        ax.set_title(titles[lab], fontsize=8, loc='left', pad=4)
        ax.set_xlim(-100, 10)
        ax.grid(axis='x', color='#e4e3df', linewidth=0.5, zorder=0)
        for f, v in zip(fams, vals):
            src.append([f'family_difference_{lab}', '', NAMES[f], f'{v:.2f}', '', ''])
        src.append([f'pooled_difference_{lab}', '', 'pooled', f'{m:.2f}', f'{lo:.2f}', f'{hi:.2f}'])
    axes[0].set_yticks(list(range(len(fams)))[::-1])
    axes[0].set_yticklabels([NAMES[f] for f in fams], fontsize=7)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h[::-1], l[::-1], loc='lower center', ncol=2, frameon=False, fontsize=7, bbox_to_anchor=(0.595, -0.01))
    fig.supxlabel('Difference in wrong decisions from arm A (percentage points)', fontsize=8, x=0.595, y=0.075)
    fig.subplots_adjust(left=0.205, right=0.985, top=0.84, bottom=0.21)
    panel_labels(fig, axes, 'abc', y_top=0.98)
    for ext in ('pdf', 'png'):
        fig.savefig(os.path.join(RES, f'fig-families.{ext}'), dpi=300)
    plt.close(fig)
    with open(os.path.join(RES, 'figure-source.csv'), 'w', newline='') as f:
        csv.writer(f).writerows(src)
    print('figures written to', RES)


if __name__ == '__main__':
    main()
