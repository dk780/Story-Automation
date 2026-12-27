"""What to make today: a different kind of story every day (mythology, Panchatantra, amazing facts, news explained, money and
business stories, history), picked from curated lists, with news taken from free Google News RSS feeds."""
import datetime, re, xml.etree.ElementTree as ET
from pathlib import Path
import requests, yaml

HERE = Path(__file__).resolve().parent
WEEK = {0: "mythology", 1: "panchatantra", 2: "facts", 3: "news", 4: "business", 5: "mythology", 6: "history"}   # Mon..Sun
LABEL = {"mythology": "पौराणिक कथा", "panchatantra": "पंचतंत्र की कहानी", "facts": "हैरान कर देने वाला सच", "news": "आज की ख़बर आसान भाषा में",
         "business": "पैसे और बिज़नेस की कहानी", "history": "इतिहास की कहानी"}
BLOCK = ["election", "minister", "bjp", "congress", "party", "riot", "murder", "rape", "killed", "dead", "death", "attack", "terror", "war ", "protest",
         "arrest", "court", "scam", "fraud", "verdict", "communal", "caste", "चुनाव", "मंत्री", "भाजपा", "कांग्रेस", "दंगा", "हत्या", "मौत", "हमला", "आतंक", "गिरफ्तार", "धर्म"]
FEEDS = ["TECHNOLOGY", "SCIENCE", "BUSINESS", "SPORTS", "HEALTH"]


def story_type(date=None, forced=None):
    return forced or WEEK[(date or datetime.date.today()).weekday()]


def _news(used):
    for topic in FEEDS:
        try:
            r = requests.get(f"https://news.google.com/rss/headlines/section/topic/{topic}", params={"hl": "hi", "gl": "IN", "ceid": "IN:hi"}, timeout=20)
            root = ET.fromstring(r.content)
        except Exception:
            continue
        for item in root.iter("item"):
            title = (item.findtext("title") or "").strip()
            low = title.lower()
            if not title or any(b in low for b in BLOCK) or title in used:
                continue
            desc = re.sub(r"<[^>]+>", " ", item.findtext("description") or "")
            return {"topic": title, "info": re.sub(r"\s+", " ", desc).strip()[:400], "source": item.findtext("source") or "Google News", "category": topic.lower()}
    return None


def pick(kind, used, today=None):
    """-> dict(type, topic, info, source). Falls back to 'facts' when the news feed is unreachable."""
    data = yaml.safe_load(open(HERE / "topics.yaml", encoding="utf-8"))
    if kind == "news":
        n = _news(used)
        if n:
            return {"type": "news", **n}
        kind = "facts"
    if kind == "mythology":
        mine = yaml.safe_load(open(HERE.parent / "topics.yaml", encoding="utf-8")) if (HERE.parent / "topics.yaml").exists() else {}
        pool = [(g, t) for g, ts in mine.items() for t in ts] if mine else [("krishna", t) for t in data.get("mythology_extra", [])]
    else:
        pool = [(None, t) for t in data.get(kind, [])]
    fresh = [p for p in pool if p[1] not in used] or pool
    d = (today or datetime.date.today()).toordinal()
    god, topic = fresh[d % len(fresh)]
    return {"type": kind, "topic": topic, "info": "", "source": "", "category": god or kind}
