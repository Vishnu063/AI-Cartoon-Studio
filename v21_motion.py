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
def travel(u, ramp=.14):
    # Integral of a trapezoidal speed curve: zero speed at both ends.
    if u<ramp:return u*u/(2*ramp*(1-ramp))
    if u>1-ramp:return 1-(1-u)**2/(2*ramp*(1-ramp))
    return (u-ramp/2)/(1-ramp)
def norm(a): return a/max(np.linalg.norm(a),1e-9)
ACTION_WORDS=r'walk(?:s|ing|ed)?|run(?:s|ning)?|ran|kick(?:s|ing|ed)?|jump(?:s|ing|ed)?|recover(?:s|ing|ed)?|stop(?:s|ping|ped)?|wait(?:s|ing|ed)?'
SPEED_WORDS=r'slowly|slow|quickly|quick|fast|rapidly|rapid'
def action_plan(prompt):
    if re.search(r"\b(?:not|never|avoid|without|don.t)\b",prompt.lower()): raise ValueError('Use positive action instructions.')
    pattern=r'\b(?:('+SPEED_WORDS+r')\s+)?('+ACTION_WORDS+r')\b(?:\s+('+SPEED_WORDS+r')\b)?'
    result=[]
    for m in re.finditer(pattern,prompt.lower()):
        before,word,after=m.groups()
        name=next((a for a in DURATION if word.startswith(a)), 'run' if word=='ran' else None)
        speed=after or before
        result.append((name,1.4 if speed in ('slow','slowly') else .75 if speed else 1.))
    names=[a for a,_ in result]
    if not names or len(names)>8: raise ValueError('Use one to eight supported actions: walk, run, jump, kick, recover, wait, stop.')
    if names.count('kick')>1 or ('kick' in names and any(v in ('walk','run','jump') for v in names[names.index('kick')+1:])): raise ValueError('This two-character benchmark supports one kick after locomotion.')
    return result

def actions(prompt): return [name for name,_ in action_plan(prompt)]
DURATION={'walk':2.4,'run':1.5,'jump':.9,'kick':1.1,'recover':.9,'wait':1.,'stop':.6}
RIGS={'max':(1.,1.,(0.95,.56,.09)),'nova':(.88,1.16,(.13,.63,.68))}

def leg(h,a,L,forward):
    d=a-h; length=np.linalg.norm(d); n=norm(d)
    if length>2*L+1e-6: raise ValueError('Unreachable foot target')
    b=norm(forward-n*np.dot(forward,n)); return (h+a)/2+b*math.sqrt(max(0,L*L-length*length/4))

class Motion:
    def __init__(self,prompt,rig='max'):
        self.scale,self.width,self.color=RIGS[rig]; self.clips=[]; t=0.; x=-2.6*self.scale
        for name,speed in action_plan(prompt):
            duration=DURATION[name]*speed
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
            count=4 if name=='walk' else 6; step=dist/count; progress=travel(u); phase=progress*count; i=min(count-1,int(phase)); q=phase-i
            root[0]=x+dist*progress
            for k in range(2):
                # A foot's last landing is retained exactly until its next swing.
                last=i-1 if (i-1)%2==k else i-2
                prev=x if last<0 else x+(count if last>=count-2 else last+1.5)*step
                if i%2==k:
                    target=x+(count if i>=count-2 else i+1.5)*step
                    feet[k][0]=mix(prev,target,q); feet[k][2]+=(.13 if name=='walk' else .20)*s*math.sin(math.pi*q)**2
                else: feet[k][0]=prev
            envelope=smooth(u/.12)*smooth((1-u)/.12)
            # Counter-swing and subtle side-to-side weight transfer.
            swing=-math.cos(math.pi*phase)*envelope
            shift=(.045 if name=='walk' else .025)*s*math.sin(math.pi*phase)*envelope
            root[2]=(.025 if name=='walk' else .055)*s*math.sin(math.pi*q)**2
            lean=(.045 if name=='walk' else .13)*envelope
            if name=='run':
                flight=.045*s*max(0,1-abs(q-.88)/.12)**2*envelope
                for a in feet:a[2]+=flight
                root[2]+=flight
        elif name=='jump':
            air=float(np.clip((u-.18)/.62,0,1));lift=.48*s*4*air*(1-air);root[2]=lift
            for a in feet:a[2]+=lift
            root[2]-=.13*s*(math.sin(math.pi*min(1,u/.18))**2 if u<.18 else math.sin(math.pi*min(1,(u-.80)/.20))**2 if u>.80 else 0.)
        elif name=='kick':
            # Chamber, extend, hold contact, retract, and set foot down.
            keys=[(0.,0.,.105),( .30,.24,.73),(.43,.86,1.19),(.49,.86,1.19),(.78,.24,.73),(1.,0.,.105)]
            for (a,ax,az),(b,bx,bz) in zip(keys,keys[1:]):
                if u<=b:
                    q=(u-a)/(b-a); feet[1][0]+=s*mix(ax,bx,q);feet[1][2]=s*mix(az,bz,q);break
            kick=smooth(u/.30)*(1-smooth((u-.78)/.22)); shift=-.12*s*w*kick; lean=-.14*kick
        hip=root+V(-.035*s*kick,shift,1.045*s-.06*s*kick)
        # Limit pelvis height by reachable ankle targets instead of crouching at rest.
        for a,sg in zip(feet,(-1,1)):
            h=hip+side*sg*.125*s*w; horizontal=np.linalg.norm((a-h)[:2]); hip[2]=min(hip[2],a[2]+math.sqrt(max(0,(.955*s)**2-horizontal**2)))
        chest=hip+V(lean*s,0,.43*s); head=chest+V(lean*s*.3,0,.52*s)
        legs=[];arms=[]
        for k,sg in enumerate((-1,1)):
            h=hip+side*sg*.125*s*w; a=feet[k]; knee=leg(h,a,.48*s,f); legs.append((h,knee,a))
            sh=chest+side*sg*.23*s*w
            angle=.55*sg*swing-.32*kick; fore=angle+.30+.28*kick
            e=sh+V(math.sin(angle)*.25*s,sg*.025*s,-math.cos(angle)*.25*s)
            hand=e+V(math.sin(fore)*.23*s,0,-math.cos(fore)*.23*s);arms.append((sh,e,hand))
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
            s=self.s;w=self.w;hip=p['hip'];chest=p['chest'];head=p['head'];seto(self.body,(hip+chest)/2,(.22*s,.25*s*w,.32*s));self.body.SetOrientation(0,math.degrees(math.atan2(chest[0]-hip[0],chest[2]-hip[2])),0);seto(self.head,head,(.33*s,.33*s,.35*s));seto(self.shadow,V(p['root'][0],p['root'][1],.008),(.40*s,.24*s,.005))
            for i,sg in enumerate((-1,1)):
                eye=head+V(face*.28*s,sg*.115*s,.05*s);seto(self.eyes[i],eye,(.065*s,.084*s,.105*s));seto(self.pupils[i],eye+V(face*.055*s,-.015*s,0),(.025*s,.037*s,.049*s))
                h,k,a=p['legs'][i];u,l,j,shoe=self.legs[i];seg(u,h,k,.115*s);seg(l,k,a,.10*s);seto(j,k,(.105*s,)*3);seto(shoe,a+V(face*.085*s,0,-.012*s),(.19*s,.115*s,.092*s))
                h,k,a=p['arms'][i];u,l,j,hand=self.arms[i];seg(u,h,k,.093*s);seg(l,k,a,.085*s);seto(j,k,(.09*s,)*3);seto(hand,a,(.085*s,)*3)
    hero=Character(m.scale,m.width,m.color);other=Character(1.,1.,(.36,.21,.43));op=Motion('wait','max');cam=r.GetActiveCamera();cam.SetViewUp(0,0,1);cam.SetViewAngle(32)
    grab=vtk.vtkWindowToImageFilter();grab.SetInput(win);grab.ReadFrontBufferOff();grab.SetInputBufferTypeToRGB()
    kickclip=next((c for c in m.clips if c[0]=='kick'),None)
    # Match the shoe tip to the near side of the opponent's torso at peak extension.
    z=1.178*m.scale; torso_z=(op.pose(0)['hip'][2]+op.pose(0)['chest'][2])/2
    front=.22*math.sqrt(max(0,1-((z-torso_z)/.32)**2))
    target=(kickclip[3]+1.135*m.scale+front if kickclip else m.end+1.4*m.scale)
    target_y=.135*m.scale*m.width if kickclip else 0.
    cmd=['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{width}x{height}','-r',str(fps),'-i','-','-c:v','libx264','-threads','2','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-movflags','+faststart',output]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    try:
        for i in range(math.ceil(m.duration*fps)):
            t=i/fps;p=m.pose(t);hero.draw(p);q=op.pose(0);recoil=0.
            if kickclip:
                v=(t-kickclip[1])/kickclip[2];recoil=.19*smooth((v-.43)/.15)*(1-smooth((v-.72)/.28))
            origin=q['root'].copy(); offset=V(target-origin[0],target_y,0)
            for key in ('root','hip','chest','head'):q[key]=q[key]+offset
            for key in ('legs','arms'):q[key]=[tuple(V(2*origin[0]-a[0],a[1],a[2])+offset for a in chain) for chain in q[key]]
            # Rotate torso and attached arms together about the hips.
            angle=recoil*1.3; pivot=q['hip']; co,si=math.cos(angle),math.sin(angle)
            def tilt(a):
                d=a-pivot;return pivot+V(co*d[0]+si*d[2],d[1],-si*d[0]+co*d[2])
            for key in ('chest','head'):q[key]=tilt(q[key])
            q['arms']=[tuple(tilt(a) for a in chain) for chain in q['arms']]
            other.draw(q,-1);center=(m.clips[0][3]+target)/2;cam.SetPosition(center+.7,-max(6.4,(target-m.clips[0][3])*1.5),2.4);cam.SetFocalPoint(center,0,1.0);r.ResetCameraClippingRange();win.Render();grab.Modified();grab.Update();frame=vtk_to_numpy(grab.GetOutput().GetPointData().GetScalars()).reshape(height,width,3)[::-1];proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        if proc.wait():raise RuntimeError('ffmpeg failed')
    finally:
        if proc.poll() is None:proc.kill();proc.wait()
        win.Finalize()

def main():
    p=argparse.ArgumentParser();p.add_argument('--prompt',default='walk, kick, recover');p.add_argument('--rig',choices=RIGS,default='max');p.add_argument('--output',default='v21_motion.mp4');p.add_argument('--width',type=int,default=640);p.add_argument('--height',type=int,default=360);p.add_argument('--fps',type=int,default=24);p.add_argument('--test',action='store_true');a=p.parse_args()
    if a.test:
        for rig in RIGS:
            for prompt in ('walk, kick, recover','run, jump, wait','kick, stop','walk, walk','walk slowly, walk quickly, kick fast'):
                Motion(prompt,rig).validate()
        for rig in RIGS:
            slow=Motion('Max slowly walks, then kicks quickly and recovers',rig)
            fast=Motion('walk fast, kick slowly, recover',rig)
            slow.validate();fast.validate()
            assert [c[0] for c in slow.clips]==['walk','kick','recover']
            assert slow.clips[0][2]>fast.clips[0][2] and slow.clips[1][2]<fast.clips[1][2]
            assert Motion('walk slowly, walk fast',rig).clips[0][2]>Motion('walk slowly, walk fast',rig).clips[1][2]
            # Supporting foot must remain stationary throughout the walk.
            m=Motion('walk',rig)
            prev=m.pose(0)
            for t in np.linspace(0,m.duration,601)[1:]:
                now=m.pose(t)
                for old,new in zip(prev['legs'],now['legs']):
                    if max(old[2][2],new[2][2])<.105*m.scale+1e-9:
                        assert np.linalg.norm(old[2]-new[2])<1e-6
                prev=now
        print('PASS: joint lengths, floor clearance, foot planting, action order and per-action speed for both rigs');return
    if not 1<=a.fps<=60 or not 64<=a.width<=1920 or not 64<=a.height<=1080 or a.width%2 or a.height%2:p.error('Invalid render dimensions or fps')
    m=Motion(a.prompt,a.rig);m.validate();render(m,a.output,a.width,a.height,a.fps)
if __name__=='__main__':main()
