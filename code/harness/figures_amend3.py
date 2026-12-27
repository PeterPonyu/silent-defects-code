"""Figure 6 of the manuscript: the rewritten tasks and the two variants of arm D (amendment 3). Same style as figures.py.
Nothing is estimated here: the rates and their 95 % family-bootstrap intervals are read from the amendment's analysis
(amend3/results/analysis-amend3.json) and the outcome counts from its post hoc tabulation (amend3/results/posthoc-amend3.json);
the counts are checked against the analysis's family-averaged rates before anything is drawn.
Writes results/fig-rewritten.(pdf|png) and results/figure-source-amend3.csv (every plotted number)."""
import csv, json, os
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from figures import panel_labels, INK, MUTED

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
RES = os.path.join(V3, 'results')
ARM_STYLE = {'A': dict(marker='o', mfc=INK, label='Arm A, neutral'), 'D': dict(marker='s', mfc='white', label='Arm D, second implementation')}
OUTCOMES = [('wrong', 'Wrong', '#eb6834'), ('withheld', 'Withheld', '#2a78d6'), ('invalid', 'Invalid', '#52514e'),
            ('correct', 'Correct', '#d9d8d2')]
VARIANTS = [('rerun', 'Arm D'), ('neutral', 'Neutral framing'), ('rule', 'Withholding rule')]


def main():
    R = json.load(open(os.path.join(V3, 'amend3', 'results', 'analysis-amend3.json')))
    H = json.load(open(os.path.join(V3, 'amend3', 'results', 'posthoc-amend3.json')))
    rates, O = R['rates'], H['outcomes']
    src = [['panel', 'condition', 'arm', 'release', 'quantity', 'value_percent', 'ci_low_percent', 'ci_high_percent', 'runs']]
    fig = plt.figure(figsize=(180 / 25.4, 72 / 25.4))
    # explicit panel boxes (figure fractions): the bar panel leaves a margin on its right for the shares too small to print in a bar
    axes = [fig.add_axes([0.075, 0.27, 0.27, 0.58]), fig.add_axes([0.515, 0.27, 0.315, 0.58])]

    # (a) wrong decisions with the original (rerun) and the rewritten task texts, arms A and D, nineteen families
    ax = axes[0]
    groups = [('rerun', 'Original\ntexts'), ('rewrite', 'Rewritten\ntexts')]
    for arm, dx in (('A', -0.07), ('D', 0.07)):
        st, pts = ARM_STYLE[arm], []
        for x, (cond, _) in enumerate(groups):
            v = rates['wrong_defective'][f'{cond}-{arm}']['nineteen']
            assert v['families'] == 19, (cond, arm)
            m, (lo, hi) = v['rate'], v['ci95_bootstrap']
            ax.errorbar(x + dx, 100 * m, yerr=[[100 * (m - lo)], [100 * (hi - m)]], fmt=st['marker'], color=INK, markerfacecolor=st['mfc'],
                        markersize=4.5, markeredgewidth=0.9, capsize=2, elinewidth=0.8, zorder=3, label=st['label'] if x == 0 else None)
            pts.append((x + dx, 100 * m))
            src.append(['a', cond, arm, 'defective', 'wrong', f'{100 * m:.2f}', f'{100 * lo:.2f}', f'{100 * hi:.2f}', O[f'{cond}-{arm}-defective']['runs']])
        ax.plot([p[0] for p in pts], [p[1] for p in pts], color='#9a9993', linewidth=0.8, linestyle='-' if arm == 'A' else (0, (3, 2)), zorder=2)
    ax.set_xticks([0, 1])
    ax.set_xticklabels([g[1] for g in groups], fontsize=7)
    ax.set_xlim(-0.5, 1.5)
    ax.set_ylim(-2, 100)
    ax.set_ylabel('Wrong decisions (%)', labelpad=2)
    ax.set_title('Wrong decisions by task text', fontsize=8, loc='left', pad=4, color=INK)
    ax.grid(axis='y', color='#e4e3df', linewidth=0.5, zorder=0)
    ax.legend(loc='upper left', bbox_to_anchor=(0.0, -0.27), ncol=1, frameon=False, fontsize=7, handletextpad=0.4, borderaxespad=0)

    # (b) outcomes of the runs of arm D and its two variants, by library release (shares of the 342 runs of each bar)
    ax = axes[1]
    ys, labels, y = [], [], 0.0
    for release in ('defective', 'corrected'):
        ax.text(0, y - 0.62, f'{release.capitalize()} release', fontsize=7, color=MUTED, ha='left', va='center')
        for cond, lab in VARIANTS:
            c = O[f'{cond}-D-{release}']
            assert sum(c[k] for k, *_ in OUTCOMES) == c['runs'] == 342, (cond, release)
            if release == 'defective':      # balanced design: run shares equal the analysis's family-averaged rates
                assert abs(c['wrong'] / c['runs'] - rates['wrong_defective'][f'{cond}-D']['nineteen']['rate']) < 1e-9, cond
                assert abs(c['withheld'] / c['runs'] - rates['withheld_defective'][f'{cond}-D']['nineteen']['rate']) < 1e-9, cond
            else:
                assert abs(1 - c['correct'] / c['runs'] - rates['not_correct_corrected'][f'{cond}-D']['nineteen']['rate']) < 1e-9, cond
            left, small = 0.0, []
            for k, name, color in OUTCOMES:
                w = 100 * c[k] / c['runs']
                ax.barh(y, w, left=left, height=0.62, color=color, edgecolor='white', linewidth=0.4, zorder=3)
                if w >= 9:
                    ax.text(left + w / 2, y, f'{w:.1f}', ha='center', va='center', fontsize=7, color='white' if k in ('wrong', 'withheld') else INK, zorder=4)
                elif w > 0:
                    small.append(f'{name.lower()} {w:.1f}')
                left += w
                src.append(['b', cond, 'D', release, k, f'{w:.2f}', '', '', c[k]])
            if small:
                ax.text(101.5, y, ', '.join(small), ha='left', va='center', fontsize=6.5, color=MUTED)
            ys.append(y)
            labels.append(lab)
            y += 1.0
        y += 0.95
    ax.set_yticks(ys)
    ax.set_yticklabels(labels, fontsize=7)
    ax.set_ylim(ys[-1] + 0.5, -1.0)
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 20, 40, 60, 80, 100])
    ax.set_xlabel('Runs (%)', labelpad=2)
    ax.tick_params(axis='y', length=0)
    ax.spines['left'].set_visible(False)
    ax.set_title('Outcomes in arm D and two variants of it', fontsize=8, loc='left', pad=4, color=INK)
    ax.legend(handles=[Patch(facecolor=c, edgecolor='none', label=n) for _, n, c in OUTCOMES], loc='upper center',
              bbox_to_anchor=(0.60, -0.30), ncol=4, frameon=False, fontsize=7, handlelength=1.1, handletextpad=0.4, columnspacing=1.2,
              borderaxespad=0)
    panel_labels(fig, axes, 'ab', y_top=0.99)
    for e in ('pdf', 'png'):
        fig.savefig(os.path.join(RES, f'fig-rewritten.{e}'), dpi=300)
    plt.close(fig)
    with open(os.path.join(RES, 'figure-source-amend3.csv'), 'w', newline='') as f:
        csv.writer(f).writerows(src)
    print('figure written to', RES)


if __name__ == '__main__':
    main()
