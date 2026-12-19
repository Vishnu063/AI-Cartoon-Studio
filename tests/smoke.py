"""Start studio.py before running this optional Playwright test."""
import os, subprocess, json
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright

with sync_playwright() as p, TemporaryDirectory() as tmp:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROME_PATH'))
    page=browser.new_page()
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto('http://127.0.0.1:8765/classic')
    page.click('#cast')
    assert page.evaluate("document.querySelector('#atlas img').naturalWidth>0")
    page.keyboard.press('Escape')
    page.select_option('#size','720')
    page.select_option('#ratio','tall')
    page.fill('#script','Hello!\nI walk home.')
    page.click('#build')
    assert page.locator('.card').count()==2
    select=page.locator('select[aria-label=who]').first
    frames=set()
    for i in range(30):
        select.select_option(index=i)
        frames.add(page.evaluate('cv.toDataURL("image/jpeg",0.5)'))
    assert len(frames)==30
    with page.expect_download() as saved: page.click('#save')
    page.click('#sample')
    page.set_input_files('#file',saved.value.path())
    page.wait_for_function("scenes.length===2 && scenes[0].who==='Snow'")
    with page.expect_download(timeout=120000) as exported: page.click('#export')
    info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',exported.value.path()]))
    v,a=info['streams']
    assert (v['width'],v['height'],v['codec_name'],a['codec_name'])==(720,1280,'h264','aac')
    assert abs(float(v['duration'])-float(a['duration']))<0.1
    assert not errors,errors
    print('Verified 30 characters, project round trip and vertical video with audio')
    browser.close()
