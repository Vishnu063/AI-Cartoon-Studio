const N = "#0c122c",
  G = "#ffd692",
  W = "#fff8df",
  M = "#66ffe1",
  R = "#ff6359";
const clamp = (x) => Math.max(0, Math.min(1, x)),
  ease = (x) => clamp(x) ** 2 * (3 - 2 * clamp(x)),
  rand = (n) => Math.abs(sin(n * 12.789) * 4351) % 1;
function type(str, x, y, size, col = W, stroke = 0) {
  c.textAlign = "center";
  c.font = "bold " + size + "px system-ui";
  c.fillStyle = col;
  c.lineJoin = "round";
  if (stroke) {
    c.strokeStyle = N;
    c.lineWidth = stroke;
    c.strokeText(str, x, y);
  }
  c.fillText(str, x, y);
}
function grad(y, h, ...colors) {
  let g = c.createLinearGradient(0, y, 0, y + h);
  colors.forEach((k, i) => g.addColorStop(i / (colors.length - 1), k));
  return g;
}
function halo(x, y, r, col) {
  let g = c.createRadialGradient(x, y, 0, x, y, r);
  g.addColorStop(0, col + "80");
  g.addColorStop(1, col + "00");
  dot(x, y, r, g);
}
function led(x, y, w, h, f) {
  c.save();
  c.shadowColor = f;
  c.shadowBlur = 16;
  rect(x, y, w, h, h / 3, f);
  c.restore();
}
function sky(warm, t, shift = 0) {
  rect(
    -400,
    -300,
    2200,
    1400,
    0,
    grad(
      -50,
      610,
      N,
      warm ? "#44396f" : "#263778",
      warm ? "#e58076" : "#498ac6",
    ),
  );
  for (let k = 0; k < 104; k++)
    dot(
      rand(k) * 1610 - 150,
      rand(k + 44) * 403,
      0.65 + rand(k + 11) * 1.5,
      "#faf2d1bb",
    );
  for (let k = 0; k < 7; k++)
    star(50 + 182 * k, 38 + rand(k) * 235, 2 + 2 * sin(t * 2 + k), W);
  halo(1006, 139, 174, "#ffd0ac");
  dot(1006, 139, 51, "#fff0cc");
  for (let layer = 0; layer < 2; layer++) {
    for (let j = -4; j < 26; j++) {
      let x = j * 68 + layer * 19 + shift * (layer + 1),
        y = 220 + rand(j + layer * 28) * 180 + layer * 103;
      rect(x, y, 69, 460, 0, layer ? "#1c254b" : warm ? "#684775" : "#354885");
      if (j % 4 === 0) {
        line(x + 38, y, x + 38, y - 37, 2, "#172346");
        dot(x + 38, y - 38, 3, R);
      }
      for (let k = 0; k < 12; k++) {
        let q = rand(j * 54 + k + layer);
        if (q > 0.47)
          rect(
            x + 9 + (k % 3) * 19,
            y + 11 + Math.floor(k / 3) * 23,
            9,
            11,
            1,
            q > 0.84 ? "#ffce86" : "#7990b7",
          );
      }
    }
  }
}
function floor(y, warm = false) {
  rect(
    -250,
    y,
    1900,
    500,
    0,
    grad(y, 310, warm ? "#69455c" : "#394f7a", "#101831"),
  );
  for (let i = -10; i <= 10; i++)
    line(640 + i * 78, y, 640 + i * 218, 850, 2, "#10142780");
  for (let j of [14, 49, 109, 213])
    line(-200, y + j, 1600, y + j, 2, "#0a122b80");
}
function lobby(t, u, entering) {
  sky(true, t, 0);
  rect(-200, -80, 1680, 560, 0, "#80c9fa20");
  for (let x=-160;x<1500;x+=160) {
    line(x, 0, x, 485, 11, "#202946");
    line(x+6, 0, x+6, 485, 2, "#86b5c8");
    shape([x+12,120,x+65,120,x+147,380,x+135,380], "#ffffff10", null);
  }
  floor(470);
  rect(-200,0,1700,84,0,grad(0,84,"#121830","#414058"));
  rect(-200,84,1700,10,0,N);
  for(let x=40;x<1490;x+=205) led(x,57,123,5,"#ffdfae");
  // The entrance is screen left. A warm reception desk anchors the right.
  for (const x of [22,478,1025,1332]) {
    rect(x-23,90,46,385,3,"#263450");
    rect(x-16,94,27,375,0,grad(90,380,"#c39371","#72525c"));
    led(x+10,98,3,367,"#ffdb98");
  }
  const open = entering ? ease(u*5)*(1-ease((u-0.58)*3)) : 0;
  for (const d of [-1,1]) {
    const x=250+d*113*open+(d<0?-124:0);
    rect(x,153,124,316,0,"#86cced26");
    for (const dx of [0,124]) line(x+dx,154,x+dx,470,7,"#243551");
    rect(x,313,124,14,0,"#ffffff66");
    rect(x+(d<0?105:13),335,7,52,4,"#ffda9c");
  }
  rect(116,119,268,40,6,N);
  type("◆   L O B B Y   ◆",250,146,19,W);
  for (let x of [594,785,965]) {
    line(x,91,x,146,3,N);
    halo(x,162,78,"#ffaf64");dot(x,162,16,"#ffe6b8");
    oval(x,149,19,7,"#99674a");
  }
  rect(885,353,615,138,10,grad(354,142,"#a9674c","#38253e"));
  for (let x=898;x<1430;x+=19) line(x,366,x,485,5,"#452c4099");
  rect(871,332,620,24,7,"#121b35");
  led(887,355,562,4,"#ffc68e");
  rect(1123,246,119,76,8,N);rect(1174,318,18,18,0,N);
  dot(1181,281,7,"#8fd5d8");
  for (const px of [60,1295]) {
    oval(px,489,58,12,"#08133070");
    for (let j=-2;j<=2;j++) pose(px,424,j*.42,()=>{
      line(0,0,0,-68,4,"#265b59");
      oval(0,-74,14,56,j%2?"#288577":"#48b696");
    });
    path("M"+(px-32)+" 417 h64 l-9 67 h-46 Z","#ce7959",N,4);
  }
}
function station(t, u, train = false) {
  sky(false, t, -15 * u);
  rect(-100, 433, 1600, 78, 0, N);
  line(-100, 450, 1500, 450, 5, "#98b2d2");
  for (let x = 0; x < 1500; x += 221) {
    line(x, 157, x, 440, 11, N);
    line(x - 40, 200, x + 30, 200, 6, N);
  }
  line(-50, 172, 1600, 172, 4, N);
  if (train)
    pose(1750 * u * u - 790, 0, 0, () => {
      rect(
        -980,
        215,
        1950,
        244,
        42,
        grad(217, 242, "#91acd1", "#647195", "#183459"),
      );
      rect(-980, 360, 1944, 21, 0, "#ff8467");
      for (let j = -6; j < 6; j++) {
        let x = j * 155;
        rect(x, 245, 136, 94, 12, N);
        rect(x + 7, 252, 122, 78, 8, grad(252, 78, "#fff1b4", "#f9b678"));
        line(x + 65, 252, x + 65, 330, 4, N);
      }
      led(-972, 388, 29, 14, R);
    });
  floor(470);
  rect(-90, 477, 1580, 13, 1, G);
  for (let j = -1; j < 26; j++) rect(j * 58, 495, 36, 5, 1, "#ffab59");
  rect(-180, -90, 1730, 187, 0, N);
  rect(-160, 90, 1700, 14, 0, "#35537e");
  for (let x of [101, 1167]) {
    rect(x, 0, 36, 540, 2, "#182748");
    rect(x + 3, 0, 7, 524, 1, "#365780");
    line(x + 20, 214, x + (x < 400 ? 133 : -97), 97, 16, "#182748");
  }
  for (let x of [205, 815]) {
    led(x, 65, 250, 9, "#a9f5ff");
    shape([x, 82, x + 250, 82, x + 406, 610, x - 156, 610], "#97f8ff0c", null);
  }
  rect(180, 103, 347, 74, 9, "#10172b");
  type("11:59   •   LAST TRAIN", 354, 149, 23, G);
  for (let j = 0; j < 35; j++) {
    let x = (rand(j) * 1500 + 12 * t) % 1370,
      y = (rand(80 + j) * 580 + 8 * t) % 580;
    dot(x, y, 1.9, "#cdfcff6b");
  }
}
function receiver(x, y, angle, z = 1) {
  pose(x, y, angle, () => {
  c.scale(z, z);
    path(
      "M-10 -51 Q-35 -35 -27 26 Q-26 53 -7 59 L14 51 L10 28 L-6 31 Q-13 3 -5 -26 L11 -23 L17 -45Z",
      "#192840",
      N,
      4,
    );
    line(-16, -39, -19, 10, 4, "#506282");
    line(12, -43, 8, -27, 6, M);
    line(10, 31, 13, 48, 6, M);
  });
}
function booth(x, t, on = true) {
  pose(x, 0, 0, () => {
    oval(0, 570, 220, 21, "#070f2980");
    rect(-165, 122, 330, 445, 4, "#551f42");
    rect(
      -139,
      143,
      278,
      395,
      4,
      grad(145, 400, "#ffb379", "#b65448", "#7c3046"),
    );
    for (let d of [-1, 1]) {
      rect(d * 149 - 15, 91, 32, 481, 5, "#eb514b");
      rect(d * 149 - 7, 95, 6, 463, 0, "#ff9172");
    }
    rect(-184, 72, 368, 83, 14, "#b12038");
    led(-164, 89, 328, 49, W);
    type("T E L E P H O N E", 0, 122, 24, N);
    rect(-96, 197, 192, 251, 16, N);
    rect(-89, 203, 178, 228, 13, "#32455b");
    rect(-58, 228, 136, 54, 6, N);
    type(on ? "01 : 00" : "•••", 8, 261, 23, M);
    for (let i = 0; i < 12; i++)
      rect(
        -29 + (i % 3) * 34,
        299 + Math.floor(i / 3) * 28,
        25,
        20,
        5,
        "#ccd7de",
      );
    if (on) {
      receiver(-74, 326 + 2 * sin(t * 45), 0.08, 1.15);
      halo(0, 317, 210, "#ffa54a");
      for (let d of [-1, 1])
        for (let k = -1; k <= 1; k++)
          line(
            180 * d,
            289 + k * 20,
            (207 + 7 * sin(t * 32)) * d,
            289 + k * 38,
            8,
            G,
          );
    }
    rect(-166, 553, 334, 22, 4, "#b72e40");
  });
}
function roof(t, u) {
  sky(true, t, 10 * u);
  for (let k = 0; k < 24; k++) line(-35 + 64 * k, 398, -35 + 64 * k, 533, 7, N);
  line(-120, 393, 1440, 393, 11, N);
  floor(520, true);
  for (let j = -1; j < 12; j++) {
    let x = j * 132,
      y = 113 + 57 * sin((PI * x) / 1280);
    line(x, y, x + 132, 113 + 57 * sin((PI * (x + 132)) / 1280), 3, N);
    line(x, y, x, y + 15, 4, N);
    halo(x, y + 22, 46, "#ff9953");
    dot(x, y + 22, 8, "#ffe6a2");
  }
}
function telescope(x, y, rot, z = 1) {
  pose(x, y, 0, () => {
    c.scale(z, z);
    for (let d of [-1, 0, 1]) {
      line(0, 0, d * 89, 170, 14, N);
      line(0, 0, d * 89, 154, 6, "#e59c65");
    }
    pose(0, 0, rot, () => {
      rect(-85, -14, 58, 26, 4, N);
      rect(-58, -28, 176, 56, 11, N);
      rect(
        -52,
        -22,
        162,
        44,
        7,
        grad(-22, 45, "#fff7dd", "#ec9850", "#a54a34"),
      );
      rect(91, -33, 34, 66, 6, N);
      rect(104, -32, 8, 64, 3, M);
      rect(-85, -22, 16, 44, 4, "#222037");
    });
    dot(0, 14, 22, N);
    dot(0, 14, 10, brass);
  });
}
function tower(t) {
  for (let d of [-1, 1]) {
    line(719 + d * 65, 300, 719 + d * 100, 620, 16, N);
    line(719 + d * 68, 392, 719 - d * 86, 568, 8, N);
  }
  rect(608, 244, 222, 143, 13, "#192142");
  shape([587, 245, 720, 191, 850, 245], N);
  for (let i = 0; i < 5; i++) rect(618 + 42 * i, 256, 5, 119, 0, "#303c65");
  line(720, 190, 720, 159, 5, N);
  dot(720, 158, 5, R);
  halo(720, 158, 24, "#ff5959");
}
function bridge(t, u) {
  sky(false, t);
  rect(-100, 435, 1600, 400, 0, grad(435, 300, "#264674", N));
  for (let i = 0; i < 68; i++) {
    let x = rand(i) * 1300 + 6 * sin(i + t * 2);
    line(x, 448 + i * 4, x + rand(i + 1) * 68, 448 + i * 4, 3, "#ffcd8566");
  }
  for (let x of [247, 996]) {
    rect(x, 220, 29, 362, 4, N);
    led(x, 208, 27, 12, R);
  }
  for (let j = -1; j < 2; j++)
    for (let i = 0; i < 30; i++) {
      let x = j * 749 + 262 + i * 25,
        y = 222 + 131 * sin((PI * i) / 30);
      line(x, y, x + 25, 222 + 131 * sin((PI * (i + 1)) / 30), 6, N);
      line(x, y, x, 387, 2, N);
      dot(x, 380, 4, G);
    }
  rect(-100, 391, 1540, 39, 0, N);
  pose(80 + 990 * u, 363, 0, () => {
    rect(-64, -15, 122, 36, 12, "#c95046");
    rect(-37, -37, 69, 36, 13, "#ba473f");
    rect(-26, -30, 49, 14, 5, N);
    for (let d of [-1, 1]) dot(d * 38, 20, 12, N);
    halo(57, 0, 55, "#ffedbf");
    dot(55, 0, 7, W);
  });
}
const sets = [
  "platform",
  "phone booth",
  "observatory",
  "water tower",
  "crossing",
  "lobby",
  "world", "deck", "reef", "beacon", "island", "cabin",
  ...places,
];
const angles = [
  "auto",
  "wide",
  "push",
  "track",
  "close",
  "reverse",
  "pull",
  "low",
  "two shot",
  "speaker",
  "over shoulder",
  "object",
  "bird view",
  "dolly left",
  "dolly right",
  "reveal",
  "impact",
  "drift",
  "counter",
  "tilt up",
  "portrait",
  "slow zoom",
  "arrival",
  "lead close",
  "partner close",
];
const props = [
  "none", "watch press","watch face","watch light","detail traffic","detail flock","detail drops","detail clock",
  "radio", "compass", "needle", "chart", "ship", "light",
  "receiver",
  "telescope",
  "scope view",
  "turn telescope",
  "telescope left",
  "dial",
  "timer",
  "incoming",
  "meteor",
  "train",
  "bridge",
  "book",
  "ball",
  "held cup","held hammer","held book","partner ball","desk phone","lead screen","partner screen",
  "watch",
  "phone",
  "photo",
  "wheel",
  "spark",
  "sword",
];
const fxlist = [

  "none",
  "knock","latch","squelch",
  "ring",
  "chime",
  "keys",
  "whoosh",
  "impact",
  "footsteps",
  "clock",
  "phone",
];
const casting = [
  "Narrator",
  "Young",
  "Parent",
  "Bright",
  "Guide",
  "Warm",
  "Deep",
  "Calm",
];
function enrich(s, i) {
  let base = scene(s, i);
  for (let key in choices)
    if (choices[key].includes(s[key])) base[key] = s[key];
    else if (!choices[key].includes(base[key])) base[key] = choices[key][0];
  for(const [key,def,min,max] of [["hold",0,0,8],["volume",100,0,150],["zoom",100,100,170],["music",100,0,150],["fxGain",100,0,150],["zoomEnd",0,0,170],["offset",0,-240,240]]) {
    base[key]=Number.isFinite(s[key])?Math.min(max,Math.max(min,s[key])):def;
  }
  for(const k of ["castX","castY","artX","artY","castScale","objectScale"])if(Number.isFinite(s[k]))base[k]=s[k];
  if(typeof s.overlay==="string")base.overlay=s.overlay;
  if(s.imageScene)base.imageScene=cleanImageScene15(s.imageScene);
  base.keys=cleanKeys(s.keys);
  for(const key of ["voiceDelay","effectDelay"])base[key]=Math.min(3,Math.max(0,Number(s[key])||0));
  if(s.brief && Array.isArray(s.brief.cuts) && s.brief.cuts.length && s.brief.cuts.length<=32)
    base.brief=structuredClone(s.brief);
  base.afterSign=!!s.afterSign;
  base.door=!!s.door;
  for(const key of ["direction","visualNote","artPrompt"])base[key]=typeof s[key]==="string"?s[key].slice(0,700):"";
  base.setting = String(s.setting || "").slice(0,100);
  base.card = String(s.card || "").slice(0, 32);
  return base;
}
function direct(raw) {
  let place = "platform",
    other = "Orange hat",
    lead = by("leadCast").value,
    reversed = false,
    pending = false,
    child = "none",
    active = "none";
  if (lead === other) other = "Blue cap";
  return raw.map((o, i) => {
    if (o.v5) return enrich({ ...o, person: o.person||lead, other:o.action==="trio"?"Dark hoodie":o.other ? (lead === "Orange hat" ? "Sea scout" : "Orange hat") : "none", call:o.call||"none", crowd:"0", child:o.child||"none", seed:sets.indexOf(o.place)+3 },i);
    let s = { ...o },
      txt = (s.direction || s.text).toLowerCase();
    const label = !s.keepSet && txt.match(/^(kid|child|dad|father|parent|narrator|lead|other):\s*/);
    if (label) {
      s.text = s.text.slice(label[0].length).trim();
      if (!s.text) throw Error("Add dialogue after the speaker label on line " + (i + 1));
      txt = s.text.toLowerCase();
      s.speaker = /dad|father|parent|other/.test(label[1]) ? "other"
        : label[1] === "narrator" ? "narrator" : "lead";
      if (/kid|child/.test(label[1])) s.castVoice = "Bright";
    }
    if (s.child && ["none","lead","other"].includes(s.child)) child = s.child;
    else if (s.castVoice === "Bright" && ["lead","other"].includes(s.speaker)) child = s.speaker;
    if (label && label[1] === "lead") child = "none";
    if ((s.person === "Hero" && !txt.includes("hero")) || !s.person)
      s.person = lead;
    if (s.other === s.person && s.other === "Orange hat") s.other = "Blue cap";
    if (s.other && s.other !== "none") other = s.other;
    let prop = props.slice(1).find((k) => txt.includes(k)) || "none";
    const owner = s.speaker === "other" || /\b(dad|father|parent)\s+(picks|answers|holds|calls)/.test(txt) ? "other" : "lead";
    const before = active;
    const ringing = /\b(incoming call|(?:phone|mobile|booth) (?:is )?(?:rings|ringing|lights up))/.test(txt);
    const pickup = /\b(pick(s|ed)? up|answer(s|ed)?|hold(s|ing)?|calls?|calling|phone call)\b/.test(txt);
    if (/\b(hang(s|ing)? up|hung up|puts? down|line goes dead|call ends?|disconnects?)\b/.test(txt)) {
      active = "none";
      prop = "none";
      pending = false;
    } else if (pickup && !ringing && (/\b(receiver|phone|mobile|smartphone|calls?|calling)\b/.test(txt) || pending || before !== "none")) {
      pending = false;
      const handset = /receiver|landline|booth/.test(txt) ||
        (place === "phone booth" && !/mobile|smartphone/.test(txt));
      active = owner + (handset ? " receiver" : " mobile");
      prop = handset ? "receiver" : "none";
    } else if (ringing) {
      pending = true;
      active = "none";
      prop = txt.includes("booth") ? "none" : "incoming";
    }
    if (choices.call.includes(s.call) && s.call !== "auto") active = s.call;
    if (active !== "none") pending = false;
    if (/booth.*ring/.test(txt)) prop = "none";
    if (/shooting star/.test(txt)) prop = "meteor";
    if (/cross.*bridge/.test(txt)) prop = "bridge";
    if (/booth/.test(txt)) place = "phone booth";
    else if (/station|platform|train/.test(txt)) place = "platform";
    else if (/rooftop|telescope/.test(txt)) place = "observatory";
    else if (/water tower/.test(txt)) place = "water tower";
    else if (/bridge/.test(txt)) place = "crossing";
    else if ((s.place && s.place !== "forest") || txt.includes("forest"))
      place = s.place;
    if (choices.prop.includes(s.prop)) prop = s.prop;
    if (s.keepSet && sets.includes(s.place)) place = s.place;
    if (/\b(?:building|lobby|skyscraper)\b/.test(txt) && !/server|basement/.test(txt) &&
        (place === "tower" || !s.keepSet)) place = "lobby";
    if (["turn telescope", "telescope left"].includes(prop)) place = "observatory";
    if (/\bturn(?:s|ing)?\b.*\btelescope\b/.test(txt) || prop === "turn telescope") {
      prop = "turn telescope";
      reversed = true;
    } else if (prop === "telescope" && reversed) prop = "telescope left";
    if (reversed && /look.*water tower/.test(txt) && prop !== "meteor") prop = "scope view";
    if (prop === "incoming") pending = true;
    if (prop === "scope view") place = "water tower";
    if (active !== "none" && prop === "phone") prop = "none";
    if (prop === "receiver" && active === "none" && !s.call) active = "lead receiver";
    const effect = ringing || /rings|ringing/.test(txt)
      ? "ring"
      : /run|sprint/.test(txt)
        ? "footsteps"
        : /jump|fly/.test(txt)
          ? "whoosh"
          : /smash|crash|fight/.test(txt)
            ? "impact"
            : /magic|star/.test(txt)
              ? "chime"
              : "none";
    let who = ["lead", "other", "narrator"].includes(s.speaker)
      ? s.speaker
      : "narrator";
    return enrich(
      {
        ...s,
        place,
        other: who === "other" || active.startsWith("other ") || (before.startsWith("other ") && active === "none") ? other : s.other || "none",
        call: active === "none" && before !== "none" && /hangs? up|hung up|line goes dead/.test(txt)
          ? before : active,
        handsetMotion: active === "none" && before !== "none" ? "lower"
          : active !== "none" && active !== before ? "raise" : "hold",
        speaker: who,
        child: s.child || child,
        castVoice:
          choices.castVoice.includes(s.castVoice) ? s.castVoice :
          who === "lead" ? "Young" : who === "other" ? "Parent" : "Narrator",
        prop,
        card: s.card || "",
        delivery: s.delivery || (/!$/.test(txt) ? "urgent" : "natural"),
        camera: choices.camera.includes(o.shotCamera) ? o.shotCamera : "auto",
        effect,
        crowd: /crowd|busy|passengers/.test(txt) ? "8" : "0",
        pause: /[?!]$/.test(txt) ? "hold" : "normal",
        transition: i % 4 === 0 ? "fade" : "cut",
        seed: sets.indexOf(place) + 3,
      },
      i,
    );
  });
}
let poseTransforms={};
function framed(s, k, info, num) {
  if(s.imageScene){poseTransforms={};return drawImageScene15(s,k,info);}
  const original={k,info};
  const polished=by("comic14")?.checked;
  if(s.brief?.cuts?.length && !s.brief.manual)({s,k,info}=sceneBeat(s,k,info));
  const shadow=s.shadowMove&&actions[s.shadowMove]&&!s.cutaway&&s.fx!=="end";
  if(shadow){
    s={...s,camera:s.camera==="track"?"push":s.camera};
  }
  poseTransforms={};
  const heldFrame=s.idle==="hold frame";
  const visualFrame=heldFrame?Math.floor(info.frames/2):k;
  let tall = cv.height > cv.width,
    w = tall ? 405 : 1280,
    t = visualFrame / 30,
    u = visualFrame / info.frames,
    n = ease(u),
    duo = s.other !== "none",
    fight = s.action === "fight",
    prop = s.prop,
    call = !s.call || s.call === "auto"
      ? (prop === "receiver" ? "lead receiver" : "none") : s.call,
    insert = !!s.cutaway || (avenue(s)&&prop.startsWith("detail ")) || ["watch face","watch light","watch press","ship","light","chart","needle","scope view", "turn telescope", "incoming", "timer", "dial", "meteor", "bridge"].includes(prop);
  if(s.action==="trio")duo=true;
  const throwing = duo && ["throw ball","throw back"].includes(s.action);
  const desk = tablePose(s.action,s.prop,u);
  const touching=duo&&["give phone","return phone","handshake","high five","hug"].includes(s.action);
  const screen=["lead screen","partner screen"].includes(prop);
  let angle = duo && (touching || throwing || ["pass","return"].includes(s.action)) ? "two shot" : s.camera;
  if (angle === "auto")
    angle = insert
      ? "object"
      : duo && s.speaker !== "narrator"
        ? "speaker"
        : s.crowd !== "0"
          ? "wide"
          : /run|walk|sprint/.test(s.action)
            ? "track"
            : s.mood === "shocked"
              ? "impact"
              : "wide";
  let z =
    {
      push: 1 + 0.19 * n,
      pull: 1.19 - 0.19 * n,
      close: 1.41,
      portrait: 1.55,
      speaker: 1.5,
      "over shoulder": 1.31,
      low: 1.13,
      impact: 1 + 0.24 * ease(u * 7),
      reveal: 1.42 - 0.42 * n,
      "slow zoom": 1 + 0.09 * n,
    }[angle] || 1.02;
  let dx =
    {
      track: 150 * (0.5 - u),
      "dolly left": 100 * (n - 0.5),
      "dolly right": 100 * (0.5 - n),
      drift: 30 * sin(u * PI),
      counter: 100 * (u - 0.5),
    }[angle] || 0;
  let dy =
    angle === "tilt up"
      ? 70 * (n - 0.5)
      : angle === "bird view"
        ? -54
        : angle === "low"
          ? 39
          : 0;
  if (tall) {
    dx *= 0.27;
    z = Math.min(z, duo ? 1.07 : 1.15);
  }
  if (angle === "speaker" && duo && !tall)
    dx = s.speaker === "other" ? -145 : 145;
  if (angle === "object") {
    z = 1.37;
    dx = prop === "telescope" ? -147 : 0;
    dy = 26;
  }
  if (angle === "two shot") z = 1.08;
  // Lead moving subjects and avoid a sudden change in zoom at mid-shot.
  if(angle==="track"&&!duo&&!insert){
    const facing=s.view==="left"?-1:1;
    dx=dx*.7-facing*(tall?9:26);
    z=Math.max(z,tall?1.04:1.15);
  }
  if(touching && !tall){
    z=1.18+.20*sin(PI*u)**2;
    dy=-7;
  }
  if (angle === "over shoulder" && duo) dx = s.speaker === "other" ? -108 : 108;
  z = Math.max(
    z,
    w / (1280 - 2 * Math.abs(dx)),
    720 / (720 - 2 * Math.abs(dy)),
  );
  const arrival = angle === "arrival" && duo && !tall;
  const focus = angle === "lead close" ? 1 : angle === "partner close" && duo ? -1 : 0;
  if (arrival) {
    z = 1 + 0.14 * n;
    dx = 36 * n;
    dy = -18 * n;
  }
  if (focus && !insert) {
    // Frame the eyes of the speaking actor, maintaining the left/right axis.
    const small = s.child === (focus === 1 ? "lead" : "other");
    const size = (tall ? (duo ? 0.51 : 0.89) : 1.18) * 0.91;
    const actorScale = size * (small ? 0.8 : 1);
    const headY = 561 - actorScale * (rigNames.includes(focus===1?s.person:s.other)?292:271);
    z = (tall ? 1.43 : 2.35) / actorScale;
    dx = (duo ? (screen?96:195) * size : 0) * focus - (tall ? 0 : 94 * focus / z);
    dy = 360 - headY - 50 / z;
  }
  if(shadow&&!duo&&!s.shadowRescue){
    if(focus){
      z=tall?1.26:2.02;
      dx=tall?0:40;
      dy=tall?0:124;
    }else if(angle==="slow zoom"||angle==="push"){
      z=1.04+(tall?.12:.46)*n;
      dy=tall?0:74*n;
    }
  }
  if (["compass","radio"].includes(prop) && !duo && !tall && angle === "push") {
    z = 1.42 + .24*n; dy = 10; dx = -40;
  }
  if(!duo && !focus && !tall && ["check watch","silence","torch"].includes(s.action) && angle==="push"){
    z=1.62;dy=79;dx=s.action==="torch"?-68:0;
  }
  if(desk && !duo && focus){
    // Keep the entire hand-to-object path visible in close-ups.
    z=tall?1.22:1.82+.09*n; dx=-56; dy=66;
  }
  if(desk && !duo && !focus){dx=-62;dy=14;z=tall?1:1.18+.06*n;}
  if (insert) {
    dx = dy = 0;
    z = 1;
  }
  c.setTransform(cv.width / w, 0, 0, cv.height / 720, 0, 0);
  rect(0, 0, w, 720, 0, N);
  c.save();
  c.translate(w / 2, 360);
  const baseZoom=z;
  const zoom=s.zoom||100;
  z *= (zoom+((s.zoomEnd>=100?s.zoomEnd:zoom)-zoom)*n)/100;
  if(!insert)dx+=(s.offset||0)*(tall?.35:1);
  if(s.place==="world" && s.setting==="dusk roof"){
    const shotZoom=(zoom+((s.zoomEnd>=100?s.zoomEnd:zoom)-zoom)*n)/100;
    c.scale(shotZoom,shotZoom);
    c.translate(-640+(s.offset||0),-360);
    shadowBeat(s,t,u,info,k,tall);
  }else{
  c.scale(z, z);
  c.translate(-640 + dx, -360 + dy);
  const streetRun=avenue(s) && !duo && angle==="track" && ["run","walk","sprint"].includes(s.action)
    ? avenueMotion(s,t,u,tall,(tall?.89:1.18)*(s.castScale||100)/100,info.frames/30) : null;
  if(s.cutaway)drawInsert11(s,t,u,tall);
  else if(["watch press","watch face","watch light"].includes(prop)) watchInsert(s,u,tall);
  else if(s.place==="mall"&&s.setting==="cafe"&&!insert)cafeSet();
  else if(s.place==="home"&&s.setting==="bedroom"&&!insert)bedroomSet(t);
  else if(avenue(s)&&(!insert||prop.startsWith("detail "))) avenueSet(s,t,u,tall,streetRun?.scroll||0);
  else if (["ship","light","chart","needle"].includes(prop)) voyageInsert(prop,t,u,tall);
  else if(s.place==="world"&&s.setting==="aircraft cabin"&&!worldArt.has(s.setting)){
    rect(-300,-200,1880,1130,0,grad(0,720,"#273857","#8698af","#32415c"));
    // One continuous horizon behind all the windows.
    c.save();
    c.beginPath();
    for(let j=0;j<5;j++)c.roundRect(540+(j-2)*330,108,200,271,49);
    c.strokeStyle="#18283c";c.lineWidth=22;c.stroke();
    c.strokeStyle="#a1b6cc";c.lineWidth=9;c.stroke();
    c.clip();
    rect(-140,80,1560,350,0,grad(80,320,"#234570","#859bbc","#f7dbc0"));
    rect(-140,286,1560,120,0,grad(286,120,"#397da2","#144766"));
    for(let i=0;i<19;i++){
      const x=(i*193+1700-original.k*1.6%1700)%1700-200;
      const y=140+rand(i)*125;
      oval(x,y,74,14,"#f1f4ff9c");oval(x+14,y-12,32,22,"#f1f4ff9c");
    }
    shape([718,372,1150,190,1180,191,990,372],"#c3d1dc","#304765",3);
    c.restore();
    rect(-320,430,1950,9,0,"#f6d198");
    rect(-320,520,1950,400,0,grad(520,220,"#192035","#384462"));
  }
  else if (s.place === "world") drawWorld(s, t,u,angle==="track");
  else if (["deck","reef","beacon","island","cabin"].includes(s.place)) voyageSet(s.place,t,u);
  else if (prop === "scope view") {
    const radius = tall ? 190 : 340;
    sky(true, t, 100 * (1 - n));
    pose(-80 + radius * (1 - n), 110 * (1 - n), 0, () => tower(t));
    c.save();
    c.beginPath();
    c.rect(-40, -20, 1360, 770);
    c.arc(640, 333, radius, 0, 2 * PI);
    c.fillStyle = "#050b20ef";
    c.fill("evenodd");
    c.restore();
    for (let sign of [-1, 1]) {
      line(640 + sign * radius * 0.82, 333, 640 + sign * radius * 0.95, 333, 4, W);
      line(640, 333 + sign * radius * 0.82, 640, 333 + sign * radius * 0.95, 4, W);
    }
  } else if (["platform", "phone booth"].includes(s.place))
    station(t, u, prop === "train");
  else if (s.place === "lobby") lobby(t, u, ["walk","run","sprint"].includes(s.action));
  else if (s.place === "observatory") roof(t, u);
  else if (s.place === "water tower" || prop === "meteor") {
    sky(true, t);
    tower(t);
  } else if (s.place === "crossing" || prop === "bridge") bridge(t, u);
  else scenery(s, t, u);
  if (s.place === "phone booth" && prop !== "scope view")
    booth(tall ? 640 : 859, t, !call.endsWith("receiver"));
  if(!insert&&s.brief&&!worldArt.has(s.setting)&&!hasFeature(s,"paused")){
    const weather=s.brief.environment||"";
    const seconds=heldFrame?0:original.k/30;
    if(/sunset|sunrise|golden hour|dawn/i.test(weather)){
      const light=c.createLinearGradient(0,0,1230,470);
      light.addColorStop(0,"#ff97485a");light.addColorStop(.65,"#ffc87c10");light.addColorStop(1,"#47106833");
      rect(-200,-80,1680,930,0,light);
      for(let j=0;j<26;j++)dot(30+rand(j)*1200+16*sin(seconds+j),70+rand(j+90)*400-9*seconds%60,1+j%3,"#fff1ac88");
    }
    if(/lightning|thunderstorm/i.test(weather)){
      const glow=Math.exp(-7*((seconds+2.7)%3.6));
      if(glow>.01){c.save();c.globalAlpha=glow*.43;rect(-200,-90,1700,940,0,"#e6edff");c.restore();}
    }
  }
  if (sets.indexOf(s.place) < 5 && ["rain", "snow"].includes(s.sky))
    for (let j = 0; j < 120; j++) {
      let x = rand(j) * 1550 - 150,
        y = ((j * 191 + t * (s.sky === "rain" ? 555 : 75)) % 760) - 30;
      line(x, y, x - 3, y + (s.sky === "rain" ? 19 : 2), 2, "#dcf3ff95");
    }
  if(!insert&&polished)backdrop14(tall,/night|midnight|dark bedroom/i.test(s.brief?.environment||""));
  if (prop === "turn telescope") {
    const size = tall ? 1.35 : 2.26;
    telescope(640, 389, -0.42 - (PI - 0.84) * ease((u - 0.12) / 0.76), size);
  }
  if (!insert) {
    let extras = Number(s.crowd);
    for (let j = 0; j < extras; j++) {
      let row = j % 2,
        q = (j * 0.618 + s.seed * 0.19 + t * 0.017 * (row ? 1 : -1)) % 1;
      pose(640 + (q - 0.5) * (tall ? 600 : 1380), 453 + row * 47, 0, () => {
        c.scale((row ? 1 : -1) * (0.45 + row * 0.16), 0.45 + row * 0.16);
        actor(
          1 + ((s.seed + j * 7) % 45),
          j % 4 ? "walk" : "talk",
          t + j * 0.7,
          u,
          j % 2 ? "happy" : "serious",
          "X",
        );
      });
    }
    if (extras) rect(-180, -80, 1700, 920, 0, "#08153444");
    const exchange = throwing ? pitchBall(u,info.frames/30,s.action==="throw back") : duo && ["pass","return"].includes(s.action)
      ? transfer(u,s.action==="return") : null;
    const linked = touching || throwing || [
      "return",
      "pass",
      "high five",
      "hug",
      "help up",
      "handshake",
    ].includes(s.action);
    const space = touching ? (s.action==="hug"?62:96) : screen&&duo?96:throwing?195:linked?109:195;
    const contact=(touching||screen)&&!exchange&&!desk?contactPose(s,u,duo?space:0):null;
    let sz = tall ? (duo || fight ? 0.51 : 0.89) : 1.18;
    if(s.action==="trio"&&tall)sz=.48;
    if(shadow&&tall)sz=duo?.33:.72;
    if (s.action === "jump") sz *= 0.83;
    if ((baseZoom > 1.25 && !desk && angle!=="reveal") || focus) { if(!touching)sz *= 0.91; }
    let y = angle === "bird view" ? 540 : 561;
    const scope = prop === "telescope" || prop === "telescope left";
    if (scope)
      telescope(duo ? 640 : tall ? 747 : 856, tall && duo ? 487 : 419,
        prop === "telescope left" ? -PI + 0.42 : -0.42, tall ? (duo ? 0.43 : 0.61) : 0.87);
    pose(640+(s.castX||0), y+(s.castY||0), 0, () => {
      const resize=(s.castScale||100)/100;
      c.scale(sz*resize, sz*resize);
      if (angle === "reverse") c.scale(-1, 1);
      if (fight) beast(174, 0, t, Math.max(0, cos(t * 6)) ** 9);
      const through=s.action==="enter door";
      let handle=null;
      if(s.action==="close door"||s.setting==="entry hall")pose(duo?-space:0,0,0,()=>{
        const hand=hallDoor(s.action==="close door"?u:1,s.child==="lead");
        if(s.action==="close door")handle=hand;
      });
      else if(through || s.door)pose(duo?-space:0,0,0,()=>doorway(through?u:1));
      const blocking=shadow?shadowBlocking14(s,t,u,tall,duo):null;
      function act(side) {
        if (focus && side !== focus && !linked) return;
        let lead = side === 1,
          who = lead ? s.person : s.other,
          talk = s.speaker === (lead ? "lead" : "other");
        let a = exchange ? (lead ? "pass" : "receive") : lead
          ? s.action
          : linked
            ? s.action === "pass"
              ? "receive"
              : s.action === "help up"
                ? "kneel"
                : s.action
            : s.reply;
        const entry=lead&&through;
        if(entry && u<.25)return;
        if(entry)a="walk";
        let moving = ["run", "walk", "sprint", "hurry", "chase"].includes(a);
        let off =
          duo || fight
            ? -space
            : !tall &&
                ["telescope", "phone booth"].includes(
                  scope ? "telescope" : s.place,
                )
              ? -134
              : 0;
        if (angle === "over shoulder" && duo && !talk && !tall) off = -260;
        const distance = !moving ? 0 : Math.min(
          duo ? (tall ? 57 : 148) : tall ? 205 : angle === "track" ? 740 : 476,
          (info.frames / 30) * (a === "walk" ? 132 : 352));
        const entering = arrival && moving && lead;
        const advance = 1 - (1 - Math.min(1, u / 0.96)) ** 1.32;
        let x = entering ? off - 202 * (1 - advance)
          : side * (off + (u - (duo ? 1 : 0.5)) * distance);
        if(streetRun)x=streetRun.x;
        if(blocking&&lead&&!duo)x=blocking.x;
        const walkIn=ease((u-.25)/.65);
        if(entry && u>=.9)a="stand";
        if(entry)x=off-90*(1-walkIn);
        const key=poseAt(s.keys,lead?"lead":"other",visualFrame/Math.max(1,info.frames-1));
        const free=key&&!linked&&!contact&&!desk&&!handle;
        if(!linked&&!contact&&!desk&&!handle)poseTransforms[lead?"lead":"other"]=c.getTransform();
        pose(x+(free?key.x:0), (lead&&blocking?blocking.y:0)+(entering ? -66 * (1 - advance) : 0)+(free?key.y:0), 0, () => {
          if(entry)c.globalAlpha=ease((u-.25)/.09);
          if (entering) c.scale(0.75 + 0.25 * advance, 0.75 + 0.25 * advance);
          if (angle === "over shoulder" && duo && !talk && !tall) {
            c.translate(0, 125);
            c.scale(1.48, 1.48);
          }
          const child = (lead && s.child === "lead") ||
            (!lead && s.child === "other");
          c.scale(side, 1);
          if (child && !exchange) c.scale(0.8, 0.8);
          let id = people.indexOf(who);
          let use = call.startsWith(lead ? "lead " : "other ");
          const held = contact ? null : lead && s.carryPhone ? "mobile carry" : use ? (call.endsWith("mobile") ? "mobile call" : "receiver")
            : prop === "partner ball" ? (lead ? null : "ball") : lead && prop !== "receiver" ? prop : null;
          const drawActor=polished&&!contact&&!desk&&!exchange&&rigNames.includes(who)?stickerActor14:actor;
          drawActor(
            id,
            use ? "listen" : a === "listen" ? "stand" : a,
            t + 0.4 * side,
            u,
            lead ? s.mood : s.reaction,
            talk ? info.mouth[k] : "X",
            held,
            s.handsetMotion === "raise" ? 1 - ease(t / 0.58)
              : s.handsetMotion === "lower" ? ease((t - 0.32) / 0.76) : 0,
            moving ? (entry?90*walkIn:entering ? advance*202 : streetRun?.travel ?? u*distance) / (child?.8:1) : null,
            handle && lead ? handle : desk && lead ? {x:desk.handX,y:desk.handY} : (contact||exchange)?.grip(lead),
            {key,idle:s.idle,handArt:lead&&s.artMove==="right hand"?overlays.get(s.overlay):null,
             handSize:s.objectScale||50,previous:lead && s.previousMove ? actions[s.previousMove]?.slice(0,4) : lead && num>0 && scenes[num-1]?.person===who && scenes[num-1].place===s.place
                ? actions[scenes[num-1].action]?.slice(0,4):null,
             desk:lead?desk:null, view:lead?s.view:"front",blend:ease(t/.25),
             contact:contact?.amount(lead),
             target:a==="check watch"?{x:6,y:7}:a==="look up"?{x:4,y:-7}:contact?.phone ? {x:6,y:child?-5+11*contact.amount(lead):6} : eyeTarget(lead,exchange,lead?desk:null,held,duo),
             open:talk && info.mouth[k] ? articulatedMouth(info.mouth,k):undefined},
          );
        });
      }
      if(s.action==="trio"){
        const lineup=[
          ["Teal investigator",-222,.89,"torch","skeptical"],
          ["Yellow hoodie",0,1,"check watch",s.mood],
          ["Dark hoodie",222,1,"silence","serious"]
        ];
        for(const [name,px,scale,move,mood] of lineup)pose(px,0,0,()=>{
          c.scale(px>0?-scale:scale,scale);
          actor(people.indexOf(name),move,t,u,mood,"X",null,0,null,null,{idle:s.idle,target:{x:4,y:px===0?6:1}});
        });
        return;
      }
      if (duo && !fight) act(-1);
      act(1);
      if(contact?.phone && (!focus || contact.amount(focus===1)))sharedPhone(contact,s);
      if (exchange)
        pose(exchange.x, exchange.y, 0, () =>
          item("ball", t, u, ""),
        );
    });
    if (angle === "over shoulder" && !tall) {
      pose(94, 856, 0.04, () => {
        c.scale(2.24, 2.24);
        actor(
          people.indexOf(duo ? s.other : s.person),
          "stand",
          t,
          u,
          "focused",
          "X",
        );
      });
    }
  }
  if(shadow&&s.hazardCar){
    const pass=s.shadowRescue?clamp((u-.30)/.46):u*.36;
    const x=-240+1760*pass;
    pose(x,631,0,()=>{
      c.scale(1.6,1.6);
      halo(127,-45,99,"#fff7bf");
      avenueCar(0,0,"#f14d32");
    });
  }
  if (prop === "timer" || prop === "dial")
    digit(
      640,
      336,
      tall ? 0.49 : 1.24,
      s.card ||
        "00 : " + String(Math.max(0, 59 - Math.floor(t))).padStart(2, "0"),
      prop === "timer" ? "SECONDS REMAINING" : "CONNECT TO THE PAST",
      prop === "timer" ? R : M,
    );
  if (prop === "incoming")
    pose(640, 387 + 240 * (1 - ease(u * 3)), -0.06, () => {
      if (tall) c.scale(0.83, 0.83);
      rect(-180, -330, 360, 646, 46, N);
      rect(-167, -315, 334, 620, 38, grad(-315, 618, "#1c245a", "#11857a", N));
      type("INCOMING CALL", 0, -230, 22);
      type(s.card || "Dad", 0, -158, Math.min(64, 435 / (s.card.length || 3)));
      pose(0, -30, 0, () =>
        streetFace(streetCast[3], t, "happy", "X", "smile"),
      );
      for (let d of [-1, 1]) {
        dot(d * 87, 142, 39, d === 1 ? M : R);
        receiver(d * 87, 142, d === 1 ? -0.52 : 1.57, 0.43);
      }
    });
  if (prop === "meteor") {
    let q = ease((u - 0.48) * 2.6),
      x = 640 + (q - 0.5) * (tall ? 490 : 950),
      y = 42 + 150 * q;
    pose(x, y, 0.14, () => {
      c.globalAlpha = sin(PI * q);
      for (let j = 0; j < 26; j++)
        line(-j * 9, 0, -j * 9 - 9, 0, 7 - j * 0.25, W);
      halo(0, 0, 106, "#fff0c7");
      star(0, 0, 26, W);
    });
  }
  }
  drawOverlay(s,t,u);
  c.restore();
  let dim = c.createRadialGradient(
    w / 2,
    310,
    90,
    w / 2,
    340,
    tall ? 445 : 780,
  );
  dim.addColorStop(0, "#11122900");
  dim.addColorStop(1, "#03081a80");
  rect(0, 0, w, 720, 0, dim);
  if (s.card && !insert) {
    let x = w * (tall ? 0.5 : s.speaker === "other" ? 0.28 : 0.72),
      b = Math.min(w * 0.86, Math.max(192, 24 * s.card.length));
    rect(x - b / 2, 39, b, 68, 21, W);
    shape([x - 40, 105, x - 60, 126, x, 105], W, null);
    type(s.card, x, 84, Math.min(28, (1.48 * b) / s.card.length), N);
  }
  sceneFX(s,u,w);
  if(s.fx==="end")return;
  ({k,info}=original);
  t=k/30;u=k/info.frames;
  if (s.captionStyle!=="off" && by("captions").checked && t < (info.spoken || info.frames / 30) + 0.28) {
    let words = s.text.split(/\s+/),
      count = Math.ceil(words.length / (tall ? 4 : 8)),
      group = Math.min(
        count - 1,
        Math.floor(
          clamp((t - 0.12) / (info.spoken || info.frames / 30)) * count,
        ),
      );
    let title = words
      .slice(
        Math.round((group * words.length) / count),
        Math.round(((group + 1) * words.length) / count),
      )
      .join(" ");
    let font = tall ? 28 : 42;
    c.font = "900 " + font + "px system-ui";
    let size = Math.max(
      10,
      font * Math.min(1, (w * 0.9) / Math.max(1, c.measureText(title).width)),
    );
    c.font = "bold " + size + "px system-ui";
    const width = Math.min(w - 10, c.measureText(title).width + (tall ? 24 : 48));
    rect((w-width)/2, 646-size, width, size+29, 16, "#070e23da");
    type(
      title,
      w / 2,
      658,
      size,
      s.captionStyle==="gold"?G:s.captionStyle==="mint"?M:s.speaker === "lead" ? M : s.speaker === "other" ? G : W,
      0,
    );
  }
  if (s.transition !== "cut" && k < 8) {
    c.save();
    c.globalAlpha = 1 - k / 8;
    rect(0, 0, w, 720, 0, s.transition === "flash" ? W : N);
    c.restore();
  }
}
function digit(x, y, z, str, top, col = M) {
  pose(x, y, 0, () => {
    c.scale(z, z);
    rect(-364, -205, 728, 410, 34, N);
    rect(-353, -194, 706, 388, 28, grad(-195, 400, "#667491", "#24354e"));
    for (let d of [-1, 1])
      for (let b of [-1, 1]) {
        dot(327 * d, 167 * b, 9, N);
        line(327 * d - 4, 167 * b - 3, 327 * d + 4, 167 * b + 3, 2, "#a8adbf");
      }
    rect(-301, -146, 602, 293, 19, N);
    rect(-289, -134, 578, 269, 14, "#0b2937");
    type(top, 0, -73, 25, "#94cfd0");
    type(str, 0, 41, str.length > 7 ? 61 : 96, col);
    for (let j = 0; j < 19; j++) rect(-237 + 25 * j, 90, 16, 9, 2, col);
    for (let i = -128; i < 130; i += 5) line(-280, i, 280, i, 1, "#0f132936");
  });
}

// Reuse a tight actor matte rather than allocating full-size layers per frame.
let ink14;
function stickerActor14(...args){
  if(!ink14){
    ink14=document.createElement("canvas");
    ink14.width=920;ink14.height=1200;
  }
  const out=c;
  try{
    c=ink14.getContext("2d");
    c.resetTransform();c.clearRect(0,0,920,1200);
    c.save();c.translate(460,1080);c.scale(2,2);
    actor(...args);
    c.restore();
    c.globalCompositeOperation="source-in";
    rect(0,0,920,1200,0,"#fffdf5");
    c.globalCompositeOperation="source-over";
  }finally{c=out;}
  for(let i=0;i<8;i++){
    const a=i*PI/4;
    c.drawImage(ink14,-230+4*cos(a),-540+4*sin(a),460,600);
  }
  actor(...args);
}

function backdrop14(tall,night){
  c.save();c.resetTransform();
  const canvas=c.canvas, w=canvas.width,h=canvas.height;
  if("filter" in c){
    c.filter="blur("+Math.max(1.2,2.8*h/720)+"px)";
    c.drawImage(canvas,-8,-8,w+16,h+16);
    c.filter="none";
  }
  if(night)rect(0,0,w,h,0,"#08143799");
  c.restore();
}

// Both subjects use the same stage coordinates, even while the camera moves.
function shadowBlocking14(s,t,u,tall,duo){
  const chase=s.shadowChase,rescue=s.shadowRescue;
  const gap=duo?275:tall?100:155;
  const slide=chase?(u-.5)*(tall?75:330):0;
  const contact=ease((u-.13)/.21), escape=ease((u-.33)/.28);
  let x=-gap+slide, sx=gap+slide;
  if(chase){x=gap+slide;sx=-gap+slide;}
  if(rescue){
    x=-27-escape*(tall?93:198);
    sx=gap+35-(gap-77)*contact;
  }
  const time=s.shadowStill?0:t;
  const move=s.shadowMove;
  const phase=s.shadowStill?0:rescue?contact:u;
  const y=0;
  oval(sx,0,75,9,"#120b3180");
  projectActor(people.indexOf(s.person),move,time,phase,sx,y,.98,!chase,.96);
  if(s.shadowWhisper){
    for(let i=0;i<3;i++){
      const q=(time*.9+i/3)%1;
      c.save();c.globalAlpha=1-q;c.beginPath();
      c.arc(sx-37,-242,16+50*q,PI-.55,PI+.55);
      c.strokeStyle="#d2edff";c.lineWidth=3;c.stroke();c.restore();
    }
  }
  if(chase||rescue&&escape>0&&escape<1){
    const dir=chase?-1:1;
    for(let j=0;j<6;j++){
      const a=x+dir*(50+((t*310+j*23)%85)),h=-70-j*29;
      line(a,h,a+dir*(32+j*6),h+3,2,"#fff9d98c");
    }
  }
  return {x,y:rescue?-88*sin(escape*PI):0};
}
