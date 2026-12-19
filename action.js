// Character space uses the pelvis as origin. Positive Y points down.
const inkHero = "#131934",
  brass = "#ffbe46",
  scarf = "#ff671a",
  skin = "#db854b";
function shape(points, fill, edge = inkHero, width = 4) {
  c.beginPath();
  for (let i = 0; i < points.length; i += 2) c.lineTo(points[i], points[i + 1]);
  c.closePath();
  c.fillStyle = fill;
  c.fill();
  if (edge) {
    c.strokeStyle = edge;
    c.lineWidth = width;
    c.lineJoin = "round";
    c.stroke();
  }
}
function oval(x, y, w, h, col) {
  c.beginPath();
  c.ellipse(x, y, w, h, 0, 0, PI * 2);
  c.fillStyle = col;
  c.fill();
}
function pose(x, y, r, fn) {
  c.save();
  c.translate(x, y);
  c.rotate(r);
  fn();
  c.restore();
}
function wilderness(p, t, u, moving) {
  let forest = p === "forest",
    g = c.createLinearGradient(0, 0, 0, 570);
  g.addColorStop(0, forest ? "#164859" : "#5b538e");
  g.addColorStop(0.65, forest ? "#89d9bb" : "#fa9781");
  g.addColorStop(1, "#ffe6a2");
  rect(-20, -20, 1320, 800, 0, g);
  glow(767, 177, 240);
  dot(767, 177, 81, "#fff4bd");
  for (let n = 0; n < 3; n++) {
    let dx = (moving ? u * 170 : 20 * u) * (n + 1);
    for (let j = 0; j < 10; j++) {
      let x = j * 304 - 400 - dx,
        y = 177 + 108 * n + 63 * sin(j * 17 + n);
      shape(
        [x - 236, 565, x, y, x + 248, 565],
        ["#897ca0", "#555782", "#2f385e"][n],
        null,
      );
      shape(
        [x - 236, 565, x, y, x - 20, y + 115, x + 11, y + 126, x - 54, 565],
        ["#d299a3", "#986e93", "#54527b"][n],
        null,
      );
      if (!forest && n === 0)
        shape(
          [
            x - 58,
            y + 94,
            x,
            y,
            x + 61,
            y + 95,
            x + 18,
            y + 66,
            x + 3,
            y + 88,
            x - 12,
            y + 51,
          ],
          "#ffddb2",
          null,
        );
      if (forest) {
        let col = ["#599c91", "#367777", "#1b4d59"][n];
        shape(
          [
            x - 34,
            575,
            x - 10,
            0,
            x + 28,
            0,
            x + 12,
            310,
            x + 101,
            187,
            x + 125,
            174,
            x + 25,
            356,
            x + 46,
            575,
          ],
          col,
          null,
        );
        for (let k = 0; k < 4; k++)
          dot(x + k * 55, 48 + 55 * cos(j + k), 110 - n * 12, col);
      }
    }
  }
  if (forest)
    for (let i = 0; i < 4; i++)
      shape(
        [
          320 * i + 80,
          0,
          320 * i + 120,
          0,
          320 * i - 145,
          540,
          320 * i - 249,
          540,
        ],
        "#fffdb51a",
        null,
      );
  for (let i = 0; i < 60; i++)
    dot(
      (i * 137 + 1450 - u * 115) % 1370,
      90 + ((i * 183) % 420) + 11 * sin(t + i),
      1 + (i % 3),
      "#ffdf8dbe",
    );
  rect(0, 540, 1280, 200, 0, forest ? "#194252" : "#332944");
  shape(
    [0, 547, 1280, 540, 1280, 574, 0, 601],
    forest ? "#508b75" : "#ab5d58",
    null,
  );
  for (let i = 0; i < 55; i++) {
    let x = ((i * 153 + 2700 - u * (moving ? 1130 : 50)) % 1360) - 50;
    line(
      x,
      553 + ((i * 17) % 43),
      x + (i % 6) * 9,
      553 + ((i * 17) % 43),
      3,
      "#ffd78477",
    );
  }
}
function beast(x, y, t, hit) {
  pose(x + hit * 32, y, hit * 0.13, () => {
    oval(0, 0, 143, 17, "#160e3155");
    for (let d of [-1, 1]) {
      line(49 * d, -120, 79 * d, -25, 70, inkHero);
      oval(81 * d, -22, 62, 24, inkHero);
    }
    c.translate(0, sin(t * 4) * 7);
    shape(
      [
        -100, -69, -147, -267, -113, -357, -60, -323, 0, -366, 110, -320, 151,
        -222, 92, -69,
      ],
      "#453360",
      inkHero,
      10,
    );
    for (let d of [-1, 1]) {
      pose(0, 0, 0, () => {
        c.scale(d, 1);
        shape([81, -299, 178, -385, 149, -278, 101, -236], brass);
        shape(
          [89, -240, 157, -262, 198, -182, 184, -71, 131, -50, 98, -152],
          "#68487c",
          inkHero,
          9,
        );
        shape([20, -235, 105, -272, 76, -218, 27, -209], "#ff513b", inkHero, 8);
        line(41, -224, 72, -239, 7, "#ffeb70");
        shape([53, -140, 76, -195, 87, -131], "#fff1c2");
      });
    }
    shape([-33, -101, 0, -165, 32, -101, 0, -69], "#fb4d30");
    glow(0, -114, 58);
  });
}
function blade(t) {
  rect(-54, -8, 95, 16, 6, "#462f31");
  rect(-4, -44, 14, 88, 4, brass);
  shape(
    [
      10, -26, 82, -33, 95, -22, 107, -35, 201, -45, 256, -6, 213, 36, 85, 28,
      71, 17, 62, 28, 10, 24,
    ],
    "#30293a",
    inkHero,
    6,
  );
  shape(
    [12, 12, 204, 21, 256, -6, 213, 36, 85, 28, 71, 17, 62, 28, 10, 24],
    "#957066",
    null,
  );
  shape([32, 1, 107, -14, 121, -2, 198, -7, 110, 8, 102, -4], brass, null);
  glow(191, -5, 52);
  dot(191, -5, 25, brass);
  dot(191, -5, 18, inkHero);
  star(191, -5, 14 + sin(t * 12) * 2, brass);
}
function fighter(t, u, a) {
  const move = ["run", "walk"].includes(a),
    leap = a === "jump",
    fight = a === "fight",
    drawSword = a === "draw",
    stride = sin(t * (a === "run" ? 13 : 7)),
    phase = fight ? u * PI * 6 : 0,
    swing = sin(phase),
    breathe = sin(t * 4);
  let lift = leap
    ? Math.max(0, 1 - (2 * u - 1) ** 2) * 147
    : move
      ? Math.abs(stride) * 13
      : 0;
  oval(0, 0, 105 - lift * 0.3, 11, "#100e305e");
  c.translate(0, -148 - lift + (move ? 0 : breathe * 3));
  // Thigh, shin and boot are articulated separately.
  for (let d of [-1, 1]) {
    let kx = d * 35 + 18 + (move ? stride * d * 47 : 0),
      ky =
        64 - (leap && d === 1 ? 48 : move ? Math.max(0, stride * d) * 42 : 0);
    let foot = d * (move ? stride * 84 : 64),
      fy =
        129 +
        lift * (leap ? 0 : 1) -
        (move
          ? Math.max(0, cos(t * (a === "run" ? 13 : 7)) * d) * 51
          : leap
            ? 54
            : 0);
    line(kx, ky, foot, fy, 39, inkHero);
    line(kx, ky, foot, fy, 29, "#ffdcac");
    for (let q of [0.4, 0.63, 0.8]) {
      let x = kx + (foot - kx) * q,
        y = ky + (fy - ky) * q;
      line(x - 12, y + 4, x + 12, y - 4, 3, "#a47355");
    }
    line(16 * d, 0, kx, ky, 60, inkHero);
    line(16 * d, 0, kx, ky, 49, d === 1 ? "#343351" : "#242540");
    line(16 * d, -2, kx - 10, ky - 3, 5, "#665275");
    rect(foot - 22, fy - 13, 63, 32, 10, inkHero);
    line(foot - 16, fy + 14, foot + 34, fy + 14, 5, brass);
  }
  c.rotate(move ? 0.25 : fight ? 0.12 * swing : 0.025 * breathe);
  let back = move ? stride * 55 : -30;
  line(-23, -95, -75, -55 + back * 0.42, 31, inkHero);
  line(-75, -55 + back * 0.42, -82 + back, -21, 31, inkHero);
  line(-23, -95, -75, -55 + back * 0.42, 22, skin);
  dot(-82 + back, -21, 17, inkHero);
  shape(
    [-48, -114, 34, -117, 54, -82, 33, 5, -42, 5, -61, -81],
    "#146274",
    inkHero,
    6,
  );
  shape([-16, -106, 21, -103, 22, -6, -7, -6], "#fff0d1");
  line(-35, -13, -21, -87, 5, brass);
  rect(-49, -16, 93, 22, 5, "#623634");
  dot(3, -5, 13, brass);
  dot(3, -5, 8, inkHero);
  for (let d of [-1, 1]) {
    let v = 18 * sin(t * 7 + d);
    shape(
      [
        -14,
        -113,
        -83,
        -127 + v,
        -138,
        -109 + v,
        -197,
        -137 + v + d * 27,
        -165,
        -90 + v + d * 19,
        -112,
        -76 + v,
        -63,
        -99 + v,
        -12,
        -91,
      ],
      d > 0 ? scarf : "#bb3523",
    );
  }
  pose(0, -169, 0.045 * breathe, () => {
    shape(
      [-58, -37, 41, -43, 59, -4, 55, 31, 23, 55, -14, 48, -53, 20],
      skin,
      inkHero,
      6,
    );
    shape([-7, 0, 51, -22, 51, 25, 22, 46, 3, 40], "#ffba73", null);
    dot(-39, 13, 14, inkHero);
    dot(-38, 13, 10, skin);
    shape(
      [
        -40, 12, -75, 5, -59, -10, -91, -31, -50, -31, -75, -63, -25, -53, -19,
        -87, 2, -63, 53, -86, 37, -57, 88, -57, 56, -32, 80, -14, 46, -18, 25,
        -3, 17, -28, -12, -2, -14, -20, -36, 15,
      ],
      inkHero,
    );
    shape(
      [-65, -43, -28, -39, -48, -52, -8, -47, -17, -59, 21, -50, -29, -29],
      "#41416c",
      null,
    );
    shape(
      [-2, -55, 28, -70, 16, -52, 48, -49, 20, -10, 18, -36, -15, -19, 1, -43],
      scarf,
      null,
    );
    if (cos(5 * t) < 0.98)
      for (let d of [0, 1]) {
        let x = d ? 43 : 10;
        oval(x, 9, d ? 8 : 13, 10, "#fffcde");
        oval(x + 3, 9, 5, 9, inkHero);
        dot(x + 4, 6, 2, brass);
      }
    line(-5, -2, 23, 5, 6, inkHero);
    line(37, 4, 53, -4, 5, inkHero);
    line(-10, 15, -18, 28, 2, "#963e2b");
    if (fight || a === "gasp" || (a === "talk" && sin(t * 18) > 0))
      oval(26, 31, 10, 7, inkHero);
    else line(17, 34, 35, 29, 3, inkHero);
  });
  shape([-54, -125, 5, -109, 52, -119, 35, -91, -6, -84, -48, -99], scarf);
  line(-27, -110, 11, -101, 5, brass);
  let armed = fight || drawSword,
    progress = drawSword ? Math.min(1, u * 1.8) : 1;
  let hx = armed ? 91 + 23 * swing : move ? 38 - stride * 54 : 72,
    hy = armed
      ? -85 - 28 * cos(phase)
      : a === "wave"
        ? -184
        : move
          ? -70 - 36 * stride
          : -25;
  let elbowX = armed ? 61 : 83,
    elbowY = a === "wave" ? -123 : -52;
  line(34, -91, elbowX, elbowY, 38, inkHero);
  line(34, -91, elbowX, elbowY, 28, skin);
  line(elbowX, elbowY, hx, hy, 37, inkHero);
  line(elbowX, elbowY, hx, hy, 26, "#a45124");
  dot(elbowX, elbowY, 19, brass);
  dot(elbowX, elbowY, 12, scarf);
  glow(elbowX, elbowY, 36);
  if (armed)
    pose(hx, hy, fight ? -0.54 + 1.05 * swing : 1.2 - progress * 2.36, () => {
      c.scale(progress, progress);
      blade(t);
    });
  dot(hx, hy, 18, inkHero);
  dot(hx, hy, 12, brass);
}
function actionShot(s, t, u, tall) {
  let fight = s.action === "fight",
    moving = ["walk", "run", "jump"].includes(s.action);
  if (["forest", "ridge"].includes(s.place)) wilderness(s.place, t, u, moving);
  else background(s.place, t, u);
  let scale = tall
    ? fight
      ? 0.49
      : s.action === "draw"
        ? 0.65
        : 0.78
    : s.action === "jump"
      ? 0.92
      : 1;
  let x =
    640 +
    (fight
      ? -188
      : s.action === "draw"
        ? -71
        : moving
          ? (u - 0.5) * (tall ? 103 : 536)
          : 0) *
      scale;
  let hit = fight ? Math.pow(Math.max(0, cos(6 * PI * u - 0.55)), 9) : 0;
  pose(640, 568, 0, () => {
    c.scale(scale, scale);
    if (fight) beast(167, 0, t, hit);
    if (s.place === "ridge" && s.action === "jump")
      pose(tall ? (0.5 - u) * 470 : 0, 0, 0, () =>
        shape([-165, 0, 0, -105, 175, 0], "#493851", inkHero),
      );
    pose((x - 640) / scale, 0, 0, () => fighter(t, u, s.action));
    if (hit > 0.1) {
      glow(55, -258, 120 * hit);
      star(55, -258, 73 * hit, "#fff7ae");
      for (let j = 0; j < 12; j++)
        line(
          55,
          -258,
          55 + cos(j * 3) * 123 * hit,
          -258 + sin(j * 3) * 123 * hit,
          4,
          brass,
        );
    }
  });
}
// Offline storyboarding preserves clause order and inherits the last location.
function planAction(prompt) {
  const verbs =
    /\b(run(?:s|ning)?|sprint(?:s|ing)?|walk(?:s|ing)?|jump(?:s|ing)?|leap(?:s|ing)?|draw(?:s|ing)?|unsheath(?:e|es|ing)|rais(?:e|es|ing)|fight(?:s|ing)?|battl(?:e|es|ing)|attack(?:s|ing)?|slash(?:es|ing)?|wav(?:e|es|ing)|talk(?:s|ing)?|speak(?:s|ing)?|gasp(?:s|ing)?)\b/gi;
  const matches = Array.from(prompt.matchAll(verbs));
  if (!matches.length)
    throw Error(
      "Try run, jump, draw a sword, fight, walk, wave, talk or gasp. Or select Ollama for a free-form story.",
    );
  let place = "forest";
  return matches.map((m, i) => {
    const part = prompt.slice(
      i ? m.index : 0,
      matches[i + 1]?.index ?? prompt.length,
    );
    for (const [key, re] of Object.entries({
      forest: /forest|wood|jungle/i,
      ridge: /mountain|ridge|cliff|peak/i,
      park: /park/i,
      city: /city|street|town/i,
      room: /room|home/i,
      night: /night|midnight/i,
    }))
      if (re.test(part)) place = key;
    let action = /^run|^spr/i.test(m[0])
      ? "run"
      : /^jump|^leap/i.test(m[0])
        ? "jump"
        : /^draw|^uns|^rais/i.test(m[0])
          ? "draw"
          : /^figh|^batt|^att|^sla/i.test(m[0])
            ? "fight"
            : /^wav/i.test(m[0])
              ? "wave"
              : /^wal/i.test(m[0])
                ? "walk"
                : /^gasp/i.test(m[0])
                  ? "gasp"
                  : "talk";
    let text = part
      .trim()
      .replace(/[,;.!\s]+$/, "")
      .replace(/\b(and then|and|then|before|while|to)$/i, "")
      .replace(/[,;\s]+$/, "");
    if (!i && /^(a |the )?(super)?hero$/i.test(text)) text = part;
    return {
      place,
      action,
      text: text.charAt(0).toUpperCase() + text.slice(1) + ".",
      who: "Hero",
    };
  });
}
