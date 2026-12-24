"""CPU motion benchmark: ordered supported actions, procedural humanoid rigs, no audio.
Run: python v21_motion.py --prompt 'walk, kick, recover' --output sample.mp4
"""
import argparse, math, re, subprocess
import numpy as np

V=lambda *a: np.array(a,dtype=float)
Z=V(0,0,1)
def smooth(u):
    u=float(np.clip(u,0,1)); return u*u*(3-2*u)
def mix(a,b,u): return a+(b-a)*smooth(u)
def norm(a): return a/max(np.linalg.norm(a),1e-9)
def actions(prompt):
    tokens=re.findall(r'\b(walk|run|kick|jump|recover|stop|wait)\b',prompt.lower())
    if not tokens: raise ValueError('Use at least one supported action: walk, run, jump, kick, recover, wait, stop.')
    if len(tokens)>8: raise ValueError('Use at most eight actions.')
    if re.search(r"\b(?:not|never|avoid|without|don.t)\b",prompt.lower()): raise ValueError('Use positive action instructions.')
    if tokens.count('kick')>1 or ('kick' in tokens and any(v in ('walk','run','jump') for v in tokens[tokens.index('kick')+1:])): raise ValueError('This two-character benchmark supports one kick after locomotion.')
    return tokens
DURATION={'walk':2.4,'run':1.5,'jump':.9,'kick':1.1,'recover':.9,'wait':1.,'stop':.6}
RIGS={'max':(1.,1.,(0.95,.56,.09)),'nova':(.88,1.16,(.13,.63,.68))}

def leg(h,a,L,forward):
    d=a-h; length=np.linalg.norm(d); n=norm(d)
    if length>2*L+1e-6: raise ValueError('Unreachable foot target')
    b=norm(forward-n*np.dot(forward,n)); return (h+a)/2+b*math.sqrt(max(0,L*L-length*length/4))

class Motion:
    def __init__(self,prompt,rig='max'):
        self.scale,self.width,self.color=RIGS[rig]; self.clips=[]; t=0.; x=-2.6*self.scale
        for name in actions(prompt):
            duration=DURATION[name]
            match=re.search(r'\b'+name+r'\s+(slowly|quickly|fast)\b',prompt.lower())
            if match: duration*=1.4 if match.group(1)=='slowly' else .75
            distance={'walk':1.65,'run':2.1}.get(name,0)*self.scale
            self.clips.append((name,t,duration,x,distance)); t+=duration; x+=distance
        self.duration=t; self.end=x
    def pose(self,t):
        s=self.scale; w=self.width; name,start,duration,x,dist=self.clips[-1]
        for c in self.clips:
            if t<c[1]+c[2]: name,start,duration,x,dist=c; break
        u=float(np.clip((t-start)/duration,0,1)); f=V(1,0,0); side=V(0,1,0)
        root=V(x+dist*u,0,0); feet=[V(x,-.135*s*w,.105*s),V(x,.135*s*w,.105*s)]; swing=0.; lean=0.; lift=0.; shift=0.; kick=0.
        if name in ('walk','run'):
            count=6 if name=='walk' else 8; step=dist/count; phase=u*count; i=min(count-1,int(phase)); q=phase-i
            for k in range(2):
                # A foot's last landing is retained exactly until its next swing.
                last=i-1 if (i-1)%2==k else i-2
                prev=x if last<0 else x+min(count,last+2)*step
                if i%2==k:
                    target=x+min(count,i+2)*step
                    feet[k][0]=mix(prev,target,q); feet[k][2]+=(.13 if name=='walk' else .20)*s*math.sin(math.pi*q)**2
                else: feet[k][0]=prev
            # Final step closes the stance; both feet finish at the root.
            if i==count-1: feet[1-i%2][0]=x+dist
            root[2]=(.018 if name=='walk' else .045)*s*math.sin(math.pi*q)**2
            swing=math.sin(math.pi*phase)*math.sin(math.pi*u)**.3; lean=(.025 if name=='walk' else .09)*smooth(u/.12)*smooth((1-u)/.12)
        elif name=='jump':
            lift=.50*s*4*u*(1-u); root[2]=lift
            for a in feet:a[2]+=lift
        elif name=='kick':
            # Chamber, extend, hold contact, retract, and set foot down.
            keys=[(0.,0.,.105),( .30,.24,.67),(.43,.86,.80),(.49,.86,.80),(.78,.24,.67),(1.,0.,.105)]
            for (a,ax,az),(b,bx,bz) in zip(keys,keys[1:]):
                if u<=b:
                    q=(u-a)/(b-a); feet[1][0]+=s*mix(ax,bx,q);feet[1][2]=s*mix(az,bz,q);break
            kick=smooth(u/.30)*(1-smooth((u-.78)/.22)); shift=-.075*s*kick; lean=-.14*kick
        hip=root+V(-.035*s*kick,shift,1.045*s-.06*s*kick)
        # Limit pelvis height by reachable ankle targets instead of crouching at rest.
        for a,sg in zip(feet,(-1,1)):
            h=hip+side*sg*.125*s*w; horizontal=np.linalg.norm((a-h)[:2]); hip[2]=min(hip[2],a[2]+math.sqrt(max(0,(.955*s)**2-horizontal**2)))
        chest=hip+V(lean*s,0,.43*s); head=chest+V(lean*s*.3,0,.52*s)
        legs=[];arms=[]
        for k,sg in enumerate((-1,1)):
            h=hip+side*sg*.125*s*w; a=feet[k]; knee=leg(h,a,.48*s,f); legs.append((h,knee,a))
            sh=chest+side*sg*.23*s*w; e=sh+V((.11*sg*swing-.09*kick)*s,sg*.025*s,-.22*s); hand=e+V((.12*sg*swing+.08-.12*kick)*s,0,-.21*s);arms.append((sh,e,hand))
        return dict(root=root,hip=hip,chest=chest,head=head,legs=legs,arms=arms,name=name,kick=kick,u=u)
    def validate(self,fps=60):
        for t in np.linspace(0,self.duration,int(self.duration*fps)+1):
            p=self.pose(t)
            for h,k,a in p['legs']:
                assert abs(np.linalg.norm(h-k)-.48*self.scale)<1e-6
                assert abs(np.linalg.norm(a-k)-.48*self.scale)<1e-6
                assert a[2]>=.105*self.scale-1e-7

def render(m,output,width=640,height=360,fps=24):
    import vtk
    from vtk.util.numpy_support import vtk_to_numpy
    r=vtk.vtkRenderer();r.SetBackground(.78,.43,.29);r.SetBackground2(.10,.16,.30);r.GradientBackgroundOn()
    win=vtk.vtkRenderWindow();win.SetOffScreenRendering(1);win.SetSize(width,height);win.SetMultiSamples(0);win.AddRenderer(r)
    sphere=vtk.vtkSphereSource();sphere.SetRadius(1);sphere.SetThetaResolution(20);sphere.SetPhiResolution(16)
    cube=vtk.vtkCubeSource();cube.SetXLength(2);cube.SetYLength(2);cube.SetZLength(2)
    sm=vtk.vtkPolyDataMapper();sm.SetInputConnection(sphere.GetOutputPort());cm=vtk.vtkPolyDataMapper();cm.SetInputConnection(cube.GetOutputPort())
    def obj(color,scale=(1,1,1),pos=(0,0,0),box=False):
        a=vtk.vtkActor();a.SetMapper(cm if box else sm);a.SetScale(*scale);a.SetPosition(*pos);p=a.GetProperty();p.SetColor(*color);p.SetAmbient(.35);p.SetDiffuse(.80);p.SetSpecular(.16);p.SetSpecularPower(20);r.AddActor(a);return a
    def seto(a,pos,scale):a.SetPosition(*pos);a.SetScale(*scale)
    def seg(a,p,q,rad):
        n=q-p;d=np.linalg.norm(n);axis=np.cross(Z,norm(n));angle=math.degrees(math.acos(np.clip(np.dot(Z,norm(n)),-1,1)));a.SetOrientation(0,0,0)
        if np.linalg.norm(axis)>1e-8:a.RotateWXYZ(angle,*axis)
        elif n[2]<0:a.RotateX(180)
        seto(a,(p+q)/2,(rad,rad,d/2+rad*.58))
    for pos,col,intensity in [((-4,-6,7),(1,.79,.60),1.1),((4,4,5),(.54,.74,1),.65)]:
        l=vtk.vtkLight();l.SetLightTypeToSceneLight();l.SetPosition(*pos);l.SetFocalPoint(0,0,1);l.SetColor(*col);l.SetIntensity(intensity);r.AddLight(l)
    obj((.23,.27,.34),(9,4,.12),(0,0,-.12),True);obj((.19,.22,.30),(9,.12,.32),(0,2.8,.30),True)
    for i in range(-8,9):obj((.17,.20,.27),(.009,3,.003),(i,0,.002),True)
    for i in range(-3,4):obj((.17,.20,.27),(8.8,.009,.003),(0,i,.003),True)
    rng=np.random.default_rng(21)
    for row in range(2):
        for i in range(-9,10):
            h=rng.uniform(.7,2.5);x=i*1.4;y=6+row*4;obj((.18+row*.07,.23+row*.05,.35+row*.04),(.63,.64,h),(x,y,h-1.8),True)
            if row==0:
                for zz in np.arange(-.2,2*h-2,.5):
                    if rng.random()>.4:obj((.71,.47,.22),(.09,.012,.11),(x-.24,y-.65,zz),True)
    black=(.035,.044,.065);pants=(.08,.14,.22);white=(.92,.94,.98)
    class Character:
        def __init__(self,scale,width,color):
            self.s=scale;self.w=width;self.color=color;self.body=obj(color);self.head=obj(black);self.eyes=[obj(white),obj(white)];self.pupils=[obj(black),obj(black)];self.legs=[[obj(pants),obj(pants),obj(pants),obj(white)] for _ in range(2)];self.arms=[[obj(color),obj(color),obj(color),obj(black)] for _ in range(2)];self.shadow=obj((.09,.11,.16));self.shadow.GetProperty().SetOpacity(.48)
        def draw(self,p,face=1):
            s=self.s;w=self.w;hip=p['hip'];chest=p['chest'];head=p['head'];seto(self.body,(hip+chest)/2,(.22*s,.25*s*w,.32*s));seto(self.head,head,(.33*s,.33*s,.35*s));seto(self.shadow,V(p['root'][0],p['root'][1],.008),(.40*s,.24*s,.005))
            for i,sg in enumerate((-1,1)):
                eye=head+V(face*.28*s,sg*.115*s,.05*s);seto(self.eyes[i],eye,(.065*s,.084*s,.105*s));seto(self.pupils[i],eye+V(face*.055*s,-.015*s,0),(.025*s,.037*s,.049*s))
                h,k,a=p['legs'][i];u,l,j,shoe=self.legs[i];seg(u,h,k,.115*s);seg(l,k,a,.10*s);seto(j,k,(.105*s,)*3);seto(shoe,a+V(face*.085*s,0,-.012*s),(.19*s,.115*s,.092*s))
                h,k,a=p['arms'][i];u,l,j,hand=self.arms[i];seg(u,h,k,.093*s);seg(l,k,a,.085*s);seto(j,k,(.09*s,)*3);seto(hand,a,(.085*s,)*3)
    hero=Character(m.scale,m.width,m.color);other=Character(1.,1.,(.36,.21,.43));op=Motion('wait','max');cam=r.GetActiveCamera();cam.SetViewUp(0,0,1);cam.SetViewAngle(32)
    grab=vtk.vtkWindowToImageFilter();grab.SetInput(win);grab.ReadFrontBufferOff();grab.SetInputBufferTypeToRGB()
    kickclip=next((c for c in m.clips if c[0]=='kick'),None);target=(kickclip[3] if kickclip else m.end)+1.28*m.scale
    cmd=['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{width}x{height}','-r',str(fps),'-i','-','-c:v','libx264','-threads','2','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-movflags','+faststart',output]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    try:
        for i in range(math.ceil(m.duration*fps)):
            t=i/fps;p=m.pose(t);hero.draw(p);q=op.pose(0);recoil=0.
            if kickclip:
                v=(t-kickclip[1])/kickclip[2];recoil=.19*smooth((v-.43)/.15)*(1-smooth((v-.72)/.28))
            offset=V(target-q['root'][0],0,0)
            for key in ('root','hip','chest','head'):q[key]=q[key]+offset+(V(recoil,0,0) if key in ('chest','head') else V(0,0,0))
            for key in ('legs','arms'):q[key]=[tuple(V(2*op.pose(0)['root'][0]-a[0],a[1],a[2])+offset for a in chain) for chain in q[key]]
            other.draw(q,-1);center=(m.clips[0][3]+target)/2;cam.SetPosition(center+.7,-6.4,2.4);cam.SetFocalPoint(center,0,1.0);r.ResetCameraClippingRange();win.Render();grab.Modified();grab.Update();frame=vtk_to_numpy(grab.GetOutput().GetPointData().GetScalars()).reshape(height,width,3)[::-1];proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        if proc.wait():raise RuntimeError('ffmpeg failed')
    finally:
        if proc.poll() is None:proc.kill();proc.wait()
        win.Finalize()

def main():
    p=argparse.ArgumentParser();p.add_argument('--prompt',default='walk, kick, recover');p.add_argument('--rig',choices=RIGS,default='max');p.add_argument('--output',default='v21_motion.mp4');p.add_argument('--width',type=int,default=640);p.add_argument('--height',type=int,default=360);p.add_argument('--fps',type=int,default=24);p.add_argument('--test',action='store_true');a=p.parse_args()
    if a.test:
        for rig in RIGS:
            for prompt in ('walk, kick, recover','run, jump, wait','kick, stop','walk, walk'):
                Motion(prompt,rig).validate()
        print('IK length and floor tests passed for both rigs and four prompts');return
    if not 1<=a.fps<=60 or not 64<=a.width<=1920 or not 64<=a.height<=1080 or a.width%2 or a.height%2:p.error('Invalid render dimensions or fps')
    m=Motion(a.prompt,a.rig);m.validate();render(m,a.output,a.width,a.height,a.fps)
if __name__=='__main__':main()
