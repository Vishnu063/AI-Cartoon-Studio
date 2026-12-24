import errno
import artwork, production, soundtrack, autoplan, cuts, image_motion
"""Local, single-user animation renderer. Python standard library + FFmpeg."""
import array, json, math, os, shutil, subprocess, sys, tempfile, wave, webbrowser
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = Path(__file__).resolve().parent
PORT = 8765
ORIGIN = f'http://127.0.0.1:{PORT}'
RATE = 24000
FPS = 24
proc = None

def run(*args):
    return subprocess.run(args, check=True, capture_output=True, timeout=120).stdout

def narrate(data):
    lines = data['lines']
    if not 1 <= len(lines) <= 400:
        raise ValueError('Use 1–400 scenes')
    timings = []
    with wave.open('track.wav','wb') as out:
        out.setparams((1,2,RATE,0,'NONE','NONE'))
        offset = 0
        for text in lines:
            if not text.strip() or len(text)>400:
                raise ValueError('Each scene needs 1–400 characters')
            Path('line.txt').write_text(text,encoding='utf8')
            voice = data['voice']
            audio = array.array('h')
            if voice!='silent':
                if sys.platform=='darwin':
                    args = ['say','-r','158','-o','line.aiff','-f','line.txt']
                    if voice=='hi': args += ['-v','Lekha']
                    run(*args)
                    source=['-i','line.aiff']
                elif voice=='hi' or shutil.which('espeak-ng'):
                    if not shutil.which('espeak-ng'): raise ValueError('Install espeak-ng for Hindi')
                    run('espeak-ng','-v','hi' if voice=='hi' else 'en-us','-s','152','-f','line.txt','-w','line.wav')
                    source=['-i','line.wav']
                else:
                    source=['-f','lavfi','-i','flite=textfile=line.txt:voice=slt']
                audio.frombytes(run('ffmpeg','-loglevel','error',*source,'-ar',str(RATE),'-ac','1','-f','s16le','-'))
            frames=math.ceil(((len(audio)/RATE if audio else max(1.8,len(text.split())*.39,len(text)/18))+.65)*FPS)
            length=frames*RATE//FPS
            timings.append(frames)
            peak=max(1,max(map(abs,audio),default=1))
            gain=min(4,24500/peak)
            samples=array.array('h',[0])*length
            for j,v in enumerate(audio): samples[j+4800]=int(v*gain)
            if data['music']:
                for j in range(length):
                    t=(offset+j)/RATE
                    beat=int(t*3)
                    note=[262,392,523,392,330,494,659,494,220,330,440,523,175,262,349,392][beat%16]
                    u=t*3-beat
                    s=2*math.pi*note*t
                    bell=math.sin(2*math.pi*784*j/RATE)*math.exp(-16*j/RATE)
                    samples[j]+=int((950*math.sin(s)+360*math.sin(s/2))*min(1,u*28)*(1-u)**3+1350*bell)
                cues=data.get('cues',[])
                action=cues[len(timings)-1] if len(cues)>=len(timings) else ''
                events={'fight':[(k+.55/(2*math.pi))/3 for k in range(3)],
                        'draw':[.45], 'jump':[.92]}.get(action,[])
                for when in events:
                    start=int(length*when)
                    for k in range(min(length-start,RATE//3)):
                        t=k/RATE
                        tone=math.sin(2*math.pi*(125*t-135*t*t))
                        ring=math.sin(2*math.pi*1060*t)+.5*math.sin(2*math.pi*1634*t)
                        fx=ring*1800 if action=='draw' else tone*3800+ring*900
                        samples[start+k]=max(-32767,min(32767,samples[start+k]+int(fx*math.exp(-15*t))))
            out.writeframes(samples.tobytes())
            offset+=length
    return timings

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def send(self,b,mime='application/json',status=200):
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(b)))
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        self.wfile.write(b)
    def do_GET(self):
        if self.headers.get('Host')!=ORIGIN[7:]: return self.send_error(403)
        if self.path=='/capabilities':
            return self.send(json.dumps(dict(**soundtrack.capabilities(),neural=production.MODEL.exists() and Path(str(production.MODEL)+'.json').exists() and __import__('importlib.util').util.find_spec('piper_tts') is not None,sync=bool(shutil.which('rhubarb')))).encode())
        if self.path=='/v23':return self.send((ROOT/'v23.html').read_bytes(),'text/html; charset=utf-8')
        if self.path=='/v23-capabilities':
            import v23_jobs
            return self.send(json.dumps(v23_jobs.capabilities()).encode())
        if self.path.startswith('/v23-status?id='):
            import v23_jobs
            from urllib.parse import parse_qs, urlparse
            jid = parse_qs(urlparse(self.path).query).get('id', [''])[0]
            try:
                return self.send(json.dumps(v23_jobs.get_status(jid)).encode())
            except Exception as exc:
                return self.send(json.dumps({'error': str(exc)}).encode(), status=400)
        if self.path.startswith('/v23-file?id='):
            import v23_jobs
            from urllib.parse import parse_qs, urlparse
            jid = parse_qs(urlparse(self.path).query).get('id', [''])[0]
            return self.movie(v23_jobs.get_file(jid))
        if self.path=='/v22':return self.send((ROOT/'v22.html').read_bytes(),'text/html; charset=utf-8')
        if self.path=='/v22-capabilities':
            import v22_jobs
            return self.send(json.dumps(v22_jobs.capabilities()).encode())
        if self.path.startswith('/v22-status?id='):
            import v22_jobs
            from urllib.parse import parse_qs, urlparse
            jid = parse_qs(urlparse(self.path).query).get('id', [''])[0]
            try:
                return self.send(json.dumps(v22_jobs.get_status(jid)).encode())
            except Exception as exc:
                return self.send(json.dumps({'error': str(exc)}).encode(), status=400)
        if self.path.startswith('/v22-file?id='):
            import v22_jobs
            from urllib.parse import parse_qs, urlparse
            jid = parse_qs(urlparse(self.path).query).get('id', [''])[0]
            return self.movie(v22_jobs.get_file(jid))
        if self.path=='/v21':return self.send((ROOT/'v21.html').read_bytes(),'text/html; charset=utf-8')
        if self.path=='/v2':return self.send((ROOT/'v2.html').read_bytes(),'text/html; charset=utf-8')
        if self.path=='/one-call.json':return self.send((ROOT/'one-call.json').read_bytes())
        if self.path in ("/motion17.js","/rig16.js","/image15.js","/shadow14.txt","/director.js","/frozen.txt","/timeline.js","/seven.js","/cast9.js","/chase.txt","/future.txt","/porch.txt","/signal.txt","/shadow.txt","/rooftop.b64","/motion.js","/edit.js","/rescue.txt","/relay.txt","/voyage.txt","/voyage.js","/cinema.js",'/street.js','/stage.js','/story.js','/primitives.js','/editor.js','/episode.txt'):
            return self.send((ROOT/self.path[1:]).read_bytes(),'text/javascript; charset=utf-8' if self.path.endswith('js') else 'text/plain; charset=utf-8')
        if self.path=='/':return self.send((ROOT/'studio.html').read_bytes(),'text/html; charset=utf-8')
        if self.path=='/action.js': return self.send((ROOT/'action.js').read_bytes(),'text/javascript; charset=utf-8')
        if self.path=='/cast.png': return self.send((ROOT/'cast.png').read_bytes(),'image/png')
        if self.path=='/classic': return self.send((ROOT/'index.html').read_bytes(),'text/html; charset=utf-8')
        if self.path=='/track' and Path('track.wav').exists(): return self.send(Path('track.wav').read_bytes(),'audio/wav')
        self.send_error(404)
    def movie(self, name):
        self.send_response(200)
        self.send_header('Content-Length',str(Path(name).stat().st_size))
        self.send_header('Content-Type','video/mp4')
        self.end_headers()
        with open(name,'rb') as movie:
            shutil.copyfileobj(movie,self.wfile)

    def do_POST(self):
        global proc
        if self.headers.get('Origin')!=ORIGIN or self.headers.get('Host')!=ORIGIN[7:]: return self.send_error(403)
        try:
            n=int(self.headers['Content-Length'])
            if self.path in ("/image-clip","/image-clip-hd"):
                if not 0<n<=image_motion.MAX_VIDEO: raise ValueError("Clip is too large.")
                return self.send(json.dumps(image_motion.extract(self.rfile.read(n), self.path.endswith("-hd"))).encode())
            if self.path=="/source":
                return self.send(json.dumps(cuts.load(self.rfile,n)).encode())
            if not 0<=n<=16000000: raise ValueError('Batch too large')
            raw=self.rfile.read(n)
            val={}
            if self.path in ("/v23-compile","/v23-inspect-cutout","/v23-render-scene","/v23-render-episode","/v23-cancel"):
                import v23_jobs
                data=json.loads(raw)
                if self.path=="/v23-compile": return self.send(json.dumps(v23_jobs.compile_story(data)).encode())
                if self.path=="/v23-inspect-cutout": return self.send(json.dumps(v23_jobs.inspect_cutout(data)).encode())
                if self.path=="/v23-render-scene": return self.send(json.dumps(v23_jobs.start_scene_preview(data)).encode())
                if self.path=="/v23-render-episode": return self.send(json.dumps(v23_jobs.start_episode_render(data)).encode())
                return self.send(json.dumps(v23_jobs.cancel(str(data.get("id","")))).encode())
            if self.path in ("/v22-compile","/v22-parse-script","/v22-render","/v22-cancel"):
                import v22_jobs
                data=json.loads(raw)
                if self.path=="/v22-compile": return self.send(json.dumps(v22_jobs.compile_preview(data)).encode())
                if self.path=="/v22-parse-script": return self.send(json.dumps(v22_jobs.parse_script(data)).encode())
                if self.path=="/v22-render": return self.send(json.dumps(v22_jobs.start_render(data)).encode())
                return self.send(json.dumps(v22_jobs.cancel(str(data.get("id","")))).encode())
            if self.path=="/v21-render":
                data=json.loads(raw)
                prompt=data.get("prompt","")
                rig=data.get("rig","max")
                if not isinstance(prompt,str) or not 1<=len(prompt.strip())<=240:
                    raise ValueError("Enter a movement prompt of 1–240 characters.")
                if rig not in ("max","nova"):
                    raise ValueError("Choose Max or Nova.")
                quality=data.get("quality","draft")
                if quality not in ("draft","standard"):
                    raise ValueError("Choose draft or standard quality.")
                width,height,fps=(640,360,24) if quality=="draft" else (960,540,30)
                with tempfile.TemporaryDirectory() as tmp:
                    output=Path(tmp)/"v21.mp4"
                    worker=subprocess.run([sys.executable,str(ROOT/"v21_motion.py"),"--output",str(output),
                        "--width",str(width),"--height",str(height),"--fps",str(fps),
                        "--prompt="+prompt.strip(),"--rig="+rig],capture_output=True,timeout=900)
                    if worker.returncode or not output.is_file():
                        raise ValueError("3D render failed: "+worker.stderr.decode(errors="replace")[-700:])
                    return self.movie(output)
            if self.path=="/segment18":
                worker=subprocess.run([sys.executable,str(ROOT/"segment18.py")], input=raw,
                                      capture_output=True,timeout=180)
                if worker.returncode:
                    raise ValueError(worker.stderr.decode(errors="replace")[-300:])
                return self.send(worker.stdout)
            if self.path=="/image-motion":
                return self.send(json.dumps(image_motion.start(json.loads(raw))).encode())
            if self.path=="/image-motion-status":
                return self.send(json.dumps(image_motion.status(json.loads(raw))).encode())
            if self.path=="/cut":
                cuts.export(json.loads(raw))
                return self.movie("revision.mp4")
            if self.path in ("/direct", "/inspect"):
                import visual_ai
                operation = visual_ai.direct if self.path == "/direct" else visual_ai.inspect
                return self.send(json.dumps(operation(json.loads(raw))).encode())
            if self.path=="/art":
                return self.send(json.dumps(artwork.generate(json.loads(raw))).encode())
            if self.path=='/mix': val=soundtrack.mix(json.loads(raw))
            elif self.path=='/audition':
                # Isolate preview files so an existing movie keeps its soundtrack.
                data = json.loads(raw)
                previous = Path.cwd()
                with tempfile.TemporaryDirectory() as tmp:
                    try:
                        os.chdir(tmp)
                        soundtrack.mix(dict(shots=[data["shot"]], voice=data["voice"],
                                            score="Off", effects=data.get("effects", True)))
                        preview = Path("track.wav").read_bytes()
                    finally:
                        os.chdir(previous)
                return self.send(preview, "audio/wav")
            elif self.path=='/auto': val=autoplan.plan(json.loads(raw))
            elif self.path=='/speech': val=production.prepare(json.loads(raw))
            elif self.path=='/audio': val=narrate(json.loads(raw))
            elif self.path=='/begin':
                if proc and proc.poll() is None:
                    proc.kill()
                    proc.wait()
                rate=int(raw) if raw in [b'30',b'15',b'12'] else FPS
                proc=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','image2pipe','-framerate',str(rate),'-vcodec','mjpeg','-i','-','-i','track.wav','-c:v','libx264','-preset','veryfast','-threads','3','-crf','16','-pix_fmt','yuv420p','-c:a','aac','-b:a','256k','-movflags','+faststart','film.mp4'],stdin=subprocess.PIPE)
            elif self.path=='/frames':
                if not proc or proc.poll() is not None or proc.stdin.closed:
                    raise ValueError("Start an export before sending frames.")
                proc.stdin.write(raw)
            elif self.path=='/finish':
                if not proc or proc.poll() is not None or proc.stdin.closed:
                    raise ValueError("No active export.")
                proc.stdin.close()
                if proc.wait(timeout=90): raise ValueError('Encoding failed')
                return self.movie("film.mp4")
            else: return self.send_error(404)
            self.send(json.dumps(val).encode())
        except Exception as e:
            self.send((str(e)+(getattr(e,'stderr',b'') or b'').decode(errors='replace')[:300]).encode(),'text/plain',400)

def bind_studio():
    try:
        return HTTPServer(("127.0.0.1", PORT), Handler)
    except OSError as exc:
        if exc.errno != errno.EADDRINUSE:
            raise
        print(f"Port {PORT} is busy. Starting a separate studio on a free port.", flush=True)
        return HTTPServer(("127.0.0.1", 0), Handler)


if __name__=='__main__':
    if not shutil.which('ffmpeg'): sys.exit('Install FFmpeg first. On Mac use brew install ffmpeg')
    with tempfile.TemporaryDirectory() as folder:
        os.chdir(folder)
        with bind_studio() as server:
            ORIGIN = f"http://127.0.0.1:{server.server_port}"
            print('Open',ORIGIN,flush=True)
            if '--quiet' not in sys.argv: webbrowser.open(ORIGIN)
            try: server.serve_forever()
            except KeyboardInterrupt: pass
            finally:
                if proc and proc.poll() is None: proc.kill(); proc.wait()
