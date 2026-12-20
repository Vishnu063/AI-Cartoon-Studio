let tracksKey="";
function refreshTracks(){
  const host=by("tracks");
  const key=JSON.stringify(scenes.map((s,i)=>[s.action,s.castVoice,s.music,s.fxGain,s.effect,s.volume,times[i]?.frames]));
  if(key!==tracksKey){
    tracksKey=key;
    host.replaceChildren(...scenes.map((s,i)=>{
      const button=document.createElement("button");
      button.draggable=true;
      const d=times[i].frames/30;
      button.style.width=Math.min(240,Math.max(125,d*45))+"px";
      for(const text of [(i+1)+" · "+s.action+" "+d.toFixed(1)+"s",s.castVoice+" "+s.volume+"%","FX "+s.fxGain+"% · "+s.effect,"Music · "+s.music+"%"]){
        const span=document.createElement("span");span.textContent=text;button.append(span);
      }
      button.onclick=()=>select(i);
      button.ondragstart=e=>e.dataTransfer.setData("application/x-studio",String(i));
      button.ondragover=e=>e.preventDefault();
      button.ondrop=e=>{
        e.preventDefault();
        const from=e.dataTransfer.getData("application/x-studio");
        if(!from||!scenes[+from])return;
        checkpoint();scenes.splice(i,0,scenes.splice(+from,1)[0]);reset(i);
      };
      return button;
    }));
  }
  [...host.children].forEach((b,i)=>b.classList.toggle("selected",i===index));
}
refreshTracks();
const checkpoint=()=>document.dispatchEvent(new Event("studio-edit"));
function changeSize(key){
  const input=by(key);
  checkpoint();scenes[index][key]=Math.max(+input.min,Math.min(+input.max,+input.value));select(index);
}
for(const key of ["castScale","objectScale"])by(key).onchange=()=>changeSize(key);
by("artMove").onchange=e=>{checkpoint();scenes[index].artMove=e.target.value;paint(frame);};
by("centerCast").onclick=()=>{checkpoint();Object.assign(scenes[index],{castX:0,castY:0,castScale:100});select(index);};
by("dropArt").onclick=()=>{checkpoint();delete scenes[index].overlay;paint(frame);};
by("dragMode").onchange=()=>{cv.style.touchAction=by("dragMode").value?"none":"pan-y";cv.style.cursor=by("dragMode").value?"move":"default";};
let drag=null;
cv.onpointerdown=e=>{
  const layer=by("dragMode").value;
  if(!layer||busy)return;
  halt();checkpoint();cv.setPointerCapture(e.pointerId);
  const key=layer==="cast"?"cast":"art", s=scenes[index];
  drag={key,x:e.clientX,y:e.clientY,ox:s[key+"X"]||0,oy:s[key+"Y"]||0};
};
cv.onpointermove=e=>{
  if(!drag)return;
  const ratio=720/cv.getBoundingClientRect().height;
  for(const [k,pos,base,limit] of [["X",e.clientX-drag.x,drag.ox,600],["Y",e.clientY-drag.y,drag.oy,330]])
    scenes[index][drag.key+k]=Math.round(Math.max(-limit,Math.min(limit,base+pos*ratio)));
  paint(frame);
};
cv.onpointerup=cv.onpointercancel=cv.onlostpointercapture=()=>{drag=null;};
async function setArtwork(data,bg){
  const image=await loadOverlay(data);
  const s=scenes[index];checkpoint();
  if(bg){
    const canvas=document.createElement("canvas");canvas.width=image.width;canvas.height=image.height;
    canvas.getContext("2d").drawImage(image,0,0);
    s.place="world";s.setting=s.setting||("location "+(index+1));
    worldArt.set(s.setting,await decodeWorld(canvas.toDataURL("image/jpeg",.93)));
  }else s.overlay=data;
  select(index);
}
by("objectFile").onchange=e=>{
  const file=e.target.files[0];e.target.value="";
  if(!file)return;
  work(async()=>{
    const data=await new Promise((resolve,reject)=>{
      const r=new FileReader();r.onload=()=>resolve(r.result);r.onerror=()=>reject(r.error);r.readAsDataURL(file);
    });
    await setArtwork(data,false);
  });
};
for(const id of ["genBg","genProp"])by(id).onclick=()=>work(async()=>{
  message("Generating artwork with your local image model…");
  const r=await api("art",{prompt:by("artPrompt").value,layer:id==="genBg"?"set":"object"});
  await setArtwork(r.image,id==="genBg");message("Artwork ready.");
});
by("repair").onclick=()=>{
  checkpoint();
  let count=0;
  for(const s of scenes){
    if((s.speaker==="other"||["pass","return","throw ball","throw back","give phone","return phone","handshake","high five","hug"].includes(s.action))&&s.other==="none"){
      s.other=s.person==="Orange hat"?"Yellow hoodie":"Orange hat";count++;
    }
    if(s.view==="back"&&s.speaker==="lead"){s.view="front";count++;}
    if(s.camera.includes("close")&&s.zoom>145){s.zoom=100;count++;}
    if(s.call==="none"&&s.handsetMotion!=="hold"){s.handsetMotion="hold";count++;}
  }
  reset(index);reviewShots();message(count+" fixes applied. Undo to revert.");
};
by("oneShot").onclick=()=>work(async()=>{
  const original=scenes,i=index,long=by("long").checked;
  try{scenes=[original[i]];by("long").checked=false;reset();await render();}
  finally{scenes=original;by("long").checked=long;reset(i);}
});
by("srt").onclick=()=>work(async()=>{
  await prepare();
  const code=f=>new Date(Math.round(f*1000/30)).toISOString().slice(11,23).replace(".",",");
  let f=0;
  const text=scenes.map((s,i)=>{
    const start=f;f+=times[i].frames;
    return [i+1,code(start)+" --> "+code(f),s.text,""].join("\n");
  }).join("\n");
  save(new Blob([text],{type:"text/plain"}),"episode.srt");
});

// One recoverable animation draft per browser origin. Store images once per set.
const draftDB=new Promise((ok,no)=>{
  const request=indexedDB.open("cartoon-project",1);
  request.onupgradeneeded=()=>request.result.createObjectStore("drafts");
  request.onsuccess=()=>ok(request.result);
  request.onerror=()=>no(request.error);
});
let pending;
function scheduleDraft(){
  clearTimeout(pending);
  pending=setTimeout(async()=>{
    if(busy||drag)return scheduleDraft();
    try{
      const db=await draftDB;
      const op=db.transaction("drafts","readwrite").objectStore("drafts").put(projectData(),"latest");
      op.onsuccess=()=>by("recovery").textContent="Draft saved locally";
      op.onerror=()=>by("recovery").textContent="Save project to keep changes";
    }catch{by("recovery").textContent="Local storage unavailable";}
  },750);
}
for(const name of ["change","input","drop","pointerup","studio-edit"])document.addEventListener(name,e=>{
  if(name==="pointerup"&&e.target!==cv)return;
  if(e.target.closest?.("#cutter")||["cutFile","seek"].includes(e.target.id))return;
  scheduleDraft();
});
for(const key of ["plan","make","undo","redo","remove","add","leftShot","rightShot","splitShot","shuffle","clearArt"])
  by(key).addEventListener("click",scheduleDraft);
by("recover").onclick=()=>work(async()=>{
  clearTimeout(pending);
  const db=await draftDB;
  const saved=await new Promise((resolve,reject)=>{
    const req=db.transaction("drafts").objectStore("drafts").get("latest");
    req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error);
  });
  if(!saved)throw Error("No local draft yet.");
  await openProject(saved);message("Draft recovered.");
});
