const by = (id) => document.getElementById(id),
  cv = by("screen"),
  { sin, cos, PI } = Math;
let c = cv.getContext("2d"),
  scenes = [],
  times = [],
  frame = 0,
  index = 0,
  audio = null,
  playing = false,
  busy = false;
const v3 = typeof framed === "function",
  rate = v3 ? 30 : 24;
const choices = {
  person: people,
  action: Object.keys(actions).sort(),
  mood: moods,
  speaker: ["lead", "other", "narrator"],
  other: ["none", ...people],
  reply: Object.keys(actions).sort(),
  reaction: moods,
  place: places,
  sky: weather,
  camera: cameras,
};
const labels = [
  "Main actor",
  "Action",
  "Expression",
  "Speaker",
  "Second actor",
  "Second action",
  "Second expression",
  "Location",
  "Light & weather",
  "Camera",
];
if (v3) {
  Object.assign(choices, {
    place: sets,
    camera: angles,
    child: ["none", "lead", "other"],
    prop: props,
    handsetMotion: ["hold", "raise", "lower"],
    call: ["auto", "none", "lead receiver", "other receiver", "lead mobile", "other mobile"],
    crowd: ["0", "3", "8", "12", "18"],
    castVoice: casting,
    delivery: ["natural", "gentle", "urgent"],
    effect: fxlist,
    pause: ["normal", "short", "hold", "dramatic"],
    transition: ["cut", "fade", "flash"],
    view: ["front","profile","back","left","three quarter","rear left","rear right","turn around"],
    captionStyle:["standard","gold","mint","off"],
    ambience:["auto","quiet","rain","wind","waves"],
    artMove:["still","float","roll","drop","right hand"],
    idle:["natural","still","hold frame"],
  });
  labels.push(
    "Child proportions",
    "Prop or insert",
    "Phone movement",
    "Who holds the phone",
    "Background actors",
    "Kokoro voice",
    "Delivery",
    "Sound cue",
    "Pause",
    "Transition",
    "Cast angle",
    "Caption style", "Ambience", "Artwork motion", "Idle motion",
  );
  for (const v of people) by("leadCast").add(new Option(v, v));
  by("leadCast").value = "Arya";
  by("leadCast").addEventListener("change",()=>castPortrait("leadCast"));
  by("testPose").onchange=()=>castPortrait("leadCast");
  castPortrait("leadCast");
  for (const voice of casting) by("narration").add(new Option(voice,voice));
  try {
    const voice = localStorage.getItem("studio-narration");
    if (casting.includes(voice)) by("narration").value = voice;
  } catch {}
  by("narration").onchange = () => {
    try { localStorage.setItem("studio-narration",by("narration").value); } catch {}
  };
  by("backdrop").onchange = e => work(async () => {
    const file=e.target.files[0];
    if (!file) return;
    e.target.value="";
    const s=scenes[index];
    if (!s.setting || s.place !== "world") throw Error("Enter a generated location first.");
    if (!["image/png","image/jpeg","image/webp"].includes(file.type)) throw Error("Choose PNG, JPEG or WebP.");
    const bitmap=await createImageBitmap(file);
    const canvas=document.createElement("canvas");
    const scale=Math.min(1,2560/Math.max(bitmap.width,bitmap.height));
    canvas.width=Math.max(1,Math.round(bitmap.width*scale));
    canvas.height=Math.max(1,Math.round(bitmap.height*scale));
    canvas.getContext("2d").drawImage(bitmap,0,0,canvas.width,canvas.height);
    bitmap.close();
    worldArt.set(s.setting,await decodeWorld(canvas.toDataURL("image/jpeg",.92)));
    paint(frame);
    message("Backdrop applied to all shots at "+s.setting);
  });
  by("clearArt").onclick=()=>{worldArt.delete(scenes[index].setting);paint(frame);};
  by("setting").oninput = e => {
    scenes[index].setting = e.target.value.trim().toLowerCase();
    by("place").value = scenes[index].place = "world";
    paint(frame);
  };
  by("card").oninput = (e) => {
    scenes[index].card = e.target.value;
    paint(frame);
  };
  for (let k of ["score", "effects"]) by(k).onchange = () => reset(index);
}
function message(t, p = 0) {
  by("state").textContent = t;
  by("progress").value = p;
}
async function api(path, data, file = false) {
  const r = await fetch("/" + path, {
    method: "POST",
    body: data instanceof Blob ? data : JSON.stringify(data),
  });
  if (!r.ok) throw Error(await r.text());
  return file ? r.blob() : r.json();
}
function halt() {
  playing = false;
  audio?.pause();
  if (v3) { by("lineAudio").pause(); by("movie").pause(); }
  by("play").textContent = "▶ Play";
}
async function work(fn) {
  if (busy) return;
  halt();
  busy = true;
  document.body.dataset.busy = "1";
  document.querySelector("main").inert = true;
  try {
    await fn();
  } catch (e) {
    message(e.message);
  } finally {
    busy = false;
    document.querySelector("main").inert = false;
    delete document.body.dataset.busy;
  }
}
// Draw from the actual rig, independently of the movie and its camera.
function castPortrait(id) {
  const field = by(id), name = field.value;
  let photo = by(id+"Photo");
  if (!photo) {
    photo = document.createElement("canvas");
    photo.id = id+"Photo";
    photo.width = 300;
    photo.height = 360;
    photo.style.cssText="width:112px;height:134px;margin:8px auto;max-width:100%;background:#fff4df";
    photo.setAttribute("role","img");
    field.after(photo);
  }
  photo.style.display = people.includes(name) ? "block" : "none";
  const action=id==="leadCast" ? by("testPose").value : "stand";
  if (!people.includes(name) || (photo.dataset.name === name && photo.dataset.action === action)) return;
  const old = c;
  try {
    c = photo.getContext("2d");
    c.clearRect(0,0,300,360);
    oval(150,333,90,8,"#33221526");
    pose(150,323,0,()=>{
      c.scale(.74,.74);
      const mood={stand:"happy",run:"focused",gasp:"shocked",point:"determined"}[action];
      actor(people.indexOf(name),action,.32,.4,mood,"X");
    });
    photo.dataset.action = action;
    photo.dataset.name = name;
    photo.setAttribute("aria-label",name+" "+action+" character preview");
  } finally { c = old; }
}

function options() {
  Object.entries(choices).forEach(([k, values], i) => {
    if(k==="artMove")return;
    let label = document.createElement("label"),
      el = document.createElement("select");
    el.id = k;
    label.textContent = labels[i];
    values.forEach((v) => el.add(new Option(v, v)));
    label.append(el);
    by("fields").append(label);
    el.onchange = () => {
      halt();
      scenes[index][k] = el.value;
      if (v3 && k === "call" && el.value.startsWith("other ") && scenes[index].other === "none") {
        scenes[index].other = scenes[index].person === "Orange hat" ? "Blue cap" : "Orange hat";
        by("other").value = scenes[index].other;
      }
      if (v3 && ["castVoice","effect","pause","delivery","ambience"].includes(k)) {
        reset(index);
        return;
      }
      if (v3) { by("issues").replaceChildren(); castPortrait("other"); }
      if (k === "action" || k === "person") rail();
      paint(frame);
    };
  });
}
function rail() {
  by("rail").replaceChildren();
  scenes.forEach((s, j) => {
    let b = document.createElement("button");
    b.textContent = j + 1 + " · " + (s.imageScene?"Image scene":s.action) + (v3?" · "+(times[j].frames/rate).toFixed(1)+"s":"");
    b.title=s.text;
    b.onclick = () => select(j);
    by("rail").append(b);
  });
  focusShot();
}
function focusShot() {
  let s = scenes[index];
  by("number").textContent = "Shot " + (index + 1) + " / " + scenes.length;
  by("words").value = s.text;
  if(v3){
    by("beats12").replaceChildren();
    by("sceneNotes").hidden=!s.brief;
    if(s.brief){
      const b=s.brief;
      by("sceneInfo").textContent="Scene "+b.number+" · "+b.title+" · "+(b.duration?b.duration+"s target":"voice timing")+"\n"+s.direction+"\n"+b.cuts.map(q=>(q.cutaway||q.prop||q.action)+(q.shadowMove?" + shadow "+q.shadowMove:"")+" ("+(q.camera||s.camera)+")").join(" → ")+"\nSet: "+(s.setting||s.place)+" · Audio: "+[s.effect,...(b.effects||[]),s.ambience].join(", ");
      by("manualScene").checked=!!b.manual;
    }
  }
  if (v3) {
    for(const k of ["volume","hold","zoom","music","zoomEnd","offset","fxGain"]) by(k).value=s[k]??(["hold","zoomEnd","offset"].includes(k)?0:100);
    by("castScale").value=s.castScale||100;
    by("objectScale").value=s.objectScale||50;
    by("setting").value = s.setting || "";
    by("card").value = s.card;
    by("lineAudio").hidden = true;
  }
  for (let k in choices) by(k).value = s[k];
  if(v3) ["person","other","leadCast"].forEach(castPortrait);
  if(v3 && typeof refreshTracks==="function")refreshTracks();
  if(v3 && typeof refreshImage15==="function")refreshImage15();
  let rail = by("rail");
  [...rail.children].forEach((el, i) =>
    el.classList.toggle("selected", index === i),
  );
  if (rail.children[index])
    rail.scrollLeft =
      rail.children[index].offsetLeft - rail.children[0].offsetLeft - 80;
}
const total = () => times.reduce((x, s) => x + s.frames, 0);
const clock = (f) =>
  Math.floor(f / (rate * 60)) +
  ":" +
  String(Math.floor(f / rate) % 60).padStart(2, "0");
function paint(f) {
  frame = Math.max(0, Math.min(f, total() - 1));
  let j = 0,
    k = frame;
  while (j < times.length - 1 && k >= times[j].frames) k -= times[j++].frames;
  if (index !== j) {
    index = j;
    focusShot();
  }

  if(typeof loadPose==="function" && by("posePanel").open && !playing && !busy && !drag)loadPose();
  if (v3) framed(scenes[j], k, times[j], j);
  else shot(scenes[j], k, times[j]);
  by("seek").value = frame;
  by("time").textContent = clock(frame) + " / " + clock(total());
}
function select(i) {
  halt();
  index = Math.max(0, Math.min(scenes.length - 1, i));
  focusShot();
  paint(
    times.slice(0, index).reduce((x, s) => x + s.frames, 0) +
      (v3 && scenes[index].transition !== "cut" ? 8 : 0),
  );
}
function reset(i = 0) {
  if (v3) {
    by("issues").replaceChildren();
    by("lineAudio").hidden = true;
  }
  halt();
  if (audio) URL.revokeObjectURL(audio.src);
  audio = null;
  times = scenes.map((s) => ({
    frames: s.imageScene ? Math.round(30*(s.imageScene.duration+(s.hold||0))) : s.brief?.duration ? Math.round(30*s.brief.duration) : Math.max(48, Math.ceil(s.text.length * 1.8))+Math.round((s.hold||0)*rate),
    mouth: "",
  }));
  by("seek").max = total() - 1;
  index = i;
  rail();
  select(i);
}
function layout() {
  let h = parseInt(by("format").value),
    w = (h * 16) / 9;
  [cv.width, cv.height] = by("format").value.includes("vertical")
    ? [h, w]
    : [w, h];
  paint(frame);
}
function parse(text, script) {
  let place = "forest",
    other = "none",
    sky = "clear";
  const find = (list, str) =>
    list.find((k) => new RegExp("\\b" + k + "\\b", "i").test(str));
  const aliases = {
    runs: "run",
    running: "run",
    walking: "walk",
    jumps: "jump",
    jumping: "jump",
    fights: "fight",
    fighting: "fight",
    greets: "greet",
    waves: "wave",
    draws: "draw",
    flies: "fly",
    speaks: "talk",
    hugs: "hug",
    talks: "talk",
    punches: "punch",
    walks: "walk",
    smiles: "smile",
    climbs: "climb",
    mountain: "ridge",
    building: "tower",
    classroom: "school",
    house: "home",
  };
  const parts = script || (v3 && /^(kid|child|dad|father|parent|narrator|lead|other):/im.test(text))
    ? text.split(/\n/)
    : text.split(/[,;.!\n]|\b(?:then|and)\b/i);
  let lead = "Hero";
  let found = false;
  const result = parts
    .map((x) => x.trim())
    .filter(Boolean)
    .map((text, i) => {
      if (text.length > 400)
        throw Error("Break long shots into lines of 400 characters or fewer.");
      let str = text
        .toLowerCase()
        .replace(/\b[a-z]+\b/g, (w) => aliases[w] || w);
      place = find(places, str) || place;
      if (i === 0) {
        lead =
          people.find((k) => str.startsWith(k.toLowerCase() + " ")) || lead;
      }
      other =
        find(
          people.filter((x) => x !== lead),
          str,
        ) || other;
      sky = find(weather, str) || sky;
      let action = find(
        [...choices.action].sort((a, b) => b.length - a.length),
        str,
      );
      if (action || (v3 && /\b(phone|call|receiver|mobile|answers?|hangs? up|dad:|kid:|father:|child:|parent:|lead:|other:|narrator:)/i.test(text))) found = true;
      if (!action && !script && /^(they|he|she|a|the)$/.test(str)) return null;
      if (!other || other === "none")
        if (
          ["handshake", "high five", "pass", "hug", "help up"].includes(action)
        )
          other = "Asha";
      return scene(
        {
          ...(v3 ? { speaker: "narrator" } : {}),
          person: lead,
          place,
          other,
          sky,
          action: action || "talk",
          text,
          mood: find(moods, str) || "focused",
          camera: find(cameras, str) || cameras[i % 7],
        },
        i,
      );
    })
    .filter(Boolean);
  if (!script && !found)
    throw Error(
      "Include an action like run, jump, wave or fight. Use script mode for dialogue.",
    );
  return result;
}
const hints = {
  rig16:"Upload clean backgrounds, paste action, camera, duration and dialogue blocks, then build a reusable character rig.",
  images15:"Upload storyboard images and enter one narration line per image, in filename order.",
  episode:"Build a storyboard to preview, or Create video to render directly.",
  shadow14:"An independent shadow, a chase and a rescue. Use Preview cuts to edit shadow movement.",
  frozen:"A stopped city, a running shot and a watch button. Uses the selected lead.",
  chase: "An impossible race against the clock.",
  future: "Three characters, one impossible countdown.",
  porch: "A run home, a call and a knock at the door.",
  signal: "A child and a parent share a phone at a rainy bus stop.",
  shadow: "An evening rooftop mystery with a moving shadow and a falling sign.",
  rescue: "A phone pickup, call and two-way throw with the yellow hoodie lead.",
  relay: "A generated landscape and a two-way ball exchange. Select Kokoro for distinct voices.",
  voyage: "Load The Wrong Light. Switch to Story to edit and render your own script.",
  auto: "Paste Narration, Action, Camera and Sound. Repeat for each scene. End-screen text and Call to action are optional. Only narration is spoken in this format.",
  offline:
    "English keywords · separate actions with commas. Mention a cast member to bring them into the scene.",
  film: "An editable script. Choose Kokoro for separate character voices.",
  sample: "A complete 48-shot story. No language model needed.",
  script: v3 ? "One line per shot. Use Narrator:, Kid:, Dad: or Lead: to assign voices. Labels are never spoken." : "Paste one spoken line per shot. Up to 120 shots.",
};
if(v3){
  by("tryArya").onclick=()=>{
    if(by("idea").value!==by("idea").defaultValue && by("idea").value.trim() &&
       !confirm("Replace the current script with the example?"))return;
    by("mode").value="auto";
    by("mode").onchange();
    by("idea").value=by("aryaExample").value;
    by("sixFields").open=false;
  };
  by("writer").onchange=()=>by("durationPanel").hidden=by("writer").value!=="local";
  by("editEpisode").onclick=()=>{
    by("mode").value="auto";
    by("mode").onchange();
    by("idea").value=by("editEpisode").dataset.script;
    by("idea").focus();
  };
}
async function episodePlates(next){
  const files=Array.from(by("sceneImages").files);
  if(files.length>24)throw Error("Choose at most 24 numbered backgrounds.");
  const full=by("sceneArtMode15").value==="full";
  const assets=new Map();
  for(const file of files){
    const match=file.name.match(/^(\d+)\.(png|jpe?g|webp)$/i);
    const i=match?Number(match[1])-1:-1;
    if(!next[i]||assets.has(i)||file.size>12000000)
      throw Error("Use unique scene numbers like 01.jpg, up to 12 MB each. Check "+file.name);
    if(full){assets.set(i,await fileAsset15(file));continue;}
    const bitmap=await createImageBitmap(file);
    const plate=document.createElement("canvas");
    const scale=Math.min(1,1600/bitmap.width,1200/bitmap.height);
    plate.width=Math.max(1,Math.round(bitmap.width*scale));
    plate.height=Math.max(1,Math.round(bitmap.height*scale));
    plate.getContext("2d").drawImage(bitmap,0,0,plate.width,plate.height);
    bitmap.close();
    assets.set(i,await decodeWorld(plate.toDataURL("image/jpeg",.9)));
  }
  if(full){
    storeAssets15([...assets.values()]);
    for(const [i,asset] of assets)next[i].imageScene=cleanImageScene15({background:asset.id,duration:next[i].brief?.duration||5,camera:"push"});
    return;
  }
  for(const [i,image] of assets){
    const s=next[i];
    s.place="world";s.setting="Episode background "+(i+1);
    worldArt.set(s.setting,image);
  }
}
by("mode").onchange = () => {
  let m = by("mode").value;
  if(v3){
    by("promptPanel").hidden=m!=="episode";
    by("imageBatchPanel15").hidden=!["images15","rig16"].includes(m);
    by("rigExample16").hidden=m!=="rig16";
    by("imageBatchHint16").textContent=m==="rig16"?"Upload numbered backgrounds. Use the example for movement, camera and dialogue blocks.":"Enter one narration line per image below.";
    by("backgroundPanel").hidden=!["episode","auto"].includes(m);
  }
  by("idea").hidden = m==="episode" || m === "sample" || m === "film";
  by("hint").textContent = hints[m];
  by("long").checked = m === "sample";
};
async function plan() {
  let m = by("mode").value,
    topic = by("idea").value.trim(),
    arr;
  if(v3 && m==="rig16")return buildRigStoryboard16();
  if(v3 && m==="images15")return buildImageStoryboard15();
  const suppliedImages=m==="episode"||m==="auto";
  const episode=m==="episode";
  if(episode){
    m="auto";
    topic=by("premise").value.trim();
    by("editEpisode").disabled=true;
  }
  const frozenExample=m==="frozen";
  const race=m==="chase";
  const futureExample=m==="future";
  const porchExample=m==="porch";
  const signalExample = m === "signal";
  if (m==="shadow14" || frozenExample || race || futureExample || porchExample || m === "signal" || m === "shadow" || m === "rescue" || m === "voyage" || m === "relay") {
    topic = by("idea").value = await (await fetch("/"+m+".txt")).text();
    by("mode").value = m = "auto";
    by("mode").onchange();
  }
  if (!topic && m !== "sample" && m !== "film")
    throw Error("Write your idea first.");
  message("Preparing storyboard…");
  if (v3) by("source").textContent = "";
  if (m === "auto") {
    await capabilitiesReady;
    message("Planning shots, voices and camera angles…");
    const result = await api("auto", {
      topic, voice: by("voice").value,
      ...(episode?{writer:by("writer").value,beats:Number(by("beatCount").value)}:{}),
    });
    arr = result.shots;
    if(episode){
      by("editEpisode").dataset.script=result.script;
      by("editEpisode").disabled=false;
    }
    if(arr.some(s=>s.setting==="dusk roof") && !worldArt.has("dusk roof")){
      const art=await (await fetch("/rooftop.b64")).text();
      worldArt.set("dusk roof",await decodeWorld("data:image/webp;base64,"+art.trim()));
    }
    by("source").textContent = result.source + " · " + arr.length + " shots";
    by("title").value = frozenExample ? "Six Fifteen" : race ? "The Last Second" : futureExample ? "Three Seconds Too Late" : porchExample ? "Behind the Door" : signalExample ? "The Last Signal" : arr[0].setting==="dusk roof"?"Three Seconds Ahead":arr[0].text.slice(0,90);
  } else if (m === "film") {
    arr = (await (await fetch("/one-call.json")).json()).map(enrich);
    by("title").value = "What if you could call the past?";
  } else if (m === "sample")
    arr = example(await (await fetch("/episode.txt")).text());
  else arr = parse(topic, m === "script");
  if (!arr.length || arr.length > 400)
    throw Error("Choose between 1 and 400 shots.");
  const next = v3 && m !== "film" ? direct(arr) : arr;
  if (v3 && m === "auto") {
    next.forEach((s,i)=>{s.direction=arr[i].direction||"";});
    if(arr[0].brief && !arr[0].brief.cuts){
      next.forEach((s,i)=>s.brief=arr[i].brief);
      sceneDirections(next);
    }else planVisuals(next,arr);
    if(by("directorMode").value!=="builtin")await localDirection(next);
  }
  if(v3 && suppliedImages)await episodePlates(next);
  scenes=next;
  if (v3 && m === "auto" && casting.includes(by("narration").value))
    for (const s of scenes) if (s.speaker === "narrator") s.castVoice=by("narration").value;
  reset();
  if(v3) {showScript(false);reviewShots();}
  message(arr.length + " shots ready · Play to time narration.");
}
async function prepare() {
  if (audio) return;
  if (v3) await capabilitiesReady;
  if (v3 && by("voice").value === "kokoro" && by("voice").querySelector("[value=kokoro]").disabled)
    throw Error("Run bash setup-v3.sh and restart to use the One Call Back voices.");
  message(
    "Generating speech and mouth shapes locally. Long episodes may take several minutes.",
  );
  let r = v3
    ? await api("mix", {
        shots: scenes.map(({overlay,...s})=>s),
        voice: by("voice").value,
        long: by("long").checked,
        score: by("score").value,
        effects: by("effects").checked,
      })
    : await api("speech", {
        lines: scenes.map((s) => s.text),
        voice: by("voice").value,
        long: by("long").checked,
      });
  let url = URL.createObjectURL(await (await fetch("/track")).blob()),
    a = new Audio();
  await new Promise((ok, no) => {
    a.oncanplay = ok;
    a.onerror = () => no(Error("Audio unavailable"));
    a.src = url;
  });
  times = r.shots;
  for(let j=0;j<scenes.length;j++)if(scenes[j].action==="shadow dodge"){
    const next=scenes.findIndex((shot,i)=>i>j&&shot.action==="dodge");
    if(next>j){
      const gap=times.slice(j,next).reduce((n,v)=>n+v.frames,0)/30;
      times[j].shadowStart=Math.max(0,Math.min(times[j].frames/30-.6,gap+.14*times[next].frames/30-3));
    }
  }
  rail();
  audio = a;
  by("seek").max = total() - 1;
  select(index);
  message(
    r.sync +
      " · " +
      clock(total()) +
      " · " +
      r.tempo.toFixed(2) +
      "× speech rate",
  );
}
function save(blob, file) {
  let a = by("saveLink");
  if (a.href) URL.revokeObjectURL(a.href);
  a.href = URL.createObjectURL(blob);
  a.download = file;
  a.textContent = "Download " + file;
  a.click();
}
function reviewShots() {
  const area = by("issues");
  area.replaceChildren();
  const found = [];
  scenes.forEach((s, i) => {
    const issue = text => found.push({ i, text });
    if(s.imageScene){
      imageProblems15(s).forEach(issue);
      if(!s.text.trim())issue("Add a spoken line.");
      if(times[i].frames>Math.round((s.imageScene.duration+(s.hold||0))*30)+1)issue("Voice exceeds image scene target; shorten narration or increase seconds.");
      return;
    }
    visualReview(s,issue);
    visualGaps14(s).forEach(issue);
    if(s.brief?.cuts?.length&&!s.brief.manual){
      const spans=spans12(s.brief,times[i].frames);
      s.brief.cuts.forEach((q,j)=>{
        const warn=text=>issue("Cut "+(j+1)+" · "+text);
        if(q.warning)warn(q.warning);
        if(spans[j].stop-spans[j].start<12)warn("Under 0.4 s. Increase its share or split this scene.");
        if(pairedMoves.has(q.action)&&(!q.other&&s.other==="none"||(q.other||s.other)===s.person))
          warn("Choose two different actors.");
        if(q.cutaway && q.prop && q.prop!=="none")warn("Insert hides the prop.");
        if(q.action==="jump"&&q.camera==="lead close")warn("Close-up hides the landing.");
      });
    }
    if (!s.text.trim()) issue("Add a spoken line.");
    if ((s.speaker === "other" || s.call?.startsWith("other ")) && s.other === "none")
      issue("Select a second actor.");
    if (["pass","return","throw ball","throw back","give phone","return phone","handshake","high five","hug"].includes(s.action) && s.other === "none")
      issue("Select a second actor for this interaction.");
    if (s.person === s.other) issue("Both roles use the same character.");
    if (s.call?.startsWith("lead ") && ["book", "phone", "photo", "ball", "sword"].includes(s.prop))
      issue("The phone and prop need the same hand.");
    if (s.handsetMotion !== "hold" && (s.call === "none" || (s.call === "auto" && s.prop !== "receiver")))
      issue("Select a phone holder for this movement.");
    if (s.prop === "incoming" && s.speaker !== "narrator")
      issue("Answer the phone before showing dialogue.");
    if (i > 0 && s.place !== scenes[i-1].place && s.call?.endsWith("receiver") &&
        s.call === scenes[i-1].call && s.person === scenes[i-1].person)
      issue("Check the landline location after this cut.");
  });
  checkSeven(found);
  reviewMotion(found);
  scenes.forEach((s,i)=>{
    if(!s.imageScene && s.brief?.duration && times[i].frames>Math.round(s.brief.duration*30)+1)
      found.push({i,text:"Voice exceeds the scene target. Shorten narration to keep the requested duration."});
  });
  if (!found.length) area.textContent = "No rule-based conflicts found. Check motion and framing visually.";
  for (const {i, text} of found) {
    const b = document.createElement("button");
    b.textContent = "Shot " + (i + 1) + " · " + text;
    b.onclick = () => select(i);
    area.append(b);
  }
}
if (v3) {
  by("review").onclick = reviewShots;
  by("audition").onclick = () => work(async () => {
    const voice = by("voice").value;
    if (voice === "silent") throw Error("Choose a voice to hear the line.");
    message("Preparing voice preview…");
    const blob = await api("audition", {
      shot: {...scenes[index],overlay:undefined}, voice, effects: by("effects").checked
    }, true);
    const player = by("lineAudio");
    if (player.src) URL.revokeObjectURL(player.src);
    player.src = URL.createObjectURL(blob);
    player.hidden = false;
    message("Shot " + (index + 1) + " · voice preview without music");
    await player.play().catch(() => {});
  });
}
let lastMovie=null, exportedTimeline=null;
async function render() {
  if (v3) {
    reviewShots();
    const gaps=scenes.flatMap((s,i)=>visualGaps14(s).map(msg=>"Scene "+(i+1)+" · "+msg));
    if(gaps.length&&!confirm("Check these visuals before rendering:\n"+gaps.slice(0,5).join("\n")+
      (gaps.length>5?"\nMore in Check storyboard.":"")+"\nExport anyway?")){
      message("Export paused. Review the flagged scenes.");
      by("issues").scrollIntoView();
      return;
    }
  }
  await prepare();
  if(v3)reviewShots();
  if(v3 && by("directorMode").value==="vision"){
    await inspectFrames();
    if(scenes.some(s=>s.frameIssue) && !confirm("Frame review found possible mismatches. Export anyway? Cancel to review the flagged shots.")){
      message("Review flagged shots before exporting.");return;
    }
  }
  let fps = +by("fps").value;
  await api("begin", fps);
  let batch = [], bytes = 0,
    n = total();
  for (let f = 0; f < n; f += rate / fps) {
    paint(f);
    const jpeg = await new Promise((ok) => cv.toBlob(ok, "image/jpeg", v3 ? 0.97 : 0.91));
    if (!jpeg) throw Error("Could not render frame " + f);
    if (bytes + jpeg.size > 6000000 && batch.length) {
      await api("frames", new Blob(batch));
      batch = [];
      bytes = 0;
    }
    batch.push(jpeg);
    bytes += jpeg.size;
    if (batch.length >= 4 || f + rate / fps >= n) {
      await api("frames", new Blob(batch));
      batch = [];
      bytes = 0;
      message(
        "Rendering shot " +
          (index + 1) +
          " of " +
          scenes.length +
          " · " +
          Math.floor((100 * f) / n) +
          "%",
        f / n,
      );
    }
  }
  const film = await api("finish", {}, true);
  if (v3) {
    const movie = by("movie");
    lastMovie=film;
    let elapsed=0;
    exportedTimeline=times.map((row,i)=>({scene:scenes[i],end:(elapsed+=row.frames)/rate}));
    if (movie.src) URL.revokeObjectURL(movie.src);
    movie.src = URL.createObjectURL(film);
    by("movieDownload").href = movie.src;
    by("result").hidden = false;
    by("result").scrollIntoView({block:"center"});
  }
  save(film, "episode.mp4");
  message("Exported " + clock(n) + " · " + cv.width + " × " + cv.height, 1);
  select(0);
}
by("play").onclick = () =>
  playing
    ? halt()
    : work(async () => {
        await prepare();
        if (frame >= total() - 2) frame = 0;
        audio.currentTime = frame / rate;
        await audio.play();
        playing = true;
        by("play").textContent = "Ⅱ Pause";
        function tick() {
          if (!playing) return;
          paint(Math.floor(audio.currentTime * rate));
          if (audio.ended) halt();
          else requestAnimationFrame(tick);
        }
        tick();
      });
by("seek").oninput = (e) => {
  halt();
  paint(+e.target.value);
};
by("words").oninput = (e) => {
  let pos = e.target.selectionStart;
  scenes[index].text = e.target.value;
  reset(index);
  e.target.setSelectionRange(pos, pos);
};
const voiceKey = "cartoon-studio-v3-voice";
let voiceChosen = false;
function savedVoice() {
  try { return localStorage.getItem(voiceKey); } catch { return null; }
}
if (v3) by("voice").addEventListener("change", () => {
  voiceChosen = true;
  try { localStorage.setItem(voiceKey, by("voice").value); } catch {}
});
by("plan").onclick = () => work(plan);
by("make").onclick = () =>
  work(async () => {
    await plan();
    await render();
  });
by("export").onclick = () => work(render);
by("still").onclick = () => cv.toBlob((b) => save(b, "frame.png"));
by("format").onchange = layout;
for (let k of ["long", "voice"]) by(k).onchange = () => reset(index);
by("captions").onchange = () => paint(frame);
by("prev").onclick = () => select(index - 1);
by("next").onclick = () => select(index + 1);
by("shuffle").onclick = () => {
  scenes[index].seed++;
  paint(frame);
};
by("add").onclick = () => {
  if (scenes.length < 400) {
    scenes.splice(index + 1, 0, { ...scenes[index] });
    reset(index + 1);
  }
};
by("remove").onclick = () => {
  if (scenes.length > 1) {
    scenes.splice(index, 1);
    reset(Math.min(index, scenes.length - 1));
  }
};
function projectData(){return {
          scenes,
          ...(v3
            ? {
                imageAssets15:[...imageAssets15.values()].map(assetPayload15),
                comic14:by("comic14").checked,
                directorMode:by("directorMode").value,
                score: by("score").value,
                effects: by("effects").checked,
                title: by("title").value, script:by("mode").value==="episode" ? by("editEpisode").dataset.script||"" : by("idea").value, lead:by("leadCast").value,
                art: [...worldArt].filter(([key])=>scenes.some(s=>s.place==="world" && s.setting===key))
                                  .map(([key,image])=>[key,image.src]),
              }
            : {}),
          format: by("format").value,
          voice: by("voice").value,
          fps: by("fps").value,
          long: by("long").checked,
          captions: by("captions").checked,
        };}
by("save").onclick=()=>save(new Blob([JSON.stringify(projectData(),null,2)]),"episode.json");
by("open").onclick = () => by("file").click();
by("file").onchange = (e) =>
  work(async () => {
    let v = JSON.parse(await e.target.files[0].text());
    e.target.value = "";
    await openProject(v);
  });
async function openProject(v){
    if (!Array.isArray(v.scenes) || !v.scenes.length || v.scenes.length > 400)
      throw Error("Invalid storyboard");
    if (v3 && v.voice === "kokoro" && by("voice").querySelector("[value=kokoro]").disabled)
      throw Error("This storyboard requires Kokoro. Run bash setup-v3.sh and restart.");
    if(v3) {
      const imageLibrary=await loadImageLibrary15(v.imageAssets15||[]);
      const loaded=new Map();
      for(const [key,src] of v.art || []) loaded.set(key,await decodeWorld(src));
      await Promise.all(v.scenes.filter(s=>s.overlay).map(s=>loadOverlay(s.overlay)));
      installLibrary15(imageLibrary);
      worldArt.clear();
      for(const [key,image] of loaded) worldArt.set(key,image);
    }
    scenes = v.scenes.map(v3 ? enrich : scene);
    if (v3) {
      by("comic14").checked=v.comic14!==false;
      by("directorMode").value=["local","vision"].includes(v.directorMode)?v.directorMode:"builtin";
      if(typeof v.script==="string")by("idea").value=v.script;
      if(v.scenes.every(s=>s.imageScene)){by("mode").value=v.scenes.some(s=>s.imageScene.rigs?.length)?"rig16":"images15";by("mode").onchange();}
      if(people.includes(v.lead))by("leadCast").value=v.lead;
      showScript(false);
      by("title").value = v.title || "New episode";
      by("effects").checked = v.effects !== false;
      if (["Wonder", "Pulse", "Quiet", "Off"].includes(v.score))
        by("score").value = v.score;
    }
    if (v3 && v.voice) voiceChosen = true;
    for (let k of ["format", "voice", "fps"])
      if ([...by(k).options].some((o) => o.value === v[k] && !o.disabled))
        by(k).value = v[k];
    by("long").checked = !!v.long;
    by("captions").checked = v.captions !== false;
    reset();
    layout();
}
if(v3){
  by("manualScene").onchange=()=>{
    document.dispatchEvent(new Event("studio-edit"));
    scenes[index].brief.manual=by("manualScene").checked;
    reset(index);
  };
  by("copyFormat").onclick=async()=>{
    const field=by("formatPrompt");
    try{await navigator.clipboard.writeText(field.value);by("copyStatus").textContent="Copied";}
    catch{field.select();by("copyStatus").textContent="Press ⌘C or Ctrl+C to copy";}
  };
}
function gallery() {
  let old = c;
  c = by("gallery").getContext("2d");
  [...people.slice(31), ...people.slice(1, 31)].forEach((n, i) =>
    pose(80 + (i % 5) * 160, 86 + Math.floor(i / 5) * 200, 0, () => {
      if (i < streetCast.length)
        pose(0, 7, 0, () => {
          c.scale(0.72, 0.72);
          streetFace(streetCast[i], 0.4, "happy", "X", "talk");
        });
      else face(people.indexOf(n), 0.2, "happy", "X", "talk");
      c.font = "18px sans-serif";
      c.textAlign = "center";
      c.fillStyle = "white";
      c.fillText(n, 0, 91);
    }),
  );
  c = old;
}
options();
gallery();
by("mode").onchange();
scenes = v3
  ? direct([
      { text:"A child runs into a tall building.", action:"run", shotCamera:"arrival" },
      { text:"The child waves.", action:"wave", mood:"happy", shotCamera:"lead close" },
      { text:"His father smiles.", action:"stand", reply:"smile", reaction:"happy", shotCamera:"partner close" },
    ].map(s => ({ place:"lobby", other:"Orange hat", child:"lead", speaker:"narrator",
                  reply:"stand", reaction:"curious", mood:"curious", ...s })))
  : parse(by("idea").value, false);
reset();
if (v3) layout();
message("Local studio ready · Save edits before replacing the timeline.");
const capabilitiesReady = fetch("/capabilities")
  .then((r) => r.json())
  .then((d) => {
    by("voice").options[1].disabled = !d.neural;
    if (!v3 && d.neural) by("voice").value = "neural";
    by("devices").textContent =
      (d.neural
        ? "Piper installed"
        : "Piper unavailable · using system voice") +
      " / " +
      (d.sync ? "Rhubarb lip sync" : "Amplitude mouth animation");
    if (v3) {
      by("voice").querySelector("[value=kokoro]").disabled = !d.kokoro;
      const preferred = savedVoice() || (d.kokoro ? "kokoro" : d.neural ? "neural" : "en");
      if (!voiceChosen && [...by("voice").options].some(o => o.value === preferred)) {
        by("voice").value = preferred;
        if (preferred === "kokoro" && !d.kokoro)
          message("Saved Kokoro voice unavailable. Run bash setup-v3.sh or explicitly select another voice.");
      }
      by("devices").textContent =
        (!d.mixer
          ? "Run bash setup-v3.sh for the mixer or use V2."
          : d.kokoro
            ? "Kokoro available"
            : "For One Call Back voices, run bash setup-v3.sh and restart") +
        " / " +
        (d.sync ? "Rhubarb" : "Audio-based mouth timing") +
        " / 48 kHz stereo";
    }
  }).catch(() => {
    if (v3) by("devices").textContent = "Could not check local voices. Restart the studio if audio fails.";
  });
if (v3) {
  by("poster").onclick = () => {
    halt();
    let previous = c,
      p = createPoster();
    c = p.getContext("2d");
    try {
      let s = scenes[index];
      if(s.imageScene){
        const oldCaptions=by("captions").checked,oldFrame=frame;
        c=previous;
        try{
          by("captions").checked=false;
          const k=Math.floor(times[index].frames*.5);
          framed(s,k,times[index],index);
          const ctx=p.getContext("2d"),scale=Math.max(p.width/cv.width,p.height/cv.height);
          ctx.drawImage(cv,(p.width-cv.width*scale)/2,(p.height-cv.height*scale)/2,cv.width*scale,cv.height*scale);
        }finally{by("captions").checked=oldCaptions;paint(oldFrame);}
        p.toBlob(b=>save(b,"thumbnail.png"));
        return;
      }
      let heading = by("title").value.trim().toUpperCase() || "WHAT IF?";
      let g = c.createLinearGradient(0, 0, 1280, 720);
      g.addColorStop(0, "#101530");
      g.addColorStop(1, "#5158b3");
      rect(0, 0, 1280, 720, 0, g);
      for (let j = 0; j < 22; j++) {
        let a = (j * PI) / 11;
        shape(
          [
            945,
            346,
            945 + 1200 * cos(a),
            346 + 1200 * sin(a),
            945 + 1200 * cos(a + 0.088),
            346 + 1200 * sin(a + 0.088),
          ],
          "#ffffff12",
          null,
        );
      }
      halo(945, 346, 460, "#72ffe1");
      pose(930, 1038, -0.08, () => {
        c.scale(2.65, 2.65);
        actor(people.indexOf(s.person), "gasp", 0.25, 0.3, "shocked", "D");
      });
      let lines = [""];
      for (let w of heading.split(/\s+/)) {
        let k = lines.length - 1;
        if ((lines[k] + " " + w).length > 13 && lines[k]) lines.push(w);
        else lines[k] = (lines[k] + " " + w).trim();
      }
      let h = Math.min(106, 552 / lines.length);
      lines.forEach((v, i) =>
        type(
          v,
          347,
          394 + (i - (lines.length - 1) / 2) * h,
          Math.min(h * 0.9, 850 / v.length),
          i === lines.length - 1 ? G : W,
          10,
        ),
      );
      p.toBlob((b) => save(b, "thumbnail.png"));
    } finally {
      c = previous;
    }
  };
  function createPoster() {
    let p = document.createElement("canvas");
    p.width = 1280;
    p.height = 720;
    return p;
  }
  by("pack").onclick = () =>
    work(async () => {
      await prepare();
      let title = by("title").value.trim();
      let parts = [
          title,
          "",
          scenes
            .slice(0, 2)
            .map((x) => x.text)
            .join(" "),
          "",
          "Chapters",
        ],
        pos = 0,
        last = -9999;
      scenes.forEach((s, i) => {
        if (pos - last >= 30 * 20 && total() - pos >= 300) {
          parts.push(
            clock(pos) + " " + s.text.split(" ").slice(0, 7).join(" "),
          );
          last = pos;
        }
        pos += times[i].frames;
      });
      if (parts.length < 8) parts = parts.slice(0, 3);
      parts.push("", "#WhatIf #Animation #ShortStory");
      save(
        new Blob([parts.join("\n")], { type: "text/plain" }),
        "youtube-draft.txt",
      );
    });
}


// Only render thumbnails on demand. Keep live playback and export independent.
if(v3){
  function board12(){
    if(busy||playing)return;
    const scene=scenes[index],brief=scene.brief,info=times[index];
    const list=by("beats12");
    list.replaceChildren();
    if(!brief||brief.manual){
      list.textContent="Disable manual controls to preview automatic cuts.";
      return;
    }
    const spans=spans12(brief,info.frames);
    const offset=times.slice(0,index).reduce((n,t)=>n+t.frames,0);
    const oldFrame=frame;
    try{
      brief.cuts.forEach((cut,i)=>{
        const {start,stop}=spans[i];
        const k=Math.min(info.frames-1,Math.floor((start+stop)/2));
        const card=document.createElement("article");
        const jump=document.createElement("button");
        const thumb=document.createElement("canvas");
        thumb.width=cv.width>cv.height?316:102;
        thumb.height=180;
        framed(scene,k,info,index);
        thumb.getContext("2d").drawImage(cv,0,0,thumb.width,thumb.height);
        jump.textContent=(i+1)+" · "+(cut.cutaway||cut.action)+" · "+((stop-start)/30).toFixed(1)+" s";
        jump.prepend(thumb);
        jump.onclick=()=>{if(!busy){halt();paint(offset+k);}};
        card.append(jump);
        function field(label,key,options,current){
          const row=document.createElement("label"),select=document.createElement("select");
          row.textContent=label;
          for(const value of options)select.add(new Option(String(value),String(value)));
          select.value=String(current);
          select.onchange=()=>{
            if(busy||playing)return;
            document.dispatchEvent(new Event("studio-edit"));
            cut[key]=key==="weight"?Number(select.value):select.value;
            if(key==="shadowMove"){
              cut.shadowStill=select.value==="stand";
              cut.shadowChase=select.value==="run";
              cut.shadowWhisper=select.value==="talk";
              if(select.value!=="push")cut.shadowRescue=false;
              if(select.value==="off")delete cut.shadowMove;
            }
            if(!i&&key==="camera")scene.camera=cut.camera;
            reset(index);reviewShots();board12();
          };
          row.append(select);card.append(row);
        }
        if(!cut.cutaway){
          field("Camera","camera",angles,cut.camera||scene.camera);
          field("Shadow","shadowMove",["off","stand","wave","point","walk","run","jump","kneel","nod","dance","talk","laugh","push"],cut.shadowMove||"off");
          field("Expression","mood",moods,cut.mood||scene.mood);
        }
        field("Time share","weight",[1,2,3,4],cut.weight||1);
        list.append(card);
      });
    }finally{paint(oldFrame);}
  }
  by("board12").onclick=board12;
  by("rebuild12").onclick=()=>{
    if(busy||playing||!scenes[index]?.brief)return;
    const copy=structuredClone(scenes.slice(0,index+1));
    const current=copy[index];
    current.brief.manual=false;
    current.other="none";
    current.visualNote="";
    delete current.brief.handoff;
    delete current.brief.carried;
    sceneDirections(copy);
    document.dispatchEvent(new Event("studio-edit"));
    scenes[index]=current;
    reset(index);reviewShots();board12();
    message("Replanned this scene from its directions with the built-in director. Undo restores your edits.");
  };
}
