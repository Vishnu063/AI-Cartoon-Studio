"""CPU-compatible, deterministic 3D benchmark. Requires numpy, vtk, ffmpeg, espeak.
This is a staged prototype, not an unrestricted prompt-to-video model.
"""
import argparse, math, random, subprocess, tempfile, wave, os
from pathlib import Path
import numpy as np
import vtk
from vtk.util.numpy_support import vtk_to_numpy

V=lambda *x:np.array(x,dtype=float)
Z=V(0,0,1)
def smooth(x):
    x=np.clip(x,0,1);return x*x*(3-2*x)
def gate(t,a,b,c,d):return smooth((t-a)/(b-a))*(1-smooth((t-c)/(d-c)))
def unit(x):return x/max(1e-9,np.linalg.norm(x))
def knee(h,a,f,l1=.48,l2=.47):
    delta=a-h;length=np.linalg.norm(delta);n=unit(delta);d=np.clip(length,abs(l1-l2)+.0001,l1+l2-.0001)
    v=(l1*l1+d*d-l2*l2)/(2*d);bend=unit(f-n*np.dot(f,n));return h+n*v+bend*math.sqrt(max(0,l1*l1-v*v))

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',default='v21_sample.mp4');p.add_argument('--width',type=int,default=960);p.add_argument('--height',type=int,default=540);p.add_argument('--fps',type=int,default=30);p.add_argument('--dialogue',default='You picked the wrong hero.');p.add_argument('--preview',action='store_true');a=p.parse_args()
    if not 1<=a.fps<=60 or min(a.width,a.height)<64 or max(a.width,a.height)>1920 or a.width%2 or a.height%2:p.error('Use even dimensions 64–1920 and 1–60 fps')
    if not 1<=len(a.dialogue)<=70:p.error('Dialogue must be 1–70 characters')
    output=Path(a.output).resolve();output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        voice=Path(tmp)/'voice.wav';subprocess.run(['espeak','-v','en-us','-s','155','-p','42','-w',str(voice),'--',a.dialogue],check=True)
        with wave.open(str(voice)) as wf: rate=wf.getframerate();samples=np.frombuffer(wf.readframes(wf.getnframes()),dtype='<i2').astype(float)/32768
        if len(samples)/rate>2.7:raise ValueError('Dialogue too long for the benchmark; shorten it.')
        r=vtk.vtkRenderer();r.SetBackground(.91,.53,.40);r.SetBackground2(.12,.19,.35);r.GradientBackgroundOn()
        win=vtk.vtkRenderWindow();win.SetOffScreenRendering(1);win.SetSize(a.width,a.height);win.SetMultiSamples(0);win.AddRenderer(r)
        sphere=vtk.vtkSphereSource();sphere.SetRadius(1);sphere.SetThetaResolution(28);sphere.SetPhiResolution(24)
        sm=vtk.vtkPolyDataMapper();sm.SetInputConnection(sphere.GetOutputPort())
        cube=vtk.vtkCubeSource();cube.SetXLength(2);cube.SetYLength(2);cube.SetZLength(2);cm=vtk.vtkPolyDataMapper();cm.SetInputConnection(cube.GetOutputPort())
        def obj(color,scale=(1,1,1),pos=(0,0,0),box=False,shine=.12):
            ac=vtk.vtkActor();ac.SetMapper(cm if box else sm);ac.SetScale(*scale);ac.SetPosition(*pos);pr=ac.GetProperty();pr.SetColor(*color);pr.SetAmbient(.24);pr.SetDiffuse(.78);pr.SetSpecular(shine);pr.SetSpecularPower(24);r.AddActor(ac);return ac
        def setobj(o,pos,scale=None,rotation=None):
            o.SetPosition(*pos)
            if scale is not None:o.SetScale(*scale)
            if rotation is not None:o.SetOrientation(0,0,rotation)
        def segment(o,p1,p2,rx,ry=None):
            n=p2-p1;d=np.linalg.norm(n);axis=np.cross(Z,unit(n));angle=math.degrees(math.acos(np.clip(np.dot(Z,unit(n)),-1,1)))
            o.SetOrientation(0,0,0)
            if np.linalg.norm(axis)>1e-7:o.RotateWXYZ(angle,*axis)
            elif n[2]<0:o.RotateX(180)
            o.SetPosition(*((p1+p2)/2));o.SetScale(rx,ry or rx,d/2+rx*.52)
        def light(pos,color,intensity):
            l=vtk.vtkLight();l.SetLightTypeToSceneLight();l.SetPosition(*pos);l.SetFocalPoint(0,0,1);l.SetColor(*color);l.SetIntensity(intensity);r.AddLight(l)
        light((-4,-6,9),(1,.79,.58),1.05);light((4,4,6),(.48,.69,1),.65);light((0,-7,3),(.78,.86,1),.32)
        # Rooftop with layered city skyline; seeded static scenery.
        obj((.26,.29,.37),(8,4,.14),(0,0,-.15),True)
        obj((.17,.20,.29),(8,.15,.36),(0,3.0,.32),True);obj((.43,.44,.48),(8,.20,.06),(0,3,.72),True)
        for i in range(-7,8):obj((.20,.23,.31),(.012,2.9,.006),(i,0,.001),True)
        for j in range(-3,4):obj((.20,.23,.31),(7.9,.012,.006),(0,j,.002),True)
        rng=random.Random(24)
        for row in range(3):
            y=7+row*5
            for i in range(-10,11):
                x=i*1.7+rng.uniform(-.25,.25);hh=rng.uniform(.65,2.35)+row*.12;ww=rng.uniform(.48,.73);base=-2.25
                col=(.22+row*.07,.25+row*.055,.36+row*.045)
                obj(col,(ww,.72,hh),(x,y,base+hh),True)
                if row==0:
                    for zz in np.arange(.2,base+2*hh-.2,.55):
                        for xx in [-.27,.27]:
                            if rng.random()>.38:obj((.79,.55,.28),(.095,.014,.13),(x+xx,y-.735,zz),True,0)
        sun=obj((1,.66,.27),(1.1,.12,1.1),(-6,19,5.1),shine=0);sun.GetProperty().LightingOff()
        class Character:
            def __init__(self,color):
                self.color=color;self.black=(.035,.042,.065);self.pants=(.08,.13,.22);self.white=(.92,.94,.99)
                self.body=obj(color);self.hem=obj(color);self.hood=obj(tuple(c*.67 for c in color));self.head=obj(self.black,shine=.38);self.mouth=obj((.98,.92,.86),shine=0);self.inner=obj((.13,.026,.045),shine=0)
                self.eyes=[obj(self.white) for _ in range(2)];self.pupils=[obj(self.black) for _ in range(2)];self.brows=[obj(self.white) for _ in range(2)];self.strings=[obj(self.white) for _ in range(2)];self.tips=[obj(self.white) for _ in range(2)]
                self.legs=[[obj(self.pants),obj(self.pants),obj(self.pants),obj(self.white),obj((.31,.34,.40))] for _ in range(2)]
                self.arms=[[obj(color),obj(color),obj(color),obj(self.black)] for _ in range(2)]
                self.shadow=obj((.08,.09,.14),(.47,.27,.005));self.shadow.GetProperty().SetOpacity(.42);self.shadow.GetProperty().LightingOff()
            def pose(self,t,x,y,yaw,feet=None,walking=0,guard=0,kick=0,recoil=0,speech=0):
                f=V(math.cos(yaw),math.sin(yaw),0);side=V(-f[1],f[0],0);root=V(x,y,0);hipz=.99+.028*walking-.075*guard-.065*kick
                hip=root+Z*hipz-f*(.06*kick+.13*recoil);chest=hip+Z*.43-f*(.13*kick+.10*recoil);head=chest+Z*.65-f*.03*recoil
                deg=math.degrees(yaw);setobj(self.shadow,root+Z*.009);setobj(self.body,(hip+chest)/2,(.28,.33,.37),deg);setobj(self.hem,hip+Z*.055,(.245,.28,.10),deg);setobj(self.hood,chest-f*.17+Z*.20,(.27,.30,.18),deg);setobj(self.head,head,(.44,.43,.46),deg)
                # Face geometry follows actual yaw, not a billboard.
                blink=max(0,1-abs((t+.37)%3.5-1.7)/.10)
                for i,sg in enumerate((-1,1)):
                    eye=head+f*.386+side*sg*.17+Z*.065;setobj(self.eyes[i],eye,(.055,.117,.156*(1-.90*blink)),deg);setobj(self.pupils[i],eye+f*.052+side*.014,(.025,.045,.069*(1-.9*blink)),deg)
                    b=eye+Z*.205;segment(self.brows[i],b-side*.075,b+side*.073-Z*(.04*guard*sg),.015)
                    st=chest+f*.265+side*.085*sg+Z*.12;end=st-Z*.24+side*(.02*math.sin(t*7+i));segment(self.strings[i],st,end,.012);setobj(self.tips[i],end,(.019,.019,.028))
                m=head+f*.405-Z*.165;setobj(self.mouth,m,(.035,.105,.025+.068*speech),deg);setobj(self.inner,m+f*.029,(.018,.077,.010+.052*speech),deg)
                for i,sg in enumerate((-1,1)):
                    h=hip+side*sg*.145;ank=(root+side*sg*.16+Z*.115 if feet is None else feet[i].copy());footdir=f
                    if i==1 and kick>0:ank=(1-kick)*ank+kick*(h+f*.89+Z*.15)
                    k=knee(h,ank,f);upper,lower,joint,shoe,sole=self.legs[i];segment(upper,h,k,.134);segment(lower,k,ank,.115);setobj(joint,k,(.124,.124,.124));setobj(shoe,ank+f*.10,(.23,.125,.105),deg);setobj(sole,ank+f*.10-Z*.074,(.23,.128,.028),deg)
                    shoulder=chest+side*sg*.30+Z*.10;elbow=shoulder-Z*.28-f*.09+f*(sg*.13*walking);hand=elbow-Z*.23+f*(.10+sg*.10*walking)
                    elbow=(1-guard)*elbow+guard*(shoulder+f*.23-Z*.20);hand=(1-guard)*hand+guard*(shoulder+f*.43-Z*.09+side*sg*.035)
                    elbow+=(-f*.16+side*sg*.04)*kick;hand+=(-f*.19+Z*.06)*kick;elbow-=f*.12*recoil;hand-=f*.14*recoil
                    u,l,j,g=self.arms[i];segment(u,shoulder,elbow,.113);segment(l,elbow,hand,.103);setobj(j,elbow,(.108,.108,.108));setobj(g,hand,(.112,.105,.12),deg)
        maxc=Character((.95,.57,.08));villain=Character((.28,.19,.39))
        cam=r.GetActiveCamera();cam.SetViewUp(0,0,1);cam.SetViewAngle(31)
        grab=vtk.vtkWindowToImageFilter();grab.SetInput(win);grab.ReadFrontBufferOff();grab.SetInputBufferTypeToRGB()
        def render(t):
            # Six alternating steps, each supporting foot stays at its world target.
            end=2.7;start=-2.55;finish=-.55;step=np.clip(t/end*6,0,6);i=min(5,int(step));u=step-i;span=(finish-start)/6;rootx=start+(finish-start)*min(1,t/end)
            feet=[]
            for k in range(2):
                swing=(i%2==k);fromx=start+(0 if i<2 else i-.5)*span;tox=start+min(6,i+1.5)*span;plant=start+(0 if i==0 else i+.5)*span
                xx=fromx+(tox-fromx)*smooth(u) if swing else plant;zz=.115+(.13*math.sin(math.pi*u)**2 if swing else 0)
                if t>=end:xx=finish+(.03 if k==1 else -.03);zz=.115
                feet.append(V(xx,(-1 if k==0 else 1)*.16,zz))
            talk=gate(t,3.1,3.65,5.7,6.3);yaw=-.95*talk-.13;turn=smooth((t-2.65)/.5)
            if t>2.65:
                for k in range(2):feet[k]=(1-turn)*feet[k]+turn*(V(finish,0,.115)+V(-math.sin(yaw),math.cos(yaw),0)*(-1 if k==0 else 1)*.16)
            strike=gate(t,6.65,7.22,7.32,8.0);guard=gate(t,6.1,6.6,7.55,8.2);recoil=gate(t,7.26,7.49,7.58,8.45)
            sample=int((t-3.65)*rate);speech=0
            if 0<=sample<len(samples):speech=min(1,4.4*math.sqrt(np.mean(samples[max(0,sample-350):min(len(samples),sample+350)]**2)))
            maxc.pose(t,rootx,0,yaw,feet,math.sin(step*math.pi)*gate(t,0,.18,2.5,2.7),guard*.48,strike,0,speech)
            villain.pose(t,.84+.18*recoil,.03,math.pi+.36,None,0,guard,0,recoil,0)
            close=gate(t,3.0,3.65,5.8,6.45);combat=gate(t,6.5,7.18,7.4,8.35)
            cam.SetPosition(.25+1.3*close,-8.3+1.7*close-.15*combat,2.7-.18*close);cam.SetFocalPoint(-.45-.45*close,0,1.27+.37*close);r.ResetCameraClippingRange()
            win.Render();grab.Modified();grab.Update();return vtk_to_numpy(grab.GetOutput().GetPointData().GetScalars()).reshape(a.height,a.width,3)[::-1].copy()
        if a.preview:
            from PIL import Image
            for t in (1.3,4.5,7.25,9.0):Image.fromarray(render(t)).save(output.with_name('v21_frame_'+str(t)+'.png'))
            return
        # Mix the real TTS waveform and quiet synthesized movement/impact cues.
        sr=rate;audio=np.zeros(sr*10);start=int(3.65*sr);audio[start:start+len(samples)]=samples*.72
        for t0 in [0.45,.9,1.35,1.8,2.25,2.7,7.23,7.95]:
            impact=t0==7.23;length=int(sr*(.22 if impact else .09));tt=np.arange(length)/sr;cue=(np.sin(2*np.pi*(95*tt-70*tt*tt))+.25*np.sin(2*np.pi*390*tt))*np.exp(-tt*(24 if impact else 48))*(.20 if impact else .065);j=int(t0*sr);audio[j:j+length]+=cue
        wav=Path(tmp)/'mix.wav'
        with wave.open(str(wav),'wb') as wf:wf.setparams((1,2,sr,0,'NONE','NONE'));wf.writeframes((np.clip(audio,-1,1)*32767).astype('<i2').tobytes())
        cmd=['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{a.width}x{a.height}','-r',str(a.fps),'-i','-','-i',str(wav),'-c:v','libx264','-threads','3','-preset','fast','-crf','19','-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart','-shortest',str(output)]
        proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
        try:
            for i in range(10*a.fps):
                proc.stdin.write(render(i/a.fps).tobytes())
                if i%a.fps==0:print(f'{i//a.fps}/10 seconds rendered',flush=True)
            proc.stdin.close();assert proc.wait()==0
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
        print(output)
if __name__=='__main__':main()
