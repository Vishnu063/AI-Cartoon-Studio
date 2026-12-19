"""Run beside python studio.py with Playwright installed."""

import json, os, subprocess
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
    page = b.new_page(viewport={"width": 1440, "height": 1000})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8765/v2")
    page.wait_for_function(
        "document.querySelector('#devices').textContent.length>0", timeout=7000
    )
    assert not errors, errors
    if os.getenv("CHECK_UI"):
        page.screenshot(path="/tmp/v2.png")
    page.click("#plan")
    assert page.evaluate("scenes.map(s=>s.action)") == ["run", "greet", "high five"]
    assert page.evaluate("scenes[2].other==='Goggles' && scenes[0].person==='Blue cap'")
    page.select_option("#mode", "sample")
    page.click("#plan")
    page.wait_for_function("scenes.length===48")
    assert page.evaluate("scenes.every(x=>x.text.length>15)")
    assert page.evaluate("people.length") == 46
    assert page.evaluate("Object.keys(actions).length") >= 100
    page.evaluate("""()=>{
      Object.keys(actions).forEach((action,i)=>{
        shot(scene({person:people[i%46],action,place:places[i%16],sky:weather[i%5],other:'Zoya',mood:moods[i%15],text:'hello'},i),9,{frames:60,mouth:'ABCDEFHGXX'})
      })
    }""")
    page.select_option("#mode", "offline")
    page.fill("#idea", "Run through the forest, high five Asha.")
    page.select_option("#format", "1080p")
    page.select_option("#fps", "24")
    with page.expect_download(timeout=150000) as d:
        page.click("#make")
    v, a = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", d.value.path()]
        )
    )["streams"]
    assert (v["width"], v["height"]) == (1920, 1080)
    assert abs(float(v["duration"]) - float(a["duration"])) < 0.1
    print(
        v["duration"],
        page.inner_text("#devices"),
        page.evaluate("times.map(x=>x.mouth)"),
    )
    with page.expect_download() as f:
        page.click("#save")
    page.click("#add")
    page.set_input_files("#file", f.value.path())
    page.wait_for_function("scenes.length===2")
    page.select_option("#format", "720p vertical")
    page.select_option("#voice", "silent")
    page.select_option("#fps", "12")
    with page.expect_download(timeout=90000) as d:
        page.click("#export")
    v, a = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", d.value.path()]
        )
    )["streams"]
    assert (v["width"], v["height"]) == (720, 1280)
    assert not errors, errors
    print(
        "Verified cast, all action draws, storyboard round trip, landscape and portrait exports"
    )
    b.close()
