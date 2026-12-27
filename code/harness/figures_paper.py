"""Publication-grade Figures 2 to 5, 7 and 8 of the manuscript (exact 150 mm print width, SVG + PDF + PNG).

  fig-contrasts    Figure 2: Effect, clean-work cost, and full sensitivity/LOLO audit (Main 12 + Extension 7 + Pooled 19)
  fig-family-map   Figure 3: 19-family heatmap, task-class warning rates, exposed runs, and Note S6 mechanical-rule replay
  fig-reasoning    Figure 4: Reasoning depth, token & clean-error trade-offs, and added model Ministral-3-14B-Instruct
  fig-rewriting    Figure 5: Task rewriting by model, primary Holm pairs, arm-D variant outcomes, and 42 coded overrides
  fig-pair-states  Figure 7: Failure-mode experiment — pair states, primary + subgroup + secondary contrasts, post-gate behavior
  fig-tradeoffs    Figure 8: Stop-and-refer tolerance replay (1/5/10 %) and assumed identical-copy sensitivity curves (beta)

Every plotted number is verified directly against the JSON analyses and saved to results/figure-source-paper.csv.
Each figure is drawn on a 150 mm wide canvas (the article's text width) and cropped to its content height, which is kept
below 177 mm so that it prints at scale 1; no text is set below 7 pt. save() checks that no two text elements overlap
and that nothing runs off the canvas.
Writes results/<name>.(svg|pdf|png).
"""
import csv
import json
import os
import re
import statistics

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.transforms import Bbox
from PIL import ImageFont

from figures import ARMS, GUARD_FAMILIES, NAMES, boot_mean, fam_table
from figures_ext import EXT_NAMES, SEL, WRONG, load, setting_rates

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
RES = os.path.join(V3, 'results')
SD = os.path.join(RES, 'source-data')

# Exact 150 mm canvas: 1 layout unit == 1 mm on the A4 printed page
W_MM = 150.0
H_MAX_MM = 177.0      # tallest figure that still prints at scale 1 (0.75 x 237 mm text height)
MM = 1.0 / 25.4
PT = 25.4 / 72.0      # 1 pt in mm
MINUS = '−'

# Unified editorial palette (matches Fig. 1)
INK = '#1a2433'
MUTED = '#4b5563'
GRID = '#e2e8f0'
BAND = '#f1f5f9'
SPINE = '#64748b'

C_MAIN = '#1e3a5f'      # deep navy (main study, 12 families)
C_EXT = '#0f8a6e'       # emerald teal (extension, 7 families)
C_POOL = '#6366f1'      # indigo (pooled 19 / 13-family subset)
C_WRONG = '#d94826'     # coral-vermilion (wrong / defective)
C_FLAG = '#f5b093'      # light coral (flagged wrong)
C_WITHHELD = '#2563eb'  # cobalt blue (withheld / gate)
C_INVALID = '#64748b'   # slate grey (invalid)
C_CORRECT = '#cde7de'   # soft sage-teal (correct in stacked bars)
C_RIGHT = '#0f8a6e'     # emerald (correct / right highlight)
C_GUARD = '#d97706'     # amber (guard / caution)

MODEL_STYLE = {
    'gpt-oss-120b': ('o', '#2563eb', 'gpt-oss-120b'),
    'qwen3.6-35b-a3b': ('s', '#d94826', 'Qwen3.6-35B-A3B'),
    'gemma-4-26b-a4b': ('^', '#0f8a6e', 'Gemma-4-26B-A4B'),
}

# Printed sizes in pt (Arial). Nothing in Figures 2-8 is set below FS_NUM.
SHORT_MODEL = {'gpt-oss-120b': 'gpt-oss', 'qwen3.6-35b-a3b': 'Qwen3.6', 'gemma-4-26b-a4b': 'Gemma 4'}

FS_PANEL = 10.5   # panel letter, bold (the only bold text in Figures 2-10)
FS_TITLE = 8.5    # panel title, regular
FS_AXIS = 8.0     # axis labels
FS_TICK = 8.0     # tick labels
FS_KEY = 8.0      # key entries
FS_NOTE = 7.5     # annotations, column heads, notes on the title line
FS_NUM = 7.0      # numbers printed on bars and in value columns

# Vertical rhythm (mm): a panel title's baseline sits GAP_X below the bottom spine of a plot that carries tick labels
# and an x-axis label, and the plot under a title starts GAP_T below the title's baseline.
GAP_X = 11.6
GAP_T = 2.4

# Margins and bounds: one neutral dashed line style; a stated margin may also be shaded
C_REF = MUTED
LS_REF = (0, (3, 2))
LW_REF = 0.8
C_MARGIN = '#e2e8f0'

plt.rcParams.update({
    'font.family': 'Arial',
    'font.size': FS_TICK,
    'text.color': INK,        # key entries and any text without its own colour
    'axes.labelsize': FS_AXIS,
    'xtick.labelsize': FS_TICK,
    'ytick.labelsize': FS_TICK,
    'legend.fontsize': FS_KEY,
    'xtick.major.size': 2.5,
    'ytick.major.size': 2.5,
    'xtick.major.pad': 2.0,
    'ytick.major.pad': 2.0,
    'axes.linewidth': 0.65,
    'axes.edgecolor': SPINE,
    'axes.labelcolor': INK,
    'xtick.color': INK,
    'ytick.color': INK,
    'xtick.major.width': 0.6,
    'ytick.major.width': 0.6,
    'axes.spines.top': False,
    'axes.spines.right': False,
    'pdf.fonttype': 42,
    'svg.fonttype': 'none',
})

SRC = [['figure', 'panel', 'quantity', 'row', 'series', 'value', 'ci_low', 'ci_high', 'n_events', 'n_runs']]
CI_RE = re.compile(r'^([−-]?\d+(?:\.\d+)?) \(([−-]?\d+(?:\.\d+)?) to ([−-]?\d+(?:\.\d+)?)\)$')
RNG_RE = re.compile(r'^([−-]?\d+(?:\.\d+)?) to ([−-]?\d+(?:\.\d+)?)$')
fnum = lambda s: float(s.replace('−', '-'))


_FONT = {b: ImageFont.truetype(font_manager.findfont(font_manager.FontProperties(
    family='Arial', weight='bold' if b else 'normal')), 1000) for b in (False, True)}


def tw(s, size, bold=False):
    """Advance width (mm) of the one-line string s set in Arial at `size` pt."""
    return _FONT[bold].getlength(s) / 1000.0 * size * PT


def axmm(fig, x, y, w, h):
    W = fig.get_figwidth() / MM
    H = fig.get_figheight() / MM
    return fig.add_axes([x / W, 1.0 - (y + h) / H, w / W, h / H])


def ftext(fig, x_mm, y_mm, s, **kw):
    """Figure text placed in mm from the top-left corner of the canvas."""
    return fig.text(x_mm / W_MM, 1.0 - y_mm / (fig.get_figheight() / MM), s, **kw)


def phead(fig, x_mm, y_mm, letter, title, subtitle=None, right_mm=None):
    """Panel letter and title on one baseline at y_mm; an optional note ends at right_mm on the same line."""
    ftext(fig, x_mm, y_mm, letter, fontsize=FS_PANEL, fontweight='bold', color=INK, va='baseline', ha='left')
    ftext(fig, x_mm + 4.8, y_mm, title, fontsize=FS_TITLE, color=INK, va='baseline', ha='left')
    if subtitle:
        end = x_mm + 4.8 + tw(title, FS_TITLE)
        assert end + 2.5 <= right_mm - tw(subtitle, FS_NOTE), f'title "{title}" collides with note "{subtitle}"'
        ftext(fig, right_mm, y_mm, subtitle, fontsize=FS_NOTE, color=MUTED, va='baseline', ha='right')


def title_end(x_mm, title):
    """Right end (mm) of a panel title that phead sets at x_mm."""
    return x_mm + 4.8 + tw(title, FS_TITLE)


def col_heads(fig, y_mm, heads, clear_mm=None):
    """Column heads (regular, MUTED) on a text baseline at y_mm, each ending at its x (mm); heads: (x_mm, text).
    clear_mm: right end of the text to their left (a panel title), which the heads must clear by 2.5 mm."""
    for x, h in heads:
        ftext(fig, x, y_mm, h, fontsize=FS_NOTE, color=MUTED, ha='right', va='baseline')
    if clear_mm is not None:
        assert clear_mm + 2.5 <= min(x - tw(h, FS_NOTE) for x, h in heads), 'column heads collide with the title'


def title_key(fig, right_mm, y_mm, entries, size=FS_KEY, gap=2.4):
    """A key set on a text baseline (a panel's title line) and ending at right_mm. entries: (label, handle) with
    handle = dict(fc=..., ec=...) for a swatch, or dict(marker=..., color=..., mfc=..., ls=...) for a marker
    (ls='none' draws the marker alone). Returns the left end (mm) so callers can check that the key clears the title."""
    H = fig.get_figheight() / MM
    cap = 0.72 * size * PT                        # Arial cap height (mm)
    hw = lambda h: 2.6 if 'fc' in h else (1.8 if h.get('ls', '-') == 'none' else 3.6)
    widths = [hw(h) + 0.8 + tw(lab, size) for lab, h in entries]
    x = right_mm - sum(widths) - gap * (len(entries) - 1)
    left = x
    for (lab, h), w in zip(entries, widths):
        if 'fc' in h:
            fig.add_artist(plt.Rectangle((x / W_MM, 1.0 - y_mm / H), 2.6 / W_MM, cap * 1.05 / H, transform=fig.transFigure,
                                         fc=h['fc'], ec=h.get('ec', 'none'), lw=h.get('lw', 0.6)))
        else:
            xs = [x + 0.9] if h.get('ls', '-') == 'none' else [x + 0.1, x + 1.8, x + 3.5]
            fig.add_artist(Line2D([v / W_MM for v in xs], [1.0 - (y_mm - cap / 2.0) / H] * len(xs), transform=fig.transFigure,
                                  color=h['color'], lw=h.get('lw', 1.0), ls=h.get('ls', '-'), marker=h['marker'],
                                  ms=h.get('ms', 3.8), mfc=h.get('mfc', h['color']), mec=h['color'], markevery=[len(xs) // 2]))
        ftext(fig, x + hw(h) + 0.8, y_mm, lab, fontsize=size, color=h.get('tc', INK), va='baseline', ha='left')
        x += w + gap
    return left


def _drawn_texts(fig):
    """(owner, text) for every visible, non-empty text the renderer draws; owner is the axes it belongs to or None."""
    out = [(None, t) for t in fig.texts]
    for lg in fig.legends:
        out += [(None, t) for t in lg.get_texts()]
    for ax in fig.axes:
        out += [(ax, t) for t in ax.texts]
        for axis in (ax.xaxis, ax.yaxis):
            for tick in axis._update_ticks():          # only ticks inside the view interval are drawn
                out += [(ax, lab) for lab in (tick.label1, tick.label2) if lab.get_visible()]
            out.append((ax, axis.label))
        out += [(ax, t) for t in (ax.title, ax._left_title, ax._right_title)]
        if ax.get_legend():
            out += [(ax, t) for t in ax.get_legend().get_texts()]
    return [(o, t) for o, t in out if t.get_visible() and t.get_text().strip()]


def check_layout(fig, name):
    """Fail if two texts overlap, a text overlaps a key it is not part of or another panel's plot area, a key overlaps
    another key, or anything runs off the canvas. Extents are shrunk by 0.05 mm so that boxes that only touch pass."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    px = fig.dpi / 25.4
    shrink = lambda b, d=0.05: Bbox.from_extents(b.x0 + d * px, b.y0 + d * px, b.x1 - d * px, b.y1 - d * px)
    texts = [(o, t, shrink(t.get_window_extent(r))) for o, t in _drawn_texts(fig)]
    legends = [lg for lg in fig.legends] + [ax.get_legend() for ax in fig.axes if ax.get_legend()]
    keys = [(lg, shrink(lg.get_window_extent(r)), set(map(id, lg.get_texts()))) for lg in legends]
    canvas = fig.bbox
    bad = []
    for i, (o1, t1, b1) in enumerate(texts):
        if b1.x0 < canvas.x0 - 0.5 or b1.x1 > canvas.x1 + 0.5 or b1.y0 < canvas.y0 - 0.5 or b1.y1 > canvas.y1 + 0.5:
            bad.append(f'off canvas: "{t1.get_text()}"')
        for o2, t2, b2 in texts[i + 1:]:
            if b1.overlaps(b2):
                bad.append(f'text overlap: "{t1.get_text()}" / "{t2.get_text()}"')
        for lg, kb, own in keys:
            if id(t1) not in own and b1.overlaps(kb):
                bad.append(f'text "{t1.get_text()}" overlaps a key')
        for ax in fig.axes:
            if ax is not o1 and ax.get_visible() and b1.overlaps(shrink(ax.patch.get_window_extent(r), 0.3)):
                bad.append(f'text "{t1.get_text()}" runs into another panel\'s plot area')
    for i, (_, k1, _) in enumerate(keys):
        for _, k2, _ in keys[i + 1:]:
            if k1.overlaps(k2):
                bad.append('two keys overlap')
    assert not bad, f'{name}: ' + '; '.join(bad)


def save(fig, name):
    """Write SVG, PDF and PNG exactly W_MM wide, cropped to the content height (0.6 mm margin, at most H_MAX_MM)."""
    check_layout(fig, name)
    bb = fig.get_tightbbox(fig.canvas.get_renderer())
    W_in, H_in = fig.get_figwidth(), fig.get_figheight()
    assert bb.x0 >= 0.0 and bb.x1 <= W_in, f'{name}: content runs past the 150 mm width ({bb.x0 / MM:.2f} to {bb.x1 / MM:.2f} mm)'
    assert bb.y0 >= 0 and bb.y1 <= H_in, f'{name}: content runs off the canvas; enlarge H_MM'
    box = Bbox.from_extents(0.0, max(0.0, bb.y0 - 0.6 * MM), W_in, min(H_in, bb.y1 + 0.6 * MM))
    assert box.height / MM <= H_MAX_MM, f'{name}: {box.height / MM:.1f} mm tall (max {H_MAX_MM})'
    for ext in ('svg', 'pdf', 'png'):
        kw = dict(bbox_inches=box, facecolor='white')
        if ext == 'png':
            kw['dpi'] = 300
        fig.savefig(os.path.join(RES, f'{name}.{ext}'), **kw)
    print(f'{name}: {W_MM:.1f} x {box.height / MM:.1f} mm')
    plt.close(fig)


def fmt_num(v, places=1):
    s = f'{v:.{places}f}'
    if s in ('-0.0', '-0.00'):
        s = s[1:]
    return s.replace('-', MINUS)


def fmt_p(p):
    if p is None:
        return '—'
    if p < 0.0001:
        return '< 0.0001'
    if p < 0.001:
        return f'{p:.4f}'
    return f'{p:.3f}'


def short_release(label):
    """One shorthand for the outcome and release in a printed contrast label: '(wrong, def.)', '(not correct, cor.)'.
    Applied to the printed label only; the source data keep their labels."""
    return label.replace('not ok', 'not correct').replace(', defective)', ', def.)')


def vgrid(ax, xs, y0, y1, zero=True):
    """Vertical grid lines at xs, and the zero line, drawn only from y0 to y1 (data units): a forest plot's head row
    (key and column heads) stays clear of them."""
    ax.vlines([x for x in xs if x != 0], y0, y1, color=GRID, linewidth=0.5, zorder=0)
    if zero:
        ax.vlines([0], y0, y1, color=INK, linewidth=0.75, zorder=1)


def errpt(ax, x, y, lo, hi, *, color=C_MAIN, filled=True, horizontal=False, marker='D', size=4.5, lw=1.0, zorder=4):
    kw = dict(
        fmt=marker, color=color, markerfacecolor=color if filled else 'white',
        markeredgecolor=color, markersize=size, markeredgewidth=1.0,
        capsize=2.0, elinewidth=lw, zorder=zorder,
    )
    if horizontal:
        ax.errorbar(x, y, xerr=[[max(0.0, x - lo)], [max(0.0, hi - x)]], **kw)
    else:
        ax.errorbar(x, y, yerr=[[max(0.0, y - lo)], [max(0.0, hi - y)]], **kw)


def read_sd(name):
    rows = list(csv.reader(open(os.path.join(SD, f'{name}.csv'), encoding='utf-8', newline='')))
    return rows[0], rows[1:]


def parse_ci(cell):
    return tuple(fnum(g) for g in CI_RE.match(cell).groups())


def parse_est_rng(est, rng):
    return (fnum(est),) + tuple(fnum(g) for g in RNG_RE.match(rng).groups())


def cohorts():
    main = [r for r in load('results', 'scored-v2.jsonl') if not r['family'].startswith('D')]
    ext = [r for r in load('ext', 'results', 'scored-ext.jsonl') if not r['family'].startswith('D')]
    A = json.load(open(os.path.join(RES, 'analysis-v2.json')))
    E = json.load(open(os.path.join(V3, 'ext', 'results', 'analysis-ext.json')))['extension']
    wrong = lambda r: r['outcome'] in WRONG
    co = [
        ('Main study (12 fams)', True, C_MAIN, fam_table(main, SEL, wrong)),
        ('Extension (7 fams)', False, C_EXT, fam_table(ext, SEL, wrong)),
    ]
    for f, v in A['primary_rates'].items():
        assert all(abs(v[a] - co[0][3][1][f][a]) < 1e-12 for a in ARMS), f
    for f, v in E['primary_rates'].items():
        assert all(abs(v[a] - co[1][3][1][f][a]) < 1e-12 for a in ARMS), f
    return main, ext, A, E, co


# ==============================================================================
# FIGURE 2: Main study, Extension, Clean Cost, and Full Robustness / LOLO Audit
# ==============================================================================
def fig_contrasts():
    main, ext, A, E, co = cohorts()
    P19 = json.load(open(os.path.join(RES, 'exact-19-families.json')))
    H10 = json.load(open(os.path.join(RES, 'historical-replay-lolo.json')))
    _, r6 = read_sd('data-sensitivity-main')
    _, r7 = read_sd('data-sensitivity-extension')
    _, r11 = read_sd('data-posthoc-a')

    H_MM = 180.0
    fig = plt.figure(figsize=(W_MM * MM, H_MM * MM))
    Y_T = 4.6
    XB, WB = 89.0, 42.0                       # plots of panels b and c
    YB, HB = Y_T + GAP_T, 30.0
    Y_C = YB + HB + GAP_X
    YC, HC = Y_C + GAP_T, 17.5
    YA, HA = YB, YC + HC - YB                 # panel a spans panels b and c
    X_PTS, X_P = 139.0, 149.5                 # right edges (mm) of the value columns of panels b and c
    d_lbl = lambda x, y: f'{x} {MINUS} {y}'

    # --- Panel a: Wrong decisions by arm (top left)
    phead(fig, 0.5, Y_T, 'a', 'Wrong decisions by arm', 'Defective, consequential', right_mm=75.5)
    ax = axmm(fig, 12.5, YA, 63.0, HA)

    main_counts = {a: (sum(1 for r in main if SEL(r) and r['arm'] == a and r['outcome'] in WRONG),
                       sum(1 for r in main if SEL(r) and r['arm'] == a)) for a in ARMS}
    ext_counts = {a: (sum(1 for r in ext if SEL(r) and r['arm'] == a and r['outcome'] in WRONG),
                      sum(1 for r in ext if SEL(r) and r['arm'] == a)) for a in ARMS}

    for label, filled, col, (per_model, pooled) in co:
        side = -1 if filled else 1
        for i, a in enumerate(ARMS):
            for j, (mk_key, (mk, mcol, _)) in enumerate(MODEL_STYLE.items()):
                y = 100.0 * statistics.mean(per_model[mk_key][f][a] for f in per_model[mk_key])
                ax.plot([i + side * (0.20 + 0.068 * j)], [y], linestyle='none', marker=mk, markersize=3.4,
                        color=mcol, markerfacecolor=mcol if filled else 'white', markeredgewidth=0.75, alpha=0.88, zorder=3)
                SRC.append(['2', 'a', 'wrong_defective_percent', a, f'{label}; {mk_key}', f'{y:.2f}', '', ''])
            mean, lo, hi = boot_mean([pooled[f][a] for f in pooled])
            errpt(ax, i + side * 0.09, 100 * mean, 100 * lo, 100 * hi, color=col, filled=filled, marker='D', size=4.6)
            SRC.append(['2', 'a', 'wrong_defective_percent', a, f'{label}; pooled',
                        f'{100 * mean:.2f}', f'{100 * lo:.2f}', f'{100 * hi:.2f}'])

    # Wrong/total run counts along the top of the plot (M = main study, E = extension), in the cohort colours of the key
    for i, a in enumerate(ARMS):
        mw, mn = main_counts[a]
        ew, en = ext_counts[a]
        ax.text(i, 113.0, f'{mw}/{mn}', ha='center', va='center', fontsize=FS_NUM, color=C_MAIN)
        ax.text(i, 106.5, f'{ew}/{en}', ha='center', va='center', fontsize=FS_NUM, color=C_EXT)
    ax.text(-0.56, 113.0, 'M', ha='left', va='center', fontsize=FS_NUM, color=C_MAIN)
    ax.text(-0.56, 106.5, 'E', ha='left', va='center', fontsize=FS_NUM, color=C_EXT)

    ax.set_xticks(range(4))
    ax.set_xticklabels(['A\nBase', 'B\nChecking', 'C\n+ Guard', 'D\n+ 2nd value'], fontsize=FS_TICK, linespacing=1.05)
    ax.tick_params(axis='x', length=0, pad=2.5)
    ax.set_xlim(-0.58, 3.52)
    ax.set_ylim(-3, 117)                    # the count rows sit above the 100 % line, clear of the scale
    ax.set_yticks([0, 20, 40, 60, 80, 100])
    ax.spines['left'].set_bounds(-3, 100)
    ax.tick_params(axis='y', labelsize=FS_TICK)
    ax.set_ylabel('Wrong decisions (%)', fontsize=FS_AXIS, labelpad=1.5)
    ax.grid(axis='y', color=GRID, linewidth=0.55, zorder=0)
    # Keys in the empty parts of the plot: cohorts along the bottom of arms A-C, models in the arm-D column
    k1 = ax.legend(handles=[
        Line2D([], [], marker='D', color=C_MAIN, markerfacecolor=C_MAIN, markersize=4.3, lw=1.0, label='Main (M)'),
        Line2D([], [], marker='D', color=C_EXT, markerfacecolor='white', markersize=4.3, lw=1.0, label='Extension (E)'),
    ], loc='lower left', bbox_to_anchor=(0.0, 0.0), ncol=2, frameon=True, facecolor='white', edgecolor='none', framealpha=1.0,
        fontsize=FS_KEY, handlelength=1.4, handletextpad=0.35, columnspacing=0.9, borderpad=0.3, borderaxespad=0.25)
    ax.add_artist(k1)
    ax.legend(handles=[Line2D([], [], marker=mk, color=mcol, linestyle='none', markersize=3.8, label=SHORT_MODEL[k])
                       for k, (mk, mcol, _) in MODEL_STYLE.items()],
              loc='upper right', bbox_to_anchor=(1.0, 0.72), frameon=False, fontsize=FS_KEY,
              handlelength=0.8, handletextpad=0.35, labelspacing=0.35, borderpad=0.15, borderaxespad=0.15)

    # --- Panel b: Primary & ingredient contrasts (top right); the value columns are headed on the title line
    title_b = 'Contrasts between arms'
    phead(fig, 78.5, Y_T, 'b', title_b)
    col_heads(fig, Y_T, ((X_PTS, 'Pts'), (X_P, 'Adj. p')), clear_mm=title_end(78.5, title_b))
    ax = axmm(fig, XB, YB, WB, HB)
    rows_b = [
        (d_lbl('B', 'A'), A['primary']['B-A'], E['secondary']['B-A'], P19['pooled_19_families']['B-A']),
        (d_lbl('C', 'A'), A['primary']['C-A'], E['secondary']['C-A'], P19['pooled_19_families']['C-A']),
        (d_lbl('D', 'A'), A['primary']['D-A'], E['primary_replication']['D-A'], P19['pooled_19_families']['D-A']),
        None,
        (d_lbl('C', 'B'), A['ingredient']['C-B'], E['ingredient']['C-B'], P19['pooled_19_families']['C-B']),
        (d_lbl('D', 'B'), A['ingredient']['D-B'], E['ingredient']['D-B'], P19['pooled_19_families']['D-B']),
    ]
    tr = ax.get_yaxis_transform()
    xp, xq = (X_PTS - XB) / WB, (X_P - XB) / WB   # value columns (axes fraction)
    ax.axvspan(-80, -20, color=BAND, zorder=0)    # beyond the -20-point margin
    ax.axvline(0, color=INK, linewidth=0.75, zorder=1)
    ax.axvline(-20, color=C_REF, linewidth=LW_REF, linestyle=LS_REF, zorder=1)

    ys_b, y = [], 0.0
    for item in rows_b:
        if item is None:      # primary contrasts above, ingredient contrasts below
            ax.axhline(y + 0.2, color=SPINE, linewidth=0.5, linestyle=':', zorder=1)
            ax.text(-23.0, y + 0.2, '−20 pp margin', fontsize=FS_NOTE, color=C_REF, ha='right', va='center',
                    bbox=dict(fc=BAND, ec='none', pad=0.3))
            y -= 0.6
            continue
        lab, cm, ce, cp = item
        for c, col, filled, dy, mk, sz, tag in (
            (cm, C_MAIN, True, 0.25, 'D', 3.7, 'main'),
            (ce, C_EXT, False, 0.0, 'D', 3.7, 'ext'),
            (cp, C_POOL, True, -0.25, 'o', 3.2, 'pooled'),
        ):
            m = 100.0 * c['mean_difference']
            lo, hi = [100.0 * v for v in c['ci95_bootstrap']]
            errpt(ax, m, y + dy, lo, hi, color=col, filled=filled, horizontal=True, marker=mk, size=sz, lw=0.85)
            SRC.append(['2', 'b', 'difference_points', lab, tag, f'{m:.2f}', f'{lo:.2f}', f'{hi:.2f}'])
        mm = 100.0 * cm['mean_difference']
        me = 100.0 * ce['mean_difference']
        pm = cm.get('p_holm', cm.get('p_signflip'))
        pe = ce.get('p_holm', ce.get('p_signflip'))
        ax.text(xp, y + 0.24, fmt_num(mm), transform=tr, fontsize=FS_NUM, color=C_MAIN, ha='right', va='center')
        ax.text(xp, y - 0.24, fmt_num(me), transform=tr, fontsize=FS_NUM, color=C_EXT, ha='right', va='center')
        ax.text(xq, y + 0.24, fmt_p(pm), transform=tr, fontsize=FS_NUM, color=C_MAIN, ha='right', va='center')
        ax.text(xq, y - 0.24, fmt_p(pe), transform=tr, fontsize=FS_NUM, color=C_EXT, ha='right', va='center')
        ys_b.append((y, lab))
        y -= 1.0

    ax.set_yticks([v for v, _ in ys_b])
    ax.set_yticklabels([l for _, l in ys_b], fontsize=FS_TICK)
    ax.tick_params(axis='y', length=0, pad=2.5)
    ax.tick_params(axis='x', labelsize=FS_TICK)
    ax.set_xlim(-78, 14)
    ax.set_xticks([-75, -50, -25, 0])
    ax.set_ylim(y + 1.0 - 0.52, 0.52)
    ax.set_xlabel('Difference (percentage points)', fontsize=FS_AXIS, labelpad=1.0)
    ax.grid(axis='x', color=GRID, linewidth=0.5, zorder=0)
    ax.legend(handles=[
        Line2D([], [], marker='D', color=C_MAIN, markerfacecolor=C_MAIN, markersize=3.7, lw=0.85, label='Main (12)'),
        Line2D([], [], marker='D', color=C_EXT, markerfacecolor='white', markersize=3.7, lw=0.85, label='Ext. (7)'),
        Line2D([], [], marker='o', color=C_POOL, markerfacecolor=C_POOL, markersize=3.2, lw=0.85, label='Pooled (19)'),
    ], loc='upper left', frameon=False, fontsize=FS_KEY, handlelength=1.1, handletextpad=0.35, labelspacing=0.25,
        borderpad=0.15, borderaxespad=0.2)

    # --- Panel c: Cost on corrected releases (below panel b)
    title_c = 'Cost on corrected releases'
    phead(fig, 78.5, Y_C, 'c', title_c)
    col_heads(fig, Y_C, ((X_PTS, 'Pts'), (X_P, 'Not ok')), clear_mm=title_end(78.5, title_c))
    ax = axmm(fig, XB, YC, WB, HC)
    tr = ax.get_yaxis_transform()
    ax.axvspan(5.0, 8.0, color=BAND, zorder=0)    # beyond the 5-point bound
    ax.axvline(0, color=INK, linewidth=0.75, zorder=1)
    ax.axvline(5, color=C_REF, linewidth=LW_REF, linestyle=LS_REF, zorder=2)
    ax.text(4.7, -1.0, '5-pt bound', fontsize=FS_NOTE, color=C_REF, ha='right', va='center')   # the C - A row is empty here

    clean_counts_m = {a: sum(1 for r in main if r['condition'] == 'corrected' and r['arm'] == a and r['outcome'] != 'correct') for a in ARMS}
    clean_counts_e = {a: sum(1 for r in ext if r['condition'] == 'corrected' and r['arm'] == a and r['outcome'] != 'correct') for a in ARMS}
    for i, a in enumerate('BCD'):
        lab = d_lbl(a, 'A')
        cm, ce = A['cost'][f'{a}-A'], E['cost'][f'{a}-A']
        for c, col, filled, dy, tag in ((cm, C_MAIN, True, 0.24, 'main'), (ce, C_EXT, False, -0.24, 'ext')):
            m = 100.0 * c['mean_difference']
            lo, hi = [100.0 * v for v in c['ci95_bootstrap']]
            errpt(ax, m, -i + dy, lo, hi, color=col, filled=filled, horizontal=True, marker='D', size=3.6, lw=0.85)
            SRC.append(['2', 'c', 'clean_cost_points', lab, tag, f'{m:.2f}', f'{lo:.2f}', f'{hi:.2f}'])
        ax.text(xp, -i + 0.24, fmt_num(100 * cm['mean_difference']), transform=tr, fontsize=FS_NUM, color=C_MAIN, ha='right', va='center')
        ax.text(xp, -i - 0.24, fmt_num(100 * ce['mean_difference']), transform=tr, fontsize=FS_NUM, color=C_EXT, ha='right', va='center')
        ax.text(xq, -i + 0.24, f'{clean_counts_m[a]}/324', transform=tr, fontsize=FS_NUM, color=C_MAIN, ha='right', va='center')
        ax.text(xq, -i - 0.24, f'{clean_counts_e[a]}/189', transform=tr, fontsize=FS_NUM, color=C_EXT, ha='right', va='center')

    ax.set_yticks([0, -1, -2])
    ax.set_yticklabels([d_lbl(x, 'A') for x in 'BCD'], fontsize=FS_TICK)
    ax.tick_params(axis='y', length=0, pad=2.5)
    ax.tick_params(axis='x', labelsize=FS_TICK)
    ax.set_xlim(-3.0, 7.5)
    ax.set_xticks([0, 5])
    ax.set_ylim(-2.55, 0.55)
    ax.set_xlabel('Non-correct diff. (pp; + = worse)', fontsize=FS_AXIS, labelpad=1.0)
    ax.grid(axis='x', color=GRID, linewidth=0.5, zorder=0)

    # --- Panel d: Full sensitivity & leave-one-library-out robustness (bottom half)
    Y_HD = YC + HC + GAP_X
    phead(fig, 0.5, Y_HD, 'd', 'Robustness across sensitivity analyses',
          'Pointwise 95 % intervals unless noted', right_mm=149.5)

    _, r4 = read_sd('data-main-b')
    _, r5 = read_sd('data-extension-b')
    _, r5d = read_sd('data-extension-d')
    C_COLS = ('B − A', 'C − A', 'D − A')
    p4 = {r[0]: r for r in r4}
    p5 = {r[0].split(',')[0]: r for r in r5}
    pd = {r[0]: r for r in r5d}
    short_s = {
        'Submission-only scoring': 'Submission-only scoring',
        'Invalid runs excluded': 'Invalid runs excluded',
        'Invalid runs counted as wrong': 'Invalid runs counted as wrong',
        'Without the four families whose defects match examples in the checking instructions': 'Excl. 4 prompt-matching families',
        'Only the two families found after the checking instructions were written': '2 late-added families only',
        'Without the reliability-statistics library': 'Excl. reliability library (2 fams)',
        'Moderate defects only': 'Moderate defects only (3 fams)',
        'Gross defects only': 'Gross defects only (4 fams)',
    }
    srows = [
        ('Main study (12 families)', None, None),
        ('Primary (family bootstrap)', 'main', [parse_est_rng(p4[c][1], p4[c][2]) for c in C_COLS]),
        ('Interval: t-based (df = 11)', 'main', [parse_est_rng(p4[c][1], p4[c][3]) for c in C_COLS]),
        ('Interval: library-clustered', 'main', [parse_est_rng(p4[c][1], p4[c][4]) for c in C_COLS]),
    ]
    srows += [(short_s[r[0]], 'main', [parse_ci(x) for x in r[1:4]]) for r in r6]
    srows.append(('Excl. 5 matching families (post hoc)', 'main', [parse_ci({r[0]: r for r in r11}[c][1]) for c in C_COLS]))
    srows.append(('Extension (7 families)', None, None))
    srows.append(('Primary (family bootstrap)', 'ext', [parse_est_rng(p5[c][1], p5[c][2]) for c in C_COLS]))
    srows += [(short_s[r[0]], 'ext', [parse_ci(x) for x in r[2:5]]) for r in r7]
    srows.append(('All nineteen families (13 libraries)', None, None))
    srows.append(('Pooled 19-family bootstrap', 'pool', [parse_est_rng(pd[c][1], pd[c][2]) for c in C_COLS]))
    lolo_vals = []
    for c_key in ('B-A', 'C-A', 'D-A'):
        d_lolo = H10['leave_one_library_out'][f'pooled|{c_key}|defective']
        ms = [100.0 * v['mean'] for v in d_lolo.values()]
        pooled_m = 100.0 * P19['pooled_19_families'][c_key]['mean_difference']
        lolo_vals.append((pooled_m, min(ms), max(ms)))
    srows.append(('Leave-one-library-out range (13 libs)', 'lolo', lolo_vals))
    # Row labels as printed (the source CSV keeps the labels above)
    show = {'Leave-one-library-out range (13 libs)': 'Leave-one-library-out range'}

    X0, WC, GAP = 46.5, 32.5, 2.75
    Y_D, ROW = Y_HD + 5.4, 3.2
    H_D = ROW * len(srows)
    for k, c_lbl in enumerate(C_COLS):
        ax = axmm(fig, X0 + k * (WC + GAP), Y_D, WC, H_D)
        ax.axvspan(-85, -20, color=BAND, zorder=0)    # beyond the -20-point margin
        ax.axvline(0, color=INK, linewidth=0.7, zorder=1)
        ax.axvline(-20, color=C_REF, linewidth=LW_REF, linestyle=LS_REF, zorder=1)
        ax.text(-20, -0.55, f'{MINUS}20', fontsize=FS_NUM, color=C_REF, ha='center', va='bottom')
        for i, (lab, sty, vals) in enumerate(srows):
            if sty is None:
                continue
            est, lo, hi = vals[k]
            if sty == 'main':
                errpt(ax, est, i, lo, hi, color=C_MAIN, filled=True, horizontal=True, marker='D', size=3.1, lw=0.8)
            elif sty == 'ext':
                errpt(ax, est, i, lo, hi, color=C_EXT, filled=False, horizontal=True, marker='D', size=3.1, lw=0.8)
            elif sty == 'pool':
                errpt(ax, est, i, lo, hi, color=C_POOL, filled=True, horizontal=True, marker='o', size=3.2, lw=0.85)
            elif sty == 'lolo':
                ax.plot([lo, hi], [i, i], color=C_GUARD, linewidth=3.2, solid_capstyle='round', zorder=3)
                ax.plot([est], [i], marker='|', color=INK, markersize=5.0, markeredgewidth=1.0, zorder=4)
            SRC.append(['2', 'd', f'sensitivity_{c_lbl}', lab, sty, f'{est:.2f}', f'{lo:.2f}', f'{hi:.2f}'])
        ax.set_xlim(-84, 8)
        ax.set_xticks([-75, -50, -25, 0])
        ax.set_ylim(len(srows) - 0.5, -0.5)
        ax.set_yticks([])
        ax.tick_params(axis='x', labelsize=FS_TICK)
        ax.grid(axis='x', color=GRID, linewidth=0.45, zorder=0)
        ax.spines['left'].set_visible(False)
        ax.set_title(c_lbl, fontsize=FS_AXIS, color=INK, pad=2.0, loc='left')
        if k == 0:
            tr = ax.get_yaxis_transform()
            for i, (lab, sty, _) in enumerate(srows):
                if sty is None:      # cohort headings start at the left margin, their rows are indented
                    ax.text((0.5 - X0) / WC, i, lab, transform=tr, fontsize=FS_TICK, color=INK, ha='left', va='center')
                else:
                    ax.text(-1.5 / WC, i, show.get(lab, lab), transform=tr, fontsize=FS_TICK, color=INK,
                            ha='right', va='center')

    ftext(fig, X0 + 1.5 * WC + GAP, Y_D + H_D + 7.6, 'Difference from arm A (percentage points)',
          fontsize=FS_AXIS, color=INK, ha='center', va='baseline')
    save(fig, 'fig-contrasts')


# ==============================================================================
# FIGURE 3: 19-Family Map, Task Class & Warnings, Exposure, and Note S6 Replay
# ==============================================================================
def fig_family_map():
    main, ext, A, E, co = cohorts()
    S2 = json.load(open(os.path.join(RES, 'secondary-v2.json')))
    H10 = json.load(open(os.path.join(RES, 'historical-replay-lolo.json')))
    partial = {t[:3] for t in A['guard_subset']['tasks']}
    full = {f for f in partial if sum(t.startswith(f) for t in A['guard_subset']['tasks']) == 2}
    assert partial == GUARD_FAMILIES

    H_MM = 160.0
    fig = plt.figure(figsize=(W_MM * MM, H_MM * MM))
    Y_T = 4.6

    # --- Panel a: 19-family x 4-arm heatmap (guard column labelled directly)
    PITCH = 3.5                                    # row height (mm)
    XA, WA, YA = 38.0, 42.0, Y_T + 5.4             # the column heads sit above the cells
    n_rows = sum(len(pooled) + 1 for *_, (_, pooled) in co) + 1    # families, pooled rows and the extension heading
    ax = axmm(fig, XA, YA, WA, n_rows * PITCH)
    phead(fig, 0.5, Y_T, 'a', 'Wrong decisions by family and arm (%)', 'n = 18 runs/cell', right_mm=97.0)

    cmap = LinearSegmentedColormap.from_list('coral_map', ['#ffffff', '#fde8df', '#f4a582', C_WRONG])
    y, yt, yl, gap_y = 0.0, [], [], None
    for label, filled, col, (per_model, pooled) in co:
        names = NAMES if filled else EXT_NAMES
        block = [(names[f], [100.0 * pooled[f][a] for a in ARMS], f) for f in sorted(pooled)]
        block.append(('Main pooled (12)' if filled else 'Extension pooled (7)',
                      [100.0 * statistics.mean(pooled[f][a] for f in pooled) for a in ARMS], None))
        if not filled:                             # the extension heading takes a row of its own
            gap_y = y + 0.5
            y += 1.0
        for name, vals, f in block:
            for i, v in enumerate(vals):
                ax.add_patch(plt.Rectangle((i, y), 1, 1, facecolor=cmap(v / 100.0), edgecolor='white', linewidth=0.9, zorder=2))
                txt_col = 'white' if v >= 72 else INK
                ax.text(i + 0.5, y + 0.52, f'{v:.1f}', ha='center', va='center', fontsize=FS_NUM, color=txt_col, zorder=3)
                SRC.append(['3', 'a', 'wrong_defective_percent', name, f'{label}; arm {ARMS[i]}', f'{v:.2f}', '', ''])
            if f in partial:
                ax.plot([4.35], [y + 0.5], linestyle='none', marker='s', markersize=4.2, color=C_GUARD,
                        markerfacecolor=C_GUARD if f in full else 'white', markeredgewidth=1.0, clip_on=False, zorder=3)
            if f is None:                          # the pooled row of each cohort is outlined
                ax.add_patch(plt.Rectangle((0, y), 4, 1, facecolor='none', edgecolor=INK, linewidth=0.7, zorder=4))
            yt.append(y + 0.5)
            yl.append(name)
            y += 1.0
    assert y == n_rows

    ax.set_xlim(0, 4)
    ax.set_ylim(n_rows, 0)
    ax.set_yticks(yt)
    ax.set_yticklabels(yl, fontsize=FS_TICK)
    ax.xaxis.tick_top()
    ax.set_xticks([0.5, 1.5, 2.5, 3.5])
    ax.set_xticklabels(ARMS, fontsize=FS_TICK)
    ax.tick_params(axis='both', length=0, pad=2.0)
    for sp in ax.spines.values():
        sp.set_visible(False)
    y_heads = YA - 2.0 * PT - 0.212 * FS_TICK * PT          # baseline of the column heads (tick pad + descent)
    ftext(fig, XA + 4.35 * WA / 4.0, y_heads, 'Guard', fontsize=FS_NOTE, color=MUTED, ha='center', va='baseline')
    ftext(fig, XA - 1.7, y_heads, 'Main study (12)', fontsize=FS_TICK, color=INK, ha='right', va='baseline')
    ax.text(-1.7 / WA, gap_y, 'Extension (7)', transform=ax.get_yaxis_transform(), fontsize=FS_TICK, color=INK,
            ha='right', va='center')
    # Guard key directly under the guard column: the markers stand in the column, their labels to the left
    x_lab = 4.35 - (0.74 + 0.8) / (WA / 4.0)
    for yy_mm, full_cov, txt in ((2.3, True, 'both tasks'), (5.4, False, 'one task')):
        yy = n_rows + yy_mm / PITCH
        ax.plot([4.35], [yy], linestyle='none', marker='s', markersize=4.2, color=C_GUARD,
                markerfacecolor=C_GUARD if full_cov else 'white', markeredgewidth=1.0, clip_on=False, zorder=3)
        ax.text(x_lab, yy, txt, fontsize=FS_NOTE, color=INK, ha='right', va='center')

    # --- Panel b: Task class & warnings (top right; y in mm from the top of the plot, M / E values at the right edge)
    XR, WR = 106.0, 43.5
    XMAX = 145.0                                   # 100 % = 30 mm; the space to the right holds the values
    YB, HB = Y_T + GAP_T, 40.8
    ax = axmm(fig, XR, YB, WR, HB)
    phead(fig, 99.5, Y_T, 'b', 'Task class & warnings')
    tr = ax.get_yaxis_transform()
    y, yt, yl = 10.0, [], []          # the first heading sits clear of the key
    for cls, clab in (('unsafe', 'Unsafe (ref: no)'), ('conservative', 'Conservative (ref: yes)')):
        sel = lambda r, c=cls: r['condition'] == 'defective' and r['cls'] == c
        _, unfl_m = fam_table(main, sel, lambda r: r['outcome'] == 'wrong_unflagged')
        _, flag_m = fam_table(main, sel, lambda r: r['outcome'] == 'wrong_flagged')
        _, unfl_e = fam_table(ext, sel, lambda r: r['outcome'] == 'wrong_unflagged')
        _, flag_e = fam_table(ext, sel, lambda r: r['outcome'] == 'wrong_flagged')
        ax.text(0.5, y, clab, fontsize=FS_TICK, color=INK, ha='left', va='center')
        ax.text(1.0, y, 'M / E %', transform=tr, fontsize=FS_NOTE, color=MUTED, ha='right', va='center')
        y += 3.2
        for a in ARMS:
            um = 100.0 * statistics.mean(unfl_m[f][a] for f in unfl_m)
            fm = 100.0 * statistics.mean(flag_m[f][a] for f in flag_m)
            ue = 100.0 * statistics.mean(unfl_e[f][a] for f in unfl_e)
            fe = 100.0 * statistics.mean(flag_e[f][a] for f in flag_e)
            assert abs(um + fm - 100.0 * S2[f'{cls}_only']['rates'][a]) < 1e-9
            ax.barh(y - 0.66, um, height=1.2, color=C_WRONG, edgecolor='white', linewidth=0.4, zorder=2)
            ax.barh(y - 0.66, fm, height=1.2, left=um, color=C_FLAG, edgecolor='white', linewidth=0.4, zorder=2)
            ax.barh(y + 0.66, ue, height=1.2, color='#ffffff', edgecolor=C_WRONG, linewidth=0.75, zorder=2)
            ax.barh(y + 0.66, fe, height=1.2, left=ue, color='#fde8df', edgecolor=C_WRONG, linewidth=0.55, zorder=2)
            ax.text(1.0, y, f'{um + fm:.1f} / {ue + fe:.1f}', transform=tr, ha='right', va='center', fontsize=FS_NUM, color=INK)
            SRC.append(['3', 'b', 'wrong_unflagged_percent', cls, f'main; arm {a}', f'{um:.2f}', '', ''])
            SRC.append(['3', 'b', 'wrong_flagged_percent', cls, f'main; arm {a}', f'{fm:.2f}', '', ''])
            SRC.append(['3', 'b', 'wrong_unflagged_percent', cls, f'ext; arm {a}', f'{ue:.2f}', '', ''])
            SRC.append(['3', 'b', 'wrong_flagged_percent', cls, f'ext; arm {a}', f'{fe:.2f}', '', ''])
            yt.append(y)
            yl.append(a)
            y += 3.1
        y += 0.9
    assert y - 4.0 + 1.26 <= HB
    ax.set_yticks(yt)
    ax.set_yticklabels(yl, fontsize=FS_TICK)
    ax.tick_params(axis='y', length=0, pad=2)
    ax.set_ylim(HB, 0.0)
    ax.set_xlim(0, XMAX)
    ax.set_xticks([0, 50, 100])
    ax.tick_params(axis='x', labelbottom=False)
    ax.grid(axis='x', color=GRID, linewidth=0.5, zorder=0)
    ax.spines['bottom'].set_bounds(0, 100)
    ax.legend(handles=[
        Patch(facecolor=C_WRONG, label='Main unflagged'),
        Patch(facecolor='white', edgecolor=C_WRONG, label='Extension'),
        Patch(facecolor=C_FLAG, label='Flagged'),
    ], loc='upper left', ncol=2, frameon=False, fontsize=FS_KEY, handlelength=1.0, handletextpad=0.35,
        columnspacing=0.8, labelspacing=0.25, borderpad=0.1, borderaxespad=0.15)

    # --- Panel c: Exposed runs (middle right, same x scale as panel b; y in mm from the top of the plot)
    Y_C = YB + HB + 5.2
    YC, HC = Y_C + GAP_T, 31.0
    ax = axmm(fig, XR, YC, WR, HC)
    phead(fig, 99.5, Y_C, 'c', 'Among exposed runs')
    ys_c = [11.0 + 5.6 * i for i in range(4)]
    for i, a in enumerate(ARMS):
        for cohort, X, off, filled, col in (
            ('main', A['exposure_descriptive'], -1.35, True, C_MAIN),
            ('ext', E['exposure_descriptive'], 1.35, False, C_EXT),
        ):
            c = X[f'{a} exposed=True']
            v = 100.0 * c['wrong'] / c['runs']
            ax.barh(ys_c[i] + off, v, height=2.2, color=col if filled else 'white', edgecolor=col, linewidth=0.85, zorder=2)
            ax.text(v + 2.5, ys_c[i] + off, f"{c['wrong']}/{c['runs']}", ha='left', va='center', fontsize=FS_NUM, color=INK)
            SRC.append(['3', 'c', 'wrong_among_exposed', a, cohort, f'{v:.2f}', '', '', str(c['wrong']), str(c['runs'])])
            u = X[f'{a} exposed=False']
            SRC.append(['3', 'c', 'wrong_among_unexposed', a, cohort, f"{100 * u['wrong'] / u['runs']:.2f}", '', '', str(u['wrong']), str(u['runs'])])
    ax.set_yticks(ys_c)
    ax.set_yticklabels(ARMS, fontsize=FS_TICK)
    ax.tick_params(axis='y', length=0, pad=2)
    ax.set_ylim(HC, 0.0)
    ax.set_xlim(0, XMAX)
    ax.set_xticks([0, 50, 100])
    ax.spines['bottom'].set_bounds(0, 100)
    ax.set_xlabel('Wrong decisions (%)', fontsize=FS_AXIS, labelpad=1.0)
    ax.xaxis.set_label_coords(50.0 / XMAX, -5.1 / HC)
    ax.grid(axis='x', color=GRID, linewidth=0.5, zorder=0)
    ax.legend(handles=[
        Patch(facecolor=C_MAIN, edgecolor=C_MAIN, label='Main (unexposed 3/101)'),
        Patch(facecolor='white', edgecolor=C_EXT, label='Ext. (unexposed 0/17)'),
    ], loc='upper right', ncol=1, frameon=False, fontsize=FS_KEY, handlelength=1.0, handletextpad=0.35,
        labelspacing=0.25, borderpad=0.1, borderaxespad=0.15)

    # --- Panel d: Retrospective mechanical-rule replay on arm-D runs (bottom, full width; key on the title line)
    Yd = max(YA + n_rows * PITCH + 11.4, YC + HC + GAP_X)      # below the guard key and panel c
    title_d = 'Mechanical-rule replay on arm-D runs (57 tasks)'
    phead(fig, 0.5, Yd, 'd', title_d)
    k_left = title_key(fig, 149.5, Yd, [('Wrong', dict(fc=C_WRONG)), ('Withheld', dict(fc=C_WITHHELD)),
                                        ('Invalid', dict(fc=C_INVALID)), ('Correct', dict(fc=C_CORRECT))])
    assert title_end(0.5, title_d) + 2.5 <= k_left
    YD, HD = Yd + 5.6, 20.0
    m_def = H10['mechanical']['D|defective']
    m_cor = H10['mechanical']['D|corrected']

    for idx_s, (side_title, mblk, x0_s, w_s) in enumerate([
        ('Defective release (513 runs)', m_def, 30.0, 43.5),
        ('Corrected release (513 runs)', m_cor, 90.5, 43.5),
    ]):
        ax = axmm(fig, x0_s, YD, w_s, HD)
        ag_r = mblk['logged_rules']['always_library']
        rows_d = [
            ('Agent (arm D)', 100 * ag_r['wrong']['agent'], 100 * ag_r['withheld']['agent'],
             max(0.0, 100 * (1 - ag_r['wrong']['agent'] - ag_r['withheld']['agent'] - ag_r['correct']['agent'])),
             100 * ag_r['correct']['agent']),
            ('Library only (logged)', 100 * mblk['logged_rules']['always_library']['wrong']['rule'],
             100 * mblk['logged_rules']['always_library']['withheld']['rule'], 0.0,
             100 * mblk['logged_rules']['always_library']['correct']['rule']),
            ('2nd version (logged)', 100 * mblk['logged_rules']['always_second']['wrong']['rule'],
             100 * mblk['logged_rules']['always_second']['withheld']['rule'], 0.0,
             100 * mblk['logged_rules']['always_second']['correct']['rule']),
            ('1% agree (logged)', 100 * mblk['logged_rules']['refer_on_disagreement']['wrong']['rule'],
             100 * mblk['logged_rules']['refer_on_disagreement']['withheld']['rule'], 0.0,
             100 * mblk['logged_rules']['refer_on_disagreement']['correct']['rule']),
            ('1% agree (prescribed)', 100 * mblk['rules']['refer_on_disagreement']['wrong']['rule'],
             100 * mblk['rules']['refer_on_disagreement']['withheld']['rule'], 0.0,
             100 * mblk['rules']['refer_on_disagreement']['correct']['rule']),
        ]
        for i, (rname, pw, pwh, pinv, pok) in enumerate(rows_d):
            left = 0.0
            for val, col, oname in ((pw, C_WRONG, 'wrong'), (pwh, C_WITHHELD, 'withheld'),
                                    (pinv, C_INVALID, 'invalid'), (pok, C_CORRECT, 'correct')):
                ax.barh(i, val, left=left, height=0.66, color=col, edgecolor='white', linewidth=0.45, zorder=2)
                if val >= 14.0:
                    ax.text(left + val / 2.0, i, f'{val:.1f}', ha='center', va='center', fontsize=FS_NUM,
                            color='white' if col in (C_WRONG, C_WITHHELD) else INK, zorder=3)
                SRC.append(['3', 'd', f'mech_{oname}_percent', rname, f'D|{side_title.split()[0].lower()}', f'{val:.2f}', '', ''])
                left += val
            if 0.1 < pw < 14.0:        # a wrong share too narrow to print inside its bar, in the key's Wrong colour
                ax.text(101.8, i, f'Wrong {pw:.1f} %', ha='left', va='center', fontsize=FS_NUM, color=C_WRONG)
        ax.set_yticks(range(len(rows_d)))
        if idx_s == 0:
            ax.set_yticklabels([r[0] for r in rows_d], fontsize=FS_TICK)
        else:
            ax.set_yticklabels([])
        ax.tick_params(axis='y', length=0, pad=2)
        ax.set_ylim(len(rows_d) - 0.45, -0.55)
        ax.set_xlim(0, 100)
        ax.set_xticks([0, 25, 50, 75, 100])
        ax.tick_params(axis='x', labelsize=FS_TICK)
        ax.set_xlabel('Runs (%)', fontsize=FS_AXIS, labelpad=1.0)
        ax.set_title(side_title, fontsize=FS_TICK, color=INK, pad=2.5, loc='left')
        ax.spines['left'].set_visible(False)

    save(fig, 'fig-family-map')


# ==============================================================================
# FIGURE 4: Reasoning Depth, Token/Clean Trade-offs, and Added Model Ministral
# ==============================================================================
def fig_reasoning():
    rows = [r for r in load('results', 'scored-v2.jsonl') + load('ext', 'results', 'scored-ext.jsonl')
            + load('amend2', 'results', 'scored-main-amend2.jsonl') + load('amend2', 'results', 'scored-ext-amend2.jsonl')
            if not r['family'].startswith('D')]
    an2 = json.load(open(os.path.join(V3, 'amend2', 'results', 'analysis-amend2.json')))
    eff = json.load(open(os.path.join(V3, 'amend2', 'results', 'effort-amend2.json')))

    H_MM = 125.0
    fig = plt.figure(figsize=(W_MM * MM, H_MM * MM))
    Y_T = 4.6
    YA, HA = Y_T + 5.5, 41.0                  # the subplot titles of panel a sit above the plots
    Y_TOP, Y_NOTE = 116.0, 110.0              # the band above 100 % holds the two notes (top at Y_NOTE) and the key
    mask = dict(fc='white', ec='none', pad=0.6)   # hides the 100 % grid line behind a note

    # --- Panel a: gpt-oss-120b effort & Qwen/Gemma thinking
    phead(fig, 0.5, Y_T, 'a', 'Wrong decisions by reasoning setting', '19 families (* original)', right_mm=97.0)
    ax1 = axmm(fig, 12.5, YA, 32.5, HA)
    ax2 = axmm(fig, 49.0, YA, 48.0, HA)

    def plot_setting_group(ax, items, show_y=True):
        xs, labels, segs, x = [], [], [[]], 0.0
        for s in items:
            if s is None:
                x += 0.65
                segs.append([])
                continue
            setting, lab = s
            rr = setting_rates(rows, setting)
            assert len(rr['A']) == 19 and len(rr['D']) == 19
            for arm, dx, col, filled, mk in (('A', -0.10, C_WRONG, True, 'o'), ('D', 0.10, C_MAIN, False, 's')):
                m, lo, hi = boot_mean(list(rr[arm].values()))
                assert abs(m - an2['descriptive_rates'][setting][arm]['rate']) < 1e-12
                errpt(ax, x + dx, 100 * m, 100 * lo, 100 * hi, color=col, filled=filled, marker=mk, size=4.4, lw=0.95)
                SRC.append(['4', 'a', 'wrong_defective_percent', setting, f'arm {arm}', f'{100 * m:.2f}', f'{100 * lo:.2f}', f'{100 * hi:.2f}'])
            segs[-1].append((x, rr))
            xs.append(x)
            labels.append(lab)
            x += 1.0
        for seg in segs:
            for arm, dx, col, ls in (('A', -0.10, C_WRONG, '-'), ('D', 0.10, C_MAIN, (0, (3, 2)))):
                ax.plot([xx + dx for xx, _ in seg], [100 * statistics.mean(r_[arm].values()) for _, r_ in seg],
                        color=col, linewidth=1.0, linestyle=ls, alpha=0.65, zorder=2)
        ax.set_xticks(xs)
        ax.set_xticklabels(labels, fontsize=FS_TICK)
        ax.set_xlim(xs[0] - 0.55, xs[-1] + 0.55)
        ax.set_ylim(-3, Y_TOP)
        ax.set_yticks([0, 25, 50, 75, 100])
        if show_y:
            ax.set_ylabel('Wrong decisions (%)', fontsize=FS_AXIS, labelpad=1.5)
        else:
            ax.set_yticklabels([])
        ax.grid(axis='y', color=GRID, linewidth=0.5, zorder=0)

    plot_setting_group(ax1, [('gpt-oss-120b-low', 'Low'), ('gpt-oss-120b', 'Med*'), ('gpt-oss-120b-high', 'High')], True)
    ax1.set_title('gpt-oss-120b effort', fontsize=FS_TICK, color=INK, pad=2.5)
    ax1.text(2.48, Y_NOTE, f'High {MINUS} Low (A): {MINUS}36.8 pp\nadj. p = 0.0002', ha='right', va='top',
             fontsize=FS_NOTE, color=INK, linespacing=1.1, bbox=mask)

    plot_setting_group(ax2, [('qwen3.6-35b-a3b-nothink', 'Off'), ('qwen3.6-35b-a3b', 'On*'), None,
                             ('gemma-4-26b-a4b-nothink', 'Off'), ('gemma-4-26b-a4b', 'On*')], False)
    ax2.set_title('Thinking toggle', fontsize=FS_TICK, color=INK, pad=2.5)
    ax2.text(4.13, Y_NOTE, f'On {MINUS} Off: {MINUS}14.9 pp\np = 0.0506', ha='right', va='top',
             fontsize=FS_NOTE, color=INK, linespacing=1.1, bbox=mask)
    y_grp = -(2.5 + 2.0) * PT / HA - 3.15 / HA - 0.35 / HA      # model names directly under the tick labels
    ax2.text(0.5, y_grp, 'Qwen3.6-35B-A3B', transform=ax2.get_xaxis_transform(), ha='center', va='top', fontsize=FS_TICK, color=INK)
    ax2.text(3.15, y_grp, 'Gemma-4-26B-A4B', transform=ax2.get_xaxis_transform(), ha='center', va='top', fontsize=FS_TICK, color=INK)
    ax2.legend(handles=[
        Line2D([], [], marker='o', color=C_WRONG, markerfacecolor=C_WRONG, lw=1.0, markersize=4.3, label='Arm A'),
        Line2D([], [], marker='s', color=C_MAIN, markerfacecolor='white', lw=1.0, ls=(0, (3, 2)), markersize=4.3, label='Arm D'),
    ], loc='upper left', ncol=1, frameon=True, facecolor='white', edgecolor='none', framealpha=1.0, fontsize=FS_KEY,
        handlelength=1.6, handletextpad=0.35, labelspacing=0.25, borderpad=0.15, borderaxespad=0.2)

    # --- Panel b: Median output tokens across settings
    ax = axmm(fig, 120.0, YA, 29.5, HA)
    phead(fig, 100.5, Y_T, 'b', 'Output tokens & clean errors')
    settings_b = [
        ('gpt-oss-120b-low', 'gpt-oss low'),
        ('gpt-oss-120b', 'gpt-oss med*'),
        ('gpt-oss-120b-high', 'gpt-oss high'),
        ('qwen3.6-35b-a3b-nothink', 'Qwen3.6 off'),
        ('qwen3.6-35b-a3b', 'Qwen3.6 on*'),
        ('gemma-4-26b-a4b-nothink', 'Gemma 4 off'),
        ('gemma-4-26b-a4b', 'Gemma 4 on*'),
        ('ministral-3-14b', 'Ministral 14B'),
    ]
    for i, (sk, slab) in enumerate(settings_b):
        tok = eff[sk]['median_output_tokens']
        inv = eff[sk]['invalid_runs']
        ax.barh(i, tok, height=0.65, color='#94a3b8', edgecolor='none', zorder=2)
        extra = f' ({inv} inv.)' if inv >= 10 else ''
        ax.text(tok + 55, i, f'{tok:,.0f}{extra}', ha='left', va='center', fontsize=FS_NUM, color=INK)
        SRC.append(['4', 'b', 'median_output_tokens', sk, 'arms A & D', f'{tok:.1f}', '', '', str(inv), str(eff[sk]['runs'])])
    ax.set_yticks(range(len(settings_b)))
    ax.set_yticklabels([s[1] for s in settings_b], fontsize=FS_TICK)
    ax.tick_params(axis='y', length=0, pad=2)
    ax.set_ylim(len(settings_b) - 0.45, -0.55)
    ax.set_xlim(0, 3500)
    ax.set_xticks([0, 1000, 2000, 3000])
    ax.set_xlabel('Median output tokens', fontsize=FS_AXIS, labelpad=1.0)
    ax.grid(axis='x', color=GRID, linewidth=0.5, zorder=0)

    # --- Panel c: Added model Ministral-3-14B-Instruct
    Yc = YA + HA + GAP_X
    phead(fig, 0.5, Yc, 'c', 'Added model: Ministral-3-14B-Instruct',
          'Phi-4-mini failed adapter screen (0/48 valid)', right_mm=149.5)
    m_rows = [r for r in rows if r['model'] == 'ministral-3-14b']
    m_an = an2['added_models']['ministral-3-14b']
    main_fams = set(NAMES.keys())
    ext_fams = set(EXT_NAMES.keys())

    YC, HC = Yc + 1.8, 28.0
    ax_c1 = axmm(fig, 12.5, YC, 63.5, HC)
    for grp_idx, (grp_name, fset, x_off) in enumerate([('Main (12 fams)', main_fams, 0.0), ('Extension (7 fams)', ext_fams, 4.8)]):
        for i, a in enumerate(ARMS):
            def_vals = [sum(1 for r in m_rows if r['family'] == f and r['arm'] == a and r['condition'] == 'defective' and r['cls'] != 'harmless' and r['outcome'] in WRONG) /
                        sum(1 for r in m_rows if r['family'] == f and r['arm'] == a and r['condition'] == 'defective' and r['cls'] != 'harmless')
                        for f in sorted(fset)]
            cor_vals = [sum(1 for r in m_rows if r['family'] == f and r['arm'] == a and r['condition'] == 'corrected' and r['outcome'] != 'correct') /
                        sum(1 for r in m_rows if r['family'] == f and r['arm'] == a and r['condition'] == 'corrected')
                        for f in sorted(fset)]
            dm = 100.0 * statistics.mean(def_vals)
            cm = 100.0 * statistics.mean(cor_vals)
            xx = x_off + i
            ax_c1.bar(xx - 0.18, dm, width=0.34, color=C_WRONG, edgecolor='white', linewidth=0.5, zorder=2,
                      label='Defective: wrong' if (grp_idx == 0 and i == 0) else None)
            ax_c1.bar(xx + 0.18, cm, width=0.34, color=C_GUARD, edgecolor='white', linewidth=0.5, zorder=2,
                      label='Corrected: not correct' if (grp_idx == 0 and i == 0) else None)
            # values above the bars, in the bar colours that the key explains
            ax_c1.text(xx - 0.18, dm + 2.2, f'{dm:.0f}', ha='center', va='bottom', fontsize=FS_NUM, color=C_WRONG)
            ax_c1.text(xx + 0.18, cm + 2.2, f'{cm:.0f}', ha='center', va='bottom', fontsize=FS_NUM, color=C_GUARD)
            SRC.append(['4', 'c', 'ministral_defective_wrong', grp_name, f'arm {a}', f'{dm:.2f}', '', ''])
            SRC.append(['4', 'c', 'ministral_corrected_not_correct', grp_name, f'arm {a}', f'{cm:.2f}', '', ''])
    ax_c1.set_xticks([0, 1, 2, 3, 4.8, 5.8, 6.8, 7.8])
    ax_c1.set_xticklabels(ARMS + ARMS, fontsize=FS_TICK)
    ax_c1.tick_params(axis='x', length=0, pad=2.0)
    y_grp = -(2.0 * PT + 3.15 + 0.35) / HC        # cohort names directly under the arm letters
    ax_c1.text(1.5, y_grp, 'Main study (12 fams)', transform=ax_c1.get_xaxis_transform(), ha='center', va='top', fontsize=FS_TICK, color=INK)
    ax_c1.text(6.3, y_grp, 'Extension (7 fams)', transform=ax_c1.get_xaxis_transform(), ha='center', va='top', fontsize=FS_TICK, color=INK)
    ax_c1.set_xlim(-0.6, 8.4)
    ax_c1.set_ylim(0, 112)
    ax_c1.set_yticks([0, 25, 50, 75, 100])
    ax_c1.set_ylabel('Runs (%)', fontsize=FS_AXIS, labelpad=1.5)
    ax_c1.grid(axis='y', color=GRID, linewidth=0.5, zorder=0)
    ax_c1.legend(loc='upper left', frameon=False, fontsize=FS_KEY, ncol=1, handlelength=0.8, handletextpad=0.3,
                 labelspacing=0.25, borderpad=0.1, borderaxespad=0.1)

    XC2, WC2, HEAD = 96.5, 34.0, 3.4          # a head row above the contrasts carries the column heads
    ax_c2 = axmm(fig, XC2, YC + HEAD, WC2, HC - HEAD)
    tr = ax_c2.get_yaxis_transform()
    X_PTS, X_P = 1.0 + 8.5 / WC2, 1.0 + 19.0 / WC2
    m_rows_c = [
        ('Main B − A', m_an['main']['primary']['B-A'], C_MAIN, True),
        ('Main C − A', m_an['main']['primary']['C-A'], C_MAIN, True),
        ('Main D − A', m_an['main']['primary']['D-A'], C_MAIN, True),
        ('Ext. B − A', m_an['extension']['secondary']['B-A'], C_EXT, False),
        ('Ext. C − A', m_an['extension']['secondary']['C-A'], C_EXT, False),
        ('Ext. D − A*', m_an['extension']['primary_replication']['D-A'], C_EXT, False),
    ]
    ax_c2.axvline(0, color=INK, linewidth=0.75, zorder=1)
    for i, (lab, c, col, filled) in enumerate(m_rows_c):
        m = 100.0 * c['mean_difference']
        lo, hi = [100.0 * v for v in c['ci95_bootstrap']]
        ph = c.get('p_holm', c.get('p_signflip'))
        errpt(ax_c2, m, -i, lo, hi, color=col, filled=filled, horizontal=True, marker='D', size=3.6, lw=0.85)
        ax_c2.text(X_PTS, -i, fmt_num(m), transform=tr, fontsize=FS_NUM, color=INK, ha='right', va='center')
        ax_c2.text(X_P, -i, fmt_p(ph), transform=tr, fontsize=FS_NUM, color=INK, ha='right', va='center')
        SRC.append(['4', 'c', 'ministral_contrast_pp', lab, 'defective', f'{m:.2f}', f'{lo:.2f}', f'{hi:.2f}'])
    col_heads(fig, YC + HEAD - 1.0, ((XC2 + WC2 + 8.5, 'Pts'), (XC2 + WC2 + 19.0, 'Adj. p')))
    ax_c2.set_yticks([-i for i in range(len(m_rows_c))])
    # a dagger marks the extension's single replication test (an asterisk marks original settings in panels a and b);
    # the source data keep their labels
    ax_c2.set_yticklabels([x[0].replace('*', '†') for x in m_rows_c], fontsize=FS_TICK)
    ax_c2.tick_params(axis='y', length=0, pad=2)
    ax_c2.set_xlim(-92, 34)
    ax_c2.set_xticks([-80, -40, 0, 20])
    ax_c2.set_ylim(-5.55, 0.55)
    ax_c2.set_xlabel('Defective contrast vs A (pp)', fontsize=FS_AXIS, labelpad=1.0)
    ax_c2.grid(axis='x', color=GRID, linewidth=0.5, zorder=0)

    save(fig, 'fig-reasoning')


# ==============================================================================
# FIGURE 5: Rewriting, Arm-D Variants, Per-Model Spread, and 42 Coded Overrides
# ==============================================================================
def fig_rewriting():
    R = json.load(open(os.path.join(V3, 'amend3', 'results', 'analysis-amend3.json')))
    H = json.load(open(os.path.join(V3, 'amend3', 'results', 'posthoc-amend3.json')))
    h13, rows13 = read_sd('data-rewriting-f')
    _, rows12 = read_sd('data-coding')
    rates, O = R['rates'], H['outcomes']

    H_MM = 165.0
    fig = plt.figure(figsize=(W_MM * MM, H_MM * MM))
    Y_T = 4.6

    # --- Panel a: Wrong decisions by model across rewriting conditions
    phead(fig, 0.5, Y_T, 'a', 'Wrong decisions by model across conditions', '19 families, defective release', right_mm=149.5)
    XA, WA = 35.0, 112.0
    YA, HA = Y_T + GAP_T, 3.8 * (len(rows13) + 0.1)
    ax = axmm(fig, XA, YA, WA, HA)
    short_cond = {
        'Original runs, earlier server session': 'Original (earlier)',
        'Rerun, same server session': 'Original (rerun)',
        'Rewritten tasks': 'Rewritten tasks',
        'Neutral framing': 'Neutral framing',
        'Explicit withholding rule': 'Withholding rule',
    }
    tr = ax.get_yaxis_transform()
    mk_map = {'gpt-oss-120b': ('o', '#2563eb'), 'Qwen3.6-35B-A3B': ('s', '#d94826'), 'Gemma-4-26B-A4B': ('^', '#0f8a6e')}
    for i, r in enumerate(rows13):
        vals = [fnum(x) for x in r[2:]]
        arm = r[1]
        ax.plot([min(vals), max(vals)], [i, i], color=SPINE, linewidth=1.1, alpha=0.55, zorder=2)
        for mname, v in zip(h13[2:], vals):
            mk, mcol = mk_map[mname]
            ax.plot([v], [i], linestyle='none', marker=mk, markersize=4.5, color=mcol,
                    markerfacecolor=mcol if arm == 'A' else 'white', markeredgewidth=1.0, zorder=3)
            SRC.append(['5', 'a', 'rewriting_wrong_by_model', f'{r[0]}|arm {arm}', mname, f'{v:.2f}', '', ''])
        cond_key = {'Original runs, earlier server session': None, 'Rerun, same server session': 'rerun',
                    'Rewritten tasks': 'rewrite', 'Neutral framing': 'neutral', 'Explicit withholding rule': 'rule'}[r[0]]
        pooled_v = 100.0 * rates['wrong_defective'][f'{cond_key}-{arm}']['nineteen']['rate'] if cond_key else statistics.mean(vals)
        ax.text(98.8, i, f'mean {pooled_v:.1f}%', ha='right', va='center', fontsize=FS_NOTE, color=INK)
        if i == 0 or r[0] != rows13[i - 1][0]:
            ax.text((24.3 - XA) / WA, i, short_cond[r[0]], transform=tr, fontsize=FS_TICK, va='center', ha='right', color=INK)
    ax.set_yticks(range(len(rows13)))
    ax.set_yticklabels([f'Arm {r[1]}' for r in rows13], fontsize=FS_TICK)
    ax.tick_params(axis='y', length=0, pad=2.0)
    ax.set_ylim(len(rows13) - 0.45, -0.55)
    ax.set_xlim(-2, 100)
    ax.set_xlabel('Runs with a wrong decision (%)', fontsize=FS_AXIS, labelpad=1.5)
    ax.grid(axis='x', color=GRID, linewidth=0.5, zorder=0)
    # key in the empty middle of the three lowest rows (all arm-D values there are below 20 %)
    ax.legend(handles=[Line2D([], [], marker=mk, color=mcol, markerfacecolor=mcol, linestyle='none', markersize=4.5, label=n)
                       for n, (mk, mcol) in mk_map.items()]
              + [Line2D([], [], marker='o', color=MUTED, markerfacecolor=MUTED, linestyle='none', markersize=4.5, label='Arm A'),
                 Line2D([], [], marker='o', color=MUTED, markerfacecolor='white', markeredgewidth=1.0, linestyle='none',
                        markersize=4.5, label='Arm D or variant')],
              loc='upper left', bbox_to_anchor=(26.0, 4.58), bbox_transform=ax.transData, ncol=2,
              frameon=True, facecolor='white', edgecolor='none', framealpha=1.0,
              handlelength=0.8, handletextpad=0.35, labelspacing=0.25, columnspacing=1.6, borderpad=0.2, borderaxespad=0)

    # --- Panel b: Four primary contrasts grouped by Holm pair (headings on rows 0 and 3)
    Yb = YA + HA + GAP_X
    phead(fig, 0.5, Yb, 'b', 'Primary contrasts (two Holm pairs)')
    XB, WB = 35.5, 85.0
    ax = axmm(fig, XB, Yb + GAP_T, WB, 3.5 * 6.1)
    tr = ax.get_yaxis_transform()
    tests_b = [
        (R['part_A_primary']['A1_rewrite_D_minus_A'], f'Rewritten tasks: D {MINUS} A', 'Pair A'),
        (R['part_A_primary']['A2_rewrite_minus_rerun_arm_A'], f'Arm A: rewritten {MINUS} rerun', 'Pair A'),
        (R['part_B_primary']['B1_neutral_minus_D'], f'Neutral framing {MINUS} arm D', 'Pair B'),
        (R['part_B_primary']['B2_rule_minus_D'], f'Withholding rule {MINUS} arm D', 'Pair B'),
    ]
    ypos = [1, 2, 4, 5]
    ax.axvline(0, color=INK, linewidth=0.75, zorder=1)
    X_PTS, X_P = (131.0 - XB) / WB, (149.5 - XB) / WB
    for (v, lab, grp), y in zip(tests_b, ypos):
        m = 100.0 * v['mean_difference']
        lo, hi = [100.0 * x for x in v['ci95_bootstrap']]
        ph = v['p_holm']
        errpt(ax, m, y, lo, hi, color=INK, filled=True, horizontal=True, marker='o', size=4.4, lw=1.0)
        ax.text(X_PTS, y, fmt_num(m), transform=tr, fontsize=FS_NUM, color=INK, ha='right', va='center')
        ax.text(X_P, y, fmt_p(ph), transform=tr, fontsize=FS_NUM, color=INK, ha='right', va='center')
        SRC.append(['5', 'b', 'rewriting_primary_pp', lab, grp, f'{m:.2f}', f'{lo:.2f}', f'{hi:.2f}'])
    ax.text(X_PTS, 0, 'Pts', transform=tr, fontsize=FS_NOTE, color=MUTED, ha='right', va='center')
    ax.text(X_P, 0, 'Adj. p', transform=tr, fontsize=FS_NOTE, color=MUTED, ha='right', va='center')
    ax.text((0.5 - XB) / WB, 0, 'Holm pair A (wording)', transform=tr, fontsize=FS_TICK, color=INK, ha='left', va='center')
    ax.text((0.5 - XB) / WB, 3, 'Holm pair B (arm-D cue)', transform=tr, fontsize=FS_TICK, color=INK, ha='left', va='center')
    ax.set_yticks(ypos)
    ax.set_yticklabels([t[1] for t in tests_b], fontsize=FS_TICK)
    ax.tick_params(axis='y', length=0, pad=2.0)
    ax.set_xlim(-75, 22)
    ax.set_xticks([-50, -25, 0, 20])
    ax.set_ylim(5.55, -0.55)
    ax.set_xlabel('Difference in wrong decisions (percentage points)', fontsize=FS_AXIS, labelpad=1.5)
    ax.grid(axis='x', color=GRID, linewidth=0.5, zorder=0)

    # --- Panel c: Outcomes in arm D & two variants (row pitch 3.5 mm)
    Yc = Yb + GAP_T + 3.5 * 6.1 + GAP_X
    XC, WC, YC, HC = 18.8, 50.2, Yc + GAP_T, 3.5 * 8.1
    phead(fig, 0.5, Yc, 'c', 'Arm D and its variants', 'Wrong/Withheld/Invalid/Correct of 342', right_mm=84.0)
    ax = axmm(fig, XC, YC, WC, HC)
    tr = ax.get_yaxis_transform()
    OUT = [('wrong', 'Wrong', C_WRONG), ('withheld', 'Withheld', C_WITHHELD), ('invalid', 'Invalid', C_INVALID), ('correct', 'Correct', C_CORRECT)]
    X_CNT = (84.0 - XC) / WC
    ys, labels, y = [], [], 0.0
    for rel in ('defective', 'corrected'):
        ax.text((0.5 - XC) / WC, y, f'{rel.capitalize()} release', transform=tr, fontsize=FS_TICK, color=INK, ha='left', va='center')
        y += 1.0
        for cond, lab in (('rerun', 'Arm D rerun'), ('neutral', 'Neutral'), ('rule', 'Withhold rule')):
            c = O[f'{cond}-D-{rel}']
            assert sum(c[k] for k, *_ in OUT) == c['runs'] == 342
            left = 0.0
            for k, name, col in OUT:
                w = 100.0 * c[k] / c['runs']
                ax.barh(y, w, left=left, height=0.66, color=col, edgecolor='white', linewidth=0.4, zorder=2)
                if w >= 15.0:          # no numbers in segments narrower than 15 %
                    ax.text(left + w / 2.0, y, f'{w:.1f}', ha='center', va='center', fontsize=FS_NUM,
                            color='white' if k in ('wrong', 'withheld') else INK, zorder=3)
                SRC.append(['5', 'c', f'{k}_percent', lab, f'{rel}; {c[k]}/342', f'{w:.2f}', '', '', str(c[k]), '342'])
                left += w
            ax.text(X_CNT, y, f"{c['wrong']}/{c['withheld']}/{c['invalid']}/{c['correct']}", transform=tr,
                    ha='right', va='center', fontsize=FS_NUM, color=INK)
            ys.append(y)
            labels.append(lab)
            y += 1.0
    ax.set_yticks(ys)
    ax.set_yticklabels(labels, fontsize=FS_TICK)
    ax.tick_params(axis='y', length=0, pad=2.0)
    ax.set_ylim(7.55, -0.55)
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 50, 100])
    ax.set_xlabel('Runs (%)', fontsize=FS_AXIS, labelpad=1.2)
    ax.spines['left'].set_visible(False)
    # key on the 'Defective release' heading row, which carries no bar
    ax.legend(handles=[Patch(facecolor=c, label=n) for _, n, c in OUT], loc='center left',
              bbox_to_anchor=((26.0 - XC) / WC, 0.0), bbox_transform=tr, ncol=4, frameon=False,
              handlelength=1.0, handletextpad=0.3, columnspacing=0.7, borderpad=0, borderaxespad=0)

    # --- Panel d: Stated reasoning in 42 erroneous arm-D runs. Its head row (level with panel c's key) carries the key
    # and the column heads; the behavioural flags sit under its x-axis, within the height of panel c
    XD0 = 88.5
    phead(fig, XD0, Yc, 'd', 'Stated reasoning in 42 arm-D overrides')
    keep = [r for r in rows12 if not r[0].startswith('Flag') and int(r[3]) + int(r[4]) > 0]
    XD, WD = 113.0, 22.1
    y_head = YC + 0.55 * 3.5                  # centre of the head row (row 0 of panel c)
    YD, HD = YC + 1.05 * 3.5, 3.5 * (len(keep) + 0.05)
    ax = axmm(fig, XD, YD, WD, HD)
    tr = ax.get_yaxis_transform()
    short_code = {
        'Faulty check': 'Faulty check',
        'Deferred to the library': 'Deferred to library',
        'Expected method difference': 'Expected diff.',
        'Other or unclear': 'Other / unclear',
    }
    X_REC, X_FULL = 142.3, 149.5
    for i, r in enumerate(keep):
        yy = i + 1
        m_cnt, e_cnt, tot, re_cnt = (int(x) for x in r[1:5])
        assert m_cnt + e_cnt == tot
        ax.barh(yy, m_cnt, height=0.60, color=C_MAIN, edgecolor='white', linewidth=0.4, zorder=2)
        ax.barh(yy, e_cnt, left=m_cnt, height=0.60, color='#93c5fd', edgecolor='white', linewidth=0.4, zorder=2)
        ax.plot([re_cnt], [yy], linestyle='none', marker='D', markersize=4.4, color=C_WRONG, markerfacecolor='white',
                markeredgewidth=1.1, zorder=4)
        ax.text((X_REC - XD) / WD, yy, f'{tot}', transform=tr, fontsize=FS_NUM, color=INK, ha='right', va='center')
        # the recheck counts in the colour of the recheck diamonds that the key explains
        ax.text((X_FULL - XD) / WD, yy, f'{re_cnt}', transform=tr, fontsize=FS_NUM, color=C_WRONG, ha='right', va='center')
        SRC.append(['5', 'd', 'override_code_runs', r[0], 'reconciled_main_ext', str(tot), '', '', str(m_cnt), str(e_cnt)])
        SRC.append(['5', 'd', 'override_code_runs', r[0], 'untruncated_recheck', str(re_cnt), '', '', str(re_cnt), '42'])
    for x, h in ((X_REC, 'Rec.'), (X_FULL, 'Full')):
        ftext(fig, x, y_head, h, fontsize=FS_NOTE, color=MUTED, ha='right', va='center')
    ax.set_yticks([i + 1 for i in range(len(keep))])
    ax.set_yticklabels([short_code.get(r[0], r[0]) for r in keep], fontsize=FS_TICK)
    ax.tick_params(axis='y', length=0, pad=2.0)
    ax.set_ylim(len(keep) + 0.55, 0.5)
    ax.set_xlim(-2.4, 27)                   # recheck diamonds at 0 stay clear of the axis line
    ax.set_xticks([0, 10, 20])
    ax.set_xlabel('Runs (of 42; κ = 0.88)', fontsize=FS_AXIS, labelpad=1.2)
    ax.grid(axis='x', color=GRID, linewidth=0.5, zorder=0)
    ax.legend(handles=[Patch(facecolor=C_MAIN, label='Main (28)'), Patch(facecolor='#93c5fd', label='Ext. (14)'),
                       Line2D([], [], linestyle='none', marker='D', markersize=4.4, color=C_WRONG, markerfacecolor='white',
                              markeredgewidth=1.1, label='Recheck')],
              loc='center left', bbox_to_anchor=(XD0 / W_MM, 1.0 - y_head / H_MM), bbox_transform=fig.transFigure, ncol=3,
              frameon=False, handlelength=0.8, handletextpad=0.3, columnspacing=0.6, borderpad=0, borderaxespad=0)
    ftext(fig, XD0, YD + HD + 9.4, 'Flags (of 42): self-computed ≥38\nlibrary standing 22 · quoted notice 8 · withholding 0',
          fontsize=FS_NOTE, color=MUTED, ha='left', va='top', linespacing=1.2)
    save(fig, 'fig-rewriting')


# ==============================================================================
# FIGURE 6: Failure-Mode Experiment — Pair States, Primary/Subgroup, Secondary, Gate
# ==============================================================================
def fig_pair_states():
    R = json.load(open(os.path.join(V3, 'amend4', 'results', 'analysis-amend4.json')))
    _, ra = read_sd('data-failure-modes-a')
    _, rb = read_sd('data-failure-modes-b')
    r, P, tl = R['rates'], R['primary'], R['tool_layer']

    def shares(cond, rel):
        g = lambda k: r[k][cond]['nineteen']['rate']
        if rel == 'defective':
            v = [g('wrong_defective'), g('withheld_defective'), g('invalid_defective'), g('correct_defective')]
        else:
            v = [g('wrong_corrected'), g('withheld_corrected'), g('invalid_corrected'), 1.0 - g('not_correct_corrected')]
        assert abs(sum(v) - 1.0) < 1e-9
        return [100.0 * x for x in v]

    def raw_counts(cond, rel):
        sh = shares(cond, rel)
        return [int(round(x * 342 / 100.0)) for x in sh]

    H_MM = 185.0
    fig = plt.figure(figsize=(W_MM * MM, H_MM * MM))
    XP = 56.5                 # common left edge of the four plots
    ROW = 3.4                 # row pitch (mm) for one-line rows
    OUTK = [(C_WRONG, 'Wrong'), (C_WITHHELD, 'Withheld'), (C_INVALID, 'Invalid'), (C_CORRECT, 'Correct')]

    # --- Panel a: Outcomes by imposed state of the pair (y axis in mm from the top of the plot)
    Ya = 4.6
    title_a = 'Outcomes by imposed state of the pair (19 families)'
    phead(fig, 0.5, Ya, 'a', title_a)
    left = title_key(fig, 149.5, Ya, [(n, dict(fc=c)) for c, n in OUTK])
    assert left >= title_end(0.5, title_a) + 2.5, 'panel a key collides with the title'
    groups_a = [
        ('Single version (arm B)', [('library wrong', 'rerun-B', 'defective'), ('library right', 'rerun-B', 'corrected')]),
        ('Library wrong, 2nd right', [('shown', 'rerun-D', 'defective'), ('gated', 'gate-B', 'defective')]),
        ('Both wrong, same value', [('shown', 'shared-D', 'defective'), ('gated', 'gateshared-B', 'defective')]),
        ('Library right, 2nd wrong', [('shown', 'swap-D', 'corrected'), ('gated', 'gateswap-B', 'corrected')]),
        ('Both right', [('shown', 'rerun-D', 'corrected'), ('gated', 'gate-B', 'corrected')]),
    ]
    GAP_A = 0.9
    HA = ROW + len(groups_a) * 2 * ROW + (len(groups_a) - 1) * GAP_A
    YA0 = Ya + GAP_T
    WA = 134.5 - XP
    ax = axmm(fig, XP, YA0, WA, HA)
    tr = ax.get_yaxis_transform()
    X_CNT = (149.5 - XP) / WA
    y, yt, ylab = ROW + ROW / 2.0, [], []
    for gname, bars in groups_a:
        y0 = y
        for lab, cond, rel in bars:
            sh = shares(cond, rel)
            cnts = raw_counts(cond, rel)
            assert sum(cnts) == 342
            lft = 0.0
            for v, c, name in zip(sh, (C_WRONG, C_WITHHELD, C_INVALID, C_CORRECT), ('wrong', 'withheld', 'invalid', 'correct')):
                ax.barh(y, v, left=lft, height=2.6, color=c, edgecolor='white', linewidth=0.45, zorder=2)
                if v >= 12.0:
                    ax.text(lft + v / 2.0, y, f'{v:.1f}', ha='center', va='center', fontsize=FS_NUM,
                            color='white' if c in (C_WRONG, C_WITHHELD) else INK, zorder=3)
                SRC.append(['7', 'a', f'{name}_percent', gname, lab, f'{v:.2f}', '', ''])
                lft += v
            ax.text(X_CNT, y, f'{cnts[0]}/{cnts[1]}/{cnts[2]}/{cnts[3]}', transform=tr, ha='right', va='center',
                    fontsize=FS_NUM, color=INK)
            yt.append(y)
            ylab.append(lab)
            y += ROW
        ax.text((XP - 0.7 - 16.2 - 1.8 - XP) / WA, (y0 + y - ROW) / 2.0, gname, transform=tr,
                ha='right', va='center', fontsize=FS_TICK, color=INK)
        y += GAP_A
    ax.text(X_CNT, ROW / 2.0, 'W/H/I/C of 342', transform=tr, ha='right', va='center', fontsize=FS_NOTE, color=MUTED)
    ax.set_yticks(yt)
    ax.set_yticklabels(ylab, fontsize=FS_TICK)
    ax.tick_params(axis='y', length=0, pad=2.0)
    ax.set_xlim(0, 100)
    ax.set_ylim(HA, 0.0)
    ax.set_xlabel('Runs (%)', fontsize=FS_AXIS, labelpad=1.2)
    ax.spines['left'].set_visible(False)

    # --- Panel b: Four primary tests with Main/Ext/13-family subgroups
    Yb = YA0 + HA + GAP_X
    phead(fig, 0.5, Yb, 'b', 'Four primary tests (Holm-adjusted) with subgroups',
          'Band = ±20 pp; tick = 5-pt bound', right_mm=149.5)
    PB = 7.4                          # pitch of the four tests (mm); subgroup estimates 1.8 mm apart
    Y0B = ROW + 3.1                   # first test: head row + room for the 13-family estimate above it
    HB = Y0B + 3 * PB + 4.8
    YB0 = Yb + GAP_T
    WB = 118.0 - XP
    ax = axmm(fig, XP, YB0, WB, HB)
    tr = ax.get_yaxis_transform()
    X_PTS, X_RAW, X_ADJ = (127.5 - XP) / WB, (139.0 - XP) / WB, (149.5 - XP) / WB
    tests_p = [
        ('P1_shared_minus_B_wrong_defective', f'Both wrong, shown {MINUS} arm B (wrong)', 'band', 0),
        ('P2_wrong_second_minus_D_not_correct_corrected', f'2nd wrong, shown {MINUS} both right (not ok)', 'bound', 1),
        ('G1_gate_minus_D_wrong_defective', f'Library wrong: gated {MINUS} shown (wrong)', None, 2),
        ('G2_gate_passing_shared_failure_minus_B_wrong_defective', f'Both wrong, gated {MINUS} arm B (wrong)', 'band', 3),
    ]
    vgrid(ax, [-20, -10, 0, 10, 20], ROW, HB)          # grid and zero line stop below the head row
    yb = []
    for i, (key, lab, mark, ra_idx) in enumerate(tests_p):
        yc = Y0B + i * PB
        yb.append(yc)
        v = P[key]
        m = 100.0 * v['mean_difference']
        lo, hi = [100.0 * x for x in v['ci95_bootstrap']]
        ph = v['p_holm']
        pr = v.get('p_exact', v.get('p_signflip'))
        if mark == 'band':
            ax.add_patch(plt.Rectangle((-20, yc - 2.75), 40, 7.3, facecolor=C_MARGIN, edgecolor='none', zorder=1))
        if mark == 'bound':
            ax.plot([5, 5], [yc - 3.0, yc + 4.8], color=C_REF, linewidth=1.0, linestyle=(0, (2, 1.5)), zorder=2)
        row_sg = ra[ra_idx]
        for cell, col, filled, dy_use, mk, sz in (
            (row_sg[1], C_MAIN, True, 1.8, 'D', 3.4),
            (row_sg[2], C_EXT, False, 3.6, 'D', 3.4),
            (row_sg[3], C_POOL, True, -1.8, '^', 3.6),
        ):
            if CI_RE.match(cell):
                s_est, s_lo, s_hi = parse_ci(cell)
                errpt(ax, s_est, yc + dy_use, s_lo, s_hi, color=col, filled=filled, horizontal=True,
                      marker=mk, size=sz, lw=0.75, zorder=3)
        errpt(ax, m, yc, lo, hi, color=INK, filled=True, horizontal=True, marker='o', size=4.6, lw=1.1, zorder=5)
        ax.text(X_PTS, yc, fmt_num(m), transform=tr, fontsize=FS_NUM, color=INK, ha='right', va='center')
        ax.text(X_RAW, yc, fmt_p(pr), transform=tr, fontsize=FS_NUM, color=INK, ha='right', va='center')
        ax.text(X_ADJ, yc, fmt_p(ph), transform=tr, fontsize=FS_NUM, color=INK, ha='right', va='center')
        SRC.append(['7', 'b', 'primary_test_pp', lab, f'raw p {pr:.4f}; Holm p {ph:.4f}', f'{m:.2f}', f'{lo:.2f}', f'{hi:.2f}'])
    for x, h in ((X_PTS, 'Pts'), (X_RAW, 'Raw p'), (X_ADJ, 'Adj. p')):
        ax.text(x, ROW / 2.0, h, transform=tr, fontsize=FS_NOTE, color=MUTED, ha='right', va='center')
    ax.set_yticks(yb)
    ax.set_yticklabels([short_release(t[1]) for t in tests_p], fontsize=FS_TICK)
    ax.tick_params(axis='y', length=0, pad=2.0)
    ax.set_xlim(-26, 26)
    ax.set_xticks([-20, -10, 0, 10, 20])
    ax.set_ylim(HB, 0.0)
    ax.spines['left'].set_bounds(ROW, HB)
    ax.set_xlabel('Difference (percentage points)', fontsize=FS_AXIS, labelpad=1.2)
    # key on the head row, inside the plot
    ax.legend(handles=[
        Line2D([], [], marker='o', color=INK, markerfacecolor=INK, ls='none', ms=4.4, label='All 19'),
        Line2D([], [], marker='D', color=C_MAIN, markerfacecolor=C_MAIN, ls='none', ms=3.4, label='Main (12)'),
        Line2D([], [], marker='D', color=C_EXT, markerfacecolor='white', ls='none', ms=3.4, label='Ext. (7)'),
        Line2D([], [], marker='^', color=C_POOL, markerfacecolor=C_POOL, ls='none', ms=3.6, label='13 exact-agree'),
    ], loc='center left', bbox_to_anchor=(0.0, ROW / 2.0), bbox_transform=tr, ncol=4, frameon=True, facecolor='white',
        edgecolor='none', framealpha=1.0, handlelength=0.7, handletextpad=0.3, columnspacing=0.6, borderpad=0.1,
        borderaxespad=0.1)

    # --- Panel c: Secondary contrasts (column heads on the title line)
    Yc = YB0 + HB + GAP_X
    title_c = 'Secondary contrasts (19 families)'
    phead(fig, 0.5, Yc, 'c', title_c)
    drop = ('invalid', 'this session minus', 'Gate, minus arm D|Withheld, corrected', 'Wrong second version shown, minus arm D',
            'minus wrong second version shown', 'Gate, minus arm B|Not correct')
    rb_keep = [row for row in rb if not any(d in f'{row[0]}|{row[1]}' or d in row[1].lower() for d in drop)]
    short_sec = {
        'Shared failure shown, minus arm D': 'Copy shown − correct 2nd (wrong, def.)',
        'Arm D minus arm B, both run again': 'Arm D − arm B rerun (wrong, def.)',
        'Gate, minus arm B': 'Gate − arm B (wrong, def.)',
        'Gate passing a shared failure, minus shared failure shown': 'Gate copy − copy shown (wrong, def.)',
        'Gate, minus arm D': None,
        'Wrong second version shown, minus arm B': '2nd wrong shown − arm B (not ok, cor.)',
        'Roles exchanged: wrong second version beside a correct library, minus arm D with the defective release': 'Roles swapped − arm D (wrong)',
        'Gate with a wrong second version, minus gate': 'Gate w/ 2nd wrong − gate (not ok, cor.)',
    }
    HC = len(rb_keep) * ROW
    YC0 = Yc + GAP_T
    ax = axmm(fig, XP, YC0, WB, HC)
    tr = ax.get_yaxis_transform()
    col_heads(fig, Yc, ((127.5, 'Pts'), (149.5, 'Unadj. exact p')), clear_mm=title_end(0.5, title_c))
    ax.axvline(0, color=INK, linewidth=0.75, zorder=1)
    sec_labels = []
    for i, row in enumerate(rb_keep):
        yc = ROW / 2.0 + i * ROW
        est, lo, hi = parse_ci(row[2])
        lbl = short_sec.get(row[0])
        if lbl is None:
            lbl = f'Gate − arm D ({row[1].lower()})'
        sec_labels.append(lbl)
        errpt(ax, est, yc, lo, hi, color=C_MAIN, filled=True, horizontal=True, marker='D', size=3.6, lw=0.85)
        ax.text(X_PTS, yc, fmt_num(est), transform=tr, fontsize=FS_NUM, color=INK, ha='right', va='center')
        ax.text(X_ADJ, yc, row[3], transform=tr, fontsize=FS_NUM, color=INK, ha='right', va='center')
        SRC.append(['7', 'c', 'secondary_contrast_pp', lbl, f'exact p {row[3]}', f'{est:.2f}', f'{lo:.2f}', f'{hi:.2f}'])
    ax.set_yticks([ROW / 2.0 + i * ROW for i in range(len(sec_labels))])
    ax.set_yticklabels([short_release(l) for l in sec_labels], fontsize=FS_TICK)
    ax.tick_params(axis='y', length=0, pad=2.0)
    ax.set_ylim(HC, 0.0)
    ax.set_xlim(-80, 82)                    # the arm-D interval reaches about -71
    ax.set_xticks([-50, 0, 50])
    ax.set_xlabel('Difference (percentage points)', fontsize=FS_AXIS, labelpad=1.2)
    ax.grid(axis='x', color=GRID, linewidth=0.5, zorder=0)

    # --- Panel d: After a withheld result (column head on the title line)
    Yd = YC0 + HC + GAP_X
    title_d = 'Agent outcomes after the gate withheld ≥1 library result'
    phead(fig, 0.5, Yd, 'd', title_d)
    col_heads(fig, Yd, ((149.5, 'W/H/I/C (total)'),), clear_mm=title_end(0.5, title_d))
    rows_g = [
        ('Library wrong, gated', tl['gate']['defective']['gate_withheld']),
        ('2nd version wrong, gated', tl['gateswap']['corrected']['gate_withheld']),
        ('Both right, gated', tl['gate']['corrected']['gate_withheld']),
    ]
    HD = len(rows_g) * ROW
    YD0 = Yd + GAP_T
    WD = 128.5 - XP
    ax = axmm(fig, XP, YD0, WD, HD)
    tr = ax.get_yaxis_transform()
    OUTC = (('wrong', C_WRONG), ('withheld', C_WITHHELD), ('invalid', C_INVALID), ('correct', C_CORRECT))
    for i, (lab, c) in enumerate(rows_g):
        yc = ROW / 2.0 + i * ROW
        assert sum(c[k] for k, _ in OUTC) == c['runs']
        lft = 0.0
        for k, col in OUTC:
            v = 100.0 * c[k] / c['runs']
            ax.barh(yc, v, left=lft, height=2.6, color=col, edgecolor='white', linewidth=0.4, zorder=2)
            if v >= 15.0:
                ax.text(lft + v / 2.0, yc, f'{v:.0f}%', ha='center', va='center', fontsize=FS_NUM,
                        color='white' if k == 'withheld' else INK, zorder=3)
            SRC.append(['7', 'd', f'post_gate_{k}_runs', lab, f'of {c["runs"]}', str(c[k]), '', '', str(c[k]), str(c['runs'])])
            lft += v
        ax.text((149.5 - XP) / WD, yc, f"{c['wrong']}/{c['withheld']}/{c['invalid']}/{c['correct']} ({c['runs']})",
                transform=tr, fontsize=FS_NUM, color=INK, ha='right', va='center')
    ax.set_yticks([ROW / 2.0 + i * ROW for i in range(len(rows_g))])
    ax.set_yticklabels([x[0] for x in rows_g], fontsize=FS_TICK)
    ax.tick_params(axis='y', length=0, pad=2.0)
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 50, 100])
    ax.set_ylim(HD, 0.0)
    ax.set_xlabel('Runs with ≥1 withheld library result (%)', fontsize=FS_AXIS, labelpad=1.0)
    ax.spines['left'].set_visible(False)

    save(fig, 'fig-pair-states')


# ==============================================================================
# FIGURE 7: Operational Trade-offs — Stop-and-Refer Replay + Assumed Beta Curves
# ==============================================================================
def fig_tradeoffs():
    _, rows10 = read_sd('data-gate-replay-a')
    SF = json.load(open(os.path.join(RES, 'shared-failure.json')))

    H_MM = 175.0
    fig = plt.figure(figsize=(W_MM * MM, H_MM * MM))
    Y_T = 4.6
    YAB, HAB = Y_T + GAP_T, 35.0
    key_kw = dict(frameon=True, facecolor='white', edgecolor='none', framealpha=1.0)   # white keys hide the grid lines

    # --- Panel a: Stop-and-refer replay: wrong, not escalated
    phead(fig, 0.5, Y_T, 'a', 'Stop-and-refer: residual wrong', 'Main logged calls', right_mm=72.1)
    tol = ['1 %', '5 %', '10 %']
    arm_st = [('A', 'o', '#64748b', False), ('B', 's', C_MAIN, False), ('C', '^', C_GUARD, False), ('D', 'D', C_WRONG, True)]
    get_r = lambda t, a: next(r for r in rows10 if r[0] == t and r[1] == a)

    ax = axmm(fig, 12.5, YAB, 59.0, HAB)
    for j, (a, mk, col, filled) in enumerate(arm_st):
        xs = [i + (j - 1.5) * 0.20 for i in range(3)]
        v = [parse_ci(get_r(t, a)[2]) for t in tol]
        ax.plot(xs, [t[0] for t in v], color=col, linewidth=0.95, alpha=0.65, zorder=2)
        for xx, (est, lo, hi) in zip(xs, v):
            errpt(ax, xx, est, lo, hi, color=col, filled=filled, marker=mk, size=4.0, lw=0.85)
            SRC.append(['8', 'a', 'replay_wrong_not_escalated_pct', f'Arm {a}', tol[int(round(xx))], f'{est:.2f}', f'{lo:.2f}', f'{hi:.2f}'])
    ax.set_xticks(range(3))
    ax.set_xticklabels(tol, fontsize=FS_TICK)
    ax.set_xlim(-0.5, 2.5)
    ax.set_ylim(-1.2, 36)
    ax.set_ylabel('Wrong & not escalated (%)', fontsize=FS_AXIS, labelpad=1.5)
    ax.set_xlabel('Disagreement tolerance', fontsize=FS_AXIS, labelpad=1.2)
    ax.grid(axis='y', color=GRID, linewidth=0.5, zorder=0)
    ax.legend(handles=[Line2D([], [], marker=mk, color=col, markerfacecolor=col if fl else 'white', lw=0.9, ms=4.0, label=f'Arm {a}')
                       for a, mk, col, fl in arm_st],
              loc='upper left', ncol=2, fontsize=FS_KEY, handlelength=1.5, handletextpad=0.3, columnspacing=0.8,
              labelspacing=0.25, borderpad=0.25, borderaxespad=0.2, **key_kw)

    # --- Panel b: Stop-and-refer replay: escalated runs
    phead(fig, 75.0, Y_T, 'b', 'Stop-and-refer: runs escalated', 'Review unobserved', right_mm=149.5)
    ax = axmm(fig, 87.0, YAB, 62.0, HAB)
    for j, (a, mk, col, filled) in enumerate(arm_st):
        def_e = [fnum(get_r(t, a)[4]) for t in tol]
        cor_e = [fnum(get_r(t, a)[7]) for t in tol]
        ax.plot(range(3), def_e, color=C_WITHHELD, linewidth=1.0 if a == 'D' else 0.75, alpha=1.0 if a == 'D' else 0.5,
                marker=mk, markersize=4.0, markerfacecolor=C_WITHHELD if a == 'D' else 'white', zorder=3)
        ax.plot(range(3), cor_e, color=C_WRONG, linewidth=1.0 if a == 'D' else 0.75, linestyle=(0, (3, 2)), alpha=1.0 if a == 'D' else 0.5,
                marker=mk, markersize=4.0, markerfacecolor=C_WRONG if a == 'D' else 'white', zorder=3)
        for ti, (de, ce) in enumerate(zip(def_e, cor_e)):
            SRC.append(['8', 'b', 'replay_escalated_defective_pct', f'Arm {a}', tol[ti], f'{de:.2f}', '', ''])
            SRC.append(['8', 'b', 'replay_escalated_corrected_pct', f'Arm {a}', tol[ti], f'{ce:.2f}', '', ''])
    for ti, t in enumerate(tol):     # range over arms A-D, in the line colours that the key explains
        defs = [fnum(get_r(t, a)[4]) for a in ARMS]
        cors = [fnum(get_r(t, a)[7]) for a in ARMS]
        ax.text(ti, max(defs) + 3.5, f'{min(defs):.0f}–{max(defs):.0f}%', ha='center', va='bottom', fontsize=FS_NOTE, color=C_WITHHELD)
        ax.text(ti, max(cors) + 4.0, f'{min(cors):.1f}–{max(cors):.1f}%' if max(cors) > 0 else '0.0%',
                ha='center', va='bottom', fontsize=FS_NOTE, color=C_WRONG)
    ax.set_xticks(range(3))
    ax.set_xticklabels(tol, fontsize=FS_TICK)
    ax.set_xlim(-0.45, 2.45)
    ax.set_ylim(-4, 108)
    ax.set_ylabel('Escalated runs (%)', fontsize=FS_AXIS, labelpad=1.5)
    ax.set_xlabel('Disagreement tolerance', fontsize=FS_AXIS, labelpad=1.2)
    ax.grid(axis='y', color=GRID, linewidth=0.5, zorder=0)
    ax.legend(handles=[
        Line2D([], [], color=C_WITHHELD, lw=1.2, marker='D', ms=3.8, label='Defective (consequential)'),
        Line2D([], [], color=C_WRONG, lw=1.2, ls=(0, (3, 2)), marker='D', ms=3.8, label='Corrected (all tasks)'),
    ], loc='center right', bbox_to_anchor=(0.995, 0.42), fontsize=FS_KEY, handlelength=1.8, handletextpad=0.4,
        labelspacing=0.3, borderpad=0.3, **key_kw)

    # --- Panel c: Assumed identical-copy sensitivity curves over beta (two plots stacked on one beta axis)
    Yc = YAB + HAB + GAP_X
    phead(fig, 0.5, Yc, 'c', 'Assumed identical-copy scenarios (not measured rates)',
          'Model: (1 − β)·d + β·c', right_mm=149.5)
    betas = [i / 50.0 for i in range(51)]
    scen_meta = [
        ('as_arm_B', 'as arm B (c = B)', C_MAIN, '-'),
        ('as_arm_A', 'as arm A (c = A)', C_GUARD, '--'),
        ('always_wrong', 'always wrong (c = 1)', C_WRONG, ':'),
    ]
    halo = dict(boxstyle='round,pad=0.12', fc='white', ec='none')     # keeps the beta values legible on the grid
    XC, WC, HC = 13.0, 112.5, 31.0
    y_top = Yc + 5.6
    GAP_C = 6.6                     # the two plots share the beta axis: only the lower one is labelled
    for idx_g, (gkey, gtitle) in enumerate([
        ('main', 'Main study (12 fams; A = 63.9 %, B = 48.6 %)'),
        ('extension', 'Extension (7 fams; A = 56.3 %, B = 42.1 %)'),
    ]):
        ax = axmm(fig, XC, y_top + idx_g * (HC + GAP_C), WC, HC)
        blk = SF[gkey]
        rA, rB, rD = 100.0 * blk['pooled_rates']['A'], 100.0 * blk['pooled_rates']['B'], 100.0 * blk['pooled_rates']['D']
        thresh20 = rA - 20.0
        # reference lines end at beta = 1; their labels sit to the right of the plot
        ax.plot([0, 1], [rB, rB], color=SPINE, linewidth=0.7, linestyle='-.', zorder=1)
        ax.text(1.015, rB + 0.8, f'Arm B ({rB:.1f}%)', fontsize=FS_NOTE, color=MUTED, ha='left', va='bottom', clip_on=False)
        ax.plot([0, 1], [thresh20, thresh20], color=C_REF, linewidth=LW_REF, linestyle=LS_REF, zorder=1)
        ax.text(1.015, thresh20 - 0.8, f'A − 20 pp ({thresh20:.1f}%)', fontsize=FS_NOTE, color=INK, ha='left', va='top',
                clip_on=False)
        for sc_key, sc_lbl, col, ls in scen_meta:
            c_val = {'as_arm_B': rB, 'as_arm_A': rA, 'always_wrong': 100.0}[sc_key]
            ys = [(1.0 - b) * rD + b * c_val for b in betas]
            ax.plot(betas, ys, color=col, linewidth=1.45, linestyle=ls, zorder=3, label=sc_lbl if idx_g == 0 else None)
            b20 = blk[sc_key]['beta_20']['estimate']
            b20_ci = blk[sc_key]['beta_20']['ci95_bootstrap']
            ax.plot([b20], [thresh20], marker='o', markersize=4.3, color=col, markeredgecolor='white', markeredgewidth=0.6, zorder=5)
            # the crossing is dropped to the beta axis and its value printed there, in the curve's colour
            ax.plot([b20, b20], [thresh20, 10.5], color=col, linewidth=0.6, linestyle=(0, (1, 1.5)), zorder=2)
            ax.text(b20, 5.6, f'β={b20:.2f}', fontsize=FS_NOTE, color=col, ha='center', va='center', bbox=halo, zorder=6)
            SRC.append(['8', 'c', 'assumed_copy_beta_20', gkey, sc_key, f'{b20:.3f}',
                        f'{b20_ci[0]:.3f}', f'{b20_ci[1]:.3f}'])
        ax.set_xlim(0, 1.0)
        ax.set_ylim(0, 102)
        ax.set_xticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
        ax.set_yticks([0, 25, 50, 75, 100])
        if idx_g == 1:
            ax.set_xlabel('Assumed copy share β (fraction of defective runs)', fontsize=FS_AXIS, labelpad=1.2)
        else:
            ax.tick_params(axis='x', labelbottom=False)
        ax.set_title(gtitle, fontsize=FS_TICK, color=INK, loc='left', pad=3)
        ax.grid(True, color=GRID, linewidth=0.45, zorder=0)
        if idx_g == 0:
            ax.legend(loc='upper left', title='Replaced runs', alignment='left', title_fontsize=FS_KEY,
                      fontsize=FS_KEY, handlelength=2.4, handletextpad=0.4, labelspacing=0.25, borderpad=0.3,
                      borderaxespad=0.3, **key_kw)
    ftext(fig, 3.0, y_top + HC + GAP_C / 2.0, 'Modelled wrong decisions (%)', fontsize=FS_AXIS, color=INK, rotation=90,
          ha='center', va='center')

    save(fig, 'fig-tradeoffs')


def main():
    fig_contrasts()
    fig_family_map()
    fig_reasoning()
    fig_rewriting()
    fig_pair_states()
    fig_tradeoffs()
    with open(os.path.join(RES, 'figure-source-paper.csv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        for row in SRC:
            w.writerow(row + [''] * (len(SRC[0]) - len(row)))
    print('wrote polished Figures 2–5, 7 and 8 (SVG, PDF, PNG) and figure-source-paper.csv to', RES)


if __name__ == '__main__':
    main()
