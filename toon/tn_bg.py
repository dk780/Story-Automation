"""Cartoon backgrounds painted in code (consistent with the characters): street, ghat, temple, village, forest, room, market,
palace, classroom, sky. Returns a far layer (sky and distance) and a near layer (everything else) so the camera can use parallax."""
import math, random
from PIL import Image, ImageDraw, ImageFilter

OUT = (58, 26, 72)
SKY = {"morning": ((255, 214, 170), (150, 200, 240)), "day": ((120, 196, 250), (214, 240, 255)),
       "evening": ((255, 146, 86), (126, 90, 150)), "night": ((16, 20, 58), (66, 64, 120))}
PASTELS = [(236, 142, 92), (242, 196, 112), (134, 194, 204), (206, 124, 152), (128, 176, 124), (238, 168, 140), (164, 148, 210)]
SS = 2


class P:
    """small drawing helper working on a supersampled canvas"""
    def __init__(self, w, h, mode="RGB", bg=(0, 0, 0)):
        self.w, self.h = w, h
        self.im = Image.new(mode, (w * SS, h * SS), bg if mode == "RGB" else (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def rect(self, x0, y0, x1, y1, fill, ow=4, r=0):
        b = [x0 * SS, y0 * SS, x1 * SS, y1 * SS]
        if r:
            self.d.rounded_rectangle(b, radius=r * SS, fill=fill, outline=OUT if ow else None, width=ow * SS)
        else:
            self.d.rectangle(b, fill=fill, outline=OUT if ow else None, width=ow * SS)

    def poly(self, pts, fill, ow=4):
        pp = [(x * SS, y * SS) for x, y in pts]
        self.d.polygon(pp, fill=fill)
        if ow:
            self.d.line(pp + [pp[0]], fill=OUT, width=ow * SS, joint="curve")

    def ell(self, cx, cy, rx, ry, fill, ow=4):
        self.d.ellipse([(cx - rx) * SS, (cy - ry) * SS, (cx + rx) * SS, (cy + ry) * SS], fill=fill, outline=OUT if ow else None, width=ow * SS)

    def line(self, pts, col, w):
        self.d.line([(x * SS, y * SS) for x, y in pts], fill=col, width=int(w * SS), joint="curve")

    def arch(self, x0, y0, x1, y1, fill, ow=4):
        r = (x1 - x0) / 2
        self.d.rectangle([x0 * SS, (y0 + r) * SS, x1 * SS, y1 * SS], fill=fill)
        self.d.pieslice([x0 * SS, y0 * SS, x1 * SS, (y0 + 2 * r) * SS], 180, 360, fill=fill)
        if ow:
            self.d.arc([x0 * SS, y0 * SS, x1 * SS, (y0 + 2 * r) * SS], 180, 360, fill=OUT, width=ow * SS)
            self.d.line([x0 * SS, (y0 + r) * SS, x0 * SS, y1 * SS], fill=OUT, width=ow * SS)
            self.d.line([x1 * SS, (y0 + r) * SS, x1 * SS, y1 * SS], fill=OUT, width=ow * SS)

    def done(self):
        return self.im.resize((self.w, self.h), Image.LANCZOS)


def sky(p, tm, horizon, rnd):
    c0, c1 = SKY.get(tm, SKY["day"])
    for y in range(0, horizon * SS, 2):
        t = y / (horizon * SS)
        p.d.rectangle([0, y, p.w * SS, y + 2], fill=tuple(int(c0[i] + (c1[i] - c0[i]) * t) for i in range(3)))
    if tm == "night":
        for _ in range(70):
            x, y, r = rnd.randint(0, p.w), rnd.randint(0, horizon - 140), rnd.choice([1.5, 2, 3])
            p.ell(x, y, r, r, (255, 250, 220), 0)
        p.ell(p.w * 0.78, 190, 54, 54, (250, 244, 210), 0)
    else:
        sx = p.w * (0.22 if tm == "morning" else 0.78)
        sy = horizon * (0.45 if tm != "evening" else 0.72)
        p.ell(sx, sy, 62, 62, (255, 232, 130) if tm != "evening" else (255, 120, 70), 0)
        for _ in range(4):
            cx, cy = rnd.randint(60, p.w - 60), rnd.randint(70, int(horizon * 0.5))
            col = (255, 255, 255) if tm != "evening" else (255, 196, 170)
            for dx, dy, r in ((0, 0, 44), (46, 8, 36), (-48, 10, 34), (20, -22, 34)):
                p.ell(cx + dx, cy + dy, r, r * 0.8, col, 0)


def building_row(p, y_base, rnd, x0=-40, x1=None, hmin=330, hmax=520, shade=1.0):
    x1 = x1 or p.w + 40
    x = x0
    while x < x1:
        w = rnd.randint(190, 280)
        h = rnd.randint(hmin, hmax)
        col = tuple(int(c * shade) for c in rnd.choice(PASTELS))
        p.rect(x, y_base - h, x + w, y_base, col, 4)
        p.rect(x - 8, y_base - h - 16, x + w + 8, y_base - h + 6, tuple(int(c * 0.8) for c in col), 4)
        for fy in range(y_base - h + 50, y_base - 110, 120):
            for fx in range(x + 28, x + w - 60, 76):
                p.arch(fx, fy, fx + 46, fy + 78, (70, 130, 100) if (fx // 76) % 2 else (230, 240, 250), 3)
                p.rect(fx - 4, fy + 78, fx + 50, fy + 88, (200, 160, 120), 3)
        p.arch(x + w / 2 - 28, y_base - 112, x + w / 2 + 28, y_base, (124, 78, 52), 4)
        x += w + rnd.randint(-6, 8)


def bunting(p, y, rnd, n=9):
    p.line([(0, y), (p.w * 0.5, y + 46), (p.w, y)], OUT, 4)
    for i in range(n):
        t = (i + 0.5) / n
        x = p.w * t
        yy = y + 46 * (1 - (2 * t - 1) ** 2)
        p.poly([(x - 16, yy), (x + 16, yy), (x, yy + 36)], rnd.choice([(230, 60, 60), (250, 190, 40), (60, 150, 220), (70, 180, 110)]), 3)


def tiles(p, y0, y1, base, rnd):
    p.d.rectangle([0, y0 * SS, p.w * SS, y1 * SS], fill=base)
    rows = 9
    for r in range(rows + 1):
        yy = y0 + (y1 - y0) * (r / rows) ** 1.5
        p.line([(0, yy), (p.w, yy)], OUT, 2)
        step = 60 + 120 * (r / rows)
        for xx in range(-int(step), p.w + int(step), int(step)):
            off = (step / 2) if r % 2 else 0
            p.line([(xx + off, yy), (xx + off - (xx - p.w / 2) * 0.1, yy + (y1 - y0) * ((r + 1) / rows) ** 1.5 - (y1 - y0) * (r / rows) ** 1.5)], OUT, 2)


def tree(p, x, y, s, rnd, col):
    p.rect(x - 22 * s, y - 220 * s, x + 22 * s, y, (120, 80, 50), 4)
    for dx, dy, r in ((0, -300, 120), (-90, -250, 90), (90, -250, 90), (0, -230, 100)):
        p.ell(x + dx * s, y + dy * s, r * s, r * s * 0.9, col, 4)


def stall(p, x, y, w, rnd):
    c1, c2 = rnd.choice([((230, 70, 70), (250, 250, 240)), ((60, 150, 220), (250, 250, 240)), ((250, 180, 40), (250, 250, 240))])
    p.rect(x, y - 150, x + w, y, (150, 100, 60), 4)
    for i in range(6):
        p.poly([(x + i * w / 6, y - 330), (x + (i + 1) * w / 6, y - 330), (x + (i + 1) * w / 6 + 6, y - 240), (x + i * w / 6 - 6, y - 240)], c1 if i % 2 else c2, 3)
    for i in range(int(w // 48)):
        p.ell(x + 30 + i * 48, y - 168, 20, 20, rnd.choice([(240, 90, 60), (250, 200, 50), (110, 190, 90), (230, 120, 170)]), 3)


def make_bg(kind, tm, seed, W, H):
    """-> (far RGB, near RGBA), both BW x BH."""
    rnd = random.Random(seed)
    BW, BH = int(W * 1.3), int(H * 1.12)
    ground = int(BH * 0.80)
    far, near = P(BW, BH), P(BW, BH, "RGBA")
    horizon = int(BH * 0.62)
    if kind in ("sky", "space"):
        sky(far, "night", BH, rnd)
        for _ in range(3):
            far.ell(rnd.randint(80, BW - 80), rnd.randint(200, BH // 2), rnd.randint(40, 90), rnd.randint(40, 90), rnd.choice([(250, 160, 80), (120, 180, 250), (230, 120, 190)]), 4)
        for _ in range(6):
            cx, cy = rnd.randint(40, BW - 40), rnd.randint(int(BH * 0.55), ground)
            for dx, dy, r in ((0, 0, 60), (60, 10, 46), (-62, 12, 44)):
                near.ell(cx + dx, cy + dy, r, r * 0.7, (240, 240, 255, 255), 0)
        near.rect(-10, ground, BW + 10, BH + 10, (70, 60, 130, 255), 5)
    elif kind == "room":
        far.d.rectangle([0, 0, BW * SS, BH * SS], fill=(232, 196, 150))
        for x in range(0, BW, 90):
            far.line([(x, 0), (x, ground)], (220, 184, 138), 3)
        far.rect(BW * 0.18, 220, BW * 0.5, 520, (160, 210, 240), 6)
        far.line([(BW * 0.34, 220), (BW * 0.34, 520)], OUT, 5); far.line([(BW * 0.18, 370), (BW * 0.5, 370)], OUT, 5)
        far.poly([(BW * 0.14, 200), (BW * 0.22, 200), (BW * 0.2, 560), (BW * 0.14, 560)], (200, 70, 80), 4)
        far.poly([(BW * 0.46, 200), (BW * 0.54, 200), (BW * 0.54, 560), (BW * 0.48, 560)], (200, 70, 80), 4)
        far.rect(BW * 0.64, 300, BW * 0.9, 340, (150, 100, 60), 4); far.rect(BW * 0.64, 460, BW * 0.9, 500, (150, 100, 60), 4)
        far.ell(BW * 0.78, 190, 56, 56, (250, 250, 246), 5); far.line([(BW * 0.78, 190), (BW * 0.78, 156)], OUT, 5); far.line([(BW * 0.78, 190), (BW * 0.8, 200)], OUT, 5)
        near.d.rectangle([0, ground * SS, BW * SS, BH * SS], fill=(176, 118, 76, 255))
        for x in range(0, BW, 150):
            near.line([(x, ground), (x - 40, BH)], OUT, 3)
        near.line([(0, ground), (BW, ground)], OUT, 5)
        near.ell(BW * 0.5, ground + 110, 300, 60, (200, 70, 90, 255), 5)
    elif kind == "classroom":
        far.d.rectangle([0, 0, BW * SS, BH * SS], fill=(190, 226, 200))
        far.rect(BW * 0.1, 260, BW * 0.9, 760, (50, 96, 78), 8)
        far.rect(BW * 0.1 - 10, 750, BW * 0.9 + 10, 790, (150, 100, 60), 5)
        for i in range(6):
            far.line([(BW * 0.18, 340 + i * 60), (BW * 0.18 + rnd.randint(150, 520), 340 + i * 60 + rnd.randint(-8, 8))], (240, 240, 230), 5)
        near.d.rectangle([0, ground * SS, BW * SS, BH * SS], fill=(200, 160, 110, 255)); near.line([(0, ground), (BW, ground)], OUT, 5)
    else:
        sky(far, tm, horizon, rnd)
        far.d.rectangle([0, horizon * SS, BW * SS, BH * SS], fill=SKY.get(tm, SKY["day"])[1])
        if kind in ("street", "market"):
            building_row(far, horizon + 160, rnd, hmin=360, hmax=560, shade=0.92)
            building_row(near, ground - 10, rnd, hmin=300, hmax=420)
            bunting(near, 160, rnd)
            if kind == "market":
                for i, x in enumerate((20, BW * 0.38, BW * 0.7)):
                    stall(near, x, ground + 40, 260, rnd)
            tiles(near, ground, BH, (226, 190, 150, 255), rnd)
        elif kind == "ghat":
            far.d.rectangle([0, int(horizon * 0.86) * SS, BW * SS, int(horizon + 130) * SS], fill=(96, 160, 220))
            for i in range(14):
                far.line([(rnd.randint(0, BW), rnd.randint(int(horizon * 0.9), horizon + 110)), (rnd.randint(0, BW), rnd.randint(int(horizon * 0.9), horizon + 110))], (170, 210, 245), 3) if False else None
                x, y = rnd.randint(30, BW - 30), rnd.randint(int(horizon * 0.9), horizon + 110)
                far.line([(x - 24, y), (x + 24, y)], (170, 214, 248), 4)
            for i in range(10):   # floating diyas
                x, y = rnd.randint(30, BW - 30), rnd.randint(int(horizon * 0.95), horizon + 110)
                far.ell(x, y, 10, 6, (250, 190, 50), 2)
            building_row(far, int(horizon * 0.88), rnd, hmin=260, hmax=420, shade=0.9)
            # temple with shikhara on the left
            tx = BW * 0.2
            near.rect(tx - 90, ground - 330, tx + 90, ground - 20, (244, 214, 170, 255), 5)
            near.poly([(tx - 100, ground - 330), (tx + 100, ground - 330), (tx + 40, ground - 560), (tx, ground - 610), (tx - 40, ground - 560)], (238, 150, 90, 255), 5)
            near.line([(tx, ground - 610), (tx, ground - 680)], OUT, 5); near.poly([(tx, ground - 680), (tx + 50, ground - 662), (tx, ground - 644)], (230, 60, 60, 255), 3)
            near.arch(tx - 34, ground - 250, tx + 34, ground - 20, (110, 70, 50, 255), 4)
            for i in range(9):   # stone steps
                near.rect(-10, ground - 30 + i * 36, BW + 10, ground + 6 + i * 36, ((214, 170, 132, 255) if i % 2 else (226, 186, 148, 255)), 4)
            for sx in (BW * 0.58, BW * 0.86):   # straw parasols
                near.line([(sx, ground - 230), (sx, ground - 20)], OUT, 6)
                near.poly([(sx - 120, ground - 230), (sx + 120, ground - 230), (sx, ground - 300)], (236, 200, 120, 255), 4)
        elif kind == "temple":
            tx = BW / 2
            near.rect(tx - 220, ground - 360, tx + 220, ground - 10, (246, 220, 176, 255), 6)
            near.poly([(tx - 240, ground - 360), (tx + 240, ground - 360), (tx + 90, ground - 640), (tx, ground - 760), (tx - 90, ground - 640)], (236, 140, 80, 255), 6)
            for i in range(4):
                near.line([(tx - 150 + i * 100, ground - 360), (tx - 100 + i * 66, ground - 640)], OUT, 3) if False else None
            near.ell(tx, ground - 790, 24, 24, (250, 200, 50, 255), 4); near.line([(tx, ground - 814), (tx, ground - 900)], OUT, 5)
            near.poly([(tx, ground - 900), (tx + 66, ground - 876), (tx, ground - 852)], (230, 60, 60, 255), 3)
            near.arch(tx - 70, ground - 300, tx + 70, ground - 10, (120, 70, 50, 255), 5)
            for sx in (tx - 180, tx + 180):
                near.rect(sx - 22, ground - 330, sx + 22, ground - 10, (232, 190, 140, 255), 5)
            for i in range(8):   # marigold garland
                near.ell(tx - 200 + i * 57, ground - 330 + 22 * math.sin(i / 7 * math.pi), 18, 18, rnd.choice([(250, 170, 30, 255), (250, 120, 30, 255)]), 3)
            for i in range(4):
                near.rect(tx - 240 + i * 8 - 10, ground - 10 + i * 30, tx + 240 - i * 8 + 10, ground + 20 + i * 30, ((220, 176, 140, 255) if i % 2 else (232, 194, 160, 255)), 4)
            tiles(near, ground + 110, BH, (226, 190, 150, 255), rnd)
        elif kind == "palace":
            far.d.rectangle([0, 0, BW * SS, BH * SS], fill=(246, 214, 170))
            for i in range(5):
                x = 40 + i * (BW - 80) / 4
                far.rect(x - 34, 120, x + 34, ground, (236, 190, 120), 6)
                far.arch(x - 120 if i < 4 else x - 120, 180, x + 120, 560, (120, 60, 70), 4) if False else None
            for i in range(4):
                x0 = 40 + i * (BW - 80) / 4
                far.arch(x0 + 50, 200, x0 + (BW - 80) / 4 - 50, 620, (250, 230, 190), 5)
            near.rect(BW * 0.34, ground - 260, BW * 0.66, ground - 20, (200, 60, 60, 255), 6)
            near.rect(BW * 0.3, ground - 60, BW * 0.7, ground - 10, (240, 190, 60, 255), 6)
            near.d.rectangle([0, ground * SS, BW * SS, BH * SS], fill=(230, 196, 150, 255))
            near.poly([(BW * 0.4, ground), (BW * 0.6, ground), (BW * 0.9, BH), (BW * 0.1, BH)], (200, 50, 60, 255), 5)
        elif kind == "village":
            far.ell(BW * 0.2, horizon + 160, 360, 200, (130, 190, 110), 5); far.ell(BW * 0.78, horizon + 190, 420, 230, (110, 172, 96), 5)
            far.d.rectangle([0, (horizon + 150) * SS, BW * SS, BH * SS], fill=(138, 196, 108))
            for x in (BW * 0.18, BW * 0.7):
                near.rect(x - 110, ground - 230, x + 110, ground - 20, (214, 160, 110, 255), 5)
                near.poly([(x - 140, ground - 226), (x + 140, ground - 226), (x, ground - 360)], (170, 120, 60, 255), 5)
                near.arch(x - 28, ground - 150, x + 28, ground - 20, (110, 70, 50, 255), 4)
            tree(near, BW * 0.5, ground - 10, 1.0, rnd, (82, 160, 84, 255))
            near.d.rectangle([0, ground * SS, BW * SS, BH * SS], fill=(204, 170, 110, 255)); near.line([(0, ground), (BW, ground)], OUT, 5)
            near.ell(BW * 0.88, ground + 90, 70, 26, (110, 90, 70, 255), 4)
        elif kind == "forest":
            far.d.rectangle([0, (horizon - 40) * SS, BW * SS, BH * SS], fill=(150, 206, 130))
            for i in range(7):
                tree(far, 40 + i * BW / 6.5, horizon + 120, 0.8, rnd, (120, 186, 110))
            for i in range(4):
                tree(near, rnd.randint(30, BW - 30), ground - 10, rnd.uniform(1.0, 1.3), rnd, (70, 150, 80, 255))
            near.d.rectangle([0, ground * SS, BW * SS, BH * SS], fill=(96, 170, 84, 255)); near.line([(0, ground), (BW, ground)], OUT, 5)
            for _ in range(20):
                x, y = rnd.randint(10, BW - 10), rnd.randint(ground + 20, BH - 20)
                near.ell(x, y, 9, 9, rnd.choice([(250, 220, 60, 255), (250, 120, 160, 255), (255, 255, 255, 255)]), 2)
        else:   # fallback: plain street
            building_row(near, ground - 10, rnd)
            tiles(near, ground, BH, (226, 190, 150, 255), rnd)
    return far.done(), near.done()
