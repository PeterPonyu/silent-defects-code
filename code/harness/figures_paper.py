"""Figures 2 to 5 of the article (revision 20).
  fig-contrasts            Figure 2: wrong decisions by arm, contrasts between arms, cost on corrected releases
  fig-family-map           Figure 3: every family under every arm; task class and warnings; runs that received a defective value
  fig-reasoning-rewriting  Figure 4: reasoning settings; original and rewritten texts; primary contrasts of the rewriting experiment;
                           outcomes in arm D and its two variants
  fig-pair-states          Figure 5: the failure-mode experiment
Nothing is estimated here that the analyses do not already hold: pooled rates are the family mean of model means with the family
bootstrap of figures.py (checked against the analyses' own rates), and every contrast, interval and p-value is read from
results/analysis-v2.json, results/secondary-v2.json, ext/results/analysis-ext.json, amend2/results/analysis-amend2.json,
amend3/results/analysis-amend3.json, amend3/results/posthoc-amend3.json and amend4/results/analysis-amend4.json.
The canvas is 110 mm wide: placed at the width of the page, text of 6.6 pt prints at about 9 pt.
Writes results/<name>.(pdf|png) and results/figure-source-paper.csv (every plotted number)."""
import csv, json, os, statistics
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.colors import LinearSegmentedColormap
from figures import fam_table, boot_mean, INK, MUTED, NAMES, GUARD_FAMILIES, MODELS, ARMS
from figures_ext import EXT_NAMES, load, SEL, WRONG, setting_rates

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
RES = os.path.join(V3, 'results')
MM = 0.611 / 25.4     # layout unit: 180 units are 110 mm
GRID, SOFT = '#e4e3df', '#b9b8b3'
C_WRONG, C_WITHHELD, C_INVALID, C_CORRECT = '#eb6834', '#2a78d6', '#52514e', '#d9d8d4'      # the outcome colours of every figure
T_FLAG = '#f6b89f'
MODEL_MARK = {'gpt-oss-120b': 'o', 'qwen3.6-35b-a3b': 's', 'gemma-4-26b-a4b': '^'}
MINUS = '−'
FS = 6.6              # text size (pt); about 9 pt on the page
SRC = [['figure', 'panel', 'quantity', 'row', 'series', 'value', 'ci_low', 'ci_high']]


def axmm(fig, x, y, w, h):
    """Axes placed in layout units from the top-left corner of the figure."""
    W, H = fig.get_figwidth() / MM, fig.get_figheight() / MM
    return fig.add_axes([x / W, 1 - (y + h) / H, w / W, h / H])


def head(ax, s, title, dx=-14.0, dy=4.0):
    """Panel letter and title above an axes, the letter dx units left of its left spine."""
    fig = ax.figure
    W, H = fig.get_figwidth() / MM, fig.get_figheight() / MM
    p = ax.get_position()
    fig.text(p.x0 + dx / W, p.y1 + dy / H, s, fontsize=9, fontweight='bold', va='bottom', ha='left')
    fig.text(p.x0 + (dx + 7.0) / W, p.y1 + (dy + 0.3) / H, title, fontsize=7.4, va='bottom', ha='left', color=INK)


def save(fig, name):
    for e in ('pdf', 'png'):            # trimmed to the drawing, so that no blank margin is placed on the page
        fig.savefig(os.path.join(RES, f'{name}.{e}'), dpi=300, bbox_inches='tight', pad_inches=0.02)
    plt.close(fig)


def pt(ax, x, y, lo, hi, filled, horizontal=False, marker='D', size=4.4):
    kw = dict(fmt=marker, color=INK, markerfacecolor=INK if filled else 'white', markersize=size, markeredgewidth=0.9, capsize=1.8,
              elinewidth=0.9, zorder=4)
    if horizontal:
        ax.errorbar(x, y, xerr=[[x - lo], [hi - x]], **kw)
    else:
        ax.errorbar(x, y, yerr=[[y - lo], [hi - y]], **kw)


def cohorts():
    main = [r for r in load('results', 'scored-v2.jsonl') if not r['family'].startswith('D')]
    ext = [r for r in load('ext', 'results', 'scored-ext.jsonl') if not r['family'].startswith('D')]
    A = json.load(open(os.path.join(RES, 'analysis-v2.json')))
    E = json.load(open(os.path.join(V3, 'ext', 'results', 'analysis-ext.json')))['extension']
    wrong = lambda r: r['outcome'] in WRONG
    co = [('main study, 12 families', True, fam_table(main, SEL, wrong)), ('extension, 7 families', False, fam_table(ext, SEL, wrong))]
    for f, v in A['primary_rates'].items():
        assert all(abs(v[a] - co[0][2][1][f][a]) < 1e-12 for a in ARMS), f
    for f, v in E['primary_rates'].items():
        assert all(abs(v[a] - co[1][2][1][f][a]) < 1e-12 for a in ARMS), f
    return main, ext, A, E, co


# ------------------------------------------------------------------------------------------------ Figure 2
def contrasts():
    main, ext, A, E, co = cohorts()
    fig = plt.figure(figsize=(180 * MM, 141 * MM))
    ax = axmm(fig, 20, 11, 64, 58)
    for label, filled, (per_model, pooled) in co:
        side = -1 if filled else 1
        for i, a in enumerate(ARMS):
            for j, m in enumerate(MODEL_MARK):
                y = 100 * statistics.mean(per_model[m][f][a] for f in per_model[m])
                ax.plot([i + side * (0.20 + 0.075 * j)], [y], linestyle='none', marker=MODEL_MARK[m], markersize=3.2, color='#8d8c86',
                        markerfacecolor='#8d8c86' if filled else 'white', markeredgewidth=0.7, zorder=3)
                SRC.append(['2', 'a', 'wrong_defective_percent', a, f'{label}; {m}', f'{y:.2f}', '', ''])
            mean, lo, hi = boot_mean([pooled[f][a] for f in pooled])
            pt(ax, i + side * 0.09, 100 * mean, 100 * lo, 100 * hi, filled)
            SRC.append(['2', 'a', 'wrong_defective_percent', a, f'{label}; pooled', f'{100 * mean:.2f}', f'{100 * lo:.2f}', f'{100 * hi:.2f}'])
    ax.set_xticks(range(4))
    ax.set_xticklabels(ARMS, fontsize=7.4)
    ax.set_xlabel('Arm', labelpad=1, fontsize=7.4)
    ax.set_xlim(-0.55, 3.55)
    ax.set_ylim(-2, 100)
    ax.tick_params(axis='y', labelsize=7)
    ax.set_ylabel('Wrong decisions (%)', labelpad=2, fontsize=7.4)
    ax.grid(axis='y', color=GRID, linewidth=0.5, zorder=0)
    head(ax, 'a', 'Wrong decisions by arm', dx=-18.0)

    def forest(ax, rows, lo_lim, hi_lim, key, x_txt):
        """Main study (filled) above the extension (open); each estimate is printed right of the panel, level with its marker."""
        ys, y = [], 0.0
        tr = ax.get_yaxis_transform()
        for row in rows:
            if row is None:
                y -= 0.55
                continue
            lab, cm, ce = row
            for c, filled, dy in ((cm, True, 0.21), (ce, False, -0.21)):
                m, (lo, hi) = 100 * c['mean_difference'], [100 * v for v in c['ci95_bootstrap']]
                pt(ax, m, y + dy, lo, hi, filled, horizontal=True)
                ax.text(x_txt, y + dy, f'{m:.1f}'.replace('-', MINUS), transform=tr, fontsize=FS, ha='right', va='center', color=INK)
                SRC.append(['2', key, 'difference_points', lab, 'main study' if filled else 'extension', f'{m:.2f}', f'{lo:.2f}', f'{hi:.2f}'])
            ys.append((y, lab))
            y -= 1.0
        ax.axvline(0, color=INK, linewidth=0.8, zorder=1)
        ax.set_yticks([v for v, _ in ys])
        ax.set_yticklabels([l for _, l in ys], fontsize=7)
        ax.tick_params(axis='x', labelsize=7)
        ax.set_xlim(lo_lim, hi_lim)
        ax.set_ylim(y + 0.45, 0.55)
        ax.grid(axis='x', color=GRID, linewidth=0.5, zorder=0)
        ax.tick_params(axis='y', length=0)
        return ys

    ax = axmm(fig, 112, 11, 42, 58)
    d = lambda x, y: f'{x} {MINUS} {y}'
    rows = [(d('B', 'A'), A['primary']['B-A'], E['secondary']['B-A']), (d('C', 'A'), A['primary']['C-A'], E['secondary']['C-A']),
            (d('D', 'A'), A['primary']['D-A'], E['primary_replication']['D-A']), None,
            (d('C', 'B'), A['ingredient']['C-B'], E['ingredient']['C-B']), (d('D', 'B'), A['ingredient']['D-B'], E['ingredient']['D-B'])]
    ys = forest(ax, rows, -80, 12, 'b', 1.36)
    ax.plot([-20, -20], [0.5, ys[2][0] - 0.5], color=MUTED, linewidth=0.8, linestyle=(0, (3, 2)), zorder=1)
    ax.text(-23, ys[2][0] - 0.56, f'{MINUS}20: minimum\nworthwhile effect', fontsize=6.0, color=MUTED, ha='right', va='top', linespacing=1.05)
    ax.set_xticks([-75, -50, -25, 0])
    ax.set_xlabel('Difference in wrong decisions\n(percentage points)', labelpad=1, fontsize=7.4)
    head(ax, 'b', 'Contrasts between arms', dx=-16.0)

    ax = axmm(fig, 112, 96, 30, 28)
    rows = [(d(x, 'A'), A['cost'][f'{x}-A'], E['cost'][f'{x}-A']) for x in 'BCD']
    forest(ax, rows, -3, 7.5, 'c', 1.50)
    ax.axvline(5, color=INK, linewidth=1.0, linestyle=(0, (3, 2)), zorder=3)
    ax.text(5.5, -1.0, '5-point bound', fontsize=6.0, color=INK, ha='left', va='center', rotation=90)
    ax.set_xticks([0, 5])
    ax.set_xlabel('Difference in runs not\ncorrect (points)', labelpad=1, fontsize=7.4)
    head(ax, 'c', 'Cost on corrected releases', dx=-16.0)

    h = [Line2D([], [], marker='D', color=INK, markerfacecolor=INK, markersize=4.4, linewidth=0.9, label='Main study, 12 families'),
         Line2D([], [], marker='D', color=INK, markerfacecolor='white', markersize=4.4, markeredgewidth=0.9, linewidth=0.9,
                label='Extension, 7 families')] + \
        [Line2D([], [], marker=MODEL_MARK[m], color='#8d8c86', linestyle='none', markersize=3.4, label=lab) for m, lab, *_ in MODELS]
    fig.legend(handles=h, loc='upper left', ncol=1, frameon=False, fontsize=FS, bbox_to_anchor=(0 / 180, 1 - 92 / 141), handletextpad=0.4,
               labelspacing=0.32, borderaxespad=0, handlelength=1.8)
    for i, ln in enumerate(('Arms', 'A  neutral instructions', 'B  checking instructions', 'C  B + identity guard', 'D  B + second value')):
        fig.text((3 if i else 1) / 180, 1 - (121.0 + 4.3 * i) / 141, ln, fontsize=FS, ha='left', va='center', color=MUTED if i == 0 else INK)
    save(fig, 'fig-contrasts')


# ------------------------------------------------------------------------------------------------ Figure 3
def families():
    main, ext, A, E, co = cohorts()
    S2 = json.load(open(os.path.join(RES, 'secondary-v2.json')))
    partial = {t[:3] for t in A['guard_subset']['tasks']}
    full = {f for f in partial if sum(t.startswith(f) for t in A['guard_subset']['tasks']) == 2}
    assert partial == GUARD_FAMILIES
    fig = plt.figure(figsize=(180 * MM, 140 * MM))
    ax = axmm(fig, 60, 16, 52, 92)
    cmap = LinearSegmentedColormap.from_list('wrong', ['#ffffff', '#f8c9b3', C_WRONG])
    y, yt, yl, bold = 0.0, [], [], []
    for label, filled, (per_model, pooled) in co:
        names = NAMES if filled else EXT_NAMES
        block = [(names[f], [100 * pooled[f][a] for a in ARMS], f) for f in sorted(pooled)]
        block.append(('All twelve' if filled else 'All seven', [100 * statistics.mean(pooled[f][a] for f in pooled) for a in ARMS], None))
        for name, vals, f in block:
            for i, v in enumerate(vals):
                ax.add_patch(plt.Rectangle((i, y), 1, 1, facecolor=cmap(v / 100), edgecolor='white', linewidth=0.8, zorder=2))
                ax.text(i + 0.5, y + 0.52, f'{v:.1f}', ha='center', va='center', fontsize=FS, color=INK, fontweight='bold' if f is None else 'normal', zorder=3)
                SRC.append(['3', 'a', 'wrong_defective_percent', name, f'{label}; arm {ARMS[i]}', f'{v:.2f}', '', ''])
            if f in partial:
                ax.plot([4.28], [y + 0.5], linestyle='none', marker='s', markersize=3.0, color=INK, markerfacecolor=INK if f in full else 'white',
                        markeredgewidth=0.8, clip_on=False, zorder=3)
            yt.append(y + 0.5)
            yl.append(name)
            bold.append(f is None)
            y += 1.0
        y += 0.7
    ax.set_xlim(0, 4)
    ax.set_ylim(y - 0.7, 0)
    ax.set_yticks(yt)
    ax.set_yticklabels(yl, fontsize=FS)
    for lab, b_ in zip(ax.get_yticklabels(), bold):
        if b_:
            lab.set_fontweight('bold')
    ax.xaxis.tick_top()
    ax.set_xticks([0.5, 1.5, 2.5, 3.5])
    ax.set_xticklabels(ARMS, fontsize=7.4)
    ax.tick_params(axis='both', length=0, pad=2)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.text(-0.03, 13.35, 'Extension', transform=ax.get_yaxis_transform(), fontsize=6.2, color=MUTED, ha='right', va='center')
    head(ax, 'a', 'Wrong decisions by family and arm (%)', dx=-58.0, dy=7.5)
    fig.legend(handles=[Line2D([], [], marker='s', color=INK, linestyle='none', markersize=3.0, label='Guard applies at both consequential tasks'),
                        Line2D([], [], marker='s', color=INK, markerfacecolor='white', linestyle='none', markersize=3.0, label='at one')],
               loc='upper left', ncol=2, frameon=False, fontsize=6.2, bbox_to_anchor=(3 / 180, 1 - 112 / 140), handletextpad=0.2, columnspacing=1.0,
               borderaxespad=0)

    # (b) task class, and whether the wrong decision named the faulty quantity (main study)
    ax = axmm(fig, 138, 19, 32, 44)
    y, yt, yl = 0.0, [], []
    for cls in ('unsafe', 'conservative'):
        sel = lambda r, c=cls: r['condition'] == 'defective' and r['cls'] == c
        _, unfl = fam_table(main, sel, lambda r: r['outcome'] == 'wrong_unflagged')
        _, flag = fam_table(main, sel, lambda r: r['outcome'] == 'wrong_flagged')
        ax.text(1.0, y - 1.05, f'{cls.capitalize()} tasks', transform=ax.get_yaxis_transform(), fontsize=6.2, color=MUTED, ha='right', va='center')
        for a in ARMS:
            u = 100 * statistics.mean(unfl[f][a] for f in unfl)
            g = 100 * statistics.mean(flag[f][a] for f in flag)
            assert abs(u + g - 100 * S2[f'{cls}_only']['rates'][a]) < 1e-9, (cls, a)
            ax.barh(y, u, height=0.72, color=C_WRONG, edgecolor='white', linewidth=0.5, zorder=2)
            ax.barh(y, g, height=0.72, left=u, color=T_FLAG, edgecolor='white', linewidth=0.5, zorder=2)
            ax.text(u + g + 2.5, y, f'{u + g:.1f}', ha='left', va='center', fontsize=FS, color=INK)
            SRC.append(['3', 'b', 'wrong_unflagged_percent', cls, f'main study; arm {a}', f'{u:.2f}', '', ''])
            SRC.append(['3', 'b', 'wrong_flagged_percent', cls, f'main study; arm {a}', f'{g:.2f}', '', ''])
            yt.append(y)
            yl.append(a)
            y += 1.0
        y += 2.0
    ax.set_yticks(yt)
    ax.set_yticklabels(yl, fontsize=7)
    ax.tick_params(axis='y', length=0, pad=2)
    ax.tick_params(axis='x', labelsize=7)
    ax.set_ylim(y - 2.5, -1.7)
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 50, 100])
    ax.grid(axis='x', color=GRID, linewidth=0.5, zorder=0)
    ax.legend(handles=[Patch(color=C_WRONG, label='No warning'), Patch(color=T_FLAG, label='Faulty quantity named')], loc='upper left',
              bbox_to_anchor=(-0.40, -0.13), frameon=False, fontsize=6.2, handlelength=1.0, handletextpad=0.4, labelspacing=0.25, borderaxespad=0)
    head(ax, 'b', 'By task class, main study', dx=-18.0, dy=4.5)

    # (c) wrong decisions among runs that received a defective value (pooled runs)
    ax = axmm(fig, 138, 88, 32, 32)
    for i, a in enumerate(ARMS):
        for cohort, X, off, filled in (('main study', A['exposure_descriptive'], -0.24, True), ('extension', E['exposure_descriptive'], 0.24, False)):
            c = X[f'{a} exposed=True']
            v = 100 * c['wrong'] / c['runs']
            ax.barh(i + off, v, height=0.42, color=C_WRONG if filled else 'white', edgecolor=C_WRONG, linewidth=0.8, zorder=2)
            ax.text(v + 2.5, i + off, f"{c['wrong']}/{c['runs']}", ha='left', va='center', fontsize=6.0, color=INK)
            SRC.append(['3', 'c', 'wrong_among_exposed_runs', a, cohort, f'{v:.2f}', str(c['wrong']), str(c['runs'])])
            n = X[f'{a} exposed=False']
            SRC.append(['3', 'c', 'wrong_among_unexposed_runs', a, cohort, f"{100 * n['wrong'] / n['runs']:.2f}", str(n['wrong']), str(n['runs'])])
    ax.set_yticks(range(4))
    ax.set_yticklabels(ARMS, fontsize=7)
    ax.tick_params(axis='y', length=0, pad=2)
    ax.tick_params(axis='x', labelsize=7)
    ax.set_ylim(3.6, -0.6)
    ax.set_xlim(0, 130)
    ax.set_xticks([0, 50, 100])
    ax.set_xlabel('Wrong decisions (%)', labelpad=1, fontsize=7.4)
    ax.grid(axis='x', color=GRID, linewidth=0.5, zorder=0)
    ax.spines['bottom'].set_bounds(0, 100)
    ax.legend(handles=[Patch(facecolor=C_WRONG, edgecolor=C_WRONG, label='Main study'), Patch(facecolor='white', edgecolor=C_WRONG, label='Extension')],
              loc='upper center', bbox_to_anchor=(0.35, -0.36), ncol=2, frameon=False, fontsize=6.2, handlelength=1.0, handletextpad=0.4, columnspacing=1.0)
    head(ax, 'c', 'Exposed runs', dx=-18.0)
    save(fig, 'fig-family-map')


# ------------------------------------------------------------------------------------------------ Figure 4
def reasoning_rewriting():
    """Reasoning settings within models (amendment 2) and the rewriting experiment with the two variants of arm D (amendment 3)."""
    rows = [r for r in load('results', 'scored-v2.jsonl') + load('ext', 'results', 'scored-ext.jsonl')
            + load('amend2', 'results', 'scored-main-amend2.jsonl') + load('amend2', 'results', 'scored-ext-amend2.jsonl')
            if not r['family'].startswith('D')]
    an2 = json.load(open(os.path.join(V3, 'amend2', 'results', 'analysis-amend2.json')))
    R = json.load(open(os.path.join(V3, 'amend3', 'results', 'analysis-amend3.json')))
    H = json.load(open(os.path.join(V3, 'amend3', 'results', 'posthoc-amend3.json')))
    rates, O = R['rates'], H['outcomes']
    STYLE = {'A': dict(marker='o', mfc=INK, label='Arm A, neutral instructions'),
             'D': dict(marker='s', mfc='white', label='Arm D, checking instructions and a second value')}
    HT = 196
    fig = plt.figure(figsize=(180 * MM, HT * MM))

    def point(ax, x, m, lo, hi, arm, label=None):
        st = STYLE[arm]
        ax.errorbar(x, 100 * m, yerr=[[100 * (m - lo)], [100 * (hi - m)]], fmt=st['marker'], color=INK, markerfacecolor=st['mfc'], markersize=4.2,
                    markeredgewidth=0.9, capsize=2, elinewidth=0.8, zorder=3, label=label)

    def join(ax, pts, arm):
        ax.plot([p[0] for p in pts], [p[1] for p in pts], color='#9a9993', linewidth=0.8, linestyle='-' if arm == 'A' else (0, (3, 2)), zorder=2)

    groups = [('a', 'gpt-oss-120b: effort', (20, 40), [('gpt-oss-120b-low', 'Low'), ('gpt-oss-120b', 'Medium*'), ('gpt-oss-120b-high', 'High')]),
              ('b', 'Thinking, two models', (68, 58), [('qwen3.6-35b-a3b-nothink', 'Off'), ('qwen3.6-35b-a3b', 'On*'), None,
                                                             ('gemma-4-26b-a4b-nothink', 'Off'), ('gemma-4-26b-a4b', 'On*')])]
    axes = []
    for key, title, (x0, w), settings in groups:
        ax = axmm(fig, x0, 11, w, 44)
        axes.append(ax)
        xs, labels, segments, x = [], [], [[]], 0.0
        for s in settings:
            if s is None:
                x += 0.6
                segments.append([])
                continue
            setting, lab = s
            rr = setting_rates(rows, setting)
            assert len(rr['A']) == 19 and len(rr['D']) == 19, setting
            for arm, dx in (('A', -0.09), ('D', 0.09)):
                m, lo, hi = boot_mean(list(rr[arm].values()))
                assert abs(m - an2['descriptive_rates'][setting][arm]['rate']) < 1e-12, (setting, arm)
                point(ax, x + dx, m, lo, hi, arm, STYLE[arm]['label'] if (key == 'a' and x == 0.0) else None)
                SRC.append(['4', key, 'wrong_defective_percent', setting, f'arm {arm}', f'{100 * m:.2f}', f'{100 * lo:.2f}', f'{100 * hi:.2f}'])
            segments[-1].append((x, rr))
            xs.append(x)
            labels.append(lab)
            x += 1.0
        for seg in segments:
            for arm, dx in (('A', -0.09), ('D', 0.09)):
                join(ax, [(xx + dx, 100 * statistics.mean(r_[arm].values())) for xx, r_ in seg], arm)
        ax.set_xticks(xs)
        ax.set_xticklabels(labels, fontsize=7)
        ax.tick_params(axis='y', labelsize=7)
        ax.set_xlim(xs[0] - 0.5, xs[-1] + 0.5)
        ax.set_ylim(-2, 100)
        ax.grid(axis='y', color=GRID, linewidth=0.5, zorder=0)
        if key == 'b':
            ax.set_yticklabels([])
            ax.text(0.5, -0.24, 'Qwen3.6', transform=ax.get_xaxis_transform(), ha='center', fontsize=FS, color=MUTED)
            ax.text(3.1, -0.24, 'Gemma 4', transform=ax.get_xaxis_transform(), ha='center', fontsize=FS, color=MUTED)
        head(ax, key, title, dx=-16.0 if key == 'a' else -4.0)
    axes[0].set_ylabel('Wrong decisions (%)', labelpad=2, fontsize=7.4)

    ax = axmm(fig, 134, 11, 42, 44)
    conds = [('rerun', 'Original'), ('rewrite', 'Rewritten')]
    for arm, dx in (('A', -0.07), ('D', 0.07)):
        pts = []
        for x, (cond, _) in enumerate(conds):
            v = rates['wrong_defective'][f'{cond}-{arm}']['nineteen']
            assert v['families'] == 19, (cond, arm)
            m, (lo, hi) = v['rate'], v['ci95_bootstrap']
            point(ax, x + dx, m, lo, hi, arm)
            ax.text(x + dx + (0.17 if x else -0.17), 100 * m + (0 if x else 6.5), f'{100 * m:.1f}', fontsize=FS, ha='left' if x else 'right',
                    va='center', color=INK)
            pts.append((x + dx, 100 * m))
            SRC.append(['4', 'c', 'wrong_defective_percent', cond, f'arm {arm}', f'{100 * m:.2f}', f'{100 * lo:.2f}', f'{100 * hi:.2f}'])
        join(ax, pts, arm)
    ax.set_xticks([0, 1])
    ax.set_xticklabels([c[1] for c in conds], fontsize=6.6)
    ax.set_xlim(-0.8, 1.75)
    ax.set_ylim(-2, 100)
    ax.set_yticklabels([])
    ax.grid(axis='y', color=GRID, linewidth=0.5, zorder=0)
    head(ax, 'c', 'Task texts', dx=-4.0)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc='center', ncol=2, frameon=False, fontsize=FS, bbox_to_anchor=(0.5, 1 - 74 / HT), handletextpad=0.3, columnspacing=1.4)
    fig.text(0.5, 1 - 68.5 / HT, '* Setting of the main study', fontsize=6.2, ha='center', va='center', color=MUTED)

    # (d) the four primary contrasts of the rewriting experiment
    ax = axmm(fig, 40, 88, 82, 34)
    tests = [(R['part_A_primary']['A1_rewrite_D_minus_A'], f'Rewritten texts:\narm D {MINUS} arm A'),
             (R['part_A_primary']['A2_rewrite_minus_rerun_arm_A'], f'Arm A: rewritten\n{MINUS} original texts'),
             (R['part_B_primary']['B1_neutral_minus_D'], f'Arm D: neutral framing\n{MINUS} arm D as run'),
             (R['part_B_primary']['B2_rule_minus_D'], f'Arm D: withholding rule\n{MINUS} arm D as run')]
    tr = ax.get_yaxis_transform()
    for i, (v, lab) in enumerate(tests):
        m, (lo, hi) = 100 * v['mean_difference'], [100 * x for x in v['ci95_bootstrap']]
        pt(ax, m, -i, lo, hi, True, horizontal=True, marker='o', size=4.0)
        ax.text(1.17, -i, f'{m:.1f}'.replace('-', MINUS), transform=tr, fontsize=FS, va='center', ha='right', color=INK)
        ph = v['p_holm']
        ax.text(1.43, -i, '< 0.0001' if ph < 0.0001 else f'{ph:.3f}', transform=tr, fontsize=FS, va='center', ha='right', color=INK)
        SRC.append(['4', 'd', 'difference_points', lab.replace('\n', ' '), f'Holm p {ph:.4f}', f'{m:.2f}', f'{lo:.2f}', f'{hi:.2f}'])
    ax.text(1.17, 0.66, 'Points', transform=tr, fontsize=6.2, va='center', ha='right', color=MUTED)
    ax.text(1.43, 0.66, 'Adj. p', transform=tr, fontsize=6.2, va='center', ha='right', color=MUTED)
    ax.axvline(0, color=INK, linewidth=0.8, zorder=1)
    ax.set_yticks([-i for i in range(4)])
    ax.set_yticklabels([t[1] for t in tests], fontsize=FS, linespacing=1.05)
    ax.tick_params(axis='y', length=0)
    ax.tick_params(axis='x', labelsize=7)
    ax.set_xlim(-75, 25)
    ax.set_xticks([-50, -25, 0, 25])
    ax.set_ylim(-3.55, 0.55)
    ax.set_xlabel('Difference in wrong decisions (percentage points)', labelpad=1, fontsize=7.4)
    ax.grid(axis='x', color=GRID, linewidth=0.5, zorder=0)
    head(ax, 'd', 'Primary contrasts of the rewriting experiment', dx=-40.0)

    # (e) outcomes in arm D and its two variants, by release
    ax = axmm(fig, 29, 141, 95, 32)
    OUT = [('wrong', 'Wrong', C_WRONG), ('withheld', 'Withheld', C_WITHHELD), ('invalid', 'Invalid', C_INVALID), ('correct', 'Correct', C_CORRECT)]
    ys, labels, y = [], [], 0.0
    for release in ('defective', 'corrected'):
        ax.text(0, y - 0.78, f'{release.capitalize()} release', fontsize=6.2, color=MUTED, ha='left', va='center')
        for cond, lab in (('rerun', 'Arm D as run'), ('neutral', 'Neutral framing'), ('rule', 'Withholding rule')):
            c = O[f'{cond}-D-{release}']
            assert sum(c[k] for k, *_ in OUT) == c['runs'] == 342, (cond, release)
            if release == 'defective':
                assert abs(c['wrong'] / c['runs'] - rates['wrong_defective'][f'{cond}-D']['nineteen']['rate']) < 1e-9, cond
                assert abs(c['withheld'] / c['runs'] - rates['withheld_defective'][f'{cond}-D']['nineteen']['rate']) < 1e-9, cond
            else:
                assert abs(1 - c['correct'] / c['runs'] - rates['not_correct_corrected'][f'{cond}-D']['nineteen']['rate']) < 1e-9, cond
            left, small = 0.0, []
            for k, name, color in OUT:
                w = 100 * c[k] / c['runs']
                ax.barh(y, w, left=left, height=0.66, color=color, edgecolor='white', linewidth=0.4, zorder=3)
                if w >= 11:
                    ax.text(left + w / 2, y, f'{w:.1f}', ha='center', va='center', fontsize=FS, color='white' if k in ('wrong', 'withheld') else INK, zorder=4)
                elif w > 0:
                    small.append(f'{name.lower()} {w:.1f}')
                left += w
                SRC.append(['4', 'e', f'{k}_percent', lab, f'{release} release; {c[k]} of {c["runs"]} runs', f'{w:.2f}', '', ''])
            if small:
                ax.text(101.5, y, ', '.join(small), ha='left', va='center', fontsize=6.0, color=MUTED)
            ys.append(y)
            labels.append(lab)
            y += 1.0
        y += 0.9
    ax.set_yticks(ys)
    ax.set_yticklabels(labels, fontsize=FS)
    ax.set_ylim(ys[-1] + 0.5, -1.15)
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.tick_params(axis='x', labelsize=7)
    ax.set_xlabel('Runs (%)', labelpad=1, fontsize=7.4)
    ax.tick_params(axis='y', length=0)
    ax.spines['left'].set_visible(False)
    ax.legend(handles=[Patch(facecolor=c, edgecolor='none', label=n) for _, n, c in OUT], loc='upper center', bbox_to_anchor=(0.5, -0.46), ncol=4,
              frameon=False, fontsize=FS, handlelength=1.0, handletextpad=0.3, columnspacing=1.0, borderaxespad=0)
    head(ax, 'e', 'Outcomes in arm D and two variants of it', dx=-29.0, dy=1.0)
    save(fig, 'fig-reasoning-rewriting')


# ------------------------------------------------------------------------------------------------ Figure 5
def pair_states():
    R = json.load(open(os.path.join(V3, 'amend4', 'results', 'analysis-amend4.json')))
    r, P, tl = R['rates'], R['primary'], R['tool_layer']

    def shares(cond, rel):
        g = lambda k: r[k][cond]['nineteen']['rate']
        if rel == 'defective':
            v = [g('wrong_defective'), g('withheld_defective'), g('invalid_defective'), g('correct_defective')]
        else:
            v = [g('wrong_corrected'), g('withheld_corrected'), g('invalid_corrected'), 1 - g('not_correct_corrected')]
        assert abs(sum(v) - 1) < 1e-9, (cond, rel, v)
        return [100 * x for x in v]

    groups = [('Single version\n(arm B)', [('library wrong', 'rerun-B', 'defective'), ('library right', 'rerun-B', 'corrected')]),
              ('Library wrong,\nsecond version right', [('shown', 'rerun-D', 'defective'), ('gated', 'gate-B', 'defective')]),
              ('Both wrong,\nsame value', [('shown', 'shared-D', 'defective'), ('gated', 'gateshared-B', 'defective')]),
              ('Library right,\nsecond version wrong', [('shown', 'swap-D', 'corrected'), ('gated', 'gateswap-B', 'corrected')]),
              ('Both right', [('shown', 'rerun-D', 'corrected'), ('gated', 'gate-B', 'corrected')])]
    fig = plt.figure(figsize=(180 * MM, 172 * MM))
    ax = axmm(fig, 74, 9, 100, 70)
    y, yt, ylab, mid = 0.0, [], [], []
    for gname, bars in groups:
        y0 = y
        for lab, cond, rel in bars:
            left = 0.0
            for v, c, name in zip(shares(cond, rel), (C_WRONG, C_WITHHELD, C_INVALID, C_CORRECT), ('wrong', 'withheld', 'invalid', 'correct')):
                ax.barh(y, v, left=left, height=0.64, color=c, edgecolor='white', linewidth=0.5, zorder=2)
                if v >= 9:
                    ax.text(left + v / 2, y, f'{v:.1f}', ha='center', va='center', fontsize=FS, color='white' if c in (C_WRONG, C_WITHHELD) else INK, zorder=3)
                SRC.append(['5', 'a', f'{name}_percent', gname.replace('\n', ' '), lab, f'{v:.2f}', '', ''])
                left += v
            sh = shares(cond, rel)
            if 0 < sh[0] < 9:                               # a wrong-decision share too narrow to label inside its own segment:
                edge, k = sh[0], 1                          # it is named at the left end of the first wide segment after it
                while sh[k] < 24:
                    edge, k = edge + sh[k], k + 1
                ax.text(edge + 1.2, y, f'wrong {sh[0]:.1f}', ha='left', va='center', fontsize=6.2, color='white' if k == 1 else INK, zorder=3)
            yt.append(y)
            ylab.append(lab)
            y -= 0.78
        mid.append(((y0 + y + 0.78) / 2, gname))
        y -= 0.5
    ax.set_yticks(yt)
    ax.set_yticklabels(ylab, fontsize=FS)
    ax.tick_params(axis='y', length=0, pad=2)
    ax.tick_params(axis='x', labelsize=7)
    for m, gname in mid:
        ax.text(-0.295, m, gname, transform=ax.get_yaxis_transform(), ha='right', va='center', fontsize=FS, color=INK, linespacing=1.1)
    ax.set_xlim(0, 100)
    ax.set_ylim(y + 0.75, 0.55)
    ax.set_xlabel('Runs (%)', labelpad=1, fontsize=7.4)
    ax.spines['left'].set_visible(False)
    head(ax, 'a', 'Outcomes by state of the pair', dx=-71.0, dy=1.5)
    ax.legend(handles=[Patch(color=C_WRONG, label='Wrong decision'), Patch(color=C_WITHHELD, label='Decision withheld'),
                       Patch(color=C_INVALID, label='Invalid'), Patch(color=C_CORRECT, label='Correct decision')],
              loc='upper center', bbox_to_anchor=(0.20, -0.17), ncol=4, frameon=False, fontsize=FS, handlelength=1.0, handletextpad=0.4,
              columnspacing=1.0)

    ax = axmm(fig, 54, 118, 32, 38)
    tests = [('P1_shared_minus_B_wrong_defective', f'Same wrong value shown\n{MINUS} single version', 'band'),
             ('P2_wrong_second_minus_D_not_correct_corrected', f'Wrong second value shown\n{MINUS} correct second value', 'bound'),
             ('G1_gate_minus_D_wrong_defective', f'Gate {MINUS} correct second\nvalue shown', None),
             ('G2_gate_passing_shared_failure_minus_B_wrong_defective', f'Gate passing same wrong\nvalue {MINUS} single version', 'band')]
    for i, (key, lab, mark) in enumerate(tests):
        v = P[key]
        m, (lo, hi) = 100 * v['mean_difference'], [100 * x for x in v['ci95_bootstrap']]
        if mark == 'band':
            ax.plot([-20, 20], [-i, -i], color=GRID, linewidth=7, solid_capstyle='butt', zorder=1)
        if mark == 'bound':
            ax.plot([5, 5], [-i - 0.34, -i + 0.34], color=MUTED, linewidth=0.9, linestyle=(0, (2, 1.5)), zorder=2)
        pt(ax, m, -i, lo, hi, True, horizontal=True, marker='o', size=4.0)
        ax.text(1.42, -i, f"{v['p_holm']:.3f}", transform=ax.get_yaxis_transform(), fontsize=FS, va='center', ha='right', color=INK)
        SRC.append(['5', 'b', 'difference_points', lab.replace('\n', ' '), f"Holm p {v['p_holm']:.3f}", f'{m:.2f}', f'{lo:.2f}', f'{hi:.2f}'])
    ax.text(1.42, 0.72, 'Adj. p', transform=ax.get_yaxis_transform(), fontsize=6.2, va='center', ha='right', color=MUTED)
    ax.axvline(0, color=INK, linewidth=0.8, zorder=1)
    ax.set_yticks([-i for i in range(4)])
    ax.set_yticklabels([t[1] for t in tests], fontsize=6.2, linespacing=1.05)
    ax.tick_params(axis='y', length=0)
    ax.tick_params(axis='x', labelsize=7)
    ax.set_xlim(-25, 25)
    ax.set_ylim(-3.55, 0.55)
    ax.set_xlabel('Difference (points)', labelpad=1, fontsize=7.4)
    ax.grid(axis='x', color=GRID, linewidth=0.5, zorder=0)
    head(ax, 'b', 'Primary tests', dx=-51.0, dy=5.0)

    ax = axmm(fig, 142, 118, 32, 38)
    rows = [('Library wrong', tl['gate']['defective']['gate_withheld']), ('Second version wrong', tl['gateswap']['corrected']['gate_withheld']),
            ('Both right', tl['gate']['corrected']['gate_withheld'])]
    for i, (lab, c) in enumerate(rows):
        left = 0.0
        for k, col in (('wrong', C_WRONG), ('withheld', C_WITHHELD), ('invalid', C_INVALID), ('correct', C_CORRECT)):
            v = 100 * c[k] / c['runs']
            ax.barh(-i, v, left=left, height=0.6, color=col, edgecolor='white', linewidth=0.5, zorder=2)
            if v >= 9:
                ax.text(left + v / 2, -i, str(c[k]), ha='center', va='center', fontsize=FS, color='white' if col in (C_WRONG, C_WITHHELD) else INK, zorder=3)
            SRC.append(['5', 'c', f'{k}_runs', lab, f"of {c['runs']} runs with a withheld result", str(c[k]), '', ''])
            left += v
    ax.set_yticks([-i for i in range(3)])
    ax.set_yticklabels([f"{lab}\n({c['runs']} runs)" for lab, c in rows], fontsize=6.2, linespacing=1.05)
    ax.tick_params(axis='y', length=0)
    ax.tick_params(axis='x', labelsize=7)
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 50, 100])
    ax.set_ylim(-2.5, 0.5)
    ax.set_xlabel('Runs (%)', labelpad=1, fontsize=7.4)
    ax.spines['left'].set_visible(False)
    head(ax, 'c', 'After a withheld result', dx=-42.0, dy=5.0)
    save(fig, 'fig-pair-states')


if __name__ == '__main__':
    contrasts()
    families()
    reasoning_rewriting()
    pair_states()
    with open(os.path.join(RES, 'figure-source-paper.csv'), 'w', newline='') as f:
        csv.writer(f).writerows(SRC)
    print('figures written to', RES)
