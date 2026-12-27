"""Scene renderer: parallax background + cartoon characters + props + captions, with a moving camera.
Characters talk (mouth follows the voice), blink, breathe, gesture and react."""
import math, random, subprocess, sys
from pathlib import Path
import numpy as np, cv2
from PIL import Image
import tn_art as A, tn_bg, tn_props

ROOT = Path(__file__).resolve().parent.parent   # repo root: render.py (captions, audio envelope, ffmpeg) lives there
sys.path.append(str(ROOT))          # the story pipeline's render.py (captions, audio envelope, ffmpeg) sits next to this folder

SLOTS = {1: [("center", 0.50, 1.0, 0.0)],
         2: [("left", 0.31, 0.95, 0.0), ("right", 0.69, 0.95, 0.0)],
         3: [("left", 0.28, 0.92, 0.0), ("right", 0.72, 0.92, 0.0), ("back", 0.50, 0.78, -42)],
         4: [("left", 0.27, 0.92, 0.0), ("right", 0.73, 0.92, 0.0), ("back_l", 0.42, 0.76, -42), ("back_r", 0.60, 0.76, -42)]}
TINT = {"day": (1.0, 1.0, 1.0), "morning": (0.98, 1.0, 1.04), "evening": (0.88, 0.95, 1.06), "night": (1.08, 0.86, 0.80)}   # BGR multipliers
GESTURES = {"talk", "point", "think", "wave", "cheer", "surprise", "hands_hips", "shrug", "hold", "present", "idle"}


def ease(p):
    p = max(0.0, min(1.0, p))
    return p * p * (3 - 2 * p)


class Stage:
    def __init__(self, scene, specs, W, H, seed):
        self.W, self.H = W, H
        far, near = tn_bg.make_bg(scene.get("bg", "street"), scene.get("time", "day"), seed, W, H)
        self.tint = np.array(TINT.get(scene.get("time", "day"), TINT["day"]), np.float32)
        self.far = np.clip(cv2.cvtColor(np.asarray(far.convert("RGB")), cv2.COLOR_RGB2BGR).astype(np.float32) * self.tint, 0, 255).astype(np.uint8)
        nr = np.asarray(near)[..., [2, 1, 0, 3]].astype(np.float32)
        nr[..., :3] = nr[..., :3] * self.tint * (nr[..., 3:4] / 255.0)          # premultiplied + tinted
        self.near = np.ascontiguousarray(np.clip(nr, 0, 255).astype(np.uint8))
        self.BW, self.BH = far.size
        self.ground = int(self.BH * 0.80)
        names = [n for n in scene.get("stage", []) if n in specs][:4] or list(specs)[:1]
        self.chars = {}
        for (slot, fx, sc, dy), n in zip(SLOTS[min(len(names), 4)], names):
            self.chars[n] = dict(spec=specs[n], x=self.BW * fx, y=self.ground + 110 + dy + (0 if slot.startswith("back") else 0), scale=sc * specs[n].get("height", 1.0), slot=slot)
        self.names = names
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        self.vig = np.repeat(((1 - 0.30 * (((xx / W - .5) ** 2 + (yy / H - .5) ** 2) * 2.0)) * 255).astype(np.uint8)[..., None], 3, axis=2)

    def camera(self, mode, p, speaker):
        """-> (cx, cy, zoom) in background pixels"""
        W, H = self.W, self.H
        mean_x = float(np.mean([c["x"] for c in self.chars.values()]))
        sp = self.chars.get(speaker) or next(iter(self.chars.values()))
        face_y = sp["y"] - 400 * sp["scale"]
        e = ease(p)
        if mode == "close":
            cx, cy, z = sp["x"], face_y + 60, 1.85
        elif mode == "push_in":
            z = 1.05 + 0.5 * e; cx = mean_x + (sp["x"] - mean_x) * (0.4 + 0.6 * e); cy = face_y + 150 - 60 * e
        elif mode == "pull_out":
            z = 1.6 - 0.6 * e; cx = sp["x"] + (mean_x - sp["x"]) * e; cy = face_y + 120 + 80 * e
        elif mode == "pan_left":
            z = 1.2; cx = mean_x + 110 - 220 * e; cy = face_y + 190
        elif mode == "pan_right":
            z = 1.2; cx = mean_x - 110 + 220 * e; cy = face_y + 190
        elif mode == "wide":
            z = 0.92 + 0.04 * e; cx, cy = mean_x, self.BH * 0.56
        else:   # medium
            z = 1.18 + 0.05 * e; cx = (sp["x"] + mean_x) / 2; cy = face_y + 190
        z = max(z, max(W / self.BW, H / self.BH) + 0.02)
        cx = min(max(cx, W / 2 / z), self.BW - W / 2 / z)
        cy = min(max(cy, H / 2 / z), self.BH - H / 2 / z)
        return cx, cy, z

    def background(self, cx, cy, z):
        W, H = self.W, self.H
        fx = self.BW / 2 + (cx - self.BW / 2) * 0.65      # the far layer moves less: parallax
        fy = self.BH / 2 + (cy - self.BH / 2) * 0.8
        zf = z * 0.98
        Mf = np.float32([[zf, 0, W / 2 - fx * zf], [0, zf, H / 2 - fy * zf]])
        Mn = np.float32([[z, 0, W / 2 - cx * z], [0, z, H / 2 - cy * z]])
        far = cv2.warpAffine(self.far, Mf, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        near = cv2.warpAffine(self.near, Mn, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
        inv = 255 - near[..., 3]
        return cv2.add(cv2.multiply(far, cv2.merge([inv, inv, inv]), scale=1 / 255.0), near[..., :3])


def mouth_series(env, n):
    """voice loudness -> mouth shape 0..3 per frame, held a couple of frames so it does not flicker"""
    out, cur, hold = [], 0, 0
    for i in range(n):
        a = float(env[i]) if i < len(env) else 0.0
        tgt = 0 if a < 0.10 else 1 if a < 0.30 else 2 if a < 0.60 else 3
        if tgt != cur and hold <= 0:
            cur, hold = tgt, 2
        hold -= 1
        out.append(cur)
    return out


def blink_amount(t, seed):
    period = 3.1 + (seed % 7) * 0.22
    ph = (t + (seed % 11) * 0.37) % period
    return max(0.0, 1 - abs(ph - 0.08) / 0.08) if ph < 0.16 else 0.0


def render_shot(stage, shot, frames, fps, env, gt0, cfg, proc, cap_states=None, speech=0.0, cap_bb=None, starts=None, seed=0):
    """Draw `frames` frames of one shot and write them to `proc.stdin`. Returns nothing."""
    W, H = stage.W, stage.H
    speaker = shot.get("speaker")
    speaker = speaker if speaker in stage.chars else None
    mouths = mouth_series(env, frames)
    emo_map = {n: (shot.get("emotion", "neutral") if n == speaker else (shot.get("reactions") or {}).get(n, "happy" if shot.get("emotion") in ("happy", "laugh", "proud") else "neutral")) for n in stage.names}
    gesture = shot.get("gesture") if shot.get("gesture") in GESTURES else ("talk" if speaker else "idle")
    props = [dict(p) for p in (shot.get("props") or [])]
    order = sorted(stage.names, key=lambda n: stage.chars[n]["y"])
    cam = shot.get("camera", "medium")
    sm_env = 0.0
    for f in range(frames):
        t = f / fps
        p = f / max(frames - 1, 1)
        cx, cy, z = stage.camera(cam, p, speaker)
        shake = shot.get("shake", 0.0)
        if shake:
            cx += shake * math.sin(f * 2.3) * 6; cy += shake * math.sin(f * 3.1) * 6
        frame = stage.background(cx, cy, z)
        a_raw = float(env[f]) if f < len(env) else 0.0
        sm_env = sm_env * 0.6 + a_raw * 0.4
        for n in order:
            c = stage.chars[n]
            sx, sy = (c["x"] - cx) * z + W / 2, (c["y"] - cy) * z + H / 2
            k = c["scale"] * z
            # soft shadow
            cv2.ellipse(frame, (int(sx), int(sy)), (int(95 * k), int(20 * k)), 0, 0, 360, (40, 30, 50), -1, cv2.LINE_AA) if False else None
            x0, y0 = max(0, int(sx - 340 * k)), max(0, int(sy - 650 * k))
            x1, y1 = min(W, int(sx + 340 * k)), min(H, int(sy + 40 * k))
            if x1 - x0 < 8 or y1 - y0 < 8:
                continue
            speaking = n == speaker
            ph = f / fps
            if speaking:
                tgt = gesture
                st = dict(pose="idle", pose2=tgt, mix=ease(t / 0.35), mouth=mouths[f], sway=5 * math.sin(ph * 5.5) * sm_env, flap=11 * math.sin(ph * 9.0) * sm_env,
                          bob=-12 * sm_env + 3 * math.sin(ph * 2.2))
                st["look"] = (0.0, 0.1)
            else:
                st = dict(pose="idle", mouth=0, bob=3 * math.sin(ph * 2.0 + len(n)), sway=3 * math.sin(ph * 1.6 + len(n)), flap=0)
                st["look"] = (0.8 * np.sign(stage.chars[speaker]["x"] - c["x"]) if speaker else 0.0, 0.0)
            st["emotion"] = emo_map.get(n, "neutral")
            st["blink"] = blink_amount(gt0 + t, hash(n) & 0xFFFF)
            sprite = A.draw_character(c["spec"], st, k, (x1 - x0, y1 - y0), (sx - x0, sy - y0))
            # shadow under the feet
            sh = frame[y0:y1, x0:x1]
            ov = sh.copy()
            cv2.ellipse(ov, (int(sx - x0), int(sy - y0 - 4 * k)), (int(100 * k), int(20 * k)), 0, 0, 360, (30, 20, 40), -1, cv2.LINE_AA)
            sh[:] = cv2.addWeighted(ov, 0.32, sh, 0.68, 0)
            arr = np.asarray(sprite)
            al = arr[..., 3:4].astype(np.float32) / 255.0
            col = np.clip(arr[..., 2::-1].astype(np.float32) * stage.tint, 0, 255)
            frame[y0:y1, x0:x1] = (sh.astype(np.float32) * (1 - al) + col * al).astype(np.uint8)
        frame = cv2.multiply(frame, stage.vig, scale=1 / 255.0)
        # props
        for pr in props:
            at = float(pr.get("_at", 0.3))
            anchor = None
            if pr.get("type") == "bubble" and speaker:
                c = stage.chars[speaker]
                anchor = ((c["x"] - cx) * z + W / 2 + 40, max(230, (c["y"] - cy) * z + H / 2 - 600 * c["scale"] * z - 60))
            r = tn_props.prop_frame(pr, t - at, W, H, anchor)
            if r:
                im, (px, py) = r
                arr = np.asarray(im)
                h_, w_ = arr.shape[:2]
                xa, ya, xb, yb = max(0, px), max(0, py), min(W, px + w_), min(H, py + h_)
                if xb > xa and yb > ya:
                    sub = arr[ya - py:yb - py, xa - px:xb - px]
                    al = sub[..., 3:4].astype(np.float32) / 255.0
                    frame[ya:yb, xa:xb] = (frame[ya:yb, xa:xb].astype(np.float32) * (1 - al) + sub[..., 2::-1].astype(np.float32) * al).astype(np.uint8)
        # karaoke captions
        if cap_states:
            cur = max([i for i, s_ in enumerate(starts) if s_ <= t - 0.04], default=-1)
            rgb, alpha = cap_states[cur + 1 if t <= speech + 0.3 else 0]
            bx0, by0, bx1, by1 = cap_bb
            reg = frame[by0:by1, bx0:bx1].astype(np.float32)
            frame[by0:by1, bx0:bx1] = (reg * (1 - alpha) + rgb * alpha).astype(np.uint8)
        proc.stdin.write(frame.tobytes())
