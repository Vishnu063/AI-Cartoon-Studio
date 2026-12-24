// V16: offline raster cutout rig. Artwork pixels are attached to hierarchical
// bones, not regenerated. All coordinates are normalized to the trimmed sprite.
const rigActions16=["idle","walk","run","wave","talk","jump","punch","kick","flying kick","block","recoil","fight"];
const rigPoints16={
  neck:[.45,.349],eyeL:[.265,.185],eyeR:[.625,.185],mouth:[.42,.275],shoulderL:[.22,.429],elbowL:[.13,.552],wristL:[.11,.663],handL:[.11,.71],
  shoulderR:[.66,.429],elbowR:[.74,.528],wristR:[.85,.609],handR:[.91,.643],
  hipL:[.32,.66],kneeL:[.31,.79],ankleL:[.30,.918],toeL:[.19,.977],
  hipR:[.58,.66],kneeR:[.58,.79],ankleR:[.63,.918],toeR:[.74,.977]
};
const rigBoneDefs16=[
  ["head","neck","neck","body"],["body","root","neck",null],
  ["armL","shoulderL","elbowL","body"],["foreL","elbowL","wristL","armL"],["handL","wristL","handL","foreL"],
  ["armR","shoulderR","elbowR","body"],["foreR","elbowR","wristR","armR"],["handR","wristR","handR","foreR"],
  ["thighL","hipL","kneeL","body"],["shinL","kneeL","ankleL","thighL"],["footL","ankleL","toeL","shinL"],
  ["thighR","hipR","kneeR","body"],["shinR","kneeR","ankleR","thighR"],["footR","ankleR","toeR","shinR"]
];
const rigDrawOrder16=["thighL","shinL","footL","thighR","shinR","footR","armL","foreL","handL","body","armR","foreR","handR","head"];
let rigDraft16=null;
const rigCache16=new WeakMap();
function validTrack20(rows){
  return Array.isArray(rows)&&rows.length>=2&&rows.length<=900&&rows.every(row=>
    Array.isArray(row)&&row.length===6&&row.every(pt=>Array.isArray(pt)&&pt.length===2&&
      pt.every(n=>Number.isFinite(n)&&Math.abs(n)<=1e5))&&
    row.slice(0,4).every(([x,y],i)=>Math.hypot(x-row[i+2][0],y-row[i+2][1])>1e-6));
}
function cleanRig16(r={}){
  const points={};
  for(const [name,basic] of Object.entries(rigPoints16)){
    const p=r.points?.[name];points[name]=Array.isArray(p)?[limit15(p[0],0,1,basic[0]),limit15(p[1],0,1,basic[1])]:basic.slice();
  }
  return {capture:validTrack20(r.capture)?r.capture:null,asset:typeof r.asset==="string"?r.asset:"",name:String(r.name||"Character").slice(0,60),points,
    action:pick15(r.action,["script",...rigActions16],"script"),x:limit15(r.x,-50,150,50),
    floor:limit15(r.floor,0,150,91),height:limit15(r.height,10,150,67),
    profile:typeof r.profile==="string"?r.profile:"",profilePoints:r.profile&&r.profilePoints?cleanRig16({points:r.profilePoints}).points:null,
    travel:limit15(r.travel,-100,100,0),flip:!!r.flip,expression:pick15(r.expression,["neutral","focused","surprised","acting"],"neutral"),drawMouth:!!r.drawMouth,blink:!!r.blink,mouth:!!r.mouth,role:r.role==="partner"?"partner":"lead"};
}
function parseRigAction16(s){
  const p=String(s||"").toLowerCase();
  if(/\b(fight|fights|fighting|battle|duel)\b/.test(p))return "fight";
  if(/\b(flying|airborne|jump) kick/i.test(p))return "flying kick";
  if(/\b(kick|kicks|kicking)\b/.test(p))return "kick";
  if(/\b(punch|punches|punching|strike|attacks?|hits?)\b/.test(p))return "punch";
  if(/\b(block|blocks|blocking|guard|defend|defends)\b/.test(p))return "block";
  if(/\b(recoil|recoils|stumble|stumbles|fall|falls|knocked|dodges?)\b/.test(p))return "recoil";
  if(/\b(jump|jumps|jumping|leap|leaps|leaping)\b/.test(p))return "jump";
  if(/\b(run|runs|running|sprint|sprints|chase|chases|rush|rushes)\b/.test(p))return "run";
  if(/\b(walk|walks|walking|approach|approaches|steps?)\b/.test(p))return "walk";
  if(/\b(wave|waves|waving|greet|greets)\b/.test(p))return "wave";
  if(/\b(talk|talks|speak|speaks|says|explain|explains|shout|shouts|ask|asks|answer|answers)\b/.test(p))return "talk";
  return "idle";
}
function rigCommands16(value){
  return String(value||"idle").split(/\bthen\b|;/i).map(parseRigAction16).slice(0,12);
}
function rigCamera16(value){
  const p=String(value||"").toLowerCase();
  if(/duel|fight cam/.test(p))return ["duel",100];
  if(/shake|handheld/.test(p))return ["handheld",100];
  if(/impact|crash zoom/.test(p))return ["impact",100];
  if(/pan left|track left/.test(p))return ["pan left",100];
  if(/tracking|follow/.test(p))return ["follow",100];
  if(/pan right|track right/.test(p))return ["pan right",100];
  if(/close.?up|portrait/.test(p))return ["push",135];
  if(/zoom out|pull|dolly out/.test(p))return ["pull",100];
  if(/zoom in|push|dolly in/.test(p))return ["push",100];
  return ["still",100];
}
// The flood fill removes only edge-connected flat background colors. For
// complex scenery use a transparent cutout rather than guessing its mask.
function trimRig16(bitmap,remove=true,tolerance=42){
  const scale=Math.min(1,1500/Math.max(bitmap.width,bitmap.height));
  const sheet=document.createElement("canvas");
  sheet.width=Math.round(bitmap.width*scale);sheet.height=Math.round(bitmap.height*scale);
  const ctx=sheet.getContext("2d",{willReadFrequently:true});
  ctx.drawImage(bitmap,0,0,sheet.width,sheet.height);
  const w=sheet.width,h=sheet.height,n=w*h,im=ctx.getImageData(0,0,w,h),d=im.data;
  const queue=new Int32Array(n),seen=new Uint8Array(n);
  if(remove){
    const corners=[0,w-1,(h-1)*w,n-1].map(k=>[d[4*k],d[4*k+1],d[4*k+2]]);
    const bg=[0,1,2].map(ch=>corners.map(c=>c[ch]).sort((a,b)=>a-b).slice(1,3).reduce((a,b)=>a+b,0)/2);
    let start=0,end=0;
    function add(i){
      if(seen[i])return;seen[i]=1;
      const k=i*4;
      if(d[k+3]<10||Math.max(Math.abs(d[k]-bg[0]),Math.abs(d[k+1]-bg[1]),Math.abs(d[k+2]-bg[2]))<=tolerance){
        d[k+3]=0;queue[end++]=i;
      }
    }
    for(let x=0;x<w;x++){add(x);add((h-1)*w+x);}
    for(let y=0;y<h;y++){add(y*w);add(y*w+w-1);}
    while(start<end){const i=queue[start++],x=i%w;if(x)add(i-1);if(x<w-1)add(i+1);if(i>=w)add(i-w);if(i<n-w)add(i+w);}
    // Keep the largest connected silhouette; discard watermarks and specks.
    seen.fill(0);let largest=[];
    for(let i=0;i<n;i++){
      if(seen[i]||d[i*4+3]<10)continue;
      let j=0,m=0;seen[i]=1;queue[m++]=i;
      function visit(k){if(!seen[k]&&d[k*4+3]>=10){seen[k]=1;queue[m++]=k;}}
      while(j<m){const k=queue[j++],x=k%w;if(x)visit(k-1);if(x<w-1)visit(k+1);if(k>=w)visit(k-w);if(k<n-w)visit(k+w);}
      if(m>largest.length)largest=queue.slice(0,m);
    }
    const keep=new Uint8Array(n);for(const i of largest)keep[i]=1;
    for(let i=0;i<n;i++)if(!keep[i])d[i*4+3]=0;
    // A standing character can enclose a patch of backdrop between the feet.
    // Seed only the narrow central knee-gap, never arbitrary light pixels.
    let lx=w,rx=-1,ty=h,bt=-1;
    for(let i=0;i<n;i++)if(keep[i]){const x=i%w,y=Math.floor(i/w);lx=Math.min(lx,x);rx=Math.max(rx,x);ty=Math.min(ty,y);bt=Math.max(bt,y);}
    if(rx>lx&&bt>ty){
      const sy=Math.floor(ty+(bt-ty)*.80),sx=Math.floor(lx+(rx-lx)*.44),seed=sy*w+sx;
      const k=seed*4,neutral=Math.max(d[k],d[k+1],d[k+2])-Math.min(d[k],d[k+1],d[k+2])<22;
      if(neutral&&d[k+3]&&Math.max(...bg.map((v,j)=>Math.abs(v-d[k+j])))<=Math.min(tolerance,32)){
        seen.fill(0);start=0;end=0;add(seed);
        while(start<end){const i=queue[start++],x=i%w;if(x)add(i-1);if(x<w-1)add(i+1);if(i>=w)add(i-w);if(i<n-w)add(i+w);}
      }
    }
    // Neutral cast shadow beneath the shoes is not part of the sprite.
    if(rx>lx&&bt>ty){
      const lower=Math.floor(ty+(bt-ty)*.94);seen.fill(0);start=0;end=0;
      function shadow(i){
        if(seen[i]||i<lower*w)return;seen[i]=1;const k=i*4;
        const vals=[d[k],d[k+1],d[k+2]],lo=Math.min(...vals),hi=Math.max(...vals);
        if(d[k+3]===0||(hi-lo<20&&lo>125&&hi<=230&&Math.max(...bg.map((v,j)=>Math.abs(v-vals[j])))<90)){
          d[k+3]=0;queue[end++]=i;
        }
      }
      for(let x=lx;x<=rx;x++)shadow(bt*w+x);
      for(let y=lower;y<=bt;y++){shadow(y*w+lx);shadow(y*w+rx);}
      while(start<end){const i=queue[start++],x=i%w;if(x)shadow(i-1);if(x<w-1)shadow(i+1);if(i>=w)shadow(i-w);if(i<n-w)shadow(i+w);}
    }
    ctx.putImageData(im,0,0);
  }
  let x0=w,y0=h,x1=-1,y1=-1;
  for(let y=0;y<h;y++)for(let x=0;x<w;x++)if(d[(y*w+x)*4+3]>20){x0=Math.min(x0,x);x1=Math.max(x1,x);y0=Math.min(y0,y);y1=Math.max(y1,y);}
  if(x1-x0<20||y1-y0<30)throw Error("No usable character silhouette. Upload a larger transparent character.");
  const out=document.createElement("canvas");out.width=x1-x0+1;out.height=y1-y0+1;
  out.getContext("2d").drawImage(sheet,x0,y0,out.width,out.height,0,0,out.width,out.height);
  return out;
}
function pointSegment16(x,y,a,b){
  const dx=b[0]-a[0],dy=b[1]-a[1],q=Math.max(0,Math.min(1,((x-a[0])*dx+(y-a[1])*dy)/(dx*dx+dy*dy||1)));
  return (x-a[0]-q*dx)**2+(y-a[1]-q*dy)**2;
}
function rigParts16(asset,rig){
  const key=JSON.stringify(rig.points),cached=rigCache16.get(asset)||new Map();
  if(cached.has(key))return cached.get(key);
  const source=asset.images[0],w=source.width,h=source.height;
  const p=Object.fromEntries(Object.entries(rig.points).map(([k,v])=>[k,[v[0]*w,v[1]*h]]));
  p.root=[(p.hipL[0]+p.hipR[0])/2,(p.hipL[1]+p.hipR[1])/2];
  const tmp=document.createElement("canvas");tmp.width=w;tmp.height=h;
  const tc=tmp.getContext("2d",{willReadFrequently:true});tc.drawImage(source,0,0);
  const rgba=tc.getImageData(0,0,w,h).data;
  const bones=rigBoneDefs16.map(([name,a,b,parent])=>({name,a,b,parent,from:p[a],to:p[b]}));
  const masks=bones.map(()=>new Uint8Array(w*h)),radius=h*.035;
  const head=0,body=1,hipY=p.root[1],shY=(p.shoulderL[1]+p.shoulderR[1])/2;
  const armLeft=bones.slice(2,5),armRight=bones.slice(5,8),legLeft=bones.slice(8,11),legRight=bones.slice(11,14);
  function jointPartition(group,x,y){
    function past(a,b,c){
      const dx=(b[0]-a[0])/(Math.hypot(b[0]-a[0],b[1]-a[1])||1)+(c[0]-b[0])/(Math.hypot(c[0]-b[0],c[1]-b[1])||1);
      const dy=(b[1]-a[1])/(Math.hypot(b[0]-a[0],b[1]-a[1])||1)+(c[1]-b[1])/(Math.hypot(c[0]-b[0],c[1]-b[1])||1);
      return (x-b[0])*dx+(y-b[1])*dy>0;
    }
    const [a,b,c]=group;
    return bones.indexOf(past(b.from,c.from,c.to)?c:past(a.from,b.from,b.to)?b:a);
  }
  function closest(group,x,y){
    let target=group[0],dist=Infinity;
    for(const bone of group){const d=pointSegment16(x,y,bone.from,bone.to);if(d<dist){dist=d;target=bone;}}
    return bones.indexOf(target);
  }
  for(let y=0;y<h;y++)for(let x=0;x<w;x++){
    const i=y*w+x;if(rgba[i*4+3]===0)continue;
    let part;
    const raised=x<p.root[0]?armLeft:armRight;
    const high=raised.some(b=>b.to[1]<shY&&pointSegment16(x,y,b.from,b.to)<radius**2);
    if(high&&(x<p.shoulderL[0]||x>p.shoulderR[0]))part=jointPartition(raised,x,y);
    else if(y<=p.neck[1])part=head;
    else{
      // Taper the torso seam only slightly; arm pivots are inside the sleeves.
      const t=Math.max(0,Math.min(1,(y-shY)/(hipY-shY||1)));
      const lx=p.shoulderL[0]-w*.016;
      const rx=p.shoulderR[0]+w*.020;
      if(y<hipY&&x>=lx&&x<=rx)part=body;
      else if(y<shY)part=body;
      else{
        const candidates=y<hipY? (x<p.root[0]?armLeft:armRight):
          [...armLeft,...armRight,...legLeft,...legRight];
        const closestBone=closest(candidates,x,y);
        const group=closestBone<5?armLeft:closestBone<8?armRight:closestBone<11?legLeft:legRight;
        part=jointPartition(group,x,y);
      }
    }
    masks[part][i]=255;
    // Overlap joined pieces near the joint to prevent cracks when rotating.
    const bone=bones[part];
    for(let j=0;j<bones.length;j++){
      if(j===part)continue;
      const other=bones[j];
      const anchor=other.parent===bone.name?other.from:bone.parent===other.name?bone.from:null;
      const hip=part===body&&other.name.startsWith("thigh")?other.from:
        j===body&&bone.name.startsWith("thigh")?bone.from:null;
      const pt=anchor||hip;
      if(pt&&(x-pt[0])**2+(y-pt[1])**2<radius*radius)masks[j][i]=255;
    }
  }
  const parts={w,h,p,bones,images:{}};
  for(let b=0;b<bones.length;b++){
    // Store trimmed transparent part sprites instead of full-size copies.
    let x0=w,y0=h,x1=-1,y1=-1;
    for(let y=0;y<h;y++)for(let x=0;x<w;x++)if(masks[b][y*w+x]){x0=Math.min(x,x0);y0=Math.min(y,y0);x1=Math.max(x,x1);y1=Math.max(y,y1);}
    if(x1<0)continue;
    const out=document.createElement("canvas");out.width=x1-x0+1;out.height=y1-y0+1;
    const cx=out.getContext("2d"),data=cx.createImageData(out.width,out.height);
    for(let y=0;y<out.height;y++)for(let x=0;x<out.width;x++){
      const i=(y+y0)*w+x+x0,j=(y*out.width+x)*4;if(!masks[b][i])continue;
      data.data[j]=rgba[i*4];data.data[j+1]=rgba[i*4+1];data.data[j+2]=rgba[i*4+2];data.data[j+3]=rgba[i*4+3];
    }
    cx.putImageData(data,0,0);parts.images[bones[b].name]={canvas:out,x:x0,y:y0};
  }
  if(cached.size>=4)cached.delete(cached.keys().next().value);cached.set(key,parts);rigCache16.set(asset,cached);return parts;
}
function poseRig16(action,t,u){
  const p={lift:0,lean:0,head:0},cycle=Math.sin(t*2*Math.PI*(action==="run"?2.1:1.2)),bend=Math.sin(Math.PI*u);
  const set=(v)=>Object.assign(p,v);
  if(action==="walk"||action==="run"){
    const a=action==="run"?31:18;
    set({thighL:a*cycle,thighR:-a*cycle,shinL:-Math.max(0,-cycle)*30,shinR:-Math.max(0,cycle)*30,
      armL:-a*cycle,armR:a*cycle,foreL:-Math.abs(cycle)*20,foreR:-Math.abs(cycle)*20,lift:Math.abs(cycle)*(action==="run"?.035:.012),lean:action==="run"?-7:0});
  }else if(action==="wave")set({armR:-40*bend,foreR:-80*bend,handR:24*Math.sin(t*9)*bend,head:3*Math.sin(t*4)});
  else if(action==="talk")set({armR:-12-16*Math.sin(t*3),foreR:-25+18*Math.sin(t*4),head:3*Math.sin(t*5)});
  else if(action==="jump")set({lift:.30*bend,thighL:-25*bend,thighR:24*bend,shinL:40*bend,shinR:-42*bend,armL:40*bend,armR:-40*bend,head:-5*bend});
  else if(action==="punch")set({armR:-75*bend,foreR:-30*bend,armL:18*bend,foreL:55*bend,lean:-8*bend,thighL:12*bend,thighR:-15*bend});
  else if(action==="kick")set({thighR:-95*bend,shinR:-20*Math.sin(2*Math.PI*u),thighL:8*bend,armL:25*bend,armR:-30*bend,lean:10*bend,lift:.025*bend});
  else if(action==="block")set({armR:-20*bend,foreR:-104*bend,armL:25*bend,foreL:100*bend,thighL:15*bend,thighR:-15*bend,head:-4*bend});
  else if(action==="recoil")set({lean:18*bend,head:14*bend,armL:35*bend,armR:-30*bend,thighL:18*bend,thighR:-12*bend,lift:.025*bend});
  else if(action==="fight"){
    const a=u<.33?"block":u<.66?"punch":"kick",local=(u*3)%1;return poseRig16(a,t,local);
  }else set({lift:.003*(1+Math.sin(t*3)),head:1.7*Math.sin(t*2)});
  return p;
}
function drawRig16(ctx,rig,s,w,h,z,dx,dy,t,u,viseme,hit){
  const actor=actor17(rig,s.imageScene,u,t,w,h,hit);if(!actor)return;
  const {parts,matrices,pose,dir}=actor,p=parts.p,sc=actor.sc*z;
  const sx=w/2+(actor.sx-w/2)*z+dx,sy=h/2+(actor.sy-h/2)*z+dy;
  ctx.save();ctx.fillStyle="rgba(8,12,24,.27)";ctx.beginPath();
  ctx.ellipse(sx,sy,parts.w*sc*.37*(1-pose.lift),h*.012,0,0,Math.PI*2);ctx.fill();
  ctx.translate(sx,sy);ctx.scale(dir*sc,sc);ctx.translate(-p.root[0],-parts.h);
  const acting=rig.expression==="acting";
  const action=state17(rig,s.imageScene,u).b.action;
  const eyes=acting?(pose.flinch?"surprised":["block","kick","flying kick","punch"].includes(action)?"focused":"neutral"):rig.expression;
  for(const name of rigDrawOrder16){
    const sprite=parts.images[name];if(!sprite)continue;
    const m=matrices[name];
    ctx.save();ctx.transform(m.a,m.b,m.c,m.d,m.e,m.f);ctx.drawImage(sprite.canvas,sprite.x,sprite.y);
    if(name==="head"&&(rig.blink||rig.expression!=="neutral")){
      const blink=(rig.blink||acting)?1-smooth17(Math.abs((t+(rig.role==="partner"?.6:0))%3.17-1.4)/.106):0;
      if(blink||eyes!=="neutral")for(const [x,y] of [p.eyeL,p.eyeR]){
        const rx=parts.w*.128,ry=parts.h*.065;
        ctx.save();ctx.beginPath();ctx.ellipse(x,y,rx,ry,0,0,Math.PI*2);ctx.clip();
        ctx.drawImage(sprite.canvas,x-sprite.x-rx,y-sprite.y-ry,rx*2,1,x-rx,y-ry,2*rx,2*ry);
        ctx.translate(x,y);ctx.scale(1,(1-.96*blink)*(eyes==="focused"?.63:eyes==="surprised"?1.18:1));
        ctx.drawImage(sprite.canvas,x-sprite.x-rx,y-sprite.y-ry,rx*2,ry*2,-rx,-ry,rx*2,ry*2);ctx.restore();
      }
    }
    // Optional cartoon mouth movement using the existing local speech cues.
    // The original smile is warped in place, rather than replacing the face.
    if(name==="head"&&rig.mouth&&s.imageScene.speaker16===rig.role&&viseme&&!["X","A"].includes(viseme)){
      const [mx,my]=p.mouth,rw=parts.w*.115,rh=parts.h*.021,[wide,stretch]=
        ({B:[1.08,1.1],C:[1.05,1.5],D:[1.08,1.95],E:[.84,1.65],F:[.73,1.35],G:[1,1.16],H:[1,1.43]})[viseme]||[1,1];
      if(rig.drawMouth){
        ctx.save();ctx.beginPath();ctx.ellipse(mx,my,rw*.55*wide,rh*(stretch-.85),0,0,Math.PI*2);
        ctx.fillStyle="#311925";ctx.fill();ctx.strokeStyle="#fff";ctx.lineWidth=parts.h*.004;ctx.stroke();
        ctx.clip();ctx.fillStyle="#ff8696";ctx.beginPath();ctx.ellipse(mx,my+rh*stretch*.65,rw*.46,rh*.62,0,0,Math.PI*2);ctx.fill();
        ctx.restore();
      }else{
      ctx.save();ctx.beginPath();ctx.ellipse(mx,my,rw,rh*stretch,0,0,Math.PI*2);ctx.clip();
      ctx.translate(mx,my);ctx.scale(wide,stretch);ctx.translate(-mx,-my);ctx.drawImage(sprite.canvas,sprite.x,sprite.y);ctx.restore();
      }
    }
    ctx.restore();
  }
  ctx.restore();
}
function paintRigDraft16(){
  by("traceTools17").hidden=!rigDraft16?.outline;
  const preview=by("rigPreview16");if(!rigDraft16){preview.hidden=true;return;}
  preview.hidden=false;const a=rigDraft16.canvas,ratio=Math.min(1,310/a.width,420/a.height);
  preview.width=Math.round(a.width*ratio);preview.height=Math.round(a.height*ratio);
  const c=preview.getContext("2d");c.clearRect(0,0,preview.width,preview.height);c.drawImage(a,0,0,preview.width,preview.height);
  if(rigDraft16.outline){
    c.beginPath();c.strokeStyle="#5effd8";c.lineWidth=2;
    for(const [x,y] of rigDraft16.outline){c.lineTo(x*preview.width,y*preview.height);c.fillStyle="#ffb010";c.fillRect(x*preview.width-2,y*preview.height-2,4,4);}
    c.closePath();c.stroke();return;
  }
  const pt=(k)=>rigDraft16.points[k].map((v,i)=>v*(i?preview.height:preview.width));
  c.strokeStyle="#67e8f9";c.lineWidth=2;
  for(const [,a,b] of rigBoneDefs16){if(!rigDraft16.points[a]||!rigDraft16.points[b])continue;c.beginPath();c.moveTo(...pt(a));c.lineTo(...pt(b));c.stroke();}
  for(const k of Object.keys(rigDraft16.points)){c.beginPath();c.arc(...pt(k),5,0,Math.PI*2);c.fillStyle=k===by("rigJoint16").value?"#fbbf24":"#67e8f9";c.fill();}
}
function refreshRigs16(data){
  const list=by("rigList16");if(!list)return;list.replaceChildren();
  (data.rigs||[]).forEach((r,i)=>{
    const box=document.createElement("div");box.className="image-layer15";
    const title=document.createElement("strong");title.textContent=r.name+" · "+r.role;box.append(title);
    const edit=(key,value)=>updateImage15(d=>d.rigs[i][key]=value,true);
    function field(label,key,values){
      const wrap=document.createElement("label");wrap.textContent=label;
      const input=document.createElement(values?"select":"input");
      if(values){for(const v of values)input.add(new Option(v,v));input.value=r[key];}
      else if(["flip","mouth","blink","drawMouth"].includes(key)){input.type="checkbox";input.checked=r[key];}
      else{input.type="number";input.value=r[key];}
      input.onchange=()=>edit(key,values?input.value:["flip","mouth","blink","drawMouth"].includes(key)?input.checked:+input.value);wrap.append(input);box.append(wrap);
    }
    field("Character action","action",["script",...rigActions16]);field("Role","role",["lead","partner"]);field("Horizontal position %","x");field("Floor position %","floor");field("Character height %","height");field("Travel % (0 auto)","travel");field("Mirror","flip");field("Animate mouth","mouth");field("Draw mouth on blank face","drawMouth");field("Blink (adjust eye markers)","blink");field("Eyes","expression",["neutral","focused","surprised","acting"]);
    const track=document.createElement("button");
    track.textContent=r.capture?"Remove tracked arms":"Import COCO-17 arm motion";
    track.onclick=()=>{
      if(r.capture){edit("capture",null);return;}
      const file=document.createElement("input");file.type="file";file.accept=".json";
      const original=scenes[index];
      file.onchange=()=>work(async()=>{
        const src=file.files[0];if(!src)return;
        if(src.size>2000000)throw Error("Pose file exceeds 2 MB.");
        const frames=JSON.parse(await src.text()).frames;
        if(!Array.isArray(frames)||frames.length>900)throw Error("Expected up to 900 COCO frames.");
        const rows=frames.map(row=>row.slice(5,11).map(pt=>pt.slice(0,2)));
        if(!validTrack20(rows))throw Error("Provide at least two frames with visible shoulders, elbows and wrists.");
        if(scenes[index]!==original||imageState15().rigs[i]!==r)throw Error("Shot changed. Reopen the motion file.");
        edit("capture",rows);
      });
      file.click();
    };box.append(track);
    const all=document.createElement("button");all.textContent="Reuse in every image shot";all.onclick=()=>{
      checkpoint();for(const s of scenes){if(!s.imageScene)continue;const existing=s.imageScene.rigs||[];s.imageScene.rigs=[...existing.filter(x=>x.role!==r.role),structuredClone(r)].slice(0,4);}
      reset(index);scheduleDraft();message("Character reused across all image shots.");
    };box.append(all);
    const side=document.createElement("button");side.textContent=r.profile?"Remove action profile":"Attach uploaded right-facing view";
    side.onclick=()=>work(async()=>{
      if(r.profile){updateImage15(d=>Object.assign(d.rigs[i],{profile:"",profilePoints:null}),true);return;}
      const draft=rigDraft16;
      if(!draft||draft.outline||draft.editing!==null)throw Error("Upload a right-facing full-body pose and adjust its joint markers first.");
      const item=await decodeAsset15({id:id15(),name:r.name+" profile",src:draft.canvas.toDataURL("image/webp",.98)});
      storeAssets15([item]);updateImage15(d=>Object.assign(d.rigs[i],{profile:item.id,profilePoints:structuredClone(draft.points)}),true);
      rigDraft16=null;paintRigDraft16();
    });box.append(side);
    const swap=document.createElement("button");swap.textContent="Use uploaded pose in this shot";
    swap.onclick=()=>work(async()=>{
      const draft=rigDraft16;
      if(!draft||draft.outline||draft.editing!==null)throw Error("Upload a new view and check its joint markers first.");
      const item=await decodeAsset15({id:id15(),name:r.name,src:draft.canvas.toDataURL("image/webp",.98)});
      storeAssets15([item]);updateImage15(d=>Object.assign(d.rigs[i],{asset:item.id,points:structuredClone(draft.points)}),true);
      rigDraft16=null;paintRigDraft16();
    });box.append(swap);
    const editJoints=document.createElement("button");editJoints.textContent="Edit joints";editJoints.onclick=()=>{
      const a=imageAssets15.get(r.asset);if(!a)return;rigDraft16={canvas:a.images[0],points:structuredClone(r.points),asset:r.asset,editing:i};
      by("rigName16").value=r.name;by("rigRole16").value=r.role;paintRigDraft16();message("Select a joint and click its new position on the character.");
    };box.append(editJoints);
    const remove=document.createElement("button");remove.textContent="Remove character";remove.onclick=()=>updateImage15(d=>d.rigs.splice(i,1),true);box.append(remove);list.append(box);
  });
}
function setupRig16(){
  by("align17").onclick=()=>{
    const d=structuredClone(imageState15());
    if(!stage17(d,cv.height>cv.width?405:1280,720))return message("Add both roles and a lead strike. Check floor heights and scale if they miss.");
    updateImage15(data=>data.rigs=d.rigs,true);
    message("Partner aligned for the sequence. Preview each hit.");
  };
  by("rigExample16").onclick=()=>{by("idea").value="Background: 1\nDuration: 4\nAction: Max runs then jumps\nCamera: tracking\nNarration: Max spots danger ahead.\nSound: footsteps\n\nBackground: 1\nDuration: 4\nAction: Max flying kick\nPartner action: Villain blocks\nCamera: impact\nDialogue: Max: Not today!\nSound: impact and sparks";};
  const joint=by("rigJoint16");for(const k of Object.keys(rigPoints16))joint.add(new Option(k,k));joint.onchange=paintRigDraft16;
  by("rigFile16").onchange=e=>{
    const file=e.target.files[0];e.target.value="";if(!file)return;
    work(async()=>{
      if(!["image/png","image/jpeg","image/webp"].includes(file.type)||file.size>12000000)throw Error("Choose a PNG, JPEG or WebP under 12 MB.");
      const image=await createImageBitmap(file);try{
        const outline=by("outline17").checked;
        const canvas=trimRig16(image,!outline&&by("rigRemoveBg16").checked,+by("rigTolerance16").value);
        rigDraft16={canvas,outline:outline?[]:null,points:structuredClone(rigPoints16),asset:null,editing:null};
        by("rigName16").value=file.name.replace(/\.[^.]+$/,"").slice(0,60);paintRigDraft16();
        message("Check the blue joint markers. Adjust any joint using the selector and the artwork.");
      }finally{image.close();}
    });
  };
  by("rigPreview16").onclick=e=>{
    if(!rigDraft16)return;const r=e.currentTarget.getBoundingClientRect();
    const point=[(e.clientX-r.left)/r.width,(e.clientY-r.top)/r.height];
    if(rigDraft16.outline)rigDraft16.outline.push(point);
    else rigDraft16.points[joint.value]=point;
    paintRigDraft16();
  };
  by("sam18").onclick=()=>work(async()=>{
    const d=rigDraft16;
    if(!d?.outline||d.outline.length<2)throw Error("Mark two opposite corners around the character.");
    const xs=d.outline.map(p=>p[0]),ys=d.outline.map(p=>p[1]);
    message("Isolating the character with local SAM 2…");
    const {src}=await api("segment18",{image:d.canvas.toDataURL("image/jpeg",.96),
      box:[Math.min(...xs),Math.min(...ys),Math.max(...xs),Math.max(...ys)]});
    const img=new Image();img.src=src;await img.decode();
    d.canvas=trimRig16(img,false);d.outline=null;paintRigDraft16();
    message("Check the mask and adjust the joints.");
  });
  by("undoTrace17").onclick=()=>{rigDraft16?.outline?.pop();paintRigDraft16();};
  by("applyTrace17").onclick=()=>{
    const d=rigDraft16;if(!d?.outline||d.outline.length<3)return message("Mark at least three points.");
    const a=document.createElement("canvas");a.width=d.canvas.width;a.height=d.canvas.height;
    const ctx=a.getContext("2d");ctx.beginPath();
    for(const [x,y] of d.outline)ctx.lineTo(x*a.width,y*a.height);
    ctx.closePath();ctx.clip();ctx.drawImage(d.canvas,0,0);
    try{d.canvas=trimRig16(a,false);d.outline=null;paintRigDraft16();message("Adjust joints on the cutout.");}
    catch(e){message(e.message);}
  };
  by("rigAdd16").onclick=()=>work(async()=>{
    if(rigDraft16?.outline)throw Error("Finish the outline first.");
    if(!rigDraft16)throw Error("Upload a character image first.");
    const scene=scenes[index],data=cleanImageScene15(imageState15());
    if(data.rigs.length>=4&&rigDraft16.editing===null)throw Error("At most four rigged characters per shot.");
    checkpoint();
    let asset=rigDraft16.asset;
    if(!asset){
      const src=rigDraft16.canvas.toDataURL("image/webp",.98);
      const item=await decodeAsset15({id:id15(),name:by("rigName16").value||"Character",src});
      storeAssets15([item]);asset=item.id;
    }
    const editing=rigDraft16.editing;
    const old=editing===null?{}:data.rigs[editing]||{};
    const r=cleanRig16({...old,asset,points:rigDraft16.points,name:by("rigName16").value,role:by("rigRole16").value,
      ...(editing===null?{x:by("rigRole16").value==="partner"?72:45,mouth:true,expression:"acting",flip:by("rigRole16").value==="partner"}: {})});
    if(editing!==null)data.rigs[editing]=r;else data.rigs.push(r);
    scene.imageScene=data;rigParts16(imageAssets15.get(asset),r);
    rigDraft16=null;paintRigDraft16();reset(index);scheduleDraft();message("Character rig created. Choose an action and Play.");
  });
  for(const [id,key] of [["rigAction16","action16"],["rigPartner16","partner16"],["rigSpeaker16","speaker16"]])by(id).onchange=e=>updateImage15(d=>d[key]=e.target.value,true);
}
// A deterministic storyboard format, one block per beat, without a local LLM.
async function buildRigStoryboard16(){
  const files=[...by("imageBatch15").files].sort(naturalFile15);
  if(!files.length||files.length>40)throw Error("Upload 1–40 numbered clean backgrounds.");
  const source=by("idea").value.trim();
  const blocks=source.split(/\n\s*\n/).filter(x=>x.trim());
  if(!blocks.length||blocks.length>120)throw Error("Enter 1–120 script blocks separated by blank lines.");
  const specs=blocks.map((block,i)=>{
    const spec={};for(const line of block.split(/\r?\n/)){
      const hit=line.match(/^\s*([a-z ]+):\s*(.+)$/i);if(hit)spec[hit[1].trim().toLowerCase()]=hit[2].trim();
    }
    const text=spec.dialogue||spec.narration||"";
    if(!text||text.length>400)throw Error("Block "+(i+1)+": enter Dialogue or Narration, up to 400 characters.");
    const bg=spec.background?Number(spec.background)-1:i;
    if(!Number.isInteger(bg)||bg<0||bg>=files.length)throw Error("Block "+(i+1)+": select a valid Background number.");
    return {...spec,text,bg};
  });
  const assets=[];for(const file of files)assets.push(await fileAsset15(file));storeAssets15(assets);
  const previous=scenes.flatMap(s=>s.imageScene?.rigs||[]);
  const reusable=[...new Map(previous.map(r=>[r.role,r])).values()];
  const roles=new Map([["max","lead"],["lead","lead"],["partner","partner"],["villain","partner"],["narrator","none"]]);
  for(const r of reusable)roles.set(r.name.trim().toLowerCase(),r.role);
  for(const spec of specs)for(const [key,role] of [["action","lead"],["partner action","partner"]]){
    const name=spec[key]?.split(/\s+/)[0]?.toLowerCase();
    if(name&&!roles.has(name)&&parseRigAction16(name)==="idle")roles.set(name,role);
  }
  const next=specs.map((spec,i)=>{
    const [camera,zoom]=rigCamera16(spec.camera);
    const match=spec.dialogue?.match(/^([^:]{1,60}):\s*(.+)$/);
    const text=match?match[2]:spec.text;
    const role=spec.dialogue?(roles.get(match?.[1].trim().toLowerCase())||"lead"):"none";
    const voice=role==="partner"?"Deep":by("narration").value;
    const action=spec.action||(spec.dialogue?"talk":"idle");
    const effect=/spark|impact|hit|punch|kick/i.test(spec.sound||"")?"impact":/step|run|walk/i.test(spec.sound||"")?"footsteps":"none";
    return enrich({text,person:by("leadCast").value,speaker:"narrator",castVoice:voice,other:"none",action:"stand",zoom,
      effect,transition:"cut",imageScene:{background:assets[spec.bg].id,duration:limit15(spec.duration,1,120,+by("imageBatchDuration15").value),
        camera,requiresRig16:true,effect:/spark/i.test(spec.sound||"")?"sparks":"none",action16:action,partner16:spec["partner action"]||"idle",speaker16:role,rigs:structuredClone(reusable),layers:[]}},i);
  });
  scenes=next;by("directorMode").value="builtin";reset();showScript(false);by("imagePanel15").open=true;reviewShots();
  message(next.length+" shots ready. Upload a character, then reuse its rig in every image shot.");
}
