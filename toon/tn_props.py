"""On-screen props like in the reference video: chalk signboards with numbers, price tags, thought bubbles, calendar pages,
counting money counters, big call-out words and emoji icons. They pop in on cue."""
import math, re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, features

OUTL = (58, 26, 72)
FONT = Path(__file__).resolve().parent / "assets" / "fonts" / "FreeSansBold.ttf"
EMOJI = Path(__file__).resolve().parent / "assets" / "fonts" / "NotoColorEmoji.ttf"
SS = 2
_f = {}


def font(sz):
    if sz not in _f:
        try:
            _f[sz] = ImageFont.truetype(str(FONT), int(sz * SS), layout_engine=ImageFont.Layout.RAQM if features.check("raqm") else ImageFont.Layout.BASIC)
        except Exception:
            _f[sz] = ImageFont.truetype(str(FONT), int(sz * SS))
    return _f[sz]


def wrap(text, f, maxw):
    lines, cur = [], ""
    for w in str(text).split():
        t = (cur + " " + w).strip()
        if f.getlength(t) > maxw * SS and cur:
            lines.append(cur); cur = w
        else:
            cur = t
    return (lines + [cur]) if cur else (lines or [""])


def _text(d, cx, cy, text, sz, col, maxw, stroke=0, scol=None):
    f = font(sz)
    lines = wrap(text, f, maxw)
    lh = sum(f.getmetrics()) * 1.0
    y = cy * SS - lh * len(lines) / 2
    for ln in lines:
        d.text((cx * SS - f.getlength(ln) / 2, y), ln, font=f, fill=col, stroke_width=int(stroke * SS), stroke_fill=scol)
        y += lh
    return len(lines)


def _new(w, h):
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def _done(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def board(text, sub="", w=560):
    h = 330 if sub else 260
    im, d = _new(w + 20, h + 90)
    ox, oy = 10, 70
    for x in (w * 0.22, w * 0.78):   # hanging ropes
        d.line([(ox + x) * SS, 0, (ox + x) * SS, oy * SS], fill=OUTL, width=6 * SS)
    d.rounded_rectangle([ox * SS, oy * SS, (ox + w) * SS, (oy + h) * SS], radius=26 * SS, fill=(150, 98, 56), outline=OUTL, width=6 * SS)
    d.rounded_rectangle([(ox + 22) * SS, (oy + 22) * SS, (ox + w - 22) * SS, (oy + h - 22) * SS], radius=14 * SS, fill=(40, 72, 62), outline=OUTL, width=4 * SS)
    if sub:
        _text(d, ox + w / 2, oy + h * 0.40, text, 92, (255, 255, 255), w - 90)
        _text(d, ox + w / 2, oy + h * 0.74, sub, 48, (255, 226, 130), w - 90)
    else:
        _text(d, ox + w / 2, oy + h / 2, text, 86, (255, 255, 255), w - 90)
    return _done(im, w + 20, h + 90)


def callout(text, w=620):
    f = font(76)
    lines = wrap(text, f, w - 70)
    h = 60 + 96 * len(lines)
    im, d = _new(w, h + 20)
    d.rounded_rectangle([6 * SS, 6 * SS, (w - 6) * SS, (h + 8) * SS], radius=36 * SS, fill=(232, 62, 70), outline=OUTL, width=7 * SS)
    d.rounded_rectangle([20 * SS, 18 * SS, (w - 20) * SS, 18 * SS + 34 * SS], radius=18 * SS, fill=(246, 110, 112))
    _text(d, w / 2, h / 2 + 10, text, 76, (255, 255, 255), w - 70, 3, OUTL)
    return _done(im, w, h + 20)


def tag(text, w=420):
    h = 190
    im, d = _new(w, h)
    pts = [(10, 40), (w - 90, 40), (w - 10, h / 2), (w - 90, h - 40), (10, h - 40)]
    d.polygon([(x * SS, y * SS) for x, y in pts], fill=(255, 214, 64), outline=OUTL)
    d.line([(x * SS, y * SS) for x, y in pts + [pts[0]]], fill=OUTL, width=6 * SS, joint="curve")
    d.ellipse([(w - 120) * SS, (h / 2 - 12) * SS, (w - 96) * SS, (h / 2 + 12) * SS], fill=(255, 255, 255), outline=OUTL, width=4 * SS)
    _text(d, (w - 80) / 2 + 10, h / 2, text, 62, (200, 30, 40), w - 200)
    return _done(im, w, h)


def calendar(value, label="", w=300):
    h = 360
    im, d = _new(w, h)
    d.rounded_rectangle([8 * SS, 8 * SS, (w - 8) * SS, (h - 8) * SS], radius=22 * SS, fill=(252, 252, 248), outline=OUTL, width=6 * SS)
    d.rounded_rectangle([8 * SS, 8 * SS, (w - 8) * SS, 100 * SS], radius=22 * SS, fill=(214, 50, 56), outline=OUTL, width=6 * SS)
    d.rectangle([14 * SS, 70 * SS, (w - 14) * SS, 100 * SS], fill=(214, 50, 56))
    _text(d, w / 2, 56, label or "", 52, (255, 255, 255), w - 40)
    _text(d, w / 2, 215, str(value), 170, (40, 30, 50), w - 40)
    return _done(im, w, h)


def bubble(content, w=420):
    """thought bubble holding an emoji or a short word"""
    h = 330
    im, d = _new(w, h + 90)
    d.ellipse([20 * SS, 10 * SS, (w - 20) * SS, (h - 40) * SS], fill=(255, 255, 255), outline=OUTL, width=7 * SS)
    for cx, cy, r in ((w * 0.30, 22, 54), (w * 0.72, 30, 60), (w * 0.5, 4, 60)):
        d.ellipse([(cx - r) * SS, (cy + 20) * SS, (cx + r) * SS, (cy + 20 + r * 1.6) * SS], fill=(255, 255, 255)) if False else None
    for cx, cy, r in ((w * 0.36, h - 20, 22), (w * 0.30, h + 34, 14), (w * 0.26, h + 70, 9)):
        d.ellipse([(cx - r) * SS, (cy - r) * SS, (cx + r) * SS, (cy + r) * SS], fill=(255, 255, 255), outline=OUTL, width=5 * SS)
    if content and all(ord(c) > 0x2000 or c in "️" for c in content.strip()) and len(content.strip()) <= 6:
        e = emoji_sprite(content.strip(), 190)
        im.alpha_composite(e.resize((e.size[0] * SS, e.size[1] * SS)), (int(w / 2 * SS - e.size[0] * SS / 2), int((h - 40) / 2 * SS - e.size[1] * SS / 2 + 10 * SS)))
    else:
        _text(d, w / 2, (h - 30) / 2, content, 64, (40, 30, 50), w - 110)
    return _done(im, w, h + 90)


def counter(value, prefix="", suffix="", w=560):
    h = 190
    im, d = _new(w, h)
    d.rounded_rectangle([8 * SS, 8 * SS, (w - 8) * SS, (h - 8) * SS], radius=36 * SS, fill=(44, 156, 96), outline=OUTL, width=7 * SS)
    d.rounded_rectangle([22 * SS, 20 * SS, (w - 22) * SS, 62 * SS], radius=20 * SS, fill=(86, 192, 134))
    txt = f"{prefix}{value:,}{suffix}"
    _text(d, w / 2, h / 2 + 6, txt, 100, (255, 255, 255), w - 60, 3, OUTL)
    return _done(im, w, h)


_em = {}


def emoji_sprite(e, size):
    key = (e, size)
    if key in _em:
        return _em[key]
    f = ImageFont.truetype(str(EMOJI), 109)
    tmp = Image.new("RGBA", (170, 170), (0, 0, 0, 0))
    ImageDraw.Draw(tmp).text((10, 10), e, font=f, embedded_color=True)
    bb = tmp.getbbox()
    if not bb:
        tmp = Image.new("RGBA", (170, 170), (0, 0, 0, 0)); ImageDraw.Draw(tmp).text((10, 10), "⭐", font=f, embedded_color=True); bb = tmp.getbbox()
    spr = tmp.crop(bb)
    s = size / max(spr.size)
    _em[key] = spr.resize((int(spr.size[0] * s), int(spr.size[1] * s)), Image.LANCZOS)
    return _em[key]


DEFAULT_POS = {"board": (0.5, 0.30), "callout": (0.5, 0.17), "tag": (0.62, 0.25), "bubble": (0.5, 0.26), "calendar": (0.24, 0.23),
               "counter": (0.5, 0.21), "emoji": (0.5, 0.28)}
POS_NAMES = {"top": (0.5, 0.14), "center": (0.5, 0.34), "left": (0.26, 0.28), "right": (0.74, 0.28), "bottom": (0.5, 0.52)}


def ease_back(p, s=1.8):
    p -= 1
    return 1 + (s + 1) * p ** 3 + s * p ** 2


def build(prop):
    t = prop.get("type")
    if t == "board":
        return board(str(prop.get("text", "")), str(prop.get("sub", "")))
    if t == "callout":
        return callout(str(prop.get("text", "")))
    if t == "tag":
        return tag(str(prop.get("text", "")))
    if t == "calendar":
        return calendar(prop.get("value", prop.get("text", "1")), prop.get("label", "दिन" if features.check("raqm") else "Day"))
    if t == "bubble":
        return bubble(str(prop.get("text") or prop.get("emoji") or "💡"))
    if t == "emoji":
        return emoji_sprite(str(prop.get("emoji") or prop.get("text") or "⭐"), 300)
    return None


def prop_frame(prop, t, W, H, anchor=None):
    """-> (sprite RGBA, (x, y) top-left) for the prop at time t since it appeared, or None."""
    kind = prop.get("type")
    if t < 0:
        return None
    if kind == "counter":
        a, b = int(prop.get("from", 0)), int(prop.get("to", 0))
        dur = float(prop.get("count_secs", 1.6))
        v = int(a + (b - a) * min(1.0, t / dur) ** 0.7)
        key = ("counter", v)
        if prop.get("_key") != key:
            prop["_spr"], prop["_key"] = counter(v, prop.get("prefix", ""), prop.get("suffix", "")), key
        spr = prop["_spr"]
    else:
        if "_spr" not in prop:
            prop["_spr"] = build(prop)
        spr = prop["_spr"]
    if spr is None:
        return None
    pos = POS_NAMES.get(prop.get("pos"), DEFAULT_POS.get(kind, (0.5, 0.3)))
    cx, cy = (anchor if (anchor and kind == "bubble") else (W * pos[0], H * pos[1]))
    p = min(1.0, t / 0.38)
    s = max(0.05, ease_back(p)) if p < 1 else 1.0
    s *= 1.0 + 0.015 * math.sin(t * 2.6)
    w, h = max(1, int(spr.size[0] * s)), max(1, int(spr.size[1] * s))
    im = spr.resize((w, h), Image.BILINEAR)
    if p < 1:
        im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * min(1, p * 3))))
    rot = {"callout": -3, "tag": 6, "calendar": -4}.get(kind, 0)
    if rot:
        im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    return im, (int(cx - im.size[0] / 2), int(cy - im.size[1] / 2 + 5 * math.sin(t * 2.0)))
