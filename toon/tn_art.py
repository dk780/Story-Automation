"""Cartoon characters drawn in code (consistent, expressive, free): humans, gods and animals share one friendly body.
Everything is vector-style: thick dark outlines, flat colours, blush, big eyes. Mouth, blink, arms and bounce are animated per frame."""
import math
from PIL import Image, ImageDraw

OUT = (58, 26, 72)          # outline colour (deep purple, like the reference)
SKINS = {"fair": (244, 204, 164), "light": (232, 178, 128), "medium": (204, 142, 96), "brown": (170, 108, 68), "dark": (128, 78, 50),
         "blue": (104, 160, 236), "green": (120, 190, 110)}
HAIR_COL = {"black": (36, 28, 40), "brown": (92, 56, 36), "grey": (170, 170, 178), "white": (235, 235, 238), "gold": (214, 164, 56)}
ANIMALS = {   # fur, muzzle, ears, snout, extras, tail
    "lion": dict(fur=(226, 164, 64), muz=(246, 214, 150), ears="round", snout="short", extras=["mane"], tail="tuft"),
    "fox": dict(fur=(232, 124, 48), muz=(255, 240, 224), ears="pointy", snout="short", extras=[], tail="bushy"),
    "monkey": dict(fur=(146, 98, 62), muz=(236, 196, 156), ears="round", snout="short", extras=["face"], tail="long"),
    "crow": dict(fur=(52, 50, 64), muz=(52, 50, 64), ears="none", snout="beak", extras=[], tail="none"),
    "mouse": dict(fur=(176, 176, 190), muz=(240, 220, 224), ears="biground", snout="short", extras=[], tail="long"),
    "deer": dict(fur=(196, 138, 86), muz=(246, 226, 196), ears="pointy", snout="short", extras=["antlers"], tail="tuft"),
    "rabbit": dict(fur=(238, 232, 228), muz=(255, 226, 232), ears="long", snout="short", extras=[], tail="tuft"),
    "cat": dict(fur=(168, 168, 176), muz=(240, 236, 232), ears="pointy", snout="short", extras=["whiskers"], tail="long"),
    "bear": dict(fur=(120, 82, 56), muz=(216, 176, 132), ears="round", snout="short", extras=[], tail="none"),
    "elephant": dict(fur=(150, 160, 182), muz=(150, 160, 182), ears="huge", snout="trunk", extras=["tusks"], tail="long"),
    "donkey": dict(fur=(158, 150, 148), muz=(236, 226, 214), ears="long", snout="short", extras=[], tail="tuft"),
    "crocodile": dict(fur=(92, 164, 84), muz=(150, 206, 120), ears="none", snout="long", extras=[], tail="long"),
    "turtle": dict(fur=(104, 170, 96), muz=(170, 214, 140), ears="none", snout="short", extras=["shell"], tail="none"),
    "tiger": dict(fur=(236, 150, 56), muz=(255, 238, 214), ears="round", snout="short", extras=["stripes"], tail="long"),
    "dog": dict(fur=(190, 140, 90), muz=(246, 226, 196), ears="floppy", snout="short", extras=[], tail="tuft"),
    "peacock": dict(fur=(52, 140, 176), muz=(52, 140, 176), ears="none", snout="beak", extras=["plume"], tail="none"),
    "goat": dict(fur=(232, 228, 220), muz=(250, 244, 236), ears="floppy", snout="short", extras=["horns", "beard"], tail="tuft"),
}
EMOTIONS = {  # brow tilt, brow lift, eye openness, pupil size, mouth shape, mouth curve
    "neutral": (0, 0, 1.0, 1.0, "smile", 0.25), "happy": (-4, 4, 0.9, 1.0, "smile", 0.9), "laugh": (-6, 8, 0.25, 1.0, "open", 1.0),
    "sad": (12, 4, 0.8, 1.0, "flat", -0.7), "angry": (-18, -6, 0.85, 0.9, "flat", -0.5), "surprised": (0, 14, 1.25, 0.7, "o", 0.0),
    "thinking": (8, 6, 0.85, 1.0, "flat", 0.0), "proud": (-4, 2, 0.6, 1.0, "smile", 0.8), "scared": (10, 10, 1.2, 0.7, "wave", 0.0),
}
POSES = {  # (shoulder angle, elbow bend) for left arm, right arm. angle 0 = hanging down, 90 = out sideways, 180 = straight up
    "idle": ((10, 8), (10, 8)), "talk": ((48, 36), (40, 28)), "point": ((14, 8), (100, -10)), "think": ((14, 8), (40, 135)),
    "wave": ((14, 8), (140, 28)), "cheer": ((150, 12), (150, 12)), "surprise": ((110, 40), (110, 40)), "hands_hips": ((52, -112), (52, -112)),
    "shrug": ((60, 60), (60, 60)), "hold": ((36, 70), (36, 70)), "present": ((70, 20), (14, 8)),
}


def _lerp(a, b, t):
    return a + (b - a) * t


def tube(d, p0, p1, w, fill, k, ow=5, outline=OUT):
    """rounded thick line with an outline"""
    for width, col in ((w + 2 * ow, outline), (w, fill)):
        d.line([(p0[0] * k, p0[1] * k), (p1[0] * k, p1[1] * k)], fill=col, width=int(width * k))
        for p in (p0, p1):
            r = width * k / 2
            d.ellipse([p[0] * k - r, p[1] * k - r, p[0] * k + r, p[1] * k + r], fill=col)


def ell(d, cx, cy, rx, ry, fill, k, ow=5, outline=OUT):
    if outline and ow:
        d.ellipse([(cx - rx - ow) * k, (cy - ry - ow) * k, (cx + rx + ow) * k, (cy + ry + ow) * k], fill=outline)
    if fill:
        d.ellipse([(cx - rx) * k, (cy - ry) * k, (cx + rx) * k, (cy + ry) * k], fill=fill)


def poly(d, pts, fill, k, ow=5, outline=OUT):
    P = [(x * k, y * k) for x, y in pts]
    if outline and ow:
        d.polygon(P, fill=outline)
        d.line(P + [P[0]], fill=outline, width=int(ow * 2 * k), joint="curve")
    d.polygon(P, fill=fill)


def rrect(d, x0, y0, x1, y1, r, fill, k, ow=5, outline=OUT):
    if outline and ow:
        d.rounded_rectangle([(x0 - ow) * k, (y0 - ow) * k, (x1 + ow) * k, (y1 + ow) * k], radius=(r + ow) * k, fill=outline)
    d.rounded_rectangle([x0 * k, y0 * k, x1 * k, y1 * k], radius=r * k, fill=fill)


def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c)


def arm_points(shoulder, side, a1, a2, L1=78, L2=74):
    s = -1 if side == "L" else 1
    elbow = (shoulder[0] + s * math.sin(math.radians(a1)) * L1, shoulder[1] + math.cos(math.radians(a1)) * L1)
    b = a1 + a2
    hand = (elbow[0] + s * math.sin(math.radians(b)) * L2, elbow[1] + math.cos(math.radians(b)) * L2)
    return elbow, hand


def draw_character(spec, st, scale, size, origin, S=2):
    """spec: look of the character. st: animation state (pose, emotion, mouth 0-3, blink, look, bob, tilt).
    Returns an RGBA sprite of `size` (w, h) pixels; `origin` = pixel position of the feet-centre inside it."""
    k = scale * S
    w, h = int(size[0] * S), int(size[1] * S)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    ox, oy = origin[0] * S, origin[1] * S
    # all drawing happens in character units; shift by origin (flip handled by caller)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    def T(x, y):      # unit -> pixel
        return (ox + x * k, oy + y * k)

    # helper wrappers with the origin offset applied
    def _tube(p0, p1, wd, fill, ow=5):
        a, b = T(*p0), T(*p1)
        for width, col in ((wd + 2 * ow, OUT), (wd, fill)):
            d.line([a, b], fill=col, width=max(1, int(width * k)))
            for p in (a, b):
                r = width * k / 2
                d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=col)

    def _ell(cx, cy, rx, ry, fill, ow=5, outline=OUT):
        x, y = T(cx, cy)
        if outline and ow:
            d.ellipse([x - (rx + ow) * k, y - (ry + ow) * k, x + (rx + ow) * k, y + (ry + ow) * k], fill=outline)
        if fill:
            d.ellipse([x - rx * k, y - ry * k, x + rx * k, y + ry * k], fill=fill)

    def _poly(pts, fill, ow=5):
        P = [T(*p) for p in pts]
        if ow:
            d.polygon(P, fill=OUT)
            d.line(P + [P[0]], fill=OUT, width=max(1, int(ow * 2 * k)), joint="curve")
        d.polygon(P, fill=fill)

    def _rr(x0, y0, x1, y1, r, fill, ow=5):
        a, b = T(x0, y0), T(x1, y1)
        if ow:
            d.rounded_rectangle([a[0] - ow * k, a[1] - ow * k, b[0] + ow * k, b[1] + ow * k], radius=(r + ow) * k, fill=OUT)
        d.rounded_rectangle([a[0], a[1], b[0], b[1]], radius=r * k, fill=fill)

    def _arc(cx, cy, rx, ry, a0, a1, col, wd):
        x, y = T(cx, cy)
        d.arc([x - rx * k, y - ry * k, x + rx * k, y + ry * k], a0, a1, fill=col, width=max(1, int(wd * k)))

    skin = spec.get("skin_rgb") or SKINS.get(spec.get("skin", "light"), SKINS["light"])
    animal = ANIMALS.get(spec.get("animal")) if spec.get("animal") else None
    fur = animal["fur"] if animal else skin
    top, bottom, accent = spec.get("top", (240, 190, 40)), spec.get("bottom", (60, 90, 170)), spec.get("accent", (210, 50, 40))
    outfit = spec.get("outfit", "shirt_pants")
    bob = st.get("bob", 0.0)
    hy = -392 + bob            # head centre
    hs = spec.get("head", 1.0)
    emo = EMOTIONS.get(st.get("emotion", "neutral"), EMOTIONS["neutral"])

    # ---- tail ----
    if animal and animal["tail"] != "none":
        t = animal["tail"]
        if t == "long":
            _tube((-40, -120 + bob), (-120, -60), 16, fur, 4); _tube((-120, -60), (-150, -130), 14, fur, 4)
        elif t == "bushy":
            _ell(-105, -95 + bob, 42, 24, fur); _ell(-135, -105 + bob, 22, 16, (255, 245, 235), 3)
        else:
            _tube((-40, -120 + bob), (-100, -100), 14, fur, 4); _ell(-108, -100, 15, 15, shade(fur, 0.7), 3)
    # ---- hair/mane behind the head ----
    hair_col = HAIR_COL.get(spec.get("hair_color", "black"), spec.get("hair_color", HAIR_COL["black"])) if not isinstance(spec.get("hair_color"), tuple) else spec["hair_color"]
    if animal and "mane" in animal["extras"]:
        _ell(0, hy, 150 * hs, 140 * hs, (176, 106, 38))
    if spec.get("hair") == "long" and not animal:
        _rr(-122 * hs, hy - 40, 122 * hs, hy + 150, 60, hair_col)
    if "shell" in (animal or {}).get("extras", []):
        _ell(0, -230 + bob, 118, 120, (150, 110, 60)); _ell(0, -230 + bob, 70, 70, (176, 134, 76), 4)

    # ---- legs & feet ----
    leg_top = -128 + bob
    if outfit in ("shirt_pants", "kurta_pajama", "vest", "kurta_dhoti"):
        col = (250, 250, 246) if outfit == "kurta_dhoti" else bottom
        wide = 44 if outfit == "kurta_dhoti" else 36
        for sx in (-36, 36):
            _tube((sx, leg_top), (sx, -40), wide, col)
    if outfit == "robe":
        pass
    foot_col = spec.get("shoes", (70, 46, 40)) if not animal or spec.get("shoes") else shade(fur, 0.85)
    for sx in (-38, 38):
        _ell(sx + (6 if sx > 0 else -6), -14, 40, 17, foot_col, 5)

    # ---- torso / garment ----
    ty0, ty1 = -318 + bob, -118 + bob
    if outfit == "saree":
        _poly([(-86, ty0 + 20), (86, ty0 + 20), (118, -16), (-118, -16)], bottom)                       # saree skirt
        for i in range(3):
            d.line([T(-60 + i * 60, -150), T(-80 + i * 78, -26)], fill=shade(bottom, 0.82), width=max(1, int(4 * k)))
        _rr(-76, ty0, 76, ty0 + 150, 40, top)                                                         # blouse
        _poly([(-70, ty0 + 6), (-20, ty0 + 6), (84, -90 + bob), (30, -90 + bob)], accent, 4)            # pallu
    elif outfit == "robe":
        _poly([(-90, ty0 + 10), (90, ty0 + 10), (126, -16), (-126, -16)], top)
        d.line([T(-84, -170 + bob), T(84, -170 + bob)], fill=accent, width=max(1, int(18 * k)))
        _poly([(-30, ty0 + 8), (30, ty0 + 8), (14, -40), (-14, -40)], shade(top, 1.18), 0)
    elif outfit == "kurta_dhoti":
        _rr(-82, ty0, 82, ty1 + 10, 42, top)
    elif outfit == "kurta_pajama":
        _rr(-82, ty0, 82, -66, 40, top)
    else:   # shirt, vest
        _rr(-76, ty0, 76, ty1, 40, top)
        if outfit == "vest":
            _rr(-50, ty0 + 6, 50, ty1 - 6, 26, bottom, 3)
    emb = spec.get("emblem")
    if emb == "dot":
        _ell(0, -240 + bob, 22, 22, accent, 4)
    elif emb == "stripes":
        for i in range(3):
            d.line([T(-70, -280 + bob + i * 46), T(70, -280 + bob + i * 46)], fill=accent, width=max(1, int(12 * k)))
    if "necklace" in spec.get("acc", []):
        for i in range(7):
            a = math.radians(200 + i * 23)
            _ell(math.cos(a) * 36, ty0 + 8 + abs(math.sin(a)) * 34, 8, 8, (190, 120, 50), 2)
    # ---- arms ----
    pose = st.get("pose", "idle")
    p0 = POSES.get(pose, POSES["idle"])
    p1 = POSES.get(st.get("pose2", pose), p0)
    mix = st.get("mix", 0.0)
    sleeve = top if outfit not in ("saree",) else top
    for side, idx in (("L", 0), ("R", 1)):
        a1 = _lerp(p0[idx][0], p1[idx][0], mix) + st.get("sway", 0.0) * (1 if side == "R" else -1)
        a2 = _lerp(p0[idx][1], p1[idx][1], mix) + st.get("flap", 0.0) * (1 if side == "R" else -1)
        sh = (-74 if side == "L" else 74, ty0 + 38)
        el, hand = arm_points(sh, side, a1, a2)
        _tube(sh, el, 34, sleeve, 5)
        _tube(el, hand, 32, sleeve if outfit != "shirt_pants" else (fur if animal else skin), 5)
        _ell(hand[0], hand[1], 24, 24, fur if animal else skin, 5)
        if spec.get("hold") and side == "R" and pose in ("hold", "present"):
            pass
    # ---- ears ----
    ex = 116 * hs
    if animal:
        e = animal["ears"]
        for sx in (-1, 1):
            if e in ("round", "biground"):
                r = 36 if e == "round" else 52
                _ell(sx * 92 * hs, hy - 78 * hs, r, r, fur); _ell(sx * 92 * hs, hy - 78 * hs, r * 0.55, r * 0.55, animal["muz"], 0)
            elif e == "pointy":
                _poly([(sx * 40 * hs, hy - 88 * hs), (sx * 112 * hs, hy - 90 * hs), (sx * 96 * hs, hy - 178 * hs)], fur)
                _poly([(sx * 62 * hs, hy - 100 * hs), (sx * 98 * hs, hy - 100 * hs), (sx * 92 * hs, hy - 148 * hs)], (250, 196, 190), 0)
            elif e == "long":
                _ell(sx * 54 * hs, hy - 160 * hs, 30, 86, fur); _ell(sx * 54 * hs, hy - 160 * hs, 15, 66, (250, 196, 190), 0)
            elif e == "floppy":
                _ell(sx * 112 * hs, hy - 20 * hs, 34, 66, shade(fur, 0.8))
            elif e == "huge":
                _ell(sx * 126 * hs, hy - 4 * hs, 70, 86, fur); _ell(sx * 126 * hs, hy - 4 * hs, 44, 62, (232, 188, 196), 0)
        if "horns" in animal["extras"]:
            for sx in (-1, 1):
                _poly([(sx * 40, hy - 100), (sx * 70, hy - 100), (sx * 90, hy - 160)], (226, 214, 190), 4)
        if "antlers" in animal["extras"]:
            for sx in (-1, 1):
                _tube((sx * 44 * hs, hy - 96), (sx * 74 * hs, hy - 190), 12, (130, 86, 50), 4)
                _tube((sx * 62 * hs, hy - 150), (sx * 118 * hs, hy - 176), 10, (130, 86, 50), 3)
    else:
        for sx in (-1, 1):
            _ell(sx * ex, hy + 10, 22, 30, skin)
    # ---- head ----
    _ell(0, hy, 118 * hs, 108 * hs, fur if animal else skin)
    if animal and "face" in animal["extras"]:
        _ell(0, hy + 26, 82 * hs, 66 * hs, animal["muz"], 0)
        _ell(-38 * hs, hy - 16 * hs, 46 * hs, 40 * hs, animal["muz"], 0); _ell(38 * hs, hy - 16 * hs, 46 * hs, 40 * hs, animal["muz"], 0)
    if animal and "stripes" in animal["extras"]:
        for sx in (-1, 1):
            for i in range(3):
                d.line([T(sx * 112 * hs, hy - 30 + i * 28), T(sx * 76 * hs, hy - 22 + i * 28)], fill=(60, 30, 20), width=max(1, int(9 * k)))
    # soft shading crescent for a rounder, almost-3D look
    sh_col = shade(fur if animal else skin, 0.9)
    # ---- snout / muzzle ----
    mouth_y = hy + 56 * hs
    if animal:
        sn = animal["snout"]
        if sn == "short":
            _ell(0, hy + 34 * hs, 58 * hs, 44 * hs, animal["muz"], 4)
            _ell(0, hy + 14 * hs, 18, 12, (50, 30, 40), 2)
        elif sn == "long":
            _rr(-62 * hs, hy + 6 * hs, 62 * hs, hy + 80 * hs, 34, animal["muz"], 5)
            _ell(-26, hy + 20 * hs, 7, 5, (50, 30, 40), 0); _ell(26, hy + 20 * hs, 7, 5, (50, 30, 40), 0)
        elif sn == "trunk":
            _tube((0, hy + 30 * hs), (0, hy + 120), 44, fur, 5); _tube((0, hy + 120), (28, hy + 160), 40, fur, 5)
            if "tusks" in animal["extras"]:
                for sx in (-1, 1):
                    _tube((sx * 56, hy + 56), (sx * 78, hy + 110), 16, (250, 246, 232), 4)
            mouth_y = hy + 60 * hs
        elif sn == "beak":
            _poly([(-34, hy + 18 * hs), (34, hy + 18 * hs), (0, hy + 78 * hs + st.get("mouth", 0) * 8)], (244, 176, 40), 4)
        if "plume" in animal["extras"]:
            for i, a in enumerate((-30, 0, 30)):
                _tube((0, hy - 100 * hs), (math.sin(math.radians(a)) * 60, hy - 170 * hs), 7, (60, 170, 120), 3)
                _ell(math.sin(math.radians(a)) * 60, hy - 176 * hs, 12, 14, (40, 120, 190), 3)
    # ---- eyes ----
    blink = st.get("blink", 0.0)
    openness = emo[2] * (1 - 0.92 * blink)
    lx, ly = st.get("look", (0.0, 0.0))
    for sx in (-1, 1):
        ex_, ey_ = sx * 44 * hs, hy - 10 * hs
        _ell(ex_, ey_, 31, 38 * max(openness, 0.06), (255, 255, 255), 5)
        if openness > 0.2:
            pr = 15 * emo[3]
            _ell(ex_ + lx * 11, ey_ + ly * 9, pr, pr * 1.05, (30, 20, 36), 0)
            _ell(ex_ + lx * 11 + 5, ey_ + ly * 9 - 6, 4.5, 4.5, (255, 255, 255), 0)
        # brows
        tilt, lift = emo[0] * sx, emo[1]
        by = ey_ - 58 * hs - lift
        d.line([T(ex_ - 26, by + tilt * 0.9), T(ex_ + 26, by - tilt * 0.9)], fill=hair_col if not animal else shade(fur, 0.55), width=max(1, int(9 * k)))
    # ---- nose (human) ----
    if not animal:
        _ell(0, hy + 24 * hs, 11, 9, shade(skin, 0.86), 2)
    # ---- cheeks ----
    blush = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    bd = ImageDraw.Draw(blush)
    for sx in (-1, 1):
        cx, cy = T(sx * 78 * hs, hy + 30 * hs)
        bd.ellipse([cx - 24 * k, cy - 14 * k, cx + 24 * k, cy + 14 * k], fill=(240, 110, 120, 105))
    layer.alpha_composite(blush)
    # ---- mouth ----
    m = int(st.get("mouth", 0))
    shape, curve = emo[4], emo[5]
    my = mouth_y if animal else hy + 62 * hs
    if m > 0 or shape in ("o",):
        wmax = {0: 34, 1: 30, 2: 42, 3: 52}.get(m, 34)
        hgt = {0: 14, 1: 20, 2: 32, 3: 46}.get(m, 14) if shape != "o" else max(30, 22 + m * 8)
        if shape == "o":
            wmax = hgt * 0.8
        _ell(0, my + hgt * 0.15, wmax, hgt, (92, 28, 48), 5)
        if hgt > 26:
            _ell(0, my + hgt * 0.7, wmax * 0.6, hgt * 0.4, (236, 108, 120), 0)
    else:
        x0, y0 = T(-34, my)
        cv = curve * 18
        pts = [T(-34 + i * 68 / 12, my + (cv * (1 - ((i - 6) / 6) ** 2)) * 0.9 - (0 if shape != "wave" else 4 * math.sin(i))) for i in range(13)]
        d.line(pts, fill=OUT, width=max(1, int(7 * k)), joint="curve")
    # ---- face / head accessories ----
    acc = spec.get("acc", [])
    if "mustache" in acc:
        _poly([(-60, hy + 34), (-8, hy + 30), (0, hy + 38), (8, hy + 30), (60, hy + 34), (34, hy + 50), (0, hy + 42), (-34, hy + 50)], hair_col, 3)
    if "beard" in acc:
        _poly([(-96, hy + 40), (96, hy + 40), (84, hy + 120), (0, hy + 170), (-84, hy + 120)], hair_col, 4)
        if m > 0:
            _ell(0, my + 8, 32, 22 + m * 6, (92, 28, 48), 3)
    if "glasses" in acc:
        for sx in (-1, 1):
            x, y = T(sx * 46 * hs, hy - 10 * hs)
            d.ellipse([x - 40 * k, y - 40 * k, x + 40 * k, y + 40 * k], outline=(40, 40, 60), width=max(1, int(7 * k)))
        d.line([T(-8, hy - 12), T(8, hy - 12)], fill=(40, 40, 60), width=max(1, int(6 * k)))
    if "tilak" in acc:
        for i in (-1, 0, 1):
            d.line([T(i * 22 - 3, hy - 94), T(i * 22, hy - 70)], fill=(250, 248, 240) if i != 0 else (210, 40, 40), width=max(1, int(9 * k)))
    if "bindi" in acc:
        _ell(0, hy - 62 * hs, 9, 9, (210, 30, 40), 0)
    if "feather" in acc:
        _tube((14, hy - 104), (36, hy - 176), 10, (40, 150, 110), 3); _ell(38, hy - 184, 18, 24, (30, 110, 190), 4)
    hair = spec.get("hair", "tuft")
    if not animal:
        if hair in ("tuft", "pandit", "long", "grey", "short", "bun", "side"):
            hc = hair_col
            if hair != "pandit":   # hair cap: follows the top of the head down to a slightly curved hairline
                d0 = math.asin(86 / 108)
                arc = [(math.cos(a_) * 121 * hs, hy + math.sin(a_) * 111 * hs) for a_ in [math.pi + d0 + i * (math.pi - 2 * d0) / 16 for i in range(17)]]
                wd = arc[-1][0]
                line = [(x_, hy - 86 * hs + 12 * math.sin(math.pi * (x_ + wd) / (2 * wd))) for x_ in [wd - i * 2 * wd / 12 for i in range(13)]]
                _poly(arc + line, hc, 5)
            if hair == "tuft":
                _tube((-6, hy - 120 * hs), (12, hy - 156 * hs), 16, hc, 4)
                _ell(16, hy - 160 * hs, 13, 13, hc, 3)
            if hair == "bun":
                _ell(0, hy - 144 * hs, 40, 34, hc, 5)
            if hair == "pandit":
                _ell(0, hy - 112 * hs, 14, 14, hc, 3)
                _tube((0, hy - 112 * hs), (14, hy - 146 * hs), 10, hc, 3)
        elif hair == "turban":
            _poly([(-124 * hs, hy - 78), (124 * hs, hy - 78), (110 * hs, hy - 146 * hs), (0, hy - 176 * hs), (-110 * hs, hy - 146 * hs)], accent, 5)
            for i in range(3):
                d.line([T(-112 * hs, hy - 92 - i * 24), T(112 * hs, hy - 108 - i * 24)], fill=shade(accent, 0.75), width=max(1, int(6 * k)))
        elif hair == "cap":
            _poly([(-104 * hs, hy - 84), (104 * hs, hy - 84), (88 * hs, hy - 138 * hs), (0, hy - 150 * hs), (-88 * hs, hy - 138 * hs)], (250, 250, 246), 5)
        elif hair == "crown_only":
            pass
    if "crown" in acc:
        base = hy - 92 * hs
        _poly([(-70, base), (70, base), (78, base - 44), (46, base - 22), (24, base - 70), (0, base - 30), (-24, base - 70), (-46, base - 22), (-78, base - 44)], (244, 192, 40), 5)
        for gx, col in ((-46, (220, 50, 60)), (0, (60, 170, 230)), (46, (220, 50, 60))):
            _ell(gx, base - 14, 8, 8, col, 2)
    # held object (flute etc.)
    return layer.reduce(S) if S > 1 else layer
