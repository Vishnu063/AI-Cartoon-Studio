"""Run with studio.py --quiet. Exercise the same Markdown pasted in Story mode."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

story=Path(__file__).with_name("watch.txt").read_text()
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
    p=browser.new_page()
    errors=[]
    p.on("pageerror",lambda err:errors.append(str(err)))
    p.goto("http://127.0.0.1:8765")
    p.wait_for_function("by('devices').textContent.length")
    p.select_option("#voice","silent")
    p.fill("#idea",story)
    e=p.evaluate
    e("plan()")
    assert e("scenes.length===18 && total()===3600")
    assert e("scenes.map(s=>s.text)") == [line.split('**Narration:**')[1].strip() for line in story.splitlines() if line.startswith('**Narration:**')]
    assert e("scenes[2].brief.cuts.map(c=>c.prop)") == ["detail traffic","detail flock","detail drops","detail clock"]
    assert e("scenes[14].brief.cuts.slice(0,3).map(c=>c.count)") == ["3","2","1"]
    assert e("scenes[17].brief.cta.includes('Comment')")
    assert e("hasFeature(scenes[3],'paused') && hasFeature(scenes[15],'live')")
    e("openProject(JSON.parse(JSON.stringify(projectData())))")
    assert e("scenes[2].brief.cuts.length===4")
    for width in [1280,405]:
        e("""w=>{cv.width=w;cv.height=720;
          scenes.forEach((s,i)=>{
            const info=times[i];
            for(let k=0;k<info.frames;k+=12)framed(s,k,info,i);
          });
        }""",width)
    assert e("by('formatPrompt').value.includes('**Action:**')")
    assert not errors,errors
    browser.close()
    print("18 scene import, timing, cuts, reload and frame tests passed")
