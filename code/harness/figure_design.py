"""Figure 1: paired defect-family design, one agent run with the four control arms, and the seven experiments.

Written element by element as a single SVG at the exact 150 mm print width (Elsevier RESS A4 text width). Every text
item, shape and node outline is registered with its extent, measured from the Arial font metrics through Pillow, and
draw() fails if any text is set below 7 pt, collides with other text or a drawn shape, crosses a node outline, or leaves
the canvas. Inkscape converts the SVG to vector PDF (for XeLaTeX) and 300-DPI PNG (for visual inspection).

    python3 figure_design.py        writes results/fig-design.svg, .pdf and .png
"""
import os
import shutil
import subprocess
from html import escape

from PIL import ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(os.path.dirname(HERE), 'results')

# Palette shared with Figures 2-10
INK = '#1a2433'
MUTED = '#4b5563'
LINE = '#64748b'      # arrows, threshold, brackets (slate)
EDGE = '#94a3b8'      # node outlines (light slate)
FAINT = '#cbd5e1'     # number-line axes, unused candidates
NAVY = '#1e3a5f'
TEAL = '#0f8a6e'
CORAL = '#d94826'
AMBER = '#d97706'
COBALT = '#2563eb'
SLATE = '#64748b'
SAGE = '#cde7de'      # 'correct' in the stacked bars of Figures 6 and 9
WHITE = '#ffffff'

PT = 25.4 / 72.0      # 1 pt in mm
W = 150.0             # exact printed width (mm)
H_MAX = 177.0         # tallest figure that still prints at scale 1 (0.75 x 237 mm text height)
MIN_PT = 7.0          # smallest text size allowed at print size
L, R = 0.6, W - 0.6   # left and right margins of the drawing

# Text sizes (pt at print size; the figure prints at scale 1). Only the panel letters are bold.
FS_LETTER = 10.5      # panel letters, bold
FS_TITLE = 8.5        # panel titles
FS_LABEL = 8.0        # node labels, task classes, experiment names
FS_SMALL = 7.5        # secondary labels
FS_NOTE = 7.0         # notes, figure references, letters on the arm chips

SW = 0.25             # node outlines and axes (mm)
SW_ARROW = 0.3        # arrows (mm)
CLEAR = 0.3           # minimum gap between a text item and any other element (mm)
PAD = 0.35            # minimum gap between a text item and the outline of the node that holds it (mm)


def _font_file(style):
    out = subprocess.run(['fc-match', '-f', '%{file}', f'Arial:style={style}'],
                         capture_output=True, text=True, check=True)
    return out.stdout.strip()


FONTS = {
    False: ImageFont.truetype(_font_file('Regular'), 1000),
    True: ImageFont.truetype(_font_file('Bold'), 1000),
}


def width(s, size, bold=False):
    """Advance width (mm) of the string s set in Arial at `size` pt."""
    return FONTS[bold].getlength(s) / 1000.0 * size * PT


def cap(size):
    """Arial cap height (mm) at `size` pt."""
    return 0.716 * size * PT


def lead(size):
    """Baseline-to-baseline distance (mm) for stacked lines at `size` pt."""
    return 1.18 * size * PT


def fmt(n):
    return f'{n:,}'


class Svg:
    def __init__(self):
        self.out = []
        self.texts = []     # (box, string)
        self.marks = []     # (box, name, tag): drawn shapes that text must keep clear of
        self.frames = []    # (box, name, pad): node outlines; text sits wholly inside one (at least pad from the
                            # outline) or wholly outside it

    def add(self, s):
        self.out.append(s)

    def mark(self, box, name, tag=None):
        self.marks.append((box, name, tag))

    # ------------------------------------------------------------------ text
    def text(self, x, y, s, size, color=INK, anchor='start', bold=False, allow=()):
        """Set s with its baseline at y. Returns the x at which the text ends."""
        assert size >= MIN_PT, f'text "{s}" set at {size} pt (minimum {MIN_PT} pt)'
        adv = width(s, size, bold)
        x0 = x - {'start': 0.0, 'middle': adv / 2.0, 'end': adv}[anchor]
        _, top, _, bottom = FONTS[bold].getbbox(s, anchor='ls')
        k = size * PT / 1000.0
        self.texts.append(((x0, y + top * k, x0 + adv, y + bottom * k), s, frozenset(allow)))
        weight = ' font-weight="bold"' if bold else ''
        self.add(f'<text x="{x0:.3f}" y="{y:.3f}" font-size="{size * PT:.3f}" fill="{color}"{weight}>'
                 f'{escape(s)}</text>')
        return x0 + adv

    def stack(self, x, y, lines, size, color=INK, anchor='start'):
        """Lines set downwards from the first baseline y. Returns the last baseline."""
        for i, s in enumerate(lines):
            self.text(x, y + i * lead(size), s, size, color, anchor)
        return y + (len(lines) - 1) * lead(size)

    # ---------------------------------------------------------------- shapes
    def rect(self, x, y, w, h, fill='none', stroke='none', sw=0.0, r=0.0, kind='mark', name='box', tag=None, pad=PAD):
        st = f' stroke="{stroke}" stroke-width="{sw}"' if stroke != 'none' else ''
        self.add(f'<rect x="{x:.3f}" y="{y:.3f}" width="{w:.3f}" height="{h:.3f}" rx="{r}" fill="{fill}"{st}/>')
        e = sw / 2.0
        box = (x - e, y - e, x + w + e, y + h + e)
        if kind == 'frame':
            self.frames.append((box, name, pad))
        else:
            self.mark(box, name, tag)

    def node(self, x, y, w, h, name):
        """A process node: thin light-slate outline on white, no fill tint."""
        self.rect(x, y, w, h, fill=WHITE, stroke=EDGE, sw=SW, r=1.0, kind='frame', name=name)

    def circle(self, cx, cy, r, fill='none', stroke='none', sw=0.0, name='marker', tag=None):
        st = f' stroke="{stroke}" stroke-width="{sw}"' if stroke != 'none' else ''
        self.add(f'<circle cx="{cx:.3f}" cy="{cy:.3f}" r="{r:.3f}" fill="{fill}"{st}/>')
        e = r + sw / 2.0
        self.mark((cx - e, cy - e, cx + e, cy + e), name, tag)

    def diamond(self, cx, cy, r, fill, name='diamond', tag=None):
        pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
        self.polygon(pts, fill, name, tag)

    def polygon(self, pts, fill, name='polygon', tag=None):
        d = ' '.join(f'{x:.3f},{y:.3f}' for x, y in pts)
        self.add(f'<polygon points="{d}" fill="{fill}"/>')
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        self.mark((min(xs), min(ys), max(xs), max(ys)), name, tag)

    def polyline(self, pts, color=LINE, sw=SW, name='line', tag=None):
        d = 'M ' + ' L '.join(f'{x:.3f} {y:.3f}' for x, y in pts)
        self.add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}" '
                 f'stroke-linejoin="round" stroke-linecap="butt"/>')
        e = sw / 2.0
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            self.mark((min(x1, x2) - e, min(y1, y2) - e, max(x1, x2) + e, max(y1, y2) + e), name, tag)

    def arrow(self, pts, color=LINE, sw=SW_ARROW, both=False, name='arrow', tag=None, head=1.25, half=0.55):
        """Polyline with a filled arrowhead whose tip sits exactly on the last point (and the first, if both)."""
        pts = list(pts)

        def head_at(tip, prev):
            dx, dy = tip[0] - prev[0], tip[1] - prev[1]
            n = (dx * dx + dy * dy) ** 0.5
            ux, uy = dx / n, dy / n
            bx, by = tip[0] - ux * head, tip[1] - uy * head
            self.polygon([tip, (bx - uy * half, by + ux * half), (bx + uy * half, by - ux * half)], color, name, tag)
            return bx + ux * 0.1, by + uy * 0.1

        end = head_at(pts[-1], pts[-2])
        shaft = pts[:-1] + [end]
        if both:
            shaft[0] = head_at(pts[0], pts[1])
        self.polyline(shaft, color, sw, name, tag)

    def header(self, y, letter, title, note=None):
        self.text(L, y, letter, FS_LETTER, INK, bold=True)
        end = self.text(L + 4.8, y, title, FS_TITLE, INK)
        if note:
            assert end + 3.0 <= R - width(note, FS_SMALL), f'panel {letter}: title collides with its note'
            self.text(R, y, note, FS_SMALL, MUTED, 'end')

    # ---------------------------------------------------------------- checks
    def check(self, h):
        def hit(a, b, gap):
            return a[0] < b[2] + gap and b[0] < a[2] + gap and a[1] < b[3] + gap and b[1] < a[3] + gap

        def within(a, b, pad):
            return a[0] >= b[0] + pad and a[2] <= b[2] - pad and a[1] >= b[1] + pad and a[3] <= b[3] - pad

        canvas = (0.0, 0.0, W, h)
        for box, s, _ in self.texts:
            assert within(box, canvas, 0.0), f'text "{s}" leaves the canvas'
        for box, s, _ in self.marks:
            assert within(box, canvas, -1e-6), f'{s} leaves the canvas'
        for box, s, _ in self.frames:
            assert within(box, canvas, -1e-6), f'{s} leaves the canvas'
        for i, (a, sa, _) in enumerate(self.texts):
            for b, sb, _ in self.texts[i + 1:]:
                assert not hit(a, b, CLEAR), f'text "{sa}" collides with text "{sb}"'
        for a, sa, allow in self.texts:
            for b, sb, tag in self.marks:
                assert tag in allow or not hit(a, b, CLEAR), f'text "{sa}" collides with {sb}'
            for b, sb, pad in self.frames:
                assert within(a, b, pad) or not hit(a, b, CLEAR), f'text "{sa}" crosses the outline of {sb}'
        for i, (a, sa, _) in enumerate(self.frames):
            for b, sb, _ in self.frames[i + 1:]:
                assert not hit(a, b, 0.0) or within(a, b, 0.0) or within(b, a, 0.0), f'{sa} overlaps {sb}'

    def svg(self, h):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}mm" height="{h:.2f}mm" '
                f'viewBox="0 0 {W} {h:.3f}" font-family="Arial, Helvetica, sans-serif">\n'
                f'<rect x="0" y="0" width="{W}" height="{h:.3f}" fill="{WHITE}"/>\n'
                + '\n'.join(self.out) + '\n</svg>\n')


# Markers shared by panels a and b
R_MK = 0.95           # marker radius (mm)


def m_defective(g, cx, cy, tag=None):
    g.circle(cx, cy, R_MK - 0.14, fill=WHITE, stroke=CORAL, sw=0.28, name='defective marker', tag=tag)


def m_corrected(g, cx, cy, tag=None):
    g.circle(cx, cy, R_MK, fill=TEAL, name='corrected marker', tag=tag)


def m_second(g, cx, cy, tag=None):
    g.diamond(cx, cy, R_MK + 0.2, NAVY, name='second-implementation marker', tag=tag)


# ============================================================================ panel a
def panel_a(g, y0):
    g.header(y0, 'a', 'Paired defect families and their decision tasks', '19 families, 13 Python libraries, 57 tasks')
    top = y0 + 3.6

    # ---- corpus: 41 screened candidates as units; the 19 kept families in the main (navy) and extension (teal) colours
    n_text = len(g.texts)
    yl = top + 2.6
    g.text(L, yl, '41 screened candidates', FS_SMALL, INK)
    pitch, u = 1.45, 1.15
    yu = yl + 1.5
    for i in range(41):
        x = L + i * pitch
        if i < 19:
            g.rect(x, yu, u, u, fill=NAVY if i < 12 else TEAL, r=0.15, name='family unit')
        else:
            g.rect(x + 0.08, yu + 0.08, u - 0.16, u - 0.16, fill='none', stroke=FAINT, sw=0.22, r=0.15,
                   name='candidate unit')
    x_units_end = L + 40 * pitch + u
    yb = yu + u + 3.0
    g.text(L, yb, '12 main', FS_SMALL, INK)
    g.text(L + 12 * pitch, yb, '7 extension', FS_SMALL, INK)

    # ---- the release pair and the second implementation (also the key to the number lines)
    ys = yb + 5.2
    step = 4.5
    xm, xt = L + R_MK + 0.1, L + 3.4
    m_defective(g, xm, ys)
    e = g.text(xt, ys + cap(FS_LABEL) / 2.0, 'defective PyPI release', FS_LABEL)
    g.text(e + 1.6, ys + cap(FS_LABEL) / 2.0, 'silent wrong value', FS_NOTE, MUTED)
    g.arrow([(xm, ys + R_MK + 0.3), (xm, ys + step - R_MK - 0.3)], color=LINE, sw=0.25, head=0.9, half=0.42,
            name='fix arrow')
    m_corrected(g, xm, ys + step)
    g.text(xt, ys + step + cap(FS_LABEL) / 2.0, 'corrected successor', FS_LABEL)
    m_second(g, xm, ys + 2 * step)
    e = g.text(xt, ys + 2 * step + cap(FS_LABEL) / 2.0, '2nd implementation', FS_LABEL)
    g.text(e + 1.6, ys + 2 * step + cap(FS_LABEL) / 2.0, 'standards, handbooks', FS_NOTE, MUTED)
    left_end = max(x_units_end, max(b[2] for b, *_ in g.texts[n_text:]))
    bottom_left = ys + 2 * step + R_MK + 0.2

    # ---- three task classes on number lines: threshold, corrected value (filled), defective value (open)
    note = '38 consequential'
    x_note = R - width(note, FS_NOTE)
    x_br = x_note - 1.3
    ref_head = 'reference'
    x_ref = x_br - 2.4 - width(ref_head, FS_NOTE) / 2.0
    xa1 = x_ref - width(ref_head, FS_NOTE) / 2.0 - 2.6
    x_lab = left_end + 4.0 + width('Conservative', FS_LABEL)
    xa0 = x_lab + 2.2
    xth = (xa0 + xa1) / 2.0
    half = (xa1 - xa0) / 2.0
    assert half >= 14.0, f'number lines too short ({2 * half:.1f} mm)'

    yh = top + 2.6                       # header baseline
    y_end = bottom_left - 0.4            # the threshold line ends level with the key on the left
    rows = [yh + 5.2, (yh + 5.2 + y_end - 2.6) / 2.0, y_end - 2.6]
    assert rows[1] - rows[0] >= 5.0, 'number lines too close together'
    g.text(xa0, yh, 'fail', FS_NOTE, MUTED)
    g.text(xa1, yh, 'pass', FS_NOTE, MUTED, 'end')
    g.text(xth, yh, 'threshold', FS_NOTE, MUTED, 'middle')
    g.text(x_ref, yh, ref_head, FS_NOTE, MUTED, 'middle')
    g.polyline([(xth, yh + 1.0), (xth, y_end)], color=LINE, sw=0.3, name='threshold')

    near, far = 0.42 * half, 0.80 * half
    classes = [
        # label, corrected x, defective x, second-implementation side, reference answer
        ('Unsafe', xth - near, xth + near, -1, 'no'),
        ('Conservative', xth + near, xth - near, +1, 'yes'),
        ('Harmless', xth + 0.30 * half, xth + far, -1, 'yes'),
    ]
    for (label, xc, xd, side, ref), y in zip(classes, rows):
        g.polyline([(xa0, y), (xa1, y)], color=FAINT, sw=SW, name='number line')
        g.text(x_lab, y + cap(FS_LABEL) / 2.0, label, FS_LABEL, INK, 'end')
        sgn = 1 if xd > xc else -1
        g.arrow([(xc + sgn * (R_MK + 0.25), y), (xd - sgn * (R_MK + 0.3), y)], color=CORAL, sw=0.3, head=1.0,
                half=0.45, name='defect shift')
        m_corrected(g, xc, y)
        m_second(g, xc + side * 2.6, y)
        m_defective(g, xd, y)
        g.text(x_ref, y + cap(FS_SMALL) / 2.0, ref, FS_SMALL, INK, 'middle')
    # the two consequential classes
    g.polyline([(x_br - 0.8, rows[0] - 1.6), (x_br, rows[0] - 1.6), (x_br, rows[1] + 1.6), (x_br - 0.8, rows[1] + 1.6)],
               color=LINE, sw=0.25, name='bracket')
    g.text(x_note, (rows[0] + rows[1]) / 2.0 + cap(FS_NOTE) / 2.0, note, FS_NOTE, INK)

    return max(bottom_left, y_end)


# ============================================================================ panel b
CHIP_H = 3.0
# arm layers: label, fill, letter colour, outline
LAYER = {
    'A': ('A', WHITE, INK, EDGE),
    'B': ('B', WHITE, INK, EDGE),
    'C': ('C', AMBER, WHITE, None),
    'D': ('D', NAVY, WHITE, None),
    'gate': ('gate', COBALT, WHITE, None),
}


def layer_chip(g, x, yc, key, allow=()):
    label, fill, tc, edge = LAYER[key]
    w = max(CHIP_H, width(label, FS_NOTE) + 1.3)
    y = yc - CHIP_H / 2.0
    if edge:
        g.rect(x, y, w, CHIP_H, fill=fill, stroke=edge, sw=SW, r=0.55, kind='frame', name=f'chip {label}', pad=0.12)
    else:
        g.rect(x, y, w, CHIP_H, fill=fill, r=0.55, kind='frame', name=f'chip {label}', pad=0.12)
    # capitals are centred on the cap height, lower-case words on the x-height (0.519 em in Arial)
    dy = cap(FS_NOTE) / 2.0 if label.isupper() else 0.519 * FS_NOTE * PT / 2.0
    g.text(x + w / 2.0, yc + dy, label, FS_NOTE, tc, 'middle', allow=allow)
    return x + w


def chips_width(keys, gap=0.5):
    return sum(max(CHIP_H, width(LAYER[k][0], FS_NOTE) + 1.3) for k in keys) + gap * (len(keys) - 1)


def panel_b(g, y0):
    g.header(y0, 'b', 'One agent run, the four arms and the gate')
    top = y0 + 3.8
    hn = 6.4
    r1 = top + hn / 2.0 + 0.2     # prompt, agent (top), library tool
    r2 = r1 + 9.6                 # calculator
    r3 = r2 + 9.8                 # first decision

    # ---- the arms as stacked layers, set under the prompt: each arm adds one layer to what the agent sees
    arms = [
        (['A'], 'base prompt'),
        (['A', 'B'], '+ 7-point checks'),
        (['A', 'B', 'C'], '+ thermodynamic identity guard'),
        (['A', 'B', 'D'], '+ second value'),
        (['A', 'B', 'gate'], '+ 1 % gate (withholds)'),
    ]
    x_txt = L + max(chips_width(k) for k, _ in arms) + 1.4
    key_right = x_txt + max(width(t, FS_SMALL) for _, t in arms)
    yk0, yk1 = r1 + hn / 2.0 + 2.9, r3 + 1.2
    pk = (yk1 - yk0) / (len(arms) - 1)
    assert pk >= CHIP_H + 0.3, 'arm key rows too tight'
    for i, (keys, txt) in enumerate(arms):
        yrow = yk0 + i * pk
        xx = L
        for kk in keys:
            xx = layer_chip(g, xx, yrow, kk) + 0.5
        e = g.text(x_txt, yrow + cap(FS_SMALL) / 2.0, txt, FS_SMALL, INK)
        if keys[-1] == 'D':
            m_second(g, e + 2.0, yrow)
    key_right += 3.2

    # ---- nodes
    x_p, w_p = L, 22.0
    x_a, w_a = key_right + 3.0, 25.0
    w_t = 25.0
    x_t = R - w_t
    g.node(x_p, r1 - hn / 2.0, w_p, hn, 'prompt node')
    g.text(x_p + w_p / 2.0, r1 + cap(FS_LABEL) / 2.0, 'task prompt', FS_LABEL, INK, 'middle')

    ya0, ya1 = r1 - hn / 2.0, r2 + hn / 2.0
    g.node(x_a, ya0, w_a, ya1 - ya0, 'agent node')
    yy = ya0 + 2.2 + cap(FS_LABEL)
    g.text(x_a + w_a / 2.0, yy, 'agent', FS_LABEL, INK, 'middle')
    g.stack(x_a + w_a / 2.0, yy + 3.7, ['open-weight model', 'served with vLLM'], FS_NOTE, MUTED, 'middle')

    g.node(x_t, r1 - hn / 2.0, w_t, hn, 'library node')
    g.text(x_t + w_t / 2.0, r1 - 0.35, 'library tool', FS_LABEL, INK, 'middle')
    yk = r1 + 1.75
    k_or = width('or', FS_NOTE)
    xk = x_t + w_t / 2.0
    m_defective(g, xk - k_or / 2.0 - 1.9, yk)
    g.text(xk, yk + cap(FS_NOTE) / 2.0, 'or', FS_NOTE, MUTED, 'middle')
    m_corrected(g, xk + k_or / 2.0 + 1.9, yk)

    g.node(x_t, r2 - hn / 2.0, w_t, hn, 'calculator node')
    g.text(x_t + w_t / 2.0, r2 + cap(FS_LABEL) / 2.0, 'calculator', FS_LABEL, INK, 'middle')

    g.node(x_a, r3 - hn / 2.0, w_a, hn, 'decision node')
    g.text(x_a + w_a / 2.0, r3 + cap(FS_LABEL) / 2.0, 'first decision', FS_LABEL, INK, 'middle')

    # ---- prompt path carries the prompt layers (A, B)
    g.arrow([(x_p + w_p, r1), (x_a, r1)], name='prompt arrow', tag='prompt')
    cw = chips_width(['A', 'B'])
    xx = (x_p + w_p + x_a) / 2.0 - cw / 2.0
    xx = layer_chip(g, xx, r1, 'A', allow=('prompt',)) + 0.5
    layer_chip(g, xx, r1, 'B', allow=('prompt',))

    # ---- tool calls and replies; the reply path carries the reply layers (C, D, gate)
    xa_r, yc, yr = x_a + w_a, r1 - 1.7, r1 + 1.7
    g.arrow([(xa_r, yc), (x_t, yc)], name='call arrow')
    g.arrow([(x_t, yr), (xa_r, yr)], name='reply arrow', tag='reply')
    g.text((xa_r + x_t) / 2.0, yc - 1.0, '≤ 20 tool calls', FS_NOTE, MUTED, 'middle')
    g.text(x_t - 1.2, yr + 1.0 + cap(FS_NOTE), 'reply', FS_NOTE, MUTED, 'end')
    cw = chips_width(['C', 'D', 'gate'])
    xx = (xa_r + x_t) / 2.0 - cw / 2.0
    for kk in ('C', 'D', 'gate'):
        xx = layer_chip(g, xx, yr + 0.05, kk, allow=('reply',)) + 0.5
    g.arrow([(xa_r, r2), (x_t, r2)], both=True, name='calculator arrow')

    # ---- the first decision and its scoring
    g.arrow([(x_a + w_a / 2.0, ya1), (x_a + w_a / 2.0, r3 - hn / 2.0)], name='decision arrow')
    x0 = x_a + w_a
    g.arrow([(x0, r3), (x0 + 4.5, r3)], name='scoring arrow')
    outcomes = [('correct', SAGE), ('wrong', CORAL), ('withheld', COBALT), ('invalid', SLATE)]
    sq = 2.0
    widths = [sq + 0.8 + width(t, FS_SMALL) for t, _ in outcomes]
    xs0, xs1 = x0 + 5.6, R
    gap = (xs1 - xs0 - sum(widths)) / (len(outcomes) - 1)
    assert gap >= 2.0, 'outcome labels too tight'
    xx = xs0
    for (t, col), wo in zip(outcomes, widths):
        edge = dict(stroke='#9fcdbd', sw=0.18) if col == SAGE else {}
        g.rect(xx, r3 - sq / 2.0, sq, sq, fill=col, r=0.3, name=f'{t} swatch', **edge)
        g.text(xx + sq + 0.8, r3 + cap(FS_SMALL) / 2.0, t, FS_SMALL, INK)
        xx += wo + gap
    return max(r3 + hn / 2.0, yk1 + CHIP_H / 2.0)


# ============================================================================ panel c
def panel_c(g, y0):
    groups = [
        (('Core comparison', 'of arms A–D'), [
            ('Main study (12 families)', 2592),
            ('Extension (7 families)', 1512),
        ]),
        (('Robustness to', 'agent and task'), [
            ('Reasoning settings and added models', 4104),
            ('Rewritten tasks and arm-D cues', 4104),
            ('Inverted answer polarity', 4104),
        ]),
        (('Realism of the', 'second version'), [
            ('Imposed copy, swap and 1 % gate', 3420),
            ('Model-written versions and alternative libraries', 5490),
        ]),
    ]
    note = '+ agent-free audit of 284 written modules, 33 libraries'
    total = sum(n for _, rows in groups for _, n in rows)
    assert total == 25326, total
    g.header(y0, 'c', 'Seven experiments grouped by what they test', f'{fmt(total)} scored runs')

    # horizontal bars on one common baseline, bar length proportional to scored runs, count beside each bar
    pitch, ggap, hb = 3.75, 1.5, 2.3
    w_grp = max(width(t, FS_LABEL) for lab, _ in groups for t in lab)
    w_lab = max(width(name, FS_SMALL) for _, rows in groups for name, _ in rows)
    x_lab = L + w_grp + 3.0 + w_lab          # right edge of the experiment labels
    x0 = x_lab + 1.6                          # baseline of the bars
    n_max = max(n for _, rows in groups for _, n in rows)
    k = (R - x0 - 1.2 - width(fmt(n_max), FS_SMALL)) / n_max
    assert n_max * k >= 50.0, f'bars too short ({n_max * k:.1f} mm for {fmt(n_max)} runs)'
    y = y0 + 3.7 + pitch / 2.0
    bottom = y
    for gi, (lab, rows) in enumerate(groups):
        assert len(lab) <= len(rows), 'group label longer than its group'
        y_first = y
        for li, t in enumerate(lab):          # group label lines sit on the rows of their group
            g.text(L, y + li * pitch + cap(FS_SMALL) / 2.0, t, FS_LABEL, INK)
        for name, n in rows:
            g.text(x_lab, y + cap(FS_SMALL) / 2.0, name, FS_SMALL, INK, 'end')
            g.rect(x0, y - hb / 2.0, n * k, hb, fill=NAVY, name=f'bar {name}')
            g.text(x0 + n * k + 1.2, y + cap(FS_SMALL) / 2.0, fmt(n), FS_SMALL, INK)
            y_last = y
            y += pitch
        # one baseline segment per group: the zero of the bars, broken between groups
        g.polyline([(x0, y_first - hb / 2.0 - 0.5), (x0, y_last + hb / 2.0 + 0.5)], color=LINE, sw=SW,
                   name='baseline')
        bottom = y_last + hb / 2.0 + 0.5
        if gi == len(groups) - 1:
            yn = y_last + hb / 2.0 + 0.9 + cap(FS_NOTE)
            g.text(x0 + 0.9, yn, note, FS_NOTE, MUTED)
            bottom = yn + 0.6
        y += ggap
    return bottom


def draw():
    g = Svg()
    ya = 4.0
    end_a = panel_a(g, ya)
    yb = end_a + 8.0
    end_b = panel_b(g, yb)
    yc = end_b + 8.0
    end_c = panel_c(g, yc)
    h = end_c + 0.8
    assert h <= H_MAX, f'figure height {h:.1f} mm exceeds {H_MAX} mm'
    g.check(h)
    return g.svg(h), h


def main():
    svg_text, h = draw()
    svg_path = os.path.join(RES, 'fig-design.svg')
    with open(svg_path, 'w', encoding='utf-8') as f:
        f.write(svg_text)
    if shutil.which('inkscape'):
        subprocess.run(['inkscape', svg_path, '--export-type=pdf',
                        '--export-filename=' + os.path.join(RES, 'fig-design.pdf')], check=True)
        subprocess.run(['inkscape', svg_path, '--export-type=png', '--export-dpi=300',
                        '--export-filename=' + os.path.join(RES, 'fig-design.png')], check=True)
        print(f'wrote fig-design.svg, .pdf and .png to {RES} (150.0 x {h:.1f} mm)')
    else:
        print(f'wrote fig-design.svg (inkscape not found; 150.0 x {h:.1f} mm)')


if __name__ == '__main__':
    main()
