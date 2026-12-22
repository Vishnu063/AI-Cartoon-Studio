"""Browser regression: image rig, storyboard prompts, dialogue, save and export."""
import base64
import json
import os
import subprocess
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
    page = browser.new_page(accept_downloads=True)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(os.getenv("STUDIO_URL", "http://127.0.0.1:8765"))
    page.wait_for_function("by('devices').textContent.length")
    page.select_option("#voice", "silent")
    page.select_option("#format", "720p")
    page.select_option("#fps", "15")
    page.select_option("#score", "Off")
    page.uncheck("#captions")
    page.select_option("#mode", "rig16")
    # Synthetic fixture generated in Canvas. No private source artwork in repo.
    def png(code):
        return base64.b64decode(page.evaluate(code).split(",")[1])
    bg = png("""()=>{const a=document.createElement('canvas');a.width=640;a.height=360;
      const c=a.getContext('2d');c.fillStyle='#183450';c.fillRect(0,0,640,360);return a.toDataURL()}""")
    actor = png("""()=>{const a=document.createElement('canvas');a.width=180;a.height=450;const c=a.getContext('2d');
      c.fillStyle='#212121';c.beginPath();c.arc(80,76,72,0,Math.PI*2);c.fill();
      c.fillStyle='#e9a729';c.fillRect(40,146,90,153);c.lineWidth=26;c.lineCap='round';c.strokeStyle='#e9a729';
      for(const k of [[42,190,23,247,20,302],[120,190,137,238,153,271]]){
        c.beginPath();c.moveTo(k[0],k[1]);c.lineTo(k[2],k[3]);c.lineTo(k[4],k[5]);c.stroke();}
      c.fillStyle='#212837';c.fillRect(45,295,36,126);c.fillRect(89,295,36,126);
      c.fillStyle='#e8ebf0';c.fillRect(34,414,48,30);c.fillRect(90,414,48,30);return a.toDataURL()}""")
    page.set_input_files("#imageBatch15", {"name":"01.png","mimeType":"image/png","buffer":bg})
    page.fill("#idea", "Background: 1\nDuration: 2\nAction: Max waves then kicks\nCamera: still\nDialogue: Max: Hello!\n"
                        "\nBackground: 1\nDuration: 2\nAction: Max jumps\nCamera: push in\nNarration: Max jumps.")
    page.click("#plan")
    page.wait_for_function("scenes.length===2 && scenes.every(s=>s.imageScene) && !busy")
    assert page.evaluate("scenes[0].imageScene.speaker16") == "lead"
    assert page.evaluate("scenes[1].imageScene.camera") == "push"
    page.uncheck("#rigRemoveBg16")
    reference = os.getenv("RIG_IMAGE")
    if reference:
        page.check("#rigRemoveBg16")
        page.set_input_files("#rigFile16", reference)
    else:
        page.set_input_files("#rigFile16", {"name":"actor.png","mimeType":"image/png","buffer":actor})
    page.wait_for_function("rigDraft16 && !busy")
    page.fill("#rigName16","Max")
    page.click("#rigAdd16")
    page.wait_for_function("scenes[0].imageScene.rigs.length===1 && !busy")
    page.get_by_role("button",name="Reuse in every image shot").click()
    assert page.evaluate("scenes.every(s=>s.imageScene.rigs.length===1)")
    assert page.evaluate("imageProblems15(scenes[0]).length===0")
    # Still camera: independently animated joints must change the actual pixels.
    hashes = page.evaluate("()=>[0,15,45].map(k=>{framed(scenes[0],k,times[0],0);return cv.toDataURL()})")
    assert len(set(hashes))==3
    assert page.evaluate("rigCommands16('Max waves then kicks').join(',')==='wave,kick'")
    page.evaluate("openProject(JSON.parse(JSON.stringify(projectData())))")
    assert page.evaluate("scenes[1].imageScene.rigs[0].points.kneeR.length===2")
    page.select_option("#format","720p vertical")
    assert page.evaluate("cv.width===720 && cv.height===1280")
    page.select_option("#format","720p")
    with page.expect_download(timeout=120000) as exported:
        page.click("#export")
    info=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",exported.value.path()]))
    video,audio=info["streams"]
    assert (video["width"],video["height"],video["codec_name"],audio["codec_name"])==(1280,720,"h264","aac")
    assert not errors,errors
    print("V16 rigged storyboard, independent movement, project roundtrip and MP4 verified")
    browser.close()
