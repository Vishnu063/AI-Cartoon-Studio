"""Choose an installed local writer, or stage an English prompt without a model."""
import json
import re
from urllib.request import urlopen

import production


def local_writer(preferred):
    try:
        with urlopen("http://127.0.0.1:11434/api/tags", timeout=1.5) as response:
            names = [item["name"] for item in json.load(response)["models"]]
    except (OSError, TypeError, KeyError, ValueError):
        return None
    # Avoid accidentally selecting an embedding model or a cloud-backed model.
    for name in [preferred, preferred + ":latest", "qwen2.5:3b", "llama3.2:3b", "gemma3:4b", "llama3.2:1b"]:
        if name in names and not re.search(r"cloud|embed", name, re.I):
            return name
    return None


SETS = [
    ("phone booth", r"phone booth|payphone"),
    ("water tower", r"water tower"),
    ("observatory", r"rooftop|roof|telescope"),
    ("platform", r"station|platform|train"),
    ("crossing", r"bridge"),
    ("lobby", r"building|lobby|skyscraper"),
    ("tower", r"tower|server room"),
    ("home", r"home|house|bedroom|kitchen"),
    ("school", r"classroom|school"),
    ("ridge", r"mountain|cliff|ridge"),
    ("forest", r"forest|woods|jungle"),
    *[(v, v) for v in "park street hospital office elevator stairs mall basement".split()],
]
ACTS = [
    ("look up", r"looks? up|watches? the sky|stargaz\w*"),
    ("sprint", r"sprints?|races?|rushes?|running|chases?"),
    ("run", r"runs?|ran"),
    ("walk", r"walks?|walking|enters?|goes|went"),
    ("jump", r"jumps?|leaps?|jumping"),
    ("wave", r"waves?|waving"),
    ("hug", r"hugs?|embraces?"),
    ("cheer", r"cheers?|celebrates?"),
    ("smile", r"smiles?|smiling"),
    ("listen", r"answers?|picks? up|calls?|hears?|listens?"),
    ("point", r"points?"),
    ("read", r"reads?"),
    ("fight", r"fights?|battles?"),
    ("fly", r"flies|flying|fly"),
    ("climb", r"climbs?|climbing"),
    ("lower head", r"cries|sad|looks? down"),
]
LABEL = re.compile(r"^(kid|child|dad|father|parent|narrator|lead|other):\s*", re.I)


def match(rules, text, default):
    return next((value for value, pattern in rules
                 if re.search(r"\b(?:" + pattern + r")\b", text, re.I)), default)


def stage(topic):
    topic = re.sub(r"^(?:please\s+)?(?:create|make|generate|write)\s+(?:(?:me|a|an|short|animated|2d|cartoon|video|story|animation|film)\s+)+(?:about|of|where|showing)\s+", "", topic, flags=re.I)
    topic = re.sub(r"^((?:a |the )?(?:child|kid|hero|superhero|boy|girl)) who ", r"\1 ", topic, flags=re.I)
    parts = []
    for line in topic.splitlines():
        if LABEL.match(line.strip()):
            parts.append(line.strip())
        else:
            parts.extend(re.split(r"(?<=[.!?])\s+|\s*;\s*|,?\s+(?:and\s+)?then\s+|,\s+(?=(?:the |a |he |she |blue cap |dad |his |her ))|\s+and\s+(?=(?:runs?|walks?|jumps?|calls?|answers?|smiles?|waves?|hugs?|looks?|picks?|sees?|hears?|flies|climbs?)\b)", line, flags=re.I))
    place, sky, child, shots = "street", "clear", "none", []
    for part in parts:
        text = part.strip(" ,")
        if not text:
            continue
        if len(text) > 400:
            raise ValueError("Break the prompt into shorter sentences of up to 400 characters.")
        label = LABEL.match(text)
        role = label[1].lower() if label else "narrator"
        words = text[label.end():].strip() if label else text
        if not words:
            raise ValueError("Add words after each speaker label.")
        if role in ("child", "kid") or (not label and re.search(r"\b(?:boy|girl|kid|child)\b", words, re.I)):
            child = "lead"
        if role == "lead":
            child = "none"
        speaker = "other" if role in ("dad", "father", "parent", "other") else "narrator" if role == "narrator" else "lead"
        if speaker == "narrator":
            place = match(SETS, words, place)
            sky = match([("rain", r"rain\w*"), ("snow", r"snow\w*"), ("sunset", "sunset"), ("midnight", "night|midnight")], words, sky)
        action = match(ACTS, words, "stand") if speaker == "narrator" else "talk"
        mood = match([("relieved", "safe|relieved"), ("happy", r"happy|smile\w*|hug\w*|laugh\w*"),
                      ("worried", "worried|lost|missing|scared"), ("sad", "sad|cries"),
                      ("surprised", r"suddenly|appears|surprised")], words, "curious")
        if not label and shots and re.match(r"^(?:runs|walks|jumps|calls|answers|smiles|waves|hugs|looks|picks|sees|hears|flies|climbs)\b", words, re.I):
            words = ("The child " if child == "lead" else "The hero ") + words[0].lower() + words[1:]
        if words[-1] not in ".!?…":
            words += "."
        shot = dict(keepSet=True, text=words[0].upper() + words[1:], place=place, sky=sky, child=child,
                    action=action, mood=mood, speaker=speaker,
                    castVoice="Narrator" if speaker == "narrator" else "Parent" if speaker == "other" else "Bright" if child == "lead" else "Young",
                    shotCamera="track" if action in ("walk","run","sprint") else "speaker" if speaker == "other" else "auto")
        parent = re.match(r"^(?:(?:a|the|his|her|their|my) )?(?:dad|father|parent)\b", words, re.I)
        if parent and speaker == "narrator" and action != "hug":
            shot.update(other="Orange hat", reaction=mood, reply=action,
                        action="stand", mood="curious", shotCamera="two shot")
        if action == "hug" or speaker == "other":
            shot.update(other="Orange hat", reaction=mood)
        if speaker == "lead" and shots and shots[-1].get("other") and not shots[-1].get("call"):
            shot.update(other=shots[-1]["other"], reply="stand")
        if not label:
            for character in ("Blue cap", "Orange hat", "Goggles", "Mint hair", "Pink cap"):
                if words.lower().startswith(character.lower() + " "):
                    shot["person"] = character
                    break
        if shots and "person" not in shot and "person" in shots[-1]:
            shot["person"] = shots[-1]["person"]
        shots.append(shot)
    # Stage the silent partner before their reaction so they do not pop in mid-conversation.
    for prev, current in zip(shots, shots[1:]):
        if (current.get("other") and not prev.get("other") and
                prev["place"] == current["place"] and
                prev["action"] in ("wave", "talk", "smile", "point")):
            prev.update(other=current["other"], reply="stand", reaction="curious",
                        shotCamera="two shot")
    for prev, current in zip(shots, shots[1:]):
        if (current.get("other") and prev["place"] == current["place"]
                and prev["action"] in ("run", "walk", "sprint")):
            prev.update(other=current["other"], reply="stand", reaction="curious",
                        shotCamera="wide")
    return shots


def plan(data):
    topic = data["topic"].strip()
    if not topic or len(topic) > 12000:
        raise ValueError("Enter a prompt of 1 to 12,000 characters.")
    scripted = any(LABEL.match(line.strip()) for line in topic.splitlines())
    model = None if scripted or len(topic) > 500 else local_writer(data.get("model", "qwen2.5:3b"))
    mode = "Script" if scripted else "Offline staging"
    if model:
        try:
            return dict(source=model, shots=production.write_story(dict(
                data, topic=topic, model=model, cinematic=True, long=False)))
        except (ValueError, OSError):
            mode = "Local AI unavailable · offline staging"
    if data.get("voice") == "hi" and not scripted:
        raise ValueError("For Hindi, provide labelled Hindi dialogue or enable a local Ollama writer.")
    shots = stage(topic)
    if not 1 <= len(shots) <= 120:
        raise ValueError("Use 1 to 120 shots.")
    return dict(source=mode, shots=shots)
