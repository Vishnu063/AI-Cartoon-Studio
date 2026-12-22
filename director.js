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
    if(/checked (?:my |his |her |the )?watch/i.test(words)&&rigNames.includes(s.person))s.action="check watch";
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
  if(!s.brief && s.direction && !s.artPrompt && !avenue(s) && s.place==="street" && ["stand","talk"].includes(s.action))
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
  if(pressCue.test(s.text)&&/watch|button/i.test(s.text)&&s.prop!=="watch press"&&!s.brief?.cuts?.some(c=>c.prop==="watch press"))
    issue("Check finger contact. Choose watch press for a wrist button.");
  if(runningCue.test(beat)&&!(s.brief?.cuts||[s]).some(v=>["run","sprint","hurry","chase"].includes(v.action)))issue("Check the running action.");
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
      const x=340+j*702+((focus&&s.prop==="detail traffic"?time*35:time*140)-scroll*.7)%702;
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
  if(hasFeature(s,"people")&&!focus)for(let j=0;j<6;j++){
    const px=((j*247+time*52-scroll*.6)%1482+1482)%1482-80;
    pose(px,505,0,()=>{
      c.scale(.51,.51);
      actor(31+j,"walk",time+j,.4,"happy","X",null,0,time*102+j*43,null,{idle:time?"natural":"still"});
    });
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
      id:i+j,text:s.text,direction:s.direction,
      fields:s.brief?{action:s.brief.action,environment:s.brief.environment,camera:s.brief.camera,sound:s.brief.sound}:undefined,
      lead:s.person,partner:s.other,speaker:s.speaker,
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
      if(!s.brief && s.other==="none" && ["pass","return","handshake","high five","hug","give phone","return phone","throw ball","throw back"].includes(s.action)){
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
      if(s.brief && !s.brief.shadowActive && !s.brief.cuts.some(v=>v.fx||v.prop||v.cutaway) && Array.isArray(plan.cuts)&&plan.cuts.length){
        const checked=[];
        for(const item of plan.cuts.slice(0,32)){
          if(!item||!allowed.action.includes(item.action)||!allowed.camera.includes(item.camera)){
            notes.push("AI suggested a cut outside the supported controls.");continue;
          }
          const cut={action:item.action,camera:item.camera};
          for(const key of ["mood","view","prop","reply","reaction"])
            if(allowed[key].includes(item[key]))cut[key]=item[key];
          if(pairedMoves.has(cut.action)){
            cut.other=s.person==="Orange hat"?"Blue cap":"Orange hat";cut.camera="two shot";
          }
          checked.push(cut);
        }
        if(checked.length===plan.cuts.length){
          s.brief.cuts=checked;
          s.action=checked[0].action;s.camera=checked[0].camera;
          if(s.artPrompt || !s.visualNote.includes("placeholder"))s.visualNote="";
        }
      }
      if(s.brief && !s.brief.shadowActive && s.brief.cuts.length===1 && !s.brief.cuts[0].cutaway && !s.brief.cuts[0].fx && !s.brief.cuts[0].prop)
        s.brief.cuts[0].action=s.action;
      s.visualNote=[s.visualNote,...notes].filter(Boolean).join(" ").slice(0,500);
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

// Compile production notes independently of the narrator's words.
// Resolve only known locations. Unmatched narration inherits the previous set.
function inferSet13(action, narration){
  const rules=[
    ["aircraft cabin",/\b(?:cabin window|airplane cabin|plane cabin|aircraft cabin|passenger seat|inside (?:a |the )?(?:plane|aircraft))\b/i],
    ["aircraft cockpit",/\bcockpit\b/i],
    ["bedroom",/\b(?:bedroom|wakes? up|in bed)\b/i],
    ["city street",/\b(?:traffic|pedestrians?|clock tower|crosswalk|city street)\b/i],
    ["cafe",/\bcaf[eé]\b/i]
  ];
  for(const text of [action,narration]){
    if(!text)continue;
    const known=rules.find(([,pattern])=>pattern.test(text));
    if(known)return known[0];
    const set=orderedCues(text,setRules)[0];
    if(set==="world"){
      const word=text.match(/\b(forest|jungle|woods|lake|ocean|river|desert|arctic|snow|mars|dunes?|winter|city|skyline|town|street|storm|bus stop)\b/i);
      if(word)return word[0].toLowerCase();
    }else if(set)return set;
  }
  return "";
}
function sceneDirections(shots){
  let previous=null,place="street", setting="", paused=false, bubble=false;
  const seen=new Set();
  for(const s of shots){
    const b=s.brief, originalAction=b.action;
    const track=splitShadow14(originalAction,s.text,previous);
    if(track)b.action=track.lead;
    const act=b.action||s.text, camera=b.camera||"", sound=b.sound||"";
    if(!b.environment){
      const location=inferSet13(b.action,s.text);
      if(location)b.environment=location;
    }
    const words=act, where=b.environment||act;
    const returns=/resume|moving again|fly again|returns to normal|time returns|starts ticking/i.test(words);
    const stops=/freez|frozen|motionless|everything stops|stationary cars/i.test(words);
    if(returns)paused=false;
    else if(stops)paused=true;
    if(/bedroom|wakes? up/i.test(where)){place="home";setting="bedroom";}
    else if(/caf[eé]/i.test(where)&&!/street/i.test(where)){place="mall";setting="cafe";}
    else if(/street|city|pedestrian|clock tower|road/i.test(where)){place="street";setting="";}
    else {
      const match=places.find(p=>new RegExp("\\b"+p+"\\b","i").test(where));
      if(match){place=match;setting="";}
    }
    for(const [key,re] of Object.entries(cityCues))if(re.test(words+" "+where))seen.add(key);
    if(/pedestrians?|crowd|shoppers|friends/i.test(where))seen.add("people");
    if(place==="street" && seen.size){
      s.place="world";s.setting=["city avenue",/night/i.test(where)?"night":"sunset",...seen,paused?"paused":"live"].join(" ");
    }else {s.place=place;s.setting=setting;}
    if(/protective bubble|energy sphere/i.test(words))bubble=true;
    if(returns)bubble=false;
    b.bubble=bubble;
    s.mood=/terrified|frightened|desperate|struggle/i.test(words)?"terrified":/sad|lonel|nobody responds/i.test(words)?"sad":/smil|excit|enjoy|laugh/i.test(words)?"happy":/relief/i.test(words)?"relieved":"curious";
    s.camera=/track/i.test(camera)?"track":/low.angle/i.test(camera)?"low":/slow zoom/i.test(camera)?"slow zoom":/wide/i.test(camera)?"wide":/close/i.test(camera)?"lead close":/aerial/i.test(camera)?"bird view":"push";
    s.effect=/alarm|beep/i.test(sound)?"ring":/clock|tick/i.test(sound)?"clock":/footstep/i.test(sound)?"footsteps":/impact|heartbeat/i.test(sound)?"impact":/pulse|wave|sliding/i.test(sound)?"whoosh":/click|electronic/i.test(sound)?"chime":"none";
    s.ambience=/rain/i.test(sound)?"rain":/wind/i.test(sound)?"wind":"quiet";
    b.score=/sad|lonely|melanchol/i.test(sound)?"Quiet":/tension|energetic/i.test(sound)?"Pulse":/music|orchestral/i.test(sound)?"Wonder":/silence/i.test(sound)?"Off":"";
    const cuts=[];
    const add=(action,extra={})=>cuts.push({action,...extra});
    const watch=(kind,fx="")=>add("check watch",{prop:"watch "+kind,camera:"object",fx});
    const detail=Object.entries(cityCues).filter(([,re])=>re.test(words+" "+(b.environment||"")));
    if(/butterfly/i.test(act)&&/fountain/i.test(act)){
      add("look up",{fx:"park",camera:"wide"});
      add("lower head",{camera:"pull"});
    }else if(/countdown|counting down/i.test(words)){
      for(const card of ["3","2","1"])add("check watch",{prop:"watch face",fx:"count",count:card});
      add("step back",{fx:"gold",camera:"wide"});
    }else if(/press/i.test(act)&&/button|watch/i.test(words)){
      const error=/error|repeated|nothing happens/i.test(words);
      const hidden=/stranger|hide .*face/i.test(words+" "+camera);
      if(hidden)watch("light","hidden");
      else if(/walk/i.test(act))add("walk",{camera:"track",live:true});
      else if(error)add("check watch",{camera:"push"});
      watch("press",hidden?"twist":error?"error":"");
      if(error){add("gasp",{camera:"lead close"});watch("press","error");}
      else if(stops&&!hidden)add("check watch",{fx:"blue",camera:"wide"});
    }else if(/protective bubble|energy sphere/i.test(words)){
      watch("light","charge");add("stretch",{fx:"bubble",camera:"wide"});
    }else if(/molecules|microscopic/i.test(words)){
      add("stand",{fx:"molecules"});add("gasp",{fx:"lungs",camera:"push"});
    }else if(/photon|completely black|total darkness/i.test(words)){
      add("look up",{fx:"light",camera:"lead close"});add("reach",{fx:"dark"});
    }else if(/hour 1|hours pass|days pass/i.test(words)){
      ["walk","sit","yawn","sleep"].forEach((a,i)=>add(a,{card:["Hour 1","Hour 12","Day 1","Day 3"][i],camera:"wide"}));
    }else if(avenue(s)&&detail.length>=2 && /individual|rapid|each|restoration/i.test(camera)){
      if(returns)add("stand",{fx:"gold",camera:"wide"});
      for(const [key] of detail)add("stand",{prop:"detail "+key});
    }else{
      const patterns=[
        [/wake|waking/i,"yawn"],[/stretch/i,"stretch"],[/rub.*eye/i,"touch face"],
        [/walk|approach/i,"walk"],[/wav(?:es?|ing) (?:his |her |a )?hand|\bwaves?\b(?! (?:of|spread))/i,"wave"],
        [/tap|touch/i,"reach"],[/smil/i,"smile"],[/jump/i,"jump"],[/fists|cheer/i,"cheer"],
        [runningCue,"run"],[/coffee cups?|pick.*cup/i,"pick up cup"],[/rearrange.*cup/i,"put down cup"],
        [/enters?.*mall/i,"walk"],[/slides?/i,"lean"],[/dances?|dancing/i,"dance"],
        [/inhale|breath|chest/i,"gasp"],[/knee/i,"kneel"],[/speak|talk/i,"talk"],[/laugh/i,"laugh"],
        [/sits?/i,"sit"],[/lowers?.*head/i,"lower head"],[/watches|looks? up/i,"look up"],
        [/throws?/i,"throw"],[/sleep/i,"sleep"],[/point/i,"point"],[/nod/i,"nod"]
      ];
      for(const [re,a] of patterns){
        if(!re.test(act)||/stops? dancing/i.test(act)&&a==="dance"||/smile disappears/i.test(act)&&a==="smile")continue;
        const extra={};
        if(a==="run"||a==="walk")extra.camera="track";
        if(a==="run")extra.view="profile";
        if(a.includes("cup"))Object.assign(extra,{place:"mall",setting:"cafe",camera:"push"});
        if(/mall/i.test(act)&&["lean","dance","walk"].includes(a)&&cuts.length)Object.assign(extra,{place:"mall",setting:""});
        if(a==="throw"&&/watch/i.test(act)){extra.fx="discard";extra.camera="wide";}
        add(a,extra);
      }
      if(/watch|wrist/i.test(act)&&!/throws?|watches/i.test(act)){
        add("check watch",{camera:"push"});
        if(/button|close/i.test(act+camera))watch(/button/i.test(act)?"light":"face");
      }
      if(!cuts.length){
        const move=Object.keys(actions).filter(a=>a!=="trio").sort((a,b)=>b.length-a.length)
          .find(a=>new RegExp("\\b"+a+"(?:s|ed|ing)?\\b","i").test(act));
        add(move||"stand");
      }
    }
    if(/mall/i.test(where)){place="mall";setting="";}
    if(/close/i.test(camera)&&/wide|aerial/i.test(camera)&&cuts.length>1&&/aerial/i.test(camera)){
      cuts[0].camera="lead close";cuts[cuts.length-1].camera="wide";
    }
    b.cuts=cuts;
    if(/360|circular shot|anatomical|taps? their shoulder|butterfly|eats? food|picks? it up|slides? across/i.test(act+" "+camera))
      s.visualNote="Approximate staging. Check contact, camera and props against the scene notes.";
    if(cuts.length===1&&cuts[0].action==="stand"&&!cuts[0].fx)s.visualNote="No specific action matched. Choose an action in the editor.";
    s.action=cuts[0].action;
    generalScene(s,previous);
    if(track){
      b.action=originalAction;
      stageShadow14(s,track);
    }
    previous=s;
    place=s.place==="world"&&avenue(s)?"street":s.place;
    setting=s.setting;
  }
}

function sceneBeat(s,k,info){
  const b=s.brief;
  const endFrames=(b.end||b.cta)?Math.min(66,Math.floor(info.frames*.4)):0;
  const length=info.frames-endFrames;
  if(k>=length)return {s:{...s,fx:"end"},k:0,info};
  // Partition integer frames exactly and preserve the original speech clock.
  const spans=spans12(b,info.frames);
  const i=spans.findIndex(span=>k<span.stop),cut=b.cuts[i];
  const {start,stop}=spans[i];
  const shot={...s,...cut};
  if(cut.live)shot.setting=s.setting.replace("paused","live");
  if(cut.fx==="hidden"||cut.fx==="twist")shot.person="Dark hoodie";
  shot.previousMove=b.cuts[i-1]?.action;
  return {s:shot,k:k-start,info:{...info,frames:stop-start,mouth:info.mouth?.slice(start,stop)}};
}

function sceneFX(s,u,w){
  const b=s.brief, fx=s.fx, x=w/2;
  if(!b)return;
  if(b.bubble&&!fx){dot(x,350,283,"#68ffff20");c.strokeStyle="#86ffffac";c.lineWidth=4;c.stroke();}
  if(["gold","blue","bubble"].includes(fx)){
    const col=fx==="gold"?G:"#6afaff";
    const r=20+ease(u)*(fx==="bubble"?263:w*.85);
    dot(x,350,r,col+"33");c.strokeStyle=col;c.lineWidth=10;c.stroke();
  }
  if(fx==="charge")halo(x,350,192,"#32caff");
  if(fx==="count"||fx==="error"&&u>.53){
    dot(x,352,75,N);type(s.count||"×",x,382,92,fx==="error"?R:G);
  }
  if(fx==="park"){pose(x,360,0,()=>{c.translate(-640,-360);frozenPark();});}
  if(fx==="molecules"){
    rect(0,0,w,720,0,grad(0,720,N,"#154e64"));
    for(let j=0;j<36;j++){
      const t=Math.min(.55,u)*8+j;
      pose(rand(j+5)*w+32*sin(t),80+rand(j+75)*480+36*cos(t),t,()=>{
        for(const d of [-1,1]){dot(d*13,0,17,j%4?"#6d9cff":R);dot(d*13-5,-6,4,W);}
      });
    }
    type("O₂   ·   N₂",x,100,42);
  }
  if(fx==="lungs"){
    line(x,279,x,316,10,M);
    for(const d of [-1,1]){
      line(x,316,x+32*d,338,8,M);
      oval(x+32*d,349,26,38,"#ff7069ce");
    }
  }
  if(fx==="light")for(let i=0;i<14;i++)dot(x-50-(i*47+330*(.55-Math.min(u,.55)))%(w*.5),260+sin(i)*21,6,G);
  if(fx==="dark")rect(0,0,w,720,0,"rgba(0,0,0,"+ease(u*1.4)+")");
  if(fx==="discard"){
    const bx=x+Math.min(150,w*.34);
    rect(bx-46,490,92,91,6,"#294957");rect(bx-51,485,102,12,4,N);
    if(u<.81)dot(x+(bx-x)*u/.81,376-111*sin(u*PI/.81)+112*u/.81,15,M);
  }
  if(fx==="twist"&&u>.6||fx==="end")rect(0,0,w,720,0,"#070b18");
  if(fx==="end"){
    for(const [text,y,size,color] of [[b.end,303,54,G],[b.cta,402,32,W]]){
      if(!text)continue;
      const lines=text.match(new RegExp(".{1,"+(w<500?24:54)+"}(?:\\s|$)|\\S+","g"))||[];
      lines.forEach((v,i)=>type(v.trim(),x,y+(i-(text===b.end?lines.length-1:0))*(w<500?32:52),Math.min(size,w*1.45/v.length),color));
    }
  }
}

function bedroomSet(t){
  rect(-200,-200,1800,1120,0,grad(0,600,"#e7a077","#ffe6b6"));
  rect(-200,512,1800,400,0,grad(510,240,"#bd7961","#75484a"));
  rect(770,46,381,351,12,W);
  rect(787,63,347,317,5,grad(63,317,"#74c9e9","#ffecac"));
  dot(1020,154,59,"#fffcc0");
  line(960,64,960,380,12,W);line(788,225,1126,225,11,W);
  for(const side of [-1,1])for(let i=0;i<5;i++){
    const x=959+side*(208-i*17);
    line(x,42,x+side*(24+12*sin(t*2+i*.3)),438,24,i%2?"#2b878a":"#49afab");
  }
  shape([825,370,1109,370,570,790,-100,790],"#fffbc847",null);
  rect(70,248,280,274,25,"#723e42");
  rect(70,389,488,148,17,"#844346");
  rect(87,365,451,103,27,W);
  rect(106,310,177,74,29,"#fff6dc");
  rect(275,355,279,142,22,grad(355,142,"#48afa8","#1e707a"));
  rect(856,395,242,137,14,"#9b5947");rect(842,384,270,22,7,"#63343b");
  rect(932,337,105,47,9,N);type("07:00",984,370,26,M);
}

function cafeSet(){
  rect(-350,-170,2100,1100,0,"#b06449");
  rect(-100,475,1600,400,0,grad(475,300,"#713f37","#2e2131"));
  for(let x=80;x<1220;x+=310){
    rect(x,50,270,335,9,"#48283b");
    rect(x+12,63,246,307,5,grad(63,310,"#428ca7","#ffcf8a"));
    for(let i=0;i<5;i++){
      const y=180+rand(x+i)*120;
      rect(x+12+i*49,y,49,370-y,2,"#284159");
    }
    line(x+130,50,x+130,380,10,"#48283b");
    line(x+134,-50,x+134,96,6,N);
    dot(x+134,118,26,G);halo(x+134,115,90,G);
  }
  for(const d of [-1,1]){
    const x=640+330*d;
    pose(x,463,0,()=>{c.scale(-d*.77,.77);actor(d>0?32:35,"stand",0,.3,"happy","X",null,0,null,null,{idle:"still"});});
    rect(x-13,432,26,105,6,N);rect(x-120,415,240,23,10,"#d29460");
    rect(x-28,378,55,38,11,W);oval(x,382,23,6,"#623931");
  }
}
function frozenPark(){
  rect(-200,-180,1800,1060,0,grad(0,720,"#5b90aa","#ffd19a"));
  for(let i=0;i<21;i++){
    const x=i*83-180;
    rect(x,142+rand(i)*150,80,340,4,"#415776");
    dot(x,386+rand(i)*60,74,"#14676a");
  }
  rect(-240,489,1890,300,0,"#76627a");
  rect(581,289,118,190,28,"#b2c1ca");
  for(let i=0;i<11;i++){
    const x=640+(i-5)*43;
    c.beginPath();c.moveTo(640,284);c.quadraticCurveTo(x,40,x,448);
    c.strokeStyle="#a1efff";c.lineWidth=7;c.stroke();
    dot(x+8,241+i*17,7,W);
  }
  oval(640,461,264,49,"#a9bfd0");oval(640,450,245,32,"#64d5ef");
  pose(781,495,0,()=>{c.scale(-.66,.66);actor(31,"wave",0,.5,"happy","X");});
  pose(535,274,-.4,()=>{
    for(const d of [-1,1]){
      oval(d*31,-12,33,27,N);oval(d*30,-12,27,21,G);
      oval(d*22,21,22,21,N);oval(d*22,21,17,16,"#fc803a");
    }
    line(0,-23,0,29,9,N);
  });
}

// Parse commands in story order. A longer phrase wins over a verb inside it.
function orderedCues(text,rules){
  const found=[];
  for(const [name,pattern] of rules){
    const re=new RegExp("\\b(?:"+pattern+")\\b","gi");
    for(const m of text.matchAll(re))found.push({name,start:m.index,end:m.index+m[0].length});
  }
  found.sort((a,b)=>a.start-b.start||b.end-a.end);
  let until=-1;
  return found.filter(v=>{
    if(v.start<until)return false;
    until=v.end;return true;
  }).map(v=>v.name);
}
const moveRules=[
  ...["cup","book","hammer","phone"].flatMap(item=>[
    ["pick up "+item,"(?:picks? up|lifts?|grabs?|picked up) (?:a |the |his |her |their )?"+item+"|picks? (?:the |a )?"+item+" up"],
    ["put down "+item,"(?:puts?|sets?|places?|placed|putting) (?:the |a |his |her )?"+item+" (?:back|down|on the table)"]
  ]),
  ["run","ran|running|races?"],["swim","swam|swimming"],["clap","clapping|clapped"],
  ["nod","nodded|nodding"],["skip","skipping|skipped"],["hug","hugging|hugged"],
  ["point","pointed"],["jump","jumped"],["throw","threw"],["hold book","holds? (?:the |a )?book"],["walk","walked|enters?|steps? forward"],
  ["wave","waved|waving"],["jump","leaps?|leaping"],["fly","flew|flies|flying"],
  ["sit","sat|sitting"],["stand","stood"],["sleep","slept"],["climb","climbed"],
  ["look up","looks? up|looks? at the sky"],["lower head","looks? down"],
  ["handshake","shakes? hands"],["high five","high.fives?"],
  ["return phone","(?:returns?|hands? back|passes? back) (?:the |his |her |my )?phone|(?:hands?|gives?|passes?) (?:the |his |her |my )?phone back"],
  ["give phone","(?:hands?|passes?|gives?) (?:over )?(?:the |a |his |her )?(?:mobile |cell )?phone"],
  ["throw ball","throws? (?:the |a )?ball"],["take photo","takes? (?:a )?(?:photo|picture)"],
  ["talk","speaks?|says?"],["kneel","drops? to (?:one |his |her )?knees?"],
  ...Object.keys(actions).filter(a=>!a.startsWith("shadow ")&&a!=="trio").map(a=>{
    const [verb,...rest]=a.split(" ");
    const forms=verb+"(?:s|es|ed|ing)?"+(verb.endsWith("e")?"|"+verb.slice(0,-1)+"(?:ing|ed)":"");
    return [a,"(?:"+forms+")"+rest.map(word=>" (?:(?:a|the|his|her|their) )?"+word).join("")];
  })
];
const shotRules=[
  ["lead close","(?:extreme )?close[ -]?up|portrait"],["wide","wide(?: shot)?|establishing|full body"],
  ["track","track(?:ing)?|follow(?:ing)?"],["push","push[ -]?in|zoom in"],
  ["pull","pull[ -]?(?:back|out)|zoom out"],["slow zoom","slow zoom(?: in)?"],
  ["low","low[ -]angle"],["bird view","aerial|overhead|top[ -]down"],
  ["two shot","two[ -]shot"],["dolly left","(?:pan|dolly) left"],["dolly right","(?:pan|dolly) right"],
  ...angles.map(a=>[a,a])
];
const soundRules=[
  ["footsteps","footsteps?|footfalls?"],["ring","alarm|(?:phone )?(?:rings?|ringing)|beeps?"],
  ["clock","ticking|ticks?"],["chime","bells?|chimes?|electronic"],["impact","crash|thunder|slam|explosion|bang"],
  ["keys","typing|keyboard"],["knock","knocking|knocks?"],["latch","door closing|door shuts?"],
  ["whoosh","swoosh|swish|pulse"],["squelch","static"],...fxlist.slice(1).map(a=>[a,a])
];
const setRules=[
  ["phone booth","payphone"],["platform","train station|railway station|subway"],
  ["crossing","bridge"],["lobby","building entrance|foyer"],["school","classroom"],
  ["hospital","clinic"],["observatory","telescope"],["deck","ship deck|on deck"],
  ["island","beach|tropical island"],["beacon","lighthouse"],["reef","coral reef"],
  ["ridge","mountain|cliff"],["home","living room|kitchen|apartment|house"],
  ["world","forest|jungle|woods|lake|ocean|river|desert|arctic|snow|mars|dunes?|winter|city|skyline|town|street|storm|bus stop"],
  ...sets.filter(v=>!["world","night"].includes(v)).map(v=>[v,v])
];
const pairedMoves=new Set(["give phone","return phone","handshake","high five","hug","throw ball","throw back","pass","help up"]);
function generalScene(s,previous){
  const b=s.brief, notes=[];
  const env=(b.environment||"").trim().toLowerCase();
  const act=b.action||s.text, camera=b.camera||"", sound=b.sound||"";
  const explicit=(b.environment||"")+" "+act;
  const watchCue=/\b(?:wristwatch|wrist|(?:my|the|a|his|her|your) watch|watch (?:button|begins|displays))\b/i.test(explicit);
  const special=/butterfly.*fountain|air molecules|oxygen.*molecules|microscopic|photon|total darkness|protective bubble|energy sphere|hour 1|hours pass|days pass|coffee cups/i.test(explicit)
    ||(watchCue&&b.cuts.some(c=>c.prop?.startsWith("watch ")))
    ||b.cuts.some(c=>c.prop?.startsWith("detail "));
  if(env && /^(?:same|continue|previous|unchanged)/.test(env)&&previous){
    s.place=previous.place;s.setting=previous.setting;s.sky=previous.sky;
  }else if(env&&!/bedroom|caf[eé]/.test(env)&&!(avenue(s)&&/city|street|road|traffic/.test(env))){
    const set=orderedCues(env,setRules)[0];
    if(set){
      s.place=set;s.setting=set==="world"?env.replace(/woods/g,"forest").slice(0,100):"";
      if(/rain/.test(env))s.sky="rain";
      else if(/night|midnight/.test(env))s.sky="midnight";
      else if(/sunset|dusk/.test(env))s.sky="sunset";
    }else{
      s.place="world";s.setting=env.slice(0,100);
      notes.push("No built-in set for “"+env.slice(0,70)+"”. Check the placeholder or generate artwork.");
    }
  }else if(!env&&previous&&!special&&!avenue(s)&&!orderedCues(act,setRules).length){
    s.place=previous.place;s.setting=previous.setting;s.sky=previous.sky;
  }
  if(!special){
    b.bubble=!!previous?.brief?.bubble&&!/returns to normal|resume/i.test(explicit);
    const moves=orderedCues(act,moveRules).map(move=>
      move==="turn"&&!/wheel|steer|valve/i.test(act)?"look up":move);
    const cameras=orderedCues(camera,shotRules);
    const count=Math.min(32,Math.max(1,moves.length,cameras.length));
    const fragments=act.split(/[,;.!]|\b(?:then|afterwards|next)\b/i).map(t=>t.trim()).filter(Boolean);
    if(moves.length)for(const f of fragments){
      if(!orderedCues(f,moveRules).length&&f.length>4)notes.push("Verify action: "+f.slice(0,80));
    }
    if(!moves.length)notes.push("No supported movement found. Select an action or try Local AI.");
    if(camera&&!cameras.length)notes.push("Camera direction needs review. Using a wide shot.");
    if(moves.length>32||cameras.length>32)notes.push("Split this scene into fewer than 33 beats.");
    b.cuts=Array.from({length:count},(_,i)=>{
      const action=moves[Math.floor(i*moves.length/count)]||"stand";
      const camera=cameras[Math.floor(i*cameras.length/count)]||(/^(walk|run|sprint)$/.test(action)?"track":"wide");
      const cut={action,camera};
      if(action==="look up"&&/turns? (?:around|back|to)|turns? and/i.test(act))
        cut.view="turn around";
      if(pairedMoves.has(action)){
        cut.other=s.person==="Orange hat"?"Blue cap":"Orange hat";
        cut.camera="two shot";
      }
      if(action==="run"||action==="sprint")cut.view="profile";
      return cut;
    });
    // Carry desk objects through reaction cuts until the release.
    let held=previous?.person===s.person && previous.place===s.place && previous.setting===s.setting
      ? previous.brief?.carried : null;
    for(const cut of b.cuts){
      const match=/^(pick up|put down) (cup|phone|hammer|book)$/.exec(cut.action);
      if(match)held=match[1]==="pick up"?match[2]:null;
      else if(held && /^(stand|look up|lower head|nod|talk|gasp|listen|smile)$/.test(cut.action))
        cut.prop=held==="phone"?"desk phone":"held "+held;
      else if(held){
        notes.push("Check the "+held+" before "+cut.action+". Add a put down action if needed.");
        held=null;
      }
    }
    b.carried=held;
    planInserts11(s,explicit,camera,notes);
    directActors12(s,previous);
    const answering=/\banswers? (?:the |his |her |a )?(?:phone|call|mobile)\b/i.test(act);
    const hanging=/hangs? up|ends? the call/i.test(act);
    const onPhone=answering||/on (?:the |his |her )?phone|into the phone/i.test(act);
    if((onPhone||previous?.brief?.inCall)&&!b.handoff&&!b.cuts.some(q=>q.prop||q.cutaway||q.other)){
      b.inCall=!hanging;
      b.cuts.forEach((cut,i)=>{
        cut.call="lead mobile";
        if(answering&&!i)cut.handsetMotion="raise";
        if(hanging&&i===b.cuts.length-1)cut.handsetMotion="lower";
        if(cut.action==="stand")cut.action="listen";
      });
      if(answering)for(let i=notes.length-1;i>=0;i--)
        if(notes[i].startsWith("No supported movement"))notes.splice(i,1);
    }
    s.action=b.cuts[0].action;s.camera=b.cuts[0].camera;
    s.prop="none";s.visualNote="";
    const shared=b.cuts.find(q=>q.other);
    if(shared)s.other=shared.other;
    if(/360|orbit|crane/i.test(camera))notes.push("Complex camera move approximated in 2D.");
  }
  const cues=[...new Set(orderedCues(sound,soundRules))];
  if(!special)s.effect=cues[0]||"none";
  if(/^\s*(?:none|silence|silent)\s*[.!]?$/i.test(sound)){
    s.effect="none";b.score="Off";s.ambience="quiet";
  }
  b.effects=cues.filter(x=>x!==s.effect).slice(0,5);
  if(/ocean|surf|waves/i.test(sound))s.ambience="waves";
  if(sound&&!cues.length&&!/rain|wind|ocean|surf|waves|music|silent|silence|quiet|none|heartbeat|click|bird|hum|countdown/i.test(sound))
    notes.push("No matching sound cue. Review audio.");
  s.visualNote=[s.visualNote,...notes].filter(Boolean).join(" ");
}

// A camera can leave the actor for a physical detail, diagram or location.
function planInserts11(s,description,camera,notes){
  const b=s.brief;
  const flight=/\b(airplanes*|aircraft|planes*|seaplanes*|cockpit|airliners*|flight|jets*)\b/i.test(description+" "+camera);
  const cabin=/\b(?:airplane|plane|aircraft|jet) cabin\b/i.test(b.environment);
  if(cabin){
    s.place="world"; s.setting="aircraft cabin";
    for(let i=notes.length-1;i>=0;i--)if(notes[i].startsWith("No built-in set"))notes.splice(i,1);
  }
  const rules=[
    ["gravity diagram","gravity diagram|orbital diagram|orbit diagram"],
    ["wave diagram","sound waves? diagram|wave diagram|frequency diagram"],
    ["route map","(?:flight |route |navigation |animated )?map"],
    ["radar","radar(?: screen)?"],
    ...(flight?[
      ["cockpit","cockpit|pilot.s view"],
      ["cabin window","(?:airplane |plane |cabin )?window"],
      ["flyover","overhead|aerial|top.down|bird.s.eye"],
      ["aircraft","side view|exterior|side profile"]
    ]:[]),
    ...shotRules
  ];
  const names=new Set(["gravity diagram","wave diagram","route map","radar","cockpit","cabin window","flyover","aircraft"]);
  const sequence=orderedCues(camera,rules);
  if(!sequence.some(n=>names.has(n))){
    if(cabin)return;
    const detail=orderedCues(description,rules).find(n=>names.has(n));
    if(!detail && !flight)return;
    if(!/close.up|insert|cutaway/i.test(camera) && b.cuts.some(q=>q.action!=="stand"))return;
    sequence.splice(0,sequence.length,detail||"aircraft");
  }
  const planeMoves=/\b(?:planes*|aircraft|jets*|airliners*|seaplanes*) (?:fly|flies|flew|are flying|is flying|flying)\b/i.test(b.action);
  const instruct=/^\s*(?:show|display|illustrate|visualize)\b/i.test(b.action);
  const actions=b.cuts.filter((q,i,a)=>!(i===0&&instruct&&q.action==="show")&&(!i||q.action!==a[i-1].action)&&!(planeMoves&&q.action==="fly"));
  let index=0;
  const cuts=[];
  for(const name of sequence){
    if(names.has(name)){
      cuts.push({cutaway:name,action:"stand",camera:"object",loopRoute:/circles?|loop/i.test(description+" "+s.text),stormy:/storm|thunder|lightning/i.test(description)});
    }else if(index<actions.length && (actions[index].action!=="stand" || name==="wide")){
      cuts.push({...actions[index++],camera:name});
    }
  }
  for(const q of actions.slice(index))if(q.action!=="stand")cuts.push(q);
  if(!cuts.length)return;
  b.cuts=cuts.slice(0,32);
  if(cuts.length>32)notes.push("Split long camera sequences into fewer than 33 shots.");
  if(b.cuts.every(q=>q.cutaway)){
    for(let i=notes.length-1;i>=0;i--)if(/^(No built-in set|Camera direction|No supported movement)/.test(notes[i]))notes.splice(i,1);
  }
}

function drawInsert11(s,t,u,tall){
  const kind=s.cutaway, night=s.stormy||s.sky==="midnight";
  const aqua="#5ffee3",ink="#0c1c35", cream="#ffefbc";
  const drift=t*105;
  const xAt=(j,speed)=>((rand(j+64)*1800-drift*speed)%1800+1800)%1800-260;
  const panel=(x,y,w,h)=>{rect(x-7,y-7,w+14,h+14,16,"#435472");rect(x,y,w,h,10,ink);};
  function radar(x,y,r){
    dot(x,y,r+9,"#294560");dot(x,y,r,"#092f3a");
    for(let j=1;j<=4;j++)ring(x,y,j*r/4,"#7ecfbc70",2);
    for(let j=0;j<8;j++)line(x,y,x+r*cos(j*PI/4),y+r*sin(j*PI/4),1,"#7ecfbc70");
    for(let j=0;j<32;j++){
      const a=2*t-.021*j;
      line(x,y,x+r*cos(a),y+r*sin(a),3,"#42ffb92e");
    }
    dot(x,y,r*.045,aqua);
    if(/three of you|three (?:dots|planes|signals)/i.test(s.text) && u>.35){
      const dx=x-r*.32,dy=y+r*.32;
      halo(dx,dy,r*.24,"#ffae54");dot(dx,dy,r*.05,cream);
    }
    const x1=x+r*(.5-.63*u),y1=y-r*.33;
    halo(x1,y1,r*.22,"#ff5549");dot(x1,y1,r*.05,"#ff7950");
  }
  if(kind==="gravity diagram"||kind==="wave diagram"){
    rect(0,0,1280,720,0,grad(0,720,"#07122c","#143f5e"));
    const radius=tall?162:290;
    for(let i=0;i<114;i++)dot(rand(i)*1280,rand(i+221)*720,1+rand(i+100),"#b1deff88");
    if(kind==="gravity diagram"){
      const a=2*PI*u-.6, x=640+radius*cos(a),y=355+radius*.57*sin(a);
      c.beginPath();c.ellipse(640,355,radius,radius*.57,0,0,PI*2);
      c.strokeStyle="#94e5ff88";c.lineWidth=3;c.stroke();
      halo(640,355,125,"#51beff");pose(640,355,0,()=>dot(0,0,72,volume9(-30,-39,110,"#96ffef","#1b92cc","#112a6d")));
      for(let i=1;i<28;i++)dot(640+radius*cos(a-i*.03),355+radius*.57*sin(a-i*.03),6-i*.2,"#ffbe56");
      dot(x,y,15,cream);
      pose(x,y,Math.atan2(355-y,640-x),()=>{
        line(21,0,81,0,4,aqua);shape([90,0,71,-9,71,9],aqua,null);
      });
    }else{
      for(let i=0;i<6;i++)ring(640,355,1+radius*((i/6+t*.45)%1),aqua,2);
      dot(640,355,18+4*sin(12*t),cream);
      for(let i=-radius;i<radius;i+=2){
        const y=x=>580+33*sin(x*.044-t*6);
        line(640+i,y(i),642+i,y(i+2),4,cream);
      }
    }
    return;
  }
  if(kind==="radar"){
    rect(0,0,1280,720,0,grad(0,720,"#183251",ink));
    radar(640,345,tall?177:294);return;
  }
  if(kind==="route map"){
    rect(0,0,1280,720,0,grad(0,720,"#174e73","#082944"));
    for(let j=0;j<28;j++){
      line(j*50,0,j*50,720,1,"#8bd6fc38");line(0,j*50,1280,j*50,1,"#8bd6fc38");
      oval(xAt(j,0),rand(j)*720,9+rand(j+7)*28,5,"#62bbae80");
    }
    path("M0 0H266L202 88L258 141L198 259L103 337L162 447L104 630L0 690Z","#62bbae",cream,3);
    path("M1280 35L1024 86L978 139L1038 249L1214 300L1280 425Z","#62bbae",cream,3);
    const width=tall?310:790;
    for(let i=0;i<=100;i++){
      const q=i/100,a=2*PI*q;
      const x=640+width*(s.loopRoute?.44*cos(a):q-.5);
      const y=s.loopRoute?350+170*sin(a):475-212*q-130*sin(PI*q);
      const bearing=s.loopRoute?Math.atan2(170*cos(a),-.44*width*sin(a)):Math.atan2(-212-130*PI*cos(PI*q),width);
      if(i%2===0)dot(x,y,4,q<=u?cream:"#89adc8");
      if(i===Math.floor(u*100))pose(x,y,bearing,()=>{
        halo(0,0,66,"#ff9651");shape([-24,-5,-6,-5,-14,-30,-4,-30,10,-5,35,0,10,5,-4,30,-14,30,-6,5,-24,5],"#ffce53",ink,2);
      });
    }
    return;
  }
  const top=kind==="flyover";
  rect(0,0,1280,720,0,grad(0,720,...(night?["#131832","#536380","#7894a5"]:["#2268b8","#72cdee","#fff8ce"])));
  if(!top){halo(893,163,186,night?"#ccdafa":"#ffcf73");dot(893,163,49,night?"#ccdfef":cream);}
  const horizon=top?0:412;
  rect(0,horizon,1280,720-horizon,0,grad(horizon,720-horizon,night?"#355576":"#27bbc8","#084065"));
  for(let j=0;j<105;j++){
    const y=horizon+rand(j)*(720-horizon);
    oval(xAt(j,.25+y/620),y+3*sin(t+j),12+rand(j+7)*66,2+rand(j)*4,"#c0ffff38");
  }
  function clouds(speed,n){
    for(let j=0;j<n;j++){
      const x=xAt(j+Math.round(speed*13),speed),y=65+rand(j+29)*(top?560:255);
      for(let h=0;h<4;h++)oval(x+h*41,y-24*sin(h),62,37+12*sin(h),night?"#26334be8":"#edfaffde");
    }
  }
  clouds(.45,8);
  const pair=/\b(?:two (?:planes|aircraft)|another plane|second plane|plane (?:flying )?(?:right )?(?:beneath|below))/i.test(
    [s.text,s.brief?.action].join(" "));
  if(kind==="cabin window"){
    if(pair)pose(640-(tall?72:203)+u*75,455-23*u,-.1,()=>{
      c.scale(tall?.20:.34,tall?.20:.34);airframe();
    });
    c.save();c.beginPath();c.rect(0,0,1280,720);c.roundRect(640-(tall?166:395),80,tall?332:790,545,108);
    c.fillStyle=grad(0,720,"#334663","#92afc6","#273b59");c.fill("evenodd");
    c.strokeStyle="#102843";c.lineWidth=18;c.stroke();c.restore();
    shape([506,550,774,297,827,284,711,515],"#d5e3ed",ink,3);
    shape([774,297,827,284,819,236],"#ff8442",null);return;
  }
  if(kind==="cockpit"){
    for(const d of [-1,1])line(640+340*d,0,640+501*d,490,41,ink);
    line(640,0,640,460,14,ink);
    rect(0,444,1280,300,29,ink);panel(437,482,406,202);radar(640,580,88);
    for(const x of [306,974]){
      panel(x-92,490,184,151);
      for(let j=0;j<7;j++)rect(x-69+j*21,610,12,-40-28*sin(t*4+j),2,j===6?R:aqua);
    }
    return;
  }
  function airframe(){
    if(top){
      oval(-52,67,258,37,"#00162d55");
      for(const d of [-1,1])pose(0,0,0,()=>{
        c.scale(1,d);
        shape([-89,11,-144,221,-117,224,63,12],"#cedee8",ink,4);
        rect(-57,93,94,29,12,"#ffc44e");rect(20,94,13,27,5,ink);
        shape([-245,0,-255,72,-231,72,-170,0],"#ff824b",ink,3);
      });
    }else{
      shape([-233,4,-278,-113,-232,-113,-134,-7],"#ff8845",ink,4);
    }
    path("M-256 0 Q-201 -39 133 -38 Q205 -39 250 0 Q226 51 -62 32 Q-178 29 -256 0Z",grad(-38,76,"#ffffff","#dceaf5","#7391a8"),ink,4);
    path("M-204 5 Q-90 28 171 9",null,"#058795",9);
    path("M141 -30 L188 -25 L211 -8 L148 -8Z",ink,null);
    if(!top){
      for(let j=0;j<9;j++)rect(-127+j*30,-19,17,15,5,ink);
      shape([62,11,-119,94,-164,90,-51,9],"#e9f3f7",ink,3);
      rect(-41,38,92,36,15,"#ff9f42");oval(39,56,12,16,ink);
    }
  }
  const z=(tall?.57:1.18)*(1-.2*ease(u));
  const x=640+(tall?42:235)*(u-.5);
  const rotation=top?-.25+.33*ease(u):-.06+.04*sin(t);
  if(pair)pose(x+(tall?60:185)-55*u,490+9*sin(t),rotation,()=>{
    c.scale(z*.53,z*.53);airframe();
  });
  pose(x-(pair&&!tall?98:0),(pair?223:337)+16*sin(t*2),rotation,()=>{
    const size=pair?z*.76:z;
    c.scale(size,size);airframe();
  });
  clouds(2,2);
}

// V12. Keep one authoritative timeline for framing, thumbnails and review.
// With equal weights this is the V11 integer partition, including odd lengths.
function spans12(brief,frames){
  const length=frames-((brief.end||brief.cta)?Math.min(66,Math.floor(frames*.4)):0);
  const weights=brief.cuts.map(q=>[1,2,3,4].includes(q.weight)?q.weight:1);
  const sum=weights.reduce((a,b)=>a+b,0);
  let used=0,stop=0;
  return weights.map(weight=>{
    const start=stop;
    used+=weight;
    stop=Math.ceil(length*used/sum);
    return {start,stop};
  });
}

const moods12=[
  ["terrified","terrified|panics?|panicked|horrified"],
  ["angry","angry|furious|glares?"],["happy","happy|smiles?|grins?|laughs?"],
  ["determined","determined|resolute"],["shocked","shocked|gasps?|stunned"],
  ["relieved","relieved|relief"],["sad","sad|sadly|cries|crying"],
  ["worried","worried|nervous|anxious"],["curious","curious|curiously"]
];
function directActors12(s,previous){
  const b=s.brief;
  const same=previous?.person===s.person && previous.place===s.place && previous.setting===s.setting;
  const last=previous?.person===s.person?previous.brief?.handoff:null;
  const before=same||last?.holder==="lead"?last:null;
  let holder=before?.holder, partner=before?.partner;
  let solo=!same||!!before?.solo;
  const reactions=orderedCues(b.action||s.text,moods12);
  const actorCuts=b.cuts.filter(q=>!q.cutaway);
  let j=0;
  for(const q of actorCuts){
    if(reactions.length)q.mood=reactions[Math.floor(j*reactions.length/actorCuts.length)];
    j++;
    if(q.action==="give phone"||q.action==="return phone"){
      const returning=q.action==="return phone";
      if(holder && holder!==(returning?"partner":"lead"))
        q.warning="The phone is already with the recipient.";
      solo=false;
      partner=partner||q.other;
      q.other=partner;
      holder=returning?"lead":"partner";
      q.prop="none";
      continue;
    }
    if(holder){
      const moving=/^(run|walk|jump|sprint|hurry|chase)$/.test(q.action);
      if(holder==="lead"&&(moving||solo)&&!q.prop&&!pairedMoves.has(q.action)&&
         (moving||/^(stand|gasp|look up|talk|nod|smile)$/.test(q.action))){
        q.carryPhone=true;
        q.other="none";
        solo=true;
      }else if(q.prop||pairedMoves.has(q.action)||moving||/^(pick up|put down|fly|swim)/.test(q.action)){
        q.warning="Check the phone handoff before "+q.action+".";
        holder=null;
      }else{
        q.prop=holder+" screen";
        q.other=partner;
        if(!b.camera)q.camera=holder==="partner"?"partner close":"lead close";
      }
    }
    if(!b.camera&&!pairedMoves.has(q.action)&&!holder){
      if(/^(gasp|nod|talk|lower head|look up)$/.test(q.action))q.camera="lead close";
      if(/^(pick up|put down)/.test(q.action))q.camera="push";
      if(q.action==="jump")q.camera="low";
    }
  }
  if(holder){
    b.handoff={holder,partner,solo};
    if(!solo)s.other=partner;
  }else delete b.handoff;
}

// A shadow has its own track. Split the subject before parsing the lead's
// verbs, otherwise "Arya watches as his shadow jumps" makes Arya jump.
function splitShadow14(action, narration, previous){
  const text=action||narration;
  const subject=/\b(?:(?:his|her|your|my|the|arya's) )?shadow\b/i;
  const match=text.match(subject);
  const inherited=previous?.brief?.shadowActive;
  if(!match&&!inherited&&!subject.test(narration))return null;
  if(!inherited&&/shadow (?:of|on the)|cast[s]? a shadow/i.test(narration))return null;
  let lead=text, shade="";
  if(!match&&subject.test(narration)){
    // A script may describe the secondary subject only in the voiceover.
    const tail=narration.split(subject).pop().trim();
    if(/^(?:waves?|points?|jumps?|laughs?|whispers?|runs?|chases?|pushes|vanishes|disappears?|stays still|doesn.t move)\b/i.test(tail))
      shade=tail.split(/[.!?]/)[0];
  }
  if(match){
    const before=text.slice(0,match.index).replace(/\b(?:as|while|but|then|and)\s*$/i,"").trim();
    const parts=text.slice(match.index+match[0].length).split(/(?:[,;. ]+)(?=(?:then |while |as |and )?(?:Arya|he|she|you)\b)/i);
    shade=parts.shift();
    lead=[before,...parts].join(" ").trim();
  }
  if(/disappears?|vanishes|fades away/i.test(shade))return {lead,off:true};
  const rescue=/pushes|shoves|saves|pulls .*away/i.test(shade);
  const chase=/chas|follows? behind|runs? after|sprints?|running/i.test(shade);
  const still=/motionless|still|doesn.t move|does not move|frozen|stops?\b/i.test(shade);
  const moves=orderedCues(shade,moveRules).filter(a=>["wave","point","jump","run","walk","laugh","nod","kneel","dance","stand","reach","push","cheer","talk","sit","clap"].includes(a));
  const whisper=/whispers?|speaks?/i.test(shade);
  const secondary=rescue?["push"]:chase?["run"]:still?["stand"]:whisper?["talk"]:moves.length?moves:["stand"];
  const car=/\b(?:car|truck|taxi)\b/i.test(text+" "+narration);
  return {lead:lead||"stands",secondary,rescue,chase,still,whisper,car,
    warning:shade.trim()&&!moves.length&&!still&&!chase&&!rescue&&!whisper&&!/awake|bed|beside|behind|stands?|silent|wall|floor/i.test(shade)?"Check shadow movement: "+shade.trim().slice(0,70):""};
}

function stageShadow14(s,track){
  const b=s.brief;
  b.shadowActive=!track.off;
  if(track.off)return;
  const original=b.cuts;
  const count=Math.max(original.length,track.secondary.length);
  b.cuts=Array.from({length:count},(_,i)=>{
    const cut={...original[Math.floor(i*original.length/count)]};
    if(cut.cutaway||cut.prop&&cut.prop!=="none")return cut;
    cut.shadowMove=track.secondary[Math.floor(i*track.secondary.length/count)];
    cut.shadowStill=track.still;
    cut.shadowChase=track.chase;
    cut.shadowRescue=track.rescue;
    cut.shadowWhisper=track.whisper;
    cut.hazardCar=track.car;
    if(track.rescue){cut.action="dodge";cut.camera="wide";}
    if(track.chase&&cut.action==="stand")cut.action="run";
    if(track.warning)cut.warning=track.warning;
    return cut;
  });
  if(track.rescue)b.cuts=b.cuts.slice(0,1);
  s.action=b.cuts[0].action;
  if(track.lead==="stands"||track.rescue)s.visualNote=(s.visualNote||"").replace("No supported movement found. Select an action or try Local AI.","");
}

// Flag missing subjects and explicitly requested props before encoding.
function visualGaps14(s){
  if(s.imageScene)return imageProblems15(s);
  const b=s.brief;
  if(!b||s.setting==="dusk roof")return [];
  const gaps=[], cuts=b.manual?[s]:b.cuts||[];
  if((b.shadowActive||/\bshadow\b/i.test(b.action||"")&& !/vanish|disappear|fade/i.test(b.action))&&
     !cuts.some(q=>q.shadowMove&&actions[q.shadowMove]&&!q.cutaway))
    gaps.push("No visible shadow track. Check manual mode and inserts.");
  if(s.overlay&&s.artMove==="right hand"&&!rigNames.includes(s.person))
    gaps.push("Right-hand attachment requires Arya or a hoodie rig.");
  if(s.overlay&&s.artMove==="right hand"&&cuts.some(q=>q.call?.startsWith("lead ")||q.cutaway||q.prop&&q.prop!=="none"))
    gaps.push("A cut may hide the hand image or use that hand for another object.");
  const act=b.action||"";
  for(const match of act.matchAll(/\b(?:holds?|grabs?|picks? up|carries|lifts?|throws?)\s+(?:the |an? |his |her )?([a-z-]+)/gi)){
    const word=match[1].toLowerCase();
    if(/^(arm|arms|head|eyes|hands?|breath|it|him|her|fists?|wrist)$/.test(word))continue;
    if(!(s.overlay&&s.artMove==="right hand")&&!cuts.some(q=>[q.prop,q.action,q.call,s.prop,q.cutaway].some(x=>x?.includes(word))||
       word==="phone"&&(q.carryPhone||q.call==="lead mobile")))
      gaps.push("Check missing prop: "+word+". Supply an object image or adjust Action.");
  }
  if(/No supported movement|No built-in set|Verify action:/.test(s.visualNote||"")&&!b.manual)
    gaps.push(s.visualNote.slice(0,150));
  for(const q of cuts)if(q.warning)gaps.push(q.warning);
  return [...new Set(gaps)];
}
