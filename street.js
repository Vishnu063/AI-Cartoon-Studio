// Vector parts drawn in joint-local coordinates, based on the supplied cast sheets.
const streetCast = [
  ["Blue cap", "30334d", "006aff", "ff6817", "fffaff", "005aff"],
  ["Goggles", "045855", "ffcd00", "f24432", "ffcd00", "ffcf00"],
  ["Mint hair", "312061", "9d34e9", "32eace", "9d34e9", "42ffda"],
  ["Orange hat", "303043", "00d6d2", "ff7423", "00dad8", "ff7400"],
  ["Pink cap", "302e40", "009765", "008052", "fff2da", "e40072"],
  ["Zipp", "26cdb7", "e62a62", "ff705e", "ffecca", "27d2be"],
  ["Orbit", "41394b", "ff801a", "fff1d4", "ff801a", "f48c25"],
  ["Pix", "534ca8", "30315a", "daf336", "fff6db", "cada14"],
  ["Bolt", "842139", "fff5db", "b32237", "b32237", "e82439"],
  ["Miso", "553357", "c496ec", "92dbb9", "c496ec", "482043"],
  ["Jett", "2e415b", "0ed8e4", "a358cf", "19d5e5", "fffaf9"],
  ["Rio", "692356", "2edbe6", "fff9ec", "692356", "ffce00"],
  ["Echo", "194935", "1d5948", "ffa223", "fff0d9", "fb8510"],
  ["Flux", "59156a", "e22294", "ffffff", "661969", "742498"],
  ["Cosmo", "25274b", "1a43cc", "ffcb00", "242746", "f9f5ff"],
  ["Sea scout", "20213a", "00c7ae", "ff6a35", "00a998", "ff7942"],
  ["Yellow hoodie", "302e2f", "ffce18", "168991", "ffce18", "168991"],
].map(([name, ...cols], id) => ({ id, name, p: cols.map((x) => "#" + x) }));
const edge = "#0b091a",
  paper = "#fffaf6";
function path(d, f, stroke = edge, w = 3.4) {
  let p = new Path2D(d);
  c.lineJoin = "round";
  c.lineCap = "round";
  if (f) {
    c.fillStyle = f;
    c.fill(p);
  }
  if (stroke) {
    c.strokeStyle = stroke;
    c.lineWidth = w;
    c.stroke(p);
  }
}
function shade(col, x = 0, y = -65, end = 60) {
  let g = c.createLinearGradient(x, y, 0, end);
  g.addColorStop(0, col);
  g.addColorStop(0.62, col);
  g.addColorStop(1, "#14112e");
  return g;
}
function shine(x, y, w, h, col, stroke = 3) {
  oval(x, y, w + stroke, h + stroke, edge);
  oval(x, y, w, h, col);
}
function streetFace(spec, t, m, v, a, acting={}) {
  if (spec.name === "Yellow hoodie") return hoodieFace(t,m,v,a,acting);
  let {
    id: i,
    p: [skin, coat, kick, sleeve, hat],
  } = spec;
  let cap = [0, 4, 7].includes(i),
    hair = [2, 4, 5, 8, 9, 10, 11, 13, 14].includes(i);
  if (cap)
    path("M-60 0 Q-120 47 -88 54 Q-58 55 -24 31Z", shade(hat, -30, 0, 80));
  if (i === 1) {
    path(
      "M-18 -50 Q-50 -103 -113 -74 Q-141 -48 -101 -51 Q-60 -61 -38 -27 M-46 -44 Q-128 -51 -125 -5 Q-122 13 -94 -7 Q-74 -24 -44 -20",
      shade(hat, 0, -70, 26),
    );
    shine(0, -3, 84, 72, shade(hat, 0, -50, 105));
  }
  if (i === 9) {
    for (let j = 0; j < 7; j++) dot(-69 + j * 21, -36 + 19 * cos(j), 31, hat);
  }
  if (i === 3)
    path(
      "M-87 12 Q-88 -95 -25 -82 L51 -73 Q91 -56 86 -9 L104 0 Q101 13 -94 31 Q-109 24 -87 12Z",
      shade(hat, 0, -55, 86),
    );
  if (i === 6 || i === 9 || i === 12) {
    ring(0, -3, 76, edge, 14);
    ring(0, -3, 76, i === 9 ? "#ffefd4" : hat, 8);
    shine(62, -8, 24, 34, i === 9 ? paper : hat);
  }
  if ([2, 7, 12].includes(i)) {
    rect(-71, -65, 146, 127, 41, edge);
    rect(-67, -61, 138, 119, 38, shade(skin, 30, -65, 103));
  } else shine(0, 0, 70, 61, shade(skin, 32, -61, 100), 4);
  path("M-61 -24 Q-56 52 31 51 Q-46 79 -61 -24", "#04012138", null);
  if (cap) {
    path(
      "M-71 2 Q-103 -50 -47 -82 Q3 -112 58 -59 Q-2 -63 -71 2Z",
      shade(hat, 0, -95, 0),
    );
    path(
      "M-67 -19 Q-57 -78 -12 -83 M-53 -76 Q-82 -57 -70 -25",
      null,
      "#ffffff69",
      2,
    );
    path("M-13 -56 Q-11 -91 32 -69 L43 -58Z", "#151733");
    path("M-17 -52 L31 -67 38 -56 -15 -42Z", hat);
    for (let j = 0; j < 3; j++) dot(-8 + 11 * j, -50 - 3 * j, 2, edge);
    if (i === 0)
      path(
        "M8 -43 Q24 -78 71 -90 L51 -64 Q67 -63 75 -57 Q51 -54 23 -23 L28 -47Z",
        "#ffd329",
      );
  }
  if (i === 1 || i === 13) {
    if (i === 1) {
      for (let d of [-1, 1])
        pose(12 + 34 * d, -63, d * 0.27, () => {
          shine(0, 0, 33, 22, "#f24e38");
          shine(0, -2, 25, 15, "#4bceff", 2);
          oval(-9, -8, 8, 4, paper);
        });
    } else path("M-71 -44 L63 -75 79 -56 42 -28 16 -38 -31 -22Z", "#58d6fb");
  }
  if (i === 3) {
    path("M-94 7 Q-5 -96 86 -40 Q96 -35 93 -18 Q27 -57 -87 24Z", hat);
    path("M-58 -51h9v-10h9v10h9v9h-9v10h-9v-10h-9Z", paper, edge, 2);
  }
  if (hair && i !== 13) {
    let col = i === 4 ? paper : hat;
    if (i === 8)
      path(
        "M-53 -39 L-73 -84 -47 -71 -21 -111 -16 -83 49 -118 20 -75 45 -75 0 -35Z",
        col,
      );
    else if (i === 11)
      path("M-52 -28 C-92 -103 22 -51 -9 -108 C68 -75 -23 -70 -29 -39Z", col);
    else if (i === 10)
      path(
        "M-58 -58 L-12 -63 -25 -88 46 -64 20 -37 12 -47 -23 -40 -14 -54Z",
        col,
      );
    else
      path(
        "M-71 -9 Q-88 -35 -55 -56 Q-74 -69 -54 -93 Q-51 -68 -7 -71 Q-27 -90 -6 -105 C-9 -78 74 -101 51 -44 Q45 -61 17 -42 Q2 -57 -25 -35 Q-42 -51 -71 -9Z",
        shade(col, 0, -105, 6),
      );
    if (i === 5) path("M-69 -37 L42 -68 57 -54 -64 -20Z", paper);
  }
  if (i === 6 || i === 9 || i === 12) {
    shine(-62, 1, 22, 30, i === 9 ? paper : hat);
    if (i !== 9) shine(-65, 1, 14, 21, i === 6 ? "#20e0eb" : "#ba4107", 2);
  }
  if (i === 15) {
    path("M-69 -13 Q-76 -82 -16 -83 Q48 -90 62 -38 Q10 -55 -69 -13Z",shade(hat,0,-88,-20));
    path("M-72 -13 Q-23 -62 62 -45 L66 -28 Q-5 -46 -69 6Z",coat);
    shine(-58,-6,17,23,skin); shine(-60,-6,11,16,hat);
    path("M-25 -50 l6 -13 6 11 13 2 -11 8 2 12 -11 -6 -11 7 2 -13 -9 -6Z",paper,edge,2);
  }
  let sad = ["afraid", "worried", "sad", "confused"].includes(m),
    mad = ["angry", "focused", "determined"].includes(m),
    joy = ["happy", "excited", "relieved", "hopeful"].includes(m);
  let shock = ["surprised", "shocked", "afraid"].includes(m);
  let blink =
    (a !== "smile" && cos(t * 2.35 + i * 0.7 + 1.8 + 0.21 * sin(t * 1.3)) > 0.993) ||
    a === "sleep" ||
    a === "laugh" ||
    (m === "excited" && sin(t * 4) > 0.65);
  for (let d of [-1, 1]) {
    let x = d < 0 ? -11 : 39,
      y = -5,
      h = shock ? 30 : mad ? 17 : 24,
      w = d < 0 ? 24 : 17;
    if (blink)
      path("M" + (x - w) + " 0 q" + w + " -25 " + 2 * w + " 0", null, edge, 5);
    else {
      shine(x, y, w, h, paper, 2.5);
      let px = x + (d < 0 ? 6 : -2) + 2.5 * Math.tanh(4 * sin(t * 1.7 + i)),
        py = y + (a === "look up" || a === "wave" ? -7 : a === "smile" ? 6 : a === "lower head" ? 8 : sad ? -4 : 2);
      if (a === "wave" || a === "smile") px += 4;
      if(acting.target && !["wave","look up","lower head"].includes(a)){
        px=x+acting.target.x*(d<0?1:.65);
        py=y+Math.max(-7,Math.min(7,acting.target.y));
      }
      oval(px, py, shock ? 5 : 8, shock ? 9 : 13, edge);
      oval(px - 2, py - 6, 2.5, 3.5, "white");
    }
    let angle = (i === 15 && m === "curious" ? d * 0.27 : 0) + (mad ? -0.48 : sad ? 0.39 : 0.03);
    if (["D", "E", "C"].includes(v)) h += 3 + sin(t * 7);
    pose(x, -h - 13, d * -angle, () =>
      path("M-18 3 Q-4 -9 17 0", null, edge, 5),
    );
    if (i === 1)
      for (let j = 0; j < 3; j++)
        dot(x + d * 17 + 4 * j, 21 + 5 * (j % 2), 2.5, hat);
    if (i === 2) oval(x + 18 * d, 22, 7, 4, "#ffa56d");
    if (m === "sad" || m === "afraid")
      pose(x + d * 17, 16 + 9 * (t % 1), 0, () =>
        path("M0 0 Q-10 18 0 17 Q9 17 0 0", "#6cdbff", edge, 1),
      );
  }
  if (i === 3)
    pose(-36, 31, -0.55, () => {
      rect(-14, -6, 28, 12, 5, paper);
      line(-4, -4, -4, 4, 1, "#ae987e");
    });
  let open =
    { A: 0, B: 4, C: 10, D: 16, E: 13, F: 8, G: 4, H: 9 }[v] ??
    (shock ? 12 : m === "excited" ? 16 : 0);
  pose(15, 31, 0, () => {
    if (v === "G") {
      rect(-13,-4,26,9,4,paper,edge,2);
      oval(0,5,10,3,"#df6271");
    } else if (v === "H") {
      shine(0,0,15,8,"#481127",2); oval(0,0,12,4,"#ff697d");
    } else if (open) {
      let w = ["E", "F"].includes(v) || shock ? 11 : joy ? 23 : 17;
      shine(0, 1, w, open, "#481127", 2);
      if (open > 7) oval(0, open * 0.55, w * 0.72, open * 0.44, "#ff697d");
      if (!shock && v !== "F")
        oval(0, 1 - open * 0.53, w * 0.77, open * 0.34, paper);
    } else if (m === "angry")
      path("M-20 6 Q-3 -16 20 4 Q1 0 -20 6", paper, edge, 3);
    else if (a === "smile") {
      const q = Math.min(1, Math.max(0, (t + 0.17) / 0.75));
      const rise = q * q * (3 - 2 * q);
      path("M-20 0 Q0 " + (3 + 12*rise) + " 20 0 Q0 " + (3 + 32*rise) + " -20 0", paper, edge, 3);
    }
    else if (shock) line(-9,1,9,1,3,edge);
    else if (m === "curious" || m === "serious")
      path("M-13 1 Q0 4 13 0", null, edge, 3);
    else if (sad || mad) path("M-13 5 Q0 -8 13 3", null, edge, 3);
    else path("M-21 -3 Q-3 1 21 -6 Q1 20 -21 -3", paper, edge, 2);
  });
}
function streetBody(spec,t,swing=0,view) {
  if (spec.name === "Yellow hoodie") return hoodieBody(t,swing,view);
  let {
    id: i,
    p: [skin, coat, kick, sleeve, hat],
  } = spec;
  path(
    "M-42 -74 Q-61 -122 1 -98 Q59 -120 43 -68 L40 -31 49 -4 40 7 -40 7 -47 -4 -40 -23Z",
    shade(coat, 0, -65, 70),
  );
  rect(-42, -6, 86, 14, 5, edge);
  rect(-39, -3, 80, 8, 3, coat);
  if ([2, 11].includes(i)) {
    path(
      "M0 -77 Q-62 -126 -98 -89 Q-137 -59 -157 -74 Q-132 -40 -89 -65 Q-51 -86 -10 -61Z",
      i === 2 ? scarf : "#f32738",
    );
    rect(-44, -95, 91, 23, 10, i === 2 ? scarf : "#f32738");
  }
  if ([0, 3, 6, 9].includes(i)) {
    path("M-32 -9 L-20 -31 21 -31 34 -9Z", coat, edge, 2);
    for (let d of [-1, 1]) {
      line(10 * d, -74, 13 * d, -44, 8, edge);
      line(10 * d, -74, 13 * d, -44, 4, paper);
    }
  } else {
    line(0, -72, 0, -8, 7, edge);
    line(0, -72, 0, -8, 3, paper);
    star(21, -52, 11, brass);
  }
  if (i === 1) {
    line(39, -86, -48, -17, 10, "#ee3d33");
    rect(-69, -29, 40, 34, 6, "#ed5031");
    dot(-49, -18, 5, brass);
  }
  if (i === 6) {
    oval(0, -41, 13, 13, paper);
    pose(0, -41, -0.3, () => line(-20, 0, 20, 0, 3, paper));
  }
  if (i === 9) {
    dot(17, -52, 10, brass);
    dot(21, -55, 9, coat);
  }
  if (i === 7) {
    rect(-35, -55, 70, 47, 8, edge);
    rect(-32, -53, 64, 43, 6, coat);
    for (let d of [-1, 1]) dot(d * 25, -47, 5, brass);
  }
  if (i === 4) shape([20, -64, 28, -53, 20, -42, 12, -53], paper, null);
  if (i === 3) {
    line(0, -75, 0, -5, 7, edge);
    rect(-5, -61, 10, 17, 3, "#bbbacc");
  }
}
function sneaker(x, y, col, d) {
  pose(x, y - 13, 0, () => {
    c.scale(d, 1);
    path("M-22 14 L-22 -16 Q-33 -37 9 -32 L14 -15 Q40 -12 43 15Z", col);
    path("M-24 5 L12 6 Q18 -14 37 -3 Q44 6 44 18 L-23 18Z", paper);
    for (let j = 0; j < 2; j++) line(1, -17 + 7 * j, 15, -20 + 7 * j, 4, paper);
  });
}

// Independent eye, brow and mouth layers share the live actor's head transform.
function hoodieFace(t,m,v,a,acting) {
  const white = "#fffaf2", grey = "#b3afab";
  const tense = ["angry","determined","focused"].includes(m);
  const wide = ["afraid","surprised","shocked"].includes(m);
  const sad = ["worried","afraid","sad"].includes(m);
  const laugh = a === "laugh" || m === "excited";
  const eyelid=Math.min(1,Math.max(0,(cos(t*2.7+2)-.951)/.046));
  const blink = a === "sleep" || eyelid>.92;
  const soften = m==="relieved"?ease(t/.65):0;
  const shock = wide?Math.sin(PI*ease(t/.45)):0;
  const g = c.createRadialGradient(-22,-31,4,0,0,61);
  g.addColorStop(0,"#393637"); g.addColorStop(1,"#282628");
  dot(0,0,60,g);
  if(acting.view==="back")return;
  const side=acting.view==="profile";
  const blend=acting.blend??1;
  for (const d of (side?[1]:[-1,1])) {
    const x = side?35:acting.view==="three quarter"?20+d*17:6+d*20, y = -6, h = 17+(wide?3*blend:0)+2*shock-4*soften;
    if (laugh || blink) {
      pose(x,y,0,()=>path("M-13 3 Q0 -17 13 3",null,white,3.6));
    } else {
      c.save();
      c.translate(0,y);c.scale(1,1-.88*eyelid);c.translate(0,-y);
      oval(x,y,13.5,h,white);
      const gaze = acting.target?.x ?? ((m==="confused"?6:wide?-d*4:4)+1.5*sin(t*2));
      oval(x+gaze,y+(acting.target?.y ?? (a==="look up"||m==="confused"?-7:a==="lower head"?7:0)),
           wide?4.6-shock:5.5,wide?7-shock:8,"#161416");
      c.restore();
      if (tense) pose(x,-21,-d*.4,()=>rect(-16,-8,32,9,1,"#302e2f"));
    }
    pose(x,-32-5*shock+3*soften+(tense?5:m==="confused"?-6*d:sad?-3:0)+sin(t*3),
         blend*(tense?-.4*d:sad?.35*d:.16*d),()=>{
      path(tense?"M-14 0 H14":"M-12 2 Q0 -6 12 2",null,grey,3.2);
    });
  }
  pose(side?36:7,24,0,()=>{
    const h = acting.open ?? {A:0,B:2,C:5,D:9,E:7,F:4,G:2,H:5}[v];
    if(v==="G") {rect(-9,-2,18,4,2,white);oval(0,3,6,2,"#e78279");}
    else if(v==="H") {oval(0,0,10,6,white);oval(0,2,7,3,"#e78279");}
    else if (h) oval(0,0,["E","F"].includes(v)?5:11,h,white);
    else if (h===0 && !sad && !wide) line(-8,0,8,0,3,white);
    else if (laugh) path("M-14 -4 H14 Q11 12 0 12 Q-11 12 -14 -4",white,null);
    else if (wide) oval(0,0,6,8,white);
    else if (sad || m==="confused" || m==="angry") path("M-9 3 Q0 -6 10 2",null,white,3);
    else path("M-10 1 Q1 5 10 -5",null,white,3);
  });
}

function hoodieBody(t,swing,view) {
  path("M-34 -76 Q-55 -112 0 -101 Q53 -111 32 -74Z","#e2ad0c",null);
  rect(-34,-5,69,13,4,"#eabb11");
  path("M-35 -81 Q-25 -95 0 -83 Q25 -95 35 -81 L38 -7 Q39 5 0 1 Q-40 5 -38 -7Z","#ffce18",null);
  if(view==="back")return;
  path("M-16 -36 H20 L27 -16 Q26 -10 0 -10 Q-24 -10 -22 -16Z","#eab916",null);
  for (const x of [-6,8]){
    const sway=sin(4*t+x*.06)-7*swing;
    line(x,-81,x+.32*sway,-69,3.6,paper);
    line(x+.32*sway,-69,x+1+sway,-57+Math.abs(swing)*3,3.6,paper);
  }
  shape([14,-62,21,-62,24,-70,27,-62,33,-62,30,-56,17,-56],"#168991",null);
  shape([21,-62,24,-70,24,-60],"#0d6674",null);
}
