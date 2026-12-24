// V15: raster scene compositor. Pure Canvas, no external model required.
// Asset IDs are project-local; stills and motion strips are stored once.
const imageAssets15 = new Map();
const imageModes15 = ["still","duel","follow","push","pull","pan left","pan right","handheld","impact"];
const layerMoves15 = ["keyframes","float","run","jump","strike","recoil","sway"];
const imageEffects15 = ["none","sparks","embers","rain","dust"];
const limit15 = (value, min, max, fallback) =>
  Number.isFinite(+value) ? Math.max(min, Math.min(max,+value)) : fallback;
const pick15 = (value, options, fallback) => options.includes(value) ? value : fallback;
const id15 = () => crypto.randomUUID();

function cleanLayer15(layer={}) {
  return {
    assets: Array.isArray(layer.assets) ? layer.assets.filter(x=>typeof x==="string").slice(0,24) : [],
    x:limit15(layer.x,-100,200,50), y:limit15(layer.y,-100,200,65),
    endX:limit15(layer.endX,-100,200,50),endY:limit15(layer.endY,-100,200,65),
    size:limit15(layer.size,1,200,50),endSize:limit15(layer.endSize,1,200,50),
    angle:limit15(layer.angle,-360,360,0),endAngle:limit15(layer.endAngle,-360,360,0),
    opacity:limit15(layer.opacity,0,100,100),
    anchorX:limit15(layer.anchorX,0,100,50),anchorY:limit15(layer.anchorY,0,100,50),
    move:pick15(layer.move,layerMoves15,"keyframes"), flip:!!layer.flip,
    sequence:pick15(layer.sequence,["once","loop","ping pong"],"once"),
    poseFps:limit15(layer.poseFps,1,24,6),
    depth:limit15(layer.depth,0,2,1),
  };
}
function cleanImageScene15(scene) {
  if(!scene || typeof scene!=="object")return undefined;
  return {
    background:typeof scene.background==="string"?scene.background:"",
    camera:pick15(scene.camera,imageModes15,"push"),
    fit:pick15(scene.fit,["cover","contain"],"cover"),
    duration:limit15(scene.duration,1,120,5),
    effect:pick15(scene.effect,imageEffects15,"none"),
    effectX:limit15(scene.effectX,0,100,50),effectY:limit15(scene.effectY,0,100,50),
    layers:Array.isArray(scene.layers)?scene.layers.slice(0,12).map(cleanLayer15):[],
    rigs:Array.isArray(scene.rigs)?scene.rigs.slice(0,4).map(cleanRig16):[],requiresRig16:!!scene.requiresRig16,
    action16:String(scene.action16||"idle").slice(0,300),partner16:String(scene.partner16||"idle").slice(0,300),speaker16:pick15(scene.speaker16,["none","lead","partner"],"none"),
  };
}
function imageSource15(source) {
  if(typeof source!=="string"||!/^data:image\/(jpeg|png|webp);base64,/.test(source)||source.length>8000000)
    throw Error("Invalid image asset. Use PNG, JPEG or WebP under 6 MB.");
  return source;
}
async function decodeImage15(source){
  const image=new Image();image.src=imageSource15(source);await image.decode();
  if(image.width>2560||image.height>2560)throw Error("Image asset dimensions exceed 2560 pixels.");
  return image;
}
async function decodeAsset15(asset){
  if(!asset||typeof asset.id!=="string"||asset.id.length>100||typeof asset.name!=="string")throw Error("Invalid image asset");
  const sources=Array.isArray(asset.frames)?asset.frames:[asset.src];
  if(!sources.length||sources.length>240)throw Error("Motion clip must contain 1–240 frames.");
  const frames=[];
  let pixels=0;
  for(const source of sources){
    const frame=await decodeImage15(source);
    pixels+=frame.width*frame.height;
    if(pixels>510000000)throw Error("Motion clip exceeds memory budget.");
    frames.push(frame);
  }
  return {id:asset.id,name:asset.name.slice(0,120),frames: sources,images:frames,
    fps:limit15(asset.fps,1,30,12),kind:sources.length>1?"motion":"still"};
}
function assetPayload15(asset){
  return {id:asset.id,name:asset.name,frames:asset.frames,fps:asset.fps};
}
function checkAssetBudget15(assets){
  const pixels=[...assets.values()].reduce((sum,a)=>sum+a.images.reduce((n,i)=>n+i.width*i.height,0),0);
  if(assets.size>150||pixels>510000000)throw Error("Image library memory limit reached. Use smaller images or shorter clips; start a new project to free unused assets.");
}
async function loadImageLibrary15(entries){
  const next=new Map();
  if(!Array.isArray(entries)||entries.length>150)throw Error("Invalid image library.");
  for(const data of entries){
    if(next.has(data.id))throw Error("Duplicate image asset ID.");
    next.set(data.id,await decodeAsset15(data));
    checkAssetBudget15(next);
  }
  return next;
}
function installLibrary15(next){
  imageAssets15.clear();for(const pair of next)imageAssets15.set(...pair);
}
async function fileAsset15(file,layer=false){
  if(!["image/png","image/jpeg","image/webp"].includes(file.type)||file.size>12000000)
    throw Error("Choose PNG, JPEG or WebP up to 12 MB.");
  const bitmap=await createImageBitmap(file);
  try{
    const canvas=document.createElement("canvas"), max=layer?1024:1920;
    const scale=Math.min(1,max/Math.max(bitmap.width,bitmap.height));
    canvas.width=Math.max(1,Math.round(bitmap.width*scale));canvas.height=Math.max(1,Math.round(bitmap.height*scale));
    canvas.getContext("2d").drawImage(bitmap,0,0,canvas.width,canvas.height);
    const src=canvas.toDataURL(layer||file.type!=="image/jpeg"?"image/webp":"image/jpeg",.94);
    return await decodeAsset15({id:id15(),name:file.name,src});
  } finally {bitmap.close();}
}
function storeAssets15(assets){
  const next=new Map(imageAssets15);
  for(const a of assets)next.set(a.id,a);
  checkAssetBudget15(next);installLibrary15(next);
}
function imageState15(){return scenes[index].imageScene||cleanImageScene15({});}
function imageProblems15(s){
  const data=s.imageScene;
  if(!data)return [];
  const messages=[];
  if(!imageAssets15.has(data.background))messages.push("Select a full scene image or background.");
  if(data.requiresRig16 && !data.rigs?.some(r=>r.role==="lead"))messages.push("Build or reuse a lead character rig before export.");
  if(data.requiresRig16 && data.speaker16==="partner" && !data.rigs?.some(r=>r.role==="partner"))messages.push("Add a partner character rig for partner dialogue.");
  for(const r of data.rigs||[])if(!imageAssets15.has(r.asset))messages.push("Character "+r.name+" is missing.");
  for(const r of data.rigs||[])if(r.profile&&!imageAssets15.has(r.profile))messages.push("Missing action profile for "+r.name);
  for(const [i,layer] of data.layers.entries())
    if(!layer.assets.length||layer.assets.some(id=>!imageAssets15.has(id)))messages.push("Layer "+(i+1)+" has missing artwork.");
  return messages;
}
function frameAsset15(id,t){
  const a=imageAssets15.get(id);
  return a?.images[Math.min(a.images.length-1,Math.floor(Math.max(0,t)*a.fps))];
}
function imageCamera15(data,u,t,hit=null){
  const n=u*u*(3-2*u);let z=1,dx=0,dy=0;
  if(data.camera==="push")z=1+.14*n;
  if(data.camera==="pull")z=1.14-.14*n;
  if(data.camera==="pan left"||data.camera==="pan right"){
    z=1.15;dx=(data.camera==="pan left"?1:-1)*.06*(2*n-1);
  }
  if(data.camera==="handheld"){z=1.055;dx=.008*Math.sin(t*5);dy=.008*Math.cos(t*4);}
  if(data.camera==="follow"&&data.rigs?.length){
    const lead=data.rigs.find(r=>r.role==="lead")||data.rigs[0];
    z=1.16;dx=Math.max(-.08,Math.min(.08,(lead.x-state17(lead,data,u).x)*z/100));
  }
  if(data.camera==="impact"){
    const shake=hit===false?0:hit?Math.exp(-((u-hit.u)*data.duration*11)):Math.exp(-(((u-.5)*10)**2));
    z=1.04+.12*shake;dx=.012*shake*Math.sin(t*62);dy=.012*shake*Math.cos(t*73);
  }
  return {z,dx,dy};
}
function layerPose15(layer,u,t){
  const n=u*u*(3-2*u);
  let x=layer.x+(layer.endX-layer.x)*n,y=layer.y+(layer.endY-layer.y)*n;
  let angle=layer.angle+(layer.endAngle-layer.angle)*n;
  const size=layer.size+(layer.endSize-layer.size)*n;
  if(layer.move==="float"){y-=2*Math.sin(t*3);angle+=2*Math.sin(t*2);}
  if(layer.move==="sway"){angle+=6*Math.sin(t*2.5);}
  if(layer.move==="run"){y-=2.5*Math.abs(Math.sin(t*12));angle+=4*Math.sin(t*12);}
  if(layer.move==="jump")y-=24*Math.sin(Math.PI*u);
  if(layer.move==="strike"){x+=12*Math.sin(Math.PI*u)**6*(layer.flip?-1:1);angle+=8*Math.sin(Math.PI*u)**6;}
  if(layer.move==="recoil"){x-=10*Math.sin(Math.PI*u)**5*(layer.flip?-1:1);angle-=10*Math.sin(Math.PI*u)**5;}
  return {x,y,angle,size};
}
function layerFrame15(layer,u,t){
  const count=layer.assets.length;if(!count)return undefined;
  let i;
  if(layer.sequence==="once")i=Math.min(count-1,Math.floor(u*count));
  else{
    const step=Math.floor(t*layer.poseFps);
    if(layer.sequence==="ping pong"&&count>1){const cycle=2*count-2,p=step%cycle;i=p<count?p:cycle-p;}
    else i=step%count;
  }
  return frameAsset15(layer.assets[i],t);
}
function paintImageFX15(ctx,data,w,h,u,t){
  if(data.effect==="none")return;
  ctx.save();ctx.lineCap="round";
  for(let i=0;i<(data.effect==="rain"?76:40);i++){
    const r=x=>((Math.sin(x*127.1+311.7)*43758.5453)%1+1)%1;
    let x,y,alpha,length,angle,color;
    if(data.effect==="sparks"){
      const p=(u-.48)*3;if(p<0||p>1)continue;
      angle=r(i+1)*Math.PI*2;const dist=p*(60+r(i+7)*460);
      x=w*data.effectX/100+Math.cos(angle)*dist;y=h*data.effectY/100+Math.sin(angle)*dist;
      alpha=(1-p)*.92;length=8+r(i+4)*22;color="#ffd16a";
      if(i%5===0){
        ctx.save();ctx.translate(x,y+p*p*110);ctx.rotate(angle+p*5);
        ctx.globalAlpha=alpha;ctx.fillStyle="#b97aff";ctx.beginPath();
        ctx.moveTo(-6,0);ctx.lineTo(2,-4);ctx.lineTo(8,2);ctx.lineTo(0,4);ctx.fill();ctx.restore();continue;
      }
    }else if(data.effect==="rain"){
      x=(r(i)*w+t*60)%w;y=(r(i+90)*h+t*(310+r(i+2)*270))%h;
      alpha=.17+r(i+6)*.22;length=16+r(i+5)*26;angle=Math.PI*.44;color="#b8ddff";
    }else{
      x=(r(i)*w+20*Math.sin(t+i))%w;y=((r(i+32)*h-t*(data.effect==="embers"?45:17))%h+h)%h;
      alpha=(.18+r(i+3)*.6)*(0.65+.35*Math.sin(t*3+i));length=2+r(i+5)*4;angle=0;
      color=data.effect==="embers"?"#ff9b50":"#c6a58c";
    }
    ctx.globalAlpha=alpha;ctx.strokeStyle=color;ctx.lineWidth=data.effect==="rain"?1.4:2.2;
    ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x+Math.cos(angle)*length,y+Math.sin(angle)*length);ctx.stroke();
  }
  ctx.restore();
}
function drawImageScene15(s,k,info){
  const data=s.imageScene, tall=cv.height>cv.width,w=tall?405:1280,h=720;
  const t=k/30,u=Math.max(0,Math.min(1,k/Math.max(1,info.frames-1)));
  const hits=contacts17(data,w,h);
  const hit=hits?hits.filter(q=>q.u<=u).at(-1)||false:null;
  const camera=imageCamera15(data,u,t,hit);
  if(data.camera==="duel"&&hits?.length){
    const focus=hits.reduce((a,b)=>Math.abs(a.u-u)<Math.abs(b.u-u)?a:b);
    const age=(u-focus.u)*data.duration;
    const push=smooth17((age+.52)/.52)*(1-smooth17(age/.7));
    const kick=age>=0?Math.exp(-age*13):0;
    camera.z=1+.28*push;
    const bound=(n)=>Math.max(-.13,Math.min(.13,n));
    camera.dx=push*bound(.5-focus.x/w)+kick*.009*Math.sin(t*87);
    camera.dy=push*bound(.5-focus.y/h)+kick*.007*Math.sin(t*62);
  }
  const z=camera.z*(s.zoom||100)/100 + ((s.zoomEnd>=100?s.zoomEnd:s.zoom||100)-(s.zoom||100))*u/100;
  const dx=camera.dx*w+(s.offset||0)*(tall?.35:1),dy=camera.dy*h;
  c.save();c.setTransform(cv.width/w,0,0,cv.height/h,0,0);
  c.fillStyle="#10111a";c.fillRect(0,0,w,h);
  const bg=frameAsset15(data.background,t);
  // Cover uses enough overscan that camera moves cannot expose empty edges.
  if(bg){
    const scale=(data.fit==="contain"?Math.min(w/bg.width,h/bg.height):Math.max(w/bg.width,h/bg.height))*z;
    const bw=bg.width*scale,bh=bg.height*scale;
    const bx=data.fit==="cover"?Math.max(-(bw-w)/2,Math.min((bw-w)/2,dx)):dx;
    const byy=data.fit==="cover"?Math.max(-(bh-h)/2,Math.min((bh-h)/2,dy)):dy;
    c.drawImage(bg,(w-bw)/2+bx,(h-bh)/2+byy,bw,bh);
  }
  for(const layer of data.layers){
    const image=layerFrame15(layer,u,t);if(!image)continue;
    const p=layerPose15(layer,u,t),height=h*p.size/100,width=height*image.width/image.height;
    c.save();const depth=layer.depth;
    c.translate(w/2+(w*(p.x/100-.5))*z+dx*depth,h/2+(h*(p.y/100-.5))*z+dy*depth);
    c.rotate(p.angle*Math.PI/180);c.scale((layer.flip?-1:1)*z,z);
    c.globalAlpha=layer.opacity/100;c.drawImage(image,-width*layer.anchorX/100,-height*layer.anchorY/100,width,height);c.restore();
  }
  for(const rig of data.rigs||[])drawRig16(c,rig,s,w,h,z,dx,dy,t,u,info.mouth?.[k],hit);
  if(data.effect==="sparks"&&hits){
    if(hit){
      const age=(u-hit.u)*data.duration;
      const x=w/2+(hit.x-w/2)*z+dx,y=h/2+(hit.y-h/2)*z+dy;
      if(age>=0&&age<.22){
        c.save();c.strokeStyle=hit.blocked?"#bdeaff":"#ffda7a";c.globalAlpha=.8*(1-age/.22);
        c.lineWidth=4;c.beginPath();c.ellipse(x,y,6+age*160,9+age*345,-.24,0,Math.PI*2);c.stroke();c.restore();
      }
      if(age<.18){
        const glow=c.createRadialGradient(x,y,0,x,y,80);
        glow.addColorStop(0,"#fffaca");glow.addColorStop(1,"#ff902000");
        c.save();c.globalAlpha=1-age/.18;c.fillStyle=glow;c.fillRect(x-80,y-80,160,160);c.restore();
      }
      paintImageFX15(c,{...data,effectX:x*100/w,effectY:y*100/h},w,h,.48+age/1.2,t);
    }
  }else paintImageFX15(c,data,w,h,u,t);
  if(s.brief?.end||s.brief?.cta){
    const remaining=info.frames-k;
    if(remaining<=Math.min(66,Math.floor(info.frames*.4))){
      c.fillStyle="#070e23c9";c.fillRect(0,h*.29,w,h*.42);
      const lines=[s.brief.end,s.brief.cta].filter(Boolean);
      lines.forEach((line,i)=>{
        c.font="bold "+(i?24:44)+"px system-ui";c.fillStyle=i?"#ffd18b":"#fff";c.textAlign="center";
        c.fillText(line,w/2,h*.47+i*52,w*.9);
      });
    }
  }
  if(s.captionStyle!=="off"&&by("captions").checked&&t<(info.spoken||info.frames/30)+.28&&s.text.trim()){
    const words=s.text.split(/\s+/),count=Math.ceil(words.length/(tall?4:8));
    const group=Math.min(count-1,Math.floor(Math.max(0,t-.12)/(info.spoken||info.frames/30)*count));
    const title=words.slice(Math.round(group*words.length/count),Math.round((group+1)*words.length/count)).join(" ");
    c.font="bold "+(tall?28:42)+"px system-ui";
    const size=(tall?28:42)*Math.min(1,w*.88/Math.max(1,c.measureText(title).width));
    c.font="bold "+size+"px system-ui";const width=Math.min(w-10,c.measureText(title).width+36);
    c.fillStyle="#070e23de";c.beginPath();c.roundRect((w-width)/2,(tall?545:650)-size,width,size+24,12);c.fill();
    c.fillStyle=s.captionStyle==="gold"?"#ffd18b":s.captionStyle==="mint"?"#85efc9":"#fff";
    c.textAlign="center";c.fillText(title,w/2,tall?551:656);
  }
  if(s.transition!=="cut"&&k<8){c.globalAlpha=1-k/8;c.fillStyle=s.transition==="flash"?"#fff":"#080a15";c.fillRect(0,0,w,h);}
  c.restore();
}

function imageLibraryOptions15(select,selected,emptyLabel="Choose artwork"){
  select.replaceChildren(new Option(emptyLabel,""));
  for(const a of imageAssets15.values())select.add(new Option(a.name+(a.kind==="motion"?" · clip":""),a.id));
  select.value=selected||"";
}
function updateImage15(change,resetTiming=false){
  halt();checkpoint();
  const s=scenes[index], data=structuredClone(imageState15());
  change(data);s.imageScene=cleanImageScene15(data);
  if(resetTiming)reset(index);
  else{refreshImage15();rail();paint(frame);}
}
function refreshImage15(){
  const panel=by("imagePanel15");if(!panel)return;
  const data=scenes[index]?.imageScene, active=!!data;
  by("imageEnabled15").checked=active;
  by("imageControls15").hidden=!active;
  by("sceneNotes").hidden=active||!scenes[index]?.brief;
  if(!active)return;
  imageLibraryOptions15(by("imageBg15"),data.background);
  by("imageCamera15").value=data.camera;
  by("imageFit15").value=data.fit;
  by("imageDuration15").value=data.duration;
  by("imageFX15").value=data.effect;
  by("imageFXx15").value=data.effectX;by("imageFXy15").value=data.effectY;
  by("imageAssetCount15").textContent=imageAssets15.size+" reusable assets";
  by("rigAction16").value=data.action16||"idle";by("rigPartner16").value=data.partner16||"idle";by("rigSpeaker16").value=data.speaker16||"none";refreshRigs16(data);
  const list=by("imageLayers15");
  list.replaceChildren();
  data.layers.forEach((layer,i)=>{
    const box=document.createElement("div");box.className="image-layer15";
    const title=document.createElement("strong");title.textContent="Layer "+(i+1);box.append(title);
    const controls=document.createElement("div");controls.className="row";box.append(controls);
    const button=(label,fn,parent=controls)=>{
      const b=document.createElement("button");b.textContent=label;b.onclick=fn;parent.append(b);return b;
    };
    const edit=fn=>updateImage15(d=>fn(d.layers[i],d.layers));
    button("↑",()=>updateImage15(d=>{if(i>0)[d.layers[i-1],d.layers[i]]=[d.layers[i],d.layers[i-1]];})).disabled=i===0;
    button("↓",()=>updateImage15(d=>{if(i+1<d.layers.length)[d.layers[i+1],d.layers[i]]=[d.layers[i],d.layers[i+1]];})).disabled=i===data.layers.length-1;
    button("Remove",()=>updateImage15(d=>d.layers.splice(i,1)));
    const sel=document.createElement("select");imageLibraryOptions15(sel,layer.assets[0],"Choose first pose");
    sel.onchange=()=>edit(l=>l.assets=sel.value?[sel.value]:[]);
    box.append(sel);
    const poses=document.createElement("div");poses.className="image-poses15";box.append(poses);
    for(const id of layer.assets){
      const entry=imageAssets15.get(id),img=document.createElement("img");
      if(entry){img.src=entry.frames[0];img.alt=entry.name;img.title=entry.name;poses.append(img);}
    }
    const add=document.createElement("select");imageLibraryOptions15(add,"","Append library pose");
    add.onchange=()=>{if(add.value)edit(l=>{if(l.assets.length<24)l.assets.push(add.value);});};
    box.append(add);
    button("Remove last pose",()=>edit(l=>l.assets.pop()),box).disabled=!layer.assets.length;
    const fileLabel=document.createElement("label");fileLabel.textContent="Upload pose images (in filename order)";
    const file=document.createElement("input");file.type="file";file.accept="image/png,image/jpeg,image/webp";file.multiple=true;
    file.onchange=()=>work(async()=>{
      const selected=[...file.files].sort(naturalFile15);if(!selected.length)return;
      if(selected.length>24)throw Error("Up to 24 poses per layer.");
      const assets=[];for(const f of selected)assets.push(await fileAsset15(f,true));
      checkpoint();storeAssets15(assets);
      const d=structuredClone(imageState15());d.layers[i].assets=assets.map(a=>a.id);
      scenes[index].imageScene=d;refreshImage15();paint(frame);scheduleDraft();
    });
    fileLabel.append(file);box.append(fileLabel);
    const grid=document.createElement("div");grid.className="grid";box.append(grid);
    const field=(key,label,type,min,max,values)=>{
      const l=document.createElement("label");l.textContent=label;const el=document.createElement(type==="select"?"select":"input");
      el.setAttribute("aria-label",label);
      if(type==="select")for(const value of values)el.add(new Option(value,value));
      else {el.type=type;if(min!=null)el.min=min;if(max!=null)el.max=max;el.step=key==="depth"?".1":"1";}
      if(type==="checkbox")el.checked=layer[key];else el.value=layer[key];
      el.onchange=()=>edit(x=>x[key]=type==="checkbox"?el.checked:type==="select"?el.value:+el.value);
      l.append(el);grid.append(l);
    };
    field("move","Motion","select",null,null,layerMoves15);
    field("sequence","Pose playback","select",null,null,["once","loop","ping pong"]);
    field("poseFps","Pose FPS (loop)","number",1,24);
    field("opacity","Opacity %","number",0,100);
    field("x","Start X %","number",-100,200);field("endX","End X %","number",-100,200);
    field("y","Start Y %","number",-100,200);field("endY","End Y %","number",-100,200);
    field("size","Start height %","number",1,200);field("endSize","End height %","number",1,200);
    field("angle","Start angle °","number",-360,360);field("endAngle","End angle °","number",-360,360);
    field("anchorX","Pivot X %","number",0,100);field("anchorY","Pivot Y %","number",0,100);
    field("depth","Parallax depth","number",0,2);field("flip","Mirror","checkbox");
    list.append(box);
  });
}
function naturalFile15(a,b){return a.name.localeCompare(b.name,undefined,{numeric:true,sensitivity:"base"});}
async function buildImageStoryboard15(){
  const files=[...by("imageBatch15").files].sort(naturalFile15);
  if(!files.length||files.length>40)throw Error("Choose 1–40 scene images.");
  const lines=by("idea").value.trim().split(/\r?\n/).map(x=>x.trim().replace(/^Narrator:\s*/i,"")).filter(Boolean);
  if(lines.length!==files.length||lines.some(x=>x.length>400))throw Error("Enter one narration line (1–400 characters) per image, in filename order.");
  const assets=[];
  for(const file of files)assets.push(await fileAsset15(file));
  storeAssets15(assets);
  scenes=assets.map((a,i)=>enrich({text:lines[i],person:by("leadCast").value,speaker:"narrator",other:"none",
    action:"stand",effect:"none",transition:"cut",imageScene:{background:a.id,duration:+by("imageBatchDuration15").value,camera:"push",layers:[]}},i));
  for(const s of scenes)s.castVoice=by("narration").value;
  by("directorMode").value="builtin";
  reset();showScript(false);by("imagePanel15").open=true;reviewShots();
  message(scenes.length+" image scenes ready. Edit camera and layers, then Export MP4.");
}
function setupImage15(){
  by("imageEnabled15").onchange=e=>{
    if(e.target.checked)updateImage15(()=>{},true);
    else{checkpoint();delete scenes[index].imageScene;reset(index);}
  };
  by("imageUpload15").onchange=e=>{
    const files=[...e.target.files].sort(naturalFile15);e.target.value="";
    if(!files.length)return;
    work(async()=>{
      if(files.length>40)throw Error("Choose up to 40 assets at a time.");
      const assets=[];for(const file of files)assets.push(await fileAsset15(file));
      checkpoint();storeAssets15(assets);
      const data=imageState15();
      scenes[index].imageScene={...data,background:data.background||assets[0].id};
      refreshImage15();rail();paint(frame);scheduleDraft();
    });
  };
  by("imageBg15").onchange=e=>updateImage15(d=>d.background=e.target.value);
  for(const [id,key,numeric] of [["imageCamera15","camera"],["imageFit15","fit"],["imageDuration15","duration",true],["imageFX15","effect"],["imageFXx15","effectX",true],["imageFXy15","effectY",true]])
    by(id).onchange=e=>updateImage15(d=>d[key]=numeric?+e.target.value:e.target.value,key==="duration");
  by("imageAddLayer15").onclick=()=>{
    if(imageState15().layers.length>=12)return message("Maximum 12 layers per scene.");
    updateImage15(d=>d.layers.push(cleanLayer15({})));
  };
  by("imageCopy15").onclick=()=>{
    if(!scenes[index+1])return message("Add or select a next scene first.");
    if(scenes[index+1].imageScene&&!confirm("Replace image layers in the next scene?"))return;
    checkpoint();scenes[index+1].imageScene=structuredClone(imageState15());reset(index+1);
  };
  by("imagePrune15").onclick=()=>{
    checkpoint();const used=new Set(scenes.flatMap(s=>s.imageScene?[s.imageScene.background,...s.imageScene.layers.flatMap(l=>l.assets),...(s.imageScene.rigs||[]).flatMap(r=>[r.asset,r.profile])]:[]));
    for(const id of imageAssets15.keys())if(!used.has(id))imageAssets15.delete(id);
    refreshImage15();message("Removed unused artwork from the library.");
  };
  by("imageClip15").onchange=e=>{
    const file=e.target.files[0];e.target.value="";
    if(!file)return;
    work(async()=>{
      if(file.size>32000000)throw Error("Choose a video clip up to 32 MB.");
      message("Extracting motion frames locally…");
      const result=await api(by("hd17").checked?"image-clip-hd":"image-clip",file);
      await addMotion15(result,file.name);
    });
  };
  by("prompt18").onclick=()=>{
    const d=imageState15();
    by("imagePrompt15").value=[
      "Preserve the reference illustration, costumes, facial features and background. Smooth 2D cartoon motion.",
      ...d.rigs.map(r=>r.name+": "+(r.action==="script"?(r.role==="partner"?d.partner16:d.action16):r.action)),
      ...d.rigs.flatMap(r=>beats17(r,d).filter(b=>["kick","flying kick","punch"].includes(b.action)).map(b=>
        "At "+((b.start+b.length/2)*Math.min(5,d.duration)).toFixed(2)+" seconds "+r.name+" makes contact. Shift weight first, strike quickly, react only on contact, then recover balance.")),
      "Keep planted feet fixed. Use short ballistic jumps, bent knees on landing and relaxed breathing.",
      "Camera: "+d.camera+". Maintain consistent lighting and anatomy. No captions."
    ].join(" ");
  };
  by("imageAI15").onclick=()=>work(async()=>{
    const a=imageAssets15.get(imageState15().background),file=by("imageWorkflow15").files[0];
    const builtin=by("builtin19").checked;
    if(!a||(!builtin&&!file))throw Error("Choose a source scene image and a ComfyUI API workflow JSON.");
    if(!builtin&&file.size>500000)throw Error("Workflow JSON is too large.");
    const workflow=builtin?null:JSON.parse(await file.text());
    const prompt=by("imagePrompt15").value.trim();if(!prompt)throw Error("Describe the desired movement.");
    message("Submitting image-to-video workflow to ComfyUI on localhost:8188…");
    const source=scenes[index],compose=builtin||by("compose18").checked;
    let image=a.frames[0];
    if(compose){
      const d=source.imageScene;
      if(!d)throw Error("Select an image shot.");
      c.save();
      try{
        drawImageScene15({...source,brief:null,captionStyle:"off",transition:"cut",zoom:100,zoomEnd:100,offset:0,
          imageScene:{...d,camera:"still",effect:"none"}},0,times[index]);
        image=cv.toDataURL("image/jpeg",.95);
      }finally{c.restore();paint(frame);}
    }
    const response=await api("image-motion",{image,workflow,prompt,builtin,duration:source.imageScene.duration,portrait:cv.height>cv.width,wan:by("wan18").checked,hd:by("hd17").checked});
    for(let i=0;i<300;i++){
      await new Promise(resolve=>setTimeout(resolve,2000));
      const job=await api("image-motion-status",{id:response.id});
      if(job.state==="failed")throw Error(job.error);
      if(job.state==="done"){await addMotion15(job,"AI motion · "+a.name,compose,source);return;}
      message("ComfyUI: "+job.state+" · waiting for motion clip ("+Math.round(i*2)+"s)");
    }
    throw Error("Timed out waiting for ComfyUI. Check its queue.");
  });
  refreshImage15();
}
async function addMotion15(data,name,compose=false,source=scenes[index]){
  const asset=await decodeAsset15({id:id15(),name,frames:data.frames,fps:data.fps});
  if(scenes[index]!==source)throw Error("Shot changed during generation. Select the original shot and retry.");
  checkpoint();storeAssets15([asset]);
  const d=structuredClone(imageState15());
  d.background=asset.id;d.duration=limit15(data.duration,1,8,5);d.camera="still";
  if(compose){
    Object.assign(d,{rigs:[],layers:[],requiresRig16:false,speaker16:"none",effect:"none"});
    scenes.splice(index+1,0,{...source,imageScene:d,zoom:100,zoomEnd:100,offset:0,transition:"cut"});
    reset(index+1);scheduleDraft();
    message("AI alternative added after the original. Keep one version before export.");return;
  }
  scenes[index].imageScene=d;reset(index);scheduleDraft();
  message("Motion clip imported · narration and effects remain editable.");
}
