"""Supplementary Figures S1 to S3 of the article, drawn from the CSV source data in results/source-data/ (one file per
table block; its README.md lists them). Nothing is computed here beyond reading those values.
  fig-supp-robustness    S1: the contrasts with arm A under every sensitivity analysis, main study, extension and all families
  fig-supp-disagreement  S2: how a disagreement was resolved, by the agent (coding of stated reasoning; wrong decisions by model in
                         the rewriting experiment) and by a stop-and-refer rule replayed post hoc over the main study's logged calls
  fig-supp-failure-modes S3: the failure-mode experiment, primary tests by cohort and secondary contrasts
Same canvas as figures_paper.py (110 mm wide; text of 6.6 pt prints at about 9 pt)."""
import csv, math, os, re, textwrap
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from figures import INK, MUTED
from figures_paper import axmm, head, save, MM, GRID, C_WRONG, FS, MINUS

HERE = os.path.dirname(os.path.abspath(__file__))
SD = os.path.join(os.path.dirname(HERE), 'results', 'source-data')
GREY = '#8d8c86'
CI = re.compile(r'^([−-]?\d+(?:\.\d+)?) \(([−-]?\d+(?:\.\d+)?) to ([−-]?\d+(?:\.\d+)?)\)$')
RNG = re.compile(r'^([−-]?\d+(?:\.\d+)?) to ([−-]?\d+(?:\.\d+)?)$')
num = lambda x: float(x.replace('−', '-'))


def table(name):
    rows = list(csv.reader(open(os.path.join(SD, f'{name}.csv'), encoding='utf-8', newline='')))
    return rows[0], rows[1:]


def ci(cell):
    return tuple(num(x) for x in CI.match(cell).groups())


def est_rng(est, rng):
    return (num(est),) + tuple(num(x) for x in RNG.match(rng).groups())


def mark(ax, x, y, t, style):
    """A point with its interval; style: 'main' filled, 'ext' open, 'all' grey."""
    fc = {'main': INK, 'ext': 'white', 'all': GREY}[style]
    ec = GREY if style == 'all' else INK
    ax.errorbar(t[0], y, xerr=[[t[0] - t[1]], [t[2] - t[0]]], fmt='D' if style != 'all' else 'o', color=ec, markerfacecolor=fc, markersize=3.6,
                markeredgewidth=0.8, capsize=1.5, elinewidth=0.8, zorder=4)


# ------------------------------------------------------------------------------------------------ S1
def robustness():
    h4, r4 = table('data-main-b')
    h5, r5 = table('data-extension-b')
    _, r5d = table('data-extension-d')
    _, r6 = table('data-sensitivity-main')
    _, r7 = table('data-sensitivity-extension')
    _, r11 = table('data-posthoc-a')
    C = ('B − A', 'C − A', 'D − A')
    p4 = {r[0]: r for r in r4}
    p5 = {r[0].split(',')[0]: r for r in r5}
    pd = {r[0]: r for r in r5d}
    short = {'Submission-only scoring': 'Submission-only scoring', 'Invalid runs excluded': 'Invalid runs excluded',
             'Invalid runs counted as wrong': 'Invalid runs counted as wrong',
             'Without the four families whose defects match examples in the checking instructions': 'Without four matching families',
             'Only the two families found after the checking instructions were written': 'Two late families only',
             'Without the reliability-statistics library': 'Without reliability library', 'Moderate defects only': 'Moderate defects only',
             'Gross defects only': 'Gross defects only'}
    rows = [('Main study, 12 families', None, None)]
    rows.append(('Primary analysis', 'main', [est_rng(p4[c][1], p4[c][2]) for c in C]))
    rows.append(('Interval: t-based', 'main', [est_rng(p4[c][1], p4[c][3]) for c in C]))
    rows.append(('Interval: library-clustered', 'main', [est_rng(p4[c][1], p4[c][4]) for c in C]))
    rows += [(short[r[0]], 'main', [ci(x) for x in r[1:4]]) for r in r6]
    rows.append(('Without five matching families (post hoc)', 'main', [ci({r[0]: r for r in r11}[c][1]) for c in C]))
    rows.append(('Extension, 7 families', None, None))
    rows.append(('Primary analysis', 'ext', [est_rng(p5[c][1], p5[c][2]) for c in C]))
    rows += [(short[r[0]], 'ext', [ci(x) for x in r[2:5]]) for r in r7]
    rows.append(('All nineteen families', None, None))
    rows.append(('Pooled analysis', 'all', [est_rng(pd[c][1], pd[c][2]) for c in C]))
    # one scale for the three contrasts, so that the size of D - A can be compared with the others; limits from the data
    lo = 5 * math.floor((min(v[k][1] for _, s, v in rows if s for k in range(3)) - 5) / 5)
    hi = 10
    assert max(v[k][2] for _, s, v in rows if s for k in range(3)) + 5 <= hi, 'an interval reaches the right edge'
    step, top = 4.7, 12
    X0, WC, GAP = 73, 32.3, 3.0                     # the first column starts right of the longest row label; columns are WC units wide
    XL, XH = 2.2, X0 - 2.0                          # left edge of the group headings; right edge of the row labels
    H = top + step * len(rows) + 15
    fig = plt.figure(figsize=(180 * MM, H * MM))
    for k, c in enumerate(C):
        x0 = X0 + k * (WC + GAP)
        ax = axmm(fig, x0, top, WC, step * len(rows))
        for i, (lab, style, vals) in enumerate(rows):
            if style:
                mark(ax, None, i, vals[k], style)
        ax.axvline(0, color=INK, linewidth=0.7, zorder=1)
        ax.axvline(-20, color=MUTED, linewidth=0.7, linestyle=(0, (3, 2)), zorder=1)
        ax.text(-20, -0.75, f'{MINUS}20', fontsize=6.0, color=MUTED, ha='center', va='bottom')
        ax.set_xlim(lo, hi)
        ax.set_xticks([-75, -50, -25, 0])
        ax.set_ylim(len(rows) - 0.4, -0.6)
        ax.set_yticks([])
        ax.tick_params(axis='x', labelsize=6.6)
        ax.grid(axis='x', color=GRID, linewidth=0.5, zorder=0)
        ax.spines['left'].set_visible(False)
        ax.set_title(c, fontsize=7.4, pad=9, fontweight='bold')
        if k == 0:
            tr = ax.get_yaxis_transform()
            for i, (lab, style, vals) in enumerate(rows):
                ax.text(((XH if style else XL) - x0) / WC, i, lab, transform=tr, fontsize=FS if style else 6.4, ha='right' if style else 'left',
                        va='center', color=INK if style else MUTED, fontweight='normal' if style else 'bold')
    fig.text((X0 + x0 + WC) / 2 / 180, 2.6 / H, 'Difference from arm A (percentage points)', fontsize=7.4, ha='center', va='center')
    save(fig, 'fig-supp-robustness')


# ------------------------------------------------------------------------------------------------ S2
def disagreement():
    """How a disagreement between the library and the second value was resolved: by the agent (a, b) or by a stop-and-refer rule replayed over the
    logged calls (c, d)."""
    h12, rows12 = table('data-coding')
    keep = [r for r in rows12 if not r[0].startswith('Flag') and int(r[3]) + int(r[4]) > 0]
    h13, rows13 = table('data-rewriting-f')
    h10, rows10 = table('data-gate-replay-a')
    HT = 196
    fig = plt.figure(figsize=(180 * MM, HT * MM))
    # (a) primary code of the stated reasoning; the counts of the two codings are printed in two named columns right of the panel
    XA, WA, XR = 64, 72, 174                         # XR: right edge of the printed counts, level with the right edge of panel d
    ax = axmm(fig, XA, 9, WA, 6.0 * len(keep))
    tr = ax.get_yaxis_transform()
    for i, r in enumerate(keep):
        m, e, tot, re_ = (int(x) for x in r[1:5])
        assert m + e == tot, r
        ax.barh(i, m, height=0.62, color='#52514e', zorder=2)
        ax.barh(i, e, left=m, height=0.62, color='#b9b8b3', zorder=2)
        ax.plot([re_], [i], linestyle='none', marker='D', markersize=4.0, color=INK, markerfacecolor='white', markeredgewidth=0.9, zorder=4)
        ax.text((XR - 17.5 - XA) / WA, i, f'{tot}', transform=tr, fontsize=FS, va='center', ha='right', color=INK)
        ax.text((XR - XA) / WA, i, f'{re_}', transform=tr, fontsize=FS, va='center', ha='right', color=INK)
    ax.text((XR - 17.5 - XA) / WA, -0.95, 'Reconciled', transform=tr, fontsize=6.0, va='center', ha='right', color=MUTED)
    ax.text((XR - XA) / WA, -0.95, 'Recheck', transform=tr, fontsize=6.0, va='center', ha='right', color=MUTED)
    ax.set_yticks(range(len(keep)))
    ax.set_yticklabels([r[0] for r in keep], fontsize=FS)
    ax.tick_params(axis='y', length=0)
    ax.tick_params(axis='x', labelsize=7)
    ax.set_ylim(len(keep) - 0.5, -0.5)
    ax.set_xlim(-1, 30)                              # the diamond at 0 is not cut by the axis; 0 stays the first labelled tick
    ax.set_xticks(range(0, 31, 5))
    ax.set_xlabel('Runs (of 42)', labelpad=1, fontsize=7.4)
    ax.grid(axis='x', color=GRID, linewidth=0.5, zorder=0)
    ax.legend(handles=[Patch(color='#52514e', label='Main study'), Patch(color='#b9b8b3', label='Extension'),
                       Line2D([], [], marker='D', color=INK, markerfacecolor='white', linestyle='none', markersize=4.0, label='Recheck')],
              loc='lower right', frameon=False, fontsize=6.2, handlelength=1.0, handletextpad=0.4, labelspacing=0.25)
    head(ax, 'a', "Primary code of the agent's stated reasoning (42 runs)", dx=-63.0)
    # (b) wrong decisions by model in every condition of the rewriting experiment
    # the condition is named once, on the first of its rows, and the arm on every row
    short = {'Original runs, earlier server session': 'Original, earlier session', 'Rerun, same server session': 'Original, rerun',
             'Rewritten tasks': 'Rewritten', 'Neutral framing': 'Neutral framing', 'Explicit withholding rule': 'Withholding rule'}
    ax = axmm(fig, 64, 56, 96, 5.0 * len(rows13))
    mk = dict(zip(h13[2:], 'os^'))
    for i, r in enumerate(rows13):
        vals = [num(x) for x in r[2:]]
        ax.plot([min(vals), max(vals)], [i, i], color='#b9b8b3', linewidth=0.8, zorder=2)
        for name, v in zip(h13[2:], vals):
            ax.plot([v], [i], linestyle='none', marker=mk[name], markersize=3.8, color=INK, markerfacecolor=INK if r[1] == 'A' else 'white',
                    markeredgewidth=0.8, zorder=3)
        if i == 0 or r[0] != rows13[i - 1][0]:
            ax.text((49.0 - 64) / 96, i, short[r[0]], transform=ax.get_yaxis_transform(), fontsize=FS, va='center', ha='right', color=INK)
    ax.set_yticks(range(len(rows13)))
    ax.set_yticklabels([f'arm {r[1]}' for r in rows13], fontsize=FS)
    ax.tick_params(axis='y', length=0)
    ax.tick_params(axis='x', labelsize=7)
    ax.set_ylim(len(rows13) - 0.5, -0.5)
    ax.set_xlim(-2, 100)
    ax.set_xlabel('Runs with a wrong decision, defective release (%)', labelpad=1, fontsize=7.4)
    ax.grid(axis='x', color=GRID, linewidth=0.5, zorder=0)
    ax.legend(handles=[Line2D([], [], marker=mk[n], color=INK, linestyle='none', markersize=3.8, label=n) for n in h13[2:]], loc='lower right',
              frameon=False, fontsize=6.2, handletextpad=0.2, labelspacing=0.25, borderaxespad=0.3)
    head(ax, 'b', 'Wrong decisions by model, rewriting experiment', dx=-63.0)
    # (c, d) a stop-and-refer rule replayed post hoc over the logged calls of the main study (not the live gate)
    tol = ['1 %', '5 %', '10 %']
    arms = 'ABCD'
    mk = dict(zip(arms, 'os^D'))
    get = lambda t, a: next(r for r in rows10 if r[0] == t and r[1] == a)
    ax = axmm(fig, 17, 125, 62, 44)
    for j, a in enumerate(arms):
        xs = [i + (j - 1.5) * 0.14 for i in range(3)]
        v = [ci(get(t, a)[2]) for t in tol]
        ax.plot(xs, [t[0] for t in v], color='#9a9993', linewidth=0.8, zorder=2)
        ax.errorbar(xs, [t[0] for t in v], yerr=[[t[0] - t[1] for t in v], [t[2] - t[0] for t in v]], fmt=mk[a], color=INK,
                    markerfacecolor=INK if a == 'D' else 'white', markersize=3.8, markeredgewidth=0.8, capsize=1.5, elinewidth=0.8, zorder=3, label=f'Arm {a}')
    ax.set_xticks(range(3))
    ax.set_xticklabels(tol, fontsize=7)
    ax.tick_params(axis='y', labelsize=7)
    ax.set_xlim(-0.5, 2.5)
    ax.set_ylim(-1, 36)
    ax.set_xlabel('Tolerance of the rule', labelpad=1, fontsize=7.4)
    ax.set_ylabel('Runs (%)', labelpad=2, fontsize=7.4)
    ax.grid(axis='y', color=GRID, linewidth=0.5, zorder=0)
    ax.legend(handles=[Line2D([], [], marker=mk[a], color=INK, linestyle='none', markersize=3.8, markerfacecolor=INK if a == 'D' else 'white',
                              markeredgewidth=0.8, label=f'Arm {a}') for a in arms], loc='upper left', ncol=2, frameon=False, fontsize=6.2,
              handletextpad=0.2, labelspacing=0.25, columnspacing=0.8, borderaxespad=0.2)
    head(ax, 'c', 'Stop-and-refer replay: wrong, not escalated', dx=-16.0)       # a post hoc replay over logged calls, not the live gate
    ax = axmm(fig, 112, 125, 62, 44)
    for a in arms:
        ax.plot(range(3), [num(get(t, a)[4]) for t in tol], color=INK, linewidth=0.8, marker=mk[a], markersize=3.8, markerfacecolor=INK if a == 'D' else 'white',
                markeredgewidth=0.8, zorder=3)
        ax.plot(range(3), [num(get(t, a)[7]) for t in tol], color=C_WRONG, linewidth=0.8, linestyle=(0, (3, 2)), marker=mk[a], markersize=3.8,
                markerfacecolor=C_WRONG if a == 'D' else 'white', markeredgewidth=0.8, zorder=3)
    ax.set_xticks(range(3))
    ax.set_xticklabels(tol, fontsize=7)
    ax.tick_params(axis='y', labelsize=7)
    ax.set_xlim(-0.5, 2.5)
    ax.set_ylim(-3, 100)
    ax.set_xlabel('Tolerance of the rule', labelpad=1, fontsize=7.4)
    ax.grid(axis='y', color=GRID, linewidth=0.5, zorder=0)
    ax.legend(handles=[Line2D([], [], color=INK, linewidth=0.8, label='Defective release,\nconsequential tasks'),
                       Line2D([], [], color=C_WRONG, linewidth=0.8, linestyle=(0, (3, 2)), label='Corrected release,\nall tasks')],
              loc='center right', bbox_to_anchor=(1.0, 0.43), frameon=False, fontsize=6.2, labelspacing=0.6, borderaxespad=0.2)   # clear of the 10 % markers
    head(ax, 'd', 'Stop-and-refer replay: runs escalated', dx=-15.0)
    save(fig, 'fig-supp-disagreement')


# ------------------------------------------------------------------------------------------------ S4
def failure_modes():
    h, ra = table('data-failure-modes-a')
    _, rb = table('data-failure-modes-b')
    drop = ('invalid', 'this session minus', 'Gate, minus arm D|Withheld, corrected', 'Wrong second version shown, minus arm D',
            'minus wrong second version shown')          # rows left to the source data: no information beyond the panels of Fig. 5
    rb = [r for r in rb if not any(d in f'{r[0]}|{r[1]}' or d in r[1].lower() for d in drop)]
    wrap = lambda s, n=34: '\n'.join(textwrap.wrap(s, n))
    step_b = 8.2
    H = 12 + 8.6 * len(ra) + 27 + step_b * len(rb) + 13
    fig = plt.figure(figsize=(180 * MM, H * MM))
    X0, WB = 84, 58
    ax = axmm(fig, X0, 12, WB, 8.6 * len(ra))
    for i, r in enumerate(ra):
        for cell, style, dy in ((r[1], 'main', -0.26), (r[2], 'ext', 0.0), (r[3], 'all', 0.26)):
            if CI.match(cell):
                mark(ax, None, i + dy, ci(cell), style)
    ax.axvline(0, color=INK, linewidth=0.7, zorder=1)
    ax.set_yticks(range(len(ra)))
    ax.set_yticklabels([wrap(r[0], 46) for r in ra], fontsize=FS, linespacing=1.05)
    ax.tick_params(axis='y', length=0)
    ax.tick_params(axis='x', labelsize=7)
    ax.set_ylim(len(ra) - 0.5, -0.5)
    ax.set_xlim(-26, 26)
    ax.set_xlabel('Difference (percentage points)', labelpad=1, fontsize=7.4)
    ax.grid(axis='x', color=GRID, linewidth=0.5, zorder=0)
    ax.legend(handles=[Line2D([], [], marker='D', color=INK, markerfacecolor=INK, linestyle='none', markersize=3.6, label='Main study (12)'),
                       Line2D([], [], marker='D', color=INK, markerfacecolor='white', linestyle='none', markersize=3.6, label='Extension (7)'),
                       Line2D([], [], marker='o', color=GREY, markerfacecolor=GREY, linestyle='none', markersize=3.6, label='Thirteen families')],
              loc='lower right', bbox_to_anchor=((178 - X0) / WB, 1.0), ncol=3, frameon=False, fontsize=6.2, handletextpad=0.2, columnspacing=0.9,
              borderaxespad=0.3)
    head(ax, 'a', 'Primary tests by group of families', dx=-(X0 - 1.0))
    ax = axmm(fig, X0, 12 + 8.6 * len(ra) + 27, WB, step_b * len(rb))
    tr = ax.get_yaxis_transform()
    for i, r in enumerate(rb):
        t = ci(r[2])
        mark(ax, None, i, t, 'main')
        ax.text(1.20, i, f'{t[0]:.1f}'.replace('-', MINUS), transform=tr, fontsize=FS, ha='right', va='center', color=INK)
        ax.text(1.58, i, r[3], transform=tr, fontsize=FS, ha='right', va='center', color=INK)
    ax.text(1.20, -0.9, 'Points', transform=tr, fontsize=6.0, ha='right', va='center', color=MUTED)
    ax.text(1.58, -0.9, 'Exact p', transform=tr, fontsize=6.0, ha='right', va='center', color=MUTED)
    ax.axvline(0, color=INK, linewidth=0.7, zorder=1)
    ax.set_yticks(range(len(rb)))
    # the roles-exchanged contrast is named in two lines like the others: its arm D runs had the defective release, as the state implies
    name = {'Roles exchanged: wrong second version beside a correct library, minus arm D with the defective release':
            'Roles exchanged: wrong second version beside a correct library, minus arm D'}
    ax.set_yticklabels([wrap(f'{name.get(r[0], r[0])} ({r[1].lower()})', 46) for r in rb], fontsize=6.2, linespacing=1.0)
    assert all(len(textwrap.wrap(f'{name.get(r[0], r[0])} ({r[1].lower()})', 46)) <= 2 for r in rb), 'a label of more than two lines'
    ax.tick_params(axis='y', length=0)
    ax.tick_params(axis='x', labelsize=7)
    ax.set_ylim(len(rb) - 0.5, -0.5)
    lims = [ci(r[2]) for r in rb]                    # limits from the data, padded, so that no interval is cut
    ax.set_xlim(5 * math.floor((min(t[1] for t in lims) - 4) / 5), 5 * math.ceil((max(t[2] for t in lims) + 4) / 5))
    ax.set_xticks([-50, 0, 50])
    ax.set_xlabel('Difference (percentage points)', labelpad=1, fontsize=7.4)
    ax.grid(axis='x', color=GRID, linewidth=0.5, zorder=0)
    head(ax, 'b', 'Secondary contrasts, nineteen families', dx=-(X0 - 1.0), dy=6.0)
    save(fig, 'fig-supp-failure-modes')


if __name__ == '__main__':
    robustness()
    disagreement()
    failure_modes()
    print('supplementary figures written')
