"""Run with the studio open. Set OUTPUT to retain the sample video."""
import json, os, subprocess
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROME_PATH'))
    page=browser.new_page()
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto('http://127.0.0.1:8765/classic')
    page.click('#plan',timeout=4000)
    assert page.evaluate('scenes.map(s=>s.action)')==['run','jump','draw','fight'],errors
    assert page.evaluate('scenes.every(s=>s.who==="Hero")')
    assert page.evaluate("planAction('Walk, wave, talk and gasp').map(s=>s.action)")==['walk','wave','talk','gasp']
    page.select_option('#ratio','tall')
    for n in range(4):
        page.evaluate('n=>seek(n)',n)
    page.select_option('#ratio','wide')
    with page.expect_download(timeout=180000) as d:
        page.click('#make')
    info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',d.value.path()]))
    v,a=info['streams']
    assert (v['width'],v['height'],v['codec_name'],a['codec_name'])==(1920,1080,'h264','aac')
    assert abs(float(v['duration'])-float(a['duration']))<.1
    assert not errors,errors
    print('Hero export passed',v['duration'],page.evaluate('dur'))
    if os.environ.get('OUTPUT'): d.value.save_as(os.environ['OUTPUT'])
    browser.close()
