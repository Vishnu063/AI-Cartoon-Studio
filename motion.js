// Targets are in actor space, positive y down. Keep the elbow on one bend branch.
function joint(sx,sy,x,y,length,bend) {
  const dx=x-sx, dy=y-sy, dist=Math.hypot(dx,dy)||.001;
  const span=Math.min(dist,2*length);
  const h=Math.sqrt(Math.max(0,length*length-span*span/4))*bend;
  return {x:sx+(dx*span/2-dy*h)/dist, y:sy+(dy*span/2+dx*h)/dist,
          endX:sx+dx*span/dist, endY:sy+dy*span/dist};
}
function pitchBall(u,seconds,reverse) {
  const flight=Math.min(.74,seconds*.55), start=(seconds-flight)/2;
  const q=clamp((u*seconds-start)/flight), dir=reverse?-1:1;
  const wind=ease(u*seconds/start), settle=ease((u*seconds-start-flight)/start);
  // Gravity in actor-space units per second squared. Match release and
  // catch position, then absorb the incoming velocity at the wrist.
  const h=.5*1800*flight*flight*q*(1-q);
  const recoil=sin(PI*settle)*Math.exp(-2*settle);
  const x=dir*((2*q-1)*92-35*(1-wind)+35*settle+16*recoil);
  const y=-160-48*(wind-settle)-h+24*recoil;
  return {x,y,grip(lead) {
    const giver=lead!==reverse, side=lead?1:-1;
    const hold=giver?1-ease(q*3):ease((q-.69)/.31);
    const tx=Math.min(112,195+side*x-15);
    return {x:tx*hold+(1-hold)*(giver?80:94),y:(y+10)*hold+(1-hold)*(giver?-174:-201)};
  }};
}
// Independent approach, contact, and lift. The same transform holds the device at the ear.
function deskMotion(u) {
  const reach=ease((u-.08)/.35), lift=ease((u-.5)/.39);
  return {x:108-46*lift,y:-154-98*lift-17*sin(PI*lift),
    handX:52+56*reach-46*lift,handY:-123-31*reach-98*lift-17*sin(PI*lift),
    tilt:1.57-1.38*lift, curl:ease((u-.39)/.1),bend:reach-lift};
}
function phoneDesk(p,skin) {
  rect(67,-134,211,14,5,"#6b422e");
  rect(67,-137,211,7,4,"#ecaf6a");
  for(const x of [80,252])rect(x,-121,13,121,3,"#484255");
  pose(p.x,p.y,p.tilt,()=>{
    if(p.kind)tableItem(p);
    else if(p.tilt<.5){
      rect(-15,-31,30,62,5,N);rect(-12,-28,24,56,4,"#494562");
      rect(-10,-26,10,15,3,N);dot(-5,-21,3,"#748799");
    }else{
    rect(-15,-31,30,62,5,N);
    rect(-12,-28,24,51,3,"#348397");
    dot(0,-13,6,M);
    line(-5,6,5,6,3,W);
    }
    if(p.curl)for(let j=0;j<3;j++)line(-16,j*6,-16+15*p.curl,j*6-2,5,skin);
  });
}
function eyeTarget(lead,exchange,desk,held,duo) {
  if(exchange)return {x:7,y:clamp((exchange.y+290)/112)*9-3};
  if(desk)return {x:6,y:7*desk.bend};
  if(["ball","radio","compass"].includes(held))return {x:5,y:7};
  return duo?{x:6,y:0}:null;
}
function articulatedMouth(sequence,k) {
  const size={A:0,B:2,C:5,D:10,E:7,F:4,G:2,H:5,X:0};
  const key=sequence[k]||"X";
  if(key==="X"||key==="A")return 0;
  return .65*size[key]+.2*(size[sequence[k-1]]||0)+.15*(size[sequence[k+1]]||0);
}

// Door is behind the entering actor. The lintel and jamb mask the edges.
function doorway(progress) {
  const swing=ease(progress/.36);
  rect(-224,-386,254,395,7,N);
  rect(-211,-372,228,371,3,"#ffe1a6");
  const x=-211+228*(1-swing), y=54*swing;
  shape([-211,-372,x,-372+y,x,-y,-211,0],"#955840",N,4);
  if(swing<.94)dot(x-23*(1-swing),-173,8,G);
  rect(-224,-4,254,10,2,"#623e38");
}
function chair(seat) {
  rect(-61,-181,21,122,9,"#703d37");
  rect(-64,-185,28,81,10,"#388c94");
  for(const x of [-45,31])rect(x,-seat,11,seat,3,"#703d37");
  rect(-61,-seat-9,118,20,9,"#276973");
}

// Work in shared stage coordinates. Only convert to the two rigs at the wrists.
function contactPose(s,u,space) {
  const scale = lead => s.child===(lead?"lead":"other") ? .8 : 1;
  const a=s.action, mobile=a==="give phone"||a==="return phone";
  const parked=["lead screen","partner screen"].includes(s.prop);
  const reverse=mobile?a==="return phone":s.prop==="partner screen";
  const high=a==="high five", shake=a==="handshake", hug=a==="hug";
  if(!mobile&&!parked&&!high&&!shake&&!hug)return null;
  const reach=ease((u-.09)/.33), leave=ease((u-.56)/.36);
  const hold=reach-leave;
  const rest=lead=>(lead?-1:1)*(space-68*scale(lead));
  let x=0,y=-175;
  if(mobile||parked){
    const from=!reverse;
    x=parked?rest(from):rest(from)*(1-reach)+rest(!from)*leave;
    y=parked?-182*scale(from):-182*(scale(from)*(1-reach)+scale(!from)*leave)-178*hold;
  }else if(high)y=s.child==="none"?-264:-214;
  else if(shake)y=-158+7*hold*sin(5*PI*(u-.42));
  const amount=lead=>parked?Number(lead!==reverse):mobile?(lead!==reverse?1-leave:reach):hold;
  return {x,y,phone:mobile||parked,amount,grip(lead){
    const f=amount(lead), z=scale(lead);
    if(!f&&parked)return null;
    const targetX=hug?space+32:space+(lead?x:-x)-(this.phone?19:high?15:10)*z;
    return {x:49+(targetX/z-49)*f,y:-115+((y+(this.phone?8:0))/z+115)*f};
  }};
}
function sharedPhone(contact,s){
  const {x,y}=contact;
  pose(x,y,0,()=>{
    rect(-14,-26,28,52,5,"#100e21");
    rect(-11,-23,22,46,4,"#60d6ef");
    rect(-6,-23,12,3,1,"#14102a");
    dot(0,-6,5,"#fff9eb");
    oval(0,4,8,4,"#fff9eb");
    for(const lead of [true,false]){
      const f=contact.amount(lead);
      if(f<.91)continue;
      const skin=streetCast.find(p=>p.name===(lead?s.person:s.other))?.p[0]||"#bd805b";
      const d=lead?-1:1;
      for(let j=0;j<3;j++)line(d*16,6+j*5,d*(15-7*ease((f-.91)/.09)),5+j*5,5,skin);
    }
  });
}

// Anticipation, free flight, impact and recovery share one normalized clock.
function jumpPose(u){
  if(u<.16)return {lift:15*ease(u/.16),feet:0};
  if(u<.22)return {lift:15*(1-ease((u-.16)/.06)),feet:0};
  if(u<.78){
    const q=(u-.22)/.56, h=4*q*(1-q);
    return {lift:-87*h,feet:-106*h};
  }
  return {lift:13*Math.sin(Math.PI*(u-.78)/.22)**2,feet:0};
}
function blendPose(from,to,q){
  return to.map((v,i)=>from[i]+(v-from[i])*ease(q));
}

// Reversible table pickup. Fingers close before the object leaves the tabletop.
function tablePose(action,prop,u){
  const match=/^(pick up|put down) (cup|book|hammer|phone)$/.exec(action);
  if(!match&&!["held cup","held book","held hammer","desk phone"].includes(prop))return null;
  const kind=match?match[2]:prop.split(" ")[1];
  const q=match?(match[1]==="put down"?1-u:u):1;
  const p=deskMotion(q);
  if(kind==="phone")return p;
  const lift=ease((q-.5)/.39);
  p.y=-159-38*lift-16*sin(PI*lift);
  p.handY=p.y+36*(1-ease((q-.08)/.35));
  p.tilt=-.17*lift;
  p.kind=kind;
  return p;
}
function tableItem(p){
  if(p.kind==="cup"){
    ring(16,0,9,"#eafaff",5);
    rect(-16,-19,32,41,7,"#52cac0");
    oval(0,-17,16,5,"#eaffff");oval(0,-17,13,3,"#71372c");
  }else if(p.kind==="book"){
    rect(-19,-24,38,46,3,"#9d3447");rect(-15,14,34,6,2,paper);
    line(-12,-23,-12,13,3,"#e99163");star(3,-5,8,G);
  }else{
    rect(-5,-32,10,54,3,"#cc753c");rect(-22,-40,44,17,3,"#283650");
    rect(-24,-42,9,21,2,"#b2c8dc");
  }
}

// Pose keys use a fraction of shot duration so a voice retake keeps the animation.
const keyBounds={x:420,y:220,lean:35,left:100,right:100};
for(const hand of ["left","right"])
  for(const digit of ["Thumb","Index","Middle","Ring","Little"])keyBounds[hand+digit]=100;
function cleanKeys(input){
  if(!Array.isArray(input))return [];
  return input.slice(0,400).filter(k=>k&&["lead","other"].includes(k.role)&&Number.isFinite(k.at))
    .map(k=>{
      const key={role:k.role,at:Math.max(0,Math.min(1,k.at))};
      for(const [field,max] of Object.entries(keyBounds))
        key[field]=Number.isFinite(k[field])?Math.max(-max,Math.min(max,k[field])):0;
      return key;
    }).sort((a,b)=>a.at-b.at);
}
function poseAt(keys,role,u){
  const track=keys?.filter(k=>k.role===role);
  if(!track?.length)return null;
  const b=track.find(k=>k.at>=u);
  if(!b)return track.at(-1);
  const a=track[track.indexOf(b)-1];
  if(!a)return b;
  const f=ease((u-a.at)/(b.at-a.at));
  return Object.fromEntries(Object.keys(keyBounds).map(k=>[k,a[k]+(b[k]-a[k])*f]));
}

// Foreshortened door. The knob and reaching hand use the same stage point.
function hallDoor(u,child){
  const z=child ? .8 : 1;
  const closed=ease((u-.2)/.56);
  const reach=ease(u/.19)-ease((u-.8)/.2);
  const knob=109-56*closed, y=-165*z;
  rect(18,-383,194,384,4,N);
  rect(26,-374,178,371,2,"#ffe7ac");
  const x=knob-23;
  rect(x,-374,204-x,371,2,"#763c38");
  for(const top of [-352,-140])rect(x+12,top,180-x,113,3,"#9e5546");
  rect(knob-7,y-16,14,32,4,"#482831");
  dot(knob,y,10,G);
  return {x:44*(1-reach)+(knob/z-7)*reach,y:-119-46*reach};
}

// Distance-driven contact followed by heel recovery, knee drive and landing.
function runningFoot(phase,stride){
  const stance=.34,half=stance*stride/2;
  if(phase<=stance)return {x:half-phase*stride,up:0,tilt:0};
  const q=(phase-stance)/(1-stance);
  const arc=Math.sin(Math.PI*q);
  return {
    x:half*(2*q*q*(3-2*q)-1)-stride*(1-stance)*q*(1-q)*(1-2*q)-28*Math.sin(2*Math.PI*q)*arc,
    up:arc*arc*(59+26*Math.cos(Math.PI*q)),
    tilt:arc*(.34+.85*Math.cos(Math.PI*q))
  };
}
function runningArm(side,cycle){
  const swing=-side*Math.cos(2*Math.PI*(cycle-.04));
  const upper=.92*swing-.35, lower=upper+1.47;
  const ex=side*17+51*Math.sin(upper),ey=-72+51*Math.cos(upper);
  return {ex,ey,x:ex+48*Math.sin(lower),y:ey+48*Math.cos(lower)};
}
