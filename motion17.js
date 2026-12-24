// One normalized action timeline for preview, export and the audio mixer.
function beats17(r,d){
  const actions=r.action==="script"?rigCommands16(r.role==="partner"?d.partner16:d.action16):[r.action];
  return actions.flatMap((a,i)=>{
    const sub=a==="fight"?["block","punch","kick"]:[a];
    return sub.map((action,j)=>({action,start:(i+j/sub.length)/actions.length,length:1/(sub.length*actions.length)}));
  });
}
const moving17=b=>["walk","run"].includes(b.action);
const clamp17=x=>Math.max(0,Math.min(1,x));
function smooth17(x){x=clamp17(x);return x*x*(3-2*x);}
function state17(r,d,u){
  const beats=beats17(r,d),b=beats.find(b=>u<b.start+b.length)||beats.at(-1);
  const moves=beats.filter(moving17),span=moves.reduce((n,m)=>n+m.length,0);
  const distance=r.travel||(span?(r.flip?-22:22):0);
  const progress=span?moves.reduce((n,m)=>n+m.length*clamp17((u-m.start)/m.length),0)/span:u;
  return {b,x:r.x+distance*(progress-.5),v:clamp17((u-b.start)/b.length),stride:span?distance*b.length/span:0};
}
// Solve a knee in sprite coordinates. The shoe stays level during stance.
function plant17(parts,matrices,side,dx,dy){
  const p=parts.p,H=p["hip"+side],K=p["knee"+side],A=p["ankle"+side];
  const start=matrices.body.transformPoint({x:H[0],y:H[1]});
  const x=A[0]+dx-start.x,y=A[1]+dy-start.y;
  const a=Math.hypot(K[0]-H[0],K[1]-H[1]),b=Math.hypot(A[0]-K[0],A[1]-K[1]);
  if(Math.min(a,b)<1)return;
  const dist=Math.max(Math.abs(a-b)+.001,Math.min(a+b,Math.hypot(x,y)));
  const base=Math.atan2(y,x),angle=base-Math.acos(Math.max(-1,Math.min(1,(a*a+dist*dist-b*b)/(2*a*dist))));
  const knee=[start.x+a*Math.cos(angle),start.y+a*Math.sin(angle)];
  const end=[start.x+dist*Math.cos(base),start.y+dist*Math.sin(base)];
  function align(from,to,origin,theta){
    return new DOMMatrix().translate(...origin).rotate((theta-Math.atan2(to[1]-from[1],to[0]-from[0]))*180/Math.PI).translate(-from[0],-from[1]);
  }
  matrices["thigh"+side]=align(H,K,[start.x,start.y],angle);
  matrices["shin"+side]=align(K,A,knee,Math.atan2(end[1]-knee[1],end[0]-knee[0]));
  matrices["foot"+side]=new DOMMatrix().translate(end[0]-A[0],end[1]-A[1]);
}
function actor17(r,d,u,t,w,h,contact=null){
  const {b,x,v:local,stride}=state17(r,d,u),a=b.action;
  // The strike stays at the beat midpoint shared by the sound and contact tracks.
  const seconds=d.duration*b.length;
  const window={"flying kick":.96,jump:.90,kick:.73,punch:.52}[a]||seconds;
  const v=clamp17(.5+(local-.5)*seconds/Math.min(seconds,window));
  const profile=r.profilePoints&&imageAssets15.get(r.profile)&&!["idle","wave","talk"].includes(a);
  const asset=imageAssets15.get(profile?r.profile:r.asset);if(!asset)return null;
  const parts=rigParts16(asset,profile?{...r,points:r.profilePoints}:r);
  const sc=h*r.height/100/parts.h,dir=r.flip?-1:1;
  const pose=poseRig16(a,t,v),matrices={};
  let shift=0,crouch=0,swing=0;
  if(moving17(b)){
    const run=a==="run",travel=stride*w/100/sc*dir;
    const cycles=Math.max(1,Math.ceil(Math.abs(travel)/parts.h/.28),Math.round(d.duration*b.length*(run?1.8:1.1)));
    const phase=v*cycles,gate=smooth17(phase*4)*smooth17((cycles-phase)*4);
    // Move just one foot per half-cycle. The stance target is constant in world space.
    const step=Math.min(2*cycles-1,Math.floor(phase*2)),f=phase*2-step;
    const span=travel/(2*cycles);
    pose.leftSwing=step%2===0;
    const planted=(step===0?0:step+.5);
    const from=step===0?0:step-.5,to=Math.min(step+1.5,cycles*2);
    const active=from+(to-from)*smooth17(f);
    pose.feet=[active,planted].map(q=>(q-phase*2)*span);
    swing=Math.sin(Math.PI*f)**2*(run?.068:.034)*parts.h;
    const wave=-Math.cos(phase*2*Math.PI)*gate;
    crouch=(.023+.011*Math.cos(phase*4*Math.PI))*gate;
    Object.assign(pose,{lift:0,lean:(run?-6:-2)*gate,armL:wave*30,armR:-wave*30,foreL:-gate*28,foreR:-gate*24,head:gate*3});
    pose.head-=2*Math.sin(phase*4*Math.PI)*gate;
  }
  if(a==="idle"||a==="talk"){
    const breath=Math.sin(t*2.8),accent=Math.sin(t*4.7)*Math.sin(t*2.3);
    crouch=.006+.004*breath;
    shift=.006*Math.sin(t*1.9);
    pose.lean=-1.5*breath;
    if(a==="talk"){pose.head+=4*accent;pose.foreR-=12*accent;}
  }
  if(a==="jump"){
    const f=clamp17((v-.16)/.68);
    pose.lift=.26*4*f*(1-f);
    crouch=.034*(Math.sin(Math.PI*clamp17(v/.16))+Math.sin(Math.PI*clamp17((v-.84)/.16)));
    Object.assign(pose,{thighL:23*pose.lift/.26,thighR:-32*pose.lift/.26,shinL:-26*pose.lift/.26,shinR:48*pose.lift/.26});
  }
  if(a==="kick"||a==="punch"){
    const hit=smooth17((v-.36)/.14)*(1-smooth17((v-.57)/.32));
    const wind=smooth17((v-.10)/.20)*(1-smooth17((v-.34)/.16));
    shift=(a==="kick"?-.034:.042)*hit-.019*wind;
    crouch=(a==="kick"?.006:.025)*wind*(1-hit);
    pose.lift=0;pose.lean=(a==="kick"?11:-9)*hit;
    if(a==="kick")Object.assign(pose,{thighR:-103*hit-38*wind,shinR:54*wind-8*hit,footR:23*hit,armL:24*hit,foreL:-36*hit,armR:-22*hit});
    else Object.assign(pose,{armR:-61*hit,foreR:6*hit-51*wind});
  }
  if(a==="flying kick"){
    const arc=clamp17((v-.2)/.60),reach=smooth17((v-.35)/.15)*(1-smooth17((v-.54)/.18));
    const load=Math.sin(Math.PI*clamp17(v/.2))**2;
    const land=Math.sin(Math.PI*clamp17((v-.8)/.20))**2;
    crouch=.05*load+.063*land;
    shift=-.018*load+.022*land;
    pose.lean=-8*load-11*land;
    pose.lift=.19*4*arc*(1-arc);
    const tuck=pose.lift/.19;
    Object.assign(pose,{lean:pose.lean+12*tuck,thighR:-45*tuck-60*reach,shinR:62*(tuck-reach)-8*reach,
      thighL:-27*tuck,shinL:100*tuck,footR:24*reach,armL:46*tuck,armR:-54*tuck,head:-10*tuck});
  }
  if(a==="block"){
    const guard=smooth17(v/.24)*(1-smooth17((v-.76)/.24));
    Object.assign(pose,{armR:-36*guard,foreR:-105*guard,armL:-52*guard,foreL:-96*guard,
      head:7*guard,lean:-6*guard});
    shift=-.022*guard;crouch=.034*guard;
  }
  if(a==="recoil"&&d.rigs.some(o=>o.role!==r.role&&beats17(o,d).some(q=>["kick","punch","flying kick"].includes(q.action)))){
    Object.assign(pose,{lean:0,head:0,armL:0,armR:0,lift:0});
  }
  if(contact?.target===r){
    const age=(u-contact.u)*d.duration;
    if(age>=0&&age<.36){
      const impulse=(contact.blocked?.32:1)*smooth17(age/.075)*(1-smooth17((age-.075)/.285));
      shift+=dir*contact.dir*.045*impulse;crouch+=.03*impulse;
      pose.flinch=impulse;
      const reaction=impulse;
      pose.lean-=dir*contact.dir*14*reaction;pose.head-=dir*contact.dir*7*reaction;
    }
  }
  if(r.capture&&["talk","wave","idle","walk","run"].includes(a))applyTrack20(pose,parts.p,r.capture,u);
  const grounded=!pose.lift||!["jump","flying kick"].includes(a);
  if(grounded)pose.lift=0;
  // Counter the lower hip's rotation so the supporting leg can reach the floor.
  if(grounded)crouch+=Math.abs(Math.sin(pose.lean*Math.PI/180))*.065;
  for(const bone of parts.bones.slice(1).concat(parts.bones[0])){
    const parent=matrices[bone.parent]||new DOMMatrix().translate(shift*parts.h,(crouch-pose.lift)*parts.h);
    const [px,py]=bone.from;
    matrices[bone.name]=parent.translate(px,py).rotate((bone.name==="body"?pose.lean:pose[bone.name])||0).translate(-px,-py);
  }
  if(grounded){
    const [active,stance]=pose.feet||[0,0];
    plant17(parts,matrices,"L",pose.leftSwing?active:stance,pose.leftSwing?-swing:0);
    if(a!=="kick"||v<=.14||v>=.89)plant17(parts,matrices,"R",pose.leftSwing?stance:active,pose.leftSwing?0:-swing);
  }
  const sx=w*x/100,sy=h*r.floor/100;
  function point(bone,key){
    const [x,y]=parts.p[key],q=matrices[bone].transformPoint({x,y});
    return [sx+dir*sc*(q.x-parts.p.root[0]),sy+sc*(q.y-parts.h)];
  }
  return {parts,matrices,sx,sy,dir,sc,pose,point};
}
function contacts17(d,w,h){
  const hits=[];let strikes=false;
  for(const r of d.rigs||[]){
    const other=d.rigs.find(o=>o.role!==r.role);
    for(const b of beats17(r,d)){
      if(!["kick","punch","flying kick"].includes(b.action))continue;
      strikes=true;
      const offsets=other?[0,-.025,.025,-.05,.05,-.075,.075,-.10,.10,-.15,.15]:[0];
      for(const offset of offsets){
      const u=b.start+b.length*(.5+offset),t=u*d.duration;
      const actor=actor17(r,d,u,t,w,h);if(!actor)continue;
      const [x,y]=b.action.endsWith("kick")?actor.point("footR","toeR"):actor.point("handR","handR");
      let blocked=false;
      if(other){
        const target=actor17(other,d,u,t,w,h);if(!target)continue;
        if((target.sx-actor.sx)*actor.dir<=0)continue;
        const radius=target.sc*target.parts.h*.14;
        const guard=state17(other,d,u).b.action==="block";
        const lines=[["body","root","neck"],["head","neck","mouth"]];
        if(guard){
          const arms=[["foreR","elbowR","wristR"],["foreL","elbowL","wristL"]];
          blocked=arms.some(([bone,i,j])=>pointSegment16(x,y,target.point(bone,i),target.point(bone,j))<=(radius*.75)**2);
          if(blocked)lines.push(...arms);
        }
        if(!lines.some(([bone,i,j])=>pointSegment16(x,y,target.point(bone,i),target.point(bone,j))<=radius**2))continue;
      }
      hits.push({u,x,y,blocked,target:other,dir:actor.dir});
      break;
      }
    }
  }
  return strikes?hits.sort((a,b)=>a.u-b.u):null;
}
function audioShot17({overlay,...s}){
  const d=s.imageScene;if(!d?.rigs?.length)return s;
  const hits=contacts17(d,cv.height>cv.width?405:1280,720);
  if(hits)s.hitTimes17=hits.map(hit=>hit.u);
  s.moves17=d.rigs.flatMap(r=>beats17(r,d).filter(moving17).map(b=>[b.action,b.start,b.start+b.length]));
  return s;
}

// Place the partner near the extended limb. Keep the user's floor and scale.
function stage17(d,w,h){
  const lead=d.rigs.find(r=>r.role==="lead"),other=d.rigs.find(r=>r.role==="partner");
  if(!lead||!other)return false;
  const strikes=contacts17({...d,rigs:[lead]},w,h);
  const hit=strikes?.[0];
  if(!hit)return false;
  const original={...other};
  other.flip=!lead.flip;
  const direction=lead.flip?-1:1;
  const base=hit.x*100/w+other.x-state17(other,d,hit.u).x;
  let best=0,position;
  for(const gap of [.34,.30,.26,.22,.18,.15,.115,.09,.06,.03,0]){
    other.x=base+direction*gap*h*other.height/w;
    if(other.x<0||other.x>100)continue;
    const landed=contacts17(d,w,h).filter(q=>q.target===other&&q.dir===direction);
    if(!landed.some(q=>Math.abs(q.u-hit.u)<=.15*beats17(lead,d).find(b=>hit.u>=b.start&&hit.u<b.start+b.length)?.length))continue;
    if(landed.length>best){best=landed.length;position=other.x;}
    if(best===strikes.length)break;
  }
  if(best){
    other.x=position;
    return true;
  }
  Object.assign(other,original);return false;
}

// Retarget COCO-17 shoulder/elbow/wrist directions. Keep the sprite's limb lengths.
function applyTrack20(pose,p,track,u){
  const frame=clamp17(u)*(track.length-1),i=Math.floor(frame);
  const angle=([x,y],[a,b])=>Math.atan2(b-y,a-x)*180/Math.PI;
  const wrap=a=>a-360*Math.round(a/360);
  for(const [side,k] of [["L",0],["R",1]]){
    let parent=pose.lean;
    for(const [bone,key,next,j] of [["arm","shoulder","elbow",k],["fore","elbow","wrist",k+2]]){
      const sample=n=>angle(track[n][j],track[n][j+2]);
      const start=sample(i),end=sample(Math.min(i+1,track.length-1));
      const absolute=start+(frame-i)*wrap(end-start)-angle(p[key+side],p[next+side]);
      pose[bone+side]=wrap(absolute-parent);
      parent=absolute;
    }
  }
}
