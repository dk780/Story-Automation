"""Writes an episode with Gemini: a story bible first (title, cast, scenes), then the scenes in batches of dialogue shots."""
import json, re
from pathlib import Path
from PIL import features
import tn_cast, tn_art
from tn_llm import ask

BGS = ["street", "ghat", "temple", "village", "forest", "room", "market", "palace", "classroom", "sky"]
TIMES = ["morning", "day", "evening", "night"]
EMOS = list(tn_art.EMOTIONS)
GEST = ["idle", "talk", "point", "think", "wave", "cheer", "surprise", "hands_hips", "shrug", "hold", "present"]
CAMS = ["wide", "medium", "close", "push_in", "pull_out", "pan_left", "pan_right"]
PROPS = ["board", "callout", "tag", "bubble", "calendar", "counter", "emoji"]
DEV = re.compile("[\u0900-\u097F]")
GUIDE = {
    "mythology": "A reverent, emotional, wonder-filled retelling from the Puranas and epics. Characters speak; the Narrator links scenes. Gods are shown with respect (never mocked). End with the lesson.",
    "panchatantra": "A funny, clever animal fable from the Panchatantra. All main characters are talking animals (kind: animal). Cunning, twists and a punchy moral ('सीख') at the end.",
    "facts": "Dadi (wise) and Gappu (curious) explain one surprising fact step by step with simple everyday examples. Gappu asks the questions viewers would ask. Show numbers and key words on props. Be scientifically correct.",
    "news": "Dadi and Gappu explain today's news in simple Hindi, like a friendly explainer: what happened, why it matters, one thing to learn. Use ONLY the supplied headline/info plus widely known background. Never invent quotes, numbers or details; say 'रिपोर्ट्स के अनुसार'. Stay neutral and positive; no politics.",
    "business": "A mini business case study told as a story (like a smart cartoon explainer): a problem, an idea, the maths with numbers on props, the result and 2-3 lessons. Use only widely reported facts, round numbers ('लगभग'). Characters: Gappu, Dadi and a few side characters (shopkeeper, customer).",
    "history": "A gripping story of a real moment or person from Indian history/science, told with drama and respect. Only well-documented facts. Characters speak; the Narrator sets the scene.",
}


def props_script():
    return "Hindi (Devanagari)" if features.check("raqm") else "Roman letters (Hinglish)"


def _col(c):
    return str(c or "").lower().strip()


def make_outline(cfg, pick, style, label):
    n = cfg["scenes"]
    animals = ", ".join(tn_art.ANIMALS)
    info = f"\nNews headline: {pick['topic']}\nSnippet: {pick['info']}\nSource: {pick['source']}" if pick["type"] == "news" else ""
    prompt = f"""You are the head writer of a hit Hindi animated YouTube series for Indian families: warm like a grandmother's tale, fast and funny like a cartoon, smart like a good explainer.
Write ONE episode of about {cfg['target_minutes']} minutes for the slot "{label}" ({pick['type']}).
Topic: {pick['topic']}{info}
Brief: {GUIDE[pick['type']]}
Telling style for THIS episode: {style}
Recurring hosts (always available, do NOT list them in cast): Gappu (curious 10-year-old boy) and Dadi (warm, wise grandmother). They open and close every episode.

Return JSON with exactly these keys:
- title_hi: curiosity-driven Hindi title (Devanagari), under 60 characters
- title: the same title in Roman letters (Hinglish), under 70 characters, no Devanagari
- description: 120-180 words in Roman letters (Hinglish) with a short summary and 5 hashtags at the end, no Devanagari
- tags: 12 short tags in Roman letters
- hook: ONE opening line in Hindi, under 16 words, that grabs attention in 3 seconds (a surprising fact, a question or a promise)
- theme: the lesson in one Hindi sentence
- comment_question: one Hindi question that makes viewers write a comment, under 16 words
- cast: up to 5 story characters (not Gappu/Dadi): each {{"name": unique English name, "display": Hindi name, "kind": "human"|"child"|"animal"|"god", "species": one of [{animals}] only if kind is animal, "skin": fair|light|medium|brown|dark|blue, "hair": tuft|bald|bun|long|pandit|turban|cap|grey|short, "hair_color": black|brown|grey|white|gold, "outfit": shirt_pants|kurta_dhoti|saree|kurta_pajama|robe|vest, "top": colour, "bottom": colour, "accent": colour, "acc": list from [glasses, mustache, beard, tilak, bindi, crown, feather, necklace], "voice": boy|girl|man|woman|elder|villain|god|goddess|animal|animal_big}}
- scenes: exactly {n} objects, each {{"purpose": what this scene does, "beat": 1-2 sentences of what happens (English), "bg": one of {BGS}, "time": one of {TIMES}, "stage": 1-3 character names present (cast names, Gappu, Dadi), "hook": a one-line open question or surprise that makes viewers stay}}

Shape: scene 1 is the hook; build tension; a surprise or twist around 70%; a satisfying end with the lesson. Every scene must change something (new info, decision, surprise). Vary locations and times of day."""
    for _ in range(3):
        data = ask(prompt, cfg)
        if isinstance(data.get("scenes"), list) and len(data["scenes"]) >= 6 and data.get("title") and data.get("title_hi"):
            cast = [c for c in (data.get("cast") or []) if isinstance(c, dict) and c.get("name")][:5]
            data["cast"] = cast
            if DEV.search(str(data["title"]) + str(data.get("description", ""))):
                fix = ask(f"Rewrite in Roman letters (Hinglish), no Devanagari, keep meaning and hashtags. Return JSON {{\"title\": \"\", \"description\": \"\", \"tags\": []}}.\nTitle: {data['title']}\nDescription: {data.get('description')}\nTags: {data.get('tags')}", cfg)
                for k in ("title", "description", "tags"):
                    if fix.get(k):
                        data[k] = fix[k]
            return data
        print("  outline looked incomplete, asking again")
    raise RuntimeError("Could not get a valid outline")


def _prop(p):
    if not isinstance(p, dict) or p.get("type") not in PROPS:
        return None
    t = p["type"]
    out = {"type": t, "cue": str(p.get("cue") or "")[:30], "pos": p.get("pos") if p.get("pos") in ("top", "center", "left", "right", "bottom") else None}
    if t in ("board", "callout", "tag", "bubble"):
        out["text"] = str(p.get("text") or p.get("emoji") or "").strip()[:34]
        if not out["text"]:
            return None
        if t == "board":
            out["sub"] = str(p.get("sub") or "")[:26]
    elif t == "calendar":
        out["value"] = str(p.get("value") or p.get("text") or "1")[:3]
    elif t == "counter":
        try:
            out.update({"from": int(float(p.get("from", 0))), "to": int(float(p.get("to", 0)))})
        except Exception:
            return None
        out["prefix"], out["suffix"] = str(p.get("prefix") or "")[:3], str(p.get("suffix") or "")[:8]
    elif t == "emoji":
        out["emoji"] = str(p.get("emoji") or p.get("text") or "⭐")[:8]
    return out


def normalize_shot(x, names):
    if not isinstance(x, dict) or len(str(x.get("text", "")).strip()) < 4:
        return None
    sp = str(x.get("speaker", "Narrator")).strip()
    low = {n.lower(): n for n in names}
    sp = low.get(sp.lower(), "Narrator")
    reactions = {low[k.lower()]: v for k, v in (x.get("reactions") or {}).items() if isinstance(k, str) and k.lower() in low and v in EMOS} if isinstance(x.get("reactions"), dict) else {}
    return {"speaker": sp, "text": re.sub(r"\s+", " ", str(x["text"])).strip()[:220], "emotion": x.get("emotion") if x.get("emotion") in EMOS else "neutral",
            "gesture": x.get("gesture") if x.get("gesture") in GEST else "talk", "camera": x.get("camera") if x.get("camera") in CAMS else "medium",
            "reactions": reactions, "props": [p for p in (_prop(q) for q in (x.get("props") or [])[:2]) if p]}


def write_scenes(cfg, outline, hosts_names, workdir, pick):
    part = Path(workdir) / "scenes_partial.json"
    names = list(hosts_names) + [c["name"] for c in outline["cast"]]
    scenes, n = outline["scenes"], len(outline["scenes"])
    S = cfg["shots_per_scene"]
    wps = max(7, round(cfg["shot_seconds"] * cfg["words_per_minute"] / 60))
    batch = cfg["scenes_per_call"]
    saved = json.loads(part.read_text(encoding="utf-8")) if part.exists() else {"out": [], "recap": "", "last": ""}
    out, recap, last = saved["out"], saved["recap"], saved.get("last", "")
    if out:
        print(f"  resuming: {len(out)}/{n} scenes already written")
    bible = json.dumps({"theme": outline.get("theme"), "characters": names, "hook_line": outline.get("hook")}, ensure_ascii=False)
    for start in range(len(out), n, batch):
        chunk = scenes[start:start + batch]
        beats = "\n".join(f"Scene {start + i + 1}: bg={s.get('bg')} stage={s.get('stage')} | purpose: {s.get('purpose', '')} | what happens: {s.get('beat', '')} | end hook: {s.get('hook', '')}" for i, s in enumerate(chunk))
        prompt = f"""Write scenes {start + 1} to {start + len(chunk)} of {n} of a Hindi animated cartoon episode ("{outline['title_hi']}", type: {pick['type']}).
Story bible: {bible}
Brief: {GUIDE[pick['type']]}
Story so far: {recap or '(nothing yet)'}
Last lines spoken: {last or '(none)'}
Scenes:
{beats}

Each scene = a list of exactly {S} SHOTS. One shot = ONE spoken line of about {wps} words (3-4 seconds), by ONE speaker, with its picture instructions.
- speaker: "Narrator" or an exact name from the story bible characters. Mix: roughly 60% character dialogue (real, lively, emotional talk; natural everyday Hindi; characters react to each other, tease, argue, laugh) and 40% Narrator. The Narrator never repeats what the dialogue just said.
- text: the spoken Hindi line (Devanagari). Short, punchy sentences. Numbers as digits. No stage directions.
- emotion: {EMOS}; gesture: {GEST}; camera: {CAMS} (close for big feelings, wide to show the place, push_in for tension, pan for movement).
- reactions: optional {{name: emotion}} for the listeners.
- props: 0-2 on-screen items that appear while the line is spoken, each {{"type": one of {PROPS}, "text", "sub" (board only), "value" (calendar), "from"/"to"/"prefix"/"suffix" (counter), "emoji", "cue": a word from the line, "pos": top|center|left|right}}.
  Use props to SHOW key numbers, names and ideas (a chalk board for a quantity, a callout for a big phrase, a price tag, a calendar for the day number, a counter for money, a thought bubble with an emoji for what someone imagines). On-screen text must be short and written in {props_script()}.
- Retention rules: scene 1, shot 1 must hit the hook immediately. End every scene on its end hook (except the last). No filler and no repeated ideas.
{'- The very first shot is the hook line: ' + str(outline.get('hook')) if start == 0 else ''}{'- The last scene ends with the lesson and a warm closing line (the show then adds its own like/subscribe/comment ending, so do not ask for subscriptions).' if start + batch >= n else ''}
Return JSON: {{"scenes": [{{"shots": [{{"speaker": "...", "text": "...", "emotion": "...", "gesture": "...", "camera": "...", "reactions": {{}}, "props": []}}]}}], "summary": "2-3 sentence recap of these scenes"}}
The scenes list must contain exactly {len(chunk)} items."""
        for _ in range(3):
            data = ask(prompt, cfg)
            sc = data.get("scenes")
            ok = isinstance(sc, list) and len(sc) == len(chunk)
            built = []
            if ok:
                for s, b in zip(sc, chunk):
                    shots = [normalize_shot(x, names) for x in (s.get("shots") or [])]
                    shots = [x for x in shots if x]
                    if len(shots) < 4:
                        ok = False; break
                    stage = [nm for nm in (b.get("stage") or []) if nm in names] or ["Gappu", "Dadi"]
                    for sh in shots:   # whoever speaks must be on stage
                        if sh["speaker"] != "Narrator" and sh["speaker"] not in stage:
                            stage = (stage + [sh["speaker"]])[:4]
                    built.append({"bg": b.get("bg") if b.get("bg") in BGS else "street", "time": b.get("time") if b.get("time") in TIMES else "day", "stage": stage, "shots": shots})
            if ok:
                break
            print("  batch came back malformed, asking again")
        else:
            raise RuntimeError("Gemini returned malformed scenes 3 times")
        out += built
        recap = (recap + " " + str(data.get("summary", "")))[-1500:]
        last = " / ".join(x["text"] for x in out[-1]["shots"][-2:])
        part.write_text(json.dumps({"out": out, "recap": recap, "last": last}, ensure_ascii=False), encoding="utf-8")
        print(f"  scenes {start + 1}-{start + len(chunk)} of {n} written")
    return out
