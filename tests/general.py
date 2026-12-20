"""Browser checks for unrelated scenes. Run alongside studio.py."""
import os
from playwright.sync_api import sync_playwright

story = """Narration: Nobody could hear us.
Action: The rescuer waves, then runs, then jumps.
Environment: Pine forest in the rain
Camera: Wide, tracking, close-up
Sound: Rain, footsteps and thunder

Narration: Another message arrived.
Action: She sits then picks up the phone.
Environment: Office
Camera: Wide then push in
Sound: Keyboard and ringing

Narration: We could finally go home.
Action: He jumps then waves.
Environment: Tropical beach
Camera: Low angle then wide
Sound: Ocean waves and birds

Narration: The clock tower vanished and everything stopped.
Action: She dances then claps.
Environment: School
Camera: Tracking then wide
Sound: Playful music

Narration: Nothing could prepare us.
Action: He teleports.
Environment: An alien crystal cathedral
Camera: Impossible orbit
Sound: Cosmic resonance"""
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
    p=browser.new_page()
    errors=[]
    p.on("pageerror",lambda err:errors.append(str(err)))
    p.goto("http://127.0.0.1:8765")
    p.wait_for_function("by('devices').textContent.length")
    p.select_option("#voice","silent")
    p.fill("#idea",story)
    e=p.evaluate
    e("plan()")
    rows=e("scenes")
    assert len(rows)==5
    for s,moves,cameras in zip(rows,["wave run jump","sit pick_up_phone","jump wave","dance clap"],
            ["wide track lead_close","wide push","low wide","track wide"]):
        cuts=s["brief"]["cuts"]
        assert [c["action"].replace(" ","_") for c in cuts]==moves.split(),cuts
        assert [c["camera"].replace(" ","_") for c in cuts]==cameras.split(),cuts
    assert rows[0]["ambience"]=="rain" and "impact" in rows[0]["brief"]["effects"]
    assert rows[1]["place"]=="office" and rows[1]["effect"]=="keys"
    assert rows[2]["place"]=="island" and rows[2]["ambience"]=="waves"
    assert rows[3]["place"]=="school"
    assert "placeholder" in rows[4]["visualNote"]
    e("""scenes.forEach((s,i)=>{for(let k=0;k<times[i].frames;k+=10)framed(s,k,times[i],i)})""")
    def respond(route):
        data=route.request.post_data_json
        assert data["shots"][0]["fields"]["environment"]=="Pine forest in the rain"
        route.fulfill(json={"shots":[dict(id=i,cuts=[dict(action="nod",camera="push"),dict(action="jump",camera="wide")]) for i in range(5)]})
    p.route("**/direct",respond)
    e("by('directorMode').value='local';plan()")
    assert e("scenes[0].brief.cuts.map(c=>c.action)")==["nod","jump"]
    assert not errors,errors
    browser.close()
    print("General script tests passed")
