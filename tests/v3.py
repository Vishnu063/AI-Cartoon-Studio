"""Run alongside studio.py with Chromium and Playwright installed."""

import os, subprocess, json, tempfile
from playwright.sync_api import sync_playwright

with sync_playwright() as p, tempfile.TemporaryDirectory() as tmp:
    b = p.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
    q = b.new_page()
    errors = []
    q.on("pageerror", lambda e: errors.append(str(e)))
    q.goto("http://127.0.0.1:8765/")
    q.wait_for_function("by('devices').textContent.length>0")
    print(q.inner_text("#devices"), flush=True)
    assert q.evaluate("scenes.length===3")
    assert q.evaluate("""() => {
        const a = direct(parse([
          'Narrator: Dad answers his mobile.',
          'Dad: Hello?',
          'Kid: Can you hear me?',
          'Narrator: Dad hangs up.',
          'Narrator: The room goes quiet.'
        ].join(String.fromCharCode(10)), true));
        return a[0].handsetMotion === 'raise' && a[1].text === 'Hello?' &&
          a[1].castVoice === 'Parent' && a[2].castVoice === 'Bright' &&
          a[2].call === 'other mobile' && a[3].handsetMotion === 'lower' &&
          a[4].call === 'none';
    }""")
    assert q.evaluate("""() => {
        const a = direct(parse([
          "Kid: Turn the telescope around.",
          "Kid: Look above the water tower.",
          "Dad: I saw it!"
        ].join(String.fromCharCode(10)), true));
        return a[0].prop === "turn telescope" && a[1].prop === "scope view" &&
          a[2].child === "lead" && a[2].castVoice === "Parent";
    }""")
    assert q.input_value("#mode") == "auto"
    assert q.input_value("#format") == "1080p"
    q.fill("#idea", "Narrator: A child runs into a building.\nNarrator: The child waves.\nDad: Hello!")
    q.click("#plan")
    q.wait_for_function("scenes.length===3 && scenes[2].castVoice==='Parent'")
    assert q.evaluate("scenes[0].place==='lobby' && scenes[1].other==='Orange hat'")
    q.click("#toggleStory")
    q.select_option("#mode", "film")
    q.click("#plan")
    q.wait_for_function("scenes.length===43")
    for size in ["720p vertical", "1080p"]:
        q.select_option("#format", size)
        q.evaluate("scenes.forEach((s,j)=>{select(j);paint(frame+19)})")
    with q.expect_download(timeout=5000) as pic:
        q.click("#poster")
    assert pic.value.suggested_filename == "thumbnail.png"
    q.click("#toggleStory")
    q.select_option("#mode", "auto")
    q.fill("#idea", "Narrator: A child waves.\nDad: Hello!")
    with q.expect_download(timeout=180000) as video:
        q.click("#make")
        q.wait_for_function("!busy", timeout=180000)
        print(q.inner_text("#state"), errors, flush=True)
        assert "Exported" in q.inner_text("#state")
    path = tmp + "/test.mp4"
    video.value.save_as(path)
    streams = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", path]
        )
    )["streams"]
    v, a = streams
    assert (v["width"], v["height"], v["r_frame_rate"]) == (1920, 1080, "30/1")
    assert a["channels"] == 2 and a["sample_rate"] == "48000"
    assert abs(float(v["duration"]) - float(a["duration"])) < 0.1
    assert q.is_visible("#movie")
    assert q.get_attribute("#movieDownload", "href").startswith("blob:")
    assert not errors, errors
    print("Verified template, thumbnail, Full HD and stereo sync")
