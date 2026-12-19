"""Exercise the V6 storyboard and finished MP4 cutter against a running studio."""
import os
import subprocess
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as p, tempfile.TemporaryDirectory() as tmp:
    b = p.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
    q = b.new_page()
    errors = []
    q.on("pageerror", lambda e: errors.append(str(e)))
    q.goto("http://127.0.0.1:8765/")
    q.wait_for_function("!busy && by('devices').textContent.length")
    q.select_option("#mode","rescue")
    q.click("#plan")
    q.wait_for_function("scenes.length===7")
    assert q.evaluate('scenes[2].call==="lead mobile" && scenes[3].action==="throw ball"')
    assert q.evaluate("""() => {
      for(const reverse of [true,false])for(let i=0;i<=100;i++){
        const u=i/100, p=pitchBall(u,2,reverse);
        if(!(Number.isFinite(p.x)&&Number.isFinite(p.y)))return false;
        if(i===0||i===100){
          const lead=i===0?!reverse:reverse;
          const hand=p.grip(lead);
          if(Math.abs(Math.hypot((lead?1:-1)*(hand.x-195)-p.x,hand.y-p.y)-Math.hypot(15,10))>.01)return false;
        }
      }
      return joint(0,0,300,0,60,1).endX===120;
    }""")
    q.click("#add")
    q.click("#rightShot")
    assert q.evaluate("index===2 && scenes.length===8")
    q.click("#undo")
    q.click("#undo")
    assert q.evaluate("scenes.length===7")
    q.click("#redo")
    q.click("#remove")
    q.click("#rail button:first-child")
    q.locator("#words").evaluate("(el)=>el.setSelectionRange(11,11)")
    q.click("#splitShot")
    assert q.evaluate("scenes.length===8")
    q.click("#undo")
    for k,v in (("volume","75"),("zoom","120"),("hold","1.5")):
        q.fill("#"+k,v)
        q.press("#"+k,"Tab")
    q.select_option("#view","profile")
    q.select_option("#action","sit")
    q.select_option("#voice","silent")
    q.click("#locations summary")
    q.fill("#setting","city sunset")
    artwork = Path(tmp)/"art.png"
    q.locator("#screen").screenshot(path=str(artwork))
    q.set_input_files("#backdrop",artwork)
    q.wait_for_function("worldArt.size===1")
    with q.expect_download() as download:
        q.click("#save")
    path=Path(tmp)/"project.json"
    download.value.save_as(path)
    q.reload()
    q.set_input_files("#file",path)
    q.wait_for_function("worldArt.size===1 && scenes.length===7")
    assert q.evaluate("scenes[0].zoom===120 && scenes[0].volume===75 && scenes[0].hold===1.5 && scenes[0].view==='profile'")
    src=Path(tmp)/"input.mp4"
    subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=size=320x180:rate=30:duration=3",
                    "-f","lavfi","-i","sine=duration=3","-c:v","libx264","-c:a","aac",str(src)],check=True)
    q.set_input_files("#cutFile",src)
    q.wait_for_function("by('sourceMovie').duration>2")
    q.eval_on_selector("#sourceMovie","v=>v.currentTime=1")
    q.click("#split")
    q.click("#before")
    q.click("#undoCut")
    q.click("#redoCut")
    q.select_option("#cutSpeed","2")
    q.fill("#cutGain","0")
    q.press("#cutGain","Tab")
    with q.expect_download() as result:
        q.click("#exportCut")
    output=Path(tmp)/"cut.mp4"
    result.value.save_as(output)
    length=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(output)]))
    assert abs(length-2)<.09, length
    assert not errors, errors
    b.close()
    print("V6 project, motion and MP4 editing checks passed")
