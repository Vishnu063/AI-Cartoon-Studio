"""V11.1 script, insert and speech-clock regression checks. Run with studio.py."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto("http://127.0.0.1:8765")
    page.wait_for_function("by('devices').textContent.length")
    page.select_option("#voice", "silent")
    page.fill("#idea", (Path(__file__).resolve().parents[1]/"flight.txt").read_text())
    page.evaluate("plan()")
    shots = page.evaluate("scenes.map(s=>s.brief.cuts)")
    assert [q["cutaway"] for q in shots[0]] == ["cabin window","flyover","aircraft"]
    assert [q["cutaway"] for q in shots[1]] == ["cockpit","radar"]
    assert shots[2][1]["prop"] == "desk phone"
    assert shots[3][0]["loopRoute"]
    assert page.evaluate("""() => {
      const info={frames:101,mouth:'ABCDEFGH'.repeat(13)};
      for(let k=0;k<101;k++){
        const beat=sceneBeat(scenes[2],k,info);
        if(beat.info.mouth[beat.k]!==info.mouth[k]||beat.k>=beat.info.frames)return false;
      }
      for(const width of [1280,405]){
        cv.width=width;cv.height=720;
        scenes.forEach((s,i)=>{
          for(let k=0;k<101;k+=8)framed(s,k,info,i);
        });
      }
      return true;
    }""")
    assert not errors, errors
    browser.close()
