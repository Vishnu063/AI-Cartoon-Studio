// Shadow pass uses the same joints as the cast, projected onto the wall.
let matte;
function projectActor(id,action,t,u,x,y,scale,flip,opacity) {
  if(!matte) {
    matte=document.createElement("canvas");
    matte.width=720;matte.height=1000;
  }
  const main=c;
  try {
    c=matte.getContext("2d");
    c.setTransform(1,0,0,1,0,0);
    c.clearRect(0,0,720,1000);
    c.save();
    c.translate(360,962);c.scale(2,2);
    actor(id,action,t,u,"serious","X",null,0,null,null,{shadow:true});
    c.restore();
    c.globalCompositeOperation="source-in";
    rect(0,0,720,1000,0,"#190f32");
    c.globalCompositeOperation="source-over";
  } finally { c=main; }
  pose(x,y,0,()=>{
    c.globalAlpha*=opacity;
    c.scale(flip?-scale:scale,scale);
    c.drawImage(matte,-180,-481,360,500);
  });
}
function fallingSign(p,t) {
  // Accelerate to first contact, then rebound with decreasing height.
  const fall=clamp(p), hit=Math.max(0,p-1);
  const lift=56*Math.abs(sin(hit*9))*Math.exp(-4*hit);
  const angle=.028*sin(t*2)+fall*.11+.12*sin(hit*17)*Math.exp(-5*hit);
  const ground=567-44*Math.cos(angle)-123*Math.abs(sin(angle));
  const y=75+(ground-75)*fall*fall-lift;
  for(const x of [442,590]){
    line(x,-100,x+fall*13,fall?17:65,6,"#302347");
    if(fall)line(x+13,17,x+25,24,4,"#302347");
  }
  pose(516,y,angle,()=>{
    rect(-123,-44,246,88,15,"#251731");
    rect(-117,-38,234,76,12,"#6f2845");
    const lit=p<1 || (hit<.3 && sin(64*hit)>0);
    c.shadowColor="#ff7247";c.shadowBlur=lit?14:0;
    type("MOTEL",0,19,55,lit?"#ffda83":"#ac6162");
    for(let d of [-1,1])for(let j=-4;j<=4;j++)dot(j*25,d*32,2.5,lit?W:"#64324a");
  });
  if(hit>0&&hit<1.5)for(let i=0;i<25;i++){
    const x=516+(rand(i)-.5)*(220+440*hit);
    const y=558-Math.max(0,(150+rand(i+90)*260)*hit-480*hit*hit);
    pose(x,y,i+hit*8,()=>rect(-5,-2,11,5,1,i%3?"#f39557":"#40233a"));
  }
}
function shadowBeat(s,t,u,info,k,tall){
  const a=s.action,id=people.indexOf(s.person),after=s.afterSign||["sigh","shadow pair","warning"].includes(a);
  // Match the actual dialogue timing after speech synthesis, including edited holds.
  const ahead=info.shadowStart??Math.max(.08,info.frames/30-.72);
  const q=ease((t-(a==="shadow dodge"?ahead:.14*info.frames/30))/.59);
  const leap=q>0 && q<1;
  const evade=a==="dodge"?q:after?1:0;
  const shade=a==="shadow dodge"?q:(a==="look up"||a==="dodge"||after?1:0);
  const px=516+271*evade+(s.castX||0), sx=842+220*shade;
  const fall=a==="dodge"?(u-.3)/.31:after?4:0;
  const shake=fall>1?Math.exp(-6*(fall-1))*12*sin(44*fall):0;
  const focus=a==="sigh"||a==="look up", pair=["shadow pair","warning"].includes(a);
  const zoom=tall?(focus?1.32:.49):focus?1.65+.16*ease(u):a==="shadow wave"?1+.13*ease(u):a==="warning"?1+.21*ease(u):1;
  const anchor=focus?px+35:tall?760:640;
  if(tall){
    drawWorld(s,t,u,false);
    rect(0,0,1280,720,0,"#0b122bbb");
  }
  c.translate(640,360+shake);c.scale(zoom,zoom);c.translate(-anchor,focus?-298:-360);
  drawWorld(s,t,u,false);
  if(a==="shadow pair"||a==="warning")
    projectActor(id,a==="warning"?"point":"stand",t,u,566,495,1.02,true,a==="warning"?.78:.78*ease((u-.25)/.42));
  const shadeAction=a==="shadow wave"?"wave":a==="warning"?"point":a==="shadow dodge"&&leap?"jump":"stand";
  projectActor(id,shadeAction,t,a==="shadow dodge"?q:u,sx,531,1.09,a==="warning",.78);
  fallingSign(Math.max(0,fall),t);
  const act=({dodge:leap?"jump":"stand","shadow wave":"stand","shadow dodge":"stand","shadow pair":"stand",warning:"stand",sigh:"talk"})[a]||a;
  pose(px,569+(s.castY||0),0,()=>{
    const size=1.18*(s.castScale||100)/100;
    c.scale(size,size);
    actor(id,act,t,a==="dodge"?q:u,s.mood,s.speaker==="lead"?info.mouth[k]:"X",null,0,null,null,
      {idle:s.idle,target:{x:a==="warning"?-6:6,y:a==="look up"?-8:0},view:s.view,open:s.speaker==="lead"?articulatedMouth(info.mouth,k):undefined});
  });
  if(pair&&a==="warning"){
    c.save();c.globalAlpha=.36*ease((u-.63)/.37);
    oval(60,450,240,396,"#120e2b");c.restore();
  }
}

const overlays=new Map();
async function loadOverlay(data){
  if(overlays.has(data))return overlays.get(data);
  if(typeof data!=="string"||!/^data:image\/(png|webp|jpeg);base64,/.test(data)||data.length>8000000)
    throw Error("Use a PNG, JPEG or WebP under 6 MB.");
  const image=new Image();image.src=data;await image.decode();
  overlays.set(data,image);return image;
}
function drawOverlay(s,t,u){
  const image=overlays.get(s.overlay);
  if(!image||s.artMove==="right hand"&&rigNames.includes(s.person))return;
  const w=320*(s.objectScale||50)/100, h=w*image.height/image.width;
  const drop=s.artMove==="drop", roll=s.artMove==="roll";
  const x=640+(s.artX||0)+(roll?420*(u-.5):0);
  let y=360+(s.artY||0);
  if(s.artMove==="float")y+=14*sin(t*3);
  if(drop){
    const floor=560-h/2, start=Math.min(floor,y-200);
    const flight=Math.sqrt(Math.max(.01,2*(floor-start)/1050));
    let time=t, speed=flight*1050;
    if(t<=flight)y=start+525*t*t;
    else{
      time-=flight; speed*=.51;
      while(speed>6 && time>2*speed/1050){time-=2*speed/1050;speed*=.51;}
      y=speed<=6?floor:floor-speed*time+525*time*time;
    }
  }
  pose(x,y,roll?840*u/w:0,()=>c.drawImage(image,-w/2,-h/2,w,h));
}
function checkSeven(found){
  let owner="",place="",mobile="";
  scenes.forEach((s,i)=>{
    if(s.imageScene){owner="";place="";mobile="";return;}
    const key=s.place+" "+s.setting;
    const issue=text=>found.push({i,text});
    if(key!==place){owner="";mobile="";}
    if(["give phone","return phone"].includes(s.action)){
      const giver=s.action==="give phone"?"lead":"partner";
      if(mobile && mobile!==giver)issue("Wrong phone holder. Reverse the handoff.");
      if(s.call!=="none" || s.prop!=="none")issue("Clear the separate call or prop before handing over the phone.");
      mobile=giver==="lead"?"partner":"lead";
    }else if(["lead screen","partner screen"].includes(s.prop)){
      const holder=s.prop.split(" ")[0];
      if(mobile && mobile!==holder)issue("Phone changed hands without a handoff.");
      mobile=holder;
    }else mobile="";
    place=key;
    if(s.place==="world"&&!s.setting)issue("Name the generated location.");
    if(s.setting==="dusk roof"&&!worldArt.has(s.setting))issue("Rooftop plate missing. Rebuild or supply a backdrop.");
    if(s.speaker!=="narrator"&&s.volume===0)issue("Character dialogue is muted.");
    if(s.view==="back" && s.speaker==="lead")issue("The lead is speaking with their back turned.");
    if(s.zoom>145 && s.camera.includes("close"))issue("Check the face crop.");
    if(Math.abs(s.castY||0)>100)issue("Check foot contact after moving the cast.");
    if(i && s.text===scenes[i-1].text)issue("Repeated line. Check whether intentional.");
    if(["pass","return","throw ball","throw back"].includes(s.action)){
      const giver=["pass","throw ball"].includes(s.action)?"lead":"other";
      if(owner&&owner!==giver)issue("Wrong ball holder. Reverse this exchange.");
      owner=giver==="lead"?"other":"lead";
    }else if(s.prop==="partner ball")owner="other";
    else if(s.prop==="ball")owner="lead";
    else owner="";
  });
}

// Advisory checks use the same normalized key positions as the renderer.
function reviewMotion(found){
  scenes.forEach((s,i)=>{
    if(s.imageScene)return;
    const warn=text=>found.push({i,text});
    const info=times[i], keys=s.keys||[];
    const pair=["hug","give phone","return phone","pass","return","handshake","high five","help up","throw ball","throw back"].includes(s.action);
    const locked=pair||s.action==="close door"||tablePose(s.action,s.prop,0)||["lead screen","partner screen"].includes(s.prop);
    if(locked&&keys.some(k=>k.x||k.y))warn("Position keys are locked during contact.");
    if(!locked){
      if(keys.some(k=>Math.abs(k.y)>8))warn("Vertical pose keys may lift feet off the floor.");
      if(!["walk","run","jump","sprint"].includes(s.action)){
        for(const role of ["lead","other"]){
          const xs=keys.filter(k=>k.role===role).map(k=>k.x);
          if(xs.length && Math.max(...xs)-Math.min(...xs)>15){warn("A stationary pose travels sideways. Check sliding feet.");break;}
        }
      }
      if(s.other!=="none"&&keys.some(k=>{
        const a=poseAt(keys,"lead",k.at),b=poseAt(keys,"other",k.at);
        return 390+(b?.x||0)-(a?.x||0)<125;
      }))warn("The actors may overlap or cross. Check their poses.");
    }
    if(s.other==="none"&&s.prop==="partner screen")warn("The phone has no partner to hold it.");
    if(s.other==="none"&&keys.some(k=>k.role==="other"))warn("Partner keys have no actor.");
    if(i>=2&&s.action!=="stand"&&s.action!=="talk"&&scenes.slice(i-2,i).every(p=>p.action===s.action))warn("Same movement three times in a row.");
    if(info.clipped)warn("The mix reached its limiter. Lower the voice, effects or music.");
    if(info.frames/30<=s.effectDelay && s.effect!=="none")warn("Effects start after the shot ends.");
    if(info.spoken && s.speaker!=="narrator" && by("voice").value!=="silent" &&
       (info.mouth.length!==info.frames||!/[A-H]/.test(info.mouth)))warn("Missing or incomplete mouth timing.");
  });
}
