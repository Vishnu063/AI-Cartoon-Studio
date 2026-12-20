"""V14 shadow, validation, carry and project round trip. Run alongside studio.py."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
    page=browser.new_page()
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto("http://127.0.0.1:8765")
    page.wait_for_function("by('devices').textContent.length")
    page.select_option("#voice","silent")
    e=page.evaluate
    page.select_option("#mode","shadow14")
    e("plan()")
    assert e("scenes.length===10 && scenes.every(s=>visualGaps14(s).length===0)")
    assert e("scenes[0].brief.cuts[0].shadowMove==='wave' && scenes[5].brief.cuts[0].shadowRescue")
    assert e("!scenes[9].brief.shadowActive")
    e("openProject(JSON.parse(JSON.stringify(projectData())))")
    assert e("scenes[1].brief.cuts[0].shadowStill")
    for w in [1280,405]:
        e("""w=>{cv.width=w;cv.height=720;
          for(const i of [0,1,3,5,8,9])framed(scenes[i],72,times[i],i)}""",w)
    def plan(text):
        e("v=>{by('mode').value='auto';by('idea').value=v}",text)
        e("plan()")
    plan("[forest | shadow wave | curious] Narrator: It waved.")
    assert e("scenes[0].brief.cuts[0].shadowMove==='wave'")
    plan("""Narration: The compass went quiet.
Action: Arya holds a lantern while his shadow dances.
Environment: Forest
Camera: Wide
Sound: Wind
Narration: Something stirs.
Action: Arya walks while his shadow waves.
Environment: School
Camera: Tracking
Sound: Footsteps""")
    assert e("scenes[0].brief.cuts[0].shadowMove==='dance'")
    assert e("visualGaps14(scenes[0]).some(x=>x.includes('lantern'))")
    dialogs=[]
    def cancel(d):
        dialogs.append(d.message)
        d.dismiss()
    page.on("dialog",cancel)
    e("render()")
    assert dialogs and "lantern" in dialogs[0]
    page.set_input_files("#objectFile",Path(__file__).resolve().parents[1]/"cast.png")
    page.wait_for_function("scenes[0].overlay")
    e("by('artMove').value='right hand';by('artMove').dispatchEvent(new Event('change'));by('carry14').click()")
    assert e("scenes[1].overlay===scenes[0].overlay && scenes[1].artMove==='right hand'")
    e("openProject(JSON.parse(JSON.stringify(projectData())))")
    assert e("scenes[1].artMove==='right hand' && scenes[1].brief.cuts[0].shadowMove==='wave'")
    e("by('mode').value='episode';by('premise').value='What if my shadow escaped?'")
    e("plan()")
    assert e("scenes.length===10 && scenes[0].text.includes('escaped') && scenes[3].brief.cuts[0].shadowChase")
    assert not errors,errors
    browser.close()
