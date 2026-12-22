"""V15 end-to-end raster storyboard, layers, persistence and video export.
Run studio.py --quiet first; CHROME_PATH can point to system Chromium.
"""
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import zlib
from playwright.sync_api import sync_playwright


def png(path, width, height, color):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    rows = (b"\0" + bytes(color) * width) * height
    path.write_bytes(b"\x89PNG\r\n\x1a\n" +
                     chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)) +
                     chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
    root = Path(folder)
    png(root / "01.png", 320, 180, (25, 100, 165, 255))
    png(root / "02.png", 320, 180, (110, 50, 160, 255))
    png(root / "pose01.png", 40, 80, (255, 140, 10, 255))
    png(root / "pose02.png", 80, 40, (40, 250, 100, 255))
    clip = root / "clip.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                    "testsrc2=size=320x180:rate=12:duration=2", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", str(clip)], check=True)
    browser = pw.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
    page = browser.new_page(accept_downloads=True)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(os.getenv("STUDIO_URL", "http://127.0.0.1:8765"))
    page.wait_for_function("by('devices').textContent.length")
    page.select_option("#voice", "silent")
    page.select_option("#format", "720p")
    page.select_option("#fps", "15")
    page.uncheck("#captions")
    page.select_option("#score", "Off")
    page.select_option("#mode", "images15")
    page.set_input_files("#imageBatch15", [root / "02.png", root / "01.png"])
    page.fill("#imageBatchDuration15", "2")
    page.fill("#idea", "Max arrives.\nA villain appears.")
    page.click("#plan")
    page.wait_for_function("scenes.length===2 && scenes.every(s=>s.imageScene) && !busy")
    assert page.evaluate("imageAssets15.get(scenes[0].imageScene.background).name") == "01.png"
    assert page.evaluate("imageProblems15(scenes[0]).length") == 0
    # Full background replaces the vector cast, and the first scene is blue.
    pixel = page.evaluate("Array.from(c.getImageData(cv.width/2,cv.height/2,1,1).data)")
    assert pixel[2] > pixel[0] + 80, pixel
    page.click("#imageAddLayer15")
    page.locator("#imageLayers15 input[type=file]").set_input_files([root / "pose02.png", root / "pose01.png"])
    page.wait_for_function("scenes[0].imageScene.layers[0].assets.length===2 && !busy")
    page.get_by_label("Start X %", exact=True).fill("20")
    page.get_by_label("Start X %", exact=True).press("Tab")
    page.get_by_label("End X %", exact=True).fill("80")
    page.get_by_label("End X %", exact=True).press("Tab")
    page.get_by_label("Motion", exact=True).select_option("jump")
    page.select_option("#imageCamera15", "impact")
    page.select_option("#imageFX15", "sparks")
    frames = page.evaluate("() => [0,28,55].map(k=>{framed(scenes[0],k,times[0],0);return cv.toDataURL()})")
    assert len(set(frames)) == 3
    # Asset IDs stay shared and project files embed their images.
    page.evaluate("window.testProject=JSON.parse(JSON.stringify(projectData()))")
    assert page.evaluate("testProject.imageAssets15.length") == 4
    page.once("dialog", lambda dialog: dialog.accept())
    page.click("#imageCopy15")
    assert page.evaluate("scenes[1].imageScene.layers[0].assets[0]===scenes[0].imageScene.layers[0].assets[0]")
    page.click("#undo")
    assert page.evaluate("scenes[1].imageScene.layers.length") == 0
    page.evaluate("openProject(testProject)")
    assert page.evaluate("imageAssets15.size===4 && scenes[0].imageScene.layers[0].move==='jump'")
    page.select_option("#format", "720p vertical")
    assert page.evaluate("cv.width===720 && cv.height===1280")
    page.select_option("#format", "720p")
    page.evaluate("select(1)")
    page.set_input_files("#imageClip15", clip)
    page.wait_for_function("imageAssets15.get(scenes[1].imageScene.background)?.kind==='motion' && !busy", timeout=30000)
    assert page.evaluate("imageAssets15.get(scenes[1].imageScene.background).images.length") == 24
    # Roundtrip including imported motion images and exact frame selection.
    page.evaluate("openProject(JSON.parse(JSON.stringify(projectData())))")
    assert page.evaluate("imageAssets15.get(scenes[1].imageScene.background).images.length") == 24
    page.evaluate("select(1)")
    hashes = page.evaluate("() => [0,20,40].map(k=>{framed(scenes[1],k,times[1],1);return cv.toDataURL()})")
    assert len(set(hashes)) == 3
    with page.expect_download(timeout=120000) as exported:
        page.click("#export")
    info = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams",
                                               "-of", "json", exported.value.path()]))
    video, audio = info["streams"]
    assert (video["width"], video["height"], video["codec_name"], audio["codec_name"]) == (1280,720,"h264","aac")
    assert abs(float(video["duration"]) - float(audio["duration"])) < .12
    assert not errors, errors
    print("V15 verified: image storyboard, pose layers, motion, project roundtrip, vertical preview, and narrated pipeline MP4 export.")
    browser.close()
