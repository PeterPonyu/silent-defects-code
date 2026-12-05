"""Figure 9: Complete agent-free audit of blindly generated model-written versions (284 usable of 475)
and 33 alternative-library adapters across all 19 defect families.

Drawn on the same 150 mm canvas and with the same type sizes as Figures 2-7 (see figures_paper.save).
Writes results/fig-second-versions.(svg|pdf|png) and results/figure-source-second-versions.csv.
"""
import csv
import json
from pathlib import Path

from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from figures import NAMES
from figures_ext import EXT_NAMES
from figures_paper import (
    C_GUARD, C_MAIN, C_POOL, C_RIGHT, C_WRONG,
    FS_AXIS, FS_KEY, FS_NOTE, FS_NUM, FS_TICK, GAP_T, GAP_X, GRID, INK, MM, MUTED, SPINE, W_MM,
    axmm, errpt, phead, plt, save,
)

V3 = Path(__file__).resolve().parents[1]
ALL_NAMES = {**NAMES, **EXT_NAMES}

WRITER_ORDER = [
    ('gpt-oss-120b', 'gpt-oss-120b*'),
    ('gemma-4-31b', 'Gemma 4 31B'),
    ('gemma-4-26b-a4b', 'Gemma 4 26B*'),
    ('qwen3.6-27b', 'Qwen3.6-27B'),
    ('qwen3.6-35b-a3b', 'Qwen3.6-35B*'),
]


def main():
    summary = json.loads((V3 / 'amend5/results/agent-free-summary.json').read_text())
    states = summary['states']
    usab = summary['usability']
    coinc = summary['coincident_failure']
    timing = summary['exposure_to_fix']['states_by_timing']

    H_MM = 185.0
    fig = plt.figure(figsize=(W_MM * MM, H_MM * MM))
    records = []
    C_NONE = '#cbd5e1'      # cut off / no value
    # every plot below uses millimetres from its top edge as the y unit

    # ========================================================================= PANEL A
    Ya, HA = 4.6, 30.0
    phead(fig, 0.5, Ya, 'a', 'Generation yield', '95 reqs/writer (* = agent)', right_mm=72.5)
    XA, WA = 28.6, 72.5 - 28.6
    ax = axmm(fig, XA, Ya + GAP_T, WA, HA)
    tr = ax.get_yaxis_transform()
    y_rows = []
    for key, lab in WRITER_ORDER:
        u = usab['written']['by_writer'][key]
        usable = u['usable']
        cutoff = u['unusable_by_reason'].get('cut off', 0)
        other_u = u['versions'] - usable - cutoff
        y_rows.append((lab, usable, cutoff, other_u, u['versions']))
    lib_u = usab['library']['all']
    y_rows.append(('Alt. libraries (14 fams)', lib_u['usable'], 0, 0, lib_u['versions']))
    ys_a = [1.75 + 3.5 * i for i in range(5)] + [1.75 + 3.5 * 5 + 0.8]

    for i, ((lab, n_ok, n_cut, n_err, tot), y) in enumerate(zip(y_rows, ys_a)):
        p_ok, p_cut, p_err = 100.0 * n_ok / tot, 100.0 * n_cut / tot, 100.0 * n_err / tot
        ax.barh(y, p_ok, height=2.6, color=C_RIGHT if i < 5 else C_MAIN, edgecolor='white', lw=0.45, zorder=2)
        ax.barh(y, p_cut, left=p_ok, height=2.6, color=C_NONE, edgecolor='white', lw=0.45, zorder=2)
        ax.barh(y, p_err, left=p_ok + p_cut, height=2.6, color=C_WRONG, edgecolor='white', lw=0.45, zorder=2)
        if p_ok >= 22:
            ax.text(p_ok / 2.0, y, f'{n_ok}/{tot}', ha='center', va='center', fontsize=FS_NUM, color='white', zorder=3)
        else:
            ax.text(p_ok + 1.8, y, f'{n_ok}/{tot}', ha='left', va='center', fontsize=FS_NUM, color=INK, zorder=3)
        if p_cut >= 22:
            ax.text(p_ok + p_cut / 2.0, y, f'{n_cut} cut', ha='center', va='center', fontsize=FS_NUM, color=INK, zorder=3)
        records.append(['a', lab, 'usable_count', tot, n_ok, 100.0 * n_ok / tot, '', ''])
    ax.set_yticks(ys_a)
    ax.set_yticklabels([r[0] for r in y_rows], fontsize=FS_TICK)
    ax.tick_params(axis='y', length=0, pad=2.0)
    ax.set_ylim(HA, 0.0)
    ax.set_xlim(0, 102)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xlabel('Share of requests (%)', fontsize=FS_AXIS, labelpad=1.2)
    ax.spines['left'].set_visible(False)
    # key in the empty rows below the bars
    ax.legend(handles=[
        Patch(facecolor=C_RIGHT, label='Usable LLM (284/475)'),
        Patch(facecolor=C_WRONG, label='Import/fmt (3)'),
        Patch(facecolor=C_NONE, label='Cut off (188)'),
        Patch(facecolor=C_MAIN, label='Alt. lib (33/33)'),
    ], loc='lower left', bbox_to_anchor=((0.5 - XA) / WA, HA - 0.2), bbox_transform=tr, ncol=2, frameon=False,
        fontsize=FS_KEY, handlelength=0.9, handletextpad=0.3, columnspacing=0.9, labelspacing=0.25, borderpad=0,
        borderaxespad=0)

    # ========================================================================= PANEL B
    phead(fig, 75.5, Ya, 'b', 'Family-mean accuracy', 'Equal family weight, 95 % CI', right_mm=149.5)
    XB, WB = 101.5, 47.0
    ax = axmm(fig, XB, Ya + GAP_T, WB, HA)
    cats_b = [
        ('right', 'Agrees w/ corrected'),
        ('copy', 'Copies defective'),
        ('independent_failure', 'Other numeric'),
        ('no_value', 'No value'),
        None,
        ('decision_correct', 'Correct decision'),
        ('decision_wrong', 'Wrong decision'),
        ('decision_none', 'No decision'),
    ]
    srcs_b = [
        ('written', 'Written (19f)', C_MAIN, 'o', True, -1.1, 3.8),
        ('library', 'Alt. lib (14f)', C_RIGHT, 's', False, 0.0, 3.8),
        ('written_without_agent_writers', 'Non-agent', C_POOL, '^', True, 1.1, 3.4),
    ]
    ys_b, yl_b, y = [], [], 1.9
    for item in cats_b:
        if item is None:      # numerical classification above, standalone decisions below
            ax.axhline(y - 3.75 + 2.625, color=SPINE, linewidth=0.55, linestyle=':', zorder=1)
            y += 1.5
            continue
        ckey, clab = item
        for skey, slab, col, mk, filled, dy, sz in srcs_b:
            est = states[skey]['pooled'][ckey]
            m = 100.0 * est['mean']
            lo, hi = [100.0 * v for v in est['ci95']]
            errpt(ax, m, y + dy, lo, hi, color=col, filled=filled, horizontal=True, marker=mk, size=sz, lw=0.8)
            records.append(['b', skey, ckey, states[skey]['families'], states[skey]['pairs'], m, lo, hi])
        ys_b.append(y)
        yl_b.append(clab)
        y += 3.75
    ax.set_yticks(ys_b)
    ax.set_yticklabels(yl_b, fontsize=FS_TICK)
    ax.tick_params(axis='y', length=0, pad=2.0)
    ax.set_ylim(HA, 0.0)
    ax.set_xlim(-3, 103)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xlabel('Family-mean share (%)', fontsize=FS_AXIS, labelpad=1.2)
    ax.grid(axis='x', color=GRID, linewidth=0.5, zorder=0)
    # key in the empty right half of rows 2-4 (all estimates there are below 50 %); white, it hides the grid lines
    ax.legend(handles=[Line2D([], [], marker=mk, color=col, markerfacecolor=col if fl else 'white', ls='none', ms=sz, label=lab)
                       for _, lab, col, mk, fl, _, sz in srcs_b],
              loc='upper right', bbox_to_anchor=(1.0, 4.4), bbox_transform=ax.get_yaxis_transform(), ncol=1,
              frameon=True, facecolor='white', edgecolor='none', framealpha=1.0, fontsize=FS_KEY,
              handlelength=0.8, handletextpad=0.35, labelspacing=0.25, borderpad=0.2, borderaxespad=0)

    # ========================================================================= PANEL C
    Yc = Ya + GAP_T + HA + GAP_X
    phead(fig, 0.5, Yc, 'c', 'Per-family audit of 284 model-written modules', 'Sorted by fix agreement', right_mm=149.5)
    pf_w = states['written']['per_family']
    pf_l = states['library']['per_family']
    main_sorted = sorted(NAMES.keys(), key=lambda f: (-pf_w[f]['right'], -pf_w[f]['decision_correct'], f))
    ext_sorted = sorted(EXT_NAMES.keys(), key=lambda f: (-pf_w[f]['right'], -pf_w[f]['decision_correct'], f))
    fam_rows = [(f, 'main') for f in main_sorted] + [(None, 'gap')] + [(f, 'ext') for f in ext_sorted]

    RC = 3.2
    HC = RC * (len(fam_rows) + 1)          # one head row, the families and the Main/Ext heading row
    XC, WC = 37.0, 71.0
    ax = axmm(fig, XC, Yc + GAP_T, WC, HC)
    tr = ax.get_yaxis_transform()
    col_x = {k: (v - XC) / WC for k, v in (('n', 113.5), ('dec', 125.0), ('lib', 139.5), ('copy', 149.5))}
    yt_c, yl_c, y = [], [], RC + RC / 2.0
    for f, grp in fam_rows:
        if f is None:
            ax.text((0.5 - XC) / WC, y, 'Ext. (7)', transform=tr, fontsize=FS_TICK, color=INK, ha='left', va='center')
            y += RC
            continue
        d = pf_w[f]
        segs = [
            ('right', 100.0 * d['right'], C_RIGHT),
            ('copy', 100.0 * d['copy'], C_WRONG),
            ('independent_failure', 100.0 * d['independent_failure'], C_GUARD),
            ('no_value', 100.0 * d['no_value'], C_NONE),
        ]
        left = 0.0
        for skey, val, col in segs:
            ax.barh(y, val, left=left, height=2.5, color=col, edgecolor='white', linewidth=0.4, zorder=2)
            if val >= 14.0:
                ax.text(left + val / 2.0, y, f'{val:.0f}', ha='center', va='center', fontsize=FS_NUM,
                        color='white' if skey in ('right', 'copy') else INK, zorder=3)
            left += val
        n_v = d['versions']
        dec_ok = 100.0 * d['decision_correct']
        copy_n = int(round(d['copy'] * d['pairs']))
        ax.text(col_x['n'], y, f'{n_v}', transform=tr, fontsize=FS_NUM, color=INK, ha='right', va='center')
        ax.text(col_x['dec'], y, f'{dec_ok:.0f}%', transform=tr, fontsize=FS_NUM, color=INK, ha='right', va='center')
        if f in pf_l:
            ld = pf_l[f]
            l_str, l_col = f"{100 * ld['right']:.0f}% ({ld['versions']})", INK
        else:
            l_str, l_col = '—', MUTED
        ax.text(col_x['lib'], y, l_str, transform=tr, fontsize=FS_NUM, color=l_col, ha='right', va='center')
        # defect copies in the key's 'Copies defective' colour
        ax.text(col_x['copy'], y, f'{copy_n}/{d["pairs"]}' if copy_n > 0 else '0', transform=tr, fontsize=FS_NUM,
                color=C_WRONG if copy_n > 0 else INK, ha='right', va='center')
        records.append(['c', f, 'written_family_profile', n_v, d['pairs'], 100 * d['right'], 100 * d['copy'], 100 * d['decision_correct']])
        yt_c.append(y)
        yl_c.append(ALL_NAMES[f])
        y += RC

    # head row: group heading, key and column heads
    for k, h in (('n', 'n'), ('dec', 'Dec. ok'), ('lib', 'Alt. lib (n)'), ('copy', 'Copies')):
        ax.text(col_x[k], RC / 2.0, h, transform=tr, fontsize=FS_NOTE, color=MUTED, ha='right', va='center')
    ax.text((0.5 - XC) / WC, RC / 2.0, 'Main (12)', transform=tr, fontsize=FS_TICK, color=INK, ha='left', va='center')
    ax.legend(handles=[
        Patch(facecolor=C_RIGHT, label='Agrees w/ corrected'),
        Patch(facecolor=C_WRONG, label='Copies defective'),
        Patch(facecolor=C_GUARD, label='Other numeric'),
        Patch(facecolor=C_NONE, label='No value'),
    ], loc='center left', bbox_to_anchor=((14.5 - XC) / WC, RC / 2.0), bbox_transform=tr, ncol=4, frameon=False,
        fontsize=FS_KEY, handlelength=0.9, handletextpad=0.25, columnspacing=0.65, borderpad=0, borderaxespad=0)

    ax.set_yticks(yt_c)
    ax.set_yticklabels(yl_c, fontsize=FS_TICK)
    ax.tick_params(axis='y', length=0, pad=2.0)
    ax.set_ylim(HC, 0.0)
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xlabel('Written-version numerical classification (%)', fontsize=FS_AXIS, labelpad=1.2)
    ax.spines['left'].set_visible(False)

    # ========================================================================= PANEL D & E
    Yd = Yc + GAP_T + HC + GAP_X
    HD = 26.0
    phead(fig, 0.5, Yd, 'd', 'Cross-writer coincident failure excess',
          f'Exact p = {coinc["p_signflip_exact"]:.4f}', right_mm=88.0)
    ax_d1 = axmm(fig, 12.5, Yd + GAP_T, 75.5, HD)
    cf_fams = sorted(coinc['per_family'].keys(), key=lambda f: -coinc['per_family'][f]['excess'])
    xs_cf = list(range(len(cf_fams)))
    ex_vals = [100.0 * coinc['per_family'][f]['excess'] for f in cf_fams]
    ax_d1.bar(xs_cf, ex_vals, width=0.70, color='#94a3b8', edgecolor='none', zorder=2)
    ax_d1.axhline(0, color=INK, linewidth=0.7, zorder=3)
    ax_d1.axhline(100.0 * coinc['mean'], color=INK, linewidth=0.9, linestyle=(0, (3, 2)), zorder=4)
    ax_d1.text(len(cf_fams) - 0.5, 100.0 * coinc['mean'] + 0.65, f'Mean +{100 * coinc["mean"]:.2f} pp (95 % CI 0.43–4.15)',
               ha='right', va='bottom', fontsize=FS_NOTE, color=INK)
    ax_d1.set_xticks(xs_cf)
    ax_d1.set_xticklabels(cf_fams, fontsize=FS_TICK, rotation=90, ha='center', va='top')
    ax_d1.tick_params(axis='x', length=0, pad=2.0)
    ax_d1.set_xlim(-0.7, len(cf_fams) - 0.3)
    ax_d1.set_ylim(-2.0, 17.5)
    ax_d1.set_ylabel('Excess joint fail (pp)', fontsize=FS_AXIS, labelpad=1.5)
    ax_d1.set_xlabel('Defect family', fontsize=FS_AXIS, labelpad=1.0)
    ax_d1.grid(axis='y', color=GRID, linewidth=0.45, zorder=0)
    for f, v in zip(cf_fams, ex_vals):
        records.append(['d', f, 'coincident_failure_excess_pp', coinc['per_family'][f]['writers'],
                        coinc['per_family'][f]['pairs'], v, '', ''])

    phead(fig, 91.0, Yd, 'e', 'Fix timing vs writer release')
    ax_d2 = axmm(fig, 103.5, Yd + GAP_T, 45.5, HD)
    t_groups = [
        ('before', 'Fix before (14f)'),
        ('after', 'Fix after (7f)'),
    ]
    for i, (tkey, tlab) in enumerate(t_groups):
        td = timing[tkey]['pooled']
        cp, cl, ch = 100.0 * td['copy']['mean'], 100.0 * td['copy']['ci95'][0], 100.0 * td['copy']['ci95'][1]
        rp, rl, rh = 100.0 * td['right']['mean'], 100.0 * td['right']['ci95'][0], 100.0 * td['right']['ci95'][1]
        # values above the points, in the point colours that the key explains
        errpt(ax_d2, i - 0.14, cp, cl, ch, color=C_WRONG, filled=True, marker='o', size=4.4, lw=0.95)
        ax_d2.text(i - 0.14, ch + 3.0, f'{cp:.1f}%', ha='center', va='bottom', fontsize=FS_NOTE, color=C_WRONG)
        errpt(ax_d2, i + 0.14, rp, rl, rh, color=C_RIGHT, filled=False, marker='s', size=4.4, lw=0.95)
        ax_d2.text(i + 0.14, rh + 3.0, f'{rp:.0f}%', ha='center', va='bottom', fontsize=FS_NOTE, color=C_RIGHT)
        records.append(['e', tkey, 'copy_percent', timing[tkey]['families'], timing[tkey]['pairs'], cp, cl, ch])
        records.append(['e', tkey, 'right_percent', timing[tkey]['families'], timing[tkey]['pairs'], rp, rl, rh])
    ax_d2.set_xticks([0, 1])
    ax_d2.set_xticklabels([t[1] for t in t_groups], fontsize=FS_TICK)
    ax_d2.set_xlim(-0.5, 1.5)
    ax_d2.set_ylim(-4, 126)              # headroom above 100 % holds the key
    ax_d2.set_yticks([0, 25, 50, 75, 100])
    ax_d2.spines['left'].set_bounds(-4, 105)
    ax_d2.set_ylabel('Share (%)', fontsize=FS_AXIS, labelpad=1.5)
    ax_d2.grid(axis='y', color=GRID, linewidth=0.45, zorder=0)
    ax_d2.legend(handles=[
        Line2D([], [], marker='o', color=C_WRONG, mfc=C_WRONG, ls='none', ms=4.0, label='Copies defect'),
        Line2D([], [], marker='s', color=C_RIGHT, mfc='white', ls='none', ms=4.0, label='Agrees w/ fix'),
    ], loc='upper left', bbox_to_anchor=(0.035, 1.0), frameon=True, facecolor='white', edgecolor='none', framealpha=1.0,
        fontsize=FS_KEY, handlelength=0.8, handletextpad=0.35, labelspacing=0.25, borderpad=0.25, borderaxespad=0)

    with (V3 / 'results/figure-source-second-versions.csv').open('w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(['panel', 'group', 'metric', 'n_unit', 'n_pairs', 'value_percent', 'ci95_low', 'ci95_high'])
        w.writerows(records)

    save(fig, 'fig-second-versions')
    print('wrote polished fig-second-versions (SVG, PDF, PNG) and figure-source-second-versions.csv')


if __name__ == '__main__':
    main()
