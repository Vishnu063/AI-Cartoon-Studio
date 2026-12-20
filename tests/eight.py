"""Run alongside studio.py with CHROME_PATH set if needed."""
from playwright.sync_api import sync_playwright
import os
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
    q=b.new_page()
    errors=[]
    q.on("pageerror",lambda e: errors.append(str(e)))
    q.goto("http://127.0.0.1:8765")
    q.wait_for_function("by('devices').textContent.length")
    q.select_option("#voice","silent")
    q.select_option("#mode","porch")
    q.click("#plan")
    q.wait_for_function("scenes.length===7 && !busy",timeout=10000)
    q.evaluate("""() => {
      for(let i=0;i<total();i+=4)paint(i);
      select(0);
      for(const obj of ['hammer','cup','book','phone'])
        for(const action of ['pick up ','put down '])
          for(let i=0;i<60;i+=6)framed({...scenes[2],action:action+obj},i,{frames:60,mouth:[]},2);
    }""")
    q.click("#posePanel summary")
    q.wait_for_function("by('voiceDelay').value==='0'")
    q.evaluate("by('pose-left').value=50")
    q.click("#savePose")
    assert q.evaluate("scenes[0].keys[0].left===50")
    q.click("#undo")
    assert q.evaluate("!scenes[0].keys?.length")
    q.click("#redo")
    assert q.evaluate("scenes[0].keys[0].left===50")
    assert q.evaluate("""() => {
      const s=scenes[0];s.action='stand';s.keys=cleanKeys([{at:0,role:'lead',x:0},{at:1,role:'lead',x:100,y:30}]);
      times[0].clipped=true;
      const issues=[];reviewMotion(issues);
      return ['limiter','sliding','floor'].every(term=>issues.some(v=>v.text.includes(term)));
    }""")
    q.fill("#retakeText","[office | wave | happy] Lead: Hello!")
    q.click("#retake")
    q.wait_for_function("!busy && scenes[0].action==='wave' && scenes.length===7",timeout=5000)
    q.evaluate("by('dragMode').value='lead'; paint(4)")
    box=q.locator("#screen").bounding_box()
    x,y=box["x"]+box["width"]/2,box["y"]+box["height"]/2
    q.mouse.move(x,y)
    q.mouse.down()
    q.mouse.move(x+20,y)
    q.mouse.up()
    assert q.evaluate("scenes[0].keys[0].x>0")
    assert not errors,errors
    b.close()
