"""Characters: the two recurring hosts (Gappu and Dadi), recognisable gods and heroes, animals, and a loader that turns
the script's simple words (colours, outfits) into drawing specs."""
import re

COLORS = {"red": (214, 56, 56), "yellow": (246, 196, 44), "blue": (52, 100, 190), "green": (58, 160, 100), "orange": (244, 138, 40),
          "pink": (236, 110, 160), "purple": (140, 70, 170), "white": (250, 250, 246), "black": (50, 44, 56), "brown": (140, 92, 60),
          "grey": (140, 144, 156), "saffron": (250, 150, 30), "maroon": (140, 40, 60), "cyan": (60, 180, 200), "gold": (240, 190, 50),
          "cream": (250, 236, 200), "navy": (36, 52, 110)}
HOSTS = {
    "Gappu": dict(skin="light", hair="tuft", hair_color="black", outfit="shirt_pants", top=COLORS["yellow"], bottom=COLORS["blue"], accent=COLORS["red"],
                  emblem="dot", head=1.04, height=0.95, voice="boy", display="गप्पू"),
    "Dadi": dict(skin="medium", hair="bun", hair_color="grey", outfit="saree", top=COLORS["purple"], bottom=COLORS["maroon"], accent=COLORS["gold"],
                 acc=["bindi", "glasses"], voice="grandma", display="दादी"),
}
# god / hero presets: matched by name; they override skin, outfit and accessories so the gods always look right and respectful
PRESETS = [
    (["krishna", "कृष्ण", "kanha", "कान्हा", "gopal"], dict(skin="blue", hair="tuft", outfit="kurta_dhoti", top=COLORS["yellow"], bottom=(250, 232, 120), accent=COLORS["red"], acc=["crown", "feather"], voice="god")),
    (["radha", "राधा"], dict(skin="light", hair="long", outfit="saree", top=COLORS["pink"], bottom=COLORS["blue"], accent=COLORS["gold"], acc=["bindi"], voice="woman")),
    (["shiva", "शिव", "mahadev", "महादेव"], dict(skin="light", hair="long", hair_color="black", outfit="robe", top=COLORS["grey"], accent=COLORS["orange"], acc=["tilak", "necklace"], voice="god")),
    (["parvati", "पार्वती"], dict(skin="light", hair="long", outfit="saree", top=COLORS["red"], bottom=COLORS["maroon"], accent=COLORS["gold"], acc=["bindi", "crown"], voice="goddess")),
    (["ganesh", "गणेश"], dict(animal="elephant", outfit="robe", top=COLORS["orange"], accent=COLORS["gold"], acc=["crown"], voice="god")),
    (["hanuman", "हनुमान"], dict(animal="monkey", outfit="vest", top=COLORS["saffron"], bottom=COLORS["red"], accent=COLORS["gold"], acc=["crown"], voice="god")),
    (["vishnu", "विष्णु", "narayan", "नारायण"], dict(skin="blue", hair="tuft", outfit="robe", top=COLORS["yellow"], accent=COLORS["gold"], acc=["crown", "necklace"], voice="god")),
    (["lakshmi", "लक्ष्मी"], dict(skin="light", hair="bun", outfit="saree", top=COLORS["red"], bottom=COLORS["gold"], accent=COLORS["gold"], acc=["crown", "bindi"], voice="goddess")),
    (["durga", "दुर्गा"], dict(skin="light", hair="long", outfit="saree", top=COLORS["red"], bottom=COLORS["red"], accent=COLORS["gold"], acc=["crown", "bindi"], voice="goddess")),
    (["rama", "ram ", "राम"], dict(skin="blue", hair="tuft", outfit="kurta_dhoti", top=COLORS["saffron"], bottom=(250, 232, 120), accent=COLORS["gold"], acc=["crown"], voice="god")),
    (["sita", "सीता"], dict(skin="light", hair="long", outfit="saree", top=COLORS["green"], bottom=COLORS["yellow"], accent=COLORS["gold"], acc=["bindi"], voice="woman")),
    (["indra", "इंद्र"], dict(skin="light", hair="tuft", outfit="robe", top=COLORS["navy"], accent=COLORS["gold"], acc=["crown"], voice="god")),
    (["narada", "नारद"], dict(skin="light", hair="grey", outfit="kurta_dhoti", top=COLORS["white"], accent=COLORS["orange"], acc=["tilak", "necklace"], voice="elder")),
    (["brahma", "ब्रह्मा"], dict(skin="light", hair="grey", hair_color="white", outfit="robe", top=COLORS["white"], accent=COLORS["gold"], acc=["beard", "tilak"], voice="elder")),
    (["yashoda", "यशोदा"], dict(skin="medium", hair="bun", outfit="saree", top=COLORS["orange"], bottom=COLORS["green"], accent=COLORS["gold"], acc=["bindi"], voice="woman")),
    (["ravan", "रावण"], dict(skin="dark", hair="turban", outfit="robe", top=COLORS["black"], accent=COLORS["gold"], acc=["crown", "mustache"], voice="villain", height=1.1)),
    (["kans", "kamsa", "कंस"], dict(skin="brown", hair="turban", outfit="robe", top=COLORS["maroon"], accent=COLORS["gold"], acc=["crown", "mustache"], voice="villain")),
]
VOICE_FALLBACK = {"boy": "boy", "girl": "girl", "man": "man", "woman": "woman", "elder": "elder", "grandma": "grandma", "villain": "villain", "god": "god",
                  "goddess": "goddess", "animal": "animal", "animal_big": "animal_big", "narrator": "narrator"}


def _col(v, default):
    if isinstance(v, (list, tuple)) and len(v) == 3:
        return tuple(int(x) for x in v)
    return COLORS.get(str(v or "").lower().strip(), default)


def build_spec(entry):
    """entry: dict from the script (name, kind, species, skin, hair, outfit, top, bottom, acc, voice ...) -> drawing spec"""
    name = str(entry.get("name", ""))
    low = f" {name.lower()} {str(entry.get('display', '')).lower()} "
    if name in HOSTS:
        return dict(HOSTS[name])
    spec = dict(skin=entry.get("skin") if entry.get("skin") in ("fair", "light", "medium", "brown", "dark", "blue", "green") else "light",
                hair=entry.get("hair") if entry.get("hair") in ("tuft", "bald", "bun", "long", "pandit", "turban", "cap", "grey", "short") else "short",
                hair_color=entry.get("hair_color") if entry.get("hair_color") in ("black", "brown", "grey", "white", "gold") else "black",
                outfit=entry.get("outfit") if entry.get("outfit") in ("shirt_pants", "kurta_dhoti", "saree", "kurta_pajama", "robe", "vest") else "shirt_pants",
                top=_col(entry.get("top"), COLORS["green"]), bottom=_col(entry.get("bottom"), COLORS["blue"]), accent=_col(entry.get("accent"), COLORS["gold"]),
                acc=[a for a in (entry.get("acc") or []) if a in ("glasses", "mustache", "beard", "tilak", "bindi", "crown", "feather", "necklace")],
                voice=entry.get("voice") or "man", display=entry.get("display") or name,
                head=1.04 if str(entry.get("kind")) == "child" else 1.0, height=0.86 if str(entry.get("kind")) == "child" else 1.0)
    if entry.get("kind") == "animal" and entry.get("species") in __import__("tn_art").ANIMALS:
        spec["animal"] = entry["species"]
        spec["voice"] = entry.get("voice") or "animal"
    for keys, preset in PRESETS:
        if any(re.search(rf"(?<![a-z]){re.escape(k.strip())}(?![a-z])", low) if k.isascii() else k in low for k in keys):
            spec.update({k: v for k, v in preset.items()})
            break
    return spec
