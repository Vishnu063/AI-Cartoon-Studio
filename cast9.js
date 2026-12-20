// The three What If rigs share joint space. Angles project features onto a round head.
const leads9=["Yellow hoodie","Teal investigator","Dark hoodie"];
const cast9=spec=>leads9.includes(spec?.name);
function gradient9(light,dark,x=-30,y=-90,X=30,Y=0){
  const g=c.createLinearGradient(x,y,X,Y);
  g.addColorStop(0,light);g.addColorStop(1,dark);return g;
}
function angle9(view,a,u){
  if(view==="turn around"||a==="turn")return Math.PI*2*u*u*(3-2*u);
  return ({left:-90,profile:90,back:180,"three quarter":40,"rear left":-135,"rear right":135}[view]||0)*Math.PI/180;
}
// Brow tilt, aperture, mouth curve, brow imbalance, eye direction, mouth opening.
const expressions9={
 happy:[0,1,12],serious:[3,.91,0],worried:[-6,1,-8],afraid:[-7,1.18,-9,2,0,6],
 surprised:[-1,1.24,0,0,0,8],excited:[0,.8,12,0,0,9],angry:[10,.72,-9],
 confused:[0,.94,-3,8,-4],curious:[0,1,3,6,3],sad:[-8,.81,-11],
 focused:[6,.83,0],determined:[8,.91,5],relieved:[-3,.65,10],
 hopeful:[-3,1.09,6,2,-6],shocked:[1,1.31,-5,1,0,12],
 suspicious:[7,.69,-3,4,2],skeptical:[3,.72,-4,9,1],amused:[1,.68,14,5],
 exhausted:[-2,.45,-4,2,5],proud:[5,.83,11,2,-4],embarrassed:[-4,.84,5,5,6],
 terrified:[-9,1.27,-12,4,0,13],furious:[12,.87,-13,0,0,7],
 sleepy:[-3,.38,0,0,5,4],astonished:[-5,1.23,1,6,0,9],bored:[0,.52,-2,1,-3],
 nervous:[-5,1.06,-3,5,3,3],grateful:[-6,.82,13,0,-3],mischievous:[8,.76,12,5,1],
 disappointed:[-7,.65,-8,2,6],puzzled:[2,.98,-3,10,-5,3],delighted:[0,.68,15,0,0,10],
 startled:[2,1.2,-4,5,2,7],calm:[0,.84,5],defiant:[9,.87,2,3,-4]
};
function face9(spec,t,m,v,a,act={}){
  const dark=spec.name===leads9[2], scout=spec.name===leads9[1];
  const yaw=act.yaw??angle9(act.view,a,0),front=cos(yaw),side=sin(yaw);
  const white="#fff1d9",face=gradient9("#483e40","#211a21",-44,-48,32,52);
  if(dark){
    path("M-79 10 Q-76 -64 -10 -88 Q0 -93 13 -86 Q70 -65 80 12 Q83 41 0 66 Q-77 48 -79 10Z",gradient9("#473d6f","#18152d"),null);
    if(front>-.55)path("M-73 20 Q-43 -29 0 -66 Q53 -24 74 21 Q69 44 0 62 Q-65 41 -73 20Z",gradient9("#300e26","#c32036"),null);
    for(let i=0;i<7;i++){
      const y=-56+i*16,x=59+11*sin(t*7+i*23);
      rect(x,y,6+4*sin(t*6+i),2,0,"#ed2145");rect(x+14,y-4,4,2,0,"#a81436");
    }
  }
  if(!dark||front>-.55)dot(0,0,60,face);
  if(dark && front<=-.55)path("M0 -86 Q-14 -29 0 53",null,"#30274c",2);
  if(scout){
    line(-56,-19,55,-32,9,"#663b23");
    if(front>-.22)for(const d of [-1,1]){
      const x=side*39+d*22*Math.max(.34,front);
      pose(x,-49-d*4,-.24,()=>{
        oval(0,2,22,15,"#66351d");oval(0,-2,21,14,"#db903c");
        oval(0,-3,17,11,gradient9("#907b6a","#181823",-10,-12,6,6));
        line(-9,0,-2,-10,4,"#fffae09a");
      });
    }
  }
  if(front<-.48)return;
  const [tilt,aperture,curve,asym=0,look=0,opening=0]=expressions9[m]||expressions9.serious;
  const blink=a==="sleep"||a==="laugh"?1:Math.max(0,Math.min(1,(cos(t*2.62+spec.id*.7)-.944)/.055));
  c.save();c.beginPath();c.arc(0,0,59,0,2*PI);c.clip();
  for(const d of [-1,1]){
    const longitude=yaw+d*.38, visibility=cos(longitude);
    if(visibility<-.09)continue;
    const x=54*sin(longitude),y=-5,h=(17*aperture+sin(t*3)*.5)*(1-blink);
    pose(x,y,0,()=>{
      c.scale(Math.max(.32,Math.sqrt(Math.max(0,visibility))),1);
      if(h<2)path("M-12 1 Q0 -6 12 1",null,white,3);
      else{
        c.save();c.beginPath();c.ellipse(0,0,15,h,0,0,2*PI);c.clip();
        rect(-16,-25,32,50,0,white);
        const px=act.target?.x??(side*6+2*sin(2*t)-d*3);
        oval(px,act.target?.y??look,5.3,8.6,"#1d121a");
        if(tilt>3)shape([-18,-26,18,-26,18,-h+4-d*tilt,-18,-h+4+d*tilt],face,null);
        c.restore();
      }
      pose(0,-21+asym*d+sin(t*2),-d*tilt*.041,()=>path(tilt>4?"M-15 2 L14 0":"M-13 3 Q0 -7 13 2",null,white,3));
    });
  }
  if(front>-.1)pose(49*side,24,0,()=>{
    c.scale(.58+.42*Math.max(0,front),1);
    const h=act.open??({A:0,B:2,C:6,D:10,E:7,F:4,G:3,H:6}[v]??opening);
    const w=["E","F"].includes(v)?5:opening&&!act.open?8:12;
    if(h>1){
      oval(0,0,w,h,"#fff3d9");
      if(h>4)oval(0,1,w*.84,h*.78,"#522332");
      if(h>5||v==="G")oval(0,h*.56,w*.55,h*.3,"#ff8c89");
    }else path("M-10 0 Q0 "+(v==="A"?0:curve)+" 10 -1",null,white,3);
  });
  c.restore();
}
function body9(spec,t,swing,act){
  const dark=spec.name===leads9[2], scout=spec.name===leads9[1];
  const yaw=act.yaw||0,f=cos(yaw),s=sin(yaw);
  const col=dark?gradient9("#48406c","#19162f"):scout?gradient9("#169492","#06474e"):gradient9("#ffe451","#f39a03");
  const trim=dark?"#28213e":scout?"#0b5458":"#e79505";
  rect(-34,-8,68,16,5,trim);
  path("M-35 -79 Q-26 -99 0 -87 Q32 -99 36 -70 L40 -9 Q38 7 0 1 Q-41 5 -39 -12Z",col,null);
  if(!scout)path("M-34 -63 Q-63 -105 -25 -99 L0 -84 L32 -99 Q57 -93 34 -64 Q25 -88 0 -74 Q-27 -89 -34 -63Z",col,null);
  if(f>0)pose(27*s,0,0,()=>{
    c.scale(Math.max(.22,f),1);
    if(scout){
      path("M-13 -87 L13 -87 L17 -5 L-15 -5Z","#efdfc8",null);
      for(const d of [-1,1]){rect(d*25-8,-55,15,16,2,trim);dot(d*25,-51,2,"#f3b54a");}
    }else{
      path("M-17 -34 H18 L27 -12 Q0 -6 -26 -12Z",trim,null);
      for(const x of [-7,7]){
        const delta=2*sin(t*4+x*.03)-7*swing;
        line(x,-77,x+delta,-52+3*Math.abs(swing),3.4,"#fff2dc");
        rect(x+delta-2,-54+3*Math.abs(swing),4,7,1,"#efd2a8");
      }
      shape([12,-58,20,-58,24,-67,28,-58,35,-58,31,-52,16,-52],dark?"#f12843":"#087f86",null);
    }
  });
  if(scout){
    line(25,-85,-36,-9,9,"#734528");
    pose(-38,-10,.25+.18*swing+.045*sin(t*3),()=>{
      rect(-24,-11,47,40,6,"#6e391e");rect(-24,-12,47,24,5,"#ac6833");
      rect(-5,4,10,15,2,"#573318");dot(0,9,3,"#f6c376");
    });
  }
}
function shoe9(spec){
  const scout=spec.name===leads9[1], dark=spec.name===leads9[2];
  path("M-16 -3 L-16 -21 Q-2 -27 8 -22 L12 -16 Q27 -14 27 -3Z",scout?"#473334":"#fff0d8",null);
  rect(-17,-5,45,6,2,scout?"#f0ce9c":dark?"#ad1734":"#087a83");
  for(let i=0;i<3;i++)line(-3+i*3,-19+i*4,6+i*3,-20+i*4,2,scout?"#fbe8c5":"#d6bdab");
}
function hand9(spec,d,a,t,u,angle,shadow,key){
  const adjust=digit=>(key?.[(d===1?"right":"left")+digit]||0)/100;
  const dark=spec.name===leads9[2],scout=spec.name===leads9[1],color=spec.p[0];
  const watch=dark?"#e61834":"#168b95";
  if(!scout&&d===-1){
    rect(-14,-13,11,26,3,watch);dot(-9,0,11,dark?"#840e31":"#075563");dot(-9,0,9,watch);
    for(let i=0;i<12;i++)dot(-9+7*cos(i*PI/6),7*sin(i*PI/6),.7,paper);
    line(-9,0,-13,-3,1.3,paper);line(-9,0,-9+5*cos(t),5*sin(t),1.3,paper);
  }
  const wave=["wave","high five","greet"].includes(a)&&d===1;
  if(a==="silence"&&d===1){
    pose(0,0,-angle,()=>{
      oval(0,-6,12,14,"#554763");
      line(-3,-12,-3,-35,10,"#655673");
      line(-3,-12,-3,-35,7,color);
      oval(0,-6,11,13,color);
      for(let i=0;i<3;i++)line(1,-12+i*5,8,-13+i*5,3,"#46364c");
    });
    return;
  }
  oval(6,0,11,11,color);
  for(let i=0;i<4;i++){
    const y=(i-1.5)*5.1;
    const spread=wave?Math.sin(PI*u)**2:0;
    const point=(a==="point"||a==="silence")&&i===0&&d===1;
    const base=point?1:spread*(.9+.1*sin(t*6+i));
    const extension=Math.max(0,Math.min(1,base+adjust(["Index","Middle","Ring","Little"][i])));
    const len=[11,12,10,8][i];
    const rot=point?(shadow?-angle:a==="silence"?-Math.PI/2-angle:0):.23*(i-1.5)*spread;
    pose(10,y,rot,()=>{
      const knuckle=4+extension*len;
      line(0,0,knuckle,0,6,color);
      line(knuckle,0,knuckle+len*extension,3*(1-extension),5.5,color);
      if(!point)line(2,-2,knuckle,-2,1,"#ffffff20");
    });
  }
  line(3,-6,11+3*adjust("Thumb"),-11-3*Number(wave)-9*adjust("Thumb"),7,color);
  if(a==="torch"&&d===1)pose(10,0,.48-angle,()=>{
    const beam=gradient9("#fff6a999","#fff9c500",12,0,169,0);
    shape([24,-8,180,-54,180,54,24,8],beam,null);
    rect(-22,-7,43,14,3,"#191628");rect(8,-12,19,24,4,"#514349");
    oval(26,0,4,10,"#fff3a9");line(-7,-6,-7,6,5,color);
  });
}
