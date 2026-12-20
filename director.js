// Offline shot planning. Store decisions as editable shot fields, never regenerate on playback.
const cityCues = {
  traffic:/\b(cars?|traffic|taxi|taxis)\b/i,
  flock:/\b(birds?|pigeons?|sparrows?|flock)\b/i,
  drops:/\b(rain|raindrops?|raining)\b/i,
  clock:/\bclock[ -]?tower\b/i
};
const freezeCue=/\b(frozen|froze|freeze[sd]?|stopped moving|time (?:stops?|stopped|stood still)|stop(?:ped)? time|stuck in midair)\b/i;
const playCue=/\b(unfroze|unfreeze|resumed|moving again|time (?:restarted|started|returned)|back to normal)\b/i;
const pressCue=/\b(?:press(?:ed|ing|es)?|push(?:ed|ing|es)?|tap(?:ped|ping|s)?)\b.{0,32}\b(?:button|watch|it)\b/i;
const runningCue=/\b(runs?|ran|running|sprint(?:s|ed|ing)?)\b/i;
const avenue=s=>s.place==="world" && /^city avenue\b/.test(s.setting) && !worldArt.has(s.setting);
const hasFeature=(s,key)=>avenue(s)&&s.setting.split(" ").includes(key);

function planVisuals(shots,raw) {
  let frozen=false, active=false, night=false, watch=false;
  const features=new Set();
  const clockStory=shots.some(v=>cityCues.clock.test(v.text)||freezeCue.test(v.text)||pressCue.test(v.text));
  for (const [i,s] of shots.entries()) {
    const words=raw[i]?.direction||s.text;
    const urban=s.place==="street" || s.place==="world" && /^city(?: (?:sunset|night|day|rain|dusk))?$/.test(s.setting)
      || (s.place==="tower" && (active||cityCues.clock.test(words)));
    if(/\b(my|his|her|a|the|your|wrist) watch\b/i.test(words)||s.action==="check watch")watch=true;
    if(!urban) {
      active=false;features.clear();
      if(watch && pressCue.test(words) && s.other==="none" && s.call==="none" && ["none","watch"].includes(s.prop)){
        s.prop="watch press";s.camera="object";s.effect="chime";s.action="press";
      }
      continue;
    }
    if(/night|midnight/.test(s.setting)||s.sky==="midnight"||/\bnight fell\b/i.test(words))night=true;
    if(/sunset|daylight|sunrise/i.test(s.setting+" "+words))night=false;
    if(freezeCue.test(words))frozen=true;
    if(playCue.test(words))frozen=false;
    const seen=Object.keys(cityCues).filter(key=>cityCues[key].test(words));
    for(const key of seen)features.add(key);
    if(/rain stopped|stopped raining/i.test(words))features.delete("drops");
    if(/\b(time|everyone|everything|world)\b/i.test(words)&&freezeCue.test(words)) {
      features.add("traffic");features.add("flock");
    }
    if(!features.size&&!active&&!watch)continue;
    if(!active && !features.size && !clockStory)continue;
    active=true;
    s.place="world";
    s.setting=["city avenue",night?"night":"sunset",...features,frozen?"paused":"live"].join(" ");
    if(features.has("drops"))s.ambience=frozen?"quiet":"rain";
    if(s.prop==="watch"&&watch)s.prop="none";
    if(s.other!=="none"||s.call!=="none" || !["none","watch"].includes(s.prop))continue;
    if(/checked (?:my |his |her |the )?watch/i.test(words)&&leads9.includes(s.person))s.action="check watch";
    if(watch && /second hand|watch.*tick/i.test(words)){
      s.prop="watch face";s.camera="object";s.effect="clock";
    }else if(watch && /button.*glow/i.test(words)){
      s.prop="watch light";s.camera="object";
    }else if(watch&&pressCue.test(words)){
      s.prop="watch press";s.camera="object";s.effect="chime";s.action="press";
    }else if(runningCue.test(words)||["run","sprint","hurry"].includes(s.action)){
      s.action=s.action==="sprint"?"sprint":"run";
      s.camera="track";s.view="profile";s.effect="footsteps";
    }else if(seen.length||freezeCue.test(words)){
      s.camera="wide";
      if(frozen && seen.length===1 && s.speaker==="narrator" && i>0 && !playCue.test(words)){
        s.prop="detail "+seen[0];s.camera="object";
      }
      if(seen.includes("flock")||seen.includes("clock"))s.action="look up";
    }else if(s.action==="check watch"){s.camera="push";s.effect="clock";}
    else if(s.camera==="auto"&&s.speaker!=="narrator")s.camera="lead close";
  }
}

function visualReview(s,issue){
  if(s.prop.startsWith("detail ")&&!hasFeature(s,s.prop.slice(7)))issue("Street detail missing. Restore its avenue setting or clear the insert.");
  if(s.direction && !s.artPrompt && !avenue(s) && s.place==="street" && ["stand","talk"].includes(s.action))
    issue("Check this direction against the default street: "+s.direction.slice(0,110));
  if(s.visualNote)issue(s.visualNote);
  if(s.frameIssue)issue("Frame review: "+s.frameIssue);
  if(s.artPrompt && !worldArt.has(s.setting))issue("Generated backdrop is missing.");
  const beat=s.direction||s.text;
  const labels={traffic:"cars",flock:"birds",clock:"clock tower",drops:"rain"};
  for(const [key,re] of Object.entries(cityCues)){
    if(!re.test(beat)||worldArt.has(s.setting))continue;
    if(key==="drops" && (s.sky==="rain"||/rain|storm/.test(s.setting)))continue;
    if(!hasFeature(s,key))issue("Verify "+labels[key]+" on screen or add artwork.");
    else if(s.camera.includes("close")||s.zoom>128||s.prop==="watch press")
      issue("Check the crop for "+labels[key]+".");
  }
  if(avenue(s)&&freezeCue.test(s.text)&&!hasFeature(s,"paused"))issue("Freeze the street by replacing live with paused.");
  if(pressCue.test(s.text)&&/watch|button/i.test(s.text)&&s.prop!=="watch press")
    issue("Check finger contact. Choose watch press for a wrist button.");
  if(runningCue.test(s.text)&&!["run","sprint","hurry","chase"].includes(s.action))issue("Check the running action.");
}

// A persistent street with independent camera, scenery and world time.
function avenueMotion(s,t,u,tall,scale,duration){
  const stride=s.action==="walk"?132:352;
  const travel=t*stride;
  const across=Math.min(tall?78:340,duration*stride);
  const visible=Math.min(travel,across*u);
  return {travel, x:visible-across/2,
    scroll:(travel-visible)*scale};
}

function avenueCar(x,y,color){
  pose(x,y,0,()=>{
    oval(0,6,143,12,"#0a122a77");
    path("M-125 -14 L-121 -62 L-79 -70 Q-43 -123 27 -108 L78 -70 L118 -60 Q135 -54 130 -14Z",color,N,4);
    path("M-63 -71 Q-39 -104 17 -99 L55 -71Z","#244361",N,3);
    line(-13,-99,-13,-71,5,color);
    line(-108,-59,96,-59,3,"#ffffff70");
    rect(-11,-52,24,5,2,N);
    rect(96,-52,32,14,5,W);rect(-123,-53,16,16,3,R);
    for(const d of [-77,76]){dot(d,-16,26,N);dot(d,-16,15,"#9ab6c8");dot(d,-16,7,"#354964");}
  });
}
function avenueClock(x,t){
  pose(x,0,0,()=>{
    rect(-73,147,146,340,3,"#40263d");
    rect(-66,159,112,330,2,"#b25d45");
    for(let i=0;i<4;i++)rect(-51+i*24,263,12,149,6,"#693949");
    rect(-86,228,172,15,2,G);
    shape([-99,133,0,20,99,133],"#20314a",N,4);
    line(0,13,0,42,5,G);dot(0,14,7,G);
    rect(-89,125,178,104,4,"#673943");
    dot(0,178,62,N);dot(0,178,56,G);dot(0,178,51,W);
    for(let j=0;j<12;j++)dot(43*cos(j*PI/6),178+43*sin(j*PI/6),3,N);
    line(0,178,-4,206,7,N);line(0,178,36,178,5,N);
    line(0,178,41*sin(t*PI/30),178-41*cos(t*PI/30),2,R);dot(0,178,5,R);
  });
}
function avenueSet(s,t,u,tall,scroll){
  const time=hasFeature(s,"paused")?0:t;
  const focus={
    "detail traffic":[340,425,2.45],
    "detail flock":[440,105,1.85],
    "detail drops":[643,240,1.38],
    "detail clock":[tall?742:1030,178,1.8]
  }[s.prop];
  c.save();
  if(focus){
    const [x,y,scale]=focus;
    const z=(tall?1:scale)*(1+.12*ease(u));
    c.translate(640,330);c.scale(z,z);c.translate(-x,-y);
  }
  const night=hasFeature(s,"night");
  worldSet(night?"city night":"city sunset",time,0,false);
  rect(-400,430,2200,300,0,grad(430,300,"#262841","#485674","#21243d"));
  if(hasFeature(s,"clock"))avenueClock((tall?742:1030)+(1-u)*(scroll?155:0),time);
  for(let j=-2;j<12;j++){
    const x=j*156-scroll%156;
    rect(x,507,91,6,2,"#ffecae99");
    line(x,605,x-56,723,2,"#151c3955");
  }
  if(hasFeature(s,"traffic")){
    for(let j=-2;j<5;j++){
      const x=340+j*702+(time*140-scroll*.7)%702;
      avenueCar(x,482,j%2?"#138f9b":"#f77150");
    }
  }
  rect(-410,539,2200,11,1,"#ffdaaa");
  rect(-410,550,2200,190,0,grad(550,180,"#646780","#292c47"));
  for(let i=-2;i<11;i++){
    const x=173*i-scroll%173;
    line(x,551,x-68,720,3,"#2f3349");
    line(x,556,x-63,714,1,"#b6bdc760");
  }
  if(hasFeature(s,"flock")){
    for(let j=0;j<6;j++){
      const x=(j*96+time*62+220)%1390-20;
      pose(x,95+43*sin(j*4),-.12,()=>{
        const flap=26*cos(time*7+j*.7);
        path("M-28 2 Q-20 "+(-flap)+" -7 -5 Q-3 -13 8 -5 Q21 "+(-flap)+" 32 -6 L8 7 L-18 12 L-10 5Z","#27324c",N,2);
        dot(9,-3,6,N);line(14,-4,19,-3,3,G);
      });
    }
  }
  if(hasFeature(s,"drops"))for(let i=0;i<145;i++){
    const x=rand(i)*1490-100,y=(rand(i+320)*790+time*530)%790-30;
    line(x,y,x-3,y+12,2,"#cdf6ffad");dot(x-3,y+12,2.6,"#cbf2ff");
  }
  c.restore();
}

// Shared contact point for finger, switch travel and illumination.
function watchInsert(s,u,tall){
  const spec=streetCast.find(a=>a.name===s.person);
  const ink=spec?.p[0]||"#312f38", cloth=spec?.p[3]||"#ffd229";
  const reach=ease((u-.07)/.42)-ease((u-.68)/.29);
  const depth=10*(ease((u-.49)/.08)-ease((u-.63)/.05));
  const glow=ease((u-.53)/.09);
  rect(-100,-120,1600,1020,0,grad(0,720,"#161e45","#396a7e",N));
  pose(640,353,-.12,()=>{
    const z=(tall?.72:1.26)*(1+.08*u);c.scale(z,z);
    line(-710,0,720,0,98,ink);
    rect(-800,-82,653,164,24,cloth);rect(-198,-84,56,168,18,cloth);
    rect(-147,-63,280,126,20,"#136e75");
    rect(-113,-116,226,232,58,N);
    rect(-100,-103,200,206,48,"#17acae");
    rect(-88,-91,176,182,42,"#0c2434");
    if(s.prop==="watch face"){
      dot(0,0,75,W);
      for(let i=0;i<12;i++)dot(64*cos(i*PI/6),64*sin(i*PI/6),4,N);
      line(0,0,-6,43,9,N);line(0,0,56,0,7,N);
      const a=-1.8+Math.floor(u*4)*PI/30;
      line(0,0,60*cos(a),60*sin(a),3,R);dot(0,0,6,N);return;
    }
    const color=s.prop==="watch press"&&glow>.5?M:R;
    halo(0,0,98,color);dot(0,0,65,N);dot(0,0,57,color);
    dot(0,depth,48,glow>.5?"#10897c":"#bd2a43");
    line(0,-21+depth,0,6+depth,7,W);
    c.beginPath();c.arc(0,depth+6,22,-1,PI+1);c.strokeStyle=W;c.lineWidth=6;c.stroke();
    if(s.prop==="watch light"){halo(0,0,72+76*u,R);return;}
    const x=188*(1-reach),y=-154*(1-reach)+depth;
    line(x+450,y-353,x+221,y-162,124,cloth);
    line(x+224,y-164,x+117,y-98,100,ink);
    for(let j=0;j<3;j++)line(x+124+j*26,y-91,x+96+j*31,y-45,38,ink);
    line(x+113,y-119,x,y,46,ink);
    line(x+100,y-118,x-6,y-9,6,"#ffffff35");
  });
}

// The model may select existing controls, never supply executable code or change dialogue.
const directorFields=["action","mood","reply","reaction","prop","view","camera","effect","ambience"];
async function localDirection(shots){
  const allowed=Object.fromEntries(directorFields.map(k=>[k,choices[k]]));
  const assets=new Map(), prompts=new Map();
  let previous=null;
  for(let i=0;i<shots.length;i+=6){
    const batch=shots.slice(i,i+6);
    message("Directing shots "+(i+1)+"–"+(i+batch.length)+" of "+shots.length);
    const {shots:plans}=await api("direct",{allowed,previous,shots:batch.map((s,j)=>({
      id:i+j,text:s.text,direction:s.direction,lead:s.person,partner:s.other,speaker:s.speaker,
      set:s.setting||s.place,action:s.action,prop:s.prop,camera:s.camera
    }))});
    for(const [j,s] of batch.entries()){
      const plan=plans[j], notes=[];
      if(typeof plan.missing==="string"&&plan.missing.trim())notes.push(plan.missing.slice(0,280));
      const locked=hasFeature(s,"paused")||s.call!=="none"||s.setting==="dusk roof"||s.prop!=="none";
      for(const key of directorFields){
        const value=plan[key];
        if(key==="prop" && typeof value==="string" && value.startsWith("detail ") && !avenue(s)){
          notes.push("Check the requested close-up against this backdrop.");continue;
        }
        if(!value || (locked && !["mood","reaction","ambience"].includes(key)))continue;
        if(!allowed[key].includes(value)){notes.push("Unsupported "+key+": "+String(value).slice(0,60));continue;}
        s[key]=value;
      }
      if(s.other==="none" && ["pass","return","handshake","high five","hug","give phone","return phone","throw ball","throw back"].includes(s.action)){
        s.other=s.person==="Orange hat"?"Blue cap":"Orange hat";
        s.camera="two shot";
      }
      const description=typeof plan.background==="string"?plan.background.trim().slice(0,580):"";
      if(description && s.setting!=="dusk roof"){
        if(hasFeature(s,"paused"))notes.push("Check generated scenery against the frozen action. Background objects are still.");

        if(!prompts.has(description)){
          message("Painting shot "+(i+j+1)+" of "+shots.length+" locally…");
          const {image}=await api("art",{prompt:"Cinematic cel animation, consistent clean shapes, layered lighting. "+description});
          const img=new Image();img.src=image;await img.decode();
          const plate=document.createElement("canvas");
          plate.width=img.width;plate.height=img.height;
          plate.getContext("2d").drawImage(img,0,0);
          const name="AI "+(i+j+1)+" · "+description.slice(0,78);
          assets.set(name,await decodeWorld(plate.toDataURL("image/jpeg",.94)));
          prompts.set(description,name);
        }
        if(s.prop.startsWith("detail "))s.prop="none";
        s.place="world";s.setting=prompts.get(description);s.artPrompt=description;
      }
      s.visualNote=notes.join(" ").slice(0,500);
      previous={text:s.text,background:description,action:s.action,person:s.person};
    }
  }
  for(const [name,asset] of assets)worldArt.set(name,asset);
}

async function inspectFrames(){
  const sheet=document.createElement("canvas"), ctx=sheet.getContext("2d");
  const width=cv.width>cv.height?384:216;
  sheet.width=width*3;sheet.height=Math.round(width*cv.height/cv.width);
  const captions=by("captions").checked;
  try{
    by("captions").checked=false;
    for(const [i,s] of scenes.entries()){
      message("Checking rendered shot "+(i+1)+" of "+scenes.length);
      for(const [j,at] of [.2,.56,.84].entries()){
        framed(s,Math.floor(times[i].frames*at),times[i],i);
        ctx.drawImage(cv,j*width,0,width,sheet.height);
      }
      const {issue}=await api("inspect",{beat:[s.direction,s.text].filter(Boolean).join(" — "),
        frame:sheet.toDataURL("image/jpeg",.87)});
      s.frameIssue=issue;
    }
  }finally{
    by("captions").checked=captions;
    paint(frame);reviewShots();
  }
}
