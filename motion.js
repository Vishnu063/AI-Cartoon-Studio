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
  const h=4*q*(1-q)*Math.min(130,225*flight*flight);
  const x=dir*((2*q-1)*92-35*(1-wind)+35*settle);
  const y=-160-48*(wind-settle)-h+17*sin(PI*settle);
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
    rect(-15,-31,30,62,5,N);
    rect(-12,-28,24,51,3,"#348397");
    dot(0,-13,6,M);
    line(-5,6,5,6,3,W);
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
