"""Run with studio.py listening on port 8765."""
import os
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto("http://127.0.0.1:8765")
    page.wait_for_selector("#leadCastPhoto", timeout=5000)
    page.select_option("#leadCast", "Yellow hoodie")
    previews = set()
    for action in ("stand", "run", "gasp", "point"):
        page.select_option("#testPose", action)
        photo = page.locator("#leadCastPhoto")
        assert photo.get_attribute("data-action") == action
        previews.add(photo.evaluate("el=>el.toDataURL()"))
        if os.getenv("SAVE_POSES"):
            photo.screenshot(path="/tmp/"+action+".png")
    assert len(previews) == 4
    assert not errors, errors
    browser.close()
