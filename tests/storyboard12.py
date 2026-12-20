"""Browser regression test for built-in planning, editable timings and contact."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8765")
    page.wait_for_function("by('devices').textContent.length")
    page.select_option("#voice", "silent")
    page.fill("#idea", Path(__file__).resolve().parents[1].joinpath("echo12.txt").read_text())
    e = page.evaluate
    e("plan()")
    shots = e("scenes.map(s=>s.brief.cuts)")
    assert shots[0][1]["prop"] == "partner screen"
    assert shots[1][0]["action"] == "return phone"
    assert shots[1][1]["prop"] == "lead screen"
    assert len(shots[2]) == 1 and shots[2][0]["cutaway"] == "wave diagram"
    assert all(cut.get("carryPhone") for cut in shots[3])
    assert e("scenes[1].brief.handoff.holder") == "lead"
    page.click("#board12", timeout=5000)
    assert page.locator("#beats12 canvas").count() == 2
    page.locator("#beats12 article").first.get_by_label("Time share").select_option("3")
    assert e("spans12(scenes[0].brief,100)[0].stop") == 75
    page.locator("#beats12 article").last.get_by_label("Expression").select_option("sad")
    assert e("scenes[0].brief.cuts[1].mood") == "sad"
    page.click("#rebuild12")
    assert not e("scenes[0].brief.cuts[0].weight")
    page.click("#undo")
    assert e("scenes[0].brief.cuts[0].weight") == 3
    e("openProject(JSON.parse(JSON.stringify(projectData())))")
    assert e("scenes[0].brief.cuts[0].weight") == 3
    assert e("""()=>{
      const info={frames:103,mouth:'ABCDEFGH'.repeat(13)};
      for(let k=0;k<103;k++){
        const beat=sceneBeat(scenes[0],k,info);
        if(beat.info.mouth[beat.k]!==info.mouth[k])return false;
      }
      for(const width of [1280,405]){
        cv.width=width;cv.height=720;
        scenes.forEach((s,i)=>{for(let k=0;k<103;k+=9)framed(s,k,info,i)});
        drawInsert11({cutaway:'gravity diagram'},1,.5,width===405);
      }
      return true;
    }""")
    assert not errors, errors
    browser.close()
