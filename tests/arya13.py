"""Exercise the six-field workflow against a running studio."""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright

story = """**Narration:** Inside the plane, you notice something strange.
**Action:** Arya looks down then gasps.
**Camera:** Wide, close-up
**Sound:** Wind

**Narration:** Someone is calling from the future.
**Action:** Arya answers the phone.
**Camera:** Close-up
**Sound:** Phone ringing
**End-screen text:** WHO CALLED?
**Call to action:** Comment below."""

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
    p = browser.new_page()
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.goto("http://127.0.0.1:8765")
    p.wait_for_function("by('devices').textContent.length")
    p.select_option("#voice","silent")
    p.fill("#idea",story)
    e = p.evaluate
    e("plan()")
    shots = e("scenes")
    assert len(shots)==2 and all(s["person"]=="Arya" and s["setting"]=="aircraft cabin" for s in shots)
    assert [q["camera"] for q in shots[0]["brief"]["cuts"]]==["wide","lead close"]
    assert shots[-1]["text"]=="Someone is calling from the future."
    end = shots[-1]["brief"]
    assert end["cuts"][0]["call"]=="lead mobile" and end["cta"]=="Comment below."
    assert end["end"]=="WHO CALLED?" and shots[-1]["effect"]=="ring"
    e("paint(total()-1)")
    e("by('idea').value='**Narration:** B\\n**Action:**\\n**Camera:**\\n**Sound:**\\n**End-screen text:**\\n**Call to action:**'")
    e("plan()")
    assert e("scenes.length===1 && scenes[0].text==='B'")
    e("by('mode').value='episode';by('mode').onchange()")
    e("plan()")
    assert e("scenes.length===11 && scenes[2].brief.cuts[0].loopRoute")
    p.set_input_files("#sceneImages", {"name":"02.png","mimeType":"image/png",
        "buffer":Path(__file__).resolve().parents[1].joinpath("cast.png").read_bytes()})
    e("plan()")
    assert e("worldArt.has(scenes[1].setting) && scenes[1].setting==='Episode background 2'")
    p.set_input_files("#sceneImages", [])
    e("by('mode').value='auto';by('mode').onchange();by('idea').value=by('aryaExample').value")
    e("plan()")
    assert e("scenes.length===6 && scenes[0].brief.cuts.map(q=>q.cutaway).join()==='cabin window,flyover,aircraft'")
    assert e("scenes[4].brief.cuts.every(q=>q.call==='lead mobile')")
    assert not errors, errors
    browser.close()
