"""Browser smoke and rotation tests. Set CAST_PREVIEW to save a reference sheet."""
import os
import base64
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
    page=b.new_page()
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto("http://127.0.0.1:8765")
    page.wait_for_function("by('devices').textContent.length")
    page.select_option("#voice","silent")
    page.select_option("#mode","future")
    page.click("#plan")
    page.wait_for_function("!busy && scenes.length===7")
    assert page.evaluate("""() => {
      if(moods.length!==35||!leads9.every(n=>scenes.some(s=>s.person===n)))return false;
      const copy=scenes.map(enrich);
      for(const [i,s] of copy.entries()){
        if(s.person!==scenes[i].person||s.mood!==scenes[i].mood)return false;
        for(let k=0;k<60;k+=6)framed(s,k,{frames:60,mouth:"ABCDEFGH".repeat(8)},i);
      }
      for(const person of leads9){
        for(const [i,mood] of moods.entries()){
          const s={...copy[0],person,mood,action:"walk",view:"turn around"};
          framed(s,i,{frames:moods.length,mouth:"X".repeat(35)},0);
        }
      }
      return true;
    }""")
    page.click("#posePanel summary")
    page.wait_for_function("by('voiceDelay').value==='0'")
    page.evaluate("by('pose-leftIndex').value=92")
    page.click("#savePose")
    assert page.evaluate("enrich(scenes[0],0).keys[0].leftIndex===92")
    preview=os.getenv("CAST_PREVIEW")
    if preview:
        data=page.evaluate("""() => {
          const out=document.createElement("canvas"),prev=c;
          out.width=1800;out.height=1050;c=out.getContext("2d");
          rect(0,0,1800,1050,0,"#FFF4E0");
          try{
            for(const [j,i] of [1,0,2].entries()){
              const name=leads9[i],id=people.indexOf(name);
              pose(300+j*600,783,0,()=>{
                const scale=[1.86,1.65,1.86][i];c.scale(scale,scale);
                actor(id,["check watch","torch","silence"][i],.64,.65,["puzzled","skeptical","focused"][i],"X",null,0,null,null,{target:{x:i===2?0:6,y:i===0?7:1}});
              });
              for(const [k,mood] of ["happy","terrified","angry","curious"].entries())
                pose(88+j*600+k*140,920,0,()=>{
                  c.scale(.86,.86);face9(streetCast.find(s=>s.name===name),.15,mood,"X","stand",{});
                });
            }
          }finally{c=prev;}
          return out.toDataURL();
        }""")
        Path(preview).write_bytes(base64.b64decode(data.split(",")[1]))
    assert not errors,errors
    b.close()
    print("V9 cast checks passed")
