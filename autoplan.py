"""Convert pasted scripts to timed visual instructions, entirely offline."""
import re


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
    parts = []
    pending = ""
    for line in topic.splitlines():
        line = line.strip().replace("**", "")
        if not line:
            continue
        heading = re.match(r"^#{0,4}\s*scene(?:\s+\d+)?\s*[:–—-]\s*(.+)", line, re.I)
        if heading:
            pending = heading[1]
            continue
        cue = re.match(r"^\[([^]]+)\]\s*", line)
        if cue:
            pending = (pending + " " + cue[1]).strip()
            line = line[cue.end():]
            if not line:
                continue
        lines = [line] if LABEL.match(line) else re.split(r"(?<=[.!?])\s+", line)
        for part in lines:
            parts.append((pending, part))
            pending = ""
    if pending:
        raise ValueError("Add a spoken line after the last scene direction.")
    place, sky, child, shots = "street", "clear", "none", []
    for cue, part in parts:
        text = part.strip()
        if not text:
            continue
        if len(text) > 400:
            raise ValueError("Break the prompt into shorter sentences of up to 400 characters.")
        label = LABEL.match(text)
        role = label[1].lower() if label else "narrator"
        words = text[label.end():].strip() if label else text
        if not words:
            raise ValueError("Add words after each speaker label.")
        speech = words
        words = cue or speech
        if role in ("child", "kid") or (role == "narrator" and re.search(r"\b(?:boy|girl|kid|child)\b", words, re.I)):
            child = "lead"
        if role == "lead":
            child = "none"
        speaker = "other" if role in ("dad", "father", "parent", "other") else "narrator" if role == "narrator" else "lead"
        if speaker == "narrator" or cue:
            place = match(SETS, words, place)
            sky = match([("rain", r"rain\w*"), ("snow", r"snow\w*"), ("sunset", "sunset"), ("midnight", "night|midnight")], words, sky)
        action = match(ACTS, words, "stand") if speaker == "narrator" or cue else "talk"
        mood = match([("relieved", "safe|relieved"), ("happy", r"happy|smile\w*|hug\w*|laugh\w*"),
                      ("worried", "worried|lost|missing|scared"), ("sad", "sad|cries"),
                      ("surprised", r"suddenly|appears|surprised")], words, "curious")
        shot = dict(keepSet=True, direction=cue, text=speech, place=place, sky=sky, child=child,
                    action=action, mood=mood, speaker=speaker,
                    castVoice="Narrator" if speaker == "narrator" else "Parent" if speaker == "other" else "Bright" if child == "lead" else "Young",
                    shotCamera="track" if action in ("walk","run","sprint") else "speaker" if speaker == "other" else "auto")
        parent = re.match(r"^(?:(?:a|the|his|her|their|my) )?(?:dad|father|parent)\b", words, re.I)
        if speaker == "other":
            shot.update(reply=action, action="stand", shotCamera="partner close")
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
    for shot in shots:
        if shot.get("other"):
            if shot["action"] in ("run", "sprint", "walk"):
                shot["shotCamera"] = "arrival"
            elif shot.get("reply") == "smile" or shot["speaker"] == "other":
                shot["shotCamera"] = "partner close"
            elif shot["action"] == "wave" or shot["speaker"] == "lead":
                shot["shotCamera"] = "lead close"
    return shots


def plan(data):
    topic = data["topic"].strip()
    if not topic or len(topic) > 12000:
        raise ValueError("Enter a prompt of 1 to 12,000 characters.")
    shots = stage(topic)
    if not 1 <= len(shots) <= 120:
        raise ValueError("Use 1 to 120 shots.")
    return dict(source="Pasted story", shots=shots)
