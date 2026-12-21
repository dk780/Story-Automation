"""Real animated footage for the key shots (hook, scene openings, climax) from Pollinations' free-tier video model.
A small budget per episode keeps it inside the free credits; any failure just falls back to the animated still picture."""
import os, time, urllib.parse
from pathlib import Path
import requests


class Disable(Exception):
    """Video generation cannot work in this run (no key, no credits, endpoint gone)."""


def pick_shots(scenes, budget):
    """Choose which shots get real video: the hook, the climax and the opening shot of scenes, spread out, narrator cut-aways first."""
    n = len(scenes)
    cands = []
    for si, sc in enumerate(scenes):
        for ki, sh in enumerate(sc["shots"]):
            if not sh.get("image_prompt"):
                continue
            score = 100 if (si, ki) == (0, 0) else 0
            if 0.55 <= si / max(n - 1, 1) <= 0.92:
                score += 55                      # climax and resolution
            if ki == 0:
                score += 35                      # scene openings
            if sh.get("speaker") == "Narrator":
                score += 12                      # cut-aways suit generated footage better than faces
            cands.append((score - ki, si, ki))
    chosen = []
    for _, si, ki in sorted(cands, reverse=True):
        if len(chosen) >= budget:
            break
        if all(not (si == s2 and abs(ki - k2) < 3) for s2, k2 in chosen):
            chosen.append((si, ki))
    return sorted(chosen)


def _fetch(prompt, cfg):
    key = os.environ.get("POLLINATIONS_API_KEY", "").strip()
    if not key:
        raise Disable("POLLINATIONS_API_KEY not set")
    url = "https://gen.pollinations.ai/video/" + urllib.parse.quote(prompt[:800])
    r = requests.get(url, params={"model": cfg.get("video_model", "ltx-2"), "duration": cfg.get("video_clip_seconds", 5)},
                     headers={"Authorization": f"Bearer {key}"}, timeout=420)
    if r.status_code in (401, 402, 403, 404, 410) or (r.status_code == 429 and "allocation" in r.text.lower()):
        raise Disable(f"HTTP {r.status_code}: {r.text[:120]}")
    r.raise_for_status()
    if "video" not in r.headers.get("content-type", "") and r.content[4:8] != b"ftyp":
        raise ValueError("response was not a video")
    return r.content


def make_clips(scenes, outline, cfg, workdir, deadline_s=1500):
    budget = int(cfg.get("ai_video_clips", 0))
    if budget <= 0:
        return {}
    chosen = pick_shots(scenes, budget)
    chars = outline.get("characters") or {}
    style = cfg.get("video_style", "cinematic 3D animated movie, smooth natural motion, gentle camera movement, rich colors, divine golden light, no text")
    out, t0, dead = {}, time.time(), False
    for si, ki in chosen:
        path = Path(workdir) / f"clip_{si:02d}_{ki:02d}.mp4"
        if path.exists() and path.stat().st_size > 20_000:
            out[(si, ki)] = str(path); continue
        if dead or time.time() - t0 > deadline_s:
            continue
        sh = scenes[si]["shots"][ki]
        base = sh["image_prompt"].strip()
        present = [n for n in chars if n.lower() in base.lower()]
        if sh.get("speaker") in chars and sh["speaker"] not in present:
            present.insert(0, sh["speaker"])
        looks = [chars[n] for n in present[:2] if chars[n][:30].lower() not in base.lower()]
        prompt = " ".join(f"{l}." for l in looks) + " " + base + ". " + style
        for attempt in range(2):
            try:
                path.write_bytes(_fetch(prompt.strip(), cfg))
                out[(si, ki)] = str(path)
                print(f"  AI video clip {len(out)}/{len(chosen)} ready (scene {si + 1}, shot {ki + 1})")
                break
            except Disable as e:
                print(f"  AI video switched off for this run: {e}")
                dead = True
                break
            except Exception as e:
                print(f"  video retry {attempt + 1}: {str(e)[:100]}")
                time.sleep(10)
        time.sleep(2)
    print(f"  AI video clips: {len(out)} of {len(chosen)} planned")
    return out
