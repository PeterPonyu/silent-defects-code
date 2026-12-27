"""Figures 6 and 10 of the manuscript, on the canvas, fonts and layout checks of figures_paper.py.

  fig-agent-versions  Figure 10: agent runs with model-written versions, alternative libraries and a 1 % gate (amendment 5, 5,490 runs)
  fig-polarity        Figure 6: the polarity-inverted replication (4,104 runs)

Inputs: v3/amend5/results/analysis-amend5.json (its outcome table and analyses), the polarity analysis and scored runs in
box-results/polarity/. Every plotted number is read from those files or recomputed from the scored runs with the
analysis code's own functions, and checked against the analysis output where the analysis reports it.
Writes results/fig-agent-versions.(svg|pdf|png), results/fig-polarity.(svg|pdf|png) and the source data
results/source-data/data-agent-runs-{a,b,c,d,families}.csv and data-polarity-{a,b,families}.csv.
"""
import csv
import json
import os
import statistics
import sys
from collections import defaultdict

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

from figures_paper import (C_CORRECT, C_EXT, C_INVALID, C_MAIN, C_MARGIN, C_REF, C_WITHHELD, C_WRONG, FS_AXIS, FS_KEY,
                           FS_NOTE, FS_NUM, FS_TICK, GAP_T, GAP_X, GRID, INK, LS_REF, LW_REF, MINUS, MM, MUTED, PT, W_MM,
                           axmm, col_heads, errpt, fmt_num, fmt_p, phead, save, short_release, title_end, title_key, tw,
                           vgrid)

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
ROOT = os.path.dirname(V3)
RES = os.path.join(V3, 'results')
SD = os.path.join(RES, 'source-data')
A5_JSON = os.path.join(V3, 'amend5', 'results', 'analysis-amend5.json')
POL = os.path.join(ROOT, 'box-results', 'polarity')
sys.path.insert(0, os.path.join(V3, 'polarity', 'harness'))
import analysis_polarity as ap  # noqa: E402

ROW = 3.4
XP = 52.0
OUTK = [(C_WRONG, 'Wrong'), (C_WITHHELD, 'Withheld'), (C_INVALID, 'Invalid'), (C_CORRECT, 'Correct')]
MODELS = ('gpt-oss-120b', 'qwen3.6-35b-a3b', 'gemma-4-26b-a4b')
SHORT = {'gpt-oss-120b': 'gpt-oss', 'qwen3.6-35b-a3b': 'Qwen3.6', 'gemma-4-26b-a4b': 'Gemma 4'}
SHAPE = {'gpt-oss-120b': 'o', 'qwen3.6-35b-a3b': 's', 'gemma-4-26b-a4b': '^'}


def write_csv(name, header, rows):
    with open(os.path.join(SD, name), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def pct(x):
    return None if x is None else 100.0 * x


def forest_columns(ax, tr, heads):
    for x, h in heads:
        ax.text(x, ROW / 2.0, h, transform=tr, fontsize=FS_NOTE, color=MUTED, ha='right', va='center')


# ==============================================================================
# FIGURE 9: agent runs with model-written versions, alternative libraries and a gate
# ==============================================================================
def fig_agent_versions():
    A = json.load(open(A5_JSON))
    counts = defaultdict(lambda: dict(wrong=0, withheld=0, invalid=0, correct=0))
    for k, v in A['outcomes']['5'].items():
        _, _, variant, arm, release, _ = k.split('|')
        for cat in counts[(variant, arm, release)]:
            counts[(variant, arm, release)][cat] += v.get(cat, 0)
    conds = [('Arm B', 'rerun', 'B'), ('Arm D, correct 2nd', 'rerun', 'D'), ('Arm D, written', 'llm', 'D'),
             ('Arm D, library', 'lib', 'D'), ('Gate, written', 'gatellm', 'B')]
    P, S, sec = A['primary'], A['sensitivity'], A['secondary']
    # the run counts reproduce the analysis's family-mean rates (balanced design: equal runs per family and model)
    c = counts
    w = lambda v, a, r: c[(v, a, r)]['wrong'] / sum(c[(v, a, r)].values())
    nc = lambda v, a, r: 1.0 - c[(v, a, r)]['correct'] / sum(c[(v, a, r)].values())
    assert abs((w('llm', 'D', 'defective') - w('rerun', 'B', 'defective')) - P['P1']['mean']) < 1e-9
    assert abs((w('llm', 'D', 'defective') - w('rerun', 'D', 'defective')) - P['P2']['mean']) < 1e-9
    assert abs((nc('llm', 'D', 'corrected') - nc('rerun', 'B', 'corrected')) - P['P3']['mean']) < 1e-9

    H_MM = 185.0
    fig = plt.figure(figsize=(W_MM * MM, H_MM * MM))
    src_a, src_b, src_c, src_d = [], [], [], []

    # --- Panel a: outcome composition by condition and release
    Ya = 4.6
    title_a = 'Outcomes by second version (19 families; library 14)'
    phead(fig, 0.5, Ya, 'a', title_a)
    left = title_key(fig, 149.5, Ya, [(n, dict(fc=col)) for col, n in OUTK])
    assert left >= title_end(0.5, title_a) + 2.5, 'panel a key collides with the title'
    groups = [('Defective', 'defective'), ('Corrected', 'corrected')]
    GAP = 1.2
    HA = ROW + 2 * len(conds) * ROW + GAP
    YA0 = Ya + GAP_T
    WA = 122.0 - XP
    ax = axmm(fig, XP, YA0, WA, HA)
    tr = ax.get_yaxis_transform()
    X_CNT = (149.5 - XP) / WA
    y, yt, ylab = ROW + ROW / 2.0, [], []
    widest = max(tw(lab, FS_TICK) for lab, _, _ in conds)
    for gname, rel in groups:
        y0 = y
        for lab, variant, arm in conds:
            k = c[(variant, arm, rel)]
            n = sum(k.values())
            lft = 0.0
            for cat, col in zip(('wrong', 'withheld', 'invalid', 'correct'), (C_WRONG, C_WITHHELD, C_INVALID, C_CORRECT)):
                v = 100.0 * k[cat] / n
                ax.barh(y, v, left=lft, height=2.6, color=col, edgecolor='white', linewidth=0.45, zorder=2)
                if v >= 12.0:
                    ax.text(lft + v / 2.0, y, f'{v:.1f}', ha='center', va='center', fontsize=FS_NUM,
                            color='white' if col in (C_WRONG, C_WITHHELD) else INK, zorder=3)
                lft += v
            ax.text(X_CNT, y, f"{k['wrong']}/{k['withheld']}/{k['invalid']}/{k['correct']} ({n})", transform=tr,
                    ha='right', va='center', fontsize=FS_NUM, color=INK)
            src_a.append([rel, lab, k['wrong'], k['withheld'], k['invalid'], k['correct'], n,
                          f"{100.0 * k['wrong'] / n:.2f}", f"{100.0 * k['withheld'] / n:.2f}",
                          f"{100.0 * k['invalid'] / n:.2f}", f"{100.0 * k['correct'] / n:.2f}"])
            yt.append(y)
            ylab.append(lab)
            y += ROW
        x_g = (XP - 2.0 - widest - 2.0 - XP) / WA
        ax.text(x_g, (y0 + y - ROW) / 2.0, gname, transform=tr, ha='right', va='center', fontsize=FS_TICK, color=INK)
        assert XP - 2.0 - widest - 2.0 - tw(gname, FS_TICK) >= 0.5, 'panel a group label runs off the canvas'
        y += GAP
    ax.text(X_CNT, ROW / 2.0, 'W/H/I/C (runs)', transform=tr, ha='right', va='center', fontsize=FS_NOTE, color=MUTED)
    ax.set_yticks(yt)
    ax.set_yticklabels(ylab, fontsize=FS_TICK)
    ax.tick_params(axis='y', length=0, pad=2.0)
    ax.set_xlim(0, 100)
    ax.set_ylim(HA, 0.0)
    ax.set_xlabel('Runs (%)', fontsize=FS_AXIS, labelpad=1.2)
    ax.spines['left'].set_visible(False)

    # --- Panel b: primary tests with main and extension estimates
    Yb = YA0 + HA + GAP_X
    phead(fig, 0.5, Yb, 'b', 'Primary tests (Holm-adjusted), written versions', 'Band = ±20 pts; tick = 5-pt bound',
          right_mm=149.5)
    PB = 5.6
    Y0B = ROW + 3.0
    HB = Y0B + 3 * PB + 4.2
    YB0 = Yb + GAP_T
    WB = 118.0 - XP
    ax = axmm(fig, XP, YB0, WB, HB)
    tr = ax.get_yaxis_transform()
    X_PTS, X_RAW, X_ADJ = (126.0 - XP) / WB, (138.0 - XP) / WB, (149.5 - XP) / WB
    tests = [('P1', f'Written {MINUS} arm B (wrong, def.)', 'band'),
             ('P2', f'Written {MINUS} arm D (wrong, def.)', 'band'),
             ('P3', f'Written {MINUS} arm B (not correct, cor.)', 'bound'),
             ('P4', f'Right {MINUS} copying draws (wrong, def.)', 'band')]
    vgrid(ax, [-40, -20, 0, 20], ROW, HB)              # grid and zero line stop below the head row
    yb = []
    for i, (key, lab, mark) in enumerate(tests):
        yc = Y0B + i * PB
        yb.append(yc)
        v = P[key]
        m = pct(v['mean'])
        lo, hi = [pct(x) for x in v['ci95']]
        if mark == 'band':
            ax.add_patch(plt.Rectangle((-20, yc - 2.2), 40, 5.8, facecolor=C_MARGIN, edgecolor='none', zorder=1))
        else:
            ax.plot([5, 5], [yc - 2.4, yc + 3.8], color=C_REF, linewidth=1.0, linestyle=(0, (2, 1.5)), zorder=2)
        testable = v['p_exact'] is not None
        if testable:
            for cohort, col, filled, dy in (('main', C_MAIN, True, 1.4), ('ext', C_EXT, False, 2.8)):
                s = S[cohort][key]
                errpt(ax, pct(s['mean']), yc + dy, pct(s['ci95'][0]), pct(s['ci95'][1]), color=col, filled=filled,
                      horizontal=True, marker='D', size=3.4, lw=0.75, zorder=3)
                src_b.append([key, cohort, s['families'], f"{pct(s['mean']):.2f}", f"{pct(s['ci95'][0]):.2f}",
                              f"{pct(s['ci95'][1]):.2f}", '', ''])
        col = INK if testable else MUTED          # P4 (grey) was not testable
        errpt(ax, m, yc, lo, hi, color=col, filled=True, horizontal=True, marker='o', size=4.6, lw=1.1, zorder=5)
        ax.text(X_PTS, yc, fmt_num(m), transform=tr, fontsize=FS_NUM, color=col, ha='right', va='center')
        ax.text(X_RAW, yc, fmt_p(v['p_exact']) if testable else 'not', transform=tr, fontsize=FS_NUM, color=col,
                ha='right', va='center')
        ax.text(X_ADJ, yc, fmt_p(v['p_holm']) if testable else 'testable', transform=tr, fontsize=FS_NUM, color=col,
                ha='right', va='center')
        src_b.append([key, 'all', v['families'], f'{m:.2f}', f'{lo:.2f}', f'{hi:.2f}',
                      '' if not testable else f"{v['p_exact']:.6f}", '' if not testable else f"{v['p_holm']:.6f}"])
    forest_columns(ax, tr, ((X_PTS, 'Pts'), (X_RAW, 'Raw p'), (X_ADJ, 'Adj. p')))
    ax.set_yticks(yb)
    ax.set_yticklabels([t[1] for t in tests], fontsize=FS_TICK)
    ax.tick_params(axis='y', length=0, pad=2.0)
    ax.set_xlim(-62, 32)
    ax.set_xticks([-40, -20, 0, 20])
    ax.set_ylim(HB, 0.0)
    ax.spines['left'].set_bounds(ROW, HB)
    ax.set_xlabel('Difference (percentage points)', fontsize=FS_AXIS, labelpad=1.2)
    ax.legend(handles=[
        Line2D([], [], marker='o', color=INK, markerfacecolor=INK, ls='none', ms=4.4, label='All 19'),
        Line2D([], [], marker='D', color=C_MAIN, markerfacecolor=C_MAIN, ls='none', ms=3.4, label='Main (12)'),
        Line2D([], [], marker='D', color=C_EXT, markerfacecolor='white', ls='none', ms=3.4, label='Ext. (7)'),
    ], loc='center left', bbox_to_anchor=(0.0, ROW / 2.0), bbox_transform=tr, ncol=3, frameon=True, facecolor='white',
        edgecolor='none', framealpha=1.0, handlelength=0.7, handletextpad=0.3, columnspacing=0.9, borderpad=0.1,
        borderaxespad=0.1)

    # --- Panel c: secondary contrasts (column heads on the title line)
    Yc = YB0 + HB + GAP_X
    title_c = 'Secondary contrasts'
    phead(fig, 0.5, Yc, 'c', title_c)
    rows_c = [('lib-B wrong', f'Library {MINUS} arm B (wrong, def.)'),
              ('lib-D wrong', f'Library {MINUS} arm D (wrong, def.)'),
              ('lib-B cost', f'Library {MINUS} arm B (not ok, cor.)'),
              ('gate-llm wrong', f'Gate {MINUS} written shown (wrong, def.)'),
              ('gate-B cost', f'Gate {MINUS} arm B (not ok, cor.)'),
              ('rmw', f'Right {MINUS} wrong-side draws (wrong, def.)')]
    HC = len(rows_c) * ROW
    YC0 = Yc + GAP_T
    ax = axmm(fig, XP, YC0, WB, HC)
    tr = ax.get_yaxis_transform()
    X_F = (138.0 - XP) / WB
    col_heads(fig, Yc, ((126.0, 'Pts'), (138.0, 'Fams'), (149.5, 'Exact p')), clear_mm=title_end(0.5, title_c))
    ax.axvline(0, color=INK, linewidth=0.75, zorder=1)
    for i, (key, lab) in enumerate(rows_c):
        v = sec['right_minus_wrong_side'] if key == 'rmw' else sec['contrasts'][key]
        yc = ROW / 2.0 + i * ROW
        m, lo, hi = pct(v['mean']), pct(v['ci95'][0]), pct(v['ci95'][1])
        errpt(ax, m, yc, lo, hi, color=C_MAIN, filled=True, horizontal=True, marker='D', size=3.6, lw=0.85)
        ax.text(X_PTS, yc, fmt_num(m), transform=tr, fontsize=FS_NUM, color=INK, ha='right', va='center')
        ax.text(X_F, yc, str(v['families']), transform=tr, fontsize=FS_NUM, color=INK, ha='right', va='center')
        ax.text(X_ADJ, yc, fmt_p(v['p_exact']), transform=tr, fontsize=FS_NUM, color=INK, ha='right', va='center')
        src_c.append([lab, v['families'], f'{m:.2f}', f'{lo:.2f}', f'{hi:.2f}', f"{v['p_exact']:.6f}"])
    ax.set_yticks([ROW / 2.0 + i * ROW for i in range(len(rows_c))])
    ax.set_yticklabels([short_release(r[1]) for r in rows_c], fontsize=FS_TICK)
    ax.tick_params(axis='y', length=0, pad=2.0)
    ax.set_ylim(HC, 0.0)
    ax.set_xlim(-62, 72)
    ax.set_xticks([-50, -25, 0, 25, 50])
    ax.set_xlabel('Difference (percentage points)', fontsize=FS_AXIS, labelpad=1.2)
    ax.grid(axis='x', color=GRID, linewidth=0.5, zorder=0)

    # --- Panel d: wrong decisions by the drawn written version's state at the task
    Yd = YC0 + HC + GAP_X
    title_d = 'Wrong decisions by the drawn written version'
    phead(fig, 0.5, Yd, 'd', title_d)
    states = [('right', 'Agrees with corrected'), ('independent_failure/correct', 'Other value, correct side'),
              ('no_value', 'No value'), ('independent_failure/wrong', 'Other value, wrong side')]
    left = title_key(fig, 149.5, Yd, [('Defective', dict(marker='D', color=C_WRONG, ls='none')),
                                      ('Corrected', dict(marker='D', color=C_MAIN, mfc='white', ls='none'))])
    assert left >= title_end(0.5, title_d) + 2.5, 'panel d key collides with the title'
    HD = ROW + len(states) * ROW
    YD0 = Yd + GAP_T
    WD = 118.0 - XP
    ax = axmm(fig, XP, YD0, WD, HD)
    tr = ax.get_yaxis_transform()
    X_N1, X_N2 = (134.0 - XP) / WD, (149.5 - XP) / WD
    for x, h in ((X_N1, 'Def. n (f)'), (X_N2, 'Cor. n (f)')):
        ax.text(x, ROW / 2.0, h, transform=tr, fontsize=FS_NOTE, color=MUTED, ha='right', va='center')
    nat = sec['natural_by_state']
    for i, (key, lab) in enumerate(states):
        yc = ROW + ROW / 2.0 + i * ROW
        cells = []
        for rel, col, filled, dy in (('defective', C_WRONG, True, -0.55), ('corrected', C_MAIN, False, 0.55)):
            g = nat[rel][key]
            o = g['outcomes']['wrong']
            m, lo, hi = pct(o['mean']), pct(o['ci95'][0]), pct(o['ci95'][1])
            errpt(ax, m, yc + dy, lo, hi, color=col, filled=filled, horizontal=True, marker='D', size=3.4, lw=0.8)
            cells.append(f"{g['count']} ({o['families']})")
            src_d.append([rel, lab, g['count'], o['families'], f'{m:.2f}', f'{lo:.2f}', f'{hi:.2f}'])
        ax.text(X_N1, yc, cells[0], transform=tr, fontsize=FS_NUM, color=INK, ha='right', va='center')
        ax.text(X_N2, yc, cells[1], transform=tr, fontsize=FS_NUM, color=INK, ha='right', va='center')
    ax.set_yticks([ROW + ROW / 2.0 + i * ROW for i in range(len(states))])
    ax.set_yticklabels([s[1] for s in states], fontsize=FS_TICK)
    ax.tick_params(axis='y', length=0, pad=2.0)
    ax.set_ylim(HD, 0.0)
    ax.set_xlim(-3, 100)                    # markers at 0 % stay clear of the axis line
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.spines['left'].set_bounds(ROW, HD)
    ax.set_xlabel('Wrong decisions (%)', fontsize=FS_AXIS, labelpad=1.2)
    vgrid(ax, [25, 50, 75, 100], ROW, HD, zero=False)  # the grid stops below the head row
    assert nat['defective']['copy']['count'] == 4

    save(fig, 'fig-agent-versions')
    write_csv('data-agent-runs-a.csv', ['release', 'condition', 'wrong', 'withheld', 'invalid', 'correct', 'runs',
                                        'wrong_pct', 'withheld_pct', 'invalid_pct', 'correct_pct'], src_a)
    write_csv('data-agent-runs-b.csv', ['test', 'families_set', 'families', 'estimate_pp', 'ci_low', 'ci_high', 'p_exact',
                                        'p_holm'], src_b)
    write_csv('data-agent-runs-c.csv', ['contrast', 'families', 'estimate_pp', 'ci_low', 'ci_high', 'p_exact'], src_c)
    write_csv('data-agent-runs-d.csv', ['release', 'drawn_version_state', 'runs', 'families', 'wrong_pct', 'ci_low',
                                        'ci_high'], src_d)
    fams = P['P1']['planned_families']
    write_csv('data-agent-runs-families.csv', ['family', 'P1_pp', 'P2_pp', 'P3_pp', 'P4_pp'],
              [[f] + [f"{pct(P[t]['per_family'][f]):.2f}" if f in P[t]['per_family'] else '' for t in ('P1', 'P2', 'P3', 'P4')]
               for f in fams])


# ==============================================================================
# FIGURE 10: polarity-inverted replication
# ==============================================================================
def fig_polarity():
    R = json.load(open(os.path.join(POL, 'analysis-polarity.json')))
    rows = ap.load(os.path.join(POL, 'box-out'))
    models, incomplete = ap.complete_models(rows)
    assert not incomplete and sorted(models) == sorted(MODELS)
    w = ap.rates(rows, models)
    fams = sorted({r['family'] for r in rows})
    assert fams == R['families']
    for f in fams:      # the cell rates reproduce the analysis's family values
        assert abs(ap.polarity(w, f, 'A') - R['primary']['P1_polarity_armA']['per_family'][f]) < 1e-12
        assert abs(ap.klass(w, f, 'A') - R['primary']['P2_class_armA']['per_family'][f]) < 1e-12
    per_model = {m: ap.rates(rows, [m]) for m in models}
    ev = defaultdict(lambda: [0, 0])
    for r in rows:
        if r['condition'] == 'defective':
            e = ev[(ap.CLS[r['cls']], r['wording'], r['arm'])]
            e[0] += int(r['outcome'] in ap.WRONG)
            e[1] += 1

    H_MM = 185.0
    fig = plt.figure(figsize=(W_MM * MM, H_MM * MM))
    src_a, src_b = [], []

    # --- Panel a: cells (one y-axis title for the row; the arm-D plot has its own scale)
    Ya = 4.6
    title_a = 'Wrong decisions by task class and wording (defective release)'
    phead(fig, 0.5, Ya, 'a', title_a)
    YA0 = Ya + 3.0                            # the top tick label stands above the plot
    HA = 40.0
    cells = [('U', 'o', 0.0), ('U', 'i', 1.15), ('C', 'o', 2.75), ('C', 'i', 3.9)]
    wrong_ans = {('U', 'o'): 'yes', ('U', 'i'): 'no', ('C', 'o'): 'no', ('C', 'i'): 'yes'}
    col_ans = {'yes': C_WRONG, 'no': C_MAIN}
    y_grp = -(2.0 * PT + 3.15 + 0.35) / HA   # task classes directly under the wording labels
    for arm, x0, wa, ymax in (('A', 12.0, 64.0, 100.0), ('D', 83.5, 66.0, 30.0)):
        ax = axmm(fig, x0, YA0, wa, HA)
        for k, v, x in cells:
            vals = [w[(f, k, v, arm, 'defective')] for f in fams]
            m = 100.0 * statistics.mean(vals)
            lo, hi = [100.0 * b for b in ap.boot(vals)]
            col = col_ans[wrong_ans[(k, v)]]
            errpt(ax, x, m, lo, hi, color=col, filled=(v == 'o'), marker='D', size=4.4, lw=1.0, zorder=5)
            # the value beside its point, in the answer colour that the key explains
            ax.text(x - 0.13, m, fmt_num(m), fontsize=FS_NUM, color=col, ha='right', va='center')
            pm = []
            for mod in models:
                vm = 100.0 * statistics.mean(per_model[mod][(f, k, v, arm, 'defective')] for f in fams)
                pm.append(vm)
                ax.plot([x + 0.3], [vm], marker=SHAPE[mod], ms=2.8, mfc='white', mec=MUTED, mew=0.7, ls='none', zorder=4)
            e = ev[(k, v, arm)]
            src_a.append([arm, {'U': 'unsafe', 'C': 'conservative'}[k], {'o': 'original', 'i': 'inverted'}[v],
                          wrong_ans[(k, v)], f'{m:.2f}', f'{lo:.2f}', f'{hi:.2f}'] + [f'{x:.2f}' for x in pm] + [e[0], e[1]])
        ax.set_xlim(-0.8, 4.55)                 # room for the scale label above the first cells
        ax.set_xticks([x for _, _, x in cells])
        ax.set_xticklabels(['Original', 'Inverted', 'Original', 'Inverted'], fontsize=FS_TICK)
        ax.tick_params(axis='x', length=0, pad=2.0)
        for xc, name in ((0.575, 'Unsafe'), (3.325, 'Conservative')):
            ax.text(xc, y_grp, name, transform=ax.get_xaxis_transform(), ha='center', va='top', fontsize=FS_TICK, color=INK)
        ax.set_ylim(0, ymax)
        if arm == 'A':
            ax.set_ylabel('Wrong decisions (%)', fontsize=FS_AXIS, labelpad=1.5)
        ax.grid(axis='y', color=GRID, linewidth=0.5, zorder=0)
        # the two plots have different y scales; each label states its own
        ax.text(0.015, 0.97, f'Arm {arm} (0–{ymax:.0f} %)', transform=ax.transAxes, ha='left', va='top', fontsize=FS_TICK,
                color=INK)
        if arm == 'A':
            ax.legend(handles=[Line2D([], [], marker='D', color=C_WRONG, ls='none', ms=4.0, label='Wrong answer yes'),
                               Line2D([], [], marker='D', color=C_MAIN, ls='none', ms=4.0, label='Wrong answer no')],
                      loc='lower left', frameon=False, handletextpad=0.3, borderaxespad=0.3, fontsize=FS_KEY)
        else:
            ax.legend(handles=[Line2D([], [], marker=SHAPE[m], color=MUTED, mfc='white', ls='none', ms=3.2, label=SHORT[m])
                               for m in models], loc='upper right', frameon=False, ncol=1, handletextpad=0.2,
                      labelspacing=0.25, borderaxespad=0.3, fontsize=FS_KEY)

    # --- Panel b: polarity and class contrasts (column heads on the title line)
    Yb = YA0 + HA + GAP_X - 0.9              # the class labels under panel a end above where an axis title would
    title_b = 'Polarity and class contrasts (band = ±10 pts)'
    phead(fig, 0.5, Yb, 'b', title_b)
    pr, sc = R['primary'], R['secondary']
    rows_b = [('Polarity, arm A', pr['P1_polarity_armA'], True),
              ('Class, arm A', pr['P2_class_armA'], True),
              ('Polarity, arm D', sc['P1_polarity_armD'], False),
              ('Class, arm D', sc['P2_class_armD'], False),
              ('Polarity, both arms', sc['P1_polarity_pooled_arms'], False),
              ('Class, both arms', sc['P2_class_pooled_arms'], False),
              ('Polarity, corrected (not ok)', sc['P1_polarity_corrected_release_armA_not_correct'], False),
              ('Session drift, arm A', sc['session_drift_armA_original_wording'], False),
              ('Session drift, arm D', sc['session_drift_armD_original_wording'], False)]
    HB = len(rows_b) * ROW
    YB0 = Yb + GAP_T
    WB = 118.0 - XP
    ax = axmm(fig, XP, YB0, WB, HB)
    tr = ax.get_yaxis_transform()
    X_PTS, X_RAW, X_ADJ = (126.0 - XP) / WB, (138.0 - XP) / WB, (149.5 - XP) / WB
    col_heads(fig, Yb, ((126.0, 'Pts'), (138.0, 'Raw p'), (149.5, 'Adj. p')), clear_mm=title_end(0.5, title_b))
    ax.add_patch(plt.Rectangle((-10, 0), 20, HB, facecolor=C_MARGIN, edgecolor='none', zorder=0.5))
    ax.axvline(0, color=INK, linewidth=0.75, zorder=1)
    for i, (lab, v, primary) in enumerate(rows_b):
        yc = ROW / 2.0 + i * ROW
        m, lo, hi = pct(v['mean']), pct(v['ci95_bootstrap'][0]), pct(v['ci95_bootstrap'][1])
        col = INK if primary else C_MAIN
        errpt(ax, m, yc, lo, hi, color=col, filled=True, horizontal=True, marker='o' if primary else 'D',
              size=4.4 if primary else 3.4, lw=1.0 if primary else 0.8, zorder=5)
        ax.text(X_PTS, yc, fmt_num(m), transform=tr, fontsize=FS_NUM, color=INK, ha='right', va='center')
        ax.text(X_RAW, yc, fmt_p(v['p_exact']), transform=tr, fontsize=FS_NUM, color=INK, ha='right', va='center')
        if primary:
            ax.text(X_ADJ, yc, fmt_p(v['p_holm']), transform=tr, fontsize=FS_NUM, color=INK, ha='right', va='center')
        src_b.append([lab, v['families'], f'{m:.2f}', f'{lo:.2f}', f'{hi:.2f}', f"{v['p_exact']:.6f}",
                      f"{v['p_holm']:.6f}" if primary else ''])
    ax.set_yticks([ROW / 2.0 + i * ROW for i in range(len(rows_b))])
    shown = {'Polarity, corrected (not ok)': f'Polarity (not correct, cor.)'}   # printed shorthand; source data keep labels
    ax.set_yticklabels([shown.get(r[0], r[0]) for r in rows_b], fontsize=FS_TICK)
    ax.tick_params(axis='y', length=0, pad=2.0)
    ax.set_ylim(HB, 0.0)
    ax.set_xlim(-14, 18)
    ax.set_xticks([-10, -5, 0, 5, 10, 15])
    ax.set_xlabel('Difference (percentage points)', fontsize=FS_AXIS, labelpad=1.2)
    ax.grid(axis='x', color=GRID, linewidth=0.5, zorder=0)

    # --- Panel c: the second value under both wordings (head row: the note fills the title line)
    Yc = YB0 + HB + GAP_X
    phead(fig, 0.5, Yc, 'c', 'Second value (arm D) under both wordings', 'Dashed = 20-pt minimum effect', right_mm=149.5)
    rows_c = [(f'D {MINUS} A, inverted wording', pr['P3_D_minus_A_inverted'], True),
              (f'D {MINUS} A, original wording', sc['D_minus_A_original_wording'], False),
              (f'Inverted {MINUS} original (D {MINUS} A)', sc['D_minus_A_inverted_minus_original'], False)]
    HC = ROW + len(rows_c) * ROW
    YC0 = Yc + GAP_T
    ax = axmm(fig, XP, YC0, WB, HC)
    tr = ax.get_yaxis_transform()
    vgrid(ax, [-60, -40, -20, 0], ROW, HC)    # grid and zero line stop below the head row
    ax.vlines([-20], ROW, HC, color=C_REF, linewidth=LW_REF, linestyle=LS_REF, zorder=1)
    for i, (lab, v, primary) in enumerate(rows_c):
        yc = ROW + ROW / 2.0 + i * ROW
        m, lo, hi = pct(v['mean']), pct(v['ci95_bootstrap'][0]), pct(v['ci95_bootstrap'][1])
        col = INK if primary else C_MAIN
        errpt(ax, m, yc, lo, hi, color=col, filled=True, horizontal=True, marker='o' if primary else 'D',
              size=4.4 if primary else 3.4, lw=1.0 if primary else 0.8, zorder=5)
        ax.text(X_PTS, yc, fmt_num(m), transform=tr, fontsize=FS_NUM, color=INK, ha='right', va='center')
        ax.text(X_RAW, yc, fmt_p(v['p_exact']), transform=tr, fontsize=FS_NUM, color=INK, ha='right', va='center')
        if primary:
            ax.text(X_ADJ, yc, fmt_p(v['p_holm']), transform=tr, fontsize=FS_NUM, color=INK, ha='right', va='center')
        src_b.append([lab, v['families'], f'{m:.2f}', f'{lo:.2f}', f'{hi:.2f}', f"{v['p_exact']:.6f}",
                      f"{v['p_holm']:.6f}" if primary else ''])
    forest_columns(ax, tr, ((X_PTS, 'Pts'), (X_RAW, 'Raw p'), (X_ADJ, 'Adj. p')))
    ax.set_yticks([ROW + ROW / 2.0 + i * ROW for i in range(len(rows_c))])
    ax.set_yticklabels([r[0] for r in rows_c], fontsize=FS_TICK)
    ax.tick_params(axis='y', length=0, pad=2.0)
    ax.set_ylim(HC, 0.0)
    ax.set_xlim(-66, 10)
    ax.set_xticks([-60, -40, -20, 0])
    ax.spines['left'].set_bounds(ROW, HC)
    ax.set_xlabel('Difference (percentage points)', fontsize=FS_AXIS, labelpad=1.2)

    save(fig, 'fig-polarity')
    write_csv('data-polarity-a.csv', ['arm', 'task_class', 'wording', 'wrong_answer', 'wrong_pct_family_mean', 'ci_low',
                                      'ci_high', 'wrong_pct_gpt-oss-120b', 'wrong_pct_qwen3.6-35b-a3b',
                                      'wrong_pct_gemma-4-26b-a4b', 'wrong_runs', 'runs'],
              [r[:7] + [r[7 + models.index(m)] for m in MODELS] + r[10:] for r in src_a])
    write_csv('data-polarity-b.csv', ['contrast', 'families', 'estimate_pp', 'ci_low', 'ci_high', 'p_exact', 'p_holm'], src_b)
    write_csv('data-polarity-families.csv', ['family', 'P1_polarity_armA_pp', 'P2_class_armA_pp', 'P3_D_minus_A_inverted_pp'],
              [[f] + [f"{100.0 * pr[t]['per_family'][f]:.2f}" for t in ('P1_polarity_armA', 'P2_class_armA',
                                                                         'P3_D_minus_A_inverted')] for f in fams])


def main():
    fig_agent_versions()
    fig_polarity()
    print('wrote Figures 6 and 10 (SVG, PDF, PNG) and their source data to', RES)


if __name__ == '__main__':
    main()
