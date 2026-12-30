"""Generates all local product & department artwork for Everything Market.

Everything is drawn locally with Pillow + numpy (no external images, no network).
Run:  python3 art.py
Outputs: static/img/products/<slug>.png, static/img/departments/<slug>.png
"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BASE = os.path.dirname(os.path.abspath(__file__))
OUT_PRODUCTS = os.path.join(BASE, "static", "img", "products")
OUT_DEPTS = os.path.join(BASE, "static", "img", "departments")


# ---------------------------------------------------------------- helpers
def hx(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def light(c, t):
    return mix(c, (255, 255, 255), t)


def dark(c, t):
    return mix(c, (0, 0, 0), t)


def rgba(c, a=255):
    if len(c) == 4:
        return (c[0], c[1], c[2], c[3] if a == 255 else a)
    return (c[0], c[1], c[2], a)


def rot_ellipse(cx, cy, rx, ry, deg, n=26):
    r = random.Random(int(cx + cy + deg))
    pts = []
    rad = math.radians(deg)
    for i in range(n):
        t = math.tau * i / n
        x = math.cos(t) * rx
        y = math.sin(t) * ry
        pts.append((cx + x * math.cos(rad) - y * math.sin(rad),
                    cy + x * math.sin(rad) + y * math.cos(rad)))
    return pts


class Canvas:
    """Draws in a 900x900 logical space, rendered at supersampled resolution."""

    def __init__(self, w=900, h=900, ss=2, bg_color=(16, 20, 30)):
        self.w, self.h, self.k = w, h, ss
        self.S = (w * ss, h * ss)
        self.img = Image.new("RGB", self.S, bg_color)
        self.d = ImageDraw.Draw(self.img, "RGBA")

    def _s(self, seq):
        return [v * self.k for v in seq]

    def rr(self, box, r, fill=None, outline=None, width=1):
        self.d.rounded_rectangle(self._s(box), radius=r * self.k, fill=fill, outline=outline,
                                 width=int(width * self.k))

    def ell(self, box, fill=None, outline=None, width=1):
        self.d.ellipse(self._s(box), fill=fill, outline=outline, width=int(width * self.k))

    def poly(self, pts, fill):
        self.d.polygon([(x * self.k, y * self.k) for x, y in pts], fill=fill)

    def line(self, pts, fill, width=2, joint="curve"):
        self.d.line([(x * self.k, y * self.k) for x, y in pts], fill=fill,
                    width=int(width * self.k), joint=joint)

    def arc(self, box, start, end, fill, width=2):
        self.d.arc(self._s(box), start, end, fill=fill, width=int(width * self.k))

    def chord(self, box, start, end, fill):
        self.d.chord(self._s(box), start, end, fill=fill)

    def shadow(self, box, blur=22, alpha=95, offset=(0, 24)):
        x0, y0, x1, y1 = box
        ox, oy = offset
        layer = Image.new("RGBA", self.S, (0, 0, 0, 0))
        dl = ImageDraw.Draw(layer)
        dl.ellipse(self._s([x0 + ox, y0 + oy, x1 + ox, y1 + oy]), fill=(0, 0, 0, alpha))
        layer = layer.filter(ImageFilter.GaussianBlur(blur * self.k))
        self.img = Image.alpha_composite(self.img.convert("RGBA"), layer).convert("RGB")
        self.d = ImageDraw.Draw(self.img, "RGBA")

    def finish(self, out_w, path):
        out = self.img.convert("RGB").resize((out_w, int(out_w * self.h / self.w)), Image.LANCZOS)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        out.save(path, "PNG", optimize=True)
        return out


def product_backdrop(accent_hex, w, h, seed=11):
    acc = hx(accent_hex)
    top = mix((19, 24, 38), acc, 0.20)
    bottom = mix((7, 10, 17), acc, 0.06)
    arr = np.zeros((h, w, 3), np.float32)
    yy = np.linspace(0, 1, h)[:, None, None]
    arr[:] = np.array(top, np.float32) * (1 - yy) + np.array(bottom, np.float32) * yy
    X, Y = np.meshgrid(np.linspace(0, 1, w), np.linspace(0, 1, h))
    # accent glow top-right
    d = np.sqrt((X - 0.80) ** 2 + (Y - 0.14) ** 2)
    glow = np.exp(-(d / 0.52) ** 2)[..., None] * 0.55
    arr = arr * (1 - glow) + np.array(light(acc, 0.18), np.float32) * glow
    # spotlight circle behind product
    d2 = np.sqrt((X - 0.50) ** 2 + (Y - 0.43) ** 2)
    circ = np.clip((0.37 - d2) / 0.012, 0, 1)[..., None] * 0.26
    arr = arr * (1 - circ) + np.array(light(acc, 0.42), np.float32) * circ
    # vignette
    dv = np.sqrt((X - 0.5) ** 2 + (Y - 0.5) ** 2)
    vig = np.clip((dv - 0.42) / 0.38, 0, 1)[..., None] * 0.5
    arr = arr * (1 - vig)
    rng = np.random.default_rng(seed)
    arr = arr + rng.normal(0, 1.1, (h, w, 1))
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def render_product(slug, accent_hex, draw_fn, seed=11):
    c = Canvas(900, 900, 2)
    c.img = product_backdrop(accent_hex, 1800, 1800, seed=seed)
    c.d = ImageDraw.Draw(c.img, "RGBA")
    draw_fn(c)
    return c.finish(800, os.path.join(OUT_PRODUCTS, slug + ".png"))


# ---------------------------------------------------------------- CARS
def _draw_car(c, style, body, accent):
    b, acc = hx(body), hx(accent)
    hi, lo = light(b, 0.25), dark(b, 0.28)
    glass, glass_hi = (150, 184, 214), (214, 232, 246)
    c.shadow([245, 706, 655, 762], blur=16, alpha=105)

    if style == "suv":
        body_pts = [(150, 648), (172, 592), (292, 574), (344, 468), (600, 462), (676, 566),
                    (748, 590), (762, 648), (748, 692), (162, 692)]
        wins = [[(318, 574), (362, 492), (470, 488), (470, 574)],
                [(486, 488), (586, 486), (642, 568), (486, 574)]]
        wheel_r, wheels = 62, [(300, 684), (612, 684)]
        head = (706, 600, 754, 622)
    elif style == "hatch":
        body_pts = [(178, 650), (198, 596), (332, 582), (398, 506), (578, 500), (654, 584),
                    (734, 604), (746, 650), (732, 692), (188, 692)]
        wins = [[(368, 582), (420, 522), (500, 518), (500, 582)],
                [(514, 518), (566, 516), (626, 580), (514, 582)]]
        wheel_r, wheels = 58, [(302, 686), (600, 686)]
        head = (700, 612, 742, 634)
    else:  # sedan
        body_pts = [(140, 650), (162, 608), (300, 592), (368, 514), (582, 508), (660, 588),
                    (756, 610), (766, 654), (748, 692), (150, 692)]
        wins = [[(332, 592), (386, 528), (462, 526), (462, 592)],
                [(478, 526), (566, 524), (626, 588), (478, 592)]]
        wheel_r, wheels = 58, [(292, 686), (618, 686)]
        head = (712, 618, 758, 640)

    c.poly(body_pts, rgba(b))
    c.poly([(160, 668), (748, 668), (746, 692), (160, 692)], rgba(lo))
    c.line([body_pts[1], body_pts[2]], rgba(hi), width=4)
    c.line([body_pts[2], body_pts[3]], rgba(hi), width=4)
    for w in wins:
        c.poly(w, rgba(glass))
        c.line([w[1], w[2]], rgba(glass_hi), width=4)
    c.line([(470, 592), (470, 678)], rgba(lo), width=3)
    c.rr((478, 612, 512, 622), 5, fill=rgba(lo))
    c.rr((552, 612, 586, 622), 5, fill=rgba(lo))
    c.rr(head, 8, fill=rgba(light(acc, 0.45)))
    c.rr((body_pts[0][0] + 2, body_pts[0][1] - 30, body_pts[0][0] + 22, body_pts[0][1] - 8), 6,
         fill=(214, 66, 52, 255))
    for (cx, cy) in wheels:
        c.ell([cx - wheel_r, cy - wheel_r, cx + wheel_r, cy + wheel_r], fill=(18, 20, 26, 255))
        c.ell([cx - wheel_r + 12, cy - wheel_r + 12, cx + wheel_r - 12, cy + wheel_r - 12],
              fill=(52, 56, 66, 255))
        c.ell([cx - wheel_r + 26, cy - wheel_r + 26, cx + wheel_r - 26, cy + wheel_r - 26],
              fill=rgba(light(b, 0.55)))
        c.ell([cx - 12, cy - 12, cx + 12, cy + 12], fill=rgba(acc))


# ---------------------------------------------------------------- FOOD
def _draw_plate(c, accent):
    rng = random.Random(7)
    c.shadow([210, 716, 690, 796], blur=22, alpha=100)
    c.ell([178, 188, 722, 732], fill=(243, 239, 230, 255))
    c.ell([208, 218, 692, 702], fill=(232, 227, 216, 255))
    c.ell([240, 250, 660, 670], fill=(247, 244, 238, 255))
    c.ell([268, 278, 632, 642], fill=(201, 96, 31, 255))
    for _ in range(110):
        ang = rng.uniform(0, math.tau)
        r = rng.uniform(0, 158)
        x, y = 450 + math.cos(ang) * r, 460 + math.sin(ang) * r * 0.95
        col = rng.choice([(219, 116, 46), (175, 76, 24), (232, 138, 62), (188, 84, 28), (240, 158, 84)])
        s = rng.uniform(3.5, 8.5)
        c.ell([x - s, y - s * 0.7, x + s, y + s * 0.7], fill=rgba(col))
    # fried plantains
    for (px, py, ang) in [(556, 356, 28), (590, 408, 44), (536, 414, 4), (596, 462, 60)]:
        c.poly(rot_ellipse(px, py, 52, 19, ang), rgba((232, 176, 58)))
        c.poly(rot_ellipse(px - 2, py - 4, 34, 7, ang), rgba((248, 208, 104)))
        c.line([(px - 30, py + 6), (px + 30, py - 6)], rgba((186, 130, 36)), width=3)
    # grilled chicken
    for (px, py) in [(332, 548), (388, 592)]:
        c.ell([px - 42, py - 30, px + 42, py + 30], fill=(138, 74, 36, 255))
        c.ell([px - 26, py - 22, px + 12, py - 2], fill=(176, 104, 58, 255))
        c.arc([px - 30, py - 22, px + 20, py + 16], 200, 320, fill=(96, 48, 20, 255), width=4)
    # garnish
    for _ in range(22):
        ang = rng.uniform(0, math.tau)
        r = rng.uniform(70, 175)
        x, y = 450 + math.cos(ang) * r * 0.8, 460 + math.sin(ang) * r
        c.ell([x - 6, y - 6, x + 6, y + 6], fill=(84, 152, 76, 255) if rng.random() < 0.7 else (188, 40, 34, 255))
    # coleslaw scoop
    c.ell([470, 520, 560, 580], fill=(244, 240, 226, 255))
    for _ in range(10):
        x, y = rng.uniform(486, 544), rng.uniform(532, 568)
        c.line([(x, y), (x + rng.uniform(8, 18), y + rng.uniform(-6, 6))], (214, 206, 186, 255), width=3)


def _draw_skewers(c, accent):
    c.shadow([200, 716, 700, 792], blur=22, alpha=100)
    c.ell([168, 196, 732, 724], fill=(240, 236, 226, 255))
    c.ell([196, 224, 704, 696], fill=(230, 225, 214, 255))
    ys = [352, 448, 544]
    for i, y in enumerate(ys):
        c.line([(182, y + 4), (718, y - 4)], (214, 178, 122, 255), width=7)
        for j in range(6):
            cx = 292 + j * 60 + (i % 2) * 8
            kind = (j + i) % 3
            if kind == 0:
                c.rr((cx - 27, y - 27, cx + 27, y + 27), 14, fill=(122, 59, 34, 255))
                c.rr((cx - 18, y - 19, cx + 4, y - 2), 8, fill=(166, 92, 50, 255))
            elif kind == 1:
                c.rr((cx - 24, y - 24, cx + 24, y + 24), 11, fill=(242, 230, 212, 255))
                c.rr((cx - 24, y - 24, cx + 24, y + 24), 11, outline=(210, 188, 156, 255), width=3)
            else:
                c.rr((cx - 23, y - 23, cx + 23, y + 23), 12, fill=(206, 68, 42, 255))
                c.rr((cx - 14, y - 15, cx + 2, y - 3), 6, fill=(236, 110, 76, 255))
        # yaji dust freckles
        rng = random.Random(i + 3)
        for _ in range(26):
            x = rng.uniform(260, 640)
            yy = y + rng.uniform(-30, 30)
            c.ell([x - 3, yy - 3, x + 3, yy + 3], fill=(196, 96, 40, 255))
    # spice bowl
    c.ell([560, 622, 710, 742], fill=(46, 50, 60, 255))
    c.ell([578, 636, 692, 722], fill=(170, 74, 38, 255))
    c.ell([596, 650, 644, 676], fill=(206, 112, 60, 255))


def _draw_basket(c, accent):
    c.shadow([190, 730, 710, 800], blur=24, alpha=100)
    c.arc([302, 286, 598, 560], 180, 360, fill=(138, 93, 48, 255), width=22)
    # tomatoes
    for (x, y, r) in [(352, 462, 52), (446, 444, 56), (528, 474, 46)]:
        c.ell([x - r, y - r, x + r, y + r], fill=(208, 52, 40, 255))
        c.ell([x - r * 0.52, y - r * 0.6, x - r * 0.05, y - r * 0.08], fill=(240, 112, 92, 255))
        c.line([(x, y - r * 0.72), (x, y - r * 0.95)], (60, 110, 50, 255), width=5)
        for ang in range(0, 360, 72):
            x2 = x + math.cos(math.radians(ang)) * 12
            y2 = y - r * 0.82 + math.sin(math.radians(ang)) * 8
            c.line([(x, y - r * 0.82), (x2, y2)], (60, 110, 50, 255), width=4)
    # tatashe peppers
    for (x, y, ang, col) in [(292, 420, -30, (196, 44, 32)), (566, 404, 32, (186, 38, 30)),
                             (470, 386, 8, (62, 138, 70))]:
        c.poly(rot_ellipse(x, y, 72, 23, ang), rgba(col))
        c.poly(rot_ellipse(x - 4, y - 5, 46, 8, ang), rgba(light(col, 0.28)))
    # onion
    c.ell([556, 462, 650, 558], fill=(222, 176, 92, 255))
    c.arc([572, 478, 634, 542], 250, 80, fill=(186, 140, 62, 255), width=4)
    c.line([(603, 462), (603, 486)], (150, 110, 50, 255), width=5)
    # basket body
    top_y, bot_y = 520, 772
    c.poly([(230, top_y), (670, top_y), (716, bot_y), (184, bot_y)], rgba((176, 122, 66)))
    for y in range(552, bot_y, 34):
        t = (y - top_y) / (bot_y - top_y)
        xl = 230 + (184 - 230) * t
        xr = 670 + (716 - 670) * t
        c.line([(xl + 6, y), (xr - 6, y)], (128, 86, 42, 255), width=6)
    for t in [i / 12 for i in range(1, 12)]:
        xt = 230 + 440 * t
        xb = 184 + 532 * t
        c.line([(xt, top_y + 4), (xb, bot_y - 4)], (146, 98, 50, 255), width=5)
    # rim
    c.rr((198, 486, 702, 550), 30, fill=(138, 93, 48, 255))
    c.line([(238, 502), (662, 502)], (204, 156, 96, 255), width=7)


def _draw_bento(c, accent):
    rng = random.Random(5)
    c.shadow([170, 716, 730, 800], blur=24, alpha=100)
    c.rr((170, 266, 730, 734), 42, fill=(36, 41, 50, 255))
    c.rr((190, 286, 710, 714), 30, fill=(54, 60, 72, 255))
    boxes = [(210, 306, 440, 488), (460, 306, 690, 488), (210, 508, 440, 690), (460, 508, 690, 690)]
    for b in boxes:
        c.rr(b, 22, fill=(244, 240, 231, 255))
    # jollof rice
    c.rr((224, 320, 426, 474), 16, fill=(206, 102, 38, 255))
    for _ in range(55):
        x, y = rng.uniform(238, 412), rng.uniform(334, 460)
        s = rng.uniform(3, 6)
        c.ell([x - s, y - s * 0.7, x + s, y + s * 0.7],
              fill=rng.choice([(226, 126, 54), (182, 82, 28), (240, 150, 74)]))
    # grilled protein + greens
    c.rr((474, 320, 676, 474), 16, fill=(238, 233, 222, 255))
    for (x, y) in [(524, 366), (586, 356), (632, 392), (548, 428), (614, 432)]:
        c.rr((x - 27, y - 21, x + 27, y + 21), 11, fill=(150, 84, 42, 255))
        c.rr((x - 18, y - 14, x + 2, y - 2), 6, fill=(188, 112, 62, 255))
    for (x, y) in [(492, 448), (508, 340), (652, 452)]:
        c.ell([x - 16, y - 11, x + 16, y + 11], fill=(86, 150, 82, 255))
    # grains with peas
    c.rr((224, 522, 426, 676), 16, fill=(230, 210, 156, 255))
    for _ in range(40):
        x, y = rng.uniform(238, 412), rng.uniform(536, 662)
        s = rng.uniform(3, 5.5)
        c.ell([x - s, y - s, x + s, y + s],
              fill=(96, 150, 76, 255) if rng.random() < 0.25 else (212, 188, 128, 255))
    # fruit / veg
    c.rr((474, 522, 676, 676), 16, fill=(244, 240, 231, 255))
    for (x, y, r, col) in [(516, 570, 24, (206, 56, 42)), (566, 602, 22, (210, 62, 46)),
                           (622, 566, 26, (96, 158, 84)), (628, 630, 20, (232, 188, 66))]:
        c.ell([x - r, y - r, x + r, y + r], fill=rgba(col))
        c.ell([x - r * 0.5, y - r * 0.55, x - r * 0.1, y - r * 0.15], fill=rgba(light(col, 0.35)))
    # cutlery hint
    c.rr((600, 240, 690, 258), 9, fill=(150, 156, 168, 255))


# ---------------------------------------------------------------- CLOTHES
def _draw_shirt(c, acct):
    b = hx("#cbb693")
    hi, lo = light(b, 0.24), dark(b, 0.2)
    c.shadow([270, 692, 630, 760], blur=18, alpha=95)
    pts = [(305, 205), (398, 188), (450, 236), (502, 188), (595, 205),
           (668, 272), (774, 430), (706, 492), (642, 404), (642, 702),
           (258, 702), (258, 404), (194, 492), (126, 430), (232, 272)]
    c.poly(pts, rgba(b))
    # cuffs
    c.line([(126, 430), (194, 492)], rgba(lo), width=7)
    c.line([(774, 430), (706, 492)], rgba(lo), width=7)
    # hem
    c.line([(258, 686), (642, 686)], rgba(lo), width=4)
    # placket
    c.rr((432, 240, 468, 700), 2, fill=rgba(hi))
    for y in (300, 380, 460, 540, 620):
        c.ell([443, y - 7, 457, y + 7], fill=rgba(dark(b, 0.45)))
    # collar wings
    c.poly([(398, 188), (450, 236), (430, 270), (382, 222)], rgba(light(b, 0.14)))
    c.poly([(502, 188), (450, 236), (470, 270), (518, 222)], rgba(light(b, 0.14)))
    c.line([(398, 188), (450, 236)], rgba(lo), width=4)
    c.line([(502, 188), (450, 236)], rgba(lo), width=4)
    # pocket
    c.rr((492, 342, 580, 434), 10, outline=rgba(lo), width=4)
    # soft folds
    c.line([(312, 440), (328, 642)], rgba(hi, 150), width=5)
    c.line([(580, 452), (568, 640)], rgba(lo, 110), width=5)
    c.line([(300, 560), (420, 574)], rgba(lo, 70), width=4)


def _draw_tee(c, acct):
    b = hx("#f1efe9")
    hi, lo = light(b, 0.4), dark(b, 0.12)
    c.shadow([290, 692, 610, 760], blur=18, alpha=95)
    pts = [(300, 225), (398, 205), (450, 245), (502, 205), (600, 225),
           (690, 320), (620, 410), (590, 372), (592, 700), (308, 700),
           (310, 372), (280, 410), (210, 320)]
    c.poly(pts, rgba(b))
    c.arc([398, 190, 502, 272], 18, 162, fill=rgba(dark(b, 0.3)), width=7)
    c.line([(690, 320), (620, 410)], rgba(lo), width=6)
    c.line([(210, 320), (280, 410)], rgba(lo), width=6)
    c.line([(308, 686), (592, 686)], rgba(lo), width=4)
    c.rr((490, 352, 548, 420), 8, outline=rgba(lo), width=3)
    c.line([(320, 420), (334, 630)], rgba(lo, 70), width=4)
    c.line([(560, 440), (552, 620)], rgba(lo, 60), width=4)


def _draw_sneaker(c, art):
    b, acc = hx(art.get("body", "#eeede8")), hx(art.get("accent", "#b23a8b"))
    hi, lo = light(b, 0.4), dark(b, 0.2)
    c.shadow([170, 640, 745, 708], blur=16, alpha=95)
    upper = [(190, 600), (170, 520), (225, 468), (305, 452), (360, 378), (448, 362),
             (528, 408), (648, 458), (742, 492), (762, 552), (742, 602)]
    c.poly(upper, rgba(b))
    c.poly([(650, 470), (742, 492), (762, 552), (742, 602), (618, 602), (612, 520)], rgba(light(b, 0.1)))
    c.poly([(190, 600), (170, 520), (225, 468), (272, 470), (262, 602)], rgba(dark(b, 0.14)))
    c.poly([(262, 468), (305, 452), (360, 378), (448, 362), (472, 396), (392, 404), (350, 468), (300, 482)],
           rgba(dark(b, 0.08)))
    for i in range(4):
        x, y = 392 + i * 26, 398 + i * 12
        c.line([(x, y), (x + 38, y - 22)], (255, 255, 255, 235), width=7)
    c.line([(468, 466), (540, 498), (636, 520)], rgba(acc), width=17)
    c.poly([(150, 598), (762, 598), (784, 632), (768, 664), (196, 664), (150, 636)], rgba((247, 245, 240)))
    c.line([(162, 630), (778, 630)], rgba(dark(b, 0.24)), width=4)
    c.line([(202, 654), (764, 654)], rgba((96, 98, 104)), width=6)


def _draw_loafer(c, art):
    b, acc = hx(art.get("body", "#a26a3b")), hx(art.get("accent", "#b23a8b"))
    hi, lo = light(b, 0.24), dark(b, 0.3)
    c.shadow([160, 640, 750, 708], blur=16, alpha=95)
    upper = [(190, 612), (178, 556), (230, 520), (300, 508), (330, 450), (400, 470),
             (470, 500), (600, 520), (710, 540), (764, 566), (756, 612)]
    c.poly(upper, rgba(b))
    c.poly([(560, 514), (710, 540), (764, 566), (756, 612), (540, 612)], rgba(light(b, 0.1)))
    c.line([(612, 520), (598, 612)], rgba(lo), width=4)
    c.poly([(360, 470), (470, 500), (462, 526), (352, 496)], rgba(dark(b, 0.2)))
    c.line([(230, 520), (300, 508)], rgba(hi), width=4)
    c.line([(300, 508), (330, 450)], rgba(hi), width=4)
    c.poly([(166, 606), (756, 606), (772, 634), (760, 656), (186, 656), (156, 636)], rgba((40, 34, 28)))
    c.line([(170, 614), (760, 614)], rgba((150, 112, 72)), width=4)
    c.line([(205, 540), (205, 606)], rgba(lo), width=3)


# ---------------------------------------------------------------- GADGETS
def _draw_phone(c, art):
    b, acc = hx(art.get("body", "#5b4a78")), hx(art.get("accent", "#2563eb"))
    c.shadow([268, 748, 632, 800], blur=24, alpha=100)
    c.rr((288, 150, 612, 762), 66, fill=rgba(b), outline=rgba(light(b, 0.4)), width=5)
    c.poly([(300, 178), (432, 156), (330, 420), (296, 398)], rgba((255, 255, 255, 26)))
    c.rr((316, 182, 500, 372), 44, fill=rgba(dark(b, 0.25)), outline=rgba(light(b, 0.25)), width=3)
    for (cx, cy) in [(376, 242), (444, 242), (376, 312)]:
        c.ell([cx - 34, cy - 34, cx + 34, cy + 34], fill=(16, 18, 24, 255))
        c.ell([cx - 25, cy - 25, cx + 25, cy + 25], fill=(40, 46, 62, 255))
        c.ell([cx - 12, cy - 12, cx + 12, cy + 12], fill=(18, 22, 38, 255))
        c.ell([cx - 22, cy - 22, cx - 8, cy - 8], fill=(130, 160, 200, 210))
    c.ell([436, 302, 468, 334], fill=(246, 236, 200, 255))
    c.ell([410, 468, 490, 548], outline=rgba(light(b, 0.42)), width=6)
    c.ell([432, 490, 468, 526], fill=rgba(light(b, 0.28)))
    c.line([(300, 190), (300, 720)], rgba((255, 255, 255, 46)), width=3)
    c.line([(600, 190), (600, 720)], rgba((0, 0, 0, 50)), width=4)


def _draw_laptop(c, art):
    c.shadow([120, 614, 780, 672], blur=20, alpha=100)
    c.rr((200, 168, 700, 558), 20, fill=(24, 27, 34, 255))
    c.rr((216, 184, 684, 542), 10, fill=(24, 38, 66, 255))
    c.poly([(220, 188), (680, 188), (680, 330), (220, 430)], rgba((64, 118, 214, 70)))
    c.poly([(220, 430), (680, 330), (680, 430), (220, 540)], rgba((120, 88, 220, 46)))
    c.rr((250, 224, 470, 300), 12, fill=(255, 255, 255, 34))
    c.rr((250, 318, 400, 342), 8, fill=(255, 255, 255, 54))
    c.rr((250, 356, 370, 380), 8, fill=(255, 255, 255, 30))
    c.rr((500, 224, 650, 382), 14, fill=rgba(light((37, 99, 235), 0.35), 180))
    c.rr((250, 438, 640, 452), 6, fill=(255, 255, 255, 26))
    c.rr((250, 470, 560, 484), 6, fill=(255, 255, 255, 18))
    c.ell([442, 172, 458, 188], fill=(58, 64, 76, 255))
    c.poly([(126, 560), (774, 560), (828, 618), (72, 618)], rgba((206, 211, 220)))
    c.line([(126, 560), (774, 560)], rgba((240, 242, 246)), width=5)
    c.rr((388, 570, 512, 584), 5, fill=(150, 156, 168, 255))
    c.poly([(72, 618), (828, 618), (812, 634), (88, 634)], rgba((146, 152, 164)))
    c.poly([(140, 566), (420, 566), (330, 612), (92, 612)], rgba((255, 255, 255, 56)))


def _draw_headphones(c, art):
    b, acc = hx(art.get("body", "#23262d")), hx(art.get("accent", "#2563eb"))
    hi, lo = light(b, 0.3), dark(b, 0.3)
    c.shadow([222, 688, 678, 758], blur=24, alpha=100)
    c.arc([190, 168, 710, 688], 188, 352, fill=rgba(b), width=48)
    c.arc([196, 172, 704, 682], 190, 350, fill=rgba(light(b, 0.42)), width=5)
    c.arc([238, 214, 662, 642], 196, 344, fill=rgba(lo), width=14)
    for x0 in (158, 562):
        c.rr((x0, 360, x0 + 180, 630), 84, fill=rgba(b), outline=rgba(light(b, 0.34)), width=4)
        c.rr((x0 + 28, 388, x0 + 152, 602), 62, fill=rgba(lo))
        c.rr((x0 + 52, 415, x0 + 128, 575), 38, fill=rgba(dark(b, 0.5)))
        c.arc([x0 + 16, 376, x0 + 164, 616], 240, 292, fill=rgba((255, 255, 255, 70)), width=6)
        c.ell([x0 + 76, 468, x0 + 104, 496], outline=rgba(acc), width=5)
    c.rr((222, 328, 264, 412), 18, fill=rgba(lo))
    c.rr((636, 328, 678, 412), 18, fill=rgba(lo))


def _draw_watch(c, art):
    b, acc = hx(art.get("body", "#1c1e24")), hx(art.get("accent", "#2563eb"))
    c.shadow([300, 758, 600, 808], blur=22, alpha=100)
    c.rr((352, 106, 548, 332), 44, fill=(56, 60, 70, 255))
    c.rr((352, 568, 548, 794), 44, fill=(56, 60, 70, 255))
    for y in (164, 200, 236):
        c.line([(384, y), (516, y)], (76, 82, 96, 255), width=4)
    for y in (664, 700, 736):
        c.line([(384, y), (516, y)], (76, 82, 96, 255), width=4)
    c.rr((286, 238, 614, 662), 104, fill=rgba(light(b, 0.34)))
    c.rr((298, 250, 602, 650), 94, fill=(11, 14, 22, 255))
    c.rr((314, 266, 586, 634), 82, fill=rgba(mix(acc, (10, 14, 24), 0.5)))
    c.rr((610, 402, 636, 472), 10, fill=rgba(light(b, 0.42)))
    c.arc([346, 306, 476, 436], 0, 280, fill=rgba(light(acc, 0.62)), width=14)
    c.arc([424, 400, 556, 532], 150, 40, fill=rgba(light(acc, 0.85)), width=13)
    c.line([(450, 452), (450, 366)], rgba(light(b, 0.55)), width=10)
    c.line([(450, 452), (508, 482)], rgba(light(b, 0.55)), width=10)
    c.ell([438, 440, 462, 464], fill=(255, 255, 255, 255))


# ---------------------------------------------------------------- HOME
def _draw_lamp(c, art):
    acc = hx(art.get("accent", "#0e8f8a"))
    c.shadow([300, 726, 600, 786], blur=22, alpha=100)
    c.ell([210, 70, 690, 500], fill=(255, 212, 146, 34))
    c.ell([338, 704, 562, 762], fill=(56, 50, 44, 255))
    c.ell([370, 716, 530, 750], fill=(86, 78, 68, 255))
    c.rr((432, 296, 468, 726), 14, fill=(176, 122, 66, 255))
    c.rr((438, 300, 448, 726), 5, fill=(212, 158, 98, 255))
    c.poly([(332, 168), (568, 168), (628, 344), (272, 344)], rgba((244, 234, 214)))
    c.poly([(272, 344), (628, 344), (602, 296), (298, 296)], rgba((255, 224, 170, 120)))
    c.ell([332, 148, 568, 196], fill=(224, 212, 190, 255))
    c.ell([272, 326, 628, 366], fill=(255, 236, 196, 255))
    c.poly([(298, 362), (602, 362), (688, 560), (212, 560)], rgba((255, 214, 150, 18)))
    c.line([(300, 200), (296, 330)], rgba((255, 255, 255, 70)), width=4)


def _draw_dinnerware(c, art):
    acc = hx(art.get("accent", "#0e8f8a"))
    rng = random.Random(9)
    c.shadow([205, 722, 695, 792], blur=22, alpha=100)
    c.ell([210, 566, 690, 696], fill=(222, 218, 208, 255))
    c.ell([228, 528, 672, 648], fill=(238, 234, 225, 255))
    c.ell([250, 488, 650, 596], fill=(246, 242, 234, 255))
    c.ell([268, 502, 632, 584], fill=(231, 227, 216, 255))
    c.ell([250, 488, 650, 596], outline=(206, 202, 192, 255), width=4)
    # bowl
    c.chord([288, 356, 612, 512], 0, 180, fill=(236, 232, 222, 255))
    c.ell([288, 298, 612, 436], fill=(250, 247, 240, 255))
    c.ell([312, 318, 588, 418], fill=(226, 222, 211, 255))
    c.ell([288, 298, 612, 436], outline=rgba(acc), width=7)
    c.ell([304, 308, 596, 428], outline=(212, 208, 197, 255), width=3)
    for _ in range(26):
        ang = rng.uniform(0, math.tau)
        r = rng.uniform(30, 140)
        x, y = 450 + math.cos(ang) * r, 346 + math.sin(ang) * r * 0.34
        c.ell([x - 3, y - 2, x + 3, y + 2], fill=(196, 190, 178, 255))
    for _ in range(24):
        x, y = rng.uniform(290, 610), rng.uniform(520, 580)
        c.ell([x - 3, y - 2, x + 3, y + 2], fill=(198, 193, 182, 255))


def _draw_purifier(c, art):
    acc = hx(art.get("accent", "#0e8f8a"))
    c.shadow([300, 726, 600, 786], blur=22, alpha=100)
    c.rr((300, 240, 600, 742), 70, fill=(232, 233, 228, 255))
    c.ell([300, 198, 600, 292], fill=(246, 246, 242, 255))
    c.ell([346, 220, 554, 270], fill=(56, 60, 68, 255))
    c.ell([366, 230, 534, 260], fill=(40, 44, 52, 255))
    c.rr((330, 322, 570, 700), 44, fill=(245, 245, 241, 255))
    for y in range(356, 646, 36):
        c.rr((358, y, 542, y + 14), 7, fill=(198, 200, 196, 255))
    c.ell([430, 658, 470, 698], fill=rgba(acc))
    c.ell([437, 665, 463, 691], fill=(255, 255, 255, 130))
    c.poly([(300, 304), (328, 322), (328, 700), (300, 742)], rgba((0, 0, 0, 26)))
    c.line([(330, 300), (330, 690)], rgba((255, 255, 255, 120)), width=3)


def _draw_chair(c, art):
    acc = hx(art.get("accent", "#0e8f8a"))
    wood, wood_hi = (176, 122, 66), (210, 156, 96)
    rattan, rattan_lo = (211, 179, 132), (168, 134, 92)
    c.shadow([240, 716, 660, 788], blur=22, alpha=100)
    for (x1, x2) in [(306, 330), (594, 570)]:
        c.line([(x1, 600), (x2, 726)], rgba(wood), width=16)
    c.line([(330, 646), (570, 646)], rgba(wood), width=10)
    # woven shell
    c.ell([270, 148, 630, 590], fill=rgba(rattan))
    for inset in range(40, 150, 38):
        c.ell([270 + inset, 148 + inset, 630 - inset, 590 - inset], outline=rgba(rattan_lo), width=4)
    for ang in range(0, 360, 45):
        x = 450 + math.cos(math.radians(ang)) * 170
        y = 369 + math.sin(math.radians(ang)) * 208
        c.line([(450, 380), (x, y)], rgba(rattan_lo), width=3)
    # seat
    c.rr((272, 520, 628, 626), 44, fill=rgba(rattan))
    c.rr((272, 520, 628, 564), 30, fill=rgba(light(rattan, 0.18)))
    c.line([(284, 592), (616, 592)], rgba(rattan_lo), width=4)
    c.arc([296, 186, 604, 560], 206, 250, fill=rgba((255, 255, 255, 50)), width=8)
    c.ell([430, 430, 470, 470], outline=rgba(acc), width=5)


# ---------------------------------------------------------------- DIGITAL
def _draw_browser(c, art):
    acc = hx(art.get("accent", "#6d4aff"))
    c.shadow([170, 716, 730, 790], blur=24, alpha=95)
    c.rr((150, 170, 750, 712), 26, fill=(250, 249, 246, 255))
    c.rr((150, 170, 750, 262), 26, fill=(238, 236, 230, 255))
    c.rr((150, 236, 750, 262), 0, fill=(238, 236, 230, 255))
    for i, col in enumerate([(235, 106, 94), (243, 191, 79), (97, 197, 114)]):
        c.ell([186 + i * 38, 204, 210 + i * 38, 228], fill=rgba(col))
    c.rr((330, 198, 600, 232), 17, fill=(255, 255, 255, 255))
    # sidebar
    c.rr((178, 292, 300, 684), 18, fill=(242, 240, 234, 255))
    for y in range(322, 660, 40):
        c.rr((198, y, 280, y + 14), 7, fill=(210, 206, 196, 255))
    # hero banner
    c.rr((325, 292, 722, 388), 16, fill=rgba(mix(acc, (255, 255, 255), 0.74)))
    c.rr((350, 316, 520, 338), 11, fill=rgba(acc))
    c.rr((350, 350, 458, 362), 6, fill=rgba(light(acc, 0.36)))
    c.rr((630, 322, 700, 358), 12, fill=rgba(acc))
    # product grid
    for (x, y) in [(325, 410), (530, 410), (325, 548), (530, 548)]:
        c.rr((x, y, x + 192, y + 118), 14, fill=(246, 244, 238, 255))
        c.rr((x + 14, y + 14, x + 178, y + 70), 10, fill=rgba(mix(acc, (255, 255, 255), 0.56)))
        c.rr((x + 14, y + 82, x + 110, y + 94), 6, fill=(198, 194, 184, 255))
        c.rr((x + 140, y + 80, x + 178, y + 98), 9, fill=rgba(acc))
    # sticker badge
    c.ell([612, 116, 744, 248], fill=rgba(acc), outline=(20, 22, 30, 255), width=6)
    c.ell([626, 130, 730, 234], outline=(255, 255, 255, 170), width=4)
    c.line([(660, 182), (696, 182)], (255, 255, 255, 255), width=10)
    c.line([(678, 164), (678, 200)], (255, 255, 255, 255), width=10)


def _draw_notion(c, art):
    acc = hx(art.get("accent", "#6d4aff"))
    c.shadow([170, 716, 730, 790], blur=24, alpha=95)
    c.rr((170, 165, 730, 715), 24, fill=(250, 249, 246, 255))
    c.rr((170, 165, 300, 715), 24, fill=(242, 240, 234, 255))
    c.rr((294, 190, 302, 714), 0, fill=(236, 232, 224, 255))
    c.rr((206, 198, 262, 254), 12, fill=rgba(acc))
    for y in range(300, 690, 38):
        c.rr((194, y, 272, y + 12), 6, fill=(212, 208, 198, 255))
    c.rr((336, 205, 640, 240), 12, fill=(38, 40, 48, 255))
    c.rr((336, 262, 470, 282), 9, fill=(202, 198, 188, 255))
    for i, y in enumerate([320, 390, 460, 530]):
        filled = i < 2
        c.rr((340, y, 366, y + 26), 8, fill=rgba(acc) if filled else (255, 255, 255, 255),
             outline=rgba(acc), width=4)
        c.rr((386, y + 5, 680 - i * 26, y + 19), 7, fill=(216, 212, 202, 255))
    c.rr((336, 590, 690, 668), 14, fill=rgba(mix(acc, (255, 255, 255), 0.82)))
    c.rr((356, 608, 560, 626), 8, fill=rgba(acc))
    c.rr((356, 638, 640, 650), 6, fill=rgba(light(acc, 0.32)))


def _draw_docstack(c, art):
    acc = hx(art.get("accent", "#6d4aff"))
    c.shadow([170, 752, 730, 810], blur=24, alpha=95)
    c.rr((300, 168, 710, 718), 20, fill=(224, 221, 212, 255))
    c.rr((230, 212, 660, 768), 20, fill=(240, 238, 232, 255))
    c.rr((160, 256, 590, 806), 20, fill=(252, 251, 248, 255))
    c.poly([(538, 256), (590, 308), (538, 308)], rgba((222, 219, 210)))
    c.rr((200, 306, 480, 336), 12, fill=rgba(acc))
    c.rr((200, 356, 380, 372), 7, fill=(206, 202, 192, 255))
    for y in range(402, 600, 28):
        w = 330 if (y // 28) % 3 else 250
        c.rr((200, y, 200 + w, y + 12), 6, fill=(218, 214, 204, 255))
    c.rr((200, 612, 530, 658), 10, fill=(242, 240, 234, 255))
    c.line([(200, 626), (530, 626)], (224, 220, 210, 255), width=3)
    c.line([(210, 736), (240, 714), (266, 742), (296, 708), (322, 738), (352, 716)],
           rgba((40, 42, 50)), width=5)
    c.ell([428, 686, 540, 798], outline=rgba(acc), width=8)
    c.ell([460, 718, 508, 766], fill=rgba(mix(acc, (255, 255, 255), 0.5)))
    c.rr((628, 372, 690, 560), 10, fill=rgba(acc))
    c.rr((642, 402, 676, 416), 6, fill=(255, 255, 255, 180))
    c.rr((642, 430, 676, 444), 6, fill=(255, 255, 255, 130))


def _draw_calendar(c, art):
    acc = hx(art.get("accent", "#6d4aff"))
    c.shadow([170, 716, 730, 790], blur=24, alpha=95)
    c.rr((180, 170, 720, 720), 26, fill=(250, 249, 246, 255))
    c.rr((180, 170, 720, 282), 26, fill=rgba(acc))
    c.rr((180, 252, 720, 282), 0, fill=rgba(acc))
    for x in (286, 614):
        c.rr((x - 14, 140, x + 14, 200), 11, fill=(58, 60, 70, 255))
        c.ell([x - 20, 130, x + 20, 158], fill=(58, 60, 70, 255))
    c.rr((220, 208, 420, 236), 11, fill=(255, 255, 255, 195))
    c.rr((556, 206, 680, 232), 10, fill=(255, 255, 255, 115))
    for i in range(7):
        cx = 224 + i * 68
        c.rr((cx, 302, cx + 40, 314), 5, fill=(202, 198, 188, 255))
    highlights = {(1, 2), (2, 3), (2, 4), (3, 5), (4, 1)}
    for r in range(5):
        for col in range(7):
            x, y = 214 + col * 68, 334 + r * 68
            filled = (r, col) in highlights
            c.rr((x, y, x + 52, y + 52), 12, fill=rgba(acc) if filled else (241, 239, 233, 255))
            if filled:
                c.rr((x + 12, y + 20, x + 40, y + 30), 5, fill=(255, 255, 255, 200))
            else:
                c.rr((x + 12, y + 20, x + 32, y + 28), 4, fill=(212, 208, 198, 255))


def _draw_placeholder(c, art):
    c.shadow([250, 706, 650, 772], blur=20, alpha=90)
    c.rr((270, 230, 630, 700), 36, fill=(236, 232, 222, 255))
    c.rr((270, 230, 630, 420), 36, fill=(210, 205, 192, 255))
    c.line([(300, 500), (600, 500)], (198, 192, 178, 255), width=6)
    c.line([(300, 550), (520, 550)], (212, 206, 192, 255), width=6)


DRAW_FNS = {
    "plate": _draw_plate, "skewers": _draw_skewers, "basket": _draw_basket, "bento": _draw_bento,
    "shirt": _draw_shirt, "tee": _draw_tee, "sneaker": _draw_sneaker, "loafer": _draw_loafer,
    "phone": _draw_phone, "laptop": _draw_laptop, "headphones": _draw_headphones, "watch": _draw_watch,
    "lamp": _draw_lamp, "dinnerware": _draw_dinnerware, "purifier": _draw_purifier, "chair": _draw_chair,
    "browser": _draw_browser, "notion": _draw_notion, "docstack": _draw_docstack, "calendar": _draw_calendar,
    "placeholder": _draw_placeholder,
}


# ---------------------------------------------------------------- banners
def make_banner(slug, accent_hex, seed=3):
    w, h = 1600, 520
    acc = hx(accent_hex)
    top = mix((15, 19, 32), acc, 0.45)
    bottom = mix((8, 11, 20), acc, 0.10)
    arr = np.zeros((h, w, 3), np.float32)
    xx = np.linspace(0, 1, w)[None, :, None]
    yy = np.linspace(0, 1, h)[:, None, None]
    t = np.clip(xx * 0.65 + yy * 0.55, 0, 1)
    arr[:] = np.array(top, np.float32) * (1 - t) + np.array(bottom, np.float32) * t
    X, Y = np.meshgrid(np.linspace(0, 1, w), np.linspace(0, 1, h))
    d = np.sqrt((X - 0.86) ** 2 + (Y - 0.1) ** 2)
    glow = np.exp(-(d / 0.42) ** 2)[..., None] * 0.75
    arr = arr * (1 - glow) + np.array(light(acc, 0.22), np.float32) * glow
    rng = np.random.default_rng(seed)
    # diagonal ribbon
    band = np.clip(1 - np.abs((X * 1.6 + Y) - 1.12) / 0.12, 0, 1)[..., None] * 0.10
    arr = arr * (1 - band) + np.array(light(acc, 0.5), np.float32) * band
    # soft circles
    for (cx, cy, r, a) in [(0.08, 0.9, 0.5, 0.14), (0.42, -0.2, 0.35, 0.10), (0.72, 0.95, 0.4, 0.12)]:
        dc = np.sqrt((X - cx) ** 2 + (Y - cy) ** 2)
        cm = np.clip((r - dc) / 0.008, 0, 1)[..., None] * a
        arr = arr * (1 - cm) + np.array(light(acc, 0.55), np.float32) * cm
    # dot grid on right
    grid = ((np.floor(X * 48) % 2 == 0) & (np.floor(Y * 16) % 2 == 0) & (X > 0.55) & (X < 0.98) & (Y > 0.1) & (Y < 0.9))
    arr = np.where(grid[..., None], arr * 0.86 + 255 * 0.14, arr)
    # vignette
    dv = np.sqrt((X - 0.5) ** 2 + (Y - 0.5) ** 2)
    vig = np.clip((dv - 0.45) / 0.4, 0, 1)[..., None] * 0.4
    arr = arr * (1 - vig)
    arr = arr + rng.normal(0, 1.1, (h, w, 1))
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    os.makedirs(OUT_DEPTS, exist_ok=True)
    path = os.path.join(OUT_DEPTS, slug + ".png")
    img.save(path, "PNG", optimize=True)
    return path


# ---------------------------------------------------------------- main
def main():
    from seed import DEPARTMENTS, PRODUCTS
    os.makedirs(OUT_PRODUCTS, exist_ok=True)
    os.makedirs(OUT_DEPTS, exist_ok=True)
    accent_by_slug = {d["slug"]: d["accent"] for d in DEPARTMENTS}

    for i, p in enumerate(PRODUCTS):
        art = p["art"]
        kind = art["kind"]
        if kind == "car":
            accent = accent_by_slug[p["dept"]]
            render_product(p["slug"], accent,
                           lambda c, a=art: _draw_car(c, a["style"], a["body"], a["accent"]), seed=11 + i)
        elif kind in ("sneaker", "loafer"):
            render_product(p["slug"], accent_by_slug[p["dept"]], lambda c, a=art: DRAW_FNS[kind](c, a),
                           seed=11 + i)
        else:
            render_product(p["slug"], accent_by_slug[p["dept"]], lambda c, a=art, k=kind: DRAW_FNS[k](c, a),
                           seed=11 + i)

    # placeholder for admin-created listings without artwork
    render_product("placeholder", "#64748b", lambda c: _draw_placeholder(c, {}), seed=1)

    for i, d in enumerate(DEPARTMENTS):
        make_banner(d["slug"], d["accent"], seed=3 + i)
    # generic fallback banner for admin-created departments
    make_banner("default", "#2563eb", seed=99)

    print(f"Generated {len(PRODUCTS)} product images + placeholder, "
          f"{len(DEPARTMENTS) + 1} department banners into {os.path.join(BASE, 'static', 'img')}")


if __name__ == "__main__":
    main()
