function showScript(open){
  by("storyBox").hidden=!open;
  by("toggleStory").textContent=open?"Hide script":"Show script";
  by("toggleStory").setAttribute("aria-expanded",String(open));
}
by("toggleStory").onclick=()=>showScript(by("storyBox").hidden);
// Animation edits operate on the project. MP4 cuts have a separate source and history.
(() => {
  const past=[], future=[];
  const snapshot=()=>({scenes:structuredClone(scenes),index,art:new Map(worldArt),images:new Map(imageAssets15)});
  function remember(){
    past.push(snapshot());
    if(past.length>40)past.shift();
    future.length=0;
    buttons();
  }
  document.addEventListener("studio-edit",remember);
  function buttons(){
    by("undo").disabled=!past.length;
    by("redo").disabled=!future.length;
  }
  function restore(from,to){
    if(!from.length)return;
    to.push(snapshot());
    const state=from.pop();
    scenes=state.scenes;
    installLibrary15(state.images);
    worldArt.clear();
    for(const pair of state.art)worldArt.set(...pair);
    reset(state.index);
    buttons();
  }
  by("undo").onclick=()=>restore(past,future);
  by("redo").onclick=()=>restore(future,past);
  buttons();
  for(const key of ["hold","music","volume","zoom","zoomEnd","offset","fxGain"]){
    const field=by(key);
    field.onchange=()=>{
      remember();
      const v=Math.max(+field.min,Math.min(+field.max,+field.value));
      scenes[index][key]=key==="zoomEnd" && v>0 ? Math.max(100,v) : v;
      reset(index);
    };
  }
  for(const key of ["add","remove","shuffle","clearArt","plan","make"])
    by(key).addEventListener("click",remember,true);
  for(const key of ["fields","backdrop"])
    by(key).addEventListener("change",remember,true);
  for(const key of ["words","card","setting"])
    by(key).addEventListener("focus",remember);
  by("file").addEventListener("change",()=>{past.length=future.length=0;buttons();},true);
  function shift(delta){
    const next=index+delta;
    if(!scenes[next])return;
    remember();
    [scenes[index],scenes[next]]=[scenes[next],scenes[index]];
    reset(next);
  }
  by("leftShot").onclick=()=>shift(-1);
  by("rightShot").onclick=()=>shift(1);
  by("splitShot").onclick=()=>{
    const s=scenes[index], pos=by("words").selectionStart;
    const a=s.text.slice(0,pos).trim(), b=s.text.slice(pos).trim();
    if(!a||!b||scenes.length>=400)return message("Place the cursor between words in a line. Maximum 400 shots.");
    remember();
    scenes.splice(index,1,{...s,text:a,hold:0},{...s,text:b,transition:"cut"});
    reset(index+1);
  };
  by("keep").onclick=()=>by("save").click();
  by("revise").onclick=()=>{
    const time=by("movie").currentTime;
    if(!exportedTimeline)return;
    const shot=exportedTimeline.find(row=>row.end>time)||exportedTimeline.at(-1);
    const i=scenes.indexOf(shot.scene);
    if(i<0)return message("This shot was replaced. Select a shot in the current timeline.");
    select(i);
    by("words").scrollIntoView({block:"center"});
    message("Editing shot "+(i+1)+". Use Export MP4 to keep your edits.");
  };

  const player=by("sourceMovie"), panel=by("cutter");
  let clips=[], at=0, source, running=false, original=null, history=[], redo=[];
  const status=text=>by("cutStatus").textContent=text;
  function stop(){running=false;player.pause();}
  function record(){
    stop();
    history.push(structuredClone({clips,at}));
    if(history.length>60)history.shift();
    redo=[];
  }
  function draw(seek=true){
    const clip=clips[at];
    if(seek)player.currentTime=clip.start;
    player.playbackRate=clip.speed;
    player.volume=Math.min(1,clip.gain);
    by("cutStart").value=clip.start;
    by("cutEnd").value=clip.end;
    by("cutGain").value=Math.round(clip.gain*100);
    by("cutSpeed").value=clip.speed;
    by("clips").replaceChildren(...clips.map((part,i)=>{
      const b=document.createElement("button");
      b.textContent=(i+1)+" · "+part.start.toFixed(2)+"–"+part.end.toFixed(2)+"s";
      b.classList.toggle("selected",at===i);
      b.onclick=()=>{stop();at=i;draw();};
      return b;
    }));
    by("clips").children[at].scrollIntoView({block:"nearest",inline:"nearest"});
    by("durationCut").textContent=clips.reduce((sum,p)=>sum+(p.end-p.start)/p.speed,0).toFixed(2)+" seconds";
    by("undoCut").disabled=!history.length;
    by("redoCut").disabled=!redo.length;
    by("deleteCut").disabled=clips.length===1;
    by("before").disabled=!at;
    by("after").disabled=at===clips.length-1;
    status(clip.gain>1?"Preview volume is capped at 100%. Export applies the full gain.":"");
  }
  async function open(blob){
    stop();
    if(blob!==original){
      message("Opening MP4 on the local server…");
      source=await api("source",blob);
      original=blob;
      if(player.src)URL.revokeObjectURL(player.src);
      player.src=URL.createObjectURL(blob);
      at=0; history=[];redo=[];
      clips=[{start:0,end:source.duration,speed:1,gain:1}];
      by("cutLink").hidden=true;
    }
    panel.showModal();
    draw();
    message("Editing a copy. The original video stays unchanged.");
  }
  by("importCut").onclick=()=>by("cutFile").click();
  by("cutFile").onchange=e=>{
    const file=e.target.files[0]; e.target.value="";
    if(file)work(()=>open(file));
  };
  by("trim").onclick=()=>work(()=>open(lastMovie));
  by("closeCut").onclick=()=>panel.close();
  panel.onclose=stop;
  function change(values){
    const next={...clips[at],...values};
    if(!(next.start>=0&&next.end<=source.duration+.001&&next.end-next.start>=.099&&next.gain>=0&&next.gain<=2)){
      draw(false);return status("Keep at least 0.1 seconds within the original video and use 0–200% volume.");
    }
    record();clips[at]=next;draw();
  }
  by("cutStart").onchange=e=>change({start:+e.target.value});
  by("cutEnd").onchange=e=>change({end:+e.target.value});
  by("cutSpeed").onchange=e=>change({speed:+e.target.value});
  by("cutGain").onchange=e=>change({gain:+e.target.value/100});
  by("markIn").onclick=()=>change({start:player.currentTime});
  by("markOut").onclick=()=>change({end:player.currentTime});
  function insert(split){
    const t=player.currentTime, clip=clips[at];
    if(clips.length>=32)return status("Maximum 32 clips per cut.");
    if(split&&(t-clip.start<.1||clip.end-t<.1))return status("Move inside the selected clip, at least 0.1 seconds from either end.");
    record();
    clips.splice(at+1,0,{...clip,start:split?t:clip.start});
    if(split)clip.end=t;
    at++;draw();
  }
  by("split").onclick=()=>insert(true);
  by("cloneCut").onclick=()=>insert(false);
  by("deleteCut").onclick=()=>{record();clips.splice(at,1);at=Math.min(at,clips.length-1);draw();};
  function move(d){record();clips.splice(at+d,0,clips.splice(at,1)[0]);at+=d;draw();}
  by("before").onclick=()=>move(-1);
  by("after").onclick=()=>move(1);
  function rewind(from,to){
    stop();to.push({clips,at});({clips,at}=from.pop());draw();
  }
  by("undoCut").onclick=()=>rewind(history,redo);
  by("redoCut").onclick=()=>rewind(redo,history);
  by("playCut").onclick=async()=>{
    stop();at=0;running=true;draw();
    try{await player.play();}catch{stop();status("Playback unavailable. Check MP4 codec support.");}
  };
  function advance(){
    if(!running||player.currentTime+.015<clips[at].end)return;
    if(at===clips.length-1)return stop();
    at++;draw();player.play().catch(stop);
  }
  player.onended=advance;
  player.ontimeupdate=advance;
  by("exportCut").onclick=async()=>{
    stop();
    status("Encoding your cut locally…");
    panel.inert=true;
    try{
      const blob=await api("cut",{token:source.token,clips},true);
      const link=by("cutLink");
      if(link.href)URL.revokeObjectURL(link.href);
      link.href=URL.createObjectURL(blob);link.hidden=false;
      panel.inert=false;link.click();
      status("Edited MP4 ready. Your original is unchanged.");
    } catch(e){status(e.message);}
    finally{panel.inert=false;}
  };
})();
