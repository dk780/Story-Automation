"""Builds the video: one shot per narrated sentence, each with its own camera move and caption, dissolves between shots,
narration + background music that ducks under the voice."""
import glob, random, re, shutil, subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, features, ImageOps
try:
    import numpy as np, cv2
except Exception:  # simple zoom/pan mode still works without them
    np = cv2 = None


def _find_ffmpeg():
    found = shutil.which("ffmpeg")
    if found:
        return found
    import imageio_ffmpeg  # static ffmpeg bundled in a pip package
    return imageio_ffmpeg.get_ffmpeg_exe()


FFMPEG = _find_ffmpeg()


def run(cmd):
    cmd = [FFMPEG if c == "ffmpeg" else c for c in cmd]
    try:
        subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    except subprocess.CalledProcessError as e:
        print("ffmpeg failed:", e.stderr.decode(errors="replace")[-1500:])
        raise


def duration(path):
    probe = shutil.which("ffprobe")
    if probe:
        out = subprocess.run([probe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                             capture_output=True, text=True, check=True).stdout
        return float(out.strip())
    err = subprocess.run([FFMPEG, "-i", str(path)], capture_output=True, text=True, stdin=subprocess.DEVNULL).stderr
    h, m, s = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.?\d*)", err).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


# ---------- camera moves ----------
MOVES = ["zoom_in", "zoom_out", "pan_right", "pan_left", "tilt_up", "zoom_in_left", "zoom_in_right", "tilt_down"]


def move_filter(kind, frames, w, h, fps):
    n = max(frames, 2)
    cx, cy = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    z, x, y = {
        "zoom_in": (f"1+0.22*on/{n}", cx, cy),
        "zoom_out": (f"1.22-0.22*on/{n}", cx, cy),
        "pan_right": ("1.2", f"(iw-iw/zoom)*on/{n}", cy),
        "pan_left": ("1.2", f"(iw-iw/zoom)*(1-on/{n})", cy),
        "tilt_up": ("1.2", cx, f"(ih-ih/zoom)*(1-on/{n})"),
        "tilt_down": ("1.2", cx, f"(ih-ih/zoom)*on/{n}"),
        "zoom_in_left": (f"1+0.25*on/{n}", "(iw-iw/zoom)*0.15", cy),
        "zoom_in_right": (f"1+0.25*on/{n}", "(iw-iw/zoom)*0.85", cy),
    }[kind]
    return f"scale=2560:-2,zoompan=z='{z}':x='{x}':y='{y}':d={n}:s={w}x{h}:fps={fps}"


# ---------- captions ----------
def captions_available(cfg):
    if not cfg.get("captions", True):
        return False
    if not Path(cfg["caption_font"]).exists():
        print("  captions off: font file missing:", cfg["caption_font"]); return False
    if cfg["language"] == "hindi" and not (features.check("raqm") and features.check("fribidi")):
        print("  captions off: this machine cannot shape Devanagari text (raqm/fribidi missing)"); return False
    return True


def caption_image(text, cfg, speaker=None, color=None, title=None, hl=None):
    """Caption as a full-frame RGBA image. hl = index of the word to highlight (karaoke style), or None."""
    w, h = cfg["video"]["width"], cfg["video"]["height"]
    size = cfg.get("caption_size", 46)
    mk = lambda sz: ImageFont.truetype(cfg["caption_font"], sz, layout_engine=ImageFont.Layout.RAQM) \
        if features.check("raqm") else ImageFont.truetype(cfg["caption_font"], sz)
    font, small = mk(size), mk(int(size * 0.72))
    words = text.split()
    lines, cur = [], []
    for i, word in enumerate(words):
        trial = " ".join(w_ for _, w_ in cur + [(i, word)])
        if font.getlength(trial) > w * 0.84 and cur:
            lines.append(cur); cur = [(i, word)]
        else:
            cur.append((i, word))
    lines.append(cur)
    lh = int(size * 1.5)
    texts = [" ".join(w_ for _, w_ in ln) for ln in lines]
    box_w = int(max(font.getlength(t) for t in texts)) + 56
    box_h = lh * len(lines) + 26
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x0, y0 = (w - box_w) // 2, h - box_h - 46 - int(cfg.get("caption_lift", 0))
    d.rounded_rectangle([x0, y0, x0 + box_w, y0 + box_h], radius=16, fill=(0, 0, 0, 160),
                        outline=(color or (255, 255, 255)) + (230,) if speaker else None, width=3 if speaker else 0)
    for li, ln in enumerate(lines):
        line_w = font.getlength(texts[li])
        x = (w - line_w) / 2
        for idx, word in ln:
            on = hl is not None and idx == hl
            d.text((x, y0 + 10 + li * lh), word, font=font, fill=(255, 214, 64) if on else "white",
                   stroke_width=3 if on else 2, stroke_fill="black")
            x += font.getlength(word + " ")
    if title:  # title banner on the opening shot
        big = mk(60)
        tl, cur = [], ""
        for word in title.split():
            trial = (cur + " " + word).strip()
            if big.getlength(trial) > w * 0.82 and cur:
                tl.append(cur); cur = word
            else:
                cur = trial
        tl.append(cur)
        bh = 84 * len(tl) + 24
        d.rounded_rectangle([60, 36, w - 60, 36 + bh], radius=22, fill=(0, 0, 0, 150), outline=(255, 205, 90, 255), width=3)
        for i, line in enumerate(tl[:3]):
            d.text(((w - big.getlength(line)) / 2, 48 + i * 84), line, font=big, fill=(255, 224, 140), stroke_width=3, stroke_fill=(60, 30, 0))
    if speaker:  # name tag of whoever is talking
        tw = small.getlength(speaker)
        cw, ch = int(tw) + 40, int(size * 0.72 * 1.5) + 6
        d.rounded_rectangle([x0 + 18, y0 - ch + 4, x0 + 18 + cw, y0 + 4], radius=12, fill=(color or (255, 170, 60)) + (255,))
        d.text((x0 + 38, y0 - ch + 6), speaker, font=small, fill=(20, 20, 20))
    return img, len(words)


def caption_states(text, cfg, speaker=None, color=None, title=None):
    """Pre-renders the caption once per highlighted word. Returns (states, n_words); states[0] = no highlight."""
    base, n = caption_image(text, cfg, speaker, color, title, None)
    bb = base.getbbox()
    if not bb:
        return [], 0
    states = []
    for hl in [None] + list(range(n)):
        im = base if hl is None else caption_image(text, cfg, speaker, color, title, hl)[0]
        arr = np.asarray(im.crop(bb))
        states.append((np.ascontiguousarray(arr[..., 2::-1]).astype(np.float32), (arr[..., 3:4] / 255.0).astype(np.float32)))
    return states, n, bb


def caption_png(text, cfg, path, speaker=None, color=None, title=None):   # used by the simple (zoom/pan) fallback
    caption_image(text, cfg, speaker, color, title, None)[0].save(path)


def word_starts(text, speech_dur):
    words = text.split()
    tot = sum(len(w_) + 1 for w_ in words) or 1
    out, acc = [], 0
    for w_ in words:
        out.append(acc / tot * speech_dur)
        acc += len(w_) + 1
    return out


# ---------- 3D-style camera (depth parallax) ----------
CAMS = ["orbit_right", "orbit_left", "push_in", "pull_back", "rise", "drop"]


def _cam(kind, e):
    """-> (cam_x, cam_y, zoom, parallax_x) for eased progress e in 0..1"""
    sway = 0.7 * np.sin(np.pi * e)
    return {
        "orbit_right": (-1 + 2 * e, 0.0, 1.14, -1 + 2 * e),
        "orbit_left": (1 - 2 * e, 0.0, 1.14, 1 - 2 * e),
        "push_in": (0.25 * (e - .5), 0.0, 1.08 + 0.18 * e, sway),
        "pull_back": (0.25 * (e - .5), 0.0, 1.26 - 0.18 * e, -sway),
        "rise": (0.0, -1 + 2 * e, 1.14, 0.4 * sway),
        "drop": (0.0, 1 - 2 * e, 1.14, -0.4 * sway),
    }[kind]


def envelope(audio_path, fps, frames):
    """loudness of the voice per video frame (0..1), used to make the speaker bob while talking"""
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", str(audio_path), "-ac", "1", "-ar", "8000", "-f", "f32le", "-"],
                         capture_output=True, stdin=subprocess.DEVNULL).stdout
    x = np.frombuffer(raw, dtype=np.float32)
    hop = max(int(8000 / fps), 1)
    n = len(x) // hop
    rms = np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(1)) if n else np.zeros(1)
    rms = rms / (np.percentile(rms, 95) + 1e-6)
    rms = np.clip(rms, 0, 1)
    rms = np.convolve(rms, np.ones(3) / 3, mode="same")          # smooth, so it moves like breath/speech not jitter
    out = np.zeros(frames, dtype=np.float32)
    out[:min(frames, len(rms))] = rms[:frames]
    return out


FX_WORDS = {
    "ripple": ["water", "river", "ocean", "sea ", "lake", "yamuna", "ganga", "pond", "rain", "flood", "wave"],
    "flicker": ["fire", "flame", "burn", "torch", "lanka", "agni", "yajna", "diya", "lamp", "blaze", "inferno"],
    "flash": ["thunder", "lightning", "vajra", "storm"],
    "shake": ["battle", "war ", "clash", "fight", "explosion", "charge", "roar", "attack", "quake", "crash", "collapse"],
    "rays": ["sun", "divine", "glow", "radiant", "blessing", "heaven", "temple", "golden", "aura", "light"],
    "mist": ["mountain", "cloud", "sky", "himalaya", "kailash", "forest", "mist", "fog", "valley", "river", "ocean"],
    "speed": ["leap", "jump", "fly", "flying", "race", "rush", "speed", "dash", "chase", "gallop", "soar"],
}


def effects_for(text, limit=3):
    t = (text or "").lower()
    hits = sorted(((sum(t.count(w_) for w_ in ws), name) for name, ws in FX_WORDS.items()), reverse=True)
    return [n for c, n in hits if c > 0][:limit]


def make_particles(rnd, W, H, count=60, embers=False):
    return [dict(x=rnd.uniform(0, W), y=rnd.uniform(0, H), vx=rnd.uniform(-8, 8), vy=-rnd.uniform(40, 120) if embers else -rnd.uniform(10, 38),
                 r=rnd.choice([1, 2, 2, 3, 4] if embers else [1, 1, 2, 2, 3]), ph=rnd.uniform(0, 6.28), sp=rnd.uniform(1.0, 2.6)) for _ in range(count)]


class Fx:
    """Cheap, good-looking motion effects: water ripple, fire flicker + embers, mist, light rays, shake, lightning, speed lines, glow."""

    def __init__(self, W, H, effects, seed, dust=True):
        self.W, self.H, self.eff = W, H, set(effects)
        rs = np.random.RandomState(seed)
        self.rnd = random.Random(seed)
        self.dust = make_particles(self.rnd, W, H, 55) if dust else []
        self.embers = make_particles(self.rnd, W, H, 70, True) if "flicker" in self.eff else []
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        if "mist" in self.eff:
            n = cv2.resize(rs.rand(14, 40).astype(np.float32), (W * 2, H), interpolation=cv2.INTER_CUBIC)
            n = cv2.GaussianBlur(n, (0, 0), 25)
            n = (n - n.min()) / (np.ptp(n) + 1e-6)
            self.fog = np.repeat((n ** 1.6 * 70).astype(np.uint8)[..., None], 3, axis=2) * np.array([1.0, 1.0, 1.0], np.uint8)
        if "rays" in self.eff:
            th = np.arctan2(yy - (-H * 0.15), xx - W * 0.78)
            m = np.clip(np.sin(th * 11 + 0.6) * 0.5 + 0.5, 0, 1) ** 3 * np.clip(1 - np.hypot(xx - W * 0.78, yy + H * 0.15) / (W * 1.1), 0, 1)
            m = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 6)
            self.rays = (m[..., None] * np.array([120, 190, 255], np.float32) * 0.55).astype(np.uint8)   # warm (BGR) light
        if "speed" in self.eff:
            th = np.arctan2(yy - H / 2, xx - W / 2)
            r = np.hypot(xx - W / 2, yy - H / 2) / (W / 2)
            m = ((np.sin(th * 60 + rs.rand() * 6) > 0.92) * np.clip(r - 0.45, 0, 1) * 1.6).astype(np.float32)
            self.speed = (cv2.GaussianBlur(m, (0, 0), 1.2)[..., None] * 255).astype(np.uint8).repeat(3, axis=2)
        gx = np.exp(-(((xx - W * 0.5) / (W * 0.30)) ** 2 + ((yy - H * 0.42) / (H * 0.38)) ** 2))
        self.glow = (gx[..., None] * np.array([60, 150, 255], np.float32)).astype(np.uint8)
        self.flash_at = sorted(self.rnd.sample(range(10, 90), 2)) if "flash" in self.eff else []
        self.wm = np.clip((np.arange(H, dtype=np.float32) / H - 0.45) / 0.3, 0, 1)   # water = lower part of the picture

    def warp(self, mapx, mapy, t, f):
        if "ripple" in self.eff:
            rip = 5.0 * np.sin(np.arange(self.H, dtype=np.float32) / 9.0 + t * 3.2) * self.wm
            mapx = mapx + rip[:, None]
            mapy = mapy + (2.2 * np.sin(np.arange(self.W, dtype=np.float32) / 40.0 + t * 2.0))[None, :] * self.wm[:, None]
        if "shake" in self.eff:
            amp = 5.0 * (0.55 + 0.45 * np.sin(t * 2.4))
            mapx = mapx + amp * np.sin(f * 2.1 + 1.0)
            mapy = mapy + amp * np.sin(f * 2.9)
        return mapx.astype(np.float32), mapy.astype(np.float32)

    def post(self, frame, t, f):
        W, H = self.W, self.H
        if "flicker" in self.eff:
            k = 1.0 + 0.07 * (np.sin(t * 56) + 0.6 * np.sin(t * 107 + 1.3)) / 1.6
            frame = cv2.convertScaleAbs(frame, alpha=k, beta=3)
        if "mist" in self.eff:
            off = int((t * 22) % W)
            frame = cv2.add(frame, self.fog[:, off:off + W])
        if "rays" in self.eff:
            frame = cv2.add(frame, cv2.convertScaleAbs(self.rays, alpha=0.65 + 0.35 * np.sin(t * 0.9)))
        if "rays" in self.eff or "flicker" in self.eff:
            frame = cv2.add(frame, cv2.convertScaleAbs(self.glow, alpha=0.10 + 0.07 * np.sin(t * 1.7)))
        if "speed" in self.eff and f % 2 == 0:
            frame = cv2.add(frame, self.speed)
        for fa in self.flash_at:
            if 0 <= f - fa < 4:
                frame = cv2.add(frame, int(130 * (1 - (f - fa) / 4)))
        layer = np.zeros((H, W, 3), np.uint8)
        for group, col in ((self.dust, (120, 200, 255)), (self.embers, (40, 130, 255))):
            for q in group:
                x_, y_ = (q["x"] + q["vx"] * t) % W, (q["y"] + q["vy"] * t) % H
                tw = 0.55 + 0.45 * np.sin(q["ph"] + t * q["sp"] * 2)
                cv2.circle(layer, (int(x_), int(y_)), q["r"], (int(col[0] * tw), int(col[1] * tw), int(col[2] * tw)), -1, cv2.LINE_AA)
        if self.dust or self.embers:
            frame = cv2.add(frame, cv2.add(layer, cv2.GaussianBlur(layer, (0, 0), 3)))
        return frame


def load_clip(path, W, H):
    """Decode an AI video clip into W x H frames (cover-fit). Returns (frames, fps)."""
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 24
    frames = []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        h, w = fr.shape[:2]
        s = max(W / w, H / h)
        fr = cv2.resize(fr, (int(w * s) + 1, int(h * s) + 1), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
        y0, x0 = (fr.shape[0] - H) // 2, (fr.shape[1] - W) // 2
        frames.append(np.ascontiguousarray(fr[y0:y0 + H, x0:x0 + W]))
    cap.release()
    if len(frames) < 8:
        raise RuntimeError("clip has too few frames")
    return frames, fps


def shot_clip(shot, dmap, kind, frames, cfg, cap_states, env, talk, out, cap_delay=0.0, show_until=None):
    """One shot -> mp4. Source is an AI video clip (shot['clip']) or a still picture with a depth-parallax camera."""
    W, H, fps = cfg["video"]["width"], cfg["video"]["height"], cfg["video"]["fps"]
    seed = abs(hash(str(shot["image"]))) & 0xFFFF
    fx = Fx(W, H, shot.get("vfx") or [], seed, dust=cfg.get("particles", True))
    clip = None
    if shot.get("clip"):
        try:
            clip = load_clip(shot["clip"], W, H)
        except Exception as e:
            print("  AI clip unusable, using the picture instead:", str(e)[:100])
    if clip is None:
        img = cv2.imread(str(shot["image"]))
        ih, iw = img.shape[:2]
        depth = cv2.resize(dmap, (iw, ih)).astype(np.float32)
        PX, PY, S = 0.034 * iw, 0.028 * ih, 0.013 * ih
    xs = (np.arange(W, dtype=np.float32) + 0.5) / W
    ys = (np.arange(H, dtype=np.float32) + 0.5) / H
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    vig = np.repeat(((1 - 0.35 * (((xx / W - .5) ** 2 + (yy / H - .5) ** 2) * 2.2)) * 255).astype(np.uint8)[..., None], 3, axis=2)
    states = cap_states[0] if cap_states else []
    bb = cap_states[2] if cap_states else None
    starts = word_starts(shot["text"], shot["speech"]) if cap_states else []
    cmd = [FFMPEG, "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
           "-frames:v", str(frames), "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", str(out)]
    errlog = open(str(out) + ".log", "wb")
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=errlog)
    try:
        for f in range(frames):
            t = f / fps
            p = f / max(frames - 1, 1)
            e = p * p * (3 - 2 * p)
            a = float(env[f]) if f < len(env) else 0.0
            if clip is not None:   # real animated footage: slow push-in, ping-pong if the clip is shorter than the shot
                fr_list, sfps = clip
                n = len(fr_list)
                si = int(t * sfps) % (2 * (n - 1)) if n > 1 else 0
                si = si if si < n else 2 * (n - 1) - si
                z = 1.0 + 0.07 * e
                M = np.float32([[z, 0, W * (1 - z) / 2], [0, z, H * (1 - z) / 2]])
                frame = cv2.warpAffine(fr_list[si], M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
                if fx.eff & {"shake", "ripple"}:
                    mx, my = fx.warp(np.broadcast_to(xx, (H, W)).copy(), np.broadcast_to(yy, (H, W)).copy(), t, f)
                    frame = cv2.remap(frame, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
            else:
                cx, cy, z, px = _cam(kind, e)
                z = z * (1 + 0.007 * a * talk)
                ww, hh = iw / z, ih / z
                mxm, mym = (iw - ww) / 2 * 0.55, (ih - hh) / 2 * 0.55
                ccx, ccy = iw / 2 + cx * mxm, ih / 2 + cy * mym
                bx = np.broadcast_to((ccx - ww / 2 + xs * ww)[None, :], (H, W)).astype(np.float32)
                by = np.broadcast_to((ccy - hh / 2 + ys * hh)[:, None], (H, W)).astype(np.float32)
                dv = cv2.remap(depth, bx, by, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101) - 0.5
                breath = np.sin(2 * np.pi * f / (fps * 3.4)) * 0.0015 * ih
                mapx = bx + px * PX * dv
                mapy = by + (cy * PY * dv) + (a * talk * S + breath) * (dv + 0.5) ** 2
                mapx, mapy = fx.warp(mapx, mapy, t, f)
                frame = cv2.remap(img, mapx, mapy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
            frame = cv2.multiply(frame, vig, scale=1 / 255.0)
            frame = fx.post(frame, t, f)
            if states:   # karaoke captions: the word being spoken is highlighted
                cur = max([i for i, s_ in enumerate(starts) if s_ <= t - 0.04], default=-1)
                rgb, alpha = states[cur + 1 if t <= shot["speech"] + 0.3 else 0]
                x0, y0, x1, y1 = bb
                # the caption appears once the dissolve from the previous shot is done and is gone before the next dissolve starts
                vis = min(1.0, max(0.0, (t - cap_delay) / 0.12)) * (1.0 if show_until is None else min(1.0, max(0.0, (show_until - t) / 0.08)))
                if vis > 0:
                    reg = frame[y0:y1, x0:x1].astype(np.float32)
                    frame[y0:y1, x0:x1] = (reg * (1 - alpha * vis) + rgb * (alpha * vis)).astype(np.uint8)
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        proc.wait()
    finally:
        errlog.close()
    if proc.returncode != 0:
        raise subprocess.CalledProcessError(proc.returncode, cmd, stderr=Path(str(out) + ".log").read_bytes())


# ---------- main render ----------
def render(plan, cfg, workdir, out_path, mood=None):
    """plan: list of scenes; each scene is a list of shots {audio, image, text}."""
    w, h, fps = cfg["video"]["width"], cfg["video"]["height"], cfg["video"]["fps"]
    xf = cfg.get("crossfade", 0.5)
    xf_frames = int(round(xf * fps))
    xf = xf_frames / fps
    use_caps = captions_available(cfg)
    use_3d = cfg.get("animation", "parallax") == "parallax" and cv2 is not None
    if cfg.get("animation", "parallax") == "parallax" and cv2 is None:
        print("  OpenCV not installed: using simple zoom/pan instead of the 3D camera")
    if use_3d:
        import depth as depthmod
    rnd = random.Random(7)
    wavs, scene_files, prev_move, shot_no = [], [], None, 0

    for si, scene in enumerate(plan):
        clips, durs = [], []
        for ki, shot in enumerate(scene):
            pad = 0.7 if ki == len(scene) - 1 else 0.12           # a breath between scenes
            raw = duration(shot["audio"])
            frames = int(-(-(raw + pad) * fps // 1))               # whole frames, so picture and voice never drift
            d = frames / fps
            wav = workdir / f"w_{si:02d}_{ki:02d}.wav"
            fx = (shot.get("fx") + ",") if shot.get("fx") else ""
            run(["ffmpeg", "-y", "-i", shot["audio"], "-af", f"{fx}apad=whole_dur={d:.6f}", "-t", f"{d:.6f}",
                 "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", str(wav)])
            wavs.append(wav)
            total = frames + xf_frames                              # extra tail overlaps into the next shot
            clip = workdir / f"c_{si:02d}_{ki:02d}.mp4"
            png, cap_states = None, None
            who = (shot.get("label") or shot.get("speaker")) if shot.get("speaker") and shot["speaker"] != "Narrator" else None
            if use_caps:
                png = workdir / f"cap_{si:02d}_{ki:02d}.png"
                caption_png(shot["text"], cfg, png, who, shot.get("color"), shot.get("title"))
                if use_3d and cfg.get("caption_highlight", True):
                    try:
                        cap_states = caption_states(shot["text"], cfg, who, shot.get("color"), shot.get("title"))
                        if not cap_states or not cap_states[0]:
                            cap_states = None
                    except Exception as e:
                        print("  word highlight unavailable:", str(e)[:100]); cap_states = None
            shot["speech"] = raw
            done = False
            if use_3d:
                try:
                    kind = rnd.choice([m for m in CAMS if m != prev_move]); prev_move = kind
                    dmap = None if shot.get("clip") else depthmod.depth_for(shot["image"], cfg)
                    talk = cfg.get("talk_motion", 1.0) if (shot.get("speaker") and shot["speaker"] != "Narrator") else cfg.get("narrator_motion", 0.35)
                    st = cap_states if cap_states else None
                    if st is None and png is not None:   # captions as a static overlay when word highlighting is off
                        st = None
                    shot_clip(shot, dmap, kind, total, cfg, st, envelope(shot["audio"], fps, total), talk, clip,
                              cap_delay=(xf if ki > 0 else 0.0), show_until=(frames / fps if ki < len(scene) - 1 else None))
                    if png is not None and st is None:   # add the static caption with ffmpeg
                        tmp = workdir / f"c_{si:02d}_{ki:02d}_cap.mp4"
                        run(["ffmpeg", "-y", "-i", str(clip), "-i", str(png), "-filter_complex", "[0:v][1:v]overlay=0:0:format=auto,format=yuv420p[o]",
                             "-map", "[o]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", str(tmp)])
                        tmp.replace(clip)
                    done = True
                except Exception as e:
                    print("  3D camera failed for a shot, using simple zoom:", str(e)[:200])
            if not done:
                kind = rnd.choice([m for m in MOVES if m != prev_move]); prev_move = kind
                chain = f"{move_filter(kind, total, w, h, fps)},format=yuv420p"
                cmd = ["ffmpeg", "-y", "-i", shot["image"]]
                if png:
                    cmd += ["-i", str(png), "-filter_complex", f"[0:v]{chain}[v];[v][1:v]overlay=0:0:format=auto,format=yuv420p[o]", "-map", "[o]"]
                else:
                    cmd += ["-vf", chain]
                cmd += ["-frames:v", str(total), "-r", str(fps), "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", str(clip)]
                run(cmd)
            clips.append(clip); durs.append(d); shot_no += 1

        scene_out = workdir / f"scene_{si:02d}.mp4"
        sum_d = sum(durs)
        enc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p"]
        if len(clips) == 1:
            run(["ffmpeg", "-y", "-i", str(clips[0]), "-t", f"{sum_d:.6f}"] + enc + [str(scene_out)])
        else:
            def chain_cmd(kinds):
                cmd = ["ffmpeg", "-y"]
                for c in clips:
                    cmd += ["-i", str(c)]
                parts, prev, acc = [], "[0:v]", 0.0
                for k in range(1, len(clips)):
                    acc += durs[k - 1]
                    parts.append(f"{prev}[{k}:v]xfade=transition={kinds[k - 1]}:duration={xf:.4f}:offset={acc:.4f}[x{k}]")
                    prev = f"[x{k}]"
                return cmd + ["-filter_complex", ";".join(parts), "-map", prev, "-t", f"{sum_d:.6f}"] + enc + [str(scene_out)]
            kinds = []
            for k in range(1, len(clips)):   # same picture -> plain dissolve; new picture -> a more dynamic transition
                same = scene[k]["image"] == scene[k - 1]["image"]
                kinds.append("fade" if same or not cfg.get("transitions", True) else rnd.choice(["fade", "smoothleft", "smoothright", "circleopen", "zoomin", "slideup", "fade"]))
            try:
                run(chain_cmd(kinds))
            except Exception:
                print("  a transition type is unsupported by this ffmpeg; using plain dissolves")
                run(chain_cmd(["fade"] * len(kinds)))
        scene_files.append(scene_out)
        print(f"  rendered scene {si + 1}/{len(plan)} ({len(clips)} shots)")

    def concat(files, name, ext):
        lst = workdir / f"{name}.txt"
        lst.write_text("".join(f"file '{Path(f).resolve()}'\n" for f in files))
        out = workdir / f"{name}_all{ext}"
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out)])
        return out

    video, voice = concat(scene_files, "v", ".mp4"), concat(wavs, "a", ".wav")
    total_t = duration(voice)
    tracks = sorted(glob.glob("assets/music/*.mp3"))
    mood_tracks = [t for t in tracks if mood and Path(t).stem == mood]
    track = mood_tracks[0] if mood_tracks else (random.choice(tracks) if tracks else None)
    if track:
        mv = cfg.get("music_volume", 0.3)
        fo = max(total_t - 3.0, 0)
        fc = (f"[1:a]asplit=2[v1][v2];[2:a]volume={mv}[m];"
              f"[m][v1]sidechaincompress=threshold=0.02:ratio=9:attack=20:release=350[duck];"
              f"[v2][duck]amix=inputs=2:duration=first:dropout_transition=0,volume=2,afade=t=out:st={fo:.2f}:d=3[a]")
        run(["ffmpeg", "-y", "-i", str(video), "-i", str(voice), "-stream_loop", "-1", "-i", track,
             "-filter_complex", fc, "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{total_t:.3f}", str(out_path)])
    else:
        run(["ffmpeg", "-y", "-i", str(video), "-i", str(voice), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{total_t:.3f}", str(out_path)])
    return duration(out_path)


def make_thumbnail(first_image, title, cfg, out_path):
    img = ImageOps.fit(Image.open(first_image).convert("RGB"), (1280, 720))
    if features.check("raqm") or cfg["language"] == "english":
        try:
            font = ImageFont.truetype(cfg["thumbnail_font"], 84)
            overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
            d = ImageDraw.Draw(overlay)
            d.rectangle([0, 420, 1280, 720], fill=(0, 0, 0, 150))
            lines, cur = [], ""
            for wd in title.split():
                if font.getlength((cur + " " + wd).strip()) > 1160 and cur:
                    lines.append(cur); cur = wd
                else:
                    cur = (cur + " " + wd).strip()
            lines.append(cur)
            for n, line in enumerate(lines[:3]):
                d.text((50, 440 + n * 95), line, font=font, fill="white", stroke_width=3, stroke_fill="black")
            img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        except Exception as e:
            print("  thumbnail text skipped:", e)
    img.save(out_path, quality=90)


def make_short(video, out_path, cfg, title, seconds=52, start=0.0):
    """Vertical 9:16 teaser (blurred background, the video centred, a call-to-action) cut from the finished video."""
    W, H = 1080, 1920
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    try:
        f1, f2 = ImageFont.truetype(cfg["thumbnail_font"], 64), ImageFont.truetype(cfg["thumbnail_font"], 52)
    except Exception:
        f1 = f2 = ImageFont.load_default()
    y = 150
    cur, lines = "", []
    for wd in title.split():
        if f1.getlength((cur + " " + wd).strip()) > W - 140 and cur:
            lines.append(cur); cur = wd
        else:
            cur = (cur + " " + wd).strip()
    lines.append(cur)
    for ln in lines[:3]:
        d.text(((W - f1.getlength(ln)) / 2, y), ln, font=f1, fill=(255, 224, 140), stroke_width=4, stroke_fill=(40, 20, 0)); y += 84
    cta = "Full story on the channel"
    d.rounded_rectangle([140, H - 330, W - 140, H - 210], radius=40, fill=(220, 40, 40, 235))
    d.text(((W - f2.getlength(cta)) / 2, H - 305), cta, font=f2, fill="white")
    png = Path(str(out_path) + ".overlay.png")
    ov.save(png)
    fc = (f"[0:v]trim=start={start}:duration={seconds},setpts=PTS-STARTPTS,split[a][b];"
          f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=28:6,eq=brightness=-0.08[bg];"
          f"[b]scale={W}:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2[m];[m][1:v]overlay=0:0:format=auto,format=yuv420p[v];"
          f"[0:a]atrim=start={start}:duration={seconds},asetpts=PTS-STARTPTS,afade=t=out:st={seconds - 1.5}:d=1.5[a2]")
    run(["ffmpeg", "-y", "-i", str(video), "-i", str(png), "-filter_complex", fc, "-map", "[v]", "-map", "[a2]",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-c:a", "aac", "-b:a", "160k", "-t", str(seconds), str(out_path)])
    return out_path
