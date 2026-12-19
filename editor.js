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
function options() {
  Object.entries(choices).forEach(([k, values], i) => {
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
      if (k === "action" || k === "person") rail();
      paint(frame);
    };
  });
}
function rail() {
  by("rail").replaceChildren();
  scenes.forEach((s, j) => {
    let b = document.createElement("button");
    b.textContent = j + 1 + " · " + s.action;
    b.onclick = () => select(j);
    by("rail").append(b);
  });
  focusShot();
}
function focusShot() {
  let s = scenes[index];
  by("number").textContent = "Shot " + (index + 1) + " / " + scenes.length;
  by("words").value = s.text;
  for (let k in choices) by(k).value = s[k];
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
  Math.floor(f / 1440) + ":" + String(Math.floor(f / 24) % 60).padStart(2, "0");
function paint(f) {
  frame = Math.max(0, Math.min(f, total() - 1));
  let j = 0,
    k = frame;
  while (j < times.length - 1 && k >= times[j].frames) k -= times[j++].frames;
  if (index !== j) {
    index = j;
    focusShot();
  }
  shot(scenes[j], k, times[j]);
  by("seek").value = frame;
  by("time").textContent = clock(frame) + " / " + clock(total());
}
function select(i) {
  halt();
  index = Math.max(0, Math.min(scenes.length - 1, i));
  focusShot();
  paint(times.slice(0, index).reduce((x, s) => x + s.frames, 0));
}
function reset(i = 0) {
  halt();
  if (audio) URL.revokeObjectURL(audio.src);
  audio = null;
  times = scenes.map((s) => ({
    frames: Math.max(48, Math.ceil(s.text.length * 1.8)),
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
  const parts = script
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
      if (action) found = true;
      if (!action && !script && /^(they|he|she|a|the)$/.test(str)) return null;
      if (!other || other === "none")
        if (
          ["handshake", "high five", "pass", "hug", "help up"].includes(action)
        )
          other = "Asha";
      return scene(
        {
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
      "Include an action like run, jump, wave or fight. Use AI mode for other ideas.",
    );
  return result;
}
const hints = {
  offline:
    "English keywords · separate actions with commas. Mention a cast member to bring them into the scene.",
  ai: "Local Ollama writes a short episode from your idea.",
  episode:
    "Local Ollama writes eight connected chapters. Allow time for model inference.",
  sample: "A complete 48-shot story. No language model needed.",
  script: "Paste one spoken line per shot. Up to 120 shots.",
};
by("mode").onchange = () => {
  let m = by("mode").value;
  by("idea").hidden = m === "sample";
  by("hint").textContent = hints[m];
  by("long").checked = ["sample", "episode"].includes(m);
};
async function plan() {
  let m = by("mode").value,
    topic = by("idea").value.trim(),
    arr;
  if ((m === "episode" || m === "ai") && topic.length > 500)
    throw Error(
      "Keep the AI idea under 500 characters. Use script mode for longer input.",
    );
  if (!topic && m !== "sample") throw Error("Write your idea first.");
  message("Preparing storyboard…");
  if (m === "sample") arr = example(await (await fetch("/episode.txt")).text());
  else if (m === "ai" || m === "episode") {
    message("Writing scenes with Ollama. This may take several minutes.");
    arr = (
      await api("plan", {
        topic,
        model: by("model").value,
        long: m === "episode",
        voice: by("voice").value,
        places: places.join(", "),
        actions: choices.action.join(", "),
      })
    ).map((s, i) => scene({ ...s, other: i % 3 ? "Asha" : "none" }, i));
  } else arr = parse(topic, m === "script");
  if (!arr.length || arr.length > 120)
    throw Error("Choose between 1 and 120 shots.");
  scenes = arr;
  reset();
  message(arr.length + " shots ready · Play to time narration.");
}
async function prepare() {
  if (audio) return;
  message(
    "Generating speech and mouth shapes locally. Long episodes may take several minutes.",
  );
  let r = await api("speech", {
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
async function render() {
  await prepare();
  let fps = +by("fps").value;
  await api("begin", fps);
  let batch = [],
    n = total();
  for (let f = 0; f < n; f += 24 / fps) {
    paint(f);
    batch.push(await new Promise((ok) => cv.toBlob(ok, "image/jpeg", 0.91)));
    if (batch.length >= 12 || f + 24 / fps >= n) {
      await api("frames", new Blob(batch));
      batch = [];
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
  save(await api("finish", {}, true), "episode.mp4");
  message("Exported " + clock(n) + " · " + cv.width + " × " + cv.height, 1);
  select(0);
}
by("play").onclick = () =>
  playing
    ? halt()
    : work(async () => {
        await prepare();
        if (frame >= total() - 2) frame = 0;
        audio.currentTime = frame / 24;
        await audio.play();
        playing = true;
        by("play").textContent = "Ⅱ Pause";
        function tick() {
          if (!playing) return;
          paint(Math.floor(audio.currentTime * 24));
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
  if (scenes.length < 120) {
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
by("save").onclick = () =>
  save(
    new Blob([
      JSON.stringify(
        {
          scenes,
          format: by("format").value,
          voice: by("voice").value,
          fps: by("fps").value,
          long: by("long").checked,
          captions: by("captions").checked,
        },
        null,
        2,
      ),
    ]),
    "episode.json",
  );
by("open").onclick = () => by("file").click();
by("file").onchange = (e) =>
  work(async () => {
    let v = JSON.parse(await e.target.files[0].text());
    e.target.value = "";
    if (!Array.isArray(v.scenes) || !v.scenes.length || v.scenes.length > 120)
      throw Error("Invalid storyboard");
    scenes = v.scenes.map(scene);
    for (let k of ["format", "voice", "fps"])
      if ([...by(k).options].some((o) => o.value === v[k] && !o.disabled))
        by(k).value = v[k];
    by("long").checked = !!v.long;
    by("captions").checked = v.captions !== false;
    reset();
    layout();
  });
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
      c.font = "24px sans-serif";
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
scenes = parse(by("idea").value, false);
reset();
message("Local studio ready · Save edits before replacing the timeline.");
fetch("/capabilities")
  .then((r) => r.json())
  .then((d) => {
    by("voice").options[1].disabled = !d.neural;
    if (d.neural) by("voice").value = "neural";
    by("devices").textContent =
      (d.neural
        ? "Piper installed"
        : "Piper unavailable · using system voice") +
      " / " +
      (d.sync ? "Rhubarb lip sync" : "Amplitude mouth animation");
  });
