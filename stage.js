// Hand targets in pelvis coordinates, then torso angle, knee dip, movement and prop.
const actions = {};
for (const row of `trio|-43 4 43 4 0
torch|-42 4 87 -14 7
silence|-47 -8 15 -92 0
check watch|-2 -55 26 -62 9 0 0 watch
reach|-38 4 119 -76 13
press|9 -47 40 -44 8 0 0 watch
sprint|-91 -48 88 -94 23 0 4
catch|72 -32 83 -69 -7 18 0 ball
inspect|-11 -66 30 -87 10 0 0 watch
pace|-74 -34 36 -87 -4 0 1
freeze|-80 -70 95 -66 -12 12
pull|34 -45 78 -58 -19 23
explain|-65 -50 86 -89 4
point|-47 -4 126 -91 5
touch face|-44 -7 10 -112 8
read|4 -46 60 -43 9 0 0 book
show|-50 -24 91 -80 1 0 0 photo
lean|-20 -10 50 -13 27
knock|-39 -1 92 -117 10
offer|39 -43 104 -43 7 0 0 watch
listen|-51 -2 48 -124 -6
question|-93 -63 92 -63 1
step back|-88 -41 75 -89 -17 0 -1
lower head|-35 8 38 8 15
hurry|-75 -64 79 -69 14 0 3
shield|-12 -132 40 -143 8 33
clench|-63 -42 66 -42 -4 9
hesitate|-36 -8 44 -51 -9 0 0 watch
throw|-78 -23 130 -104 20 15 0 watch
face off|-42 -27 44 -18 13 12
count|-35 -6 60 -110 -5
ask|-37 -3 88 -48 6
kneel|9 22 48 38 13 65
look up|-52 2 50 1 -13
trace|-30 5 111 -35 16
push|96 -50 107 -93 19 20
study|-15 -35 16 -103 17
signal|-60 -13 75 -170 -4
turn|-12 -34 82 -96 9 14 0 wheel
strain|58 -16 96 -61 21 31 0 wheel
shake head|-50 -18 55 -19 -1
call|-37 -21 40 -111 3 0 0 phone
beckon|-38 -7 80 -127 5
brace|49 -5 79 -51 19 42 0 wheel
lift|-55 -163 54 -161 -7 14
cheer|-82 -142 80 -148 0 -14
nod|-49 3 46 5 5
wave|-40 4 85 -151 3
greet|-31 -31 86 -104 -2
hug|76 -70 85 -45 12
smile|-55 -17 49 -29 0
walk|-60 2 63 -2 5 0 1
run|-88 -52 80 -85 17 0 3
jump|-90 -129 87 -140 5 -78 2
draw|-55 -30 71 -73 -5 0 0 sword
fight|-70 -65 93 -75 16 18 0 sword
talk|-38 -6 66 -43 1
gasp|-27 -102 39 -104 -12
punch|-12 -78 130 -71 18 19
block|-5 -116 33 -120 -13 29
kick|-92 -48 57 -98 -21 0 5
duck|-43 -92 41 -100 36 71
dodge|-91 0 63 -42 -31 30
bow|-19 -61 40 -61 42
salute|-40 0 35 -145 0
clap|26 -69 35 -71 -2
dance|-94 -118 96 -28 -12 -8 2
spin|-124 -81 124 -81 0 0 6
fly|-42 6 45 -186 59 -47
land|-71 -9 68 33 40 62
crouch|-57 3 73 6 27 51
sit|-10 18 56 13 4 50
stand|-43 4 43 4 0
sleep|-21 -104 -3 -118 -16 48
stretch|-29 -184 26 -184 -11
yawn|-37 -14 27 -107 -16
laugh|-16 -42 17 -39 -18
cry|-21 -125 32 -126 19
sigh|-59 0 60 2 16 10
think|-8 -43 21 -99 6
shrug|-104 -61 99 -65 -7 8
pray|1 -89 11 -89 19
whisper|-40 2 50 -105 22
shout|-19 -97 60 -102 -11
cover ears|-40 -122 51 -122 8 10
cover eyes|-12 -124 31 -124 3
stumble|-107 -18 98 -72 28 25 1
tiptoe|-73 -65 83 -48 18 -12 1
march|-75 -6 89 -110 0 0 2
skip|-85 -45 93 -68 -7 -22 2
climb|-40 -113 49 -179 11 0 7
swim|-118 -69 114 -98 75 -30 3
crawl|-38 36 106 18 59 68 1
slide|-78 -23 102 -34 -35 50 2
float|-86 -3 82 -9 -3 -36
sneak|-58 -30 96 -51 22 36 1
chase|-111 -45 101 -95 27 0 4
guard|-4 -96 66 -100 8 25
lunge|-102 -39 115 -78 26 34 0 sword
slash|-74 -5 104 -46 22 28 0 sword
parry|-26 -33 70 -114 -17 15 0 sword
charge|-101 -56 95 -64 19 9 3 sword
raise sword|-40 -14 62 -162 -9 0 0 sword
cast spell|-110 -119 123 -84 0 10 0 spark
heal|10 -41 55 -61 14 24 0 spark
catch ball|43 -86 78 -87 -8 8 0 ball
toss|-56 -12 89 -111 9 0 0 ball
bounce|-46 -24 74 -31 13 10 0 ball
hold book|2 -34 37 -33 -2 0 0 book
take photo|24 -118 65 -115 -3 0 0 phone
text|-6 -46 30 -57 14 0 0 phone
high five|-37 -15 99 -146 7
handshake|-47 -4 111 -46 4
enter door|-46 -8 52 -6 0
give phone|-42 4 50 -4 0
return phone|-42 4 50 -4 0
shadow wave|-42 4 42 4 0
shadow dodge|-42 4 42 4 0
shadow pair|-42 4 42 4 0
warning|-42 4 42 4 0
sigh|-42 4 42 4 0
pick up cup|-42 -15 76 -68 0
put down cup|-42 -15 76 -68 0
pick up hammer|-42 -15 76 -68 0
put down hammer|-42 -15 76 -68 0
pick up book|-42 -15 76 -68 0
put down book|-42 -15 76 -68 0
put down phone|-42 -15 76 -68 0
close door|-42 -15 76 -68 0
pick up phone|-42 -15 76 -68 0
throw ball|-38 -7 82 -80 6
throw back|-38 -7 82 -80 6
return|-4 -17 90 -55 6
pass|-4 -17 113 -55 6 0 0 ball
receive|67 -48 89 -60 5 12
help up|-71 -21 84 17 30 26
argue|-64 -6 106 -110 14
listen closely|-22 -2 49 -130 25
celebrate|-69 -164 61 -176 6 -41 2`.split("\n")) {
  const [name, params] = row.split("|");
  actions[name] = params.split(" ").map((x) => (isNaN(x) ? x : Number(x)));
}
// Reusable hand trajectories. Names are mirrored by the offline script parser.
const gestures=new Map();
for(const hand of [-1,1]){
  for(const [direction,degrees] of Object.entries({overhead:-90,high:-60,upward:-32,level:0,low:30,downward:58,below:81})){
    for(const kind of ["reach","knock","sweep","pull","circle","push","signal"]){
      const name=[hand<0?"left":"right",kind,direction].join(" ");
      gestures.set(name,{hand,angle:degrees*Math.PI/180,kind});
      actions[name]=[-43,4,43,4,0];
    }
  }
}
function gestureMotion(g,u){
  const p=Math.min(1,u*5,(1-u)*5), reach=p*p*(3-2*p);
  const phase=2*PI*u, wave=sin(phase);
  let r=100, a=g.angle;
  switch(g.kind){
    case "knock":r=84+19*cos(phase*4);break;
    case "sweep":a+=.88*wave;break;
    case "pull":r=99-57*Math.min(1,Math.max(0,(u-.27)*2));break;
    case "circle":a+=.32*wave;r=78+26*cos(phase);break;
    case "push":r=50+59*Math.min(1,Math.max(0,(u-.25)*3));break;
    case "signal":a+=.3*sin(phase*3);break;
  }
  return [g.hand*(43+(r*cos(a)-12)*reach),4+(r*sin(a)-76)*reach,reach];
}
const people = [
  "Hero",
  ..."Asha Riya Neel Kabir Tara Dev Mira Isha Arjun Zoya Ayaan Noor Nila Rohan Kiran Sana Vihaan Meera Vikram Priya Adi Leela Veena Jai Om Pari Sam Anya Sid Ravi".split(
    " ",
  ),
  ...streetCast.map((x) => x.name),
];
const moods = Object.keys(expressions9);
const places =
  "station home street school office tower basement forest ridge rooftop hospital mall elevator stairs park night".split(
    " ",
  );
const cameras = ["wide", "push", "track", "close", "reverse", "pull", "low"];
const colors = [
  "#18aeaa",
  "#fa7352",
  "#846cdb",
  "#3481c3",
  "#efad36",
  "#cf4774",
  "#23645d",
  "#ad5342",
];
const navy = "#172039";
function ring(x, y, r, col, w = 4) {
  c.beginPath();
  c.arc(x, y, r, 0, PI * 2);
  c.strokeStyle = col;
  c.lineWidth = w;
  c.stroke();
}
function item(k, t, u, a) {
  if (k === "sword")
    return pose(
      0,
      0,
      a === "raise sword"
        ? -1.46
        : a === "draw"
          ? 1 - 2.1 * Math.min(1, u * 2)
          : -0.61 + 0.93 * sin(t * 6),
      () => {
        c.scale(0.67, 0.67);
        blade(t);
      },
    );
  if (k === "watch" || k === "spark") {
    glow(0, 0, 62);
    dot(0, 0, 19, brass);
    dot(0, 0, 15, navy);
    line(0, 0, 6, -11, 3, "white");
    line(0, 0, -8, 1, 3, "white");
  }
  if (k === "ball") {
    dot(0, 0, 22, navy);
    dot(0, 0, 19, "#ee473c");
    dot(-6, -8, 5, "#ffb797");
  }
  if (k === "wheel") {
    ring(-34, 21, 58, brass, 9);
    for (let i = 0; i < 6; i++)
      line(
        -34,
        21,
        -34 + cos(t + (i * PI) / 3) * 55,
        21 + sin(t + (i * PI) / 3) * 55,
        5,
        brass,
      );
  }
  if (["photo", "book", "phone"].includes(k)) {
    let w = k === "phone" ? 16 : 34;
    rect(-w, -32, w * 2, 62, 5, navy);
    rect(-w + 4, -28, w * 2 - 8, 50, 2, k === "book" ? "#b64640" : "#b4f5f8");
    if (k === "photo") {
      dot(0, -9, 12, "#995339");
      rect(-15, 3, 30, 16, 4, colors[0]);
    }
  }
}
function face(id, t, m, v, a) {
  let tone = ["#e9a469", "#b96844", "#854634", "#ffc38c", "#d88251"][id % 5],
    hair = [navy, "#4a2a38", "#231932", "#734334", "#3f3054", "#333b53"][
      id % 6
    ],
    style = id % 6;
  let sad = ["sad", "afraid", "worried", "confused"].includes(m),
    mad = ["angry", "focused", "determined"].includes(m),
    joy = ["happy", "excited", "relieved", "hopeful"].includes(m),
    big = ["shocked", "surprised", "afraid"].includes(m);
  if (style === 1 || style === 4) rect(-56, -37, 106, 116, 39, hair);
  if (style === 2) dot(-26, -52, 26, hair);
  dot(0, 0, 55, navy);
  dot(0, 0, 51, tone);
  dot(-49, 5, 12, tone);
  if (!id) {
    shape(
      [
        -46, 4, -77, -13, -55, -22, -77, -50, -34, -41, -46, -74, -4, -55, 37,
        -76, 27, -51, 75, -53, 43, -32, 62, -16, 24, -22, 11, -5, 8, -32, -34,
        -6, -28, -23,
      ],
      navy,
    );
    shape(
      [7, -56, 34, -66, 22, -48, 46, -42, 16, -12, 18, -32, -5, -21],
      scarf,
      null,
    );
  } else {
    oval(-4, -33, 54, 31, hair);
    oval(-41, -11, 14, 34, hair);
    if (style === 3)
      for (let i = 0; i < 6; i++)
        dot(i * 17 - 45, -47 + 8 * sin(i * 2), 19, hair);
    if (style === 4) line(-41, -48, 30, -53, 10, colors[id % 8]);
    if (style === 5) {
      rect(-60, -64, 107, 40, 18, colors[id % 8]);
      rect(-27, -38, 105, 12, 6, navy);
    }
    if (style === 0)
      shape(
        [-52, -25, -68, -61, -21, -47, 10, -80, 14, -56, 53, -73, 35, -22],
        hair,
      );
  }
  for (let d of [-1, 1]) {
    let x = 10 + d * 20,
      y = 3;
    if (sin(t * 3 + id) > 0.987 || a === "sleep" || a === "laugh")
      line(x - 9, y, x + 9, y, 4, navy);
    else {
      oval(x, y, 11, big ? 16 : 11, "#fff6db");
      oval(x + 3, y, 6, big ? 10 : 8, navy);
      dot(x + 5, y - 3, 2, "white");
    }
    let tilt = sad ? 6 : mad ? -6 : 1;
    line(x - d * 10, -14 - tilt, x + d * 10, -14 + tilt, 5, hair);
    if (id && id % 4 === 0) ring(x, 3, 17, navy, 3);
    if (m === "sad" || a === "cry") oval(x, 18 + 10 * (t % 1), 4, 8, "#6be2ff");
  }
  let [w, h] = {
    A: [11, 1],
    B: [13, 4],
    C: [13, 8],
    D: [12, 14],
    E: [8, 9],
    F: [5, 6],
    G: [11, 3],
    H: [12, 7],
  }[v] || [0, 0];
  if (h) {
    oval(11, 30, w, h, navy);
    if (h >= 7) oval(11, 30 + h * 0.45, w * 0.62, h * 0.34, "#ff837e");
    if (["B", "C", "G"].includes(v)) line(3, 28, 19, 28, 3, "#fff");
  } else if (big) oval(11, 30, 5, 6, navy);
  else {
    let y = joy ? 25 : sad ? 33 : 29;
    line(-1, y, 11, 29, 3, navy);
    line(11, 29, 23, y, 3, navy);
  }
}
function actor(id, a, t, u, m, v, held = null, phoneDrop = 0, travel = null, grip = null, acting = {}) {
  const spec = streetCast[id - (people.length - streetCast.length)];
  const hoodie = cast9(spec);
  const still=acting.idle==="still"||acting.idle==="hold frame";
  const resting=["stand","listen","talk","smile","look up","lower head"].includes(a);
  if(still&&resting){t=0;u=.5;}
  const speech=!!acting.open;
  const accent=!still && speech ? Math.min(1,acting.open/9) : 0;
  let [lx, ly, rx, ry, lean, dip = 0, speed = 0, prop] =
    actions[a] || actions.talk;
  const moving = ["walk", "run", "chase", "hurry", "sprint"].includes(a);
  const running = moving && a !== "walk";
  const runner=running&&hoodie;
  // Travel in pelvis units. During stance, cancel horizontal ground speed.
  const stride = running ? 196 : 148;
  const cycle = (travel ?? t * (running ? 352 : 132)) / stride;
  const swing = cos(2 * PI * cycle);
  let beat = sin(t * (speed === 4 ? 13 : 7)),
    step = speed ? beat : 0,
    hop = dip < 0 ? dip * Math.abs(sin(PI * u)) : dip;
  const leap = a==="jump" && hoodie && !acting.shadow ? jumpPose(u) : null;
  if (a === "jump") hop = -87 * 4 * u * (1 - u);
  let lift = hop - (speed ? 9 * Math.abs(step) : 0);
  if(leap){speed=0;step=0;lift=leap.lift;hop=leap.feet;lean+=lift*.45;}
  if (moving) lift = (running ? 9 : 4) * cos(4 * PI * cycle) - (running ? 5 : 0);
  if(runner)lift=5+8*cos(4*PI*(cycle-.15));
  const sitting=a==="sit";
  if(sitting){
    const sit=ease((u-.07)/.42);
    chair(68);
    lift=47*sit; lean=14*sin(PI*sit)-4*sit;
    rx=45;ry=-8;lx=-32;ly=-7;
  }
  const weight = resting ? 1 : sin(PI*u)**2;
  const scared = ["afraid","worried","shocked"].includes(m);
  const energy = scared ? -7 : m==="sad" ? 9 : m==="determined" ? 7 : 0;
  if (!moving && !grip && !speed && !dip) {
    lean += energy*weight;
    lift += (scared?6:m==="sad"?9:0)*weight;
    if (scared) {lx-=8*weight;ly-=34*weight;rx+=8*weight;ry-=34*weight;}
  }
  if(moving){
    lean = (running?13:6)+2*sin(4*PI*cycle);
    lift += 1.6*sin(4*PI*cycle);
  }
  // Keep the skeleton and its ground shadow fixed. Only the fabric expands.
  const inhale=!still&&!moving&&!leap&&!sitting&&!speed&&!grip
    ? (scared?.007:.004)*sin(t*(scared?2.15:1.55)+id*1.73) : 0;
  if(hoodie&&a==="torch")lean+=4;
  if(hoodie&&a==="check watch")lean-=6;
  if(acting.contact)lean=5*acting.contact;
  if(acting.desk) {lean=13*acting.desk.bend;lift+=13*acting.desk.bend;}
  if(!acting.shadow)oval(0, 1, 83 + lift * 0.4, 11, "#0a112843");
  // Raise the hips without changing the foot plane or world-space grips.
  if(hoodie&&!sitting&&!acting.shadow)lift-=25;
  c.translate(0, -120 + lift);
  if (speed === 6 && !hoodie) c.scale(cos(t * 4), 1);
  if(hoodie){
    const yaw=grip?0:angle9(acting.view,a,u);
    acting={...acting,yaw};
    if(!runner)c.scale(1-.17*Math.abs(sin(yaw)),1);
  }
  let shirt = id ? colors[id % 8] : "#13737b",
    tone = ["#e9a469", "#b96844", "#854634", "#ffc38c", "#d88251"][id % 5];
  for (let d of [-1, 1]) {
    let x = d * (35 + step * 57),
      y =
        108 -
        Math.max(0, lift) -
        (speed ? Math.max(0, cos(t * 7) * d) * 36 : 0);
    let tilt = 0;
    if (moving) {
      const phase = ((cycle + (d < 0 ? 0.5 : 0)) % 1 + 1) % 1;
      if(runner){
        const foot=runningFoot(phase,stride);
        x=foot.x+d*5;
        y=115-lift-foot.up;
        tilt=foot.tilt;
      }else{
      const stance = running ? 0.37 : 0.56;
      const air = Math.max(0, (phase - stance) / (1 - stance));
      const arc = sin(PI * air);
      x = d * 10 + stride * (stance / 2 - Math.min(stance, phase)
        + stance * air * air * (3 - 2 * air));
      y = 115 - lift - (running ? 54 : 25) * arc * arc;
      tilt = arc * (running ? 0.65 : 0.32) * cos(PI * air);
    }
    }
    if (speed === 5 && d === 1) {
      x = 99;
      y = 25 - 72 * Math.max(0, beat);
    }
    let kx = (x + d * 26) * 0.5 + 18 + Math.max(dip, 0) * 0.42,
      ky = y * 0.5 + 6;
    if (moving) {
      const dx = x - d * 17, dy = y - 15, length = Math.hypot(dx, dy) || 1;
      const bend = Math.sqrt(Math.max(0, 58 ** 2 - length ** 2 / 4));
      kx = d * 17 + dx / 2 + dy * bend / length;
      ky = dy / 2 - dx * bend / length;
    }
    if (hoodie) {
      if(!moving&&!speed&&!sitting)x=d*(a==="torch"?43:39);
      // The sole ends one unit below its pivot. Keep it on y=0 in stance.
      if(moving)y+=4;
      else if(!speed)y=119-lift+Math.min(0,hop);
      const hip=d*(runner?5:17);
      const knee=joint(hip,0,x,y-11,72,-1);
      kx=knee.x;ky=knee.y;
      if(sitting)kx=knee.x;
      else if(!moving&&!speed)kx=(x+d*17)/2+Math.max(0,lift)*.8;
      const jeans=spec.name==="Arya"?["#06216d","#235dd7","#0c3398"]:["#1e1723","#3c313a","#1b1520"];
      limb9(hip,0,kx,ky,17,jeans);
      limb9(kx,ky,x,y-11,15,jeans);
      pose(x,y,tilt,()=>{
        c.scale(moving?1:d,1);
        shoe9(spec);
      });
      continue;
    }
    if (spec) {
      if(!moving&&!speed)y=115-lift+Math.min(0,hop);
      line(d * 17, 0, kx, ky, 23, edge);
      line(kx, ky, x, y - 15, 22, edge);
      line(d * 17, 0, kx, ky, 16, spec.p[0]);
      line(kx, ky, x, y - 15, 15, spec.p[0]);
      pose(x, y, tilt, () => sneaker(0, 0, spec.p[2], moving ? 1 : d));
      continue;
    }
    line(d * 17, 0, kx, ky, 34, navy);
    line(kx, ky, x, y, 26, navy);
    line(kx, ky, x, y, 16, id ? "#485371" : "#f4cf94");
    rect(x - 18, y - 11, 49, 23, 10, navy);
    line(x - 12, y + 8, x + 24, y + 8, 4, shirt);
  }
  const studying = held === "compass";
  const gesture = sin(PI*u)**2;
  if (studying) lean += 8*gesture;
  if (a==="talk" && !still && acting.open!==undefined){rx+=7*gesture;ry-=10*gesture;}
  lean+=acting.key?.lean||0;
  const torso = (lean * PI) / 180;
  c.rotate(torso);
  if (!id)
    shape(
      [
        -22,
        -95,
        -87,
        -102,
        -143,
        -84 + sin(t * 5) * 12,
        -105,
        -61,
        -58,
        -74,
        -25,
        -66,
      ],
      scarf,
    );
  if (a === "clap") {
    rx += 32 * Math.abs(beat);
    lx -= 32 * Math.abs(beat);
  }
  if (["wave", "beckon", "signal", "greet", "high five"].includes(a))
    rx += 19 * beat;
  if (moving) {
    const reach = running ? 62 : 48;
    rx = 25 - reach * swing;
    lx = -25 + reach * swing;
    ry = (running ? -56 : 5) - 26 * Math.max(0, -swing);
    ly = (running ? -56 : 5) - 26 * Math.max(0, swing);
  } else if (speed && speed < 5) {
    rx += step * 37;
    lx -= step * 37;
    ry -= step * 21;
    ly += step * 21;
  }
  if (["punch", "knock", "press", "push", "point", "argue"].includes(a))
    rx -= 24 * (1 + beat);
  if (a === "throw" || a === "toss") {
    ry -= 36 * beat;
    rx += 30 * beat;
  }
  if (a === "turn") {
    ry += 29 * beat;
    ly -= 29 * beat;
  }
  if (a==="point" && acting.shadow) {rx=136;ry=-72;}
  if (a === "wave") {
    const liftHand = Math.min(1, u * 5, (1 - u) * 5);
    const sweep = sin(u * 4 * PI) * liftHand;
    rx = 56 + 51 * liftHand + 20 * sweep;
    ry = -10 - 137 * liftHand + 6 * sweep * sweep;
  }
  const gestureSpec=gestures.get(a);
  if(gestureSpec){
    const [x,y]=gestureMotion(gestureSpec,u);
    if(gestureSpec.hand<0){lx=x;ly=y;}else{rx=x;ry=y;}
  }
  if(!still && !resting && acting.previous && !grip && !held && !moving && !acting.shadow){
    [lx,ly,rx,ry]=blendPose(acting.previous,[lx,ly,rx,ry],acting.blend);
  }
  ly-=acting.key?.left||0;
  ry-=acting.key?.right||0;
  function arm(d, x, y) {
    let sx = 31 * d,
      sy = -72,
      dist = Math.hypot(x - sx, y - sy) || 1,
      bend = Math.min(41, Math.sqrt(Math.max(0, 55 ** 2 - dist ** 2 / 4)));
    let ex = (x + sx) / 2 - ((d * (y - sy)) / dist) * bend,
      ey = (y + sy) / 2 + ((d * (x - sx)) / dist) * bend;
    if (moving && !grip) {
      ex = sx + (x - sx) * 0.36 - (running ? 24 : 9);
      ey = sy + (running ? 42 : 45);
    }
    if (spec) {
      let col = spec.p[3];
      if (!moving && y > sy) {
        ex = (sx + x) * 0.5 + d * bend * 0.78;
        ey = (sy + y) * 0.5 + 8;
      }
      if (hoodie) {
        const elbow=joint(sx,sy,x,y,60,((grip || (held && held!=="none")) && d===1 || y<sy) ? d : -d);
        if(!moving){
          ex=elbow.x;ey=elbow.y;
          if(!grip && (!held||held==="none") && y>sy){
            ex=(sx+x)*.5+d*Math.min(28,bend*.66);
            ey=(sy+y)*.5+13;
          }
        }
        if(a==="check watch"&&d===1){ex=72;ey=-35-44*ease(u/.32);}
        if(a==="check watch"&&d===-1){ex=-48;ey=-28;}
        if(a==="silence"&&d===1){ex=63;ey=-36;}
        if(a==="torch"&&d===1){ex=62;ey=-50;}
        if(a==="torch"&&d===-1){ex=-75;ey=-47;x=-53;y=-20;}
        if((!held || held==="none") && !grip){x=elbow.endX;y=elbow.endY;}
        if(runner&&!grip&&(!held||held==="none"||d===-1&&held==="mobile carry")){
          const arm=runningArm(d,cycle);
          sx=d*17;ex=arm.ex;ey=arm.ey;
          x=arm.x;y=arm.y-(d===1?acting.key?.right||0:acting.key?.left||0);
        }
        sleeve9(spec,sx,sy,ex,ey,x,y);
        const angle=Math.atan2(y-ey,x-ex);
        if(d===1&&acting.handArt){
          const image=acting.handArt;
          const size=acting.handSize*1.45/Math.max(image.width,image.height);
          const w=image.width*size,h=image.height*size;
          pose(x,y,0,()=>c.drawImage(image,-w/2,-h*.78,w,h));
        }
        pose(x,y,angle,()=>hand9(spec,d,a,t,u,angle,acting.shadow,grip||held&&held!=="none"?null:acting.key));
        return;
      }
      line(sx, sy, ex, ey, 33, edge);
      line(ex, ey, x, y, 30, edge);
      line(sx, sy, ex, ey, 26, col);
      line(ex, ey, x, y, 23, col);
      let r = Math.atan2(y - ey, x - ex);
      if (a === "wave" && d === 1) r += 0.32 * sin(u * 4 * PI);
      pose(x, y, r, () => {
        rect(-19, -14, 12, 28, 4, edge);
        rect(-16, -11, 7, 22, 3, spec.p[1]);
        shine(6, 0, 14, 15, spec.p[0], 3);
        shine(2, -10, 8, 6, spec.p[0], 2);
        if (["point", "press", "signal"].includes(a) && d === 1) {
          line(12, 0, 35, 0, 14, edge);
          line(12, 0, 35, 0, 9, spec.p[0]);
        }
        if (["wave", "greet", "high five"].includes(a) && d === 1)
          for (let j = -1; j <= 1; j++) {
            line(12, j * 7, 26, j * 13, 11, edge);
            line(12, j * 7, 26, j * 13, 6, spec.p[0]);
          }
      });
      return;
    }
    line(sx, sy, ex, ey, 33, navy);
    line(sx, sy, ex, ey, 25, shirt);
    line(ex, ey, x, y, 24, navy);
    line(ex, ey, x, y, 17, id ? tone : brass);
    dot(x, y, 15, navy);
    dot(x, y, 11, tone);
  }
  const watchPose=hoodie&&a==="check watch"&&!grip&&(!held||held==="none");
  if(watchPose)arm(-1,-55,8);
  else if(hoodie&&a==="silence")arm(-1,-52,8);
  else arm(-1, lx, ly);
  if (hoodie) {
    c.save();
    c.scale(1+inhale*.5,1+inhale);
    // Let the cords lag the shoulders, with inertia on takeoff and landing.
    const cords=moving ? cos(2*PI*cycle-.62) : leap ? sin(PI*2*u)*.85 : 0;
    body9(spec,t,cords,acting);
    c.restore();
  }
  else if (spec) streetBody(spec,t,moving?swing:0,acting.view);
  else {
    rect(-40, -96, 80, 107, 19, navy);
    rect(-35, -92, 70, 93, 14, shirt);
    if (id % 3 === 0) {
      line(-13, -84, 0, -57, 6, "#ffedc1");
      line(14, -84, 0, -57, 6, "#ffedc1");
    }
    if (id % 3 === 1) rect(-34, -52, 68, 14, 0, "#fff0d1");
    if (id % 3 === 2) line(0, -85, 0, -6, 5, "#fbd58c");
    if (!id) {
      star(18, -40, 15, brass);
      rect(-44, -103, 87, 24, 11, scarf);
    }
  }
  pose(
    a === "shake head" ? sin(t * 7) * 11 : 1,
    hoodie ? -147+(runner?3*sin(4*PI*cycle-.65):0) : spec ? -151 : -141,
    a === "nod"
      ? 0.22 * sin(t * 7)
      : a === "lower head"
        ? 0.35
        : a === "look up"
          ? -0.34
          : (runner?-.12+.035*cos(4*PI*cycle):0)+(studying ? .24*gesture : 0) + accent*.009 + (acting.desk?.bend||0)*.22,
    () => {
      if(hoodie)c.scale(.9,.94);
      if(spec)streetFace(spec,t,m,v,a,acting);
      else face(id,t,m,v,a);
    },
  );
  if(hoodie && a==="silence" && !grip && (!held||held==="none")){
    const q=ease(u/.25);
    arm(1,56-52*q,-20-73*q);
    return;
  }
  if(watchPose){
    const q=ease(u/.32);
    arm(1,56-21*q,-7-65*q);
    return;
  }
  // Draw the sleeve, device and curled fingers in the same moving head space.
  if (grip) {
    // Undo the animated torso rotation and pelvis offset before solving the elbow.
    const y = grip.y+120-lift;
    arm(1,grip.x*cos(torso)+y*sin(torso),y*cos(torso)-grip.x*sin(torso));
    if(acting.desk) {
      c.rotate(-torso);
      c.translate(0,120-lift);
      phoneDesk(acting.desk,spec?spec.p[0]:tone);
    }
    return;
  }
  if(held==="mobile carry"){
    const pulse=moving?sin(2*PI*cycle):sin(PI*u);
    const x=76+13*pulse,y=-69-20*pulse;
    arm(1,x,y);
    pose(x,y,.12+.18*pulse,()=>{
      rect(-14,-28,28,54,5,"#100e21");
      rect(-11,-25,22,48,4,"#60d6ef");
      rect(-6,-24,12,3,1,"#14102a");
      for(let j=0;j<3;j++)line(-15,j*6,-3,j*6-2,5,spec?spec.p[0]:tone);
    });
    return;
  }
  if (held === "receiver" || held === "mobile call") {
    const x = (hoodie ? 52 : spec ? 76 : 58) + 23 * sin(phoneDrop * PI);
    const y = (spec ? -130 : -120) + 84 * phoneDrop;
    arm(1, x, y);
    pose(x, y, 0.22 + phoneDrop * 0.82, () => {
      const glove = spec ? spec.p[0] : tone;
      const outline = spec ? edge : navy;
      if (held === "receiver") {
        // Earpiece and microphone face inward, toward the cheek.
        path("M-16 -39 Q12 -44 12 -26 L10 16 Q10 31 -18 29 L-19 12 L-4 11 L-3 -22 L-16 -22Z",
          "#273655", outline, 3);
        for (const dy of [-31, 21]) {
          rect(-21, dy-10, 14, 21, 5, outline);
          rect(-18, dy-7, 6, 15, 3, "#6ef7e7");
        }
        line(6,-27,6,-11,3,"#597299");
      } else {
        rect(-16,-37,31,59,6,outline);
        rect(-13,-34,25,53,4,"#425678");
        rect(-10,-31,10,13,3,outline);
        dot(-5,-27,2,"#85e6eb");
        line(8,-30,8,-12,2,"#8399bb");
      }
      for (let j=0;j<3;j++) {
        const h = j*7-6;
        line(14,h,-3+j*2,h+2,10,outline);
        line(14,h,-3+j*2,h+2,5.5,glove);
      }
    });
    return;
  }
  if (held === "compass" || held === "radio") {
    const radio = held === "radio";
    const reach = ease((u-.04)/.29) - .24*ease((u-.81)/.19);
    const x = 64 + 22*reach + 8*sin(PI*reach);
    const y = -8 - (radio ? 97 : 58)*reach + 2*sin(4*t);
    arm(1,x,y);
    pose(x,y,-.24+.25*reach,()=>{
      if (!radio) compassDial(t);
      else {
        line(11,-21,11,-54,6,N); rect(-17,-32,36,58,6,N);
        rect(-12,-26,26,14,3,M); dot(-8,-19,3,R);
        for(let i=0;i<4;i++)line(-9,4*i,11,4*i,2,"#657699");
      }
      for(let j=0;j<3;j++){
        line(-19,5+j*6,-7,3+j*6,9,navy);
        line(-19,5+j*6,-7,3+j*6,5,spec ? spec.p[0] : tone);
      }
    });
    return;
  }
  if (held === "ball" && !moving && !["throw","bounce","toss"].includes(a)) {
    const y=-38;
    arm(1,48,y+7);
    pose(67,y,0,()=>item("ball",t,u,a));
    for(let j=0;j<3;j++)line(46,y+3+5*j,56,y+1+5*j,5,spec?spec.p[0]:tone);
    return;
  }

  arm(1, rx, ry);
  if (
    [
      "book",
      "ball",
      "watch",
      "phone",
      "photo",
      "wheel",
      "spark",
      "sword",
    ].includes(held)
  )
    prop = held;
  if (prop) {
    let p = a === "throw" || a === "toss" ? u : 0;
    pose(
      rx + p * 159,
      ry - 370 * p * (1 - p) + (a === "bounce" ? Math.abs(beat) * 113 : 0),
      0,
      () => item(prop, t, u, a),
    );
  }
}
const weather = ["clear", "sunset", "rain", "snow", "midnight"];
function scenery(s, t, u) {
  let p = s.place,
    seed = +s.seed || 0,
    night = s.sky === "midnight" || p === "night",
    warm = s.sky === "sunset",
    indoor = [
      "home",
      "school",
      "tower",
      "office",
      "hospital",
      "basement",
      "mall",
      "elevator",
      "stairs",
    ].includes(p);
  let dark = night || p === "basement",
    a = dark ? "#183052" : warm ? "#bd536a" : "#4178ae",
    b = dark ? "#62497d" : warm ? "#ffcc7a" : "#afe7dc";
  let g = c.createLinearGradient(0, 0, 0, 545);
  g.addColorStop(0, a);
  g.addColorStop(1, b);
  rect(-160, -150, 1600, 1050, 0, g);
  let x = 260 + ((seed * 101) % 720);
  glow(x, 145, 155);
  dot(x, 145, 69, night ? "#e3f6ff" : "#fff2b7");
  for (let i = 0; i < 23; i++) {
    let x = i * 83 - 182 - u * 49,
      y = 225 + 99 * sin(seed * 4 + i * 4.5);
    if (["park", "forest", "ridge"].includes(p)) {
      shape(
        [x - 130, 538, x, y, x + 172, 538],
        dark ? "#202848" : "#578885",
        null,
      );
      if (p !== "ridge") {
        line(x, 515, x, y + 79, 19, "#294357");
        dot(x, y + 70, 75, dark ? "#27445c" : "#277268");
        dot(x - 21, y + 35, 57, dark ? "#365369" : "#479783");
      }
    } else {
      rect(x, y, 79, 370, 2, dark ? "#263455" : warm ? "#845774" : "#406382");
      for (let j = 0; j < 20; j++)
        rect(
          x + 9 + (j % 4) * 17,
          y + 17 + Math.floor(j / 4) * 35,
          10,
          17,
          2,
          (i + j + seed) % 4 ? "#b9dce557" : "#ffe292",
        );
    }
  }
  if (["rain", "snow"].includes(s.sky))
    for (let i = 0; i < 155; i++) {
      let y = ((t * (s.sky === "rain" ? 575 : 74) + i * 107) % 650) - 42,
        x = ((i * 251) % 1470) - y * 0.19;
      line(x, y, x - 3, y + (s.sky === "rain" ? 23 : 2), 3, "#ffffffa0");
    }
  let accent = colors[seed % 8];
  if (indoor) {
    rect(-160, -120, 1610, 192, 0, navy);
    for (let j = -1; j < 6; j++) {
      let x = j * 310;
      rect(x, 0, 44, 560, 0, "#243654");
      rect(x + 5, 70, 9, 410, 0, accent);
      rect(x, 246, 319, 12, 0, "#304059");
    }
    rect(-120, 385, 1560, 182, 0, dark ? "#25304a" : "#496582");
    rect(-100, 381, 1540, 17, 3, "#fac28a");
  }
  rect(
    -200,
    519,
    1700,
    410,
    0,
    dark ? "#1d2440" : indoor ? "#885b5a" : "#324359",
  );
  for (let j = -6; j < 7; j++)
    line(640 + j * 150, 520, 640 + j * 340, 861, 3, "#ffffff20");
  for (let y of [535, 575, 650, 786]) line(-130, y, 1450, y, 2, "#ffffff1c");
  if (p === "station" || p === "street") {
    rect(-140, 450, 1600, 65, 0, navy);
    rect(-140, 515, 1600, 12, 0, brass);
    let x = -285 + u * 340;
    rect(x, 220, 1370, 245, 38, "#d7e2e6");
    rect(x, 373, 1370, 31, 0, accent);
    for (let j = 0; j < 10; j++) {
      rect(x + 28 + j * 130, 252, 110, 97, 12, "#1c3453");
      rect(x + 34 + j * 130, 259, 94, 52, 8, "#467798");
    }
  }
  if (p === "station") {
    rect(-120, -70, 1600, 130, 0, navy);
    line(643, 20, 643, 119, 12, navy);
    dot(643, 128, 64, navy);
    dot(643, 128, 54, "#fff0c5");
    line(643, 128, 624, 161, 6, navy);
    line(643, 128, 685, 115, 5, navy);
  }
  if (p === "rooftop") {
    for (let i = 0; i < 19; i++) line(i * 81, 385, i * 81, 530, 8, navy);
    line(-40, 385, 1420, 385, 13, navy);
  }
  if (p === "basement" || p === "tower") {
    for (let i = 0; i < 7; i++) {
      let x = i * 240 - 85;
      rect(x, 80, 202, 410, 27, navy);
      rect(x + 12, 90, 178, 365, 22, "#10637c");
      for (let j = 0; j < 5; j++) {
        line(x + 31, 121 + j * 65, x + 170, 121 + j * 65, 19, "#153857");
        dot(
          x + 51,
          121 + j * 65,
          7,
          sin(t * 4 + j) > 0 ? "#ff6242" : "#76fcd5",
        );
      }
    }
    ring(650, 297, 151, brass, 13);
    for (let i = 0; i < 8; i++)
      line(
        650,
        297,
        650 + 149 * cos((i * PI) / 4 + t * 0.15),
        297 + 149 * sin((i * PI) / 4 + t * 0.15),
        9,
        brass,
      );
  }
  if (p === "home") {
    rect(184, 337, 802, 178, 44, navy);
    rect(197, 349, 776, 132, 36, accent);
    rect(171, 442, 830, 58, 17, "#e8ae81");
    for (let x of [267, 765]) rect(x, 361, 137, 83, 18, "#ffdcac");
  }
  if (["office", "school"].includes(p)) {
    rect(128, 93, 672, 279, 8, brass);
    rect(140, 105, 648, 255, 0, "#235259");
    for (let i = 0; i < 6; i++)
      line(184, 157 + i * 30, 315 + 107 * sin(i), 157 + i * 30, 5, "#cfebcf");
    for (let j = 0; j < 4; j++) {
      rect(862 + j * 67, 127, 51, 350, 4, colors[(seed + j) % 8]);
      rect(872 + j * 67, 207, 31, 104, 3, "#ffe0b4");
    }
  }
  if (p === "hospital") {
    rect(185, 102, 192, 179, 26, "#eaf6ef");
    rect(259, 120, 43, 136, 4, "#ec504e");
    rect(211, 167, 137, 43, 4, "#ec504e");
  }
  if (p === "elevator" || p === "mall") {
    for (let i = 0; i < 3; i++) {
      rect(i * 420 + 38, 78, 350, 437, 10, navy);
      rect(i * 420 + 53, 97, 319, 413, 2, p === "mall" ? accent : "#82a8be");
      line(i * 420 + 211, 100, i * 420 + 211, 511, 7, navy);
      dot(i * 420 + 365, 266, 7, brass);
    }
  }
  if (p === "stairs")
    for (let i = 0; i < 12; i++)
      rect(i * 103, 480 - i * 31, 124, 36, 4, "#ffcc91");
  if (["park", "forest"].includes(p))
    for (let i = 0; i < 28; i++)
      dot(i * 51, 495 + 16 * sin(i + seed), 35, "#19474c");
}
function shot(s, local, info) {
  let u = local / info.frames,
    t = local / 24,
    tall = cv.height > cv.width,
    w = tall ? 405 : 1280,
    duo = s.other !== "none",
    fight = s.action === "fight";
  c.setTransform(cv.width / w, 0, 0, cv.height / 720, 0, 0);
  c.save();
  c.translate(w / 2, 360);
  let z =
    {
      wide: 1,
      push: 1 + 0.21 * u,
      pull: 1.21 - 0.21 * u,
      close: 1.43,
      low: 1.14,
    }[s.camera] || 1.05;
  c.scale(z, z);
  c.translate(
    -640 + (s.camera === "track" ? (u - 0.5) * (tall ? 26 : 190) : 0),
    s.camera === "close" ? -302 : -360,
  );
  scenery(s, t, u);
  let a = s.action,
    link = ["handshake", "high five", "pass", "hug", "help up"].includes(a),
    space = a === "hug" ? 69 : link ? 109 : 197;
  let scale = tall ? (duo || fight ? 0.51 : 0.85) : 1.23;
  if (streetCast.some((x) => x.name === s.person || x.name === s.other))
    scale *= s.action === "jump" ? 0.79 : s.camera === "close" ? 0.86 : 0.94;
  let moving = [
    "sprint",
    "run",
    "hurry",
    "walk",
    "pace",
    "chase",
    "step back",
  ].includes(a);
  let drift = moving
    ? (u - 0.5) * (tall ? 85 : 235) * (a === "step back" ? -1 : 1)
    : 0;
  let partner = duo || fight;
  pose(640, 556, 0, () => {
    c.scale(scale, scale);
    if (s.camera === "reverse") c.scale(-1, 1);
    if (fight) beast(174, 0, t, Math.max(0, cos(t * 6)) ** 9);
    else if (duo)
      pose(space, 0, 0, () => {
        c.scale(-1, 1);
        actor(
          people.indexOf(s.other),
          link
            ? a === "pass"
              ? "receive"
              : a === "help up"
                ? "kneel"
                : a
            : s.reply,
          t + 0.19,
          u,
          s.reaction,
          s.speaker === "other" ? info.mouth[local] : "X",
        );
      });
    pose((partner ? -space : 0) + drift, 0, 0, () =>
      actor(
        people.indexOf(s.person),
        a,
        t,
        u,
        s.mood,
        s.speaker === "lead" ? info.mouth[local] : "X",
      ),
    );
    if (a === "pass" && duo)
      pose(-18 + 36 * u, -176 - 30 * sin(PI * u), 0, () =>
        item("ball", t, u, ""),
      );
  });
  c.restore();
  if (!by("captions").checked) return;
  c.font = "bold " + (tall ? 22 : 32) + "px sans-serif";
  c.textAlign = "center";
  let groups = [],
    str = "",
    limit = w * 0.83;
  for (let word of s.text.split(/\s+/)) {
    if (str && c.measureText(str + " " + word).width > limit) {
      groups.push(str);
      str = "";
    }
    str = (str + " " + word).trim();
  }
  groups.push(str);
  let start = Math.floor(u * Math.ceil(groups.length / 2)) * 2;
  let lines = groups.slice(start, start + 2),
    dy = tall ? 30 : 41;
  let len = Math.min(
    limit,
    Math.max(...lines.map((x) => c.measureText(x).width)),
  );
  rect(
    (w - len) / 2 - 15,
    676 - lines.length * dy,
    len + 30,
    lines.length * dy + 20,
    13,
    "#0e162ce8",
  );
  lines.forEach((x, j) => {
    c.fillStyle = "#fff7df";
    c.fillText(x, w / 2, 674 - (lines.length - 1 - j) * dy, limit);
  });
}
