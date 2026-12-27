"""python toon/run.py [--dry-run] [--force] [--type facts|news|panchatantra|mythology|business|history] [--topic "..."]
One cartoon episode per run: a different kind of story every day. Resumable: progress is kept in work/toon/current."""
import argparse, datetime, json, shutil, sys, uuid
from pathlib import Path
import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.append(str(HERE.parent))
import tn_topics, tn_script, tn_build, tn_cast

STATE, WORK = HERE / "state.json", Path("work/toon/current")
STYLES = ["mystery-first: open with a surprising question and reveal the answer step by step",
          "warm grandmother storytelling (nani ki kahani): cosy, affectionate, gentle humour",
          "fast, funny and full of surprises, like a comedy cartoon",
          "dramatic and emotional with a big twist near the end",
          "playful and curious: Gappu keeps asking 'kyun?' and the answers surprise everyone"]
DISCLAIMER = {"news": "\n\nNews explained in simple words from public headlines. Source: {source}. Please check the original report for full details.",
              "business": "\n\nThis story is based on publicly reported information; numbers are rounded and for learning only.",
              "facts": "\n\nMade for learning and fun. Cartoon characters and voices are AI-generated.",
              "history": "\n\nBased on commonly documented history, told in a cartoon style for learning.",
              "mythology": "\n\nA devotional retelling in cartoon style from the traditional stories. Cartoon characters and voices are AI-generated.",
              "panchatantra": "\n\nA classic Panchatantra fable retold as a cartoon. Characters and voices are AI-generated."}


def load_state():
    s = json.loads(STATE.read_text()) if STATE.exists() else {}
    s.setdefault("used", []); s.setdefault("done_ids", [])
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--force", action="store_true")
    ap.add_argument("--type"); ap.add_argument("--topic")
    a = ap.parse_args()
    cfg = yaml.safe_load(open(HERE / "config.yaml", encoding="utf-8"))
    state, today = load_state(), datetime.date.today().isoformat()
    if not (a.dry_run or a.force) and state.get("last_success") == today:
        print("An episode was already uploaded today. Nothing to do."); return
    meta_p = WORK / "meta.json"
    if WORK.exists():
        stale = True
        if meta_p.exists() and not (a.type or a.topic):
            m = json.loads(meta_p.read_text())
            stale = m["id"] in state["done_ids"] or (datetime.date.today() - datetime.date.fromisoformat(m["date"])).days > 2
        if stale:
            shutil.rmtree(WORK)
    WORK.mkdir(parents=True, exist_ok=True)
    if meta_p.exists():
        meta = json.loads(meta_p.read_text()); pick = meta["pick"]
        print(f"RESUMING: {pick['type']} | {pick['topic']}")
    else:
        kind = tn_topics.story_type(forced=a.type)
        pick = tn_topics.pick(kind, set(state["used"]))
        if a.topic:
            pick["topic"] = a.topic
        meta = {"id": uuid.uuid4().hex, "date": today, "pick": pick}
        meta_p.write_text(json.dumps(meta, ensure_ascii=False))
        print(f"NEW EPISODE: {pick['type']} | {pick['topic']}")
    label = tn_topics.LABEL[pick["type"]]

    print("1/5 Story bible")
    op = WORK / "outline.json"
    if op.exists():
        outline = json.loads(op.read_text(encoding="utf-8"))
    else:
        outline = tn_script.make_outline(cfg, pick, STYLES[len(state["done_ids"]) % len(STYLES)], label)
        op.write_text(json.dumps(outline, ensure_ascii=False, indent=2), encoding="utf-8")
    specs = {n: dict(s) for n, s in tn_cast.HOSTS.items()}
    for c in outline["cast"]:
        specs[c["name"]] = tn_cast.build_spec(c)

    print("2/5 Script")
    sp = WORK / "scenes.json"
    if sp.exists():
        story = json.loads(sp.read_text(encoding="utf-8"))
    else:
        story = tn_script.write_scenes(cfg, outline, list(tn_cast.HOSTS), WORK, pick)
        sp.write_text(json.dumps(story, ensure_ascii=False, indent=2), encoding="utf-8")
    intro, outro = tn_build.host_scenes(outline, cfg, label)
    scenes = [intro] + story + [outro]
    print(f"  {sum(len(s['shots']) for s in scenes)} lines in {len(scenes)} scenes")

    print("3/5 Voices"); audio = tn_build.narrate(scenes, specs, cfg, WORK)
    print("4/5 Animation")
    video, short, thumb = WORK / "video.mp4", WORK / "short.mp4", WORK / "thumb.jpg"
    secs = tn_build.build_video(scenes, audio, specs, outline, cfg, WORK, video, cfg["music_by_type"].get(pick["type"]))
    print(f"  video length: {secs / 60:.1f} min")
    tn_build.thumbnail(outline, specs, scenes, thumb)
    if cfg.get("make_short", True):
        tn_build.make_short(video, short, cfg, 0, min(cfg.get("short_seconds", 52), int(secs) - 2))

    desc = str(outline.get("description", "")).strip() + DISCLAIMER[pick["type"]].format(source=pick.get("source", ""))
    if a.dry_run:
        print("Dry run: video at", video, "\nTITLE:", outline["title"], "\n\n" + desc); return
    from upload_youtube import upload
    print("5/5 Upload")
    url = upload(video, thumb, outline["title"], desc, outline["tags"], cfg["privacy"], category="24")
    print("Uploaded:", url)
    if short.exists():
        try:
            print("Short uploaded:", upload(short, None, (outline["title"][:88] + " #Shorts"), f"Poori kahani: {url}\n\n" + desc, outline["tags"] + ["shorts"], cfg["privacy"], category="24"))
        except Exception as e:
            print("  Short not uploaded:", str(e)[:200])
    state["used"].append(pick["topic"]); state["done_ids"].append(meta["id"]); state["last_success"] = today
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2))
    shutil.rmtree(WORK, ignore_errors=True)


if __name__ == "__main__":
    main()
