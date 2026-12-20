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
    ("handshake", r"shake[s]? hands|handshake"),
    ("high five", r"high[ -]fives?"),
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
        for part in (piece for line_part in lines for piece in ([line_part] if pending else split_beats(line_part))):
            parts.append((pending, part))
            pending = ""
    if pending:
        raise ValueError("Add a spoken line after the last scene direction.")
    setting = ""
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
            if re.search(r"bus (?:stop|shelter)",words,re.I):
                place = "world"
                setting = "city bus stop" + "".join(" "+k for k in ("rain","night","sunset","snow") if k in words.lower())
            else:
                place = match(SETS, words, place)
                if place != "world":
                    setting = ""
            sky = match([("rain", r"rain\w*"), ("snow", r"snow\w*"), ("sunset", "sunset"), ("midnight", "night|midnight")], words, sky)
        action = match(ACTS, words, "stand") if speaker == "narrator" or cue else "talk"
        mood = match([("relieved", "safe|relieved"), ("happy", r"happy|smile\w*|hug\w*|laugh\w*"),
                      ("worried", "worried|lost|missing|scared"), ("sad", "sad|cries"),
                      ("surprised", r"suddenly|appears|surprised|shocked")], words, "curious")
        shot = dict(keepSet=True, direction=cue, text=speech, place=place, sky=sky, child=child,
                    action=action, mood=mood, speaker=speaker,
                    castVoice="Narrator" if speaker == "narrator" else "Parent" if speaker == "other" else "Bright" if child == "lead" else "Young",
                    shotCamera="track" if action in ("walk","run","sprint") else "speaker" if speaker == "other" else "auto")
        parent = re.match(r"^(?:(?:a|the|his|her|their|my) )?(?:dad|father|parent)\b", words, re.I)
        if setting:
            shot.update(v5=True,setting=setting,camera=shot["shotCamera"])
        if re.search(r"\b(hands?|passes?|gives?|returns?)\b.*\b(phone|mobile|smartphone)\b",words,re.I) and (cue or speaker=="narrator"):
            action = "return phone" if parent else "give phone"
        if action in CONTACT:
            shot.update(action=action,other="Orange hat",reaction=mood)
            shots.append(shot)
            continue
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
    return shared_actions(shots)


def plan(data):
    topic = data["topic"].strip()
    if not topic or len(topic) > 80000:
        raise ValueError("Enter a prompt of 1 to 80,000 characters.")
    blocks = scene_blocks(topic)
    if blocks is not None:
        return blocks
    shots = sequence(topic) if re.search(r"\[[^]\n]*\|", topic) else stage(topic)
    shots = direct_objects(shots, bool(re.search(r"\[[^]\n]*\|",topic)))
    if not 1 <= len(shots) <= 400:
        raise ValueError("Use 1 to 400 shots.")
    return dict(source="Pasted story", shots=shots)


def sequence(topic):
    """Compile explicit V5 beats. Only the dialogue goes to speech synthesis."""
    rows = []
    locations = "deck island cabin reef beacon forest lobby home school street office platform observatory ridge hospital".split()
    moves = "stand talk run walk point wave nod jump smile cheer pass return".split()
    moves.extend(["sit","enter door","pick up phone","throw ball","throw back"])
    shadow_actions = ["shadow wave","shadow dodge","dodge","shadow pair","warning","sigh"]
    moves.extend(sorted(TABLE)+["close door"])
    moves.extend(["torch","silence","check watch","trio"])
    moves.extend(CONTACT)
    moves.extend(shadow_actions+["look up"])
    moves.extend(f"{hand} {kind} {direction}" for hand in ("left","right")
                 for kind in "reach knock sweep pull circle push signal".split()
                 for direction in "overhead high upward level low downward below".split())
    details = {"chart", "ship", "light", "needle"}
    tools = {"radio", "compass","call"}
    moods = "happy serious worried afraid surprised excited angry confused curious sad focused determined relieved hopeful shocked".split()
    moods.extend("suspicious skeptical amused exhausted proud embarrassed terrified furious sleepy astonished bored nervous grateful mischievous disappointed puzzled delighted startled calm defiant".split())
    roles={"hero":("Yellow hoodie","Young"),"investigator":("Teal investigator","Guide"),"future":("Dark hoodie","Deep")}
    for i, line in enumerate(topic.splitlines(), 1):
        if not line.strip():
            continue
        m = re.fullmatch(r"\[([^]]+)\]\s*(Narrator|Lead|Other|Hero|Investigator|Future):\s*(.+)", line.strip(), re.I)
        if not m or not 1 <= len(m[3].strip()) <= 400:
            raise ValueError(f"Line {i}: use [place | action | mood] Narrator: words (up to 400).")
        fields = [x.strip().lower() for x in m[1].split("|")]
        view = fields.pop() if len(fields)==4 else "front"
        if view not in ("front","profile","back","left","three quarter","rear left","rear right","turn around"):
            raise ValueError(f"Line {i}: choose front, profile, left, three quarter, back or turn around.")
        if len(fields) != 3:
            raise ValueError(f"Line {i}: expected three directions.")
        place, action, mood = fields
        setting = place[6:].strip() if place.startswith("world ") else ""
        if setting:
            if len(setting)>100:
                raise ValueError(f"Line {i}: use up to 100 characters for a world.")
            place = "world"
        for value, options in zip((place,action,mood), [locations + (["world"] if setting else []), moves + sorted(details | tools), moods]):
            if value not in options:
                raise ValueError(f"Line {i}: '{value}' must be one of {', '.join(options)}.")
        role=m[2].lower()
        who="lead" if role in roles else role
        if action=="trio" and who!="narrator":
            raise ValueError(f"Line {i}: use Narrator for trio.")

        if action in shadow_actions and setting!="dusk roof":
            raise ValueError(f"Line {i}: use world dusk roof for shadow actions.")
        if setting=="dusk roof" and (who=="other" or action not in shadow_actions+["wave","look up","stand","talk"]):
            raise ValueError(f"Line {i}: use a solo shadow beat on the dusk roof.")
        exchange = action in CONTACT or action in ("pass","return","throw ball","throw back")
        if (exchange or action in TABLE or action in ("pick up phone","enter door")) and who != "narrator":
            raise ValueError(f"Line {i}: use Narrator for this action.")
        if action in details and who != "narrator" or action in tools and who == "other":
            raise ValueError(f"Line {i}: use Narrator for inserts and Lead or Narrator for tools.")
        prev = rows[-1] if rows else {}
        moving = action in ("walk", "run")
        camera = ("wide" if action in details else "track" if moving else
                  "partner close" if who == "other" else "push" if action in tools else
                  "lead close" if who == "lead" or mood in ("shocked", "afraid") else
                  "wide" if prev.get("place") != place else
                  "pull" if prev.get("camera") == "push" else "push")
        urgent = mood in ("shocked", "afraid", "angry", "excited")
        quiet = mood in ("worried", "sad", "relieved")
        if action=="enter door":
            camera="wide"
        if action=="call" and who=="lead":
            camera="lead close"
        if action=="pick up phone":
            camera="push"
        rows.append(dict(v5=True, view=view, call="lead mobile" if action=="call" else "none",
                         setting=setting, place=place, speaker=who, text=m[3].strip(),
                         action=action if action in moves and who != "other" else "stand",
                         reply=action if who == "other" else "stand",
                         reaction=mood if who == "other" else "curious",
                         mood=mood if who != "other" else "curious",
                         prop="desk phone" if action=="call" and place in ("home","office") else action if action!="call" and action in details | tools else "none",
                         camera="two shot" if exchange else camera, castVoice={"lead":"Young","other":"Parent","narrator":"Narrator"}[who],
                         effect={"pick up phone":"ring","throw ball":"whoosh","throw back":"whoosh","radio":"squelch","run":"footsteps","light":"chime","chart":"keys"}.get(action,"none"),
                         pause="hold" if mood in ("shocked","relieved") else "short" if urgent else "normal",
                         delivery="urgent" if urgent else "gentle" if quiet else "natural",
                         transition="fade" if not prev else "cut"))
        if role in roles:
            actor,voice=roles[role]
            rows[-1].update(person=actor,castVoice=voice)
            if action in ("torch","silence","check watch") or view!="front":
                rows[-1]["camera"]="push"
            if action=="check watch":
                rows[-1]["effect"]="clock"
        if action=="trio":
            rows[-1].update(person="Teal investigator",other="Dark hoodie",camera="wide",effect="whoosh")
    for i, row in enumerate(rows):
        if any(x["place"] == row["place"] and x["setting"] == row["setting"] and (x["speaker"] == "other" or x["action"] in ("pass","return","throw ball","throw back"))
               for x in rows[max(0,i-1):i+2]):
            row["other"] = "Orange hat"
            if row["camera"] == "wide":
                row["camera"] = "two shot"
    # Carry a single ball forward within a setting until a different insert or tool.
    broken=False
    for shot in rows:
        if shot["setting"]=="dusk roof":
            shot.update(afterSign=broken,camera="wide",effect={"dodge":"impact","shadow dodge":"whoosh","shadow pair":"chime","warning":"clock"}.get(shot["action"],"none"))
            broken |= shot["action"]=="dodge"
    doors = set()
    holder = None
    for i,row in enumerate(rows):
        location=(row["place"],row["setting"])
        if row["action"]=="enter door":
            doors.add(location)
        row["door"]=location in doors
        if i and any(row[k] != rows[i-1][k] for k in ("place","setting")):
            holder = None
        if row["action"] in ("pass","return","throw ball","throw back"):
            incoming = "ball" if row["action"] in ("pass","throw ball") else "partner ball"
            if holder and holder != incoming:
                raise ValueError(f"Shot {i+1}: the ball is already with the recipient. Reverse the pass.")
            if i and not holder and rows[i-1].get("other") and rows[i-1]["prop"] == "none" and all(row[k]==rows[i-1][k] for k in ("place","setting")):
                rows[i-1]["prop"] = incoming
            holder = "partner ball" if incoming == "ball" else "ball"
        elif row["prop"] != "none" or row["call"]!="none" or row["action"]=="pick up phone":
            holder = None
        elif holder:
            row["prop"] = holder
            if holder == "partner ball":
                row["other"] = "Orange hat"
    return shared_actions(rows)

CONTACT = ("give phone", "return phone", "handshake", "high five", "hug")

def shared_actions(rows):
    """Keep one screen between cuts. A change of set ends this interaction."""
    owner = location = None
    for i, row in enumerate(rows):
        here = row["place"], row.get("setting", "")
        if here != location:
            owner = None
        location = here
        a = row["action"]
        if a in CONTACT:
            row.update(v5=True, other="Orange hat", camera="two shot", prop="none", call="none")
            if a in CONTACT[:2]:
                sender = "lead" if a == "give phone" else "partner"
                if owner and sender != owner:
                    raise ValueError(f"Shot {i+1}: the phone is already with the recipient. Reverse the handoff.")
                owner = "partner" if sender == "lead" else "lead"
            else:
                owner = None
            continue
        words = row.get("direction") or (row["text"] if row["speaker"]=="narrator" else "")
        if re.search(r"\b(checks?|reads?|shows?|looks? at)\b.*\b(phone|mobile|smartphone)\b",words,re.I):
            owner = "partner" if re.match(r"(?:(?:the|his|her) )?(?:dad|father|parent)\b", words,re.I) else "lead"
        elif (row.get("prop","none") != "none" or row.get("call","none") != "none"
              or a in ("pass","return","throw ball","throw back","pick up phone","enter door")
              or re.search(r"\b(puts? down|pockets?|answers?|hangs? up|calls?)\b",words,re.I)):
            owner = None
        if owner:
            camera = {"lead":"lead close","other":"partner close"}.get(row["speaker"],"two shot")
            if i==0 or (i and rows[i-1].get("camera")==camera):
                camera="two shot"
            row.update(v5=True, other="Orange hat", camera=camera, prop=owner+" screen", call="none")
            if row["speaker"] != "other" and row.get("reaction","curious")=="curious":
                row["reaction"] = "worried" if row["mood"] in ("worried","afraid","shocked") else "serious"
    return rows

TABLE = {f"{verb} {item}" for item in ("cup","book","hammer","phone") for verb in ("pick up","put down")}


def split_beats(text):
    """Split only action boundaries in unlabelled narration, preserving all words."""
    if LABEL.match(text):
        return [text]
    return re.split(
        r"(?i)(?<=,)\s+(?=(?:and |then )?(?:picks? up|puts? down|closes?|calls?)\b)|(?<!,)\s+(?=and (?:picks? up|puts? down|closes?|calls?)\b)",text)


def direct_objects(rows, directed=False):
    held = room = None
    fear = False
    remote = hall = False
    for row in rows:
        words = (row.get("direction") or (row["text"] if row["speaker"]=="narrator" else "")).lower()
        place = row["place"],row.get("setting","")
        if place != room:
            held = None
            room = place
        if re.search(r"\b(frightened|terrified|scared|panicked)\b", words):
            fear = True
        if re.search(r"\b(safe|relieved|smiles?)\b",words):
            fear = False
        a = row["action"]
        obj = re.search(r"\b(picks? up|puts? down) (?:a |the |her |his |my |their )?(cup|book|hammer|phone)\b",words)
        if directed:
            words = ""
        if remote and (row["speaker"]=="narrator" or re.search(r"hangs? up|disconnects?",words)):
            remote=False
        if obj and not directed:
            a = ("pick up " if obj[1].startswith("pick") else "put down ")+obj[2]
        elif re.search(r"\bcloses? (?:the |a |his |her )?door\b",words):
            a="close door"
        elif a in ("run","sprint","walk") and re.search(r"\b(?:house|home)\b",words):
            row.update(v5=True,place="world",setting="house night rain" if "rain" in words else "house night",camera="track",effect="footsteps")
        elif re.search(r"\bcalls? (?:his |her |their |my )?(?:father|dad)\b",words):
            a="call"
        elif remote and not directed and row["speaker"]=="lead":
            row.update(v5=True,other=None,call="lead mobile",prop="desk phone" if desk_call else "none",
                       action="stand",camera="lead close",delivery="urgent" if fear else "natural",
                       pause="hold" if "?" in row["text"] else "normal",
                       effect="knock" if "knock" in row["text"].lower() else "none")
        elif remote and not directed and row["speaker"]=="other":
            row.update(v5=True,place="office",other="Orange hat",call="other mobile",camera="partner close",handsetMotion="raise" if not answered else "hold",reply="listen",
                       reaction="worried",delivery="gentle",pause="dramatic" if answered else "normal")
            answered=True
            held=None
            continue
        if a in TABLE:
            kind=a.split()[-1]
            if held and held!=kind:
                raise ValueError(f"Put down the {held} before handling the {kind}.")
            held=kind if a.startswith("pick") else None
            row.update(v5=True,action=a,prop="none",call="none",camera="push",effect="ring" if a=="pick up phone" else "none")
        elif a=="close door":
            hall = not directed and row["place"]=="home"
            row.update(v5=True,action=a,camera="wide",effect="latch")
        elif a=="call":
            row.update(v5=True,action="stand",call="lead mobile",prop="desk phone" if held=="phone" or row.get("prop")=="desk phone" else "none",camera="lead close")
            desk_call=row["prop"]=="desk phone"
            answered=False
            remote=True
            held=None
        elif a in CONTACT or row.get("prop","none")!="none" or a in ("run","walk","enter door","throw ball","throw back","pass","return"):
            held=None
        elif held:
            row.update(v5=True,prop="desk phone" if held=="phone" else "held "+held,camera="push")
        if hall and row["place"]=="home":
            row.update(v5=True,place="world",setting="entry hall")
        elif row["place"]!="home":
            hall=False
        if fear and row.get("v5") and row.get("mood")=="curious":
            row.update(mood="afraid",delivery="urgent")
    return rows


SCENE_HEADER = re.compile(r"^scene\s+(\d+)\b\s*[:—–-]?\s*(.*)$", re.I)
FIELD = re.compile(r"^(narration|voice[ -]?over|actions?|environment|camera|sound(?: effects?)?|end[ -]screen text|call to action|cta)\s*:\s*(.*)$", re.I)
STAMP = r"(?:\d+:)?\d+(?:\.\d+)?"
SPAN = re.compile(r"[\[(]?("+STAMP+r")\s*(?:s|secs?|seconds?)?\s*[-–—]\s*("+STAMP+r")\s*(?:s|secs?|seconds?)?\s*[\])]?\s*$", re.I)


def scene_blocks(topic):
    """One voice clip per scene. Preserve unspoken directions for the renderer."""
    lines = [re.sub(r"^\s*(?:#+\s*|[-•]\s+)?", "", line.replace("**", "").replace("__","").replace("\xa0"," ")).strip()
             for line in topic.splitlines()]
    headed = any(SCENE_HEADER.match(x) for x in lines)
    if not any(FIELD.match(x) for x in lines):
        return None
    if not headed and not any(re.match(r"^(narration|voice[ -]?over)\s*:", x, re.I) for x in lines):
        return None
    rows, current, key = [], None, None
    last_end = 0
    def seconds(s):
        minutes, _, secs = s.rpartition(":")
        return int(minutes or 0)*60 + float(secs)
    for line in lines:
        if not line or line.startswith(("```", "---")):
            continue
        heading = SCENE_HEADER.match(line)
        if heading:
            number, title = heading.groups()
            stamp = SPAN.search(title)
            current = dict(number=number, title=title[:stamp.start()].strip() if stamp else title)
            if stamp:
                start, end = map(seconds, stamp.groups())
                if start < last_end or not 0 < end-start <= 120:
                    raise ValueError(f"Scene {number}: check overlapping times or duration (maximum 120 seconds).")
                current["duration"] = end-start
                last_end = end
            rows.append(current)
            key = None
            continue
        label = FIELD.match(line)
        if not headed and label and (current is None or
                ("narration" in current and re.match(r"narration|voice",label[1],re.I))):
            current = dict(number=str(len(rows)+1), title="")
            rows.append(current)
        if current is None:
            continue
        if label:
            key = re.sub(r"[- ]", "", label[1].lower())
            key = {"actions":"action","soundeffects":"sound","soundeffect":"sound","voiceover":"narration","calltoaction":"cta","endscreentext":"end"}.get(key,key)
            line = label[2]
        elif re.match(r"^[A-Za-z -]{1,30}:",line):
            raise ValueError(f"Scene {current['number']}: unknown field {line.split(':')[0]}. Check the dashboard format.")
        if key:
            current[key] = (current.get(key,"")+" "+line).strip()
    if len(rows)>400:
        raise ValueError("Use at most 400 scenes.")
    shots = []
    for row in rows:
        text = row.pop("narration","")
        if not 1 <= len(text) <= 400:
            raise ValueError(f"Scene {row['number']}: add Narration of 1–400 characters.")
        if any(len(str(v))>1200 for v in row.values()):
            raise ValueError("Keep each direction under 1200 characters.")
        direction = " ".join(f"{k}: {row[k]}" for k in ("action","environment","camera","sound") if row.get(k))
        shots.append(dict(v5=True, text=text, speaker="narrator", castVoice="Narrator",
                          place="street", action="stand", camera="wide", call="none",
                          direction=direction, brief=row))
    return dict(source=f"Scene script · {len(rows)} scenes",shots=shots)
