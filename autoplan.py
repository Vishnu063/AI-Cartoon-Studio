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
    if data.get("writer"):
        return episode(data)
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
        if setting!="dusk roof" and action in shadow_actions:
            move={"shadow wave":"wave","shadow dodge":"jump","warning":"point"}.get(action,"stand")
            lead="dodge" if action=="dodge" else "stand"
            rows[-1].update(action=lead,brief=dict(shadowActive=True,cuts=[
                dict(action=lead,camera="wide",shadowMove=move)]))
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


# Each beat uses the same editable fields as a pasted screenplay.
# Offline stories are deliberately bounded. Never narrate an unsupported prompt.
SHORTS = {
    "flight": [
        ("What if {premise}?","A plane flies over open water.","Airplane over the ocean","Cabin window, side view","Wind"),
        ("Look down. See that little white line in the water?","He looks down through the window.","Aircraft cabin","Wide, close-up","Wind"),
        ("That's our flight path. And we've already flown it twice.","Show the flight map looping in circles.","Aircraft cockpit","Route map","Beeps"),
        ("Then a second plane appears on radar. Same speed. Same altitude.","The pilot checks the radar.","Aircraft cockpit","Cockpit, radar","Alarm"),
        ("You turn to warn the pilot. His seat is empty.","He turns and gasps.","Aircraft cabin","Tracking, close-up","Rising tension"),
        ("Outside, the storm swallows the last strip of sunlight.","A plane flies through a storm.","Airplane in a storm","Side view, overhead","Thunder and wind"),
        ("You count the seconds between the blips. Ten. Exactly ten.","Show the radar.","Aircraft cockpit","Radar","Clock ticking"),
        ("That's no second plane. It's us, ten seconds from now.","He looks up and smiles.","Aircraft cabin","Slow zoom","Mysterious music"),
        ("The other dot turns left. You bank right.","Show the plane flying over water.","Aircraft cockpit","Cockpit, overhead","Wind"),
        ("For the first time, the ocean below you is blue again.","A plane flies over the ocean.","Airplane over the ocean","Cabin window, side view","Wind"),
        ("Then the radar blinks. This time, there are three of you.","Show the radar.","Aircraft cockpit","Radar","Alarm")],
    "time": [
        ("What if {premise}?","He checks his watch and sees a glowing red button.","Bedroom","Wide, watch face","Clock ticks"),
        ("You try it at the busiest crossing in town.","He presses the red watch button. Everything stops.","City street with rain, cars and pedestrians","Close-up of watch button, wide","Click and energy pulse"),
        ("The car stops. So does the rain. Even the birds hang in midair.","Cars freeze. Raindrops float. Birds freeze.","City street with cars, rain, birds and pedestrians","Rapid individual shots of cars, rain and birds","Traffic fades"),
        ("You run down the road. For once, there's no chance you'll be late.","He runs down the street.","City street with rain and cars","Tracking","Footsteps"),
        ("Then you hear it. A single tick.","He stops and looks up.","City street with clock tower","Close-up, clock tower","Clock ticks"),
        ("Your watch is counting backwards.","He checks his watch. The button glows red.","City street","Close-up of watch button","Beeps"),
        ("Three. Two. One.","The watch displays a countdown.","City street","Extreme close-up of watch countdown","Countdown beeps"),
        ("The rain hits your face. Traffic starts moving again.","Time returns. Cars resume moving. Rain falls.","City street with rain and cars","Individual restoration shots of cars and rain","Traffic and rain"),
        ("You smile. Until you notice the clock tower is still ticking backwards.","He smiles then looks up.","City street with clock tower","Close-up, clock tower","Clock ticking")],
    "phone": [
        ("What if {premise}?","His phone rings. He answers the phone.","Bedroom","Wide, close-up","Phone ring"),
        ("The voice is yours. Just older.","He listens on the phone.","Bedroom","Slow zoom","Mysterious music"),
        ("It says, whatever you do, do not get on that train.","He gasps and hangs up.","Bedroom","Close-up","Beep"),
        ("You sprint to the station. The platform is empty.","He runs.","Train station","Wide, tracking","Footsteps"),
        ("Then your phone rings again.","He answers the phone.","Train station","Close-up","Phone ring"),
        ("This time it's a kid. He's asking if he should get on the train.","He listens on the phone.","Train station","Slow zoom","Clock ticks"),
        ("You recognize that voice too.","He looks down sadly.","Train station","Close-up","Sad piano"),
        ("You take a breath. Whatever you do, you tell him, don't get on that train.","He speaks into the phone.","Train station","Slow zoom","Wind")]
}


def episode(data):
    topic = data["topic"].strip().rstrip("?.!")
    if not 2 <= len(topic) <= 240 or "\n" in topic:
        raise ValueError("Enter one short idea (2–240 characters). For a script choose Story.")
    if data.get("writer") == "offline" and re.search(r"\bshadow\b",topic,re.I):
        from pathlib import Path
        script = Path(__file__).with_name("shadow14.txt").read_text(encoding="utf8")
        hook = re.sub(r"^what if\s+", "", topic, flags=re.I)
        script = script.replace("This morning, you caught your shadow doing something impossible.", f"What if {hook}?")
        result = scene_blocks(script)
        result.update(source="Offline template · independent shadow", script=script)
        return result
    if data.get("writer") == "local":
        import visual_ai
        count = int(data.get("beats", 12))
        if count not in (12, 36, 120):
            raise ValueError("Invalid episode length.")
        outline = visual_ai.ask(
            'Plan an original second-person animated mystery. Return {"acts":["..."]} with exactly '
            f'{count//6} consecutive plot beats, from immediate hook to final payoff. '
            'Include a concrete visual event in each. Keep the same protagonist.', topic)
        acts = outline.get("acts") if isinstance(outline, dict) else None
        if not isinstance(acts,list) or len(acts)!=count//6 or not all(isinstance(a,str) and a.strip() for a in acts):
            raise ValueError("Local writer returned an incomplete outline. Retry with a shorter length.")
        rows = []
        for i, act in enumerate(acts):
            batch = visual_ai.ask(
                'Write only the requested act. Return {"shots":[...]} with exactly six objects. '
                'Each needs five nonempty string fields: narration (one spoken sentence, second person, '
                '9 to 20 words), action (visible physical movement), environment (repeat identical name '
                'for same set), camera (wide, tracking, close-up, slow zoom or meaningful insert), sound. '
                'Alternate establishing views, actions, object details and emotional reactions. '
                'Keep objects and locations continuous. Prefer bedroom, street, forest, school, platform, '
                'aircraft cabin, office, mall, hospital, park. No titles or directions in narration.',
                str(dict(prompt=topic, outline=acts, requested_act=i+1, event=act, previous=rows[-2:])))
            shots = batch.get("shots") if isinstance(batch,dict) else None
            if not isinstance(shots,list) or len(shots)!=6:
                raise ValueError(f"Local writer missed shots in act {i+1}. Retry.")
            for shot in shots:
                row = [shot.get(k) for k in ("narration","action","environment","camera","sound")] if isinstance(shot,dict) else []
                if not row or not all(isinstance(v,str) and 0<len(v.strip())<=400 for v in row):
                    raise ValueError(f"Incomplete directions in act {i+1}. Retry.")
                rows.append(tuple(" ".join(v.split()) for v in row))
        source = "Local writer"
    else:
        key = next((k for k, pattern in [
            ("time",r"\b(?:stop|pause|freeze|froze|stopped|freezing)\s+(?:all\s+)?time\b|time (?:froze|stops|stopped|freezes)"),
            ("flight",r"\b(?:plane|flight|airplane|aircraft|bermuda triangle)\b"),
            ("phone",r"\b(?:phone|call|called|calls|calling)\b")
        ] if re.search(pattern,topic,re.I)), None)
        if not key:
            raise ValueError("Offline themes cover a runaway shadow, looping flight, frozen time or a future phone call. Choose Local writer for other ideas, or paste a full script in Story.")
        premise = re.sub(r"^what if\s+", "", topic, flags=re.I)
        rows = [(line.format(premise=premise), *rest) for line,*rest in SHORTS[key]]
        source = "Offline template · "+key
    script = "\n\n".join(
        f"Scene {i+1} — Beat {i+1}\nNarration: {n}\nAction: {a}\nEnvironment: {e}\nCamera: {c}\nSound: {s}"
        for i,(n,a,e,c,s) in enumerate(rows))
    result = scene_blocks(script)
    result.update(source=source, script=script)
    return result
