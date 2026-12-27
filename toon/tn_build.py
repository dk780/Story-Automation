"""Turns the written episode into a finished vertical video: character voices, sound effects, music, intro, the like / subscribe /
comment ending, a Shorts teaser and a thumbnail."""
import asyncio, glob, math, os, random, re, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, features

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))
import render as R                      # root render.py: ffmpeg, captions, voice envelope
import tn_art, tn_bg, tn_cast, tn_props, tn_scene, tn_sfx


# ------------------------------------------------------------------ intro / outro
def host_scenes(outline, cfg, label):
    ch = cfg.get("channel_name", "हमारे चैनल")
    intro = {"bg": "room", "time": "day", "stage": ["Gappu", "Dadi"], "kind": "intro", "shots": [
        {"speaker": "Gappu", "text": outline["hook"], "emotion": "surprised", "gesture": "surprise", "camera": "close",
         "props": [{"type": "callout", "text": outline["title_hi"][:34], "cue": "", "pos": "top"}], "reactions": {"Dadi": "happy"}},
        {"speaker": "Dadi", "text": f"नमस्ते मेरे प्यारे बच्चों! आज की {label} सुनो, आराम से बैठो और अंत तक देखना।", "emotion": "happy", "gesture": "wave", "camera": "medium", "props": [], "reactions": {"Gappu": "happy"}},
    ]}
    outro = {"bg": "room", "time": "evening", "stage": ["Gappu", "Dadi"], "kind": "outro", "shots": [
        {"speaker": "Gappu", "text": "तो दोस्तों, कैसी लगी ये कहानी? अगर पसंद आई तो वीडियो को लाइक ज़रूर कीजिए!", "emotion": "happy", "gesture": "cheer", "camera": "medium",
         "props": [{"type": "emoji", "emoji": "👍", "cue": "लाइक", "pos": "center"}], "reactions": {"Dadi": "happy"}},
        {"speaker": "Dadi", "text": f"और {ch} को सब्सक्राइब करना मत भूलना, ताकि हर रोज़ एक नई कहानी तुम्हें मिले।", "emotion": "proud", "gesture": "present", "camera": "medium",
         "props": [{"type": "callout", "text": "SUBSCRIBE", "cue": "सब्सक्राइब", "pos": "top"}, {"type": "emoji", "emoji": "🔔", "cue": "रोज़", "pos": "center"}], "reactions": {"Gappu": "happy"}},
        {"speaker": "Gappu", "text": outline.get("comment_question") or "आपको कौन सी कहानी चाहिए? कमेंट में बताइए!", "emotion": "thinking", "gesture": "think", "camera": "close",
         "props": [{"type": "bubble", "text": "💬", "cue": "", "pos": "top"}], "reactions": {"Dadi": "happy"}},
        {"speaker": "Dadi", "text": "कमेंट ज़रूर करना, हम सब पढ़ते हैं! कल फिर मिलेंगे एक नई कहानी के साथ।", "emotion": "happy", "gesture": "wave", "camera": "wide",
         "props": [{"type": "emoji", "emoji": "💬", "cue": "कमेंट", "pos": "center"}], "reactions": {"Gappu": "laugh"}},
        {"speaker": "Gappu", "text": "तब तक के लिए, नमस्ते! जय हिंद!", "emotion": "laugh", "gesture": "cheer", "camera": "wide", "props": [], "reactions": {"Dadi": "happy"}},
    ]}
    return intro, outro


# ------------------------------------------------------------------ voices
def profile(speaker, specs, cfg):
    table = cfg["voices"]
    if speaker == "Narrator" or speaker not in specs:
        return table["narrator"]
    return table.get(specs[speaker].get("voice", "man")) or table["man"]


async def _one(text, voice, rate, pitch, path, sem):
    import edge_tts
    async with sem:
        for attempt in range(6):
            try:
                kw = {"rate": rate}
                if pitch:
                    kw["pitch"] = pitch
                await edge_tts.Communicate(text, voice, **kw).save(path)
                if os.path.exists(path) and os.path.getsize(path) > 1500:
                    return
            except Exception as e:
                print(f"  TTS retry {attempt + 1}: {str(e)[:100]}")
            await asyncio.sleep(3 * (attempt + 1))
        raise RuntimeError("TTS failed for: " + text[:40])


async def _all(jobs):
    sem = asyncio.Semaphore(4)
    await asyncio.gather(*[_one(*j, sem) for j in jobs])


def narrate(scenes, specs, cfg, work):
    jobs, paths = [], []
    for si, sc in enumerate(scenes):
        row = []
        for ki, sh in enumerate(sc["shots"]):
            p = str(work / f"a_{si:02d}_{ki:02d}.mp3")
            row.append(p)
            if not (os.path.exists(p) and os.path.getsize(p) > 1500):
                pr = profile(sh["speaker"], specs, cfg)
                jobs.append((re.sub(r"[*_#`~\[\]{}<>]", "", sh["text"]), pr["voice"], pr["rate"], pr.get("pitch"), p))
        paths.append(row)
    if jobs:
        asyncio.run(_all(jobs))
    print(f"  voices ready ({sum(len(r) for r in paths)} lines)")
    return paths


# ------------------------------------------------------------------ video
def _cue_time(text, cue, raw, i, n):
    pos = text.find(cue) if cue else -1
    frac = pos / max(len(text), 1) if pos >= 0 else (0.12 + 0.5 * i / max(n, 1))
    return max(0.2, min(raw - 0.5, frac * raw - 0.1))


def build_video(scenes, audio, specs, outline, cfg, work, out_path, mood=None):
    W, H, fps = cfg["video"]["width"], cfg["video"]["height"], cfg["video"]["fps"]
    cfg2 = {**cfg, "caption_lift": cfg.get("caption_lift", 210), "caption_size": cfg.get("caption_size", 40), "language": "hindi"}
    caps_ok = cfg.get("captions", True) and Path(cfg2["caption_font"]).exists() and features.check("raqm") and features.check("fribidi")
    if cfg.get("captions", True) and not caps_ok:
        print("  captions off: this machine cannot shape Devanagari text")
    # ---- timing ----
    wavs, plan, gt = [], [], 0.0
    sfx = []
    for si, sc in enumerate(scenes):
        row = []
        n = len(sc["shots"])
        for ki, sh in enumerate(sc["shots"]):
            raw = R.duration(audio[si][ki])
            pad = 0.55 if ki == n - 1 else 0.16
            frames = int(math.ceil((raw + pad) * fps))
            d = frames / fps
            pr = profile(sh["speaker"], specs, cfg)
            w = work / f"w_{si:02d}_{ki:02d}.wav"
            fx = (pr.get("fx") + ",") if pr.get("fx") else ""
            R.run(["ffmpeg", "-y", "-i", audio[si][ki], "-af", f"{fx}apad=whole_dur={d:.6f}", "-t", f"{d:.6f}", "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", str(w)])
            wavs.append(w)
            for pi, prop in enumerate(sh["props"]):
                prop["_at"] = _cue_time(sh["text"], prop.get("cue"), raw, pi, len(sh["props"]))
                snd = {"counter": "coin", "calendar": "ding", "emoji": "sparkle" if prop.get("emoji") not in ("👍", "🔔", "💬") else "ding"}.get(prop["type"], "pop")
                sfx.append((gt + prop["_at"], snd, 0.9))
            if ki == 0:
                sfx.append((gt, "whoosh", 0.6))
            elif sh["speaker"] != sc["shots"][ki - 1]["speaker"]:
                sfx.append((gt, "tick", 0.5))
            row.append((raw, frames, d))
            gt += d
        plan.append(row)
    total = gt
    if scenes[-1].get("kind") == "outro":
        sfx.append((total - sum(x[2] for x in plan[-1]), "tada", 0.8))
    # ---- frames ----
    files, t0 = [], 0.0
    for si, sc in enumerate(scenes):
        out = work / f"scene_{si:02d}.mp4"
        dur = sum(x[2] for x in plan[si])
        if not (out.exists() and out.stat().st_size > 5000):
            stage = tn_scene.Stage(sc, specs, W, H, seed=si * 7 + 3)
            cmd = [R.FFMPEG, "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                   "-crf", "21", "-pix_fmt", "yuv420p", str(out)]
            log = open(str(out) + ".log", "wb")
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=log)
            try:
                gt_shot = t0
                for ki, sh in enumerate(sc["shots"]):
                    raw, frames, d = plan[si][ki]
                    env = R.envelope(audio[si][ki], fps, frames) if sh["speaker"] != "Narrator" else np.zeros(frames, np.float32)
                    cs, bb, starts = None, None, None
                    if caps_ok:
                        who = specs[sh["speaker"]].get("display") if sh["speaker"] in specs and sh["speaker"] != "Narrator" and cfg.get("name_tags", True) else None
                        try:
                            res = R.caption_states(sh["text"], cfg2, who, tn_cast_color(sh["speaker"], specs), None)
                            if res and res[0]:
                                cs, bb, starts = (res[0], res[1]), res[2], R.word_starts(sh["text"], raw)
                        except Exception as e:
                            print("  caption skipped:", str(e)[:80])
                    shot = dict(sh); shot["speaker"] = sh["speaker"] if sh["speaker"] != "Narrator" else None
                    tn_scene.render_shot(stage, shot, frames, fps, env, gt_shot, cfg2, proc,
                                         cap_states=cs[0] if cs else None, speech=raw, cap_bb=bb, starts=starts)
                    gt_shot += d
                proc.stdin.close(); proc.wait()
            finally:
                log.close()
            if proc.returncode != 0:
                raise RuntimeError("ffmpeg failed: " + Path(str(out) + ".log").read_text(errors="replace")[-500:])
        files.append(out)
        t0 += dur
        print(f"  rendered scene {si + 1}/{len(scenes)} ({dur:.0f}s)")

    def concat(fs, name, ext):
        lst = work / f"{name}.txt"
        lst.write_text("".join(f"file '{Path(f).resolve()}'\n" for f in fs))
        o = work / f"{name}_all{ext}"
        R.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(o)])
        return o

    video, voice = concat(files, "v", ".mp4"), concat(wavs, "a", ".wav")
    sfxw = work / "sfx.wav"
    tn_sfx.write_wav(sfxw, tn_sfx.track(sfx, total))
    tracks = sorted(glob.glob(str(HERE / "assets" / "music" / "*.mp3"))) or sorted(glob.glob(str(HERE.parent / "assets" / "music" / "*.mp3")))
    pick = [t for t in tracks if mood and Path(t).stem == mood] or tracks
    base = ["ffmpeg", "-y", "-i", str(video), "-i", str(voice), "-i", str(sfxw)]
    tail = ["-map", "0:v", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.3f}", str(out_path)]
    mv, fo = cfg.get("music_volume", 0.22), max(total - 3.0, 0)
    norm = "loudnorm=I=-16:TP=-1.5:LRA=11"
    if pick:
        track = ["-stream_loop", "-1", "-i", pick[0]]
        duck = (f"[1:a]asplit=2[v1][v2];[3:a]volume={mv}[m];[m][v1]sidechaincompress=threshold=0.02:ratio=9:attack=20:release=350[duck];"
                f"[v2][2:a][duck]amix=inputs=3:duration=first:dropout_transition=0,volume=3,afade=t=out:st={fo:.2f}:d=3,{norm}[a]")
        simple = f"[3:a]volume={mv}[m];[1:a][2:a][m]amix=inputs=3:duration=first:dropout_transition=0,volume=3,afade=t=out:st={fo:.2f}:d=3[a]"
        try:
            R.run(base + track + ["-filter_complex", duck, "-map", "[a]"] + tail)
        except Exception:
            print("  ducking/loudness filter unavailable; simple mix")
            R.run(base + track + ["-filter_complex", simple, "-map", "[a]"] + tail)
    else:
        R.run(base + ["-filter_complex", "[1:a][2:a]amix=inputs=2:duration=first:dropout_transition=0,volume=2[a]", "-map", "[a]"] + tail)
    return total


TAG_COLORS = [(255, 170, 60), (90, 200, 255), (255, 100, 110), (150, 230, 120), (210, 150, 255), (255, 215, 90)]


def tn_cast_color(speaker, specs):
    names = list(specs)
    return TAG_COLORS[names.index(speaker) % len(TAG_COLORS)] if speaker in names else None


# ------------------------------------------------------------------ shorts + thumbnail
def make_short(video, out_path, cfg, start=0.0, seconds=52):
    """Cut a vertical teaser from the finished video with a 'full story on the channel' banner at the end."""
    W, H = cfg["video"]["width"], cfg["video"]["height"]
    banner = tn_props.callout("पूरी कहानी चैनल पर" if features.check("raqm") else "Full story on the channel")
    png = Path(str(out_path) + ".png")
    banner.save(png)
    fc = (f"[0:v]trim=start={start}:duration={seconds},setpts=PTS-STARTPTS[v0];[1:v]scale=560:-1[b];[v0][b]overlay=(W-w)/2:H*0.055:enable='gte(t,{seconds - 6})',format=yuv420p[v];"
          f"[0:a]atrim=start={start}:duration={seconds},asetpts=PTS-STARTPTS,afade=t=out:st={seconds - 1.2}:d=1.2[a]")
    R.run(["ffmpeg", "-y", "-i", str(video), "-i", str(png), "-filter_complex", fc, "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
           "-c:a", "aac", "-b:a", "160k", "-t", str(seconds), str(out_path)])
    return out_path


def thumbnail(outline, specs, scenes, out_path):
    """1280x720 thumbnail: two expressive characters, a bold Hindi title, a bright background."""
    W, H = 1280, 720
    kind = scenes[min(1, len(scenes) - 1)].get("bg", "street")
    far, near = tn_bg.make_bg(kind, "day", 11, W, H)
    img = far.convert("RGBA"); img.alpha_composite(near)
    img = img.crop(((img.size[0] - W) // 2, img.size[1] - H, (img.size[0] - W) // 2 + W, img.size[1])).convert("RGB")
    names = [n for n in scenes[min(1, len(scenes) - 1)]["stage"] if n in specs][:2] or list(specs)[:2]
    for i, n in enumerate(names):
        x = 330 + i * 640 if len(names) > 1 else 640
        sp = tn_art.draw_character(specs[n], dict(emotion="surprised" if i == 0 else "happy", mouth=2, pose="surprise" if i == 0 else "cheer", bob=0), 1.0, (700, 700), (350, 700 - 20))
        img.paste(sp, (x - 350, H - 700 + 40), sp)
    d = ImageDraw.Draw(img)
    f = tn_props.font(104)
    title = outline["title_hi"] if features.check("raqm") else outline["title"]
    lines = tn_props.wrap(title, f, 1100)[:2]
    y = 28
    for ln in lines:
        w = f.getlength(ln) / tn_props.SS
        big = Image.new("RGBA", (int(w) + 40, 150), (0, 0, 0, 0))
        bd = ImageDraw.Draw(big)
        ff = tn_props.font(104)
        bd.text((20 * tn_props.SS / tn_props.SS, 10), ln, font=ImageFont.truetype(str(tn_props.FONT), 104, layout_engine=ImageFont.Layout.RAQM) if features.check("raqm") else ff,
                fill=(255, 226, 60), stroke_width=9, stroke_fill=(40, 12, 50))
        img.paste(big, (int((W - big.size[0]) / 2), y), big)
        y += 130
    img.save(out_path, quality=92)
