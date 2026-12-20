"""Run with studio.py --quiet and CHROME_PATH set. AI endpoints are simulated."""
import os
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
    page = browser.new_page()
    page.set_default_timeout(3500)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto("http://127.0.0.1:8765")
    page.wait_for_function("by('devices').textContent.length")
    run = page.evaluate
    page.select_option("#voice", "silent")
    assert run("""()=>{
      const before=cv.toDataURL();
      for(const name of people){
        by('leadCast').value=name;
        by('leadCast').dispatchEvent(new Event('change'));
        if(by('leadCastPhoto').dataset.name!==name)return false;
      }
      return before===cv.toDataURL();
    }""")
    page.select_option("#mode","frozen")
    run("plan()")
    assert run("""()=>{
      const runner=scenes.find(s=>s.action==='run');
      if(!runner || !hasFeature(runner,'clock') || runner.camera!=='track')return false;
      if(!hasFeature(scenes[0],'paused') || !hasFeature(scenes.at(-1),'live'))return false;
      if(!scenes.some(s=>s.prop==='watch press'))return false;
      for(const w of [405,1280]){
        cv.width=w;
        for(const [i,s] of scenes.entries()){
          for(const k of [0,15,50,89])framed(s,k,{frames:90,mouth:""},i);
        }
      }
      return true;
    }""")
    run("""()=>{for(const [id,name] of [['person','Orange hat'],['other','Blue cap']]){
      by(id).value=name;by(id).dispatchEvent(new Event('change'));
      if(by(id+'Photo').dataset.name!==name)throw Error('stale cast');
    }}""")
    run("openProject(JSON.parse(JSON.stringify(projectData())))")
    assert run("by('otherPhoto').dataset.name==='Blue cap'")
    run("select(1)")
    assert run("by('otherPhoto').style.display==='none'")
    run("scenes[1].setting='city';reviewShots()")
    assert "cars" in run("by('issues').textContent")
    def direct(route):
        shots = route.request.post_data_json["shots"]
        route.fulfill(json=dict(shots=[dict(id=s["id"],background="purple cave with crystal flowers",
                              mood="happy",action="wave",effect="chime",camera="wide",text="wrong")
                              for s in shots]))
    page.route("**/direct",direct)
    image = run("cv.toDataURL()")
    page.route("**/art",lambda route: route.fulfill(json={"image":image}))
    page.route("**/inspect",lambda route: route.fulfill(json={"issue":"Missing flowers"}))
    run("showScript(true)")
    page.select_option("#directorMode","vision")
    run("by('idea').value='I found a purple cave. I waved.'")
    run("plan()")
    assert run("scenes[0].text.includes('cave') && scenes[0].action==='wave' && projectData().art.length===1")
    run("inspectFrames()")
    assert "Missing flowers" in run("by('issues').textContent")
    assert not errors, errors
    print("Director and cast checks passed")
    browser.close()
