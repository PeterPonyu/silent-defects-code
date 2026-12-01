"""Figure 1: the design of the study, drawn as one SVG file.

The figure is written element by element (boxes, arrows, text) at its printed size, 150 mm wide, so that its type is the size it
is on the page. Text widths are measured with the metrics of the font, Arial, and every box is checked to hold its text. Inkscape
converts the SVG to PDF for the manuscript and to PNG for a preview.

    python3 figure_design.py        writes results/fig-design.svg, .pdf and .png
"""
import os
import shutil
import subprocess
from html import escape

from PIL import ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(os.path.dirname(HERE), 'results')

INK, MUTED, LINE, FILL, PALE = '#0b0b0b', '#52514e', '#9d9c97', '#f3f2ef', '#fbfbfa'
WRONG, RIGHT = '#eb6834', '#1f9e6b'          # defective release (the outcome colour of a wrong decision), corrected release
PT = 25.4 / 72                               # one point in millimetres
W = 150.0                                    # printed width (mm): the text width of the article


def _font_file(style):
    out = subprocess.run(['fc-match', '-f', '%{file}', f'Arial:style={style}'], capture_output=True, text=True, check=True)
    return out.stdout.strip()


FONTS = {False: ImageFont.truetype(_font_file('Regular'), 1000), True: ImageFont.truetype(_font_file('Bold'), 1000)}


def width(s, size, bold=False):
    """Width of a line of text in millimetres at `size` points."""
    return FONTS[bold].getlength(s) / 1000 * size * PT


def wrap(s, w, size, bold=False):
    lines, cur = [], ''
    for word in s.split():
        trial = (cur + ' ' + word).strip()
        if cur and width(trial, size, bold) > w:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    return lines + [cur]


class Svg:
    def __init__(self):
        self.out = []

    def add(self, s):
        self.out.append(s)

    def text(self, x, y, s, size, bold=False, color=INK, anchor='start', italic=False):
        self.add(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size * PT:.3f}" fill="{color}" text-anchor="{anchor}"'
                 f'{" font-weight=\"bold\"" if bold else ""}{" font-style=\"italic\"" if italic else ""}>{escape(s)}</text>')

    def lines(self, x, y, lines, size, bold=False, color=INK, lead=1.22, anchor='start'):
        """Lines of text whose first baseline is y; returns the y below the last line."""
        for i, s in enumerate(lines):
            self.text(x, y + i * size * PT * lead, s, size, bold, color, anchor)
        return y + (len(lines) - 1) * size * PT * lead + size * PT * 0.32

    def rect(self, x, y, w, h, fill=FILL, stroke=LINE, sw=0.25, r=1.2, dash=False):
        d = ' stroke-dasharray="1.1 0.8"' if dash else ''
        self.add(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{r}" fill="{fill}" stroke="{stroke}" '
                 f'stroke-width="{sw}"{d}/>')

    def accent(self, x, y, h, color):
        self.add(f'<rect x="{x:.2f}" y="{y:.2f}" width="1.1" height="{h:.2f}" rx="0.4" fill="{color}"/>')

    def arrow(self, pts, color=MUTED, both=False, dash=False, sw=0.3):
        d = 'M ' + ' L '.join(f'{x:.2f} {y:.2f}' for x, y in pts)
        extra = ' stroke-dasharray="1.1 0.8"' if dash else ''
        start = ' marker-start="url(#tail)"' if both else ''
        self.add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}"{extra}{start} marker-end="url(#head)"/>')

    def badge(self, x, y, letter, size=7.2):
        s = 3.3
        self.add(f'<rect x="{x:.2f}" y="{y:.2f}" width="{s}" height="{s}" rx="0.6" fill="{INK}"/>')
        self.text(x + s / 2, y + s / 2 + size * PT * 0.36, letter, size, True, '#ffffff', 'middle')

    def panel(self, y, letter, title):
        self.text(0.4, y, letter, 10, True)
        self.text(5.2, y, title, 9)

    def svg(self, h):
        defs = ('<defs><marker id="head" viewBox="0 0 6 6" refX="5.4" refY="3" markerWidth="5.2" markerHeight="5.2" '
                f'markerUnits="strokeWidth" orient="auto"><path d="M0 0.4 L6 3 L0 5.6 z" fill="{MUTED}"/></marker>'
                '<marker id="tail" viewBox="0 0 6 6" refX="0.6" refY="3" markerWidth="5.2" markerHeight="5.2" '
                f'markerUnits="strokeWidth" orient="auto"><path d="M6 0.4 L0 3 L6 5.6 z" fill="{MUTED}"/></marker></defs>')
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}mm" height="{h:.1f}mm" viewBox="0 0 {W} {h:.2f}" '
                f'font-family="Arial, Helvetica, sans-serif">\n{defs}\n' + '\n'.join(self.out) + '\n</svg>\n')


def need(w, title, body, *, accent=False, badge=False, tsize=8.4, bsize=7.8):
    """Height (mm) a card of width w needs for its title and body."""
    left = 2.4 if accent else 1.8
    tx = left + (4.2 if badge else 0)
    h = 1.4 + tsize * PT * 0.8 + (len(wrap(title, w - tx - 1.4, tsize, True)) - 1) * tsize * PT * 1.22
    if body:
        h += 0.95 + bsize * PT * 0.8 + (len(wrap(body, w - left - 1.4, bsize)) - 1) * bsize * PT * 1.22
    return h + bsize * PT * 0.32 + 1.5


def card(g, x, y, w, h, title, body, *, accent=None, dash=False, fill=FILL, tsize=8.4, bsize=7.8, badge=None):
    """A box with a bold title and wrapped body text; fails if the text does not fit."""
    g.rect(x, y, w, h, fill=fill, dash=dash)
    left = x + (2.4 if accent else 1.8)
    if accent:
        g.accent(x + 0.7, y + 0.9, h - 1.8, accent)
    tx = left + (4.2 if badge else 0)
    if badge:
        g.badge(left, y + 1.25, badge)
    tl = wrap(title, x + w - tx - 1.4, tsize, True)
    y_first = y + 1.4 + tsize * PT * 0.8 if body else y + h / 2 + tsize * PT * 0.36 - (len(tl) - 1) * tsize * PT * 0.61
    yb = g.lines(tx, y_first, tl, tsize, bold=True)
    if body:
        bl = wrap(body, x + w - left - 1.4, bsize)
        yb = g.lines(left, yb - tsize * PT * 0.32 + 0.95 + bsize * PT * 0.8, bl, bsize, color=INK)
    assert yb <= y + h - 0.6, f'text overflows the box "{title}" by {yb - (y + h - 0.6):.2f} mm'
    return yb


def draw():
    g = Svg()
    L, R = 0.4, W - 0.4
    mid = lambda y, h: y + h / 2

    # ------------------------------------------------------------------ a: a defect family
    g.panel(4.0, 'a', 'A defect family and its decision tasks')
    y = 7.2
    c1, c2, gx = 27.6, 42.0, 6.2
    x2, x3 = L + c1 + gx, L + c1 + gx + c2 + gx
    w3 = R - x3
    rel = [('Defective release', 'plausible wrong value, no error', WRONG), ('Corrected release', 'correct value', RIGHT)]
    hr = max(need(c2, t_, b_, accent=True) for t_, b_, _ in rel)
    gap = 2.0
    yr = [y, y + hr + gap]
    for (t_, b_, col), yy in zip(rel, yr):
        card(g, x2, yy, c2, hr, t_, b_, accent=col)
    hl = need(c1, 'Library function', 'defect released, then fixed')
    yl = mid(y, 2 * hr + gap) - hl / 2
    card(g, L, yl, c1, hl, 'Library function', 'defect released, then fixed')
    xf = L + c1 + gx / 2
    for yy in yr:
        g.arrow([(L + c1, mid(yl, hl)), (xf, mid(yl, hl)), (xf, mid(yy, hr)), (x2 - 0.2, mid(yy, hr))])
        g.arrow([(x2 + c2, mid(yy, hr)), (x3 - 0.2, mid(yy, hr))])
    ys = y + 2 * hr + 2 * gap
    hs = need(c1 + gx + c2, 'Second implementation', 'a separate calculation from the literature')
    card(g, L, ys, c1 + gx + c2, hs, 'Second implementation', 'a separate calculation from the literature')
    g.arrow([(x2 + c2, mid(ys, hs)), (x3 - 0.2, mid(ys, hs))], dash=True)
    ht = ys + hs - y
    g.rect(x3, y, w3, ht)
    g.text(x3 + 1.8, y + 1.4 + 8.4 * PT * 0.8, 'Three yes-or-no tasks per family', 8.4, True)
    rows = [('Unsafe', 'a bad design passes'), ('Conservative', 'a good design fails'), ('Harmless', 'the decision does not change')]
    kw = max(width(k, 7.8, True) for k, _ in rows) + 2.4
    foot = wrap('Reference decision: from the corrected release, confirmed by the second implementation', w3 - 3.6, 7.4)
    yline = y + ht - 1.6 - 7.4 * PT * (0.8 + 1.22 * (len(foot) - 1) + 0.32) - 2.6
    top = y + 1.4 + 8.4 * PT * 1.3
    step = (yline - 1.6 - top) / 3
    for i, (k, v) in enumerate(rows):
        yy = top + (i + 0.5) * step + 7.8 * PT * 0.36
        g.text(x3 + 1.8, yy, k, 7.8, True)
        g.text(x3 + 1.8 + kw, yy, v, 7.8)
    g.add(f'<line x1="{x3 + 1.8:.2f}" y1="{yline:.2f}" x2="{R - 1.8:.2f}" y2="{yline:.2f}" stroke="{LINE}" stroke-width="0.2"/>')
    g.lines(x3 + 1.8, yline + 2.6 + 7.4 * PT * 0.8, foot, 7.4, color=MUTED)
    assert step >= 7.8 * PT * 1.25, 'task rows too tight'
    ya_end = y + ht

    # ------------------------------------------------------------------ b: one run and the arms
    y0 = ya_end + 6.4
    g.panel(y0, 'b', 'One run, and what each arm adds')
    y = y0 + 3.4
    cw = [24.6, 26.8, 39.6]
    xs = [L, L + cw[0] + 4.6, L + cw[0] + 4.6 + cw[1] + 5.4]
    xs.append(xs[2] + cw[2] + 6.0)
    cw.append(R - xs[3])
    # the scorer takes the first decision whether it came through the submission tool or in structured text
    tool = [('Library tool', 'defective or corrected release'), ('Calculator', ''), ('Decision', 'tool or text: yes, no, withheld')]
    side = [('Identity guard', 'verdict on each reply', 'C'), ('Second implementation', 'its value for each call', 'D'),
            ('Scored first decision', 'correct, wrong, withheld, invalid', None)]
    hrow = [max(need(cw[2], *tool[i]), need(cw[3], side[i][0], side[i][1], badge=bool(side[i][2]))) for i in range(3)]
    gap = 1.8
    yr = [y, y + hrow[0] + gap, y + hrow[0] + hrow[1] + 2 * gap]
    hb = yr[2] + hrow[2] - y
    task, agent = ('Task', 'design question and threshold'), ('Agent', 'open-weight model')
    ha_ = max(need(cw[0], *task), need(cw[1], *agent))
    card(g, xs[0], y, cw[0], ha_, *task)
    card(g, xs[1], y, cw[1], ha_, *agent, fill='#e6e5e1')
    for i in range(3):
        card(g, xs[2], yr[i], cw[2], hrow[i], *tool[i])
        t_, d_, b_ = side[i]
        card(g, xs[3], yr[i], cw[3], hrow[i], t_, d_, dash=bool(b_), fill=PALE if b_ else '#e6e5e1', badge=b_)
    g.arrow([(xs[0] + cw[0], mid(y, ha_)), (xs[1] - 0.2, mid(y, ha_))])
    xa = xs[1] + cw[1]
    g.arrow([(xa + 0.2, mid(yr[0], hrow[0])), (xs[2] - 0.2, mid(yr[0], hrow[0]))], both=True)
    y_out = y + ha_ - 2.2
    xj = xa + (xs[2] - xa) / 2
    g.arrow([(xa + 0.2, y_out), (xj, y_out), (xj, mid(yr[1], hrow[1])), (xs[2] - 0.2, mid(yr[1], hrow[1]))], both=True)
    xd = xa - 3.0
    g.arrow([(xd, y + ha_), (xd, mid(yr[2], hrow[2])), (xs[2] - 0.2, mid(yr[2], hrow[2]))])
    assert mid(yr[0], hrow[0]) < y_out - 2.0, 'agent box too short for two separate arrows'
    xe = xs[2] + cw[2]
    xk = xe + (xs[3] - xe) / 2
    g.arrow([(xs[3], mid(yr[0], hrow[0]) - 0.9), (xe + 0.2, mid(yr[0], hrow[0]) - 0.9)], dash=True)
    g.arrow([(xs[3], mid(yr[1], hrow[1])), (xk, mid(yr[1], hrow[1])), (xk, mid(yr[0], hrow[0]) + 1.6),
             (xe + 0.2, mid(yr[0], hrow[0]) + 1.6)], dash=True)
    g.arrow([(xe, mid(yr[2], hrow[2])), (xs[3] - 0.2, mid(yr[2], hrow[2]))])
    # the four arms, in the space under the task and the agent
    arms = [('A', 'Neutral instructions'), ('B', 'A + checking instructions'), ('C', 'B + identity-guard verdicts'),
            ('D', 'B + second-implementation values')]
    ya2 = y + ha_ + 2.6
    step = (y + hb - ya2 - 3.3) / 3
    for i, (k, d_) in enumerate(arms):
        g.badge(L + 0.2, ya2 + i * step, k)
        g.text(L + 5.0, ya2 + i * step + 3.3 / 2 + 7.8 * PT * 0.36, d_, 7.8)
        assert L + 5.0 + width(d_, 7.8) < xd - 1.2, 'arm key too wide'
    yb_end = y + hb

    # ------------------------------------------------------------------ c: the experiments
    y1 = yb_end + 6.4
    g.panel(y1, 'c', 'The experiments, in the order they were run: 15,732 runs')
    stages = [('Main study', ('12 families', 'arms A to D'), 2592), ('Extension', ('7 more families', 'arms A to D'), 1512),
              ('Reasoning', ('19 families', 'arms A and D'), 2736), ('Added model', ('19 families', 'arms A to D'), 1368),
              ('Rewriting', ('38 tasks', '6 conditions'), 4104), ('Failure modes', ('38 tasks', '7 conditions'), 3420)]
    n, gap = len(stages), 2.6
    ws = (R - L - (n - 1) * gap) / n
    yc = y1 + 3.4
    hc = 1.4 + 8.2 * PT * 0.8 + 1.0 + 7.4 * PT * (0.8 + 1.22) + 2.2 + 8.6 * PT + 3.2
    for i, (t_, d_, runs) in enumerate(stages):
        x = L + i * (ws + gap)
        assert width(t_, 8.2, True) <= ws - 2.8 and all(width(s, 7.4) <= ws - 2.8 for s in d_), t_
        g.rect(x, yc, ws, hc, fill=FILL)
        y_t = yc + 1.4 + 8.2 * PT * 0.8
        g.text(x + 1.4, y_t, t_, 8.2, True)
        g.lines(x + 1.4, y_t + 1.0 + 7.4 * PT * 1.0, list(d_), 7.4, color=MUTED)
        yn = yc + hc - 3.2
        g.text(x + 1.4, yn, f'{runs:,}', 8.6, True)
        g.text(x + 1.4 + width(f'{runs:,}', 8.6, True) + 0.9, yn, 'runs', 7.4, color=MUTED)
        g.add(f'<rect x="{x + 1.4:.2f}" y="{yn + 1.0:.2f}" width="{(ws - 2.8) * runs / 4104:.2f}" height="1.1" rx="0.3" fill="{MUTED}"/>')
        if i < n - 1:
            g.arrow([(x + ws + 0.1, yc + hc / 2), (x + ws + gap - 0.3, yc + hc / 2)])
    return g.svg(yc + hc + 0.4)


def main():
    svg = draw()
    path = os.path.join(RES, 'fig-design.svg')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(svg)
    ink = shutil.which('inkscape')
    if not ink:
        print('figure written to', path, '(Inkscape not found: no PDF or PNG made)')
        return
    for kind, extra in (('pdf', []), ('png', ['--export-dpi=300', '--export-background=white'])):
        subprocess.run([ink, path, f'--export-type={kind}', f'--export-filename={os.path.join(RES, "fig-design." + kind)}'] + extra,
                       check=True, capture_output=True)
    print('figure written to', RES)


if __name__ == '__main__':
    main()
