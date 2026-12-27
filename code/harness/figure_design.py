"""Figure 1: the study design drawn as a schematic, written as a layered Inkscape SVG at the 150 mm print width.

  a  Defect families: 41 screened candidates, 19 kept (12 main, 7 extension). Each pairs a defective release (bug)
     with its corrected successor (check); a second implementation (book) confirms the reference decision. The three
     value markers are the key to panel b.
  b  Decision tasks: on each family's unsafe and conservative task the defect moves the library's value across the
     acceptance threshold; on the harmless task it does not.
  c  One agent run: the prompt (arm A base, arm B checks) reaches the agent, which calls the library and the
     calculator; the library's reply carries the thermodynamic identity guard (arm C), the second value (arm D) or
     passes the 1 % gate; the first decision is scored correct, wrong, withheld or invalid.
  d  Seven experiments grouped by what they test. Each pictogram names the comparison or change it represents.
     The crossing in the final pictogram marks the break-even defect share.

One Inkscape layer per panel; text stays text (Arial). Every text item is measured from the Arial metrics through
Pillow, and draw() fails if text is set below 8 pt, collides with other text or a drawn object, or leaves the canvas.
Inkscape exports the vector PDF (for XeLaTeX) and a 300-dpi PNG.

    python3 figure_design.py        writes ../results/fig-design.svg, .pdf and .png
"""
import math
import os
import shutil
import subprocess
from html import escape

from PIL import ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(os.path.dirname(HERE), 'results')

# Palette shared with Figures 2-10 (figures_paper.py)
INK = '#1a2433'
MUTED = '#4b5563'
LINE = '#64748b'      # arrows, axes, outlines of drawn objects
EDGE = '#94a3b8'      # light outlines
FAINT = '#cbd5e1'     # unused candidates, text bars on sheets
BAND = '#eef2f6'
NAVY = '#1e3a5f'      # main study; second implementation
TEAL = '#0f8a6e'      # extension; corrected release
CORAL = '#d94826'     # defective release; wrong
AMBER = '#d97706'     # identity guard
COBALT = '#2563eb'    # gate; withheld
SLATE = '#64748b'     # invalid
SAGE = '#cde7de'      # correct (as in the stacked bars of Figures 6, 7 and 10)
WHITE = '#ffffff'
STEEL = '#e8edf3'     # fills of drawn objects
STEEL2 = '#d3dbe5'
STEEL3 = '#b4c1d0'
SCREEN = '#26354d'


def _rgb(c):
    return [int(c[i:i + 2], 16) for i in (1, 3, 5)]


def mix(c1, c2, k):
    a, b = _rgb(c1), _rgb(c2)
    return '#' + ''.join(f'{round(x + (y - x) * k):02x}' for x, y in zip(a, b))


def tint(c, k):
    return mix(c, WHITE, k)


def shade(c, k):
    return mix(c, '#000000', k)


PT = 25.4 / 72.0      # 1 pt in mm
W = 150.0             # printed width (mm): the text width of the A4 page
H_MAX = 177.0         # tallest figure that prints at scale 1 (0.75 x 237 mm text height)
MIN_PT = 8.0
FS_LETTER = 12.0      # panel letters, bold (the only bold text)
FS_TITLE = 10.0       # panel titles
FS_TAG = 9.0          # tags
FS_SMALL = 8.5        # group heads and axis words
SW = 0.25
SW_ARROW = 0.35
CLEAR = 0.3           # least gap between a text item and anything else (mm)


def _font_file(style):
    out = subprocess.run(['fc-match', '-f', '%{file}', f'Arial:style={style}'],
                         capture_output=True, text=True, check=True)
    return out.stdout.strip()


FONTS = {False: ImageFont.truetype(_font_file('Regular'), 1000),
         True: ImageFont.truetype(_font_file('Bold'), 1000)}


def width(s, size, bold=False):
    """Advance width (mm) of s set in Arial at `size` pt."""
    return FONTS[bold].getlength(s) / 1000.0 * size * PT


def cap(size):
    return 0.716 * size * PT


def lead(size):
    return 1.18 * size * PT


def P(*pts):
    return ' '.join(f'{x:.3f},{y:.3f}' for x, y in pts)


class Canvas:
    def __init__(self):
        self.layers = []
        self.texts = []      # (box, string, allow)
        self.marks = []      # (box, name, tag)
        self.defs = []
        self.words = []

    # ----------------------------------------------------------------- structure
    def layer(self, label):
        self.out = []
        self.layers.append((f'layer{len(self.layers) + 1}', label, self.out))

    def add(self, s):
        self.out.append(s)

    def mark(self, box, name, tag=None):
        self.marks.append((box, name, tag))

    # ---------------------------------------------------------------------- text
    def text(self, x, y, s, size=FS_TAG, color=INK, anchor='start', bold=False, allow=(), count=True):
        """Set s with its baseline at y; returns the x where it ends."""
        assert size >= MIN_PT, f'text "{s}" set at {size} pt (minimum {MIN_PT} pt)'
        adv = width(s, size, bold)
        x0 = x - {'start': 0.0, 'middle': adv / 2.0, 'end': adv}[anchor]
        _, top, _, bottom = FONTS[bold].getbbox(s, anchor='ls')
        k = size * PT / 1000.0
        self.texts.append(((x0, y + top * k, x0 + adv, y + bottom * k), s, frozenset(allow)))
        if count:
            self.words.append(s)
        weight = ' font-weight="bold"' if bold else ''
        self.add(f'<text x="{x0:.3f}" y="{y:.3f}" font-size="{size * PT:.3f}" fill="{color}"{weight} '
                 f'xml:space="preserve">{escape(s)}</text>')
        return x0 + adv

    def header(self, x, y, letter, title):
        self.text(x, y, letter, FS_LETTER, INK, bold=True, count=False)
        return self.text(x + 4.3, y, title, FS_TITLE, INK)

    # -------------------------------------------------------------------- shapes
    def rect(self, x, y, w, h, fill='none', stroke='none', sw=0.0, r=0.0, name='box', tag=None, mark=True,
             extra=''):
        st = f' stroke="{stroke}" stroke-width="{sw:.3f}"' if stroke != 'none' else ''
        self.add(f'<rect x="{x:.3f}" y="{y:.3f}" width="{w:.3f}" height="{h:.3f}" rx="{r:.3f}" '
                 f'fill="{fill}"{st}{extra}/>')
        if mark:
            e = sw / 2.0
            self.mark((x - e, y - e, x + w + e, y + h + e), name, tag)

    def circle(self, cx, cy, r, fill='none', stroke='none', sw=0.0, name='circle', tag=None, mark=True):
        st = f' stroke="{stroke}" stroke-width="{sw:.3f}"' if stroke != 'none' else ''
        self.add(f'<circle cx="{cx:.3f}" cy="{cy:.3f}" r="{r:.3f}" fill="{fill}"{st}/>')
        if mark:
            e = r + sw / 2.0
            self.mark((cx - e, cy - e, cx + e, cy + e), name, tag)

    def ellipse(self, cx, cy, rx, ry, fill='none', name='ellipse', tag=None, mark=False):
        self.add(f'<ellipse cx="{cx:.3f}" cy="{cy:.3f}" rx="{rx:.3f}" ry="{ry:.3f}" fill="{fill}"/>')
        if mark:
            self.mark((cx - rx, cy - ry, cx + rx, cy + ry), name, tag)

    def path(self, d, fill='none', stroke='none', sw=0.0, cap='round'):
        st = (f' stroke="{stroke}" stroke-width="{sw:.3f}" stroke-linejoin="round" stroke-linecap="{cap}"'
              if stroke != 'none' else '')
        self.add(f'<path d="{d}" fill="{fill}"{st}/>')

    def polygon(self, pts, fill, stroke='none', sw=0.0, name='polygon', tag=None, mark=True):
        st = f' stroke="{stroke}" stroke-width="{sw:.3f}" stroke-linejoin="round"' if stroke != 'none' else ''
        self.add(f'<polygon points="{P(*pts)}" fill="{fill}"{st}/>')
        if mark:
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            self.mark((min(xs), min(ys), max(xs), max(ys)), name, tag)

    def polyline(self, pts, color=LINE, sw=SW, name='line', tag=None, mark=True, dash=None, cap='butt'):
        d = 'M ' + ' L '.join(f'{x:.3f} {y:.3f}' for x, y in pts)
        da = f' stroke-dasharray="{dash}"' if dash else ''
        self.add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw:.3f}" '
                 f'stroke-linejoin="round" stroke-linecap="{cap}"{da}/>')
        if mark:
            e = sw / 2.0
            for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
                self.mark((min(x1, x2) - e, min(y1, y2) - e, max(x1, x2) + e, max(y1, y2) + e), name, tag)

    def arrow(self, pts, color=LINE, sw=SW_ARROW, both=False, name='arrow', tag=None, head=1.3, half=0.6,
              mark=True):
        """Polyline with a filled head whose tip sits on the last point (and the first, if both)."""
        pts = list(pts)

        def head_at(tip, prev):
            dx, dy = tip[0] - prev[0], tip[1] - prev[1]
            n = math.hypot(dx, dy)
            ux, uy = dx / n, dy / n
            bx, by = tip[0] - ux * head, tip[1] - uy * head
            self.polygon([tip, (bx - uy * half, by + ux * half), (bx + uy * half, by - ux * half)], color,
                         name=name, tag=tag, mark=mark)
            return bx + ux * 0.1, by + uy * 0.1

        end = head_at(pts[-1], pts[-2])
        shaft = pts[:-1] + [end]
        if both:
            shaft[0] = head_at(pts[0], pts[1])
        self.polyline(shaft, color, sw, name, tag, mark=mark)

    # -------------------------------------------------------------------- checks
    def check(self, h):
        """Collect every clash; raise unless FIG_DRAFT is set (then print them, for layout work)."""
        def hit(a, b, gap):
            return a[0] < b[2] + gap and b[0] < a[2] + gap and a[1] < b[3] + gap and b[1] < a[3] + gap

        def within(a, b):
            return a[0] >= b[0] and a[2] <= b[2] and a[1] >= b[1] and a[3] <= b[3]

        bad = []
        canvas = (0.0, 0.0, W, h)
        for box, s, _ in self.texts:
            if not within(box, canvas):
                bad.append(f'text "{s}" leaves the canvas')
        for box, s, _ in self.marks:
            if not within(box, (-1e-6, -1e-6, W + 1e-6, h + 1e-6)):
                bad.append(f'{s} leaves the canvas {tuple(round(v, 2) for v in box)}')
        for i, (a, sa, _) in enumerate(self.texts):
            for b, sb, _ in self.texts[i + 1:]:
                if hit(a, b, CLEAR):
                    bad.append(f'text "{sa}" collides with text "{sb}"')
        for a, sa, allow in self.texts:
            for b, sb, tag in self.marks:
                if not ((tag is not None and tag in allow) or not hit(a, b, CLEAR)):
                    bad.append(f'text "{sa}" collides with {sb}')
        if bad and os.environ.get('FIG_DRAFT'):
            print('\n'.join('CLASH ' + b for b in bad))
        else:
            assert not bad, '; '.join(bad)

    def svg(self, h):
        head = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<svg xmlns="http://www.w3.org/2000/svg" '
                'xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" '
                'xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd" '
                f'width="{W}mm" height="{h:.2f}mm" viewBox="0 0 {W} {h:.3f}" '
                'font-family="Arial, Helvetica, sans-serif">\n'
                '<title>Figure 1. Study design</title>\n'
                '<sodipodi:namedview id="namedview" pagecolor="#ffffff" bordercolor="#999999" '
                'inkscape:document-units="mm" showgrid="false"/>\n')
        defs = '<defs>\n' + '\n'.join(self.defs) + '\n</defs>\n' if self.defs else ''
        body = ['<g inkscape:groupmode="layer" id="layer0" inkscape:label="background" sodipodi:insensitive="true">'
                f'<rect x="0" y="0" width="{W}" height="{h:.3f}" fill="{WHITE}"/></g>']
        for lid, label, items in self.layers:
            body.append(f'<g inkscape:groupmode="layer" id="{lid}" inkscape:label="{escape(label)}">')
            body.extend(items)
            body.append('</g>')
        return head + defs + '\n'.join(body) + '\n</svg>\n'


# ============================================================================ drawn objects
R_MK = 0.95


def m_defective(c, cx, cy, tag=None, r=R_MK):
    c.circle(cx, cy, r - 0.15, fill=WHITE, stroke=CORAL, sw=0.3, name='defective marker', tag=tag)


def m_corrected(c, cx, cy, tag=None, r=R_MK):
    c.circle(cx, cy, r, fill=TEAL, name='corrected marker', tag=tag)


def m_second(c, cx, cy, tag=None, r=R_MK, fill=NAVY):
    rr = r + 0.22
    c.polygon([(cx, cy - rr), (cx + rr, cy), (cx, cy + rr), (cx - rr, cy)], fill, name='second marker', tag=tag)


def package(c, cx, cy, a, name='package', tag=None):
    """A parcel drawn in isometric view (the library release); a = edge length."""
    k = 0.866 * a
    T, UR, LR = (cx, cy - a), (cx + k, cy - a / 2), (cx + k, cy + a / 2)
    B, LL, UL, C = (cx, cy + a), (cx - k, cy + a / 2), (cx - k, cy - a / 2), (cx, cy)
    c.polygon([T, UR, C, UL], '#f1f4f8', stroke=LINE, sw=0.22, mark=False)
    c.polygon([UL, C, B, LL], STEEL2, stroke=LINE, sw=0.22, mark=False)
    c.polygon([C, UR, LR, B], STEEL3, stroke=LINE, sw=0.22, mark=False)
    # tape over the top and down the right face
    t = 0.09 * a

    def lerp(p, q, s):
        return (p[0] + (q[0] - p[0]) * s, p[1] + (q[1] - p[1]) * s)
    a1, a2 = lerp(UL, T, 0.5 - t / a), lerp(UL, T, 0.5 + t / a)
    b1, b2 = lerp(C, UR, 0.5 - t / a), lerp(C, UR, 0.5 + t / a)
    d1, d2 = lerp(B, LR, 0.5 - t / a), lerp(B, LR, 0.5 + t / a)
    c.polygon([a1, a2, b2, b1], STEEL2, mark=False)
    c.polygon([b1, b2, d2, d1], '#9eadbf', mark=False)
    c.mark((cx - k - 0.11, cy - a - 0.11, cx + k + 0.11, cy + a + 0.11), name, tag)


def bug(c, cx, cy, s, color):
    """A beetle of half-height s: the defect."""
    sw = max(0.13, 0.13 * s)
    for dy, dx2, dy2 in ((-0.10, 0.80, -0.40), (0.20, 0.88, 0.16), (0.48, 0.76, 0.70)):
        for g in (-1, 1):
            c.polyline([(cx + g * 0.28 * s, cy + dy * s), (cx + g * dx2 * s, cy + dy2 * s)], color, sw, mark=False,
                       cap='round')
    for g in (-1, 1):
        c.polyline([(cx + g * 0.10 * s, cy - 0.56 * s), (cx + g * 0.40 * s, cy - 0.92 * s)], color, sw, mark=False,
                   cap='round')
    c.ellipse(cx, cy + 0.20 * s, 0.38 * s, 0.52 * s, fill=color)
    c.circle(cx, cy - 0.44 * s, 0.22 * s, fill=color, mark=False)
    c.polyline([(cx, cy - 0.22 * s), (cx, cy + 0.66 * s)], WHITE, sw * 0.8, mark=False)


def badge_bug(c, cx, cy, r, tag=None):
    c.circle(cx, cy, r, fill=WHITE, stroke=CORAL, sw=0.3, name='bug badge', tag=tag)
    bug(c, cx, cy + 0.06 * r, 0.66 * r, CORAL)


def badge_check(c, cx, cy, r, tag=None):
    c.circle(cx, cy, r, fill=WHITE, stroke=TEAL, sw=0.3, name='check badge', tag=tag)
    c.polyline([(cx - 0.44 * r, cy + 0.02 * r), (cx - 0.12 * r, cy + 0.34 * r), (cx + 0.46 * r, cy - 0.34 * r)],
               TEAL, 0.36, mark=False, cap='round')


def book(c, x, y, w, h, name='second implementation', tag=None):
    """A closed handbook: the second implementation, built from standards and handbooks."""
    c.rect(x + 0.10 * w, y + 0.05 * h, 0.90 * w, 0.95 * h, fill=WHITE, stroke=EDGE, sw=0.2, r=0.35, mark=False)
    for i in range(3):
        yy = y + 0.25 * h + i * 0.22 * h
        c.polyline([(x + 0.93 * w, yy), (x + 0.97 * w, yy)], FAINT, 0.15, mark=False)
    c.rect(x, y, 0.90 * w, 0.93 * h, fill=NAVY, r=0.45, mark=False)
    c.rect(x, y, 0.16 * w, 0.93 * h, fill=shade(NAVY, 0.3), r=0.35, mark=False)
    cx, cy, rr = x + 0.53 * w, y + 0.42 * h, 0.17 * w
    c.polygon([(cx, cy - rr), (cx + rr, cy), (cx, cy + rr), (cx - rr, cy)], WHITE, mark=False)
    c.polyline([(x + 0.33 * w, y + 0.74 * h), (x + 0.73 * w, y + 0.74 * h)], tint(NAVY, 0.55), 0.22, mark=False)
    c.mark((x, y, x + w, y + h), name, tag)


def robot(c, cx, cy, s, name='agent', tag=None):
    """The agent: an open-weight language model, drawn as a robot head and shoulders; cy is the head centre."""
    hh = 0.72 * s
    top = cy - hh / 2
    c.polyline([(cx, top), (cx, top - 0.2 * s)], INK, 0.3, mark=False)
    c.circle(cx, top - 0.25 * s, 0.07 * s, fill=INK, mark=False)
    for g in (-1, 1):
        c.rect(cx + g * 0.5 * s - (0.06 * s if g > 0 else 0.0) + (0.0 if g > 0 else -0.0) - (0 if g > 0 else 0.0),
               cy - 0.13 * s, 0.06 * s, 0.26 * s, fill=STEEL3, r=0.02 * s, mark=False)
    body = (f'M {cx - 0.47 * s:.3f} {cy + hh / 2 + 0.42 * s:.3f} '
            f'C {cx - 0.47 * s:.3f} {cy + hh / 2 + 0.12 * s:.3f} {cx - 0.30 * s:.3f} {cy + hh / 2 + 0.06 * s:.3f} '
            f'{cx:.3f} {cy + hh / 2 + 0.06 * s:.3f} '
            f'C {cx + 0.30 * s:.3f} {cy + hh / 2 + 0.06 * s:.3f} {cx + 0.47 * s:.3f} {cy + hh / 2 + 0.12 * s:.3f} '
            f'{cx + 0.47 * s:.3f} {cy + hh / 2 + 0.42 * s:.3f} Z')
    c.path(body, fill=STEEL2, stroke=INK, sw=0.28)
    c.rect(cx - s / 2, top, s, hh, fill=STEEL, stroke=INK, sw=0.3, r=0.2 * s, mark=False)
    c.rect(cx - 0.36 * s, cy - 0.22 * s, 0.72 * s, 0.42 * s, fill=SCREEN, r=0.12 * s, mark=False)
    for g in (-1, 1):
        c.circle(cx + g * 0.15 * s, cy - 0.04 * s, 0.065 * s, fill=WHITE, mark=False)
    c.path(f'M {cx - 0.10 * s:.3f} {cy + 0.07 * s:.3f} Q {cx:.3f} {cy + 0.14 * s:.3f} {cx + 0.10 * s:.3f} '
           f'{cy + 0.07 * s:.3f}', stroke=WHITE, sw=0.22)
    c.mark((cx - 0.53 * s, top - 0.33 * s, cx + 0.53 * s, cy + hh / 2 + 0.42 * s), name, tag)


def sheet(c, x, y, w, h, kind, name, tag=None):
    """A page of instructions: text bars ('lines') or a checklist ('checks')."""
    f = 0.26 * w
    c.path(f'M {x:.3f} {y:.3f} H {x + w - f:.3f} L {x + w:.3f} {y + f:.3f} V {y + h:.3f} H {x:.3f} Z',
           fill=WHITE, stroke=LINE, sw=0.25)
    c.path(f'M {x + w - f:.3f} {y:.3f} V {y + f:.3f} H {x + w:.3f} Z', fill=STEEL2, stroke=LINE, sw=0.25)
    if kind == 'lines':
        for i, frac in enumerate((0.55, 0.78, 0.70, 0.78, 0.48)):
            yy = y + 0.30 * h + i * 0.13 * h
            c.rect(x + 0.14 * w, yy, frac * w * (0.86 if i == 0 else 1.0) - 0.14 * w * 0, 0.045 * h, fill=FAINT,
                   r=0.1, mark=False)
    elif kind == 'checks':
        for i in range(4):
            yy = y + 0.27 * h + i * 0.18 * h
            bs = 0.15 * w
            c.rect(x + 0.13 * w, yy, bs, bs, fill=WHITE, stroke=LINE, sw=0.18, r=0.12, mark=False)
            c.polyline([(x + 0.155 * w, yy + 0.55 * bs), (x + 0.13 * w + 0.45 * bs, yy + 0.85 * bs),
                        (x + 0.13 * w + 1.05 * bs, yy + 0.05 * bs)], TEAL, 0.26, mark=False, cap='round')
            c.rect(x + 0.37 * w, yy + 0.3 * bs, (0.46 if i % 2 else 0.38) * w, 0.045 * h, fill=FAINT, r=0.1,
                   mark=False)
    c.mark((x - 0.13, y - 0.13, x + w + 0.13, y + h + 0.13), name, tag)


def calculator(c, x, y, w, h, name='calculator', tag=None):
    c.rect(x, y, w, h, fill=STEEL, stroke=LINE, sw=0.25, r=0.7, mark=False)
    c.rect(x + 0.14 * w, y + 0.10 * h, 0.72 * w, 0.20 * h, fill=SCREEN, r=0.3, mark=False)
    c.rect(x + 0.52 * w, y + 0.175 * h, 0.26 * w, 0.05 * h, fill=tint(SCREEN, 0.6), r=0.05, mark=False)
    kw, kh = 0.19 * w, 0.13 * h
    for i in range(3):
        for j in range(3):
            kx = x + 0.14 * w + j * (kw + 0.075 * w)
            ky = y + 0.40 * h + i * (kh + 0.06 * h)
            c.rect(kx, ky, kw, kh, fill=WHITE, stroke=EDGE, sw=0.15, r=0.18, mark=False)
    c.mark((x - 0.13, y - 0.13, x + w + 0.13, y + h + 0.13), name, tag)


def shield(c, cx, cy, s, name='guard', tag=None):
    """Arm C: the thermodynamic identity guard; '=' stands for the identities it checks."""
    w2, top, bot = s / 2, cy - 0.52 * s, cy + 0.62 * s
    c.path(f'M {cx - w2:.3f} {top + 0.10 * s:.3f} Q {cx:.3f} {top - 0.10 * s:.3f} {cx + w2:.3f} {top + 0.10 * s:.3f} '
           f'L {cx + w2:.3f} {cy + 0.04 * s:.3f} Q {cx + 0.47 * s:.3f} {cy + 0.42 * s:.3f} {cx:.3f} {bot:.3f} '
           f'Q {cx - 0.47 * s:.3f} {cy + 0.42 * s:.3f} {cx - w2:.3f} {cy + 0.04 * s:.3f} Z', fill=AMBER)
    for dy in (-0.14, 0.10):
        c.rect(cx - 0.22 * s, cy + dy * s, 0.44 * s, 0.1 * s, fill=WHITE, r=0.03 * s, mark=False)
    c.mark((cx - w2, top - 0.02 * s, cx + w2, bot), name, tag)


def chip(c, cx, cy, kind, name, tag=None, w=4.3, h=3.3):
    """A value returned to the agent; kind: defective, corrected or second."""
    c.rect(cx - w / 2, cy - h / 2, w, h, fill=WHITE, stroke=EDGE, sw=0.25, r=0.7, mark=False)
    {'defective': m_defective, 'corrected': m_corrected, 'second': m_second}[kind](c, cx, cy)
    c.mark((cx - w / 2 - 0.13, cy - h / 2 - 0.13, cx + w / 2 + 0.13, cy + h / 2 + 0.13), name, tag)


def gate(c, cx, cy, h, name='gate', tag=None):
    """The 1 % gate: a striped boom lowered across the reply path."""
    bw = 1.25
    n = 5
    seg = h / n
    for i in range(n):
        c.rect(cx - bw / 2, cy - h / 2 + i * seg, bw, seg, fill=COBALT if i % 2 == 0 else WHITE, mark=False)
    c.rect(cx - bw / 2, cy - h / 2, bw, h, fill='none', stroke=COBALT, sw=0.22, r=0.25, mark=False)
    c.rect(cx - 1.7, cy + h / 2, 3.4, 0.8, fill=shade(COBALT, 0.35), r=0.25, mark=False)
    c.mark((cx - 1.7, cy - h / 2 - 0.11, cx + 1.7, cy + h / 2 + 0.8), name, tag)


def gavel(c, cx, cy, s, name='decision', tag=None):
    hx, hy = cx - 0.10 * s, cy - 0.16 * s
    wood, dark = '#5b6b80', '#3b4757'
    c.add(f'<g transform="rotate(-35 {hx:.3f} {hy:.3f})">')
    c.rect(hx - 0.05 * s, hy + 0.12 * s, 0.10 * s, 0.66 * s, fill=wood, r=0.04 * s, mark=False)
    c.rect(hx - 0.36 * s, hy - 0.16 * s, 0.72 * s, 0.32 * s, fill=wood, r=0.07 * s, mark=False)
    for g in (-1, 1):
        c.rect(hx + g * 0.24 * s - 0.04 * s, hy - 0.17 * s, 0.08 * s, 0.34 * s, fill=dark, r=0.02 * s, mark=False)
    c.add('</g>')
    c.rect(cx - 0.50 * s, cy + 0.40 * s, 0.70 * s, 0.17 * s, fill=dark, r=0.05 * s, mark=False)
    c.mark((cx - 0.52 * s, cy - 0.55 * s, cx + 0.48 * s, cy + 0.57 * s), name, tag)


def outcome(c, cx, cy, r, kind, tag=None):
    if kind == 'correct':
        c.circle(cx, cy, r, fill=SAGE, stroke='#8fc4b1', sw=0.22, name='correct glyph', tag=tag)
        c.polyline([(cx - 0.45 * r, cy + 0.02 * r), (cx - 0.12 * r, cy + 0.36 * r), (cx + 0.47 * r, cy - 0.34 * r)],
                   TEAL, 0.36, mark=False, cap='round')
    elif kind == 'wrong':
        c.circle(cx, cy, r, fill=CORAL, name='wrong glyph', tag=tag)
        for g in (-1, 1):
            c.polyline([(cx - 0.38 * r, cy - g * 0.38 * r), (cx + 0.38 * r, cy + g * 0.38 * r)], WHITE, 0.36,
                       mark=False, cap='round')
    elif kind == 'withheld':
        c.circle(cx, cy, r, fill=COBALT, name='withheld glyph', tag=tag)
        for g in (-1, 1):
            c.rect(cx + g * 0.2 * r - 0.09 * r, cy - 0.4 * r, 0.18 * r, 0.8 * r, fill=WHITE, r=0.04, mark=False)
    else:
        c.circle(cx, cy, r, fill=SLATE, name='invalid glyph', tag=tag)
        c.polyline([(cx - 0.42 * r, cy), (cx + 0.42 * r, cy)], WHITE, 0.4, mark=False, cap='round')


def dial(c, cx, cy, r, name='reasoning dial', tag=None):
    """Reasoning effort, low to high."""
    segs = [(180, 122, FAINT), (118, 62, EDGE), (58, 0, LINE)]
    for a0, a1, col in segs:
        x0, y0 = cx + r * math.cos(math.radians(a0)), cy - r * math.sin(math.radians(a0))
        x1, y1 = cx + r * math.cos(math.radians(a1)), cy - r * math.sin(math.radians(a1))
        c.path(f'M {x0:.3f} {y0:.3f} A {r:.3f} {r:.3f} 0 0 1 {x1:.3f} {y1:.3f}', stroke=col, sw=1.0,
               cap='butt')
    ang = math.radians(32)
    c.polyline([(cx, cy), (cx + 0.82 * r * math.cos(ang), cy - 0.82 * r * math.sin(ang))], INK, 0.38, mark=False,
               cap='round')
    c.circle(cx, cy, 0.55, fill=INK, mark=False)
    c.mark((cx - r - 0.5, cy - r - 0.5, cx + r + 0.5, cy + 0.6), name, tag)


def pencil(c, x1, y1, x2, y2, w, name='pencil', tag=None):
    """A pencil from its end (x1, y1) to its tip (x2, y2)."""
    L = math.hypot(x2 - x1, y2 - y1)
    ux, uy = (x2 - x1) / L, (y2 - y1) / L
    nx, ny = -uy * w / 2, ux * w / 2
    tip_len = 1.35 * w
    bx, by = x2 - ux * tip_len, y2 - uy * tip_len
    ex, ey = x1 + ux * 0.9 * w, y1 + uy * 0.9 * w
    c.polygon([(x1 + nx, y1 + ny), (ex + nx, ey + ny), (ex - nx, ey - ny), (x1 - nx, y1 - ny)], '#9aa7b8',
              mark=False)
    c.polygon([(ex + nx, ey + ny), (bx + nx, by + ny), (bx - nx, by - ny), (ex - nx, ey - ny)], STEEL3,
              stroke=LINE, sw=0.15, mark=False)
    c.polygon([(bx + nx, by + ny), (x2, y2), (bx - nx, by - ny)], '#eadfcd', stroke=LINE, sw=0.15, mark=False)
    tx, ty = x2 - ux * 0.38 * tip_len, y2 - uy * 0.38 * tip_len
    c.polygon([(tx + nx * 0.38, ty + ny * 0.38), (x2, y2), (tx - nx * 0.38, ty - ny * 0.38)], INK, mark=False)
    xs = [x1 + nx, x1 - nx, x2, bx + nx, bx - nx]
    ys = [y1 + ny, y1 - ny, y2, by + ny, by - ny]
    c.mark((min(xs), min(ys), max(xs), max(ys)), name, tag)


def code_sheet(c, x, y, w, h, name='written version', tag=None):
    """A module of code written by a model."""
    sheet(c, x, y, w, h, 'none', name, tag)
    cx, cy = x + 0.45 * w, y + 0.6 * h
    s = 0.2 * w
    c.polyline([(cx - 0.5 * s, cy - 0.55 * s), (cx - 1.15 * s, cy), (cx - 0.5 * s, cy + 0.55 * s)], NAVY, 0.3,
               mark=False, cap='round')
    c.polyline([(cx + 0.5 * s, cy - 0.55 * s), (cx + 1.15 * s, cy), (cx + 0.5 * s, cy + 0.55 * s)], NAVY, 0.3,
               mark=False, cap='round')
    c.polyline([(cx + 0.22 * s, cy - 0.75 * s), (cx - 0.22 * s, cy + 0.75 * s)], NAVY, 0.3, mark=False, cap='round')


def squares(c, x, y, n, cols, pitch, s, fill, stroke=None, name='families'):
    for i in range(n):
        xx, yy = x + (i % cols) * pitch, y + (i // cols) * pitch
        if stroke:
            c.rect(xx + 0.1, yy + 0.1, s - 0.2, s - 0.2, fill=fill, stroke=stroke, sw=0.2, r=0.2, mark=False)
        else:
            c.rect(xx, yy, s, s, fill=fill, r=0.2, mark=False)
    rows = (n + cols - 1) // cols
    c.mark((x, y, x + (min(n, cols) - 1) * pitch + s, y + (rows - 1) * pitch + s), name)


# ============================================================================ panels
def panel_a(c, x0, y0, x1):
    c.layer('a defect families')
    c.header(x0, y0 + 3.4, 'a', 'Defect families')

    # ---- 41 screened candidates in a 7 x 6 field: 19 kept (12 main navy, 7 extension teal), 22 left out
    pitch, s = 2.7, 1.9
    gx, gy = x0 + 0.4, y0 + 7.6
    kept = {2: NAVY, 4: NAVY, 7: NAVY, 9: TEAL, 12: NAVY, 15: NAVY, 17: TEAL, 18: NAVY, 21: NAVY, 23: TEAL,
            26: NAVY, 28: NAVY, 29: TEAL, 31: NAVY, 34: TEAL, 36: NAVY, 38: TEAL, 39: NAVY, 40: TEAL}
    assert len(kept) == 19 and sum(v == NAVY for v in kept.values()) == 12
    for i in range(41):
        xx, yy = gx + (i % 7) * pitch, gy + (i // 7) * pitch
        if i in kept:
            c.rect(xx, yy, s, s, fill=kept[i], r=0.25, mark=False)
        else:
            c.rect(xx + 0.15, yy + 0.15, s - 0.3, s - 0.3, fill='none', stroke=EDGE, sw=0.22, r=0.25, mark=False)
    gx1, gy1 = gx + 6 * pitch + s, gy + 5 * pitch + s
    c.mark((gx, gy, gx1, gy1), 'candidate field')

    # key under the field
    ky = gy1 + 4.3
    rows = [('screened', None), ('main', NAVY), ('extension', TEAL)]
    for i, (lab, col) in enumerate(rows):
        yy = ky + i * 3.9
        if col:
            c.rect(gx, yy - 1.75, 1.9, 1.9, fill=col, r=0.25, name='key square')
        else:
            c.rect(gx + 0.15, yy - 1.6, 1.6, 1.6, fill='none', stroke=EDGE, sw=0.22, r=0.25, name='key square')
        c.text(gx + 3.1, yy, lab, FS_TAG)
    bottom = ky + 2 * 3.9 + 0.8

    # ---- the anatomy of one family: defective release -> fix -> corrected release; the second implementation
    xi = gx1 + 8.6           # icon centre
    a = 3.5
    rows_y = [y0 + 10.6, y0 + 22.0, y0 + 32.6]
    package(c, xi, rows_y[0], a, 'defective package')
    badge_bug(c, xi + 3.4, rows_y[0] + 2.4, 1.65)
    package(c, xi, rows_y[1], a, 'corrected package')
    badge_check(c, xi + 3.4, rows_y[1] + 2.4, 1.65)
    c.arrow([(xi, rows_y[0] + a + 0.5), (xi, rows_y[1] - a - 0.4)], LINE, 0.3, name='fix arrow', head=1.0, half=0.5)
    c.text(xi - 1.6, (rows_y[0] + rows_y[1]) / 2.0 + 1.6, 'fix', FS_SMALL, MUTED, 'end')
    book(c, xi - 3.4, rows_y[2] - 3.9, 6.8, 7.8)

    xm = xi + 7.0            # value markers
    xt = xm + 2.4            # tags
    m_defective(c, xm, rows_y[0])
    m_corrected(c, xm, rows_y[1])
    m_second(c, xm, rows_y[2])
    c.text(xt, rows_y[0] + cap(FS_TAG) / 2, 'defective release', FS_TAG)
    c.text(xt, rows_y[1] + cap(FS_TAG) / 2, 'corrected release', FS_TAG)
    e = c.text(xt, rows_y[2] + cap(FS_TAG) / 2, 'second implementation', FS_TAG)
    assert e <= x1, f'panel a runs to {e:.1f} mm (limit {x1})'
    return max(bottom, rows_y[2] + 3.9)


def panel_b(c, x0, y0, x1):
    c.layer('b decision tasks')
    c.header(x0, y0 + 3.4, 'b', 'Decision tasks')
    pat = ('<pattern id="hatch" patternUnits="userSpaceOnUse" width="1.1" height="1.1" '
           'patternTransform="rotate(45)"><rect width="1.1" height="1.1" fill="#f3f5f8"/>'
           f'<line x1="0" y1="0" x2="0" y2="1.1" stroke="{FAINT}" stroke-width="0.32"/></pattern>')
    c.defs.append(pat)

    x_ans = x1 - 5.0
    xa1 = x_ans - 7.6
    x_lab = x0 + 25.6
    xa0 = x_lab + 2.4
    xth = (xa0 + xa1) / 2.0
    half = (xa1 - xa0) / 2.0
    yh = y0 + 9.2
    rows = [yh + 6.0, yh + 15.0, yh + 24.0]
    bh = 3.4

    c.text(xa0, yh, 'fail', FS_SMALL, MUTED)
    c.text(xth, yh, 'threshold', FS_SMALL, MUTED, 'middle')
    c.text(xa1, yh, 'pass', FS_SMALL, MUTED, 'end')
    c.text(x_ans, yh, 'answer', FS_SMALL, MUTED, 'middle')
    # the two rows whose answer the defect flips: a bracket that spans exactly those rows, labelled on top
    yb0, yb1 = rows[0] - bh / 2, rows[1] + bh / 2
    c.text(x0 + 0.4, yb0 - 1.1, 'consequential', FS_SMALL, CORAL)
    c.polyline([(x0 + 2.4, yb0), (x0 + 1.0, yb0), (x0 + 1.0, yb1), (x0 + 2.4, yb1)], CORAL, 0.3, name='bracket')

    near, far = 0.44 * half, 0.82 * half
    classes = [('unsafe', xth - near, xth + near, -1, 'no'),
               ('conservative', xth + near, xth - near, +1, 'yes'),
               ('harmless', xth + 0.30 * half, xth + far, -1, 'yes')]
    for (lab, xc, xd, side, ans), y in zip(classes, rows):
        c.rect(xa0, y - bh / 2, xth - xa0, bh, fill='url(#hatch)', r=0.0, mark=False)
        c.rect(xth, y - bh / 2, xa1 - xth, bh, fill=WHITE, mark=False)
        c.rect(xa0, y - bh / 2, xa1 - xa0, bh, fill='none', stroke=EDGE, sw=0.22, r=0.6, name='number line')
        c.text(x_lab, y + cap(FS_TAG) / 2, lab, FS_TAG, INK, 'end')
        g = 1 if xd > xc else -1
        c.arrow([(xc + g * (R_MK + 0.3), y), (xd - g * (R_MK + 0.35), y)], CORAL, 0.32, head=1.05, half=0.5,
                name='defect shift', mark=False)
        m_second(c, xc + side * 2.9, y)
        m_corrected(c, xc, y)
        m_defective(c, xd, y)
        c.text(x_ans, y + cap(FS_TAG) / 2, ans, FS_TAG, INK, 'middle')
    c.polyline([(xth, yh + 1.5), (xth, rows[-1] + bh / 2 + 1.2)], INK, 0.35, name='threshold')
    return rows[-1] + bh / 2 + 1.2


def panel_c(c, x0, y0, x1):
    c.layer('c one agent run')
    c.header(x0, y0 + 3.4, 'c', 'One agent run')
    ytag = y0 + 23.6                          # baseline of the tags under the top row

    # ---- prompt: arm A base instructions with the task, arm B adds checking instructions
    sw_, sh = 9.0, 11.6
    xA, xB, ys = x0 + 1.2, x0 + 15.2, y0 + 7.0
    sheet(c, xA, ys, sw_, sh, 'lines', 'sheet A')
    sheet(c, xB, ys, sw_, sh, 'checks', 'sheet B')
    c.text((xA + sw_ + xB) / 2.0, ys + sh / 2 + 1.2, '+', FS_TAG, MUTED, 'middle', count=False)
    c.text(xA + sw_ / 2, ytag, 'A base', FS_TAG, INK, 'middle')
    c.text(xB + sw_ / 2, ytag, 'B checks', FS_TAG, INK, 'middle')

    # ---- the agent
    xr, yr, s = x0 + 39.0, y0 + 11.6, 11.0
    robot(c, xr, yr, s)
    c.arrow([(xB + sw_ + 0.9, ys + sh / 2), (xr - 0.53 * s - 1.0, ys + sh / 2)], name='prompt arrow')

    # ---- the library tool and its reply
    xp, yp, a = x1 - 22.0, y0 + 11.2, 4.1
    package(c, xp, yp, a, 'library package')
    badge_bug(c, xp - 1.75, yp + a + 1.75, 1.5)
    badge_check(c, xp + 1.75, yp + a + 1.75, 1.5)
    c.text(xp + 0.866 * a + 2.6, yp + cap(FS_TAG) / 2 - 0.6, 'library', FS_TAG)
    xa_r = xr + 0.53 * s + 0.9
    xp_l = xp - 0.866 * a - 0.9
    yc, yrep = yp - 2.4, yp + 2.4
    c.arrow([(xa_r, yc), (xp_l, yc)], name='call arrow')
    c.arrow([(xp_l, yrep), (xa_r, yrep)], name='reply arrow', tag='reply')

    # stations on the reply path: arm C guard, arm D second value, the 1 % gate
    st = [xa_r + 12.5, xa_r + 33.5, xa_r + 55.0]
    shield(c, st[0], yrep, 4.6, tag='reply')
    chip(c, st[1] - 2.3, yrep, 'defective', 'library value chip', tag='reply')
    chip(c, st[1] + 2.3, yrep, 'second', 'second value chip', tag='reply')
    gate(c, st[2], yrep - 0.3, 6.4, tag='reply')
    c.text(st[0], ytag, 'C guard', FS_TAG, INK, 'middle')
    c.text(st[1], ytag, 'D second value', FS_TAG, INK, 'middle')
    e = c.text(st[2] - 2.6, ytag, 'gate', FS_TAG, INK, 'middle')
    c.text(e + 1.2, ytag, '1 %', FS_TAG, INK)

    # ---- calculator, on its own two-way path
    xcal, ycal, wc, hc = xp - 3.4, y0 + 24.0, 6.8, 8.6
    calculator(c, xcal, ycal, wc, hc)
    c.text(xcal + wc + 2.0, ycal + hc / 2 + cap(FS_TAG) / 2, 'calculator', FS_TAG)
    ycl = ycal + hc / 2
    ysh = yr + 0.36 * s + 0.27 * s          # mid-height of the shoulders
    xel = xr + 0.47 * s + 2.6
    c.arrow([(xr + 0.45 * s + 0.7, ysh), (xel, ysh), (xel, ycl), (xcal - 0.9, ycl)], both=True,
            name='calculator arrow')

    # ---- the first decision and its score
    yg = y0 + 33.4
    gavel(c, xr, yg, 7.2)
    c.arrow([(xr, yr + 0.36 * s + 0.42 * s + 0.6), (xr, yg - 0.55 * 7.2 - 0.6)], name='decision arrow')
    c.text(xr - 4.6, yg + cap(FS_TAG) / 2, 'decision', FS_TAG, INK, 'end')
    xo = xr + 6.0
    c.arrow([(xo, yg), (xo + 5.0, yg)], name='score arrow')
    xx = xo + 7.6
    for kind in ('correct', 'wrong', 'withheld', 'invalid'):
        outcome(c, xx, yg, 1.55, kind)
        e = c.text(xx + 2.5, yg + cap(FS_TAG) / 2, kind, FS_TAG)
        xx = e + 5.6
    return yg + 0.57 * 7.2


def pict_main(c, cx, cy):
    squares(c, cx - 4.15, cy - 3.2, 12, 4, 2.2, 1.7, NAVY, name='main squares')


def pict_extension(c, cx, cy):
    squares(c, cx - 4.15, cy - 3.2, 7, 4, 2.2, 1.7, TEAL, name='extension squares')


def pict_reasoning(c, cx, cy):
    dial(c, cx, cy + 2.6, 4.6)


def pict_rewriting(c, cx, cy):
    sheet(c, cx - 5.0, cy - 4.5, 7.0, 8.8, 'lines', 'rewritten sheet')
    pencil(c, cx + 4.6, cy - 4.8, cx + 0.2, cy + 3.0, 1.35)


def pict_polarity(c, cx, cy):
    c.mark((cx - 7.0, cy - 4.4, cx + 7.0, cy + 4.6), 'polarity pictogram', tag='polarity')
    c.text(cx - 4.9, cy + 1.0, 'yes', FS_TAG, INK, 'middle', allow=('polarity',), count=False)
    c.text(cx + 4.9, cy + 1.0, 'no', FS_TAG, INK, 'middle', allow=('polarity',), count=False)
    for g in (-1, 1):
        y_arc = cy - 2.7 if g < 0 else cy + 3.5
        x_from, x_to = (cx - 2.8, cx + 2.8) if g < 0 else (cx + 2.8, cx - 2.8)
        c.path(f'M {x_from:.3f} {y_arc:.3f} Q {cx:.3f} {y_arc + g * 2.1:.3f} {x_to:.3f} {y_arc:.3f}',
               stroke=LINE, sw=0.3)
        # head along the curve's end tangent
        tx, ty = x_to - cx, y_arc - (y_arc + g * 2.1)
        n = math.hypot(tx, ty)
        ux, uy = tx / n, ty / n
        bx, by = x_to - ux * 1.0, y_arc - uy * 1.0
        c.polygon([(x_to + ux * 0.15, y_arc + uy * 0.15), (bx - uy * 0.5, by + ux * 0.5),
                   (bx + uy * 0.5, by - ux * 0.5)], LINE, mark=False)


def pict_failures(c, cx, cy):
    """Imposed failure modes: a copied defect, a wrong second value beside a correct library, and the gate."""
    for k, (lib, sec) in enumerate((('defective', CORAL), ('corrected', CORAL))):
        yy = cy - 2.3 + k * 4.8
        c.rect(cx - 6.6, yy - 1.75, 8.2, 3.5, fill=WHITE, stroke=EDGE, sw=0.22, r=0.6, mark=False)
        (m_defective if lib == 'defective' else m_corrected)(c, cx - 4.6, yy)
        m_second(c, cx - 0.9, yy, fill=sec)
    gate(c, cx + 4.6, cy - 0.3, 6.8)
    c.mark((cx - 6.7, cy - 4.2, cx + 6.3, cy + 4.6), 'failure-mode pictogram')


def pict_written(c, cx, cy):
    code_sheet(c, cx - 6.6, cy - 4.5, 7.0, 8.8, 'written module')
    package(c, cx + 4.2, cy + 1.0, 3.0, 'alternative library')


def pict_breakeven(c, cx, cy):
    """Expected loss against the defect share: checking alone (grey) and a second version (navy) cross at the
    break-even share."""
    ox, oy, wx, hy = cx - 7.2, cy + 4.4, 14.6, 9.6
    c.arrow([(ox, oy), (ox + wx, oy)], LINE, 0.28, head=1.0, half=0.45, name='loss axes')
    c.arrow([(ox, oy), (ox, oy - hy)], LINE, 0.28, head=1.0, half=0.45, name='loss axes')
    xb, yb = ox + 0.72 * wx, oy - 0.92 * hy            # end of the checking line
    yd0 = oy - 2.4                                      # second version: its cost on correct work
    xd, yd = ox + 0.95 * wx, oy - 4.4
    sb = (yb - (oy - 0.3)) / (xb - ox)
    sd = (yd - yd0) / (xd - ox)
    xs = ox + (yd0 - (oy - 0.3)) / (sb - sd)
    ys = yd0 + sd * (xs - ox)
    c.path(f'M {xs:.3f} {ys:.3f} L {xb:.3f} {yb:.3f} L {xb:.3f} {yd0 + sd * (xb - ox):.3f} Z', fill=tint(NAVY, 0.84))
    c.polyline([(ox, oy - 0.3), (xb, yb)], LINE, 0.42, mark=False)
    c.polyline([(ox, yd0), (xd, yd)], NAVY, 0.42, mark=False)
    c.polyline([(xs, ys + 0.9), (xs, oy - 0.2)], INK, 0.22, dash='0.5 0.45', mark=False)
    c.circle(xs, ys, 0.7, fill=WHITE, stroke=INK, sw=0.28, mark=False)
    c.mark((ox - 0.5, oy - hy, ox + wx, oy + 0.3), 'break-even pictogram')


def panel_d(c, x0, y0, x1):
    c.layer('d seven experiments')
    c.header(x0, y0 + 3.4, 'd', 'Experiments and break-even')
    yg = y0 + 8.9               # group heads
    yp = y0 + 16.2              # pictogram centres
    yt = y0 + 25.4              # first of two label baselines
    yb = y0 + 29.6

    groups = [
        ('control comparison', [(pict_main, 9.0, 'original', 'families'),
                                (pict_extension, 9.0, 'new', 'domains')]),
        ('agent and task changes', [(pict_reasoning, 10.6, 'models and', 'reasoning'),
                                    (pict_rewriting, 11.4, 'task', 'wording'),
                                    (pict_polarity, 14.2, 'what “yes”', 'means')]),
        ('second-version reliability', [(pict_failures, 13.2, 'failure modes', 'and gating'),
                                        (pict_written, 14.2, 'model-written', 'or library code')]),
        ('deployment', [(pict_breakeven, 15.2, 'break-even', 'defect share')]),
    ]
    gap_in = 2.4
    layout = []
    for head, items in groups:
        slots = [max(pic_width, width(top, FS_TAG), width(bottom, FS_TAG)) for _, pic_width, top, bottom in items]
        span = max(width(head, FS_SMALL), sum(slots) + gap_in * (len(slots) - 1))
        layout.append((head, items, slots, span))
    x = x0 + 0.6
    gap_group = (x1 - x - sum(span for _, _, _, span in layout)) / (len(layout) - 1)
    assert gap_group > gap_in, 'panel d groups need more room'
    for head, items, slots, span in layout:
        c.text(x, yg, head, FS_SMALL, MUTED)
        c.polyline([(x, yg + 1.3), (x + span, yg + 1.3)], FAINT, 0.25, name='group rule')
        left = x
        for (pictogram, _, top, bottom), slot in zip(items, slots):
            cx = left + slot / 2
            c.add(f'<g inkscape:label="{escape(top + " " + bottom)}">')
            pictogram(c, cx, yp)
            c.text(cx, yt, top, FS_TAG, INK, 'middle')
            c.text(cx, yb, bottom, FS_TAG, INK, 'middle')
            c.add('</g>')
            left += slot + gap_in
        x += span + gap_group
    return yb + 1.0


def draw():
    c = Canvas()
    end_a = panel_a(c, 0.0, 0.0, 70.0)
    end_b = panel_b(c, 72.5, 0.0, W - 0.4)
    yc = max(end_a, end_b) + 3.6
    end_c = panel_c(c, 0.0, yc, W - 0.4)
    yd = end_c + 3.6
    end_d = panel_d(c, 0.0, yd, W - 0.4)
    h = end_d + 0.6
    assert h <= H_MAX, f'figure height {h:.1f} mm exceeds {H_MAX} mm'
    c.check(h)
    return c, h


def main():
    c, h = draw()
    words = sum(len(s.split()) for s in c.words)
    svg_path = os.path.join(RES, 'fig-design.svg')
    with open(svg_path, 'w', encoding='utf-8') as f:
        f.write(c.svg(h))
    if shutil.which('inkscape'):
        subprocess.run(['inkscape', svg_path, '--export-type=pdf',
                        '--export-filename=' + os.path.join(RES, 'fig-design.pdf')], check=True,
                       capture_output=True)
        subprocess.run(['inkscape', svg_path, '--export-type=png', '--export-dpi=300', '--export-background=#ffffff',
                        '--export-filename=' + os.path.join(RES, 'fig-design.png')], check=True, capture_output=True)
    print(f'fig-design: 150.0 x {h:.1f} mm, {words} words in tags and titles')


if __name__ == '__main__':
    main()
