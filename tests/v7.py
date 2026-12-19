"""Run alongside studio.py. Browser regression test for V7 tools."""
import os
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as pw, tempfile.TemporaryDirectory() as directory:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
    q = browser.new_page()
    errors = []
    q.on("pageerror",lambda exc:errors.append(str(exc)))
    q.goto("http://127.0.0.1:8765/")
    q.wait_for_function("by('devices').textContent.length")
    q.select_option("#voice","silent")
    q.select_option("#mode","shadow")
    q.click("#plan")
    q.wait_for_function("scenes.length===8 && !busy")
    assert q.locator("#tracks button").count()==8
    print("Action count", q.evaluate("Object.keys(actions).length"))
    assert q.evaluate("Object.keys(actions).length>=200")
    for setting in ("720p vertical","720p"):
        q.select_option("#format",setting)
        q.evaluate("scenes.forEach((s,i)=>{select(i);paint(frame+17)})")
    q.click("#tracks button:first-child")
    q.fill("#fxGain","44")
    q.press("#fxGain","Tab")
    q.select_option("#captionStyle","gold")
    q.click("#layerBox summary")
    img=Path(directory)/"prop.png"
    q.locator("#screen").screenshot(path=str(img))
    q.set_input_files("#objectFile",img)
    q.wait_for_function("!!scenes[0].overlay && !busy")
    q.select_option("#artMove","drop")
    q.wait_for_function("by('recovery').textContent.includes('saved')")
    q.wait_for_timeout(1200)
    q.reload()
    q.click("#recover")
    q.wait_for_function("!busy && scenes.length===8")
    assert q.evaluate("scenes[0].artMove==='drop' && scenes[0].fxGain===44 && scenes[0].captionStyle==='gold'")
    q.click("#layerBox summary")
    q.click("#dropArt")
    q.click("#tracks button:nth-child(4)")
    q.select_option("#view","back")
    q.click("#repair")
    assert q.input_value("#view")=="front"
    with q.expect_download(timeout=60000) as d:
        q.click("#oneShot")
    assert d.value.suggested_filename=="episode.mp4"
    q.wait_for_function("!busy && scenes.length===8")
    assert not errors,errors
    browser.close()
    print("V7 browser checks passed")
