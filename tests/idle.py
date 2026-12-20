"""Check actual canvas pixels with the studio running on port 8765."""
import os
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
    q=b.new_page()
    q.goto("http://127.0.0.1:8765")
    q.wait_for_function("scenes.length>0")
    assert q.input_value("#idle")=="natural"
    q.select_option("#idle","hold frame")
    q.evaluate("""() => {
      if(enrich(scenes[0],0).idle!=='hold frame') throw Error('mode lost');
      const info={frames:120,mouth:'X'.repeat(120)};
      const shot={...scenes[0],action:'trio',other:'Dark hoodie',place:'world',setting:'city lake night',
                  transition:'cut',speaker:'narrator',captionStyle:'off',camera:'wide'};
      const snap=k=>{framed(shot,k,info,0);return cv.toDataURL()};
      if(snap(9)!==snap(85))throw Error('held shot moved');
      const save=c,canvas=document.createElement('canvas');
      canvas.width=400;canvas.height=440;
      c=canvas.getContext('2d',{willReadFrequently:true});
      try{
        for(const name of leads9){
          function draw(t,idle,open=0){
            c.clearRect(0,0,400,440);
            pose(200,403,0,()=>actor(people.indexOf(name),'stand',t,t/4,'serious',open?'D':'X',null,0,null,null,{idle,open}));
            return canvas.toDataURL();
          }
          if(draw(.1,'still')!==draw(2,'still'))throw Error('still moved '+name);
          if(draw(.1,'still')===draw(.1,'still',8))throw Error('mouth frozen '+name);
          const soles=()=>c.getImageData(0,387,400,15).data.join();
          draw(.1,'natural');
          const first=soles();
          for(const t of [.4,1,1.7,2.4,3.7]){
            draw(t,'natural');
            if(soles()!==first)throw Error('feet moved '+name);
          }
        }
      }finally{c=save;}
    }""")
    b.close()
    print("Idle checks passed")
