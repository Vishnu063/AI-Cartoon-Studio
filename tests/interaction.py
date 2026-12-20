"""Run against a local studio server with Playwright installed."""
import os
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
    page = browser.new_page()
    page.goto("http://127.0.0.1:8765/")
    page.wait_for_function("by('devices').textContent.length")
    page.select_option("#voice","silent")
    page.select_option("#mode","signal")
    page.click("#plan")
    page.wait_for_function("!busy && scenes.length===6")
    assert page.evaluate("""() => {
      if(scenes[2].prop!=="partner screen"||scenes[4].prop!=="lead screen")return false;
      for(const child of ["lead","other","none"]){
        for(const action of ["give phone","return phone","handshake","high five","hug"]){
          const s={...scenes[1],child,action};
          for(let i=0;i<=100;i++){
            const p=contactPose(s,i/100,action==="hug"?62:96);
            for(const lead of [true,false]){
              const hand=p.grip(lead);
              if(!Number.isFinite(hand.x+hand.y))return false;
              if(p.phone && p.amount(lead)===1){
                const z=child===(lead?"lead":"other")?.8:1;
                if(Math.abs((hand.x+19)*z-96-(lead?p.x:-p.x))>.01)return false;
                if(Math.abs(hand.y*z-p.y-8)>.01)return false;
              }
            }
          }
          for(const k of [0,30,59])framed(s,k,{frames:60,mouth:[]},1);
        }
      }
      return true;
    }""")
    browser.close()
    print("Contact checks passed")
