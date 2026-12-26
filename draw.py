"""Draws every picture on my profile page. One rule for colour: red marks where an AI is wrong, or breaks a rule.

Run:  pip install numpy pillow uharfbuzz && python draw.py MonaSans.ttf
Font: Mona Sans, GitHub's own typeface (OFL): https://github.com/github/mona-sans

GitHub shows an SVG as a plain picture: no scripts and no outside fonts. So letters are drawn as shapes, and movement is CSS
inside the file. Each picture has a light and a dark version, and stands still for people who ask for less motion.
"""
import sys
from pathlib import Path

import numpy as np
import uharfbuzz as hb
from PIL import Image, ImageDraw, ImageFont

FONT = sys.argv[1]
OUT = Path(__file__).parent / "pictures"
FACE = hb.Face(hb.Blob.from_file_path(FONT))
THEMES = {"dark": {"ink": "#f0f6fc", "dim": "#9198a1", "line": "#3d444d", "red": "#ff5468"},
          "light": {"ink": "#1f2328", "dim": "#59636e", "line": "#d1d9e0", "red": "#d1193a"}}


class Picture:
    def __init__(self, width, height, title, css=""):
        self.w, self.h, self.title, self.css = width, height, title, css
        self.glyphs, self.body, self.fonts = {}, [], {}

    def add(self, *parts):
        self.body += parts

    def text(self, x, y, words, size=14.5, weight=400, fill="ink", anchor="start"):
        font = self.fonts.setdefault(weight, hb.Font(FACE))
        font.set_variations({"wght": weight, "wdth": 100})
        buffer = hb.Buffer()
        buffer.add_str(words)
        buffer.guess_segment_properties()
        hb.shape(font, buffer)
        scale, at, uses = size / FACE.upem, 0, []
        for info, pos in zip(buffer.glyph_infos, buffer.glyph_positions):
            key = f"g{weight}-{info.codepoint}"
            if key not in self.glyphs:
                self.glyphs[key] = outline(font, info.codepoint)
            if self.glyphs[key]:
                uses.append(f'<use href="#{key}" x="{at + pos.x_offset}"/>')
            at += pos.x_advance
        x -= {"start": 0, "middle": 0.5, "end": 1}[anchor] * at * scale
        self.add(f'<g class="{fill}" transform="translate({x:.1f} {y:.1f}) scale({scale:.5f} {-scale:.5f})">{"".join(uses)}</g>')
        return at * scale

    def save(self, name, figure=0):
        """figure: also save the picture alone, this tall and without the words below it, for the project's own page."""
        if figure:
            alone = Picture(self.w, figure, self.title, self.css)
            alone.body = self.body[self.words:]
            alone.glyphs = {k: d for k, d in self.glyphs.items() if f'"#{k}"' in "".join(alone.body)}
            alone.save(name + "-figure")
        for theme, colour in THEMES.items():
            css = "".join(f".{k}{{fill:{v}}}.s-{k}{{stroke:{v};fill:none}}" for k, v in colour.items())
            still = "@media(prefers-reduced-motion:reduce){*{animation:none!important}}"
            defs = "".join(f'<path id="{k}" d="{d}"/>' for k, d in self.glyphs.items() if d)
            (OUT / f"{name}-{theme}.svg").write_text(
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}" role="img">'
                f"<title>{self.title}</title><style>{css}{self.css}{still}</style><defs>{defs}</defs>{''.join(self.body)}</svg>\n",
                encoding="utf-8", newline="\n")
        print(name, (OUT / f"{name}-dark.svg").stat().st_size // 1024, "KB")


def outline(font, glyph):
    """One letter as SVG path commands."""
    d = []
    pen = hb.DrawFuncs()
    pen.set_move_to_func(lambda x, y, _: d.append(f"M{x:.0f} {y:.0f}"))
    pen.set_line_to_func(lambda x, y, _: d.append(f"L{x:.0f} {y:.0f}"))
    pen.set_quadratic_to_func(lambda a, b, x, y, _: d.append(f"Q{a:.0f} {b:.0f} {x:.0f} {y:.0f}"))
    pen.set_cubic_to_func(lambda a, b, c, e, x, y, _: d.append(f"C{a:.0f} {b:.0f} {c:.0f} {e:.0f} {x:.0f} {y:.0f}"))
    pen.set_close_path_func(lambda _: d.append("Z"))
    font.draw_glyph(glyph, pen, None)
    return "".join(d)


def spread(points, gap, taken=()):
    """Keeps a point only if it is at least `gap` away from every point kept before it."""
    kept, grid = [], {}

    def near(p):
        cx, cy = int(p[0] // gap), int(p[1] // gap)
        return any(np.hypot(*(p - q)) < gap for i in (-1, 0, 1) for j in (-1, 0, 1) for q in grid.get((cx + i, cy + j), []))

    for i, p in enumerate(points):
        if not near(p):
            kept.append(i)
            grid.setdefault((int(p[0] // gap), int(p[1] // gap)), []).append(p)
    return kept


def name_picture(name, width, height, lines, size, tops, radius, inner_gap, edge_gap, count):
    """My thesis in one picture: random points, one rule ("land inside the letters"), and the smallest move that obeys it."""
    zoom = 4
    font = ImageFont.truetype(FONT, size * zoom)
    axes = [a["name"] if isinstance(a["name"], str) else a["name"].decode() for a in font.get_variation_axes()]
    font.set_variation_by_axes([{"Width": 125, "Weight": 900}[a] for a in axes])
    mask = Image.new("L", (width * zoom, height * zoom))
    for words, top in zip(lines, tops):
        ImageDraw.Draw(mask).text((2 * zoom, top * zoom), words, font=font, fill=255, anchor="ls")
    allowed = np.array(mask) > 127
    solid = np.pad(allowed, 1)
    edge = allowed & ~(solid[:-2, 1:-1] & solid[2:, 1:-1] & solid[1:-1, :-2] & solid[1:-1, 2:])
    ys, xs = np.nonzero(edge)
    edges = np.stack([xs, ys], 1) / zoom

    rng = np.random.default_rng(2026)
    start = rng.uniform((3, 3), (width - 3, height - 3), (count, 2))
    obeys = allowed[(start[:, 1] * zoom).astype(int), (start[:, 0] * zoom).astype(int)]
    inside = start[obeys]
    inside = inside[spread(inside, inner_gap)]
    broke = start[~obeys]
    far = np.array([((edges - p) ** 2).sum(1).min() for p in broke])
    broke = broke[np.argsort(-far)]        # where two would land on the same spot, keep the one that came from further away
    landed = np.array([edges[np.argmin(((edges - p) ** 2).sum(1))] for p in broke])
    keep = spread(landed, edge_gap)
    broke, landed = broke[keep], landed[keep]

    css = ("@keyframes obey{0%,22%{transform:translate(var(--x),var(--y))}100%{transform:none}}"
           ".m{animation:obey 2.6s cubic-bezier(.7,0,.15,1) both}")
    pic = Picture(width, height, "Mohamad El Jouzou, written by random dots that each moved to the nearest place inside the letters", css)
    pic.add(f'<path class="s-ink" stroke-width="{2 * radius}" stroke-linecap="round" d="'
            + "".join(f"M{x:.1f} {y:.1f}h0" for x, y in inside) + '"/>', '<g class="red">')
    for a, b in zip(broke, landed):
        wait = 0.9 * b[0] / width + 0.3 * rng.random()
        pic.add(f'<circle class="m" r="{radius}" cx="{b[0]:.1f}" cy="{b[1]:.1f}" '
                f'style="--x:{a[0] - b[0]:.0f}px;--y:{a[1] - b[1]:.0f}px;animation-delay:{wait:.2f}s"/>')
    pic.add("</g>")
    pic.save(name)
    print("  ", len(inside), "obeyed from the start,", len(landed), "moved")


W, H = 415, 336       # one project picture: two fit side by side on a laptop, and they stack on a phone
FLOOR = 196           # the figure sits above this line, the words below


def project(title, words, css=""):
    pic = Picture(W, H, title + ". " + " ".join(words), css)
    pic.text(0, FLOOR + 38, title, 19, 700)
    for i, line in enumerate(words):
        pic.text(0, FLOOR + 62 + 21 * i, line, 14.5, 400, "dim")
    pic.words = len(pic.body)
    return pic


def thesis():
    """A real rule from the thesis: nobody is discharged before they are admitted."""
    css = ("@keyframes fix{0%,25%{transform:translateY(var(--y))}45%,100%{transform:none}}"
           ".m{animation:fix 9s cubic-bezier(.7,0,.15,1) infinite both}")
    pic = project("Artificial data that obeys your rules",
                  ["My MSc thesis: write a rule in plain English and share", "data without its real people. Every row obeyed the",
                   "rules in all 93 test runs."], css)
    left, right, top = 1, 300, 6
    side = FLOOR - top
    rng = np.random.default_rng(7)
    pic.add(f'<path class="s-line" d="M{left} {top}V{FLOOR}H{right}"/>',
            f'<path class="s-ink" stroke-width="2" d="M{left} {FLOOR}L{right} {top}"/>')
    pts = rng.uniform(0.04, 0.97, (400, 2)) * (right - left, side)
    pts = pts[spread(pts, 14)]
    broke = pts[(pts[:, 1] < pts[:, 0] * side / (right - left) - 5)]
    pts = np.concatenate([pts[pts[:, 1] >= pts[:, 0] * side / (right - left) + 5],
                          broke[spread(np.stack([broke[:, 0], 0 * broke[:, 0]], 1), 6)]])
    for x, y in pts:
        rule = x * side / (right - left)
        if y >= rule + 5:
            pic.add(f'<circle class="ink" r="2.6" cx="{left + x:.1f}" cy="{FLOOR - y:.1f}"/>')
        else:
            pic.add(f'<circle class="s-red" opacity=".45" r="2.2" cx="{left + x:.1f}" cy="{FLOOR - y:.1f}"/>',
                    f'<circle class="red m" r="2.6" cx="{left + x:.1f}" cy="{FLOOR - rule:.1f}" style="--y:{rule - y:.0f}px;'
                    f'animation-delay:{0.6 * x / right:.2f}s"/>')
    pic.text(right + 10, top + 12, "The rule:", 13, 700)
    pic.text(right + 10, top + 30, "discharged", 13, 400, "dim")
    pic.text(right + 10, top + 47, "after admitted", 13, 400, "dim")
    pic.save("thesis", FLOOR + 4)


def meritocracy():
    """Quality alone explains 7 to 18% of the differences in engagement: 100 dots, 7 full and 11 more for the range."""
    pic = project("Do algorithms reward the best content?",
                  ["Mostly not. I simulated 10,000 users: quality alone", "explains 7 to 18% of engagement. Letting people tune",
                   "their own feed matched it to quality 27% better."])
    step = 20.4
    for i in range(100):
        col, row = i // 10, i % 10
        x, y = 9 + col * step, 10 + row * step * 0.985
        if i < 7:
            pic.add(f'<circle class="ink" r="7" cx="{x:.1f}" cy="{y:.1f}"/>')
        elif i < 18:
            pic.add(f'<circle class="s-ink" stroke-width="2" r="6" cx="{x:.1f}" cy="{y:.1f}"/>')
        else:
            pic.add(f'<circle class="red" r="2.6" cx="{x:.1f}" cy="{y:.1f}"/>')
    pic.text(222, 24, "7 to 18 in 100", 26, 800)
    pic.text(222, 46, "earned by quality alone", 14, 400, "dim")
    pic.text(222, 158, "The rest", 14, 700, "red")
    pic.text(222, 177, "tangled up with what the", 14, 400, "dim")
    pic.text(222, 195, "algorithm chose to show", 14, 400, "dim")
    pic.save("meritocracy", FLOOR + 6)


def mri():
    """Real numbers from the study. How sure = 1 / mean uncertainty. Both lines start at 100 where the model was trained."""
    pic = project("Does an MRI model know when it’s wrong?",
                  ["Only partly. Give it harder scans than it trained on", "and its images get worse while it gets more sure",
                   "of itself."])
    ssim, doubt = [0.797, 0.752, 0.723], [0.00239, 0.00208, 0.00192]
    quality = [100 * v / ssim[0] for v in ssim]
    sure = [100 * doubt[0] / v for v in doubt]
    xs = [30, 141, 252]

    def y(v):
        return 168 - (v - 86) * 3.75

    for x, label in zip(xs, ["trained on", "harder", "hardest"]):
        pic.add(f'<path class="s-line" d="M{x} 14V174"/>')
        pic.text(x, 194, label, 13, 400, "dim", "middle")
    for values, colour in ((sure, "red"), (quality, "ink")):
        pic.add(f'<path class="s-{colour}" stroke-width="2" d="M' + "L".join(f"{x} {y(v):.1f}" for x, v in zip(xs, values)) + '"/>')
        for x, v in list(zip(xs, values))[1:]:
            pic.add(f'<circle class="{colour}" r="5" cx="{x}" cy="{y(v):.1f}"/>')
    pic.add(f'<circle class="ink" r="5" cx="{xs[0]}" cy="{y(100):.1f}"/>')
    pic.text(268, y(sure[-1]) + 1, f"+{sure[-1] - 100:.0f}%", 19, 800, "red")
    pic.text(268, y(sure[-1]) + 19, "how sure it is", 14, 400, "dim")
    pic.text(268, y(quality[-1]) - 1, f"−{100 - quality[-1]:.0f}%", 19, 800)
    pic.text(268, y(quality[-1]) + 17, "image quality", 14, 400, "dim")
    pic.save("mri", FLOOR + 6)


def hq():
    """Changes arrive at a reviewer. 126 of 556 reviews said no (23%), so 3 of these 13 go back."""
    gate, lap = 215, 13
    css = ("@keyframes pass{0%{transform:translateX(0);opacity:0}5%,95%{opacity:1}100%{transform:translateX(410px);opacity:0}}"
           "@keyframes back{0%{transform:translateX(0);opacity:0}5%{opacity:1}49%{transform:translateX(200px)}"
           "53%{transform:translateX(200px)}95%{opacity:1}100%{transform:translate(0,76px);opacity:0}}"
           "@keyframes blush{0%,49%{opacity:1}50%,100%{opacity:0}}"
           f".p{{animation:pass {lap}s linear infinite}}.b{{animation:back {lap}s linear infinite}}.w{{animation:blush {lap}s linear infinite}}")
    pic = project("HQ, my own multi-agent system",
                  ["AI agents plan, write and ship their own software.", "None checks its own work: a second agent reviews each",
                   "change, and nearly 1 in 4 goes back."], css)
    pic.add(f'<path class="s-ink" stroke-width="2" d="M{gate} 22V178"/>')
    pic.text(gate, 12, "the reviewer", 13, 700, "ink", "middle")
    pic.text(0, 44, "written by one agent", 13, 400, "dim")
    pic.text(W, 44, "goes live", 13, 400, "dim", "end")
    pic.text(0, 192, "sent back to fix", 13, 400, "dim")
    for i in range(lap):
        part, y = (i + 0.35) / lap, 78 + (i * 5 % 3 - 1) * 13     # where on its lap this change is when nothing moves
        late = f'style="animation-delay:{-part * lap:.2f}s'
        if i in (2, 7, 11):
            home = 200 * part / 0.51 if part < 0.51 else 200 * (1 - part) / 0.47
            drop = 0 if part < 0.51 else 76 * (part - 0.53) / 0.47
            white = "" if part < 0.51 else ";opacity:0"
            pic.add(f'<g transform="translate(5 {y})"><g class="b" {late};transform:translate({home:.0f}px,{drop:.0f}px)">'
                    f'<circle class="red" r="5"/><circle class="ink w" r="5.4" {late}{white}"/></g></g>')
        else:
            pic.add(f'<g transform="translate(5 {y})"><circle class="ink p" r="5" {late};transform:translateX({410 * part:.0f}px)"/></g>')
    pic.save("hq")


OUT.mkdir(exist_ok=True)
name_picture("name", 846, 284, ["Mohamad", "El Jouzou"], 150, [122, 262], 1.7, 6.3, 3.1, 9000)
name_picture("name-phone", 420, 144, ["Mohamad", "El Jouzou"], 73, [62, 132], 1.25, 4.4, 2.4, 6000)
thesis()
meritocracy()
mri()
hq()
