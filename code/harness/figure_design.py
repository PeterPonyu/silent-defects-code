"""Figure 1 of the article: the study design (defect families and tasks; one run and the four arms; the experiments).
A drawing, not an analysis: it reads no data. The run counts are those of the run manifests (2,592; 1,512; 2,736; 1,368; 4,104;
3,420). Same typeface and palette as figures.py. Positions are in millimetres from the top-left corner of a 118 mm wide drawing,
so that at the width of the text block its type prints at about 8 to 9 pt.
Writes results/fig-design.(pdf|png)."""
import os
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle
from figures import INK, MUTED          # also sets Arial and the common rcParams

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(os.path.dirname(HERE), 'results')
W, H = 118.0, 121.5
M = 0.8                                    # margin around the drawing, mm
FILL, EDGE = '#f4f3ef', '#8d8c86'
DEFECT, CORRECT, ACCENT = '#eb6834', '#1baf7a', '#2a78d6'
FT, FB = 7.2, 6.5                          # title and body type, pt
LT, LB = 2.95, 2.7                         # their line spacing, mm
PAD = 1.35


def Y(y):
    return H - y


def box(ax, x, y, w, h, title, lines=(), fc=FILL, bar=None, dashed=False, badge=None):
    """Rounded box with its top-left corner at (x, y): a bold title and body lines. `bar` draws a coloured strip on the left edge,
    `dashed` a dashed outline (present in some arms only), `badge` a filled square with a white letter before the title."""
    ax.add_patch(FancyBboxPatch((x, Y(y + h)), w, h, boxstyle='round,pad=0,rounding_size=1.0', facecolor=fc, edgecolor=EDGE,
                                linewidth=0.7, linestyle=(0, (3, 2)) if dashed else '-', zorder=2))
    left = x + PAD
    if bar:
        ax.add_patch(Rectangle((x + 0.35, Y(y + h - 0.9)), 1.0, h - 1.8, facecolor=bar, edgecolor='none', zorder=3))
        left += 1.2
    ty = y + PAD
    tx = left
    if badge:
        ax.add_patch(FancyBboxPatch((left, Y(ty + 3.1)), 3.1, 3.1, boxstyle='round,pad=0,rounding_size=0.6', facecolor=INK,
                                    edgecolor='none', zorder=3))
        ax.text(left + 1.55, Y(ty + 1.55), badge, fontsize=6.6, fontweight='bold', color='white', va='center', ha='center', zorder=4)
        tx = left + 4.2
    titles = title.split('\n') if title else []
    for k, s in enumerate(titles):
        ax.text(tx, Y(ty + k * LT), s, fontsize=FT, fontweight='bold', color=INK, va='top', ha='left', zorder=4)
    ty += len(titles) * LT + (0.35 if titles else 0)
    for k, s in enumerate(lines):
        ax.text(left, Y(ty + k * LB), s, fontsize=FB, color=INK, va='top', ha='left', zorder=4)


def arrow(ax, p, q, both=False):
    ax.add_patch(FancyArrowPatch((p[0], Y(p[1])), (q[0], Y(q[1])), arrowstyle='<|-|>' if both else '-|>', mutation_scale=6,
                                 linewidth=0.8, color=MUTED, shrinkA=0, shrinkB=0, zorder=1))


def panel(ax, letter, title, y):
    ax.text(0.0, Y(y), letter, fontsize=9, fontweight='bold', color=INK, va='top', ha='left')
    ax.text(4.6, Y(y + 0.25), title, fontsize=7.6, color=INK, va='top', ha='left')


def main():
    fig = plt.figure(figsize=((W + 2 * M) / 25.4, (H + 2 * M) / 25.4))
    ax = fig.add_axes((0.0, 0.0, 1.0, 1.0))
    ax.set_xlim(-M, W + M)
    ax.set_ylim(-M, H + M)
    ax.axis('off')

    # ------------------------------------------------------------------ a: a defect family and its tasks
    panel(ax, 'a', 'A defect family and its decision tasks', 0)
    top, h = 5.5, 17.0
    box(ax, 0, top, 22, h, 'Released\nlibrary', ['public function', 'with a defect', 'fixed later'])
    box(ax, 25.5, top, 27.5, 8.0, 'Defective release', ['wrong value, no error'], bar=DEFECT)
    box(ax, 25.5, top + 9.0, 27.5, 8.0, 'Corrected release', ['correct value'], bar=CORRECT)
    arrow(ax, (22, top + 6.5), (25.5, top + 4.0))
    arrow(ax, (22, top + 10.5), (25.5, top + 13.0))
    box(ax, 56.5, top, 38, h, 'Three decision tasks', ['with the defective release:', 'unsafe: bad design passes',
                                                       'conservative: good one fails', 'harmless: no change'])
    arrow(ax, (53, top + 4.0), (56.5, top + 6.5))
    arrow(ax, (53, top + 13.0), (56.5, top + 10.5))
    box(ax, 98, top, 20, h, 'Second\nversion', ['independent;', 'confirms the', 'reference'])
    arrow(ax, (98, top + h / 2), (94.5, top + h / 2))

    # ------------------------------------------------------------------ b: one run, and what each arm adds
    panel(ax, 'b', 'One run, and what each arm adds', 26.5)
    t = 32.0
    box(ax, 0, t + 1.5, 20, 15.0, 'Task', ['situation,', 'threshold,', 'yes or no'])
    box(ax, 23.5, t + 3.0, 19.5, 12.0, 'Agent', ['open-weight', 'model'], fc='#e9e8e2')
    arrow(ax, (20, t + 9.0), (23.5, t + 9.0))
    box(ax, 46.5, t, 25.5, 8.0, 'Library tool', ['either release'], bar=ACCENT)
    box(ax, 46.5, t + 9.5, 25.5, 5.8, 'Calculator')
    box(ax, 46.5, t + 16.8, 25.5, 5.8, 'Submission')
    arrow(ax, (43, t + 6.0), (46.5, t + 4.0), both=True)
    arrow(ax, (43, t + 9.0), (46.5, t + 12.4), both=True)
    arrow(ax, (43, t + 12.0), (46.5, t + 19.7))
    box(ax, 75.5, t - 1.0, 42.5, 8.0, 'Identity guard (arm C)', ['verdict on each reply'], fc='white', dashed=True)
    box(ax, 75.5, t + 8.0, 42.5, 8.0, 'Second version (arm D)', ['its values for each request'], fc='white', dashed=True)
    arrow(ax, (75.5, t + 3.0), (72, t + 3.0))
    arrow(ax, (75.5, t + 12.0), (72, t + 5.5))
    box(ax, 75.5, t + 17.3, 42.5, 11.5, 'Scored decision', ['correct, wrong (flagged or not),', 'withheld or invalid'])
    arrow(ax, (72, t + 19.7), (75.5, t + 19.7))
    arms = [('A', 'Neutral', ['base instructions']), ('B', 'Checking', ['A + checks on every', 'library value']),
            ('C', 'Guard', ['B + verdict of an', 'identity guard']), ('D', 'Second version', ['B + values of an', 'independent version'])]
    for k, (letter, title, lines) in enumerate(arms):
        box(ax, k * 30.0, t + 31.5, 28.0, 12.0, title, lines, fc='white', badge=letter)

    # ------------------------------------------------------------------ c: the experiments and their runs
    panel(ax, 'c', 'The experiments, in the order they were run', 79.5)
    rows = [('Main study', '12 families, arms A to D', 2592), ('Extension', '7 families, arms A to D', 1512),
            ('Reasoning settings', '19 families, arms A and D', 2736), ('Added model', '19 families, arms A to D', 1368),
            ('Rewriting', '38 tasks, six conditions', 4104), ('Failure modes', '38 tasks, seven conditions', 3420)]
    x0, x1, top, step = 52.0, 104.0, 86.0, 5.75
    for k, (name, what, n) in enumerate(rows):
        yc = top + k * step + step / 2
        ax.text(0.0, Y(yc), name, fontsize=FB, fontweight='bold', color=INK, va='center', ha='left')
        ax.text(22.5, Y(yc), what, fontsize=FB, color=INK, va='center', ha='left')
        xe = x0 + (x1 - x0) * n / 4500
        ax.add_patch(Rectangle((x0, Y(yc + 1.8)), xe - x0, 3.6, facecolor='#8d8c86', edgecolor='none', zorder=2))
        ax.text(xe + 1.0, Y(yc), f'{n:,}', fontsize=FB, color=INK, va='center', ha='left')
    ax.plot([x0, x0], [Y(top), Y(top + 6 * step)], color=INK, linewidth=0.7)
    ax.text(x0 + 1.0, Y(top - 0.6), 'Runs', fontsize=FB, color=MUTED, va='bottom', ha='left')
    for e in ('pdf', 'png'):
        fig.savefig(os.path.join(RES, f'fig-design.{e}'), dpi=300)
    plt.close(fig)
    print('figure written to', RES)


if __name__ == '__main__':
    main()
